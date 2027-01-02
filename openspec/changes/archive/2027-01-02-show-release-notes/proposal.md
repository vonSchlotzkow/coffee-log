# Proposal

## Why

CoffeeLog already bundles VCS-derived version metadata (`_version.py`) and structured Reno release notes (`release_notes.json`) at build time and loads them via `src/coffeelog/release_notes.py`, but users running the Flet app on desktop, mobile, or GitHub Pages (`/`, `/next/`, and `/pr/<number>/` previews) currently have no in-app way to see the running version, whether unreleased in-work changes are active, or what changed in each release. Surfacing version, in-work status, and a scrollable release-notes dialog in the CoffeeLog Flet GUI—matching `vonSchlotzkow/wordle-guru`—gives users and reviewers immediate, offline visibility into every build.

## What Changes

- Surface the resolved application version and a subtle `in-work` indicator (when unreleased entries exist) in CoffeeLog's home `AppBar` without cluttering wide desktop or narrow mobile layouts:
  - **Wide viewports**: display a clickable version control (`v<version>`) alongside an unobtrusive `in-work` badge when unreleased entries exist.
  - **Compact / narrow viewports**: display a compact info / new-releases icon button (visually distinguished in amber when unreleased entries exist, with tooltip showing version and in-work status) so the mobile `AppBar` stays slim.
- Update the application window/page title to include the resolved version (`CoffeeLog v<version>`).
- Add a reusable scrollable release-notes `ft.AlertDialog` (`build_release_notes_dialog`) displaying:
  - App title (`CoffeeLog v<version>`) with an `in-work` pill when unreleased entries exist.
  - Selectable version string.
  - A highlighted `"In Work (Unreleased)"` section listing all unreleased Reno categories and items when present.
  - Full released version history in newest-first order grouped by version and category, separated by dividers.
  - Graceful fallback messaging when bundled release notes are missing (`UNAVAILABLE_NOTES_MESSAGE`) or empty (`"No release notes available."`).
  - A `"Close"` action button that dismisses the dialog without disturbing the current tab, route, or journal state.
- Add a Reno release note entry under `releasenotes/notes/` documenting the in-app release-notes dialog, and document the release-notes workflow (`reno new`) in `README.md`.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `release-notes`: Add in-app Flet GUI display requirements for surfacing the current application version, unobtrusive `in-work` status across wide and compact viewports, and a scrollable release-notes dialog showing in-work entries, released history, and unavailable fallbacks.

## Impact

- **UI & Entry Point**:
  - New `src/coffeelog/views/release_notes_dialog.py` (dialog builder + responsive `AppBar` action helpers).
  - Updated `src/coffeelog/views/journal_view.py` (accept optional `version` and `release_notes` / `on_open_release_notes`, render responsive `AppBar` actions).
  - Updated `src/coffeelog/main.py` (load `app_version()` and `load_release_notes()`, set `page.title`, wire dialog open/close and responsive resize updates).
- **Release Notes & Docs**:
  - New note under `releasenotes/notes/` for this change.
  - Updated `README.md` documenting how to author Reno notes (`uv run reno new ...`) and view release notes in the app.
- **Tests**:
  - New/updated tests in `tests/test_views.py` (and/or `tests/test_release_notes_dialog.py`) covering dialog rendering (unreleased + released, released-only, empty, unavailable fallback), wide vs. compact `AppBar` controls, and dialog open/close state preservation.
- **Dependencies**: Zero new dependencies; builds entirely on existing `src/coffeelog/release_notes.py` and `flet>=1.2.0`.
