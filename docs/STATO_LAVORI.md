# Stato dei lavori · 16 dicembre 2026

Il collaudo di d23624a ha superato installer, APK e aggiornamenti. Il controllo finale non ha ricevuto la misura della seconda schermata Home a 390 px. Si ripete la suite completa su GitHub Actions dopo la correzione.

| Priorità | Intervento | Verifica prevista |
|---|---|---|
| P1 | Freccia e X del player | Riduci, riapri e chiudi con mouse e tocco. Confronta misure e posizioni su PC e telefono. |
| P1 | Conteggio degli episodi | Dexter con 84 assenti. Escludi visti, doppioni, episodi futuri e file disponibili. |
| P1 | Stati e storico | Sakamoto Days con disponibilità parziale, completa e assente. Controlla che restino le visioni. |

La prova usa dati sintetici e schermate del browser. Lo screenshot originale di Sakamoto Days non era allegato al messaggio. La fase successiva è il Blocco 24. La pulizia di DeviceDesk resta sospesa.

## Verifiche locali della candidata aggiornata

- `1e41cbd` — Freccia e X da 48 × 48 px, allineate a 8 px di distanza. Provati riduzione, ritorno dal mini-player e chiusura.
- `e9eaee1` — Dexter con 96 episodi, 84 mancanti e 12 presenti non visti. Doppioni, episodi futuri e puntate già viste sono esclusi dal badge.
- `d1489c7` — Sakamoto Days con 9 su 22 e 22 su 22 visti, anche senza file. Senza totale noto non si presume il completamento.

Chrome con Playwright, dati locali simulati e chiamate di rete intercettate. Le prove di geometria verificano che le etichette non si sovrappongano. Le schermate rappresentano il layout del browser, senza collaudo fisico del telefono.

| Dimensioni | Comandi | Locandine |
|---|---|---|
| 1366 × 768 | [Player](verifiche-beta12/barra-pc.png) | [Stati](verifiche-beta12/locandine-pc.png) |
| 390 × 844 | [Player](verifiche-beta12/barra-telefono.png) | [Stati](verifiche-beta12/locandine-telefono.png) |
| 844 × 390 | [Player](verifiche-beta12/barra-orizzontale.png) | [Stati](verifiche-beta12/locandine-orizzontale.png) |
| 320 × 640 | [Player](verifiche-beta12/barra-compatto.png) | [Stati](verifiche-beta12/locandine-compatto.png) |
