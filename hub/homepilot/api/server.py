"""REST- und WebSocket-API für die App - hier nur noch das Gerüst.

Die Routen selbst liegen ein Modul je Sachgebiet unter routes/ (Punkt 16
der Werkbank); hier bleiben Authentifizierung, WebSocket und die
Auslieferung der Web-Fassung, weil alles drei an denselben Closures hängt.

Jeder Zugriff läuft über ein Benutzer-Token: Es bestimmt die Rolle und
damit, was jemand sehen und tun darf. Gäste bekommen bereits im Snapshot
und in den Live-Ereignissen nur die Geräte zu sehen, die für sie
freigegeben sind – filtern erst in der App wäre keine Einschränkung.

WebSocket-Protokoll (/ws):
  Server → Client:
    {"type": "snapshot", "entities": [...], "user": {...}, "rooms": [...]}
    {"type": "state_changed", "entity": {...}, "source": {...}, ...}
    {"type": "entity_added" | "entity_removed", ...}
    {"type": "family_changed", "collection": "shopping"}   # nur der Fingerzeig
    {"type": "result", "ok": false, "error": "...", "entity_id": "..."}
    {"type": "pong"}
  Client → Server:
    {"type": "ping"}
    {"type": "command", "entity_id": "...", "command": "...", "data": {...}}
"""

from __future__ import annotations

import asyncio
import logging
import os
import signal
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import (
    FastAPI,
    HTTPException,
    Request,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from ..core import say
from ..core import throttle as throttle_module
from ..core.hub import Hub
from ..core.source import as_source, user_source
from ..core.users import Capability, Role, User, Zugangsgrund
from . import invitepage  # noqa: F401 - Weiterleitung für bestehende Importe
from .context import ApiContext
from .routes import (
    alarm as routes_alarm,
)
from .routes import (
    androidtv as routes_androidtv,
)
from .routes import (
    auth as routes_auth,
)
from .routes import (
    automations as routes_automations,
)
from .routes import (
    beamer as routes_beamer,
)
from .routes import (
    brand as routes_brand,
)
from .routes import (
    dashboard as routes_dashboard,
)
from .routes import (
    diagnose as routes_diagnose,
)
from .routes import (
    einladungen as routes_einladungen,
)
from .routes import (
    entities as routes_entities,
)
from .routes import (
    family as routes_family,
)
from .routes import (
    funk as routes_funk,
)
from .routes import (
    googlehome as routes_googlehome,
)
from .routes import (
    grundriss as routes_grundriss,
)
from .routes import (
    haus as routes_haus,
)
from .routes import (
    haus3d as routes_haus3d,
)
from .routes import (
    hintergrund as routes_hintergrund,
)
from .routes import (
    huesync as routes_huesync,
)
from .routes import (
    jarvis as routes_jarvis,
)
from .routes import (
    konsolenzeit as routes_konsolenzeit,
)
from .routes import (
    lightgroups as routes_lightgroups,
)
from .routes import (
    medien as routes_medien,
)
from .routes import (
    nintendo as routes_nintendo,
)
from .routes import (
    passes as routes_passes,
)
from .routes import (
    personen as routes_personen,
)
from .routes import (
    playstation as routes_playstation,
)
from .routes import (
    prefs as routes_prefs,
)
from .routes import (
    push as routes_push,
)
from .routes import (
    radio as routes_radio,
)
from .routes import (
    raeume as routes_raeume,
)
from .routes import (
    rueckblick as routes_rueckblick,
)
from .routes import (
    system as routes_system,
)
from .routes import (
    users as routes_users,
)
from .routes import (
    verbindungen as routes_verbindungen,
)
from .unschreibbar import UnschreibbarWaechter

log = logging.getLogger(__name__)


#: So lange darf das geordnete Ende dauern, bevor der Prozess hart
#: beendet wird. Docker gibt beim «stop» zehn Sekunden - hier ist es
#: grosszügiger, weil niemand wartet: Wer den Knopf drückt, sieht die
#: App ohnehin erst wieder, wenn der neue Prozess antwortet.
NOTHALT_SEKUNDEN = 20.0


def _exit_for_restart() -> None:
    """Den Prozess geordnet beenden – der Prozessmanager (Docker, systemd)
    startet neu. In Tests wird diese Funktion ersetzt.

    Punkt 590 der Werkbank: Hier stand ``os._exit(0)``. Das übersprang
    ``hub.stop()`` - kein Vermerk «beendet», kein Weglegen des Log-Rings,
    kein ``data.flush()``. Der nächste Start fand den liegengebliebenen
    Vermerk «läuft», hielt den Neustart für einen Stromausfall, und der
    Ablauf «Nach Stromausfall» räumte am Nachmittag das Haus ab - nach
    einem Tipp auf «Neustart».

    Deshalb SIGTERM an den eigenen Prozess: uvicorn fängt es im
    Hauptfaden, schliesst die Verbindungen und fährt die Anwendung über
    den lifespan herunter - also durch ``hub.stop()``, genau wie bei
    ``docker stop``. Bleibt das hängen (eine Anbindung, die beim Abbau
    nicht antwortet), beendet der Wächterfaden den Prozess nach
    ``NOTHALT_SEKUNDEN`` trotzdem - als Daemon, damit er den regulären
    Ausgang nicht selbst aufhält.
    """
    nothalt = threading.Timer(NOTHALT_SEKUNDEN, os._exit, args=(0,))
    nothalt.daemon = True
    nothalt.start()
    os.kill(os.getpid(), signal.SIGTERM)



def create_app(hub: Hub) -> FastAPI:
    # Eine Bremse je Hub-Instanz, nicht global: Tests sollen sich nicht
    # gegenseitig aussperren.
    throttle = throttle_module.Throttle()
    # Wessen X-Forwarded-For zählt (Punkt 591 der Werkbank) - für alle
    # Routen, die client_address() rufen.
    throttle_module.vertraute_proxys_setzen(hub.config.api.trusted_proxies)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        await hub.start()
        yield
        await hub.stop()

    app = FastAPI(title="HomePilot", lifespan=lifespan)

    # Zuerst hinzugefügt heisst innerste Schicht: Die Abweisung (422) läuft so noch durch
    # die CORS-Schicht darüber, und der Browser darf den Satz lesen.
    app.add_middleware(UnschreibbarWaechter)

    # Ohne das blockiert der Browser jeden REST-Aufruf der Web-Fassung der
    # App, weil sie unter einer anderen Adresse läuft als der Hub. Die App
    # authentifiziert sich per Bearer-Token und nicht über Cookies – deshalb
    # bringt eine fremde Seite hier nichts zustande, auch wenn sie darf.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=hub.config.api.cors_origins,
        # Nur was die App wirklich schickt. Vorher stand hier zweimal «*» -
        # im eigenen Netz belanglos, aber sobald der Hub von aussen
        # erreichbar ist, ist das unnötig weit offen. Die Herkunft war
        # schon einstellbar, der Rest nicht.
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    # ── Authentifizierung ──────────────────────────────────────────────────

    def token_from(request: Request) -> str | None:
        header = request.headers.get("authorization", "")
        if header:
            return header.removeprefix("Bearer ").strip()
        return request.query_params.get("token")

    def resolve_token(token: str | None) -> User | None:
        """Wer gehört zu diesem Token? – für HTTP und WebSocket dieselbe Antwort.

        Zwei Arten von Token führen zum selben Benutzer: das feste aus der
        Konfiguration (QR-Code, Kurzbefehle, NFC) und die Sitzung aus der
        Anmeldung mit E-Mail und Passwort. Bewusst an einer Stelle: Stünde
        die Auflösung zweimal im Code, hinge irgendwann eine der beiden
        zurück – und dann kommt man zwar durch die Anmeldung, aber der
        Zustandskanal bleibt zu.

        Liefert den Inhaber auch dann, wenn er gerade nicht hereindarf
        (Punkt 624 der Werkbank): Ob es «Ungültiges Token» heisst oder
        «ab 07:00 wieder», entscheidet ``zugangsgrund()`` danach.
        """
        user = hub.users.by_token(token, active_only=False)
        if user is not None:
            return user
        kennung = hub.sessions.identity(token or "")
        if kennung is None:
            return None
        name, email = kennung
        user = hub.users.by_name(name)
        if user is None and email:
            # Zweiter Weg über die Adresse: Wer sich umbenennt - «Stefan»
            # zu «stibe» -, verlor sonst schlagartig jede Sitzung auf jedem
            # Gerät und stand vor seinem eigenen Haus. Die Adresse bleibt
            # bei einer Umbenennung dieselbe, und die Anmeldung geht
            # ohnehin über sie (routes/auth.py).
            user = hub.users.by_email(email)
            if user is not None:
                log.warning(
                    "Sitzung von '%s' läuft jetzt auf '%s' - umbenannt.",
                    name,
                    user.name,
                )
                hub.sessions.rename(name, user.name)
        if user is None:
            # Weder Name noch Adresse führen irgendwohin. Ins Protokoll,
            # sonst rätselt man an einem «Ungültiges Token», das nach
            # einer Umbenennung plötzlich überall steht.
            log.warning(
                "Sitzung von '%s' zeigt ins Leere - umbenannt oder gelöscht?", name
            )
            return None
        return user

    def fenster_zu(user: User | None) -> Zugangsgrund | None:
        """Der Grund, wenn nur die Uhr dagegen ist (Punkt 624 der Werkbank).

        Gesperrt und abgelaufen bleiben «Ungültiges Token»: Da ist der
        Zugang weg. Das Zeitfenster dagegen ist eine Pause mit bekanntem
        Ende, und die App soll sie als solche zeigen.
        """
        if user is None:
            return None
        grund = user.zugangsgrund()
        return grund if grund is not None and grund.art == "fenster_zu" else None

    def current_user(request: Request) -> User:
        # Google Home handelt für einen Bewohner (Punkt 767): Die Route
        # hat das Token von Google geprüft und den Benutzer an die Anfrage
        # gehängt. ``request.state`` füllt nur der Hub selbst - von aussen
        # lässt sich dort nichts hineinschreiben.
        vertreten = getattr(request.state, "handelt_als", None)
        if isinstance(vertreten, User) and vertreten.active():
            return vertreten
        # Sobald der Hub von aussen erreichbar ist, klopfen Scanner an.
        # Die Bremse zählt nur Fehlversuche – wer ein gültiges Token hat,
        # darf so oft, wie er will.
        address = throttle_module.client_address(request)
        waiting = throttle.blocked_for(address)
        if waiting > 0:
            raise HTTPException(
                status_code=429,
                detail=f"Zu viele Fehlversuche. In {round(waiting)} Sekunden wieder.",
                headers={"Retry-After": str(round(waiting))},
            )
        token = token_from(request)
        user = resolve_token(token)
        grund = fenster_zu(user)
        if grund is not None:
            # Ein gültiges Token zur falschen Stunde ist kein Fehlversuch -
            # die Bremse zählt es nicht. Die App liest ``gilt_ab`` und
            # verbindet erst dann wieder.
            raise HTTPException(status_code=403, detail=grund.as_dict())
        if user is not None and not user.active():
            user = None
        if user is None:
            # Mit Fingerabdruck: Dasselbe untaugliche Token noch einmal ist
            # kein Rateversuch, sondern eine App, die von ihrer abgelaufenen
            # Sitzung nichts weiss - und die fragt im Takt weiter, bis die
            # Adresse gesperrt ist. Dann kommt auch die Anmeldemaske nicht
            # mehr durch (core/throttle.py).
            gesperrt = throttle.failed(
                address, kennung=throttle_module.fingerabdruck(token or "")
            )
            if gesperrt:
                log.warning(
                    "%s gesperrt: zu viele ungültige Tokens", address
                )
            raise HTTPException(status_code=401, detail="Ungültiges Token")
        throttle.succeeded(address)
        return user

    def require(request: Request, capability: str) -> User:
        user = current_user(request)
        if not user.can(capability):
            raise HTTPException(
                status_code=403,
                detail=f"Rolle '{user.role}' darf das nicht",
            )
        return user

    def user_payload(user: User) -> dict[str, Any]:
        """Benutzer samt Berechtigungen – die App richtet ihre Navigation danach."""
        return {
            **user.as_dict(),
            "capabilities": sorted(
                capability
                for capability in vars(Capability).values()
                if isinstance(capability, str)
                and not capability.startswith("_")
                and user.can(capability)
            ),
        }

    def visible(user: User, entities) -> list[dict[str, Any]]:
        return [
            entity.as_dict()
            for entity in entities
            if user.may_see(entity.id, entity.kind, entity.integration, entity.room)
        ]

    def _user_name(request: Request) -> str:
        """Wer gerade handelt – für Papierkorb und Protokoll."""
        try:
            return current_user(request).name
        except HTTPException:
            return "?"

    # Die Sachgebiete hängen ihre Routen selbst an (Punkt 16 der
    # Werkbank): eine Datei je Gebiet statt 3800 Zeilen am Stück. Der
    # Kontext reicht die Closures weiter, die alle teilen.
    ctx = ApiContext(
        hub=hub,
        throttle=throttle,
        current_user=current_user,
        require=require,
        user_payload=user_payload,
        visible=visible,
        user_name=_user_name,
        token_from=token_from,
        resolve_token=resolve_token,
        fenster_zu=fenster_zu,
    )
    for register in (
        routes_system.register,
        routes_entities.register,
        routes_automations.register,
        routes_haus.register,
        routes_push.register,
        routes_prefs.register,
        routes_alarm.register,
        routes_brand.register,
        routes_users.register,
        routes_family.register,
        routes_auth.register,
        routes_lightgroups.register,
        routes_passes.register,
        routes_dashboard.register,
        routes_grundriss.register,
        routes_radio.register,
        routes_einladungen.register,
        routes_personen.register,
        routes_medien.register,
        routes_raeume.register,
        routes_hintergrund.register,
        routes_rueckblick.register,
        routes_verbindungen.register,
        routes_funk.register,
        routes_androidtv.register,
        routes_playstation.register,
        routes_konsolenzeit.register,
        routes_beamer.register,
        routes_huesync.register,
        routes_jarvis.register,
        routes_googlehome.register,
        routes_nintendo.register,
        routes_diagnose.register,
        routes_haus3d.register,
    ):
        register(app, ctx)

    # ── Allgemeines ────────────────────────────────────────────────────────

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {"ok": True, "entities": len(hub.registry.all())}

    @app.get("/api/me")
    async def me(request: Request) -> dict[str, Any]:
        """Wer bin ich und was darf ich – die App richtet ihre Ansicht danach."""
        user = current_user(request)
        # Hier lernt der Hub seine Adresse, wenn der Besitzer die App im
        # Heimnetz öffnet: Klingelton, Heimgruss und der Countdown der
        # Alarmanlage sprechen später ohne Anfrage und brauchen sie. Nur der
        # Besitzer, nur eine taugliche Adresse (`say.adresse_lernen`) - jede
        # andere Rolle und jeder fremde Host-Kopf lernt hier nichts.
        say.adresse_lernen(hub, user, str(request.base_url))
        return user_payload(user)

    @app.get("/api/system/status")
    async def system_status(request: Request) -> dict[str, Any]:
        require(request, Capability.VIEW_SYSTEM)
        return hub.status()

    # ── WebSocket ──────────────────────────────────────────────────────────

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        header = websocket.headers.get("authorization", "")
        token = (
            websocket.query_params.get("token") or header.removeprefix("Bearer ").strip()
        )
        # Dieselbe Bremse wie bei current_user() (Punkt 591 der
        # Werkbank): Wer über /ws rät, wurde vorher nie gesperrt, während
        # /api/* nach zehn Versuchen dichtmachte. Die Adresse einmal
        # bestimmen - sie geht auch ins Zugriffsprotokoll von Türe und
        # Alarm, das über diesen Weg bisher gar keine bekam.
        address = throttle_module.client_address(websocket)
        waiting = throttle.blocked_for(address)
        if waiting > 0:
            await websocket.accept()
            await websocket.close(code=4429, reason=str(round(waiting)))
            return
        user = resolve_token(token)
        grund = fenster_zu(user)
        if grund is not None and grund.gilt_ab is not None:
            # Punkt 624 der Werkbank: Zeitfenster zu heisst Pause, nicht
            # Rauswurf. Im Grund steht, ab wann es weitergeht - die App
            # zeigt «Gute Nacht» und verbindet erst dann wieder.
            await websocket.accept()
            await websocket.close(
                code=4403, reason=grund.gilt_ab.isoformat(timespec="minutes")
            )
            return
        if user is None or not user.active():
            # Mit Fingerabdruck wie bei current_user(): Dasselbe tote
            # Token im Takt ist kein Rateversuch (core/throttle.py).
            gesperrt = throttle.failed(
                address, kennung=throttle_module.fingerabdruck(token or "")
            )
            if gesperrt:
                log.warning("%s gesperrt: zu viele ungültige Tokens am WebSocket", address)
            # Erst annehmen, dann schliessen (Punkt 579 der Werkbank):
            # Ein close() vor dem accept() beantwortet der Server als
            # HTTP 403 - der Handschlag scheitert, und die App sieht
            # Code 1006 «abgebrochen» statt 4401. Genau darum hielt sich
            # ein hinausgeworfenes Gerät für «ohne Netz» und klopfte
            # im Sekundentakt weiter an.
            await websocket.accept()
            await websocket.close(code=4401, reason="Ungültiges Token")
            return
        throttle.succeeded(address)

        await websocket.accept()
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()

        def forward(event_type: str, data: dict[str, Any]) -> None:
            # Familien-Ereignisse gelten nur für Rollen, die die Listen
            # auch abrufen dürfen - dieselbe Regel wie in family_user().
            if event_type == "family_changed" and (
                user.role == Role.GUEST and "familie" not in user.features
            ):
                return
            if event_type == "beamer_changed" and user.role == Role.GUEST:
                return
            entity = data.get("entity")
            if entity and not user.may_see(
                entity["id"],
                entity["kind"],
                entity.get("integration", ""),
                entity.get("room"),
            ):
                return
            queue.put_nowait({"type": event_type, **data})

        unsubscribers = [
            hub.bus.subscribe("state_changed", forward),
            hub.bus.subscribe("entity_added", forward),
            hub.bus.subscribe("entity_removed", forward),
            # Nur der Fingerzeig «Liste X hat sich geändert» - die App holt
            # die Daten selbst, statt im Minutentakt zu fragen.
            hub.bus.subscribe("family_changed", forward),
            # Dasselbe für den Beamer (Punkt 749): Zwei Telefone am selben
            # Regler sollen dieselbe Stellung zeigen.
            hub.bus.subscribe("beamer_changed", forward),
        ]

        async def sender() -> None:
            while True:
                message = await queue.get()
                await websocket.send_json(message)

        await websocket.send_json(
            {
                "type": "snapshot",
                "entities": visible(user, hub.registry.all()),
                "user": user_payload(user),
                # Raum-Reihenfolge (config.yaml zuerst, dann per App
                # zugewiesene): Die App sortiert ihre Reiter danach statt
                # alphabetisch und bietet sie zur Zuweisung an.
                "rooms": hub.known_rooms(),
            }
        )
        sender_task = asyncio.create_task(sender())
        try:
            while True:
                message = await websocket.receive_json()
                mtype = message.get("type")
                if mtype == "ping":
                    queue.put_nowait({"type": "pong"})
                elif mtype == "command":
                    entity_id = message.get("entity_id", "")
                    entity = hub.registry.get(entity_id)
                    if not user.can(Capability.CONTROL) or (
                        entity is not None
                        and not user.may_see(
                            entity.id, entity.kind, entity.integration, entity.room
                        )
                    ):
                        queue.put_nowait(
                            {
                                "type": "result",
                                "ok": False,
                                "entity_id": entity_id,
                                "error": "Dafür fehlt dir die Berechtigung",
                            }
                        )
                        continue
                    try:
                        # Die Entität ist oben schon geholt - nur festhalten,
                        # wer hier was ausgelöst hat, und von wo: Türe und
                        # Alarm über den WebSocket hatten im Protokoll
                        # bisher keine Adresse, nur der REST-Weg reichte
                        # sie mit (Punkt 591 der Werkbank).
                        if entity is not None:
                            hub.audit.record(
                                user.name, entity, message.get("command", ""), address
                            )
                        with as_source(user_source(user.name)):
                            await hub.integrations.dispatch_command(
                                entity_id,
                                message.get("command", ""),
                                message.get("data") or {},
                            )
                        queue.put_nowait(
                            {"type": "result", "ok": True, "entity_id": entity_id}
                        )
                    except Exception as err:
                        queue.put_nowait(
                            {
                                "type": "result",
                                "ok": False,
                                "entity_id": entity_id,
                                "error": str(err),
                            }
                        )
        except WebSocketDisconnect:
            pass
        finally:
            for unsubscribe in unsubscribers:
                unsubscribe()
            sender_task.cancel()

    _serve_web(app, hub)
    return app


def _serve_web(app: FastAPI, hub: Hub) -> None:
    """Die gebaute Web-Fassung der App unter «/» ausliefern.

    Ganz am Ende eingehängt und deshalb hinter allen Routen: Ein Mount auf
    «/» würde sonst die Schnittstelle überdecken.

    Ohne Ordner passiert nichts – der Hub bleibt dann reine Schnittstelle,
    so wie bisher.
    """
    root = hub.config.web_root
    if not root:
        return
    folder = Path(root)
    if not (folder / "index.html").exists():
        log.warning(
            "web_root %s enthält keine index.html – die Web-Fassung wird "
            "nicht ausgeliefert. Gebaut wird sie mit «npx expo export "
            "--platform web» im Ordner app/.",
            folder,
        )
        return
    # html=True liefert index.html für «/» aus.
    app.mount("/", WebStatics(directory=str(folder), html=True), name="web")
    log.info("Web-Fassung der App wird aus %s ausgeliefert", folder)


class WebStatics(StaticFiles):
    """StaticFiles mit passenden Cache-Regeln für eine Expo-Web-App.

    Ohne sie hält der Browser - besonders die Homescreen-Fassung auf dem
    iPhone - die index.html fest und zeigt wochenlang das alte Bundle:
    Neue Funktionen «fehlen» dann im Web, obwohl der Hub sie längst
    ausliefert. Die HTML-Datei muss deshalb bei jedem Öffnen nachgefragt
    werden (no-cache heisst: nachfragen, 304 genügt). Die Bundles unter
    _expo/ tragen einen Hash im Namen - die dürfen ewig im Cache bleiben,
    ein neues Bundle hat einen neuen Namen.
    """

    def file_response(self, *args: Any, **kwargs: Any):
        response = super().file_response(*args, **kwargs)
        path = str(getattr(response, "path", "")).replace("\\", "/")
        if path.endswith((".html", "version.json")):
            response.headers["Cache-Control"] = "no-cache"
        elif "/_expo/" in path:
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response
