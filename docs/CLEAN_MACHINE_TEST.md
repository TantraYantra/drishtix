# Clean-machine test procedure (DrishtiX 1.2.0)

Purpose: show that the installer works on a Windows 11 x64 system that has never
had DrishtiX, Python or the build tools, and that an upgrade keeps a library.
Run this in a separate Windows account or on a separate machine. Do not run it on
the developer account, and do not use a real photo library.

## What this can and cannot show on this PC

Verified here (developer PC, isolated folders, see `RELEASE_CANDIDATE_1.2.0.md`):

- Silent install, launch, uninstall, and the installer's download behaviour (none).
- Migration of a library created by a schema-3 build, with a confirmed label kept.
- The frozen executable's model gate, including `DRISHTIX_DEV_MODELS=1`.

Not verifiable here, and needs another environment:

- A machine without Python, Visual C++ runtimes, or Inno Setup installed.
- A first run with no prior user profile in a fresh Windows account.
- SmartScreen behaviour for an unsigned installer (expected: a warning, see README).
- Display scaling at 125%, 150%, 200% (not varied on the developer PC; system settings
  are not changed without approval).
- Antivirus behaviour on the unpacked files.

## Prerequisites

- A Windows 11 x64 account with no DrishtiX install and no `%LOCALAPPDATA%\TantraYantra`.
- The release artifacts from the build manifest `DrishtiX-<version>-SHA256SUMS.txt`.
- A folder of synthetic test images (for example the generated set from
  `tests/test_media_formats.py`). Do not use personal photographs.

## Steps

1. **Verify the artifacts.** In PowerShell, in the download folder:

   ```powershell
   Get-FileHash .\DrishtiX-1.2.0-Setup.exe -Algorithm SHA256
   ```

   The hash must match the line in `DrishtiX-1.2.0-SHA256SUMS.txt`. Stop if it does not.

2. **Install.** Run the installer normally (not silent). Accept the defaults. Note any
   SmartScreen prompt and what it says.

3. **Check the install.** The app is in `%LOCALAPPDATA%\Programs\DrishtiX`. Start Menu
   and desktop icons exist when chosen. The version shown in About is 1.2.0.

4. **Launch and check the first run.** The window title is
   "DrishtiX — Your Photos. Your People. Your Memories." The Dashboard shows the empty
   state and says face recognition is not in this release.

5. **Scan the synthetic folder.** Use *Scan folder*. Confirm the photos appear, a
   damaged file does not stop the scan, and the status bar reports the count.

6. **Check the network.** While scanning, the app must not contact any host. Use the
   machine's firewall log or a network monitor. The only expected request is the update
   check, and only after *About → Check for updates*.

7. **Check the model folder.** `%LOCALAPPDATA%\TantraYantra\DrishtiX\models` must not
   contain face or scene model files.

8. **Upgrade test.** Install a previous build over this one (for example the 1.1.0
   library from the earlier test set), then start 1.2.0. The pre-upgrade backup
   appears in `...\DrishtiX\backups`. People, labels and photo counts are unchanged.

9. **Uninstall.** Use *Apps → DrishtiX → Uninstall*. The program files are removed.
   `%LOCALAPPDATA%\TantraYantra\DrishtiX` (library, backups, logs) is kept.

10. **Record the result.** Note the Windows build, the artifact hashes, each step's
    outcome, and any warning. Attach nothing that contains personal data.

## Pass criteria

- Steps 1–9 complete without an error dialog, except the expected SmartScreen prompt.
- No model files are downloaded, and no host other than the update check is contacted.
- Library data is kept on upgrade and on uninstall.
