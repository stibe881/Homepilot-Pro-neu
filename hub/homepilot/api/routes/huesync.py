"""Eine Hue Sync Box aus der App koppeln (Punkt 751 der Werkbank).

Bisher brauchte eine Sync Box drei Dinge, die niemand im Wohnzimmer zur
Hand hat: ein Terminal für ``curl``, die ``secrets.env`` für den Zugang und
einen Neustart des Hubs. Als eine zweite Box ins Büro kam, war die Frage
schlicht: «Wie füge ich diese hinzu?»

Jetzt: Adresse eintragen, «Koppeln», den Knopf an der Box drei Sekunden
halten. Der Hub fragt eine halbe Minute lang nach, bis die Box den Zugang
herausgibt, legt ihn neben die Datendatei und die Kachel gleich an.

Koppeln und Entfernen darf, wer die Konfiguration ändern darf - es ist
Einrichtung, kein Alltag. Bedient wird die Box danach wie jede Kachel.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

from ...core import verbindungen
from ...core.errors import HomePilotError
from ...core.users import Capability
from ..context import ApiContext

log = logging.getLogger(__name__)


class Koppeln(BaseModel):
    host: str
    name: str = ""


def register(app: FastAPI, ctx: ApiContext) -> None:
    hub = ctx.hub

    def dienst() -> Any:
        service = hub.integrations.get("hue_sync")
        if service is None:
            # Ohne Eintrag läuft die Integration nicht - und zur Laufzeit
            # lädt der Hub keine nach. Der Satz sagt, was zu tun ist.
            raise HTTPException(
                503,
                "Die Hue-Sync-Integration läuft nicht. In der config.yaml unter «integrations» "
                "die Zeile «- integration: hue_sync» ergänzen und den Hub neu starten - "
                "danach lassen sich Boxen hier koppeln.",
            )
        return service

    @app.get("/api/huesync")
    async def huesync_liste(request: Request) -> dict[str, Any]:
        ctx.require(request, Capability.EDIT_CONFIG)
        service: Any = hub.integrations.get("hue_sync")
        return {"geladen": service is not None, "boxen": service.boxen() if service else []}

    @app.get("/api/huesync/roh")
    async def huesync_roh(request: Request) -> dict[str, Any]:
        """Was jede Box von sich sagt, unbearbeitet - für ``homepilot.synccheck``."""
        ctx.require(request, Capability.EDIT_CONFIG)
        return {"boxen": await dienst().roh()}

    @app.post("/api/huesync/koppeln")
    async def huesync_koppeln(body: Koppeln, request: Request) -> dict[str, Any]:
        user = ctx.require(request, Capability.EDIT_CONFIG)
        host = body.host.strip()
        if not verbindungen.gueltiger_host(host):
            raise HTTPException(400, "Das ist keine Adresse - etwa 192.168.1.26.")
        try:
            box = await dienst().koppeln(host, body.name)
        except HomePilotError as err:
            raise HTTPException(400, str(err)) from err
        log.info("%s hat die Sync Box %s gekoppelt", getattr(user, "name", "?"), host)
        return {"box": box, "boxen": dienst().boxen()}

    @app.delete("/api/huesync/{host}")
    async def huesync_entfernen(host: str, request: Request) -> dict[str, Any]:
        ctx.require(request, Capability.EDIT_CONFIG)
        entfernt = await dienst().entfernen(host)
        if not entfernt:
            raise HTTPException(
                400,
                "Diese Box lässt sich hier nicht entfernen - sie steht in der config.yaml "
                "oder ist nicht bekannt.",
            )
        return {"boxen": dienst().boxen()}
