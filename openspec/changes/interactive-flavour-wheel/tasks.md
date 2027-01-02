# Tasks

## 1. Three-Level Taxonomy & Extended Models

- [ ] 1.1 Upgrade `FlavourWheel.yaml` and `src/coffeelog/assets/FlavourWheel.yaml` (keeping them identical) to the 3-level `v2` taxonomy preserving all 9 Level 1 categories and 54 Level 2 descriptor labels/slugs, update `src/coffeelog/taxonomy.py` (`FlavourSubDescriptor`, category colors, 2- and 3-level YAML loader, `search()` across all levels and custom descriptors), and update/add tests in `tests/test_taxonomy.py` (`uv run pytest tests/test_taxonomy.py`)
- [ ] 1.2 Add `FLAVOUR_INTENSITIES`, `FLAVOUR_INTENSITY_LABELS`, `DEFAULT_FLAVOUR_INTENSITY`, and extend `FlavourSelection` (`sub_descriptor_key`, `sub_descriptor_label`, `intensity`, `is_custom`, `display_label`, `path_label`, 4-tuple `identity`) in `src/coffeelog/models.py`, and update/add unit tests in `tests/test_models.py` (`uv run pytest tests/test_models.py`)

## 2. SQLite & Static-Web Persistence (v4)

- [ ] 2.1 Implement SQLite schema v4 (`tasting_flavours` migration adding `sub_descriptor_key`, `sub_descriptor_label`, `intensity`, `is_custom`, updated composite primary key, and `list_custom_flavours()`) in `src/coffeelog/db.py`, and add unit tests in `tests/test_db.py` covering Level 2/Level 3/custom flavour persistence, intensities, `list_custom_flavours()`, and upgrading a populated v3 database with legacy flavour rows (`uv run pytest tests/test_db.py`)
- [ ] 2.2 Update `WebJournalRepository` (`WEB_SCHEMA_VERSION = 4`) in `src/coffeelog/web_store.py` to serialize/restore extended flavour fields, upgrade prior browser snapshots with default Medium intensity, and implement `list_custom_flavours()`, and add unit tests in `tests/test_web_runtime.py` (`uv run pytest tests/test_web_runtime.py`)

## 3. Radial Flavour Wheel Component

- [ ] 3.1 Implement `src/coffeelog/views/flavour_wheel.py` with pure-Python polar geometry (`compute_wheel_layout`, `hit_test_wheel`), category color/intensity shading helpers, and the `flet.canvas` + `GestureDetector` interactive and read-only radial Flavour Wheel widget
- [ ] 3.2 Add unit tests in `tests/test_flavour_wheel.py` verifying wedge geometry coverage, deterministic hit-testing for center/inner-ring/outer-ring/outside points, and intensity shading aggregation across Level 2, Level 3, and custom selections (`uv run pytest tests/test_flavour_wheel.py`)

## 4. Tasting Editor, Search & Detail Visualization

- [ ] 4.1 Integrate the interactive radial Flavour Wheel, instant 3-level + custom search bar, contextual Level 2/Level 3 refinement strip (auto-promoting Level 2 -> Level 3), intensity selector (`Subtle` / `Medium` / `Strong`), and inline custom flavour creation into `src/coffeelog/views/tasting_editor_view.py`
- [ ] 4.2 Update `src/coffeelog/views/_widgets.py` (`flavour_badges` with category colors and intensity markers) and `src/coffeelog/views/tasting_detail_view.py` (compact read-only radial Flavour Wheel when flavours are present, omitted when empty), and add view tests in `tests/test_views.py` covering Level 2 selection, optional Level 3 refinement, intensity changes, custom descriptor creation/reuse, search, and detail wheel rendering (`uv run pytest tests/test_views.py`)

## 5. Release Notes & Integration Verification

- [ ] 5.1 Add a concise, brief, user-understandable Reno release note entry under `releasenotes/notes/` describing the interactive 3-level flavour wheel, per-note intensity, custom flavours, and instant search (`uv run reno lint`)
- [ ] 5.2 Run the full test suite and project quality checks (`uv run pytest` and checks configured in `noxfile.py`) and verify all tests, linting, and type checks pass cleanly
