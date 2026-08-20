import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.brief import get_or_create_settings
from app.config import get_settings
from app.db import SessionLocal, init_db
from app.routers import assignments, brief, courses, push, sync
from app.routers import settings as settings_router
from app.scheduler import create_scheduler

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    init_db()
    session = SessionLocal()
    try:
        get_or_create_settings(session)
    finally:
        session.close()

    scheduler = None
    if settings.enable_scheduler:
        scheduler = create_scheduler(settings)
        scheduler.start()
        logger.info("Scheduler started (sync every %s min)", settings.sync_interval_minutes)
    try:
        yield
    finally:
        if scheduler is not None:
            scheduler.shutdown(wait=False)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Canvas Daily Brief", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    api_prefix = "/api"
    app.include_router(brief.router, prefix=api_prefix)
    app.include_router(courses.router, prefix=api_prefix)
    app.include_router(assignments.router, prefix=api_prefix)
    app.include_router(settings_router.router, prefix=api_prefix)
    app.include_router(sync.router, prefix=api_prefix)
    app.include_router(push.router, prefix=api_prefix)

    @app.get("/api/health")
    def health() -> dict[str, object]:
        return {"status": "ok", "canvas_configured": bool(settings.canvas_access_token)}

    return app


app = create_app()
