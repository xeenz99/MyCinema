"""Nomi dei generi sempre in italiano.

TMDB lascia in inglese alcuni generi delle serie anche con la lingua italiana («Action & Adventure»,
«Sci-Fi & Fantasy», «War & Politics»…) e TVmaze li dà solo in inglese. Nei dati restano come arrivano
(la libreria li usa, per esempio «Anime»); si traducono solo quando si mostrano.
"""

GENERI_IT = {
    # TMDB (serie) lasciati in inglese
    "action & adventure": "Azione e avventura",
    "sci-fi & fantasy": "Fantascienza e fantasy",
    "war & politics": "Guerra e politica",
    "kids": "Bambini",
    "news": "Notiziari",
    "reality": "Reality",
    "soap": "Soap opera",
    "talk": "Talk show",
    # TVmaze
    "action": "Azione",
    "adventure": "Avventura",
    "anime": "Anime",
    "children": "Bambini",
    "comedy": "Commedia",
    "crime": "Crime",
    "diy": "Fai da te",
    "drama": "Dramma",
    "espionage": "Spionaggio",
    "family": "Famiglia",
    "fantasy": "Fantasy",
    "food": "Cucina",
    "history": "Storia",
    "horror": "Horror",
    "legal": "Legale",
    "medical": "Medico",
    "music": "Musica",
    "mystery": "Mistero",
    "nature": "Natura",
    "romance": "Romantico",
    "science-fiction": "Fantascienza",
    "sports": "Sport",
    "supernatural": "Soprannaturale",
    "thriller": "Thriller",
    "travel": "Viaggi",
    "war": "Guerra",
    "western": "Western",
    # TMDB (film) se arrivano in inglese
    "animation": "Animazione",
    "documentary": "Documentario",
    "science fiction": "Fantascienza",
    "tv movie": "Film TV",
}


def it(nome):
    """Il genere in italiano (quelli già italiani o sconosciuti restano come sono)."""
    testo = str(nome or "").strip()
    return GENERI_IT.get(testo.lower(), testo)


GENERI_EN = {
    "azione": "Action", "crime": "Crime", "fantasy": "Fantasy", "horror": "Horror",
    "thriller": "Thriller", "western": "Western", "reality": "Reality", "anime": "Anime",
    "azione e avventura": "Action & Adventure", "fantascienza e fantasy": "Sci-Fi & Fantasy",
    "guerra e politica": "War & Politics", "bambini": "Kids", "notiziari": "News",
    "soap opera": "Soap", "talk show": "Talk", "avventura": "Adventure", "commedia": "Comedy",
    "fai da te": "DIY", "dramma": "Drama", "spionaggio": "Espionage", "famiglia": "Family",
    "cucina": "Food", "storia": "History", "legale": "Legal", "medico": "Medical",
    "musica": "Music", "mistero": "Mystery", "natura": "Nature", "romantico": "Romance",
    "fantascienza": "Science Fiction", "sport": "Sports", "soprannaturale": "Supernatural",
    "viaggi": "Travel", "guerra": "War", "animazione": "Animation",
    "documentario": "Documentary", "film tv": "TV Movie",
}


# TMDB dà alle serie generi accorpati; TVmaze (senza TMDB) li dà separati e aggiunge «Anime», che qui è una sezione.
SERIE = {"azione": "Azione e avventura", "avventura": "Azione e avventura", "fantasy": "Fantascienza e fantasy",
         "fantascienza": "Fantascienza e fantasy", "guerra": "Guerra e politica", "anime": ""}


def per_serie(generi):
    """Gli stessi nomi qualunque sia la fonte, così i filtri non hanno doppioni."""
    return list(dict.fromkeys(x for x in (SERIE.get(it(g).lower(), g) for g in generi or []) if x))


def nome_attivo(nome):
    """Restituisce il genere nella lingua selezionata."""
    from core import lingua
    testo = str(nome or "").strip()
    return GENERI_EN.get(it(testo).lower(), testo) if lingua.lingua_attiva() == "en" else it(testo)


def lista_it(generi, quanti=None):
    """Lista dei generi in italiano, per compatibilità."""
    out = []
    for g in generi or []:
        t = it(g)
        if t and t not in out:
            out.append(t)
    return out[:quanti] if quanti else out


def lista_attiva(generi, quanti=None):
    out = []
    for g in generi or []:
        t = nome_attivo(g)
        if t and t not in out:
            out.append(t)
    return out[:quanti] if quanti else out
