"""Unit tests for static-web browser persistence and bytes-based photo storage."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from coffeelog.models import Coffee, FlavourSelection, TastingEntry
from coffeelog.web_store import (
    JOURNAL_STORAGE_KEY,
    PHOTO_STORAGE_PREFIX,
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


def test_web_journal_persists_across_reload_and_cascades_deletes() -> None:
    async def _run() -> None:
        prefs = FakeSharedPreferences()
        repo = WebJournalRepository(prefs)
        assert await repo.load() is True
        assert repo.list_coffees() == []

        coffee = repo.create_coffee(
            Coffee(name="Worka Sakaro", roaster="The Barn", origin="Ethiopia")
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
        assert [c.name for c in reloaded.list_coffees()] == ["Worka Sakaro"]
        assert reloaded.list_coffees_with_counts()[0][1] == 2
        assert reloaded.list_place_labels() == ["Bonanza Café", "Home"]

        recent = reloaded.list_recent_tastings()
        assert [item.tasting.id for item in recent] == [cafe.id, home.id]
        restored_home = reloaded.get_tasting(home.id)
        assert restored_home is not None
        assert restored_home.flavours == (citrus,)
        assert restored_home.photo_rel_path == "photos/t-home.jpg"

        # Cascade delete returns attached photos and persists removal
        removed_photos = reloaded.delete_coffee(coffee.id)
        assert removed_photos == ["photos/t-home.jpg"]
        await reloaded.persist()

        after_delete = WebJournalRepository(prefs)
        assert await after_delete.load() is True
        assert after_delete.list_coffees() == []
        assert after_delete.list_recent_tastings() == []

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


def test_web_photo_storage_persists_replaces_removes_and_handles_quota() -> None:
    async def _run() -> None:
        prefs = FakeSharedPreferences()
        photos = WebPhotoStorage(prefs, max_photo_bytes=1024)

        rel = photos.save_photo_bytes(b"\xff\xd8\xffdemo-jpg", "espresso.JPG", "t1")
        assert rel == "photos/t1.jpg"
        assert photos.resolve_photo_path(rel) is None
        await photos.persist_photo(rel, b"\xff\xd8\xffdemo-jpg")

        # Reload into a new instance
        reloaded_photos = WebPhotoStorage(prefs, max_photo_bytes=1024)
        await reloaded_photos.load([rel])
        assert reloaded_photos.read_photo_bytes(rel) == b"\xff\xd8\xffdemo-jpg"

        # Remove persisted photo
        await reloaded_photos.remove_persisted_photos([rel])
        assert reloaded_photos.read_photo_bytes(rel) is None
        assert f"{PHOTO_STORAGE_PREFIX}{rel}" not in prefs.data

        # Unsupported extension and oversized image rejected cleanly
        with pytest.raises(ValueError, match="Unsupported photo extension"):
            reloaded_photos.save_photo_bytes(b"data", "notes.txt", "t2")

        with pytest.raises(ValueError, match="too large"):
            reloaded_photos.save_photo_bytes(b"x" * 2048, "huge.png", "t2")

        # Quota error on persist rolls back in-memory cache and preserves journal data
        quota_prefs = FakeSharedPreferences(fail_prefix=PHOTO_STORAGE_PREFIX)
        journal = WebJournalRepository(quota_prefs)
        journal.create_coffee(Coffee(name="Saved Bean"))
        await journal.persist()

        quota_photos = WebPhotoStorage(quota_prefs, max_photo_bytes=1024)
        rel_quota = quota_photos.save_photo_bytes(b"small", "pic.png", "t3")
        with pytest.raises(OSError, match="quota"):
            await quota_photos.persist_photo(rel_quota, b"small")
        assert quota_photos.read_photo_bytes(rel_quota) is None

        # Existing saved journal entry remains intact
        check_journal = WebJournalRepository(quota_prefs)
        assert await check_journal.load() is True
        assert [c.name for c in check_journal.list_coffees()] == ["Saved Bean"]

    asyncio.run(_run())
