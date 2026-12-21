"""Philips Hue Play HDMI Sync Box über ihre lokale API - eine oder mehrere.

Konfiguration (alles optional; ohne Angaben wartet die Integration darauf,
dass in der App eine Box gekoppelt wird):

  - integration: hue_sync
    host: 192.168.1.25                 # die erste Box, wie bisher
    access_token: "${HUE_SYNC_TOKEN}"
    name: Sync Box Wohnzimmer
    boxes:                             # weitere, wenn man sie hier will
      - { host: 192.168.1.26, access_token: "…", name: Sync Box Büro }

**Eine zweite Box koppelt man in der App** (Einstellungen → Verbindungen,
Abschnitt «Hue Sync Box», Punkt 751): Adresse eintragen, «Koppeln», den
Knopf an der Box etwa drei Sekunden halten, bis sie grün blinkt. Der Hub
holt sich den Zugang selbst und legt ihn in ``hue-sync-token.json`` neben
die Datendatei - kein ``curl``, keine config.yaml, kein Neustart.

Warum nicht einfach ein zweiter ``- integration: hue_sync``-Eintrag: Der
Hub führt je Integration **eine** Instanz (``IntegrationManager``, nach
Namen). Ein zweiter Eintrag legte zwar eine zweite Kachel an, aber jeder
Befehl - auch der an die erste Kachel - ging an die Box des letzten
Eintrags. Genau so wäre die Box im Büro angebunden worden: Im Wohnzimmer
auf «Sync an» tippen, und im Büro geht das Licht los. Darum führt jetzt
eine Instanz alle Boxen und fragt bei jedem Befehl, **welche** gemeint ist.

Was eine Kachel kann:

- ``turn_on`` / ``turn_off`` / ``toggle``: das Lichtspiel an oder aus. Aus
  heisst Durchleitung - der Fernseher läuft weiter.
- ``standby`` (Punkt 797): die Box selbst in den Ruhezustand (``powersave``),
  wie der Ein/Aus-Knopf der Hue-App. Das Ende einer Szene nimmt diesen Weg,
  denn ein Beamer im Standby braucht keine Box mehr, die sein Bild
  durchreicht und dabei leuchtet.
- ``select_input`` (``input``: ``input1`` … ``input4``): der HDMI-Eingang.
- ``set_mode`` (``mode``: ``video``, ``music``, ``game``).
- ``set_brightness`` (``brightness``: 0 … 100).
- ``set_intensity`` (``intensity``: ``subtle``, ``moderate``, ``high``,
  ``intense``) - für den Modus, der gerade gilt.

**An einer echten Box ist nichts davon geprüft**, nur gegen eine Attrappe,
die sich an die veröffentlichte Schnittstelle hält (``/api/v1``). Der Teil
«an/aus» läuft im Haus seit Langem; Eingang, Modus, Helligkeit, Stärke und
das Koppeln sind neu.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import aiohttp

from ..core import tokenstore
from ..core.entity import Entity, EntityKind
from ..core.errors import HomePilotError
from ..core.integration import Integration

EINGAENGE = ("input1", "input2", "input3", "input4")
MODI = ("video", "music", "game")
STAERKEN = ("subtle", "moderate", "high", "intense")
BEFEHLE = [
    "turn_on", "turn_off", "toggle",
    # Die Box selbst in den Ruhezustand (Punkt 797), nicht nur das Lichtspiel.
    "standby",
    "select_input", "set_mode", "set_brightness", "set_intensity",
    "set_auto_off",
    # Die Hue Bridge führt nur ein Lichtspiel aufs Mal: das der anderen
    # Box beenden und hier starten.
    "take_over",
]
#: Was geschieht, wenn kein Bild mehr kommt - je Box wählbar.
AUTO_AUS = ("nichts", "beenden", "licht")
#: So viele Abfragen hintereinander muss das Bild fehlen. Ein Wechsel des
#: Eingangs oder der Auflösung lässt es kurz verschwinden; das ist kein
#: Feierabend.
LEER_RUNDEN = 2
#: So oft sieht der Hub nach, ob die Bridge nach dem Beenden des anderen
#: Lichtspiels frei ist, bevor er hier startet.
UEBERNAHME_RUNDEN = 6
#: Die Box rechnet die Helligkeit von 0 bis 200.
HELL_VOLL = 200
#: So lange wartet das Koppeln darauf, dass jemand den Knopf hält.
KOPPEL_FRIST = 30.0
KOPPEL_TAKT = 1.5


def object_id(host: str) -> str:
    """Die Kennung der Kachel aus der Adresse (rein, testbar) - wie bisher,
    damit die erste Box ihre Kachel, ihr Zimmer und ihre Abläufe behält."""
    return str(host).strip().replace(".", "_").replace(":", "_")


def parse_state(payload: dict[str, Any]) -> dict[str, Any]:
    """Übersetzt die Antwort von GET /api/v1 in Entitäts-Attribute (rein, testbar)."""
    execution = payload.get("execution") or {}
    hdmi = payload.get("hdmi") or {}
    source = execution.get("hdmiSource") or ""
    source_name = (hdmi.get(source) or {}).get("name") if source else None
    modus = execution.get("mode")
    # Die Stärke gehört zum Modus; zwischen zwei Abenden (Durchleitung,
    # Ruhe) gilt die des Modus, der zuletzt lief.
    wirksam = modus if modus in MODI else execution.get("lastSyncMode")
    staerke = (execution.get(wirksam) or {}).get("intensity") if wirksam in MODI else None
    roh = execution.get("brightness")
    eingaenge = []
    for schluessel in EINGAENGE:
        eintrag = hdmi.get(schluessel)
        if not isinstance(eintrag, dict):
            continue
        eingaenge.append({
            "key": schluessel,
            "name": str(eintrag.get("name") or f"HDMI {schluessel[-1]}"),
            # «plugged»: ein Gerät steckt; «linked»: es liefert auch ein Bild.
            "connected": eintrag.get("status") in ("plugged", "linked"),
        })
    hue = payload.get("hue") or {}
    roh_gruppen = hue.get("groups")
    gruppen: dict[str, Any] = roh_gruppen if isinstance(roh_gruppen, dict) else {}
    # Das Ziel steht als «groups/3» oder als blosse Kennung da.
    ziel = str(execution.get("hueTarget") or hue.get("groupId") or "").rsplit("/", 1)[-1]
    bereich = (gruppen.get(ziel) or {}).get("name") if ziel else None
    def verbunden(eintrag: Any) -> bool | None:
        # «linked»: Es fliesst ein Bild. «plugged»/«unplugged»: keines.
        # Alles andere (oder gar keine Angabe) heisst: nicht zu sagen.
        status = eintrag.get("status") if isinstance(eintrag, dict) else None
        if status == "linked":
            return True
        return False if status in ("plugged", "unplugged") else None

    return {
        "state": "on" if execution.get("syncActive") else "off",
        # Kommt am gewählten Eingang ein Bild, und nimmt der Bildschirm
        # (Fernseher, Beamer) eines ab? Daran erkennt der Hub Feierabend.
        "signal": verbunden(hdmi.get(source)) if source else None,
        "display": verbunden(hdmi.get("output")),
        # Wie die Box zur Hue Bridge steht, und in welchem
        # Entertainment-Bereich sie spielt. Beides braucht es, damit ein
        # Lichtspiel überhaupt anläuft - und beides sah man bisher nicht.
        "bridge": hue.get("connectionState") or None,
        # An welcher Bridge sie hängt - zwei Boxen stören sich nur an
        # derselben.
        "bridge_id": hue.get("bridgeUniqueId") or None,
        "area": bereich or None,
        "areas": len(gruppen),
        "mode": modus,
        "sync_mode": wirksam if wirksam in MODI else None,
        # `input` bleibt der Name (so stand er schon in Abläufen und Kacheln);
        # `input_key` ist, was `select_input` entgegennimmt.
        "input": source_name or source or None,
        "input_key": source or None,
        "inputs": eingaenge,
        "brightness": round(roh / HELL_VOLL * 100) if isinstance(roh, (int, float)) else None,
        "brightness_raw": roh,
        "intensity": staerke if staerke in STAERKEN else None,
    }


def befehl_koerper(command: str, data: dict[str, Any], zustand: dict[str, Any]) -> dict[str, Any]:
    """Was ein Befehl an ``PUT /api/v1/execution`` schickt (rein, testbar).

    Unsinnige Werte werden hier abgewiesen, mit einem Satz, der sagt, was
    ginge - die Box selbst antwortet auf einen falschen Eingang nur mit 400.
    """
    def eingang_lesen() -> str:
        eingang = str(data.get("input") or "").strip().lower()
        if eingang not in EINGAENGE:
            raise HomePilotError("Die Box hat vier Eingänge: input1 bis input4.")
        return eingang

    def modus_lesen() -> str:
        modus = str(data.get("mode") or "").strip().lower()
        if modus not in MODI:
            raise HomePilotError("Die Modi der Box sind video, music und game.")
        return modus

    if command == "toggle":
        command = "turn_off" if zustand.get("state") == "on" else "turn_on"
    if command == "turn_off":
        return {"syncActive": False}
    if command == "standby":
        return {"mode": "powersave"}
    if command == "turn_on":
        # «Ein» nimmt Eingang und Modus gleich mit, in einer einzigen
        # Anfrage: Eine Szene «Kino» hat je Gerät genau eine Aktion, und
        # «starten, auf den Apple TV, im Videomodus» sind sonst drei. Ohne
        # Zusatz bleibt es beim blossen Start - wie die Kachel ihn schickt.
        koerper: dict[str, Any] = {"syncActive": True}
        if zustand.get("mode") == "powersave" and not data.get("mode"):
            # Aus dem Ruhezustand weckt ein blosses «syncActive» die Box
            # nicht verlässlich: Der Modus gehört ausdrücklich dazu - der
            # zuletzt gespielte, sonst Video.
            gemerkt = zustand.get("sync_mode")
            koerper["mode"] = gemerkt if gemerkt in MODI else "video"
        if data.get("input"):
            koerper["hdmiSource"] = eingang_lesen()
        if data.get("mode"):
            koerper["mode"] = modus_lesen()
        return koerper
    if command == "select_input":
        return {"hdmiSource": eingang_lesen()}
    if command == "set_mode":
        return {"mode": modus_lesen()}
    if command == "set_brightness":
        try:
            wert = float(data.get("brightness"))  # type: ignore[arg-type]
        except (TypeError, ValueError) as err:
            raise HomePilotError("Die Helligkeit ist eine Zahl von 0 bis 100.") from err
        return {"brightness": round(max(0.0, min(100.0, wert)) / 100 * HELL_VOLL)}
    if command == "set_intensity":
        staerke = str(data.get("intensity") or "").strip().lower()
        if staerke not in STAERKEN:
            raise HomePilotError("Die Stärken der Box sind subtle, moderate, high und intense.")
        # Die Stärke hängt am Modus. Läuft gerade keiner, gilt der letzte -
        # sonst stellte man sie ins Leere.
        gemerkt = zustand.get("sync_mode")
        ziel = str(gemerkt) if gemerkt in MODI else "video"
        return {ziel: {"intensity": staerke}}
    raise HomePilotError(f"Diesen Befehl kennt die Sync Box nicht: {command}")


def ohne_bild(zustand: dict[str, Any]) -> str | None:
    """Warum gerade kein Bild läuft - oder None, wenn eines läuft (rein, testbar).

    Gemeldet aus dem Haus: «Wenn ich die PlayStation in Standby mache oder
    den Beamer, schalten sich die Hue-Lichter nicht aus.» Die Box sieht
    beides: Der Eingang liefert nichts mehr, oder der Bildschirm nimmt
    nichts mehr ab. «Nicht zu sagen» (None) zählt nicht als Feierabend -
    lieber einmal zu wenig ausschalten als mitten im Film.
    """
    if zustand.get("display") is False:
        return "der Bildschirm ist aus"
    if zustand.get("signal") is False:
        return "am Eingang kommt kein Bild mehr"
    return None


def auto_aus_lesen(roh: Any) -> str:
    """Die Wahl «wenn kein Bild mehr kommt» - im Zweifel nur beenden (rein, testbar).

    ``beenden`` ist die Vorgabe: Ein Lichtspiel ohne Bild nützt niemandem.
    Die Lampen auszuschalten ist eine eigene Entscheidung - im Wohnzimmer
    stünde sonst jemand im Dunkeln, sobald der Fernseher ausgeht.
    """
    wahl = str(roh or "").strip().lower()
    return wahl if wahl in AUTO_AUS else "beenden"


def ersatz_koerper(gesendet: dict[str, Any], zustand: dict[str, Any]) -> list[dict[str, Any]]:
    """Was nach einer Absage (400) noch zu versuchen ist (rein, testbar).

    Die Schnittstelle der Box kennt für dasselbe mehrere Schreibweisen,
    und welche eine Box in welchem Zustand annimmt, liess sich nur an
    einer echten herausfinden - die erste im Büro wies einen Befehl mit
    «400 Bad Request» ab. Darum gibt der Hub nicht beim ersten Nein auf:

    - Mehrere Werte in einer Anfrage → jeder für sich. Ein Modus startet
      das Lichtspiel von selbst; ``syncActive`` fällt dann weg.
    - Blosses Starten → der zuletzt benutzte Modus, ausdrücklich.
    - Die Stärke im Unterobjekt des Modus → als eigener Wert.
    """
    if len(gesendet) > 1:
        reihe: list[dict[str, Any]] = []
        for schluessel in ("hdmiSource", "mode", "brightness"):
            if schluessel in gesendet:
                reihe.append({schluessel: gesendet[schluessel]})
        if "mode" not in gesendet and "syncActive" in gesendet:
            reihe.append({"syncActive": gesendet["syncActive"]})
        return reihe
    if gesendet == {"syncActive": True}:
        gemerkt = zustand.get("sync_mode")
        return [{"mode": gemerkt if gemerkt in MODI else "video"}]
    for modus in MODI:
        wahl = gesendet.get(modus)
        if isinstance(wahl, dict) and wahl.get("intensity"):
            return [{"intensity": wahl["intensity"]}]
    return []


def belegt_von(kennung: str, boxen: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Welche anderen Boxen die Hue Bridge gerade besetzt halten (rein, testbar).

    Gemeldet aus dem Haus: «Die Hue Bridge ist belegt - auf ihr läuft
    schon ein Lichtspiel (etwa das der anderen Sync Box).» Der Hub führt
    beide Boxen; er muss nicht raten, er kann nachsehen. `boxen`: je Box
    ``{"id", "name", "state"}`` mit dem Zustand, wie er in der Registry
    steht. Eine Box an einer anderen Bridge zählt nicht - weiss man von
    einer der beiden die Bridge nicht, gilt sie als dieselbe.
    """
    eigene = next((b for b in boxen if b.get("id") == kennung), None)
    eigene_bridge = ((eigene or {}).get("state") or {}).get("bridge_id")
    raus = []
    for box in boxen:
        zustand = box.get("state") or {}
        if box.get("id") == kennung or zustand.get("state") != "on":
            continue
        bridge = zustand.get("bridge_id")
        if eigene_bridge and bridge and bridge != eigene_bridge:
            continue
        raus.append(box)
    return raus


def hinweis(zustand: dict[str, Any]) -> str:
    """Woran es liegen dürfte, wenn die Box nicht will (rein, testbar).

    Ein Lichtspiel braucht die Hue Bridge und einen Entertainment-Bereich.
    Beides richtet man in der Hue-Sync-App ein, nicht hier - und eine
    Bridge führt nur ein Lichtspiel aufs Mal. Mit zwei Boxen an derselben
    Bridge ist das der naheliegende Grund.
    """
    bridge = str(zustand.get("bridge") or "")
    if bridge == "busy":
        halter = zustand.get("busy_by")
        if isinstance(halter, list) and halter:
            namen = " und ".join(f"«{name}»" for name in halter)
            return (
                f"Die Hue Bridge ist belegt: {namen} spielt gerade, und eine Bridge führt nur eines "
                "aufs Mal. Im Blatt dieser Box steht «Dort beenden, hier spielen»."
            )
        if isinstance(halter, list):
            # Der Hub hat nachgesehen: Keine seiner Boxen ist es. Im Haus
            # war es die Box im Wohnzimmer, die nie gekoppelt worden war -
            # darum steht sie als erster Verdacht da, nicht die Hue-App.
            return (
                "Die Hue Bridge ist belegt, aber keine der Sync Boxen im Hub spielt gerade - eine "
                "Bridge führt nur eines aufs Mal. Dann hält etwas anderes sie besetzt: am ehesten eine "
                "zweite Sync Box, die hier noch nicht gekoppelt ist (Einstellungen → Verbindungen → "
                "«Hue Sync Box» - danach kann der Hub sie nennen und dort beenden), sonst ein "
                "Entertainment-Bereich in der Hue-App, ein Fernseher oder Hue Sync am Computer."
            )
        return (
            "Die Hue Bridge ist belegt - auf ihr läuft schon ein Lichtspiel (etwa das der anderen "
            "Sync Box). Eine Bridge führt nur eines aufs Mal: das andere zuerst ausschalten."
        )
    if bridge == "invalidgroup" or (bridge in ("connected", "streaming") and zustand.get("areas") == 0):
        return "Für diese Box ist kein Entertainment-Bereich gewählt - das geht in der Hue-Sync-App."
    if bridge and bridge not in ("connected", "streaming"):
        return (
            f"Die Box ist nicht mit der Hue Bridge verbunden (sie meldet «{bridge}») - "
            "in der Hue-Sync-App verbinden."
        )
    return ""


def absage_satz(status: int, antwort: Any, gesendet: dict[str, Any], zustand: dict[str, Any]) -> str:
    """Der Satz für eine Absage der Box (rein, testbar).

    Vorher stand dort nur «400, Bad Request» samt Adresse. Was die Box
    selbst dazu sagt (eine Nummer und ein Wort) und was ihr geschickt
    wurde, stand nirgends - und genau das braucht man, um es zu beheben.
    """
    eigene = ""
    if isinstance(antwort, dict) and (antwort.get("message") or antwort.get("code") is not None):
        eigene = " ".join(str(teil) for teil in (antwort.get("code"), antwort.get("message")) if teil not in (None, ""))
    elif isinstance(antwort, str) and antwort.strip():
        eigene = antwort.strip()[:120]
    satz = f"Die Sync Box hat den Befehl abgelehnt ({status}{': ' + eigene if eigene else ''})."
    rat = hinweis(zustand)
    if rat:
        satz += f" {rat}"
    return f"{satz} Gesendet: {json.dumps(gesendet, ensure_ascii=False)}"


def boxen_lesen(config: dict[str, Any], gespeichert: Any) -> list[dict[str, str]]:
    """Alle Boxen aus config.yaml und Token-Datei, jede einmal (rein, testbar).

    Die config.yaml gewinnt: Wer dort einen Zugang eingetragen hat, will
    den - auch wenn in der App später dieselbe Adresse gekoppelt wurde.
    ``quelle`` sagt der App, welche sie wieder entfernen kann (nur «app»).
    """
    boxen: list[dict[str, str]] = []
    gesehen: set[str] = set()

    def dazu(eintrag: Any, quelle: str) -> None:
        if not isinstance(eintrag, dict):
            return
        host = str(eintrag.get("host") or "").strip()
        token = str(eintrag.get("access_token") or eintrag.get("token") or "").strip()
        if not host or not token or host in gesehen:
            return
        gesehen.add(host)
        boxen.append({
            "host": host,
            "token": token,
            "name": str(eintrag.get("name") or "").strip() or "Hue Sync Box",
            "quelle": quelle,
        })

    dazu(config, "config")
    weitere = config.get("boxes")
    for eintrag in weitere if isinstance(weitere, list) else []:
        dazu(eintrag, "config")
    gekoppelt = gespeichert.get("boxen") if isinstance(gespeichert, dict) else None
    for eintrag in gekoppelt if isinstance(gekoppelt, list) else []:
        dazu(eintrag, "app")
    return boxen


def alle_eintraege(eigener: dict[str, Any], alle: Any) -> list[dict[str, Any]]:
    """Alle ``hue_sync``-Einträge der config.yaml, in ihrer Reihenfolge (rein, testbar).

    Der eigene steht immer dabei - auch wenn er gar nicht aus der Datei
    kommt, wie in einem Test, der die Integration direkt anlegt.
    """
    aus_datei = [
        eintrag
        for eintrag in (alle if isinstance(alle, list) else [])
        if isinstance(eintrag, dict) and eintrag.get("integration") == "hue_sync"
    ]
    if any(eintrag is eigener or eintrag == eigener for eintrag in aus_datei):
        return aus_datei
    return [eigener, *aus_datei]


def eintraege_zusammen(eintraege: list[dict[str, Any]]) -> dict[str, Any]:
    """Mehrere Einträge als einer, in der Reihenfolge der Datei (rein, testbar).

    Jeder Eintrag darf seine Box in der Einzelform tragen (``host`` und
    ``access_token``) und weitere unter ``boxes``.
    """
    boxen: list[Any] = []
    for eintrag in eintraege:
        boxen.append(eintrag)
        weitere = eintrag.get("boxes")
        boxen.extend(weitere if isinstance(weitere, list) else [])
    return {"boxes": boxen}


def koppel_antwort(status: int, payload: Any) -> str | None:
    """Der Zugang aus der Antwort auf die Registrierung - oder None (rein, testbar).

    Solange niemand den Knopf hält, antwortet die Box mit 400 («Invalid
    State»). Das ist kein Fehler, sondern «noch nicht» - darum None und
    kein Wurf.
    """
    if status == 200 and isinstance(payload, dict) and payload.get("accessToken"):
        return str(payload["accessToken"])
    return None


class HueSyncIntegration(Integration):

    #: Die Pause zwischen zwei Blicken auf die Bridge, während das andere
    #: Lichtspiel endet - im Test null.
    _uebernahme_pause = 1.0
    name = "hue_sync"

    async def setup(self) -> None:
        self._interval = self.scan_interval()
        data_file = getattr(self.hub.config, "data_file", None)
        self._token_datei: Path = tokenstore.token_file(data_file, self.config, "hue-sync")
        #: Kachel → {host, base, session, quelle, name}
        self._boxen: dict[str, dict[str, Any]] = {}
        # Steht «- integration: hue_sync» zweimal in der config.yaml - je
        # Box ein Eintrag, wie man es von selbst schreiben würde -, legt
        # der Hub zwei Instanzen an und behält nur die letzte. Die Kachel
        # der ersten Box hätte dann niemanden mehr, der sie schaltet
        # («Diese Sync Box kennt der Hub nicht mehr»). Darum liest jede
        # Instanz die Boxen **aller** Einträge, und wer schon lief, gibt
        # ab: Am Ende führt eine einzige Instanz alle Boxen, egal wie
        # die Datei geschrieben ist.
        vorgaenger = self.hub.integrations.get(self.name)
        if vorgaenger is not None and vorgaenger is not self:
            await vorgaenger.teardown()
        eintraege = alle_eintraege(self.config, getattr(self.hub.config, "integrations", None))
        for box in boxen_lesen(eintraege_zusammen(eintraege), tokenstore.load(self._token_datei)):
            await self._box_anlegen(box)
        await asyncio.gather(*(self._refresh(kennung) for kennung in self._boxen))
        self.start_task(self._poll_loop())

    async def _box_anlegen(self, box: dict[str, str]) -> str:
        kennung = self.entity_id(object_id(box["host"]))
        # Selbstsigniertes Zertifikat, wie bei der Hue Bridge.
        session = self.http_session(
            connector=aiohttp.TCPConnector(ssl=False),
            headers={"Authorization": f"Bearer {box['token']}"},
            timeout=aiohttp.ClientTimeout(total=15),
        )
        self._boxen[kennung] = {
            "host": box["host"],
            "base": f"https://{box['host']}/api/v1",
            "session": session,
            "quelle": box["quelle"],
            "name": box["name"],
        }
        if self.hub.registry.get(kennung) is None:
            await self.add_entity(
                object_id(box["host"]),
                EntityKind.SWITCH,
                box["name"],
                state={"state": "off", "inputs": []},
                commands=list(BEFEHLE),
                available=False,
            )
        return kennung

    async def _poll_loop(self) -> None:
        while True:
            await asyncio.sleep(self._interval)
            await asyncio.gather(*(self._refresh(kennung) for kennung in list(self._boxen)))

    async def _refresh(self, kennung: str) -> None:
        box = self._boxen.get(kennung)
        if box is None:
            return
        try:
            async with box["session"].get(box["base"]) as response:
                response.raise_for_status()
                payload = await response.json(content_type=None)
        except Exception as err:
            self.log.warning("Sync Box %s nicht erreichbar: %s", box["host"], err)
            await self.hub.registry.update_state(kennung, {}, available=False)
            return
        zustand = parse_state(payload)
        zustand["auto_off"] = self._auto_aus(kennung)
        # Wer die Bridge besetzt hält, wenn sie belegt ist - die App zeigt
        # es im Blatt, bevor jemand auf «Starten» drückt und eine Absage
        # bekommt.
        zustand["busy_by"] = (
            [str(b["name"]) for b in self._halter(kennung, zustand)] if zustand.get("bridge") == "busy" else []
        )
        await self.hub.registry.update_state(kennung, zustand, available=True)
        await self._feierabend(kennung, box, zustand)

    # ── Zwei Boxen, eine Bridge ────────────────────────────────────────

    def _halter(self, kennung: str, eigener: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """Die anderen Boxen des Hubs, deren Lichtspiel die Bridge besetzt."""
        boxen = []
        for andere in self._boxen:
            kachel = self.hub.registry.get(andere)
            zustand = eigener if (andere == kennung and eigener is not None) else (kachel.state if kachel else {})
            boxen.append({"id": andere, "name": kachel.name if kachel else andere, "state": zustand})
        return belegt_von(kennung, boxen)

    async def _andere_beenden(self, kennung: str, nur_ohne_bild: bool) -> bool:
        """Das Lichtspiel der anderen Boxen beenden, damit die Bridge frei wird.

        ``nur_ohne_bild``: nur, wenn keine von ihnen gerade ein Bild
        bekommt - ein Lichtspiel, das seit dem Nachmittag leer weiterläuft,
        darf einem neuen weichen, ohne dass jemand gefragt wird. Läuft
        dort ein Film, entscheidet das ein Mensch («Dort beenden, hier
        spielen»). False: Es gab nichts zu beenden, oder es war nicht zu
        verantworten.
        """
        halter = self._halter(kennung)
        if not halter:
            return False
        if nur_ohne_bild and any(ohne_bild(box["state"]) is None for box in halter):
            return False
        for eintrag in halter:
            box = self._boxen.get(eintrag["id"])
            if box is None:
                continue
            status, _ = await self._senden(box, {"syncActive": False})
            if status < 400:
                self.log.info("Sync Box %s: Lichtspiel beendet, damit %s spielen kann", box["host"], kennung)
                await self.hub.registry.update_state(eintrag["id"], {"state": "off"}, available=True)
        # Die Bridge braucht einen Augenblick, bis sie wieder frei meldet.
        for _ in range(UEBERNAHME_RUNDEN):
            await self._refresh(kennung)
            kachel = self.hub.registry.get(kennung)
            if kachel is None or kachel.state.get("bridge") != "busy":
                break
            await asyncio.sleep(self._uebernahme_pause)
        return True

    # ── Feierabend: kein Bild mehr ─────────────────────────────────────

    def _auto_aus(self, kennung: str) -> str:
        # Die Ablage hält Listen von Einträgen - je Box einer.
        for eintrag in self.hub.data.get("hue_sync_auto_aus") or []:
            if isinstance(eintrag, dict) and eintrag.get("id") == kennung:
                return auto_aus_lesen(eintrag.get("wahl"))
        return auto_aus_lesen(None)

    async def _feierabend(self, kennung: str, box: dict[str, Any], zustand: dict[str, Any]) -> None:
        """Das Lichtspiel beenden, wenn das Bild weg ist - und auf Wunsch die Lampen.

        Nur nach einem beobachteten Wechsel: Erst wenn das Lichtspiel mit
        Bild lief (``mit_bild``) und das Bild danach fehlt, greift der Hub
        ein. Eine Box, die nie «linked» meldet, löst so nie etwas aus, und
        wer das Lichtspiel startet, bevor die PlayStation an ist, wird
        nicht sofort wieder abgeschaltet.
        """
        grund = ohne_bild(zustand)
        an = zustand.get("state") == "on"
        if grund is None:
            # Mit Bild: läuft das Lichtspiel, merkt sich der Hub das. Hat es
            # jemand von Hand beendet, während das Bild weiterläuft, ist
            # das kein Feierabend - dann vergisst er es wieder.
            box["mit_bild"] = an and zustand.get("signal") is True
            box["leer"] = 0
            return
        if not box.get("mit_bild"):
            return
        box["leer"] = int(box.get("leer") or 0) + 1
        if box["leer"] < LEER_RUNDEN:
            return
        box["mit_bild"], box["leer"] = False, 0
        wahl = zustand.get("auto_off")
        if wahl == "nichts":
            return
        self.log.info("Sync Box %s: %s - das Lichtspiel endet von selbst", box["host"], grund)
        if an:
            status, _ = await self._senden(box, {"syncActive": False})
            if status < 400:
                await self.hub.registry.update_state(kennung, {"state": "off"}, available=True)
        if wahl == "licht":
            await self._lampen_aus(kennung)

    async def _lampen_aus(self, kennung: str) -> None:
        """Die Hue-Lampen im Zimmer der Box ausschalten.

        Nur Hue, und nur im selben Zimmer: Das sind die Lampen, die das
        Lichtspiel gefärbt hat. Die Schreibtischlampe an der Steckdose
        bleibt, wie sie ist.
        """
        box_kachel = self.hub.registry.get(kennung)
        zimmer = box_kachel.room if box_kachel else None
        if not zimmer:
            return
        for lampe in self.hub.registry.all():
            if lampe.integration != "hue" or lampe.kind != EntityKind.LIGHT or lampe.room != zimmer:
                continue
            if lampe.state.get("state") != "on" or "turn_off" not in lampe.commands:
                continue
            try:
                await self.hub.integrations.dispatch_command(lampe.id, "turn_off", {})
            except Exception as err:
                self.log.info("Sync Box: %s liess sich nicht ausschalten: %s", lampe.id, err)

    async def handle_command(self, entity: Entity, command: str, data: dict[str, Any]) -> None:
        box = self._boxen.get(entity.id)
        if box is None:
            raise HomePilotError("Diese Sync Box kennt der Hub nicht mehr.")
        if command == "set_auto_off":
            # Eine Einstellung des Hubs, kein Befehl an die Box.
            wahl = str(data.get("mode") or "").strip().lower()
            if wahl not in AUTO_AUS:
                raise HomePilotError("Zur Wahl stehen: nichts, beenden, licht.")
            andere = [
                eintrag
                for eintrag in self.hub.data.get("hue_sync_auto_aus") or []
                if isinstance(eintrag, dict) and eintrag.get("id") != entity.id
            ]
            self.hub.data.set("hue_sync_auto_aus", [*andere, {"id": entity.id, "wahl": wahl}])
            await self.hub.registry.update_state(entity.id, {"auto_off": wahl}, available=entity.available)
            return
        if command == "take_over":
            # Ausdrücklich verlangt: das andere Lichtspiel endet, auch
            # wenn dort ein Bild läuft. Danach ist es ein gewöhnliches «ein».
            await self._andere_beenden(entity.id, nur_ohne_bild=False)
            command = "turn_on"
            entity = self.hub.registry.get(entity.id) or entity
        body = befehl_koerper(command, data, entity.state)
        status, antwort = await self._senden(box, body)
        if status == 400 and body.get("syncActive") is True:
            # Gemeldet: «Die Hue Bridge ist belegt.» Hält sie eine Box des
            # Hubs besetzt, die selbst gar kein Bild mehr bekommt, räumt
            # der Hub sie von sich aus weg und versucht es noch einmal.
            await self._refresh(entity.id)
            frisch = getattr(self.hub.registry.get(entity.id), "state", None) or {}
            if frisch.get("bridge") == "busy" and await self._andere_beenden(entity.id, nur_ohne_bild=True):
                status, antwort = await self._senden(box, body)
        if status == 400:
            # Die Box hat verstanden, will aber nicht - so. Erst der frische
            # Zustand (er entscheidet mit, was als Nächstes taugt), dann
            # die anderen Schreibweisen der Schnittstelle.
            await self._refresh(entity.id)
            zustand = getattr(self.hub.registry.get(entity.id), "state", None) or entity.state
            self.log.warning(
                "Sync Box %s lehnt %s ab (%s %s) - Zustand: Bridge %s, Modus %s",
                box["host"], body, status, antwort, zustand.get("bridge"), zustand.get("mode"),
            )
            versuche = ersatz_koerper(body, zustand)
            for ersatz in versuche:
                status, antwort_ersatz = await self._senden(box, ersatz)
                if status >= 400:
                    self.log.warning("Sync Box %s lehnt auch %s ab (%s %s)", box["host"], ersatz, status, antwort_ersatz)
                    break
            if not versuche or status >= 400:
                await self._refresh(entity.id)
                raise HomePilotError(absage_satz(400, antwort, body, zustand))
        elif status >= 400:
            raise HomePilotError(absage_satz(status, antwort, body, entity.state))
        await self._refresh(entity.id)

    async def _senden(self, box: dict[str, Any], body: dict[str, Any]) -> tuple[int, Any]:
        """Eine Anfrage an ``/execution``: der Status und was die Box dazu sagt."""
        try:
            async with box["session"].put(f"{box['base']}/execution", json=body) as response:
                if response.status < 400:
                    return response.status, None
                try:
                    return response.status, await response.json(content_type=None)
                except Exception:
                    return response.status, (await response.text())[:200]
        except aiohttp.ClientError as err:
            raise HomePilotError(f"Die Sync Box ist nicht erreichbar: {err}") from err

    async def roh(self) -> list[dict[str, Any]]:
        """Was jede Box von sich sagt, unbearbeitet - für ``homepilot.synccheck``.

        Ohne die Zugänge anderer (``registrations``) und ohne das WLAN:
        Die Ausgabe landet in einem Chat oder einem Protokoll.
        """
        raus = []
        for box in self._boxen.values():
            eintrag: dict[str, Any] = {"host": box["host"], "name": box["name"]}
            try:
                async with box["session"].get(box["base"]) as response:
                    eintrag["status"] = response.status
                    payload = await response.json(content_type=None)
                if isinstance(payload, dict):
                    for teil in ("device", "hue", "execution", "hdmi", "behavior"):
                        eintrag[teil] = payload.get(teil)
                    geraet = eintrag.get("device")
                    if isinstance(geraet, dict):
                        eintrag["device"] = {k: v for k, v in geraet.items() if k not in ("wifi", "ssid")}
            except Exception as err:
                eintrag["fehler"] = str(err)
            raus.append(eintrag)
        return raus

    # ── Für die Verbindungen-Seite ─────────────────────────────────────

    def boxen(self) -> list[dict[str, Any]]:
        """Was die App über die Boxen wissen darf - ohne Zugang."""
        raus = []
        for kennung, box in self._boxen.items():
            entity = self.hub.registry.get(kennung)
            raus.append({
                "entity_id": kennung,
                "host": box["host"],
                "name": entity.name if entity else box["name"],
                "quelle": box["quelle"],
                "erreichbar": bool(entity and entity.available),
                # Für die Zeile unter dem Namen: Ohne Bridge und Bereich
                # läuft kein Lichtspiel an, und das sah man bisher nirgends.
                "bridge": (entity.state.get("bridge") if entity else None),
                "bereich": (entity.state.get("area") if entity else None),
                "hinweis": hinweis(entity.state) if entity and entity.available else "",
            })
        return raus

    async def koppeln(self, host: str, name: str = "") -> dict[str, Any]:
        """Eine Box koppeln: warten, bis jemand ihren Knopf hält.

        Die Box gibt einen Zugang nur heraus, während ihr Knopf gedrückt
        wurde (drei Sekunden, bis sie grün blinkt). Bis dahin antwortet sie
        mit «noch nicht» - der Hub fragt eine halbe Minute lang nach, damit
        ein Tipp in der App und ein Gang zur Box genügen.
        """
        host = host.strip()
        kennung = self.entity_id(object_id(host))
        if kennung in self._boxen:
            raise HomePilotError("Diese Sync Box ist schon eingerichtet.")
        token = await self._registrieren(host)
        if token is None:
            raise HomePilotError(
                "Die Box hat keinen Zugang herausgegeben. Den Knopf an der Box etwa drei "
                "Sekunden halten, bis die Lampe grün blinkt - dann nochmals «Koppeln»."
            )
        gespeichert = tokenstore.load(self._token_datei) or {}
        boxen = [b for b in gespeichert.get("boxen") or [] if isinstance(b, dict) and b.get("host") != host]
        eintrag = {"host": host, "token": token, "name": name.strip() or "Hue Sync Box"}
        tokenstore.save(self._token_datei, {**gespeichert, "boxen": [*boxen, eintrag]})
        await self._box_anlegen({**eintrag, "quelle": "app"})
        await self._refresh(kennung)
        return next(b for b in self.boxen() if b["entity_id"] == kennung)

    async def _registrieren(self, host: str) -> str | None:
        """Bei der Box um einen Zugang bitten, bis sie ihn gibt oder die Frist um ist."""
        frist = asyncio.get_running_loop().time() + self._koppel_frist()
        while True:
            try:
                status, payload = await self._registrierung_fragen(host)
            except (aiohttp.ClientError, TimeoutError, ValueError) as err:
                raise HomePilotError(
                    f"Unter {host} antwortet keine Sync Box ({err}). Stimmt die Adresse, "
                    "und ist die Box am Strom?"
                ) from err
            token = koppel_antwort(status, payload)
            if token is not None:
                return token
            if asyncio.get_running_loop().time() >= frist:
                return None
            await asyncio.sleep(self._koppel_takt())

    async def _registrierung_fragen(self, host: str) -> tuple[int, Any]:
        """Eine einzelne Anfrage um einen Zugang - eigene Methode, damit der
        Test sie durch eine Box aus Pappe ersetzen kann."""
        async with aiohttp.ClientSession(
            connector=aiohttp.TCPConnector(ssl=False), timeout=aiohttp.ClientTimeout(total=8)
        ) as session:
            async with session.post(
                f"https://{host}/api/v1/registrations",
                json={"appName": "homepilot", "instanceName": "hub"},
            ) as response:
                return response.status, await response.json(content_type=None)

    def _koppel_frist(self) -> float:
        return float(self.config.get("pair_timeout", KOPPEL_FRIST))

    def _koppel_takt(self) -> float:
        return float(self.config.get("pair_interval", KOPPEL_TAKT))

    async def entfernen(self, host: str) -> bool:
        """Eine in der App gekoppelte Box wieder vergessen.

        Was in der config.yaml steht, bleibt: Die Datei gehört dem, der sie
        geschrieben hat, und käme beim nächsten Start ohnehin wieder.
        """
        kennung = self.entity_id(object_id(host.strip()))
        box = self._boxen.get(kennung)
        if box is None or box["quelle"] != "app":
            return False
        del self._boxen[kennung]
        await box["session"].close()
        gespeichert = tokenstore.load(self._token_datei) or {}
        bleibt = [b for b in gespeichert.get("boxen") or [] if isinstance(b, dict) and b.get("host") != box["host"]]
        tokenstore.save(self._token_datei, {**gespeichert, "boxen": bleibt})
        await self.hub.registry.remove(kennung)
        return True


INTEGRATION = HueSyncIntegration
