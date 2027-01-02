"""Origin detail view showing structured origin metadata and linked coffees."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from coffeelog.db import JournalRepository
from coffeelog.models import Coffee, Roaster
from coffeelog.views._widgets import confirm_dialog, responsive_body, show_snack
from coffeelog.views.metadata_dialogs import open_origin_dialog


def _build_linked_coffee_card(
    coffee: Coffee,
    tasting_count: int,
    roasters_by_id: dict[str, Roaster],
    on_open_coffee: Callable[[str], None],
) -> ft.Card:
    roaster_name = (
        roasters_by_id[coffee.roaster_id].name
        if coffee.roaster_id and coffee.roaster_id in roasters_by_id
        else None
    )
    subtitle_parts = [p for p in (roaster_name, coffee.process, coffee.roast_level) if p]
    count_label = "1 tasting" if tasting_count == 1 else f"{tasting_count} tastings"
    return ft.Card(
        content=ft.Container(
            padding=ft.Padding.all(14),
            ink=True,
            border_radius=ft.BorderRadius.all(12),
            on_click=lambda _: on_open_coffee(coffee.id),
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Row(
                        spacing=12,
                        expand=True,
                        controls=[
                            ft.Icon(ft.Icons.COFFEE, color=ft.Colors.PRIMARY),
                            ft.Column(
                                spacing=2,
                                expand=True,
                                controls=[
                                    ft.Text(coffee.name, size=15, weight=ft.FontWeight.W_600),
                                    ft.Text(
                                        " · ".join(subtitle_parts)
                                        if subtitle_parts
                                        else "No details added yet",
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


def build_origin_detail_view(
    page: ft.Page,
    db: JournalRepository,
    origin_id: str,
    *,
    on_back: Callable[[], None],
    on_refresh: Callable[[], None],
    on_open_coffee: Callable[[str], None],
) -> ft.View:
    """Build the origin detail view showing structured metadata and linked coffees."""
    origin = db.get_origin(origin_id)
    if origin is None:
        return ft.View(
            route=f"/origins/{origin_id}",
            appbar=ft.AppBar(title=ft.Text("Origin not found")),
            controls=[
                responsive_body(
                    ft.Column(
                        spacing=12,
                        controls=[
                            ft.Text("This origin no longer exists."),
                            ft.OutlinedButton(
                                content="Back to journal", on_click=lambda _: on_back()
                            ),
                        ],
                    )
                )
            ],
        )

    linked_coffees = db.list_coffees_for_origin(origin.id)
    roasters_by_id = {roaster.id: roaster for roaster in db.list_roasters()}

    async def handle_delete() -> None:
        db.delete_origin(origin.id)
        try:
            await db.persist()
        except OSError as exc:
            show_snack(page, str(exc), is_error=True)
            return
        show_snack(page, f"Deleted {origin.display_label}")
        on_back()

    def confirm_delete(_: object = None) -> None:
        coffee_word = "coffee" if len(linked_coffees) == 1 else "coffees"
        if linked_coffees:
            msg = (
                f"Remove '{origin.display_label}'? It will be unlinked from "
                f"{len(linked_coffees)} {coffee_word}; coffees, remaining blend origins, "
                "and tasting entries will remain intact."
            )
        else:
            msg = f"Remove '{origin.display_label}'?"
        confirm_dialog(
            page,
            title="Delete origin?",
            message=msg,
            on_confirm=handle_delete,
        )

    meta_rows: list[ft.Control] = []
    for label, value in (
        ("Country", origin.country),
        ("Region", origin.region),
        ("Producer / Farm", origin.producer),
        ("Altitude", origin.altitude),
        ("Notes", origin.notes),
    ):
        if value:
            meta_rows.append(
                ft.Row(
                    vertical_alignment=ft.CrossAxisAlignment.START,
                    controls=[
                        ft.Container(
                            width=116,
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
                spacing=8,
                controls=[
                    ft.Row(
                        spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Icon(ft.Icons.PUBLIC, color=ft.Colors.PRIMARY, size=24),
                            ft.Text(origin.display_label, size=20, weight=ft.FontWeight.BOLD),
                        ],
                    ),
                    *meta_rows,
                ],
            ),
        )
    )

    body_controls: list[ft.Control] = [
        metadata_card,
        ft.Text(f"Coffees ({len(linked_coffees)})", size=16, weight=ft.FontWeight.W_600),
    ]
    if linked_coffees:
        body_controls.extend(
            _build_linked_coffee_card(coffee, count, roasters_by_id, on_open_coffee)
            for coffee, count in linked_coffees
        )
    else:
        body_controls.append(
            ft.Container(
                padding=ft.Padding.symmetric(vertical=24),
                content=ft.Text(
                    "No coffees linked to this origin yet.",
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
            )
        )

    return ft.View(
        route=f"/origins/{origin.id}",
        scroll=ft.ScrollMode.AUTO,
        appbar=ft.AppBar(
            title=ft.Text(origin.display_label),
            actions=[
                ft.IconButton(
                    icon=ft.Icons.EDIT,
                    tooltip="Edit origin",
                    on_click=lambda _: open_origin_dialog(
                        page,
                        db,
                        existing=origin,
                        on_saved=lambda _: on_refresh(),
                    ),
                ),
                ft.IconButton(
                    icon=ft.Icons.DELETE_OUTLINE,
                    tooltip="Delete origin",
                    on_click=confirm_delete,
                ),
            ],
        ),
        controls=[responsive_body(ft.Column(spacing=12, controls=body_controls))],
    )
