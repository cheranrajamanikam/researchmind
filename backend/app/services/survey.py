"""Literature survey pipeline services (Checkpoints 3-8): plans, screening/PRISMA, cards, outline, synthesis."""
from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from ..db import db_write_guard
from ..models import (
    AcquisitionAttempt,
    ExtractedField,
    Page,
    Paper,
    PaperCard,
    Project,
    ScreeningItem,
    SearchPlan,
    SurveyOutline,
    SurveyParagraph,
    TopicCandidate,
    utcnow,
)
from . import discovery, pdf_fetch, pipeline, settings_store
from .compare import find_conflicts, paper_label
from .errors import AppError
from .gaps import build_gap_map
from .grounding import answer_question
from .llm import get_llm
from .text import best_quote, content_terms, split_sentences
from .workflow import advance_checkpoint


def draft_search_plan(db: Session, project: Project) -> SearchPlan:
    selected = (
        db.query(TopicCandidate)
        .filter(TopicCandidate.project_id == project.id, TopicCandidate.status == "selected")
        .first()
    )
    seed_text = f"{selected.title}. {selected.open_gap}" if selected else (project.question or project.name)
    qs = discovery.generate_queries(get_llm(db), seed_text)
    if not qs:
        qs = [discovery.clean_query(project.name)]
    with db_write_guard():
        plan = SearchPlan(
            project_id=project.id,
            queries=qs,
            sources=["Local library", "OpenAlex", "Semantic Scholar", "arXiv"],
            status="draft",
        )
        db.add(plan)
        db.commit()
    return plan


def execute_search_plan(db: Session, project: Project, plan: SearchPlan) -> dict[str, Any]:
    online = bool(settings_store.get_all(db).get("online_discovery", False))
    rec = discovery.run_discovery(
        db,
        project.id,
        project.question or project.name,
        list(plan.queries or []),
        online,
        get_llm(db),
        kind="discovery",
        limit=20,
    )
    terms = content_terms(" ".join(plan.queries or []) or project.question or project.name)
    added = 0
    existing_titles = {
        re.sub(r"[^a-z0-9]+", " ", r[0].lower()).strip()
        for r in db.query(ScreeningItem.title).filter(ScreeningItem.project_id == project.id).all()
    }
    with db_write_guard():
        for c in rec.get("results", []):
            nt = re.sub(r"[^a-z0-9]+", " ", (c.get("title") or "").lower()).strip()
            if not nt or nt in existing_titles:
                continue
            existing_titles.add(nt)
            quote = c.get("why") or ""
            suggestion = "include" if quote and c.get("score", 0) >= 0.25 else ("maybe" if quote else "exclude")
            db.add(ScreeningItem(
                project_id=project.id,
                title=c["title"][:500],
                authors=c.get("authors", "")[:500],
                year=c.get("year"),
                url=c.get("url", "")[:600],
                oa_pdf_url=(c.get("url", "") if str(c.get("url", "")).lower().endswith(".pdf") else "")[:600],
                source=c.get("source", "")[:60],
                abstract=quote,
                paper_id=c.get("paper_id"),
                ai_suggestion=suggestion,
                ai_reason_quote=quote or best_quote(c.get("title", ""), terms),
                decision="pending",
            ))
            added += 1
        plan.status = "executed"
        plan.receipt_id = rec["id"]
        plan.updated_at = utcnow()
        db.commit()
    return {"receipt": rec, "screening_added": added}


def prisma_counts(db: Session, project_id: int) -> dict[str, Any]:
    items = db.query(ScreeningItem).filter(ScreeningItem.project_id == project_id).all()
    reasons: dict[str, int] = {}
    for it in items:
        if it.decision == "exclude":
            r = it.exclude_reason.strip() or "No reason specified"
            reasons[r] = reasons.get(r, 0) + 1
    return {
        "identified": len(items),
        "deduplicated": len(items),
        "screened": sum(1 for i in items if i.decision != "pending"),
        "pending": sum(1 for i in items if i.decision == "pending"),
        "included": sum(1 for i in items if i.decision == "include"),
        "maybe": sum(1 for i in items if i.decision == "maybe"),
        "excluded": sum(1 for i in items if i.decision == "exclude"),
        "excluded_reasons": reasons,
    }


def acquire_included_pdfs(db: Session, project: Project, *, transport=None, resolver=None) -> list[dict[str, Any]]:
    enabled = bool(settings_store.get_all(db).get("pdf_fetch", False))
    items = db.query(ScreeningItem).filter(ScreeningItem.project_id == project.id, ScreeningItem.decision == "include").all()
    out: list[dict[str, Any]] = []
    for it in items:
        if it.paper_id:
            out.append({"item_id": it.id, "title": it.title, "status": "already_in_library", "paper_id": it.paper_id, "reason": ""})
            continue
        url = (it.oa_pdf_url or "").strip()
        if not url:
            status, reason, pid = "skipped", "No open-access PDF URL available. Upload manually.", None
        elif not enabled:
            status, reason, pid = "skipped", "PDF fetching is disabled in Settings. Upload manually.", None
        else:
            host = (urlparse(url).hostname or "").lower()
            allowed = set(pdf_fetch.DEFAULT_ALLOWED_HOSTS)
            if host and host.startswith("arxiv."):
                allowed.add(host)
            try:
                kwargs: dict[str, Any] = {"allowed_hosts": allowed}
                if transport is not None:
                    kwargs["transport"] = transport
                if resolver is not None:
                    kwargs["resolver"] = resolver
                dest = pdf_fetch.fetch_oa_pdf(url, **kwargs)
                digest = pipeline.sha256_file(dest)
                paper = Paper(
                    project_id=project.id, title=it.title[:500], authors=it.authors[:500], year=it.year,
                    filename=dest.name, file_path=str(dest), sha256=digest, status="queued", stage="Downloaded OA PDF",
                )
                with db_write_guard():
                    db.add(paper)
                    db.commit()
                pipeline.enqueue(paper.id)
                it.paper_id = paper.id
                status, reason, pid = "downloaded", "Fetched safely via allowlisted HTTPS OA URL.", paper.id
            except pdf_fetch.FetchBlocked as e:
                status, reason, pid = e.code, e.reason, None
        with db_write_guard():
            db.add(AcquisitionAttempt(project_id=project.id, screening_item_id=it.id, url=url[:600], status=status, reason=reason, paper_id=pid))
            db.commit()
        out.append({"item_id": it.id, "title": it.title, "status": status, "paper_id": pid, "reason": reason})
    return out


def build_paper_cards(db: Session, project: Project) -> list[dict[str, Any]]:
    papers = db.query(Paper).filter(Paper.project_id == project.id).all()
    for p in papers:
        pages = db.query(Page).filter(Page.paper_id == p.id).order_by(Page.number).all()
        ext = {f.name: f for f in db.query(ExtractedField).filter(ExtractedField.paper_id == p.id).all()}

        def _pick_field(name: str) -> dict[str, Any]:
            f = ext.get(name)
            if f and f.value and f.status not in ("not_reported", "rejected"):
                return {"value": f.value, "page": f.page, "quote": f.quote}
            return {"value": "", "page": None, "quote": ""}

        def _cue(pattern: str) -> dict[str, Any]:
            rx = re.compile(pattern, re.I)
            for pg in pages:
                for sent in split_sentences(pg.text):
                    if len(sent.split()) >= 6 and rx.search(sent):
                        return {"value": sent[:240], "page": pg.number, "quote": sent}
            return {"value": "", "page": None, "quote": ""}

        cards_data = {
            "problem": _cue(r"\b(we study|we investigate|we address|problem|challenge|abstract)\b"),
            "method": _pick_field("Method") if _pick_field("Method")["value"] else _cue(r"\b(we propose|our method|approach|algorithm)\b"),
            "data": _pick_field("Dataset") if _pick_field("Dataset")["value"] else _cue(r"\b(dataset|corpus|benchmark|evaluate on)\b"),
            "results": _pick_field("Metric value") if _pick_field("Metric value")["value"] else _cue(r"\b(obtains?|achieves?|reaches?|results?)\b"),
            "limitations": _pick_field("Limitations") if _pick_field("Limitations")["value"] else _cue(r"\b(limitations?|we only|we did not|could not)\b"),
            "future_work": _cue(r"\b(future work|future research|we leave|remains? underexplored)\b"),
        }
        if p.status == "no_text":
            cards_data["status"] = {"value": "Scanned PDF (no OCR installed)", "page": None, "quote": ""}
        with db_write_guard():
            existing = db.query(PaperCard).filter(PaperCard.project_id == project.id, PaperCard.paper_id == p.id).first()
            if existing:
                existing.fields = cards_data
                existing.updated_at = utcnow()
            else:
                db.add(PaperCard(project_id=project.id, paper_id=p.id, fields=cards_data))
            db.commit()
    return list_paper_cards(db, project.id)


def list_paper_cards(db: Session, project_id: int) -> list[dict[str, Any]]:
    rows = db.query(PaperCard).filter(PaperCard.project_id == project_id).all()
    papers = {p.id: p for p in db.query(Paper).filter(Paper.project_id == project_id).all()}
    return [
        {
            "id": r.id,
            "paper_id": r.paper_id,
            "paper_title": papers[r.paper_id].title if r.paper_id in papers else "",
            "paper_label": paper_label(papers[r.paper_id]) if r.paper_id in papers else "",
            "paper_status": papers[r.paper_id].status if r.paper_id in papers else "",
            "fields": r.fields or {},
            "spot_checked": r.spot_checked,
            "agreed": r.agreed,
            "note": r.note,
        }
        for r in rows
    ]


def ensure_outline(db: Session, project: Project) -> SurveyOutline:
    cur = db.query(SurveyOutline).filter(SurveyOutline.project_id == project.id).order_by(SurveyOutline.id.desc()).first()
    if cur:
        return cur
    gaps = build_gap_map(db, project.id, None)
    sections = [{"id": "background", "title": "Background & Problem Framing", "notes": project.question or ""}]
    for i, c in enumerate(gaps.get("clusters", [])[:3], start=1):
        sections.append({"id": f"theme_{i}", "title": f"Theme {i}: {c['label']}", "notes": f"{c['paper_count']} paper(s)"})
    sections.append({"id": "contradictions", "title": "Contradictions & Setup Differences", "notes": ""})
    sections.append({"id": "gaps", "title": "Open Gaps & Future Directions", "notes": ""})
    with db_write_guard():
        cur = SurveyOutline(project_id=project.id, sections=sections, status="draft")
        db.add(cur)
        db.commit()
    return cur


def draft_survey_sections(db: Session, project: Project) -> list[dict[str, Any]]:
    outline = ensure_outline(db, project)
    llm = get_llm(db)
    conflicts = find_conflicts(db, project.id, float(settings_store.get_all(db).get("tolerance", 5)))
    gaps = build_gap_map(db, project.id, llm)

    with db_write_guard():
        db.query(SurveyParagraph).filter(SurveyParagraph.project_id == project.id, SurveyParagraph.status == "suggested").delete()
        db.commit()

    created: list[SurveyParagraph] = []
    for idx, sec in enumerate(outline.sections or []):
        sec_id = str(sec.get("id") or f"sec_{idx}")
        sec_title = str(sec.get("title") or f"Section {idx + 1}")
        q = f"{sec_title}. {project.question or ''}".strip()
        ans = answer_question(db, q, project.id, llm)
        text = ans.content
        cites = ans.citations
        unsupported: list[dict[str, str]] = []
        if sec_id == "contradictions" and conflicts:
            lines = [f"Candidate conflict: {c['title']} differs by {c['relative_difference_pct']}% ({c['a']['display']} vs {c['b']['display']})." for c in conflicts[:3]]
            text = " ".join(lines)
            cites = [
                {"n": i + 1, "paper_id": c["a"]["paper_id"], "paper_title": c["a"]["paper_title"], "page": c["a"]["page"], "quote": c["a"]["quote"]}
                for i, c in enumerate(conflicts[:3])
            ]
        elif sec_id == "gaps" and gaps.get("clusters"):
            lines = [f"Cluster '{c['label']}' appears across {c['paper_count']} paper(s)." for c in gaps["clusters"][:3]]
            text = " ".join(lines)
            cites = [
                {"n": i + 1, "paper_id": c["statements"][0]["paper_id"], "paper_title": c["statements"][0]["paper_title"],
                 "page": c["statements"][0]["page"], "quote": c["statements"][0]["quote"]}
                for i, c in enumerate(gaps["clusters"][:3]) if c.get("statements")
            ]
        elif ans.status == "insufficient":
            unsupported.append({"sentence": text, "reason": "Insufficient evidence in library for this section."})
        elif not cites:
            unsupported.append({"sentence": text, "reason": "No backend-resolved citation attached."})

        # Sentence-level support check (conservative lexical check; never hides flagged sentences)
        for sent in split_sentences(text):
            if cites and not re.search(r"\[\d+\]", sent) and sec_id not in ("contradictions", "gaps"):
                if not any(len(set(content_terms(sent)) & set(content_terms(c.get("quote", "")))) >= 1 for c in cites):
                    unsupported.append({"sentence": sent, "reason": "No supporting quote matched this sentence."})

        with db_write_guard():
            from .evidence import get_or_create_span

            first_ev_id = None
            for c_item in cites:
                if isinstance(c_item, dict) and c_item.get("paper_id") and c_item.get("quote"):
                    first_ev_id = get_or_create_span(
                        db, paper_id=int(c_item["paper_id"]), page=int(c_item.get("page") or 1), text=str(c_item["quote"])
                    ).id
                    break
            p = SurveyParagraph(
                project_id=project.id,
                section_id=sec_id,
                section_title=sec_title,
                order_idx=idx,
                draft_text=text,
                citations=cites,
                evidence_id=first_ev_id,
                unsupported_flags=unsupported,
                provider=str(ans.meta.get("provider") or "ollama"),
                model=str(ans.meta.get("model") or ""),
                status="suggested",
            )
            db.add(p)
            db.commit()
            created.append(p)
    return [paragraph_out(p) for p in created]


def paragraph_out(p: SurveyParagraph) -> dict[str, Any]:
    return {
        "id": p.id,
        "project_id": p.project_id,
        "section_id": p.section_id,
        "section_title": p.section_title,
        "order_idx": p.order_idx,
        "draft_text": p.draft_text,
        "edited_text": p.edited_text,
        "effective_text": p.edited_text if p.status == "edited" and p.edited_text else p.draft_text,
        "citations": p.citations or [],
        "unsupported_flags": p.unsupported_flags or [],
        "provider": p.provider,
        "model": p.model,
        "status": p.status,
    }


def accept_survey_checkpoint(db: Session, project: Project, *, actor: str, rationale: str) -> dict[str, Any]:
    accepted = (
        db.query(SurveyParagraph)
        .filter(SurveyParagraph.project_id == project.id, SurveyParagraph.status.in_(["accepted", "edited"]))
        .count()
    )
    if accepted == 0:
        raise AppError(422, "NO_ACCEPTED_PARAGRAPHS", "Accept or edit at least one survey paragraph before passing Checkpoint 8.")
    wf = advance_checkpoint(
        db,
        project,
        "survey_accepted",
        actor=actor,
        rationale=rationale,
        artifact_version=1,
        confirmed=True,
        reopen=(project.workflow_state != "outline_approved"),
    )
    return {"accepted_paragraphs": accepted, "workflow": wf}
