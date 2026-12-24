"""add evidence span table and link evidence_id columns

Revision ID: 0009
Revises: 0008
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

_dt = sa.DateTime(timezone=True)


def _hash(text: str) -> str:
    return hashlib.sha256((text or "").strip().encode("utf-8")).hexdigest()


def _parse_json_list(val) -> list:
    if isinstance(val, list):
        return val
    if isinstance(val, str) and val.strip():
        try:
            parsed = json.loads(val)
            return parsed if isinstance(parsed, list) else []
        except ValueError:
            return []
    return []


def upgrade() -> None:
    op.create_table(
        "evidence",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("paper_id", sa.Integer, sa.ForeignKey("papers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("page", sa.Integer, nullable=False),
        sa.Column("start", sa.Integer, nullable=True),
        sa.Column("end", sa.Integer, nullable=True),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("text_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="resolved"),
        sa.Column("created_at", _dt, nullable=False),
    )
    op.create_index("ix_evidence_paper_id", "evidence", ["paper_id"])
    op.create_index("ix_evidence_lookup", "evidence", ["paper_id", "page", "text_hash"])

    for tbl in ("topic_candidates", "survey_paragraphs", "graph_edges"):
        with op.batch_alter_table(tbl) as batch:
            batch.add_column(sa.Column("evidence_id", sa.Integer, nullable=True))
            batch.create_foreign_key(f"fk_{tbl}_evidence_id", "evidence", ["evidence_id"], ["id"], ondelete="SET NULL")
            batch.create_index(f"ix_{tbl}_evidence_id", ["evidence_id"])

    # Backfill evidence spans from existing graph_edges, topic_candidates, and survey_paragraphs
    bind = op.get_bind()
    pages_cache: dict[tuple[int, int], str] = {}
    for pid, num, text in bind.execute(sa.text("SELECT paper_id, number, text FROM pages")).fetchall():
        pages_cache[(int(pid), int(num))] = text or ""

    existing_papers = {int(r[0]) for r in bind.execute(sa.text("SELECT id FROM papers")).fetchall()}
    span_cache: dict[tuple[int, int, str], int] = {}
    now = datetime.now(timezone.utc)

    def ensure_span(paper_id: int, page: int, text: str) -> int | None:
        cleaned = (text or "").strip()
        if not cleaned or paper_id not in existing_papers:
            return None
        th = _hash(cleaned)
        key = (paper_id, page, th)
        if key in span_cache:
            return span_cache[key]
        page_text = pages_cache.get((paper_id, page), "")
        idx = page_text.find(cleaned) if page_text else -1
        start = idx if idx >= 0 else None
        end = idx + len(cleaned) if idx >= 0 else None
        status = "resolved" if idx >= 0 else "unresolved"
        res = bind.execute(
            sa.text(
                "INSERT INTO evidence (paper_id, page, start, end, text, text_hash, status, created_at) "
                "VALUES (:paper_id, :page, :start, :end, :text, :text_hash, :status, :created_at)"
            ),
            {
                "paper_id": paper_id,
                "page": page,
                "start": start,
                "end": end,
                "text": cleaned,
                "text_hash": th,
                "status": status,
                "created_at": now,
            },
        )
        ev_id = int(res.lastrowid)
        span_cache[key] = ev_id
        return ev_id

    for eid, pid, page, quote in bind.execute(sa.text("SELECT id, paper_id, page, quote FROM graph_edges")).fetchall():
        if pid is not None and page is not None and quote:
            ev_id = ensure_span(int(pid), int(page), str(quote))
            if ev_id is not None:
                bind.execute(sa.text("UPDATE graph_edges SET evidence_id = :ev WHERE id = :id"), {"ev": ev_id, "id": eid})

    for tid, ev_json in bind.execute(sa.text("SELECT id, evidence FROM topic_candidates")).fetchall():
        items = _parse_json_list(ev_json)
        for it in items:
            if isinstance(it, dict) and it.get("paper_id") and it.get("quote"):
                ev_id = ensure_span(int(it["paper_id"]), int(it.get("page") or 1), str(it["quote"]))
                if ev_id is not None:
                    bind.execute(sa.text("UPDATE topic_candidates SET evidence_id = :ev WHERE id = :id"), {"ev": ev_id, "id": tid})
                    break

    for sid, c_json in bind.execute(sa.text("SELECT id, citations FROM survey_paragraphs")).fetchall():
        items = _parse_json_list(c_json)
        for it in items:
            if isinstance(it, dict) and it.get("paper_id") and it.get("quote"):
                ev_id = ensure_span(int(it["paper_id"]), int(it.get("page") or 1), str(it["quote"]))
                if ev_id is not None:
                    bind.execute(sa.text("UPDATE survey_paragraphs SET evidence_id = :ev WHERE id = :id"), {"ev": ev_id, "id": sid})
                    break


def downgrade() -> None:
    for tbl in ("graph_edges", "survey_paragraphs", "topic_candidates"):
        with op.batch_alter_table(tbl) as batch:
            batch.drop_index(f"ix_{tbl}_evidence_id")
            batch.drop_constraint(f"fk_{tbl}_evidence_id", type_="foreignkey")
            batch.drop_column("evidence_id")
    op.drop_index("ix_evidence_lookup", table_name="evidence")
    op.drop_index("ix_evidence_paper_id", table_name="evidence")
    op.drop_table("evidence")
