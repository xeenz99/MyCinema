"""Explicit registry of confirmed, still unfixed defects. Nothing known may hide in a printed line.

A decorated test describes the DESIRED behaviour. While its assertion fails the run stays green and the
defect is listed; when it starts passing the test fails until the decorator and the entry are removed.
Errors other than an assertion (broken fixture, missing symbol) always fail.
"""
import functools
import os

DIFETTI = {
    "CK26.01": "Movie owned under a bilingual name: filed again without asking, second card without artwork or history",
    "CK26.03": "Next episode visible for movies in the player",
    "CK26.04": "Known genres of owned movies missing from the library list",
    "CK26.05": "Dan Da Dan: second season files not mapped to the single online season",
    "CK26.06": "Series with a partly watched episode reported as not started",
    "CK26.13": "Plots cut in the middle of a word",
    "CK26.19": "Zero minutes drawn as a bar",
    "F25.04": "Restored Jellyfin snapshot removes a confirmed completion",
}


def difetto_noto(codice):
    if codice not in DIFETTI:
        raise KeyError(f"Difetto non registrato: {codice}")

    def decora(prova):
        @functools.wraps(prova)
        def esegui(self, *a, **k):
            try:
                prova(self, *a, **k)
            except AssertionError as exc:
                riga = f"DIFETTO NOTO {codice}: {DIFETTI[codice]}"
                print(f"{riga} | {str(exc).splitlines()[0][:160]}", flush=True)
                if os.environ.get("GITHUB_STEP_SUMMARY"):
                    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
                        f.write(f"- {riga}\n")
                return
            self.fail(f"{codice} risulta corretto: togli @difetto_noto e la voce del registro")
        esegui.difetto_noto = codice
        return esegui
    return decora
