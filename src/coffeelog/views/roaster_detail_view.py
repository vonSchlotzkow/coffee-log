"""Roaster detail view showing metadata, logo, and linked coffees."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from coffeelog.db import JournalRepository
from coffeelog.models import Coffee, Origin
from coffeelog.storage import PhotoStorage
from coffeelog.views._widgets import (
    confirm_dialog,
    responsive_body,
    roaster_logo_avatar,
    show_snack,
)
from coffeelog.views.metadata_dialogs import open_roaster_dialog


def _build_linked_coffee_card(
    coffee: Coffee,
    tasting_count: int,
    origins_by_id: dict[str, Origin],
    on_open_coffee: Callable[[str], None],
) -> ft.Card:
    origin_text = ", ".join(
        origins_by_id[oid].display_label for oid in coffee.origin_ids if oid in origins_by_id
    )
    subtitle_parts = [p for p in (origin_text, coffee.process, coffee.roast_level) if p]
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


def build_roaster_detail_view(
    page: ft.Page,
    db: JournalRepository,
    storage: PhotoStorage,
    file_picker: ft.FilePicker,
    roaster_id: str,
    *,
    on_back: Callable[[], None],
    on_refresh: Callable[[], None],
    on_open_coffee: Callable[[str], None],
) -> ft.View:
    """Build the roaster detail view showing metadata, logo, and linked coffees."""
    roaster = db.get_roaster(roaster_id)
    if roaster is None:
        return ft.View(
            route=f"/roasters/{roaster_id}",
            appbar=ft.AppBar(title=ft.Text("Roaster not found")),
            controls=[
                responsive_body(
                    ft.Column(
                        spacing=12,
                        controls=[
                            ft.Text("This roaster no longer exists."),
                            ft.OutlinedButton(
                                content="Back to journal", on_click=lambda _: on_back()
                            ),
                        ],
                    )
                )
            ],
        )

    linked_coffees = db.list_coffees_for_roaster(roaster.id)
    origins_by_id = {origin.id: origin for origin in db.list_origins()}

    async def handle_delete() -> None:
        removed_logo = db.delete_roaster(roaster.id)
        try:
            await db.persist()
        except OSError as exc:
            show_snack(page, str(exc), is_error=True)
            return
        if removed_logo:
            storage.delete_photo(removed_logo)
            await storage.remove_persisted_photos([removed_logo])
        show_snack(page, f"Deleted {roaster.name}")
        on_back()

    def confirm_delete(_: object = None) -> None:
        coffee_word = "coffee" if len(linked_coffees) == 1 else "coffees"
        if linked_coffees:
            msg = (
                f"Remove '{roaster.name}' and its logo? Its {len(linked_coffees)} linked "
                f"{coffee_word} and all tasting entries will remain intact with no roaster linked."
            )
        else:
            msg = f"Remove '{roaster.name}' and any stored logo?"
        confirm_dialog(
            page,
            title="Delete roaster?",
            message=msg,
            on_confirm=handle_delete,
        )

    meta_rows: list[ft.Control] = []
    for label, value in (
        ("Location", roaster.location),
        ("Website", roaster.website),
        ("Notes", roaster.notes),
    ):
        if value:
            meta_rows.append(
                ft.Row(
                    vertical_alignment=ft.CrossAxisAlignment.START,
                    controls=[
                        ft.Container(
                            width=88,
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
                            roaster_logo_avatar(storage, roaster.logo_rel_path, size=64),
                            ft.Column(
                                spacing=2,
                                expand=True,
                                controls=[
                                    ft.Text(roaster.name, size=20, weight=ft.FontWeight.BOLD),
                                    *(
                                        [
                                            ft.Text(
                                                roaster.location,
                                                size=13,
                                                color=ft.Colors.ON_SURFACE_VARIANT,
                                            )
                                        ]
                                        if roaster.location
                                        else []
                                    ),
                                ],
                            ),
                        ],
                    ),
                    *(
                        meta_rows
                        if meta_rows
                        else [
                            ft.Text(
                                "No additional roaster details added yet.",
                                size=13,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                            )
                        ]
                    ),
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
            _build_linked_coffee_card(coffee, count, origins_by_id, on_open_coffee)
            for coffee, count in linked_coffees
        )
    else:
        body_controls.append(
            ft.Container(
                padding=ft.Padding.symmetric(vertical=24),
                content=ft.Text(
                    "No coffees linked to this roaster yet.",
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
            )
        )

    return ft.View(
        route=f"/roasters/{roaster.id}",
        scroll=ft.ScrollMode.AUTO,
        appbar=ft.AppBar(
            title=ft.Text(roaster.name),
            actions=[
                ft.IconButton(
                    icon=ft.Icons.EDIT,
                    tooltip="Edit roaster",
                    on_click=lambda _: open_roaster_dialog(
                        page,
                        db,
                        storage,
                        file_picker,
                        existing=roaster,
                        on_saved=lambda _: on_refresh(),
                    ),
                ),
                ft.IconButton(
                    icon=ft.Icons.DELETE_OUTLINE,
                    tooltip="Delete roaster",
                    on_click=confirm_delete,
                ),
            ],
        ),
        controls=[responsive_body(ft.Column(spacing=12, controls=body_controls))],
    )
