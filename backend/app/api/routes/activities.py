from datetime import datetime

from fastapi import APIRouter, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.api.deps import CurrentUser, DbSession
from app.core.enums import ActivityPriority, ActivityStatus, ActivityType
from app.models import Activity
from app.schemas.activity import ActivityCreate, ActivityOut, ActivityUpdate
from app.services.common import apply_update, ensure_customer, ensure_user, escape_like, get_or_404, utcnow

router = APIRouter(prefix="/activities", tags=["activities"])


def _sync_completed_at(activity: Activity) -> None:
    if activity.status == "completed":
        activity.completed_at = activity.completed_at or utcnow()
    else:
        activity.completed_at = None


def _load(db: DbSession, activity_id: int) -> Activity:
    return db.scalar(
        select(Activity)
        .options(joinedload(Activity.customer), joinedload(Activity.owner))
        .where(Activity.id == activity_id)
    )


@router.get("", response_model=list[ActivityOut])
def list_activities(
    db: DbSession,
    _: CurrentUser,
    search: str | None = Query(default=None, max_length=100),
    status_: ActivityStatus | None = Query(default=None, alias="status"),
    type_: ActivityType | None = Query(default=None, alias="type"),
    priority: ActivityPriority | None = None,
    customer_id: int | None = None,
    owner_id: int | None = None,
    overdue: bool = False,
    due_before: datetime | None = None,
    limit: int = Query(default=200, ge=1, le=1000),
) -> list[Activity]:
    stmt = select(Activity)
    if search:
        stmt = stmt.where(Activity.title.ilike(f"%{escape_like(search.strip())}%", escape="\\"))
    if status_:
        stmt = stmt.where(Activity.status == status_)
    if type_:
        stmt = stmt.where(Activity.type == type_)
    if priority:
        stmt = stmt.where(Activity.priority == priority)
    if customer_id is not None:
        stmt = stmt.where(Activity.customer_id == customer_id)
    if owner_id is not None:
        stmt = stmt.where(Activity.owner_id == owner_id)
    if overdue:
        stmt = stmt.where(Activity.status.in_(("pending", "in_progress")), Activity.due_date < utcnow())
    if due_before is not None:
        stmt = stmt.where(Activity.due_date <= due_before)
    stmt = stmt.options(joinedload(Activity.customer), joinedload(Activity.owner)).order_by(
        Activity.due_date.is_(None), Activity.due_date.asc(), Activity.id.desc()
    )
    return list(db.scalars(stmt.limit(limit)))


@router.post("", response_model=ActivityOut, status_code=status.HTTP_201_CREATED)
def create_activity(body: ActivityCreate, db: DbSession, user: CurrentUser) -> Activity:
    ensure_customer(db, body.customer_id)
    ensure_user(db, body.owner_id, "owner_id")
    data = body.model_dump()
    data["owner_id"] = data["owner_id"] or user.id
    activity = Activity(**data)
    _sync_completed_at(activity)
    db.add(activity)
    db.commit()
    return _load(db, activity.id)


@router.get("/{activity_id}", response_model=ActivityOut)
def get_activity(activity_id: int, db: DbSession, _: CurrentUser) -> Activity:
    get_or_404(db, Activity, activity_id, "Activity")
    return _load(db, activity_id)


@router.put("/{activity_id}", response_model=ActivityOut)
def update_activity(activity_id: int, body: ActivityUpdate, db: DbSession, _: CurrentUser) -> Activity:
    activity = get_or_404(db, Activity, activity_id, "Activity")
    data = body.model_dump(exclude_unset=True)
    ensure_customer(db, data.get("customer_id"))
    ensure_user(db, data.get("owner_id"), "owner_id")
    apply_update(activity, data, required={"title", "type", "priority", "status"})
    _sync_completed_at(activity)
    db.commit()
    db.expire_all()
    return _load(db, activity_id)


@router.delete("/{activity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_activity(activity_id: int, db: DbSession, _: CurrentUser) -> Response:
    activity = get_or_404(db, Activity, activity_id, "Activity")
    db.delete(activity)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
