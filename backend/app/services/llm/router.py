"""Task-aware LLM router, privacy gate, retry/backoff, structured-output repair, and llm_calls ledger."""
from __future__ import annotations

import logging
import random
import time
from collections.abc import Callable, Iterator
from typing import Any

from sqlalchemy.orm import Session

from ...config import get_settings
from ...db import db_write_guard
from ...models import LLMCall, Project, utcnow
from .base import (
    LLMProvider,
    LLMRequest,
    LLMResponse,
    LLMStreamChunk,
    hash_text,
    parse_json_object,
)
from .errors import (
    AuthError,
    InvalidResponse,
    LLMError,
    OptionalDependencyMissing,
    PrivacyBlocked,
    ProviderUnavailable,
    RateLimited,
    SafetyBlocked,
    Timeout,
)
from .ollama_provider import OllamaProvider

log = logging.getLogger("researchmind.llm.router")


def _retry_call(fn: Callable[[], Any], max_attempts: int = 3, base_delay: float = 0.25) -> Any:
    """Retry transient errors with exponential backoff + jitter, respecting Retry-After."""
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except (RateLimited, Timeout, ProviderUnavailable) as e:
            last_exc = e
            if attempt >= max_attempts:
                raise
            delay = e.retry_after if (isinstance(e, RateLimited) and e.retry_after is not None) else base_delay * (2 ** (attempt - 1))
            delay = min(max(delay, 0.01), 10.0) + random.uniform(0, 0.05)
            time.sleep(delay)
    assert last_exc is not None
    raise last_exc


def assert_cloud_allowed(db: Session, project_id: int | None, *, task: str = "general", provider: str = "gemini", model: str = "") -> None:
    """Hard privacy gate checked BEFORE any cloud LLM network call."""
    from ... import models as _models  # noqa: F401
    from ...services import settings_store

    cfg = settings_store.get_all(db)
    if not cfg.get("cloud_enabled", False):
        _record_ledger(
            db, project_id=project_id, provider=provider, model=model, task=task,
            status="blocked", error_code="CLOUD_DISABLED", latency_ms=0,
        )
        raise PrivacyBlocked(
            "Cloud LLM is disabled in Settings. No data was sent.",
            provider=provider,
            status_code=403,
        )
    if project_id is not None:
        proj = db.get(Project, project_id)
        if proj is not None and proj.local_only:
            _record_ledger(
                db, project_id=project_id, provider=provider, model=model, task=task,
                status="blocked", error_code="PROJECT_LOCAL_ONLY", latency_ms=0,
            )
            raise PrivacyBlocked(
                f"Project '{proj.name}' is marked local-only. Cloud LLM calls are blocked.",
                provider=provider,
                status_code=403,
            )


def _record_ledger(
    db: Session,
    *,
    project_id: int | None,
    provider: str,
    model: str,
    task: str,
    chunk_ids: list[int] | None = None,
    input_hashes: list[str] | None = None,
    prompt_tokens: int | None = None,
    output_tokens: int | None = None,
    latency_ms: int = 0,
    status: str = "ok",
    error_code: str = "",
    prompt_debug: str | None = None,
) -> None:
    cfg = get_settings()
    try:
        from ...services import settings_store

        store_prompts = bool(cfg.debug_log_prompts or settings_store.get_all(db).get("debug_log_prompts", False))
    except Exception:  # noqa: BLE001
        store_prompts = bool(cfg.debug_log_prompts)
    try:
        with db_write_guard():
            db.add(LLMCall(
                project_id=project_id,
                provider=provider or "unknown",
                model=model or "",
                task=task or "general",
                chunk_ids=chunk_ids or [],
                input_hashes=input_hashes or [],
                prompt_tokens=prompt_tokens,
                output_tokens=output_tokens,
                latency_ms=int(latency_ms),
                status=status,
                error_code=error_code,
                prompt_debug=(prompt_debug[:8000] if (store_prompts and prompt_debug) else None),
                created_at=utcnow(),
            ))
            db.commit()
    except Exception:  # noqa: BLE001 - ledger failure must not break tests with torn-down sessions
        db.rollback()
        log.debug("failed to record llm_calls row", exc_info=True)


class LLMRouter:
    """Routes tasks to configured provider (Ollama default, optional Gemini) with strict fallback & privacy rules."""

    def __init__(self, db: Session, providers: dict[str, LLMProvider] | None = None) -> None:
        self.db = db
        self._custom_providers = providers
        self.last_provider = "ollama"
        self.last_model = ""
        self.last_embed_provider = "ollama"
        self.last_embed_model = ""

    def _cfg(self) -> dict[str, Any]:
        from ...services import settings_store

        return settings_store.get_all(self.db)

    def _build_provider(self, name: str) -> LLMProvider:
        if self._custom_providers and name in self._custom_providers:
            return self._custom_providers[name]
        cfg = self._cfg()
        if name == "gemini":
            from ...services.keys import get_gemini_key
            from .gemini_provider import GeminiProvider

            key, _ = get_gemini_key()
            return GeminiProvider(
                api_key=key or "",
                answer_model=cfg.get("gemini_model") or "",
                embed_model=cfg.get("gemini_embed_model") or "",
            )
        return OllamaProvider(
            base_url=cfg["ollama_url"],
            answer_model=cfg["answer_model"],
            embed_model=cfg["embed_model"],
        )

    def resolve_provider_name(self, task: str) -> str:
        cfg = self._cfg()
        overrides = cfg.get("task_providers") or {}
        chosen = (overrides.get(task) or cfg.get("llm_provider") or "ollama").strip().lower()
        return chosen if chosen in ("ollama", "gemini") else "ollama"

    @property
    def answer_model(self) -> str:
        name = self.resolve_provider_name("answer")
        cfg = self._cfg()
        return (cfg.get("gemini_model") or "") if name == "gemini" else cfg["answer_model"]

    @property
    def embed_model(self) -> str:
        name = self.resolve_provider_name("embed")
        cfg = self._cfg()
        return (cfg.get("gemini_embed_model") or "") if name == "gemini" else cfg["embed_model"]

    def _can_fallback_to_local(self, primary_name: str, exc: LLMError) -> bool:
        # Rule: fallback ONLY cloud -> local on network/429/5xx/timeout; NEVER auth/validation/safety; NEVER local -> cloud.
        if primary_name != "gemini":
            return False
        if not self._cfg().get("allow_fallback_to_local", True):
            return False
        return isinstance(exc, (RateLimited, Timeout, ProviderUnavailable)) and exc.fallback_allowed

    def generate(self, req: LLMRequest, *, project_id: int | None = None, retry_attempts: int = 3) -> LLMResponse:
        primary_name = self.resolve_provider_name(req.task)
        primary = self._build_provider(primary_name)
        model_hint = req.model or primary.answer_model
        hashes = [hash_text(req.user)]
        prompt_dbg = f"[SYSTEM]\n{req.system}\n\n[USER]\n{req.user}"

        if primary_name == "gemini":
            assert_cloud_allowed(self.db, project_id, task=req.task, provider=primary_name, model=model_hint)

        t0 = time.perf_counter()
        try:
            resp = _retry_call(lambda: primary.generate(req), max_attempts=retry_attempts)
            self.last_provider = resp.provider
            self.last_model = resp.model
            _record_ledger(
                self.db, project_id=project_id, provider=resp.provider, model=resp.model, task=req.task,
                chunk_ids=req.chunk_ids, input_hashes=hashes,
                prompt_tokens=resp.prompt_tokens, output_tokens=resp.output_tokens,
                latency_ms=resp.latency_ms or int((time.perf_counter() - t0) * 1000),
                status="ok", prompt_debug=prompt_dbg,
            )
            return resp
        except LLMError as e:
            _record_ledger(
                self.db, project_id=project_id, provider=primary_name, model=model_hint, task=req.task,
                chunk_ids=req.chunk_ids, input_hashes=hashes,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                status="error", error_code=e.code, prompt_debug=prompt_dbg,
            )
            if self._can_fallback_to_local(primary_name, e):
                log.warning("falling back from %s to local ollama after %s", primary_name, e.code)
                local = self._build_provider("ollama")
                t1 = time.perf_counter()
                fb_resp = local.generate(LLMRequest(**{**req.__dict__, "model": None}))
                self.last_provider = fb_resp.provider
                self.last_model = fb_resp.model
                _record_ledger(
                    self.db, project_id=project_id, provider=fb_resp.provider, model=fb_resp.model,
                    task=req.task, chunk_ids=req.chunk_ids, input_hashes=hashes,
                    prompt_tokens=fb_resp.prompt_tokens, output_tokens=fb_resp.output_tokens,
                    latency_ms=fb_resp.latency_ms or int((time.perf_counter() - t1) * 1000),
                    status="fallback_ok", error_code=e.code, prompt_debug=prompt_dbg,
                )
                return fb_resp
            raise

    def generate_json(
        self, req: LLMRequest, *, project_id: int | None = None, retry_attempts: int = 3
    ) -> tuple[dict[str, Any], LLMResponse]:
        """Structured output call with parse + repair-once, then InvalidResponse."""
        resp = self.generate(req, project_id=project_id, retry_attempts=retry_attempts)
        parsed = parse_json_object(resp.text)
        if parsed is not None:
            return parsed, resp
        # Repair once with explicit instruction.
        repair_req = LLMRequest(
            system=req.system,
            user=(
                f"{req.user}\n\n"
                "Your previous response was not valid JSON matching the required schema. "
                "Return ONLY a single valid JSON object with no markdown fences or extra commentary."
            ),
            model=req.model,
            json_schema=req.json_schema,
            temperature=0.0,
            timeout=req.timeout,
            task=req.task,
            chunk_ids=req.chunk_ids,
        )
        resp2 = self.generate(repair_req, project_id=project_id, retry_attempts=1)
        parsed2 = parse_json_object(resp2.text)
        if parsed2 is not None:
            return parsed2, resp2
        raise InvalidResponse("Model did not return valid JSON after repair attempt.", provider=resp2.provider)

    def stream(self, req: LLMRequest, *, project_id: int | None = None) -> Iterator[LLMStreamChunk]:
        primary_name = self.resolve_provider_name(req.task)
        primary = self._build_provider(primary_name)
        model_hint = req.model or primary.answer_model
        if primary_name == "gemini":
            assert_cloud_allowed(self.db, project_id, task=req.task, provider=primary_name, model=model_hint)
        t0 = time.perf_counter()
        self.last_provider = primary_name
        self.last_model = model_hint
        try:
            for chunk in primary.stream(req):
                yield chunk
            _record_ledger(
                self.db, project_id=project_id, provider=primary_name, model=model_hint, task=req.task,
                chunk_ids=req.chunk_ids, input_hashes=[hash_text(req.user)],
                latency_ms=int((time.perf_counter() - t0) * 1000), status="ok",
            )
        except LLMError as e:
            _record_ledger(
                self.db, project_id=project_id, provider=primary_name, model=model_hint, task=req.task,
                chunk_ids=req.chunk_ids, input_hashes=[hash_text(req.user)],
                latency_ms=int((time.perf_counter() - t0) * 1000), status="error", error_code=e.code,
            )
            raise

    def embed(self, texts: list[str], *, project_id: int | None = None, task: str = "embed", retry_attempts: int = 3) -> list[list[float]]:
        primary_name = self.resolve_provider_name(task)
        primary = self._build_provider(primary_name)
        model_hint = primary.embed_model
        hashes = [hash_text(t) for t in texts[:20]]
        if primary_name == "gemini":
            assert_cloud_allowed(self.db, project_id, task=task, provider=primary_name, model=model_hint)
        t0 = time.perf_counter()
        try:
            vecs = _retry_call(lambda: primary.embed(texts), max_attempts=retry_attempts)
            self.last_embed_provider = primary_name
            self.last_embed_model = model_hint
            _record_ledger(
                self.db, project_id=project_id, provider=primary_name, model=model_hint, task=task,
                input_hashes=hashes, latency_ms=int((time.perf_counter() - t0) * 1000), status="ok",
            )
            return vecs
        except LLMError as e:
            _record_ledger(
                self.db, project_id=project_id, provider=primary_name, model=model_hint, task=task,
                input_hashes=hashes, latency_ms=int((time.perf_counter() - t0) * 1000),
                status="error", error_code=e.code,
            )
            # Never silently fall back embeddings across providers (vectors live in different spaces).
            raise

    # -- Compatibility shim so existing LLMClient callers keep working transparently --
    def version(self) -> str:
        return self._build_provider(self.resolve_provider_name("answer")).health().version or "unknown"

    def list_models(self) -> list[str]:
        return self._build_provider(self.resolve_provider_name("answer")).health().models

    def chat_json(self, system: str, user: str, schema: dict[str, Any]) -> str:
        resp = self.generate(LLMRequest(system=system, user=user, json_schema=schema, task="answer"))
        return resp.text


# -- Global factory hook (used by tests to inject FakeLLM) --
LLMFactory = Callable[[Session], Any]
_factory: LLMFactory | None = None
_router_factory: Callable[[Session], LLMRouter] | None = None


def set_llm_factory(factory: LLMFactory | None) -> None:
    global _factory
    _factory = factory


def set_router_factory(factory: Callable[[Session], LLMRouter] | None) -> None:
    global _router_factory
    _router_factory = factory


def get_llm(db: Session):
    if _factory is not None:
        return _factory(db)
    from ..ollama import OllamaClient
    from ...services import settings_store

    cfg = settings_store.get_all(db)
    if cfg.get("llm_provider") == "gemini" or (cfg.get("task_providers") or {}).get("answer") == "gemini":
        return get_router(db)
    return OllamaClient(cfg["ollama_url"], cfg["answer_model"], cfg["embed_model"])


def get_router(db: Session) -> LLMRouter:
    if _router_factory is not None:
        return _router_factory(db)
    if _factory is not None:
        client = _factory(db)
        adapter = _LegacyClientAdapter(client)
        return LLMRouter(db, providers={"ollama": adapter})
    return LLMRouter(db)


class _LegacyClientAdapter:
    """Adapts FakeLLM / legacy OllamaClient to LLMProvider for tests."""

    name = "ollama"

    def __init__(self, client: Any) -> None:
        self._client = client
        self.answer_model = getattr(client, "answer_model", "fake")
        self.embed_model = getattr(client, "embed_model", "fake-embed")

    def generate(self, req: LLMRequest) -> LLMResponse:
        from ..ollama import OllamaError, OllamaUnavailable

        try:
            text = self._client.chat_json(req.system, req.user, req.json_schema or {})
            return LLMResponse(text=text, provider=self.name, model=self.answer_model, latency_ms=1)
        except OllamaUnavailable as e:
            raise ProviderUnavailable(str(e), provider=self.name) from e
        except OllamaError as e:
            raise ProviderUnavailable(str(e), provider=self.name) from e

    def stream(self, req: LLMRequest) -> Iterator[LLMStreamChunk]:
        r = self.generate(req)
        yield LLMStreamChunk(text=r.text, done=True, provider=self.name, model=self.answer_model)

    def embed(self, texts: list[str], model: str | None = None, timeout: float = 120.0) -> list[list[float]]:
        from ..ollama import OllamaError, OllamaUnavailable

        try:
            return self._client.embed(texts)
        except OllamaUnavailable as e:
            raise ProviderUnavailable(str(e), provider=self.name) from e
        except OllamaError as e:
            raise ProviderUnavailable(str(e), provider=self.name) from e

    def health(self):
        from .base import ProviderHealth
        from ..ollama import OllamaError, OllamaUnavailable

        try:
            return ProviderHealth(
                provider=self.name, reachable=True, version=self._client.version(),
                models=self._client.list_models(), answer_model=self.answer_model, embed_model=self.embed_model,
            )
        except (OllamaUnavailable, OllamaError) as e:
            return ProviderHealth(
                provider=self.name, reachable=False, answer_model=self.answer_model,
                embed_model=self.embed_model, error=str(e),
            )
