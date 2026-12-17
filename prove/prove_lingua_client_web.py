"""Prove della funzione web reale di sincronizzazione lingua con Node."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


class ProveLinguaClient(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node non disponibile")
    def test_sincronizza_senza_ricaricare_o_interrompere_il_player(self):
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
    await Promise.all([sincronizzaLingua('en'), sincronizzaLingua('en')]);
    assert.deepEqual([LINGUA_WEB, caricamenti, ridisegni, worker], ['en',1,1,1]);
    assert.equal(HOME, null);
    assert.equal(HOME_T, 0);
    attiva = 'it';
    PLAYER = {};
    await sincronizzaLingua('it');
    assert.equal(caricamenti, 1);
    PLAYER = null;
    modale = true;
    await sincronizzaLingua('it');
    assert.equal(caricamenti, 1);
    modale = false;
    await sincronizzaLingua('it');
    assert.deepEqual([LINGUA_WEB, caricamenti, ridisegni, worker], ['it',2,2,2]);
})().catch(err => {console.error(err); process.exitCode = 1;});
""".replace("}FUNZIONE{", funzione)
        # Evita la gestione dello stdin di Node su Windows: esegui lo stesso
        # script da un file temporaneo, mantenendo timeout e asserzioni.
        with tempfile.TemporaryDirectory() as cartella:
            script = Path(cartella) / "prova.cjs"
            script.write_text(prova, encoding="utf-8")
            r = subprocess.run(["node", str(script)], stdin=subprocess.DEVNULL,
                               capture_output=True, encoding="utf-8", timeout=10)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
