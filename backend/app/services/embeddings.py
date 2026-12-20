"""Embedding versioning: never mix vectors across (provider, model) pairs; mark stale & re-embed."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from ..db import SessionLocal, db_write_guard
from ..models import Chunk, Paper
from . import jobs, settings_store
from .llm import get_router
from .retrieval import VECTOR_CACHE, to_blob

EMBED_BATCH = 16


def active_embedder(db: Session) -> tuple[str, str]:
    cfg = settings_store.get_all(db)
    task_map = cfg.get("task_providers") or {}
    provider = task_map.get("embed") or cfg.get("llm_provider") or "ollama"
    if provider == "gemini":
        return "gemini", cfg.get("gemini_embed_model") or ""
    return "ollama", cfg.get("embed_model") or ""


def mark_stale_for_embedder(db: Session, provider: str, model: str) -> int:
    """Mark any embedded chunk whose (provider, model) differs from the active embedder as stale."""
    with db_write_guard():
        q = db.query(Chunk).filter(Chunk.embedding.isnot(None))
        changed = 0
        for c in q.all():
            c_prov = c.embedding_provider or "ollama"
            c_mod = c.embedding_model or ""
            should_stale = (c_prov != provider) or (c_mod != model)
            if bool(c.embedding_stale) != should_stale:
                c.embedding_stale = should_stale
                changed += 1
        db.commit()
    VECTOR_CACHE.bump()
    return changed


def embedding_status(db: Session, project_id: int | None = None) -> dict[str, Any]:
    prov, mod = active_embedder(db)
    q = db.query(Chunk).join(Paper, Paper.id == Chunk.paper_id)
    if project_id:
        q = q.filter(Paper.project_id == project_id)
    total = q.count()
    embedded = q.filter(Chunk.embedding.isnot(None)).count()
    stale = q.filter(Chunk.embedding.isnot(None), Chunk.embedding_stale.is_(True)).count()
    current = q.filter(
        Chunk.embedding.isnot(None),
        Chunk.embedding_stale.is_(False),
        Chunk.embedding_model == mod,
        ((Chunk.embedding_provider == prov) | ((Chunk.embedding_provider.is_(None)) & (prov == "ollama"))),
    ).count()
    return {
        "provider": prov,
        "model": mod,
        "total_chunks": total,
        "embedded_chunks": embedded,
        "current_chunks": current,
        "stale_chunks": stale,
        "needs_reembed": total > 0 and (stale > 0 or current < total),
    }


def _reembed_job(ctx: jobs.JobContext) -> dict[str, Any]:
    payload = ctx.payload()
    project_id = payload.get("project_id")
    db = SessionLocal()
    try:
        prov, mod = active_embedder(db)
        q = db.query(Chunk).join(Paper, Paper.id == Chunk.paper_id)
        if project_id:
            q = q.filter(Paper.project_id == project_id)
        chunks = q.order_by(Chunk.paper_id, Chunk.idx).all()
        total = len(chunks)
        if total == 0:
            return {"embedded": 0, "provider": prov, "model": mod}
        router = get_router(db)
        done = 0
        for start in range(0, total, EMBED_BATCH):
            ctx.check_cancelled()
            batch = chunks[start : start + EMBED_BATCH]
            vecs = router.embed([c.text for c in batch], project_id=project_id, task="embed")
            with db_write_guard():
                for c, v in zip(batch, vecs, strict=True):
                    c.embedding = to_blob(v)
                    c.embedding_provider = router.last_embed_provider or prov
                    c.embedding_model = router.last_embed_model or mod
                    c.embedding_stale = False
                db.commit()
            done += len(batch)
            ctx.progress(int(done * 100 / total), "Re-embedding passages", f"{done} of {total}")
        with db_write_guard():
            p_q = db.query(Paper)
            if project_id:
                p_q = p_q.filter(Paper.project_id == project_id)
            for p in p_q.all():
                p.embedded_count = (
                    db.query(Chunk)
                    .filter(Chunk.paper_id == p.id, Chunk.embedding.isnot(None), Chunk.embedding_stale.is_(False))
                    .count()
                )
            db.commit()
        VECTOR_CACHE.bump()
        return {"embedded": done, "provider": prov, "model": mod}
    finally:
        db.close()


jobs.register_handler("reembed", _reembed_job)
