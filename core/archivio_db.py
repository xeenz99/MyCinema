"""Archivio dei dati scaricati (TVmaze, TMDB) in un piccolo database SQLite invece che in grandi file JSON.

Prima ogni salvataggio riscriveva per intero file da qualche MB e ogni lettura li ricaricava tutti. Qui si
legge solo la voce che serve e si scrive solo quello che è cambiato.

Si usa come un dizionario:
    cache = archivio("tmdb")
    cache[chiave] = {...}
    cache.salva()
"""
import json
import logging
import os
import sqlite3
import threading
from collections import OrderedDict
from collections.abc import MutableMapping

from core import android

_blocco = threading.RLock()
_conn = None
_aperti = {}
MAX_VOCI_MEMORIA = 5000


def _file():
    return os.path.join(android.cartella_dati(crea=False), "mycinema.db")


_percorso = None
_tabelle = set()


def _salva_e_chiudi_connessione_corrente():
    """Salva le cache pendenti prima di abbandonare il database corrente."""
    global _conn, _percorso
    c = _conn
    if c is None:
        return
    # Non passare da Archivio.salva(): _connessione() sta già gestendo un
    # cambio percorso e deve completare il salvataggio sulla vecchia connessione.
    for archivio_aperto in tuple(_aperti.values()):
        if not archivio_aperto._sporchi and not archivio_aperto._tolti:
            continue
        with c:
            c.executemany(
                f"INSERT OR REPLACE INTO {archivio_aperto.tab} (k, v) VALUES (?, ?)",
                ((k, json.dumps(v, ensure_ascii=False))
                 for k, v in archivio_aperto._sporchi.items()),
            )
            c.executemany(
                f"DELETE FROM {archivio_aperto.tab} WHERE k = ?",
                ((k,) for k in archivio_aperto._tolti),
            )
        archivio_aperto._letti.update(archivio_aperto._sporchi)
        archivio_aperto._limita_letti()
        archivio_aperto._sporchi.clear()
        archivio_aperto._tolti.clear()
    checkpoint = c.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    if checkpoint and checkpoint[0] != 0:
        raise RuntimeError(f"Checkpoint SQLite occupato durante il cambio percorso: {checkpoint}")
    c.close()
    _conn = None
    _percorso = None
    _tabelle.clear()


def _connessione():
    global _conn, _percorso
    percorso = _file()
    if _conn is not None and _percorso != percorso:   # la cartella dei dati è cambiata
        # Le cache possono contenere scritture non ancora persistite: non
        # chiudere né svuotare la vecchia connessione prima di averle salvate.
        _salva_e_chiudi_connessione_corrente()
    if _conn is None:
        os.makedirs(os.path.dirname(os.path.abspath(percorso)), exist_ok=True)
        _conn = sqlite3.connect(percorso, check_same_thread=False, timeout=30)
        _percorso = percorso
        _tabelle.clear()
        try:
            _conn.execute("PRAGMA journal_mode=WAL")
            _conn.execute("PRAGMA synchronous=NORMAL")
        except sqlite3.DatabaseError:
            pass
    return _conn


class Archivio(MutableMapping):
    def __init__(self, nome, vecchio_json=None):
        self.tab = "a_" + "".join(c for c in nome if c.isalnum())
        self._letti = OrderedDict()  # cache LRU delle voci lette
        self._sporchi = {}    # voci cambiate, da scrivere
        self._tolti = set()
        self._json = vecchio_json
        with _blocco:
            self._c()

    def _c(self):
        """La connessione, con la tabella pronta (anche se nel frattempo la cartella dei dati è cambiata)."""
        c = _connessione()
        if getattr(self, "_conn_vista", None) is not c:   # database nuovo: quello che ricordavo non vale più
            self._conn_vista = c
            self._letti.clear()
        if self.tab not in _tabelle:
            c.execute(f"CREATE TABLE IF NOT EXISTS {self.tab} (k TEXT PRIMARY KEY, v TEXT NOT NULL)")
            c.commit()
            _tabelle.add(self.tab)
            if self._json:
                self._importa(os.path.join(os.path.dirname(_file()), os.path.basename(self._json)))
        return c

    def _importa(self, percorso):
        """La prima volta porta dentro il vecchio file JSON e lo mette da parte."""
        if not os.path.isfile(percorso):
            return
        c = _connessione()
        if c.execute(f"SELECT 1 FROM {self.tab} LIMIT 1").fetchone():
            return
        try:
            with open(percorso, encoding="utf-8") as f:
                dati = json.load(f)
        except (OSError, ValueError):
            dati = {}
        if isinstance(dati, dict) and dati:
            c.executemany(f"INSERT OR REPLACE INTO {self.tab} (k, v) VALUES (?, ?)",
                          ((str(k), json.dumps(v, ensure_ascii=False)) for k, v in dati.items()))
            c.commit()
        try:
            os.replace(percorso, percorso + ".importato")
        except OSError:
            pass

    # ------------------------------------------------------------------ dizionario
    def __getitem__(self, k):
        k = str(k)
        with _blocco:
            c = self._c()
            if k in self._sporchi:
                return self._sporchi[k]
            if k in self._tolti:
                raise KeyError(k)
            if k in self._letti:
                self._letti.move_to_end(k)
                return self._letti[k]
            r = c.execute(f"SELECT v FROM {self.tab} WHERE k = ?", (k,)).fetchone()
            if r is None:
                raise KeyError(k)
            v = json.loads(r[0])
            self._letti[k] = v
            self._limita_letti()
            return v

    def _limita_letti(self):
        while len(self._letti) > MAX_VOCI_MEMORIA:
            self._letti.popitem(last=False)

    def __setitem__(self, k, v):
        k = str(k)
        with _blocco:
            self._c()
            self._sporchi[k] = v
            self._tolti.discard(k)
            self._letti.pop(k, None)

    def __delitem__(self, k):
        k = str(k)
        with _blocco:
            if k not in self:
                raise KeyError(k)
            self._sporchi.pop(k, None)
            self._letti.pop(k, None)
            self._tolti.add(k)

    def __contains__(self, k):
        try:
            self[k]
            return True
        except KeyError:
            return False

    def _chiavi(self):
        with _blocco:
            su_disco = {r[0] for r in self._c().execute(f"SELECT k FROM {self.tab}")}
            return sorted((su_disco | set(self._sporchi)) - self._tolti)

    def __iter__(self):
        return iter(self._chiavi())

    def __len__(self):
        return len(self._chiavi())

    # ------------------------------------------------------------------ salvataggio
    def salva(self):
        with _blocco:
            if not self._sporchi and not self._tolti:
                return 0
            c = self._c()
            n = len(self._sporchi) + len(self._tolti)
            # Le scritture correlate devono essere un'unica transazione:
            # se una voce non è serializzabile o SQLite segnala un errore,
            # nessuna modifica parziale deve restare in attesa di un commit futuro.
            with c:
                c.executemany(f"INSERT OR REPLACE INTO {self.tab} (k, v) VALUES (?, ?)",
                              ((k, json.dumps(v, ensure_ascii=False)) for k, v in self._sporchi.items()))
                c.executemany(f"DELETE FROM {self.tab} WHERE k = ?", ((k,) for k in self._tolti))
            self._letti.update(self._sporchi)
            self._limita_letti()
            self._sporchi.clear()
            self._tolti.clear()
            return n


def archivio(nome, vecchio_json=None):
    """Lo stesso archivio per tutto il programma (così le modifiche non salvate non si perdono tra le pagine)."""
    with _blocco:
        if nome not in _aperti:
            _aperti[nome] = Archivio(nome, vecchio_json)
        return _aperti[nome]

def verifica_integrita():
    """Controlla l'integrità strutturale del database SQLite, includendo il WAL.

    Restituisce sempre un esito esplicito; non ripara né modifica i dati.
    """
    with _blocco:
        try:
            righe = _connessione().execute("PRAGMA integrity_check").fetchall()
            dettagli = [r[0] for r in righe]
            return {"ok": dettagli == ["ok"], "dettagli": dettagli}
        except sqlite3.DatabaseError as exc:
            return {"ok": False, "dettagli": [f"{type(exc).__name__}: {exc}"]}


def salva_tutti():
    """Salva tutte le cache SQLite aperte e verifica il database prima della chiusura."""
    with _blocco:
        risultati = {}
        for nome, archivio_aperto in tuple(_aperti.items()):
            try:
                risultati[nome] = {"ok": True, "modifiche": archivio_aperto.salva()}
            except Exception as exc:
                risultati[nome] = {"ok": False, "errore": f"{type(exc).__name__}: {exc}"}
                logging.exception("salvataggio archivio SQLite %s", nome)
        if any(not esito["ok"] for esito in risultati.values()):
            return {"ok": False, "archivi": risultati, "integrita": None}
        integrita = verifica_integrita()
        return {"ok": bool(integrita.get("ok")), "archivi": risultati, "integrita": integrita}


def chiudi():
    """Salva, checkpointa e chiude SQLite prima di sostituire il database."""
    global _conn, _percorso
    with _blocco:
        # Non perdere modifiche ancora presenti nelle cache Python.
        esito = salva_tutti()
        if not esito.get("ok"):
            raise RuntimeError(f"Impossibile chiudere SQLite in sicurezza: {esito}")
        if _conn is not None:
            # Porta i dati dal WAL al database principale prima di copiarlo o sostituirlo.
            checkpoint = _conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            if checkpoint and checkpoint[0] != 0:
                raise RuntimeError(f"Checkpoint SQLite occupato: {checkpoint}")
            _conn.close()
        _conn = None
        _percorso = None
        # I chiamanti possono conservare un riferimento alla stessa cache durante un ripristino.
        # Teniamo registrato l'oggetto, ma scartiamo tutto ciò che apparteneva alla vecchia connessione.
        for archivio_aperto in _aperti.values():
            archivio_aperto._letti.clear()
            archivio_aperto._conn_vista = None
        _tabelle.clear()
