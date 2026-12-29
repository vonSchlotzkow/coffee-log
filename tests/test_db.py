from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from coffeelog.db import SCHEMA_VERSION, CoffeeJournalDB
from coffeelog.models import Coffee, FlavourSelection, TastingEntry


def test_schema_init_is_idempotent_and_sets_user_version(tmp_path: Path) -> None:
    db_path = tmp_path / "coffeelog.db"
    db1 = CoffeeJournalDB(db_path)
    assert db1.get_user_version() == SCHEMA_VERSION

    # Re-initializing on existing DB must succeed cleanly
    db2 = CoffeeJournalDB(db_path)
    assert db2.get_user_version() == SCHEMA_VERSION


def test_db_enforces_rating_check_and_foreign_keys(tmp_path: Path) -> None:
    db_path = tmp_path / "coffeelog.db"
    CoffeeJournalDB(db_path)

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO tasting_entries (
                id, coffee_id, tasted_at, place_label, context_type,
                rating, created_at, updated_at
            ) VALUES ('t1', 'missing-coffee', '2026-01-01T00:00:00+00:00',
                      'Home', 'home', 4, '2026-01-01T00:00:00+00:00',
                      '2026-01-01T00:00:00+00:00')
            """
        )
    conn.execute(
        """
        INSERT INTO coffees (id, name, created_at, updated_at)
        VALUES ('c1', 'Test Coffee', '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00')
        """
    )
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """
            INSERT INTO tasting_entries (
                id, coffee_id, tasted_at, place_label, context_type,
                rating, created_at, updated_at
            ) VALUES ('t2', 'c1', '2026-01-01T00:00:00+00:00',
                      'Home', 'home', 9, '2026-01-01T00:00:00+00:00',
                      '2026-01-01T00:00:00+00:00')
            """
        )
    conn.close()


def test_multiple_tastings_per_coffee_preserve_independent_contexts(tmp_path: Path) -> None:
    db = CoffeeJournalDB(tmp_path / "coffeelog.db")
    coffee = db.create_coffee(Coffee(name="El Paraiso", roaster="Barn", origin="Colombia"))

    citrus = FlavourSelection("v1", "fruity", "citrus", "Fruity", "Citrus")
    jasmine = FlavourSelection("v1", "floral", "jasmine", "Floral", "Jasmine")
    cocoa = FlavourSelection("v1", "nutty-cocoa", "cocoa", "Nutty/Cocoa", "Cocoa")

    home_tasting = db.create_tasting(
        TastingEntry(
            coffee_id=coffee.id,
            tasted_at="2026-12-20T08:00:00+00:00",
            place_label="Home",
            context_type="home",
            brew_method="Pour-over",
            prep_notes="15g / 250g V60",
            rating=5,
            impressions="Bright and floral",
            photo_rel_path="photos/home.jpg",
            flavours=(citrus, jasmine),
        )
    )
    cafe_tasting = db.create_tasting(
        TastingEntry(
            coffee_id=coffee.id,
            tasted_at="2026-12-21T14:30:00+00:00",
            place_label="Bonanza Café",
            context_type="cafe",
            brew_method="Espresso",
            prep_notes="Double shot",
            rating=4,
            impressions="Syrupy finish, no photo taken",
            photo_rel_path=None,
            flavours=(cocoa,),
        )
    )

    listed = db.list_tastings_for_coffee(coffee.id)
    assert [t.id for t in listed] == [cafe_tasting.id, home_tasting.id]
    assert listed[0].context_type == "cafe"
    assert listed[0].brew_method == "Espresso"
    assert listed[0].photo_rel_path is None
    assert listed[0].flavours == (cocoa,)
    assert listed[1].context_type == "home"
    assert listed[1].brew_method == "Pour-over"
    assert listed[1].photo_rel_path == "photos/home.jpg"
    assert listed[1].flavours == (jasmine, citrus)

    assert db.list_place_labels() == ["Bonanza Café", "Home"]
    assert db.list_coffees_with_counts() == [(db.get_coffee(coffee.id), 2)]

    recent = db.list_recent_tastings()
    assert len(recent) == 2
    assert recent[0].coffee_name == "El Paraiso"
    assert recent[0].tasting.id == cafe_tasting.id


def test_update_and_delete_return_orphaned_photo_paths(tmp_path: Path) -> None:
    db = CoffeeJournalDB(tmp_path / "coffeelog.db")
    coffee = db.create_coffee(Coffee(name="Gatomboya"))

    berry = FlavourSelection("v1", "fruity", "berry", "Fruity", "Berry")
    honey = FlavourSelection("v1", "sweet", "honey", "Sweet", "Honey")

    entry = db.create_tasting(
        TastingEntry(
            coffee_id=coffee.id,
            place_label="Home",
            context_type="home",
            rating=4,
            photo_rel_path="photos/t1.jpg",
            flavours=(berry,),
        )
    )

    # Same photo path does not report orphan
    entry.flavours = (honey,)
    _, removed = db.update_tasting(entry)
    assert removed is None
    saved_tasting = db.get_tasting(entry.id)
    assert saved_tasting is not None
    assert saved_tasting.flavours == (honey,)

    # Replacing photo reports previous relative path
    entry.photo_rel_path = "photos/t1.png"
    _, removed = db.update_tasting(entry)
    assert removed == "photos/t1.jpg"

    # Deleting tasting returns its current photo path
    assert db.delete_tasting(entry.id) == "photos/t1.png"
    assert db.get_tasting(entry.id) is None

    # Deleting coffee cascades tastings and returns remaining photos
    db.create_tasting(
        TastingEntry(
            coffee_id=coffee.id,
            place_label="Home",
            context_type="home",
            rating=5,
            photo_rel_path="photos/t2.jpg",
        )
    )
    db.create_tasting(
        TastingEntry(
            coffee_id=coffee.id,
            place_label="Cafe",
            context_type="cafe",
            rating=3,
        )
    )
    assert db.delete_coffee(coffee.id) == ["photos/t2.jpg"]
    assert db.list_tastings_for_coffee(coffee.id) == []
