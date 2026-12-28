"""Logging setup for the windowed DrishtiX application.

A PyInstaller ``console=False`` build has nowhere to print tracebacks, so every
important error is written to ``%LOCALAPPDATA%\\TantraYantra\\DrishtiX\\drishtix.log``.
"""
from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler

from app_paths import LOG_PATH, ensure_user_data

_CONFIGURED = False


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    """Send every DrishtiX module's log records to the rotating log file.

    Handlers are attached to the *root* logger on purpose. Modules log through
    ``logging.getLogger(__name__)`` (e.g. ``core.scanner`` or ``database.db``),
    which is outside any ``drishtix`` logger tree. Attaching the handler only to
    a ``drishtix`` logger silently dropped those records, so scan and database
    failures never reached drishtix.log in the windowed build.
    """
    global _CONFIGURED
    root = logging.getLogger()
    if _CONFIGURED:
        return logging.getLogger("drishtix")
    _CONFIGURED = True
    ensure_user_data()
    root.setLevel(level)
    formatter = logging.Formatter(
        "%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    try:
        file_handler = RotatingFileHandler(
            LOG_PATH, maxBytes=1_500_000, backupCount=4, encoding="utf-8"
        )
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)
    except OSError:
        pass
    if sys.stderr is not None:
        stream = logging.StreamHandler(sys.stderr)
        stream.setFormatter(formatter)
        root.addHandler(stream)
    logging.captureWarnings(True)
    return logging.getLogger("drishtix")
