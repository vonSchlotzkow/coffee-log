# Tasks

## 1. Domain Models & Media Storage

- [ ] 1.1 Add `PROCESS_METHODS`, `Roaster`, `Origin` (with `display_label`), and updated `Coffee` (`roaster_id`, deduplicated `origin_ids`) in `src/coffeelog/models.py`, and update/add tests in `tests/test_models.py` verifying required fields, whitespace normalization, and origin deduplication (`uv run pytest tests/test_models.py`)
- [ ] 1.2 Extend `PhotoStorage` and `AppStorage` in `src/coffeelog/storage.py` to support roaster logos under `logos/<roaster_id><ext>` alongside `photos/<tasting_id><ext>` with path/extension validation and cleanup, and add tests in `tests/test_storage.py` verifying logo save, read, replace, and delete (`uv run pytest tests/test_storage.py`)

## 2. SQLite Repository v2 & Migration

- [ ] 2.1 Implement SQLite schema v2 (`roasters`, `origins`, `coffee_origins`, updated `coffees` with `roaster_id ON DELETE SET NULL`), transactional v1 -> v2 migration (case-insensitively deduplicating legacy plain-text `roaster` and `origin` strings), and extended `JournalRepository` methods (roaster/origin CRUD, linked coffee queries, counts, `list_process_methods()`) in `src/coffeelog/db.py`
- [ ] 2.2 Update and add tests in `tests/test_db.py` covering roaster/origin CRUD, 0..N blend origins, safe unlink deletion without deleting coffees or tastings, `list_process_methods()`, and lossless v1 -> v2 migration on a populated v1 database (`uv run pytest tests/test_db.py`)

## 3. Static-Web Repository v2 & Logo Storage

- [ ] 3.1 Update `WebJournalRepository` (`WEB_SCHEMA_VERSION = 2`) and `WebPhotoStorage` in `src/coffeelog/web_store.py` to persist roasters, origins, and coffee-origin links, migrate legacy v1 browser JSON snapshots in `load()`, enforce safe unlink deletion, hydrate referenced logos alongside tasting photos, and support bytes-backed roaster logos under `logos/`
- [ ] 3.2 Update and add tests in `tests/test_web_runtime.py` verifying v2 reload persistence, v1 -> v2 snapshot migration, roaster logo bytes save/replace/delete cleanup, oversized/invalid logo rejection, and safe unlink deletion (`uv run pytest tests/test_web_runtime.py`)

## 4. Roaster & Origin Views and Dialogs

- [ ] 4.1 Implement reusable Roaster editor dialog (name, location, website, notes, bytes-backed logo pick/preview/replace/remove) and Origin editor dialog (country, region, producer/farm, altitude, notes) plus shared logo thumbnail/origin chip helpers in `src/coffeelog/views/`
- [ ] 4.2 Build `src/coffeelog/views/roaster_detail_view.py` and `src/coffeelog/views/origin_detail_view.py` displaying structured metadata, linked coffees, edit action, and safe-unlink delete confirmation, and add view tests in `tests/test_views.py` covering roaster/origin detail rendering, editing, and unlink deletion (`uv run pytest tests/test_views.py -k "roaster or origin"`)

## 5. Coffee Forms, Tasting Editor, and 4-Tab Navigation

- [ ] 5.1 Build reusable coffee metadata controls (roaster dropdown + `+ New`, multi-origin toggle chips + `+ New`, process field + `PROCESS_METHODS` and saved custom chips), wire them into a dedicated coffee editor view (`/coffees/new`, `/coffees/<id>/edit`) to avoid nested Flet dialogs, and integrate them into `tasting_editor_view.py`'s inline new-coffee section
- [ ] 5.2 Update `src/coffeelog/views/journal_view.py` to 4 bottom-nav tabs (**Tastings**, **Coffees**, **Roasters**, **Origins**) with context-aware FABs, update `coffee_detail_view.py` and `tasting_detail_view.py` to render roaster logos/links, origin chips, and structured process, and wire routes plus web v1 -> v2 startup migration persistence in `src/coffeelog/main.py`
- [ ] 5.3 Update and expand `tests/test_views.py` to verify 4-tab navigation, inline roaster/origin creation from the tasting editor, single-origin/unknown/blend coffee saving, process preset/custom reuse, and navigation between coffee, roaster, and origin detail views (`uv run pytest tests/test_views.py`)

## 6. Integration Verification

- [ ] 6.1 Run the full test suite and project quality checks (`uv run pytest` and checks configured in `noxfile.py`) and verify all tests, linting, and type checks pass cleanly
