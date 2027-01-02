"""Phase 2 automated tests: 30 built-in styles, migration, custom style CRUD, remix, and prompt rendering."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.database import init_db
from app.main import create_app
from app.services.style_service import seed_default_styles

REQUIRED_30_STYLES = {
    "Claymation",
    "Anime",
    "Pixel Art",
    "Flat Vector",
    "Comic Book",
    "3D Animation",
    "Cartoon",
    "Retro Low-Poly",
    "Storybook",
    "Toy Bricks",
    "Watercolor",
    "Oil Painting",
    "Pencil Sketch",
    "Paper Cutout",
    "Cyberpunk",
    "Photorealistic",
    "Cinematic",
    "Film Noir",
    "Stop Motion",
    "Manga",
    "Gothic",
    "Steampunk",
    "Vaporwave",
    "Synthwave",
    "Isometric",
    "Minimalist",
    "Surrealism",
    "Fantasy",
    "Documentary",
    "Vintage Film",
}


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


def test_phase1_to_phase2_migration_is_safe(tmp_path: Path) -> None:
    db_path = tmp_path / "old_phase1.db"
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(
            """
            CREATE TABLE styles (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                description TEXT NOT NULL DEFAULT '',
                prompt_template TEXT NOT NULL,
                negative_prompt TEXT NOT NULL DEFAULT '',
                category TEXT NOT NULL DEFAULT 'general',
                is_custom INTEGER NOT NULL DEFAULT 0,
                tags_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        conn.commit()

    # Upgrading must add new columns cleanly and allow seeding all 30 styles
    init_db(db_path)
    inserted = seed_default_styles(db_path)
    assert inserted == 30
    # Second seed must be idempotent (0 inserted)
    assert seed_default_styles(db_path) == 0


def test_all_30_required_styles_seeded(client: TestClient) -> None:
    resp = client.get("/api/styles")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 30
    assert data["builtin_count"] == 30
    assert data["custom_count"] == 0
    names = {s["name"] for s in data["styles"]}
    assert REQUIRED_30_STYLES.issubset(names)


def test_search_category_and_favorites_filters(client: TestClient) -> None:
    # Search
    resp = client.get("/api/styles?search=noir")
    assert resp.status_code == 200
    assert [s["name"] for s in resp.json()["styles"]] == ["Film Noir"]

    # Categories
    cats = client.get("/api/styles/categories")
    assert cats.status_code == 200
    assert sum(c["count"] for c in cats.json()) == 30

    # Favorite a built-in style
    fav = client.patch("/api/styles/cyberpunk/favorite")
    assert fav.status_code == 200
    assert fav.json()["is_favorite"] is True

    fav_list = client.get("/api/styles?favorites=true").json()
    assert fav_list["favorite_count"] == 1
    assert [s["id"] for s in fav_list["styles"]] == ["cyberpunk"]


def test_custom_style_full_crud_and_conflict(client: TestClient) -> None:
    payload = {
        "name": "Neon Origami",
        "description": "Glowing folded paper sculptures under midnight light.",
        "prompt_template": "folded glowing neon paper sculpture, crisp edges",  # omits {subject} intentionally
        "negative_prompt": "blurry, muddy",
        "category": "custom",
        "palette": ["#00f0ff", "#ff5c1a", "#0a0a0d"],
        "texture_hint": "paper",
        "tags": ["origami", "neon", "paper"],
    }
    created = client.post("/api/styles", json=payload)
    assert created.status_code == 201
    style = created.json()
    assert style["is_custom"] is True
    assert "{subject}" in style["prompt_template"]
    style_id = style["id"]

    # Duplicate name must return 409 Conflict (case-insensitive)
    dup = client.post("/api/styles", json={**payload, "name": "neon origami"})
    assert dup.status_code == 409

    # Update custom style
    updated = client.put(
        f"/api/styles/{style_id}",
        json={"description": "Updated glow paper description", "palette": ["#00d4ff", "#ffe066", "#111111"]},
    )
    assert updated.status_code == 200
    assert updated.json()["description"] == "Updated glow paper description"
    assert updated.json()["palette"][1] == "#ffe066"

    # Prompt preview injection
    rendered = client.post(f"/api/styles/{style_id}/preview-prompt", json={"subject": "a samurai cat"})
    assert rendered.status_code == 200
    assert "a samurai cat" in rendered.json()["rendered_prompt"]

    # Delete custom style
    deleted = client.delete(f"/api/styles/{style_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/styles/{style_id}").status_code == 404


def test_builtin_styles_protected_and_remixable(client: TestClient) -> None:
    # Editing built-in core fields must be blocked
    edit = client.put("/api/styles/anime", json={"name": "Hacked Anime"})
    assert edit.status_code == 403

    # Deleting built-in style must be blocked
    delete = client.delete("/api/styles/anime")
    assert delete.status_code == 403

    # Remixing (duplicating) built-in creates an editable custom copy
    remix = client.post("/api/styles/anime/duplicate")
    assert remix.status_code == 201
    remix_style = remix.json()
    assert remix_style["is_custom"] is True
    assert remix_style["name"] == "Anime Remix"

    # Second auto-remix must get unique name ("Anime Remix 2")
    remix2 = client.post("/api/styles/anime/duplicate")
    assert remix2.status_code == 201
    assert remix2.json()["name"] == "Anime Remix 2"


def test_style_reference_links_and_mp4_upload(client: TestClient) -> None:
    anime = client.get("/api/styles/anime").json()
    platforms = {r["platform"] for r in anime["reference_links"]}
    assert {"youtube", "pinterest", "instagram", "tiktok", "artstation", "behance"}.issubset(platforms)

    # Uploading a custom reference video clip attaches it immutably and enables streaming
    upload = client.post(
        "/api/styles/anime/reference-video",
        files={"file": ("anime_ref.mp4", b"\x00\x00\x00\x18ftypmp42fake", "video/mp4")},
    )
    assert upload.status_code == 200
    body = upload.json()
    assert body["has_reference_video"] is True
    assert body["reference_video_url"] == "/api/styles/anime/reference-video"

    stream = client.get("/api/styles/anime/reference-video")
    assert stream.status_code == 200
    assert stream.headers["content-type"] == "video/mp4"
