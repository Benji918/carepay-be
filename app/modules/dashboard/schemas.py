from pydantic import BaseModel
from datetime import datetime
from typing import Optional
from uuid import UUID


# ---------------------------------------------------------------------------
# Existing clerk dashboard schemas (unchanged)
# ---------------------------------------------------------------------------

class DashboardSummary(BaseModel):
    total_successful_payments: int
    total_admission_patients: int
    total_walk_in_patients: int
    pending_transactions: int
    amount_paid_today: str


class ActivityItem(BaseModel):
    patient_name: str
    ward: Optional[str]
    amount: str
    paid_at: Optional[datetime]
    transaction_status: str
    patient_type: str
    his_number: Optional[str]


class ActivityList(BaseModel):
    items: list[ActivityItem]
    total: int
    page: int
    limit: int


class DashboardResponse(BaseModel):
    summary: DashboardSummary
    activities: ActivityList


# ---------------------------------------------------------------------------
# Admin dashboard — KPI summary cards
# ---------------------------------------------------------------------------

class PatientBreakdown(BaseModel):
    """Breakdown of patient types for the 'Total Patients' KPI card."""
    admission: int
    walk_in: int
    total: int


class TodaysTransactions(BaseModel):
    """Data for the 'Today's Transactions' KPI card."""
    amount: str
    """Total NGN received today (success txns)."""
    count: int
    """Number of successful transactions today."""
    admissions_today: int
    """Number of admission patients created today."""


class AdminSummary(BaseModel):
    """
    Four KPI cards shown at the top of the admin dashboard.

    - total_transaction_volume: total NGN received across all time (or date range)
    - total_transactions_made: count of all transactions in range
    - total_patients: admission + walk-in breakdown
    - todays_transactions: today-specific stats (always uses today, ignores date range)
    """
    total_transaction_volume: str
    """Total NGN amount of successful transactions. e.g. '847200.00'"""
    total_transactions_made: int
    """Total number of transactions (all statuses) in the selected date range."""
    total_patients: PatientBreakdown
    """Total number of patients (admission + walk-in)."""
    todays_transactions: TodaysTransactions
    """Today's transaction summary — always reflects the current calendar day."""


# ---------------------------------------------------------------------------
# Admin dashboard — Money-flow chart (stacked bar)
# ---------------------------------------------------------------------------

class MoneyFlowSeries(BaseModel):
    """
    Per-ward daily amounts for the stacked bar chart.

    Each key is a ward name; each value is a list aligned to ``labels``.
    e.g. { "ICU": [350000, 0, 125000], "Emergency": [600000, 200000, 0] }
    """
    ICU: list[str]
    In_Patient: list[str]
    Out_Patient: list[str]
    Chronic: list[str]
    Emergency: list[str]

    class Config:
        populate_by_name = True


class MoneyFlowChart(BaseModel):
    """
    Data for the 'How money is flowing in' stacked bar chart.

    ``labels`` are date strings aligned 1-to-1 with each ward series list.
    Frontend maps labels → x-axis, series ward values → stacked bars.
    """
    labels: list[str]
    """Date labels, e.g. ['Mon', 'Tue', 'Wed'] or ['2026-06-01', ...]"""
    series: MoneyFlowSeries
    """Per-ward NGN amounts aligned to labels."""


# ---------------------------------------------------------------------------
# Admin dashboard — Ward performance (pie/donut)
# ---------------------------------------------------------------------------

class WardPerformanceItem(BaseModel):
    """A single slice of the ward performance donut chart."""
    ward: str
    amount: str
    """NGN amount collected for this ward in the date range."""
    percentage: float
    """Percentage of total collected (0–100)."""


class WardPerformance(BaseModel):
    """
    Data for the 'Ward performance' donut chart.

    ``total_collected`` is the sum across all wards; frontend renders it
    in the centre of the donut. Each ``wards`` item is one slice.
    """
    total_collected: str
    wards: list[WardPerformanceItem]


# ---------------------------------------------------------------------------
# Admin dashboard — Recent Staff Activity table
# ---------------------------------------------------------------------------

class StaffActivityItem(BaseModel):
    """One row in the 'Recent Staff Activities' table."""
    staff_id: UUID
    staff_name: str
    email: str
    role: str
    """'admin' or 'clerk'"""
    ward: Optional[str]
    """Ward the staff member is assigned to."""
    amount_received: str
    """Total NGN collected by this staff member in the date range."""
    admission_count: int
    """Number of admissions handled by this staff member in the date range."""


class StaffActivityList(BaseModel):
    items: list[StaffActivityItem]
    total: int
    page: int
    limit: int


# ---------------------------------------------------------------------------
# Admin dashboard — combined response
# ---------------------------------------------------------------------------

class AdminDashboardResponse(BaseModel):
    """
    Full response for GET /dashboard/admin.

    Sections:
    - summary: 4 KPI cards
    - money_flow_chart: stacked bar chart data
    - ward_performance: donut chart data
    - staff_activity: paginated staff table with filters
    """
    summary: AdminSummary
    money_flow_chart: MoneyFlowChart
    ward_performance: WardPerformance
    staff_activity: StaffActivityList


# ---------------------------------------------------------------------------
# Staff Details page schemas
# ---------------------------------------------------------------------------

class StaffInfo(BaseModel):
    """Profile header shown at the top of the Staff Details page."""
    staff_id: UUID
    staff_code: str
    """e.g. 'CPY-10023' — derived from the last 5 hex digits of the UUID."""
    name: Optional[str]
    email: str
    phone_number: Optional[str]
    role: str
    ward: Optional[str]
    date_joined: datetime
    is_active: bool


class StaffOverview(BaseModel):
    """Four overview metric boxes on the Staff Details page."""
    total_admissions: int
    """Total admission patients ever handled by this staff member."""
    total_amount_collected: str
    """Total NGN collected from admission patients handled by this staff."""
    admissions_today: int
    """Admission patients created today by this staff member."""
    last_active: Optional[datetime]
    """Proxy: User.updated_at — last time the user record was modified."""


class StaffLoginActivity(BaseModel):
    """Login activity section on the Staff Details page."""
    last_login: Optional[datetime]
    """Proxy: User.updated_at (no dedicated last_login field currently)."""
    total_logins: int
    """Placeholder — always 0 until a login-audit table is added."""


class AdmissionHistoryItem(BaseModel):
    """One row in the Admission History tab of Staff Details."""
    date: datetime
    patient_name: str
    patient_code: str
    """e.g. 'CPY-100011' — derived from last 5 hex digits of patient UUID."""
    ward: str
    amount: str
    status: str
    """Transaction status: 'success', 'pending', 'failed', etc."""


class AdmissionHistoryList(BaseModel):
    items: list[AdmissionHistoryItem]
    total: int
    page: int
    limit: int


class WardSummaryItem(BaseModel):
    """One row in the Ward Summary tab of Staff Details."""
    ward: str
    count: int
    """Number of admissions in this ward."""
    total_amount: str
    """Total NGN collected from this ward."""


class StaffDetailsResponse(BaseModel):
    """
    Full response for GET /dashboard/admin/staff/{staff_id}.

    Sections:
    - staff_info: profile header
    - overview: four metric boxes
    - login_activity: last login + total logins
    - admission_history: paginated table with date/ward/amount/status
    - ward_summary: per-ward breakdown (Ward Summary tab)
    """
    staff_info: StaffInfo
    overview: StaffOverview
    login_activity: StaffLoginActivity
    admission_history: AdmissionHistoryList
    ward_summary: list[WardSummaryItem]


__all__ = [
    # Clerk dashboard
    'DashboardSummary',
    'ActivityItem',
    'ActivityList',
    'DashboardResponse',
    # Admin dashboard
    'PatientBreakdown',
    'TodaysTransactions',
    'AdminSummary',
    'MoneyFlowSeries',
    'MoneyFlowChart',
    'WardPerformanceItem',
    'WardPerformance',
    'StaffActivityItem',
    'StaffActivityList',
    'AdminDashboardResponse',
    # Staff details
    'StaffInfo',
    'StaffOverview',
    'StaffLoginActivity',
    'AdmissionHistoryItem',
    'AdmissionHistoryList',
    'WardSummaryItem',
    'StaffDetailsResponse',
]
