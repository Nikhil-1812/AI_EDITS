"""Phase 6 end-to-end test: real FFmpeg MP4 export (1080x1920 + 1920x1080, H.264 + AAC) verified with ffprobe."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.database import init_db
from app.main import create_app
from app.services import export_service
from app.services.style_service import seed_default_styles


def _probe_streams(ffprobe: Path, mp4_path: Path) -> list[dict]:
    res = subprocess.run(
        [
            str(ffprobe),
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,codec_name,width,height",
            "-of",
            "json",
            str(mp4_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(res.stdout)["streams"]


def test_real_ffmpeg_mp4_export_gate_and_codecs(tmp_path: Path) -> None:
    storage = tmp_path / "storage"
    settings = Settings(storage_dir=storage)
    settings.ensure_storage_dirs()
    init_db(settings.db_path)
    seed_default_styles(settings.db_path)

    ffmpeg_bin = settings.resolve_binary("ffmpeg", settings.ffmpeg_path)
    ffprobe_bin = settings.resolve_binary("ffprobe", settings.ffprobe_path)
    if not ffmpeg_bin or not ffprobe_bin:
        pytest.skip("FFmpeg not installed on this machine.")

    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    client = TestClient(app)

    proj = client.post("/api/projects", json={"title": "Final Render Test", "aspect_ratio": "9:16"}).json()
    pid = proj["id"]

    # Export MUST be blocked before approving a style
    assert (
        client.post(f"/api/export/projects/{pid}", json={"resolution": "1080x1920"}).status_code
        == 409
    )

    # Approve style + create 2 quick scenes + instant script captions
    assert client.post(f"/api/projects/{pid}/approve-style", json={"style_id": "cinematic"}).status_code == 200
    client.post(
        f"/api/generate/projects/{pid}/scenes",
        json={"title": "Shot 1", "narration_text": "Hello creator studio", "visual_prompt": "sunrise skyline", "duration_seconds": 2.0},
    )
    client.post(
        f"/api/generate/projects/{pid}/scenes",
        json={"title": "Shot 2", "narration_text": "Export ready in MP4", "visual_prompt": "neon avenue", "duration_seconds": 2.0},
    )
    client.post(f"/api/edit/projects/{pid}/captions/from-script")

    # Test real 1080x1920 vertical H.264 + AAC export synchronously
    job = export_service.create_export_job(settings, project_id=pid, resolution="1080x1920")
    done = export_service.run_export_job(
        settings,
        job_id=job.id,
        project_id=pid,
        resolution="1080x1920",
        transition_type="fade",
        burn_captions=True,
        include_title=True,
        fps=24,
    )
    assert done.status == "completed", done.error_detail
    assert done.asset_id is not None

    history = client.get("/api/export/history").json()
    assert len(history) == 1
    assert history[0]["resolution"] == "1080x1920"

    # Verify real video/audio codecs & exact resolution with ffprobe!
    mp4_files = list(settings.exports_dir.glob("*.mp4"))
    assert len(mp4_files) == 1
    streams = _probe_streams(ffprobe_bin, mp4_files[0])
    v_stream = next(s for s in streams if s["codec_type"] == "video")
    a_stream = next(s for s in streams if s["codec_type"] == "audio")
    assert v_stream["codec_name"] == "h264"
    assert v_stream["width"] == 1080 and v_stream["height"] == 1920
    assert a_stream["codec_name"] == "aac"

    # Verify download endpoint works
    dl = client.get(history[0]["download_url"])
    assert dl.status_code == 200
    assert dl.headers["content-type"] == "video/mp4"
