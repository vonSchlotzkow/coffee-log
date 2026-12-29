"""Flet entrypoint and routing for CoffeeLog."""

from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

import flet as ft

from coffeelog.db import CoffeeJournalDB
from coffeelog.storage import AppStorage
from coffeelog.taxonomy import load_taxonomy
from coffeelog.views.coffee_detail_view import build_coffee_detail_view
from coffeelog.views.journal_view import build_journal_view
from coffeelog.views.tasting_detail_view import build_tasting_detail_view
from coffeelog.views.tasting_editor_view import build_tasting_editor_view


def main(page: ft.Page) -> None:
    """Configure and launch the CoffeeLog Flet application."""
    page.title = "CoffeeLog"
    page.theme = ft.Theme(color_scheme_seed="#6F4E37", use_material3=True)
    page.padding = 0

    storage = AppStorage()
    storage.ensure_dirs()
    db = CoffeeJournalDB(storage.db_path)
    taxonomy = load_taxonomy()

    file_picker = ft.FilePicker()
    page.services.append(file_picker)

    state = {"journal_tab": 0}

    def navigate(route: str) -> None:
        page.run_task(page.push_route, route)

    def render_route() -> None:
        raw_route = page.route or "/"
        parsed = urlsplit(raw_route)
        path = parsed.path or "/"
        query = parse_qs(parsed.query)

        def set_journal_tab(index: int) -> None:
            state["journal_tab"] = index

        page.views.clear()
        page.views.append(
            build_journal_view(
                page,
                db,
                selected_tab=state["journal_tab"],
                on_tab_change=set_journal_tab,
                on_open_tasting=lambda tid: navigate(f"/tastings/{tid}"),
                on_open_coffee=lambda cid: navigate(f"/coffees/{cid}"),
                on_new_tasting=lambda: navigate("/tastings/new"),
            )
        )

        segments = [seg for seg in path.split("/") if seg]
        if len(segments) == 2 and segments[0] == "coffees":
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

    page.on_route_change = lambda _: render_route()
    page.on_view_pop = handle_view_pop

    render_route()


if __name__ == "__main__":
    ft.run(main)
