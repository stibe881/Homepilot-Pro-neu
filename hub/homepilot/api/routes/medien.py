"""Musik: was sich mit einem Gerätebefehl nicht ausdrücken lässt.

Lautstärke, Play und Pause sind Gerätebefehle und laufen über die
Gerätesteuerung. Hier steht das andere: die Nachtruhe (eine Einstellung
des Hauses, kein Befehl an eine Box), das Dämpfen beim Klingeln, das
Einblenden über mehrere Sekunden und der Umzug einer laufenden
Wiedergabe auf eine andere Box.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

from ...core import lautplan, zugriff
from ...core import musik as musik_module
from ...core import throttle as throttle_module
from ...core.errors import HomePilotError
from ...core.users import Capability
from ..context import ApiContext

log = logging.getLogger(__name__)


class TonEinstellung(BaseModel):
    """Nachtruhe, Dämpfen, Nachreichen. Alles freiwillig - was fehlt, bleibt."""

    on: bool | None = None
    # Uhrzeiten als HH:MM.
    start: str | None = None
    end: str | None = None
    max: int | None = None
    duck: bool | None = None
    wait: bool | None = None


class LautplanRequest(BaseModel):
    """Der ganze Plan auf einmal.

    Nicht Stufe für Stufe: Ein Plan ist eine Liste, die man als Ganzes
    ansieht und als Ganzes ändert - und ein halb gespeicherter Plan
    (zwei Stufen weg, eine neue noch nicht da) wäre stundenlang in
    Kraft, ohne dass jemand ihn so gemeint hätte.
    """

    plans: list[dict[str, Any]]


class UmzugRequest(BaseModel):
    to: str


class EinblendRequest(BaseModel):
    volume: int
    seconds: float = 6.0


class FavoritRequest(BaseModel):
    """Ein Favorit: ein Name, eine Art und wo er laufen soll."""

    kind: str
    name: str
    id: str = ""
    player: str = ""
    device: str = ""
    image: str = ""


class SchlummerRequest(BaseModel):
    minutes: float = 30.0


class WeckerRequest(BaseModel):
    time: str
    player: str
    id: str = ""
    on: bool = True
    days: list[int] | None = None
    device: str = ""
    volume: int = 35
    fade: float = 20.0
    kind: str = "station"
    name: str = ""
    label: str = ""


def register(app: FastAPI, ctx: ApiContext) -> None:
    hub = ctx.hub
    current_user = ctx.current_user
    require = ctx.require

    keine_box = "Diese Box kennt der Hub nicht"

    def steuern(request: Request, entity_id: str, befehl: str) -> tuple[Any, Any, bool]:
        """Wer an diese Box darf - dieselbe Prüfung wie die Befehlsroute.

        Gibt (Benutzer, Box, Testmodus) zurück. Die Routen hier prüften
        bisher nur «darf schalten» (`control`): Ein Gast stellte so die
        Küchenbox von 35 auf 100, ein Kind sprach auf fremde Zimmer, das
        Probierkonto änderte wirklich (Punkt 783). Jetzt entscheidet
        `core/zugriff.py` - unsichtbar und unbekannt sind beide ein 404,
        im Testmodus kommt der Befehl an (Zugriffsprotokoll) und geht
        nirgends hin."""
        user = require(request, Capability.CONTROL)
        entity = hub.registry.get(entity_id)
        urteil = zugriff.urteil_steuern(user, entity, entity_id, unbekannt=keine_box)
        if entity is None or urteil.art in (zugriff.UNSICHTBAR, zugriff.VERBOTEN):
            raise HTTPException(status_code=urteil.status, detail=urteil.satz)
        testmodus = urteil.art == zugriff.TESTMODUS
        hub.audit.record(
            user.name,
            entity,
            f"{befehl} (Testmodus)" if testmodus else befehl,
            throttle_module.client_address(request),
        )
        return user, entity, testmodus

    def ziel_pruefen(user: Any, ziel: str) -> None:
        """Darf diese Person eine Wiedergabe dorthin schicken? Sonst 404.

        Das Ziel ist eine Kennung oder der Name einer Box; ein Name, den
        der Hub nicht kennt, geht nur beim vollen Haus durch."""
        urteil = zugriff.urteil_ziel(user, hub.registry.all(), ziel)
        if not urteil.frei:
            raise HTTPException(status_code=urteil.status, detail=keine_box)

    def haus_einstellung(request: Request) -> bool:
        """Darf diese Person etwas am ganzen Haus ändern? Gibt zurück, ob es
        nur ein Test ist (Probierkonto: angenommen, nichts geändert).

        Nachtruhe, Lautstärkeplan und Favoriten gehören keiner Box - die
        Prüfung «sieht sie das Gerät» gibt es dort nicht. Bis Punkt 783 hing
        trotzdem alles nur an `control`: Ein Gast schaltete die Nachtruhe des
        ganzen Hauses ein, das Probierkonto schrieb wirklich."""
        user = require(request, Capability.CONTROL)
        urteil = zugriff.urteil_haus_einstellung(user)
        if urteil.art == zugriff.VERBOTEN:
            raise HTTPException(status_code=urteil.status, detail=urteil.satz)
        return urteil.art == zugriff.TESTMODUS

    def box_sichtbar(user: Any, kennung: Any) -> bool:
        """Sieht diese Person die Box, die ein Eintrag nennt? Ohne Nennung:
        ja - ein Favorit ohne feste Box gehört dem Haus (rein genug)."""
        wort = str(kennung or "").strip()
        return not wort or zugriff.urteil_ziel(user, hub.registry.all(), wort).frei

    def eintrag_sichtbar(user: Any, eintrag: dict[str, Any]) -> bool:
        """Favorit oder Wecker: sichtbar, wenn die genannten Boxen es sind."""
        return box_sichtbar(user, eintrag.get("player")) and box_sichtbar(
            user, eintrag.get("device")
        )

    def nachtrag_sichtbar(user: Any, meister: Any) -> list[dict[str, Any]]:
        """Die wartenden Lautstärkewünsche - nur für Boxen, die diese Person
        sieht. Jede Zeile trägt eine Kennung (`entity_id`); die Liste zeigte
        sonst jedem Konto mit Zugriff, welche fremden Boxen es gibt."""
        return [
            zeile
            for zeile in meister.nachtrag()
            if zugriff.sieht(user, hub.registry.get(str(zeile.get("entity_id"))))
        ]

    def plan_sichtbar(user: Any, plaene: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Der Lautstärkeplan, so weit diese Person die Boxen darin sieht.

        Ein Plan nennt seine Boxen mit Kennung; das Lesen zeigte jedem
        Konto, welche fremden Boxen es gibt. Wer nicht das ganze Haus hat,
        bekommt nur die sichtbaren Boxen je Plan, und ein Plan, dessen Boxen
        er alle nicht sieht, fehlt. Ein Plan ohne Nennung gilt allen Boxen
        und nennt keine."""
        if zugriff.hat_ganzes_haus(user):
            return plaene
        ergebnis: list[dict[str, Any]] = []
        for eintrag in plaene:
            genannt = [str(k) for k in (eintrag.get("entities") or [])]
            sichtbar = [k for k in genannt if box_sichtbar(user, k)]
            if genannt and not sichtbar:
                continue
            ergebnis.append({**eintrag, "entities": sichtbar})
        return ergebnis

    def musik() -> Any:
        buch = getattr(hub, "musik", None)
        if buch is None:  # pragma: no cover - nur in Teststummeln
            raise HTTPException(status_code=503, detail="Der Hub startet noch")
        return buch

    def ton() -> Any:
        meister = getattr(hub, "ton", None)
        if meister is None:  # pragma: no cover - nur in Teststummeln
            raise HTTPException(status_code=503, detail="Der Hub startet noch")
        return meister

    @app.get("/api/media/settings")
    async def media_settings(request: Request) -> dict[str, Any]:
        user = current_user(request)
        meister = ton()
        return {
            "night": meister.nachtruhe(),
            "duck": meister.daempfen_an(),
            "wait": meister.warten_an(),
            # Was gerade auf das Ende einer Wiedergabe wartet - damit die
            # App erklären kann, warum eine Box noch alt dasteht. Nur die
            # Boxen, die diese Person sieht: Die Zeilen nennen Kennungen.
            "pending": nachtrag_sichtbar(user, meister),
            # Damit die App zeigen kann, ob der Deckel gerade greift -
            # «ist eingeschaltet» und «gilt jetzt» sind zweierlei.
            "cap_now": meister.deckel(),
        }

    @app.put("/api/media/settings")
    async def set_media_settings(body: TonEinstellung, request: Request) -> dict[str, Any]:
        testmodus = haus_einstellung(request)
        user = current_user(request)
        meister = ton()
        if testmodus:
            # Probierkonto: dieselbe Antwort wie sonst - mit dem, was gilt.
            return {
                "night": meister.nachtruhe(),
                "duck": meister.daempfen_an(),
                "wait": meister.warten_an(),
                "pending": nachtrag_sichtbar(user, meister),
                "cap_now": meister.deckel(),
                "sandbox": True,
            }
        werte: dict[str, Any] = {}
        if body.on is not None:
            werte["on"] = body.on
        if body.start is not None:
            werte["from"] = body.start
        if body.end is not None:
            werte["to"] = body.end
        if body.max is not None:
            werte["max"] = body.max
        try:
            nacht = meister.nachtruhe_setzen(werte) if werte else meister.nachtruhe()
        except HomePilotError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err
        duck = meister.daempfen_setzen(body.duck) if body.duck is not None else meister.daempfen_an()
        warten = (
            meister.warten_setzen(body.wait) if body.wait is not None else meister.warten_an()
        )
        return {
            "night": nacht,
            "duck": duck,
            "wait": warten,
            "pending": nachtrag_sichtbar(user, meister),
            "cap_now": meister.deckel(),
        }

    @app.get("/api/media/volumeplan")
    async def volume_plan(request: Request) -> dict[str, Any]:
        """Lautstärke nach Tageszeit - und was gerade daraus gilt."""
        user = current_user(request)
        plan = hub.lautplan
        jetzt = plan.jetzt_min()
        plaene = plan_sichtbar(user, plan.plaene())
        return {
            "plans": plaene,
            # Was jetzt gälte: Ohne diese Zeile müsste man die Stufen im
            # Kopf gegen die Uhr halten, um zu sehen, ob der Plan das
            # tut, was man wollte.
            "now": [
                {
                    "id": eintrag.get("id"),
                    "volume": (
                        lautplan.stufe_jetzt(eintrag.get("steps"), jetzt) or {}
                    ).get("volume"),
                    "at": (lautplan.stufe_jetzt(eintrag.get("steps"), jetzt) or {}).get("at"),
                }
                for eintrag in plaene
            ],
        }

    @app.put("/api/media/volumeplan")
    async def set_volume_plan(body: LautplanRequest, request: Request) -> dict[str, Any]:
        testmodus = haus_einstellung(request)
        # Der Plan stellt Boxen im ganzen Haus und wird als Ganzes ersetzt:
        # Wer nur seine Zimmer sieht, könnte weder fremde Boxen ausschliessen
        # noch den Plan so zurückschreiben, dass die ausgeblendeten Einträge
        # erhalten bleiben. Das Probierkonto wird gleich beurteilt wie ein
        # echtes Konto - nur ändert es danach nichts.
        if not zugriff.hat_ganzes_haus(current_user(request)):
            raise HTTPException(status_code=403, detail=zugriff.SATZ_LAUTPLAN_EINGESCHRAENKT)
        if testmodus:
            return {"plans": hub.lautplan.plaene(), "sandbox": True}
        try:
            return {"plans": hub.lautplan.setzen(body.plans)}
        except HomePilotError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err

    @app.post("/api/media/{entity_id}/move")
    async def move_playback(
        entity_id: str, body: UmzugRequest, request: Request
    ) -> dict[str, Any]:
        """Dieselbe Wiedergabe auf einer anderen Box weiterhören."""
        user, _box, testmodus = steuern(request, entity_id, "weiterhören")
        ziel_pruefen(user, body.to)
        if testmodus:
            return {"ok": True, "sandbox": True}
        try:
            return await ton().verschieben(entity_id, body.to)
        except HomePilotError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err

    @app.get("/api/media/{entity_id}/members")
    async def group_members(entity_id: str, request: Request) -> dict[str, Any]:
        """Die Boxen, aus denen diese Gruppe besteht.

        Der Chromecast wird gefragt, statt zu raten. Antwortet er nicht -
        das kommt vor, die Abfrage baut eine eigene Verbindung auf -,
        kommt eine leere Liste; die App zeigt dann alle Einzelboxen und
        sagt dazu, dass sie raten musste.
        """
        user = current_user(request)
        entity = hub.registry.get(entity_id)
        # Nur nachsehen, nichts ändern: Sichtbarkeit genügt - aber wer die
        # Box nicht sieht, erfährt auch nicht, woraus sie besteht.
        urteil = zugriff.urteil_sehen(user, entity, entity_id, unbekannt=keine_box)
        if entity is None or not urteil.frei:
            raise HTTPException(status_code=urteil.status, detail=urteil.satz)
        cast = hub.integrations.get(entity.integration)
        if cast is None or not hasattr(cast, "gruppen_mitglieder"):
            return {"members": [], "reason": "Diese Box führt keine Gruppe."}
        return {"members": await cast.gruppen_mitglieder(entity_id)}

    @app.post("/api/media/{entity_id}/fade")
    async def fade_in(
        entity_id: str, body: EinblendRequest, request: Request
    ) -> dict[str, Any]:
        """Langsam lauter werden - der Unterschied zwischen geweckt und
        erschreckt."""
        _user, _box, testmodus = steuern(request, entity_id, "einblenden")
        if testmodus:
            return {"ok": True, "sandbox": True, "volume": body.volume, "seconds": body.seconds}
        await ton().einblenden(entity_id, body.volume, body.seconds)
        return {"ok": True, "volume": body.volume, "seconds": body.seconds}

    # ── Favoriten ──────────────────────────────────────────────────────

    @app.get("/api/media/favorites")
    async def favorites(request: Request) -> dict[str, Any]:
        user = current_user(request)
        # Ein Favorit, der auf einer Box liegt, die diese Person nicht sieht,
        # steht ihr nicht in der Liste.
        return {
            "favorites": [
                eintrag for eintrag in musik().favoriten() if eintrag_sichtbar(user, eintrag)
            ]
        }

    @app.post("/api/media/favorites")
    async def add_favorite(body: FavoritRequest, request: Request) -> dict[str, Any]:
        testmodus = haus_einstellung(request)
        user = current_user(request)
        # Ein Favorit trägt Box und Ziel: Wer sie nicht sieht, legt dort auch
        # nichts ab.
        if not eintrag_sichtbar(user, body.model_dump()):
            raise HTTPException(status_code=404, detail=keine_box)
        # Eine vorhandene Kennung überschreibt den Favoriten dahinter
        # (`favorit_setzen`): Wer ihn nicht sieht, überschreibt ihn nicht - 404
        # wie beim Löschen. Beim Wecker steht dieselbe Regel, und genau hier
        # fehlte sie (Prüfung nach Punkt 783: ein Kind mit Raumschranke machte
        # aus dem Favoriten einer fremden Box einen eigenen).
        if body.id and any(
            eintrag.get("id") == body.id and not eintrag_sichtbar(user, eintrag)
            for eintrag in musik().favoriten()
        ):
            raise HTTPException(status_code=404, detail="Diesen Favoriten gibt es nicht")
        try:
            if testmodus:
                # Geprüft wird trotzdem - ein falscher Eintrag soll im
                # Testmodus genauso scheitern wie im Ernst.
                return {**musik_module.favorit_pruefen(body.model_dump()), "sandbox": True}
            return musik().favorit_setzen(body.model_dump())
        except HomePilotError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err

    @app.delete("/api/media/favorites/{favorite_id}")
    async def remove_favorite(favorite_id: str, request: Request) -> dict[str, Any]:
        testmodus = haus_einstellung(request)
        user = current_user(request)
        # Unsichtbar und nicht vorhanden sehen gleich aus (404).
        vorhanden = next(
            (
                eintrag
                for eintrag in musik().favoriten()
                if eintrag.get("id") == favorite_id and eintrag_sichtbar(user, eintrag)
            ),
            None,
        )
        if vorhanden is None:
            raise HTTPException(status_code=404, detail="Diesen Favoriten gibt es nicht")
        if testmodus:
            return {"ok": True, "sandbox": True}
        musik().favorit_entfernen(favorite_id)
        return {"ok": True}

    @app.post("/api/media/favorites/{favorite_id}/play")
    async def play_favorite(
        favorite_id: str, request: Request, device: str = ""
    ) -> dict[str, Any]:
        user = require(request, Capability.CONTROL)
        # Erst: Sieht diese Person den Favoriten? Sonst hängt die Antwort davon
        # ab, ob es die Kennung gibt («Dafür bräuchte es Radio» gegen «gibt es
        # nicht mehr») - und eine Kennung liesse sich so erkennen. Unsichtbar
        # und unbekannt sind beide dasselbe 404 wie beim Löschen.
        sichtbar = next(
            (
                eintrag
                for eintrag in musik().favoriten()
                if eintrag.get("id") == favorite_id and eintrag_sichtbar(user, eintrag)
            ),
            None,
        )
        if sichtbar is None:
            raise HTTPException(status_code=404, detail="Diesen Favoriten gibt es nicht")
        try:
            # Wer spielt, und wohin? Beides muss diese Person bedienen
            # dürfen - Radio und Spotify haben keinen Raum, ein Kind mit
            # Raumschranke startet also keinen Sender (Punkt 783).
            spieler, wohin = musik().favorit_ziel(favorite_id, device)
        except HomePilotError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err
        _user, _box, testmodus = steuern(request, spieler.id, "favorit abspielen")
        ziel_pruefen(user, wohin)
        if testmodus:
            return {"ok": True, "sandbox": True}
        try:
            return await musik().favorit_abspielen(favorite_id, device)
        except HomePilotError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err

    # ── Was lief zuletzt ───────────────────────────────────────────────

    @app.get("/api/media/history")
    async def history(request: Request) -> dict[str, Any]:
        """«Wie hiess das Lied vorhin?» - die Frage, die die Kachel
        allein nicht beantworten kann."""
        user = current_user(request)
        return {
            "history": [
                zeile for zeile in musik().verlauf() if box_sichtbar(user, zeile.get("player"))
            ]
        }

    # ── Schlummer ──────────────────────────────────────────────────────

    @app.get("/api/media/sleep")
    async def sleep_timers(request: Request) -> dict[str, Any]:
        user = current_user(request)
        # Nur die Timer der Boxen, die diese Person sehen darf.
        return {
            "timers": [
                eintrag
                for eintrag in musik().schlummer_stand()
                if zugriff.sieht(user, hub.registry.get(str(eintrag.get("entity_id"))))
            ]
        }

    @app.post("/api/media/{entity_id}/sleep")
    async def start_sleep(
        entity_id: str, body: SchlummerRequest, request: Request
    ) -> dict[str, Any]:
        _user, _box, testmodus = steuern(request, entity_id, "schlummer")
        if testmodus:
            return {"entity_id": entity_id, "ends_at": None, "sandbox": True}
        try:
            return musik().schlummer(entity_id, body.minutes)
        except HomePilotError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err

    @app.delete("/api/media/{entity_id}/sleep")
    async def stop_sleep(entity_id: str, request: Request) -> dict[str, Any]:
        _user, _box, testmodus = steuern(request, entity_id, "schlummer beenden")
        if testmodus:
            return {"ok": False, "sandbox": True}
        return {"ok": musik().schlummer_abbrechen(entity_id)}

    # ── Musikwecker ────────────────────────────────────────────────────

    @app.get("/api/media/alarms")
    async def alarms(request: Request) -> dict[str, Any]:
        user = current_user(request)
        return {
            "alarms": [eintrag for eintrag in musik().wecker() if eintrag_sichtbar(user, eintrag)]
        }

    @app.put("/api/media/alarms")
    async def set_alarm(body: WeckerRequest, request: Request) -> dict[str, Any]:
        user = require(request, Capability.CONTROL)
        # Ein Wecker startet später von selbst Musik auf einer Box: Wer die
        # Box jetzt nicht bedienen darf, stellt dort auch keinen Wecker
        # (Punkt 783). Ein Spieler, den der Hub nicht kennt, geht nur beim
        # vollen Haus durch - wie bisher.
        testmodus = False
        if hub.registry.get(body.player) is not None or not zugriff.hat_ganzes_haus(user):
            _user, _box, testmodus = steuern(request, body.player, "wecker stellen")
        ziel_pruefen(user, body.device)
        # Eine vorhandene Kennung überschreibt den Wecker dahinter: Wer ihn
        # nicht sieht, überschreibt ihn nicht (404 wie beim Löschen).
        if body.id and any(
            eintrag.get("id") == body.id and not eintrag_sichtbar(user, eintrag)
            for eintrag in musik().wecker()
        ):
            raise HTTPException(status_code=404, detail="Diesen Wecker gibt es nicht")
        try:
            if testmodus or user.sandbox:
                # Geprüft wird trotzdem: Eine falsche Uhrzeit scheitert im
                # Testmodus wie im Ernst, sonst lernte das Probierkonto ein
                # Verhalten («25:99 geht»), das für echte Konten nicht gilt.
                musik_module.wecker_pruefen(body.model_dump())
                return {"ok": True, "sandbox": True}
            return musik().wecker_setzen(body.model_dump())
        except HomePilotError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err

    @app.delete("/api/media/alarms/{alarm_id}")
    async def remove_alarm(alarm_id: str, request: Request) -> dict[str, Any]:
        user = require(request, Capability.CONTROL)
        # Ein Wecker auf einer Box, die diese Person nicht sieht, ist für sie
        # nicht da (404) - weder zu löschen noch zu erraten.
        vorhanden = next(
            (
                eintrag
                for eintrag in musik().wecker()
                if eintrag.get("id") == alarm_id and eintrag_sichtbar(user, eintrag)
            ),
            None,
        )
        if vorhanden is None:
            raise HTTPException(status_code=404, detail="Diesen Wecker gibt es nicht")
        if user.sandbox:
            return {"ok": True, "sandbox": True}
        musik().wecker_entfernen(alarm_id)
        return {"ok": True}
