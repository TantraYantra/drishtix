"""Format and damaged-file tests for scanning, thumbnails and search.

Run with the project interpreter:

    python tests/test_media_formats.py

Every file is generated here, in a temporary folder, so no real photograph is read.
The set covers the supported formats, EXIF orientation, a large image, Unicode names,
exact duplicates, and damaged or partially written files. A damaged file must never
stop a scan or corrupt the library.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TEMP_ROOT = Path(tempfile.mkdtemp(prefix="drishtix-formats-"))
os.environ["LOCALAPPDATA"] = str(TEMP_ROOT)
os.environ.pop("DRISHTIX_DEV_MODELS", None)

from PIL import Image  # noqa: E402

from core import image_limits, recognition, scanner, thumbnails  # noqa: E402
from database import db  # noqa: E402


def _point_database_at(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    db.DB_PATH = root / "drishtix.db"
    db.BACKUPS_DIR = root / "backups"
    thumbnails.THUMBNAILS_DIR = root / "thumbs"
    thumbnails.THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)
    scanner.VIDEO_THUMBNAILS_DIR = root / "video_thumbs"
    scanner.VIDEO_THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)


def _pattern(size: tuple[int, int], mode: str = "RGB") -> Image.Image:
    """A synthetic picture with a clear top-left marker, so orientation is visible."""
    image = Image.new("RGB", size, (40, 110, 180))
    marker = Image.new("RGB", (size[0] // 4, size[1] // 4), (240, 60, 40))
    image.paste(marker, (0, 0))
    return image.convert(mode) if mode != "RGB" else image


def _make_corpus(folder: Path) -> dict[str, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    files: dict[str, Path] = {}

    # Orientation: 300 wide and 200 high, tagged "rotate 90 CW on display" (EXIF 6).
    exif = Image.Exif()
    exif[0x0112] = 6
    rotated = folder / "rotated_exif6.jpg"
    _pattern((300, 200)).save(rotated, "JPEG", quality=90, exif=exif.tobytes())
    files["rotated"] = rotated

    files["jpeg"] = folder / "plain.jpeg"
    _pattern((320, 240)).save(files["jpeg"], "JPEG", quality=90)

    files["png_rgba"] = folder / "alpha.png"
    _pattern((160, 120), "RGBA").save(files["png_rgba"], "PNG")

    files["png_palette"] = folder / "palette.png"
    _pattern((160, 120)).convert("P", palette=Image.ADAPTIVE).save(files["png_palette"], "PNG")

    files["webp"] = folder / "modern.webp"
    _pattern((200, 150)).save(files["webp"], "WEBP", quality=85)

    files["tiff"] = folder / "scan.tiff"
    _pattern((180, 240)).save(files["tiff"], "TIFF")

    files["bmp"] = folder / "old.bmp"
    _pattern((120, 90)).save(files["bmp"], "BMP")

    files["large"] = folder / "large_3000x2000.jpg"
    _pattern((3000, 2000)).save(files["large"], "JPEG", quality=80)

    files["unicode"] = folder / "Фото ünïcode 测试 (1).jpg"
    _pattern((140, 100)).save(files["unicode"], "JPEG", quality=85)

    # Damaged and partially written files. None of these may stop the scan.
    good = files["jpeg"].read_bytes()
    truncated = folder / "truncated.jpg"
    truncated.write_bytes(good[: len(good) // 3])
    files["truncated"] = truncated

    empty = folder / "zero_bytes.jpg"
    empty.write_bytes(b"")
    files["empty"] = empty

    noise = folder / "not_really.png"
    noise.write_bytes(os.urandom(4096))
    files["noise"] = noise

    png_bytes = files["png_rgba"].read_bytes()
    partial = folder / "partial_write.png"
    partial.write_bytes(png_bytes[: len(png_bytes) // 2])
    files["partial"] = partial

    # An exact copy in a subfolder: it must be indexed too.
    copies = folder / "copies"
    copies.mkdir(exist_ok=True)
    duplicate = copies / "plain_copy.jpeg"
    duplicate.write_bytes(good)
    files["duplicate"] = duplicate
    return files


def _scan(folder: Path) -> dict:
    return scanner.scan_folder(folder, lambda *a: None, lambda: False)


def _valid_names() -> set[str]:
    return {"rotated_exif6.jpg", "plain.jpeg", "alpha.png", "palette.png", "modern.webp",
            "scan.tiff", "old.bmp", "large_3000x2000.jpg", "Фото ünïcode 测试 (1).jpg",
            "plain_copy.jpeg"}


def test_supported_formats_index_and_damage_is_contained(root: Path) -> None:
    _point_database_at(root / "formats")
    db.init_db()
    folder = root / "formats" / "library"
    files = _make_corpus(folder)

    result = _scan(folder)

    assert result["status"] == "completed", result
    indexed = {Path(row["path"]).name for row in db.all_photos()}
    missing = _valid_names() - indexed
    assert not missing, f"valid files were not indexed: {missing}"
    # A damaged file is either skipped, or indexed with no thumbnail it cannot produce.
    for key in ("empty", "noise", "truncated", "partial"):
        row = db.photo_by_path(str(files[key]))
        if row is None:
            continue
        assert thumbnails.ensure_thumbnail(row) is None, f"{key} produced a thumbnail"
    assert result["seen"] >= len(_valid_names()), result


def _is_red(pixel: tuple[int, int, int]) -> bool:
    r, g, b = pixel[:3]
    return r > 180 and g < 110 and b < 110


def test_exif_orientation_is_applied_to_thumbnail(root: Path) -> None:
    """A red band along the top of the stored image must end up on the right after EXIF 6.

    Thumbnails are a fixed 520x360 centre crop, so the shape alone cannot show orientation.
    Where the band lands does: upright, the band is along the top; EXIF 6 (rotate 90
    clockwise for display) moves it to the right-hand side.
    """
    _point_database_at(root / "orient")
    db.init_db()
    folder = root / "orient" / "library"
    folder.mkdir(parents=True, exist_ok=True)
    raw = Image.new("RGB", (300, 200), (40, 110, 180))
    raw.paste(Image.new("RGB", (300, 40), (230, 30, 30)), (0, 0))
    exif = Image.Exif()
    exif[0x0112] = 6
    path = folder / "band_exif6.jpg"
    raw.save(path, "JPEG", quality=95, exif=exif.tobytes())
    _scan(folder)
    photo = db.photo_by_path(str(path))
    assert photo is not None
    thumb = thumbnails.ensure_thumbnail(photo)
    assert thumb is not None and thumb.is_file()
    with Image.open(thumb) as opened:
        rgb = opened.convert("RGB")
        width, height = rgb.size
        right_middle = rgb.getpixel((width - 10, height // 2))
        top_middle = rgb.getpixel((width // 2, 6))
    assert _is_red(right_middle), f"band should be on the right after EXIF 6: {right_middle}"
    assert not _is_red(top_middle), f"band must not stay on top: {top_middle}"


def test_thumbnails_decode_for_every_valid_format(root: Path) -> None:
    _point_database_at(root / "thumbs")
    db.init_db()
    folder = root / "thumbs" / "library"
    _make_corpus(folder)
    _scan(folder)
    for photo in db.all_photos():
        if Path(photo["path"]).name not in _valid_names():
            continue
        thumb = thumbnails.ensure_thumbnail(photo)
        assert thumb is not None and thumb.is_file(), photo["path"]
        with Image.open(thumb) as opened:
            opened.load()


def test_rescan_skips_unchanged_and_reindexes_changed(root: Path) -> None:
    _point_database_at(root / "rescan")
    db.init_db()
    folder = root / "rescan" / "library"
    _make_corpus(folder)
    first = _scan(folder)
    second = _scan(folder)
    assert second["skipped"] >= len(_valid_names()) - 1, second
    assert second["errors"] <= first["errors"] + 6, second  # the damaged files only

    changed = folder / "plain.jpeg"
    _pattern((322, 242)).save(changed, "JPEG", quality=90)
    third = _scan(folder)
    assert third["seen"] >= 1, third
    row = db.photo_by_path(str(changed))
    assert row is not None and row["width"] == 322, row


def test_exact_copies_are_indexed_in_other_folders(root: Path) -> None:
    _point_database_at(root / "dup")
    db.init_db()
    folder = root / "dup" / "library"
    files = _make_corpus(folder)
    _scan(folder)
    original = db.photo_by_path(str(files["jpeg"]))
    copy = db.photo_by_path(str(files["duplicate"]))
    assert original is not None and copy is not None
    assert original["file_hash"] == copy["file_hash"]


def test_unicode_name_is_searchable(root: Path) -> None:
    _point_database_at(root / "search")
    db.init_db()
    folder = root / "search" / "library"
    _make_corpus(folder)
    _scan(folder)
    hits = db.smart_search("ünïcode")
    assert any("ünïcode" in row["path"] for row in hits), hits


def test_oversized_image_is_skipped_not_decoded(root: Path) -> None:
    """Above the pixel limit an image is skipped, so a huge or crafted file cannot exhaust memory."""
    _point_database_at(root / "limit")
    db.init_db()
    folder = root / "limit" / "library"
    files = _make_corpus(folder)
    with mock.patch.object(image_limits, "MAX_PIXELS", 1000):
        result = _scan(folder)
        big = db.photo_by_path(str(files["large"]))
        thumb = thumbnails.ensure_thumbnail(big) if big is not None else None
    assert result["status"] == "completed", result
    assert thumb is None, "an image above the limit must not be decoded for a thumbnail"


def test_damaged_files_do_not_stop_rescan_of_others(root: Path) -> None:
    _point_database_at(root / "stop")
    db.init_db()
    folder = root / "stop" / "library"
    _make_corpus(folder)
    with mock.patch.object(scanner, "extract_faces", lambda image: []):
        result = _scan(folder)
    assert result["status"] == "completed", result
    assert recognition.face_recognition_allowed() is False


def main() -> None:
    tests = [
        test_supported_formats_index_and_damage_is_contained,
        test_exif_orientation_is_applied_to_thumbnail,
        test_thumbnails_decode_for_every_valid_format,
        test_rescan_skips_unchanged_and_reindexes_changed,
        test_exact_copies_are_indexed_in_other_folders,
        test_unicode_name_is_searchable,
        test_damaged_files_do_not_stop_rescan_of_others,
        test_oversized_image_is_skipped_not_decoded,
    ]
    failures = 0
    for index, test in enumerate(tests):
        try:
            test(TEMP_ROOT / f"case-{index}")
            print("PASS", test.__name__)
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print("FAIL", test.__name__, exc)
    if failures:
        raise SystemExit(1)
    print("media formats: all tests passed")


if __name__ == "__main__":
    main()
