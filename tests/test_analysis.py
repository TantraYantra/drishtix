"""Tests for model-free photo analysis: duplicates, blur, exposure, scene hints.

Run with the project interpreter:

    python tests/test_analysis.py

Uses a temporary profile (LOCALAPPDATA is redirected before DrishtiX imports)
and synthetic images only. No model is loaded and no real library is touched.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TEMP_ROOT = Path(tempfile.mkdtemp(prefix="drishtix-analysis-"))
os.environ["LOCALAPPDATA"] = str(TEMP_ROOT)

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

from core import analysis, library_analysis, scanner, thumbnails  # noqa: E402
from database import db  # noqa: E402


def scene(seed: int = 0) -> Image.Image:
    """A textured synthetic scene with edges (so blur is measurable)."""
    rng = np.random.default_rng(seed)
    image = Image.new("RGB", (640, 480), (30 + seed * 40 % 200, 120, 200 - seed * 30 % 150))
    draw = ImageDraw.Draw(image)
    for _ in range(25):
        x, y = rng.integers(0, 600), rng.integers(0, 440)
        w, h = rng.integers(20, 120), rng.integers(20, 120)
        colour = tuple(int(c) for c in rng.integers(0, 255, 3))
        draw.rectangle((x, y, x + w, y + h), fill=colour)
    return image


def test_hash_stable_across_resize_and_recompress(root: Path) -> None:
    original = scene(1)
    resized = original.resize((320, 240), Image.Resampling.LANCZOS)
    recompressed_path = root / "recomp.jpg"
    original.save(recompressed_path, quality=60)
    recompressed = Image.open(recompressed_path)
    distance = analysis.hamming(analysis.difference_hash(original), analysis.difference_hash(resized))
    assert distance <= analysis.NEAR_DUPLICATE_BITS, distance
    distance2 = analysis.hamming(analysis.difference_hash(original), analysis.difference_hash(recompressed))
    assert distance2 <= analysis.NEAR_DUPLICATE_BITS, distance2


def test_hash_separates_different_scenes(root: Path) -> None:
    distances = [
        analysis.hamming(analysis.difference_hash(scene(1)), analysis.difference_hash(scene(s)))
        for s in (2, 3, 4)
    ]
    assert min(distances) > analysis.NEAR_DUPLICATE_BITS, distances


def test_near_duplicate_grouping(root: Path) -> None:
    a = analysis.difference_hash(scene(1))
    b = analysis.difference_hash(scene(1).resize((300, 225)))
    c = analysis.difference_hash(scene(5))
    groups = analysis.near_duplicate_groups({10: a, 11: b, 12: c})
    assert groups == [[10, 11]], groups


def test_blur_and_exposure_flags(root: Path) -> None:
    # Sensor-like texture gives the sharp sample real high-frequency detail.
    texture = np.random.default_rng(3).normal(0, 14, (480, 640, 3))
    sharp = np.clip(np.asarray(scene(2).convert("RGB")) + texture, 0, 255).astype(np.uint8)[:, :, ::-1].copy()
    blurred_pil = Image.fromarray(np.asarray(sharp[:, :, ::-1])).filter(ImageFilter.GaussianBlur(radius=6))
    blurred = np.asarray(blurred_pil)[:, :, ::-1].copy()
    dark = np.full((400, 600, 3), 12, np.uint8)
    bright = np.full((400, 600, 3), 250, np.uint8)

    sharp_result = analysis.analyse_bgr(sharp)
    assert analysis.FLAG_BLURRY not in sharp_result["flags"], sharp_result
    blurred_result = analysis.analyse_bgr(blurred)
    assert analysis.FLAG_BLURRY in blurred_result["flags"], blurred_result
    assert analysis.FLAG_DARK in analysis.analyse_bgr(dark)["flags"]
    assert analysis.FLAG_OVEREXPOSED in analysis.analyse_bgr(bright)["flags"]
    assert analysis.FLAG_LOW_RES in analysis.analyse_bgr(np.zeros((200, 300, 3), np.uint8))["flags"]


def test_scene_hints(root: Path) -> None:
    assert analysis.scene_hint("Screenshot_2026.png", 800, 600, True, None) == "Screenshot"
    assert analysis.scene_hint("IMG_0001.jpg", 1080, 2340, False, None) == "Screenshot"
    assert analysis.scene_hint("IMG_0002.jpg", 4032, 3024, True, None) == "Photo"
    page = np.full((800, 600, 3), 250, np.uint8)
    cv2.putText(page, "Invoice text", (40, 120), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 0), 3)
    assert analysis.scene_hint("scan.jpg", 600, 800, True, page) == "Document"


def test_end_to_end_library_analysis(root: Path) -> None:
    profile = root / "e2e"
    db.DB_PATH = profile / "drishtix.db"
    db.BACKUPS_DIR = profile / "backups"
    thumbnails.THUMBNAILS_DIR = profile / "thumbs"
    scanner.VIDEO_THUMBNAILS_DIR = profile / "video"
    thumbnails.THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)
    scanner.VIDEO_THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)
    db.init_db()

    photos = profile / "photos"
    photos.mkdir(parents=True, exist_ok=True)
    scene(7).save(photos / "original.jpg", quality=92)
    scene(7).save(photos / "original_copy.jpg", quality=92)  # identical bytes
    scene(7).resize((400, 300)).save(photos / "resized.jpg", quality=70)  # visually similar
    scene(7).filter(ImageFilter.GaussianBlur(12)).save(photos / "blurry.jpg")
    Image.new("RGB", (800, 600), (8, 8, 8)).save(photos / "dark.jpg")
    scene(9).save(photos / "unrelated.jpg")

    for path in sorted(photos.iterdir()):
        digest = scanner.file_digest(path)
        db.add_photo(str(path), digest, 0, 0, path.stat().st_mtime, "image", None, None)

    result = library_analysis.analyse_library()
    assert result["status"] == "completed" and result["errors"] == 0, result

    flagged = {Path(p["path"]).name: p["quality_flags"] for p in db.photos_with_flag(analysis.FLAG_BLURRY)}
    assert "blurry.jpg" in flagged, flagged
    dark = {Path(p["path"]).name for p in db.photos_with_flag(analysis.FLAG_DARK)}
    assert "dark.jpg" in dark

    groups = library_analysis.duplicate_groups()
    exact_names = sorted(sorted(Path(p["path"]).name for p in g) for g in groups["exact"])
    assert exact_names == [["original.jpg", "original_copy.jpg"]], exact_names
    similar_names = [sorted(Path(p["path"]).name for p in g) for g in groups["similar"]]
    assert any({"original.jpg", "resized.jpg"} <= set(names) for names in similar_names), similar_names
    assert not any("unrelated.jpg" in names for names in similar_names), similar_names

    again = library_analysis.analyse_library()
    assert again["total"] == 0, "analysed photos must not be re-analysed"


def test_schema_v5_columns(root: Path) -> None:
    with db.connect() as con:
        cols = {row[1] for row in con.execute("PRAGMA table_info(photos)")}
    for name in ("dhash", "blur_variance", "mean_luma", "quality_flags", "scene_hint", "analysed_at"):
        assert name in cols, name
    assert db.SCHEMA_VERSION >= 5


def main() -> None:
    root = Path(tempfile.mkdtemp(prefix="drishtix-analysis-run-"))
    tests = [
        test_hash_stable_across_resize_and_recompress,
        test_hash_separates_different_scenes,
        test_near_duplicate_grouping,
        test_blur_and_exposure_flags,
        test_scene_hints,
        test_end_to_end_library_analysis,
        test_schema_v5_columns,
    ]
    for test in tests:
        (root / test.__name__).mkdir(parents=True, exist_ok=True)
        test(root / test.__name__)
        print(f"ok  {test.__name__}")
    print("DrishtiX analysis tests passed.")


if __name__ == "__main__":
    main()
