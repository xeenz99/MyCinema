# Librerie di terze parti (copie locali)

Queste librerie sono incluse nel programma così come sono: nessuna risorsa viene caricata da CDN o da internet.
Non modificare questi file a mano. Per aggiornarli, sostituiscili con la distribuzione ufficiale e aggiorna questa tabella.

## hls.js

| Voce | Valore |
|---|---|
| Versione | 1.6.13 |
| Origine | pacchetto npm ufficiale `hls.js@1.6.13` (https://registry.npmjs.org/hls.js/-/hls.js-1.6.13.tgz) |
| SHA-1 del pacchetto (`dist.shasum` del registro npm) | `fcf2823f17aaf9127b9011ef135cae5d2520ab75` |
| File preso dal pacchetto | `package/dist/hls.min.js`, senza modifiche |
| SHA-256 di `hls.min.js` | `7c47cd97d7a6e7b98d9623dd8ed9a6d45af4be4085e0c2001cd7175c2b4cfb07` |
| Licenza | Apache-2.0, testo in `LICENSE-hls.js.txt` (copiato da `package/LICENSE`) |

Nota: l'ultima riga di `hls.min.js` contiene un riferimento `sourceMappingURL` a `hls.min.js.map`, che non è incluso.
Viene richiesto solo con gli strumenti per sviluppatori aperti; un 404 su quel file è innocuo.

Una prova (`prove/prove_vendor.py`) ricalcola lo SHA-256 qui sopra, così una modifica accidentale del file viene scoperta.

`tmdb.svg`: TMDB's approved "blue short" logo, unmodified, downloaded by the owner from themoviedb.org/about/logos-attribution on 24 Dec 2026. Its SHA-256 is the one in the original file name. Shown only in the data sources section, smaller than MyCinema's own logo.
