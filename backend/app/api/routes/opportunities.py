from fastapi import APIRouter, Query, Response, status
from sqlalchemy import or_, select
from sqlalchemy.orm import joinedload

from app.api.deps import CurrentUser, DbSession, ManagerOrAdmin
from app.core.enums import CLOSED_STAGES, OpportunityStage
from app.models import Customer, Opportunity
from app.schemas.opportunity import OpportunityCreate, OpportunityOut, OpportunityUpdate, PipelineSummary
from app.services import dashboard_service
from app.services.common import apply_update, ensure_customer, ensure_user, escape_like, get_or_404, utcnow

router = APIRouter(prefix="/opportunities", tags=["opportunities"])


def _sync_closed_at(opp: Opportunity, previous_stage: str | None) -> None:
    """closed_at records when a deal was won/lost; it drives monthly sales reporting."""
    if opp.stage in CLOSED_STAGES and (previous_stage not in CLOSED_STAGES or opp.closed_at is None):
        opp.closed_at = utcnow()
    elif opp.stage not in CLOSED_STAGES:
        opp.closed_at = None


def _load(db: DbSession, opp_id: int) -> Opportunity:
    return db.scalar(
        select(Opportunity)
        .options(joinedload(Opportunity.customer), joinedload(Opportunity.owner))
        .where(Opportunity.id == opp_id)
    )


@router.get("", response_model=list[OpportunityOut])
def list_opportunities(
    db: DbSession,
    _: CurrentUser,
    search: str | None = Query(default=None, max_length=100),
    stage: OpportunityStage | None = None,
    customer_id: int | None = None,
    owner_id: int | None = None,
    limit: int = Query(default=500, ge=1, le=1000),
) -> list[Opportunity]:
    stmt = select(Opportunity).join(Opportunity.customer)
    if search:
        term = f"%{escape_like(search.strip())}%"
        stmt = stmt.where(or_(Opportunity.title.ilike(term, escape="\\"), Customer.name.ilike(term, escape="\\"), Customer.company.ilike(term, escape="\\")))
    if stage:
        stmt = stmt.where(Opportunity.stage == stage)
    if customer_id is not None:
        stmt = stmt.where(Opportunity.customer_id == customer_id)
    if owner_id is not None:
        stmt = stmt.where(Opportunity.owner_id == owner_id)
    stmt = stmt.options(joinedload(Opportunity.customer), joinedload(Opportunity.owner)).order_by(
        Opportunity.updated_at.desc()
    )
    return list(db.scalars(stmt.limit(limit)))


@router.get("/summary", response_model=PipelineSummary)
def pipeline_summary(db: DbSession, _: CurrentUser) -> PipelineSummary:
    return dashboard_service.get_pipeline_summary(db)


@router.post("", response_model=OpportunityOut, status_code=status.HTTP_201_CREATED)
def create_opportunity(body: OpportunityCreate, db: DbSession, _: CurrentUser) -> Opportunity:
    ensure_customer(db, body.customer_id)
    ensure_user(db, body.owner_id, "owner_id")
    opp = Opportunity(**body.model_dump())
    _sync_closed_at(opp, None)
    db.add(opp)
    db.commit()
    return _load(db, opp.id)


@router.get("/{opp_id}", response_model=OpportunityOut)
def get_opportunity(opp_id: int, db: DbSession, _: CurrentUser) -> Opportunity:
    get_or_404(db, Opportunity, opp_id, "Opportunity")
    return _load(db, opp_id)


@router.put("/{opp_id}", response_model=OpportunityOut)
def update_opportunity(opp_id: int, body: OpportunityUpdate, db: DbSession, _: CurrentUser) -> Opportunity:
    opp = get_or_404(db, Opportunity, opp_id, "Opportunity")
    data = body.model_dump(exclude_unset=True)
    ensure_customer(db, data.get("customer_id"))
    ensure_user(db, data.get("owner_id"), "owner_id")
    previous_stage = opp.stage
    apply_update(opp, data, required={"title", "customer_id", "stage", "value"})
    _sync_closed_at(opp, previous_stage)
    db.commit()
    db.expire_all()
    return _load(db, opp_id)


@router.delete("/{opp_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_opportunity(opp_id: int, db: DbSession, _: ManagerOrAdmin) -> Response:
    opp = get_or_404(db, Opportunity, opp_id, "Opportunity")
    db.delete(opp)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
