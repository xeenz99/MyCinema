@echo off
rem Misura per un minuto quanto sono occupati i dischi e chi li usa. Non cambia nulla sul PC.
title MyCinema - misura dei dischi
echo.
echo   Lascia aperti il video e il torrent come quando noti il rallentamento.
echo.
set "MC_FILE=%~f0"
powershell.exe -NoProfile -Command "$t = [IO.File]::ReadAllText($env:MC_FILE); & ([scriptblock]::Create($t.Substring($t.LastIndexOf('#INIZIO') + 7)))"
if errorlevel 1 (echo. & echo   Misura non riuscita: fotografa questa finestra. & if not defined MC_USCITA pause & exit /b 1)
exit /b 0
#INIZIO
# Solo lettura: contatori di Windows. Nel riepilogo ci sono dischi e nomi dei programmi, mai titoli o cartelle.
$ErrorActionPreference = 'Stop'
$durata = 60; if ($env:MC_DURATA) { $durata = [int]$env:MC_DURATA }
$inv = [Globalization.CultureInfo]::InvariantCulture
function N($v, $f = '0.0') { ([double]$v).ToString($f, $inv) }
function Dischi { Get-CimInstance Win32_PerfRawData_PerfDisk_PhysicalDisk | Where-Object { $_.Name -ne '_Total' } }
function Programmi {
  $h = @{}
  Get-CimInstance Win32_PerfRawData_PerfProc_Process | Where-Object { $_.IDProcess -ne 0 -and $_.Name -ne '_Total' } | ForEach-Object {
    $h["$($_.IDProcess)|$($_.Name -replace '#\d+$')"] = @([double]$_.IOReadBytesPersec, [double]$_.IOWriteBytesPersec) }
  $h
}
function Rete { $s = 0.0; Get-CimInstance Win32_PerfRawData_Tcpip_NetworkInterface | ForEach-Object { $s += [double]$_.BytesReceivedPersec }; $s }
function Ffmpeg($ruoli) {
  Get-CimInstance Win32_Process -Filter "Name='ffmpeg.exe'" | ForEach-Object {
    $c = $_.CommandLine
    $r = if (-not $c) { 'scopo non leggibile' }
      elseif ($c -match 'chromaprint|silencedetect|blackdetect') { 'analisi di sigle e titoli di coda' }
      elseif ($c -match 'hls|segment') { 'conversione per la visione' }
      elseif ($c -match 'fps=|mjpeg|image2|\.jpg') { 'anteprime o immagini' }
      else { 'altro lavoro' }
    $ruoli[$r] = 1 + [int]$ruoli[$r] }
}
$tipi = @{}
try { Get-PhysicalDisk | ForEach-Object { $tipi["$($_.DeviceId)"] = switch ("$($_.MediaType)") { 'SSD' { 'SSD' } 'HDD' { 'disco meccanico' } default { 'disco' } } } } catch { }

$giro32 = 4294967296.0
$somma = @{}; $ultimi = @{}; $usi = @{}; $ruoli = @{}; $cpu = @()
foreach ($d in Dischi) { $ultimi[$d.Name] = $d; $somma[$d.Name] = @{ ora = 0.0; fermo = 0.0; attesa = 0.0; n = 0.0; letti = 0.0; scritti = 0.0; coda = 0; pieno = 0; misure = 0 } }
if (-not $ultimi.Count) { throw 'Windows non fornisce i contatori dei dischi' }
$prima = Programmi; $rete = Rete; $orologio = [Diagnostics.Stopwatch]::StartNew(); $prossimi = 5
while ($orologio.Elapsed.TotalSeconds -lt $durata) {
  Start-Sleep -Milliseconds 1000
  foreach ($d in Dischi) {
    $p = $ultimi[$d.Name]; $s = $somma[$d.Name]; if (-not $p) { continue }
    $ora = [double]$d.Timestamp_Sys100NS - [double]$p.Timestamp_Sys100NS; if ($ora -le 0) { continue }
    $fermo = [Math]::Min($ora, [Math]::Max(0, [double]$d.PercentIdleTime - [double]$p.PercentIdleTime))
    # contatori a 32 bit: ripartono da zero
    $t = [double]$d.AvgDisksecPerTransfer - [double]$p.AvgDisksecPerTransfer; if ($t -lt 0) { $t += $giro32 }
    $n = [double]$d.AvgDisksecPerTransfer_Base - [double]$p.AvgDisksecPerTransfer_Base; if ($n -lt 0) { $n += $giro32 }
    $s.ora += $ora; $s.fermo += $fermo; $s.attesa += $t / [double]$d.Frequency_PerfTime; $s.n += $n
    $s.letti += [Math]::Max(0, [double]$d.DiskReadBytesPersec - [double]$p.DiskReadBytesPersec)
    $s.scritti += [Math]::Max(0, [double]$d.DiskWriteBytesPersec - [double]$p.DiskWriteBytesPersec)
    $s.coda = [Math]::Max($s.coda, [int]$d.CurrentDiskQueueLength); $s.misure++
    if ($fermo / $ora -le 0.05) { $s.pieno++ }
    $ultimi[$d.Name] = $d
  }
  $passati = $orologio.Elapsed.TotalSeconds
  if ($passati -ge $prossimi -or $passati -ge $durata) {
    $prossimi = $passati + 5
    $dopo = Programmi
    foreach ($k in $dopo.Keys) {
      $a = if ($prima.ContainsKey($k)) { $prima[$k] } else { @(0.0, 0.0) }; $nome = $k.Split('|', 2)[1]
      if (-not $usi.ContainsKey($nome)) { $usi[$nome] = @(0.0, 0.0) }
      $usi[$nome][0] += [Math]::Max(0, $dopo[$k][0] - $a[0]); $usi[$nome][1] += [Math]::Max(0, $dopo[$k][1] - $a[1])
    }
    $prima = $dopo
    try { $cpu += [double](Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'").PercentProcessorTime } catch { }
    try { Ffmpeg $ruoli } catch { }
    Write-Host "  Misuro... ancora $([Math]::Max(0, [int]($durata - $passati))) secondi"
  }
}
$sec = $orologio.Elapsed.TotalSeconds
$r = @("MyCinema - misura dei dischi, $([int]$sec) secondi, $(Get-Date -Format 'dd/MM/yyyy HH:mm')")
$r += "Processore $(N ($cpu | Measure-Object -Average).Average '0')%, rete in arrivo $(N ([Math]::Max(0, (Rete) - $rete) / 1e6 / $sec)) MB/s"
$r += '', 'Dischi:'
foreach ($k in ($somma.Keys | Sort-Object)) {
  $s = $somma[$k]; if (-not $s.misure) { continue }
  $tipo = $tipi[$k.Split(' ')[0]]; if (-not $tipo) { $tipo = 'disco' }
  $ms = if ($s.n) { 1000 * $s.attesa / $s.n } else { 0 }; $t = $s.ora / 1e7
  $r += "- $k ($tipo): occupato $(N (100 * (1 - $s.fermo / $s.ora)) '0')%, pieno $($s.pieno) misure su $($s.misure), $(N $ms) ms per operazione, coda massima $($s.coda), legge $(N ($s.letti / 1e6 / $t)) MB/s, scrive $(N ($s.scritti / 1e6 / $t)) MB/s"
}
$r += '', 'Programmi (tutto quello che leggono e scrivono, anche dalla rete):'
$usi.GetEnumerator() | Sort-Object { -($_.Value[0] + $_.Value[1]) } | Select-Object -First 10 | Where-Object { $_.Value[0] + $_.Value[1] -gt 1e5 * $sec } | ForEach-Object {
  $r += "- $($_.Key): legge $(N ($_.Value[0] / 1e6 / $sec)) MB/s, scrive $(N ($_.Value[1] / 1e6 / $sec)) MB/s" }
$r += '', 'FFmpeg:'
if ($ruoli.Count) { $ruoli.Keys | ForEach-Object { $r += "- $_ (visto $($ruoli[$_]) volte)" } } else { $r += '- non era in funzione' }
$file = $env:MC_USCITA
if (-not $file) { $file = Join-Path ([Environment]::GetFolderPath('Desktop')) "Misura dischi $(Get-Date -Format 'HH.mm.ss').txt" }
$r | Set-Content -LiteralPath $file -Encoding UTF8
if (-not $env:MC_USCITA) { Start-Process notepad.exe "`"$file`"" }
