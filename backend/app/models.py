from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from pydantic import AnyHttpUrl
from sqlmodel import Field, SQLModel


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _utcnow() -> datetime:
    """Return the current UTC time as a timezone-aware datetime."""
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Table: urls
# ---------------------------------------------------------------------------
class URL(SQLModel, table=True):
    """
    Represents a monitored URL entry stored in the `url` table.

    The `url` column has a UNIQUE constraint enforced at the database level.
    The application layer also checks for duplicates before inserting and
    returns 409 Conflict, giving a cleaner error message than a raw DB error.
    """

    __tablename__ = "url"  # type: ignore[assignment]

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    url: str = Field(unique=True, index=True)
    created_at: datetime = Field(default_factory=_utcnow)


# ---------------------------------------------------------------------------
# Table: checks
# ---------------------------------------------------------------------------
class Check(SQLModel, table=True):
    """
    Represents a single health-check result for a monitored URL.

    `url_id` is a foreign key to `url.id` with ON DELETE CASCADE so that
    all checks are automatically removed when the parent URL is deleted.
    SQLite requires PRAGMA foreign_keys=ON for the cascade to take effect;
    this is handled in database.py via an SQLAlchemy event listener.
    """

    __tablename__ = "check"  # type: ignore[assignment]

    id: Optional[int] = Field(default=None, primary_key=True)
    url_id: int = Field(
        foreign_key="url.id",
        ondelete="CASCADE",  # type: ignore[call-arg]  # supported by SQLModel 0.0.21+
    )
    # "up" if the server responded with HTTP 200–399, otherwise "down".
    status: str
    # HTTP status code returned by the server; null on timeout/connection error.
    status_code: Optional[int] = Field(default=None)
    # Round-trip response time in milliseconds; null if request never completed.
    response_time_ms: Optional[int] = Field(default=None)
    checked_at: datetime = Field(default_factory=_utcnow)


# ---------------------------------------------------------------------------
# Request model: POST /urls body
# ---------------------------------------------------------------------------
class URLCreate(SQLModel):
    """
    Request body for registering a new URL.

    `url` is validated as a proper http/https URL by Pydantic's AnyHttpUrl.
    FastAPI will automatically return 422 with a clear message if the value
    is not a valid http/https URL — no custom error handling needed for this case.

    `name` is optional; if omitted or empty, the backend defaults it to the
    URL string itself (handled in crud.py).
    """

    name: Optional[str] = Field(default=None)
    url: AnyHttpUrl  # Validates scheme is http or https; rejects plain strings


# ---------------------------------------------------------------------------
# Response model: single check object
# ---------------------------------------------------------------------------
class CheckRead(SQLModel):
    """
    Shape returned by GET /urls/{id}/history.
    Maps directly to the `check` table columns — no extra fields, no leaks.
    """

    id: int
    url_id: int
    status: str
    status_code: Optional[int]
    response_time_ms: Optional[int]
    checked_at: datetime


# ---------------------------------------------------------------------------
# Response model: URL with latest check status (GET /urls, POST /urls)
# ---------------------------------------------------------------------------
class URLWithStatus(SQLModel):
    """
    Shape returned by GET /urls (list) and POST /urls (created entry).

    `status` is "up", "down", or "pending" (no check has run yet).
    `status_code`, `response_time_ms`, and `last_checked` are all null
    until the first scheduler cycle completes.
    """

    id: int
    name: str
    url: str
    status: str  # "up" | "down" | "pending"
    status_code: Optional[int]
    response_time_ms: Optional[int]
    last_checked: Optional[datetime]
