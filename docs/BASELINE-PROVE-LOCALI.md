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

## Campione della beta.15 e primo esecutore

Nel [collaudo #1096](https://github.com/xeenz99/MyCinema/actions/runs/50043565802) della beta.15, 12/12 job sono verdi. Il tempo osservato è **372 s** dal primo inizio all’ultima conclusione e **1.724 s** cumulativi, contro 372 s e 1.846 s del campione #1091. I campioni descrivono i runner GitHub, con carichi e disponibilità variabili.

Sul ramo codex/esecutore-prove-p3, il primo esecutore gestisce quattro gruppi qualificati: sorgenti web, versioni, storico Jellyfin e ripristino. Crea una directory privata per ogni gruppo con profilo, cache, dati e temporanei separati. Avvia un processo per gruppo, con uno o due esecutori contemporanei. In Windows un Job Object termina anche i discendenti. Le prove qualificate bloccano tramite audit hook le connessioni e l’avvio di programmi dalla libreria standard Python. Le directory separate e l’hook sono misure per fixture già esaminate. I controlli che usano servizi, browser reali, ADB o installer richiedono un ambiente di sistema isolato.

```powershell
python -B prove/esegui_locali.py rapida
python -B prove/esegui_locali.py mirata --gruppo storico --gruppo ripristino --lavoratori 2
python -B prove/esegui_locali.py completa --lavoratori 1
python -B prove/esegui_locali.py completa --lavoratori 2
python -B -m unittest -v prove.prove_esecutore_locale
```

La modalità completa esegue tutto il catalogo locale qualificato. Il collaudo di pubblicazione continua a richiedere la suite GitHub completa. Il rapporto JSON e i log dei gruppi rimangono nella directory temporanea indicata dal comando. Controllare durata, codice d’uscita, identificativi dei casi e motivi di skip prima di confrontare le esecuzioni.

Su Windows con Python 3.14.11, **64/64** prove verdi, zero skip, stessi identificativi nel processo aggregato di riferimento e nei processi separati con uno e due esecutori. Un campione leggero ha richiesto 1,3535 s con un esecutore e 0,8411 s con due. I tempi comprendono l’avvio dei processi. Tre regressioni dedicate hanno verificato isolamento, propagazione dell’errore, timeout, terminazione del discendente e validazione degli argomenti. La prova SQLite autonoma è stata esclusa dal catalogo unittest perché il suo ingresso separato produceva zero casi scoperti e l’esecutore ha correttamente segnalato errore.

**Prossimo passo.** In una VM Windows eseguire cinque confronti a freddo e cinque a caldo con lo stesso catalogo e le stesse dipendenze, confrontando i casi prima dei tempi. Quindi qualificare l’ingresso autonomo SQLite e valutare browser e fixture di servizio in VM con limiti di risorse. L’idoneità della suite completa e l’obiettivo prestazionale restano da determinare.

### Qualificazione SQLite

Il commit 5678acc aggiunge la prova SQLite con il suo ingresso autonomo, eseguito come singolo caso. Restano attive tutte le asserzioni di integrità, rollback, concorrenza e ripristino dello script. I due rapporti locali da cinque gruppi coincidono: **65/65** casi, zero skip. Campione singolo **1,7135 s** con un esecutore e **1,0064 s** con due. La modalità mirata SQLite e le tre regressioni dell’esecutore passano. Per la prossima misura in VM usare il catalogo a cinque gruppi, senza mescolare i tempi delle due configurazioni.

## Protocollo VM ripetibile

Il commit 5c3bb0b aggiunge la verifica automatica dei casi eseguiti e saltati dal catalogo seriale e parallelo. La [CI P3](https://github.com/xeenz99/MyCinema/actions/runs/50052378627) usa il workflow già presente e verifica una coppia sul runner Windows. La coppia serve come riscontro di parità e misura esplorativa.

Usare una VM Windows dedicata, con stesso snapshot, risorse, versione Python, dipendenze e checkout pulito. Per ogni campione freddo ripristinare lo snapshot o avviare una VM fresca, eseguire un solo comando e conservare il rapporto fuori dal disco ripristinato. Alternare cinque avvii seriali e cinque paralleli. Per le misure calde lasciare attiva la stessa VM. Il comando esegue un riscaldamento per configurazione e alterna l’ordine dei cinque confronti. Serve lo stesso nome di ambiente per tutti i campioni comparabili.

```powershell
python -B -m prove.misura_prove_locali raccogli --ambiente p3-windows --fase freddo --lavoratori 1
python -B -m prove.misura_prove_locali raccogli --ambiente p3-windows --fase freddo --lavoratori 2
python -B -m prove.misura_prove_locali raccogli --ambiente p3-windows --fase caldo
python -B -m prove.misura_prove_locali confronta @rapporti
```

Per l’ultimo comando, impostare `$rapporti` con i percorsi dei file misura.json raccolti. Il confronto verifica commit, ambiente, Python, dipendenze, casi e skip prima di calcolare le mediane. Il ripristino dello snapshot è un’operazione della VM, esterna allo strumento. Non usare il PC domestico per questo protocollo durante la visione.

Il prossimo gruppo con servizi è prove_sincronia.py, il cui server finto occupa una porta loopback assegnata dal sistema. Il prossimo gruppo browser è foto_web.py, che usa profili temporanei e assegna automaticamente la porta DevTools. Per profilarli in VM mantenere processi separati e verificare accessi solo alle fixture locali, cleanup di server e browser, parità rispettivamente di scenari funzionali e schermate. Tenere il browser su un solo esecutore finché questi esiti non sono documentati.

### Primo riscontro sul runner Windows

[Verifica 50052378627](https://github.com/xeenz99/MyCinema/actions/runs/50052378627) sul codice 5c3bb0b. Sette job verdi, fra cui Windows, Edge a 390 e 412 px, schermate e giro. Installer e APK esclusi dalle condizioni già previste per questo ramo. Il job Windows ha eseguito 560 prove unitarie. Il catalogo P3 ha eseguito 65 casi per configurazione, zero skip e identica impronta di copertura. Il campione ha richiesto 1,3775 s in seriale e 1,4887 s con due esecutori. In questo campione il parallelo ha richiesto l’8,1% di tempo in più. Il campione locale precedente aveva mostrato il segno opposto. Manteniamo il seriale come impostazione predefinita e rimandiamo la decisione prestazionale alle misure ripetute con VM dedicata.
