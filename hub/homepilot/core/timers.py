"""Küchen-Timer: Minuten wählen, und der Hub meldet sich.

Der Eierwecker, den man nie suchen muss: Nach Ablauf kommt eine Push an
alle und - wo Cast-Boxen stehen - eine Durchsage.

Die Timer liegen in der ``hub.data`` und überleben damit den Neustart.
«Bewusst nur im Speicher» stand hier lange - mit der Begründung, ein
Küchen-Timer laufe Minuten, keine Tage. Das Argument übersieht, wann
dieser Hub neu startet: beim Update-Knopf, und der wird gern abends
gedrückt - genau dann, wenn in der Küche etwas im Ofen ist. Ein Wecker,
der beim Ausliefern stirbt, ist ein kaputter Wecker.

Wiederhergestellt wird ehrlich: Ein Timer, der während des Neustarts
abgelaufen ist, meldet sich sofort mit dem Hinweis, dass er verspätet
kommt - lieber eine späte Meldung als gar keine, das Essen steht ja
immer noch im Ofen.
"""

from __future__ import annotations

import asyncio
import logging
import secrets
import time
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from .errors import HomePilotError

if TYPE_CHECKING:
    from .hub import Hub

log = logging.getLogger(__name__)

MAX_MINUTES = 180
MAX_TEXT = 100

#: Wo die laufenden Timer liegen (siehe persistence.py).
STORE_KEY = "kitchen_timers"

#: Länger als das darf eine Meldung nicht verspätet sein. Wer den Hub
#: einen halben Tag ausgeschaltet lässt, braucht keinen Eierwecker von
#: gestern - der Fall ist dann ohnehin gelaufen.
MAX_VERSPAETUNG = 3600.0


def neuer_eintrag(
    minutes: float,
    text: str,
    by: str,
    jetzt: float,
    sprechen: bool = True,
    ziele: Sequence[str] | None = None,
    kennung: str | None = None,
) -> dict[str, Any]:
    """Der Eintrag eines neuen Timers - ohne ihn zu starten (rein, testbar).

    ``sprechen`` und ``ziele`` halten fest, ob der Timer beim Ablauf seinen
    Text durchsagen darf und auf welchen Boxen. Das entscheidet, wer ihn
    gestellt hat (`core/zugriff.py`, `urteil_durchsage`): Wer nicht
    durchsagen darf, soll es auch nicht über den Eierwecker tun - der Text
    ist frei wählbar und klänge sonst auf allen Boxen des Hauses."""
    cleaned = (text or "").strip()[:MAX_TEXT]
    if not (0 < minutes <= MAX_MINUTES):
        raise HomePilotError(
            f"Zwischen einer Minute und {MAX_MINUTES} Minuten - ein "
            "Küchen-Timer ist kein Kalender."
        )
    return {
        "id": kennung or secrets.token_urlsafe(8),
        "text": cleaned or "Der Timer ist um.",
        "ends_at": jetzt + minutes * 60,
        "minutes": round(minutes),
        "by": by,
        "sprechen": bool(sprechen),
        "ziele": list(ziele) if ziele is not None else None,
    }


#: Felder, die nur der Hub braucht: wer beim Ablauf sprechen darf und auf
#: welchen Boxen. `ziele` nennt Kennungen - für ein Konto, das diese Boxen nicht
#: sieht, ein Verrat; die App braucht beides nicht.
NUR_HUB = ("sprechen", "ziele")


def oeffentlich(eintrag: dict[str, Any]) -> dict[str, Any]:
    """Der Timer-Eintrag ohne die Felder, die nur der Hub liest (rein, testbar)."""
    return {schluessel: wert for schluessel, wert in eintrag.items() if schluessel not in NUR_HUB}


class KitchenTimers:
    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        # id → {id, text, ends_at, by, task}
        self._timers: dict[str, dict[str, Any]] = {}

    def list(self) -> list[dict[str, Any]]:
        """Laufende Timer, der nächste zuerst - ohne die Task-Objekte.

        So, wie sie in der Datendatei stehen: mit `sprechen` und `ziele`.
        Für Antworten an die App gibt es `anzeigen`."""
        entries = [
            {key: value for key, value in entry.items() if key != "task"}
            for entry in self._timers.values()
        ]
        return sorted(entries, key=lambda entry: entry["ends_at"])

    def anzeigen(self) -> Sequence[dict[str, Any]]:
        """Die laufenden Timer, wie die App sie sehen darf."""
        return [oeffentlich(eintrag) for eintrag in self.list()]

    def start(
        self,
        minutes: float,
        text: str,
        by: str,
        sprechen: bool = True,
        ziele: Sequence[str] | None = None,
    ) -> dict[str, Any]:
        entry = neuer_eintrag(minutes, text, by, time.time(), sprechen, ziele)
        entry["task"] = asyncio.create_task(self._run(entry))
        self._timers[entry["id"]] = entry
        self._merken()
        return {key: value for key, value in entry.items() if key != "task"}

    def cancel(self, timer_id: str) -> bool:
        entry = self._timers.pop(timer_id, None)
        if entry is None:
            return False
        entry["task"].cancel()
        self._merken()
        return True

    def extend(self, timer_id: str, minutes: float) -> dict[str, Any] | None:
        """Einen laufenden Timer um ein paar Minuten verlängern.

        Der Griff «+5 min» auf der Sperrbildschirm-Karte (Punkt 605 der
        Werkbank): Die Pasta braucht doch noch etwas, und die Karte liegt
        schon in der Hand - ein neuer Timer aus der App wäre der lange
        Weg. Gerechnet wird ab dem alten Ende, nicht ab jetzt; die
        Obergrenze bleibt dieselbe wie beim Start. None, wenn es den
        Timer nicht (mehr) gibt - dann ist er eben schon abgelaufen.
        """
        entry = self._timers.get(timer_id)
        if entry is None:
            return None
        if not (0 < minutes <= MAX_MINUTES):
            raise HomePilotError(
                f"Zwischen einer Minute und {MAX_MINUTES} Minuten - ein "
                "Küchen-Timer ist kein Kalender."
            )
        jetzt = time.time()
        neues_ende = max(float(entry["ends_at"]), jetzt) + minutes * 60
        if neues_ende - jetzt > MAX_MINUTES * 60:
            raise HomePilotError(
                f"Länger als {MAX_MINUTES} Minuten läuft ein Küchen-Timer nicht."
            )
        # Die alte Aufgabe schläft auf das alte Ende zu - sie muss weg,
        # sonst meldet sich der Timer zweimal: einmal alt, einmal neu.
        entry["task"].cancel()
        entry["ends_at"] = neues_ende
        entry["minutes"] = int(entry.get("minutes") or 0) + round(minutes)
        entry["task"] = asyncio.create_task(self._run(entry))
        self._merken()
        return {key: value for key, value in entry.items() if key != "task"}

    def restore(self) -> None:
        """Beim Hub-Start: gemerkte Timer wieder aufnehmen.

        Drei Fälle, drei Antworten: Was noch läuft, läuft weiter. Was
        während des Neustarts abgelaufen ist, meldet sich sofort - mit
        dem Hinweis, dass es verspätet kommt. Was länger als eine Stunde
        her ist, wird stillschweigend verworfen; ein Eierwecker von
        gestern hilft niemandem mehr.
        """
        jetzt = time.time()
        for roh in self.hub.data.get(STORE_KEY):
            if not isinstance(roh, dict) or not roh.get("id"):
                continue
            try:
                ends_at = float(roh.get("ends_at") or 0)
            except (TypeError, ValueError):
                continue
            if ends_at <= jetzt - MAX_VERSPAETUNG:
                continue
            entry: dict[str, Any] = {
                "id": str(roh["id"]),
                "text": str(roh.get("text") or "Der Timer ist um."),
                "ends_at": ends_at,
                "minutes": int(roh.get("minutes") or 0),
                "by": str(roh.get("by") or ""),
                # Ein Timer aus der Zeit vor dieser Regel hat kein Feld: Er
                # läuft wie bisher weiter (ein Eierwecker von gestern abend).
                "sprechen": bool(roh.get("sprechen", True)),
                "ziele": roh.get("ziele") if isinstance(roh.get("ziele"), list) else None,
            }
            if ends_at <= jetzt:
                entry["text"] = f"{entry['text']} (verspätet - der Hub war kurz weg)"
            entry["task"] = asyncio.create_task(self._run(entry))
            self._timers[entry["id"]] = entry
        self._merken()

    def _merken(self) -> None:
        """Den Stand auf die Platte - ohne die Task-Objekte."""
        self.hub.data.set(STORE_KEY, self.list())

    async def stop(self) -> None:
        """Nur die Tasks beenden - die Einträge bleiben auf der Platte.

        `cancel` wäre hier falsch: Es räumt auch den gemerkten Stand weg,
        und genau der soll den Neustart überleben.
        """
        for entry in self._timers.values():
            entry["task"].cancel()
        self._timers.clear()

    async def _run(self, entry: dict[str, Any]) -> None:
        try:
            await asyncio.sleep(max(0.0, entry["ends_at"] - time.time()))
        except asyncio.CancelledError:
            return
        self._timers.pop(entry["id"], None)
        self._merken()
        await self._announce(entry)

    async def _announce(self, entry: dict[str, Any]) -> None:
        """Push an alle, Durchsage wo möglich - jeder Weg für sich.

        Ein Timer, der wegen fehlender Boxen auch die Push verschluckt,
        wäre ein kaputter Wecker. Die Durchsage gibt es nur, wenn der
        Starter durchsagen darf (`sprechen`); sonst bleibt es bei der Push.
        """
        try:
            tokens = self.hub.push.recipients(self.hub.users.users, "all", "timer")
            await self.hub.push.send(
                tokens,
                title="⏰ Küchen-Timer",
                body=entry["text"],
                data={"type": "timer", "ziel": "timer"},
                category="timer",
            )
        except Exception:
            log.exception("Timer-Push nicht zustellbar")
        if not entry.get("sprechen", True):
            return
        try:
            from . import say

            await say.speak(self.hub, entry["text"], speakers=entry.get("ziele") or None)
        except Exception as err:
            # Keine Boxen, kein Internet, keine bekannte Adresse - alles
            # kein Grund zur Aufregung, die Push kam ja.
            log.info("Timer ohne Durchsage: %s", err)
