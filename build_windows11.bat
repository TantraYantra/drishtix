@echo off
rem DrishtiX official Windows 11 release build.
rem Every path is derived from this script's own folder, so the build behaves the
rem same whatever the caller's working directory. Any failing stage exits non-zero
rem and prints BUILD FAILED. A clean git working tree is required unless
rem DRISHTIX_ALLOW_DIRTY=1 is set for a local experiment (never for a release).
setlocal EnableExtensions DisableDelayedExpansion

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
pushd "%ROOT%" || goto :error_nodir

echo [DrishtiX] Checking git working tree...
where git >nul 2>&1 || goto :error
git -c safe.directory="%ROOT%" rev-parse --is-inside-work-tree >nul 2>&1 || goto :error
if "%DRISHTIX_ALLOW_DIRTY%"=="1" goto :skip_clean
for /f "delims=" %%s in ('git -c safe.directory^="%ROOT%" status --porcelain --untracked-files=no') do (
    echo Uncommitted changes to tracked files: %%s
    goto :error
)
for /f "delims=" %%s in ('git -c safe.directory^="%ROOT%" status --porcelain') do (
    echo Untracked files present. Commit or remove them: %%s
    goto :error
)
:skip_clean
for /f "delims=" %%c in ('git -c safe.directory^="%ROOT%" rev-parse --short HEAD') do set "GITHEAD=%%c"
echo [DrishtiX] Building from commit %GITHEAD%

echo [DrishtiX] Checking 64-bit Python 3.11...
py -3.11 -c "import struct,sys; print(sys.version); assert sys.version_info[:2] == (3,11), 'Use Python 3.11 x64 for this release build'; assert struct.calcsize('P')*8 == 64, 'Use 64-bit Python'" || goto :error

echo [DrishtiX] Preparing build environment...
if not exist "%ROOT%\.build-venv\Scripts\python.exe" py -3.11 -m venv "%ROOT%\.build-venv" || goto :error
set "PY=%ROOT%\.build-venv\Scripts\python.exe"
"%PY%" -m pip install --upgrade pip || goto :error
"%PY%" -m pip install -r "%ROOT%\requirements.txt" || goto :error
"%PY%" -m pip install -r "%ROOT%\requirements-build.txt" || goto :error

echo [DrishtiX] Verifying imports...
"%PY%" -c "import cv2,numpy,PIL,onnxruntime,uniface; print('OpenCV',cv2.__version__); print('NumPy',numpy.__version__); print('ONNX Runtime',onnxruntime.__version__); print('UniFace',getattr(uniface,'__version__','installed'))" || goto :error

echo [DrishtiX] Running isolated tests...
call :run_test smoke_test_database || goto :error
call :run_test test_matching || goto :error
call :run_test test_regressions || goto :error
call :run_test test_scanner || goto :error
call :run_test test_ui_smoke || goto :error
call :run_test test_analysis || goto :error
call :run_test test_viewer || goto :error
call :run_test test_scene || goto :error
call :run_test test_face_release_gate || goto :error
call :run_test test_migration_safety || goto :error
call :run_test test_release_consistency || goto :error
call :run_test test_media_formats || goto :error
call :run_test test_models_offline || goto :error

echo [DrishtiX] Reading version...
set "APPVER="
for /f "usebackq delims=" %%v in ("%ROOT%\VERSION") do set "APPVER=%%v"
if "%APPVER%"=="" (echo VERSION file is empty & goto :error)

echo [DrishtiX] Building onedir application...
if exist "%ROOT%\build" rmdir /s /q "%ROOT%\build" || goto :error
if exist "%ROOT%\dist\DrishtiX" rmdir /s /q "%ROOT%\dist\DrishtiX" || goto :error
"%PY%" -m PyInstaller --noconfirm --clean "%ROOT%\DrishtiX.spec" || goto :error
if not exist "%ROOT%\dist\DrishtiX\DrishtiX.exe" (echo PyInstaller did not produce DrishtiX.exe & goto :error)

if not exist "%ROOT%\release" mkdir "%ROOT%\release" || goto :error

echo [DrishtiX] Packaging release ZIP...
set "ZIP=%ROOT%\release\DrishtiX-%APPVER%-windows11-x64.zip"
if exist "%ZIP%" del /q "%ZIP%" || goto :error
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; Compress-Archive -Path '%ROOT%\dist\DrishtiX\*' -DestinationPath '%ZIP%' -Force" || goto :error
if not exist "%ZIP%" (echo Release ZIP was not written & goto :error)

echo [DrishtiX] Packaging clean source ZIP...
powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT%\package_source.ps1" || goto :error

echo [DrishtiX] Building installer...
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (echo Inno Setup 6 ISCC.exe not found & goto :error)
"%ISCC%" "/DMyAppVersion=%APPVER%" "/O%ROOT%\release" "/FDrishtiX-%APPVER%-Setup" "%ROOT%\installer\DrishtiX.iss" || goto :error
if not exist "%ROOT%\release\DrishtiX-%APPVER%-Setup.exe" (echo Installer was not written & goto :error)

echo [DrishtiX] Writing SHA-256 manifest...
powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT%\write_manifest.ps1" -Version "%APPVER%" -Commit "%GITHEAD%" || goto :error

echo.
echo Build complete: release\DrishtiX-%APPVER%-Setup.exe
echo Build complete: release\DrishtiX-%APPVER%-windows11-x64.zip
echo Build complete: release\DrishtiX-%APPVER%-source.zip
echo Manifest: release\DrishtiX-%APPVER%-SHA256SUMS.txt
popd
exit /b 0

:run_test
echo   tests\%1.py
"%PY%" "%ROOT%\tests\%1.py"
if errorlevel 1 (echo Test failed: %1 & exit /b 1)
exit /b 0

:error
echo.
echo BUILD FAILED. Review the error above.
popd
exit /b 1

:error_nodir
echo BUILD FAILED: cannot enter %ROOT%
exit /b 1
