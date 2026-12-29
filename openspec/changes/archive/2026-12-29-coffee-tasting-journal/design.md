# Design

## Context

See [proposal.md](./proposal.md) for motivation and scope, and [specs/coffee-journal/spec.md](./specs/coffee-journal/spec.md) for the capability requirements.

Current repository state and constraints:
- The repository contains `FlavourWheel.yaml` (a 2-level hierarchy: 9 categories x 6 descriptors = 54 descriptors), a standalone Plotly gapminder stub (`plot_flavourwheel.py`), and `requirements.txt` listing only `plotly`.
- No app code, test suite, or `flet` dependency exists yet.
- The app will be built with Flet (Python) as a cross-platform, mobile-first journal.
- Future opt-in community comparison and recommendation features are explicitly deferred, so local records should stay clean and portable without introducing a backend now.

## Goals / Non-Goals

**Goals:**
- Deliver an offline-capable, cross-platform Flet application runnable on desktop and packaged for mobile (`flet build`).
- Persist coffees, linked tasting entries, flavour descriptor selections, and optional photos locally with zero external runtime services.
- Keep the data model lightweight for fast café/home logging while preserving stable identifiers, UTC timestamps, and versioned taxonomy keys for future sync, analytics, or opt-in sharing.
- Isolate storage path resolution and persistence from Flet UI controls so core behavior is unit-testable without launching a GUI.

**Non-Goals:**
- Backend API, user accounts, cloud synchronization, or opt-in community comparison/recommendations.
- Automatic GPS/location capture or map integration.
- Structured numeric brew-recipe logging (dose, yield, temperature, brew time, grind setting) as separate typed columns in v1.
- Inline live camera capture plugins or automatic image resizing (`Pillow`) in v1.
- Interactive radial/sunburst flavour wheel UI inside the app; `plot_flavourwheel.py` remains untouched.
- Backup/export UI (JSON/zip export is deferred as a follow-up).

## Decisions

### 1. Packaged local-first runtime (native mobile + desktop)
- **Decision**: Target packaged standalone apps via `flet build` for mobile (iOS/Android) and desktop (macOS/Windows/Linux), running fully locally with no server component in v1.
- **Rationale**: Matches offline café/home usage, keeps v1 self-contained without hosting/auth overhead, and supports a fast desktop dev loop (`flet run`).
- **Alternatives considered**:
  - *Server-hosted web/PWA*: Adds hosting, auth, HTTPS, and offline-sync complexity upfront.
  - *Offline-first mobile + synced web/desktop*: Requires a conflict-resolution and sync layer from day one.

### 2. Local persistence with SQLite (`sqlite3`)
- **Decision**: Store structured journal data in a single SQLite database (`coffeelog.db`) inside the app data directory using Python's stdlib `sqlite3`, with `PRAGMA foreign_keys = ON` and `PRAGMA user_version` schema versioning starting at `1`.
- **Rationale**: Zero extra dependencies (packages cleanly with Flet), safe atomic writes inside mobile sandboxes, relational queries for 1-to-many coffee/tasting relationships and place-label suggestions, and straightforward schema migrations later.
- **Alternatives considered**:
  - *Plain JSON/YAML files*: Human-readable, but brittle for atomic updates, indexing/filtering, and schema evolution on mobile sandboxes.

### 3. Hybrid lightweight data model and schema
- **Decision**: Use UUIDv4 text primary keys, ISO-8601 UTC timestamps, and normalized links:

```text
coffees (1) --------< (N) tasting_entries (1) --------< (N) tasting_flavours
- id (PK, UUID)           - id (PK, UUID)                   - tasting_id (FK)
- name (NOT NULL)         - coffee_id (FK, CASCADE)         - taxonomy_version
- roaster                 - tasted_at (UTC ISO-8601)        - category_key
- origin                  - place_label (NOT NULL)          - descriptor_key
- process                 - context_type (home|cafe|other)  - category_label
- roast_level             - brew_method                     - descriptor_label
- notes                   - prep_notes                      PK (tasting_id,
- created_at              - rating (INTEGER 1..5)               taxonomy_version,
- updated_at              - impressions                         category_key,
                          - photo_rel_path                      descriptor_key)
                          - created_at
                          - updated_at
```

- `place_label` is free text entered by the user; previously used labels are queried via `SELECT DISTINCT place_label FROM tasting_entries ORDER BY place_label` to offer quick selection suggestions without requesting GPS permissions.
- `context_type` uses a small controlled set (`home`, `cafe`, `other`); `brew_method` is an optional picklist (e.g., Espresso, Pour-over, AeroPress, French press, Moka pot, Cold brew, Filter, Other); `prep_notes` holds optional free-text details (dose/ratio/grind/milk/water).
- `rating` uses a `1-5` scale (enforced with `CHECK (rating BETWEEN 1 AND 5)`).
- Deleting a coffee cascades only within its local database rows; storage cleanup removes any orphaned photo files referenced by deleted tasting entries.
- **Rationale**: Keeps café logging fast (no sparse numeric recipe form) while normalizing enough structure (`coffee_id`, `context_type`, `brew_method`, flavour keys, UUIDs) for filtering and future comparison. Typed recipe fields can be added later as nullable columns via a `user_version` migration.
- **Alternatives considered**:
  - *Fully structured numeric recipe schema*: Helpful for home dialing-in, but adds friction for café tastings where exact brew parameters are unknown.

### 4. Bundled, versioned flavour taxonomy with category drill-down chips
- **Decision**: Adopt `FlavourWheel.yaml` as the initial v1 taxonomy (`taxonomy_version = "v1"`, 9 categories x 6 descriptors), bundled as an app asset and parsed with `pyyaml`. Normalize category and descriptor keys to stable slugs (e.g., `fruity` / `citrus`) and store both keys and display labels in `tasting_flavours`. Render flavour selection in Flet as category selector tabs/pills revealing multi-select descriptor chips.
- **Rationale**: Reuses the existing repository asset, works cleanly with touch input on narrow phone screens, and preserves old entries intact if the taxonomy later expands to a 3-tier wheel or adds custom tags.
- **Alternatives considered**:
  - *Expand to full 3-tier SCA wheel first*: More curation overhead and deeper tap paths before the journal is validated.
  - *Interactive radial/sunburst wheel UI*: High cross-platform canvas/WebView complexity and poor touch accuracy on small screens.

### 5. App-managed photo storage via Flet `FilePicker`
- **Decision**: Allow at most one optional photo per tasting entry (matching the current spec). Select images via Flet's `FilePicker`, copy the selected file into `<app_data_dir>/photos/<tasting-id>.<ext>`, and persist only the relative filename (`photos/<tasting-id>.<ext>`) in `tasting_entries.photo_rel_path`. Replace/delete removes the previous file on disk when no longer referenced. Do not depend on `Pillow` for resizing in v1.
- **Rationale**: Relative filenames keep the database portable across OS path differences and future export/sync. Copying into app-managed storage prevents broken references if the user moves/deletes the original file. Skipping `Pillow` avoids native image-library packaging issues during mobile `flet build`.
- **Alternatives considered**:
  - *Store image BLOBs in SQLite*: Bloats the DB file and slows list queries.
  - *Store original OS file path*: Breaks across devices/exports and after external file cleanup or sandbox restarts.
  - *Native camera plugin + resizing in v1*: Higher mobile plugin and build fragility; can be added later once core flow works cross-platform.

### 6. Project layout and Python packaging
- **Decision**: Add `pyproject.toml` defining the `coffeelog` package and runtime dependencies (`flet`, `pyyaml` — pure Python besides Flet itself), usable with `uv` or standard `pip`. Keep `requirements.txt` and `plot_flavourwheel.py` untouched so `plotly`/`numpy` are not pulled into packaged app builds. Organize code under `src/coffeelog/`:

```text
src/coffeelog/
  main.py          # Flet entrypoint, app wiring, view routing
  models.py        # Dataclasses & validation (Coffee, TastingEntry, FlavourSelection)
  storage.py       # App data dir resolution, DB path, photo copy/resolve/delete helpers
  db.py            # SQLite connection, schema init/migrations, repository CRUD + queries
  taxonomy.py      # FlavourWheel.yaml loader, slugification, versioned taxonomy lookup
  views/
    journal_view.py       # Home view: recent tastings & coffees toggle/list + empty state
    coffee_detail_view.py # Coffee metadata + linked tasting entries + add tasting action
    tasting_editor_view.py# Create/edit coffee & tasting entry (prep, place, flavours, photo)
    tasting_detail_view.py# Read-only tasting detail with edit/delete actions
tests/
  test_db.py
  test_taxonomy.py
  test_storage.py
```

- **Rationale**: Clean separation between domain/persistence (`models.py`, `db.py`, `storage.py`, `taxonomy.py`) and Flet UI (`views/`), enabling thorough headless unit tests using `pytest` and temporary directories.
- **Alternatives considered**:
  - *Single-file Flet script*: Faster for a prototype, but mixes UI state with SQLite/filesystem logic and resists testing.
  - *Adding Flet to `requirements.txt`*: Mixes unrelated `plotly` script dependencies into the mobile app dependency set.

### 7. Navigation and responsive mobile-first views
- **Decision**: Use Flet's route/view stack across 4 views (`Journal`, `Coffee Detail`, `Tasting Editor`, `Tasting Detail`) with responsive widths so layouts work comfortably on narrow phone screens and expand cleanly on desktop windows. Include an inline "New coffee" option inside the Tasting Editor so logging a brand-new coffee and its first tasting takes one flow.
- **Rationale**: Minimizes taps for the primary workflow (log a tasting right after brewing or ordering) while keeping coffee metadata and tasting history clearly separated.

## Risks / Trade-offs

- **[Risk] Mobile `flet build` toolchain requirements** (Xcode/CocoaPods for iOS, Android SDK/Flutter for Android) may not be available on every dev machine. → **Mitigation**: Keep core logic tested via `pytest` and UI exercised via desktop `flet run`; treat mobile packaging verification as an explicit check rather than blocking headless/desktop milestones.
- **[Risk] Platform differences in Flet app-data directory resolution** across desktop and mobile runtimes. → **Mitigation**: Centralize path resolution in `storage.py` (reading Flet's app storage environment variable with a safe platform fallback and injectable override for tests).
- **[Risk] Unbounded photo storage without resizing** when users attach large phone camera images. → **Mitigation**: Document as a known v1 trade-off; because photo access goes through `storage.py`, compression/resizing can be added later without changing DB schema or UI code.
- **[Risk] Local-only storage has no automatic backup or cross-device sync.** → **Mitigation**: Use UUID PKs, UTC timestamps, relative photo paths, and `PRAGMA user_version` migrations so a JSON/zip export or sync layer can be added cleanly in a later change.
- **[Risk] `FlavourWheel.yaml` may feel coarse for experienced tasters.** → **Mitigation**: Store versioned keys and labels alongside free-text `impressions` so a richer taxonomy can be introduced later without losing or invalidating existing tasting records.
- **[Risk] Flet `FilePicker` behavior differs across desktop/mobile OSes (e.g., returned path vs sandboxed URI).** → **Mitigation**: Verify file-copy flow in `storage.py` on desktop and mobile; handle missing/cancelled picker results gracefully so tastings always remain saveable without a photo.

## Open Questions

- Which mobile platform(s) will be built and signed first when testing `flet build` (e.g., iOS, Android, or desktop-only initially)?
- Should the `1-5` rating input allow half-star increments (e.g., `3.5`) or whole integers only in the UI? (Current schema uses `INTEGER 1..5`; if half-stars are desired before implementation, switch the column to `REAL` or `2..10` half-step integer.)
