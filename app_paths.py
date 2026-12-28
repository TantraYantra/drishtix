"""Centralised paths and small persistence helpers for DrishtiX.

Installed application assets stay beside the executable (inside PyInstaller's
bundle directory). Mutable user data lives under
``%LOCALAPPDATA%\\TantraYantra\\DrishtiX`` on Windows so the app keeps working
when it is installed somewhere read-only such as ``Program Files``.

The functions in this module never delete user photos or overwrite an existing
user database.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

APP_NAME = "DrishtiX"
COMPANY_NAME = "TantraYantra"
APP_VERSION = "1.2.0"
APP_TAGLINE = "Your Photos. Your People. Your Memories."

# The product shipped as "PeopleLens" up to 1.0.0. Its profile is copied once,
# never moved or deleted, so an existing library survives the rename.
LEGACY_APP_NAME = "PeopleLens"
LEGACY_DB_NAME = "peoplelens.db"

# Assets bundled with the application. In a PyInstaller onedir build this is
# the ``_internal`` directory that contains the collected ``assets`` folder.
APP_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
EXE_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else APP_DIR
IS_FROZEN = bool(getattr(sys, "frozen", False))

DEFAULT_SETTINGS: dict[str, Any] = {
    "theme": "Dark",
    "auto_assign": False,
    "review_threshold": 0.38,
    "auto_threshold": 0.52,
    "group_by_month": True,
}

logger = logging.getLogger(__name__)


def get_user_data_dir() -> Path:
    """Return the per-user writable data directory for DrishtiX."""
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA")
        if base:
            return Path(base) / COMPANY_NAME / APP_NAME
    base = os.environ.get("XDG_DATA_HOME")
    if base:
        return Path(base) / COMPANY_NAME / APP_NAME
    return Path.home() / ".local" / "share" / COMPANY_NAME / APP_NAME


USER_DATA_DIR = get_user_data_dir()
SETTINGS_PATH = USER_DATA_DIR / "settings.json"
DATABASE_PATH = USER_DATA_DIR / "drishtix.db"
VIDEO_THUMBNAILS_DIR = USER_DATA_DIR / "video_thumbnails"
THUMBNAILS_DIR = USER_DATA_DIR / "thumbnails"
MODELS_DIR = USER_DATA_DIR / "models"
BACKUPS_DIR = USER_DATA_DIR / "backups"
LOG_PATH = USER_DATA_DIR / "drishtix.log"


def asset_path(*parts: str) -> Path:
    """Resolve a bundled asset path without relying on the current directory."""
    return APP_DIR.joinpath("assets", *parts)


def _consolidate_legacy_database(legacy_db: Path) -> None:
    """Turn the copied PeopleLens database into drishtix.db, keeping unflushed WAL data.

    Renaming only the main file would leave its -wal file behind, and changes that
    were not yet checkpointed would be lost. SQLite's backup API reads the database
    together with its WAL and writes one complete file. The copied legacy files are
    removed only from the new DrishtiX folder; the PeopleLens originals are not touched.
    """
    staging = DATABASE_PATH.with_name(DATABASE_PATH.name + ".migrating")
    staging.unlink(missing_ok=True)
    source = sqlite3.connect(str(legacy_db))
    try:
        target = sqlite3.connect(str(staging))
        try:
            source.backup(target)
            if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise sqlite3.DatabaseError("integrity check failed after migration copy")
        finally:
            target.close()
    finally:
        source.close()
    os.replace(staging, DATABASE_PATH)
    for suffix in ("", "-wal", "-shm"):
        (legacy_db.parent / (legacy_db.name + suffix)).unlink(missing_ok=True)


def migrate_previous_profile() -> None:
    """Copy the pre-rename ``PeopleLens`` profile into the DrishtiX folder once.

    Only a copy is made: the previous folder stays exactly as it was, so a bad
    migration can never destroy a user's library. The copy is skipped when this
    profile already has a database, and a marker file prevents it running twice.
    """
    previous = USER_DATA_DIR.parent / LEGACY_APP_NAME
    marker = USER_DATA_DIR / "migrated-from-peoplelens.txt"
    if previous == USER_DATA_DIR or not previous.is_dir() or marker.exists():
        return
    if DATABASE_PATH.exists():
        return

    try:
        shutil.copytree(
            previous,
            USER_DATA_DIR,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("*.log", "*.tmp"),
        )
    except OSError:
        logger.warning("Could not copy the previous DrishtiX profile", exc_info=True)
        return

    legacy_db = USER_DATA_DIR / LEGACY_DB_NAME
    if legacy_db.is_file() and not DATABASE_PATH.exists():
        try:
            _consolidate_legacy_database(legacy_db)
        except (OSError, sqlite3.Error):
            # Nothing is marked as migrated, so the next start tries again. The original
            # PeopleLens folder is untouched in every case.
            logger.warning("Could not move the migrated database into place", exc_info=True)
            return

    try:
        marker.write_text(
            f"Copied from {previous} on first start of {APP_NAME} {APP_VERSION}.\n"
            "The previous folder was left unchanged and can be deleted once the "
            "library opens correctly.\n",
            encoding="utf-8",
        )
    except OSError:
        pass
    logger.info("Copied the previous profile from %s", previous)


def ensure_user_data() -> Path:
    """Create the user-data folders and migrate legacy project-local data once.

    A legacy file is copied only when its destination does not already exist.
    Existing user data is never overwritten.
    """
    migrate_previous_profile()
    USER_DATA_DIR.mkdir(parents=True, exist_ok=True)
    for folder in (VIDEO_THUMBNAILS_DIR, THUMBNAILS_DIR, MODELS_DIR, BACKUPS_DIR):
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError:
            logger.warning("Could not create data folder: %s", folder, exc_info=True)

    legacy_dir = APP_DIR / "data"
    if legacy_dir.is_dir() and legacy_dir != USER_DATA_DIR:
        for name in ("settings.json", "drishtix.db"):
            source = legacy_dir / name
            destination = USER_DATA_DIR / name
            if source.is_file() and not destination.exists():
                try:
                    shutil.copy2(source, destination)
                    logger.info("Migrated legacy %s to %s", name, destination)
                except OSError:
                    logger.warning("Could not migrate legacy %s", source, exc_info=True)
        old_thumbnails = legacy_dir / "video_thumbnails"
        if old_thumbnails.is_dir():
            for item in old_thumbnails.iterdir():
                target = VIDEO_THUMBNAILS_DIR / item.name
                if item.is_file() and not target.exists():
                    try:
                        shutil.copy2(item, target)
                    except OSError:
                        logger.warning("Could not migrate thumbnail %s", item, exc_info=True)
    return USER_DATA_DIR


def load_settings() -> dict[str, Any]:
    """Load settings, merging them with safe defaults."""
    settings = dict(DEFAULT_SETTINGS)
    try:
        if SETTINGS_PATH.is_file():
            raw = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                settings.update(raw)
    except (OSError, ValueError, TypeError):
        logger.warning("settings.json could not be read; using defaults", exc_info=True)
    return settings


def save_settings(settings: dict[str, Any]) -> None:
    """Atomically save settings so a crash cannot leave a half-written file."""
    ensure_user_data()
    temporary = SETTINGS_PATH.with_suffix(".json.tmp")
    payload = json.dumps(settings, indent=2, ensure_ascii=False)
    temporary.write_text(payload, encoding="utf-8")
    os.replace(temporary, SETTINGS_PATH)


def get_version() -> str:
    """Read the bundled VERSION file, falling back to the code constant."""
    try:
        version = (APP_DIR / "VERSION").read_text(encoding="utf-8").strip()
        if version:
            return version
    except OSError:
        pass
    return APP_VERSION


def format_timestamp(value: str | None, fallback: str = "") -> str:
    """Format an ISO-ish database timestamp for display."""
    if not value:
        return fallback
    text = str(value).replace("T", " ")
    return text[:16]


def human_bytes(size: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.1f} TB"


def utc_stamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def windows_prefers_light_theme() -> bool:
    """Detect Windows light/dark mode from the registry.

    Returns True when the system is configured for light apps, False for dark
    or when the setting cannot be read.
    """
    if os.name != "nt":
        return False
    try:
        import winreg

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        )
        value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
        winreg.CloseKey(key)
        return bool(value)
    except Exception:
        return False


RELEASES_API_URL = "https://api.github.com/repos/TantraYantra/drishtix/releases/latest"
RELEASES_PAGE_URL = "https://github.com/TantraYantra/drishtix/releases"


def version_tuple(text: str) -> tuple[int, ...] | None:
    """Parse ``1.2.3`` (optionally prefixed with ``v``) into comparable integers."""
    cleaned = str(text or "").strip().lstrip("vV")
    # "1.2.0-rc1" compares as 1.2.0 here. Pre-releases are not offered as updates anyway.
    cleaned = re.split(r"[-+]", cleaned, maxsplit=1)[0]
    parts = cleaned.split(".")
    try:
        return tuple(int(part) for part in parts if part != "")
    except ValueError:
        return None


def check_for_update() -> dict[str, str]:
    """Ask GitHub Releases whether a newer DrishtiX exists.

    This is the only network request DrishtiX makes outside model downloads, and
    it runs only when the user chooses *Check for updates*. The request carries
    nothing except the application version in its User-Agent.

    Returns ``{"status": ...}`` where status is one of:

    ``"available"``  a newer release exists; ``tag``, ``name`` and ``url`` are set,
    ``"current"``    this is the latest release (or newer than the release page),
    ``"error"``      GitHub could not be reached or answered; ``message`` says why.

    Keeping "error" separate from "current" stops an offline PC from being told
    it is up to date.
    """
    import json
    import urllib.error
    import urllib.request

    try:
        req = urllib.request.Request(
            RELEASES_API_URL,
            headers={
                "User-Agent": f"DrishtiX/{APP_VERSION} update-check",
                "Accept": "application/vnd.github+json",
            },
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError) as exc:
        logger.info("Update check could not complete: %s", exc)
        return {
            "status": "error",
            "message": "DrishtiX could not reach GitHub. Check your internet connection and try again.",
        }

    latest_tag = str(data.get("tag_name", "")).strip().lstrip("vV")
    latest = version_tuple(latest_tag)
    current = version_tuple(APP_VERSION)
    if not latest or not current:
        return {"status": "error", "message": "The release information could not be read."}
    if latest > current:
        # Only ever open this project's own release pages, never an arbitrary URL.
        url = str(data.get("html_url") or "")
        if not url.startswith("https://github.com/TantraYantra/drishtix/"):
            url = RELEASES_PAGE_URL
        return {
            "status": "available",
            "tag": latest_tag,
            "name": str(data.get("name") or latest_tag),
            "url": url,
        }
    return {"status": "current"}
