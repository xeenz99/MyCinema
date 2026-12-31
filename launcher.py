"""Avviatore stabile di MyCinema: seleziona la versione attiva e ripiega su quella precedente.

Regole (vedi docs/ARCHITETTURA_BETA_ROLLBACK.md):
- si torna alla versione precedente SOLO se il programma termina con un errore prima di dirsi pronto;
- «MyCinema è già aperto» (segnale «istanza») e un'uscita pulita (codice 0) non sono guasti;
- un avvio lento non viene mai interrotto: potrebbe star migrando dati;
- se il manifest nell'installazione non è scrivibile (es. Programmi), la scelta resta valida lo stesso grazie a
  un registro per utente in %LOCALAPPDATA%\\MyCinema\\launcher.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

NOME_APP = "MyCinema.exe"
NOME_MANIFEST = "active.txt"
TIMEOUT_AVVIO = 35.0          # dopo questo tempo l'avvio è «lento»: si registra, ma il programma non si chiude
INTERVALLO = 0.25
ENV_PRONTO = "MYCINEMA_LAUNCHER_READY"
ENV_RIPIEGO = "MYCINEMA_LAUNCHER_FALLBACK"
ENV_TIMEOUT = "MYCINEMA_LAUNCHER_TIMEOUT"   # solo per le prove automatiche
LOG_MAX = 256 * 1024

PRONTO, ISTANZA, USCITO, GUASTO, NON_AVVIATO = "pronto", "istanza", "uscito", "guasto", "non_avviato"


def radice_installazione():
    return Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent


def cartella_utente():
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "MyCinema" / "launcher"


def _log(messaggio):
    """Registro per utente; non deve mai impedire l'avvio."""
    try:
        cartella = cartella_utente()
        cartella.mkdir(parents=True, exist_ok=True)
        log = cartella / "launcher.log"
        if log.is_file() and log.stat().st_size > LOG_MAX:
            os.replace(log, cartella / "launcher.log.1")
        with open(log, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + messaggio + "\n")
    except OSError:
        pass


def _nome_valido(valore):
    return not valore or valore == "legacy" or (Path(valore).name == valore and valore not in (".", ".."))


def leggi_manifest(percorso):
    """Restituisce (versione_attiva, versione_precedente), senza accettare percorsi arbitrari."""
    try:
        righe = Path(percorso).read_text(encoding="utf-8").splitlines()
    except OSError:
        return "", ""
    valori = [(r.strip()) for r in righe[:2]]
    while len(valori) < 2:
        valori.append("")
    if not all(_nome_valido(v) for v in valori):
        return "", ""
    return valori[0], valori[1]


def scrivi_manifest(percorso, attiva, precedente):
    """Aggiorna il manifest con sostituzione atomica. Solleva OSError se la cartella non è scrivibile."""
    if not (_nome_valido(attiva) and _nome_valido(precedente)):
        raise ValueError("Nome versione non valido")
    destinazione = Path(percorso)
    temporaneo = destinazione.with_name(destinazione.name + ".nuovo")
    try:
        temporaneo.write_text(f"{attiva}\n{precedente}\n", encoding="utf-8")
        os.replace(temporaneo, destinazione)
    except OSError:
        try:
            temporaneo.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def prova_scrivere_manifest(percorso, attiva, precedente):
    """Come scrivi_manifest, ma un errore di permessi non ferma l'avvio: restituisce True/False."""
    try:
        scrivi_manifest(percorso, attiva, precedente)
        return True
    except OSError as exc:
        _log(f"manifest non scrivibile ({exc}); uso il registro per utente")
        return False


# --------------------------------------------------------------------------- versioni che non partono (per utente)
def _file_fallite():
    return cartella_utente() / "versioni_fallite.json"


def leggi_fallite():
    try:
        dati = json.loads(_file_fallite().read_text(encoding="utf-8"))
        return {str(k): float(v) for k, v in dati.items() if _nome_valido(str(k))} if isinstance(dati, dict) else {}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def _salva_fallite(dati):
    try:
        cartella_utente().mkdir(parents=True, exist_ok=True)
        tmp = _file_fallite().with_name("versioni_fallite.json.nuovo")
        tmp.write_text(json.dumps(dati), encoding="utf-8")
        os.replace(tmp, _file_fallite())
    except OSError as exc:
        _log(f"registro versioni non scrivibile: {exc}")


def segna_fallita(versione):
    if versione:
        dati = leggi_fallite()
        dati[versione] = time.time()
        _salva_fallite(dati)


def segna_riuscita(versione):
    dati = leggi_fallite()
    if versione in dati:
        dati.pop(versione)
        _salva_fallite(dati)


SEGNO_INSTALLAZIONE = "installata.txt"   # scritto dall'installer a ogni installazione della versione
MARGINE_S = 2.0


def istante_installazione(exe):
    """Quando è stata installata (o reinstallata) la versione. L'installer conserva le date originali dei file,
    quindi conta soprattutto il segno che scrive accanto all'eseguibile."""
    istanti = []
    for percorso in (exe, exe.parent / SEGNO_INSTALLAZIONE):
        try:
            istanti.append(percorso.stat().st_mtime)
        except OSError:
            pass
    return max(istanti) if istanti else 0.0


def da_evitare(radice, versione, fallite=None):
    """Una versione fallita si evita finché qualcuno non la reinstalla (installata dopo il guasto)."""
    fallite = leggi_fallite() if fallite is None else fallite
    if versione not in fallite:
        return False
    exe = eseguibile_versione(radice, versione)
    return exe is None or istante_installazione(exe) <= fallite[versione] + MARGINE_S


def _riabilita_scelta_esplicita(manifest, versione, precedente, fallite):
    """Riabilita solo una versione scelta esplicitamente dopo il suo guasto.

    Percorso principale: active.txt in prima riga, riscritto dopo il segno
    (con il margine richiesto per evitare collisioni di timestamp).

    Compatibilità con i core precedenti: scarta_versione() registra il segno
    della versione che si lascia a time.time() + MARGINE_S e poi prova a
    scrivere active.txt. Se il manifest non è scrivibile, la versione scelta
    resta in prima riga ma il registro per utente contiene il segno della
    versione lasciata, riconoscibile perché è successivo all'mtime del JSON
    di MARGINE_S. segna_fallita() dell'avviatore, invece, registra l'istante
    reale e non produce questo indicatore.
    """
    if versione not in fallite:
        return False
    try:
        scritto = manifest.stat().st_mtime
    except OSError:
        scritto = 0.0
    esplicita_manifest = scritto > fallite[versione] + MARGINE_S

    esplicita_registro = False
    if precedente in fallite:
        try:
            aggiornato = _file_fallite().stat().st_mtime
            esplicita_registro = fallite[precedente] > aggiornato + (MARGINE_S / 2)
        except OSError:
            pass

    if not (esplicita_manifest or esplicita_registro):
        return False
    fallite.pop(versione, None)
    _salva_fallite(fallite)
    _log(f"{versione}: scelta esplicita successiva, rimuovo il precedente segno di errore")
    return True


def eseguibile_versione(radice, versione):
    if not versione:
        return None
    if versione == "legacy":   # vecchia installazione piatta: spostata dall'installer in versions\legacy
        spostata = radice / "versions" / "legacy" / NOME_APP
        base = spostata.parent if spostata.is_file() else radice
    else:
        base = radice / "versions" / versione
    candidato = base / NOME_APP
    try:
        candidato.resolve().relative_to(radice.resolve())
    except (OSError, ValueError):
        return None
    return candidato if candidato.is_file() else None


# --------------------------------------------------------------------------- dati leggibili dalla versione precedente
# Stesso elenco di core/percorsi_profili.FILE_PERSONALI (lo verifica prove_launcher).
FILE_PERSONALI = ("visti.json", "da_vedere.json", "pulizia_visti.json", "sonno.json", "tel_da_confermare.json",
                  "preferenze.json", "raccolta.json", "sincronizza.json", "riprese.json", "visioni.json", "coda.json", "giudizi.json", "andati_da_soli.json")
SEGNO_RITORNO = "ritorno_versione.json"


def cartella_dati():
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "MyCinema"


def esporta_dati_per_ripiego(da_versione, a_versione):
    """Prima di ripiegare: le versioni senza profili leggono gli archivi nella cartella dati, quindi ci copio quelli
    del profilo principale (gli originali vanno in «prima del ritorno <data>») e lascio il segno che la versione
    nuova userà per riprendere le modifiche fatte nel frattempo (core/rollback.riallinea_dopo_ritorno)."""
    radice = cartella_dati()
    try:
        registro = json.loads((radice / "profili.json").read_text(encoding="utf-8"))
        principale = next(v for v in registro["profili"] if v.get("id") == "principale")
    except (OSError, ValueError, KeyError, TypeError, StopIteration):
        return []
    if not principale.get("dati_migrati"):
        return []
    cartella = radice / "profili" / "principale"
    try:
        nomi = set(FILE_PERSONALI) | {p.name for p in cartella.glob("sync_*.json")}
    except OSError:
        return []
    # Segno provvisorio subito, come prima: se l'avviatore si interrompe a metà copia la versione nuova
    # sa comunque di dover riallineare (al massimo riprende copie identiche). Quello definitivo è più sotto.
    segno = radice / (SEGNO_RITORNO + ".nuovo")
    segno.write_text(json.dumps({"quando": time.time(), "da": da_versione, "a": a_versione}), encoding="utf-8")
    os.replace(segno, radice / SEGNO_RITORNO)
    copia = radice / ("prima del ritorno " + time.strftime("%Y-%m-%d %H.%M.%S"))
    copiati = []
    for nome in sorted(nomi):
        sorgente = cartella / nome
        if not sorgente.is_file():
            continue
        try:
            json.loads(sorgente.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        dest = radice / nome
        if dest.is_file():
            copia.mkdir(exist_ok=True)
            shutil.copy2(dest, copia / nome)
        tmp = dest.with_name(nome + ".nuovo")
        shutil.copy2(sorgente, tmp)
        os.replace(tmp, dest)
        copiati.append(nome)
    # preferenze personali (es. argomento ntfy) nel file globale, dove le cerca una versione senza profili
    try:
        pref = json.loads((cartella / "preferenze.json").read_text(encoding="utf-8"))
        globale_p = radice / "impostazioni.json"
        globale = json.loads(globale_p.read_text(encoding="utf-8"))
        if isinstance(pref, dict) and pref and isinstance(globale, dict):
            copia.mkdir(exist_ok=True)
            shutil.copy2(globale_p, copia / "impostazioni.json")
            globale.update(pref)
            tmp = globale_p.with_name("impostazioni.json.nuovo")
            tmp.write_text(json.dumps(globale, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, globale_p)
            copiati.append("impostazioni.json")
    except (OSError, ValueError, KeyError):
        pass
    # Il segno va scritto DOPO tutte le copie: su Windows i timestamp possono avere
    # granularità al secondo e il file esportato potrebbe risultare più recente.
    quando = max([time.time()] + [
        (radice / nome).stat().st_mtime for nome in copiati if (radice / nome).is_file()
    ])
    globale_p = radice / "impostazioni.json"
    if "impostazioni.json" in copiati and globale_p.is_file():
        os.utime(globale_p, (quando, quando))
        quando = max(quando, globale_p.stat().st_mtime)
    segno = radice / (SEGNO_RITORNO + ".nuovo")
    segno.write_text(json.dumps({"quando": quando, "da": da_versione, "a": a_versione}), encoding="utf-8")
    os.replace(segno, radice / SEGNO_RITORNO)
    return copiati


# --------------------------------------------------------------------------- avvio e attesa del segnale
def _timeout():
    try:
        return max(0.1, float(os.environ.get(ENV_TIMEOUT, TIMEOUT_AVVIO)))
    except ValueError:
        return TIMEOUT_AVVIO


def _avvia_e_attendi(comando, cartella, ambiente_extra=None, timeout=None):
    """Avvia e aspetta finché il programma è pronto o termina. Non lo chiude MAI per lentezza.

    Restituisce (processo, esito): pronto | istanza (c'era già una copia aperta) | uscito (codice 0 prima del
    segnale: es. installazione di un aggiornamento) | guasto (codice diverso da 0) | non_avviato."""
    timeout = _timeout() if timeout is None else timeout
    marker = Path(tempfile.gettempdir()) / f"mycinema-ready-{os.getpid()}-{time.time_ns()}.flag"
    ambiente = os.environ.copy()
    ambiente.pop(ENV_RIPIEGO, None)
    ambiente.update(ambiente_extra or {})
    ambiente[ENV_PRONTO] = str(marker)
    try:
        try:
            processo = subprocess.Popen([str(x) for x in comando], cwd=str(cartella), env=ambiente, close_fds=True)
        except OSError as exc:
            _log(f"impossibile avviare {comando[0]}: {exc}")
            return None, NON_AVVIATO
        inizio, lento = time.monotonic(), False
        while True:
            if marker.is_file():
                try:
                    stato = marker.read_text(encoding="utf-8").strip().lower()
                except OSError:
                    stato = PRONTO
                return processo, ISTANZA if stato.startswith(ISTANZA) else PRONTO
            codice = processo.poll()
            if codice is not None:
                return processo, USCITO if codice == 0 else GUASTO
            if not lento and time.monotonic() - inizio > timeout:
                lento = True
                _log(f"avvio lento (oltre {timeout:.0f} s): attendo senza interrompere")
            time.sleep(INTERVALLO)
    finally:
        try:
            marker.unlink(missing_ok=True)
        except OSError:
            pass


def _esegui(exe, argomenti, ambiente_extra=None):
    return _avvia_e_attendi([exe, *argomenti], exe.parent, ambiente_extra)


def main():
    radice = radice_installazione()
    manifest = radice / NOME_MANIFEST
    argomenti = sys.argv[1:]
    attiva, precedente = leggi_manifest(manifest)
    if not attiva:
        # Compatibilità con l'installazione piatta precedente al launcher.
        if (radice / NOME_APP).is_file():
            attiva, precedente = "legacy", ""
        else:
            _log("nessuna versione installata")
            return 2

    fallite = leggi_fallite()
    # active.txt è la fonte della scelta esplicita. Una riscrittura successiva
    # al segno di errore riabilita solo la versione in prima riga.
    _riabilita_scelta_esplicita(manifest, attiva, precedente, fallite)
    exe = eseguibile_versione(radice, attiva)
    if exe is None or (da_evitare(radice, attiva, fallite) and eseguibile_versione(radice, precedente)):
        motivo = "mancante" if exe is None else "fallita in precedenza"
        exe = eseguibile_versione(radice, precedente)
        if exe is None:
            _log(f"versione {attiva} {motivo} e nessuna precedente utilizzabile")
            return 3
        _log(f"versione {attiva} {motivo}: uso {precedente}")
        prova_scrivere_manifest(manifest, precedente, attiva)
        attiva, precedente = precedente, attiva

    processo, esito = _esegui(exe, argomenti)
    if esito in (PRONTO, ISTANZA):
        segna_riuscita(attiva)
        return processo.wait()
    if esito == USCITO:
        _log(f"{attiva}: uscito normalmente prima di essere pronto (nessun ripiego)")
        return 0

    # Guasto vero: il programma si è chiuso con un errore prima di essere pronto.
    codice = processo.returncode if processo is not None else "n/d"
    _log(f"{attiva}: avvio fallito ({esito}, codice {codice})")
    segna_fallita(attiva)
    fallback = eseguibile_versione(radice, precedente)
    if fallback is None or precedente == attiva:
        return 4
    prova_scrivere_manifest(manifest, precedente, attiva)
    try:
        copiati = esporta_dati_per_ripiego(attiva, precedente)
        if copiati:
            _log(f"archivi del profilo principale resi leggibili alla {precedente}: {', '.join(copiati)}")
    except OSError as exc:
        _log(f"esportazione dati per il ripiego non riuscita: {exc}")
    _log(f"torno alla versione {precedente}")
    processo, esito = _esegui(fallback, argomenti, {ENV_RIPIEGO: attiva})
    if esito in (PRONTO, ISTANZA):
        segna_riuscita(precedente)
        return processo.wait()
    if esito == USCITO:
        return 0
    segna_fallita(precedente)
    _log(f"anche {precedente} non parte ({esito})")
    return 5


if __name__ == "__main__":
    raise SystemExit(main())
