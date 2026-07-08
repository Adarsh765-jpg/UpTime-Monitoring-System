"""
Background scheduler: periodically pings all registered URLs and persists
the results as Check rows.

Architecture decisions:
  - Uses native asyncio.create_task to run a background loop on the FastAPI event loop.
  - A simple while True loop sleeps for 30 seconds and fans out pings for
    all registered URLs concurrently (asyncio.gather).
  - Each individual ping uses httpx.AsyncClient with a hard 5-second timeout.
  - After a ping completes, the URL row is re-fetched from the database before
    writing the Check row. If the URL was deleted while the ping was in flight,
    the result is silently discarded (delete-during-ping race condition guard).
"""

import asyncio
import logging
import time
from typing import Optional

import httpx
from sqlmodel import Session, select

from app.crud import create_check
from app.database import engine
from app.models import URL

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Scheduler task reference
# ---------------------------------------------------------------------------
_task: Optional[asyncio.Task] = None


# ---------------------------------------------------------------------------
# Ping logic
# ---------------------------------------------------------------------------
async def ping_url(url_id: int, url_str: str) -> None:
    """
    Perform a single HTTP GET against `url_str`, measure response time, and
    persist the result as a Check row.
    """
    status: str = "down"
    status_code: Optional[int] = None
    response_time_ms: Optional[int] = None

    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(url_str)

        elapsed_ms = int((time.perf_counter() - start) * 1000)
        status_code = response.status_code
        response_time_ms = elapsed_ms
        status = "up" if 200 <= response.status_code <= 399 else "down"

    except httpx.TimeoutException:
        logger.debug("Timeout pinging %s", url_str)
    except httpx.ConnectError:
        logger.debug("Connection error pinging %s", url_str)
    except httpx.TooManyRedirects:
        logger.debug("Too many redirects pinging %s", url_str)
    except httpx.HTTPError as exc:
        logger.debug("HTTP error pinging %s: %s", url_str, exc)

    with Session(engine) as session:
        still_exists = session.get(URL, url_id)
        if still_exists is None:
            logger.debug("URL id=%d was deleted during ping — discarding result.", url_id)
            return

        create_check(
            session,
            url_id=url_id,
            status=status,
            status_code=status_code,
            response_time_ms=response_time_ms,
        )
        logger.debug(
            "Check written: url_id=%d status=%s status_code=%s response_time_ms=%s",
            url_id, status, status_code, response_time_ms,
        )


async def ping_all_urls() -> None:
    try:
        with Session(engine) as session:
            urls = session.exec(select(URL)).all()

        if not urls:
            logger.debug("No URLs registered — nothing to ping.")
            return

        logger.info("Pinging %d URL(s)...", len(urls))
        tasks = [ping_url(url_id=url.id, url_str=url.url) for url in urls]
        await asyncio.gather(*tasks)
        logger.info("Ping cycle complete.")

    except Exception:
        logger.exception("Unhandled exception in ping_all_urls — scheduler loop protected.")


async def _ping_loop() -> None:
    """The infinite loop running in the background task."""
    logger.info("Scheduler started — pinging every 30 seconds.")
    # Run once immediately on startup, then sleep 30s
    while True:
        await ping_all_urls()
        await asyncio.sleep(30)


# ---------------------------------------------------------------------------
# Start / Stop
# ---------------------------------------------------------------------------
def start_scheduler() -> None:
    """Start the background ping loop."""
    global _task
    _task = asyncio.create_task(_ping_loop())


def stop_scheduler() -> None:
    """Cancel the background ping loop."""
    global _task
    if _task:
        _task.cancel()
        logger.info("Scheduler stopped.")
