"""Versioned flavour taxonomy loaded from the bundled FlavourWheel.yaml."""

from __future__ import annotations

import re
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

import yaml

from coffeelog.models import FlavourSelection

DEFAULT_TAXONOMY_VERSION = "v1"
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def slugify(label: str) -> str:
    """Convert a display label to a stable lowercase slug."""
    cleaned = _NON_ALNUM_RE.sub("-", label.strip().lower()).strip("-")
    if not cleaned:
        raise ValueError(f"Cannot build slug from empty label: {label!r}")
    return cleaned


def get_flavour_wheel_path() -> Path:
    """Resolve the bundled FlavourWheel.yaml path without relying on cwd."""
    bundled = resources.files("coffeelog").joinpath("assets/FlavourWheel.yaml")
    bundled_path = Path(str(bundled))
    if bundled_path.is_file():
        return bundled_path

    repo_fallback = Path(__file__).resolve().parents[2] / "FlavourWheel.yaml"
    if repo_fallback.is_file():
        return repo_fallback

    raise FileNotFoundError("Could not locate bundled FlavourWheel.yaml asset.")


@dataclass(frozen=True, slots=True)
class FlavourDescriptor:
    """A single selectable flavour descriptor."""

    taxonomy_version: str
    category_key: str
    category_label: str
    key: str
    label: str

    def to_selection(self) -> FlavourSelection:
        return FlavourSelection(
            taxonomy_version=self.taxonomy_version,
            category_key=self.category_key,
            descriptor_key=self.key,
            category_label=self.category_label,
            descriptor_label=self.label,
        )


@dataclass(frozen=True, slots=True)
class FlavourCategory:
    """A top-level flavour category containing ordered descriptors."""

    key: str
    label: str
    descriptors: tuple[FlavourDescriptor, ...]


@dataclass(frozen=True, slots=True)
class FlavourTaxonomy:
    """A versioned two-level flavour taxonomy."""

    version: str
    categories: tuple[FlavourCategory, ...]

    def get_category(self, category_key: str) -> FlavourCategory | None:
        for category in self.categories:
            if category.key == category_key:
                return category
        return None

    def get_descriptor(self, category_key: str, descriptor_key: str) -> FlavourDescriptor | None:
        category = self.get_category(category_key)
        if category is None:
            return None
        for descriptor in category.descriptors:
            if descriptor.key == descriptor_key:
                return descriptor
        return None

    def all_descriptors(self) -> tuple[FlavourDescriptor, ...]:
        return tuple(
            descriptor for category in self.categories for descriptor in category.descriptors
        )


def load_taxonomy(
    path: Path | str | None = None,
    version: str = DEFAULT_TAXONOMY_VERSION,
) -> FlavourTaxonomy:
    """Load and validate the flavour taxonomy YAML file."""
    yaml_path = Path(path) if path is not None else get_flavour_wheel_path()
    raw = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not isinstance(raw.get("Flavours"), dict):
        raise ValueError(f"Invalid flavour wheel format in {yaml_path}")

    seen_categories: set[str] = set()
    categories: list[FlavourCategory] = []

    for cat_label, raw_descriptors in raw["Flavours"].items():
        if not isinstance(cat_label, str) or not isinstance(raw_descriptors, list):
            raise ValueError(f"Invalid category entry: {cat_label!r}")
        cat_key = slugify(cat_label)
        if cat_key in seen_categories:
            raise ValueError(f"Duplicate category slug: {cat_key!r}")
        seen_categories.add(cat_key)

        seen_descriptors: set[str] = set()
        descriptors: list[FlavourDescriptor] = []
        for desc_label in raw_descriptors:
            if not isinstance(desc_label, str):
                raise ValueError(f"Invalid descriptor under {cat_label!r}: {desc_label!r}")
            desc_key = slugify(desc_label)
            if desc_key in seen_descriptors:
                raise ValueError(f"Duplicate descriptor slug {desc_key!r} in {cat_key!r}")
            seen_descriptors.add(desc_key)
            descriptors.append(
                FlavourDescriptor(
                    taxonomy_version=version,
                    category_key=cat_key,
                    category_label=cat_label.strip(),
                    key=desc_key,
                    label=desc_label.strip(),
                )
            )

        categories.append(
            FlavourCategory(
                key=cat_key,
                label=cat_label.strip(),
                descriptors=tuple(descriptors),
            )
        )

    return FlavourTaxonomy(version=version, categories=tuple(categories))
