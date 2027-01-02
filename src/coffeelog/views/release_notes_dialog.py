"""Scrollable release-notes dialog and responsive AppBar controls."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from coffeelog.release_notes import (
    UNAVAILABLE_NOTES_MESSAGE,
    ReleaseEntry,
    ReleaseNotes,
)

COMPACT_WIDTH_BREAKPOINT = 600
EMPTY_NOTES_MESSAGE = "No release notes available."
_DEFAULT_DIALOG_WIDTH = 520.0
_DEFAULT_DIALOG_HEIGHT = 420.0
_MIN_DIALOG_HEIGHT = 200.0


def is_compact_width(width: float | int | None) -> bool:
    """Return whether the viewport width should use compact AppBar controls."""
    if not isinstance(width, (int, float)) or isinstance(width, bool):
        return False
    return float(width) < COMPACT_WIDTH_BREAKPOINT


def _build_in_work_pill(on_click: Callable[[object], object] | None = None) -> ft.Container:
    return ft.Container(
        content=ft.Text(
            value="in-work",
            size=11,
            weight=ft.FontWeight.BOLD,
            color=ft.Colors.BLACK,
        ),
        bgcolor=ft.Colors.AMBER_400,
        border_radius=ft.BorderRadius.all(10),
        padding=ft.Padding.symmetric(horizontal=8, vertical=2),
        tooltip="Includes unreleased in-work changes",
        on_click=on_click,
    )


def _build_category_controls(entry: ReleaseEntry) -> list[ft.Control]:
    controls: list[ft.Control] = []
    for category in entry.categories:
        controls.append(
            ft.Text(
                category.label,
                size=13,
                weight=ft.FontWeight.W_600,
            )
        )
        for item in category.items:
            controls.append(
                ft.Text(
                    f"• {item}",
                    size=13,
                    selectable=True,
                )
            )
    return controls


def _dialog_height(viewport_height: float | int | None) -> float:
    if viewport_height is None or isinstance(viewport_height, bool):
        return _DEFAULT_DIALOG_HEIGHT
    return min(_DEFAULT_DIALOG_HEIGHT, max(_MIN_DIALOG_HEIGHT, float(viewport_height) * 0.6))


def build_release_notes_dialog(
    version: str,
    release_notes: ReleaseNotes,
    on_close: Callable[[object], object],
    *,
    viewport_height: float | int | None = None,
) -> ft.AlertDialog:
    """Build a scrollable AlertDialog displaying version, in-work, and release history."""
    title_controls: list[ft.Control] = [
        ft.Text(
            f"CoffeeLog v{version}",
            size=18,
            weight=ft.FontWeight.BOLD,
        )
    ]
    if release_notes.has_unreleased:
        title_controls.append(_build_in_work_pill())

    body_controls: list[ft.Control] = [
        ft.Text(
            f"Version: {version}",
            size=12,
            color=ft.Colors.ON_SURFACE_VARIANT,
            selectable=True,
        ),
    ]

    if not release_notes.available:
        body_controls.append(
            ft.Text(
                UNAVAILABLE_NOTES_MESSAGE,
                size=13,
                color=ft.Colors.ON_SURFACE_VARIANT,
            )
        )
    else:
        has_sections = False
        for entry in release_notes.unreleased:
            has_sections = True
            unreleased_heading = "In Work (Unreleased)"
            if entry.version and entry.version.lower() not in {"unreleased", "in-work"}:
                unreleased_heading = f"In Work (Unreleased) — {entry.version}"
            section_controls: list[ft.Control] = [
                ft.Text(
                    unreleased_heading,
                    size=14,
                    weight=ft.FontWeight.BOLD,
                    color=ft.Colors.AMBER_700,
                ),
                *_build_category_controls(entry),
            ]
            body_controls.append(
                ft.Container(
                    padding=ft.Padding.all(12),
                    border_radius=ft.BorderRadius.all(10),
                    border=ft.Border.all(1, ft.Colors.AMBER_700),
                    bgcolor=ft.Colors.with_opacity(0.12, ft.Colors.AMBER_400),
                    content=ft.Column(spacing=6, controls=section_controls),
                )
            )

        for entry in release_notes.released:
            if has_sections:
                body_controls.append(ft.Divider(height=16))
            has_sections = True
            body_controls.append(
                ft.Text(
                    f"Version {entry.version}",
                    size=15,
                    weight=ft.FontWeight.BOLD,
                )
            )
            body_controls.extend(_build_category_controls(entry))

        if not has_sections:
            body_controls.append(
                ft.Text(
                    EMPTY_NOTES_MESSAGE,
                    size=13,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                )
            )

    content = ft.Container(
        width=_DEFAULT_DIALOG_WIDTH,
        height=_dialog_height(viewport_height),
        content=ft.Column(
            spacing=8,
            scroll=ft.ScrollMode.AUTO,
            controls=body_controls,
        ),
    )

    return ft.AlertDialog(
        modal=False,
        title=ft.Row(
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            wrap=True,
            controls=title_controls,
        ),
        content=content,
        actions=[
            ft.TextButton(content="Close", on_click=on_close),
        ],
    )


def build_release_notes_actions(
    version: str,
    release_notes: ReleaseNotes,
    *,
    is_compact: bool,
    on_open: Callable[[object], object],
) -> list[ft.Control]:
    """Build responsive AppBar action controls for opening release notes."""
    has_unreleased = release_notes.has_unreleased
    icon = ft.Icons.NEW_RELEASES_OUTLINED if has_unreleased else ft.Icons.INFO_OUTLINE
    tooltip = (
        f"v{version} (in-work) — Release notes"
        if has_unreleased
        else f"v{version} — Release notes"
    )

    if is_compact:
        return [
            ft.IconButton(
                icon=icon,
                icon_color=ft.Colors.AMBER_400 if has_unreleased else None,
                tooltip=tooltip,
                on_click=on_open,
            )
        ]

    actions: list[ft.Control] = []
    if has_unreleased:
        actions.append(_build_in_work_pill(on_click=on_open))
    actions.append(
        ft.TextButton(
            content=f"v{version}",
            icon=icon,
            tooltip=tooltip,
            on_click=on_open,
        )
    )
    return actions
