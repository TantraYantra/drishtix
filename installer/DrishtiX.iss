; DrishtiX - single-file Windows installer.
;
; Design goals:
;   * one download, one double-click, no ZIP and no admin prompt;
;   * per-user install under %LOCALAPPDATA%\Programs\DrishtiX;
;   * Start Menu entry, optional Desktop shortcut, launch when finished;
;   * no network access during install: face models are not included in this release;
;   * never touch %LOCALAPPDATA%\TantraYantra\DrishtiX on install or uninstall.

#define MyAppName "DrishtiX"
; The build passes /DMyAppVersion from the VERSION file. The default keeps a manual
; compile working and must match VERSION (tests/test_release_consistency.py checks it).
#ifndef MyAppVersion
  #define MyAppVersion "1.2.0"
#endif
#define MyAppPublisher "TantraYantra"
#define MyAppURL "https://tantrayantra.github.io/tantrayantra-website/"
#define MyAppExeName "DrishtiX.exe"

; CI builds use ..\dist\DrishtiX. Local builds can override with
;   ISCC.exe /DPayloadDir="C:\path\to\built\DrishtiX" installer\DrishtiX.iss
#ifndef PayloadDir
  #define PayloadDir "..\dist\DrishtiX"
#endif

[Setup]
AppId={{49C5BBAD-2316-4C5C-8E52-A34001E03BD7}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
VersionInfoVersion={#MyAppVersion}.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} Setup
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}

DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableWelcomePage=no

PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

OutputDir=..\release
OutputBaseFilename=DrishtiX-Setup
SetupIconFile=..\assets\drishtix_logo.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}

Compression=lzma2/max
SolidCompression=yes
LZMAUseSeparateProcess=yes
CloseApplications=yes
CloseApplicationsFilter=*.exe
RestartApplications=no
; The 1.0.0 build was called PeopleLens and lived in a different folder, so do
; not inherit that install path. The uninstall entry (same AppId) is reused.
UsePreviousAppDir=no
SetupLogging=yes

WizardStyle=modern
ShowLanguageDialog=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#PayloadDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

