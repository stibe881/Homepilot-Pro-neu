"""Der Wächter für Nachrichten, die aufs Heimkommen warten (Punkt 796).

Die Regeln stehen in ``core/zuhausemeldung.py`` (rein, getestet). Hier ist,
was nicht rein sein kann: die Ablage, die Uhr und der Versand.

Zwei Wege führen hierher:

- ``merken`` - der Ablauf-Motor hat eine Nachricht mit ``home_only``
  ausgelöst, und jemand ist ausdrücklich weg.
- ``tick`` - alle paar Sekunden nachsehen, ob einer von ihnen
  inzwischen heimgekommen ist, und die Meldung dann zustellen, wenn sie
  noch gilt.

Die Ablage steht in ``hub.data`` und übersteht damit einen Neustart: Wer
um halb fünf heimkommt, nachdem der Hub um vier aktualisiert wurde, soll
die Nachricht von halb vier trotzdem bekommen.

Wie bei der Konsolenzeit ist ein Takt statt eines Ereignisses der
einfachere Weg: Der Wächter muss nichts über Zonen und ihre Wechsel
wissen, nur fragen, wer jetzt wo steht - und bei leerer Ablage kostet ein
Durchgang nichts.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import TYPE_CHECKING, Any

from . import push as push_service
from . import zuhausemeldung

if TYPE_CHECKING:
    from .hub import Hub

log = logging.getLogger(__name__)

#: Wie oft nachgesehen wird. Zwanzig Sekunden: Wer die Haustüre aufschliesst,
#: hat die Nachricht, bevor er die Schuhe ausgezogen hat.
TAKT = 20.0


class Zuhausewache:
    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        self._task: asyncio.Task[None] | None = None

    # ── Vormerken ───────────────────────────────────────────────────

    def merken(
        self,
        *,
        automation_id: str,
        nutzer: list[str],
        title: str,
        body: str,
        data: dict[str, Any],
        category: str,
        ausloeser: str | None,
        jetzt: float | None = None,
    ) -> None:
        """Die Nachricht für alle in ``nutzer`` vormerken.

        Ohne Bild: Es wäre ein Standbild von jetzt, das erst Stunden
        später auf dem Telefon landet - ein Bild vom Flur um vier, wenn
        man um acht heimkommt, sagt nichts mehr.
        """
        jetzt = time.time() if jetzt is None else jetzt
        stand = zuhausemeldung.stand_von(
            self.hub.registry.get(ausloeser) if ausloeser else None
        )
        rows = self.hub.data.get(zuhausemeldung.STORE_KEY)
        for name in nutzer:
            rows = zuhausemeldung.vormerken(
                rows,
                {
                    "user": name,
                    "automation": automation_id,
                    "ausloeser": ausloeser,
                    "stand": stand,
                    "title": title,
                    "body": body,
                    "data": data,
                    "category": category,
                },
                jetzt,
            )
            log.info(
                "Nachricht aus Ablauf %s für %s vorgemerkt - geht raus, sobald "
                "die Person zuhause ist und es noch gilt",
                automation_id,
                name,
            )
        self.hub.data.set(zuhausemeldung.STORE_KEY, rows)

    # ── Zustellen ───────────────────────────────────────────────────

    def _aktuell(self, row: dict[str, Any], jetzt: float) -> bool:
        ablauf = self.hub.automations.get(str(row.get("automation") or ""))
        ausloeser = row.get("ausloeser")
        entity = self.hub.registry.get(str(ausloeser)) if ausloeser else None
        # Ein Auslöser, den es nicht mehr gibt, ist «anders als damals».
        stand_jetzt = zuhausemeldung.stand_von(entity)
        return zuhausemeldung.noch_aktuell(
            row,
            jetzt,
            ablauf_aktiv=ablauf is not None and getattr(ablauf, "enabled", True),
            stand_jetzt=stand_jetzt,
        )

    async def tick(self, jetzt: float | None = None) -> int:
        """Ein Durchgang. Gibt zurück, wie viele Nachrichten rausgingen."""
        rows = self.hub.data.get(zuhausemeldung.STORE_KEY)
        if not rows:
            return 0
        jetzt = time.time() if jetzt is None else jetzt
        zustaende = self.hub.push.zustaende() if self.hub.push.zustaende else None
        senden, behalten = zuhausemeldung.abfertigen(
            rows, zustaende, jetzt, lambda row: self._aktuell(row, jetzt)
        )
        if behalten != rows:
            # Zuerst aus der Ablage nehmen, dann senden: Geht der Versand
            # schief, fehlt eine Nachricht - lieber das, als dass sie bei
            # jedem Takt erneut aufs Telefon kommt.
            self.hub.data.set(zuhausemeldung.STORE_KEY, behalten)
        gesendet = 0
        for row in senden:
            try:
                tokens = self.hub.push.recipients(
                    self.hub.users.users,
                    str(row.get("user") or ""),
                    str(row.get("category") or "") or None,
                )
                if not tokens:
                    continue
                await self.hub.push.send(
                    tokens,
                    title=str(row.get("title") or ""),
                    body=str(row.get("body") or ""),
                    data=row.get("data") or {},
                    category=str(row.get("category") or "")
                    or push_service.automation_key(str(row.get("automation") or "")),
                )
                gesendet += 1
                log.info(
                    "Vorgemerkte Nachricht aus Ablauf %s an %s zugestellt - "
                    "die Person ist zuhause",
                    row.get("automation"),
                    row.get("user"),
                )
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("Vorgemerkte Nachricht an %s nicht zugestellt", row.get("user"))
        return gesendet

    # ── Takt ────────────────────────────────────────────────────────

    def start(self) -> None:
        self._task = asyncio.create_task(self._lauf())

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _lauf(self) -> None:
        while True:
            await asyncio.sleep(TAKT)
            try:
                await self.tick()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("Vorgemerkte Nachrichten: Durchgang fehlgeschlagen")
