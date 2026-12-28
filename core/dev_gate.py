"""Developer-only switch for model code.

The production executable is a PyInstaller build, which sets ``sys.frozen``.
In that build this switch is ignored, so no environment variable can turn on
face recognition or smart categories. Source runs (development and tests) may
enable them with DRISHTIX_DEV_MODELS=1.
"""
from __future__ import annotations

import os
import sys


def developer_models_enabled() -> bool:
    if getattr(sys, "frozen", False):
        return False
    return os.environ.get("DRISHTIX_DEV_MODELS") == "1"
