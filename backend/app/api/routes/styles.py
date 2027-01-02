"""API routes for the expandable Artistic Style Library."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse

from app.core.config import Settings, get_settings
from app.core.file_store import FileStore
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
from app.services import generation_service, style_reference_service, style_service
from app.services.style_service import (
    BuiltinStyleProtectedError,
    StyleConflictError,
    StyleNotFoundError,
)

router = APIRouter(prefix="/api/styles", tags=["styles"])

ALLOWED_REF_VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov"}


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
        settings=settings,
    )


@router.get("/categories", response_model=list[CategoryCount])
def get_categories(settings: Settings = Depends(get_settings)) -> list[CategoryCount]:
    return style_service.list_categories(settings.db_path)


@router.get("/{style_id}", response_model=StyleOut)
def get_style(style_id: str, settings: Settings = Depends(get_settings)) -> StyleOut:
    try:
        return style_service.get_style(settings.db_path, style_id, settings=settings)
    except StyleNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/{style_id}/reference-video")
def stream_reference_video(style_id: str, settings: Settings = Depends(get_settings)) -> FileResponse:
    try:
        style = style_service.get_style(settings.db_path, style_id, settings=settings)
    except StyleNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    # Prefer a user-uploaded real social/stock reference clip if attached
    custom_asset_id = style_service.get_reference_video_asset_id(settings.db_path, style_id)
    if custom_asset_id:
        try:
            path, mime_type = generation_service.resolve_asset_file(settings, custom_asset_id)
            return FileResponse(path=str(path), media_type=mime_type)
        except FileNotFoundError:
            pass

    # Fallback to generated local looping H.264 MP4 clip
    clip_path = style_reference_service.generated_clip_path(settings, style_id)
    if not clip_path.is_file():
        clip_path = style_reference_service.generate_reference_mp4(
            settings,
            style_id=style.id,
            style_name=style.name,
            category=style.category,
            palette=style.palette,
            texture_hint=style.texture_hint,
        )
    return FileResponse(path=str(clip_path), media_type="video/mp4")


@router.post("/{style_id}/reference-video", response_model=StyleOut)
async def upload_reference_video(
    style_id: str,
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
) -> StyleOut:
    """Attach a downloaded real reference clip (.mp4/.webm/.mov) immutably to a style."""
    try:
        style_service.get_style(settings.db_path, style_id, settings=settings)
    except StyleNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    filename = file.filename or "reference.mp4"
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_REF_VIDEO_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported video format '{ext}'. Upload MP4, WebM, or MOV.",
        )

    data = await file.read()
    if not data or len(data) > 60 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reference video must be non-empty and under 60 MB.",
        )

    file_store = FileStore(settings)
    stored = file_store.save_original_bytes(f"ref_{style_id}{ext}", data)
    mime_type = "video/webm" if ext == ".webm" else "video/quicktime" if ext == ".mov" else "video/mp4"
    generation_service._record_asset(
        settings.db_path,
        asset_id=stored.asset_id,
        project_id=None,
        asset_type="style_reference_video",
        storage_zone="originals",
        file_path=stored.path,
        original_filename=stored.original_filename,
        mime_type=mime_type,
        size_bytes=stored.size_bytes,
        sha256=stored.sha256,
        provider="user_upload",
        is_immutable=True,
        metadata={"style_id": style_id},
    )
    style_service.attach_reference_video_asset(settings.db_path, style_id, stored.asset_id)
    return style_service.get_style(settings.db_path, style_id, settings=settings)


@router.post("/references/generate-all")
def generate_all_reference_videos(settings: Settings = Depends(get_settings)) -> dict[str, int]:
    """Generate missing looping MP4 preview clips for all styles in SQLite."""
    all_styles = style_service.list_styles(settings.db_path, settings=settings).styles
    generated = 0
    for s in all_styles:
        path = style_reference_service.generated_clip_path(settings, s.id)
        if not path.is_file():
            style_reference_service.generate_reference_mp4(
                settings,
                style_id=s.id,
                style_name=s.name,
                category=s.category,
                palette=s.palette,
                texture_hint=s.texture_hint,
            )
            generated += 1
    return {"total_styles": len(all_styles), "newly_generated": generated}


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
