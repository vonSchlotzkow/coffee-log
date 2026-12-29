# Proposal

## Why

CoffeeLog's Flet application (committed on `origin/main` under `src/coffeelog/`) currently only supports manual desktop/mobile runs with a static `0.1.0` version, local filesystem SQLite/photo storage, and no automated web build or publishing pipeline. Establishing the same reproducible `uv` + Hatchling + `nox` + `flet build web` build pipeline, build-time version/release-notes bundling, and multi-channel GitHub Pages deployment used in `vonSchlotzkow/wordle-guru`—together with full browser/WASM runtime persistence and bytes-based photo handling—makes CoffeeLog directly testable and usable in any browser across releases, `main` pre-releases, and pull request previews.

## What Changes

- Configure `pyproject.toml` with Hatchling, `hatch-vcs` dynamic versioning (`src/coffeelog/_version.py`), and `reno-structured-output` build hook (`src/coffeelog/resources/release_notes.json`), plus `reno.yaml` and `releasenotes/` scaffolding so source distributions, wheels, and static Flet web bundles include fresh version and structured release-notes metadata with zero added runtime dependencies.
- Update Flet packaging and dependency groups (`flet>=1.2.0`, `[dependency-groups].build` with `flet[cli]>=1.2.0`, `dev` tooling with `nox-uv`, `pytest`, `reno`, `prek`, `ty`, and `[tool.flet.app]` pointing to `src/main.py` with non-runtime paths excluded).
- Add `noxfile.py` providing reproducible `test`, `lint`, `build`, and `build_web` sessions (generating version and release-notes artifacts via `uv build --wheel` before running `flet build web --yes --route-url-strategy hash`).
- Add `.github/workflows/pages.yml` replicating `wordle-guru`'s multi-channel `gh-pages` deployment:
  - `v*` tag pushes deploy to site root `/` (`--base-url <repo>`).
  - `main` pushes and non-tag `workflow_dispatch` deploy to `/next/` (`--base-url <repo>/next`).
  - Same-repository pull requests (`opened`, `synchronize`, `reopened`) deploy isolated previews to `/pr/<pr-number>/` (`--base-url <repo>/pr/<pr-number>`), write job summaries, and maintain a single sticky PR comment; closing the PR automatically removes `/pr/<pr-number>/` without rebuilding and updates the sticky comment.
  - Fork pull requests skip preview publishing and commenting.
- Add a lightweight standard-library runtime module (`src/coffeelog/release_notes.py`) to resolve the bundled app version and parse/normalize bundled structured Reno release notes across desktop and static web/WASM runtimes.
- Add full static-web (`emscripten` / Pyodide) runtime support to CoffeeLog:
  - Persist journal data (coffees, tasting entries, flavour selections) and attached photos across browser reloads via browser-backed persistence (`ft.SharedPreferences` / web storage synchronization) while keeping local SQLite + filesystem photos on native desktop/mobile runtimes.
  - Support bytes-based photo selection (`FilePicker.pick_files(..., with_data=True)`), storage, and rendering (`ft.Image(src=bytes)` / data-backed retrieval) so attaching, previewing, viewing, replacing, and deleting photos works on static web as well as native platforms where file paths may be unavailable.
- Update `.gitignore` and `README.md` to ignore build-generated metadata (`_version.py`, `release_notes.json`, `storage/`, `build/`, `dist/`) and document local static web builds, `nox` sessions, and GitHub Pages setup.

## Capabilities

### New Capabilities
- `packaging`: Reproducible Python and Flet build configuration (`uv`, Hatchling, `hatch-vcs`, `reno-structured-output`, `nox-uv`, `src/main.py` shim), static Flet web bundling (`flet build web`), and multi-channel GitHub Pages publishing (release, pre-release, and same-repository PR previews with cleanup).
- `release-notes`: Runtime app version resolution and stdlib-only loading/normalization of bundled structured Reno release notes across native and static browser/WASM runtimes.
- `web-runtime`: Static browser/WASM runtime persistence for the coffee journal database and bytes-based photo attachment, storage, and rendering without requiring native filesystem paths.

### Modified Capabilities
- None. (Existing `coffee-journal` requirements on `origin/main` remain unchanged; `web-runtime` extends runtime execution so those journal capabilities persist and support photos in static web builds.)

## Impact

- **Target baseline**: Authored against the Flet application on `origin/main` (`src/coffeelog/`, `pyproject.toml`, `tests/`, `openspec/specs/coffee-journal/spec.md`). Note that the current local checkout is on branch `flet-impl` with staged `mobile/` changes; implementation (`openspec-apply-change`) should be applied on a branch based on `origin/main`.
- **New/modified files at implementation time**:
  - Build & CI: `pyproject.toml`, `uv.lock`, `.python-version`, `.gitignore`, `.pre-commit-config.yaml`, `noxfile.py`, `reno.yaml`, `releasenotes/notes/...`, `.github/workflows/pages.yml`, `README.md`.
  - Package & runtime: `src/main.py`, `src/coffeelog/release_notes.py`, `src/coffeelog/resources/.keep`, `src/coffeelog/main.py`, `src/coffeelog/storage.py`, `src/coffeelog/db.py`, `src/coffeelog/views/tasting_editor_view.py`, `src/coffeelog/views/tasting_detail_view.py`, `src/coffeelog/views/coffee_detail_view.py`.
  - Tests: `tests/test_infra.py`, `tests/test_release_notes.py`, `tests/test_web_runtime.py`, and updates to `tests/test_storage.py` / `tests/test_views.py`.
- **Dependencies**: Raises `requires-python` to `>=3.13` (matching Flet 1.2+ / Pyodide and `wordle-guru`), pins `flet>=1.2.0` (core runtime) and `flet[cli]>=1.2.0` (`build` group), adds `hatch-vcs` and `reno-structured-output>=0.7.0rc2` as build-system requirements (zero new runtime dependencies).
- **GitHub repository settings**: Requires GitHub Pages configured to deploy from branch `gh-pages` (`/ (root)`) and Actions workflow permissions allowing `contents: write` and `pull-requests: write`.
