"""Reusable coffee metadata form controls and dedicated coffee create/edit view."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from coffeelog.db import JournalRepository
from coffeelog.models import (
    PROCESS_METHODS,
    ROAST_LEVELS,
    Coffee,
    Origin,
    Roaster,
    new_id,
    utc_now_iso,
)
from coffeelog.storage import PhotoStorage
from coffeelog.views._widgets import responsive_body, show_snack
from coffeelog.views.metadata_dialogs import open_origin_dialog, open_roaster_dialog

_NO_ROASTER_KEY = "__none__"
_NO_ROAST_LEVEL_KEY = "__none__"


def _combined_process_options(db: JournalRepository) -> list[str]:
    """Return built-in PROCESS_METHODS plus any saved custom process values."""
    seen: dict[str, str] = {}
    ordered: list[str] = []
    for method in (*PROCESS_METHODS, *db.list_process_methods()):
        key = method.casefold()
        if key not in seen:
            seen[key] = method
            ordered.append(method)
    return ordered


class CoffeeMetadataForm:
    """Reusable coffee metadata inputs with inline roaster/origin creation and process chips."""

    def __init__(
        self,
        page: ft.Page,
        db: JournalRepository,
        storage: PhotoStorage,
        file_picker: ft.FilePicker,
        *,
        existing: Coffee | None = None,
        include_notes: bool = True,
    ) -> None:
        self._page = page
        self._db = db
        self._storage = storage
        self._file_picker = file_picker
        self._existing = existing

        self.name_field = ft.TextField(
            label="Coffee name *",
            value=existing.name if existing else "",
            hint_text="e.g., Ethiopia Worka Sakaro",
        )

        # Roaster picker + inline "+ New roaster" dialog
        self.roaster_dropdown = ft.Dropdown(
            label="Roaster",
            value=existing.roaster_id if existing and existing.roaster_id else _NO_ROASTER_KEY,
            expand=True,
        )
        self.new_roaster_btn = ft.TextButton(
            content="+ New roaster",
            on_click=self._open_new_roaster,
        )
        self._refresh_roasters(select_id=self.roaster_dropdown.value)

        # Multi-origin toggle chips + inline "+ New origin" dialog
        self.selected_origin_ids: list[str] = list(existing.origin_ids) if existing else []
        self.origins_chips_row = ft.Row(wrap=True, spacing=6, run_spacing=6)
        self.origins_empty_hint = ft.Text(
            "No origins saved yet. Add one or leave empty if unknown.",
            size=12,
            color=ft.Colors.ON_SURFACE_VARIANT,
        )
        self.new_origin_btn = ft.TextButton(
            content="+ New origin",
            on_click=self._open_new_origin,
        )
        self._refresh_origins()

        # Structured process field + preset & saved custom chips
        self.process_field = ft.TextField(
            label="Process / Fermentation",
            value=existing.process if existing and existing.process else "",
            hint_text="Optional (Washed, Natural, Honey, Anaerobic, ...)",
        )
        self.process_chips_row = ft.Row(
            wrap=True,
            spacing=6,
            run_spacing=6,
            controls=[
                ft.Chip(
                    label=method,
                    on_click=lambda _, value=method: self._set_process(value),
                )
                for method in _combined_process_options(db)
            ],
        )

        self.roast_dropdown = ft.Dropdown(
            label="Roast level",
            value=existing.roast_level
            if existing and existing.roast_level
            else _NO_ROAST_LEVEL_KEY,
            options=[
                ft.DropdownOption(key=_NO_ROAST_LEVEL_KEY, text="None"),
                *(ft.DropdownOption(key=level, text=level) for level in ROAST_LEVELS),
            ],
        )

        self.notes_field = ft.TextField(
            label="Notes",
            value=existing.notes if existing and existing.notes else "",
            multiline=True,
            min_lines=2,
            max_lines=4,
            visible=include_notes,
        )

        controls: list[ft.Control] = [
            self.name_field,
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=8,
                controls=[
                    self.roaster_dropdown,
                    self.new_roaster_btn,
                ],
            ),
            ft.Column(
                spacing=6,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Text(
                                "Origins (optional, pick multiple for blends)",
                                size=13,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                            ),
                            self.new_origin_btn,
                        ],
                    ),
                    self.origins_empty_hint,
                    self.origins_chips_row,
                ],
            ),
            self.process_field,
            self.process_chips_row,
            self.roast_dropdown,
        ]
        if include_notes:
            controls.append(self.notes_field)

        self.container = ft.Column(spacing=10, controls=controls)

    def _refresh_roasters(self, *, select_id: str | None = None) -> None:
        roasters = self._db.list_roasters()
        options: list[ft.DropdownOption] = [
            ft.DropdownOption(key=_NO_ROASTER_KEY, text="None"),
            *(
                ft.DropdownOption(
                    key=roaster.id,
                    text=f"{roaster.name} ({roaster.location})"
                    if roaster.location
                    else roaster.name,
                )
                for roaster in roasters
            ),
        ]
        self.roaster_dropdown.options = options
        valid_keys = {opt.key for opt in options}
        if select_id and select_id in valid_keys:
            self.roaster_dropdown.value = select_id
        else:
            self.roaster_dropdown.value = _NO_ROASTER_KEY

    def _refresh_origins(self) -> None:
        origins = self._db.list_origins()
        valid_ids = {origin.id for origin in origins}
        self.selected_origin_ids = [oid for oid in self.selected_origin_ids if oid in valid_ids]
        selected_set = set(self.selected_origin_ids)
        self.origins_empty_hint.visible = not origins
        self.origins_chips_row.visible = bool(origins)
        self.origins_chips_row.controls = [
            ft.Chip(
                label=origin.display_label,
                selected=origin.id in selected_set,
                on_click=lambda _, oid=origin.id: self._toggle_origin(oid),
            )
            for origin in origins
        ]

    def _toggle_origin(self, origin_id: str) -> None:
        if origin_id in self.selected_origin_ids:
            self.selected_origin_ids.remove(origin_id)
        else:
            self.selected_origin_ids.append(origin_id)
        self._refresh_origins()
        self._page.update()

    def _set_process(self, value: str) -> None:
        self.process_field.value = value
        self._page.update()

    def _open_new_roaster(self, _: object = None) -> None:
        def _on_saved(roaster: Roaster) -> None:
            self._refresh_roasters(select_id=roaster.id)
            self._page.update()

        open_roaster_dialog(
            self._page,
            self._db,
            self._storage,
            self._file_picker,
            on_saved=_on_saved,
        )

    def _open_new_origin(self, _: object = None) -> None:
        def _on_saved(origin: Origin) -> None:
            if origin.id not in self.selected_origin_ids:
                self.selected_origin_ids.append(origin.id)
            self._refresh_origins()
            self._page.update()

        open_origin_dialog(
            self._page,
            self._db,
            on_saved=_on_saved,
        )

    def build_coffee(self) -> Coffee:
        """Validate and construct a ``Coffee`` model from current form inputs."""
        raw_roaster = self.roaster_dropdown.value
        roaster_id = None if not raw_roaster or raw_roaster == _NO_ROASTER_KEY else raw_roaster
        raw_roast = self.roast_dropdown.value
        roast_level = None if not raw_roast or raw_roast == _NO_ROAST_LEVEL_KEY else raw_roast

        now = utc_now_iso()
        return Coffee(
            id=self._existing.id if self._existing else new_id(),
            name=self.name_field.value or "",
            roaster_id=roaster_id,
            origin_ids=tuple(self.selected_origin_ids),
            process=self.process_field.value,
            roast_level=roast_level,
            notes=self.notes_field.value if self.notes_field.visible else None,
            created_at=self._existing.created_at if self._existing else now,
        )


def build_coffee_editor_view(
    page: ft.Page,
    db: JournalRepository,
    storage: PhotoStorage,
    file_picker: ft.FilePicker,
    *,
    route: str,
    coffee_id: str | None = None,
    on_saved: Callable[[str], None],
    on_cancel: Callable[[], None],
) -> ft.View:
    """Build a dedicated create/edit coffee view (avoids nested modal dialogs)."""
    existing = db.get_coffee(coffee_id) if coffee_id else None
    is_editing = existing is not None
    if coffee_id and existing is None:
        return ft.View(
            route=route,
            appbar=ft.AppBar(title=ft.Text("Coffee not found")),
            controls=[
                responsive_body(
                    ft.Column(
                        spacing=12,
                        controls=[
                            ft.Text("This coffee no longer exists."),
                            ft.OutlinedButton(content="Back", on_click=lambda _: on_cancel()),
                        ],
                    )
                )
            ],
        )

    form = CoffeeMetadataForm(
        page,
        db,
        storage,
        file_picker,
        existing=existing,
        include_notes=True,
    )

    async def handle_save(_: object = None) -> None:
        mutated = False
        try:
            coffee = form.build_coffee()
            if existing is not None:
                db.update_coffee(coffee)
            else:
                db.create_coffee(coffee)
            mutated = True
            await db.persist()
        except (ValueError, OSError) as exc:
            if mutated:
                if existing is not None:
                    db.update_coffee(existing)
                else:
                    db.delete_coffee(coffee.id)
            show_snack(page, str(exc), is_error=True)
            return

        show_snack(page, "Coffee updated" if is_editing else "Coffee added")
        on_saved(coffee.id)

    return ft.View(
        route=route,
        scroll=ft.ScrollMode.AUTO,
        appbar=ft.AppBar(
            title=ft.Text("Edit coffee" if is_editing else "New coffee"),
            actions=[ft.TextButton(content="Save", on_click=handle_save)],
        ),
        controls=[
            responsive_body(
                ft.Column(
                    spacing=12,
                    controls=[
                        ft.Card(
                            content=ft.Container(
                                padding=ft.Padding.all(14),
                                content=form.container,
                            )
                        ),
                        ft.Row(
                            alignment=ft.MainAxisAlignment.END,
                            spacing=8,
                            controls=[
                                ft.TextButton(content="Cancel", on_click=lambda _: on_cancel()),
                                ft.FilledButton(
                                    content="Save coffee",
                                    icon=ft.Icons.CHECK,
                                    on_click=handle_save,
                                ),
                            ],
                        ),
                    ],
                )
            )
        ],
    )
