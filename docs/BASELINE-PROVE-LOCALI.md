# Baseline e isolamento delle prove locali · 17 dicembre 2026

## Misura disponibile

Il campione di riferimento è il [collaudo #1091](https://github.com/xeenz99/MyCinema/actions/runs/49968345247) sul commit 144dc8b. Gli orari dei job GitHub forniscono **372 s** dal primo inizio all’ultima conclusione e **1.846 s** cumulativi di esecuzione dei job. Il secondo valore include esecuzioni concorrenti. Nessuno dei due misura le prestazioni del PC domestico.

| Gruppo | Durata | Voci principali |
|---|---:|---|
| Windows | 280 s | Dipendenze 37 s, unitari 39 s, prove generali 158 s |
| Web 390 e 412 px | 270 e 278 s | Edge 222 e 223 s. Dipendenze 35 e 43 s |
| Web schermate e giro | 273 e 169 s | Job separati della suite |
| Installer Windows | 291 s | Compilazione PyInstaller 25 s, Inno Setup 50 s, legacy 1.7.3 108 s |
| Android APK | 80 s | Compilazione 56 s |
| Aggiornamenti affiancati | 59, 60 e 64 s | 1.7.9, 1.7.14 e 1.8.0-beta.14 |

Le misure sono arrotondate dagli orari delle API GitHub. Campione singolo. Per stimare il guadagno locale servono almeno cinque esecuzioni fredde e cinque calde in VM Windows o altra macchina isolata. Eseguire confronti sulla stessa lista di prove, versione Python, dipendenze, fixture e configurazione. Il risparmio indicativo del 50–70% rimane da misurare.

## Confini di isolamento

| Gruppo | Evidenza | Trattamento |
|---|---|---|
| Unitari puri e controlli sorgente | [Storico Jellyfin](../prove/prove_storico_jellyfin.py) usa risposta e profilo simulati. [Accessibilità](../prove/prove_accessibilita_web.py) legge sorgenti. | Candidati alla modalità rapida. Verificare import ed effetti prima di ampliare l’elenco. |
| Fixture in processo | [Profili](../prove/prove_profili.py) e diversi altri test usano directory temporanee e modificano stato Python. | Eseguire i moduli che condividono globali in processi distinti. Verificare parità con la suite aggregata prima di dichiarare equivalenza, perché i test oggi condividono lo stesso interprete in CI. |
| Server e browser di prova | [Sincronia](../prove/prove_sincronia.py) apre un server su porta loopback assegnata dal sistema. [Foto web](../prove/foto_web.py) crea cache e profili browser temporanei, usa porte DevTools e cattura schermate. | Una directory, una coppia di porte e un profilo browser per worker. Fino alla verifica di parità, un solo gruppo browser alla volta. Impedire connessioni e scritture verso i servizi domestici con fixture e isolamento di rete. |
| Prove Windows di sistema | [Prove generali](../prove/prove_windows.py) include Jellyfin, installer e funzioni di sistema. [Workflow installer](../.github/workflows/installer.yml) usa programmi compilati e installazioni precedenti. | Eseguire i casi con stato di sistema su runner usa e getta o VM con snapshot. Un semplice TEMP separato non isola servizi, registro Windows o installazioni. |

## Criteri del primo esecutore

1. **Rapida** con un elenco dichiarato di test puri a basso impatto. **Mirata** con gruppi espliciti e relazione fra file modificato e prova. **Completa** in ambiente isolato, con confronto della copertura attesa e delle condizioni di skip con la suite di riferimento.
2. Una radice temporanea per processo con directory dati, cache e log separate. Ogni processo dichiara le fixture, l’uso della rete e le risorse esclusive. Nella prima versione usare un worker per i gruppi non ancora qualificati. Aggiungere parallelismo solo dopo confronto seriale, senza interferire con visione, gioco o transcodifica.
3. Per ogni prova registrare durata, esito, motivo di skip, codice di uscita e log. Un timeout o controllo obbligatorio mancante fa fallire l’esecuzione. Verificare terminazione del processo e dei figli in una sonda isolata, propagazione di errore volontario, fixture indipendenti e confrontabilità dei report.
4. Prima di introdurre riutilizzo di preparazione o cache, verificare invalidazione per commit, dipendenze e fixture. Il risultato di una vecchia prova non sostituisce la sua esecuzione. Workflow di rilascio invariati.

**Stato.** Misura CI e inventario di isolamento completati. Restano misure locali in VM, prima implementazione dell’esecutore e prova di parità. Nessun benchmark sul PC domestico durante la visione.
