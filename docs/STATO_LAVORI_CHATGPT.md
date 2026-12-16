# Stato lavori ChatGPT — MyCinema

Ultimo aggiornamento: 2026-12-16

## Sessione e branch
- Branch di lavoro: `chatgpt/blocco-24`.
- Ultimo commit di sviluppo: `30baf0c8dae0ba1fc580722db93b88baf23195e0` — completa la mappa dei messaggi server che mancava in un aggiornamento precedente.
- Ultimo commit di codice precedente: `ee547f00804769a13ab2470dae86bcdb6c8b3bcd` — rende stabile la prova delle copie simultanee in CI. Il file di stato è stato creato nel commit `e88cfe68`.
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


- [x] Corretta la scheda «non più sul PC» nella griglia mobile: il testo .ex-nota non crea più un elemento inline-block che può essere segnalato fuori dal viewport.
- [x] Localizzata la schermata di accesso remoto del telefono: istruzioni, pulsante, PIN, messaggi di errore e attesa dopo troppi tentativi leggono il catalogo lingua attivo.
- [x] Aggiunte le dieci chiavi login.* in entrambi i cataloghi e una prova dedicata in prove/prove_lingua.py.
- [x] Corretto il test della schermata accesso: le due chiavi di attesa sono selezionate dinamicamente, quindi la prova ora ne verifica la presenza senza pretendere chiamate letterali t(...).

- [x] Corretta la prova `prove_accessibilita_web.py` che verificava ancora la vecchia regola CSS `inline-block`/ellipsis, mentre il CSS era stato aggiornato a `display: inline`; il fallimento CI era quindi un'asserzione obsoleta, non un nuovo difetto visivo. Commit `bcad84d`.
- [x] Localizzate le etichette accessibili statiche della web app (menu, logo e chiusura modale), con chiave `menu.menu` e prova dedicata.
- [x] Avviata la localizzazione completa del player web: comandi, audio/sottotitoli, PiP, rotazione, schermo intero, salto sigla/riassunto, prossimo episodio e messaggi d'errore; aggiunte 42 chiavi `player.*` identiche nei due cataloghi e prova dedicata. Commit `51b72d6`.
- [x] Convertito il template HTML del player in template literal per rendere effettive le interpolazioni delle traduzioni (evita di mostrare letteralmente `${tr(...)}`). Commit `f3fd97a`.
- [x] Localizzata la pagina Attività: intestazione, origine dei lavori, stato senza attività recente e messaggi del controllo disco; corretta anche una stringa in apici singoli che impediva l'interpolazione di `activity.disk_prompt`. Aggiunta prova dedicata. Commit `782eac2`.
- [x] Corretti quattro template della schermata TV/Streaming che contenevano `${t(...)}` dentro stringhe tra apici singoli: risorse PC, spazio libreria, file più grandi e prompt analisi spazio. Ora le traduzioni vengono interpolate; aggiunta prova di regressione. Commit `c58c518`.
- [x] Localizzata la schermata «Ora» di TV/Streaming: risorse PC e rete, spazio libreria, diagnostica server, rete/dispositivi, storico errori, riproduzione e dispositivi collegati. Aggiunte 37 chiavi nei due cataloghi e prova dedicata. Commit `6cfd976`.
- [x] Localizzata la finestra di precisione sigle/prossimo episodio (titolo, descrizione, pulsanti, stagione, sigle e titoli di coda), con prova dedicata e 8 chiavi bilingui. Commit `c00d371`.
- [x] Corretta la sintassi dei template introdotti nei due passaggi precedenti: rimosse le barre inverse residue prima dei backtick e delle interpolazioni, che rendevano il codice JavaScript non valido. Commit `c488951`.
- [x] Localizzati sul backend i titoli, gli stati, i pulsanti, le opzioni e le descrizioni delle schede «Configurazione», «Comodità» e «Fuori casa», mantenendo intatti i valori usati come identificatori di navigazione; aggiunte 108 chiavi bilingui complessive e prove dedicate. Commit `2d85460`, `4531b38`, `2329df5`.
- [x] Localizzato il pulsante «Dettagli» e tradotti gli stati aggiuntivi della procedura streaming. Commit `2246b32`.
- [x] Localizzate altre etichette della web app: stagioni e progress bar, pulsanti film, ricerca per genere/persona, schede di cast, messaggi TMDB, controllo tracce, aggiornamento e finestra rollback; aggiornati i cataloghi IT/EN e aggiunte prove di regressione. Commit `7afc53c`, `7be91e4`, `2479ab0`, `b2f7ccc`, `8ca596a`, `4a1e677`, `e75c300`.
- [x] Aggiornate le prove di accessibilità che verificavano le vecchie stringhe italiane letterali: progress bar, nome dei caroselli, cast, salvataggio stato episodi, calendario e link della lista «Da recuperare». Commit `c347f33`, `15a5aa3`, `f6009be`.
- [x] Localizzati i testi della diagnostica server (Jellyfin, rete, interfacce di ascolto, firewall, profilo rete, Tailscale e accelerazione video) e il riepilogo rete/dispositivi; aggiunte 84 chiavi IT/EN e prove dedicate. Commit `72bf7dc`, `3f29cda`.
- [x] Aggiunto un traduttore mirato per messaggi applicativi noti nelle risposte GET/POST del server (errori, messaggi, stati e testi), senza tradurre i nomi dei film/serie; aggiunte 18 chiavi e prove dedicate. Commit `247ba29`, `aa8b901`, `439e010`, `30baf0c`.
- [x] Completata la mappa delle 18 chiavi server: la prima modifica aveva aggiunto i cataloghi e le prove, ma non le corrispondenti voci nella mappa runtime; corretto con commit `30baf0c`.
- [x] La diagnostica firewall Jellyfin scadeva ripetutamente dopo 8 secondi sui runner Windows (TimeoutExpired in `Get-NetFirewallRule`); portato il limite a 20 secondi e aggiunta prova mirata del timeout e del fallback sicuro. Commit `eada0dc`.

## Da completare — punto per punto
1. [ ] Verificare l'esito finale della run `49775056364` quando il lavoro successivo avrà accumulato almeno 5 minuti; non sospendere il lavoro per attendere la CI.
2. [x] Confermato: il passaggio 24 «Nuova grafica (schermate con Edge)» della run `49775056364` è verde; prosegue il passaggio 25 «Giro delle pagine con screenshot».
3. [ ] Continuare l'audit completo di tutte le schermate, testi e messaggi visibili per trovare stringhe rimaste solo in italiano o solo in inglese (web/JS/HTML, Service Worker, notifiche, server e installer). Le schede TV/Streaming, diagnostica e principali etichette di `app.js`/`pagine.js` sono localizzate; prossimo controllo: completare i messaggi dinamici delle azioni server, notifiche e testi residui delle altre pagine.
4. [ ] Per ogni gruppo di stringhe corretto, aggiungere o aggiornare prove mirate e mantenere identiche le chiavi e i segnaposto nei due cataloghi.
5. [ ] Verificare che il selettore lingua si applichi subito e in modo coerente a PC, browser e PWA; verificare anche la scelta «Come Windows».
6. [ ] Verificare TMDB con il parametro lingua e la resa bilingue dei generi, inclusa la ricerca/filtraggio italiano e inglese.
7. [ ] Eseguire `prove/controlla_traduzioni.py` e l'audit `prove/foto_web.py` in entrambe le lingue; entrambi devono risultare verdi.
8. [ ] Ottenere una CI verde sul branch per il Blocco 24 prima di passare al Blocco 25.

## Ultima CI nota
- Run [49774677705](https://github.com/xeenz99/MyCinema/actions/runs/49774677705), commit `ad764fa`: **fallita** nella suite unitaria per la prova concorrente `test_quattro_copie_insieme_ne_resta_una` (un processo vincitore terminava dopo 3 secondi su runner CI lento); aumentata la durata a 10 secondi nel commit `ee547f0`.
- Run [49774949545](https://github.com/xeenz99/MyCinema/actions/runs/49774949545), commit `8e16d94`: **in corso** al controllo; le prove lingua dirette erano verdi, la suite unitaria e le prove generali erano in esecuzione.
- Run [49775056364](https://github.com/xeenz99/MyCinema/actions/runs/49775056364), commit `ee547f0`: prove unitarie e passaggi 9–24 **verdi**, ma il passaggio 25 ha fallito per span.ex-nota fuori viewport nella schermata 05_elenco_serie@390; corretto il CSS nel commit `49d2bfd`.
- Run [49777544230](https://github.com/xeenz99/MyCinema/actions/runs/49777544230), commit `c62bf57`: fallite le prove lingua perché il nuovo test cercava le chiamate letterali delle chiavi login.wait_one e login.wait_many, mentre il codice sceglie la chiave dinamicamente; corretto il test nel commit `195e660`.
- Run [49777859792](https://github.com/xeenz99/MyCinema/actions/runs/49777859792), commit `195e660`: fallita per l'asserzione obsoleta della prova accessibilità (`inline-block`), corretta nel commit `bcad84d`.
- Run [49780356477](https://github.com/xeenz99/MyCinema/actions/runs/49780356477), commit `c58c518`: fallita con errore tecnico in una prova Windows; i 27 controlli registrati in `prove.json` erano OK. Run [49783052399](https://github.com/xeenz99/MyCinema/actions/runs/49783052399), commit `6cfd976`, e [49783135656](https://github.com/xeenz99/MyCinema/actions/runs/49783135656), commit `c00d371`: fallite nelle prove lingua a causa dei backtick/interpolazioni escapati; corretti in `c488951`. Run [49783259513](https://github.com/xeenz99/MyCinema/actions/runs/49783259513), commit `c488951`: fallita per timeout di `Get-NetFirewallRule` dopo 8 secondi; portato il timeout a 20 secondi nel commit `eada0dc` con prova dedicata. Run [49783604435](https://github.com/xeenz99/MyCinema/actions/runs/49783604435), commit `2d85460`; [49783695886](https://github.com/xeenz99/MyCinema/actions/runs/49783695886), commit `2329df5`; [49783854453](https://github.com/xeenz99/MyCinema/actions/runs/49783854453), commit `eada0dc`; [49784046795](https://github.com/xeenz99/MyCinema/actions/runs/49784046795), commit `4531b38`: in corso. Run [49784143687](https://github.com/xeenz99/MyCinema/actions/runs/49784143687), commit `2246b32`: fallita per asserzioni di accessibilità rimaste legate alle vecchie etichette italiane; aggiornate in `c347f33` e `15a5aa3`. Run [49785712793](https://github.com/xeenz99/MyCinema/actions/runs/49785712793), commit `583e601`, e [49785887946](https://github.com/xeenz99/MyCinema/actions/runs/49785887946), commit `4a1e677`: fallite per le stesse asserzioni obsolete; correzioni applicate nei commit successivi. Run [49786156582](https://github.com/xeenz99/MyCinema/actions/runs/49786156582), commit `c347f33`: fallita per un'ulteriore asserzione del pulsante «+N» nel calendario, aggiornata nel commit `f6009be`. Run [49786249841](https://github.com/xeenz99/MyCinema/actions/runs/49786249841), commit `15a5aa3`: fallita per la stessa asserzione. Run [49786605687](https://github.com/xeenz99/MyCinema/actions/runs/49786605687), commit `72bf7dc`, e [49786683249](https://github.com/xeenz99/MyCinema/actions/runs/49786683249), commit `3f29cda`: in corso. Run [49786778910](https://github.com/xeenz99/MyCinema/actions/runs/49786778910), commit `f6009be`: fallita perché `_riepilogo_rete` passava un fallback a `t()` che accetta una sola chiave; corretto il richiamo nel successivo aggiornamento del riepilogo rete. Run [49787073922](https://github.com/xeenz99/MyCinema/actions/runs/49787073922), commit `247ba29`: in corso. Run [49787401600](https://github.com/xeenz99/MyCinema/actions/runs/49787401600), commit `4dc08dc`; [49787455699](https://github.com/xeenz99/MyCinema/actions/runs/49787455699), commit `aa8b901`: in corso. Run [49787536562](https://github.com/xeenz99/MyCinema/actions/runs/49787536562), commit `439e010`: in coda.
- Run [49777751599](https://github.com/xeenz99/MyCinema/actions/runs/49777751599), commit `49d2bfd`, e run [49777802009](https://github.com/xeenz99/MyCinema/actions/runs/49777802009), commit `f70bd40`: in corso all'ultimo controllo; non attendere, controllare al prossimo passo.
- Il commit documentale `e9d8901` non ha generato una nuova run CI.
- Run precedenti hanno mostrato i difetti della pagina Impostazioni e del test Service Worker; le correzioni sono incluse nel branch attuale.
- Non dichiarare la CI verde finché una run riferita all'ultimo commit non termina con `success`.

## Ultimo aggiornamento di sessione
- Roadmap condivisa aggiornata nel commit documentale `d28a4a8` con piano 1.8.0, beta.4–beta.6 e lista di riserva R1–R7 (esclusa dalla 1.8.0).
- Dopo il commit `30baf0c` continuare l'audit dei messaggi server restituiti dalle azioni e delle notifiche; controllare le run recenti senza attenderle. non dichiarare completato il Blocco 24 finché l'audit e una CI verde non sono confermati.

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
