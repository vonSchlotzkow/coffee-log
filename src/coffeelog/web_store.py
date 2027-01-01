"""Browser-persistent journal repository and photo storage for static Flet web builds."""

from __future__ import annotations

import asyncio
import base64
import binascii
import json
import sys
from collections.abc import Iterable
from dataclasses import asdict
from pathlib import Path
from typing import Any, Protocol

from coffeelog.models import (
    Coffee,
    FlavourSelection,
    TastingEntry,
    TastingWithCoffee,
    utc_now_iso,
)
from coffeelog.storage import (
    PHOTOS_DIR_NAME,
    is_safe_photo_rel_path,
    validate_photo_extension,
    validate_tasting_id,
)

WEB_SCHEMA_VERSION = 1
JOURNAL_STORAGE_KEY = "coffeelog.journal.v1"
PHOTO_STORAGE_PREFIX = "coffeelog.photo."
MAX_WEB_PHOTO_BYTES = 1_500_000


class SharedPreferencesLike(Protocol):
    """Minimal async key-value interface matching ``flet.SharedPreferences``."""

    async def get(self, key: str) -> Any: ...
    async def set(self, key: str, value: Any) -> bool: ...
    async def remove(self, key: str) -> bool: ...
    async def get_keys(self, key_prefix: str) -> list[str]: ...


def is_web_runtime(page: object | None = None) -> bool:
    """Return True when executing in Pyodide/WASM or a Flet web session."""
    return sys.platform == "emscripten" or bool(getattr(page, "web", False))


def _coffee_to_dict(coffee: Coffee) -> dict[str, Any]:
    return asdict(coffee)


def _coffee_from_dict(raw: Any) -> Coffee:
    if not isinstance(raw, dict):
        raise ValueError("Invalid coffee payload.")
    return Coffee(
        id=raw["id"],
        name=raw["name"],
        roaster=raw.get("roaster"),
        origin=raw.get("origin"),
        process=raw.get("process"),
        roast_level=raw.get("roast_level"),
        notes=raw.get("notes"),
        created_at=raw["created_at"],
        updated_at=raw["updated_at"],
    )


def _flavour_to_dict(flavour: FlavourSelection) -> dict[str, str]:
    return asdict(flavour)


def _flavour_from_dict(raw: Any) -> FlavourSelection:
    if not isinstance(raw, dict):
        raise ValueError("Invalid flavour selection payload.")
    return FlavourSelection(
        taxonomy_version=raw["taxonomy_version"],
        category_key=raw["category_key"],
        descriptor_key=raw["descriptor_key"],
        category_label=raw["category_label"],
        descriptor_label=raw["descriptor_label"],
    )


def _sorted_flavours(flavours: tuple[FlavourSelection, ...]) -> tuple[FlavourSelection, ...]:
    return tuple(
        sorted(
            flavours,
            key=lambda item: (item.category_label.casefold(), item.descriptor_label.casefold()),
        )
    )


def _tasting_to_dict(entry: TastingEntry) -> dict[str, Any]:
    return {
        "id": entry.id,
        "coffee_id": entry.coffee_id,
        "tasted_at": entry.tasted_at,
        "place_label": entry.place_label,
        "context_type": entry.context_type,
        "brew_method": entry.brew_method,
        "prep_notes": entry.prep_notes,
        "rating": entry.rating,
        "impressions": entry.impressions,
        "photo_rel_path": entry.photo_rel_path,
        "flavours": [_flavour_to_dict(item) for item in entry.flavours],
        "created_at": entry.created_at,
        "updated_at": entry.updated_at,
    }


def _tasting_from_dict(raw: Any) -> TastingEntry:
    if not isinstance(raw, dict):
        raise ValueError("Invalid tasting payload.")
    raw_flavours = raw.get("flavours", [])
    if not isinstance(raw_flavours, list):
        raise ValueError("Invalid tasting flavours payload.")
    flavours = _sorted_flavours(tuple(_flavour_from_dict(item) for item in raw_flavours))
    return TastingEntry(
        id=raw["id"],
        coffee_id=raw["coffee_id"],
        tasted_at=raw["tasted_at"],
        place_label=raw["place_label"],
        context_type=raw["context_type"],
        brew_method=raw.get("brew_method"),
        prep_notes=raw.get("prep_notes"),
        rating=raw["rating"],
        impressions=raw.get("impressions"),
        photo_rel_path=raw.get("photo_rel_path"),
        flavours=flavours,
        created_at=raw["created_at"],
        updated_at=raw["updated_at"],
    )


class WebJournalRepository:
    """In-memory journal repository synchronized to browser ``SharedPreferences``."""

    def __init__(
        self,
        prefs: SharedPreferencesLike,
        *,
        storage_key: str = JOURNAL_STORAGE_KEY,
    ) -> None:
        self._prefs = prefs
        self._storage_key = storage_key
        self._lock = asyncio.Lock()
        self._coffees: dict[str, Coffee] = {}
        self._tastings: dict[str, TastingEntry] = {}

    async def load(self) -> bool:
        """Hydrate coffees and tastings from browser storage.

        Returns ``True`` on clean load (including empty first visit) and
        ``False`` if stored data was corrupt or incompatible and was reset
        in memory.
        """
        self._coffees.clear()
        self._tastings.clear()
        try:
            raw_payload = await self._prefs.get(self._storage_key)
        except Exception:
            return False

        if raw_payload is None or (isinstance(raw_payload, str) and not raw_payload.strip()):
            return True
        if not isinstance(raw_payload, str):
            return False

        try:
            parsed = json.loads(raw_payload)
            if not isinstance(parsed, dict):
                raise ValueError("Root journal payload must be a JSON object.")
            if parsed.get("schema_version") != WEB_SCHEMA_VERSION:
                raise ValueError(
                    f"Unsupported journal schema_version: {parsed.get('schema_version')!r}"
                )

            raw_coffees = parsed.get("coffees")
            raw_tastings = parsed.get("tastings")
            if not isinstance(raw_coffees, list) or not isinstance(raw_tastings, list):
                raise ValueError("Journal coffees and tastings must be lists.")

            coffees: dict[str, Coffee] = {}
            for item in raw_coffees:
                coffee = _coffee_from_dict(item)
                coffees[coffee.id] = coffee

            tastings: dict[str, TastingEntry] = {}
            for item in raw_tastings:
                tasting = _tasting_from_dict(item)
                if tasting.coffee_id not in coffees:
                    raise ValueError(
                        f"Orphan tasting references missing coffee: {tasting.coffee_id}"
                    )
                tastings[tasting.id] = tasting
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            self._coffees.clear()
            self._tastings.clear()
            return False

        self._coffees = coffees
        self._tastings = tastings
        return True

    def referenced_photo_paths(self) -> list[str]:
        """Return all non-empty photo relative paths currently referenced by tastings."""
        return [entry.photo_rel_path for entry in self._tastings.values() if entry.photo_rel_path]

    async def persist(self) -> None:
        """Persist the full journal snapshot to browser storage under a lock."""
        async with self._lock:
            payload = json.dumps(
                {
                    "schema_version": WEB_SCHEMA_VERSION,
                    "coffees": [_coffee_to_dict(c) for c in self._coffees.values()],
                    "tastings": [_tasting_to_dict(t) for t in self._tastings.values()],
                },
                separators=(",", ":"),
            )
            try:
                ok = await self._prefs.set(self._storage_key, payload)
            except Exception as exc:
                raise OSError(f"Could not save journal to browser storage: {exc}") from exc
            if ok is False:
                raise OSError("Browser storage rejected saving the journal payload.")

    # ------------------------------------------------------------------
    # Coffee CRUD
    # ------------------------------------------------------------------

    def create_coffee(self, coffee: Coffee) -> Coffee:
        if coffee.id in self._coffees:
            raise ValueError(f"Coffee already exists: {coffee.id}")
        self._coffees[coffee.id] = coffee
        return coffee

    def get_coffee(self, coffee_id: str) -> Coffee | None:
        return self._coffees.get(coffee_id)

    def list_coffees(self) -> list[Coffee]:
        ordered = sorted(self._coffees.values(), key=lambda c: c.created_at, reverse=True)
        ordered.sort(key=lambda c: c.name.casefold())
        return ordered

    def list_coffees_with_counts(self) -> list[tuple[Coffee, int]]:
        counts: dict[str, int] = {}
        for tasting in self._tastings.values():
            counts[tasting.coffee_id] = counts.get(tasting.coffee_id, 0) + 1
        return [(coffee, counts.get(coffee.id, 0)) for coffee in self.list_coffees()]

    def update_coffee(self, coffee: Coffee) -> Coffee:
        if coffee.id not in self._coffees:
            raise KeyError(f"Coffee not found: {coffee.id}")
        coffee.updated_at = utc_now_iso()
        self._coffees[coffee.id] = coffee
        return coffee

    def delete_coffee(self, coffee_id: str) -> list[str]:
        removed_photos: list[str] = []
        tasting_ids_to_remove = [
            tid for tid, entry in self._tastings.items() if entry.coffee_id == coffee_id
        ]
        for tid in tasting_ids_to_remove:
            removed_entry = self._tastings.pop(tid)
            if removed_entry.photo_rel_path:
                removed_photos.append(removed_entry.photo_rel_path)
        self._coffees.pop(coffee_id, None)
        return removed_photos

    # ------------------------------------------------------------------
    # Tasting entry CRUD
    # ------------------------------------------------------------------

    def create_tasting(self, entry: TastingEntry) -> TastingEntry:
        if entry.coffee_id not in self._coffees:
            raise ValueError(f"Referenced coffee does not exist: {entry.coffee_id}")
        if entry.id in self._tastings:
            raise ValueError(f"Tasting entry already exists: {entry.id}")
        entry.flavours = _sorted_flavours(entry.flavours)
        self._tastings[entry.id] = entry
        return entry

    def get_tasting(self, tasting_id: str) -> TastingEntry | None:
        return self._tastings.get(tasting_id)

    def list_tastings_for_coffee(self, coffee_id: str) -> list[TastingEntry]:
        entries = [entry for entry in self._tastings.values() if entry.coffee_id == coffee_id]
        entries.sort(key=lambda e: (e.tasted_at, e.created_at), reverse=True)
        return entries

    def list_recent_tastings(self, limit: int | None = None) -> list[TastingWithCoffee]:
        entries = sorted(
            self._tastings.values(),
            key=lambda e: (e.tasted_at, e.created_at),
            reverse=True,
        )
        if limit is not None:
            entries = entries[:limit]
        results: list[TastingWithCoffee] = []
        for entry in entries:
            coffee = self._coffees.get(entry.coffee_id)
            if coffee is None:
                continue
            results.append(
                TastingWithCoffee(
                    tasting=entry,
                    coffee_name=coffee.name,
                    coffee_roaster=coffee.roaster,
                )
            )
        return results

    def update_tasting(self, entry: TastingEntry) -> tuple[TastingEntry, str | None]:
        existing = self._tastings.get(entry.id)
        if existing is None:
            raise KeyError(f"Tasting entry not found: {entry.id}")
        if entry.coffee_id not in self._coffees:
            raise ValueError(f"Referenced coffee does not exist: {entry.coffee_id}")
        old_photo = existing.photo_rel_path
        entry.flavours = _sorted_flavours(entry.flavours)
        entry.updated_at = utc_now_iso()
        self._tastings[entry.id] = entry
        removed_photo = old_photo if old_photo and old_photo != entry.photo_rel_path else None
        return entry, removed_photo

    def delete_tasting(self, tasting_id: str) -> str | None:
        existing = self._tastings.pop(tasting_id, None)
        if existing is None:
            return None
        return existing.photo_rel_path

    def list_place_labels(self) -> list[str]:
        seen: dict[str, str] = {}
        for entry in self._tastings.values():
            seen.setdefault(entry.place_label, entry.place_label)
        return sorted(seen.values(), key=str.casefold)


class WebPhotoStorage:
    """Bytes-backed photo storage persisted per-photo in browser ``SharedPreferences``."""

    def __init__(
        self,
        prefs: SharedPreferencesLike,
        *,
        key_prefix: str = PHOTO_STORAGE_PREFIX,
        max_photo_bytes: int = MAX_WEB_PHOTO_BYTES,
    ) -> None:
        self._prefs = prefs
        self._key_prefix = key_prefix
        self.max_photo_bytes = max_photo_bytes
        self._photos: dict[str, bytes] = {}

    def _storage_key(self, rel_path: str) -> str:
        return f"{self._key_prefix}{rel_path}"

    def validate_photo_size(self, data: bytes) -> None:
        if not data:
            raise ValueError("Selected photo is empty.")
        if len(data) > self.max_photo_bytes:
            limit_mb = self.max_photo_bytes / 1_000_000
            raise ValueError(
                f"Photo is too large for browser storage ({len(data):,} bytes). "
                f"Please choose an image under {limit_mb:.1f} MB."
            )

    async def load(self, referenced_rel_paths: Iterable[str | None] | None = None) -> None:
        """Hydrate persisted photos from browser storage into memory."""
        self._photos.clear()
        rel_paths: list[str] = []
        if referenced_rel_paths is not None:
            rel_paths = [
                path for path in referenced_rel_paths if path and is_safe_photo_rel_path(path)
            ]
        else:
            try:
                keys = await self._prefs.get_keys(self._key_prefix)
            except Exception:
                return
            for key in keys:
                if isinstance(key, str) and key.startswith(self._key_prefix):
                    rel = key[len(self._key_prefix) :]
                    if is_safe_photo_rel_path(rel):
                        rel_paths.append(rel)

        for rel in rel_paths:
            try:
                encoded = await self._prefs.get(self._storage_key(rel))
            except Exception:
                continue
            if not isinstance(encoded, str) or not encoded:
                continue
            try:
                self._photos[rel] = base64.b64decode(encoded.encode("ascii"), validate=True)
            except (ValueError, binascii.Error):
                continue

    def save_photo(self, source_path: Path | str, tasting_id: str) -> str:
        src = Path(source_path).expanduser()
        if not src.is_file():
            raise FileNotFoundError(f"Photo file not found: {src}")
        return self.save_photo_bytes(src.read_bytes(), src.name, tasting_id)

    def save_photo_bytes(self, data: bytes, filename: str, tasting_id: str) -> str:
        cleaned_id = validate_tasting_id(tasting_id)
        ext = validate_photo_extension(filename)
        self.validate_photo_size(data)
        rel_path = f"{PHOTOS_DIR_NAME}/{cleaned_id}{ext}"
        self._photos[rel_path] = bytes(data)
        return rel_path

    def read_photo_bytes(self, rel_path: str | None) -> bytes | None:
        if not is_safe_photo_rel_path(rel_path) or rel_path is None:
            return None
        return self._photos.get(rel_path)

    def resolve_photo_path(self, rel_path: str | None) -> Path | None:
        return None

    def delete_photo(self, rel_path: str | None) -> bool:
        if not is_safe_photo_rel_path(rel_path) or rel_path is None:
            return False
        return self._photos.pop(rel_path, None) is not None

    def cleanup_photos(self, rel_paths: Iterable[str | None]) -> int:
        removed = 0
        for rel_path in rel_paths:
            if self.delete_photo(rel_path):
                removed += 1
        return removed

    async def persist_photo(self, rel_path: str, data: bytes) -> None:
        if not is_safe_photo_rel_path(rel_path):
            raise ValueError(f"Invalid photo path: {rel_path!r}")
        self.validate_photo_size(data)
        encoded = base64.b64encode(data).decode("ascii")
        try:
            ok = await self._prefs.set(self._storage_key(rel_path), encoded)
        except Exception as exc:
            self._photos.pop(rel_path, None)
            raise OSError(
                "Could not save photo in browser storage (storage quota may be exceeded). "
                "Try a smaller image or remove older photos."
            ) from exc
        if ok is False:
            self._photos.pop(rel_path, None)
            raise OSError(
                "Browser storage rejected saving this photo. "
                "Try a smaller image or remove older photos."
            )
        self._photos[rel_path] = bytes(data)

    async def remove_persisted_photos(self, rel_paths: Iterable[str | None]) -> None:
        for rel_path in rel_paths:
            if not is_safe_photo_rel_path(rel_path) or rel_path is None:
                continue
            self._photos.pop(rel_path, None)
            try:
                await self._prefs.remove(self._storage_key(rel_path))
            except Exception:
                continue
