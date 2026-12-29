# Tasks

## 1. Project Setup & Packaging

- [x] 1.1 Create `pyproject.toml` (declaring `flet`, `pyyaml`, and dev dependency `pytest`) and package skeleton under `src/coffeelog/` (including `views/`), leaving `requirements.txt` and `plot_flavourwheel.py` untouched; verify dependencies install and `coffeelog` imports cleanly.
- [x] 1.2 Ensure `FlavourWheel.yaml` is accessible as a bundled asset path (working both under `flet run` and packaged builds without relying on the caller's working directory); verify the asset path helper resolves in an editable install.

## 2. Domain Models, Taxonomy & Storage

- [x] 2.1 Implement `src/coffeelog/models.py` dataclasses and validation (`Coffee`, `TastingEntry`, `FlavourSelection`, `context_type` values `home|cafe|other`, `brew_method` options, required `name`/`place_label`, `1-5` rating validation) with unit tests in `tests/test_models.py`; verify `pytest tests/test_models.py` passes.
- [x] 2.2 Implement `src/coffeelog/taxonomy.py` to load `FlavourWheel.yaml` as `taxonomy_version = "v1"`, generate stable category/descriptor slugs, and expose ordered categories and descriptors, with unit tests in `tests/test_taxonomy.py` checking all 9 categories x 6 descriptors and slug uniqueness; verify `pytest tests/test_taxonomy.py` passes.
- [x] 2.3 Implement `src/coffeelog/storage.py` to resolve `<app_data_dir>` (reading Flet's storage env var with a safe local fallback and injectable test override), build the SQLite path, copy selected photos to `photos/<tasting-id>.<ext>`, resolve relative photo paths, and delete orphaned photo files, with unit tests in `tests/test_storage.py` using `tmp_path`; verify `pytest tests/test_storage.py` passes.

## 3. SQLite Repository & Migrations

- [x] 3.1 Implement `src/coffeelog/db.py` schema initialization and migration helper (`PRAGMA foreign_keys = ON`, `PRAGMA user_version = 1`, tables `coffees`, `tasting_entries`, `tasting_flavours`, `CHECK (rating BETWEEN 1 AND 5)`) with startup idempotency tests in `tests/test_db.py`; verify `pytest tests/test_db.py` passes for schema init.
- [x] 3.2 Implement CRUD and query methods in `src/coffeelog/db.py` (coffees CRUD, linked tasting entries CRUD, chronological listing, flavour selection replacement, distinct saved `place_label` suggestions, and returning removed `photo_rel_path` values for cleanup on replace/delete); verify unit tests in `tests/test_db.py` cover multiple tastings per coffee, independent prep contexts, optional photo, and place-label suggestions.

## 4. Flet App Shell & Views

- [x] 4.1 Implement `src/coffeelog/main.py` wiring `storage`, `db`, `taxonomy`, and route/view navigation across a responsive mobile-first layout; verify `flet run src/coffeelog/main.py` launches cleanly with an empty state and no console errors.
- [x] 4.2 Implement `src/coffeelog/views/journal_view.py` with recent tastings and coffees views/toggle, summary cards (coffee, place, prep context, rating), and a quick "Log tasting" action; verify navigating between views works with both empty and populated databases.
- [x] 4.3 Implement `src/coffeelog/views/coffee_detail_view.py` displaying coffee metadata, edit/delete actions (confirming cascade delete and photo cleanup), linked tasting entries, and "+ Log tasting" pre-selecting that coffee; verify two tastings of the same coffee remain distinct and keep separate preparation contexts.
- [x] 4.4 Implement `src/coffeelog/views/tasting_editor_view.py` supporting coffee selection or inline new-coffee creation, `context_type`, `brew_method` picklist, free-text `prep_notes`, `place_label` with suggestions from prior entries (no GPS permissions), `1-5` rating selector, category drill-down multi-select flavour chips from `taxonomy.py`, free-text `impressions`, and optional single photo selection via Flet `FilePicker` (gracefully handling cancel/missing path); verify saving works both with and without a photo and persists across app restart.
- [x] 4.5 Implement `src/coffeelog/views/tasting_detail_view.py` displaying full tasting notes, preparation context, place label, flavour descriptor chips, optional photo preview (with graceful missing-file fallback), and edit/delete actions; verify editing updates only the targeted entry and deleting removes both the DB row and orphaned photo file.

## 5. Verification & Documentation

- [x] 5.1 Run `pytest` and execute a desktop end-to-end smoke check covering every scenario in `specs/coffee-journal/spec.md` (same coffee logged at home and café with distinct prep contexts, complete note with photo, note without photo, place label saved without GPS permissions, persistence after restart); verify all checks pass.
- [x] 5.2 Update `README.md` with setup, `flet run`, `pytest`, and `flet build` usage, noting that `FlavourWheel.yaml` is the bundled v1 taxonomy and `plot_flavourwheel.py` remains standalone; verify documented commands match the repository structure.
- [x] 5.3 Check packaging readiness with `flet build` for the chosen target platform(s) (or document any missing Xcode/Android SDK toolchain requirements); verify build output or record the exact environment blocker.
