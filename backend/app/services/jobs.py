"""Persistent DB-backed job runner. Uses huey if installed and configured, else in-process worker pool."""
from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import SessionLocal, db_write_guard
from ..models import Job, utcnow
from .errors import redact_secrets, set_job_id

log = logging.getLogger("researchmind.jobs")


class JobCancelled(Exception):
    """Raised cooperatively by a job handler when cancellation is requested."""


JobHandler = Callable[["JobContext"], dict[str, Any] | None]


def huey_available() -> bool:
    try:
        import huey  # noqa: F401  # type: ignore[import-not-found]
        return True
    except Exception:  # noqa: BLE001
        return False


class JobContext:
    def __init__(self, job_id: int) -> None:
        self.job_id = job_id

    def check_cancelled(self) -> None:
        db = SessionLocal()
        try:
            j = db.get(Job, self.job_id)
            if j is None or j.cancel_requested or j.state == "cancelled":
                raise JobCancelled("Cancelled by user.")
        finally:
            db.close()

    def progress(self, pct: int, stage: str, detail: str = "") -> None:
        self.check_cancelled()
        with db_write_guard():
            db = SessionLocal()
            try:
                j = db.get(Job, self.job_id)
                if not j:
                    return
                j.progress = max(0, min(100, int(pct)))
                j.stage = stage[:120]
                j.detail = detail[:500]
                j.updated_at = utcnow()
                db.commit()
            finally:
                db.close()

    def payload(self) -> dict[str, Any]:
        db = SessionLocal()
        try:
            j = db.get(Job, self.job_id)
            return dict(j.payload or {}) if j else {}
        finally:
            db.close()


_HANDLERS: dict[str, JobHandler] = {}
_executor: ThreadPoolExecutor | None = None
_exec_lock = threading.Lock()


def register_handler(job_type: str, fn: JobHandler) -> None:
    _HANDLERS[job_type] = fn


def _get_executor() -> ThreadPoolExecutor:
    global _executor
    with _exec_lock:
        if _executor is None:
            _executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="rm-job")
        return _executor


def job_out(j: Job) -> dict[str, Any]:
    return {
        "id": j.id,
        "project_id": j.project_id,
        "job_type": j.job_type,
        "title": j.title,
        "state": j.state,
        "progress": j.progress,
        "stage": j.stage,
        "detail": j.detail,
        "error": j.error,
        "result": j.result or {},
        "attempts": j.attempts,
        "cancel_requested": j.cancel_requested,
        "created_at": j.created_at.isoformat() if j.created_at else None,
        "updated_at": j.updated_at.isoformat() if j.updated_at else None,
    }


def run_job(job_id: int) -> None:
    set_job_id(job_id)
    try:
        with db_write_guard():
            db = SessionLocal()
            try:
                j = db.get(Job, job_id)
                if not j:
                    return
                if j.cancel_requested or j.state == "cancelled":
                    j.state = "cancelled"
                    j.stage = "Cancelled"
                    j.updated_at = utcnow()
                    db.commit()
                    return
                jtype = j.job_type
                j.state = "running"
                j.attempts = (j.attempts or 0) + 1
                j.stage = j.stage if j.progress > 0 else "Starting"
                j.error = ""
                j.updated_at = utcnow()
                db.commit()
            finally:
                db.close()

        handler = _HANDLERS.get(jtype)
        if handler is None:
            raise RuntimeError(f"No handler registered for job type '{jtype}'.")
        ctx = JobContext(job_id)
        result = handler(ctx) or {}
        with db_write_guard():
            db = SessionLocal()
            try:
                j = db.get(Job, job_id)
                if not j:
                    return
                if j.cancel_requested:
                    j.state = "cancelled"
                    j.stage = "Cancelled"
                else:
                    j.state = "succeeded"
                    j.progress = 100
                    j.stage = "Done"
                    j.result = result
                j.updated_at = utcnow()
                db.commit()
            finally:
                db.close()
    except JobCancelled:
        with db_write_guard():
            db = SessionLocal()
            try:
                j = db.get(Job, job_id)
                if j:
                    j.state = "cancelled"
                    j.stage = "Cancelled"
                    j.updated_at = utcnow()
                    db.commit()
            finally:
                db.close()
    except Exception as e:  # noqa: BLE001
        log.exception("job %s failed", job_id)
        with db_write_guard():
            db = SessionLocal()
            try:
                j = db.get(Job, job_id)
                if j:
                    j.state = "failed"
                    j.stage = "Failed"
                    j.error = redact_secrets(f"{type(e).__name__}: {e}")[:1000]
                    j.updated_at = utcnow()
                    db.commit()
            finally:
                db.close()
    finally:
        set_job_id(None)


def enqueue_job(
    db: Session,
    job_type: str,
    title: str,
    *,
    project_id: int | None = None,
    payload: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
    inline: bool | None = None,
) -> Job:
    with db_write_guard():
        if idempotency_key:
            existing = (
                db.query(Job)
                .filter(Job.idempotency_key == idempotency_key, Job.state.in_(["queued", "running"]))
                .first()
            )
            if existing:
                return existing
        job = Job(
            project_id=project_id,
            job_type=job_type,
            title=title[:300],
            idempotency_key=idempotency_key,
            state="queued",
            progress=0,
            stage="Queued",
            payload=payload or {},
            result={},
        )
        db.add(job)
        db.commit()
        jid = job.id
    run_inline = get_settings().process_inline if inline is None else inline
    if run_inline:
        run_job(jid)
        db.expire_all()
        refreshed = db.get(Job, jid)
        assert refreshed is not None
        return refreshed
    _get_executor().submit(run_job, jid)
    return job


def cancel_job(db: Session, job: Job) -> Job:
    with db_write_guard():
        job.cancel_requested = True
        if job.state == "queued":
            job.state = "cancelled"
            job.stage = "Cancelled"
        job.updated_at = utcnow()
        db.commit()
    return job


def resume_job(db: Session, job: Job, inline: bool | None = None) -> Job:
    with db_write_guard():
        job.cancel_requested = False
        job.state = "queued"
        job.stage = "Resuming"
        job.error = ""
        job.updated_at = utcnow()
        db.commit()
        jid = job.id
    run_inline = get_settings().process_inline if inline is None else inline
    if run_inline:
        run_job(jid)
        db.expire_all()
        refreshed = db.get(Job, jid)
        assert refreshed is not None
        return refreshed
    _get_executor().submit(run_job, jid)
    return job


def resume_unfinished() -> int:
    """On startup, re-dispatch any jobs left queued or running across a crash/restart."""
    db = SessionLocal()
    try:
        rows = db.query(Job).filter(Job.state.in_(["queued", "running"])).all()
        ids = [(r.id, r.job_type) for r in rows]
        with db_write_guard():
            for r in rows:
                if r.state == "running":
                    r.state = "queued"
                    r.stage = "Resuming after restart"
                    r.updated_at = utcnow()
            if rows:
                db.commit()
    finally:
        db.close()
    count = 0
    for jid, jtype in ids:
        if jtype in _HANDLERS:
            if get_settings().process_inline:
                run_job(jid)
            else:
                _get_executor().submit(run_job, jid)
            count += 1
    return count


def shutdown() -> None:
    global _executor
    with _exec_lock:
        if _executor:
            _executor.shutdown(wait=False, cancel_futures=True)
            _executor = None
