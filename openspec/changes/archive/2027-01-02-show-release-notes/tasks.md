# Tasks

## 1. Release Notes Dialog and Responsive Header Controls

- [x] 1.1 Create `src/coffeelog/views/release_notes_dialog.py` implementing `COMPACT_WIDTH_BREAKPOINT`, `is_compact_width(width)`, `build_release_notes_dialog(version, release_notes, on_close)` (title with optional `in-work` pill, selectable version line, highlighted `"In Work (Unreleased)"` container, divider-separated newest-first released history, `UNAVAILABLE_NOTES_MESSAGE` / `"No release notes available."` fallbacks, scrollable content, and `"Close"` action), and `build_release_notes_actions(version, release_notes, is_compact=..., on_open=...)` (wide clickable `v<version>` + `in-work` pill vs. compact icon button with version tooltip).
- [x] 1.2 Add unit tests in `tests/test_release_notes_dialog.py` covering `is_compact_width`, wide vs. compact action controls (with and without unreleased notes), dialog rendering for unreleased + released notes, released-only notes, empty notes, unavailable fallback, and close callback invocation; verify `uv run pytest tests/test_release_notes_dialog.py` passes.

## 2. Journal View and App Entry-Point Integration

- [x] 2.1 Update `src/coffeelog/views/journal_view.py` so `build_journal_view` accepts optional `version`, `release_notes`, and `on_open_release_notes` arguments and populates `AppBar.actions` via `build_release_notes_actions` using `is_compact_width(page.width)`.
- [x] 2.2 Update `src/coffeelog/main.py` to load `app_version()` and `load_release_notes()` on startup, set `page.title = f"CoffeeLog v{version}"`, wire `on_open_release_notes` to open `build_release_notes_dialog` via `page.show_dialog(...)` and close via `page.pop_dialog()`, and attach `page.on_resize` to re-render only when `is_compact_width(page.width)` crosses the breakpoint on the root `/` view.
- [x] 2.3 Extend `tests/test_views.py` to verify wide and compact `journal_view` `AppBar` actions, opening/closing the release-notes dialog without disturbing selected tab or journal data, and backwards compatibility when optional release-notes parameters are omitted; verify `uv run pytest tests/test_views.py` passes.

## 3. Release Note Entry and Documentation

- [x] 3.1 Add a Reno release note under `releasenotes/notes/` describing the in-app version badge and scrollable release-notes dialog, and update `README.md` to document viewing release notes in the app and authoring new Reno notes (`uv run reno new <slug>`); verify `uv run reno lint` succeeds cleanly.

## 4. Integration Verification

- [x] 4.1 Run `uv run pytest` and `uv run nox -s lint` and verify all tests, formatting/lint hooks, and `ty check` pass with zero errors.
- [x] 4.2 Run `uv run nox -s build_web -- --base-url coffee-log` (after committing the new release note or verifying `release_notes.json` generation) and confirm `build/web/assets/app/app.zip` includes `coffeelog/views/release_notes_dialog.pyc`, `coffeelog/_version.pyc`, and `coffeelog/resources/release_notes.json`.

## Workflow follow-up

- Verify the version control, `in-work` badge, and scrollable release-notes dialog in the deployed GitHub Pages PR preview across desktop and narrow/mobile widths.
- Archive the OpenSpec change (`openspec-archive-change`) once implementation and review are complete.
