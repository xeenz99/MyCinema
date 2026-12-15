# Audit sicurezza – MyCinema sul telefono

**Data:** 15 dicembre 2026  
**Ramo:** `chatgpt/profili-rebase`  
**Base:** `hardening/stabilita-1.7.x` @ `1039ff7`  
**Ambito:** autenticazione PIN, sessioni, richieste HTTP, azioni remote e dati restituiti dalle pagine web.

## Esito

Sono state individuate e corrette le esposizioni più immediate. Non risultano, nell'area esaminata, vulnerabilità critiche o alte rimaste aperte. Restano alcuni rischi legati all'uso di HTTP in rete locale e alla gestione dei tentativi PIN, descritti sotto.

## Correzioni applicate

| Area | Problema | Correzione |
|---|---|---|
| Origine richieste | Le POST remote non verificavano l'origine e potevano essere bersaglio di richieste cross-site. | Le POST dal telefono richiedono un header `Origin` HTTP con host identico all'header `Host`. Origine assente o diversa: 403. Vale anche per il login PIN. |
| Sessioni | Il cookie durava un anno e il server non applicava una scadenza autonoma. | Sessioni valide per 30 giorni anche lato server; cookie con `Max-Age=2592000`. |
| Errori | Le risposte 500 remote restituivano `str(exc)`, potenzialmente contenente percorsi o dettagli interni. | Dal telefono viene restituito solo «Operazione non riuscita»; il dettaglio resta nei log locali. |
| Azioni remote | `notifiche` era modificabile dal telefono pur essendo un'impostazione globale del PC. | Rimossa dall'elenco delle preferenze remote. |
| Consigli | Mancavano le azioni per scartare e ripristinare un consiglio. | Aggiunte `consigli_scarta` e `consigli_ripristina`: operano sui consigli del profilo attivo. |
| Dati delle impostazioni | La risposta remota includeva percorsi locali e dettagli non necessari. | La pagina telefono non riceve più chiave TMDB, cartelle dati/media/backup, elenco backup, errore backup o argomento ntfy. |
| Diagnostica dispositivi | Un errore Jellyfin poteva essere restituito integralmente al telefono. | Errore generico nella risposta remota, dettaglio solo nel log. |

**Nota sulle sessioni già esistenti:** le sessioni create prima di questa modifica non hanno il campo di scadenza e non vengono più accettate. I telefoni dovranno autenticarsi nuovamente una volta.

## Verifiche per area

### PIN e tentativi
- PIN generato casualmente a 6 cifre.
- Confronto PIN con `secrets.compare_digest`.
- Dopo 6 tentativi errati nella finestra mobile di 10 minuti, il login viene temporaneamente bloccato.
- **Rischio residuo – basso/medio:** il contatore è in memoria e condiviso dal processo, non per indirizzo IP. Un riavvio azzera il blocco; un dispositivo della rete potrebbe anche consumare i tentativi disponibili per gli altri. Valutare in futuro un contatore per IP con persistenza e backoff.

### Sessioni e cookie
- Token di sessione generato con `secrets.token_urlsafe(32)`.
- Nel file impostazioni viene conservata solo l'impronta SHA-256 del token.
- Confronto dell'impronta con `secrets.compare_digest`.
- Scadenza server-side di 30 giorni; scollegamento dispositivo tramite rimozione dell'impronta.
- Cookie `HttpOnly` e `SameSite=Lax`.
- **Rischio residuo – medio:** il cookie non ha l'attributo `Secure`, perché gli indirizzi attualmente pubblicati usano HTTP sia in Wi-Fi sia tramite Tailscale. Con HTTP un soggetto che riesca a intercettare il traffico sulla rete può tentare di sottrarre la sessione. Non impostare `Secure` senza introdurre HTTPS: il browser non invierebbe il cookie sulle connessioni HTTP e il telefono smetterebbe di funzionare. Per una protezione più forte, prevedere un endpoint HTTPS affidabile (ad esempio un proxy TLS) e solo allora attivare `Secure`.

### Rete e origine
- Server telefono in ascolto su tutte le interfacce, necessario per raggiungere il PC dalla rete.
- La regola firewall creata da MyCinema limita gli indirizzi remoti a `LocalSubnet` e `100.64.0.0/10` (rete Tailscale).
- Le POST remote richiedono ora origine HTTP coincidente con l'host richiesto.
- **Rischio residuo – medio/basso:** la protezione di rete dipende anche dal firewall Windows e dalla sua configurazione effettiva. Se la regola viene modificata o disattivata, il solo controllo dell'origine non sostituisce un firewall.

### Azioni dal telefono
- Le azioni remote restano negate per impostazione predefinita: sono ammesse solo quelle presenti in `DAL_TELEFONO`.
- Le impostazioni modificabili da remoto sono limitate a `IMPOSTA_DAL_TELEFONO`, ora senza `notifiche`.
- Backup, aggiornamenti, cambio profilo, gestione PIN/sessioni e impostazioni del PC restano bloccati.
- Scarta/ripristina consigli sono consentite perché modificano soltanto le preferenze dei consigli del profilo attivo.

### Pagine e dati
- `/api/pagina` marca la richiesta come remota; `p_impostazioni` applica una risposta ridotta e non invia più percorsi locali, chiave TMDB, dettagli del backup o argomento ntfy.
- Le API di serie, film, stato e immagini non sono progettate per restituire password o token.
- Gli errori delle API e della diagnostica dispositivi non espongono più il testo grezzo dell'eccezione al telefono.
- **Limite della verifica:** la revisione ha controllato le risposte remote e i campi sensibili individuati nel percorso delle impostazioni; non costituisce una prova dinamica esaustiva di ogni possibile combinazione di parametri per tutte le pagine. Un controllo automatizzato di non-esposizione per tutte le pagine remote resta consigliato.

## Prove di regressione aggiunte

- POST remote: origine corretta, origine diversa e origine assente.
- Sessione valida, scaduta e sessione legacy senza scadenza.
- Errore interno remoto: risposta generica senza dettaglio dell'eccezione.
- Allowlist: impostazione globale `notifiche` rifiutata; scarta/ripristina consigli presenti nell'elenco consentito.
- Impostazioni remote: verifica che percorsi, chiave TMDB, dettagli backup e argomento ntfy non vengano restituiti.
- Consigli: Death Note con un solo episodio non viene classificata come serie vista; soglie di 3 episodi, 25% della prima stagione e serie conclusa verificate separatamente.

## Revisione di Claude (15/12/2026, commit `6a693d8`)

Le correzioni di ChatGPT sono state verificate e tenute. Durante la revisione sono state trovate e corrette queste cose:

| Area | Problema | Correzione |
|---|---|---|
| Pagine remote | Il filtro valeva solo per Impostazioni: la pagina «Controllo file» mandava al telefono la chiave API di OpenSubtitles, e gli errori delle pagine (ricerca, uscite, stato) potevano contenere percorsi del PC o la chiave TMDB dentro l'URL. | `pagina()` e `fai()` passano ogni risposta remota da `ripulisci_remoto`: via le chiavi segrete (anche annidate) e, nei testi di errore, percorsi e `api_key=…`. Sul PC le risposte restano identiche. |
| Sessioni | Le sessioni scadute o senza scadenza restavano per sempre nel file e nell'elenco dispositivi; una scadenza illeggibile faceva scattare un'eccezione. | Al login vengono tolte; una scadenza illeggibile vale «scaduta». |
| Origine | Solo `http`: con un futuro proxy HTTPS il telefono sarebbe stato bloccato. | Accettati `http` e `https`, sempre con host identico. |
| Uscite | Lo switch «Consigli uscite» dal telefono rispondeva «Questa si fa dal PC», ma è una preferenza personale. | `uscite_extra` aggiunta a `IMPOSTA_DAL_TELEFONO`. |
| ntfy sul telefono | Tolto il nome, la pagina mostrava una casella vuota e un bottone «Copia» inutile. | Mostra «lo trovi in MyCinema sul PC» e nasconde il bottone. |
| Consigli | Con una prima stagione di 4 episodi, 1 episodio era già il 25%: lo stesso caso di Death Note. Le serie «Cancellate» viste tutte non contavano come finite. | La regola del 25% vale da 2 episodi in su; «Cancellata» conta come finita. |

## Stato

Prove eseguite sul commit `6a693d8`, tutte superate: `prove_sicurezza_ui_web` (7 prove, 2 nuove), `prove_consigli` (9), accessibilità web (25), autenticazione profili (13), impostazioni, impostazioni profili, percorsi profili (34), profili, profili web, visti telefono, uscite extra, backup (37). Prova nel browser: telefono con PIN, impostazioni e Controllo file senza segreti, switch Uscite funzionante, `notifiche` rifiutata, POST senza `Origin` → 403; `esitoBackup()` verde per «riuscito» e arancione con errore negli altri casi, nessun errore JavaScript. Suite completa su Windows superata (run 49551389958, circa 8 minuti).

Nessuna modifica a `hardening/stabilita-1.7.x`, `main` o `sviluppo`; nessun merge, tag o release.
