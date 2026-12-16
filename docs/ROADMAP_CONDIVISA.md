# MYCINEMA — ROADMAP CONDIVISA CHATGPT + CLAUDE

> Documento storico. Le direttive operative attuali sono in [AGENTS.md](../AGENTS.md).

**Aggiornata:** 15/12/2026
**Repository:** xeenz99/MyCinema
**Branch di lavoro:** `chatgpt/1.8-pre` (base `hardening/stabilita-1.7.x` @ `1dbe03c`).
**Riferimento 1.7.14:** pubblicata; tag `v1.7.14` = `hardening/stabilita-1.7.x` @ `1dbe03c`.
**Obiettivo finale:** MyCinema 1.8.0 e prima beta (`1.8.0-beta.1`)

> Sostituisce la roadmap del 14/12/2026. Le percentuali sono stimate dal codice e dalle prove realmente
> eseguite (suite Windows e installer su GitHub Actions), non dalla documentazione.

---

## 1. STATO GENERALE

| Fase | Avanzamento | Stato |
|---|---:|---|
| 1. Stabilità e protezione dati | 97% | 🟢 Quasi completa |
| 2. Profili e gestione dati | 100% | 🟢 Integrati; collaudo reale in attesa |
| 3. Affidabilità, manutenzione e lavori automatici | 100% | 🟢 Blocchi 2 e 3 completati |
| 4. Funzioni avanzate e accesso mobile | 95% | 🟡 Integrata; collaudo reale in attesa |
| 5. Aggiornamenti, rollback e beta | 80% | 🟡 Collaudo reale e beta da preparare |

### Versioni stabili pubblicate dal 14/12

| Versione | Contenuto principale |
|---|---|
| 1.7.9 | P0 dell'avviatore risolti, «Torna indietro» (rollback programma e dati), pulizia vecchie versioni, «L'ho visto» dal telefono, suite completa ripristinata (27 prove generali) |
| 1.7.10 | Film segnati visti ai titoli di coda (`film_finito`), serie finita cancellata del tutto, scelta «Subito / Il giorno dopo», pulizia avanzi nelle cartelle delle serie finite |
| 1.7.11 | Vecchia installazione «piatta» spostata e poi eliminata; lavori «a basso regime» mentre guardi invece che in pausa; «Aggiorna ora» corretto; una sola copia del programma anche aprendolo di fila |
| 1.7.12 | Consigliati rinnovati, ricerca globale (attori, registi, saghe, titoli online), scheda dei titoli che non hai, titoli visti e cancellati restano nelle sezioni, Uscite con consigli e giorno cliccabile, riposo con minuti personalizzati, copertine scaricate e compresse, Jellyfin vede prima i file nuovi |
| **1.7.13** | **Approvata da Claude; suite Windows e installer verdi sul commit `748cad2`. Il tag viene creato dall'utente.** |
| **1.7.14** | **Pubblicata**: tag `v1.7.14`, target `1dbe03c`; suite completa Windows, installer, avviatore, Jellyfin e audit dati verdi. |

### Contenuto della 1.7.13 (pronta)

- **Backup bloccato per ore — causa trovata.** `sqlite3.Connection.backup()` su un database occupato
  (Jellyfin o MyCinema che scrivono) riprova all'infinito dentro C, senza che stop o scadenza possano
  interromperlo. Sostituito con `VACUUM INTO` e attesa massima di 30 s; il ripristino continua a usare
  `backup()` in-place, perché legge da una copia di backup ferma. Prova di regressione con un database in
  `BEGIN EXCLUSIVE`.
- **Aggiornamento annullato che lasciava MyCinema «a metà»**, con i lavori già fermati e il programma
  aperto. Ora ricontrolla per 2 minuti e aggiorna appena è tutto fermo; se non ci riesce, avvisa.
- Backup: mai due insieme, barra di avanzamento, niente modalità sfondo di Windows (I/O «molto basso»),
  scadenza di 30 minuti.
- Pulizia automatica rimandata a fine visione e fatta tutta insieme: prima faceva partire una rilettura
  completa di Jellyfin a ogni episodio, che interrompeva le anteprime.
- Modalità gioco a schermo intero: anteprime di Jellyfin ferme (usano CUDA); backup, sigle e
  aggiornamenti in attesa; Raccolta e telefono piano.
- Un lavoro pesante in corso da più di 90 minuti non blocca più gli altri.
- Controllo aggiornamenti: dopo un errore di rete (PC appena risvegliato) riprova fra 10 minuti.

---

## 2. P0 — LAUNCHER E AGGIORNAMENTI ✅ COMPLETATI (1.7.9–1.7.13)

| # | Problema | Stato | Dove |
|---|---|---|---|
| 1 | Falso rollback con seconda istanza aperta | ✅ esito «istanza», nessun ripiego | `launcher.py`, `core/sfondo.py` |
| 2 | Avvio con Windows verso una vecchia versione | ✅ chiave Run sempre sull'avviatore | `sfondo.comando_avvio` |
| 3 | `active.txt` non scrivibile | ✅ gestito e segnalato | `launcher.py` |
| 4 | Console visibile | ✅ `--windowed --onedir` | `installer.yml` |
| 5 | Timeout d'avvio che interrompeva migrazioni | ✅ nessuna uccisione su avvio lento | `launcher.py` |
| + | Aggiornamento da 1.7.3 e successivi | ✅ prova reale in CI | `installer.yml` |
| + | «Aggiorna ora» che chiudeva senza installare | ✅ 1.7.11 | `ui_web_pagine.a_installa_aggiornamento` |
| + | Aggiornamento annullato da lavori lenti a fermarsi | ✅ 1.7.13 | `aggiornamenti.programma_avvio` |

---

## 3. LAVORI ASSEGNATI A CHATGPT

### Blocco 1 — procedure di verifica e ripristino

- [x] Guida passo-passo per controllare un backup, ripristinare MyCinema, ripristinare un singolo profilo e tornare alla versione precedente: `docs/PROCEDURE_BACKUP_RIPRISTINO.md` (commit `2a01282`).
- [x] Avvio della versione successiva: `core/versione.py` impostato a `1.7.14` e `NOVITA.md` svuotato per raccogliere solo le novità della nuova versione.

### Blocco 2 — prove aggiuntive sul backup ✅ COMPLETATO

- [x] Database grandi (centinaia di MB).
- [x] Database in WAL con scritture continue durante la copia.
- [x] Scadenza mentre è in corso `VACUUM INTO`.
- [x] Nessuna modifica al comportamento runtime del backup; prove e diagnosi approvate da Claude.

### Blocco 3 — audit sicurezza web app telefono ✅ COMPLETATO

- [x] Audit di PIN, sessioni, elenco `DAL_TELEFONO`, origine delle richieste e token.
- [x] Rebase e integrazione di profili e web app telefono approvati da Claude.
- [x] Correzioni aggiuntive di sicurezza e ripulitura delle risposte remote approvate da Claude (revisione `6a693d8`).
- [x] CI verde sulla base integrata `b7366a3`: suite completa, installer, avviatore, Jellyfin e audit dati.

### Blocchi 4–7 — 1.7.14 ✅ CHIUSI DOPO REVISIONE CLAUDE
- [x] Blocco 4: documentazione e novità 1.7.14.
- [x] Blocco 5: PIN con due errori concessi, blocco progressivo dal terzo, contatori dimenticati dopo 24 ore senza errori, archivio limitato e file corrotto messo da parte.
- [x] Blocco 6: sanitizzazione ricorsiva; esclusione degli URL dalla pulizia; percorsi completi sostituiti con segnaposto reversibili solo nel processo PC.
- [x] La prima prova delle pagine remote testava soltanto il dispatcher: Claude l'ha sostituita con `prove/foto_web.py`, che esercita 24 pagine reali come dal telefono e verifica che i valori trappola restino visibili sul PC.
- [x] Blocco 7: guida aggiornata ai nomi reali della grafica e backup aggiuntivo prima del ripristino del profilo Collaudo.
- [x] Claude ha corretto e revisionato i blocchi nel commit `e5699e4`.
- [x] `prove.yml` esegue automaticamente tutti i `prove_*.py` con unittest (31 moduli).
- [x] Suite completa Windows, installer, avviatore, Jellyfin e audit dati verdi sulla release 1.7.14.

**Lezione per le prove:** verificare sempre che il caso positivo sia presente prima di controllarne l'assenza; una prova deve fallire se la funzione è rotta.

**Collaudo reale:** la guida è pronta, ma non è ancora documentato un esito reale completo su PC e smartphone.

### Già completato nella 1.7.13

- [x] Stato esplicito del backup (riuscito, parziale, fallito o interrotto) visibile anche nella nuova grafica, con ultimo errore: commit approvato `748cad2`.

File da non modificare senza avvisare prima:
`MyCinema.py`, `ui/pagine_media.py`, `core/coordinatore.py`, `core/attivita.py`,
`core/aggiornamenti.py`, `core/tmdb.py`, `core/media.py` e `ui_web/*`.
Per questi file attendere accordo esplicito dell'utente.

---

## 4. LAVORI DI CLAUDE

- [x] Revisione e correzione dei blocchi 4–7 (commit `e5699e4`).
- [x] Decisione di integrazione nell'hardening e preparazione/pubblicazione della 1.7.14.
- [x] Suite completa Windows, installer, avviatore, Jellyfin e audit dati: tutto verde sulla release `1dbe03c`.
- [x] Revisione del branch `chatgpt/1.8-pre` (Blocchi 8–10).
- [ ] Collaudo reale su PC e smartphone; l'utente gestisce i prompt UAC.
- [x] Decisione sulle proposte di hardening web del Blocco 10 (vedi `docs/PIANO_BETA.md`).

---

## 5. LAVORI CONDIVISI

### Rollback completo (programma e dati)

| Requisito | Stato |
|---|---|
| Backup completo prima di ogni beta | ✅ obbligatorio, l'installazione beta si blocca senza backup valido |
| Backup su volume fisicamente separato | ✅ controllato |
| Verifica integrità (JSON, `integrity_check`, SHA-256) | ✅ |
| Ritorno alla versione precedente | ✅ «Torna indietro» (1.7.9) |
| Ripristino dei dati pre-beta esplicito | ✅ codice e prove; ⏳ collaudo reale |
| Non cancellare dati validi creati durante la beta | ✅ esportazione prima del ritorno |
| Conservare le copie precedenti | ✅ rotazione, copie pre-beta fuori rotazione |
| Rollback end-to-end su Windows reale | ⏳ **da fare** (collaudo sul PC) |

### Profili

- [x] Separazione delle impostazioni personali, migrazione del profilo principale, backup e ripristino selettivo.
- [x] Integrazione in `hardening/stabilita-1.7.x` (revisione Claude, base `b7366a3`).
- [ ] Collaudo pratico su Windows: accesso, cambio profilo, impostazioni separate, ripristino selettivo e ntfy per profilo.

---

## 6. FASE 4 — ACCESSO MOBILE

- [x] Web app telefono integrata in `hardening/stabilita-1.7.x` (base `b7366a3`).
- [x] Accesso con PIN, sessioni, azioni consentite tramite elenco e risposte remote ripulite.
- [x] Audit di sicurezza e correzioni revisionati da Claude.
- [ ] Verifica reale da smartphone in Wi-Fi e Tailscale, compreso scollegamento dispositivo.

Già nella versione stabile: interfaccia responsive, «L'ho visto» dal telefono via ntfy, riepilogo
settimanale, Cinema in tasca (copia sul telefono).

---

## 7. MYCINEMA DOWNLOADER — RINVIATO DOPO LA BETA

**Decisione dell'utente (14/12):** il Downloader *non* entra nella prima beta, si sviluppa dopo.

- VibraVid **non verrà integrato**: usa fonti non autorizzate.
- Quando si riprende: solo fonti e URL scelti dall'utente, contenuti autorizzati, nessun download
  automatico da fonti non scelte, nessun aggiramento DRM; coda, avanzamento, organizzazione dei file e
  aggiornamento di Jellyfin (questi ultimi già esistono in Raccolta).

---

## 8. RUOLI E REGOLE DI COLLABORAZIONE

- **ChatGPT:** svolge lo sviluppo assegnato (funzioni, correzioni, prove e documenti), esclusivamente sul proprio branch e sui blocchi concordati. Non introduce funzioni o cambia priorità senza via libera di Claude; dubbi e proposte finiscono nel resoconto.
- **Claude:** responsabile dell'operazione; revisiona e corregge il lavoro di ChatGPT, decide cosa entra nell'hardening e prepara i rilasci. Scrive codice solo per correggere il lavoro di ChatGPT o per richieste dirette dell'utente.
- Quando Claude corregge ChatGPT, registra le correzioni nel resoconto di revisione. ChatGPT deve leggerle prima di continuare e applicare le lezioni apprese.

Regole operative:
1. Lavorare solo sul branch assegnato; mai modificare `main`, `sviluppo` o `rilascio/*` senza autorizzazione.
2. Prima di ogni push: fetch e rebase; non sovrascrivere il lavoro altrui.
3. Comunicare commit, file, prove realmente eseguite e problemi rimasti.
4. Nessuna operazione distruttiva sui dati reali senza autorizzazione.
5. Prove mirate durante lo sviluppo; suite completa e installer prima di ogni release, gestiti da Claude.
6. Nessun merge, tag o release da parte di ChatGPT.
7. Ogni versione va aggiornata in `core/versione.py` e `NOVITA.md` solo quando assegnato e approvato.

---

## 9. CRITERI PER LA PRIMA BETA (`1.8.0-beta.1`)

| Criterio | Stato attuale | Evidenza | Cosa manca |
|---|---|---|---|
| Problemi P0 risolti | ✅ Risolti per la 1.7.14 | Release `v1.7.14` su `1dbe03c`; suite e audit verdi | Claude conferma che non siano emersi nuovi P0 nel collaudo reale |
| Backup e rollback end-to-end | 🟡 Prove automatiche verdi; collaudo reale non documentato | Prove automatiche e `docs/COLLAUDO_PROFILI_TELEFONO.md`, sezioni 1, 4 e 9 | Eseguire backup, ripristino selettivo e ritorno versione su PC reale, annotando esito e preservazione degli altri profili/dati |
| Suite completa Windows | ✅ Verde sulla 1.7.14 | CI della release `1dbe03c` | Rieseguire sulla build candidata `1.8.0-beta.1` prima della pubblicazione |
| Installer e avviatore | ✅ Verificati sulla 1.7.14 | CI della release `1dbe03c` | Verifica completa sulla build beta candidata |
| Profili collaudati | ⏳ Non ancora dimostrati sul PC reale | Guida, sezioni 1–4; non contiene un verbale di esecuzione | Creare Collaudo, verificare preferenze separate, backup e ripristino del solo profilo |
| Parte mobile verificata | ⏳ Non ancora dimostrata su smartphone reale | Guida, sezioni 5–8; non contiene un verbale di esecuzione | Accesso Wi-Fi e Tailscale, PIN, pagine, revoca sessione e assenza di dati riservati |
| MyCinema Downloader | Rinviato dopo la beta | Decisione dell'utente riportata nella sezione 7 | Nessuna attività per la beta |
| Nessun problema noto di perdita/corruzione dati | ✅ Nessun problema noto nella base pubblicata | Prove automatiche, audit dati e suite Windows verdi su `1dbe03c` | Mantenere il controllo nel collaudo reale e nella suite pre-release |

**Percorso:** 1.7.14 pubblicata (`1dbe03c`) → collaudo reale PC e smartphone → revisione Claude e completamento dei criteri → build candidata `1.8.0-beta.1` → suite completa e installer → pubblicazione beta autorizzata → correzioni e beta successive.

**Lavoro di sviluppo:** Blocco 8 (protagonisti nelle miniserie) revisionato da Claude su `chatgpt/1.8-pre`, con le aggiunte richieste dall'utente (solo cast accreditato, niente spezzoni d'archivio, ruoli di voce). Blocco 10 deciso da Claude: vedi `docs/PIANO_BETA.md`.

---

## 10. ISTRUZIONI OPERATIVE PER CHATGPT

1. Lavorare esclusivamente su `chatgpt/1.8-pre`, creato da `hardening/stabilita-1.7.x` @ `1dbe03c`.
2. Non unire nulla all'hardening; non modificare `main`, `sviluppo` o `rilascio/*`; nessun tag o release.
3. `core/tmdb.py` è autorizzato soltanto per il Blocco 8. Prima di modificare `MyCinema.py`, `ui/pagine_media.py`, `core/coordinatore.py`, `core/attivita.py`, `core/aggiornamenti.py`, `core/media.py` o `ui_web/*`, avvisare l'utente e attendere autorizzazione esplicita.
4. Blocchi assegnati: 8 (codice e prove), 9 (documenti), 10 (solo resoconto/proposte, niente codice).
5. Prove mirate durante lo sviluppo; suite completa e release sono responsabilità di Claude.
6. Alla fine di ogni blocco: commit, file, prove realmente eseguite e problemi rimasti.

**Obiettivo comune: portare MyCinema 1.8.0 a una prima beta affidabile, senza compromettere i dati degli
utenti.**

---

## 11. ROADMAP AGGIORNATA (16/12/2026)

### 1.8.0-beta.2 — in collaudo
Player nel browser (PC e telefono, stile Netflix: schermo intero in orizzontale, comandi al centro, ⚙ con
audio/sottotitoli/«Guarda su TV», Salta sigla, Prossimo episodio, posizione inviata a Jellyfin), «Da recuperare»
cliccabile, generi in italiano, elenchi aggiornati dopo la pulizia, niente notifica «Telefono sincronizzato».

### 1.8.0-beta.3 — in lavorazione (ChatGPT, revisione di Claude)
- [x] Blocco 18 — Impostazioni riorganizzate in 7 sezioni (approvato, `chatgpt/impostazioni-3` @ `7394bf8`).
- [x] Blocco 19 — HTTPS con Tailscale e web app installabile (approvato, `chatgpt/https-tailscale` @ `65c3bdc`).
- [ ] Blocco 20 — Pagina dei generi cliccabili, con filtri (tipo, stato, sul PC/da scoprire, generi combinati, ordine).
- [ ] Player: qualità adattata alla rete, schermo intero su iPhone, documentazione (`docs/PLAYER.md`).
- [ ] Tema «MyCinema» per Jellyfin (CSS personalizzato, anche sulla TV Samsung) con pulsante per applicarlo/toglierlo.
- [ ] Invio diretto alla TV Samsung (DLNA), senza dipendere dall'app Jellyfin aperta — da valutare.
- [ ] Prova del «Torna indietro» (`prove_rollback`, ripiego dell'avviatore) instabile su Windows per l'ordine degli
      orari dei file: rendere il segno di ritorno successivo agli archivi esportati.
- [ ] Installer: messaggio «chiudi MyCinema dall'icona vicino all'orologio» quando una versione vecchia non si chiude da sola.

### Dopo la beta.3
- [ ] **Lingua inglese** in tutta l'app (web app, notifiche, installer) e **selettore della lingua** in Impostazioni →
      Generale (italiano/inglese, predefinita quella di Windows). Richiede di raccogliere tutti i testi in file di
      traduzione (`it`, `en`) e di usare la lingua scelta anche per TMDB e per i generi.
- [ ] Togliere la vecchia grafica (customtkinter) dopo aver portato nella web app le pagine che esistono solo lì.
- [ ] Alleggerire le dipendenze (OpenCV/numpy → ffprobe/ffmpeg) e dividere i file più grandi.
- [ ] Prove mancanti per `sottotitoli`, `cornice_web`, `versione`; più prove per `migrazione` e `coordinatore`.
- [ ] Sottotitoli italiani da OpenSubtitles direttamente dal player; gestione dello spazio (duplicati); notifiche
      delle nuove uscite; statistiche mensili e annuali; web app sulla TV come catalogo e telecomando.
- [ ] **1.8.0 stabile.**
- [ ] MyCinema Downloader, solo da fonti scelte e autorizzate dall'utente.
