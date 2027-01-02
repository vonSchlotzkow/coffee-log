"""Read-only detail view for a single tasting entry."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from coffeelog.db import JournalRepository
from coffeelog.models import Origin
from coffeelog.storage import PhotoStorage
from coffeelog.views._widgets import (
    confirm_dialog,
    context_display_label,
    context_icon,
    flavour_badges,
    format_brew_serving_summary,
    format_tasted_at,
    origin_badges,
    preparation_icon_avatar,
    rating_stars,
    responsive_body,
    roaster_logo_avatar,
    show_snack,
)


def build_tasting_detail_view(
    page: ft.Page,
    db: JournalRepository,
    storage: PhotoStorage,
    tasting_id: str,
    *,
    on_back: Callable[[], None],
    on_open_coffee: Callable[[str], None],
    on_edit: Callable[[str], None],
    on_open_roaster: Callable[[str], None] | None = None,
    on_open_origin: Callable[[str], None] | None = None,
    on_open_preparation: Callable[[str], None] | None = None,
) -> ft.View:
    """Build the read-only tasting entry detail view."""
    entry = db.get_tasting(tasting_id)
    if entry is None:
        return ft.View(
            route=f"/tastings/{tasting_id}",
            appbar=ft.AppBar(title=ft.Text("Tasting not found")),
            controls=[
                responsive_body(
                    ft.Column(
                        spacing=12,
                        controls=[
                            ft.Text("This tasting entry no longer exists."),
                            ft.OutlinedButton(
                                content="Back to journal", on_click=lambda _: on_back()
                            ),
                        ],
                    )
                )
            ],
        )

    coffee = db.get_coffee(entry.coffee_id)
    coffee_name = coffee.name if coffee else "Unknown coffee"
    roaster = db.get_roaster(coffee.roaster_id) if coffee and coffee.roaster_id else None
    prep = db.get_preparation(entry.preparation_id) if entry.preparation_id else None
    origins: list[Origin] = []
    if coffee is not None:
        for oid in coffee.origin_ids:
            origin = db.get_origin(oid)
            if origin is not None:
                origins.append(origin)

    async def handle_delete() -> None:
        removed_photo = db.delete_tasting(entry.id)
        try:
            await db.persist()
        except OSError as exc:
            show_snack(page, str(exc), is_error=True)
            return
        if removed_photo:
            storage.delete_photo(removed_photo)
            await storage.remove_persisted_photos([removed_photo])
        show_snack(page, "Tasting deleted")
        on_back()

    def confirm_delete(_: object = None) -> None:
        confirm_dialog(
            page,
            title="Delete tasting?",
            message="This tasting entry and any attached photo will be permanently removed.",
            on_confirm=handle_delete,
        )

    coffee_meta_controls: list[ft.Control] = []
    if roaster is not None:
        roaster_control: ft.Control
        if on_open_roaster is not None:
            roaster_control = ft.TextButton(
                content=roaster.name,
                on_click=lambda _, rid=roaster.id: on_open_roaster(rid),
            )
        else:
            roaster_control = ft.Text(roaster.name, size=13, color=ft.Colors.ON_SURFACE_VARIANT)
        coffee_meta_controls.append(
            ft.Row(
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    roaster_logo_avatar(storage, roaster.logo_rel_path, size=28),
                    roaster_control,
                    *(
                        [
                            ft.Text(
                                f"· {roaster.location}",
                                size=12,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                            )
                        ]
                        if roaster.location
                        else []
                    ),
                ],
            )
        )
    if origins:
        coffee_meta_controls.append(origin_badges(origins, on_open_origin=on_open_origin))
    if coffee is not None and coffee.process:
        coffee_meta_controls.append(
            ft.Text(
                f"Process: {coffee.process}",
                size=12,
                color=ft.Colors.ON_SURFACE_VARIANT,
            )
        )

    serving_summary = format_brew_serving_summary(
        entry.brew_method,
        entry.serving_style,
        entry.temperature,
        entry.milk,
        preparation_name=prep.name if prep else None,
    )

    prep_detail_controls: list[ft.Control] = []
    if prep is not None:
        prep_label_ctrl: ft.Control
        if on_open_preparation is not None:
            prep_label_ctrl = ft.TextButton(
                content=prep.name,
                on_click=lambda _, pid=prep.id: on_open_preparation(pid),
            )
        else:
            prep_label_ctrl = ft.Text(prep.name, size=13, weight=ft.FontWeight.W_600)
        equip_parts = [p for p in (prep.equipment, prep.grinder) if p]
        prep_detail_controls.append(
            ft.Row(
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    preparation_icon_avatar(storage, prep.icon_key, prep.icon_rel_path, size=30),
                    ft.Column(
                        spacing=0,
                        expand=True,
                        controls=[
                            prep_label_ctrl,
                            *(
                                [
                                    ft.Text(
                                        " · ".join(equip_parts),
                                        size=12,
                                        color=ft.Colors.ON_SURFACE_VARIANT,
                                    )
                                ]
                                if equip_parts
                                else []
                            ),
                        ],
                    ),
                ],
            )
        )

    serving_rows: list[ft.Control] = []
    for label, value in (
        ("Brew method", entry.brew_method),
        ("Serving style", entry.serving_style),
        ("Temperature", entry.temperature),
        ("Milk", entry.milk),
    ):
        if value:
            serving_rows.append(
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

    body_controls: list[ft.Control] = [
        ft.Card(
            content=ft.Container(
                padding=ft.Padding.all(16),
                content=ft.Column(
                    spacing=10,
                    controls=[
                        ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.TextButton(
                                    content=coffee_name,
                                    icon=ft.Icons.COFFEE,
                                    on_click=lambda _: on_open_coffee(entry.coffee_id),
                                ),
                                rating_stars(entry.rating, size=20),
                            ],
                        ),
                        *coffee_meta_controls,
                        ft.Text(
                            format_tasted_at(entry.tasted_at),
                            size=12,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                        ft.Row(
                            spacing=6,
                            controls=[
                                ft.Icon(
                                    context_icon(entry.context_type),
                                    size=16,
                                    color=ft.Colors.PRIMARY,
                                ),
                                ft.Text(
                                    " · ".join(
                                        part
                                        for part in (
                                            context_display_label(entry.context_type),
                                            serving_summary,
                                        )
                                        if part
                                    ),
                                    size=14,
                                    weight=ft.FontWeight.W_600,
                                ),
                            ],
                        ),
                        ft.Row(
                            spacing=6,
                            controls=[
                                ft.Icon(
                                    ft.Icons.PLACE, size=16, color=ft.Colors.ON_SURFACE_VARIANT
                                ),
                                ft.Text(entry.place_label, size=14),
                            ],
                        ),
                        *prep_detail_controls,
                        *serving_rows,
                        *(
                            [
                                ft.Divider(height=1),
                                ft.Text(
                                    "Preparation notes",
                                    size=12,
                                    color=ft.Colors.ON_SURFACE_VARIANT,
                                ),
                                ft.Text(entry.prep_notes, size=14),
                            ]
                            if entry.prep_notes
                            else []
                        ),
                    ],
                ),
            )
        ),
    ]

    if entry.flavours:
        body_controls.append(
            ft.Card(
                content=ft.Container(
                    padding=ft.Padding.all(16),
                    content=ft.Column(
                        spacing=8,
                        controls=[
                            ft.Text("Flavour notes", size=14, weight=ft.FontWeight.W_600),
                            flavour_badges(entry.flavours),
                        ],
                    ),
                )
            )
        )

    if entry.impressions:
        body_controls.append(
            ft.Card(
                content=ft.Container(
                    padding=ft.Padding.all(16),
                    content=ft.Column(
                        spacing=8,
                        controls=[
                            ft.Text("Impressions", size=14, weight=ft.FontWeight.W_600),
                            ft.Text(entry.impressions, size=14),
                        ],
                    ),
                )
            )
        )

    if entry.photo_rel_path:
        photo_src: bytes | str | None = storage.read_photo_bytes(entry.photo_rel_path)
        if photo_src is None:
            photo_path = storage.resolve_photo_path(entry.photo_rel_path)
            if photo_path is not None and photo_path.is_file():
                photo_src = str(photo_path)
        if photo_src is not None:
            photo_content: ft.Control = ft.Image(
                src=photo_src,
                fit=ft.BoxFit.COVER,
                border_radius=ft.BorderRadius.all(12),
                error_content=ft.Container(
                    height=140,
                    alignment=ft.Alignment.CENTER,
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    content=ft.Column(
                        tight=True,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=4,
                        controls=[
                            ft.Icon(ft.Icons.BROKEN_IMAGE, color=ft.Colors.ON_SURFACE_VARIANT),
                            ft.Text("Photo could not be displayed.", size=12),
                        ],
                    ),
                ),
            )
        else:
            photo_content = ft.Container(
                padding=ft.Padding.all(16),
                alignment=ft.Alignment.CENTER,
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                border_radius=ft.BorderRadius.all(12),
                content=ft.Row(
                    spacing=8,
                    tight=True,
                    controls=[
                        ft.Icon(ft.Icons.BROKEN_IMAGE, color=ft.Colors.ON_SURFACE_VARIANT),
                        ft.Text("Photo file is missing from local storage.", size=13),
                    ],
                ),
            )
        body_controls.append(
            ft.Card(
                content=ft.Container(
                    padding=ft.Padding.all(12),
                    content=photo_content,
                )
            )
        )

    return ft.View(
        route=f"/tastings/{entry.id}",
        scroll=ft.ScrollMode.AUTO,
        appbar=ft.AppBar(
            title=ft.Text(coffee_name),
            actions=[
                ft.IconButton(
                    icon=ft.Icons.EDIT,
                    tooltip="Edit tasting",
                    on_click=lambda _: on_edit(entry.id),
                ),
                ft.IconButton(
                    icon=ft.Icons.DELETE_OUTLINE,
                    tooltip="Delete tasting",
                    on_click=confirm_delete,
                ),
            ],
        ),
        controls=[responsive_body(ft.Column(spacing=12, controls=body_controls))],
    )
