"""3D-Haus: das Wetter draussen als kleines Bild (Punkt 785 der Werkbank).

Der Hub kennt die Wetterlage schon (``integrations/weather.py``, Open-Meteo):
Code, Temperatur, seit Punkt 785 auch Wolken und Wind. Das 3D-Haus soll sie
zeichnen - Regen, Schnee, Nebel, Wolken, Blitze -, und die Seite bekommt
dafür nicht die Entität, sondern ein **fertiges Bild** davon: was fällt, wie
stark, mit welchem Wind. Hier steht die Übersetzung, rein und ohne Hub, ohne
Uhr, ohne Netz.

Vier Dinge, die man der Datei nicht ansieht:

- **Es wird nie ein Wetter erfunden.** Fehlt der Code, ist er unbekannt, ist
  die Quelle nicht erreichbar oder der Wert älter als zwei Stunden (vier
  verpasste Abfragen), gibt es keine Lage - und die Seite zeichnet nichts.
  Ein Haus ohne Wetterbild ist ehrlicher als ein Haus mit einem Gewitter,
  das längst vorbei ist.
- **Keine Ortsdaten.** Die Antwort trägt weder Koordinaten noch den Namen des
  Ortes noch die Kennung der Entität - nur, was gezeichnet wird, und einen
  Satz fürs Fenster. Die Seite fragt im Internet nichts an; der Hub macht den
  einen Abruf, den er ohnehin macht.
- **«Gibt es nicht» und «darfst du nicht» sehen gleich aus**
  (``{"vorhanden": false}``): Eine Antwort, die beides trennt, verriete, was im
  Haus steht.
- **Das Wetter hat keinen Raum** - und gehört darum nicht unter die
  Raumschranke der Kinder. Das ist ein Entscheid des Nutzers, und er stützt
  sich darauf, dass Wetter nicht sensibel ist und nichts daran geschaltet wird.
  Er stützt sich **nicht** auf die App: Ein Kind mit Raumliste bekommt die
  Wetter-Entität dort gar nicht (``User.may_see`` verlangt einen erlaubten
  Raum, und ``darf_raum(None)`` ist dafür falsch) - das 3D-Haus zeigt ihm
  also etwas, das die Wetterkarte der App ihm vorenthält (ein Test hält auch
  das fest, damit es nicht wieder anders gelesen wird). Die Ausnahme gilt für
  diese eine Art (``darf_wetter_sehen``); für nichts anderes weicht sie die
  Schranke auf.

Dazu die Frage, die ein Test festhält: Die Tabelle ``WMO_BILD`` kennt genau
die Codes, die ``weather.WMO`` kennt - kommt einer dazu oder fällt einer weg,
bleibt sonst ein Haus bei strömendem Regen trocken.
"""

from __future__ import annotations

import math
from typing import Any, NamedTuple

from ..integrations import weather
from .users import Role

#: Älter als das gilt der Wert nicht mehr als «jetzt»: vier Abfragen zu
#: dreissig Minuten, die ausgeblieben sind.
ZU_ALT_S = 2 * 3600

#: Ab hier steht die Luft für das Auge still (km/h) ...
WIND_STILL_KMH = 8.0
#: ... und ab hier ändert sich am Bild nichts mehr (der Regen liegt schon
#: fast waagrecht).
WIND_VOLL_KMH = 70.0


class Bild(NamedTuple):
    """Was ein WMO-Code zeichnen lässt."""

    #: ``kein``, ``niesel``, ``regen``, ``eisregen``, ``schnee``
    niederschlag: str
    #: 0 (keiner) bis 3 (stark) - die Stärke steckt schon im Code
    staerke: int
    #: 0 bis 1
    nebel: float
    blitz: bool
    hagel: bool
    #: 0 bis 1: die Bewölkung, wenn die Quelle keine genauere nennt
    wolken: float


#: WMO-Code → was gezeichnet wird. Quelle der Codes: ``integrations/weather.py``
#: (``WMO``). Bewusst **nicht** übernommen ist die Zuordnung des Symbols dort
#: (82 → «thunderstorm»): Der Code 82 heisst «heftige Regenschauer», nicht
#: Gewitter - ein Blitz käme aus dem Nichts. Es blitzt nur bei 95, 96 und 99.
WMO_BILD: dict[int, Bild] = {
    0: Bild("kein", 0, 0.0, False, False, 0.05),
    1: Bild("kein", 0, 0.0, False, False, 0.20),
    2: Bild("kein", 0, 0.0, False, False, 0.55),
    3: Bild("kein", 0, 0.0, False, False, 0.95),
    45: Bild("kein", 0, 0.8, False, False, 0.90),
    48: Bild("kein", 0, 0.9, False, False, 0.90),
    51: Bild("niesel", 1, 0.1, False, False, 0.90),
    53: Bild("niesel", 2, 0.1, False, False, 0.92),
    55: Bild("niesel", 3, 0.15, False, False, 0.95),
    56: Bild("eisregen", 1, 0.1, False, False, 0.92),
    57: Bild("eisregen", 2, 0.1, False, False, 0.95),
    61: Bild("regen", 1, 0.0, False, False, 0.90),
    63: Bild("regen", 2, 0.0, False, False, 0.95),
    65: Bild("regen", 3, 0.05, False, False, 1.00),
    66: Bild("eisregen", 2, 0.0, False, False, 0.95),
    67: Bild("eisregen", 3, 0.0, False, False, 1.00),
    71: Bild("schnee", 1, 0.0, False, False, 0.90),
    73: Bild("schnee", 2, 0.05, False, False, 0.95),
    75: Bild("schnee", 3, 0.10, False, False, 1.00),
    77: Bild("schnee", 1, 0.0, False, False, 0.90),
    80: Bild("regen", 1, 0.0, False, False, 0.75),
    81: Bild("regen", 2, 0.0, False, False, 0.85),
    82: Bild("regen", 3, 0.0, False, False, 0.95),
    85: Bild("schnee", 2, 0.0, False, False, 0.85),
    86: Bild("schnee", 3, 0.05, False, False, 0.95),
    95: Bild("regen", 2, 0.0, True, False, 1.00),
    96: Bild("regen", 2, 0.0, True, True, 1.00),
    99: Bild("regen", 3, 0.0, True, True, 1.00),
}

_HIMMELSRICHTUNGEN = (
    "Nord", "Nordost", "Ost", "Südost", "Süd", "Südwest", "West", "Nordwest",
)


def _zahl(wert: Any) -> float | None:
    """Eine endliche Zahl - oder ``None`` (rein). Wahrheitswerte zählen nicht."""
    if isinstance(wert, bool):
        return None
    try:
        zahl = float(wert)
    except (TypeError, ValueError):
        return None
    return zahl if math.isfinite(zahl) else None


def _dict(wert: Any) -> dict[str, Any]:
    """Ein Wörterbuch - oder ein leeres (rein)."""
    return wert if isinstance(wert, dict) else {}


def darf_wetter_sehen(rolle: Any) -> bool:
    """Darf jemand mit dieser Rolle das Wetter draussen sehen? (rein, testbar)

    Jeder ausser dem Gast - und der kommt ohnehin nicht ins 3D-Haus. Die
    Raumliste eines Kindes zählt hier **nicht**: Das Wetter hat keinen Raum
    (``User.darf_raum(None)`` ist für ein Kind mit Raumliste falsch), und es
    soll ihm trotzdem nicht fehlen. Die Ausnahme steht an dieser einen Stelle
    und gilt nur für die Art Wetter; die Route sucht nur Wetter-Entitäten
    heraus und schaltet nichts.
    """
    return rolle != Role.GUEST


def wind_staerke(kmh: Any) -> float:
    """Windstärke 0 bis 1 aus km/h (rein, testbar).

    Unter 8 km/h steht die Luft still, ab 70 ändert sich nichts mehr. Dazwischen
    weich (smoothstep), damit das Bild nicht an einer Schwelle springt.
    """
    wert = _zahl(kmh)
    if wert is None or wert <= WIND_STILL_KMH:
        return 0.0
    t = min(1.0, (wert - WIND_STILL_KMH) / (WIND_VOLL_KMH - WIND_STILL_KMH))
    return round(t * t * (3 - 2 * t), 3)


def richtung_nach_welt(woher_grad: Any, norden_grad: Any = 0) -> tuple[float, float] | None:
    """Wohin der Wind weht, als Einheitsvektor (x, z) der Planwelt (rein, testbar).

    ``woher_grad``: die Windrichtung, wie Open-Meteo sie meldet - der Ort, aus
    dem er kommt, 0 = Norden, im Uhrzeigersinn. ``norden_grad``: ``settings.north``
    des Plans. Die Planwelt hat Norden bei ``north = 0`` auf -z (so legt
    NeonPlan seinen Kompassring: x = sin, z = -cos); bei ``north = 90`` liegt
    Norden auf +x, ein Nordwind weht dann nach -x. Ohne Richtung ``None``:
    keine Schräge in eine bestimmte Seite.

    Die Brücke rechnet dasselbe in ``wetter.js`` (``richtungNachWelt``); ein
    Test hält beide gegeneinander.
    """
    woher = _zahl(woher_grad)
    if woher is None:
        return None
    norden = _zahl(norden_grad) or 0.0
    nach = math.radians(woher + 180.0 + norden)
    return (round(math.sin(nach), 4) + 0.0, round(-math.cos(nach), 4) + 0.0)


def himmelsrichtung(woher_grad: Any) -> str | None:
    """«Südwest» für 225° (rein, testbar) - oder ``None`` ohne Richtung."""
    woher = _zahl(woher_grad)
    if woher is None:
        return None
    return _HIMMELSRICHTUNGEN[int(round((woher % 360.0) / 45.0)) % 8]


def lage(jetzt: Any) -> dict[str, Any] | None:
    """Der Block ``now`` der Wetter-Entität → was die Seite zeichnet (rein, testbar).

    ``None``, wenn der Code fehlt oder unbekannt ist: **erfunden wird nichts**.
    Meldet die Quelle die Bewölkung, gewinnt sie - der Code sagt bei «Bewölkt»
    (2) nur «irgendwo dazwischen». Wind und Böen fehlen mit der Quelle: Dann
    steht ``wind`` auf 0 und ``woher`` auf ``None``, und die Streifen fallen
    gerade.
    """
    if not isinstance(jetzt, dict):
        return None
    code = _zahl(jetzt.get("code"))
    if code is None or int(code) != code or int(code) not in WMO_BILD:
        return None
    bild = WMO_BILD[int(code)]
    wolken = bild.wolken
    gemeldet = _zahl(jetzt.get("cloud"))
    if gemeldet is not None:
        wolken = max(0.0, min(1.0, gemeldet / 100.0))
    woher = _zahl(jetzt.get("wind_dir"))
    return {
        "code": int(code),
        "niederschlag": bild.niederschlag,
        "staerke": bild.staerke,
        "nebel": bild.nebel,
        "blitz": bild.blitz,
        "hagel": bild.hagel,
        "wolken": round(wolken, 2),
        "wind": {
            "staerke": wind_staerke(jetzt.get("wind_kmh")),
            "boeen": wind_staerke(jetzt.get("gust_kmh")),
            "woher": None if woher is None else round(woher % 360.0, 1),
        },
    }


def wind_in_worten(kmh: Any, woher_grad: Any = None) -> str | None:
    """«Wind aus Südwest», «starker Wind», «windstill» (rein, testbar).

    Die Stufen sind ungefähr die der Beaufort-Skala; die Zahl selbst steht
    nicht im Satz - ein Fenster, das zeigen soll, wie es draussen ist, braucht
    keine Kilometer. ``None``, wenn die Quelle keinen Wind meldet.
    """
    wert = _zahl(kmh)
    if wert is None or wert < 0:
        return None
    richtung = himmelsrichtung(woher_grad)
    aus = f" aus {richtung}" if richtung else ""
    if wert < 6:
        return "windstill"
    if wert < 20:
        return f"leichter Wind{aus}"
    if wert < 39:
        return f"Wind{aus}"
    if wert < 62:
        return f"starker Wind{aus}"
    return f"Sturm{aus}"


def satz(zustand: Any) -> str:
    """Die eine Zeile fürs Fenster: «Leichter Regen, 6 °C, Wind aus Südwest» (rein, testbar).

    Aus dem Zustand der Wetter-Entität: Text des Codes, Temperatur, Wind in
    Worten. Was fehlt, fehlt im Satz; ohne Code gibt es keinen Satz.
    """
    if not isinstance(zustand, dict):
        return ""
    jetzt = _dict(zustand.get("now"))
    code = _zahl(jetzt.get("code"))
    if code is None or int(code) not in weather.WMO:
        return ""
    teile = [weather.WMO[int(code)][0]]
    temperatur = _zahl(zustand.get("temperature"))
    if temperatur is not None:
        teile.append(f"{round(temperatur)} °C")
    wind = wind_in_worten(jetzt.get("wind_kmh"), jetzt.get("wind_dir"))
    if wind:
        teile.append(wind)
    return ", ".join(teile)


def wetterbild(
    entity: dict[str, Any] | None,
    jetzt_epoche: float,
    sonnenhoehe: float | None = None,
) -> dict[str, Any]:
    """Die Antwort von ``GET /api/haus3d/wetter`` (rein, testbar).

    ``entity`` ist die Wetter-Entität (``Entity.as_dict()``) - oder ``None``,
    wenn es keine gibt oder der Aufrufer sie nicht sehen darf; beides sieht
    gleich aus (``{"vorhanden": false}``). Sonst:

    - ``{"vorhanden": true, "lage": null, "grund": …}``, wenn nichts Gültiges
      vorliegt: ``nicht_erreichbar`` (die Quelle schweigt), ``zu_alt`` (länger
      als zwei Stunden her, oder ein Alter, das sich nicht belegen lässt),
      ``kein_code`` (der Code fehlt oder ist unbekannt);
    - sonst ``lage`` (siehe ``lage``) mit ``satz``, ``alter_s`` und, wenn der
      Aufrufer sie kennt, ``sonnenhoehe`` in Grad (für Tag und Nacht: Der Hub
      rechnet die Sonne selbst, die Koordinaten verlassen ihn nie).

    Nie Koordinaten, Ortsname oder Kennung.
    """
    if not isinstance(entity, dict):
        return {"vorhanden": False}
    zustand = _dict(entity.get("state"))
    gesehen = _zahl(entity.get("last_seen"))
    alter = None if gesehen is None else max(0.0, jetzt_epoche - gesehen)
    antwort: dict[str, Any] = {
        "vorhanden": True,
        "alter_s": None if alter is None else int(alter),
    }
    if not entity.get("available", True):
        return {**antwort, "lage": None, "grund": "nicht_erreichbar"}
    # Ein Alter, das sich nicht belegen lässt, gilt nicht als frisch.
    if alter is None or alter > ZU_ALT_S:
        return {**antwort, "lage": None, "grund": "zu_alt"}
    bild = lage(zustand.get("now"))
    if bild is None:
        return {**antwort, "lage": None, "grund": "kein_code"}
    antwort.update({"lage": bild, "grund": None, "satz": satz(zustand)})
    hoehe = _zahl(sonnenhoehe)
    if hoehe is not None:
        antwort["sonnenhoehe"] = round(hoehe, 1)
    return antwort
