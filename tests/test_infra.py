"""Infrastructure tests for dynamic versioning and build metadata."""

from __future__ import annotations

from importlib.metadata import version as metadata_version


def test_versioning() -> None:
    installed_version = metadata_version("coffeelog")
    assert installed_version
    assert installed_version != "0.1.0"
