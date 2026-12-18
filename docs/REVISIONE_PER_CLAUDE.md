# Revisione per Claude · MyCinema

Revisione di lunedì 21 dicembre 2026 · ramo **hardening/stabilita-1.7.x**

## Da controllare per primi

- **Beta.13.** Pubblicata dal commit b01c128 dopo il [collaudo completo](https://github.com/xeenz99/MyCinema/actions/runs/49915585443). Vedi lo stato dei lavori per le verifiche e il passaggio all’audit.

- **Pubblicazioni.** [Beta.12](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.12) pubblicata dopo il [collaudo completo](https://github.com/xeenz99/MyCinema/actions/runs/49898176324) e la [verifica di pubblicazione](https://github.com/xeenz99/MyCinema/actions/runs/49902623712). Backup pre-beta verificato su un altro volume. Installazione sul PC dell’utente ancora da verificare prima della RC. Notifica accettata da ntfy.
- **Regole prioritarie.** Il backup dei dati è obbligatorio prima di ogni beta. Il passaggio alla stabile 1.8.0 richiede anche il «pubblica» dell’utente. Vedi [AGENTS.md](../AGENTS.md).
- **Cronologia.** Dal commit 139a1f8 il workflow allega i risultati all’esecuzione di Actions. Il ramo storico dei risultati resta intatto. Il commit 6f40cf7 controlla il ripiego su macchine Windows isolate.
- **Avvisi.** Il commit 0341a7e prepara il messaggio ntfy ad alta priorità per le beta da provare. Le prove usano dati simulati. L’invio è riservato al PC di pubblicazione.

## Come leggere il registro

La base è [MyCinema 1.7.8](https://github.com/xeenz99/MyCinema/commit/5e92733d45f208530d1818f269a4c4bb64913dc2), ultimo commit comune con sviluppo. L’elenco comprende tutti i 909 commit successivi fino a [0341a7e4](https://github.com/xeenz99/MyCinema/commit/0341a7e4245dda51b35fabbe2148b634d16524f3), inclusi i rami confluiti con unione. Ogni collegamento apre le differenze del commit. L’oggetto Git documenta lo scopo originario. Per le unioni i file sono confrontati con il primo genitore.

- [Beta pubblicate](#beta-pubblicate)
- [Modifiche ai workflow](#modifiche-ai-workflow)
- [Cronologia dei commit](#cronologia-dei-commit)
- [Aggiornamenti del registro](#aggiornamenti-del-registro)

## Beta pubblicate

Orari UTC del 2026 ricavati dalle release GitHub. La beta.2 compare nel piano di sviluppo. Le note della beta.3 indicano che ne ha incorporato il lavoro. Non risulta una pubblicazione distinta della beta.2.

| Data e ora | Versione | Commit | Motivo |
|---|---|---|---|
| 15/12 16:00 | [v1.8.0-beta.1](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.1) | [b70ff540](https://github.com/xeenz99/MyCinema/commit/b70ff54036ad806eb80a52004bcecfa4c29ddde5) | Collaudare profili, telefono e backup protetto prima di installare una beta. |
| 16/12 07:02 | [v1.8.0-beta.3](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.3) | [be455ca5](https://github.com/xeenz99/MyCinema/commit/be455ca5d34b7a486b73469d07028c0f91cff054) | Integrare player web, app Android, generi, impostazioni e tema Jellyfin, includendo il lavoro previsto per la beta.2. |
| 16/12 08:56 | [v1.8.0-beta.4](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.4) | [69b5d74f](https://github.com/xeenz99/MyCinema/commit/69b5d74f807fbb428ba3d1f2b2e97f12d6548033) | Correggere i problemi emersi nel collaudo sul telefono della beta.3. |
| 16/12 09:40 | [v1.8.0-beta.5](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.5) | [10934101](https://github.com/xeenz99/MyCinema/commit/10934101c223fc41f19d2b5e24c94421bbda8e09) | Stabilizzare la firma Android per gli aggiornamenti e correggere altri problemi sul telefono. |
| 16/12 11:12 | [v1.8.0-beta.6](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.6) | [fc9061a6](https://github.com/xeenz99/MyCinema/commit/fc9061a6d631892d76b79224eac1a923fe000b00) | Provare il mini-player e i nuovi comandi di riproduzione. |
| 16/12 11:50 | [v1.8.0-beta.7](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.7) | [76610def](https://github.com/xeenz99/MyCinema/commit/76610def34e4f1861e5bac34fcd02d9db6d82530) | Allineare il punto di ripresa fra PC, browser e app. |
| 16/12 12:37 | [v1.8.0-beta.8](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.8) | [5357a358](https://github.com/xeenz99/MyCinema/commit/5357a35806bbd181cf06f112774e1c2c4d0acb2f) | Correggere il player su PC e la sezione Continua a guardare. |
| 16/12 13:04 | [v1.8.0-beta.9](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.9) | [010e9bba](https://github.com/xeenz99/MyCinema/commit/010e9bba13058b64c6e05dc33b9968188c06d3be) | Ripristinare i comandi della finestra e lo schermo intero dopo più ingressi e uscite. |
| 16/12 13:27 | [v1.8.0-beta.10](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.10) | [b14ed86d](https://github.com/xeenz99/MyCinema/commit/b14ed86d8f7cb7da017697e97dc8bb7aad20f08e) | Evitare lo zoom involontario con due dita sulla web app, su Android e nel player. |
| 16/12 15:38 | [v1.8.0-beta.11](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.11) | [c9d02b68](https://github.com/xeenz99/MyCinema/commit/c9d02b68e5ce69ddb7baf74c1b41f2aeb8bad786) | Rendere ripetibile la migrazione da DeviceDesk, proteggere i registri e vincolare entrambi i pacchetti allo stesso collaudo. |
| 16/12 20:55 | [v1.8.0-beta.12](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.12) | [bbcac409](https://github.com/xeenz99/MyCinema/commit/bbcac409023351108ad7ece37dc2478772cb4c6b) | Correggere il player, il conteggio degli episodi e lo storico, proteggere le copie sul telefono e preparare il passaggio alle RC. |
| 16/12 22:20 | [v1.8.0-beta.13](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.13) | [b01c128b](https://github.com/xeenz99/MyCinema/commit/b01c128b3c6c5905ddaf830eeba5c5d83550b2d3) | Localizzazione IT/EN, attesa degli aggiornamenti dopo il limite GitHub e sfumatura condivisa delle schede. |

## Modifiche ai workflow

162 modifiche a file in 154 commit. Il segno + indica la creazione, Δ una modifica e − una rimozione. Il collegamento mostra il dettaglio delle righe cambiate.

| Commit | File in .github/workflows | Intervento e scopo |
|---|---|---|
| [81cd1cd5](https://github.com/xeenz99/MyCinema/commit/81cd1cd55f1d23bc3aaee1684423beb80fe851f7) | Δ prove.yml | ci: include le prove di integrità dei backup |
| [6b11cd0e](https://github.com/xeenz99/MyCinema/commit/6b11cd0e7fff9722d9a3289997f54c0944f183b6) | Δ prove.yml | Esegui le prove di recupero impostazioni in CI |
| [72e441e3](https://github.com/xeenz99/MyCinema/commit/72e441e3e25bbac533475520ac2d8ae28b38fe86) | Δ prove.yml | Aggiungi il controllo SQLite alla suite automatica |
| [934bf67d](https://github.com/xeenz99/MyCinema/commit/934bf67d49a4833300f6a4af395d7733cc392d3f) | Δ prove.yml | Integra le prove del ripristino protetto nella CI |
| [144e208c](https://github.com/xeenz99/MyCinema/commit/144e208cdaf6da0c48f8f4cd463d9bcef6e30306) | Δ prove.yml | Aggiunge interruzione cooperativa ai trasferimenti ADB |
| [88899578](https://github.com/xeenz99/MyCinema/commit/88899578de4bae550e4d691733cef6830a3c884a) | Δ prove.yml | Gestisce la chiusura ordinata dei thread UI |
| [1f58d410](https://github.com/xeenz99/MyCinema/commit/1f58d410b39f7dbed23c3b7aa94a22384d7e0ab1) | Δ installer.yml, Δ prove.yml | Esegui solo test pertinenti e limita la build installer |
| [8f858f31](https://github.com/xeenz99/MyCinema/commit/8f858f317a5aadc6cfecb6ece3aec10f68f47a27) | Δ prove.yml | Rendi robusta la selezione dei test CI |
| [6a06c6ff](https://github.com/xeenz99/MyCinema/commit/6a06c6ffe39b62286c3ab36d9ed9945265622e9f) | Δ prove.yml | Gestisci suite completa per dipendenze e test e conserva riepilogo CI |
| [a3c9d5af](https://github.com/xeenz99/MyCinema/commit/a3c9d5af9d6d3e9fa2957a60053224bb1be0c8c7) | Δ prove.yml | Correggi selezione condizionale dei test CI |
| [d42be616](https://github.com/xeenz99/MyCinema/commit/d42be61657bce7aed1c997e6a64a16ba151423aa) | Δ prove.yml | Aggiungi test di regressione per moduli core non classificati |
| [c76db835](https://github.com/xeenz99/MyCinema/commit/c76db835ea15b52718ec2d499d12f04400c28758) | Δ prove.yml | Correggi selezione delle prove mirate e suite completa |
| [b88435ba](https://github.com/xeenz99/MyCinema/commit/b88435ba9a4d55287c68e34a46c7d75ea0914bd1) | Δ installer.yml | Esegui installer solo su tag release o richiesta manuale |
| [1bdec50e](https://github.com/xeenz99/MyCinema/commit/1bdec50eb536e08a214f4248848a50761dbc6821) | Δ prove.yml | Rendi sicura la selezione delle prove sui moduli core |
| [8b24bfac](https://github.com/xeenz99/MyCinema/commit/8b24bfac21b03f42d08cb87a2d5c8abe13fdca4c) | Δ prove.yml | Correggi rilevamento dei moduli core non classificati |
| [e9f069c2](https://github.com/xeenz99/MyCinema/commit/e9f069c2f857b6a0c1428329a1d3f9360e879c43) | Δ prove.yml | Correggi rilevamento della modifica al workflow |
| [ca65b218](https://github.com/xeenz99/MyCinema/commit/ca65b218ae6ca7ef629c29e97f126fd21b11a011) | Δ prove.yml | Evita suite completa quando cambia solo il workflow |
| [fdc749fe](https://github.com/xeenz99/MyCinema/commit/fdc749fea7bcad00833da6aefee84c3f1a96edb5) | Δ prove.yml | Aggiunge test mirati alla soglia pulizia episodi |
| [beb7f93b](https://github.com/xeenz99/MyCinema/commit/beb7f93bfee244cc67731c4ff85ce7fd71ecee68) | Δ prove.yml | Classifica le prove pulizia come test mirati |
| [85ca6331](https://github.com/xeenz99/MyCinema/commit/85ca63315d2e7133a4ebc1ab3af8ead429a58486) | Δ prove.yml | Corregge selezione test mirati pulizia automatica |
| [2512f528](https://github.com/xeenz99/MyCinema/commit/2512f528e2deb0d69c6d6ec93dc9b37f58cac3e5) | Δ prove.yml | Completa riconoscimento del test pulizia mirata |
| [9ac5b3f6](https://github.com/xeenz99/MyCinema/commit/9ac5b3f6c1b32e982bc371fa95d103a54e21dc90) | Δ prove.yml | Ripara workflow e prove mirate pulizia episodi |
| [b5d7bd83](https://github.com/xeenz99/MyCinema/commit/b5d7bd836cd74c275e2956a2fe0563721224cbaa) | Δ prove.yml | Arresta in sicurezza i trasferimenti della Raccolta |
| [f9b72b9a](https://github.com/xeenz99/MyCinema/commit/f9b72b9a6b1171998f094d7f2a49dbcaf2bb5a5e) | Δ prove.yml | Ripulisce il workflow e aggiunge prove Raccolta |
| [eface7c3](https://github.com/xeenz99/MyCinema/commit/eface7c3f834b7f3e41c0685c821289814a828f7) | − installer.yml, − prove.yml | Rende immediata la ripresa dei trasferimenti interrotti |
| [7cf1e52c](https://github.com/xeenz99/MyCinema/commit/7cf1e52c4331fc31978b06a42b1a9046ac42e447) | + installer.yml, + prove.yml | Ripristina i file del progetto e conserva la ripresa della Raccolta |
| [6a8ed573](https://github.com/xeenz99/MyCinema/commit/6a8ed5731091c3673c1f72dc09da09741763acca) | Δ prove.yml | Separa i test di ciclo vita da quelli della Raccolta |
| [897846d6](https://github.com/xeenz99/MyCinema/commit/897846d64e32c7c967a975f7bb9a1a2f37f2757b) | Δ prove.yml | Corregge il filtro delle prove di ciclo vita |
| [5a651950](https://github.com/xeenz99/MyCinema/commit/5a651950dfc9202ba35ca150b862e4d14a3da18d) | Δ prove.yml | Ripristina il workflow e separa le prove di ciclo vita |
| [560ee9a5](https://github.com/xeenz99/MyCinema/commit/560ee9a51247e54e3b32702ca04f8b955aa0d3f0) | Δ prove.yml | Interrompe la correzione automatica delle sigle alla chiusura |
| [5fe83439](https://github.com/xeenz99/MyCinema/commit/5fe8343907806f7986f0176a917d89316ef4f909) | Δ prove.yml | Corregge il filtro delle prove di ciclo di vita |
| [5dbb1a06](https://github.com/xeenz99/MyCinema/commit/5dbb1a06a6648c13c95b037a5e191785b2cf7554) | Δ prove.yml | Completa la condizione del filtro lifecycle |
| [38144276](https://github.com/xeenz99/MyCinema/commit/38144276ffd3e34bb371e354ce88714e262ba12e) | Δ prove.yml | Riattiva le prove quando cambia il workflow |
| [37587634](https://github.com/xeenz99/MyCinema/commit/375876342a3d2e5dcf9f99e1f7c98a6cc6181bf8) | + prove-ciclo-vita.yml | Arresta in sicurezza le manutenzioni Jellyfin alla chiusura |
| [1cf1e299](https://github.com/xeenz99/MyCinema/commit/1cf1e299de80a44d3613fc20e4a2d90a212ae5ed) | Δ prove-ciclo-vita.yml | Rende interrompibili anche le richieste di supporto alle saghe |
| [bb0f0188](https://github.com/xeenz99/MyCinema/commit/bb0f0188c7a500f988c609b625c5aeda80da3db6) | Δ prove-ciclo-vita.yml | Interrompe in sicurezza i backup automatici alla chiusura |
| [14054d19](https://github.com/xeenz99/MyCinema/commit/14054d191f35a6bb7ef20a1251bba67cea4e94f6) | Δ prove-ciclo-vita.yml | Interrompe il monitoraggio ADB alla chiusura |
| [d19e2e85](https://github.com/xeenz99/MyCinema/commit/d19e2e8513452319b28b12261f622c2caae608b2) | Δ prove-ciclo-vita.yml | Interrompe la verifica dei nomi alla chiusura dell'anteprima |
| [6d574d15](https://github.com/xeenz99/MyCinema/commit/6d574d1518773226afbfd48be5790a159e8b1446) | Δ prove-ciclo-vita.yml | Interrompe il backup manuale alla chiusura |
| [292c69cc](https://github.com/xeenz99/MyCinema/commit/292c69cca58d4896d729d3df9f4a18fc52627a40) | Δ prove-ciclo-vita.yml | Limita la cache SQLite in memoria con LRU |
| [1dd85980](https://github.com/xeenz99/MyCinema/commit/1dd8598058ce982bc55b6e9c472c79edfa608da4) | Δ prove-ciclo-vita.yml | Esegui le prove dedicate alla cache SQLite |
| [7fa52edd](https://github.com/xeenz99/MyCinema/commit/7fa52edde93b8cc51e8277480be104b6f1692f7d) | Δ prove-ciclo-vita.yml | Limita la dimensione dei registri diagnostici |
| [36824eb7](https://github.com/xeenz99/MyCinema/commit/36824eb722be89d3bd3d6cfb0f1346f945069fcc) | Δ prove-ciclo-vita.yml | Aggiunge monitoraggio leggero delle risorse del PC |
| [91bfa6a6](https://github.com/xeenz99/MyCinema/commit/91bfa6a6a8db5f1179796e47e1642d8e57b92f4d) | Δ prove-ciclo-vita.yml | Attiva prove ciclo vita per helper timer |
| [c22a2a23](https://github.com/xeenz99/MyCinema/commit/c22a2a230ad6b2467a1210f5fca9b87fc9242b73) | Δ prove-ciclo-vita.yml | Aggiunge il modulo sottotitoli ai controlli mirati |
| [2b2792f9](https://github.com/xeenz99/MyCinema/commit/2b2792f95f3c39d4b96af5ec63309edcbd90e90b) | Δ prove-ciclo-vita.yml | Compila anche il modulo Tailscale nei test mirati |
| [58550860](https://github.com/xeenz99/MyCinema/commit/585508609e764b645ab91e0e651b7700bb91192d) | Δ prove-ciclo-vita.yml | Include il listener in compilazione e controlli mirati |
| [fb639cf9](https://github.com/xeenz99/MyCinema/commit/fb639cf93048641895374e20cb710a47a88d3a6c) | Δ prove-ciclo-vita.yml | Include l'osservatore raccolta nei controlli mirati |
| [2ffc702d](https://github.com/xeenz99/MyCinema/commit/2ffc702daf37ce9d0bbb221bf40065e7397d909d) | Δ prove-ciclo-vita.yml | Attiva i test mirati per osservatore e processi raccolta |
| [ba75d067](https://github.com/xeenz99/MyCinema/commit/ba75d0677b7f81a24bff73c8367f65b792ec5ee9) | Δ prove-ciclo-vita.yml | Aggiunge notifiche e raccolta telefono ai test mirati |
| [b9967328](https://github.com/xeenz99/MyCinema/commit/b996732872b73004a3fd751a5c695ff7a7aa8142) | Δ prove-ciclo-vita.yml | Include il controllo disco nei test di chiusura |
| [823a0dbe](https://github.com/xeenz99/MyCinema/commit/823a0dbe23b13c4c7db0bcd893d407e413d0c073) | Δ prove-ciclo-vita.yml | Protegge il salvataggio delle correzioni manuali |
| [14a77301](https://github.com/xeenz99/MyCinema/commit/14a773019d65e3e68ee14e78677442e64e589231) | Δ prove-ciclo-vita.yml | Arresta i worker e testa il ripristino SQLite |
| [46409cff](https://github.com/xeenz99/MyCinema/commit/46409cfffbd78a72f290288e575b7f34a674a728) | Δ prove-ciclo-vita.yml | Aggiunge il monitoraggio risorse al centro controllo server |
| [a47101ff](https://github.com/xeenz99/MyCinema/commit/a47101ffb8bb710e7e37323806a562dceab48e12) | Δ prove-ciclo-vita.yml | Verifica la sintassi JavaScript nei test mirati |
| [1e1aa971](https://github.com/xeenz99/MyCinema/commit/1e1aa9717e5805e8040ec1d87ae389c2c4ddf7fc) | Δ prove-ciclo-vita.yml | Aggiunge diagnostica leggibile al centro controllo server |
| [a563eab7](https://github.com/xeenz99/MyCinema/commit/a563eab7692f25f9abc8b499147a96269be795b9) | + prove-affidabilita-dati.yml | Aggiunge audit completo affidabilita dei dati |
| [ba018413](https://github.com/xeenz99/MyCinema/commit/ba0184137ae63a2b4e9db55a3a7949b972be202e) | Δ prove-ciclo-vita.yml | Adatta l'interfaccia cinematografica agli schermi piccoli |
| [a3df2cc2](https://github.com/xeenz99/MyCinema/commit/a3df2cc29cc1e006aed49c7a6fdebff343a00eeb) | Δ prove-ciclo-vita.yml | Migliora la vetrina cinematografica della Home |
| [d3ca80b8](https://github.com/xeenz99/MyCinema/commit/d3ca80b83b6467813daf211602fade4099afb20b) | Δ prove-ciclo-vita.yml | Aggiunge prove di accessibilità alle schede serie |
| [1902e8ec](https://github.com/xeenz99/MyCinema/commit/1902e8ec1da2255e1c5eae84b396f1d648acd479) | Δ prove-ciclo-vita.yml | Aggiunge analisi sicura dello spazio della libreria |
| [68b031d9](https://github.com/xeenz99/MyCinema/commit/68b031d9e521c0a6b7dc600618981bfbab6cf49a) | Δ prove-ciclo-vita.yml | Aggiunge prove di sicurezza al server web locale |
| [49cae3dd](https://github.com/xeenz99/MyCinema/commit/49cae3dddede1cc11ff2e884da44142ffc11c66a) | Δ prove.yml | Semplifica i filtri di avvio del workflow generale |
| [c5c068bb](https://github.com/xeenz99/MyCinema/commit/c5c068bbf61eb6d645d504de4a664c1accf617c0) | Δ prove.yml | Rende esplicito il trigger del workflow generale |
| [28c3c998](https://github.com/xeenz99/MyCinema/commit/28c3c9980a66657cf3a0959a8ada6253decfb1e7) | + diagnosi.yml | Aggiunge una prova minima di avvio GitHub Actions |
| [df206179](https://github.com/xeenz99/MyCinema/commit/df20617989ed9b6f3727d7bc29afb93c859aee79) | Δ diagnosi.yml | Aggiunge la diagnosi automatica della sintassi GitHub Actions |
| [9eae463c](https://github.com/xeenz99/MyCinema/commit/9eae463c80128cfe8bd5b28a6d3a9c038e296bbc) | Δ prove.yml | Rimuove il blocco duplicato che rendeva invalido il workflow |
| [5a14d8ee](https://github.com/xeenz99/MyCinema/commit/5a14d8ee0ed8502be40ea58b3793503f1aaabd56) | Δ prove.yml | Esegue un controllo mirato quando cambia la pipeline |
| [18036a76](https://github.com/xeenz99/MyCinema/commit/18036a763dc0461eb8bfb4ce00a7dd93c2685516) | Δ prove.yml | Rimuove la seconda copia e chiude correttamente il workflow |
| [684e685c](https://github.com/xeenz99/MyCinema/commit/684e685c735a73f0c06c5841c93da25bf784ca20) | Δ prove.yml | Corregge il selettore dei test quando cambia il workflow |
| [ce65d3b9](https://github.com/xeenz99/MyCinema/commit/ce65d3b9d56134e47f86a680e33473eee6d0af6e) | Δ diagnosi.yml | Estende il controllo di sintassi a tutti i workflow |
| [45ad8d8a](https://github.com/xeenz99/MyCinema/commit/45ad8d8aaeac1bb72acfd4b47e37db6fea4cbf34) | Δ prove.yml | Limita i trigger ai file applicativi e ai workflow |
| [724fd23e](https://github.com/xeenz99/MyCinema/commit/724fd23e9446152c75f03718ea8c680b52a712cd) | Δ diagnosi.yml | Limita la diagnostica alle modifiche dei workflow |
| [a8e52e00](https://github.com/xeenz99/MyCinema/commit/a8e52e00f6d72aa1f3a3765e4d7f418e444eaf08) | Δ installer.yml | Impedisce alle beta di pubblicare release ufficiali |
| [c20d0173](https://github.com/xeenz99/MyCinema/commit/c20d0173e25911ec1f2443b1f0c61a885d533708) | Δ installer.yml | Verifica automaticamente le modifiche alla configurazione installer |
| [7188ad52](https://github.com/xeenz99/MyCinema/commit/7188ad5235728219653bc8a1b1f399b43d1f4d61) | Δ installer.yml | Verifica l'installer quando cambia il programma |
| [c3415575](https://github.com/xeenz99/MyCinema/commit/c3415575e57ee9cf5c93dab669bb095c49730000) | Δ installer.yml | Conserva i log quando fallisce la prova dell'app compilata |
| [0ba234d0](https://github.com/xeenz99/MyCinema/commit/0ba234d0c2b97f7e94823f2b194b712445318d18) | Δ installer.yml | Corregge il percorso degli artefatti diagnostici |
| [60b45dad](https://github.com/xeenz99/MyCinema/commit/60b45dad896c9768a190e0462689dfa7f9f5b248) | Δ prove.yml | Corregge il test selettori e il filtro delle prove UI |
| [0cfbb22d](https://github.com/xeenz99/MyCinema/commit/0cfbb22dd0d3416056450b4364e0b9acb226d3e0) | + prove-ui-once.yml | Aggiunge una verifica visiva una tantum della nuova UI |
| [e304184b](https://github.com/xeenz99/MyCinema/commit/e304184bc62c0159b0cba08704c17b8a7483c735) | Δ installer.yml | Verifica anche l'avvio reale della nuova grafica nell'installer |
| [524b7e8d](https://github.com/xeenz99/MyCinema/commit/524b7e8dffa40b807094109a620d92d273b58e8c) | Δ installer.yml | Acquisisce la finestra reale della nuova grafica nei test installer |
| [bf2908ec](https://github.com/xeenz99/MyCinema/commit/bf2908ecbcff1524a76b5d31a88ff4883078c7b3) | Δ installer.yml | Corregge l'indentazione del test finestra nell'installer |
| [4b508f1e](https://github.com/xeenz99/MyCinema/commit/4b508f1e9fe59cab4f920f9cce87aadf7e0f0198) | Δ prove-ui-once.yml | Rende ripetibile la verifica visiva dopo correzioni UI |
| [1903860a](https://github.com/xeenz99/MyCinema/commit/1903860a8df3017edf211aa4c4fed88e8b9fa65f) | Δ prove-ui-once.yml | Rende ripetibile la verifica visiva completa della nuova UI |
| [934e01ce](https://github.com/xeenz99/MyCinema/commit/934e01ce9c84ae1ae6db6131cbf4b399bf76b066) | − prove-ui-once.yml | Rimuove il workflow temporaneo di verifica UI |
| [73489cd8](https://github.com/xeenz99/MyCinema/commit/73489cd8a24368463b02539b32c20543e664a173) | Δ installer.yml | Pubblica release soltanto da tag stabile |
| [58b39aa8](https://github.com/xeenz99/MyCinema/commit/58b39aa8a210f9f87aeb010d830b3802079c42fe) | Δ prove.yml | Esegue la verifica visiva quando cambia il test UI |
| [9bacf149](https://github.com/xeenz99/MyCinema/commit/9bacf14900b73522fc353cf4e86e3e9138b947bc) | Δ prove.yml | Ripara il selettore delle prove visive nel workflow |
| [759751e5](https://github.com/xeenz99/MyCinema/commit/759751e56ff81ffec563ffa3a42f0b1c22360855) | Δ prove.yml | Ripara il workflow prove e rimuove le copie duplicate |
| [1748b012](https://github.com/xeenz99/MyCinema/commit/1748b01203cbd0c15a34dcb1faa4c4c59ae4f111) | Δ prove.yml | Completa la regola PowerShell delle prove visive |
| [602a4819](https://github.com/xeenz99/MyCinema/commit/602a4819c2b066624e4e658b7966bcef963d24ab) | Δ prove.yml | Rimuove la riga duplicata nel selettore delle prove |
| [c8371aef](https://github.com/xeenz99/MyCinema/commit/c8371aef2b29cab2d70774e5edc1875e0daae295) | Δ prove.yml | Esegue gli screenshot quando cambiano i controlli responsive |
| [a1181f00](https://github.com/xeenz99/MyCinema/commit/a1181f000df36e19e91f98813d4fef98bdd1fb75) | Δ prove.yml | Ripara il selettore dei test visuali e rimuove la coda duplicata |
| [3d387120](https://github.com/xeenz99/MyCinema/commit/3d3871202dd49f56604453c7a534d9dd08aa9607) | Δ prove.yml | Ripristina il flag giro e abilita le prove visuali sui workflow |
| [7c9eb9a0](https://github.com/xeenz99/MyCinema/commit/7c9eb9a019d32c08a30b5cb1cbe8426d5c6dcc57) | Δ prove.yml | Corregge il blocco PowerShell dei controlli e ripulisce il workflow |
| [5bee4efe](https://github.com/xeenz99/MyCinema/commit/5bee4efe19a39c6be145959978b49f0ea7a926c7) | Δ prove-ciclo-vita.yml | Aggiunge statistiche di visione precise per giorno e periodo |
| [11e9b03c](https://github.com/xeenz99/MyCinema/commit/11e9b03ce7035e3814ea6b0e1c1daf1d63b40ad7) | Δ prove-ciclo-vita.yml | Aggiunge archivio credenziali protetto da Windows DPAPI |
| [31cb6797](https://github.com/xeenz99/MyCinema/commit/31cb6797e31ffd9a8b1c7e9e76928e682e288538) | Δ prove-ciclo-vita.yml | Integra le prove DPAPI nel workflow di ciclo vita |
| [56b90edd](https://github.com/xeenz99/MyCinema/commit/56b90edd0e1391e7a9a76452c65a34fe6c488b22) | Δ prove-ciclo-vita.yml | Aggiunge il registro locale dei profili Jellyfin |
| [250fb8f4](https://github.com/xeenz99/MyCinema/commit/250fb8f4c53e1b3280dc020895d5024aa1080eed) | Δ prove.yml | Rende affidabile il trascinamento e corregge il gate del workflow |
| [78a33fe1](https://github.com/xeenz99/MyCinema/commit/78a33fe1c7323a6f768b7c1801bd860dda9226f3) | Δ prove.yml | Esegue la prova finestra quando cambia la barra superiore |
| [41979792](https://github.com/xeenz99/MyCinema/commit/419797920993f6821b5efd9b028bcd2d25d71ad6) | Δ prove.yml | Ripristina il workflow prove e attiva il test mirato della finestra |
| [e99824b0](https://github.com/xeenz99/MyCinema/commit/e99824b013ff9796ab0c78882e8694d9cba9089c) | Δ prove.yml | Aggiunge diagnosi dettagliata alla prova della finestra |
| [17e9ca47](https://github.com/xeenz99/MyCinema/commit/17e9ca47e53ddb213fffd4a9a11ac54b6aed2c7a) | Δ prove.yml | Integra le prove di isolamento profili nel controllo lifecycle |
| [4e30b951](https://github.com/xeenz99/MyCinema/commit/4e30b951dd67ba2290a638cf0b16b81058c88eb1) | Δ prove-ciclo-vita.yml | Separa i dati personali dei profili senza migrare il profilo esistente |
| [3864419c](https://github.com/xeenz99/MyCinema/commit/3864419c3c95017149ac6c05659514e5a3b54a54) | Δ prove-ciclo-vita.yml | Aggiunge i test dei percorsi personali alla suite lifecycle |
| [08ce82fc](https://github.com/xeenz99/MyCinema/commit/08ce82fca4e55bf1106641db1f254c62bc11476a) | Δ prove-ciclo-vita.yml | Corregge la sintassi YAML del workflow profili |
| [50a2bdbd](https://github.com/xeenz99/MyCinema/commit/50a2bdbd0d276c8871059d5dc01156aea008b1e0) | Δ prove-ciclo-vita.yml | Integra le prove di autenticazione Jellyfin per profilo |
| [537ad819](https://github.com/xeenz99/MyCinema/commit/537ad81986e9094833f8f52c2b422d885dbb4166) | Δ prove-ciclo-vita.yml | Corregge la sintassi YAML del workflow autenticazione profili |
| [85c6ab4d](https://github.com/xeenz99/MyCinema/commit/85c6ab4d56d033f566d850b9bf6067d492695376) | Δ prove-ciclo-vita.yml | Integra lo stato pulizia profilo nei controlli automatici |
| [560fee99](https://github.com/xeenz99/MyCinema/commit/560fee994b2ce9f84a4a39d70057001bf2d55d22) | Δ prove-ciclo-vita.yml | Integra sonno.json nelle prove automatiche dei profili |
| [57857466](https://github.com/xeenz99/MyCinema/commit/57857466f6e170aa5f2bac27e5bf0794a14d79ea) | Δ prove-ciclo-vita.yml | Integra le preferenze per profilo nei controlli lifecycle |
| [eae5311d](https://github.com/xeenz99/MyCinema/commit/eae5311d27c5ac0c3687f15bb9c57f4947e34234) | Δ prove.yml | Collega i test UI dei profili alle prove mirate Windows |
| [6b613d4d](https://github.com/xeenz99/MyCinema/commit/6b613d4d036a562475b3cef120445d68125209eb) | Δ prove-ciclo-vita.yml | Esegue le prove UI del cambio profilo su Windows |
| [97a4ea41](https://github.com/xeenz99/MyCinema/commit/97a4ea41ea65687c1bae19447ca75b0cf4dd1517) | Δ prove.yml | Collega la UI profili alle prove mirate Windows |
| [40dfb61e](https://github.com/xeenz99/MyCinema/commit/40dfb61eab4eb5d5b0da50f3878aec763c0897a9) | Δ prove.yml | Attiva le prove di migrazione profili quando cambia il relativo motore |
| [b8b9cde7](https://github.com/xeenz99/MyCinema/commit/b8b9cde7ed618b65c2eb298fd2eecedee2cd896c) | Δ installer.yml | Compila launcher versionato e testa prima dell'installer |
| [505ac387](https://github.com/xeenz99/MyCinema/commit/505ac38705ff0d73a02267b49b1eab09290eb1de) | Δ installer.yml | Avviatore senza console e --onedir (P0-4) |
| [81f2f79c](https://github.com/xeenz99/MyCinema/commit/81f2f79cd1c1f3486be6dc18e9d1d244921124a0) | + prove-avviatore.yml | Prove su Windows con eseguibili reali dell'avviatore e installer |
| [885ad841](https://github.com/xeenz99/MyCinema/commit/885ad841d415297ae56e4631264c354667eec29c) | Δ prove-avviatore.yml | Prove avviatore: l'elenco dei log resta un array anche con una sola riga |
| [159dcf48](https://github.com/xeenz99/MyCinema/commit/159dcf4888aed0974d996e741259fbf63df5ac19) | Δ prove-avviatore.yml | Ritorno alla versione precedente: programma, dati e pulizia versioni |
| [549125ca](https://github.com/xeenz99/MyCinema/commit/549125ca6c651c3e963b14f370a0f3d03f66959b) | Δ installer.yml | 1.7.9: preparazione rilascio stabile intermedio (avviatore, rollback, protezione dati) |
| [f442afce](https://github.com/xeenz99/MyCinema/commit/f442afce411f1ab4dec2545de4ed3486030abe40) | Δ prove-avviatore.yml | Avviatore: una versione scartata si riprova davvero dopo la reinstallazione |
| [0d720d68](https://github.com/xeenz99/MyCinema/commit/0d720d6854d0411118606a470f011550d924ed0e) | Δ prove.yml | Prove MyCinema: la suite completa esegue di nuovo le 27 prove generali |
| [a0ffbae0](https://github.com/xeenz99/MyCinema/commit/a0ffbae0dd06a8e659bff25874790171d6f55948) | Δ installer.yml, Δ prove-avviatore.yml | Prove installer: aspetto solo l'installer, non il programma che avvia (con tempo massimo) |
| [7da7ae15](https://github.com/xeenz99/MyCinema/commit/7da7ae154a103a65fc903bcb7e1dbf5c6727b4e4) | Δ installer.yml | Prove installer: il registro dell'avviatore può non esistere (nessun problema) |
| [a996de6e](https://github.com/xeenz99/MyCinema/commit/a996de6ee0675ebf195dfdb60930000a738ad00c) | Δ installer.yml | Installer: allega l'installer anche a una release creata a mano dal sito senza file |
| [4e69fb6e](https://github.com/xeenz99/MyCinema/commit/4e69fb6e87a8833d6ff72feea943154cbd67d006) | Δ installer.yml, Δ prove-avviatore.yml | 1.7.11: la vecchia installazione piatta non si apre più per sbaglio |
| [5bf8281e](https://github.com/xeenz99/MyCinema/commit/5bf8281ee0f88077073f22162bc590f35930f448) | Δ installer.yml | Installer: opzione «pubblica_versione» + «commit» per pubblicare dal workflow |
| [53b88b2c](https://github.com/xeenz99/MyCinema/commit/53b88b2c8d76da08e831a372a67fcb2a306c4617) | Δ installer.yml | Installer: sintassi PowerShell nel messaggio di versione diversa |
| [5768e606](https://github.com/xeenz99/MyCinema/commit/5768e6069471598f561d22f294865c06dc68293e) | Δ installer.yml | Annulla "Installer: sintassi PowerShell nel messaggio di versione diversa" |
| [1039ff7c](https://github.com/xeenz99/MyCinema/commit/1039ff7c724338b444fbb136bb6bf7dbb9e4d77b) | Δ installer.yml | Installer: tolta l'opzione «pubblica_versione» (GitHub non permette al workflow di creare la release: 403) |
| [1dbe03c5](https://github.com/xeenz99/MyCinema/commit/1dbe03c53f8a3a32e5aa37c96ff6b801e2ac7afe) | Δ prove.yml | Pagina attore: solo ruoli veri, divisi fra protagonista, altri ruoli e regia; prove unitarie tutte nella CI |
| [b21be6f6](https://github.com/xeenz99/MyCinema/commit/b21be6f6e2786878cf3fac70b88543eb1c4baba6) | Δ installer.yml | Passa a Inno Setup la versione Windows numerica |
| [ce3af8ae](https://github.com/xeenz99/MyCinema/commit/ce3af8aebcaa338d9b34d907366851b7a749dc1d) | Δ installer.yml | Corregge pubblicazione installer nelle beta |
| [b66df3cf](https://github.com/xeenz99/MyCinema/commit/b66df3cfce97ec7378cff1ddc57cf5aa979197ff) | Δ installer.yml | Corregge pubblicazione installer nelle beta |
| [8716f798](https://github.com/xeenz99/MyCinema/commit/8716f798d5c7b3cd7512f1cbb50ae2305695a2e0) | Δ prove.yml | Stabilizza prova finestra e riduce misure responsive CI |
| [b6aa8ee9](https://github.com/xeenz99/MyCinema/commit/b6aa8ee98843917f7b8ebfa65dd72fd8828332d2) | Δ prove.yml | Integra prove sicurezza Tailscale e PWA nel workflow web |
| [d05364ae](https://github.com/xeenz99/MyCinema/commit/d05364aed99aabe32499c35ed023652fb5c7865d) | Δ prove.yml | Completa selettore e gate delle prove web Tailscale |
| [192f5c31](https://github.com/xeenz99/MyCinema/commit/192f5c31948786205daf8f443b39261c61cddf9f) | Δ prove.yml | Integra le prove HTTPS nel workflow senza cambiare il resto della CI |
| [15ca1763](https://github.com/xeenz99/MyCinema/commit/15ca1763739b2c91880f523ec0086fc2199e0823) | Δ prove.yml | Integra le prove della pagina Generi nel workflow web |
| [55861c50](https://github.com/xeenz99/MyCinema/commit/55861c507884587d6812bd31a9d76fc9ca734ce4) | Δ prove.yml | Correzioni tecniche beta.3: rollback, installer e cache Home |
| [8a7fa8f0](https://github.com/xeenz99/MyCinema/commit/8a7fa8f0f6bc6b590aa7e6cab6cd6f666d752884) | Δ prove.yml | Rende ripetibile la prova di ripiego e corregge il gate CI tecnico |
| [9e3580aa](https://github.com/xeenz99/MyCinema/commit/9e3580aa42e5ab794c4a74384c3720790ab519c4) | Δ prove.yml | Evita dipendenze dal contenitore UI nel calcolo aggiunto della scheda serie |
| [3acdb8a5](https://github.com/xeenz99/MyCinema/commit/3acdb8a5c3a3be36fb3fa8a0d6e6e02ca44ee026) | Δ prove.yml | Integrare nel ramo int3 le correzioni tecniche preparate su chatgpt/tecnico |
| [1513d5be](https://github.com/xeenz99/MyCinema/commit/1513d5beab47cfeafd8d7c6bddb52ee15a220925) | + apk.yml | App Android (APK) di MyCinema: contenitore WebView con luminosità, volume, schermo acceso, schermo intero e PiP veri |
| [d98b441b](https://github.com/xeenz99/MyCinema/commit/d98b441b86b8e62e3eee8ede8f4eac9df6ce21c0) | Δ apk.yml | App Android: usa l'SDK già presente sul runner (setup-android falliva) |
| [98c7a6b0](https://github.com/xeenz99/MyCinema/commit/98c7a6b00290b6ec1ae96632878c04230e8b13d5) | Δ apk.yml, Δ installer.yml, Δ prove.yml, + pubblica-beta.yml | Proteggi i registri e vincola la beta.11 al collaudo Windows di entrambi i pacchetti |
| [b339beb0](https://github.com/xeenz99/MyCinema/commit/b339beb00053e77412c048303dd66bf1b683090b) | Δ pubblica-beta.yml | Rendi ripetibile la migrazione interrotta e verifica Issues e controlli prima della beta |
| [f6b4c095](https://github.com/xeenz99/MyCinema/commit/f6b4c0958fa23e1cabcd3807f68fbd4979477584) | Δ pubblica-beta.yml | Includi le prove per PC, telefono e TV e controlla le note della beta.11 |
| [c9d02b68](https://github.com/xeenz99/MyCinema/commit/c9d02b68e5ce69ddb7baf74c1b41f2aeb8bad786) | Δ installer.yml | Collauda gli aggiornamenti dalla 1.7.9, dall’ultima stabile e dall’ultima beta |
| [139a1f80](https://github.com/xeenz99/MyCinema/commit/139a1f805216ed0623a7de4a6ca31f6d14c1cd03) | Δ prove.yml | Conserva i risultati come allegati di Actions senza riscrivere il ramo storico |
| [6f40cf72](https://github.com/xeenz99/MyCinema/commit/6f40cf7257ce6c4b6a141de37149358593e21c68) | Δ installer.yml | Verifica il riavvio reale della versione precedente quando la candidata manca sul runner |

## Cronologia dei commit

In ordine topologico, dai primi interventi sul ramo ai più recenti. Le date sono quelle registrate da Git.


### Interventi 1–100

| N. | Data | Commit | Scopo della modifica |
|---|---|---|---|
| 1 | 2026-12-13 | [d8e6dad5](https://github.com/xeenz99/MyCinema/commit/d8e6dad58a11fc797b64f0d65ff19ab3119d78bb) | docs: definisce roadmap di stabilità e sviluppo |
| 2 | 2026-12-13 | [a62e2b57](https://github.com/xeenz99/MyCinema/commit/a62e2b57e3d2977970e95f4539c4d2684f9d4a3e) | fix: non dichiarare riusciti i backup incompleti |
| 3 | 2026-12-13 | [d1e3beec](https://github.com/xeenz99/MyCinema/commit/d1e3beecd6a944a7c24b7145878e026bdfb91216) | test: aggiunge prove di regressione per backup |
| 4 | 2026-12-13 | [3ccebeb6](https://github.com/xeenz99/MyCinema/commit/3ccebeb6bf480fcabc2f2e219f60e1d572f0bdad) | docs: aggiorna avanzamento hardening backup |
| 5 | 2026-12-13 | [81cd1cd5](https://github.com/xeenz99/MyCinema/commit/81cd1cd55f1d23bc3aaee1684423beb80fe851f7) | ci: include le prove di integrità dei backup |
| 6 | 2026-12-13 | [93cf794c](https://github.com/xeenz99/MyCinema/commit/93cf794c0741763ca7aa75a4c9afa4dca6decd4c) | docs: corregge checklist della roadmap |
| 7 | 2026-12-13 | [25903b26](https://github.com/xeenz99/MyCinema/commit/25903b26bd0c1f58902c8f2c378173917708932c) | docs: sistema gli a capo nella roadmap |
| 8 | 2026-12-13 | [53ac669f](https://github.com/xeenz99/MyCinema/commit/53ac669fa41aaeb59bc663062f4a071edf26b481) | docs: registra la suite automatica di regressione |
| 9 | 2026-12-13 | [147dae87](https://github.com/xeenz99/MyCinema/commit/147dae87b41544a1939e5d277e08e7464864f9b8) | docs: registra copertura esistente di impostazioni e SQLite |
| 10 | 2026-12-13 | [aa5e4300](https://github.com/xeenz99/MyCinema/commit/aa5e4300268f681bc6ab74bc5aec9e00bdb4ab34) | Rendi il recupero delle impostazioni conservativo e atomico |
| 11 | 2026-12-13 | [1d598215](https://github.com/xeenz99/MyCinema/commit/1d598215f50caf1e69db0e6618f49e7549ffd8ea) | Recupera anche se il file impostazioni è assente |
| 12 | 2026-12-13 | [b3746aac](https://github.com/xeenz99/MyCinema/commit/b3746aac05104b2373815540dd81e30e65c6c4e9) | Aggiungi prove di recupero delle impostazioni |
| 13 | 2026-12-13 | [6b11cd0e](https://github.com/xeenz99/MyCinema/commit/6b11cd0e7fff9722d9a3289997f54c0944f183b6) | Esegui le prove di recupero impostazioni in CI |
| 14 | 2026-12-13 | [ed78b144](https://github.com/xeenz99/MyCinema/commit/ed78b1442540f457f612b45170f659cf1ccc7045) | Crea una copia iniziale recuperabile delle impostazioni |
| 15 | 2026-12-13 | [05edb252](https://github.com/xeenz99/MyCinema/commit/05edb252c2ddc773a78dc8683f169f4f0c2826f6) | Aggiungi diagnostica non distruttiva per SQLite |
| 16 | 2026-12-13 | [8f9bbfde](https://github.com/xeenz99/MyCinema/commit/8f9bbfde8d7614252aed0c94d38014473092a8ca) | Aggiungi prove di integrità SQLite |
| 17 | 2026-12-13 | [72e441e3](https://github.com/xeenz99/MyCinema/commit/72e441e3e25bbac533475520ac2d8ae28b38fe86) | Aggiungi il controllo SQLite alla suite automatica |
| 18 | 2026-12-13 | [2f4b8ea5](https://github.com/xeenz99/MyCinema/commit/2f4b8ea56121373c2d3fb78b834e1f0ce179f681) | Aggiorna la roadmap con le protezioni dati completate |
| 19 | 2026-12-13 | [3676745a](https://github.com/xeenz99/MyCinema/commit/3676745a77cc58f53947a9a040f7edcde73cf36b) | Precisa lo stato della verifica integrità dei backup |
| 20 | 2026-12-13 | [4a256a15](https://github.com/xeenz99/MyCinema/commit/4a256a152195493c9d7099d4cd12a81e227d5230) | Corregge il percorso di import nelle prove impostazioni |
| 21 | 2026-12-13 | [b557de03](https://github.com/xeenz99/MyCinema/commit/b557de03a33236c89f7cdc788fae6f97ff317780) | Corregge il percorso di import nelle prove SQLite |
| 22 | 2026-12-13 | [bdd162a6](https://github.com/xeenz99/MyCinema/commit/bdd162a6e6b33f111279f8a017bb1143885a4e66) | Rafforza salvataggio atomico e backup impostazioni |
| 23 | 2026-12-13 | [0c8e1503](https://github.com/xeenz99/MyCinema/commit/0c8e1503e15173c5fe2ec44916057739cc2a4134) | Rendi atomico il salvataggio delle voci SQLite |
| 24 | 2026-12-13 | [f6856d7f](https://github.com/xeenz99/MyCinema/commit/f6856d7f98a045594e5ba8a87e32971393e94ea8) | Aggiungi test rollback transazioni SQLite |
| 25 | 2026-12-13 | [2ad0050e](https://github.com/xeenz99/MyCinema/commit/2ad0050e0b23929d2067e2b9150468332eb147d0) | Correggi conteggio operazioni nel test SQLite |
| 26 | 2026-12-13 | [1e8ec933](https://github.com/xeenz99/MyCinema/commit/1e8ec93324d6750801c152079d5c9a91ecb33b9d) | Protegge il ripristino con verifica, staging e rollback |
| 27 | 2026-12-13 | [96afdd8e](https://github.com/xeenz99/MyCinema/commit/96afdd8e18ff5d17aa377a3499ed43d0eb95e080) | Aggiunge chiusura completa e invalidazione cache SQLite |
| 28 | 2026-12-13 | [eda00507](https://github.com/xeenz99/MyCinema/commit/eda00507a22116317788aa87f916af34b0be89b2) | Nasconde le copie di sicurezza dall'elenco dei backup ripristinabili |
| 29 | 2026-12-13 | [32d33782](https://github.com/xeenz99/MyCinema/commit/32d337822c3becae72e35556e4d14fe2eaf0e49b) | Aggiunge test per ripristino protetto e rollback |
| 30 | 2026-12-13 | [3c3aa9d8](https://github.com/xeenz99/MyCinema/commit/3c3aa9d876f3300ebe38ec2aa1990365f1b7ed04) | Invalida la cache impostazioni dopo il ripristino |
| 31 | 2026-12-13 | [41e9dc46](https://github.com/xeenz99/MyCinema/commit/41e9dc46c850d16a8d8b01b2b768ddcf2dae29a6) | Ricarica le impostazioni ripristinate prima della chiusura |
| 32 | 2026-12-13 | [98ca4087](https://github.com/xeenz99/MyCinema/commit/98ca408705cde4951620bcd18559567841c21c19) | Valida sovrapposizioni percorsi e integrità dello stato corrente |
| 33 | 2026-12-13 | [934bf67d](https://github.com/xeenz99/MyCinema/commit/934bf67d49a4833300f6a4af395d7733cc392d3f) | Integra le prove del ripristino protetto nella CI |
| 34 | 2026-12-13 | [d075b7c2](https://github.com/xeenz99/MyCinema/commit/d075b7c24141eb002b6c1b8de178bfdedc3e8ace) | Correggere la convalida dei percorsi di ripristino su unità diverse |
| 35 | 2026-12-13 | [a782c224](https://github.com/xeenz99/MyCinema/commit/a782c2241314e309b1cfebd9a53544bb3221ff3b) | Provare i percorsi di ripristino su unità Windows distinte |
| 36 | 2026-12-13 | [1e4cce45](https://github.com/xeenz99/MyCinema/commit/1e4cce45eebf446edcfefe8856a2ed1f47719d30) | Conservare le copie di sicurezza del ripristino durante la rotazione dei backup |
| 37 | 2026-12-13 | [9fc00d4d](https://github.com/xeenz99/MyCinema/commit/9fc00d4df749dcbf385f1cc8c0894c3983bcf356) | Verificare che la rotazione dei backup conservi le copie di sicurezza del ripristino |
| 38 | 2026-12-13 | [f0c01cb5](https://github.com/xeenz99/MyCinema/commit/f0c01cb5328bb06cca66eda7736eb77963ee85d6) | Conservare le impostazioni danneggiate prima del salvataggio diretto |
| 39 | 2026-12-13 | [b6ee2aa0](https://github.com/xeenz99/MyCinema/commit/b6ee2aa083447b63f846d358068f1513f508b8db) | Verificare che il salvataggio diretto conservi il JSON danneggiato |
| 40 | 2026-12-13 | [580ffed5](https://github.com/xeenz99/MyCinema/commit/580ffed5b9b83332a236d635d8ea1bac4b65e163) | Correggere la continuazione di riga nella prova di rotazione dei backup |
| 41 | 2026-12-13 | [144e208c](https://github.com/xeenz99/MyCinema/commit/144e208cdaf6da0c48f8f4cd463d9bcef6e30306) | Aggiunge interruzione cooperativa ai trasferimenti ADB |
| 42 | 2026-12-13 | [88899578](https://github.com/xeenz99/MyCinema/commit/88899578de4bae550e4d691733cef6830a3c884a) | Gestisce la chiusura ordinata dei thread UI |
| 43 | 2026-12-13 | [f5a7d366](https://github.com/xeenz99/MyCinema/commit/f5a7d366bda74648d9e7fd9769d55480f29c0324) | Corregge il percorso di import nei test ciclo vita |
| 44 | 2026-12-13 | [c184ad0c](https://github.com/xeenz99/MyCinema/commit/c184ad0c8fafc7ef64cefc19e85f5747086adda8) | Rendi interrompibili scansioni ADB e callback finestre secondarie |
| 45 | 2026-12-13 | [bf5323a4](https://github.com/xeenz99/MyCinema/commit/bf5323a4cb99b2afdbfcf0de8738e8eea622339e) | Correggi verifiche mock nei test di cancellazione ADB |
| 46 | 2026-12-13 | [1f58d410](https://github.com/xeenz99/MyCinema/commit/1f58d410b39f7dbed23c3b7aa94a22384d7e0ab1) | Esegui solo test pertinenti e limita la build installer |
| 47 | 2026-12-13 | [8f858f31](https://github.com/xeenz99/MyCinema/commit/8f858f317a5aadc6cfecb6ece3aec10f68f47a27) | Rendi robusta la selezione dei test CI |
| 48 | 2026-12-13 | [6a06c6ff](https://github.com/xeenz99/MyCinema/commit/6a06c6ffe39b62286c3ab36d9ed9945265622e9f) | Gestisci suite completa per dipendenze e test e conserva riepilogo CI |
| 49 | 2026-12-13 | [a3c9d5af](https://github.com/xeenz99/MyCinema/commit/a3c9d5af9d6d3e9fa2957a60053224bb1be0c8c7) | Correggi selezione condizionale dei test CI |
| 50 | 2026-12-13 | [d42be616](https://github.com/xeenz99/MyCinema/commit/d42be61657bce7aed1c997e6a64a16ba151423aa) | Aggiungi test di regressione per moduli core non classificati |
| 51 | 2026-12-13 | [c76db835](https://github.com/xeenz99/MyCinema/commit/c76db835ea15b52718ec2d499d12f04400c28758) | Correggi selezione delle prove mirate e suite completa |
| 52 | 2026-12-13 | [b88435ba](https://github.com/xeenz99/MyCinema/commit/b88435ba9a4d55287c68e34a46c7d75ea0914bd1) | Esegui installer solo su tag release o richiesta manuale |
| 53 | 2026-12-13 | [1bdec50e](https://github.com/xeenz99/MyCinema/commit/1bdec50eb536e08a214f4248848a50761dbc6821) | Rendi sicura la selezione delle prove sui moduli core |
| 54 | 2026-12-13 | [8b24bfac](https://github.com/xeenz99/MyCinema/commit/8b24bfac21b03f42d08cb87a2d5c8abe13fdca4c) | Correggi rilevamento dei moduli core non classificati |
| 55 | 2026-12-13 | [fab80e4b](https://github.com/xeenz99/MyCinema/commit/fab80e4b6698702863398b35683b4d66a4a63e00) | Rendi affidabile il rilevamento delle modifiche al workflow |
| 56 | 2026-12-13 | [e9f069c2](https://github.com/xeenz99/MyCinema/commit/e9f069c2f857b6a0c1428329a1d3f9360e879c43) | Correggi rilevamento della modifica al workflow |
| 57 | 2026-12-13 | [ca65b218](https://github.com/xeenz99/MyCinema/commit/ca65b218ae6ca7ef629c29e97f126fd21b11a011) | Evita suite completa quando cambia solo il workflow |
| 58 | 2026-12-13 | [0cc7fff4](https://github.com/xeenz99/MyCinema/commit/0cc7fff4ec48ca621265221c6493ab557af11043) | Arresta il monitor ADB insieme alla sincronizzazione |
| 59 | 2026-12-13 | [7a238de6](https://github.com/xeenz99/MyCinema/commit/7a238de6938ac1e41255fe2973a6ebbd053d31cd) | Aggiungi test per arresto monitor ADB |
| 60 | 2026-12-13 | [680e6e03](https://github.com/xeenz99/MyCinema/commit/680e6e03c3bf3ed95c5c8feaba02f3d38386304b) | Correggi test argomento seriale monitor ADB |
| 61 | 2026-12-13 | [b8d18113](https://github.com/xeenz99/MyCinema/commit/b8d18113b9c8cf1e5de393dd99fced86812f2fe2) | Ferma i lavori del guardiano alla chiusura |
| 62 | 2026-12-13 | [7daa9a00](https://github.com/xeenz99/MyCinema/commit/7daa9a009f007fe292f89283ae194e180c94e66c) | Arresta il guardiano streaming alla chiusura |
| 63 | 2026-12-13 | [75b7b194](https://github.com/xeenz99/MyCinema/commit/75b7b194ae34fb8b027217b7fc5beaf7cd4bb0aa) | Evita cicli sovrapposti del guardiano streaming |
| 64 | 2026-12-13 | [6bc99f5a](https://github.com/xeenz99/MyCinema/commit/6bc99f5a5a1bdaadc70266a9b23e80685b6f47ff) | Aggiunge test anti-sovrapposizione guardiano |
| 65 | 2026-12-13 | [9ca62367](https://github.com/xeenz99/MyCinema/commit/9ca623671a61a2cf2cd1075695b245d4b801e8c3) | Imposta soglia configurabile per pulizia episodi visti |
| 66 | 2026-12-13 | [fdc749fe](https://github.com/xeenz99/MyCinema/commit/fdc749fea7bcad00833da6aefee84c3f1a96edb5) | Aggiunge test mirati alla soglia pulizia episodi |
| 67 | 2026-12-13 | [beb7f93b](https://github.com/xeenz99/MyCinema/commit/beb7f93bfee244cc67731c4ff85ce7fd71ecee68) | Classifica le prove pulizia come test mirati |
| 68 | 2026-12-13 | [85ca6331](https://github.com/xeenz99/MyCinema/commit/85ca63315d2e7133a4ebc1ab3af8ead429a58486) | Corregge selezione test mirati pulizia automatica |
| 69 | 2026-12-13 | [2512f528](https://github.com/xeenz99/MyCinema/commit/2512f528e2deb0d69c6d6ec93dc9b37f58cac3e5) | Completa riconoscimento del test pulizia mirata |
| 70 | 2026-12-13 | [da42d75d](https://github.com/xeenz99/MyCinema/commit/da42d75df74bdaad36c8e562153fa7d9e6394709) | Verifica le protezioni della pulizia automatica |
| 71 | 2026-12-13 | [9ac5b3f6](https://github.com/xeenz99/MyCinema/commit/9ac5b3f6c1b32e982bc371fa95d103a54e21dc90) | Ripara workflow e prove mirate pulizia episodi |
| 72 | 2026-12-13 | [39c83e59](https://github.com/xeenz99/MyCinema/commit/39c83e59f208eb5586cb0507d13943117ade9e6d) | Corregge fixture delle prove pulizia episodi |
| 73 | 2026-12-14 | [b5d7bd83](https://github.com/xeenz99/MyCinema/commit/b5d7bd836cd74c275e2956a2fe0563721224cbaa) | Arresta in sicurezza i trasferimenti della Raccolta |
| 74 | 2026-12-14 | [f9b72b9a](https://github.com/xeenz99/MyCinema/commit/f9b72b9a6b1171998f094d7f2a49dbcaf2bb5a5e) | Ripulisce il workflow e aggiunge prove Raccolta |
| 75 | 2026-12-14 | [eface7c3](https://github.com/xeenz99/MyCinema/commit/eface7c3f834b7f3e41c0685c821289814a828f7) | Rende immediata la ripresa dei trasferimenti interrotti |
| 76 | 2026-12-14 | [7cf1e52c](https://github.com/xeenz99/MyCinema/commit/7cf1e52c4331fc31978b06a42b1a9046ac42e447) | Ripristina i file del progetto e conserva la ripresa della Raccolta |
| 77 | 2026-12-14 | [1ff7c5b1](https://github.com/xeenz99/MyCinema/commit/1ff7c5b1b334f21a0ee40fe4b1334fbd5e27a2f9) | Propaga lo stop anche alla conferma manuale della Raccolta |
| 78 | 2026-12-14 | [41dc64ec](https://github.com/xeenz99/MyCinema/commit/41dc64ec7b17615dfe011695473e83cf8cdc478a) | Interrompe la pulizia automatica quando MyCinema si chiude |
| 79 | 2026-12-14 | [e03ecc79](https://github.com/xeenz99/MyCinema/commit/e03ecc793b1cda0cfe5e659eaffd31c290756af7) | Arresta i lavori dell'archivio durante la chiusura |
| 80 | 2026-12-14 | [8c679d30](https://github.com/xeenz99/MyCinema/commit/8c679d306ed04b7fd6681bbfdf4449f15bf74634) | Protegge i worker delle pagine durante la chiusura |
| 81 | 2026-12-14 | [1d3417d2](https://github.com/xeenz99/MyCinema/commit/1d3417d2ecb9e8a4fbcf3b34af2fde2b8dbd830c) | Aggiunge prove per callback delle pagine |
| 82 | 2026-12-14 | [6a8ed573](https://github.com/xeenz99/MyCinema/commit/6a8ed5731091c3673c1f72dc09da09741763acca) | Separa i test di ciclo vita da quelli della Raccolta |
| 83 | 2026-12-14 | [897846d6](https://github.com/xeenz99/MyCinema/commit/897846d64e32c7c967a975f7bb9a1a2f37f2757b) | Corregge il filtro delle prove di ciclo vita |
| 84 | 2026-12-14 | [5a651950](https://github.com/xeenz99/MyCinema/commit/5a651950dfc9202ba35ca150b862e4d14a3da18d) | Ripristina il workflow e separa le prove di ciclo vita |
| 85 | 2026-12-14 | [41c381e4](https://github.com/xeenz99/MyCinema/commit/41c381e4c93586b007e982958cd1e60c0d5970ac) | Completa le prove delle callback pagina attiva |
| 86 | 2026-12-14 | [1aa70bc5](https://github.com/xeenz99/MyCinema/commit/1aa70bc542310d8e2b2a7fe86a5f613a0f496dc9) | Arresta i worker delle locandine alla chiusura |
| 87 | 2026-12-14 | [5880f912](https://github.com/xeenz99/MyCinema/commit/5880f912d9e3d503615016d6d87505703805a89d) | Protegge il completamento delle saghe durante la chiusura |
| 88 | 2026-12-14 | [9d731157](https://github.com/xeenz99/MyCinema/commit/9d731157650ccbb0579e59c3a3dba6039be7850b) | Aggiunge prove per arresto della creazione saghe |
| 89 | 2026-12-14 | [81fea160](https://github.com/xeenz99/MyCinema/commit/81fea16074aaa7da00201f55bdccfe85f7693366) | Raffina la prova di chiusura durante creazione saghe |
| 90 | 2026-12-14 | [53ed0345](https://github.com/xeenz99/MyCinema/commit/53ed0345cff5ebbdacbbc213e65e2001ab31e7d4) | Corregge la prova di chiusura durante creazione saghe |
| 91 | 2026-12-14 | [560ee9a5](https://github.com/xeenz99/MyCinema/commit/560ee9a51247e54e3b32702ca04f8b955aa0d3f0) | Interrompe la correzione automatica delle sigle alla chiusura |
| 92 | 2026-12-14 | [60951784](https://github.com/xeenz99/MyCinema/commit/6095178474210b705dfd887f9b2622654765d2c1) | Corregge il test di arresto della correzione sigle |
| 93 | 2026-12-14 | [5fe83439](https://github.com/xeenz99/MyCinema/commit/5fe8343907806f7986f0176a917d89316ef4f909) | Corregge il filtro delle prove di ciclo di vita |
| 94 | 2026-12-14 | [5dbb1a06](https://github.com/xeenz99/MyCinema/commit/5dbb1a06a6648c13c95b037a5e191785b2cf7554) | Completa la condizione del filtro lifecycle |
| 95 | 2026-12-14 | [38144276](https://github.com/xeenz99/MyCinema/commit/38144276ffd3e34bb371e354ce88714e262ba12e) | Riattiva le prove quando cambia il workflow |
| 96 | 2026-12-14 | [37587634](https://github.com/xeenz99/MyCinema/commit/375876342a3d2e5dcf9f99e1f7c98a6cc6181bf8) | Arresta in sicurezza le manutenzioni Jellyfin alla chiusura |
| 97 | 2026-12-14 | [1a93a8c1](https://github.com/xeenz99/MyCinema/commit/1a93a8c16c52b6603bcfc828891bc83870f4e62d) | Interrompe anche la configurazione dei titoli di coda alla chiusura |
| 98 | 2026-12-14 | [0ecd936c](https://github.com/xeenz99/MyCinema/commit/0ecd936c62070194299e50beec57013acb7cf981) | Interrompe aggiornamenti libreria e creazione saghe alla chiusura |
| 99 | 2026-12-14 | [1cf1e299](https://github.com/xeenz99/MyCinema/commit/1cf1e299de80a44d3613fc20e4a2d90a212ae5ed) | Rende interrompibili anche le richieste di supporto alle saghe |
| 100 | 2026-12-14 | [bcd5c397](https://github.com/xeenz99/MyCinema/commit/bcd5c3979a5ebc1588f7f1849d3bd9712dbe291e) | Verifica l'arresto tra richieste Jellyfin alternative |

### Interventi 101–200

| N. | Data | Commit | Scopo della modifica |
|---|---|---|---|
| 101 | 2026-12-14 | [aca139d7](https://github.com/xeenz99/MyCinema/commit/aca139d73e6b51a8063065fe95088a78a4cc1a12) | Interrompe le installazioni Jellyfin durante la chiusura |
| 102 | 2026-12-14 | [eae011ff](https://github.com/xeenz99/MyCinema/commit/eae011ffb68083ce5c0702bf504dfc94fbc6ef56) | Rende interrompibili AniList e Intro Skipper |
| 103 | 2026-12-14 | [12983c1e](https://github.com/xeenz99/MyCinema/commit/12983c1e2a1d43fa971349059bbbf4961ed01b5c) | Ripristina costanti del generatore anteprime |
| 104 | 2026-12-14 | [c1325df7](https://github.com/xeenz99/MyCinema/commit/c1325df770588c3f86b8f8ac142c2ee8c6ce2a3e) | Protegge gli aggiornamenti e la pulizia durante la chiusura |
| 105 | 2026-12-14 | [bdef5d80](https://github.com/xeenz99/MyCinema/commit/bdef5d800850431e2621540059740089518132db) | Corregge l'avvio dell'installer dopo la chiusura UI |
| 106 | 2026-12-14 | [bb0f0188](https://github.com/xeenz99/MyCinema/commit/bb0f0188c7a500f988c609b625c5aeda80da3db6) | Interrompe in sicurezza i backup automatici alla chiusura |
| 107 | 2026-12-14 | [14054d19](https://github.com/xeenz99/MyCinema/commit/14054d191f35a6bb7ef20a1251bba67cea4e94f6) | Interrompe il monitoraggio ADB alla chiusura |
| 108 | 2026-12-14 | [d19e2e85](https://github.com/xeenz99/MyCinema/commit/d19e2e8513452319b28b12261f622c2caae608b2) | Interrompe la verifica dei nomi alla chiusura dell'anteprima |
| 109 | 2026-12-14 | [ee1d0c35](https://github.com/xeenz99/MyCinema/commit/ee1d0c35f788a310e0c01c1e2638ecf19c35f5d1) | Corregge la continuazione di riga nelle prove verifica nomi |
| 110 | 2026-12-14 | [ce6588be](https://github.com/xeenz99/MyCinema/commit/ce6588be81ff618b60bf226b05946eed920d1ba4) | Interrompe l'analisi precisione sigle alla chiusura finestra |
| 111 | 2026-12-14 | [6d574d15](https://github.com/xeenz99/MyCinema/commit/6d574d1518773226afbfd48be5790a159e8b1446) | Interrompe il backup manuale alla chiusura |
| 112 | 2026-12-14 | [b54f8049](https://github.com/xeenz99/MyCinema/commit/b54f80497cbdd59749f067e29814f2d935e6cf40) | Interrompe la ricerca ADB alla chiusura |
| 113 | 2026-12-14 | [2a1ff22c](https://github.com/xeenz99/MyCinema/commit/2a1ff22c5fc3a193b3463d473b66329c725b36bc) | Corregge test e propagazione stop ADB |
| 114 | 2026-12-14 | [13752b91](https://github.com/xeenz99/MyCinema/commit/13752b9100195d58eeb1d776b82f1e2f11adb67a) | Interrompe anche le operazioni Wi-Fi alla chiusura |
| 115 | 2026-12-14 | [7327a691](https://github.com/xeenz99/MyCinema/commit/7327a691c7aba4ac0de22a3023d2fdcb0e94aa64) | Corregge il test di attivazione Wi-Fi |
| 116 | 2026-12-14 | [c414c033](https://github.com/xeenz99/MyCinema/commit/c414c033e5f8210073c8cdacbe22c1ef7d9a70a4) | Interrompe confronto file e callback Wi-Fi alla chiusura |
| 117 | 2026-12-14 | [8d01c373](https://github.com/xeenz99/MyCinema/commit/8d01c373b1bf5e13f8405d7a7c334f5cc6c6a30f) | Interrompe il controllo automatico Android alla chiusura |
| 118 | 2026-12-14 | [cba8e221](https://github.com/xeenz99/MyCinema/commit/cba8e22199a4150bc547126842a23ab3c49f5e46) | Evita notifiche in background dopo la chiusura |
| 119 | 2026-12-14 | [292c69cc](https://github.com/xeenz99/MyCinema/commit/292c69cca58d4896d729d3df9f4a18fc52627a40) | Limita la cache SQLite in memoria con LRU |
| 120 | 2026-12-14 | [1dd85980](https://github.com/xeenz99/MyCinema/commit/1dd8598058ce982bc55b6e9c472c79edfa608da4) | Esegui le prove dedicate alla cache SQLite |
| 121 | 2026-12-14 | [7fa52edd](https://github.com/xeenz99/MyCinema/commit/7fa52edde93b8cc51e8277480be104b6f1692f7d) | Limita la dimensione dei registri diagnostici |
| 122 | 2026-12-14 | [28adeb72](https://github.com/xeenz99/MyCinema/commit/28adeb72f4c8c9721d9a93bc15d955612e51b577) | Evita handler temporanei durante la configurazione log |
| 123 | 2026-12-14 | [36824eb7](https://github.com/xeenz99/MyCinema/commit/36824eb722be89d3bd3d6cfb0f1346f945069fcc) | Aggiunge monitoraggio leggero delle risorse del PC |
| 124 | 2026-12-14 | [35e3d704](https://github.com/xeenz99/MyCinema/commit/35e3d7046911483b4169425f54d4d964cb3fd2ab) | Esegue il monitoraggio risorse fuori dalla finestra |
| 125 | 2026-12-14 | [1c371b95](https://github.com/xeenz99/MyCinema/commit/1c371b95792b8a6bdfaa358cc12085c459cc8428) | Annulla i timer di controllo alla chiusura |
| 126 | 2026-12-14 | [7579fde4](https://github.com/xeenz99/MyCinema/commit/7579fde4a5fc01c1c8e6b47cf576957fc49dc53b) | Corregge il modulo timer per le prove |
| 127 | 2026-12-14 | [91bfa6a6](https://github.com/xeenz99/MyCinema/commit/91bfa6a6a8db5f1179796e47e1642d8e57b92f4d) | Attiva prove ciclo vita per helper timer |
| 128 | 2026-12-14 | [d0b3d266](https://github.com/xeenz99/MyCinema/commit/d0b3d2664b3317ab7f0477a3579d5efb6f87aa9c) | Corregge la simulazione del timer annullato nei test |
| 129 | 2026-12-14 | [53fae9b5](https://github.com/xeenz99/MyCinema/commit/53fae9b5f50e566b3e63c1c403ce6f67c254cc35) | Registra i lavori in background durante la chiusura |
| 130 | 2026-12-14 | [3ea08da6](https://github.com/xeenz99/MyCinema/commit/3ea08da6f4b4d761c9dfb3beccc1c8b652e8f7b7) | Registra i worker principali della libreria e dei guardiani |
| 131 | 2026-12-14 | [5fb28839](https://github.com/xeenz99/MyCinema/commit/5fb2883998c0c6bfea2ae208e7b1bdd5033ca0d4) | Corregge il test del guardiano con worker registrati |
| 132 | 2026-12-14 | [9b89c9d3](https://github.com/xeenz99/MyCinema/commit/9b89c9d38241ce51d716bc1055e7223319cfb0c6) | Registra i lavori della sincronizzazione telefono |
| 133 | 2026-12-14 | [718ebefe](https://github.com/xeenz99/MyCinema/commit/718ebefeefb188717b2eecadc722d33d0db6ca76) | Registra i worker di raccolta e aggiornamento libreria |
| 134 | 2026-12-14 | [7e64d91c](https://github.com/xeenz99/MyCinema/commit/7e64d91c063d42f81b5777a86e1355153a23b238) | Registra il backup manuale nella gestione dei worker |
| 135 | 2026-12-14 | [44a95df8](https://github.com/xeenz99/MyCinema/commit/44a95df8399e69065c2f5124178109f0df0f0e41) | Evita blocchi durante l'avvio dei worker |
| 136 | 2026-12-14 | [d426a047](https://github.com/xeenz99/MyCinema/commit/d426a0470c923c789cc25719c3a9d7fb410e8af8) | Rende deterministico il test dei worker registrati |
| 137 | 2026-12-14 | [1a850b8b](https://github.com/xeenz99/MyCinema/commit/1a850b8b707494340612cec4a4107ec4f6436e9d) | Registra i worker di aggiornamento nella gestione centralizzata |
| 138 | 2026-12-14 | [22a5d869](https://github.com/xeenz99/MyCinema/commit/22a5d869effce6a63b6ae16f5fe782515897f2b0) | Registra altri worker della libreria nella gestione centralizzata |
| 139 | 2026-12-14 | [012ea563](https://github.com/xeenz99/MyCinema/commit/012ea563e6572d22cfc2a3b15c44b53b622701ae) | Gestisce i trailer anche senza finestra principale |
| 140 | 2026-12-14 | [07d0135d](https://github.com/xeenz99/MyCinema/commit/07d0135d25da562d70e104d5ca10be79d4615fa3) | Registra i worker di consigli, pulizia e statistiche |
| 141 | 2026-12-14 | [5d54ff53](https://github.com/xeenz99/MyCinema/commit/5d54ff5347ad7c88504d3702c693247133b0f783) | Centralizza i worker di configurazione e manutenzione PC |
| 142 | 2026-12-14 | [5946e6d8](https://github.com/xeenz99/MyCinema/commit/5946e6d85b7505c7baa3acb6d11def00e98430c8) | Registra i controlli periodici e le azioni di riproduzione |
| 143 | 2026-12-14 | [fbefe4f2](https://github.com/xeenz99/MyCinema/commit/fbefe4f21eeff72951a3b5e51e6eb3a7da816c55) | Centralizza i worker delle finestre di sincronizzazione |
| 144 | 2026-12-14 | [2ca7caa0](https://github.com/xeenz99/MyCinema/commit/2ca7caa08d1418263653ca27aaf854936be55255) | Centralizza i worker di riproduzione e analisi media |
| 145 | 2026-12-14 | [f2517a06](https://github.com/xeenz99/MyCinema/commit/f2517a06b05b7cef53165498edb3de7546d7ab3d) | Protegge gli ultimi worker di riproduzione e preparazione Jellyfin |
| 146 | 2026-12-14 | [0b5bcf10](https://github.com/xeenz99/MyCinema/commit/0b5bcf101444fecb7a2b3e6d00c3101f7b09cd24) | Registra il controllo disponibilità streaming nel ciclo di vita |
| 147 | 2026-12-14 | [de2899ec](https://github.com/xeenz99/MyCinema/commit/de2899ecc04693813d202e18e9e5e55db37b950f) | Protegge i timer periodici della libreria alla chiusura |
| 148 | 2026-12-14 | [c88f0ba6](https://github.com/xeenz99/MyCinema/commit/c88f0ba63e0054763d343fd35a9193b94eb0158a) | Aggiorna il widget finto per i timer protetti |
| 149 | 2026-12-14 | [d878076c](https://github.com/xeenz99/MyCinema/commit/d878076c90b3951b33fc861520bf9faf1b40af89) | Protegge il timer di aggiornamento delle saghe |
| 150 | 2026-12-14 | [df6a1198](https://github.com/xeenz99/MyCinema/commit/df6a1198ce42bbfba33db1680a2c609370365674) | Forza la chiusura della grafica prima dell'aggiornamento |
| 151 | 2026-12-14 | [5561ffdc](https://github.com/xeenz99/MyCinema/commit/5561ffdcdbe8ae14547d713469becc9dacac0c63) | Blocca l'installer se la grafica resta aperta |
| 152 | 2026-12-14 | [dccedb22](https://github.com/xeenz99/MyCinema/commit/dccedb22a9af3658ac3d4aef554504224e60270c) | Rende limitata la chiusura dei processi ADB |
| 153 | 2026-12-14 | [747090e3](https://github.com/xeenz99/MyCinema/commit/747090e39bd083d96187e0f83eb41c3e298c0b4b) | Arresta il server locale durante la chiusura |
| 154 | 2026-12-14 | [7255a494](https://github.com/xeenz99/MyCinema/commit/7255a4941317539b611f74c0acf1f64fca9d8a6a) | Corregge i test di arresto del server locale |
| 155 | 2026-12-14 | [711a632b](https://github.com/xeenz99/MyCinema/commit/711a632ba55f8c700712fbc9c18ed4632ac860e0) | Rende affidabili i test del thread server |
| 156 | 2026-12-14 | [639ab533](https://github.com/xeenz99/MyCinema/commit/639ab533d639a5495da3963fa5f2f6d838639dd5) | Rende interrompibile l'estrazione audio FFmpeg |
| 157 | 2026-12-14 | [eb5f3e49](https://github.com/xeenz99/MyCinema/commit/eb5f3e49db4d5049ce34b08678e2023fdd5b9f93) | Corregge e completa l'arresto controllato di FFmpeg |
| 158 | 2026-12-14 | [8a53d150](https://github.com/xeenz99/MyCinema/commit/8a53d1500162b773c162625239e0c83aea1416bf) | Propaga la chiusura all'allineamento sottotitoli |
| 159 | 2026-12-14 | [c22a2a23](https://github.com/xeenz99/MyCinema/commit/c22a2a230ad6b2467a1210f5fca9b87fc9242b73) | Aggiunge il modulo sottotitoli ai controlli mirati |
| 160 | 2026-12-14 | [a09043ff](https://github.com/xeenz99/MyCinema/commit/a09043ffe62983a53c62b080cf7bd58a1c754296) | Rende interrompibile l'accesso CLI a Tailscale |
| 161 | 2026-12-14 | [d64b7fb7](https://github.com/xeenz99/MyCinema/commit/d64b7fb759c5e148dd638c359b5508feddb06a07) | Corregge il riconoscimento del link di accesso Tailscale |
| 162 | 2026-12-14 | [4ce986de](https://github.com/xeenz99/MyCinema/commit/4ce986de667b9d1acf1b93ba20223d30c6005633) | Propaga la chiusura MyCinema all'accesso Tailscale |
| 163 | 2026-12-14 | [1308a653](https://github.com/xeenz99/MyCinema/commit/1308a653c7e5ee717f4642a862418ba3267024ee) | Aggiunge prove per arresto accesso Tailscale |
| 164 | 2026-12-14 | [2b2792f9](https://github.com/xeenz99/MyCinema/commit/2b2792f95f3c39d4b96af5ec63309edcbd90e90b) | Compila anche il modulo Tailscale nei test mirati |
| 165 | 2026-12-14 | [c4abfe3a](https://github.com/xeenz99/MyCinema/commit/c4abfe3a61862aadec451016070d8f99de5f7458) | Corregge la sintassi dei test Tailscale |
| 166 | 2026-12-14 | [6dbbf4c2](https://github.com/xeenz99/MyCinema/commit/6dbbf4c23b5a8088cd8a6e13118cc4ae000dafb7) | Corregge il test di lettura URL Tailscale |
| 167 | 2026-12-14 | [2fb76435](https://github.com/xeenz99/MyCinema/commit/2fb76435e3a5764a2235333af39b28cde4483d03) | Verifica l'arresto Tailscale quando MyCinema si chiude |
| 168 | 2026-12-14 | [e347155e](https://github.com/xeenz99/MyCinema/commit/e347155edb09c6014a4d693b04302895dcad437c) | Arresta il listener dell'istanza unica in modo ordinato |
| 169 | 2026-12-14 | [2e13add9](https://github.com/xeenz99/MyCinema/commit/2e13add9f7e73c9d3ef51d2425aa6bae4fb54e27) | Aggiunge test di arresto del listener istanza unica |
| 170 | 2026-12-14 | [58550860](https://github.com/xeenz99/MyCinema/commit/585508609e764b645ab91e0e651b7700bb91192d) | Include il listener in compilazione e controlli mirati |
| 171 | 2026-12-14 | [3d954632](https://github.com/xeenz99/MyCinema/commit/3d954632351c0424538d737cde1ae142c15d3eb5) | Rende immediato l'arresto dell'osservatore raccolta |
| 172 | 2026-12-14 | [7ff08e5f](https://github.com/xeenz99/MyCinema/commit/7ff08e5fab63fbd61770e25c6612d7e1179d6522) | Attende la chiusura dell'osservatore raccolta |
| 173 | 2026-12-14 | [4744c97a](https://github.com/xeenz99/MyCinema/commit/4744c97a682f7dff4a4e00bb86c103e6b548a19e) | Aggiunge test di arresto osservatore raccolta |
| 174 | 2026-12-14 | [fb639cf9](https://github.com/xeenz99/MyCinema/commit/fb639cf93048641895374e20cb710a47a88d3a6c) | Include l'osservatore raccolta nei controlli mirati |
| 175 | 2026-12-14 | [85671c53](https://github.com/xeenz99/MyCinema/commit/85671c53b7941894b93553d324b37d2d113f9125) | Corregge il controllo di arresto dell'osservatore |
| 176 | 2026-12-14 | [980bf66e](https://github.com/xeenz99/MyCinema/commit/980bf66e289188a13c245f32efa4269d041eb2e6) | Evita callback raccolta dopo il segnale di chiusura |
| 177 | 2026-12-14 | [2ffc702d](https://github.com/xeenz99/MyCinema/commit/2ffc702daf37ce9d0bbb221bf40065e7397d909d) | Attiva i test mirati per osservatore e processi raccolta |
| 178 | 2026-12-14 | [71b74bb2](https://github.com/xeenz99/MyCinema/commit/71b74bb2f6a4105f67b9bc50e15fc7780e92aa59) | Registra le notifiche telefono nei lavori dell'app |
| 179 | 2026-12-14 | [61b39ebe](https://github.com/xeenz99/MyCinema/commit/61b39ebe761c3d133f30694430fc373633626777) | Arresta in sicurezza le conferme raccolta dal telefono |
| 180 | 2026-12-14 | [a46367b0](https://github.com/xeenz99/MyCinema/commit/a46367b0e094e032ae83e284333fd4e1e4d545fc) | Propaga chiusura e gestione thread alle risposte telefono |
| 181 | 2026-12-14 | [14376955](https://github.com/xeenz99/MyCinema/commit/14376955f385175eea25b1d9cbd36faec78394da) | Collega notifiche telefono alla chiusura dell'app |
| 182 | 2026-12-14 | [a9fe00ba](https://github.com/xeenz99/MyCinema/commit/a9fe00baf9c233eb8db49195a4a36537029f5569) | Collega notifiche e risposte automatiche al ciclo di vita |
| 183 | 2026-12-14 | [7001a10b](https://github.com/xeenz99/MyCinema/commit/7001a10bf4ca6880fdf8a2656deaeee20b83fcb7) | Aggiunge test worker notifiche e raccolta telefono |
| 184 | 2026-12-14 | [ba75d067](https://github.com/xeenz99/MyCinema/commit/ba75d0677b7f81a24bff73c8367f65b792ec5ee9) | Aggiunge notifiche e raccolta telefono ai test mirati |
| 185 | 2026-12-14 | [1f380773](https://github.com/xeenz99/MyCinema/commit/1f3807736470edf70ab685c12b43fec5d6946d32) | Registra anche la notifica di ripresa dell'app |
| 186 | 2026-12-14 | [5653ed95](https://github.com/xeenz99/MyCinema/commit/5653ed95f924e157e0adbb2cc9f8763090d07ca3) | Rende interrompibile il controllo attività disco |
| 187 | 2026-12-14 | [e86a706e](https://github.com/xeenz99/MyCinema/commit/e86a706e3d3ff8517c73374740395efcc059ff81) | Interrompe il controllo disco quando MyCinema si chiude |
| 188 | 2026-12-14 | [293ca3b4](https://github.com/xeenz99/MyCinema/commit/293ca3b47191b8bfd2406530f4efc1855caeaeb5) | Aggiunge test arresto controllo disco PowerShell |
| 189 | 2026-12-14 | [96be5dd7](https://github.com/xeenz99/MyCinema/commit/96be5dd7ff34614f4e03a8eb5e0a7e4848550837) | Corregge il mock del processo PowerShell |
| 190 | 2026-12-14 | [b9967328](https://github.com/xeenz99/MyCinema/commit/b996732872b73004a3fd751a5c695ff7a7aa8142) | Include il controllo disco nei test di chiusura |
| 191 | 2026-12-14 | [f2ddf3b3](https://github.com/xeenz99/MyCinema/commit/f2ddf3b3f4c14b7a38f92e3390a1b5e2f38c8be4) | Blocca gli aggiornamenti se restano worker attivi |
| 192 | 2026-12-14 | [793cd993](https://github.com/xeenz99/MyCinema/commit/793cd9935d3b1558fc56d076f6b673c4b83748f4) | Interrompe i download delle locandine alla chiusura |
| 193 | 2026-12-14 | [0e349e43](https://github.com/xeenz99/MyCinema/commit/0e349e43371b8028e39d64c60f8bd7251c00f802) | Corregge il test di interruzione locandine |
| 194 | 2026-12-14 | [58c18ba9](https://github.com/xeenz99/MyCinema/commit/58c18ba912dd660bdbfac54becefab618aef3e9d) | Blocca aggiornamento se il listener non si arresta |
| 195 | 2026-12-14 | [1a7983fd](https://github.com/xeenz99/MyCinema/commit/1a7983fd79038bf6ddc4133a90f9246f2969dd44) | Attende i worker locandine prima dell'aggiornamento |
| 196 | 2026-12-14 | [2f0737f5](https://github.com/xeenz99/MyCinema/commit/2f0737f573927efa66955bf2cffcf0e39ecc6707) | Libera i riferimenti ai worker locandine conclusi |
| 197 | 2026-12-14 | [d9548469](https://github.com/xeenz99/MyCinema/commit/d9548469fe2335af625685b6284f6d70f26999ff) | Salva e verifica tutte le cache SQLite alla chiusura |
| 198 | 2026-12-14 | [1c6a5c5a](https://github.com/xeenz99/MyCinema/commit/1c6a5c5a6f77f1b60c8c86da48feb8b6dbd9bc2f) | Impedisce la chiusura se il salvataggio fallisce |
| 199 | 2026-12-14 | [823a0dbe](https://github.com/xeenz99/MyCinema/commit/823a0dbe23b13c4c7db0bcd893d407e413d0c073) | Protegge il salvataggio delle correzioni manuali |
| 200 | 2026-12-14 | [1eca116b](https://github.com/xeenz99/MyCinema/commit/1eca116b80ee544c8846009b35d9971925c6949d) | Corregge il percorso di import della prova catalogo |

### Interventi 201–300

| N. | Data | Commit | Scopo della modifica |
|---|---|---|---|
| 201 | 2026-12-14 | [0400ac1c](https://github.com/xeenz99/MyCinema/commit/0400ac1c3e86b973428af4a84a6143ad2016c130) | Protegge il registro di annullamento dei riordini |
| 202 | 2026-12-14 | [c9d2a2f0](https://github.com/xeenz99/MyCinema/commit/c9d2a2f0cde80f8a878f1e3310975c209b551151) | Aggiunge import JSON al registro sicuro |
| 203 | 2026-12-14 | [6f44757c](https://github.com/xeenz99/MyCinema/commit/6f44757c85d9c2d706428fc8c31642a8fdabe500) | Verifica il ripristino e la riapertura SQLite |
| 204 | 2026-12-14 | [14a77301](https://github.com/xeenz99/MyCinema/commit/14a773019d65e3e68ee14e78677442e64e589231) | Arresta i worker e testa il ripristino SQLite |
| 205 | 2026-12-14 | [46409cff](https://github.com/xeenz99/MyCinema/commit/46409cfffbd78a72f290288e575b7f34a674a728) | Aggiunge il monitoraggio risorse al centro controllo server |
| 206 | 2026-12-14 | [a47101ff](https://github.com/xeenz99/MyCinema/commit/a47101ffb8bb710e7e37323806a562dceab48e12) | Verifica la sintassi JavaScript nei test mirati |
| 207 | 2026-12-14 | [1e1aa971](https://github.com/xeenz99/MyCinema/commit/1e1aa9717e5805e8040ec1d87ae389c2c4ddf7fc) | Aggiunge diagnostica leggibile al centro controllo server |
| 208 | 2026-12-14 | [a563eab7](https://github.com/xeenz99/MyCinema/commit/a563eab7692f25f9abc8b499147a96269be795b9) | Aggiunge audit completo affidabilita dei dati |
| 209 | 2026-12-14 | [ec4a7cb3](https://github.com/xeenz99/MyCinema/commit/ec4a7cb3fa2d5bfda262d45399d877c10f45bd3e) | Mostra lo storico errori nel centro controllo server |
| 210 | 2026-12-14 | [dc5f2f28](https://github.com/xeenz99/MyCinema/commit/dc5f2f28eada0a4824618c9c8b36c0b1f9ba796f) | Corregge i separatori di riga nel test storico errori |
| 211 | 2026-12-14 | [6f409487](https://github.com/xeenz99/MyCinema/commit/6f409487ed4049f3eab8c3a4f6a64a8b5eb01d67) | Aggiunge gli import per la lettura dello storico errori |
| 212 | 2026-12-14 | [dee10b86](https://github.com/xeenz99/MyCinema/commit/dee10b86bade640f2f671c99c798c6c7a768ca78) | Aggiunge riepilogo rete e dispositivi collegati |
| 213 | 2026-12-14 | [70381437](https://github.com/xeenz99/MyCinema/commit/70381437b4786ee61fc489ad9c11d038d532c002) | Centralizza stato e storico delle attività MyCinema |
| 214 | 2026-12-14 | [7d1b7a91](https://github.com/xeenz99/MyCinema/commit/7d1b7a91c37c37783dcfc529c3f3c5cb8131d52d) | Rende affidabile la prova dei lavori simultanei |
| 215 | 2026-12-14 | [06e2ced9](https://github.com/xeenz99/MyCinema/commit/06e2ced9b17f3625ed11f29c269502e180914ef5) | Migliora la diagnosi della connessione Jellyfin |
| 216 | 2026-12-14 | [bbfc2790](https://github.com/xeenz99/MyCinema/commit/bbfc27908e8ebc7314d89338677e7c2d90863706) | Aggiorna i casi di prova della diagnostica Jellyfin |
| 217 | 2026-12-14 | [71cf9c49](https://github.com/xeenz99/MyCinema/commit/71cf9c494567ad4002443e545391bd73cc79cac9) | Aggiunge prove isolate per accesso API Jellyfin |
| 218 | 2026-12-14 | [bc6a690b](https://github.com/xeenz99/MyCinema/commit/bc6a690ba0556bcaf19b0d4c2ae2f6836a939b56) | Aggiunge verifica della porta Jellyfin nella rete locale |
| 219 | 2026-12-14 | [840afd85](https://github.com/xeenz99/MyCinema/commit/840afd85b9a8091a465a15db416c2c3ce33f0e9e) | Mostra la raggiungibilità di Jellyfin dalla rete locale |
| 220 | 2026-12-14 | [9ffca7b1](https://github.com/xeenz99/MyCinema/commit/9ffca7b14b0cd3b18208b4e2b1c850da878ca21d) | Aggiunge prove del controllo rete Jellyfin |
| 221 | 2026-12-14 | [a0138455](https://github.com/xeenz99/MyCinema/commit/a0138455c0c995061f9bcbfaea4a19c9fa7b3ca0) | Aggiorna i casi di prova per la verifica LAN Jellyfin |
| 222 | 2026-12-14 | [870bd19b](https://github.com/xeenz99/MyCinema/commit/870bd19b1966c737593b64d000d863970213f591) | Corregge gli indici dei controlli dopo l'aggiunta del test LAN |
| 223 | 2026-12-14 | [e42ae1c7](https://github.com/xeenz99/MyCinema/commit/e42ae1c72c07ce86388a184345f4fc6db227ad50) | Rende indipendente il controllo IP dal test della porta locale |
| 224 | 2026-12-14 | [b6281836](https://github.com/xeenz99/MyCinema/commit/b6281836091cf4c259c504fc4d530724a748cd4d) | Allinea il test al controllo IP indipendente |
| 225 | 2026-12-14 | [7e1cd73e](https://github.com/xeenz99/MyCinema/commit/7e1cd73ee3b2c700d0bdfa59e1f8463b2204aab1) | Aggiunge verifica in sola lettura del firewall Jellyfin |
| 226 | 2026-12-14 | [ced8fe5a](https://github.com/xeenz99/MyCinema/commit/ced8fe5a7e37dcfefe2edc81855a8a6c6cbcd9ef) | Corregge l'ordine delle voci diagnostiche firewall |
| 227 | 2026-12-14 | [9f80c4c8](https://github.com/xeenz99/MyCinema/commit/9f80c4c8f912c9069ce3077eeae69671205594f3) | Aggiorna le asserzioni della diagnostica estesa |
| 228 | 2026-12-14 | [d279410f](https://github.com/xeenz99/MyCinema/commit/d279410f7686c2fa5e758c73bceeed74b6b3fd13) | Aggiunge diagnosi delle interfacce di ascolto Jellyfin |
| 229 | 2026-12-14 | [23c6deb9](https://github.com/xeenz99/MyCinema/commit/23c6deb92a8646264caf18dd3d601ca70f35f03f) | Aggiorna gli indici dei test diagnostici Jellyfin |
| 230 | 2026-12-14 | [c07f2768](https://github.com/xeenz99/MyCinema/commit/c07f27684efb97729aa46375717a04372c5a232a) | Corregge gli indici dei controlli di rete |
| 231 | 2026-12-14 | [336775cc](https://github.com/xeenz99/MyCinema/commit/336775cc13d388b627547aee499cc6acbf34c493) | Aggiunge prove di sola lettura per diagnostica firewall |
| 232 | 2026-12-14 | [a3345ee9](https://github.com/xeenz99/MyCinema/commit/a3345ee98c901541d9d307afaf90387613cf1916) | Corregge il test della voce firewall nel Centro controllo |
| 233 | 2026-12-14 | [67bc9b0b](https://github.com/xeenz99/MyCinema/commit/67bc9b0ba9d4473ac3053e4c2616fb46035863ed) | Migliora la verifica pratica della connessione TV |
| 234 | 2026-12-14 | [d4cb9d1c](https://github.com/xeenz99/MyCinema/commit/d4cb9d1c5f5e67463a263e58bb5ace0aacf862a3) | Chiarisce i limiti della verifica firewall |
| 235 | 2026-12-14 | [ba018413](https://github.com/xeenz99/MyCinema/commit/ba0184137ae63a2b4e9db55a3a7949b972be202e) | Adatta l'interfaccia cinematografica agli schermi piccoli |
| 236 | 2026-12-14 | [a3df2cc2](https://github.com/xeenz99/MyCinema/commit/a3df2cc29cc1e006aed49c7a6fdebff343a00eeb) | Migliora la vetrina cinematografica della Home |
| 237 | 2026-12-14 | [3d4c789c](https://github.com/xeenz99/MyCinema/commit/3d4c789c3ba6d8129b5f53519b22d21b887d15cb) | Uniforma le schede della Home cinematografica |
| 238 | 2026-12-14 | [312b9484](https://github.com/xeenz99/MyCinema/commit/312b948469b7e7d116b444b6ef0daa7e4e61d5f6) | Migliora lo scorrimento delle file cinematografiche |
| 239 | 2026-12-14 | [34096f66](https://github.com/xeenz99/MyCinema/commit/34096f6687e373cb753f6bb5631162c59ddde219) | Rifinisce le schede di film e serie su mobile |
| 240 | 2026-12-14 | [2f235418](https://github.com/xeenz99/MyCinema/commit/2f235418f632678e206db80bb475452d03c8e518) | Migliora l'accessibilità delle sezioni Home |
| 241 | 2026-12-14 | [b1b67f65](https://github.com/xeenz99/MyCinema/commit/b1b67f65031b70d1ad30090dba1a6811e2de28f2) | Chiarisce le sezioni della Home |
| 242 | 2026-12-14 | [c940cca5](https://github.com/xeenz99/MyCinema/commit/c940cca555809a5129d6b060a2a3bd76299b411a) | Mantiene attiva la sezione durante la navigazione |
| 243 | 2026-12-14 | [2e63609f](https://github.com/xeenz99/MyCinema/commit/2e63609fda9d02bd671b4c17ba6424232c873fa7) | Migliora filtri elenco e menu mobile |
| 244 | 2026-12-14 | [22d855e5](https://github.com/xeenz99/MyCinema/commit/22d855e5c767fb0a01bdb15ac4adb72df12f95fa) | Riporta agli elenchi dopo aver aperto un titolo |
| 245 | 2026-12-14 | [98557996](https://github.com/xeenz99/MyCinema/commit/98557996245a8c6fe1f243439cc1cee231e74ae7) | Porta in vista la sezione attiva nel menu mobile |
| 246 | 2026-12-14 | [cbd24bd2](https://github.com/xeenz99/MyCinema/commit/cbd24bd20a60a2dff991cacbb6d7872d21e1852c) | Verifica profilo e ambito delle regole firewall Jellyfin |
| 247 | 2026-12-14 | [f8610fb4](https://github.com/xeenz99/MyCinema/commit/f8610fb41ef8d3b0138536bd9995c221dacd9c5f) | Rende autonomo il percorso di import dei test centro controllo |
| 248 | 2026-12-14 | [d158d82d](https://github.com/xeenz99/MyCinema/commit/d158d82db7fbc09057c3e0c26770d6386949694a) | Migliora accessibilità di episodi e filtri elenco |
| 249 | 2026-12-14 | [2a6f3b33](https://github.com/xeenz99/MyCinema/commit/2a6f3b33dad1c5c772f484d6377344717142862b) | Migliora gli stati vuoti degli elenchi |
| 250 | 2026-12-14 | [6a4a843a](https://github.com/xeenz99/MyCinema/commit/6a4a843ac6d6980188e47008453376d9e26b82f2) | Ottimizza gli elenchi su smartphone |
| 251 | 2026-12-14 | [383ebb38](https://github.com/xeenz99/MyCinema/commit/383ebb3899903cd713adadcf8e76051b0cc4447c) | Completa accessibilità e layout delle schede serie |
| 252 | 2026-12-14 | [d3ca80b8](https://github.com/xeenz99/MyCinema/commit/d3ca80b83b6467813daf211602fade4099afb20b) | Aggiunge prove di accessibilità alle schede serie |
| 253 | 2026-12-14 | [c470bb47](https://github.com/xeenz99/MyCinema/commit/c470bb47296f63b02818f1a0bf46f02d78f3d1fd) | Rende affidabile il salvataggio dello stato visto nei film |
| 254 | 2026-12-14 | [3d5c00c6](https://github.com/xeenz99/MyCinema/commit/3d5c00c65f8305d3f9d8b9ca7e4e0761bc803255) | Ripristina gli stati episodi se il salvataggio fallisce |
| 255 | 2026-12-14 | [529ad798](https://github.com/xeenz99/MyCinema/commit/529ad7980112c260df6c0bb18afccd817b5a83b3) | Ripristina i percorsi del Centro controllo server |
| 256 | 2026-12-14 | [8f340256](https://github.com/xeenz99/MyCinema/commit/8f340256c39f3c298f8268d6c6a170b2645b8adf) | Corregge l'import nelle prove del Centro controllo |
| 257 | 2026-12-14 | [da74ab1d](https://github.com/xeenz99/MyCinema/commit/da74ab1dbbb15890b48edad61e2f106726b6877f) | Allinea la prova firewall alla diagnostica aggiornata |
| 258 | 2026-12-14 | [93427ba1](https://github.com/xeenz99/MyCinema/commit/93427ba116b9028d1d48194da7c0e44f4f3e96a9) | Chiarisce i limiti della verifica firewall |
| 259 | 2026-12-14 | [f15c8089](https://github.com/xeenz99/MyCinema/commit/f15c8089aa4ada35217ec7710c8975f9b456f4d8) | Aggiorna le prove della diagnostica firewall |
| 260 | 2026-12-14 | [1902e8ec](https://github.com/xeenz99/MyCinema/commit/1902e8ec1da2255e1c5eae84b396f1d648acd479) | Aggiunge analisi sicura dello spazio della libreria |
| 261 | 2026-12-14 | [2f242389](https://github.com/xeenz99/MyCinema/commit/2f2423892353c3fcb610353cd8fb790b10400077) | Corregge il percorso di import nelle prove spazio |
| 262 | 2026-12-14 | [68b031d9](https://github.com/xeenz99/MyCinema/commit/68b031d9e521c0a6b7dc600618981bfbab6cf49a) | Aggiunge prove di sicurezza al server web locale |
| 263 | 2026-12-14 | [61725ae9](https://github.com/xeenz99/MyCinema/commit/61725ae947ee9a5f28baa50953ac2630e26fe9ff) | Migliora il focus durante la navigazione tra pagine |
| 264 | 2026-12-14 | [1408876c](https://github.com/xeenz99/MyCinema/commit/1408876c0776a596d7fbb34b2e7045d8bfecd5f9) | Uniforma il carosello del cast alle altre sezioni |
| 265 | 2026-12-14 | [a0db490a](https://github.com/xeenz99/MyCinema/commit/a0db490a25cd0f1822704cc6ac327a90e13d9a0c) | Collega controlli e slide del carosello hero |
| 266 | 2026-12-14 | [b87cf275](https://github.com/xeenz99/MyCinema/commit/b87cf2758705feb6430109b2051cf22330fac775) | Conserva le etichette accessibili dei caroselli |
| 267 | 2026-12-14 | [49cae3dd](https://github.com/xeenz99/MyCinema/commit/49cae3dddede1cc11ff2e884da44142ffc11c66a) | Semplifica i filtri di avvio del workflow generale |
| 268 | 2026-12-14 | [c5c068bb](https://github.com/xeenz99/MyCinema/commit/c5c068bbf61eb6d645d504de4a664c1accf617c0) | Rende esplicito il trigger del workflow generale |
| 269 | 2026-12-14 | [28c3c998](https://github.com/xeenz99/MyCinema/commit/28c3c9980a66657cf3a0959a8ada6253decfb1e7) | Aggiunge una prova minima di avvio GitHub Actions |
| 270 | 2026-12-14 | [df206179](https://github.com/xeenz99/MyCinema/commit/df20617989ed9b6f3727d7bc29afb93c859aee79) | Aggiunge la diagnosi automatica della sintassi GitHub Actions |
| 271 | 2026-12-14 | [9eae463c](https://github.com/xeenz99/MyCinema/commit/9eae463c80128cfe8bd5b28a6d3a9c038e296bbc) | Rimuove il blocco duplicato che rendeva invalido il workflow |
| 272 | 2026-12-14 | [5a14d8ee](https://github.com/xeenz99/MyCinema/commit/5a14d8ee0ed8502be40ea58b3793503f1aaabd56) | Esegue un controllo mirato quando cambia la pipeline |
| 273 | 2026-12-14 | [18036a76](https://github.com/xeenz99/MyCinema/commit/18036a763dc0461eb8bfb4ce00a7dd93c2685516) | Rimuove la seconda copia e chiude correttamente il workflow |
| 274 | 2026-12-14 | [684e685c](https://github.com/xeenz99/MyCinema/commit/684e685c735a73f0c06c5841c93da25bf784ca20) | Corregge il selettore dei test quando cambia il workflow |
| 275 | 2026-12-14 | [ce65d3b9](https://github.com/xeenz99/MyCinema/commit/ce65d3b9d56134e47f86a680e33473eee6d0af6e) | Estende il controllo di sintassi a tutti i workflow |
| 276 | 2026-12-14 | [45ad8d8a](https://github.com/xeenz99/MyCinema/commit/45ad8d8aaeac1bb72acfd4b47e37db6fea4cbf34) | Limita i trigger ai file applicativi e ai workflow |
| 277 | 2026-12-14 | [724fd23e](https://github.com/xeenz99/MyCinema/commit/724fd23e9446152c75f03718ea8c680b52a712cd) | Limita la diagnostica alle modifiche dei workflow |
| 278 | 2026-12-14 | [a8e52e00](https://github.com/xeenz99/MyCinema/commit/a8e52e00f6d72aa1f3a3765e4d7f418e444eaf08) | Impedisce alle beta di pubblicare release ufficiali |
| 279 | 2026-12-14 | [c20d0173](https://github.com/xeenz99/MyCinema/commit/c20d0173e25911ec1f2443b1f0c61a885d533708) | Verifica automaticamente le modifiche alla configurazione installer |
| 280 | 2026-12-14 | [d9841ade](https://github.com/xeenz99/MyCinema/commit/d9841ade8f2e6711535bc8b2bfb8bd2de239a5ee) | Rende ripetibile la chiusura sicura nella prova installer |
| 281 | 2026-12-14 | [7188ad52](https://github.com/xeenz99/MyCinema/commit/7188ad5235728219653bc8a1b1f399b43d1f4d61) | Verifica l'installer quando cambia il programma |
| 282 | 2026-12-14 | [9422fecb](https://github.com/xeenz99/MyCinema/commit/9422fecb1a1848ea3665fa46f46c7225d555d7f4) | Corregge il retry della chiusura nella prova installer |
| 283 | 2026-12-14 | [c3415575](https://github.com/xeenz99/MyCinema/commit/c3415575e57ee9cf5c93dab669bb095c49730000) | Conserva i log quando fallisce la prova dell'app compilata |
| 284 | 2026-12-14 | [0ba234d0](https://github.com/xeenz99/MyCinema/commit/0ba234d0c2b97f7e94823f2b194b712445318d18) | Corregge il percorso degli artefatti diagnostici |
| 285 | 2026-12-14 | [03e95371](https://github.com/xeenz99/MyCinema/commit/03e95371233f814b346b90f7b173a6c3812964db) | Identifica i worker residui e rende affidabile il retry Tk |
| 286 | 2026-12-14 | [796aedfa](https://github.com/xeenz99/MyCinema/commit/796aedfa252a5f7ca010f0bfbf77563fe7552212) | Evita la diagnostica di rete nella prova rapida installer |
| 287 | 2026-12-14 | [3b7a7133](https://github.com/xeenz99/MyCinema/commit/3b7a71331f4f9f88718250fc25be35f1d95cfa7d) | Rende deterministica la pagina iniziale del test rapido |
| 288 | 2026-12-14 | [f536ecd9](https://github.com/xeenz99/MyCinema/commit/f536ecd908ad580bad8ef56c4773f8ea7c31e68a) | Chiude anche l'icona di sistema nella prova installer |
| 289 | 2026-12-14 | [b61cdd75](https://github.com/xeenz99/MyCinema/commit/b61cdd755a6be524c0858d6a769eaee26f99f1b5) | Migliora accessibilità e layout avanzamento stagioni |
| 290 | 2026-12-14 | [a93eff27](https://github.com/xeenz99/MyCinema/commit/a93eff2749fbc213615556d11de0e60c5347f185) | Corregge i selettori multipli della nuova UI |
| 291 | 2026-12-14 | [60b45dad](https://github.com/xeenz99/MyCinema/commit/60b45dad896c9768a190e0462689dfa7f9f5b248) | Corregge il test selettori e il filtro delle prove UI |
| 292 | 2026-12-14 | [6b6a0d45](https://github.com/xeenz99/MyCinema/commit/6b6a0d45ba43f78f4f1f8e9f677caf46bb94325e) | Corregge i selettori CSS multipli della nuova UI |
| 293 | 2026-12-14 | [05f8dcbc](https://github.com/xeenz99/MyCinema/commit/05f8dcbc54e938d185026450755c22def194ad77) | Usa querySelectorAll per i gruppi di controlli UI |
| 294 | 2026-12-14 | [7b579257](https://github.com/xeenz99/MyCinema/commit/7b579257b2ece2e5b341df377b4ea78055cfa19b) | Corregge il controllo automatico dei selettori multipli |
| 295 | 2026-12-14 | [1c378219](https://github.com/xeenz99/MyCinema/commit/1c378219cbf5ca53aae34532f11d2a501e0ae05f) | Fa fallire le prove UI in presenza di errori JavaScript |
| 296 | 2026-12-14 | [0cfbb22d](https://github.com/xeenz99/MyCinema/commit/0cfbb22dd0d3416056450b4364e0b9acb226d3e0) | Aggiunge una verifica visiva una tantum della nuova UI |
| 297 | 2026-12-14 | [e304184b](https://github.com/xeenz99/MyCinema/commit/e304184bc62c0159b0cba08704c17b8a7483c735) | Verifica anche l'avvio reale della nuova grafica nell'installer |
| 298 | 2026-12-14 | [524b7e8d](https://github.com/xeenz99/MyCinema/commit/524b7e8dffa40b807094109a620d92d273b58e8c) | Acquisisce la finestra reale della nuova grafica nei test installer |
| 299 | 2026-12-14 | [bf2908ec](https://github.com/xeenz99/MyCinema/commit/bf2908ecbcff1524a76b5d31a88ff4883078c7b3) | Corregge l'indentazione del test finestra nell'installer |
| 300 | 2026-12-14 | [293e2828](https://github.com/xeenz99/MyCinema/commit/293e282876171fdc26a95f07bf824a0d12f0df15) | Condivide il componente KPI con il Centro controllo server |

### Interventi 301–400

| N. | Data | Commit | Scopo della modifica |
|---|---|---|---|
| 301 | 2026-12-14 | [4b508f1e](https://github.com/xeenz99/MyCinema/commit/4b508f1e9fe59cab4f920f9cce87aadf7e0f0198) | Rende ripetibile la verifica visiva dopo correzioni UI |
| 302 | 2026-12-14 | [1903860a](https://github.com/xeenz99/MyCinema/commit/1903860a8df3017edf211aa4c4fed88e8b9fa65f) | Rende ripetibile la verifica visiva completa della nuova UI |
| 303 | 2026-12-14 | [2d9c49d1](https://github.com/xeenz99/MyCinema/commit/2d9c49d1fb640cef92d40ce35b1069b7b0457536) | Corregge il selettore dei comandi streaming |
| 304 | 2026-12-14 | [ed266628](https://github.com/xeenz99/MyCinema/commit/ed2666282fbf0f807757b14cce13177f229f2d60) | Usa selettori multipli per i comandi dei dispositivi |
| 305 | 2026-12-14 | [862daaa1](https://github.com/xeenz99/MyCinema/commit/862daaa1fc875ef78ef878a362779592d5927a6c) | Evita il bordo di focus decorativo sui titoli pagina |
| 306 | 2026-12-14 | [934e01ce](https://github.com/xeenz99/MyCinema/commit/934e01ce9c84ae1ae6db6131cbf4b399bf76b066) | Rimuove il workflow temporaneo di verifica UI |
| 307 | 2026-12-14 | [73489cd8](https://github.com/xeenz99/MyCinema/commit/73489cd8a24368463b02539b32c20543e664a173) | Pubblica release soltanto da tag stabile |
| 308 | 2026-12-14 | [8db8d4fd](https://github.com/xeenz99/MyCinema/commit/8db8d4fd59f78d2c7002cdd0f88ba15ae3034b0c) | Aggiunge schermate responsive della nuova UI |
| 309 | 2026-12-14 | [4c7cce4d](https://github.com/xeenz99/MyCinema/commit/4c7cce4d1ecd7913e4ac94bb2c04bd66168efb5b) | Rende obbligatoria la verifica della finestra desktop |
| 310 | 2026-12-14 | [58b39aa8](https://github.com/xeenz99/MyCinema/commit/58b39aa8a210f9f87aeb010d830b3802079c42fe) | Esegue la verifica visiva quando cambia il test UI |
| 311 | 2026-12-14 | [4381f38b](https://github.com/xeenz99/MyCinema/commit/4381f38b623a8c6e58fb5723ea5a86487b992bc3) | Verifica che gli screenshot UI siano effettivamente creati |
| 312 | 2026-12-14 | [9bacf149](https://github.com/xeenz99/MyCinema/commit/9bacf14900b73522fc353cf4e86e3e9138b947bc) | Ripara il selettore delle prove visive nel workflow |
| 313 | 2026-12-14 | [759751e5](https://github.com/xeenz99/MyCinema/commit/759751e56ff81ffec563ffa3a42f0b1c22360855) | Ripara il workflow prove e rimuove le copie duplicate |
| 314 | 2026-12-14 | [1748b012](https://github.com/xeenz99/MyCinema/commit/1748b01203cbd0c15a34dcb1faa4c4c59ae4f111) | Completa la regola PowerShell delle prove visive |
| 315 | 2026-12-14 | [602a4819](https://github.com/xeenz99/MyCinema/commit/602a4819c2b066624e4e658b7966bcef963d24ab) | Rimuove la riga duplicata nel selettore delle prove |
| 316 | 2026-12-14 | [8bd3ea70](https://github.com/xeenz99/MyCinema/commit/8bd3ea7082d33841af561565d4cd72a690736895) | Estende la verifica responsive alla pagina streaming |
| 317 | 2026-12-14 | [52e2f420](https://github.com/xeenz99/MyCinema/commit/52e2f4202e7d0c6701823cea3e51560c8d66cdd4) | Convalida gli screenshot della nuova interfaccia |
| 318 | 2026-12-14 | [aa9f3417](https://github.com/xeenz99/MyCinema/commit/aa9f3417dc41a16d269f7fd1f0d65e9c0bbfee04) | Adatta i pannelli e le intestazioni agli schermi smartphone |
| 319 | 2026-12-14 | [4311e2d3](https://github.com/xeenz99/MyCinema/commit/4311e2d31ec72e65608721ef4781ca1fce0b8312) | Corregge il layout mobile della Home e delle pagine standard |
| 320 | 2026-12-14 | [c6c5af58](https://github.com/xeenz99/MyCinema/commit/c6c5af58a43d5c311f4c154978719c7cdc0125fa) | Corregge gli spazi e i pulsanti delle pagine su smartphone |
| 321 | 2026-12-14 | [9789bfcf](https://github.com/xeenz99/MyCinema/commit/9789bfcffda41e432e0eba134725df2648170eca) | Contiene gli elementi e i badge nelle schermate mobile |
| 322 | 2026-12-14 | [eff5bd5e](https://github.com/xeenz99/MyCinema/commit/eff5bd5ee33ef7c37e59bacd9989c5fb0c177f40) | Fa andare a capo gli stati e le schede TV su smartphone |
| 323 | 2026-12-14 | [667c7a36](https://github.com/xeenz99/MyCinema/commit/667c7a3668511f04eacdf6cafa7e3eac795d6658) | Impila gli stati di streaming per evitare tagli su smartphone |
| 324 | 2026-12-14 | [18e55cc9](https://github.com/xeenz99/MyCinema/commit/18e55cc95aeed6659dc983eed8f5f0f3875e16d8) | Aggiunge una prova per gli stati streaming su smartphone |
| 325 | 2026-12-14 | [95d4c995](https://github.com/xeenz99/MyCinema/commit/95d4c995e99e35ad0bd294b156d792ba7aa6de16) | Rende leggibili gli stati di rete su smartphone |
| 326 | 2026-12-14 | [76809d4e](https://github.com/xeenz99/MyCinema/commit/76809d4e599c31a717f3535f27ce051359156b93) | Dispone le schede TV in due colonne su smartphone |
| 327 | 2026-12-14 | [5f1bfa8a](https://github.com/xeenz99/MyCinema/commit/5f1bfa8a6cba9adb216667bb5321553ad80c8529) | Verifica la disposizione delle schede TV su smartphone |
| 328 | 2026-12-14 | [a96b093b](https://github.com/xeenz99/MyCinema/commit/a96b093b6bd1784aff4e8e7a30bd7ed10c95f9c9) | Limita le schede TV alla larghezza disponibile su smartphone |
| 329 | 2026-12-14 | [25aa23d6](https://github.com/xeenz99/MyCinema/commit/25aa23d6b0c859837508aa63eeb2f7b3987fcf7f) | Mostra tutte le schede TV senza tagli sui display piccoli |
| 330 | 2026-12-14 | [6fedeb53](https://github.com/xeenz99/MyCinema/commit/6fedeb535e9a3785d0be5ba68bf4e15d46652433) | Evita il taglio dei testi nella vetrina Home su smartphone |
| 331 | 2026-12-14 | [22968b79](https://github.com/xeenz99/MyCinema/commit/22968b79431744ce3bf4340bd9808285c83aea70) | Aggiunge una verifica per il testo della vetrina mobile |
| 332 | 2026-12-14 | [c8371aef](https://github.com/xeenz99/MyCinema/commit/c8371aef2b29cab2d70774e5edc1875e0daae295) | Esegue gli screenshot quando cambiano i controlli responsive |
| 333 | 2026-12-14 | [a1181f00](https://github.com/xeenz99/MyCinema/commit/a1181f000df36e19e91f98813d4fef98bdd1fb75) | Ripara il selettore dei test visuali e rimuove la coda duplicata |
| 334 | 2026-12-14 | [3d387120](https://github.com/xeenz99/MyCinema/commit/3d3871202dd49f56604453c7a534d9dd08aa9607) | Ripristina il flag giro e abilita le prove visuali sui workflow |
| 335 | 2026-12-14 | [7c9eb9a0](https://github.com/xeenz99/MyCinema/commit/7c9eb9a019d32c08a30b5cb1cbe8426d5c6dcc57) | Corregge il blocco PowerShell dei controlli e ripulisce il workflow |
| 336 | 2026-12-14 | [074ab49b](https://github.com/xeenz99/MyCinema/commit/074ab49b0841cf4d562601eef7b20ab38ec336ad) | Vincola la vetrina Home alla larghezza reale dello smartphone |
| 337 | 2026-12-14 | [99921c58](https://github.com/xeenz99/MyCinema/commit/99921c58d6a3e7809ec75441f78195211f11527e) | Verifica che la vetrina mobile usi la larghezza del viewport |
| 338 | 2026-12-14 | [70ab7d9a](https://github.com/xeenz99/MyCinema/commit/70ab7d9ad3878f4ce636f1306773d2707903885a) | Espone lo stato dei selettori ai lettori di schermo |
| 339 | 2026-12-14 | [66e0bc8e](https://github.com/xeenz99/MyCinema/commit/66e0bc8e6028b4b45934f0e19a4f34b570e107e3) | Identifica i file nei comandi di controllo audio e sottotitoli |
| 340 | 2026-12-14 | [eb013874](https://github.com/xeenz99/MyCinema/commit/eb013874ffeedac6e212b2565dc072ba3f72f365) | Estende il calendario delle uscite a trenta giorni |
| 341 | 2026-12-14 | [f22fc0bc](https://github.com/xeenz99/MyCinema/commit/f22fc0bcec3e27e6efe938bef2e831916088e4a6) | Rende leggibili le date del calendario delle uscite |
| 342 | 2026-12-14 | [5bee4efe](https://github.com/xeenz99/MyCinema/commit/5bee4efe19a39c6be145959978b49f0ea7a926c7) | Aggiunge statistiche di visione precise per giorno e periodo |
| 343 | 2026-12-14 | [4b81dd42](https://github.com/xeenz99/MyCinema/commit/4b81dd42dedfae90bbb13e6ee9a8b888d1668644) | Corregge i casi di confronto delle statistiche |
| 344 | 2026-12-14 | [c84e960c](https://github.com/xeenz99/MyCinema/commit/c84e960c5e44413815db74c71930ade08d5d1c1d) | Corregge il percorso di importazione del test statistiche |
| 345 | 2026-12-14 | [6a2d11c0](https://github.com/xeenz99/MyCinema/commit/6a2d11c0b7022b4f11b7047516655b430cbf23a4) | Corregge il totale atteso nel test dei 30 giorni |
| 346 | 2026-12-14 | [bd02c6f8](https://github.com/xeenz99/MyCinema/commit/bd02c6f800b2ef1f51a84d2b1b470e5d53019b3d) | Aggiunge la cronologia delle ultime riproduzioni |
| 347 | 2026-12-14 | [d0cddb76](https://github.com/xeenz99/MyCinema/commit/d0cddb76998601c9f47f71fb77507b5391e005d8) | Documenta audit e architettura dei profili multipli |
| 348 | 2026-12-14 | [e13f0ec7](https://github.com/xeenz99/MyCinema/commit/e13f0ec71ecccadadea8e405b13a72ed0a92181b) | Nasconde la password Jellyfin dalla schermata MyCinema |
| 349 | 2026-12-14 | [ec9df2f6](https://github.com/xeenz99/MyCinema/commit/ec9df2f63ca6c68f4aee912bf9cb77e2529e91de) | Corregge il testo di configurazione Jellyfin |
| 350 | 2026-12-14 | [11e9b03c](https://github.com/xeenz99/MyCinema/commit/11e9b03ce7035e3814ea6b0e1c1daf1d63b40ad7) | Aggiunge archivio credenziali protetto da Windows DPAPI |
| 351 | 2026-12-14 | [31cb6797](https://github.com/xeenz99/MyCinema/commit/31cb6797e31ffd9a8b1c7e9e76928e682e288538) | Integra le prove DPAPI nel workflow di ciclo vita |
| 352 | 2026-12-14 | [fb69805d](https://github.com/xeenz99/MyCinema/commit/fb69805d46d5ff5e4f44b46c3b84ba541bcc97fc) | Corregge il percorso di importazione del test DPAPI |
| 353 | 2026-12-14 | [56b90edd](https://github.com/xeenz99/MyCinema/commit/56b90edd0e1391e7a9a76452c65a34fe6c488b22) | Aggiunge il registro locale dei profili Jellyfin |
| 354 | 2026-12-14 | [250fb8f4](https://github.com/xeenz99/MyCinema/commit/250fb8f4c53e1b3280dc020895d5024aa1080eed) | Rende affidabile il trascinamento e corregge il gate del workflow |
| 355 | 2026-12-14 | [e902c0ab](https://github.com/xeenz99/MyCinema/commit/e902c0ab552e5a6e089a3019dc3d4344690aa0e6) | Rende affidabile la prova del trascinamento finestra |
| 356 | 2026-12-14 | [78a33fe1](https://github.com/xeenz99/MyCinema/commit/78a33fe1c7323a6f768b7c1801bd860dda9226f3) | Esegue la prova finestra quando cambia la barra superiore |
| 357 | 2026-12-14 | [41979792](https://github.com/xeenz99/MyCinema/commit/419797920993f6821b5efd9b028bcd2d25d71ad6) | Ripristina il workflow prove e attiva il test mirato della finestra |
| 358 | 2026-12-14 | [2ad79377](https://github.com/xeenz99/MyCinema/commit/2ad7937776ba11e1ad1db1d5aa6df011a9c8bda9) | Consolida il test mirato del trascinamento finestra |
| 359 | 2026-12-14 | [d47f3faa](https://github.com/xeenz99/MyCinema/commit/d47f3faa86a07af98cbbf1a9cc5c6e534e0c1d0f) | Corregge la simulazione del trascinamento nativo |
| 360 | 2026-12-14 | [0ab97670](https://github.com/xeenz99/MyCinema/commit/0ab97670d59d274856aac1471f08c5648fa429d2) | Corregge le coordinate del trascinamento finestra |
| 361 | 2026-12-14 | [ab74d487](https://github.com/xeenz99/MyCinema/commit/ab74d48769aedc71d0f2edc672d4490704bb1759) | Allinea il test al trascinamento nativo Windows |
| 362 | 2026-12-14 | [7d2fb869](https://github.com/xeenz99/MyCinema/commit/7d2fb8698328948ba129a1d61288f25934acdff1) | Cattura subito il punto iniziale del trascinamento finestra |
| 363 | 2026-12-14 | [6ed402ce](https://github.com/xeenz99/MyCinema/commit/6ed402cea740cbb93ec7fc40aadf705e1becda15) | Verifica il trascinamento tramite input reale della barra |
| 364 | 2026-12-14 | [e99824b0](https://github.com/xeenz99/MyCinema/commit/e99824b013ff9796ab0c78882e8694d9cba9089c) | Aggiunge diagnosi dettagliata alla prova della finestra |
| 365 | 2026-12-14 | [3e21a9b8](https://github.com/xeenz99/MyCinema/commit/3e21a9b887cf07b235042c5bad811fd1ca9fcf88) | Introduce percorsi personali isolati per profilo |
| 366 | 2026-12-14 | [bdfed094](https://github.com/xeenz99/MyCinema/commit/bdfed094841efb2b3381248ad053139a34044f60) | Collega cronologia ai percorsi personali |
| 367 | 2026-12-14 | [6c3dfd2b](https://github.com/xeenz99/MyCinema/commit/6c3dfd2b351ace0441175bad45218db2a9cc3de4) | Separa la lista da vedere e salva in modo atomico |
| 368 | 2026-12-14 | [57b031e2](https://github.com/xeenz99/MyCinema/commit/57b031e298de9cd1f04566c9f3365ebd2358fd25) | Rende sicuro il salvataggio dei dati per profilo |
| 369 | 2026-12-14 | [253984f0](https://github.com/xeenz99/MyCinema/commit/253984f090370fc26641bb235c43200f3622405a) | Aggiunge test di isolamento dati personali tra profili |
| 370 | 2026-12-14 | [17e9ca47](https://github.com/xeenz99/MyCinema/commit/17e9ca47e53ddb213fffd4a9a11ac54b6aed2c7a) | Integra le prove di isolamento profili nel controllo lifecycle |
| 371 | 2026-12-14 | [7cc44de8](https://github.com/xeenz99/MyCinema/commit/7cc44de815bee3f512a769d4e6e2d130c79db869) | Instrada i nuovi moduli profilo alle prove lifecycle |
| 372 | 2026-12-14 | [4e30b951](https://github.com/xeenz99/MyCinema/commit/4e30b951dd67ba2290a638cf0b16b81058c88eb1) | Separa i dati personali dei profili senza migrare il profilo esistente |
| 373 | 2026-12-14 | [3e5f89dc](https://github.com/xeenz99/MyCinema/commit/3e5f89dc2fdb6c1a61cbc3d4b018f1632e965d41) | Rende portabili le prove dei percorsi profilo |
| 374 | 2026-12-14 | [39c90ee3](https://github.com/xeenz99/MyCinema/commit/39c90ee3c03f08a45972c076308da30d453c4169) | Verifica isolamento dati personali preservando i file legacy |
| 375 | 2026-12-14 | [ebae5736](https://github.com/xeenz99/MyCinema/commit/ebae5736cc1816edac3148946862ee773ee3fee0) | Aggiorna lo stato documentato dell'isolamento profili |
| 376 | 2026-12-14 | [4383470b](https://github.com/xeenz99/MyCinema/commit/4383470ba2864ff98e4492c5319cc3db6d34de11) | Aggiunge lo stato esplicito della migrazione del profilo legacy |
| 377 | 2026-12-14 | [cfbb1511](https://github.com/xeenz99/MyCinema/commit/cfbb15116c014e0d9da9c46fc1593a96c6fd1088) | Mantiene il profilo legacy attivo fino alla migrazione verificata |
| 378 | 2026-12-14 | [3864419c](https://github.com/xeenz99/MyCinema/commit/3864419c3c95017149ac6c05659514e5a3b54a54) | Aggiunge i test dei percorsi personali alla suite lifecycle |
| 379 | 2026-12-14 | [08ce82fc](https://github.com/xeenz99/MyCinema/commit/08ce82fca4e55bf1106641db1f254c62bc11476a) | Corregge la sintassi YAML del workflow profili |
| 380 | 2026-12-14 | [498b3c49](https://github.com/xeenz99/MyCinema/commit/498b3c494b00932aa2f3ac177aea7dc6608c5b67) | Corregge il separatore di riga nel percorso profilo |
| 381 | 2026-12-14 | [9983b555](https://github.com/xeenz99/MyCinema/commit/9983b5557d5a528ac5292ab4999296321acb24e3) | Verifica il passaggio al percorso nuovo solo dopo migrazione |
| 382 | 2026-12-14 | [4215997b](https://github.com/xeenz99/MyCinema/commit/4215997b252db91f95ee82400066ab55c902894c) | Usa un contesto profilo coerente per risolvere i percorsi |
| 383 | 2026-12-14 | [45db9b2b](https://github.com/xeenz99/MyCinema/commit/45db9b2ba0d54ef5ee6c2948618a5356606f3794) | Valida il flag di migrazione dei profili |
| 384 | 2026-12-14 | [5bbf6eec](https://github.com/xeenz99/MyCinema/commit/5bbf6eec28cbea6b5d50eb617f8d484359ba4eb2) | Aggiorna lo stato dell'implementazione profili |
| 385 | 2026-12-14 | [144eff5e](https://github.com/xeenz99/MyCinema/commit/144eff5e92da804a697b34bca7cd3fddb3bd2160) | Corregge il contesto profilo usato per i percorsi |
| 386 | 2026-12-14 | [5e5c7ae3](https://github.com/xeenz99/MyCinema/commit/5e5c7ae379b54719361bbdaac35dc66932b4d18c) | Collega autenticazione Jellyfin ai profili e cifra i token con DPAPI |
| 387 | 2026-12-14 | [9c0820f6](https://github.com/xeenz99/MyCinema/commit/9c0820f60ee2fd1af5e7684f830f69b62ac4b231) | Verifica ogni identità Jellyfin rispetto al profilo attivo |
| 388 | 2026-12-14 | [b31b1c3c](https://github.com/xeenz99/MyCinema/commit/b31b1c3cb08e4791bc5698e5c2577fcd0d854aa6) | Usa il token Jellyfin del profilo attivo |
| 389 | 2026-12-14 | [1697fdd9](https://github.com/xeenz99/MyCinema/commit/1697fdd9cf243cca7e277e62eeb7e9bc2cb0ba34) | Usa il token Jellyfin del profilo attivo |
| 390 | 2026-12-14 | [f655cd53](https://github.com/xeenz99/MyCinema/commit/f655cd5345a08db2180116d6c27d614acb67f00e) | Usa il token Jellyfin del profilo attivo |
| 391 | 2026-12-14 | [513116ac](https://github.com/xeenz99/MyCinema/commit/513116ac59981a5bf0407d406b89fac8d00cdcc4) | Usa il token Jellyfin del profilo attivo |
| 392 | 2026-12-14 | [36fe04d4](https://github.com/xeenz99/MyCinema/commit/36fe04d4eea440e220f12f015eaf3430acc01489) | Aggiunge prove di autenticazione Jellyfin per profilo |
| 393 | 2026-12-14 | [50a2bdbd](https://github.com/xeenz99/MyCinema/commit/50a2bdbd0d276c8871059d5dc01156aea008b1e0) | Integra le prove di autenticazione Jellyfin per profilo |
| 394 | 2026-12-14 | [537ad819](https://github.com/xeenz99/MyCinema/commit/537ad81986e9094833f8f52c2b422d885dbb4166) | Corregge la sintassi YAML del workflow autenticazione profili |
| 395 | 2026-12-14 | [59f144fd](https://github.com/xeenz99/MyCinema/commit/59f144fd8b65e362db7387c9ddc359caba8e1891) | Rende sicuro il recupero delle credenziali durante la configurazione Jellyfin |
| 396 | 2026-12-14 | [2662a6c2](https://github.com/xeenz99/MyCinema/commit/2662a6c2c184fe7ab393706fcb9aba52acf37b40) | Aggiunge verifiche identità e cambio token tra profili |
| 397 | 2026-12-14 | [17ba969f](https://github.com/xeenz99/MyCinema/commit/17ba969fd6e1c1a6c6756e6ff7c0ae57a150aa9c) | Aggiunge la creazione autenticata di profili Jellyfin separati |
| 398 | 2026-12-14 | [a4291ad5](https://github.com/xeenz99/MyCinema/commit/a4291ad5853bdad29c5c0053497d2e68526119b1) | Verifica creazione profilo dopo autenticazione Jellyfin |
| 399 | 2026-12-14 | [80c04b6a](https://github.com/xeenz99/MyCinema/commit/80c04b6a213daaba0c03c3513a96979a7497dfca) | Aggiunge la verifica dell'identità prima del cambio profilo |
| 400 | 2026-12-14 | [511c852f](https://github.com/xeenz99/MyCinema/commit/511c852f56c1a69cd9eb07406a1bae9db11f4bf5) | Aggiunge gestione account e cambio profilo Jellyfin |

### Interventi 401–500

| N. | Data | Commit | Scopo della modifica |
|---|---|---|---|
| 401 | 2026-12-14 | [6c594c8e](https://github.com/xeenz99/MyCinema/commit/6c594c8e7f139adec3bce51ab76018e3a8030e20) | Rimuove un residuo inutilizzato dalla finestra di autenticazione |
| 402 | 2026-12-14 | [0d1c09af](https://github.com/xeenz99/MyCinema/commit/0d1c09afa227d9e2b5f1b8243eba9a37906b70d9) | Collega la pagina Jellyfin al profilo attivo e alle credenziali cifrate |
| 403 | 2026-12-14 | [347f9c8e](https://github.com/xeenz99/MyCinema/commit/347f9c8e5042c07b27d8baf7496f6b2f5626116b) | Usa il token cifrato del profilo attivo nella manutenzione Jellyfin |
| 404 | 2026-12-14 | [d27d5f68](https://github.com/xeenz99/MyCinema/commit/d27d5f68dcaf795fab326aeb68fc4d72e168131b) | Consente di verificare e migrare il profilo principale anche dopo un cambio account |
| 405 | 2026-12-14 | [2a1b9d64](https://github.com/xeenz99/MyCinema/commit/2a1b9d64f2f74f7746844d2ff61b028d91f1ec41) | Verifica migrazione del profilo principale anche durante il cambio account |
| 406 | 2026-12-14 | [5841b2d3](https://github.com/xeenz99/MyCinema/commit/5841b2d35b1b43f6d8aa15b31c48defc4d0bac4c) | Ricarica l'identità aggiornata dopo la migrazione legacy |
| 407 | 2026-12-14 | [4bc2b1a6](https://github.com/xeenz99/MyCinema/commit/4bc2b1a65170d281ee997ac2f549cad24436782d) | Aggiunge un controllo locale delle credenziali senza richieste di rete |
| 408 | 2026-12-14 | [cddbef93](https://github.com/xeenz99/MyCinema/commit/cddbef9381f1b9d38c6fb5935e61c721cad66167) | Evita richieste di rete nei controlli locali di disponibilità Jellyfin |
| 409 | 2026-12-14 | [ee9951a8](https://github.com/xeenz99/MyCinema/commit/ee9951a84cadc6ea0c20f7651d94fa8c1e26fab6) | Evita richieste di rete nei controlli locali di disponibilità Jellyfin |
| 410 | 2026-12-14 | [e9b969e5](https://github.com/xeenz99/MyCinema/commit/e9b969e58992c2fc7b112f9be49dd6d886852cc6) | Evita richieste di rete nei controlli locali di disponibilità Jellyfin |
| 411 | 2026-12-14 | [db0512e6](https://github.com/xeenz99/MyCinema/commit/db0512e66e4f360ece99634f3e7e452dc39f442f) | Evita richieste di rete nei controlli locali di disponibilità Jellyfin |
| 412 | 2026-12-14 | [8f8eef14](https://github.com/xeenz99/MyCinema/commit/8f8eef144e24b2a4e71fa154e53bef06bc0d60eb) | Evita richieste di rete nei controlli locali di disponibilità Jellyfin |
| 413 | 2026-12-14 | [62119457](https://github.com/xeenz99/MyCinema/commit/6211945793dec5427c2d0683214473dcd0b3e1be) | Include lo stato di pulizia tra i dati personali del profilo |
| 414 | 2026-12-14 | [085a8186](https://github.com/xeenz99/MyCinema/commit/085a8186c4bf308973dcc71ea9bab57092c9b796) | Separa lo stato della pulizia automatica per profilo |
| 415 | 2026-12-14 | [98a8084d](https://github.com/xeenz99/MyCinema/commit/98a8084d2321e9a896f4e0b7cc2027641af03a08) | Aggiunge prove di isolamento dello stato di pulizia tra profili |
| 416 | 2026-12-14 | [85c6ab4d](https://github.com/xeenz99/MyCinema/commit/85c6ab4d56d033f566d850b9bf6067d492695376) | Integra lo stato pulizia profilo nei controlli automatici |
| 417 | 2026-12-14 | [2383af2b](https://github.com/xeenz99/MyCinema/commit/2383af2b83be179e6dcaab3c795c42cda53ad928) | Aggiorna l'audit multi-profilo con le funzioni implementate |
| 418 | 2026-12-14 | [d018b898](https://github.com/xeenz99/MyCinema/commit/d018b8981ba7bdcf65e96da3950de1f1ccbb05dd) | Rimuove eventuali segreti legacy rimasti dopo la migrazione DPAPI |
| 419 | 2026-12-14 | [a0a8734a](https://github.com/xeenz99/MyCinema/commit/a0a8734a9c156d75bba00a9c27ddea7471b2fccc) | Aggiorna la descrizione dei file personali supportati |
| 420 | 2026-12-14 | [9affe22c](https://github.com/xeenz99/MyCinema/commit/9affe22cfa602a7e1ea6f3faa6fe3eeb2caf9b54) | Verifica pulizia delle vecchie credenziali e controllo locale del token |
| 421 | 2026-12-14 | [c5d714f8](https://github.com/xeenz99/MyCinema/commit/c5d714f88d1087670b2260fc6c420959851e5fc5) | Aggiunge migrazione reversibile dei dati legacy dopo backup verificato |
| 422 | 2026-12-14 | [e6f6f833](https://github.com/xeenz99/MyCinema/commit/e6f6f833820ae2092ec0d86dde06976d1c21b9d7) | Aggiunge prove di migrazione legacy reversibile con backup |
| 423 | 2026-12-14 | [e2c8b706](https://github.com/xeenz99/MyCinema/commit/e2c8b706611441d1990be9a6e8cbe7f61a14261e) | Aggiunge la migrazione guidata e reversibile del profilo principale |
| 424 | 2026-12-14 | [b4818cbe](https://github.com/xeenz99/MyCinema/commit/b4818cbe6fe63c0ddebf83db8773696c2d038ec5) | Documenta la migrazione guidata con backup verificato |
| 425 | 2026-12-14 | [1e510a3f](https://github.com/xeenz99/MyCinema/commit/1e510a3f03b97fba221ab70f6f29c76ed6050ee1) | Include i segnalibri della modalità sonno nei dati personali |
| 426 | 2026-12-14 | [f620ff51](https://github.com/xeenz99/MyCinema/commit/f620ff51dfebb413d7eef1dbbe55e1fb500a0005) | Separa i segnalibri della modalità sonno per profilo |
| 427 | 2026-12-14 | [9bd3d237](https://github.com/xeenz99/MyCinema/commit/9bd3d237a8553a89ef2a5429bb2715a8a612b263) | Aggiunge prove di isolamento dei segnalibri sonno |
| 428 | 2026-12-14 | [862b0f63](https://github.com/xeenz99/MyCinema/commit/862b0f6371483bc5a549fca18a3ea139c4e0ee8d) | Aggiunge sonno.json alla migrazione del profilo principale |
| 429 | 2026-12-14 | [f8aafe71](https://github.com/xeenz99/MyCinema/commit/f8aafe71eb3b6dfd9fbc0665c4c90032376f25cf) | Estende il test di migrazione allo stato della modalità sonno |
| 430 | 2026-12-14 | [560fee99](https://github.com/xeenz99/MyCinema/commit/560fee994b2ce9f84a4a39d70057001bf2d55d22) | Integra sonno.json nelle prove automatiche dei profili |
| 431 | 2026-12-14 | [2b9f4fd5](https://github.com/xeenz99/MyCinema/commit/2b9f4fd5de19210cf461ddbdd7fbb5281549a1d2) | Aggiorna l'elenco dei dati personali con sonno.json |
| 432 | 2026-12-14 | [680ef70a](https://github.com/xeenz99/MyCinema/commit/680ef70a7d1e8d678d78fe050825d2dbf540f226) | Include le conferme dei contenuti visti dal telefono nei dati personali |
| 433 | 2026-12-14 | [d295b0a8](https://github.com/xeenz99/MyCinema/commit/d295b0a855ec748e6d867e9298621f7957dd8942) | Separa per profilo le conferme dei contenuti visti dal telefono |
| 434 | 2026-12-14 | [9b89ee87](https://github.com/xeenz99/MyCinema/commit/9b89ee87061e7df568053d386032ba73c73db293) | Aggiunge prove di isolamento delle conferme dal telefono |
| 435 | 2026-12-14 | [6e1d31c4](https://github.com/xeenz99/MyCinema/commit/6e1d31c40bb16f4654139460f6d4119a5053592d) | Migra le conferme telefoniche legacy solo al profilo principale |
| 436 | 2026-12-14 | [76f7c4ef](https://github.com/xeenz99/MyCinema/commit/76f7c4ef5827571d4a4e8b078b8a9aaabc705dba) | Aggiunge test di migrazione delle conferme telefoniche legacy |
| 437 | 2026-12-14 | [0b78a866](https://github.com/xeenz99/MyCinema/commit/0b78a8666a70e5b3e4bab233c1a5d8fa4853aa8d) | Documenta le conferme telefoniche come dati personali |
| 438 | 2026-12-14 | [3461f48b](https://github.com/xeenz99/MyCinema/commit/3461f48bed2f3f0699c32eb4d9e77d9498528430) | Estende i dati personali a raccolta e sincronizzazione |
| 439 | 2026-12-14 | [45f26092](https://github.com/xeenz99/MyCinema/commit/45f26092c6eed6e26df0b0826f66b6b202dd44f1) | Separa lo stato della Raccolta per profilo |
| 440 | 2026-12-14 | [18dc4e57](https://github.com/xeenz99/MyCinema/commit/18dc4e577b8220fcf6367123dc944f0892561e43) | Separa configurazione e registro sincronizzazione per profilo |
| 441 | 2026-12-14 | [8507d4ea](https://github.com/xeenz99/MyCinema/commit/8507d4ea8a18a66fc8dea175dfda7fbc2679c713) | Aggiunge prove isolamento Raccolta e sincronizzazione |
| 442 | 2026-12-14 | [fa73306a](https://github.com/xeenz99/MyCinema/commit/fa73306ad1f866296677ff0a540e412de3aa880c) | Separa le preferenze personali dal file impostazioni globale |
| 443 | 2026-12-14 | [a7967282](https://github.com/xeenz99/MyCinema/commit/a79672823462d8cc4970d3524ac04f10adfe495a) | Estende il test di migrazione a Raccolta e sincronizzazione |
| 444 | 2026-12-14 | [16e9417a](https://github.com/xeenz99/MyCinema/commit/16e9417a439e59e2a8918fc82348f6ed4277c077) | Documenta anche i dati personali di Raccolta e sincronizzazione |
| 445 | 2026-12-14 | [6b740830](https://github.com/xeenz99/MyCinema/commit/6b740830e7f193fa173ab0fc0d71b447fec70454) | Collega i moduli Raccolta e sincronizzazione al test profili |
| 446 | 2026-12-14 | [9a5ecf7b](https://github.com/xeenz99/MyCinema/commit/9a5ecf7bcf4f119b7c3562a06fa513e6bd21bf38) | Aggiunge preferenze personali ai percorsi per profilo |
| 447 | 2026-12-14 | [759935c6](https://github.com/xeenz99/MyCinema/commit/759935c64f7048234545993b5c1e72e80c8d0e6a) | Aggiunge prove di isolamento e migrazione delle preferenze |
| 448 | 2026-12-14 | [57857466](https://github.com/xeenz99/MyCinema/commit/57857466f6e170aa5f2bac27e5bf0794a14d79ea) | Integra le preferenze per profilo nei controlli lifecycle |
| 449 | 2026-12-14 | [277d90c6](https://github.com/xeenz99/MyCinema/commit/277d90c659db73632fa196a84d9d40149dac5864) | Include le preferenze del profilo nella migrazione protetta |
| 450 | 2026-12-14 | [1f9ee85c](https://github.com/xeenz99/MyCinema/commit/1f9ee85c5a52dd5ba5100965623aa0ca7973ae73) | Corregge i percorsi delle preferenze e dei registri sync |
| 451 | 2026-12-14 | [7509cb57](https://github.com/xeenz99/MyCinema/commit/7509cb57e5701fb51b8bc74826eb217fa7633951) | Verifica la migrazione delle preferenze personali |
| 452 | 2026-12-14 | [d7644b66](https://github.com/xeenz99/MyCinema/commit/d7644b66cd83e17cf31b331ad8db27f03a715607) | Allinea la classificazione dei dati personali alla nuova separazione |
| 453 | 2026-12-14 | [3dd991f9](https://github.com/xeenz99/MyCinema/commit/3dd991f957acca80cf854920b383e3e5a19980f0) | Corregge il riconoscimento dei registri sincronizzazione legacy |
| 454 | 2026-12-14 | [43edc9f3](https://github.com/xeenz99/MyCinema/commit/43edc9f3f7abcd898a2307aae96e83ee18925f65) | Corregge l'overlay delle preferenze senza sovrascrivere le impostazioni macchina |
| 455 | 2026-12-14 | [5bbb7643](https://github.com/xeenz99/MyCinema/commit/5bbb7643f864da76caf191b04cd082797c65201a) | Mantiene intatti i file preferenze legacy durante la migrazione |
| 456 | 2026-12-14 | [fb6fc769](https://github.com/xeenz99/MyCinema/commit/fb6fc7698590a4b8b33d62f0724ff698ed9c0c08) | Migra le preferenze legacy senza modificare gli archivi originali |
| 457 | 2026-12-14 | [0c5be795](https://github.com/xeenz99/MyCinema/commit/0c5be795243d492af308d8cd4d9e61e5bd8d7723) | Non sovrascrive le preferenze già presenti nel profilo principale |
| 458 | 2026-12-14 | [57f248cb](https://github.com/xeenz99/MyCinema/commit/57f248cbf17d489f3bb543f437e748afbaec60d5) | Conserva le preferenze già attive del profilo durante la migrazione |
| 459 | 2026-12-14 | [d7076c41](https://github.com/xeenz99/MyCinema/commit/d7076c41c16bf7509cc40735e7777d8cedbd69b3) | Verifica che la migrazione preservi le preferenze già attive |
| 460 | 2026-12-14 | [9ba1edce](https://github.com/xeenz99/MyCinema/commit/9ba1edceb4a6d47b7823ed27b0de45ebce8e8751) | Evita di scrivere nei profili preferenze predefinite mai personalizzate |
| 461 | 2026-12-14 | [1900f0ab](https://github.com/xeenz99/MyCinema/commit/1900f0abe0f54e0153a5c85cbc68453729e1c9f2) | Aggiorna l'audit dei dati personali e delle preferenze per profilo |
| 462 | 2026-12-14 | [2c8ec3fc](https://github.com/xeenz99/MyCinema/commit/2c8ec3fc5678aef96e0b01041a2cfe8f12e12bf1) | Verifica la migrazione delle preferenze legacy dal file impostazioni |
| 463 | 2026-12-14 | [b76c9999](https://github.com/xeenz99/MyCinema/commit/b76c99990a1672ba781ef266b138420e8b216c82) | Allinea il test al trasferimento sicuro delle preferenze nel profilo |
| 464 | 2026-12-14 | [34e7a447](https://github.com/xeenz99/MyCinema/commit/34e7a4474b75eeb0d262e828c5b5c5bc150cf3e3) | Aggiunge il ripristino selettivo e reversibile di un singolo profilo |
| 465 | 2026-12-14 | [2d42f550](https://github.com/xeenz99/MyCinema/commit/2d42f5508e3de4f13d6ab802cccbc679c955653b) | Aggiunge prove del ripristino selettivo e isolato dei profili |
| 466 | 2026-12-14 | [2539c55c](https://github.com/xeenz99/MyCinema/commit/2539c55cc62aab593376fcc93df5c67c71e05545) | Corregge il terminatore di riga nella copia delle preferenze migrate |
| 467 | 2026-12-14 | [db56df7d](https://github.com/xeenz99/MyCinema/commit/db56df7d1aa142e930cb136fb440e7bb09aaed49) | Aggiunge il ripristino di un singolo profilo dalla schermata Backup |
| 468 | 2026-12-14 | [45d26e12](https://github.com/xeenz99/MyCinema/commit/45d26e12276790d6e27eb8e2f2a4f5e727ceca43) | Verifica identità, credenziali e JSON prima del ripristino selettivo |
| 469 | 2026-12-14 | [3f359eac](https://github.com/xeenz99/MyCinema/commit/3f359eac38c75bafdc6827b94b907db9593a4b13) | Aggiorna l'audit profili e documenta il ripristino selettivo |
| 470 | 2026-12-14 | [f6670380](https://github.com/xeenz99/MyCinema/commit/f6670380cc2555fbe20e4ee453b82c342cc34171) | Verifica che le credenziali DPAPI del backup appartengano al profilo |
| 471 | 2026-12-14 | [3ff87278](https://github.com/xeenz99/MyCinema/commit/3ff8727892f6b37926d803f5da5690f97539d98a) | Chiude correttamente il file DPAPI durante la verifica del backup |
| 472 | 2026-12-14 | [649f053f](https://github.com/xeenz99/MyCinema/commit/649f053f0d7d61631a592b0a03fc3677234b6303) | Aggiunge prove di rifiuto per backup con identità o credenziali errate |
| 473 | 2026-12-14 | [2182139a](https://github.com/xeenz99/MyCinema/commit/2182139adfb64b00bfa2d355d97dff595c489a65) | Aggiorna lo stato finale dell'audit multi-profilo |
| 474 | 2026-12-14 | [95491339](https://github.com/xeenz99/MyCinema/commit/95491339d62ae957d25df2f5905eba975c12ff2e) | Rimuove credenziali residue quando il backup non ne prevede |
| 475 | 2026-12-14 | [89cdddec](https://github.com/xeenz99/MyCinema/commit/89cdddec5b9d498af3f5c061d7efa02037aa15fd) | Verifica la rimozione delle credenziali residue nel ripristino selettivo |
| 476 | 2026-12-14 | [23e55bbd](https://github.com/xeenz99/MyCinema/commit/23e55bbd3145f6654c2b92f8ab6fbb6ba31ab9ca) | Verifica il rollback dei dati se fallisce la pubblicazione delle credenziali |
| 477 | 2026-12-14 | [aadbc22c](https://github.com/xeenz99/MyCinema/commit/aadbc22c46bb46470ebb4f202b67789a9d468a3e) | Corregge la sintassi della prova di rollback selettivo |
| 478 | 2026-12-14 | [a60005a7](https://github.com/xeenz99/MyCinema/commit/a60005a74615ef44e0d801cc3d1e898f32f3ed8e) | Corregge la simulazione dell'errore per consentire il rollback |
| 479 | 2026-12-14 | [8e4f3c3e](https://github.com/xeenz99/MyCinema/commit/8e4f3c3ef49523a9faa1694a7fcf1fb26fda3650) | Corregge gli a capo nel messaggio di ripristino profilo |
| 480 | 2026-12-14 | [43c7c634](https://github.com/xeenz99/MyCinema/commit/43c7c634af08a4dfb8e5fedd1fed9d62d4cb716a) | Documenta le nuove verifiche di sicurezza del ripristino profilo |
| 481 | 2026-12-14 | [06a1e0c0](https://github.com/xeenz99/MyCinema/commit/06a1e0c0cf851faac164814769086468ad620de3) | Aggiunge prove UI per cambio profilo e recupero dopo errore |
| 482 | 2026-12-14 | [eae5311d](https://github.com/xeenz99/MyCinema/commit/eae5311d27c5ac0c3687f15bb9c57f4947e34234) | Collega i test UI dei profili alle prove mirate Windows |
| 483 | 2026-12-14 | [6b613d4d](https://github.com/xeenz99/MyCinema/commit/6b613d4d036a562475b3cef120445d68125209eb) | Esegue le prove UI del cambio profilo su Windows |
| 484 | 2026-12-14 | [97a4ea41](https://github.com/xeenz99/MyCinema/commit/97a4ea41ea65687c1bae19447ca75b0cf4dd1517) | Collega la UI profili alle prove mirate Windows |
| 485 | 2026-12-14 | [5d8f4559](https://github.com/xeenz99/MyCinema/commit/5d8f4559990bb46996b028f6b91edf986861f2eb) | Aggiunge prove UI per migrazione guidata del profilo principale |
| 486 | 2026-12-14 | [56b28615](https://github.com/xeenz99/MyCinema/commit/56b28615f0ce6f3199e0aa5cb661c0acfb67a685) | Verifica che la migrazione si blocchi se restano lavori attivi |
| 487 | 2026-12-14 | [185292a6](https://github.com/xeenz99/MyCinema/commit/185292a642fd0f81057231e98b332e1fea662486) | Aggiorna la documentazione delle prove UI automatizzate dei profili |
| 488 | 2026-12-14 | [100133af](https://github.com/xeenz99/MyCinema/commit/100133af54aaf3979578b180d731aa59c87f85c1) | Rende reversibile la pubblicazione parziale della migrazione profili |
| 489 | 2026-12-14 | [c733900d](https://github.com/xeenz99/MyCinema/commit/c733900dffc0c32e8e4588155d71739883520e22) | Aggiunge regressione per rollback della migrazione interrotta |
| 490 | 2026-12-14 | [ceb382cc](https://github.com/xeenz99/MyCinema/commit/ceb382cce4092f83b8c6f1752a28b1ad8731defb) | Raffina l'iniezione dell'errore nel test di rollback migrazione |
| 491 | 2026-12-14 | [40dfb61e](https://github.com/xeenz99/MyCinema/commit/40dfb61eab4eb5d5b0da50f3878aec763c0897a9) | Attiva le prove di migrazione profili quando cambia il relativo motore |
| 492 | 2026-12-14 | [7786bd3b](https://github.com/xeenz99/MyCinema/commit/7786bd3ba2366fe2cc0275110b75a5041544ff7b) | Aggiunge prova rollback se fallisce la pubblicazione del profilo |
| 493 | 2026-12-14 | [e5afffbf](https://github.com/xeenz99/MyCinema/commit/e5afffbfc6c1a2d95082ae3f40f7da2b10e96af8) | Corregge il punto di iniezione errore nel test di rollback profilo |
| 494 | 2026-12-14 | [64a9031c](https://github.com/xeenz99/MyCinema/commit/64a9031cbd57b583ad3d0143b0f03a9912c4db6f) | Aggiunge recupero automatico dei ripristini profilo interrotti |
| 495 | 2026-12-14 | [06f5e64c](https://github.com/xeenz99/MyCinema/commit/06f5e64c5914dd19506ec38a20826e0e650abdf8) | Registra journal persistente per il rollback dopo arresto improvviso |
| 496 | 2026-12-14 | [2002d774](https://github.com/xeenz99/MyCinema/commit/2002d7744c0f836e5fda48dff7b9315b5acc691e) | Recupera i ripristini profilo interrotti prima dell'avvio |
| 497 | 2026-12-14 | [6bde05a1](https://github.com/xeenz99/MyCinema/commit/6bde05a1662c654f8fa707d2a1cceb512ab40476) | Aggiunge test di recupero automatico dopo arresto improvviso |
| 498 | 2026-12-14 | [a220e3e3](https://github.com/xeenz99/MyCinema/commit/a220e3e3bd22e37facf7f6853d9effe5c3315e0d) | Aggiunge import per validare il journal di recupero |
| 499 | 2026-12-14 | [d531b6d7](https://github.com/xeenz99/MyCinema/commit/d531b6d783ff4dd1c97f14080be17e38be532fe1) | Rende ripetibile il recupero profilo dopo un secondo arresto |
| 500 | 2026-12-14 | [99319941](https://github.com/xeenz99/MyCinema/commit/993199415e8563b9e4e8b493091cb8e44fb7a188) | Corregge apertura del journal su Windows |

### Interventi 501–600

| N. | Data | Commit | Scopo della modifica |
|---|---|---|---|
| 501 | 2026-12-14 | [d3911f1d](https://github.com/xeenz99/MyCinema/commit/d3911f1d30e49bf88488ec2e3032690327f7773f) | Verifica che il recupero resti sicuro se si interrompe due volte |
| 502 | 2026-12-14 | [3ba724a7](https://github.com/xeenz99/MyCinema/commit/3ba724a7bd798831709d7f4af3b7fdb4b150f35b) | Esegue il recupero profili prima della migrazione iniziale |
| 503 | 2026-12-14 | [e726a6b3](https://github.com/xeenz99/MyCinema/commit/e726a6b3d89fc3b1f8717ec9a5e2195464f240b1) | Rafforza la validazione del journal di recupero profili |
| 504 | 2026-12-14 | [fedef9aa](https://github.com/xeenz99/MyCinema/commit/fedef9aa62f7bf119f105e83f268326b7b0f2830) | Aggiunge test per journal non supportati e conservazione dei dati |
| 505 | 2026-12-14 | [7d579b35](https://github.com/xeenz99/MyCinema/commit/7d579b350f0e99c943a852cf6d57acf972febcb6) | Corregge gli a capo nel messaggio di recupero profilo |
| 506 | 2026-12-14 | [7979a796](https://github.com/xeenz99/MyCinema/commit/7979a7963ed65e5808440f1703fa40d76709af48) | Rifiuta journal simbolici e versioni con tipo non valido |
| 507 | 2026-12-14 | [8ecd6616](https://github.com/xeenz99/MyCinema/commit/8ecd661656681fe196c89c8623f5b6f99b4a64fd) | Verifica che il journal rifiuti versioni con tipo errato |
| 508 | 2026-12-14 | [08108f8c](https://github.com/xeenz99/MyCinema/commit/08108f8cf829c395afcb39d96d3c62c70ee9a092) | Conserva staging non riconosciuti privi di journal |
| 509 | 2026-12-14 | [47b5075e](https://github.com/xeenz99/MyCinema/commit/47b5075ebfed15ced81839ec326e7b02d03b8e55) | Aggiunge test per staging senza journal e tutela dei file |
| 510 | 2026-12-14 | [d3b9a990](https://github.com/xeenz99/MyCinema/commit/d3b9a9903a42ab0c94bf096a91fc7667e61754ed) | Blocca ripristini con percorsi attivi di tipo inatteso |
| 511 | 2026-12-14 | [bb359666](https://github.com/xeenz99/MyCinema/commit/bb359666bf50c30330d74062220f7e38e7c4fab5) | Verifica che i percorsi profilo inattesi siano preservati |
| 512 | 2026-12-14 | [8076fd39](https://github.com/xeenz99/MyCinema/commit/8076fd39e501aaba513185d59c0c86f709fdd0fb) | Documenta il collaudo pratico e sicuro dei profili Windows |
| 513 | 2026-12-14 | [b444f2b3](https://github.com/xeenz99/MyCinema/commit/b444f2b31542765ab80904280a68d58ba0b4bdc4) | Definisce architettura versionata e rollback per beta progressive |
| 514 | 2026-12-14 | [840fdfa4](https://github.com/xeenz99/MyCinema/commit/840fdfa4c7c1a6d00a5c43808e20142aa1484874) | Aggiunge avviatore stabile con fallback versione precedente |
| 515 | 2026-12-14 | [e1c63e1f](https://github.com/xeenz99/MyCinema/commit/e1c63e1f2052eedcfbbb88af94492d4d34932d31) | Aggiunge test mirati per manifest e selezione versioni |
| 516 | 2026-12-14 | [f1946306](https://github.com/xeenz99/MyCinema/commit/f1946306b630240ef1efc0d09ebde655f1dbd255) | Segnala al launcher il completamento dell'avvio UI |
| 517 | 2026-12-14 | [d5bc8c2e](https://github.com/xeenz99/MyCinema/commit/d5bc8c2ec0f1dec84cf59855a44ef990bf9536be) | Installa le versioni in cartelle separate e avvia tramite launcher |
| 518 | 2026-12-14 | [b8b9cde7](https://github.com/xeenz99/MyCinema/commit/b8b9cde7ed618b65c2eb298fd2eecedee2cd896c) | Compila launcher versionato e testa prima dell'installer |
| 519 | 2026-12-14 | [ed6e6a16](https://github.com/xeenz99/MyCinema/commit/ed6e6a16810a1087abcb5b140c295568fb501430) | Verifica il fallback automatico alla versione precedente |
| 520 | 2026-12-14 | [09c656aa](https://github.com/xeenz99/MyCinema/commit/09c656aaf7ea8d4a4c690983659f6f13721a02ae) | Aggiunge backup pre-beta verificato e conservato fuori rotazione |
| 521 | 2026-12-14 | [1670b349](https://github.com/xeenz99/MyCinema/commit/1670b34949e46c4053ed31016c44807d421558a0) | Pulisce lo staging se la verifica del backup beta fallisce |
| 522 | 2026-12-14 | [9631f3ce](https://github.com/xeenz99/MyCinema/commit/9631f3ce22166b86af77bbbcaba94c48348f7687) | Aggiunge test per backup pre-beta, integrità e conservazione |
| 523 | 2026-12-14 | [f22c9c7f](https://github.com/xeenz99/MyCinema/commit/f22c9c7ff3f6e842d1fbb9b773ecf123e8ce62f8) | Blocca l'installazione beta se il backup verificato non riesce |
| 524 | 2026-12-14 | [72addc4b](https://github.com/xeenz99/MyCinema/commit/72addc4b99a560eb054b9ae903f8dcd2188184b8) | Testa il blocco obbligatorio del download beta senza backup valido |
| 525 | 2026-12-14 | [abce4116](https://github.com/xeenz99/MyCinema/commit/abce4116d9ab23b8a63a01aac48a58f2385d179b) | Aggiunge ricerca esplicita delle versioni beta GitHub |
| 526 | 2026-12-14 | [223eb621](https://github.com/xeenz99/MyCinema/commit/223eb62179be32cad1af6ccfaa8e44c5138f38a5) | Corregge il riconoscimento delle versioni semantiche beta |
| 527 | 2026-12-14 | [cf448515](https://github.com/xeenz99/MyCinema/commit/cf448515bd202c0d4b8216ea80f5d5c03ca90968) | Aggiunge scelta manuale del canale beta e impedisce installazioni beta automatiche |
| 528 | 2026-12-14 | [33bbda5f](https://github.com/xeenz99/MyCinema/commit/33bbda5f00f169278a553cc9e248858e2606f8da) | Aggiunge test selezione beta e confronto versioni semantiche |
| 529 | 2026-12-14 | [0fe69315](https://github.com/xeenz99/MyCinema/commit/0fe69315d7f39c22c924fec12f0a8d14bf413629) | Verifica JSON e integrità SQLite anche nei dati Jellyfin del backup beta |
| 530 | 2026-12-14 | [cb00bf2b](https://github.com/xeenz99/MyCinema/commit/cb00bf2bc44edd28531369828e1c77afa180b18b) | Aggiunge prova integrità database SQLite inclusi nel backup beta |
| 531 | 2026-12-14 | [5cc275ce](https://github.com/xeenz99/MyCinema/commit/5cc275cecd82fe9bc0c46337b3c7fa547a5b51ad) | Rende disponibile la ricerca beta anche dalla finestra aggiornamento stabile |
| 532 | 2026-12-14 | [c8b9c276](https://github.com/xeenz99/MyCinema/commit/c8b9c276c05df6204c6c3eccfba05408be616b2e) | Aggiunge verifica spazio e hash ai backup pre-beta |
| 533 | 2026-12-14 | [b2546f3e](https://github.com/xeenz99/MyCinema/commit/b2546f3e00ea26ed6872ca7b066df456975e3d3f) | Prepara la destinazione prima del controllo spazio beta |
| 534 | 2026-12-14 | [e3ec7b80](https://github.com/xeenz99/MyCinema/commit/e3ec7b80cc0a15c6d809ecbf46b342a27f69a3fd) | Aggiunge prove per spazio e integrità hash backup beta |
| 535 | 2026-12-14 | [1aa8f860](https://github.com/xeenz99/MyCinema/commit/1aa8f8601763d6c97233d82bdb70cc7618ac7719) | Aggiorna piano con verifiche spazio e hash pre-beta |
| 536 | 2026-12-14 | [fd5ccc65](https://github.com/xeenz99/MyCinema/commit/fd5ccc651e4b8b43cab811319603f4662a055849) | Allinea documentazione a active.txt e stato reale beta |
| 537 | 2026-12-14 | [5d2d5c09](https://github.com/xeenz99/MyCinema/commit/5d2d5c09306bcccf4c1c3c7f35d7e56332588be1) | Separa lettura token e migrazione credenziali legacy |
| 538 | 2026-12-14 | [d721604e](https://github.com/xeenz99/MyCinema/commit/d721604e338facef158b62d9caf36cc4c51bf7d1) | Aggiunge regressioni per lettura token senza effetti collaterali |
| 539 | 2026-12-14 | [d3fd942e](https://github.com/xeenz99/MyCinema/commit/d3fd942ed9ecf631036cfd0fafc0a8953081975c) | Verifica hash anche prima del ripristino di un backup beta |
| 540 | 2026-12-14 | [2094c6a3](https://github.com/xeenz99/MyCinema/commit/2094c6a37d80442fb4902880eaa18961d778cca6) | Verifica che il ripristino beta rifiuti hash non valide |
| 541 | 2026-12-14 | [3232ede7](https://github.com/xeenz99/MyCinema/commit/3232ede77296ff237a81738748b5e299e4911d6a) | Aggiorna test migrazione credenziali esplicita |
| 542 | 2026-12-14 | [aa61d425](https://github.com/xeenz99/MyCinema/commit/aa61d425725737a37d2578c06effbc6cf69a8854) | Avvio con Windows tramite avviatore e segnale «istanza» (P0-1, P0-2) |
| 543 | 2026-12-14 | [142c492d](https://github.com/xeenz99/MyCinema/commit/142c492d0bab2cec701e87f5fe5e68d96b96a842) | Avviatore: niente falsi ripieghi, manifest non scrivibile e avvio lento (P0-1, P0-3, P0-5) |
| 544 | 2026-12-14 | [505ac387](https://github.com/xeenz99/MyCinema/commit/505ac38705ff0d73a02267b49b1eab09290eb1de) | Avviatore senza console e --onedir (P0-4) |
| 545 | 2026-12-14 | [81f2f79c](https://github.com/xeenz99/MyCinema/commit/81f2f79cd1c1f3486be6dc18e9d1d244921124a0) | Prove su Windows con eseguibili reali dell'avviatore e installer |
| 546 | 2026-12-14 | [885ad841](https://github.com/xeenz99/MyCinema/commit/885ad841d415297ae56e4631264c354667eec29c) | Prove avviatore: l'elenco dei log resta un array anche con una sola riga |
| 547 | 2026-12-14 | [159dcf48](https://github.com/xeenz99/MyCinema/commit/159dcf4888aed0974d996e741259fbf63df5ac19) | Ritorno alla versione precedente: programma, dati e pulizia versioni |
| 548 | 2026-12-14 | [549125ca](https://github.com/xeenz99/MyCinema/commit/549125ca6c651c3e963b14f370a0f3d03f66959b) | 1.7.9: preparazione rilascio stabile intermedio (avviatore, rollback, protezione dati) |
| 549 | 2026-12-14 | [f442afce](https://github.com/xeenz99/MyCinema/commit/f442afce411f1ab4dec2545de4ed3486030abe40) | Avviatore: una versione scartata si riprova davvero dopo la reinstallazione |
| 550 | 2026-12-14 | [0d720d68](https://github.com/xeenz99/MyCinema/commit/0d720d6854d0411118606a470f011550d924ed0e) | Prove MyCinema: la suite completa esegue di nuovo le 27 prove generali |
| 551 | 2026-12-14 | [8613097a](https://github.com/xeenz99/MyCinema/commit/8613097a6b741543e6546f580698174aee5e2e5f) | Telefono: «✓ L'ho visto» segna di nuovo l'episodio |
| 552 | 2026-12-14 | [a0ffbae0](https://github.com/xeenz99/MyCinema/commit/a0ffbae0dd06a8e659bff25874790171d6f55948) | Prove installer: aspetto solo l'installer, non il programma che avvia (con tempo massimo) |
| 553 | 2026-12-14 | [7da7ae15](https://github.com/xeenz99/MyCinema/commit/7da7ae154a103a65fc903bcb7e1dbf5c6727b4e4) | Prove installer: il registro dell'avviatore può non esistere (nessun problema) |
| 554 | 2026-12-14 | [a996de6e](https://github.com/xeenz99/MyCinema/commit/a996de6ee0675ebf195dfdb60930000a738ad00c) | Installer: allega l'installer anche a una release creata a mano dal sito senza file |
| 555 | 2026-12-14 | [60e2c9a6](https://github.com/xeenz99/MyCinema/commit/60e2c9a694994a75d551f46e75861b608dd82dab) | Cancellazione automatica: a serie finita vanno via anche gli ultimi episodi |
| 556 | 2026-12-14 | [b6d55303](https://github.com/xeenz99/MyCinema/commit/b6d5530371f8cb3d0397fa32b338ab87a9ce7ff6) | 1.7.10: film visti ai titoli di coda, serie finita cancellata del tutto |
| 557 | 2026-12-14 | [fada3102](https://github.com/xeenz99/MyCinema/commit/fada31028a1781bbca87c3ea5d4b58c737d85e64) | Pulizia: scelta «Subito» / «Il giorno dopo» per film finiti e finale di una serie |
| 558 | 2026-12-14 | [8d6bf360](https://github.com/xeenz99/MyCinema/commit/8d6bf3609e8721a5ecd644d84ff0d33b548e9a90) | Pulizia degli avanzi nelle cartelle delle serie finite; grafica: niente copertina inclinata, Cast non sovrapposto |
| 559 | 2026-12-14 | [4e69fb6e](https://github.com/xeenz99/MyCinema/commit/4e69fb6e87a8833d6ff72feea943154cbd67d006) | 1.7.11: la vecchia installazione piatta non si apre più per sbaglio |
| 560 | 2026-12-14 | [4a742541](https://github.com/xeenz99/MyCinema/commit/4a74254189a59f811a65a48cc79c7c278dcc49ef) | Mentre guardi: lavori a basso regime invece che in pausa (scelta nelle Impostazioni) |
| 561 | 2026-12-14 | [f34712e8](https://github.com/xeenz99/MyCinema/commit/f34712e8b53446f020b6052aedf4234868a05d34) | Aggiorna ora installa davvero; una sola copia anche aprendo di fila; backup contemporanei separati |
| 562 | 2026-12-15 | [b0954edf](https://github.com/xeenz99/MyCinema/commit/b0954edfe15830b581dbdeb836aaab87b53816fa) | 1.7.12: Consigliati rinnovati |
| 563 | 2026-12-15 | [3fcc2379](https://github.com/xeenz99/MyCinema/commit/3fcc23794976560747ec5e44031802bc32dd70a3) | Ricerca globale: libreria + attori, registi, saghe e titoli online |
| 564 | 2026-12-15 | [2a4ae081](https://github.com/xeenz99/MyCinema/commit/2a4ae081c8b48b88a459927eaefc8fedb46d366a) | Menu laterale: si richiude dopo il clic su qualsiasi voce |
| 565 | 2026-12-15 | [2bf417e6](https://github.com/xeenz99/MyCinema/commit/2bf417e635e80c1e77db17356b20fbf296140d5b) | Saghe: film visti e cancellati segnati «Visto»; etichetta e voto non si sovrappongono |
| 566 | 2026-12-15 | [0ba866be](https://github.com/xeenz99/MyCinema/commit/0ba866beaef8c1d35256267fd8c973d7c4c10a68) | Sezioni: titoli visti e cancellati restano come «Non più sul PC» |
| 567 | 2026-12-15 | [fb6b2a52](https://github.com/xeenz99/MyCinema/commit/fb6b2a522528429b9c89ee61d2c3c5bd1b1c41d7) | Scheda dei titoli che non hai (#/titolo/film-ID, #/titolo/serie-ID) |
| 568 | 2026-12-15 | [4fd3e6f5](https://github.com/xeenz99/MyCinema/commit/4fd3e6f55be4cd216a180a19358340992dd5276b) | Riposo automatico: minuti personalizzati («Altro…», 1–720) |
| 569 | 2026-12-15 | [37f7862f](https://github.com/xeenz99/MyCinema/commit/37f7862f8e68b1ac27b755c34bc80d7ea6011311) | Ultime riproduzioni: copertine al posto di «undefined» |
| 570 | 2026-12-15 | [4d7176bb](https://github.com/xeenz99/MyCinema/commit/4d7176bb687f8cc7a89bd049e45a0bfe8b171e0e) | Backup che restava «in corso» per ore; copertine mancanti e compressione; attese raggruppate |
| 571 | 2026-12-15 | [80580c8a](https://github.com/xeenz99/MyCinema/commit/80580c8adf188e05987ca0d310eb01c6a4de9f6f) | Uscite: anche serie e film che non hai, con interruttore |
| 572 | 2026-12-15 | [ec3d7556](https://github.com/xeenz99/MyCinema/commit/ec3d75568ae0fcb8445531f79c1c7c7e885718e5) | Uscite: l'interruttore si chiama «Consigli in uscita» |
| 573 | 2026-12-15 | [be21a85b](https://github.com/xeenz99/MyCinema/commit/be21a85b0ed8dbf45607b5197e2c7ea79f78ba42) | Uscite: giorno cliccabile con consigli e «Altri consigli», anime in onda, «+ Da recuperare» |
| 574 | 2026-12-15 | [b0aae036](https://github.com/xeenz99/MyCinema/commit/b0aae036da6a654f2f5d765eb03a7132fd2e2bf7) | Jellyfin vede prima i file nuovi; lavori bloccati non fermano gli altri; ▶ senza sovrapposizione |
| 575 | 2026-12-15 | [81d8b7b6](https://github.com/xeenz99/MyCinema/commit/81d8b7b685fb03278f667a286944ea4349452b9f) | 1.7.13: «Aggiorna ora» non si annulla per un lavoro lento a fermarsi; mai due backup insieme |
| 576 | 2026-12-15 | [b98fa17b](https://github.com/xeenz99/MyCinema/commit/b98fa17b7cf73be5ae7123bdcf3724a77e65f0eb) | Backup: barra di avanzamento (byte copiati sulla stima) |
| 577 | 2026-12-15 | [f4f3c6dc](https://github.com/xeenz99/MyCinema/commit/f4f3c6dc472346a31efbc5f166d6ab92da17e958) | Pulizia automatica rimandata a fine visione, tutta insieme |
| 578 | 2026-12-15 | [7c40e655](https://github.com/xeenz99/MyCinema/commit/7c40e655a247d70350d4fdd3934dfa1d68cd521c) | Lavori automatici: modalità gioco a schermo intero; blocco del guardiano riscritto |
| 579 | 2026-12-15 | [b2e7353a](https://github.com/xeenz99/MyCinema/commit/b2e7353ad388f0efe08df910ef3becdd1a9781e3) | Backup bloccato per ore: Connection.backup() su database occupato; aggiornamento annullato lasciava MyCinema a metà |
| 580 | 2026-12-15 | [4ef467b1](https://github.com/xeenz99/MyCinema/commit/4ef467b1704f7aecb7bdbdd89f0bb7379c35e3a0) | Ripristino: copia in-place nel database vivo (VACUUM INTO solo per i backup) |
| 581 | 2026-12-15 | [1a211e5c](https://github.com/xeenz99/MyCinema/commit/1a211e5c53139ae6846c6460ac55c6564e957027) | Roadmap condivisa aggiornata al 15/12 (stato reale, P0 chiusi, 1.7.13, compiti ChatGPT/Claude) |
| 582 | 2026-12-15 | [6c52d2a1](https://github.com/xeenz99/MyCinema/commit/6c52d2a1b8a4904b81145e02e64271494c6a8133) | Backup: interrompi ripristino se il database destinazione è bloccato |
| 583 | 2026-12-15 | [4ad1c3d4](https://github.com/xeenz99/MyCinema/commit/4ad1c3d4807fda80d677b2dfb84fc2d69d4db472) | Test: ripristino SQLite non resta bloccato su destinazione occupata |
| 584 | 2026-12-15 | [129624a8](https://github.com/xeenz99/MyCinema/commit/129624a8847f4e96be8d78984bc940c3acc2d42e) | Backup: rispetta stop e scadenza anche durante copie SQLite lunghe |
| 585 | 2026-12-15 | [ed9cf707](https://github.com/xeenz99/MyCinema/commit/ed9cf7077d2e598e7bd329b504a8ea9dd3203b40) | Test: WAL SQLite e interruzione durante copie lunghe |
| 586 | 2026-12-15 | [3d868123](https://github.com/xeenz99/MyCinema/commit/3d868123f41d4928d94251450a0f13093250a002) | Registra l'esito persistente dei backup |
| 587 | 2026-12-15 | [aca74e61](https://github.com/xeenz99/MyCinema/commit/aca74e616c6af92db0c1c8135c27ec9c285ddedc) | Mostra stato ed errori recenti del backup |
| 588 | 2026-12-15 | [820b739a](https://github.com/xeenz99/MyCinema/commit/820b739a7ec8c9feb6be724db53ee15598d40409) | Aggiunge test per esito persistente backup |
| 589 | 2026-12-15 | [5d8d4dc7](https://github.com/xeenz99/MyCinema/commit/5d8d4dc7a866be697b64d9ef27580282ac4f1f2f) | Corregge continuazioni di riga nei test backup |
| 590 | 2026-12-15 | [6d63881b](https://github.com/xeenz99/MyCinema/commit/6d63881bb2494cb6dfdf74cba290752047e83ef4) | Evita scritture se il backup è già annullato |
| 591 | 2026-12-15 | [1c1c0ca2](https://github.com/xeenz99/MyCinema/commit/1c1c0ca2bbb67966e999fe935e23a95c20dfe8a6) | Rimuovi staging dei backup non pubblicati |
| 592 | 2026-12-15 | [1cd0216d](https://github.com/xeenz99/MyCinema/commit/1cd0216d73afb8aaa5ac541f47e00264862495df) | Correggi continuazioni nel test di pubblicazione backup |
| 593 | 2026-12-15 | [ac19975f](https://github.com/xeenz99/MyCinema/commit/ac19975f8e67c9b593a16d8cb5c5e04154ccc4ec) | Verifica pulizia idempotente staging backup |
| 594 | 2026-12-15 | [27c6f19e](https://github.com/xeenz99/MyCinema/commit/27c6f19e01e169aeeab93abee00cd3554d6730c2) | Ripristina chiamata migrazione all'avvio |
| 595 | 2026-12-15 | [f847e640](https://github.com/xeenz99/MyCinema/commit/f847e640d015c6f49c13148b5966980feed074a2) | Aggiunge journal al ripristino generale |
| 596 | 2026-12-15 | [926db01a](https://github.com/xeenz99/MyCinema/commit/926db01a231a089d4d1fe87daa49084ca11c5e58) | Aggiunge prove recupero ripristino interrotto |
| 597 | 2026-12-15 | [a2f82e8e](https://github.com/xeenz99/MyCinema/commit/a2f82e8eb52c800d440da09bd18670d02e6139e9) | Recupera ripristini generali prima dell'avvio |
| 598 | 2026-12-15 | [839f788a](https://github.com/xeenz99/MyCinema/commit/839f788afd801b348a995b4e4a122448b3a4a3e4) | Aggiorna stato ripristino protetto nella roadmap |
| 599 | 2026-12-15 | [bce2ebc2](https://github.com/xeenz99/MyCinema/commit/bce2ebc28ea5c29268946e6bced1f458014cac92) | Distingue backup parziali dai fallimenti |
| 600 | 2026-12-15 | [8c7414f5](https://github.com/xeenz99/MyCinema/commit/8c7414f59a6f5246c64f218ca3347fc7f9b2fde4) | Aggiunge regressione per esito backup parziale |

### Interventi 601–700

| N. | Data | Commit | Scopo della modifica |
|---|---|---|---|
| 601 | 2026-12-15 | [b37ac9d7](https://github.com/xeenz99/MyCinema/commit/b37ac9d7fab5cacf67a0f3a306211f0850f3f4c8) | Mostra chiaramente i backup parziali |
| 602 | 2026-12-15 | [d3764a3b](https://github.com/xeenz99/MyCinema/commit/d3764a3b87c1d2d179eb206d6954ebb5b7c33c77) | Inizializza conteggio file Jellyfin nei backup |
| 603 | 2026-12-15 | [f59fa611](https://github.com/xeenz99/MyCinema/commit/f59fa611798d9b49fdad425ad9c1461375d1eedb) | Corregge continuazioni nel test backup parziale |
| 604 | 2026-12-15 | [9b0278f7](https://github.com/xeenz99/MyCinema/commit/9b0278f77dbd6960fa21b6fce7b049c8cfa436a9) | Rende robusto il test dei backup parziali |
| 605 | 2026-12-15 | [80abf6b4](https://github.com/xeenz99/MyCinema/commit/80abf6b407a5a837db42a6a06a204fb6edbea6ca) | Aggiorna roadmap esito backup parziale |
| 606 | 2026-12-15 | [f976c929](https://github.com/xeenz99/MyCinema/commit/f976c9293fd18c3da3e57e8d1b0128fe6626d407) | Preserva le cache SQLite al cambio percorso |
| 607 | 2026-12-15 | [d30eb6bc](https://github.com/xeenz99/MyCinema/commit/d30eb6bc68923d3d9b2816b5c877894d5036965d) | Aggiunge prove cambio percorso e ciclo di vita SQLite |
| 608 | 2026-12-15 | [0a6aca8e](https://github.com/xeenz99/MyCinema/commit/0a6aca8e22f6b718693806bb0b75cb3f2f2b80e7) | Corregge import JSON nelle prove SQLite |
| 609 | 2026-12-15 | [4576ada5](https://github.com/xeenz99/MyCinema/commit/4576ada5edb55f69a9ec77f87af926bb9b8cc83e) | Aggiorna roadmap verifiche SQLite e backup |
| 610 | 2026-12-15 | [e3c82f6b](https://github.com/xeenz99/MyCinema/commit/e3c82f6bd24bfc614809b10139928586bc0a36a5) | Evita percorsi personali nei log dei backup |
| 611 | 2026-12-15 | [2210596a](https://github.com/xeenz99/MyCinema/commit/2210596a3edfb78d140bdc04405aa63b6382441a) | Verifica che i log backup non espongano percorsi assoluti |
| 612 | 2026-12-15 | [748cad26](https://github.com/xeenz99/MyCinema/commit/748cad266f7e56a32ec75168d86283244576b30b) | Consigli: «Perché hai visto» solo per titoli visti; stato del backup nella grafica nuova |
| 613 | 2026-12-15 | [2a012829](https://github.com/xeenz99/MyCinema/commit/2a0128292b3954ca6a94c1216e13c8941af49b6b) | docs: aggiungi guida backup e procedure di ripristino |
| 614 | 2026-12-15 | [fb6ab18a](https://github.com/xeenz99/MyCinema/commit/fb6ab18a3b623859309a52ffa3a3fad4d4783263) | chore: avvia lo sviluppo della versione 1.7.14 |
| 615 | 2026-12-15 | [bd73022c](https://github.com/xeenz99/MyCinema/commit/bd73022c7f5eef603de0a26c1d8f6ee4b146baa0) | chore: prepara le novità della versione 1.7.14 |
| 616 | 2026-12-15 | [55485fb8](https://github.com/xeenz99/MyCinema/commit/55485fb8ebecf73cfbbc3ad35dea15217339c832) | fix: mantieni corretto il percorso Windows nel commento versione |
| 617 | 2026-12-15 | [6da9d2f0](https://github.com/xeenz99/MyCinema/commit/6da9d2f09760f00df63c5fc91ee5b809678ae62b) | docs: aggiorna roadmap e stato dei compiti 1.7.14 |
| 618 | 2026-12-15 | [6a7c32dc](https://github.com/xeenz99/MyCinema/commit/6a7c32dc04739ff1024ca45b710905c76f9cd7eb) | test: amplia prove backup database grandi e WAL concorrente |
| 619 | 2026-12-15 | [5bf8281e](https://github.com/xeenz99/MyCinema/commit/5bf8281ee0f88077073f22162bc590f35930f448) | Installer: opzione «pubblica_versione» + «commit» per pubblicare dal workflow |
| 620 | 2026-12-15 | [53b88b2c](https://github.com/xeenz99/MyCinema/commit/53b88b2c8d76da08e831a372a67fcb2a306c4617) | Installer: sintassi PowerShell nel messaggio di versione diversa |
| 621 | 2026-12-15 | [5768e606](https://github.com/xeenz99/MyCinema/commit/5768e6069471598f561d22f294865c06dc68293e) | Annulla "Installer: sintassi PowerShell nel messaggio di versione diversa" |
| 622 | 2026-12-15 | [1039ff7c](https://github.com/xeenz99/MyCinema/commit/1039ff7c724338b444fbb136bb6bf7dbb9e4d77b) | Installer: tolta l'opzione «pubblica_versione» (GitHub non permette al workflow di creare la release: 403) |
| 623 | 2026-12-15 | [1b451f65](https://github.com/xeenz99/MyCinema/commit/1b451f657bdcb7dca32dd70838e65c253efc61a9) | Impostazioni personali per profilo: notifiche ntfy e «Da recuperare» |
| 624 | 2026-12-15 | [20a76d30](https://github.com/xeenz99/MyCinema/commit/20a76d3042fc404152a77c2d515efd64b6056419) | Profili nella grafica nuova |
| 625 | 2026-12-15 | [63439e82](https://github.com/xeenz99/MyCinema/commit/63439e82782db8878dc3e5c1512fb43ce2d9d2dc) | MyCinema sul telefono (in corso): accesso con PIN, azioni permesse solo da elenco |
| 626 | 2026-12-15 | [6354b148](https://github.com/xeenz99/MyCinema/commit/6354b148c0dbe7d9fe023548ac69af64fc014e87) | Web app telefono: controllo d'accesso che fallisce in modo sicuro; prove di sicurezza del telefono |
| 627 | 2026-12-15 | [477cc489](https://github.com/xeenz99/MyCinema/commit/477cc4893b28cd12b62ad78a58b8ddc505d0de25) | Consigli: soglia minima per considerare vista una serie |
| 628 | 2026-12-15 | [bb92d309](https://github.com/xeenz99/MyCinema/commit/bb92d309878d629fc588626196d06bcdd2840254) | Prove soglia serie vista nei consigli |
| 629 | 2026-12-15 | [5dc08a9d](https://github.com/xeenz99/MyCinema/commit/5dc08a9d8fd6f732abb8a7b4c9eb863297c0bfc4) | Backup: mostra sempre data ultimo tentativo |
| 630 | 2026-12-15 | [734af5e7](https://github.com/xeenz99/MyCinema/commit/734af5e7b193c0594aa635789fec4ee1d16b3224) | Sicurezza telefono: origine POST, sessioni a scadenza ed errori generici |
| 631 | 2026-12-15 | [ef7459ee](https://github.com/xeenz99/MyCinema/commit/ef7459eecc8f579f692e6b84b39933719435db39) | Telefono: limita preferenze personali e nasconde percorsi locali |
| 632 | 2026-12-15 | [ad4a5474](https://github.com/xeenz99/MyCinema/commit/ad4a547474cf0cb96cb447e169c94c0143b18fb6) | Prove origine e scadenza sessioni web telefono |
| 633 | 2026-12-15 | [afe335d0](https://github.com/xeenz99/MyCinema/commit/afe335d0267cc6cc85e09cc37dd7a45ffded03b9) | Prove errori remoti e allowlist telefono |
| 634 | 2026-12-15 | [1d445a0c](https://github.com/xeenz99/MyCinema/commit/1d445a0c8c0e8f79f71818f33fe1de3641edc278) | Prove dati sensibili esclusi dalle impostazioni remote |
| 635 | 2026-12-15 | [f8de64f1](https://github.com/xeenz99/MyCinema/commit/f8de64f128b6750594a184191e5150961f095711) | Documenta audit sicurezza web app telefono |
| 636 | 2026-12-15 | [a8697c20](https://github.com/xeenz99/MyCinema/commit/a8697c201828bf78d27bf277a44a30f18e6ea407) | Consigli: includi episodi futuri nel totale della prima stagione |
| 637 | 2026-12-15 | [09c78695](https://github.com/xeenz99/MyCinema/commit/09c786950ac997abe3a80fa735a99d66a9417353) | Prova serie appena iniziata con episodi futuri |
| 638 | 2026-12-15 | [3364b4d4](https://github.com/xeenz99/MyCinema/commit/3364b4d4aa75218223dee6fddec1c5bef410b928) | Aggiorna prova POST telefono con origine same-origin |
| 639 | 2026-12-15 | [eabdefa2](https://github.com/xeenz99/MyCinema/commit/eabdefa2b2c7f6a4315b541bf44e87ed7e875be6) | Isola la prova sessioni dalle impostazioni reali |
| 640 | 2026-12-15 | [27328782](https://github.com/xeenz99/MyCinema/commit/27328782929c27fc34ee8aeb78c2e8e4dab93b63) | Chiarisce stato delle prove nell'audit telefono |
| 641 | 2026-12-15 | [6a693d8c](https://github.com/xeenz99/MyCinema/commit/6a693d8caa76bce0c356a41bcc86efe897130a85) | Revisione telefono: segreti e percorsi esclusi da tutte le risposte remote, sessioni scadute ripulite, switch Uscite dal telefono, soglia consigli con almeno 2 episodi |
| 642 | 2026-12-15 | [b7366a3e](https://github.com/xeenz99/MyCinema/commit/b7366a3e683c332df159998ced39331b4b9fc5b4) | Audit telefono: revisione di Claude ed esiti reali delle prove |
| 643 | 2026-12-15 | [4bff41fd](https://github.com/xeenz99/MyCinema/commit/4bff41fdb10fd30052cfff94f2d6ab5358b86762) | Aggiorna roadmap dopo integrazione profili e web app |
| 644 | 2026-12-15 | [5e97ebc3](https://github.com/xeenz99/MyCinema/commit/5e97ebc32ba7b1fa6c0b9eee3d6ec99c63240f92) | Aggiunge le novità previste per MyCinema 1.7.14 |
| 645 | 2026-12-15 | [54886257](https://github.com/xeenz99/MyCinema/commit/54886257815175a7d073c694e3cc6355a160252c) | Rafforza il PIN remoto con backoff persistente per IP |
| 646 | 2026-12-15 | [83286243](https://github.com/xeenz99/MyCinema/commit/83286243cc322973b71e1188034c0470fb38b927) | Aggiunge prove del backoff PIN per IP e persistenza |
| 647 | 2026-12-15 | [88e47406](https://github.com/xeenz99/MyCinema/commit/88e474062919f328c8e80a11c12a29868b00bf2a) | Isola le prove PIN dai dati reali dell'utente |
| 648 | 2026-12-15 | [adb91b83](https://github.com/xeenz99/MyCinema/commit/adb91b83b8b09fa94935b1f85b638e3f5205de4e) | Rende prudente il recupero del blocco PIN persistente |
| 649 | 2026-12-15 | [10c23519](https://github.com/xeenz99/MyCinema/commit/10c23519ea35dc4bb9df066b008548b6eee5d2d2) | Verifica tutti gli intervalli progressivi del blocco PIN |
| 650 | 2026-12-15 | [1343a7a2](https://github.com/xeenz99/MyCinema/commit/1343a7a221ea722225e77856900f9b1c7ea68f7a) | Pulisce i percorsi locali da tutti i campi inviati al telefono |
| 651 | 2026-12-15 | [42ddcc85](https://github.com/xeenz99/MyCinema/commit/42ddcc85ba95ce922d06f49f474386530626fbee) | Aggiunge prova ricorsiva di tutte le pagine remote |
| 652 | 2026-12-15 | [b9f0809d](https://github.com/xeenz99/MyCinema/commit/b9f0809d11dd9574f1fd1364e4e70fb4048fd3d6) | Aggiunge guida al collaudo reale di profili e telefono |
| 653 | 2026-12-15 | [84f4ac9b](https://github.com/xeenz99/MyCinema/commit/84f4ac9b4e796747f5702d9d16acfc856f0db625) | Aggiorna lo stato dei blocchi 4-7 della roadmap 1.7.14 |
| 654 | 2026-12-15 | [5ee7b674](https://github.com/xeenz99/MyCinema/commit/5ee7b674c025ba86b9536dfb4f346a11208b7cc5) | Precisa i limiti della prova automatica delle pagine remote |
| 655 | 2026-12-15 | [e5699e4c](https://github.com/xeenz99/MyCinema/commit/e5699e4c6c6296154c092c2fe351b5f365976041) | Revisione 1.7.14: link e Raccolta di nuovo funzionanti dal telefono, PIN tollerante agli errori di battitura, prova sulle pagine vere |
| 656 | 2026-12-15 | [1dbe03c5](https://github.com/xeenz99/MyCinema/commit/1dbe03c53f8a3a32e5aa37c96ff6b801e2ac7afe) | Pagina attore: solo ruoli veri, divisi fra protagonista, altri ruoli e regia; prove unitarie tutte nella CI |
| 657 | 2026-12-15 | [b4f602f3](https://github.com/xeenz99/MyCinema/commit/b4f602f31f3ecd35a66a057cf6786bb1c68a1ac0) | Gestisce i protagonisti nelle miniserie |
| 658 | 2026-12-15 | [5b452723](https://github.com/xeenz99/MyCinema/commit/5b452723b4df1dd9e541800d57428c2c0927cea5) | Aggiunge prove per i protagonisti delle miniserie |
| 659 | 2026-12-15 | [b8698eda](https://github.com/xeenz99/MyCinema/commit/b8698eda6bd9a19f5c753a8edf6ba50d866d5f8a) | Corregge il totale episodi nella fixture persona |
| 660 | 2026-12-15 | [5267ba1f](https://github.com/xeenz99/MyCinema/commit/5267ba1f88ac5614644ff97f7181607e2ce3d0ef) | Aggiorna roadmap dopo pubblicazione 1.7.14 |
| 661 | 2026-12-15 | [08741254](https://github.com/xeenz99/MyCinema/commit/08741254687a5459cbde1848787c7be923773d4d) | Aggiunge il piano per la prima beta 1.8.0 |
| 662 | 2026-12-15 | [26907395](https://github.com/xeenz99/MyCinema/commit/26907395487022c8acc3331a168ded3fabf81249) | Aggiunge la bozza delle novita della beta 1.8.0 |
| 663 | 2026-12-15 | [20591081](https://github.com/xeenz99/MyCinema/commit/20591081961659f2006762a25d8c815636a871d1) | Verifica il fallback delle serie oltre il limite di 15 |
| 664 | 2026-12-15 | [4b370c29](https://github.com/xeenz99/MyCinema/commit/4b370c2950cf3b7bb877c370b4b530c80a6cfbf7) | Revisione Blocchi 8-10: pagina attore solo con cast accreditato, ricerca senza chiamate extra, documenti beta corretti |
| 665 | 2026-12-15 | [719a9173](https://github.com/xeenz99/MyCinema/commit/719a9173cdf39a7e57b423e51b9e23dd0d06b86b) | Blocca le azioni con segnaposto remoti scaduti |
| 666 | 2026-12-15 | [051336c0](https://github.com/xeenz99/MyCinema/commit/051336c0f38b011ff0211ceb3c2ce2885e1913b9) | Correggi il riconoscimento del formato segnaposto |
| 667 | 2026-12-15 | [60548dbf](https://github.com/xeenz99/MyCinema/commit/60548dbfa8ebcd522717263e2b809c76338e013d) | Verifica segnaposto remoti scaduti e testo normale |
| 668 | 2026-12-15 | [46b13aec](https://github.com/xeenz99/MyCinema/commit/46b13aec8a32ff4c31cfe93207328786d0f2c6f9) | Rileva segnaposto scaduti anche nei testi composti |
| 669 | 2026-12-15 | [253e063c](https://github.com/xeenz99/MyCinema/commit/253e063c37a34dcbb9efd11fb1cb91a665ca8d17) | Verifica segnaposto scaduto incorporato in un testo |
| 670 | 2026-12-15 | [d5bf766b](https://github.com/xeenz99/MyCinema/commit/d5bf766b6080240422d034c3628314a867890c0f) | Richiedi esattamente dieci cifre esadecimali nel segnaposto |
| 671 | 2026-12-15 | [5a99c3b8](https://github.com/xeenz99/MyCinema/commit/5a99c3b88c0f1882eae81e83a9cf4375352da493) | Revisione Blocco 11: prove per segnaposto scaduto da solo e segnaposto valido dentro un testo |
| 672 | 2026-12-15 | [dabd1d9a](https://github.com/xeenz99/MyCinema/commit/dabd1d9a1203bc765b3ef234490e021d807fe561) | Confronta versioni beta e stabili con ordinamento SemVer |
| 673 | 2026-12-15 | [dabc5487](https://github.com/xeenz99/MyCinema/commit/dabc5487e068bf503896bac8c146041a7af796fd) | Aggiunge versione numerica Windows separata dalla versione beta |
| 674 | 2026-12-15 | [b21be6f6](https://github.com/xeenz99/MyCinema/commit/b21be6f6e2786878cf3fac70b88543eb1c4baba6) | Passa a Inno Setup la versione Windows numerica |
| 675 | 2026-12-15 | [75582da6](https://github.com/xeenz99/MyCinema/commit/75582da69637fe265ca465ce127fb9f7b2a211ff) | Aggiunge prove per versioni beta, canali e installer Windows |
| 676 | 2026-12-15 | [7c7acee8](https://github.com/xeenz99/MyCinema/commit/7c7acee857b426df6f1e29852bbe8dac4ce149ee) | Corregge gli escape delle espressioni regolari SemVer |
| 677 | 2026-12-15 | [3b028892](https://github.com/xeenz99/MyCinema/commit/3b028892fb41dcdcc6fd10f654e4cc4ce52f14e6) | Rende stretto il controllo dell'ordine beta e stabile |
| 678 | 2026-12-15 | [c5cd7f86](https://github.com/xeenz99/MyCinema/commit/c5cd7f8650043c613653d0e68e6b3ebf46b1e75b) | Verifica il comando Torna indietro con cartelle beta |
| 679 | 2026-12-15 | [019a1f9d](https://github.com/xeenz99/MyCinema/commit/019a1f9df68bf33c57cd373ed6685ad3e6e8b23e) | Limita le componenti versione ai valori Windows validi |
| 680 | 2026-12-15 | [39a09284](https://github.com/xeenz99/MyCinema/commit/39a0928430f81d352b6233e72a904aa64c5aaeb2) | Verifica il limite a 16 bit della versione Windows |
| 681 | 2026-12-15 | [c8ad013a](https://github.com/xeenz99/MyCinema/commit/c8ad013a9d446af7dd30cc12b9293b6703a8726f) | Amplia le release consultate dal canale beta |
| 682 | 2026-12-15 | [5bd39a84](https://github.com/xeenz99/MyCinema/commit/5bd39a843cdc0e8d1f323334e3d0d2dfd5b6961e) | Allinea la prova alla paginazione beta estesa |
| 683 | 2026-12-15 | [8731ff27](https://github.com/xeenz99/MyCinema/commit/8731ff27158a6b4f8e001084a10e85bdb533b67a) | Mantiene AppVersion come versione Windows predefinita per le stabili |
| 684 | 2026-12-15 | [d8f102e2](https://github.com/xeenz99/MyCinema/commit/d8f102e2229b1b2f4d54956bcc2da5ef1826c0f2) | Mantiene automaticamente sul canale beta le installazioni beta |
| 685 | 2026-12-15 | [d9876143](https://github.com/xeenz99/MyCinema/commit/d98761436b61e51253f83ae49c3dcced7efe231c) | Verifica canale automatico beta e opt-in manuale |
| 686 | 2026-12-15 | [ba7cf590](https://github.com/xeenz99/MyCinema/commit/ba7cf590813ee18e080b0094813b680d922fd147) | Revisione Blocco 12: ripristinata installato(), prove leggibili, canale beta preferisce release con installer |
| 687 | 2026-12-15 | [a152fbdb](https://github.com/xeenz99/MyCinema/commit/a152fbdbffbd56e036c7463ca76a037a4a1510d0) | Escludi lo storage WebView dai backup e dai ripristini |
| 688 | 2026-12-15 | [5341a7cd](https://github.com/xeenz99/MyCinema/commit/5341a7cd2936b9166a09b59ff9976c439908ee0f) | Aggiungi regressioni per lo storage WebView nei backup |
| 689 | 2026-12-15 | [42b42bfc](https://github.com/xeenz99/MyCinema/commit/42b42bfc34c16e8b646c573346a466dd568dc30c) | Correggi le continuazioni di riga nelle nuove prove backup |
| 690 | 2026-12-15 | [5222119b](https://github.com/xeenz99/MyCinema/commit/5222119b5714a0115cffbaafc8f3eb0adcc74ea2) | Rendi rapida e sensibile alla mutazione la prova WebView |
| 691 | 2026-12-15 | [b2a54d0a](https://github.com/xeenz99/MyCinema/commit/b2a54d0a3a5392d1f3459f9c459dbe2b51e2a4a7) | Correggi lettura esito delle operazioni amministratore |
| 692 | 2026-12-15 | [094d7e1a](https://github.com/xeenz99/MyCinema/commit/094d7e1ab715732c57a00b88ed4a8a00435c109b) | Correggi escaping script amministratore |
| 693 | 2026-12-15 | [90f998aa](https://github.com/xeenz99/MyCinema/commit/90f998aac45ab686da46da5da4ef391b1d238b97) | Correggi newline nello script amministratore |
| 694 | 2026-12-15 | [db95f272](https://github.com/xeenz99/MyCinema/commit/db95f272c13e5138d6eb73d781ce75ab9fe086c1) | Aggiungi prove per operazioni amministratore |
| 695 | 2026-12-15 | [b11a9738](https://github.com/xeenz99/MyCinema/commit/b11a9738178fa1099e3205c06b6b689ec2a79787) | Filtra i consigli in uscita e privilegia lingue familiari |
| 696 | 2026-12-15 | [b5a2acaa](https://github.com/xeenz99/MyCinema/commit/b5a2acaa7d4e61900d6bff24642ee2928c4a0995) | Estendi prove dei filtri per consigli in uscita |
| 697 | 2026-12-15 | [ac50dfb0](https://github.com/xeenz99/MyCinema/commit/ac50dfb02e48634550a4aafc9138c84d137b5819) | Applica preferenza linguistica ai consigli giornalieri |
| 698 | 2026-12-15 | [17b64fdf](https://github.com/xeenz99/MyCinema/commit/17b64fdf4d89b7c32d97f61e4b2309a5d0787524) | Revisione Blocco 14: ripristinata la prova principale delle Uscite, prova dei filtri nella lista del giorno, prove eseguibili direttamente |
| 699 | 2026-12-15 | [ce3af8ae](https://github.com/xeenz99/MyCinema/commit/ce3af8aebcaa338d9b34d907366851b7a749dc1d) | Corregge pubblicazione installer nelle beta |
| 700 | 2026-12-15 | [b66df3cf](https://github.com/xeenz99/MyCinema/commit/b66df3cfce97ec7378cff1ddc57cf5aa979197ff) | Corregge pubblicazione installer nelle beta |

### Interventi 701–800

| N. | Data | Commit | Scopo della modifica |
|---|---|---|---|
| 701 | 2026-12-15 | [b70ff540](https://github.com/xeenz99/MyCinema/commit/b70ff54036ad806eb80a52004bcecfa4c29ddde5) | 1.8.0-beta.1: versione e novità |
| 702 | 2026-12-15 | [e018d30b](https://github.com/xeenz99/MyCinema/commit/e018d30bb4f81d10508bb5d915e35041e0d3becb) | Allinea chatgpt/1.8-pre all'hardening (1.8.0-beta.1, b70ff54) |
| 703 | 2026-12-15 | [8638c3f0](https://github.com/xeenz99/MyCinema/commit/8638c3f0a6a039217c01b21f79d9d75eee3405db) | Consentire di selezionare esplicitamente una versione dopo un avvio fallito |
| 704 | 2026-12-15 | [153ad62c](https://github.com/xeenz99/MyCinema/commit/153ad62c4d511105165f6674447d714f77d20cf1) | Revisione 16A: prova del percorso principale con tempi reali; prove_versioni eseguibile direttamente |
| 705 | 2026-12-15 | [7ba8e59b](https://github.com/xeenz99/MyCinema/commit/7ba8e59b021121df99adc50ee40229e67eda2c78) | Blocco 16B: chiusura protetta prima dell'installazione |
| 706 | 2026-12-15 | [64226729](https://github.com/xeenz99/MyCinema/commit/6422672943ae490c3202a78032eb023601178be1) | Blocco 16C: filtri corretti per le Uscite |
| 707 | 2026-12-15 | [ba622728](https://github.com/xeenz99/MyCinema/commit/ba6227289ebe674ea121f306c61085c7899f799d) | Blocco 16D: calendario Uscite leggibile e responsive |
| 708 | 2026-12-15 | [1bb6022d](https://github.com/xeenz99/MyCinema/commit/1bb6022d41f7eb4304add2df309b9b3196257920) | Blocco 16E: log diagnostici per backup e ripristini |
| 709 | 2026-12-15 | [b36ca4f1](https://github.com/xeenz99/MyCinema/commit/b36ca4f1f9c0c2b2bdac1772d85b66fb116a1a76) | Blocco 16F: migliora l'esperienza responsive su mobile |
| 710 | 2026-12-15 | [0096f21c](https://github.com/xeenz99/MyCinema/commit/0096f21c310d7ba70286722ed2fb044e4305a4d4) | Revisione 16B-C-D: MyCinema.py non compilava, pagina Uscite in errore JS, locandine ancora piccole sul PC |
| 711 | 2026-12-15 | [ff4864b4](https://github.com/xeenz99/MyCinema/commit/ff4864b4dffc9b13c608d7c49b10ce1fc4067ad5) | Corregge log backup e ripristini |
| 712 | 2026-12-15 | [c62e3dbb](https://github.com/xeenz99/MyCinema/commit/c62e3dbbd7afc27b9203c2ed032379616c7f59b4) | Revisione 16E: prove dei registri che non potevano vedere la riga «completato» |
| 713 | 2026-12-15 | [3cf20276](https://github.com/xeenz99/MyCinema/commit/3cf20276025eec67eb858e0e6ef5cb054cf2f89b) | Migliora accessibilità e verifiche responsive mobile |
| 714 | 2026-12-15 | [a969cbbd](https://github.com/xeenz99/MyCinema/commit/a969cbbdba786d7dd8c3fda1754036bb59496f5c) | Revisione 16F: il misuratore non funzionava; misure vere a 412/390 px; ultimi bersagli piccoli e testi |
| 715 | 2026-12-15 | [2af8d51a](https://github.com/xeenz99/MyCinema/commit/2af8d51a91fc158ca77608bdd15d117653cf7567) | foto_web: --dump-dom letto in UTF-8 (su Windows la codifica di sistema cp1252 falliva sui Consigliati e la misura risultava assente) |
| 716 | 2026-12-15 | [ed11674e](https://github.com/xeenz99/MyCinema/commit/ed11674eab8fc331b8e05edcb7023fbc2acf4b2d) | Telefono: percorsi lunghi delle cartelle vanno a capo (su Windows spingevano «Cambia…» fino a 611 px su 412) |
| 717 | 2026-12-15 | [8716f798](https://github.com/xeenz99/MyCinema/commit/8716f798d5c7b3cd7512f1cbb50ae2305695a2e0) | Stabilizza prova finestra e riduce misure responsive CI |
| 718 | 2026-12-15 | [908d5aaf](https://github.com/xeenz99/MyCinema/commit/908d5aaf933d5e96859461203ae2e29c02546ed5) | Rafforza attese condizionali della finestra desktop |
| 719 | 2026-12-15 | [faa82800](https://github.com/xeenz99/MyCinema/commit/faa8280049ff64a065cc043548e445e87aa99f3d) | Gestisce timeout di inizializzazione cornice desktop |
| 720 | 2026-12-15 | [e5d6105c](https://github.com/xeenz99/MyCinema/commit/e5d6105c96297b3513320baccdc8ffbc8517b2cf) | 1.8.0-beta.2: versione e novità |
| 721 | 2026-12-15 | [01ffd707](https://github.com/xeenz99/MyCinema/commit/01ffd707bfeeb8c8254923d428897fa05b47f916) | prova_finestra: ripristinati i tempi del trascinamento (il clic arrivava prima del movimento sulla barra WebView2: la finestra non si spostava mai, 2 tentativi su 2 falliti) |
| 722 | 2026-12-15 | [a8f9ae47](https://github.com/xeenz99/MyCinema/commit/a8f9ae476c3ff35d491170d143b029c2bf2da5e8) | prova_finestra: attesa del caricamento della pagina prima del trascinamento (la cornice è pronta subito, la pagina WebView2 no) |
| 723 | 2026-12-15 | [7cfa6410](https://github.com/xeenz99/MyCinema/commit/7cfa641058f1a9b31edab93ca5e5d513ade8ed68) | prova_finestra: lo spostamento si verifica dopo il rilascio (con il trascinamento a contorno Windows sposta la finestra solo al rilascio: la finestra passava da 0,0 a 160,100 ma la prova lo contava come fallito) |
| 724 | 2026-12-15 | [7af8e4a5](https://github.com/xeenz99/MyCinema/commit/7af8e4a539f1aad34b4b8253a585259d395df51e) | Implementa motore video Jellyfin server-side (Blocco 17A) |
| 725 | 2026-12-15 | [a9570d70](https://github.com/xeenz99/MyCinema/commit/a9570d70879a75eb4dd2da4831266dcd252694be) | Blocco 17A: hardening proxy, sessioni e prove di sicurezza |
| 726 | 2026-12-15 | [e847064a](https://github.com/xeenz99/MyCinema/commit/e847064a43c5617a3c5c17f74df4030c9968e440) | Player: hls.js 1.6.13 in copia locale (ui_web/vendor) |
| 727 | 2026-12-15 | [c7a58de9](https://github.com/xeenz99/MyCinema/commit/c7a58de9a5b986f6252d15e2b15a9b93d1759b34) | Blocco 17B-1: consegna completa |
| 728 | 2026-12-15 | [3e67ef65](https://github.com/xeenz99/MyCinema/commit/3e67ef65b263ad710e2cb6db8f7fca5fa5b16d31) | Blocco 17B-1: consegna completa |
| 729 | 2026-12-15 | [541e8ed2](https://github.com/xeenz99/MyCinema/commit/541e8ed28f7ffc1be10dbd7d4a72d5af7f9ac27d) | Blocco 17B-1: consegna completa |
| 730 | 2026-12-15 | [9f5752a1](https://github.com/xeenz99/MyCinema/commit/9f5752a104b7ecc3591559b5be41615290623013) | Blocco 17B-1: consegna completa |
| 731 | 2026-12-15 | [beb03260](https://github.com/xeenz99/MyCinema/commit/beb03260e387fd63700f370b993a6b57cf1dfff6) | Correzioni revisione Blocco 17B-1 |
| 732 | 2026-12-15 | [29f44a5a](https://github.com/xeenz99/MyCinema/commit/29f44a5a7172bfc3bc6dcc0113650f11739b5d67) | Correggi etichette accessibili del player |
| 733 | 2026-12-15 | [2487ace6](https://github.com/xeenz99/MyCinema/commit/2487ace62c99b77753e4088c2ceffe9f5d438b46) | 17B-1 revisione: Riprova riparte dalla stessa posizione; prova speciali |
| 734 | 2026-12-15 | [d89a29a7](https://github.com/xeenz99/MyCinema/commit/d89a29a740696aa99eac6f910513c042f145a5b0) | 17B-2: API tracce audio e sottotitoli WebVTT |
| 735 | 2026-12-15 | [9ddc91e8](https://github.com/xeenz99/MyCinema/commit/9ddc91e85e5785cdd010fcec76d87a1596bff709) | 17B-2: controlli audio e sottotitoli WebVTT |
| 736 | 2026-12-15 | [5c388582](https://github.com/xeenz99/MyCinema/commit/5c388582ea367ced1b55243091550544f47c4053) | 17B-2: rifinitura responsive player |
| 737 | 2026-12-15 | [fac9913b](https://github.com/xeenz99/MyCinema/commit/fac9913b282ac3f3d9687eb38fd15b39e7cf60a8) | 17B-2: prove tracce e sicurezza contenuti serviti |
| 738 | 2026-12-15 | [efb14ead](https://github.com/xeenz99/MyCinema/commit/efb14eadc64473d772c56a6e42b9ead6164914da) | 17B-2: screenshot player mobile e desktop |
| 739 | 2026-12-15 | [e3fcdde3](https://github.com/xeenz99/MyCinema/commit/e3fcdde356dc71079bae22485dca4fb71de52089) | Correggi ordine prova sicurezza HTML e JS |
| 740 | 2026-12-15 | [78986c8c](https://github.com/xeenz99/MyCinema/commit/78986c8c60ba0fc1a6ff84a2fd46289decc90ff7) | 17B-2: rifinisci tracce e verifica responsive player |
| 741 | 2026-12-15 | [3b84a142](https://github.com/xeenz99/MyCinema/commit/3b84a1420bf229dfc9fd19ef4575302d71beb0bc) | 17B-2: allinea sottotitoli e ripresa alla posizione |
| 742 | 2026-12-15 | [fca1a71f](https://github.com/xeenz99/MyCinema/commit/fca1a71f8f5bf50d20728ce35e0bcd57bb6b01ff) | 17B-2: completa audit player e prove proxy sottotitoli |
| 743 | 2026-12-15 | [999b1bb1](https://github.com/xeenz99/MyCinema/commit/999b1bb10f204f223289d4ef97939c52358972d3) | 17B-2: conserva posizione assoluta nei flussi convertiti |
| 744 | 2026-12-15 | [c3c74137](https://github.com/xeenz99/MyCinema/commit/c3c7413792bb1d8f9e643d621ab0b7bdc8abda8d) | 17B-2: mantiene tempi e seek assoluti dopo cambio audio |
| 745 | 2026-12-15 | [0a6770a2](https://github.com/xeenz99/MyCinema/commit/0a6770a2e528d9866c4a998ef9e6a513d6ca5464) | 17B-2: conserva il punto di ripresa anche sugli errori iniziali |
| 746 | 2026-12-15 | [2940cc54](https://github.com/xeenz99/MyCinema/commit/2940cc5498ce856bd94582148056c164bb33a7dd) | 17B-2: garantisce il cambio della traccia audio |
| 747 | 2026-12-15 | [f213cbc4](https://github.com/xeenz99/MyCinema/commit/f213cbc46fa163c578157be7dd7cbb95960a8a16) | 17B-2: allinea il tempo WebVTT al flusso effettivo |
| 748 | 2026-12-15 | [a0da9fbb](https://github.com/xeenz99/MyCinema/commit/a0da9fbb23e26b93bcf209e4bbb800e5c0e17f0d) | 17B-2: prova cambio audio con remux e ripresa |
| 749 | 2026-12-15 | [a1e9a8ba](https://github.com/xeenz99/MyCinema/commit/a1e9a8ba7bf584738bee3a58e547c93b0f767fb3) | 17B-2 revisione: sottotitoli allineati, scarto del flusso rilevato, prova corretta |
| 750 | 2026-12-15 | [733c93c1](https://github.com/xeenz99/MyCinema/commit/733c93c1f4ac5bbaab326f0c3ab128e13172c069) | Unione Blocco 17 (player web) in hardening per la 1.8.0-beta.2 |
| 751 | 2026-12-15 | [27caeaef](https://github.com/xeenz99/MyCinema/commit/27caeaef26311443255be52dccc8f538da99b484) | vendor: nessuna conversione dei fine riga per le librerie copiate |
| 752 | 2026-12-15 | [c000758c](https://github.com/xeenz99/MyCinema/commit/c000758c39c3320121b08314953a1c349ee97728) | Da recuperare: poster e titolo aprono la scheda del titolo |
| 753 | 2026-12-15 | [675feab2](https://github.com/xeenz99/MyCinema/commit/675feab2ea75484e7282206bc26b70b2e08efe69) | Player: accetta gli URL Jellyfin con /videos/ minuscolo (collaudo beta.2) |
| 754 | 2026-12-15 | [296c5df9](https://github.com/xeenz99/MyCinema/commit/296c5df932136efffc3ea34ce950588f7472538e) | Player: ID Jellyfin confrontati anche in formato GUID con trattini; registro diagnostico |
| 755 | 2026-12-15 | [4fe8908a](https://github.com/xeenz99/MyCinema/commit/4fe8908a3a7f418a6e14cffe5f3e363048bc2882) | Da recuperare: tutta la riga apre la scheda (collaudo beta.2) |
| 756 | 2026-12-15 | [e4b796d8](https://github.com/xeenz99/MyCinema/commit/e4b796d867b397165e88e2de29354da8da8974a1) | Player sul telefono: disposizione in verticale e in orizzontale (collaudo beta.2) |
| 757 | 2026-12-15 | [d6e1b47c](https://github.com/xeenz99/MyCinema/commit/d6e1b47c61b3a1ba92ea1cda61fa8bf817a81387) | Player: carta «Prossimo episodio» con partenza automatica (collaudo beta.2) |
| 758 | 2026-12-15 | [464d8a60](https://github.com/xeenz99/MyCinema/commit/464d8a60ca1fa14e4596542a6ba2249c889c6678) | Player: Salta sigla / Salta riassunto e prossimo episodio sui titoli di coda |
| 759 | 2026-12-16 | [a6311421](https://github.com/xeenz99/MyCinema/commit/a6311421733ac46381a74d5bd85edf07dc2f48aa) | Player in stile Netflix sul telefono; niente notifica «Telefono sincronizzato» |
| 760 | 2026-12-16 | [f91c062b](https://github.com/xeenz99/MyCinema/commit/f91c062b765fddd998a62ead21da1f9604ed21e8) | Player: posizione e fine visione mandate a Jellyfin (Riprendi allineato su TV e telefono) |
| 761 | 2026-12-16 | [f0a3b9c7](https://github.com/xeenz99/MyCinema/commit/f0a3b9c7ceaab7113e47a9c812deec55f6f5b987) | Libreria: un film cancellato dalla pulizia non resta negli elenchi (collaudo beta.2) |
| 762 | 2026-12-16 | [9e34fef7](https://github.com/xeenz99/MyCinema/commit/9e34fef72913ff163233d0191d97167d3c56c308) | Generi sempre in italiano (collaudo beta.2) |
| 763 | 2026-12-16 | [d74aacf6](https://github.com/xeenz99/MyCinema/commit/d74aacf62c50058cc4e29f4bcc4f4da18f13b70e) | Roadmap condivisa: aggiornamento 16/12 (beta.2, coda della beta.3, lingua inglese e selettore lingua) |
| 764 | 2026-12-16 | [85ea2084](https://github.com/xeenz99/MyCinema/commit/85ea2084d8b68b2f464ceffd33c5722eb9033575) | 1.8.0-beta.2: novità aggiornate con il player e le correzioni del collaudo |
| 765 | 2026-12-15 | [683e04b3](https://github.com/xeenz99/MyCinema/commit/683e04b38d54f382511af146c10f8a1a10203f4b) | Riporta il Blocco 18 revisionato sulla base hardening aggiornata |
| 766 | 2026-12-15 | [6c6604d4](https://github.com/xeenz99/MyCinema/commit/6c6604d45aaaac59e7d9e7b0f29918fee5ba13f2) | Riporta il Blocco 18 revisionato sulla base hardening aggiornata |
| 767 | 2026-12-15 | [10d99fc9](https://github.com/xeenz99/MyCinema/commit/10d99fc99713d43137636b803bc43b148e88583f) | Riporta il Blocco 18 revisionato sulla base hardening aggiornata |
| 768 | 2026-12-15 | [d1c94400](https://github.com/xeenz99/MyCinema/commit/d1c94400e79dbf11e7428525ffd03b987a2a9bea) | Mantiene la navigazione Impostazioni senza rerender sulla base aggiornata |
| 769 | 2026-12-15 | [8ff58677](https://github.com/xeenz99/MyCinema/commit/8ff586774b3bb3543c47626fb2dc11bf220df59c) | Riapplica gli stili Impostazioni senza perdere gli aggiornamenti hardening |
| 770 | 2026-12-15 | [1e6bcdd9](https://github.com/xeenz99/MyCinema/commit/1e6bcdd9ee899a77464761965e7e2d63ffe024aa) | Completa il ripristino delle schede dopo la ricerca |
| 771 | 2026-12-16 | [7394bf87](https://github.com/xeenz99/MyCinema/commit/7394bf8799ebc4dec7b0679595107071afd2600d) | Unione Blocco 18 (Impostazioni) con hardening 464d8a6 + correzioni di revisione |
| 772 | 2026-12-16 | [4945e634](https://github.com/xeenz99/MyCinema/commit/4945e6344f6e6490012ee530e9fc9cffadd5f0f6) | Aggiunge supporto locale a Tailscale Serve per HTTPS |
| 773 | 2026-12-16 | [98e9a165](https://github.com/xeenz99/MyCinema/commit/98e9a1654483214b66fc416e90998825f9d74131) | Protegge gli header proxy Tailscale e abilita cookie Secure |
| 774 | 2026-12-16 | [6021d6b4](https://github.com/xeenz99/MyCinema/commit/6021d6b4ea4ce933a92a9f4c7dbeaa3d8e0d6332) | Espone indirizzo HTTPS Tailscale nelle impostazioni telefono |
| 775 | 2026-12-16 | [c3f6bed0](https://github.com/xeenz99/MyCinema/commit/c3f6bed091ac5b23f2a54c06a5de3a77eb6e7dbe) | Aggiunge interruttore HTTPS Tailscale alle impostazioni telefono |
| 776 | 2026-12-16 | [e3de6c4b](https://github.com/xeenz99/MyCinema/commit/e3de6c4bfa54ac4d149372248f9f316ebf65fae6) | Rimuove il vincolo portrait dal manifest PWA |
| 777 | 2026-12-16 | [294557a7](https://github.com/xeenz99/MyCinema/commit/294557a79981bbcd9fcf976533ebe7d72cca6ce3) | Aggiunge prove simulate Tailscale e controlli PWA |
| 778 | 2026-12-16 | [8a553bf8](https://github.com/xeenz99/MyCinema/commit/8a553bf8695cbfb7e987d00c77bf51d0d0e491aa) | Aggiunge prove sicurezza per proxy Tailscale e cookie HTTPS |
| 779 | 2026-12-16 | [9738dcc2](https://github.com/xeenz99/MyCinema/commit/9738dcc20010f1d7497a5cc959da2e8878d9442c) | Allinea l'interruttore Tailscale al controllo grafico esistente |
| 780 | 2026-12-16 | [77f7f46c](https://github.com/xeenz99/MyCinema/commit/77f7f46ce01b87d086bf4fadeaee58df637190d1) | Chiarisce errori privilegi e certificati HTTPS Tailscale |
| 781 | 2026-12-16 | [a3655671](https://github.com/xeenz99/MyCinema/commit/a3655671151de2376226991c7e2500935188eb41) | Mostra il link HTTPS solo quando Serve è attivo in MyCinema |
| 782 | 2026-12-16 | [693a8e5b](https://github.com/xeenz99/MyCinema/commit/693a8e5bd678a90a0698e9dd2b7a20ff8d8759c1) | Verifica il nome HTTPS prima di confermare l'attivazione Serve |
| 783 | 2026-12-16 | [5c805622](https://github.com/xeenz99/MyCinema/commit/5c8056227a36028d1f7d63a1c22b945209fb0d5a) | Adegua le prove al controllo del DNSName dopo Serve |
| 784 | 2026-12-16 | [3f5b65c8](https://github.com/xeenz99/MyCinema/commit/3f5b65c859cd3592a2a7fb3b93671543186f787c) | Combina IP inoltrato e identità Tailscale per il blocco PIN |
| 785 | 2026-12-16 | [0a248d17](https://github.com/xeenz99/MyCinema/commit/0a248d17aa3374e8e370b32f724d2bb69297cb46) | Aggiorna l'aspettativa sul fingerprint proxy IP e identità |
| 786 | 2026-12-16 | [87692203](https://github.com/xeenz99/MyCinema/commit/876922036faddd97b02d0a2214b875cd77c12b7a) | Corregge i percorsi Windows nella prova di ricerca eseguibile |
| 787 | 2026-12-16 | [dab8f1f0](https://github.com/xeenz99/MyCinema/commit/dab8f1f0062d910abe05702f51b17f9193fd1270) | Corregge i percorsi Windows nella prova di ricerca eseguibile |
| 788 | 2026-12-16 | [b6aa8ee9](https://github.com/xeenz99/MyCinema/commit/b6aa8ee98843917f7b8ebfa65dd72fd8828332d2) | Integra prove sicurezza Tailscale e PWA nel workflow web |
| 789 | 2026-12-16 | [d05364ae](https://github.com/xeenz99/MyCinema/commit/d05364aed99aabe32499c35ed023652fb5c7865d) | Completa selettore e gate delle prove web Tailscale |
| 790 | 2026-12-16 | [e3157b5b](https://github.com/xeenz99/MyCinema/commit/e3157b5b59d0010a43b91d02420398ff4d53da39) | Prova che il PIN resta obbligatorio anche con peer loopback |
| 791 | 2026-12-16 | [a2e2fc1b](https://github.com/xeenz99/MyCinema/commit/a2e2fc1b707fae83acc32e96d1c63c9cd4e4a053) | Prova il collegamento UI e il salvataggio dell'interruttore HTTPS |
| 792 | 2026-12-16 | [474e6045](https://github.com/xeenz99/MyCinema/commit/474e6045832b7d6d83c793eb9123f7ce4d70a6ee) | Aggiorna il commento sul controllo Origin per HTTPS |
| 793 | 2026-12-16 | [a356d976](https://github.com/xeenz99/MyCinema/commit/a356d976db94338ecf20631e51bc30e091ae5291) | Verifica anche toggle HTTPS e link DNS nell'interfaccia |
| 794 | 2026-12-16 | [450485b3](https://github.com/xeenz99/MyCinema/commit/450485b34e4fcaa28f5931af4c264b5d5735532f) | Ripristina Serve se non è disponibile un nome HTTPS |
| 795 | 2026-12-16 | [14e2adfe](https://github.com/xeenz99/MyCinema/commit/14e2adfe467d7b6dc8ce0087ddc12d8cb40fc4e9) | Prova il rollback se Tailscale non restituisce il nome HTTPS |
| 796 | 2026-12-16 | [36dade9c](https://github.com/xeenz99/MyCinema/commit/36dade9c5115566b87da70061355287d02daf8a2) | Corregge il separatore nella lista delle prove Tailscale |
| 797 | 2026-12-16 | [e33cf165](https://github.com/xeenz99/MyCinema/commit/e33cf1655acfb2944296523c27a6437d60a154b8) | Corregge la continuazione di riga nella prova Windows |
| 798 | 2026-12-16 | [ff438761](https://github.com/xeenz99/MyCinema/commit/ff438761d1d0214dcf55526ebc720d84d0892d47) | Corregge la continuazione di riga nella prova proxy |
| 799 | 2026-12-16 | [4462aca1](https://github.com/xeenz99/MyCinema/commit/4462aca18fa4674387b69e3140e81ab0d80a29fd) | Prova i dati HTTPS della pagina Telefono e la risposta remota ridotta |
| 800 | 2026-12-16 | [1188fae5](https://github.com/xeenz99/MyCinema/commit/1188fae55485e1b309ff56584a3ba1aba4e253ed) | Gestisce anche JSON Tailscale con struttura inattesa |

### Interventi 801–900

| N. | Data | Commit | Scopo della modifica |
|---|---|---|---|
| 801 | 2026-12-16 | [192f5c31](https://github.com/xeenz99/MyCinema/commit/192f5c31948786205daf8f443b39261c61cddf9f) | Integra le prove HTTPS nel workflow senza cambiare il resto della CI |
| 802 | 2026-12-16 | [43129a50](https://github.com/xeenz99/MyCinema/commit/43129a50f3974a580685c865523c63318984c303) | Verifica dimensioni reali e formato delle icone PWA |
| 803 | 2026-12-16 | [e32836d0](https://github.com/xeenz99/MyCinema/commit/e32836d00c51f1971d99f8deee6551d4dd705e15) | Corregge il confronto della firma PNG nelle prove |
| 804 | 2026-12-16 | [c22f0592](https://github.com/xeenz99/MyCinema/commit/c22f0592ee2c0082cd341d6de47dca2f6a6a957e) | Aggiunge una prova che simula subprocess senza avviare Tailscale |
| 805 | 2026-12-16 | [29685024](https://github.com/xeenz99/MyCinema/commit/296850245cd482b61c0d087544f39e9c99f29521) | Corregge la continuazione nella prova subprocess simulata |
| 806 | 2026-12-16 | [f29a97d5](https://github.com/xeenz99/MyCinema/commit/f29a97d5ea6876ca0db1b87e2fa161ca74e835f3) | Corregge il separatore nella lista delle prove subprocess |
| 807 | 2026-12-16 | [7094bcef](https://github.com/xeenz99/MyCinema/commit/7094bcefac35f77d27ceaeb22d8bd33658839823) | Limita la fiducia proxy esattamente a 127.0.0.1 su httpd_tel |
| 808 | 2026-12-16 | [65c3bdc8](https://github.com/xeenz99/MyCinema/commit/65c3bdc87ba9ceee857bb30802aa47567171b26f) | Revisione Blocco 19: prova privilegi reale, stato Tailscale in cache, un solo avviso |
| 809 | 2026-12-16 | [0545fe83](https://github.com/xeenz99/MyCinema/commit/0545fe830da2e395a51d73addcc8a2c163d1ab3f) | Aggiunge navigazione chip e pagina filtri per genere |
| 810 | 2026-12-16 | [616db2fe](https://github.com/xeenz99/MyCinema/commit/616db2feaa5c0e4e8ec26937e47975bfef6411ad) | Espone generi film e data di aggiunta per ordinamento |
| 811 | 2026-12-16 | [05601e73](https://github.com/xeenz99/MyCinema/commit/05601e73914520b61dc47150cb1e07e76d970c18) | Aggiunge endpoint server-side per titoli e scoperta per genere |
| 812 | 2026-12-16 | [8982e12c](https://github.com/xeenz99/MyCinema/commit/8982e12c93ce81a446f71172ceef049d73c930c6) | Completa caricamento pagina genere e ancora la sezione TMDB |
| 813 | 2026-12-16 | [8095f161](https://github.com/xeenz99/MyCinema/commit/8095f16166285816ee3f6c22eaad5ad36a44cb51) | Stilizza chip genere e filtri scorrevoli responsive |
| 814 | 2026-12-16 | [9a53d7f3](https://github.com/xeenz99/MyCinema/commit/9a53d7f3c16b6c228745a31158d7a6bd4e6a93b0) | Aggiunge prove server-side e strutturali per la pagina Generi |
| 815 | 2026-12-16 | [3b07456c](https://github.com/xeenz99/MyCinema/commit/3b07456cca9547b4bc88e61ae0ab80ca91dd0419) | Aggiunge screenshot e audit responsive della pagina Generi |
| 816 | 2026-12-16 | [15ca1763](https://github.com/xeenz99/MyCinema/commit/15ca1763739b2c91880f523ec0086fc2199e0823) | Integra le prove della pagina Generi nel workflow web |
| 817 | 2026-12-16 | [e0316dc4](https://github.com/xeenz99/MyCinema/commit/e0316dc4d26c447b80901d54df3b82f723ee7818) | Sincronizza stato filtri film e riconosce le righe genere scorrevoli |
| 818 | 2026-12-16 | [806b54ea](https://github.com/xeenz99/MyCinema/commit/806b54ea7cdc25b154fbb54cd35f5f64b229f097) | Sistema il riepilogo delle prove Generi |
| 819 | 2026-12-16 | [2d53447d](https://github.com/xeenz99/MyCinema/commit/2d53447d4a539d83827b314448605e89fcc1fe6d) | Rende visibile il focus da tastiera sui filtri genere |
| 820 | 2026-12-16 | [4f01145e](https://github.com/xeenz99/MyCinema/commit/4f01145ee2ec79e77545c445c4da5781ef49b20e) | Rafforza le prove strutturali di accessibilità e navigazione |
| 821 | 2026-12-16 | [7daef193](https://github.com/xeenz99/MyCinema/commit/7daef193f4b0713d3b968878b89f4bf070f35b6d) | Verifica l'endpoint genere con la libreria finta prima degli screenshot |
| 822 | 2026-12-16 | [a29ee8c0](https://github.com/xeenz99/MyCinema/commit/a29ee8c00fef4a800daa09bbabf7a1a264b03e39) | Corregge i selettori multipli dei filtri e delle card da scoprire |
| 823 | 2026-12-16 | [c8267888](https://github.com/xeenz99/MyCinema/commit/c826788839424464f723c137df75ae238e54204e) | Corregge i selettori multipli dei filtri e delle card da scoprire |
| 824 | 2026-12-16 | [1ed623fa](https://github.com/xeenz99/MyCinema/commit/1ed623fa805f813ccf07fe42d69d875b236c4e23) | Corregge i selettori multipli dei filtri e delle card da scoprire |
| 825 | 2026-12-16 | [05414cca](https://github.com/xeenz99/MyCinema/commit/05414ccab621867bd0045e56be4f16b26ef4f648) | Confronta anche i titoli TV TMDB tramite il nome italiano |
| 826 | 2026-12-16 | [bce0e38b](https://github.com/xeenz99/MyCinema/commit/bce0e38ba74d47c964735c82971c9ee4a46ecaf8) | Conserva i generi nell'archivio per i titoli ex |
| 827 | 2026-12-16 | [8662a699](https://github.com/xeenz99/MyCinema/commit/8662a699c0ee5a0f64d634464c20d6228284d509) | Verifica chip nella scheda TMDB e nessuna chiamata TMDB senza chiave |
| 828 | 2026-12-16 | [3b6d9b82](https://github.com/xeenz99/MyCinema/commit/3b6d9b828051eb7427fea1bde92cc99a4b86eaa0) | Misura esplicitamente i pulsanti dei filtri genere a 390 px |
| 829 | 2026-12-16 | [219847ee](https://github.com/xeenz99/MyCinema/commit/219847ee27bc93793ffd4f00413f71154ce23d51) | Usa la cache persistente TMDB senza memorizzare risposte vuote |
| 830 | 2026-12-16 | [769680af](https://github.com/xeenz99/MyCinema/commit/769680afe2f26c5355e1f054135ceb5c1e1537ae) | Evita la doppia cattura mobile della pagina Generi |
| 831 | 2026-12-16 | [9639e01d](https://github.com/xeenz99/MyCinema/commit/9639e01d72dec9d24425ada02afff16b3bbc94b8) | Salva nell'archivio i generi TMDB recuperati per titoli ed ex |
| 832 | 2026-12-16 | [6086cd51](https://github.com/xeenz99/MyCinema/commit/6086cd513e77157aa6f864cf8335292cceefc90b) | Blocco 20: parentesi mancante in app.js (SyntaxError: tutta la web app non partiva) |
| 833 | 2026-12-16 | [f9575119](https://github.com/xeenz99/MyCinema/commit/f95751199f76fc8ed19903f8db3a61d78458d562) | Revisione Blocco 20: unione con hardening 9e34fef/d74aacf + generi in italiano nella pagina Generi |
| 834 | 2026-12-16 | [1f383261](https://github.com/xeenz99/MyCinema/commit/1f383261812ba618b62ef68f5973ec9b0c513341) | Implementa tema MyCinema per Jellyfin (Blocco 21) |
| 835 | 2026-12-16 | [10fd2488](https://github.com/xeenz99/MyCinema/commit/10fd2488c96eacb238e6cbe944205cc596e70c77) | Preserva esattamente il CSS utente quando si rimuove il tema |
| 836 | 2026-12-16 | [05f4005f](https://github.com/xeenz99/MyCinema/commit/05f4005f1e54be7ed785e60f455926b8e6ba2042) | Nasconde le impostazioni del tema Jellyfin sulle sessioni remote |
| 837 | 2026-12-16 | [80e7143b](https://github.com/xeenz99/MyCinema/commit/80e7143babf447ddc371e203870ed087e04a1eb8) | Colloca il CSS Jellyfin tra le risorse ui_web incluse nell'installer |
| 838 | 2026-12-16 | [9da8bdbe](https://github.com/xeenz99/MyCinema/commit/9da8bdbe5ce4e9d881c9e4201caa5e1f47b1f569) | Completa preservazione CSS e nasconde l'azione remota |
| 839 | 2026-12-16 | [28134778](https://github.com/xeenz99/MyCinema/commit/281347783130eca98a7de25b716e3baec94fe633) | Corregge il binding multiplo dell'interruttore tema Jellyfin |
| 840 | 2026-12-16 | [4852bcd4](https://github.com/xeenz99/MyCinema/commit/4852bcd44f094b0fb8afbc43dcb88e1d3f4eef2f) | Corregge il binding multiplo dell'interruttore tema Jellyfin |
| 841 | 2026-12-16 | [01641ce7](https://github.com/xeenz99/MyCinema/commit/01641ce7f5eeeff935e639f3f1ebe5a0052743b9) | Revisione Blocco 21: interruttore collegato nella pagina giusta, tema che non copre gli sfondi |
| 842 | 2026-12-16 | [55861c50](https://github.com/xeenz99/MyCinema/commit/55861c507884587d6812bd31a9d76fc9ca734ce4) | Correzioni tecniche beta.3: rollback, installer e cache Home |
| 843 | 2026-12-16 | [8a7fa8f0](https://github.com/xeenz99/MyCinema/commit/8a7fa8f0f6bc6b590aa7e6cab6cd6f666d752884) | Rende ripetibile la prova di ripiego e corregge il gate CI tecnico |
| 844 | 2026-12-16 | [463f1320](https://github.com/xeenz99/MyCinema/commit/463f1320319c0cb3d9a37116668486d13dbcf9e8) | Allinea il segno anche alla granularità del timestamp delle impostazioni |
| 845 | 2026-12-16 | [9e3580aa](https://github.com/xeenz99/MyCinema/commit/9e3580aa42e5ab794c4a74384c3720790ab519c4) | Evita dipendenze dal contenitore UI nel calcolo aggiunto della scheda serie |
| 846 | 2026-12-16 | [af48191d](https://github.com/xeenz99/MyCinema/commit/af48191de34a2b1e5fda976f3aa5bad5b04b9924) | Verifica anche il timestamp del segno nel ritorno manuale |
| 847 | 2026-12-16 | [9a1d66da](https://github.com/xeenz99/MyCinema/commit/9a1d66da7374e8f7089b1ff7e1b47461f955b144) | Revisione Blocco 22: segno di ritorno provvisorio prima delle copie, definitivo dopo |
| 848 | 2026-12-16 | [3acdb8a5](https://github.com/xeenz99/MyCinema/commit/3acdb8a5c3a3be36fb3fa8a0d6e6e02ca44ee026) | Integrare nel ramo int3 le correzioni tecniche preparate su chatgpt/tecnico |
| 849 | 2026-12-16 | [8e4a4ba6](https://github.com/xeenz99/MyCinema/commit/8e4a4ba6f5862370d0094f865a1ba180c33ec942) | 1.8.0-beta.3: versione, novità (impostazioni, HTTPS/app, generi, tema Jellyfin, rollback) e prova aggiornamenti indipendente dalla versione |
| 850 | 2026-12-16 | [727bed9d](https://github.com/xeenz99/MyCinema/commit/727bed9db70e00f024baad6fb67eab54ea7190aa) | Prove schermate: la verifica Impostazioni riprova se la pagina è ancora in navigazione (Execution context was destroyed) |
| 851 | 2026-12-16 | [22b3985b](https://github.com/xeenz99/MyCinema/commit/22b3985bb1adc6039c25b8b0e48961bacfeda167) | 1.8.0-beta.3: app installata a schermo intero (niente avviso di Chrome nel player), vetrina della Home con scorrimento col dito e frecce sul PC |
| 852 | 2026-12-16 | [418b2cb3](https://github.com/xeenz99/MyCinema/commit/418b2cb330f470b73081e4d7bbffcac50a7f7257) | 1.8.0-beta.3: player con gesti luminosità/volume, blocco dei tocchi, X sempre toccabile, comandi in orizzontale riordinati |
| 853 | 2026-12-16 | [e4a196c6](https://github.com/xeenz99/MyCinema/commit/e4a196c68063ac41483ca924a8879098ed5a5c1d) | 1.8.0-beta.3: riquadro sopra le altre app (Picture-in-Picture) nel player |
| 854 | 2026-12-16 | [190e6dd4](https://github.com/xeenz99/MyCinema/commit/190e6dd4d03ba58d0fc61c0d7c7b1d13b3677dd3) | 1.8.0-beta.3: il video riparte da solo tornando nell'app dopo aver cambiato app |
| 855 | 2026-12-16 | [6be03a6f](https://github.com/xeenz99/MyCinema/commit/6be03a6f621e4348ef8aa0630279c37c72efb53b) | 1.8.0-beta.3: schermo acceso durante la visione (Screen Wake Lock), richiesto di nuovo al ritorno nella pagina |
| 856 | 2026-12-16 | [b7c42086](https://github.com/xeenz99/MyCinema/commit/b7c42086b44465a290e741bb50aafdc63c23f733) | 1.8.0-beta.3: barra in basso del telefono con 5 voci e pannello «Altro»; proposta di passare all'indirizzo HTTPS |
| 857 | 2026-12-16 | [1513d5be](https://github.com/xeenz99/MyCinema/commit/1513d5beab47cfeafd8d7c6bddb52ee15a220925) | App Android (APK) di MyCinema: contenitore WebView con luminosità, volume, schermo acceso, schermo intero e PiP veri |
| 858 | 2026-12-16 | [d98b441b](https://github.com/xeenz99/MyCinema/commit/d98b441b86b8e62e3eee8ede8f4eac9df6ce21c0) | App Android: usa l'SDK già presente sul runner (setup-android falliva) |
| 859 | 2026-12-16 | [3b3c8c07](https://github.com/xeenz99/MyCinema/commit/3b3c8c07040bae128a38c6d4b2d51199da924777) | 1.8.0-beta.3: novità con l'app Android |
| 860 | 2026-12-16 | [041ce6b8](https://github.com/xeenz99/MyCinema/commit/041ce6b82199f49133507963bb1729dfb28d0f4d) | 1.8.0-beta.3: comandi nel riquadro PiP (±10 s, pausa, avanzamento) e icone ±10 più chiare |
| 861 | 2026-12-16 | [c2f8eb58](https://github.com/xeenz99/MyCinema/commit/c2f8eb5828a949979697d60a8eb2f46b1e108472) | 1.8.0-beta.3: tornando dal PiP il player torna a schermo intero in orizzontale (pulsante se il browser chiede un tocco) |
| 862 | 2026-12-16 | [65f9b74e](https://github.com/xeenz99/MyCinema/commit/65f9b74eb7bc01bd53b06a05c168a477a6b41603) | 1.8.0-beta.3: l'indicatore di luminosità/volume e l'avviso di sblocco ora scompaiono (la regola display copriva hidden) |
| 863 | 2026-12-16 | [0b8e9fae](https://github.com/xeenz99/MyCinema/commit/0b8e9faea2c607de21b3ab53c769732ee98a2e32) | 1.8.0-beta.3: indicatore di luminosità/volume più snello |
| 864 | 2026-12-16 | [0200ace4](https://github.com/xeenz99/MyCinema/commit/0200ace445b6d1d3904a6f8593316a43673ca994) | 1.8.0-beta.3: il player tiene sveglio il PC; «Sveglia il PC» (Wake on LAN) dall'app Android |
| 865 | 2026-12-16 | [3d78707a](https://github.com/xeenz99/MyCinema/commit/3d78707aa12641e25afd0b13fd2719856dc5c96c) | 1.8.0-beta.3: «Il PC non risponde» al posto dell'errore del browser, con nuovo tentativo automatico |
| 866 | 2026-12-16 | [495538ba](https://github.com/xeenz99/MyCinema/commit/495538bae9dab364ea2a7382c164008a91143995) | 1.8.0-beta.3: blocco della rotazione nel player (orizzontale bloccato / rotazione libera), anche nell'app Android |
| 867 | 2026-12-16 | [be455ca5](https://github.com/xeenz99/MyCinema/commit/be455ca5d34b7a486b73469d07028c0f91cff054) | Icone ±10: il «10» disegnato con tratti invece che con testo SVG (audit testi piccoli e resa uguale ovunque) |
| 868 | 2026-12-16 | [285b4c4c](https://github.com/xeenz99/MyCinema/commit/285b4c4c2cb1047b06d94c61aa3900f8a370b475) | PiP (app Android): la barra di avanzamento si nasconde da sola |
| 869 | 2026-12-16 | [8bc903c9](https://github.com/xeenz99/MyCinema/commit/8bc903c9f01aaf2ad8b215e1df1a9b665e5f1a2d) | Telefono: tolto il riquadro azzurro del browser al tocco dei pulsanti (tap highlight), focus da tastiera invariato |
| 870 | 2026-12-16 | [6d23f864](https://github.com/xeenz99/MyCinema/commit/6d23f86475fac5ae83a6dff59ad7a677a9be22e9) | Telefono: il pannello «Altro» si chiude trascinandolo verso il basso (dalla maniglia o dal contenuto in cima) |
| 871 | 2026-12-16 | [b433c14e](https://github.com/xeenz99/MyCinema/commit/b433c14e5919ea36e86521b8d95b3ccc8ce9009c) | Copertine: il PC riprova a scaricarle; il browser riprova due volte e poi mostra il riquadro col titolo invece dell'immagine rotta |
| 872 | 2026-12-16 | [309f9828](https://github.com/xeenz99/MyCinema/commit/309f9828f372ca171aa9f8be5efa3cec99cf88e3) | Riposo: il PC non si sospende da solo mentre il telefono usa MyCinema o il player è in uso; MAC per «Sveglia il PC» pronto subito |
| 873 | 2026-12-16 | [69b5d74f](https://github.com/xeenz99/MyCinema/commit/69b5d74f807fbb428ba3d1f2b2e97f12d6548033) | 1.8.0-beta.4: versione e novità (correzioni del collaudo della beta.3) |
| 874 | 2026-12-16 | [79f17fa9](https://github.com/xeenz99/MyCinema/commit/79f17fa985d002392011475d63453a377ea0e67f) | Player: schermo nero prima del primo fotogramma (niente icona grigia «play» di Android all'avvio e al cambio episodio) |
| 875 | 2026-12-16 | [d3bf4f62](https://github.com/xeenz99/MyCinema/commit/d3bf4f62fb5ecc147188294b0be8d838b1b5ebf6) | Correzioni dal collaudo: PiP con minutaggio, titolo e caricamento del player, pulizia dal giorno dopo, avviso aggiornamento sul telefono, «Dove guardarlo» a gruppi |
| 876 | 2026-12-16 | [f66d3ddb](https://github.com/xeenz99/MyCinema/commit/f66d3ddb882e9ae01e0e15d1690fc09952a7409d) | 1.8.0-beta.5: versione e novità (collaudo della beta.4, firma definitiva dell'app Android) |
| 877 | 2026-12-16 | [10934101](https://github.com/xeenz99/MyCinema/commit/10934101c223fc41f19d2b5e24c94421bbda8e09) | PiP: «Salta sigla» e «Prossimo episodio» anche nel riquadro (pulsanti dell'app Android e Media Session nel browser) |
| 878 | 2026-12-16 | [85052a55](https://github.com/xeenz99/MyCinema/commit/85052a556c46326747ff73d90117fa933fda2568) | Player: mini-player (pulsante «Riduci») per continuare a usare MyCinema mentre il video va |
| 879 | 2026-12-16 | [1c6d7f2d](https://github.com/xeenz99/MyCinema/commit/1c6d7f2d5f15911cd3f805c8cf5e49f2adb58374) | Beta.6: doppio tocco ±10, velocità, tracce per serie, sigla saltata da sola, mini-player trascinabile, Home aggiornata alla chiusura, PIN fuori dalle notifiche, risveglio del PC all'avvio dell'app |
| 880 | 2026-12-16 | [cd5cc1f3](https://github.com/xeenz99/MyCinema/commit/cd5cc1f310b9d17d944a7a8c74739b200bc3d1dd) | 1.8.0-beta.6: versione e novità |
| 881 | 2026-12-16 | [fc9061a6](https://github.com/xeenz99/MyCinema/commit/fc9061a6d631892d76b79224eac1a923fe000b00) | Player: carica in anticipo l'episodio (buffer fino a 1 ora / 600 MB, 90 s dietro), così uscendo di casa il video continua |
| 882 | 2026-12-16 | [19b540b4](https://github.com/xeenz99/MyCinema/commit/19b540b420f5f1d53d2d30e189e92091a4c90f28) | App e pagina offline: dopo «Sveglia il PC» riapre MyCinema appena il PC risponde (controllo ogni 1,5 s) invece di aspettare 20 s fissi |
| 883 | 2026-12-16 | [5c734d67](https://github.com/xeenz99/MyCinema/commit/5c734d671bcab5ad4c0585f7018049fc87c85e2d) | Barretta del punto di ripresa sotto Continua/Guarda; Continua a guardare riletto a ogni fine visione (anche app lasciata) e Home del PC aggiornata al ritorno; telefoni collegati riconoscibili (app, browser, modello) |
| 884 | 2026-12-16 | [becc3e08](https://github.com/xeenz99/MyCinema/commit/becc3e08474038d4c22a7a4dbb3d8802641ec358) | Prova proxy Tailscale: accedi finto accetta il nuovo parametro modo |
| 885 | 2026-12-16 | [657244db](https://github.com/xeenz99/MyCinema/commit/657244dbc4780d836ffa1c7dda4431ee73968d2c) | Scheda serie: «Continua» riprende l'episodio a metà in Jellyfin (da qualsiasi dispositivo) anche se già segnato visto |
| 886 | 2026-12-16 | [aef6ff99](https://github.com/xeenz99/MyCinema/commit/aef6ff996f17e225e8730aa48f5caafdca952a3b) | Episodi: barra di avanzamento e «Da riprendere» sull'episodio lasciato a metà |
| 887 | 2026-12-16 | [bf518926](https://github.com/xeenz99/MyCinema/commit/bf518926befc50695d0828657c3ab868b5f85e1a) | Stesso punto di ripresa su tutti i dispositivi: posizione ogni 10 s, Continua a guardare riletto ogni minuto a video aperto, Home e schede aggiornate al ritorno sulla finestra |
| 888 | 2026-12-16 | [76610def](https://github.com/xeenz99/MyCinema/commit/76610def34e4f1861e5bac34fcd02d9db6d82530) | Versione 1.8.0-beta.7 e novità |
| 889 | 2026-12-16 | [8461d2c7](https://github.com/xeenz99/MyCinema/commit/8461d2c799635f16ccf18d59d4a37cda808758df) | Barretta di ripresa: scritta «Sei arrivato qui in SxxEyy · mancano N min» |
| 890 | 2026-12-16 | [9fa9641f](https://github.com/xeenz99/MyCinema/commit/9fa9641f9683b59081353025a7daa6bf6fa988dd) | Continua a guardare: una sola scheda per serie, l'episodio a metà ha la precedenza sul «prossimo» di Jellyfin |
| 891 | 2026-12-16 | [3af53bd1](https://github.com/xeenz99/MyCinema/commit/3af53bd1d35376d22a47c668dfa53f8e4191fbeb) | PC: schermo intero vero della finestra e trascinamento dalla barra del player; versione 1.8.0-beta.8 |
| 892 | 2026-12-16 | [5357a358](https://github.com/xeenz99/MyCinema/commit/5357a35806bbd181cf06f112774e1c2c4d0acb2f) | Schede: «+N» con elenco completo delle stagioni sopra la copertina; stagioni future come «Prossima uscita» |
| 893 | 2026-12-16 | [fa80edee](https://github.com/xeenz99/MyCinema/commit/fa80edeef07cae01383513d540f9b802e5b31de6) | «+N» stagioni: zona di tocco 40×32 e testo 12 px (audit mobile) |
| 894 | 2026-12-16 | [010e9bba](https://github.com/xeenz99/MyCinema/commit/010e9bba13058b64c6e05dc33b9968188c06d3be) | PC: schermo intero affidabile (stato riletto dalla finestra), video da bordo a bordo con comandi sovrapposti che si nascondono, pulsanti della finestra ripristinati; versione 1.8.0-beta.9 |
| 895 | 2026-12-16 | [b14ed86d](https://github.com/xeenz99/MyCinema/commit/b14ed86d8f7cb7da017697e97dc8bb7aad20f08e) | Niente zoom col pizzico nell'app Android, nella web app e nel player; versione 1.8.0-beta.10 |
| 896 | 2026-12-16 | [a36ea1f0](https://github.com/xeenz99/MyCinema/commit/a36ea1f07eff88bf0b0f1e39da1627bc59235b11) | Definisci le regole permanenti di sviluppo e pubblicazione |
| 897 | 2026-12-16 | [98c7a6b0](https://github.com/xeenz99/MyCinema/commit/98c7a6b00290b6ec1ae96632878c04230e8b13d5) | Proteggi i registri e vincola la beta.11 al collaudo Windows di entrambi i pacchetti |
| 898 | 2026-12-16 | [a3471d2b](https://github.com/xeenz99/MyCinema/commit/a3471d2bbbdf004946d94d75fba89d6fbde915d1) | Estendi le regole permanenti per errori, segnalazioni e rollback |
| 899 | 2026-12-16 | [b339beb0](https://github.com/xeenz99/MyCinema/commit/b339beb00053e77412c048303dd66bf1b683090b) | Rendi ripetibile la migrazione interrotta e verifica Issues e controlli prima della beta |
| 900 | 2026-12-16 | [00dfad3c](https://github.com/xeenz99/MyCinema/commit/00dfad3cd71e2b713b1b1a113e3eb3737858c461) | Rendi obbligatoria una beta a ogni traguardo con prove per PC, telefono e TV |

### Interventi 901–909

| N. | Data | Commit | Scopo della modifica |
|---|---|---|---|
| 901 | 2026-12-16 | [f6b4c095](https://github.com/xeenz99/MyCinema/commit/f6b4c0958fa23e1cabcd3807f68fbd4979477584) | Includi le prove per PC, telefono e TV e controlla le note della beta.11 |
| 902 | 2026-12-16 | [c9d02b68](https://github.com/xeenz99/MyCinema/commit/c9d02b68e5ce69ddb7baf74c1b41f2aeb8bad786) | Collauda gli aggiornamenti dalla 1.7.9, dall’ultima stabile e dall’ultima beta |
| 903 | 2026-12-16 | [d52c30de](https://github.com/xeenz99/MyCinema/commit/d52c30dec8f931e438ef2b74adb790db28318396) | Registra le attese esplicite al punto 17 e conserva le prove di aggiornamento al punto 18 |
| 904 | 2026-12-16 | [cd046d7f](https://github.com/xeenz99/MyCinema/commit/cd046d7f68414243c341487b6dba9fc88ebb0f5f) | Registra la pubblicazione della beta.11 e gli esiti delle quattro prove di aggiornamento |
| 905 | 2026-12-16 | [638e5f08](https://github.com/xeenz99/MyCinema/commit/638e5f08aba5811ef701fc57858f2d667a21128a) | Dai precedenza alle regole minime e richiedi il via libera per la stabile 1.8.0 |
| 906 | 2026-12-16 | [cf9d7688](https://github.com/xeenz99/MyCinema/commit/cf9d7688f5c01761d1b4326f3cfbc654d5b2fce2) | Definisci il riquadro e la notifica ntfy per le nuove beta da provare |
| 907 | 2026-12-16 | [139a1f80](https://github.com/xeenz99/MyCinema/commit/139a1f805216ed0623a7de4a6ca31f6d14c1cd03) | Conserva i risultati come allegati di Actions senza riscrivere il ramo storico |
| 908 | 2026-12-16 | [6f40cf72](https://github.com/xeenz99/MyCinema/commit/6f40cf7257ce6c4b6a141de37149358593e21c68) | Verifica il riavvio reale della versione precedente quando la candidata manca sul runner |
| 909 | 2026-12-16 | [0341a7e4](https://github.com/xeenz99/MyCinema/commit/0341a7e4245dda51b35fabbe2148b634d16524f3) | Prepara l’avviso ntfy ad alta priorità solo per le beta da provare |

## Aggiornamenti del registro

La voce dell’ultimo commit è identificata dall’oggetto e dai file perché Git assegna l’impronta solo dopo aver salvato il contenuto. Al successivo aggiornamento aggiungere il collegamento al commit e registrare la nuova voce.

- [895f8de](https://github.com/xeenz99/MyCinema/commit/895f8de22d62c37b840bbe382fa6c93df45deda0) **Crea il registro per Claude con la cronologia del ramo, dei workflow e delle beta** — Aggiunge questo documento per rendere verificabili i cambiamenti dalla 1.7.8 e distinguere i rilasci dalle sole attività di sviluppo.

- [0009a468](https://github.com/xeenz99/MyCinema/commit/0009a4682012a978aa95aca556a435c59162dd86) **Ricontrolla la chiusura della Raccolta senza conservare il primo timeout** — In MyCinema.py un primo ritardo impediva anche la successiva uscita a lavori conclusi. Le tre prove di prove/prove_ciclo_vita.py verificano il secondo tentativo, il blocco se il lavoro è ancora attivo e il blocco se il salvataggio fallisce.
- [428b96ed](https://github.com/xeenz99/MyCinema/commit/428b96ed61c9fbb59a356e31441bb669e4f61bf1) **Proteggi i file parziali di altre app e conferma le copie Android prima di registrarle** — In core/sincronizza.py ogni tentativo usa un nome temporaneo unico. Le prove in prove/prove_ripresa_android.py simulano disconnessione, ripresa, copia incompleta e mancata conferma, senza collegarsi a dispositivi.
- [1880a39f](https://github.com/xeenz99/MyCinema/commit/1880a39f79d90f7e695c1d44c0d06f2264314344) **Esegui il backup prima della pubblicazione senza cambiare preferenze o ruotare le copie** — In core/backup.py la modalità per la pubblicazione verifica la copia su un altro volume senza scrivere le impostazioni. Prova di regressione in prove/prove_backup.py.
- [1c042530](https://github.com/xeenz99/MyCinema/commit/1c04253071bbf061c667da0e730e28989555c32e) **Prepara la beta.12 per collaudare la protezione dei trasferimenti sul telefono** — Numero di versione e note in italiano con prove pratiche per PC, telefono e TV. Backup pre-beta verificato prima del tag. Pubblicazione subordinata al collaudo del commit.
- [bfe53aac](https://github.com/xeenz99/MyCinema/commit/bfe53aac144a6f30b177c4812e140d18628ee79b) **Ordina beta, RC e stabile anche nelle quattro componenti di Windows** — In core/aggiornamenti.py il confronto numerico include RC e beta a due cifre e mantiene il backup per entrambe. In core/notifiche_tel.py il titolo distingue le RC. Prove di confronto e aggiornamento in prove/prove_versioni.py.
- [44851740](https://github.com/xeenz99/MyCinema/commit/448517400a7dc0f094671eefb49ed8f8147dd2d1) **Blocca le RC prima dell’installazione della beta.12 e applica i nuovi formati dei tag** — installer.yml accetta le RC e include l’ultima versione di prova tra le partenze. pubblica-beta.yml controlla l’uscita e la verifica d’installazione della beta.12, limita la 1.8.0 a rc.1–9 e richiede due cifre per le beta della 1.9.0. Nessun tag esistente viene modificato.
- [fb6857db](https://github.com/xeenz99/MyCinema/commit/fb6857dbe7ab058ae6e53808d6f94c369ef82b65) **Documenta la beta.12 di passaggio e la numerazione delle RC e delle beta 1.9.0** — Regole, procedura, roadmap e note chiariscono il passaggio obbligatorio dalla beta.12, la verifica sul PC e il limite rc.9. La migrazione da DeviceDesk resta fino alla 1.9.0.
- [07c3db34](https://github.com/xeenz99/MyCinema/commit/07c3db34fe0dbaf33610ab477ab7962185c096d2) **Sospendi il tag della beta.12 fino alle tre verifiche del player e delle locandine** — Priorità e criteri di verifica in ROADMAP.md, docs/ISTRUZIONI_AUTONOME.md e docs/STATO_LAVORI.md. Nessun workflow modificato per questo blocco.
- [1e41cbde](https://github.com/xeenz99/MyCinema/commit/1e41cbde53c76837235e0b7a60414b1436fde9e6) **Allinea riduzione e chiusura del player e riserva lo spazio per il titolo** — Prima correzione prioritaria. ui_web/app.css e app.js risolvono lo scarto di 4 px fra i comandi e il titolo coperto. prove/verifica_grafica.py verifica mouse e tocco in Chrome. Schermate in docs/verifiche-beta12.
- [e9eaee1e](https://github.com/xeenz99/MyCinema/commit/e9eaee1e32fae059133f04efa97c60d35aefcc1c) **Distingui gli episodi mancanti da quelli disponibili da vedere e separa il badge dalla locandina** — Seconda correzione prioritaria. core/media.py e core/ui_web.py deduplicano e separano gli episodi assenti da quelli disponibili. ui_web/app.js e app.css evitano la sovrapposizione sul telefono. Prove numeriche e grafiche su Dexter con 96 episodi, 84 mancanti e 12 sul PC.
- [d1489c76](https://github.com/xeenz99/MyCinema/commit/d1489c760aee163bdd4e07cadf1a5b17c4c7ae11) **Separa stato di visione e disponibilità e conserva lo storico delle locandine** — Terza correzione prioritaria. core/archivio.py, media.py e ui_web.py mantengono lo storico senza dedurre il completamento da un totale sconosciuto. app.js e app.css separano visione e disponibilità. Verifica automatica di sei schede a quattro dimensioni e schermate in docs/verifiche-beta12. Sakamoto Days è simulato perché lo screenshot originale non era allegato.
- [d23624a2](https://github.com/xeenz99/MyCinema/commit/d23624a26152e5f4d231cd2b1274f0fad47e0671) **Aggiorna le note e le prove documentate della beta.12 prima del collaudo finale** — core/versione.py identifica la versione di passaggio. NOVITA.md e docs/STATO_LAVORI.md includono le verifiche di player, contatori e storico. Nessuna modifica ai workflow in questo blocco.
- [619cd384](https://github.com/xeenz99/MyCinema/commit/619cd384bd3fa2216e6869777d2018b66950b90b) **Indica sempre quanto manca alla prossima beta o RC** — AGENTS.md richiede in ogni aggiornamento una stima comprensiva di prove e pubblicazione, con i motivi di eventuali slittamenti. Il tag della beta.12 resta sul codice sottoposto a collaudo.
- [5a8660a3](https://github.com/xeenz99/MyCinema/commit/5a8660a392c7e34e1bf697aca05fde3dc6704127) **Registra collaudo su Actions e ordine operativo** — Regole su modelli, continuità, aggiornamenti e prove. La beta.12 ha precedenza sul Blocco 24 e sull’audit.
- [4d3df1f9](https://github.com/xeenz99/MyCinema/commit/4d3df1f9fd0600712b718b6f4926eea58fe5c972) **Attendi il contenuto prima di misurare la grafica mobile** — L’iframe si avvia appena disponibile il DOM e misura il contenuto effettivo. Il runner segnala la mancata risposta senza ridurre i controlli grafici. La revisione della candidata forza il collaudo completo esistente.
- [77389773](https://github.com/xeenz99/MyCinema/commit/7738977346c8155e8664b2827766a41d1aadb9a8) **Usa icone di visione leggibili nel riepilogo delle serie** — Il collaudo ha superato le misure della Home e ha rilevato icone sotto 12 px. Le icone condividono ora la misura di 13 px. AGENTS.md registra l’attesa bloccante di Actions.
- [bbcac409](https://github.com/xeenz99/MyCinema/commit/bbcac409023351108ad7ece37dc2478772cb4c6b) **Amplia il pulsante delle stagioni sulle locandine** — La verifica mirata in Edge locale ha misurato un pulsante ridotto durante l’animazione. Il bersaglio nominale da 44 × 36 px supera i minimi a 390 e 412 px, anche in Generi.
- [7e1c3a89](https://github.com/xeenz99/MyCinema/commit/7e1c3a89a9085082021c9aeb2e28dcd46d456d70) **Raggruppa le correzioni e limita le prove locali a quelle pertinenti** — Registra il riuso delle verifiche pertinenti, i push raggruppati e l’obbligo del collaudo completo per la candidata.
- [6dba99a6](https://github.com/xeenz99/MyCinema/commit/6dba99a66a2274fff1a13310eaf6ccab70c6397a) **Consolida le direttive attive e archivia quelle precedenti** — Regole attive in un solo documento. I vecchi piani e le istruzioni sono conservati come storico. Changelog della candidata e ordine dopo beta.12 aggiornati. Nessun workflow modificato.
- [7168c789](https://github.com/xeenz99/MyCinema/commit/7168c7897755a0f39e34e5c58d6f78c24b1b4e9a) **Registra la pubblicazione verificata della beta.12** — Documenta i sette controlli verdi di bbcac40, installer e APK disponibili, backup verificato e notifica accettata. Il lavoro si ferma prima del Blocco 24.
- [0ed1b77b](https://github.com/xeenz99/MyCinema/commit/0ed1b77b4f0ed2436a84ebfd55ca924b21d5e1ab) **Completa il changelog e lo stato dopo la beta.12** — Completa le evidenze del rilascio, distingue le verifiche locali da GitHub e registra la sospensione prima del Blocco 24.
- [60c3fbcb](https://github.com/xeenz99/MyCinema/commit/60c3fbcbfbfa90fceea5541732b523abe71d7332) **Adotta il regolamento definitivo di MyCinema** — Consolida le direttive attive in AGENTS.md, archivia quelle precedenti e registra la ripresa del Blocco 24 dalla beta.12 pubblicata.
- [c5512e39](https://github.com/xeenz99/MyCinema/commit/c5512e393d5cbe326cbe41a04f0c51eb50625a24) **Integra la base italiana e inglese del Blocco 24** — Recupera i cataloghi e le traduzioni del ramo dedicato, conserva la logica della beta.12 e usa il percorso web già incluso nei pacchetti Windows. Sette prove locali passate. Installer bilingue da collaudare.
- [f065f75d](https://github.com/xeenz99/MyCinema/commit/f065f75da81fe0a87e1540e0b48acd06fced3f2b) **Autorizza esclusivamente il tag beta.13 nel workflow esistente** — Aggiunge 1.8.0-beta.13 alle eccezioni ammesse per la 1.8.0. Restano invariati i controlli di commit, Issue, note, pacchetti e RC.
- [028fb624](https://github.com/xeenz99/MyCinema/commit/028fb624c620b5f35479d84df8a562f9bfa8a819) **Integra la localizzazione web e Android del Blocco 24** — Integra selezione persistente, pagine e testi bilingui, service worker, notifiche e dialoghi nativi. Risolve i conflitti preservando player, sicurezza web, storico e attività della beta.12.
- [9363f8b7](https://github.com/xeenz99/MyCinema/commit/9363f8b75f545939b24f5b22ddf5f6829b0152c5) **Memorizza i controlli GitHub e rispetta la sospensione richiesta** — Cache per endpoint, intervallo minimo e sospensione condivisa da update e novità. Prove simulate di concorrenza, conservazione della risposta, header e traduzioni.
- [a469607d](https://github.com/xeenz99/MyCinema/commit/a469607d0acfd4e1c8dd1da5659aa569ef2dd673) **Prepara la beta.13 per il collaudo completo** — Registra verifiche locali e note di prova per la beta.13. La pubblicazione resta vincolata al collaudo completo.
- [e7f77581](https://github.com/xeenz99/MyCinema/commit/e7f775814c400601d1c154e1eb03647c3980fdaf) **Aggiorna le prove della cache e dei messaggi bilingui dell’installer** — Il primo collaudo ha rilevato due prove legate agli assunti precedenti. Simula la scadenza della cache e verifica il riferimento al messaggio dell’installer e le traduzioni IT/EN.
- [0721d423](https://github.com/xeenz99/MyCinema/commit/0721d42359984f39a95da57e7fedf1a238764ade) **Sfuma lo sfondo delle schede in base all’altezza della testata** — Stessa regola per PC e mobile. Copertina e velo seguono la testata e sfumano al bordo. Edge locale verifica 18 combinazioni di tipo, larghezza e lingua, con descrizioni lunghe e molte stagioni.
- [39f8b47d](https://github.com/xeenz99/MyCinema/commit/39f8b47dd51d0cf3d9ebe537084d091aba5aa7e5) **Identifica la candidata con la correzione grafica per il collaudo completo** — Aggiorna la descrizione della beta.13 con l’ultima correzione. Il workflow esistente vede la modifica della candidata ed esegue anche installer, APK e prove di rollback.
- [a4a2cb6a](https://github.com/xeenz99/MyCinema/commit/a4a2cb6af0e0a82a4bf7ffc1bdeecc530be1bf86) **Esegui la prova Generi dopo aver caricato la lingua** — L’etichetta accessibile ora viene verificata con il catalogo attivo, senza cambiare requisiti del test. Passano la prova browser dei generi e 58 misure locali.
- [5e95fdd3](https://github.com/xeenz99/MyCinema/commit/5e95fdd37852e1605d25bc94b392df9a3173f6b3) **Registra il passaggio di consegne tra agenti** — Aggiunge una consegna sintetica aggiornata e inviata dopo i passaggi significativi. Stato corrente, prove, problemi, riferimenti e prossimo passo sono in un solo riquadro.
- [e487530b](https://github.com/xeenz99/MyCinema/commit/e487530b113c522fca4e3932a51d03f3440f2c2d) **Prepara i profili simulati prima di renderli visibili ai test** — Evita la corsa sulla cartella temporanea. Mantiene i controlli di isolamento dei profili e rilancia la suite della candidata.
- [bfd10558](https://github.com/xeenz99/MyCinema/commit/bfd105581aa8f9bca49cb128bdbddbbb2f32c21c) **Aggiorna la consegna con il nuovo collaudo della beta.13** — Registra il commit e487530, l’esito delle undici prove locali e il collegamento al collaudo completo.
- [b01c128b](https://github.com/xeenz99/MyCinema/commit/b01c128b3c6c5905ddaf830eeba5c5d83550b2d3) **Attendi una porta DevTools leggibile prima del collaudo Edge** — Gestisce file bloccato o non ancora completo all’avvio di Edge entro il timeout esistente. Verifica DOM eseguita in Edge locale senza cambiare le asserzioni.
- **Aggiorna la consegna dopo la correzione dell’avvio Edge** — Collega la suite di b01c128 e indica la verifica locale superata sulle Impostazioni.

- [12f68c1b](https://github.com/xeenz99/MyCinema/commit/12f68c1b3f1fe61bc96f53d00536d8f901a70091) **Integrazione della consegna.** [5385d84](https://github.com/xeenz99/MyCinema/commit/5385d84) collega il collaudo di b01c128. L’unione [12f68c1](https://github.com/xeenz99/MyCinema/commit/12f68c1) preserva la pianificazione di AI Doctor di 2ddfeae senza riscrivere il ramo.
- **Registra la beta.13 pubblicata e archivia la pianificazione precedente** — Verifica suite e pubblicazione di b01c128, download HTTP 200 per installer e APK. Conserva pianificazione e note storiche, aggiorna la consegna per il nuovo audit.

## Ripresa beta.14 · 17 dicembre

- 34b69ff integra il ramo player fino a 8504182, verificato con #1079. Le modifiche sperimentali di #1073 restano sul ramo dedicato.
- a5c50d0 preserva la posizione Jellyfin e preferisce l’episodio con la visione più recente.
- 3ca6ab2 propaga la lingua tra client aperti e rinvia gli aggiornamenti durante player o modali. Verifiche locali Node ed Edge.
- La preparazione della candidata registra note, limiti e prove manuali. Nessun cambiamento ai workflow in questo passaggio.
- af6b9f5 prepara note e versione candidata. 6c2a4fa normalizza il fine file CSS dopo l’integrazione. Collaudo completo #1080 avviato su 6c2a4fa.

- 397ea5a registra #1080 e il backup verificato. Il controllo separato Jellyfin segnala una discordanza sul testo dell’indirizzo IP, corretta con chiave dedicata IT/EN e riprovata in locale.
- [123a5d9](https://github.com/xeenz99/MyCinema/commit/123a5d9) registra l’estensione P1 in roadmap.
- [9d98227](https://github.com/xeenz99/MyCinema/commit/9d98227), P1 beta.14: titoli e anni distinti, correzione manuale persistente, anteprima e rinomina con recupero, continuità dell’identità locale e degli stati Jellyfin, blocco delle cancellazioni concorrenti. Prove mirate e grafiche locali con dati simulati. Nuova candidata al collaudo completo, pubblicazione sospesa. Nessuna modifica ai workflow.
- [5c76210](https://github.com/xeenz99/MyCinema/commit/5c76210) aggiorna changelog e consegna, con primo run #1081. [0061f66](https://github.com/xeenz99/MyCinema/commit/0061f66) tiene in primo piano la lista dei percorsi al momento della conferma; schermate verificate di nuovo in 18 configurazioni. Run definitivo [#1082](https://github.com/xeenz99/MyCinema/actions/runs/49953348336) e verifica Jellyfin [#501](https://github.com/xeenz99/MyCinema/actions/runs/49953348153). Nessuna pubblicazione.
- [d0ec114](https://github.com/xeenz99/MyCinema/commit/d0ec114) registra l’avvio di #1082. [8164a50](https://github.com/xeenz99/MyCinema/commit/8164a50) corregge il rifiuto della radice Windows abbreviata e l’isolamento delle prove della pulizia, mantenendo il confinamento e il rifiuto delle giunzioni. Ripete il controllo della firma dopo la lettura del progresso, prima di spostare. In locale 124 prove passate. Suite completa [#1083](https://github.com/xeenz99/MyCinema/actions/runs/49954600626) e verifica Jellyfin [#502](https://github.com/xeenz99/MyCinema/actions/runs/49954600805).
- [cdfde1a](https://github.com/xeenz99/MyCinema/commit/cdfde1a) registra #1083 e la correzione Windows. [c3d1c99](https://github.com/xeenz99/MyCinema/commit/c3d1c99) conserva il comportamento della cache dei non visti senza tentare di iterare un risultato assente. Sincronizzazione 14/14, regressioni mirate 21/21 e quattro prove Windows pertinenti passate in locale. [e8a783b](https://github.com/xeenz99/MyCinema/commit/e8a783b) integra la voce di roadmap 18fc650 senza sovrascrivere il lavoro remoto. [#1084](https://github.com/xeenz99/MyCinema/actions/runs/49955841474) sul commit candidato, con audit dati e ciclo di vita Jellyfin separati.
- [51550ee](https://github.com/xeenz99/MyCinema/commit/51550ee) registra #1084. [929c1da](https://github.com/xeenz99/MyCinema/commit/929c1da) separa l’API TVmaze reale dalla chiave fittizia della prova di migrazione e recupera stagione/episodio quando Jellyfin non li ha ancora restituiti. Confronta i percorsi Windows brevi ed estesi prima di associare il progresso e di escludere un contenuto dalla pulizia. Suite definitiva [#1085](https://github.com/xeenz99/MyCinema/actions/runs/49957267318), ciclo di vita [#504](https://github.com/xeenz99/MyCinema/actions/runs/49957267256) e audit [#140](https://github.com/xeenz99/MyCinema/actions/runs/49957267321). Nessuna pubblicazione.
- [dc3b782](https://github.com/xeenz99/MyCinema/commit/dc3b782) documenta la correzione Jellyfin. [#1085](https://github.com/xeenz99/MyCinema/actions/runs/49957267318) concluso con 12/12 job verdi, incluso passaggio legacy 1.7.3. Verificati artefatti Windows e Android; [#504](https://github.com/xeenz99/MyCinema/actions/runs/49957267256) e [#140](https://github.com/xeenz99/MyCinema/actions/runs/49957267321) verdi sullo stesso SHA 929c1da. Nessuna Issue aperta al controllo. Beta.14 pronta per la richiesta di autorizzazione, gate invariato e tag assente.
- [78430ed](https://github.com/xeenz99/MyCinema/commit/78430ed) registra il collaudo verde precedente. Dopo il via libera, [b1c8889](https://github.com/xeenz99/MyCinema/commit/b1c8889) aggiunge solo 1.8.0-beta.14 tra le versioni ammesse, aggiorna il relativo messaggio e colloca nelle note correnti la procedura di ripristino. Sei casi del controllo verificati in Node, comprese beta.15 rifiutata, collaudo rosso, Issue grave e condizione RC invariata. Backup di 46 file ricontrollato su un volume distinto. [Suite #1086](https://github.com/xeenz99/MyCinema/actions/runs/49958586187) prima del tag.
- [18d62ee](https://github.com/xeenz99/MyCinema/commit/18d62ee) annota il via libera e il collaudo finale. [Suite #1086](https://github.com/xeenz99/MyCinema/actions/runs/49958586187) 12/12 e diagnostica #81 verde. Tag v1.8.0-beta.14 su b1c8889, [pubblicazione #4](https://github.com/xeenz99/MyCinema/actions/runs/49959686138) verde. [Pre-release](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.14) verificata, installer e APK scaricati via HTTPS con SHA-256 coincidente. Nessuna promozione a stabile.
- [15492ae](https://github.com/xeenz99/MyCinema/commit/15492ae) registra la regressione P1. [6151ca2](https://github.com/xeenz99/MyCinema/commit/6151ca2) riconcilia gli episodi per ID TMDB, conserva copie e alias, preserva cronologia e selezione del percorso Jellyfin, protegge le cartelle dalla pulizia automatica. Locale: 68 test mirati e sei verifiche grafiche. Collaudo completo GitHub da controllare alla ripresa. Nessun cambio al workflow e nessuna pubblicazione della beta.15.

## Passaggio di consegne · audit 1.8.0

- [3251571](https://github.com/xeenz99/MyCinema/commit/3251571) registra l’autorizzazione ai caricamenti ordinari. [bcbe495](https://github.com/xeenz99/MyCinema/commit/bcbe495) completa l’audit UI, accessibilità e distribuzione, con 30 prove leggere locali e controllo del run #1091. Integrati in [4e47939](https://github.com/xeenz99/MyCinema/commit/4e47939).
- Nuova [proposta di roadmap](../ROADMAP.md) sottoposta all’utente. Il codice della candidata 144dc8b e le regole del workflow non sono stati modificati dall’audit. Beta.15 sospesa. Nessuna revisione attribuita a Claude, che resta differita al 21/12.

- [1c152c9](https://github.com/xeenz99/MyCinema/commit/1c152c9) consegna la roadmap e archivia la precedente. [b8d0f00](https://github.com/xeenz99/MyCinema/commit/b8d0f00) registra approvazione e anticipi P3/P4. [0352337](https://github.com/xeenz99/MyCinema/commit/0352337) protegge lo storico Jellyfin e isola la cache. Sei prove locali simulate verdi e [#1092](https://github.com/xeenz99/MyCinema/actions/runs/50033912043), [#507](https://github.com/xeenz99/MyCinema/actions/runs/50033912761) in corso. Baseline P3 tratta dagli esiti GitHub esistenti, con piano di isolamento dell’esecutore locale.

- [11fbfc0](https://github.com/xeenz99/MyCinema/commit/11fbfc0) salva la baseline P3. [ee0a7f4](https://github.com/xeenz99/MyCinema/commit/ee0a7f4) registra l’ordine errato dei messaggi player e il dato SQLite obsoleto riprodotti con fixture. Sul commit applicativo 0352337 sono verdi #1092, #507 e #143. La suite #1092 era mirata. Windows è passato, APK e installer non erano previsti.

- [cc82db6](https://github.com/xeenz99/MyCinema/commit/cc82db6) chiude il collaudo Jellyfin del primo P1. [5f8db1b](https://github.com/xeenz99/MyCinema/commit/5f8db1b) mette in ordine gli eventi del player e rende attendibile la chiusura entro un limite condiviso. 121 prove locali verdi con copertura di seek, convergenza della coda, retry finale e arresto. [#1093](https://github.com/xeenz99/MyCinema/actions/runs/50041809437) da verificare. Pulizia straordinaria verificata su GitHub e SHA dei 12 rami integrati salvati nel registro Git locale.

- [bc83a89](https://github.com/xeenz99/MyCinema/commit/bc83a89) riallinea SQLite alla connessione attiva. [a82c8a2](https://github.com/xeenz99/MyCinema/commit/a82c8a2) sostituisce la vecchia asserzione sull’identità dell’oggetto con la verifica di lettura e scrittura del riferimento conservato dopo il ripristino. #1095, #509 e #145 verdi.
- [bee09f4](https://github.com/xeenz99/MyCinema/commit/bee09f4) aggiunge solo 1.8.0-beta.15 al gate dopo autorizzazione, aggiorna NOVITA.md e avvia [#1096](https://github.com/xeenz99/MyCinema/actions/runs/50043565802). Sette casi simulati del gate verificati. La precedente candidata 144dc8b rimane sul ramo archivio/beta.15-pre-traguardo-a. Rilascio da predisporre per il 18/12, subordinato alle verifiche.
- [c744756](https://github.com/xeenz99/MyCinema/commit/c744756) registra la candidata definitiva. [#1096](https://github.com/xeenz99/MyCinema/actions/runs/50043565802) concluso con 12/12 job verdi più [diagnostica #82](https://github.com/xeenz99/MyCinema/actions/runs/50043565653) verde, entrambi su bee09f4. Installer e APK scaricati e verificati. Link, SHA-256 e condizioni per il 18/12 nello [stato dei lavori](STATO_LAVORI.md).
- [2f21c63](https://github.com/xeenz99/MyCinema/commit/2f21c63) aggiunge sul ramo separato la prova locale di backup e ripristino degli alias TMDB con progressi Jellyfin pendenti. Prova superata con dati sintetici e separazione dei volumi simulata. Nessun effetto sulla candidata. Nessuna pubblicazione della beta.15 e nessun accesso alla libreria domestica.
- [bfb7376](https://github.com/xeenz99/MyCinema/commit/bfb7376) registra i pacchetti collaudati. Il 17/12, dopo il via libera all’anticipo e un backup domestico verificato su volume distinto, il [workflow di rilascio](https://github.com/xeenz99/MyCinema/actions/runs/50046836073) ha pubblicato la [beta.15](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.15) su bee09f4. Download pubblici verificati con SHA-256. Jellyfin consultato in sola lettura, con collaudo dei dispositivi affidato all’utente dopo l’installazione.
- [1d3c328](https://github.com/xeenz99/MyCinema/commit/1d3c328) registra il rilascio e riapre il P3. Sul ramo separato, [55602fa](https://github.com/xeenz99/MyCinema/commit/55602fa) aggiunge l’esecutore isolato e le prove di terminazione, [97dfbe9](https://github.com/xeenz99/MyCinema/commit/97dfbe9) documenta la baseline, [5678acc](https://github.com/xeenz99/MyCinema/commit/5678acc) qualifica la prova SQLite autonoma e [325d80f](https://github.com/xeenz99/MyCinema/commit/325d80f) registra la parità locale di 65 casi. Candidata e workflow invariati.
- [5ebc132](https://github.com/xeenz99/MyCinema/commit/5ebc132) registra la consegna P3. Sul ramo dedicato [5c3bb0b](https://github.com/xeenz99/MyCinema/commit/5c3bb0b) aggiunge confronto seriale/parallelo automatico e raccolta di misure comparabili. [405b3a4](https://github.com/xeenz99/MyCinema/commit/405b3a4) documenta il protocollo VM. Avviata una [verifica in Windows](https://github.com/xeenz99/MyCinema/actions/runs/50052378627) con il workflow esistente. Nessun accesso al PC domestico per prove pesanti o operazioni su MyCinema e Jellyfin durante la visione.
- [53803fe](https://github.com/xeenz99/MyCinema/commit/53803fe) salva la consegna con la CI in corso. [6ea3cf0](https://github.com/xeenz99/MyCinema/commit/6ea3cf0) registra sette job verdi, 560 unitari e la parità dei 65 casi P3 sul runner Windows. Il campione singolo mantiene aperta la valutazione sui tempi. Nessuna modifica ai workflow o alla beta.15.

## Coda di riesame · beta.16

- [e0bee6c](https://github.com/xeenz99/MyCinema/commit/e0bee6c) preparazione beta.16, note e sola aggiunta autorizzata alla lista del gate. [12 job verdi](https://github.com/xeenz99/MyCinema/actions/runs/50097682762) e tre workflow aggiuntivi verdi. [Pubblicazione](https://github.com/xeenz99/MyCinema/actions/runs/50099691625) e [release](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.16) con download pubblici verificati.
- Riesame tecnico Codex eseguito. Al cambio agente rivedere 5431a0b..0196981 (chiusura scheda e test), 4ca6169..add7659 (ripresa per identità) e 4ca6169..c094f10 (verifica profilo). Focus su timeout, profilo/token, scritture concorrenti e titoli di coda; prove su Safari e TV ancora aperte nello stato dei lavori.

- Beta.17 pubblicata sul commit `dc2739c`: il gate ammette il solo nuovo tag autorizzato; controlli invariati. [Suite 12/12](https://github.com/xeenz99/MyCinema/actions/runs/50176471739), [gate](https://github.com/xeenz99/MyCinema/actions/runs/50177860372), backup su altro volume e SHA-256 dei download verificati.

- Beta.18: commit `034fb85`, gate ammette il solo tag autorizzato; [CI 12/12](https://github.com/xeenz99/MyCinema/actions/runs/50267194837), [gate](https://github.com/xeenz99/MyCinema/actions/runs/50268345282), backup e download verificati.


### Beta.19 — 18/12/2026

- Candidata 1fd8ce8, CI integrale 50311023617 e gate 50312368275 verdi; backup su volume distinto, firma APK e download verificati.
- Stabilizzazione: 86ebcab, 43e53cb, 651e7f4, 5d6ded0, f850564, 8ec33ad, da41500, cd61283, 25c5d39, 7ba6556, 4ea1e66, 51e9586, a313d95, 1fd8ce8. Gate: unica aggiunta beta.19 in 51e9586. Regole quota: 25c5d39.
- Esiti, limitazioni e prossimi passi in ROADMAP.md e STATO_LAVORI.md. Revisione indipendente futura; collaudo fisico Safari ancora da confermare.
