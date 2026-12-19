"""3D-Haus: das Haus in der Sprache von Home Assistant (Punkt 782 der Werkbank).

Die 3D-Oberfläche (NeonPlan 3D) ist für Home Assistant geschrieben: Sie
erwartet ein ``hass``-Objekt mit Zuständen und einem Verzeichnis der
Entitäten, Geräte und Bereiche, und sie ruft Dienste wie
``light.turn_on``. Der Hub liefert sie unverändert aus und spricht
daneben ihre Sprache - diese Datei ist das Wörterbuch dazu.

Hier steht nur die Übersetzung, ohne Hub, ohne Uhr und ohne Netz: Geräte
und Szenen als blosse Wörterbücher hinein (``Entity.as_dict()``,
``Scene.as_dict()``), Home-Assistant-Formen hinaus - und auf dem Rückweg
aus einem Dienstaufruf die Schritte, die das Haus ausführen soll. Wer sie
ausführt und mit welchen Rechten, entscheidet die Route; die Zeit kommt
als Argument.

Drei Dinge, die man der Datei nicht ansieht:

- NeonPlan liest die Art eines Geräts aus dem Teil vor dem Punkt
  (``light.…``). Der Hub schreibt dort die Integration. Jedes Gerät
  bekommt deshalb eine zweite Kennung - und die ist eine reine Funktion
  der Hub-Kennung und der heutigen Art, denn sie steht im gespeicherten
  Plan und darf nicht davon abhängen, wer gerade fragt.
- ``unknown`` sperrt in NeonPlan die Bedienung genau wie ``unavailable``.
  Eine Store, deren Stellung der Hub nach einem Neustart noch nicht
  kennt, muss trotzdem fahren können - also bekommt nur ein Fühler ohne
  brauchbaren Wert ``unknown``, nie etwas, das man bedienen kann.
- Schlösser und die Alarmanlage stehen im Haus, aber kein Dienstaufruf
  schaltet sie: Ein versehentlicher Tipp in einer 3D-Ansicht soll keine
  Haustür öffnen. Dasselbe gilt für Szenen, die eines von beiden
  enthalten - und für eine Leuchte, in der eines von beiden steckt: Die
  Übersetzung sieht einer Leuchte ihre Mitglieder nicht an, deshalb
  reicht die Leuchte Ein und Aus an sie gar nicht erst weiter
  (``integrations/group.py``).
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, TypedDict

from .astro import ZENITH, sun_position
from .watchrules import OPEN_CLASSES, OPENING_NAME

# Der eine Satz für alles, was ein Schloss oder die Alarmanlage schalten
# wollte. Er steht in der Oberfläche als Fehlermeldung - deshalb sagt er
# auch, wo es stattdessen geht.
SATZ_SCHLOSS = (
    "Schlösser und die Alarmanlage schaltet das 3D-Haus nicht - das geht in der App."
)

# Wofür es keine Kennung im Haus dieses Benutzers gibt. Der Satz steht in der
# Oberfläche als Fehlermeldung - und die Oberfläche zeigt das ganze gezeichnete
# Haus, auch Geräte, die für ein Kind mit Zimmerliste nicht freigegeben sind.
# Deshalb **ohne** Kennung (die liest niemand) und derselbe Satz für «gibt es
# nicht» wie für «darf er nicht sehen»: Eine Absage, die beides unterscheidet,
# verriete, was im Haus steht. Der Code bleibt ``not_found``.
SATZ_NICHT_FREIGEGEBEN = (
    "Das lässt sich von hier nicht schalten - es ist für dich nicht freigegeben, "
    "oder es ist nicht mehr da."
)

# Welche Art des Hubs als welche Domäne erscheint. Was hier fehlt
# (Wetter, Grill, Taster, Kalender, Warnungen, Timer), bleibt draussen:
# NeonPlan hätte dafür Kacheln, aber keine, die zu dem passt, was der Hub
# darunter versteht.
ARTEN = {
    "light": "light",
    "switch": "switch",
    "cover": "cover",
    "sensor": "sensor",
    "binary_sensor": "binary_sensor",
    "media_player": "media_player",
    "camera": "camera",
    "vacuum": "vacuum",
    "lock": "lock",
    "alarm": "alarm_control_panel",
    "scene": "scene",
}

# Arten, die man sieht, aber nie schaltet (siehe oben).
NIE_SCHALTEN = frozenset({"lock", "alarm"})

# Szenen des Hubs tragen einen Vorsatz: Ihre Kennungen sind frei gewählt
# («kino») und dürfen auf keine Gerätekennung fallen.
SZENE_VORSATZ = "szene_"

# Der Zustand einer Szene ist in Home Assistant der Zeitpunkt der letzten
# Auslösung. Kennt ihn niemand, muss trotzdem ein Zeitpunkt dastehen -
# sonst gilt die Szene als «unknown», und ihr Knopf ist gesperrt.
URZEIT = "1970-01-01T00:00:00+00:00"

# Was der Hub als Klasse eines Fühlers meldet und wie Home Assistant es
# nennt. Eine Auswahl, kein Durchlass: «linkquality» oder «duty_cycle»
# kennt Home Assistant nicht, und NeonPlan zeigt ohnehin nur Fühler mit
# einer Klasse, die es kennt.
FUEHLERKLASSEN = {
    "temperature": "temperature",
    "humidity": "humidity",
    "illuminance": "illuminance",
    "pressure": "pressure",
    "power": "power",
    "energy": "energy",
    "voltage": "voltage",
    "current": "current",
    "battery": "battery",
    "co2": "carbon_dioxide",
    "carbon_dioxide": "carbon_dioxide",
}

# Dasselbe für Melder. «contact» fehlt mit Absicht - daraus wird je nach
# Wahl am Gerät Fenster oder Tür (siehe _melder).
MELDERKLASSEN = {
    "motion": "motion",
    "occupancy": "occupancy",
    "presence": "presence",
    "smoke": "smoke",
    "moisture": "moisture",
    "gas": "gas",
    "carbon_monoxide": "carbon_monoxide",
    "door": "door",
    "window": "window",
    "opening": "opening",
    "garage": "garage_door",
    "garage_door": "garage_door",
    "vibration": "vibration",
    "tamper": "tamper",
    "connectivity": "connectivity",
}

# Die Klassen, die Home Assistant für Storen kennt.
STORENKLASSEN = frozenset(
    {"awning", "blind", "curtain", "damper", "door", "garage", "gate", "shade", "shutter", "window"}
)

# Zustände, in denen ein Abspieler «läuft».
_SPIELT = frozenset({"playing", "buffering"})

# Attribute, die nur gelten, solange das Gerät erreichbar ist. Ein
# Fernseher, der nicht antwortet, hat keinen Titel und keine Lautstärke -
# der letzte bekannte Wert stünde sonst als Wahrheit im Bild.
_FLUECHTIG = frozenset(
    {
        "brightness",
        "color_mode",
        "rgb_color",
        "color_temp_kelvin",
        "current_position",
        "current_tilt_position",
        "volume_level",
        "is_volume_muted",
        "media_title",
        "media_artist",
        "app_name",
        "battery_level",
        "state_class",
    }
)


class Abgelehnt(Exception):
    """Ein Dienstaufruf, den das Haus nicht ausführt - mit Code und deutschem Satz.

    Codes: ``not_allowed`` (Schloss, Alarmanlage), ``not_found`` (Kennung,
    die es für diesen Benutzer nicht gibt), ``unknown_service``,
    ``not_supported`` (das Gerät oder das Haus kann es nicht),
    ``invalid_format`` (die Beilage ist unbrauchbar).
    """

    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code
        self.message = message or code


class _Uebersprungen(Abgelehnt):
    """Ein Ziel, das in einer gemischten Liste still ausgelassen wird.

    «Alles aus» im Raum schickt ``homeassistant.turn_off`` mit Lampen,
    Steckdosen und Storen in einer Liste. Eine Store kennt kein «aus» -
    sie deswegen als Fehler zu melden, wäre bei jedem solchen Tipp eine
    rote Zeile. Allein gerufen bleibt es eine Absage mit Satz.
    """


@dataclass(frozen=True)
class Geraetebefehl:
    """Ein Befehl an ein Gerät des Hubs: Hub-Kennung, Befehl, Beilage.

    ``ha_id`` ist die Kennung, unter der die Oberfläche das Gerät genannt
    hat - damit die Route einen Fehler dem richtigen Gerät zuschreibt.
    """

    entity_id: str
    command: str
    data: dict[str, Any] = field(default_factory=dict)
    ha_id: str = ""


@dataclass(frozen=True)
class Szenenaufruf:
    """Eine Szene des Hubs auslösen (``POST /api/scenes/{scene_id}/activate``)."""

    scene_id: str
    ha_id: str = ""


Schritt = Geraetebefehl | Szenenaufruf


@dataclass(frozen=True)
class Ziel:
    """Wohin eine Kennung der Oberfläche im Hub zeigt.

    ``art`` ist ``"geraet"`` (``id`` = Hub-Kennung, ``daten`` = das Gerät),
    ``"fuehler"`` (ein abgeleiteter Fühler: ``id`` = Hub-Kennung seines
    Geräts, ``feld`` = ``"humidity"`` oder ``"power"``) oder ``"szene"``
    (``id`` = Kennung der Hub-Szene, ``daten`` = die Szene).
    """

    art: str
    id: str
    daten: dict[str, Any]
    feld: str = ""


class Teil(TypedDict):
    """Eine Entität in HA-Form: ihr Zustand und ihr Verzeichniseintrag."""

    state: dict[str, Any]
    eintrag: dict[str, Any]


class Abbild(TypedDict):
    """Alles, was aus **einem** Hub-Gerät in HA-Form wird."""

    hub_id: str
    kennung: str
    device_id: str
    geraet: dict[str, Any]
    teile: dict[str, Teil]


# ── Kennungen ───────────────────────────────────────────────────────────

_FREMD = re.compile(r"[^a-z0-9_]")
_MEHRFACH = re.compile(r"_+")

# Umlaute gehören in den Namen, nicht in die Kennung - bei Räumen zählt
# das Umschreiben nicht als Veränderung (siehe bereich_id).
_UMLAUTE = str.maketrans(
    {"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"}
)


def _saeubern(text: str) -> str:
    """Klein, nur ``[a-z0-9_]``, kein doppelter und kein Rand-Unterstrich (rein, testbar)."""
    return _MEHRFACH.sub("_", _FREMD.sub("_", text.lower())).strip("_")


def _hash4(text: str) -> str:
    """Die ersten vier Hex-Zeichen von sha1 - ein Unterscheider, kein Geheimnis."""
    return hashlib.sha1(text.encode("utf-8"), usedforsecurity=False).hexdigest()[:4]


def _mit_anhang(roh: str, schluessel: str, erzwungen: bool = False) -> str:
    """Säubert ``roh`` und hängt den Hash an, sobald dabei etwas verloren ging.

    Zwei verschiedene Hub-Kennungen können gesäubert gleich aussehen
    (``HmIP-1`` und ``hmip_1``). Der Anhang aus der **ungesäuberten**
    Kennung hält sie auseinander, ohne dass es eine Regel «wer zuerst
    kommt» braucht - die hinge davon ab, welche Geräte es sonst gibt.
    """
    sauber = _saeubern(roh)
    if sauber and sauber == roh and not erzwungen:
        return sauber
    anhang = _hash4(schluessel)
    return f"{sauber}_{anhang}" if sauber else anhang


def objektteil(hub_id: str) -> str:
    """Der Teil hinter dem Punkt der HA-Kennung, aus der Hub-Kennung (rein, testbar).

    ``demo.light_livingroom`` → ``demo_light_livingroom``. Der Hash-Anhang
    kommt dazu, sobald das Säubern etwas verändert hat **oder** der Name
    der Integration selbst einen Unterstrich trägt: ``hue_sync.x`` fiele
    sonst auf ``hue.sync_x``.
    """
    integration, punkt, rest = hub_id.partition(".")
    if not punkt:
        # Eine Kennung ohne Punkt gibt es im Hub nicht (``Entity.id`` ist
        # immer «<integration>.<object_id>»). Käme doch eine - aus einem
        # Test, aus einer alten Ablage -, fiele ``demo_x`` ohne Anhang
        # genau auf ``demo.x``.
        return _mit_anhang(hub_id, hub_id, erzwungen=True)
    return _mit_anhang(f"{integration}_{rest}", hub_id, erzwungen="_" in integration)


def _integration(entity: dict[str, Any]) -> str:
    """Die Integration eines Geräts - aus dem Feld, sonst aus der Kennung."""
    return str(entity.get("integration") or "") or str(entity.get("id") or "").partition(".")[0]


def _domaene(entity: dict[str, Any]) -> str | None:
    """Die HA-Domäne eines Geräts oder ``None``, wenn es draussen bleibt.

    Es zählt die **heutige** Art, nicht die gemeldete: Eine Steckdose, an
    der ein Drucker hängt, darf im 3D-Haus kein Licht sein (Punkt 757) -
    sonst schaltet «alle Lichter im Raum» den Drucker.
    """
    # Zusammengefasste Geräte stehen schon in ihrem Sammelgerät - wie in
    # der App und bei Google Home (core/googlehome.py, geraet_fuer_google).
    if entity.get("combined_into"):
        return None
    kind = str(entity.get("kind") or "")
    # Die Brandmeldeanlage ist auch von der Art «alarm», aber keine
    # Alarmanlage mit Betriebsarten: Sie kennt kein scharf und unscharf,
    # und ihre Rauch- und Gasmelder stehen als Melder ohnehin im Haus.
    if kind == "alarm" and _integration(entity) != "alarm":
        return None
    return ARTEN.get(kind)


def kennung(entity: dict[str, Any]) -> str | None:
    """Die HA-Kennung eines Hub-Geräts - oder ``None``, wenn es nicht abgebildet wird.

    Eine Funktion nur des Geräts selbst (Hub-Kennung und heutige Art),
    nie der übrigen Geräte oder des Benutzers: Die Kennung steht im
    gespeicherten Plan (rein, testbar).
    """
    hub_id = str(entity.get("id") or "")
    domaene = _domaene(entity)
    if not hub_id or domaene is None:
        return None
    return f"{domaene}.{objektteil(hub_id)}"


def fuehler_kennung(hub_id: str, feld: str) -> str:
    """Die Kennung eines abgeleiteten Fühlers (rein, testbar).

    Immer mit Anhang: Homematic legt für den zweiten Messwert eines
    Geräts selbst eine Entität ``…_humidity`` an, und die bekäme sonst
    dieselbe Kennung wie der Fühler, den wir aus dem Feld ableiten.
    """
    return f"sensor.{objektteil(hub_id)}_{feld}_{_hash4(hub_id + '#' + feld)}"


def geraete_id(hub_id: str) -> str:
    """Die ``device_id`` eines Hub-Geräts im Verzeichnis (rein, testbar)."""
    return f"geraet_{objektteil(hub_id)}"


def szenen_kennung(scene_id: str) -> str:
    """Die HA-Kennung einer Hub-Szene: ``scene.szene_<kennung>`` (rein, testbar)."""
    roh = str(scene_id)
    return f"scene.{SZENE_VORSATZ}{_mit_anhang(roh, roh)}"


def bereich_id(raum: str) -> str:
    """Die ``area_id`` eines Raums, allein aus seinem Namen (rein, testbar).

    Umlaute werden umgeschrieben und zählen nicht als Veränderung; alles
    darüber hinaus (auch ein Grossbuchstabe) bringt den Hash-Anhang aus
    dem **vollen** Namen. So fallen «Büro» und «Buero» nicht zusammen,
    obwohl beide zu ``buero`` werden.
    """
    name = str(raum)
    return f"raum_{_mit_anhang(name.translate(_UMLAUTE), name)}"


def kennbuch(geraete: Iterable[dict[str, Any]]) -> dict[str, str]:
    """Hub-Kennung → HA-Kennung, nur die Hauptkennungen (rein, testbar)."""
    buch: dict[str, str] = {}
    for entity in geraete:
        ha_id = kennung(entity)
        if ha_id is not None:
            buch[str(entity.get("id"))] = ha_id
    return buch


# ── Zustand: kleine Helfer ──────────────────────────────────────────────


def _roh(entity: dict[str, Any]) -> dict[str, Any]:
    state = entity.get("state")
    return state if isinstance(state, dict) else {}


def _befehle(entity: dict[str, Any]) -> frozenset[str]:
    befehle = entity.get("commands")
    return frozenset(str(b) for b in befehle) if isinstance(befehle, (list, tuple, set)) else frozenset()


def _erreichbar(entity: dict[str, Any]) -> bool:
    # Nur ein ausdrückliches False zählt. Ein Gerät ohne die Angabe ist
    # eines aus einem Test oder einer alten Ablage, kein verstummtes.
    return entity.get("available") is not False


def _name(entity: dict[str, Any]) -> str:
    return str(entity.get("name") or entity.get("id") or "")


def _zahl(wert: Any) -> float | None:
    """Eine echte, endliche Zahl - ``True`` ist keine (rein, testbar).

    Auch keine ist eine ganze Zahl, die sich nicht als Kommazahl
    schreiben lässt (über 1.8e308): ``math.isfinite`` wirft darauf einen
    ``OverflowError`` statt zu antworten, und der kostete den ganzen
    Stand. Ein fehlerhafter Absender am eigenen MQTT-Broker reicht genau
    so eine Zahl durch (``integrations/mqtt.py``) - sie ist kein Messwert,
    wie ``nan``, und das Gerät bleibt im Bild.
    """
    if isinstance(wert, bool) or not isinstance(wert, (int, float)):
        return None
    try:
        zahl = float(wert)
    except OverflowError:
        return None
    return zahl if math.isfinite(zahl) else None


def _an(wert: Any) -> bool:
    if isinstance(wert, bool):
        return wert
    return str(wert or "").strip().lower() in ("on", "true")


def _prozent(wert: float) -> int:
    return max(0, min(100, round(wert)))


def _iso(sekunden: Any) -> str | None:
    """Ein Zeitstempel des Hubs (Sekunden seit 1970) als ISO-Zeit in UTC."""
    zahl = _zahl(sekunden)
    if zahl is None or zahl <= 0:
        return None
    try:
        return datetime.fromtimestamp(zahl, UTC).isoformat(timespec="seconds")
    except (OverflowError, OSError, ValueError):
        return None


def _startzeit(start: datetime | None) -> str:
    """Der feste Ersatz-Zeitpunkt des Aufrufers als ISO-Zeit - oder die Urzeit."""
    if start is None:
        return URZEIT
    if start.tzinfo is None or start.utcoffset() is None:
        raise ValueError("Der Ersatz-Zeitpunkt braucht eine Zeitzone.")
    return start.astimezone(UTC).isoformat(timespec="seconds")


def _rgb(wert: Any) -> list[int] | None:
    """``#rrggbb`` → ``[r, g, b]``; alles andere ist keine Farbe."""
    text = str(wert or "").strip().lstrip("#")
    if len(text) != 6:
        return None
    try:
        return [int(text[i : i + 2], 16) for i in (0, 2, 4)]
    except ValueError:
        return None


def _zahltext(zahl: float, wert: Any) -> str:
    """Eine Messzahl als Zeichenkette, ohne Rechenschwanz (21.400000000000002)."""
    if isinstance(wert, int):
        return str(wert)
    return str(round(zahl, 3))


def _unsinn(wert: Any) -> bool:
    """Ist das kein Messwert? (rein, testbar)

    Die Liste stammt vom lügenden Fühler des Gremlins
    (``integrations/gremlin.py``, ``UNSINN``): ein leeres Feld, ``None``
    und der Strich, den manche Gateways für «kein Wert» schreiben.
    """
    if wert is None:
        return True
    if isinstance(wert, bool):
        return False
    if isinstance(wert, (int, float)):
        # Über ``_zahl``: Eine ganze Zahl jenseits der Kommazahlen wirft
        # sonst schon bei ``math.isfinite``.
        return _zahl(wert) is None
    text = str(wert).strip()
    return not text.strip("-–—") or text.lower() in ("unknown", "unavailable", "none", "nan")


# Der absolute Nullpunkt je Einheit. Ein Fühler mit leerer Batterie hat
# hier schon -999 °C gemeldet (der vierte Eintrag im UNSINN des Gremlins)
# - das ist eine Zahl, aber keine Temperatur.
_NULLPUNKT = {"°C": -273.15, "°F": -459.67, "K": 0.0}


# ── Zustand je Art ──────────────────────────────────────────────────────
#
# Jede dieser Funktionen gibt (Zustand, Attribute) für ein **erreichbares**
# Gerät zurück. Was bei einem verstummten Gerät gilt, entscheidet
# `zustand` an einer Stelle für alle.

# Wie eine Tuya-Lampe sagt, ob gerade ihr Weisston oder ihre Farbe gilt
# (integrations/tuya.py schreibt genau diese beiden Worte) - in den
# Worten des Hubs. «scene» und «music» sagen darüber nichts.
_TUYA_MODUS = {"white": "weiss", "colour": "farbe"}


def _licht(entity: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    roh, befehle = _roh(entity), _befehle(entity)
    modi = [
        modus
        for befehl, modus in (("set_color", "rgb"), ("set_color_temp", "color_temp"))
        if befehl in befehle
    ]
    einfach = "brightness" if "set_brightness" in befehle else "onoff"
    attribute: dict[str, Any] = {"supported_color_modes": modi or [einfach]}
    if not _an(roh.get("state")):
        return "off", attribute

    helligkeit = _zahl(roh.get("brightness"))
    if helligkeit is not None:
        # Erst begrenzen, dann umrechnen: Ab etwa 7e305 wird das Produkt
        # zu ``inf``, und ``round`` wirft darauf einen ``OverflowError``.
        attribute["brightness"] = round(max(0.0, min(100.0, helligkeit)) * 255 / 100)

    farbe = _rgb(roh.get("color"))
    mirek = _zahl(roh.get("color_temp"))
    if mirek is not None and mirek <= 0:
        mirek = None
    gemeldet = str(roh.get("color_mode") or "")
    if not gemeldet:
        # Tuya sagt dasselbe in einem eigenen Feld und mit eigenen Worten
        # (`mode`, integrations/tuya_logic.py) - und meldet bei einer
        # Änderung nur den geänderten Punkt: Die alte Farbe bleibt im
        # Zustand stehen, genau wie bei Hue.
        gemeldet = _TUYA_MODUS.get(str(roh.get("mode") or "").lower(), "")
    # NeonPlan malt den Schein in `rgb_color`, ausser `color_mode` sagt
    # etwas anderes. Eine Hue-Lampe behält ihre letzte Farbe, auch wenn
    # sie längst weiss leuchtet (`color_mode: weiss`, integrations/hue.py)
    # - ginge die Farbe trotzdem hinaus, stünde im Wohnzimmer ein rotes
    # Licht, das in Wahrheit warmweiss ist.
    if gemeldet == "weiss" or (not gemeldet and farbe is None and mirek is not None):
        attribute["color_mode"] = "color_temp"
        if mirek is not None:
            # Ein Weisston nahe null ergäbe ``inf`` Kelvin, und ``round``
            # wirft darauf einen ``OverflowError``: Dann gibt es eben
            # keinen Wert.
            kelvin = 1_000_000 / mirek
            if math.isfinite(kelvin):
                attribute["color_temp_kelvin"] = round(kelvin)
    elif gemeldet == "farbe" or (not gemeldet and farbe is not None and mirek is None):
        attribute["color_mode"] = "rgb"
        if farbe is not None:
            attribute["rgb_color"] = farbe
    else:
        # Farbe und Weisston zugleich, und niemand sagt, was gilt: dann
        # lieber gar keine Farbe behaupten.
        attribute["color_mode"] = einfach
    return "on", attribute


def _schalter(entity: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    return ("on" if _an(_roh(entity).get("state")) else "off"), {}


def _storenklasse(entity: dict[str, Any]) -> str | None:
    """Markise oder Garagentor? Der Hub führt dafür kein Feld.

    Die Geräteart («Was ist das?», core/geraeteart.py) gibt es nur für
    Lampen und Steckdosen. Bleibt, was eine Integration selbst meldet,
    und sonst der Name - so eng gefasst wie die beiden Fälle, um die es
    geht: Eine Markise fährt aus statt zu, und ein Garagentor gehört
    nicht in «alle Storen herunter».
    """
    gemeldet = str(_roh(entity).get("device_class") or "").lower()
    if gemeldet in STORENKLASSEN:
        return gemeldet
    name = _name(entity).lower()
    if "markise" in name:
        return "awning"
    if "garagentor" in name:
        return "garage"
    return None


def _store(entity: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    roh, befehle = _roh(entity), _befehle(entity)
    # Die Bitmaske von Home Assistant; NeonPlan liest sie an vier Stellen.
    # Die Bits 16, 32 und 64 (Lamellen öffnen, schliessen, stoppen) gibt
    # es hier nie: Sie brächten Knöpfe mit Diensten, die der Hub nicht
    # kennt - und ohne 1|2 machte NeonPlan aus «öffnen» einen
    # Lamellenbefehl (coverCall in frontend/src/devices.ts).
    bits = 0
    if befehle & {"open", "close", "set_position"}:
        bits |= 1 | 2
    if "set_position" in befehle:
        bits |= 4
    if "stop" in befehle:
        bits |= 8
    if "set_tilt" in befehle:
        bits |= 128
    attribute: dict[str, Any] = {"supported_features": bits}
    klasse = _storenklasse(entity)
    if klasse is not None:
        attribute["device_class"] = klasse

    neigung = _zahl(roh.get("tilt"))
    if neigung is not None:
        attribute["current_tilt_position"] = _prozent(neigung)
    lage = str(roh.get("state") or "").lower()
    # Overkiz-Storen stehen nach jedem Neustart auf «unknown», bis sie
    # sich melden (integrations/overkiz.py). «unknown» sperrte in
    # NeonPlan jeden Knopf - sie müssen aber fahrbar bleiben. Also «open»
    # und **keine** Stellung: Die kennt wirklich niemand.
    if lage in ("", "unknown"):
        return "open", attribute
    stellung = _zahl(roh.get("position"))
    if stellung is not None:
        attribute["current_position"] = _prozent(stellung)
    if lage in ("closed", "opening", "closing"):
        return lage, attribute
    return "open", attribute


def _fuehlerklasse(entity: dict[str, Any]) -> str | None:
    roh = _roh(entity)
    gemeldet = str(roh.get("device_class") or "").lower()
    if gemeldet:
        return FUEHLERKLASSEN.get(gemeldet)
    # Ohne Klasse bleibt die Einheit. Ein Prozentwert kann Feuchte, Akku
    # oder Funkauslastung sein - der zählt nur, wenn der Name es sagt.
    einheit = str(roh.get("unit") or "").strip()
    if einheit in ("°C", "°F"):
        return "temperature"
    if einheit == "lx":
        return "illuminance"
    if einheit == "W":
        return "power"
    if einheit == "ppm":
        return "carbon_dioxide"
    if einheit == "hPa":
        # Der Luftdruck einer Homematic-Wetterstation kommt mit Einheit,
        # aber ohne Klasse (integrations/homematic_channels.py) - und ohne
        # Klasse zeigt NeonPlan den Fühler gar nicht.
        return "pressure"
    if einheit == "%":
        text = f"{_name(entity)} {entity.get('id') or ''}".lower()
        if "feucht" in text or "humid" in text:
            return "humidity"
    return None


def _fuehler(entity: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    roh = _roh(entity)
    attribute: dict[str, Any] = {}
    einheit = str(roh.get("unit") or "").strip()
    if einheit:
        attribute["unit_of_measurement"] = einheit
    klasse = _fuehlerklasse(entity)
    if klasse is not None:
        attribute["device_class"] = klasse
    wert = roh.get("state")
    if _unsinn(wert):
        return "unknown", attribute
    zahl = _zahl(wert)
    if zahl is None:
        return str(wert).strip(), attribute
    if klasse == "temperature" and zahl < _NULLPUNKT.get(einheit, -math.inf):
        return "unknown", attribute
    attribute["state_class"] = "measurement"
    return _zahltext(zahl, wert), attribute


def _melder(entity: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    roh = _roh(entity)
    attribute: dict[str, Any] = {}
    gemeldet = str(roh.get("device_class") or "").lower()
    # Ob ein Kontakt an einem Fenster oder an einer Tür sitzt, weiss nur,
    # wer ihn montiert hat - die Wahl steht am Gerät, und sie gilt auch
    # gegen das, was die Integration meldet (wie `kontaktArt` in der App,
    # app/src/lib/offen.ts): Sonst hiesse derselbe Kontakt in der App
    # «Fenster» und im 3D-Haus «Tür».
    art = str(entity.get("contact_kind") or "")
    # Was ein Kontakt ist, entscheidet dieselbe Regel wie überall im Haus
    # (`open_contacts` in core/watchrules.py, `istKontakt` in der App):
    # die gemeldete Klasse - und wo eine Integration keine meldet, der
    # Name. Zwei Zählungen für dieselbe Frage waren schon einmal der
    # Fehler: Das Widget sagte «Alles zu», während die App das offene
    # Küchenfenster zeigte.
    if gemeldet:
        kontakt = gemeldet in OPEN_CLASSES
    else:
        kontakt = bool(OPENING_NAME.search(str(entity.get("name") or "")))
    if kontakt and art in ("window", "door"):
        attribute["device_class"] = art
    elif kontakt and gemeldet in ("", "contact"):
        # Homematic meldet jeden Kontakt als «contact» und weiss selbst
        # nicht, woran er klebt.
        attribute["device_class"] = "opening"
    elif gemeldet in MELDERKLASSEN:
        attribute["device_class"] = MELDERKLASSEN[gemeldet]
    wert = roh.get("state")
    # Ein Fensterkontakt ohne Meldung ist nicht «zu». Hier darf
    # «unknown» stehen: Einen Melder bedient niemand.
    if _unsinn(wert):
        return "unknown", attribute
    # Eine Person der Anwesenheit (integrations/geofence.py) ist ein
    # Melder der Klasse «presence», sagt aber nie «on»: Ihr Zustand ist
    # «home», «away» oder ein Ortsname. Ohne diese Zeile wurde alles davon
    # «off» - zuhause, weg und in der Schule sahen im Bild gleich aus.
    # Nur bei dieser Klasse: Für einen Kontakt oder Bewegungsmelder ist
    # «home» kein Wort, und ein fremdes Wort bleibt dort «off».
    zuhause = gemeldet == "presence" and str(wert).strip().lower() == "home"
    return ("on" if _an(wert) or zuhause else "off"), attribute


def _abspieler(entity: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    roh, befehle = _roh(entity), _befehle(entity)
    # Was der Abspieler kann, als Bitmaske von Home Assistant. NeonPlan
    # blendet danach Knöpfe aus - ohne die Angabe zeigte es an einem
    # Lautsprecher ohne «weiter» trotzdem den Knopf dafür.
    bits = 0
    for befehl, bit in (
        ("pause", 1),
        ("set_volume", 4),
        ("mute", 8),
        ("previous", 16),
        ("next", 32),
        ("turn_on", 128),
        ("turn_off", 256),
        ("stop", 4096),
        ("play", 16384),
    ):
        if befehl in befehle:
            bits |= bit
    attribute: dict[str, Any] = {
        "device_class": "tv" if roh.get("has_screen") else "speaker",
        "supported_features": bits,
    }
    lage = str(roh.get("state") or "").lower()
    if lage in ("off", "standby"):
        return "off", attribute
    if lage in _SPIELT:
        zustand = "playing"
    elif lage in ("paused", "on"):
        zustand = lage
    else:
        zustand = "idle"

    lautstaerke = _zahl(roh.get("volume"))
    # Die Lautstärke nur dort, wo man sie auch stellen kann: NeonPlan
    # zeigt den Regler, sobald `volume_level` eine Zahl ist. Ein Android
    # TV kennt nur lauter und leiser (integrations/androidtv.py) - der
    # Regler wäre einer, der jedes Mal eine Absage bringt.
    if lautstaerke is not None and "set_volume" in befehle:
        attribute["volume_level"] = round(max(0.0, min(100.0, lautstaerke)) / 100, 2)
    if isinstance(roh.get("muted"), bool):
        attribute["is_volume_muted"] = roh["muted"]
    for quelle, ziel in (("track", "media_title"), ("artist", "media_artist"), ("app", "app_name")):
        text = roh.get(quelle)
        if isinstance(text, str) and text.strip():
            attribute[ziel] = text.strip()
    return zustand, attribute


def _kamera(entity: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    # Nur dass es sie gibt und ob sie da ist - kein Bild (ein <img> kann
    # kein Token im Kopf mitschicken, und in die Adresse gehört keines).
    lage = str(_roh(entity).get("state") or "").lower()
    if lage == "offline":
        return "unavailable", {}
    return (lage if lage in ("recording", "streaming") else "idle"), {}


_SAUGER = {
    "cleaning": "cleaning",
    "returning": "returning",
    "docked": "docked",
    # «Lädt» heisst: Er steht in der Station.
    "charging": "docked",
    "paused": "paused",
    "idle": "idle",
    "error": "error",
}


def _sauger(entity: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    roh = _roh(entity)
    attribute: dict[str, Any] = {}
    akku = _zahl(roh.get("battery"))
    if akku is not None:
        attribute["battery_level"] = _prozent(akku)
    return _SAUGER.get(str(roh.get("state") or "").lower(), "idle"), attribute


# Was integrations/nuki.py meldet (und der Türöffner von Ring), jedes
# bewusst zugeordnet. NeonPlan zählt «unlocked», «unlocking», «open» und
# «opening» als offen, alles andere als zu.
_SCHLOSS = {
    "locked": "locked",
    "locking": "locking",
    "unlocked": "unlocked",
    "unlocking": "unlocking",
    # Die Falle ist gezogen - die Tür lässt sich aufdrücken.
    "unlatched": "open",
    "unlatching": "opening",
    # Der Motor steckt fest: Home Assistant hat dafür ein eigenes Wort.
    "motor_blocked": "jammed",
    # Der Türöffner von Ring kennt kein «zu»: Er ist da und wartet.
    "online": "locked",
}


def _schloss(entity: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    lage = str(_roh(entity).get("state") or "").lower()
    if lage == "offline":
        return "unavailable", {}
    # Alles Übrige («uncalibrated», «unknown», Neues) als «unlocked»: Bei
    # einem Schloss ist der vorsichtige Irrtum der, es für offen zu
    # halten. «unknown» stünde dagegen grau da und sagte gar nichts.
    return _SCHLOSS.get(lage, "unlocked"), {}


# Die Betriebsarten der Alarmanlage (integrations/alarm_rules.py) in den
# Worten von Home Assistant. Eine selbst angelegte Betriebsart kennt
# Home Assistant nicht - sie gilt als «zuhause scharf».
_SCHARF = {"nacht": "armed_night", "ausser_haus": "armed_away", "urlaub": "armed_vacation"}


def _alarm(entity: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    roh = _roh(entity)
    lage = str(roh.get("state") or "").lower()
    if lage == "scharf":
        return _SCHARF.get(str(roh.get("mode") or ""), "armed_home"), {}
    if lage == "scharfschaltend":
        return "arming", {}
    # Eintrittsfrist und Voralarm: Es läuft eine Frist, noch ohne Sirene.
    if lage in ("eintritt", "verdacht"):
        return "pending", {}
    if lage == "ausgeloest":
        return "triggered", {}
    # «unscharf» - und «brand»: Solange es brennt, hört die
    # Einbruchmeldung nicht zu (Punkt 615).
    return "disarmed", {}


_JE_ART = {
    "light": _licht,
    "switch": _schalter,
    "cover": _store,
    "sensor": _fuehler,
    "binary_sensor": _melder,
    "media_player": _abspieler,
    "camera": _kamera,
    "vacuum": _sauger,
    "lock": _schloss,
    "alarm_control_panel": _alarm,
}


def _rahmen(ha_id: str, zustand_: str, attribute: dict[str, Any], zeit: str) -> dict[str, Any]:
    return {
        "entity_id": ha_id,
        "state": zustand_,
        "attributes": attribute,
        "last_changed": zeit,
        "last_updated": zeit,
    }


def zustand(entity: dict[str, Any], start: datetime | None = None) -> dict[str, Any] | None:
    """Der Zustand eines Hub-Geräts in HA-Form - oder ``None`` (rein, testbar).

    ``start`` ist der feste Ersatz-Zeitpunkt des Aufrufers (etwa der Start
    des Hubs): Er steht dort, wo der Hub keinen letzten Wechsel kennt.
    Der Zustand ist immer eine Zeichenkette.
    """
    ha_id = kennung(entity)
    if ha_id is None:
        return None
    domaene = ha_id.partition(".")[0]
    zeit = _iso(entity.get("last_change")) or _startzeit(start)
    if domaene == "scene":
        # Der Zustand einer Szene ist der Zeitpunkt ihrer letzten
        # Auslösung - immer, auch wenn die Bridge gerade schweigt. Mit
        # «unavailable» wäre jeder Szenenknopf gesperrt.
        return _rahmen(ha_id, zeit, {"friendly_name": _name(entity)}, zeit)

    lage, attribute = _JE_ART[domaene](entity)
    if not _erreichbar(entity):
        attribute = {k: v for k, v in attribute.items() if k not in _FLUECHTIG}
        # Kein Riegel vor einem Einschaltbefehl (Punkt 768): Ein Beamer
        # oder eine PlayStation ist ausgeschaltet nicht im Netz, lässt
        # sich aber wecken. «unavailable» sperrte genau den Knopf dafür.
        weckbar = domaene == "media_player" and "turn_on" in _befehle(entity)
        # Dasselbe für eine Overkiz-Store: «Nicht erreichbar» heisst dort
        # «hat sich länger nicht gemeldet», nicht «kann nichts empfangen»
        # (integrations/overkiz.py, «Funk ist kein Draht») - ein Befehl
        # kommt meistens trotzdem an, und danach gilt sie wieder als da.
        # Von selbst meldet sich eine io-Store nicht zurück: Mit
        # «unavailable» blieb sie im Bild gesperrt, bis ein Befehl
        # durchkam, und genau den gab es dort nicht. Sie behält also, was
        # `_store` sagt - ohne Stellung, die ist oben schon weggefallen.
        # Nur Overkiz: Bei jeder anderen Store heisst es, was es sagt.
        funkt_trotzdem = domaene == "cover" and _integration(entity) == "overkiz"
        if weckbar:
            lage = "off"
        elif not funkt_trotzdem:
            lage = "unavailable"
    return _rahmen(ha_id, lage, {"friendly_name": _name(entity), **attribute}, zeit)


# ── Abgeleitete Fühler ──────────────────────────────────────────────────

# Feld im Zustand → (Name, Einheit, Klasse, Arten, die es führen dürfen).
# Ein Thermometer meldet die Feuchte als Beilage, eine Messsteckdose die
# Leistung - in Home Assistant sind das eigene Entitäten.
_ABGELEITET = {
    "humidity": ("Luftfeuchtigkeit", "%", "humidity", frozenset({"sensor"})),
    "power": ("Leistung", "W", "power", frozenset({"switch", "light"})),
}


def _felder(entity: dict[str, Any]) -> list[str]:
    """Welche abgeleiteten Fühler dieses Gerät trägt (rein, testbar)."""
    if kennung(entity) is None:
        return []
    roh = _roh(entity)
    kind = str(entity.get("kind") or "")
    felder = []
    for feld, (_, _, klasse, arten) in _ABGELEITET.items():
        if kind not in arten or _zahl(roh.get(feld)) is None:
            continue
        # Ein Feuchtefühler mit dem Feld «humidity» misst dasselbe zweimal.
        if kind == "sensor" and _fuehlerklasse(entity) == klasse:
            continue
        felder.append(feld)
    return felder


def _feld_zustand(entity: dict[str, Any], feld: str, start: datetime | None) -> dict[str, Any]:
    name, einheit, klasse, _ = _ABGELEITET[feld]
    wert = _roh(entity).get(feld)
    zahl = _zahl(wert)
    attribute: dict[str, Any] = {
        "friendly_name": f"{_name(entity)} {name}",
        "unit_of_measurement": einheit,
        "device_class": klasse,
    }
    if not _erreichbar(entity):
        lage = "unavailable"
    elif zahl is None:
        lage = "unknown"
    else:
        lage = _zahltext(zahl, wert)
        attribute["state_class"] = "measurement"
    zeit = _iso(entity.get("last_change")) or _startzeit(start)
    return _rahmen(fuehler_kennung(str(entity.get("id")), feld), lage, attribute, zeit)


# ── Verzeichnis ─────────────────────────────────────────────────────────


def _bereich(ding: dict[str, Any]) -> str | None:
    """Der Bereich eines Geräts oder einer Szene: ihr (erster) Raum."""
    raum = ding.get("room")
    if not raum:
        raeume = ding.get("rooms")
        raum = raeume[0] if isinstance(raeume, (list, tuple)) and raeume else None
    return bereich_id(str(raum)) if raum else None


def _eintrag(
    ha_id: str, bereich: str | None, device_id: str | None, name: str, plattform: str
) -> dict[str, Any]:
    return {
        "entity_id": ha_id,
        "area_id": bereich,
        "device_id": device_id,
        "name": name,
        "platform": plattform,
        "hidden": False,
        "entity_category": None,
        "labels": [],
    }


def eintrag(entity: dict[str, Any]) -> dict[str, Any] | None:
    """Der Verzeichniseintrag eines Hub-Geräts (``hass.entities``) oder ``None`` (rein, testbar)."""
    ha_id = kennung(entity)
    if ha_id is None:
        return None
    hub_id = str(entity.get("id"))
    return _eintrag(ha_id, _bereich(entity), geraete_id(hub_id), _name(entity), _integration(entity))


def geraete_eintrag(entity: dict[str, Any]) -> dict[str, Any] | None:
    """Der Geräteeintrag eines Hub-Geräts (``hass.devices``) oder ``None`` (rein, testbar).

    Die ``device_id`` teilt das Gerät mit seinen abgeleiteten Fühlern:
    NeonPlan ordnet einer Steckdose ihren Leistungsfühler nur darüber zu
    (``powerSensorOf`` in ``frontend/src/devices.ts``).
    """
    if kennung(entity) is None:
        return None
    return {
        "id": geraete_id(str(entity.get("id"))),
        "area_id": _bereich(entity),
        "name": _name(entity),
    }


def abbild(entity: dict[str, Any], start: datetime | None = None) -> Abbild | None:
    """Alles, was aus **einem** Hub-Gerät in HA-Form wird - oder ``None`` (rein, testbar).

    Die Hauptentität und ihre abgeleiteten Fühler, je mit Zustand und
    Verzeichniseintrag, dazu der Geräteeintrag. Die Route merkt sich je
    Verbindung und Hub-Gerät, was sie davon gesendet hat, und vergleicht:
    Was hier nicht mehr steht, gibt es für die Oberfläche nicht mehr.
    """
    haupt = zustand(entity, start)
    haupt_eintrag = eintrag(entity)
    geraet = geraete_eintrag(entity)
    if haupt is None or haupt_eintrag is None or geraet is None:
        return None
    hub_id = str(entity.get("id"))
    teile: dict[str, Teil] = {haupt["entity_id"]: {"state": haupt, "eintrag": haupt_eintrag}}
    for feld in _felder(entity):
        ha_id = fuehler_kennung(hub_id, feld)
        teile[ha_id] = {
            "state": _feld_zustand(entity, feld, start),
            # Der eigene Name ohne das Gerät davor - so zeigt ihn NeonPlan
            # dort, wo das Gerät schon darübersteht (entityName).
            "eintrag": _eintrag(
                ha_id, geraet["area_id"], geraet["id"], _ABGELEITET[feld][0], _integration(entity)
            ),
        }
    return {
        "hub_id": hub_id,
        "kennung": haupt["entity_id"],
        "device_id": geraet["id"],
        "geraet": geraet,
        "teile": teile,
    }


def bereiche(raeume: Iterable[str]) -> dict[str, dict[str, Any]]:
    """Die Raumliste als ``hass.areas`` (rein, testbar).

    Etagen gibt es in dieser Fassung nicht: Räume zeichnet und benennt
    man im Editor und wählt je Raum den Bereich.
    """
    ergebnis: dict[str, dict[str, Any]] = {}
    for raum in raeume:
        name = str(raum or "")
        if not name.strip():
            continue
        area_id = bereich_id(name)
        ergebnis.setdefault(
            area_id,
            {"area_id": area_id, "name": name, "floor_id": None, "icon": None, "picture": None},
        )
    return ergebnis


# ── Szenen des Hubs ─────────────────────────────────────────────────────


def _szenen_geraete(szene: dict[str, Any]) -> list[str]:
    """Die Hub-Kennungen aller Geräte, die eine Szene anfasst."""
    kennungen = [
        str(aktion.get("entity_id") or "")
        for aktion in [*(szene.get("actions") or []), *(szene.get("exit_actions") or [])]
        if isinstance(aktion, dict)
    ]
    kennungen += [str(k or "") for k in szene.get("entity_ids") or []]
    # Das «Danach» einer Szene mit Ausgang (Punkt 791) schaltet auch
    # Geräte: Eine Szene, die dabei ein Schloss anfasst, gehört nicht ins
    # 3D-Haus, selbst wenn ihre Aktionen harmlos sind.
    kennungen += [str(k or "") for k in szene.get("exit_entity_ids") or []]
    return list(dict.fromkeys(k for k in kennungen if k))


def _gesperrt(entity: dict[str, Any]) -> bool:
    """Ein Schloss oder eine Alarmanlage - auch wenn jemand die Art umgestellt hat.

    Beide Felder zählen: Was als Schloss gemeldet ist, bleibt für das
    3D-Haus eines, egal was heute an der Kachel steht.
    """
    return bool({str(entity.get("kind") or ""), str(entity.get("native_kind") or "")} & NIE_SCHALTEN)


def _szenen_grund(szene: dict[str, Any], nach_id: dict[str, dict[str, Any]]) -> str | None:
    """Warum eine Szene nicht ins 3D-Haus darf: ``"unsichtbar"``, ``"schloss"`` - oder ``None``."""
    betroffen = _szenen_geraete(szene)
    # Erst die Sicht, dann das Schloss: Wer ein Gerät nicht sehen darf,
    # soll auch nicht erfahren, dass es ein Schloss ist.
    if any(k not in nach_id for k in betroffen):
        return "unsichtbar"
    if any(_gesperrt(nach_id[k]) for k in betroffen):
        return "schloss"
    return None


def _nach_id(geraete: Iterable[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(e.get("id")): e for e in geraete if e.get("id")}


def szene_erlaubt(szene: dict[str, Any], geraete: Iterable[dict[str, Any]]) -> bool:
    """Darf diese Hub-Szene ins 3D-Haus? (rein, testbar)

    Nur wenn **alle** ihre Geräte in der sichtbaren Geräteliste des
    Benutzers stehen und keines ein Schloss oder eine Alarmanlage ist.
    Die Szenenroute des Hubs prüft von sich aus weder Kind-Sperre noch
    Raumschranke und schaltet jedes Gerät direkt - über eine Szene käme
    ein Kind sonst an das Licht im Elternschlafzimmer, und ein Tipp im
    3D-Bild an die Haustür.
    """
    return _szenen_grund(szene, _nach_id(geraete)) is None


def _erste_je_kennung(szenen: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Je Szenenkennung die erste Szene der Liste - die, die der Hub ausführt (rein, testbar).

    Zweimal dieselbe ``id:`` in der config.yaml weist der Hub nicht ab,
    und ``SceneManager.get`` (core/scenes.py) nimmt die erste. Geprüft
    wurde hier aber Szene für Szene: Stand zuerst eine mit Schloss und
    danach eine harmlose, kam die harmlose ins Bild - und ein Tipp darauf
    löste die erste aus. Also zählt je Kennung nur die Szene, die
    wirklich liefe. Szenen ohne Kennung bleiben draussen wie bisher.
    """
    erste: dict[str, dict[str, Any]] = {}
    for szene in szenen:
        if szene.get("id"):
            erste.setdefault(str(szene["id"]), szene)
    return list(erste.values())


def erlaubte_szenen(
    szenen: Iterable[dict[str, Any]], geraete: Iterable[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Die Hub-Szenen, die dieser Benutzer im 3D-Haus sieht (rein, testbar).

    Bei doppelter Kennung entscheidet die erste Szene (siehe
    ``_erste_je_kennung``): Ist sie nicht erlaubt, gibt es die Kennung
    nicht - auch wenn eine spätere harmlos wäre.
    """
    nach_id = _nach_id(geraete)
    return [s for s in _erste_je_kennung(szenen) if _szenen_grund(s, nach_id) is None]


def szenen_zustand(szene: dict[str, Any], start: datetime | None = None) -> dict[str, Any]:
    """Der Zustand einer Hub-Szene: immer ein ISO-Zeitpunkt (rein, testbar).

    Die letzte Auslösung, wenn der Aufrufer sie beilegt (``at``, Sekunden
    seit 1970 - so steht sie im Rückweg-Speicher der Szenen), sonst der
    feste Ersatz-Zeitpunkt.
    """
    zeit = _iso(szene.get("at")) or _startzeit(start)
    name = str(szene.get("name") or szene.get("id") or "")
    return _rahmen(szenen_kennung(str(szene.get("id"))), zeit, {"friendly_name": name}, zeit)


def szenen_eintrag(szene: dict[str, Any]) -> dict[str, Any]:
    """Der Verzeichniseintrag einer Hub-Szene - ohne Gerät (rein, testbar)."""
    name = str(szene.get("name") or szene.get("id") or "")
    return _eintrag(szenen_kennung(str(szene.get("id"))), _bereich(szene), None, name, "homepilot")


def szenen_abbild(szene: dict[str, Any], start: datetime | None = None) -> dict[str, Any]:
    """Kennung, Zustand und Verzeichniseintrag einer Hub-Szene in einem (rein, testbar)."""
    return {
        "scene_id": str(szene.get("id")),
        "kennung": szenen_kennung(str(szene.get("id"))),
        "state": szenen_zustand(szene, start),
        "eintrag": szenen_eintrag(szene),
    }


# ── Sonne ───────────────────────────────────────────────────────────────


def sonne(wann: datetime, lat: float, lon: float) -> dict[str, Any]:
    """Der Sonnenstand als ``sun.sun`` (rein, testbar).

    Der Hub rechnet ihn selbst, damit die Koordinaten das Haus nicht
    verlassen: Stünden sie in ``hass.config``, schickte «Umgebung laden»
    sie an einen fremden Kartendienst. Azimut wie in Home Assistant:
    0 = Norden, im Uhrzeigersinn.
    """
    if wann.tzinfo is None or wann.utcoffset() is None:
        # Eine Zeit ohne Zone hiesse je nach Rechner etwas anderes - und
        # die Sonne stünde im Sommer zwei Stunden daneben.
        raise ValueError("sonne() braucht eine Zeit mit Zeitzone.")
    hoehe, azimut = sun_position(wann, lat, lon)
    spaeter, _ = sun_position(wann + timedelta(minutes=10), lat, lon)
    zeit = wann.astimezone(UTC).isoformat(timespec="seconds")
    return _rahmen(
        "sun.sun",
        # Dieselbe Grenze wie der Sonnenauf- und -untergang des Hubs
        # (astro.ZENITH: Brechung der Luft und halbe Sonnenscheibe).
        "above_horizon" if hoehe > 90.0 - ZENITH else "below_horizon",
        {"elevation": hoehe, "azimuth": azimut, "rising": spaeter > hoehe, "friendly_name": "Sonne"},
        zeit,
    )


# ── Der ganze Stand ─────────────────────────────────────────────────────


def stand(
    geraete: Iterable[dict[str, Any]],
    szenen: Iterable[dict[str, Any]],
    raeume: Iterable[str],
    wann: datetime,
    lat: float,
    lon: float,
    start: datetime | None = None,
) -> dict[str, dict[str, Any]]:
    """Das ganze Haus für ``hass``: ``states``, ``entities``, ``devices``, ``areas`` (rein, testbar).

    ``geraete`` ist die **sichtbare** Geräteliste des Benutzers. Die
    Szenen werden hier noch einmal gegen sie geprüft - wer die ganze
    Szenenliste hereingibt, bekommt trotzdem nur die erlaubten heraus.
    """
    geraete = list(geraete)
    states: dict[str, Any] = {}
    entities: dict[str, Any] = {}
    devices: dict[str, Any] = {}
    for entity in geraete:
        bild = abbild(entity, start)
        # Zwei Geräte mit derselben Kennung dürfte es nicht geben; wenn
        # doch, gilt das erste - wie auf dem Rückweg (geraete_nach_kennung).
        if bild is None or bild["kennung"] in states:
            continue
        devices[bild["device_id"]] = bild["geraet"]
        for ha_id, teil in bild["teile"].items():
            states.setdefault(ha_id, teil["state"])
            entities.setdefault(ha_id, teil["eintrag"])
    for szene in erlaubte_szenen(szenen, geraete):
        szenenbild = szenen_abbild(szene, start)
        states.setdefault(szenenbild["kennung"], szenenbild["state"])
        entities.setdefault(szenenbild["kennung"], szenenbild["eintrag"])
    sonnenstand = sonne(wann, lat, lon)
    states[sonnenstand["entity_id"]] = sonnenstand
    return {"states": states, "entities": entities, "devices": devices, "areas": bereiche(raeume)}


def geraete_nach_kennung(
    geraete: Iterable[dict[str, Any]], szenen: Iterable[dict[str, Any]]
) -> dict[str, Ziel]:
    """Der Rückweg: HA-Kennung → wohin sie im Hub zeigt (rein, testbar).

    Enthält genau, was ``stand`` für dieselben Listen herausgibt (ohne die
    Sonne): Geräte, ihre abgeleiteten Fühler und die erlaubten Szenen.
    """
    geraete = list(geraete)
    ziele: dict[str, Ziel] = {}
    for entity in geraete:
        ha_id = kennung(entity)
        if ha_id is None or ha_id in ziele:
            continue
        hub_id = str(entity.get("id"))
        ziele[ha_id] = Ziel("geraet", hub_id, entity)
        for feld in _felder(entity):
            ziele.setdefault(fuehler_kennung(hub_id, feld), Ziel("fuehler", hub_id, entity, feld))
    for szene in erlaubte_szenen(szenen, geraete):
        scene_id = str(szene.get("id"))
        ziele.setdefault(szenen_kennung(scene_id), Ziel("szene", scene_id, szene))
    return ziele


# ── Dienste: von Home Assistant zurück ins Haus ─────────────────────────

_SCHALTEN = frozenset({"turn_on", "turn_off", "toggle"})

# Jeder Dienst, den die Oberfläche ruft und den das Haus ausführt.
DIENSTE: dict[str, frozenset[str]] = {
    "homeassistant": _SCHALTEN,
    "light": _SCHALTEN,
    "switch": _SCHALTEN,
    # NeonPlan ruft «<domäne>.toggle» auch für diese beiden. Im Hub sind
    # ein Helfer-Schalter und ein Ventilator schlicht Schalter.
    "input_boolean": _SCHALTEN,
    "fan": _SCHALTEN,
    "cover": frozenset(
        {
            "open_cover",
            "close_cover",
            "stop_cover",
            "set_cover_position",
            "set_cover_tilt_position",
            "open_cover_tilt",
            "close_cover_tilt",
            "stop_cover_tilt",
            "toggle",
        }
    ),
    "media_player": frozenset(
        {
            "media_play",
            "media_pause",
            "media_play_pause",
            "media_stop",
            "media_next_track",
            "media_previous_track",
            "volume_set",
            "volume_mute",
            "volume_up",
            "volume_down",
            "turn_on",
            "turn_off",
            "toggle",
        }
    ),
    "scene": frozenset({"turn_on"}),
    "vacuum": frozenset({"start", "pause", "stop", "return_to_base", "locate"}),
}

# Dienste, die die Oberfläche ruft, für die es im Haus aber nichts gibt -
# bewusst abgelehnt, jeder mit seinem Satz. Ein Stern steht für jeden
# Dienst der Domäne.
_GIBT_ES_NICHT: dict[tuple[str, str], str] = {
    ("climate", "*"): "Heizungen und Klimageräte gibt es im 3D-Haus nicht.",
    ("media_player", "play_media"): (
        "Einen Titel starten kann das 3D-Haus nicht - das geht in der App."
    ),
    ("media_player", "select_source"): (
        "Die Quelle wählen kann das 3D-Haus nicht - das geht in der App."
    ),
    ("script", "*"): "Skripte gibt es im 3D-Haus nicht - Szenen und Abläufe stehen in der App.",
    ("automation", "*"): "Abläufe startet das 3D-Haus nicht - das geht in der App.",
    ("button", "*"): "Taster drückt das 3D-Haus nicht.",
    ("input_button", "*"): "Taster drückt das 3D-Haus nicht.",
    ("select", "*"): "Auswahlfelder gibt es im 3D-Haus nicht.",
    ("input_select", "*"): "Auswahlfelder gibt es im 3D-Haus nicht.",
    ("neonplan3d", "*"): "Diesen Dienst gibt es nur mit Home Assistant.",
}

_DOMAENE_FUER_DIENST = {"input_boolean": "switch", "fan": "switch"}

# Wie viele Kennungen ein Dienstaufruf nennen darf. Die Grenze der Route
# zählt Bytes (64 KiB) und liesse rund 11 000 kurze Kennungen zu - jede
# erfundene bekäme ihre eigene Absage und ihre eigene Logzeile, ohne ein
# ``await`` dazwischen. «Alles aus» nennt jedes eingeschaltete Gerät in
# einem Aufruf, die Grenze muss also deutlich über den Geräten eines
# Hauses liegen (das Probehaus der Prüfung: 319 Geräte, 418 Zustände).
MAX_ZIELE = 1000


def _dienst_pruefen(domain: str, service: str) -> None:
    """Gibt es diesen Dienst? Wirft sonst die passende Absage."""
    # Zuerst und ohne Blick auf die Ziele: Kein Dienst dieser beiden
    # Domänen kommt je bis zu einem Gerät.
    if domain in ("lock", "alarm_control_panel"):
        raise Abgelehnt("not_allowed", SATZ_SCHLOSS)
    if service in DIENSTE.get(domain, frozenset()):
        return
    satz = _GIBT_ES_NICHT.get((domain, service)) or _GIBT_ES_NICHT.get((domain, "*"))
    if satz:
        raise Abgelehnt("not_supported", satz)
    raise Abgelehnt("unknown_service", f"Den Dienst «{domain}.{service}» kennt das 3D-Haus nicht.")


def _ziele(data: Any) -> list[str]:
    """``data.entity_id`` als Liste - eine Zeichenkette oder eine Liste, kein ``target``."""
    roh = data.get("entity_id") if isinstance(data, dict) else None
    liste = [roh] if isinstance(roh, str) else roh if isinstance(roh, (list, tuple)) else []
    return list(dict.fromkeys(k.strip() for k in liste if isinstance(k, str) and k.strip()))


class _Geraet:
    """Ein Gerät, an das gerade ein Dienst geht - mit dem, was jede Übersetzung braucht."""

    def __init__(self, entity: dict[str, Any], ha_id: str) -> None:
        self.entity = entity
        self.ha_id = ha_id
        self.hub_id = str(entity.get("id"))
        self.name = _name(entity)
        self.befehle = _befehle(entity)
        self.roh = _roh(entity)

    def schritt(self, command: str, data: dict[str, Any] | None = None) -> Geraetebefehl:
        return Geraetebefehl(self.hub_id, command, data or {}, self.ha_id)

    def fuehrt(
        self, command: str, data: dict[str, Any] | None = None, satz: str = ""
    ) -> Geraetebefehl:
        """Der Schritt - oder die Absage, wenn das Gerät den Befehl nicht führt.

        Nicht stumm verschlucken: Ein Knopf, der nichts tut und nichts
        sagt, sieht aus wie ein kaputtes Haus.
        """
        if command not in self.befehle:
            raise Abgelehnt("not_supported", satz or f"«{self.name}» kann das nicht ({command}).")
        return self.schritt(command, data)


def _zahl_aus(data: dict[str, Any], feld: str, was: str) -> float:
    zahl = _zahl(data.get(feld))
    if zahl is None:
        raise Abgelehnt("invalid_format", f"{was} ist keine Zahl.")
    return zahl


def _licht_dienst(service: str, data: dict[str, Any], g: _Geraet) -> list[Schritt]:
    an = _an(g.roh.get("state"))
    if service == "turn_off":
        return [g.fuehrt("turn_off")]
    if service == "toggle":
        if "toggle" in g.befehle:
            return [g.schritt("toggle")]
        return [g.fuehrt("turn_off" if an else "turn_on")]

    # turn_on. Im Hub nimmt «turn_on» eine Beilage nur bei Hue an;
    # Zigbee2MQTT, Tuya und die Demo werfen sie weg. Also je Angabe ein
    # eigener Befehl, wie bei Google Home (core/googlehome.py).
    helligkeit: int | None = None
    if "brightness_pct" in data:
        helligkeit = _prozent(_zahl_aus(data, "brightness_pct", "Die Helligkeit"))
    elif "brightness" in data:
        roh = max(0.0, min(255.0, _zahl_aus(data, "brightness", "Die Helligkeit")))
        # Der kleinste Wert von Home Assistant (1 von 255) ist nicht «aus».
        helligkeit = max(1, round(roh * 100 / 255)) if roh > 0 else 0
    farbe: str | None = None
    if "rgb_color" in data:
        teile = data.get("rgb_color")
        zahlen = [_zahl(t) for t in teile] if isinstance(teile, (list, tuple)) else []
        if len(zahlen) != 3 or any(z is None or not 0 <= z <= 255 for z in zahlen):
            raise Abgelehnt("invalid_format", "Die Farbe braucht drei Zahlen von 0 bis 255.")
        farbe = "#" + "".join(f"{round(z or 0):02x}" for z in zahlen)
    mirek: int | None = None
    if "color_temp_kelvin" in data or "kelvin" in data:
        feld = "color_temp_kelvin" if "color_temp_kelvin" in data else "kelvin"
        kelvin = _zahl_aus(data, feld, "Der Weisston")
        if not 1000 <= kelvin <= 20000:
            raise Abgelehnt("invalid_format", "Der Weisston liegt ausserhalb von 1000 bis 20000 Kelvin.")
        mirek = round(1_000_000 / kelvin)
    elif "color_temp" in data:
        mirek = round(_zahl_aus(data, "color_temp", "Der Weisston"))
        if not 50 <= mirek <= 1000:
            raise Abgelehnt("invalid_format", "Der Weisston liegt ausserhalb von 50 bis 1000 Mirek.")

    # Helligkeit 0 heisst in Home Assistant «aus».
    if helligkeit == 0:
        return [g.fuehrt("turn_off")]
    schritte: list[Schritt] = []
    if helligkeit is not None:
        schritte.append(
            g.fuehrt("set_brightness", {"brightness": helligkeit}, f"«{g.name}» lässt sich nicht dimmen.")
        )
    elif not an or (farbe is None and mirek is None):
        # Eine Farbe allein schaltet nicht jede Lampe ein - die Demo ja,
        # Zigbee nicht unbedingt. Also zuerst an, dann die Farbe.
        #
        # Der Weisston reist dabei gleich mit (Punkt 645, wie in
        # core/automation.py): Bei Hue sind zwei Befehle zwei PUT, und
        # der zweite ging auf der Funkstrecke der Lampe unter - «Büro
        # Spot 1 schaltete immer auf warmweiss». Mit der Beilage legt Hue
        # ihn in denselben PUT wie das Einschalten (`light_body`); der
        # Schritt «set_color_temp» unten bleibt für alle, die die Beilage
        # nicht lesen, und bestätigt bei Hue nur noch. Nur der Weisston,
        # nicht die Farbe: Eine Leuchte reichte sie an jeden Spot weiter,
        # der «turn_on» führt - auch an einen ohne Farbe.
        vorab = {"color_temp": mirek} if mirek is not None and farbe is None else None
        schritte.append(g.fuehrt("turn_on", vorab))
    if farbe is not None:
        schritte.append(g.fuehrt("set_color", {"color": farbe}, f"«{g.name}» kann keine Farben."))
    if mirek is not None:
        schritte.append(
            g.fuehrt("set_color_temp", {"color_temp": mirek}, f"«{g.name}» kann keinen Weisston.")
        )
    return schritte


def _schalter_dienst(service: str, g: _Geraet) -> list[Schritt]:
    if service == "toggle" and "toggle" not in g.befehle:
        service = "turn_off" if _an(g.roh.get("state")) else "turn_on"
    return [g.fuehrt(service)]


def _store_dienst(service: str, data: dict[str, Any], g: _Geraet) -> list[Schritt]:
    def fahren(auf: bool) -> Geraetebefehl:
        befehl = "open" if auf else "close"
        if befehl in g.befehle:
            return g.schritt(befehl)
        # Manche Storen kennen nur die Stellung - «ganz auf» ist dann 100.
        wort = "öffnen" if auf else "schliessen"
        return g.fuehrt(
            "set_position", {"position": 100 if auf else 0}, f"«{g.name}» lässt sich nicht {wort}."
        )

    if service == "open_cover":
        return [fahren(True)]
    if service == "close_cover":
        return [fahren(False)]
    if service in ("stop_cover", "stop_cover_tilt"):
        return [g.fuehrt("stop", satz=f"«{g.name}» lässt sich nicht anhalten.")]
    if service == "set_cover_position":
        stellung = _prozent(_zahl_aus(data, "position", "Die Stellung"))
        return [
            g.fuehrt(
                "set_position",
                {"position": stellung},
                f"«{g.name}» fährt nur ganz auf oder ganz zu.",
            )
        ]
    ohne_lamellen = f"«{g.name}» hat keine verstellbaren Lamellen."
    if service == "set_cover_tilt_position":
        neigung = _prozent(_zahl_aus(data, "tilt_position", "Die Lamellenstellung"))
        return [g.fuehrt("set_tilt", {"tilt": neigung}, ohne_lamellen)]
    if service in ("open_cover_tilt", "close_cover_tilt"):
        return [g.fuehrt("set_tilt", {"tilt": 100 if service == "open_cover_tilt" else 0}, ohne_lamellen)]
    # toggle: zu → auf, sonst zu. Eine Store, deren Stellung niemand
    # kennt, gilt als offen (siehe _store) und fährt also zu.
    return [fahren(str(g.roh.get("state") or "").lower() == "closed")]


def _abspieler_aus(g: _Geraet) -> bool:
    """Ist der Abspieler aus? Ein verstummter gilt als aus - er lässt sich vielleicht wecken."""
    return not _erreichbar(g.entity) or str(g.roh.get("state") or "").lower() in (
        "off",
        "standby",
        "unavailable",
    )


def _abspieler_dienst(service: str, data: dict[str, Any], g: _Geraet) -> list[Schritt]:
    spielt = str(g.roh.get("state") or "").lower() in _SPIELT

    def strom(befehl: str) -> Geraetebefehl:
        # Ein Google-Lautsprecher im Leerlauf steht als «aus» im Bild
        # (integrations/google_cast.py meldet «standby»), und NeonPlan
        # bietet dort den Einschaltknopf an - einen Befehl dafür führt die
        # Box aber nicht. Der Satz steht dann in der Oberfläche; er soll
        # sagen, was ist, nicht wie der Befehl heisst.
        wort = "einschalten" if befehl == "turn_on" else "ausschalten"
        return g.fuehrt(befehl, satz=f"«{g.name}» lässt sich von hier nicht {wort}.")

    if service in ("turn_on", "turn_off"):
        return [strom(service)]
    if service == "toggle":
        # Aus dem Zustand, nicht über «toggle» des Geräts: Das heisst je
        # nach Integration «Wiedergabe umschalten» oder «Strom umschalten».
        return [strom("turn_on" if _abspieler_aus(g) else "turn_off")]
    if service == "media_play":
        return [g.fuehrt("play")]
    if service == "media_pause":
        return [g.fuehrt("pause")]
    if service == "media_play_pause":
        return [g.fuehrt("pause" if spielt else "play")]
    if service == "media_stop":
        return [g.schritt("stop") if "stop" in g.befehle else g.fuehrt("pause")]
    if service == "media_next_track":
        return [g.fuehrt("next")]
    if service == "media_previous_track":
        return [g.fuehrt("previous")]
    if service in ("volume_up", "volume_down"):
        return [g.fuehrt(service)]
    if service == "volume_set":
        pegel = max(0.0, min(1.0, _zahl_aus(data, "volume_level", "Die Lautstärke")))
        return [
            g.fuehrt(
                "set_volume",
                {"volume": round(pegel * 100)},
                f"«{g.name}» kennt nur lauter und leiser, keine feste Lautstärke.",
            )
        ]
    # volume_mute
    stumm = data.get("is_volume_muted")
    if not isinstance(stumm, bool):
        raise Abgelehnt("invalid_format", "Stumm oder nicht - die Angabe fehlt.")
    # Die Demo und der Android TV schalten bei «mute» nur um und lesen
    # `muted` nicht. Steht der Ton schon so, wie er soll, wäre ein
    # Befehl also genau der falsche.
    if isinstance(g.roh.get("muted"), bool) and g.roh["muted"] == stumm:
        return []
    return [g.fuehrt("mute", {"muted": stumm})]


_SAUGERBEFEHL = {
    "start": "start",
    "pause": "pause",
    "stop": "stop",
    "return_to_base": "dock",
    "locate": "locate",
}


def _passt_nicht(domain: str, service: str, name: str) -> Abgelehnt:
    return Abgelehnt("not_supported", f"«{domain}.{service}» passt nicht zu «{name}».")


def _geraete_schritte(domain: str, service: str, data: dict[str, Any], g: _Geraet) -> list[Schritt]:
    """Ein Dienst auf ein Gerät des Hubs - nach **seiner** Art."""
    if _gesperrt(g.entity):
        raise Abgelehnt("not_allowed", SATZ_SCHLOSS)
    eigene = g.ha_id.partition(".")[0]
    allgemein = domain == "homeassistant"
    if not allgemein and _DOMAENE_FUER_DIENST.get(domain, domain) != eigene:
        raise _passt_nicht(domain, service, g.name)

    if eigene == "light":
        return _licht_dienst(service, data, g)
    if eigene == "switch":
        return _schalter_dienst(service, g)
    if eigene == "cover":
        if allgemein and service != "toggle":
            # Home Assistant kennt dafür auch nichts.
            raise _Uebersprungen(
                "not_supported",
                f"Eine Store kennt kein Ein und Aus - «{g.name}» fährt man auf oder zu.",
            )
        return _store_dienst(service, data, g)
    if eigene == "media_player":
        return _abspieler_dienst(service, data, g)
    if eigene == "scene":
        if service == "turn_off":
            raise _Uebersprungen(
                "not_supported", f"Eine Szene löst man aus - «{g.name}» lässt sich nicht ausschalten."
            )
        return [g.fuehrt("activate")]
    if eigene == "vacuum" and not allgemein:
        return [g.fuehrt(_SAUGERBEFEHL[service])]
    # Fühler, Melder, Kameras - und der Sauger unter «homeassistant.*».
    # Manche Melder führen im Hub Befehle (der Demo-Bewegungsmelder lässt
    # sich zum Prüfen «einschalten»): Hierher kommt davon nichts.
    raise _Uebersprungen("not_supported", f"«{g.name}» lässt sich nicht ein- oder ausschalten.")


def _ziel_schritte(
    domain: str,
    service: str,
    data: dict[str, Any],
    ha_id: str,
    ziele: dict[str, Ziel],
    gesperrte_szenen: frozenset[str],
) -> list[Schritt]:
    ziel = ziele.get(ha_id)
    if ziel is None:
        # Eine Szene mit Schloss oder Alarmanlage bekommt den Satz dazu.
        # Alles andere - auch eine Szene mit einem Gerät, das dieser
        # Benutzer nicht sieht - gibt es für ihn schlicht nicht.
        if ha_id in gesperrte_szenen:
            raise Abgelehnt("not_allowed", SATZ_SCHLOSS)
        raise Abgelehnt("not_found", SATZ_NICHT_FREIGEGEBEN)
    if ziel.art == "geraet":
        return _geraete_schritte(domain, service, data, _Geraet(ziel.daten, ha_id))
    allgemein = domain == "homeassistant"
    if ziel.art == "szene":
        name = str(ziel.daten.get("name") or ziel.id)
        if domain not in ("scene", "homeassistant"):
            raise _passt_nicht(domain, service, name)
        if service == "turn_off":
            raise _Uebersprungen(
                "not_supported", f"Eine Szene löst man aus - «{name}» lässt sich nicht ausschalten."
            )
        return [Szenenaufruf(ziel.id, ha_id)]
    # Ein abgeleiteter Fühler.
    name = f"{_name(ziel.daten)} {_ABGELEITET[ziel.feld][0]}"
    if allgemein:
        raise _Uebersprungen("not_supported", f"«{name}» lässt sich nicht ein- oder ausschalten.")
    raise _passt_nicht(domain, service, name)


def dienst_je_geraet(
    domain: str,
    service: str,
    data: dict[str, Any] | None,
    geraete: Iterable[dict[str, Any]],
    szenen: Iterable[dict[str, Any]],
) -> list[tuple[str, list[Schritt] | Abgelehnt]]:
    """Ein Dienstaufruf, je genanntem Gerät aufgelöst (rein, testbar).

    Für jede Kennung aus ``data.entity_id`` (in der Reihenfolge des
    Aufrufs, doppelte einmal) die Schritte oder die Absage. So kann die
    Route «alle Lichter im Raum» schalten und dabei sagen, welches Gerät
    warum nicht mitkam - ein Plan darf Geräte nennen, die dieser Benutzer
    nicht sieht.

    Wirft ``Abgelehnt`` nur für den Aufruf als Ganzes: unbekannter oder
    bewusst nicht übersetzter Dienst, jeder Dienst auf ``lock`` und
    ``alarm_control_panel``, kein Gerät genannt.

    Ein Gerät, zu dem ``homeassistant.turn_on``/``turn_off`` nicht passt
    (eine Store, eine Szene beim Ausschalten, ein Fühler), bekommt in
    einer gemischten Liste eine leere Schrittliste - allein gerufen die
    Absage mit Satz.
    """
    domain, service = str(domain or ""), str(service or "")
    beilage = data if isinstance(data, dict) else {}
    _dienst_pruefen(domain, service)
    kennungen = _ziele(beilage)
    if not kennungen:
        raise Abgelehnt("invalid_format", "Der Aufruf nennt kein Gerät.")
    if len(kennungen) > MAX_ZIELE:
        # Für den Aufruf als Ganzes, nicht je Kennung: Eine Zeile im Log
        # und ein Eintrag in der Antwort statt Tausender.
        raise Abgelehnt("invalid_format", f"Der Aufruf nennt zu viele Geräte - höchstens {MAX_ZIELE}.")

    geraete, szenen = list(geraete), list(szenen)
    ziele = geraete_nach_kennung(geraete, szenen)
    nach_id = _nach_id(geraete)
    # Auch hier je Kennung nur die Szene, die liefe: Sonst nennte die
    # Absage den Grund einer zweiten Szene gleicher Kennung - und verriete
    # deren Schloss, wo es die erste für diesen Benutzer gar nicht gibt.
    gesperrte_szenen = frozenset(
        szenen_kennung(str(s.get("id")))
        for s in _erste_je_kennung(szenen)
        if _szenen_grund(s, nach_id) == "schloss"
    )

    ergebnis: list[tuple[str, list[Schritt] | Abgelehnt]] = []
    for ha_id in kennungen:
        try:
            ergebnis.append(
                (ha_id, _ziel_schritte(domain, service, beilage, ha_id, ziele, gesperrte_szenen))
            )
        except Abgelehnt as absage:
            ergebnis.append((ha_id, absage))
    # Übersprungen wird nur, wenn sonst etwas geschieht. Wer eine Store
    # allein «einschaltet», soll lesen, warum sich nichts bewegt.
    if any(isinstance(wert, list) and wert for _, wert in ergebnis):
        ergebnis = [
            (ha_id, [] if isinstance(wert, _Uebersprungen) else wert) for ha_id, wert in ergebnis
        ]
    return ergebnis


def dienst(
    domain: str,
    service: str,
    data: dict[str, Any] | None,
    geraete: Iterable[dict[str, Any]],
    szenen: Iterable[dict[str, Any]],
) -> list[Schritt]:
    """Ein Dienstaufruf als Schritte fürs Haus - ganz oder gar nicht (rein, testbar).

    Die Schritte aller genannten Geräte in der Reihenfolge des Aufrufs.
    Lehnt das Haus auch nur eines davon ab, wirft die Funktion dessen
    ``Abgelehnt`` und gibt **nichts** zurück. Wer trotz eines
    abgelehnten Geräts die übrigen schalten will, nimmt
    ``dienst_je_geraet``.
    """
    schritte: list[Schritt] = []
    for _, wert in dienst_je_geraet(domain, service, data, geraete, szenen):
        if isinstance(wert, Abgelehnt):
            raise wert
        schritte.extend(wert)
    return schritte
