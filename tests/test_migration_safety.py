"""Migration safety: no schema upgrade without a restore point.

Run with the project interpreter:

    python tests/test_migration_safety.py

Uses a temporary profile and synthetic data only. An older library must never be
migrated when its backup could not be written, and two backups written in the
same second must not overwrite each other.
"""
from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TEMP_ROOT = Path(tempfile.mkdtemp(prefix="drishtix-migrate-"))
os.environ["LOCALAPPDATA"] = str(TEMP_ROOT)
os.environ.pop("DRISHTIX_DEV_MODELS", None)

from core import thumbnails  # noqa: E402
from database import db  # noqa: E402


def _point_database_at(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    db.DB_PATH = root / "drishtix.db"
    db.BACKUPS_DIR = root / "backups"
    thumbnails.THUMBNAILS_DIR = root / "thumbs"
    thumbnails.THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)
    from core import scanner

    scanner.VIDEO_THUMBNAILS_DIR = root / "video_thumbs"
    scanner.VIDEO_THUMBNAILS_DIR.mkdir(parents=True, exist_ok=True)


def _write_schema3_library(path: Path) -> None:
    """A minimal older library (user_version 3) with one photo and one confirmed label."""
    con = sqlite3.connect(str(path))
    con.executescript(
        """
        CREATE TABLE photos(
            id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT NOT NULL UNIQUE,
            file_hash TEXT NOT NULL, width INTEGER, height INTEGER, modified REAL,
            scanned_at TEXT NOT NULL);
        CREATE TABLE people(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            created_at TEXT NOT NULL);
        CREATE TABLE faces(id INTEGER PRIMARY KEY AUTOINCREMENT,
            photo_id INTEGER NOT NULL, person_id INTEGER, embedding BLOB NOT NULL,
            x INTEGER NOT NULL, y INTEGER NOT NULL, w INTEGER NOT NULL, h INTEGER NOT NULL,
            confidence REAL, created_at TEXT NOT NULL);
        INSERT INTO photos(path, file_hash, width, height, modified, scanned_at)
            VALUES ('C:/synthetic/a.jpg', 'h1', 10, 10, 0, '2026-01-01');
        INSERT INTO people(name, created_at) VALUES ('Label Kept', '2026-01-01');
        INSERT INTO faces(photo_id, person_id, embedding, x, y, w, h, confidence, created_at)
            VALUES (1, 1, x'00', 1, 1, 5, 5, 0.9, '2026-01-01');
        PRAGMA user_version = 3;
        """
    )
    con.commit()
    con.close()


def _version(path: Path) -> int:
    con = sqlite3.connect(str(path))
    try:
        return int(con.execute("PRAGMA user_version").fetchone()[0])
    finally:
        con.close()


def test_upgrade_refused_when_backup_fails(root: Path) -> None:
    _point_database_at(root / "refuse")
    _write_schema3_library(db.DB_PATH)
    before = db.DB_PATH.read_bytes()

    with mock.patch.object(db, "_backup_database", return_value=None):
        try:
            db.init_db()
        except RuntimeError as exc:
            assert "backup" in str(exc).lower(), str(exc)
        else:
            raise AssertionError("init_db must not migrate without a backup")

    assert _version(db.DB_PATH) == 3, "schema must stay at the old version"
    assert db.DB_PATH.read_bytes() == before, "the library file must be unchanged"


def test_upgrade_with_backup_keeps_labels(root: Path) -> None:
    _point_database_at(root / "upgrade")
    _write_schema3_library(db.DB_PATH)

    db.init_db()

    assert _version(db.DB_PATH) == db.SCHEMA_VERSION
    backups = list(db.BACKUPS_DIR.glob("drishtix-*.db"))
    assert len(backups) == 1, backups
    assert _version(backups[0]) == 3, "the backup holds the pre-upgrade library"
    con = sqlite3.connect(str(db.DB_PATH))
    try:
        labelled = con.execute(
            "SELECT COUNT(*) FROM faces WHERE person_id IS NOT NULL"
        ).fetchone()[0]
        photos = con.execute("SELECT COUNT(*) FROM photos").fetchone()[0]
    finally:
        con.close()
    assert labelled == 1 and photos == 1, (labelled, photos)


def test_backups_in_the_same_second_do_not_overwrite(root: Path) -> None:
    _point_database_at(root / "collide")
    _write_schema3_library(db.DB_PATH)
    fixed = mock.Mock()
    fixed.strftime.return_value = "20260101-000000"
    with mock.patch.object(db, "datetime") as fake_datetime:
        fake_datetime.now.return_value = fixed
        first = db._backup_database()
        second = db._backup_database()
    assert first is not None and second is not None
    assert first != second, "the second backup must not reuse the first file name"
    assert first.is_file() and second.is_file()


def test_legacy_wal_data_survives_profile_copy(root: Path) -> None:
    """Unflushed rows in a PeopleLens -wal file must reach drishtix.db after the copy.

    The legacy writer stays open, so its row is only in the -wal file, as after a
    crash. Renaming just the main file used to lose that row.
    """
    import app_paths

    base = root / "TantraYantra"
    legacy_root = base / "PeopleLens"
    new_root = base / "DrishtiX"
    legacy_root.mkdir(parents=True)
    writer = sqlite3.connect(str(legacy_root / "peoplelens.db"))
    writer.execute("PRAGMA journal_mode=WAL")
    writer.execute("CREATE TABLE photos(id INTEGER PRIMARY KEY, path TEXT)")
    writer.execute("INSERT INTO photos(path) VALUES ('C:/unflushed.jpg')")
    writer.commit()
    try:
        assert (legacy_root / "peoplelens.db-wal").stat().st_size > 0
        with mock.patch.multiple(
            app_paths,
            USER_DATA_DIR=new_root,
            DATABASE_PATH=new_root / "drishtix.db",
            LEGACY_APP_NAME="PeopleLens",
            LEGACY_DB_NAME="peoplelens.db",
        ):
            app_paths.migrate_previous_profile()
    finally:
        writer.close()

    migrated = sqlite3.connect(str(new_root / "drishtix.db"))
    try:
        rows = migrated.execute("SELECT path FROM photos").fetchall()
    finally:
        migrated.close()
    assert rows == [("C:/unflushed.jpg",)], rows
    assert not (new_root / "peoplelens.db-wal").exists()
    assert (legacy_root / "peoplelens.db").is_file(), "the PeopleLens original must be kept"
    assert (new_root / "migrated-from-peoplelens.txt").is_file()


def main() -> None:
    tests = [
        test_upgrade_refused_when_backup_fails,
        test_upgrade_with_backup_keeps_labels,
        test_backups_in_the_same_second_do_not_overwrite,
        test_legacy_wal_data_survives_profile_copy,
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
    print("migration safety: all tests passed")


if __name__ == "__main__":
    main()
