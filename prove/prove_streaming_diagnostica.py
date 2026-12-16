"""Prove mirate della diagnostica Windows Firewall per Jellyfin."""
import subprocess
import unittest
from unittest.mock import patch

from core import streaming


class ProveDiagnosticaFirewall(unittest.TestCase):
    def test_timeout_consentito_per_le_regole_firewall_windows(self):
        with patch("core.streaming._ps", return_value="[]") as ps:
            streaming.diagnostica_firewall("Privata")
        ps.assert_called_once()
        self.assertEqual(ps.call_args.kwargs["timeout"], 20)

    def test_timeout_powershell_non_interrompe_la_diagnostica(self):
        errore = subprocess.TimeoutExpired("powershell", 20)
        with patch("core.streaming._ps", side_effect=errore):
            risultato = streaming.diagnostica_firewall("Privata")
        self.assertEqual(risultato, {"stato": "non_verificabile"})


if __name__ == "__main__":
    unittest.main()
