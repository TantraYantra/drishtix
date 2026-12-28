"""Lightweight, model-free photo analysis: near-duplicates, blur, exposure, scene hints.

Everything here is classical image processing (difference hashing, Laplacian
variance, luminance statistics). No model is downloaded and nothing leaves the
device. Results are *suggestions* only: DrishtiX never deletes or moves a photo
because of them, and the library shows the reason for every flag.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Iterable

import cv2
import numpy as np
from PIL import Image

# Two images whose 64-bit difference hashes differ in at most this many bits are
# treated as visually similar (resizes, re-saves, light edits).
NEAR_DUPLICATE_BITS = 5
# Variance of the Laplacian on a grayscale image of at most 1024 px. The threshold is
# deliberately low: sharp photos with little texture can score in the same range as
# soft ones, so only very soft frames are flagged. Calibrate on real photos before
# relying on it (see the known limitations in the README).
BLUR_VARIANCE_THRESHOLD = 25.0
ANALYSIS_MAX_SIDE = 1024
# Mean luminance (0-255) thresholds for under- and over-exposure.
DARK_MEAN = 45.0
BRIGHT_MEAN = 215.0
# Shorter side below this many pixels is flagged as low resolution.
LOW_RESOLUTION_SHORT_SIDE = 480

FLAG_BLURRY = "blurry"
FLAG_DARK = "dark"
FLAG_OVEREXPOSED = "overexposed"
FLAG_LOW_RES = "low-resolution"

SCREENSHOT_HINTS = ("screenshot", "screen shot", "screen_shot", "snip", "capture")


def difference_hash(image: Image.Image) -> str:
    """64-bit difference hash as a 16-character hex string.

    Two photos of the same scene at different sizes or compression levels give
    hashes that differ in only a few bits.
    """
    gray = image.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    pixels = np.asarray(gray, dtype=np.int16)
    bits = (pixels[:, 1:] > pixels[:, :-1]).flatten()
    value = 0
    for bit in bits:
        value = (value << 1) | int(bit)
    return f"{value:016x}"


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def _band_keys(value: str) -> list[tuple[int, int]]:
    """Split a hash into six bands. Two hashes within 5 bits must share one band.

    Pigeonhole: five differing bits can touch at most five of the six bands, so at
    least one band is identical. Candidate pairs are then found without comparing
    every photo with every other.
    """
    number = int(value, 16)
    widths = [11, 11, 11, 11, 10, 10]
    keys = []
    shift = 64
    for index, width in enumerate(widths):
        shift -= width
        band = (number >> shift) & ((1 << width) - 1)
        keys.append((index, band))
    return keys


def near_duplicate_groups(hashes: dict[int, str], max_bits: int = NEAR_DUPLICATE_BITS) -> list[list[int]]:
    """Group photo ids whose hashes are visually similar. Returns groups of 2+ ids."""
    buckets: dict[tuple[int, int], list[int]] = defaultdict(list)
    for photo_id, value in hashes.items():
        for key in _band_keys(value):
            buckets[key].append(photo_id)

    parent = {photo_id: photo_id for photo_id in hashes}

    def find(item: int) -> int:
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    seen: set[tuple[int, int]] = set()
    for members in buckets.values():
        for i, left in enumerate(members):
            for right in members[i + 1:]:
                pair = (left, right) if left < right else (right, left)
                if pair in seen:
                    continue
                seen.add(pair)
                if hamming(hashes[left], hashes[right]) <= max_bits:
                    parent[find(left)] = find(right)

    groups: dict[int, list[int]] = defaultdict(list)
    for photo_id in hashes:
        groups[find(photo_id)].append(photo_id)
    return [sorted(members) for members in groups.values() if len(members) > 1]


def analyse_bgr(image_bgr: np.ndarray) -> dict[str, float | str | list[str]]:
    """Blur, exposure and resolution measurements for one decoded image."""
    height, width = image_bgr.shape[:2]
    scale = ANALYSIS_MAX_SIDE / max(height, width)
    small = image_bgr if scale >= 1 else cv2.resize(image_bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)

    blur_variance = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    mean_luma = float(gray.mean())
    flags: list[str] = []
    if blur_variance < BLUR_VARIANCE_THRESHOLD:
        flags.append(FLAG_BLURRY)
    if mean_luma < DARK_MEAN:
        flags.append(FLAG_DARK)
    if mean_luma > BRIGHT_MEAN:
        flags.append(FLAG_OVEREXPOSED)
    if min(width, height) < LOW_RESOLUTION_SHORT_SIDE:
        flags.append(FLAG_LOW_RES)
    return {
        "blur_variance": round(blur_variance, 2),
        "mean_luma": round(mean_luma, 2),
        "flags": flags,
    }


def scene_hint(file_name: str, width: int | None, height: int | None, has_camera_make: bool,
               image_bgr: np.ndarray | None) -> str:
    """Conservative scene hint: 'Screenshot', 'Document' or 'Photo'.

    A screenshot is claimed only from its filename or from a phone-screen shape
    with no camera make recorded. A document is claimed only for a near-white,
    nearly colourless page. Anything less certain is 'Photo' so the library never
    hides real photos behind a wrong label.
    """
    name = file_name.lower()
    if any(hint in name for hint in SCREENSHOT_HINTS):
        return "Screenshot"
    if width and height and not has_camera_make:
        ratio = max(width, height) / max(1, min(width, height))
        if 1.7 <= ratio <= 2.4 and min(width, height) >= 600:
            return "Screenshot"
    if image_bgr is not None:
        small = cv2.resize(image_bgr, (128, int(128 * image_bgr.shape[0] / max(1, image_bgr.shape[1]))))
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        bright = float((hsv[:, :, 2] > 200).mean())
        dull = float((hsv[:, :, 1] < 40).mean())
        if bright > 0.7 and dull > 0.7:
            return "Document"
    return "Photo"


def flags_for_scene(flags: Iterable[str], scene: str) -> list[str]:
    """Drop flags that are expected for the scene: flat UI is not blur, a page is bright."""
    kept = list(flags)
    if scene == "Screenshot":
        kept = [flag for flag in kept if flag != FLAG_BLURRY]
    if scene == "Document":
        kept = [flag for flag in kept if flag not in (FLAG_BLURRY, FLAG_OVEREXPOSED)]
    return kept


def quality_summary(flags: Iterable[str]) -> str:
    labels = {
        FLAG_BLURRY: "Possibly blurry",
        FLAG_DARK: "Very dark",
        FLAG_OVEREXPOSED: "Overexposed",
        FLAG_LOW_RES: "Low resolution",
    }
    return ", ".join(labels.get(flag, flag) for flag in flags) or "No issues detected"
