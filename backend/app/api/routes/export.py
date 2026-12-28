"""API routes for Module 5: MP4 Export (1080x1920 & 1920x1080, H.264 + AAC, Job Progress & History)."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from fastapi.responses import FileResponse

from app.core.config import Settings, get_settings
from app.models.export import ExportHistoryItem, ExportJobOut, ExportStartRequest
from app.services import export_service, generation_service
from app.services.ffmpeg_service import FFmpegNotFoundError
from app.services.project_service import ProjectNotFoundError, StyleApprovalRequiredError

router = APIRouter(prefix="/api/export", tags=["export"])


@router.post("/projects/{project_id}", response_model=ExportJobOut, status_code=status.HTTP_202_ACCEPTED)
def start_export(
    project_id: str,
    payload: ExportStartRequest,
    background_tasks: BackgroundTasks,
    settings: Settings = Depends(get_settings),
) -> ExportJobOut:
    try:
        job = export_service.create_export_job(
            settings,
            project_id=project_id,
            resolution=payload.resolution,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except StyleApprovalRequiredError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except FFmpegNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    background_tasks.add_task(
        export_service.run_export_job,
        settings,
        job_id=job.id,
        project_id=project_id,
        resolution=payload.resolution,
        transition_type=payload.transition_type,
        burn_captions=payload.burn_captions,
        include_title=payload.include_title,
        fps=payload.fps,
    )
    return job


@router.get("/jobs/{job_id}", response_model=ExportJobOut)
def get_job_status(job_id: str, settings: Settings = Depends(get_settings)) -> ExportJobOut:
    try:
        return export_service.get_export_job(settings.db_path, job_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/history", response_model=list[ExportHistoryItem])
def get_export_history(settings: Settings = Depends(get_settings)) -> list[ExportHistoryItem]:
    return export_service.list_export_history(settings.db_path)


@router.get("/stream/{asset_id}")
def stream_export(asset_id: str, settings: Settings = Depends(get_settings)) -> FileResponse:
    try:
        path, mime_type = generation_service.resolve_asset_file(settings, asset_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return FileResponse(path=str(path), media_type=mime_type)


@router.get("/download/{asset_id}")
def download_export(asset_id: str, settings: Settings = Depends(get_settings)) -> FileResponse:
    try:
        path, _mime_type = generation_service.resolve_asset_file(settings, asset_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return FileResponse(
        path=str(path),
        media_type="video/mp4",
        filename=path.name,
    )
