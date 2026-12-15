; Installer di MyCinema (Inno Setup 6)
#define AppName "MyCinema"
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#ifndef VersionInfoVersion
  #define VersionInfoVersion AppVersion
#endif

[Setup]
AppId={{2DDCA96D-D179-4791-9943-C6621E7B5CE4}
AppName={#AppName}
AppVersion={#AppVersion}
VersionInfoVersion={#VersionInfoVersion}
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

// Tiene SOLO la versione appena installata e quella precedente (per il ritorno indietro): le altre cartelle
// in versions\ si eliminano. Una cartella ancora in uso resta a metà ma non viene mai scelta dall'avviatore.
procedure PulisciVersioni(Tieni1, Tieni2: String);
var
  Trovato: TFindRec;
  Base: String;
begin
  Base := ExpandConstant('{app}\versions\');
  if FindFirst(Base + '*', Trovato) then
  try
    repeat
      if ((Trovato.Attributes and FILE_ATTRIBUTE_DIRECTORY) <> 0) and (Trovato.Name <> '.') and (Trovato.Name <> '..')
         and (CompareText(Trovato.Name, Tieni1) <> 0) and (CompareText(Trovato.Name, Tieni2) <> 0) then
        DelTree(Base + Trovato.Name, True, True, True);
    until not FindNext(Trovato);
  finally
    FindClose(Trovato);
  end;
end;

// Installazione «piatta» di prima dell'avviatore (MyCinema.exe e _internal nella cartella principale).
// Se è la versione precedente la sposto in versions\legacy: resta per «Torna indietro», ma non si apre più per
// sbaglio da un'icona vecchia. Se non serve più (la precedente è già una versione nuova) la elimino.
procedure SistemaInstallazionePiatta(Precedente: String);
var
  Radice, Dest: String;
begin
  Radice := ExpandConstant('{app}');
  if not FileExists(Radice + '\MyCinema.exe') then
    exit;
  if Precedente = 'legacy' then begin
    Dest := Radice + '\versions\legacy';
    if FileExists(Dest + '\MyCinema.exe') then
      exit;
    ForceDirectories(Dest);
    if RenameFile(Radice + '\MyCinema.exe', Dest + '\MyCinema.exe') then begin
      if DirExists(Radice + '\_internal') and not RenameFile(Radice + '\_internal', Dest + '\_internal') then
        RenameFile(Dest + '\MyCinema.exe', Radice + '\MyCinema.exe');   // rimetto com'era: resta valida
    end;
  end else begin
    DeleteFile(Radice + '\MyCinema.exe');
    DelTree(Radice + '\_internal', True, True, True);
  end;
end;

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
  SistemaInstallazionePiatta(Precedente);
  PulisciVersioni('{#AppVersion}', Precedente);
  // segno di installazione: se questa versione era stata scartata, l'avviatore la riprova
  SaveStringToFile(ExpandConstant('{app}\versions\{#AppVersion}\installata.txt'),
                   GetDateTimeString('yyyy-mm-dd hh:nn:ss', '-', ':') + #13#10, False);
end;

[UninstallDelete]
; versioni precedenti e vecchia installazione «piatta» (non registrate dall'installer)
Type: filesandordirs; Name: "{app}\versions"
Type: filesandordirs; Name: "{app}\_internal"
Type: files; Name: "{app}\MyCinema.exe"
Type: files; Name: "{app}\active.txt"

[Run]
Filename: "{app}\MyCinemaLauncher.exe"; Description: "Avvia {#AppName}"; Flags: nowait postinstall skipifsilent runasoriginaluser
Filename: "{app}\MyCinemaLauncher.exe"; Flags: nowait runasoriginaluser; Check: WizardSilent
