"""SQLite database initialization and connection helpers."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS styles (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    prompt_template TEXT NOT NULL,
    negative_prompt TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'general',
    is_custom INTEGER NOT NULL DEFAULT 0,
    is_favorite INTEGER NOT NULL DEFAULT 0,
    palette_json TEXT NOT NULL DEFAULT '["#00d4ff","#ff5c1a","#0f172a"]',
    texture_hint TEXT NOT NULL DEFAULT 'clean',
    tags_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    prompt TEXT NOT NULL DEFAULT '',
    script TEXT NOT NULL DEFAULT '',
    aspect_ratio TEXT NOT NULL DEFAULT '9:16',
    selected_style_id TEXT,
    style_approved INTEGER NOT NULL DEFAULT 0,
    style_approved_at TEXT,
    status TEXT NOT NULL DEFAULT 'draft',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (selected_style_id) REFERENCES styles(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS assets (
    id TEXT PRIMARY KEY,
    project_id TEXT,
    asset_type TEXT NOT NULL,
    storage_zone TEXT NOT NULL CHECK (storage_zone IN ('originals', 'cache', 'working', 'exports')),
    file_path TEXT NOT NULL UNIQUE,
    original_filename TEXT NOT NULL,
    mime_type TEXT NOT NULL DEFAULT 'application/octet-stream',
    size_bytes INTEGER NOT NULL DEFAULT 0,
    sha256 TEXT NOT NULL,
    provider TEXT NOT NULL DEFAULT 'local',
    is_immutable INTEGER NOT NULL DEFAULT 0,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS style_previews (
    id TEXT PRIMARY KEY,
    cache_key TEXT NOT NULL UNIQUE,
    style_id TEXT NOT NULL,
    subject TEXT NOT NULL,
    provider TEXT NOT NULL,
    aspect_ratio TEXT NOT NULL DEFAULT '1:1',
    preview_type TEXT NOT NULL CHECK (preview_type IN ('image', 'animation')),
    asset_id TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (style_id) REFERENCES styles(id) ON DELETE CASCADE,
    FOREIGN KEY (asset_id) REFERENCES assets(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS scenes (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    scene_order INTEGER NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    narration_text TEXT NOT NULL DEFAULT '',
    visual_prompt TEXT NOT NULL DEFAULT '',
    duration_seconds REAL NOT NULL DEFAULT 4.0,
    image_asset_id TEXT,
    video_asset_id TEXT,
    audio_asset_id TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (image_asset_id) REFERENCES assets(id) ON DELETE SET NULL,
    FOREIGN KEY (video_asset_id) REFERENCES assets(id) ON DELETE SET NULL,
    FOREIGN KEY (audio_asset_id) REFERENCES assets(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    project_id TEXT,
    job_type TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('queued', 'running', 'completed', 'failed')),
    progress INTEGER NOT NULL DEFAULT 0,
    message TEXT NOT NULL DEFAULT '',
    error_detail TEXT,
    result_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS timelines (
    project_id TEXT PRIMARY KEY,
    target_resolution TEXT NOT NULL DEFAULT '1080x1920',
    transition_type TEXT NOT NULL DEFAULT 'fade',
    transition_duration REAL NOT NULL DEFAULT 0.4,
    animated_title TEXT NOT NULL DEFAULT '',
    lower_third_text TEXT NOT NULL DEFAULT '',
    caption_enabled INTEGER NOT NULL DEFAULT 1,
    caption_style TEXT NOT NULL DEFAULT 'bold_pop',
    music_asset_id TEXT,
    music_volume REAL NOT NULL DEFAULT 0.18,
    sfx_cues_json TEXT NOT NULL DEFAULT '[]',
    voice_name TEXT NOT NULL DEFAULT 'en-US-AndrewNeural',
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (music_asset_id) REFERENCES assets(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS captions (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    segment_order INTEGER NOT NULL,
    start_seconds REAL NOT NULL,
    end_seconds REAL NOT NULL,
    text TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'script',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_scenes_project_order ON scenes(project_id, scene_order);
CREATE INDEX IF NOT EXISTS idx_style_previews_lookup ON style_previews(style_id, subject);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
CREATE INDEX IF NOT EXISTS idx_captions_project_order ON captions(project_id, segment_order);
"""

CORE_TABLES = ("styles", "projects", "assets", "style_previews", "scenes", "jobs", "timelines", "captions")


def _migrate_styles_columns(conn: sqlite3.Connection) -> None:
    """Safely add Phase 2+ columns to existing SQLite databases."""
    rows = conn.execute("PRAGMA table_info(styles)").fetchall()
    existing = {row[1] for row in rows}
    migrations = (
        ("is_favorite", "INTEGER NOT NULL DEFAULT 0"),
        ("palette_json", "TEXT NOT NULL DEFAULT '[\"#00d4ff\",\"#ff5c1a\",\"#0f172a\"]'"),
        ("texture_hint", "TEXT NOT NULL DEFAULT 'clean'"),
        ("reference_video_asset_id", "TEXT"),
    )
    for col_name, col_def in migrations:
        if col_name not in existing:
            conn.execute(f"ALTER TABLE styles ADD COLUMN {col_name} {col_def}")


def init_db(db_path: Path) -> None:
    """Create the SQLite database file and all core tables (safe to run repeatedly)."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.executescript(SCHEMA_SQL)
        _migrate_styles_columns(conn)
        conn.commit()


@contextmanager
def get_connection(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection with dict-like rows and foreign keys enabled."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON;")
    try:
        yield conn
    finally:
        conn.close()


def get_table_counts(db_path: Path) -> dict[str, int]:
    """Return row counts for each core table (used by /api/health)."""
    counts: dict[str, int] = {}
    with get_connection(db_path) as conn:
        for table in CORE_TABLES:
            row = conn.execute(f"SELECT COUNT(*) AS total FROM {table}").fetchone()
            counts[table] = int(row["total"]) if row else 0
    return counts
