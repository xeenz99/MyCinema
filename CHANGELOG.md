# Registro delle modifiche

## 1.8.0-beta.11 · candidata del 16 dicembre 2026

- Oscuramento dei dati di accesso riconosciuti prima della scrittura nel registro, comprese le eccezioni. Prove con dati sintetici e rotazione dei file.
- Collaudo su Windows con compilazione, prove e produzione di installer e APK per la stessa revisione. Il tag beta riutilizza i pacchetti verificati. La pubblicazione automatica delle stabili tramite semplice tag è disattivata.
- Aggiunte le regole operative e la roadmap alla radice.
- Un errore di copia durante il passaggio da DeviceDesk poteva sembrare un successo. Ora ogni elemento viene preparato in una cartella temporanea, la conclusione viene registrata solo a lavoro finito e i file di impostazioni illeggibili vengono preservati.
- Prima i due pacchetti potevano essere pubblicati indipendentemente dalle prove. Ora anche gli altri controlli del commit e le segnalazioni gravi bloccano la pubblicazione.
- Aggiunte 12 prove mirate per migrazione, coordinamento, finestra del player e sottotitoli.
- Git non aveva un autore configurato. Per i commit della sessione è stata usata un’identità tecnica temporanea, senza modificare la configurazione personale.

Per le versioni precedenti consulta [NOVITA.md](NOVITA.md).
