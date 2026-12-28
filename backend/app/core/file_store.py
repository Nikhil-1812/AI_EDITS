"""Safe file storage helper enforcing the 'never overwrite originals' rule."""

from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from app.core.config import Settings

StorageZone = Literal["originals", "cache", "working", "exports"]

_SAFE_NAME_RE = re.compile(r"[^a-zA-Z0-9._-]+")


@dataclass(frozen=True)
class StoredFile:
    """Metadata returned after saving a file into studio storage."""

    asset_id: str
    storage_zone: StorageZone
    path: Path
    original_filename: str
    size_bytes: int
    sha256: str
    is_immutable: bool


def sanitize_filename(filename: str) -> str:
    """Strip directory paths and unsafe characters from a filename."""
    if not filename or ".." in Path(filename).parts:
        raise ValueError("Invalid filename.")

    base = Path(filename).name.strip()
    if not base or base in {".", ".."}:
        raise ValueError("Invalid filename.")

    stem = _SAFE_NAME_RE.sub("_", Path(base).stem).strip("._-") or "file"
    suffix = _SAFE_NAME_RE.sub("", Path(base).suffix.lower())
    if suffix and not suffix.startswith("."):
        suffix = f".{suffix}"
    return f"{stem[:64]}{suffix[:12]}"


def compute_sha256(data: bytes) -> str:
    """Return the hex SHA-256 checksum for integrity verification."""
    return hashlib.sha256(data).hexdigest()


class FileStore:
    """Manages originals (immutable), cached previews, working files, and exports."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.settings.ensure_storage_dirs()

    def _zone_dir(self, zone: StorageZone) -> Path:
        mapping: dict[StorageZone, Path] = {
            "originals": self.settings.originals_dir,
            "cache": self.settings.style_previews_dir,
            "working": self.settings.working_dir,
            "exports": self.settings.exports_dir,
        }
        return mapping[zone].resolve()

    def _assert_inside_zone(self, target: Path, zone_dir: Path) -> None:
        resolved = target.resolve()
        if resolved != zone_dir and zone_dir not in resolved.parents:
            raise ValueError("Refused path outside designated storage folder.")

    def _write_unique(
        self,
        zone: StorageZone,
        filename: str,
        data: bytes,
        *,
        immutable: bool,
        prefix: str | None = None,
    ) -> StoredFile:
        safe_name = sanitize_filename(filename)
        asset_id = uuid.uuid4().hex
        unique_prefix = prefix or asset_id[:12]
        zone_dir = self._zone_dir(zone)
        zone_dir.mkdir(parents=True, exist_ok=True)

        target = zone_dir / f"{unique_prefix}_{safe_name}"
        self._assert_inside_zone(target, zone_dir)

        # Exclusive creation ('xb') guarantees we NEVER overwrite an existing file.
        with open(target, "xb") as fh:
            fh.write(data)

        return StoredFile(
            asset_id=asset_id,
            storage_zone=zone,
            path=target,
            original_filename=Path(filename).name,
            size_bytes=len(data),
            sha256=compute_sha256(data),
            is_immutable=immutable,
        )

    def save_original_bytes(self, filename: str, data: bytes) -> StoredFile:
        """Save an original image, video, upload, or voiceover without ever overwriting."""
        return self._write_unique("originals", filename, data, immutable=True)

    def save_cache_bytes(self, cache_key: str, filename: str, data: bytes) -> StoredFile:
        """Save a cached style preview; reuses existing file if already present."""
        safe_name = sanitize_filename(filename)
        safe_key = _SAFE_NAME_RE.sub("_", cache_key)[:40] or uuid.uuid4().hex[:12]
        zone_dir = self._zone_dir("cache")
        zone_dir.mkdir(parents=True, exist_ok=True)
        target = zone_dir / f"{safe_key}_{safe_name}"
        self._assert_inside_zone(target, zone_dir)

        if target.exists():
            existing = target.read_bytes()
            return StoredFile(
                asset_id=uuid.uuid4().hex,
                storage_zone="cache",
                path=target,
                original_filename=Path(filename).name,
                size_bytes=len(existing),
                sha256=compute_sha256(existing),
                is_immutable=False,
            )

        with open(target, "xb") as fh:
            fh.write(data)

        return StoredFile(
            asset_id=uuid.uuid4().hex,
            storage_zone="cache",
            path=target,
            original_filename=Path(filename).name,
            size_bytes=len(data),
            sha256=compute_sha256(data),
            is_immutable=False,
        )

    def save_working_bytes(self, filename: str, data: bytes) -> StoredFile:
        """Save an intermediate edited/resized file inside working storage."""
        return self._write_unique("working", filename, data, immutable=False)

    def save_export_bytes(self, filename: str, data: bytes) -> StoredFile:
        """Save a final rendered MP4 export inside exports storage."""
        return self._write_unique("exports", filename, data, immutable=False)

    def guard_can_modify(self, path: Path) -> None:
        """Raise PermissionError if any code attempts to modify or delete an original."""
        originals_dir = self._zone_dir("originals")
        resolved = path.resolve()
        if resolved == originals_dir or originals_dir in resolved.parents:
            raise PermissionError("Original media files are immutable and cannot be overwritten or deleted.")
