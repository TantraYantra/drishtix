# DrishtiX 1.2.0 release candidate: verification record

Status: **not ready for public release.** See "Blockers". Nothing is published,
tagged, merged or uploaded. The installer below is a local build only.

## Independent review of 9f1cfc8, and what was done about each finding

A reviewer with no access to the earlier audit notes read the diff against `main`
from a read-only export of `9f1cfc8`. It traced each finding through the code. Its
findings were checked again before any change.

| # | Sev. | Finding (file) | Disposition |
|---|---|---|---|
| 1 | High | Legacy PeopleLens migration copied `-wal` but renamed only the database, so unflushed rows were lost and the library was marked migrated (`app_paths.py`) | **Fixed** in `ba5b57d`. Consolidated with SQLite's backup API, integrity-checked, then moved into place. Regression test fails with the old behaviour. |
| 2 | Medium | Batch does not group writes: each call commits (`database/db.py`, `core/scanner.py`) | **Comments corrected; behaviour not changed.** Real batching holds the write lock through a scan, so UI writes (for example favourites) would fail after the 8 s busy timeout. Needs a design change (write queue). Open. |
| 3 | Medium | Reindex deleted a confirmed label when the detector found no matching face (`core/scanner.py`) | **Fixed** in `ba5b57d`. Matches are decided before deletion; a photo with an unmatched label keeps its faces. Three regression tests. Reachable only when recognition is re-enabled. |
| 4 | Medium | CI test job omitted five suites (`.github/workflows/build.yml`) | **Fixed** in `ba5b57d`. The five suites and their pyflakes coverage are now in CI. |
| 5 | Medium | Cleanup page computes duplicate groups on the UI thread; identical images make the pair loop quadratic (`ui/app.py`) | **Open.** Needs measurement with a large identical-image library, then a background task or bucket cap. |
| 6 | Medium | Photo row committed before face work; a cancel leaves no faces for a changed file (`core/scanner.py`) | **Open.** Only affects recognition when re-enabled; faces are not extracted in this build. |
| 7 | Low | Viewer decodes the full original on each step with no size check (`ui/app.py`) | **Open.** |
| 8 | Low | Closing waits up to 10 s on the UI thread for a background task (`ui/app.py`) | **Open.** |
| 9 | Low | Scan setup runs outside the try/finally, so an error leaves the history row unfinished (`core/scanner.py`) | **Open.** |
| 10 | Low | Under the gate, a changed photo with existing faces is categorised "No-face image" | **Open.** `classify_photo` is called with a fixed face count of 0 in every build, so the category does not use faces at all. Pre-existing. |
| 11 | Low | CI writes `SHA256SUMS.txt` (lowercase, no source ZIP) while `write_manifest.ps1` writes `DrishtiX-<v>-SHA256SUMS.txt`; the CI publish step runs on `v*` tags | **Open.** Do not tag until the two checksum paths are aligned. |
| 12 | Low | `DRISHTIX_ALLOW_DIRTY=1` lets untracked files into the source ZIP (`package_source.ps1`) | **Open.** A development flag only; the official build refuses a dirty tree. |
| 13 | Low | Importing `core.recognition` created the real model folder (`core/recognition.py`) | **Fixed** in `ba5b57d`. The folder is created when models are fetched. Test added. |
| 14 | Low | `1.2.0-rc1` failed to parse, so the update check reported an error (`app_paths.py`) | **Fixed** in `ba5b57d`. Suffix ignored for comparison. Test added. |
| 15 | Nit | `purge_stale_thumbnails` was never called (`database/db.py`) | **Fixed** in `ba5b57d`: removed with its two unused imports. |
| 16 | Suspected | The build may bundle model weights | **Checked in the build output.** Only three onnxruntime demo files (`datasets/*.onnx`) are present; no face or scene model weights. Re-check on the final build. |

Also suspected, not verified: `cv2.VideoCapture` with a non-ASCII path on Windows
(`core/scanner.py` `_video_metadata`, `ui/app.py` `_open_video`). Not tested here.

The open items do not block the current branch, but several block a public release
(items 5, 11 and the batching design in item 2 are the most important).

## Current candidate (supersedes the older records below)

Built by `build_windows11.bat` run from `C:\`, from the clean commit `1e78846` (review fixes). It supersedes the `2c8c90e` build, whose installer hash below is no longer current.
The build exited 0 and wrote `release/` artifacts plus a SHA-256 manifest.

| Artifact | Bytes | SHA-256 |
|---|---|---|
| `DrishtiX-1.2.0-Setup.exe` | 89,433,953 | `9DCB55809C7F329339470E180370533B66E18008A291B00BDE1B296E53B642CB` |
| `DrishtiX-1.2.0-windows11-x64.zip` | 137,599,400 | `0DEFF00AD97EFE5FEA3AF58D3431CCFA63D711A578938D23EBC979D2AB536855` |
| `DrishtiX-1.2.0-source.zip` | 1,630,586 | `89C284E6C92B57733A2C0298A210D6A1EEFA4DF922FD57F699E82E289CE1C0FC` |

The manifest is `release/DrishtiX-1.2.0-SHA256SUMS.txt`; its hashes were checked
against the files. `release/` is not published. The published 1.1.0 files in
`release/` (`DrishtiX-Setup.exe`, 88,018,749 bytes, and the 1.1.0 ZIPs) are unchanged.

**The installer SHA-256 `9A66FFB9…` accepted earlier is superseded.** It came from
commit `b195bf0`. Any test of that installer is not a test of this candidate.

Commits since the face-recognition hold: `f16b3a5` (UI: header actions, recognition
wording, closed gate), `003390a` (truncated and oversized images; format tests),
`2c8c90e` (clean-machine procedure). The candidate is built from `2c8c90e`.

## Official build from the clean commit (1e78846)

| Stage | Result |
|---|---|
| Clean tree check (untracked and modified files refused) | pass |
| Python 3.11.9 x64 venv; requirements and import check | pass |
| smoke_test_database, test_matching, test_regressions, test_scanner, test_ui_smoke, test_analysis, test_viewer, test_scene | all pass |
| test_face_release_gate (6), test_models_offline | all pass |
| test_migration_safety (3), test_release_consistency (4) | all pass |
| test_media_formats (8) | all pass |
| PyInstaller onedir | completed |
| Release ZIP and source ZIP (source includes docs, installer, licence files) | written |
| Inno Setup 6.7.3 with `/DMyAppVersion=1.2.0` | completed |
| SHA-256 manifest | written, hashes match |

## Installed-exe tests on the 1e78846 installer (scratch folders, not the real profile)

| Test | Result |
|---|---|
| Silent install to a scratch folder with `/DIR` | exit 0 |
| Install log: no download step | `DownloadTemporaryFile` count 0. The 84 lines naming `models\` are onnxruntime package folders, not downloads |
| Migration: schema-3 library made by the 1.1.0 code, migrated by the installed exe | exit 0, schema 3 → 6 |
| Data after migration (read-only check) | 2 photos, 1 labelled face kept, 1 favourite, Smart Search 'sunset' 1 hit, 1 backup. The script's own "schema before = 3" condition fails here because the exe had already migrated the file. The other conditions hold |
| Fresh scan of 25 synthetic photos | exit 0; 25 seen, 0 errors, 0 tags, no face or scene model requests; frozen build; face and smart categories not allowed |
| Developer switch `DRISHTIX_DEV_MODELS=1` on the installed exe | still not allowed; 0 face and 0 scene model requests; 25 seen |
| Silent uninstall | exit 0; program folder removed; user data kept (database, backup) |
| Legacy PeopleLens library with an unflushed `-wal` row (real schema-3 library from the v1.1.0 code, writer kept open) | exit 0; schema 3 → 6; 3 photos including the unflushed row; 1 labelled face kept; integrity ok; PeopleLens original kept; no WAL left in the new folder |
| Earlier run of the same flow with a synthetic legacy table | the startup migration stopped with `no such column: file_hash`, after writing a backup. The fixture was missing real columns, so this was a test-data problem; the real-library test above is the valid one |

Not verified here: a fresh Windows account or machine, SmartScreen behaviour on
an unsigned installer, and display scaling at 125%, 150% or 200%.

## UI verification at 1100×720, 1366×768 and 1920×1080 (from source)

Main library, empty state, viewer, About, Settings and the other pages were
captured at all three sizes (`scratchpad`, not the repository). Findings:

- Fixed: at 1100 px the "Scan folder" button was clipped by the page title. The
  actions are now packed first (`f16b3a5`). The cost is that a long page subtitle
  is cut short at this width; that is a known trade-off.
- Fixed: the dashboard said face recognition was optional; it now says it is not in
  this release. Settings > Recognition shows the stored values, but the auto-assign
  checkbox and threshold sliders are disabled while the gate is closed.
- Not changed: the sidebar scrolls at 720 px to reach "Unassigned Faces" and "Match
  Review". The mouse wheel works, but there is no visible scrollbar.
- The viewer at 1366×768 was previously captured as 1×1 px because the window was not
  yet mapped. Re-captured at all three sizes with a longer wait; it renders correctly.

## Real-photo testing

No personal photographs were used, per the rule on personal images (the Screenshots
folder is excluded). `tests/test_media_formats.py` generates its own files. It
covers JPEG, PNG (RGBA and palette), WebP, TIFF, BMP, a 3000×2000 JPEG, Unicode file
names, exact duplicates, EXIF orientation (checked by where a marked band lands), a
rescan that reindexes a changed file, search, and damaged files: zero-byte, random
bytes, truncated and partly written.

Findings from this testing, both fixed in `003390a`:

- A truncated JPEG was indexed as a partial, grey-filled image. Pillow rejected it,
  then the OpenCV fallback decoded what was there. Truncated files are now rejected
  in the scanner and in thumbnail generation.
- Images had no decode limit, so a crafted or very large file could exhaust memory.
  Images above 150 million pixels are now skipped with a logged warning.

Face recognition accuracy was not tested; face recognition is off in this release.

## Candidate (earlier record, superseded)

- Commit: `f99df0a` (feature/quality-duplicates-categories, 17 commits ahead of `main`).
- Installer: `DrishtiX-Setup.exe`, 89,241,707 bytes,
  SHA-256 `23B0870131E16E06089C10C8C8B64325892EB2D9C74A246591073314305CA85E`,
  version resource 1.2.0.0. Built to a scratch staging folder, not `release/`.
- Frozen app: `dist/DrishtiX/DrishtiX.exe`, version 1.2.0.
- Source ZIP and app ZIP from `build_windows11.bat` are in `release/` (not published).

## Tests run (exit codes recorded)

| Check | Result |
|---|---|
| pyflakes (core, database, ui, main.py, app_paths.py, tests) | exit 0 |
| smoke_test_database, test_matching, test_scanner, test_regressions, test_analysis, test_viewer, test_ui_smoke, test_scene, test_models_offline | all exit 0 |
| test_models_offline with the real face models (`DRISHTIX_TEST_MODELS`) | pass, engine loads with network blocked |
| test_scene with the real MobileNetV2 file (`DRISHTIX_TEST_SCENE_MODEL`) | pass; loads and runs offline; accuracy not measured |
| build_windows11.bat: test suite under Python 3.11.9 x64 | all pass |
| PyInstaller onedir build | completed |

## Frozen-executable smart-category test

`DrishtiX.exe --self-check --profile <throwaway> --scan <sample folder>`
(25 synthetic photos; face stubbed; no window; real profile untouched).

| Mode | Smart categories allowed | Photos scanned | Tags written | Model requested |
|---|---|---|---|---|
| Public (no dev switch) | false | 25 | 0 | none |
| Positive control (`DRISHTIX_DEV_MODELS=1`) | true | 25 | 0 | yes (blocked by the test) |

The frozen output contains no MobileNetV2 file and no face-model file. Its only
`.onnx` files are onnxruntime's built-in demo files (103–670 bytes).

## Install, launch, upgrade, uninstall (this PC, isolated folders)

Limit: this is **not a clean Windows machine**. This PC is Windows 11 Home (no
Windows Sandbox) and creating a Windows account needs approval. The installer's
install folder was redirected with `/DIR`. The installer's model step writes to
the real profile, as designed. Those models were removed afterwards.

| Step | Result |
|---|---|
| Fresh install of the candidate | exit 0, version 1.2.0, face models fetched and hash-checked |
| Launch (data redirected to a throwaway profile), 25 s | window open, title correct, log shows database ready, no errors |
| Uninstall | exit 0, executable removed, throwaway user data kept (39 files) |
| Install of the published 1.1.0 installer (SHA-256 c52a47f1…, verified) | exit 0, version 1.1.0 |
| Library made by the 1.1.0 source (schema 3, 24 photos) | created |
| Upgrade in place to the candidate | exit 0, version 1.2.0 |
| Launch against the 1.1.0 library | backup written first; migration 3 → 6; 24 photos kept; integrity ok; search index covers 24 |
| Backup identity | schema 3, 24 photos, integrity ok |
| Rescan of the same folder | 25 files: 1 new (an exact copy that 1.1.0 skipped), 24 skipped, 0 errors |
| Uninstall after upgrade | exit 0, executable removed, user data kept (39 files) |
| Real Programs folder | no DrishtiX entry added or removed |

## Display sizes and UI

Captured at 1366×768 (empty library) and 1920×1080 (sample library, all main
pages, viewer, About). Requested 1024×640 was clamped to the app's minimum
1100×720. **Windows display scaling was not changed** (it needs a change to
system display settings, which needs your approval). Results are in the
scratch folder, not the repository.

## Benchmarks (measured on this PC; synthetic images; smart categories off)

| Test | Result |
|---|---|
| 1,000 × 1024×768 first scan (includes thumbnails) | 59.5 s wall, 42.5 s CPU, 17 photos/s |
| 1,000 × 1024×768 unchanged rescan | 1.3 s, 794 files/s |
| 1,000 × 1024×768 classical analysis | 46.5 s, 22 photos/s |
| 200 × 12 MP first scan | 66.1 s wall, 61.4 s CPU, 3 photos/s |
| 200 × 12 MP unchanged rescan | 6.9 s |
| Full-library query, 1,000 rows | 14 ms |
| Peak working set, 12 MP run | 467 MB (includes Python and harness) |

Not measured in this round: face recognition on real faces (no real face photos
were used, per the rule on personal images); thumbnail generation on its own.
Smart-category tagging was measured earlier (about 0.12 s per 12 MP photo) and was
not re-measured on the final build.

## Blockers

1. **Face-model licensing: resolved by holding face recognition out of this
   release.** RetinaFace and AdaFace are no longer downloaded, loaded or run by
   the public build, and the installer downloads nothing. No replacement has
   verified rights for both its weights and its training data, so none is
   shipped. The evidence and the decision are in
   `docs/FACE_RECOGNITION_LICENSING.md`. This is not legal advice. The owner
   must accept the decision before any release.
2. **Clean-machine test.** Not done. Needs a clean Windows account or machine
   (approval). The steps are in `docs/CLEAN_MACHINE_TEST.md`.
3. **Display scaling.** Not varied. Needs approval to change system settings.
4. **Real photos.** Not tested. Only generated images were used (see above).
5. **Independent audit.** Partly done. Fixed: migration without a backup, backup
   name collision, installer version, truncated and oversized images. Not fixed,
   open residual risks:
   - Thumbnail cache: a cached file is returned if non-empty, without validation.
     A corrupt cache file would show broken.
   - Shutdown: the app waits at most 10 s for a running background task, then
     exits. A daemon thread can be cut mid-write (the database transaction is safe).
   - A crash can leave `.tmp` thumbnail files behind.
   - The migration DDL is not one transaction. Each step is guarded, so a re-run is safe.
   - The installer's CloseApplications may send a close to a running scan.
   - Logs contain full file paths (local only).
   - `tests/test_scanner.py:85`: unused variable (pyflakes; present before this work).
   A separate reviewer is still needed.
6. **PR #1** points at an older branch head (`bba4914`). It needs its head moved
   to this candidate, and then approval to merge.
7. **Live website and published 1.1.0.** Both still advertise face detection and
   recognition, and the 1.1.0 installer downloads the models. Owner decision needed.
   Not changed here.

## Approvals needed

- Acceptance of the face-recognition-off decision for the public build (blocker 1).
- Approval for a clean Windows account or machine test (blocker 2).
- Approval to change Windows display scaling for a test (blocker 3).

## Face-recognition hold: verification (code commit ff7317e)

Face recognition is off in the public build (see `docs/FACE_RECOGNITION_LICENSING.md`).
Results below were run on this PC from the committed tree, Python 3.11.9 x64.

| Check | Result |
|---|---|
| pyflakes on `core`, `ui`, `database`, `app_paths.py`, `main.py`, new test | exit 0 |
| smoke_test_database, test_matching, test_regressions, test_scanner, test_ui_smoke, test_analysis, test_viewer, test_scene | exit 0 each |
| test_face_release_gate (new; public default, engine and extract refuse, scan indexes without face detection, re-index deletes no label) | 5 of 5 pass |
| test_models_offline | exit 0 |
| Frozen self-check, public (`dist\DrishtiX\DrishtiX.exe --self-check --scan`, sample library) | 25 scanned, 0 tags, `face_model_requests` [], `scene_model_requests` [] |
| Frozen self-check, developer switch on (positive control) | `face_model_requests` records one request; the gate is what stops the download in public mode |
| Fresh silent install (1.2.0 installer, isolated folder) | exit 0; version 1.2.0; installer log has no download activity |
| Fresh launch (isolated empty profile) | window "DrishtiX — Your Photos. Your People. Your Memories."; database created; no models folder contents |
| Migration: 1.1.0-schema library with a confirmed person label (isolated copy) | schema 3 to 6; 24 photos kept; person and labelled face kept; integrity ok; FTS 24; pre-migration backup written |
| Rescan of the migrated copy (frozen) | 1 new file, 24 skipped, 0 tags, no model requests; label still present |
| Silent uninstall of both test installs | exit 0 each; test profile data kept |
| Real profile `%LOCALAPPDATA%\TantraYantra\DrishtiX\models` | exists, 0 entries |

Artifacts (scratchpad, not published):

- `DrishtiX-1.2.0-windows11-x64.zip`: 137,383,880 bytes, SHA-256 `3E129297092E02DBB756B714BD329E45F0FF74D5092C57915C257B504E761849`
- `DrishtiX-1.2.0-source.zip`: 1,588,624 bytes, SHA-256 `DC35D8239E616D03FDCF8343227FD5D481DBD641360B0400F263EB48A05F9E5A`
- `DrishtiX-Setup.exe` (1.2.0.0): 89,246,992 bytes, SHA-256 `1D9633F203BFF038AC09A1C4319DD0AE2DE73816FB1715AB245F4F3E706F90DA`

Still open: the owner's acceptance of the face-recognition-off decision; the clean
Windows account test; display scaling; real-photo tests; an independent audit; PR #1
(still at its old head). Nothing has been published or merged.

## Production executable cannot reactivate face recognition (code commit b195bf0)

`core/dev_gate.py` ignores `DRISHTIX_DEV_MODELS` whenever `sys.frozen` is set. The
face and scene gates use it. Source runs keep the switch for development and tests.
`tests/test_face_release_gate.py` checks both sides (frozen: off; source: on).

| Check | Result |
|---|---|
| Unit tests, all ten test files, pyflakes | exit 0 each (new frozen-build regression test: pass) |
| Frozen self-check, switch unset | 25 scanned, 0 tags, no face or scene requests |
| Frozen self-check, `DRISHTIX_DEV_MODELS=1` | still 0 tags, no face or scene requests; `developer_models_enabled` false |
| Fresh silent install, version 1.2.0, no download lines in log; launch shows window title; database created | pass |
| Installer over an isolated copy of the 1.1.0-schema library with a confirmed label | schema 3 to 6; 24 photos, person and labelled face kept; integrity ok; FTS 24; backup written |
| Silent uninstall of both isolated installs | exit 0 |

Artifacts (scratchpad, not published):

- `DrishtiX-1.2.0-windows11-x64.zip`: 137,385,289 bytes, SHA-256 `EDD4C9BBB0D96794C4D41BA853169500EF371D23AC26D4F2016A47F71BE57654`
- `DrishtiX-1.2.0-source.zip`: 1,589,774 bytes, SHA-256 `34A84CC95E99E637F55D50A605F15444E8DF3C93DCCC82E28B72D6537A49F260`
- `DrishtiX-Setup.exe` (1.2.0.0): 89,241,707 bytes, SHA-256 `9A66FFB9E1C67FDA563F8EAC0F26DFD458F86958440CF767F675FF855FE63904`

The earlier table above records the pre-change positive control (source-level
developer switch), which is superseded by this section.

Blockers still open: the clean Windows account test; display scaling; real-photo
tests; independent audit; PR #1 still at its old head; the live website and the
published 1.1.0 installer still describe and download the face models. Nothing is
published, merged or pushed.
