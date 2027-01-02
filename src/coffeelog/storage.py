"""App data directory resolution and local media (photo, logo, and icon) storage helpers."""

from __future__ import annotations

import os
import shutil
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Protocol, runtime_checkable

APP_DIR_NAME = "CoffeeLog"
DB_FILENAME = "coffeelog.db"
PHOTOS_DIR_NAME = "photos"
LOGOS_DIR_NAME = "logos"
PREP_ICONS_DIR_NAME = "prep_icons"
MEDIA_DIR_NAMES: frozenset[str] = frozenset({PHOTOS_DIR_NAME, LOGOS_DIR_NAME, PREP_ICONS_DIR_NAME})
ALLOWED_PHOTO_EXTENSIONS: frozenset[str] = frozenset(
    {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".gif"}
)


def _validate_media_id(item_id: str, *, field_label: str, storage_label: str) -> str:
    cleaned_id = (item_id or "").strip()
    if not cleaned_id or "/" in cleaned_id or "\\" in cleaned_id or ".." in cleaned_id:
        raise ValueError(f"Invalid {field_label} for {storage_label} storage: {item_id!r}")
    return cleaned_id


def validate_tasting_id(tasting_id: str) -> str:
    """Validate and normalize a tasting identifier for photo keys and filenames."""
    return _validate_media_id(tasting_id, field_label="tasting_id", storage_label="photo")


def validate_roaster_id(roaster_id: str) -> str:
    """Validate and normalize a roaster identifier for logo keys and filenames."""
    return _validate_media_id(roaster_id, field_label="roaster_id", storage_label="logo")


def validate_preparation_id(preparation_id: str) -> str:
    """Validate and normalize a preparation identifier for custom icon keys and filenames."""
    return _validate_media_id(
        preparation_id, field_label="preparation_id", storage_label="preparation icon"
    )


def validate_photo_extension(filename_or_path: Path | str) -> str:
    """Validate and return a lowercase image file extension."""
    ext = Path(filename_or_path).suffix.lower() or ".jpg"
    if ext not in ALLOWED_PHOTO_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_PHOTO_EXTENSIONS))
        raise ValueError(f"Unsupported photo extension {ext!r}. Allowed: {allowed}")
    return ext


def is_safe_photo_rel_path(rel_path: str | None) -> bool:
    """Return whether a relative media path stays safely under an allowed media directory."""
    if not rel_path or not rel_path.strip():
        return False
    candidate = Path(rel_path)
    if candidate.is_absolute():
        return False
    if ".." in candidate.parts:
        return False
    return len(candidate.parts) == 2 and candidate.parts[0] in MEDIA_DIR_NAMES


def resolve_app_data_dir(override: Path | str | None = None) -> Path:
    """Resolve the writable app data directory for desktop and mobile runtimes."""
    if override is not None:
        return Path(override).expanduser().resolve()

    flet_storage = os.environ.get("FLET_APP_STORAGE_DATA")
    if flet_storage and flet_storage.strip():
        return Path(flet_storage).expanduser().resolve()

    if sys.platform == "darwin":
        return (Path.home() / "Library" / "Application Support" / APP_DIR_NAME).resolve()
    if os.name == "nt":
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return (base / APP_DIR_NAME).resolve()

    xdg_data = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg_data) if xdg_data else Path.home() / ".local" / "share"
    return (base / APP_DIR_NAME).resolve()


@runtime_checkable
class PhotoStorage(Protocol):
    """Media storage contract implemented by native filesystem and static-web stores."""

    def save_photo(self, source_path: Path | str, tasting_id: str) -> str: ...
    def save_photo_bytes(self, data: bytes, filename: str, tasting_id: str) -> str: ...
    def save_logo(self, source_path: Path | str, roaster_id: str) -> str: ...
    def save_logo_bytes(self, data: bytes, filename: str, roaster_id: str) -> str: ...
    def save_prep_icon(self, source_path: Path | str, preparation_id: str) -> str: ...
    def save_prep_icon_bytes(self, data: bytes, filename: str, preparation_id: str) -> str: ...
    def read_photo_bytes(self, rel_path: str | None) -> bytes | None: ...
    def resolve_photo_path(self, rel_path: str | None) -> Path | None: ...
    def delete_photo(self, rel_path: str | None) -> bool: ...
    def cleanup_photos(self, rel_paths: Iterable[str | None]) -> int: ...
    async def persist_photo(self, rel_path: str, data: bytes) -> None: ...
    async def remove_persisted_photos(self, rel_paths: Iterable[str | None]) -> None: ...


class AppStorage:
    """Manages local SQLite path and app-owned tasting photos, logos, and prep icons."""

    def __init__(self, root_dir: Path | str | None = None) -> None:
        self.root_dir = resolve_app_data_dir(root_dir)

    @property
    def db_path(self) -> Path:
        return self.root_dir / DB_FILENAME

    @property
    def photos_dir(self) -> Path:
        return self.root_dir / PHOTOS_DIR_NAME

    @property
    def logos_dir(self) -> Path:
        return self.root_dir / LOGOS_DIR_NAME

    @property
    def prep_icons_dir(self) -> Path:
        return self.root_dir / PREP_ICONS_DIR_NAME

    def ensure_dirs(self) -> None:
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self.photos_dir.mkdir(parents=True, exist_ok=True)
        self.logos_dir.mkdir(parents=True, exist_ok=True)
        self.prep_icons_dir.mkdir(parents=True, exist_ok=True)

    def _save_file(self, source_path: Path | str, dir_name: str, cleaned_id: str) -> str:
        src = Path(source_path).expanduser()
        if not src.is_file():
            raise FileNotFoundError(f"Photo file not found: {src}")

        ext = validate_photo_extension(src)

        self.ensure_dirs()
        rel_path = f"{dir_name}/{cleaned_id}{ext}"
        dest = self.root_dir / rel_path
        if src.resolve() != dest.resolve():
            shutil.copy2(src, dest)
        return rel_path

    def _save_bytes(self, data: bytes, filename: str, dir_name: str, cleaned_id: str) -> str:
        if not data:
            raise ValueError("Selected photo is empty.")

        ext = validate_photo_extension(filename)

        self.ensure_dirs()
        rel_path = f"{dir_name}/{cleaned_id}{ext}"
        dest = self.root_dir / rel_path
        dest.write_bytes(data)
        return rel_path

    def save_photo(self, source_path: Path | str, tasting_id: str) -> str:
        """Copy an image file into photos/<tasting-id>.<ext> and return its relative path."""
        src = Path(source_path).expanduser()
        if not src.is_file():
            raise FileNotFoundError(f"Photo file not found: {src}")
        cleaned_id = validate_tasting_id(tasting_id)
        return self._save_file(src, PHOTOS_DIR_NAME, cleaned_id)

    def save_photo_bytes(self, data: bytes, filename: str, tasting_id: str) -> str:
        """Write raw image bytes into photos/<tasting-id>.<ext> and return its relative path."""
        if not data:
            raise ValueError("Selected photo is empty.")
        cleaned_id = validate_tasting_id(tasting_id)
        return self._save_bytes(data, filename, PHOTOS_DIR_NAME, cleaned_id)

    def save_logo(self, source_path: Path | str, roaster_id: str) -> str:
        """Copy a roaster logo into logos/<roaster-id>.<ext> and return its relative path."""
        src = Path(source_path).expanduser()
        if not src.is_file():
            raise FileNotFoundError(f"Photo file not found: {src}")
        cleaned_id = validate_roaster_id(roaster_id)
        return self._save_file(src, LOGOS_DIR_NAME, cleaned_id)

    def save_logo_bytes(self, data: bytes, filename: str, roaster_id: str) -> str:
        """Write raw logo bytes into logos/<roaster-id>.<ext> and return its relative path."""
        if not data:
            raise ValueError("Selected photo is empty.")
        cleaned_id = validate_roaster_id(roaster_id)
        return self._save_bytes(data, filename, LOGOS_DIR_NAME, cleaned_id)

    def save_prep_icon(self, source_path: Path | str, preparation_id: str) -> str:
        """Copy a custom prep icon into prep_icons/<preparation-id>.<ext>."""
        src = Path(source_path).expanduser()
        if not src.is_file():
            raise FileNotFoundError(f"Photo file not found: {src}")
        cleaned_id = validate_preparation_id(preparation_id)
        return self._save_file(src, PREP_ICONS_DIR_NAME, cleaned_id)

    def save_prep_icon_bytes(self, data: bytes, filename: str, preparation_id: str) -> str:
        """Write raw custom prep icon bytes into prep_icons/<preparation-id>.<ext>."""
        if not data:
            raise ValueError("Selected photo is empty.")
        cleaned_id = validate_preparation_id(preparation_id)
        return self._save_bytes(data, filename, PREP_ICONS_DIR_NAME, cleaned_id)

    def read_photo_bytes(self, rel_path: str | None) -> bytes | None:
        """Read stored media bytes from disk if the relative path exists."""
        path = self.resolve_photo_path(rel_path)
        if path is None or not path.is_file():
            return None
        return path.read_bytes()

    def resolve_photo_path(self, rel_path: str | None) -> Path | None:
        """Safely resolve a stored relative media path under root_dir."""
        if not is_safe_photo_rel_path(rel_path) or rel_path is None:
            return None

        candidate = Path(rel_path)
        resolved_root = self.root_dir.resolve()
        resolved = (resolved_root / candidate).resolve()
        try:
            resolved.relative_to(resolved_root)
        except ValueError:
            return None
        return resolved

    def delete_photo(self, rel_path: str | None) -> bool:
        """Remove a stored media file if present; return True if a file was deleted."""
        path = self.resolve_photo_path(rel_path)
        if path is None or not path.is_file():
            return False
        path.unlink()
        return True

    def cleanup_photos(self, rel_paths: Iterable[str | None]) -> int:
        """Delete multiple stored media files and return how many were removed."""
        removed = 0
        for rel_path in rel_paths:
            if self.delete_photo(rel_path):
                removed += 1
        return removed

    async def persist_photo(self, rel_path: str, data: bytes) -> None:
        """No-op on native runtimes because media bytes are already saved to disk."""
        return None

    async def remove_persisted_photos(self, rel_paths: Iterable[str | None]) -> None:
        """No-op on native runtimes because files are removed synchronously."""
        return None
