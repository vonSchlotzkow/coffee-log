"""Create/edit view for a tasting entry (with inline coffee & preparation creation)."""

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
    MILK_OPTIONS,
    SERVING_TEMPERATURES,
    Coffee,
    FlavourSelection,
    Preparation,
    TastingEntry,
    new_id,
    serving_styles_for_brew_method,
    utc_now_iso,
)
from coffeelog.storage import PhotoStorage, validate_photo_extension
from coffeelog.taxonomy import FlavourTaxonomy
from coffeelog.views._widgets import responsive_body, show_snack
from coffeelog.views.coffee_editor_view import CoffeeMetadataForm
from coffeelog.views.preparation_dialogs import open_preparation_dialog

_NO_PREPARATION_KEY = "__none__"


def _merge_unique(primary: tuple[str, ...], extra: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item in (*primary, *extra):
        cleaned = (item or "").strip()
        if not cleaned:
            continue
        key = cleaned.casefold()
        if key not in seen:
            seen.add(key)
            ordered.append(cleaned)
    return ordered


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
    roasters_by_id = {roaster.id: roaster for roaster in db.list_roasters()}
    saved_places = db.list_place_labels()
    saved_brew_methods = db.list_brew_methods()
    saved_serving_styles = db.list_serving_styles()
    saved_milk_options = db.list_milk_options()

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

    def _coffee_option_label(coffee: Coffee) -> str:
        roaster = roasters_by_id.get(coffee.roaster_id) if coffee.roaster_id else None
        return f"{coffee.name} ({roaster.name})" if roaster else coffee.name

    coffee_dropdown = ft.Dropdown(
        label="Coffee *",
        value=initial_coffee_id,
        expand=True,
        options=[
            ft.DropdownOption(key=coffee.id, text=_coffee_option_label(coffee))
            for coffee in coffees
        ],
    )

    inline_coffee_form = CoffeeMetadataForm(
        page,
        db,
        storage,
        file_picker,
        include_notes=False,
    )
    new_coffee_section = ft.Column(
        spacing=8,
        visible=creating_new_coffee,
        controls=[inline_coffee_form.container],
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
    # Preparation setup, brew method, serving style, modifiers & place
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

    preparations_by_id: dict[str, Preparation] = {}
    prep_dropdown = ft.Dropdown(
        label="Preparation setup (optional)",
        value=existing.preparation_id
        if existing and existing.preparation_id
        else _NO_PREPARATION_KEY,
        expand=True,
    )
    brew_method_field = ft.TextField(
        label="Brew method",
        value=existing.brew_method if existing and existing.brew_method else "",
        hint_text="e.g., Espresso, Pour-over, Moka pot",
    )
    serving_style_field = ft.TextField(
        label="Serving style",
        value=existing.serving_style if existing and existing.serving_style else "",
        hint_text="e.g., Espresso, Cappuccino, Latte macchiato, Black",
    )
    serving_primary_row = ft.Row(wrap=True, spacing=6, run_spacing=6)
    serving_secondary_row = ft.Row(wrap=True, spacing=6, run_spacing=6, visible=False)
    show_more_styles = {"value": False}
    toggle_more_styles_btn = ft.TextButton(content="More serving styles", visible=False)

    def _refresh_serving_chips() -> None:
        primary, secondary = serving_styles_for_brew_method(
            brew_method_field.value,
            custom_styles=saved_serving_styles,
        )
        serving_primary_row.controls = [
            ft.Chip(
                label=style,
                on_click=lambda _, value=style: _set_serving_style(value),
            )
            for style in primary
        ]
        serving_secondary_row.controls = [
            ft.Chip(
                label=style,
                on_click=lambda _, value=style: _set_serving_style(value),
            )
            for style in secondary
        ]
        toggle_more_styles_btn.visible = bool(secondary)
        serving_secondary_row.visible = bool(secondary) and show_more_styles["value"]
        toggle_more_styles_btn.content = (
            "Hide extra styles" if show_more_styles["value"] else "More serving styles"
        )

    def _toggle_more_styles(_: object = None) -> None:
        show_more_styles["value"] = not show_more_styles["value"]
        _refresh_serving_chips()
        page.update()

    toggle_more_styles_btn.on_click = _toggle_more_styles

    def _set_serving_style(value: str) -> None:
        serving_style_field.value = value
        page.update()

    def _refresh_preparations(*, select_id: str | None = None) -> None:
        preparations_by_id.clear()
        preps = db.list_preparations()
        for prep in preps:
            preparations_by_id[prep.id] = prep
        options: list[ft.DropdownOption] = [
            ft.DropdownOption(key=_NO_PREPARATION_KEY, text="None (brew method only)"),
            *(
                ft.DropdownOption(
                    key=prep.id,
                    text=f"{prep.name} ({prep.brew_method})",
                )
                for prep in preps
            ),
        ]
        prep_dropdown.options = options
        valid_keys = {opt.key for opt in options}
        if select_id and select_id in valid_keys:
            prep_dropdown.value = select_id
        else:
            prep_dropdown.value = _NO_PREPARATION_KEY

    def _handle_prep_change(_: object = None) -> None:
        selected_id = prep_dropdown.value
        if selected_id and selected_id != _NO_PREPARATION_KEY:
            prep = preparations_by_id.get(selected_id)
            if prep is not None:
                brew_method_field.value = prep.brew_method
                _refresh_serving_chips()
                page.update()

    prep_dropdown.on_select = _handle_prep_change

    def _clear_divergent_preparation() -> None:
        selected_id = prep_dropdown.value
        if not selected_id or selected_id == _NO_PREPARATION_KEY:
            return
        prep = preparations_by_id.get(selected_id)
        if prep is None:
            prep_dropdown.value = _NO_PREPARATION_KEY
            return
        current_brew = (brew_method_field.value or "").strip()
        if current_brew.casefold() != prep.brew_method.casefold():
            prep_dropdown.value = _NO_PREPARATION_KEY

    def _set_brew_method(value: str) -> None:
        brew_method_field.value = value
        _clear_divergent_preparation()
        _refresh_serving_chips()
        page.update()

    def _on_brew_method_change(_: object = None) -> None:
        _clear_divergent_preparation()
        _refresh_serving_chips()
        page.update()

    brew_method_field.on_change = _on_brew_method_change

    def _open_new_preparation(_: object = None) -> None:
        def _on_saved(prep: Preparation) -> None:
            _refresh_preparations(select_id=prep.id)
            brew_method_field.value = prep.brew_method
            _refresh_serving_chips()
            page.update()

        open_preparation_dialog(
            page,
            db,
            storage,
            file_picker,
            on_saved=_on_saved,
        )

    new_prep_btn = ft.TextButton(content="+ New setup", on_click=_open_new_preparation)
    _refresh_preparations(select_id=prep_dropdown.value)

    brew_chips_row = ft.Row(
        wrap=True,
        spacing=6,
        run_spacing=6,
        controls=[
            ft.Chip(
                label=method,
                on_click=lambda _, value=method: _set_brew_method(value),
            )
            for method in _merge_unique(BREW_METHODS, saved_brew_methods)
        ],
    )
    _refresh_serving_chips()

    # Optional temperature (Hot / Iced) and milk modifiers
    selected_temperature: dict[str, str | None] = {
        "value": existing.temperature if existing else None
    }
    temperature_chips_row = ft.Row(wrap=True, spacing=6, run_spacing=6)

    def _toggle_temperature(temp: str) -> None:
        selected_temperature["value"] = None if selected_temperature["value"] == temp else temp
        _render_temperature_chips()
        page.update()

    def _render_temperature_chips() -> None:
        temperature_chips_row.controls = [
            ft.Chip(
                label=temp,
                leading=ft.Icon(
                    ft.Icons.WHATSHOT if temp == "Hot" else ft.Icons.AC_UNIT,
                    size=16,
                ),
                selected=selected_temperature["value"] == temp,
                on_click=lambda _, t=temp: _toggle_temperature(t),
            )
            for temp in SERVING_TEMPERATURES
        ]

    _render_temperature_chips()

    milk_field = ft.TextField(
        label="Milk (optional)",
        value=existing.milk if existing and existing.milk else "",
        hint_text="e.g., None, Dairy, Oat, Soy, Almond",
    )

    def _set_milk(value: str) -> None:
        milk_field.value = value
        page.update()

    milk_chips_row = ft.Row(
        wrap=True,
        spacing=6,
        run_spacing=6,
        controls=[
            ft.Chip(
                label=option,
                on_click=lambda _, value=option: _set_milk(value),
            )
            for option in _merge_unique(MILK_OPTIONS, saved_milk_options)
        ],
    )

    prep_notes_field = ft.TextField(
        label="Preparation notes",
        value=existing.prep_notes if existing and existing.prep_notes else "",
        hint_text="e.g., 15g / 250g V60, 93°C or extra shot",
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
                coffee_to_create = inline_coffee_form.build_coffee()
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

            raw_prep_id = prep_dropdown.value
            preparation_id = (
                None if not raw_prep_id or raw_prep_id == _NO_PREPARATION_KEY else raw_prep_id
            )
            brew_value = brew_method_field.value
            if preparation_id and not (brew_value or "").strip():
                linked_prep = preparations_by_id.get(preparation_id)
                if linked_prep is not None:
                    brew_value = linked_prep.brew_method

            now = utc_now_iso()
            entry = TastingEntry(
                id=target_tasting_id,
                coffee_id=coffee_id,
                tasted_at=existing.tasted_at if existing else now,
                place_label=place_field.value or "",
                context_type=selected_context[0],
                preparation_id=preparation_id,
                brew_method=brew_value,
                serving_style=serving_style_field.value,
                temperature=selected_temperature["value"],
                milk=milk_field.value,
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
                        ft.Text(
                            "Preparation, Serving & Place", size=15, weight=ft.FontWeight.W_600
                        ),
                        context_control,
                        ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            spacing=8,
                            controls=[prep_dropdown, new_prep_btn],
                        ),
                        brew_method_field,
                        brew_chips_row,
                        ft.Divider(height=1),
                        serving_style_field,
                        serving_primary_row,
                        toggle_more_styles_btn,
                        serving_secondary_row,
                        ft.Row(
                            spacing=8,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Text(
                                    "Temperature",
                                    size=13,
                                    color=ft.Colors.ON_SURFACE_VARIANT,
                                ),
                                temperature_chips_row,
                            ],
                        ),
                        milk_field,
                        milk_chips_row,
                        ft.Divider(height=1),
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
