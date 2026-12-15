# Bozza novità — MyCinema 1.8.0-beta.1

> Bozza per la prima beta. Il contenuto definitivo dipenderà dalla revisione di Claude e da ciò che verrà effettivamente incluso nella build. Non sostituisce `NOVITA.md`.

## Cosa cambia rispetto alla serie 1.7.x

### Profili separati
Puoi usare più profili sullo stesso PC. Le preferenze personali restano separate, così ogni profilo mantiene le proprie impostazioni. Sono disponibili anche backup e ripristino del singolo profilo.

### MyCinema sul telefono
Puoi consultare MyCinema dallo smartphone, collegandoti alla rete Wi-Fi di casa o tramite Tailscale. L'accesso è protetto da PIN e puoi scollegare un dispositivo quando non vuoi più autorizzarlo.

### Protezioni più robuste
L'accesso con PIN gestisce i tentativi errati con un blocco progressivo. Le risposte inviate al telefono vengono ripulite da chiavi, PIN e percorsi locali del PC. Le verifiche automatiche coprono anche le pagine remote reali.

### Scheda degli attori
La scheda di una persona distingue i titoli in cui è protagonista dagli altri ruoli e dai lavori di regia. Per le miniserie, la classificazione può considerare anche la durata complessiva della serie: un attore presente in almeno metà degli episodi può essere indicato come protagonista, anche se la serie ha meno di otto episodi.

> La classificazione delle miniserie è una modifica in preparazione sul branch `chatgpt/1.8-pre`: questa nota resta provvisoria finché Claude non avrà revisionato e approvato il blocco.

## Cosa provare nella beta

1. Crea un secondo profilo e verifica che le sue preferenze non modifichino quelle del profilo principale.
2. Fai un backup con il secondo profilo attivo e prova a ripristinare soltanto quel profilo.
3. Attiva MyCinema sul telefono e collegati prima tramite Wi-Fi, poi tramite Tailscale.
4. Verifica che il PIN consenta l'accesso e che i tentativi errati attivino il blocco previsto.
5. Scollega il telefono dalla sezione dedicata sul PC e controlla che la vecchia sessione non funzioni più.
6. Apri alcune schede e pagine dal telefono: non devono comparire chiavi, PIN, token o percorsi privati del PC.
7. Cerca un attore che abbia recitato in una miniserie e controlla la distinzione tra «Da protagonista» e «Altri ruoli».
8. Segnala eventuali errori indicando versione, passaggio, dispositivo e risultato ottenuto. Non inviare PIN, password, token o dati personali.

## Attenzione: è una versione beta

La beta serve a individuare problemi prima della versione stabile. Prima di provarla, crea un backup verificato. Non usare dati importanti senza una copia di sicurezza e segnala subito eventuali anomalie che coinvolgono file, profili o ripristini.
