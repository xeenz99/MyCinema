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
UninstallDisplayIcon={app}\MyCinemaLauncher.exe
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
Source: "..\dist\MyCinema\*"; DestDir: "{app}\versions\{#AppVersion}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\dist\MyCinemaLauncher\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\MyCinemaLauncher.exe"
Name: "{group}\Disinstalla {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\MyCinemaLauncher.exe"; Tasks: desktopicon

[Code]
function MoveFileEx(lpExistingFileName, lpNewFileName: String; dwFlags: LongWord): Boolean;
  external 'MoveFileExW@kernel32.dll stdcall';

procedure CurStepChanged(CurStep: TSetupStep);
var
  Righe: TArrayOfString;
  Attiva, Precedente, Temporaneo: String;
begin
  if CurStep <> ssPostInstall then
    exit;

  Attiva := '';
  Precedente := '';
  if LoadStringsFromFile(ExpandConstant('{app}\active.txt'), Righe) then begin
    if GetArrayLength(Righe) > 0 then
      Attiva := Trim(Righe[0]);
    if GetArrayLength(Righe) > 1 then
      Precedente := Trim(Righe[1]);
  end;

  if Attiva <> '{#AppVersion}' then begin
    Precedente := Attiva;
    if (Precedente = '') and FileExists(ExpandConstant('{app}\MyCinema.exe')) then
      Precedente := 'legacy';
  end;

  Temporaneo := ExpandConstant('{app}\active.txt.new');
  if not SaveStringToFile(Temporaneo, '{#AppVersion}' + #13#10 + Precedente + #13#10, False) then
    RaiseException('Non riesco a preparare il registro della versione attiva.');
  if not MoveFileEx(Temporaneo, ExpandConstant('{app}\active.txt'), 9) then
    RaiseException('Non riesco ad attivare la nuova versione in modo sicuro.');
end;

[Run]
Filename: "{app}\MyCinemaLauncher.exe"; Description: "Avvia {#AppName}"; Flags: nowait postinstall skipifsilent runasoriginaluser
Filename: "{app}\MyCinemaLauncher.exe"; Flags: nowait runasoriginaluser; Check: WizardSilent
