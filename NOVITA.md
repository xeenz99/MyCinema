**Correzioni**
- Anteprime mentre scorri: ora Jellyfin le crea solo di notte (dalle 3, per al massimo 4 ore). Prima le creava anche di giorno, occupando la scheda video e il disco: i video sul telefono e sulla TV si bloccavano. Chi le aveva già attivate se le ritrova spostate di notte in automatico.
- Telefono: la sincronizzazione automatica partiva troppo spesso. Ora parte solo quando i file nuovi hanno finito di arrivare (la cartella deve restare ferma 10 minuti), al massimo una volta ogni 3 ore, oppure dopo 1 ora se ricolleghi il telefono. Non copia più i file ancora in scaricamento o in copia (.!qB, .dd_parziale, .part…), e il telefono collegato col cavo e in Wi-Fi conta come uno solo.

**PC leggero** (TV e streaming)
- Syncthing sulle cartelle dei film: ricontrolla tutto una volta al giorno (i file nuovi li vede subito lo stesso), ignora i file ancora in scaricamento o in copia, usa un solo processo e gira a bassa priorità. Mentre guardi qualcosa su Jellyfin va in pausa e riparte da solo 5 minuti dopo.
- Jellyfin rilegge tutta la libreria di notte, alle 4; i file nuovi li vede subito.
- Mentre guardi qualcosa, anche la Raccolta e la copia sul telefono aspettano.
