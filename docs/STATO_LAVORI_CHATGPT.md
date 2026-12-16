# Stato lavori ChatGPT — MyCinema

Ultimo aggiornamento: 2026-12-16

## Sessione e branch
- Branch di lavoro: `chatgpt/blocco-24`.
- Ultimo commit verificato prima di questo aggiornamento: `3f38c2c056681577726446af5f6c94f367832da6` — «Estende le prove alle finestre di ripristino».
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
- [x] Ultima esecuzione CI osservata: controllo cataloghi di traduzione superato e invocazione diretta delle prove lingua superata.

## Da completare — punto per punto
1. [ ] Attendere la conclusione della CI del commit `3f38c2c` e correggere eventuali errori effettivi senza modificare i workflow.
2. [ ] Continuare l'audit completo di tutte le schermate, testi e messaggi visibili per trovare stringhe rimaste solo in italiano o solo in inglese (web/JS/HTML, Service Worker, notifiche, server e installer).
3. [ ] Per ogni gruppo di stringhe corretto, aggiungere o aggiornare prove mirate e mantenere identiche le chiavi e i segnaposto nei due cataloghi.
4. [ ] Verificare che il selettore lingua si applichi subito e in modo coerente a PC, browser e PWA; verificare anche la scelta «Come Windows».
5. [ ] Verificare TMDB con il parametro lingua e la resa bilingue dei generi, inclusa la ricerca/filtraggio italiano e inglese.
6. [ ] Eseguire `prove/controlla_traduzioni.py` e l'audit `prove/foto_web.py` in entrambe le lingue; entrambi devono risultare verdi.
7. [ ] Ottenere una CI verde sul branch per il Blocco 24 prima di passare al Blocco 25.

## Ultima CI nota
- Workflow: **Prove MyCinema**, run [49773149565](https://github.com/xeenz99/MyCinema/actions/runs/49773149565), commit `3f38c2c`.
- Stato al controllo: **in corso**.
- Passi già completati con esito positivo: setup, installazione dipendenze, controllo cataloghi di traduzione, invocazione diretta delle prove lingua.
- Passo in esecuzione: suite unitaria completa; successive verifiche tecniche e audit grafico ancora in attesa.
- Non dichiarare la CI verde finché la run non termina con `success`.

## Vincoli operativi
- Lavorare solo su `chatgpt/blocco-24` finché non diversamente richiesto.
- Non modificare `main`, `sviluppo`, `rilascio`; non integrare in hardening, non creare tag o release, non fare force-push.
- Non modificare `core/versione.py`, `NOVITA.md` o i workflow.
- Nessun PIN o chiave nel codice.
- Un commit per ogni modifica reale; verificare sempre la CI.
- A fine sessione aggiornare questo file. Al messaggio «CONTINUA», rileggerlo e ripartire dal prossimo punto non completato.
- Ordine successivo stabilito dal responsabile: dopo il Blocco 24, integrare l'hardening nel branch di lavoro; quindi Blocchi 32 e 33 (unici autorizzati a modificare `android/`), poi Blocchi 25–31 nell'ordine concordato e infine Blocco 34. Nessuna integrazione o pubblicazione finale senza revisione di Claude.
