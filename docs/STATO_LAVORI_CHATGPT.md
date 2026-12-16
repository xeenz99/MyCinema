# Stato lavori ChatGPT — MyCinema

Ultimo aggiornamento: 2026-12-16

## Sessione e branch
- Branch di lavoro: `chatgpt/blocco-24`.
- Ultimo commit sul branch prima di questo aggiornamento: `4f09453119b57b11ff33fa8190d6972e1b8f9c77` — allinea lo stato CI.
- Ultimo commit di codice: `ee547f00804769a13ab2470dae86bcdb6c8b3bcd` — rende stabile la prova delle copie simultanee in CI. Il file di stato è stato creato nel commit `e88cfe68`.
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
- [x] Corretto in `ui_web/sw.js` il ramo italiano, che mostrava per errore i pulsanti inglesi «Wake up PC / Try again / Change address»; aggiunta prova automatica corretta in `prove/prove_lingua.py`.
- [x] Corretto un errore di sintassi nel template HTML di `P.anteprima` in `ui_web/pagine.js`, che impediva il caricamento dello script e quindi la resa della pagina Impostazioni nell'audit grafico.
- [x] Corretto il messaggio vuoto dell'anteprima, che usava apici singoli e mostrava il codice `${t(...)}` invece della traduzione; aggiunta asserzione di regressione.
- [x] Aumentata a 10 secondi la durata del processo vincitore nella prova `prove_istanza_unica.py`: la suite CI aveva rilevato una fluttuazione perché il processo proprietario della porta terminava prima che tutti i processi concorrenti fossero partiti.

## Da completare — punto per punto
1. [ ] Verificare l'esito finale della run `49775056364` quando il lavoro successivo avrà accumulato almeno 5 minuti; non sospendere il lavoro per attendere la CI.
2. [x] Confermato: il passaggio 24 «Nuova grafica (schermate con Edge)» della run `49775056364` è verde; prosegue il passaggio 25 «Giro delle pagine con screenshot».
3. [ ] Continuare l'audit completo di tutte le schermate, testi e messaggi visibili per trovare stringhe rimaste solo in italiano o solo in inglese (web/JS/HTML, Service Worker, notifiche, server e installer).
4. [ ] Per ogni gruppo di stringhe corretto, aggiungere o aggiornare prove mirate e mantenere identiche le chiavi e i segnaposto nei due cataloghi.
5. [ ] Verificare che il selettore lingua si applichi subito e in modo coerente a PC, browser e PWA; verificare anche la scelta «Come Windows».
6. [ ] Verificare TMDB con il parametro lingua e la resa bilingue dei generi, inclusa la ricerca/filtraggio italiano e inglese.
7. [ ] Eseguire `prove/controlla_traduzioni.py` e l'audit `prove/foto_web.py` in entrambe le lingue; entrambi devono risultare verdi.
8. [ ] Ottenere una CI verde sul branch per il Blocco 24 prima di passare al Blocco 25.

## Ultima CI nota
- Run [49774677705](https://github.com/xeenz99/MyCinema/actions/runs/49774677705), commit `ad764fa`: **fallita** nella suite unitaria per la prova concorrente `test_quattro_copie_insieme_ne_resta_una` (un processo vincitore terminava dopo 3 secondi su runner CI lento); aumentata la durata a 10 secondi nel commit `ee547f0`.
- Run [49774949545](https://github.com/xeenz99/MyCinema/actions/runs/49774949545), commit `8e16d94`: **in corso** al controllo; le prove lingua dirette erano verdi, la suite unitaria e le prove generali erano in esecuzione.
- Run [49775056364](https://github.com/xeenz99/MyCinema/actions/runs/49775056364), commit `ee547f0`: suite unitaria e passaggi 9–24 **verdi**, incluso l'audit grafico Edge; al controllo il passaggio 25 «Giro delle pagine con screenshot» era ancora in corso.
- Il commit documentale `e9d8901` non ha generato una nuova run CI.
- Run precedenti hanno mostrato i difetti della pagina Impostazioni e del test Service Worker; le correzioni sono incluse nel branch attuale.
- Non dichiarare la CI verde finché una run riferita all'ultimo commit non termina con `success`.

## Vincoli operativi
- Lavorare solo su `chatgpt/blocco-24` finché non diversamente richiesto.
- Non modificare `main`, `sviluppo`, `rilascio`; non integrare in hardening, non creare tag o release, non fare force-push.
- Non modificare `core/versione.py`, `NOVITA.md` o i workflow.
- Nessun PIN o chiave nel codice.
- Un commit per ogni modifica reale; non attendere la CI dopo un push: passare immediatamente al passo successivo del piano.
- Controllare l'esito della CI precedente solo dopo almeno 5 minuti di lavoro successivo (ad esempio all'inizio del passo seguente o dopo il commit seguente).
- Se la CI è ancora in corso e sono trascorsi meno di 20 minuti dal push, proseguire senza attenderla; ricontrollare al passo successivo.
- Se una run è ancora in corso o in coda dopo oltre 25 minuti dal push, annotare «CI bloccata» in questo documento e proseguire.
- Se una prova è rossa, leggere il log, correggere con un commit dedicato e riprendere esattamente dal punto interrotto.
- Se la CI è verde, annotarlo qui e proseguire. Se l'esito non è leggibile, annotare «da verificare» e proseguire; Claude controlla la CI ogni 20 minuti.
- Non chiedere conferma o permesso per continuare; fermarsi solo al rapporto finale dopo il Blocco 34 o su esplicita richiesta dell'utente.
- In caso di interruzione, al messaggio «continua» rileggere questo documento e riprendere dal punto esatto indicato.
- A fine sessione aggiornare questo file. Al messaggio «CONTINUA», rileggerlo e ripartire dal prossimo punto non completato.
- Ordine successivo stabilito dal responsabile: dopo il Blocco 24, integrare l'hardening nel branch di lavoro; quindi Blocchi 32 e 33 (unici autorizzati a modificare `android/`), poi Blocchi 25–31 nell'ordine concordato e infine Blocco 34. Nessuna integrazione o pubblicazione finale senza revisione di Claude.


## Regola permanente — revisione esterna dei blocchi

- Ogni blocco viene revisionato da un revisore separato. Il suo esito è registrato in `docs/revisioni/blocco-NN.md` sul ramo `revisione/blocco-NN`.
- Quando un blocco è completato, annotare nel registro **«pronto per revisione»** e passare immediatamente al blocco successivo, senza attendere la revisione.
- Quando l'utente scrive **«applica la revisione del blocco NN»**, leggere `docs/revisioni/blocco-NN.md` dal ramo `revisione/blocco-NN`; correggere sul ramo `chatgpt/blocco-NN` tutti e soli i punti classificati **PROBLEMI**, con commit dedicati; non correggere i **DUBBI**, che restano a Claude.
- Per le correzioni di revisione, attendere che le prove siano verdi prima di segnare le correzioni come completate; aggiornare il registro con l'esito e le correzioni applicate, quindi riprendere dal punto in cui il lavoro era stato interrotto.
- Una beta può includere esclusivamente blocchi con esito **APPROVATO**, oppure **DA CORREGGERE** con tutte le correzioni applicate e le relative prove verdi. Non includere mai blocchi **DA BLOCCARE**.
- Questa procedura si applica insieme alla regola di avanzamento senza attesa CI per il normale sviluppo. L'attesa delle prove verdi è richiesta specificamente dopo aver applicato una revisione.
