"""Phase 5 tests: timeline persistence, script captions & SRT export, audio upload immutability, and HyperFrames builder."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.database import init_db
from app.main import create_app
from app.services.style_service import seed_default_styles


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    storage = tmp_path / "storage"
    settings = Settings(storage_dir=storage)
    settings.ensure_storage_dirs()
    init_db(settings.db_path)
    seed_default_styles(settings.db_path)

    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app)


def test_voices_captions_srt_timeline_and_hyperframes(client: TestClient) -> None:
    voices = client.get("/api/edit/voices")
    assert voices.status_code == 200
    assert len(voices.json()) >= 5

    proj = client.post("/api/projects", json={"title": "Studio Edit Test", "aspect_ratio": "9:16"}).json()
    pid = proj["id"]
    client.post(f"/api/projects/{pid}/approve-style", json={"style_id": "cyberpunk"})
    client.post(
        f"/api/generate/projects/{pid}/plan-script",
        json={"idea": "how neon lights transform city nights", "num_scenes": 3},
    )

    # Generate instant captions from script scenes & verify SRT export format
    caps = client.post(f"/api/edit/projects/{pid}/captions/from-script")
    assert caps.status_code == 200
    assert len(caps.json()) >= 3

    srt = client.get(f"/api/edit/projects/{pid}/captions/srt")
    assert srt.status_code == 200
    assert "-->" in srt.text

    # Upload audio track safely as immutable original
    upload = client.post(
        f"/api/edit/projects/{pid}/audio/upload",
        data={"kind": "background_music"},
        files={"file": ("bg_beat.mp3", b"ID3-fake-mp3-bytes-for-test", "audio/mpeg")},
    )
    assert upload.status_code == 201
    music_id = upload.json()["id"]

    # Save timeline settings with music, transition, and animated text
    saved = client.put(
        f"/api/edit/projects/{pid}/timeline",
        json={
            "target_resolution": "1080x1920",
            "transition_type": "wipeleft",
            "transition_duration": 0.5,
            "animated_title": "Midnight Glow",
            "lower_third_text": "Cyberpunk Cut",
            "music_asset_id": music_id,
            "music_volume": 0.22,
            "caption_enabled": True,
        },
    )
    assert saved.status_code == 200
    tl = saved.json()
    assert tl["transition_type"] == "wipeleft"
    assert tl["music_asset_id"] == music_id

    # Build real HyperFrames HTML/CSS composition using the approved style palette
    hf = client.post(f"/api/edit/projects/{pid}/hyperframes")
    assert hf.status_code == 200
    hf_data = hf.json()
    html_path = Path(hf_data["html_path"])
    assert html_path.is_file()
    content = html_path.read_text(encoding="utf-8")
    assert "Midnight Glow" in content
    assert "#00f0ff" in content.lower()
