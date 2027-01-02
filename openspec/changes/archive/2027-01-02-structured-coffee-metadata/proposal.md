# Proposal

## Why

Logging coffees in CoffeeLog currently stores `roaster`, `origin`, and `process` as unstructured plain-text fields on each coffee record, forcing users to retype known roasters and origins repeatedly with no way to capture shared metadata (such as a roaster's location or logo) or model multi-origin blends. Structuring roasters, origins, and fermentation/processing methods as reusable metadata makes coffee logging faster, richer, and more consistent across repeated entries.

## What Changes

- Introduce a first-class reusable **Roaster** entity (`0..1` per coffee) with `name` (required), `location`, `logo` (image), `website`, and `notes`.
- Introduce a first-class reusable **Origin** entity (`0..N` per coffee, supporting unknown/unset, single-origin, and multi-origin blends) with `country` (required), `region`, `producer/farm`, `altitude`, and `notes`.
- Structure coffee **process / fermentation** metadata with common presets (Washed, Natural, Honey, Anaerobic, Wet-hulled, Carbonic maceration, Decaf) plus reusable custom values.
- Update coffee creation and editing flows (including inline coffee creation in the tasting editor) so users can select existing roasters, origins, and processes or quick-add new ones inline without leaving the workflow.
- Expand bottom navigation from 2 tabs to 4 tabs (**Tastings**, **Coffees**, **Roasters**, **Origins**) with dedicated list, detail, create, and edit views where Roaster and Origin detail pages also list linked coffees.
- Ensure deleting a roaster or origin safely unlinks it from coffees without deleting any coffees or tasting entries.
- Migrate existing v1 SQLite databases and v1 static-web browser storage snapshots to v2 by converting existing plain-text `roaster` and `origin` strings into deduplicated structured records automatically.
- Extend bytes-based image storage (`AppStorage` and `WebPhotoStorage`) to support roaster logos (validation, preview, persistence, replacement, and deletion cleanup) across native and static-web builds.

### Out of Scope

- Structured brewing method vs. serving style on tasting entries (e.g., brewed as espresso, served as cappuccino / latte macchiato / espresso) — planned as a separate follow-up change.
- Per-origin processing or blend percentage weights on each `(coffee, origin)` link.
- Coffee physical form tracking (whole bean vs. ground powder / capsules).

## Capabilities

### New Capabilities

<!-- None: structured coffee metadata extends existing journal and web-runtime capabilities. -->

### Modified Capabilities

- `coffee-journal`: Add reusable Roaster and Origin entities (with 0..1 roaster and 0..N origins per coffee), structured coffee fermentation/process selection, inline pick-or-create and dedicated browsing/editing flows, safe unlink deletion semantics, and automatic migration of existing plain-text roaster/origin data.
- `web-runtime`: Extend browser-persistent journal storage (v1 -> v2 migration and persistence of roasters, origins, and coffee-origin links) and extend bytes-based image handling to support roaster logos with quota/type validation and orphan cleanup.

## Impact

- **Domain models & validation**: `src/coffeelog/models.py` (new `Roaster`, `Origin`, `PROCESS_METHODS`, updated `Coffee` and joined display models).
- **Persistence & migrations**: `src/coffeelog/db.py` (SQLite schema v2, `roasters`, `origins`, `coffee_origins` tables, v1 -> v2 migration, `JournalRepository` protocol extensions) and `src/coffeelog/web_store.py` (`WEB_SCHEMA_VERSION = 2`, v1 -> v2 hydration/migration, logo storage support).
- **Media storage**: `src/coffeelog/storage.py` (generalize/extend `PhotoStorage` / `AppStorage` for roaster logos alongside tasting photos).
- **UI & routing**: `src/coffeelog/main.py`, `src/coffeelog/views/journal_view.py`, `src/coffeelog/views/coffee_detail_view.py`, `src/coffeelog/views/tasting_editor_view.py`, `src/coffeelog/views/tasting_detail_view.py`, plus new Roaster and Origin views/dialogs.
- **Tests**: Unit and integration tests across `tests/test_models.py`, `tests/test_db.py`, `tests/test_storage.py`, `tests/test_web_runtime.py`, and `tests/test_views.py`.
