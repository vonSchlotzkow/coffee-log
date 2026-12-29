"""Unit tests for runtime app version and bundled Reno release notes."""

from __future__ import annotations

import importlib
import importlib.metadata
from types import SimpleNamespace
from typing import Any

import pytest

from coffeelog import release_notes


def test_app_version_prefers_bundled_module(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        importlib,
        "import_module",
        lambda name: SimpleNamespace(__version__="1.2.3"),
    )
    monkeypatch.setattr(importlib.metadata, "version", lambda _: "9.9.9")

    assert release_notes.app_version() == "1.2.3"


def test_app_version_falls_back_to_distribution_metadata(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _missing(_name: str) -> Any:
        raise ImportError("no _version")

    monkeypatch.setattr(importlib, "import_module", _missing)
    monkeypatch.setattr(importlib.metadata, "version", lambda _: "0.4.0")

    assert release_notes.app_version() == "0.4.0"


def test_app_version_falls_back_to_dev(monkeypatch: pytest.MonkeyPatch) -> None:
    def _missing_module(_name: str) -> Any:
        raise ImportError("no _version")

    def _missing_pkg(_name: str) -> str:
        raise importlib.metadata.PackageNotFoundError("coffeelog")

    monkeypatch.setattr(importlib, "import_module", _missing_module)
    monkeypatch.setattr(importlib.metadata, "version", _missing_pkg)

    assert release_notes.app_version() == "dev"


def test_parse_release_notes_separates_unreleased_and_orders_categories() -> None:
    payload: dict[str, Any] = {
        "meta": {"schema": "1"},
        "relnotes": {
            "unreleased": {
                "meta": {"released": False},
                "notes": {
                    "other": ["Misc ``cleanup`` note."],
                    "fixes": ["Fix a\nwrapped line."],
                    "features": ["Add ``build_web``.\n\nSecond paragraph."],
                    "custom_bucket": "Single string item.",
                },
            },
            "v1.1.0": {
                "meta": {"released": True},
                "notes": {
                    "security": ["Harden ``storage`` checks."],
                    "features": ["Add web photos."],
                },
            },
            "v1.0.0": {
                "meta": {"released": True},
                "notes": {
                    "prelude": "Initial release.",
                },
            },
        },
    }

    parsed = release_notes.load_release_notes(raw_data=payload)
    assert parsed.available is True
    assert parsed.has_unreleased is True
    assert parsed.unreleased_item_count == 4

    assert [entry.version for entry in parsed.unreleased] == ["unreleased"]
    assert [cat.key for cat in parsed.unreleased[0].categories] == [
        "features",
        "fixes",
        "other",
        "custom_bucket",
    ]
    assert parsed.unreleased[0].categories[0].items == ("Add `build_web`.\n\nSecond paragraph.",)
    assert parsed.unreleased[0].categories[1].items == ("Fix a wrapped line.",)
    assert parsed.unreleased[0].categories[3].label == "Custom Bucket"

    assert [entry.version for entry in parsed.released] == ["v1.1.0", "v1.0.0"]
    assert [cat.key for cat in parsed.released[0].categories] == ["features", "security"]
    assert release_notes.to_json_payload(parsed) == payload


def test_parse_release_notes_tagged_release_has_no_unreleased() -> None:
    payload = {
        "meta": {},
        "relnotes": {
            "v0.2.0": {"meta": {"released": True}, "notes": {"fixes": ["Fixed crash."]}},
        },
    }
    parsed = release_notes.parse_release_notes(payload)
    assert parsed.available is True
    assert parsed.has_unreleased is False
    assert parsed.unreleased == ()
    assert len(parsed.released) == 1


def test_load_release_notes_handles_missing_and_corrupt_resource(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _missing() -> str:
        raise FileNotFoundError("release_notes.json")

    monkeypatch.setattr(release_notes, "_read_bundled_json_text", _missing)
    missing_notes = release_notes.load_release_notes()
    assert missing_notes.available is False
    assert release_notes.to_json_payload(missing_notes) == {"meta": {}, "relnotes": {}}

    monkeypatch.setattr(release_notes, "_read_bundled_json_text", lambda: "{not valid json")
    corrupt_notes = release_notes.load_release_notes()
    assert corrupt_notes.available is False

    monkeypatch.setattr(release_notes, "_read_bundled_json_text", lambda: "[]")
    non_dict_notes = release_notes.load_release_notes()
    assert non_dict_notes.available is False
