; Inno Setup script for YouTube Transcript Extractor.
; Build with:  iscc /DAppVersion=1.0.0 installer\installer.iss
; (build.bat and the GitHub workflow pass the version from yt_transcript/__init__.py)

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "YouTube Transcript Extractor"
#define AppExe "YouTubeTranscriptExtractor.exe"

[Setup]
; AppId identifies the app to Windows. Never change it: it is what lets a newer
; installer find and upgrade an existing install instead of adding a second one.
AppId={{4DB50EFA-404B-47D4-B4B2-17A0EC0CABD7}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=djtrustgod
AppPublisherURL=https://github.com/djtrustgod/YouTube-Transcript-Extractor
AppSupportURL=https://github.com/djtrustgod/YouTube-Transcript-Extractor/issues
AppUpdatesURL=https://github.com/djtrustgod/YouTube-Transcript-Extractor/releases
VersionInfoVersion={#AppVersion}
; Installs for the current user, so no administrator prompt is needed.
PrivilegesRequired=lowest
DefaultDirName={autopf}\{#AppName}
DisableProgramGroupPage=yes
; On an upgrade, reuse the existing folder and skip the questions already answered.
UsePreviousAppDir=yes
DisableDirPage=auto
; Close the app if it is running so its files can be replaced.
CloseApplications=yes
RestartApplications=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SourceDir=..
OutputDir=dist
OutputBaseFilename=YouTubeTranscriptExtractor-Setup-{#AppVersion}
LicenseFile=LICENSE
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName={#AppName}
UninstallDisplayIcon={app}\{#AppExe}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[InstallDelete]
; Remove the previous version's libraries so an upgrade leaves no stale files.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\YouTubeTranscriptExtractor\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
