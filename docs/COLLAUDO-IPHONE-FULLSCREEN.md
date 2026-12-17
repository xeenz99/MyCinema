# Correzione fullscreen iPhone · 17/12/2026

Base: 59ece0b769487a250fc00217726f8cf826c68254. Ramo isolato; non integrare o pubblicare prima delle verifiche.
Segnalazione beta.15: Safari iPhone, tocco sul pulsante senza effetto sia in verticale sia in orizzontale. Riproduzione, pausa, seek e ripresa funzionano.
Modifica: comando esplicito del player con fallback sincrono a webkitEnterFullscreen quando il contenitore non dispone della API standard; uscita nativa se attiva. Non cambia la richiesta automatica all'avvio, il player PC, Android o il salvataggio dei progressi.
Prova: prove/prove_fullscreen_player.py esegue dieci scenari con Node e API simulate; nessun dispositivo reale. Prove non eseguite al momento della consegna. Verificare anche la suite mirata web su GitHub e, su iPhone reale, entrata/uscita, posizione, pausa e orientamento. Il fallback non pretende di gestire ogni rifiuto asincrono della API standard.
Problemi separati: TV mostra S01E01 e S01E03 in Continua a guardare; la nuova riproduzione appare, conservare lo storico e non attribuire il comportamento a MyCinema senza diagnosi. Non toccare la libreria reale.
Prossimo passo: leggere esiti CI del commit, eseguire prova Node se non presente nella suite, correggere eventuali regressioni; revisione e integrazione solo dopo verifica. Nessuna beta.16 pubblicata.
