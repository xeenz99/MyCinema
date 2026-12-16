# Collaudo sperimentale parallelo

Base: 12f68c1b3f1fe61bc96f53d00536d8f901a70091. Ramo isolato, nessuna modifica al prodotto o ai workflow di pubblicazione.

## Intervento

- La selezione delle prove è centralizzata nel job piano; i criteri originali sono conservati. Il confronto Git fallito interrompe la selezione.
- Il job windows esegue ancora tutti i controlli unitari, tecnici, generali e sui dati. I job web e giro eseguono in parallelo i controlli grafici originali su runner Windows distinti, con la stessa preparazione dello schermo quando richiesta.
- Ogni gruppo mantiene il controllo degli esiti; un fallimento rende rosso il workflow. Le parti degli artefatti vengono ricomposte in risultati-prove, come in precedenza. Non cambiano i job installer e Android né i vincoli di pubblicazione.

## Misure

Baseline osservata: run 49898176324 (15m24s complessivi, Edge 8m47s, giro 2m, installer 5m44s). Prima misura attesa: durata circa quella del gruppo più lento, più avvio e raccolta artefatti. Non è un risultato misurato; il costo totale dei runner può aumentare. La suite sul ramo sperimentale non costruisce i pacchetti di release per la restrizione preesistente sul ramo hardening.

Confrontare tempi, nomi dei controlli, esiti, screenshot e artefatti; verificare anche un fallimento intenzionale su un ramo di prova prima dell'integrazione. Non integrare mentre Codex lavora sulla beta.13. La suite completa sul ramo hardening dopo integrazione rimane obbligatoria.
