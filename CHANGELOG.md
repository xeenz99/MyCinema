# Registro delle modifiche

## In preparazione · 1.8.0-beta.12

- Allineati la freccia e il pulsante di chiusura del player. Il titolo resta leggibile anche nei formati mobili.
- Separati episodi mancanti, disponibili da vedere e storico. Le locandine distinguono lo stato di visione dalla disponibilità e preservano il progresso dei contenuti rimossi.
- La Home a 390 px a volte non restituiva la misura durante il collaudo. La verifica attende il contenuto e segnala un eventuale timeout. Le icone dello stato di visione sono a 13 px. L’area di tocco «+N stagioni» è più ampia.
- Le copie Android usano nomi temporanei univoci e verificano dimensione e salvataggio prima di registrare il successo. La Raccolta ricontrolla lavoro e salvataggio quando si riprova a chiudere.
- Backup di pubblicazione verificato con SHA-256. Aggiunto il confronto numerico per preparare il passaggio alle RC.

## [1.8.0-beta.11](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.11) · 16 dicembre 2026

- Pubblicata come pre-release con installer Windows e APK Android. Superati i sette lavori del collaudo, compresi gli aggiornamenti dalla 1.7.3, 1.7.9, 1.7.14 e 1.8.0-beta.10.
- Oscuramento dei dati di accesso riconosciuti prima della scrittura nel registro, comprese le eccezioni. Prove con dati sintetici e rotazione dei file.
- Collaudo su Windows con compilazione, prove e produzione di installer e APK per la stessa revisione. Il tag beta riutilizza i pacchetti verificati. La pubblicazione automatica delle stabili tramite semplice tag è disattivata.
- Aggiunte le regole operative e la roadmap alla radice.
- Un errore di copia durante il passaggio da DeviceDesk poteva sembrare un successo. Ora ogni elemento viene preparato in una cartella temporanea, la conclusione viene registrata solo a lavoro finito e i file di impostazioni illeggibili vengono preservati.
- Prima i due pacchetti potevano essere pubblicati indipendentemente dalle prove. Ora anche gli altri controlli del commit e le segnalazioni gravi bloccano la pubblicazione.
- Aggiunte 12 prove mirate per migrazione, coordinamento, finestra del player e sottotitoli.
- Git non aveva un autore configurato. Per i commit della sessione è stata usata un’identità tecnica temporanea, senza modificare la configurazione personale.
- La verifica degli aggiornamenti copre anche la 1.7.9 e seleziona l’ultima stabile e l’ultima beta per data di pubblicazione. Le note includono prove pratiche per PC, telefono e TV.

Per le versioni precedenti consulta [NOVITA.md](NOVITA.md).
