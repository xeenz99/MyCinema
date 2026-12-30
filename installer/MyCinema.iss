; Installer di MyCinema (Inno Setup 6)
#define AppName "CineFresh"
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
OutputBaseFilename=CineFresh_Setup_{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
italian.DesktopIconTask=Crea un'icona sul desktop
english.DesktopIconTask=Create a desktop icon
italian.IconsGroup=Icone:
english.IconsGroup=Icons:
italian.UninstallShortcut=Disinstalla {#AppName}
english.UninstallShortcut=Uninstall {#AppName}
italian.PowerShellMissing=Non trovo PowerShell: non posso chiedere a CineFresh di chiudersi in sicurezza.
english.PowerShellMissing=PowerShell was not found: CineFresh cannot be asked to shut down safely.
italian.SafeShutdownStartFailed=Non riesco ad avviare la chiusura sicura di CineFresh. Chiudi il programma e riprova.
english.SafeShutdownStartFailed=Could not start the safe shutdown of CineFresh. Close the app and try again.
italian.CloseMyCinema=Chiudi CineFresh dall'icona vicino all'orologio (tasto destro > Esci) e riprova.
english.CloseMyCinema=Close CineFresh from the system tray icon (right-click > Exit) and try again.
italian.ActiveVersionWriteFailed=Non riesco a preparare il registro della versione attiva.
english.ActiveVersionWriteFailed=Could not prepare the active-version record.
italian.ActiveVersionMoveFailed=Non riesco ad attivare la nuova versione in modo sicuro.
english.ActiveVersionMoveFailed=Could not safely activate the new version.
italian.LaunchMyCinema=Avvia {#AppName}
english.LaunchMyCinema=Start {#AppName}

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopIconTask}"; GroupDescription: "{cm:IconsGroup}"

[Files]
Source: "..\dist\LICENZE_TERZE_PARTI.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\MyCinema\*"; DestDir: "{app}\versions\{#AppVersion}"; Flags: ignoreversion recursesubdirs createallsubdirs
; Uno solo per tutte le versioni: cambia di rado e pesa più del programma.
Source: "..\dist\ffmpeg\*"; DestDir: "{app}\ffmpeg"; Flags: ignoreversion
Source: "..\dist\MyCinemaLauncher\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; i collegamenti con il nome di prima
Type: files; Name: "{group}\MyCinema.lnk"
Type: files; Name: "{group}\Disinstalla MyCinema.lnk"
Type: files; Name: "{group}\Uninstall MyCinema.lnk"
Type: files; Name: "{autodesktop}\MyCinema.lnk"

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\MyCinemaLauncher.exe"
Name: "{group}\{cm:UninstallShortcut}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\MyCinemaLauncher.exe"; Tasks: desktopicon

[Code]
function MoveFileEx(lpExistingFileName, lpNewFileName: String; dwFlags: LongWord): Boolean;
  external 'MoveFileExW@kernel32.dll stdcall';

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  PowerShell, Parametri: String;
  Codice: Integer;
begin
  Result := '';
  PowerShell := ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe');
  if not FileExists(PowerShell) then begin
    Result := CustomMessage('PowerShellMissing');
    exit;
  end;

  // Il programma può essere nascosto nell'area di notifica: il normale CloseApplications
  // non garantisce che esegua il suo arresto protetto. Gli mando un comando sul listener locale
  // e aspetto che escano sia MyCinema sia il launcher che lo sta aspettando.
  Parametri := '-NoProfile -NonInteractive -WindowStyle Hidden -Command "' +
    '$app = Get-Process -Name ''MyCinema'' -ErrorAction SilentlyContinue; ' +
    '$launcher = Get-Process -Name ''MyCinemaLauncher'' -ErrorAction SilentlyContinue; ' +
    'if ($app) { try { $c = [System.Net.Sockets.TcpClient]::new(); ' +
    '$c.Connect(''127.0.0.1'', 47671); $s = $c.GetStream(); ' +
    '$b = [System.Text.Encoding]::ASCII.GetBytes(''esci''); ' +
    '$s.Write($b, 0, $b.Length); $s.Flush(); $c.Close() } catch {} }; ' +
    '$fine = (Get-Date).AddSeconds(60); ' +
    'do { Start-Sleep -Milliseconds 250; ' +
    '$app = Get-Process -Name ''MyCinema'' -ErrorAction SilentlyContinue; ' +
    '$launcher = Get-Process -Name ''MyCinemaLauncher'' -ErrorAction SilentlyContinue ' +
    '} while (($app -or $launcher) -and (Get-Date) -lt $fine); ' +
    'if ($app -or $launcher) { exit 1 } else { exit 0 }"';

  if not Exec(PowerShell, Parametri, '', SW_HIDE, ewWaitUntilTerminated, Codice) then begin
    Result := CustomMessage('SafeShutdownStartFailed');
    exit;
  end;
  if Codice <> 0 then
    Result := CustomMessage('CloseMyCinema');
end;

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
    RaiseException(CustomMessage('ActiveVersionWriteFailed'));
  if not MoveFileEx(Temporaneo, ExpandConstant('{app}\active.txt'), 9) then
    RaiseException(CustomMessage('ActiveVersionMoveFailed'));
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
Filename: "{app}\MyCinemaLauncher.exe"; Description: "{cm:LaunchMyCinema}"; Flags: nowait postinstall skipifsilent runasoriginaluser
Filename: "{app}\MyCinemaLauncher.exe"; Flags: nowait runasoriginaluser; Check: WizardSilent
