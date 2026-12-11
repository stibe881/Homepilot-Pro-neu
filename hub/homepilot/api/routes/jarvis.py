"""Jarvis: ein gesprochener Satz hinein, eine gesprochene Antwort hinaus (Punkt 766).

Der Satz kommt als Text - aus dem Diktat der App oder später von einem
Mikrofon im Zimmer. Der Hub hört nicht selbst zu.

Was Jarvis dabei tut, tut er **als der Benutzer, der spricht**: Jeder
Werkzeugaufruf geht durch dieselbe Routen-Funktion wie ein Tipp auf die
Kachel. So gelten Freigaben eines Gasts, der Testmodus, die Sperren der
Kinder und das Zugriffsprotokoll, ohne dass sie hier ein zweites Mal
stünden - eine zweite Fassung wäre die, die beim nächsten Umbau
vergessen ginge.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

from ...core import jarvis, say, zugriff
from ...core.errors import HomePilotError
from ...core.source import user_source
from ...core.users import Capability
from ..context import ApiContext
from ..models import CommandRequest

log = logging.getLogger(__name__)


class Satz(BaseModel):
    text: str
    # Wo der Sprecher steht - dann meint «das Licht» dieses Zimmer.
    raum: str | None = None
    # Kennung einer Box: Dort wird die Antwort gesprochen. Ohne sie
    # spricht (oder zeigt) das Gerät, das gefragt hat.
    lautsprecher: str | None = None


class Schluessel(BaseModel):
    api_key: str


class Gewohnheiten(BaseModel):
    text: str


def register(app: FastAPI, ctx: ApiContext) -> None:
    hub = ctx.hub

    def endpunkt(pfad: str, methode: str) -> Any:
        """Die Funktion hinter einer bestehenden Route.

        Erst beim Aufruf gesucht, nicht beim Anhängen: In welcher
        Reihenfolge die Sachgebiete ihre Routen anhängen, soll hier
        nichts entscheiden.
        """
        for route in app.routes:
            if getattr(route, "path", None) == pfad and methode in (
                getattr(route, "methods", None) or ()
            ):
                return route.endpoint
        raise HomePilotError(f"Die Route {pfad} fehlt.")

    async def termine(user: Any, wort: str) -> Any:
        kalender = [
            entity
            for entity in hub.registry.all()
            if str(getattr(entity.kind, "value", entity.kind)) == "calendar"
            and user.may_see(entity.id, entity.kind, entity.integration, entity.room)
        ]
        if not kalender:
            raise HomePilotError("Es ist kein Kalender verbunden, den du sehen darfst.")
        jetzt = datetime.now().astimezone()
        tag = jarvis.tag_fuer(wort, jetzt.date())
        beginn = datetime.combine(tag, datetime.min.time()).astimezone()
        dienst: Any = hub.integrations.get("google_calendar")
        events: list[dict[str, Any]] = []
        if dienst is not None and hasattr(dienst, "events_between"):
            try:
                events = await dienst.events_between(
                    beginn.isoformat(), (beginn + timedelta(days=1)).isoformat()
                )
            except Exception as err:
                # Der Zustand der Kachel trägt die nächsten zwölf Termine -
                # für «heute» reicht das fast immer, und es ist besser als
                # «der Kalender antwortet nicht».
                log.info("Jarvis: Kalender direkt nicht lesbar (%s) - nehme den Zustand", err)
        if not events:
            for entity in kalender:
                events.extend(entity.state.get("events") or [])
        gefunden = jarvis.termine_am(events, tag)
        return {"tag": tag.isoformat(), "termine": gefunden} if gefunden else (
            f"Am {tag:%d.%m.} steht nichts im Kalender."
        )

    def ausfuehrer(user: Any, request: Request) -> Any:
        async def ausfuehren(name: str, eingabe: dict[str, Any]) -> Any:
            if name == "geraet_schalten":
                entity = hub.registry.get(str(eingabe.get("entity_id") or ""))
                if entity is not None and (
                    str(getattr(entity.kind, "value", entity.kind)) in jarvis.NIE_SCHALTEN
                ):
                    raise HomePilotError(
                        "Türschlösser und die Alarmanlage schaltet Jarvis nicht - das geht in der App."
                    )
                ergebnis = await endpunkt("/api/entities/{entity_id}/command", "POST")(
                    str(eingabe.get("entity_id") or ""),
                    CommandRequest(
                        command=str(eingabe.get("command") or ""),
                        data=eingabe.get("data") if isinstance(eingabe.get("data"), dict) else {},
                    ),
                    request,
                )
                zustand = (ergebnis.get("entity") or {}).get("state") or {}
                if ergebnis.get("sandbox"):
                    return "Testmodus: Der Befehl wurde angenommen, aber nicht ausgeführt."
                return {"ok": True, "zustand": jarvis.zustand_kurz(zustand)}
            if name == "szene_starten":
                await endpunkt("/api/scenes/{scene_id}/activate", "POST")(
                    str(eingabe.get("scene_id") or ""), request
                )
                return "Szene ausgelöst."
            if name == "termine_lesen":
                return await termine(user, str(eingabe.get("tag") or "heute"))
            if name == "durchsage":
                boxen = [str(b) for b in (eingabe.get("lautsprecher") or [])]
                # Dieselbe Frage wie an der Durchsage-Route (Punkt 783): Wer
                # nicht durchsagen darf, lässt es auch nicht durch das
                # Sprachmodell tun; wer eine Raumschranke hat, erreicht nur
                # die Boxen, die er sieht. Die Boxen wählt das Modell - es ist
                # keine Person, der man eine fremde Kennung glauben müsste.
                urteil = zugriff.urteil_durchsage(user, hub.registry.all(), boxen)
                if urteil.art == zugriff.TESTMODUS:
                    return urteil.satz
                if not urteil.frei:
                    raise HomePilotError(urteil.satz)
                await say.speak(
                    hub,
                    str(eingabe.get("text") or ""),
                    speakers=urteil.ziele,
                    source=user_source(user.name),
                )
                return "Durchsage gemacht."
            raise HomePilotError(f"Unbekanntes Werkzeug: {name}")

        return ausfuehren

    @app.get("/api/jarvis")
    async def jarvis_stand(request: Request) -> dict[str, Any]:
        user = ctx.require(request, Capability.CONTROL)
        antwort: dict[str, Any] = {"eingerichtet": hub.jarvis.eingerichtet()}
        if user.can(Capability.EDIT_CONFIG):
            antwort["gewohnheiten"] = hub.jarvis.gewohnheiten()
        return antwort

    @app.post("/api/jarvis")
    async def jarvis_fragen(body: Satz, request: Request) -> dict[str, Any]:
        user = ctx.require(request, Capability.CONTROL)
        szenen = await endpunkt("/api/scenes", "GET")(request)
        try:
            ergebnis = await hub.jarvis.fragen(
                body.text,
                sprecher=user.name,
                raum=body.raum,
                entities=ctx.visible(user, hub.registry.all()),
                scenes=szenen,
                ausfuehren=ausfuehrer(user, request),
            )
        except HomePilotError as err:
            raise HTTPException(400, str(err)) from err
        ergebnis["gesprochen"] = False
        # Die Box, auf der die Antwort klingen soll, kommt vom Absender: Sie
        # geht durch dieselbe Prüfung wie eine Durchsage - ein Kind oder
        # Gast bekommt die Antwort in der App, aber nicht aus der Box.
        sprechen = (
            zugriff.urteil_durchsage(user, hub.registry.all(), [body.lautsprecher])
            if body.lautsprecher
            else None
        )
        if sprechen is not None and not sprechen.frei and sprechen.art != zugriff.TESTMODUS:
            ergebnis["sprechfehler"] = sprechen.satz
        elif sprechen is not None and sprechen.frei:
            try:
                await say.speak(
                    hub,
                    ergebnis["antwort"],
                    speakers=sprechen.ziele,
                    source=user_source(user.name),
                    limit=jarvis.ANTWORT_HOECHST,
                )
                ergebnis["gesprochen"] = True
            except HomePilotError as err:
                # Die Antwort steht trotzdem in der App: Eine Box, die
                # gerade nicht will, soll das Getane nicht verschlucken.
                ergebnis["sprechfehler"] = str(err)
        return ergebnis

    @app.put("/api/jarvis/schluessel")
    async def jarvis_schluessel(body: Schluessel, request: Request) -> dict[str, Any]:
        user = ctx.require(request, Capability.EDIT_CONFIG)
        wert = body.api_key.strip()
        if len(wert) < 20 or " " in wert:
            raise HTTPException(400, "Das sieht nicht nach einem Zugangsschlüssel aus.")
        hub.jarvis.schluessel_setzen(wert)
        log.info("%s hat den Zugangsschlüssel für Jarvis eingetragen", user.name)
        return {"eingerichtet": True}

    @app.delete("/api/jarvis/schluessel")
    async def jarvis_schluessel_weg(request: Request) -> dict[str, Any]:
        ctx.require(request, Capability.EDIT_CONFIG)
        hub.jarvis.schluessel_entfernen()
        return {"eingerichtet": hub.jarvis.eingerichtet()}

    @app.put("/api/jarvis/gewohnheiten")
    async def jarvis_gewohnheiten(body: Gewohnheiten, request: Request) -> dict[str, Any]:
        ctx.require(request, Capability.EDIT_CONFIG)
        hub.jarvis.gewohnheiten_setzen(body.text)
        return {"gewohnheiten": hub.jarvis.gewohnheiten()}
