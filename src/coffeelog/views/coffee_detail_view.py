"""Coffee detail view showing structured metadata and linked tasting entries."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from coffeelog.db import JournalRepository
from coffeelog.models import Origin, TastingEntry
from coffeelog.storage import PhotoStorage
from coffeelog.views._widgets import (
    confirm_dialog,
    context_display_label,
    context_icon,
    flavour_badges,
    format_brew_serving_summary,
    format_tasted_at,
    origin_badges,
    rating_stars,
    responsive_body,
    roaster_logo_avatar,
    show_snack,
)


def _build_entry_card(
    entry: TastingEntry,
    on_open_tasting: Callable[[str], None],
) -> ft.Card:
    serving_summary = format_brew_serving_summary(
        entry.brew_method,
        entry.serving_style,
        entry.temperature,
        entry.milk,
    )
    meta_parts = [context_display_label(entry.context_type)]
    if serving_summary:
        meta_parts.append(serving_summary)
    meta_parts.append(entry.place_label)

    controls: list[ft.Control] = [
        ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=[
                ft.Row(
                    spacing=6,
                    controls=[
                        ft.Icon(
                            context_icon(entry.context_type),
                            size=16,
                            color=ft.Colors.PRIMARY,
                        ),
                        ft.Text(" · ".join(meta_parts), weight=ft.FontWeight.W_600),
                    ],
                ),
                rating_stars(entry.rating, size=15),
            ],
        ),
        ft.Text(format_tasted_at(entry.tasted_at), size=12, color=ft.Colors.ON_SURFACE_VARIANT),
    ]
    if entry.prep_notes:
        controls.append(ft.Text(entry.prep_notes, size=13, color=ft.Colors.ON_SURFACE_VARIANT))
    if entry.flavours:
        controls.append(flavour_badges(entry.flavours))
    if entry.impressions:
        controls.append(
            ft.Text(
                entry.impressions,
                size=13,
                max_lines=2,
                overflow=ft.TextOverflow.ELLIPSIS,
            )
        )

    return ft.Card(
        content=ft.Container(
            padding=ft.Padding.all(14),
            ink=True,
            border_radius=ft.BorderRadius.all(12),
            on_click=lambda _: on_open_tasting(entry.id),
            content=ft.Column(spacing=6, controls=controls),
        )
    )


def build_coffee_detail_view(
    page: ft.Page,
    db: JournalRepository,
    storage: PhotoStorage,
    coffee_id: str,
    *,
    on_back: Callable[[], None],
    on_refresh: Callable[[], None],
    on_open_tasting: Callable[[str], None],
    on_log_tasting: Callable[[str], None],
    on_edit: Callable[[str], None] | None = None,
    on_open_roaster: Callable[[str], None] | None = None,
    on_open_origin: Callable[[str], None] | None = None,
) -> ft.View:
    """Build the coffee detail view showing structured metadata and linked tasting occasions."""
    coffee = db.get_coffee(coffee_id)
    if coffee is None:
        return ft.View(
            route=f"/coffees/{coffee_id}",
            appbar=ft.AppBar(title=ft.Text("Coffee not found")),
            controls=[
                responsive_body(
                    ft.Column(
                        spacing=12,
                        controls=[
                            ft.Text("This coffee no longer exists."),
                            ft.OutlinedButton(
                                content="Back to journal", on_click=lambda _: on_back()
                            ),
                        ],
                    )
                )
            ],
        )

    roaster = db.get_roaster(coffee.roaster_id) if coffee.roaster_id else None
    origins: list[Origin] = []
    for oid in coffee.origin_ids:
        origin = db.get_origin(oid)
        if origin is not None:
            origins.append(origin)
    tastings = db.list_tastings_for_coffee(coffee.id)

    async def handle_delete() -> None:
        removed_photos = db.delete_coffee(coffee.id)
        try:
            await db.persist()
        except OSError as exc:
            show_snack(page, str(exc), is_error=True)
            return
        storage.cleanup_photos(removed_photos)
        await storage.remove_persisted_photos(removed_photos)
        show_snack(page, f"Deleted {coffee.name}")
        on_back()

    def confirm_delete(_: object = None) -> None:
        tasting_word = "tasting" if len(tastings) == 1 else "tastings"
        confirm_dialog(
            page,
            title="Delete coffee?",
            message=f"Remove '{coffee.name}' and its {len(tastings)} linked {tasting_word} (plus photos)?",
            on_confirm=handle_delete,
        )

    meta_rows: list[ft.Control] = []
    if roaster is not None:
        roaster_label_control: ft.Control
        if on_open_roaster is not None:
            roaster_label_control = ft.TextButton(
                content=roaster.name,
                on_click=lambda _, rid=roaster.id: on_open_roaster(rid),
            )
        else:
            roaster_label_control = ft.Text(roaster.name, size=13, weight=ft.FontWeight.W_600)
        roaster_details: list[ft.Control] = [
            roaster_logo_avatar(storage, roaster.logo_rel_path, size=32),
            roaster_label_control,
        ]
        if roaster.location:
            roaster_details.append(
                ft.Text(
                    f"· {roaster.location}",
                    size=12,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                )
            )
        meta_rows.append(
            ft.Row(
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(
                        width=96,
                        content=ft.Text("Roaster", size=13, color=ft.Colors.ON_SURFACE_VARIANT),
                    ),
                    ft.Row(
                        spacing=6,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        wrap=True,
                        expand=True,
                        controls=roaster_details,
                    ),
                ],
            )
        )

    if origins:
        meta_rows.append(
            ft.Row(
                vertical_alignment=ft.CrossAxisAlignment.START,
                controls=[
                    ft.Container(
                        width=96,
                        content=ft.Text(
                            "Origins" if len(origins) > 1 else "Origin",
                            size=13,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                    ),
                    ft.Container(
                        expand=True,
                        content=origin_badges(origins, on_open_origin=on_open_origin),
                    ),
                ],
            )
        )

    for label, value in (
        ("Process", coffee.process),
        ("Roast level", coffee.roast_level),
        ("Notes", coffee.notes),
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
                spacing=8,
                controls=[
                    ft.Text(coffee.name, size=20, weight=ft.FontWeight.BOLD),
                    *(
                        meta_rows
                        if meta_rows
                        else [
                            ft.Text(
                                "No coffee details added yet.",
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
        ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Text(
                    f"Tastings ({len(tastings)})",
                    size=16,
                    weight=ft.FontWeight.W_600,
                ),
                ft.FilledButton(
                    content="Log tasting",
                    icon=ft.Icons.ADD,
                    on_click=lambda _: on_log_tasting(coffee.id),
                ),
            ],
        ),
    ]
    if tastings:
        body_controls.extend(_build_entry_card(entry, on_open_tasting) for entry in tastings)
    else:
        body_controls.append(
            ft.Container(
                padding=ft.Padding.symmetric(vertical=24),
                content=ft.Text(
                    "No tasting entries recorded for this coffee yet.",
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
            )
        )

    appbar_actions: list[ft.Control] = []
    if on_edit is not None:
        appbar_actions.append(
            ft.IconButton(
                icon=ft.Icons.EDIT,
                tooltip="Edit coffee",
                on_click=lambda _: on_edit(coffee.id),
            )
        )
    else:
        appbar_actions.append(
            ft.IconButton(
                icon=ft.Icons.REFRESH,
                tooltip="Refresh",
                on_click=lambda _: on_refresh(),
            )
        )
    appbar_actions.append(
        ft.IconButton(
            icon=ft.Icons.DELETE_OUTLINE,
            tooltip="Delete coffee",
            on_click=confirm_delete,
        )
    )

    return ft.View(
        route=f"/coffees/{coffee.id}",
        scroll=ft.ScrollMode.AUTO,
        appbar=ft.AppBar(
            title=ft.Text(coffee.name),
            actions=appbar_actions,
        ),
        controls=[responsive_body(ft.Column(spacing=12, controls=body_controls))],
    )
