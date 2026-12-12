"""Wo hat sich etwas bewegt? Die Raumbelegung für Durchsage und «Musik folgt der Bewegung» (Punkt 788, 790).

Zwei Funktionen des 3D-Hauses stellen dieselbe Frage an die Melder im Haus: Die **Durchsage** («nur
dorthin, wo jemand ist») und die **Musik, die der Bewegung folgt**. Beide lasen sie zuerst je für
sich - und zwei Lesarten derselben Melder gehen früher oder später auseinander: Die eine hielte ein
Zimmer für belegt, das die andere für leer hält. Darum steht das Lesen **einmal** hier; die Durchsage
führt ihre alten Namen (``belegung``, ``melder_raeume``, ``ist_melder``) als Verweise weiter.

Alles hier ist rein und testbar: keine Uhr (``jetzt`` kommt von aussen), kein Hub, keine Ausgabe.
Geräte sind die Wörterbücher, die ``ctx.visible`` liefert (``Entity.as_dict``) - und zwar die Liste,
die die Person **sehen darf**: Ein Zimmer, das sie nicht sieht, hat für sie keinen Melder und keine
Bewegung.

Drei Dinge, die man der Datei nicht ansieht:

* **«Belegt» heisst: dort hat sich etwas bewegt - nicht, dass jemand dort sitzt.** Ein Melder fällt
  nach ein bis fünf Minuten auf «aus», auch wenn jemand still am Tisch sitzt. Der Hub weiss nicht,
  *wer* sich bewegt: ein Kind, ein Haustier, ein Luftzug am Vorhang.
* **Nur Bewegungsfelder werden gelesen, nie ein Bild.** Eine Kamera zählt mit ihrer erkannten
  Bewegung oder Person (``motion``, ``detected_*``, ``last_motion``), höchstens ``KAMERA_S`` alt.
* **Eine Kamera, die über ihre Bewegung nichts sagt, ist hier kein Melder.** Eine einfache Kamera
  ohne ``last_motion`` und ohne ``motion`` hat keine Auskunft über das Kommen und Gehen; sie als
  «still seit unbekannt» mitzuzählen, liesse jedes Zimmer, in dem sie hängt, für die Musik
  unbrauchbar werden (``bewegungsstand``).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

#: Wie lange nach dem letzten «an» ein Zimmer noch als belegt gilt.
NACHLAUF_S = 600.0
#: Wie lange eine Kamerabewegung zählt - dieselbe Frist wie die App
#: (``KAMERA_BEWEGUNG_MS`` in ``app/src/lib/bewegung.ts``); ein Test liest sie dort.
KAMERA_S = 180.0

MELDER_KLASSEN = ("motion", "occupancy", "presence")
MELDER_WOERTER = ("bewegung", "präsenz", "praesenz", "motion", "presence")


def art_von(geraet: Mapping[str, Any]) -> str:
    """Die Geräteart als Text, ob Aufzählung oder schon Text (rein, testbar)."""
    art = geraet.get("kind")
    return str(getattr(art, "value", art))


def raeume_von(geraet: Mapping[str, Any]) -> list[str]:
    """Alle Zimmer eines Geräts (rein, testbar): ``rooms`` zuerst, sonst ``room``."""
    zimmer = [str(r) for r in (geraet.get("rooms") or []) if r]
    if not zimmer and geraet.get("room"):
        zimmer = [str(geraet["room"])]
    return zimmer


def ist_melder(geraet: Mapping[str, Any]) -> bool:
    """Meldet dieses Gerät Bewegung? (rein, testbar) - wie ``alarm_rules.ist_bewegung`` und die App."""
    art = art_von(geraet)
    if art == "camera":
        return True
    if art != "binary_sensor":
        return False
    klasse = str((geraet.get("state") or {}).get("device_class") or "").lower()
    if klasse:
        return klasse in MELDER_KLASSEN
    name = str(geraet.get("name") or "").lower()
    return any(wort in name for wort in MELDER_WOERTER)


def _epoche(wert: Any) -> float | None:
    """Ein Zeitpunkt (Protect meldet ``last_motion`` als ISO-Text) in Sekunden seit 1970 (rein, testbar)."""
    if isinstance(wert, bool):
        return None
    if isinstance(wert, (int, float)):
        return float(wert)
    try:
        return datetime.fromisoformat(str(wert)).timestamp()
    except ValueError:
        return None


@dataclass(frozen=True)
class Lesung:
    """Was ein einzelner Melder gerade sagt: ``an`` und, wenn er nicht an ist, seit wann er still ist.

    ``still_seit`` ist der Zeitpunkt (Sekunden seit 1970), zu dem die Bewegung zuletzt war - bei einem
    Melder der Wechsel auf «aus», bei einer Kamera ``last_motion``. ``None``: unbekannt."""

    an: bool
    still_seit: float | None = None


def lesen(geraet: Mapping[str, Any], jetzt: float) -> Lesung | None:
    """Was sagt dieser Melder? ``None``, wenn er nichts sagt: kein Melder, nicht erreichbar, oder eine
    Kamera ohne jede Bewegungsangabe (rein, testbar)."""
    if not ist_melder(geraet) or geraet.get("available", True) is False:
        return None
    zustand = geraet.get("state") or {}
    if art_von(geraet) == "camera":
        zuletzt = _epoche(zustand.get("last_motion"))
        aktiv = str(zustand.get("motion")) == "on" or any(
            str(feld).startswith("detected_") and str(v) == "on" for feld, v in zustand.items()
        )
        sagt = zuletzt is not None or str(zustand.get("motion")) in ("on", "off") or any(
            str(feld).startswith("detected_") for feld in zustand
        )
        if not sagt:
            return None
        # Eine Bewegung, die länger als ``KAMERA_S`` her ist, zählt nicht mehr, auch wenn die
        # Kamera sie noch als aktiv führt: Ein Bild, das hängen blieb, ist keine Bewegung.
        frisch = not (zuletzt is not None and jetzt - zuletzt > KAMERA_S)
        return Lesung(an=aktiv and frisch, still_seit=zuletzt)
    wechsel = geraet.get("last_change")
    seit = float(wechsel) if isinstance(wechsel, (int, float)) and not isinstance(wechsel, bool) else None
    return Lesung(an=str(zustand.get("state")) == "on", still_seit=seit)


def belegung(geraete: Iterable[Mapping[str, Any]], jetzt: float) -> dict[str, str]:
    """Zimmer → ``"jetzt"`` oder ``"kuerzlich"`` (rein, testbar).

    «Belegt» heisst: dort hat sich etwas bewegt - nicht, dass jemand dort sitzt. Ein Melder
    auf «an» zählt «jetzt»; einer, der vor höchstens ``NACHLAUF_S`` auf «aus» fiel,
    «kürzlich». Eine Kamera zählt mit einer erkannten Sache oder Bewegung, höchstens
    ``KAMERA_S`` alt (dieselbe Frist wie die App). Zimmer ohne Melder stehen nicht in der
    Antwort. Es werden nur Bewegungsfelder gelesen, nie ein Bild."""
    ergebnis: dict[str, str] = {}
    for geraet in geraete:
        lesung = lesen(geraet, jetzt)
        if lesung is None:
            continue
        wert = ""
        if lesung.an:
            wert = "jetzt"
        elif (
            art_von(geraet) != "camera"
            and lesung.still_seit is not None
            and 0 <= jetzt - lesung.still_seit <= NACHLAUF_S
        ):
            wert = "kuerzlich"
        if not wert:
            continue
        for raum in raeume_von(geraet):
            if ergebnis.get(raum) != "jetzt":
                ergebnis[raum] = wert
    return ergebnis


def melder_raeume(geraete: Iterable[Mapping[str, Any]]) -> set[str]:
    """In welchen Zimmern gibt es überhaupt einen Melder? (rein, testbar)"""
    return {raum for geraet in geraete if ist_melder(geraet) for raum in raeume_von(geraet)}


@dataclass(frozen=True)
class Raumstand:
    """Ein Zimmer mit mindestens einem Melder, der etwas sagt: bewegt es sich jetzt, und seit wann nicht mehr?

    ``an``: ein Melder des Zimmers meldet Bewegung. ``still_seit``: wenn nicht, der späteste bekannte
    Zeitpunkt, an dem ein Melder des Zimmers zuletzt Bewegung hatte; ``None``, wenn keiner es sagt (eine
    Zeit, die keiner kennt, ist keine Stille - die Regel wartet dann)."""

    an: bool
    still_seit: float | None = None


def bewegungsstand(geraete: Iterable[Mapping[str, Any]], jetzt: float) -> dict[str, Raumstand]:
    """Zimmer → ``Raumstand``, für jedes Zimmer mit einem Melder, der etwas sagt (rein, testbar).

    Die Frage dahinter ist «seit wann ist es hier still?» - die ``belegung`` kennt nur «jetzt» und
    «kürzlich» (bis zehn Minuten), die Musik will wissen, ob es mindestens 45 Sekunden sind, und
    danach ist es nicht mehr «kürzlich», sondern lange her. Ein Zimmer mit zwei Meldern ist bewegt,
    sobald **einer** meldet; still ist es seit dem **spätesten** der bekannten Zeitpunkte (der eine
    Melder, der zuletzt Ruhe fand, bestimmt). Meldet keiner einen Zeitpunkt, ist ``still_seit`` ``None``.
    Zimmer ohne Melder fehlen - die Regel liest das als «kein Melder».

    Gleiche Lesung wie ``belegung`` (``lesen``), ein Zimmer ist also hier genau dann ``an``, wenn die
    ``belegung`` es «jetzt» nennt."""
    stand: dict[str, Raumstand] = {}
    for geraet in geraete:
        lesung = lesen(geraet, jetzt)
        if lesung is None:
            continue
        for raum in raeume_von(geraet):
            bisher = stand.get(raum)
            an = lesung.an or bool(bisher and bisher.an)
            zeiten = [t for t in (lesung.still_seit, bisher.still_seit if bisher else None) if t is not None]
            stand[raum] = Raumstand(an=an, still_seit=max(zeiten) if zeiten else None)
    return stand
