"""Versioned taxonomy loader (validated with jsonschema) and ResearchBrief service."""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from ..db import db_write_guard
from ..models import Project, ResearchBrief, UserTaxonomyNode, utcnow
from .errors import AppError
from .llm import LLMRequest, get_router
from .llm.errors import LLMError
from .workflow import advance_checkpoint

TAXONOMY_DIR = Path(__file__).resolve().parents[1] / "data" / "taxonomy"


def load_shipped_taxonomy(validate: bool = True) -> dict[str, Any]:
    data = json.loads((TAXONOMY_DIR / "v1.json").read_text(encoding="utf-8"))
    if validate:
        try:
            import jsonschema  # type: ignore[import-not-found]

            schema = json.loads((TAXONOMY_DIR / "schema.json").read_text(encoding="utf-8"))
            jsonschema.validate(instance=data, schema=schema)
        except ImportError:
            pass
    return data


def _slug(label: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")
    return s[:64] or "custom"


def get_merged_taxonomy(db: Session, user_id: int) -> dict[str, Any]:
    tax = copy.deepcopy(load_shipped_taxonomy(validate=False))
    custom = (
        db.query(UserTaxonomyNode)
        .filter(UserTaxonomyNode.user_id == user_id)
        .order_by(UserTaxonomyNode.id.asc())
        .all()
    )
    by_id = {d["id"]: d for d in tax["domains"]}
    for n in custom:
        if n.level == "domain" and n.node_id not in by_id:
            new_d = {"id": n.node_id, "label": n.label, "subfields": [], "problem_types": ["Empirical Study", "Systematic Survey"], "modalities": ["Text / Documents", "Tabular Data"], "custom": True}
            tax["domains"].append(new_d)
            by_id[n.node_id] = new_d
        elif n.level == "subfield" and n.parent_id in by_id:
            if all(sf["id"] != n.node_id for sf in by_id[n.parent_id]["subfields"]):
                by_id[n.parent_id]["subfields"].append({"id": n.node_id, "label": n.label, "custom": True})
        elif n.level == "problem_type" and n.parent_id in by_id:
            if n.label not in by_id[n.parent_id]["problem_types"]:
                by_id[n.parent_id]["problem_types"].append(n.label)
        elif n.level == "modality" and n.parent_id in by_id:
            if n.label not in by_id[n.parent_id]["modalities"]:
                by_id[n.parent_id]["modalities"].append(n.label)
        elif n.level == "constraint" and n.parent_id in tax["constraints"]:
            if n.label not in tax["constraints"][n.parent_id]:
                tax["constraints"][n.parent_id].append(n.label)
    tax["custom_count"] = len(custom)
    return tax


def add_user_node(db: Session, user_id: int, level: str, label: str, parent_id: str | None = None) -> dict[str, Any]:
    allowed = {"domain", "subfield", "problem_type", "modality", "constraint"}
    if level not in allowed:
        raise AppError(422, "INVALID_TAXONOMY_LEVEL", f"Level must be one of {sorted(allowed)}.")
    cleaned = label.strip()
    if not cleaned:
        raise AppError(422, "EMPTY_LABEL", "Label cannot be empty.")
    node_id = _slug(cleaned)
    with db_write_guard():
        row = UserTaxonomyNode(
            user_id=user_id,
            level=level,
            parent_id=parent_id.strip() if parent_id else None,
            node_id=node_id,
            label=cleaned[:200],
        )
        db.add(row)
        db.commit()
    return {"id": row.id, "level": row.level, "parent_id": row.parent_id, "node_id": row.node_id, "label": row.label}


def brief_out(b: ResearchBrief) -> dict[str, Any]:
    return {
        "id": b.id,
        "project_id": b.project_id,
        "version": b.version,
        "status": b.status,
        "interdisciplinary": bool(b.interdisciplinary or len(b.domains or []) > 1),
        "domains": list(b.domains or []),
        "selections": dict(b.selections or {}),
        "constraints": dict(b.constraints or {}),
        "skipped": list(b.skipped or []),
        "summary_notes": b.summary_notes or "",
        "decision_id": b.decision_id,
        "created_at": b.created_at.isoformat() if b.created_at else None,
        "updated_at": b.updated_at.isoformat() if b.updated_at else None,
    }


def latest_brief(db: Session, project_id: int) -> ResearchBrief | None:
    return (
        db.query(ResearchBrief)
        .filter(ResearchBrief.project_id == project_id)
        .order_by(ResearchBrief.version.desc())
        .first()
    )


def save_brief(
    db: Session,
    project: Project,
    *,
    domains: list[str],
    selections: dict[str, Any],
    constraints: dict[str, Any],
    skipped: list[str],
    summary_notes: str = "",
    base_version: int | None = None,
    new_version: bool = False,
) -> ResearchBrief:
    cur = latest_brief(db, project.id)
    if cur is not None and base_version is not None and cur.version != base_version:
        raise AppError(
            409,
            "BRIEF_VERSION_CONFLICT",
            f"Research brief was updated in another tab (expected v{base_version}, current is v{cur.version}).",
            hint="Reload the latest brief before saving to avoid overwriting changes.",
            extra={"current_version": cur.version, "expected_version": base_version},
        )
    interdisciplinary = len(dict.fromkeys(domains)) > 1
    with db_write_guard():
        if cur is None or cur.status == "confirmed" or new_version:
            next_ver = (cur.version + 1) if cur else 1
            b = ResearchBrief(
                project_id=project.id,
                version=next_ver,
                status="draft",
                interdisciplinary=interdisciplinary,
                domains=list(dict.fromkeys(domains)),
                selections=selections,
                constraints=constraints,
                skipped=list(dict.fromkeys(skipped)),
                summary_notes=summary_notes,
            )
            db.add(b)
        else:
            cur.interdisciplinary = interdisciplinary
            cur.domains = list(dict.fromkeys(domains))
            cur.selections = selections
            cur.constraints = constraints
            cur.skipped = list(dict.fromkeys(skipped))
            cur.summary_notes = summary_notes
            cur.updated_at = utcnow()
            b = cur
        if summary_notes.strip() and not project.question.strip():
            project.question = summary_notes.strip()[:2000]
        db.commit()
    return b


def diff_briefs(a: ResearchBrief, b: ResearchBrief) -> dict[str, Any]:
    changes: list[dict[str, Any]] = []
    for field in ("domains", "interdisciplinary", "selections", "constraints", "skipped", "summary_notes"):
        va, vb = getattr(a, field), getattr(b, field)
        if va != vb:
            changes.append({"field": field, "from": va, "to": vb})
    return {"from_version": a.version, "to_version": b.version, "changes": changes}


def confirm_brief(db: Session, project: Project, *, actor: str, rationale: str, version: int | None = None) -> dict[str, Any]:
    b = latest_brief(db, project.id)
    if b is None:
        raise AppError(404, "BRIEF_NOT_FOUND", "Save a Research Brief draft before confirming.")
    if version is not None and b.version != version:
        raise AppError(
            409,
            "BRIEF_VERSION_CONFLICT",
            f"Cannot confirm v{version}; latest version is v{b.version}.",
            hint="Reload the latest brief and confirm it.",
        )
    if not (b.domains or []):
        raise AppError(422, "BRIEF_INCOMPLETE", "Select at least one domain before confirming the brief.")
    wf = advance_checkpoint(
        db,
        project,
        "brief_confirmed",
        actor=actor,
        rationale=rationale,
        artifact_version=b.version,
        confirmed=True,
        reopen=(project.workflow_state != "draft_brief"),
    )
    with db_write_guard():
        b.status = "confirmed"
        cp_dec = wf["checkpoints"][0].get("decision_id")
        if cp_dec:
            b.decision_id = cp_dec
        b.updated_at = utcnow()
        db.commit()
    return {"brief": brief_out(b), "workflow": wf}


def suggest_options(db: Session, project_id: int, level: str, context: dict[str, Any]) -> dict[str, Any]:
    router = get_router(db)
    schema = {"type": "object", "properties": {"options": {"type": "array", "items": {"type": "string"}}}, "required": ["options"]}
    req = LLMRequest(
        system="Propose 4 to 6 concise research taxonomy options for the requested level. Return JSON {\"options\": [...]}.",
        user=json.dumps({"level": level, "context": context})[:2000],
        json_schema=schema,
        task="brief",
    )
    try:
        data, resp = router.generate_json(req, project_id=project_id, retry_attempts=1)
        opts = [str(x).strip() for x in data.get("options", []) if str(x).strip()][:8]
        return {
            "available": True,
            "source": "ai",
            "provider": resp.provider,
            "model": resp.model,
            "options": opts,
            "note": "AI suggestion — nothing is applied until you click an option.",
        }
    except LLMError as e:
        return {
            "available": False,
            "source": "none",
            "options": [],
            "reason": e.message,
            "code": e.code,
        }


def brief_context_text(db: Session, project_id: int) -> str:
    b = latest_brief(db, project_id)
    if not b:
        return ""
    parts = [f"Domains: {', '.join(b.domains or [])}"]
    if b.interdisciplinary:
        parts.append("Interdisciplinary: yes")
    for dom, sel in (b.selections or {}).items():
        if isinstance(sel, dict):
            sf = ", ".join(sel.get("subfields") or [])
            pt = ", ".join(sel.get("problem_types") or [])
            md = ", ".join(sel.get("modalities") or [])
            parts.append(f"[{dom}] subfields={sf}; problems={pt}; modalities={md}")
    if b.summary_notes:
        parts.append(f"Notes: {b.summary_notes}")
    return " | ".join(parts)
