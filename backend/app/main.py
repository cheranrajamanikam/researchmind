"""FastAPI application: API under /api, built frontend served from /."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from . import __version__
from .config import get_settings
from .db import get_engine, init_engine
from .logging_setup import setup_logging
from .migrate import upgrade_to_head
from .services import extraction, jobs, pipeline, think
from .services.errors import AppError, code_for_status, error_envelope, set_request_id
from .services.llm.errors import LLMError

log = logging.getLogger("researchmind")


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ANN201
    setup_logging()
    cfg = get_settings()
    init_engine()
    upgrade_to_head(cfg.db_url)
    get_engine()
    resumed = pipeline.resume_pending()
    resumed_jobs = jobs.resume_unfinished()
    log.info("ResearchMind %s started; resumed %s paper(s), %s job(s)", __version__, resumed, resumed_jobs)
    yield
    pipeline.shutdown()
    jobs.shutdown()


def create_app() -> FastAPI:
    from .api import (
        analysis,
        auth,
        brief,
        diagnostics,
        graph,
        manuscript,
        papers,
        projects,
        search,
        survey,
        system,
        threads,
        topics,
        workflow,
    )

    cfg = get_settings()
    app = FastAPI(title="ResearchMind", version=__version__, lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.add_middleware(
        CORSMiddleware, allow_origins=cfg.cors_list, allow_credentials=False, allow_methods=["*"], allow_headers=["*"]
    )

    @app.middleware("http")
    async def request_id_mw(request: Request, call_next):
        rid = set_request_id(request.headers.get("X-Request-ID"))
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        return response

    api = APIRouter(prefix="/api")
    api.include_router(system.public)
    api.include_router(auth.router)
    api.include_router(papers.file_router)
    for mod in (system, projects, papers, search, threads, analysis, workflow, brief, topics, survey, graph, manuscript, diagnostics):
        api.include_router(mod.router)
    app.include_router(api)

    # Work that runs once a paper is searchable. Registration is idempotent (keyed by name).
    pipeline.register_post_process("extraction", extraction.after_paper_ready)
    pipeline.register_post_process("decision-alerts", think.check_decisions_for_paper)

    @app.exception_handler(AppError)
    async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
        return exc.to_response()

    @app.exception_handler(LLMError)
    async def llm_error_handler(_: Request, exc: LLMError) -> JSONResponse:
        status_code = exc.status_code or (403 if exc.code == "PRIVACY_BLOCKED" else 401 if exc.code == "LLM_AUTH_ERROR" else 429 if exc.code == "LLM_RATE_LIMITED" else 504 if exc.code == "LLM_TIMEOUT" else 503 if exc.code in ("LLM_UNAVAILABLE", "EXTRA_MISSING") else 502)
        hint = (
            "Enable Cloud LLM in Settings or turn off local-only for this project."
            if exc.code == "PRIVACY_BLOCKED"
            else "Check your API key in Settings."
            if exc.code == "LLM_AUTH_ERROR"
            else "Install optional extra: pip install -r backend/requirements-extras.txt"
            if exc.code == "EXTRA_MISSING"
            else "Retry shortly or switch back to local Ollama."
        )
        return error_envelope(status_code, exc.code, exc.message, hint=hint, retryable=exc.retryable)

    @app.exception_handler(HTTPException)
    async def http_error_handler(_: Request, exc: HTTPException) -> JSONResponse:
        code, hint, retryable = code_for_status(exc.status_code)
        msg = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
        return error_envelope(exc.status_code, code, msg, hint=hint, retryable=retryable)

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(x) for x in first.get("loc", []) if x not in ("body", "query"))
        msg = first.get("msg", "Invalid request")
        full = f"{loc}: {msg}" if loc else msg
        return error_envelope(422, "VALIDATION_ERROR", full, hint="Review the submitted fields and try again.")

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception) -> JSONResponse:
        if isinstance(exc, HTTPException):
            return await http_error_handler(_, exc)
        log.exception("unhandled error")
        return error_envelope(
            500, "INTERNAL_ERROR", "Something went wrong on the server. Check Diagnostics or the server log.",
            hint="Retry the action or inspect Diagnostics.", retryable=True,
        )

    _mount_frontend(app, cfg.frontend_dist)
    return app


def _mount_frontend(app: FastAPI, dist: Path) -> None:
    index = dist / "index.html"
    if not index.exists():

        @app.get("/", include_in_schema=False)
        def no_frontend() -> JSONResponse:
            return JSONResponse(
                {"message": "API is running. Frontend is not built yet: run `python run.py --rebuild` (needs Node 20+)."}
            )

        return

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise HTTPException(404, "Not found")
        candidate = (dist / full_path).resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(dist.resolve())):
            return FileResponse(candidate)
        return FileResponse(index)


app = create_app()
