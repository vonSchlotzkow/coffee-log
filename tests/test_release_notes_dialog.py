from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import flet as ft

from coffeelog.release_notes import (
    UNAVAILABLE_NOTES_MESSAGE,
    NoteCategory,
    ReleaseEntry,
    ReleaseNotes,
)
from coffeelog.views.release_notes_dialog import (
    COMPACT_WIDTH_BREAKPOINT,
    EMPTY_NOTES_MESSAGE,
    build_release_notes_actions,
    build_release_notes_dialog,
    is_compact_width,
)


def _collect_texts(control: ft.BaseControl | None) -> list[str]:
    texts: list[str] = []
    if control is None:
        return texts
    if isinstance(control, ft.Text) and control.value is not None:
        texts.append(str(control.value))
    for attr in ("title", "content", "controls", "actions"):
        child = getattr(control, attr, None)
        if isinstance(child, list):
            for item in child:
                if isinstance(item, ft.BaseControl):
                    texts.extend(_collect_texts(item))
        elif isinstance(child, ft.BaseControl):
            texts.extend(_collect_texts(child))
    return texts


def _collect_types(control: ft.BaseControl | None) -> list[ft.BaseControl]:
    found: list[ft.BaseControl] = []
    if control is None:
        return found
    found.append(control)
    for attr in ("title", "content", "controls", "actions"):
        child = getattr(control, attr, None)
        if isinstance(child, list):
            for item in child:
                if isinstance(item, ft.BaseControl):
                    found.extend(_collect_types(item))
        elif isinstance(child, ft.BaseControl):
            found.extend(_collect_types(child))
    return found


def _invoke_handler(handler: Any) -> Any:
    assert callable(handler)
    return handler(MagicMock())


def _sample_unreleased_and_released() -> ReleaseNotes:
    return ReleaseNotes(
        available=True,
        unreleased=(
            ReleaseEntry(
                version="unreleased",
                released=False,
                categories=(
                    NoteCategory(
                        key="features",
                        label="New Features",
                        items=("Added in-app release notes dialog.",),
                    ),
                ),
            ),
        ),
        released=(
            ReleaseEntry(
                version="0.2.0",
                released=True,
                categories=(
                    NoteCategory(
                        key="fixes",
                        label="Bug Fixes",
                        items=("Fixed photo reload in browser storage.",),
                    ),
                ),
            ),
            ReleaseEntry(
                version="0.1.0",
                released=True,
                categories=(
                    NoteCategory(
                        key="features",
                        label="New Features",
                        items=("Initial coffee tasting journal.",),
                    ),
                ),
            ),
        ),
    )


def test_is_compact_width_breakpoint() -> None:
    assert is_compact_width(None) is False
    assert is_compact_width(COMPACT_WIDTH_BREAKPOINT - 1) is True
    assert is_compact_width(375) is True
    assert is_compact_width(COMPACT_WIDTH_BREAKPOINT) is False
    assert is_compact_width(1280) is False


def test_build_release_notes_actions_wide_with_and_without_unreleased() -> None:
    opened: list[object] = []
    notes_in_work = _sample_unreleased_and_released()
    wide_in_work = build_release_notes_actions(
        "0.2.1.dev3",
        notes_in_work,
        is_compact=False,
        on_open=opened.append,
    )
    assert len(wide_in_work) == 2
    assert isinstance(wide_in_work[0], ft.Container)
    assert _collect_texts(wide_in_work[0]) == ["in-work"]
    assert isinstance(wide_in_work[1], ft.TextButton)
    assert wide_in_work[1].content == "v0.2.1.dev3"
    assert wide_in_work[1].icon == ft.Icons.NEW_RELEASES_OUTLINED
    assert "in-work" in str(wide_in_work[1].tooltip)
    _invoke_handler(wide_in_work[1].on_click)
    assert len(opened) == 1

    notes_released_only = ReleaseNotes(
        available=True,
        released=notes_in_work.released,
    )
    wide_released = build_release_notes_actions(
        "0.2.0",
        notes_released_only,
        is_compact=False,
        on_open=opened.append,
    )
    assert len(wide_released) == 1
    assert isinstance(wide_released[0], ft.TextButton)
    assert wide_released[0].content == "v0.2.0"
    assert wide_released[0].icon == ft.Icons.INFO_OUTLINE
    assert wide_released[0].tooltip == "v0.2.0 — Release notes"


def test_build_release_notes_actions_compact_with_and_without_unreleased() -> None:
    opened: list[object] = []
    notes_in_work = _sample_unreleased_and_released()
    compact_in_work = build_release_notes_actions(
        "0.2.1.dev3",
        notes_in_work,
        is_compact=True,
        on_open=opened.append,
    )
    assert len(compact_in_work) == 1
    btn = compact_in_work[0]
    assert isinstance(btn, ft.IconButton)
    assert btn.icon == ft.Icons.NEW_RELEASES_OUTLINED
    assert btn.icon_color == ft.Colors.AMBER_400
    assert "v0.2.1.dev3" in str(btn.tooltip)
    assert "in-work" in str(btn.tooltip)
    _invoke_handler(btn.on_click)
    assert len(opened) == 1

    notes_released_only = ReleaseNotes(available=True, released=notes_in_work.released)
    compact_released = build_release_notes_actions(
        "0.2.0",
        notes_released_only,
        is_compact=True,
        on_open=opened.append,
    )
    assert len(compact_released) == 1
    btn_rel = compact_released[0]
    assert isinstance(btn_rel, ft.IconButton)
    assert btn_rel.icon == ft.Icons.INFO_OUTLINE
    assert btn_rel.icon_color is None
    assert btn_rel.tooltip == "v0.2.0 — Release notes"


def test_dialog_renders_unreleased_and_released_sections_and_invokes_close() -> None:
    closed: list[object] = []
    dialog = build_release_notes_dialog(
        "0.2.1.dev3",
        _sample_unreleased_and_released(),
        on_close=closed.append,
        viewport_height=500,
    )
    assert isinstance(dialog, ft.AlertDialog)
    assert isinstance(dialog.content, ft.Container)
    assert dialog.content.height == 300.0
    assert isinstance(dialog.content.content, ft.Column)
    assert dialog.content.content.scroll == ft.ScrollMode.AUTO

    texts = _collect_texts(dialog)
    assert "CoffeeLog v0.2.1.dev3" in texts
    assert "in-work" in texts
    assert "Version: 0.2.1.dev3" in texts
    assert "In Work (Unreleased)" in texts
    assert "• Added in-app release notes dialog." in texts
    assert "Version 0.2.0" in texts
    assert "• Fixed photo reload in browser storage." in texts
    assert "Version 0.1.0" in texts
    assert "• Initial coffee tasting journal." in texts
    assert texts.index("Version 0.2.0") < texts.index("Version 0.1.0")

    dividers = [c for c in _collect_types(dialog.content) if isinstance(c, ft.Divider)]
    assert len(dividers) == 2

    assert len(dialog.actions) == 1
    close_btn = dialog.actions[0]
    assert isinstance(close_btn, ft.TextButton)
    assert close_btn.content == "Close"
    _invoke_handler(close_btn.on_click)
    assert len(closed) == 1


def test_dialog_renders_released_only_without_in_work_pill() -> None:
    notes = ReleaseNotes(
        available=True,
        released=_sample_unreleased_and_released().released,
    )
    dialog = build_release_notes_dialog("0.2.0", notes, on_close=lambda _: None)
    texts = _collect_texts(dialog)
    assert "CoffeeLog v0.2.0" in texts
    assert "in-work" not in texts
    assert "In Work (Unreleased)" not in texts
    assert "Version 0.2.0" in texts
    assert "Version 0.1.0" in texts

    dividers = [c for c in _collect_types(dialog.content) if isinstance(c, ft.Divider)]
    assert len(dividers) == 1


def test_dialog_renders_empty_and_unavailable_fallbacks() -> None:
    empty_dialog = build_release_notes_dialog(
        "0.1.0",
        ReleaseNotes(available=True),
        on_close=lambda _: None,
    )
    empty_texts = _collect_texts(empty_dialog)
    assert "Version: 0.1.0" in empty_texts
    assert EMPTY_NOTES_MESSAGE in empty_texts
    assert UNAVAILABLE_NOTES_MESSAGE not in empty_texts

    unavailable_dialog = build_release_notes_dialog(
        "dev",
        ReleaseNotes(available=False),
        on_close=lambda _: None,
    )
    unavailable_texts = _collect_texts(unavailable_dialog)
    assert "CoffeeLog vdev" in unavailable_texts
    assert "Version: dev" in unavailable_texts
    assert UNAVAILABLE_NOTES_MESSAGE in unavailable_texts
