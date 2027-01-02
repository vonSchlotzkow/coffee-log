from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from coffeelog.db import SCHEMA_VERSION, CoffeeJournalDB
from coffeelog.models import (
    Coffee,
    FlavourSelection,
    Origin,
    Preparation,
    Roaster,
    TastingEntry,
)

_LEGACY_V1_SQL = """
CREATE TABLE coffees (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    roaster TEXT,
    origin TEXT,
    process TEXT,
    roast_level TEXT,
    notes TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE tasting_entries (
    id TEXT PRIMARY KEY,
    coffee_id TEXT NOT NULL,
    tasted_at TEXT NOT NULL,
    place_label TEXT NOT NULL,
    context_type TEXT NOT NULL CHECK (context_type IN ('home', 'cafe', 'other')),
    brew_method TEXT,
    prep_notes TEXT,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    impressions TEXT,
    photo_rel_path TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (coffee_id) REFERENCES coffees (id) ON DELETE CASCADE
);

CREATE TABLE tasting_flavours (
    tasting_id TEXT NOT NULL,
    taxonomy_version TEXT NOT NULL,
    category_key TEXT NOT NULL,
    descriptor_key TEXT NOT NULL,
    category_label TEXT NOT NULL,
    descriptor_label TEXT NOT NULL,
    PRIMARY KEY (tasting_id, taxonomy_version, category_key, descriptor_key),
    FOREIGN KEY (tasting_id) REFERENCES tasting_entries (id) ON DELETE CASCADE
);
PRAGMA user_version = 1;
"""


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


def test_roasters_origins_blends_and_safe_unlink_deletion(tmp_path: Path) -> None:
    db = CoffeeJournalDB(tmp_path / "coffeelog.db")

    barn = db.create_roaster(
        Roaster(
            name="The Barn",
            location="Berlin, Germany",
            logo_rel_path="logos/barn.png",
            website="https://thebarn.de",
            notes="Light specialty roaster",
        )
    )
    ethiopia = db.create_origin(
        Origin(
            country="Ethiopia",
            region="Yirgacheffe",
            producer="Worka Sakaro",
            altitude="2000m",
        )
    )
    brazil = db.create_origin(Origin(country="Brazil", region="Minas Gerais"))

    # Unknown origin, single origin, and multi-origin blend
    unknown_coffee = db.create_coffee(Coffee(name="House Mystery", process="Washed"))
    single_coffee = db.create_coffee(
        Coffee(
            name="Worka Sakaro",
            roaster_id=barn.id,
            origin_ids=(ethiopia.id,),
            process="Anaerobic",
        )
    )
    blend_coffee = db.create_coffee(
        Coffee(
            name="Espresso Blend",
            roaster_id=barn.id,
            origin_ids=(brazil.id, ethiopia.id),
            process="Thermal shock",
        )
    )
    tasting = db.create_tasting(
        TastingEntry(
            coffee_id=blend_coffee.id,
            place_label="Home",
            context_type="home",
            rating=5,
        )
    )

    loaded_unknown = db.get_coffee(unknown_coffee.id)
    assert loaded_unknown is not None
    assert loaded_unknown.roaster_id is None
    assert loaded_unknown.origin_ids == ()

    loaded_blend = db.get_coffee(blend_coffee.id)
    assert loaded_blend is not None
    assert loaded_blend.origin_ids == (brazil.id, ethiopia.id)

    assert db.list_roasters_with_counts() == [(barn, 2)]
    assert [c.id for c, _ in db.list_coffees_for_roaster(barn.id)] == [
        blend_coffee.id,
        single_coffee.id,
    ]
    assert [c.id for c, _ in db.list_coffees_for_origin(ethiopia.id)] == [
        blend_coffee.id,
        single_coffee.id,
    ]
    assert db.list_process_methods() == ["Anaerobic", "Thermal shock", "Washed"]

    recent = db.list_recent_tastings()
    assert recent[0].coffee_roaster == "The Barn"
    assert recent[0].coffee_roaster_logo_rel_path == "logos/barn.png"

    # Update roaster logo returns previous logo path
    barn.logo_rel_path = "logos/barn-new.webp"
    _, removed_logo = db.update_roaster(barn)
    assert removed_logo == "logos/barn.png"

    # Deleting roaster unlinks coffees and returns logo path without deleting coffees/tastings
    deleted_logo = db.delete_roaster(barn.id)
    assert deleted_logo == "logos/barn-new.webp"
    assert db.get_roaster(barn.id) is None
    reloaded_single = db.get_coffee(single_coffee.id)
    assert reloaded_single is not None
    assert reloaded_single.roaster_id is None
    assert db.get_tasting(tasting.id) is not None

    # Deleting one origin of a blend preserves the coffee, remaining origin, and tastings
    assert db.delete_origin(brazil.id) is True
    assert db.delete_origin(brazil.id) is False
    reloaded_blend = db.get_coffee(blend_coffee.id)
    assert reloaded_blend is not None
    assert reloaded_blend.origin_ids == (ethiopia.id,)
    assert db.get_tasting(tasting.id) is not None


def test_v1_to_v2_migration_deduplicates_roasters_and_origins_losslessly(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy_v1.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(_LEGACY_V1_SQL)
    conn.execute(
        """
        INSERT INTO coffees (id, name, roaster, origin, process, roast_level, notes, created_at, updated_at)
        VALUES
          ('c1', 'Worka', 'The Barn', 'Ethiopia', 'Washed', 'Light', 'Floral', '2026-01-01T10:00:00+00:00', '2026-01-01T10:00:00+00:00'),
          ('c2', 'Gatomboya', '  the barn ', 'Kenya', 'Natural', 'Medium', NULL, '2026-01-02T10:00:00+00:00', '2026-01-02T10:00:00+00:00'),
          ('c3', 'House Cup', '   ', NULL, NULL, NULL, NULL, '2026-01-03T10:00:00+00:00', '2026-01-03T10:00:00+00:00')
        """
    )
    conn.execute(
        """
        INSERT INTO tasting_entries (
            id, coffee_id, tasted_at, place_label, context_type, brew_method,
            prep_notes, rating, impressions, photo_rel_path, created_at, updated_at
        ) VALUES (
            't1', 'c1', '2026-01-05T08:00:00+00:00', 'Home', 'home', 'Pour-over',
            '15g/250g', 5, 'Great', 'photos/t1.jpg',
            '2026-01-05T08:00:00+00:00', '2026-01-05T08:00:00+00:00'
        )
        """
    )
    conn.execute(
        """
        INSERT INTO tasting_flavours (
            tasting_id, taxonomy_version, category_key, descriptor_key,
            category_label, descriptor_label
        ) VALUES ('t1', 'v1', 'fruity', 'citrus', 'Fruity', 'Citrus')
        """
    )
    conn.commit()
    conn.close()

    db = CoffeeJournalDB(db_path)
    assert db.get_user_version() == SCHEMA_VERSION

    roasters = db.list_roasters()
    assert len(roasters) == 1
    assert roasters[0].name == "The Barn"

    origins = db.list_origins()
    assert [o.country for o in origins] == ["Ethiopia", "Kenya"]
    origin_by_country = {o.country: o for o in origins}

    c1 = db.get_coffee("c1")
    c2 = db.get_coffee("c2")
    c3 = db.get_coffee("c3")
    assert c1 is not None and c2 is not None and c3 is not None
    assert c1.roaster_id == roasters[0].id
    assert c2.roaster_id == roasters[0].id
    assert c3.roaster_id is None
    assert c1.origin_ids == (origin_by_country["Ethiopia"].id,)
    assert c2.origin_ids == (origin_by_country["Kenya"].id,)
    assert c3.origin_ids == ()

    t1 = db.get_tasting("t1")
    assert t1 is not None
    assert t1.photo_rel_path == "photos/t1.jpg"
    assert len(t1.flavours) == 1
    assert t1.flavours[0].descriptor_label == "Citrus"


def test_multiple_tastings_per_coffee_preserve_independent_contexts(tmp_path: Path) -> None:
    db = CoffeeJournalDB(tmp_path / "coffeelog.db")
    barn = db.create_roaster(Roaster(name="Barn"))
    colombia = db.create_origin(Origin(country="Colombia"))
    coffee = db.create_coffee(
        Coffee(name="El Paraiso", roaster_id=barn.id, origin_ids=(colombia.id,))
    )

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
    assert recent[0].coffee_roaster == "Barn"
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


def test_preparations_serving_fields_vocabularies_and_safe_unlink(tmp_path: Path) -> None:
    db = CoffeeJournalDB(tmp_path / "coffeelog.db")
    coffee = db.create_coffee(Coffee(name="House Espresso"))
    prep = db.create_preparation(
        Preparation(
            name="Home Espresso",
            brew_method="Espresso",
            equipment="Lelit Mara X",
            grinder="Niche Zero",
            notes="18g in / 36g out",
            icon_key="espresso",
            icon_rel_path="prep_icons/home.png",
        )
    )

    t1 = db.create_tasting(
        TastingEntry(
            coffee_id=coffee.id,
            place_label="Home",
            context_type="home",
            preparation_id=prep.id,
            brew_method="Espresso",
            serving_style="Cappuccino",
            temperature="Hot",
            milk="Oat",
            rating=5,
        )
    )
    t2 = db.create_tasting(
        TastingEntry(
            coffee_id=coffee.id,
            place_label="Café Central",
            context_type="cafe",
            brew_method="Syphon",
            serving_style="Shakerato",
            temperature="Iced",
            milk="Pea milk",
            rating=4,
        )
    )

    assert db.list_preparations_with_counts() == [(prep, 1)]
    linked = db.list_tastings_for_preparation(prep.id)
    assert [item.tasting.id for item in linked] == [t1.id]
    assert linked[0].preparation_name == "Home Espresso"
    assert linked[0].preparation_icon_rel_path == "prep_icons/home.png"

    assert db.list_brew_methods() == ["Espresso", "Syphon"]
    assert db.list_serving_styles() == ["Cappuccino", "Shakerato"]
    assert db.list_milk_options() == ["Oat", "Pea milk"]

    # Update custom icon returns replaced path
    prep.icon_rel_path = "prep_icons/home-v2.webp"
    _, removed_icon = db.update_preparation(prep)
    assert removed_icon == "prep_icons/home.png"

    # Deleting preparation unlinks tasting while preserving its brew_method & serving fields
    deleted_icon = db.delete_preparation(prep.id)
    assert deleted_icon == "prep_icons/home-v2.webp"
    assert db.get_preparation(prep.id) is None

    reloaded_t1 = db.get_tasting(t1.id)
    assert reloaded_t1 is not None
    assert reloaded_t1.preparation_id is None
    assert reloaded_t1.brew_method == "Espresso"
    assert reloaded_t1.serving_style == "Cappuccino"
    assert reloaded_t1.temperature == "Hot"
    assert reloaded_t1.milk == "Oat"
    assert db.get_tasting(t2.id) is not None


def test_v2_to_v3_migration_preserves_coffees_tastings_and_brew_methods(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy_v2.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE roasters (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            location TEXT,
            logo_rel_path TEXT,
            website TEXT,
            notes TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE origins (
            id TEXT PRIMARY KEY,
            country TEXT NOT NULL,
            region TEXT,
            producer TEXT,
            altitude TEXT,
            notes TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE coffees (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            roaster_id TEXT,
            process TEXT,
            roast_level TEXT,
            notes TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (roaster_id) REFERENCES roasters (id) ON DELETE SET NULL
        );
        CREATE TABLE coffee_origins (
            coffee_id TEXT NOT NULL,
            origin_id TEXT NOT NULL,
            position INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (coffee_id, origin_id),
            FOREIGN KEY (coffee_id) REFERENCES coffees (id) ON DELETE CASCADE,
            FOREIGN KEY (origin_id) REFERENCES origins (id) ON DELETE CASCADE
        );
        CREATE TABLE tasting_entries (
            id TEXT PRIMARY KEY,
            coffee_id TEXT NOT NULL,
            tasted_at TEXT NOT NULL,
            place_label TEXT NOT NULL,
            context_type TEXT NOT NULL CHECK (context_type IN ('home', 'cafe', 'other')),
            brew_method TEXT,
            prep_notes TEXT,
            rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
            impressions TEXT,
            photo_rel_path TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (coffee_id) REFERENCES coffees (id) ON DELETE CASCADE
        );
        CREATE TABLE tasting_flavours (
            tasting_id TEXT NOT NULL,
            taxonomy_version TEXT NOT NULL,
            category_key TEXT NOT NULL,
            descriptor_key TEXT NOT NULL,
            category_label TEXT NOT NULL,
            descriptor_label TEXT NOT NULL,
            PRIMARY KEY (tasting_id, taxonomy_version, category_key, descriptor_key),
            FOREIGN KEY (tasting_id) REFERENCES tasting_entries (id) ON DELETE CASCADE
        );
        PRAGMA user_version = 2;
        """
    )
    conn.execute(
        """
        INSERT INTO coffees (id, name, roaster_id, process, roast_level, notes, created_at, updated_at)
        VALUES ('c1', 'Worka', NULL, 'Washed', 'Light', NULL, '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00')
        """
    )
    conn.execute(
        """
        INSERT INTO tasting_entries (
            id, coffee_id, tasted_at, place_label, context_type, brew_method,
            prep_notes, rating, impressions, photo_rel_path, created_at, updated_at
        ) VALUES (
            't1', 'c1', '2026-01-02T00:00:00+00:00', 'Home', 'home', 'Pour-over',
            'V60', 5, 'Clean', NULL, '2026-01-02T00:00:00+00:00', '2026-01-02T00:00:00+00:00'
        )
        """
    )
    conn.commit()
    conn.close()

    db = CoffeeJournalDB(db_path)
    assert db.get_user_version() == SCHEMA_VERSION
    assert db.list_preparations() == []
    t1 = db.get_tasting("t1")
    assert t1 is not None
    assert t1.brew_method == "Pour-over"
    assert t1.preparation_id is None
    assert t1.serving_style is None
    assert t1.temperature is None
    assert t1.milk is None
