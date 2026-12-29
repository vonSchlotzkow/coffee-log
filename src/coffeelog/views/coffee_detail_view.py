"""Coffee detail view showing metadata and linked tasting entries."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from coffeelog.db import JournalRepository
from coffeelog.models import ROAST_LEVELS, Coffee, TastingEntry
from coffeelog.storage import PhotoStorage
from coffeelog.views._widgets import (
    confirm_dialog,
    context_display_label,
    context_icon,
    flavour_badges,
    format_tasted_at,
    rating_stars,
    responsive_body,
    show_snack,
)


def _open_edit_coffee_dialog(
    page: ft.Page,
    db: JournalRepository,
    coffee: Coffee,
    on_saved: Callable[[], None],
) -> None:
    name_field = ft.TextField(label="Coffee name *", value=coffee.name)
    roaster_field = ft.TextField(label="Roaster", value=coffee.roaster or "")
    origin_field = ft.TextField(label="Origin", value=coffee.origin or "")
    process_field = ft.TextField(label="Process", value=coffee.process or "")
    roast_dropdown = ft.Dropdown(
        label="Roast level",
        value=coffee.roast_level,
        options=[ft.DropdownOption(key=level, text=level) for level in ROAST_LEVELS],
    )
    notes_field = ft.TextField(
        label="Notes",
        value=coffee.notes or "",
        multiline=True,
        min_lines=2,
        max_lines=4,
    )

    async def handle_save(_: object = None) -> None:
        try:
            updated = Coffee(
                id=coffee.id,
                name=name_field.value or "",
                roaster=roaster_field.value,
                origin=origin_field.value,
                process=process_field.value,
                roast_level=roast_dropdown.value,
                notes=notes_field.value,
                created_at=coffee.created_at,
            )
            db.update_coffee(updated)
            await db.persist()
        except (ValueError, OSError) as exc:
            if isinstance(exc, OSError):
                db.update_coffee(coffee)
            show_snack(page, str(exc), is_error=True)
            return
        page.pop_dialog()
        show_snack(page, "Coffee updated")
        on_saved()

    dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text("Edit coffee"),
        content=ft.Container(
            width=400,
            content=ft.Column(
                tight=True,
                scroll=ft.ScrollMode.AUTO,
                spacing=10,
                controls=[
                    name_field,
                    roaster_field,
                    origin_field,
                    process_field,
                    roast_dropdown,
                    notes_field,
                ],
            ),
        ),
        actions=[
            ft.TextButton(content="Cancel", on_click=lambda _: page.pop_dialog()),
            ft.FilledButton(content="Save", on_click=handle_save),
        ],
    )
    page.show_dialog(dialog)


def _build_entry_card(
    entry: TastingEntry,
    on_open_tasting: Callable[[str], None],
) -> ft.Card:
    meta_parts = [context_display_label(entry.context_type)]
    if entry.brew_method:
        meta_parts.append(entry.brew_method)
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
) -> ft.View:
    """Build the coffee detail view showing metadata and linked tasting occasions."""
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
    for label, value in (
        ("Roaster", coffee.roaster),
        ("Origin", coffee.origin),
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

    return ft.View(
        route=f"/coffees/{coffee.id}",
        scroll=ft.ScrollMode.AUTO,
        appbar=ft.AppBar(
            title=ft.Text(coffee.name),
            actions=[
                ft.IconButton(
                    icon=ft.Icons.EDIT,
                    tooltip="Edit coffee",
                    on_click=lambda _: _open_edit_coffee_dialog(page, db, coffee, on_refresh),
                ),
                ft.IconButton(
                    icon=ft.Icons.DELETE_OUTLINE,
                    tooltip="Delete coffee",
                    on_click=confirm_delete,
                ),
            ],
        ),
        controls=[responsive_body(ft.Column(spacing=12, controls=body_controls))],
    )
