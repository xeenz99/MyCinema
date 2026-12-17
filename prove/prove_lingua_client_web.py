"""Prove della funzione web reale di sincronizzazione lingua con Node."""
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path


class ProveLinguaClient(unittest.TestCase):
    def test_sincronizza_senza_ricaricare_o_interrompere_il_player(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node non disponibile")
        codice = (Path(__file__).resolve().parents[1] / "ui_web" / "app.js").read_text(encoding="utf-8")
        funzione = codice.split("let sincronizzazioneLinguaInCorso", 1)[1].split(
            "// ------------------------------------------------------------------ stato in alto", 1)[0]
        prova = """const assert = require('node:assert/strict');
let LINGUA_WEB = 'it', attiva = 'en', PLAYER = null, modale = false, caricamenti = 0;
let HOME = {}, HOME_T = 100, ridisegni = 0, worker = 0;
const document = {hidden:false}, location = {hash:'#/serie/test'};
const contenuto = {scrollTop: 140, scrollTo(p){assert.equal(p.top, 140)}};
const $ = () => modale;
async function caricaLinguaWeb(){caricamenti++; LINGUA_WEB = attiva; return true;}
async function vai(opzioni){assert.equal(opzioni.ridisegna, true); ridisegni++;}
function registraServiceWorker(){worker++;}
let sincronizzazioneLinguaInCorso}FUNZIONE{
(async () => {
    console.log('LINGUA:inizio');
    await Promise.all([sincronizzaLingua('en'), sincronizzaLingua('en')]);
    assert.deepEqual([LINGUA_WEB, caricamenti, ridisegni, worker], ['en',1,1,1]);
    assert.equal(HOME, null);
    assert.equal(HOME_T, 0);
    console.log('LINGUA:concorrenza');
    attiva = 'it';
    PLAYER = {};
    await sincronizzaLingua('it');
    assert.equal(caricamenti, 1);
    PLAYER = null;
    console.log('LINGUA:player');
    modale = true;
    await sincronizzaLingua('it');
    assert.equal(caricamenti, 1);
    modale = false;
    console.log('LINGUA:modale');
    await sincronizzaLingua('it');
    assert.deepEqual([LINGUA_WEB, caricamenti, ridisegni, worker], ['it',2,2,2]);
    console.log('LINGUA:completata');
})().catch(err => {console.error(err); process.exitCode = 1;});
""".replace("}FUNZIONE{", funzione)
        # File separato per stdout/stderr: un eventuale blocco delle pipe
        # non va confuso con un blocco del codice JavaScript.
        with tempfile.TemporaryDirectory() as cartella:
            script = Path(cartella) / "prova.cjs"
            script.write_text(prova, encoding="utf-8")
            output = Path(cartella) / "stdout.txt"
            errori = Path(cartella) / "stderr.txt"
            inizio = time.monotonic()
            timeout = False
            with output.open("wb") as out, errori.open("wb") as err:
                try:
                    r = subprocess.run([node, str(script)], stdin=subprocess.DEVNULL,
                                       stdout=out, stderr=err, timeout=10)
                except subprocess.TimeoutExpired:
                    timeout = True
            stdout = output.read_text(encoding="utf-8", errors="replace")
            stderr = errori.read_text(encoding="utf-8", errors="replace")
            dettaglio = (f"Node={node}; durata={time.monotonic()-inizio:.2f}s; "
                         f"stdout={stdout!r}; stderr={stderr!r}")
            self.assertFalse(timeout, "Timeout Node (10 s): " + dettaglio)
            self.assertEqual(r.returncode, 0, dettaglio)
            self.assertEqual(stdout.splitlines(), [
                "LINGUA:inizio", "LINGUA:concorrenza", "LINGUA:player",
                "LINGUA:modale", "LINGUA:completata",
            ], dettaglio)



if __name__ == "__main__":
    unittest.main()
