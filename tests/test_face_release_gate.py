"""Release gate for face recognition.

Run with the project interpreter:

    python tests/test_face_release_gate.py

The public build keeps face recognition off: no face model is downloaded, loaded or
run, photos are still indexed, and existing people and confirmed labels are never
deleted. These tests run with DRISHTIX_DEV_MODELS unset (the public default) and
check that gate. They use a temporary profile and synthetic images only.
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

TEMP_ROOT = Path(tempfile.mkdtemp(prefix="drishtix-facegate-"))
os.environ["LOCALAPPDATA"] = str(TEMP_ROOT)
# The public default: the developer switch must be absent for every test here.
os.environ.pop("DRISHTIX_DEV_MODELS", None)

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from core import recognition, scanner  # noqa: E402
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


def _no_model_download(*args, **kwargs):
    raise AssertionError("a face model was requested in the public build")


def test_public_default_is_off() -> None:
    assert recognition.FACE_RELEASE_APPROVED is False
    assert recognition.face_recognition_allowed() is False


def test_engine_refuses_before_touching_models() -> None:
    with mock.patch.object(recognition, "ensure_local_models", _no_model_download), \
            mock.patch("uniface.detection.RetinaFace", _no_model_download, create=True):
        try:
            recognition.get_engine()
        except RuntimeError as exc:
            assert "not available in this release" in str(exc), str(exc)
        else:
            raise AssertionError("get_engine must refuse in the public build")


def test_extract_faces_refuses_before_touching_models() -> None:
    image = np.zeros((32, 32, 3), dtype=np.uint8)
    with mock.patch.object(recognition, "ensure_local_models", _no_model_download):
        try:
            recognition.extract_faces(image)
        except RuntimeError:
            return
    raise AssertionError("extract_faces must refuse in the public build")


def test_developer_switch_cannot_enable_models_in_frozen_build() -> None:
    """The production executable is frozen. DRISHTIX_DEV_MODELS=1 must not enable any model there."""
    from core import scene
    from core.dev_gate import developer_models_enabled

    os.environ["DRISHTIX_DEV_MODELS"] = "1"
    try:
        # Source run: the switch works (control, so the test is not vacuous).
        assert developer_models_enabled() is True
        assert recognition.face_recognition_allowed() is True
        assert scene.tagging_allowed({"smart_categories": True}) is True

        # Frozen production executable: the same variable must have no effect.
        with mock.patch.object(sys, "frozen", True, create=True):
            assert developer_models_enabled() is False
            assert recognition.face_recognition_allowed() is False
            assert scene.tagging_allowed({"smart_categories": True}) is False
            with mock.patch.object(recognition, "ensure_local_models", _no_model_download):
                try:
                    recognition.get_engine()
                except RuntimeError:
                    pass
                else:
                    raise AssertionError("frozen build must not initialise face models")
    finally:
        os.environ.pop("DRISHTIX_DEV_MODELS", None)


def test_scan_indexes_photos_without_face_detection(root: Path) -> None:
    _point_database_at(root / "scan")
    db.init_db()
    folder = root / "scan" / "photos"
    folder.mkdir(parents=True, exist_ok=True)
    for index in range(3):
        Image.new("RGB", (120, 90), (index * 60, 80, 200)).save(folder / f"p{index}.jpg")

    calls: list[int] = []

    def counting_extract(image):
        calls.append(1)
        return []

    with mock.patch.object(scanner, "extract_faces", counting_extract), \
            mock.patch.object(recognition, "ensure_local_models", _no_model_download):
        result = scanner.scan_folder(folder, lambda *a: None, lambda: False)

    assert calls == [], "face detection must not run in the public build"
    assert result["seen"] == 3, result
    assert result["errors"] == 0, result
    assert len(db.all_photos()) == 3


def test_reindex_never_deletes_confirmed_labels(root: Path) -> None:
    """With the gate closed, the re-index returns before touching any face row."""
    _point_database_at(root / "reindex")
    db.init_db()
    photo = root / "reindex" / "portrait.jpg"
    photo.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (200, 200), (120, 80, 40)).save(photo)
    photo_id = db.add_photo(str(photo), "hash-portrait", 200, 200, photo.stat().st_mtime)
    person_id = db.create_person("Test Person")
    face_id = db.add_face(photo_id, np.ones(512, dtype=np.float32).tobytes(), (10, 10, 80, 80), 0.9)
    db.assign_face(face_id, person_id)

    result = scanner.reindex_existing()

    assert result["status"] == "unavailable", result
    assert result["ai_attempted"] is False, result
    remaining = db.faces_for_photo(photo_id)
    assert [face["id"] for face in remaining] == [face_id], remaining
    assert remaining[0]["person_id"] == person_id, remaining


def main() -> None:
    tests = [
        test_public_default_is_off,
        test_engine_refuses_before_touching_models,
        test_extract_faces_refuses_before_touching_models,
        test_developer_switch_cannot_enable_models_in_frozen_build,
    ]
    failures = 0
    for test in tests:
        try:
            test()
            print("PASS", test.__name__)
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print("FAIL", test.__name__, exc)
    for index, test in enumerate(
        [test_scan_indexes_photos_without_face_detection, test_reindex_never_deletes_confirmed_labels]
    ):
        try:
            test(TEMP_ROOT / f"case-{index}")
            print("PASS", test.__name__)
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print("FAIL", test.__name__, exc)
    if failures:
        raise SystemExit(1)
    print("face release gate: all tests passed")


if __name__ == "__main__":
    main()
