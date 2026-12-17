"""Prove dell'autenticazione Jellyfin associata ai profili."""
import base64
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import credenziali, impostazioni, profili, streaming, visti


class ProveAutenticazioneProfili(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.patch_dati = patch("core.android.cartella_dati", return_value=self.temp.name)
        self.patch_dati.start()
        self.patch_proteggi = patch.object(credenziali, "_proteggi",
                                           side_effect=lambda dati: b"ENC:" + base64.b64encode(dati))
        self.patch_decifra = patch.object(credenziali, "_decifra",
                                          side_effect=lambda dati: base64.b64decode(dati[4:]))
        self.patch_proteggi.start()
        self.patch_decifra.start()
        self.patch_richiesta = patch("core.streaming._richiesta")
        self.richiesta = self.patch_richiesta.start()
        self.richiesta.side_effect = self.rispondi

    def tearDown(self):
        self.patch_richiesta.stop()
        self.patch_decifra.stop()
        self.patch_proteggi.stop()
        self.patch_dati.stop()
        self.temp.cleanup()

    def rispondi(self, metodo, percorso, corpo=None, token=None, timeout=30):
        if percorso == "/Users/AuthenticateByName":
            return {"AccessToken": "token-test", "User": {"Id": "jf-user-1"}}
        if percorso == "/Users/Me":
            return {"Id": "jf-user-1", "Name": "alice"}
        raise AssertionError(f"Richiesta inattesa: {metodo} {percorso}")

    def test_identita_non_viene_attribuita_al_profilo_attivato_durante_la_rete(self):
        secondo = profili.crea("Secondo", "account-secondo", "utente-secondo")
        impostazioni.salva({"jellyfin_token": "token-principale"})

        def cambia_profilo(_metodo, _percorso, **_):
            profili.imposta_attivo(secondo["id"])
            return {"Id": "account-principale", "Name": "utente-principale"}

        with patch.object(streaming, "_richiesta_vera", side_effect=cambia_profilo):
            with self.assertRaisesRegex(RuntimeError, "cambiato durante la verifica"):
                streaming._id_utente("token-principale")
        per_id = {v["id"]: v for v in profili.elenco()}
        self.assertIsNone(per_id["principale"]["jellyfin_id"])
        self.assertEqual(per_id[secondo["id"]]["jellyfin_id"], "account-secondo")

    def test_rifiuta_la_credenziale_cambiata_durante_la_verifica(self):
        impostazioni.salva({"jellyfin_token": "token-principale"})

        def cambia_credenziale(_metodo, _percorso, **_):
            impostazioni.imposta("jellyfin_token", "token-nuovo")
            return {"Id": "account-principale", "Name": "utente-principale"}

        with patch.object(streaming, "_richiesta_vera", side_effect=cambia_credenziale):
            with self.assertRaisesRegex(RuntimeError, "cambiato durante la verifica"):
                streaming._id_utente("token-principale")
        self.assertIsNone(profili.attivo()["jellyfin_id"])

    def test_verifica_legacy_associa_solo_il_profilo_di_origine(self):
        impostazioni.salva({"jellyfin_token": "token-principale"})
        with patch.object(streaming, "_richiesta_vera", return_value={"Id": "account-principale"}) as rete:
            self.assertEqual(streaming._id_utente("token-principale"), "account-principale")
        self.assertEqual(profili.attivo()["jellyfin_id"], "account-principale")
        rete.assert_called_once_with("GET", "/Users/Me", token="token-principale", timeout=10,
                                     server=streaming.INDIRIZZO)

    def test_marcatura_accodata_non_usa_il_profilo_subentrato(self):
        secondo = profili.crea("Secondo", "account-secondo", "utente-secondo")
        impostazioni.salva({"jellyfin_token": "token-principale"})
        voce = {"tipo": "episodio", "serie": "Serie di prova", "stagione": 1, "episodio": 1}
        with patch("core.visti.threading.Thread") as thread, \
                patch.object(streaming, "_id_di") as cerca, \
                patch.object(streaming, "_richiesta_vera") as rete:
            visti.rifletti([voce], False)
            thread.return_value.start.assert_called_once()
            profili.imposta_attivo(secondo["id"])
            thread.call_args.kwargs["target"]()
        cerca.assert_not_called()
        rete.assert_not_called()

    def test_marcatura_invia_una_richiesta_al_solo_account_originale(self):
        impostazioni.salva({"jellyfin_token": "token-principale"})
        contesto = streaming.contesto_visti()
        voce = {"tipo": "episodio", "serie": "Serie di prova", "stagione": 1, "episodio": 1}
        with patch.object(streaming, "in_esecuzione", return_value=True), \
                patch.object(streaming, "_id_di", return_value="episodio") as cerca, \
                patch.object(streaming, "_id_utente", return_value="account") as identita, \
                patch.object(streaming, "_richiesta_vera") as rete:
            self.assertEqual(streaming.rifletti_visto([voce], False, contesto=contesto), 1)
        cerca.assert_called_once_with(voce, chiave_attesa=contesto[0])
        identita.assert_called_once_with("token-principale")
        rete.assert_called_once_with("DELETE", "/Users/account/PlayedItems/episodio", token="token-principale",
                                     timeout=10, server=streaming.INDIRIZZO)

    def test_autenticazione_verifica_identita_e_salva_segreti_cifrati(self):
        esito = streaming.autentica_profilo("alice", "password-segreta")
        self.assertEqual(esito["id"], "jf-user-1")
        self.assertEqual(profili.attivo()["jellyfin_id"], "jf-user-1")
        self.assertEqual(streaming.token_attivo(), "token-test")
        archivio = Path(self.temp.name, "credenziali", "principale.dpapi").read_bytes()
        self.assertNotIn(b"password-segreta", archivio)
        self.assertNotIn(b"token-test", archivio)
        self.assertNotIn("jellyfin_token", impostazioni.carica())
        self.assertNotIn("jellyfin_password", impostazioni.carica())

    def test_rifiuta_id_diversi_tra_risposta_e_utente_corrente(self):
        self.richiesta.side_effect = lambda metodo, percorso, corpo=None, token=None, timeout=30: (
            {"AccessToken": "token-test", "User": {"Id": "jf-user-1"}}
            if percorso == "/Users/AuthenticateByName" else {"Id": "jf-user-diverso", "Name": "alice"})
        with self.assertRaises(RuntimeError):
            streaming.autentica_profilo("alice", "password-segreta")
        self.assertFalse(Path(self.temp.name, "credenziali", "principale.dpapi").exists())
        self.assertIsNone(profili.attivo()["jellyfin_id"])

    def test_rifiuta_account_gia_associato_a_un_altro_profilo(self):
        profili.crea("Secondo", "jf-user-1", "alice")
        with self.assertRaises(ValueError):
            streaming.autentica_profilo("alice", "password-segreta", "principale")
        self.assertFalse(Path(self.temp.name, "credenziali", "principale.dpapi").exists())

    def test_migra_token_legacy_solo_dopo_verifica_identita(self):
        impostazioni.salva({"jellyfin_token": "token-legacy", "jellyfin_password": "password-legacy",
                            "jellyfin_utente": "alice"})
        self.assertEqual(streaming.migra_credenziali_legacy(), "token-legacy")
        self.assertEqual(streaming.token_attivo(), "token-legacy")
        self.assertEqual(profili.attivo()["jellyfin_id"], "jf-user-1")
        nuove = impostazioni.carica()
        self.assertNotIn("jellyfin_token", nuove)
        self.assertNotIn("jellyfin_password", nuove)
        self.assertTrue(Path(self.temp.name, "credenziali", "principale.dpapi").is_file())

    def test_crea_nuovo_profilo_solo_dopo_autenticazione_verificata(self):
        voce = streaming.crea_profilo_autenticato("Profilo Alice", "alice", "password-segreta")
        self.assertEqual(voce["jellyfin_id"], "jf-user-1")
        self.assertNotEqual(voce["id"], "principale")
        archivio = credenziali.carica(voce["id"])
        self.assertEqual(archivio["token"], "token-test")
        self.assertEqual(archivio["jellyfin_id"], "jf-user-1")
        self.assertEqual(profili.id_attivo(), "principale")

    def test_creazione_profilo_rifiuta_account_gia_usato(self):
        profili.aggiorna_identita("principale", "jf-user-1", "alice")
        with self.assertRaises(ValueError):
            streaming.crea_profilo_autenticato("Duplicato", "alice", "password-segreta")
        self.assertEqual(len(profili.elenco()), 1)

    def test_rimuove_i_segreti_legacy_se_esiste_gia_larchivio_cifrato(self):
        profili.aggiorna_identita("principale", "jf-user-1", "alice")
        credenziali.salva("principale", {"utente": "alice", "password": "pw",
                                         "token": "token-test", "jellyfin_id": "jf-user-1"})
        impostazioni.salva({"jellyfin_token": "token-legacy", "jellyfin_password": "password-legacy",
                            "jellyfin_id": "jf-user-1"})
        self.assertEqual(streaming.migra_credenziali_legacy(), "token-test")
        self.assertEqual(streaming.token_attivo(), "token-test")
        nuove = impostazioni.carica()
        self.assertNotIn("jellyfin_token", nuove)
        self.assertNotIn("jellyfin_password", nuove)
        self.assertNotIn("jellyfin_id", nuove)
        self.richiesta.assert_not_called()

    def test_disponibilita_token_non_esegue_chiamate_di_rete(self):
        self.assertFalse(streaming.token_disponibile())
        self.richiesta.assert_not_called()

    def test_verifica_e_completa_un_profilo_con_id_non_ancora_registrato(self):
        credenziali.salva("principale", {"utente": "alice", "password": "pw",
                                         "token": "token-test", "jellyfin_id": "jf-user-1"})
        self.assertEqual(streaming.token_attivo(), "token-test")
        self.assertIsNone(profili.attivo()["jellyfin_id"])
        self.assertEqual(streaming.migra_credenziali_legacy(), "token-test")
        self.assertEqual(profili.attivo()["jellyfin_id"], "jf-user-1")
        self.richiesta.assert_called_once_with("GET", "/Users/Me", token="token-test", timeout=10)

    def test_blocca_archivio_se_il_server_restituisce_un_id_diverso(self):
        credenziali.salva("principale", {"utente": "alice", "password": "pw",
                                         "token": "token-test", "jellyfin_id": "jf-altro"})
        with self.assertRaises(RuntimeError):
            streaming.migra_credenziali_legacy()
        self.assertIsNone(profili.attivo()["jellyfin_id"])

    def test_cambio_profilo_seleziona_il_token_cifrato_corrispondente(self):
        secondo = profili.crea("Secondo", "jf-user-2", "bob")
        credenziali.salva("principale", {"utente": "alice", "password": "pw",
                                         "token": "token-principale", "jellyfin_id": "jf-user-1"})
        credenziali.salva(secondo["id"], {"utente": "bob", "password": "pw2",
                                          "token": "token-secondo", "jellyfin_id": "jf-user-2"})
        profili.imposta_attivo(secondo["id"])
        self.assertEqual(streaming.token_attivo(), "token-secondo")

    def test_verifica_profilo_principale_migra_legacy_senza_cambiare_profilo_attivo(self):
        secondo = profili.crea("Secondo", "jf-user-2", "bob")
        profili.imposta_attivo(secondo["id"])
        impostazioni.salva({"jellyfin_token": "token-legacy", "jellyfin_password": "pw",
                            "jellyfin_utente": "alice"})
        self.assertTrue(streaming.verifica_profilo("principale"))
        self.assertEqual(profili.id_attivo(), secondo["id"])
        self.assertEqual(profili.carica()["profili"][0]["jellyfin_id"], "jf-user-1")
        self.assertTrue(credenziali.esiste("principale"))
        self.assertNotIn("jellyfin_token", impostazioni.carica())

    def test_non_riutilizza_il_token_legacy_del_principale_su_un_altro_profilo(self):
        secondo = profili.crea("Secondo", "jf-user-2", "bob")
        profili.imposta_attivo(secondo["id"])
        impostazioni.salva({"jellyfin_token": "token-principale"})
        self.richiesta.reset_mock()
        self.assertIsNone(streaming.token_attivo())
        self.richiesta.assert_not_called()
        self.assertFalse(Path(self.temp.name, "credenziali", secondo["id"] + ".dpapi").exists())


if __name__ == "__main__":
    unittest.main()
