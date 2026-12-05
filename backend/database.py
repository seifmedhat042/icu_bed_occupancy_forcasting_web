from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "icu_capacity_demo.db"
IS_VERCEL = os.getenv("VERCEL", "").strip().lower() in {"1", "true", "yes"}
CONFIGURED_DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

# Vercel's deployment bundle (/var/task) is read-only. Never create the local
# SQLite data directory when running there: production must use managed Postgres.
if IS_VERCEL and not CONFIGURED_DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL is missing. Configure the Neon PostgreSQL connection string "
        "in Vercel → Project Settings → Environment Variables, then redeploy."
    )

if CONFIGURED_DATABASE_URL:
    DATABASE_URL = CONFIGURED_DATABASE_URL
else:
    # Local development only: SQLite remains convenient for the Windows demo.
    DEFAULT_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    DATABASE_URL = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"

if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)

if IS_VERCEL and DATABASE_URL.startswith("sqlite"):
    raise RuntimeError(
        "SQLite is not supported for persistent production data on Vercel. "
        "Set DATABASE_URL to the managed Neon PostgreSQL connection string."
    )

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine_options = {
    "pool_pre_ping": True,
    "connect_args": connect_args,
}
# Keep a small per-instance pool: Vercel may create many short-lived instances.
if not DATABASE_URL.startswith("sqlite"):
    # Neon pooled connections work best with psycopg prepared statements disabled.
    engine_options["connect_args"] = {"prepare_threshold": None}
    engine_options.update({"pool_size": 1, "max_overflow": 0, "pool_recycle": 300})
engine = create_engine(DATABASE_URL, **engine_options)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from . import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
