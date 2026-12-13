; Installer di MyCinema (Inno Setup 6)
#define AppName "MyCinema"
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{2DDCA96D-D179-4791-9943-C6621E7B5CE4}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppName}
CloseApplications=yes
RestartApplications=no
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
UninstallDisplayIcon={app}\MyCinema.exe
SetupIconFile=..\mycinema.ico
OutputDir=..\dist
OutputBaseFilename=MyCinema_Setup_{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"

[Tasks]
Name: "desktopicon"; Description: "Crea un'icona sul desktop"; GroupDescription: "Icone:"

[Files]
Source: "..\dist\MyCinema\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\MyCinema.exe"
Name: "{group}\Disinstalla {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\MyCinema.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\MyCinema.exe"; Description: "Avvia {#AppName}"; Flags: nowait postinstall skipifsilent runasoriginaluser
; dopo un aggiornamento automatico (installazione silenziosa) riapre MyCinema
Filename: "{app}\MyCinema.exe"; Flags: nowait runasoriginaluser; Check: WizardSilent
