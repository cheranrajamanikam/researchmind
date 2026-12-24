"""Diagnostics, optional-extras probe, DB integrity, and bundled sample project onboarding."""
from __future__ import annotations

import importlib.metadata as importlib_meta
import platform
import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from .. import __version__
from ..db import check_integrity, db_write_guard, get_db
from ..models import Job, LLMCall, Paper, Project
from ..security import current_user
from ..services import keys, pipeline, settings_store
from ..services.errors import redact_secrets

router = APIRouter(tags=["diagnostics"], dependencies=[Depends(current_user)])

OPTIONAL_EXTRAS = [
    ("google-genai", "Optional Gemini cloud LLM provider"),
    ("keyring", "OS keyring storage for API keys"),
    ("tenacity", "Retry helpers"),
    ("jsonschema", "Taxonomy JSON Schema validation"),
    ("scikit-learn", "Literature graph semantic clustering"),
    ("python-docx", "DOCX manuscript export and draft checker"),
    ("huey", "Optional external job queue backend"),
    ("sqlite-vec", "Optional native vector search"),
    ("sentence-transformers", "Optional cross-encoder claim verifier / reranker"),
    ("umap-learn", "Optional graph dimensionality reduction"),
    ("hdbscan", "Optional density-based graph clustering"),
    ("ocrmypdf", "Optional OCR for scanned PDFs"),
    ("pymupdf4llm", "Optional layout-aware PDF parser"),
]


def installed_extras() -> list[dict[str, Any]]:
    dist_map = {d.metadata["Name"].lower(): d.version for d in importlib_meta.distributions() if d.metadata.get("Name")}
    return [
        {"package": pkg, "installed": pkg.lower() in dist_map, "version": dist_map.get(pkg.lower()), "purpose": why}
        for pkg, why in OPTIONAL_EXTRAS
    ]


@router.get("/system/diagnostics")
def get_diagnostics(db: Session = Depends(get_db)) -> dict[str, Any]:
    cfg = settings_store.get_all(db)
    ok_db, integrity = check_integrity()
    try:
        rev = db.execute(text("SELECT version_num FROM alembic_version")).scalar()
    except Exception:  # noqa: BLE001
        rev = None
    recent_jobs = [
        {"id": j.id, "job_type": j.job_type, "state": j.state, "progress": j.progress, "error": redact_secrets(j.error or "")}
        for j in db.query(Job).order_by(Job.id.desc()).limit(10).all()
    ]
    recent_errors = [
        {"id": r.id, "provider": r.provider, "model": r.model, "task": r.task, "status": r.status, "error_code": r.error_code, "created_at": r.created_at.isoformat() if r.created_at else None}
        for r in db.query(LLMCall).filter(LLMCall.status.in_(["error", "blocked"])).order_by(LLMCall.id.desc()).limit(10).all()
    ]
    return {
        "app_version": __version__,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "db_integrity": {"ok": ok_db, "detail": integrity},
        "migration_head": rev,
        "flags": {
            "llm_provider": cfg.get("llm_provider"),
            "cloud_enabled": bool(cfg.get("cloud_enabled")),
            "online_discovery": bool(cfg.get("online_discovery")),
            "pdf_fetch": bool(cfg.get("pdf_fetch")),
            "debug_log_prompts": bool(cfg.get("debug_log_prompts")),
        },
        "gemini_key": keys.key_status(),
        "extras": installed_extras(),
        "recent_jobs": recent_jobs,
        "recent_errors": recent_errors,
    }


@router.post("/onboarding/sample-project", status_code=201)
def create_sample_project(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Create a project loaded with the 4 bundled synthetic sample PDFs so every feature works in minutes."""
    import shutil

    from eval.samples import write_samples  # type: ignore[import-not-found]

    from ..config import get_settings

    cfg = get_settings()
    with db_write_guard():
        p = Project(
            name="Sample RAG Survey (Synthetic)",
            question="How do retrieval depth and passage position affect citation faithfulness in open-domain QA?",
            local_only=True,
        )
        db.add(p)
        db.commit()
        pid = p.id

    tmp_dir = Path(tempfile.mkdtemp(prefix="rm-sample-"))
    created_ids: list[int] = []
    try:
        for spec, path in write_samples(tmp_dir):
            dest = cfg.papers_dir / f"sample-{pid}-{path.name}"
            shutil.copy2(path, dest)
            digest = pipeline.sha256_file(dest)
            paper = Paper(
                project_id=pid, title=spec["title"], authors=spec["authors"], year=spec["year"],
                filename=path.name, file_path=str(dest), sha256=digest, status="queued", stage="Waiting for a processing slot",
            )
            with db_write_guard():
                db.add(paper)
                db.commit()
                created_ids.append(paper.id)
            pipeline.enqueue(paper.id)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    return {"project_id": pid, "name": p.name, "papers_added": len(created_ids)}
