"""Detail view for a single reusable Preparation setup."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from coffeelog.db import JournalRepository
from coffeelog.models import TastingWithCoffee
from coffeelog.storage import PhotoStorage
from coffeelog.views._widgets import (
    confirm_dialog,
    format_brew_serving_summary,
    format_tasted_at,
    preparation_icon_avatar,
    rating_stars,
    responsive_body,
    show_snack,
)
from coffeelog.views.preparation_dialogs import open_preparation_dialog


def _build_linked_tasting_card(
    item: TastingWithCoffee,
    on_open_tasting: Callable[[str], None],
) -> ft.Card:
    tasting = item.tasting
    serving_summary = format_brew_serving_summary(
        tasting.brew_method,
        tasting.serving_style,
        tasting.temperature,
        tasting.milk,
    )
    subtitle_parts = [
        p
        for p in (
            item.coffee_roaster,
            serving_summary,
            tasting.place_label,
            format_tasted_at(tasting.tasted_at),
        )
        if p
    ]
    return ft.Card(
        content=ft.Container(
            padding=ft.Padding.all(14),
            ink=True,
            border_radius=ft.BorderRadius.all(12),
            on_click=lambda _: on_open_tasting(tasting.id),
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Column(
                        spacing=2,
                        expand=True,
                        controls=[
                            ft.Text(item.coffee_name, size=15, weight=ft.FontWeight.W_600),
                            ft.Text(
                                " · ".join(subtitle_parts),
                                size=12,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                            ),
                        ],
                    ),
                    rating_stars(tasting.rating, size=15),
                ],
            ),
        )
    )


def build_preparation_detail_view(
    page: ft.Page,
    db: JournalRepository,
    storage: PhotoStorage,
    file_picker: ft.FilePicker,
    preparation_id: str,
    *,
    on_back: Callable[[], None],
    on_refresh: Callable[[], None],
    on_open_tasting: Callable[[str], None],
) -> ft.View:
    """Build the preparation detail view showing icon, setup details, and linked tastings."""
    prep = db.get_preparation(preparation_id)
    if prep is None:
        return ft.View(
            route=f"/preparations/{preparation_id}",
            appbar=ft.AppBar(title=ft.Text("Setup not found")),
            controls=[
                responsive_body(
                    ft.Column(
                        spacing=12,
                        controls=[
                            ft.Text("This preparation setup no longer exists."),
                            ft.OutlinedButton(
                                content="Back to setups", on_click=lambda _: on_back()
                            ),
                        ],
                    )
                )
            ],
        )

    linked_tastings = db.list_tastings_for_preparation(prep.id)

    async def handle_delete() -> None:
        removed_icon = db.delete_preparation(prep.id)
        try:
            await db.persist()
        except OSError as exc:
            show_snack(page, str(exc), is_error=True)
            return
        if removed_icon:
            storage.delete_photo(removed_icon)
            await storage.remove_persisted_photos([removed_icon])
        show_snack(page, f"Deleted {prep.name}")
        on_back()

    def confirm_delete(_: object = None) -> None:
        tasting_word = "tasting" if len(linked_tastings) == 1 else "tastings"
        if linked_tastings:
            msg = (
                f"Remove '{prep.name}' and any custom icon? Its {len(linked_tastings)} linked "
                f"{tasting_word} will remain intact with their recorded brew methods preserved."
            )
        else:
            msg = f"Remove '{prep.name}' and any custom icon?"
        confirm_dialog(
            page,
            title="Delete preparation setup?",
            message=msg,
            on_confirm=handle_delete,
        )

    meta_rows: list[ft.Control] = []
    for label, value in (
        ("Brew method", prep.brew_method),
        ("Equipment", prep.equipment),
        ("Grinder", prep.grinder),
        ("Notes", prep.notes),
    ):
        if value:
            meta_rows.append(
                ft.Row(
                    vertical_alignment=ft.CrossAxisAlignment.START,
                    controls=[
                        ft.Container(
                            width=96,
                            content=ft.Text(label, size=13, color=ft.Colors.ON_SURFACE_VARIANT),
                        ),
                        ft.Text(value, size=13, expand=True),
                    ],
                )
            )

    metadata_card = ft.Card(
        content=ft.Container(
            padding=ft.Padding.all(16),
            content=ft.Column(
                spacing=12,
                controls=[
                    ft.Row(
                        spacing=14,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            preparation_icon_avatar(
                                storage, prep.icon_key, prep.icon_rel_path, size=60
                            ),
                            ft.Column(
                                spacing=2,
                                expand=True,
                                controls=[
                                    ft.Text(prep.name, size=20, weight=ft.FontWeight.BOLD),
                                    ft.Text(
                                        prep.brew_method,
                                        size=13,
                                        color=ft.Colors.ON_SURFACE_VARIANT,
                                    ),
                                ],
                            ),
                        ],
                    ),
                    *meta_rows,
                ],
            ),
        )
    )

    body_controls: list[ft.Control] = [
        metadata_card,
        ft.Text(f"Tastings ({len(linked_tastings)})", size=16, weight=ft.FontWeight.W_600),
    ]
    if linked_tastings:
        body_controls.extend(
            _build_linked_tasting_card(item, on_open_tasting) for item in linked_tastings
        )
    else:
        body_controls.append(
            ft.Container(
                padding=ft.Padding.symmetric(vertical=24),
                content=ft.Text(
                    "No tastings logged with this preparation setup yet.",
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
            )
        )

    return ft.View(
        route=f"/preparations/{prep.id}",
        scroll=ft.ScrollMode.AUTO,
        appbar=ft.AppBar(
            title=ft.Text(prep.name),
            actions=[
                ft.IconButton(
                    icon=ft.Icons.EDIT,
                    tooltip="Edit setup",
                    on_click=lambda _: open_preparation_dialog(
                        page,
                        db,
                        storage,
                        file_picker,
                        existing=prep,
                        on_saved=lambda _: on_refresh(),
                    ),
                ),
                ft.IconButton(
                    icon=ft.Icons.DELETE_OUTLINE,
                    tooltip="Delete setup",
                    on_click=confirm_delete,
                ),
            ],
        ),
        controls=[responsive_body(ft.Column(spacing=12, controls=body_controls))],
    )
