# Stato dei lavori · 16/12/2026

| Campo | Stato |
|---|---|
| Versione corrente e ultima pubblicata | [1.8.0-beta.13](https://github.com/xeenz99/MyCinema/releases/tag/v1.8.0-beta.13), pubblicata alle 23:20 ora italiana. Nessuna RC. |
| Ramo e ultimo commit applicativo | hardening/stabilita-1.7.x · [b01c128](https://github.com/xeenz99/MyCinema/commit/b01c128b3c6c5905ddaf830eeba5c5d83550b2d3). I commit successivi sono documentali. |
| Blocco corrente | Blocco 24, 4 fasi su 4 di consegna completate. Sono documentati i limiti delle superfici classiche. |
| Completato | Localizzazione italiana e inglese delle superfici principali e dell’installer. Correzione del limite GitHub e gestione condivisa della sfumatura nelle schede. |
| Prove | [Suite completa verde](https://github.com/xeenz99/MyCinema/actions/runs/49915585443) su Windows, Edge, installer, APK e aggiornamenti da 1.7.3, 1.7.9, 1.7.14 e beta.12. [Pubblicazione](https://github.com/xeenz99/MyCinema/actions/runs/49919422854) verificata. In locale: cambio lingua e player in Edge, 58 misure responsive e 18 configurazioni di film, serie e anime a 1366, 390 e 412 px. |
| File interessati | core/lingua.py, core/aggiornamenti.py, core/ui_web*.py, ui_web, installer/MyCinema.iss, Android, prove e note. |
| Problemi aperti | Restano da provare telefono e TV fisici. Le schermate classiche di emergenza e le applicazioni esterne possono mostrare testi in italiano. |
| Prossimo passo esatto | Avviare il nuovo audit sul commit della beta.13, partendo da mappa dei componenti, riproduzione dell’avvio in ambiente isolato e inventario delle prove. Valutare AI Doctor Developer Edition durante l’audit. |
| Modello consigliato | Sol High per l’audit. Astra High per la revisione di sicurezza e protezione dati. |

[Storico delle prove, delle correzioni e dei tentativi](archivio/STATO-LAVORI-fino-a-beta13.md).
