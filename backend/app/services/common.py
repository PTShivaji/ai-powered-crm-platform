from datetime import UTC, datetime
from typing import TypeVar

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import Customer, User

T = TypeVar("T")


def utcnow() -> datetime:
    return datetime.now(UTC)


def as_utc(dt: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; normalise everything to aware UTC."""
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def get_or_404(db: Session, model: type[T], obj_id: int, label: str | None = None) -> T:
    obj = db.get(model, obj_id)
    if obj is None:
        name = label or model.__name__
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{name} {obj_id} not found")
    return obj


def ensure_user(db: Session, user_id: int | None, field: str) -> None:
    if user_id is not None and db.get(User, user_id) is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"{field}: user {user_id} does not exist"
        )


def ensure_customer(db: Session, customer_id: int | None, field: str = "customer_id") -> None:
    if customer_id is not None and db.get(Customer, customer_id) is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"{field}: customer {customer_id} does not exist"
        )


def apply_update(obj: object, data: dict, required: set[str]) -> None:
    """Apply a partial update; required (non-nullable) fields may not be set to null."""
    for key, value in data.items():
        if value is None and key in required:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"{key} cannot be null")
        setattr(obj, key, value)


def escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
