import os

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------
# Read database URL from environment variable.
# Default: SQLite file at /data/uptime.db (path used inside the Docker
# container; the /data directory is mounted as a named volume so the database
# persists across container restarts).
DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:////data/uptime.db")

# check_same_thread=False is required for SQLite when the same connection
# object may be accessed from multiple threads (FastAPI request handlers +
# the APScheduler background thread both use the engine).
connect_args: dict = {}
if DATABASE_URL.startswith("sqlite"):
    connect_args["check_same_thread"] = False

engine = create_engine(DATABASE_URL, connect_args=connect_args)


# ---------------------------------------------------------------------------
# SQLite foreign-key enforcement
# ---------------------------------------------------------------------------
# SQLite does NOT enforce foreign key constraints (including ON DELETE CASCADE)
# by default. The PRAGMA must be issued on every new connection.
# We register a SQLAlchemy event listener so this happens automatically
# whenever the engine opens a connection — before any schema creation or query.
@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record) -> None:  # noqa: ANN001
    """Enable FK enforcement for every new SQLite connection."""
    # Only apply to SQLite; guard so this listener is harmless if the engine
    # is later swapped for Postgres.
    if DATABASE_URL.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


# ---------------------------------------------------------------------------
# Session dependency
# ---------------------------------------------------------------------------
def get_session():
    """
    FastAPI dependency that yields a database session and ensures it is
    closed after the request completes (even on error).
    """
    with Session(engine) as session:
        yield session


# ---------------------------------------------------------------------------
# Schema initialisation
# ---------------------------------------------------------------------------
def create_db_and_tables() -> None:
    """
    Create all SQLModel tables that do not already exist.
    Called once during application startup (inside the lifespan context
    manager in main.py).

    The FK pragma listener is already registered at module import time, so
    it will be active for the connection opened here.
    """
    SQLModel.metadata.create_all(engine)
