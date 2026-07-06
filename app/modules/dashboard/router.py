from datetime import date
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, HTTPException, status
from tortoise.expressions import Q

from app.modules.auth.models import User
from app.modules.auth.service import AuthService, RBAC
from app.modules.hospitals.models import Hospital
from app.modules.team_members.models import TeamMemberStatus
from app.modules.dashboard.service import DashboardService, AdminDashboardService
from app.modules.dashboard.schemas import DashboardResponse, AdminDashboardResponse, StaffDetailsResponse

router = APIRouter(prefix="/dashboard", tags=["dashboard"])
auth_service = AuthService()
rbac = RBAC()
service = DashboardService()
admin_service = AdminDashboardService()


# ---------------------------------------------------------------------------
# Helper: resolve the hospital for any authenticated user (admin or clerk)
# ---------------------------------------------------------------------------

async def _resolve_hospital(current_user: User) -> Hospital:
    hospital = await Hospital.filter(
        Q(user_id=current_user.id) |
        Q(team_members__user_id=current_user.id, team_members__status=TeamMemberStatus.ACCEPTED)
    ).first()
    if not hospital:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User is not associated with any hospital",
        )
    return hospital


# ---------------------------------------------------------------------------
# Clerk dashboard (existing — unchanged)
# ---------------------------------------------------------------------------

@router.get("", response_model=DashboardResponse)
async def get_dashboard(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    ward: Optional[str] = Query(None, description="Filter by ward (Admission patients only)"),
    status: Optional[str] = Query(None, description="Filter by transaction status (success, pending, etc.)"),
    date_from: Optional[date] = Query(None, description="Filter from date (YYYY-MM-DD)"),
    date_to: Optional[date] = Query(None, description="Filter to date (YYYY-MM-DD)"),
    his_number: Optional[str] = Query(None, description="Filter by HIS number (Admission patients only)"),
    current_user: User = Depends(auth_service.get_current_user),
):
    """
    Clerk dashboard with summary stats and paginated activity feed.

    Returns:
    - **summary**: Top-level KPIs (successful payments, patient counts, pending txn, amount paid today).
    - **activities**: Sorted activity feed (admission + walk-in) with filters.
    """
    hospital = await _resolve_hospital(current_user)
    summary = await service.get_summary(hospital)
    activities = await service.get_activities(
        hospital, page, limit, ward, status, date_from, date_to, his_number,
    )
    return {"summary": summary, "activities": activities}


# ---------------------------------------------------------------------------
# Admin dashboard — main overview
# ---------------------------------------------------------------------------

@router.get(
    "/admin",
    response_model=AdminDashboardResponse,
    summary="Admin Dashboard Overview",
    description="""
Admin-only endpoint that returns the full dashboard:

**KPI Cards**
- `summary.total_transaction_volume` — total NGN received (success txns)
- `summary.total_transactions_made` — count of all transactions
- `summary.total_patients` — `{ admission, walk_in, total }`
- `summary.todays_transactions` — `{ amount, count, admissions_today }` (always today)

**Charts**
- `money_flow_chart` — stacked bar chart: `{ labels, series: { ICU, In_Patient, Out_Patient, Chronic, Emergency } }`
- `ward_performance` — donut chart: `{ total_collected, wards: [{ ward, amount, percentage }] }`

**Staff Activity Table**
- `staff_activity.items` — list of staff with `{ staff_id, staff_name, email, role, ward, amount_received, admission_count }`
- Supports filters: `ward`, `role`, `name`, `email`, `date_from`, `date_to`, `page`, `limit`
""",
)
async def get_admin_dashboard(
    # Date range (applies to summary, charts, and staff activity)
    date_from: Optional[date] = Query(None, description="Start date filter (YYYY-MM-DD)"),
    date_to: Optional[date] = Query(None, description="End date filter (YYYY-MM-DD)"),
    # Staff activity table filters
    ward: Optional[str] = Query(None, description="Filter staff by assigned ward (e.g. ICU, Emergency, In-Patient)"),
    role: Optional[str] = Query(None, description="Filter staff by role: 'admin' or 'clerk'"),
    name: Optional[str] = Query(None, description="Filter staff by name (partial match)"),
    email: Optional[str] = Query(None, description="Filter staff by email (partial match)"),
    page: int = Query(1, ge=1, description="Page number for staff activity table"),
    limit: int = Query(20, ge=1, le=100, description="Items per page for staff activity table"),
    # Auth
    hospital: Hospital = Depends(rbac.require_hospital_admin),
):
    """
    Admin-only dashboard. Requires admin role.

    Returns KPI cards, chart data (money flow + ward performance),
    and a paginated + filterable staff activity table all in one response.
    """
    summary = await admin_service.get_admin_summary(hospital, date_from, date_to)
    money_flow = await admin_service.get_money_flow_chart(hospital, date_from, date_to)
    ward_perf = await admin_service.get_ward_performance(hospital, date_from, date_to)
    staff_activity = await admin_service.get_staff_activity(
        hospital,
        page=page,
        limit=limit,
        ward=ward,
        role=role,
        name=name,
        email=email,
        date_from=date_from,
        date_to=date_to,
    )

    return {
        "summary": summary,
        "money_flow_chart": money_flow,
        "ward_performance": ward_perf,
        "staff_activity": staff_activity,
    }


# ---------------------------------------------------------------------------
# Admin dashboard — Staff Details page
# ---------------------------------------------------------------------------

@router.get(
    "/admin/staff/{staff_id}",
    response_model=StaffDetailsResponse,
    summary="Staff Details",
    description="""
Admin-only endpoint for the Staff Details page.

**Profile Header** (`staff_info`)
- Name, email, phone, role, ward, date joined, active status, staff code

**Overview Boxes** (`overview`)
- `total_admissions`, `total_amount_collected`, `admissions_today`, `last_active`

**Login Activity** (`login_activity`)
- `last_login` (proxy: User.updated_at), `total_logins`

**Admission History** (`admission_history`) — paginated, filterable
- Columns: date, patient_name, patient_code, ward, amount, status
- Filters: `history_date_from`, `history_date_to`, `history_ward`, `history_page`, `history_limit`

**Ward Summary** (`ward_summary`)
- Per-ward breakdown: `{ ward, count, total_amount }`
""",
)
async def get_staff_details(
    staff_id: UUID,
    history_page: int = Query(1, ge=1, description="Page number for admission history"),
    history_limit: int = Query(20, ge=1, le=100, description="Items per page for admission history"),
    history_date_from: Optional[date] = Query(None, description="Filter admission history from date (YYYY-MM-DD)"),
    history_date_to: Optional[date] = Query(None, description="Filter admission history to date (YYYY-MM-DD)"),
    history_ward: Optional[str] = Query(None, description="Filter admission history by ward"),
    hospital: Hospital = Depends(rbac.require_hospital_admin),
):
    """
    Full staff details page. Requires admin role.

    ``staff_id`` is the TeamMember UUID (the ``staff_id`` field in the
    staff activity table response).
    """
    return await admin_service.get_staff_details(
        hospital=hospital,
        staff_id=staff_id,
        history_page=history_page,
        history_limit=history_limit,
        history_date_from=history_date_from,
        history_date_to=history_date_to,
        history_ward=history_ward,
    )
