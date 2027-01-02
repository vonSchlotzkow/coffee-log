# Design

## Context

See [proposal.md](proposal.md) for motivation and scope, and [specs/release-notes/spec.md](specs/release-notes/spec.md) for behavioral requirements.

Current state in CoffeeLog:
- Build-time generation of `src/coffeelog/_version.py` (`hatch-vcs`) and `src/coffeelog/resources/release_notes.json` (`reno-structured-output`) is already configured in `pyproject.toml`, `noxfile.py`, and `.github/workflows/pages.yml`.
- Runtime version resolution (`app_version()`) and stdlib-only Reno JSON parsing/normalization (`load_release_notes()`, `ReleaseNotes`, `ReleaseEntry`, `NoteCategory`, `UNAVAILABLE_NOTES_MESSAGE`) are already implemented in `src/coffeelog/release_notes.py`.
- `src/coffeelog/main.py` sets `page.title = "CoffeeLog"` and renders `build_journal_view(...)` on route `/` with an `ft.AppBar(title=ft.Text("CoffeeLog"), center_title=False)` that currently has no `actions`.
- Dialogs across CoffeeLog use Flet 1.2's `page.show_dialog(dialog)` and `page.pop_dialog()` (as in `src/coffeelog/views/_widgets.py` and `src/coffeelog/views/coffee_detail_view.py`).

Reference UX: `vonSchlotzkow/wordle-guru`'s `build_release_notes_dialog` and responsive header controls in `src/wordle_guru/gui/main.py`.

## Goals / Non-Goals

**Goals:**
- Surface app version, subtle `in-work` status, and a scrollable release-notes dialog in CoffeeLog's Flet GUI with the same structure and polish as `wordle-guru`.
- Adapt header controls cleanly between wide desktop viewports and narrow mobile viewports (including live viewport resizes) without adding vertical chrome or crowding the `AppBar`.
- Keep all UI builders pure/injectable (`version`, `release_notes`) so unit tests can exercise every state without mutating bundled files or requiring a live browser.

**Non-Goals:**
- Changing build hooks, `noxfile.py`, `.github/workflows/pages.yml`, or `src/coffeelog/release_notes.py`'s parsing contract (already complete and verified).
- Adding a separate CLI `release-notes` subcommand or Textual TUI (CoffeeLog is a Flet-only application).
- Repeating the release-notes button on every secondary detail/editor `AppBar` (those already host Edit/Delete/Save actions; placing it on the root journal `AppBar` keeps navigation predictable and uncluttered).

## Decisions

### 1. Dedicated view module `src/coffeelog/views/release_notes_dialog.py`
Extract the release-notes dialog and `AppBar` action controls into `src/coffeelog/views/release_notes_dialog.py`:
- `COMPACT_WIDTH_BREAKPOINT = 600` (pixels). Helper `is_compact_width(width: float | int | None) -> bool` returns `width is not None and width < COMPACT_WIDTH_BREAKPOINT`.
- `build_release_notes_dialog(version: str, release_notes: ReleaseNotes, on_close: Callable[[object], object]) -> ft.AlertDialog`:
  - Title row: `CoffeeLog v{version}` + amber pill `in-work` (`ft.Colors.AMBER_400`, black bold text) when `release_notes.has_unreleased`.
  - Body: selectable `Version: {version}` line, followed by:
    - `UNAVAILABLE_NOTES_MESSAGE` when `not release_notes.available`;
    - Otherwise, for each entry in `release_notes.unreleased`, a bordered amber container (`"In Work (Unreleased)"`) with category subheadings (`W_600`) and selectable `• {item}` lines;
    - For each entry in `release_notes.released`, a divider (when preceded by unreleased or an earlier release) and version heading + categories + selectable `• {item}` lines;
    - `"No release notes available."` when `available` is true but both `unreleased` and `released` are empty.
  - Scrollable `ft.Column(scroll=ft.ScrollMode.AUTO)` wrapped in an `ft.Container(width=520, height=420)` (clamping height gracefully on short viewports when viewport height is available) so long release histories remain readable on both desktop and mobile.
  - Single `"Close"` `ft.TextButton` action calling `on_close`.
- `build_release_notes_actions(version: str, release_notes: ReleaseNotes, *, is_compact: bool, on_open: Callable[[object], object]) -> list[ft.Control]`:
  - Icon: `ft.Icons.NEW_RELEASES_OUTLINED` (colored `ft.Colors.AMBER_400`) when `release_notes.has_unreleased`, else `ft.Icons.INFO_OUTLINE`.
  - Tooltip: `f"v{version} (in-work) — Release notes"` when `has_unreleased`, else `f"v{version} — Release notes"`.
  - **Compact mode (`is_compact=True`)**: returns a single `ft.IconButton(icon=icon, icon_color=..., tooltip=tooltip, on_click=on_open)` so narrow mobile app bars never overflow.
  - **Wide mode (`is_compact=False`)**: returns an optional amber `in-work` pill (`visible=has_unreleased`) plus a `ft.TextButton(content=f"v{version}", icon=icon, tooltip=tooltip, on_click=on_open)` with comfortable right padding.
- **Why**: Keeps `journal_view.py` concise and makes both the dialog and wide/compact header controls directly unit-testable in isolation.
- **Alternative considered**: Putting dialog helpers inside `_widgets.py`. Rejected to avoid bloating `_widgets.py` with release-notes formatting logic.

### 2. Integration with `journal_view.py` and `main.py`
- `build_journal_view(...)` accepts optional keyword arguments `version: str | None = None`, `release_notes: ReleaseNotes | None = None`, and `on_open_release_notes: Callable[[], None] | None = None` (defaulting cleanly so existing callers/tests stay backwards-compatible).
- When `on_open_release_notes` is provided, `AppBar.actions` is populated via `build_release_notes_actions(..., is_compact=is_compact_width(page.width), on_open=...)`.
- In `src/coffeelog/main.py`:
  - Resolve `version = app_version()` and `notes = load_release_notes()` once on startup.
  - Set `page.title = f"CoffeeLog v{version}"`.
  - Provide `open_release_notes() -> None` that calls `page.show_dialog(build_release_notes_dialog(version, notes, on_close=lambda _: page.pop_dialog()))`.
  - Attach `page.on_resize` to re-render only when `is_compact_width(page.width)` flips across the breakpoint while on the root `/` view (avoiding disrupting open editor forms or dialogs during routine window resizes).
- **Why**: Preserves form input on `/tastings/new` or `/tastings/<id>/edit` during mobile virtual-keyboard or window resizes while keeping the home `AppBar` responsive.
- **Alternative considered**: Calling `render_route()` unconditionally on every `page.on_resize`. Rejected because re-rendering the editor view on mobile keyboard open/close would wipe unsaved form fields.

### 3. Light/dark theme readability
- Unlike `wordle-guru` (which uses a fixed dark theme), CoffeeLog uses Material 3 with `color_scheme_seed="#6F4E37"` (light theme by default, or system theme).
- Use Material 3 semantic colors (`ft.Colors.ON_SURFACE_VARIANT` for metadata/fallback text, `ft.Colors.AMBER_700` / `ft.Colors.AMBER_800` for high-contrast amber heading/border in light mode, and `ft.Colors.AMBER_400` pill with `ft.Colors.BLACK` text) so all text and badges maintain strong contrast in both light and dark modes.

## Risks / Trade-offs

- **Long dev VCS version strings in wide `AppBar`** (e.g., `v0.0.post1.dev4+g2efba6802`) → Could feel wide on medium viewports around 600 px. Mitigation: use `COMPACT_WIDTH_BREAKPOINT = 600` (so phones and narrow panes automatically switch to the compact icon button) and format compact tooltip with the full version while keeping the `AppBar` title concise (`CoffeeLog`).
- **Uncommitted Reno notes during local development** → `reno` reads committed git history, so newly created YAML notes appear in `release_notes.json` after committing and rebuilding (`uv build` / `nox -s build_web`). Mitigation: document this in `README.md` and pass synthetic `ReleaseNotes` objects in unit tests.
