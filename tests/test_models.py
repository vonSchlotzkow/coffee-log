from __future__ import annotations

from typing import Any, cast

import pytest

from coffeelog.models import Coffee, FlavourSelection, TastingEntry


def test_coffee_strips_whitespace_and_normalizes_optionals() -> None:
    coffee = Coffee(name="  Worka Sakaro  ", roaster="  ", origin=" Ethiopia ")
    assert coffee.name == "Worka Sakaro"
    assert coffee.roaster is None
    assert coffee.origin == "Ethiopia"


def test_coffee_requires_name() -> None:
    with pytest.raises(ValueError, match="Coffee name"):
        Coffee(name="   ")


def test_tasting_validates_fields_and_dedupes_flavours() -> None:
    berry = FlavourSelection("v1", "fruity", "berry", "Fruity", "Berry")
    citrus = FlavourSelection("v1", "fruity", "citrus", "Fruity", "Citrus")
    entry = TastingEntry(
        coffee_id="coffee-1",
        place_label="  Home Kitchen  ",
        context_type="HOME",
        rating=4,
        brew_method="  Pour-over ",
        prep_notes="   ",
        flavours=(berry, citrus, berry),
    )
    assert entry.place_label == "Home Kitchen"
    assert entry.context_type == "home"
    assert entry.brew_method == "Pour-over"
    assert entry.prep_notes is None
    assert entry.flavours == (berry, citrus)


@pytest.mark.parametrize("bad_rating", [0, 6, -1, True, 3.5])
def test_tasting_rejects_invalid_rating(bad_rating: object) -> None:
    with pytest.raises(ValueError, match="Rating"):
        TastingEntry(
            coffee_id="c1",
            place_label="Home",
            context_type="home",
            rating=cast(Any, bad_rating),
        )


def test_tasting_rejects_invalid_context_and_blank_place() -> None:
    with pytest.raises(ValueError, match="context_type"):
        TastingEntry(coffee_id="c1", place_label="Home", context_type="roastery", rating=3)
    with pytest.raises(ValueError, match="Place label"):
        TastingEntry(coffee_id="c1", place_label="  ", context_type="cafe", rating=3)
