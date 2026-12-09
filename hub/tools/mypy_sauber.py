#!/usr/bin/env python3
"""Die Typprüfung dort bindend machen, wo sie es sein kann.

`mypy homepilot` meldete 213 Fehler in 48 Dateien, als dieses Werkzeug
entstand - und stand deshalb im Prüflauf auf «darf rot sein». Eine
Prüfung, die immer rot ist, liest niemand; sie ist dann keine Prüfung,
sondern Hintergrundrauschen.

Also andersherum: `mypy-sauber.txt` führt die Module, die sauber sind,
und genau die werden bindend geprüft. Der Rest wartet, bis ihn jemand
aufräumt. Die Liste kann nur wachsen.

    python3 tools/mypy_sauber.py              # prüfen (Rückgabewert != 0 bei Fehlern)
    python3 tools/mypy_sauber.py --ergaenzen  # aufnehmen, was inzwischen sauber ist

Rückgabewerte: 0 sauber, 1 ein gelistetes Modul meldet Fehler, 2 das Werkzeug
kann nicht urteilen (die Liste stimmt nicht mehr, oder mypy hat das Paket
nicht zu Ende geprüft - siehe ``lauf_abgebrochen``).

Warum eine Liste und keine Einstellung in der pyproject.toml: mypy kann
zwar je Modul strenger werden, aber nicht «dieses Modul darf gar keine
Fehler haben, jenes schon». Und eine Datei, die man liest, sagt mehr als
ein Abschnitt mit vierzig Mustern.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
LISTE = WURZEL / "mypy-sauber.txt"
PAKET = "homepilot"


def gelistet() -> list[str]:
    """Die Module, die sauber sein müssen (Kommentare und Leeres weg)."""
    zeilen = LISTE.read_text(encoding="utf-8").splitlines()
    return [
        zeile.strip()
        for zeile in zeilen
        if zeile.strip() and not zeile.lstrip().startswith("#")
    ]


def mypy_aufruf() -> list[str]:
    """Wie mypy hier gestartet wird.

    Erst das Programm im Pfad: In dieser Umgebung liegt mypy als eigenes
    Werkzeug mit eigenem Python, und `python3 -m mypy` findet es dann
    nicht («No module named mypy»). Wo es als Paket installiert ist,
    greift der zweite Weg.
    """
    programm = shutil.which("mypy")
    return [programm] if programm else [sys.executable, "-m", "mypy"]


def mypy_lauf(ziele: list[str]) -> tuple[int, str]:
    """mypy über die genannten Dateien - Rückgabewert und Ausgabe."""
    # --no-color-output: Mit FORCE_COLOR oder MYPY_FORCE_COLOR in der Umgebung
    # (unter Node-Leuten üblich) färbt mypy auch ohne Terminal. Dann trägt die
    # Schlusszeile Farbcodes, SCHLUSSZEILE trifft nicht mehr, und ein
    # durchgelaufener Lauf gälte als «nicht beurteilt».
    lauf = subprocess.run(
        [*mypy_aufruf(), "--no-color-output", *ziele],
        cwd=WURZEL,
        capture_output=True,
        text=True,
    )
    return lauf.returncode, lauf.stdout + lauf.stderr


#: Die Schlusszeile, mit der mypy einen Lauf beendet, der das Paket geprüft
#: hat: «Success: no issues found in N source files» oder «Found N errors in
#: M files (checked K source files)».
SCHLUSSZEILE = re.compile(r"^(Success: no issues found|Found \d+ errors? in \d+ files?)", re.M)


class MypyAbgebrochen(Exception):
    """mypy hat das Paket nicht zu Ende geprüft - die Ausgabe sagt, warum."""

    def __init__(self, rueckgabe: int, ausgabe: str) -> None:
        super().__init__(f"mypy endete mit {rueckgabe}")
        self.rueckgabe = rueckgabe
        self.ausgabe = ausgabe


def lauf_abgebrochen(rueckgabe: int, ausgabe: str) -> bool:
    """Hat mypy das Paket gar nicht zu Ende geprüft? (rein, testbar)

    Der Fall dahinter: Dieses Werkzeug sucht in der Ausgabe nur Fehler in
    gelisteten Modulen. Bricht mypy ab, bevor es das Paket prüft - etwa weil
    ein Paket der Umgebung für ein neueres Python geschrieben ist, als
    ``python_version`` einstellt (numpy 2.5 und die «type»-Anweisung unter
    3.11), oder weil mypy fehlt -, steht dort kein gelistetes Modul, und das
    Werkzeug meldete «Typen sauber». Ein bindendes Gate, das beim Abbruch
    grün wird, ist keines.

    Abgebrochen heisst: ein Rückgabewert ausserhalb von 0 (nichts gefunden)
    und 1 (Fehler gefunden), die Zeile «errors prevented further checking»,
    oder keine Schlusszeile von mypy. Die letzte Bedingung fängt auch ein
    fehlendes mypy ab: ``python -m mypy`` meldet dann «No module named
    mypy» mit Rückgabewert 1 und sonst nichts.

    Rückgabewert 1 allein ist **kein** Abbruch: So endet jeder Lauf mit
    Fehlern, auch mit den 225 in den Modulen, die (noch) nicht gelistet sind.
    """
    if rueckgabe not in (0, 1):
        return True
    if "errors prevented further checking" in ausgabe:
        return True
    return SCHLUSSZEILE.search(ausgabe) is None


def fehler_je_modul() -> dict[str, list[str]]:
    """Welche Datei des ganzen Pakets welche Fehler meldet.

    Immer über das **ganze** Paket, nie über eine Auswahl: mypy folgt
    den Importen, und eine Datei, die im Gesamtlauf sauber ist, meldet
    allein geprüft plötzlich die Fehler ihrer Nachbarn mit. Beim ersten
    Versuch waren das 95 Fehler in Modulen, an denen nichts falsch war.

    Wirft ``MypyAbgebrochen``, wenn mypy nicht zu Ende geprüft hat: Dann
    gibt es keine Antwort, und eine leere wäre eine falsche.
    """
    rueckgabe, ausgabe = mypy_lauf([PAKET])
    if lauf_abgebrochen(rueckgabe, ausgabe):
        raise MypyAbgebrochen(rueckgabe, ausgabe)
    treffer: dict[str, list[str]] = {}
    for zeile in ausgabe.splitlines():
        if ": error:" not in zeile:
            continue
        datei = zeile.split(":", 1)[0].strip()
        treffer.setdefault(datei, []).append(zeile)
    return treffer


def abbruch_melden(abbruch: MypyAbgebrochen) -> int:
    """Sagen, dass nichts beurteilt werden konnte - und was mypy sagte."""
    print(abbruch.ausgabe.rstrip() or "(mypy hat nichts ausgegeben)")
    print()
    print(
        f"mypy hat das Paket nicht zu Ende geprüft (Rückgabewert {abbruch.rueckgabe}).\n"
        "Das heisst nicht «sauber», sondern «nicht beurteilt» - der Lauf gilt als\n"
        "fehlgeschlagen. Was hilft: mypy installieren (`pip install -e \".[dev]\"`\n"
        "im Ordner hub/), oder - wenn die Ausgabe oben ein Paket der Umgebung\n"
        "nennt, das für ein neueres Python geschrieben ist als `python_version`\n"
        "in pyproject.toml - in einer frischen Umgebung prüfen."
    )
    return 2


def pruefen() -> int:
    ziele = gelistet()
    fehlend = [name for name in ziele if not (WURZEL / name).exists()]
    if fehlend:
        print("Diese Einträge gibt es nicht mehr - aus mypy-sauber.txt nehmen:")
        for name in fehlend:
            print(f"  {name}")
        return 2
    try:
        schmutzig = fehler_je_modul()
    except MypyAbgebrochen as abbruch:
        return abbruch_melden(abbruch)
    getroffen = [name for name in ziele if name in schmutzig]
    if getroffen:
        for name in getroffen:
            for zeile in schmutzig[name]:
                print(zeile)
        print()
        print(
            f"{len(getroffen)} Modul(e) aus mypy-sauber.txt melden Fehler.\n"
            "Entweder beheben - oder, wenn das Modul gerade umgebaut wird,\n"
            "den Eintrag bewusst entfernen und das im Commit begründen."
        )
        return 1
    print(f"Typen sauber: {len(ziele)} Module.")
    return 0


def ergaenzen() -> int:
    """Aufnehmen, was inzwischen sauber ist - die Liste wächst nur."""
    try:
        schmutzig = set(fehler_je_modul())
    except MypyAbgebrochen as abbruch:
        # Ohne Antwort von mypy gälte jedes Modul als sauber - und die Liste,
        # die nur wachsen kann, bekäme Module, die Fehler haben.
        return abbruch_melden(abbruch)
    alle = sorted(
        str(pfad.relative_to(WURZEL))
        for pfad in (WURZEL / PAKET).rglob("*.py")
    )
    neu = [name for name in alle if name not in schmutzig]
    bisher = set(gelistet())
    dazu = [name for name in neu if name not in bisher]
    if not dazu:
        print("Nichts Neues - die Liste ist auf dem Stand.")
        return 0
    kopf = []
    for zeile in LISTE.read_text(encoding="utf-8").splitlines():
        if zeile.strip() and not zeile.lstrip().startswith("#"):
            break
        kopf.append(zeile)
    LISTE.write_text(
        "\n".join([*kopf, *sorted(bisher | set(dazu))]) + "\n", encoding="utf-8"
    )
    print(f"{len(dazu)} Modul(e) aufgenommen:")
    for name in dazu:
        print(f"  {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(ergaenzen() if "--ergaenzen" in sys.argv else pruefen())
