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

from typing import Any

from .entity import EntityKind

#: Schlüssel → die Art, als die der Hub das Gerät führt. Die Wörter und
#: Symbole dazu stehen in der App (lib/geraeteart.ts, GERAETEARTEN) -
#: ein Test dort hält die beiden Listen gleich.
ARTEN: dict[str, str] = {
    "licht": EntityKind.LIGHT,
    "steckdose": EntityKind.SWITCH,
    "drucker": EntityKind.SWITCH,
    "ventilator": EntityKind.SWITCH,
    "heizung": EntityKind.SWITCH,
    "pumpe": EntityKind.SWITCH,
    "ladegeraet": EntityKind.SWITCH,
    "geraet": EntityKind.SWITCH,
}

#: Nur was an und aus geht, lässt sich umdeuten.
WAEHLBAR = (EntityKind.LIGHT, EntityKind.SWITCH)


def art_pruefen(wert: Any) -> str | None:
    """Eine bekannte Art oder None (rein, testbar)."""
    return wert if isinstance(wert, str) and wert in ARTEN else None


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
