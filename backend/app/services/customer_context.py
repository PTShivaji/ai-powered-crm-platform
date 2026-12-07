"""Builds the customer context that is shared with the AI provider.

Data minimisation (what the external LLM receives):
- Sent: customer name (needed to address emails), company, industry, city-level location,
  status, opportunity titles/stages/values/dates, activity titles/descriptions (redacted).
- Never sent: customer email, phone number, internal user names/emails, passwords, IDs of
  other records. Free text is passed through `pii.redact` to strip contact details or
  secrets a rep may have typed.
"""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import OPEN_STAGES
from app.models import Activity, Customer, Opportunity
from app.services.common import as_utc, utcnow
from app.services.pii import redact

MAX_ACTIVITIES = 15
MAX_DESCRIPTION_CHARS = 300


@dataclass
class CustomerContext:
    customer_id: int
    name: str
    company: str | None
    industry: str | None
    location: str | None
    status: str
    customer_since: str
    today: str = ""
    opportunities: list[dict] = field(default_factory=list)
    activities: list[dict] = field(default_factory=list)

    @property
    def open_opportunities(self) -> list[dict]:
        return [o for o in self.opportunities if o["stage"] in OPEN_STAGES]

    @property
    def open_value(self) -> Decimal:
        return sum((Decimal(o["value"]) for o in self.open_opportunities), Decimal(0))

    @property
    def won_value(self) -> Decimal:
        return sum((Decimal(o["value"]) for o in self.opportunities if o["stage"] == "won"), Decimal(0))

    @property
    def pending_activities(self) -> list[dict]:
        return [a for a in self.activities if a["status"] in ("pending", "in_progress")]

    @property
    def overdue_activities(self) -> list[dict]:
        return [a for a in self.pending_activities if a.get("overdue")]

    @property
    def completed_activities(self) -> list[dict]:
        return [a for a in self.activities if a["status"] == "completed"]

    def to_prompt_text(self) -> str:
        lines = [
            f"Customer: {self.name}",
            f"Company: {self.company or 'n/a'}",
            f"Industry: {self.industry or 'n/a'}",
            f"Location: {self.location or 'n/a'}",
            f"Status: {self.status}",
            f"Customer since: {self.customer_since}",
            f"Today's date: {self.today}",
            "",
            "Opportunities:",
        ]
        if not self.opportunities:
            lines.append("- none")
        for o in self.opportunities:
            close = f", expected close {o['expected_close_date']}" if o["expected_close_date"] else ""
            lines.append(f"- {o['title']} | stage: {o['stage']} | value: ${Decimal(o['value']):,.2f}{close}")
        lines += ["", "Interaction history (most recent first):"]
        if not self.activities:
            lines.append("- none recorded")
        for a in self.activities:
            due = f", due {a['due_date']}" if a["due_date"] else ""
            overdue = " (OVERDUE)" if a.get("overdue") else ""
            desc = f" - {a['description']}" if a["description"] else ""
            lines.append(f"- [{a['type']}] {a['title']} | status: {a['status']}{overdue} | priority: {a['priority']}{due}{desc}")
        return "\n".join(lines)


def _fmt_date(dt: datetime | None) -> str | None:
    return as_utc(dt).strftime("%Y-%m-%d") if dt else None


def build_customer_context(db: Session, customer: Customer) -> CustomerContext:
    now = utcnow()
    opportunities = db.scalars(
        select(Opportunity).where(Opportunity.customer_id == customer.id).order_by(Opportunity.created_at.desc())
    ).all()
    activities = db.scalars(
        select(Activity)
        .where(Activity.customer_id == customer.id)
        .order_by(Activity.updated_at.desc())
        .limit(MAX_ACTIVITIES)
    ).all()

    return CustomerContext(
        customer_id=customer.id,
        name=customer.name,
        company=customer.company,
        industry=customer.industry,
        location=customer.location,
        status=customer.status,
        customer_since=_fmt_date(customer.created_at) or "unknown",
        today=now.strftime("%Y-%m-%d"),
        opportunities=[
            {
                "title": redact(o.title),
                "stage": o.stage,
                "value": str(o.value),
                "expected_close_date": o.expected_close_date.isoformat() if o.expected_close_date else None,
            }
            for o in opportunities
        ],
        activities=[
            {
                "title": redact(a.title),
                "type": a.type,
                "status": a.status,
                "priority": a.priority,
                "due_date": _fmt_date(a.due_date),
                "overdue": bool(
                    a.due_date and a.status in ("pending", "in_progress") and as_utc(a.due_date) < now
                ),
                "description": redact((a.description or "")[:MAX_DESCRIPTION_CHARS]) or None,
            }
            for a in activities
        ],
    )
