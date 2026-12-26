; Windows installer for the portable bundle in dist\Lilt (built by build_windows.ps1).
; Per-user install: no administrator prompt. User data (preview, pronunciations)
; lives in %LOCALAPPDATA%\Lilt Studio\Lilt and is kept on uninstall.

#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif

[Setup]
AppId={{20C671FF-5DE1-4137-A299-BED8EAF60BFE}
AppName=Lilt
AppVersion={#AppVersion}
AppPublisher=Lilt Studio
DefaultDirName={autopf}\Lilt
DefaultGroupName=Lilt
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=Lilt-setup-x64
UninstallDisplayIcon={app}\Lilt.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\Lilt\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Lilt"; Filename: "{app}\Lilt.exe"
Name: "{autodesktop}\Lilt"; Filename: "{app}\Lilt.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Lilt.exe"; Description: "{cm:LaunchProgram,Lilt}"; Flags: nowait postinstall skipifsilent
