from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.core.enums import OpportunityStage
from app.schemas.common import CustomerRef, ORMModel, Title, UserRef


class OpportunityBase(BaseModel):
    title: Title
    customer_id: int
    owner_id: int | None = None
    stage: OpportunityStage = "new"
    value: Decimal = Field(default=Decimal("0"), ge=0, max_digits=14, decimal_places=2)
    expected_close_date: date | None = None
    notes: str | None = Field(default=None, max_length=5000)


class OpportunityCreate(OpportunityBase):
    pass


class OpportunityUpdate(BaseModel):
    title: Title | None = None
    customer_id: int | None = None
    owner_id: int | None = None
    stage: OpportunityStage | None = None
    value: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    expected_close_date: date | None = None
    notes: str | None = Field(default=None, max_length=5000)


class OpportunityOut(ORMModel):
    id: int
    title: str
    customer_id: int
    customer: CustomerRef | None = None
    owner_id: int | None
    owner: UserRef | None = None
    stage: OpportunityStage
    value: Decimal
    expected_close_date: date | None
    closed_at: datetime | None
    notes: str | None
    created_at: datetime
    updated_at: datetime


class StageSummary(BaseModel):
    stage: OpportunityStage
    count: int
    total_value: Decimal
    weighted_value: Decimal


class PipelineSummary(BaseModel):
    stages: list[StageSummary]
    open_count: int
    open_value: Decimal
    weighted_forecast: Decimal
    won_value: Decimal
    lost_value: Decimal
