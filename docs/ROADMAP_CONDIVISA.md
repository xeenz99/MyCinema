# MYCINEMA — ROADMAP CONDIVISA CHATGPT + CLAUDE

**Aggiornata:** 15/12/2026
**Repository:** xeenz99/MyCinema
**Branch di lavoro:** `hardening/stabilita-1.7.x`
**Riferimento approvato 1.7.13:** commit `748cad2` (suite Windows e installer superati); sviluppo successivo: `1.7.14`.
**Branch beta (non ancora integrato):** `claude/profili` (3 commit propri, 33 indietro rispetto a hardening)
**Obiettivo finale:** MyCinema 1.8.0 e prima beta (`1.8.0-beta.1`)

> Sostituisce la roadmap del 14/12/2026. Le percentuali sono stimate dal codice e dalle prove realmente
> eseguite (suite Windows e installer su GitHub Actions), non dalla documentazione.

---

## 1. STATO GENERALE

| Fase | Avanzamento | Stato |
|---|---:|---|
| 1. Stabilità e protezione dati | 97% | 🟢 Quasi completa |
| 2. Profili e gestione dati | 90% | 🟡 Integrazione nel ramo principale e collaudo |
| 3. Affidabilità, manutenzione e lavori automatici | 97% | 🟢 Quasi completa |
| 4. Funzioni avanzate e accesso mobile | 85% | 🟡 Web app telefono da completare |
| 5. Aggiornamenti, rollback e beta | 75% | 🟡 Collaudo reale e beta da preparare |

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

### Blocco 2 — prove aggiuntive sul backup (prossimo)

- [ ] Database grandi (centinaia di MB).
- [ ] Database in WAL con scritture continue durante la copia.
- [ ] Scadenza mentre è in corso `VACUUM INTO`.
- Solo prove e diagnosi: non cambiare il comportamento del backup senza avvisare prima l'utente.

### Blocco 3 — audit sicurezza web app telefono (in attesa)

- [ ] Attendere che Claude esegua il rebase di `claude/profili` su `hardening/stabilita-1.7.x` e confermi che è pronto.
- [ ] Poi verificare PIN, sessioni, elenco `DAL_TELEFONO`, origine delle richieste e token.
- Non iniziare l'audit prima del via libera di Claude.

### Già completato nella 1.7.13

- [x] Stato esplicito del backup (riuscito, parziale, fallito o interrotto) visibile anche nella nuova grafica, con ultimo errore: commit approvato `748cad2`.

File da non modificare senza avvisare prima:
`MyCinema.py`, `ui/pagine_media.py`, `core/coordinatore.py`, `core/attivita.py`,
`core/aggiornamenti.py`, `core/tmdb.py`, `core/media.py` e `ui_web/*`.
Per questi file attendere accordo esplicito dell'utente.

---

## 4. LAVORI DI CLAUDE (PROSSIMI)

1. **Pubblicazione 1.7.13** (manca solo il tag dell'utente), poi controllo sul PC che il backup automatico
   finisca davvero.
2. **Rebase di `claude/profili` su `hardening/stabilita-1.7.x`** (33 commit di distanza): profili nella
   grafica nuova, impostazioni personali per profilo (ntfy, «Da recuperare»), web app telefono.
3. **Web app telefono**: correggere la prova di sicurezza che fallisce, completare le pagine, verificare
   l'accesso dalla rete locale con PIN.
4. **Collaudo reale sul PC** (autorizzato dall'utente): prima un backup su E:, poi conferma dell'utente,
   installazione della beta, rollback e ripristino. I prompt UAC li gestisce l'utente.
5. **Lavori automatici**: monitorare i registri dopo la 1.7.13 (backup, scansioni di Jellyfin, pulizia).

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

- [x] Separazione delle impostazioni personali, migrazione del profilo principale, backup e ripristino
      selettivo (con le prove).
- [ ] Integrazione nel ramo principale (rebase di `claude/profili`).
- [ ] Collaudo pratico su Windows: accesso, cambio profilo, migrazione, ripristino selettivo, notifiche
      ntfy per profilo.

---

## 6. FASE 4 — ACCESSO MOBILE

- [x] Web app telefono avviata su `claude/profili` (accesso con PIN, azioni permesse solo da elenco).
- [ ] Rebase sulla versione attuale.
- [ ] Prova di sicurezza che fallisce da correggere.
- [ ] Audit di sicurezza (ChatGPT).
- [ ] Verifica reale da smartphone in rete locale.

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
| Suite completa Windows superata | ✅ (ultima: 15/12, commit `748cad2`) |
| Installer e avviatore verificati | ✅ in CI, compreso l'aggiornamento da 1.7.3 |
| Profili collaudati | ⏳ |
| Parte mobile verificata | ⏳ |
| ~~MyCinema Downloader integrato~~ | rinviato dopo la beta (decisione dell'utente) |
| Nessun problema noto di perdita o corruzione dati | ✅ ad oggi (il backup bloccato non perdeva dati: restava in una cartella temporanea) |

**Percorso proposto:** 1.7.13 → rebase e integrazione di profili e web app telefono → collaudo reale sul
PC dell'utente → `1.8.0-beta.1` → correzioni → `1.8.0-beta.2` → `1.8.0`.

---

## 10. COSA CHIEDO A CHATGPT ORA

1. Usare il branch `hardening/stabilita-1.7.x`; riferimento 1.7.13 approvato: `748cad2`.
2. Procedere in ordine: guida completata, poi prove aggiuntive sul backup; audit telefono solo dopo il rebase di Claude.
3. Non modificare i file elencati al §3 senza avvisare.
4. Per la sicurezza della web app telefono aspettare il rebase di `claude/profili` (lo segnalerà Claude).
5. Alla fine di ogni blocco: breve riepilogo con modifiche, commit, prove e problemi rimasti.

**Obiettivo comune: portare MyCinema 1.8.0 a una prima beta affidabile, senza compromettere i dati degli
utenti.**
