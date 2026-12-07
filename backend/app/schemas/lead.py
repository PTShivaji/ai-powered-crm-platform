from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, EmailStr, Field

from app.core.enums import LeadSource, LeadStatus
from app.schemas.common import CustomerRef, Name, OptionalShort, ORMModel, Phone, Title, UserRef
from app.schemas.customer import CustomerOut
from app.schemas.opportunity import OpportunityOut

Money = Field(default=Decimal("0"), ge=0, max_digits=14, decimal_places=2)


class LeadBase(BaseModel):
    name: Name
    company: OptionalShort | None = None
    email: EmailStr
    phone: Phone | None = None
    source: LeadSource = "website"
    status: LeadStatus = "new"
    estimated_value: Decimal = Money
    assigned_to_id: int | None = None


class LeadCreate(LeadBase):
    pass


class LeadUpdate(BaseModel):
    name: Name | None = None
    company: OptionalShort | None = None
    email: EmailStr | None = None
    phone: Phone | None = None
    source: LeadSource | None = None
    status: LeadStatus | None = None
    estimated_value: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    assigned_to_id: int | None = None


class LeadOut(ORMModel):
    id: int
    name: str
    company: str | None
    email: str
    phone: str | None
    source: LeadSource
    status: LeadStatus
    estimated_value: Decimal
    assigned_to_id: int | None
    assigned_to: UserRef | None = None
    converted_customer_id: int | None
    converted_customer: CustomerRef | None = None
    converted_at: datetime | None
    created_at: datetime
    updated_at: datetime


class LeadConvertRequest(BaseModel):
    create_opportunity: bool = True
    opportunity_title: Title | None = None
    opportunity_value: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    industry: OptionalShort | None = None
    location: OptionalShort | None = None


class LeadConvertResponse(BaseModel):
    lead: LeadOut
    customer: CustomerOut
    opportunity: OpportunityOut | None
    customer_created: bool
