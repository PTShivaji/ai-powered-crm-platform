from datetime import datetime

from pydantic import BaseModel, Field

from app.core.enums import ActivityPriority, ActivityStatus, ActivityType
from app.schemas.common import CustomerRef, ORMModel, Title, UserRef


class ActivityBase(BaseModel):
    title: Title
    description: str | None = Field(default=None, max_length=5000)
    type: ActivityType = "task"
    customer_id: int | None = None
    owner_id: int | None = None
    due_date: datetime | None = None
    priority: ActivityPriority = "medium"
    status: ActivityStatus = "pending"


class ActivityCreate(ActivityBase):
    pass


class ActivityUpdate(BaseModel):
    title: Title | None = None
    description: str | None = Field(default=None, max_length=5000)
    type: ActivityType | None = None
    customer_id: int | None = None
    owner_id: int | None = None
    due_date: datetime | None = None
    priority: ActivityPriority | None = None
    status: ActivityStatus | None = None


class ActivityOut(ORMModel):
    id: int
    title: str
    description: str | None
    type: ActivityType
    customer_id: int | None
    customer: CustomerRef | None = None
    owner_id: int | None
    owner: UserRef | None = None
    due_date: datetime | None
    priority: ActivityPriority
    status: ActivityStatus
    completed_at: datetime | None
    is_overdue: bool = False
    created_at: datetime
    updated_at: datetime
