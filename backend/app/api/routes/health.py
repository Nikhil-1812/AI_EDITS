"""System health check route for verifying tools, storage, DB, and providers."""

from __future__ import annotations

import platform
import shutil
import subprocess
import sys
from pathlib import Path

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.core.database import get_table_counts
from app.models.schemas import DatabaseStatus, DiskSpaceInfo, HealthResponse, ToolCheck
from app.providers.registry import list_providers

router = APIRouter(prefix="/api", tags=["health"])


def _read_binary_version(binary_path: Path, args: list[str]) -> str | None:
    try:
        completed = subprocess.run(
            [str(binary_path), *args],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        output = (completed.stdout or completed.stderr or "").strip()
        return output.splitlines()[0] if output else None
    except Exception:
        return None


def _check_disk(path: Path) -> DiskSpaceInfo | None:
    try:
        target = path if path.exists() else path.anchor or path.parent
        usage = shutil.disk_usage(str(target))
        total_gb = round(usage.total / (1024**3), 1)
        free_gb = round(usage.free / (1024**3), 1)
        drive_label = Path(path).drive or str(target)
        return DiskSpaceInfo(
            drive=drive_label,
            total_gb=total_gb,
            free_gb=free_gb,
            low_space_warning=free_gb < 15.0,
        )
    except Exception:
        return None


def _check_python_module(module_name: str, label: str, note_if_missing: str) -> ToolCheck:
    try:
        mod = __import__(module_name)
        version = getattr(mod, "__version__", None)
        return ToolCheck(name=label, installed=True, version=version, note="Ready")
    except Exception:
        return ToolCheck(name=label, installed=False, note=note_if_missing)


@router.get("/health", response_model=HealthResponse)
def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return studio readiness, missing tools, disk space warnings, and provider state."""
    warnings: list[str] = []

    # Check FFmpeg & ffprobe
    ffmpeg_bin = settings.resolve_binary("ffmpeg", settings.ffmpeg_path)
    ffprobe_bin = settings.resolve_binary("ffprobe", settings.ffprobe_path)

    tools: list[ToolCheck] = [
        ToolCheck(
            name="FFmpeg",
            installed=ffmpeg_bin is not None,
            path=str(ffmpeg_bin) if ffmpeg_bin else None,
            version=_read_binary_version(ffmpeg_bin, ["-version"]) if ffmpeg_bin else None,
            note="Ready for video editing and MP4 export."
            if ffmpeg_bin
            else "Not installed yet (needed in Phase 5/6). Extract portable FFmpeg to E:\\tools\\ffmpeg or run winget install Gyan.FFmpeg.",
        ),
        ToolCheck(
            name="ffprobe",
            installed=ffprobe_bin is not None,
            path=str(ffprobe_bin) if ffprobe_bin else None,
            version=_read_binary_version(ffprobe_bin, ["-version"]) if ffprobe_bin else None,
            note="Ready for reading video/audio metadata."
            if ffprobe_bin
            else "Included with FFmpeg installation.",
        ),
        _check_python_module(
            "edge_tts",
            "Edge TTS",
            "Planned for Phase 5 (free neural voiceovers).",
        ),
        _check_python_module(
            "faster_whisper",
            "faster-whisper",
            "Planned for Phase 5 (CPU-friendly automatic captions).",
        ),
    ]

    hyperframes_bin = shutil.which("hyperframes")
    tools.append(
        ToolCheck(
            name="HyperFrames",
            installed=hyperframes_bin is not None,
            path=hyperframes_bin,
            note="Ready for HTML/CSS motion graphics."
            if hyperframes_bin
            else "Planned for Phase 5 (requires FFmpeg and Node 22.19+).",
        )
    )

    if not ffmpeg_bin:
        warnings.append("FFmpeg is not installed yet. Required before video assembly/export in Phase 5 & 6.")

    # Check SQLite database
    try:
        counts = get_table_counts(settings.db_path)
        db_status = DatabaseStatus(ready=True, path=str(settings.db_path), table_counts=counts)
    except Exception as exc:
        db_status = DatabaseStatus(ready=False, path=str(settings.db_path), table_counts={})
        warnings.append(f"Database check failed: {exc}")

    # Check disk space for storage drive and C:\
    disks: list[DiskSpaceInfo] = []
    seen_drives: set[str] = set()
    for path in (settings.storage_dir, Path("C:\\")):
        info = _check_disk(path)
        if info and info.drive not in seen_drives:
            seen_drives.add(info.drive)
            disks.append(info)
            if info.low_space_warning:
                warnings.append(
                    f"Drive {info.drive} is low on free space ({info.free_gb} GB free). Keep caches and media on E:\\, F:\\, or G:\\."
                )

    status = "ok" if db_status.ready else "degraded"

    return HealthResponse(
        status=status,
        app_name=settings.app_name,
        environment=settings.app_env,
        python_version=sys.version.split()[0],
        platform=platform.platform(),
        storage_dir=str(settings.storage_dir),
        database=db_status,
        tools=tools,
        disks=disks,
        providers=list_providers(settings),
        warnings=warnings,
    )
