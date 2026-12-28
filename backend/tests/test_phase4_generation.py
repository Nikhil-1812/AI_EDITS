"""Phase 4 tests: Text-to-Image (immutable originals), Script-to-Video, scene CRUD, approval gate, and batch generation."""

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


def test_text_to_image_saves_immutable_originals(client: TestClient) -> None:
    r1 = client.post(
        "/api/generate/text-to-image",
        json={"prompt": "a cyberpunk street vendor", "style_id": "cyberpunk", "aspect_ratio": "9:16"},
    )
    r2 = client.post(
        "/api/generate/text-to-image",
        json={"prompt": "a cyberpunk street vendor", "style_id": "cyberpunk", "aspect_ratio": "9:16"},
    )
    assert r1.status_code == 201 and r2.status_code == 201
    a1, a2 = r1.json(), r2.json()
    assert a1["is_immutable"] is True
    assert a1["storage_zone"] == "originals"
    assert a1["id"] != a2["id"]  # Never overwrites previous take!

    img = client.get(a1["file_url"])
    assert img.status_code == 200
    assert img.content[:8] == b"\x89PNG\r\n\x1a\n"

    gallery = client.get("/api/generate/gallery").json()
    assert len(gallery) == 2


def test_script_plan_scene_video_gate_and_batch_generation(client: TestClient) -> None:
    proj = client.post(
        "/api/projects",
        json={"title": "Neon Coffee Reel", "aspect_ratio": "9:16"},
    ).json()
    pid = proj["id"]

    # Script-to-video scene planner works offline
    planned = client.post(
        f"/api/generate/projects/{pid}/plan-script",
        json={"idea": "how midnight espresso sparks creativity", "num_scenes": 3, "llm_provider": "mock"},
    )
    assert planned.status_code == 200
    ws = planned.json()
    assert len(ws["scenes"]) == 3
    first_scene_id = ws["scenes"][0]["id"]

    # Unapproved project MUST block scene video & batch generation with HTTP 409
    assert (
        client.post(
            f"/api/generate/projects/{pid}/scenes/{first_scene_id}/video",
            json={"video_provider": "motion_fallback"},
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/generate/projects/{pid}/generate-all",
            json={"image_provider": "mock", "video_provider": "motion_fallback"},
        ).status_code
        == 409
    )

    # Approve style -> unlocks scene video & batch generation!
    assert (
        client.post(f"/api/projects/{pid}/approve-style", json={"style_id": "cinematic"}).status_code
        == 200
    )
    batch = client.post(
        f"/api/generate/projects/{pid}/generate-all",
        json={"image_provider": "mock", "video_provider": "motion_fallback"},
    )
    assert batch.status_code == 200
    done_scenes = batch.json()["scenes"]
    assert all(s["status"] == "video_ready" for s in done_scenes)
    assert all(s["image_url"] and s["video_url"] for s in done_scenes)

    clip_resp = client.get(done_scenes[0]["video_url"])
    assert clip_resp.status_code == 200
    assert clip_resp.headers["content-type"] == "image/gif"


def test_unconfigured_llm_and_video_cloud_adapters_return_400(client: TestClient) -> None:
    proj = client.post("/api/projects", json={"title": "Cloud Test"}).json()
    pid = proj["id"]
    client.post(f"/api/projects/{pid}/approve-style", json={"style_id": "anime"})

    llm_err = client.post(
        f"/api/generate/projects/{pid}/plan-script",
        json={"idea": "future city", "llm_provider": "gemini"},
    )
    assert llm_err.status_code == 400
    assert "GEMINI_API_KEY" in llm_err.json()["detail"]

    scn = client.post(
        f"/api/generate/projects/{pid}/scenes",
        json={"title": "Hook", "visual_prompt": "skyline at dawn", "duration_seconds": 3.0},
    ).json()
    vid_err = client.post(
        f"/api/generate/projects/{pid}/scenes/{scn['id']}/video",
        json={"video_provider": "runway"},
    )
    assert vid_err.status_code == 400
    assert "RUNWAY_API_KEY" in vid_err.json()["detail"]
