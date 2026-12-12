"""Klang im 3D-Haus (Punkt 789): der Zwischenspeicher für die Mitglieder der Gruppen.

Eine Multiroom-Gruppe von Google Cast weiss, aus welchen Boxen sie besteht - fragen lässt sich
das aber nur über eine **eigene Verbindung** zur Gruppe (``gruppen_mitglieder`` in
``integrations/google_cast.py``: bis zu zwölf Sekunden). Das darf nie in einer Anfrage
geschehen. Darum fragt hier ein Hintergrundauftrag, und die Route liest nur, was schon da ist.

Vier Regeln, je mit einem Test:

* **Höchstens eine Abfrage je Gruppe zugleich.** Zwei offene Karten, die beide nach der Gruppe
  fragen, öffneten sonst zwei Verbindungen zur selben Box.
* **Erneuert wird nach zehn Minuten**, und nur, wenn die Gruppe spielt: Eine stille Gruppe
  braucht keine Linien, und die Abfrage weckt die Box nicht auf (sie ist eine Verbindung wie die
  der App), kostet aber jedes Mal zwölf Sekunden Funk.
* **Eine leere Antwort ist keine Antwort.** ``gruppen_mitglieder`` gibt bei einem Fehler eine
  leere Liste statt eines Fehlers. Eine Gruppe ohne Mitglieder gibt es nicht - also gilt sie als
  ungelesen und wird nach zwei Minuten noch einmal gefragt, nicht erst nach zehn.
* **Der Dienst führt nichts aus.** Er liest Mitglieder und merkt sie; kein Befehl geht von hier
  an eine Box.

Der Speicher hält nur Kennungen des Hubs. Welche davon eine Person sieht, entscheidet die Route
beim Antworten (``haus3dklang.gruppen_zeilen``), nie der Dienst: Er kennt keine Person.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .hub import Hub

log = logging.getLogger(__name__)

#: So lange gilt ein gelesenes Ergebnis (Sekunden).
ERNEUERN_S = 600.0
#: So lange wartet der Dienst nach einer leeren Antwort oder einem Fehler (Sekunden).
FEHLER_PAUSE_S = 120.0
#: So lange darf eine Abfrage höchstens dauern; die Box braucht selbst bis zu zwölf.
FRIST_S = 20.0
#: So viele Gruppen fragen gleichzeitig.
GLEICHZEITIG = 2

Leser = Callable[[str], Awaitable[list[str]]]


class Gruppenstand:
    """Die Mitglieder der Gruppen, im Hintergrund gelesen und im Speicher gemerkt."""

    def __init__(self, hub: Hub | None = None, leser: Leser | None = None) -> None:
        self.hub = hub
        #: Austauschbar: Die Tests sollen keine Box fragen.
        self._leser = leser
        #: Die Uhr, austauschbar wie bei ``Haus3dDienst.uhr``.
        self.uhr: Callable[[], float] = time.monotonic
        self._stand: dict[str, tuple[list[str], float]] = {}
        self._versuch: dict[str, float] = {}
        self._laeuft: dict[str, asyncio.Task[None]] = {}
        self._sperre: asyncio.Semaphore | None = None
        self.abfragen = 0

    # ── Lesen ──────────────────────────────────────────────────────────

    def mitglieder(self, gruppe: str) -> tuple[list[str], str]:
        """(Hub-Kennungen der Mitglieder, ``gelesen`` oder ``unbekannt``) - nie warten, nie fragen."""
        eintrag = self._stand.get(gruppe)
        if eintrag is None:
            return [], "unbekannt"
        return list(eintrag[0]), "gelesen"

    def alle(self) -> dict[str, tuple[list[str], str]]:
        return {gruppe: self.mitglieder(gruppe) for gruppe in self._stand}

    # ── Nachlesen ──────────────────────────────────────────────────────

    def faellig(self, gruppe: str, spielt: bool) -> bool:
        """Soll jetzt gefragt werden? (rein bis auf die Uhr, testbar)"""
        if not spielt or gruppe in self._laeuft:
            return False
        jetzt = self.uhr()
        eintrag = self._stand.get(gruppe)
        if eintrag is not None:
            return jetzt - eintrag[1] >= ERNEUERN_S
        letzter = self._versuch.get(gruppe)
        return letzter is None or jetzt - letzter >= FEHLER_PAUSE_S

    def anfordern(self, gruppe: str, spielt: bool) -> bool:
        """Im Hintergrund nachlesen, wenn es fällig ist. Wartet nie. Ergibt, ob eine Abfrage anlief."""
        if not self.faellig(gruppe, spielt):
            return False
        try:
            schleife = asyncio.get_running_loop()
        except RuntimeError:
            return False
        if self._sperre is None:
            self._sperre = asyncio.Semaphore(GLEICHZEITIG)
        self._versuch[gruppe] = self.uhr()
        aufgabe = schleife.create_task(self._lesen(gruppe))
        self._laeuft[gruppe] = aufgabe

        def fertig(_aufgabe: asyncio.Future[None], g: str = gruppe) -> None:
            self._laeuft.pop(g, None)

        aufgabe.add_done_callback(fertig)
        return True

    async def _lesen(self, gruppe: str) -> None:
        sperre = self._sperre
        if sperre is None:  # pragma: no cover - ``anfordern`` legt sie an
            return
        async with sperre:
            self.abfragen += 1
            try:
                kennungen = await asyncio.wait_for(self._holen(gruppe), FRIST_S)
            except Exception:
                # Ein Fehler hier trifft nur diese Gruppe: Linien fehlen, mehr nicht.
                log.debug("haus3d_klang gruppe_nicht_lesbar", exc_info=True)
                return
        if kennungen:
            self._stand[gruppe] = (kennungen, self.uhr())

    async def _holen(self, gruppe: str) -> list[str]:
        if self._leser is not None:
            return await self._leser(gruppe)
        return await self._vom_hub(gruppe)

    async def _vom_hub(self, gruppe: str) -> list[str]:
        """Die Mitglieder von der Integration der Gruppe - als Kennungen des Hubs."""
        hub: Any = self.hub
        if hub is None:
            return []
        entity = hub.registry.get(gruppe)
        if entity is None:
            return []
        integration = hub.integrations.get(entity.integration)
        if integration is None or not hasattr(integration, "gruppen_mitglieder"):
            return []
        zeilen = await integration.gruppen_mitglieder(gruppe)
        return [str(z["entity_id"]) for z in zeilen if isinstance(z, dict) and z.get("entity_id")]

    # ── Halt ───────────────────────────────────────────────────────────

    async def stop(self) -> None:
        """Offene Abfragen abbrechen. Der Speicher bleibt (ein Hub, der neu startet, fängt ohnehin leer an)."""
        aufgaben = list(self._laeuft.values())
        for aufgabe in aufgaben:
            aufgabe.cancel()
        if aufgaben:
            await asyncio.gather(*aufgaben, return_exceptions=True)
        self._laeuft.clear()
