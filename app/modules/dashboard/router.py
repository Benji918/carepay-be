from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Query
from app.modules.auth.service import AuthService, RBAC
from app.modules.hospitals.models import Hospital
from app.modules.dashboard.service import DashboardService
from app.modules.dashboard.schemas import DashboardResponse

router = APIRouter(prefix="/dashboard", tags=["dashboard"])
auth_service = AuthService()
rbac = RBAC()
service = DashboardService()


@router.get("", response_model=DashboardResponse)
async def get_dashboard(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    ward: Optional[str] = Query(None, description="Filter by ward (Admission patients only)"),
    status: Optional[str] = Query(None, description="Filter by transaction status (success, pending, etc.)"),
    date_from: Optional[date] = Query(None, description="Filter from date (YYYY-MM-DD)"),
    date_to: Optional[date] = Query(None, description="Filter to date (YYYY-MM-DD)"),
    his_number: Optional[str] = Query(None, description="Filter by HIS number (Admission patients only)"),
    hospital: Hospital = Depends(rbac.require_hospital_access),
):
    """Dashboard with summary stats and paginated activity feed.

    Returns:
    - **summary**: Top-level KPIs (successful payments, patient counts, pending txn, amount paid today).
    - **activities**: Sorted activity feed (admission + walk-in) with filters.
    """
    summary = await service.get_summary(hospital)
    activities = await service.get_activities(
        hospital, page, limit, ward, status, date_from, date_to, his_number,
    )
    return {"summary": summary, "activities": activities}
