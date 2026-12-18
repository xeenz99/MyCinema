"""Reset manuali e nuove visioni: registri temporanei, nessun accesso a Jellyfin."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core import visti, catalogo

class ProveResetVisti(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        for p in (patch.object(visti, "_file", return_value=str(Path(self.temp.name) / "visti.json")),
                  patch("core.identificazioni.indice_gruppi_serie", return_value={}),
                  patch.object(visti, "nome_serie", side_effect=lambda voce: voce["serie"])):
            p.start()
            self.addCleanup(p.stop)
        self.nome = "Serie finta"
        self.k = catalogo.chiave(self.nome)

    def voce(self, ep, data):
        return {"tipo": "episodio", "serie": self.nome, "stagione": 1, "episodio": ep,
                "ultima_visione": data, "data": "2026-12-17"}

    def reset(self, ep):
        visti.segna(self.nome, 1, ep, False)
        d = visti.carica()
        d["tolti_quando"][self.k]["1x"+str(ep)] = "2026-12-17T12:00:00+00:00"
        visti.salva(d)

    def test_reset_stesso_giorno_vecchio_e_nuovo(self):
        self.reset(1)
        self.reset(2)
        self.assertEqual(visti.unisci_jellyfin({"visti":[self.voce(1,"2026-12-17T11:59:59Z"),
                                                        self.voce(2,"2026-12-17T12:00:00Z")]}),0)
        self.assertEqual(visti.episodi_visti(visti.carica(),self.nome),set())
        self.assertEqual(visti.unisci_jellyfin({"visti":[self.voce(1,"2026-12-17T12:01:00Z")]}),1)
        self.assertEqual(visti.episodi_visti(visti.carica(),self.nome),{(1,1)})
        self.assertEqual(visti.carica()["tolti"][self.k],["1x2"])

    def test_legacy_e_date_incerte_conservati(self):
        d = visti.carica()
        d["tolti"][self.k] = ["1x1"]
        visti.salva(d)
        self.reset(2)
        from datetime import datetime, timezone
        with patch.object(visti, "datetime", wraps=datetime) as orologio:
            orologio.now.return_value = datetime(2026, 12, 17, 14, tzinfo=timezone.utc)
            self.assertEqual(visti.unisci_jellyfin({"visti":[self.voce(1,"2026-12-17T13:00:00Z"),
                                                            self.voce(2,"2026-12-17")]}),0)
        self.assertEqual(visti.episodi_visti(visti.carica(),self.nome),set())

    def test_legacy_si_sblocca_solo_dopo_la_migrazione(self):
        d = visti.carica()
        d["tolti"][self.k] = ["1x1", "1x2"]
        visti.salva(d)
        from datetime import datetime, timezone
        with patch.object(visti, "datetime", wraps=datetime) as orologio:
            orologio.now.return_value = datetime(2026, 12, 17, 14, tzinfo=timezone.utc)
            self.assertEqual(visti.unisci_jellyfin({"visti":[self.voce(1,"2026-12-17T13:59:59Z")]}),0)
        d = visti.carica()
        self.assertEqual(d["tolti_quando"][self.k]["1x1"], "2026-12-17T14:00:00+00:00")
        self.assertEqual(visti.unisci_jellyfin({"visti":[self.voce(1,"2026-12-17T14:01:00Z")]}),1)
        self.assertEqual(visti.episodi_visti(visti.carica(),self.nome),{(1,1)})
        self.assertEqual(visti.carica()["tolti"][self.k],["1x2"])

    def test_grafia_alias_riconosce_reset_del_gruppo(self):
        gruppo = {"principale": self.nome, "nomi": [self.nome, "Alias verificato"]}
        indice = {n: gruppo for n in gruppo["nomi"]}
        with patch("core.identificazioni.indice_gruppi_serie", return_value=indice):
            self.reset(1)
            vecchia = dict(self.voce(1, "2026-12-17T11:00:00Z"),
                           serie="ALIAS.VERIFICATO")
            nuova = dict(vecchia, ultima_visione="2026-12-17T13:00:00Z")
            self.assertEqual(visti.unisci_jellyfin({"visti": [vecchia]}), 0)
            self.assertEqual(visti.episodi_visti(visti.carica(), self.nome), set())
            self.assertEqual(visti.unisci_jellyfin({"visti": [nuova]}), 1)
            self.assertEqual(visti.episodi_visti(visti.carica(), self.nome), {(1, 1)})
            self.assertNotIn("1x1", visti.carica()["tolti"][self.k])

    def test_grafia_ambigua_non_associa_due_gruppi(self):
        a = {"principale": "Serie A", "nomi": ["Serie A", "Alias comune"]}
        b = {"principale": "Serie B", "nomi": ["Serie B", "Alias.comune"]}
        indice = {n: g for g in (a, b) for n in g["nomi"]}
        self.assertEqual(visti._nomi_verificati("ALIAS COMUNE", indice),
                         ("ALIAS COMUNE", ("ALIAS COMUNE",)))
        self.assertEqual(visti._nomi_verificati("Alias comune", indice),
                         ("Serie A", a["nomi"]))

    def test_reset_successivo_e_visto_manuale(self):
        self.reset(1)
        visti.unisci_jellyfin({"visti":[self.voce(1,"2026-12-17T13:00:00Z")]})
        self.reset(1)
        visti.segna(self.nome,1,1,True)
        d = visti.carica()
        self.assertEqual(visti.episodi_visti(d,self.nome),{(1,1)})
        self.assertNotIn("1x1",d["tolti_quando"][self.k])

    def test_riprese_obsolete_nascoste_anche_su_alias_senza_mutare_reset(self):
        gruppo = {"principale": self.nome, "nomi": [self.nome, "Alias verificato"]}
        indice = {n: gruppo for n in gruppo["nomi"]}
        with patch("core.identificazioni.indice_gruppi_serie", return_value=indice):
            self.reset(1)
            self.reset(2)
            d = visti.carica()
            d["tolti_quando"][self.k].pop("1x2")  # reset legacy senza orario
            vecchia = dict(self.voce(1, "2026-12-17T11:59:59Z"), serie="Alias verificato", posizione_s=30)
            uguale = dict(vecchia, ultima_visione="2026-12-17T12:00:00Z")
            incerta = dict(vecchia, ultima_visione=None)
            legacy = dict(vecchia, episodio=2, ultima_visione="2026-12-17T13:00:00Z")
            nuova = dict(vecchia, ultima_visione="2026-12-17T13:00:00Z")
            altro = dict(vecchia, episodio=3)
            attivita = {"continua": [vecchia, uguale, incerta, legacy, nuova, altro]}
            self.assertEqual(visti.voci_continua(attivita, d), [nuova, altro])
            self.assertEqual(d["tolti"][self.k], ["1x1", "1x2"])
            self.assertEqual(len(attivita["continua"]), 6)

    def test_aggiornamenti_non_sovrascrivono_registro_attivo_danneggiato(self):
        percorso = Path(self.temp.name) / "visti.json"
        for contenuto in (b'{"serie":', b'{"serie": []}', b'{"serie":{"x":{"episodi":[]}}}',
                          b'{"tolti":{"x":"1x1"}}'):
            with self.subTest(contenuto=contenuto):
                percorso.write_bytes(contenuto)
                operazioni = (
                    lambda: visti.unisci_jellyfin({"visti": [self.voce(1, "2026-12-17T13:00:00Z")]}),
                    lambda: visti.segna(self.nome, 1, 1),
                    lambda: visti.segna_episodi(self.nome, 1, [1, 2]),
                    lambda: visti.segna_film("Film finto"),
                    lambda: visti.togli_da_jellyfin(None, self.nome, 1, 1),
                )
                for operazione in operazioni:
                    with self.assertRaises(ValueError):
                        operazione()
                    self.assertEqual(percorso.read_bytes(), contenuto)

    def test_marcatura_stagione_conserva_storico_e_reset_altri_episodi(self):
        self.reset(3)
        visti.segna("Altra serie", 1, 9)
        visti.segna_film("Film finto", data="2026-12-17")
        with patch.object(visti, "salva", wraps=visti.salva) as salva:
            visti.segna_episodi(self.nome, 1, [1, 2])
            salva.assert_called_once()
        d = visti.carica()
        self.assertEqual(visti.episodi_visti(d, self.nome), {(1, 1), (1, 2)})
        self.assertEqual(visti.episodi_visti(d, "Altra serie"), {(1, 9)})
        self.assertEqual(d["tolti"][self.k], ["1x3"])
        self.assertEqual(d["film"][catalogo.chiave("Film finto")]["data"], "2026-12-17")

    def test_titoli_di_coda_non_ripristinano_una_visione_precedente_al_reset(self):
        from core import streaming
        self.reset(1)
        vecchia = dict(self.voce(1, "2026-12-17T11:59:59Z"), id="vecchia", posizione_s=290)
        nuova = dict(vecchia, id="nuova", ultima_visione="2026-12-17T13:00:00Z")
        with patch.object(streaming, "inizio_titoli_coda", return_value=300), \
                patch.object(streaming, "segna_visto", return_value=True) as segna:
            self.assertEqual(streaming.visti_ai_titoli_di_coda({"continua": [vecchia, nuova]}, lambda *_: None), 1)
            segna.assert_called_once_with("nuova")
        self.assertEqual(visti.carica()["tolti"][self.k], ["1x1"])

    def test_chiusura_player_non_marca_visto_dopo_reset_piu_recente(self):
        import time
        from core import streaming
        self.reset(1)
        for data, atteso in (("2026-12-17T11:59:59Z", False), ("2026-12-17T13:00:00Z", True)):
            with self.subTest(data=data):
                voce = {"Id": "episodio", "Type": "Episode", "SeriesName": self.nome,
                        "ParentIndexNumber": 1, "IndexNumber": 1,
                        "UserData": {"PlaybackPositionTicks": 2_900_000_000, "LastPlayedDate": data}}
                richieste = []

                def rete(metodo, percorso, **_):
                    richieste.append((metodo, percorso))
                    if len(richieste) == 1:
                        return {"Items": [voce]}
                    return {"Items": [], "TotalRecordCount": 0}

                with patch.object(streaming, "_richiesta_vera", side_effect=rete), \
                        patch.object(streaming, "inizio_titoli_coda", return_value=300):
                    esito = streaming.attivita_dopo_player("http://127.0.0.1:9", "account", "prova",
                                                           time.monotonic() + 2, "episodio", lambda: True)
                self.assertIsNotNone(esito)
                post = [percorso for metodo, percorso in richieste if metodo == "POST"]
                self.assertEqual(post, ["/Users/account/PlayedItems/episodio"] if atteso else [])
        self.assertEqual(visti.carica()["tolti"][self.k], ["1x1"])

    def test_marcature_accodate_rispettano_l_ultimo_reset_o_visto_locale(self):
        from types import SimpleNamespace
        from core import streaming
        voce = {"tipo": "episodio", "serie": self.nome, "stagione": 1, "episodio": 1}
        lavori = []

        def accoda(target, **_):
            return SimpleNamespace(start=lambda: lavori.append(target))

        with patch.object(visti.threading, "Thread", side_effect=accoda), \
                patch.object(streaming.profili, "contesto_attivo", return_value=("profilo-prova", 1)), \
                patch.object(streaming.profili, "id_attivo", return_value="profilo-prova"), \
                patch.object(streaming, "token_attivo", return_value="token"), \
                patch.object(streaming, "in_esecuzione", return_value=True), \
                patch.object(streaming, "_id_di", return_value="episodio"), \
                patch.object(streaming, "segna_visto", return_value=True) as visto, \
                patch.object(streaming, "segna_non_visto", return_value=True) as non_visto:
            visti.segna(self.nome, 1, 1, True)
            visti.rifletti([voce], True)
            visti.segna(self.nome, 1, 1, False)
            visti.rifletti([voce], False)
            lavori[1]()
            lavori[0]()
            visto.assert_not_called()
            non_visto.assert_called_once_with("episodio")

            visti.segna(self.nome, 1, 1, False)
            visti.rifletti([voce], False)
            visti.segna(self.nome, 1, 1, True)
            visti.rifletti([voce], True)
            lavori[3]()
            lavori[2]()
            visto.assert_called_once_with("episodio")
            non_visto.assert_called_once_with("episodio")

if __name__ == "__main__":
    unittest.main()
