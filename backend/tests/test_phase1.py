"""Phase 1 automated tests: config, SQLite schema, immutable storage, and /api/health."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.core.database import CORE_TABLES, get_connection, get_table_counts, init_db
from app.core.file_store import FileStore, compute_sha256, sanitize_filename
from app.main import create_app


@pytest.fixture()
def temp_settings(tmp_path: Path) -> Settings:
    storage = tmp_path / "storage"
    settings = Settings(
        storage_dir=storage,
        gemini_api_key="super-secret-test-key-should-never-leak",
    )
    settings.ensure_storage_dirs()
    init_db(settings.db_path)
    return settings


def test_storage_dirs_created(temp_settings: Settings) -> None:
    assert temp_settings.originals_dir.is_dir()
    assert temp_settings.style_previews_dir.is_dir()
    assert temp_settings.working_dir.is_dir()
    assert temp_settings.exports_dir.is_dir()


def test_sqlite_schema_and_foreign_keys(temp_settings: Settings) -> None:
    # Calling init_db twice must be safe (idempotent)
    init_db(temp_settings.db_path)
    counts = get_table_counts(temp_settings.db_path)
    assert set(counts.keys()) == set(CORE_TABLES)
    assert all(v == 0 for v in counts.values())

    # Foreign key constraint should block a scene pointing to a missing project
    with get_connection(temp_settings.db_path) as conn:
        with pytest.raises(Exception):
            conn.execute(
                "INSERT INTO scenes (id, project_id, scene_order) VALUES ('s1', 'missing-project', 1)"
            )


def test_file_store_never_overwrites_originals(temp_settings: Settings) -> None:
    store = FileStore(temp_settings)

    first = store.save_original_bytes("hero.png", b"first-version-bytes")
    second = store.save_original_bytes("hero.png", b"second-version-bytes")

    assert first.path != second.path
    assert first.path.read_bytes() == b"first-version-bytes"
    assert second.path.read_bytes() == b"second-version-bytes"
    assert first.sha256 == compute_sha256(b"first-version-bytes")
    assert first.is_immutable is True

    # Guard must refuse modifying/deleting originals
    with pytest.raises(PermissionError):
        store.guard_can_modify(first.path)

    # Working files should be allowed to be modified/cleaned up
    work = store.save_working_bytes("temp.txt", b"temp")
    store.guard_can_modify(work.path)


def test_file_store_blocks_path_traversal(temp_settings: Settings) -> None:
    with pytest.raises(ValueError):
        sanitize_filename("../secret.env")

    store = FileStore(temp_settings)
    with pytest.raises(ValueError):
        store.save_original_bytes("../../evil.txt", b"bad")


def test_cache_reuses_existing_preview(temp_settings: Settings) -> None:
    store = FileStore(temp_settings)
    cached1 = store.save_cache_bytes("style_clay_cat", "preview.png", b"img-bytes")
    cached2 = store.save_cache_bytes("style_clay_cat", "preview.png", b"new-ignored-bytes")

    assert cached1.path == cached2.path
    assert cached2.path.read_bytes() == b"img-bytes"


def test_health_endpoint_ok_and_no_secret_leak(temp_settings: Settings) -> None:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: temp_settings

    client = TestClient(app)
    response = client.get("/api/health")
    assert response.status_code == 200

    body = response.json()
    assert body["status"] == "ok"
    assert body["database"]["ready"] is True
    assert set(body["database"]["table_counts"].keys()) == set(CORE_TABLES)

    # Mock image provider & motion fallback must work without any API key
    mock_img = next(p for p in body["providers"] if p["id"] == "mock" and p["kind"] == "image")
    assert mock_img["configured"] is True

    gemini_img = next(p for p in body["providers"] if p["id"] == "gemini" and p["kind"] == "image")
    assert gemini_img["configured"] is True

    # Ensure secret API key value is NEVER leaked in JSON
    assert "super-secret-test-key-should-never-leak" not in response.text
