# CoffeeLog

Cross-platform personal coffee tasting journal built with [Flet](https://flet.dev) (Python).

Records coffees and distinct home or café tasting occasions with preparation context, categorized flavour descriptors (from the bundled v1 `FlavourWheel.yaml`), a 1–5 rating, free-text impressions, an optional single photo stored locally, and a user-selected place label (no GPS permissions required).

## Setup

Requires Python 3.13+ and [`uv`](https://docs.astral.sh/uv/).

```bash
uv sync
```

Install all development and build dependency groups (`pytest`, `nox-uv`, `prek`, `ty`, `reno`, `flet[cli]`):

```bash
uv sync --all-groups
```

## Run the App

Run via the console script:

```bash
uv run coffeelog
```

Run via Flet CLI (requires the `build` dependency group):

```bash
uv run --group build flet run
uv run --group build flet run --web
```

### Storage

- **Desktop / mobile**: Journal data is stored in local SQLite (`coffeelog.db`) and photos are saved under `photos/` in the OS app data directory. Set `FLET_APP_STORAGE_DATA` to override the storage directory during development.
- **Static web (browser/WASM)**: Journal records and photos persist locally in browser storage (`SharedPreferences` / `localStorage`) across page reloads with no backend required. Individual web photos are capped at 1.5 MB to stay safely within browser storage quotas (~5 MB per origin).

## Development Tasks (`nox`)

Run tests, linters/type checks, and package builds via `nox`:

```bash
uv run pytest
uv run nox -s test
uv run nox -s lint
uv run nox -s build
```

## Static Web Build & GitHub Pages

Build the standalone static web SPA (Flutter web + Pyodide WASM, zero backend required):

```bash
uv run nox -s build_web
```

Pass extra flags (for example, a GitHub Pages sub-path):

```bash
uv run nox -s build_web -- --base-url coffee-log
```

Serve the built bundle locally for testing:

```bash
python -m http.server --directory build/web
```

Or run `flet build web` directly without Nox (run `uv build --wheel --out-dir <tmp>` first to refresh `_version.py` and `release_notes.json`):

```bash
uv run --group build flet build web --yes --base-url coffee-log --route-url-strategy hash
```

To deploy automatically with [.github/workflows/pages.yml](.github/workflows/pages.yml):
1. In your GitHub repository, open **Settings -> Pages**.
2. Under **Build and deployment**, set **Source** to **Deploy from a branch**, select **`gh-pages`** and **`/ (root)`**, and save.
3. Ensure repository Actions settings allow workflows to request `contents: write` and `pull-requests: write` permissions.
4. Deployments keep release, pre-release, and pull request preview channels live simultaneously on `gh-pages`:
   - **Release (`v*` tag pushes)**: published at `/` (`https://<user>.github.io/<repo>/`).
   - **Pre-release (`main` pushes or manual `workflow_dispatch` on a non-tag ref)**: published at `/next/` (`https://<user>.github.io/<repo>/next/`).
   - **Pull request previews (same-repository PR `opened`, `synchronize`, `reopened`)**: published at `/pr/<pr-number>/` (`https://<user>.github.io/<repo>/pr/<pr-number>/`), with the preview URL posted and updated in a sticky PR comment and workflow job summary.
   - **Automatic cleanup (same-repository PR `closed`)**: removes `/pr/<pr-number>/` from `gh-pages` and updates the sticky PR comment if present.
   - **Fork pull requests**: preview publishing and PR commenting are skipped automatically so untrusted fork code never runs with write permissions.

## Native Packaging (`flet build`)

Build standalone native packages with Flet:

```bash
# macOS / Linux / Windows desktop
uv run --group build flet build macos
uv run --group build flet build linux
uv run --group build flet build windows

# Mobile (requires Xcode for iOS or Android SDK/Java for Android)
uv run --group build flet build apk --permissions photo_library
uv run --group build flet build ipa --permissions photo_library
```

Do not request `location` permission; place labels are entered or selected manually.

## Release Notes

- **In-app viewer**: CoffeeLog shows the running version (and an amber `in-work` badge when unreleased changes are bundled) in the home header. On desktop/wide screens click `v<version>`, and on narrow/mobile screens tap the info / new-releases icon button to open the scrollable release-notes dialog.
- **Authoring notes**: Add a new Reno release note for user-visible changes:

```bash
uv run reno new <short-slug>
uv run reno lint
```

  Reno reads committed git history, so newly added YAML notes under `releasenotes/notes/` are included in `src/coffeelog/resources/release_notes.json` on the next package or static web build after committing.

## Repository Notes

- `FlavourWheel.yaml` is the source taxonomy (9 categories x 6 descriptors, bundled into `src/coffeelog/assets/FlavourWheel.yaml` for packaged builds).
- Package builds automatically generate `src/coffeelog/_version.py` (via `hatch-vcs`) and `src/coffeelog/resources/release_notes.json` (via `reno-structured-output`) from git history and `releasenotes/notes/`; both generated files stay untracked in git.
- `plot_flavourwheel.py` and `requirements.txt` remain standalone and are not pulled into the Flet app package.

## Flavour Wheel References

Flavour wheel in high resolution found at:
- [scanews](https://www.scanews.coffee/wp-content/uploads/2016/01/SCAA_FlavorWheel.01.18.15.jpg)
- [notbadcoffee](https://notbadcoffee.com/flavor-wheel-en/)
