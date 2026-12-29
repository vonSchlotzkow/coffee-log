from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import flet as ft

from coffeelog.db import CoffeeJournalDB
from coffeelog.models import Coffee, TastingEntry
from coffeelog.storage import AppStorage
from coffeelog.taxonomy import load_taxonomy
from coffeelog.views.coffee_detail_view import build_coffee_detail_view
from coffeelog.views.journal_view import build_journal_view
from coffeelog.views.tasting_detail_view import build_tasting_detail_view
from coffeelog.views.tasting_editor_view import build_tasting_editor_view


def _make_fake_page() -> MagicMock:
    page = MagicMock(spec=ft.Page)
    page.views = []
    return page


def test_all_views_build_for_empty_and_populated_state(tmp_path: Path) -> None:
    storage = AppStorage(tmp_path / "data")
    storage.ensure_dirs()
    db = CoffeeJournalDB(storage.db_path)
    taxonomy = load_taxonomy()
    page = _make_fake_page()
    picker = ft.FilePicker()

    # Empty state
    assert isinstance(
        build_journal_view(
            page,
            db,
            selected_tab=0,
            on_tab_change=lambda _: None,
            on_open_tasting=lambda _: None,
            on_open_coffee=lambda _: None,
            on_new_tasting=lambda: None,
        ),
        ft.View,
    )
    assert isinstance(
        build_journal_view(
            page,
            db,
            selected_tab=1,
            on_tab_change=lambda _: None,
            on_open_tasting=lambda _: None,
            on_open_coffee=lambda _: None,
            on_new_tasting=lambda: None,
        ),
        ft.View,
    )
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

    # Populated state: same coffee at home (with photo) and cafe (without photo)
    photo_src = tmp_path / "pour.jpg"
    photo_src.write_bytes(b"fake-jpg")
    photo_rel = storage.save_photo(photo_src, "tasting-home")

    coffee = db.create_coffee(Coffee(name="Worka Sakaro", roaster="Barn", origin="Ethiopia"))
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
        build_journal_view(
            page,
            db,
            selected_tab=0,
            on_tab_change=lambda _: None,
            on_open_tasting=lambda _: None,
            on_open_coffee=lambda _: None,
            on_new_tasting=lambda: None,
        ),
        build_journal_view(
            page,
            db,
            selected_tab=1,
            on_tab_change=lambda _: None,
            on_open_tasting=lambda _: None,
            on_open_coffee=lambda _: None,
            on_new_tasting=lambda: None,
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
        ),
        build_tasting_detail_view(
            page,
            db,
            storage,
            cafe_entry.id,
            on_back=lambda: None,
            on_open_coffee=lambda _: None,
            on_edit=lambda _: None,
        ),
    ):
        assert isinstance(view, ft.View)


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

    # Walk controls to locate inputs inside the editor view
    text_fields: dict[str, ft.TextField] = {}
    buttons: dict[str, ft.Control] = {}

    def walk(control: ft.Control) -> None:
        if isinstance(control, ft.TextField) and control.label:
            text_fields[str(control.label)] = control
        if isinstance(control, (ft.FilledButton, ft.TextButton, ft.OutlinedButton)) and isinstance(
            control.content, str
        ):
            buttons[control.content] = control
        for attr in ("content", "controls"):
            child = getattr(control, attr, None)
            if isinstance(child, list):
                for item in child:
                    if isinstance(item, ft.Control):
                        walk(item)
            elif isinstance(child, ft.Control):
                walk(child)

    for ctrl in editor.controls:
        walk(ctrl)

    text_fields["Coffee name *"].value = "El Paraiso"
    text_fields["Place label *"].value = "Home"
    text_fields["Preparation notes"].value = "15g / 250g V60"
    text_fields["Impressions"].value = "Crisp citrus finish"

    buttons["Save tasting"].on_click(MagicMock())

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
