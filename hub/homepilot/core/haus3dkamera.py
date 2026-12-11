"""Kamerablick im 3D-Haus: was die Seite von den Kameras wissen darf (Punkt 786).

Alles hier ist rein und testbar: keine Ein- und Ausgabe, keine Uhr
(``jetzt_s`` kommt von aussen), kein Hub. Die Route (``api/routes/haus3d.py``)
reicht Geräte, Plan und Konto herein und bekommt fertige Zahlen heraus; das
Bild selbst liegt in ``core/haus3dbild.py``.

Was die Seite bekommt, ist **eine Ansicht** der Kamera, nie das Gerät:
Zustand, Bewegung, Erkennungen mit Alter, ihr Ort im Plan und der Fächer, den
sie überblickt. Keine Adresse, keine Zugangsdaten, keine Koordinaten, nicht
die Kennung des Hubs - nur die Kennung der Oberfläche (``camera.…``), die
NeonPlan ohnehin kennt.

Zwei Grenzen, die man dem Code nicht ansieht:

* **Der Fächer kennt Wände, keine Möbel und keine Türen.** Der Plan führt
  Türen und Fenster als Öffnungen an einer Wand, nicht als Lücke darin; das
  Sichtfeld endet dort also ebenso. Ehrlicher, als eine Tür zu raten - und
  darum steht es in der Doku als Grenze.
* **Die Spur ist eine Reihenfolge, kein Weg.** Sie sagt, welche Kamera nach
  welcher zuletzt Bewegung meldete. Sie unterscheidet nicht zwei Personen und
  weiss nichts von dem, was zwischen den Kameras liegt.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from datetime import datetime
from typing import Any

from .users import Role, kid_rooms

# Wie lange eine Erkennung als «jetzt» gilt - dieselbe Zahl wie
# ERKENNUNG_HOECHSTENS_S in integrations/unifi_protect.py (Punkt 578): Was
# Protect länger als fünf Minuten «erkennt», ist ein Bewohner, kein Besucher.
FRISCHE_S = 300.0

# Was als Abzeichen am Ort der Kamera erscheint.
PIN_ARTEN = ("person", "vehicle", "animal", "package")

# Zwei Kameras gehören zur selben Spur, wenn zwischen ihren letzten Meldungen
# höchstens so viel Zeit liegt.
SPUR_LUECKE_S = 120.0

# Was NeonPlan selbst zeichnet, wenn der Plan nichts sagt (am laufenden Bild
# nachgemessen): eine Deckenkamera sieht rundum und nahe, eine andere 90°
# und weiter. Der Plan bleibt dabei unberührt.
STANDARD_OEFFNUNG = 90.0
STANDARD_REICHWEITE = 4.5
DECKE_OEFFNUNG = 360.0
DECKE_REICHWEITE = 3.0
# Was der Hub aus einem Plan höchstens zeichnet: Zahlen aus einer Datei, die
# jemand eingespielt hat, sind nicht gesichert.
MIN_REICHWEITE = 0.3
MAX_REICHWEITE = 25.0
MIN_OEFFNUNG = 5.0
# So viele Strahlen je Fächer; 24 genügen für 90°, rundum braucht mehr.
STRAHLEN = 24
STRAHLEN_RUNDUM = 36
# Wie viele Namen «Im Blickfeld» nennt - ein Blatt ist kein Verzeichnis.
MAX_IM_BLICK = 12
# Höhe des Markers über dem Boden, wenn der Plan keine nennt: unter der Decke
# bei einer Deckenkamera, sonst auf Augenhöhe der Wand.
HOEHE_WAND = 2.0
DECKE_ABSTAND = 0.15

SATZ_OFFLINE = "Die Kamera meldet sich gerade nicht."
SATZ_PRIVAT = "Die Kamera ist im Privatmodus - sie zeigt kein Bild."
SATZ_TESTMODUS = "Im Testmodus zeigt der Hub keine Kamerabilder."

Wand = tuple[float, float, float, float]


def _zahl(wert: Any, ersatz: float | None = None) -> float | None:
    """Eine endliche Zahl oder ``ersatz`` (rein, testbar).

    Zahlen im Plan stammen aus einer Datei, die jemand eingespielt hat:
    ``NaN``, ``Infinity`` und ein Wahrheitswert sind keine Zahlen.
    """
    if isinstance(wert, bool) or not isinstance(wert, (int, float)):
        return ersatz
    if not math.isfinite(wert):
        return ersatz
    return float(wert)


# ── Wer darf überhaupt Kameras sehen ────────────────────────────────────


def kameras_sichtbar_fuer(role: str, rooms: list[str], simple_rooms: list[str]) -> bool:
    """Gibt es für dieses Konto im 3D-Haus Kameras? (rein, testbar)

    Entscheid des Hausherrn: Ein Kind sieht nur die Kameras seiner Räume, und
    **ein Kind ohne Raumliste sieht keine** - sonst gäbe «keine Einschränkung»
    ihm das ganze Haus samt Haustürkamera. Das Gast-Konto kommt gar nicht erst
    herein (``bewohner``), steht hier aber vorsichtshalber ebenfalls draussen.
    Welche Kamera es innerhalb dessen ist, entscheidet weiter die
    Raumschranke (``User.may_see``)."""
    if role == Role.GUEST:
        return False
    return not (role == Role.KID and not kid_rooms(role, rooms, simple_rooms))


def ohne_gesperrte_kameras(
    geraete: Iterable[dict[str, Any]], role: str, rooms: list[str], simple_rooms: list[str]
) -> list[dict[str, Any]]:
    """Die Geräteliste, bei der die Kameras fehlen, die dieses Konto nicht sieht (rein, testbar).

    Eine Stelle für alles, was das 3D-Haus aus dem Hub liest - der Stand, der
    WebSocket und die Kameraliste -, damit die Mengen nicht auseinanderlaufen:
    Eine Kamera, die der Stand verschweigt, nennt auch «Im Blickfeld» nicht."""
    liste = list(geraete)
    if kameras_sichtbar_fuer(role, rooms, simple_rooms):
        return liste
    return [g for g in liste if str(g.get("kind") or "") != "camera"]


# ── Ansicht einer Kamera ────────────────────────────────────────────────


def _alter_s(zeit: Any, jetzt_s: float) -> float | None:
    """Sekunden seit einem ISO-Zeitpunkt - ``None``, wenn unlesbar (rein, testbar)."""
    if not isinstance(zeit, str) or not zeit:
        return None
    try:
        gemeint = datetime.fromisoformat(zeit)
    except ValueError:
        return None
    try:
        s = gemeint.timestamp()
    except (OverflowError, OSError, ValueError):
        return None
    return max(0.0, jetzt_s - s)


def _roh(entity: dict[str, Any]) -> dict[str, Any]:
    """Der rohe Zustand der Integration oder ein leeres Wörterbuch (rein, testbar)."""
    roh = entity.get("state")
    return roh if isinstance(roh, dict) else {}


def lage_der(entity: dict[str, Any]) -> str:
    """``online``, ``privat`` oder ``offline`` (rein, testbar)."""
    roh = _roh(entity)
    erreichbar = bool(entity.get("available", True)) and str(roh.get("state") or "").lower() != "offline"
    if not erreichbar:
        return "offline"
    return "privat" if str(roh.get("privacy") or "").lower() == "on" else "online"


def ansicht(
    entity: dict[str, Any], ha_id: str, bereich: str | None, jetzt_s: float
) -> dict[str, Any]:
    """Was die Seite von **einer** Kamera wissen darf (rein, testbar).

    Nur Zustand, Bewegung und Erkennungen - kein Bild, keine Adresse, keine
    Zugangsdaten. Eine Erkennung zählt, solange sie läuft oder höchstens
    ``FRISCHE_S`` her ist; was älter ist, steht gar nicht erst darin. Läuft
    eine Erkennung, ohne dass der Hub einen Zeitpunkt kennt, ist sie «jetzt»
    (``vor_s`` 0) - sonst fehlte sie in der Reihenfolge der Spur.
    Eine Kamera, die sich nicht meldet oder im Privatmodus ist, hat keine
    laufende Bewegung und keine laufende Erkennung: Was sie zuletzt sah,
    bleibt höchstens als Alter stehen."""
    roh = _roh(entity)
    lage = lage_der(entity)
    erreichbar = lage != "offline"

    bewegung_alter = _alter_s(roh.get("last_motion"), jetzt_s)
    aktiv = str(roh.get("motion") or "").lower() == "on" and erreichbar
    vor_s: int | None = None if bewegung_alter is None else round(bewegung_alter)
    if aktiv and vor_s is None:
        vor_s = 0
    if vor_s is not None and vor_s > FRISCHE_S and not aktiv:
        vor_s = None
    bewegung = {"aktiv": aktiv, "vor_s": vor_s}

    erkannt: list[dict[str, Any]] = []
    for art in PIN_ARTEN:
        laeuft = str(roh.get(f"detected_{art}") or "").lower() == "on" and erreichbar
        alter = _alter_s(roh.get(f"last_{art}"), jetzt_s)
        if alter is None:
            if not laeuft:
                continue
            seit: int | None = 0
        else:
            seit = round(alter)
            if seit > FRISCHE_S and not laeuft:
                continue
        erkannt.append({"art": art, "aktiv": laeuft, "vor_s": seit})

    jung = [e["vor_s"] for e in erkannt if e["vor_s"] is not None]
    if bewegung["vor_s"] is not None:
        jung.append(bewegung["vor_s"])
    return {
        "id": ha_id,
        "name": str(entity.get("name") or entity.get("label") or ha_id),
        "bereich": bereich,
        "lage": lage,
        "bewegung": bewegung,
        "erkannt": erkannt,
        # Ob es ein Bild gibt - nicht, ob diese Person es sehen darf (das
        # sagt ``bild_erlaubt``): Eine Kamera, die nicht da ist oder im
        # Privatmodus, zeigt keines.
        "bild": lage == "online",
        "zuletzt_s": min(jung) if jung else None,
    }


def hinweis_zum_bild(lage: str, probekonto: bool) -> str | None:
    """Warum es von dieser Kamera kein Bild gibt - ein deutscher Satz oder ``None`` (rein, testbar).

    Das Probierkonto sieht auch von einer Kamera, die läuft, nichts: Sein Satz
    steht an erster Stelle, damit es nicht erfährt, ob eine Kamera gerade im
    Privatmodus ist."""
    if probekonto:
        return SATZ_TESTMODUS
    if lage == "offline":
        return SATZ_OFFLINE
    if lage == "privat":
        return SATZ_PRIVAT
    return None


def bild_erlaubt(*, gast: bool, probekonto: bool, sichtbar: bool, lage: str) -> tuple[bool, str]:
    """Darf diese Person von dieser Kamera ein Bild bekommen? (rein, testbar)

    Die Reihenfolge ist Absicht: Wer die Kamera nicht sehen darf, erfährt
    nicht, dass es sie gibt (derselbe Grund wie «gibt es nicht»). Erst danach
    kommt das Probierkonto, erst danach, was an der Kamera selbst ist - sonst
    verriete die Antwort dem Probierkonto den Privatmodus.
    Gibt ``(erlaubt, grund)`` zurück; der Grund ist leer, wenn erlaubt."""
    if gast:
        return False, "gast"
    if not sichtbar:
        return False, "nicht_freigegeben"
    if probekonto:
        return False, "probekonto"
    if lage == "offline":
        return False, "offline"
    if lage == "privat":
        return False, "privat"
    return True, ""


# ── Spur ────────────────────────────────────────────────────────────────


def spur(
    kameras: list[dict[str, Any]],
    orte: dict[str, str],
    luecke_s: float = SPUR_LUECKE_S,
) -> list[dict[str, Any]]:
    """Die Kamerafolge der letzten Minuten, älteste zuerst (rein, testbar).

    Ehrlich benannt: Das ist die **Reihenfolge, in der Kameras zuletzt
    Bewegung meldeten**, kein gemessener Weg. Ohne zwei Kameras mit frischer
    Meldung gibt es keine Spur; liegt zwischen zwei Meldungen mehr als
    ``luecke_s``, bricht sie dort ab (ein neuer Anfang, keine Linie über die
    Lücke).

    ``kameras``: Ansichten (``ansicht``) - nur die, die diese Person sehen
    darf. ``orte``: Kennung → Etage aus dem Plan; eine Kamera, die nicht im
    Plan steht, hat keinen Ort und fehlt in der Spur."""
    frisch = [
        k
        for k in kameras
        if k.get("zuletzt_s") is not None and k["id"] in orte and k["zuletzt_s"] <= FRISCHE_S
    ]
    # ``zuletzt_s`` ist ein Alter: grösser heisst früher.
    frisch.sort(key=lambda k: (-k["zuletzt_s"], k["id"]))
    schritte: list[dict[str, Any]] = []
    for vorher, nachher in zip(frisch, frisch[1:], strict=False):
        pause = vorher["zuletzt_s"] - nachher["zuletzt_s"]
        if pause > luecke_s:
            continue
        schritte.append(
            {
                "von": vorher["id"],
                "nach": nachher["id"],
                "pause_s": round(pause),
                "alter_s": nachher["zuletzt_s"],
                "etagenwechsel": orte[vorher["id"]] != orte[nachher["id"]],
            }
        )
    return schritte


# ── Sichtfeld ───────────────────────────────────────────────────────────


def _strahl(x: float, z: float, dx: float, dz: float, weite: float, waende: list[Wand]) -> float:
    """Wie weit kommt ein Strahl, bis er eine Wand trifft - höchstens ``weite`` (rein, testbar)."""
    best = weite
    for ax, az, bx, bz in waende:
        ex, ez = bx - ax, bz - az
        nenner = dx * ez - dz * ex
        if abs(nenner) < 1e-12:
            continue  # parallel
        t = ((ax - x) * ez - (az - z) * ex) / nenner
        u = ((ax - x) * dz - (az - z) * dx) / nenner
        if t > 1e-6 and 0.0 <= u <= 1.0 and t < best:
            best = t
    return best


def sichtfeld(
    x: float,
    z: float,
    richtung: float,
    oeffnung: float,
    reichweite: float,
    waende: list[Wand],
) -> list[tuple[float, float]]:
    """Der Fächer, den eine Kamera überblickt, an Wänden gekappt (rein, testbar).

    ``richtung`` und ``oeffnung`` in Grad. 0° zeigt nach +z (im Plan nach
    unten), 90° nach -x (im Plan nach links) - so zeichnet es der Editor von
    NeonPlan selbst, am laufenden Bild nachgemessen. Der Fächer beginnt mit
    der Kamera selbst. Bei einer Öffnung von 360° ist es ein Ring um die
    Kamera ohne diesen Mittelpunkt: Ein Strahl zurück zum Mittelpunkt wäre
    eine Linie, wo keine hingehört.

    Eine Kamera, die selbst *in* einer Wand sitzt (ein Plan, in dem sie auf
    der Kante liegt), sieht trotzdem: Strahlen treffen ihre eigene Wand erst
    ab ``t > 0``, und ein Strahl, der längs der Wand läuft, ist parallel."""
    rundum = oeffnung >= 360.0
    n = STRAHLEN_RUNDUM if rundum else STRAHLEN
    punkte: list[tuple[float, float]] = [] if rundum else [(x, z)]
    for i in range(n + 1):
        winkel = math.radians(
            richtung - oeffnung / 2 + oeffnung * i / n if not rundum else richtung + 360.0 * i / n
        )
        dx, dz = -math.sin(winkel), math.cos(winkel)
        d = _strahl(x, z, dx, dz, reichweite, waende)
        punkte.append((round(x + dx * d, 3), round(z + dz * d, 3)))
    if rundum:
        # Der letzte Strahl fällt auf den ersten: nicht zweimal.
        punkte.pop()
    return punkte


def _stueck(a: Any, b: Any) -> Wand | None:
    """Ein Wandstück aus zwei Punkten oder ``None``, wenn es keines ist (rein, testbar)."""
    if not (isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)) and len(a) >= 2 and len(b) >= 2):
        return None
    zahlen = [_zahl(a[0]), _zahl(a[1]), _zahl(b[0]), _zahl(b[1])]
    if any(w is None for w in zahlen):
        return None
    ax, az, bx, bz = (float(w) for w in zahlen if w is not None)
    return (ax, az, bx, bz)


def waende_der_etage(etage: dict[str, Any]) -> list[Wand]:
    """Alle Wandstücke einer Etage: Raumränder und freie Wände (rein, testbar).

    Was im Plan kein Zahlenpaar ist, fehlt hier - der Plan wurde geprüft, als
    er gespeichert wurde (``core/haus3dplan.py``), doch dieses Modul liest
    ihn nur und verlässt sich darauf nicht."""
    stuecke: list[Wand] = []
    for raum in etage.get("rooms") or []:
        if not isinstance(raum, dict):
            continue
        punkte = raum.get("points") or []
        if not isinstance(punkte, list) or len(punkte) < 2:
            continue
        for i, a in enumerate(punkte):
            stueck = _stueck(a, punkte[(i + 1) % len(punkte)])
            if stueck is not None:
                stuecke.append(stueck)
    for wand in etage.get("walls") or []:
        if not isinstance(wand, dict):
            continue
        stueck = _stueck(wand.get("a"), wand.get("b"))
        if stueck is not None:
            stuecke.append(stueck)
    return stuecke


def im_feld(polygon: list[tuple[float, float]], punkt: tuple[float, float]) -> bool:
    """Liegt ein Punkt im Fächer? (rein, testbar) - Strahlensatz nach Jordan."""
    if len(polygon) < 3:
        return False
    x, z = punkt
    drin = False
    j = len(polygon) - 1
    for i, (xi, zi) in enumerate(polygon):
        xj, zj = polygon[j]
        if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi:
            drin = not drin
        j = i
    return drin


# ── Kameras im Plan ─────────────────────────────────────────────────────


def _oeffnung_und_reichweite(platz: dict[str, Any]) -> tuple[float, float, bool]:
    """Öffnung (Grad), Reichweite (m) und ob es eine Deckenkamera ist (rein, testbar).

    Der Plan nennt sie, oder NeonPlan nimmt seine Werte: unter der Decke rundum
    und nahe, sonst 90° und weiter. Zahlen ausserhalb des Sinnvollen werden
    begrenzt, nicht abgelehnt: Eine Kamera mit 4000 m Reichweite wäre sonst
    eine Kamera ohne Fächer."""
    decke = platz.get("mount") == "ceiling"
    oeffnung = _zahl(platz.get("fov"))
    reichweite = _zahl(platz.get("reach"))
    if oeffnung is None or oeffnung <= 0:
        oeffnung = DECKE_OEFFNUNG if decke else STANDARD_OEFFNUNG
    if reichweite is None or reichweite <= 0:
        reichweite = DECKE_REICHWEITE if decke else STANDARD_REICHWEITE
    return (
        max(MIN_OEFFNUNG, min(360.0, oeffnung)),
        max(MIN_REICHWEITE, min(MAX_REICHWEITE, reichweite)),
        decke,
    )


def kameraplaetze(building: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Wo im Plan welche Kamera hängt, samt gekapptem Fächer (rein, testbar).

    Schlüssel ist die Kennung der Oberfläche (``camera.…``). Hängt eine Kamera
    zweimal im Plan, gilt die erste. Der Fächer ist schon gerechnet - das
    kostet je Kamera 25 bis 37 Strahlen gegen alle Wände der Etage, und der
    Plan ändert sich selten: Die Route hebt das Ergebnis je Revision auf."""
    aus: dict[str, dict[str, Any]] = {}
    for etage in building.get("floors") or []:
        if not isinstance(etage, dict):
            continue
        waende = waende_der_etage(etage)
        hoehe_etage = _zahl(etage.get("height"), 2.5) or 2.5
        for platz in etage.get("placements") or []:
            if not isinstance(platz, dict):
                continue
            kennung = str(platz.get("entity_id") or "")
            if not kennung.startswith("camera.") or kennung in aus:
                continue
            x = _zahl(platz.get("x"))
            z = _zahl(platz.get("z"))
            if x is None or z is None:
                continue
            richtung = _zahl(platz.get("rotation"), 0.0) or 0.0
            oeffnung, reichweite, decke = _oeffnung_und_reichweite(platz)
            y = _zahl(platz.get("y"))
            if y is None:
                y = hoehe_etage - DECKE_ABSTAND if decke else HOEHE_WAND
            aus[kennung] = {
                "etage": str(etage.get("id")),
                "etage_name": str(etage.get("name") or ""),
                "x": round(x, 3),
                "y": round(y, 3),
                "z": round(z, 3),
                "richtung": round(richtung, 2),
                "oeffnung": round(oeffnung, 2),
                "reichweite": round(reichweite, 2),
                "decke": decke,
                "fach": [list(p) for p in sichtfeld(x, z, richtung, oeffnung, reichweite, waende)],
            }
    return aus


def geraeteplaetze(building: dict[str, Any]) -> list[tuple[str, str, float, float]]:
    """Alle platzierten Geräte ausser Kameras: (Etage, Kennung, x, z) (rein, testbar)."""
    aus: list[tuple[str, str, float, float]] = []
    for etage in building.get("floors") or []:
        if not isinstance(etage, dict):
            continue
        for platz in etage.get("placements") or []:
            if not isinstance(platz, dict):
                continue
            kennung = str(platz.get("entity_id") or "")
            x = _zahl(platz.get("x"))
            z = _zahl(platz.get("z"))
            if kennung and not kennung.startswith("camera.") and x is not None and z is not None:
                aus.append((str(etage.get("id")), kennung, x, z))
    return aus


def blick_kennungen(
    etage: str, fach: list[list[float]], plaetze: list[tuple[str, str, float, float]]
) -> list[str]:
    """Die Kennungen der Geräte im Fächer einer Kamera, ohne Rücksicht auf Rechte (rein, testbar).

    Nie an die Seite weitergeben: Erst ``im_blick`` filtert auf das, was die
    fragende Person sehen darf. Das hier ist nur der Teil, der sich mit dem
    Plan ändert und darum je Revision aufgehoben werden kann."""
    polygon = [(p[0], p[1]) for p in fach]
    return [k for (e, k, x, z) in plaetze if e == etage and im_feld(polygon, (x, z))]


def im_blick(kennungen: list[str], namen: dict[str, str], hoechstens: int = MAX_IM_BLICK) -> list[str]:
    """Namen der Geräte im Fächer - nur solche, die die fragende Person sehen darf (rein, testbar).

    ``namen`` enthält ausschliesslich die für sie sichtbaren Geräte: Was dort
    fehlt, steht auch nicht in der Antwort, nicht einmal als «ein Gerät».
    Doppelte Namen (zwei «Lampe») bleiben stehen - es sind zwei Geräte."""
    aus = [namen[k] for k in kennungen if k in namen]
    return aus[:hoechstens]


# ── Zugriffsprotokoll ───────────────────────────────────────────────────

# So viele Kameras meldet die Seite höchstens auf einmal (die Wand zeigt
# Kacheln, kein Verzeichnis).
MAX_ZUGRIFF_KAMERAS = 24
# Das Zugriffsprotokoll des Hubs fasst 1000 Zeilen, gemeinsam mit den Schlössern
# und allem, was geschaltet wird. Wer ein Blatt wieder und wieder öffnet, darf
# es nicht füllen: Dieselbe Person und dieselbe Kamera stehen höchstens alle
# so viele Sekunden einmal darin.
PROTOKOLL_PAUSE_S = 30.0
# Ein Bild, das der Hub ausliefert, ohne dass die Seite das Öffnen gemeldet hat
# (ein Aufruf mit dem Token von Hand, eine Seite, deren Meldung verloren ging),
# zählt als **neuer Aufruf**, wenn so lange kein Bild an dieselbe Person und
# Kamera ging. Eine Wand holt alle drei Sekunden ein Bild: ohne diese Lücke
# stünde sie alle 30 Sekunden wieder im Protokoll, mit ihr einmal je Zusehen.
BILD_LUECKE_S = 60.0
# Wie viele Zeilen ein Konto je Stunde ins Protokoll bringen darf. Die Pause
# oben hält nur enge Schleifen auf: Wer alle 31 Sekunden die Wand mit sechzehn
# Kameras öffnet, schriebe in einer Stunde 1800 Zeilen und ersetzte den ganzen
# Puffer samt dem, was andere darin hinterliessen. Wer so viele Zeilen braucht,
# sieht etwas anderes als nach Kameras; die Obergrenze liegt weit über dem, was
# ein Haushalt an einem Tag ansieht.
ZEILEN_JE_STUNDE = 120
ZUGRIFF_WIE = {"blatt": "Blatt", "wand": "Wand"}
BILD_TEXT = "Kamerabild angesehen (3D-Haus)"


def zugriffstext(wie: str) -> str | None:
    """Was ins Zugriffsprotokoll kommt - nur *dass* und *wo*, nie ein Bild (rein, testbar).

    ``None`` für eine Art, die es nicht gibt. Die App zeigt unbekannte Befehle
    roh an; darum steht hier ein lesbarer Satz. ``bild`` gibt es hier nicht: Das
    schreibt allein der Hub selbst, wenn er ein Bild ausliefert (``BILD_TEXT``) -
    die Seite darf es nicht melden."""
    art = ZUGRIFF_WIE.get(wie)
    return None if art is None else f"Kamerabild angesehen (3D-Haus, {art})"


class Protokollpause:
    """Wer eine Kamera wann zuletzt ins Protokoll brachte (Punkt 786).

    Keine Uhr im Kopf: ``jetzt_s`` kommt von aussen. Die Listen bleiben klein,
    weil bei jeder Frage abgelaufene Einträge hinausgehen und die Route nur
    Kameras einträgt, die es gibt und die diese Person sehen darf.

    Zwei Wege führen ins Protokoll, und beide laufen durch diese Klasse: die
    Meldung der Seite («Wand» oder «Blatt» geöffnet, ``faellig``) und das Bild
    selbst (``bild_ausgeliefert``) - das zweite für den Fall, dass die Seite
    nichts gemeldet hat. Für dieselbe Person und Kamera steht innerhalb der
    Pause nur eine Zeile: Kommt die Meldung der Seite zuerst, trägt sie «Wand»
    oder «Blatt»; kommt das Bild zuerst, steht die Zeile ohne diese Angabe."""

    def __init__(
        self,
        pause_s: float = PROTOKOLL_PAUSE_S,
        bild_luecke_s: float = BILD_LUECKE_S,
        je_stunde: int = ZEILEN_JE_STUNDE,
    ) -> None:
        self._pause = pause_s
        self._luecke = bild_luecke_s
        self._je_stunde = je_stunde
        self._zuletzt: dict[tuple[str, str, str], float] = {}
        self._bild: dict[tuple[str, str], float] = {}
        self._zeilen: dict[str, list[float]] = {}
        # Wer am Budget gescheitert ist und noch nicht darauf hingewiesen wurde / wann zuletzt hingewiesen.
        self._abgewiesen: set[str] = set()
        self._hinweis: dict[str, float] = {}

    def _vergessen(self, jetzt_s: float) -> None:
        for schluessel in [k for k, t in self._zuletzt.items() if jetzt_s - t >= self._pause]:
            del self._zuletzt[schluessel]
        for paar in [k for k, t in self._bild.items() if jetzt_s - t >= self._luecke]:
            del self._bild[paar]
        for wer in list(self._zeilen):
            self._zeilen[wer] = [t for t in self._zeilen[wer] if jetzt_s - t < 3600.0]
            if not self._zeilen[wer]:
                del self._zeilen[wer]
        for wer in [k for k, t in self._hinweis.items() if jetzt_s - t >= 3600.0]:
            del self._hinweis[wer]

    def _frei(self, wer: str) -> bool:
        if len(self._zeilen.get(wer, ())) < self._je_stunde:
            return True
        self._abgewiesen.add(wer)
        return False

    def budget_hinweis(self, wer: str, jetzt_s: float) -> bool:
        """Soll das Log jetzt sagen, dass dieses Konto sein Stundenbudget verbraucht hat? (rein bis auf das Merken)

        Ja, wenn eine Zeile für ``wer`` am Budget gescheitert ist und seit einer Stunde
        nicht darauf hingewiesen wurde - also höchstens einmal je Stunde und Konto. Ohne
        das schwiege das Protokoll still: Eine Wand mit sechzehn Kameras braucht das
        Budget nach acht Öffnungen auf, und danach stünde jede Betrachtung bis zur
        nächsten Stunde nicht im Zugriffsprotokoll, ohne dass es jemand erführe (auch
        bewusst herbeiführbar). Die Zusage «wer hat die Haustürkamera angesehen» gilt
        nur im Rahmen des Budgets - wenigstens das Log soll sagen, wann es griff."""
        self._vergessen(jetzt_s)
        if wer not in self._abgewiesen:
            return False
        self._abgewiesen.discard(wer)
        if wer in self._hinweis:
            return False
        self._hinweis[wer] = jetzt_s
        return True

    def faellig(self, wer: str, kamera: str, wie: str, jetzt_s: float) -> bool:
        """Soll dieser Zugriff ins Protokoll? Merkt sich die Antwort (rein bis auf das Merken).

        Nein, wenn dieselbe Person und Kamera in derselben Art noch in der Pause
        stehen, wenn das Bild sie schon eingetragen hat (``bild``) oder wenn das
        Konto in der letzten Stunde seine Zeilen verbraucht hat."""
        self._vergessen(jetzt_s)
        if (wer, kamera, wie) in self._zuletzt or (wer, kamera, "bild") in self._zuletzt:
            return False
        if not self._frei(wer):
            return False
        self._zuletzt[(wer, kamera, wie)] = jetzt_s
        self._zeilen.setdefault(wer, []).append(jetzt_s)
        return True

    def bild_ausgeliefert(self, wer: str, kamera: str, jetzt_s: float) -> bool:
        """Hat der Hub eben ein Bild ausgeliefert - gehört dafür eine Zeile ins Protokoll?

        Ja, wenn dieses ein **neuer Aufruf** ist (``BILD_LUECKE_S`` lang ging kein
        Bild an dieselbe Person und Kamera) und weder die Seite noch ein früheres
        Bild die Person und Kamera in der Pause schon eingetragen haben - in
        welcher Art auch immer. Merkt sich beides."""
        self._vergessen(jetzt_s)
        neu = (wer, kamera) not in self._bild
        self._bild[(wer, kamera)] = jetzt_s
        if not neu:
            return False
        if any((wer, kamera, wie) in self._zuletzt for wie in (*ZUGRIFF_WIE, "bild")):
            return False
        if not self._frei(wer):
            return False
        self._zuletzt[(wer, kamera, "bild")] = jetzt_s
        self._zeilen.setdefault(wer, []).append(jetzt_s)
        return True

    def umfang(self) -> int:
        return len(self._zuletzt)
