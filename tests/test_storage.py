from __future__ import annotations

from pathlib import Path

import pytest

from coffeelog.storage import AppStorage, resolve_app_data_dir


def test_resolve_app_data_dir_prefers_override_then_flet_env(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    override_dir = tmp_path / "override"
    flet_dir = tmp_path / "flet_env"
    monkeypatch.setenv("FLET_APP_STORAGE_DATA", str(flet_dir))

    assert resolve_app_data_dir(override_dir) == override_dir.resolve()
    assert resolve_app_data_dir() == flet_dir.resolve()


def test_save_resolve_and_delete_photo(tmp_path: Path) -> None:
    source = tmp_path / "camera_shot.JPG"
    source.write_bytes(b"fake-jpeg-bytes")

    storage = AppStorage(tmp_path / "app_data")
    rel_path = storage.save_photo(source, "tasting-123")
    assert rel_path == "photos/tasting-123.jpg"

    resolved = storage.resolve_photo_path(rel_path)
    assert resolved is not None
    assert resolved.is_file()
    assert resolved.read_bytes() == b"fake-jpeg-bytes"

    assert storage.delete_photo(rel_path) is True
    assert storage.delete_photo(rel_path) is False
    assert not resolved.exists()


def test_save_resolve_replace_and_delete_logo(tmp_path: Path) -> None:
    source = tmp_path / "brand_logo.PNG"
    source.write_bytes(b"\x89PNGlogo-bytes")

    storage = AppStorage(tmp_path / "app_data")
    rel_path = storage.save_logo(source, "roaster-1")
    assert rel_path == "logos/roaster-1.png"
    assert storage.read_photo_bytes(rel_path) == b"\x89PNGlogo-bytes"

    resolved = storage.resolve_photo_path(rel_path)
    assert resolved is not None
    assert resolved.is_file()

    # Bytes-based save and replace
    rel_webp = storage.save_logo_bytes(b"RIFFwebp", "new.WEBP", "roaster-1")
    assert rel_webp == "logos/roaster-1.webp"
    assert storage.read_photo_bytes(rel_webp) == b"RIFFwebp"

    assert storage.delete_photo(rel_path) is True
    assert storage.delete_photo(rel_webp) is True
    assert storage.read_photo_bytes(rel_webp) is None

    with pytest.raises(ValueError, match="Invalid roaster_id"):
        storage.save_logo_bytes(b"abc", "logo.png", "../escape")

    with pytest.raises(ValueError, match="Unsupported photo extension"):
        storage.save_logo_bytes(b"abc", "logo.svg", "roaster-2")

    with pytest.raises(ValueError, match="empty"):
        storage.save_logo_bytes(b"", "logo.png", "roaster-2")


def test_save_resolve_replace_and_delete_prep_icon(tmp_path: Path) -> None:
    source = tmp_path / "machine.PNG"
    source.write_bytes(b"\x89PNGprep-icon")

    storage = AppStorage(tmp_path / "app_data")
    rel_path = storage.save_prep_icon(source, "prep-1")
    assert rel_path == "prep_icons/prep-1.png"
    assert storage.read_photo_bytes(rel_path) == b"\x89PNGprep-icon"

    rel_webp = storage.save_prep_icon_bytes(b"RIFFwebp", "icon.WEBP", "prep-1")
    assert rel_webp == "prep_icons/prep-1.webp"
    assert storage.read_photo_bytes(rel_webp) == b"RIFFwebp"

    assert storage.delete_photo(rel_path) is True
    assert storage.delete_photo(rel_webp) is True
    assert storage.read_photo_bytes(rel_webp) is None

    with pytest.raises(ValueError, match="Invalid preparation_id"):
        storage.save_prep_icon_bytes(b"abc", "icon.png", "../bad")

    with pytest.raises(ValueError, match="Unsupported photo extension"):
        storage.save_prep_icon_bytes(b"abc", "icon.svg", "prep-2")


def test_resolve_photo_path_blocks_traversal_and_absolute(tmp_path: Path) -> None:
    storage = AppStorage(tmp_path / "app_data")
    assert storage.resolve_photo_path("../secret.txt") is None
    assert storage.resolve_photo_path("/etc/passwd") is None
    assert storage.resolve_photo_path("other/file.png") is None
    assert storage.resolve_photo_path("photos/sub/file.png") is None
    assert storage.resolve_photo_path("") is None
    assert storage.resolve_photo_path(None) is None


def test_save_photo_rejects_missing_or_unsupported(tmp_path: Path) -> None:
    storage = AppStorage(tmp_path / "app_data")
    with pytest.raises(FileNotFoundError):
        storage.save_photo(tmp_path / "missing.jpg", "t1")

    bad_file = tmp_path / "note.txt"
    bad_file.write_text("hi", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported photo extension"):
        storage.save_photo(bad_file, "t1")


def test_cleanup_photos_removes_multiple(tmp_path: Path) -> None:
    src1 = tmp_path / "a.png"
    src2 = tmp_path / "b.webp"
    src1.write_bytes(b"1")
    src2.write_bytes(b"2")

    storage = AppStorage(tmp_path / "app_data")
    p1 = storage.save_photo(src1, "t1")
    p2 = storage.save_logo(src2, "r2")
    assert storage.cleanup_photos([p1, None, "photos/missing.jpg", p2]) == 2


def test_save_and_read_photo_bytes(tmp_path: Path) -> None:
    storage = AppStorage(tmp_path / "app_data")
    rel_path = storage.save_photo_bytes(b"\x89PNG\r\nfake", "pour_over.PNG", "tasting-bytes")
    assert rel_path == "photos/tasting-bytes.png"
    assert storage.read_photo_bytes(rel_path) == b"\x89PNG\r\nfake"
    assert storage.read_photo_bytes("../secret.png") is None
    assert storage.read_photo_bytes("photos/missing.png") is None

    with pytest.raises(ValueError, match="Unsupported photo extension"):
        storage.save_photo_bytes(b"abc", "doc.pdf", "t1")

    with pytest.raises(ValueError, match="empty"):
        storage.save_photo_bytes(b"", "pic.jpg", "t1")

    with pytest.raises(ValueError, match="Invalid tasting_id"):
        storage.save_photo_bytes(b"abc", "pic.jpg", "../bad")
