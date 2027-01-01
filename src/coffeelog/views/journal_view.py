"""Home journal view showing recent tastings and coffees."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from coffeelog.db import JournalRepository
from coffeelog.models import Coffee, TastingWithCoffee
from coffeelog.release_notes import ReleaseNotes
from coffeelog.views._widgets import (
    context_display_label,
    context_icon,
    flavour_badges,
    format_tasted_at,
    rating_stars,
    responsive_body,
)
from coffeelog.views.release_notes_dialog import (
    build_release_notes_actions,
    is_compact_width,
)


def _build_tasting_card(
    item: TastingWithCoffee,
    on_open_tasting: Callable[[str], None],
) -> ft.Card:
    tasting = item.tasting
    meta_parts = [context_display_label(tasting.context_type)]
    if tasting.brew_method:
        meta_parts.append(tasting.brew_method)
    meta_parts.append(tasting.place_label)

    details: list[ft.Control] = [
        ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Column(
                    spacing=2,
                    expand=True,
                    controls=[
                        ft.Text(
                            item.coffee_name,
                            size=16,
                            weight=ft.FontWeight.W_600,
                        ),
                        ft.Text(
                            " · ".join(
                                part
                                for part in (
                                    item.coffee_roaster,
                                    format_tasted_at(tasting.tasted_at),
                                )
                                if part
                            ),
                            size=12,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                    ],
                ),
                rating_stars(tasting.rating, size=16),
            ],
        ),
        ft.Row(
            spacing=6,
            controls=[
                ft.Icon(
                    context_icon(tasting.context_type),
                    size=15,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                ft.Text(
                    " · ".join(meta_parts),
                    size=13,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
            ],
        ),
    ]
    if tasting.flavours:
        details.append(flavour_badges(tasting.flavours, max_items=4))
    if tasting.impressions:
        details.append(
            ft.Text(
                tasting.impressions,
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
            on_click=lambda _: on_open_tasting(tasting.id),
            content=ft.Column(spacing=8, controls=details),
        )
    )


def _build_coffee_card(
    coffee: Coffee,
    tasting_count: int,
    on_open_coffee: Callable[[str], None],
) -> ft.Card:
    subtitle_parts = [p for p in (coffee.roaster, coffee.origin, coffee.roast_level) if p]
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
                                    ft.Text(coffee.name, size=16, weight=ft.FontWeight.W_600),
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


def _empty_state(tab: int, on_new_tasting: Callable[[], None]) -> ft.Container:
    if tab == 0:
        title = "No tastings logged yet"
        subtitle = "Record a home brew or café cup with flavour notes, rating, and place."
    else:
        title = "No coffees saved yet"
        subtitle = "Log your first tasting and add a coffee inline to start your library."
    return ft.Container(
        padding=ft.Padding.symmetric(vertical=48, horizontal=24),
        alignment=ft.Alignment.CENTER,
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=12,
            controls=[
                ft.Icon(ft.Icons.COFFEE_OUTLINED, size=56, color=ft.Colors.OUTLINE_VARIANT),
                ft.Text(title, size=18, weight=ft.FontWeight.W_600),
                ft.Text(
                    subtitle,
                    size=14,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.FilledButton(
                    content="Log first tasting",
                    icon=ft.Icons.ADD,
                    on_click=lambda _: on_new_tasting(),
                ),
            ],
        ),
    )


def build_journal_view(
    page: ft.Page,
    db: JournalRepository,
    *,
    selected_tab: int,
    on_tab_change: Callable[[int], None],
    on_open_tasting: Callable[[str], None],
    on_open_coffee: Callable[[str], None],
    on_new_tasting: Callable[[], None],
    version: str | None = None,
    release_notes: ReleaseNotes | None = None,
    on_open_release_notes: Callable[[], None] | None = None,
) -> ft.View:
    """Build the home journal view with Tastings and Coffees tabs."""
    body_column = ft.Column(spacing=10, expand=False)

    def populate(tab_index: int) -> None:
        body_column.controls.clear()
        if tab_index == 0:
            recent = db.list_recent_tastings()
            if not recent:
                body_column.controls.append(_empty_state(0, on_new_tasting))
            else:
                body_column.controls.extend(
                    _build_tasting_card(item, on_open_tasting) for item in recent
                )
        else:
            coffees = db.list_coffees_with_counts()
            if not coffees:
                body_column.controls.append(_empty_state(1, on_new_tasting))
            else:
                body_column.controls.extend(
                    _build_coffee_card(coffee, count, on_open_coffee) for coffee, count in coffees
                )

    def handle_nav_change(e: ft.Event[ft.NavigationBar]) -> None:
        new_index = int(e.control.selected_index)
        on_tab_change(new_index)
        populate(new_index)
        page.update()

    populate(selected_tab)

    appbar_actions: list[ft.Control] | None = None
    if on_open_release_notes is not None:
        appbar_actions = build_release_notes_actions(
            version or "dev",
            release_notes if release_notes is not None else ReleaseNotes(available=False),
            is_compact=is_compact_width(page.width),
            on_open=lambda _: on_open_release_notes(),
        )

    return ft.View(
        route="/",
        scroll=ft.ScrollMode.AUTO,
        appbar=ft.AppBar(
            title=ft.Text("CoffeeLog"),
            center_title=False,
            actions=appbar_actions,
        ),
        floating_action_button=ft.FloatingActionButton(
            content="Log tasting",
            icon=ft.Icons.ADD,
            on_click=lambda _: on_new_tasting(),
        ),
        navigation_bar=ft.NavigationBar(
            selected_index=selected_tab,
            on_change=handle_nav_change,
            destinations=[
                ft.NavigationBarDestination(
                    icon=ft.Icons.NOTES,
                    label="Tastings",
                ),
                ft.NavigationBarDestination(
                    icon=ft.Icons.COFFEE_OUTLINED,
                    selected_icon=ft.Icons.COFFEE,
                    label="Coffees",
                ),
            ],
        ),
        controls=[responsive_body(body_column)],
    )
