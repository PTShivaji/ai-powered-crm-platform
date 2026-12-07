from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import LeadSource, LeadStatus, in_check
from app.database.session import Base
from app.models.mixins import TimestampMixin, UTCDateTime

if TYPE_CHECKING:
    from app.models.customer import Customer
    from app.models.user import User


class Lead(TimestampMixin, Base):
    __tablename__ = "leads"
    __table_args__ = (
        CheckConstraint(in_check("status", LeadStatus), name="ck_leads_status"),
        CheckConstraint(in_check("source", LeadSource), name="ck_leads_source"),
        CheckConstraint("estimated_value >= 0", name="ck_leads_value_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    company: Mapped[str | None] = mapped_column(String(160))
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    phone: Mapped[str | None] = mapped_column(String(40))
    source: Mapped[str] = mapped_column(String(30), nullable=False, default="website", index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="new", index=True)
    estimated_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    assigned_to_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    converted_customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id", ondelete="SET NULL"))
    converted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    assigned_to: Mapped["User | None"] = relationship()
    converted_customer: Mapped["Customer | None"] = relationship()
