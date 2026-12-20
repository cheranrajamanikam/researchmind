"""Normalized LLM provider error hierarchy."""
from __future__ import annotations


class LLMError(Exception):
    code: str = "LLM_ERROR"
    retryable: bool = False
    fallback_allowed: bool = False

    def __init__(self, message: str, *, provider: str = "", status_code: int | None = None, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.provider = provider
        self.status_code = status_code
        self.retry_after = retry_after


class AuthError(LLMError):
    code = "LLM_AUTH_ERROR"
    retryable = False
    fallback_allowed = False


class RateLimited(LLMError):
    code = "LLM_RATE_LIMITED"
    retryable = True
    fallback_allowed = True


class Timeout(LLMError):
    code = "LLM_TIMEOUT"
    retryable = True
    fallback_allowed = True


class ProviderUnavailable(LLMError):
    code = "LLM_UNAVAILABLE"
    retryable = True
    fallback_allowed = True


class InvalidResponse(LLMError):
    code = "LLM_INVALID_RESPONSE"
    retryable = False
    fallback_allowed = False


class SafetyBlocked(LLMError):
    code = "LLM_SAFETY_BLOCKED"
    retryable = False
    fallback_allowed = False


class PrivacyBlocked(LLMError):
    code = "PRIVACY_BLOCKED"
    retryable = False
    fallback_allowed = False


class OptionalDependencyMissing(LLMError):
    code = "EXTRA_MISSING"
    retryable = False
    fallback_allowed = False
