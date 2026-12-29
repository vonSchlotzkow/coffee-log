"""Shared Flet UI helpers for CoffeeLog views."""

from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable
from datetime import datetime

import flet as ft

from coffeelog.models import CONTEXT_LABELS, FlavourSelection

CONTENT_MAX_WIDTH = 720


def format_tasted_at(iso_timestamp: str) -> str:
    """Format an ISO-8601 UTC timestamp for compact display."""
    try:
        dt = datetime.fromisoformat(iso_timestamp).astimezone()
        return dt.strftime("%b %d, %Y · %H:%M")
    except ValueError:
        return iso_timestamp


def context_icon(context_type: str) -> ft.IconData:
    if context_type == "home":
        return ft.Icons.HOME
    if context_type == "cafe":
        return ft.Icons.STOREFRONT
    return ft.Icons.LOCAL_CAFE


def context_display_label(context_type: str) -> str:
    return CONTEXT_LABELS.get(context_type, context_type.title())


def rating_stars(rating: int, size: int = 16) -> ft.Row:
    """Render a read-only 1-5 star row."""
    return ft.Row(
        spacing=2,
        tight=True,
        controls=[
            ft.Icon(
                ft.Icons.STAR_ROUNDED if index <= rating else ft.Icons.STAR_OUTLINE_ROUNDED,
                size=size,
                color=ft.Colors.AMBER if index <= rating else ft.Colors.OUTLINE_VARIANT,
            )
            for index in range(1, 6)
        ],
    )


def flavour_badges(flavours: tuple[FlavourSelection, ...], max_items: int | None = None) -> ft.Row:
    """Render compact read-only flavour chips."""
    shown = flavours if max_items is None else flavours[:max_items]
    controls: list[ft.Control] = [
        ft.Container(
            padding=ft.Padding.symmetric(horizontal=10, vertical=4),
            border_radius=ft.BorderRadius.all(12),
            bgcolor=ft.Colors.SECONDARY_CONTAINER,
            content=ft.Text(
                item.descriptor_label,
                size=12,
                color=ft.Colors.ON_SECONDARY_CONTAINER,
            ),
        )
        for item in shown
    ]
    if max_items is not None and len(flavours) > max_items:
        controls.append(
            ft.Container(
                padding=ft.Padding.symmetric(horizontal=8, vertical=4),
                border_radius=ft.BorderRadius.all(12),
                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                content=ft.Text(f"+{len(flavours) - max_items}", size=12),
            )
        )
    return ft.Row(wrap=True, spacing=6, run_spacing=6, controls=controls)


def responsive_body(control: ft.Control) -> ft.Container:
    """Center view content with a comfortable reading width on desktop and full width on mobile."""
    return ft.Container(
        expand=True,
        alignment=ft.Alignment.TOP_CENTER,
        padding=ft.Padding.symmetric(horizontal=16, vertical=12),
        content=ft.Container(
            width=CONTENT_MAX_WIDTH,
            content=control,
        ),
    )


def show_snack(page: ft.Page, message: str, *, is_error: bool = False) -> None:
    page.show_dialog(
        ft.SnackBar(
            content=ft.Text(message),
            bgcolor=ft.Colors.ERROR if is_error else None,
        )
    )


def confirm_dialog(
    page: ft.Page,
    *,
    title: str,
    message: str,
    confirm_label: str = "Delete",
    on_confirm: Callable[[], Awaitable[None] | None],
) -> None:
    """Show a modal confirmation dialog."""

    def handle_cancel(_: object = None) -> None:
        page.pop_dialog()

    async def handle_confirm(_: object = None) -> None:
        page.pop_dialog()
        result = on_confirm()
        if inspect.isawaitable(result):
            await result

    dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text(title),
        content=ft.Text(message),
        actions=[
            ft.TextButton(content="Cancel", on_click=handle_cancel),
            ft.FilledButton(content=confirm_label, on_click=handle_confirm),
        ],
    )
    page.show_dialog(dialog)
