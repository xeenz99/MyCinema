"""Prove dei timeout e dell'interruzione cooperativa dei comandi ADB."""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(QUI))

from core import android, sincronizza


def setUpModule():
    cartella = tempfile.TemporaryDirectory(prefix="mycinema_android_prova_")
    unittest.addModuleCleanup(cartella.cleanup)
    ambiente = mock.patch.dict(os.environ, {"LOCALAPPDATA": cartella.name})
    ambiente.start()
    unittest.addModuleCleanup(ambiente.stop)


class ProveNavigazioneWeb(unittest.TestCase):
    def test_faccia_ponte_android_compatibile_e_solo_frame_principale(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js non disponibile")
        sorgente = Path(QUI).parent / "android/app/src/main/assets/ponte_web.js"
        script = """
const assert = require("node:assert/strict");
const vm = require("node:vm");
const sorgente = require("node:fs").readFileSync(process.argv[2], "utf8");
const iniziale = { versione: "test", luminosita: 0.3, volume: 0.2, wake: false, pip: true };

function avvia(principale) {
  const richieste = [], eventi = {};
  const canale = { postMessage: (testo) => richieste.push(JSON.parse(testo)) };
  const window = { MyCinemaCanaleAndroid: canale, addEventListener: (nome, callback) => eventi[nome] = callback };
  window.top = principale ? window : {};
  const document = { addEventListener: (nome, callback) => eventi[nome] = callback };
  vm.runInNewContext(`(${sorgente})(iniziale)`, { window, document, iniziale });
  return { app: window.MyCinemaAndroid, richieste, eventi, canale };
}

(async () => {
  const frame = avvia(false);
  assert.equal(frame.app, undefined);
  assert.deepEqual(frame.richieste, []);
  const { app, richieste, eventi, canale } = avvia(true);
  assert.deepEqual(richieste, [["stato"]]);
  assert.equal(app.versione(), "test");
  assert.equal(app.puoSvegliare(), false);
  canale.onmessage({ data: JSON.stringify({ ...iniziale, wake: true, volume: 0.8 }) });
  await app.quandoPronto;
  assert.equal(app.puoSvegliare(), true);
  assert.equal(app.volumeAttuale(), 0.8);
  assert.equal(app.luminositaAttuale(), 0.3);
  assert.equal(app.pipDisponibile(), true);
  app.volume(0);
  assert.equal(app.volumeAttuale(), 0);
  app.sveglia();
  app.pip();
  app.playerAttivo(true);
  app.statoRiproduzione(true);
  app.statoRiproduzione(false);
  app.playerAttivo(false);
  app.cambiaIndirizzo();
  eventi.focus();
  eventi["mycinema-volume-nativo"]();
  assert.deepEqual(richieste.slice(1), [["volume", 0], ["sveglia"], ["pip"], ["playerAttivo", true], ["statoRiproduzione", true], ["statoRiproduzione", false], ["playerAttivo", false], ["cambiaIndirizzo"], ["stato"], ["stato"]]);
})().catch((e) => { console.error(e); process.exitCode = 1; });
"""
        with tempfile.TemporaryDirectory() as cartella:
            prova = Path(cartella) / "prova.cjs"
            prova.write_text(script, encoding="utf-8")
            risultato = subprocess.run([node, str(prova), str(sorgente)], capture_output=True, text=True, timeout=30)
        self.assertEqual(risultato.returncode, 0, risultato.stderr)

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

    def test_origine_e_apertura_esterna_del_frame_principale(self):
        java_home = Path(os.environ["JAVA_HOME"]) / "bin" if os.environ.get("JAVA_HOME") else None
        javac = shutil.which("javac", path=str(java_home)) if java_home else shutil.which("javac")
        java = shutil.which("java", path=str(java_home)) if java_home else shutil.which("java")
        if not javac or not java:
            self.skipTest("JDK non disponibile")
        sorgente = (Path(QUI).parent / "android/app/src/main/java/it/mycinema/app/NavigazioneWeb.java")
        with tempfile.TemporaryDirectory() as cartella:
            prova = Path(cartella) / "ProvaNavigazione.java"
            prova.write_text("""
package it.mycinema.app;

class ProvaNavigazione {
    static void verifica(String casa, String url, boolean principale, NavigazioneWeb.Destinazione attesa) {
        var scelta = NavigazioneWeb.decidi(casa, url, principale);
        if (scelta != attesa) throw new AssertionError(url + ": " + scelta + ", attesa " + attesa);
    }

    public static void main(String[] args) {
        var casa = "https://mycinema.test/";
        var interna = NavigazioneWeb.Destinazione.INTERNA;
        var browser = NavigazioneWeb.Destinazione.BROWSER;
        var bloccata = NavigazioneWeb.Destinazione.BLOCCATA;
        verifica(casa, "https://MYCINEMA.test:443/scheda", true, interna);
        verifica("http://192.0.2.1:47672/", "http://192.0.2.1:47672/#/home", true, interna);
        verifica(casa, "https://mycinema.test.example/", true, browser);
        verifica(casa, "https://mycinema.test:4430/", true, browser);
        verifica(casa, "http://mycinema.test/", true, browser);
        verifica(casa, "https://github.com/", false, bloccata);
        verifica(casa, "https://mycinema.test@other.test/", true, bloccata);
        verifica(casa, "intent://mycinema.test/", true, bloccata);
        verifica(casa, "file:///pagina.html", true, bloccata);
    }
}
""", encoding="utf-8")
            for comando in ([javac, "-d", cartella, str(sorgente), str(prova)],
                            [java, "-cp", cartella, "it.mycinema.app.ProvaNavigazione"]):
                risultato = subprocess.run(comando, capture_output=True, text=True, timeout=30)
                self.assertEqual(risultato.returncode, 0, risultato.stderr)


    def test_notifica_media_visibile_e_comandi_legati_alla_sessione(self):
        java_home = Path(os.environ["JAVA_HOME"]) / "bin" if os.environ.get("JAVA_HOME") else None
        javac = shutil.which("javac", path=str(java_home)) if java_home else shutil.which("javac")
        java = shutil.which("java", path=str(java_home)) if java_home else shutil.which("java")
        if not javac or not java:
            self.skipTest("JDK non disponibile")
        sorgente = Path(QUI).parent / "android/app/src/main/java/it/mycinema/app/NotificaMedia.java"
        navigazione = sorgente.with_name("NavigazioneWeb.java")
        with tempfile.TemporaryDirectory() as cartella:
            prova = Path(cartella) / "ProvaNotificaMedia.java"
            prova.write_text("""
package it.mycinema.app;

class ProvaNotificaMedia {
    static void verifica(boolean valore) {
        if (!valore) throw new AssertionError();
    }
    public static void main(String[] args) {
        verifica(NotificaMedia.attiva(true, true, true, false)); // normal player or PiP, paused or playing
        verifica(!NotificaMedia.attiva(false, true, true, false)); // stopped / PiP closed
        verifica(!NotificaMedia.attiva(true, false, true, false)); // player closed / navigation
        verifica(!NotificaMedia.attiva(true, true, false, false));
        verifica(!NotificaMedia.attiva(true, true, true, true));
        for (String cmd : new String[]{"play", "pause", "indietro", "avanti"}) {
            verifica(cmd.equals(NotificaMedia.comando("new", "new", cmd)));
            verifica(NotificaMedia.comando("new", "old", cmd) == null);
            verifica(NotificaMedia.comando(null, "old", cmd) == null);
            verifica(NotificaMedia.comando("new", null, cmd) == null);
        }
        verifica(NotificaMedia.comando("new", "new", "pausa") == null); // not a toggle
        verifica(NotificaMedia.comando("new", "new", "prossimo") == null);
        verifica(NotificaMedia.comando("new", "new", null) == null);
        // Next episode only while the page announces one, still bound to the session.
        verifica("prossimo".equals(NotificaMedia.comando("new", "new", "prossimo", true)));
        verifica(NotificaMedia.comando("new", "old", "prossimo", true) == null);
        verifica(NotificaMedia.comando("new", "new", "prossimo", false) == null);
        verifica(NotificaMedia.comando("new", "new", "vai:10", true) == null); // seek has its own validated path
        // System progress bar.
        verifica("vai:83".equals(NotificaMedia.vai(83999, 100000)));
        verifica("vai:100".equals(NotificaMedia.vai(Long.MAX_VALUE, 100000)));
        verifica("vai:0".equals(NotificaMedia.vai(0, 100000)));
        verifica(NotificaMedia.vai(-1, 100000) == null);
        verifica(NotificaMedia.vai(5000, 0) == null);
        // Artwork: only the image endpoint of the configured PC, because the request carries the session cookie.
        String pc = "https://pc.example.ts.net:443", ok = "/img?u=https%3A%2F%2Fimage.tmdb.org%2Ft%2Fp%2Fw342%2Fa.jpg";
        verifica((pc + ok).equals(NotificaMedia.copertina(pc, ok)));
        for (String cattiva : new String[]{"", "//evil.test/img?u=a", "https://evil.test/img?u=a", "@evil.test/img?u=a",
                ".evil.test/img?u=a", "/api/stato", "/img?u=a&t=b", "/img?u=a#b", "/img?u=a\\n", "/img/../api?u=a", "/img?u=" + "a".repeat(2000)})
            verifica(NotificaMedia.copertina(pc, cattiva) == null);
        verifica(NotificaMedia.copertina(null, ok) == null && NotificaMedia.copertina(pc, null) == null);
        verifica("Titolo \u00e8 qui".equals(NotificaMedia.testo("  Titolo \u00e8\\n\\tqui ")));
        verifica(NotificaMedia.testo(" \\n ") == null && NotificaMedia.testo(null) == null);
        verifica(NotificaMedia.testo("x".repeat(500)).length() == 200);
        verifica(NotificaMedia.riduzione(342, 513, 512) == 1 && NotificaMedia.riduzione(2000, 3000, 512) == 4);
    }
}
""", encoding="utf-8")
            for comando in ([javac, "-encoding", "utf-8", "-d", cartella, str(sorgente), str(navigazione), str(prova)],
                            [java, "-cp", cartella, "it.mycinema.app.ProvaNotificaMedia"]):
                risultato = subprocess.run(comando, capture_output=True, text=True, timeout=30)
                self.assertEqual(risultato.returncode, 0, risultato.stderr)


    def test_ogni_funzione_del_ponte_ha_il_suo_comando_nativo(self):
        import re
        base = Path(QUI).parent / "android/app/src/main"
        ponte = (base / "assets/ponte_web.js").read_text(encoding="utf-8")
        nativo = (base / "java/it/mycinema/app/MainActivity.java").read_text(encoding="utf-8")
        nomi = re.findall(r'"(\w+)"', ponte[ponte.index("for (const nome of ["):ponte.index("]) {")])
        self.assertIn("mediaInfo", nomi)
        self.assertIn("mediaTempo", nomi)
        for nome in nomi:
            self.assertTrue(f'case "{nome}":' in nativo or f'"{nome}".equals(nome)' in nativo, nome)
        # Android 13+ ignores rewind/fast forward and notification buttons: they must exist as custom actions.
        for azione in ("indietro", "avanti"):
            self.assertIn(f'.addCustomAction("{azione}"', nativo)
        self.assertIn("ACTION_SEEK_TO", nativo)
        self.assertIn("setInstanceFollowRedirects(false)", nativo)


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

    def test_riconnetti_interrompe_la_ricerca_wifi(self):
        stop = threading.Event()
        stop.set()
        with mock.patch.object(android, "servizi_wifi") as servizi:
            with self.assertRaises(InterruptedError):
                android.riconnetti(stop=stop)
        servizi.assert_not_called()

    def test_attiva_wifi_propaga_stop_a_tutti_i_comandi(self):
        stop = threading.Event()
        with mock.patch.object(android, "ip_telefono", return_value="192.168.1.2") as ip:
            with mock.patch.object(android, "adb", side_effect=["", "connected"]) as comando:
                self.assertEqual(android.attiva_wifi_da_cavo("usb", stop=stop), "192.168.1.2:5555")
        self.assertIs(ip.call_args.kwargs["stop"], stop)
        self.assertIs(comando.call_args.kwargs["stop"], stop)

    def test_associa_propaga_stop(self):
        stop = threading.Event()
        with mock.patch.object(android, "adb", return_value="Successfully paired") as comando:
            self.assertTrue(android.associa("192.168.1.2:1234", "123456", stop=stop))
        self.assertIs(comando.call_args.kwargs["stop"], stop)

    def test_scarica_adb_gia_interrotto_non_avvia_download(self):
        stop = threading.Event()
        stop.set()
        with mock.patch.object(android.urllib.request, "urlopen") as apertura:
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




class ProveCancellazioneScansione(unittest.TestCase):
    def test_stop_monitoraggio_unisce_chiusura_e_fine_monitor(self):
        chiusura = threading.Event()
        fine_monitor = threading.Event()
        stop = sincronizza._StopComposto(chiusura, fine_monitor)
        self.assertFalse(stop.is_set())
        chiusura.set()
        self.assertTrue(stop.is_set())
        chiusura.clear()
        fine_monitor.set()
        self.assertTrue(stop.is_set())

    def test_elenco_remoto_propaga_stop(self):
        stop = threading.Event()
        with mock.patch.object(sincronizza.android, "shell", return_value="") as chiamata:
            sincronizza.elenco_remoto("telefono", "/sdcard/Movies", stop=stop)
        self.assertIs(chiamata.call_args_list[0].kwargs["stop"], stop)
        self.assertIs(chiamata.call_args_list[1].kwargs["stop"], stop)

    def test_spazio_libero_propaga_stop(self):
        stop = threading.Event()
        testo = "Filesystem 1K-blocks Used Available Use% Mounted on\\n/dev 100 20 80 20% /data"
        with mock.patch.object(sincronizza.android, "shell", return_value=testo) as chiamata:
            sincronizza.spazio_libero("telefono", "/sdcard/Movies", stop=stop)
        self.assertIs(chiamata.call_args.kwargs["stop"], stop)

    def test_id_stabile_propaga_stop(self):
        stop = threading.Event()
        with mock.patch.object(android, "shell", return_value="SERIALE") as chiamata:
            self.assertEqual(android.id_stabile("telefono", stop=stop), "SERIALE")
        self.assertIs(chiamata.call_args.kwargs["stop"], stop)

    def test_sottocartelle_propaga_stop(self):
        stop = threading.Event()
        with mock.patch.object(sincronizza.android, "shell", return_value="") as chiamata:
            sincronizza.sottocartelle("telefono", "/sdcard", stop=stop)
        self.assertIs(chiamata.call_args.kwargs["stop"], stop)

    def test_dimensione_remota_propaga_stop(self):
        stop = threading.Event()
        with mock.patch.object(sincronizza.android, "shell", return_value="123") as chiamata:
            self.assertEqual(sincronizza._dimensione_remota("telefono-wifi", "/sdcard/file.part", stop=stop), 123)
        self.assertEqual(chiamata.call_args.args[1], "telefono-wifi")
        self.assertIs(chiamata.call_args.kwargs["stop"], stop)

if __name__ == "__main__":
    unittest.main()
