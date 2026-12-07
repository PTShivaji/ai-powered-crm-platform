"""Dashboard and pipeline aggregations. All figures are computed from the database."""

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.enums import OPEN_STAGES, STAGE_PROBABILITY, values, LeadStatus, OpportunityStage
from app.models import Activity, Customer, Lead, Opportunity
from app.schemas.dashboard import DashboardSummary, MonthlySales, RecentActivity, SalesPerformance, StatusCount
from app.schemas.opportunity import PipelineSummary, StageSummary
from app.services.common import as_utc, utcnow

TWO_PLACES = Decimal("0.01")


def _pct(numerator: int, denominator: int) -> float:
    return round(numerator * 100 / denominator, 1) if denominator else 0.0


def get_summary(db: Session) -> DashboardSummary:
    total_customers = db.scalar(select(func.count(Customer.id))) or 0
    active_customers = db.scalar(select(func.count(Customer.id)).where(Customer.status == "active")) or 0

    lead_counts = dict(db.execute(select(Lead.status, func.count(Lead.id)).group_by(Lead.status)).all())
    total_leads = sum(lead_counts.values())
    converted = lead_counts.get("converted", 0)
    open_leads = sum(lead_counts.get(s, 0) for s in ("new", "contacted", "qualified"))

    stage_rows = db.execute(
        select(Opportunity.stage, func.count(Opportunity.id), func.coalesce(func.sum(Opportunity.value), 0)).group_by(
            Opportunity.stage
        )
    ).all()
    by_stage = {stage: (count, Decimal(total)) for stage, count, total in stage_rows}
    active_opps = sum(by_stage.get(s, (0, 0))[0] for s in OPEN_STAGES)
    pipeline_value = sum((by_stage.get(s, (0, Decimal(0)))[1] for s in OPEN_STAGES), Decimal(0))
    won_count, won_value = by_stage.get("won", (0, Decimal(0)))
    lost_count, _ = by_stage.get("lost", (0, Decimal(0)))

    now = utcnow()
    overdue = (
        db.scalar(
            select(func.count(Activity.id)).where(
                Activity.status.in_(("pending", "in_progress")), Activity.due_date < now
            )
        )
        or 0
    )

    recent = db.scalars(
        select(Activity).options(joinedload(Activity.customer)).order_by(Activity.updated_at.desc()).limit(8)
    ).all()

    return DashboardSummary(
        total_customers=total_customers,
        active_customers=active_customers,
        total_leads=total_leads,
        open_leads=open_leads,
        active_opportunities=active_opps,
        pipeline_value=pipeline_value.quantize(TWO_PLACES),
        won_deals=won_count,
        won_value=Decimal(won_value).quantize(TWO_PLACES),
        lost_deals=lost_count,
        conversion_rate=_pct(converted, total_leads),
        win_rate=_pct(won_count, won_count + lost_count),
        overdue_activities=overdue,
        lead_status_distribution=[
            StatusCount(status=s, count=lead_counts.get(s, 0)) for s in values(LeadStatus)
        ],
        recent_activities=[
            RecentActivity(
                id=a.id,
                title=a.title,
                type=a.type,
                status=a.status,
                priority=a.priority,
                customer_id=a.customer_id,
                customer_name=a.customer.name if a.customer else None,
                due_date=a.due_date,
                updated_at=a.updated_at,
            )
            for a in recent
        ],
    )


def _month_starts(months: int, today: date) -> list[date]:
    """First day of each of the last `months` months, oldest first, including the current month."""
    result = []
    year, month = today.year, today.month
    for _ in range(months):
        result.append(date(year, month, 1))
        month -= 1
        if month == 0:
            month, year = 12, year - 1
    return list(reversed(result))


def get_sales_performance(db: Session, months: int = 6) -> SalesPerformance:
    today = utcnow().date()
    starts = _month_starts(months, today)
    buckets = {d.strftime("%Y-%m"): {"won_value": Decimal(0), "won_count": 0, "lost_count": 0} for d in starts}

    closed = db.execute(
        select(Opportunity.stage, Opportunity.value, Opportunity.closed_at).where(
            Opportunity.stage.in_(("won", "lost")), Opportunity.closed_at.is_not(None)
        )
    ).all()
    for stage, value, closed_at in closed:
        key = as_utc(closed_at).strftime("%Y-%m")
        if key not in buckets:
            continue
        if stage == "won":
            buckets[key]["won_value"] += Decimal(value)
            buckets[key]["won_count"] += 1
        else:
            buckets[key]["lost_count"] += 1

    month_rows = [
        MonthlySales(
            month=d.strftime("%Y-%m"),
            label=d.strftime("%b %Y"),
            won_value=buckets[d.strftime("%Y-%m")]["won_value"].quantize(TWO_PLACES),
            won_count=buckets[d.strftime("%Y-%m")]["won_count"],
            lost_count=buckets[d.strftime("%Y-%m")]["lost_count"],
        )
        for d in starts
    ]
    return SalesPerformance(
        months=month_rows, total_won_value=sum((m.won_value for m in month_rows), Decimal(0)).quantize(TWO_PLACES)
    )


def get_pipeline_summary(db: Session) -> PipelineSummary:
    rows = db.execute(
        select(Opportunity.stage, func.count(Opportunity.id), func.coalesce(func.sum(Opportunity.value), 0)).group_by(
            Opportunity.stage
        )
    ).all()
    by_stage = {stage: (count, Decimal(total)) for stage, count, total in rows}
    stages = []
    for stage in values(OpportunityStage):
        count, total = by_stage.get(stage, (0, Decimal(0)))
        weighted = (total * Decimal(str(STAGE_PROBABILITY[stage]))).quantize(TWO_PLACES)
        stages.append(StageSummary(stage=stage, count=count, total_value=total.quantize(TWO_PLACES), weighted_value=weighted))
    open_stages = [s for s in stages if s.stage in OPEN_STAGES]
    return PipelineSummary(
        stages=stages,
        open_count=sum(s.count for s in open_stages),
        open_value=sum((s.total_value for s in open_stages), Decimal(0)),
        weighted_forecast=sum((s.weighted_value for s in open_stages), Decimal(0)),
        won_value=next(s.total_value for s in stages if s.stage == "won"),
        lost_value=next(s.total_value for s in stages if s.stage == "lost"),
    )
