#!/usr/bin/env python3
"""NeonPlan 3D ins Hub-Paket holen: kopieren, Herkunft und Prüfsummen schreiben.

Punkt 782 der Werkbank. Das 3D-Haus liefert die **gebaute, unveränderte**
Oberfläche von NeonPlan 3D (MIT) mit dem Hub aus. Drei Megabyte fremder
Code laufen damit auf der Herkunft der Web-App und können mit den Rechten
des angemeldeten Benutzers die Schnittstelle rufen. Die einzige Sicherung
dagegen ist, dass der Code der ist, der er zu sein vorgibt - und das hält
dieses Skript fest:

  - Es kopiert genau die Dateien, die die Oberfläche braucht: die
    Bündel ``neonplan3d*.js``, ``fonts/`` (samt ihrer Lizenztexte) und
    ``images/``. **Ohne** ``lang/``: Deutsch und Englisch stecken im
    Bündel, die Brücke gibt ``language: "de"``.
  - Es legt ``LICENSE`` aus der Wurzel des Klons dazu - die MIT-Lizenz
    verlangt, dass ihr Text mitreist.
  - Es schreibt je Datei die SHA-256 nach ``pruefsummen.json``;
    ``hub/tests/test_haus3d_paket.py`` vergleicht die ausgelieferten
    Dateien damit. Ein Auffrischen wird so zur sichtbaren, geprüften
    Änderung, und «unverändert» ist prüfbar statt behauptet.
  - Es schreibt den festen Teil von ``HERKUNFT.md`` (Quelle, Commit,
    Fassung). Was dort von Hand steht, bleibt stehen.
  - Es bricht ab, statt still etwas wegzulassen oder von draussen zu
    holen: Liegt im ``frontend/``-Ordner etwas, das es nicht kennt (ein
    neuer Ordner, eine ``.css``-Datei, ein Worker), oder ist ein Stück des
    Weges zu einer Datei ein Verweis (Symlink), endet es mit 1, bevor es
    das Paket anfasst.

    python3 -I scripts/neonplan_holen.py /pfad/zum/klon

``-I`` mit Absicht: Der Klon ist fremd, und Python lädt sonst Code aus
dem aktuellen Ordner und aus Umgebungsvariablen. Aus demselben Grund ruft
das Skript **kein git** im Klon auf (ein Repository kann über seine
Konfiguration Programme starten lassen) - den Commit liest es aus den
Dateien unter ``.git``.

Vor dem Holen im Klon nachsehen, dass er sauber ist
(``git -C <klon> status --porcelain`` gibt nichts aus) - das kann das
Skript ohne git nicht selbst feststellen. Ein zweiter Lauf mit demselben
Klon ändert nichts.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
PAKET = WURZEL / "hub" / "homepilot" / "haus3d"
ZIEL = PAKET / "neonplan"
SUMMEN = PAKET / "pruefsummen.json"
HERKUNFT = PAKET / "HERKUNFT.md"

QUELLE = "https://github.com/mastershort/neonplan3d"
#: Wo die gebaute Oberfläche im fremden Repository liegt.
FRONTEND = Path("custom_components") / "neonplan3d" / "frontend"
MANIFEST = Path("custom_components") / "neonplan3d" / "manifest.json"

#: Was aus dem Frontend-Ordner mitkommt.
BUENDEL = "neonplan3d*.js"
ORDNER = ("fonts", "images")
#: Was oben im Frontend-Ordner liegt und bewusst nicht mitkommt. ``lang/``:
#: Deutsch und Englisch stecken im Bündel, die Brücke gibt ``language: "de"``.
#: Alles, was weder hier noch oben (``BUENDEL``, ``ORDNER``) steht, hält das
#: Auffrischen an (``uebersehen``) - das Original liefert den ganzen Ordner
#: aus, und eine neue Datei wäre dort sofort in Gebrauch, im Hub dagegen
#: ein 404.
AUSGENOMMEN = ("lang",)

#: So beginnt eine Datei, die Git LFS nur als Zeiger ausgecheckt hat. Der
#: Fall dahinter: Ein Klon ohne ``git lfs`` liefert statt eines Bündels
#: drei Zeilen Text - das Kopieren gelingt, die Prüfsumme stimmt (mit dem
#: Zeiger), und im Browser bleibt das Haus leer.
LFS_KOPF = b"version https://git-lfs.github.com/spec/"

ANFANG = "<!-- neonplan_holen: Anfang - diesen Abschnitt schreibt scripts/neonplan_holen.py -->"
ENDE = "<!-- neonplan_holen: Ende -->"


def ist_lfs_zeiger(inhalt: bytes) -> bool:
    """Ist das nur der Zeiger von Git LFS statt der Datei? (rein, testbar)"""
    return inhalt[:200].lstrip().startswith(LFS_KOPF)


def auswahl(frontend: Path) -> list[Path]:
    """Die Dateien, die mitkommen - relativ zum Frontend-Ordner, sortiert.

    Über Muster und nicht als feste Liste von neun Namen: Kommt mit einer
    neuen Fassung ein zehntes Bündel dazu, lädt das Hauptbündel es nach,
    und eine feste Liste liesse es still weg.

    Verweise (Symlinks) stehen mit in der Liste, auch auf Ordner und ins
    Leere: ``main`` lehnt sie ab. Ohne das liefe ein Verweis auf einen
    Ordner (``images/mehr``) als «keine Datei» durch und fehlte dann still.
    """
    def gehoert_dazu(p: Path) -> bool:
        return p.is_file() or p.is_symlink()

    dateien = [p.relative_to(frontend) for p in frontend.glob(BUENDEL) if gehoert_dazu(p)]
    for name in ORDNER:
        dateien += [
            p.relative_to(frontend) for p in (frontend / name).rglob("*") if gehoert_dazu(p)
        ]
    return sorted(dateien)


def uebersehen(frontend: Path) -> list[str]:
    """Was oben im Frontend-Ordner liegt und weder mitkommt noch ausgenommen ist.

    Liest nur, ändert nichts - mit einem Ordner aus ``tmp_path`` testbar.
    Der Fall dahinter: Eine neue Fassung bringt ``models/``, eine
    ``.css``-Datei oder einen Worker mit. Das Skript kopiert nur Bündel,
    ``fonts/`` und ``images/``; alles andere bliebe still draussen, die
    Prüfsummen stimmten, die Tests wären grün, und erst im Haus gäbe die
    Stelle der Oberfläche, die es lädt, ein 404.

    ``lang/`` (siehe ``AUSGENOMMEN``) steht nie in der Liste. Ein Eintrag,
    der wie ein Bündel heisst, aber keine Datei ist, schon.
    """
    gewaehlt = {p.name for p in frontend.glob(BUENDEL) if p.is_file() or p.is_symlink()}
    return sorted(
        p.name
        for p in frontend.iterdir()
        if p.name not in gewaehlt
        and p.name not in AUSGENOMMEN
        and not (p.name in ORDNER and p.is_dir())
    )


def verweis_im_weg(klon: Path, quelle: Path) -> Path | None:
    """Das erste Stück des Weges von ``klon`` bis ``quelle``, das ein Verweis ist.

    Liest nur, ändert nichts - mit einem Klon aus ``tmp_path`` testbar.
    ``klon`` muss bereits aufgelöst sein (``Path.resolve``): Ein Klon, den
    man über einen Verweis angibt (``/tmp`` unter macOS), ist in Ordnung -
    es zählt nur, was **unterhalb** liegt.

    Der Fall dahinter: ``quelle.is_symlink()`` sieht nur das letzte Stück.
    Ist ``images/`` selbst ein Verweis auf einen Ordner ausserhalb, sind die
    Dateien darin gewöhnliche Dateien - und kämen ins Paket, samt
    Prüfsumme, und von dort ohne Anmeldung unter ``/haus3d/neonplan/``
    zurück ins Netz. Wer ``klon`` nicht aufgelöst übergibt, bekommt ``quelle``
    zurück: lieber einmal zu viel abgelehnt als aus dem Klon hinausgefolgt.
    """
    try:
        rest = quelle.relative_to(klon)
    except ValueError:
        return quelle
    ort = klon
    for teil in rest.parts:
        ort = ort / teil
        if ort.is_symlink():
            return ort
    if not ort.resolve().is_relative_to(klon):
        return quelle
    return None


def commit_lesen(klon: Path) -> str:
    """Der ausgecheckte Commit, aus den Dateien unter ``.git`` gelesen."""
    git = klon / ".git"
    if git.is_file():
        # Arbeitsbaum eines anderen Klons: ``.git`` ist dann ein Verweis.
        verweis = git.read_text(encoding="utf-8").strip()
        if not verweis.startswith("gitdir:"):
            raise SystemExit(f"{git}: weder Ordner noch Verweis")
        git = (klon / verweis.removeprefix("gitdir:").strip()).resolve()
    kopf = (git / "HEAD").read_text(encoding="utf-8").strip()
    if not kopf.startswith("ref:"):
        commit = kopf
    else:
        name = kopf.removeprefix("ref:").strip()
        lose = git / name
        if lose.is_file():
            commit = lose.read_text(encoding="utf-8").strip()
        else:
            # Nach ``git gc`` stehen die Zweige nur noch in packed-refs.
            commit = ""
            gepackt = git / "packed-refs"
            if gepackt.is_file():
                for zeile in gepackt.read_text(encoding="utf-8").splitlines():
                    teile = zeile.split()
                    if len(teile) == 2 and teile[1] == name:
                        commit = teile[0]
    if not re.fullmatch(r"[0-9a-f]{40}([0-9a-f]{24})?", commit):
        raise SystemExit(f"Den Commit von {klon} konnte ich nicht lesen (HEAD: {kopf!r})")
    return commit


def fassung_lesen(klon: Path) -> str:
    """Die Fassung aus dem Manifest der Integration."""
    fassung = json.loads((klon / MANIFEST).read_text(encoding="utf-8")).get("version")
    if not isinstance(fassung, str) or not re.fullmatch(r"[0-9]+(\.[0-9A-Za-z-]+)*", fassung):
        raise SystemExit(f"{MANIFEST}: keine brauchbare Fassung ({fassung!r})")
    return fassung


def herkunft_abschnitt(commit: str, fassung: str, summen: dict[str, str], groesse: int) -> str:
    """Der feste Teil von HERKUNFT.md (rein, testbar).

    Ohne Datum: Ein zweiter Lauf mit demselben Klon soll nichts ändern -
    sonst sähe jedes Nachsehen im Diff aus wie ein Auffrischen.
    """
    zeilen = [
        ANFANG,
        "",
        "## NeonPlan 3D",
        "",
        f"- Quelle: {QUELLE}",
        f"- Commit: `{commit}`",
        f"- Fassung: {fassung}",
        "- Lizenz: MIT - der Text liegt als `neonplan/LICENSE` bei und reist mit",
        "- Zustand: **unverändert**. Byte für Byte die gebauten Dateien aus",
        f"  `{FRONTEND.as_posix()}/` des Commits oben, ohne den Ordner `lang/`",
        f"- Umfang: {len(summen)} Dateien, {groesse} Bytes; die SHA-256 jeder Datei steht in",
        "  `pruefsummen.json`, und `hub/tests/test_haus3d_paket.py` vergleicht damit",
        "",
        ENDE,
    ]
    return "\n".join(zeilen)


def abschnitt_einsetzen(text: str, abschnitt: str) -> str:
    """Den festen Teil ersetzen, alles andere stehen lassen (rein, testbar)."""
    start = text.find(ANFANG)
    ende = text.find(ENDE)
    if start < 0 or ende < start:
        kopf = text.rstrip("\n")
        return (kopf + "\n\n" if kopf else "") + abschnitt + "\n"
    return text[:start] + abschnitt + text[ende + len(ENDE) :]


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    klon = Path(sys.argv[1]).resolve()
    frontend = klon / FRONTEND
    lizenz = klon / "LICENSE"
    if not (frontend / "neonplan3d.js").is_file() or not lizenz.is_file():
        print(f"{klon} sieht nicht aus wie ein Klon von NeonPlan 3D ({FRONTEND}/neonplan3d.js fehlt).")
        return 1

    # Vor allem anderen: Ein Verweis als ``frontend`` oder als einer der
    # Ordner (auch einer ins Leere) und alles, was das Skript nicht kennt.
    for ort in (frontend, *(frontend / name for name in ORDNER)):
        verweis = verweis_im_weg(klon, ort)
        if verweis is not None:
            print(f"{verweis} ist ein Verweis - das kopiere ich nicht.")
            return 1
    unbekannt = uebersehen(frontend)
    if unbekannt:
        print(f"Im Ordner {FRONTEND}/ liegt, was dieses Skript nicht kennt:")
        for name in unbekannt:
            print(f"  {name}")
        print(
            "Das Original liefert den ganzen Ordner aus - hier gäbe es dafür ein 404.\n"
            "Entweder in ORDNER aufnehmen (dann kommt es mit) oder in AUSGENOMMEN\n"
            "eintragen, mit Begründung. Bis dahin hole ich nichts."
        )
        return 1

    commit = commit_lesen(klon)
    fassung = fassung_lesen(klon)
    dateien = [(frontend / rel, rel) for rel in auswahl(frontend)]
    dateien.append((lizenz, Path("LICENSE")))

    # Erst alles lesen und prüfen, dann erst den Zielordner anfassen: Ein
    # halb kopierter Stand mit alten Prüfsummen wäre schlimmer als gar keiner.
    inhalte: dict[str, bytes] = {}
    for quelle, rel in dateien:
        verweis = verweis_im_weg(klon, quelle)
        if verweis is not None:
            print(f"{verweis} ist ein Verweis - das kopiere ich nicht.")
            return 1
        inhalt = quelle.read_bytes()
        if ist_lfs_zeiger(inhalt):
            print(f"{quelle} ist nur ein Zeiger von Git LFS - im Klon zuerst `git lfs pull`.")
            return 1
        if not inhalt:
            print(f"{quelle} ist leer.")
            return 1
        inhalte[rel.as_posix()] = inhalt
    if fassung.encode() not in inhalte["neonplan3d.js"]:
        # Das Bündel trägt seine Fassung als Zeichenkette. Fehlt sie, sind
        # Manifest und Bündel nicht derselbe Stand (Bau vergessen).
        print(f"Das Hauptbündel nennt die Fassung {fassung} des Manifests nicht.")
        return 1

    # Nur der eigene Ordner wird geleert - was früher mitkam und heute
    # fehlt, soll nicht als Leiche weiter ausgeliefert werden.
    if ZIEL.exists():
        shutil.rmtree(ZIEL)
    summen: dict[str, str] = {}
    for rel, inhalt in sorted(inhalte.items()):
        ort = ZIEL / rel
        ort.parent.mkdir(parents=True, exist_ok=True)
        ort.write_bytes(inhalt)
        summen[rel] = hashlib.sha256(inhalt).hexdigest()

    SUMMEN.write_text(
        json.dumps(
            {"quelle": QUELLE, "commit": commit, "fassung": fassung, "dateien": summen},
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    groesse = sum(len(inhalt) for inhalt in inhalte.values())
    alt = HERKUNFT.read_text(encoding="utf-8") if HERKUNFT.exists() else ""
    HERKUNFT.write_text(
        abschnitt_einsetzen(alt, herkunft_abschnitt(commit, fassung, summen, groesse)),
        encoding="utf-8",
    )

    print(f"NeonPlan 3D {fassung} ({commit[:7]}): {len(summen)} Dateien, {groesse} Bytes")
    for rel in summen:
        print(f"  {rel}")
    print(f"Prüfsummen: {SUMMEN.relative_to(WURZEL)}")
    print(f"Herkunft:   {HERKUNFT.relative_to(WURZEL)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
