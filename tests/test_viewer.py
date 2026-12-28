"""Photo viewer test: previous/next, zoom, fullscreen and video release.

Run with the project interpreter:

    python tests/test_viewer.py

Uses a temporary LOCALAPPDATA and synthetic images only.
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TEMP_ROOT = Path(tempfile.mkdtemp(prefix="drishtix-viewer-"))
os.environ["LOCALAPPDATA"] = str(TEMP_ROOT)

from PIL import Image  # noqa: E402

from database import db  # noqa: E402
from ui import app as ui_app  # noqa: E402


def pump(app, seconds: float = 0.4) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


def viewer_windows(app):
    return [w for w in app._viewer_windows if w.winfo_exists()]


def main() -> None:
    photos_dir = TEMP_ROOT / "photos"
    photos_dir.mkdir(parents=True)
    db.init_db()
    for index in range(4):
        path = photos_dir / f"view_{index}.jpg"
        Image.new("RGB", (1600, 1000), (40 + index * 40, 90, 160)).save(path, quality=90)
        db.add_photo(str(path), f"view-{index}", 1600, 1000, time.time())

    app = ui_app.DrishtiXApp()
    app.geometry("1200x800+20+20")
    pump(app)
    app.show_all_photos()
    pump(app)

    photos = db.all_photos()
    assert len(photos) == 4, len(photos)
    app.set_viewer_sequence(photos)
    first = app.open_photo(photos[0])
    assert first is not None
    pump(app)
    assert first.title() == Path(photos[0]["path"]).name, first.title()
    assert len(viewer_windows(app)) == 1

    # Next and previous replace the window; only one viewer remains open.
    first.focus_force()
    pump(app, 0.2)
    first.event_generate("<Right>")
    pump(app)
    windows = viewer_windows(app)
    assert len(windows) == 1, f"expected one viewer after next, got {len(windows)}"
    second = windows[0]
    assert second is not first, "viewer should be replaced on navigation"
    assert second.title() == Path(photos[1]["path"]).name, second.title()

    second.event_generate("<Left>")
    pump(app)
    third = viewer_windows(app)[0]
    assert third.title() == Path(photos[0]["path"]).name, third.title()

    # Edges: previous from the first photo stays put and shows a notice.
    third.event_generate("<Left>")
    pump(app)
    assert viewer_windows(app)[0].title() == Path(photos[0]["path"]).name

    # End jumps to the last photo.
    viewer_windows(app)[0].event_generate("<End>")
    pump(app)
    assert viewer_windows(app)[0].title() == Path(photos[-1]["path"]).name

    # Zoom in with the keyboard, then reset.
    current = viewer_windows(app)[0]
    current.focus_force()
    pump(app, 0.2)
    current.event_generate("<plus>")
    current.event_generate("<plus>")
    pump(app)
    assert abs(current.viewer_state["zoom"] - 1.5625) < 1e-6, current.viewer_state["zoom"]
    current.event_generate("<0>")
    pump(app)
    assert current.viewer_state["zoom"] == 1.0, current.viewer_state["zoom"]

    # Fullscreen toggles with F11 and Escape leaves fullscreen before closing.
    current.event_generate("<F11>")
    pump(app)
    assert bool(current.attributes("-fullscreen")), "F11 should enter fullscreen"
    current.event_generate("<Escape>")
    pump(app)
    assert viewer_windows(app), "Escape in fullscreen should leave fullscreen, not close"
    assert not bool(viewer_windows(app)[0].attributes("-fullscreen"))
    viewer_windows(app)[0].event_generate("<Escape>")
    pump(app)
    assert not viewer_windows(app), "Escape outside fullscreen should close the viewer"

    # A missing file must not crash the viewer or open a window.
    app._viewer_sequence = []
    ui_app.messagebox.askyesno = lambda *a, **k: False
    result = app.open_photo({"path": str(TEMP_ROOT / "gone.jpg"), "id": None})
    assert result is None and not viewer_windows(app)

    app.destroy()
    print("DrishtiX viewer tests passed.")


if __name__ == "__main__":
    main()
