"""Prove mirate dell'avviatore versionato."""
import json
import os
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import launcher  # noqa: E402


class ProcessoFinto:
    def __init__(self, codice=0):
        self.returncode = codice

    def wait(self):
        return self.returncode


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.radice = Path(self.tmp.name) / "installazione"
        self.radice.mkdir()
        self.utente = Path(self.tmp.name) / "utente"
        self.manifest = self.radice / "active.txt"
        self._env = patch.dict(os.environ, {"LOCALAPPDATA": str(self.utente)})
        self._env.start()

    def tearDown(self):
        self._env.stop()
        self.tmp.cleanup()

    def versioni(self, *nomi):
        for versione in nomi:
            cartella = self.radice / "versions" / versione
            cartella.mkdir(parents=True, exist_ok=True)
            (cartella / "MyCinema.exe").write_bytes(b"programma")

    def avvia(self, esiti):
        """Esegue main() con avvii simulati; restituisce (codice, versioni avviate, ambienti passati)."""
        avviate, ambienti = [], []
        esiti = list(esiti)

        def finto(exe, argomenti, ambiente_extra=None):
            avviate.append(exe.parent.name)
            ambienti.append(ambiente_extra or {})
            return esiti.pop(0)

        with patch.object(launcher, "radice_installazione", return_value=self.radice), \
             patch.object(launcher, "_esegui", side_effect=finto), \
             patch.object(launcher.sys, "argv", ["MyCinemaLauncher.exe", "--sfondo"]):
            codice = launcher.main()
        return codice, avviate, ambienti


class ProveManifest(Base):
    def test_manifest_legge_versione_attiva_e_precedente(self):
        self.manifest.write_text("1.8.0-beta.1\n1.7.8\n", encoding="utf-8")
        self.assertEqual(launcher.leggi_manifest(self.manifest), ("1.8.0-beta.1", "1.7.8"))

    def test_manifest_mancante_non_seleziona_versioni(self):
        self.assertEqual(launcher.leggi_manifest(self.manifest), ("", ""))

    def test_manifest_malformato_viene_rifiutato(self):
        self.manifest.write_text("../fuori\n1.7.8\n", encoding="utf-8")
        self.assertEqual(launcher.leggi_manifest(self.manifest), ("", ""))

    def test_manifest_scrittura_atomica_e_roundtrip(self):
        launcher.scrivi_manifest(self.manifest, "1.8.0-beta.2", "1.8.0-beta.1")
        self.assertEqual(launcher.leggi_manifest(self.manifest), ("1.8.0-beta.2", "1.8.0-beta.1"))
        self.assertFalse(self.manifest.with_name("active.txt.nuovo").exists())

    def test_manifest_rifiuta_traversal(self):
        with self.assertRaises(ValueError):
            launcher.scrivi_manifest(self.manifest, "../dati", "1.7.8")

    def test_manifest_non_scrivibile_non_solleva_e_non_lascia_temporanei(self):
        self.manifest.write_text("2.0\n1.0\n", encoding="utf-8")
        with patch.object(launcher.os, "replace", side_effect=PermissionError("accesso negato")):
            self.assertFalse(launcher.prova_scrivere_manifest(self.manifest, "1.0", "2.0"))
        self.assertEqual(launcher.leggi_manifest(self.manifest), ("2.0", "1.0"))
        self.assertFalse(self.manifest.with_name("active.txt.nuovo").exists())

    def test_risoluzione_versione_non_esce_dalla_cartella_installazione(self):
        self.assertIsNone(launcher.eseguibile_versione(self.radice, "../dati"))

    def test_risoluzione_versione_richiede_eseguibile(self):
        cartella = self.radice / "versions" / "1.8.0-beta.1"
        cartella.mkdir(parents=True)
        self.assertIsNone(launcher.eseguibile_versione(self.radice, "1.8.0-beta.1"))
        exe = cartella / "MyCinema.exe"
        exe.write_bytes(b"test")
        self.assertEqual(launcher.eseguibile_versione(self.radice, "1.8.0-beta.1"), exe)

    def test_legacy_punta_all_eseguibile_nella_radice(self):
        exe = self.radice / "MyCinema.exe"
        exe.write_bytes(b"legacy")
        self.assertEqual(launcher.eseguibile_versione(self.radice, "legacy"), exe)

    def test_legacy_spostata_in_versions(self):
        """Dalla 1.7.11 l'installer sposta la vecchia installazione piatta in versions\\legacy."""
        exe = self.radice / "versions" / "legacy" / "MyCinema.exe"
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"legacy")
        (self.radice / "MyCinema.exe").write_bytes(b"vecchia copia")
        self.assertEqual(launcher.eseguibile_versione(self.radice, "legacy"), exe)


class ProveScelta(Base):
    def setUp(self):
        super().setUp()
        self.versioni("2.0", "1.0")
        launcher.scrivi_manifest(self.manifest, "2.0", "1.0")

    def test_avvio_riuscito_non_cambia_nulla(self):
        codice, avviate, _ = self.avvia([(ProcessoFinto(0), launcher.PRONTO)])
        self.assertEqual((codice, avviate), (0, ["2.0"]))
        self.assertEqual(launcher.leggi_manifest(self.manifest), ("2.0", "1.0"))

    def test_gia_aperto_non_torna_alla_versione_precedente(self):
        """P0-1: la seconda copia si chiude perché MyCinema è già aperto: non è un guasto."""
        codice, avviate, _ = self.avvia([(ProcessoFinto(0), launcher.ISTANZA)])
        self.assertEqual((codice, avviate), (0, ["2.0"]))
        self.assertEqual(launcher.leggi_manifest(self.manifest), ("2.0", "1.0"))
        self.assertEqual(launcher.leggi_fallite(), {})

    def test_uscita_pulita_prima_del_segnale_non_torna_indietro(self):
        """Es. installazione di un aggiornamento nei primi secondi: codice 0, nessun ripiego."""
        codice, avviate, _ = self.avvia([(ProcessoFinto(0), launcher.USCITO)])
        self.assertEqual((codice, avviate), (0, ["2.0"]))
        self.assertEqual(launcher.leggi_manifest(self.manifest), ("2.0", "1.0"))

    def test_guasto_torna_alla_versione_precedente(self):
        codice, avviate, ambienti = self.avvia([(ProcessoFinto(1), launcher.GUASTO),
                                                (ProcessoFinto(0), launcher.PRONTO)])
        self.assertEqual((codice, avviate), (0, ["2.0", "1.0"]))
        self.assertEqual(launcher.leggi_manifest(self.manifest), ("1.0", "2.0"))
        self.assertIn("2.0", launcher.leggi_fallite())
        self.assertEqual(ambienti[1], {launcher.ENV_RIPIEGO: "2.0"})

    def test_versione_attiva_mancante_seleziona_precedente(self):
        launcher.scrivi_manifest(self.manifest, "3.0", "1.0")
        codice, avviate, _ = self.avvia([(ProcessoFinto(0), launcher.PRONTO)])
        self.assertEqual((codice, avviate), (0, ["1.0"]))
        self.assertEqual(launcher.leggi_manifest(self.manifest), ("1.0", "3.0"))

    def test_manifest_in_sola_lettura_il_ripiego_funziona_lo_stesso(self):
        """P0-3: installazione in Programmi, l'utente non può scrivere active.txt."""
        with patch.object(launcher, "scrivi_manifest", side_effect=PermissionError("accesso negato")):
            codice, avviate, _ = self.avvia([(ProcessoFinto(1), launcher.GUASTO),
                                            (ProcessoFinto(0), launcher.PRONTO)])
            self.assertEqual((codice, avviate), (0, ["2.0", "1.0"]))
            self.assertEqual(launcher.leggi_manifest(self.manifest), ("2.0", "1.0"))   # invariato
            # al giro dopo parte subito la versione buona, grazie al registro per utente
            codice, avviate, _ = self.avvia([(ProcessoFinto(0), launcher.PRONTO)])
            self.assertEqual((codice, avviate), (0, ["1.0"]))

    def test_registro_utente_non_scrivibile_non_blocca_l_avvio(self):
        with patch.object(launcher, "_salva_fallite", side_effect=None) as salva, \
             patch.object(launcher, "scrivi_manifest", side_effect=PermissionError("no")):
            codice, avviate, _ = self.avvia([(ProcessoFinto(1), launcher.GUASTO),
                                            (ProcessoFinto(0), launcher.PRONTO)])
        self.assertEqual((codice, avviate), (0, ["2.0", "1.0"]))
        self.assertTrue(salva.called)

    def test_scelta_esplicita_beta_dopo_ritorno_alla_stabile_riabilita_beta(self):
        # Simula le due operazioni del core 1.7.14: scarta la versione lasciata,
        # poi riscrive active.txt con quella scelta.
        percorso = launcher.cartella_utente() / "versioni_fallite.json"
        launcher.cartella_utente().mkdir(parents=True, exist_ok=True)
        percorso.write_text(json.dumps({"2.0": time.time() + launcher.MARGINE_S}), encoding="utf-8")
        time.sleep(0.03)
        launcher.scrivi_manifest(self.manifest, "1.0", "2.0")
        dati = launcher.leggi_fallite()
        dati["1.0"] = time.time() + launcher.MARGINE_S
        percorso.write_text(json.dumps(dati), encoding="utf-8")
        time.sleep(0.03)
        launcher.scrivi_manifest(self.manifest, "2.0", "1.0")
        codice, avviate, _ = self.avvia([(ProcessoFinto(0), launcher.PRONTO)])
        self.assertEqual((codice, avviate), (0, ["2.0"]))
        self.assertNotIn("2.0", launcher.leggi_fallite())

    def test_rientro_con_tempi_reali_usa_il_manifest(self):
        # Tempi realistici: la beta è stata lasciata un'ora fa; adesso l'utente la sceglie di nuovo e
        # active.txt viene riscritto con la beta in prima riga. Nel registro non c'è l'indizio della 1.7.14
        # (la versione lasciata non è segnata): deve bastare il manifest scritto dopo il segno.
        percorso = launcher.cartella_utente() / "versioni_fallite.json"
        launcher.cartella_utente().mkdir(parents=True, exist_ok=True)
        un_ora_fa = time.time() - 3600
        percorso.write_text(json.dumps({"2.0": un_ora_fa}), encoding="utf-8")
        os.utime(percorso, (un_ora_fa, un_ora_fa))
        # installata due ore fa (prima del segno): non conta come reinstallazione
        due_ore_fa = un_ora_fa - 3600
        exe = launcher.eseguibile_versione(self.radice, "2.0")
        for f in (exe, exe.parent / launcher.SEGNO_INSTALLAZIONE):
            if f.exists():
                os.utime(f, (due_ore_fa, due_ore_fa))
        self.assertTrue(launcher.da_evitare(self.radice, "2.0"))   # senza la scelta sarebbe evitata
        launcher.scrivi_manifest(self.manifest, "2.0", "1.0")
        codice, avviate, _ = self.avvia([(ProcessoFinto(0), launcher.PRONTO)])
        self.assertEqual((codice, avviate), (0, ["2.0"]))
        self.assertNotIn("2.0", launcher.leggi_fallite())

    def test_rientro_esplicito_con_manifest_non_scrivibile_usa_registro_utente(self):
        # Il core 1.7.14 marca la versione lasciata, ma active.txt resta invariato.
        percorso = launcher.cartella_utente() / "versioni_fallite.json"
        launcher.cartella_utente().mkdir(parents=True, exist_ok=True)
        percorso.write_text(json.dumps({"2.0": time.time() - 60}), encoding="utf-8")
        time.sleep(0.03)
        percorso.write_text(json.dumps({"2.0": time.time() - 60, "1.0": time.time() + launcher.MARGINE_S}),
                            encoding="utf-8")
        codice, avviate, _ = self.avvia([(ProcessoFinto(0), launcher.PRONTO)])
        self.assertEqual((codice, avviate), (0, ["2.0"]))
        self.assertNotIn("2.0", launcher.leggi_fallite())

    def test_guasto_automatico_resta_evitato_dopo_il_ripiego(self):
        codice, avviate, _ = self.avvia([(ProcessoFinto(1), launcher.GUASTO),
                                        (ProcessoFinto(0), launcher.PRONTO)])
        self.assertEqual((codice, avviate), (0, ["2.0", "1.0"]))
        self.assertEqual(launcher.leggi_manifest(self.manifest), ("1.0", "2.0"))
        self.assertIn("2.0", launcher.leggi_fallite())
        codice, avviate, _ = self.avvia([(ProcessoFinto(0), launcher.PRONTO)])
        self.assertEqual((codice, avviate), (0, ["1.0"]))

    def test_manifest_scritto_prima_del_segno_non_riabilita(self):
        launcher.scrivi_manifest(self.manifest, "2.0", "1.0")
        scritto_prima = self.manifest.stat().st_mtime
        dati = {"2.0": scritto_prima + launcher.MARGINE_S + 1}
        launcher.cartella_utente().mkdir(parents=True, exist_ok=True)
        (launcher.cartella_utente() / "versioni_fallite.json").write_text(json.dumps(dati), encoding="utf-8")
        codice, avviate, _ = self.avvia([(ProcessoFinto(0), launcher.PRONTO)])
        self.assertEqual((codice, avviate), (0, ["1.0"]))
        self.assertIn("2.0", launcher.leggi_fallite())

    def test_versione_fallita_si_riprova_se_reinstallata(self):
        launcher.segna_fallita("2.0")
        self.assertTrue(launcher.da_evitare(self.radice, "2.0"))
        # l'installer conserva la data originale dell'eseguibile: conta il segno «installata.txt»
        segno = self.radice / "versions" / "2.0" / launcher.SEGNO_INSTALLAZIONE
        segno.write_text("reinstallata", encoding="utf-8")
        futuro = time.time() + 60
        os.utime(segno, (futuro, futuro))
        self.assertFalse(launcher.da_evitare(self.radice, "2.0"))

    def test_eseguibile_con_data_vecchia_resta_evitato(self):
        """Come dopo l'installer: data dell'eseguibile = data della compilazione, nel passato."""
        exe = self.radice / "versions" / "2.0" / "MyCinema.exe"
        passato = time.time() - 86400
        os.utime(exe, (passato, passato))
        launcher.segna_fallita("2.0")
        self.assertTrue(launcher.da_evitare(self.radice, "2.0"))

    def test_registro_corrotto_viene_ignorato(self):
        launcher.cartella_utente().mkdir(parents=True)
        (launcher.cartella_utente() / "versioni_fallite.json").write_text("{rotto", encoding="utf-8")
        self.assertEqual(launcher.leggi_fallite(), {})
        (launcher.cartella_utente() / "versioni_fallite.json").write_text(json.dumps(["x"]), encoding="utf-8")
        self.assertEqual(launcher.leggi_fallite(), {})

    def test_successo_cancella_il_guasto_registrato(self):
        launcher.segna_fallita("2.0")
        os.utime(self.radice / "versions" / "2.0" / "MyCinema.exe", (time.time() + 60,) * 2)   # reinstallata
        self.avvia([(ProcessoFinto(0), launcher.PRONTO)])
        self.assertNotIn("2.0", launcher.leggi_fallite())

    def test_anche_la_precedente_si_guasta(self):
        codice, avviate, _ = self.avvia([(ProcessoFinto(1), launcher.GUASTO), (ProcessoFinto(1), launcher.GUASTO)])
        self.assertEqual((codice, avviate), (5, ["2.0", "1.0"]))

    def test_argomenti_passati_al_programma(self):
        visti = []

        def finto(comando, cartella, extra=None):
            visti.append(comando)
            return ProcessoFinto(0), launcher.PRONTO

        with patch.object(launcher, "radice_installazione", return_value=self.radice), \
             patch.object(launcher, "_avvia_e_attendi", side_effect=finto), \
             patch.object(launcher.sys, "argv", ["MyCinemaLauncher.exe", "--sfondo"]):
            launcher.main()
        self.assertEqual(visti[0][1:], ["--sfondo"])


class ProveProcessiVeri(Base):
    """_avvia_e_attendi con processi Python reali (stesso meccanismo del programma compilato)."""

    def programma(self, corpo):
        import uuid
        script = Path(self.tmp.name) / f"finto_{uuid.uuid4().hex}.py"
        script.write_text("import os, sys, time\nm = os.environ.get('MYCINEMA_LAUNCHER_READY')\n"
                          "def segnala(s):\n    open(m + '.tmp', 'w').write(s); os.replace(m + '.tmp', m)\n"
                          + textwrap.dedent(corpo), encoding="utf-8")
        return [sys.executable, str(script)]

    def test_ripiego_con_processi_reali_conserva_archivi_e_ripartenza(self):
        """F25.13: launcher recovery after a synthetic pre-readiness process failure."""
        self.versioni("2.0", "1.0")
        launcher.scrivi_manifest(self.manifest, "2.0", "1.0")
        dati = launcher.cartella_dati()
        profilo = dati / "profili" / "principale"
        profilo.mkdir(parents=True)
        (dati / "profili.json").write_text(json.dumps({
            "profili": [{"id": "principale", "dati_migrati": True}]
        }), encoding="utf-8")
        originale = b'{"sentinella": "archivio precedente"}'
        corrente = b'{"sentinella": "profilo corrente"}'
        (dati / "visti.json").write_bytes(originale)
        (profilo / "visti.json").write_bytes(corrente)
        fallimento = self.programma("raise SystemExit(3)\n")
        riuscita = self.programma(
            "from pathlib import Path\n"
            f"assert Path({str(dati / 'visti.json')!r}).read_bytes() == {corrente!r}\n"
            "assert sys.argv[1:] == ['--sfondo']\n"
            "segnala('pronto')\n"
        )
        self.assertNotEqual(fallimento[1], riuscita[1])
        avviate = []
        esiti = []

        def esegui(exe, argomenti, ambiente_extra=None):
            versione = exe.parent.name
            avviate.append((versione, ambiente_extra or {}))
            comando = fallimento if versione == "2.0" else riuscita
            processo, esito = launcher._avvia_e_attendi(
                [*comando, *argomenti], exe.parent, ambiente_extra, timeout=10
            )
            esiti.append((versione, esito, processo.wait(timeout=10)))
            return processo, esito

        with patch.object(launcher, "radice_installazione", return_value=self.radice), \
             patch.object(launcher, "_esegui", side_effect=esegui), \
             patch.object(launcher.sys, "argv", ["MyCinemaLauncher.exe", "--sfondo"]):
            self.assertEqual(launcher.main(), 0)
            self.assertEqual(launcher.main(), 0)
        self.assertEqual(avviate, [
            ("2.0", {}), ("1.0", {launcher.ENV_RIPIEGO: "2.0"}), ("1.0", {})
        ])
        self.assertEqual(esiti, [("2.0", launcher.GUASTO, 3),
                                 ("1.0", launcher.PRONTO, 0),
                                 ("1.0", launcher.PRONTO, 0)])
        self.assertEqual(launcher.leggi_manifest(self.manifest), ("1.0", "2.0"))
        self.assertIn("2.0", launcher.leggi_fallite())
        self.assertEqual((profilo / "visti.json").read_bytes(), corrente)
        self.assertEqual((dati / "visti.json").read_bytes(), corrente)
        copie = list(dati.glob("prima del ritorno */visti.json"))
        self.assertEqual(len(copie), 1)
        self.assertEqual(copie[0].read_bytes(), originale)
        segno = json.loads((dati / launcher.SEGNO_RITORNO).read_text(encoding="utf-8"))
        self.assertEqual((segno["da"], segno["a"]), ("2.0", "1.0"))
        self.assertFalse((dati / "visti.json.nuovo").exists())

    def test_pronto(self):
        p, esito = launcher._avvia_e_attendi(self.programma("segnala('pronto 2.0')\ntime.sleep(0.3)\n"),
                                             self.tmp.name, timeout=10)
        self.assertEqual(esito, launcher.PRONTO)
        p.wait()

    def test_istanza(self):
        p, esito = launcher._avvia_e_attendi(self.programma("segnala('istanza')\nos._exit(0)\n"),
                                             self.tmp.name, timeout=10)
        self.assertEqual(esito, launcher.ISTANZA)
        self.assertEqual(p.wait(), 0)

    def test_uscita_pulita_senza_segnale(self):
        _, esito = launcher._avvia_e_attendi(self.programma("sys.exit(0)\n"), self.tmp.name, timeout=10)
        self.assertEqual(esito, launcher.USCITO)

    def test_crash(self):
        p, esito = launcher._avvia_e_attendi(self.programma("raise SystemExit(3)\n"), self.tmp.name, timeout=10)
        self.assertEqual((esito, p.returncode), (launcher.GUASTO, 3))

    def test_avvio_lento_non_viene_interrotto(self):
        """P0-5: oltre il timeout il programma continua (es. migrazione) e alla fine risulta pronto."""
        inizio = time.monotonic()
        p, esito = launcher._avvia_e_attendi(self.programma("time.sleep(2.0)\nsegnala('pronto')\n"),
                                             self.tmp.name, timeout=0.5)
        self.assertEqual(esito, launcher.PRONTO)
        self.assertGreaterEqual(time.monotonic() - inizio, 1.9)
        self.assertEqual(p.wait(), 0)
        log = (launcher.cartella_utente() / "launcher.log").read_text(encoding="utf-8")
        self.assertIn("avvio lento", log)

    def test_eseguibile_inesistente(self):
        p, esito = launcher._avvia_e_attendi([str(Path(self.tmp.name) / "manca.exe")], self.tmp.name, timeout=1)
        self.assertEqual((p, esito), (None, launcher.NON_AVVIATO))

    def test_ambiente_figlio(self):
        out = Path(self.tmp.name) / "env.txt"
        corpo = (f"open(r'{out}', 'w').write(os.environ.get('MYCINEMA_LAUNCHER_FALLBACK', '-'))\n"
                 "segnala('pronto')\n")
        with patch.dict(os.environ, {launcher.ENV_RIPIEGO: "vecchio"}):
            p, _ = launcher._avvia_e_attendi(self.programma(corpo), self.tmp.name, timeout=10)
            p.wait()
        self.assertEqual(out.read_text(), "-")   # non eredita un ripiego di un giro precedente
        p, _ = launcher._avvia_e_attendi(self.programma(corpo), self.tmp.name, {launcher.ENV_RIPIEGO: "2.0"},
                                         timeout=10)
        p.wait()
        self.assertEqual(out.read_text(), "2.0")


if __name__ == "__main__":
    unittest.main()
