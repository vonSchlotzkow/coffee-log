from __future__ import annotations

from pathlib import Path

import pytest

from coffeelog.taxonomy import get_flavour_wheel_path, load_taxonomy, slugify


def test_bundled_flavour_wheel_resolves_from_other_cwd(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    wheel_path = get_flavour_wheel_path()
    assert wheel_path.is_file()
    assert wheel_path.name == "FlavourWheel.yaml"


def test_bundled_flavour_wheel_matches_repo_root() -> None:
    repo_root_yaml = Path(__file__).resolve().parents[1] / "FlavourWheel.yaml"
    bundled_yaml = get_flavour_wheel_path()
    assert bundled_yaml.read_text(encoding="utf-8") == repo_root_yaml.read_text(encoding="utf-8")


def test_load_taxonomy_has_expected_structure_and_unique_slugs() -> None:
    taxonomy = load_taxonomy()
    assert taxonomy.version == "v1"
    assert len(taxonomy.categories) == 9

    cat_keys = [cat.key for cat in taxonomy.categories]
    assert len(cat_keys) == len(set(cat_keys))

    for category in taxonomy.categories:
        assert len(category.descriptors) == 6
        desc_keys = [d.key for d in category.descriptors]
        assert len(desc_keys) == len(set(desc_keys))

    citrus = taxonomy.get_descriptor("fruity", "citrus")
    assert citrus is not None
    assert citrus.label == "Citrus"
    assert citrus.to_selection().category_key == "fruity"


def test_slugify_handles_slashes_and_spaces() -> None:
    assert slugify("Nutty/Cocoa") == "nutty-cocoa"
    assert slugify("Apple or pear") == "apple-or-pear"
    assert slugify("  Sour/Fermented ") == "sour-fermented"


def test_load_taxonomy_rejects_duplicate_slugs(tmp_path: Path) -> None:
    bad_yaml = tmp_path / "bad.yaml"
    bad_yaml.write_text("Flavours:\n  Fruity:\n    - Berry\n    - berry!\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate descriptor slug"):
        load_taxonomy(bad_yaml)
