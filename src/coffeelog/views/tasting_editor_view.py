"""Create/edit view for a tasting entry (with optional inline coffee creation)."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from pathlib import Path

import flet as ft

from coffeelog.db import JournalRepository
from coffeelog.models import (
    BREW_METHODS,
    CONTEXT_LABELS,
    CONTEXT_TYPES,
    ROAST_LEVELS,
    Coffee,
    FlavourSelection,
    TastingEntry,
    new_id,
    utc_now_iso,
)
from coffeelog.storage import PhotoStorage, validate_photo_extension
from coffeelog.taxonomy import FlavourTaxonomy
from coffeelog.views._widgets import responsive_body, show_snack


def build_tasting_editor_view(
    page: ft.Page,
    db: JournalRepository,
    storage: PhotoStorage,
    taxonomy: FlavourTaxonomy,
    file_picker: ft.FilePicker,
    *,
    route: str,
    tasting_id: str | None = None,
    preselected_coffee_id: str | None = None,
    on_saved: Callable[[str], None],
    on_cancel: Callable[[], None],
) -> ft.View:
    """Build the create/edit tasting form view."""
    existing = db.get_tasting(tasting_id) if tasting_id else None
    is_editing = existing is not None
    coffees = db.list_coffees()
    saved_places = db.list_place_labels()

    # ------------------------------------------------------------------
    # Coffee selector / inline new coffee creation
    # ------------------------------------------------------------------
    creating_new_coffee = not coffees
    if existing is not None:
        initial_coffee_id = existing.coffee_id
    elif preselected_coffee_id and any(c.id == preselected_coffee_id for c in coffees):
        initial_coffee_id = preselected_coffee_id
    else:
        initial_coffee_id = coffees[0].id if coffees else None

    coffee_dropdown = ft.Dropdown(
        label="Coffee *",
        value=initial_coffee_id,
        expand=True,
        options=[
            ft.DropdownOption(
                key=coffee.id,
                text=f"{coffee.name} ({coffee.roaster})" if coffee.roaster else coffee.name,
            )
            for coffee in coffees
        ],
    )
    new_coffee_name = ft.TextField(label="Coffee name *", hint_text="e.g., Ethiopia Worka Sakaro")
    new_coffee_roaster = ft.TextField(label="Roaster", hint_text="Optional")
    new_coffee_origin = ft.TextField(label="Origin", hint_text="Optional")
    new_coffee_process = ft.TextField(label="Process", hint_text="Optional (washed, natural, ...)")
    new_coffee_roast = ft.Dropdown(
        label="Roast level",
        options=[ft.DropdownOption(key=level, text=level) for level in ROAST_LEVELS],
    )

    new_coffee_section = ft.Column(
        spacing=8,
        visible=creating_new_coffee,
        controls=[
            new_coffee_name,
            new_coffee_roaster,
            ft.Row(
                spacing=8,
                controls=[
                    ft.Container(expand=True, content=new_coffee_origin),
                    ft.Container(expand=True, content=new_coffee_process),
                ],
            ),
            new_coffee_roast,
        ],
    )
    coffee_picker_section = ft.Column(
        spacing=8,
        visible=not creating_new_coffee,
        controls=[coffee_dropdown],
    )

    toggle_coffee_btn = ft.TextButton(
        content="Use existing coffee" if creating_new_coffee else "+ New coffee",
        visible=bool(coffees),
    )

    def handle_toggle_coffee(_: object = None) -> None:
        nonlocal creating_new_coffee
        creating_new_coffee = not creating_new_coffee
        new_coffee_section.visible = creating_new_coffee
        coffee_picker_section.visible = not creating_new_coffee
        toggle_coffee_btn.content = "Use existing coffee" if creating_new_coffee else "+ New coffee"
        page.update()

    toggle_coffee_btn.on_click = handle_toggle_coffee

    # ------------------------------------------------------------------
    # Preparation context & place label (no GPS)
    # ------------------------------------------------------------------
    selected_context: list[str] = [existing.context_type if existing else "home"]
    context_control = ft.SegmentedButton(
        allow_multiple_selection=False,
        allow_empty_selection=False,
        selected={selected_context[0]},
        segments=[ft.Segment(value=ctx, label=CONTEXT_LABELS[ctx]) for ctx in CONTEXT_TYPES],
    )

    def handle_context_change(e: ft.Event[ft.SegmentedButton]) -> None:
        if e.control.selected:
            selected_context[0] = next(iter(e.control.selected))

    context_control.on_change = handle_context_change

    brew_dropdown = ft.Dropdown(
        label="Brew method",
        value=existing.brew_method if existing else None,
        hint_text="Optional",
        options=[ft.DropdownOption(key=method, text=method) for method in BREW_METHODS],
    )
    prep_notes_field = ft.TextField(
        label="Preparation notes",
        value=existing.prep_notes if existing and existing.prep_notes else "",
        hint_text="e.g., 15g / 250g V60, 93°C or flat white",
        multiline=True,
        min_lines=1,
        max_lines=3,
    )
    place_field = ft.TextField(
        label="Place label *",
        value=existing.place_label if existing else "",
        hint_text="e.g., Home, Bonanza Café",
    )

    place_chips_row = ft.Row(
        wrap=True,
        spacing=6,
        run_spacing=6,
        visible=bool(saved_places),
        controls=[
            ft.Chip(
                label=label,
                on_click=lambda _, text=label: _set_place(text),
            )
            for label in saved_places
        ],
    )

    def _set_place(value: str) -> None:
        place_field.value = value
        page.update()

    # ------------------------------------------------------------------
    # Rating selector (1-5)
    # ------------------------------------------------------------------
    rating_state = {"value": existing.rating if existing else 3}
    rating_label = ft.Text(f"{rating_state['value']} / 5", weight=ft.FontWeight.W_600)
    star_buttons: list[ft.IconButton] = []

    def _refresh_stars() -> None:
        current = rating_state["value"]
        for idx, btn in enumerate(star_buttons, start=1):
            btn.icon = ft.Icons.STAR_ROUNDED if idx <= current else ft.Icons.STAR_OUTLINE_ROUNDED
            btn.icon_color = ft.Colors.AMBER if idx <= current else ft.Colors.OUTLINE_VARIANT
        rating_label.value = f"{current} / 5"

    def _set_rating(value: int) -> None:
        rating_state["value"] = value
        _refresh_stars()
        page.update()

    for idx in range(1, 6):
        star_buttons.append(
            ft.IconButton(
                icon=ft.Icons.STAR_ROUNDED,
                icon_size=30,
                tooltip=f"Rate {idx} out of 5",
                on_click=lambda _, val=idx: _set_rating(val),
            )
        )
    _refresh_stars()

    # ------------------------------------------------------------------
    # Flavour taxonomy category drill-down chips
    # ------------------------------------------------------------------
    selected_flavours: dict[tuple[str, str, str], FlavourSelection] = {
        item.identity: item for item in (existing.flavours if existing else ())
    }
    active_category_key = {"value": taxonomy.categories[0].key if taxonomy.categories else ""}
    category_row = ft.Row(wrap=True, spacing=6, run_spacing=6)
    descriptor_row = ft.Row(wrap=True, spacing=6, run_spacing=6)
    selected_summary_text = ft.Text("", size=12, color=ft.Colors.ON_SURFACE_VARIANT)

    def _toggle_descriptor(selection: FlavourSelection) -> None:
        if selection.identity in selected_flavours:
            del selected_flavours[selection.identity]
        else:
            selected_flavours[selection.identity] = selection
        _render_flavours()
        page.update()

    def _select_category(cat_key: str) -> None:
        active_category_key["value"] = cat_key
        _render_flavours()
        page.update()

    def _render_flavours() -> None:
        category_row.controls = [
            ft.Chip(
                label=category.label,
                selected=category.key == active_category_key["value"],
                on_click=lambda _, ck=category.key: _select_category(ck),
            )
            for category in taxonomy.categories
        ]
        current_cat = taxonomy.get_category(active_category_key["value"])
        if current_cat is None:
            descriptor_row.controls = []
        else:
            descriptor_row.controls = [
                ft.Chip(
                    label=desc.label,
                    selected=desc.to_selection().identity in selected_flavours,
                    on_click=lambda _, d=desc: _toggle_descriptor(d.to_selection()),
                )
                for desc in current_cat.descriptors
            ]
        if selected_flavours:
            labels = ", ".join(item.descriptor_label for item in selected_flavours.values())
            selected_summary_text.value = f"Selected ({len(selected_flavours)}): {labels}"
        else:
            selected_summary_text.value = "No flavour notes selected yet."

    _render_flavours()

    # ------------------------------------------------------------------
    # Free-text impressions
    # ------------------------------------------------------------------
    impressions_field = ft.TextField(
        label="Impressions",
        value=existing.impressions if existing and existing.impressions else "",
        hint_text="Aroma, balance, finish, anything worth remembering...",
        multiline=True,
        min_lines=3,
        max_lines=6,
    )

    # ------------------------------------------------------------------
    # Optional photo picker (single image, path- or bytes-backed)
    # ------------------------------------------------------------------
    photo_state: dict[str, object] = {
        "existing_rel_path": existing.photo_rel_path if existing else None,
        "picked_source_path": None,
        "picked_bytes": None,
        "picked_filename": None,
        "remove_existing": False,
    }
    photo_preview_container = ft.Column(spacing=8)

    def _current_preview_src() -> bytes | str | None:
        picked_bytes = photo_state["picked_bytes"]
        if isinstance(picked_bytes, bytes) and picked_bytes:
            return picked_bytes
        picked_path = photo_state["picked_source_path"]
        if isinstance(picked_path, str) and picked_path:
            candidate = Path(picked_path)
            if candidate.is_file():
                return str(candidate)
        if not photo_state["remove_existing"]:
            rel = photo_state["existing_rel_path"]
            if isinstance(rel, str):
                stored_bytes = storage.read_photo_bytes(rel)
                if stored_bytes is not None:
                    return stored_bytes
                resolved = storage.resolve_photo_path(rel)
                if resolved is not None and resolved.is_file():
                    return str(resolved)
        return None

    async def handle_pick_photo(_: object = None) -> None:
        try:
            files = await file_picker.pick_files(
                dialog_title="Select tasting photo",
                file_type=ft.FilePickerFileType.IMAGE,
                allow_multiple=False,
                with_data=True,
            )
        except Exception as exc:
            show_snack(page, f"Could not open photo picker: {exc}", is_error=True)
            return
        if not files:
            return
        picked_file = files[0]
        if picked_file.bytes is not None:
            filename = picked_file.name or "photo.jpg"
            try:
                validate_photo_extension(filename)
                validate_size = getattr(storage, "validate_photo_size", None)
                if callable(validate_size):
                    validate_size(picked_file.bytes)
                elif not picked_file.bytes:
                    raise ValueError("Selected photo is empty.")
            except ValueError as exc:
                show_snack(page, str(exc), is_error=True)
                return
            photo_state["picked_bytes"] = picked_file.bytes
            photo_state["picked_filename"] = filename
            photo_state["picked_source_path"] = None
            photo_state["remove_existing"] = False
        elif picked_file.path:
            photo_state["picked_source_path"] = picked_file.path
            photo_state["picked_bytes"] = None
            photo_state["picked_filename"] = None
            photo_state["remove_existing"] = False
        else:
            show_snack(
                page,
                "Selected photo data is unavailable on this platform.",
                is_error=True,
            )
            return
        _render_photo_preview()
        page.update()

    def handle_remove_photo(_: object = None) -> None:
        photo_state["picked_source_path"] = None
        photo_state["picked_bytes"] = None
        photo_state["picked_filename"] = None
        photo_state["remove_existing"] = True
        _render_photo_preview()
        page.update()

    def _render_photo_preview() -> None:
        preview_src = _current_preview_src()
        buttons: list[ft.Control] = [
            ft.OutlinedButton(
                content="Choose photo" if preview_src is None else "Replace photo",
                icon=ft.Icons.ADD_A_PHOTO,
                on_click=handle_pick_photo,
            )
        ]
        controls: list[ft.Control] = []
        if preview_src is not None:
            controls.append(
                ft.Container(
                    border_radius=ft.BorderRadius.all(12),
                    clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                    content=ft.Image(
                        src=preview_src,
                        height=200,
                        fit=ft.BoxFit.COVER,
                        error_content=ft.Container(
                            height=120,
                            alignment=ft.Alignment.CENTER,
                            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                            content=ft.Icon(ft.Icons.BROKEN_IMAGE),
                        ),
                    ),
                )
            )
            buttons.append(
                ft.TextButton(
                    content="Remove photo",
                    icon=ft.Icons.CLOSE,
                    on_click=handle_remove_photo,
                )
            )
        controls.append(ft.Row(spacing=8, controls=buttons))
        photo_preview_container.controls = controls

    _render_photo_preview()

    # ------------------------------------------------------------------
    # Save handler
    # ------------------------------------------------------------------
    async def handle_save(_: object = None) -> None:
        target_tasting_id = existing.id if existing else new_id()
        created_coffee: Coffee | None = None
        copied_photo_rel_path: str | None = None
        previous_photo_rel = existing.photo_rel_path if existing else None
        previous_photo_bytes = (
            storage.read_photo_bytes(previous_photo_rel) if previous_photo_rel else None
        )
        tasting_mutated = False

        try:
            if creating_new_coffee:
                coffee_to_create = Coffee(
                    name=new_coffee_name.value or "",
                    roaster=new_coffee_roaster.value,
                    origin=new_coffee_origin.value,
                    process=new_coffee_process.value,
                    roast_level=new_coffee_roast.value,
                )
                created_coffee = db.create_coffee(coffee_to_create)
                coffee_id = created_coffee.id
            else:
                if not coffee_dropdown.value:
                    raise ValueError("Please select a coffee or add a new one.")
                coffee_id = coffee_dropdown.value

            picked_bytes = photo_state["picked_bytes"]
            picked_filename = photo_state["picked_filename"]
            picked_source = photo_state["picked_source_path"]
            if isinstance(picked_bytes, bytes) and picked_bytes:
                filename = picked_filename if isinstance(picked_filename, str) else "photo.jpg"
                copied_photo_rel_path = storage.save_photo_bytes(
                    picked_bytes, filename, target_tasting_id
                )
                await storage.persist_photo(copied_photo_rel_path, picked_bytes)
                photo_rel_path: str | None = copied_photo_rel_path
            elif isinstance(picked_source, str) and picked_source:
                copied_photo_rel_path = storage.save_photo(picked_source, target_tasting_id)
                saved_bytes = storage.read_photo_bytes(copied_photo_rel_path)
                if saved_bytes is not None:
                    await storage.persist_photo(copied_photo_rel_path, saved_bytes)
                photo_rel_path = copied_photo_rel_path
            elif photo_state["remove_existing"]:
                photo_rel_path = None
            else:
                raw_existing = photo_state["existing_rel_path"]
                photo_rel_path = raw_existing if isinstance(raw_existing, str) else None

            now = utc_now_iso()
            entry = TastingEntry(
                id=target_tasting_id,
                coffee_id=coffee_id,
                tasted_at=existing.tasted_at if existing else now,
                place_label=place_field.value or "",
                context_type=selected_context[0],
                brew_method=brew_dropdown.value,
                prep_notes=prep_notes_field.value,
                rating=int(rating_state["value"]),
                impressions=impressions_field.value,
                photo_rel_path=photo_rel_path,
                flavours=tuple(selected_flavours.values()),
                created_at=existing.created_at if existing else now,
            )

            removed_photo: str | None = None
            if existing is not None:
                _updated, removed_photo = db.update_tasting(entry)
                tasting_mutated = True
            else:
                db.create_tasting(entry)
                tasting_mutated = True

            await db.persist()

            if removed_photo:
                storage.delete_photo(removed_photo)
                await storage.remove_persisted_photos([removed_photo])

            show_snack(page, "Tasting updated" if existing is not None else "Tasting saved")

        except (ValueError, FileNotFoundError, OSError) as exc:
            if tasting_mutated:
                if existing is not None:
                    db.update_tasting(existing)
                else:
                    db.delete_tasting(target_tasting_id)
            if copied_photo_rel_path:
                if (
                    previous_photo_rel is not None
                    and previous_photo_rel == copied_photo_rel_path
                    and previous_photo_bytes is not None
                ):
                    storage.save_photo_bytes(
                        previous_photo_bytes,
                        Path(previous_photo_rel).name,
                        target_tasting_id,
                    )
                    with contextlib.suppress(OSError):
                        await storage.persist_photo(previous_photo_rel, previous_photo_bytes)
                else:
                    storage.delete_photo(copied_photo_rel_path)
                    await storage.remove_persisted_photos([copied_photo_rel_path])
            if created_coffee is not None:
                db.delete_coffee(created_coffee.id)
            show_snack(page, str(exc), is_error=True)
            return

        on_saved(entry.id)

    form_controls: list[ft.Control] = [
        ft.Card(
            content=ft.Container(
                padding=ft.Padding.all(14),
                content=ft.Column(
                    spacing=8,
                    controls=[
                        ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            controls=[
                                ft.Text("Coffee", size=15, weight=ft.FontWeight.W_600),
                                toggle_coffee_btn,
                            ],
                        ),
                        coffee_picker_section,
                        new_coffee_section,
                    ],
                ),
            )
        ),
        ft.Card(
            content=ft.Container(
                padding=ft.Padding.all(14),
                content=ft.Column(
                    spacing=10,
                    controls=[
                        ft.Text("Preparation & Place", size=15, weight=ft.FontWeight.W_600),
                        context_control,
                        brew_dropdown,
                        prep_notes_field,
                        place_field,
                        place_chips_row,
                    ],
                ),
            )
        ),
        ft.Card(
            content=ft.Container(
                padding=ft.Padding.all(14),
                content=ft.Column(
                    spacing=8,
                    controls=[
                        ft.Text("Overall Rating", size=15, weight=ft.FontWeight.W_600),
                        ft.Row(
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            spacing=2,
                            controls=[*star_buttons, rating_label],
                        ),
                    ],
                ),
            )
        ),
        ft.Card(
            content=ft.Container(
                padding=ft.Padding.all(14),
                content=ft.Column(
                    spacing=8,
                    controls=[
                        ft.Text("Flavour Notes", size=15, weight=ft.FontWeight.W_600),
                        category_row,
                        ft.Divider(height=1),
                        descriptor_row,
                        selected_summary_text,
                    ],
                ),
            )
        ),
        ft.Card(
            content=ft.Container(
                padding=ft.Padding.all(14),
                content=ft.Column(
                    spacing=10,
                    controls=[
                        ft.Text("Impressions & Photo", size=15, weight=ft.FontWeight.W_600),
                        impressions_field,
                        photo_preview_container,
                    ],
                ),
            )
        ),
        ft.Row(
            alignment=ft.MainAxisAlignment.END,
            spacing=8,
            controls=[
                ft.TextButton(content="Cancel", on_click=lambda _: on_cancel()),
                ft.FilledButton(content="Save tasting", icon=ft.Icons.CHECK, on_click=handle_save),
            ],
        ),
    ]

    return ft.View(
        route=route,
        scroll=ft.ScrollMode.AUTO,
        appbar=ft.AppBar(
            title=ft.Text("Edit tasting" if is_editing else "Log tasting"),
            actions=[
                ft.TextButton(content="Save", on_click=handle_save),
            ],
        ),
        controls=[responsive_body(ft.Column(spacing=12, controls=form_controls))],
    )
