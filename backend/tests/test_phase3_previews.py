"""Phase 3 tests: preview generation, caching, regeneration, animated loops, cloud key guard, and approval gate."""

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


def test_single_preview_caching_and_regeneration(client: TestClient) -> None:
    payload = {
        "style_id": "cyberpunk",
        "subject": "a samurai cat on a rainy rooftop",
        "provider": "mock",
        "aspect_ratio": "1:1",
        "force_regenerate": False,
        "animate": False,
    }

    first = client.post("/api/previews/generate", json=payload)
    assert first.status_code == 200
    f_data = first.json()
    assert f_data["cache_hit"] is False
    assert f_data["preview_type"] == "image"

    # File endpoint must serve valid PNG bytes
    img_resp = client.get(f_data["file_url"])
    assert img_resp.status_code == 200
    assert img_resp.headers["content-type"] == "image/png"
    assert img_resp.content[:8] == b"\x89PNG\r\n\x1a\n"

    # Second identical call MUST hit cache and return exact same asset
    second = client.post("/api/previews/generate", json=payload)
    assert second.status_code == 200
    s_data = second.json()
    assert s_data["cache_hit"] is True
    assert s_data["asset_id"] == f_data["asset_id"]

    # Force regenerate MUST bypass cache and create a distinct new asset
    regen = client.post("/api/previews/generate", json={**payload, "force_regenerate": True})
    assert regen.status_code == 200
    r_data = regen.json()
    assert r_data["cache_hit"] is False
    assert r_data["asset_id"] != f_data["asset_id"]


def test_side_by_side_comparison_and_animated_preview(client: TestClient) -> None:
    comp = client.post(
        "/api/previews/compare",
        json={
            "style_ids": ["claymation", "anime", "film-noir"],
            "subject": "a cozy coffee shop at sunset",
            "provider": "mock",
            "aspect_ratio": "1:1",
            "animate": True,
        },
    )
    assert comp.status_code == 200
    data = comp.json()
    assert data["fresh_generations"] == 3
    assert data["cache_hits"] == 0
    assert len(data["previews"]) == 3

    # Each preview must serve a real looping animated GIF
    for item in data["previews"]:
        assert item["animation_url"] is not None
        gif_resp = client.get(item["animation_url"])
        assert gif_resp.status_code == 200
        assert gif_resp.headers["content-type"] == "image/gif"
        assert gif_resp.content[:6] in (b"GIF87a", b"GIF89a")

    # Re-comparing same subject/styles must hit cache for all 3!
    comp2 = client.post(
        "/api/previews/compare",
        json={
            "style_ids": ["claymation", "anime", "film-noir"],
            "subject": "a cozy coffee shop at sunset",
            "provider": "mock",
            "aspect_ratio": "1:1",
            "animate": True,
        },
    )
    assert comp2.status_code == 200
    assert comp2.json()["cache_hits"] == 3
    assert comp2.json()["fresh_generations"] == 0

    # Latest-by-style endpoint populates gallery badges
    latest = client.get("/api/previews/latest-by-style").json()
    assert "claymation" in latest
    assert "image_url" in latest["claymation"]
    assert "animation_url" in latest["claymation"]


def test_unconfigured_cloud_provider_returns_clear_400(client: TestClient) -> None:
    resp = client.post(
        "/api/previews/generate",
        json={
            "style_id": "anime",
            "subject": "mountain cabin",
            "provider": "cloudflare",
        },
    )
    assert resp.status_code == 400
    assert "CLOUDFLARE_ACCOUNT_ID" in resp.json()["detail"]


def test_strict_style_approval_gate(client: TestClient) -> None:
    proj_resp = client.post(
        "/api/projects",
        json={"title": "My First Short", "prompt": "A story about coffee", "aspect_ratio": "9:16"},
    )
    assert proj_resp.status_code == 201
    pid = proj_resp.json()["id"]
    assert proj_resp.json()["style_approved"] is False

    # Must BLOCK final video generation before approval
    blocked = client.post(f"/api/projects/{pid}/generate-final")
    assert blocked.status_code == 409

    # Selecting a style alone does NOT unlock generation
    selected = client.post(f"/api/projects/{pid}/select-style", json={"style_id": "anime"})
    assert selected.status_code == 200
    assert selected.json()["style_approved"] is False
    assert client.post(f"/api/projects/{pid}/generate-final").status_code == 409

    # Explicitly approving the style UNLOCKS generation
    approved = client.post(f"/api/projects/{pid}/approve-style", json={"style_id": "anime"})
    assert approved.status_code == 200
    assert approved.json()["style_approved"] is True
    assert approved.json()["selected_style_name"] == "Anime"

    unlocked = client.post(f"/api/projects/{pid}/generate-final")
    assert unlocked.status_code == 200
    assert unlocked.json()["allowed"] is True

    # Switching to a DIFFERENT style MUST re-lock approval until re-approved
    switched = client.post(f"/api/projects/{pid}/select-style", json={"style_id": "film-noir"})
    assert switched.status_code == 200
    assert switched.json()["style_approved"] is False
    assert client.post(f"/api/projects/{pid}/generate-final").status_code == 409
