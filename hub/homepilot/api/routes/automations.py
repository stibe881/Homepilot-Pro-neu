"""Szenen und Abläufe – samt Papierkorb und früheren Fassungen.

Herausgelöst aus server.py (Punkt 16 der Werkbank): eine Datei je
Sachgebiet statt 3800 Zeilen am Stück. Die Routen selbst sind unverändert
- register() bekommt app und den geteilten Kontext (ctx) und hängt sie an.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from fastapi import (
    FastAPI,
    HTTPException,
    Request,
    Response,
)

from ...core import ablaufpruefung, bildarchiv, szenenausgang, zugriff
from ...core import automation as automation_module
from ...core import babysitter as babysitter_module
from ...core import editversions as editversions_module
from ...core import konflikte as konflikte_module
from ...core import trash as trash_module
from ...core import verwaist as verwaist_module
from ...core import vorlagen as vorlagen_module
from ...core.errors import HomePilotError
from ...core.users import Capability, Role
from ..context import ApiContext
from ..models import (
    AutomationRequest,
    BabysitterAllowRequest,
    BabysitterRequest,
    ConflictAckRequest,
    PauseRequest,
    ProbeStepRequest,
    RestoreVersionRequest,
    SceneRequest,
    SnoozeRequest,
    TemplateHideRequest,
    TemplateRequest,
)

log = logging.getLogger(__name__)

def register(app: FastAPI, ctx: ApiContext) -> None:
    hub = ctx.hub
    current_user = ctx.current_user
    require = ctx.require
    _user_name = ctx.user_name

    # ── Vorlagen ───────────────────────────────────────────────────────────

    @app.get("/api/automations/templates")
    async def list_templates(request: Request) -> dict[str, Any]:
        """Eigene Vorlagen und die ausgeblendeten eingebauten.

        Die eingebauten baut die App selbst aus dem Gerätebestand; der Hub
        sagt nur, welche davon niemand mehr sehen will.
        """
        require(request, Capability.EDIT_AUTOMATIONS)
        roh = hub.data.get(vorlagen_module.KEY)
        return {
            "templates": vorlagen_module.eigene(roh),
            "hidden": vorlagen_module.versteckte(roh),
        }

    @app.post("/api/automations/templates")
    async def save_template(body: TemplateRequest, request: Request) -> dict[str, Any]:
        """Eine eigene Vorlage anlegen oder ändern."""
        user = require(request, Capability.EDIT_AUTOMATIONS)
        roh = hub.data.get(vorlagen_module.KEY)
        neu, kennung = vorlagen_module.speichern(
            roh, {**body.draft, "icon": body.icon}, body.id, user.name, time.time()
        )
        hub.data.set(vorlagen_module.KEY, neu)
        return {
            "ok": True,
            "id": kennung,
            "templates": vorlagen_module.eigene(neu),
            "hidden": vorlagen_module.versteckte(neu),
        }

    @app.delete("/api/automations/templates/{template_id}")
    async def delete_template(template_id: str, request: Request) -> dict[str, Any]:
        """Eine eigene Vorlage löschen."""
        require(request, Capability.EDIT_AUTOMATIONS)
        neu = vorlagen_module.entfernen(hub.data.get(vorlagen_module.KEY), template_id)
        hub.data.set(vorlagen_module.KEY, neu)
        return {
            "ok": True,
            "templates": vorlagen_module.eigene(neu),
            "hidden": vorlagen_module.versteckte(neu),
        }

    @app.post("/api/automations/templates/hidden")
    async def hide_template(body: TemplateHideRequest, request: Request) -> dict[str, Any]:
        """Eine eingebaute Vorlage ausblenden - oder wieder hervorholen."""
        require(request, Capability.EDIT_AUTOMATIONS)
        neu = vorlagen_module.ausblenden(
            hub.data.get(vorlagen_module.KEY), body.label, body.on
        )
        hub.data.set(vorlagen_module.KEY, neu)
        return {
            "ok": True,
            "templates": vorlagen_module.eigene(neu),
            "hidden": vorlagen_module.versteckte(neu),
        }

    @app.get("/api/automations/conflicts")
    async def automation_conflicts(request: Request) -> dict[str, Any]:
        """Abläufe, die dasselbe Gerät gegensätzlich schalten.

        Kein Fehler – manchmal ist genau das gewollt. Aber wenn nachts das
        Licht von selbst angeht, sucht man diese Liste.

        Geprüfte Zeilen lassen sich quittieren; sie stehen dann nur noch
        unter `acknowledged`. Sonst verdecken acht gewollte Widersprüche
        den einen, der es nicht ist.
        """
        require(request, Capability.EDIT_AUTOMATIONS)
        alle = automation_module.find_conflicts(hub.automations.automations)
        # Quittungen zu Widersprüchen, die es nicht mehr gibt, fliegen
        # beim Nachsehen raus - ohne eigene Aufräumrunde.
        uebrig = konflikte_module.aufraeumen(hub.data.get(konflikte_module.KEY), alle)
        if uebrig is not None:
            hub.data.set(konflikte_module.KEY, uebrig)
        offen, erledigt = konflikte_module.teilen(
            alle, hub.data.get(konflikte_module.KEY)
        )
        return {"conflicts": offen, "acknowledged": erledigt}

    @app.post("/api/automations/conflicts/ack")
    async def acknowledge_conflict(
        body: ConflictAckRequest, request: Request
    ) -> dict[str, Any]:
        """Eine Zeile abhaken - oder die Quittung wieder zurücknehmen.

        Die Quittung gilt fürs Haus, nicht für die Person: Wer prüft,
        prüft für alle. Wer sie zurücknimmt, holt die Zeile für alle
        zurück.
        """
        user = require(request, Capability.EDIT_AUTOMATIONS)
        roh = hub.data.get(konflikte_module.KEY)
        if body.on:
            neu = konflikte_module.quittieren(roh, body.key, user.name, time.time())
        else:
            neu = konflikte_module.zuruecknehmen(roh, body.key)
        hub.data.set(konflikte_module.KEY, neu)
        alle = automation_module.find_conflicts(hub.automations.automations)
        offen, erledigt = konflikte_module.teilen(alle, neu)
        return {"ok": True, "conflicts": offen, "acknowledged": erledigt}

    @app.get("/api/automations/agenda")
    async def automation_agenda(request: Request) -> dict[str, Any]:
        """Was das Haus heute vorhat (Punkt 163) - das Tagesband der App."""
        require(request, Capability.VIEW_AUTOMATIONS)
        return {"agenda": hub.automations.tagesplan()}

    @app.get("/api/automations/{automation_id}/diagnose")
    async def automation_diagnose(automation_id: str, request: Request) -> dict[str, Any]:
        """Warum schweigt dieser Ablauf?

        Der Lauf-Verlauf sagt, was gelaufen ist – nicht, ob der Auslöser
        überhaupt ankam. Genau das ist aber der häufigere Fall: ein Melder
        mit leerer Batterie, ein falscher Kanal, ein Zustand, den das Gerät
        nie meldet. Hier steht je Auslöser, wann er zuletzt gefeuert hat
        und wann sich sein Gerät zuletzt überhaupt gemeldet hat.
        """
        require(request, Capability.VIEW_AUTOMATIONS)
        bericht = hub.automations.diagnose(automation_id)
        if bericht is None:
            raise HTTPException(status_code=404, detail="Ablauf nicht gefunden")
        return bericht

    @app.get("/api/automations/{automation_id}/runs")
    async def automation_runs(automation_id: str, request: Request) -> dict[str, Any]:
        """Der Verlauf genau dieses Ablaufs – was er tat und was nicht."""
        require(request, Capability.EDIT_AUTOMATIONS)
        return {
            "runs": [
                run
                for run in hub.automations.runs
                if run.get("automation_id") == automation_id
            ][:50]
        }

    # ── Papierkorb ─────────────────────────────────────────────────────────

    @app.get("/api/trash")
    async def list_trash(request: Request) -> dict[str, Any]:
        require(request, Capability.EDIT_AUTOMATIONS)
        rows = trash_module.purge(hub.data.get("trash"))
        hub.data.set("trash", rows)
        return {
            "trash": [
                {k: v for k, v in row.items() if k != "item"} | {"id": (row.get("item") or {}).get("id")}
                for row in rows
            ],
            "keep_days": trash_module.KEEP_DAYS,
        }

    @app.post("/api/trash/{kind}/{item_id}/restore")
    async def restore_from_trash(kind: str, item_id: str, request: Request) -> dict[str, Any]:
        """Gelöschtes zurückholen – es landet wieder dort, wo es herkam."""
        require(request, Capability.EDIT_AUTOMATIONS)
        if kind not in ("scene", "automation"):
            raise HTTPException(status_code=400, detail="Unbekannte Art")
        row, rest = trash_module.take(hub.data.get("trash"), kind, item_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Nicht (mehr) im Papierkorb")
        key = "scenes" if kind == "scene" else "automations"
        existing = hub.data.get(key)
        if any(entry.get("id") == item_id for entry in existing):
            raise HTTPException(status_code=409, detail="Gibt es schon wieder")
        hub.data.set(key, [*existing, row["item"]])
        hub.data.set("trash", rest)
        if kind == "scene":
            hub.reload_scenes()
        else:
            await hub.reload_automations()
        return {"ok": True, "restored": row["name"]}

    @app.delete("/api/trash")
    async def empty_trash(request: Request) -> dict[str, Any]:
        require(request, Capability.EDIT_AUTOMATIONS)
        hub.data.set("trash", [])
        return {"ok": True}

    # ── Frühere Fassungen (das Gegenstück zum Papierkorb fürs Überschreiben) ──

    @app.get("/api/edit-history/{kind}/{item_id}")
    async def list_edit_versions(
        kind: str, item_id: str, request: Request
    ) -> dict[str, Any]:
        require(request, Capability.EDIT_AUTOMATIONS)
        if kind not in ("scene", "automation"):
            raise HTTPException(status_code=400, detail="Unbekannte Art")
        rows = editversions_module.versions_of(
            hub.data.get("edit_versions"), kind, item_id
        )
        # Ohne den vollen Inhalt: Die App braucht Zeitpunkt und Urheber,
        # zurückgeholt wird über den Zeitstempel.
        return {
            "versions": [
                {k: v for k, v in row.items() if k != "item"} for row in rows
            ]
        }

    @app.post("/api/edit-history/{kind}/{item_id}/restore")
    async def restore_edit_version(
        kind: str, item_id: str, body: RestoreVersionRequest, request: Request
    ) -> dict[str, Any]:
        """Eine frühere Fassung zurückholen.

        Der jetzige Stand wird dabei selbst zur Fassung - Zurückholen ist
        damit ebenso wenig endgültig wie das Speichern davor.
        """
        require(request, Capability.EDIT_AUTOMATIONS)
        if kind not in ("scene", "automation"):
            raise HTTPException(status_code=400, detail="Unbekannte Art")
        rows = hub.data.get("edit_versions")
        row = editversions_module.find(rows, kind, item_id, body.at)
        if row is None:
            raise HTTPException(status_code=404, detail="Fassung nicht (mehr) da")
        key = "scenes" if kind == "scene" else "automations"
        stored = hub.data.get(key)
        current = next((entry for entry in stored if entry.get("id") == item_id), None)
        if current is None:
            raise HTTPException(
                status_code=404,
                detail="Nur in der App angelegte Einträge haben Fassungen",
            )
        hub.data.set(
            "edit_versions",
            editversions_module.remember(rows, kind, current, _user_name(request)),
        )
        hub.data.set(
            key,
            [row["item"] if entry.get("id") == item_id else entry for entry in stored],
        )
        if kind == "scene":
            hub.reload_scenes()
        else:
            await hub.reload_automations()
        return {"ok": True, "restored": row["name"]}

    # ── Szenen ─────────────────────────────────────────────────────────────

    @app.get("/api/scenes")
    async def list_scenes(request: Request) -> list[dict[str, Any]]:
        user = current_user(request)
        # «aktiv» und «zurücknehmbar» je Szene: Der Knopf soll zeigen,
        # ob die Szene gerade gilt, und ob ein zweiter Druck sie
        # zurücknimmt oder erneut auslöst.
        # Ausdrücklich beschriftet: Die Vereinigung mit dem Wörterbuch hätte
        # sonst den Wert-Typ «object», und mypy lehnt das Entpacken von
        # «exit_entity_ids» unten als «nicht iterierbar» ab.
        scenes: list[dict[str, Any]] = [
            scene.as_dict()
            | {
                "active": aktiv,
                "revertable": hub.scenes.umkehrbar(scene, aktiv),
                # Wann ein Nachsehen sich lohnt (Sekunden, Punkt 791) - nur
                # bei einer aktiven Szene mit Ausgang, sonst None.
                "recheck_in": hub.scenes.nachsehen_in(scene) if aktiv else None,
            }
            for scene in hub.scenes.scenes
            for aktiv in [hub.scenes.ist_aktiv(scene)]
        ]
        if user.role != Role.GUEST:
            return scenes
        # Ein Gast sieht nur Szenen, die ausschliesslich freigegebene Geräte
        # anfassen – sonst schaltete er über Umwege doch das ganze Haus.
        allowed = []
        for scene in scenes:
            # Auch das «Danach»: Wer die Szene beenden kann, schaltet dabei
            # diese Geräte - sie müssen ihm so gehören wie die der Aktionen.
            entities = [
                hub.registry.get(eid)
                for eid in [*scene["entity_ids"], *scene["exit_entity_ids"]]
            ]
            if all(
                entity is not None and user.may_see(entity.id, entity.kind, entity.integration, entity.room)
                for entity in entities
            ):
                allowed.append(scene)
        return allowed

    @app.post("/api/scenes/{scene_id}/activate")
    async def activate_scene(scene_id: str, request: Request) -> dict[str, Any]:
        user = require(request, Capability.CONTROL)
        scene = hub.scenes.get(scene_id)
        if scene is None:
            raise HTTPException(status_code=404, detail=f"Unbekannte Szene: {scene_id}")
        _szene_erlaubt(scene, user)
        return await hub.scenes.activate(scene_id)

    def _szene_erlaubt(scene: Any, user: Any) -> None:
        """Ein Gast darf nur Szenen anfassen, deren Geräte ihm gehören."""
        if user.role != Role.GUEST:
            return
        # Die Aktionen **und** das «Danach»: Beenden schaltet beides. Ein
        # Warte-Schritt im «Danach» (die Büro-Abläufe haben einen) betrifft
        # kein Gerät und hält niemanden auf.
        schritte = [
            *(action.get("entity_id") for action in scene.actions),
            *(
                action.get("entity_id")
                for action in scene.exit_actions
                if action.get("command") != "wait"
            ),
        ]
        for entity_id in schritte:
            entity = hub.registry.get(entity_id or "")
            if entity is None or not user.may_see(
                entity.id, entity.kind, entity.integration, entity.room
            ):
                raise HTTPException(status_code=403, detail="Szene nicht freigegeben")

    @app.post("/api/scenes/{scene_id}/toggle")
    async def toggle_scene(scene_id: str, request: Request) -> dict[str, Any]:
        """Auslösen oder zurücknehmen – je nachdem, was gerade gilt.

        Bewusst ein Endpunkt und nicht zwei: Entschiede die App, welcher
        der richtige ist, entschiede sie es anhand eines Standes, der
        Sekunden alt sein kann - und löste die Szene ein zweites Mal
        aus, statt sie zurückzunehmen.
        """
        user = require(request, Capability.CONTROL)
        scene = hub.scenes.get(scene_id)
        if scene is None:
            raise HTTPException(status_code=404, detail=f"Unbekannte Szene: {scene_id}")
        _szene_erlaubt(scene, user)
        try:
            return await hub.scenes.toggle(scene_id)
        except HomePilotError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err

    @app.post("/api/scenes/{scene_id}/revert")
    async def revert_scene(scene_id: str, request: Request) -> dict[str, Any]:
        """Nur zurücknehmen – für den Fall, dass man es ausdrücklich will."""
        user = require(request, Capability.CONTROL)
        scene = hub.scenes.get(scene_id)
        if scene is None:
            raise HTTPException(status_code=404, detail=f"Unbekannte Szene: {scene_id}")
        _szene_erlaubt(scene, user)
        try:
            return await hub.scenes.revert(scene_id)
        except HomePilotError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err

    def stored_scenes() -> list[dict[str, Any]]:
        return hub.data.get("scenes")

    def validate_scene_actions(actions: list[dict[str, Any]]) -> None:
        if not actions:
            raise HTTPException(status_code=400, detail="Eine Szene braucht Aktionen")
        for action in actions:
            if not action.get("command"):
                raise HTTPException(
                    status_code=400,
                    detail="Jede Aktion braucht 'entity_id' und 'command'",
                )
            # Ein Warte-Schritt betrifft kein Gerät (Punkt 658).
            if action.get("command") != "wait" and not action.get("entity_id"):
                raise HTTPException(
                    status_code=400,
                    detail="Jede Aktion braucht 'entity_id' und 'command'",
                )
            # Die Beilage ist ein Wörterbuch. Ein Text darin liesse sich
            # speichern, und danach wüsste jede Abfrage der Szenen nicht
            # mehr, was sie damit anfangen soll (Punkt 791).
            if action.get("data") is not None and not isinstance(action.get("data"), dict):
                raise HTTPException(
                    status_code=400,
                    detail="'data' einer Aktion muss ein Wörterbuch sein",
                )

    def validate_exit_actions(actions: list[dict[str, Any]]) -> None:
        """Das «Danach» hat dieselbe Form wie die Aktionen - nur darf es leer sein."""
        for action in actions:
            if not szenenausgang.aktion_ok(action):
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Jeder Schritt unter «Danach» braucht 'entity_id' und 'command', "
                        "'data' ein Wörterbuch"
                    ),
                )

    def ausgang_felder(body: SceneRequest, bisher: dict[str, Any] | None) -> dict[str, Any]:
        """Ausgang und «Danach» für den gespeicherten Eintrag (Punkt 791).

        * «Löst nur aus»: beides wird verworfen. Eine Handlung hat keinen
          zweiten Druck, und ein stehengebliebenes «Danach» liefe sonst
          irgendwann überraschend, wenn jemand die Szene wieder
          umschaltet.
        * Fehlt ein Feld in der Anfrage (ein älterer Client, der die Felder
          nicht kennt), bleibt der gespeicherte Wert stehen: Wer in einer
          alten App den Namen ändert, soll nicht den Ausgang der
          Büro-Abläufe verlieren.
        """
        if not body.toggles:
            return {"exit_mode": szenenausgang.EXIT_RESTORE, "exit_actions": []}
        gesetzt = body.model_fields_set
        alt = bisher or {}
        modus = body.exit_mode if "exit_mode" in gesetzt else alt.get("exit_mode")
        danach = body.exit_actions if "exit_actions" in gesetzt else alt.get("exit_actions")
        return {
            "exit_mode": szenenausgang.exit_mode_lesen(modus),
            "exit_actions": szenenausgang.exit_actions_lesen(danach),
        }

    @app.post("/api/scenes")
    async def create_scene(body: SceneRequest, request: Request) -> dict[str, Any]:
        user = require(request, Capability.EDIT_AUTOMATIONS)
        validate_scene_actions(body.actions)
        validate_exit_actions(body.exit_actions)
        import secrets as _secrets

        entry = {
            "id": f"app_{_secrets.token_hex(4)}",
            "name": body.name,
            "icon": body.icon,
            "actions": body.actions,
            "room": body.room,
            "on_start": body.on_start,
            "transition": body.transition,
            "toggles": body.toggles,
            "auto_off": body.auto_off,
            "category": body.category,
            **ausgang_felder(body, None),
        }
        hub.data.set("scenes", [*stored_scenes(), entry])
        hub.reload_scenes()
        hub.aenderungen.merken(user, "szene", "angelegt", body.name)
        return {"scene": entry}

    @app.put("/api/scenes/{scene_id}")
    async def update_scene(
        scene_id: str, body: SceneRequest, request: Request
    ) -> dict[str, Any]:
        require(request, Capability.EDIT_AUTOMATIONS)
        validate_scene_actions(body.actions)
        validate_exit_actions(body.exit_actions)
        stored = stored_scenes()
        if not any(entry["id"] == scene_id for entry in stored):
            # Aus der config.yaml stammende gehören der Datei, nicht der App.
            raise HTTPException(
                status_code=404,
                detail="Nur in der App angelegte Szenen lassen sich hier ändern",
            )
        # Die bisherige Fassung aufheben - Überschreiben soll so wenig
        # endgültig sein wie Löschen (dafür gibt es den Papierkorb).
        bisher = next(entry for entry in stored if entry["id"] == scene_id)
        hub.data.set(
            "edit_versions",
            editversions_module.remember(
                hub.data.get("edit_versions"), "scene", bisher, _user_name(request)
            ),
        )
        updated = [
            {
                "id": scene_id,
                "name": body.name,
                "icon": body.icon,
                "actions": body.actions,
                "room": body.room,
                "on_start": body.on_start,
                "transition": body.transition,
                "toggles": body.toggles,
                "auto_off": body.auto_off,
                "category": body.category,
                **ausgang_felder(body, bisher),
            }
            if entry["id"] == scene_id
            else entry
            for entry in stored
        ]
        hub.data.set("scenes", updated)
        hub.reload_scenes()
        hub.aenderungen.merken(_user_name(request), "szene", "geändert", body.name)
        return {"ok": True}

    @app.delete("/api/scenes/{scene_id}")
    async def delete_scene(scene_id: str, request: Request) -> dict[str, Any]:
        require(request, Capability.EDIT_AUTOMATIONS)
        stored = stored_scenes()
        remaining = [entry for entry in stored if entry["id"] != scene_id]
        if len(remaining) == len(stored):
            raise HTTPException(
                status_code=404,
                detail="Nur in der App angelegte Szenen lassen sich hier löschen",
            )
        gone = next(entry for entry in stored if entry["id"] == scene_id)
        hub.data.set("scenes", remaining)
        hub.data.set(
            "trash",
            trash_module.put(hub.data.get("trash"), "scene", gone, _user_name(request)),
        )
        hub.reload_scenes()
        hub.aenderungen.merken(
            _user_name(request), "szene", "gelöscht", str(gone.get("name") or scene_id)
        )
        return {"ok": True}

    # ── Automationen ───────────────────────────────────────────────────────

    @app.get("/api/automations")
    async def list_automations(request: Request) -> dict[str, Any]:
        require(request, Capability.VIEW_AUTOMATIONS)
        # Verwaiste Abläufe (Punkt 262): «zuletzt gefeuert» kommt aus dem
        # dauerhaften Speicher des Motors, nicht aus dem gedeckelten
        # Lauf-Verlauf. `orphaned` rechnet der Hub selbst aus - die
        # 90-Tage-Grenze steht nur hier (core/verwaist.py), damit App und
        # Hub nie zwei Meinungen haben.
        feuer_rows = hub.data.get(verwaist_module.STORE_KEY)
        laufend = hub.automations.laufend
        jetzt = time.time()
        gefeuert = verwaist_module.letzte_feuer(feuer_rows)
        tote = {
            row["id"]
            for row in verwaist_module.verwaiste(
                feuer_rows, hub.automations.automations, jetzt
            )
        }
        return {
            "automations": [
                # next_run (Punkt 161): «heute 21:12» in der Liste statt
                # Kopfrechnen über Sonnenuntergang plus Versatz.
                automation.as_dict()
                | {"next_run": hub.automations.next_run(automation)}
                # Und der letzte Lauf: Die Liste zeigte bisher nur, wann
                # er das nächste Mal dran ist. «Lief er überhaupt schon?»
                # kostete einen zweiten Aufruf je Ablauf - also fragte
                # niemand, und ein stummer Ablauf blieb unbemerkt.
                | {"last_run": automation_module.letzter_lauf(hub.automations.runs, automation.id)}
                | {
                    "last_fired": gefeuert.get(automation.id),
                    "orphaned": automation.id in tote,
                    # Steht er gerade mitten in einem Durchgang (Punkt
                    # 461)? Nur dann zeigt die App den Abbrechen-Knopf.
                    "running": automation.id in laufend,
                }
                for automation in hub.automations.automations
            ],
            "paused_until": (
                hub.automations.paused_until.isoformat()
                if hub.automations.paused_until
                else None
            ),
            "babysitter": babysitter_module.summary(
                hub.data.get(babysitter_module.KEY),
                [automation.id for automation in hub.automations.automations],
                time.time(),
            ),
        }

    @app.get("/api/automations/babysitter")
    async def get_babysitter(request: Request) -> dict[str, Any]:
        require(request, Capability.PAUSE_AUTOMATIONS)
        return {
            "babysitter": babysitter_module.summary(
                hub.data.get(babysitter_module.KEY),
                [automation.id for automation in hub.automations.automations],
                time.time(),
            ),
            "default_hours": babysitter_module.STUNDEN_VORGABE,
        }

    @app.post("/api/automations/babysitter")
    async def set_babysitter(body: BabysitterRequest, request: Request) -> dict[str, Any]:
        """Den Babysitter-Modus ein- oder ausschalten.

        Dieselbe Berechtigung wie das Pausieren: Es ist derselbe Eingriff -
        Abläufe ruhen zu lassen -, nur gezielter.

        ``hours`` kommt aus dem früheren Gästemodus. Der stand daneben
        und tat fast dasselbe, nur gröber: Er pausierte *alle* Abläufe,
        auch die hier ausdrücklich freigegebenen. Ein Modus statt zwei -
        und die Freigabeliste gilt jetzt auch für den Besuch.

        Die Alarmanlage bleibt unberührt. Ein Modus, der sie entschärft,
        wäre kein Komfort mehr, sondern ein Loch - und wer sie für den
        Abend anders will, sagt es ihr selbst.
        """
        user = require(request, Capability.PAUSE_AUTOMATIONS)
        jetzt = time.time()
        if not body.active:
            return {"babysitter": await babysitter_module.beenden_ausfuehren(
                hub, "von Hand"
            )}

        stand = babysitter_module.starten(
            hub.data.get(babysitter_module.KEY),
            jetzt,
            stunden=body.hours,
        )
        hub.data.set(babysitter_module.KEY, babysitter_module.store(stand))
        log.info(
            "Babysitter-Modus an%s (%s)",
            f" für {babysitter_module.stunden_pruefen(body.hours)} Stunden"
            if body.hours is not None
            else " (ohne Frist)",
            user.name,
        )
        return {
            "babysitter": babysitter_module.summary(
                stand,
                [automation.id for automation in hub.automations.automations],
                jetzt,
            ),
        }

    @app.put("/api/automations/{automation_id}/babysitter")
    async def allow_babysitter(
        automation_id: str, body: BabysitterAllowRequest, request: Request
    ) -> dict[str, Any]:
        """Einen Ablauf für den Modus frei- oder zurückgeben.

        Bewusst unabhängig davon, wo der Ablauf herkommt: Auch einer aus
        der config.yaml lässt sich anhaken, ohne die Datei anzufassen.
        Die Liste liegt darum neben den Abläufen, nicht in ihnen.
        """
        require(request, Capability.PAUSE_AUTOMATIONS)
        if not any(a.id == automation_id for a in hub.automations.automations):
            raise HTTPException(status_code=404, detail="Unbekannter Ablauf")
        stand = babysitter_module.toggle(
            hub.data.get(babysitter_module.KEY), automation_id, body.allow
        )
        hub.data.set(babysitter_module.KEY, babysitter_module.store(stand))
        return {
            "babysitter": babysitter_module.summary(
                stand,
                [automation.id for automation in hub.automations.automations],
                time.time(),
            )
        }

    @app.post("/api/automations/pause")
    async def pause_automations(body: PauseRequest, request: Request) -> dict[str, Any]:
        require(request, Capability.PAUSE_AUTOMATIONS)
        until = hub.automations.pause(body.seconds)
        return {"paused_until": until.isoformat() if until else None}

    def stored_automations() -> list[dict[str, Any]]:
        return hub.data.get("automations")

    def _unbekannte_bausteine_ablehnen(body: AutomationRequest) -> None:
        """Punkt 378 der Werkbank: ein Tippfehler im Typ soll beim
        Speichern auffallen, nicht erst beim stillen Ausführen."""
        fehler = ablaufpruefung.pruefen(
            {"action": body.action, "otherwise": body.otherwise, "condition": body.condition}
        )
        if fehler:
            raise HTTPException(status_code=400, detail="; ".join(fehler))

    @app.post("/api/automations")
    async def create_automation(
        body: AutomationRequest, request: Request
    ) -> dict[str, Any]:
        require(request, Capability.EDIT_AUTOMATIONS)
        _unbekannte_bausteine_ablehnen(body)
        import secrets as _secrets

        entry = {
            "id": f"app_{_secrets.token_hex(4)}",
            "alias": body.alias,
            "trigger": body.trigger,
            "condition": body.condition,
            "action": body.action,
            "otherwise": body.otherwise,
            "enabled": body.enabled,
            "mode": body.mode,
            "match": body.match,
            "category": body.category,
            "quiet_until": body.quiet_until,
            "cooldown": body.cooldown,
            "quiet_night": body.quiet_night,
            "quiet_from": body.quiet_from,
            "quiet_to": body.quiet_to,
            "countdown": body.countdown,
            "valid_until": body.valid_until,
            "order": body.order,
        }
        hub.data.set("automations", [*stored_automations(), entry])
        await hub.reload_automations()
        hub.aenderungen.merken(_user_name(request), "ablauf", "angelegt", body.alias)
        return {"automation": entry}

    @app.put("/api/automations/{automation_id}")
    async def update_automation(
        automation_id: str, body: AutomationRequest, request: Request
    ) -> dict[str, Any]:
        require(request, Capability.EDIT_AUTOMATIONS)
        _unbekannte_bausteine_ablehnen(body)
        stored = stored_automations()
        if not any(entry["id"] == automation_id for entry in stored):
            # Aus der config.yaml stammende gehören der Datei, nicht der App.
            raise HTTPException(
                status_code=404,
                detail="Nur in der App angelegte Abläufe lassen sich hier ändern",
            )
        # Wie bei den Szenen: die bisherige Fassung aufheben.
        bisher = next(entry for entry in stored if entry["id"] == automation_id)
        hub.data.set(
            "edit_versions",
            editversions_module.remember(
                hub.data.get("edit_versions"), "automation", bisher, _user_name(request)
            ),
        )
        updated = [
            {
                "id": automation_id,
                "alias": body.alias,
                "trigger": body.trigger,
                "condition": body.condition,
                "action": body.action,
                "otherwise": body.otherwise,
                "enabled": body.enabled,
                "mode": body.mode,
                "match": body.match,
                "category": body.category,
                "quiet_until": body.quiet_until,
                "cooldown": body.cooldown,
                "quiet_night": body.quiet_night,
                "quiet_from": body.quiet_from,
                "quiet_to": body.quiet_to,
                "countdown": body.countdown,
                "valid_until": body.valid_until,
                "order": body.order,
            }
            if entry["id"] == automation_id
            else entry
            for entry in stored
        ]
        hub.data.set("automations", updated)
        await hub.reload_automations()
        # «Warum läuft der Ablauf nicht mehr?» - hier steht, wer ihn
        # zuletzt angefasst hat, und ob er dabei ausgeschaltet wurde.
        hub.aenderungen.merken(
            _user_name(request),
            "ablauf",
            "geändert" if body.enabled else "geändert und ausgeschaltet",
            body.alias,
        )
        return {"ok": True}

    @app.post("/api/automations/{automation_id}/snooze")
    async def snooze_automation(
        automation_id: str, body: SnoozeRequest, request: Request
    ) -> dict[str, Any]:
        """«Aus bis morgen» statt nur aus (Punkt 159 der Werkbank).

        Heute Abend soll das Bewegungslicht schweigen (Gäste schlafen im
        Flur) - also schaltet man den Ablauf aus. Und vergisst ihn wieder
        einzuschalten. Mit einer Frist meldet er sich von selbst zurück;
        ``until: null`` weckt ihn sofort.
        """
        require(request, Capability.EDIT_AUTOMATIONS)
        stored = stored_automations()
        if not any(entry["id"] == automation_id for entry in stored):
            raise HTTPException(
                status_code=404,
                detail="Nur in der App angelegte Abläufe lassen sich hier ändern",
            )
        until = automation_module.parse_quiet_until(body.until)
        updated = [
            {**entry, "quiet_until": until} if entry["id"] == automation_id else entry
            for entry in stored
        ]
        hub.data.set("automations", updated)
        await hub.reload_automations()
        return {"ok": True, "quiet_until": until}

    @app.post("/api/automations/{automation_id}/abbrechen")
    async def abbrechen_automation(
        automation_id: str, request: Request
    ) -> dict[str, Any]:
        """Einen laufenden Durchgang anhalten (Punkt 461 der Werkbank).

        «Gute Nacht» mit drei Wartezeiten läuft zwölf Minuten; wer nach
        der ersten merkt, dass noch jemand im Wohnzimmer sitzt, hatte
        bisher keinen Knopf. Was schon geschaltet ist, bleibt geschaltet
        - ein Abbruch, der heimlich zurückschaltet, wäre ein zweiter
        Ablauf, den niemand gebaut hat.

        Wer pausieren darf, darf auch abbrechen: Beides hält denselben
        Ablauf an, nur für verschieden lang.
        """
        require(request, Capability.PAUSE_AUTOMATIONS)
        lief = hub.automations.abbrechen(automation_id)
        return {"ok": True, "abgebrochen": lief}

    @app.post("/api/automations/probe-konflikt")
    async def probe_konflikt(
        body: AutomationRequest, request: Request, id: str = ""
    ) -> dict[str, Any]:
        """Womit sich dieser Entwurf beisst (Punkt 462 der Werkbank).

        Die Liste unter «Widersprüche» gibt es seit je - sie zeigt sie
        aber erst, wenn der Ablauf gespeichert ist, und angesehen wird
        sie, wenn ein Licht flackert. Hier beantwortet derselbe
        Rechenweg dieselbe Frage in dem Moment, in dem der Widerspruch
        entsteht.

        Ein Hinweis, keine Ablehnung: «Der eine schaltet ein, der andere
        später aus» ist oft genau das Gewollte.
        """
        require(request, Capability.EDIT_AUTOMATIONS)
        # `id` ist die Kennung des Ablaufs, der gerade bearbeitet wird -
        # ohne sie läge beim Bearbeiten die gespeicherte Fassung im
        # Vergleich, und jeder Ablauf, der ein Gerät ein- und ausschaltet,
        # widerspräche sich selbst.
        entwurf = automation_module.Automation(
            id=id.strip() or "__entwurf__",
            alias=body.alias,
            triggers=body.trigger,
            conditions=body.condition,
            actions=body.action,
            otherwise=body.otherwise,
        )
        zeilen = automation_module.konflikte_mit(entwurf, hub.automations.automations)
        return {"conflicts": zeilen}

    @app.post("/api/automations/probestep")
    async def probe_step(body: ProbeStepRequest, request: Request) -> dict[str, Any]:
        """Einen einzelnen Schritt ausführen, nicht den ganzen Ablauf (164).

        Der Probelauf zählt auf, der Testlauf führt alles aus - hier
        liegt das Dazwischen: die eine Durchsage, die eine Nachricht,
        bevor man den Ablauf speichert.
        """
        require(request, Capability.EDIT_AUTOMATIONS)
        try:
            await hub.automations.probe_action(body.action)
        except ValueError as err:
            raise HTTPException(status_code=400, detail=str(err)) from err
        except Exception as err:
            raise HTTPException(
                status_code=502, detail=f"Schritt fehlgeschlagen: {err}"
            ) from err
        return {"ok": True}

    @app.delete("/api/automations/{automation_id}")
    async def delete_automation(automation_id: str, request: Request) -> dict[str, Any]:
        require(request, Capability.EDIT_AUTOMATIONS)
        stored = stored_automations()
        remaining = [entry for entry in stored if entry["id"] != automation_id]
        if len(remaining) == len(stored):
            raise HTTPException(
                status_code=404,
                detail="Nur in der App angelegte Abläufe lassen sich hier löschen",
            )
        gone = next(entry for entry in stored if entry["id"] == automation_id)
        hub.data.set("automations", remaining)
        hub.data.set(
            "trash",
            trash_module.put(
                hub.data.get("trash"), "automation", gone, _user_name(request)
            ),
        )
        await hub.reload_automations()
        hub.aenderungen.merken(
            _user_name(request),
            "ablauf",
            "gelöscht",
            str(gone.get("alias") or automation_id),
        )
        return {"ok": True}

    @app.get("/api/automations/runs")
    async def automation_runs_all(request: Request) -> dict[str, Any]:
        """Was die Abläufe zuletzt getan haben – und was nicht, mit Grund.

        Der häufigste Support-Fall lautet «der Ablauf geht nicht». Ohne
        diese Liste bleibt nur Raten, ob der Auslöser ausblieb oder eine
        Bedingung im Weg war.
        """
        require(request, Capability.VIEW_AUTOMATIONS)
        return {"runs": hub.automations.runs}

    @app.get("/api/automations/bild/{kennung}")
    async def automation_bild(kennung: str, request: Request) -> Response:
        """Das Standbild zu einem Lauf mit Kamera-Auslöser (Punkt 510).

        Dasselbe Archiv wie beim Alarm (core/bildarchiv.py), aber unter
        dem Recht, den Verlauf zu sehen. Das reicht allein nicht: Den
        Verlauf lesen darf auch ein Konto, das die Kamera selbst nicht
        sehen darf (Probierkonto, Raumschranke) - das Bild folgt der
        Kamera (`zugriff.bild_sichtbar`), nicht dem Verlauf.
        """
        user = require(request, Capability.VIEW_AUTOMATIONS)
        folder = bildarchiv.ordner(hub.config.data_file)
        meta = bildarchiv.metadaten(folder, kennung)
        if meta is None or not zugriff.bild_sichtbar(user, meta):
            raise HTTPException(status_code=404, detail="Dieses Bild gibt es nicht mehr")
        daten = bildarchiv.lesen(folder, kennung)
        if daten is None:
            raise HTTPException(status_code=404, detail="Dieses Bild gibt es nicht mehr")
        return Response(
            content=daten,
            media_type="image/png" if daten.startswith(b"\x89PNG") else "image/jpeg",
            headers={"Cache-Control": "private, max-age=3600"},
        )

    @app.post("/api/automations/{automation_id}/duplicate")
    async def duplicate_automation(automation_id: str, request: Request) -> dict[str, Any]:
        """Kopie anlegen – sechs fast gleiche Taster-Abläufe tippt niemand."""
        require(request, Capability.EDIT_AUTOMATIONS)
        import secrets as _secrets

        source = next(
            (entry for entry in stored_automations() if entry["id"] == automation_id),
            None,
        )
        if source is None:
            # Aus der config.yaml. Der lief bisher ins Leere («nur in der
            # App angelegte lassen sich kopieren») – und damit gab es
            # keinen Weg von der Datei zur Bedienbarkeit. Eine Kopie ist
            # genau dieser Weg: Das Original in der Datei bleibt, wie es
            # ist, die Kopie liegt in der App und ist änderbar.
            laufend = hub.automations.get(automation_id)
            if laufend is None:
                raise HTTPException(status_code=404, detail="Ablauf nicht gefunden")
            source = laufend.as_config()
            # Aus der Datei kopiert und dann in der App bearbeitet: Wer
            # den ursprünglichen nicht abschaltet, hat ihn zweimal. Die
            # Kopie kommt deshalb ausgeschaltet – ein Ablauf, der beim
            # Kopieren losgeht, ist eine Überraschung.
            source = {**source, "enabled": False}
        copy = {
            **source,
            "id": f"app_{_secrets.token_hex(4)}",
            "alias": f"{source.get('alias', 'Ablauf')} (Kopie)",
        }
        copy.pop("editable", None)
        hub.data.set("automations", [*stored_automations(), copy])
        await hub.reload_automations()
        return {"automation": copy}

    @app.post("/api/automations/{automation_id}/trigger")
    async def trigger_automation(automation_id: str, request: Request) -> dict[str, Any]:
        require(request, Capability.EDIT_AUTOMATIONS)
        ok = await hub.automations.trigger_now(automation_id)
        if not ok:
            raise HTTPException(status_code=404, detail="Ablauf nicht gefunden")
        return {"ok": True}

    @app.get("/api/automations/{automation_id}/dryrun")
    async def dry_run_automation(automation_id: str, request: Request) -> dict[str, Any]:
        """Zeigt, was der Ablauf jetzt täte – ohne es zu tun.

        Der Testlauf über /trigger führt wirklich aus. Das schreckt bei
        allem ab, was die Storen bewegt oder die Familie anpiepst, und
        gerade dort will man vorher wissen, ob die Bedingungen passen.
        """
        require(request, Capability.VIEW_AUTOMATIONS)
        found = next(
            (item for item in hub.automations.automations if item.id == automation_id),
            None,
        )
        if found is None:
            raise HTTPException(status_code=404, detail="Ablauf nicht gefunden")
        return hub.automations.dry_run(found)

    @app.get("/api/automations/{automation_id}/simulation")
    async def simulate_automation(
        automation_id: str, request: Request, days: int = 7
    ) -> dict[str, Any]:
        """Wie oft hätte dieser Ablauf in den letzten n Tagen gefeuert?

        (Punkt 254 der Werkbank.) Der Trockenlauf kennt nur das Jetzt -
        hier werden Zeit-, Sonnen- und Kalender-Auslöser samt
        Wochentags-, Feiertags- und Ferienbedingungen über den Zeitraum
        exakt durchgerechnet; Zustands-Auslöser kommen aus dem
        Ereignisprotokoll, und was sich nicht nachrechnen lässt, steht
        mit Grund unter `not_simulatable` statt als Schätzwert in der
        Summe.
        """
        require(request, Capability.VIEW_AUTOMATIONS)
        if not 1 <= days <= 31:
            # Mehr als ein Monat wäre keine Simulation mehr, sondern
            # eine Statistik - und das Protokoll reicht ohnehin nicht
            # so weit.
            raise HTTPException(
                status_code=400, detail="days muss zwischen 1 und 31 liegen"
            )
        bericht = hub.automations.simulation(automation_id, days)
        if bericht is None:
            raise HTTPException(status_code=404, detail="Ablauf nicht gefunden")
        return bericht

    @app.get("/api/hue/scenes")
    async def hue_scenes(request: Request) -> dict[str, Any]:
        """Die auf der Hue-Bridge gespeicherten Szenen.

        Sie gehören der Bridge: Farben und Helligkeiten stecken dort, und
        nur sie kann eine Szene in einem Zug setzen. Der Hub ruft sie auf,
        baut sie aber nicht nach.
        """
        require(request, Capability.VIEW_AUTOMATIONS)
        hue = hub.integrations.get("hue")
        if hue is None or not hasattr(hue, "scenes"):
            return {"scenes": [], "reason": "keine Hue-Bridge verbunden"}
        return {"scenes": hue.scenes()}

