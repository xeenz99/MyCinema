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
set "SDB=%TIZEN%\tools\sdb.exe"
if not exist "%SDB%" (
  echo In Tizen Studio manca sdb.exe, che serve per parlare con la TV. Reinstalla Tizen Studio seguendo ISTRUZIONI.txt.
  goto fine
)
if not exist "MyCinema.wgt" (
  echo Manca MyCinema.wgt: estrai tutto lo zip in una cartella e riprova.
  goto fine
)
set /p IP=Indirizzo IP della TV (esempio 192.168.1.50): 
rem Il certificato gia usato: la TV accetta l'aggiornamento solo con lo stesso della prima volta.
set "DATI=%USERPROFILE%\tizen-studio-data"
if exist "%TIZEN%\sdk.info" for /f "tokens=1,* delims==" %%A in ('findstr /b "TIZEN_SDK_DATA_PATH=" "%TIZEN%\sdk.info"') do set "DATI=%%B"
set "PROFILO=CineFresh"
set "ELENCO=%DATI%\profile\profiles.xml"
if exist "%ELENCO%" (
  for /f tokens^=2^ delims^=^" %%A in ('findstr /c:"<profiles active=" "%ELENCO%"') do if not "%%A"=="" set "PROFILO=%%A"
  for %%N in (CineFresh MyCinema) do findstr /c:"<profile name=\"%%N\"" "%ELENCO%" >nul && set "PROFILO=%%N"
)
set /p PROFILO=Nome del profilo del certificato, Invio per usare [%PROFILO%]: 
echo.
echo 1 di 3 - Mi collego alla TV
"%SDB%" connect %IP%:26101
"%SDB%" devices | findstr /b /c:"%IP%:26101" | findstr /c:"device" >nul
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
call "%TIZEN%\tools\ide\bin\tizen.bat" install -n MyCinema.wgt -s %IP%:26101 -- "%CD%\firmata" > "firmata\esito.txt" 2>&1
type "firmata\esito.txt"
echo.
findstr /i /c:"certificate error" "firmata\esito.txt" >nul && (
  echo La TV non accetta questo certificato: serve lo stesso della prima installazione.
  echo Riapri questo file e scrivi il nome di un altro profilo. Li trovi in Tizen Studio, Tools, Certificate Manager.
  echo Non togliere l'app dalla TV: non serve.
  goto fine
)
echo Se qui sopra leggi "successfully installed", CineFresh e tra le app della TV.
:fine
echo.
pause
