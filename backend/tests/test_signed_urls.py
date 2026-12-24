"""Tests for short-lived, path-bound signed PDF URLs and removal of ?token= query auth."""
from __future__ import annotations

from app.db import SessionLocal
from app.main import create_app
from app.models import User
from app.security import create_signed_file_token
from fastapi.testclient import TestClient


def test_query_token_rejected_and_signed_url_enforced(auth, uploaded):
    paper_id = next(iter(uploaded.values()))["id"]
    bearer = auth.headers["Authorization"].split(" ", 1)[1]
    anon = TestClient(create_app())

    # ?token= query auth must be rejected on regular API routes and PDF route
    assert anon.get(f"/api/papers?token={bearer}").status_code == 401
    assert anon.get(f"/api/papers/{paper_id}/file?token={bearer}").status_code == 401

    # Bearer header still works directly on /file
    ok_bearer = auth.get(f"/api/papers/{paper_id}/file")
    assert ok_bearer.status_code == 200
    assert ok_bearer.headers["content-type"] == "application/pdf"

    # Mint 60s path-bound signed URL
    signed = auth.post(f"/api/papers/{paper_id}/signed-url")
    assert signed.status_code == 200
    body = signed.json()
    assert body["expires_in"] == 60
    assert "?sig=" in body["url"]
    sig = body["url"].split("?sig=", 1)[1]

    # Valid signed URL serves PDF without Authorization header
    ok_sig = anon.get(body["url"])
    assert ok_sig.status_code == 200
    assert ok_sig.headers["content-type"] == "application/pdf"

    # Wrong paper path is rejected
    assert anon.get(f"/api/papers/{paper_id + 999}/file?sig={sig}").status_code == 401

    # Signed file token cannot be used as Bearer token on regular API endpoints
    assert anon.get("/api/projects", headers={"Authorization": f"Bearer {sig}"}).status_code == 401

    # Expired signed token is rejected
    with SessionLocal() as db:
        user = db.query(User).first()
        expired = create_signed_file_token(user.id, f"/api/papers/{paper_id}/file", ttl_seconds=-10)
    assert anon.get(f"/api/papers/{paper_id}/file?sig={expired}").status_code == 401
    assert anon.get(f"/api/papers/{paper_id}/file?sig=not-a-valid-token").status_code == 401
