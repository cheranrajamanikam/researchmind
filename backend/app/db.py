"""Database engine / session handling (SQLAlchemy 2.0) with SQLite WAL + single-writer discipline."""
from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    pass


_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None
_write_lock = threading.RLock()


@contextmanager
def db_write_guard() -> Iterator[None]:
    """Serialize SQLite write commits across API threads and background jobs."""
    with _write_lock:
        yield


def init_engine(url: str | None = None) -> Engine:
    """(Re)create the global engine. Tests call this with a temp database."""
    global _engine, _SessionLocal
    url = url or get_settings().db_url
    connect_args = {"check_same_thread": False, "timeout": 15} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=connect_args, future=True)
    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _pragmas(dbapi_conn, _):  # noqa: ANN001
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA synchronous=NORMAL")
            cur.execute("PRAGMA busy_timeout=10000")
            cur.close()

    _engine = engine
    _SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    return engine


def get_engine() -> Engine:
    if _engine is None:
        init_engine()
    assert _engine is not None
    return _engine


def SessionLocal() -> Session:  # noqa: N802 - factory used like a class
    if _SessionLocal is None:
        init_engine()
    assert _SessionLocal is not None
    return _SessionLocal()


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_integrity() -> tuple[bool, str]:
    """Run SQLite PRAGMA integrity_check."""
    try:
        with get_engine().connect() as conn:
            res = conn.execute(text("PRAGMA integrity_check")).scalar()
            ok = str(res).lower() == "ok"
            return ok, str(res)
    except Exception as e:  # noqa: BLE001
        return False, f"{type(e).__name__}: {e}"
