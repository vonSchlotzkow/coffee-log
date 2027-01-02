# Proposal

## Why

Logging the perceived taste of a serving currently relies on flat, binary on/off chips across a 2-level 54-term taxonomy (`FlavourWheel.yaml` v1), with no visual flavour wheel, no search, no way to express how prominent a flavour was, no custom flavour descriptors, and no finer Level 3 sub-notes for experienced tasters. Upgrading to a 3-level taxonomy with optional deeper refinement, per-note intensity, custom descriptors, search, and an interactive radial flavour wheel makes capturing and reviewing taste impressions both effortless for casual cups and expressive for experienced tasters.

## What Changes

- Upgrade `FlavourWheel.yaml` (and bundled copy under `src/coffeelog/assets/FlavourWheel.yaml`) to a versioned **3-level taxonomy (`v2`)**:
  - Level 1: 9 color-coded top-level categories.
  - Level 2: 54 mid-level descriptors preserving existing v1 keys/labels so legacy tasting records remain fully compatible.
  - Level 3 (optional): finer sub-descriptors under Level 2 nodes (e.g., `Fruity > Citrus > Lemon / Lime / Orange / Grapefruit / Bergamot`) for experienced tasters.
- Extend `FlavourSelection` with optional Level 3 sub-descriptor identity/label, per-note **intensity** (`1 = Subtle`, `2 = Medium`, `3 = Strong`, defaulting to `Medium`), and support for reusable **custom descriptors** attached to a Level 1 or Level 2 parent.
- Replace the basic category-by-category flavour chip picker in the tasting editor with a cross-platform **interactive radial Flavour Wheel** (`flet.canvas`):
  - 2-ring radial wheel (Level 1 inner ring + Level 2 outer ring, category-colored and intensity-shaded) so wedges stay readable and tappable on phones and desktops.
  - Contextual **Level 3 refinement strip** and **intensity selector** when a Level 2 descriptor is focused, keeping Level 3 completely optional.
  - **Instant search** across all 3 taxonomy levels plus previously entered custom descriptors, with inline custom descriptor creation.
- Add a compact **read-only radial Flavour Wheel** visualization to the Tasting Detail view alongside category-colored, intensity-marked flavour badges.
- Upgrade SQLite (`tasting_flavours` schema) and static-web browser storage snapshots cleanly so existing v1 flavour selections migrate with default `Medium` intensity and zero data loss.

### Out of Scope

- Separate numeric sensory profile sliders (Acidity, Sweetness, Bitterness, Body, Aftertaste) or SCA 100-point quality scorecards.
- Splitting flavour selections by tasting phase (`Aroma` / `Taste` / `Finish`).
- Coffee metadata (`structured-coffee-metadata`) and preparation/serving structure (`structured-preparation-serving`) — tracked in their own changes.

## Capabilities

### New Capabilities

<!-- None: interactive 3-level flavour wheel extends existing journal and web-runtime capabilities. -->

### Modified Capabilities

- `coffee-journal`: Support a 3-level flavour taxonomy where Level 3 is optional, per-note intensity (`Subtle` / `Medium` / `Strong`), reusable custom flavour descriptors, interactive radial wheel selection with 3-level search, read-only flavour wheel visualization on tasting details, and backwards-compatible migration of legacy v1 flavour selections.
- `web-runtime`: Persist extended flavour selections (optional Level 3 sub-descriptor, intensity, and custom flag) across browser reloads in static web builds and upgrade prior browser snapshots cleanly.

## Impact

- **Taxonomy & assets**: `FlavourWheel.yaml`, `src/coffeelog/assets/FlavourWheel.yaml`, `src/coffeelog/taxonomy.py` (3-level parsing, color palette metadata, search index, `v2` default version).
- **Domain models**: `src/coffeelog/models.py` (`FLAVOUR_INTENSITIES`, extended `FlavourSelection` with `sub_descriptor_key`/`sub_descriptor_label`, `intensity`, `is_custom`).
- **Persistence & migrations**: `src/coffeelog/db.py` (`tasting_flavours` schema upgrade, `list_custom_flavours()`), `src/coffeelog/web_store.py` (snapshot upgrade and serialization for extended flavour fields).
- **UI & canvas rendering**: new `src/coffeelog/views/flavour_wheel.py` (`flet.canvas` interactive & read-only wheel + geometry hit-testing), updates to `src/coffeelog/views/tasting_editor_view.py`, `src/coffeelog/views/tasting_detail_view.py`, and `src/coffeelog/views/_widgets.py`.
- **Tests**: Unit and view tests across `tests/test_taxonomy.py`, `tests/test_models.py`, `tests/test_db.py`, `tests/test_web_runtime.py`, and `tests/test_views.py`.
