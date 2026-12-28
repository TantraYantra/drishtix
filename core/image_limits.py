"""Limits applied before an image is decoded.

A very large image (or a crafted file that claims one) can exhaust memory during
decoding. Images above MAX_PIXELS are skipped with a warning rather than loaded.
150 million pixels covers current phone and camera sensors.
"""
from __future__ import annotations

MAX_PIXELS = 150_000_000


def too_large(width: int, height: int) -> bool:
    return int(width) * int(height) > MAX_PIXELS


def is_truncated_error(exc: BaseException) -> bool:
    """Pillow reports a partly written file as an OSError containing 'truncated'."""
    return isinstance(exc, OSError) and "truncated" in str(exc).lower()
