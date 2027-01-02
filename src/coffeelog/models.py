"""Domain models and validation for CoffeeLog."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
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

PROCESS_METHODS: tuple[str, ...] = (
    "Washed",
    "Natural",
    "Honey",
    "Anaerobic",
    "Wet-hulled",
    "Carbonic maceration",
    "Decaf",
)


def new_id() -> str:
    """Return a new UUIDv4 string identifier."""
    return str(uuid4())


def utc_now_iso() -> str:
    """Return the current UTC timestamp as an ISO-8601 string."""
    return datetime.now(UTC).isoformat(timespec="seconds")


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
        object.__setattr__(self, "category_key", _clean_required(self.category_key, "category_key"))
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
class Roaster:
    """A reusable coffee roaster with optional location, logo, website, and notes."""

    name: str
    id: str = field(default_factory=new_id)
    location: str | None = None
    logo_rel_path: str | None = None
    website: str | None = None
    notes: str | None = None
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)

    def __post_init__(self) -> None:
        self.id = _clean_required(self.id, "id")
        self.name = _clean_required(self.name, "Roaster name")
        self.location = _clean_optional(self.location)
        self.logo_rel_path = _clean_optional(self.logo_rel_path)
        self.website = _clean_optional(self.website)
        self.notes = _clean_optional(self.notes)
        self.created_at = _clean_required(self.created_at, "created_at")
        self.updated_at = _clean_required(self.updated_at, "updated_at")


@dataclass(slots=True)
class Origin:
    """A reusable coffee origin (country plus optional region, producer, altitude, notes)."""

    country: str
    id: str = field(default_factory=new_id)
    region: str | None = None
    producer: str | None = None
    altitude: str | None = None
    notes: str | None = None
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)

    def __post_init__(self) -> None:
        self.id = _clean_required(self.id, "id")
        self.country = _clean_required(self.country, "Origin country")
        self.region = _clean_optional(self.region)
        self.producer = _clean_optional(self.producer)
        self.altitude = _clean_optional(self.altitude)
        self.notes = _clean_optional(self.notes)
        self.created_at = _clean_required(self.created_at, "created_at")
        self.updated_at = _clean_required(self.updated_at, "updated_at")

    @property
    def display_label(self) -> str:
        """Return a concise human-readable label combining country, region, and producer."""
        return " · ".join(part for part in (self.country, self.region, self.producer) if part)


@dataclass(slots=True)
class Coffee:
    """A coffee bean/roast that can be linked to a roaster, origins, and tasting entries."""

    name: str
    id: str = field(default_factory=new_id)
    roaster_id: str | None = None
    origin_ids: tuple[str, ...] = ()
    process: str | None = None
    roast_level: str | None = None
    notes: str | None = None
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)

    def __post_init__(self) -> None:
        self.id = _clean_required(self.id, "id")
        self.name = _clean_required(self.name, "Coffee name")
        self.roaster_id = _clean_optional(self.roaster_id)

        seen_origins: set[str] = set()
        deduped_origins: list[str] = []
        for raw_oid in self.origin_ids:
            cleaned = _clean_optional(raw_oid)
            if cleaned is not None and cleaned not in seen_origins:
                seen_origins.add(cleaned)
                deduped_origins.append(cleaned)
        self.origin_ids = tuple(deduped_origins)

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
    coffee_roaster_logo_rel_path: str | None = None
