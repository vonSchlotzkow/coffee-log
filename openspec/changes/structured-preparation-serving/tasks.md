# Tasks

## 1. Domain Models & Media Storage

- [ ] 1.1 Add `PREPARATION_ICONS`, `DEFAULT_PREPARATION_ICON_BY_BREW_METHOD`, `SERVING_STYLES_BY_BREW_METHOD`, `SERVING_STYLES`, `SERVING_TEMPERATURES`, `MILK_OPTIONS`, expanded `BREW_METHODS`, `Preparation`, and updated `TastingEntry` / `TastingWithCoffee` in `src/coffeelog/models.py`, and add unit tests in `tests/test_models.py` verifying validation of `Preparation`, icon keys, temperature, and serving fields (`uv run pytest tests/test_models.py`)
- [ ] 1.2 Extend `PhotoStorage` and `AppStorage` in `src/coffeelog/storage.py` to support custom preparation icons under `prep_icons/<preparation_id><ext>` alongside `photos/` and `logos/` with safe path and extension validation, and add unit tests in `tests/test_storage.py` (`uv run pytest tests/test_storage.py`)

## 2. SQLite Repository v3 & Migration

- [ ] 2.1 Implement SQLite schema v3 (`preparations` table and `preparation_id`, `serving_style`, `temperature`, `milk` columns on `tasting_entries`), transactional v2 -> v3 migration preserving existing tastings and brew methods, and `JournalRepository` methods (`create_preparation`, `get_preparation`, `list_preparations`, `list_preparations_with_counts`, `update_preparation`, `delete_preparation`, `list_tastings_for_preparation`, `list_brew_methods`, `list_serving_styles`, `list_milk_options`) in `src/coffeelog/db.py`
- [ ] 2.2 Add unit tests in `tests/test_db.py` covering preparation CRUD, tasting serving fields, safe unlink deletion preserving tasting `brew_method`, vocabulary listing helpers, and upgrading a populated v2 SQLite database to v3 (`uv run pytest tests/test_db.py`)

## 3. Static-Web Repository v3 & Custom Icon Storage

- [ ] 3.1 Update `WebJournalRepository` (`WEB_SCHEMA_VERSION = 3`) and `WebPhotoStorage` in `src/coffeelog/web_store.py` to persist preparation profiles and tasting serving fields, upgrade prior v1/v2 browser snapshots cleanly on load, enforce safe unlink deletion, hydrate referenced custom preparation icons, and support bytes-backed custom icon save/replace/delete under `prep_icons/`
- [ ] 3.2 Add unit tests in `tests/test_web_runtime.py` covering v3 reload persistence, v2 -> v3 browser snapshot upgrade, custom preparation icon bytes persistence/replacement/delete cleanup, oversized/invalid icon rejection, and safe unlink deletion (`uv run pytest tests/test_web_runtime.py`)

## 4. Setups Views & Preparation Editor Dialog

- [ ] 4.1 Implement shared preparation icon rendering helpers (custom image fallback to curated `ft.Icons`) in `src/coffeelog/views/_widgets.py` and the reusable Preparation editor dialog (name, brew method presets/custom, equipment, grinder, notes, curated icon picker with brew-method default, and bytes-backed custom image upload/remove) in `src/coffeelog/views/preparation_dialogs.py`
- [ ] 4.2 Build `src/coffeelog/views/preparations_view.py` (`/preparations` list + `Add setup` FAB) and `src/coffeelog/views/preparation_detail_view.py` (`/preparations/<id>` detail, edit, safe-unlink delete, linked tastings), add the top AppBar **Setups** shortcut in `journal_view.py`, wire routes in `src/coffeelog/main.py`, and add view tests in `tests/test_views.py` (`uv run pytest tests/test_views.py -k "preparation"`)

## 5. Tasting Editor & Detail Serving Flows

- [ ] 5.1 Update `src/coffeelog/views/tasting_editor_view.py` with the optional Preparation picker + inline `+ New` button, direct brew method field + preset/custom chips (syncing with selected preparation and clearing `preparation_id` on divergent manual brew method change), brew-aware `serving_style` picker/chips, and optional `temperature` (`Hot` / `Iced`) and `milk` chips/input
- [ ] 5.2 Update `src/coffeelog/views/tasting_detail_view.py`, `src/coffeelog/views/journal_view.py`, and `src/coffeelog/views/coffee_detail_view.py` to display preparation icons/links alongside compact brew -> serving summaries (including temperature and milk when present), and expand `tests/test_views.py` covering inline preparation creation, café quick-logging without a preparation, brew-prioritized serving styles, and serving modifiers (`uv run pytest tests/test_views.py`)

## 6. Release Notes & Integration Verification

- [ ] 6.1 Add a concise, brief, user-understandable Reno release note entry under `releasenotes/notes/` describing reusable preparation setups, brew-aware serving styles, and serving modifiers (`uv run reno lint`)
- [ ] 6.2 Run the full test suite and project quality checks (`uv run pytest` and checks configured in `noxfile.py`) and verify all tests, linting, and type checks pass cleanly
