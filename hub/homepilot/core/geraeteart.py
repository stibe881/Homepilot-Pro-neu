"""Was ein Gerät im Haushalt ist, wenn die Integration es nicht weiss.

Punkt 757 der Werkbank. Gemeldet mit Bild: eine warm leuchtende
Lichtkachel «K2 Plus – An – Licht» mit Glühbirne. Der K2 Plus ist ein
3D-Drucker. Er kommt über eine allgemeine Anbindung herein, und die
meldet alles, was an und aus geht, als Licht.

Das ist mehr als ein falsches Symbol: Ein «Licht» zählt bei «3 von 14
an» mit, steht unter «Beleuchtung», und «alle Lichter aus» schaltet es
mit ab - mitten im Druck. Darum ändert die Wahl hier nicht nur das
Wort in der App, sondern die Art selbst: Was jemand «Drucker» nennt,
ist für den Hub ein Schalter und kein Licht mehr.

Nur zwischen Licht und Schalter: Beide kennen dieselben zwei Befehle,
und nur dort raten Integrationen. Aus einer Store wird kein Licht.
"""
from __future__ import annotations

import re
from typing import Any

from .entity import EntityKind

#: Schlüssel → die Art, als die der Hub das Gerät führt. Die Wörter und
#: Symbole dazu stehen in der App (lib/geraeteart.ts, GERAETEARTEN) -
#: ein Test dort hält die beiden Listen gleich.
ARTEN: dict[str, str] = {
    "licht": EntityKind.LIGHT,
    "steckdose": EntityKind.SWITCH,
    "drucker": EntityKind.SWITCH,
    "bildschirm": EntityKind.SWITCH,
    "ventilator": EntityKind.SWITCH,
    "heizung": EntityKind.SWITCH,
    "pumpe": EntityKind.SWITCH,
    "ladegeraet": EntityKind.SWITCH,
    "geraet": EntityKind.SWITCH,
}

#: Nur was an und aus geht, lässt sich umdeuten.
WAEHLBAR = (EntityKind.LIGHT, EntityKind.SWITCH)


#: «Wie gemeldet», ausdrücklich gewählt: weder eine Art noch ein Raten
#: aus dem Namen. Ohne dieses Wort käme das Geratene wieder, sobald
#: jemand die Wahl zurücknimmt.
GEMELDET = "gemeldet"

# ── Aus dem Namen schliessen ───────────────────────────────────────────
#
# Gemeldet mit Bild, zum zweiten Mal: «K2 Plus – Licht» und «Monitore –
# Licht», beide mit Glühbirne. Die Wahl «Was ist das?» gab es da schon
# (Punkt 757) - nur muss sie jemand finden und für jedes Gerät einzeln
# treffen. Wo der Name es unmissverständlich sagt, schliesst der Hub
# selbst: Ein Gerät, das «Monitore» heisst, ist kein Licht.
#
# Mit Absicht eine kurze Liste. Lampen heissen oft wie ihr Zimmer
# («Heizungsraum», «Pumpenkeller»), und ein falsch geratener Schalter
# ginge bei «alle Lichter aus» nicht mehr mit aus. Darum nur Wörter, die
# kein Zimmer sind - und nie, wenn der Name selbst von Licht spricht.

#: Steht eines davon im Namen, wird nicht geraten.
_KEIN_RATEN = re.compile(
    r"licht|lampe|leuchte|spot|birne|strahler|\bled\b|strip|light|lamp|raum|zimmer|keller", re.IGNORECASE
)

#: Art → woran man sie im Namen erkennt. Die Druckernamen sind die
#: gängigen 3D-Drucker; «K2 Plus» ist der von Creality im Büro.
_NAMEN: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "drucker",
        re.compile(
            r"drucker|printer|\b3d\b|\bk[12]\b|\bender\b|bambu|prusa|creality|voron|anycubic|elegoo",
            re.IGNORECASE,
        ),
    ),
    ("bildschirm", re.compile(r"monitor|bildschirm", re.IGNORECASE)),
    ("ventilator", re.compile(r"ventilator", re.IGNORECASE)),
    ("ladegeraet", re.compile(r"ladeger[äa]t|ladestation", re.IGNORECASE)),
)


def art_aus_name(name: Any) -> str | None:
    """Was das Gerät dem Namen nach ist - oder None (rein, testbar)."""
    text = str(name or "")
    if not text.strip() or _KEIN_RATEN.search(text):
        return None
    for art, muster in _NAMEN:
        if muster.search(text):
            return art
    return None


def art_bestimmen(gemeldet: str, gewaehlt: Any, name: Any) -> tuple[str | None, bool]:
    """Die Art, die gilt, und ob sie geraten ist (rein, testbar).

    Was jemand gewählt hat, gilt immer - auch «Licht» für ein Gerät, das
    «Monitor» heisst, und auch «wie gemeldet». Erst ohne Wahl schliesst
    der Hub aus dem Namen.
    """
    if gemeldet not in WAEHLBAR or gewaehlt == GEMELDET:
        return None, False
    art = art_pruefen(gewaehlt)
    if art is not None:
        return art, False
    geraten = art_aus_name(name)
    return geraten, geraten is not None


def art_pruefen(wert: Any) -> str | None:
    """Eine bekannte Art oder None (rein, testbar)."""
    return wert if isinstance(wert, str) and wert in ARTEN else None


def wahl_pruefen(wert: Any) -> str | None:
    """Was sich als Wahl speichern lässt: eine Art oder «wie gemeldet» (rein, testbar)."""
    return GEMELDET if wert == GEMELDET else art_pruefen(wert)


def wirksame_art(gemeldet: str, gewaehlt: Any) -> str:
    """Als was der Hub das Gerät führt (rein, testbar).

    ``gemeldet`` ist, was die Integration sagt, ``gewaehlt`` die Wahl aus
    der App. Ohne Wahl - oder bei einem Gerät, das weder Licht noch
    Schalter ist - bleibt es beim Gemeldeten.
    """
    art = art_pruefen(gewaehlt)
    if art is None or gemeldet not in WAEHLBAR:
        return gemeldet
    return ARTEN[art]
