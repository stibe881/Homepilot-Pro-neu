"""Entitäten: Zustand, Befehle, Raum/Meta, Kamera (Bild, Strom, Ereignisse), Verlauf, Ersetzen.

Herausgelöst aus server.py (Punkt 16 der Werkbank): eine Datei je
Sachgebiet statt 3800 Zeilen am Stück. Die Routen selbst sind unverändert
- register() bekommt app und den geteilten Kontext (ctx) und hängt sie an.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from fastapi import (
    FastAPI,
    HTTPException,
    Request,
    Response,
)

from ...core import (
    batterie,
    batterieprognose,
    cliparchiv,
    kurzverlauf,
    spaeter,
    widgetkarten,
    zugriff,
)
from ...core import replace as replace_module
from ...core import streams as streams_modul
from ...core import throttle as throttle_module
from ...core.errors import HomePilotError, UnknownEntityError, UnsupportedCommandError
from ...core.source import as_source, user_source
from ...core.streams import (
    SEGMENT_NAME,
    StreamError,
    apple_player,
    apple_schnell,
    hat_echtes_haeppchen,
    ohne_luecken,
    rewrite_playlist,
    start_rueckstand,
    strip_low_latency,
)
from ...core.users import Capability
from ..context import ApiContext
from ..models import (
    CommandRequest,
    ErinnerungRequest,
    MetaRequest,
    RoomRequest,
)

log = logging.getLogger(__name__)

def teilbereich(header: str | None, groesse: int) -> tuple[int, int] | None:
    """Einen Range-Header auslegen (rein, testbar).

    Nur der erste Bereich zählt - mehr fragt kein Videoplayer, und wer es
    doch tut, bekommt eben den ersten. Unsinnige Angaben ergeben None,
    also die ganze Datei: lieber vollständig als ein 416 für einen
    Player, der danach einfach schwarz bliebe.
    """
    if not header or not header.startswith("bytes=") or groesse <= 0:
        return None
    roh = header[len("bytes=") :].split(",")[0].strip()
    von_text, _, bis_text = roh.partition("-")
    try:
        if von_text == "":
            # Suffix-Form: die letzten N Bytes.
            letzte = int(bis_text)
            if letzte <= 0:
                return None
            return max(0, groesse - letzte), groesse - 1
        von = int(von_text)
        bis = int(bis_text) if bis_text else groesse - 1
    except ValueError:
        return None
    if von < 0 or von >= groesse or bis < von:
        return None
    return von, min(bis, groesse - 1)


def register(app: FastAPI, ctx: ApiContext) -> None:
    hub = ctx.hub
    current_user = ctx.current_user
    require = ctx.require
    visible = ctx.visible

    def bild_entity_oder_404(user: Any, entity_id: str) -> Any:
        """Das Gerät, von dem diese Person ein Bild bekommen darf - oder 404.

        Eine Funktion für Standbild, Aufnahme und Livebild (Punkt 783):
        Sichtbarkeit wie bei jedem Gerät, dazu der Entscheid, dass das
        Probierkonto keine Kamerabilder sieht. Unsichtbar und gesperrt
        antworten mit demselben Statuscode; nur der Satz sagt dem
        Probierkonto, woran es liegt."""
        entity = hub.registry.get(entity_id)
        urteil = zugriff.urteil_kamerabild(user, entity, entity_id)
        if entity is None or not urteil.frei:
            raise HTTPException(status_code=urteil.status, detail=urteil.satz)
        return entity

    @app.get("/api/entities/{entity_id}/events")
    async def camera_events(
        entity_id: str, request: Request, hours: int = 24
    ) -> dict[str, Any]:
        """Zeitleiste einer Kamera: Bewegungen und Klingeln der letzten Stunden.

        «Letzte Bewegung um 16:45» beantwortet nur die halbe Frage – man
        will wissen, was über den Tag los war. Kann die Integration das
        nicht, kommt eine leere Liste statt eines Fehlers.
        """
        user = current_user(request)
        entity = hub.registry.get(entity_id)
        if entity is None or not user.may_see(entity.id, entity.kind, entity.integration, entity.room):
            raise HTTPException(status_code=404, detail=f"Unbekannte Entität: {entity_id}")
        service = hub.integrations.get(entity.integration)
        getter = getattr(service, "events", None)
        # Kann diese Integration auch Aufnahmen liefern? Die App macht die
        # Kacheln der Zeitleiste nur dann antippbar - ein Knopf, der immer
        # «keine Aufnahme» sagt, ist keiner.
        clips = callable(getattr(service, "clip", None))
        if not callable(getter):
            return {"events": [], "supported": False, "clips": False}
        try:
            events = await getter(entity, hours=max(1, min(72, hours)))
        except Exception as err:
            log.debug("Ereignisse von %s nicht abrufbar: %s", entity_id, err)
            return {"events": [], "supported": True, "clips": clips}
        return {"events": events, "supported": True, "clips": clips}

    # ── Entitäten ──────────────────────────────────────────────────────────

    @app.get("/api/entities")
    async def list_entities(request: Request) -> list[dict[str, Any]]:
        user = current_user(request)
        return visible(user, hub.registry.all())

    # ── Verwaiste Gerätedaten (Punkt 83 der Werkbank) ─────────────────────

    @app.get("/api/entities/orphans")
    async def list_orphans(request: Request) -> dict[str, Any]:
        """Kennungen in Raum- und Meta-Zuordnung, deren Gerät es nicht mehr
        gibt, obwohl seine Integration läuft. Kein Leck, aber Ballast -
        und die Liste zeigt, was ein Aufräumen entfernen würde."""
        require(request, Capability.EDIT_CONFIG)
        known = {entity.id for entity in hub.registry.all()}
        loaded = set(hub.integrations.loaded)
        return {
            "rooms": replace_module.stale_entity_rows(
                hub.data.get("entity_rooms"), known, loaded
            ),
            "meta": replace_module.stale_entity_rows(
                hub.data.get("entity_meta"), known, loaded
            ),
        }

    @app.post("/api/entities/orphans/cleanup")
    async def cleanup_orphans(request: Request) -> dict[str, Any]:
        """Die verwaisten Einträge entfernen - bewusst nur auf Knopfdruck:
        Automatisch beim Start hiesse, die Daten einer Integration
        wegzuwerfen, die bloss heute nicht hochkam."""
        user = require(request, Capability.EDIT_CONFIG)
        known = {entity.id for entity in hub.registry.all()}
        loaded = set(hub.integrations.loaded)
        entfernt: dict[str, int] = {}
        for key in ("entity_rooms", "entity_meta"):
            rows = hub.data.get(key)
            weg = set(replace_module.stale_entity_rows(rows, known, loaded))
            if weg:
                hub.data.set(
                    key, [row for row in rows if row.get("entity_id") not in weg]
                )
                entfernt[key] = len(weg)
        if entfernt:
            log.info("%s hat verwaiste Gerätedaten entfernt: %s", user.name, entfernt)
        return {"ok": True, "removed": entfernt}

    @app.get("/api/entities/{entity_id}")
    async def get_entity(entity_id: str, request: Request) -> dict[str, Any]:
        user = current_user(request)
        entity = hub.registry.get(entity_id)
        if entity is None or not user.may_see(entity.id, entity.kind, entity.integration, entity.room):
            raise HTTPException(status_code=404, detail=f"Unbekannte Entität: {entity_id}")
        return entity.as_dict()

    @app.post("/api/entities/{entity_id}/command")
    async def run_command(
        entity_id: str, body: CommandRequest, request: Request
    ) -> dict[str, Any]:
        user = require(request, Capability.CONTROL)
        entity = hub.registry.get(entity_id)
        # Sichtbar? Darf ein Kind das schalten? Probierkonto? Die Antwort
        # steht in core/zugriff.py und gilt für jeden Weg zum Gerät, nicht
        # nur für diesen (Punkt 783): Durchsage, Ausblenden, Umzug,
        # Schlummer und die Kamerabilder fragen dieselbe Funktion.
        #
        # Was ein Kind nie schaltet (Punkt 497 der Werkbank): Türschloss
        # und Alarmanlage. Die Kinder-Ansicht bietet beides nicht an -
        # aber das ist ein Bildschirm und keine Regel, und wer die
        # Adresse kennt, kommt daran vorbei. Sehen darf es beides
        # weiterhin; «ist abgeschlossen?» beruhigt.
        urteil = zugriff.urteil_steuern(user, entity, entity_id)
        if entity is None or urteil.art in (zugriff.UNSICHTBAR, zugriff.VERBOTEN):
            raise HTTPException(status_code=urteil.status, detail=urteil.satz)
        hub.audit.record(
            user.name,
            entity,
            f"{body.command} (Testmodus)" if user.sandbox else body.command,
            throttle_module.client_address(request),
        )
        if urteil.art == zugriff.TESTMODUS:
            # Punkt 665 der Werkbank: Der Befehl kommt an - Rückmeldung,
            # Zugriffsprotokoll, alles wie sonst -, geht aber nie an die
            # Integration. Kein Zustand wird vorgetäuscht: Wer schaltet,
            # sieht schlicht keine Änderung an der Kachel, und genau das
            # ist der Testmodus - kein Haus, das lügt.
            return {"ok": True, "entity": entity.as_dict(), "sandbox": True}
        daten = body.data
        if user.shared and entity.integration == "alarm":
            # Am Wandtablet ist die PIN auch über die Kachel auf der
            # Startseite Pflicht. Ohne das hier führte der Weg über den
            # Alarm-Bildschirm durch die PIN, der kurze Weg daneben
            # vorbei - und der kurze Weg ist der, den man nimmt.
            daten = {**(body.data or {}), "require_pin": True}
        try:
            with as_source(user_source(user.name)):
                # Szenen einer Integration (Hue) gehen über die
                # Szenen-Verwaltung: Die Bridge kann eine Szene nur
                # aufrufen, das Zurücknehmen beim zweiten Druck merkt
                # sich der Hub selbst (core/scenes.py, fremde_szene).
                if (
                    body.command == "activate"
                    and str(getattr(entity.kind, "value", entity.kind)) == "scene"
                    and entity.state.get("lights")
                ):
                    await hub.scenes.fremde_szene(entity)
                    entity = hub.registry.get(entity_id) or entity
                else:
                    entity = await hub.integrations.dispatch_command(
                        entity_id, body.command, daten
                    )
        except UnknownEntityError as err:
            raise HTTPException(status_code=404, detail=str(err)) from err
        except UnsupportedCommandError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err
        except HomePilotError as err:
            raise HTTPException(status_code=500, detail=str(err)) from err
        return {"ok": True, "entity": entity.as_dict()}

    @app.put("/api/entities/{entity_id}/room")
    async def set_entity_room(
        entity_id: str, body: RoomRequest, request: Request
    ) -> dict[str, Any]:
        """Raumzuordnung einer Entität in der App setzen (oder mit null lösen).

        Bleibt in der homepilot-data.json erhalten und hat Vorrang vor der
        config.yaml – so ordnet man Geräte den Räumen zu, ohne die Datei
        anzufassen. EDIT_DEVICES statt EDIT_CONFIG: Das ist Einrichten der
        Ansicht, nicht der Anlage - auch Mitbewohner dürfen es.

        Ein Gerät darf in mehreren Zimmern zählen (Punkt 539): `rooms`
        nennt sie alle, `room` den Standort. Kommt nur `room`, gilt genau
        dieses eine - eine ältere App soll keine Mehrfachzuordnung
        löschen, von der sie nichts weiss, und schickt darum `rooms` gar
        nicht mit."""
        user = require(request, Capability.EDIT_DEVICES)
        entity = hub.registry.get(entity_id)
        if entity is None:
            raise HTTPException(status_code=404, detail=f"Unbekannte Entität: {entity_id}")
        if body.rooms is not None:
            zimmer = [name for name in body.rooms if name]
        else:
            zimmer = [body.room] if body.room else []
        await hub.set_entity_room(entity_id, zimmer)
        if not zimmer:
            was = "aus dem Raum genommen"
        elif len(zimmer) == 1:
            was = f"in den Raum «{zimmer[0]}» gelegt"
        else:
            was = "den Räumen " + ", ".join(f"«{name}»" for name in zimmer) + " zugewiesen"
        hub.aenderungen.merken(user, "geraet", was, entity.label)
        return {"ok": True, "entity": hub.registry.get(entity_id).as_dict()}

    @app.put("/api/entities/{entity_id}/meta")
    async def set_entity_meta(
        entity_id: str, body: MetaRequest, request: Request
    ) -> dict[str, Any]:
        """Anzeigename, Favorit oder Gruppe einer Entität setzen.

        Für «Gerät umbenennen», die Favoriten-Reihe auf der Startseite und
        das Gruppieren mehrerer Geräte. Bleibt in der homepilot-data.json.
        EDIT_DEVICES statt EDIT_CONFIG: Ein Name, den alle täglich lesen,
        darf von allen stammen, die hier wohnen - nur Gäste nicht."""
        user = require(request, Capability.EDIT_DEVICES)
        entity = hub.registry.get(entity_id)
        if entity is None:
            raise HTTPException(status_code=404, detail=f"Unbekannte Entität: {entity_id}")
        # Nur die tatsächlich mitgeschickten Felder weitergeben: group=null
        # heisst «Keine Gruppe» (entfernen) und ist etwas anderes als ein
        # gar nicht mitgeschicktes group.
        felder = body.model_dump(exclude_unset=True)
        vorher = entity.label
        await hub.set_entity_meta(entity_id, **felder)
        # Der Name zuerst: «seit wann heisst das so?» ist die Frage, die
        # man wirklich stellt. Favorit und Gruppe stehen daneben.
        if "name" in felder and felder["name"] and felder["name"] != vorher:
            hub.aenderungen.merken(
                user, "geraet", f"umbenannt in «{felder['name']}»", vorher
            )
        elif "group" in felder:
            hub.aenderungen.merken(
                user,
                "geraet",
                f"in die Gruppe «{felder['group']}» gelegt"
                if felder["group"]
                else "aus der Gruppe genommen",
                vorher,
            )
        return {"ok": True, "entity": hub.registry.get(entity_id).as_dict()}

    @app.post("/api/entities/{entity_id}/erinnern")
    async def erinnere_an_geraet(
        entity_id: str, body: ErinnerungRequest, request: Request
    ) -> dict[str, Any]:
        """«Sag mir in zwei Stunden Bescheid» - zu diesem Gerät.

        Die Waschmaschine läuft, man geht aus dem Haus, und in zwei
        Stunden möchte man daran erinnert werden - ohne dafür einen
        Ablauf zu bauen. Die Erinnerungen der Familie können das längst,
        sie waren nur nie mit einem Gerät verbunden.

        Dieselbe Schlange wie «Später erinnern» aus der Mitteilung
        (core/spaeter.py): Der Wächter schickt sie im nächsten Takt nach
        der Frist. Nur an den, der sie gestellt hat - dass Stefan an die
        Waschmaschine erinnert werden will, geht die anderen Telefone
        nichts an.

        Der Zustand von jetzt steht im Text: Beim Lesen ist er alt, aber
        er sagt, worum es ging. «Läuft» in zwei Stunden noch einmal zu
        behaupten, wäre schlimmer.
        """
        user = current_user(request)
        entity = hub.registry.get(entity_id)
        if entity is None:
            raise HTTPException(status_code=404, detail=f"Unbekannte Entität: {entity_id}")
        stand = widgetkarten.zustand_text(entity)
        hub.data.set(
            spaeter.SCHLANGE,
            spaeter.einreihen(
                hub.data.get(spaeter.SCHLANGE),
                {
                    "title": f"Nachsehen: {entity.label}",
                    "body": f"Du wolltest daran erinnert werden. Damals: {stand}.",
                    # Eine eigene Kategorie wäre ein Schalter im Profil,
                    # mit dem man seine eigenen Erinnerungen abstellt -
                    # das will niemand. «tasks» ist, was es ist.
                    "category": "tasks",
                    "to": user.name,
                    "ziel": f"geraet:{entity.id}",
                },
                time.time(),
                body.minutes,
            ),
        )
        return {
            "ok": True,
            "minutes": spaeter.minuten_pruefen(body.minutes),
        }

    # ── Batterien ──────────────────────────────────────────────────────

    @app.get("/api/batteries")
    async def battery_state(request: Request) -> dict[str, Any]:
        """Was zu den Batteriewarnungen vermerkt ist.

        Die App braucht es für zwei Zeilen in der Batterienliste: ob eine
        Warnung schon raus ist und ob sie bis morgen quittiert wurde.
        """
        current_user(request)
        jetzt = time.time()
        return {
            "batteries": [
                {
                    "entity_id": row.get("entity_id"),
                    "notified_at": row.get("at") or None,
                    "muted_until": row.get("until") or None,
                    "muted": batterie.ist_stumm(
                        [row], str(row.get("entity_id")), jetzt
                    ),
                    # Wer sie stillgestellt hat (Punkt 478 der Werkbank).
                    # Die Quittung gilt fürs Haus - das ist richtig, sonst
                    # laufen zwei wegen derselben Batterie in den Keller.
                    # Falsch war, dass sie unsichtbar für alle galt.
                    "ack": batterie.quittung(
                        [row], str(row.get("entity_id")), jetzt
                    ),
                }
                for row in hub.data.get(batterie.STORE_KEY)
                if isinstance(row, dict) and row.get("entity_id")
            ],
            # «reicht noch ~3 Monate» je Gerät (Punkt 258) und die Tage
            # dahinter (Punkt 633): Aus den Tagen und dem Batterietyp
            # rechnet die App «Für die nächsten 3 Monate: 2× CR2032».
            # Das Wort stand in der App seit 258 bereit, der Hub lieferte
            # es nie - die Zeile blieb leer.
            "forecast": {
                entity.id: wort
                for entity in hub.registry.all()
                if isinstance(entity.state.get("battery"), (int, float))
                for wort in [
                    batterieprognose.restwort(
                        batterieprognose.resttage(
                            hub.data.get(batterieprognose.STORE_KEY), entity.id
                        )
                    )
                ]
                if wort
            },
            "resttage": {
                entity.id: tage
                for entity in hub.registry.all()
                if isinstance(entity.state.get("battery"), (int, float))
                for tage in [
                    batterieprognose.resttage(
                        hub.data.get(batterieprognose.STORE_KEY), entity.id
                    )
                ]
                if tage is not None
            },
        }

    @app.post("/api/batteries/{entity_id}/ack")
    async def acknowledge_battery(entity_id: str, request: Request) -> dict[str, Any]:
        """«Bis morgen stumm» – die Warnung ist zur Kenntnis genommen.

        Kein Ausschalten, sondern ein Aufschub: Morgen früh erinnert der
        Hub noch einmal. Wer die Batterie bis dahin gewechselt hat, hört
        nichts mehr – wer sie liegen lässt, wird erinnert.
        """
        user = require(request, Capability.CONTROL)
        if hub.registry.get(entity_id) is None:
            raise HTTPException(status_code=404, detail=f"Unbekannte Entität: {entity_id}")
        jetzt = time.time()
        # Bis zur eingestellten Erinnerungsstunde, nicht bis zur Vorgabe -
        # sonst käme die Erinnerung früher, als die Einstellung verspricht.
        stunde = batterie.prefs_lesen(hub.data.get(batterie.PREFS_KEY))["hour"]
        rows = batterie.quittiere(
            hub.data.get(batterie.STORE_KEY), entity_id, jetzt, stunde, by=user.name
        )
        hub.data.set(batterie.STORE_KEY, rows)
        return {
            "ok": True,
            "entity_id": entity_id,
            "muted_until": batterie.stumm_bis(jetzt, stunde),
            "ack": batterie.quittung(rows, entity_id, jetzt),
        }

    @app.delete("/api/batteries/{entity_id}/ack")
    async def unacknowledge_battery(entity_id: str, request: Request) -> dict[str, Any]:
        """Doch nicht stumm – für den Fehlgriff.

        Nimmt die Zeile ganz weg statt nur das «bis morgen»: Damit ist die
        Warnung wieder scharf wie vor der ersten Meldung, und das ist beim
        versehentlichen Quittieren die erwartete Antwort.
        """
        require(request, Capability.CONTROL)
        rows = batterie.vergiss(hub.data.get(batterie.STORE_KEY), [entity_id])
        hub.data.set(batterie.STORE_KEY, rows)
        return {"ok": True, "entity_id": entity_id}

    @app.get("/api/entities/{entity_id}/clip")
    async def entity_clip(
        entity_id: str, start: int, request: Request, end: int | None = None
    ) -> Response:
        """Die Aufnahme zu einem Ereignis der Zeitleiste (MP4).

        Das Token steht in der Adresse statt in einer Kopfzeile:
        Videoplayer schicken keine eigenen Kopfzeilen mit (siehe
        deliver()). Und sie fragen in Bereichen - ohne 206 auf einen
        Range-Header spielt AVPlayer gar nicht erst los.
        """
        user = current_user(request)
        entity = bild_entity_oder_404(user, entity_id)
        integration = hub.integrations.get(entity.integration)
        getter = getattr(integration, "clip", None)
        if not callable(getter):
            raise HTTPException(
                status_code=404, detail="Diese Kamera liefert keine Aufnahmen"
            )
        try:
            video = await getter(entity, start, end)
        except Exception as err:
            raise HTTPException(status_code=502, detail=f"Aufnahme: {err}") from err
        if not video:
            raise HTTPException(
                status_code=404, detail="Keine Aufnahme zu diesem Ereignis"
            )
        kopf = {
            "Accept-Ranges": "bytes",
            # Die Aufnahme ändert sich nicht mehr - beim Spulen fragt der
            # Player mehrfach, und jedes Mal neu zu exportieren wäre
            # Verschwendung.
            "Cache-Control": "private, max-age=3600",
        }
        bereich = teilbereich(request.headers.get("range"), len(video))
        if bereich is None:
            return Response(content=video, media_type="video/mp4", headers=kopf)
        von, bis = bereich
        return Response(
            content=video[von : bis + 1],
            status_code=206,
            media_type="video/mp4",
            headers={**kopf, "Content-Range": f"bytes {von}-{bis}/{len(video)}"},
        )

    @app.get("/api/entities/{entity_id}/snapshot")
    async def entity_snapshot(entity_id: str, request: Request) -> Response:
        """Aktuelles Standbild: Kamerabild (JPEG) oder Saugerkarte (PNG).

        Läuft über den Hub statt direkt zum Gerät: Die App braucht so keine
        Geräte-Zugangsdaten, und die Sichtbarkeitsregeln gelten auch hier.
        """
        user = current_user(request)
        entity = bild_entity_oder_404(user, entity_id)
        integration = hub.integrations.get(entity.integration)
        if integration is None:
            raise HTTPException(status_code=503, detail="Integration nicht geladen")
        try:
            image = await integration.snapshot(entity)
        except Exception as err:
            raise HTTPException(status_code=502, detail=f"Schnappschuss: {err}") from err
        if not image:
            raise HTTPException(
                status_code=404, detail="Diese Kamera liefert keine Schnappschüsse"
            )
        return Response(
            content=image,
            media_type="image/png" if image.startswith(b"\x89PNG") else "image/jpeg",
            headers={"Cache-Control": "no-store"},
        )

    # Bewusst /log und nicht /events: Unter /events liegt schon die
    # Kamera-Zeitleiste (Bewegungen aus der Integration) - eine zweite
    # Route mit demselben Pfad würde still verschattet.
    @app.get("/api/entities/{entity_id}/log")
    async def entity_log(entity_id: str, request: Request) -> dict[str, Any]:
        """Die letzten Schaltvorgänge dieses Geräts, mit Quelle.

        Beantwortet «warum ging das Licht um drei Uhr an?» ohne Scrollen
        durch den Gesamtverlauf. Das Protokoll lebt im Speicher des Hubs
        und beginnt nach einem Neustart leer - das sagt die App dazu.
        """
        user = current_user(request)
        entity = hub.registry.get(entity_id)
        if entity is None or not user.may_see(entity.id, entity.kind, entity.integration, entity.room):
            raise HTTPException(status_code=404, detail=f"Unbekannte Entität: {entity_id}")
        # Die Spanne kommt mit: Ohne sie kann die App nicht sagen, ob
        # «drei Einträge» wenig Betrieb heisst oder ein junger Hub.
        return {
            "events": hub.eventlog.for_entity(entity_id),
            "log": hub.eventlog.span(),
        }

    @app.get("/api/log")
    async def house_log(
        request: Request, hours: int = 24, limit: int = 300
    ) -> dict[str, Any]:
        """Was im Haus los war - der Rückblick über alle Geräte.

        Der Verlauf je Gerät beantwortet «warum ging *das* an?». Diese
        Frage ist eine andere: «Was war heute Nacht los?» Sie liess sich
        nur beantworten, indem man jede Kachel einzeln aufmachte.
        """
        user = current_user(request)

        def darf(entity_id: str) -> bool:
            entity = hub.registry.get(entity_id)
            if entity is None:
                # Ein Gerät, das es nicht mehr gibt: Der Eintrag bleibt
                # lesbar, denn er trägt seinen Namen selbst.
                return True
            return user.may_see(entity.id, entity.kind, entity.integration, entity.room)

        ereignisse = hub.eventlog.rueckblick(hours, limit, darf)
        namen = {}
        for eintrag in ereignisse:
            kennung = str(eintrag.get("entity_id") or "")
            if kennung not in namen:
                entity = hub.registry.get(kennung)
                namen[kennung] = {
                    "name": entity.label if entity is not None else kennung,
                    "kind": str(entity.kind) if entity is not None else "",
                    "room": (entity.room if entity is not None else None),
                }
        return {"events": ereignisse, "devices": namen, "log": hub.eventlog.span()}

    async def camera_for(entity_id: str, request: Request):
        """Kamera-Entität samt Integration – oder ein sauberes 404."""
        user = current_user(request)
        entity = bild_entity_oder_404(user, entity_id)
        integration = hub.integrations.get(entity.integration)
        if integration is None:
            raise HTTPException(status_code=503, detail="Integration nicht geladen")
        return entity, integration

    # Nur einmal je Hub-Lauf gemeldet: Wer den Schalter kennt, braucht die
    # Zeile nicht bei jedem Häppchen.
    apple_gemeldet = False

    async def deliver(
        target, request: Request, prefix: str, auf_bilder: bool = False
    ) -> Response:
        """Wiedergabeliste oder Häppchen ausliefern – aus Datei oder mediamtx.

        Wiedergabelisten werden dabei umgeschrieben: Ein Videoplayer schickt
        beim Abarbeiten keine eigenen Kopfzeilen mit, das Token muss also in
        jeder Adresse stehen.

        ``auf_bilder`` wartet, bis wirklich ein Häppchen in der Liste
        steht - siehe unten und core/streams.py, BILD_FRIST.
        """
        query = str(request.url.query or "")

        async def holen() -> tuple[bytes, str]:
            if target.url:
                return await hub.streams.fetch(target, query)
            if not target.path.is_file():
                raise HTTPException(status_code=404, detail="Häppchen nicht mehr vorhanden")
            return target.path.read_bytes(), (
                "application/vnd.apple.mpegurl"
                if target.path.suffix == ".m3u8"
                else "video/mp2t"
            )

        content, media_type = await holen()
        if "mpegurl" in media_type or str(target.path or target.url).endswith(".m3u8"):
            # Auf das erste echte Häppchen warten, statt eine Liste
            # herauszugeben, in der nichts zu holen ist.
            #
            # Gemeldet als «im Browser schwarz, auf dem Handy geht es -
            # und danach geht es auch im Browser». Genau der Unterschied
            # zwischen einem geduldigen und einem ungeduldigen Player:
            # mediamtx zapft die Kamera erst an, wenn jemand zusieht, und
            # bis zum ersten vollständigen Bild vergehen vier bis acht
            # Sekunden. AVPlayer fragt so lange weiter, hls.js hängt sich
            # an die leere Liste und bleibt stehen - ohne Fehler, ohne
            # Bild. Der Hub weiss als Einziger, dass der Strom gerade
            # anläuft; also wartet er hier, statt das jedem Player
            # einzeln beizubringen.
            if auf_bilder:
                # Über das Modul gelesen, nicht als Wert übernommen: So
                # gilt eine Änderung sofort - und der Prüfstand kann die
                # Frist herunterdrehen, statt zehn Sekunden zu warten.
                ende = time.monotonic() + streams_modul.BILD_FRIST
                while not hat_echtes_haeppchen(
                    content.decode("utf-8", "replace")
                ) and time.monotonic() < ende:
                    await asyncio.sleep(streams_modul.BILD_TAKT)
                    content, media_type = await holen()
            text = rewrite_playlist(
                content.decode("utf-8", "replace"),
                prefix,
                request.query_params.get("token"),
            )
            # Die Platzhalter eines frisch angelaufenen Stroms raus, bevor
            # ein Player darin einsteigt (core/streams.py: ohne_luecken).
            # Für alle, nicht nur für Apple: Auch hls.js hat an diesen
            # Löchern nichts zu holen.
            text = ohne_luecken(text)
            # Apple-Player (AVPlayer in der App, Safari) scheitern an den
            # zitternden Part-Dauern der Protect-Kameras – sie bekommen die
            # Liste ohne Low-Latency-Teile und spielen gewöhnliches HLS.
            # Das kostet auf iPhone und iPad die zwei Sekunden Rückstand,
            # die im Browser nicht anfallen; wer sie loswerden will,
            # schaltet «streaming.apple_low_latency: true» ein und sieht
            # am Gerät nach, ob AVPlayer inzwischen mitspielt.
            agent = request.headers.get("user-agent", "")
            if apple_player(agent) and not apple_schnell(hub.config.streaming):
                text = strip_low_latency(text, start_rueckstand(hub.config.streaming))
            elif apple_player(agent):
                # Der Schalter ist an - dann bekommt AVPlayer die
                # Low-Latency-Fassung mit ihren Bruchstücken. Das ist
                # eine Einladung zum schwarzen Bild: Er verlangt, dass
                # jedes Bruchstück exakt so lang ist wie angekündigt,
                # und die Zeitstempel der Kameras zittern. Wortlos
                # aussteigen tut er dann, nicht mit einem Fehler - also
                # sagt es der Hub, sonst sucht man es nirgends.
                nonlocal apple_gemeldet
                if not apple_gemeldet:
                    apple_gemeldet = True
                    log.warning(
                        "streaming.apple_low_latency ist an: iPhone und iPad "
                        "bekommen die Low-Latency-Fassung. Bleibt das Bild "
                        "dort schwarz, ist das der erste Verdacht - Schalter "
                        "in der config.yaml herausnehmen."
                    )
            content, media_type = text.encode(), "application/vnd.apple.mpegurl"
        return Response(
            content=content,
            media_type=media_type,
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/entities/{entity_id}/stream.m3u8")
    async def entity_stream(entity_id: str, request: Request) -> Response:
        """Live-Bild als HLS-Wiedergabeliste.

        Der Hub holt RTSP von der Kamera und packt es für die App um – die
        Kamera-Adresse bleibt so auf dem Hub, und die App braucht nur ihr
        gewohntes Token.
        """
        entity, integration = await camera_for(entity_id, request)
        source = await integration.stream_url(entity)
        if not source:
            raise HTTPException(
                status_code=404,
                detail="Diese Kamera liefert kein Live-Bild (RTSP nicht eingeschaltet)",
            )
        try:
            target = await hub.streams.playlist(entity_id, source)
            # Die Häppchen liegen unter .../stream/ – von der Liste aus
            # gesehen also ein Verzeichnis tiefer.
            return await deliver(target, request, prefix="stream/", auf_bilder=True)
        except StreamError as err:
            # Auch ins Log: Die App zeigt nur «nicht verfügbar», die
            # Ursache steht sonst nirgends.
            log.warning("Live-Bild %s: %s", entity_id, err)
            raise HTTPException(status_code=502, detail=str(err)) from err

    @app.get("/api/entities/{entity_id}/stream/{name}")
    async def entity_stream_segment(entity_id: str, name: str, request: Request) -> Response:
        """Ein Häppchen, ein Bruchstück oder eine Unterliste des Stroms."""
        await camera_for(entity_id, request)
        # Nur erzeugte Namen zulassen – sonst liesse sich über den Dateinamen
        # jede Datei des Hubs abholen.
        if not SEGMENT_NAME.fullmatch(name):
            raise HTTPException(status_code=404, detail="Unbekanntes Häppchen")
        try:
            target = await hub.streams.locate(entity_id, name)
            # Unterlisten liegen im selben Verzeichnis wie ihre Häppchen.
            return await deliver(target, request, prefix="")
        except StreamError as err:
            log.warning("Live-Bild %s (%s): %s", entity_id, name, err)
            raise HTTPException(status_code=404, detail=str(err)) from err

    # ── Clip-Archiv (Punkt 256 der Werkbank) ──────────────────────────────
    # Die Alarm-Mitschnitte liegen dauerhaft neben der Datendatei
    # (core/cliparchiv.py). Die Routen wohnen hier bei den anderen
    # Kamera-Routen, denn es gelten dieselben Sichtbarkeitsregeln: Wer
    # eine Kamera nicht sehen darf, darf auch ihre Clips nicht sehen.

    def clip_ordner():
        return cliparchiv.ordner(hub.config.data_file)

    def clip_sichtbar(user, meta: dict[str, Any]) -> bool:
        """Dieselbe Prüfung wie am Live-Bild - aus den Metadaten statt der
        Registry, denn ein Clip überlebt seine Kamera. Das Probierkonto
        sieht auch hier keine Kamerabilder (core/zugriff.py)."""
        return zugriff.kamerabild_erlaubt(user) and user.may_see(
            str(meta.get("camera") or ""),
            "camera",
            str(meta.get("integration") or ""),
            meta.get("room"),
        )

    def clip_meta_oder_404(user, kennung: str) -> dict[str, Any]:
        meta = cliparchiv.metadaten(clip_ordner(), kennung)
        # Unsichtbar und nicht vorhanden sehen gleich aus - wie bei den
        # Entitäten: Ein 403 verriete, dass es den Clip gibt.
        if meta is None or not clip_sichtbar(user, meta):
            raise HTTPException(status_code=404, detail=f"Unbekannter Clip: {kennung}")
        return meta

    @app.get("/api/clips")
    async def clips_list(request: Request) -> dict[str, Any]:
        """Alle archivierten Clips, jüngste zuerst - gefiltert nach dem,
        was diese Person sehen darf."""
        user = current_user(request)
        return {
            "clips": [
                meta
                for meta in cliparchiv.liste(clip_ordner())
                if clip_sichtbar(user, meta)
            ],
            "retention_days": cliparchiv.frist_tage(hub.data.get("cliparchiv")),
        }

    @app.put("/api/clips/einstellungen")
    async def clips_settings(body: dict[str, Any], request: Request) -> dict[str, Any]:
        """Die Aufbewahrungsfrist stellen (Tage).

        `edit_config` wie bei der Alarm-Konfiguration: Wie lange das Haus
        Videomaterial behält, ist eine Entscheidung fürs ganze Haus.
        """
        user = require(request, Capability.EDIT_CONFIG)
        try:
            tage = int(body.get("retention_days"))
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=400, detail="retention_days muss eine Zahl (Tage) sein"
            ) from None
        tage = max(cliparchiv.FRIST_MIN, min(cliparchiv.FRIST_MAX, tage))
        hub.data.set("cliparchiv", [{"retention_days": tage}])
        hub.aenderungen.merken(user, "cliparchiv", "Aufbewahrung eingestellt")
        return {"ok": True, "retention_days": tage}

    @app.get("/api/clips/{kennung}")
    async def clip_video(kennung: str, request: Request) -> Response:
        """Ein archivierter Clip als MP4 - mit Range-Antworten, denn ohne
        206 spielt AVPlayer gar nicht erst los (siehe entity_clip)."""
        user = current_user(request)
        clip_meta_oder_404(user, kennung)
        video = cliparchiv.lesen(clip_ordner(), kennung)
        if video is None:
            raise HTTPException(status_code=404, detail=f"Unbekannter Clip: {kennung}")
        kopf = {
            "Accept-Ranges": "bytes",
            # Ein archivierter Clip ändert sich nie mehr - beim Spulen
            # fragt der Player mehrfach nach derselben Datei.
            "Cache-Control": "private, max-age=3600",
        }
        bereich = teilbereich(request.headers.get("range"), len(video))
        if bereich is None:
            return Response(content=video, media_type="video/mp4", headers=kopf)
        von, bis = bereich
        return Response(
            content=video[von : bis + 1],
            status_code=206,
            media_type="video/mp4",
            headers={**kopf, "Content-Range": f"bytes {von}-{bis}/{len(video)}"},
        )

    @app.delete("/api/clips/{kennung}")
    async def clip_delete(kennung: str, request: Request) -> dict[str, Any]:
        """Einen Clip vor Ablauf der Frist entfernen.

        `edit_devices` zusätzlich zur Sichtbarkeit: Bewohner dürfen
        aufräumen, ein Gast mit Kamera-Freigabe darf zuschauen, aber
        keine Beweise löschen.
        """
        user = require(request, Capability.EDIT_DEVICES)
        clip_meta_oder_404(user, kennung)
        weg = cliparchiv.loeschen(clip_ordner(), kennung)
        return {"ok": True, "removed": weg}

    @app.get("/api/trends")
    async def trends(request: Request) -> dict[str, Any]:
        """Die Funkenlinien aller Sensoren in einem Abruf.

        Ein Abruf für alle statt einer je Kachel: Auf einer Seite mit
        zehn Fühlern wären das sonst zehn Anfragen im Minutentakt. Die
        Reihen leben nur im Speicher (core/kurzverlauf.py) - nach einem
        Neustart sind sie leer und füllen sich wieder; die App zeigt
        dann schlicht noch keine Linie.
        """
        current_user(request)
        return {"trends": hub.kurzverlauf.alle(), "span": kurzverlauf.SPANNE}

    @app.get("/api/entities/{entity_id}/history")
    async def entity_history(
        entity_id: str, request: Request, hours: float = 24, limit: int = 500
    ) -> dict[str, Any]:
        """Zustandsverlauf aus Supabase.

        Die App liest den Verlauf bewusst über den Hub statt direkt aus
        Supabase – so bleibt der Datenbank-Key ausschliesslich auf dem Hub.
        """
        require(request, Capability.VIEW_HISTORY)
        if hub.registry.get(entity_id) is None:
            raise HTTPException(status_code=404, detail=f"Unbekannte Entität: {entity_id}")
        if hub.store is None:
            raise HTTPException(status_code=503, detail="Keine Datenbank konfiguriert")
        try:
            rows = await hub.store.history(entity_id, hours=hours, limit=min(limit, 2000))
        except Exception as err:
            raise HTTPException(status_code=502, detail=f"Supabase: {err}") from err
        return {"entity_id": entity_id, "history": rows}

    @app.post("/api/entities/{old_id}/replace/{new_id}")
    async def replace_entity(
        old_id: str, new_id: str, request: Request
    ) -> dict[str, Any]:
        """Alle Verweise vom alten auf das neue Gerät umhängen.

        Eine Lampe geht kaputt, die neue meldet sich unter einer anderen
        Kennung - und damit zeigen Szenen, Abläufe, Favoriten, die
        Raumzuordnung und die zusammengefassten Leuchten ins Leere. Nichts
        davon wirft einen Fehler: Der Hub überspringt stillschweigend, was
        er nicht kennt. Man merkt es Wochen später, wenn abends ein Licht
        nicht mehr angeht.

        Von Hand ist das eine halbe Stunde Suchen an sechs Stellen.
        """
        user = require(request, Capability.EDIT_CONFIG)
        if old_id == new_id:
            raise HTTPException(
                status_code=400, detail="Altes und neues Gerät sind dasselbe"
            )
        neu = hub.registry.get(new_id)
        if neu is None:
            raise HTTPException(status_code=404, detail=f"Unbekanntes Gerät: {new_id}")

        betroffen: dict[str, int] = {}

        szenen = hub.data.get("scenes")
        treffer = sum(
            replace_module.swap_in_actions(szene.get("actions") or [], old_id, new_id)
            for szene in szenen
        )
        if treffer:
            hub.data.set("scenes", szenen)
            betroffen["Szenen"] = treffer

        ablaeufe = hub.data.get("automations")
        treffer = sum(
            replace_module.swap_in_automation(ablauf, old_id, new_id)
            for ablauf in ablaeufe
        )
        if treffer:
            hub.data.set("automations", ablaeufe)
            betroffen["Abläufe"] = treffer

        for key, label in (
            ("entity_rooms", "Raumzuordnung"),
            ("entity_meta", "Name/Favorit/Gruppe"),
        ):
            rows = hub.data.get(key)
            treffer = replace_module.swap_in_rows(rows, old_id, new_id)
            if treffer:
                hub.data.set(key, rows)
                betroffen[label] = treffer

        leuchten = hub.data.get("light_groups")
        treffer = replace_module.swap_in_light_groups(leuchten, old_id, new_id)
        if treffer:
            hub.data.set("light_groups", leuchten)
            betroffen["Zusammengefasste Leuchten"] = treffer

        # Die Szenen und Abläufe im Speicher neu einlesen, sonst gilt die
        # Änderung erst nach einem Neustart - und bis dahin schaltet der
        # Hub weiter das alte, nicht mehr vorhandene Gerät.
        hub.reload_scenes()
        await hub.reload_automations()

        # Raum und Name sitzen zusätzlich an der Entität selbst - die
        # umgeschriebene Zeile allein wirkt erst nach einem Neustart.
        for row in hub.data.get("entity_rooms"):
            if row.get("entity_id") == new_id:
                try:
                    await hub.registry.set_room(new_id, row.get("room"))
                except UnknownEntityError:
                    pass
        for row in hub.data.get("entity_meta"):
            if row.get("entity_id") == new_id:
                try:
                    await hub.registry.set_meta(new_id, row)
                except UnknownEntityError:
                    pass

        # Zusammengefasste Leuchten neu aufbauen, damit die neue Lampe
        # sofort mitschaltet.
        gruppe = hub.integrations.get("group")
        if gruppe is not None and "Zusammengefasste Leuchten" in betroffen:
            await gruppe.rebuild()

        log.warning(
            "%s hat %s durch %s ersetzt (%s)",
            user.name,
            old_id,
            new_id,
            betroffen or "keine Verweise",
        )
        return {"ok": True, "changed": betroffen}


