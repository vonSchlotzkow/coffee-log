"""Reusable create/edit dialog for Preparation profiles with icons."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from pathlib import Path

import flet as ft

from coffeelog.db import JournalRepository
from coffeelog.models import (
    BREW_METHODS,
    PREPARATION_ICONS,
    Preparation,
    default_icon_for_brew_method,
    new_id,
    utc_now_iso,
)
from coffeelog.storage import PhotoStorage, validate_photo_extension
from coffeelog.views._widgets import load_media_src, preparation_icon_data, show_snack


def _combined_brew_methods(db: JournalRepository) -> list[str]:
    seen: dict[str, str] = {}
    ordered: list[str] = []
    for method in (*BREW_METHODS, *db.list_brew_methods()):
        key = method.casefold()
        if key not in seen:
            seen[key] = method
            ordered.append(method)
    return ordered


def open_preparation_dialog(
    page: ft.Page,
    db: JournalRepository,
    storage: PhotoStorage,
    file_picker: ft.FilePicker,
    *,
    existing: Preparation | None = None,
    on_saved: Callable[[Preparation], None],
) -> ft.AlertDialog:
    """Open a modal dialog to create or edit a reusable Preparation setup."""
    name_field = ft.TextField(
        label="Setup name *",
        value=existing.name if existing else "",
        hint_text="e.g., Home Espresso, Office V60",
    )
    brew_field = ft.TextField(
        label="Brew method *",
        value=existing.brew_method if existing else "",
        hint_text="e.g., Espresso, Pour-over",
    )
    equipment_field = ft.TextField(
        label="Equipment / Brewer",
        value=existing.equipment if existing and existing.equipment else "",
        hint_text="e.g., Lelit Mara X, Hario V60 02",
    )
    grinder_field = ft.TextField(
        label="Grinder",
        value=existing.grinder if existing and existing.grinder else "",
        hint_text="e.g., Niche Zero, Comandante C40",
    )
    notes_field = ft.TextField(
        label="Default recipe / notes",
        value=existing.notes if existing and existing.notes else "",
        multiline=True,
        min_lines=2,
        max_lines=4,
    )

    icon_state: dict[str, object] = {
        "icon_key": existing.icon_key if existing else "cafe",
        "manual_icon_choice": existing is not None,
        "existing_rel_path": existing.icon_rel_path if existing else None,
        "picked_source_path": None,
        "picked_bytes": None,
        "picked_filename": None,
        "remove_existing": False,
    }
    icon_chips_row = ft.Row(wrap=True, spacing=6, run_spacing=6)
    custom_icon_preview = ft.Column(spacing=8)

    def _current_custom_icon_src() -> bytes | str | None:
        picked_bytes = icon_state["picked_bytes"]
        if isinstance(picked_bytes, bytes) and picked_bytes:
            return picked_bytes
        picked_path = icon_state["picked_source_path"]
        if isinstance(picked_path, str) and picked_path:
            candidate = Path(picked_path)
            if candidate.is_file():
                return str(candidate)
        if not icon_state["remove_existing"]:
            rel = icon_state["existing_rel_path"]
            if isinstance(rel, str):
                return load_media_src(storage, rel)
        return None

    def _select_builtin_icon(key: str) -> None:
        icon_state["icon_key"] = key
        icon_state["manual_icon_choice"] = True
        _render_icon_controls()
        page.update()

    def _select_brew_method(method: str) -> None:
        brew_field.value = method
        if not icon_state["manual_icon_choice"]:
            icon_state["icon_key"] = default_icon_for_brew_method(method)
            _render_icon_controls()
        page.update()

    def _on_brew_change(_: object = None) -> None:
        if not icon_state["manual_icon_choice"]:
            icon_state["icon_key"] = default_icon_for_brew_method(brew_field.value)
            _render_icon_controls()
            page.update()

    brew_field.on_change = _on_brew_change

    brew_chips_row = ft.Row(
        wrap=True,
        spacing=6,
        run_spacing=6,
        controls=[
            ft.Chip(
                label=method,
                on_click=lambda _, value=method: _select_brew_method(value),
            )
            for method in _combined_brew_methods(db)
        ],
    )

    async def handle_pick_custom_icon(_: object = None) -> None:
        try:
            files = await file_picker.pick_files(
                dialog_title="Select custom preparation icon",
                file_type=ft.FilePickerFileType.IMAGE,
                allow_multiple=False,
                with_data=True,
            )
        except Exception as exc:
            show_snack(page, f"Could not open image picker: {exc}", is_error=True)
            return
        if not files:
            return
        picked_file = files[0]
        if picked_file.bytes is not None:
            filename = picked_file.name or "icon.png"
            try:
                validate_photo_extension(filename)
                validate_size = getattr(storage, "validate_photo_size", None)
                if callable(validate_size):
                    validate_size(picked_file.bytes)
                elif not picked_file.bytes:
                    raise ValueError("Selected image is empty.")
            except ValueError as exc:
                show_snack(page, str(exc), is_error=True)
                return
            icon_state["picked_bytes"] = picked_file.bytes
            icon_state["picked_filename"] = filename
            icon_state["picked_source_path"] = None
            icon_state["remove_existing"] = False
        elif picked_file.path:
            icon_state["picked_source_path"] = picked_file.path
            icon_state["picked_bytes"] = None
            icon_state["picked_filename"] = None
            icon_state["remove_existing"] = False
        else:
            show_snack(
                page,
                "Selected image data is unavailable on this platform.",
                is_error=True,
            )
            return
        _render_icon_controls()
        page.update()

    def handle_clear_custom_icon(_: object = None) -> None:
        icon_state["picked_source_path"] = None
        icon_state["picked_bytes"] = None
        icon_state["picked_filename"] = None
        icon_state["remove_existing"] = True
        _render_icon_controls()
        page.update()

    def _render_icon_controls() -> None:
        current_key = str(icon_state["icon_key"])
        icon_chips_row.controls = [
            ft.Chip(
                label=label,
                leading=ft.Icon(preparation_icon_data(key), size=16),
                selected=key == current_key,
                on_click=lambda _, k=key: _select_builtin_icon(k),
            )
            for key, label in PREPARATION_ICONS
        ]
        preview_src = _current_custom_icon_src()
        buttons: list[ft.Control] = [
            ft.OutlinedButton(
                content="Choose custom icon" if preview_src is None else "Replace custom icon",
                icon=ft.Icons.ADD_PHOTO_ALTERNATE,
                on_click=handle_pick_custom_icon,
            )
        ]
        controls: list[ft.Control] = []
        if preview_src is not None:
            controls.append(
                ft.Container(
                    width=72,
                    height=72,
                    border_radius=ft.BorderRadius.all(10),
                    clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    content=ft.Image(
                        src=preview_src,
                        width=72,
                        height=72,
                        fit=ft.BoxFit.COVER,
                    ),
                )
            )
            buttons.append(
                ft.TextButton(
                    content="Use built-in icon",
                    icon=ft.Icons.CLOSE,
                    on_click=handle_clear_custom_icon,
                )
            )
        controls.append(ft.Row(spacing=8, controls=buttons))
        custom_icon_preview.controls = controls

    _render_icon_controls()

    async def handle_save(_: object = None) -> None:
        target_prep_id = existing.id if existing else new_id()
        copied_icon_rel_path: str | None = None
        previous_icon_rel = existing.icon_rel_path if existing else None
        previous_icon_bytes = (
            storage.read_photo_bytes(previous_icon_rel) if previous_icon_rel else None
        )
        prep_mutated = False

        try:
            # Validate required fields before writing custom icon bytes
            Preparation(
                id=target_prep_id,
                name=name_field.value or "",
                brew_method=brew_field.value or "",
                equipment=equipment_field.value,
                grinder=grinder_field.value,
                notes=notes_field.value,
                icon_key=str(icon_state["icon_key"]),
            )

            picked_bytes = icon_state["picked_bytes"]
            picked_filename = icon_state["picked_filename"]
            picked_source = icon_state["picked_source_path"]
            if isinstance(picked_bytes, bytes) and picked_bytes:
                filename = picked_filename if isinstance(picked_filename, str) else "icon.png"
                copied_icon_rel_path = storage.save_prep_icon_bytes(
                    picked_bytes, filename, target_prep_id
                )
                await storage.persist_photo(copied_icon_rel_path, picked_bytes)
                icon_rel_path: str | None = copied_icon_rel_path
            elif isinstance(picked_source, str) and picked_source:
                copied_icon_rel_path = storage.save_prep_icon(picked_source, target_prep_id)
                saved_bytes = storage.read_photo_bytes(copied_icon_rel_path)
                if saved_bytes is not None:
                    await storage.persist_photo(copied_icon_rel_path, saved_bytes)
                icon_rel_path = copied_icon_rel_path
            elif icon_state["remove_existing"]:
                icon_rel_path = None
            else:
                raw_existing = icon_state["existing_rel_path"]
                icon_rel_path = raw_existing if isinstance(raw_existing, str) else None

            now = utc_now_iso()
            prep = Preparation(
                id=target_prep_id,
                name=name_field.value or "",
                brew_method=brew_field.value or "",
                equipment=equipment_field.value,
                grinder=grinder_field.value,
                notes=notes_field.value,
                icon_key=str(icon_state["icon_key"]),
                icon_rel_path=icon_rel_path,
                created_at=existing.created_at if existing else now,
            )

            removed_icon: str | None = None
            if existing is not None:
                saved, removed_icon = db.update_preparation(prep)
                prep_mutated = True
            else:
                saved = db.create_preparation(prep)
                prep_mutated = True

            await db.persist()

            if removed_icon:
                storage.delete_photo(removed_icon)
                await storage.remove_persisted_photos([removed_icon])

        except (ValueError, FileNotFoundError, OSError) as exc:
            if prep_mutated:
                if existing is not None:
                    db.update_preparation(existing)
                else:
                    db.delete_preparation(target_prep_id)
            if copied_icon_rel_path:
                if (
                    previous_icon_rel is not None
                    and previous_icon_rel == copied_icon_rel_path
                    and previous_icon_bytes is not None
                ):
                    storage.save_prep_icon_bytes(
                        previous_icon_bytes,
                        Path(previous_icon_rel).name,
                        target_prep_id,
                    )
                    with contextlib.suppress(OSError):
                        await storage.persist_photo(previous_icon_rel, previous_icon_bytes)
                else:
                    storage.delete_photo(copied_icon_rel_path)
                    await storage.remove_persisted_photos([copied_icon_rel_path])
            show_snack(page, str(exc), is_error=True)
            return

        page.pop_dialog()
        show_snack(page, "Preparation updated" if existing is not None else "Preparation added")
        on_saved(saved)

    dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text("Edit setup" if existing is not None else "New preparation setup"),
        content=ft.Container(
            width=440,
            content=ft.Column(
                tight=True,
                scroll=ft.ScrollMode.AUTO,
                spacing=10,
                controls=[
                    name_field,
                    brew_field,
                    brew_chips_row,
                    equipment_field,
                    grinder_field,
                    notes_field,
                    ft.Text("Icon", size=13, color=ft.Colors.ON_SURFACE_VARIANT),
                    icon_chips_row,
                    custom_icon_preview,
                ],
            ),
        ),
        actions=[
            ft.TextButton(content="Cancel", on_click=lambda _: page.pop_dialog()),
            ft.FilledButton(content="Save", on_click=handle_save),
        ],
    )
    page.show_dialog(dialog)
    return dialog
