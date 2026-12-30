"""Szenen: eine benannte Liste von Kommandos.

  scenes:
    - id: kino
      name: Kino
      icon: film-outline
      actions:
        - {entity_id: hue.stehlampe, command: set_brightness, data: {brightness: 15}}
        - {entity_id: mqtt.sonoff_tv, command: turn_on}

Bewusst simpel gehalten: Eine Szene stellt einen Zustand her, sie hat keine
Bedingungen und keinen Zeitverlauf. Alles Weitere gehört in eine Automation.

**Zurücknehmen.** Beim Auslösen merkt sich der Hub, wie es vorher aussah -
aber nur bei den Geräten, an denen die Szene wirklich etwas verändert.
Der zweite Druck stellt genau das wieder her. Ein Fernseher, der schon
aus war, gehört nicht dazu: An ihm hat die Szene nichts getan, also darf
das Zurücknehmen ihn auch nicht einschalten. Das Rechnen dazu steht in
szenenrueckweg.py.

Ob eine Szene «gilt», wird am tatsächlichen Gerätezustand gemessen und
nicht daran, dass jemand einmal den Knopf gedrückt hat: Wer danach das
Licht von Hand anschaltet, hat sie verlassen.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from . import szenenausgang, szenenrueckweg
from .entity import EntityKind
from .errors import ConfigError, HomePilotError
from .source import as_source, scene_source

if TYPE_CHECKING:
    from .hub import Hub

log = logging.getLogger(__name__)


@dataclass
class Scene:
    id: str
    name: str
    icon: str = "sparkles-outline"
    actions: list[dict[str, Any]] = field(default_factory=list)
    # In der App angelegte Szenen lassen sich dort auch wieder ändern und
    # löschen; die aus der config.yaml gehören der Datei.
    editable: bool = False
    # Optionaler Raum – dann erscheint die Szene in dessen Kategorie „Szenen“.
    room: str | None = None
    # Auf der Startseite als Schnellaktion anzeigen.
    on_start: bool = False
    # Frei benannte Kategorie zum Gruppieren in der App (siehe Automation).
    category: str | None = None
    # Übergangszeit in Sekunden: Helligkeiten werden über diese Dauer
    # angefahren statt schlagartig gesetzt – Lichtwecker und Einschlaflicht.
    transition: int = 0
    # Bleibt die Szene aktiv? Dann leuchtet ihr Knopf, solange sie gilt,
    # und ein zweiter Druck nimmt sie zurück.
    #
    # Nicht jede Szene ist ein Zustand. «Alles aus» und «Gute Nacht» sind
    # Handlungen: Man löst sie aus und geht. Ein Knopf, der danach
    # leuchtet und beim nächsten Druck das halbe Haus wieder anschaltet,
    # wäre dort das Gegenteil von hilfreich.
    toggles: bool = True
    # Nach so vielen Sekunden nimmt sich die Szene von selbst zurück
    # (0 = nie). «Sternenhimmel im Kinderzimmer» soll nicht bis morgen
    # leuchten, nur weil beim Einschlafen niemand mehr drückt. Wirkt nur
    # bei Szenen, die aktiv bleiben - eine Handlung hat keinen Rückweg.
    auto_off: int = 0
    # Was der zweite Druck tut (Punkt 791): «restore» stellt den Zustand
    # von vorher her (das Verhalten jeder Szene bisher), «off» schaltet
    # alles aus, was die Szene eingeschaltet hat - die Büro-Abläufe
    # «PS zocken» und «Kino Büro» wollen keinen Zustand von vorher,
    # sondern einen festen Ausgang. Nur bei Szenen, die aktiv bleiben.
    exit_mode: str = szenenausgang.EXIT_RESTORE
    # «Danach»: Schritte, die nach dem Rückweg beziehungsweise dem Aus
    # laufen - zum Beispiel das Deckenlicht einschalten. Dieselbe Form
    # wie ``actions``, in beiden Modi.
    exit_actions: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "icon": self.icon,
            "actions": self.actions,
            # Ein Warte-Schritt hat keine Entität - er soll in dieser
            # Liste nicht als "None" auftauchen (Punkt 658 der Werkbank).
            "entity_ids": [eid for a in self.actions if (eid := a.get("entity_id"))],
            "editable": self.editable,
            "room": self.room,
            "on_start": self.on_start,
            "category": self.category,
            "transition": self.transition,
            "toggles": self.toggles,
            "auto_off": self.auto_off,
            "exit_mode": self.exit_mode,
            "exit_actions": self.exit_actions,
            # Getrennt von entity_ids: Die App legt eine Szene in die
            # Zimmer, deren Geräte sie schaltet - das «Danach» soll sie
            # nicht in weitere Zimmer holen. Wer wissen will, welche
            # Geräte eine Szene insgesamt anfasst (der Gast-Filter), liest
            # beide Listen.
            "exit_entity_ids": [
                eid for a in self.exit_actions if (eid := a.get("entity_id"))
            ],
        }


# Länger als eine Stunde ist kein Übergang mehr, sondern ein Ablauf.
MAX_TRANSITION = 3600
# Und länger als ein Tag ist kein Selbst-Ausschalten mehr, sondern nie.
MAX_AUTO_OFF = 24 * 3600
# Dieselbe Grenze wie bei der Übergangszeit, aus demselben Grund: Länger
# als eine Stunde warten ist kein Schritt einer Szene mehr, sondern ein
# Ablauf (Punkt 658 der Werkbank).
MAX_WAIT = 3600


def restlaufzeit(ausgeloest: float, auto_off: int, jetzt: float) -> float | None:
    """Wie lange die Szene noch gilt (rein, testbar).

    None heisst: keine Uhr. 0 heisst: sofort zurücknehmen - der Fall
    nach einem Neustart, wenn die Frist währenddessen abgelaufen ist.
    Die Uhr rechnet ab dem Auslösen, nicht ab dem Neustart: Wer um 20
    Uhr «Sternenhimmel, 30 Minuten» drückt, bekommt um 20:30 dunkel,
    auch wenn der Hub um 20:15 neu gestartet ist.
    """
    if auto_off <= 0:
        return None
    return max(0.0, ausgeloest + auto_off - jetzt)
# So oft wird während eines Übergangs nachgestellt. Alle fünf Sekunden:
# oft genug, dass es fliessend wirkt, selten genug, dass eine Hue-Bridge
# bei einer halbstündigen Rampe nicht in die Knie geht.
TRANSITION_STEP = 5.0


def ramp(start: int, target: int, seconds: float, step: float = TRANSITION_STEP) -> list[tuple[float, int]]:
    """Die Zwischenschritte eines Übergangs (rein, testbar).

    Liefert Paare aus Wartezeit und Zielwert. Der letzte Schritt trifft
    den Zielwert immer genau – eine Rampe, die bei 97 % endet, wäre ein
    Fehler, den man abends im Bett sieht.
    """
    if seconds <= 0 or start == target:
        return [(0.0, target)]
    count = max(1, int(seconds / step))
    steps: list[tuple[float, int]] = []
    for index in range(1, count + 1):
        value = round(start + (target - start) * index / count)
        steps.append((step if index > 1 else 0.0, value))
    steps[-1] = (steps[-1][0], target)
    return steps


def transition_for(scene: Scene, action: dict[str, Any]) -> float:
    """Die Übergangszeit dieser einen Aktion (rein, testbar).

    ``data.transition`` sticht die Szene – auch mit null: «diese Lampe
    sofort» ist beim Lichtwecker genau der Punkt. Unsinniges fällt auf
    die Szene zurück, und mehr als MAX_TRANSITION ist kein Übergang mehr,
    sondern ein Ablauf.
    """
    roh = szenenausgang.daten_von(action).get("transition")
    if roh is None:
        return float(scene.transition)
    try:
        sekunden = float(roh)
    except (TypeError, ValueError):
        return float(scene.transition)
    if sekunden < 0:
        return float(scene.transition)
    return min(sekunden, MAX_TRANSITION)


def warte_dauer(data: dict[str, Any]) -> float:
    """Wie lange ein Warte-Schritt tatsächlich wartet (rein, testbar).

    0 oder Unsinn heisst: gar nicht - kein leerer Leerlauf für eine
    Zahl, die niemand gemeint hat. Mehr als MAX_WAIT ist kein Schritt
    einer Szene mehr, sondern ein Ablauf, dieselbe Grenze wie bei der
    Übergangszeit (Punkt 658 der Werkbank).
    """
    try:
        sekunden = float(data.get("seconds") or 0)
    except (TypeError, ValueError):
        return 0.0
    if sekunden <= 0:
        return 0.0
    return min(sekunden, MAX_WAIT)


def parse_scenes(configs: list[dict[str, Any]], editable: bool = False) -> list[Scene]:
    scenes = []
    for index, config in enumerate(configs):
        scene_id = str(config.get("id") or f"scene_{index}")
        actions = config.get("actions") or []
        if not isinstance(actions, list):
            raise ConfigError(f"Szene '{scene_id}': 'actions' muss eine Liste sein")
        for action in actions:
            if not action.get("command"):
                raise ConfigError(
                    f"Szene '{scene_id}': jede Aktion braucht 'entity_id' und 'command'"
                )
            # Ein Warte-Schritt betrifft kein Gerät - er braucht als
            # einziger keine Entität (Punkt 658 der Werkbank).
            if action.get("command") != "wait" and not action.get("entity_id"):
                raise ConfigError(
                    f"Szene '{scene_id}': jede Aktion braucht 'entity_id' und 'command'"
                )
        room = config.get("room")
        # Vorgabe an: Der Umschalter ist das nützlichere Verhalten,
        # und wer «Alles aus» baut, hakt es dort ab.
        toggles = config.get("toggles", True) is not False
        # Ausgang und «Danach» gibt es nur bei Szenen, die aktiv bleiben:
        # Eine Handlung hat keinen zweiten Druck. Stehen die Felder trotzdem
        # in der Datei (die Szene wurde nachträglich auf «löst nur aus»
        # gestellt), werden sie ignoriert statt später überraschend zu laufen.
        exit_mode = (
            szenenausgang.exit_mode_lesen(config.get("exit_mode"))
            if toggles
            else szenenausgang.EXIT_RESTORE
        )
        roh_danach = config.get("exit_actions")
        exit_actions = szenenausgang.exit_actions_lesen(roh_danach) if toggles else []
        if isinstance(roh_danach, list) and toggles and len(exit_actions) != len(roh_danach):
            log.warning(
                "Szene '%s': %d «Danach»-Schritte unbrauchbar oder zu viele - ausgelassen",
                scene_id,
                len(roh_danach) - len(exit_actions),
            )
        scenes.append(
            Scene(
                id=scene_id,
                name=str(config.get("name") or scene_id),
                icon=str(config.get("icon") or "sparkles-outline"),
                actions=actions,
                editable=editable,
                room=str(room) if room else None,
                on_start=bool(config.get("on_start")),
                category=str(config["category"]) if config.get("category") else None,
                transition=max(0, min(MAX_TRANSITION, int(config.get("transition") or 0))),
                toggles=toggles,
                auto_off=max(0, min(MAX_AUTO_OFF, int(config.get("auto_off") or 0))),
                exit_mode=exit_mode,
                exit_actions=exit_actions,
            )
        )
    return scenes


class SceneManager:
    def __init__(self, hub: Hub) -> None:
        # Laufende Übergänge – festgehalten, damit sie nicht vom
        # Müllsammler eingezogen werden, bevor sie fertig sind.
        self._fades: set[asyncio.Task] = set()
        # Die laufenden Selbst-Ausschalt-Uhren, je Szene höchstens eine.
        self._uhren: dict[str, asyncio.Task] = {}
        # Je Szene mit Ausgang eine Sperre (Punkt 791): Während sie
        # auslöst oder ihren Ausgang geht, tut ein zweiter Druck nichts.
        self._sperren: dict[str, asyncio.Lock] = {}
        # Wann zuletzt gedrückt wurde - für die Ruhe nach dem Doppeltipp.
        self._letzter_druck: dict[str, float] = {}
        # Der Wächter (Punkt 791): je laufende Szene ein Zeitgeber, der von
        # selbst nachsieht, ob sie verlassen wurde.
        self._waechter: dict[str, asyncio.TimerHandle] = {}
        # Die Freigabe (Punkt 806): je Szene, die einen Ablauf ruhen lässt, ein
        # Zeitgeber, der nachsieht, ob sie verlassen wurde - und seit wann.
        self._ruhe: dict[str, asyncio.TimerHandle] = {}
        self._ruhe_seit: dict[str, float] = {}
        self.hub = hub
        self.scenes: list[Scene] = []

    def load(
        self,
        configs: list[dict[str, Any]],
        stored: list[dict[str, Any]] | None = None,
    ) -> None:
        """Szenen aus der config.yaml plus die in der App angelegten."""
        self.scenes = parse_scenes(configs) + parse_scenes(stored or [], editable=True)
        if self.scenes:
            log.info("%d Szenen geladen", len(self.scenes))
        self._merker_aufraeumen()
        # Der Wächter für alles, was schon läuft: Nach einem Neustart oder
        # einer Änderung an den Szenen steht nirgends ein Zeitgeber.
        for laufende in self.scenes:
            if self.merker_fuer(laufende.id) is not None:
                self._waechter_stellen(laufende.id, szenenausgang.WAECHTER_TAKT)
        # Die Freigabe für alles, was noch einen Ablauf ruhen lässt: Nach einem
        # Neustart steht nirgends ein Zeitgeber, der Zustand aber auf der Platte.
        for eintrag in self._undo_lesen():
            kennung = str(eintrag.get("scene") or "")
            if self.get(kennung) is not None and szenenrueckweg.ablauf_befehle(
                self.undo_fuer(kennung)
            ):
                self._ruhe_stellen(kennung, self.RUHE_TAKT)
        # Die Uhren neu stellen - auch nach einem Neustart: Der Rückweg
        # liegt auf der Platte und trägt den Auslöse-Zeitpunkt mit; eine
        # Szene mit Frist, die vor dem Neustart ausgelöst wurde, schaltet
        # trotzdem pünktlich zurück.
        for eintrag in [*self._undo_lesen(), *self._merker_lesen()]:
            scene = self.get(str(eintrag.get("scene") or ""))
            if scene is None or scene.auto_off <= 0:
                continue
            ausgeloest = eintrag.get("at")
            if isinstance(ausgeloest, (int, float)):
                self._uhr_stellen(scene, float(ausgeloest))

    def get(self, scene_id: str) -> Scene | None:
        return next((scene for scene in self.scenes if scene.id == scene_id), None)

    # ── Rückweg ────────────────────────────────────────────────────────────

    #: Wo die Rückwege liegen. Auf der Platte, nicht im Speicher: Eine
    #: Szene, die man abends auslöst, will man nach einem Update um
    #: Mitternacht immer noch zurücknehmen können.
    UNDO_KEY = "scene_undo"

    def _geraete_stand(self, entity_ids: list[str]) -> dict[str, dict[str, Any]]:
        """Kind, Kommandos und Zustand der beteiligten Geräte."""
        stand: dict[str, dict[str, Any]] = {}
        for entity_id in entity_ids:
            entity = self.hub.registry.get(entity_id)
            if entity is None:
                # Kein Gerät - vielleicht ein Ablauf (Szenenschritt «Ablauf
                # ein/aus», Punkt 798). Er steht als Eintrag der Art «ablauf»
                # im Stand, damit Rückweg und «gilt noch» ihn wie ein Gerät
                # behandeln (Punkt 799).
                ablauf = self._ablauf_eintrag(entity_id)
                if ablauf is not None:
                    stand[entity_id] = ablauf
                continue
            stand[entity_id] = {
                "kind": str(getattr(entity.kind, "value", entity.kind)),
                "commands": list(entity.commands),
                "state": dict(entity.state),
                # Für den Ausgang (Punkt 791): antwortet das Gerät, und
                # wann hat es zuletzt wirklich gewechselt?
                "available": entity.available,
                # Der spätere von beiden: Ein Gerät, das nur «nicht erreichbar»
                # meldet und seinen Zustand stehen lässt, hat seit diesem
                # Augenblick aufgehört zu laufen (szenenausgang.laeuft).
                "changed": max(
                    entity.last_change or 0.0, entity.last_availability_change or 0.0
                )
                or None,
            }
        return stand

    def _ablauf_eintrag(self, ref: str) -> dict[str, Any] | None:
        """Der Stand eines Ablaufs in der Form der Geräte (None: gibt es nicht)."""
        automations = getattr(self.hub, "automations", None)
        if not ref or automations is None or not hasattr(automations, "ablauf_stand"):
            return None
        an = automations.ablauf_stand(ref)
        if an is None:
            return None
        return {
            "kind": "ablauf",
            "commands": list(szenenausgang.ABLAUF_BEFEHLE),
            "state": {"ablauf": "an" if an else "aus"},
            "available": True,
            "changed": None,
        }

    def _boxen(self) -> list[dict[str, Any]]:
        """Die Boxen, deren Lautstärke sich stellen lässt - für den Rückweg (rein lesend)."""
        boxen = []
        for entity in self.hub.registry.all():
            if "set_volume" not in entity.commands:
                continue
            lautstaerke = entity.state.get("volume")
            if isinstance(lautstaerke, (int, float)) and not isinstance(lautstaerke, bool):
                boxen.append(
                    {"id": entity.id, "name": entity.name, "volume": lautstaerke}
                )
        return boxen

    def _stand_fuer(self, actions: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        """Der Stand aller Geräte einer Aktionsliste - samt der Lampen von Bridge-Szenen.

        Eine Bridge-Szene ist selbst kein Gerät, das man ausschaltet; ihre
        Lampen sind es (szenenausgang.einschalt_ziele). Deshalb gehören
        sie mit in den Stand.
        """
        kennungen = [str(a.get("entity_id") or "") for a in actions]
        for kennung in list(kennungen):
            entity = self.hub.registry.get(kennung) if kennung else None
            if entity is not None and entity.kind == EntityKind.SCENE:
                kennungen += [str(x) for x in (entity.state.get("lights") or []) if str(x)]
        return self._geraete_stand(kennungen)

    def _jetzt(self) -> float:
        """Die Uhr der Szenen mit Ausgang - ein Haken, an dem Tests sie ersetzen."""
        return time.time()

    def _undo_lesen(self) -> list[dict[str, Any]]:
        roh = self.hub.data.get(self.UNDO_KEY)
        return [eintrag for eintrag in roh if isinstance(eintrag, dict)]

    def _undo_setzen(self, scene_id: str, befehle: list[dict[str, Any]] | None) -> None:
        andere = [
            eintrag for eintrag in self._undo_lesen() if eintrag.get("scene") != scene_id
        ]
        if befehle:
            andere.append(
                {"scene": scene_id, "at": time.time(), "commands": befehle}
            )
        self.hub.data.set(self.UNDO_KEY, andere)

    def undo_fuer(self, scene_id: str) -> list[dict[str, Any]]:
        """Der gespeicherte Rückweg dieser Szene – leer, wenn es keinen gibt."""
        for eintrag in self._undo_lesen():
            if eintrag.get("scene") == scene_id:
                roh = eintrag.get("commands")
                return [b for b in roh if isinstance(b, dict)] if isinstance(roh, list) else []
        return []

    def ist_aktiv(self, scene: Scene) -> bool:
        """Steht der Raum noch so, wie die Szene ihn hinterlassen hat?

        Bewusst am tatsächlichen Zustand gemessen und nicht daran, dass
        jemand einmal den Knopf gedrückt hat: Wer danach das Licht von
        Hand wieder anschaltet, hat die Szene verlassen. Ein Knopf, der
        dann noch leuchtet, wäre eine Lüge - und der zweite Druck darauf
        eine Überraschung.
        """
        if not scene.toggles:
            # Eine Handlung hat keinen Zustand: «Alles aus» leuchtet nie.
            return False
        if scene.exit_mode == szenenausgang.EXIT_OFF:
            # Hier zählt nicht, ob jeder Schritt noch so steht, sondern ob
            # die Szene läuft - und das merkt sich der Hub (Punkt 791).
            return self._merker_gilt(scene)
        stand = self._geraete_stand(
            [str(a.get("entity_id") or "") for a in scene.actions]
        )
        return szenenrueckweg.szene_gilt_noch(scene.actions, stand)

    # ── Aktiv-Merker (Punkt 791) ───────────────────────────────────────────

    #: Wo steht, dass eine Szene mit Ausgang läuft: [{scene, at}]. Auf der
    #: Platte, aus demselben Grund wie die Rückwege: Wer abends zockt und
    #: um Mitternacht ein Update einspielt, will die Szene morgens noch
    #: beenden können.
    ACTIVE_KEY = "scene_active"

    def _merker_lesen(self) -> list[dict[str, Any]]:
        roh = self.hub.data.get(self.ACTIVE_KEY)
        return [
            eintrag
            for eintrag in roh
            if isinstance(eintrag, dict) and isinstance(eintrag.get("at"), (int, float))
        ]

    def merker_fuer(self, scene_id: str) -> float | None:
        """Seit wann die Szene (mit Ausgang) läuft - None, wenn sie es nicht tut."""
        for eintrag in self._merker_lesen():
            if eintrag.get("scene") == scene_id:
                return float(eintrag["at"])
        return None

    def _merker_setzen(self, scene_id: str, zeitpunkt: float | None) -> None:
        andere = [e for e in self._merker_lesen() if e.get("scene") != scene_id]
        if zeitpunkt is not None:
            andere.append({"scene": scene_id, "at": zeitpunkt})
        else:
            self._waechter_stoppen(scene_id)
        if andere != self._merker_lesen():
            self.hub.data.set(self.ACTIVE_KEY, andere)

    def _merker_aufraeumen(self) -> None:
        """Merker verwaister Szenen entfernen.

        Eine gelöschte Szene, oder eine, die nicht mehr aktiv bleibt oder
        ihren Ausgang gewechselt hat, hinterlässt sonst einen Merker, der
        nie wieder jemand liest - bis eine neue Szene dieselbe Kennung
        trägt und sofort leuchtet.
        """
        gueltig = {
            scene.id
            for scene in self.scenes
            if scene.toggles and scene.exit_mode == szenenausgang.EXIT_OFF
        }
        alle = self.hub.data.get(self.ACTIVE_KEY)
        rest = [e for e in self._merker_lesen() if e.get("scene") in gueltig]
        if len(rest) != len(alle):
            self.hub.data.set(self.ACTIVE_KEY, rest)
        for kennung in [k for k in self._waechter if k not in gueltig]:
            self._waechter_stoppen(kennung)

    def _merker_gilt(self, scene: Scene) -> bool:
        """Läuft die Szene noch? Wenn nicht, wird der Merker aufgeräumt.

        Aufgeräumt wird bei jeder Frage - und auch ohne sie, durch den
        Wächter (``_waechter_stellen``): Wer abends alles von Hand
        ausschaltet und am nächsten Tag den Beamer von Hand einschaltet,
        hat die Szene verlassen, auch wenn dazwischen niemand die App
        öffnete. Ohne den Wächter stünde der Merker bis zur nächsten
        Frage da, und die Szene leuchtete, obwohl sie niemand ausgelöst hat.
        """
        ausgeloest = self.merker_fuer(scene.id)
        if ausgeloest is None:
            return False
        # Nach einem Neustart melden sich die Geräte erst nach und nach:
        # Ein Beamer, den der Hub noch nicht gesprochen hat, steht auf
        # «aus». Darum zählt der Start wie ein neues Auslösen.
        seit = max(ausgeloest, float(getattr(self.hub, "started_at", 0) or 0))
        if szenenausgang.szene_laeuft_noch(
            scene.actions, self._stand_fuer(scene.actions), self._jetzt(), seit
        ):
            return True
        self._merker_setzen(scene.id, None)
        self._uhr_stoppen(scene.id)
        log.info("Szene '%s' verlassen - kein Gerät der Szene läuft mehr", scene.name)
        return False

    # ── Freigabe ruhender Abläufe (Punkt 806) ──────────────────────────────

    #: Wie oft nachgesehen wird, und wie lange die Szene **durchgehend** nicht
    #: mehr gelten darf, bevor ihre Abläufe wieder anspringen.
    RUHE_TAKT = 120.0
    RUHE_GNADE = 600.0

    def _ruhe_stoppen(self, scene_id: str) -> None:
        zeitgeber = self._ruhe.pop(scene_id, None)
        if zeitgeber is not None:
            zeitgeber.cancel()
        self._ruhe_seit.pop(scene_id, None)

    def _ruhe_stellen(self, scene_id: str, in_sekunden: float) -> None:
        """Den Zeitgeber der Freigabe (neu) stellen - je Szene höchstens einer."""
        zeitgeber = self._ruhe.pop(scene_id, None)
        if zeitgeber is not None:
            zeitgeber.cancel()
        try:
            schleife = asyncio.get_running_loop()
        except RuntimeError:
            return
        self._ruhe[scene_id] = schleife.call_later(
            max(0.0, in_sekunden), self._ruhe_blick, scene_id
        )

    def _undo_kuerzen(self, scene_id: str, rest: list[dict[str, Any]]) -> None:
        """Den Rückweg auf ``rest`` kürzen - mit dem alten Auslöse-Zeitpunkt.

        ``_undo_setzen`` stempelt neu, und die Selbst-Ausschalt-Uhr rechnet ab
        diesem Stempel: Eine Kürzung darf sie nicht zurückstellen.
        """
        eintraege = self._undo_lesen()
        neu = []
        for eintrag in eintraege:
            if eintrag.get("scene") != scene_id:
                neu.append(eintrag)
            elif rest:
                neu.append({**eintrag, "commands": rest})
        self.hub.data.set(self.UNDO_KEY, neu)

    def _ruhe_blick(self, scene_id: str) -> None:
        """Ein Blick: Gilt die Szene noch? Sonst springen ihre Abläufe wieder an.

        Eine Szene, die einen Ablauf ruhen lässt («Licht Gang» in der
        Bescherung), hält ihn nur, solange sie gilt. Wer danach ein Licht von
        Hand anmacht, hat sie verlassen - und niemand schaltet den Ablauf
        wieder ein: Das Bewegungslicht im Gang blieb tot, auch nach
        Updates, denn der Zustand liegt auf der Platte.
        """
        self._ruhe.pop(scene_id, None)
        scene = self.get(scene_id)
        rueckweg = self.undo_fuer(scene_id)
        ablaeufe = szenenrueckweg.ablauf_befehle(rueckweg)
        if (
            scene is None
            or not ablaeufe
            or not scene.toggles
            or scene.exit_mode == szenenausgang.EXIT_OFF
        ):
            self._ruhe_seit.pop(scene_id, None)
            return
        try:
            freigeben, seit = szenenrueckweg.ruhe_urteil(
                self.ist_aktiv(scene),
                self._ruhe_seit.get(scene_id),
                self._jetzt(),
                self.RUHE_GNADE,
            )
            if seit is None:
                self._ruhe_seit.pop(scene_id, None)
            else:
                self._ruhe_seit[scene_id] = seit
            if freigeben:
                self._ruhe_freigeben(scene, rueckweg, ablaeufe)
                return
        except Exception:
            # Ein Zeitgeber, der stirbt, liesse den Ablauf für immer ruhen.
            log.exception("Szene '%s': Freigabe konnte nicht nachsehen", scene_id)
        self._ruhe_stellen(scene_id, self.RUHE_TAKT)

    def _ruhe_freigeben(
        self,
        scene: Scene,
        rueckweg: list[dict[str, Any]],
        ablaeufe: list[dict[str, Any]],
    ) -> None:
        """Die Abläufe auf ihren Stand von vorhin stellen - sonst nichts anfassen.

        Nur die Abläufe: Die Lichter hat inzwischen jemand umgestellt, und
        der Stand von vorhin ist für sie keine Antwort mehr. Was sich nicht
        stellen lässt (der Ablauf wurde gelöscht), bleibt im Rückweg und wird
        beim nächsten Blick wieder versucht.
        """
        rest = [b for b in rueckweg if b not in ablaeufe]
        offen: list[dict[str, Any]] = []
        for befehl in ablaeufe:
            try:
                self.hub.automations.ablauf_stellen(
                    str(befehl["entity_id"]),
                    szenenausgang.ABLAUF_BEFEHLE[befehl["command"]],
                    f"Szene «{scene.name}» gilt nicht mehr",
                )
            except Exception as err:
                log.warning(
                    "Szene '%s': Ablauf %s liess sich nicht freigeben (%s)",
                    scene.name,
                    befehl.get("entity_id"),
                    err,
                )
                offen.append(befehl)
        self._ruhe_seit.pop(scene.id, None)
        self._undo_kuerzen(scene.id, rest + offen)
        if offen:
            self._ruhe_stellen(scene.id, self.RUHE_TAKT)
        log.info(
            "Szene '%s' gilt nicht mehr - %d Ablauf/Abläufe wieder auf dem Stand von vorhin",
            scene.name,
            len(ablaeufe) - len(offen),
        )

    # ── Wächter (Punkt 791) ────────────────────────────────────────────────

    def _waechter_stoppen(self, scene_id: str) -> None:
        zeitgeber = self._waechter.pop(scene_id, None)
        if zeitgeber is not None:
            zeitgeber.cancel()

    def _waechter_stellen(self, scene_id: str, in_sekunden: float) -> None:
        """Den Wächter der Szene (neu) stellen - je Szene höchstens einer.

        Ein Zeitgeber der Ereignisschleife und keine Aufgabe: Er tut nichts
        als einen Blick in den Speicher, und eine Aufgabe, die im Leerlauf
        schläft, bräuchte beim Beenden ihrerseits Pflege. Ohne laufende
        Schleife (ein Test, der den Manager ohne Hub nutzt) gibt es keinen.
        """
        self._waechter_stoppen(scene_id)
        try:
            schleife = asyncio.get_running_loop()
        except RuntimeError:
            return
        self._waechter[scene_id] = schleife.call_later(
            max(0.0, in_sekunden), self._waechter_blick, scene_id
        )

    def _waechter_blick(self, scene_id: str) -> None:
        """Ein Blick des Wächters: verlassen? Sonst zur rechten Zeit wieder.

        Der Blick ist derselbe wie bei jeder Frage (``_merker_gilt``) und
        räumt auf, wenn die Szene vorbei ist. Läuft sie noch, stellt er den
        nächsten: genau zum Ende der Frist, wenn eine läuft, sonst nach
        einem Takt.
        """
        self._waechter.pop(scene_id, None)
        scene = self.get(scene_id)
        if scene is None or not (scene.toggles and scene.exit_mode == szenenausgang.EXIT_OFF):
            return
        try:
            if not self._merker_gilt(scene):
                return
            warten = szenenausgang.naechstes_nachsehen(
                self.nachsehen_in(scene), szenenausgang.WAECHTER_TAKT
            )
        except Exception:
            # Ein Wächter, der stirbt, lässt den Merker stehen - der Takt
            # läuft darum auch nach einem Fehler weiter.
            log.exception("Szene '%s': Wächter konnte nicht nachsehen", scene.name)
            warten = szenenausgang.WAECHTER_TAKT
        self._waechter_stellen(scene_id, warten)

    def stop(self) -> None:
        """Alle Zeitgeber anhalten - beim Beenden des Hubs."""
        for kennung in list(self._waechter):
            self._waechter_stoppen(kennung)

    def nachsehen_in(self, scene: Scene) -> float | None:
        """Wann sich das Urteil «aktiv» von allein ändern kann (Sekunden) - sonst None.

        Die App fragt den Hub bei jeder Meldung eines Geräts der Szene
        neu. Was sie nicht merkt: dass die Leerdauer verstreicht, ohne
        dass sich ein Gerät meldet - wer Beamer und Konsole von Hand
        ausschaltet, hört von ihnen danach nichts mehr, und der Knopf
        bliebe stehen, bis zufällig etwas anderes die Liste auffrischt.
        Darum nennt der Hub den Zeitpunkt, zu dem ein einziges Nachsehen
        sich lohnt - kein Takt im Leerlauf.
        """
        if not (scene.toggles and scene.exit_mode == szenenausgang.EXIT_OFF):
            return None
        ausgeloest = self.merker_fuer(scene.id)
        if ausgeloest is None:
            return None
        seit = max(ausgeloest, float(getattr(self.hub, "started_at", 0) or 0))
        return szenenausgang.verlassen_fruehestens(
            scene.actions, self._stand_fuer(scene.actions), self._jetzt(), seit
        )

    def umkehrbar(self, scene: Scene, aktiv: bool) -> bool:
        """Nimmt ein Druck die Szene gerade zurück (statt sie auszulösen)?

        Bei «Alles ausschalten» hängt das allein daran, dass sie läuft;
        sonst daran, dass es einen gespeicherten Rückweg gibt.
        """
        if scene.toggles and scene.exit_mode == szenenausgang.EXIT_OFF:
            return aktiv
        return bool(self.undo_fuer(scene.id))

    def _uhr_stoppen(self, scene_id: str) -> None:
        """Die Selbst-Ausschalt-Uhr anhalten - ausser, sie ruft gerade selbst an."""
        uhr = self._uhren.pop(scene_id, None)
        if uhr is not None and uhr is not asyncio.current_task():
            uhr.cancel()

    # ── Drücken ────────────────────────────────────────────────────────────

    @contextlib.asynccontextmanager
    async def _gesperrt(self, scene: Scene) -> AsyncIterator[None]:
        """Die Sperre der Szene halten - nur, wenn sie einen Ausgang hat."""
        if not szenenausgang.hat_ausgang(scene.exit_mode, scene.exit_actions):
            yield
            return
        async with self._sperren.setdefault(scene.id, asyncio.Lock()):
            yield

    async def _mit_sperre(
        self,
        scene: Scene,
        arbeit: Callable[[], Awaitable[dict[str, Any]]],
        druck: bool = False,
    ) -> dict[str, Any]:
        """Eine Arbeit an der Szene tun - oder nichts, wenn schon eine läuft.

        Drückt jemand, während die Szene auslöst oder ihren Ausgang geht,
        tut der zweite Druck **nichts** und meldet «busy»: kein Fehler,
        denn die App würde sonst bei jedem Doppeltipp rot. ``druck``:
        zusätzlich die Ruhe nach dem letzten Druck - der Doppeltipp, der
        erst eintrifft, wenn die Sperre schon wieder offen ist.

        Szenen ohne Ausgang laufen unverändert durch: für sie gilt weder
        Sperre noch Ruhe.
        """
        if not szenenausgang.hat_ausgang(scene.exit_mode, scene.exit_actions):
            return await arbeit()
        sperre = self._sperren.setdefault(scene.id, asyncio.Lock())
        zu_frueh = druck and szenenausgang.zu_frueh(
            self._letzter_druck.get(scene.id), self._jetzt()
        )
        if sperre.locked() or zu_frueh:
            log.info("Szene '%s': Druck ignoriert (läuft noch)", scene.name)
            return {"scene": scene.as_dict(), "failed": [], "busy": True}
        async with sperre:
            try:
                return await arbeit()
            finally:
                self._letzter_druck[scene.id] = self._jetzt()

    async def toggle(self, scene_id: str) -> dict[str, Any]:
        """Auslösen oder zurücknehmen – je nachdem, was gerade gilt."""
        scene = self.get(scene_id)
        if scene is None:
            raise HomePilotError(f"Unbekannte Szene: {scene_id}")

        async def arbeit() -> dict[str, Any]:
            if scene.toggles and scene.exit_mode == szenenausgang.EXIT_OFF:
                # Für «Alles ausschalten» gibt es keinen Rückweg und
                # braucht es keinen: Läuft die Szene, geht der Ausgang.
                if self.ist_aktiv(scene):
                    return await self._ausgang_gehen(scene)
                return await self._ausloesen(scene)
            aktiv = self.ist_aktiv(scene)
            if aktiv and self.undo_fuer(scene_id):
                return await self._zuruecknehmen(scene)
            if aktiv:
                # Aktiv, aber ohne Rückweg (Punkt 803): Neu auslösen brächte
                # nichts, und der Knopf stünde für immer auf «aktiv».
                antwort = await self._verlassen_ohne_rueckweg(scene)
                if antwort is not None:
                    return antwort
            self._druck_begruendung(scene, aktiv)
            return await self._ausloesen(scene)

        return await self._mit_sperre(scene, arbeit, druck=True)

    async def _verlassen_ohne_rueckweg(self, scene: Scene) -> dict[str, Any] | None:
        """Eine aktive Szene verlassen, deren Rückweg verloren ging (Punkt 803).

        ``None``, wenn sich aus ihren Schritten nichts eindeutig zurücknehmen
        lässt - dann löst der Druck wie bisher neu aus.
        """
        stand = self._geraete_stand([str(a.get("entity_id") or "") for a in scene.actions])
        befehle = szenenrueckweg.ausgang_ohne_rueckweg(scene.actions, stand)
        if not befehle:
            return None
        failed = await self._rueckweg_gehen(scene.id, scene.name, befehle)
        self._undo_setzen(scene.id, None)
        self._uhr_stoppen(scene.id)
        if scene.exit_actions:
            failed += await self._danach(scene)
        log.info(
            "Szene '%s' verlassen ohne gespeicherten Rückweg (%d Schritte zurückgenommen)",
            scene.name,
            len(befehle) - len(failed),
        )
        return {"scene": scene.as_dict(), "failed": failed, "reverted": True}

    def _druck_begruendung(self, scene: Scene, aktiv: bool) -> None:
        """Ins Protokoll, warum ein Druck neu auslöst statt zurückzunehmen (Punkt 802).

        Ein zweiter Druck, der die Szene noch einmal startet, sieht von aussen
        wie ein Fehler aus und liess sich bisher nicht erklären: Es konnte an
        einem einzigen Schritt liegen, der nicht mehr so steht (Musik
        angehalten, ein Licht von Hand an), oder daran, dass es gar keinen
        Rückweg gibt. Nur wenn die Szene überhaupt zurücknehmen könnte,
        sonst wäre jeder erste Druck eine Zeile.
        """
        if not scene.toggles or not self.undo_fuer(scene.id):
            return
        if aktiv:
            return
        stand = self._geraete_stand([str(a.get("entity_id") or "") for a in scene.actions])
        log.info(
            "Szene '%s': Druck löst neu aus, obwohl ein Rückweg gespeichert ist - "
            "gilt nicht mehr: %s",
            scene.name,
            szenenrueckweg.abweichungen_text(scene.actions, stand),
        )

    async def revert(self, scene_id: str) -> dict[str, Any]:
        """Die Szene zurücknehmen – nur, was sie geändert hat.

        Der Rückweg wurde beim Auslösen berechnet, nicht jetzt: Nur
        damals war noch bekannt, wie es vorher aussah. Bei «Alles
        ausschalten» gibt es nichts anderes als den Ausgang - er läuft.
        """
        scene = self.get(scene_id)
        if scene is None:
            raise HomePilotError(f"Unbekannte Szene: {scene_id}")
        if not scene.toggles:
            raise HomePilotError(
                f"'{scene.name}' löst nur aus und lässt sich nicht zurücknehmen"
            )
        return await self._mit_sperre(scene, lambda: self._zuruecknehmen(scene))

    async def _zuruecknehmen(self, scene: Scene) -> dict[str, Any]:
        if scene.exit_mode == szenenausgang.EXIT_OFF:
            return await self._ausgang_gehen(scene)
        scene_id = scene.id
        befehle = self.undo_fuer(scene_id)
        if not befehle:
            raise HomePilotError(
                f"Für '{scene.name}' ist nichts zum Zurücknehmen gespeichert"
            )
        failed = await self._rueckweg_gehen(scene.id, scene.name, befehle)
        self._undo_setzen(scene_id, None)
        # Eine noch laufende Uhr hat nichts mehr zu tun.
        self._uhr_stoppen(scene_id)
        # «Danach» läuft erst, wenn der Rückweg durch ist.
        if scene.exit_actions:
            failed += await self._danach(scene)
        log.info(
            "Szene '%s' zurückgenommen (%d Geräte)", scene.name, len(befehle) - len(failed)
        )
        return {"scene": scene.as_dict(), "failed": failed, "reverted": True}

    async def _danach(self, scene: Scene) -> list[dict[str, str]]:
        """Die «Danach»-Schritte der Szene, einzeln abgesichert."""
        with as_source(scene_source(scene.id, f"{scene.name} beendet")):
            failed, _ = await self._aktionen_ausfuehren(
                scene, scene.exit_actions, mit_uebergang=False
            )
        return failed

    async def _ausgang_gehen(self, scene: Scene) -> dict[str, Any]:
        """Der Ausgang von «Alles ausschalten» (Punkt 791).

        Erst alles aus, was die Szene eingeschaltet hat (in umgekehrter
        Reihenfolge, szenenausgang.ausgang_befehle), dann ihr «Danach».
        Merker, Rückweg und Uhr fallen **zuerst**: Der Knopf soll
        ausgehen, solange der Ausgang noch läuft, und eine
        Warte-Pause im «Danach» (die Bridge setzt die Lampen nach dem
        Lichtspiel von selbst zurück - erst danach aus) darf ihn nicht
        mehrere Sekunden lang leuchten lassen.

        Jeder Schritt einzeln abgesichert: Ein Beamer, der nicht antwortet,
        hält die Konsole nicht davon ab, in den Ruhemodus zu gehen, und das
        Deckenlicht geht trotzdem an.
        """
        befehle, unberuehrt = szenenausgang.ausgang_befehle(
            scene.actions, self._stand_fuer(scene.actions)
        )
        self._merker_setzen(scene.id, None)
        self._undo_setzen(scene.id, None)
        self._uhr_stoppen(scene.id)
        failed: list[dict[str, str]] = []
        ausgeschaltet: set[str] = set()
        with as_source(scene_source(scene.id, f"{scene.name} beendet")):
            for befehl in befehle:
                try:
                    await self.hub.integrations.dispatch_command(
                        befehl["entity_id"], befehl["command"], {}
                    )
                    ausgeschaltet.add(befehl["entity_id"])
                except Exception as err:
                    log.warning(
                        "Szene '%s' beenden: %s ging nicht (%s)",
                        scene.name,
                        befehl["entity_id"],
                        err,
                    )
                    failed.append({"entity_id": befehl["entity_id"], "error": str(err)})
                await asyncio.sleep(0)
        # Dasselbe «Danach» wie bei «Wiederherstellen» und der Uhr: ein Weg,
        # damit «sofort, ohne Rampe» an einer Stelle gilt (hub2-T1).
        failed += await self._danach(scene)
        self._mitbeendete_loesen(scene, ausgeschaltet)
        log.info(
            "Szene '%s' beendet (%d Geräte aus, %d Schritte danach, %d unberührt, %d fehlgeschlagen)",
            scene.name,
            len(befehle),
            len(scene.exit_actions),
            len(unberuehrt),
            len(failed),
        )
        return {
            "scene": scene.as_dict(),
            "failed": failed,
            "reverted": True,
            "ended": True,
            # Was die Szene eingeschaltet hat und der Ausgang nicht
            # ausschalten kann - nicht still übergehen.
            "untouched": unberuehrt,
        }

    def _mitbeendete_loesen(self, scene: Scene, ausgeschaltet: set[str]) -> None:
        """Andere laufende Szenen, die an denselben Geräten hingen, sind mit vorbei.

        Siehe ``szenenausgang.mitbeendet``. Nur Szenen mit Merker: Was nicht
        läuft, hat nichts zu verlieren.
        """
        for andere in self.scenes:
            if andere.id == scene.id or self.merker_fuer(andere.id) is None:
                continue
            if szenenausgang.mitbeendet(
                andere.actions, self._stand_fuer(andere.actions), ausgeschaltet
            ):
                self._merker_setzen(andere.id, None)
                self._uhr_stoppen(andere.id)
                log.info(
                    "Szene '%s' mit beendet - ihre Geräte hat '%s' ausgeschaltet",
                    andere.name,
                    scene.name,
                )

    async def _rueckweg_gehen(
        self, scene_id: str, name: str, befehle: list[dict[str, Any]]
    ) -> list[dict[str, str]]:
        """Die gespeicherten Rückbefehle ausführen, einzeln abgesichert.

        Herausgelöst, weil ihn zwei gehen: die eigene Szene und die der
        Bridge (siehe fremde_szene). Ein Gerät, das nicht antwortet, darf
        den Rest des Rückwegs nicht aufhalten - sonst bleibt der halbe
        Raum stehen, wie die Szene ihn gesetzt hat.
        """
        failed: list[dict[str, str]] = []
        with as_source(scene_source(scene_id, f"{name} zurück")):
            for befehl in befehle:
                try:
                    if befehl["command"] in szenenausgang.ABLAUF_BEFEHLE:
                        # Ein Ablauf, kein Gerät (Punkt 799).
                        self.hub.automations.ablauf_stellen(
                            str(befehl["entity_id"]),
                            szenenausgang.ABLAUF_BEFEHLE[befehl["command"]],
                            f"Szene «{name}» zurück",
                        )
                    else:
                        await self.hub.integrations.dispatch_command(
                            befehl["entity_id"],
                            befehl["command"],
                            szenenausgang.daten_von(befehl),
                        )
                except Exception as err:
                    log.warning(
                        "Szene '%s' zurücknehmen: %s ging nicht (%s)",
                        name,
                        befehl.get("entity_id"),
                        err,
                    )
                    failed.append(
                        {"entity_id": str(befehl.get("entity_id")), "error": str(err)}
                    )
                await asyncio.sleep(0)
        return failed

    def _bridge_lichter_rueckweg(self, entity: Any) -> list[dict[str, Any]]:
        """Der Rückweg für die Lampen einer Bridge-Szene (rein genug, um
        von activate() und fremde_szene() geteilt zu werden).

        Welche Lampen dazugehören, sagt die Szene selbst: Die Bridge
        führt sie in ihren Aktionen mit, die Integration schreibt sie als
        `lights` in den Zustand (integrations/hue.py).

        Zurückgestellt wird alles, was dazugehört - nicht nur, was die
        Szene wirklich verändert hat. Den Unterschied kennt hier niemand:
        Was die Bridge in ihrer Szene gespeichert hat, sagt sie nicht.
        Eine Lampe, die schon richtig stand, bekommt damit ihren
        eigenen Zustand noch einmal gesetzt - das sieht man nicht.
        """
        lights = [str(x) for x in (entity.state.get("lights") or []) if str(x)]
        if not (bool(getattr(entity, "scene_toggles", True)) and lights):
            return []
        stand = self._geraete_stand(lights)
        return [
            {"entity_id": entity_id, **befehl}
            for entity_id, info in stand.items()
            if (
                befehl := szenenrueckweg.rueckbefehl(
                    str(info.get("kind") or ""),
                    list(info.get("commands") or []),
                    dict(info.get("state") or {}),
                )
            )
        ]

    async def fremde_szene(self, entity: Any) -> dict[str, Any]:
        """Eine Szene drücken, die einer Integration gehört (Hue).

        Die Bridge kann eine Szene aufrufen, aber nicht zurücknehmen -
        sie kennt kein «vorher». Der Hub kann es: Vor dem Aufrufen hält
        er fest, wie die Lampen der Szene standen, und der zweite Druck
        stellt genau das wieder her. Damit verhält sich eine Hue-Szene
        wie eine eigene, und «Bleibt aktiv» heisst überall dasselbe.
        """
        merkt_sich = bool(getattr(entity, "scene_toggles", True))
        aktiv = str(entity.state.get("state") or "") == "active"
        rueckweg = self.undo_fuer(entity.id)

        if merkt_sich and aktiv and rueckweg:
            failed = await self._rueckweg_gehen(entity.id, entity.label, rueckweg)
            self._undo_setzen(entity.id, None)
            log.info("Hue-Szene '%s' zurückgenommen", entity.label)
            return {"reverted": True, "failed": failed}

        if merkt_sich:
            befehle = self._bridge_lichter_rueckweg(entity)
            self._undo_setzen(entity.id, befehle or None)
        else:
            # Ohne Gedächtnis auch kein alter Rückweg: Wer «Löst nur aus»
            # einstellt, soll beim nächsten Druck nicht plötzlich einen
            # Zustand von vorgestern zurückbekommen.
            self._undo_setzen(entity.id, None)

        await self.hub.integrations.dispatch_command(entity.id, "activate", {})
        return {"reverted": False, "failed": []}

    async def activate(self, scene_id: str) -> dict[str, Any]:
        """Führt alle Aktionen aus und meldet, was nicht geklappt hat.

        Ein defektes Gerät darf die restliche Szene nicht verhindern – das
        Licht soll auch dann angehen, wenn der Verstärker nicht antwortet.
        """
        scene = self.get(scene_id)
        if scene is None:
            raise HomePilotError(f"Unbekannte Szene: {scene_id}")
        return await self._mit_sperre(scene, lambda: self._ausloesen(scene))

    async def _ausloesen(self, scene: Scene) -> dict[str, Any]:
        scene_id = scene.id

        # Vor dem Schalten festhalten, wie es aussah - danach ist es weg.
        # Gespeichert wird nur, was die Szene wirklich verändert: Ein
        # Fernseher, der schon aus war, gehört nicht in den Rückweg,
        # sonst ginge er beim zweiten Druck an.
        # Läuft die Szene schon und kennt ihren Rückweg, bleibt er: «Vorhin» ist
        # der Stand vor dem **ersten** Druck. Wer ihn bei jedem erneuten
        # Auslösen aus dem jetzigen Stand neu rechnet, ersetzt ihn durch den
        # Stand der Szene selbst - der Rückweg wird leer, verschwindet, und die
        # Szene steht für immer auf «aktiv», ohne etwas zurückzunehmen
        # (Punkt 803).
        if (
            scene.toggles
            and scene.exit_mode != szenenausgang.EXIT_OFF
            and self.ist_aktiv(scene)
            and self.undo_fuer(scene_id)
        ):
            if scene.auto_off > 0:
                self._uhr_stellen(scene, self._jetzt())
        elif scene.toggles and scene.exit_mode != szenenausgang.EXIT_OFF:
            vorher = self._geraete_stand(
                [str(a.get("entity_id") or "") for a in scene.actions]
            )
            rueckweg = szenenrueckweg.plane_rueckweg(scene.actions, vorher)
            # Ein Ablauf, den die Szene schon ruhen liess, steht jetzt «schon
            # aus» und käme nicht mehr in den neuen Rückweg - der alte wird
            # überschrieben, und der Gang-Ablauf bliebe für immer aus
            # (Punkt 806).
            rueckweg = szenenrueckweg.ablauf_rueckweg_behalten(
                rueckweg, self.undo_fuer(scene_id), vorher, scene.actions
            )
            # Eine Bridge-Szene (Hue) lässt sich als Ganzes nicht
            # zurücknehmen - plane_rueckweg findet an ihrer eigenen
            # Entität nichts, weil rueckbefehl für die Art "scene" immer
            # None liefert. Was sich zurückstellen lässt, sind ihre
            # Lampen (fremde_szene tut dasselbe für den Direkt-Tipp) -
            # sonst blieb eine Szene wie «Zocken / Kino» zwar richtig
            # als aktiv stehen, ein zweiter Druck nahm aber nichts von
            # dem zurück, was die Bridge-Szene an den Lampen verändert
            # hatte (Punkt 656 der Werkbank).
            # Die Lautstärke, die ``play_playlist`` selbst setzt: zuletzt,
            # damit die Musik schon steht, wenn die Box wieder leiser/lauter wird.
            rueckweg.extend(szenenrueckweg.lautstaerke_rueckweg(scene.actions, self._boxen()))
            for action in scene.actions:
                if str(action.get("command") or "") != "activate":
                    continue
                ziel = self.hub.registry.get(str(action.get("entity_id") or ""))
                if ziel is None or ziel.kind != EntityKind.SCENE:
                    continue
                rueckweg.extend(self._bridge_lichter_rueckweg(ziel))
            self._undo_setzen(scene_id, rueckweg)
            if szenenrueckweg.ablauf_befehle(rueckweg):
                self._ruhe_stellen(scene_id, self.RUHE_TAKT)
            # Die Selbst-Ausschalt-Uhr läuft ab dem eben gespeicherten
            # Auslöse-Zeitpunkt - derselbe Stempel, den auch ein Neustart
            # wieder vorfindet.
            if scene.auto_off > 0:
                eintrag = next(
                    (e for e in self._undo_lesen() if e.get("scene") == scene_id), None
                )
                if eintrag is not None and isinstance(eintrag.get("at"), (int, float)):
                    self._uhr_stellen(scene, float(eintrag["at"]))
        else:
            # Kein Rückweg, und ein alter wird verworfen: Wer die Szene
            # nachträglich auf «löst nur aus» stellt, soll nicht beim
            # nächsten Druck einen Rückweg von gestern auslösen. Dasselbe
            # bei «Alles ausschalten»: Der zweite Druck schaltet aus und
            # stellt nichts her, ein Rückweg wäre ein Zustand, den
            # niemand mehr will (Punkt 791).
            self._undo_setzen(scene_id, None)

        # «Alles ausschalten»: Gemerkt wird, sobald **eine** Aktion
        # gelungen ist - nicht erst am Ende, denn eine Szene mit
        # Warte-Schritt soll nicht Sekunden lang dunkel bleiben, obwohl
        # das Licht längst brennt. Ist keine gelungen, war nichts, was
        # man beenden könnte.
        def gemerkt() -> None:
            zeitpunkt = self._jetzt()
            self._merker_setzen(scene_id, zeitpunkt)
            self._waechter_stellen(scene_id, szenenausgang.WAECHTER_TAKT)
            if scene.auto_off > 0:
                self._uhr_stellen(scene, zeitpunkt)

        failed: list[dict[str, str]] = []
        with as_source(scene_source(scene.id, scene.name)):
            failed, _ = await self._aktionen_ausfuehren(
                scene,
                scene.actions,
                bei_erstem_erfolg=(
                    gemerkt
                    if scene.toggles and scene.exit_mode == szenenausgang.EXIT_OFF
                    else None
                ),
            )

        log.info(
            "Szene '%s' ausgelöst (%d von %d Aktionen erfolgreich)",
            scene.name,
            len(scene.actions) - len(failed),
            len(scene.actions),
        )
        return {"scene": scene.as_dict(), "failed": failed}

    async def _aktionen_ausfuehren(
        self,
        scene: Scene,
        actions: list[dict[str, Any]],
        mit_uebergang: bool = True,
        bei_erstem_erfolg: Callable[[], None] | None = None,
    ) -> tuple[list[dict[str, str]], int]:
        """Eine Aktionsliste der Szene ausführen - die Aktionen und das «Danach».

        Zurück: was nicht geklappt hat, und wie viele Geräte-Aktionen
        gelangen (Warte-Schritte zählen nicht). Herausgelöst, damit das
        «Danach» denselben Weg geht wie die Szene selbst: dieselben Befehle,
        derselbe Warte-Schritt, dieselbe Durchsage.

        ``mit_uebergang=False``: Helligkeiten sofort setzen, auch wenn die
        Szene eine Übergangszeit hat - das «Danach» soll nicht auf einer
        Rampe warten.
        """
        failed: list[dict[str, str]] = []
        gelungen = 0
        for action in actions:
            try:
                # Mit Übergangszeit werden Helligkeiten angefahren statt
                # gesetzt. Alles andere (an, aus, Storen) bleibt sofort:
                # Ein Schalter, der «langsam» schaltet, gibt es nicht.
                #
                # `data.transition` je Aktion sticht die Szene: Beim
                # Lichtwecker soll das Licht über zwanzig Minuten
                # kommen, die Nachttischlampe aber sofort an – vorher
                # galt die eine Zahl pauschal für jede Lampe.
                uebergang = transition_for(scene, action) if mit_uebergang else 0.0
                if uebergang > 0 and action["command"] == "set_brightness":
                    await self._fade(scene, action, uebergang)
                elif action["command"] == "announce":
                    await self._announce(action)
                elif action["command"] == "wait":
                    await self._warten(action)
                    continue
                elif action["command"] in szenenausgang.ABLAUF_BEFEHLE:
                    # Ein Ablauf statt eines Geräts (Punkt 798): «Licht Eingang»
                    # soll an Weihnachten nicht von selbst angehen. In
                    # ``entity_id`` steht sein Name oder seine Kennung.
                    self.hub.automations.ablauf_stellen(
                        str(action["entity_id"]),
                        szenenausgang.ABLAUF_BEFEHLE[action["command"]],
                        f"Szene «{scene.name}»",
                    )
                else:
                    await self.hub.integrations.dispatch_command(
                        action["entity_id"], action["command"], szenenausgang.daten_von(action)
                    )
                gelungen += 1
                if gelungen == 1 and bei_erstem_erfolg is not None:
                    bei_erstem_erfolg()
            except Exception as err:
                log.warning(
                    "Szene '%s': %s konnte nicht geschaltet werden: %s",
                    scene.name,
                    action.get("entity_id"),
                    err,
                )
                failed.append({"entity_id": action.get("entity_id", ""), "error": str(err)})
            await asyncio.sleep(0)
        return failed, gelungen

    def _uhr_stellen(self, scene: Scene, ausgeloest: float) -> None:
        """Die Selbst-Ausschalt-Uhr dieser Szene (neu) stellen.

        Je Szene läuft höchstens eine; ein neues Auslösen ersetzt die
        alte. Beim Klingeln wird nachgesehen statt blind geschaltet:
        Wurde die Szene von Hand zurückgenommen oder frisch neu
        ausgelöst, ist der gespeicherte Auslöse-Zeitpunkt ein anderer,
        und diese Uhr tut nichts.
        """
        alte = self._uhren.pop(scene.id, None)
        if alte is not None:
            alte.cancel()
        rest = restlaufzeit(ausgeloest, scene.auto_off, time.time())
        if rest is None:
            return

        async def klingeln() -> None:
            await asyncio.sleep(rest)
            if scene.toggles and scene.exit_mode == szenenausgang.EXIT_OFF:
                await self._auto_ausgang(scene, ausgeloest)
                return
            async with self._gesperrt(scene):
                eintrag = next(
                    (e for e in self._undo_lesen() if e.get("scene") == scene.id), None
                )
                if eintrag is None or eintrag.get("at") != ausgeloest:
                    return
                await self._auto_aus(scene, eintrag)

        task = asyncio.create_task(klingeln())
        self._uhren[scene.id] = task
        task.add_done_callback(
            lambda fertig: (
                self._uhren.pop(scene.id, None)
                if self._uhren.get(scene.id) is fertig
                else None
            )
        )

    async def _auto_aus(self, scene: Scene, eintrag: dict[str, Any]) -> None:
        """Nach der Frist: alles aus, was die Szene verändert hat.

        Bewusst *aus* und nicht zurück in den vorherigen Zustand: Der
        Sternenhimmel um 19:30 soll um 20:15 dunkel sein - auch wenn das
        Licht vor der Szene an war. «Vorher» ist nach einer Stunde kein
        Zustand mehr, den jemand zurückwill; der zweite Druck auf den
        Knopf stellt ihn weiterhin her, die Uhr nicht.
        """
        betroffene = [
            str(befehl.get("entity_id") or "")
            for befehl in eintrag.get("commands") or []
            if isinstance(befehl, dict)
        ]
        befehle = szenenrueckweg.aus_befehle(
            betroffene, self._geraete_stand(betroffene)
        )
        with as_source(scene_source(scene.id, f"{scene.name} aus")):
            for befehl in befehle:
                try:
                    await self.hub.integrations.dispatch_command(
                        befehl["entity_id"], befehl["command"], {}
                    )
                except Exception as err:
                    log.warning(
                        "Szene '%s' ausschalten: %s ging nicht (%s)",
                        scene.name,
                        befehl["entity_id"],
                        err,
                    )
                await asyncio.sleep(0)
        # Die Szene ist damit vorbei - der alte Rückweg gälte einem
        # Zustand, den es nicht mehr gibt.
        self._undo_setzen(scene.id, None)
        # Auch das «Danach» gehört zum Ende, ob jemand drückt oder die
        # Frist abläuft.
        if scene.exit_actions:
            await self._danach(scene)
        log.info(
            "Szene '%s' nach %d Minuten ausgeschaltet (%d Geräte)",
            scene.name,
            scene.auto_off // 60,
            len(befehle),
        )

    async def _auto_ausgang(self, scene: Scene, ausgeloest: float) -> None:
        """Nach der Frist: derselbe Ausgang wie beim zweiten Druck (Punkt 791).

        Aus und «Danach», nicht nur das Aus: Wer «PS zocken» auf zwei
        Stunden stellt, will nach den zwei Stunden das Deckenlicht
        wieder, wie wenn er selbst gedrückt hätte. Hat in der Zwischenzeit
        jemand die Szene beendet, neu ausgelöst oder von Hand verlassen,
        tut die Uhr nichts: Sonst schaltete sie das Deckenlicht an, weil
        jemand um acht alles abgestellt hat und um neun die Frist klingelt.
        """
        async with self._gesperrt(scene):
            if self.merker_fuer(scene.id) != ausgeloest or not self.ist_aktiv(scene):
                return
            await self._ausgang_gehen(scene)
        log.info(
            "Szene '%s' nach %d Minuten beendet", scene.name, scene.auto_off // 60
        )

    async def _fade(
        self, scene: Scene, action: dict[str, Any], seconds: float
    ) -> None:
        """Eine Helligkeit über die Übergangszeit anfahren.

        Im Hintergrund, damit die übrigen Aktionen der Szene nicht warten –
        eine halbstündige Rampe darf das Licht im Flur nicht aufhalten. Der
        Startwert kommt vom Gerät selbst; ist es aus, beginnt die Rampe bei
        null und schaltet mit dem ersten Schritt ein.
        """
        entity_id = action["entity_id"]
        target = int(szenenausgang.daten_von(action).get("brightness") or 0)
        entity = self.hub.registry.get(entity_id)
        current = 0
        if entity is not None and entity.state.get("state") == "on":
            try:
                current = int(entity.state.get("brightness") or 0)
            except (TypeError, ValueError):
                current = 0
        steps = ramp(current, target, seconds)

        async def run() -> None:
            for wait, value in steps:
                if wait:
                    await asyncio.sleep(wait)
                try:
                    await self.hub.integrations.dispatch_command(
                        entity_id, "set_brightness", {"brightness": value}
                    )
                except Exception as err:
                    log.warning(
                        "Szene '%s': Übergang für %s abgebrochen (%s)",
                        scene.name,
                        entity_id,
                        err,
                    )
                    return

        task = asyncio.create_task(run())
        self._fades.add(task)
        task.add_done_callback(self._fades.discard)

    async def _announce(self, action: dict[str, Any]) -> None:
        """Eine Durchsage als Szenen-Aktion (Punkt 657 der Werkbank).

        Dieselbe Rechnung wie ein Ablauf (core/automation.py, Aktionsart
        "broadcast") - text zu Sprache, aber auf genau den einen
        Lautsprecher der Aktion statt auf eine Liste. Nicht als
        Integrations-Befehl: Die Bridge/Box kennt kein "announce", nur
        `play_url` - `say.speak` löst Text zu Sprache auf und ruft das
        selbst auf.
        """
        from . import say

        data = szenenausgang.daten_von(action)
        text = str(data.get("text") or "").strip()
        if not text:
            raise HomePilotError("Durchsage braucht einen Text.")
        await say.speak(
            self.hub,
            text,
            speakers=[str(action.get("entity_id") or "")],
            volume=data.get("volume"),
        )

    async def _warten(self, action: dict[str, Any]) -> None:
        """Ein Warte-Schritt innerhalb einer Szene (Punkt 658 der Werkbank).

        Gewünscht im Haus: eine Wartezeit zwischen zwei Gruppen von
        Aktionen, statt einer Szene, die alles auf einen Schlag schaltet
        - «Licht aus, drei Sekunden warten, Store zu» statt beidem
        gleichzeitig. Dieselbe Rechnung wie ein Ablauf
        (core/automation.py, Aktionsart "delay"), nur innerhalb einer
        Szene: Kein eigener Aktionstyp, sondern ein Kommando ohne
        Entität - die einzige Aktion einer Szene, die keine braucht.
        """
        sekunden = warte_dauer(szenenausgang.daten_von(action))
        if sekunden > 0:
            await asyncio.sleep(sekunden)
