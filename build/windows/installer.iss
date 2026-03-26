; Inno Setup 6 — from repo root:  "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" build\windows\installer.iss
; Requires: dist\BackgroundRemoval.exe and dist\INSTALL_WINDOWS.txt

#define MyAppName "Background Removal"
; Default version for local builds. CI overrides via: ISCC /DMyAppVersion=... /DMyAppVersionInfo=...
#define MyAppVersion "1.0.0"
#define MyAppVersionInfo "1.0.0.0"
#define MyAppPublisher "Background Removal"
#define MyAppExeName "BackgroundRemoval.exe"

[Setup]
AppId={{B5F8A31C-7E2D-4B9A-9C1D-4E8F2A1B3C5D}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=..\..\dist-installer
OutputBaseFilename=BackgroundRemoval-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin
DisableProgramGroupPage=no
UninstallDisplayIcon={app}\{#MyAppExeName}
WizardImageFile=branding\wizard-large.bmp
WizardSmallImageFile=branding\wizard-small.bmp
VersionInfoVersion={#MyAppVersionInfo}
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription=Background removal (local AI)
VersionInfoProductName={#MyAppName}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\..\dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\dist\INSTALL_WINDOWS.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch Background Removal"; Flags: nowait postinstall skipifsilent
