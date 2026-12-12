"""Das erfundene Haus für «Musik folgt der Bewegung» (Punkt 790) - Dienst-, Routen- und Wächtertests teilen es.

Drei Zimmer mit je einer Box und einem Melder (Küche, Wohnzimmer, Flur), ein Kinderzimmer mit Box ohne Melder,
ein Fernseher, ein Radio und Spotify als Zuspieler. Die Attrappe führt ``play_on`` wirklich aus: Der Zuspieler
steht danach auf der neuen Box, die alte schweigt, die neue spielt. Die Zeit läuft über eine Uhr, die die Tests
vorstellen (``Welt.weiter``) - nie über ``sleep``.
"""

from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Any

from homepilot.core.entity import Entity, EntityKind
from homepilot.core.integration import Integration

from .test_haus3d_api import BESITZER, BEWOHNER, GAST, KIND, KIND_ZIMMER, PROBE, laufend

TEILZEIT = "t-teilzeit"
WAND = "t-wand"

NUTZER = [
    {"name": "Stefan", "role": "besitzer", "token": BESITZER},
    {"name": "Livia", "role": "bewohner", "token": BEWOHNER},
    {"name": "Karin", "role": "bewohner", "token": TEILZEIT, "rooms": ["Küche", "Wohnzimmer"]},
    {"name": "Maja", "role": "kind", "token": KIND},
    {"name": "Noah", "role": "kind", "token": KIND_ZIMMER, "rooms": ["Kinderzimmer"]},
    {"name": "Besuch", "role": "gast", "token": GAST, "features": ["licht", "raeume"]},
    {"name": "Probe", "role": "besitzer", "token": PROBE, "sandbox": True},
    {"name": "Wand", "role": "bewohner", "token": WAND, "shared": True},
]
RAEUME = {"Wohnzimmer": [], "Küche": [], "Kinderzimmer": [], "Flur": []}

KUECHE, WOHNEN, FLUR, KINDER, TV, RADIO, SPOTIFY = (
    f"probefolgen.{n}" for n in ("kueche", "wohnen", "flur", "kinder", "tv", "radio", "spotify")
)
M_KUECHE, M_WOHNEN, M_FLUR = (f"probefolgen.{n}" for n in ("m_kueche", "m_wohnen", "m_flur"))
HA = {k: "media_player." + k.replace(".", "_") for k in (KUECHE, WOHNEN, FLUR, KINDER, TV, RADIO, SPOTIFY)}
NAME = {KUECHE: "Küche Box", WOHNEN: "Wohnzimmer Box", FLUR: "Flur Box", KINDER: "Kinderzimmer Box"}
MELDER = {"Küche": M_KUECHE, "Wohnzimmer": M_WOHNEN, "Flur": M_FLUR}
ALTER = 3600.0  # Die Melder waren seit einer Stunde still.


class Attrappe(Integration):
    """Nimmt Befehle an und führt ``play_on`` aus, wie es ein Zuspieler täte."""

    name = "probefolgen"

    def __init__(self, hub: Any, portal: Any) -> None:  # noqa: D107 - keine Verbindung
        self._tasks: list = []
        self._sessions: list = []
        self.hub = hub
        self.befehle: list[tuple[str, str, dict]] = []
        #: Ein Zuspieler, der beim Umstellen eine Ausnahme wirft (Fehler eines einzelnen Auftrags).
        self.wirft: set[str] = set()
        #: Wie ``wirft``, aber mit der Ausnahme, die ein echter Zuspieler wirft (``HomePilotError`` und seine Arten).
        self.fehler: dict[str, Exception] = {}
        #: Wird gerufen, wenn ``play_on`` fertig ist - mitten im Sprung, bevor der Dienst den Auftrag umsetzt.
        self.haken: Any = None

    async def setup(self) -> None:  # pragma: no cover - nie aufgerufen
        return None

    async def handle_command(self, entity, command, data):  # type: ignore[override]
        self.befehle.append((entity.id, command, dict(data)))
        if command != "play_on":
            return
        if entity.id in self.fehler:
            raise self.fehler[entity.id]
        if entity.id in self.wirft:
            raise RuntimeError("Der Zuspieler spinnt (Zimmer Küche)")
        ziel = str(data.get("device"))
        vorher = str(entity.state.get("device") or "")
        await self.hub.registry.update_state(entity.id, {"device": ziel, "state": "playing"})
        for e in self.hub.registry.all():
            if e.kind != EntityKind.MEDIA_PLAYER or e.integration != self.name or e.id in (RADIO, SPOTIFY):
                continue
            if e.name == vorher:
                await self.hub.registry.update_state(e.id, {"state": "idle"})
            elif e.name == ziel:
                await self.hub.registry.update_state(e.id, {"state": "playing", "track": entity.name, "volume": 30})
        if self.haken is not None:
            self.haken()

    def play_on(self) -> list[tuple[str, str, dict]]:
        return [b for b in self.befehle if b[1] == "play_on"]


class Welt:
    """Der laufende Hub samt Client, Attrappe und einer vorstellbaren Uhr."""

    def __init__(self, hub: Any, client: Any, attrappe: Attrappe) -> None:
        self.hub, self.client, self.attrappe = hub, client, attrappe
        self.versatz = 0.0
        hub.haus3d.uhr = self.jetzt
        hub.haus3d.folgen.uhr = self.jetzt
        # Die Tests warten nie: ein Durchlauf ist ein Aufruf (``lauf``). Der Takt selbst schläft so lange, dass er
        # in einem Test nie von allein aufwacht; wer ihn laufen sehen will, setzt ``warte`` selbst.
        hub.haus3d.folgen.warte = self._schlafen

    @staticmethod
    async def _schlafen(_sekunden: float) -> None:
        import asyncio

        await asyncio.sleep(3600)

    def box_dazu(self, raum: str, *, traeger: bool = True) -> str:
        """Noch eine Box mit eigenem Melder und, wenn ``traeger``, einem eigenen spielenden Zuspieler."""
        kennung = f"probefolgen.box_{raum.lower()}"
        name = f"{raum} Box"
        self.aufruf(
            self.hub.registry.add,
            Entity(id=kennung, kind=EntityKind.MEDIA_PLAYER, name=name, integration="probefolgen", room=raum,
                   rooms=[raum], state={"state": "playing", "volume": 30},
                   commands=["play", "pause", "next", "previous", "set_volume"]),
        )
        MELDER[raum] = f"probefolgen.m_{raum.lower()}"
        self.aufruf(
            self.hub.registry.add,
            Entity(id=MELDER[raum], kind=EntityKind.BINARY_SENSOR, name=f"Bewegung {raum}", integration="probefolgen",
                   room=raum, rooms=[raum], state={"state": "off", "device_class": "motion"},
                   last_change=time.time() - ALTER),
        )
        if traeger:
            self.aufruf(
                self.hub.registry.add,
                Entity(id=f"probefolgen.zs_{raum.lower()}", kind=EntityKind.MEDIA_PLAYER, name=f"Zuspieler {raum}",
                       integration="probefolgen", room=None,
                       state={"state": "playing", "device": name}, commands=["play_on", "play", "pause"]),
            )
        return kennung

    def jetzt(self) -> float:
        return time.time() + self.versatz

    def weiter(self, sekunden: float) -> None:
        self.versatz += sekunden

    def aufruf(self, fn: Any, *args: Any) -> Any:
        return self.client.portal.call(fn, *args)

    def zustand(self, kennung: str, **felder: Any) -> None:
        self.aufruf(self.hub.registry.update_state, kennung, felder)

    def bewegung(self, raum: str, an: bool = True) -> None:
        """Der Melder des Zimmers meldet Bewegung (oder Ruhe). Wechsel merkt die Registratur sich als ``last_change``
        mit der **echten** Uhrzeit - die Tests rechnen darum immer mit ``jetzt()`` ab diesem Aufruf."""
        self.zustand(MELDER[raum], state="on" if an else "off")

    def lauf(self) -> None:
        """Ein Durchgang des Taktes."""
        self.aufruf(self.hub.haus3d.folgen.durchlauf)

    def dienst(self) -> Any:
        return self.hub.haus3d.folgen

    def traeger(self, kennung: str) -> dict[str, Any]:
        return self.hub.registry.get(kennung).state


@contextmanager
def welt(tmp_path: Any, *, radio_auf: str = NAME[KUECHE], spotify_auf: str | None = None):
    """Ein Haus, in dem das Radio auf der Küchenbox spielt und alle Melder seit einer Stunde still sind."""
    with laufend(tmp_path, users=NUTZER, rooms=RAEUME) as (hub, client):
        attrappe = Attrappe(hub, client.portal)
        hub.integrations._integrations["probefolgen"] = attrappe
        for demo in ("demo.speaker_kitchen", "demo.speaker_group", "demo.tv_livingroom", "demo.music"):
            client.portal.call(hub.registry.remove, demo)
        jetzt = time.time()
        befehle = ["play", "pause", "next", "previous", "set_volume"]
        boxen = (
            (KUECHE, "Küche", {"state": "playing", "track": "Sonntag", "volume": 30}),
            (WOHNEN, "Wohnzimmer", {"state": "idle", "volume": 30}),
            (FLUR, "Flur", {"state": "idle", "volume": 30}),
            (KINDER, "Kinderzimmer", {"state": "idle", "volume": 30}),
        )
        for kennung, raum, zustand in boxen:
            client.portal.call(
                hub.registry.add,
                Entity(id=kennung, kind=EntityKind.MEDIA_PLAYER, name=NAME[kennung], integration="probefolgen",
                       room=raum, rooms=[raum], state=dict(zustand), commands=list(befehle)),
            )
        client.portal.call(
            hub.registry.add,
            Entity(id=TV, kind=EntityKind.MEDIA_PLAYER, name="Fernseher", integration="probefolgen", room="Wohnzimmer",
                   rooms=["Wohnzimmer"], state={"state": "idle", "has_screen": True}, commands=list(befehle)),
        )
        client.portal.call(
            hub.registry.add,
            Entity(id=RADIO, kind=EntityKind.MEDIA_PLAYER, name="Radio", integration="probefolgen", room=None,
                   state={"state": "playing", "device": radio_auf, "stations": ["Radio SRF 3"]},
                   commands=["play_radio", "play_on", "play", "pause"]),
        )
        client.portal.call(
            hub.registry.add,
            Entity(id=SPOTIFY, kind=EntityKind.MEDIA_PLAYER, name="Spotify", integration="probefolgen", room=None,
                   state={"state": "playing" if spotify_auf else "idle", "device": spotify_auf or "",
                          "playlists": ["Sonntag"]},
                   commands=["play_playlist", "play_on", "play", "pause"]),
        )
        for raum, kennung in MELDER.items():
            client.portal.call(
                hub.registry.add,
                Entity(id=kennung, kind=EntityKind.BINARY_SENSOR, name=f"Bewegung {raum}", integration="probefolgen",
                       room=raum, rooms=[raum], state={"state": "off", "device_class": "motion"},
                       last_change=jetzt - ALTER),
            )
        yield Welt(hub, client, attrappe)
