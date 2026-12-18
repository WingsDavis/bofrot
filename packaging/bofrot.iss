; Inno Setup recipe: makes Bofrot-Setup.exe from dist\Bofrot. Installs for you only, no admin needed.
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
[Setup]
AppId={{8D0B7B0E-52A4-4C53-9C0B-B0F207B0F207}
AppName=Bofrot
AppVersion={#AppVersion}
AppPublisher=Ramzyq
AppPublisherURL=https://github.com/ramzyq/bofrot
DefaultDirName={localappdata}\Programs\Bofrot
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist
OutputBaseFilename=Bofrot-Setup
SetupIconFile=..\assets\bofrot.ico
UninstallDisplayIcon={app}\Bofrot.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"
[Files]
Source: "..\dist\Bofrot\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
[Tasks]
Name: desktopicon; Description: "Put a Bofrot shortcut on the desktop"
[Icons]
Name: "{autoprograms}\Bofrot"; Filename: "{app}\Bofrot.exe"
Name: "{autodesktop}\Bofrot"; Filename: "{app}\Bofrot.exe"; Tasks: desktopicon
[Registry]
; He only starts with Windows if you ask him to; uninstalling takes that away too.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "Bofrot"; ValueType: none; Flags: uninsdeletevalue dontcreatekey
[Run]
Filename: "{app}\Bofrot.exe"; Description: "Start Bofrot"; Flags: nowait postinstall skipifsilent
