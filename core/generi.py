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


def lista_it(generi, quanti=None):
    """Lista tradotta, senza doppioni (es. «Kids» e «Children» diventano un solo «Bambini»)."""
    out = []
    for g in generi or []:
        t = it(g)
        if t and t not in out:
            out.append(t)
    return out[:quanti] if quanti else out
