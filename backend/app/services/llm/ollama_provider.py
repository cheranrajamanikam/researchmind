"""Ollama LLM provider implementation using httpx with retries and structured output support."""
from __future__ import annotations

import json
import time
from collections.abc import Iterator
from typing import Any

import httpx

from ..ollama import OllamaClient, OllamaError, OllamaUnavailable
from .base import LLMProvider, LLMRequest, LLMResponse, LLMStreamChunk, ProviderHealth
from .errors import InvalidResponse, ProviderUnavailable, Timeout


class OllamaProvider:
    name = "ollama"

    def __init__(self, base_url: str, answer_model: str, embed_model: str, timeout: float = 120.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.answer_model = answer_model
        self.embed_model = embed_model
        self.timeout = timeout
        self._client = OllamaClient(base_url, answer_model, embed_model, timeout=timeout)

    def _map_exc(self, exc: Exception) -> Exception:
        if isinstance(exc, httpx.TimeoutException):
            return Timeout(f"Ollama timed out at {self.base_url}", provider=self.name)
        if isinstance(exc, OllamaUnavailable):
            return ProviderUnavailable(str(exc), provider=self.name)
        if isinstance(exc, OllamaError):
            return ProviderUnavailable(str(exc), provider=self.name)
        return ProviderUnavailable(f"Ollama error: {exc}", provider=self.name)

    def generate(self, req: LLMRequest) -> LLMResponse:
        t0 = time.perf_counter()
        model = req.model or self.answer_model
        body: dict[str, Any] = {
            "model": model,
            "stream": False,
            "messages": [
                {"role": "system", "content": req.system},
                {"role": "user", "content": req.user},
            ],
            "options": {"temperature": req.temperature},
        }
        if req.json_schema is not None:
            body["format"] = req.json_schema
        try:
            resp = self._client._request("POST", "/api/chat", json=body, timeout=req.timeout or self.timeout)
            if resp.status_code == 400 and req.json_schema is not None:
                body["format"] = "json"
                resp = self._client._request("POST", "/api/chat", json=body, timeout=req.timeout or self.timeout)
            if resp.status_code != 200:
                raise self._client._err(resp)
            data = resp.json()
        except (OllamaUnavailable, OllamaError, httpx.HTTPError) as e:
            raise self._map_exc(e) from e
        except ValueError as e:
            raise InvalidResponse("Ollama returned non-JSON payload.", provider=self.name) from e
        msg = (data.get("message") or {}).get("content", "")
        if not isinstance(msg, str):
            raise InvalidResponse("Ollama response missing message content.", provider=self.name)
        return LLMResponse(
            text=msg,
            provider=self.name,
            model=model,
            prompt_tokens=data.get("prompt_eval_count"),
            output_tokens=data.get("eval_count"),
            latency_ms=int((time.perf_counter() - t0) * 1000),
            raw=data,
        )

    def stream(self, req: LLMRequest) -> Iterator[LLMStreamChunk]:
        model = req.model or self.answer_model
        body: dict[str, Any] = {
            "model": model,
            "stream": True,
            "messages": [
                {"role": "system", "content": req.system},
                {"role": "user", "content": req.user},
            ],
            "options": {"temperature": req.temperature},
        }
        try:
            with httpx.Client(timeout=req.timeout or self.timeout) as client:
                with client.stream("POST", f"{self.base_url}/api/chat", json=body) as resp:
                    if resp.status_code != 200:
                        raise self._client._err(resp)
                    for line in resp.iter_lines():
                        if not line:
                            continue
                        try:
                            obj = json.loads(line)
                        except ValueError:
                            continue
                        chunk = (obj.get("message") or {}).get("content", "")
                        done = bool(obj.get("done", False))
                        if chunk or done:
                            yield LLMStreamChunk(text=chunk, done=done, provider=self.name, model=model)
        except (httpx.TimeoutException,) as e:
            raise Timeout(f"Ollama stream timed out at {self.base_url}", provider=self.name) from e
        except (OllamaUnavailable, OllamaError, httpx.HTTPError) as e:
            raise self._map_exc(e) from e

    def embed(self, texts: list[str], model: str | None = None, timeout: float = 120.0) -> list[list[float]]:
        prev_model, prev_timeout = self._client.embed_model, self._client.timeout
        try:
            if model:
                self._client.embed_model = model
            self._client.timeout = timeout
            return self._client.embed(texts)
        except (OllamaUnavailable, OllamaError, httpx.HTTPError) as e:
            raise self._map_exc(e) from e
        finally:
            self._client.embed_model = prev_model
            self._client.timeout = prev_timeout

    def health(self) -> ProviderHealth:
        try:
            ver = self._client.version()
            models = self._client.list_models()
            return ProviderHealth(
                provider=self.name,
                reachable=True,
                version=ver,
                models=models,
                answer_model=self.answer_model,
                embed_model=self.embed_model,
            )
        except (OllamaUnavailable, OllamaError) as e:
            return ProviderHealth(
                provider=self.name,
                reachable=False,
                answer_model=self.answer_model,
                embed_model=self.embed_model,
                error=str(e),
            )
