# Design

## Context

See [proposal.md](proposal.md) for motivation and scope, and [specs/packaging/spec.md](specs/packaging/spec.md), [specs/release-notes/spec.md](specs/release-notes/spec.md), and [specs/web-runtime/spec.md](specs/web-runtime/spec.md) for behavioral requirements.

Current state on `origin/main` (the target implementation baseline):
- `pyproject.toml` uses plain `hatchling` with static `version = "0.1.0"`, `requires-python = ">=3.10"`, unpinned `flet` and `pyyaml`, and `[tool.flet.app]` pointing to `path = "src/coffeelog"`, `module = "main"`.
- No `noxfile.py`, `reno.yaml`, `releasenotes/`, `.pre-commit-config.yaml`, `src/main.py`, or GitHub Pages workflow exists.
- `src/coffeelog/main.py` initializes synchronous `AppStorage()` and `CoffeeJournalDB(storage.db_path)` (local SQLite + local `photos/` directory) directly inside synchronous `main(page: ft.Page)`.
- `src/coffeelog/views/tasting_editor_view.py` invokes `file_picker.pick_files(...)` without `with_data=True` and errors when `picked_file.path` is `None` (which is always true on web).
- `src/coffeelog/views/tasting_detail_view.py` and `tasting_editor_view.py` pass local filesystem path strings (`str(photo_path)`) to `ft.Image(src=...)`.
- Remote repository is `https://github.com/vonSchlotzkow/coffee-log.git`.
- Note on local workspace state: this proposal is authored in `/Users/schlotz/src/CoffeeLog` (currently on branch `flet-impl`), while the Flet codebase lives on `origin/main`. Implementation should start from a branch based on `origin/main`.

Reference architecture: `https://github.com/vonSchlotzkow/wordle-guru` (`pyproject.toml`, `noxfile.py`, `.github/workflows/pages.yml`, `reno.yaml`, `src/main.py`, `src/wordle_guru/release_notes.py`, `.pre-commit-config.yaml`).

## Goals / Non-Goals

**Goals:**
- Achieve build, packaging, release-notes bundling, and multi-channel GitHub Pages parity with `vonSchlotzkow/wordle-guru`.
- Bundle VCS-derived version metadata (`hatch-vcs`) and structured Reno release notes (`reno-structured-output`) into `sdist`, `wheel`, and static Flet web bundles (`app.zip`) with zero added runtime dependencies.
- Keep release (`/`), `main` pre-release (`/next/`), and same-repository PR preview (`/pr/<pr-number>/`) static web apps live simultaneously on `gh-pages`, with sticky PR comments and automatic cleanup on PR close.
- Make CoffeeLog fully usable as a standalone static web app (Pyodide/WASM) with client-side browser persistence across reloads and bytes-based photo attachment, storage, and rendering, while keeping native desktop/mobile SQLite + filesystem behavior intact.

**Non-Goals:**
- Adding an in-app UI dialog/screen for displaying release notes in this change (the runtime loader `src/coffeelog/release_notes.py` and build-time bundling are established here so future UI/CLI surfaces can consume them directly).
- Cloud sync, multi-device sync, or any backend server for the web app.
- Publishing PR previews or posting PR comments for pull requests originating from forks.
- Deploying via `actions/deploy-pages` environment artifacts (which replace the whole site on each deploy and cannot host simultaneous `/`, `/next/`, and `/pr/<number>/` channels).
- Removing or modifying legacy standalone scripts (`plot_flavourwheel.py`, `requirements.txt`).

## Decisions

### 1. Packaging, Hatchling hooks, and `src/main.py` shim
Configure `pyproject.toml` following `wordle-guru`:
- `[build-system]`: `requires = ["hatchling", "hatch-vcs", "reno-structured-output>=0.7.0rc2"]`, `build-backend = "hatchling.build"`.
- `[project]`: `name = "coffeelog"`, `dynamic = ["version"]`, `requires-python = ">=3.13"`, `dependencies = ["flet>=1.2.0", "pyyaml>=6.0"]`, and `[project.scripts]` exposing `coffeelog = "coffeelog.main:run"`.
- `[dependency-groups]`:
  - `build = ["flet[cli]>=1.2.0"]`
  - `dev = ["nox-uv>=0.7.0", "prek>=0.2.25", "pytest>=8.4.0", "pytest-cov>=6.1.1", "reno>=4.2.0", "ty>=0.0.9"]`
- Hatch hooks:
  - `[tool.hatch.version]`: `source = "vcs"`, `raw-options.version_scheme = "no-guess-dev"`.
  - `[tool.hatch.build.hooks.vcs]`: `version-file = "src/coffeelog/_version.py"`.
  - `[tool.hatch.build.hooks.reno-structured-output]`: `output = "src/coffeelog/resources/release_notes.json"`.
  - `[tool.hatch.build.targets.wheel]`: `packages = ["src/coffeelog"]`.
- `[tool.flet.app]`: switch from `path = "src/coffeelog"` to `path = "src"`, `module = "main"` with a thin `src/main.py` shim importing `main, run` from `coffeelog.main`, and `exclude = [".git", ".flet", ".venv", "build", "dist", "tests", "openspec", "releasenotes", "storage", "mobile"]`.
- Keep `src/coffeelog/resources/.keep` tracked in git while ignoring generated `src/coffeelog/_version.py` and `src/coffeelog/resources/release_notes.json` in `.gitignore`.
- Pin `.python-version` to `3.13` to match `wordle-guru` and Flet 1.2's Pyodide target, and add `reno.yaml` (`notesdir: notes`, `release_tag_re: 'v?\d+\.\d+\.\d+.*'`, `stop_at_branch_base: false`) with an initial note under `releasenotes/notes/`.
- **Why**: Pointing `[tool.flet.app].path` to `"src"` with `src/main.py` ensures `coffeelog` is packaged as a real importable package inside `app.zip`, keeping `from coffeelog...` imports and `importlib.resources.files("coffeelog")` working identically across desktop, wheel installs, and Pyodide/WASM. Putting `flet[cli]` in `[dependency-groups].build` keeps build tooling out of runtime dependencies while matching `wordle-guru`.
- **Alternative considered**: Keeping `path = "src/coffeelog"` without `src/main.py`. Rejected because `flet build web` places `path` directly on `sys.path`, breaking package-qualified imports (`coffeelog.*`) and `importlib.resources.files("coffeelog")` inside `app.zip`.
- **Alternative considered**: Putting `flet` behind an optional `[gui]` extra like `wordle-guru`. Rejected because CoffeeLog is a Flet-only application (no separate CLI or TUI frontend), so keeping `flet>=1.2.0` in `[project.dependencies]` avoids unnecessary install ceremony while `flet[cli]` stays in `[dependency-groups].build`.

### 2. Local task automation (`noxfile.py` + `.pre-commit-config.yaml`)
Mirror `wordle-guru`'s `noxfile.py` using `nox-uv` (`options.default_venv_backend = "uv"`):
- `test` (`python=["3.13", "3.14"]`, `uv_groups=["dev"]`): runs `pytest`.
- `lint` (`uv_all_groups=True`): runs `prek run --all-files` and `ty check`.
- `build`: installs `build` and runs `python -m build` (producing both `sdist` and `wheel`, verifying two-stage builds).
- `build_web` (`uv_groups=["build"]`): runs `uv build --wheel --out-dir <tmpdir>` first to invoke the Hatchling `vcs` and `reno-structured-output` hooks and generate fresh `_version.py` and `release_notes.json`, then runs `flet build web --yes --route-url-strategy hash *s.posargs`.
- Add `.pre-commit-config.yaml` (ruff format/check + standard pre-commit-hooks) and `[tool.ruff]` config in `pyproject.toml`.
- **Why**: Guarantees local static web builds and CI execute the exact same metadata-generation and `flet build web` sequence, and allows passing `-- --base-url coffee-log` locally.
- **Alternative considered**: Shell scripts or Makefile targets. Rejected to maintain direct parity with `wordle-guru`'s `nox-uv` workflow.

### 3. Multi-channel GitHub Pages workflow (`.github/workflows/pages.yml`)
Replicate `wordle-guru`'s `.github/workflows/pages.yml` architecture:
- **Triggers**: `push` (`branches: [main]`, `tags: ["v*"]`), `pull_request` (`types: [opened, synchronize, reopened, closed]`), `workflow_dispatch`.
- **Permissions**: `contents: write` and `pull-requests: write`.
- **Concurrency**:
  - `group: ${{ github.event_name == 'pull_request' && format('pages-pr-{0}', github.event.pull_request.number) || format('pages-ref-{0}', github.ref) }}`
  - `cancel-in-progress: ${{ github.event_name == 'pull_request' }}`
  - Keeps PR force-pushes fast by cancelling superseded builds for the same PR without cancelling unrelated PRs, `main`, or `v*` tag releases.
- **Two jobs**:
  1. `deploy`: runs when not a `pull_request`, or when `pull_request` action `!= 'closed'` AND `github.event.pull_request.head.repo.full_name == github.repository`.
     - Checks out with `fetch-depth: 0` (required for `hatch-vcs` and `reno`).
     - Resolves channel dynamically using `${{ github.repository_owner }}` and `${{ github.event.repository.name }}`:
       - `refs/tags/v*` -> `name=release`, `base_url=${REPO_NAME}`, `dest=root`
       - `main` / non-tag `workflow_dispatch` -> `name=prerelease`, `base_url=${REPO_NAME}/next`, `dest=next`
       - `pull_request` -> `name=pr-${PR_NUMBER}`, `base_url=${REPO_NAME}/pr/${PR_NUMBER}`, `dest=pr/${PR_NUMBER}`
     - Runs `astral-sh/setup-uv@v5` with `UV_PYTHON: "3.13"` and `FLET_CLI_NO_RICH_OUTPUT: "1"`.
     - Runs `uv build --wheel --out-dir "$tmp_dist"` to materialize `_version.py` and `release_notes.json`.
     - Runs `uv run --group build flet build web --yes --verbose --base-url "${base_url}" --route-url-strategy hash`.
     - Publishes `build/web/` to an isolated temporary `git worktree` on `gh-pages` using a 5-attempt fetch/apply/push retry loop:
       - `root`: deletes top-level entries except `.git`, `next`, `pr`, `.nojekyll`, copies `build/web/.`.
       - `next` or `pr/<num>`: replaces only that subdirectory.
       - Always touches `.nojekyll`.
     - Appends channel/URL summary to `$GITHUB_STEP_SUMMARY`.
     - On `pull_request`, upserts a single sticky PR comment via `actions/github-script@v7` keyed by `<!-- coffeelog-pages-preview -->`.
  2. `cleanup-pr-preview`: runs on `pull_request` `closed` for same-repository PRs (`fetch-depth: 1`), removes `pr/<pr-number>/` and `rmdir pr` if empty on `gh-pages` (with the same 5-attempt retry loop) without building the app, writes cleanup summary, and updates the sticky PR comment if found.
- **Why**: Avoids `pull_request_target` security exposure on forks, supports parallel builds without `gh-pages` race failures, and uses dynamic repo naming (`coffee-log`) so URLs stay accurate if the repository is renamed or forked.
- **Alternative considered**: `actions/deploy-pages`. Rejected because it replaces the entire site per deploy and cannot serve simultaneous `/`, `/next/`, and `/pr/<number>/` channels.

### 4. Stdlib-only version & release-notes module (`src/coffeelog/release_notes.py`)
Adapt `wordle-guru`'s `release_notes.py` for `coffeelog`:
- `app_version() -> str`: imports `coffeelog._version.__version__`, falls back to `importlib.metadata.version("coffeelog")`, and finally `"dev"`.
- `load_release_notes() -> ReleaseNotes`: reads `importlib.resources.files("coffeelog").joinpath("resources/release_notes.json")` via stdlib `json`, returning immutable `ReleaseNotes`, `ReleaseEntry`, and `NoteCategory` dataclasses with `unreleased` (`meta.released == False`) separated from `released` (`meta.released == True`), canonical Reno category ordering, rST inline-literal (` ``code`` ` -> `` `code` ``) and paragraph line-wrap normalization, and graceful `ReleaseNotes(available=False)` fallback when missing/corrupt.
- **Why**: Zero runtime dependencies, works identically in Pyodide (where `.dist-info` metadata may be absent) and native wheels.

### 5. Static-web (`emscripten`) browser persistence and bytes-based photo storage
Design a clean platform-dispatch boundary in `src/coffeelog/` that keeps native SQLite + filesystem storage unchanged while giving static web full persistence across reloads:

- **Runtime detection**: Helper `is_web_runtime(page: ft.Page | None = None) -> bool` returning `sys.platform == "emscripten" or bool(getattr(page, "web", False))`.
- **Repository protocol & web store (`src/coffeelog/db.py` + `src/coffeelog/web_store.py`)**:
  - Define a `JournalRepository` `Protocol` matching the existing `CoffeeJournalDB` methods plus an `async def persist() -> None` hook (a no-op on native `CoffeeJournalDB`, where SQLite writes directly to disk).
  - On native platforms: continue using `CoffeeJournalDB(storage.db_path)` unchanged.
  - On web (`is_web_runtime(page)`): use `WebJournalRepository` backed by in-memory `dict[str, Coffee]` and `dict[str, TastingEntry]` collections enforcing the exact same validation, foreign-key/cascade delete semantics (deleting a coffee cascades to its tastings and returns their `photo_rel_path`s), ordering (`tasted_at DESC, created_at DESC`; case-insensitive coffee/place sorting), and schema version (`{"schema_version": 1, "coffees": [...], "tastings": [...]}`).
  - Persist the serialized JSON payload into `ft.SharedPreferences` (registered in `page.services`, backed by browser `localStorage`) under key `"coffeelog.journal.v1"`.
  - Load once on startup inside `async def main(page: ft.Page)` before the initial `render_route()`. If the stored payload is missing, initialize empty; if corrupt or unsupported schema version, reset cleanly to an empty in-memory store (without immediately overwriting raw browser storage until the user explicitly saves) and display a non-blocking warning snackbar.
  - Serialize concurrent persistence writes with an `asyncio.Lock` and await `repo.persist()` inside async save/delete handlers before displaying confirmation or navigating, guaranteeing reloads immediately reflect saved data.
  - **Why**: Pure-Python JSON over `ft.SharedPreferences` requires zero Pyodide `sqlite3` WASM module assumptions, keeps storage footprint small (no 32 KB empty SQLite page overhead), and uses Flet 1.x's first-party `SharedPreferences` service natively bridged to browser `localStorage`.
  - **Alternative considered**: Running `sqlite3` in Pyodide MEMFS and base64-encoding the entire binary `.db` file into `localStorage` on every mutation. Rejected because it relies on Pyodide shipping `sqlite3` in Flet's WASM bundle, inflates storage size by ~33% base64 overhead plus SQLite page padding, and complicates debugging/recovery of corrupt payloads.

- **Photo storage protocol & bytes-based handling (`src/coffeelog/storage.py`, `src/coffeelog/web_store.py`, views)**:
  - Define a `PhotoStorage` `Protocol` supporting both path- and bytes-based operations:
    - `save_photo(source_path, tasting_id) -> str` (native filesystem copy)
    - `save_photo_bytes(data: bytes, filename: str, tasting_id: str) -> str` (validates extension from `filename` against `ALLOWED_PHOTO_EXTENSIONS` and safe `tasting_id`; writes file on native, or stages/stores base64 payload on web)
    - `read_photo_bytes(rel_path: str | None) -> bytes | None` (reads file bytes on native or decodes stored bytes on web)
    - `resolve_photo_path(rel_path: str | None) -> Path | None` (native path resolution; returns `None` on web)
    - `delete_photo(rel_path: str | None) -> bool` and `cleanup_photos(rel_paths) -> int`
    - `async def persist_photo(rel_path: str, data: bytes) -> None` / `async def remove_persisted_photos(rel_paths) -> None` (no-op on native; writes/removes per-photo keys `"coffeelog.photo.<rel_path>"` in `ft.SharedPreferences` on web).
  - Storing each web photo under its own `SharedPreferences` key (`"coffeelog.photo.<rel_path>"`) instead of embedding base64 inside `"coffeelog.journal.v1"` keeps routine text/rating edits fast and prevents a photo quota error from corrupting the journal JSON key.
  - Enforce a safe web photo size cap (e.g., `MAX_WEB_PHOTO_BYTES = 1_500_000` bytes raw, ~2 MB base64) before attempting `SharedPreferences.set(...)`, and catch browser quota/storage exceptions cleanly so existing saved journal entries remain intact and the user sees an actionable error snackbar.
  - In `tasting_editor_view.py`:
    - Call `file_picker.pick_files(dialog_title="Select tasting photo", file_type=ft.FilePickerFileType.IMAGE, allow_multiple=False, with_data=True)`.
    - Prefer `picked_file.bytes` when available (always populated on web and supported on native); fall back to `picked_file.path` if `bytes` is `None`.
    - Render editor previews and `tasting_detail_view.py` photos using `ft.Image(src=photo_bytes, ...)` when bytes are available (falling back to `str(photo_path)` on native if needed), leveraging Flet 1.x's native `Image.src: str | bytes` support.
    - Make `handle_save` and `handle_delete` handlers async so photo persistence/removal and journal persistence complete (with rollback on error) before showing success feedback and navigating.
  - **Why**: One uniform bytes-capable pipeline makes photo attachment work seamlessly on static web (where `FilePickerFile.path` is always `None`) AND on sandboxed mobile/desktop pickers that return bytes without exposing direct filesystem paths.
  - **Alternative considered**: Disabling photo attachment on web. Rejected because the user explicitly requested full web runtime support including web photo uploads.

## Risks / Trade-offs

- **Browser `localStorage` quota (~5 MB per origin)** → Multiple large high-resolution photos can exhaust browser `localStorage`. Mitigation: store each photo in its own key separate from journal metadata, enforce a 1.5 MB per-photo size cap on web with clear user messaging, catch storage/quota errors cleanly on save without losing journal records, and document the browser storage limit in `README.md`.
- **Browser storage isolation across GitHub Pages paths** → GitHub Pages serves `/`, `/next/`, and `/pr/<n>/` under the same origin (`https://<user>.github.io`), meaning they share `localStorage` unless prefixed. Mitigation: keep the shared `coffeelog.journal.v1` key (or let Flet's `window.flet.storagePrefix` override if desired) and document that browser data is stored locally per browser origin; avoid destructive schema changes without bumping the schema key.
- **GitHub Pages propagation lag (~30–90 s after `gh-pages` push)** → Reviewers clicking a PR preview link immediately may briefly see a 404 or previous build. Mitigation: include the propagation-delay note in the sticky PR comment (same as `wordle-guru`).
- **Large `gh-pages` history growth over time from static Flutter/Pyodide bundles** → Each PR/release push commits a full static web bundle to `gh-pages`. Mitigation: acceptable at current project scale (same trade-off as `wordle-guru`); history can be squashed later if needed.
- **Repository Actions / Pages settings prerequisite** → First deploy requires GitHub Pages set to deploy from `gh-pages` (`/ (root)`) and Actions permissions allowing `contents: write` and `pull-requests: write`. Mitigation: document exact setup steps in `README.md`.
- **Workspace branch alignment before implementation** → Current local checkout is on `flet-impl` with staged `mobile/` changes rather than `origin/main`. Mitigation: record explicitly in `tasks.md` that implementation must be applied on a clean branch created from `origin/main`.

## Migration Plan

1. Check out a clean implementation branch from `origin/main` (carrying this OpenSpec change directory over if needed).
2. Apply packaging, `noxfile.py`, Reno, runtime version/release-notes loader, web persistence/photo support, tests, and `.github/workflows/pages.yml`.
3. Verify locally with `uv run pytest`, `nox -s lint`, `nox -s build`, and `nox -s build_web` (serving `build/web/` locally and testing coffee creation, tasting + photo upload, and browser reload persistence).
4. Configure GitHub repository **Settings -> Pages** to deploy from branch `gh-pages` (`/ (root)`) and confirm Actions workflow write permissions.
5. Open a pull request from a repository branch to verify the `/pr/<pr-number>/` preview deploy, sticky PR comment, and cleanup on merge, followed by `main` (`/next/`) and `v*` tag (`/`) deploys.
6. Rollback: if a deployment regresses a channel, revert on `main` (re-deploys `/next/`), push a patch `v*` tag (re-deploys `/`), or remove a broken `pr/<n>/` folder on `gh-pages`.
