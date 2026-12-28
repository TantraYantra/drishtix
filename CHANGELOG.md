# Changelog

All notable changes to DrishtiX are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
semantic versioning.

## [1.2.0] - release candidate, not yet published

### Added

- **Photo viewer navigation.** Left and Right (and Previous/Next buttons) step
  through the photos of the grid you opened; Home and End jump to the ends.
  + / - / 0 zoom up to 8x, double-click resets, drag pans when zoomed. F11
  toggles full screen; Esc leaves full screen, then closes.
- **Keyboard shortcut list** on F1 or Ctrl+/, built from the real bindings.
- **Clean-up page.** Duplicate review (exact copies by file hash, visually
  similar photos by a difference hash), and suggestions for possibly blurry,
  very dark, overexposed and low-resolution photos, plus screenshot and document
  labels. Suggestions only; nothing is deleted or moved. Run *Analyse library*
  from the page. It loads no model and sends nothing.
- Schema version 6 adds the smart-tag table and a per-photo model marker.
- Schema version 5 adds analysis columns. Existing libraries are analysed the
  first time the analysis runs; the backup-before-migration behaviour is unchanged.
- **Smart categories (held back from the public release).** The code is in place, but the
  MobileNetV2 model it needs is not distributed or run until its ImageNet training-data
  licence is resolved; see NOTICE. Source runs set `DRISHTIX_DEV_MODELS=1`; the production executable ignores it. The
  feature description that follows is the implementation, not a shipped feature. A local MobileNetV2 classifier (ONNX Model Zoo, Apache-2.0,
  ImageNet-trained, about 14 MB) tags each photo with Pets, Animals, Food & drink,
  Landscapes, Vehicles, Buildings, Documents & screens, or People. A tag is added
  only when the classifier's probability for that group is high, and a group must
  also beat its share of a uniform output, so an unclear photo gets no tag.
  Tags appear in the viewer details and are matched by Smart Search. Photos
  already in the library are tagged on the next scan. Settings > Recognition
  turns this off. The model is downloaded once from a pinned GitHub URL and
  checked against its SHA-256. Measured on 200 synthetic 12 MP JPEGs (one run
  each, same library): first scan 68.4 s without tags and 92.7 s with tags, so
  tagging added about 0.12 s of wall time per photo on this PC. Accuracy on your
  own photos was not measured on a labelled set.

### Changed

- **Face recognition is off in the public release.** The RetinaFace and AdaFace
  weights do not have clear commercial distribution rights from their sources, and
  no replacement has verified rights either (see `docs/FACE_RECOGNITION_LICENSING.md`).
  The public build no longer downloads or runs face models. The installer downloads
  nothing. Your photos are still indexed. People, labels and face records already in
  a library are kept, not deleted. Source runs keep the face code behind
  `DRISHTIX_DEV_MODELS=1`; the production executable ignores that variable. The About dialog, README and NOTICE now say so.

- Exact copies of a photo in another folder are now indexed, so they can be
  reviewed. Previously the second copy was counted as "duplicate skipped" and
  never shown. Rescanning unchanged files still skips them.

### Fixed

- Silent installs (`/VERYSILENT`) failed with a null-pointer error before any
  file was installed. Fixed in the installer script.

- **Face rebuild could delete confirmed labels.** If a video triggered a face
  model error, the rebuild then deleted the face rows of later photos without
  writing new ones, so people you had named lost their labels. Reproduced on the
  1.1.0 code and covered by `tests/test_regressions.py`. A failed detection now
  stops the rebuild before any photo's faces are changed.
- **Smart Search missed existing photos after an upgrade.** The full-text index
  was never populated for photos indexed before it existed, because the check
  that should trigger the backfill always passed. The schema moves to version 4
  and the index is rebuilt once, after an automatic backup.
- **Log file was missing most warnings.** Scanner, database and thumbnail
  messages were attached to a logger outside the file handler and were dropped in
  the windowed build. All modules now write to `drishtix.log`.
- **Settings buttons "Open data folder" and "Open log file" failed** with an
  undefined-name error.
- **Stale-thumbnail cleanup** referenced folder names it did not import.
- **Update check froze the window** for up to 8 seconds, and reported "up to
  date" when GitHub could not be reached. It now runs in the background and
  reports the three outcomes separately. Versions are compared numerically, and
  only this project's own release pages can be opened from the result.
- **Closing during a scan** no longer abandons the worker mid-write: the window
  waits briefly for the cancelled task to stop.

### Performance

- **Scan speed, 2,000 synthetic 1024x768 JPEGs** (face detection stubbed, one run
  per build on a loaded PC): before, 197.8 s wall / 117.9 s CPU (10 photos/s);
  after, 87.1 s wall / 60.9 s CPU (23 photos/s). Unchanged rescan: 7.6 s to 2.1 s.
- **Database work per photo** fell from 36 ms to 2.9 ms (measured in isolation with
  four helper calls per photo). A scan now shares one connection and commits every
  50 files; a failing call is rolled back alone (SAVEPOINT).
- **Thumbnails from 12 MP images** take 24 ms instead of 75 ms (box reduction
  before the final filter).
- Correction: the scan decodes each image once. An earlier profile counted
  copies of an already-decoded image as decodes.
- Classical analysis and duplicate grouping were not changed. Their differences
  between runs on this PC are noise.
- Real 12 MP photos and real face detection will be slower than these figures.
  Reproduce with `python tests\benchmark_large_library.py 2000`.
- **Scan time grew with the square of the library.** Every detected face reloaded
  every labelled face vector from the database. Labelled vectors are now loaded
  once per scan and kept in memory, and the settings file is read once per scan
  rather than once per face. In a synthetic benchmark with 6,000 labelled faces,
  matching one detected face dropped from about 146 ms to about 2.7 ms, and the
  top match was identical. The benchmark measures matching only, not total scan
  time.

### Documentation

- README lists the three hosts DrishtiX contacts: github.com (the two pinned face
  models, only when missing), api.github.com (update check, only when you choose
  it), and links you click. Model files are no longer fetched from a Hugging Face
  mirror.

### Testing

- New `tests/test_regressions.py` covers the label-loss, search-upgrade, logging,
  update-check and undefined-name defects above.
- CI now also runs the UI smoke test and the regression suite, and runs pyflakes.

## [1.1.0] - 2026-11-04

### Changed

- Renamed the product from PeopleLens to **DrishtiX**. The old name is used by
  an unrelated commercial product and by a Microsoft Research project, so the
  change avoids confusion in search results and in the marketplace.
- On first launch the existing library is copied from
  `%LOCALAPPDATA%\TantraYantra\PeopleLens` into
  `%LOCALAPPDATA%\TantraYantra\DrishtiX`. The old folder is never modified or
  deleted, so the original library remains intact as a backup.
- The installer, executable, Start Menu entry, shortcuts, and download asset are
  now `DrishtiX` and `DrishtiX-Setup.exe`.
- `NOTICE` now names the copyright holders for the source code of both face
  models. Earlier text called the model weights MIT-licensed; that was wrong. The
  MIT licence covers the code, not the weights or their training data. See
  `docs/FACE_RECOGNITION_LICENSING.md`.

### Fixed

- The installer no longer reuses the previous install directory, so upgrading
  from 1.0.0 does not install DrishtiX inside the old PeopleLens folder.

## [1.0.0] - 2026-11-03

First public release.

### Added

- Local-first photo and video library for Windows, with folder scanning and a
  SQLite index that never modifies original files.
- All Photos timeline with month grouping, sorting, category filters, paging,
  favorites, archive, and reversible trash.
- Albums with covers, rename, and add/remove.
- Videos library with first-frame thumbnails and in-app playback.
- Other Photos view for images without a detected face.
- On-device face detection and recognition through UniFace RetinaFace and
  AdaFace IR-18 on ONNX Runtime CPU.
- People profiles and per-person galleries.
- Unassigned Faces with real face crops and one-click naming.
- Instant cross-photo matching from stored face vectors, with no re-index.
- Match Review for confirming suggestions, including bulk confirmation.
- Optional automatic assignment, off by default, with margin-based safety.
- Metadata-aware Smart Search across names, filenames, dates, categories,
  favorites, and media types.
- Scan History, dashboard totals, database integrity check, and local logs.
- Dark, Light, and Ocean themes with a dark native Windows title bar.
- Single-file per-user Windows installer that downloads and verifies the AI
  models during setup, creates shortcuts, and launches the app.

### Security

- No telemetry, no cloud sync, and no photo uploads. The only network request
  is the model download.
- User data stays under `%LOCALAPPDATA%\TantraYantra\DrishtiX` and is not
  removed by uninstalling the app.

### Known limitations

- Windows 11 x64 is the tested target; Windows 10 22H2 may work but is not
  supported.
- Video playback depends on the bundled OpenCV codecs.
- Smart Search is metadata-based, not visual scene recognition.
- The build is not code-signed yet, so Windows SmartScreen may warn on first
  run.
