@echo off
setlocal enabledelayedexpansion
title CineFresh per TV Samsung
cd /d "%~dp0"
set "TIZEN="
for %%D in ("%TIZEN_STUDIO%" "C:\tizen-studio" "%USERPROFILE%\tizen-studio" "D:\tizen-studio") do if not defined TIZEN if exist "%%~D\tools\ide\bin\tizen.bat" set "TIZEN=%%~D"
if not defined TIZEN (
  echo Tizen Studio non trovato. Installalo seguendo ISTRUZIONI.txt, poi riapri questo file.
  goto fine
)
if not exist "MyCinema.wgt" (
  echo Manca MyCinema.wgt: estrai tutto lo zip in una cartella e riprova.
  goto fine
)
set /p IP=Indirizzo IP della TV (esempio 192.168.1.50): 
set "PROFILO=CineFresh"
set /p PROFILO=Nome del profilo del certificato [CineFresh]: 
echo.
echo 1 di 3 - Mi collego alla TV
"%TIZEN%\tools\sdb.exe" connect %IP%:26101
"%TIZEN%\tools\sdb.exe" devices | findstr /b /c:"%IP%:26101" | findstr /c:"device" >nul
if errorlevel 1 (
  echo La TV non accetta il collegamento. Controlla che sia accesa, in modalita sviluppatore e con l'indirizzo di questo PC.
  goto fine
)
echo.
echo 2 di 3 - Firmo l'app con il tuo certificato
if exist firmata rmdir /s /q firmata
mkdir firmata
call "%TIZEN%\tools\ide\bin\tizen.bat" package -t wgt -s "%PROFILO%" -o "%CD%\firmata" -- "%CD%\MyCinema.wgt"
if not exist "firmata\MyCinema.wgt" (
  echo Firma non riuscita. Controlla il nome del profilo in Tizen Studio, Tools, Certificate Manager.
  goto fine
)
echo.
echo 3 di 3 - Installo sulla TV
call "%TIZEN%\tools\ide\bin\tizen.bat" install -n MyCinema.wgt -s %IP%:26101 -- "%CD%\firmata"
echo.
echo Se qui sopra leggi "successfully installed", CineFresh e tra le app della TV.
:fine
echo.
pause
