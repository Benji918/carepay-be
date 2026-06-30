from pydantic import BaseModel
from datetime import datetime
from typing import Optional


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


__all__ = [
    'DashboardSummary',
    'ActivityItem',
    'ActivityList',
    'DashboardResponse',
]
