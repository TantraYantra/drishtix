"""Headless self-check for the packaged application: ``DrishtiX.exe --self-check``.

It opens no window and changes nothing in the real user profile. With
``--scan <folder>`` it runs one scan into a throwaway profile (``--profile``)
and reports what the public build did: whether smart-category tags were
written, and whether the scene model was requested. Face recognition is
stubbed for this check, so face models are not downloaded here.

Output is one JSON object on stdout.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def _run_scan(folder: Path) -> dict:
    from unittest import mock

    from core import scanner, scene
    from database import db

    seen_model_requests: list[str] = []

    def refuse_download(*args, **kwargs):
        seen_model_requests.append("scene model download requested")
        raise RuntimeError("download blocked by self-check")

    with mock.patch.object(scanner, "extract_faces", lambda image: []), \
            mock.patch.object(scene, "ensure_model", refuse_download):
        result = scanner.scan_folder(folder, lambda *a: None, lambda: False)

    tags = db.tag_counts()
    with db.connect() as connection:
        scene_marked = connection.execute(
            "SELECT COUNT(*) FROM photos WHERE scene_model IS NOT NULL"
        ).fetchone()[0]
    return {
        "scan_status": result.get("status"),
        "scan_total_files": result.get("total"),
        "scan_seen": result.get("seen"),
        "scan_skipped": result.get("skipped"),
        "scan_errors": result.get("errors"),
        "tags_written": sum(count for _, count in tags),
        "photos_marked_with_scene_model": scene_marked,
        "scene_model_requests": seen_model_requests,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="DrishtiX --self-check")
    parser.add_argument("--self-check", action="store_true")
    parser.add_argument("--scan", type=Path, default=None)
    parser.add_argument("--profile", type=Path, default=None,
                        help="Throwaway LOCALAPPDATA for the scan. Never the real profile.")
    parser.add_argument("--out", type=Path, default=None,
                        help="Also write the JSON here (the windowed build has no console).")
    args = parser.parse_args(argv)
    if args.scan is not None and args.profile is None:
        parser.error("--scan needs --profile so the real user data is never touched")

    report: dict = {}
    if args.profile is not None:
        args.profile.mkdir(parents=True, exist_ok=True)
        os.environ["LOCALAPPDATA"] = str(args.profile)

    from app_paths import APP_VERSION, IS_FROZEN, get_user_data_dir
    from core import scene

    report["version"] = APP_VERSION
    report["frozen"] = bool(IS_FROZEN)
    report["user_data_dir"] = str(get_user_data_dir())
    report["scene_model_release_approved"] = bool(scene.MODEL_RELEASE_APPROVED)
    report["dev_models_env"] = os.environ.get("DRISHTIX_DEV_MODELS", "")
    report["smart_categories_allowed_with_default_settings"] = scene.tagging_allowed({"smart_categories": True})
    try:
        report["scene_label_names_loaded"] = len(scene._label_names())
    except Exception as exc:  # report, do not hide
        report["scene_label_names_loaded"] = f"error: {exc}"

    if args.scan is not None:
        from app_paths import ensure_user_data
        from database import db

        ensure_user_data()
        db.init_db()
        report.update(_run_scan(args.scan))

    text = json.dumps(report, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    try:
        print(text)
    except Exception:  # no console in the windowed build
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
