"""
CRUD (Create, Read, Update, Delete) helper functions.

All functions accept an open SQLModel Session as their first argument.
They do not open or close sessions themselves — that is the caller's
responsibility (FastAPI dependency injection or the scheduler job).
"""
from typing import Optional

from fastapi import HTTPException, status
from sqlmodel import Session, select

from app.models import Check, URL, URLCreate, URLWithStatus


# ---------------------------------------------------------------------------
# URLs
# ---------------------------------------------------------------------------


def create_url(session: Session, url_create: URLCreate) -> URLWithStatus:
    """
    Insert a new monitored URL row.

    Steps:
      1. Convert AnyHttpUrl → plain str (Pydantic v2 AnyHttpUrl is not a str;
         SQLite/SQLModel cannot serialize it directly).
      2. Default `name` to the URL string if omitted or blank.
      3. Check for an existing row with the same URL — return 409 if found.
      4. Insert and commit.
      5. Return a URLWithStatus with status="pending" (no check has run yet).

    Raises:
        HTTPException 409: if the URL already exists in the database.
    """
    # --- Step 1: AnyHttpUrl → str -------------------------------------------
    # Pydantic v2 AnyHttpUrl stringifies slightly differently from the raw
    # input (e.g. it may normalise trailing slashes). We use str() consistently
    # so that what is stored matches what Pydantic validated.
    url_str: str = str(url_create.url)

    # --- Step 2: Default name -----------------------------------------------
    name: str = (url_create.name or "").strip() or url_str

    # --- Step 3: Duplicate check --------------------------------------------
    existing = session.exec(select(URL).where(URL.url == url_str)).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"URL '{url_str}' is already being monitored.",
        )

    # --- Step 4: Insert ------------------------------------------------------
    db_url = URL(name=name, url=url_str)
    session.add(db_url)
    session.commit()
    session.refresh(db_url)

    # --- Step 5: Return pending status shape ---------------------------------
    return URLWithStatus(
        id=db_url.id,          # type: ignore[arg-type]  # id is set after commit
        name=db_url.name,
        url=db_url.url,
        status="pending",
        status_code=None,
        response_time_ms=None,
        last_checked=None,
    )


def get_all_urls_with_status(session: Session) -> list[URLWithStatus]:
    """
    Return every monitored URL together with the result of its most recent
    health check.

    Uses a per-URL subquery (N+1) which is perfectly acceptable at MVP scale
    (tens of URLs). For larger deployments, replace with a single LEFT JOIN +
    window function (ROW_NUMBER OVER PARTITION BY url_id ORDER BY checked_at DESC).

    If a URL has never been checked, status is "pending" and the check fields
    are all null.
    """
    urls = session.exec(select(URL).order_by(URL.created_at)).all()
    result: list[URLWithStatus] = []

    for url in urls:
        latest_check: Optional[Check] = session.exec(
            select(Check)
            .where(Check.url_id == url.id)
            .order_by(Check.checked_at.desc())  # type: ignore[attr-defined]
            .limit(1)
        ).first()

        result.append(
            URLWithStatus(
                id=url.id,          # type: ignore[arg-type]
                name=url.name,
                url=url.url,
                status=latest_check.status if latest_check else "pending",
                status_code=latest_check.status_code if latest_check else None,
                response_time_ms=latest_check.response_time_ms if latest_check else None,
                last_checked=latest_check.checked_at if latest_check else None,
            )
        )

    return result


def get_url_by_id(session: Session, url_id: int) -> Optional[URL]:
    """
    Return a URL row by primary key, or None if it does not exist.
    Used by route handlers that need a 404 guard and by the scheduler's
    race-condition check before writing a new Check row.
    """
    return session.get(URL, url_id)


def delete_url(session: Session, url_id: int) -> bool:
    """
    Delete a URL row by primary key. Associated Check rows are removed
    automatically via the ON DELETE CASCADE foreign key (enforced by the
    PRAGMA foreign_keys=ON listener in database.py).

    Returns:
        True  — row existed and was deleted.
        False — row was not found (caller should return 404).
    """
    db_url = session.get(URL, url_id)
    if db_url is None:
        return False

    session.delete(db_url)
    session.commit()
    return True


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------


def get_checks_for_url(
    session: Session, url_id: int, limit: int = 20
) -> list[Check]:
    """
    Return the `limit` most recent health-check rows for a given URL,
    ordered newest-first.

    The caller is responsible for verifying that the URL exists before
    calling this function (to distinguish "URL not found" from "no checks yet").
    """
    return session.exec(
        select(Check)
        .where(Check.url_id == url_id)
        .order_by(Check.checked_at.desc())  # type: ignore[attr-defined]
        .limit(limit)
    ).all()


def create_check(
    session: Session,
    *,
    url_id: int,
    status: str,
    status_code: Optional[int],
    response_time_ms: Optional[int],
) -> Check:
    """
    Insert and persist a single health-check result.

    Called by the scheduler after each ping. The scheduler re-verifies that
    the URL still exists before calling this function, so we do not repeat
    that check here.

    Keyword-only arguments after `session` are intentional — it prevents
    accidental positional mix-ups between status, status_code, and
    response_time_ms at call sites.
    """
    check = Check(
        url_id=url_id,
        status=status,
        status_code=status_code,
        response_time_ms=response_time_ms,
    )
    session.add(check)
    session.commit()
    # Note: session.refresh() is intentionally omitted — the auto-generated
    # `id` and `checked_at` are not needed by the caller (scheduler discards
    # the return value), so the extra SELECT round-trip is unnecessary.
    return check
