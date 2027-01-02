from __future__ import annotations

from typing import Any, cast

import pytest

from coffeelog.models import (
    BREW_METHODS,
    MILK_OPTIONS,
    PROCESS_METHODS,
    SERVING_STYLES,
    SERVING_TEMPERATURES,
    Coffee,
    FlavourSelection,
    Origin,
    Preparation,
    Roaster,
    TastingEntry,
    default_icon_for_brew_method,
    serving_styles_for_brew_method,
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


def test_preparation_validates_fields_and_icon_keys() -> None:
    prep = Preparation(
        name="  Home Espresso  ",
        brew_method="  Espresso ",
        equipment="  Lelit Mara X ",
        grinder="  Niche Zero  ",
        notes="   ",
        icon_key="ESPRESSO",
    )
    assert prep.name == "Home Espresso"
    assert prep.brew_method == "Espresso"
    assert prep.equipment == "Lelit Mara X"
    assert prep.grinder == "Niche Zero"
    assert prep.notes is None
    assert prep.icon_key == "espresso"
    assert default_icon_for_brew_method("Pour-over") == "pour_over"
    assert default_icon_for_brew_method("Custom syphon") == "cafe"
    assert "Ibrik / Turkish" in BREW_METHODS
    assert "Cappuccino" in SERVING_STYLES
    assert "Oat" in MILK_OPTIONS
    assert SERVING_TEMPERATURES == ("Hot", "Iced")

    with pytest.raises(ValueError, match="Preparation name"):
        Preparation(name="   ", brew_method="Espresso")
    with pytest.raises(ValueError, match="Brew method"):
        Preparation(name="Home", brew_method="   ")
    with pytest.raises(ValueError, match="icon_key"):
        Preparation(name="Home", brew_method="Espresso", icon_key="invalid_key")


def test_tasting_validates_serving_fields_and_prioritizes_styles() -> None:
    entry = TastingEntry(
        coffee_id="c1",
        place_label="Home",
        context_type="home",
        rating=5,
        preparation_id=" prep-1 ",
        brew_method="Espresso",
        serving_style="  Cappuccino  ",
        temperature="iced",
        milk="  Oat ",
    )
    assert entry.preparation_id == "prep-1"
    assert entry.serving_style == "Cappuccino"
    assert entry.temperature == "Iced"
    assert entry.milk == "Oat"

    with pytest.raises(ValueError, match="Temperature"):
        TastingEntry(
            coffee_id="c1",
            place_label="Home",
            context_type="home",
            rating=4,
            temperature="Lukewarm",
        )

    primary, secondary = serving_styles_for_brew_method("Espresso", custom_styles=["Shakerato"])
    assert "Cappuccino" in primary
    assert "Latte macchiato" in primary
    assert "Shakerato" in secondary
    assert "Over ice" in secondary
