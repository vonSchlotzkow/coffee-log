"""SQLite repository and schema migrations for CoffeeLog."""

from __future__ import annotations

import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Protocol, runtime_checkable

from coffeelog.models import (
    Coffee,
    FlavourSelection,
    Origin,
    Preparation,
    Roaster,
    TastingEntry,
    TastingWithCoffee,
    new_id,
    utc_now_iso,
)

SCHEMA_VERSION = 3

_SCHEMA_V3 = """
CREATE TABLE IF NOT EXISTS roasters (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    location TEXT,
    logo_rel_path TEXT,
    website TEXT,
    notes TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS origins (
    id TEXT PRIMARY KEY,
    country TEXT NOT NULL,
    region TEXT,
    producer TEXT,
    altitude TEXT,
    notes TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS preparations (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    brew_method TEXT NOT NULL,
    equipment TEXT,
    grinder TEXT,
    notes TEXT,
    icon_key TEXT NOT NULL DEFAULT 'cafe',
    icon_rel_path TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS coffees (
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

CREATE TABLE IF NOT EXISTS coffee_origins (
    coffee_id TEXT NOT NULL,
    origin_id TEXT NOT NULL,
    position INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (coffee_id, origin_id),
    FOREIGN KEY (coffee_id) REFERENCES coffees (id) ON DELETE CASCADE,
    FOREIGN KEY (origin_id) REFERENCES origins (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS tasting_entries (
    id TEXT PRIMARY KEY,
    coffee_id TEXT NOT NULL,
    tasted_at TEXT NOT NULL,
    place_label TEXT NOT NULL,
    context_type TEXT NOT NULL CHECK (context_type IN ('home', 'cafe', 'other')),
    preparation_id TEXT,
    brew_method TEXT,
    serving_style TEXT,
    temperature TEXT CHECK (temperature IS NULL OR temperature IN ('Hot', 'Iced')),
    milk TEXT,
    prep_notes TEXT,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    impressions TEXT,
    photo_rel_path TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (coffee_id) REFERENCES coffees (id) ON DELETE CASCADE,
    FOREIGN KEY (preparation_id) REFERENCES preparations (id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS tasting_flavours (
    tasting_id TEXT NOT NULL,
    taxonomy_version TEXT NOT NULL,
    category_key TEXT NOT NULL,
    descriptor_key TEXT NOT NULL,
    category_label TEXT NOT NULL,
    descriptor_label TEXT NOT NULL,
    PRIMARY KEY (tasting_id, taxonomy_version, category_key, descriptor_key),
    FOREIGN KEY (tasting_id) REFERENCES tasting_entries (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_coffees_roaster_id
    ON coffees (roaster_id);
CREATE INDEX IF NOT EXISTS idx_coffee_origins_origin_id
    ON coffee_origins (origin_id);
CREATE INDEX IF NOT EXISTS idx_tasting_entries_coffee_id
    ON tasting_entries (coffee_id);
CREATE INDEX IF NOT EXISTS idx_tasting_entries_preparation_id
    ON tasting_entries (preparation_id);
CREATE INDEX IF NOT EXISTS idx_tasting_entries_tasted_at
    ON tasting_entries (tasted_at DESC);
CREATE INDEX IF NOT EXISTS idx_tasting_entries_place_label
    ON tasting_entries (place_label);
"""


def _row_to_roaster(row: sqlite3.Row) -> Roaster:
    return Roaster(
        id=row["id"],
        name=row["name"],
        location=row["location"],
        logo_rel_path=row["logo_rel_path"],
        website=row["website"],
        notes=row["notes"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _row_to_origin(row: sqlite3.Row) -> Origin:
    return Origin(
        id=row["id"],
        country=row["country"],
        region=row["region"],
        producer=row["producer"],
        altitude=row["altitude"],
        notes=row["notes"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _row_to_preparation(row: sqlite3.Row) -> Preparation:
    return Preparation(
        id=row["id"],
        name=row["name"],
        brew_method=row["brew_method"],
        equipment=row["equipment"],
        grinder=row["grinder"],
        notes=row["notes"],
        icon_key=row["icon_key"],
        icon_rel_path=row["icon_rel_path"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _row_to_coffee(row: sqlite3.Row, origin_ids: tuple[str, ...] = ()) -> Coffee:
    return Coffee(
        id=row["id"],
        name=row["name"],
        roaster_id=row["roaster_id"],
        origin_ids=origin_ids,
        process=row["process"],
        roast_level=row["roast_level"],
        notes=row["notes"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _row_to_flavour(row: sqlite3.Row) -> FlavourSelection:
    return FlavourSelection(
        taxonomy_version=row["taxonomy_version"],
        category_key=row["category_key"],
        descriptor_key=row["descriptor_key"],
        category_label=row["category_label"],
        descriptor_label=row["descriptor_label"],
    )


def _row_to_tasting(row: sqlite3.Row, flavours: tuple[FlavourSelection, ...]) -> TastingEntry:
    return TastingEntry(
        id=row["id"],
        coffee_id=row["coffee_id"],
        tasted_at=row["tasted_at"],
        place_label=row["place_label"],
        context_type=row["context_type"],
        preparation_id=row["preparation_id"],
        brew_method=row["brew_method"],
        serving_style=row["serving_style"],
        temperature=row["temperature"],
        milk=row["milk"],
        prep_notes=row["prep_notes"],
        rating=row["rating"],
        impressions=row["impressions"],
        photo_rel_path=row["photo_rel_path"],
        flavours=flavours,
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


@runtime_checkable
class JournalRepository(Protocol):
    """Repository contract implemented by native SQLite and static-web stores."""

    def create_roaster(self, roaster: Roaster) -> Roaster: ...
    def get_roaster(self, roaster_id: str) -> Roaster | None: ...
    def list_roasters(self) -> list[Roaster]: ...
    def list_roasters_with_counts(self) -> list[tuple[Roaster, int]]: ...
    def update_roaster(self, roaster: Roaster) -> tuple[Roaster, str | None]: ...
    def delete_roaster(self, roaster_id: str) -> str | None: ...
    def create_origin(self, origin: Origin) -> Origin: ...
    def get_origin(self, origin_id: str) -> Origin | None: ...
    def list_origins(self) -> list[Origin]: ...
    def list_origins_with_counts(self) -> list[tuple[Origin, int]]: ...
    def update_origin(self, origin: Origin) -> Origin: ...
    def delete_origin(self, origin_id: str) -> bool: ...
    def create_preparation(self, preparation: Preparation) -> Preparation: ...
    def get_preparation(self, preparation_id: str) -> Preparation | None: ...
    def list_preparations(self) -> list[Preparation]: ...
    def list_preparations_with_counts(self) -> list[tuple[Preparation, int]]: ...
    def update_preparation(self, preparation: Preparation) -> tuple[Preparation, str | None]: ...
    def delete_preparation(self, preparation_id: str) -> str | None: ...
    def list_tastings_for_preparation(self, preparation_id: str) -> list[TastingWithCoffee]: ...
    def create_coffee(self, coffee: Coffee) -> Coffee: ...
    def get_coffee(self, coffee_id: str) -> Coffee | None: ...
    def list_coffees(self) -> list[Coffee]: ...
    def list_coffees_with_counts(self) -> list[tuple[Coffee, int]]: ...
    def list_coffees_for_roaster(self, roaster_id: str) -> list[tuple[Coffee, int]]: ...
    def list_coffees_for_origin(self, origin_id: str) -> list[tuple[Coffee, int]]: ...
    def update_coffee(self, coffee: Coffee) -> Coffee: ...
    def delete_coffee(self, coffee_id: str) -> list[str]: ...
    def create_tasting(self, entry: TastingEntry) -> TastingEntry: ...
    def get_tasting(self, tasting_id: str) -> TastingEntry | None: ...
    def list_tastings_for_coffee(self, coffee_id: str) -> list[TastingEntry]: ...
    def list_recent_tastings(self, limit: int | None = None) -> list[TastingWithCoffee]: ...
    def update_tasting(self, entry: TastingEntry) -> tuple[TastingEntry, str | None]: ...
    def delete_tasting(self, tasting_id: str) -> str | None: ...
    def list_place_labels(self) -> list[str]: ...
    def list_process_methods(self) -> list[str]: ...
    def list_brew_methods(self) -> list[str]: ...
    def list_serving_styles(self) -> list[str]: ...
    def list_milk_options(self) -> list[str]: ...
    async def persist(self) -> None: ...


class CoffeeJournalDB:
    """Repository wrapping local SQLite persistence for coffees and tasting entries."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def _connect(self) -> Generator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def get_user_version(self) -> int:
        with self._connect() as conn:
            row = conn.execute("PRAGMA user_version").fetchone()
            return int(row[0]) if row else 0

    def init_schema(self) -> None:
        """Apply idempotent schema migrations up to SCHEMA_VERSION."""
        current = self.get_user_version()
        if current < 1:
            with self._connect() as conn:
                conn.executescript(_SCHEMA_V3)
                conn.execute("PRAGMA foreign_keys = ON")
                conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            return

        if current == 1:
            self._migrate_v1_to_v2()
            current = 2

        if current == 2:
            self._migrate_v2_to_v3()

    def _migrate_v1_to_v2(self) -> None:
        """Atomically migrate a v1 SQLite database to v2 with structured roasters and origins."""
        conn = sqlite3.connect(self.db_path, isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys = OFF")
            conn.execute("BEGIN")

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS roasters (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    location TEXT,
                    logo_rel_path TEXT,
                    website TEXT,
                    notes TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS origins (
                    id TEXT PRIMARY KEY,
                    country TEXT NOT NULL,
                    region TEXT,
                    producer TEXT,
                    altitude TEXT,
                    notes TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS coffee_origins (
                    coffee_id TEXT NOT NULL,
                    origin_id TEXT NOT NULL,
                    position INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (coffee_id, origin_id),
                    FOREIGN KEY (coffee_id) REFERENCES coffees (id) ON DELETE CASCADE,
                    FOREIGN KEY (origin_id) REFERENCES origins (id) ON DELETE CASCADE
                )
                """
            )

            legacy_coffees = conn.execute(
                """
                SELECT id, name, roaster, origin, process, roast_level, notes,
                       created_at, updated_at
                FROM coffees
                ORDER BY created_at ASC, id ASC
                """
            ).fetchall()

            roasters_by_key: dict[str, str] = {}
            origins_by_key: dict[str, str] = {}
            migrated_coffees: list[tuple[object, ...]] = []
            migrated_links: list[tuple[str, str, int]] = []

            for row in legacy_coffees:
                roaster_id: str | None = None
                raw_roaster = (row["roaster"] or "").strip()
                if raw_roaster:
                    r_key = raw_roaster.casefold()
                    roaster_id = roasters_by_key.get(r_key)
                    if roaster_id is None:
                        roaster_id = new_id()
                        roasters_by_key[r_key] = roaster_id
                        conn.execute(
                            """
                            INSERT INTO roasters (
                                id, name, location, logo_rel_path, website, notes,
                                created_at, updated_at
                            ) VALUES (?, ?, NULL, NULL, NULL, NULL, ?, ?)
                            """,
                            (roaster_id, raw_roaster, row["created_at"], row["updated_at"]),
                        )

                raw_origin = (row["origin"] or "").strip()
                if raw_origin:
                    o_key = raw_origin.casefold()
                    origin_id = origins_by_key.get(o_key)
                    if origin_id is None:
                        origin_id = new_id()
                        origins_by_key[o_key] = origin_id
                        conn.execute(
                            """
                            INSERT INTO origins (
                                id, country, region, producer, altitude, notes,
                                created_at, updated_at
                            ) VALUES (?, ?, NULL, NULL, NULL, NULL, ?, ?)
                            """,
                            (origin_id, raw_origin, row["created_at"], row["updated_at"]),
                        )
                    migrated_links.append((row["id"], origin_id, 0))

                migrated_coffees.append(
                    (
                        row["id"],
                        row["name"],
                        roaster_id,
                        row["process"],
                        row["roast_level"],
                        row["notes"],
                        row["created_at"],
                        row["updated_at"],
                    )
                )

            conn.execute(
                """
                CREATE TABLE coffees_v2 (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    roaster_id TEXT,
                    process TEXT,
                    roast_level TEXT,
                    notes TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (roaster_id) REFERENCES roasters (id) ON DELETE SET NULL
                )
                """
            )
            if migrated_coffees:
                conn.executemany(
                    """
                    INSERT INTO coffees_v2 (
                        id, name, roaster_id, process, roast_level, notes,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    migrated_coffees,
                )
            conn.execute("DROP TABLE coffees")
            conn.execute("ALTER TABLE coffees_v2 RENAME TO coffees")

            if migrated_links:
                conn.executemany(
                    """
                    INSERT INTO coffee_origins (coffee_id, origin_id, position)
                    VALUES (?, ?, ?)
                    """,
                    migrated_links,
                )

            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_coffees_roaster_id ON coffees (roaster_id)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_coffee_origins_origin_id ON coffee_origins (origin_id)"
            )
            conn.execute("PRAGMA user_version = 2")
            conn.execute("COMMIT")

            conn.execute("PRAGMA foreign_keys = ON")
            fk_issues = conn.execute("PRAGMA foreign_key_check").fetchall()
            if fk_issues:
                raise RuntimeError(f"Foreign key check failed after v1->v2 migration: {fk_issues}")
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def _migrate_v2_to_v3(self) -> None:
        """Atomically migrate a v2 SQLite database to v3 with preparations and serving fields."""
        conn = sqlite3.connect(self.db_path, isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys = OFF")
            conn.execute("BEGIN")

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS preparations (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    brew_method TEXT NOT NULL,
                    equipment TEXT,
                    grinder TEXT,
                    notes TEXT,
                    icon_key TEXT NOT NULL DEFAULT 'cafe',
                    icon_rel_path TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE tasting_entries_v3 (
                    id TEXT PRIMARY KEY,
                    coffee_id TEXT NOT NULL,
                    tasted_at TEXT NOT NULL,
                    place_label TEXT NOT NULL,
                    context_type TEXT NOT NULL CHECK (context_type IN ('home', 'cafe', 'other')),
                    preparation_id TEXT,
                    brew_method TEXT,
                    serving_style TEXT,
                    temperature TEXT CHECK (temperature IS NULL OR temperature IN ('Hot', 'Iced')),
                    milk TEXT,
                    prep_notes TEXT,
                    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
                    impressions TEXT,
                    photo_rel_path TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (coffee_id) REFERENCES coffees (id) ON DELETE CASCADE,
                    FOREIGN KEY (preparation_id) REFERENCES preparations (id) ON DELETE SET NULL
                )
                """
            )
            conn.execute(
                """
                INSERT INTO tasting_entries_v3 (
                    id, coffee_id, tasted_at, place_label, context_type,
                    preparation_id, brew_method, serving_style, temperature, milk,
                    prep_notes, rating, impressions, photo_rel_path,
                    created_at, updated_at
                )
                SELECT
                    id, coffee_id, tasted_at, place_label, context_type,
                    NULL, brew_method, NULL, NULL, NULL,
                    prep_notes, rating, impressions, photo_rel_path,
                    created_at, updated_at
                FROM tasting_entries
                """
            )
            conn.execute("DROP TABLE tasting_entries")
            conn.execute("ALTER TABLE tasting_entries_v3 RENAME TO tasting_entries")

            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_tasting_entries_coffee_id ON tasting_entries (coffee_id)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_tasting_entries_preparation_id "
                "ON tasting_entries (preparation_id)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_tasting_entries_tasted_at "
                "ON tasting_entries (tasted_at DESC)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_tasting_entries_place_label "
                "ON tasting_entries (place_label)"
            )
            conn.execute("PRAGMA user_version = 3")
            conn.execute("COMMIT")

            conn.execute("PRAGMA foreign_keys = ON")
            fk_issues = conn.execute("PRAGMA foreign_key_check").fetchall()
            if fk_issues:
                raise RuntimeError(f"Foreign key check failed after v2->v3 migration: {fk_issues}")
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Roaster CRUD
    # ------------------------------------------------------------------

    def create_roaster(self, roaster: Roaster) -> Roaster:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO roasters (
                    id, name, location, logo_rel_path, website, notes,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    roaster.id,
                    roaster.name,
                    roaster.location,
                    roaster.logo_rel_path,
                    roaster.website,
                    roaster.notes,
                    roaster.created_at,
                    roaster.updated_at,
                ),
            )
        return roaster

    def get_roaster(self, roaster_id: str) -> Roaster | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM roasters WHERE id = ?", (roaster_id,)).fetchone()
            return _row_to_roaster(row) if row is not None else None

    def list_roasters(self) -> list[Roaster]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM roasters ORDER BY name COLLATE NOCASE, created_at DESC"
            ).fetchall()
            return [_row_to_roaster(row) for row in rows]

    def list_roasters_with_counts(self) -> list[tuple[Roaster, int]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT r.*, COUNT(c.id) AS coffee_count
                FROM roasters r
                LEFT JOIN coffees c ON c.roaster_id = r.id
                GROUP BY r.id
                ORDER BY r.name COLLATE NOCASE, r.created_at DESC
                """
            ).fetchall()
            return [(_row_to_roaster(row), int(row["coffee_count"])) for row in rows]

    def update_roaster(self, roaster: Roaster) -> tuple[Roaster, str | None]:
        """Update a roaster and return (roaster, replaced_logo_rel_path)."""
        roaster.updated_at = utc_now_iso()
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT logo_rel_path FROM roasters WHERE id = ?",
                (roaster.id,),
            ).fetchone()
            if existing is None:
                raise KeyError(f"Roaster not found: {roaster.id}")
            old_logo: str | None = existing["logo_rel_path"]

            conn.execute(
                """
                UPDATE roasters
                SET name = ?, location = ?, logo_rel_path = ?, website = ?,
                    notes = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    roaster.name,
                    roaster.location,
                    roaster.logo_rel_path,
                    roaster.website,
                    roaster.notes,
                    roaster.updated_at,
                    roaster.id,
                ),
            )
        removed_logo = old_logo if old_logo and old_logo != roaster.logo_rel_path else None
        return roaster, removed_logo

    def delete_roaster(self, roaster_id: str) -> str | None:
        """Delete a roaster (unlinking referencing coffees) and return its logo path if any."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT logo_rel_path FROM roasters WHERE id = ?",
                (roaster_id,),
            ).fetchone()
            if row is None:
                return None
            logo_rel_path: str | None = row["logo_rel_path"]
            conn.execute("DELETE FROM roasters WHERE id = ?", (roaster_id,))
            return logo_rel_path

    # ------------------------------------------------------------------
    # Origin CRUD
    # ------------------------------------------------------------------

    def create_origin(self, origin: Origin) -> Origin:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO origins (
                    id, country, region, producer, altitude, notes,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    origin.id,
                    origin.country,
                    origin.region,
                    origin.producer,
                    origin.altitude,
                    origin.notes,
                    origin.created_at,
                    origin.updated_at,
                ),
            )
        return origin

    def get_origin(self, origin_id: str) -> Origin | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM origins WHERE id = ?", (origin_id,)).fetchone()
            return _row_to_origin(row) if row is not None else None

    def list_origins(self) -> list[Origin]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM origins
                ORDER BY country COLLATE NOCASE,
                         COALESCE(region, '') COLLATE NOCASE,
                         COALESCE(producer, '') COLLATE NOCASE,
                         created_at DESC
                """
            ).fetchall()
            return [_row_to_origin(row) for row in rows]

    def list_origins_with_counts(self) -> list[tuple[Origin, int]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT o.*, COUNT(co.coffee_id) AS coffee_count
                FROM origins o
                LEFT JOIN coffee_origins co ON co.origin_id = o.id
                GROUP BY o.id
                ORDER BY o.country COLLATE NOCASE,
                         COALESCE(o.region, '') COLLATE NOCASE,
                         COALESCE(o.producer, '') COLLATE NOCASE,
                         o.created_at DESC
                """
            ).fetchall()
            return [(_row_to_origin(row), int(row["coffee_count"])) for row in rows]

    def update_origin(self, origin: Origin) -> Origin:
        origin.updated_at = utc_now_iso()
        with self._connect() as conn:
            cursor = conn.execute(
                """
                UPDATE origins
                SET country = ?, region = ?, producer = ?, altitude = ?,
                    notes = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    origin.country,
                    origin.region,
                    origin.producer,
                    origin.altitude,
                    origin.notes,
                    origin.updated_at,
                    origin.id,
                ),
            )
            if cursor.rowcount == 0:
                raise KeyError(f"Origin not found: {origin.id}")
        return origin

    def delete_origin(self, origin_id: str) -> bool:
        """Delete an origin (unlinking referencing coffees) and return whether a row was removed."""
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM origins WHERE id = ?", (origin_id,))
            return cursor.rowcount > 0

    # ------------------------------------------------------------------
    # Preparation CRUD
    # ------------------------------------------------------------------

    def create_preparation(self, preparation: Preparation) -> Preparation:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO preparations (
                    id, name, brew_method, equipment, grinder, notes,
                    icon_key, icon_rel_path, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    preparation.id,
                    preparation.name,
                    preparation.brew_method,
                    preparation.equipment,
                    preparation.grinder,
                    preparation.notes,
                    preparation.icon_key,
                    preparation.icon_rel_path,
                    preparation.created_at,
                    preparation.updated_at,
                ),
            )
        return preparation

    def get_preparation(self, preparation_id: str) -> Preparation | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM preparations WHERE id = ?", (preparation_id,)
            ).fetchone()
            return _row_to_preparation(row) if row is not None else None

    def list_preparations(self) -> list[Preparation]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM preparations ORDER BY name COLLATE NOCASE, created_at DESC"
            ).fetchall()
            return [_row_to_preparation(row) for row in rows]

    def list_preparations_with_counts(self) -> list[tuple[Preparation, int]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT p.*, COUNT(t.id) AS tasting_count
                FROM preparations p
                LEFT JOIN tasting_entries t ON t.preparation_id = p.id
                GROUP BY p.id
                ORDER BY p.name COLLATE NOCASE, p.created_at DESC
                """
            ).fetchall()
            return [(_row_to_preparation(row), int(row["tasting_count"])) for row in rows]

    def update_preparation(self, preparation: Preparation) -> tuple[Preparation, str | None]:
        """Update a preparation profile and return (preparation, replaced_icon_rel_path)."""
        preparation.updated_at = utc_now_iso()
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT icon_rel_path FROM preparations WHERE id = ?",
                (preparation.id,),
            ).fetchone()
            if existing is None:
                raise KeyError(f"Preparation not found: {preparation.id}")
            old_icon: str | None = existing["icon_rel_path"]

            conn.execute(
                """
                UPDATE preparations
                SET name = ?, brew_method = ?, equipment = ?, grinder = ?,
                    notes = ?, icon_key = ?, icon_rel_path = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    preparation.name,
                    preparation.brew_method,
                    preparation.equipment,
                    preparation.grinder,
                    preparation.notes,
                    preparation.icon_key,
                    preparation.icon_rel_path,
                    preparation.updated_at,
                    preparation.id,
                ),
            )
        removed_icon = old_icon if old_icon and old_icon != preparation.icon_rel_path else None
        return preparation, removed_icon

    def delete_preparation(self, preparation_id: str) -> str | None:
        """Delete a preparation (unlinking tastings) and return its custom icon path if any."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT icon_rel_path FROM preparations WHERE id = ?",
                (preparation_id,),
            ).fetchone()
            if row is None:
                return None
            icon_rel_path: str | None = row["icon_rel_path"]
            conn.execute("DELETE FROM preparations WHERE id = ?", (preparation_id,))
            return icon_rel_path

    def list_tastings_for_preparation(self, preparation_id: str) -> list[TastingWithCoffee]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT t.*, c.name AS coffee_name,
                       r.name AS coffee_roaster,
                       r.logo_rel_path AS coffee_roaster_logo_rel_path,
                       p.name AS preparation_name,
                       p.icon_key AS preparation_icon_key,
                       p.icon_rel_path AS preparation_icon_rel_path
                FROM tasting_entries t
                JOIN coffees c ON c.id = t.coffee_id
                LEFT JOIN roasters r ON r.id = c.roaster_id
                LEFT JOIN preparations p ON p.id = t.preparation_id
                WHERE t.preparation_id = ?
                ORDER BY t.tasted_at DESC, t.created_at DESC
                """,
                (preparation_id,),
            ).fetchall()
            flavours_map = self._fetch_flavours_map(conn, [row["id"] for row in rows])
            return [
                TastingWithCoffee(
                    tasting=_row_to_tasting(row, flavours_map.get(row["id"], ())),
                    coffee_name=row["coffee_name"],
                    coffee_roaster=row["coffee_roaster"],
                    coffee_roaster_logo_rel_path=row["coffee_roaster_logo_rel_path"],
                    preparation_name=row["preparation_name"],
                    preparation_icon_key=row["preparation_icon_key"],
                    preparation_icon_rel_path=row["preparation_icon_rel_path"],
                )
                for row in rows
            ]

    # ------------------------------------------------------------------
    # Coffee CRUD
    # ------------------------------------------------------------------

    def _fetch_coffee_origins_map(
        self, conn: sqlite3.Connection, coffee_ids: list[str]
    ) -> dict[str, tuple[str, ...]]:
        if not coffee_ids:
            return {}
        placeholders = ",".join("?" for _ in coffee_ids)
        rows = conn.execute(
            f"""
            SELECT coffee_id, origin_id FROM coffee_origins
            WHERE coffee_id IN ({placeholders})
            ORDER BY position ASC, origin_id ASC
            """,
            coffee_ids,
        ).fetchall()
        grouped: dict[str, list[str]] = {cid: [] for cid in coffee_ids}
        for row in rows:
            grouped[row["coffee_id"]].append(row["origin_id"])
        return {cid: tuple(oids) for cid, oids in grouped.items()}

    def _replace_coffee_origins(
        self, conn: sqlite3.Connection, coffee_id: str, origin_ids: tuple[str, ...]
    ) -> None:
        conn.execute("DELETE FROM coffee_origins WHERE coffee_id = ?", (coffee_id,))
        if origin_ids:
            conn.executemany(
                """
                INSERT INTO coffee_origins (coffee_id, origin_id, position)
                VALUES (?, ?, ?)
                """,
                [(coffee_id, origin_id, idx) for idx, origin_id in enumerate(origin_ids)],
            )

    def create_coffee(self, coffee: Coffee) -> Coffee:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO coffees (
                    id, name, roaster_id, process, roast_level, notes,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    coffee.id,
                    coffee.name,
                    coffee.roaster_id,
                    coffee.process,
                    coffee.roast_level,
                    coffee.notes,
                    coffee.created_at,
                    coffee.updated_at,
                ),
            )
            self._replace_coffee_origins(conn, coffee.id, coffee.origin_ids)
        return coffee

    def get_coffee(self, coffee_id: str) -> Coffee | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM coffees WHERE id = ?", (coffee_id,)).fetchone()
            if row is None:
                return None
            origins_map = self._fetch_coffee_origins_map(conn, [coffee_id])
            return _row_to_coffee(row, origins_map.get(coffee_id, ()))

    def list_coffees(self) -> list[Coffee]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM coffees ORDER BY name COLLATE NOCASE, created_at DESC"
            ).fetchall()
            origins_map = self._fetch_coffee_origins_map(conn, [row["id"] for row in rows])
            return [_row_to_coffee(row, origins_map.get(row["id"], ())) for row in rows]

    def list_coffees_with_counts(self) -> list[tuple[Coffee, int]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT c.*, COUNT(t.id) AS tasting_count
                FROM coffees c
                LEFT JOIN tasting_entries t ON t.coffee_id = c.id
                GROUP BY c.id
                ORDER BY c.name COLLATE NOCASE, c.created_at DESC
                """
            ).fetchall()
            origins_map = self._fetch_coffee_origins_map(conn, [row["id"] for row in rows])
            return [
                (_row_to_coffee(row, origins_map.get(row["id"], ())), int(row["tasting_count"]))
                for row in rows
            ]

    def list_coffees_for_roaster(self, roaster_id: str) -> list[tuple[Coffee, int]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT c.*, COUNT(t.id) AS tasting_count
                FROM coffees c
                LEFT JOIN tasting_entries t ON t.coffee_id = c.id
                WHERE c.roaster_id = ?
                GROUP BY c.id
                ORDER BY c.name COLLATE NOCASE, c.created_at DESC
                """,
                (roaster_id,),
            ).fetchall()
            origins_map = self._fetch_coffee_origins_map(conn, [row["id"] for row in rows])
            return [
                (_row_to_coffee(row, origins_map.get(row["id"], ())), int(row["tasting_count"]))
                for row in rows
            ]

    def list_coffees_for_origin(self, origin_id: str) -> list[tuple[Coffee, int]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT c.*, COUNT(t.id) AS tasting_count
                FROM coffees c
                JOIN coffee_origins co ON co.coffee_id = c.id
                LEFT JOIN tasting_entries t ON t.coffee_id = c.id
                WHERE co.origin_id = ?
                GROUP BY c.id
                ORDER BY c.name COLLATE NOCASE, c.created_at DESC
                """,
                (origin_id,),
            ).fetchall()
            origins_map = self._fetch_coffee_origins_map(conn, [row["id"] for row in rows])
            return [
                (_row_to_coffee(row, origins_map.get(row["id"], ())), int(row["tasting_count"]))
                for row in rows
            ]

    def update_coffee(self, coffee: Coffee) -> Coffee:
        coffee.updated_at = utc_now_iso()
        with self._connect() as conn:
            cursor = conn.execute(
                """
                UPDATE coffees
                SET name = ?, roaster_id = ?, process = ?,
                    roast_level = ?, notes = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    coffee.name,
                    coffee.roaster_id,
                    coffee.process,
                    coffee.roast_level,
                    coffee.notes,
                    coffee.updated_at,
                    coffee.id,
                ),
            )
            if cursor.rowcount == 0:
                raise KeyError(f"Coffee not found: {coffee.id}")
            self._replace_coffee_origins(conn, coffee.id, coffee.origin_ids)
        return coffee

    def delete_coffee(self, coffee_id: str) -> list[str]:
        """Delete a coffee (cascading its tastings) and return removed photo paths."""
        with self._connect() as conn:
            photo_rows = conn.execute(
                """
                SELECT photo_rel_path FROM tasting_entries
                WHERE coffee_id = ? AND photo_rel_path IS NOT NULL
                """,
                (coffee_id,),
            ).fetchall()
            removed_photos = [row["photo_rel_path"] for row in photo_rows]
            conn.execute("DELETE FROM coffees WHERE id = ?", (coffee_id,))
            return removed_photos

    # ------------------------------------------------------------------
    # Tasting entry CRUD
    # ------------------------------------------------------------------

    def _fetch_flavours_map(
        self, conn: sqlite3.Connection, tasting_ids: list[str]
    ) -> dict[str, tuple[FlavourSelection, ...]]:
        if not tasting_ids:
            return {}
        placeholders = ",".join("?" for _ in tasting_ids)
        rows = conn.execute(
            f"""
            SELECT * FROM tasting_flavours
            WHERE tasting_id IN ({placeholders})
            ORDER BY category_label COLLATE NOCASE, descriptor_label COLLATE NOCASE
            """,
            tasting_ids,
        ).fetchall()
        grouped: dict[str, list[FlavourSelection]] = {tid: [] for tid in tasting_ids}
        for row in rows:
            grouped[row["tasting_id"]].append(_row_to_flavour(row))
        return {tid: tuple(items) for tid, items in grouped.items()}

    def _replace_flavours(
        self,
        conn: sqlite3.Connection,
        tasting_id: str,
        flavours: tuple[FlavourSelection, ...],
    ) -> None:
        conn.execute("DELETE FROM tasting_flavours WHERE tasting_id = ?", (tasting_id,))
        if flavours:
            conn.executemany(
                """
                INSERT INTO tasting_flavours (
                    tasting_id, taxonomy_version, category_key, descriptor_key,
                    category_label, descriptor_label
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        tasting_id,
                        item.taxonomy_version,
                        item.category_key,
                        item.descriptor_key,
                        item.category_label,
                        item.descriptor_label,
                    )
                    for item in flavours
                ],
            )

    def create_tasting(self, entry: TastingEntry) -> TastingEntry:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO tasting_entries (
                    id, coffee_id, tasted_at, place_label, context_type,
                    preparation_id, brew_method, serving_style, temperature, milk,
                    prep_notes, rating, impressions, photo_rel_path,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.id,
                    entry.coffee_id,
                    entry.tasted_at,
                    entry.place_label,
                    entry.context_type,
                    entry.preparation_id,
                    entry.brew_method,
                    entry.serving_style,
                    entry.temperature,
                    entry.milk,
                    entry.prep_notes,
                    entry.rating,
                    entry.impressions,
                    entry.photo_rel_path,
                    entry.created_at,
                    entry.updated_at,
                ),
            )
            self._replace_flavours(conn, entry.id, entry.flavours)
        return entry

    def get_tasting(self, tasting_id: str) -> TastingEntry | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM tasting_entries WHERE id = ?", (tasting_id,)
            ).fetchone()
            if row is None:
                return None
            flavours_map = self._fetch_flavours_map(conn, [tasting_id])
            return _row_to_tasting(row, flavours_map.get(tasting_id, ()))

    def list_tastings_for_coffee(self, coffee_id: str) -> list[TastingEntry]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM tasting_entries
                WHERE coffee_id = ?
                ORDER BY tasted_at DESC, created_at DESC
                """,
                (coffee_id,),
            ).fetchall()
            flavours_map = self._fetch_flavours_map(conn, [row["id"] for row in rows])
            return [_row_to_tasting(row, flavours_map.get(row["id"], ())) for row in rows]

    def list_recent_tastings(self, limit: int | None = None) -> list[TastingWithCoffee]:
        query = """
            SELECT t.*, c.name AS coffee_name,
                   r.name AS coffee_roaster,
                   r.logo_rel_path AS coffee_roaster_logo_rel_path,
                   p.name AS preparation_name,
                   p.icon_key AS preparation_icon_key,
                   p.icon_rel_path AS preparation_icon_rel_path
            FROM tasting_entries t
            JOIN coffees c ON c.id = t.coffee_id
            LEFT JOIN roasters r ON r.id = c.roaster_id
            LEFT JOIN preparations p ON p.id = t.preparation_id
            ORDER BY t.tasted_at DESC, t.created_at DESC
        """
        params: tuple[object, ...] = ()
        if limit is not None:
            query += " LIMIT ?"
            params = (limit,)
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
            flavours_map = self._fetch_flavours_map(conn, [row["id"] for row in rows])
            return [
                TastingWithCoffee(
                    tasting=_row_to_tasting(row, flavours_map.get(row["id"], ())),
                    coffee_name=row["coffee_name"],
                    coffee_roaster=row["coffee_roaster"],
                    coffee_roaster_logo_rel_path=row["coffee_roaster_logo_rel_path"],
                    preparation_name=row["preparation_name"],
                    preparation_icon_key=row["preparation_icon_key"],
                    preparation_icon_rel_path=row["preparation_icon_rel_path"],
                )
                for row in rows
            ]

    def update_tasting(self, entry: TastingEntry) -> tuple[TastingEntry, str | None]:
        """Update a tasting entry and return (entry, replaced_photo_rel_path)."""
        entry.updated_at = utc_now_iso()
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT photo_rel_path FROM tasting_entries WHERE id = ?",
                (entry.id,),
            ).fetchone()
            if existing is None:
                raise KeyError(f"Tasting entry not found: {entry.id}")
            old_photo: str | None = existing["photo_rel_path"]

            conn.execute(
                """
                UPDATE tasting_entries
                SET coffee_id = ?, tasted_at = ?, place_label = ?,
                    context_type = ?, preparation_id = ?, brew_method = ?,
                    serving_style = ?, temperature = ?, milk = ?, prep_notes = ?,
                    rating = ?, impressions = ?, photo_rel_path = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    entry.coffee_id,
                    entry.tasted_at,
                    entry.place_label,
                    entry.context_type,
                    entry.preparation_id,
                    entry.brew_method,
                    entry.serving_style,
                    entry.temperature,
                    entry.milk,
                    entry.prep_notes,
                    entry.rating,
                    entry.impressions,
                    entry.photo_rel_path,
                    entry.updated_at,
                    entry.id,
                ),
            )
            self._replace_flavours(conn, entry.id, entry.flavours)

        removed_photo = old_photo if old_photo and old_photo != entry.photo_rel_path else None
        return entry, removed_photo

    def delete_tasting(self, tasting_id: str) -> str | None:
        """Delete a tasting entry and return its removed photo_rel_path if any."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT photo_rel_path FROM tasting_entries WHERE id = ?",
                (tasting_id,),
            ).fetchone()
            if row is None:
                return None
            photo_rel_path: str | None = row["photo_rel_path"]
            conn.execute("DELETE FROM tasting_entries WHERE id = ?", (tasting_id,))
            return photo_rel_path

    def list_place_labels(self) -> list[str]:
        """Return distinct previously saved place labels in case-insensitive order."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT place_label FROM tasting_entries
                ORDER BY place_label COLLATE NOCASE
                """
            ).fetchall()
            return [row["place_label"] for row in rows]

    def _distinct_casefolded(self, values: list[str]) -> list[str]:
        seen: dict[str, str] = {}
        for raw in values:
            cleaned = raw.strip()
            if cleaned:
                seen.setdefault(cleaned.casefold(), cleaned)
        return sorted(seen.values(), key=str.casefold)

    def list_process_methods(self) -> list[str]:
        """Return distinct previously saved non-empty coffee process values."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT process FROM coffees
                WHERE process IS NOT NULL AND TRIM(process) != ''
                ORDER BY process COLLATE NOCASE
                """
            ).fetchall()
            return self._distinct_casefolded([str(row["process"]) for row in rows])

    def list_brew_methods(self) -> list[str]:
        """Return distinct saved brew methods across tastings and preparation profiles."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT brew_method FROM tasting_entries
                WHERE brew_method IS NOT NULL AND TRIM(brew_method) != ''
                UNION
                SELECT brew_method FROM preparations
                WHERE brew_method IS NOT NULL AND TRIM(brew_method) != ''
                ORDER BY brew_method COLLATE NOCASE
                """
            ).fetchall()
            return self._distinct_casefolded([str(row["brew_method"]) for row in rows])

    def list_serving_styles(self) -> list[str]:
        """Return distinct previously saved non-empty serving styles."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT serving_style FROM tasting_entries
                WHERE serving_style IS NOT NULL AND TRIM(serving_style) != ''
                ORDER BY serving_style COLLATE NOCASE
                """
            ).fetchall()
            return self._distinct_casefolded([str(row["serving_style"]) for row in rows])

    def list_milk_options(self) -> list[str]:
        """Return distinct previously saved non-empty milk options."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT milk FROM tasting_entries
                WHERE milk IS NOT NULL AND TRIM(milk) != ''
                ORDER BY milk COLLATE NOCASE
                """
            ).fetchall()
            return self._distinct_casefolded([str(row["milk"]) for row in rows])

    async def persist(self) -> None:
        """No-op for native SQLite because mutations commit directly to disk."""
        return None
