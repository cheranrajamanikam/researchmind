"""Start an isolated ResearchMind FastAPI server + loopback HTTP mock Ollama for Playwright E2E.

Mocks ONLY the external LLM HTTP boundary (Ollama) on localhost; real FastAPI, real SQLite, real migrations,
and real built frontend/dist run end to end against a temporary RM_DATA_DIR.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
PORT = int(os.environ.get("RM_E2E_PORT", "8011"))
HOST = "127.0.0.1"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((HOST, 0))
        return int(s.getsockname()[1])


def _vec(text: str, dim: int = 32) -> list[float]:
    v = [0.0] * dim
    for tok in (text or "").lower().split():
        h = int(hashlib.md5(tok.encode("utf-8", errors="ignore")).hexdigest(), 16)
        v[h % dim] += 1.0
    norm = sum(x * x for x in v) ** 0.5 or 1.0
    return [x / norm for x in v]


class _MockOllamaHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002, ANN001
        return

    def _send_json(self, obj: dict, code: int = 200) -> None:
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):  # noqa: N802
        if self.path.startswith("/api/version"):
            return self._send_json({"version": "0.9.0-e2e-mock"})
        if self.path.startswith("/api/tags"):
            return self._send_json({"models": [{"name": "qwen2.5:7b"}, {"name": "nomic-embed-text"}]})
        return self._send_json({"error": "not found"}, 404)

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length") or "0")
        body = json.loads(self.rfile.read(length).decode("utf-8") or "{}") if length else {}
        if self.path.startswith("/api/embed"):
            inputs = body.get("input") or []
            if isinstance(inputs, str):
                inputs = [inputs]
            return self._send_json({"embeddings": [_vec(t) for t in inputs]})
        if self.path.startswith("/api/embeddings"):
            return self._send_json({"embedding": _vec(str(body.get("prompt", "")))})
        if self.path.startswith("/api/chat"):
            sys_txt = " ".join(m.get("content", "") for m in body.get("messages", []) if m.get("role") == "system")
            if "options" in sys_txt.lower():
                content = json.dumps({"options": ["Retrieval evaluation", "Citation faithfulness"]})
            elif "search queries" in sys_txt.lower():
                content = json.dumps({"queries": ["adaptive retrieval depth", "citation faithfulness rag"]})
            elif "extract" in sys_txt.lower():
                content = json.dumps({
                    "Method": {"value": "Adaptive Retrieval", "quote": "Adaptive Retrieval chooses the number of passages for every question.", "page": 2},
                })
            else:
                content = json.dumps({
                    "sufficient": True,
                    "answer": "Adaptive Retrieval reports 44.5 exact match on Natural Questions [1].",
                    "used": [1],
                })
            return self._send_json({
                "model": body.get("model", "qwen2.5:7b"),
                "message": {"role": "assistant", "content": content},
                "done": True,
                "prompt_eval_count": 120,
                "eval_count": 32,
            })
        return self._send_json({"error": "not found"}, 404)


def main() -> int:
    mock_port = _free_port()
    mock_srv = ThreadingHTTPServer((HOST, mock_port), _MockOllamaHandler)
    threading.Thread(target=mock_srv.serve_forever, daemon=True).start()

    tmp = Path(tempfile.mkdtemp(prefix="rm-e2e-"))
    os.environ["RM_DATA_DIR"] = str(tmp)
    os.environ["RM_PROCESS_INLINE"] = "true"
    os.environ["RM_SECRET_KEY"] = "e2e-test-secret-key-0123456789-abcdef"
    os.environ["RM_HOST"] = HOST
    os.environ["RM_PORT"] = str(PORT)
    os.environ["RM_CLOUD_ENABLED"] = "false"
    os.environ["RM_ONLINE_DISCOVERY"] = "false"
    os.environ["RM_PDF_FETCH"] = "false"
    os.environ["RM_OLLAMA_URL"] = f"http://{HOST}:{mock_port}"

    sys.path.insert(0, str(BACKEND))
    import uvicorn

    try:
        uvicorn.run("app.main:app", host=HOST, port=PORT, log_level="warning")
        return 0
    finally:
        mock_srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
