"""PC, TV and phones together: the real endpoint and registries of the PC, and several devices running the real code of the TV app.

Android and iPhone follow the same exchange with their own code, tried in their own tests: here they are other devices
with their own memory. Turning Windows back is the return of every file of the PC, backup folder included."""
import json
import os
import shutil
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import backup, profili, riprese, riprese_recupero, sottotitoli, visioni, visti  # noqa: E402
from prove.prove_riprese import Preparazione  # noqa: E402

NODE = shutil.which("node")
DISPOSITIVI = r"""
const vm = require("node:vm"), righe = require("node:readline").createInterface({ input: process.stdin });
const attese = [], arrivate = [], codice = process.env.CODICE_TV, tutti = {};
righe.on("line", (r) => { const a = attese.shift(); a ? a(JSON.parse(r)) : arrivate.push(JSON.parse(r)); });
const leggi = () => arrivate.length ? Promise.resolve(arrivate.shift()) : new Promise((f) => attese.push(f));
const scrivi = (o) => process.stdout.write(JSON.stringify(o) + "\n");
function accendi(nome, memoria) {
  const c = vm.createContext({ console, URL, AbortController, setTimeout, clearTimeout, performance, Math, Date,
    window: { addEventListener() {} }, Ascolto: { avvia() {} },
    webapis: { productinfo: { getRealModel: () => nome } },
    localStorage: { getItem: (k) => memoria.has(k) ? memoria.get(k) : null, setItem: (k, v) => memoria.set(k, String(v)), removeItem: (k) => memoria.delete(k) },
    fetch: async (u, o) => { scrivi({ chiedi: new URL(u).pathname, corpo: o.body, dispositivo: nome }); const r = await leggi();
      if (!r.stato) throw new TypeError("rete"); return { status: r.stato, ok: r.stato === 200, json: async () => r.dati }; } });
  vm.runInContext(require("node:fs").readFileSync(codice, "utf8"), c);
  tutti[nome] = { memoria, js: (t) => vm.runInContext(t, c) };
}
(async () => {
  for (;;) {
    const o = await leggi();
    let esito = null;
    if (o.fai === "accendi") { accendi(o.nome, (tutti[o.nome] || { memoria: new Map() }).memoria); tutti[o.nome].js("Pc.salva('http://pc:1','s')"); }
    if (o.fai === "guarda") tutti[o.nome].js(`Punti.tieni(${JSON.stringify(o.voce)})`);
    if (o.fai === "manda") { try { await tutti[o.nome].js("Punti.manda({aperto:false})"); } catch (e) { esito = e.tipo || String(e); } }
    if (o.fai === "attesa") esito = tutti[o.nome].js("Object.values(Punti.leggi())");
    scrivi({ fatto: esito });
  }
})();
"""


@unittest.skipUnless(NODE, "needs Node")
class DispositiviInsieme(Preparazione):
    def setUp(self):
        super().setUp()
        self.archivio.analisi = [{"nome": "Dark", "locale": {1: {n: f"e{n}.mkv" for n in range(1, 10)}}, "info": {}, "stagioni": {}}]
        self.serie = self.dati._id_serie(self.archivio.analisi[0])
        self.copie = self.radice / "backup"
        self.copie.mkdir()
        self.disco_backup = self.applica(patch.object(backup, "destinazione", return_value=str(self.copie)))
        if os.name != "nt":   # on Windows the real identity and the real encryption
            self.applica(patch.object(riprese, "_identita_recupero", side_effect=lambda _r: ("pc-prova", profili.id_attivo())))
            self.applica(patch.object(sottotitoli, "_dpapi", side_effect=lambda d, cifra=True: d[::-1]))
        self.acceso = True
        self.avvii = 0
        self.riavvia_pc()
        self.nodo = subprocess.Popen([NODE, "-e", DISPOSITIVI], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
                                     env=dict(os.environ, CODICE_TV=str(ROOT / "tv/js/pc.js")))
        self.addCleanup(self.spegni_tutto)
        for nome in ("tv", "android", "iphone"):
            self.fai("accendi", nome)

    def spegni_tutto(self):
        self.nodo.kill()
        self.nodo.wait(10)
        self.nodo.stdin.close()
        self.nodo.stdout.close()

    # ---------------------------------------------------------------- the PC
    def riavvia_pc(self):
        self.avvii += 1
        self.applica(patch.object(riprese_recupero, "_TRATTO", f"{self.avvii:016x}"))
        riprese._letto = (None, None, {}, {}, {})
        riprese._elenco = (None, None)
        visioni._letto, visioni._da_scrivere = None, False

    def foto(self):
        """A restore point: the data and the backup, both on the disk that goes back."""
        dove = self.radice / f"punto-{self.avvii}-{time.monotonic_ns()}"
        for nome in ("MyCinema", "backup"):
            shutil.copytree(self.radice / nome, dove / nome, ignore=shutil.ignore_patterns("*.db*"))
        return dove

    def windows_torna(self, dove):
        for nome in ("MyCinema", "backup"):
            qui = self.radice / nome
            for f in sorted(qui.rglob("*"), reverse=True):
                if f.is_file() and ".db" not in f.name:
                    f.unlink()
            shutil.copytree(dove / nome, qui, dirs_exist_ok=True)
        self.riavvia_pc()

    def stato(self):
        """What the PC knows: {episode or film: (position, finished)}."""
        return {v.get("episodio") or v["titolo"]: (v["posizione_s"], v["finito"]) for v in riprese.tutte().values()}

    def visti(self):
        return {ep for _st, ep in visti.episodi_visti(visti.carica(), "Dark")}

    # ---------------------------------------------------------------- the devices
    def fai(self, cosa, nome, **altro):
        self.nodo.stdin.write(json.dumps(dict(altro, fai=cosa, nome=nome)) + "\n")
        self.nodo.stdin.flush()
        while True:
            riga = self.nodo.stdout.readline()
            self.assertTrue(riga, "the devices stopped")
            o = json.loads(riga)
            if "fatto" in o:
                return o["fatto"]
            stato, dati = 0, None
            if self.acceso:
                try:
                    stato, dati = 200, json.loads(json.dumps(self.dati.posizioni(json.loads(o["corpo"]))))
                    self.richieste.append((o["dispositivo"], json.loads(o["corpo"]), dati))
                except OSError as exc:   # what the server answers with an error page
                    stato, dati = 500, {"errore": str(exc)}
            self.nodo.stdin.write(json.dumps({"stato": stato, "dati": dati}) + "\n")
            self.nodo.stdin.flush()

    richieste = ()

    def guarda(self, nome, cosa, pos, fa, finito=False, durata=3000, ambito=True):
        """Watched [fa] seconds ago, in the profile the PC is in now."""
        chi = {"film": self.id} if cosa == "film" else {"serie": self.serie, "st": 1, "ep": cosa}
        voce = dict(chi, pos=pos, durata=durata, quando=time.time() - fa, finito=finito)
        if ambito:
            voce["ambito"] = riprese.ambito_recupero() if ambito is True else ambito
        self.fai("guarda", nome, voce=voce)

    def manda(self, *nomi):
        self.richieste = []
        return [self.fai("manda", n) for n in nomi]

    def attesa(self, nome):
        return [v.get("ep") or "film" for v in self.fai("attesa", nome)]

    # ---------------------------------------------------------------- the stories
    def test_windows_torna_indietro_con_tre_dispositivi(self):
        self.guarda("tv", 1, 2900, 9000, True)
        self.manda("tv", "android", "iphone")
        punto = self.foto()
        self.riavvia_pc()
        # After the restore point: the TV finishes 5, Android starts 7 again from further back.
        self.guarda("tv", 5, 2900, 4000, True)
        self.guarda("tv", 7, 2000, 3500)
        self.manda("tv")
        self.guarda("android", 7, 900, 1000)
        self.manda("android", "tv")
        # The iPhone is away: it finishes 6 and sees a piece of 7, before Android.
        self.guarda("iphone", 6, 2900, 3000, True)
        self.guarda("iphone", 7, 1500, 2000)
        self.windows_torna(punto)
        self.assertEqual(self.stato(), {1: (2900, True)})
        # The PC goes on by itself before anybody comes back.
        riprese.registra(
            [dict(self.dati._voce_ripresa({"film": self.id}), posizione_s=700, durata_s=3000, quando=time.time() - 100)], "MyCinema")
        self.manda("iphone")
        self.assertEqual(self.attesa("iphone"), [])
        self.manda("android", "tv")
        atteso = {1: (2900, True), 5: (2900, True), 6: (2900, True), 7: (900, False), "Prova": (700, False)}
        self.assertEqual(self.stato(), atteso)
        self.assertEqual([self.attesa(n) for n in ("tv", "android", "iphone")], [[], [], []])
        self.assertIn(6, self.visti())      # really finished and really received
        self.assertNotIn(7, self.visti())
        # Everybody again, twice, also after switching off: nothing moves any more.
        self.manda("iphone", "android", "tv")
        ricevuta = riprese.ricevuta_recupero()
        for nome in ("tv", "android", "iphone"):
            self.fai("accendi", nome)
        self.manda("tv", "iphone", "android", "tv")
        self.assertEqual(riprese.ricevuta_recupero(), ricevuta)
        self.assertFalse([1 for _d, c, _r in self.richieste if "recupero_pacchetto" in c])
        self.assertEqual(self.stato(), atteso)
        # Taken back from a device, episode 5 is watched again, but it is not a new viewing: deleting it will be asked.
        self.assertEqual(self.visti(), {1, 5, 6})
        date = visti.carica()["serie"]["dark"]["episodi"]
        self.assertEqual([date["1x5"] == visti.RECUPERATO, date["1x6"] == visti.RECUPERATO], [True, False])
        self.assertFalse([v for v in visioni._dati()["sessioni"] if v["titolo"].endswith("S01E05")])

    def test_reset_voluto_resiste_a_dispositivi_vecchi_e_al_ripristino(self):
        for ep in (2, 3, 4):
            self.guarda("tv", ep, 1000, 9000 - ep)
        self.manda("tv", "iphone")
        punto = self.foto()
        self.riavvia_pc()
        self.guarda("iphone", 4, 1800, 5000)          # offline, before the choice made on the PC
        self.assertTrue(self.dati.arrivato_qui({"serie": self.serie, "st": 1, "ep": 2})["ok"])
        dopo = self.stato()
        self.assertNotIn(4, {k for k, v in dopo.items() if v[0]})
        self.manda("iphone", "tv")                    # both now also keep the choice
        self.assertEqual(self.attesa("iphone"), [])
        self.assertNotIn(4, {k for k, v in self.stato().items() if v[0]})
        self.assertEqual(self.visti(), {1})   # «I am at 2»: only what comes before
        self.windows_torna(punto)
        self.assertEqual(self.stato()[4], (1000, False))
        self.manda("tv", "iphone")
        self.assertEqual({k: v for k, v in self.stato().items() if v[0]}, {k: v for k, v in dopo.items() if v[0]})
        self.assertEqual(self.visti(), set())   # a mark without any resume point is not in the copy: nothing is invented
        # The same, but before the devices are back the PC is used for a whole film: its count is beyond theirs.
        ricordata = riprese.ricevuta_recupero()["revisione"]
        self.windows_torna(punto)
        voce = self.dati._voce_ripresa({"film": self.id})
        inizio = riprese.ricevuta_recupero()["revisione"]
        for n in range(ricordata - inizio + 4):
            riprese.registra([dict(voce, posizione_s=700 + n, durata_s=3000, quando=time.time() - 60 + n)], "MyCinema")
        self.assertGreater(riprese.ricevuta_recupero()["revisione"], ricordata)
        self.manda("tv", "iphone")
        self.assertEqual({k: v for k, v in self.stato().items() if v[0] and k != "Prova"}, {k: v for k, v in dopo.items() if v[0]})
        self.assertGreater(self.stato()["Prova"][0], 700)
        # A phone silent since before the choice, with an episode the PC never heard of: still before the choice.
        self.guarda("android", 5, 1200, 4000)
        self.manda("android")
        self.assertEqual(self.attesa("android"), [])
        self.assertNotIn(5, self.stato())

    def test_profili_mai_mescolati(self):
        self.guarda("tv", 1, 500, 5000)
        self.manda("tv", "android")
        self.guarda("android", 2, 600, 3000)          # offline, in the main profile
        altro = profili.crea("Prova")["id"]
        profili.imposta_attivo(altro)
        self.riavvia_pc()
        self.guarda("tv", 2, 50, 2000)
        self.manda("tv", "android")
        self.assertEqual(self.stato(), {2: (50, False)})
        self.assertEqual(self.attesa("android"), [2])
        self.guarda("iphone", 3, 70, 1000)            # offline, in the other profile, which is then deleted
        punto = self.foto()
        profili.imposta_attivo("principale")
        self.riavvia_pc()
        self.manda("android", "iphone", "tv")
        self.assertEqual(self.stato(), {1: (500, False), 2: (600, False)})
        self.assertEqual((self.attesa("android"), self.attesa("iphone")), ([], [3]))
        profili.elimina(altro)
        self.manda("iphone", "tv")
        self.assertEqual(self.stato(), {1: (500, False), 2: (600, False)})
        self.assertEqual(self.attesa("iphone"), [3])
        # Windows back to when the other profile was in use: the copy of the main one is not offered to it.
        self.windows_torna(punto)
        self.assertEqual(profili.id_attivo(), altro)
        self.manda("android", "tv", "iphone")
        self.assertEqual(self.stato(), {2: (50, False), 3: (70, False)})
        self.assertEqual(self.attesa("iphone"), [])

    def test_app_di_prima_e_dispositivo_aggiornato_insieme(self):
        self.guarda("tv", 1, 500, 5000)
        self.manda("tv")
        # An app that knows nothing of scopes and copies: same answers as always.
        r = self.dati.posizioni({"adesso": time.time(), "dispositivo": "S24", "voci": [
            {"serie": self.serie, "st": 1, "ep": 2, "pos": 800, "durata": 3000, "quando": time.time() - 10}]})
        self.assertEqual((r["ok"], r["accettate"], r["riprova"]), (True, 1, []))
        self.assertFalse({"recupero", "recupero_pacchetto"} & set(r))
        # A point born before the update has no origin: kept, not guessed. The new ones go on.
        self.guarda("android", 3, 40, 900, ambito=False)
        self.guarda("android", 4, 45, 800)
        self.manda("android", "tv")
        self.assertEqual(self.attesa("android"), [3])
        self.assertEqual(set(self.stato()), {1, 2, 4})

    def test_pc_spento_o_disco_di_backup_staccato(self):
        self.guarda("tv", 1, 500, 5000)
        self.manda("tv")
        self.guarda("tv", 2, 600, 400)
        self.acceso = False
        self.assertEqual(self.manda("tv"), ["assente"])
        self.acceso = True
        self.disco_backup.return_value = str(self.radice / "staccato")
        prima = self.stato()
        self.manda("tv")
        self.assertEqual((self.attesa("tv"), self.stato()), ([2], prima))
        self.disco_backup.return_value = str(self.copie)
        self.manda("tv")
        self.assertEqual((self.attesa("tv"), self.stato()[2]), ([], (600, False)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
