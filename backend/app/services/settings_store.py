"""User-editable settings persisted in the database, with typed defaults."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import AppSetting


def _defaults() -> dict[str, Any]:
    s = get_settings()
    return {
        "llm_provider": s.llm_provider,
        "task_providers": s.task_provider_overrides(),
        "ollama_url": s.ollama_url,
        "answer_model": s.answer_model,
        "embed_model": s.embed_model,
        "gemini_model": s.gemini_model,
        "gemini_embed_model": s.gemini_embed_model,
        "cloud_enabled": s.cloud_enabled,
        "online_discovery": s.online_discovery,
        "pdf_fetch": s.pdf_fetch,
        "contact_email": s.contact_email,
        "debug_log_prompts": s.debug_log_prompts,
        "think_first_default": False,
        "tolerance": 5,
        "allow_fallback_to_local": True,
    }


def get_all(db: Session) -> dict[str, Any]:
    out = _defaults()
    for row in db.query(AppSetting).all():
        if row.key in out:
            default = out[row.key]
            if isinstance(default, bool):
                out[row.key] = row.value == "true"
            elif isinstance(default, int):
                try:
                    out[row.key] = int(row.value)
                except ValueError:
                    pass
            elif isinstance(default, dict):
                try:
                    parsed = json.loads(row.value)
                    if isinstance(parsed, dict):
                        out[row.key] = parsed
                except (ValueError, TypeError):
                    pass
            else:
                out[row.key] = row.value
    return out


def update(db: Session, values: dict[str, Any]) -> dict[str, Any]:
    allowed = _defaults().keys()
    for key, value in values.items():
        if key not in allowed or value is None:
            continue
        if isinstance(value, bool):
            text = "true" if value else "false"
        elif isinstance(value, dict):
            text = json.dumps(value)
        else:
            text = str(value)
        row = db.get(AppSetting, key)
        if row:
            row.value = text
        else:
            db.add(AppSetting(key=key, value=text))
    db.commit()
    return get_all(db)
