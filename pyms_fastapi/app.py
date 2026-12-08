"""Application factory."""

import inspect
import logging
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse

from pyms_fastapi.errors import register_error_handlers
from pyms_fastapi.logs import configure_logging
from pyms_fastapi.middleware import ObservabilityMiddleware
from pyms_fastapi.settings import Settings

logger = logging.getLogger(__name__)

ReadinessCheck = Callable[[], Awaitable[Any] | Any]


def create_app(
    settings: Settings | None = None,
    *,
    routers: Sequence[APIRouter] = (),
    readiness_checks: Mapping[str, ReadinessCheck] | None = None,
    **fastapi_options: Any,
) -> FastAPI:
    """Build a FastAPI app with logging, tracing, error handling and probes wired in.

    A readiness check fails by raising an exception.
    """
    settings = settings or Settings()
    configure_logging(settings)
    prefix = settings.prefix
    docs = settings.docs_enabled
    app = FastAPI(
        title=settings.service_name,
        version=settings.artifact_version,
        docs_url=f"{prefix}/docs" if docs else None,
        redoc_url=f"{prefix}/redoc" if docs else None,
        openapi_url=f"{prefix}/openapi.json" if docs else None,
        **fastapi_options,
    )
    app.state.settings = settings
    register_error_handlers(app)

    checks = dict(readiness_checks or {})
    probes = APIRouter(prefix=prefix, include_in_schema=False)

    @probes.get("/health-check/", response_class=PlainTextResponse)
    async def health_check() -> str:
        return "OK"

    @probes.get("/readiness-check/")
    async def readiness_check() -> JSONResponse:
        results = {}
        for name, check in checks.items():
            try:
                result = check()
                if inspect.isawaitable(result):
                    await result
                results[name] = "ok"
            except Exception:
                logger.exception("Readiness check %s failed", name)
                results[name] = "error"
        return JSONResponse(results, 503 if "error" in results.values() else 200)

    @probes.get("/version/")
    async def version() -> dict[str, str]:
        return {"version": settings.artifact_version}

    app.include_router(probes)
    for router in routers:
        app.include_router(router, prefix=prefix)

    quiet = frozenset(f"{prefix}/{name}/" for name in ("health-check", "readiness-check", "version"))
    app.add_middleware(ObservabilityMiddleware, settings=settings, quiet_paths=quiet)
    # Added last so it is outermost and error responses carry CORS headers too.
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    _instrument(app)
    return app


def _instrument(app: FastAPI) -> None:
    """OpenTelemetry spans with B3 propagation, when the ``monitoring`` extra is installed."""
    try:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.propagate import set_global_textmap
        from opentelemetry.propagators.b3 import B3MultiFormat
    except ImportError:
        return
    set_global_textmap(B3MultiFormat())
    FastAPIInstrumentor.instrument_app(app)
