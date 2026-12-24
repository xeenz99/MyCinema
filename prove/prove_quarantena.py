"""One quarantine folder for the whole library: isolate, restore, empty, and gather the folders of older versions.
The system calls are replaced, so this runs everywhere; the real ones are in prove_pulizia_visti.py on Windows."""
import json
import os
import sys
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import pulizia_visti as p, qualita  # noqa: E402
from core.sincronizza import elenco_locale  # noqa: E402


def _sposta(percorso, identita, destinazione):
    if os.path.lexists(destinazione):
        raise FileExistsError(destinazione)
    if p.identita_file(percorso) != tuple(identita):
        raise OSError("changed")
    os.rename(percorso, destinazione)
    return destinazione


class Quarantena(unittest.TestCase):
    def setUp(self):
        cartella = tempfile.TemporaryDirectory()
        self.addCleanup(cartella.cleanup)
        self.lib = Path(cartella.name).resolve() / "Libreria"
        self.unica = self.lib / p.CONTENITORE
        for nome, finto in (("_windows", lambda: True), ("_senza_reparse_windows", lambda _c: None), ("_sposta_verificato_windows", _sposta),
                            ("_antenati_bloccati_windows", lambda c: nullcontext() if os.path.isdir(c) else self.fail(c)),
                            ("_elimina_windows_verificato", lambda c, _i: os.remove(c))):
            self.enterContext(patch.object(p, nome, finto))
        self.enterContext(patch("core.compiti.cartella_media", lambda: str(self.lib)))

    def file(self, nome, testo="x"):
        f = self.lib / nome
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(testo)
        return f

    def isola(self, f):
        return Path(p._isola_windows(str(f), p.identita_file(str(f))))

    def vecchia(self, f, sigla, video=True):
        """A folder as written until beta.30, next to the file."""
        c = f.parent / f".mycinema-quarantena-{sigla}"
        c.mkdir()
        (c / ".ignore").touch()
        (c / "manifesto.json").write_text(json.dumps({"origine": str(f), "destinazione": str(c / f.name), "identita": list(p.identita_file(str(f)))}))
        os.rename(f, c / f.name)
        if not video:
            os.remove(c / f.name)
        return c

    def voci(self):
        return p.inventario_quarantena_windows(str(self.lib))

    def test_tutti_nella_stessa_cartella(self):
        film, ep, altro = self.file("Film/Thor (2011).mkv"), self.file("Anime/A/Stagione 01/ep.mkv"), self.file("Serie TV/B/ep.mkv")
        dove = [self.isola(f) for f in (film, ep, altro)]
        self.assertEqual([d.relative_to(self.unica).as_posix() for d in dove], ["Thor (2011)/Thor (2011).mkv", "ep/ep.mkv", "ep (2)/ep.mkv"])
        self.assertEqual(elenco_locale(str(self.lib)), {})   # neither the library nor the phone sees them
        self.assertEqual([v["origine"] for v in self.voci()], sorted(map(str, (film, ep, altro)), key=str.casefold))

    def test_ripristino_anche_se_la_stagione_non_c_e_piu(self):
        ep = self.file("Anime/A/Stagione 01/ep.mkv", "video")
        q = self.isola(ep)
        ep.parent.rmdir()
        p.recupera_quarantena_windows(str(q.parent))
        self.assertEqual(ep.read_text(), "video")
        self.assertFalse(self.unica.exists())   # nothing left behind

    def test_ripristino_non_sovrascrive(self):
        f = self.file("f.mkv", "a")
        q = self.isola(f)
        self.file("f.mkv", "b")
        with self.assertRaises(OSError):
            p.recupera_quarantena_windows(str(q.parent))
        self.assertEqual((f.read_text(), q.read_text()), ("b", "a"))

    def test_spostamento_fallito_non_lascia_niente(self):
        f = self.file("f.mkv")
        with patch.object(p, "_sposta_verificato_windows", side_effect=OSError), self.assertRaises(OSError):
            self.isola(f)
        self.assertTrue(f.exists())
        self.assertFalse(self.unica.exists())

    def test_raccoglie_le_cartelle_di_prima(self):
        film, ep, andato = self.file("Film/a.mkv", "a"), self.file("Anime/A/b.mkv", "b"), self.file("Anime/A/c.mkv")
        va, vb, vc = self.vecchia(film, "aaaaaaaa"), self.vecchia(ep, "bbbbbbbb"), self.vecchia(andato, "cccccccc", video=False)
        (va / "a.nfo").write_text("scheda")
        self.assertEqual(p.raccogli_quarantena(str(self.lib)), 2)
        self.assertFalse(va.exists() or vb.exists() or vc.exists())   # the one without its video disappears too
        self.assertEqual([(v["verificata"], Path(v["cartella"]).parent) for v in self.voci()], [(True, self.unica)] * 2)
        self.assertEqual(p.raccogli_quarantena(str(self.lib)), 0)
        self.assertEqual(Path(qualita.cerca_quarantena(str(film))), self.unica / "a")
        qualita.rimetti(str(va))   # the Collection remembers the old folder
        self.assertEqual((film.read_text(), film.with_suffix(".nfo").read_text()), ("a", "scheda"))

    def test_quello_che_non_si_riconosce_non_si_tocca(self):
        c = self.vecchia(self.file("Film/a.mkv", "a"), "aaaaaaaa")
        os.remove(c / "a.mkv")
        (c / "a.mkv").write_text("another file")
        n = self.vecchia(self.file("Film/z.nfo", "scheda"), "bbbbbbbb")   # a leftover isolated on its own
        (n / "z.nfo").write_text("other content")
        self.assertEqual(p.raccogli_quarantena(str(self.lib)), 0)
        self.assertEqual(((c / "a.mkv").read_text(), (n / "z.nfo").read_text()), ("another file", "other content"))

    def test_raccolta_interrotta_lascia_il_video_dov_era(self):
        c = self.vecchia(self.file("Film/a.mkv", "a"), "aaaaaaaa")
        with patch.object(p, "_sposta_verificato_windows", side_effect=OSError), self.assertLogs(level="ERROR"):
            self.assertEqual(p.raccogli_quarantena(str(self.lib)), 0)
        self.assertEqual((c / "a.mkv").read_text(), "a")
        self.assertEqual([v["verificata"] for v in self.voci()], [True])

    def test_manifesto_che_porta_fuori_dalla_libreria(self):
        q = self.isola(self.file("f.mkv"))
        m = q.parent / "manifesto.json"
        m.write_text(json.dumps(dict(json.loads(m.read_text()), origine=str(self.lib.parent / "f.mkv"))))
        self.assertFalse(self.voci()[0]["verificata"])
        with self.assertRaises(OSError):
            p.recupera_quarantena_windows(str(q.parent))

    def test_si_svuota_da_sola_dopo_i_giorni_scelti(self):
        """Owner's rule: it always empties itself, after a number of days he chooses. Older folders count from when they are gathered."""
        import time
        from types import SimpleNamespace
        from core import compiti, impostazioni
        giorno, ora = 86400, time.time()
        imp = {"quarantena_giorni": 3}
        self.enterContext(patch.object(impostazioni, "carica", lambda: dict(imp)))
        for nome, da in (("vecchio", 3.1), ("recente", 2.9), ("futuro", -5)):
            with patch.object(p.time, "time", return_value=ora - da * giorno):
                self.isola(self.file(f"Film/{nome}.mkv"))
        self.vecchia(self.file("Film/prima.mkv"), "aaaaaaaa")
        rotto = self.isola(self.file("Film/rotto.mkv")).parent / "manifesto.json"
        rotto.write_text(json.dumps(dict(json.loads(rotto.read_text()), quando="ieri")))
        self.assertEqual({Path(v["origine"]).stem: p.giorni_rimasti(v, 3) for v in self.voci()}, {"vecchio": 0, "recente": 1, "futuro": None, "prima": None, "rotto": None})
        for fermo in ({"guardando": True}, {"gioco": True}):
            compiti.cura_quarantena(SimpleNamespace(**fermo))
        self.assertEqual(len(self.voci()), 5)   # not while watching or playing
        compiti.cura_quarantena(SimpleNamespace())
        self.assertEqual({Path(v["origine"]).stem: p.giorni_rimasti(v, 3) for v in self.voci()}, {"recente": 1, "futuro": None, "prima": 3, "rotto": None})
        self.assertFalse((self.unica / "vecchio").exists())
        for valore, giorni in ((30, 30), (0, 7), (None, 7), ("1", 7)):
            imp["quarantena_giorni"] = valore
            self.assertEqual(p.giorni_quarantena(), giorni, valore)

    def test_copia_di_prima_ancora_li(self):
        q = self.isola(self.file("f.mkv"))
        self.assertTrue(qualita.in_quarantena(str(q.parent)))
        p.svuota_voce_quarantena_windows(str(q.parent), conferma=True)
        self.assertFalse(qualita.in_quarantena(str(q.parent)) or qualita.in_quarantena(None))

    def test_svuota_tutto_solo_quello_mostrato(self):
        from core.ui_web_pagine import Pagine
        pag = object.__new__(Pagine)
        with patch("core.ui_web_pagine.cartella_media", return_value=str(self.lib)):
            self.vecchia(self.file("Film/a.mkv", "12345"), "aaaaaaaa")
            self.isola(self.file("Film/b.mkv", "123"))
            elenco = pag.fai({"azione": "quarantena_elenco"})
            self.assertEqual(len(elenco["voci"]), 2)
            dopo = self.isola(self.file("Film/c.mkv"))   # arrived after the list was shown
            corpo = {"azione": "quarantena_svuota", "conferma": True, "voci": json.loads(json.dumps(elenco["voci"]))}
            for storto in ({"_remoto": True}, {"conferma": 1}, {"voci": []}, {"voci": "x"}):
                self.assertFalse(pag.fai(dict(corpo, **storto))["ok"], storto)
            self.assertEqual(len(self.voci()), 3)
            corpo["voci"][1]["identita"][3] = "1"   # changed since then
            r = pag.fai(corpo)
            self.assertEqual((r["ok"], r["eliminati"], r["rimasti"]), (True, 1, 1))
            self.assertEqual([Path(v["cartella"]).name for v in self.voci()], ["b", "c"])
            self.assertTrue(dopo.exists())
        self.assertNotIn("quarantena_svuota", Pagine.DAL_TELEFONO)


if __name__ == "__main__":
    unittest.main()
