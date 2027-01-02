# Design

## Context

See [proposal.md](proposal.md) for motivation and scope, and the delta specs in [specs/coffee-journal/spec.md](specs/coffee-journal/spec.md) and [specs/web-runtime/spec.md](specs/web-runtime/spec.md) for behavioral contracts.

This change is designed to sequence cleanly after `structured-coffee-metadata` (which upgrades SQLite and static-web schemas to v2, generalizes bytes-based media storage for non-photo assets, and expands bottom navigation to 4 tabs: **Tastings**, **Coffees**, **Roasters**, **Origins**).

Currently, `TastingEntry` stores only `brew_method` (a fixed dropdown from `BREW_METHODS`) and free-text `prep_notes`. There is no separate `serving_style`, no temperature/milk modifiers, and no reusable `Preparation` setup record.

## Goals / Non-Goals

**Goals:**
- Introduce reusable `Preparation` profiles (with curated built-in icons and optional custom uploaded icon images) behind the shared `JournalRepository` and `PhotoStorage` protocols.
- Separate brewing (`preparation_id` + `brew_method`) from serving (`serving_style`, `temperature`, `milk`) on `TastingEntry` while keeping café logging fast when no saved `Preparation` profile is used.
- Surface brew-method-relevant serving styles first without restricting free choice or reusable custom values.
- Keep home navigation uncluttered on mobile by placing the **Setups** entry point in the top AppBar alongside inline `+ New` creation inside the tasting editor.
- Provide automatic, lossless schema upgrade across native SQLite and static-web storage.

**Non-Goals:**
- Coffee metadata normalization (Roasters, Origins, Processing) — handled in `structured-coffee-metadata`.
- Structured perceived taste / sensory scoring or flavour wheel redesign — separate future change.
- Numeric brew telemetry (grind click tables, shot timers, dose/yield calculators).

## Decisions

### 1. Domain Models & Structured Vocabularies (`src/coffeelog/models.py`)

- Expand `BREW_METHODS: tuple[str, ...]`:
  `("Espresso", "Pour-over", "AeroPress", "French press", "Moka pot", "Cold brew", "Filter", "Ibrik / Turkish", "Fully automatic")`.
  (Custom brew methods entered by users are also persisted and returned via `list_brew_methods()`, so `"Other"` is no longer needed as a catch-all placeholder.)
- Define serving vocabularies:
  - `SERVING_STYLES_BY_BREW_METHOD: dict[str, tuple[str, ...]]`:
    - `"Espresso"`: `("Espresso", "Doppio", "Ristretto", "Lungo", "Americano", "Cortado", "Macchiato", "Flat white", "Cappuccino", "Latte macchiato", "Caffè latte", "Affogato")`
    - `"Pour-over"`, `"Filter"`, `"AeroPress"`, `"French press"`: `("Black", "With milk", "Iced", "Café au lait")`
    - `"Moka pot"`: `("Black", "Cappuccino", "Latte", "Americano", "With milk")`
    - `"Cold brew"`: `("Over ice", "Cold brew tonic", "With milk", "Nitro", "Concentrate")`
    - `"Ibrik / Turkish"`: `("Traditional", "Sweetened")`
    - `"Fully automatic"`: `("Espresso", "Caffè crema", "Americano", "Cappuccino", "Latte macchiato", "Flat white")`
  - `SERVING_STYLES`: ordered union of all preset serving styles (used as fallback when brew method is unset or custom, and for secondary suggestions).
  - `SERVING_TEMPERATURES: tuple[str, ...] = ("Hot", "Iced")`.
  - `MILK_OPTIONS: tuple[str, ...] = ("None", "Dairy", "Oat", "Soy", "Almond")`.
- Define curated preparation icons (`PREPARATION_ICONS: tuple[tuple[str, str], ...]` mapping stable icon keys like `"espresso"`, `"pour_over"`, `"press"`, `"moka"`, `"cold_brew"`, `"filter"`, `"kettle"`, `"cafe"` to display labels, with `DEFAULT_PREPARATION_ICON_BY_BREW_METHOD` and UI mapping to `ft.Icons` in `views/_widgets.py`).
- Add `Preparation` dataclass:
  - `id`, `name` (required), `brew_method` (required), `equipment: str | None = None`, `grinder: str | None = None`, `notes: str | None = None`, `icon_key: str = "cafe"` (validated against `PREPARATION_ICONS` keys), `icon_rel_path: str | None = None` (optional custom uploaded image overriding `icon_key` when present), `created_at`, `updated_at`.
- Update `TastingEntry` dataclass:
  - Add `preparation_id: str | None = None`, `serving_style: str | None = None`, `temperature: str | None = None` (validated against `SERVING_TEMPERATURES` when set), `milk: str | None = None`.
  - Keep `brew_method: str | None = None` and `prep_notes: str | None = None`.
- Update `TastingWithCoffee` (or helper display projection) to include optional `preparation_name: str | None = None`, `preparation_icon_key: str | None = None`, `preparation_icon_rel_path: str | None = None` so tasting cards can display the setup icon and serving summary cleanly without N+1 queries.

*Alternatives considered*: Replacing `brew_method` on `TastingEntry` with a mandatory `preparation_id` pointing to pre-seeded generic preparations. Rejected because it forces users to mix generic methods with personal home equipment setups and breaks simple café logging.

### 2. SQLite Schema v3 & Migration (`src/coffeelog/db.py`)

- Sequence schema version after `structured-coffee-metadata` (`SCHEMA_VERSION = 3`).
- Add `preparations` table:
  ```sql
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
  ```
- Extend `tasting_entries` with:
  - `preparation_id TEXT REFERENCES preparations (id) ON DELETE SET NULL`
  - `serving_style TEXT`
  - `temperature TEXT CHECK (temperature IS NULL OR temperature IN ('Hot', 'Iced'))`
  - `milk TEXT`
  - Index `idx_tasting_entries_preparation_id ON tasting_entries (preparation_id)`.
- Migration v2 -> v3:
  - Because `tasting_entries` needs a foreign key with `ON DELETE SET NULL` on `preparation_id` and a `CHECK` constraint on `temperature`, execute inside a transaction (with `PRAGMA foreign_keys = OFF`, create `preparations`, rebuild `tasting_entries` preserving all existing columns and `tasting_flavours`, recreate indexes, re-enable `PRAGMA foreign_keys = ON`, verify `PRAGMA foreign_key_check`, set `PRAGMA user_version = 3`).
  - Existing `brew_method` values on all legacy `tasting_entries` are preserved untouched; `preparation_id`, `serving_style`, `temperature`, and `milk` default to `NULL`.
- Extend `JournalRepository` with:
  - `create_preparation`, `get_preparation`, `list_preparations`, `list_preparations_with_counts`, `update_preparation` (returns `(preparation, removed_icon_rel_path)`), `delete_preparation` (returns `removed_icon_rel_path`), `list_tastings_for_preparation`
  - Vocabulary helpers: `list_brew_methods()` (distinct non-empty across `tasting_entries` and `preparations`), `list_serving_styles()`, `list_milk_options()`.

### 3. Static-Web Repository v3 & Custom Icon Storage (`src/coffeelog/web_store.py`, `src/coffeelog/storage.py`)

- Bump `WEB_SCHEMA_VERSION = 3` (retaining `JOURNAL_STORAGE_KEY = "coffeelog.journal.v1"`).
- In `WebJournalRepository.load()`:
  - Upgrade v1 -> v2 -> v3 (or v2 -> v3) sequentially so any prior browser snapshot migrates cleanly in one load, then immediately persist the upgraded v3 snapshot on startup.
  - Validate `tasting.preparation_id` exists in `preparations` when non-null.
  - On `delete_preparation(preparation_id)`: set `entry.preparation_id = None` on referencing tastings (preserving `entry.brew_method`), return `icon_rel_path` for storage cleanup.
  - Include `preparation.icon_rel_path` in `referenced_media_paths()` so `WebPhotoStorage.load(...)` hydrates custom preparation icons alongside tasting photos and roaster logos.
- Extend `PhotoStorage` / `AppStorage` / `WebPhotoStorage` (`src/coffeelog/storage.py`, `src/coffeelog/web_store.py`):
  - Store custom preparation icons under `prep_icons/<preparation_id><ext>` (`PREP_ICONS_DIR_NAME = "prep_icons"`).
  - Add `save_prep_icon(source_path, preparation_id)` and `save_prep_icon_bytes(data, filename, preparation_id)`, reusing `validate_photo_extension`, `MAX_WEB_PHOTO_BYTES`, and safe relative path validation (allowing `photos/`, `logos/`, and `prep_icons/`).

### 4. UI Navigation, Setups Views, and Tasting Editor (`src/coffeelog/main.py`, `src/coffeelog/views/`)

- **Home AppBar shortcut (`journal_view.py`)**:
  - Keep the 4-tab bottom `NavigationBar` (**Tastings**, **Coffees**, **Roasters**, **Origins**) unchanged.
  - Add a **Setups** button/icon button in the home `AppBar` actions navigating to `/preparations`.
- **Preparations routes & views (`main.py`, `preparations_view.py`, `preparation_detail_view.py`, `preparation_dialogs.py`)**:
  - `/preparations`: list of saved Preparation profiles (showing custom icon or built-in icon badge, name, brew method, equipment summary, tasting count) with `Add setup` FAB.
  - `/preparations/<id>`: displays icon, name, brew method, equipment, grinder, notes, edit/delete actions (confirm dialog explicitly states tastings and brew method are preserved), and linked tasting cards.
  - **Preparation editor dialog** (reused for `Add setup`, `Edit setup`, and inline `+ New` inside the tasting editor):
    - `name`*, `brew_method`* (text field + quick-pick chips from `BREW_METHODS` + saved custom values; changing brew method updates default icon key unless user manually chose one), `equipment`, `grinder`, `notes`.
    - **Icon selector**: horizontal/wrapped row of curated built-in icon chips (`PREPARATION_ICONS`) plus an optional **Custom image** picker (`Choose image` / `Replace` / `Use built-in icon`) backed by `file_picker` bytes.
- **Tasting Editor (`tasting_editor_view.py`)**:
  - Preparation & Serving card structure:
    1. Context (`Home` / `Café` / `Other`)
    2. **Preparation setup** dropdown (`None (method only)` + saved preparations with icons/labels) + `+ New` button. Selecting a preparation auto-sets `brew_method` to `preparation.brew_method` and refreshes serving-style suggestions.
    3. **Brew method** text field + quick-pick chips (`BREW_METHODS` + saved custom methods). Editing brew method manually while a preparation is selected keeps the user in control (clears `preparation_id` only if they switch to a different brew method, or shows a subtle hint; clearing `preparation_id` when diverging prevents contradictory state like `Home V60` + `Espresso`).
    4. **Serving style** text field + quick-pick chips: renders brew-method-matched presets first (from `SERVING_STYLES_BY_BREW_METHOD`), followed by previously used custom serving styles and an expandable/secondary set of remaining presets so nothing is hidden or locked out.
    5. **Temperature** (`Hot` / `Iced` toggleable chips — optional, can be unselected) and **Milk** (text field or optional chips for `None`, `Dairy`, `Oat`, `Soy`, `Almond` + saved custom values).
    6. `prep_notes` and `place_label` (unchanged).
- **Tasting Cards & Detail View (`journal_view.py`, `coffee_detail_view.py`, `tasting_detail_view.py`)**:
  - Display a clean compact summary on cards, e.g., `Espresso -> Cappuccino (Oat)` or `Home V60 -> Iced Black`, and show clickable linked Preparation details (with icon, equipment, grinder) plus Serving style / Temperature / Milk rows in `tasting_detail_view.py`.

## Risks / Trade-offs

- **Divergent `brew_method` when a saved `Preparation` is selected** -> When the user manually changes `brew_method` to differ from the selected `Preparation.brew_method`, clear `preparation_id` automatically (and notify subtly in the UI) so a tasting never claims contradictory setup vs. method metadata.
- **Tasting editor vertical length with added serving controls** -> Use compact wrapped chip rows and optional/collapsible secondary serving presets so logging a simple cup still takes 2–3 taps without cluttering mobile screens.
- **Sequencing with `structured-coffee-metadata`** -> Implement `structured-coffee-metadata` (v2) before `structured-preparation-serving` (v3) so SQLite and Web schema migrations progress strictly linearly (`v1 -> v2 -> v3`) with no merge conflicts.
- **Browser `SharedPreferences` quota with custom preparation icons** -> Reuse `MAX_WEB_PHOTO_BYTES` validation and eager orphan cleanup on replace/switch-to-builtin/delete, while keeping built-in icon keys zero-cost (just a short string).

## Migration Plan

1. Apply after `structured-coffee-metadata` (v2).
2. **Native SQLite**: `CoffeeJournalDB.init_schema()` detects `PRAGMA user_version < 3` and runs `v1 -> v2` (if needed) followed by `v2 -> v3` atomically, preserving all existing coffees, roasters, origins, tastings, brew methods, and flavours.
3. **Static web**: `WebJournalRepository.load()` upgrades v1 or v2 payloads cleanly to v3 and persists the migrated snapshot on startup.
