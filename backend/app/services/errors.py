"""Unified API error model, request-id context, and secret redaction."""
from __future__ import annotations

import re
import uuid
from contextvars import ContextVar
from typing import Any

from fastapi.responses import JSONResponse

_request_id_var: ContextVar[str] = ContextVar("rm_request_id", default="")
_job_id_var: ContextVar[str] = ContextVar("rm_job_id", default="")

_SECRET_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}\b"),
    re.compile(r"\bAQ\.[0-9A-Za-z_\-]{20,}\b"),
    re.compile(r"(Bearer\s+)[0-9A-Za-z._\-]{16,}", re.I),
    re.compile(r"((?:api[_-]?key|secret|token|password|authorization)\s*[:=]\s*['\"]?)([^\s'\",;}{]{6,})", re.I),
]
_registered_secrets: set[str] = set()


def register_secret_for_redaction(secret: str | None) -> None:
    if secret and len(secret.strip()) >= 8:
        _registered_secrets.add(secret.strip())


def redact_secrets(text: str) -> str:
    if not text:
        return text
    out = text
    for s in list(_registered_secrets):
        if s in out:
            out = out.replace(s, "[REDACTED]")
    out = _SECRET_PATTERNS[0].sub("[REDACTED_KEY]", out)
    out = _SECRET_PATTERNS[1].sub("[REDACTED_KEY]", out)
    out = _SECRET_PATTERNS[2].sub(r"\1[REDACTED]", out)
    out = _SECRET_PATTERNS[3].sub(r"\1[REDACTED]", out)
    return out


def set_request_id(value: str | None = None) -> str:
    rid = (value or "").strip()[:64] or uuid.uuid4().hex[:16]
    _request_id_var.set(rid)
    return rid


def get_request_id() -> str:
    return _request_id_var.get() or ""


def set_job_id(value: str | int | None) -> None:
    _job_id_var.set("" if value is None else str(value)[:64])


def get_job_id() -> str:
    return _job_id_var.get() or ""


class AppError(Exception):
    """Structured error mapped to {code, message, hint, retryable, request_id}."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        hint: str = "",
        retryable: bool = False,
        extra: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = redact_secrets(message)
        self.hint = hint
        self.retryable = retryable
        self.extra = extra or {}

    def to_payload(self, request_id: str | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "code": self.code,
            "message": self.message,
            "hint": self.hint,
            "retryable": self.retryable,
            "request_id": request_id or get_request_id() or uuid.uuid4().hex[:16],
            # Kept for backwards compatibility with older callers/tests expecting `detail`.
            "detail": self.message,
        }
        if self.extra:
            payload.update(self.extra)
        return payload

    def to_response(self, request_id: str | None = None) -> JSONResponse:
        return JSONResponse(status_code=self.status_code, content=self.to_payload(request_id))


def error_envelope(
    status_code: int,
    code: str,
    message: str,
    *,
    hint: str = "",
    retryable: bool = False,
    request_id: str | None = None,
    extra: dict[str, Any] | None = None,
) -> JSONResponse:
    return AppError(status_code, code, message, hint=hint, retryable=retryable, extra=extra).to_response(request_id)


def code_for_status(status_code: int) -> tuple[str, str, bool]:
    if status_code == 400:
        return "BAD_REQUEST", "Check the request input and try again.", False
    if status_code == 401:
        return "UNAUTHORIZED", "Sign in to continue.", False
    if status_code == 403:
        return "FORBIDDEN", "Check privacy or cloud settings before retrying.", False
    if status_code == 404:
        return "NOT_FOUND", "Refresh the list or verify the item still exists.", False
    if status_code == 409:
        return "CONFLICT", "Reload the latest state and try again.", False
    if status_code == 422:
        return "VALIDATION_ERROR", "Review the highlighted fields and try again.", False
    if status_code == 429:
        return "RATE_LIMITED", "Wait briefly and try again.", True
    if status_code >= 500:
        return "INTERNAL_ERROR", "Retry the action or inspect Diagnostics for details.", True
    return f"HTTP_{status_code}", "", False
