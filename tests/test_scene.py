"""Tests for smart categories (scene tagging).

Run with the project interpreter:

    python tests/test_scene.py

Every test uses a temporary profile and never reads user photos. The model is not
downloaded by these tests: download behaviour is checked with a stubbed fetcher. If
DRISHTIX_TEST_SCENE_MODEL points at a copy of mobilenetv2-7.onnx, one extra test
runs real inference with network access blocked.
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

TEMP_ROOT = Path(tempfile.mkdtemp(prefix="drishtix-scene-"))
os.environ["LOCALAPPDATA"] = str(TEMP_ROOT)
# These tests exercise the model, which the public release does not run. Enable it here only.
os.environ["DRISHTIX_DEV_MODELS"] = "1"

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from core import scanner, scene  # noqa: E402
from database import db  # noqa: E402


def _point_database_at(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    db.DB_PATH = root / "drishtix.db"
    db.BACKUPS_DIR = root / "backups"
    from core import thumbnails

    thumbnails.THUMBNAILS_DIR = root / "thumbs"
    thumbnails.THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)
    scanner.VIDEO_THUMBNAILS_DIR = root / "video_thumbs"
    scanner.VIDEO_THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)


def _logits_with_peak(index: int, peak: float = 30.0) -> np.ndarray:
    logits = np.zeros((1, 1000), dtype=np.float32)
    logits[0, index] = peak
    return logits


def test_labels_and_groups(root: Path) -> None:
    names = scene._label_names()
    assert len(names) == 1000
    assert names[967] == "espresso", names[967]
    assert names[970] == "alp", names[970]
    assert names[151] == "Chihuahua", names[151]
    members = scene.group_members()
    assert set(members) == {group for group, _ in scene.CATEGORY_GROUPS}
    for group, indices in members.items():
        assert indices, f"{group} has no classes"
    # Named groups must resolve every listed name, so a typo cannot silently drop a class.
    assert len(members["Vehicles"]) == len(scene._VEHICLE_NAMES)
    assert len(members["Buildings"]) == len(scene._BUILDING_NAMES)
    assert len(members["Documents & screens"]) == len(scene._DOCUMENT_NAMES)
    # "fire screen" is a fireplace guard, not a computer screen.
    fire_screen = names.index("fire screen")
    assert fire_screen not in members["Documents & screens"]
    # No class belongs to two groups, so each class adds to one tag only.
    seen: dict[int, str] = {}
    for group, indices in members.items():
        for index in indices:
            assert index not in seen, f"class {names[index]} in {seen[index]} and {group}"
            seen[index] = group
    print("ok  labels and category groups are consistent")


def test_tags_from_logits(root: Path) -> None:
    assert scene.tags_from_logits(np.zeros((1, 1000), dtype=np.float32)) == {}, (
        "a flat output must give no tags"
    )
    food = scene.tags_from_logits(_logits_with_peak(967))
    assert set(food) == {"Food & drink"} and food["Food & drink"] > 0.99, food
    assert "Landscapes" in scene.tags_from_logits(_logits_with_peak(970))
    assert "Pets" in scene.tags_from_logits(_logits_with_peak(151))
    assert "Animals" in scene.tags_from_logits(_logits_with_peak(10))  # a non-pet animal
    assert "Pets" not in scene.tags_from_logits(_logits_with_peak(10))
    print("ok  confident classes produce the expected tags; flat output gives none")


def test_preprocess(root: Path) -> None:
    image = Image.new("RGB", (640, 480), (255, 255, 255))
    tensor = scene.preprocess(image)
    assert tensor.shape == (1, 3, 224, 224), tensor.shape
    assert tensor.dtype == np.float32
    white = (1.0 - scene.MEAN) / scene.STD
    assert np.allclose(tensor[0, :, 100, 100], white, atol=1e-4)
    print("ok  preprocessing gives a 224x224 normalised NCHW tensor")


def test_database_roundtrip(root: Path) -> None:
    _point_database_at(root / "db")
    db.init_db()
    photo = root / "db" / "dinner.jpg"
    Image.new("RGB", (64, 64), (200, 100, 50)).save(photo)
    photo_id = db.add_photo(str(photo), "hash-1", 64, 64, 0.0, "image", None, None)
    db.set_scene_tags(photo_id, scene.MODEL_ID, {"Food & drink": 0.8, "Documents & screens": 0.25})
    assert db.scene_tags(photo_id) == {"Food & drink": 0.8, "Documents & screens": 0.25}
    assert sorted(db.tag_counts()) == [("Documents & screens", 1), ("Food & drink", 1)]
    found = [p["id"] for p in db.all_photos(search="food")]
    assert photo_id in found, "smart tags must be searchable"
    assert photo_id not in [p["id"] for p in db.all_photos(search="landscape")]

    # A photo with no confident tag is recorded as processed, with no tag rows.
    other = root / "db" / "blank.jpg"
    Image.new("RGB", (64, 64), (1, 1, 1)).save(other)
    other_id = db.add_photo(str(other), "hash-2", 64, 64, 0.0, "image", None, None)
    db.set_scene_tags(other_id, scene.MODEL_ID, {})
    assert db.scene_tags(other_id) == {}
    assert db.photo_by_path(str(other))["scene_model"] == scene.MODEL_ID

    # Tags are removed with their photo.
    with db.connect() as con:
        con.execute("DELETE FROM photos WHERE id=?", (photo_id,))
    assert db.scene_tags(photo_id) == {}
    print("ok  tags store, search, count and cascade-delete correctly")


class _FakeTagger:
    def __init__(self, tags: dict[str, float] | None = None, fail: str | None = None) -> None:
        self.tags = tags or {"Food & drink": 0.9}
        self.fail = fail
        self.calls = 0

    def tags_for(self, image):  # noqa: ANN001
        self.calls += 1
        if self.fail:
            raise RuntimeError(self.fail)
        return dict(self.tags)


def _write_photos(folder: Path, names: list[str]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for index, name in enumerate(names):
        Image.new("RGB", (120, 90), (index * 40 % 255, 90, 200)).save(folder / name)


def test_scan_tags_new_and_previously_indexed_photos(root: Path) -> None:
    _point_database_at(root / "scan")
    db.init_db()
    folder = root / "scan" / "photos"
    _write_photos(folder, ["a.jpg", "b.jpg"])
    with mock.patch.object(scanner, "extract_faces", lambda image: []), \
            mock.patch.object(scanner, "_settings", lambda: {"smart_categories": False}):
        scanner.scan_folder(folder, lambda *a: None, lambda: False)
    for row in db.all_photos():
        record = db.photo_by_path(row["path"])
        assert record["scene_model"] is None and db.scene_tags(record["id"]) == {}

    # Second scan with smart categories on: photos already indexed (unchanged) get tagged.
    fake = _FakeTagger()
    with mock.patch.object(scanner, "extract_faces", lambda image: []), \
            mock.patch.object(scanner, "SceneTagger", lambda: fake), \
            mock.patch.object(scanner, "_settings", lambda: {"smart_categories": True}):
        result = scanner.scan_folder(folder, lambda *a: None, lambda: False)
    assert result["status"] == "completed", result
    assert result["ai_warning"] is None, result
    rows = db.all_photos()
    assert len(rows) == 2
    assert all(db.scene_tags(row["id"]) == {"Food & drink": 0.9} for row in rows), rows
    assert all(db.photo_by_path(row["path"])["scene_model"] == scene.MODEL_ID for row in rows)
    calls_after_second = fake.calls

    # A third scan does not classify photos again.
    with mock.patch.object(scanner, "extract_faces", lambda image: []), \
            mock.patch.object(scanner, "SceneTagger", lambda: fake), \
            mock.patch.object(scanner, "_settings", lambda: {"smart_categories": True}):
        scanner.scan_folder(folder, lambda *a: None, lambda: False)
    assert fake.calls == calls_after_second, "tagged photos must not be classified again"
    print("ok  scan tags new photos, tags existing ones once, and skips them afterwards")


def test_scan_survives_unavailable_model(root: Path) -> None:
    _point_database_at(root / "offline")
    db.init_db()
    folder = root / "offline" / "photos"
    _write_photos(folder, ["x.jpg", "y.jpg", "z.jpg"])
    fake = _FakeTagger(fail="The smart-category model is missing and could not be downloaded.")
    with mock.patch.object(scanner, "extract_faces", lambda image: []), \
            mock.patch.object(scanner, "SceneTagger", lambda: fake), \
            mock.patch.object(scanner, "_settings", lambda: {"smart_categories": True}):
        result = scanner.scan_folder(folder, lambda *a: None, lambda: False)
    assert result["status"] == "completed"
    assert result["seen"] == 3, result
    assert result["ai_warning"] and "Smart categories are unavailable" in result["ai_warning"], result
    assert all(db.scene_tags(row["id"]) == {} for row in db.all_photos())
    print("ok  an unavailable model leaves photos indexed and reports a clear warning")


def test_public_release_never_runs_the_model(root: Path) -> None:
    """The release gate keeps the MobileNetV2 model out of the public build."""
    from unittest import mock as _mock

    with _mock.patch.dict(os.environ, {}, clear=False):
        os.environ.pop("DRISHTIX_DEV_MODELS", None)
        with _mock.patch.object(scene, "MODEL_RELEASE_APPROVED", False):
            assert scene.tagging_allowed({"smart_categories": True}) is False
        with _mock.patch.object(scene, "MODEL_RELEASE_APPROVED", True):
            assert scene.tagging_allowed({"smart_categories": True}) is True
            assert scene.tagging_allowed({"smart_categories": False}) is False
    os.environ["DRISHTIX_DEV_MODELS"] = "1"
    print("ok  the release gate blocks the model unless it is approved or in development")


def test_model_is_fetched_only_from_pinned_url(root: Path) -> None:
    import uniface.model_store as model_store

    requested: list[str] = []

    def offline(url, dest, expected_hash=None, timeout=60, max_retries=3):  # noqa: ANN001
        requested.append((url, expected_hash))
        raise ConnectionError("simulated offline")

    with mock.patch.object(model_store, "download_file", offline):
        try:
            scene.ensure_model()
        except RuntimeError as exc:
            assert "GitHub" in str(exc)
        else:
            raise AssertionError("offline download must fail with a clear error")
    assert requested == [(scene.MODEL_URL, scene.MODEL_SHA256)], requested
    assert scene.MODEL_URL.startswith("https://github.com/onnx/models/")
    print("ok  the model URL is pinned to the ONNX Model Zoo and its SHA-256 is enforced")


def test_real_inference_when_model_supplied(root: Path) -> None:
    source = os.environ.get("DRISHTIX_TEST_SCENE_MODEL")
    if not source or not Path(source).is_file():
        print("skip real inference: set DRISHTIX_TEST_SCENE_MODEL to a copy of mobilenetv2-7.onnx")
        return
    import shutil

    import uniface.model_store as model_store

    scene.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, scene.MODELS_DIR / scene.MODEL_FILE)

    def no_network(*args, **kwargs):  # noqa: ANN001
        raise AssertionError("network access attempted")

    image = Image.new("RGB", (400, 300), (30, 160, 60))
    with mock.patch.object(model_store, "download_file", no_network):
        tagger = scene.SceneTagger()
        tags = tagger.tags_for(image)
    assert isinstance(tags, dict)
    assert all(0 < score <= 1 for score in tags.values()), tags
    print(f"ok  real inference runs offline with the pinned model (tags for a green frame: {tags})")


def main() -> None:
    root = Path(tempfile.mkdtemp(prefix="drishtix-scene-run-"))
    tests = [
        test_labels_and_groups,
        test_tags_from_logits,
        test_preprocess,
        test_database_roundtrip,
        test_scan_tags_new_and_previously_indexed_photos,
        test_scan_survives_unavailable_model,
        test_public_release_never_runs_the_model,
        test_model_is_fetched_only_from_pinned_url,
        test_real_inference_when_model_supplied,
    ]
    for test in tests:
        test(root / test.__name__)
    print("DrishtiX smart-category tests passed.")


if __name__ == "__main__":
    main()
