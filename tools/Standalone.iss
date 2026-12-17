[Setup]
AppId=Skytop.Windows.User
AppName=Skytop
AppVersion=0.1.12
AppPublisher=Skytop
DefaultDirName={localappdata}\Programs\Skytop
DefaultGroupName=Skytop
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=Skytop-Setup
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
DisableDirPage=yes
UninstallDisplayIcon={app}\Skytop.exe
SetupLogging=yes
CloseApplications=yes
RestartApplications=no
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"
Name: "handsfree"; Description: "Allow microphone and start listening whenever Skytop opens"; GroupDescription: "Hands-free mode. Nearby voices can open apps and websites or control windows until you say Stop listening or press Ctrl+Alt+Esc."; Flags: unchecked
Name: "handsfree\signin"; Description: "Start Skytop and listen when I sign in to Windows"; Flags: unchecked
[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "SkytopHandsFree"; ValueData: """{app}\Skytop.exe"""; Tasks: handsfree\signin; Flags: uninsdeletevalue; Check: not WizardSilent
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "SkytopHandsFree"; Tasks: not handsfree\signin; Flags: deletevalue; Check: not WizardSilent
Root: HKCU; Subkey: "Software\Skytop"; ValueType: dword; ValueName: "VoiceOnOpen"; ValueData: "1"; Tasks: handsfree; Flags: uninsdeletevalue; Check: not WizardSilent
Root: HKCU; Subkey: "Software\Skytop"; ValueType: none; ValueName: "VoiceOnOpen"; Tasks: not handsfree; Flags: deletevalue; Check: not WizardSilent
[Files]
Source: "..\standalone\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
[Icons]
Name: "{autoprograms}\Skytop"; Filename: "{app}\Skytop.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\Skytop"; Filename: "{app}\Skytop.exe"; WorkingDir: "{app}"; Tasks: desktopicon
[Run]
Filename: "{app}\Skytop.exe"; Description: "Open Skytop"; Flags: nowait postinstall skipifsilent
