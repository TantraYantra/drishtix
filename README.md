# DrishtiX 1.2.0

**Your Photos. Your People. Your Memories.**

[**Download for Windows**](https://github.com/TantraYantra/drishtix/releases/latest/download/DrishtiX-Setup.exe) · [Website](https://tantrayantra.github.io/tantrayantra-website/) · [Releases](https://github.com/TantraYantra/drishtix/releases) · [MIT licensed](LICENSE)

DrishtiX is a local-first Windows desktop photo library. It indexes photos and
videos already on your PC, builds a searchable library, and keeps any people you
have already named. **Face recognition is not in this release** (see
[Face recognition](#face-recognition-not-in-this-release)). Original media stays in
its existing folders and is never uploaded.

A product by **TantraYantra**.

---

## Install

1. Download **`DrishtiX-Setup.exe`** using the link above.
2. Run it. No administrator password is required.
3. When setup finishes, DrishtiX opens from the Start Menu or the Desktop
   shortcut.

One file installs everything. Setup downloads nothing: this release does not
include face models (see [Face recognition](#face-recognition-not-in-this-release)).
Photos are indexed from folders you already have; nothing is uploaded.

> Windows SmartScreen may warn because the 1.2.0 installer is not code-signed
> yet. Choose **More info → Run anyway** to continue. Every release also ships
> `SHA256SUMS.txt` for verification.

Requirements: Windows 11 x64 (Windows 10 22H2 may work but is not supported)
and about 450 MB of disk space. An internet connection is needed only for the
optional **Check for updates**.

---

## Highlights

### Library
- Scan one or more folders for JPG, JPEG, PNG, BMP, TIF, TIFF, WEBP, MP4, MOV,
  M4V, AVI, MKV, WMV, and WEBM files.
- **All Photos** timeline with month grouping, paging, sorting, category filters,
  and background thumbnail loading.
- Disk-backed thumbnail cache, so revisiting the library is fast.
- **Videos** library with first-frame thumbnails, duration metadata, and in-app
  playback when the installed OpenCV decoder supports the codec.
- **Favorites**, **Archive**, and **Trash**. Trash is a reversible in-app action;
  it does not delete the original file from disk.
- **Albums** with create, rename, delete, add/remove items, and cover selection.
  Deleting an album never deletes source media.
- **Other Photos** for images where no face was detected.
- **Photo viewer.** Previous and next through the photos of the grid you opened
  (Left/Right, Home/End). Zoom with + / - / 0 and drag to pan. F11 toggles full
  screen. F1 or Ctrl+/ lists every shortcut.
- **Clean-up** (new): duplicate review and quality suggestions. Exact copies are
  found by file hash; visually similar photos by a 64-bit difference hash. Blurry,
  very dark, overexposed and low-resolution photos are listed with the reason.
  Screenshots and documents are labelled from their filename, shape or page
  appearance. **Nothing on this page is deleted, moved or changed.** Run
  *Analyse library* once after scanning; it runs on this PC and loads no model.

### People (face recognition not in this release)
- Face recognition is **not in this release**. The public build does not detect
  faces in new photos, and does not download, load or run any face model.
- People, confirmed labels and face records already in an existing library are
  kept. Nothing is deleted.
- Source runs only: with `DRISHTIX_DEV_MODELS=1`, the source code can run its
  face pipeline for local testing. The production executable ignores this variable. See [Face recognition](#face-recognition-not-in-this-release).
- Adjustable review and auto-assignment thresholds in Settings.
- AI reindex command for libraries created by older builds, or for photos that
  were indexed before the AI models were available.

### Organisation and diagnostics
- Metadata-aware **Smart Search** across filenames, people, dates, categories,
  smart tags, favorites, and media types.
- Smart categories (photo tagging) are **not in the public release**. The model
  they need is held back until its training-data licence is resolved (see
  NOTICE). Source runs can enable them with `DRISHTIX_DEV_MODELS=1`; the production executable ignores that variable.
- **Scan History** with completed, cancelled, and failed scans.
- Dashboard totals for media, people, faces, favorites, and library size.
- Settings for theme, recognition thresholds, and data tools.
- Database integrity check, data-folder shortcut, and log-file shortcut.
- Rotating local log file and visible error dialogs for troubleshooting.

---

## Platform and requirements

- **Windows 11 x64** is the supported release target. Windows 10 22H2 may work
  but is not supported for 1.2.0.
- **Python 3.11.x 64-bit** is required for source runs and release builds.
  The release was built and tested with **Python 3.11.9**.
- The installer downloads nothing. No face model is included or downloaded in
  this release.
- CPU inference is used. No NVIDIA GPU or CUDA installation is required.
- No console window is shown in the packaged application.

---

## Run from source

From this folder:

```bat
py -3.11 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python main.py
```

Alternatively, run `run_windows.bat`, which creates `.venv` with `py -3.11` when
needed, installs the runtime requirements, and starts the app.

Source runs only (`DRISHTIX_DEV_MODELS=1`) store any downloaded model files in:

```text
%LOCALAPPDATA%\TantraYantra\DrishtiX\models
```

---

## Tests

The repository includes isolated test scripts. They use temporary
databases and a temporary `LOCALAPPDATA`; they do not modify a real user
library.

```bat
python tests\smoke_test_database.py
python tests\test_scanner.py
python tests\test_matching.py
python tests\test_regressions.py
python tests\test_ui_smoke.py
python tests\test_analysis.py
python tests\test_viewer.py
python tests\test_scene.py
```

A synthetic large-library timing run is separate and is not a pass/fail test:

```bat
python tests\benchmark_large_library.py 2000
```

- `smoke_test_database.py` covers persistence, schema migration, cascades,
  albums, people, favorites, and search.
- `test_scanner.py` covers a real 28-file scan, duplicate handling, AI-failure
  isolation, cancellation, and video indexing.
- `test_matching.py` covers instant vector matching, threshold behaviour, and
  bulk Match Review logic.
- `test_regressions.py` covers label preservation during a failed face rebuild,
  the Smart Search upgrade, log routing, version comparison and the update-check
  states, and checks that module names used at runtime are imported.
- `test_analysis.py` covers the Clean-up measurements (duplicates, blur,
  exposure, low resolution, scene hints) and schema v5.
- `test_scene.py` covers smart categories: label groups, tag threshold, search, scan tagging of new and already-indexed photos, the unavailable-model path, and the pinned model URL (`DRISHTIX_TEST_SCENE_MODEL` enables a real offline inference check)
- `test_viewer.py` covers previous/next, zoom, full screen and the missing-file path
  in the real photo viewer.
- `test_ui_smoke.py` builds the full Tk interface, visits every page, and checks
  that the All Photos grid renders and thumbnails load. It requires a desktop
  session.

`build_windows11.bat` runs the database, scanner, and UI tests before packaging.
GitHub Actions runs the database, scanner, and matching tests.

---

## Build the Windows 11 release

### Prerequisites
- Windows 11 x64.
- 64-bit **Python 3.11** installed with the `py` launcher available.
- Internet access for the first dependency/model download.
- Enough disk space for the build environment and the roughly 342 MB
  one-folder application.

### One command

```bat
build_windows11.bat
```

The script:

1. Verifies 64-bit Python 3.11 through `py -3.11`.
2. Creates an isolated `.build-venv`.
3. Installs pinned runtime requirements and PyInstaller.
4. Verifies OpenCV, NumPy, Pillow, ONNX Runtime, and UniFace imports.
5. Runs the three isolated test scripts.
6. Cleans `build` and `dist\DrishtiX`.
7. Builds the PyInstaller one-folder application.
8. Creates `release\DrishtiX-1.2.0-windows11-x64.zip`.

### Outputs

```text
dist\DrishtiX\DrishtiX.exe
release\DrishtiX-1.2.0-windows11-x64.zip
release\DrishtiX-Setup.exe              (after compiling the installer)
release\DrishtiX-1.2.0-source.zip       (after package_source.bat)
```

Compile the single-file installer after the app build:

```bat
"%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" installer\DrishtiX.iss
```

The installer is per-user and does not need administrator rights. See
`installer\README.md` for model URLs, signing, and silent-install details.

Create the clean source archive separately:

```bat
package_source.bat
```

The source archive excludes virtual environments, build output, release output,
caches, logs, and all user databases/settings.

See `BUILD_WINDOWS11.md` for packaging details, manual release checks, and
troubleshooting.

---

## Application data and privacy

DrishtiX separates bundled application files from mutable user data.

- Installed assets live beside the executable inside `_internal\assets`.
- User data lives under:

```text
%LOCALAPPDATA%\TantraYantra\DrishtiX
```

Contents include:

```text
drishtix.db        library database
settings.json        appearance and recognition settings
thumbnails\          cached photo thumbnails
video_thumbnails\    cached video first frames
models\              downloaded ONNX face models
backups\             pre-migration database backups
drishtix.log       rotating diagnostic log
```

- Original photos and videos are not copied into the application folder.
- The app stores paths, metadata, face boxes, and local embeddings.
- Nothing is uploaded to TantraYantra as part of normal library, recognition, or
  search workflows.
- DrishtiX contacts only these hosts:
  1. **github.com**: nothing in the public release. Source runs
     (`DRISHTIX_DEV_MODELS=1`) fetch pinned model files only when one is missing,
     check each against its pinned SHA-256, and contact no other host for them.
  2. **api.github.com**: an update check, only when you choose **Check for
     updates**. It sends the application version and nothing about your library.
  3. Links you click (the website, the GitHub repository) open in your browser.
- The public release fetches no model files from any host. Earlier builds could
  fall back to a Hugging Face mirror through UniFace; DrishtiX no longer does this.
- A database migration creates a backup before changing the schema.
- Legacy project-local `data\drishtix.db`, `data\settings.json`, and video
  thumbnails are copied into the new location only when the destination file
  does not already exist. Existing user data is never overwritten.
- Release archives exclude databases, settings, logs, thumbnails, model caches,
  and developer paths.

To move or back up a library, close DrishtiX and copy the entire
`%LOCALAPPDATA%\TantraYantra\DrishtiX` folder.

---

## Upgrading an existing library

1. Close DrishtiX.
2. Back up `%LOCALAPPDATA%\TantraYantra\DrishtiX`.
3. Replace the application folder with the new build. Do not replace or delete
   your user-data folder.
4. Start DrishtiX. Schema changes are applied automatically with a safety
   backup.
5. Face recognition is not in this release, so **Rebuild AI face index** is
   unavailable. Existing labels are kept.

### What changes from 1.1.0

- Version 1.1.0 installed and ran face recognition. Its installer downloaded the
  RetinaFace and AdaFace model files, and it detected faces in new photos.
- Version 1.2.0 does not download, load or run those models, and it does not
  detect faces in new photos. Setting `DRISHTIX_DEV_MODELS=1` has no effect in the
  1.2.0 executable.
- Upgrading from 1.1.0 keeps your people, confirmed labels and face records. It
  does not give you 1.1.0's face recognition back. Face recognition stays off in
  1.2.0 until a future release ships with models that have clear rights.
- Model files that 1.1.0 already placed in
  `%LOCALAPPDATA%\TantraYantra\DrishtiX\models` are not deleted by 1.2.0's
  installer or uninstaller. 1.2.0 does not use them.

Confirmed person links are preserved where old and new face boxes overlap
sufficiently. Uncertain mappings remain unassigned for review.

When face recognition is off, nothing is detected or deleted, so existing labels
are kept. Videos are catalogued and searchable but are not face-indexed, in the
same way as during a scan.

On the first start of a build that uses schema version 4 or later, the Smart
Search index is rebuilt once so that photos indexed by earlier versions are
searchable. A backup is written first, as for every schema change.

---

## Recognition behavior and limitations

- Face recognition produces similarity scores, not identity verification.
  Review matches visually before relying on them.
- Accuracy varies with image quality, lighting, pose, age, occlusion, and the
  diversity of the training data. Demographic performance can differ.
- Automatic assignment is off by default. Keep the automatic threshold high
  until results are trusted.
- Naming a face never re-reads your photos. It compares the 512-dimensional
  vectors stored during the scan, so the result appears immediately. A rebuild
  is only needed when photos were indexed before the recognition models were
  available, because no vectors exist for those photos yet.
- When one face has suggestions for two people, the strongest score wins and
  the others are marked rejected. Faces you assigned by hand are never moved
  by bulk confirmation.
- Clean-up measurements are heuristics. The blur check flags only very soft
  frames, so it can miss soft photos with little texture; night shots, portraits
  with bokeh, and smooth scenes can be flagged. Thresholds have not been calibrated
  on a labelled photo set. Review each suggestion before acting on it.
- Exact copies in different folders are now indexed (earlier versions skipped
  them), so they appear on Clean-up. Their files remain where they are.
- **Other Photos** means no face was detected. It does not prove that no person
  is present.
- Smart Search matches filenames, people, dates, categories and media types. It
  does not search for scenes such as "beach" or "sunset" in this release.
- Video playback depends on the codecs available in the bundled OpenCV build.
  Indexing and first-frame thumbnails may still work when playback does not.
- Trash is a reversible in-app state and does not remove files from disk.
- DrishtiX 1.2.0 does not edit images, create memory movies, or provide cloud
  sync. Duplicate and quality suggestions are measurements for review only;
  nothing is deleted or moved.
- The executable is not code-signed. Windows SmartScreen may show a warning on
  first launch until a signed installer is produced.

---

## Face recognition (not in this release)

Face recognition is **off** in the public release. Its models are not
included, downloaded, loaded or run. The reason is licensing: the sources
reviewed do not clearly allow commercial distribution of the weights of
RetinaFace (detection) or AdaFace IR-18 (recognition). The MIT licence on the
UniFace and upstream code does not cover the weights or their training data.
Details, sources and the replacement check are in
[docs/FACE_RECOGNITION_LICENSING.md](docs/FACE_RECOGNITION_LICENSING.md).

- Smart categories (MobileNetV2, ImageNet) are also not in the public release. See NOTICE.
- Runtime for source runs: **ONNX Runtime CPU** through **UniFace 4.2.1**.
- Source runs only (`DRISHTIX_DEV_MODELS=1`) may fetch the pinned model files
  for local testing. Do not redistribute those files.

---

## Project structure

```text
main.py                 startup, DPI awareness, splash, error handling
app_paths.py            user-data paths, settings, legacy migration
core/
  scanner.py            media scan, hashing, thumbnails, AI isolation
  recognition.py        UniFace detector/recognizer integration
  thumbnails.py         thumbnail cache and face crops
  logging_setup.py      rotating file logging
database/
  db.py                 SQLite schema, migrations, queries, integrity checks
ui/
  app.py                application shell and all pages
  theme.py              Dark, Light, and Ocean palettes and ttk styles
  widgets.py            paged photo grid, async images, cards, search box
assets/                 official DrishtiX logos, icons, and approved splash
tests/                  isolated database, scanner, and UI smoke tests
DrishtiX.spec         PyInstaller one-folder build definition
build_windows11.bat     clean build + tests + release ZIP
package_source.bat      clean source ZIP
version_info.txt        Windows executable version metadata
VERSION                 application version (1.2.0)
```

---

## Troubleshooting

**The app does not start.** Open
`%LOCALAPPDATA%\TantraYantra\DrishtiX\drishtix.log` for the traceback. A
startup error dialog also points to this file.

**Model download fails (source runs only).** Check internet access, then
retry. The cache is under `%LOCALAPPDATA%\TantraYantra\DrishtiX\models`. Delete
the cache only if you want to force a fresh download.

**A video will not play.** The codec may not be supported by the bundled OpenCV
build. The file can still be indexed and shown with a first-frame thumbnail.

**The database check reports a problem.** Close the app, copy the entire user
data folder for safekeeping, and open the log. Do not delete the database while
diagnosing; it contains library metadata and person links.

**Build reports a missing `scipy.special._cdflib` hidden import.** PyInstaller
can emit this warning while collecting UniFace dependencies. The packaged
application has been smoke-tested with this warning present. Confirm the app
launches before publishing.

---

## License

The source code is released under the [MIT License](LICENSE). The TantraYantra
and DrishtiX names, logos, and icons are brand assets and are not covered by
the MIT License; see [TRADEMARK.md](TRADEMARK.md).

Third-party components and AI model terms are listed in [NOTICE](NOTICE). Face
model weights are not distributed in this repository or in the installer. Their
licence review is in [docs/FACE_RECOGNITION_LICENSING.md](docs/FACE_RECOGNITION_LICENSING.md).

---

## Attribution

DrishtiX is a product by **TantraYantra**.

Built with Python, Tk/ttk, Pillow, OpenCV, SQLite, ONNX Runtime, and UniFace.
