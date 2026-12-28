"""Background analysis of indexed photos: quality flags, scene hints, duplicate groups.

Runs as a cancellable background task (the same pipeline as scans). It reads each
indexed photo once, stores small measurements in the database, and never changes
or deletes an original file.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Callable

from core import analysis
from core.scanner import _read_image
from database import db

logger = logging.getLogger(__name__)


def _has_camera_make(path: Path) -> bool:
    try:
        from PIL import Image

        with Image.open(path) as opened:
            return bool(opened.getexif().get(271))  # 271 = Make
    except Exception:
        return False


def analyse_library(
    progress: Callable[[int, int, str, int, int, int, int], None] | None = None,
    should_cancel: Callable[[], bool] = lambda: False,
) -> dict[str, Any]:
    """Analyse every indexed image that has no analysis yet. Returns a summary dict."""
    pending = db.photos_needing_analysis()
    total = max(1, len(pending))
    seen = flagged = errors = 0
    status = "completed"
    for index, row in enumerate(pending, 1):
        if should_cancel():
            status = "cancelled"
            break
        path = Path(row["path"])
        try:
            raw = path.read_bytes()
            image_bgr, pil_image = _read_image(path, raw)
            if image_bgr is None or pil_image is None:
                errors += 1
            else:
                measurements = analysis.analyse_bgr(image_bgr)
                height, width = image_bgr.shape[:2]
                scene = analysis.scene_hint(
                    path.name, width, height, _has_camera_make(path), image_bgr
                )
                flags = analysis.flags_for_scene(measurements["flags"], scene)
                values = {
                    "dhash": analysis.difference_hash(pil_image),
                    "blur_variance": measurements["blur_variance"],
                    "mean_luma": measurements["mean_luma"],
                    "flags": flags,
                    "scene_hint": scene,
                }
                db.save_analysis(int(row["id"]), values)
                seen += 1
                if values["flags"]:
                    flagged += 1
        except Exception as exc:  # one unreadable file must not stop the run
            errors += 1
            logger.warning("[DrishtiX analysis] %s: %s", path, exc)
        if progress:
            progress(index, total, path.name, seen, flagged, 0, errors)
    return {
        "seen": seen,
        "flagged": flagged,
        "errors": errors,
        "status": status,
        "total": len(pending),
    }


def duplicate_groups() -> dict[str, list[list[dict[str, Any]]]]:
    """Exact duplicates (identical bytes) and visually similar groups, for review."""
    exact_by_hash: dict[str, list[dict[str, Any]]] = {}
    with db.connect() as con:
        rows = [
            dict(row)
            for row in con.execute(
                "SELECT * FROM photos WHERE deleted_at IS NULL AND is_archived=0 "
                "AND COALESCE(media_type,'image')='image'"
            ).fetchall()
        ]
    for row in rows:
        exact_by_hash.setdefault(row["file_hash"], []).append(row)
    exact = [group for group in exact_by_hash.values() if len(group) > 1]

    hashes = db.analysis_hashes()
    by_id = {row["id"]: row for row in rows}
    similar_ids = analysis.near_duplicate_groups(hashes)
    similar: list[list[dict[str, Any]]] = []
    for ids in similar_ids:
        group = [by_id[i] for i in ids if i in by_id]
        # Skip groups that are already entirely one exact-duplicate set.
        if len({g["file_hash"] for g in group}) > 1 and len(group) > 1:
            similar.append(group)
    return {"exact": exact, "similar": similar}
