# Collaudo dei profili e di MyCinema sul telefono

Questa guida serve a verificare profili e accesso mobile su un PC Windows e su uno smartphone.
Esegui le prove con calma e annota l'esito di ogni passaggio. Non usare questa guida per modificare
manualmente file o cartelle di MyCinema.

## Prima di iniziare

1. Apri MyCinema sul PC e fai un backup manuale: **Impostazioni → Backup → Fai ora**.
2. Se possibile, salva il backup su un disco fisico diverso da quello dei dati.
3. Controlla che sotto il backup compaia **Ultimo tentativo: … · riuscito** in verde, senza errori.
4. Annota la versione di MyCinema, il nome del profilo attivo e la data del backup.
5. Tieni il PC acceso durante le prove sul telefono. Non cancellare cartelle, file JSON, backup o dati di profilo.
6. Se un passaggio mostra un errore inatteso, fermati e annota il testo completo prima di riprovare.

## 1. PC — accesso al profilo principale

1. Apri MyCinema e vai in **Impostazioni → Profili**.
2. Verifica che il profilo principale sia presente e indicato come attivo.
3. Apri **Serie TV**, **Film** e **Da recuperare** dal menu laterale e controlla che titoli e episodi visti siano quelli attesi.
4. Torna in **Impostazioni** e annota alcune preferenze personali già impostate nel profilo principale.

**Risultato atteso:** il programma si apre normalmente, il profilo principale è attivo e i suoi dati sono visibili.

**Se qualcosa non torna:** annota il nome/ID del profilo, la versione, la schermata e il messaggio mostrato. Non creare o eliminare profili per tentare di correggere il problema.

## 2. PC — creazione di un secondo profilo

1. In **Impostazioni → Profili** premi **Aggiungi profilo…**.
2. Assegna un nome riconoscibile, ad esempio **Collaudo**.
3. Completa la creazione senza modificare o cancellare il profilo principale.
4. Verifica che il nuovo profilo compaia nell'elenco.

**Risultato atteso:** il secondo profilo viene creato e compare nell'elenco con un ID distinto dal profilo principale.

**Se qualcosa non torna:** annota il nome inserito, il punto in cui si interrompe la creazione e l'eventuale errore. Non ripetere più volte la creazione.

## 3. PC — cambio profilo e separazione delle preferenze

1. Seleziona il profilo **Collaudo** e rendilo attivo.
2. Verifica che MyCinema indichi il nuovo profilo come attivo.
3. Modifica una o due preferenze personali non distruttive, ad esempio l'interruttore **Consigli in uscita** nella pagina Uscite o **Recupera nuovi** nelle Impostazioni.
4. Se usi le notifiche ntfy, controlla le impostazioni del profilo senza inviare notifiche non necessarie.
5. Torna al profilo principale.
6. Controlla che le preferenze del profilo principale siano rimaste come prima.
7. Ritorna a **Collaudo** e verifica che le preferenze modificate siano ancora presenti.

**Risultato atteso:** le preferenze personali del secondo profilo restano separate da quelle del profilo principale; il cambio profilo non mescola le rispettive impostazioni.

**Se qualcosa non torna:** annota quale preferenza è cambiata, il profilo attivo prima e dopo il cambio e il valore osservato. Non correggere manualmente i file delle preferenze.

## 4. PC — ripristino di un singolo profilo

1. Il backup fatto all'inizio **non contiene** il profilo Collaudo (non esisteva ancora): con Collaudo attivo fai di nuovo **Impostazioni → Backup → Fai ora** e controlla che risulti riuscito.
2. Sempre su **Collaudo**, cambia una preferenza dopo il backup (per esempio spegni **Recupera nuovi**) e annotala: dopo il ripristino deve tornare com'era nel backup.
3. Apri **Impostazioni → Backup → Ripristina…** e scegli il backup appena fatto.
4. Nella finestra «Cosa ripristino?» scegli **Solo «Collaudo»** (non «Tutto MyCinema»).
5. Leggi la conferma e procedi solo se il profilo selezionato è quello corretto.
6. Attendi: MyCinema si chiude e si riapre da solo. Se non si riapre entro un paio di minuti, riaprilo tu e annotalo.
7. Verifica i dati del profilo ripristinato.
8. Passa al profilo principale e controlla che sia rimasto invariato.

**Risultato atteso:** viene ripristinato soltanto il profilo selezionato; gli altri profili e le impostazioni generali del PC restano invariati.

**Se qualcosa non torna:** interrompi le prove successive. Annota backup selezionato, nome e ID del profilo, messaggio e risultato osservato sugli altri profili. Non copiare cartelle manualmente.

## 5. PC — attivazione di MyCinema sul telefono

1. Sul PC apri **Impostazioni** e raggiungi la sezione dedicata a **MyCinema sul telefono**.
2. Se il PIN non è ancora stato creato, usa la funzione prevista dal programma per attivare il servizio e generarlo.
3. Attiva MyCinema sul telefono e, se Windows mostra una richiesta del firewall/UAC, verifica che sia l'operazione avviata da MyCinema prima di confermare.
4. Attendi la conferma che il servizio è attivo.
5. Controlla che la schermata mostri gli indirizzi disponibili e il PIN. Non condividere il PIN o una schermata che lo mostri.

**Risultato atteso:** il servizio telefono risulta attivo e MyCinema mostra l'indirizzo da usare nella rete locale.

**Se qualcosa non torna:** annota se il problema riguarda il firewall, la porta, l'avvio del servizio o la visualizzazione dell'indirizzo. Non aprire manualmente porte diverse da quella gestita da MyCinema.

## 6. Smartphone — accesso dalla rete Wi-Fi

1. Collega lo smartphone alla stessa rete Wi-Fi del PC.
2. Apri sul telefono l'indirizzo locale mostrato da MyCinema sul PC.
3. Inserisci il PIN nella schermata di accesso.
4. Verifica che si apra la pagina iniziale e che le sezioni remote siano consultabili.
5. Controlla che non vengano mostrati percorsi del PC, chiavi, password o altri dati riservati.
6. Chiudi e riapri la pagina per verificare che la sessione autorizzata continui a funzionare.
7. Facoltativo, protezione del PIN: da un **secondo** dispositivo (non quello che userai dopo) inserisci un PIN sbagliato tre volte. I primi due errori dicono «PIN sbagliato»; al terzo il dispositivo resta bloccato per 1 minuto («Troppi tentativi: riprova fra 1 minuto»), anche col PIN giusto. Il telefono principale, già collegato, deve continuare a funzionare. I blocchi successivi durano 2, 5 e poi 15 minuti; il PIN giusto o un giorno senza errori azzerano il conteggio.

**Risultato atteso:** il login riesce con il PIN corretto e il telefono accede alle sole funzioni consentite.

**Se qualcosa non torna:** annota modello/browser del telefono, rete usata, messaggio e se il problema avviene prima o dopo l'inserimento del PIN. Non inviare il PIN nei registri o nelle segnalazioni.

## 7. Smartphone — accesso tramite Tailscale

1. Verifica che Tailscale sia connesso sia sul PC sia sullo smartphone.
2. Sul PC apri la sezione **MyCinema sul telefono** e individua l'indirizzo Tailscale, se disponibile.
3. Sullo smartphone, usando la connessione Tailscale, apri quell'indirizzo.
4. Inserisci il PIN e verifica che la pagina si apra.
5. Controlla le stesse sezioni e le stesse protezioni verificate tramite Wi-Fi.

**Risultato atteso:** l'accesso funziona anche fuori dalla rete Wi-Fi domestica quando entrambi i dispositivi sono collegati correttamente a Tailscale.

**Se qualcosa non torna:** annota lo stato di Tailscale su entrambi i dispositivi, l'indirizzo usato e il messaggio mostrato. Non disattivare firewall o protezioni di rete per aggirare il problema.

## 8. PC — scollegamento di un dispositivo

1. Sul PC torna alla sezione **MyCinema sul telefono**.
2. Individua il dispositivo usato nella prova e scegli il comando per scollegarlo.
3. Sullo smartphone aggiorna la pagina o prova a riaprire una sezione protetta.
4. Verifica che la sessione revocata non consenta più l'accesso e che il dispositivo non risulti più nell'elenco.
5. Se vuoi continuare le prove, esegui un nuovo login con il PIN.

**Risultato atteso:** il dispositivo scollegato perde la sessione; un nuovo accesso richiede nuovamente il PIN.

**Se qualcosa non torna:** annota il dispositivo selezionato, l'esito dello scollegamento e cosa mostra il telefono dopo l'aggiornamento. Non eliminare manualmente le sessioni dai file.

## 9. PC — ritorno alla versione precedente

Esegui questa prova soltanto se è disponibile una versione precedente installata e hai un backup verificato.

1. Apri **Impostazioni → Aggiornamenti**.
2. Se è disponibile il riquadro **Torna alla versione…**, apri la funzione e leggi le opzioni.
3. Per una verifica senza ripristinare dati, scegli **Solo il programma**: mantiene i dati attuali.
4. Usa **Programma e dati di prima** soltanto se vuoi davvero riportare anche i dati al backup pre-versione; le modifiche successive a quel backup non resteranno nello stato attivo.
5. Conferma solo dopo aver verificato versione di destinazione e opzione scelta.
6. Attendi che MyCinema completi il ritorno e si riapra.
7. Controlla la versione e verifica che i dati siano coerenti con l'opzione scelta.

**Risultato atteso:** MyCinema torna alla versione precedente senza lasciare l'installazione in uno stato incompleto; i dati vengono mantenuti o ripristinati secondo l'opzione confermata.

**Se qualcosa non torna:** annota versione di partenza e destinazione, opzione scelta, backup indicato e messaggio completo. Non eliminare o sostituire manualmente file nella cartella di installazione.

## 10. Resoconto del collaudo

Per ogni prova annota:

- data e ora;
- versione di MyCinema;
- profilo attivo, quando pertinente;
- dispositivo e browser usati;
- rete usata (Wi-Fi o Tailscale);
- risultato atteso e risultato effettivo;
- messaggio di errore completo, se presente.

Non allegare PIN, password, token, file di sessione, percorsi privati o archivi personali. Per una segnalazione tecnica usa registri depurati da dati riservati.
