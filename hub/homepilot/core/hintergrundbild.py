"""Ein Hintergrundbild für die Startseite (Punkt 800).

Ein einziges Bild fürs ganze Haus, hinter den Kacheln der Startseite. Es
liegt wie die Zimmerfotos (core/raumbilder.py) als **Datei neben der
Datendatei** und nicht darin: Die Datendatei wird bei jeder Änderung ganz
geschrieben und bei jedem Start ganz gelesen, und ein halbes Megabyte
Base64 darin machte aus Millisekunden Sekunden.

**Warum ein fester Dateiname.** Es gibt genau ein Bild, also braucht es
keinen Hash wie bei den Zimmern. Die Endung hängt am Format; wer erst ein
PNG und später ein JPEG wählt, behält nicht beide (``schreiben``).

**Was hier nicht steht:** wie hell das Bild gedämpft wird, damit Schrift
darauf lesbar bleibt. Das entscheidet die App - sie kennt das Design
(``app/src/lib/hintergrundbild.ts``). Der Hub liefert das Bild, wie es kam.

Formate, Grösse und Fehlertexte sind die der Zimmerfotos - ein zweites
Regelwerk für dasselbe Foto aus derselben Galerie wäre nur eine zweite
Fehlerquelle (``raumbilder.entpacke``).
"""

from __future__ import annotations

import logging
from pathlib import Path

from . import raumbilder

log = logging.getLogger(__name__)

#: Dateiname ohne Endung.
NAME = "startseite"


def ordner(data_file: str | None) -> Path | None:
    """Wo das Bild liegt. Ohne Datendatei (Tests, Demo) auch kein Ort."""
    if not data_file:
        return None
    return Path(data_file).parent / "hintergrund"


def pfad(folder: Path | None) -> Path | None:
    """Die Datei, wenn es das Bild gibt (rein lesend, testbar)."""
    if folder is None:
        return None
    for suffix in raumbilder.TYPEN.values():
        kandidat = folder / f"{NAME}{suffix}"
        if kandidat.is_file():
            return kandidat
    return None


def stand(folder: Path | None) -> int | None:
    """Von wann das Bild ist (Unix-Sekunden) - None, wenn es keines gibt.

    Die Zeit reist mit, weil die App sie an die Bildadresse hängt: Der Hub
    lässt das Bild ein Jahr zwischenspeichern, ein neues Foto ist damit eine
    neue Adresse statt eines alten Bildes im Speicher.
    """
    datei = pfad(folder)
    if datei is None:
        return None
    try:
        return int(datei.stat().st_mtime)
    except OSError:
        return None


def schreiben(folder: Path, daten: bytes, suffix: str) -> None:
    """Das Bild ablegen - und die alte Fassung mitnehmen.

    Erst schreiben, dann die anderen Endungen wegräumen: Bricht es
    dazwischen ab, steht lieber ein Bild zu viel da als keines.
    """
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{NAME}{suffix}").write_bytes(daten)
    for andere in raumbilder.TYPEN.values():
        if andere != suffix:
            _still_weg(folder / f"{NAME}{andere}")


def loeschen(folder: Path | None) -> bool:
    """Das Bild entfernen. True, wenn es eines gab."""
    if folder is None:
        return False
    weg = False
    for suffix in raumbilder.TYPEN.values():
        weg = _still_weg(folder / f"{NAME}{suffix}") or weg
    return weg


def medientyp(datei: Path) -> str:
    """Der Inhaltstyp zur Endung (rein, testbar)."""
    gegenteil = {suffix: typ for typ, suffix in raumbilder.TYPEN.items()}
    return gegenteil.get(datei.suffix, "image/jpeg")


def _still_weg(datei: Path) -> bool:
    """Löschen, ohne aufzufallen: Ein Bild ist eine Zugabe, kein Zustand."""
    try:
        datei.unlink()
        return True
    except FileNotFoundError:
        return False
    except OSError:
        log.warning("Hintergrundbild %s liess sich nicht entfernen", datei.name)
        return False
