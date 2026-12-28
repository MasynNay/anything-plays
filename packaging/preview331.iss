[Setup]
AppId={{1884577B-3BED-4CEA-9DDA-7F74A211AD33}
AppName=Anything Plays 3.3.1 Preview 3
AppVersion=3.3.1-preview.3
DefaultDirName={localappdata}\Programs\Anything Plays 331 Preview
DisableDirPage=yes
UsePreviousAppDir=no
DefaultGroupName=Anything Plays 331 Preview
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=..\build\v21-icon\anything_plays.ico
UninstallDisplayIcon={app}\AnythingPlays.exe
OutputDir=..\out
OutputBaseFilename=AnythingPlaysSetup-3.3.1-preview.3
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern

[Files]
Source: "..\stage\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Anything Plays 3.3.1 Preview 3"; Filename: "{app}\AnythingPlays.exe"

[Run]
Filename: "{app}\AnythingPlays.exe"; Description: "Launch Anything Plays Preview 3"; Flags: nowait postinstall skipifsilent
