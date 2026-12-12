"""Rund ums Haus: Gute Nacht, Durchsagen, Küchen-Timer, Gäste-WLAN, Lautsprecher.

Herausgelöst aus server.py (Punkt 16 der Werkbank): eine Datei je
Sachgebiet statt 3800 Zeilen am Stück. Die Routen selbst sind unverändert
- register() bekommt app und den geteilten Kontext (ctx) und hängt sie an.
"""

from __future__ import annotations

import logging
import secrets
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import (
    FastAPI,
    HTTPException,
    Request,
    Response,
)
from pydantic import BaseModel

from ... import qr as qr_module
from ...core import giessen as giessen_module
from ...core import goodnight as goodnight_module
from ...core import (
    haus3ddurchsage,
    heimgruss,
    rueckgriff,
    say,
    sprachnotiz,
    wlanschein,
    zugriff,
)
from ...core import (
    throttle as throttle_module,
)
from ...core import timers as timers_module
from ...core.config_edit import add_cast_device
from ...core.errors import HomePilotError
from ...core.source import as_source, user_source
from ...core.users import Capability, Role
from ...integrations import geofence as geofence_module
from .. import configio
from ..context import ApiContext
from ..models import (
    BroadcastRequest,
    GiessenQuittungRequest,
    GoodNightRequest,
    SpeakerRequest,
    TimerRequest,
    UndoRecordRequest,
    VoucherRequest,
)

log = logging.getLogger(__name__)


def _lautstaerke(roh: str | None) -> int | None:
    """Die Lautstärke aus der Adresse - oder nichts (rein, testbar).

    Unsinn wird zu ``None`` statt zu einem Fehler: Dann gilt die feste
    Durchsage-Lautstärke, und das ist eine bessere Antwort als eine
    abgewiesene Sprachnotiz.
    """
    try:
        return max(0, min(100, int(str(roh))))
    except (TypeError, ValueError):
        return None

class TimerExtendRequest(BaseModel):
    """Um wie viele Minuten ein Timer verlängert wird (Punkt 605).

    Auf Modulhöhe wie MaintenanceRequest in dashboard.py: Mit
    ``from __future__ import annotations`` findet FastAPI eine Klasse
    innerhalb von register() nicht und hielte den Rumpf für einen
    Abfrageparameter.
    """

    minutes: float = 5


def register(app: FastAPI, ctx: ApiContext) -> None:
    hub = ctx.hub
    require = ctx.require
    throttle = ctx.throttle

    def config_path() -> str:
        return configio.config_path(hub)

    def save_config(content: str) -> dict[str, Any]:
        return configio.save_config(hub, content)

    # ── Grosse Griffe zurücknehmen ─────────────────────────────────────────

    # Der Rückweg wohnt in core/rueckgriff.py - dorthin gezogen, als ihn
    # zeitweise auch eine Route in einer anderen Datei brauchte, und dort
    # geblieben, weil das Rechnen dazu ohnehin dort steht.
    def rueckweg_ablegen(
        titel: str, entity_ids: list[str], command: str, wer: str
    ) -> dict[str, Any] | None:
        return rueckgriff.ablegen(hub, titel, entity_ids, command, wer)

    @app.post("/api/undo")
    async def record_undo(body: UndoRecordRequest, request: Request) -> dict[str, Any]:
        """«Alles aus» meldet an, was es gleich tun wird.

        Warum der Hub aufnimmt, aber nicht schaltet: Die Befehle selbst
        gehen weiter denselben Weg wie jeder Tastendruck in der App -
        über die Verbindung, durch die Sperre, mit der Rückfrage beim
        Wandpaneel. Eine eigene «alles aus»-Route würde all das umgehen,
        nur damit der Rückweg an einer Stelle entsteht.
        """
        user = require(request, Capability.CONTROL)
        return {
            "undo": rueckweg_ablegen(
                body.title, body.entity_ids, body.command, user.name
            )
        }

    @app.post("/api/undo/{bundle_id}/run")
    async def run_undo(bundle_id: str, request: Request) -> dict[str, Any]:
        """Den aufgenommenen Rückweg gehen.

        Er wird dabei verbraucht: Ein zweites «Rückgängig» stellte den
        Stand von vor dem Griff ein zweites Mal her - über allem, was
        seither von Hand geschaltet wurde.
        """
        user = require(request, Capability.CONTROL)
        rows = hub.data.get(rueckgriff.SCHLANGE)
        eintrag = rueckgriff.holen(rows, bundle_id, time.time())
        if eintrag is None:
            raise HTTPException(
                status_code=404,
                detail="Das lässt sich nicht mehr zurücknehmen.",
            )
        hub.data.set(rueckgriff.SCHLANGE, rueckgriff.entfernen(rows, bundle_id))
        namen = {entity.id: entity.label for entity in hub.registry.all()}
        zurueck: list[str] = []
        fehler: list[str] = []
        with as_source(user_source(user.name)):
            for befehl in eintrag.get("commands") or []:
                entity_id = str(befehl.get("entity_id") or "")
                try:
                    await hub.integrations.dispatch_command(
                        entity_id,
                        str(befehl.get("command") or ""),
                        befehl.get("data") or {},
                    )
                    zurueck.append(namen.get(entity_id, entity_id))
                except Exception:
                    # Ein Gerät, das inzwischen offline ist, soll die
                    # anderen neunzehn nicht aufhalten.
                    log.debug("Rückweg: %s nicht schaltbar", entity_id, exc_info=True)
                    fehler.append(namen.get(entity_id, entity_id))
        return {"ok": not fehler, "restored": zurueck, "failed": fehler}


    # ── Giess-Erinnerung ───────────────────────────────────────────────────

    @app.post("/api/giessen/quittung")
    async def giessen_quittieren(body: GiessenQuittungRequest, request: Request) -> dict[str, Any]:
        """Die Antwort auf «Pflanzen giessen» - vom Knopf in der Mitteilung.

        «gegossen» zählt wie Regen: Die nächste Erinnerung kommt
        frühestens nach der eingestellten Trockenzeit. «passt» heisst:
        Diese Trockenperiode ist versorgt - Ruhe, bis es wieder einmal
        geregnet hat (core/giessen.py, unterdrueckt). Ohne diese Antwort
        kam die Meldung jeden Abend wieder, als wäre nichts geschehen.
        """
        user = require(request, Capability.CONTROL)
        wetter = next(
            (e for e in hub.registry.all() if getattr(e, "kind", "") == "weather"),
            None,
        )
        heute = datetime.now().strftime("%Y-%m-%d")
        hub.data.set(
            giessen_module.QUITTUNG_KEY,
            giessen_module.quittung(
                body.art,
                heute,
                (wetter.state.get("dry_days") if wetter else 0),
            ),
        )
        log.info("Giess-Erinnerung: %s hat «%s» gedrückt", user.name, body.art)
        return {"ok": True, "art": "passt" if body.art == "passt" else "gegossen"}

    # ── Gute Nacht ─────────────────────────────────────────────────────────

    def goodnight_settings() -> dict[str, Any]:
        for entry in hub.data.get("goodnight"):
            if isinstance(entry, dict):
                return {
                    "night_lights": [str(x) for x in entry.get("night_lights") or []],
                    "arm_alarm": bool(entry.get("arm_alarm")),
                }
        return {"night_lights": [], "arm_alarm": False}

    @app.get("/api/goodnight")
    async def get_goodnight(request: Request) -> dict[str, Any]:
        require(request, Capability.CONTROL)
        return goodnight_settings()

    @app.put("/api/goodnight")
    async def set_goodnight(body: GoodNightRequest, request: Request) -> dict[str, Any]:
        require(request, Capability.EDIT_AUTOMATIONS)
        known = {entity.id for entity in hub.registry.all()}
        hub.data.set(
            "goodnight",
            [
                {
                    "night_lights": [x for x in body.night_lights if x in known],
                    "arm_alarm": body.arm_alarm,
                }
            ],
        )
        return goodnight_settings()

    @app.post("/api/goodnight/run")
    async def run_goodnight(request: Request) -> dict[str, Any]:
        """Der letzte Gang durchs Haus: Lichter aus, Bericht, ggf. Alarm.

        Türen werden gemeldet, nie abgeschlossen - eine Tür, die sich von
        selbst verriegelt, sperrt irgendwann jemanden aus.
        """
        user = require(request, Capability.CONTROL)
        settings = goodnight_settings()
        entities = hub.registry.all()

        aus = list(
            goodnight_module.lights_to_off(entities, settings["night_lights"])
        )
        # Vor dem Schalten: Danach ist nicht mehr abzulesen, welches Licht
        # wie hell brannte. Die Alarmanlage bleibt aussen vor - sie steht
        # in szenenrueckweg.OHNE_RUECKWEG, und das aus gutem Grund.
        rueckweg = rueckweg_ablegen(
            "Gute Nacht", [entity.id for entity in aus], "turn_off", user.name
        )

        turned_off: list[str] = []
        with as_source(user_source(user.name)):
            for entity in aus:
                try:
                    await hub.integrations.dispatch_command(entity.id, "turn_off")
                    turned_off.append(entity.label)
                except Exception:
                    log.debug("Gute Nacht: %s nicht schaltbar", entity.id, exc_info=True)

        alarm_result: str | None = None
        alarm_error: str | None = None
        if settings["arm_alarm"]:
            anlage = next((e for e in entities if e.kind == "alarm"), None)
            if anlage is None:
                alarm_error = "Keine Alarmanlage eingerichtet."
            else:
                try:
                    with as_source(user_source(user.name)):
                        await hub.integrations.dispatch_command(anlage.id, "arm_night")
                    alarm_result = "nacht"
                except HomePilotError as err:
                    # Meist: ein bewachtes Fenster steht offen. Der Text
                    # der Anlage sagt, welches.
                    alarm_error = str(err)

        return {
            "lights_off": turned_off,
            "kept_on": [
                entity.label
                for entity in entities
                if entity.id in set(settings["night_lights"])
                and str(entity.state.get("state")) == "on"
            ],
            "open": [e.label for e in goodnight_module.open_windows(entities)],
            "unlocked": [e.label for e in goodnight_module.unlocked_locks(entities)],
            "alarm": alarm_result,
            "alarm_error": alarm_error,
            # Damit der Bericht einen Weg zurück anbieten kann: Wer beim
            # Lesen merkt, dass im Büro noch jemand sitzt, soll nicht
            # zwanzig Kacheln wiederfinden müssen.
            "undo": rueckweg,
        }

    # ── Durchsage ──────────────────────────────────────────────────────────

    def sprecher_der_anfrage(request: Request) -> list[str]:
        """Die Boxen aus der Adresse (`?speakers=a,b`) - leer heisst alle."""
        return [
            teil
            for teil in request.query_params.get("speakers", "").split(",")
            if teil
        ]

    def durchsage_urteil(
        request: Request,
        user: Any,
        speakers: list[str] | None,
        text: str | None = None,
    ) -> zugriff.Durchsageurteil:
        """Darf diese Person durchsagen - und wohin? (Punkt 783, 788)

        Dieselbe Frage für die getippte, die gesprochene und die
        hinterlegte Durchsage: Wer sie hier nicht bekommt, bekommt sie
        auch dort nicht. Die Entscheidung selbst steht rein in
        `core/zugriff.py`; hier nur die Übersetzung in Statuscodes, das
        Zugriffsprotokoll und der Testmodus.

        Der Schalter «Kinder dürfen Durchsagen machen» (beim Besitzer, im
        Durchsage-Blatt des 3D-Hauses) gilt nur dort, wo der Text zum Prüfen
        da ist: Die getippte Durchsage reicht ihn als `text` herein, und ein
        Kind kommt dann nur mit einem der festen Sätze durch. Sprachnotiz,
        Heimgruss, Timer und Jarvis haben keine feste Liste - dort bleibt es
        bei «Kinder nicht», Schalter hin oder her."""
        urteil = zugriff.urteil_durchsage(
            user,
            hub.registry.all(),
            speakers,
            kinder_erlaubt=hub.haus3d.durchsage_kinder_erlaubt(),
            kind_text=text,
        )
        if urteil.art in (zugriff.VERBOTEN, zugriff.UNSICHTBAR, zugriff.KEINE_ZIELE):
            raise HTTPException(status_code=urteil.status, detail=urteil.satz)
        return urteil

    def ruhe_filtern(
        user: Any, urteil: zugriff.Durchsageurteil, uebergehen: bool = False
    ) -> tuple[list[str] | None, list[str]]:
        """Die Ruhezeit je Zimmer auf den alten Wegen (Punkt 788).

        Gibt die Boxen zurück, die jetzt sprechen dürfen, und die Namen der
        ruhenden. Ist nirgends eine Ruhezeit eingerichtet, bleibt alles wie es
        war (`urteil.ziele` unverändert, auch `None` für «alle»). Wer übergehen
        darf, steht in `haus3ddurchsage.darf_ruhe_uebergehen`. Sind **alle**
        gemeinten Boxen in Ruhe, spricht niemand - die Antwort ist dann 409 mit
        einem Satz, kein stilles Nichts.

        Brand und Alarm laufen hier nicht durch: Sie rufen `say.speak` selbst."""
        if urteil.art == zugriff.TESTMODUS:
            return urteil.ziele, []
        boxen = say.lautsprecher(hub, urteil.ziele)
        ruhend = hub.haus3d.durchsage_ruhende(boxen)
        if not ruhend or (uebergehen and haus3ddurchsage.darf_ruhe_uebergehen(user)):
            return urteil.ziele, []
        frei = [box.id for box in boxen if box.id not in ruhend]
        namen = [box.name for box in boxen if box.id in ruhend]
        if not frei:
            raise HTTPException(status_code=409, detail=haus3ddurchsage.SATZ_RUHE)
        return frei, namen

    def durchsage_protokoll(
        request: Request, user: Any, urteil: zugriff.Durchsageurteil, art: str
    ) -> None:
        """Wer hat welche Box angesprochen - ohne den Text: Was jemand ins
        Haus ruft, gehört nicht ins Protokoll, nur dass und wohin.

        Aufgerufen wird es **nach** dem Erfolg (oder im Testmodus statt
        seiner): Eine Durchsage, die an der fehlenden Sprachausgabe oder
        einer zu kurzen Aufnahme scheitert, hat niemanden angesprochen und
        füllte sonst das Protokoll (Grenze 1000 Zeilen) mit Zeilen für
        Durchsagen, die es nie gab. Die Boxen sind genau die, die das
        Urteil nennt - im Testmodus auch dann nur die genannten."""
        testmodus = urteil.art == zugriff.TESTMODUS
        for entity in say.lautsprecher(hub, urteil.ziele):
            hub.audit.record(
                user.name,
                entity,
                f"{art} (Testmodus)" if testmodus else art,
                throttle_module.client_address(request),
            )

    def probe_antwort(urteil: zugriff.Durchsageurteil) -> dict[str, Any]:
        """Die Antwort an ein Probierkonto: angenommen, nichts gesprochen.

        Mit leeren `sent`/`errors`, damit eine ältere App nichts Falsches
        anzeigt - und `message` für alle, die sie lesen."""
        return {
            "ok": True,
            "sandbox": True,
            "sent": [],
            "errors": [],
            "message": urteil.satz,
        }

    @app.post("/api/broadcast")
    async def broadcast(body: BroadcastRequest, request: Request) -> dict[str, Any]:
        """«Essen ist fertig» auf die Cast-Boxen im Haus.

        Der Hub macht aus dem Text eine MP3 (gTTS) und lässt sie die
        Boxen abspielen. Die Ton-Adresse stammt aus der Anfrage, wenn sie
        eine Heimnetz-Adresse oder die eingestellte ist (`say.adresse_lernbar`)
        - sonst aus der gemerkten: Dieselbe Adresse, unter der die App den
        Hub erreicht, erreichen im Normalfall auch die Lautsprecher, aber
        den Host-Kopf bestimmt der Absender.

        Wer durchsagen darf und wohin, steht in `core/zugriff.py` (Punkt
        783): kein Gast, kein Kind, nur sichtbare Boxen, im Testmodus kein
        Ton.
        """
        user = require(request, Capability.CONTROL)
        if not haus3ddurchsage.kodierbar(body.text):
            # Gültiges JSON mit einem einzelnen Surrogat: Sonst scheiterte erst die Tonerzeugung
            # oder das Protokoll, als 500.
            raise HTTPException(status_code=422, detail=haus3ddurchsage.SATZ_UNLESBAR)
        urteil = durchsage_urteil(request, user, body.speakers, text=body.text)
        if urteil.art == zugriff.TESTMODUS:
            durchsage_protokoll(request, user, urteil, "durchsage")
            return probe_antwort(urteil)
        ziele, geruht = ruhe_filtern(user, urteil, body.ruhe_uebergehen)
        # Ein Kind (nur mit dem Schalter beim Besitzer) spricht auch hier nie lauter als im
        # 3D-Weg - die Tabelle in docs/haus3d.md gilt für beide Wege.
        lautstaerke = (
            haus3ddurchsage.kind_lautstaerke(body.volume) if user.role == Role.KID else body.volume
        )
        # Die Adresse merken - Abläufe brauchen sie für ihre Durchsagen.
        say.adresse_lernen(hub, user, str(request.base_url))
        try:
            antwort = await say.speak(
                hub,
                body.text,
                speakers=ziele,
                volume=lautstaerke,
                base=say.adresse_der_anfrage(hub, str(request.base_url)),
                source=user_source(user.name),
            )
        except HomePilotError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err
        durchsage_protokoll(request, user, replace(urteil, ziele=ziele), "durchsage")
        return {**antwort, "geruht": geruht} if geruht else antwort

    @app.get("/api/broadcast/{token}.mp3")
    async def broadcast_audio(token: str) -> Response:
        """Die Durchsage-MP3 - bewusst ohne Anmeldung, wie das Push-Bild.

        Die Boxen können keinen Token mitschicken. Vertretbar aus denselben
        Gründen: 32 zufällige Bytes als Kennung, wenige Minuten gültig,
        nur im Arbeitsspeicher, dahinter eine einzelne Tondatei.
        """
        audio = hub.snapshots.get(token)
        if audio is None:
            raise HTTPException(status_code=404, detail="Keine Durchsage")
        return Response(
            content=audio,
            # Piper liefert WAV, gTTS MP3, eine Sprachnotiz WebM oder was
            # der Browser sonst aufnimmt - die Boxen wollen den ehrlichen
            # Typ, sonst raten sie (core/sprachnotiz.py).
            media_type=sprachnotiz.medientyp(audio),
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/broadcast/voice")
    async def broadcast_voice(request: Request) -> dict[str, Any]:
        """Eine selbst gesprochene Notiz auf die Boxen.

        Der Rumpf ist die Aufnahme selbst, roh - kein JSON, kein Base64:
        Eine Minute Ton wird als Base64 um ein Drittel grösser, und der
        Umweg brächte nichts, was ein Content-Type nicht auch sagt.
        Empfänger und Lautstärke stehen darum in der Adresse.

        Warum es die Aufnahme nur im Browser gibt und nicht in der
        nativen App: core/sprachnotiz.py.
        """
        user = require(request, Capability.CONTROL)
        urteil = durchsage_urteil(request, user, sprecher_der_anfrage(request))
        if urteil.art == zugriff.TESTMODUS:
            durchsage_protokoll(request, user, urteil, "durchsage (Sprachnotiz)")
            return probe_antwort(urteil)
        ziele, geruht = ruhe_filtern(
            user, urteil, request.query_params.get("ruhe_uebergehen") == "1"
        )
        say.adresse_lernen(hub, user, str(request.base_url))
        audio = await request.body()
        try:
            sprachnotiz.pruefen(audio)
            adresse = say.adresse_der_anfrage(hub, str(request.base_url))
            if not adresse:
                raise HomePilotError(say.ADRESSE_UNBEKANNT)
            antwort = await say.play_audio(
                hub,
                audio,
                adresse,
                speakers=ziele,
                volume=_lautstaerke(request.query_params.get("volume")),
                source=user_source(user.name),
            )
        except HomePilotError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err
        durchsage_protokoll(request, user, replace(urteil, ziele=ziele), "durchsage (Sprachnotiz)")
        return {**antwort, "geruht": geruht} if geruht else antwort

    # ── Der Anrufbeantworter des Hauses (Punkt 259 der Werkbank) ───────────
    #
    # Eine Sprachnotiz «fürs nächste Heimkommen»: hinterlegen, nachsehen,
    # zurückziehen. Abgespielt wird sie nicht hier, sondern von der
    # Geofence-Integration im Moment der Ankunft (core/heimgruss.py).

    @app.post("/api/heimgruss/voice")
    async def heimgruss_hinterlegen(request: Request) -> dict[str, Any]:
        """Eine Nachricht aufs Band legen - für alle, nicht für jemanden.

        Derselbe rohe Rumpf wie bei /api/broadcast/voice, dieselben
        Grenzen (sprachnotiz.pruefen). `speakers` und `volume` stehen in
        der Adresse und werden mitgespeichert: Abgespielt wird später,
        und dann soll die Nachricht dort klingen, wo sie der Hinterleger
        haben wollte.
        """
        user = require(request, Capability.CONTROL)
        # Wer nicht durchsagen darf, darf auch nichts hinterlegen, das später
        # durchgesagt wird - sonst wäre das Band der Weg um die Prüfung.
        urteil = durchsage_urteil(request, user, sprecher_der_anfrage(request))
        if urteil.art == zugriff.TESTMODUS:
            durchsage_protokoll(request, user, urteil, "heimgruss")
            return {**probe_antwort(urteil), "message": None}
        # Die Adresse jetzt schon merken: Beim Abspielen kommt keine
        # App-Anfrage vorbei, von der man sie ablesen könnte.
        say.adresse_lernen(hub, user, str(request.base_url))
        audio = await request.body()
        try:
            sprachnotiz.pruefen(audio)
        except HomePilotError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err
        eintrag = heimgruss.neuer_eintrag(
            wer=user.name,
            # Die Geofence-Kennung des Hinterlegers - damit die eigene
            # Ankunft die Nachricht nicht verbraucht: Wer sie gesprochen
            # hat, weiss, was drin ist.
            zone=geofence_module.zonenkennung(user.name),
            speakers=urteil.ziele or [],
            volume=_lautstaerke(request.query_params.get("volume")),
            typ=sprachnotiz.medientyp(audio),
            now=time.time(),
        )
        hub.data.set(heimgruss.KEY, heimgruss.ablegen(hub.data.get(heimgruss.KEY), eintrag))
        heimgruss.audio_ablegen(hub, audio)
        log.info("Heimgruss: %s hat eine Nachricht hinterlegt", user.name)
        return {"ok": True, "message": heimgruss.oeffentlich(eintrag)}

    @app.get("/api/heimgruss")
    async def heimgruss_stand(request: Request) -> dict[str, Any]:
        """Liegt etwas auf dem Band? `message: null` heisst nein.

        Für alle sichtbar, die schalten dürfen: Die Nachricht gilt dem
        Haushalt, und wer sie sieht, kann sie auch zurückziehen.
        """
        require(request, Capability.CONTROL)
        eintrag = heimgruss.offen(hub.data.get(heimgruss.KEY), time.time())
        return {"message": heimgruss.oeffentlich(eintrag) if eintrag else None}

    @app.delete("/api/heimgruss")
    async def heimgruss_zurueckziehen(request: Request) -> dict[str, Any]:
        """Die Nachricht zurückziehen, bevor jemand kommt.

        Bewusst nicht nur für den Hinterleger: Ein Anrufbeantworter hat
        keinen Besitzer, und «Papa hat was Falsches gesagt, lösch das»
        soll nicht an einer Rechteprüfung scheitern.
        """
        user = require(request, Capability.CONTROL)
        heimgruss.entfernen(hub)
        log.info("Heimgruss: %s hat die Nachricht zurückgezogen", user.name)
        return {"ok": True, "message": None}

    # ── Küchen-Timer ───────────────────────────────────────────────────────

    @app.get("/api/timers")
    async def list_timers(request: Request) -> dict[str, Any]:
        require(request, Capability.CONTROL)
        return {"timers": hub.timers.anzeigen()}

    @app.post("/api/timers")
    async def start_timer(body: TimerRequest, request: Request) -> dict[str, Any]:
        """Der Eierwecker, den man nie suchen muss: Nach Ablauf kommt eine
        Push an alle und - wo Boxen stehen - eine Durchsage."""
        user = require(request, Capability.CONTROL)
        say.adresse_lernen(hub, user, str(request.base_url))
        # Der Text des Timers ist frei wählbar und klingt beim Ablauf auf den
        # Boxen: Das darf nur, wer auch durchsagen darf (Punkt 783) - dann auf
        # den Boxen, die er erreicht. Alle anderen bekommen die Push, nicht
        # die Stimme.
        urteil = zugriff.urteil_durchsage(user, hub.registry.all(), None)
        try:
            if user.sandbox:
                # Probierkonto: angenommen, nicht gestartet. Der Timer meldete
                # sich sonst per Push bei allen im Haus - und mit seinem Text.
                eintrag = timers_module.neuer_eintrag(
                    body.minutes, body.text, user.name, time.time(), sprechen=False
                )
                return {
                    "ok": True,
                    "sandbox": True,
                    "timer": timers_module.oeffentlich(eintrag),
                    "timers": hub.timers.anzeigen(),
                }
            entry = hub.timers.start(
                body.minutes,
                body.text,
                by=user.name,
                sprechen=urteil.frei,
                ziele=urteil.ziele,
            )
        except HomePilotError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err
        return {
            "ok": True,
            "timer": timers_module.oeffentlich(entry),
            "timers": hub.timers.anzeigen(),
        }

    @app.delete("/api/timers/{timer_id}")
    async def cancel_timer(timer_id: str, request: Request) -> dict[str, Any]:
        require(request, Capability.CONTROL)
        if not hub.timers.cancel(timer_id):
            raise HTTPException(status_code=404, detail="Diesen Timer gibt es nicht (mehr).")
        return {"ok": True, "timers": hub.timers.anzeigen()}

    # Die zwei Griffe der Sperrbildschirm-Karte (Punkt 605 der Werkbank).
    # Als POST, obwohl es das DELETE oben schon gibt: Der Knopf auf der
    # Live-Karte kann nur POST (targets/widget/index.swift,
    # KartenBefehlIntent ruft hubPost) - dieselbe Arbeitsteilung wie bei
    # den Sauger-Knöpfen.
    @app.post("/api/timers/{timer_id}/abbrechen")
    async def stop_timer(timer_id: str, request: Request) -> dict[str, Any]:
        require(request, Capability.CONTROL)
        if not hub.timers.cancel(timer_id):
            raise HTTPException(status_code=404, detail="Diesen Timer gibt es nicht (mehr).")
        return {"ok": True, "timers": hub.timers.anzeigen()}

    @app.post("/api/timers/{timer_id}/verlaengern")
    async def extend_timer(
        timer_id: str,
        request: Request,
        # Ohne Body gültig - der Karten-Knopf schickt fünf Minuten, die
        # Uhr oder ein Kurzbefehl dürfen es ohne Angabe.
        body: TimerExtendRequest | None = None,
    ) -> dict[str, Any]:
        require(request, Capability.CONTROL)
        try:
            entry = hub.timers.extend(timer_id, body.minutes if body else 5)
        except HomePilotError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err
        if entry is None:
            raise HTTPException(status_code=404, detail="Diesen Timer gibt es nicht (mehr).")
        return {
            "ok": True,
            "timer": timers_module.oeffentlich(entry),
            "timers": hub.timers.anzeigen(),
        }

    # ── Gäste-WLAN ─────────────────────────────────────────────────────────

    @app.get("/api/wifi")
    async def guest_wifi(request: Request) -> dict[str, Any]:
        """Der Gäste-WLAN-Zugang als QR-Inhalt - für die Benutzerverwaltung.

        Kommt aus der config.yaml (guest_wifi) und ist bewusst für alle
        Angemeldeten sichtbar: Wer das WLAN zeigt, zeigt es einem Gast.
        """
        require(request, Capability.CONTROL)
        wifi = hub.config.guest_wifi or {}
        ssid = str(wifi.get("ssid") or "")
        password = str(wifi.get("password") or "")
        # Captive Portal (z.B. UniFi-Hotspot): Das Netz ist offen, der QR
        # verbindet nur - das Portal-Passwort steht als Text daneben.
        portal = str(wifi.get("portal_password") or "")
        open_network = str(wifi.get("auth") or "").lower() in ("open", "nopass") or (
            not password and bool(portal)
        )
        if not ssid or (not password and not open_network):
            raise HTTPException(
                status_code=404,
                detail="Kein Gäste-WLAN hinterlegt (guest_wifi in der config.yaml).",
            )
        return {
            "ssid": ssid,
            "password": password,
            "portal_password": portal,
            "open": open_network,
            "payload": qr_module.wifi_payload(
                ssid,
                password,
                bool(wifi.get("hidden")),
                open_network=open_network,
            ),
        }

    def unifi_service():
        """Die UniFi-Anbindung - oder ein lesbares 404."""
        service = hub.integrations.get("unifi")
        if service is None or not hasattr(service, "list_vouchers"):
            raise HTTPException(
                status_code=404,
                detail="Voucher brauchen die UniFi-Anbindung (integration: unifi).",
            )
        return service

    @app.get("/api/wifi/vouchers")
    async def list_wifi_vouchers(request: Request) -> dict[str, Any]:
        require(request, Capability.CONTROL)
        try:
            return {"vouchers": await unifi_service().list_vouchers()}
        except HTTPException:
            raise
        except Exception as err:
            raise HTTPException(
                status_code=502, detail=f"UniFi-Controller: {err}"
            ) from err

    @app.post("/api/wifi/vouchers")
    async def create_wifi_voucher(body: VoucherRequest, request: Request) -> dict[str, Any]:
        """Einen Einmal-Gutschein fürs Captive Portal ausstellen.

        Aus der App statt aus dem Controller: Besuch bekommt Tür, WLAN und
        Gutschein aus derselben Karte. Einmal-Codes, damit ein
        weitergereichter Zettel nicht zur Dauerkarte wird.
        """
        user = require(request, Capability.CONTROL)
        hours = max(0.5, min(24 * 30, float(body.hours)))
        try:
            voucher = await unifi_service().create_voucher(
                round(hours * 60), note=body.note.strip() or f"Gast ({user.name})"
            )
        except HTTPException:
            raise
        except Exception as err:
            raise HTTPException(
                status_code=502, detail=f"UniFi-Controller: {err}"
            ) from err
        return {"ok": True, "voucher": voucher}

    # ── Der Aufkleber: Gutschein ziehen ohne Konto ─────────────────────────
    #
    # Bis hierher konnte einen Gutschein nur ziehen, wer selbst ein Konto
    # hat - der Gast stand daneben und wartete, bis ihm jemand einen Code
    # vorlas. Jetzt hängt im Flur ein QR-Code; wer ihn scannt, bekommt
    # seinen eigenen. Warum der Aufkleber nur die Adresse trägt und nicht
    # den Code, steht in core/wlanschein.py.

    def sticker_token() -> str:
        """Das Geheimnis im Aufkleber - beim ersten Blick angelegt.

        Nicht in der config.yaml: Es wird gewechselt, wenn ein Aufkleber
        aus dem Verkehr soll, und dafür soll niemand eine Datei
        bearbeiten müssen.
        """
        for entry in hub.data.get("wifi_sticker"):
            if isinstance(entry, dict) and entry.get("token"):
                return str(entry["token"])
        token = wlanschein.token_neu()
        hub.data.set("wifi_sticker", [{"token": token, "created": time.time()}])
        return token

    def sticker_basis() -> str:
        """Wohin der Aufkleber zeigt.

        Die öffentliche Adresse und nicht die im Haus: Der Gast scannt,
        bevor er im WLAN ist - er hängt am Mobilfunk und käme an eine
        192.168er-Adresse gar nicht heran. Fehlt sie, bleibt die
        Hausadresse als Notnagel; sie taugt für das Wandpanel und für
        einen Gast, der schon im Netz ist.
        """
        aussen = str((hub.config.push or {}).get("public_url") or "").strip()
        if aussen:
            return aussen
        return f"http://{qr_module.local_ip()}:{hub.config.api.port}"

    @app.get("/api/wifi/sticker")
    async def wifi_sticker(request: Request) -> dict[str, Any]:
        """Was auf den Aufkleber gehört - und ob er funktionieren kann."""
        require(request, Capability.CONTROL)
        token = sticker_token()
        aussen = bool(str((hub.config.push or {}).get("public_url") or "").strip())
        unifi = hub.integrations.get("unifi")
        jetzt = time.time()
        gueltig, _ = wlanschein.aufteilen(hub.data.get("wifi_vouchers"), jetzt)
        return {
            "url": wlanschein.sticker_url(sticker_basis(), token),
            # Ohne öffentliche Adresse zeigt der Aufkleber ins Hausnetz -
            # das muss dranstehen, sonst hängt er im Flur und tut nichts.
            "public": aussen,
            "unifi": unifi is not None and hasattr(unifi, "create_voucher"),
            "hours": wlanschein.GUELTIG_STUNDEN,
            "open": [
                {**eintrag, "left": wlanschein.restsatz(eintrag, jetzt)}
                for eintrag in gueltig
            ],
        }

    @app.post("/api/wifi/sticker/rotate")
    async def rotate_wifi_sticker(request: Request) -> dict[str, Any]:
        """Einen neuen Aufkleber - der alte gilt ab sofort nicht mehr.

        EDIT_CONFIG und nicht CONTROL: Wer das drückt, macht jeden
        ausgedruckten Aufkleber im Haus ungültig.
        """
        require(request, Capability.EDIT_CONFIG)
        hub.data.set(
            "wifi_sticker", [{"token": wlanschein.token_neu(), "created": time.time()}]
        )
        return await wifi_sticker(request)

    def _gastseite(inhalt: str, status: int = 200) -> Response:
        return Response(
            content=inhalt, status_code=status, media_type="text/html; charset=utf-8"
        )

    def _wlan_daten() -> tuple[str, str | None]:
        """SSID und der QR zum Verbinden - beides darf fehlen."""
        wifi = hub.config.guest_wifi or {}
        ssid = str(wifi.get("ssid") or "")
        if not ssid:
            return "", None
        password = str(wifi.get("password") or "")
        offen = str(wifi.get("auth") or "").lower() in ("open", "nopass") or (
            not password and bool(wifi.get("portal_password"))
        )
        return ssid, wlanschein.wlanbild(
            qr_module.wifi_payload(
                ssid, password, bool(wifi.get("hidden")), open_network=offen
            )
        )

    def _sticker_pruefen(token: str, request: Request) -> Response | None:
        """Bremse und Token - oder eine Seite, die sagt, was los ist."""
        adresse = throttle_module.client_address(request)
        if throttle.blocked_for(adresse) > 0:
            return _gastseite(
                wlanschein.fehlerseite(
                    "Zu viele Versuche.", "Bitte in ein paar Minuten nochmal."
                ),
                status=429,
            )
        if not secrets.compare_digest(token, sticker_token()):
            # Derselbe Satz wie bei einem abgelaufenen Aufkleber: Wer
            # Adressen durchprobiert, soll aus der Antwort nichts lernen.
            throttle.failed(adresse)
            return _gastseite(
                wlanschein.fehlerseite(
                    "Dieser Code gilt nicht mehr.",
                    "Frag im Haus nach dem aktuellen Aufkleber.",
                ),
                status=410,
            )
        return None

    @app.get("/gast/wlan/{token}")
    async def wlan_frage(token: str, request: Request) -> Response:
        """Die Seite *zeigen* - und ausdrücklich noch nichts ziehen.

        Dieselbe Falle wie beim Einmal-Link zur Türe (routes/passes.py):
        Wer eine Adresse teilt oder scannt, dessen Vorschau bauen
        Messenger, Mailserver und Virenscanner mit einem ganz normalen
        GET. Ein GET, der zieht, verbrennt Gutscheine, bevor ein Mensch
        die Seite gesehen hat.
        """
        fehler = _sticker_pruefen(token, request)
        if fehler is not None:
            return fehler
        ssid, _ = _wlan_daten()
        return _gastseite(wlanschein.frageseite(ssid))

    @app.post("/gast/wlan/{token}")
    async def wlan_ziehen(token: str, request: Request) -> Response:
        """Einen frischen Gutschein ziehen - ohne Anmeldung, einmal gültig."""
        fehler = _sticker_pruefen(token, request)
        if fehler is not None:
            return fehler
        adresse = throttle_module.client_address(request)

        unifi = hub.integrations.get("unifi")
        if unifi is None or not hasattr(unifi, "create_voucher"):
            return _gastseite(
                wlanschein.fehlerseite(
                    "Gerade nicht möglich.",
                    "Der Hub kann im Moment keine Gutscheine ausstellen. "
                    "Frag kurz im Haus nach.",
                ),
                status=503,
            )

        jetzt = time.time()
        buch = hub.data.get("wifi_vouchers")
        if wlanschein.zu_viele(buch, jetzt):
            # Nicht dem Gast anlasten: Er hat nichts falsch gemacht, und
            # der Satz soll ihn zu jemandem schicken, der helfen kann.
            log.warning(
                "Gäste-WLAN: %s offene Gutscheine - weiterer Versuch von %s abgewiesen",
                wlanschein.HOECHSTENS_OFFEN,
                adresse,
            )
            return _gastseite(
                wlanschein.fehlerseite(
                    "Gerade nicht möglich.",
                    "Es sind schon sehr viele Codes offen. Frag kurz im Haus nach.",
                ),
                status=429,
            )

        try:
            voucher = await unifi.create_voucher(
                wlanschein.GUELTIG_STUNDEN * 60, note="Gast (Aufkleber)"
            )
        except Exception as err:
            log.warning("Gäste-WLAN: Gutschein nicht ausgestellt: %s", err)
            return _gastseite(
                wlanschein.fehlerseite(
                    "Gerade nicht möglich.",
                    "Der WLAN-Controller antwortet nicht. Frag kurz im Haus nach.",
                ),
                status=502,
            )

        eintrag = wlanschein.eintragen(buch, voucher, jetzt, adresse)
        hub.data.set("wifi_vouchers", eintrag)
        throttle.succeeded(adresse)

        # Hängt der Gast schon im offenen Gästenetz, schaltet ihn der Hub
        # gleich frei - den Code abzutippen ist dann eine Hürde ohne
        # Gewinn: Mit dem Aufkleber hat er sich längst ausgewiesen, und
        # genau diesen Weg ginge das Portal nach dem Eintippen auch.
        # Scheitert es (Gast am Mobilfunk, Controller mault), bleibt es
        # bei der Anleitung - deshalb wird der Gutschein in jedem Fall
        # ausgestellt und nicht erst, wenn das Freischalten misslingt.
        angemeldet = False
        try:
            mac = await unifi.guest_mac(adresse)
            if mac:
                await unifi.authorize_guest(mac, wlanschein.GUELTIG_STUNDEN * 60)
                angemeldet = True
        except Exception as err:
            log.warning("Gäste-WLAN: Direktes Freischalten misslang: %s", err)

        log.warning(
            "Gäste-WLAN: Gutschein gezogen von %s%s",
            adresse,
            " (Gerät gleich freigeschaltet)" if angemeldet else "",
        )
        ssid, bild = _wlan_daten()
        return _gastseite(
            wlanschein.codeseite(
                str(voucher.get("code") or ""),
                wlanschein.restsatz(eintrag[0], jetzt),
                ssid,
                bild,
                angemeldet=angemeldet,
            )
        )

    # ── Das Portal selbst: der Weg ohne Aufkleber ──────────────────────────
    #
    # Der Aufkleber setzt voraus, dass der Gast schon im Netz hängt - sonst
    # erreicht er den Hub gar nicht. Also muss er sich erst verbinden, das
    # Portal-Fenster wegtippen und dann scannen: ein Schritt zu viel, und
    # ausgerechnet der unerklärlichste.
    #
    # Der Controller kann das Fenster stattdessen auf eine eigene Seite
    # zeigen lassen («External Portal Server»). Dann geht beim Verbinden
    # diese Seite von selbst auf, und ein Druck genügt. Der Controller
    # hängt dabei die MAC des Geräts an die Adresse - der Hub muss sie
    # nicht mehr über die IP erraten.
    #
    # Der Pfad ist nicht frei gewählt: Genau dorthin leitet UniFi um
    # (/guest/s/<site>/?id=…&ap=…&t=…&url=…&ssid=…).

    async def _portal_zeigen(request: Request) -> Response:
        """Das Fenster, das beim Verbinden aufgeht - noch ohne Wirkung.

        Nichts wird hier freigeschaltet: Das Fenster geht bei jedem
        Telefon auf, das im Vorbeigehen das offene Netz sieht.
        """
        ssid, _ = _wlan_daten()
        return _gastseite(wlanschein.portalseite(ssid))

    async def _portal_freischalten(request: Request) -> Response:
        """Ein Druck auf «Verbinden» - das Gerät ins Netz lassen."""
        adresse = throttle_module.client_address(request)
        if throttle.blocked_for(adresse) > 0:
            return _gastseite(
                wlanschein.fehlerseite(
                    "Zu viele Versuche.", "Bitte in ein paar Minuten nochmal."
                ),
                status=429,
            )

        unifi = hub.integrations.get("unifi")
        if unifi is None or not hasattr(unifi, "authorize_guest"):
            return _gastseite(
                wlanschein.fehlerseite(
                    "Gerade nicht möglich.",
                    "Der Hub erreicht den WLAN-Controller nicht. "
                    "Frag kurz im Haus nach.",
                ),
                status=503,
            )

        # Die MAC nennt der Controller in der Adresse; fehlt sie (weil
        # jemand die Seite von Hand aufruft), bleibt der Weg über die IP.
        mac = wlanschein.mac_aus_id(request.query_params.get("id"))
        try:
            if mac:
                # Die Adresse könnte auch jemand anders aufrufen - darum
                # gilt nur, was der Controller selbst als Gast führt.
                if not await unifi.guest_waiting(mac):
                    mac = None
            else:
                mac = await unifi.guest_mac(adresse)
            if mac:
                await unifi.authorize_guest(mac, wlanschein.GUELTIG_STUNDEN * 60)
        except Exception as err:
            log.warning("Gäste-WLAN: Portal-Freischaltung misslang: %s", err)
            mac = None

        ssid, _ = _wlan_daten()
        if not mac:
            throttle.failed(adresse)
            return _gastseite(
                wlanschein.fehlerseite(
                    "Das hat nicht geklappt.",
                    "Verbinde dich zuerst mit dem Gästenetz und versuch es "
                    "dann nochmal. Hilft das nicht, frag kurz im Haus nach.",
                ),
                status=409,
            )

        throttle.succeeded(adresse)
        log.warning("Gäste-WLAN: %s über das Portal freigeschaltet", mac)
        return _gastseite(wlanschein.portalerfolg(ssid))

    @app.get("/guest/s/{site}")
    async def portal_zeigen(site: str, request: Request) -> Response:
        return await _portal_zeigen(request)

    @app.post("/guest/s/{site}")
    async def portal_freischalten(site: str, request: Request) -> Response:
        return await _portal_freischalten(request)

    @app.get("/gast/portal")
    async def portal_zeigen_kurz(request: Request) -> Response:
        """Derselbe Weg unter lesbarer Adresse - fürs Ausprobieren."""
        return await _portal_zeigen(request)

    @app.post("/gast/portal")
    async def portal_freischalten_kurz(request: Request) -> Response:
        return await _portal_freischalten(request)

    @app.delete("/api/wifi/vouchers/{voucher_id}")
    async def delete_wifi_voucher(voucher_id: str, request: Request) -> dict[str, Any]:
        require(request, Capability.CONTROL)
        try:
            await unifi_service().delete_voucher(voucher_id)
        except HTTPException:
            raise
        except Exception as err:
            raise HTTPException(
                status_code=502, detail=f"UniFi-Controller: {err}"
            ) from err
        return {"ok": True}

    # ── Lautsprecher ───────────────────────────────────────────────────────

    @app.get("/api/speakers")
    async def list_speakers(request: Request) -> dict[str, Any]:
        """Boxen und Gruppen im Netz, plus was der Hub schon eingebunden hat.

        Wichtig zur Einordnung: Synchron spielen mehrere Boxen nur als echte
        Google-Lautsprechergruppe. Die entsteht einmalig in der Google-Home-App
        und meldet sich danach im Netz als ein einzelnes Cast-Gerät – der Hub
        kann sie benutzen, aber nicht selbst herstellen. Selbst an mehrere
        Boxen zu senden ergäbe hörbaren Versatz.
        """
        require(request, Capability.EDIT_CONFIG)
        cast = hub.integrations.get("google_cast")
        found: list[dict[str, Any]] = []
        if cast is not None and hasattr(cast, "discover"):
            try:
                found = await cast.discover()
            except Exception as err:
                log.warning("Cast-Suche fehlgeschlagen: %s", err)

        configured = {
            entity.name: entity
            for entity in hub.registry.all()
            if entity.kind == "media_player"
        }
        for entry in found:
            entity = configured.get(entry["name"])
            entry["entity_id"] = entity.id if entity is not None else None
            # Der in der App vergebene Name, falls er vom Netz-Namen
            # abweicht - die Lautsprecher-Seite zeigt ihn daneben und
            # bietet dort das Umbenennen an.
            entry["app_name"] = (
                entity.label
                if entity is not None and entity.label != entry["name"]
                else None
            )
        return {
            "speakers": found,
            # Boxen, die der Hub kennt, aber die Suche nicht gefunden hat –
            # etwa in einem anderen Netzsegment.
            "configured": sorted(configured),
        }

    @app.post("/api/speakers/adopt")
    async def adopt_speaker(body: SpeakerRequest, request: Request) -> dict[str, Any]:
        """Eine gefundene Box oder Gruppe in die config.yaml eintragen.

        Ergänzt genau zwei Zeilen im google_cast-Block; Kommentare und
        Reihenfolge der Datei bleiben, wie sie waren. Geprüft wird das
        Ergebnis wie jede Änderung über den Editor – eine kaputte
        config.yaml darf nie auf der Platte landen.
        """
        require(request, Capability.EDIT_CONFIG)
        path = Path(config_path())
        try:
            content = path.read_text(encoding="utf-8")
        except OSError as err:
            raise HTTPException(
                status_code=500, detail=f"Konfiguration nicht lesbar: {err}"
            ) from err
        updated = add_cast_device(content, body.name, body.host, body.port)
        if updated == content:
            # Schon eingetragen: kein Fehler, aber auch kein Neustart nötig.
            return {"ok": True, "restart_required": False, "already": True}
        result = save_config(updated)
        return {**result, "already": False}

    @app.get("/api/speakers/members")
    async def speaker_members(
        host: str, request: Request, port: int = 8009
    ) -> dict[str, Any]:
        """Mitglieder einer Google-Lautsprechergruppe."""
        require(request, Capability.EDIT_CONFIG)
        cast = hub.integrations.get("google_cast")
        if cast is None or not hasattr(cast, "group_members"):
            raise HTTPException(status_code=503, detail="Cast-Integration nicht geladen")
        return {"members": await cast.group_members(host, port)}

