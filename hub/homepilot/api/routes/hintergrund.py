"""Das Hintergrundbild der Startseite (Punkt 800): holen, setzen, entfernen.

Ein Bild fürs ganze Haus. Setzen und Entfernen darf, wer hier wohnt
(``edit_devices``, dieselbe Regel wie beim Zimmerfoto); ansehen jeder, der
angemeldet ist - die Startseite zeigt es ohnehin allen.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Request, Response

from ...core import hintergrundbild, raumbilder
from ...core.users import Capability
from ..context import ApiContext
from ..models import RaumbildRequest

log = logging.getLogger(__name__)


def register(app: FastAPI, ctx: ApiContext) -> None:
    hub = ctx.hub
    current_user = ctx.current_user
    require = ctx.require

    def ordner():
        return hintergrundbild.ordner(hub.config.data_file)

    @app.get("/api/hintergrund")
    async def hintergrund_stand(request: Request) -> dict[str, Any]:
        """Ob es ein Bild gibt und von wann - `stand` ist null, wenn nicht.

        Der Zeitstempel hängt in der App an der Bildadresse (siehe
        /api/hintergrund/image).
        """
        current_user(request)
        return {"stand": hintergrundbild.stand(ordner())}

    @app.get("/api/hintergrund/image")
    async def hintergrund_bild(request: Request) -> Response:
        """Das Bild selbst.

        Läuft über den Hub wie die Zimmerfotos, mit demselben Token in der
        Adresse - die App braucht keinen zweiten Weg zu kennen.
        """
        current_user(request)
        datei = hintergrundbild.pfad(ordner())
        if datei is None:
            raise HTTPException(status_code=404, detail="Kein Hintergrundbild gesetzt")
        try:
            inhalt = datei.read_bytes()
        except OSError as err:
            raise HTTPException(status_code=500, detail=f"Bild nicht lesbar: {err}") from err
        return Response(
            content=inhalt,
            media_type=hintergrundbild.medientyp(datei),
            # Ein Jahr, und das ohne Sorge: In der Adresse steht der
            # Zeitstempel des Bildes, ein neues Foto ist also eine neue Adresse.
            headers={"Cache-Control": "private, max-age=31536000, immutable"},
        )

    @app.put("/api/hintergrund")
    async def hintergrund_setzen(body: RaumbildRequest, request: Request) -> dict[str, Any]:
        """Das Bild setzen (ersetzt das bisherige)."""
        require(request, Capability.EDIT_DEVICES)
        folder = ordner()
        if folder is None:
            raise HTTPException(
                status_code=503,
                detail="Dieser Hub hat keine Datendatei - ein Bild braucht einen Ort.",
            )
        try:
            daten, suffix = raumbilder.entpacke(body.image)
        except raumbilder.BildFehler as err:
            raise HTTPException(status_code=400, detail=str(err)) from err
        try:
            hintergrundbild.schreiben(folder, daten, suffix)
        except OSError as err:
            raise HTTPException(
                status_code=500, detail=f"Bild liess sich nicht ablegen: {err}"
            ) from err
        log.info("Hintergrundbild gesetzt (%d KB)", len(daten) // 1000)
        return {"ok": True, "stand": hintergrundbild.stand(folder)}

    @app.delete("/api/hintergrund")
    async def hintergrund_entfernen(request: Request) -> dict[str, Any]:
        """Das Bild wieder entfernen - die Startseite fällt auf ihre Farbe zurück."""
        require(request, Capability.EDIT_DEVICES)
        weg = hintergrundbild.loeschen(ordner())
        if weg:
            log.info("Hintergrundbild entfernt")
        return {"ok": True, "removed": weg, "stand": hintergrundbild.stand(ordner())}
