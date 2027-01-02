from __future__ import annotations

from typing import Any, cast

import pytest

from coffeelog.models import (
    PROCESS_METHODS,
    Coffee,
    FlavourSelection,
    Origin,
    Roaster,
    TastingEntry,
)


def test_roaster_strips_whitespace_and_requires_name() -> None:
    roaster = Roaster(
        name="  Bonanza Coffee  ",
        location="  Berlin, Germany ",
        logo_rel_path="  ",
        website=" https://bonanzacoffee.de ",
        notes="   ",
    )
    assert roaster.name == "Bonanza Coffee"
    assert roaster.location == "Berlin, Germany"
    assert roaster.logo_rel_path is None
    assert roaster.website == "https://bonanzacoffee.de"
    assert roaster.notes is None

    with pytest.raises(ValueError, match="Roaster name"):
        Roaster(name="   ")


def test_origin_strips_whitespace_computes_display_label_and_requires_country() -> None:
    coarse = Origin(country="  Colombia  ", region="   ")
    assert coarse.country == "Colombia"
    assert coarse.region is None
    assert coarse.display_label == "Colombia"

    detailed = Origin(
        country=" Ethiopia ",
        region=" Yirgacheffe ",
        producer=" Worka Sakaro ",
        altitude=" 1950-2100m ",
    )
    assert detailed.display_label == "Ethiopia · Yirgacheffe · Worka Sakaro"
    assert detailed.altitude == "1950-2100m"

    with pytest.raises(ValueError, match="Origin country"):
        Origin(country="  ")


def test_coffee_strips_whitespace_normalizes_optionals_and_dedupes_origins() -> None:
    coffee = Coffee(
        name="  Worka Sakaro  ",
        roaster_id="  roaster-1  ",
        origin_ids=(" origin-1 ", "", "origin-2", "origin-1", "   "),
        process="  Anaerobic  ",
        notes="   ",
    )
    assert coffee.name == "Worka Sakaro"
    assert coffee.roaster_id == "roaster-1"
    assert coffee.origin_ids == ("origin-1", "origin-2")
    assert coffee.process == "Anaerobic"
    assert coffee.notes is None
    assert "Anaerobic" in PROCESS_METHODS
    assert "Washed" in PROCESS_METHODS

    blank_refs = Coffee(name="Mystery Blend", roaster_id="   ")
    assert blank_refs.roaster_id is None
    assert blank_refs.origin_ids == ()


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
