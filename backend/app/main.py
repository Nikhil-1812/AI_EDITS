"""FastAPI entry point for AI Video Studio."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.edit import router as edit_router
from app.api.routes.export import router as export_router
from app.api.routes.generate import router as generate_router
from app.api.routes.health import router as health_router
from app.api.routes.previews import router as previews_router
from app.api.routes.projects import router as projects_router
from app.api.routes.styles import router as styles_router
from app.core.config import get_settings
from app.core.database import init_db
from app.services.style_service import seed_default_styles


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Prepare storage folders, SQLite tables, and built-in styles on startup."""
    settings = get_settings()
    settings.ensure_storage_dirs()
    init_db(settings.db_path)
    seed_default_styles(settings.db_path)
    yield


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.3.0",
        description="Personal AI Video Studio backend API (Phase 3 — Style Previews & Approval Gate).",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health_router)
    app.include_router(styles_router)
    app.include_router(previews_router)
    app.include_router(projects_router)
    app.include_router(generate_router)
    app.include_router(edit_router)
    app.include_router(export_router)

    @app.get("/", tags=["root"])
    def root() -> dict[str, str]:
        return {
            "app": settings.app_name,
            "phase": "Phase 6 — Complete AI Video Studio",
            "docs": "/docs",
            "health": "/api/health",
            "styles": "/api/styles",
            "previews": "/api/previews/providers",
            "projects": "/api/projects",
            "generate": "/api/generate/providers",
            "edit": "/api/edit/voices",
            "export": "/api/export/history",
        }

    return app


app = create_app()
