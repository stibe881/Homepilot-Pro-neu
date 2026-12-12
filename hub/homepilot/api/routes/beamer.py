"""Beamer-Ambiente (Punkt 749 der Werkbank): die Tür für App und Anzeige.

Zwei Arten von Besuchern, zwei Arten von Schlüsseln:

- **Die App** kommt mit dem Zugang der Person. Szenen starten, Regler
  bewegen und zurückstellen darf, wer im Haus schalten darf - Gäste
  nicht: Der Beamer ist kein Lichtschalter, und wer ihn umstellt,
  unterbricht jemandes Film. Die Verbindung zum Gerät (Adresse,
  ADB-Befehle) ändert nur, wer die Konfiguration ändern darf.
- **Die Anzeige** auf dem Beamer kommt mit ihrem eigenen Schlüssel
  (``?key=``). Er öffnet genau drei Dinge: den Zustand lesen, ihm über
  einen WebSocket folgen und die Medien eigener Szenen laden. Mehr kann
  der Browser im Wohnzimmer nicht.
"""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ...core import say
from ...core.errors import HomePilotError
from ...core.users import Capability, Role
from ..context import ApiContext

log = logging.getLogger(__name__)


class Schlaf(BaseModel):
    minuten: int | None = None


class Ecken(BaseModel):
    ecken: list[list[float]]


def register(app: FastAPI, ctx: ApiContext) -> None:
    hub = ctx.hub
    dienst = hub.beamer

    def bewohner(request: Request) -> Any:
        user = ctx.require(request, Capability.CONTROL)
        if user.role == Role.GUEST:
            raise HTTPException(status_code=403, detail="Für Gäste nicht sichtbar")
        return user

    def verwalter(request: Request) -> Any:
        return ctx.require(request, Capability.EDIT_CONFIG)

    def anzeige_oder_bewohner(request: Request) -> None:
        if dienst.schluessel_passt(request.query_params.get("key")):
            return
        bewohner(request)

    def lesbar(err: HomePilotError) -> HTTPException:
        return HTTPException(status_code=400, detail=str(err))

    # ── Für die App ────────────────────────────────────────────────────

    @app.get("/api/beamer")
    async def beamer_sicht(request: Request) -> dict[str, Any]:
        user = bewohner(request)
        # Unter dieser Adresse erreicht die App den Hub - dieselbe öffnet
        # er auf dem Beamer, wenn in den Einstellungen keine andere steht.
        # Ohne das hier bliebe sie unbekannt, bis jemand eine Durchsage
        # macht (dort wurde sie bisher als Einziges gemerkt).
        say.adresse_lernen(hub, user, str(request.base_url))
        sicht = dienst.sicht()
        if not user.can(Capability.EDIT_CONFIG):
            # Die ADB-Befehle sind Sache derer, die sie ändern dürfen.
            sicht["einstellungen"] = {
                k: v for k, v in sicht["einstellungen"].items() if k not in ("film", "profile", "nach_wecken")
            }
        return sicht

    @app.post("/api/beamer/start")
    async def beamer_start(body: dict[str, Any], request: Request) -> dict[str, Any]:
        bewohner(request)
        try:
            return await dienst.starten(body)
        except HomePilotError as err:
            raise lesbar(err) from err

    @app.patch("/api/beamer")
    async def beamer_aendern(body: dict[str, Any], request: Request) -> dict[str, Any]:
        """Ein Regler bewegt sich. Kurz und oft - darum nur die Version zurück."""
        bewohner(request)
        return {"version": dienst.aendern(body)["version"]}

    @app.post("/api/beamer/reset")
    async def beamer_reset(request: Request) -> dict[str, Any]:
        bewohner(request)
        return await dienst.zuruecksetzen("App")

    @app.post("/api/beamer/schlaf")
    async def beamer_schlaf(body: Schlaf, request: Request) -> dict[str, Any]:
        bewohner(request)
        try:
            dienst.schlaf_setzen(body.minuten)
        except HomePilotError as err:
            raise lesbar(err) from err
        return dienst.sicht()

    @app.put("/api/beamer/ecken/{typ}")
    async def beamer_ecken(typ: str, body: Ecken, request: Request) -> dict[str, Any]:
        bewohner(request)
        try:
            return {"ecken": dienst.ecken_setzen(typ, body.ecken)}
        except HomePilotError as err:
            raise lesbar(err) from err

    @app.put("/api/beamer/einstellungen")
    async def beamer_einstellungen(body: dict[str, Any], request: Request) -> dict[str, Any]:
        # Lichtabgleich und Lampenwahl sind Alltag, die Verbindung nicht.
        alltag = {"licht_sync", "lichter"}
        if set(body) <= alltag:
            bewohner(request)
        else:
            verwalter(request)
        vorher = dienst.einstellungen()
        try:
            dienst.einstellungen_setzen(body)
        except HomePilotError as err:
            raise lesbar(err) from err
        if alltag & set(body):
            # Schalter oder Lampenwahl: sofort wirken, nicht erst beim
            # nächsten Start einer Szene.
            await dienst.licht_nachziehen(vorher)
        return dienst.sicht()

    @app.post("/api/beamer/pruefen")
    async def beamer_pruefen(request: Request) -> dict[str, Any]:
        verwalter(request)
        try:
            return await dienst.pruefen()
        except HomePilotError as err:
            raise lesbar(err) from err

    @app.post("/api/beamer/wecker")
    async def beamer_wecker(request: Request) -> dict[str, Any]:
        """Den Bluetooth-Wecker einmal anstossen - antwortet er überhaupt?"""
        verwalter(request)
        try:
            return await dienst.wecker_testen()
        except HomePilotError as err:
            raise lesbar(err) from err

    @app.get("/api/beamer/cec")
    async def beamer_cec(request: Request) -> dict[str, Any]:
        """Hört der Beamer auf HDMI-CEC - weckt ihn also die PlayStation?"""
        verwalter(request)
        try:
            return await dienst.cec()
        except HomePilotError as err:
            raise lesbar(err) from err

    @app.post("/api/beamer/cec")
    async def beamer_cec_ein(request: Request) -> dict[str, Any]:
        verwalter(request)
        try:
            return await dienst.cec(einschalten=True)
        except HomePilotError as err:
            raise lesbar(err) from err

    @app.post("/api/beamer/diagnose/merken")
    async def beamer_merken(request: Request) -> dict[str, Any]:
        """Schritt 1 beim Suchen eines Bild-Schlüssels (siehe xgimicheck)."""
        verwalter(request)
        try:
            return await dienst.diagnose_merken()
        except HomePilotError as err:
            raise lesbar(err) from err

    @app.post("/api/beamer/diagnose/vergleich")
    async def beamer_vergleich(request: Request) -> dict[str, Any]:
        verwalter(request)
        try:
            return {"geaendert": await dienst.diagnose_vergleich()}
        except HomePilotError as err:
            raise lesbar(err) from err

    @app.post("/api/beamer/szenen")
    async def beamer_szene(body: dict[str, Any], request: Request) -> dict[str, Any]:
        bewohner(request)
        try:
            return dienst.eigene_setzen(body)
        except HomePilotError as err:
            raise lesbar(err) from err

    @app.delete("/api/beamer/szenen/{szene_id}")
    async def beamer_szene_weg(szene_id: str, request: Request) -> dict[str, Any]:
        bewohner(request)
        return {"ok": dienst.eigene_entfernen(szene_id)}

    @app.post("/api/beamer/medien")
    async def beamer_medium(request: Request) -> dict[str, Any]:
        """Ein Bild oder Video für eine eigene Szene - roh, nicht als JSON."""
        bewohner(request)
        daten = await request.body()
        try:
            return dienst.medium_speichern(
                daten,
                request.headers.get("content-type", ""),
                request.query_params.get("name", ""),
            )
        except HomePilotError as err:
            raise lesbar(err) from err
        except OSError as err:
            raise HTTPException(500, f"Die Datei liess sich nicht ablegen: {err}") from err

    @app.post("/api/beamer/medien/laden")
    async def beamer_medium_laden(body: dict[str, Any], request: Request) -> dict[str, Any]:
        """Eine echte Aufnahme von einer Adresse holen - der Hub lädt, nicht das Telefon."""
        bewohner(request)
        try:
            await dienst.medium_laden(body.get("adresse"), body.get("minuten"))
        except HomePilotError as err:
            raise lesbar(err) from err
        return dienst.sicht()

    @app.delete("/api/beamer/medien/laden")
    async def beamer_medium_laden_abbrechen(request: Request) -> dict[str, Any]:
        bewohner(request)
        await dienst.laden_abbrechen()
        return dienst.sicht()

    @app.put("/api/beamer/aufnahmen/{szene}")
    async def beamer_aufnahme(szene: str, body: dict[str, Any], request: Request) -> dict[str, Any]:
        """Welche Aufnahme eine Szene zeigt, statt gezeichnet zu werden."""
        bewohner(request)
        try:
            dienst.aufnahme_setzen(szene, body)
        except HomePilotError as err:
            raise lesbar(err) from err
        return dienst.sicht()

    @app.delete("/api/beamer/aufnahmen/{szene}")
    async def beamer_aufnahme_weg(szene: str, request: Request) -> dict[str, Any]:
        bewohner(request)
        dienst.aufnahme_setzen(szene, None)
        return dienst.sicht()

    @app.delete("/api/beamer/medien/{datei}")
    async def beamer_medium_weg(datei: str, request: Request) -> dict[str, Any]:
        bewohner(request)
        return {"ok": dienst.medium_entfernen(datei)}

    # ── Für die Anzeige ────────────────────────────────────────────────

    @app.get("/api/beamer/medien/{datei}")
    async def beamer_medium_holen(datei: str, request: Request) -> FileResponse:
        anzeige_oder_bewohner(request)
        pfad = dienst.medium_pfad(datei)
        if pfad is None:
            raise HTTPException(404, "Diese Datei gibt es nicht")
        return FileResponse(pfad)

    @app.get("/api/beamer/anzeige")
    async def beamer_anzeige(request: Request) -> dict[str, Any]:
        if not dienst.schluessel_passt(request.query_params.get("key")):
            raise HTTPException(403, "Der Schlüssel der Anzeige stimmt nicht")
        return dienst.anzeige()

    @app.websocket("/api/beamer/anzeige/ws")
    async def beamer_anzeige_ws(websocket: WebSocket) -> None:
        """Der Anzeige jede Änderung zuschieben - sofort, ohne Neuladen."""
        await websocket.accept()
        if not dienst.schluessel_passt(websocket.query_params.get("key")):
            await websocket.close(code=4403, reason="Schlüssel stimmt nicht")
            return
        geaendert = asyncio.Event()
        geaendert.set()  # gleich beim Verbinden einmal den Stand schicken

        def melden(_typ: str, _daten: dict[str, Any]) -> None:
            geaendert.set()

        abbestellen = hub.bus.subscribe("beamer_changed", melden)
        dienst.anzeigen += 1

        async def senden() -> None:
            while True:
                await geaendert.wait()
                geaendert.clear()
                await websocket.send_json(dienst.anzeige())

        sender = asyncio.create_task(senden())
        try:
            while True:
                # Meist ein Lebenszeichen («ping») - gelesen wird, damit ein
                # Abbruch der Verbindung hier auffällt. Dazu eine einzige
                # Meldung: ob das Video der Szene läuft (``{"film": "…"}``).
                text = await websocket.receive_text()
                if text.startswith("{"):
                    try:
                        dienst.anzeige_meldet(json.loads(text))
                    except ValueError:
                        pass
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            sender.cancel()
            abbestellen()
            dienst.anzeigen = max(0, dienst.anzeigen - 1)

    @app.get("/beamer-display", include_in_schema=False)
    async def beamer_display() -> FileResponse:
        """Die Vollbild-Ansicht: dieselbe Web-App, die an ihrer Adresse
        erkennt, dass sie die Anzeige sein soll (app/App.tsx).

        Als eigene Route, weil die Web-Fassung als Ordner ausgeliefert
        wird - und einen Ordner «beamer-display» gibt es darin nicht.
        """
        root = hub.config.web_root
        datei = Path(root) / "index.html" if root else None
        if datei is None or not datei.exists():
            raise HTTPException(
                404,
                "Die Web-Fassung ist auf diesem Hub nicht ausgeliefert (web_root) - "
                "ohne sie gibt es keine Anzeige.",
            )
        return FileResponse(datei, headers={"Cache-Control": "no-cache"})
