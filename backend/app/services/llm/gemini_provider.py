"""Gemini LLM provider using the official google-genai SDK (optional dependency)."""
from __future__ import annotations

import time
from collections.abc import Iterator
from typing import Any

import httpx

from ...services.errors import redact_secrets
from .base import LLMRequest, LLMResponse, LLMStreamChunk, ProviderHealth
from .errors import (
    AuthError,
    InvalidResponse,
    OptionalDependencyMissing,
    ProviderUnavailable,
    RateLimited,
    SafetyBlocked,
    Timeout,
)


def _import_genai():
    try:
        from google import genai  # type: ignore[import-not-found]
        from google.genai import errors, types  # type: ignore[import-not-found]

        return genai, types, errors
    except ImportError as e:
        raise OptionalDependencyMissing(
            "Gemini support requires the optional 'google-genai' package.",
            provider="gemini",
            status_code=503,
        ) from e


def _parse_retry_after(resp: Any) -> float | None:
    if resp is None:
        return None
    headers = getattr(resp, "headers", None) or {}
    val = headers.get("retry-after") or headers.get("Retry-After")
    if not val:
        return None
    try:
        return max(0.0, float(val))
    except (ValueError, TypeError):
        return None


def _is_safety_blocked(resp: Any) -> bool:
    pf = getattr(resp, "prompt_feedback", None)
    if pf is not None and getattr(pf, "block_reason", None):
        return True
    cands = getattr(resp, "candidates", None) or []
    if cands:
        reason = str(getattr(cands[0], "finish_reason", "") or "").upper()
        if any(k in reason for k in ("SAFETY", "PROHIBITED", "BLOCKLIST", "RECITATION")):
            return True
    return False


def _extract_usage(resp: Any) -> tuple[int | None, int | None]:
    meta = getattr(resp, "usage_metadata", None)
    if meta is None:
        return None, None
    return getattr(meta, "prompt_token_count", None), getattr(meta, "candidates_token_count", None)


class GeminiProvider:
    name = "gemini"

    def __init__(
        self,
        api_key: str,
        answer_model: str = "",
        embed_model: str = "",
        timeout: float = 120.0,
        base_url: str | None = None,
        client: Any = None,
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.answer_model = (answer_model or "").strip()
        self.embed_model = (embed_model or "").strip()
        self.timeout = timeout
        self.base_url = base_url
        self._injected_client = client

    def _client(self, timeout: float | None = None):
        if self._injected_client is not None:
            return self._injected_client
        genai, _, _ = _import_genai()
        if not self.api_key:
            raise AuthError("No Gemini API key configured. Add one in Settings.", provider=self.name, status_code=401)
        http_opts: dict[str, Any] = {"timeout": int((timeout or self.timeout) * 1000)}
        if self.base_url:
            http_opts["base_url"] = self.base_url
        return genai.Client(api_key=self.api_key, http_options=http_opts)

    def _map_exc(self, exc: Exception, errors_mod: Any) -> Exception:
        msg = redact_secrets(str(exc))
        if isinstance(exc, (httpx.TimeoutException, TimeoutError)):
            return Timeout(f"Gemini request timed out: {msg}", provider=self.name, status_code=504)
        api_err_cls = getattr(errors_mod, "APIError", None)
        if api_err_cls and isinstance(exc, api_err_cls):
            code = int(getattr(exc, "code", 0) or 0)
            resp = getattr(exc, "response", None)
            if code in (401, 403):
                return AuthError(f"Gemini authentication failed (HTTP {code}). Check your API key.", provider=self.name, status_code=code)
            if code == 429:
                return RateLimited(
                    "Gemini rate limit reached (HTTP 429).",
                    provider=self.name, status_code=429, retry_after=_parse_retry_after(resp),
                )
            if code == 408 or code == 504:
                return Timeout(f"Gemini timed out (HTTP {code}).", provider=self.name, status_code=code)
            if 500 <= code < 600:
                return ProviderUnavailable(f"Gemini service error (HTTP {code}).", provider=self.name, status_code=code)
            return InvalidResponse(f"Gemini rejected request (HTTP {code}): {msg}", provider=self.name, status_code=code or 400)
        if isinstance(exc, httpx.ConnectError):
            return ProviderUnavailable(f"Cannot reach Gemini API: {msg}", provider=self.name, status_code=503)
        return ProviderUnavailable(f"Gemini error: {msg}", provider=self.name, status_code=503)

    def _build_config(self, req: LLMRequest, types: Any) -> dict[str, Any]:
        cfg: dict[str, Any] = {"temperature": req.temperature}
        if req.system:
            cfg["system_instruction"] = req.system
        if req.max_output_tokens:
            cfg["max_output_tokens"] = req.max_output_tokens
        if req.json_schema is not None:
            cfg["response_mime_type"] = "application/json"
            cfg["response_json_schema"] = req.json_schema
        return cfg

    def generate(self, req: LLMRequest) -> LLMResponse:
        _, types, errors_mod = _import_genai()
        model = (req.model or self.answer_model).strip()
        if not model:
            raise InvalidResponse(
                "No Gemini answer model configured. Set RM_GEMINI_MODEL or pick a model in Settings.",
                provider=self.name, status_code=400,
            )
        client = self._client(req.timeout)
        cfg = self._build_config(req, types)
        t0 = time.perf_counter()
        try:
            resp = client.models.generate_content(model=model, contents=req.user, config=cfg)
        except Exception as e:  # noqa: BLE001
            raise self._map_exc(e, errors_mod) from e
        if _is_safety_blocked(resp):
            raise SafetyBlocked("Gemini blocked the response due to safety filters.", provider=self.name, status_code=422)
        text = getattr(resp, "text", None)
        if text is None or not str(text).strip():
            raise InvalidResponse("Gemini returned an empty response.", provider=self.name, status_code=502)
        pt, ot = _extract_usage(resp)
        return LLMResponse(
            text=str(text),
            provider=self.name,
            model=model,
            prompt_tokens=pt,
            output_tokens=ot,
            latency_ms=int((time.perf_counter() - t0) * 1000),
            raw=resp,
        )

    def stream(self, req: LLMRequest) -> Iterator[LLMStreamChunk]:
        _, types, errors_mod = _import_genai()
        model = (req.model or self.answer_model).strip()
        if not model:
            raise InvalidResponse("No Gemini answer model configured.", provider=self.name, status_code=400)
        client = self._client(req.timeout)
        cfg = self._build_config(req, types)
        try:
            for chunk in client.models.generate_content_stream(model=model, contents=req.user, config=cfg):
                if _is_safety_blocked(chunk):
                    raise SafetyBlocked("Gemini stream blocked by safety filters.", provider=self.name, status_code=422)
                t = getattr(chunk, "text", None) or ""
                if t:
                    yield LLMStreamChunk(text=t, done=False, provider=self.name, model=model)
            yield LLMStreamChunk(text="", done=True, provider=self.name, model=model)
        except SafetyBlocked:
            raise
        except Exception as e:  # noqa: BLE001
            raise self._map_exc(e, errors_mod) from e

    def embed(self, texts: list[str], model: str | None = None, timeout: float = 120.0) -> list[list[float]]:
        _, _, errors_mod = _import_genai()
        mod = (model or self.embed_model).strip()
        if not mod:
            raise InvalidResponse(
                "No Gemini embedding model configured. Set RM_GEMINI_EMBED_MODEL or pick one in Settings.",
                provider=self.name, status_code=400,
            )
        client = self._client(timeout)
        try:
            resp = client.models.embed_content(model=mod, contents=texts)
        except Exception as e:  # noqa: BLE001
            raise self._map_exc(e, errors_mod) from e
        embeddings = getattr(resp, "embeddings", None) or []
        out = [list(e.values) for e in embeddings if getattr(e, "values", None) is not None]
        if len(out) != len(texts):
            raise InvalidResponse("Gemini returned an unexpected number of embeddings.", provider=self.name, status_code=502)
        return out

    def health(self) -> ProviderHealth:
        if not self.api_key:
            return ProviderHealth(
                provider=self.name, reachable=False, configured=False,
                answer_model=self.answer_model, embed_model=self.embed_model,
                error="No Gemini API key configured.",
            )
        try:
            _, _, errors_mod = _import_genai()
        except OptionalDependencyMissing as e:
            return ProviderHealth(
                provider=self.name, reachable=False, configured=True,
                answer_model=self.answer_model, embed_model=self.embed_model,
                error=e.message,
            )
        try:
            client = self._client(timeout=10.0)
            models = sorted(
                (getattr(m, "name", "") or "").replace("models/", "")
                for m in client.models.list()
                if getattr(m, "name", "")
            )
            return ProviderHealth(
                provider=self.name, reachable=True, configured=True,
                models=models[:100], answer_model=self.answer_model, embed_model=self.embed_model,
            )
        except Exception as e:  # noqa: BLE001
            mapped = self._map_exc(e, errors_mod)
            return ProviderHealth(
                provider=self.name, reachable=False, configured=True,
                answer_model=self.answer_model, embed_model=self.embed_model,
                error=redact_secrets(str(mapped)),
            )
