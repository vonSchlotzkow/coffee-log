from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import flet as ft

from coffeelog.db import CoffeeJournalDB
from coffeelog.models import Coffee, Origin, Roaster, TastingEntry
from coffeelog.release_notes import NoteCategory, ReleaseEntry, ReleaseNotes
from coffeelog.storage import AppStorage
from coffeelog.taxonomy import load_taxonomy
from coffeelog.views.coffee_detail_view import build_coffee_detail_view
from coffeelog.views.coffee_editor_view import build_coffee_editor_view
from coffeelog.views.journal_view import build_journal_view
from coffeelog.views.origin_detail_view import build_origin_detail_view
from coffeelog.views.preparation_detail_view import build_preparation_detail_view
from coffeelog.views.preparations_view import build_preparations_view
from coffeelog.views.release_notes_dialog import build_release_notes_dialog
from coffeelog.views.roaster_detail_view import build_roaster_detail_view
from coffeelog.views.tasting_detail_view import build_tasting_detail_view
from coffeelog.views.tasting_editor_view import build_tasting_editor_view
from coffeelog.web_store import WebJournalRepository, WebPhotoStorage


def _make_fake_page() -> MagicMock:
    page = MagicMock(spec=ft.Page)
    page.views = []
    return page


def _collect_controls(
    root: ft.BaseControl | ft.View | ft.AlertDialog,
) -> tuple[dict[str, ft.TextField], dict[str, Any], list[ft.Image], list[ft.Chip]]:
    text_fields: dict[str, ft.TextField] = {}
    buttons: dict[str, Any] = {}
    images: list[ft.Image] = []
    chips: list[ft.Chip] = []

    def walk(control: ft.BaseControl) -> None:
        if isinstance(control, ft.TextField) and control.label:
            text_fields[str(control.label)] = control
        if isinstance(control, (ft.FilledButton, ft.TextButton, ft.OutlinedButton)) and isinstance(
            control.content, str
        ):
            buttons[control.content] = control
        if isinstance(control, ft.Image):
            images.append(control)
        if isinstance(control, ft.Chip):
            chips.append(control)
        for attr in ("content", "controls", "actions"):
            child = getattr(control, attr, None)
            if isinstance(child, list):
                for item in child:
                    if isinstance(item, ft.BaseControl):
                        walk(item)
            elif isinstance(child, ft.BaseControl):
                walk(child)

    if isinstance(root, ft.View):
        for ctrl in root.controls:
            walk(ctrl)
        if isinstance(root.appbar, ft.AppBar):
            for action in root.appbar.actions or []:
                walk(action)
    else:
        walk(root)
    return text_fields, buttons, images, chips


def _invoke_handler(handler: Any) -> Any:
    assert callable(handler)
    return handler(MagicMock())


def test_all_views_build_for_empty_and_populated_state(tmp_path: Path) -> None:
    storage = AppStorage(tmp_path / "data")
    storage.ensure_dirs()
    db = CoffeeJournalDB(storage.db_path)
    taxonomy = load_taxonomy()
    page = _make_fake_page()
    picker = ft.FilePicker()

    # Empty state across all 4 tabs
    for tab in (0, 1, 2, 3):
        view = build_journal_view(
            page,
            db,
            selected_tab=tab,
            on_tab_change=lambda _: None,
            on_open_tasting=lambda _: None,
            on_open_coffee=lambda _: None,
            on_new_tasting=lambda: None,
            storage=storage,
            on_open_roaster=lambda _: None,
            on_open_origin=lambda _: None,
            on_new_coffee=lambda: None,
            on_new_roaster=lambda: None,
            on_new_origin=lambda: None,
        )
        assert isinstance(view, ft.View)
        assert isinstance(view.navigation_bar, ft.NavigationBar)
        assert len(view.navigation_bar.destinations) == 4

    assert isinstance(
        build_tasting_editor_view(
            page,
            db,
            storage,
            taxonomy,
            picker,
            route="/tastings/new",
            on_saved=lambda _: None,
            on_cancel=lambda: None,
        ),
        ft.View,
    )

    # Populated state: roaster with logo, two origins, blend coffee, home + cafe tastings
    photo_src = tmp_path / "pour.jpg"
    photo_src.write_bytes(b"fake-jpg")
    photo_rel = storage.save_photo(photo_src, "tasting-home")

    logo_src = tmp_path / "logo.png"
    logo_src.write_bytes(b"\x89PNGlogo")
    logo_rel = storage.save_logo(logo_src, "roaster-barn")

    roaster = db.create_roaster(
        Roaster(id="roaster-barn", name="The Barn", location="Berlin", logo_rel_path=logo_rel)
    )
    ethiopia = db.create_origin(Origin(country="Ethiopia", region="Yirgacheffe"))
    colombia = db.create_origin(Origin(country="Colombia", region="Huila"))

    coffee = db.create_coffee(
        Coffee(
            name="Worka Blend",
            roaster_id=roaster.id,
            origin_ids=(ethiopia.id, colombia.id),
            process="Anaerobic",
        )
    )
    citrus = taxonomy.get_descriptor("fruity", "citrus")
    assert citrus is not None

    home_entry = db.create_tasting(
        TastingEntry(
            id="tasting-home",
            coffee_id=coffee.id,
            place_label="Home",
            context_type="home",
            brew_method="Pour-over",
            prep_notes="15g / 250g V60",
            rating=5,
            impressions="Vibrant citrus",
            photo_rel_path=photo_rel,
            flavours=(citrus.to_selection(),),
        )
    )
    cafe_entry = db.create_tasting(
        TastingEntry(
            id="tasting-cafe",
            coffee_id=coffee.id,
            place_label="Bonanza Café",
            context_type="cafe",
            brew_method="Espresso",
            rating=4,
            impressions="Sweet without photo",
        )
    )

    for view in (
        *(
            build_journal_view(
                page,
                db,
                selected_tab=tab,
                on_tab_change=lambda _: None,
                on_open_tasting=lambda _: None,
                on_open_coffee=lambda _: None,
                on_new_tasting=lambda: None,
                storage=storage,
                on_open_roaster=lambda _: None,
                on_open_origin=lambda _: None,
                on_new_coffee=lambda: None,
                on_new_roaster=lambda: None,
                on_new_origin=lambda: None,
            )
            for tab in (0, 1, 2, 3)
        ),
        build_coffee_detail_view(
            page,
            db,
            storage,
            coffee.id,
            on_back=lambda: None,
            on_refresh=lambda: None,
            on_open_tasting=lambda _: None,
            on_log_tasting=lambda _: None,
            on_edit=lambda _: None,
            on_open_roaster=lambda _: None,
            on_open_origin=lambda _: None,
        ),
        build_coffee_editor_view(
            page,
            db,
            storage,
            picker,
            route=f"/coffees/{coffee.id}/edit",
            coffee_id=coffee.id,
            on_saved=lambda _: None,
            on_cancel=lambda: None,
        ),
        build_roaster_detail_view(
            page,
            db,
            storage,
            picker,
            roaster.id,
            on_back=lambda: None,
            on_refresh=lambda: None,
            on_open_coffee=lambda _: None,
        ),
        build_origin_detail_view(
            page,
            db,
            ethiopia.id,
            on_back=lambda: None,
            on_refresh=lambda: None,
            on_open_coffee=lambda _: None,
        ),
        build_tasting_editor_view(
            page,
            db,
            storage,
            taxonomy,
            picker,
            route=f"/tastings/{home_entry.id}/edit",
            tasting_id=home_entry.id,
            on_saved=lambda _: None,
            on_cancel=lambda: None,
        ),
        build_tasting_detail_view(
            page,
            db,
            storage,
            home_entry.id,
            on_back=lambda: None,
            on_open_coffee=lambda _: None,
            on_edit=lambda _: None,
            on_open_roaster=lambda _: None,
            on_open_origin=lambda _: None,
        ),
        build_tasting_detail_view(
            page,
            db,
            storage,
            cafe_entry.id,
            on_back=lambda: None,
            on_open_coffee=lambda _: None,
            on_edit=lambda _: None,
            on_open_roaster=lambda _: None,
            on_open_origin=lambda _: None,
        ),
    ):
        assert isinstance(view, ft.View)


def test_roaster_and_origin_detail_edit_and_safe_unlink_delete(tmp_path: Path) -> None:
    async def _run() -> None:
        storage = AppStorage(tmp_path / "data")
        storage.ensure_dirs()
        db = CoffeeJournalDB(storage.db_path)
        page = _make_fake_page()
        picker = MagicMock(spec=ft.FilePicker)

        logo_bytes = b"\x89PNGbrand-logo"
        logo_rel = storage.save_logo_bytes(logo_bytes, "barn.png", "r-barn")
        roaster = db.create_roaster(
            Roaster(
                id="r-barn",
                name="The Barn",
                location="Berlin",
                logo_rel_path=logo_rel,
            )
        )
        ethiopia = db.create_origin(Origin(country="Ethiopia", region="Sidama"))
        brazil = db.create_origin(Origin(country="Brazil"))
        coffee = db.create_coffee(
            Coffee(
                name="House Espresso",
                roaster_id=roaster.id,
                origin_ids=(ethiopia.id, brazil.id),
            )
        )
        tasting = db.create_tasting(
            TastingEntry(
                coffee_id=coffee.id,
                place_label="Home",
                context_type="home",
                rating=5,
            )
        )

        refreshed: list[bool] = []
        backed: list[bool] = []
        roaster_view = build_roaster_detail_view(
            page,
            db,
            storage,
            picker,
            roaster.id,
            on_back=lambda: backed.append(True),
            on_refresh=lambda: refreshed.append(True),
            on_open_coffee=lambda _: None,
        )
        _, _, roaster_images, _ = _collect_controls(roaster_view)
        assert len(roaster_images) == 1
        assert roaster_images[0].src == logo_bytes

        # Edit roaster via AppBar edit action
        assert isinstance(roaster_view.appbar, ft.AppBar)
        assert roaster_view.appbar.actions is not None
        edit_roaster_btn, delete_roaster_btn = roaster_view.appbar.actions
        assert isinstance(edit_roaster_btn, ft.IconButton)
        assert isinstance(delete_roaster_btn, ft.IconButton)
        _invoke_handler(edit_roaster_btn.on_click)
        edit_dialog = page.show_dialog.call_args.args[0]
        assert isinstance(edit_dialog, ft.AlertDialog)
        r_fields, r_buttons, _, _ = _collect_controls(edit_dialog)
        r_fields["Location"].value = "Berlin, Germany"
        await r_buttons["Save"].on_click(MagicMock())
        updated_roaster = db.get_roaster(roaster.id)
        assert updated_roaster is not None
        assert updated_roaster.location == "Berlin, Germany"
        assert refreshed == [True]

        # Delete roaster via AppBar delete action -> unlinks coffee, removes logo, keeps tasting
        _invoke_handler(delete_roaster_btn.on_click)
        confirm_dlg = page.show_dialog.call_args.args[0]
        assert isinstance(confirm_dlg, ft.AlertDialog)
        _, c_buttons, _, _ = _collect_controls(confirm_dlg)
        await c_buttons["Delete"].on_click(MagicMock())
        assert db.get_roaster(roaster.id) is None
        assert storage.read_photo_bytes(logo_rel) is None
        kept_coffee = db.get_coffee(coffee.id)
        assert kept_coffee is not None
        assert kept_coffee.roaster_id is None
        assert db.get_tasting(tasting.id) is not None
        assert backed == [True]

        # Origin detail: edit and safe-unlink delete
        origin_backed: list[bool] = []
        origin_refreshed: list[bool] = []
        origin_view = build_origin_detail_view(
            page,
            db,
            ethiopia.id,
            on_back=lambda: origin_backed.append(True),
            on_refresh=lambda: origin_refreshed.append(True),
            on_open_coffee=lambda _: None,
        )
        assert isinstance(origin_view.appbar, ft.AppBar)
        assert origin_view.appbar.actions is not None
        edit_origin_btn, delete_origin_btn = origin_view.appbar.actions
        assert isinstance(edit_origin_btn, ft.IconButton)
        assert isinstance(delete_origin_btn, ft.IconButton)
        _invoke_handler(edit_origin_btn.on_click)
        o_edit_dialog = page.show_dialog.call_args.args[0]
        assert isinstance(o_edit_dialog, ft.AlertDialog)
        o_fields, o_buttons, _, _ = _collect_controls(o_edit_dialog)
        o_fields["Altitude"].value = "2100m"
        await o_buttons["Save"].on_click(MagicMock())
        updated_origin = db.get_origin(ethiopia.id)
        assert updated_origin is not None
        assert updated_origin.altitude == "2100m"
        assert origin_refreshed == [True]

        _invoke_handler(delete_origin_btn.on_click)
        o_confirm_dlg = page.show_dialog.call_args.args[0]
        assert isinstance(o_confirm_dlg, ft.AlertDialog)
        _, oc_buttons, _, _ = _collect_controls(o_confirm_dlg)
        await oc_buttons["Delete"].on_click(MagicMock())
        assert db.get_origin(ethiopia.id) is None
        kept_coffee_after = db.get_coffee(coffee.id)
        assert kept_coffee_after is not None
        assert kept_coffee_after.origin_ids == (brazil.id,)
        assert db.get_tasting(tasting.id) is not None
        assert origin_backed == [True]

    asyncio.run(_run())


def test_tasting_editor_inline_roaster_origin_blend_and_process(tmp_path: Path) -> None:
    async def _run() -> None:
        storage = AppStorage(tmp_path / "data")
        storage.ensure_dirs()
        db = CoffeeJournalDB(storage.db_path)
        taxonomy = load_taxonomy()
        page = _make_fake_page()
        picker = MagicMock(spec=ft.FilePicker)
        logo_bytes = b"\x89PNGroaster-inline"
        picker.pick_files = AsyncMock(
            return_value=[
                ft.FilePickerFile(
                    id=1,
                    name="logo.png",
                    size=len(logo_bytes),
                    path=None,
                    bytes=logo_bytes,
                )
            ]
        )

        # Pre-existing custom process so we verify reuse chips appear
        db.create_coffee(Coffee(name="Prior Bean", process="Thermal shock"))

        saved_ids: list[str] = []
        editor = build_tasting_editor_view(
            page,
            db,
            storage,
            taxonomy,
            picker,
            route="/tastings/new",
            on_saved=saved_ids.append,
            on_cancel=lambda: None,
        )
        text_fields, buttons, _, _ = _collect_controls(editor)

        # Switch to inline "+ New coffee"
        _invoke_handler(buttons["+ New coffee"].on_click)
        text_fields, buttons, _, _ = _collect_controls(editor)

        # Add a new roaster inline with a bytes-backed logo
        _invoke_handler(buttons["+ New roaster"].on_click)
        roaster_dlg = page.show_dialog.call_args.args[0]
        assert isinstance(roaster_dlg, ft.AlertDialog)
        r_fields, r_buttons, _, _ = _collect_controls(roaster_dlg)
        r_fields["Roaster name *"].value = "Five Elephant"
        r_fields["Location"].value = "Berlin"
        await r_buttons["Choose logo"].on_click(MagicMock())
        await r_buttons["Save"].on_click(MagicMock())

        # Add two origins inline to form a blend
        for country, region in (("Ethiopia", "Guji"), ("Brazil", "Sul de Minas")):
            _invoke_handler(buttons["+ New origin"].on_click)
            origin_dlg = page.show_dialog.call_args.args[0]
            assert isinstance(origin_dlg, ft.AlertDialog)
            o_fields, o_buttons, _, _ = _collect_controls(origin_dlg)
            o_fields["Country *"].value = country
            o_fields["Region"].value = region
            await o_buttons["Save"].on_click(MagicMock())

        # Select previously saved custom process via chip
        _, _, _, updated_chips = _collect_controls(editor)
        chip_by_label = {str(chip.label): chip for chip in updated_chips}
        assert "Anaerobic" in chip_by_label
        assert "Thermal shock" in chip_by_label
        _invoke_handler(chip_by_label["Thermal shock"].on_click)

        text_fields["Coffee name *"].value = "Spring Blend"
        text_fields["Place label *"].value = "Home"
        await buttons["Save tasting"].on_click(MagicMock())

        assert len(saved_ids) == 1
        saved_tasting = db.get_tasting(saved_ids[0])
        assert saved_tasting is not None
        saved_coffee = db.get_coffee(saved_tasting.coffee_id)
        assert saved_coffee is not None
        assert saved_coffee.name == "Spring Blend"
        assert saved_coffee.process == "Thermal shock"
        assert saved_coffee.roaster_id is not None
        saved_roaster = db.get_roaster(saved_coffee.roaster_id)
        assert saved_roaster is not None
        assert saved_roaster.name == "Five Elephant"
        assert saved_roaster.logo_rel_path is not None
        assert storage.read_photo_bytes(saved_roaster.logo_rel_path) == logo_bytes
        assert len(saved_coffee.origin_ids) == 2

    asyncio.run(_run())


def test_tasting_detail_handles_missing_photo_and_missing_entry(tmp_path: Path) -> None:
    storage = AppStorage(tmp_path / "data")
    db = CoffeeJournalDB(storage.db_path)
    page = _make_fake_page()

    coffee = db.create_coffee(Coffee(name="Test"))
    missing_photo_entry = db.create_tasting(
        TastingEntry(
            coffee_id=coffee.id,
            place_label="Home",
            context_type="home",
            rating=3,
            photo_rel_path="photos/missing.jpg",
        )
    )

    detail_missing_photo = build_tasting_detail_view(
        page,
        db,
        storage,
        missing_photo_entry.id,
        on_back=lambda: None,
        on_open_coffee=lambda _: None,
        on_edit=lambda _: None,
    )
    assert isinstance(detail_missing_photo, ft.View)

    detail_missing_entry = build_tasting_detail_view(
        page,
        db,
        storage,
        "does-not-exist",
        on_back=lambda: None,
        on_open_coffee=lambda _: None,
        on_edit=lambda _: None,
    )
    assert isinstance(detail_missing_entry, ft.View)


def test_tasting_editor_end_to_end_save_edit_and_delete(tmp_path: Path) -> None:
    """Exercise spec scenarios through the editor's controls and persistence layer."""
    storage = AppStorage(tmp_path / "data")
    storage.ensure_dirs()
    db = CoffeeJournalDB(storage.db_path)
    taxonomy = load_taxonomy()
    page = _make_fake_page()
    picker = ft.FilePicker()

    saved_ids: list[str] = []
    editor = build_tasting_editor_view(
        page,
        db,
        storage,
        taxonomy,
        picker,
        route="/tastings/new",
        on_saved=saved_ids.append,
        on_cancel=lambda: None,
    )

    text_fields, buttons, _, _ = _collect_controls(editor)

    text_fields["Coffee name *"].value = "El Paraiso"
    text_fields["Place label *"].value = "Home"
    text_fields["Preparation notes"].value = "15g / 250g V60"
    text_fields["Impressions"].value = "Crisp citrus finish"

    asyncio.run(buttons["Save tasting"].on_click(MagicMock()))

    assert len(saved_ids) == 1
    first_entry = db.get_tasting(saved_ids[0])
    assert first_entry is not None
    assert first_entry.place_label == "Home"
    assert first_entry.context_type == "home"
    assert first_entry.prep_notes == "15g / 250g V60"
    assert first_entry.photo_rel_path is None

    # Second tasting on same coffee at a cafe without replacing first entry's context
    second_entry = db.create_tasting(
        TastingEntry(
            coffee_id=first_entry.coffee_id,
            place_label="Bonanza Café",
            context_type="cafe",
            brew_method="Espresso",
            prep_notes="Double shot",
            rating=4,
            impressions="Syrupy body",
        )
    )

    # Restart simulation: reopen fresh DB handle on the same file
    reopened_db = CoffeeJournalDB(storage.db_path)
    tastings = reopened_db.list_tastings_for_coffee(first_entry.coffee_id)
    assert len(tastings) == 2
    by_id = {t.id: t for t in tastings}
    assert by_id[first_entry.id].prep_notes == "15g / 250g V60"
    assert by_id[first_entry.id].context_type == "home"
    assert by_id[second_entry.id].prep_notes == "Double shot"
    assert by_id[second_entry.id].context_type == "cafe"
    assert reopened_db.list_place_labels() == ["Bonanza Café", "Home"]

    # Cascade delete removes photo files
    photo_src = tmp_path / "shot.png"
    photo_src.write_bytes(b"png")
    rel = storage.save_photo(photo_src, second_entry.id)
    second_entry.photo_rel_path = rel
    reopened_db.update_tasting(second_entry)
    resolved = storage.resolve_photo_path(rel)
    assert resolved is not None and resolved.is_file()

    removed = reopened_db.delete_tasting(second_entry.id)
    assert removed == rel
    assert storage.delete_photo(removed) is True
    assert not resolved.exists()
    assert reopened_db.get_tasting(first_entry.id) is not None


class _MemoryPrefs:
    def __init__(self) -> None:
        self.data: dict[str, Any] = {}

    async def get(self, key: str) -> Any:
        return self.data.get(key)

    async def set(self, key: str, value: Any) -> bool:
        self.data[key] = value
        return True

    async def remove(self, key: str) -> bool:
        return self.data.pop(key, None) is not None

    async def get_keys(self, key_prefix: str) -> list[str]:
        return [key for key in self.data if key.startswith(key_prefix)]


def test_web_views_pick_bytes_photo_save_and_render_after_reload() -> None:
    async def _run() -> None:
        prefs = _MemoryPrefs()
        db = WebJournalRepository(prefs)
        storage = WebPhotoStorage(prefs)
        await db.load()
        await storage.load()

        taxonomy = load_taxonomy()
        page = _make_fake_page()
        picker = MagicMock(spec=ft.FilePicker)
        photo_bytes = b"\x89PNG\r\nweb-photo-bytes"
        picker.pick_files = AsyncMock(
            return_value=[
                ft.FilePickerFile(
                    id=1,
                    name="latte.png",
                    size=len(photo_bytes),
                    path=None,
                    bytes=photo_bytes,
                )
            ]
        )

        saved_ids: list[str] = []
        editor = build_tasting_editor_view(
            page,
            db,
            storage,
            taxonomy,
            picker,
            route="/tastings/new",
            on_saved=saved_ids.append,
            on_cancel=lambda: None,
        )
        text_fields, buttons, _, _ = _collect_controls(editor)
        text_fields["Coffee name *"].value = "Gesha Village"
        text_fields["Place label *"].value = "Cafe Central"

        # Pick photo with bytes only (path=None as on web)
        await buttons["Choose photo"].on_click(MagicMock())
        picker.pick_files.assert_awaited_once()
        _, kwargs = picker.pick_files.call_args
        assert kwargs.get("with_data") is True

        # Editor preview renders bytes directly
        _, _, editor_images, _ = _collect_controls(editor)
        assert len(editor_images) == 1
        assert editor_images[0].src == photo_bytes

        # Save tasting and verify persistence across simulated browser reload
        await buttons["Save tasting"].on_click(MagicMock())
        assert len(saved_ids) == 1

        reloaded_db = WebJournalRepository(prefs)
        reloaded_storage = WebPhotoStorage(prefs)
        assert await reloaded_db.load() is True
        await reloaded_storage.load(reloaded_db.referenced_photo_paths())

        detail = build_tasting_detail_view(
            page,
            reloaded_db,
            reloaded_storage,
            saved_ids[0],
            on_back=lambda: None,
            on_open_coffee=lambda _: None,
            on_edit=lambda _: None,
        )
        _, _, detail_images, _ = _collect_controls(detail)
        assert len(detail_images) == 1
        assert detail_images[0].src == photo_bytes

        # Journal and coffee detail views build cleanly on web stores
        coffee = reloaded_db.list_coffees()[0]
        assert isinstance(
            build_journal_view(
                page,
                reloaded_db,
                selected_tab=0,
                on_tab_change=lambda _: None,
                on_open_tasting=lambda _: None,
                on_open_coffee=lambda _: None,
                on_new_tasting=lambda: None,
                storage=reloaded_storage,
            ),
            ft.View,
        )
        assert isinstance(
            build_coffee_detail_view(
                page,
                reloaded_db,
                reloaded_storage,
                coffee.id,
                on_back=lambda: None,
                on_refresh=lambda: None,
                on_open_tasting=lambda _: None,
                on_log_tasting=lambda _: None,
            ),
            ft.View,
        )

    asyncio.run(_run())


def test_journal_view_release_notes_actions_wide_compact_and_backwards_compat(
    tmp_path: Path,
) -> None:
    storage = AppStorage(tmp_path / "data")
    storage.ensure_dirs()
    db = CoffeeJournalDB(storage.db_path)
    coffee = db.create_coffee(Coffee(name="Washed Bourbon"))
    db.create_tasting(
        TastingEntry(
            coffee_id=coffee.id,
            place_label="Home",
            context_type="home",
            rating=5,
        )
    )

    notes = ReleaseNotes(
        available=True,
        unreleased=(
            ReleaseEntry(
                version="unreleased",
                released=False,
                categories=(
                    NoteCategory(
                        key="features",
                        label="New Features",
                        items=("In-app release notes dialog.",),
                    ),
                ),
            ),
        ),
    )

    # Backwards compatibility: omitting release-notes parameters leaves AppBar actions unset
    plain_page = _make_fake_page()
    plain_page.width = 1024
    plain_view = build_journal_view(
        plain_page,
        db,
        selected_tab=0,
        on_tab_change=lambda _: None,
        on_open_tasting=lambda _: None,
        on_open_coffee=lambda _: None,
        on_new_tasting=lambda: None,
    )
    assert isinstance(plain_view.appbar, ft.AppBar)
    assert not plain_view.appbar.actions

    # Wide viewport: shows in-work pill + clickable v<version> button
    wide_page = _make_fake_page()
    wide_page.width = 1024
    wide_page.height = 800
    selected_tab = 1

    def open_dialog() -> None:
        wide_page.show_dialog(
            build_release_notes_dialog(
                "0.3.0.dev1",
                notes,
                on_close=lambda _: wide_page.pop_dialog(),
                viewport_height=wide_page.height,
            )
        )

    wide_view = build_journal_view(
        wide_page,
        db,
        selected_tab=selected_tab,
        on_tab_change=lambda _: None,
        on_open_tasting=lambda _: None,
        on_open_coffee=lambda _: None,
        on_new_tasting=lambda: None,
        version="0.3.0.dev1",
        release_notes=notes,
        on_open_release_notes=open_dialog,
    )
    assert isinstance(wide_view.appbar, ft.AppBar)
    assert wide_view.appbar.actions is not None
    assert len(wide_view.appbar.actions) == 2
    assert isinstance(wide_view.appbar.actions[0], ft.Container)
    assert isinstance(wide_view.appbar.actions[1], ft.TextButton)
    assert wide_view.appbar.actions[1].content == "v0.3.0.dev1"

    # Opening and closing the dialog preserves active tab and journal records
    _invoke_handler(wide_view.appbar.actions[1].on_click)
    wide_page.show_dialog.assert_called_once()
    opened_dialog = wide_page.show_dialog.call_args.args[0]
    assert isinstance(opened_dialog, ft.AlertDialog)
    _invoke_handler(opened_dialog.actions[0].on_click)
    wide_page.pop_dialog.assert_called_once()
    assert isinstance(wide_view.navigation_bar, ft.NavigationBar)
    assert wide_view.navigation_bar.selected_index == selected_tab
    assert len(db.list_recent_tastings()) == 1

    # Compact viewport: shows single amber icon button with version tooltip
    compact_page = _make_fake_page()
    compact_page.width = 390
    compact_opened: list[bool] = []
    compact_view = build_journal_view(
        compact_page,
        db,
        selected_tab=0,
        on_tab_change=lambda _: None,
        on_open_tasting=lambda _: None,
        on_open_coffee=lambda _: None,
        on_new_tasting=lambda: None,
        version="0.3.0.dev1",
        release_notes=notes,
        on_open_release_notes=lambda: compact_opened.append(True),
    )
    assert isinstance(compact_view.appbar, ft.AppBar)
    assert compact_view.appbar.actions is not None
    assert len(compact_view.appbar.actions) == 1
    icon_btn = compact_view.appbar.actions[0]
    assert isinstance(icon_btn, ft.IconButton)
    assert icon_btn.icon_color == ft.Colors.AMBER_400
    assert "v0.3.0.dev1" in str(icon_btn.tooltip)
    _invoke_handler(icon_btn.on_click)
    assert compact_opened == [True]


def test_main_sets_version_title_wires_dialog_and_handles_resize(
    tmp_path: Path, monkeypatch: Any
) -> None:
    import coffeelog.main as app_main

    monkeypatch.setenv("FLET_APP_STORAGE_DATA", str(tmp_path / "app-data"))
    monkeypatch.setattr(app_main, "app_version", lambda: "0.4.0.dev2")
    monkeypatch.setattr(
        app_main,
        "load_release_notes",
        lambda: ReleaseNotes(
            available=True,
            unreleased=(
                ReleaseEntry(
                    version="unreleased",
                    released=False,
                    categories=(
                        NoteCategory(
                            key="features",
                            label="New Features",
                            items=("Dialog wired in main.",),
                        ),
                    ),
                ),
            ),
        ),
    )

    page = _make_fake_page()
    page.web = False
    page.route = "/"
    page.width = 1024
    page.height = 768
    page.services = []

    asyncio.run(app_main.main(page))

    assert page.title == "CoffeeLog v0.4.0.dev2"
    assert len(page.views) == 1
    assert isinstance(page.views[0].appbar, ft.AppBar)
    assert len(page.views[0].appbar.actions or []) == 3

    # Clicking version button opens dialog; Close invokes pop_dialog
    actions = page.views[0].appbar.actions
    assert actions is not None
    assert isinstance(actions[0], ft.TextButton)
    assert actions[0].content == "Setups"
    assert isinstance(actions[2], ft.TextButton)
    _invoke_handler(actions[2].on_click)
    page.show_dialog.assert_called_once()
    dialog = page.show_dialog.call_args.args[0]
    assert isinstance(dialog, ft.AlertDialog)
    _invoke_handler(dialog.actions[0].on_click)
    page.pop_dialog.assert_called_once()

    # Resize within same side of breakpoint does not re-render
    page.update.reset_mock()
    page.width = 900
    page.on_resize(MagicMock())
    page.update.assert_not_called()

    # Crossing breakpoint on "/" re-renders to compact Setups + release-notes icon buttons
    page.width = 400
    page.on_resize(MagicMock())
    page.update.assert_called_once()
    assert len(page.views[0].appbar.actions or []) == 2
    assert isinstance(page.views[0].appbar.actions[0], ft.IconButton)
    assert isinstance(page.views[0].appbar.actions[1], ft.IconButton)

    # Crossing breakpoint while on editor route does not disrupt open form
    page.route = "/tastings/new"
    page.update.reset_mock()
    page.width = 1024
    page.on_resize(MagicMock())
    page.update.assert_not_called()

    # Routing to /preparations, /coffees/new, /roasters/<id>, and /origins/<id> works cleanly
    for route, expected_depth in (
        ("/preparations", 2),
        ("/preparations/missing", 3),
        ("/coffees/new", 2),
        ("/roasters/missing", 2),
        ("/origins/missing", 2),
    ):
        page.route = route
        page.on_route_change(MagicMock())
        assert len(page.views) == expected_depth
        assert page.views[-1].route == route


def test_preparations_views_edit_custom_icon_and_safe_unlink(tmp_path: Path) -> None:
    async def _run() -> None:
        storage = AppStorage(tmp_path / "data")
        storage.ensure_dirs()
        db = CoffeeJournalDB(storage.db_path)
        page = _make_fake_page()
        picker = MagicMock(spec=ft.FilePicker)

        icon_bytes = b"\x89PNGprep-icon"
        picker.pick_files = AsyncMock(
            return_value=[
                ft.FilePickerFile(
                    id=1,
                    name="machine.png",
                    size=len(icon_bytes),
                    path=None,
                    bytes=icon_bytes,
                )
            ]
        )

        # Empty preparations list -> add setup via FAB with custom icon bytes
        refreshed: list[bool] = []
        list_view = build_preparations_view(
            page,
            db,
            storage,
            picker,
            on_back=lambda: None,
            on_refresh=lambda: refreshed.append(True),
            on_open_preparation=lambda _: None,
        )
        assert isinstance(list_view.floating_action_button, ft.FloatingActionButton)
        _invoke_handler(list_view.floating_action_button.on_click)
        add_dlg = page.show_dialog.call_args.args[0]
        assert isinstance(add_dlg, ft.AlertDialog)
        p_fields, p_buttons, _, _ = _collect_controls(add_dlg)
        p_fields["Setup name *"].value = "Home Espresso"
        p_fields["Brew method *"].value = "Espresso"
        p_fields["Equipment / Brewer"].value = "Lelit Mara X"
        await p_buttons["Choose custom icon"].on_click(MagicMock())
        await p_buttons["Save"].on_click(MagicMock())
        assert refreshed == [True]

        preps = db.list_preparations()
        assert len(preps) == 1
        prep = preps[0]
        assert prep.icon_rel_path is not None
        assert storage.read_photo_bytes(prep.icon_rel_path) == icon_bytes

        # Link a tasting to this preparation and open detail view
        coffee = db.create_coffee(Coffee(name="House Espresso"))
        tasting = db.create_tasting(
            TastingEntry(
                coffee_id=coffee.id,
                place_label="Home",
                context_type="home",
                preparation_id=prep.id,
                brew_method="Espresso",
                serving_style="Cappuccino",
                temperature="Hot",
                milk="Oat",
                rating=5,
            )
        )

        backed: list[bool] = []
        detail_view = build_preparation_detail_view(
            page,
            db,
            storage,
            picker,
            prep.id,
            on_back=lambda: backed.append(True),
            on_refresh=lambda: None,
            on_open_tasting=lambda _: None,
        )
        _, _, detail_images, _ = _collect_controls(detail_view)
        assert len(detail_images) == 1
        assert detail_images[0].src == icon_bytes

        # Delete setup -> removes custom icon, unlinks tasting, preserves brew_method & serving
        assert isinstance(detail_view.appbar, ft.AppBar)
        assert detail_view.appbar.actions is not None
        delete_btn = detail_view.appbar.actions[1]
        assert isinstance(delete_btn, ft.IconButton)
        _invoke_handler(delete_btn.on_click)
        confirm_dlg = page.show_dialog.call_args.args[0]
        assert isinstance(confirm_dlg, ft.AlertDialog)
        _, c_buttons, _, _ = _collect_controls(confirm_dlg)
        await c_buttons["Delete"].on_click(MagicMock())

        assert db.get_preparation(prep.id) is None
        assert storage.read_photo_bytes(prep.icon_rel_path) is None
        kept = db.get_tasting(tasting.id)
        assert kept is not None
        assert kept.preparation_id is None
        assert kept.brew_method == "Espresso"
        assert kept.serving_style == "Cappuccino"
        assert backed == [True]

    asyncio.run(_run())


def test_tasting_editor_inline_preparation_brew_serving_and_modifiers(tmp_path: Path) -> None:
    async def _run() -> None:
        storage = AppStorage(tmp_path / "data")
        storage.ensure_dirs()
        db = CoffeeJournalDB(storage.db_path)
        taxonomy = load_taxonomy()
        page = _make_fake_page()
        picker = MagicMock(spec=ft.FilePicker)

        coffee = db.create_coffee(Coffee(name="El Paraiso"))

        # 1. Home tasting using inline "+ New setup" -> Espresso -> Latte macchiato (Iced, Oat)
        saved_ids: list[str] = []
        editor = build_tasting_editor_view(
            page,
            db,
            storage,
            taxonomy,
            picker,
            route="/tastings/new",
            on_saved=saved_ids.append,
            on_cancel=lambda: None,
        )
        text_fields, buttons, _, _ = _collect_controls(editor)
        _invoke_handler(buttons["+ New setup"].on_click)
        prep_dlg = page.show_dialog.call_args.args[0]
        assert isinstance(prep_dlg, ft.AlertDialog)
        pf, pb, _, _ = _collect_controls(prep_dlg)
        pf["Setup name *"].value = "Home Espresso"
        pf["Brew method *"].value = "Espresso"
        await pb["Save"].on_click(MagicMock())

        # Brew method synced automatically and Espresso serving styles are prioritized
        assert text_fields["Brew method"].value == "Espresso"
        _, _, _, chips = _collect_controls(editor)
        chip_by_label = {str(chip.label): chip for chip in chips}
        assert "Cappuccino" in chip_by_label
        assert "Latte macchiato" in chip_by_label
        _invoke_handler(chip_by_label["Latte macchiato"].on_click)
        _invoke_handler(chip_by_label["Iced"].on_click)
        _invoke_handler(chip_by_label["Oat"].on_click)
        text_fields["Place label *"].value = "Home"

        await buttons["Save tasting"].on_click(MagicMock())
        assert len(saved_ids) == 1
        home_entry = db.get_tasting(saved_ids[0])
        assert home_entry is not None
        assert home_entry.preparation_id is not None
        assert home_entry.brew_method == "Espresso"
        assert home_entry.serving_style == "Latte macchiato"
        assert home_entry.temperature == "Iced"
        assert home_entry.milk == "Oat"

        # 2. Cafe quick log without selecting any preparation setup (custom serving style)
        cafe_ids: list[str] = []
        cafe_editor = build_tasting_editor_view(
            page,
            db,
            storage,
            taxonomy,
            picker,
            route="/tastings/new",
            preselected_coffee_id=coffee.id,
            on_saved=cafe_ids.append,
            on_cancel=lambda: None,
        )
        cf, cb, _, c_chips = _collect_controls(cafe_editor)
        espresso_brew_chip = next(chip for chip in c_chips if str(chip.label) == "Espresso")
        _invoke_handler(espresso_brew_chip.on_click)
        cf["Serving style"].value = "Cappuccino"
        cf["Place label *"].value = "Bonanza Café"
        await cb["Save tasting"].on_click(MagicMock())

        assert len(cafe_ids) == 1
        cafe_entry = db.get_tasting(cafe_ids[0])
        assert cafe_entry is not None
        assert cafe_entry.preparation_id is None
        assert cafe_entry.brew_method == "Espresso"
        assert cafe_entry.serving_style == "Cappuccino"
        assert cafe_entry.temperature is None
        assert cafe_entry.milk is None

        # Detail view renders cleanly for both tasting entries
        for tid in (home_entry.id, cafe_entry.id):
            detail = build_tasting_detail_view(
                page,
                db,
                storage,
                tid,
                on_back=lambda: None,
                on_open_coffee=lambda _: None,
                on_edit=lambda _: None,
                on_open_preparation=lambda _: None,
            )
            assert isinstance(detail, ft.View)

    asyncio.run(_run())
