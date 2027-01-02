"""List view for reusable Preparation setups."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from coffeelog.db import JournalRepository
from coffeelog.models import Preparation
from coffeelog.storage import PhotoStorage
from coffeelog.views._widgets import preparation_icon_avatar, responsive_body
from coffeelog.views.preparation_dialogs import open_preparation_dialog


def _build_preparation_card(
    prep: Preparation,
    tasting_count: int,
    storage: PhotoStorage,
    on_open_preparation: Callable[[str], None],
) -> ft.Card:
    subtitle_parts = [p for p in (prep.brew_method, prep.equipment, prep.grinder) if p]
    count_label = "1 tasting" if tasting_count == 1 else f"{tasting_count} tastings"
    return ft.Card(
        content=ft.Container(
            padding=ft.Padding.all(14),
            ink=True,
            border_radius=ft.BorderRadius.all(12),
            on_click=lambda _: on_open_preparation(prep.id),
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Row(
                        spacing=12,
                        expand=True,
                        controls=[
                            preparation_icon_avatar(
                                storage, prep.icon_key, prep.icon_rel_path, size=40
                            ),
                            ft.Column(
                                spacing=2,
                                expand=True,
                                controls=[
                                    ft.Text(prep.name, size=16, weight=ft.FontWeight.W_600),
                                    ft.Text(
                                        " · ".join(subtitle_parts),
                                        size=12,
                                        color=ft.Colors.ON_SURFACE_VARIANT,
                                    ),
                                ],
                            ),
                        ],
                    ),
                    ft.Text(count_label, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                ],
            ),
        )
    )


def build_preparations_view(
    page: ft.Page,
    db: JournalRepository,
    storage: PhotoStorage,
    file_picker: ft.FilePicker,
    *,
    on_back: Callable[[], None],
    on_refresh: Callable[[], None],
    on_open_preparation: Callable[[str], None],
) -> ft.View:
    """Build the Preparation Setups library view."""
    preparations = db.list_preparations_with_counts()

    def handle_add(_: object = None) -> None:
        open_preparation_dialog(
            page,
            db,
            storage,
            file_picker,
            on_saved=lambda _: on_refresh(),
        )

    body_controls: list[ft.Control] = []
    if preparations:
        body_controls.extend(
            _build_preparation_card(prep, count, storage, on_open_preparation)
            for prep, count in preparations
        )
    else:
        body_controls.append(
            ft.Container(
                padding=ft.Padding.symmetric(vertical=48, horizontal=24),
                alignment=ft.Alignment.CENTER,
                content=ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=12,
                    controls=[
                        ft.Icon(
                            ft.Icons.COFFEE_MAKER_OUTLINED,
                            size=56,
                            color=ft.Colors.OUTLINE_VARIANT,
                        ),
                        ft.Text(
                            "No preparation setups saved yet", size=18, weight=ft.FontWeight.W_600
                        ),
                        ft.Text(
                            "Save home brewing setups with brew method, equipment, grinder, and icon to reuse across tastings.",
                            size=14,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                            text_align=ft.TextAlign.CENTER,
                        ),
                        ft.FilledButton(
                            content="Add first setup",
                            icon=ft.Icons.ADD,
                            on_click=handle_add,
                        ),
                    ],
                ),
            )
        )

    return ft.View(
        route="/preparations",
        scroll=ft.ScrollMode.AUTO,
        appbar=ft.AppBar(
            title=ft.Text("Preparation Setups"),
            leading=ft.IconButton(
                icon=ft.Icons.ARROW_BACK,
                tooltip="Back to journal",
                on_click=lambda _: on_back(),
            ),
        ),
        floating_action_button=ft.FloatingActionButton(
            content="Add setup",
            icon=ft.Icons.ADD,
            on_click=handle_add,
        ),
        controls=[responsive_body(ft.Column(spacing=10, controls=body_controls))],
    )
