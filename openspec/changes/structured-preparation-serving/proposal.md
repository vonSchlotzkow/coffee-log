# Proposal

## Why

Tasting entries currently capture preparation using only a fixed `brew_method` dropdown and free-text `prep_notes`, which conflates how coffee was brewed (e.g., `Espresso`) with how it was served (e.g., `Cappuccino`, `Latte macchiato`, `Espresso`) and forces home brewers to retype their equipment and setup notes on every tasting. Separating reusable preparation setups from structured serving styles and modifiers makes logging both home brews and café drinks faster, richer, and more comparable.

## What Changes

- Introduce a first-class reusable **Preparation** profile entity (`0..1` per tasting entry) with `name` (required), `brew_method` (required, preset or custom), `equipment` (optional), `grinder` (optional), `notes` (optional), and an **icon** (curated built-in icon key with a smart default per brew method, plus optional custom icon image via the bytes-based media pipeline).
- Keep direct `brew_method` selection on `TastingEntry` (expanded to presets plus reusable custom values) so café cups can be logged without creating a saved preparation setup, while picking a saved `Preparation` automatically links and applies its `brew_method`.
- Add structured **serving details** to `TastingEntry`:
  - `serving_style` (presets plus reusable custom values, prioritizing styles relevant to the active `brew_method` without restricting selection).
  - Optional `temperature` (`Hot` / `Iced`) and `milk` (`None`, `Dairy`, `Oat`, `Soy`, `Almond`, or reusable custom value) modifiers.
- Add a top AppBar **Setups** shortcut on the home view opening dedicated Preparations list and detail/edit/delete views (preserving the 4-tab bottom bar from `structured-coffee-metadata`), plus inline `+ New` preparation creation inside the tasting editor.
- Ensure deleting a `Preparation` safely unlinks it (`preparation_id = NULL` and cleans up any custom icon image) while preserving each tasting entry's `brew_method` and history.
- Extend SQLite and static-web browser storage schemas with automatic forward migration (designed to sequence cleanly after `structured-coffee-metadata` as schema v3) and extend bytes-based media storage to support custom preparation icons.

### Out of Scope

- Structured coffee metadata (Roasters, Origins, Processing) — tracked separately in `structured-coffee-metadata`.
- Structured sensory / perceived taste scoring and flavour wheel evolution — to be explored as a separate change.
- Detailed brew telemetry logs (e.g., extraction timer curves, shot pressure profiles, or structured numeric dose/yield calculators).

## Capabilities

### New Capabilities

<!-- None: preparation profiles and serving styles extend existing journal and web-runtime capabilities. -->

### Modified Capabilities

- `coffee-journal`: Extend tasting preparation context with reusable Preparation profiles (including curated icons and optional custom icon images), structured brew methods, brew-aware serving styles, optional temperature and milk modifiers, safe unlink deletion, and dedicated Setups browsing/editing plus inline creation.
- `web-runtime`: Extend browser-persistent journal storage to persist preparation profiles and tasting serving fields with forward schema migration, and extend bytes-based media handling to support custom preparation icon images with validation and orphan cleanup.

## Impact

- **Domain models & validation**: `src/coffeelog/models.py` (new `Preparation`, `PREPARATION_ICONS`, `SERVING_STYLES`, `SERVING_STYLES_BY_BREW_METHOD`, `SERVING_TEMPERATURES`, `MILK_OPTIONS`, updated `TastingEntry` and `BREW_METHODS`).
- **Persistence & migrations**: `src/coffeelog/db.py` (`preparations` table, new columns on `tasting_entries`, schema migration, `JournalRepository` extensions) and `src/coffeelog/web_store.py` (snapshot schema upgrade, preparation CRUD, custom icon hydration/cleanup).
- **Media storage**: `src/coffeelog/storage.py` (extend media path handling to support `prep_icons/<preparation_id><ext>`).
- **UI & routing**: `src/coffeelog/main.py`, `src/coffeelog/views/journal_view.py`, `src/coffeelog/views/tasting_editor_view.py`, `src/coffeelog/views/tasting_detail_view.py`, `src/coffeelog/views/coffee_detail_view.py`, plus new Preparations list, detail, and editor dialog views.
- **Tests**: Unit and view tests across `tests/test_models.py`, `tests/test_db.py`, `tests/test_storage.py`, `tests/test_web_runtime.py`, and `tests/test_views.py`.
