"""API routes for Style Previews, Side-by-Side Comparison, Caching, and Animated Loops."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse

from app.core.config import Settings, get_settings
from app.models.preview import (
    ImageProviderInfo,
    PreviewCompareRequest,
    PreviewCompareResponse,
    PreviewGenerateRequest,
    PreviewResult,
)
from app.providers.base import ProviderGenerationError, ProviderNotConfiguredError
from app.providers.image_factory import list_image_provider_status
from app.services import preview_service
from app.services.style_service import StyleNotFoundError

router = APIRouter(prefix="/api/previews", tags=["previews"])


@router.get("/providers", response_model=list[ImageProviderInfo])
def get_image_providers(settings: Settings = Depends(get_settings)) -> list[ImageProviderInfo]:
    return [ImageProviderInfo(**item) for item in list_image_provider_status(settings)]


@router.get("/latest-by-style")
def get_latest_by_style(settings: Settings = Depends(get_settings)) -> dict[str, dict[str, str]]:
    return preview_service.get_latest_previews_by_style(settings.db_path)


@router.post("/generate", response_model=PreviewResult)
def generate_preview(
    payload: PreviewGenerateRequest,
    settings: Settings = Depends(get_settings),
) -> PreviewResult:
    try:
        return preview_service.generate_style_preview(
            settings,
            style_id=payload.style_id,
            subject=payload.subject,
            provider=payload.provider,
            aspect_ratio=payload.aspect_ratio,
            force_regenerate=payload.force_regenerate,
            animate=payload.animate,
        )
    except StyleNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProviderNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ProviderGenerationError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/compare", response_model=PreviewCompareResponse)
def compare_style_previews(
    payload: PreviewCompareRequest,
    settings: Settings = Depends(get_settings),
) -> PreviewCompareResponse:
    try:
        return preview_service.compare_styles(
            settings,
            style_ids=payload.style_ids,
            subject=payload.subject,
            provider=payload.provider,
            aspect_ratio=payload.aspect_ratio,
            force_regenerate=payload.force_regenerate,
            animate=payload.animate,
        )
    except StyleNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProviderNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ProviderGenerationError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.get("/file/{asset_id}")
def serve_preview_file(asset_id: str, settings: Settings = Depends(get_settings)) -> FileResponse:
    try:
        path, mime_type = preview_service.resolve_preview_asset(settings, asset_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return FileResponse(path=str(path), media_type=mime_type)
