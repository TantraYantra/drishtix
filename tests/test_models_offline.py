"""Model handling and network-surface test.

    python tests/test_models_offline.py

Checks that DrishtiX only downloads its two face models from their pinned GitHub
release URLs, never from another host, and that a model already on disk loads
with no network access at all. The end-to-end case needs the two model files;
point DRISHTIX_TEST_MODELS at a folder containing them, otherwise it is skipped.
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PROFILE = Path(tempfile.mkdtemp(prefix="drishtix-models-"))
os.environ["LOCALAPPDATA"] = str(PROFILE)
# These tests exercise the dev-only model path, which the public build keeps off.
os.environ["DRISHTIX_DEV_MODELS"] = "1"

from core import recognition  # noqa: E402


def check_missing_models_use_only_pinned_github_urls() -> None:
    requested: list[str] = []

    def failing_fetch(url, dest, expected_hash=None, timeout=60, max_retries=3):
        requested.append(url)
        raise ConnectionError("simulated offline")

    try:
        recognition.ensure_local_models(fetch=failing_fetch)
    except RuntimeError as exc:
        assert "GitHub" in str(exc), str(exc)
    else:
        raise AssertionError("missing models with no network must raise")
    # The first failure stops the attempt; nothing else is contacted.
    assert requested == [recognition._PINNED_MODELS[0][1]], requested
    for url in requested:
        assert url.startswith("https://github.com/"), url
        assert "huggingface" not in url, url
    print("ok  missing models: only pinned GitHub URLs requested, clear error when offline")


def check_corrupt_file_is_replaced() -> None:
    name, _url, _sha = recognition._PINNED_MODELS[0]
    destination = recognition._model_cache / name
    destination.write_bytes(b"not a model")
    calls: list[str] = []

    def fetch(url, dest, expected_hash=None, timeout=60, max_retries=3):
        calls.append(url)
        raise ConnectionError("stop after recording")

    try:
        recognition.ensure_local_models(fetch=fetch)
    except RuntimeError:
        pass
    assert not destination.exists(), "corrupt file should be removed before re-download"
    assert calls == [recognition._PINNED_MODELS[0][1]], calls
    print("ok  corrupt model file: removed and fetched again from its pinned URL")


def check_present_real_models_need_no_network() -> None:
    source = os.environ.get("DRISHTIX_TEST_MODELS")
    if not source or not Path(source).is_dir():
        print("skip end-to-end: set DRISHTIX_TEST_MODELS to a folder with the two model files")
        return
    for name, _url, _sha in recognition._PINNED_MODELS:
        shutil.copy2(Path(source) / name, recognition._model_cache / name)

    def no_network(*args, **kwargs):
        raise AssertionError(f"network access attempted: {args[:1]}")

    import requests
    import urllib.request

    with mock.patch.object(requests, "get", no_network), \
            mock.patch.object(urllib.request, "urlopen", no_network):
        recognition.ensure_local_models(fetch=no_network)
        detector, recognizer = recognition.get_engine()
    assert detector is not None and recognizer is not None
    print("ok  real models on disk: engine loads with network access blocked")


def main() -> None:
    check_missing_models_use_only_pinned_github_urls()
    check_corrupt_file_is_replaced()
    check_present_real_models_need_no_network()
    print("DrishtiX model tests passed.")


if __name__ == "__main__":
    main()
