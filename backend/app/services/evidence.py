"""Normalized verbatim evidence span storage and deduplication."""
from __future__ import annotations

import hashlib

from sqlalchemy.orm import Session

from ..models import Evidence, Page


def compute_text_hash(text: str) -> str:
    return hashlib.sha256((text or "").strip().encode("utf-8")).hexdigest()


def locate_verbatim_span(page_text: str, quote: str) -> tuple[int | None, int | None]:
    """Return (start, end) character offsets when quote appears verbatim in page_text."""
    needle = (quote or "").strip()
    if not needle or not page_text:
        return None, None
    idx = page_text.find(needle)
    if idx < 0:
        return None, None
    return idx, idx + len(needle)


def get_or_create_span(
    db: Session,
    *,
    paper_id: int,
    page: int,
    text: str,
) -> Evidence:
    """Return an existing Evidence span matching (paper_id, page, text_hash) or create one."""
    cleaned = (text or "").strip()
    text_hash = compute_text_hash(cleaned)
    existing = (
        db.query(Evidence)
        .filter(Evidence.paper_id == paper_id, Evidence.page == page, Evidence.text_hash == text_hash)
        .first()
    )
    if existing:
        return existing

    pg = db.query(Page).filter(Page.paper_id == paper_id, Page.number == page).first()
    start, end = locate_verbatim_span(pg.text if pg else "", cleaned)
    status = "resolved" if start is not None else "unresolved"
    ev = Evidence(
        paper_id=paper_id,
        page=page,
        start=start,
        end=end,
        text=cleaned,
        text_hash=text_hash,
        status=status,
    )
    db.add(ev)
    db.flush()
    return ev
