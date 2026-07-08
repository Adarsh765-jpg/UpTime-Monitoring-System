"""
FastAPI application entry point.

Wires together:
  - Database initialisation (lifespan)
  - APScheduler startup / shutdown (lifespan)
  - CORS middleware
  - All API route handlers
"""
import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import Depends, FastAPI, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session

from app.crud import (
    create_url,
    delete_url,
    get_all_urls_with_status,
    get_checks_for_url,
    get_url_by_id,
)
from app.database import create_db_and_tables, get_session
from app.models import CheckRead, URLCreate, URLWithStatus
from app.scheduler import start_scheduler, stop_scheduler


# ---------------------------------------------------------------------------
# Lifespan context manager
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Runs startup logic before the application begins serving requests,
    and shutdown logic after it stops.

    Startup:
      1. Create all SQLModel tables that do not already exist.
      2. Start the APScheduler background ping job.

    Shutdown:
      1. Gracefully stop the scheduler (waits for any in-progress ping
         cycle to complete before returning).
    """
    # --- Startup ---
    create_db_and_tables()
    start_scheduler()

    yield  # Application runs here

    # --- Shutdown ---
    stop_scheduler()


# ---------------------------------------------------------------------------
# App initialisation
# ---------------------------------------------------------------------------
app = FastAPI(
    title="UpTime Monitor",
    description="A lightweight uptime monitoring service.",
    version="0.1.0",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# CORS middleware
# ---------------------------------------------------------------------------
# Read the allowed frontend origin from environment.
# Default: http://localhost:5173 (Vite dev server default port).
_allowed_origin: str = os.getenv("ALLOWED_ORIGIN", "http://localhost:5173")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[_allowed_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.post(
    "/urls",
    response_model=URLWithStatus,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new URL for monitoring",
)
def register_url(
    url_create: URLCreate,
    session: Session = Depends(get_session),
) -> URLWithStatus:
    """
    Register a new URL to be monitored.

    - Validates that `url` is a valid http/https URL (422 if not).
    - Defaults `name` to the URL string if omitted.
    - Rejects duplicate URLs with 409 Conflict.
    - Returns the created URL with status="pending" until the first
      scheduler cycle runs (~60 s after registration).
    """
    return create_url(session, url_create)


@app.get(
    "/urls",
    response_model=list[URLWithStatus],
    summary="List all monitored URLs with their latest status",
)
def list_urls(
    session: Session = Depends(get_session),
) -> list[URLWithStatus]:
    """
    Return all registered URLs together with the result of their most
    recent health check. Status is "pending" for URLs that have not yet
    been checked.
    """
    return get_all_urls_with_status(session)


@app.delete(
    "/urls/{url_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a monitored URL and all its check history",
)
def delete_url_route(
    url_id: int,
    session: Session = Depends(get_session),
) -> Response:
    """
    Delete a URL row and all associated check rows (cascade delete).

    Returns 204 No Content on success, 404 if the ID does not exist.
    """
    deleted = delete_url(session, url_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"URL with id={url_id} not found.",
        )
    # Return an explicit empty Response so FastAPI does not try to serialise
    # None as JSON (which would produce a 204 with a "null" body on some
    # versions).
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get(
    "/urls/{url_id}/history",
    response_model=list[CheckRead],
    summary="Get the last 20 health-check results for a URL",
)
def get_history(
    url_id: int,
    session: Session = Depends(get_session),
) -> list[CheckRead]:
    """
    Return the 20 most recent health-check results for the given URL ID,
    ordered newest-first.

    Returns 404 if the URL ID does not exist (distinguishes "URL not found"
    from "URL exists but has no checks yet", which returns an empty list).
    """
    # 404 guard — must check URL existence before fetching checks.
    url = get_url_by_id(session, url_id)
    if url is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"URL with id={url_id} not found.",
        )

    checks = get_checks_for_url(session, url_id)
    return [
        CheckRead(
            id=c.id,                            # type: ignore[arg-type]
            url_id=c.url_id,
            status=c.status,
            status_code=c.status_code,
            response_time_ms=c.response_time_ms,
            checked_at=c.checked_at,
        )
        for c in checks
    ]
