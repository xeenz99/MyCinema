"""Explicit registry of confirmed, still unfixed defects. Nothing known may hide in a printed line.

A decorated test describes the DESIRED behaviour. While its assertion fails the run stays green and the
defect is listed; when it starts passing the test fails until the decorator and the entry are removed.
Errors other than an assertion (broken fixture, missing symbol) always fail.
"""
import functools
import os

DIFETTI = {   # code -> what is wrong; empty means no reproduced defect is open
    "CK27.01": "a movie kept in two files shows two identical cards",
    "CK27.02": "Calendar says every released episode is owned while older ones are missing",
    "CK27.04": "the backup disk line appears late and moves Settings",
    "CK27.05": "a late answer covers the page opened meanwhile",
    "CK27.05-menu": "a page that finishes loading closes the open menu",
    "CK27.05-percorsi": "random walks end on the wrong page",
    "CK27.B1": "without a library folder pages wait forever",
    "CK27.09": "switching movie cleanup to immediate does not reconsider movies already watched",
    "CK27.10": "cleanup skipped while the library is busy is not tried again by itself",
    "CK27.11": "a window command queued for a closed window reaches the new one",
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
