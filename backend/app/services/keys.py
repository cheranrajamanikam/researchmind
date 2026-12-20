"""Secure API key storage using OS keyring if available, else data/.gemini_key (0600)."""
from __future__ import annotations

import logging
import os
from pathlib import Path

from ..config import get_settings
from .errors import register_secret_for_redaction

log = logging.getLogger("researchmind.keys")

KEYRING_SERVICE = "researchmind"
KEYRING_ACCOUNT = "gemini_api_key"


def _keyring_mod():
    try:
        import keyring  # type: ignore[import-not-found]
        return keyring
    except Exception:  # noqa: BLE001
        return None


def _key_file() -> Path:
    return get_settings().data_dir / ".gemini_key"


def mask_key(key: str | None) -> str | None:
    if not key:
        return None
    k = key.strip()
    if not k:
        return None
    if len(k) <= 4:
        return "••••"
    return f"••••{k[-4:]}"


def get_gemini_key() -> tuple[str | None, str]:
    """Return (api_key, source) where source is 'env' | 'keyring' | 'file' | 'none'."""
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_key:
        register_secret_for_redaction(env_key)
        return env_key, "env"
    settings_key = (get_settings().gemini_api_key or "").strip()
    if settings_key:
        register_secret_for_redaction(settings_key)
        return settings_key, "env"
    kr = _keyring_mod()
    if kr is not None:
        try:
            val = kr.get_password(KEYRING_SERVICE, KEYRING_ACCOUNT)
            if val and val.strip():
                register_secret_for_redaction(val.strip())
                return val.strip(), "keyring"
        except Exception:  # noqa: BLE001 - fall back to local secret file
            log.debug("keyring lookup failed; falling back to key file")
    path = _key_file()
    if path.exists():
        try:
            val = path.read_text(encoding="utf-8").strip()
            if val:
                register_secret_for_redaction(val)
                return val, "file"
        except OSError:
            pass
    return None, "none"


def set_gemini_key(api_key: str) -> tuple[str, str]:
    """Store key in OS keyring when possible, else data/.gemini_key. Returns (masked, backend)."""
    cleaned = (api_key or "").strip()
    if len(cleaned) < 8:
        raise ValueError("API key appears too short.")
    register_secret_for_redaction(cleaned)
    kr = _keyring_mod()
    if kr is not None:
        try:
            kr.set_password(KEYRING_SERVICE, KEYRING_ACCOUNT, cleaned)
            _key_file().unlink(missing_ok=True)
            return mask_key(cleaned) or "••••", "keyring"
        except Exception:  # noqa: BLE001
            log.warning("OS keyring write failed; storing Gemini key in local data/.gemini_key")
    path = _key_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(cleaned, encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return mask_key(cleaned) or "••••", "file"


def delete_gemini_key() -> None:
    kr = _keyring_mod()
    if kr is not None:
        try:
            kr.delete_password(KEYRING_SERVICE, KEYRING_ACCOUNT)
        except Exception:  # noqa: BLE001
            pass
    try:
        _key_file().unlink(missing_ok=True)
    except OSError:
        pass


def key_status() -> dict[str, object]:
    key, source = get_gemini_key()
    return {
        "configured": bool(key),
        "masked": mask_key(key),
        "source": source,
        "keyring_available": _keyring_mod() is not None,
    }
