"""Flet entrypoint and routing for CoffeeLog."""

from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

import flet as ft

from coffeelog.db import CoffeeJournalDB, JournalRepository
from coffeelog.release_notes import app_version, load_release_notes
from coffeelog.storage import AppStorage, PhotoStorage
from coffeelog.taxonomy import load_taxonomy
from coffeelog.views._widgets import show_snack
from coffeelog.views.coffee_detail_view import build_coffee_detail_view
from coffeelog.views.coffee_editor_view import build_coffee_editor_view
from coffeelog.views.journal_view import build_journal_view
from coffeelog.views.metadata_dialogs import open_origin_dialog, open_roaster_dialog
from coffeelog.views.origin_detail_view import build_origin_detail_view
from coffeelog.views.preparation_detail_view import build_preparation_detail_view
from coffeelog.views.preparations_view import build_preparations_view
from coffeelog.views.release_notes_dialog import (
    build_release_notes_dialog,
    is_compact_width,
)
from coffeelog.views.roaster_detail_view import build_roaster_detail_view
from coffeelog.views.tasting_detail_view import build_tasting_detail_view
from coffeelog.views.tasting_editor_view import build_tasting_editor_view
from coffeelog.web_store import WebJournalRepository, WebPhotoStorage, is_web_runtime


async def main(page: ft.Page) -> None:
    """Configure and launch the CoffeeLog Flet application."""
    version = app_version()
    release_notes = load_release_notes()
    page.title = f"CoffeeLog v{version}"
    page.theme = ft.Theme(color_scheme_seed="#6F4E37", use_material3=True)
    page.padding = 0

    storage: PhotoStorage
    db: JournalRepository
    storage_warning: str | None = None
    if is_web_runtime(page):
        prefs = ft.SharedPreferences()
        page.services.append(prefs)
        web_db = WebJournalRepository(prefs)
        web_storage = WebPhotoStorage(prefs)
        loaded_ok = await web_db.load()
        await web_storage.load(web_db.referenced_photo_paths())
        if not loaded_ok:
            storage_warning = (
                "Saved browser journal data could not be read and was reset for this session."
            )
        elif web_db.needs_migration_persist:
            try:
                await web_db.persist()
            except OSError:
                storage_warning = (
                    "Journal data was upgraded for this session, "
                    "but saving the upgraded format to browser storage failed."
                )
        db = web_db
        storage = web_storage
    else:
        native_storage = AppStorage()
        native_storage.ensure_dirs()
        storage = native_storage
        db = CoffeeJournalDB(native_storage.db_path)

    taxonomy = load_taxonomy()

    file_picker = ft.FilePicker()
    page.services.append(file_picker)

    state: dict[str, int | bool] = {
        "journal_tab": 0,
        "compact_header": is_compact_width(page.width),
    }

    def navigate(route: str) -> None:
        page.run_task(page.push_route, route)

    def open_release_notes() -> None:
        dialog = build_release_notes_dialog(
            version,
            release_notes,
            on_close=lambda _: page.pop_dialog(),
            viewport_height=page.height,
        )
        page.show_dialog(dialog)

    def render_route() -> None:
        raw_route = page.route or "/"
        parsed = urlsplit(raw_route)
        path = parsed.path or "/"
        query = parse_qs(parsed.query)
        state["compact_header"] = is_compact_width(page.width)

        def set_journal_tab(index: int) -> None:
            state["journal_tab"] = index

        def handle_new_roaster() -> None:
            open_roaster_dialog(
                page,
                db,
                storage,
                file_picker,
                on_saved=lambda _: render_route(),
            )

        def handle_new_origin() -> None:
            open_origin_dialog(
                page,
                db,
                on_saved=lambda _: render_route(),
            )

        page.views.clear()
        page.views.append(
            build_journal_view(
                page,
                db,
                selected_tab=int(state["journal_tab"]),
                on_tab_change=set_journal_tab,
                on_open_tasting=lambda tid: navigate(f"/tastings/{tid}"),
                on_open_coffee=lambda cid: navigate(f"/coffees/{cid}"),
                on_new_tasting=lambda: navigate("/tastings/new"),
                storage=storage,
                on_open_roaster=lambda rid: navigate(f"/roasters/{rid}"),
                on_open_origin=lambda oid: navigate(f"/origins/{oid}"),
                on_open_preparations=lambda: navigate("/preparations"),
                on_new_coffee=lambda: navigate("/coffees/new"),
                on_new_roaster=handle_new_roaster,
                on_new_origin=handle_new_origin,
                version=version,
                release_notes=release_notes,
                on_open_release_notes=open_release_notes,
            )
        )

        segments = [seg for seg in path.split("/") if seg]
        if segments == ["preparations"]:
            page.views.append(
                build_preparations_view(
                    page,
                    db,
                    storage,
                    file_picker,
                    on_back=lambda: navigate("/"),
                    on_refresh=render_route,
                    on_open_preparation=lambda pid: navigate(f"/preparations/{pid}"),
                )
            )
        elif len(segments) == 2 and segments[0] == "preparations":
            prep_id = segments[1]
            page.views.append(
                build_preparations_view(
                    page,
                    db,
                    storage,
                    file_picker,
                    on_back=lambda: navigate("/"),
                    on_refresh=render_route,
                    on_open_preparation=lambda pid: navigate(f"/preparations/{pid}"),
                )
            )
            page.views.append(
                build_preparation_detail_view(
                    page,
                    db,
                    storage,
                    file_picker,
                    prep_id,
                    on_back=lambda: navigate("/preparations"),
                    on_refresh=render_route,
                    on_open_tasting=lambda tid: navigate(f"/tastings/{tid}"),
                )
            )
        elif segments == ["coffees", "new"]:
            page.views.append(
                build_coffee_editor_view(
                    page,
                    db,
                    storage,
                    file_picker,
                    route=raw_route,
                    on_saved=lambda cid: navigate(f"/coffees/{cid}"),
                    on_cancel=lambda: navigate("/"),
                )
            )
        elif len(segments) == 2 and segments[0] == "coffees":
            coffee_id = segments[1]
            page.views.append(
                build_coffee_detail_view(
                    page,
                    db,
                    storage,
                    coffee_id,
                    on_back=lambda: navigate("/"),
                    on_refresh=render_route,
                    on_open_tasting=lambda tid: navigate(f"/tastings/{tid}"),
                    on_log_tasting=lambda cid: navigate(f"/tastings/new?coffee_id={cid}"),
                    on_edit=lambda cid: navigate(f"/coffees/{cid}/edit"),
                    on_open_roaster=lambda rid: navigate(f"/roasters/{rid}"),
                    on_open_origin=lambda oid: navigate(f"/origins/{oid}"),
                )
            )
        elif len(segments) == 3 and segments[0] == "coffees" and segments[2] == "edit":
            coffee_id = segments[1]
            page.views.append(
                build_coffee_detail_view(
                    page,
                    db,
                    storage,
                    coffee_id,
                    on_back=lambda: navigate("/"),
                    on_refresh=render_route,
                    on_open_tasting=lambda tid: navigate(f"/tastings/{tid}"),
                    on_log_tasting=lambda cid: navigate(f"/tastings/new?coffee_id={cid}"),
                    on_edit=lambda cid: navigate(f"/coffees/{cid}/edit"),
                    on_open_roaster=lambda rid: navigate(f"/roasters/{rid}"),
                    on_open_origin=lambda oid: navigate(f"/origins/{oid}"),
                )
            )
            page.views.append(
                build_coffee_editor_view(
                    page,
                    db,
                    storage,
                    file_picker,
                    route=raw_route,
                    coffee_id=coffee_id,
                    on_saved=lambda cid: navigate(f"/coffees/{cid}"),
                    on_cancel=lambda: navigate(f"/coffees/{coffee_id}"),
                )
            )
        elif len(segments) == 2 and segments[0] == "roasters":
            roaster_id = segments[1]
            page.views.append(
                build_roaster_detail_view(
                    page,
                    db,
                    storage,
                    file_picker,
                    roaster_id,
                    on_back=lambda: navigate("/"),
                    on_refresh=render_route,
                    on_open_coffee=lambda cid: navigate(f"/coffees/{cid}"),
                )
            )
        elif len(segments) == 2 and segments[0] == "origins":
            origin_id = segments[1]
            page.views.append(
                build_origin_detail_view(
                    page,
                    db,
                    origin_id,
                    on_back=lambda: navigate("/"),
                    on_refresh=render_route,
                    on_open_coffee=lambda cid: navigate(f"/coffees/{cid}"),
                )
            )
        elif segments == ["tastings", "new"]:
            preselected = query.get("coffee_id", [None])[0]
            page.views.append(
                build_tasting_editor_view(
                    page,
                    db,
                    storage,
                    taxonomy,
                    file_picker,
                    route=raw_route,
                    preselected_coffee_id=preselected,
                    on_saved=lambda tid: navigate(f"/tastings/{tid}"),
                    on_cancel=lambda: navigate(f"/coffees/{preselected}" if preselected else "/"),
                )
            )
        elif len(segments) == 2 and segments[0] == "tastings":
            tasting_id = segments[1]
            page.views.append(
                build_tasting_detail_view(
                    page,
                    db,
                    storage,
                    tasting_id,
                    on_back=lambda: navigate("/"),
                    on_open_coffee=lambda cid: navigate(f"/coffees/{cid}"),
                    on_edit=lambda tid: navigate(f"/tastings/{tid}/edit"),
                    on_open_roaster=lambda rid: navigate(f"/roasters/{rid}"),
                    on_open_origin=lambda oid: navigate(f"/origins/{oid}"),
                    on_open_preparation=lambda pid: navigate(f"/preparations/{pid}"),
                )
            )
        elif len(segments) == 3 and segments[0] == "tastings" and segments[2] == "edit":
            tasting_id = segments[1]
            page.views.append(
                build_tasting_detail_view(
                    page,
                    db,
                    storage,
                    tasting_id,
                    on_back=lambda: navigate("/"),
                    on_open_coffee=lambda cid: navigate(f"/coffees/{cid}"),
                    on_edit=lambda tid: navigate(f"/tastings/{tid}/edit"),
                    on_open_roaster=lambda rid: navigate(f"/roasters/{rid}"),
                    on_open_origin=lambda oid: navigate(f"/origins/{oid}"),
                    on_open_preparation=lambda pid: navigate(f"/preparations/{pid}"),
                )
            )
            page.views.append(
                build_tasting_editor_view(
                    page,
                    db,
                    storage,
                    taxonomy,
                    file_picker,
                    route=raw_route,
                    tasting_id=tasting_id,
                    on_saved=lambda tid: navigate(f"/tastings/{tid}"),
                    on_cancel=lambda: navigate(f"/tastings/{tasting_id}"),
                )
            )

        page.update()

    async def handle_view_pop(e: ft.ViewPopEvent) -> None:
        if e.view is not None and e.view in page.views:
            page.views.remove(e.view)
        if page.views:
            await page.push_route(page.views[-1].route or "/")
        else:
            await page.push_route("/")

    def handle_resize(_: object) -> None:
        now_compact = is_compact_width(page.width)
        if now_compact == bool(state["compact_header"]):
            return
        state["compact_header"] = now_compact
        current_path = urlsplit(page.route or "/").path or "/"
        if current_path == "/":
            render_route()

    page.on_route_change = lambda _: render_route()
    page.on_view_pop = handle_view_pop
    page.on_resize = handle_resize

    render_route()
    if storage_warning:
        show_snack(page, storage_warning, is_error=True)


def run() -> int:
    """Launch the CoffeeLog Flet application and return an exit code."""
    ft.run(main)
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
