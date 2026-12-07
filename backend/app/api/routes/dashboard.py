from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession
from app.schemas.dashboard import DashboardSummary, SalesPerformance
from app.services import dashboard_service

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def summary(db: DbSession, _: CurrentUser) -> DashboardSummary:
    return dashboard_service.get_summary(db)


@router.get("/sales", response_model=SalesPerformance)
def sales(db: DbSession, _: CurrentUser, months: int = Query(default=6, ge=1, le=24)) -> SalesPerformance:
    return dashboard_service.get_sales_performance(db, months)
