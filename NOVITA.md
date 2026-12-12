**Nuovo: Migliora qualità**
- Porta i video in 720p (o meno) a 1080p con l'intelligenza artificiale (Real-ESRGAN, gratuito, sulla scheda video): ricostruisce i dettagli invece di ingrandire e basta.
- Lavora un minuto di video alla volta: si ferma e riprende senza perdere niente. Di base lavora di notte (dall'1 alle 8); si può scegliere «quando non uso il PC» o «sempre». Mai mentre stai guardando qualcosa, e mentre lavora il PC non va a riposo.
- Il file migliorato prende il posto dell'originale con lo stesso nome (audio, sottotitoli e capitoli restano; per Jellyfin è lo stesso file, i visti non cambiano). L'originale va nel Cestino.
- «Prova 20 s»: migliora un pezzetto e lo apre accanto allo stesso pezzo ingrandito normalmente, per vedere la differenza prima di decidere.
- L'avanzamento si vede anche in «Cosa sta facendo».

**Mentre guardi si ferma tutto**
- Anteprime delle scene (ogni 2 ore) e scansione completa di Jellyfin (ogni 6 ore) ora si fanno anche di giorno: appena inizi a guardare qualcosa MyCinema le ferma, e le fa ripartire 5 minuti dopo che hai finito (riprendono da dove erano).
- La pagina «Cosa sta facendo» non lampeggia più: aggiorna solo le scritte che cambiano.
- Titoli di coda: Intro Skipper li riconosce e non li salta da solo; nell'app Jellyfin compare il pulsante del prossimo episodio già selezionato, basta premere OK.
- «Salta intro» e titoli di coda: Intro Skipper analizzava gli episodi a mezzanotte, quando il PC di solito dorme, e molte serie restavano senza. Ora l'analisi gira ogni 3 ore (solo per gli episodi che mancano, ferma mentre guardi) e parte subito la prima volta.
- Se la finestra smette di rispondere per più di 20 secondi, MyCinema scrive nel registro cosa stava facendo ogni sua parte: così un blocco si trova e si corregge subito.
