"""API routes for the expandable Artistic Style Library."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.core.config import Settings, get_settings
from app.models.style import (
    CategoryCount,
    PreviewPromptRequest,
    PreviewPromptResponse,
    StyleCreate,
    StyleDuplicateRequest,
    StyleListResponse,
    StyleOut,
    StyleUpdate,
)
from app.services import style_service
from app.services.style_service import (
    BuiltinStyleProtectedError,
    StyleConflictError,
    StyleNotFoundError,
)

router = APIRouter(prefix="/api/styles", tags=["styles"])


@router.get("", response_model=StyleListResponse)
def get_styles(
    search: str = Query(default="", max_length=100),
    category: str = Query(default="", max_length=40),
    source: Literal["all", "builtin", "custom"] = Query(default="all"),
    favorites: bool = Query(default=False),
    settings: Settings = Depends(get_settings),
) -> StyleListResponse:
    return style_service.list_styles(
        settings.db_path,
        search=search,
        category=category,
        source=source,
        favorites_only=favorites,
    )


@router.get("/categories", response_model=list[CategoryCount])
def get_categories(settings: Settings = Depends(get_settings)) -> list[CategoryCount]:
    return style_service.list_categories(settings.db_path)


@router.get("/{style_id}", response_model=StyleOut)
def get_style(style_id: str, settings: Settings = Depends(get_settings)) -> StyleOut:
    try:
        return style_service.get_style(settings.db_path, style_id)
    except StyleNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("", response_model=StyleOut, status_code=status.HTTP_201_CREATED)
def create_style(
    payload: StyleCreate,
    settings: Settings = Depends(get_settings),
) -> StyleOut:
    try:
        return style_service.create_custom_style(settings.db_path, payload)
    except StyleConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.put("/{style_id}", response_model=StyleOut)
def update_style(
    style_id: str,
    payload: StyleUpdate,
    settings: Settings = Depends(get_settings),
) -> StyleOut:
    try:
        return style_service.update_style(settings.db_path, style_id, payload)
    except StyleNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except StyleConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except BuiltinStyleProtectedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.patch("/{style_id}/favorite", response_model=StyleOut)
def toggle_favorite(style_id: str, settings: Settings = Depends(get_settings)) -> StyleOut:
    try:
        return style_service.toggle_favorite(settings.db_path, style_id)
    except StyleNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/{style_id}/duplicate", response_model=StyleOut, status_code=status.HTTP_201_CREATED)
def duplicate_style(
    style_id: str,
    payload: StyleDuplicateRequest | None = None,
    settings: Settings = Depends(get_settings),
) -> StyleOut:
    try:
        name = payload.name if payload else None
        return style_service.duplicate_style(settings.db_path, style_id, name)
    except StyleNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except StyleConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.delete("/{style_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_style(style_id: str, settings: Settings = Depends(get_settings)) -> Response:
    try:
        style_service.delete_custom_style(settings.db_path, style_id)
    except StyleNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except BuiltinStyleProtectedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{style_id}/preview-prompt", response_model=PreviewPromptResponse)
def preview_prompt(
    style_id: str,
    payload: PreviewPromptRequest,
    settings: Settings = Depends(get_settings),
) -> PreviewPromptResponse:
    try:
        style = style_service.get_style(settings.db_path, style_id)
    except StyleNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return PreviewPromptResponse(
        style_id=style.id,
        style_name=style.name,
        subject=payload.subject.strip(),
        rendered_prompt=style_service.render_style_prompt(style.prompt_template, payload.subject),
        negative_prompt=style.negative_prompt,
    )
