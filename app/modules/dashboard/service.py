import json
import logging
from datetime import datetime, timezone, date
from decimal import Decimal
from typing import Optional
from app.modules.hospitals.models import Hospital
from app.modules.patients.models import AdmissionPatient, WalkInPatient
from app.modules.payments.models import Transaction, TransactionStatus
from app.core.redis import get_redis
from tortoise.functions import Sum

logger = logging.getLogger(__name__)

CACHE_TTL = 300  #cache for 5mins


class DashboardService:

    async def get_summary(self, hospital: Hospital) -> dict:
        redis = await get_redis()
        cache_key = f"dashboard:summary:{hospital.id}"

        cached = await redis.get(cache_key)
        if cached:
            return json.loads(cached)

        today_start = datetime.combine(date.today(), datetime.min.time(), tzinfo=timezone.utc)

        total_successful = await Transaction.filter(
            hospital=hospital, status=TransactionStatus.SUCCESS
        ).count()

        total_admission = await AdmissionPatient.filter(hospital=hospital).count()
        total_walk_in = await WalkInPatient.filter(hospital=hospital).count()

        pending = await Transaction.filter(
            hospital=hospital, status=TransactionStatus.PENDING
        ).count()

        paid_today_qs = Transaction.filter(
            hospital=hospital,
            status=TransactionStatus.SUCCESS,
            created_at__gte=today_start,
        )
        rows = await paid_today_qs.annotate(total=Sum("amount")).values("total")
        amount_today = rows[0]["total"].quantize(Decimal("0.01")) if rows and rows[0]["total"] is not None else Decimal("0.00")

        result = {
            "total_successful_payments": total_successful,
            "total_admission_patients": total_admission,
            "total_walk_in_patients": total_walk_in,
            "pending_transactions": pending,
            "amount_paid_today": str(amount_today),
        }

        await redis.setex(cache_key, CACHE_TTL, json.dumps(result, default=str))
        return result

    async def get_activities(
        self,
        hospital: Hospital,
        page: int = 1,
        limit: int = 20,
        ward: Optional[str] = None,
        status: Optional[str] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        his_number: Optional[str] = None,
    ) -> dict:
        redis = await get_redis()
        cache_key = (
            f"dashboard:activities:{hospital.id}:{page}:{limit}:"
            f"{ward or ''}:{status or ''}:{date_from or ''}:{date_to or ''}:{his_number or ''}"
        )

        cached = await redis.get(cache_key)
        if cached:
            return json.loads(cached)

        offset = (page - 1) * limit
        fetch_limit = offset + limit

        # --- admission transactions ---
        admission_filters = {"hospital": hospital,}
        if status:
            admission_filters["status"] = status
        if date_from:
            admission_filters["created_at__gte"] = datetime.combine(date_from, datetime.min.time(), tzinfo=timezone.utc)
        if date_to:
            admission_filters["created_at__lte"] = datetime.combine(date_to, datetime.max.time(), tzinfo=timezone.utc)
        if ward:
            admission_filters["patient__ward"] = ward
        if his_number:
            admission_filters["patient__his_number"] = his_number

        admission_qs = Transaction.filter(**admission_filters).select_related("patient").order_by("-created_at")
        admission_total = await admission_qs.count()
        admission_txns = await admission_qs.limit(fetch_limit)

        admission_items = [
            {
                "patient_name": p.full_name,
                "ward": p.ward,
                "amount": str(txn.amount),
                "paid_at": txn.created_at,
                "transaction_status": txn.status.value if hasattr(txn.status, "value") else txn.status,
                "patient_type": "admission",
                "his_number": p.his_number,
            }
            for txn in admission_txns
            if (p := txn.patient)
        ]

        # --- walk-in patients (paid / unpaid) ---
        # Skip walk-ins when filtering by fields that don't exist on WalkInPatient
        skip_walkins = ward is not None or his_number is not None
        if skip_walkins:
            walkin_total = 0
            walkin_items = []
        else:
            walkin_filters = {"hospital": hospital}
            if status == "success":
                walkin_filters["paid"] = True
            elif status == "pending":
                walkin_filters["paid"] = False
            if date_from:
                walkin_filters["paid_at__gte"] = datetime.combine(date_from, datetime.min.time(), tzinfo=timezone.utc)
            if date_to:
                walkin_filters["paid_at__lte"] = datetime.combine(date_to, datetime.max.time(), tzinfo=timezone.utc)

            walkin_qs = WalkInPatient.filter(**walkin_filters).order_by("-paid_at", "-created_at")
            walkin_total = await walkin_qs.count()
            walkins = await walkin_qs.limit(fetch_limit)

            walkin_items = [
                {
                    "patient_name": w.patient_name,
                    "ward": w.patient_location,
                    "amount": str(w.amount),
                    "paid_at": w.paid_at or w.created_at,
                    "transaction_status": "success" if w.paid else "pending",
                    "patient_type": "walk_in",
                    "his_number": None,
                }
                for w in walkins
            ]

        # merge & sort by paid_at descending (None last)
        all_items = admission_items + walkin_items
        all_items.sort(key=lambda x: x["paid_at"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)

        total = admission_total + walkin_total
        paged = all_items[offset:offset + limit]

        result = {
            "items": paged,
            "total": total,
            "page": page,
            "limit": limit,
        }

        await redis.setex(cache_key, CACHE_TTL, json.dumps(result, default=str))
        return result


__all__ = ["DashboardService"]
