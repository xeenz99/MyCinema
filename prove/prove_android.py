"""Prove dei timeout e dell'interruzione cooperativa dei comandi ADB."""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest import mock

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(QUI))

from core import android


def setUpModule():
    cartella = tempfile.TemporaryDirectory(prefix="mycinema_android_prova_")
    unittest.addModuleCleanup(cartella.cleanup)
    ambiente = mock.patch.dict(os.environ, {"LOCALAPPDATA": cartella.name})
    ambiente.start()
    unittest.addModuleCleanup(ambiente.stop)


class ProveNavigazioneWeb(unittest.TestCase):
    def test_risveglio_offline_con_ponte_vecchio_e_androidx(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        sorgente = Path(QUI).parent / "ui_web/sw.js"
        script = r"""
const fs = require("node:fs"), vm = require("node:vm"), assert = require("node:assert/strict");
const sw = fs.readFileSync(process.argv[2], "utf8");

async function prova(lingua, vecchia) {
  const contesto = {
    URL, self: { location: { href: "http://mycinema.test/sw.js?lang=" + lingua }, addEventListener() {} }
  };
  const pagina = vm.runInNewContext(sw + "\nPAGINA_PC_NON_RISPONDE", contesto);
  const codice = pagina.match(/<script>([\s\S]*)<\/script>/)[1];
  const elementi = Object.fromEntries(["sveglia", "indirizzo", "riprova", "nota"].map(id => [id, { hidden: true }]));
  let pronto, wake = vecchia, sveglie = 0, indirizzi = 0;
  const app = { puoSvegliare: () => wake, sveglia: () => sveglie++, cambiaIndirizzo: () => indirizzi++ };
  if (!vecchia) app.quandoPronto = new Promise(ok => pronto = ok);
  vm.runInNewContext(codice, {
    window: { MyCinemaAndroid: app }, document: { getElementById: id => elementi[id] },
    setInterval() {}, clearInterval() {}, AbortController, setTimeout() {}, clearTimeout() {},
    fetch: async () => ({ ok: false })
  });
  assert.equal(elementi.indirizzo.hidden, false);
  assert.equal(elementi.sveglia.hidden, !vecchia);
  if (!vecchia) { wake = true; pronto(); await app.quandoPronto; }
  assert.equal(elementi.sveglia.hidden, false);
  elementi.sveglia.onclick();
  elementi.indirizzo.onclick();
  assert.equal(sveglie, 1);
  assert.equal(indirizzi, 1);
  assert.match(elementi.nota.textContent, lingua === "it" ? /segnale di risveglio/ : /Wake-up signal sent/);
}

Promise.all(["it", "en"].flatMap(lingua => [true, false].map(vecchia => prova(lingua, vecchia))))
  .catch(e => { console.error(e); process.exitCode = 1; });
"""
        with tempfile.TemporaryDirectory() as cartella:
            prova = Path(cartella) / "prova.cjs"
            prova.write_text(script, encoding="utf-8")
            risultato = subprocess.run([node, str(prova), str(sorgente)], capture_output=True, text=True, timeout=30)
        self.assertEqual(risultato.returncode, 0, risultato.stderr)


class ProcessoFinto:
    def __init__(self, *args, **kwargs):
        self.returncode = None
        self.terminato = False
        self.ucciso = False

    def communicate(self, timeout=None):
        if self.terminato or self.ucciso:
            self.returncode = -15 if self.terminato else -9
            return "", ""
        raise android.subprocess.TimeoutExpired("adb", timeout)

    def terminate(self):
        self.terminato = True

    def kill(self):
        self.ucciso = True


class ProveADB(unittest.TestCase):
    def test_interruzione_termina_il_processo_e_segnala_stop(self):
        stop = threading.Event()
        stop.set()
        processo = ProcessoFinto()
        with mock.patch.object(android.subprocess, "Popen", return_value=processo):
            with self.assertRaises(InterruptedError):
                android.esegui_comando(["adb", "push"], timeout=10, stop=stop)
        self.assertTrue(processo.terminato)
        self.assertFalse(processo.ucciso)

    def test_timeout_termina_e_forza_kill_senza_attesa_infinita(self):
        class Bloccato:
            def __init__(self):
                self.returncode = None
                self.terminato = False
                self.ucciso = False
                self.stdout = mock.Mock()
                self.stderr = mock.Mock()
                self.chiamate = 0

            def communicate(self, timeout=None):
                self.chiamate += 1
                if self.ucciso:
                    self.returncode = -9
                    return "", ""
                raise android.subprocess.TimeoutExpired("adb", timeout)

            def terminate(self):
                self.terminato = True

            def kill(self):
                self.ucciso = True

        processo = Bloccato()
        with mock.patch.object(android.subprocess, "Popen", return_value=processo):
            with self.assertRaises(android.subprocess.TimeoutExpired):
                android.esegui_comando(["adb", "devices"], timeout=0)
        self.assertTrue(processo.terminato)
        self.assertTrue(processo.ucciso)

    def test_interruzione_usa_kill_se_terminate_non_basta(self):
        class Bloccato(ProcessoFinto):
            def communicate(self, timeout=None):
                if self.ucciso:
                    self.returncode = -9
                    return "", ""
                raise android.subprocess.TimeoutExpired("adb", timeout)

        stop = threading.Event()
        stop.set()
        processo = Bloccato()
        with mock.patch.object(android.subprocess, "Popen", return_value=processo):
            with self.assertRaises(InterruptedError):
                android.esegui_comando(["adb", "push"], timeout=10, stop=stop)
        self.assertTrue(processo.terminato)
        self.assertTrue(processo.ucciso)

    def test_dispositivi_propaga_stop_al_comando_adb(self):
        stop = threading.Event()
        with mock.patch.object(android, "adb", return_value="List of devices attached\\n") as comando:
            self.assertEqual(android.dispositivi(stop=stop), [])
        self.assertIs(comando.call_args.kwargs["stop"], stop)

    def _scarica(self, dati, dove, stop=None):
        with (mock.patch.dict(android.os.environ, LOCALAPPDATA=dove), mock.patch.object(android.shutil, "which", return_value=None),
              mock.patch.object(android.rete_sicura, "apri_api", return_value=io.BytesIO(dati)) as rete):
            p = android.scarica_adb(lambda _t: None, stop)
        self.assertEqual(rete.call_args.args[1], {"dl.google.com"})
        return p

    @staticmethod
    def _archivio(**altri):
        fuori = io.BytesIO()
        with zipfile.ZipFile(fuori, "w") as z:
            for nome, testo in {"platform-tools/adb.exe": "nuovo", "platform-tools/adb": "nuovo", **altri}.items():
                z.writestr(nome, testo)
        return fuori.getvalue()

    def test_strumenti_android_messi_solo_se_completi(self):
        """The archive contains programs that are then run: it stays in its folder and never leaves half of them."""
        with tempfile.TemporaryDirectory() as t:
            dati = Path(t) / "MyCinema"
            (dati / "platform-tools").mkdir(parents=True)
            (dati / "platform-tools" / "resto").write_text("a meta'")   # an earlier interruption
            (dati / "visti.json").write_text("miei")
            buono = self._archivio()
            rotto = bytearray(buono)
            rotto[rotto.index(b"nuovo")] ^= 1
            pesante = mock.patch.object(android, "MASSIMO_SCARICO", 10)
            cattivi = [b"<html>", buono[:-30], bytes(rotto), self._archivio(**{"visti.json": "altri"}),
                       self._archivio(**{"platform-tools/../visti.json": "altri"}), self._archivio(**{"platform-tools/..\\visti.json": "altri"}),
                       self._archivio(**{"C:/x": "altri"})]
            for n, d in enumerate(cattivi):
                with self.subTest(n), self.assertRaises(android.ErroreAndroid):
                    self._scarica(d, t)
            with pesante, self.assertRaises(android.ErroreAndroid):
                self._scarica(buono, t)
            with mock.patch.object(android, "MASSIMO_APERTO", 5), self.assertRaises(android.ErroreAndroid):
                self._scarica(buono, t)
            vero = android.os.replace
            with (mock.patch.object(android.os, "replace", side_effect=lambda a, b: (_ for _ in ()).throw(OSError()) if str(a).endswith("platform-tools") and ".platform-tools-" in str(a) else vero(a, b)),
                  self.assertRaises(OSError)):
                self._scarica(buono, t)
            self.assertEqual(sorted(x.name for x in dati.rglob("*")), ["platform-tools", "resto", "visti.json"])
            self.assertEqual((dati / "visti.json").read_text(), "miei")
            p = Path(self._scarica(buono, t))
            self.assertEqual((p.parent, p.read_text()), (dati / "platform-tools", "nuovo"))
            self.assertEqual(sorted(x.name for x in dati.iterdir()), ["platform-tools", "visti.json"])

    def test_scarica_adb_gia_interrotto_non_avvia_download(self):
        stop = threading.Event()
        stop.set()
        with mock.patch.object(android.rete_sicura, "apri_api") as apertura:
            with self.assertRaises(InterruptedError):
                android.scarica_adb(stop=stop)
        apertura.assert_not_called()

    def test_comando_completato_restituisce_output_e_codice(self):
        class Completato:
            returncode = 0
            def communicate(self, timeout=None):
                return "ok", ""
        processo = Completato()
        with mock.patch.object(android.subprocess, "Popen", return_value=processo):
            r = android.esegui_comando(["adb", "devices"], timeout=2)
        self.assertEqual(r.stdout, "ok")
        self.assertEqual(r.returncode, 0)




if __name__ == "__main__":
    unittest.main()
