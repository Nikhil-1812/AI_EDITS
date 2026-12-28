"""API routes for Module 1: AI Generation (Text-to-Image, Script-to-Video, Scenes, Motion Clips)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import FileResponse

from app.core.config import Settings, get_settings
from app.models.generation import (
    BatchGenerateRequest,
    GeneratedAssetOut,
    GenerationProvidersResponse,
    ProjectWorkspaceResponse,
    ProviderOption,
    SceneCreateRequest,
    SceneGenerateImageRequest,
    SceneGenerateVideoRequest,
    SceneOut,
    SceneUpdateRequest,
    ScriptPlanRequest,
    TextToImageRequest,
)
from app.providers.base import ProviderGenerationError, ProviderNotConfiguredError
from app.providers.image_factory import list_image_provider_status
from app.providers.llm_provider import list_llm_provider_status
from app.providers.video_provider import list_video_provider_status
from app.services import generation_service
from app.services.generation_service import SceneNotFoundError
from app.services.project_service import ProjectNotFoundError, StyleApprovalRequiredError
from app.services.style_service import StyleNotFoundError

router = APIRouter(prefix="/api/generate", tags=["generate"])


@router.get("/providers", response_model=GenerationProvidersResponse)
def get_generation_providers(
    settings: Settings = Depends(get_settings),
) -> GenerationProvidersResponse:
    return GenerationProvidersResponse(
        image=[ProviderOption(**p) for p in list_image_provider_status(settings)],
        video=[ProviderOption(**p) for p in list_video_provider_status(settings)],
        llm=[ProviderOption(**p) for p in list_llm_provider_status(settings)],
    )


@router.post("/text-to-image", response_model=GeneratedAssetOut, status_code=status.HTTP_201_CREATED)
def text_to_image(
    payload: TextToImageRequest,
    settings: Settings = Depends(get_settings),
) -> GeneratedAssetOut:
    try:
        return generation_service.generate_text_to_image(
            settings,
            prompt=payload.prompt,
            style_id=payload.style_id,
            provider=payload.provider,
            aspect_ratio=payload.aspect_ratio,
            project_id=payload.project_id,
        )
    except StyleNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProviderNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ProviderGenerationError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.get("/gallery", response_model=list[GeneratedAssetOut])
def get_recent_gallery(
    limit: int = Query(default=12, ge=1, le=40),
    settings: Settings = Depends(get_settings),
) -> list[GeneratedAssetOut]:
    return generation_service.list_recent_generated_images(settings.db_path, limit=limit)


@router.get("/assets/{asset_id}")
def serve_generated_asset(
    asset_id: str, settings: Settings = Depends(get_settings)
) -> FileResponse:
    try:
        path, mime_type = generation_service.resolve_asset_file(settings, asset_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return FileResponse(path=str(path), media_type=mime_type)


@router.get("/projects/{project_id}/workspace", response_model=ProjectWorkspaceResponse)
def get_project_workspace(
    project_id: str, settings: Settings = Depends(get_settings)
) -> ProjectWorkspaceResponse:
    try:
        return generation_service.get_workspace(settings.db_path, project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/projects/{project_id}/plan-script", response_model=ProjectWorkspaceResponse)
def plan_script(
    project_id: str,
    payload: ScriptPlanRequest,
    settings: Settings = Depends(get_settings),
) -> ProjectWorkspaceResponse:
    try:
        return generation_service.plan_script_to_scenes(
            settings,
            project_id=project_id,
            idea=payload.idea,
            num_scenes=payload.num_scenes,
            llm_provider=payload.llm_provider,
            replace_existing=payload.replace_existing,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProviderNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ProviderGenerationError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/scenes",
    response_model=SceneOut,
    status_code=status.HTTP_201_CREATED,
)
def add_scene(
    project_id: str,
    payload: SceneCreateRequest,
    settings: Settings = Depends(get_settings),
) -> SceneOut:
    try:
        return generation_service.create_scene(settings.db_path, project_id, payload)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.put("/projects/{project_id}/scenes/{scene_id}", response_model=SceneOut)
def edit_scene(
    project_id: str,
    scene_id: str,
    payload: SceneUpdateRequest,
    settings: Settings = Depends(get_settings),
) -> SceneOut:
    try:
        return generation_service.update_scene(settings.db_path, project_id, scene_id, payload)
    except SceneNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete(
    "/projects/{project_id}/scenes/{scene_id}", status_code=status.HTTP_204_NO_CONTENT
)
def remove_scene(
    project_id: str, scene_id: str, settings: Settings = Depends(get_settings)
) -> Response:
    try:
        generation_service.delete_scene(settings.db_path, project_id, scene_id)
    except SceneNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/projects/{project_id}/scenes/{scene_id}/image", response_model=SceneOut)
def gen_scene_image(
    project_id: str,
    scene_id: str,
    payload: SceneGenerateImageRequest,
    settings: Settings = Depends(get_settings),
) -> SceneOut:
    try:
        return generation_service.generate_scene_image(
            settings,
            project_id=project_id,
            scene_id=scene_id,
            provider=payload.provider,
            aspect_ratio=payload.aspect_ratio,
        )
    except (ProjectNotFoundError, SceneNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProviderNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ProviderGenerationError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/projects/{project_id}/scenes/{scene_id}/video", response_model=SceneOut)
def gen_scene_video(
    project_id: str,
    scene_id: str,
    payload: SceneGenerateVideoRequest,
    settings: Settings = Depends(get_settings),
) -> SceneOut:
    try:
        return generation_service.generate_scene_video(
            settings,
            project_id=project_id,
            scene_id=scene_id,
            video_provider=payload.video_provider,
            image_provider=payload.image_provider,
        )
    except (ProjectNotFoundError, SceneNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except StyleApprovalRequiredError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ProviderNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/projects/{project_id}/generate-all", response_model=ProjectWorkspaceResponse)
def gen_all_scenes(
    project_id: str,
    payload: BatchGenerateRequest,
    settings: Settings = Depends(get_settings),
) -> ProjectWorkspaceResponse:
    try:
        return generation_service.generate_all_scenes(
            settings,
            project_id=project_id,
            image_provider=payload.image_provider,
            video_provider=payload.video_provider,
            regenerate_existing=payload.regenerate_existing,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except StyleApprovalRequiredError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ProviderNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
