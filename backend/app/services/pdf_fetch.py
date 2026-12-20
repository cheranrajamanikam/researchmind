"""SSRF-safe open-access PDF fetcher (separate opt-in, off by default)."""
from __future__ import annotations

import ipaddress
import socket
import uuid
from pathlib import Path
from typing import Callable
from urllib.parse import urljoin, urlparse

import httpx

from ..config import get_settings

DEFAULT_ALLOWED_HOSTS = frozenset({
    "arxiv.org",
    "export.arxiv.org",
    "europepmc.org",
    "pmc.ncbi.nlm.nih.gov",
    "www.ncbi.nlm.nih.gov",
    "aclanthology.org",
    "proceedings.mlr.press",
    "openreview.net",
    "papers.nips.cc",
    "zenodo.org",
})


class FetchBlocked(Exception):
    """Raised when a URL fails SSRF, protocol, allowlist, size, or PDF-magic checks."""

    def __init__(self, reason: str, code: str = "blocked_ssrf") -> None:
        super().__init__(reason)
        self.reason = reason
        self.code = code


def _default_resolve(host: str) -> list[str]:
    infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    return list({str(info[4][0]) for info in infos})


def validate_url(
    url: str,
    *,
    allowed_hosts: set[str] | frozenset[str] = DEFAULT_ALLOWED_HOSTS,
    resolver: Callable[[str], list[str]] = _default_resolve,
) -> str:
    parsed = urlparse((url or "").strip())
    if parsed.scheme != "https":
        raise FetchBlocked("Only HTTPS URLs are permitted for PDF fetching.")
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        raise FetchBlocked("URL is missing a hostname.")
    if host not in allowed_hosts and not any(host.endswith(f".{h}") for h in allowed_hosts):
        raise FetchBlocked(f"Host '{host}' is not in the open-access allowlist.")
    try:
        ips = resolver(host)
    except socket.gaierror as e:
        raise FetchBlocked(f"Could not resolve host '{host}'.", code="failed") from e
    if not ips:
        raise FetchBlocked(f"Host '{host}' resolved to no IP addresses.")
    for ip_str in ips:
        ip = ipaddress.ip_address(ip_str)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
            raise FetchBlocked(f"Host '{host}' resolves to a disallowed IP address ({ip_str}).")
    return url.strip()


def fetch_oa_pdf(
    url: str,
    *,
    allowed_hosts: set[str] | frozenset[str] = DEFAULT_ALLOWED_HOSTS,
    max_bytes: int | None = None,
    timeout: float = 15.0,
    transport: httpx.BaseTransport | None = None,
    resolver: Callable[[str], list[str]] = _default_resolve,
    dest_dir: Path | None = None,
) -> Path:
    """Download a validated open-access PDF with strict redirect, size, MIME, and %PDF- checks."""
    cfg = get_settings()
    limit = max_bytes if max_bytes is not None else cfg.max_pdf_fetch_mb * 1024 * 1024
    current_url = validate_url(url, allowed_hosts=allowed_hosts, resolver=resolver)
    target_dir = dest_dir or cfg.papers_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = target_dir / f".fetch-{uuid.uuid4().hex}.pdf"

    try:
        with httpx.Client(timeout=timeout, follow_redirects=False, transport=transport) as client:
            for _ in range(4):
                resp = client.get(current_url)
                if resp.status_code in (301, 302, 303, 307, 308):
                    loc = resp.headers.get("location") or ""
                    if not loc:
                        raise FetchBlocked("Redirect missing Location header.", code="failed")
                    nxt = urljoin(current_url, loc)
                    current_url = validate_url(nxt, allowed_hosts=allowed_hosts, resolver=resolver)
                    continue
                if resp.status_code != 200:
                    raise FetchBlocked(f"Remote server returned HTTP {resp.status_code}.", code="failed")
                ctype = (resp.headers.get("content-type") or "").lower()
                if "pdf" not in ctype and "octet-stream" not in ctype:
                    raise FetchBlocked(f"Expected PDF content-type, got '{ctype or 'unknown'}'.", code="failed")
                cl = resp.headers.get("content-length")
                if cl and cl.isdigit() and int(cl) > limit:
                    raise FetchBlocked(f"File exceeds {limit // (1024 * 1024)} MB limit.", code="failed")
                data = resp.content
                if len(data) > limit:
                    raise FetchBlocked(f"Downloaded file exceeds {limit} byte limit.", code="failed")
                if not data.startswith(b"%PDF-"):
                    raise FetchBlocked("Downloaded content is not a valid PDF (missing %PDF- header).", code="failed")
                tmp_path.write_bytes(data)
                return tmp_path
            raise FetchBlocked("Too many redirects.", code="failed")
    except FetchBlocked:
        tmp_path.unlink(missing_ok=True)
        raise
    except httpx.HTTPError as e:
        tmp_path.unlink(missing_ok=True)
        raise FetchBlocked(f"Network error: {type(e).__name__}", code="failed") from e
