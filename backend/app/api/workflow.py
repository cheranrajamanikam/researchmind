"""Workflow checkpoints, privacy ledger, persistent jobs, and embedding-versioning routes."""
from __future__ import annotations

import csv
import io
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Job, LLMCall, User
from ..security import current_user
from ..services import embeddings, jobs, keys, settings_store
from ..services.errors import AppError
from ..services.llm import get_router
from ..services.llm.errors import LLMError
from ..services.workflow import advance_checkpoint, get_workflow
from .deps import project_or_404

router = APIRouter(tags=["workflow"], dependencies=[Depends(current_user)])


class CheckpointAdvanceIn(BaseModel):
    rationale: str = Field(default="", max_length=4000)
    artifact_version: int = Field(default=1, ge=1)
    confirmed: bool = False
    evidence: list[dict[str, Any]] = Field(default_factory=list, max_length=20)
    reopen: bool = False


class GeminiKeyIn(BaseModel):
    api_key: str = Field(min_length=8, max_length=300)


class GeminiTestIn(BaseModel):
    model: str | None = Field(default=None, max_length=120)
    embed_model: str | None = Field(default=None, max_length=120)


# ------------------------------------------------------------------ workflow


@router.get("/projects/{project_id}/workflow")
def read_workflow(project_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    return get_workflow(db, project_or_404(db, project_id))


@router.post("/projects/{project_id}/workflow/checkpoints/{checkpoint_key}")
def pass_checkpoint(
    project_id: int,
    checkpoint_key: str,
    body: CheckpointAdvanceIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    project = project_or_404(db, project_id)
    return advance_checkpoint(
        db,
        project,
        checkpoint_key,
        actor=user.name,
        rationale=body.rationale,
        artifact_version=body.artifact_version,
        confirmed=body.confirmed,
        evidence=body.evidence,
        reopen=body.reopen,
    )


# ------------------------------------------------------------------ providers & keys


@router.get("/providers")
def list_providers(db: Session = Depends(get_db)) -> dict[str, Any]:
    cfg = settings_store.get_all(db)
    router_svc = get_router(db)
    ollama_health = router_svc._build_provider("ollama").health()
    ks = keys.key_status()
    return {
        "active_provider": cfg.get("llm_provider", "ollama"),
        "task_providers": cfg.get("task_providers", {}),
        "cloud_enabled": bool(cfg.get("cloud_enabled", False)),
        "online_discovery": bool(cfg.get("online_discovery", False)),
        "pdf_fetch": bool(cfg.get("pdf_fetch", False)),
        "providers": {
            "ollama": {
                "name": "ollama",
                "reachable": ollama_health.reachable,
                "version": ollama_health.version,
                "models": ollama_health.models,
                "answer_model": cfg.get("answer_model"),
                "embed_model": cfg.get("embed_model"),
                "error": ollama_health.error,
            },
            "gemini": {
                "name": "gemini",
                "configured": ks["configured"],
                "key_masked": ks["masked"],
                "key_source": ks["source"],
                "keyring_available": ks["keyring_available"],
                "answer_model": cfg.get("gemini_model") or "",
                "embed_model": cfg.get("gemini_embed_model") or "",
                "sdk_installed": _gemini_sdk_installed(),
                "cloud_enabled": bool(cfg.get("cloud_enabled", False)),
            },
        },
    }


def _gemini_sdk_installed() -> bool:
    try:
        from google import genai  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


@router.post("/settings/gemini-key")
def save_gemini_key(body: GeminiKeyIn) -> dict[str, Any]:
    try:
        masked, backend = keys.set_gemini_key(body.api_key)
    except ValueError as e:
        raise AppError(422, "INVALID_KEY", str(e)) from e
    return {"configured": True, "masked": masked, "source": backend}


@router.delete("/settings/gemini-key", status_code=204)
def remove_gemini_key() -> None:
    keys.delete_gemini_key()


@router.post("/settings/gemini/test")
def test_gemini_connection(body: GeminiTestIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    cfg = settings_store.get_all(db)
    key, source = keys.get_gemini_key()
    if not key:
        return {"reachable": False, "configured": False, "error": "No Gemini API key configured.", "source": source}
    try:
        from ..services.llm.gemini_provider import GeminiProvider

        prov = GeminiProvider(
            api_key=key,
            answer_model=body.model or cfg.get("gemini_model") or "",
            embed_model=body.embed_model or cfg.get("gemini_embed_model") or "",
        )
        h = prov.health()
        return {
            "reachable": h.reachable,
            "configured": h.configured,
            "models": h.models,
            "answer_model": h.answer_model,
            "embed_model": h.embed_model,
            "error": h.error,
            "source": source,
            "masked": keys.mask_key(key),
        }
    except LLMError as e:
        return {"reachable": False, "configured": True, "error": e.message, "code": e.code, "source": source}


# ------------------------------------------------------------------ privacy ledger


@router.get("/privacy/ledger")
def privacy_ledger(
    project_id: int | None = None,
    provider: str | None = None,
    limit: int = 200,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    q = db.query(LLMCall)
    if project_id:
        q = q.filter(LLMCall.project_id == project_id)
    if provider:
        q = q.filter(LLMCall.provider == provider)
    rows = q.order_by(LLMCall.id.desc()).limit(max(1, min(limit, 1000))).all()
    return {
        "total": q.count(),
        "items": [
            {
                "id": r.id,
                "project_id": r.project_id,
                "provider": r.provider,
                "model": r.model,
                "task": r.task,
                "chunk_ids": r.chunk_ids or [],
                "input_hashes": r.input_hashes or [],
                "prompt_tokens": r.prompt_tokens,
                "output_tokens": r.output_tokens,
                "latency_ms": r.latency_ms,
                "status": r.status,
                "error_code": r.error_code,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }


@router.get("/privacy/ledger.csv", response_class=PlainTextResponse)
def privacy_ledger_csv(project_id: int | None = None, db: Session = Depends(get_db)) -> PlainTextResponse:
    q = db.query(LLMCall)
    if project_id:
        q = q.filter(LLMCall.project_id == project_id)
    rows = q.order_by(LLMCall.id.asc()).all()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["timestamp", "project_id", "provider", "model", "task", "chunk_ids", "input_hashes", "prompt_tokens", "output_tokens", "latency_ms", "status", "error_code"])
    for r in rows:
        w.writerow([
            r.created_at.isoformat() if r.created_at else "",
            r.project_id if r.project_id is not None else "",
            r.provider,
            r.model,
            r.task,
            ";".join(map(str, r.chunk_ids or [])),
            ";".join(map(str, r.input_hashes or [])),
            r.prompt_tokens if r.prompt_tokens is not None else "",
            r.output_tokens if r.output_tokens is not None else "",
            r.latency_ms,
            r.status,
            r.error_code,
        ])
    return PlainTextResponse(buf.getvalue(), media_type="text/csv")


# ------------------------------------------------------------------ background jobs


@router.get("/jobs/queue")
def list_queue_jobs(project_id: int | None = None, limit: int = 50, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    q = db.query(Job)
    if project_id:
        q = q.filter(Job.project_id == project_id)
    return [jobs.job_out(j) for j in q.order_by(Job.id.desc()).limit(max(1, min(limit, 200))).all()]


@router.get("/jobs/{job_id}")
def get_queue_job(job_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    j = db.get(Job, job_id)
    if not j:
        raise AppError(404, "JOB_NOT_FOUND", f"Job {job_id} not found.")
    return jobs.job_out(j)


@router.post("/jobs/{job_id}/cancel")
def cancel_queue_job(job_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    j = db.get(Job, job_id)
    if not j:
        raise AppError(404, "JOB_NOT_FOUND", f"Job {job_id} not found.")
    return jobs.job_out(jobs.cancel_job(db, j))


@router.post("/jobs/{job_id}/resume")
def resume_queue_job(job_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    j = db.get(Job, job_id)
    if not j:
        raise AppError(404, "JOB_NOT_FOUND", f"Job {job_id} not found.")
    return jobs.job_out(jobs.resume_job(db, j))


# ------------------------------------------------------------------ embeddings versioning


@router.get("/projects/{project_id}/embeddings/status")
def get_embedding_status(project_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    project_or_404(db, project_id)
    return embeddings.embedding_status(db, project_id)


@router.post("/projects/{project_id}/reembed", status_code=202)
def trigger_reembed(project_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    project_or_404(db, project_id)
    job = jobs.enqueue_job(
        db,
        "reembed",
        "Re-embedding passages for active model",
        project_id=project_id,
        payload={"project_id": project_id},
        idempotency_key=f"reembed:{project_id}",
    )
    return jobs.job_out(job)
