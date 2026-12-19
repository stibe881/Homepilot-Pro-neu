"""Zentraler Zustandsspeicher für alle Entitäten."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from . import geraeteart
from .entity import Entity, remote_scenes_lesen
from .errors import UnknownEntityError
from .eventlog import worth_recording
from .events import EventBus
from .source import current as current_source

StateProvider = Callable[[str], "dict[str, Any] | None"]
RoomProvider = Callable[[str], "str | None"]
MetaProvider = Callable[[str], "dict[str, Any] | None"]
#: Woher «seit wann steht das so?» kommt, solange der Hub den Wechsel
#: nicht selbst miterlebt hat - beim Start also für jedes Gerät.
#: (entity_id, kind, state) → der Protokolleintrag, mit dem dieser
#: Zustand begann (core/eventlog.py: letzter_wechsel).
ChangeProvider = Callable[[str, str, "dict[str, Any]"], "dict[str, Any] | None"]

#: entity_id → alle Zimmer, für die das Gerät zählt (erstes = Standort).
RoomsProvider = Callable[[str], "list[str] | None"]


class EntityRegistry:
    def __init__(self, bus: EventBus) -> None:
        self._entities: dict[str, Entity] = {}
        self.bus = bus
        self.state_provider: StateProvider | None = None
        #: Liefert *alle* Zimmer einer Entität, das erste ist ihr Standort.
        self.rooms_provider: RoomsProvider | None = None
        # Liefert {name?, favorite?, group?} pro Entität (in der App gesetzt).
        self.meta_provider: MetaProvider | None = None
        # Liefert die Kennung der zusammengefassten Leuchte, in der eine
        # Entität aufgeht – oder None. Gefüllt von der group-Integration.
        self.combined_provider: RoomProvider | None = None
        # Liefert den Protokolleintrag, mit dem der jetzige Zustand begann
        # (core/eventlog.py: letzter_wechsel). Ohne ihn wüsste ein frisch
        # gestarteter Hub von keinem Gerät, seit wann es so dasteht.
        self.change_provider: ChangeProvider | None = None

    def _apply_meta(self, entity: Entity) -> None:
        if self.combined_provider is not None:
            entity.combined_into = self.combined_provider(entity.id)
        if self.meta_provider is None:
            # Auch ohne Angaben aus der App gilt, was der Name sagt.
            self._art_anwenden(entity, {})
            return
        meta = self.meta_provider(entity.id) or {}
        entity.display_name = meta.get("name") or None
        entity.favorite = bool(meta.get("favorite"))
        entity.group = meta.get("group") or None
        # Vorgabe «ja»: Gespeichert wird nur die Abweichung, damit der
        # Eintrag klein bleibt (siehe hub.set_entity_meta).
        entity.scene_toggles = meta.get("scene_toggles", True) is not False
        entity.room_only = meta.get("room_only", False) is True
        art = meta.get("contact_kind")
        entity.contact_kind = art if art in ("window", "door") else None
        entity.battery_type = meta.get("battery_type") or None
        entity.remote_scenes = remote_scenes_lesen(meta.get("remote_scenes"))
        self._art_anwenden(entity, meta)

    @staticmethod
    def _art_anwenden(entity: Entity, meta: dict[str, Any]) -> None:
        """Die in der App gewählte Geräteart auf ``kind`` legen (Punkt 757).

        Was die Integration gemeldet hat, wird beim ersten Mal gemerkt -
        von dort aus rechnet jede spätere Wahl, auch die Rücknahme.
        """
        if entity.native_kind is None:
            entity.native_kind = entity.kind
        # Ohne Wahl schliesst der Hub aus dem Namen («Monitore» ist kein
        # Licht) - mit dem Namen, den das Gerät in der App trägt.
        art, geraten = geraeteart.art_bestimmen(
            entity.native_kind, meta.get("device_art"), entity.display_name or entity.name
        )
        entity.device_art = art
        entity.device_art_guessed = geraten
        entity.kind = geraeteart.wirksame_art(entity.native_kind, art)

    def _aus_protokoll(self, entity: Entity, state: dict[str, Any]) -> bool:
        """«Seit wann steht das so?» aus dem Protokoll holen (in place).

        Der Zeitpunkt am Gerät entsteht, wenn der Hub den Wechsel selbst
        miterlebt. Nach einem Update ist er leer - und im Blatt «Fenster
        offen» stand neben der Terrassentüre nichts. Ausgerechnet dann,
        denn eine Türe, die schon vor dem Update offen stand, steht
        lange offen.

        Nur, solange der Hub in diesem Lauf noch keinen Wechsel gesehen
        hat: Danach weiss er es selbst und besser. Und nur, wenn das
        Protokoll denselben Zustand nennt - sonst hat sich etwas
        geändert, während der Hub nicht lief, und wann das war, weiss
        hier niemand.

        Zurück kommt, ob etwas gefunden wurde.
        """
        if self.change_provider is None or entity.last_change is not None:
            return False
        wechsel = self.change_provider(entity.id, str(entity.kind), state)
        at = (wechsel or {}).get("at")
        if not isinstance(at, (int, float)):
            return False
        entity.last_change = float(at)
        quelle = (wechsel or {}).get("source") or {}
        # Nur eine Quelle, die etwas sagt: {kind: None} wäre ein
        # «wodurch?», das keines ist.
        if quelle.get("kind"):
            entity.last_source = dict(quelle)
        return True

    def get(self, entity_id: str) -> Entity | None:
        return self._entities.get(entity_id)

    def all(self) -> list[Entity]:
        return list(self._entities.values())

    async def add(self, entity: Entity) -> None:
        if self.rooms_provider is not None:
            # Die Zuordnung aus config.yaml und App sticht, was die
            # Integration selbst vorgeschlagen hat - aber nur, wenn es
            # eine gibt. Leer heisst «nichts zugewiesen», nicht «in
            # keinem Zimmer».
            zimmer = self.rooms_provider(entity.id)
            if zimmer:
                entity.rooms = list(zimmer)
                entity.room = zimmer[0]
        if not entity.rooms and entity.room:
            # Eine Integration, die nur ``room`` setzt (die meisten tun
            # das), soll trotzdem in der Liste stehen - sonst müsste
            # jede Abfrage beide Felder zusammensuchen.
            entity.rooms = [entity.room]
        self._apply_meta(entity)
        if entity.available:
            entity.last_seen = time.time()
        if self.state_provider is not None:
            restored = self.state_provider(entity.id)
            if restored:
                # Was die Integration liefert, gewinnt; Gespeichertes füllt
                # nur die Lücken (siehe supabase/README.md).
                entity.state = {**restored, **entity.state}
        # «Seit wann steht die Terrassentüre offen?» Gefragt wird nach dem
        # Zusammenführen des Zustands, denn verglichen wird mit dem, was
        # am Ende dasteht.
        self._aus_protokoll(entity, entity.state)
        self._entities[entity.id] = entity
        await self.bus.publish("entity_added", {"entity": entity.as_dict()})

    async def set_combined(self, entity_id: str, group_id: str | None) -> None:
        """Diese Entität geht in einer zusammengefassten Leuchte auf – oder
        nicht mehr. Meldet die Änderung, damit die App sie sofort aus- bzw.
        wieder einblendet."""
        entity = self._entities.get(entity_id)
        if entity is None or entity.combined_into == group_id:
            return
        entity.combined_into = group_id
        await self.bus.publish(
            "state_changed",
            {
                "entity_id": entity_id,
                "old_state": dict(entity.state),
                "new_state": dict(entity.state),
                "entity": entity.as_dict(),
                "source": current_source(),
            },
        )

    async def set_commands(self, entity_id: str, commands: list[str]) -> None:
        """Was eine Entität kann, hat sich geändert - und die App muss es
        erfahren.

        Für die zusammengefassten Leuchten (integrations/group.py): Was
        eine Leuchte kann, steht erst fest, wenn ihre Mitglieder da sind
        - und eine Hue-Bridge meldet sich langsamer, als der Hub startet.
        Wurde die Leuchte vorher angelegt, blieb ihre Befehlsliste für
        immer bei «ein, aus, umschalten», auch wenn alle fünf Spots
        längst Farbe können. In der App hiess das: Beim Ablauf-Schritt
        fehlten Helligkeit, Farbe und Weissanteil, denn die drei hängen
        genau an dieser Liste.

        Meldet über ``state_changed`` wie ``set_combined`` - der Zustand
        bleibt dabei, wie er ist; die App ersetzt die ganze Entität und
        sieht damit die neue Liste.
        """
        entity = self._entities.get(entity_id)
        if entity is None or list(entity.commands) == list(commands):
            return
        entity.commands = list(commands)
        await self.bus.publish(
            "state_changed",
            {
                "entity_id": entity_id,
                "old_state": dict(entity.state),
                "new_state": dict(entity.state),
                "entity": entity.as_dict(),
                "source": current_source(),
            },
        )

    async def set_name(self, entity_id: str, name: str) -> None:
        """Das Gerät heisst bei seiner Integration jetzt anders - und die App muss es erfahren.

        Gemeldet aus dem Haus: In der Hue-App eine Szene von
        «Konzentrieren» in «Arbeiten» umbenannt, «in HomePilot wird aber
        immer noch Konzentrieren angezeigt». Der Name kam nur beim
        Anlegen mit; danach blieb er, bis jemand das Gerät löschte. Den
        selbst vergebenen Namen (`label`) berührt das nicht - wer in
        HomePilot umbenannt hat, behält seinen.

        Meldet über ``state_changed`` wie ``set_commands``.
        """
        entity = self._entities.get(entity_id)
        name = str(name or "").strip()
        if entity is None or not name or entity.name == name:
            return
        entity.name = name
        await self.bus.publish(
            "state_changed",
            {
                "entity_id": entity_id,
                "old_state": dict(entity.state),
                "new_state": dict(entity.state),
                "entity": entity.as_dict(),
                "source": current_source(),
            },
        )

    async def set_room(self, entity_id: str, rooms: list[str] | str | None) -> None:
        """Ändert die Raumzuordnung einer Entität und meldet es der App.

        Nimmt einen Raum oder mehrere (Punkt 539). Der erste ist der
        Standort - er bleibt in ``room``, weil daran die Kachel und der
        Namensvorschlag hängen.
        """
        entity = self._entities.get(entity_id)
        if entity is None:
            raise UnknownEntityError(entity_id)
        liste = [rooms] if isinstance(rooms, str) else list(rooms or [])
        if entity.rooms == liste:
            return
        entity.rooms = liste
        entity.room = liste[0] if liste else None
        await self.bus.publish(
            "state_changed",
            {
                "entity_id": entity_id,
                "old_state": dict(entity.state),
                "new_state": dict(entity.state),
                "entity": entity.as_dict(),
                "source": current_source(),
            },
        )

    async def set_meta(self, entity_id: str, meta: dict[str, Any]) -> None:
        """Setzt Anzeigename/Favorit/Gruppe einer Entität und meldet es."""
        entity = self._entities.get(entity_id)
        if entity is None:
            raise UnknownEntityError(entity_id)
        entity.display_name = meta.get("name") or None
        entity.favorite = bool(meta.get("favorite"))
        entity.group = meta.get("group") or None
        entity.scene_toggles = meta.get("scene_toggles", True) is not False
        entity.room_only = meta.get("room_only", False) is True
        art = meta.get("contact_kind")
        entity.contact_kind = art if art in ("window", "door") else None
        entity.battery_type = meta.get("battery_type") or None
        entity.remote_scenes = remote_scenes_lesen(meta.get("remote_scenes"))
        self._art_anwenden(entity, meta)
        await self.bus.publish(
            "state_changed",
            {
                "entity_id": entity_id,
                "old_state": dict(entity.state),
                "new_state": dict(entity.state),
                "entity": entity.as_dict(),
                "source": current_source(),
            },
        )

    async def remove(self, entity_id: str) -> None:
        entity = self._entities.pop(entity_id, None)
        if entity is not None:
            await self.bus.publish("entity_removed", {"entity_id": entity_id})

    async def update_state(
        self,
        entity_id: str,
        changes: dict[str, Any],
        available: bool | None = None,
    ) -> None:
        """Merged Änderungen in den Zustand und publiziert state_changed.

        Publiziert nur, wenn sich tatsächlich etwas geändert hat.

        Achtung, Falle: Gemerged heisst *gemerged*. Ein Feld, das eine
        Integration in ``changes`` weglässt, behält seinen bisherigen
        Wert - was Teil-Aktualisierungen erlaubt, aber Werte auch
        festkleben lässt. Was verschwinden können muss (eine Restzeit,
        ein laufendes Programm), gehört deshalb ausdrücklich als ``None``
        hinein, nicht weggelassen. Genau daran hing wochenlang ein «noch
        1 min» an einer längst fertigen Waschmaschine.
        """
        entity = self._entities.get(entity_id)
        if entity is None:
            raise UnknownEntityError(entity_id)

        old_state = dict(entity.state)
        new_state = {**old_state, **changes}
        availability_changed = available is not None and available != entity.available

        # «Zuletzt gesehen» hängt am Melden, nicht am Ändern. Das stand
        # vorher unter der Abkürzung weiter unten – mit der Folge, dass ein
        # Licht, das seit einer Woche brennt und alle fünf Minuten
        # brav dasselbe meldet, in der App als «zuletzt gesehen vor 7
        # Tagen» stand. Genau umgekehrt: Es meldet sich pausenlos.
        if available is not False and (available is True or entity.available):
            entity.last_seen = time.time()

        if new_state == old_state and not availability_changed:
            return

        # Wer war es? Dieselbe Frage wie im Protokoll, dieselbe Regel -
        # und die Antwort reist am Zustand mit, statt einen eigenen
        # Abruf je Kachel zu kosten.
        if worth_recording(entity.kind, old_state, new_state):
            # Der erste Wechsel nach einem Start ist oft gar keiner: Viele
            # Anbindungen melden das Gerät zuerst als «unbekannt» und
            # liefern den Zustand eine Sekunde später nach. «Gerade eben
            # geöffnet» stünde dann an einer Türe, die seit dem Frühstück
            # offen ist. Kennt das Protokoll diesen Zustand schon, gilt
            # dessen Zeitpunkt.
            if not self._aus_protokoll(entity, new_state):
                entity.last_change = time.time()
                quelle = current_source()
                entity.last_source = dict(quelle) if quelle else None

        entity.state = new_state
        if available is not None:
            if availability_changed:
                entity.last_availability_change = time.time()
            entity.available = available

        await self.bus.publish(
            "state_changed",
            {
                "entity_id": entity_id,
                "old_state": old_state,
                "new_state": dict(new_state),
                "entity": entity.as_dict(),
                # Ob sich gerade die *Erreichbarkeit* geändert hat – der
                # Zustand sagt das nicht, und der Auslöser «meldet sich
                # nicht mehr» braucht genau diese Flanke, nicht den Pegel.
                "availability_changed": availability_changed,
                # Wer die Änderung ausgelöst hat – Grundlage für die Frage
                # „warum ist das passiert?“ in der App.
                "source": current_source(),
            },
        )
