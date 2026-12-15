**Backup che non si blocca più**
- Trovata la vera causa del backup «in corso» per ore (anche con la 1.7.12): la copia dei database (di MyCinema o di Jellyfin) restava in attesa all'infinito se un altro programma li stava usando. Ora aspetta al massimo 30 secondi: se il database è occupato il backup si ferma pulito e riprova più tardi.

**Aggiornamenti più affidabili**
- «Aggiorna ora» (e l'aggiornamento automatico) non si annulla più se un lavoro in sottofondo ci mette qualche istante a fermarsi: MyCinema ricontrolla per 2 minuti e aggiorna appena è tutto fermo. Prima l'aggiornamento si annullava e MyCinema restava aperto «a metà», con i lavori automatici già fermi, finché non lo chiudevi a mano.
- Se al risveglio del PC la rete non è ancora pronta, il controllo degli aggiornamenti riprova dopo 10 minuti invece che dopo 6 ore.
- Il backup automatico non parte più due volte: se ce n'è già uno in corso, aspetta.
- Backup con la barra di avanzamento: in «Cosa sta facendo» (backup automatico) e nel riquadro del lavoro (backup fatto a mano) vedi quanto ha copiato, per esempio «38 MB di 92 MB».

**Lavori automatici più leggeri mentre guardi**
- La pulizia automatica (episodi e film già visti) non cancella più a ogni episodio mentre guardi: aspetta che hai finito (5 minuti senza riproduzioni) e cancella tutto insieme. Così Jellyfin rilegge la libreria una volta sola invece che a ogni episodio, non interrompe di continuo le anteprime e il disco del film resta libero per lo streaming.
- Quando giochi a schermo intero MyCinema si fa da parte: le anteprime di Jellyfin (che usano la scheda video) si fermano del tutto, backup, controllo sigle e aggiornamenti aspettano che hai finito, mentre Raccolta e telefono continuano piano. Lo vedi in «Cosa sta facendo › In attesa».
- Anche mentre giochi la pulizia automatica aspetta e la fa a fine partita, tutta insieme.
- Le copertine vecchie vengono ricompresse solo quando il PC è libero (non mentre guardi o giochi).
