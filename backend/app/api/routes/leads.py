from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import joinedload

from app.api.deps import CurrentUser, DbSession, ManagerOrAdmin
from app.core.enums import LeadSource, LeadStatus
from app.models import Lead
from app.schemas.customer import CustomerOut
from app.schemas.lead import LeadConvertRequest, LeadConvertResponse, LeadCreate, LeadOut, LeadUpdate
from app.schemas.opportunity import OpportunityOut
from app.services.common import apply_update, ensure_user, escape_like, get_or_404
from app.services.lead_service import convert_lead

router = APIRouter(prefix="/leads", tags=["leads"])


@router.get("", response_model=list[LeadOut])
def list_leads(
    db: DbSession,
    _: CurrentUser,
    response: Response,
    search: str | None = Query(default=None, max_length=100),
    status_: LeadStatus | None = Query(default=None, alias="status"),
    source: LeadSource | None = None,
    assigned_to_id: int | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[Lead]:
    stmt = select(Lead)
    if search:
        term = f"%{escape_like(search.strip())}%"
        stmt = stmt.where(
            or_(Lead.name.ilike(term, escape="\\"), Lead.email.ilike(term, escape="\\"), Lead.company.ilike(term, escape="\\"))
        )
    if status_:
        stmt = stmt.where(Lead.status == status_)
    if source:
        stmt = stmt.where(Lead.source == source)
    if assigned_to_id is not None:
        stmt = stmt.where(Lead.assigned_to_id == assigned_to_id)
    response.headers["X-Total-Count"] = str(db.scalar(select(func.count()).select_from(stmt.subquery())))
    stmt = (
        stmt.options(joinedload(Lead.assigned_to), joinedload(Lead.converted_customer))
        .order_by(Lead.created_at.desc(), Lead.id.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(stmt))


@router.post("", response_model=LeadOut, status_code=status.HTTP_201_CREATED)
def create_lead(body: LeadCreate, db: DbSession, _: CurrentUser) -> Lead:
    ensure_user(db, body.assigned_to_id, "assigned_to_id")
    data = body.model_dump()
    if data["status"] == "converted":
        data["status"] = "new"  # conversion must go through the convert endpoint
    lead = Lead(**data)
    db.add(lead)
    db.commit()
    db.refresh(lead)
    return lead


@router.get("/{lead_id}", response_model=LeadOut)
def get_lead(lead_id: int, db: DbSession, _: CurrentUser) -> Lead:
    return get_or_404(db, Lead, lead_id, "Lead")


@router.put("/{lead_id}", response_model=LeadOut)
def update_lead(lead_id: int, body: LeadUpdate, db: DbSession, _: CurrentUser) -> Lead:
    lead = get_or_404(db, Lead, lead_id, "Lead")
    data = body.model_dump(exclude_unset=True)
    if data.get("status") == "converted" and lead.status != "converted":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Use POST /api/leads/{id}/convert to convert a lead",
        )
    ensure_user(db, data.get("assigned_to_id"), "assigned_to_id")
    apply_update(lead, data, required={"name", "email", "status", "source", "estimated_value"})
    db.commit()
    db.refresh(lead)
    return lead


@router.delete("/{lead_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lead(lead_id: int, db: DbSession, _: ManagerOrAdmin) -> Response:
    lead = get_or_404(db, Lead, lead_id, "Lead")
    db.delete(lead)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{lead_id}/convert", response_model=LeadConvertResponse)
def convert(lead_id: int, db: DbSession, _: CurrentUser, body: LeadConvertRequest | None = None) -> LeadConvertResponse:
    lead = get_or_404(db, Lead, lead_id, "Lead")
    customer, opportunity, created = convert_lead(db, lead, body or LeadConvertRequest())
    return LeadConvertResponse(
        lead=LeadOut.model_validate(lead),
        customer=CustomerOut.model_validate(customer),
        opportunity=OpportunityOut.model_validate(opportunity) if opportunity else None,
        customer_created=created,
    )
