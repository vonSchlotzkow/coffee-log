"""Domain models and validation for CoffeeLog."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4

CONTEXT_TYPES: tuple[str, ...] = ("home", "cafe", "other")
CONTEXT_LABELS: dict[str, str] = {
    "home": "Home",
    "cafe": "Café",
    "other": "Other",
}

BREW_METHODS: tuple[str, ...] = (
    "Espresso",
    "Pour-over",
    "AeroPress",
    "French press",
    "Moka pot",
    "Cold brew",
    "Filter",
    "Other",
)

ROAST_LEVELS: tuple[str, ...] = (
    "Light",
    "Light-Medium",
    "Medium",
    "Medium-Dark",
    "Dark",
)


def new_id() -> str:
    """Return a new UUIDv4 string identifier."""
    return str(uuid4())


def utc_now_iso() -> str:
    """Return the current UTC timestamp as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _clean_required(value: str, field_name: str) -> str:
    stripped = (value or "").strip()
    if not stripped:
        raise ValueError(f"{field_name} is required.")
    return stripped


@dataclass(frozen=True, slots=True)
class FlavourSelection:
    """A selected flavour descriptor linked to a tasting entry."""

    taxonomy_version: str
    category_key: str
    descriptor_key: str
    category_label: str
    descriptor_label: str

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "taxonomy_version", _clean_required(self.taxonomy_version, "taxonomy_version")
        )
        object.__setattr__(
            self, "category_key", _clean_required(self.category_key, "category_key")
        )
        object.__setattr__(
            self, "descriptor_key", _clean_required(self.descriptor_key, "descriptor_key")
        )
        object.__setattr__(
            self, "category_label", _clean_required(self.category_label, "category_label")
        )
        object.__setattr__(
            self, "descriptor_label", _clean_required(self.descriptor_label, "descriptor_label")
        )

    @property
    def identity(self) -> tuple[str, str, str]:
        return (self.taxonomy_version, self.category_key, self.descriptor_key)


@dataclass(slots=True)
class Coffee:
    """A coffee bean/roast that can be linked to multiple tasting entries."""

    name: str
    id: str = field(default_factory=new_id)
    roaster: str | None = None
    origin: str | None = None
    process: str | None = None
    roast_level: str | None = None
    notes: str | None = None
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)

    def __post_init__(self) -> None:
        self.id = _clean_required(self.id, "id")
        self.name = _clean_required(self.name, "Coffee name")
        self.roaster = _clean_optional(self.roaster)
        self.origin = _clean_optional(self.origin)
        self.process = _clean_optional(self.process)
        self.roast_level = _clean_optional(self.roast_level)
        self.notes = _clean_optional(self.notes)
        self.created_at = _clean_required(self.created_at, "created_at")
        self.updated_at = _clean_required(self.updated_at, "updated_at")


@dataclass(slots=True)
class TastingEntry:
    """A single tasting occasion associated with a coffee."""

    coffee_id: str
    place_label: str
    context_type: str
    rating: int
    id: str = field(default_factory=new_id)
    tasted_at: str = field(default_factory=utc_now_iso)
    brew_method: str | None = None
    prep_notes: str | None = None
    impressions: str | None = None
    photo_rel_path: str | None = None
    flavours: tuple[FlavourSelection, ...] = ()
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)

    def __post_init__(self) -> None:
        self.id = _clean_required(self.id, "id")
        self.coffee_id = _clean_required(self.coffee_id, "coffee_id")
        self.place_label = _clean_required(self.place_label, "Place label")
        self.context_type = _clean_required(self.context_type, "context_type").lower()
        if self.context_type not in CONTEXT_TYPES:
            allowed = ", ".join(CONTEXT_TYPES)
            raise ValueError(f"context_type must be one of: {allowed}.")
        if isinstance(self.rating, bool) or not isinstance(self.rating, int):
            raise ValueError("Rating must be an integer between 1 and 5.")
        if not 1 <= self.rating <= 5:
            raise ValueError("Rating must be between 1 and 5.")
        self.tasted_at = _clean_required(self.tasted_at, "tasted_at")
        self.brew_method = _clean_optional(self.brew_method)
        self.prep_notes = _clean_optional(self.prep_notes)
        self.impressions = _clean_optional(self.impressions)
        self.photo_rel_path = _clean_optional(self.photo_rel_path)

        seen: set[tuple[str, str, str]] = set()
        deduped: list[FlavourSelection] = []
        for item in self.flavours:
            if item.identity not in seen:
                seen.add(item.identity)
                deduped.append(item)
        self.flavours = tuple(deduped)

        self.created_at = _clean_required(self.created_at, "created_at")
        self.updated_at = _clean_required(self.updated_at, "updated_at")


@dataclass(frozen=True, slots=True)
class TastingWithCoffee:
    """A tasting entry joined with basic coffee display details."""

    tasting: TastingEntry
    coffee_name: str
    coffee_roaster: str | None = None
