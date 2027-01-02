# Design

## Context

See [proposal.md](proposal.md) for motivation and scope, and the delta specs in [specs/coffee-journal/spec.md](specs/coffee-journal/spec.md) and [specs/web-runtime/spec.md](specs/web-runtime/spec.md) for behavioral contracts.

Currently, CoffeeLog loads a 2-level flavour taxonomy (`FlavourWheel.yaml` v1: 9 categories x 6 descriptors = 54 terms) via `src/coffeelog/taxonomy.py`, stores binary selections in `tasting_flavours`, and renders a two-row category/descriptor chip drill-down in `tasting_editor_view.py`.

`flet>=1.2.0` includes `flet.canvas` (`Canvas`, `Path`, `Arc`, `Circle`, `Text`) and `GestureDetector`, which run across desktop, mobile, and static web (Pyodide/WASM) with no additional dependencies. This change sequences cleanly after `structured-coffee-metadata` (v2) and `structured-preparation-serving` (v3) as schema v4.

## Goals / Non-Goals

**Goals:**
- Upgrade `FlavourWheel.yaml` and `taxonomy.py` to a versioned 3-level taxonomy (`v2`) preserving all 9 Level 1 categories and 54 Level 2 descriptors (and their slugs) for full `v1` backwards compatibility.
- Support per-flavour intensity (`Subtle` / `Medium` / `Strong`, default `Medium`), optional Level 3 refinement, and reusable custom descriptors across SQLite and static-web repositories.
- Build a responsive, cross-platform `flet.canvas` radial Flavour Wheel (interactive in the editor, read-only visual fingerprint in the tasting detail view) backed by pure-Python testable polar geometry and hit-testing.
- Provide instant 3-level search (including previously saved custom descriptors) and accessible chip controls alongside the canvas wheel so both touch/mobile and desktop users can log quickly.

**Non-Goals:**
- Separate numeric sensory profile sliders (Acidity, Sweetness, Bitterness, Body, Aftertaste) or Q-grader scorecards.
- Tasting phase tagging (`Aroma` / `Taste` / `Finish`).
- External charting libraries (e.g., Plotly/Matplotlib) that do not fit Flet static-web Pyodide bundles.

## Decisions

### 1. Three-Level Taxonomy & Color Palette (`FlavourWheel.yaml`, `src/coffeelog/taxonomy.py`)

- Upgrade `FlavourWheel.yaml` and `src/coffeelog/assets/FlavourWheel.yaml` (kept byte-identical per existing test invariant) to `v2`, expanding each of the 54 Level 2 descriptors into a mapping whose value is an ordered list of concise, SCA-aligned Level 3 sub-descriptors (e.g., `Fruity -> Citrus -> [Lemon, Lime, Orange, Grapefruit, Bergamot]`).
- Keep `load_taxonomy()` backwards-compatible with both 2-level YAML (`Category: [Desc, ...]`) and 3-level YAML (`Category: {Desc: [SubDesc, ...]}`), bumping `DEFAULT_TAXONOMY_VERSION = "v2"`.
- Assign a stable hex `color` to each of the 9 Level 1 categories (SCA-inspired distinct palette, e.g. Fruity = coral/red, Floral = rose/magenta, Sweet = amber/gold, Nutty/Cocoa = warm brown, Spices = terracotta, Roasted = espresso brown, Sour/Fermented = olive/yellow-green, Green/Vegetative = sage green, Other = slate/taupe).
- Add `FlavourSubDescriptor` dataclass under `FlavourDescriptor.sub_descriptors: tuple[FlavourSubDescriptor, ...]`.
- Add `FlavourTaxonomy.search(query: str, custom_flavours: Sequence[FlavourSelection] = ())` returning ranked matches across Level 2, Level 3, Level 1, and saved custom descriptors (case-insensitive substring/prefix ranking).

*Alternatives considered*: Replacing `v1` slugs or adding a 4th level. Rejected because preserving `v1` Level 1 and Level 2 slugs guarantees legacy tastings map cleanly onto the `v2` wheel without lookup tables or migration loss.

### 2. Extended `FlavourSelection` Model (`src/coffeelog/models.py`)

- Add constants:
  - `FLAVOUR_INTENSITIES: tuple[int, ...] = (1, 2, 3)`
  - `FLAVOUR_INTENSITY_LABELS: dict[int, str] = {1: "Subtle", 2: "Medium", 3: "Strong"}`
  - `DEFAULT_FLAVOUR_INTENSITY: int = 2`
- Extend `FlavourSelection` with backwards-compatible defaults:
  - `sub_descriptor_key: str = ""` (empty string `""` for Level 2 selections; slug for Level 3 or Level-2-parented custom notes)
  - `sub_descriptor_label: str | None = None`
  - `intensity: int = DEFAULT_FLAVOUR_INTENSITY` (validated in `1..3`)
  - `is_custom: bool = False`
- Update `identity` to `(taxonomy_version, category_key, descriptor_key, sub_descriptor_key)` so multiple Level 3 notes under the same Level 2 descriptor (e.g., `Orange` and `Bergamot` under `Citrus`) coexist cleanly.
- Add computed `display_label` (`sub_descriptor_label` if set, else `descriptor_label`) and `path_label` (e.g., `"Fruity > Citrus > Bergamot"` or `"Fruity > Citrus"`).
- Custom descriptors use `taxonomy_version = "custom"` and `is_custom = True`:
  - Attached under a Level 2 descriptor: `category_key` + `descriptor_key` from parent, `sub_descriptor_key = slugify(label)`, `sub_descriptor_label = label`.
  - Attached directly under a Level 1 category: `category_key` from parent, `descriptor_key = slugify(label)`, `descriptor_label = label`, `sub_descriptor_key = ""`.

*Alternatives considered*: Using `NULL` for `sub_descriptor_key` in SQLite. Rejected because SQLite composite primary keys treat `NULL` values inconsistently for uniqueness; empty string `""` makes primary key uniqueness and deduplication deterministic across both SQLite and Python.

### 3. Persistence & Schema v4 Migration (`src/coffeelog/db.py`, `src/coffeelog/web_store.py`)

- **SQLite (`SCHEMA_VERSION = 4`)**:
  - Migrate `tasting_flavours` inside a transaction (`PRAGMA foreign_keys = OFF`):
    ```sql
    CREATE TABLE tasting_flavours_v4 (
        tasting_id TEXT NOT NULL,
        taxonomy_version TEXT NOT NULL,
        category_key TEXT NOT NULL,
        descriptor_key TEXT NOT NULL,
        sub_descriptor_key TEXT NOT NULL DEFAULT '',
        category_label TEXT NOT NULL,
        descriptor_label TEXT NOT NULL,
        sub_descriptor_label TEXT,
        intensity INTEGER NOT NULL DEFAULT 2 CHECK (intensity BETWEEN 1 AND 3),
        is_custom INTEGER NOT NULL DEFAULT 0 CHECK (is_custom IN (0, 1)),
        PRIMARY KEY (tasting_id, taxonomy_version, category_key, descriptor_key, sub_descriptor_key),
        FOREIGN KEY (tasting_id) REFERENCES tasting_entries (id) ON DELETE CASCADE
    );
    ```
  - Copy existing rows with defaults `('', NULL, 2, 0)`, swap tables, re-enable `PRAGMA foreign_keys = ON`, verify `PRAGMA foreign_key_check`, and set `PRAGMA user_version = 4`.
  - Add `list_custom_flavours() -> list[FlavourSelection]` to `JournalRepository` returning distinct saved custom descriptors (by `(category_key, descriptor_key, sub_descriptor_key)`).
- **Static Web (`WEB_SCHEMA_VERSION = 4`)**:
  - Upgrade prior snapshots (`v1`/`v2`/`v3` -> `v4`) cleanly on load; `_flavour_from_dict` defaults missing `sub_descriptor_key` -> `""`, `sub_descriptor_label` -> `None`, `intensity` -> `2`, `is_custom` -> `False`.
  - Serialize all four new fields in `_flavour_to_dict`, and implement `list_custom_flavours()` in memory.

### 4. Interactive & Read-Only Radial Flavour Wheel (`src/coffeelog/views/flavour_wheel.py`)

- Implement a dedicated wheel component using `flet.canvas.Canvas` + `ft.GestureDetector`:
  - **Pure-Python geometry & hit-testing**:
    - `compute_wheel_layout(taxonomy, size)` computes polar segments (`start_angle`, `sweep_angle`, `inner_r`, `outer_r`) for the 9 Level 1 inner wedges (`0.16R..0.48R`) and 54 Level 2 outer wedges (`0.48R..0.92R`).
    - `hit_test_wheel(x, y, size, taxonomy)` maps pointer coordinates relative to center `(r, theta)` to `None`, `WheelHit(level=1, category_key=...)`, or `WheelHit(level=2, category_key=..., descriptor_key=...)`.
    - Angle convention matches Flutter Canvas (`0` rad = east, increasing clockwise).
  - **Visual encoding**:
    - Unselected wedges render in a low-alpha tint of their Level 1 category color with crisp thin separators.
    - Selected wedges (including Level 2 wedges that have selected Level 3 or custom children) render at alpha/border weight scaled by their maximum selected intensity (`1 = Subtle`, `2 = Medium`, `3 = Strong`), with a small outer marker dot when deeper Level 3/custom notes are active under that Level 2 wedge.
    - The focused Level 1 category and focused Level 2 descriptor display a subtle highlight ring so users always know what the contextual panel below refers to.
- **Tasting Editor UX (`tasting_editor_view.py`)**:
  1. **Search input**: filters all 3 taxonomy levels + `db.list_custom_flavours()` immediately; tapping a match adds/focuses it; non-matching text offers `+ Add "<query>" as custom flavour` (letting the user pick its Level 1 category or focused Level 2 descriptor).
  2. **Interactive 2-ring radial wheel** (responsive diameter ~260–340px depending on width).
  3. **Contextual focus panel** below the wheel:
     - Shows the focused Level 1 category's 6 Level 2 chips (serving as large accessible touch targets synced with the outer wheel ring).
     - When a Level 2 descriptor is focused, shows:
       - Intensity control (`Subtle` / `Medium` / `Strong`) for the selected note.
       - Optional **Level 3 refinement chips** (`Lemon`, `Lime`, `Orange`, `Grapefruit`, `Bergamot`, plus `+ Custom...`). Selecting a Level 3 chip under a descriptor automatically promotes/replaces an unrefined Level 2 selection for that same descriptor so notes stay clean and non-redundant.
  4. **Selected flavours summary**: category-colored removable badges showing `display_label` and intensity indicator (`•`, `••`, `•••` or `1/2/3` dots), tapping a badge focuses it for quick intensity adjustment.
- **Tasting Detail & Card Views (`tasting_detail_view.py`, `journal_view.py`, `_widgets.py`)**:
  - `tasting_detail_view.py` renders the compact read-only wheel (`~220px`) alongside category-colored `flavour_badges(...)` displaying `display_label` + intensity marker (and optional full path tooltip).
  - Compact cards in `journal_view.py` and `coffee_detail_view.py` keep showing category-colored `flavour_badges(..., max_items=4)` with intensity dots.

## Risks / Trade-offs

- **Small-screen text legibility on 54 outer wedges** -> Render crisp category labels on the 9 inner wedges and reserve outer-wedge text for the focused category or larger viewports, while always syncing the tappable Level 2/Level 3 chips and instant search bar directly below the wheel.
- **Canvas tap-coordinate discrepancies across native vs. web Flutter** -> Rely on `GestureDetector.on_tap_up` `local_position` relative to the fixed square `Container` wrapping `cv.Canvas`, and test all polar math/hit-testing independently in unit tests.
- **Promoting Level 2 -> Level 3 selections cleanly** -> When a user selects `Citrus` (Level 2) and then taps `Bergamot` (Level 3), automatically replace the bare `Citrus` selection with `Citrus > Bergamot` (carrying over the chosen intensity); users can still pick multiple Level 3 notes under `Citrus` (`Orange` + `Bergamot`).
- **Sequencing with earlier changes** -> Applies cleanly as schema v4 after `structured-coffee-metadata` (v2) and `structured-preparation-serving` (v3); since only `tasting_flavours` changes in SQLite, migrations stay isolated and clean.

## Migration Plan

1. Apply after `structured-coffee-metadata` (v2) and `structured-preparation-serving` (v3).
2. **Native SQLite**: `CoffeeJournalDB.init_schema()` automatically migrates `tasting_flavours` to v4 inside a transaction, assigning `sub_descriptor_key = ''`, `intensity = 2` (`Medium`), and `is_custom = 0` to all legacy rows.
3. **Static web**: `WebJournalRepository.load()` upgrades prior browser snapshots cleanly to v4 with `Medium` default intensity and persists the upgraded snapshot on startup.
