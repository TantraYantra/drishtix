"""Synthetic large-library benchmark (not part of the regression suite).

    python tests/benchmark_large_library.py 2000

Generates N synthetic JPEGs in a temporary folder, then measures the scan,
classical analysis, duplicate grouping and full library query on this PC.
Face detection is stubbed out: no AI model is loaded, so the figures cover the
file, decode, hash and database pipeline only. Results are printed, not
asserted, and nothing outside the temporary folder is touched.
"""
from __future__ import annotations

import ctypes
import os
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TEMP_ROOT = Path(tempfile.mkdtemp(prefix="drishtix-bench-"))
os.environ["LOCALAPPDATA"] = str(TEMP_ROOT / "profile")

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from core import library_analysis, scanner  # noqa: E402
from database import db  # noqa: E402


class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def peak_working_set_mb() -> float:
    counters = PROCESS_MEMORY_COUNTERS()
    counters.cb = ctypes.sizeof(counters)
    psapi = ctypes.WinDLL("psapi")
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESS_MEMORY_COUNTERS), wintypes.DWORD]
    psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
    if not psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
        raise ctypes.WinError()
    return counters.PeakWorkingSetSize / (1024 * 1024)


def make_library(folder: Path, count: int) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    base = rng.integers(0, 255, (768, 1024, 3), dtype=np.uint8)
    for index in range(count):
        # Every 10th photo repeats an earlier base image with a small change, so the
        # perceptual grouping has real work to do.
        source = base if index % 10 else np.roll(base, index % 7, axis=1)
        pixels = np.array(source, copy=True)
        # Encode the index in a 16x16 block so every file has unique bytes. A pure
        # roll repeats every 768 files and would create genuine duplicates.
        for bit in range(16):
            value = 255 if (index >> bit) & 1 else 0
            row, column = divmod(bit, 4)
            pixels[row * 4:row * 4 + 4, column * 4:column * 4 + 4] = value
        image = Image.fromarray(pixels)
        image.save(folder / f"photo_{index:06d}.jpg", quality=85)


def main() -> None:
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    library = TEMP_ROOT / "library"
    started = time.perf_counter()
    make_library(library, count)
    print(f"generated {count} synthetic 1024x768 JPEGs in {time.perf_counter() - started:.1f} s (not timed)")
    db.init_db()

    with mock.patch.object(scanner, "extract_faces", lambda image: []):
        started, cpu = time.perf_counter(), time.process_time()
        first = scanner.scan_folder(library, lambda *a: None, lambda: False)
        scan_s = time.perf_counter() - started
        scan_cpu = time.process_time() - cpu
        print(f"first scan: {first['seen']} indexed, {first['errors']} errors, "
              f"{scan_s:.1f} s wall, {scan_cpu:.1f} s CPU, {first['seen'] / scan_s:.0f} photos/s")

        started = time.perf_counter()
        second = scanner.scan_folder(library, lambda *a: None, lambda: False)
        rescan_s = time.perf_counter() - started
        print(f"unchanged rescan: skipped {second['skipped']}, {rescan_s:.1f} s, "
              f"{second['skipped'] / rescan_s:.0f} files/s")

    started = time.perf_counter()
    analysed = library_analysis.analyse_library(lambda *a: None, lambda: False)
    analysis_s = time.perf_counter() - started
    print(f"classical analysis: {analysed['seen']} measured, {analysed['errors']} errors, "
          f"{analysis_s:.1f} s, {analysed['seen'] / analysis_s:.0f} photos/s")

    started = time.perf_counter()
    groups = library_analysis.duplicate_groups()
    dup_s = time.perf_counter() - started
    print(f"duplicate grouping: {len(groups['exact'])} exact, {len(groups['similar'])} similar groups, {dup_s:.2f} s")

    started = time.perf_counter()
    rows = db.all_photos()
    query_ms = (time.perf_counter() - started) * 1000
    print(f"full library query: {len(rows)} rows in {query_ms:.0f} ms")

    print(f"peak working set: {peak_working_set_mb():.0f} MB (includes Python and the test harness)")


if __name__ == "__main__":
    main()
