"""Regression tests for data-integrity, search, logging and update-check fixes.

Run with the project interpreter:

    python tests/test_regressions.py

Every test uses a temporary profile (LOCALAPPDATA is redirected before any
DrishtiX module is imported) and never reads or writes real user data.
"""
from __future__ import annotations

import logging
import os
import sqlite3
import sys
import tempfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TEMP_ROOT = Path(tempfile.mkdtemp(prefix="drishtix-regress-"))
os.environ["LOCALAPPDATA"] = str(TEMP_ROOT)
# extract_faces is replaced by fakes in these tests; the developer switch enables the face path.
os.environ["DRISHTIX_DEV_MODELS"] = "1"

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import app_paths  # noqa: E402
from core import logging_setup, scanner, thumbnails  # noqa: E402
from database import db  # noqa: E402


def _point_database_at(root: Path) -> None:
    db.DB_PATH = root / "drishtix.db"
    db.BACKUPS_DIR = root / "backups"
    thumbnails.THUMBNAILS_DIR = root / "thumbs"
    scanner.VIDEO_THUMBNAILS_DIR = root / "video_thumbs"
    thumbnails.THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)
    scanner.VIDEO_THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)


def _unit(seed: int, dims: int = 512) -> np.ndarray:
    rng = np.random.default_rng(seed)
    vector = rng.standard_normal(dims).astype(np.float32)
    return vector / np.linalg.norm(vector)


def test_reindex_keeps_labels_when_ai_fails(root: Path) -> None:
    """An AI failure must never delete an existing confirmed label.

    Before the fix, a video that triggered an AI error disabled detection and the
    next photo's face rows were deleted with nothing written back.
    """
    _point_database_at(root / "reindex")
    db.init_db()
    photo = root / "reindex" / "portrait.jpg"
    photo.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (200, 200), (120, 80, 40)).save(photo)
    import cv2

    video = root / "reindex" / "clip.avi"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"MJPG"), 5, (64, 64))
    for _ in range(5):
        writer.write(np.full((64, 64, 3), 90, np.uint8))
    writer.release()

    photo_id = db.add_photo(str(photo), "hash-photo", 200, 200, 0.0, "image")
    db.add_photo(str(video), "hash-video", 64, 64, 0.0, "video")
    face_id = db.add_face(photo_id, _unit(1).tobytes(), (40, 40, 80, 80), 0.9)
    person_id = db.create_person("Asha")
    db.assign_face(face_id, person_id)

    def unavailable(_image):
        raise RuntimeError("model missing")

    # Force the order that exposed the bug: the video is processed before the photo.
    real_all_photos = db.all_photos

    def videos_first(**kwargs):
        rows = real_all_photos(**kwargs)
        return sorted(rows, key=lambda row: row.get("media_type") != "video")

    with mock.patch.object(scanner, "extract_faces", unavailable), mock.patch.object(
        db, "all_photos", videos_first
    ):
        scanner.reindex_existing()

    labelled = [f for f in db.faces_for_photo(photo_id) if f["person_id"] == person_id]
    assert len(labelled) == 1, "confirmed label was removed by a failed rebuild"


def _labelled_photo(root: Path, name: str) -> tuple[int, int, int]:
    """A photo with one confirmed label at (40, 40, 80, 80). Returns (photo, face, person)."""
    photo = root / "reindex" / name
    photo.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (200, 200), (120, 80, 40)).save(photo)
    photo_id = db.add_photo(str(photo), "hash-" + name, 200, 200, 0.0, "image")
    face_id = db.add_face(photo_id, _unit(1).tobytes(), (40, 40, 80, 80), 0.9)
    person_id = db.create_person("Asha " + name)
    db.assign_face(face_id, person_id)
    return photo_id, face_id, person_id


def test_reindex_keeps_label_when_detector_finds_no_face(root: Path) -> None:
    """A detector that returns nothing must not delete a confirmed label.

    Before the fix, the old faces were deleted before the new ones were written, so an
    empty result removed the label.
    """
    _point_database_at(root / "reindex-empty")
    db.init_db()
    photo_id, face_id, person_id = _labelled_photo(root / "reindex-empty", "portrait.jpg")
    with mock.patch.object(scanner, "extract_faces", lambda _image: []):
        scanner.reindex_existing()
    rows = [f for f in db.faces_for_photo(photo_id) if f["person_id"] == person_id]
    assert len(rows) == 1 and rows[0]["id"] == face_id, "label lost when no face was found"


def test_reindex_keeps_label_when_only_a_different_face_is_found(root: Path) -> None:
    """A re-detected face far from the labelled box must not replace the label."""
    _point_database_at(root / "reindex-other")
    db.init_db()
    photo_id, face_id, person_id = _labelled_photo(root / "reindex-other", "group.jpg")
    elsewhere = [((150, 150, 190, 190), _unit(2).tobytes(), 0.9)]
    with mock.patch.object(scanner, "extract_faces", lambda _image: elsewhere):
        scanner.reindex_existing()
    rows = [f for f in db.faces_for_photo(photo_id) if f["person_id"] == person_id]
    assert len(rows) == 1 and rows[0]["id"] == face_id, "label moved to an unrelated face"


def test_reindex_rebuilds_when_labelled_face_is_found_again(root: Path) -> None:
    """When every label is re-detected, the photo is rebuilt and the label follows the face."""
    _point_database_at(root / "reindex-ok")
    db.init_db()
    photo_id, _face_id, person_id = _labelled_photo(root / "reindex-ok", "same.jpg")
    same = [((42, 42, 80, 80), _unit(3).tobytes(), 0.95)]
    with mock.patch.object(scanner, "extract_faces", lambda _image: same):
        scanner.reindex_existing()
    rows = [f for f in db.faces_for_photo(photo_id) if f["person_id"] == person_id]
    assert len(rows) == 1 and rows[0]["x"] == 42, rows


def test_reindex_videos_are_not_face_indexed(root: Path) -> None:
    """Videos are catalogued but never get face rows, matching the scanner."""
    _point_database_at(root / "video_only")
    db.init_db()
    import cv2

    video = root / "video_only" / "clip.avi"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"MJPG"), 5, (64, 64))
    for _ in range(5):
        writer.write(np.full((64, 64, 3), 90, np.uint8))
    writer.release()
    video_id = db.add_photo(str(video), "hash-v", 64, 64, 0.0, "video")

    calls = []
    with mock.patch.object(scanner, "extract_faces", lambda image: calls.append(1) or []):
        scanner.reindex_existing()
    assert not calls, "video frames should not be sent to face detection"
    assert db.faces_for_photo(video_id) == []


def test_fts_upgrade_indexes_existing_photos(root: Path) -> None:
    """A pre-FTS (schema 2) library must be searchable after upgrading."""
    _point_database_at(root / "fts")
    with sqlite3.connect(db.DB_PATH) as legacy:
        legacy.executescript(
            """
            CREATE TABLE photos(
                id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT NOT NULL UNIQUE,
                file_hash TEXT NOT NULL, width INTEGER, height INTEGER, modified REAL,
                scanned_at TEXT NOT NULL, category TEXT DEFAULT 'Unclassified',
                date_taken TEXT, is_favorite INTEGER NOT NULL DEFAULT 0,
                is_archived INTEGER NOT NULL DEFAULT 0, deleted_at TEXT,
                media_type TEXT NOT NULL DEFAULT 'image', duration REAL, thumbnail_path TEXT
            );
            INSERT INTO photos(path,file_hash,scanned_at,category,media_type)
              VALUES('C:/library/sunset_beach.jpg','h1','2024-01-01','Unclassified','image');
            PRAGMA user_version = 2;
            """
        )
    db.init_db()
    with db.connect() as con:
        hits = con.execute(
            "SELECT COUNT(*) FROM photos_fts WHERE photos_fts MATCH 'sunset'"
        ).fetchone()[0]
        version = con.execute("PRAGMA user_version").fetchone()[0]
    assert version == db.SCHEMA_VERSION
    assert hits == 1, "existing photo missing from the Smart Search index after upgrade"


def test_known_face_index_matches_bruteforce(root: Path) -> None:
    """The in-memory index must score exactly like the old per-face scan."""
    _point_database_at(root / "index")
    db.init_db()
    people = {name: db.create_person(name) for name in ("Asha", "Ravi", "Meera")}
    photo_id = db.add_photo("C:/p/x.jpg", "hx", 10, 10, 0.0, "image")
    stored = {}
    for offset, (name, person_id) in enumerate(people.items()):
        for k in range(4):
            blob = _unit(100 * offset + k).tobytes()
            face_id = db.add_face(photo_id, blob, (0, 0, 5, 5), 0.9)
            db.assign_face(face_id, person_id)
            stored.setdefault(person_id, []).append(np.frombuffer(blob, np.float32))

    index = scanner.KnownFaceIndex()
    for probe_seed in (900, 901, 902):
        probe = _unit(probe_seed).tobytes()
        probe_vec = np.frombuffer(probe, np.float32)
        expected = {
            pid: max(float(np.dot(probe_vec, v)) for v in vectors)
            for pid, vectors in stored.items()
        }
        got = dict(index.ranked_scores(probe))
        assert set(got) == set(expected)
        for pid in expected:
            assert abs(got[pid] - expected[pid]) < 1e-5, (pid, got[pid], expected[pid])


def test_logging_reaches_file(root: Path) -> None:
    """Warnings from any DrishtiX module must land in drishtix.log."""
    log_path = root / "logs" / "drishtix.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with mock.patch.object(logging_setup, "LOG_PATH", log_path):
        logging_setup.configure_logging()
    logging.getLogger("core.scanner").warning("regression-probe-scanner")
    logging.getLogger("database.db").warning("regression-probe-db")
    for handler in logging.getLogger().handlers:
        handler.flush()
    text = log_path.read_text(encoding="utf-8")
    assert "regression-probe-scanner" in text
    assert "regression-probe-db" in text


def test_version_comparison(root: Path) -> None:
    assert app_paths.version_tuple("v1.10.0") > app_paths.version_tuple("1.9.0")
    assert app_paths.version_tuple("1.1.0") == (1, 1, 0)
    assert app_paths.version_tuple("not-a-version") is None


def _fake_release(tag: str, url: str = "https://github.com/TantraYantra/drishtix/releases/tag/x"):
    import json

    payload = json.dumps({"tag_name": tag, "name": f"DrishtiX {tag}", "html_url": url}).encode()

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return payload

    return Response()


def test_update_check_states(root: Path) -> None:
    import urllib.error

    with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("offline")):
        result = app_paths.check_for_update()
    assert result["status"] == "error", "offline must not report 'up to date'"

    with mock.patch("urllib.request.urlopen", lambda *a, **k: _fake_release("v" + app_paths.APP_VERSION)):
        assert app_paths.check_for_update()["status"] == "current"

    with mock.patch("urllib.request.urlopen", lambda *a, **k: _fake_release("v99.0.0")):
        result = app_paths.check_for_update()
    assert result["status"] == "available" and result["tag"] == "99.0.0"

    hostile = "https://example.invalid/evil"
    with mock.patch(
        "urllib.request.urlopen", lambda *a, **k: _fake_release("v99.0.0", hostile)
    ):
        result = app_paths.check_for_update()
    assert result["url"] == app_paths.RELEASES_PAGE_URL, "only project release pages may be opened"


def test_module_names_resolve(root: Path) -> None:
    """Names used at runtime must be importable, not only defined in a comment.

    A static check catches the class of bug where a helper referenced a module
    name it never imported (stale thumbnail purge, and the Settings buttons that
    open the data folder and the log file).
    """
    import ast

    for module_path in (
        ROOT / "database" / "db.py",
        ROOT / "ui" / "app.py",
        ROOT / "core" / "scanner.py",
    ):
        tree = ast.parse(module_path.read_text(encoding="utf-8"))
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update((alias.asname or alias.name).split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.update(alias.asname or alias.name for alias in node.names)
        for name in ("os", "THUMBNAILS_DIR", "VIDEO_THUMBNAILS_DIR", "USER_DATA_DIR", "LOG_PATH"):
            used = any(
                isinstance(node, ast.Name) and node.id == name for node in ast.walk(tree)
            )
            if used and name not in imported and not any(
                isinstance(node, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == name for t in node.targets)
                for node in tree.body
            ):
                raise AssertionError(f"{module_path.name} uses {name} without importing it")


def test_exact_copies_in_other_folders_are_indexed(root: Path) -> None:
    """A byte-identical copy in another folder must be indexed so it can be reviewed.

    Rescanning unchanged files still skips them.
    """
    _point_database_at(root / "copies")
    db.init_db()
    photos = root / "copies" / "photos"
    folder_a = photos / "a"
    folder_b = photos / "b"
    folder_a.mkdir(parents=True, exist_ok=True)
    folder_b.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (120, 90), (10, 200, 30)).save(folder_a / "shot.jpg", quality=90)
    (folder_b / "shot.jpg").write_bytes((folder_a / "shot.jpg").read_bytes())

    with mock.patch.object(scanner, "extract_faces", lambda image: []), \
            mock.patch.object(scanner, "SceneTagger", lambda: None):
        first = scanner.scan_folder(photos, lambda *a: None, lambda: False)
        second = scanner.scan_folder(photos, lambda *a: None, lambda: False)
    assert first["seen"] == 2, first
    assert second["skipped"] == 2 and second["seen"] == 0, second
    with db.connect() as con:
        count = con.execute("SELECT COUNT(*) FROM photos").fetchone()[0]
    assert count == 2, count


def test_scan_batch_isolates_failures(root: Path) -> None:
    """A failing call inside a shared scan connection must not undo the batch.

    Rows committed before a batch ends must stay; a failed call is rolled back alone.
    """
    _point_database_at(root / "batch")
    db.init_db()
    db.begin_batch()
    first = db.add_photo(str(root / "batch_a.jpg"), "hash-a", 10, 10, 1.0)
    try:
        db.add_face(987654, b"\x00" * 4, (0, 0, 1, 1), 0.9)  # no such photo: must fail
        raise AssertionError("add_face with a missing photo should fail")
    except AssertionError:
        raise
    except Exception:
        pass
    second = db.add_photo(str(root / "batch_b.jpg"), "hash-b", 10, 10, 1.0)
    db.commit_batch()
    third = db.add_photo(str(root / "batch_c.jpg"), "hash-c", 10, 10, 1.0)
    db.end_batch()
    rows = {row["id"] for row in db.all_photos()}
    assert {first, second, third} <= rows, (rows, first, second, third)
    db.end_batch()  # calling again must be harmless


def main() -> None:
    root = Path(tempfile.mkdtemp(prefix="drishtix-regress-run-"))
    tests = [
        test_reindex_keeps_labels_when_ai_fails,
        test_reindex_keeps_label_when_detector_finds_no_face,
        test_reindex_keeps_label_when_only_a_different_face_is_found,
        test_reindex_rebuilds_when_labelled_face_is_found_again,
        test_reindex_videos_are_not_face_indexed,
        test_fts_upgrade_indexes_existing_photos,
        test_known_face_index_matches_bruteforce,
        test_logging_reaches_file,
        test_version_comparison,
        test_update_check_states,
        test_module_names_resolve,
        test_exact_copies_in_other_folders_are_indexed,
        test_scan_batch_isolates_failures,
    ]
    for test in tests:
        # Each test gets its own folder so database state never leaks between them.
        test(root / test.__name__)
        print(f"ok  {test.__name__}")
    print("DrishtiX regression tests passed.")


if __name__ == "__main__":
    main()
