; VALORANT Agent Ready installer (Inno Setup 6).
; Per-user install, no admin rights required. French and English setup wizard.
; Built automatically by .github/workflows/build.ps1:
;   ISCC /DMyAppVersion=1.2.0 installeur\agent_ready.iss

#define MyAppName "VALORANT Agent Ready"
#define MyAppExe "VALORANT Agent Ready.exe"
#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif

[Setup]
AppId={{6B1F3A52-8C4E-4D7A-9E21-5F0C7B3A9D44}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher=majhul
AppPublisherURL=https://github.com/goldenarabesque/valorant-agent-ready
AppSupportURL=https://github.com/goldenarabesque/valorant-agent-ready/issues
DefaultDirName={localappdata}\Programs\{#MyAppName}
DisableDirPage=auto
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=VALORANT-Agent-Ready-Setup
SetupIconFile=..\ressources\icone.ico
UninstallDisplayIcon={app}\{#MyAppExe}
UninstallDisplayName={#MyAppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "bureau"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\{#MyAppName}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: bureau

[Run]
Filename: "{app}\{#MyAppExe}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent
; automatic update (silent install started by the app with /apresmaj=1): restart the app afterwards
Filename: "{app}\{#MyAppExe}"; Flags: nowait; Check: ApresMiseAJour

[Code]
function ApresMiseAJour: Boolean;
begin
  Result := ExpandConstant('{param:apresmaj|0}') = '1';
end;
