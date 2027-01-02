"""Unit tests for static-web browser persistence and bytes-based media storage."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest

from coffeelog.models import Coffee, FlavourSelection, Origin, Preparation, Roaster, TastingEntry
from coffeelog.web_store import (
    JOURNAL_STORAGE_KEY,
    PHOTO_STORAGE_PREFIX,
    WEB_SCHEMA_VERSION,
    WebJournalRepository,
    WebPhotoStorage,
    is_web_runtime,
)


class FakeSharedPreferences:
    """In-memory async double for ``flet.SharedPreferences``."""

    def __init__(self, *, fail_prefix: str | None = None) -> None:
        self.data: dict[str, Any] = {}
        self.fail_prefix = fail_prefix

    async def get(self, key: str) -> Any:
        return self.data.get(key)

    async def set(self, key: str, value: Any) -> bool:
        if self.fail_prefix and key.startswith(self.fail_prefix):
            raise RuntimeError("QuotaExceededError")
        self.data[key] = value
        return True

    async def remove(self, key: str) -> bool:
        return self.data.pop(key, None) is not None

    async def get_keys(self, key_prefix: str) -> list[str]:
        return [key for key in self.data if key.startswith(key_prefix)]


def test_is_web_runtime_detects_page_web_and_emscripten(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _WebPage:
        web = True

    class _DesktopPage:
        web = False

    monkeypatch.setattr("coffeelog.web_store.sys.platform", "darwin")
    assert is_web_runtime(_WebPage()) is True
    assert is_web_runtime(_DesktopPage()) is False
    assert is_web_runtime(None) is False

    monkeypatch.setattr("coffeelog.web_store.sys.platform", "emscripten")
    assert is_web_runtime(_DesktopPage()) is True
    assert is_web_runtime(None) is True


def test_web_journal_persists_v2_entities_across_reload_and_unlinks_safely() -> None:
    async def _run() -> None:
        prefs = FakeSharedPreferences()
        repo = WebJournalRepository(prefs)
        assert await repo.load() is True
        assert repo.list_coffees() == []

        barn = repo.create_roaster(
            Roaster(name="The Barn", location="Berlin", logo_rel_path="logos/barn.png")
        )
        ethiopia = repo.create_origin(Origin(country="Ethiopia", region="Yirgacheffe"))
        brazil = repo.create_origin(Origin(country="Brazil", region="Cerrado"))

        coffee = repo.create_coffee(
            Coffee(
                name="Worka Blend",
                roaster_id=barn.id,
                origin_ids=(ethiopia.id, brazil.id),
                process="Anaerobic",
            )
        )
        citrus = FlavourSelection(
            taxonomy_version="v1",
            category_key="fruity",
            descriptor_key="citrus",
            category_label="Fruity",
            descriptor_label="Citrus",
        )
        home = repo.create_tasting(
            TastingEntry(
                id="t-home",
                coffee_id=coffee.id,
                tasted_at="2026-12-29T09:00:00+00:00",
                place_label="Home",
                context_type="home",
                brew_method="Pour-over",
                prep_notes="15g / 250g V60",
                rating=5,
                impressions="Bright bergamot",
                photo_rel_path="photos/t-home.jpg",
                flavours=(citrus,),
            )
        )
        cafe = repo.create_tasting(
            TastingEntry(
                id="t-cafe",
                coffee_id=coffee.id,
                tasted_at="2026-12-29T11:00:00+00:00",
                place_label="Bonanza Café",
                context_type="cafe",
                brew_method="Espresso",
                rating=4,
            )
        )
        await repo.persist()

        # Simulate full browser reload with a brand-new repository instance
        reloaded = WebJournalRepository(prefs)
        assert await reloaded.load() is True
        assert [r.name for r in reloaded.list_roasters()] == ["The Barn"]
        assert [o.country for o in reloaded.list_origins()] == ["Brazil", "Ethiopia"]
        assert reloaded.list_roasters_with_counts()[0][1] == 1
        assert reloaded.list_origins_with_counts()[0][1] == 1
        assert reloaded.list_process_methods() == ["Anaerobic"]
        assert set(reloaded.referenced_photo_paths()) == {"photos/t-home.jpg", "logos/barn.png"}

        restored_coffee = reloaded.get_coffee(coffee.id)
        assert restored_coffee is not None
        assert restored_coffee.roaster_id == barn.id
        assert restored_coffee.origin_ids == (ethiopia.id, brazil.id)
        assert reloaded.list_coffees_with_counts()[0][1] == 2
        assert reloaded.list_place_labels() == ["Bonanza Café", "Home"]

        recent = reloaded.list_recent_tastings()
        assert [item.tasting.id for item in recent] == [cafe.id, home.id]
        assert recent[0].coffee_roaster == "The Barn"
        assert recent[0].coffee_roaster_logo_rel_path == "logos/barn.png"
        restored_home = reloaded.get_tasting(home.id)
        assert restored_home is not None
        assert restored_home.flavours == (citrus,)
        assert restored_home.photo_rel_path == "photos/t-home.jpg"

        # Safe unlink deletion of roaster and origin keeps coffee and tastings intact
        removed_logo = reloaded.delete_roaster(barn.id)
        assert removed_logo == "logos/barn.png"
        assert reloaded.delete_origin(brazil.id) is True
        await reloaded.persist()

        after_unlink = WebJournalRepository(prefs)
        assert await after_unlink.load() is True
        kept_coffee = after_unlink.get_coffee(coffee.id)
        assert kept_coffee is not None
        assert kept_coffee.roaster_id is None
        assert kept_coffee.origin_ids == (ethiopia.id,)
        assert len(after_unlink.list_tastings_for_coffee(coffee.id)) == 2

        # Cascade delete coffee returns attached photos and persists removal
        removed_photos = after_unlink.delete_coffee(coffee.id)
        assert removed_photos == ["photos/t-home.jpg"]
        await after_unlink.persist()

        after_delete = WebJournalRepository(prefs)
        assert await after_delete.load() is True
        assert after_delete.list_coffees() == []
        assert after_delete.list_recent_tastings() == []

    asyncio.run(_run())


def test_web_journal_migrates_legacy_v1_snapshot_to_v2() -> None:
    async def _run() -> None:
        prefs = FakeSharedPreferences()
        legacy_payload = {
            "schema_version": 1,
            "coffees": [
                {
                    "id": "c1",
                    "name": "Worka",
                    "roaster": "The Barn",
                    "origin": "Ethiopia",
                    "process": "Washed",
                    "roast_level": "Light",
                    "notes": None,
                    "created_at": "2026-12-01T08:00:00+00:00",
                    "updated_at": "2026-12-01T08:00:00+00:00",
                },
                {
                    "id": "c2",
                    "name": "Kenya AA",
                    "roaster": "  the barn ",
                    "origin": "Kenya",
                    "process": None,
                    "roast_level": None,
                    "notes": None,
                    "created_at": "2026-12-02T08:00:00+00:00",
                    "updated_at": "2026-12-02T08:00:00+00:00",
                },
            ],
            "tastings": [
                {
                    "id": "t1",
                    "coffee_id": "c1",
                    "tasted_at": "2026-12-03T08:00:00+00:00",
                    "place_label": "Home",
                    "context_type": "home",
                    "brew_method": "Pour-over",
                    "prep_notes": None,
                    "rating": 5,
                    "impressions": "Floral",
                    "photo_rel_path": None,
                    "flavours": [],
                    "created_at": "2026-12-03T08:00:00+00:00",
                    "updated_at": "2026-12-03T08:00:00+00:00",
                }
            ],
        }
        prefs.data[JOURNAL_STORAGE_KEY] = json.dumps(legacy_payload)

        repo = WebJournalRepository(prefs)
        assert await repo.load() is True
        assert repo.migrated_from_v1 is True
        roasters = repo.list_roasters()
        assert len(roasters) == 1
        assert roasters[0].name == "The Barn"
        assert [o.country for o in repo.list_origins()] == ["Ethiopia", "Kenya"]

        c1 = repo.get_coffee("c1")
        c2 = repo.get_coffee("c2")
        assert c1 is not None and c2 is not None
        assert c1.roaster_id == roasters[0].id
        assert c2.roaster_id == roasters[0].id
        assert len(c1.origin_ids) == 1
        assert len(c2.origin_ids) == 1
        assert repo.get_tasting("t1") is not None

        await repo.persist()
        assert repo.migrated_from_v1 is False
        saved = json.loads(prefs.data[JOURNAL_STORAGE_KEY])
        assert saved["schema_version"] == WEB_SCHEMA_VERSION

        reloaded = WebJournalRepository(prefs)
        assert await reloaded.load() is True
        assert reloaded.migrated_from_v1 is False
        assert len(reloaded.list_roasters()) == 1

    asyncio.run(_run())


def test_web_journal_recovers_gracefully_from_corrupt_storage() -> None:
    async def _run() -> None:
        prefs = FakeSharedPreferences()
        prefs.data[JOURNAL_STORAGE_KEY] = "{broken json"

        repo = WebJournalRepository(prefs)
        assert await repo.load() is False
        assert repo.list_coffees() == []
        assert prefs.data[JOURNAL_STORAGE_KEY] == "{broken json"

        # Unsupported schema version also triggers graceful recovery
        prefs.data[JOURNAL_STORAGE_KEY] = '{"schema_version": 99, "coffees": [], "tastings": []}'
        assert await repo.load() is False
        assert repo.list_coffees() == []

    asyncio.run(_run())


def test_web_photo_and_logo_storage_persists_replaces_removes_and_handles_quota() -> None:
    async def _run() -> None:
        prefs = FakeSharedPreferences()
        photos = WebPhotoStorage(prefs, max_photo_bytes=1024)

        rel = photos.save_photo_bytes(b"\xff\xd8\xffdemo-jpg", "espresso.JPG", "t1")
        assert rel == "photos/t1.jpg"
        assert photos.resolve_photo_path(rel) is None
        await photos.persist_photo(rel, b"\xff\xd8\xffdemo-jpg")

        logo_rel = photos.save_logo_bytes(b"\x89PNGlogo", "brand.PNG", "r1")
        assert logo_rel == "logos/r1.png"
        await photos.persist_photo(logo_rel, b"\x89PNGlogo")

        # Reload into a new instance
        reloaded_photos = WebPhotoStorage(prefs, max_photo_bytes=1024)
        await reloaded_photos.load([rel, logo_rel])
        assert reloaded_photos.read_photo_bytes(rel) == b"\xff\xd8\xffdemo-jpg"
        assert reloaded_photos.read_photo_bytes(logo_rel) == b"\x89PNGlogo"

        # Remove persisted photo and logo
        await reloaded_photos.remove_persisted_photos([rel, logo_rel])
        assert reloaded_photos.read_photo_bytes(rel) is None
        assert reloaded_photos.read_photo_bytes(logo_rel) is None
        assert f"{PHOTO_STORAGE_PREFIX}{rel}" not in prefs.data
        assert f"{PHOTO_STORAGE_PREFIX}{logo_rel}" not in prefs.data

        # Unsupported extension and oversized image rejected cleanly (for both photo & logo)
        with pytest.raises(ValueError, match="Unsupported photo extension"):
            reloaded_photos.save_photo_bytes(b"data", "notes.txt", "t2")

        with pytest.raises(ValueError, match="Unsupported photo extension"):
            reloaded_photos.save_logo_bytes(b"data", "logo.svg", "r2")

        with pytest.raises(ValueError, match="too large"):
            reloaded_photos.save_logo_bytes(b"x" * 2048, "huge.png", "r2")

        # Quota error on persist rolls back in-memory cache and preserves journal data
        quota_prefs = FakeSharedPreferences(fail_prefix=PHOTO_STORAGE_PREFIX)
        journal = WebJournalRepository(quota_prefs)
        journal.create_coffee(Coffee(name="Saved Bean"))
        await journal.persist()

        quota_photos = WebPhotoStorage(quota_prefs, max_photo_bytes=1024)
        rel_quota = quota_photos.save_logo_bytes(b"small", "logo.png", "r3")
        with pytest.raises(OSError, match="quota"):
            await quota_photos.persist_photo(rel_quota, b"small")
        assert quota_photos.read_photo_bytes(rel_quota) is None

        # Existing saved journal entry remains intact
        check_journal = WebJournalRepository(quota_prefs)
        assert await check_journal.load() is True
        assert [c.name for c in check_journal.list_coffees()] == ["Saved Bean"]

    asyncio.run(_run())


def test_web_journal_v3_preparations_serving_v2_upgrade_and_prep_icons() -> None:
    async def _run() -> None:
        prefs = FakeSharedPreferences()
        v2_snapshot = {
            "schema_version": 2,
            "roasters": [],
            "origins": [],
            "coffees": [
                {
                    "id": "c1",
                    "name": "House Espresso",
                    "roaster_id": None,
                    "origin_ids": [],
                    "process": "Washed",
                    "roast_level": "Medium",
                    "notes": None,
                    "created_at": "2026-12-01T08:00:00+00:00",
                    "updated_at": "2026-12-01T08:00:00+00:00",
                }
            ],
            "tastings": [
                {
                    "id": "t-v2",
                    "coffee_id": "c1",
                    "tasted_at": "2026-12-02T08:00:00+00:00",
                    "place_label": "Home",
                    "context_type": "home",
                    "brew_method": "Espresso",
                    "prep_notes": None,
                    "rating": 4,
                    "impressions": None,
                    "photo_rel_path": None,
                    "flavours": [],
                    "created_at": "2026-12-02T08:00:00+00:00",
                    "updated_at": "2026-12-02T08:00:00+00:00",
                }
            ],
        }
        prefs.data[JOURNAL_STORAGE_KEY] = json.dumps(v2_snapshot)

        repo = WebJournalRepository(prefs)
        assert await repo.load() is True
        assert repo.needs_migration_persist is True
        legacy_t = repo.get_tasting("t-v2")
        assert legacy_t is not None
        assert legacy_t.brew_method == "Espresso"
        assert legacy_t.preparation_id is None

        # Create preparation with custom icon bytes and link a tasting with serving fields
        storage = WebPhotoStorage(prefs, max_photo_bytes=1024)
        icon_rel = storage.save_prep_icon_bytes(b"\x89PNGprep", "machine.png", "prep-1")
        assert icon_rel == "prep_icons/prep-1.png"
        await storage.persist_photo(icon_rel, b"\x89PNGprep")

        prep = repo.create_preparation(
            Preparation(
                id="prep-1",
                name="Home Espresso",
                brew_method="Espresso",
                equipment="Lelit Mara X",
                grinder="Niche Zero",
                icon_key="espresso",
                icon_rel_path=icon_rel,
            )
        )
        t3 = repo.create_tasting(
            TastingEntry(
                coffee_id="c1",
                place_label="Home",
                context_type="home",
                preparation_id=prep.id,
                brew_method="Espresso",
                serving_style="Latte macchiato",
                temperature="Iced",
                milk="Oat",
                rating=5,
            )
        )
        await repo.persist()
        assert repo.needs_migration_persist is False

        # Reload into fresh repository + storage instances
        reloaded = WebJournalRepository(prefs)
        reloaded_storage = WebPhotoStorage(prefs, max_photo_bytes=1024)
        assert await reloaded.load() is True
        assert reloaded.needs_migration_persist is False
        await reloaded_storage.load(reloaded.referenced_photo_paths())
        assert reloaded_storage.read_photo_bytes(icon_rel) == b"\x89PNGprep"

        restored_t3 = reloaded.get_tasting(t3.id)
        assert restored_t3 is not None
        assert restored_t3.preparation_id == prep.id
        assert restored_t3.serving_style == "Latte macchiato"
        assert restored_t3.temperature == "Iced"
        assert restored_t3.milk == "Oat"
        assert reloaded.list_serving_styles() == ["Latte macchiato"]
        assert reloaded.list_milk_options() == ["Oat"]

        # Safe unlink deletion removes custom icon and preserves tasting + brew_method
        removed_icon = reloaded.delete_preparation(prep.id)
        assert removed_icon == icon_rel
        await reloaded.persist()
        await reloaded_storage.remove_persisted_photos([removed_icon])
        assert reloaded_storage.read_photo_bytes(icon_rel) is None
        assert f"{PHOTO_STORAGE_PREFIX}{icon_rel}" not in prefs.data

        after_unlink = reloaded.get_tasting(t3.id)
        assert after_unlink is not None
        assert after_unlink.preparation_id is None
        assert after_unlink.brew_method == "Espresso"
        assert after_unlink.serving_style == "Latte macchiato"

        # Invalid/oversized custom prep icon rejected cleanly
        with pytest.raises(ValueError, match="Unsupported photo extension"):
            reloaded_storage.save_prep_icon_bytes(b"abc", "icon.svg", "prep-2")
        with pytest.raises(ValueError, match="too large"):
            reloaded_storage.save_prep_icon_bytes(b"x" * 2048, "big.png", "prep-2")

    asyncio.run(_run())
