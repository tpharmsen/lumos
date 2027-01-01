"""Application factory."""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from lumos.api import auth, gradients, lamps, presets, schedules
from lumos.api.deps import check_origin, require_login
from lumos.config import Settings, get_settings
from lumos.errors import LumosError
from lumos.migrate import migrate
from lumos.services import Services, open_services

logger = logging.getLogger(__name__)
GRADIENT_TICK_SECONDS = 1.0
SCHEDULE_TICK_SECONDS = 10.0

_SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "frame-ancestors 'none'; base-uri 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
}


async def _every(seconds: float, job: Callable[[], Awaitable[object]]) -> None:
    while True:
        try:
            await job()
        except LumosError as exc:
            logger.warning("%s", exc)
        except Exception:
            logger.exception("Background job failed")
        await asyncio.sleep(seconds)


async def _scanning(services: Services) -> None:
    while True:
        try:
            await services.lamps.scan()
        except Exception:
            logger.exception("Searching for lamps failed")
        with contextlib.suppress(TimeoutError):
            async with asyncio.timeout(services.settings.scan_interval_seconds):
                await services.lamps.rescan.wait()
        # A lamp that keeps failing must not cause constant searching.
        await asyncio.sleep(10)


def _serve_frontend(app: FastAPI, directory: Path) -> None:
    app.mount("/assets", StaticFiles(directory=directory / "assets"), name="assets")
    root = directory.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    async def frontend(path: str) -> Response:
        if path == "api" or path.startswith("api/"):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        file = (root / path).resolve()
        if path and file.is_relative_to(root) and file.is_file():
            return FileResponse(file)
        # Unknown paths belong to the client-side router.
        return FileResponse(root / "index.html", headers={"Cache-Control": "no-cache"})


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or get_settings()
    logging.basicConfig(
        level=config.log_level.upper(), format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        await asyncio.to_thread(migrate, config.database_path)
        async with open_services(config) as services:
            app.state.services = services
            tasks = [
                asyncio.create_task(_scanning(services)),
                asyncio.create_task(_every(GRADIENT_TICK_SECONDS, services.runner.tick)),
                asyncio.create_task(_every(SCHEDULE_TICK_SECONDS, services.schedules.tick)),
            ]
            try:
                yield
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)

    app = FastAPI(title="Lumos", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)

    @app.exception_handler(LumosError)
    async def handle_error(_request: Request, exc: LumosError) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=exc.status_code)

    @app.middleware("http")
    async def security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        for name, value in _SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    @app.get("/api/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(auth.router, prefix="/api")
    private = APIRouter(prefix="/api", dependencies=[Depends(require_login), Depends(check_origin)])
    for module in (lamps, presets, gradients, schedules):
        private.include_router(module.router)
    app.include_router(private)

    if config.frontend_dir:
        _serve_frontend(app, config.frontend_dir)
    return app
