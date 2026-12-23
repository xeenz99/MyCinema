"use strict";
// Testi dell'app nelle due lingue: le stesse chiavi in entrambe (prove/prove_app_tv.py).
const TESTI = {
  it: { home: "Home", cerca: "Cerca", serie: "Serie TV", anime: "Anime", film: "Film", impostazioni: "Impostazioni", continua: "Continua a guardare", nuovi: "Appena aggiunti", uscita: "In uscita",
    guarda: "Guarda", riprendi: "Riprendi {x}", dettagli: "Dettagli", visto: "Visto", segna_visto: "Segna come visto", segna_non_visto: "Segna come non visto", da_capo: "Dall'inizio", stagione: "Stagione {x}", speciali: "Speciali",
    episodio: "Episodio {x}", non_sul_pc: "Non sul PC", minuti: "{x} min", mancano: "Mancano {x} min", vuoto: "Qui non c'è ancora niente.", cerca_dentro: "Scrivi un titolo", nessuno: "Nessun titolo trovato.",
    cerco_pc: "Cerco MyCinema nella rete di casa…", non_trovato: "Non trovo il PC", non_trovato_aiuto: "Controlla che il PC sia acceso con MyCinema aperto, e che in Impostazioni › Telefono sia attivo l'uso dagli altri dispositivi.",
    riprova: "Riprova", scrivi_indirizzo: "Scrivi l'indirizzo", indirizzo: "Indirizzo del PC", indirizzo_aiuto: "Lo trovi sul PC in Impostazioni › Telefono.", collega: "Collega", annulla: "Annulla",
    codice: "Consenti questa TV", codice_aiuto: "Sul PC apri MyCinema › Impostazioni › Telefono e premi Consenti solo se il codice è questo.", rifiutata: "Il PC ha rifiutato la richiesta.", scaduta: "Il codice è scaduto.", troppe: "Troppe richieste: riprova fra qualche minuto.",
    pc_spento: "MyCinema non risponde", errore: "Qualcosa non ha funzionato. Riprova.", non_salvato: "Non salvato: il PC non risponde.", lettura: "Leggo la libreria…",
    pausa: "Pausa", play: "Riprendi", indietro_10: "Indietro di 10 secondi", avanti_10: "Avanti di 10 secondi", audio_sottotitoli: "Audio e sottotitoli", audio: "Audio", sottotitoli: "Sottotitoli", spenti: "Disattivati", traccia: "Traccia {x}", forzati: "Forzati", posizione: "Posizione nel video",
    salta_sigla: "Salta sigla", salta_riassunto: "Salta riassunto", prossimo: "Prossimo episodio", prossimo_fra: "Prossimo episodio fra {x} s", guarda_ora: "Guarda ora", chiudi: "Chiudi", preparo: "Preparo il video…",
    err_video: "Questo video non parte.", err_jellyfin: "La TV non legge questo file e Jellyfin, che dovrebbe convertirlo, non risponde.", err_limite: "Ci sono troppi video aperti.", scollega: "Scollega questa TV", scollegata: "TV scollegata", versione: "Versione", computer: "Computer", esci: "Vuoi uscire da MyCinema?", si_esci: "Esci", resta: "Resta" },
  en: { home: "Home", cerca: "Search", serie: "TV Shows", anime: "Anime", film: "Movies", impostazioni: "Settings", continua: "Continue watching", nuovi: "Just added", uscita: "Coming soon",
    guarda: "Watch", riprendi: "Resume {x}", dettagli: "Details", visto: "Watched", segna_visto: "Mark as watched", segna_non_visto: "Mark as unwatched", da_capo: "From the start", stagione: "Season {x}", speciali: "Specials",
    episodio: "Episode {x}", non_sul_pc: "Not on the PC", minuti: "{x} min", mancano: "{x} min left", vuoto: "Nothing here yet.", cerca_dentro: "Type a title", nessuno: "No titles found.",
    cerco_pc: "Looking for MyCinema on the home network…", non_trovato: "I cannot find the PC", non_trovato_aiuto: "Check that the PC is on with MyCinema open, and that use from other devices is active in Settings › Phone.",
    riprova: "Retry", scrivi_indirizzo: "Type the address", indirizzo: "PC address", indirizzo_aiuto: "You find it on the PC in Settings › Phone.", collega: "Connect", annulla: "Cancel",
    codice: "Allow this TV", codice_aiuto: "On the PC open MyCinema › Settings › Phone and press Allow only if the code is this one.", rifiutata: "The PC refused the request.", scaduta: "The code has expired.", troppe: "Too many requests: try again in a few minutes.",
    pc_spento: "MyCinema is not responding", errore: "Something went wrong. Try again.", non_salvato: "Not saved: the PC is not responding.", lettura: "Reading the library…",
    pausa: "Pause", play: "Resume", indietro_10: "Back 10 seconds", avanti_10: "Forward 10 seconds", audio_sottotitoli: "Audio and subtitles", audio: "Audio", sottotitoli: "Subtitles", spenti: "Off", traccia: "Track {x}", forzati: "Forced", posizione: "Position in the video",
    salta_sigla: "Skip intro", salta_riassunto: "Skip recap", prossimo: "Next episode", prossimo_fra: "Next episode in {x} s", guarda_ora: "Watch now", chiudi: "Close", preparo: "Preparing the video…",
    err_video: "This video does not start.", err_jellyfin: "The TV cannot read this file and Jellyfin, which should convert it, is not responding.", err_limite: "Too many videos are open.", scollega: "Disconnect this TV", scollegata: "TV disconnected", versione: "Version", computer: "Computer", esci: "Do you want to leave MyCinema?", si_esci: "Leave", resta: "Stay" },
};
const LINGUA = /^it/i.test(navigator.language || "") ? "it" : "en";
const tr = (chiave, x) => TESTI[LINGUA][chiave].replace("{x}", x === undefined ? "" : x);
const esc = (t) => String(t === null || t === undefined ? "" : t).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const orologio = (s) => { s = Math.max(0, Math.floor(s)); const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60; return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(s % 60).padStart(2, "0"); };
const sigla = (st, ep) => "S" + String(st).padStart(2, "0") + "E" + String(ep).padStart(2, "0");
