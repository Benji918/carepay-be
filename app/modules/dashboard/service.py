from __future__ import annotations

import json
import logging
from datetime import datetime, timezone, date, timedelta
from zoneinfo import ZoneInfo
from decimal import Decimal
from typing import Optional
from uuid import UUID

from tortoise.functions import Sum, Count
from tortoise.expressions import Q

from app.modules.hospitals.models import Hospital
from app.modules.patients.models import AdmissionPatient, WalkInPatient, WardType
from app.modules.payments.models import Transaction, TransactionStatus
from app.modules.team_members.models import TeamMember, TeamMemberStatus
from app.modules.auth.models import User
from app.core.redis import get_redis

logger = logging.getLogger(__name__)

CACHE_TTL = 300  # 5 minutes

# Ward display names matched to WardType enum values
WARD_KEYS = [
    WardType.ICU,
    WardType.IN_PATIENT,
    WardType.OUT_PATIENT,
    WardType.CHRONIC,
    WardType.EMERGENCY,
]


def _staff_code(uid: UUID) -> str:
    """Derive a deterministic staff code from a UUID, e.g. 'CPY-10023'."""
    return f"CPY-{str(uid).replace('-', '')[-5:].upper()}"


def _patient_code(uid: UUID) -> str:
    """Derive a deterministic patient reference code from a UUID."""
    return f"CPY-{str(uid).replace('-', '')[-6:].upper()}"


def _dec(value) -> Decimal:
    """Safely convert an annotated aggregate value to Decimal."""
    if value is None:
        return Decimal("0.00")
    return Decimal(str(value)).quantize(Decimal("0.01"))


def _fmt(value) -> str:
    return f"{_dec(value):.2f}"


# ---------------------------------------------------------------------------
# Existing clerk dashboard service (unchanged)
# ---------------------------------------------------------------------------

class DashboardService:

    async def get_summary(self, hospital: Hospital) -> dict:
        # redis = await get_redis()
        # cache_key = f"dashboard:summary:{hospital.id}"

        # cached = await redis.get(cache_key)
        # if cached:
        #     return json.loads(cached)

        today_start = datetime.now(ZoneInfo("Africa/Lagos")).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)

        total_successful = await Transaction.filter(
            hospital=hospital, status__in=[TransactionStatus.SUCCESS, TransactionStatus.RECONCILED]
        ).count()

        total_admission = await AdmissionPatient.filter(hospital=hospital).count()
        total_walk_in = await WalkInPatient.filter(hospital=hospital).count()

        pending = (
            await AdmissionPatient.filter(hospital=hospital, paid=False).count()
            + await WalkInPatient.filter(hospital=hospital, paid=False).count()
        )

        paid_today_qs = Transaction.filter(
            hospital=hospital,
            status__in=[TransactionStatus.SUCCESS, TransactionStatus.RECONCILED],
            created_at__gte=today_start,
        )
        print("this is paid_today_qs: ", paid_today_qs)
        rows = await paid_today_qs.annotate(total=Sum("amount")).values("total")
        amount_today = rows[0]["total"].quantize(Decimal("0.01")) if rows and rows[0]["total"] is not None else Decimal("0.00")
        print("amount_today", amount_today)
        result = {
            "total_successful_payments": total_successful,
            "total_admission_patients": total_admission,
            "total_walk_in_patients": total_walk_in,
            "pending_transactions": pending,
            "amount_paid_today": str(amount_today),
        }

        # await redis.setex(cache_key, CACHE_TTL, json.dumps(result, default=str))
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
        # redis = await get_redis()
        # cache_key = (
        #     f"dashboard:activities:{hospital.id}:{page}:{limit}:"
        #     f"{ward or ''}:{status or ''}:{date_from or ''}:{date_to or ''}:{his_number or ''}"
        # )

        # cached = await redis.get(cache_key)
        # if cached:
        #     return json.loads(cached)

        offset = (page - 1) * limit
        fetch_limit = offset + limit

        # --- admission transactions ---
        admission_filters: dict = {"hospital": hospital}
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

        admission_qs = Transaction.filter(
            **admission_filters, 
            status__in=[TransactionStatus.SUCCESS, TransactionStatus.RECONCILED]
            ).select_related("patient").order_by("-created_at")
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

        # --- walk-in transactions ---
        skip_walkins = ward is not None or his_number is not None
        if skip_walkins:
            walkin_total = 0
            walkin_items = []
        else:
            walkin_filters: dict = {"hospital": hospital}
            if status:
                walkin_filters["status"] = status
            if date_from:
                walkin_filters["created_at__gte"] = datetime.combine(date_from, datetime.min.time(), tzinfo=timezone.utc)
            if date_to:
                walkin_filters["created_at__lte"] = datetime.combine(date_to, datetime.max.time(), tzinfo=timezone.utc)

            walkin_qs = Transaction.filter(
                **walkin_filters,
                status__in=[TransactionStatus.SUCCESS, TransactionStatus.RECONCILED],
                walk_in_patient_id__isnull=False,
            ).select_related("walk_in_patient").order_by("-created_at")
            walkin_total = await walkin_qs.count()
            walkin_txns = await walkin_qs.limit(fetch_limit)

            walkin_items = [
                {
                    "patient_name": txn.walk_in_patient.patient_name if txn.walk_in_patient else txn.patient_name,
                    "ward": txn.walk_in_patient.patient_location if txn.walk_in_patient else "",
                    "amount": str(txn.amount),
                    "paid_at": txn.created_at,
                    "transaction_status": txn.status.value if hasattr(txn.status, "value") else txn.status,
                    "patient_type": "walk_in",
                    "his_number": None,
                }
                for txn in walkin_txns
            ]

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

        # await redis.setex(cache_key, CACHE_TTL, json.dumps(result, default=str))
        return result


# ---------------------------------------------------------------------------
# Admin dashboard service
# ---------------------------------------------------------------------------

class AdminDashboardService:
    """Business logic for the admin-only dashboard endpoints."""

    def _date_filters(self, date_from: Optional[date], date_to: Optional[date]) -> dict:
        """Build a Tortoise filter dict for created_at range."""
        filters: dict = {}
        if date_from:
            filters["created_at__gte"] = datetime.combine(date_from, datetime.min.time(), tzinfo=timezone.utc)
        if date_to:
            filters["created_at__lte"] = datetime.combine(date_to, datetime.max.time(), tzinfo=timezone.utc)
        return filters

    # ------------------------------------------------------------------
    # KPI summary cards
    # ------------------------------------------------------------------

    async def get_admin_summary(
        self,
        hospital: Hospital,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> dict:
        """Compute the four KPI cards for the admin dashboard header."""
        date_filters = self._date_filters(date_from, date_to)

        # --- 1. Total Transaction Volume (successful txns in range) ---
        vol_rows = await Transaction.filter(
            hospital=hospital,
            status__in=[TransactionStatus.SUCCESS, TransactionStatus.RECONCILED],
            **date_filters,
        ).annotate(total=Sum("amount")).values("total")
        total_volume = _fmt(vol_rows[0]["total"] if vol_rows else None)

        # --- 2. Total Transactions Made (all statuses in range) ---
        total_txns = await Transaction.filter(
            hospital=hospital,
            **date_filters,
        ).count()

        # --- 3. Total Patients (all time — patient counts don't filter by txn date) ---
        total_admission = await AdmissionPatient.filter(hospital=hospital).count()
        total_walk_in = await WalkInPatient.filter(hospital=hospital).count()

        # --- 4. Today's Transactions (always today, ignores date_from/to) ---
        today_start = datetime.now(ZoneInfo("Africa/Lagos")).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)

        today_rows = await Transaction.filter(
            hospital=hospital,
            status__in=[TransactionStatus.SUCCESS, TransactionStatus.RECONCILED],
            created_at__gte=today_start,
        ).annotate(total=Sum("amount")).values("total")
        today_amount = _fmt(today_rows[0]["total"] if today_rows else None)

        today_count = await Transaction.filter(
            hospital=hospital,
            status__in=[TransactionStatus.SUCCESS, TransactionStatus.RECONCILED],
            created_at__gte=today_start,
        ).count()

        admissions_today = await AdmissionPatient.filter(
            hospital=hospital,
            created_at__gte=today_start,
        ).count()

        return {
            "total_transaction_volume": total_volume,
            "total_transactions_made": total_txns,
            "total_patients": {
                "admission": total_admission,
                "walk_in": total_walk_in,
                "total": total_admission + total_walk_in,
            },
            "todays_transactions": {
                "amount": today_amount,
                "count": today_count,
                "admissions_today": admissions_today,
            },
        }

    # ------------------------------------------------------------------
    # Money-flow chart (stacked bar)
    # ------------------------------------------------------------------

    async def get_money_flow_chart(
        self,
        hospital: Hospital,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> dict:
        """
        Build the stacked bar chart data for 'How money is flowing in'.

        Groups successful transactions by ward and by day within the
        requested range (default: last 7 days).  Returns a list of date
        labels and per-ward amount series aligned to those labels.
        """
        # Default to last 7 days when no range given
        end = date_to or date.today()
        start = date_from or (end - timedelta(days=6))

        # Generate date labels for the range
        num_days = (end - start).days + 1
        all_dates = [start + timedelta(days=i) for i in range(num_days)]
        labels = [d.strftime("%a") if num_days <= 7 else d.strftime("%Y-%m-%d") for d in all_dates]

        # Fetch all successful transactions in range with patient ward info
        # We use select_related to get the ward from the admission patient
        txns = await Transaction.filter(
            hospital=hospital,
            status=TransactionStatus.SUCCESS,
            created_at__gte=datetime.combine(start, datetime.min.time(), tzinfo=timezone.utc),
            created_at__lte=datetime.combine(end, datetime.max.time(), tzinfo=timezone.utc),
            patient_id__isnull=False,
        ).select_related("patient")

        # Aggregate: {date_str: {ward: total_amount}}
        # Map date labels to index for efficient lookup
        date_index = {d.strftime("%Y-%m-%d"): i for i, d in enumerate(all_dates)}

        # Initialise series dict — zero-filled per label
        ward_series: dict[str, list[Decimal]] = {
            w.value: [Decimal("0.00")] * num_days for w in WARD_KEYS
        }

        for txn in txns:
            if txn.patient is None:
                continue
            ward = txn.patient.ward if hasattr(txn.patient, "ward") else None
            if ward is None:
                continue
            ward_val = ward.value if hasattr(ward, "value") else str(ward)
            txn_date = txn.created_at.astimezone(timezone.utc).date().strftime("%Y-%m-%d")
            idx = date_index.get(txn_date)
            if idx is not None and ward_val in ward_series:
                ward_series[ward_val][idx] += _dec(txn.amount)

        return {
            "labels": labels,
            "series": {
                "ICU": [_fmt(v) for v in ward_series[WardType.ICU.value]],
                "In_Patient": [_fmt(v) for v in ward_series[WardType.IN_PATIENT.value]],
                "Out_Patient": [_fmt(v) for v in ward_series[WardType.OUT_PATIENT.value]],
                "Chronic": [_fmt(v) for v in ward_series[WardType.CHRONIC.value]],
                "Emergency": [_fmt(v) for v in ward_series[WardType.EMERGENCY.value]],
            },
        }

    # ------------------------------------------------------------------
    # Ward performance (pie/donut)
    # ------------------------------------------------------------------

    async def get_ward_performance(
        self,
        hospital: Hospital,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> dict:
        """
        Build ward-level donut chart data.

        Aggregates successful transactions (which have an admission patient)
        by the patient's ward within the date range.
        """
        date_filters = self._date_filters(date_from, date_to)

        txns = await Transaction.filter(
            hospital=hospital,
            status=TransactionStatus.SUCCESS,
            patient_id__isnull=False,
            **date_filters,
        ).select_related("patient")

        ward_totals: dict[str, Decimal] = {w.value: Decimal("0.00") for w in WARD_KEYS}

        for txn in txns:
            if txn.patient is None:
                continue
            ward = txn.patient.ward
            ward_val = ward.value if hasattr(ward, "value") else str(ward)
            if ward_val in ward_totals:
                ward_totals[ward_val] += _dec(txn.amount)

        grand_total = sum(ward_totals.values())

        ward_items = []
        for w in WARD_KEYS:
            wv = w.value
            amt = ward_totals[wv]
            pct = float((amt / grand_total * 100).quantize(Decimal("0.1"))) if grand_total > 0 else 0.0
            ward_items.append({
                "ward": wv,
                "amount": _fmt(amt),
                "percentage": pct,
            })

        return {
            "total_collected": _fmt(grand_total),
            "wards": ward_items,
        }

    # ------------------------------------------------------------------
    # Recent Staff Activity table
    # ------------------------------------------------------------------

    async def get_staff_activity(
        self,
        hospital: Hospital,
        page: int = 1,
        limit: int = 20,
        ward: Optional[str] = None,
        role: Optional[str] = None,
        name: Optional[str] = None,
        email: Optional[str] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> dict:
        """
        Build the Recent Staff Activities table.

        Joins TeamMember → User → AdmissionPatient (filtered by date) and
        aggregates the total NGN collected and admission count per staff member.

        Filters:
        - ward: staff's assigned ward (TeamMember.ward)
        - role: staff role, 'admin' or 'clerk' (TeamMember.role)
        - name: partial match on User.name
        - email: partial match on TeamMember.email
        - date_from / date_to: filter AdmissionPatient.created_at
        """
        # Build TeamMember queryset filters
        member_filters: dict = {
            "hospital": hospital,
            "status": TeamMemberStatus.ACCEPTED,
        }
        if ward:
            member_filters["ward"] = ward
        if role:
            member_filters["role"] = role
        if email:
            member_filters["email__icontains"] = email

        # Fetch all matching members with their linked user
        members_qs = TeamMember.filter(**member_filters).select_related("user")

        if name:
            members_qs = members_qs.filter(user__name__icontains=name)

        all_members = await members_qs.order_by("user__name")
        total = len(all_members)

        # Paginate
        offset = (page - 1) * limit
        paged_members = all_members[offset: offset + limit]

        # For each staff member compute aggregates from AdmissionPatient
        date_filters_ap: dict = {}
        if date_from:
            date_filters_ap["created_at__gte"] = datetime.combine(date_from, datetime.min.time(), tzinfo=timezone.utc)
        if date_to:
            date_filters_ap["created_at__lte"] = datetime.combine(date_to, datetime.max.time(), tzinfo=timezone.utc)

        items = []
        for member in paged_members:
            user = member.user
            if user is None:
                continue

            # Count admissions handled by this clerk in the date range
            ap_qs = AdmissionPatient.filter(user=user, hospital=hospital, **date_filters_ap)
            admission_count = await ap_qs.count()

            # Fetch admission IDs to avoid unreliable FK traversal in Transaction query
            admission_ids = await ap_qs.values_list("id", flat=True)
            admission_id_set = list(admission_ids)

            # Sum of successful transactions on those admissions
            txn_rows = await Transaction.filter(
                hospital=hospital,
                status__in=[TransactionStatus.SUCCESS, TransactionStatus.RECONCILED],
                patient_id__in=admission_id_set,
                **({
                    "created_at__gte": date_filters_ap["created_at__gte"]
                } if "created_at__gte" in date_filters_ap else {}),
                **({
                    "created_at__lte": date_filters_ap["created_at__lte"]
                } if "created_at__lte" in date_filters_ap else {}),
            ).annotate(total=Sum("amount")).values("total")

            amount_received = _fmt(txn_rows[0]["total"] if txn_rows else None)

            items.append({
                "staff_id": member.id,
                "staff_name": user.name or user.email,
                "email": member.email,
                "role": member.role.value if hasattr(member.role, "value") else str(member.role),
                "ward": member.ward.value if member.ward and hasattr(member.ward, "value") else (str(member.ward) if member.ward else None),
                "amount_received": amount_received,
                "admission_count": admission_count,
            })

        return {
            "items": items,
            "total": total,
            "page": page,
            "limit": limit,
        }

    # ------------------------------------------------------------------
    # Staff Details page
    # ------------------------------------------------------------------

    async def get_staff_details(
        self,
        hospital: Hospital,
        staff_id: UUID,
        history_page: int = 1,
        history_limit: int = 20,
        history_date_from: Optional[date] = None,
        history_date_to: Optional[date] = None,
        history_ward: Optional[str] = None,
    ) -> dict:
        """
        Full staff details page data.

        Loads the TeamMember + User, computes overview stats, and returns
        paginated admission history with per-row transaction status.
        """
        from fastapi import HTTPException
        from fastapi import status as http_status

        member = await TeamMember.get_or_none(
            id=staff_id,
            hospital=hospital,
            status=TeamMemberStatus.ACCEPTED,
        ).select_related("user")

        if not member or not member.user:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Staff member not found",
            )

        user: User = member.user
        today_start = datetime.now(ZoneInfo("Africa/Lagos")).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)

        # --- Overview stats ---
        total_admissions = await AdmissionPatient.filter(user=user, hospital=hospital).count()

        admission_ids = await AdmissionPatient.filter(
            user=user, hospital=hospital
        ).values_list("id", flat=True)
        admission_id_set = list(admission_ids)

        total_amount_rows = await Transaction.filter(
            hospital=hospital,
            status__in=[TransactionStatus.SUCCESS, TransactionStatus.RECONCILED],
            patient_id__in=admission_id_set,
        ).annotate(total=Sum("amount")).values("total")
        total_amount_collected = _fmt(total_amount_rows[0]["total"] if total_amount_rows else None)

        admissions_today = await AdmissionPatient.filter(
            user=user,
            hospital=hospital,
            created_at__gte=today_start,
        ).count()

        # --- Admission history (paginated, filterable) ---
        history_filters: dict = {"user": user, "hospital": hospital}
        if history_ward:
            history_filters["ward"] = history_ward
        if history_date_from:
            history_filters["created_at__gte"] = datetime.combine(history_date_from, datetime.min.time(), tzinfo=timezone.utc)
        if history_date_to:
            history_filters["created_at__lte"] = datetime.combine(history_date_to, datetime.max.time(), tzinfo=timezone.utc)

        history_offset = (history_page - 1) * history_limit
        history_qs = AdmissionPatient.filter(**history_filters).order_by("-created_at")
        history_total = await history_qs.count()
        history_patients = await history_qs.offset(history_offset).limit(history_limit)

        # Fetch all transactions for these patients (each transaction = one row)
        patient_ids = [p.id for p in history_patients]
        txn_by_admission: dict[UUID, list[dict]] = {}
        if patient_ids:
            all_txns = await Transaction.filter(
                patient_id__in=patient_ids,
            ).select_related("patient").order_by("-patient__created_at", "-created_at")

            for txn in all_txns:
                pid = txn.patient_id
                if pid not in txn_by_admission:
                    txn_by_admission[pid] = []
                txn_by_admission[pid].append({
                    "date": txn.created_at,
                    "amount": str(txn.amount),
                    "status": txn.status.value if hasattr(txn.status, "value") else str(txn.status),
                })

        admission_history_items = []
        for p in history_patients:
            txns = txn_by_admission.get(p.id, [])
            if txns:
                for txn_data in txns:
                    admission_history_items.append({
                        "date": p.created_at,
                        "patient_name": p.full_name,
                        "patient_code": _patient_code(p.id),
                        "ward": p.ward.value if hasattr(p.ward, "value") else str(p.ward),
                        "amount": _fmt(p.amount),
                        "paid_amount": txn_data["amount"],
                        "payment_date": txn_data["date"],
                        "status": txn_data["status"],
                    })
            else:
                admission_history_items.append({
                    "date": p.created_at,
                    "patient_name": p.full_name,
                    "patient_code": _patient_code(p.id),
                    "ward": p.ward.value if hasattr(p.ward, "value") else str(p.ward),
                    "amount": _fmt(p.amount),
                    "paid_amount": "0.00",
                    "payment_date": None,
                    "status": "pending",
                })

        # --- Ward summary ---
        ward_summary = []
        for ward_type in WARD_KEYS:
            wv = ward_type.value
            ward_admission_ids = await AdmissionPatient.filter(
                user=user, hospital=hospital, ward=ward_type
            ).values_list("id", flat=True)
            ward_patients = len(ward_admission_ids)

            if ward_patients == 0:
                continue

            ward_txn_rows = await Transaction.filter(
                hospital=hospital,
                status__in=[TransactionStatus.SUCCESS, TransactionStatus.RECONCILED],
                patient_id__in=list(ward_admission_ids),
            ).annotate(total=Sum("amount")).values("total")
            ward_total = _fmt(ward_txn_rows[0]["total"] if ward_txn_rows else None)

            ward_summary.append({
                "ward": wv,
                "count": ward_patients,
                "total_amount": ward_total,
            })

        return {
            "staff_info": {
                "staff_id": member.id,
                "staff_code": _staff_code(member.id),
                "name": user.name,
                "email": member.email,
                "phone_number": user.phone_number,
                "role": member.role.value if hasattr(member.role, "value") else str(member.role),
                "ward": member.ward.value if member.ward and hasattr(member.ward, "value") else (str(member.ward) if member.ward else None),
                "date_joined": member.accepted_at or member.created_at,
                "is_active": user.is_active,
            },
            "overview": {
                "total_admissions": total_admissions,
                "total_amount_collected": total_amount_collected,
                "admissions_today": admissions_today,
                "last_active": user.updated_at,
            },
            "login_activity": {
                # No dedicated login-audit table yet — using updated_at as proxy
                "last_login": user.updated_at,
                "total_logins": 0,
            },
            "admission_history": {
                "items": admission_history_items,
                "total": len(admission_history_items),
                "page": history_page,
                "limit": history_limit,
            },
            "ward_summary": ward_summary,
        }


__all__ = ["DashboardService", "AdminDashboardService"]
