"""App di MyCinema per la TV: collegamento con un codice da confermare sul PC, e accesso ai video.

L'app gira dentro la TV e non è una pagina servita da questo PC: niente cookie, quindi la sessione viaggia in
un'intestazione che un sito qualsiasi non può né leggere né aggiungere. Il lettore della TV non manda intestazioni:
per video e locandine c'è un «biglietto» nell'indirizzo, che apre solo quelli e vale finché vale la sessione."""
import hashlib
import hmac
import re
import secrets
import threading
import time

ATTESA_S = 10 * 60      # quanto resta valido un codice
MASSIMO = 5             # richieste aperte insieme, da tutta la rete
CON_BIGLIETTO = ("/img", "/api/anteprima", "/api/sottotitolo", "/api/scarica", "/api/video/flusso", "/api/video/flusso.m3u8", "/api/video/risorsa")


class Collegamenti:
    def __init__(self):
        self._blocco = threading.Lock()
        self._aperte = {}   # impronta del segreto → richiesta
        self._chiave = secrets.token_bytes(32)

    def _pulisci(self):
        ora = time.monotonic()
        self._aperte = {k: r for k, r in self._aperte.items() if ora - r["quando"] < ATTESA_S}

    def chiedi(self, nome, indirizzo):
        """La TV chiede di entrare: (codice da mostrare, segreto per sapere com'è finita); None se sono troppe."""
        with self._blocco:
            self._pulisci()
            # La stessa TV che ricomincia non deve lasciare in giro il codice di prima.
            self._aperte = {k: r for k, r in self._aperte.items() if r["indirizzo"] != indirizzo}
            if len(self._aperte) >= MASSIMO:
                return None
            usati = {r["codice"] for r in self._aperte.values()}
            codice = next(c for c in iter(lambda: f"{secrets.randbelow(9000) + 1000}", None) if c not in usati)
            segreto = secrets.token_urlsafe(24)
            nome = re.sub(r"[^\w .,()+-]", "", str(nome or "")).strip()[:40] or "TV"
            self._aperte[hashlib.sha256(segreto.encode()).hexdigest()] = {
                "codice": codice, "nome": nome, "indirizzo": indirizzo, "quando": time.monotonic(), "esito": None}
            return codice, segreto

    def elenco(self):
        with self._blocco:
            self._pulisci()
            return [{"codice": r["codice"], "nome": r["nome"]} for r in self._aperte.values() if r["esito"] is None]

    def decidi(self, codice, consenti, crea_sessione):
        """Sul PC: True se la richiesta c'era ancora. La sessione nasce solo adesso."""
        with self._blocco:
            self._pulisci()
            r = next((r for r in self._aperte.values() if r["codice"] == str(codice) and r["esito"] is None), None)
            if r is None:
                return False
            r["esito"] = crea_sessione(r["nome"]) if consenti else ""
            return True

    def esito(self, segreto):
        """Alla TV: {"stato": "attesa" | "rifiutata" | "scaduta" | "ok", "sessione"}. La sessione si ritira una volta."""
        impronta = hashlib.sha256(str(segreto or "").encode()).hexdigest()
        with self._blocco:
            self._pulisci()
            r = self._aperte.get(impronta)
            if r is None:
                return {"stato": "scaduta"}
            if r["esito"] is None:
                return {"stato": "attesa"}
            del self._aperte[impronta]
            return {"stato": "ok", "sessione": r["esito"]} if r["esito"] else {"stato": "rifiutata"}

    # ---------------------------------------------------------------- biglietti
    def biglietto(self, impronta_sessione):
        return hmac.new(self._chiave, impronta_sessione.encode(), hashlib.sha256).hexdigest()

    def di_chi(self, biglietto, impronte_valide):
        """La sessione a cui è stato dato il biglietto; vuoto se non vale."""
        return next((i for i in impronte_valide if hmac.compare_digest(str(biglietto or "").encode(), self.biglietto(i).encode())), "")


def gettone(intestazione):
    """Il valore di «Authorization: Bearer …», vuoto se manca o è di un'altra forma."""
    m = re.fullmatch(r"Bearer ([\w-]{20,100})", str(intestazione or "").strip())
    return m.group(1) if m else ""
