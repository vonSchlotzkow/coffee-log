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
    TastingEntry,
    TastingWithCoffee,
    utc_now_iso,
)

SCHEMA_VERSION = 1

_SCHEMA_V1 = """
CREATE TABLE IF NOT EXISTS coffees (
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

CREATE TABLE IF NOT EXISTS tasting_entries (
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

CREATE INDEX IF NOT EXISTS idx_tasting_entries_coffee_id
    ON tasting_entries (coffee_id);
CREATE INDEX IF NOT EXISTS idx_tasting_entries_tasted_at
    ON tasting_entries (tasted_at DESC);
CREATE INDEX IF NOT EXISTS idx_tasting_entries_place_label
    ON tasting_entries (place_label);
"""


def _row_to_coffee(row: sqlite3.Row) -> Coffee:
    return Coffee(
        id=row["id"],
        name=row["name"],
        roaster=row["roaster"],
        origin=row["origin"],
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
        brew_method=row["brew_method"],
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

    def create_coffee(self, coffee: Coffee) -> Coffee: ...
    def get_coffee(self, coffee_id: str) -> Coffee | None: ...
    def list_coffees(self) -> list[Coffee]: ...
    def list_coffees_with_counts(self) -> list[tuple[Coffee, int]]: ...
    def update_coffee(self, coffee: Coffee) -> Coffee: ...
    def delete_coffee(self, coffee_id: str) -> list[str]: ...
    def create_tasting(self, entry: TastingEntry) -> TastingEntry: ...
    def get_tasting(self, tasting_id: str) -> TastingEntry | None: ...
    def list_tastings_for_coffee(self, coffee_id: str) -> list[TastingEntry]: ...
    def list_recent_tastings(self, limit: int | None = None) -> list[TastingWithCoffee]: ...
    def update_tasting(self, entry: TastingEntry) -> tuple[TastingEntry, str | None]: ...
    def delete_tasting(self, tasting_id: str) -> str | None: ...
    def list_place_labels(self) -> list[str]: ...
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
        with self._connect() as conn:
            current = int(conn.execute("PRAGMA user_version").fetchone()[0])
            if current < 1:
                conn.executescript(_SCHEMA_V1)
                conn.execute("PRAGMA foreign_keys = ON")
                conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    # ------------------------------------------------------------------
    # Coffee CRUD
    # ------------------------------------------------------------------

    def create_coffee(self, coffee: Coffee) -> Coffee:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO coffees (
                    id, name, roaster, origin, process, roast_level, notes,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    coffee.id,
                    coffee.name,
                    coffee.roaster,
                    coffee.origin,
                    coffee.process,
                    coffee.roast_level,
                    coffee.notes,
                    coffee.created_at,
                    coffee.updated_at,
                ),
            )
        return coffee

    def get_coffee(self, coffee_id: str) -> Coffee | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM coffees WHERE id = ?", (coffee_id,)).fetchone()
            return _row_to_coffee(row) if row is not None else None

    def list_coffees(self) -> list[Coffee]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM coffees ORDER BY name COLLATE NOCASE, created_at DESC"
            ).fetchall()
            return [_row_to_coffee(row) for row in rows]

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
            return [(_row_to_coffee(row), int(row["tasting_count"])) for row in rows]

    def update_coffee(self, coffee: Coffee) -> Coffee:
        coffee.updated_at = utc_now_iso()
        with self._connect() as conn:
            cursor = conn.execute(
                """
                UPDATE coffees
                SET name = ?, roaster = ?, origin = ?, process = ?,
                    roast_level = ?, notes = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    coffee.name,
                    coffee.roaster,
                    coffee.origin,
                    coffee.process,
                    coffee.roast_level,
                    coffee.notes,
                    coffee.updated_at,
                    coffee.id,
                ),
            )
            if cursor.rowcount == 0:
                raise KeyError(f"Coffee not found: {coffee.id}")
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
                    brew_method, prep_notes, rating, impressions,
                    photo_rel_path, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.id,
                    entry.coffee_id,
                    entry.tasted_at,
                    entry.place_label,
                    entry.context_type,
                    entry.brew_method,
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
            SELECT t.*, c.name AS coffee_name, c.roaster AS coffee_roaster
            FROM tasting_entries t
            JOIN coffees c ON c.id = t.coffee_id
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
                    context_type = ?, brew_method = ?, prep_notes = ?,
                    rating = ?, impressions = ?, photo_rel_path = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    entry.coffee_id,
                    entry.tasted_at,
                    entry.place_label,
                    entry.context_type,
                    entry.brew_method,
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

    async def persist(self) -> None:
        """No-op for native SQLite because mutations commit directly to disk."""
        return None
