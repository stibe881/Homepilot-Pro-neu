"""Google Home: die drei Türen für Google und die Routen für die App (Punkt 767).

Offen im Internet stehen genau diese drei Pfade - mehr gibt man im
Reverse Proxy nicht frei:

  /oauth/authorize   die Zustimmungsseite (Kopplungscode aus der App)
  /oauth/token       Google tauscht Code gegen Tokens
  /smarthome         SYNC, QUERY, EXECUTE, DISCONNECT

Was Google schaltet, schaltet es **als der Benutzer, der verknüpft hat**:
Jeder Befehl geht durch dieselbe Routen-Funktion wie ein Tipp auf die
Kachel, mit Freigaben, Sperren und Zugriffsprotokoll. Die Übersetzung in
Googles Schema steht in ``core/googlehome.py`` und weiss vom Hub nichts.

Jede Anfrage schreibt eine Zeile ``google_home schluessel=wert …`` ins
Log - beim Testen in Googles Konsole sucht man danach.
"""

from __future__ import annotations

import base64
import logging
import time
from typing import Any
from urllib.parse import parse_qs, urlencode

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from ...core import googlehome
from ...core import throttle as throttle_module
from ...core.googlehomedienst import OAuthFehler
from ...core.users import Capability
from .. import googleseite
from ..context import ApiContext
from ..models import CommandRequest

log = logging.getLogger("homepilot.google_home")


async def formular(request: Request) -> dict[str, str]:
    """Ein abgeschicktes Formular lesen - ohne Zusatzpaket.

    FastAPIs ``Form`` bräuchte ``python-multipart``; Google schickt aber
    schlicht ``application/x-www-form-urlencoded``, und das kann die
    Standardbibliothek.
    """
    roh = (await request.body()).decode("utf-8", "replace")
    return {name: werte[0] for name, werte in parse_qs(roh).items() if werte}


def register(app: FastAPI, ctx: ApiContext) -> None:
    hub = ctx.hub
    dienst = hub.googlehome

    def endpunkt(pfad: str, methode: str) -> Any:
        for route in app.routes:
            if getattr(route, "path", None) == pfad and methode in (
                getattr(route, "methods", None) or ()
            ):
                return route.endpoint
        raise RuntimeError(f"Die Route {pfad} fehlt.")

    def nur_eingerichtet() -> None:
        if not dienst.eingerichtet():
            # 404 und nicht 503: Solange nichts eingerichtet ist, gibt es
            # diese Türen nicht - auch nicht als Hinweis für Scanner.
            raise HTTPException(404, "Not Found")

    class HubHaus:
        """Das Haus für die Google-Schicht, mit den Rechten eines Benutzers."""

        def __init__(self, user: Any, request: Request) -> None:
            self.user = user
            self.request = request
            self._szenen: list[dict[str, Any]] = []

        async def vorbereiten(self) -> None:
            self._szenen = await endpunkt("/api/scenes", "GET")(self.request)

        def geraete(self) -> list[dict[str, Any]]:
            return ctx.visible(self.user, hub.registry.all())

        def szenen(self) -> list[dict[str, Any]]:
            return self._szenen

        async def befehl(self, entity_id: str, command: str, data: dict[str, Any]) -> dict[str, Any]:
            ergebnis = await endpunkt("/api/entities/{entity_id}/command", "POST")(
                entity_id, CommandRequest(command=command, data=data), self.request
            )
            return (ergebnis.get("entity") or {}).get("state") or {}

        async def szene(self, scene_id: str) -> None:
            await endpunkt("/api/scenes/{scene_id}/activate", "POST")(scene_id, self.request)

    # ── Die drei Türen ──────────────────────────────────────────────────

    def anfrage_pruefen(client_id: str, redirect_uri: str) -> str | None:
        """Der Grund, warum die Zustimmung nicht beginnen darf - sonst None."""
        if not dienst.client_stimmt(client_id):
            return "Diese Anfrage kommt nicht von der eingerichteten Google-Verknüpfung."
        if not googlehome.umleitung_erlaubt(redirect_uri, dienst.projekt()):
            return "Die Rücksprungadresse gehört nicht zu Google Home."
        return None

    @app.get("/oauth/authorize", response_class=HTMLResponse)
    async def google_zustimmung(
        request: Request,
        client_id: str = "",
        redirect_uri: str = "",
        state: str = "",
        response_type: str = "code",
    ) -> HTMLResponse:
        nur_eingerichtet()
        grund = anfrage_pruefen(client_id, redirect_uri)
        if grund is None and response_type != "code":
            grund = "Nur die Anmeldung mit Code wird unterstützt."
        if grund is not None:
            log.warning("google_home ereignis=zustimmung_abgelehnt grund=%r", grund)
            return HTMLResponse(googleseite.absage(grund), status_code=400)
        return HTMLResponse(googleseite.seite(client_id, redirect_uri, state))

    @app.post("/oauth/authorize")
    async def google_zustimmen(request: Request) -> Any:
        nur_eingerichtet()
        felder = await formular(request)
        client_id = felder.get("client_id", "")
        redirect_uri = felder.get("redirect_uri", "")
        state = felder.get("state", "")
        grund = anfrage_pruefen(client_id, redirect_uri)
        if grund is not None:
            return HTMLResponse(googleseite.absage(grund), status_code=400)
        # Acht Ziffern lassen sich durchprobieren - die Bremse des Hubs
        # zählt jeden falschen Code wie ein falsches Token.
        adresse = throttle_module.client_address(request)
        warten = ctx.throttle.blocked_for(adresse)
        if warten > 0:
            return HTMLResponse(
                googleseite.seite(
                    client_id, redirect_uri, state,
                    f"Zu viele Fehlversuche. In {round(warten)} Sekunden wieder.",
                ),
                status_code=429,
            )
        code = dienst.zustimmen(felder.get("kopplungscode", ""), redirect_uri)
        if code is None:
            ctx.throttle.failed(adresse)
            log.warning("google_home ereignis=kopplungscode_falsch adresse=%s", adresse)
            return HTMLResponse(
                googleseite.seite(
                    client_id, redirect_uri, state,
                    "Dieser Code stimmt nicht oder ist abgelaufen - in der App einen neuen holen.",
                ),
                status_code=400,
            )
        ctx.throttle.succeeded(adresse)
        return RedirectResponse(
            redirect_uri + "?" + urlencode({"code": code, "state": state}), status_code=302
        )

    @app.post("/oauth/token")
    async def google_token(request: Request) -> JSONResponse:
        nur_eingerichtet()
        felder = await formular(request)
        client_id = felder.get("client_id", "")
        secret = felder.get("client_secret", "")
        kopf = request.headers.get("authorization", "")
        if kopf.lower().startswith("basic "):
            # Beide Formen sind erlaubt (RFC 6749 §2.3.1); Google schickt
            # die Felder, andere Prüfwerkzeuge den Kopf.
            try:
                client_id, _, secret = base64.b64decode(kopf[6:]).decode("utf-8").partition(":")
            except ValueError:
                client_id = secret = ""
        art = felder.get("grant_type", "")
        try:
            if not dienst.client_stimmt(client_id, secret):
                raise OAuthFehler("invalid_client", 401)
            if art == "authorization_code":
                antwort = dienst.code_tauschen(felder.get("code", ""), felder.get("redirect_uri", ""))
            elif art == "refresh_token":
                antwort = dienst.auffrischen(felder.get("refresh_token", ""))
            else:
                raise OAuthFehler("unsupported_grant_type")
        except OAuthFehler as err:
            log.warning("google_home ereignis=token_abgelehnt art=%s fehler=%s", art or "-", err.fehler)
            return JSONResponse({"error": err.fehler}, status_code=err.status)
        log.info("google_home ereignis=token art=%s", art)
        return JSONResponse(antwort, headers={"Cache-Control": "no-store"})

    @app.post("/smarthome")
    async def google_smarthome(request: Request) -> JSONResponse:
        nur_eingerichtet()
        beginn = time.monotonic()
        kopf = request.headers.get("authorization", "")
        zugriff = kopf[7:].strip() if kopf.lower().startswith("bearer ") else ""
        name = dienst.benutzer_fuer(zugriff)
        user = hub.users.by_name(name) if name else None
        if user is None or not user.active() or not user.can(Capability.CONTROL):
            # 401 lässt Google das Token auffrischen; bleibt es dabei,
            # bietet die Google-Home-App «neu verknüpfen» an.
            log.warning("google_home ereignis=abgewiesen grund=token")
            return JSONResponse({"error": "invalid_token"}, status_code=401)
        try:
            anfrage = await request.json()
        except ValueError:
            return JSONResponse({"error": "invalid_request"}, status_code=400)
        if not isinstance(anfrage, dict):
            return JSONResponse({"error": "invalid_request"}, status_code=400)
        # Ab hier handelt die Anfrage als dieser Benutzer (server.py,
        # current_user) - für die Routen-Funktionen, die HubHaus aufruft.
        request.state.handelt_als = user
        haus = HubHaus(user, request)
        await haus.vorbereiten()
        absicht, antwort = await googlehome.erfuellen(anfrage, haus, f"homepilot-{user.name}")
        if absicht == "DISCONNECT":
            dienst.trennen(user.name)
        fehler = [
            f"{','.join(eintrag.get('ids', []))}:{eintrag.get('errorCode')}"
            for eintrag in (antwort.get("payload") or {}).get("commands", [])
            if eintrag.get("status") == "ERROR"
        ]
        log.log(
            logging.WARNING if fehler else logging.INFO,
            "google_home ereignis=anfrage absicht=%s request_id=%s benutzer=%s geraete=%d "
            "fehler=%s dauer_ms=%d",
            absicht,
            anfrage.get("requestId"),
            user.name,
            len((antwort.get("payload") or {}).get("devices") or [])
            or len((antwort.get("payload") or {}).get("commands") or []),
            ";".join(fehler) or "-",
            (time.monotonic() - beginn) * 1000,
        )
        return JSONResponse(antwort)

    # ── Für die App ─────────────────────────────────────────────────────

    @app.get("/api/googlehome")
    async def googlehome_stand(request: Request) -> dict[str, Any]:
        ctx.require(request, Capability.EDIT_CONFIG)
        return {
            "eingerichtet": dienst.eingerichtet(),
            "projekt": dienst.projekt(),
            "verknuepfungen": dienst.verknuepfungen(),
        }

    @app.post("/api/googlehome/code")
    async def googlehome_code(request: Request) -> dict[str, Any]:
        user = ctx.require(request, Capability.EDIT_CONFIG)
        if not dienst.eingerichtet():
            raise HTTPException(
                400,
                "Google Home ist im Hub noch nicht eingerichtet - GOOGLE_HOME_CLIENT_ID, "
                "GOOGLE_HOME_CLIENT_SECRET und GOOGLE_HOME_PROJECT_ID fehlen in der secrets.env "
                "(docs/google-home.md).",
            )
        return {"code": dienst.kopplungscode(user.name), "gueltig_sekunden": 600}

    @app.delete("/api/googlehome")
    async def googlehome_trennen(request: Request) -> dict[str, Any]:
        user = ctx.require(request, Capability.EDIT_CONFIG)
        anzahl = dienst.trennen()
        log.info("google_home ereignis=getrennt von=%s anzahl=%d", user.name, anzahl)
        return {"verknuepfungen": dienst.verknuepfungen()}
