"""Browser-persistent journal repository and media storage for static Flet web builds."""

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
    Origin,
    Preparation,
    Roaster,
    TastingEntry,
    TastingWithCoffee,
    utc_now_iso,
)
from coffeelog.storage import (
    LOGOS_DIR_NAME,
    PHOTOS_DIR_NAME,
    PREP_ICONS_DIR_NAME,
    is_safe_photo_rel_path,
    validate_photo_extension,
    validate_preparation_id,
    validate_roaster_id,
    validate_tasting_id,
)

WEB_SCHEMA_VERSION = 3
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


def _roaster_to_dict(roaster: Roaster) -> dict[str, Any]:
    return asdict(roaster)


def _roaster_from_dict(raw: Any) -> Roaster:
    if not isinstance(raw, dict):
        raise ValueError("Invalid roaster payload.")
    return Roaster(
        id=raw["id"],
        name=raw["name"],
        location=raw.get("location"),
        logo_rel_path=raw.get("logo_rel_path"),
        website=raw.get("website"),
        notes=raw.get("notes"),
        created_at=raw["created_at"],
        updated_at=raw["updated_at"],
    )


def _origin_to_dict(origin: Origin) -> dict[str, Any]:
    return asdict(origin)


def _origin_from_dict(raw: Any) -> Origin:
    if not isinstance(raw, dict):
        raise ValueError("Invalid origin payload.")
    return Origin(
        id=raw["id"],
        country=raw["country"],
        region=raw.get("region"),
        producer=raw.get("producer"),
        altitude=raw.get("altitude"),
        notes=raw.get("notes"),
        created_at=raw["created_at"],
        updated_at=raw["updated_at"],
    )


def _preparation_to_dict(preparation: Preparation) -> dict[str, Any]:
    return asdict(preparation)


def _preparation_from_dict(raw: Any) -> Preparation:
    if not isinstance(raw, dict):
        raise ValueError("Invalid preparation payload.")
    return Preparation(
        id=raw["id"],
        name=raw["name"],
        brew_method=raw["brew_method"],
        equipment=raw.get("equipment"),
        grinder=raw.get("grinder"),
        notes=raw.get("notes"),
        icon_key=raw.get("icon_key", "cafe"),
        icon_rel_path=raw.get("icon_rel_path"),
        created_at=raw["created_at"],
        updated_at=raw["updated_at"],
    )


def _coffee_to_dict(coffee: Coffee) -> dict[str, Any]:
    return {
        "id": coffee.id,
        "name": coffee.name,
        "roaster_id": coffee.roaster_id,
        "origin_ids": list(coffee.origin_ids),
        "process": coffee.process,
        "roast_level": coffee.roast_level,
        "notes": coffee.notes,
        "created_at": coffee.created_at,
        "updated_at": coffee.updated_at,
    }


def _coffee_from_dict(raw: Any) -> Coffee:
    if not isinstance(raw, dict):
        raise ValueError("Invalid coffee payload.")
    raw_origin_ids = raw.get("origin_ids", [])
    if not isinstance(raw_origin_ids, list) or not all(
        isinstance(oid, str) for oid in raw_origin_ids
    ):
        raise ValueError("Invalid coffee origin_ids payload.")
    return Coffee(
        id=raw["id"],
        name=raw["name"],
        roaster_id=raw.get("roaster_id"),
        origin_ids=tuple(raw_origin_ids),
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
        "preparation_id": entry.preparation_id,
        "brew_method": entry.brew_method,
        "serving_style": entry.serving_style,
        "temperature": entry.temperature,
        "milk": entry.milk,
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
        preparation_id=raw.get("preparation_id"),
        brew_method=raw.get("brew_method"),
        serving_style=raw.get("serving_style"),
        temperature=raw.get("temperature"),
        milk=raw.get("milk"),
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
        self._roasters: dict[str, Roaster] = {}
        self._origins: dict[str, Origin] = {}
        self._preparations: dict[str, Preparation] = {}
        self._coffees: dict[str, Coffee] = {}
        self._tastings: dict[str, TastingEntry] = {}
        self.migrated_from_v1: bool = False
        self.needs_migration_persist: bool = False

    def _clear_all(self) -> None:
        self._roasters.clear()
        self._origins.clear()
        self._preparations.clear()
        self._coffees.clear()
        self._tastings.clear()
        self.migrated_from_v1 = False
        self.needs_migration_persist = False

    async def load(self) -> bool:
        """Hydrate roasters, origins, preparations, coffees, and tastings from browser storage.

        Returns ``True`` on clean load (including empty first visit and automatic
        v1/v2 -> v3 migration) and ``False`` if stored data was corrupt or
        incompatible and was reset in memory.
        """
        self._clear_all()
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

            version = parsed.get("schema_version")
            if version == 1:
                roasters, origins, coffees, tastings = self._load_v1_payload(parsed)
                self._roasters = roasters
                self._origins = origins
                self._preparations = {}
                self._coffees = coffees
                self._tastings = tastings
                self.migrated_from_v1 = True
                self.needs_migration_persist = True
                return True

            if version not in (2, WEB_SCHEMA_VERSION):
                raise ValueError(f"Unsupported journal schema_version: {version!r}")

            raw_roasters = parsed.get("roasters", [])
            raw_origins = parsed.get("origins", [])
            raw_preparations = parsed.get("preparations", []) if version == 3 else []
            raw_coffees = parsed.get("coffees")
            raw_tastings = parsed.get("tastings")
            if (
                not isinstance(raw_roasters, list)
                or not isinstance(raw_origins, list)
                or not isinstance(raw_preparations, list)
                or not isinstance(raw_coffees, list)
                or not isinstance(raw_tastings, list)
            ):
                raise ValueError(
                    "Journal roasters, origins, preparations, coffees, and tastings must be lists."
                )

            roasters: dict[str, Roaster] = {}
            for item in raw_roasters:
                roaster = _roaster_from_dict(item)
                roasters[roaster.id] = roaster

            origins: dict[str, Origin] = {}
            for item in raw_origins:
                origin = _origin_from_dict(item)
                origins[origin.id] = origin

            preparations: dict[str, Preparation] = {}
            for item in raw_preparations:
                prep = _preparation_from_dict(item)
                preparations[prep.id] = prep

            coffees: dict[str, Coffee] = {}
            for item in raw_coffees:
                coffee = _coffee_from_dict(item)
                if coffee.roaster_id is not None and coffee.roaster_id not in roasters:
                    raise ValueError(f"Coffee references missing roaster: {coffee.roaster_id}")
                for oid in coffee.origin_ids:
                    if oid not in origins:
                        raise ValueError(f"Coffee references missing origin: {oid}")
                coffees[coffee.id] = coffee

            tastings: dict[str, TastingEntry] = {}
            for item in raw_tastings:
                tasting = _tasting_from_dict(item)
                if tasting.coffee_id not in coffees:
                    raise ValueError(
                        f"Orphan tasting references missing coffee: {tasting.coffee_id}"
                    )
                if (
                    tasting.preparation_id is not None
                    and tasting.preparation_id not in preparations
                ):
                    raise ValueError(
                        f"Tasting references missing preparation: {tasting.preparation_id}"
                    )
                tastings[tasting.id] = tasting
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            self._clear_all()
            return False

        self._roasters = roasters
        self._origins = origins
        self._preparations = preparations
        self._coffees = coffees
        self._tastings = tastings
        self.migrated_from_v1 = False
        self.needs_migration_persist = version < WEB_SCHEMA_VERSION
        return True

    def _load_v1_payload(
        self, parsed: dict[str, Any]
    ) -> tuple[dict[str, Roaster], dict[str, Origin], dict[str, Coffee], dict[str, TastingEntry]]:
        raw_coffees = parsed.get("coffees")
        raw_tastings = parsed.get("tastings")
        if not isinstance(raw_coffees, list) or not isinstance(raw_tastings, list):
            raise ValueError("Journal coffees and tastings must be lists.")

        roasters: dict[str, Roaster] = {}
        roasters_by_key: dict[str, Roaster] = {}
        origins: dict[str, Origin] = {}
        origins_by_key: dict[str, Origin] = {}
        coffees: dict[str, Coffee] = {}

        for item in raw_coffees:
            if not isinstance(item, dict):
                raise ValueError("Invalid coffee payload.")
            created_at = item["created_at"]
            updated_at = item["updated_at"]

            roaster_id: str | None = None
            raw_roaster = item.get("roaster")
            if isinstance(raw_roaster, str) and raw_roaster.strip():
                cleaned_roaster = raw_roaster.strip()
                r_key = cleaned_roaster.casefold()
                existing_r = roasters_by_key.get(r_key)
                if existing_r is None:
                    existing_r = Roaster(
                        name=cleaned_roaster,
                        created_at=created_at,
                        updated_at=updated_at,
                    )
                    roasters[existing_r.id] = existing_r
                    roasters_by_key[r_key] = existing_r
                roaster_id = existing_r.id

            origin_ids: tuple[str, ...] = ()
            raw_origin = item.get("origin")
            if isinstance(raw_origin, str) and raw_origin.strip():
                cleaned_origin = raw_origin.strip()
                o_key = cleaned_origin.casefold()
                existing_o = origins_by_key.get(o_key)
                if existing_o is None:
                    existing_o = Origin(
                        country=cleaned_origin,
                        created_at=created_at,
                        updated_at=updated_at,
                    )
                    origins[existing_o.id] = existing_o
                    origins_by_key[o_key] = existing_o
                origin_ids = (existing_o.id,)

            coffee = Coffee(
                id=item["id"],
                name=item["name"],
                roaster_id=roaster_id,
                origin_ids=origin_ids,
                process=item.get("process"),
                roast_level=item.get("roast_level"),
                notes=item.get("notes"),
                created_at=created_at,
                updated_at=updated_at,
            )
            coffees[coffee.id] = coffee

        tastings: dict[str, TastingEntry] = {}
        for item in raw_tastings:
            tasting = _tasting_from_dict(item)
            if tasting.coffee_id not in coffees:
                raise ValueError(f"Orphan tasting references missing coffee: {tasting.coffee_id}")
            tastings[tasting.id] = tasting

        return roasters, origins, coffees, tastings

    def referenced_photo_paths(self) -> list[str]:
        """Return all non-empty media relative paths referenced by tastings, roasters, and preps."""
        paths = [entry.photo_rel_path for entry in self._tastings.values() if entry.photo_rel_path]
        paths.extend(
            roaster.logo_rel_path for roaster in self._roasters.values() if roaster.logo_rel_path
        )
        paths.extend(
            prep.icon_rel_path for prep in self._preparations.values() if prep.icon_rel_path
        )
        return paths

    async def persist(self) -> None:
        """Persist the full journal snapshot to browser storage under a lock."""
        async with self._lock:
            payload = json.dumps(
                {
                    "schema_version": WEB_SCHEMA_VERSION,
                    "roasters": [_roaster_to_dict(r) for r in self._roasters.values()],
                    "origins": [_origin_to_dict(o) for o in self._origins.values()],
                    "preparations": [_preparation_to_dict(p) for p in self._preparations.values()],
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
            self.migrated_from_v1 = False
            self.needs_migration_persist = False

    # ------------------------------------------------------------------
    # Roaster CRUD
    # ------------------------------------------------------------------

    def create_roaster(self, roaster: Roaster) -> Roaster:
        if roaster.id in self._roasters:
            raise ValueError(f"Roaster already exists: {roaster.id}")
        self._roasters[roaster.id] = roaster
        return roaster

    def get_roaster(self, roaster_id: str) -> Roaster | None:
        return self._roasters.get(roaster_id)

    def list_roasters(self) -> list[Roaster]:
        ordered = sorted(self._roasters.values(), key=lambda r: r.created_at, reverse=True)
        ordered.sort(key=lambda r: r.name.casefold())
        return ordered

    def list_roasters_with_counts(self) -> list[tuple[Roaster, int]]:
        counts: dict[str, int] = {}
        for coffee in self._coffees.values():
            if coffee.roaster_id is not None:
                counts[coffee.roaster_id] = counts.get(coffee.roaster_id, 0) + 1
        return [(roaster, counts.get(roaster.id, 0)) for roaster in self.list_roasters()]

    def update_roaster(self, roaster: Roaster) -> tuple[Roaster, str | None]:
        existing = self._roasters.get(roaster.id)
        if existing is None:
            raise KeyError(f"Roaster not found: {roaster.id}")
        old_logo = existing.logo_rel_path
        roaster.updated_at = utc_now_iso()
        self._roasters[roaster.id] = roaster
        removed_logo = old_logo if old_logo and old_logo != roaster.logo_rel_path else None
        return roaster, removed_logo

    def delete_roaster(self, roaster_id: str) -> str | None:
        existing = self._roasters.pop(roaster_id, None)
        if existing is None:
            return None
        for coffee in self._coffees.values():
            if coffee.roaster_id == roaster_id:
                coffee.roaster_id = None
        return existing.logo_rel_path

    # ------------------------------------------------------------------
    # Origin CRUD
    # ------------------------------------------------------------------

    def create_origin(self, origin: Origin) -> Origin:
        if origin.id in self._origins:
            raise ValueError(f"Origin already exists: {origin.id}")
        self._origins[origin.id] = origin
        return origin

    def get_origin(self, origin_id: str) -> Origin | None:
        return self._origins.get(origin_id)

    def list_origins(self) -> list[Origin]:
        ordered = sorted(self._origins.values(), key=lambda o: o.created_at, reverse=True)
        ordered.sort(
            key=lambda o: (
                o.country.casefold(),
                (o.region or "").casefold(),
                (o.producer or "").casefold(),
            )
        )
        return ordered

    def list_origins_with_counts(self) -> list[tuple[Origin, int]]:
        counts: dict[str, int] = {}
        for coffee in self._coffees.values():
            for oid in coffee.origin_ids:
                counts[oid] = counts.get(oid, 0) + 1
        return [(origin, counts.get(origin.id, 0)) for origin in self.list_origins()]

    def update_origin(self, origin: Origin) -> Origin:
        if origin.id not in self._origins:
            raise KeyError(f"Origin not found: {origin.id}")
        origin.updated_at = utc_now_iso()
        self._origins[origin.id] = origin
        return origin

    def delete_origin(self, origin_id: str) -> bool:
        existing = self._origins.pop(origin_id, None)
        if existing is None:
            return False
        for coffee in self._coffees.values():
            if origin_id in coffee.origin_ids:
                coffee.origin_ids = tuple(oid for oid in coffee.origin_ids if oid != origin_id)
        return True

    # ------------------------------------------------------------------
    # Preparation CRUD
    # ------------------------------------------------------------------

    def create_preparation(self, preparation: Preparation) -> Preparation:
        if preparation.id in self._preparations:
            raise ValueError(f"Preparation already exists: {preparation.id}")
        self._preparations[preparation.id] = preparation
        return preparation

    def get_preparation(self, preparation_id: str) -> Preparation | None:
        return self._preparations.get(preparation_id)

    def list_preparations(self) -> list[Preparation]:
        ordered = sorted(self._preparations.values(), key=lambda p: p.created_at, reverse=True)
        ordered.sort(key=lambda p: p.name.casefold())
        return ordered

    def list_preparations_with_counts(self) -> list[tuple[Preparation, int]]:
        counts: dict[str, int] = {}
        for tasting in self._tastings.values():
            if tasting.preparation_id is not None:
                counts[tasting.preparation_id] = counts.get(tasting.preparation_id, 0) + 1
        return [(prep, counts.get(prep.id, 0)) for prep in self.list_preparations()]

    def update_preparation(self, preparation: Preparation) -> tuple[Preparation, str | None]:
        existing = self._preparations.get(preparation.id)
        if existing is None:
            raise KeyError(f"Preparation not found: {preparation.id}")
        old_icon = existing.icon_rel_path
        preparation.updated_at = utc_now_iso()
        self._preparations[preparation.id] = preparation
        removed_icon = old_icon if old_icon and old_icon != preparation.icon_rel_path else None
        return preparation, removed_icon

    def delete_preparation(self, preparation_id: str) -> str | None:
        existing = self._preparations.pop(preparation_id, None)
        if existing is None:
            return None
        for tasting in self._tastings.values():
            if tasting.preparation_id == preparation_id:
                tasting.preparation_id = None
        return existing.icon_rel_path

    def _to_tasting_with_coffee(self, entry: TastingEntry) -> TastingWithCoffee | None:
        coffee = self._coffees.get(entry.coffee_id)
        if coffee is None:
            return None
        roaster = self._roasters.get(coffee.roaster_id) if coffee.roaster_id else None
        prep = self._preparations.get(entry.preparation_id) if entry.preparation_id else None
        return TastingWithCoffee(
            tasting=entry,
            coffee_name=coffee.name,
            coffee_roaster=roaster.name if roaster else None,
            coffee_roaster_logo_rel_path=roaster.logo_rel_path if roaster else None,
            preparation_name=prep.name if prep else None,
            preparation_icon_key=prep.icon_key if prep else None,
            preparation_icon_rel_path=prep.icon_rel_path if prep else None,
        )

    def list_tastings_for_preparation(self, preparation_id: str) -> list[TastingWithCoffee]:
        entries = [
            entry for entry in self._tastings.values() if entry.preparation_id == preparation_id
        ]
        entries.sort(key=lambda e: (e.tasted_at, e.created_at), reverse=True)
        results: list[TastingWithCoffee] = []
        for entry in entries:
            joined = self._to_tasting_with_coffee(entry)
            if joined is not None:
                results.append(joined)
        return results

    # ------------------------------------------------------------------
    # Coffee CRUD
    # ------------------------------------------------------------------

    def _validate_coffee_links(self, coffee: Coffee) -> None:
        if coffee.roaster_id is not None and coffee.roaster_id not in self._roasters:
            raise ValueError(f"Referenced roaster does not exist: {coffee.roaster_id}")
        for oid in coffee.origin_ids:
            if oid not in self._origins:
                raise ValueError(f"Referenced origin does not exist: {oid}")

    def create_coffee(self, coffee: Coffee) -> Coffee:
        if coffee.id in self._coffees:
            raise ValueError(f"Coffee already exists: {coffee.id}")
        self._validate_coffee_links(coffee)
        self._coffees[coffee.id] = coffee
        return coffee

    def get_coffee(self, coffee_id: str) -> Coffee | None:
        return self._coffees.get(coffee_id)

    def list_coffees(self) -> list[Coffee]:
        ordered = sorted(self._coffees.values(), key=lambda c: c.created_at, reverse=True)
        ordered.sort(key=lambda c: c.name.casefold())
        return ordered

    def _tasting_counts_by_coffee(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for tasting in self._tastings.values():
            counts[tasting.coffee_id] = counts.get(tasting.coffee_id, 0) + 1
        return counts

    def list_coffees_with_counts(self) -> list[tuple[Coffee, int]]:
        counts = self._tasting_counts_by_coffee()
        return [(coffee, counts.get(coffee.id, 0)) for coffee in self.list_coffees()]

    def list_coffees_for_roaster(self, roaster_id: str) -> list[tuple[Coffee, int]]:
        counts = self._tasting_counts_by_coffee()
        return [
            (coffee, counts.get(coffee.id, 0))
            for coffee in self.list_coffees()
            if coffee.roaster_id == roaster_id
        ]

    def list_coffees_for_origin(self, origin_id: str) -> list[tuple[Coffee, int]]:
        counts = self._tasting_counts_by_coffee()
        return [
            (coffee, counts.get(coffee.id, 0))
            for coffee in self.list_coffees()
            if origin_id in coffee.origin_ids
        ]

    def update_coffee(self, coffee: Coffee) -> Coffee:
        if coffee.id not in self._coffees:
            raise KeyError(f"Coffee not found: {coffee.id}")
        self._validate_coffee_links(coffee)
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

    def _validate_tasting_links(self, entry: TastingEntry) -> None:
        if entry.coffee_id not in self._coffees:
            raise ValueError(f"Referenced coffee does not exist: {entry.coffee_id}")
        if entry.preparation_id is not None and entry.preparation_id not in self._preparations:
            raise ValueError(f"Referenced preparation does not exist: {entry.preparation_id}")

    def create_tasting(self, entry: TastingEntry) -> TastingEntry:
        self._validate_tasting_links(entry)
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
            joined = self._to_tasting_with_coffee(entry)
            if joined is not None:
                results.append(joined)
        return results

    def update_tasting(self, entry: TastingEntry) -> tuple[TastingEntry, str | None]:
        existing = self._tastings.get(entry.id)
        if existing is None:
            raise KeyError(f"Tasting entry not found: {entry.id}")
        self._validate_tasting_links(entry)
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

    def _distinct_casefolded(self, values: Iterable[str | None]) -> list[str]:
        seen: dict[str, str] = {}
        for raw in values:
            if raw and raw.strip():
                cleaned = raw.strip()
                seen.setdefault(cleaned.casefold(), cleaned)
        return sorted(seen.values(), key=str.casefold)

    def list_process_methods(self) -> list[str]:
        return self._distinct_casefolded(coffee.process for coffee in self._coffees.values())

    def list_brew_methods(self) -> list[str]:
        values: list[str | None] = [entry.brew_method for entry in self._tastings.values()]
        values.extend(prep.brew_method for prep in self._preparations.values())
        return self._distinct_casefolded(values)

    def list_serving_styles(self) -> list[str]:
        return self._distinct_casefolded(entry.serving_style for entry in self._tastings.values())

    def list_milk_options(self) -> list[str]:
        return self._distinct_casefolded(entry.milk for entry in self._tastings.values())


class WebPhotoStorage:
    """Bytes-backed photo, logo, and prep-icon storage in browser ``SharedPreferences``."""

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
        """Hydrate persisted photos, logos, and prep icons from browser storage."""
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

    def save_logo(self, source_path: Path | str, roaster_id: str) -> str:
        src = Path(source_path).expanduser()
        if not src.is_file():
            raise FileNotFoundError(f"Photo file not found: {src}")
        return self.save_logo_bytes(src.read_bytes(), src.name, roaster_id)

    def save_logo_bytes(self, data: bytes, filename: str, roaster_id: str) -> str:
        cleaned_id = validate_roaster_id(roaster_id)
        ext = validate_photo_extension(filename)
        self.validate_photo_size(data)
        rel_path = f"{LOGOS_DIR_NAME}/{cleaned_id}{ext}"
        self._photos[rel_path] = bytes(data)
        return rel_path

    def save_prep_icon(self, source_path: Path | str, preparation_id: str) -> str:
        src = Path(source_path).expanduser()
        if not src.is_file():
            raise FileNotFoundError(f"Photo file not found: {src}")
        return self.save_prep_icon_bytes(src.read_bytes(), src.name, preparation_id)

    def save_prep_icon_bytes(self, data: bytes, filename: str, preparation_id: str) -> str:
        cleaned_id = validate_preparation_id(preparation_id)
        ext = validate_photo_extension(filename)
        self.validate_photo_size(data)
        rel_path = f"{PREP_ICONS_DIR_NAME}/{cleaned_id}{ext}"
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
