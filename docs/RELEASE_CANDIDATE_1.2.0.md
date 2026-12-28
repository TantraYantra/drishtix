# DrishtiX 1.2.0 release candidate: verification record

Status: **not ready for public release.** See "Blockers". Nothing is published,
tagged, merged or uploaded. The installer below is a local build only.

## Candidate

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
2. **Clean-machine test.** Not done. Needs a clean Windows account or machine.
3. **Display scaling.** Not varied. Needs approval to change system settings.
4. **Real-photo tests.** None run. No real library is available that can be used.
5. **Independent audit.** Covered in this record only partially. The network
   surface (model downloads, user-triggered update check, external links) was
   reviewed; a separate reviewer is still needed.
6. **PR #1** points at an older branch head (`bba4914`). It needs its head moved
   to this candidate, and then approval to merge.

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
