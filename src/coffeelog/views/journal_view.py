"""Home journal view showing Tastings, Coffees, Roasters, and Origins tabs."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from coffeelog.db import JournalRepository
from coffeelog.models import Coffee, Origin, Roaster, TastingWithCoffee
from coffeelog.release_notes import ReleaseNotes
from coffeelog.storage import PhotoStorage
from coffeelog.views._widgets import (
    context_display_label,
    context_icon,
    flavour_badges,
    format_brew_serving_summary,
    format_tasted_at,
    preparation_icon_avatar,
    rating_stars,
    responsive_body,
    roaster_logo_avatar,
)
from coffeelog.views.release_notes_dialog import (
    build_release_notes_actions,
    is_compact_width,
)


def _build_tasting_card(
    item: TastingWithCoffee,
    storage: PhotoStorage | None,
    on_open_tasting: Callable[[str], None],
) -> ft.Card:
    tasting = item.tasting
    serving_summary = format_brew_serving_summary(
        tasting.brew_method,
        tasting.serving_style,
        tasting.temperature,
        tasting.milk,
        preparation_name=item.preparation_name,
    )
    meta_parts = [context_display_label(tasting.context_type)]
    if serving_summary:
        meta_parts.append(serving_summary)
    meta_parts.append(tasting.place_label)

    meta_leading: ft.Control
    if item.preparation_icon_key or item.preparation_icon_rel_path:
        meta_leading = preparation_icon_avatar(
            storage,
            item.preparation_icon_key,
            item.preparation_icon_rel_path,
            size=20,
        )
    else:
        meta_leading = ft.Icon(
            context_icon(tasting.context_type),
            size=15,
            color=ft.Colors.ON_SURFACE_VARIANT,
        )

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
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                meta_leading,
                ft.Text(
                    " · ".join(meta_parts),
                    size=13,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                    expand=True,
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
    roasters_by_id: dict[str, Roaster],
    origins_by_id: dict[str, Origin],
    storage: PhotoStorage | None,
    on_open_coffee: Callable[[str], None],
) -> ft.Card:
    roaster = roasters_by_id.get(coffee.roaster_id) if coffee.roaster_id else None
    origin_text = ", ".join(
        origins_by_id[oid].display_label for oid in coffee.origin_ids if oid in origins_by_id
    )
    subtitle_parts = [
        p
        for p in (
            roaster.name if roaster else None,
            origin_text or None,
            coffee.process,
            coffee.roast_level,
        )
        if p
    ]
    count_label = "1 tasting" if tasting_count == 1 else f"{tasting_count} tastings"
    leading: ft.Control = (
        roaster_logo_avatar(storage, roaster.logo_rel_path, size=36)
        if roaster is not None and roaster.logo_rel_path
        else ft.Icon(ft.Icons.COFFEE, color=ft.Colors.PRIMARY)
    )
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
                            leading,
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


def _build_roaster_card(
    roaster: Roaster,
    coffee_count: int,
    storage: PhotoStorage | None,
    on_open_roaster: Callable[[str], None],
) -> ft.Card:
    count_label = "1 coffee" if coffee_count == 1 else f"{coffee_count} coffees"
    subtitle = roaster.location or roaster.website or "No details added yet"
    return ft.Card(
        content=ft.Container(
            padding=ft.Padding.all(14),
            ink=True,
            border_radius=ft.BorderRadius.all(12),
            on_click=lambda _: on_open_roaster(roaster.id),
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Row(
                        spacing=12,
                        expand=True,
                        controls=[
                            roaster_logo_avatar(storage, roaster.logo_rel_path, size=40),
                            ft.Column(
                                spacing=2,
                                expand=True,
                                controls=[
                                    ft.Text(roaster.name, size=16, weight=ft.FontWeight.W_600),
                                    ft.Text(
                                        subtitle,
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


def _build_origin_card(
    origin: Origin,
    coffee_count: int,
    on_open_origin: Callable[[str], None],
) -> ft.Card:
    count_label = "1 coffee" if coffee_count == 1 else f"{coffee_count} coffees"
    subtitle_parts = [p for p in (origin.altitude, origin.notes) if p]
    return ft.Card(
        content=ft.Container(
            padding=ft.Padding.all(14),
            ink=True,
            border_radius=ft.BorderRadius.all(12),
            on_click=lambda _: on_open_origin(origin.id),
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Row(
                        spacing=12,
                        expand=True,
                        controls=[
                            ft.Icon(ft.Icons.PUBLIC, color=ft.Colors.PRIMARY),
                            ft.Column(
                                spacing=2,
                                expand=True,
                                controls=[
                                    ft.Text(
                                        origin.display_label,
                                        size=16,
                                        weight=ft.FontWeight.W_600,
                                    ),
                                    *(
                                        [
                                            ft.Text(
                                                " · ".join(subtitle_parts),
                                                size=12,
                                                color=ft.Colors.ON_SURFACE_VARIANT,
                                                max_lines=1,
                                                overflow=ft.TextOverflow.ELLIPSIS,
                                            )
                                        ]
                                        if subtitle_parts
                                        else []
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


def _empty_state(
    tab: int,
    *,
    on_action: Callable[[], None],
) -> ft.Container:
    if tab == 0:
        icon = ft.Icons.COFFEE_OUTLINED
        title = "No tastings logged yet"
        subtitle = "Record a home brew or café cup with flavour notes, rating, and place."
        cta = "Log first tasting"
    elif tab == 1:
        icon = ft.Icons.COFFEE_OUTLINED
        title = "No coffees saved yet"
        subtitle = "Add a coffee with roaster, origins, and process — or create one while logging a tasting."
        cta = "Add first coffee"
    elif tab == 2:
        icon = ft.Icons.STOREFRONT_OUTLINED
        title = "No roasters saved yet"
        subtitle = "Save roasters with location, logo, and notes so you never have to retype them."
        cta = "Add first roaster"
    else:
        icon = ft.Icons.PUBLIC
        title = "No origins saved yet"
        subtitle = (
            "Save countries, regions, or farms to reuse across single-origin coffees and blends."
        )
        cta = "Add first origin"

    return ft.Container(
        padding=ft.Padding.symmetric(vertical=48, horizontal=24),
        alignment=ft.Alignment.CENTER,
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=12,
            controls=[
                ft.Icon(icon, size=56, color=ft.Colors.OUTLINE_VARIANT),
                ft.Text(title, size=18, weight=ft.FontWeight.W_600),
                ft.Text(
                    subtitle,
                    size=14,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.FilledButton(
                    content=cta,
                    icon=ft.Icons.ADD,
                    on_click=lambda _: on_action(),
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
    storage: PhotoStorage | None = None,
    on_open_roaster: Callable[[str], None] | None = None,
    on_open_origin: Callable[[str], None] | None = None,
    on_open_preparations: Callable[[], None] | None = None,
    on_new_coffee: Callable[[], None] | None = None,
    on_new_roaster: Callable[[], None] | None = None,
    on_new_origin: Callable[[], None] | None = None,
    version: str | None = None,
    release_notes: ReleaseNotes | None = None,
    on_open_release_notes: Callable[[], None] | None = None,
) -> ft.View:
    """Build the home journal view with Tastings, Coffees, Roasters, and Origins tabs."""
    body_column = ft.Column(spacing=10, expand=False)
    active_tab = max(0, min(3, selected_tab))

    coffee_cta = on_new_coffee or on_new_tasting
    roaster_cta = on_new_roaster or on_new_tasting
    origin_cta = on_new_origin or on_new_tasting

    def _fab_config(tab_index: int) -> tuple[str, Callable[[], None]]:
        if tab_index == 1:
            return ("Add coffee", coffee_cta)
        if tab_index == 2:
            return ("Add roaster", roaster_cta)
        if tab_index == 3:
            return ("Add origin", origin_cta)
        return ("Log tasting", on_new_tasting)

    initial_fab_label, initial_fab_action = _fab_config(active_tab)
    fab = ft.FloatingActionButton(
        content=initial_fab_label,
        icon=ft.Icons.ADD,
        on_click=lambda _: initial_fab_action(),
    )

    def populate(tab_index: int) -> None:
        body_column.controls.clear()
        fab_label, fab_action = _fab_config(tab_index)
        fab.content = fab_label
        fab.on_click = lambda _, fn=fab_action: fn()

        if tab_index == 0:
            recent = db.list_recent_tastings()
            if not recent:
                body_column.controls.append(_empty_state(0, on_action=on_new_tasting))
            else:
                body_column.controls.extend(
                    _build_tasting_card(item, storage, on_open_tasting) for item in recent
                )
        elif tab_index == 1:
            coffees = db.list_coffees_with_counts()
            if not coffees:
                body_column.controls.append(_empty_state(1, on_action=coffee_cta))
            else:
                roasters_by_id = {r.id: r for r in db.list_roasters()}
                origins_by_id = {o.id: o for o in db.list_origins()}
                body_column.controls.extend(
                    _build_coffee_card(
                        coffee,
                        count,
                        roasters_by_id,
                        origins_by_id,
                        storage,
                        on_open_coffee,
                    )
                    for coffee, count in coffees
                )
        elif tab_index == 2:
            roasters = db.list_roasters_with_counts()
            if not roasters:
                body_column.controls.append(_empty_state(2, on_action=roaster_cta))
            else:
                open_roaster = on_open_roaster or (lambda _: None)
                body_column.controls.extend(
                    _build_roaster_card(roaster, count, storage, open_roaster)
                    for roaster, count in roasters
                )
        else:
            origins = db.list_origins_with_counts()
            if not origins:
                body_column.controls.append(_empty_state(3, on_action=origin_cta))
            else:
                open_origin = on_open_origin or (lambda _: None)
                body_column.controls.extend(
                    _build_origin_card(origin, count, open_origin) for origin, count in origins
                )

    def handle_nav_change(e: ft.Event[ft.NavigationBar]) -> None:
        new_index = int(e.control.selected_index)
        on_tab_change(new_index)
        populate(new_index)
        page.update()

    populate(active_tab)

    appbar_actions: list[ft.Control] = []
    if on_open_preparations is not None:
        if is_compact_width(page.width):
            appbar_actions.append(
                ft.IconButton(
                    icon=ft.Icons.COFFEE_MAKER_OUTLINED,
                    tooltip="Preparation setups",
                    on_click=lambda _: on_open_preparations(),
                )
            )
        else:
            appbar_actions.append(
                ft.TextButton(
                    content="Setups",
                    icon=ft.Icons.COFFEE_MAKER_OUTLINED,
                    on_click=lambda _: on_open_preparations(),
                )
            )
    if on_open_release_notes is not None:
        appbar_actions.extend(
            build_release_notes_actions(
                version or "dev",
                release_notes if release_notes is not None else ReleaseNotes(available=False),
                is_compact=is_compact_width(page.width),
                on_open=lambda _: on_open_release_notes(),
            )
        )

    return ft.View(
        route="/",
        scroll=ft.ScrollMode.AUTO,
        appbar=ft.AppBar(
            title=ft.Text("CoffeeLog"),
            center_title=False,
            actions=appbar_actions or None,
        ),
        floating_action_button=fab,
        navigation_bar=ft.NavigationBar(
            selected_index=active_tab,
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
                ft.NavigationBarDestination(
                    icon=ft.Icons.STOREFRONT_OUTLINED,
                    selected_icon=ft.Icons.STOREFRONT,
                    label="Roasters",
                ),
                ft.NavigationBarDestination(
                    icon=ft.Icons.PUBLIC,
                    label="Origins",
                ),
            ],
        ),
        controls=[responsive_body(body_column)],
    )
