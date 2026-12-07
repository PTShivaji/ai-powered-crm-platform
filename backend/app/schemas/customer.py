from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, EmailStr

from app.core.enums import CustomerStatus
from app.schemas.common import Name, OptionalShort, ORMModel, Phone, UserRef


class CustomerBase(BaseModel):
    name: Name
    email: EmailStr
    phone: Phone | None = None
    company: OptionalShort | None = None
    industry: OptionalShort | None = None
    location: OptionalShort | None = None
    status: CustomerStatus = "active"
    owner_id: int | None = None


class CustomerCreate(CustomerBase):
    pass


class CustomerUpdate(BaseModel):
    name: Name | None = None
    email: EmailStr | None = None
    phone: Phone | None = None
    company: OptionalShort | None = None
    industry: OptionalShort | None = None
    location: OptionalShort | None = None
    status: CustomerStatus | None = None
    owner_id: int | None = None


class CustomerOut(ORMModel):
    id: int
    name: str
    email: str
    phone: str | None
    company: str | None
    industry: str | None
    location: str | None
    status: CustomerStatus
    owner_id: int | None
    owner: UserRef | None = None
    created_at: datetime
    updated_at: datetime


class CustomerDetail(CustomerOut):
    opportunity_count: int
    open_pipeline_value: Decimal
    won_value: Decimal
    open_activity_count: int
