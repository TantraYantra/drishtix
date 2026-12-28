"""Release consistency and installer guards.

Run with the project interpreter:

    python tests/test_release_consistency.py

Checks that the version is the same in VERSION, the application and the installer
script, and that the installer never downloads models and never deletes user data
on uninstall. Reads source files only.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import app_paths  # noqa: E402


def _text(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8").replace("\r\n", "\n")


def test_version_is_single_source() -> None:
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert version == app_paths.APP_VERSION, (version, app_paths.APP_VERSION)
    iss = _text("installer/DrishtiX.iss")
    fallback = re.search(r'#define MyAppVersion "([^"]+)"', iss)
    assert fallback is not None and fallback.group(1) == version, (fallback, version)
    assert "{#MyAppVersion}" in iss, "installer must read the version from the build"


def test_installer_never_downloads_models() -> None:
    # Comment lines (starting with ';') may explain the policy; only code is checked.
    iss = "\n".join(line for line in _text("installer/DrishtiX.iss").split("\n")
                    if not line.lstrip().startswith(";"))
    for banned in ("DownloadTemporaryFile", "DownloadModels", "[Code]", "models"):
        assert banned not in iss, f"installer must not contain {banned!r}"


def test_uninstall_never_deletes_user_data() -> None:
    iss = _text("installer/DrishtiX.iss")
    code = "\n".join(line for line in iss.split("\n") if not line.lstrip().startswith(";"))
    assert "[UninstallDelete]" not in code, "uninstall must not delete anything beyond app files"
    assert "TantraYantra\\DrishtiX" not in code, "installer must not reference the user-data folder"


def test_build_script_fails_closed() -> None:
    bat = _text("build_windows11.bat")
    assert "exit /b 0" in bat and "exit /b 1" in bat
    assert "call package_source.bat" not in bat, "the packaging call must use an absolute path"
    assert "%~dp0" in bat or "ROOT=" in bat, "paths must derive from the script folder"


def test_prerelease_version_does_not_break_update_check() -> None:
    """A suffixed tag such as 1.2.0-rc1 must parse, not return None (the update check would error)."""
    assert app_paths.version_tuple("1.2.0") == (1, 2, 0)
    assert app_paths.version_tuple("v1.2.0") == (1, 2, 0)
    assert app_paths.version_tuple("1.2.0-rc1") == (1, 2, 0)
    assert app_paths.version_tuple("1.2.1+build5") == (1, 2, 1)
    assert app_paths.version_tuple("not a version") is None


def test_importing_recognition_creates_no_profile_folder() -> None:
    """--self-check without --profile must not create the real model folder at import time."""
    import os
    import subprocess
    import tempfile

    scratch = Path(tempfile.mkdtemp(prefix="drishtix-import-"))
    env = dict(os.environ, LOCALAPPDATA=str(scratch))
    code = "import core.recognition"
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=300
    )
    assert result.returncode == 0, result.stderr[-800:]
    assert not (scratch / "TantraYantra" / "DrishtiX" / "models").exists()


def main() -> None:
    tests = [
        test_version_is_single_source,
        test_installer_never_downloads_models,
        test_uninstall_never_deletes_user_data,
        test_build_script_fails_closed,
        test_prerelease_version_does_not_break_update_check,
        test_importing_recognition_creates_no_profile_folder,
    ]
    failures = 0
    for test in tests:
        try:
            test()
            print("PASS", test.__name__)
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print("FAIL", test.__name__, exc)
    if failures:
        raise SystemExit(1)
    print("release consistency: all tests passed")


if __name__ == "__main__":
    main()
