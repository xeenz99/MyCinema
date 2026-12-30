@echo off
title Creazione installer CineFresh
cd /d "%~dp0"
echo.
echo  [1/3] Installo i componenti (solo la prima volta)...
python -m pip install --upgrade -r requisiti.txt || goto errore

echo.
echo  [2/3] Creo il programma...
python -m PyInstaller --noconfirm --onedir --windowed --name MyCinema --icon mycinema.ico ^
  --add-data "mycinema.ico;." --add-data "ui_web;ui_web" --collect-all webview --collect-all clr_loader --hidden-import clr ^
  --hidden-import pystray._win32 MyCinema.py || goto errore

echo.
echo  [3/3] Creo l'installer...
python strumenti\raccogli_licenze.py dist\LICENZE_TERZE_PARTI.txt || goto errore
set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist %ISCC% set ISCC="%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not exist %ISCC% (
  echo  Installo Inno Setup...
  winget install -e --id JRSoftware.InnoSetup --silent --accept-package-agreements --accept-source-agreements
  set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
  if not exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set ISCC="%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
)
%ISCC% installer\MyCinema.iss || goto errore

echo.
echo  FATTO: l'installer e' in  dist\CineFresh_Setup_*.exe
explorer dist
pause
exit /b 0
:errore
echo.
echo  Qualcosa e' andato storto. Mandami il testo qui sopra.
pause
exit /b 1
