# MyCinema · roadmap operativa verso 1.8.0
Piano approvato 19/12/2026. Regole: [AGENTS.md](AGENTS.md). Stato reale, ramo e prossimo passo: [checkpoint attivo](docs/STATO_LAVORI.md) del ramo autorizzato più recente. Questo indice non sostituisce i requisiti: [dettagli integrali e storico al 19/12](ROADMAP-DETTAGLI-19-12-2026.md). Prima di lavorare su una voce cercare il suo ID nei dettagli e nel checkpoint; non leggere tutto lo storico. Le assegnazioni qui sotto prevalgono sulle vecchie numerazioni.
## Piano approvato dalla beta.21 alla 1.8.0 stabile (19/12/2026)
| Versione | Lotto | Interventi ricollocati e riscontri da conservare |
|---|---|---|
| **beta.21 — pubblicata** | Correzioni collaudo beta.20 | BUG-20.01–08. Correzioni circoscritte, nessuna nuova funzionalità o intervento multiprofilo. Regressioni P1.02/P1.13, P2.04/P2.05 e riscontri positivi elencati sotto. |
| beta.22 | Correzioni collaudo beta.21 | BUG-21.01, BUG-21.02/P2.15 (filtri e pulsanti mobile), BUG-21.03 (badge Nuovo), BUG-21.04 (schede Da recuperare), BUG-21.05 (locandine Consigliati), BUG-21.06 (riepilogo stagioni e sfondo), BUG-21.07 (allineamento voto), BUG-21.08 (blocco aggiornamento pagine e filtri), BUG-21.09 (notifiche PiP Android), intervento correttivo unificato BUG-20.07/20.08 (acquisizione e trasferimento adattivo), residuo BUG-20.04/P2.05 (flash elenco episodi), BUG-21.10 (bordo fullscreen PC) e ulteriori anomalie confermate nel collaudo completo; nessuna nuova funzionalità. |
| beta.23 | Player, desktop, mobile e sincronizzazione | P2.08 selezione/drag PC, P2.09 PiP Windows e fallback WebView2, P4.05 player PC uniforme; completare i riscontri P1.02, P1.13, P2.04 su player PC. P2.02 fullscreen iPhone, P2.03 lingua, P2.06 UI 390 px, P2.12 Safari, P2.14 menu Android, P1.08 WebView e P1.07 accesso remoto/sessioni web nei requisiti di sicurezza generale. Accessibilità mobile e sincronizzazione utente singolo. |
| beta.24 | Home 2.0 | Progetto grafico Home 2.0 approvato, sviluppo in questa beta. Conservare Continua a guardare, prossimo episodio, scorrimento, focus, accessibilità e regressioni P2.05. |
| beta.25 | Calendario e gestione serie | P2.10 latenza calendario, P2.11 calendario mobile, P4.04 stato delle serie; mantenere P2.07 conteggio episodi pubblicati e integrità del registro TMDB. |
| beta.26 | Backup, riavvio, aggiornamenti e TV | P2.13 flash fine backup, P5.05 riavvio, P1.09 integrità pacchetti, P1.10 recupero aggiornamento, P2.01 diagnostica TV e P2.16 descrizioni TV. Conservare migrazioni, rollback e procedure backup. |
| beta.27 | Stabilizzazione utente singolo | Riscontri rimanenti P1.01, P1.03, P1.11, P1.12, P1.14–16, P2.07; accessibilità dei percorsi essenziali e configurazione guidata/abbinamento dopo protezioni accesso remoto. Verifica cumulativa dei requisiti dell'utente singolo e della protezione dei dati. |
| beta.28 | Multiprofilo | P1.04–06 e requisiti P1.07 specifici del profilo/dispositivo: profili non attivi, identità account, sessioni isolate, utilizzo simultaneo, revoca, backup e ripristino separati; mantenere le protezioni generali già esistenti. |
| beta.29 | Stabilizzazione generale | Riesame e collaudo cumulativo dei rischi e requisiti residui della 1.8.0, inclusi multiprofilo, prestazioni, accessibilità, sicurezza e aggiornamenti. |
| 1.8.0 stabile | Revisione finale | Revisione indipendente, periodo di prova, gate completi e approvazione esplicita dell'utente. |
## Regola permanente di priorità del collaudo
Beta correttive prima dei lotti funzionali; numerazione successiva provvisoria, nessuna nuova funzione fino a risoluzione fisica. Completare il collaudo corrente prima del perimetro finale. Sicurezza, autenticazione, integrità pacchetti, isolamento dati, storico, credenziali e backup prioritari in ogni lotto. Gate e collaudo secondo AGENTS.md.
## Beta.22 — indice interventi
| ID | Obiettivo |
|---|---|
| BUG-21.01 | Seek singolo/drag, Play/Pausa, sessione e Riprova; alta priorità |
| BUG-21.02/P2.15 | Indietro sopra locandina; tutti i filtri/pulsanti mobile |
| BUG-21.03 | Badge Nuovo allineato al voto; ricerca invariata |
| BUG-21.04 | Da recuperare compatto, trama/provider espandibili |
| BUG-21.05 | Consigliati, poster 2:3 senza deformazioni |
| BUG-21.06 | Stagioni compatte, sfondo indipendente da altezza contenuto |
| BUG-21.07 | Stella/voto/metadati allineati |
| BUG-21.08 | Blocco intermittente pagine/filtri Android; alta priorità |
| BUG-21.09 | Notifiche multimediali PiP Android |
| BUG-20.04/P2.05 | Flash elenco episodi su Visto e cambio stagione |
| BUG-21.10 | Bordo fullscreen PC; doppio clic solo se già previsto |
| BUG-20.07/08 | Raccolta: acquisizione indipendente, trasferimento adattivo sicuro, riconoscimento metadati, refresh; alta priorità |
Dettagli, evidenze, criteri di accettazione e regressioni: [schede integrali beta.22](ROADMAP-DETTAGLI-19-12-2026.md#regola-permanente-di-priorità-del-collaudo-19122026). Stato di implementazione nel checkpoint del ramo operativo; non dedurre completamento dall'indice.
### Miglioramento continuo delle prove (trasversale)
🟡 Metodo approvato; estensione tecnica progressiva da validare. Integrare la diagnostica utile del recupero Copilot solo dopo verifica, nel lavoro esistente di qualità delle prove (P2.06 per responsive), senza nuovo lotto funzionale o duplicazioni. Conservare payload di errore, distinguere cause applicative/test/infrastruttura, riprodurre isolatamente, aggiungere regressioni efficaci, riusare evidenze valide. Nessuna riduzione di soglie, misure o gate; nessuna causa intermittente dichiarata risolta senza evidenza. Regole operative in AGENTS.md.
### Organizzazione lotto unificato — beta.23 provvisoria — approvata il 19/12/2026
| Sessione | Perimetro | Modello Codex |
|---|---|---|
| 1 | P2.08, P2.09, P4.05 e riscontri player PC | Sol Medium; Sol High per PiP complesso |
| 2 | P2.02, P2.12, P2.03: iPhone, Safari, lingua | Sol Medium |
| 3 | P2.06, P2.14: grafica e menu mobile | Sol Medium |
| 4 | P1.08 e P1.07 generale: WebView, accesso remoto e sessioni | Sol High |
| Finale | Backup, gate integrale 12/12, sicurezza, pacchetti e pubblicazione | Sol High |
Prima di ogni intervento verificare codice, prove e collaudo già esistenti; non ripetere lavoro valido. Non avviare nuovi lotti senza autorizzazione.
## Riferimenti a richiesta
- [Collaudo beta.20 e sessioni beta.21](ROADMAP-DETTAGLI-19-12-2026.md#collaudo-beta20--1010-prove-eseguite-7-superate-2-parziali-1-fallita).
- [Inventario P1/P2/P4/P5, stati e prove originali](ROADMAP-DETTAGLI-19-12-2026.md#storico-operazione-beta20--34-interventi-originali-13-nel-perimetro-beta20-19122026).
- [P2.16 — descrizioni TV](ROADMAP-DETTAGLI-19-12-2026.md#p216--descrizioni-episodi-jellyfin-leggibili-su-tv-intervento-aggiuntivo).
- [Requisiti obbligatori stabile e decisioni utente](ROADMAP-DETTAGLI-19-12-2026.md#necessario-per-la-180-stabile), inclusi installazione guidata, multiprofilo e riproduzioni simultanee.
- [Selezione prove di sviluppo già convalidata](ROADMAP-DETTAGLI-19-12-2026.md#selezione-delle-prove-di-sviluppo---completata-18122026).
- [Storico fino a beta.19](docs/archivio/ROADMAP-fino-a-beta19.md).
