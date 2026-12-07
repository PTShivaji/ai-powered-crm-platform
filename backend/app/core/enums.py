"""Domain value sets shared by models (check constraints) and schemas (validation)."""

from typing import Literal, get_args

UserRole = Literal["admin", "manager", "sales_rep"]
CustomerStatus = Literal["active", "inactive", "prospect", "churned"]
LeadStatus = Literal["new", "contacted", "qualified", "unqualified", "converted"]
LeadSource = Literal["website", "referral", "cold_call", "email_campaign", "social_media", "event", "other"]
OpportunityStage = Literal["new", "qualified", "proposal", "negotiation", "won", "lost"]
ActivityType = Literal["call", "meeting", "email", "task", "reminder"]
ActivityPriority = Literal["low", "medium", "high"]
ActivityStatus = Literal["pending", "in_progress", "completed", "cancelled"]

CLOSED_STAGES = ("won", "lost")
OPEN_STAGES = ("new", "qualified", "proposal", "negotiation")

# Win probability per stage, used for the weighted pipeline forecast.
STAGE_PROBABILITY: dict[str, float] = {
    "new": 0.10,
    "qualified": 0.25,
    "proposal": 0.50,
    "negotiation": 0.75,
    "won": 1.0,
    "lost": 0.0,
}


def values(literal_type) -> tuple[str, ...]:
    return get_args(literal_type)


def in_check(column: str, literal_type) -> str:
    """Build a SQL CHECK expression restricting a column to the literal's values."""
    quoted = ", ".join(f"'{v}'" for v in values(literal_type))
    return f"{column} IN ({quoted})"
