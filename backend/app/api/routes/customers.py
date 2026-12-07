from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import joinedload

from app.api.deps import CurrentUser, DbSession, ManagerOrAdmin
from app.core.enums import OPEN_STAGES, CustomerStatus
from app.models import Activity, Customer, Opportunity
from app.schemas.customer import CustomerCreate, CustomerDetail, CustomerOut, CustomerUpdate
from app.services.common import apply_update, ensure_user, escape_like, get_or_404

router = APIRouter(prefix="/customers", tags=["customers"])

_SORTS = {
    "created_desc": Customer.created_at.desc(),
    "created_asc": Customer.created_at.asc(),
    "name_asc": Customer.name.asc(),
    "name_desc": Customer.name.desc(),
}


def _email_taken(db: DbSession, email: str, exclude_id: int | None = None) -> bool:
    stmt = select(Customer.id).where(func.lower(Customer.email) == email.lower())
    if exclude_id is not None:
        stmt = stmt.where(Customer.id != exclude_id)
    return db.scalar(stmt) is not None


@router.get("", response_model=list[CustomerOut])
def list_customers(
    db: DbSession,
    _: CurrentUser,
    response: Response,
    search: str | None = Query(default=None, max_length=100),
    status_: CustomerStatus | None = Query(default=None, alias="status"),
    industry: str | None = Query(default=None, max_length=80),
    owner_id: int | None = None,
    sort: Literal["created_desc", "created_asc", "name_asc", "name_desc"] = "created_desc",
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[Customer]:
    stmt = select(Customer)
    if search:
        term = f"%{escape_like(search.strip())}%"
        stmt = stmt.where(
            or_(
                Customer.name.ilike(term, escape="\\"),
                Customer.email.ilike(term, escape="\\"),
                Customer.company.ilike(term, escape="\\"),
            )
        )
    if status_:
        stmt = stmt.where(Customer.status == status_)
    if industry:
        stmt = stmt.where(Customer.industry == industry)
    if owner_id is not None:
        stmt = stmt.where(Customer.owner_id == owner_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    response.headers["X-Total-Count"] = str(total)
    stmt = stmt.options(joinedload(Customer.owner)).order_by(_SORTS[sort]).offset(skip).limit(limit)
    return list(db.scalars(stmt))


@router.get("/industries", response_model=list[str])
def list_industries(db: DbSession, _: CurrentUser) -> list[str]:
    return list(db.scalars(select(Customer.industry).where(Customer.industry.is_not(None)).distinct().order_by(Customer.industry)))


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def create_customer(body: CustomerCreate, db: DbSession, _: CurrentUser) -> Customer:
    if _email_taken(db, body.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A customer with this email already exists")
    ensure_user(db, body.owner_id, "owner_id")
    customer = Customer(**body.model_dump())
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


@router.get("/{customer_id}", response_model=CustomerDetail)
def get_customer(customer_id: int, db: DbSession, _: CurrentUser) -> CustomerDetail:
    customer = get_or_404(db, Customer, customer_id, "Customer")
    opp_rows = db.execute(
        select(Opportunity.stage, func.count(Opportunity.id), func.coalesce(func.sum(Opportunity.value), 0))
        .where(Opportunity.customer_id == customer_id)
        .group_by(Opportunity.stage)
    ).all()
    open_activities = db.scalar(
        select(func.count(Activity.id)).where(
            Activity.customer_id == customer_id, Activity.status.in_(("pending", "in_progress"))
        )
    )
    return CustomerDetail(
        **CustomerOut.model_validate(customer).model_dump(),
        opportunity_count=sum(c for _, c, _ in opp_rows),
        open_pipeline_value=sum((Decimal(v) for s, _, v in opp_rows if s in OPEN_STAGES), Decimal(0)),
        won_value=sum((Decimal(v) for s, _, v in opp_rows if s == "won"), Decimal(0)),
        open_activity_count=open_activities or 0,
    )


@router.put("/{customer_id}", response_model=CustomerOut)
def update_customer(customer_id: int, body: CustomerUpdate, db: DbSession, _: CurrentUser) -> Customer:
    customer = get_or_404(db, Customer, customer_id, "Customer")
    data = body.model_dump(exclude_unset=True)
    if data.get("email") and _email_taken(db, data["email"], exclude_id=customer_id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A customer with this email already exists")
    ensure_user(db, data.get("owner_id"), "owner_id")
    apply_update(customer, data, required={"name", "email", "status"})
    db.commit()
    db.refresh(customer)
    return customer


@router.delete("/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_customer(customer_id: int, db: DbSession, _: ManagerOrAdmin) -> Response:
    customer = get_or_404(db, Customer, customer_id, "Customer")
    db.delete(customer)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
