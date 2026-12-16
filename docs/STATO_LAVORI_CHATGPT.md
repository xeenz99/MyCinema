# Stato lavori ChatGPT — MyCinema

Ultimo aggiornamento: 2026-12-16

## Sessione e branch
- Branch di lavoro: `chatgpt/blocco-24`.
- Ultimo commit di sviluppo: `a869833178e456153c1baba04a4fb48635406d0c` — aggiunge una prova per le etichette offline bilingui. Il file di stato era stato creato nel commit `e88cfe68`.
- Branch hardening remoto verificato: `hardening/stabilita-1.7.x` @ `fc9061a6d631892d76b79224eac1a923fe000b00`. Non ancora integrato: l'integrazione è prevista solo dopo il completamento del Blocco 24.
- Questo documento è stato creato perché non era presente nel branch.

## Blocco in corso
**Blocco 24 — localizzazione completa in inglese.** Non iniziare il Blocco 25 prima che il Blocco 24 sia completato e la CI sia verde.

## Completato (verificato nel lavoro precedente e nei commit presenti sul branch)
- [x] Selettore lingua Italiano / English / Come Windows e gestione della lingua attiva in `core/lingua.py`.
- [x] Cataloghi `lingue/it.json` e `lingue/en.json`, con controllo di coerenza delle chiavi e dei segnaposto.
- [x] Traduzioni per menu, pagine web, impostazioni, sezione telefono, notifiche e messaggi server; lavoro esteso anche alle finestre di aggiornamento, backup, ripristino e rollback.
- [x] Localizzazione del Service Worker e gestione della lingua nella PWA.
- [x] Adeguamenti di TMDB e dei generi bilingui già eseguiti nei commit precedenti.
- [x] Script `prove/controlla_traduzioni.py` e prove automatiche della lingua presenti.
- [x] Audit fotografico web bilingue già verificato verde nelle run precedenti (#835/#836, secondo il resoconto di sessione).
- [x] Corretto in `ui_web/sw.js` il ramo italiano, che mostrava per errore i pulsanti inglesi «Wake up PC / Try again / Change address»; aggiunta prova automatica in `prove/prove_lingua.py`.

## Da completare — punto per punto
1. [ ] Verificare la CI dei commit `d1bb1f4` e `a869833` (la prima run è in corso e la seconda è in coda); correggere eventuali errori effettivi senza modificare i workflow.
2. [ ] Risolvere il blocco dell'audit fotografico bilingue: la run `49773149565` ha rilevato che, nella pagina Impostazioni in italiano, non vengono trovati nel DOM `Impostazioni`, `Generale`, `Cerca un'impostazione`, `Cartella dei film e delle serie`, `Avvia con Windows`, `Pulizia automatica`, `Nel Cestino`, `Riepilogo della domenica sera` e `MyCinema sul telefono`. Individuare la causa prima di cambiare l'audit.
3. [ ] Continuare l'audit completo di tutte le schermate, testi e messaggi visibili per trovare stringhe rimaste solo in italiano o solo in inglese (web/JS/HTML, Service Worker, notifiche, server e installer).
4. [ ] Per ogni gruppo di stringhe corretto, aggiungere o aggiornare prove mirate e mantenere identiche le chiavi e i segnaposto nei due cataloghi.
5. [ ] Verificare che il selettore lingua si applichi subito e in modo coerente a PC, browser e PWA; verificare anche la scelta «Come Windows».
6. [ ] Verificare TMDB con il parametro lingua e la resa bilingue dei generi, inclusa la ricerca/filtraggio italiano e inglese.
7. [ ] Eseguire `prove/controlla_traduzioni.py` e l'audit `prove/foto_web.py` in entrambe le lingue; entrambi devono risultare verdi.
8. [ ] Ottenere una CI verde sul branch per il Blocco 24 prima di passare al Blocco 25.

## Ultima CI nota
- Run [49773149565](https://github.com/xeenz99/MyCinema/actions/runs/49773149565), commit `3f38c2c`: **fallita** nella fase «Nuova grafica (schermate con Edge)» per l'audit italiano della pagina Impostazioni (elenco sopra); le prove precedenti erano passate.
- Run [49773536175](https://github.com/xeenz99/MyCinema/actions/runs/49773536175), commit `d1bb1f4`: **in corso** al controllo.
- Run [49773545818](https://github.com/xeenz99/MyCinema/actions/runs/49773545818), commit `a869833`: **in coda** al controllo.
- Non dichiarare la CI verde finché una run riferita all'ultimo commit non termina con `success`.

## Vincoli operativi
- Lavorare solo su `chatgpt/blocco-24` finché non diversamente richiesto.
- Non modificare `main`, `sviluppo`, `rilascio`; non integrare in hardening, non creare tag o release, non fare force-push.
- Non modificare `core/versione.py`, `NOVITA.md` o i workflow.
- Nessun PIN o chiave nel codice.
- Un commit per ogni modifica reale; verificare sempre la CI.
- A fine sessione aggiornare questo file. Al messaggio «CONTINUA», rileggerlo e ripartire dal prossimo punto non completato.
- Ordine successivo stabilito dal responsabile: dopo il Blocco 24, integrare l'hardening nel branch di lavoro; quindi Blocchi 32 e 33 (unici autorizzati a modificare `android/`), poi Blocchi 25–31 nell'ordine concordato e infine Blocco 34. Nessuna integrazione o pubblicazione finale senza revisione di Claude.
