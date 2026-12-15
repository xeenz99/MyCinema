# MYCINEMA — ROADMAP CONDIVISA CHATGPT + CLAUDE

**Aggiornata:** 15/12/2026
**Repository:** xeenz99/MyCinema
**Branch di lavoro:** `chatgpt/1.7.14` (base approvata `hardening/stabilita-1.7.x` @ `b7366a3`).
**Riferimento 1.7.14:** in preparazione; nessuna release o tag creati.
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
| **1.7.14** | **In sviluppo** |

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

### Blocco 4 — documentazione 1.7.14 ✅ COMPLETATO
- [x] Roadmap aggiornata e novità 1.7.14 preparate: commit `5e97ebc`.

### Blocco 5 — PIN più robusto 🟡 IMPLEMENTATO, PROVE DA ESEGUIRE
- [x] Tentativi separati per IP, con identificatore SHA-256 (l'IP non è salvato in chiaro).
- [x] Attese progressive di 1, 2, 5 e 15 minuti.
- [x] Stato persistente su file JSON con scrittura atomica; lettura/scrittura non disponibile = accesso negato.
- [x] Prova automatica aggiunta per IP indipendenti, progressione, riavvio simulato e reset con PIN corretto.
- [ ] Esecuzione della prova e revisione su Windows da parte di Claude.

### Blocco 6 — non esposizione dei dati 🟡 IMPLEMENTATO, PROVE DA ESEGUIRE
- [x] La sanitizzazione rimuove percorsi locali e chiavi URL da tutte le stringhe remote, non soltanto dai campi `errore`.
- [x] Prova aggiunta per verificare tutte le route `p_*` attraverso il dispatcher con risposte finte e chiavi/percorsi trappola.
- [ ] Invocazione individuale dei corpi reali delle pagine: non ancora eseguita, perché richiede fixture isolate per le rispettive dipendenze; nessuna pagina viene dichiarata verificata nel proprio corpo.
- [ ] Esecuzione delle prove e revisione su Windows da parte di Claude.

### Blocco 7 — guida al collaudo reale ✅ DOCUMENTAZIONE COMPLETATA
- [x] Creata `docs/COLLAUDO_PROFILI_TELEFONO.md` con prove PC, smartphone, Wi-Fi, Tailscale, ripristino selettivo e ritorno versione.

**Nota:** i test dei blocchi 5 e 6 sono stati scritti ma non eseguiti in questo ambiente; non sono dichiarati superati.

### Già completato nella 1.7.13

- [x] Stato esplicito del backup (riuscito, parziale, fallito o interrotto) visibile anche nella nuova grafica, con ultimo errore: commit approvato `748cad2`.

File da non modificare senza avvisare prima:
`MyCinema.py`, `ui/pagine_media.py`, `core/coordinatore.py`, `core/attivita.py`,
`core/aggiornamenti.py`, `core/tmdb.py`, `core/media.py` e `ui_web/*`.
Per questi file attendere accordo esplicito dell'utente.

---

## 4. LAVORI DI CLAUDE

- [x] Rebase e integrazione di profili e web app telefono in `hardening/stabilita-1.7.x`.
- [x] Revisione sicurezza aggiuntiva (commit `6a693d8`); CI verde sulla base `b7366a3`.
- [ ] Revisione dei blocchi 4–7 sul branch `chatgpt/1.7.14`.
- [ ] Suite completa e controlli di rilascio, a cura di Claude prima della 1.7.14.
- [ ] Collaudo reale sul PC e sul telefono; i prompt UAC li gestisce l'utente.
- [ ] Monitoraggio dei registri: backup, scansioni Jellyfin e pulizia.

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

## 8. REGOLE DI COLLABORAZIONE (invariate, più due)

1. Lavorare solo sul branch concordato; mai `main` o `sviluppo`.
2. Prima di modificare un file, verificare che l'altro non ci stia lavorando.
3. Non sovrascrivere modifiche altrui: fetch e rebase prima di ogni push.
4. Comunicare sempre file modificati, commit, prove e risultati.
5. Nessuna operazione distruttiva sui dati reali senza autorizzazione.
6. Prove mirate durante lo sviluppo; suite completa e installer **solo** prima di ogni rilascio.
7. Le release le crea l'utente dal sito GitHub: tag `vX.Y.Z` (con la «v»), target
   `hardening/stabilita-1.7.x`. Gli assistenti non possono creare tag.
8. **Nuova:** ogni versione va in `core/versione.py` e `NOVITA.md` (che contiene solo le novità della
   versione in uscita).
9. **Nuova:** prima di pubblicare, chiedere all'utente se vuole aggiungere altro.

---

## 9. CRITERI PER LA PRIMA BETA (`1.8.0-beta.1`)

| Criterio | Stato |
|---|---|
| Problemi P0 risolti | ✅ |
| Backup e rollback verificati end-to-end | 🟡 prove automatiche ok, manca il collaudo reale |
| Suite completa Windows superata | ✅ CI verde sulla base integrata `b7366a3` |
| Installer e avviatore verificati | ✅ CI verde su `b7366a3` |
| Profili collaudati | ⏳ in attesa del collaudo reale |
| Parte mobile verificata | ⏳ in attesa del collaudo reale |
| ~~MyCinema Downloader integrato~~ | rinviato dopo la beta (decisione dell'utente) |
| Nessun problema noto di perdita o corruzione dati | ✅ ad oggi (il backup bloccato non perdeva dati: restava in una cartella temporanea) |

**Percorso proposto:** base integrata `b7366a3` → 1.7.14 (PIN più robusto, prova automatica di non esposizione e collaudo documentato) → collaudo reale sul PC e sul telefono → `1.8.0-beta.1` → correzioni → `1.8.0-beta.2` → `1.8.0`.

---

## 10. ISTRUZIONI OPERATIVE PER CHATGPT

1. Lavorare esclusivamente su `chatgpt/1.7.14`, creato da `hardening/stabilita-1.7.x` @ `b7366a3`.
2. Non unire nulla all'hardening; non toccare `main` o `sviluppo`; nessun tag o release.
3. Prima di modificare `MyCinema.py`, `ui/pagine_media.py`, `core/coordinatore.py`, `core/attivita.py`, `core/aggiornamenti.py`, `core/tmdb.py`, `core/media.py` o `ui_web/*`, avvisare l'utente e attendere autorizzazione esplicita.
4. Blocchi 4–7 nell'ordine concordato: roadmap e novità; PIN più robusto; prova automatica di non esposizione; guida al collaudo reale.
5. Prove mirate durante lo sviluppo; suite completa solo a cura di Claude prima del rilascio.
6. Alla fine di ogni blocco: commit, file, prove effettivamente eseguite e problemi rimasti.

**Obiettivo comune: portare MyCinema 1.8.0 a una prima beta affidabile, senza compromettere i dati degli
utenti.**
