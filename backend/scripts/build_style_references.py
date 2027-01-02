"""Generates looping H.264 MP4 motion preview clips for all styles in SQLite."""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.core.database import init_db
from app.services import style_reference_service, style_service


def main() -> None:
    settings = get_settings()
    settings.ensure_storage_dirs()
    init_db(settings.db_path)
    style_service.seed_default_styles(settings.db_path)

    styles_resp = style_service.list_styles(settings.db_path, settings=settings)
    print(f"Generating motion reference clips for {len(styles_resp.styles)} styles...")
    for idx, s in enumerate(styles_resp.styles, start=1):
        out = style_reference_service.generate_reference_mp4(
            settings,
            style_id=s.id,
            style_name=s.name,
            category=s.category,
            palette=s.palette,
            texture_hint=s.texture_hint,
            force=("--force" in sys.argv),
        )
        size_kb = out.stat().st_size / 1024
        print(f"  [{idx:02d}/{len(styles_resp.styles)}] {s.name:<16} -> {out.name} ({size_kb:.0f} KB)")
    print("Done!")


if __name__ == "__main__":
    main()
