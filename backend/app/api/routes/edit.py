"""API routes for Module 4: Editing (Edge TTS, faster-whisper, Music/SFX, HyperFrames, Timeline)."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status

from app.core.config import Settings, get_settings
from app.core.file_store import FileStore
from app.models.editor import (
    AudioAssetOut,
    CaptionSegment,
    CaptionsUpdateRequest,
    HyperFramesResult,
    TimelineOut,
    TimelineUpdateRequest,
    VoiceOption,
    VoiceoverRequest,
    WhisperTranscribeRequest,
)
from app.services import (
    generation_service,
    hyperframes_service,
    project_service,
    timeline_service,
    tts_service,
    whisper_service,
)
from app.services.project_service import ProjectNotFoundError
from app.services.tts_service import TTSUnavailableError

router = APIRouter(prefix="/api/edit", tags=["edit"])

ALLOWED_AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg", ".aac"}


@router.get("/voices", response_model=list[VoiceOption])
def list_voices() -> list[VoiceOption]:
    return tts_service.CURATED_VOICES


@router.post("/projects/{project_id}/voiceover", response_model=list[AudioAssetOut])
def generate_voiceover(
    project_id: str,
    payload: VoiceoverRequest,
    settings: Settings = Depends(get_settings),
) -> list[AudioAssetOut]:
    try:
        return tts_service.generate_project_voiceovers(
            settings,
            project_id=project_id,
            scene_id=payload.scene_id,
            voice=payload.voice,
            rate=payload.rate,
            pitch=payload.pitch,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except TTSUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.get("/projects/{project_id}/audio", response_model=list[AudioAssetOut])
def get_project_audio(
    project_id: str, settings: Settings = Depends(get_settings)
) -> list[AudioAssetOut]:
    return tts_service.list_project_audio_assets(settings.db_path, project_id)


@router.post("/projects/{project_id}/audio/upload", response_model=AudioAssetOut, status_code=201)
async def upload_audio_track(
    project_id: str,
    kind: Literal["background_music", "sfx_audio"] = Form(default="background_music"),
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
) -> AudioAssetOut:
    try:
        project_service.get_project(settings.db_path, project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    filename = file.filename or "audio.mp3"
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported audio format '{ext}'. Use MP3, WAV, M4A, OGG, or AAC.",
        )

    data = await file.read()
    if not data or len(data) > 50 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Audio file must be non-empty and under 50 MB.",
        )

    file_store = FileStore(settings)
    stored = file_store.save_original_bytes(filename, data)
    asset = generation_service._record_asset(
        settings.db_path,
        asset_id=stored.asset_id,
        project_id=project_id,
        asset_type=kind,
        storage_zone="originals",
        file_path=stored.path,
        original_filename=stored.original_filename,
        mime_type=file.content_type or "audio/mpeg",
        size_bytes=stored.size_bytes,
        sha256=stored.sha256,
        provider="user_upload",
        is_immutable=True,
        metadata={"kind": kind},
    )
    return AudioAssetOut(
        id=asset.id,
        asset_type=asset.asset_type,
        original_filename=stored.original_filename,
        file_url=asset.file_url,
        size_bytes=stored.size_bytes,
        provider="user_upload",
        created_at=asset.created_at,
    )


@router.get("/projects/{project_id}/captions", response_model=list[CaptionSegment])
def get_captions(
    project_id: str, settings: Settings = Depends(get_settings)
) -> list[CaptionSegment]:
    return whisper_service.get_project_captions(settings.db_path, project_id)


@router.put("/projects/{project_id}/captions", response_model=list[CaptionSegment])
def update_captions(
    project_id: str,
    payload: CaptionsUpdateRequest,
    settings: Settings = Depends(get_settings),
) -> list[CaptionSegment]:
    return whisper_service.replace_project_captions(
        settings.db_path, project_id, payload.segments
    )


@router.post("/projects/{project_id}/captions/from-script", response_model=list[CaptionSegment])
def captions_from_script(
    project_id: str, settings: Settings = Depends(get_settings)
) -> list[CaptionSegment]:
    try:
        return whisper_service.build_captions_from_scenes(settings.db_path, project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/projects/{project_id}/captions/transcribe", response_model=list[CaptionSegment])
def captions_transcribe(
    project_id: str,
    payload: WhisperTranscribeRequest,
    settings: Settings = Depends(get_settings),
) -> list[CaptionSegment]:
    try:
        return whisper_service.transcribe_audio_asset_with_whisper(
            settings,
            project_id=project_id,
            asset_id=payload.asset_id,
            model_size=payload.model_size,
            language=payload.language,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc


@router.get("/projects/{project_id}/captions/srt")
def download_srt(
    project_id: str, settings: Settings = Depends(get_settings)
) -> Response:
    segments = whisper_service.get_project_captions(settings.db_path, project_id)
    srt_text = whisper_service.captions_to_srt(segments)
    return Response(
        content=srt_text,
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{project_id}.srt"'},
    )


@router.get("/projects/{project_id}/timeline", response_model=TimelineOut)
def get_project_timeline(
    project_id: str, settings: Settings = Depends(get_settings)
) -> TimelineOut:
    try:
        return timeline_service.get_timeline(settings.db_path, project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.put("/projects/{project_id}/timeline", response_model=TimelineOut)
def save_project_timeline(
    project_id: str,
    payload: TimelineUpdateRequest,
    settings: Settings = Depends(get_settings),
) -> TimelineOut:
    try:
        return timeline_service.save_timeline(settings.db_path, project_id, payload)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/projects/{project_id}/hyperframes", response_model=HyperFramesResult)
def build_hyperframes_motion(
    project_id: str, settings: Settings = Depends(get_settings)
) -> HyperFramesResult:
    try:
        tl = timeline_service.get_timeline(settings.db_path, project_id)
        return hyperframes_service.generate_hyperframes_composition(
            settings,
            project_id=project_id,
            title=tl.animated_title,
            lower_third=tl.lower_third_text,
            resolution=tl.target_resolution,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
