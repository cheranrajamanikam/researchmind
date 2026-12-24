"""Unit tests for services.evidence and old-DB upgrade test for migration 0009."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from app.db import SessionLocal
from app.models import Evidence
from app.services.evidence import get_or_create_span

BACKEND_DIR = Path(__file__).resolve().parents[1]


def test_get_or_create_span_dedups_and_tracks_resolution(uploaded):
    paper_id = next(iter(uploaded.values()))["id"]
    with SessionLocal() as db:
        from app.models import Page

        pg = db.query(Page).filter(Page.paper_id == paper_id, Page.number == 1).first()
        quote = pg.text.strip()[:45]
        s1 = get_or_create_span(db, paper_id=paper_id, page=1, text=quote)
        s2 = get_or_create_span(db, paper_id=paper_id, page=1, text=quote)
        assert s1.id == s2.id
        assert s1.status == "resolved"
        assert s1.start is not None and s1.end == s1.start + len(quote)

        missing = get_or_create_span(db, paper_id=paper_id, page=1, text="This quote does not exist anywhere on page 1.")
        assert missing.status == "unresolved"
        assert missing.start is None and missing.end is None
        db.commit()


def test_migration_0009_backfills_old_0008_database(tmp_path):
    db_file = tmp_path / "old_0008.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "0008")

    now = datetime.now(timezone.utc).isoformat()
    conn = sqlite3.connect(db_file)
    try:
        conn.execute(
            "INSERT INTO projects (id, name, question, think_first, local_only, workflow_state, workflow_version, created_at, updated_at) "
            "VALUES (1, 'Legacy Proj', 'Q', 0, 1, 'draft_brief', 1, ?, ?)",
            (now, now),
        )
        conn.execute(
            "INSERT INTO papers (id, project_id, title, filename, file_path, sha256, status, stage, progress, page_count, created_at) "
            "VALUES (1, 1, 'Test Paper', 't.pdf', '/tmp/t.pdf', 'abc123', 'ready', 'Ready', 100, 1, ?)",
            (now,),
        )
        conn.execute(
            "INSERT INTO pages (id, paper_id, number, text) VALUES (1, 1, 1, ?)",
            ("Adaptive Retrieval yields 41.2 exact match on Natural Questions.",),
        )
        conn.execute(
            "INSERT INTO graph_edges (id, project_id, layer, source_id, target_id, relation, paper_id, page, quote, weight, created_at) "
            "VALUES (1, 1, 'concept', 'paper:1', 'concept:nq', 'dataset', 1, 1, '41.2 exact match', 1.0, ?)",
            (now,),
        )
        conn.execute(
            "INSERT INTO graph_edges (id, project_id, layer, source_id, target_id, relation, paper_id, page, quote, weight, created_at) "
            "VALUES (2, 1, 'concept', 'paper:1', 'concept:missing', 'dataset', 1, 1, 'Not in page text', 1.0, ?)",
            (now,),
        )
        conn.execute(
            "INSERT INTO topic_candidates (id, project_id, title, framing, existing_work, open_gap, evidence, evidence_status, feasibility, risks, user_scores, prior_work_summary, status, rejection_reason, norm_key, created_at, updated_at) "
            "VALUES (1, 1, 'T1', '', '', '', ?, 'grounded', '{}', '[]', '{}', '{}', 'candidate', '', 't1', ?, ?)",
            (json.dumps([{"paper_id": 1, "page": 1, "quote": "Adaptive Retrieval yields 41.2"}]), now, now),
        )
        conn.execute(
            "INSERT INTO survey_paragraphs (id, project_id, section_id, section_title, order_idx, draft_text, citations, unsupported_flags, provider, model, status, created_at, updated_at) "
            "VALUES (1, 1, 's1', 'Sec 1', 0, 'Draft text', ?, '[]', 'ollama', 'q', 'suggested', ?, ?)",
            (json.dumps([{"paper_id": 1, "page": 1, "quote": "41.2 exact match"}]), now, now),
        )
        conn.commit()
    finally:
        conn.close()

    # Upgrade from 0008 -> head (0009)
    command.upgrade(cfg, "head")

    conn = sqlite3.connect(db_file)
    try:
        ev_rows = conn.execute("SELECT id, status, start, end, text FROM evidence ORDER BY id").fetchall()
        assert len(ev_rows) == 3  # '41.2 exact match' deduplicated between graph_edge & survey_paragraph
        by_text = {r[4]: (r[1], r[2], r[3]) for r in ev_rows}
        assert by_text["41.2 exact match"][0] == "resolved"
        assert by_text["41.2 exact match"][1] == 26
        assert by_text["Not in page text"] == ("unresolved", None, None)
        assert by_text["Adaptive Retrieval yields 41.2"][0] == "resolved"

        g1 = conn.execute("SELECT evidence_id FROM graph_edges WHERE id = 1").fetchone()[0]
        s1 = conn.execute("SELECT evidence_id FROM survey_paragraphs WHERE id = 1").fetchone()[0]
        t1 = conn.execute("SELECT evidence_id FROM topic_candidates WHERE id = 1").fetchone()[0]
        assert g1 is not None and g1 == s1
        assert t1 is not None
    finally:
        conn.close()
    assert Evidence.__tablename__ == "evidence"
