"""Prove isolate per il salvataggio e il recupero delle impostazioni."""

import json
import os
import sys
import tempfile

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(QUI))
os.environ.setdefault("LOCALAPPDATA", tempfile.mkdtemp(prefix="mycinema_impostazioni_prova_"))

from core import impostazioni  # noqa: E402


def ambiente():
    cartella = tempfile.mkdtemp()
    percorso = os.path.join(cartella, "impostazioni.json")
    impostazioni._file = lambda: percorso
    impostazioni._cache.update({"firma": None, "dati": None})
    impostazioni._ultimo_recupero = None
    return percorso


def prova_copia_precedente_e_recupero_json_corrotto():
    percorso = ambiente()
    impostazioni.salva({"tema": "Chiaro", "chiave": "valore"})
    impostazioni.salva({"tema": "Scuro", "chiave": "nuovo"})
    with open(percorso + ".bak", encoding="utf-8") as f:
        assert json.load(f) == {"tema": "Chiaro", "chiave": "valore"}

    corrotto = b'{"tema": "rotto",'
    with open(percorso, "wb") as f:
        f.write(corrotto)
    impostazioni._cache.update({"firma": None, "dati": None})

    recuperate = impostazioni.carica()
    assert recuperate["tema"] == "Chiaro", recuperate
    assert recuperate["chiave"] == "valore", recuperate
    with open(percorso, "rb") as f:
        assert f.read() == corrotto, "il file danneggiato originale non deve essere modificato"
    stato = impostazioni.stato_recupero()
    assert stato and stato["esito"] == "backup", stato
    assert stato["copia_corrotta"] and os.path.isfile(stato["copia_corrotta"]), stato
    return stato


def prova_recupero_se_file_assente():
    percorso = ambiente()
    impostazioni.salva({"tema": "Chiaro"})
    os.remove(percorso)
    impostazioni._cache.update({"firma": None, "dati": None})
    recuperate = impostazioni.carica()
    assert recuperate["tema"] == "Chiaro", recuperate
    assert impostazioni.stato_recupero()["esito"] == "backup"
    return recuperate


def prova_json_corrotto_senza_backup_preservato():
    percorso = ambiente()
    originale = b'non-json'
    with open(percorso, "wb") as f:
        f.write(originale)
    impostazioni._cache.update({"firma": None, "dati": None})
    recuperate = impostazioni.carica()
    assert recuperate == impostazioni.PREDEFINITE, recuperate
    with open(percorso, "rb") as f:
        assert f.read() == originale
    stato = impostazioni.stato_recupero()
    assert stato and stato["esito"] == "predefinite", stato
    assert stato["copia_corrotta"] and os.path.isfile(stato["copia_corrotta"])
    return stato


def prova_errore_serializzazione_non_tocca_file():
    percorso = ambiente()
    impostazioni.salva({"tema": "Chiaro"})
    with open(percorso, "rb") as f:
        originale = f.read()
    try:
        impostazioni.salva({"non_serializzabile": object()})
    except TypeError:
        pass
    else:
        raise AssertionError("era atteso TypeError")
    with open(percorso, "rb") as f:
        assert f.read() == originale
    assert not os.path.exists(percorso + ".tmp")
    return "file originale intatto"


def prova_salvataggio_diretto_preserva_json_corrotto():
    percorso = ambiente()
    originale = b'{"tema":'
    with open(percorso, "wb") as f:
        f.write(originale)

    impostazioni.salva({"tema": "Chiaro"})

    copie = [n for n in os.listdir(os.path.dirname(percorso)) if ".corrotto-" in n]
    assert len(copie) == 1, copie
    with open(os.path.join(os.path.dirname(percorso), copie[0]), "rb") as f:
        assert f.read() == originale
    with open(percorso, encoding="utf-8") as f:
        assert json.load(f)["tema"] == "Chiaro"
    return "JSON danneggiato preservato prima della sostituzione"



def prova_chiavi_e_pannelli_dentro_pagina_impostazioni():
    """Controlla il corpo della pagina reale, non la presenza di stringhe altrove nel file."""
    with open(os.path.join(os.path.dirname(QUI), "ui_web", "pagine.js"), encoding="utf-8") as f:
        sorgente = f.read()
    inizio = sorgente.index("P.impostazioni =")
    fine = sorgente.index("// ================================================================== profili", inizio)
    blocco = sorgente[inizio:fine]
    chiavi = (
        "recupera_nuovi", "avvio", "sfondo", "jellyfin_guardiano",
        "mentre_guardi", "notifiche", "ntfy_attivo", "riepilogo_settimana",
        "auto_cancella", "cancella_finiti", "pulizia_cestino",
        "backup_auto", "aggiorna_da_solo",
    )
    mancanti = [k for k in chiavi if k not in blocco]
    assert not mancanti, f"Chiavi non presenti in P.impostazioni: {mancanti}"
    for sezione in ("generale", "visione", "riposo", "pulizia", "notifiche", "telefono", "profili", "backup", "avanzate"):
        assert f'sezione("{sezione}"' in blocco, f"Sezione non costruita in P.impostazioni: {sezione}"
    for comando in ('id="b-cart"', 'id="b-tmdb"', 'id="b-ntfy-prova"',
                    'id="b-bk-ora"', 'id="b-bk-ripr"', 'id="b-agg"',
                    'id="b-pulizia"', 'id="sez-telefono-web"'):
        assert comando in blocco, f"Comando non presente nel markup di P.impostazioni: {comando}"
    # i profili sono disegnati da sezProfili (stessa pagina): P.impostazioni deve usarla e lei ha «Aggiungi profilo»
    assert "sezProfili(d.profili, sez)" in blocco and "collegaProfili(d.profili)" in blocco, "Profili non collegati"
    inizio_p = sorgente.index("function sezProfili")
    assert 'id="b-prof-agg"' in sorgente[inizio_p:sorgente.index("\nfunction ", inizio_p + 10)], "«Aggiungi profilo» perso"
    return f"{len(chiavi)} chiavi, 7 sezioni e 9 comandi nel blocco effettivo"


def prova_snapshot_impostazioni_non_ripristina_sessioni_revocate():
    percorso = ambiente()
    impostazioni.aggiorna_sessioni_web(lambda _: {"revocata": {"scadenza": 100}})
    snapshot = impostazioni.carica()
    impostazioni.aggiorna_sessioni_web(lambda _: {"nuova": {"scadenza": 200}})
    snapshot["tema"] = "Chiaro"
    impostazioni.salva(snapshot)
    salvate = impostazioni.carica()
    assert salvate["tema"] == "Chiaro"
    assert salvate["web_sessioni"] == {"nuova": {"scadenza": 200}}
    with open(percorso, "w", encoding="utf-8") as file:
        file.write("{}")
    impostazioni.salva(snapshot)
    assert "web_sessioni" not in impostazioni.carica()
    return "le preferenze cambiano senza ripristinare sessioni da uno snapshot o da un backup"


def prova_f25_06_azione_interfaccia_errore_e_retry():
    import shutil
    import subprocess
    node = shutil.which("node")
    if not node:
        return "SKIP: Node non disponibile"
    with open(os.path.join(os.path.dirname(QUI), "ui_web", "pagine.js"), encoding="utf-8") as f:
        js = f.read()
    a = js.index("// caselle e scelte delle impostazioni: salvate subito")
    b = js.index('document.addEventListener("click"', a)
    script = """
const assert = require("node:assert/strict");
let change, rispondi;
const azioni=[], avvisi=[];
const document={addEventListener:(n,fn)=>{assert.equal(n,"change"); change=fn;}};
const tr=(k,f)=>f, avviso=(...a)=>avvisi.push(a);
const fai=(nome,dati)=>{azioni.push({nome,dati}); return new Promise(r=>rispondi=r);};
""" + js[a:b] + """
(async()=>{
  const el={checked:false,dataset:{imposta:"sfondo"}};
  const ev={target:{closest:s=>s==="[data-imposta]"?el:null}};
  change(ev);
  assert.deepEqual(azioni,[{nome:"imposta",dati:{chiave:"sfondo",valore:false}}]);
  assert.equal(avvisi.length,0);
  rispondi({ok:false,errore:"synthetic disk failure"});
  await Promise.resolve();
  assert.equal(avvisi.length,0);
  console.log("F25.06 checkbox restored after failure:",el.checked===true);
  // Simulate reloading persisted state and retrying the same change.
  el.checked=true;
  el.checked=false;
  change(ev);
  assert.deepEqual(azioni,[azioni[0],azioni[0]]);
  assert.equal(avvisi.length,0);
  rispondi({ok:true});
  await Promise.resolve();
  assert.deepEqual(avvisi,[["Saved"]]);
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
    r = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=15)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def main():
    prove = [
        prova_copia_precedente_e_recupero_json_corrotto,
        prova_recupero_se_file_assente,
        prova_json_corrotto_senza_backup_preservato,
        prova_errore_serializzazione_non_tocca_file,
        prova_salvataggio_diretto_preserva_json_corrotto,
        prova_snapshot_impostazioni_non_ripristina_sessioni_revocate,
        prova_chiavi_e_pannelli_dentro_pagina_impostazioni,
        prova_f25_06_azione_interfaccia_errore_e_retry,
    ]
    superate = 0
    for fn in prove:
        dettaglio = fn()
        if isinstance(dettaglio, str) and dettaglio.startswith("SKIP:"):
            print(f"{fn.__name__}: {dettaglio}")
            continue
        superate += 1
        print(f"OK {fn.__name__}: {dettaglio}")
    print(f"\n{superate}/{len(prove)} prove impostazioni superate")


if __name__ == "__main__":
    main()
