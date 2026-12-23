"""Nexus FastAPI entry point."""
from contextlib import asynccontextmanager
import logging
import os

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.concurrency import run_in_threadpool
from starlette.staticfiles import StaticFiles

from backend.api.routers import analysis, comparisons, simulations
from backend.core.config import settings
from backend.core.exceptions import BackendError
from backend.schemas.models import ApiErrorResponse, ErrorDetail
from backend.services.analysis_service import AnalysisService
from backend.services.simulation_service import SimulationService

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.simulations = SimulationService()
    app.state.analysis_jobs = AnalysisService()
    try:
        yield
    finally:
        await run_in_threadpool(app.state.analysis_jobs.shutdown)
        await run_in_threadpool(app.state.simulations.shutdown)


def error_response(status: int, code: str, message: str, headers=None):
    payload = ApiErrorResponse(error=ErrorDetail(code=code, message=message))
    return JSONResponse(payload.model_dump(mode="json"), status_code=status, headers=headers)


def create_app() -> FastAPI:
    app = FastAPI(title=settings.PROJECT_NAME, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin.strip() for origin in os.getenv("TRAFFIC_CORS_ORIGINS", "").split(",") if origin.strip()],
        allow_origin_regex=r"http://(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?",
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "Idempotency-Key"],
    )

    @app.exception_handler(BackendError)
    async def backend_error(_request: Request, exc: BackendError):
        return error_response(exc.status_code, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError):
        error = exc.errors()[0]
        path = error["loc"]
        code = "invalid_demand" if path[:2] == ("body", "demand") else "validation_error"
        field = ".".join(map(str, path[1:])) or str(path[0])
        return error_response(422, code, f"{field}: {error['msg']}")

    @app.exception_handler(HTTPException)
    async def http_error(_request: Request, exc: HTTPException):
        code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
        return error_response(exc.status_code, code, str(exc.detail), exc.headers)

    @app.exception_handler(Exception)
    async def unexpected_error(_request: Request, exc: Exception):
        logger.error("Unhandled API error", exc_info=exc)
        return error_response(500, "internal_error", "An internal error occurred")

    for router in (simulations.router, comparisons.router, analysis.router):
        app.include_router(
            router, prefix=settings.API_V1_PREFIX,
            responses={status: {"model": ApiErrorResponse} for status in (400, 404, 409, 415, 422, 500, 503)},
        )
    static_dir = os.getenv("TRAFFIC_STATIC_DIR")
    if static_dir:
        # Mounted last so the API and docs routes take precedence.
        app.mount("/", StaticFiles(directory=static_dir, html=True), name="frontend")
    return app


app = create_app()
