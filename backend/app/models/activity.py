from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import ActivityPriority, ActivityStatus, ActivityType, in_check
from app.database.session import Base
from app.models.mixins import TimestampMixin, UTCDateTime

if TYPE_CHECKING:
    from app.models.customer import Customer
    from app.models.user import User


class Activity(TimestampMixin, Base):
    __tablename__ = "activities"
    __table_args__ = (
        CheckConstraint(in_check("type", ActivityType), name="ck_activities_type"),
        CheckConstraint(in_check("priority", ActivityPriority), name="ck_activities_priority"),
        CheckConstraint(in_check("status", ActivityStatus), name="ck_activities_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    type: Mapped[str] = mapped_column(String(20), nullable=False, default="task", index=True)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), index=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    due_date: Mapped[datetime | None] = mapped_column(UTCDateTime, index=True)
    priority: Mapped[str] = mapped_column(String(10), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    customer: Mapped["Customer | None"] = relationship(back_populates="activities")
    owner: Mapped["User | None"] = relationship()

    @property
    def is_overdue(self) -> bool:
        if self.due_date is None or self.status not in ("pending", "in_progress"):
            return False
        due = self.due_date if self.due_date.tzinfo else self.due_date.replace(tzinfo=UTC)
        return due < datetime.now(UTC)
