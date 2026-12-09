#if defined(V33StableQABuild) || defined(V33StableFinalBuild)
  #define AppName "Anything Plays 3.3"
#elif defined(V331CandidateBuild)
  #define AppName "Anything Plays 3.3.1 Private QA"
#elif defined(V33CandidateBuild)
  #define AppName "Anything Plays 3.3 Private QA"
#elif defined(V32UpgradeQABuild)
  #define AppName "Anything Plays 3.2"
#elif defined(V32PreviewBuild)
  #define AppName "Anything Plays 3.2 Private Preview"
#elif defined(V311QABuild)
  #define AppName "Anything Plays 3.1.1 Private QA"
#elif defined(V31FinalBuild)
  #define AppName "Anything Plays 3.1"
#elif defined(V31RC2Build)
  #define AppName "Anything Plays 3.1 Release Candidate 2"
#elif defined(V31RCBuild)
  #define AppName "Anything Plays 3.1 Release Candidate 1"
#elif defined(V31PreviewBuild)
  #define AppName "Anything Plays 3.1 Preview 1"
#elif defined(ProductionBuild)
  #define AppName "Anything Plays"
#else
  #define AppName "Anything Plays 3.0 Preview"
#endif
#ifndef AppVersion
  #define AppVersion "3.0.0-alpha.1"
#endif
[Setup]
#if defined(V33StableQABuild) || defined(V33StableFinalBuild)
AppId={{753B9C90-2D6A-43E4-90E4-49393B3AE025}
#elif defined(V331CandidateBuild)
AppId={{B07FB0C3-6EF1-4B32-84B8-B69F0539F331}
#elif defined(V33CandidateBuild)
AppId={{4B38792D-4E9F-42A7-A14F-9B46D04B3303}
#elif defined(V32UpgradeQABuild)
AppId={{753B9C90-2D6A-43E4-90E4-49393B3AE025}
#elif defined(V32PreviewBuild)
AppId={{A0C96EA2-921A-49AC-AD1E-05A86EE7E320}
#elif defined(V311QABuild)
AppId={{D2946CA0-E7F8-4667-B1C5-A7733F570311}
#elif defined(V31FinalBuild)
AppId={{753B9C90-2D6A-43E4-90E4-49393B3AE025}
#elif defined(V31RC2Build)
AppId={{779FBB2F-1ACC-456E-A088-75D395CE98A3}
#elif defined(V31RCBuild)
AppId={{A3C2BEE4-4F7E-476F-A514-940FB1E1E071}
#elif defined(V31PreviewBuild)
AppId={{C9B0B32A-78D9-47DA-B991-41AC320D10F1}
#elif defined(ProductionBuild)
AppId={{A10F0E4B-E548-4C9A-B93F-5B05493AA844}
#else
AppId={{AADD80D2-54CD-4FD9-BB42-A669D15C8B45}
#endif
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Anything Plays
#if defined(V33StableQABuild) || defined(V33StableFinalBuild)
DefaultDirName={autopf}\Anything Plays 3.1
DefaultGroupName=Anything Plays 3.1
#elif defined(V331CandidateBuild)
DefaultDirName={autopf}\Anything Plays 3.3.1 Private QA
DefaultGroupName=Anything Plays 3.3.1 Private QA
#elif defined(V33CandidateBuild)
DefaultDirName={autopf}\Anything Plays 3.3 Private QA
DefaultGroupName=Anything Plays 3.3 Private QA
#elif defined(V32UpgradeQABuild)
DefaultDirName={autopf}\Anything Plays 3.1
DefaultGroupName=Anything Plays 3.1
#elif defined(V32PreviewBuild)
DefaultDirName={autopf}\Anything Plays 3.2 Private Preview
DefaultGroupName=Anything Plays 3.2 Private Preview
#elif defined(V311QABuild)
DefaultDirName={autopf}\Anything Plays 3.1.1 Private QA
DefaultGroupName=Anything Plays 3.1.1 Private QA
#elif defined(V31FinalBuild)
DefaultDirName={autopf}\Anything Plays 3.1
DefaultGroupName=Anything Plays 3.1
#elif defined(V31RC2Build)
DefaultDirName={autopf}\Anything Plays 3.1 Release Candidate 2
DefaultGroupName=Anything Plays 3.1 Release Candidate 2
#elif defined(V31RCBuild)
DefaultDirName={autopf}\Anything Plays 3.1 Release Candidate 1
DefaultGroupName=Anything Plays 3.1 Release Candidate 1
#elif defined(V31PreviewBuild)
DefaultDirName={autopf}\Anything Plays 3.1 Preview 1
DefaultGroupName=Anything Plays 3.1 Preview 1
#elif defined(ProductionBuild)
DefaultDirName={autopf}\Anything Plays
DefaultGroupName=Anything Plays
#else
DefaultDirName={autopf}\Anything Plays 3.0 Preview
DefaultGroupName=Anything Plays 3.0 Preview
#endif
DisableProgramGroupPage=yes
OutputDir=..\release
#if defined(V32UpgradeQABuild) || defined(V33StableQABuild)
OutputBaseFilename=AnythingPlaysSetup-{#AppVersion}-PRIVATE-UPGRADE-QA
#else
OutputBaseFilename=AnythingPlaysSetup-{#AppVersion}
#endif
SetupIconFile=..\build\v21-icon\anything_plays.ico
UninstallDisplayIcon={app}\AnythingPlays.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Files]
Source: "..\dist\AnythingPlays\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
#if defined(V33StableQABuild) || defined(V33StableFinalBuild)
Name: "{group}\Anything Plays 3.3"; Filename: "{app}\AnythingPlays.exe"
Name: "{autodesktop}\Anything Plays 3.3"; Filename: "{app}\AnythingPlays.exe"; Tasks: desktopicon
#elif defined(V331CandidateBuild)
Name: "{group}\Anything Plays 3.3.1 Private QA"; Filename: "{app}\AnythingPlays.exe"
Name: "{autodesktop}\Anything Plays 3.3.1 Private QA"; Filename: "{app}\AnythingPlays.exe"; Tasks: desktopicon
#elif defined(V33CandidateBuild)
Name: "{group}\Anything Plays 3.3 Private QA"; Filename: "{app}\AnythingPlays.exe"
Name: "{autodesktop}\Anything Plays 3.3 Private QA"; Filename: "{app}\AnythingPlays.exe"; Tasks: desktopicon
#elif defined(V32UpgradeQABuild)
Name: "{group}\Anything Plays 3.2"; Filename: "{app}\AnythingPlays.exe"
Name: "{autodesktop}\Anything Plays 3.2"; Filename: "{app}\AnythingPlays.exe"; Tasks: desktopicon
#elif defined(V32PreviewBuild)
Name: "{group}\Anything Plays 3.2 Private Preview"; Filename: "{app}\AnythingPlays.exe"
Name: "{autodesktop}\Anything Plays 3.2 Private Preview"; Filename: "{app}\AnythingPlays.exe"; Tasks: desktopicon
#elif defined(V311QABuild)
Name: "{group}\Anything Plays 3.1.1 Private QA"; Filename: "{app}\AnythingPlays.exe"
Name: "{autodesktop}\Anything Plays 3.1.1 Private QA"; Filename: "{app}\AnythingPlays.exe"; Tasks: desktopicon
#elif defined(V31FinalBuild)
Name: "{group}\Anything Plays 3.1"; Filename: "{app}\AnythingPlays.exe"
Name: "{autodesktop}\Anything Plays 3.1"; Filename: "{app}\AnythingPlays.exe"; Tasks: desktopicon
#elif defined(V31RC2Build)
Name: "{group}\Anything Plays 3.1 Release Candidate 2"; Filename: "{app}\AnythingPlays.exe"
Name: "{autodesktop}\Anything Plays 3.1 Release Candidate 2"; Filename: "{app}\AnythingPlays.exe"; Tasks: desktopicon
#elif defined(V31RCBuild)
Name: "{group}\Anything Plays 3.1 Release Candidate 1"; Filename: "{app}\AnythingPlays.exe"
Name: "{autodesktop}\Anything Plays 3.1 Release Candidate 1"; Filename: "{app}\AnythingPlays.exe"; Tasks: desktopicon
#elif defined(V31PreviewBuild)
Name: "{group}\Anything Plays 3.1 Preview 1"; Filename: "{app}\AnythingPlays.exe"
Name: "{autodesktop}\Anything Plays 3.1 Preview 1"; Filename: "{app}\AnythingPlays.exe"; Tasks: desktopicon
#elif defined(ProductionBuild)
Name: "{group}\Anything Plays"; Filename: "{app}\AnythingPlays.exe"
Name: "{autodesktop}\Anything Plays"; Filename: "{app}\AnythingPlays.exe"; Tasks: desktopicon
#else
Name: "{group}\Anything Plays 3.0 Preview"; Filename: "{app}\AnythingPlays.exe"
Name: "{autodesktop}\Anything Plays 3.0 Preview"; Filename: "{app}\AnythingPlays.exe"; Tasks: desktopicon
#endif

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Run]
Filename: "{app}\AnythingPlays.exe"; Description: "Launch Anything Plays"; Flags: nowait postinstall skipifsilent
