"""Reusable create/edit dialogs for Roaster and Origin metadata entities."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from pathlib import Path

import flet as ft

from coffeelog.db import JournalRepository
from coffeelog.models import Origin, Roaster, new_id, utc_now_iso
from coffeelog.storage import PhotoStorage, validate_photo_extension
from coffeelog.views._widgets import load_media_src, show_snack


def open_roaster_dialog(
    page: ft.Page,
    db: JournalRepository,
    storage: PhotoStorage,
    file_picker: ft.FilePicker,
    *,
    existing: Roaster | None = None,
    on_saved: Callable[[Roaster], None],
) -> ft.AlertDialog:
    """Open a modal dialog to create or edit a Roaster (including bytes-backed logo)."""
    name_field = ft.TextField(
        label="Roaster name *",
        value=existing.name if existing else "",
        hint_text="e.g., Bonanza Coffee",
    )
    location_field = ft.TextField(
        label="Location",
        value=existing.location if existing and existing.location else "",
        hint_text="e.g., Berlin, Germany",
    )
    website_field = ft.TextField(
        label="Website",
        value=existing.website if existing and existing.website else "",
        hint_text="e.g., https://bonanzacoffee.de",
    )
    notes_field = ft.TextField(
        label="Notes",
        value=existing.notes if existing and existing.notes else "",
        multiline=True,
        min_lines=2,
        max_lines=4,
    )

    logo_state: dict[str, object] = {
        "existing_rel_path": existing.logo_rel_path if existing else None,
        "picked_source_path": None,
        "picked_bytes": None,
        "picked_filename": None,
        "remove_existing": False,
    }
    logo_preview_container = ft.Column(spacing=8)

    def _current_logo_src() -> bytes | str | None:
        picked_bytes = logo_state["picked_bytes"]
        if isinstance(picked_bytes, bytes) and picked_bytes:
            return picked_bytes
        picked_path = logo_state["picked_source_path"]
        if isinstance(picked_path, str) and picked_path:
            candidate = Path(picked_path)
            if candidate.is_file():
                return str(candidate)
        if not logo_state["remove_existing"]:
            rel = logo_state["existing_rel_path"]
            if isinstance(rel, str):
                return load_media_src(storage, rel)
        return None

    async def handle_pick_logo(_: object = None) -> None:
        try:
            files = await file_picker.pick_files(
                dialog_title="Select roaster logo",
                file_type=ft.FilePickerFileType.IMAGE,
                allow_multiple=False,
                with_data=True,
            )
        except Exception as exc:
            show_snack(page, f"Could not open logo picker: {exc}", is_error=True)
            return
        if not files:
            return
        picked_file = files[0]
        if picked_file.bytes is not None:
            filename = picked_file.name or "logo.png"
            try:
                validate_photo_extension(filename)
                validate_size = getattr(storage, "validate_photo_size", None)
                if callable(validate_size):
                    validate_size(picked_file.bytes)
                elif not picked_file.bytes:
                    raise ValueError("Selected logo is empty.")
            except ValueError as exc:
                show_snack(page, str(exc), is_error=True)
                return
            logo_state["picked_bytes"] = picked_file.bytes
            logo_state["picked_filename"] = filename
            logo_state["picked_source_path"] = None
            logo_state["remove_existing"] = False
        elif picked_file.path:
            logo_state["picked_source_path"] = picked_file.path
            logo_state["picked_bytes"] = None
            logo_state["picked_filename"] = None
            logo_state["remove_existing"] = False
        else:
            show_snack(
                page,
                "Selected logo data is unavailable on this platform.",
                is_error=True,
            )
            return
        _render_logo_preview()
        page.update()

    def handle_remove_logo(_: object = None) -> None:
        logo_state["picked_source_path"] = None
        logo_state["picked_bytes"] = None
        logo_state["picked_filename"] = None
        logo_state["remove_existing"] = True
        _render_logo_preview()
        page.update()

    def _render_logo_preview() -> None:
        preview_src = _current_logo_src()
        buttons: list[ft.Control] = [
            ft.OutlinedButton(
                content="Choose logo" if preview_src is None else "Replace logo",
                icon=ft.Icons.ADD_PHOTO_ALTERNATE,
                on_click=handle_pick_logo,
            )
        ]
        controls: list[ft.Control] = []
        if preview_src is not None:
            controls.append(
                ft.Container(
                    width=96,
                    height=96,
                    border_radius=ft.BorderRadius.all(10),
                    clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    content=ft.Image(
                        src=preview_src,
                        width=96,
                        height=96,
                        fit=ft.BoxFit.COVER,
                    ),
                )
            )
            buttons.append(
                ft.TextButton(
                    content="Remove logo",
                    icon=ft.Icons.CLOSE,
                    on_click=handle_remove_logo,
                )
            )
        controls.append(ft.Row(spacing=8, controls=buttons))
        logo_preview_container.controls = controls

    _render_logo_preview()

    async def handle_save(_: object = None) -> None:
        target_roaster_id = existing.id if existing else new_id()
        copied_logo_rel_path: str | None = None
        previous_logo_rel = existing.logo_rel_path if existing else None
        previous_logo_bytes = (
            storage.read_photo_bytes(previous_logo_rel) if previous_logo_rel else None
        )
        roaster_mutated = False

        try:
            # Validate name before writing logo files
            Roaster(
                id=target_roaster_id,
                name=name_field.value or "",
                location=location_field.value,
                website=website_field.value,
                notes=notes_field.value,
            )

            picked_bytes = logo_state["picked_bytes"]
            picked_filename = logo_state["picked_filename"]
            picked_source = logo_state["picked_source_path"]
            if isinstance(picked_bytes, bytes) and picked_bytes:
                filename = picked_filename if isinstance(picked_filename, str) else "logo.png"
                copied_logo_rel_path = storage.save_logo_bytes(
                    picked_bytes, filename, target_roaster_id
                )
                await storage.persist_photo(copied_logo_rel_path, picked_bytes)
                logo_rel_path: str | None = copied_logo_rel_path
            elif isinstance(picked_source, str) and picked_source:
                copied_logo_rel_path = storage.save_logo(picked_source, target_roaster_id)
                saved_bytes = storage.read_photo_bytes(copied_logo_rel_path)
                if saved_bytes is not None:
                    await storage.persist_photo(copied_logo_rel_path, saved_bytes)
                logo_rel_path = copied_logo_rel_path
            elif logo_state["remove_existing"]:
                logo_rel_path = None
            else:
                raw_existing = logo_state["existing_rel_path"]
                logo_rel_path = raw_existing if isinstance(raw_existing, str) else None

            now = utc_now_iso()
            roaster = Roaster(
                id=target_roaster_id,
                name=name_field.value or "",
                location=location_field.value,
                logo_rel_path=logo_rel_path,
                website=website_field.value,
                notes=notes_field.value,
                created_at=existing.created_at if existing else now,
            )

            removed_logo: str | None = None
            if existing is not None:
                saved, removed_logo = db.update_roaster(roaster)
                roaster_mutated = True
            else:
                saved = db.create_roaster(roaster)
                roaster_mutated = True

            await db.persist()

            if removed_logo:
                storage.delete_photo(removed_logo)
                await storage.remove_persisted_photos([removed_logo])

        except (ValueError, FileNotFoundError, OSError) as exc:
            if roaster_mutated:
                if existing is not None:
                    db.update_roaster(existing)
                else:
                    db.delete_roaster(target_roaster_id)
            if copied_logo_rel_path:
                if (
                    previous_logo_rel is not None
                    and previous_logo_rel == copied_logo_rel_path
                    and previous_logo_bytes is not None
                ):
                    storage.save_logo_bytes(
                        previous_logo_bytes,
                        Path(previous_logo_rel).name,
                        target_roaster_id,
                    )
                    with contextlib.suppress(OSError):
                        await storage.persist_photo(previous_logo_rel, previous_logo_bytes)
                else:
                    storage.delete_photo(copied_logo_rel_path)
                    await storage.remove_persisted_photos([copied_logo_rel_path])
            show_snack(page, str(exc), is_error=True)
            return

        page.pop_dialog()
        show_snack(page, "Roaster updated" if existing is not None else "Roaster added")
        on_saved(saved)

    dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text("Edit roaster" if existing is not None else "New roaster"),
        content=ft.Container(
            width=420,
            content=ft.Column(
                tight=True,
                scroll=ft.ScrollMode.AUTO,
                spacing=10,
                controls=[
                    name_field,
                    location_field,
                    website_field,
                    notes_field,
                    logo_preview_container,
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


def open_origin_dialog(
    page: ft.Page,
    db: JournalRepository,
    *,
    existing: Origin | None = None,
    on_saved: Callable[[Origin], None],
) -> ft.AlertDialog:
    """Open a modal dialog to create or edit an Origin."""
    country_field = ft.TextField(
        label="Country *",
        value=existing.country if existing else "",
        hint_text="e.g., Ethiopia, Colombia",
    )
    region_field = ft.TextField(
        label="Region",
        value=existing.region if existing and existing.region else "",
        hint_text="e.g., Yirgacheffe, Huila",
    )
    producer_field = ft.TextField(
        label="Producer / Farm",
        value=existing.producer if existing and existing.producer else "",
        hint_text="e.g., Worka Sakaro",
    )
    altitude_field = ft.TextField(
        label="Altitude",
        value=existing.altitude if existing and existing.altitude else "",
        hint_text="e.g., 1900-2100 m",
    )
    notes_field = ft.TextField(
        label="Notes",
        value=existing.notes if existing and existing.notes else "",
        multiline=True,
        min_lines=2,
        max_lines=4,
    )

    async def handle_save(_: object = None) -> None:
        origin_mutated = False
        try:
            now = utc_now_iso()
            origin = Origin(
                id=existing.id if existing else new_id(),
                country=country_field.value or "",
                region=region_field.value,
                producer=producer_field.value,
                altitude=altitude_field.value,
                notes=notes_field.value,
                created_at=existing.created_at if existing else now,
            )
            saved = db.update_origin(origin) if existing is not None else db.create_origin(origin)
            origin_mutated = True
            await db.persist()
        except (ValueError, OSError) as exc:
            if origin_mutated:
                if existing is not None:
                    db.update_origin(existing)
                else:
                    db.delete_origin(origin.id)
            show_snack(page, str(exc), is_error=True)
            return

        page.pop_dialog()
        show_snack(page, "Origin updated" if existing is not None else "Origin added")
        on_saved(saved)

    dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text("Edit origin" if existing is not None else "New origin"),
        content=ft.Container(
            width=420,
            content=ft.Column(
                tight=True,
                scroll=ft.ScrollMode.AUTO,
                spacing=10,
                controls=[
                    country_field,
                    region_field,
                    producer_field,
                    altitude_field,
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
    return dialog
