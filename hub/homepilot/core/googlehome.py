"""Google Home: das Haus in Googles Sprache (Punkt 767 der Werkbank).

Der Wunsch war, mit den Google-Lautsprechern frei zu reden - «Hey Google,
ich bin heute im Homeoffice» - ohne für jeden Satz eine Routine anzulegen.
Den gesprochenen Satz gibt Google niemandem heraus; aber seit Gemini auf
den Lautsprechern läuft, versteht der Lautsprecher selbst freie Sätze und
steuert, was in Google Home eingebunden ist. Also bindet sich der Hub dort
ein wie ein Hersteller («Cloud-to-cloud»): Google fragt, was es gibt
(SYNC), wie es steht (QUERY), und sagt, was zu tun ist (EXECUTE).

Hier steht nur die Übersetzung, ohne Netz und ohne Hub: Geräte und Szenen
hinein, Googles Antworten hinaus. Was dabei wirklich geschaltet wird,
erledigt ein ``Haus`` - die schmale Schnittstelle unten. Die Route gibt
eines herein, das mit den Rechten des verknüpften Benutzers handelt; die
Tests eines, das nur mitschreibt.

Türschlösser und die Alarmanlage gehen nicht an Google: Ein Satz, den ein
Lautsprecher im Wohnzimmer von irgendwem hört, darf keine Haustür öffnen.
"""

from __future__ import annotations

import hashlib
import secrets
from typing import Any, Protocol

# Was Google nie zu sehen bekommt (siehe oben).
NIE_ZU_GOOGLE = frozenset({"lock", "alarm"})

# Szenen des Hubs tragen bei Google einen Vorsatz: Ihre Kennungen sind
# frei gewählt («kino») und dürfen mit keiner Gerätekennung kollidieren.
SZENE_VORSATZ = "szene:"

# Googles Umleitungsadressen für die Kontoverknüpfung. Nur dorthin geht
# ein Anmeldecode - eine frei wählbare Adresse wäre eine offene Tür für
# jeden, der einem Bewohner einen Link schickt.
UMLEITUNGEN = (
    "https://oauth-redirect.googleusercontent.com/r/",
    "https://oauth-redirect-sandbox.googleusercontent.com/r/",
)

P = "action.devices."


class Haus(Protocol):
    """Was die Google-Schicht vom Haus braucht - und sonst nichts.

    Wer das Haus anders steuert (oder im Test gar nicht), schreibt diese
    vier Funktionen und lässt den Rest dieser Datei, wie er ist.
    """

    def geraete(self) -> list[dict[str, Any]]:
        """Die Geräte als ``as_dict()``-Formen, schon nach Rechten gefiltert."""

    def szenen(self) -> list[dict[str, Any]]:
        """Die Szenen: mindestens ``id``, ``name``, ``room``."""

    async def befehl(self, entity_id: str, command: str, data: dict[str, Any]) -> dict[str, Any]:
        """Ein Gerät bedienen; gibt seinen Zustand danach zurück."""

    async def szene(self, scene_id: str) -> None:
        """Eine Szene auslösen."""


class Abgelehnt(Exception):
    """Ein Befehl, den das Haus nicht ausführt - mit Googles Fehlercode."""

    def __init__(self, code: str, grund: str = "") -> None:
        super().__init__(grund or code)
        self.code = code


# ── Kontoverknüpfung ────────────────────────────────────────────────────


def umleitung_erlaubt(adresse: str, projekt: str) -> bool:
    """Gehört die Umleitungsadresse zu unserem Google-Projekt? (rein, testbar)"""
    if not projekt:
        return False
    return any(adresse == vorsatz + projekt for vorsatz in UMLEITUNGEN)


def fingerabdruck(token: str) -> str:
    """Wie ein Token in der Datei liegt (rein, testbar).

    Nicht im Klartext: Wer die Datei liest, soll damit nicht das Haus
    schalten können. Ein Hash ohne Salz reicht, weil die Tokens selbst
    256 zufällige Bits sind - da gibt es nichts zu erraten.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def neues_token() -> str:
    return secrets.token_urlsafe(32)


def neuer_kopplungscode() -> str:
    """Acht Ziffern zum Abtippen - kurzlebig und nur einmal gültig."""
    return f"{secrets.randbelow(10**8):08d}"


def gleich(a: str, b: str) -> bool:
    """Vergleich ohne Zeitverrat - für Client-Secret und Codes."""
    return secrets.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


# ── SYNC: was es gibt ───────────────────────────────────────────────────


def _raum(entity: dict[str, Any]) -> str | None:
    raeume = entity.get("rooms") or ([entity["room"]] if entity.get("room") else [])
    return str(raeume[0]) if raeume else None


def temperatur(state: dict[str, Any]) -> float | None:
    """Die Temperatur eines Fühlers - None, wenn er keine misst (rein, testbar).

    Zwei Formen kommen im Haus vor: Ein Fühler, dessen Zustand *die* Zahl
    ist (mit Einheit oder Geräteklasse daneben), und einer, der sie unter
    ``temperature`` führt. Am ersten Probelauf fehlte der Fühler bei
    Google, weil nur die zweite Form bedacht war.
    """
    wert = state.get("temperature")
    if not isinstance(wert, int | float) and (
        state.get("unit") == "°C" or state.get("device_class") == "temperature"
    ):
        wert = state.get("state")
    if isinstance(wert, bool) or not isinstance(wert, int | float):
        return None
    return round(float(wert), 1)


def geraet_fuer_google(entity: dict[str, Any]) -> dict[str, Any] | None:
    """Ein Gerät in Googles Form - None, wenn Google es nicht bekommt (rein, testbar).

    Nur was sich in Googles Schema ehrlich abbilden lässt: Licht, Schalter,
    Store, Temperaturfühler. Ein Sauger oder ein Grill als «Schalter» wäre
    eine Lüge, die sich beim ersten «Hey Google, schalte alles aus» rächt.
    """
    kind = str(entity.get("kind") or "")
    if kind in NIE_ZU_GOOGLE or entity.get("combined_into"):
        return None
    befehle = set(entity.get("commands") or [])
    state = entity.get("state") or {}
    traits: list[str] = []
    attribute: dict[str, Any] = {}
    if kind == "light" and {"turn_on", "turn_off"} <= befehle:
        typ = "LIGHT"
        traits.append(P + "traits.OnOff")
        if "set_brightness" in befehle:
            traits.append(P + "traits.Brightness")
        if "set_color" in befehle:
            traits.append(P + "traits.ColorSetting")
            attribute["colorModel"] = "rgb"
    elif kind == "switch" and {"turn_on", "turn_off"} <= befehle:
        # Was an der Steckdose hängt, weiss der Hub seit Punkt 757 - eine
        # Steckdose mit Lampe daran soll bei «Licht aus» mitgehen.
        typ = "LIGHT" if entity.get("device_art") == "light" else "OUTLET"
        traits.append(P + "traits.OnOff")
    elif kind == "cover" and ({"open", "close"} <= befehle or "set_position" in befehle):
        typ = "BLINDS"
        traits.append(P + "traits.OpenClose")
        if "set_position" not in befehle:
            attribute["discreteOnlyOpenClose"] = True
    elif kind == "sensor" and temperatur(state) is not None:
        typ = "SENSOR"
        traits.append(P + "traits.TemperatureControl")
        attribute.update(
            queryOnlyTemperatureControl=True,
            temperatureUnitForUX="C",
            temperatureRange={"minThresholdCelsius": -50, "maxThresholdCelsius": 100},
        )
    else:
        return None
    geraet: dict[str, Any] = {
        "id": str(entity["id"]),
        "type": P + "types." + typ,
        "traits": traits,
        "name": {"name": str(entity.get("name") or entity["id"])},
        # Der Hub meldet Google keine Änderungen von sich aus - Google
        # fragt nach (QUERY), wenn es den Zustand braucht.
        "willReportState": False,
        "deviceInfo": {"manufacturer": "HomePilot", "model": kind},
    }
    if attribute:
        geraet["attributes"] = attribute
    raum = _raum(entity)
    if raum:
        geraet["roomHint"] = raum
    return geraet


def szene_fuer_google(scene: dict[str, Any]) -> dict[str, Any]:
    """Eine Szene des Hubs als Google-Szene (rein, testbar).

    Nicht umkehrbar gemeldet: «Deaktiviere Homeoffice» hat im Hub keine
    feste Bedeutung, und ein Lautsprecher, der es trotzdem anbietet,
    verspricht etwas, das dann nichts tut.
    """
    geraet: dict[str, Any] = {
        "id": SZENE_VORSATZ + str(scene["id"]),
        "type": P + "types.SCENE",
        "traits": [P + "traits.Scene"],
        "name": {"name": str(scene.get("name") or scene["id"])},
        "willReportState": False,
        "attributes": {"sceneReversible": False},
        "deviceInfo": {"manufacturer": "HomePilot", "model": "scene"},
    }
    if scene.get("room"):
        geraet["roomHint"] = str(scene["room"])
    return geraet


def sync_geraete(haus: Haus) -> list[dict[str, Any]]:
    """Alles, was Google sehen soll, in fester Reihenfolge (rein, testbar)."""
    geraete = [
        geraet
        for entity in sorted(haus.geraete(), key=lambda e: str(e.get("id")))
        if (geraet := geraet_fuer_google(entity)) is not None
    ]
    geraete += [
        szene_fuer_google(scene) for scene in sorted(haus.szenen(), key=lambda s: str(s.get("id")))
    ]
    return geraete


# ── QUERY: wie es steht ─────────────────────────────────────────────────


def _rgb(wert: Any) -> int | None:
    text = str(wert or "").lstrip("#")
    if len(text) != 6:
        return None
    try:
        return int(text, 16)
    except ValueError:
        return None


def zustand_fuer_google(entity: dict[str, Any]) -> dict[str, Any]:
    """Der Zustand eines Geräts in Googles Feldern (rein, testbar)."""
    if not entity.get("available", True):
        return {"online": False, "status": "OFFLINE"}
    kind = str(entity.get("kind") or "")
    state = entity.get("state") or {}
    antwort: dict[str, Any] = {"online": True, "status": "SUCCESS"}
    if kind in ("light", "switch"):
        antwort["on"] = state.get("state") == "on"
        if kind == "light" and isinstance(state.get("brightness"), int | float):
            antwort["brightness"] = int(state["brightness"])
        farbe = _rgb(state.get("color"))
        if kind == "light" and farbe is not None:
            antwort["color"] = {"spectrumRgb": farbe}
    elif kind == "cover":
        stellung = state.get("position")
        if isinstance(stellung, int | float):
            antwort["openPercent"] = int(stellung)
        else:
            antwort["openPercent"] = 0 if state.get("state") == "closed" else 100
    elif kind == "sensor" and (grad := temperatur(state)) is not None:
        antwort["temperatureAmbientCelsius"] = grad
        antwort["temperatureSetpointCelsius"] = grad
    return antwort


def query_antwort(haus: Haus, kennungen: list[str]) -> dict[str, Any]:
    """Die Zustände der gefragten Geräte (rein, testbar)."""
    nach_id = {str(entity["id"]): entity for entity in haus.geraete()}
    szenen = {SZENE_VORSATZ + str(scene["id"]) for scene in haus.szenen()}
    geraete: dict[str, Any] = {}
    for kennung in kennungen:
        entity = nach_id.get(kennung)
        if entity is not None and geraet_fuer_google(entity) is not None:
            geraete[kennung] = zustand_fuer_google(entity)
        elif kennung in szenen:
            # Eine Szene hat bei Google keinen Zustand - sie ist nur da.
            geraete[kennung] = {"online": True, "status": "SUCCESS"}
        else:
            geraete[kennung] = {"online": False, "status": "ERROR", "errorCode": "deviceNotFound"}
    return {"devices": geraete}


# ── EXECUTE: was zu tun ist ─────────────────────────────────────────────


def befehl_uebersetzen(
    entity: dict[str, Any], command: str, params: dict[str, Any]
) -> tuple[str, dict[str, Any]]:
    """Googles Befehl als Befehl des Hubs (rein, testbar). Wirft Abgelehnt."""
    befehle = set(entity.get("commands") or [])
    kurz = command.removeprefix(P + "commands.")
    # Google schickt «alles aus» an jedes Gerät im Zimmer, auch an die
    # Store: Was das Gerät nicht kann, ist «kann es nicht» und kein
    # Geräteausfall.
    if kurz == "OnOff" and {"turn_on", "turn_off"} <= befehle:
        return ("turn_on" if params.get("on") else "turn_off"), {}
    if kurz == "BrightnessAbsolute" and "set_brightness" in befehle:
        return "set_brightness", {"brightness": int(params.get("brightness", 100))}
    if kurz == "ColorAbsolute" and "set_color" in befehle:
        rgb = (params.get("color") or {}).get("spectrumRGB")
        if isinstance(rgb, int):
            return "set_color", {"color": f"#{rgb & 0xFFFFFF:06x}"}
    if kurz == "OpenClose":
        prozent = int(params.get("openPercent", 0))
        if "set_position" in befehle:
            return "set_position", {"position": max(0, min(100, prozent))}
        # Eine Store, die nur auf und zu kennt: Die Hälfte ist die Grenze.
        return ("open" if prozent >= 50 else "close"), {}
    raise Abgelehnt("functionNotSupported", f"{kurz} kann {entity.get('id')} nicht")


async def _ein_geraet(
    haus: Haus,
    kennung: str,
    ausfuehrungen: list[dict[str, Any]],
    nach_id: dict[str, dict[str, Any]],
    szenen: set[str],
) -> dict[str, Any]:
    """Alle Befehle für ein Gerät; gibt Status und Zustand zurück."""
    try:
        if kennung in szenen:
            for ausfuehrung in ausfuehrungen:
                if (ausfuehrung.get("params") or {}).get("deactivate"):
                    raise Abgelehnt("functionNotSupported", "Szenen lassen sich nicht zurücknehmen")
                await haus.szene(kennung.removeprefix(SZENE_VORSATZ))
            return {"status": "SUCCESS", "states": {"online": True}}
        entity = nach_id.get(kennung)
        if entity is None or geraet_fuer_google(entity) is None:
            raise Abgelehnt("deviceNotFound")
        if not entity.get("available", True):
            raise Abgelehnt("deviceOffline")
        for ausfuehrung in ausfuehrungen:
            befehl, daten = befehl_uebersetzen(
                entity, str(ausfuehrung.get("command") or ""), ausfuehrung.get("params") or {}
            )
            neu = await haus.befehl(kennung, befehl, daten)
            entity = {**entity, "state": neu or entity.get("state") or {}}
        zustand = zustand_fuer_google(entity)
        zustand.pop("status", None)
        return {"status": "SUCCESS", "states": zustand}
    except Abgelehnt as err:
        return {"status": "ERROR", "errorCode": err.code}
    except Exception as err:
        # Was das Haus nicht ausführt (Gerät antwortet nicht, Recht fehlt),
        # ist für Google ein harter Fehler - der Grund steht im Log.
        return {"status": "ERROR", "errorCode": "hardError", "debugString": str(err)}


async def execute_antwort(haus: Haus, befehle: list[dict[str, Any]]) -> dict[str, Any]:
    """Googles Befehle ausführen und je Gerät melden, wie es ausging.

    Geräte mit gleichem Ausgang fasst Google gern zusammen; hier bekommt
    jedes seinen eigenen Eintrag - das ist erlaubt und im Log lesbarer.
    """
    nach_id = {str(entity["id"]): entity for entity in haus.geraete()}
    szenen = {SZENE_VORSATZ + str(scene["id"]) for scene in haus.szenen()}
    ergebnisse: list[dict[str, Any]] = []
    for gruppe in befehle:
        for geraet in gruppe.get("devices") or []:
            kennung = str(geraet.get("id") or "")
            ausgang = await _ein_geraet(
                haus, kennung, gruppe.get("execution") or [], nach_id, szenen
            )
            ergebnisse.append({"ids": [kennung], **ausgang})
    return {"commands": ergebnisse}


async def erfuellen(anfrage: dict[str, Any], haus: Haus, agent: str) -> tuple[str, dict[str, Any]]:
    """Eine Anfrage von Google beantworten: (Absicht, Antwort).

    ``DISCONNECT`` beantwortet diese Funktion mit einer leeren Antwort -
    die Verknüpfung selbst löst der Aufrufer, der die Tokens kennt.
    """
    kennung = str(anfrage.get("requestId") or "")
    eingaben = anfrage.get("inputs") or [{}]
    eingabe = eingaben[0] if isinstance(eingaben[0], dict) else {}
    absicht = str(eingabe.get("intent") or "").removeprefix(P)
    nutzlast = eingabe.get("payload") or {}
    if absicht == "SYNC":
        return absicht, {
            "requestId": kennung,
            "payload": {"agentUserId": agent, "devices": sync_geraete(haus)},
        }
    if absicht == "QUERY":
        gefragt = [str(g.get("id") or "") for g in nutzlast.get("devices") or []]
        return absicht, {"requestId": kennung, "payload": query_antwort(haus, gefragt)}
    if absicht == "EXECUTE":
        ergebnis = await execute_antwort(haus, nutzlast.get("commands") or [])
        return absicht, {"requestId": kennung, "payload": ergebnis}
    if absicht == "DISCONNECT":
        return absicht, {}
    return absicht or "?", {
        "requestId": kennung,
        "payload": {"errorCode": "notSupported"},
    }
