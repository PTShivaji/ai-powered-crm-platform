from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel


class StatusCount(BaseModel):
    status: str
    count: int


class RecentActivity(BaseModel):
    id: int
    title: str
    type: str
    status: str
    priority: str
    customer_id: int | None
    customer_name: str | None
    due_date: datetime | None
    updated_at: datetime


class DashboardSummary(BaseModel):
    total_customers: int
    active_customers: int
    total_leads: int
    open_leads: int
    active_opportunities: int
    pipeline_value: Decimal
    won_deals: int
    won_value: Decimal
    lost_deals: int
    conversion_rate: float  # converted leads / total leads, %
    win_rate: float  # won / (won + lost), %
    overdue_activities: int
    lead_status_distribution: list[StatusCount]
    recent_activities: list[RecentActivity]


class MonthlySales(BaseModel):
    month: str  # YYYY-MM
    label: str  # e.g. "Jan 2026"
    won_value: Decimal
    won_count: int
    lost_count: int


class SalesPerformance(BaseModel):
    months: list[MonthlySales]
    total_won_value: Decimal
