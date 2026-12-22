"""Aspetto di MyCinema: colori (chiaro e scuro), caratteri e piccoli componenti riutilizzati da tutte le pagine.

Ogni colore è una coppia (tema chiaro, tema scuro): CustomTkinter sceglie da solo quella giusta,
quindi cambiare tema non richiede di ridisegnare la finestra.
"""

import weakref

import customtkinter as ctk

# --------------------------------------------------------------------------- colori
BG = ("#f3f5f9", "#0b0d12")         # fondo della finestra
SIDEBAR = ("#ffffff", "#10131a")    # barra laterale e barra del titolo
CARD = ("#ffffff", "#151922")       # riquadri
CARD2 = ("#eef1f6", "#1c212b")      # riquadri dentro i riquadri, campi
LINE = ("#e1e5ec", "#262c38")       # bordi sottili
LINE2 = ("#cdd3dd", "#333a48")      # bordi al passaggio del mouse
TXT = ("#141821", "#eceff4")
DIM = ("#5d6677", "#8d95a6")
PRIM = ("#d9481f", "#ff7a45")       # colore del marchio (arancione cinema): pulsanti principali, selezione
PRIM_H = ("#bf3d17", "#f2672f")
PRIM_T = ("#ffffff", "#ffffff")     # testo sui pulsanti principali
ACC = ("#13996a", "#3ddc97")        # verde: tutto bene / da tenere
WARN = ("#c7700f", "#ffb347")
BAD = ("#d93b41", "#ff6b6b")
CINEMA = ("#d9481f", "#ff7a45")     # colore della parte «Cinema» (film, serie e anime)
CINEMA_H = ("#bf3d17", "#f2672f")
CINEMA_SEL = ("#fdeee8", "#2a1a14")
BIANCO = ("#ffffff", "#ffffff")

_osservatori = []   # funzioni da richiamare quando cambia il tema (grafici disegnati a mano)


def scuro():
    return ctk.get_appearance_mode().lower() == "dark"


def colore(c):
    """Colore effettivo (stringa) per il tema attuale."""
    if isinstance(c, (tuple, list)):
        return c[1] if scuro() else c[0]
    return c


def _mescola(a, b, t):
    a, b = a.lstrip("#"), b.lstrip("#")
    ca = [int(a[i:i + 2], 16) for i in (0, 2, 4)]
    cb = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb))


def tinta(c, quanto=0.16, su=CARD):
    """Versione tenue di un colore, per sfondi di etichette ed evidenziazioni."""
    return (_mescola(su[0], c[0], quanto), _mescola(su[1], c[1], quanto))


def imposta_tema(modo):
    """modo: "Scuro", "Chiaro" o "Sistema"."""
    ctk.set_appearance_mode({"Scuro": "dark", "Chiaro": "light"}.get(modo, "system"))
    for rif in list(_osservatori):
        fn = rif()
        if fn is None:
            _osservatori.remove(rif)
        else:
            try:
                fn()
            except Exception:
                pass


def al_cambio_tema(metodo):
    """Registra un metodo legato (es. self.ridisegna) da chiamare quando cambia il tema."""
    _osservatori.append(weakref.WeakMethod(metodo))


# --------------------------------------------------------------------------- caratteri
FAMIGLIA = "Segoe UI"
FAMIGLIA_TITOLI = "Segoe UI Semibold"


def font(size=13, bold=False):
    return ctk.CTkFont(family=FAMIGLIA, size=size, weight="bold" if bold else "normal")


def font_titolo(size=24):
    return ctk.CTkFont(family=FAMIGLIA_TITOLI, size=size, weight="bold")


# --------------------------------------------------------------------------- componenti
def bottone(master, testo, cmd, primario=True, stile=None, **kw):
    """stile: "primario", "secondario", "fantasma" o "pericolo"."""
    stile = stile or ("primario" if primario else "secondario")
    colori = {
        "primario": dict(fg_color=PRIM, hover_color=PRIM_H, text_color=PRIM_T, border_width=0,
                         text_color_disabled=("#f6c2ad", "#ffc3a8")),
        "secondario": dict(fg_color=CARD2, hover_color=LINE, text_color=TXT, border_width=1, border_color=LINE),
        "fantasma": dict(fg_color="transparent", hover_color=CARD2, text_color=TXT, border_width=0),
        "pericolo": dict(fg_color=tinta(BAD, .14), hover_color=tinta(BAD, .26), text_color=BAD, border_width=0),
    }[stile]
    colori.update(kw.pop("colori", {}))
    altezza = kw.pop("height", 36)
    colori.setdefault("text_color_disabled", DIM)
    return ctk.CTkButton(master, text=testo, command=cmd, height=altezza, corner_radius=9,
                         font=font(13, stile == "primario"), **colori, **kw)


def card(master, **kw):
    kw.setdefault("fg_color", CARD)
    kw.setdefault("corner_radius", 14)
    kw.setdefault("border_width", 1)
    kw.setdefault("border_color", LINE)
    return ctk.CTkFrame(master, **kw)


def campo(master, **kw):
    kw.setdefault("height", 36)
    kw.setdefault("corner_radius", 9)
    kw.setdefault("border_width", 1)
    kw.setdefault("border_color", LINE)
    kw.setdefault("fg_color", CARD2)
    kw.setdefault("text_color", TXT)
    return ctk.CTkEntry(master, **kw)


def interruttore(master, testo, variabile, **kw):
    kw.setdefault("switch_width", 46)
    kw.setdefault("switch_height", 24)
    return ctk.CTkSwitch(master, text=testo, variable=variabile, font=font(13), text_color=TXT,
                         progress_color=PRIM, button_color=BIANCO, button_hover_color=BIANCO,
                         fg_color=LINE2, **kw)


def schede(master, valori, comando, **kw):
    """Barra di schede (pulsanti a segmenti) nello stile dell'app."""
    s = ctk.CTkSegmentedButton(master, values=valori, command=comando, height=kw.pop("height", 34),
                               font=font(12, True), corner_radius=9, border_width=3,
                               fg_color=CARD2, unselected_color=CARD2, unselected_hover_color=LINE,
                               selected_color=PRIM, selected_hover_color=PRIM_H,
                               text_color=TXT, **kw)
    return s


def menu(master, valori, variabile=None, comando=None, **kw):
    return ctk.CTkOptionMenu(master, values=valori, variable=variabile, command=comando, height=kw.pop("height", 34),
                             corner_radius=9, fg_color=CARD2, button_color=CARD2, button_hover_color=LINE,
                             text_color=TXT, font=font(12), dropdown_font=font(12),
                             dropdown_fg_color=CARD, dropdown_hover_color=CARD2, dropdown_text_color=TXT, **kw)


def barra(master, valore=0, colore_barra=PRIM, altezza=8, **kw):
    b = ctk.CTkProgressBar(master, height=altezza, corner_radius=altezza // 2, progress_color=colore_barra,
                           fg_color=CARD2, **kw)
    b.set(valore)
    return b


def sezione(master, testo):
    return ctk.CTkLabel(master, text=testo.upper(), font=font(11, True), text_color=DIM, anchor="w")


def etichetta(master, testo, colore_testo=TXT, dim=13, bold=False, **kw):
    return ctk.CTkLabel(master, text=testo, font=font(dim, bold), text_color=colore_testo, **kw)


def pillola(master, testo, c=PRIM, **kw):
    """Piccola etichetta colorata (stato, conteggi)."""
    return ctk.CTkLabel(master, text=f"  {testo}  ", font=font(11, True), text_color=c, fg_color=tinta(c, .16),
                        corner_radius=8, height=22, **kw)


class Intestazione(ctk.CTkFrame):
    """Titolo della pagina con sottotitolo e uno spazio a destra per i pulsanti (self.azioni)."""

    def __init__(self, master, titolo, sottotitolo=None, icona=None):
        super().__init__(master, fg_color="transparent")
        sx = ctk.CTkFrame(self, fg_color="transparent")
        sx.pack(side="left", fill="x", expand=True)
        riga = ctk.CTkFrame(sx, fg_color="transparent")
        riga.pack(anchor="w")
        if icona:
            ctk.CTkLabel(riga, text=icona, font=font(22), width=40, height=40, corner_radius=12,
                         fg_color=tinta(PRIM, .14), text_color=PRIM).pack(side="left", padx=(0, 12))
        tt = ctk.CTkFrame(riga, fg_color="transparent")
        tt.pack(side="left")
        ctk.CTkLabel(tt, text=titolo, font=font_titolo(22), text_color=TXT, anchor="w").pack(anchor="w")
        self.sotto = ctk.CTkLabel(tt, text=sottotitolo or "", font=font(13), text_color=DIM, anchor="w", justify="left")
        if sottotitolo:
            self.sotto.pack(anchor="w")
        # width/height=1: un CTkFrame vuoto altrimenti chiede 200x200 pixel e allarga l'intestazione
        self.azioni = ctk.CTkFrame(self, fg_color="transparent", width=1, height=1)
        self.azioni.pack(side="right", anchor="e")


def intestazione(master, titolo, sottotitolo=None, icona=None):
    return Intestazione(master, titolo, sottotitolo, icona)


def vuoto(master, icona, titolo, testo=""):
    """Stato vuoto al centro di un'area: icona grande, titolo, spiegazione."""
    f = ctk.CTkFrame(master, fg_color="transparent")
    ctk.CTkLabel(f, text=icona, font=font(34), width=76, height=76, corner_radius=22,
                 fg_color=tinta(PRIM, .12), text_color=PRIM).pack(pady=(0, 14))
    ctk.CTkLabel(f, text=titolo, font=font(16, True), text_color=TXT).pack()
    if testo:
        ctk.CTkLabel(f, text=testo, font=font(13), text_color=DIM, justify="center", wraplength=560).pack(pady=(4, 0))
    return f


def colore_voto(voto):
    return ACC if voto >= 75 else WARN if voto >= 50 else BAD


def suggerimento(widget, testo_fn, ritardo=450):
    """Piccolo riquadro con il nome, quando il mouse si ferma su un widget.

    testo_fn() restituisce il testo da mostrare, oppure None per non mostrare niente
    (es. nella barra laterale completa, dove il nome è già scritto)."""
    stato = {"timer": None, "fin": None}

    def nascondi(_e=None):
        if stato["timer"]:
            widget.after_cancel(stato["timer"])
            stato["timer"] = None
        if stato["fin"] is not None:
            try:
                stato["fin"].destroy()
            except Exception:
                pass
            stato["fin"] = None

    def mostra():
        stato["timer"] = None
        testo = testo_fn()
        if not testo or not widget.winfo_exists():
            return
        import tkinter
        fin = tkinter.Toplevel(widget)
        fin.wm_overrideredirect(True)
        try:
            fin.attributes("-topmost", True)
        except Exception:
            pass
        tkinter.Label(fin, text=testo, bg=colore(CARD), fg=colore(TXT), font=(FAMIGLIA, 10), padx=8, pady=4,
                      highlightthickness=1, highlightbackground=colore(LINE2)).pack()
        fin.wm_geometry(f"+{widget.winfo_rootx() + widget.winfo_width() + 6}"
                        f"+{widget.winfo_rooty() + widget.winfo_height() // 2 - 12}")
        stato["fin"] = fin

    def entra(_e=None):
        nascondi()
        stato["timer"] = widget.after(ritardo, mostra)

    for evento, fn in (("<Enter>", entra), ("<Leave>", nascondi), ("<Button-1>", nascondi)):
        try:
            widget.bind(evento, fn, add="+")
        except Exception:
            pass
