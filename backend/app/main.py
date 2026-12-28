"""FastAPI application and TextQL service startup."""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager, suppress
from importlib.util import find_spec

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app import config as cfg
from app.api import (
    auth,
    chat,
    datasources,
    insights,
    mcp,
    sandboxes,
    sql,
    terminal,
    threads,
    traces,
    uploads,
    users,
    workspaces,
)
from app.api.body_limit import BodyLimitMiddleware
from app.api.runs_registry import RunsRegistry
from app.bootstrap import SYSTEM_USER, build_container, index_primaries, open_agent
from app.security.headers import SecurityHeadersMiddleware
from app.security.ratelimit import limiter
from app.store.db import session_scope
from app.store.repo import ensure_admin

log = structlog.get_logger()


def _ensure_admin(settings: cfg.Settings) -> None:
    with session_scope() as session:
        password = ensure_admin(session, settings)
    if password:
        print(f"Generated TextQL admin password for {settings.admin_username}: {password}", flush=True)


def create_app(*, use_embeddings: bool = True) -> FastAPI:
    settings = cfg.get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        embeddings = use_embeddings and settings.llm_enabled and find_spec("app.agent.service") is not None
        c = await asyncio.to_thread(
            build_container, settings, use_embeddings=embeddings, enterprise_workspaces=settings.enterprise_workspaces,
        )
        await asyncio.to_thread(_ensure_admin, settings)
        app.state.container = c
        app.state.runs = RunsRegistry()
        app.state.terminal_counts = {}
        app.state.agent = None
        app.state.index_ready = False

        async def index() -> None:
            app.state.index_ready = await asyncio.to_thread(index_primaries, c)

        async with AsyncExitStack() as stack:
            try:
                app.state.agent = await stack.enter_async_context(open_agent(c))
            except ModuleNotFoundError as exc:
                if exc.name != "app.agent.service":
                    raise
                log.info("agent_service_unavailable")
            index_task = asyncio.create_task(index())
            ssh = None
            if settings.ssh_port and find_spec("asyncssh"):
                from app.sshd.server import start_ssh

                ssh = await start_ssh(app.state, settings)
            elif settings.ssh_port:
                log.warning("ssh_unavailable", fix="pip install -e .")
            try:
                yield
            finally:
                if ssh:
                    ssh.close()
                index_task.cancel()
                with suppress(asyncio.CancelledError):
                    await index_task

    dev = settings.env == "dev"
    app = FastAPI(title="TextQL", lifespan=lifespan, docs_url="/docs" if dev else None,
                  redoc_url="/redoc" if dev else None, openapi_url="/openapi.json" if dev else None)
    app.state.container = None
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(BodyLimitMiddleware, max_bytes=settings.max_upload_mb * 1024 * 1024 + 64 * 1024)
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(GZipMiddleware)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                       allow_headers=["Content-Type", "Authorization", "X-CSRF-Token"])
    app.add_middleware(SecurityHeadersMiddleware, secure=settings.cookie_secure)

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        log.error("http_error", method=request.method, error=type(exc).__name__)
        return JSONResponse({"detail": "internal server error"}, status_code=500,
                            headers={"Cache-Control": "no-store"})

    for route in (auth.router, users.router, datasources.router, threads.router, chat.router, sandboxes.router,
                  workspaces.router, sql.router, insights.router, uploads.router, traces.router, mcp.router):
        app.include_router(route, prefix="/api")
    app.include_router(terminal.router)

    @app.get("/api/health")
    def health() -> dict:
        c = app.state.container
        return {"ok": c is not None, "llm": app.state.agent is not None and settings.llm_enabled,
                "datasources": 2 if c.enterprise else sum(d.kind == "primary" for d in c.registry.list(SYSTEM_USER)),
                "enterprise": c.enterprise is not None,
                "index": app.state.index_ready}

    return app


app = create_app()
