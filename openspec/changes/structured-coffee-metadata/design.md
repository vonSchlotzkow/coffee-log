# Design

## Context

See [proposal.md](proposal.md) for motivation and scope, and the delta specs in [specs/coffee-journal/spec.md](specs/coffee-journal/spec.md) and [specs/web-runtime/spec.md](specs/web-runtime/spec.md) for behavioral contracts.

CoffeeLog currently models `Coffee` with plain-text optional `roaster`, `origin`, and `process` strings (`src/coffeelog/models.py`), persisted through a dual-backend `JournalRepository` protocol:
- Native desktop/mobile: `CoffeeJournalDB` (SQLite, `SCHEMA_VERSION = 1`) + `AppStorage` (filesystem under `photos/`).
- Static web (Pyodide/WASM): `WebJournalRepository` (`SharedPreferences` JSON under `coffeelog.journal.v1`, `WEB_SCHEMA_VERSION = 1`) + `WebPhotoStorage` (base64 in `SharedPreferences` with a 1.5 MB per-image limit).

The Flet UI currently exposes a 2-tab home `NavigationBar` (**Tastings**, **Coffees**) with inline coffee creation inside `tasting_editor_view.py` and an edit dialog inside `coffee_detail_view.py`.

## Goals / Non-Goals

**Goals:**
- Normalize `Roaster` (`0..1`) and `Origin` (`0..N`) into first-class reusable entities across both native SQLite and static-web repositories behind a unified `JournalRepository` protocol.
- Structure coffee `process` with built-in fermentation presets plus reusable user-entered custom values.
- Reuse the existing bytes-backed image pipeline (`AppStorage` and `WebPhotoStorage`) for roaster logos with identical validation, rendering, replacement, and deletion cleanup.
- Perform automatic, lossless, case-insensitively deduplicated v1 -> v2 migration on both SQLite and static-web storage.
- Keep tasting entry logging fast with inline pick-or-create dialogs for roasters and origins, while providing dedicated **Roasters** and **Origins** tabs and detail views for browsing and editing.

**Non-Goals:**
- Splitting `TastingEntry` preparation into brewing method vs. serving style (deferred to a separate follow-up change).
- Per-origin processing or blend percentage weights on `(coffee, origin)` links.
- Remote logo fetching, URL scraping, or cloud sync backends.

## Decisions

### 1. Domain Models (`src/coffeelog/models.py`)

- Add `PROCESS_METHODS: tuple[str, ...]`:
  `("Washed", "Natural", "Honey", "Anaerobic", "Wet-hulled", "Carbonic maceration", "Decaf")`.
- Add `Roaster` dataclass:
  - `id`, `name` (required), `location` (optional), `logo_rel_path` (optional), `website` (optional), `notes` (optional), `created_at`, `updated_at`.
- Add `Origin` dataclass:
  - `id`, `country` (required), `region` (optional), `producer` (optional), `altitude` (optional), `notes` (optional), `created_at`, `updated_at`.
  - Add a `display_label` property joining non-empty `(country, region, producer)` with `" · "` so coarse origins (`"Colombia"`) and specific origins (`"Ethiopia · Yirgacheffe · Worka Sakaro"`) render consistently across dropdowns, chips, and cards.
- Update `Coffee` dataclass:
  - Replace plain-text `roaster` and `origin` fields with `roaster_id: str | None = None` and `origin_ids: tuple[str, ...] = ()` (deduplicated while preserving selection order).
  - Keep `process: str | None = None`, `roast_level: str | None = None`, `notes: str | None = None`, and timestamps.
- Keep `TastingWithCoffee.coffee_roaster: str | None` resolved by repository queries (via the linked `Roaster.name`) so tasting list cards keep displaying the roaster name without extra N+1 lookups.
- Add lightweight list/summary helpers on `JournalRepository` (e.g., `list_roasters_with_counts()`, `list_origins_with_counts()`, `list_coffees_for_roaster()`, `list_coffees_for_origin()`, `list_process_methods()`).

*Alternatives considered*: Keeping legacy `roaster`/`origin` string fields alongside `roaster_id`/`origin_ids` on `Coffee`. Rejected because dual fields create synchronization bugs whenever a roaster or origin is renamed or deleted.

### 2. SQLite Schema v2 and v1 -> v2 Migration (`src/coffeelog/db.py`)

- Bump `SCHEMA_VERSION = 2`.
- Add tables:
  - `roasters (id TEXT PRIMARY KEY, name TEXT NOT NULL, location TEXT, logo_rel_path TEXT, website TEXT, notes TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)`
  - `origins (id TEXT PRIMARY KEY, country TEXT NOT NULL, region TEXT, producer TEXT, altitude TEXT, notes TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL)`
  - `coffee_origins (coffee_id TEXT NOT NULL, origin_id TEXT NOT NULL, position INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (coffee_id, origin_id), FOREIGN KEY (coffee_id) REFERENCES coffees (id) ON DELETE CASCADE, FOREIGN KEY (origin_id) REFERENCES origins (id) ON DELETE CASCADE)`
- Update `coffees` table to replace `roaster`/`origin` text columns with `roaster_id TEXT REFERENCES roasters (id) ON DELETE SET NULL`, plus indexes on `coffees(roaster_id)` and `coffee_origins(origin_id)`.
- Deletion semantics enforced directly by SQLite foreign keys:
  - Deleting a `Roaster` sets `coffees.roaster_id = NULL` (`ON DELETE SET NULL`) and returns `logo_rel_path` for storage cleanup.
  - Deleting an `Origin` removes rows from `coffee_origins` (`ON DELETE CASCADE`) without touching `coffees` or `tasting_entries`.
  - Deleting a `Coffee` continues cascading its `tasting_entries` and `coffee_origins` links without deleting referenced `Roaster` or `Origin` records.
- v1 -> v2 migration in `init_schema()`:
  1. When `current == 1`, execute inside a transaction with `PRAGMA foreign_keys = OFF`:
  2. Create `roasters`, `origins`, and `coffee_origins`.
  3. Read all rows from legacy `coffees`. Deduplicate non-empty trimmed `roaster` values by `casefold()` into `roasters` (`name = trimmed`), and deduplicate non-empty trimmed `origin` values by `casefold()` into `origins` (`country = trimmed`).
  4. Create `coffees_v2` with the v2 schema, copy migrated rows with mapped `roaster_id`, drop old `coffees`, rename `coffees_v2` to `coffees`, recreate indexes, and insert `coffee_origins` links.
  5. Re-enable `PRAGMA foreign_keys = ON`, verify `PRAGMA foreign_key_check` returns no violations, and set `PRAGMA user_version = 2`.

*Alternatives considered*: Adding `roaster_id` via `ALTER TABLE` while keeping unused `roaster`/`origin` columns. Rejected because SQLite `ALTER TABLE` cannot cleanly add `ON DELETE SET NULL` FKs and leaving dead columns creates drift between fresh and migrated databases.

### 3. Static-Web Repository v2 & Migration (`src/coffeelog/web_store.py`)

- Bump `WEB_SCHEMA_VERSION = 2` while retaining `JOURNAL_STORAGE_KEY = "coffeelog.journal.v1"` so existing browser snapshots are read from the same key without leaving orphaned keys behind.
- During `WebJournalRepository.load()`:
  - Accept both `schema_version == 1` and `schema_version == 2`.
  - For `schema_version == 1`: parse coffees and tastings, deduplicate legacy `coffee["roaster"]` and `coffee["origin"]` strings case-insensitively into `Roaster` and `Origin` records, rewrite each `Coffee` with `roaster_id` and `origin_ids`, and mark a `migrated_from_v1` flag so `main.py` immediately calls `await web_db.persist()` to commit the v2 snapshot.
  - For `schema_version == 2`: parse `roasters`, `origins`, `coffees`, and `tastings`, validating referential integrity (`coffee.roaster_id` in `roasters` when set, all `coffee.origin_ids` in `origins`, all `tasting.coffee_id` in `coffees`).
- Implement `delete_roaster` (unsets `roaster_id` on referencing coffees, returns `logo_rel_path`) and `delete_origin` (removes `origin_id` from referencing coffees' `origin_ids`) in memory with identical semantics to SQLite.
- Update `referenced_photo_paths()` (or add `referenced_media_paths()`) to include both tasting `photo_rel_path` values and roaster `logo_rel_path` values so `WebPhotoStorage.load(...)` hydrates logos on startup.

### 4. Shared Media Storage for Photos and Roaster Logos (`src/coffeelog/storage.py`, `src/coffeelog/web_store.py`)

- Keep tasting photos at `photos/<tasting_id><ext>` and store roaster logos at `logos/<roaster_id><ext>` (`LOGOS_DIR_NAME = "logos"`).
- Extend `PhotoStorage` protocol, `AppStorage`, and `WebPhotoStorage` with `save_logo(source_path, roaster_id)` and `save_logo_bytes(data, filename, roaster_id)`, while existing read/resolve/delete/persist/remove helpers operate safely on both `photos/...` and `logos/...` relative paths.
- Reuse `validate_photo_extension`, `MAX_WEB_PHOTO_BYTES`, and strict relative-path validation (no absolute paths, no `..`, restricted to `photos/` or `logos/`).
- Keep `WebPhotoStorage` using `PHOTO_STORAGE_PREFIX` (`coffeelog.photo.<rel_path>`) so existing web tasting photo keys remain untouched while logos live cleanly at `coffeelog.photo.logos/<roaster_id><ext>`.

*Alternatives considered*: Creating a separate `LogoStorage` class and storage prefix. Rejected because logos share the exact same bytes-picking, extension validation, 1.5 MB web quota check, and cleanup lifecycle as tasting photos.

### 5. UI Navigation, Pickers, and Views (`src/coffeelog/main.py`, `src/coffeelog/views/`)

- **4-tab `NavigationBar`** in `journal_view.py`:
  - Tab 0: **Tastings** (FAB: `Log tasting`)
  - Tab 1: **Coffees** (cards show coffee name, roaster thumbnail/name, origin labels, process, roast level, tasting count; FAB: `Add coffee` or `Log tasting` -> `Add coffee` opens the coffee editor dialog directly, while `Log tasting` remains on Tastings and inside Coffee detail).
  - Tab 2: **Roasters** (cards show roaster logo thumbnail or fallback icon, name, location, coffee count; FAB: `Add roaster`).
  - Tab 3: **Origins** (cards show origin display label, altitude, coffee count; FAB: `Add origin`).
- **Detail views & routes** in `main.py`:
  - `/roasters/<id>` (`roaster_detail_view.py`): displays logo, name, location, website, notes, edit/delete actions, and clickable cards for all coffees linked to this roaster.
  - `/origins/<id>` (`origin_detail_view.py`): displays country, region, producer/farm, altitude, notes, edit/delete actions, and clickable cards for all coffees linked to this origin.
  - `/coffees/<id>` (`coffee_detail_view.py`): displays linked roaster (with logo thumbnail, clickable to `/roasters/<id>`), linked origins (clickable chips to `/origins/<id>`), process, roast level, notes, edit/delete actions, and tasting entries.
- **Reusable dialogs & inline creation** (`_coffee_dialogs.py` / `roaster_view.py` / `origin_view.py`):
  - **Roaster editor dialog**: name*, location, website, notes, and bytes-backed logo picker (choose/replace/remove with live preview). Triggered from the Roasters tab FAB, Roaster detail edit button, and `+ New` button next to the roaster dropdown in coffee forms.
  - **Origin editor dialog**: country*, region, producer/farm, altitude, notes. Triggered from the Origins tab FAB, Origin detail edit button, and `+ New` button next to the origins picker in coffee forms.
  - **Coffee metadata fields** (shared between `tasting_editor_view.py` inline coffee section and coffee add/edit dialogs):
    - Roaster `Dropdown` (with `"None"` option) + `+ New` button (immediately refreshes dropdown and selects the newly created roaster).
    - Origins multi-select chip row (toggles 0..N origins) + `+ New` button (immediately adds and selects the newly created origin).
    - Process `TextField` + quick-pick `Chip` row combining `PROCESS_METHODS` presets and `db.list_process_methods()` custom values (matching the existing `place_label` + chips interaction pattern).

*Alternatives considered*: Nesting inline roaster and origin forms directly inside the tasting editor card. Rejected because nested multi-field inline forms make the tasting editor overly tall and complex; lightweight modal dialogs keep the tasting form compact while preserving in-progress tasting state.

## Risks / Trade-offs

- **SQLite v1 -> v2 table rebuild could fail mid-migration on unexpected legacy data** -> Execute migration in a single atomic transaction, trim/deduplicate nullable text defensively, run `PRAGMA foreign_key_check` before commit, and cover real v1 DB fixtures in `tests/test_db.py`.
- **Browser `SharedPreferences` quota pressure from storing both tasting photos and roaster logos** -> Enforce `MAX_WEB_PHOTO_BYTES` before persistence, roll back in-memory mutations on `OSError`, and remove replaced/deleted logo keys immediately so no orphaned payloads remain.
- **Flet nested dialogs (opening `+ New roaster` from inside `Edit coffee` dialog)** -> Flet supports one active `page.show_dialog` cleanly at a time; make coffee editing either a dedicated route/view (`/coffees/new`, `/coffees/<id>/edit`) or restore the parent dialog state cleanly. Using a lightweight dedicated Coffee editor view (or keeping inline creation in `tasting_editor_view` where there is no parent dialog and using a Coffee editor view for `/coffees/<id>/edit` and `/coffees/new`) eliminates nested-dialog stacking issues completely across native and web!
- **Static-web v1 -> v2 migration if user reloads before editing anything** -> Persist the migrated v2 payload right after `web_db.load()` in `main.py` (showing a non-fatal warning snackbar if persistence fails while keeping the in-memory migrated journal usable).

## Migration Plan

1. **Native SQLite**: `CoffeeJournalDB.init_schema()` detects `PRAGMA user_version == 1` on startup and automatically upgrades to v2 inside a transaction. No manual user action is required.
2. **Static web**: `WebJournalRepository.load()` detects `schema_version == 1`, upgrades in memory to v2, and `main.py` immediately calls `await web_db.persist()` to save the v2 snapshot under `coffeelog.journal.v1`.
3. **Rollback**: Because v2 is a local-only client schema upgrade, backups of `coffeelog.db` remain valid for older app versions; no remote service coordination is required.
