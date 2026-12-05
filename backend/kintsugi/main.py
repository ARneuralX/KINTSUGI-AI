"""FastAPI application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles

from kintsugi.api.errors import handle_error
from kintsugi.api.middleware import RequestIDMiddleware
from kintsugi.api.routers.control import router as control_router
from kintsugi.api.routers.core import router as core_router
from kintsugi.api.routers.memory import router as memory_router
from kintsugi.api.routers.product import router as product_router
from kintsugi.api.routers.runs import router as runs_router
from kintsugi.api.routers.shield import router as shield_router
from kintsugi.config import get_settings, load_env_file
from kintsugi.domain.errors import KintsugiError
from kintsugi.obs.logging import configure_logging
from kintsugi.store.db import connect, migrate, recover_interrupted

load_env_file()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    load_env_file()
    configure_logging()
    connection = connect()
    migrate(connection)
    recover_interrupted(connection)
    connection.close()
    yield


app = FastAPI(
    title="Kintsugi",
    version="1.0.0",
    lifespan=lifespan,
    description="The immune system for AI agents.",
)
app.add_middleware(RequestIDMiddleware)
origins = [x.strip() for x in get_settings().cors_origins.split(",")]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_exception_handler(KintsugiError, handle_error)
app.include_router(memory_router)
app.include_router(shield_router)
app.include_router(control_router)
app.include_router(core_router)
app.include_router(runs_router)
app.include_router(product_router)


@app.get("/api/v1/config", summary="Public runtime configuration")
def public_config() -> dict[str, object]:
    """Expose available run modes without disclosing credentials."""
    settings = get_settings()
    available = ["SIM"]
    if settings.llm_configured:
        available.extend(["LLM", "HYBRID"])
    return {
        "modes_available": available,
        "llm": {
            "configured": settings.llm_configured,
            "provider": settings.llm_provider,
            "label": settings.llm_label,
            "model": settings.llm_model,
        },
    }


@app.get("/health", summary="Health check", description="Returns process health.")
def health() -> dict[str, object]:
    """Return basic health and current configured mode."""
    return {"ok": True, "mode": get_settings().default_mode}


@app.get("/ready", summary="Readiness check", description="Checks SQLite readiness.")
def ready() -> dict[str, object]:
    """Check database connectivity."""
    conn = connect()
    try:
        conn.execute("SELECT 1")
    finally:
        conn.close()
    return {"ok": True, "database": "ok", "mode": get_settings().default_mode}


@app.get(
    "/metrics",
    summary="Prometheus metrics",
    description="Basic process and database metrics.",
)
def metrics() -> Response:
    """Expose low-cardinality run counters in Prometheus text format."""
    connection = connect()
    try:
        runs = int(connection.execute("SELECT COUNT(*) FROM runs").fetchone()[0])
        events = int(connection.execute("SELECT COUNT(*) FROM events").fetchone()[0])
    finally:
        connection.close()
    body = f"kintsugi_runs_total {runs}\nkintsugi_events_total {events}\n"
    return Response(body, media_type="text/plain; version=0.0.4")


_frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/", StaticFiles(directory=str(_frontend_dir), html=True), name="frontend")
