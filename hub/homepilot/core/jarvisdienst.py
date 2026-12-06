"""Jarvis: der Dienst, der das Sprachmodell fragt (Punkt 766 der Werkbank).

Was gilt, steht in ``jarvis.py``. Hier steht der Weg: Satz hinein, das
Modell ruft Werkzeuge auf, der Hub führt sie aus, das Modell antwortet.
Die Schleife läuft im Hub und nicht bei Anthropic, weil die Werkzeuge
das Haus selbst sind - Hue-Bridge, CCU und Cast-Boxen gibt es nur im
eigenen Netz.

Ausgeführt wird nicht hier: Die Route reicht eine Funktion herein, die
jeden Aufruf mit den Rechten dessen prüft, der spricht. Jarvis darf, was
der Sprecher in der App dürfte - nicht mehr.

Der Zugangsschlüssel liegt in ``jarvis-token.json`` neben der Datendatei
(aus der App eingetragen) und nie im Repository; ersatzweise gilt die
Umgebungsvariable ``ANTHROPIC_API_KEY``.
"""

from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import TYPE_CHECKING, Any

from . import jarvis, tokenstore
from .errors import HomePilotError

if TYPE_CHECKING:
    from .hub import Hub

log = logging.getLogger(__name__)

MODELL = "claude-opus-5-5"

# Mehr Runden braucht kein Satz. Die Grenze ist die Notbremse für den
# Fall, dass das Modell sich an einem Gerät festbeisst, das nicht will.
RUNDEN_HOECHST = 6

# Auf die Antwort wartet jemand, der im Zimmer steht. Nach einer halben
# Minute ist «hat nicht geklappt» die bessere Antwort als weiteres Warten.
WARTEZEIT = 30.0

Ausfuehren = Callable[[str, dict[str, Any]], Awaitable[Any]]


class JarvisDienst:
    def __init__(self, hub: Hub, client_factory: Callable[[str], Any] | None = None) -> None:
        self.hub = hub
        self.gespraeche = jarvis.Gespraeche()
        # Für die Tests: ein Ersatz, der antwortet, ohne ins Netz zu gehen.
        self._client_factory = client_factory
        self._client: Any = None
        self._client_schluessel: str | None = None

    # ── Einrichtung ─────────────────────────────────────────────────────

    def _datei(self) -> Any:
        return tokenstore.token_file(self.hub.config.data_file, None, "jarvis")

    def schluessel(self) -> str | None:
        return tokenstore.value(self._datei(), "api_key") or os.environ.get(
            "ANTHROPIC_API_KEY"
        ) or None

    def eingerichtet(self) -> bool:
        return bool(self.schluessel())

    def schluessel_setzen(self, wert: str) -> None:
        tokenstore.save(self._datei(), {"api_key": wert.strip()})
        self._client = None

    def schluessel_entfernen(self) -> None:
        try:
            self._datei().unlink()
        except OSError:
            pass
        self._client = None

    def gewohnheiten(self) -> str:
        eintraege = self.hub.data.get("jarvis_gewohnheiten")
        return str(eintraege[0].get("text") or "") if eintraege else ""

    def gewohnheiten_setzen(self, text: str) -> None:
        self.hub.data.set("jarvis_gewohnheiten", [{"text": text.strip()[:4000]}])

    def _kunde(self) -> Any:
        schluessel = self.schluessel()
        if not schluessel:
            raise HomePilotError(
                "Jarvis ist noch nicht eingerichtet - unter Einstellungen → Verbindungen "
                "fehlt der Zugangsschlüssel."
            )
        if self._client is None or self._client_schluessel != schluessel:
            if self._client_factory is not None:
                self._client = self._client_factory(schluessel)
            else:
                try:
                    import anthropic
                except ImportError as err:
                    raise HomePilotError(
                        "Jarvis ist im Abbild nicht installiert - es braucht das Extra 'jarvis'."
                    ) from err
                self._client = anthropic.AsyncAnthropic(
                    api_key=schluessel, timeout=WARTEZEIT, max_retries=1
                )
            self._client_schluessel = schluessel
        return self._client

    # ── Das Gespräch ────────────────────────────────────────────────────

    async def fragen(
        self,
        text: str,
        *,
        sprecher: str,
        raum: str | None,
        entities: list[dict[str, Any]],
        scenes: list[dict[str, Any]],
        ausfuehren: Ausfuehren,
        jetzt: datetime | None = None,
    ) -> dict[str, Any]:
        """Einen Satz beantworten. Wirft HomePilotError mit lesbarem Grund."""
        satz = (text or "").strip()
        if not satz:
            raise HomePilotError("Ich habe nichts gehört.")
        kunde = self._kunde()
        jetzt = jetzt or datetime.now().astimezone()
        ort = f"{sprecher}|{raum or ''}"
        fest, lage = jarvis.hausbild(entities, scenes)
        system = [
            # Die Marke steht hinter dem, was sich selten ändert: Grundsatz
            # und Geräteliste. Uhr und Zustand folgen danach und dürfen
            # sich bei jedem Satz ändern, ohne den Speicher zu entwerten.
            {
                "type": "text",
                "text": jarvis.GRUNDSATZ + "\n\n" + fest,
                "cache_control": {"type": "ephemeral"},
            },
            {
                "type": "text",
                "text": jarvis.lage_kopf(jetzt, sprecher, raum, self.gewohnheiten())
                + "\n\n"
                + lage,
            },
        ]
        nachrichten = self.gespraeche.holen(ort)
        nachrichten.append({"role": "user", "content": satz})
        taten: list[str] = []
        antwort = ""
        for _runde in range(RUNDEN_HOECHST):
            response = await self._senden(kunde, system, nachrichten)
            nachrichten.append({"role": "assistant", "content": response.content})
            if response.stop_reason == "refusal":
                # Das Gespräch nicht behalten: Ein abgelehnter Verlauf
                # würde beim nächsten Satz wieder abgelehnt.
                self.gespraeche.vergessen(ort)
                return {
                    "antwort": "Dabei kann ich dir nicht helfen.",
                    "taten": taten,
                    "offen": False,
                }
            aufrufe = [block for block in response.content if block.type == "tool_use"]
            if response.stop_reason != "tool_use" or not aufrufe:
                antwort = " ".join(
                    block.text for block in response.content if block.type == "text"
                ).strip()
                break
            # Alle Aufrufe einer Runde zugleich, alle Ergebnisse in einer
            # Nachricht: «Licht an und Storen zu» sind zwei Geräte, und
            # nacheinander wartete man doppelt.
            ergebnisse = await asyncio.gather(
                *(self._ein_werkzeug(block, ausfuehren, taten) for block in aufrufe)
            )
            nachrichten.append({"role": "user", "content": list(ergebnisse)})
        else:
            antwort = "Das war mir zu verwickelt - sag es bitte noch einmal einfacher."
        antwort = jarvis.sprechbar(antwort) or "Erledigt."
        offen = jarvis.erwartet_antwort(antwort)
        if offen:
            self.gespraeche.merken(ort, nachrichten)
        else:
            # Ohne offene Frage ist das Gespräch zu Ende. Sonst hinge am
            # nächsten Befehl eine Stunde später noch der von vorhin.
            self.gespraeche.vergessen(ort)
        return {"antwort": antwort, "taten": taten, "offen": offen}

    async def _senden(self, kunde: Any, system: list[dict[str, Any]], nachrichten: list[Any]) -> Any:
        try:
            import anthropic
        except ImportError:  # nur mit Ersatz-Kunde in den Tests denkbar
            anthropic = None  # type: ignore[assignment]
        try:
            return await kunde.beta.messages.create(
                model=MODELL,
                max_tokens=2000,
                system=system,
                tools=jarvis.WERKZEUGE,
                messages=nachrichten,
                # Ein Sprachbefehl ist keine Denkaufgabe - und jede
                # Sekunde Nachdenken ist eine Sekunde Stille im Zimmer.
                output_config={"effort": "low"},
                # Lehnt das Modell einen harmlosen Satz ab, versucht es
                # die Schnittstelle selbst mit dem Ersatzmodell.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except Exception as err:
            if anthropic is not None:
                if isinstance(err, anthropic.AuthenticationError):
                    raise HomePilotError(
                        "Der Zugangsschlüssel für Jarvis wird abgelehnt - unter "
                        "Einstellungen → Verbindungen neu eintragen."
                    ) from err
                if isinstance(err, anthropic.RateLimitError):
                    raise HomePilotError(
                        "Jarvis ist gerade überlastet - in einer Minute noch einmal."
                    ) from err
                if isinstance(err, anthropic.APIStatusError):
                    raise HomePilotError(
                        f"Das Sprachmodell hat abgelehnt ({err.status_code}): {err.message}"
                    ) from err
                if isinstance(err, anthropic.APIConnectionError):
                    raise HomePilotError(
                        "Jarvis erreicht das Sprachmodell nicht - er braucht Internet."
                    ) from err
            raise

    async def _ein_werkzeug(
        self, block: Any, ausfuehren: Ausfuehren, taten: list[str]
    ) -> dict[str, Any]:
        eingabe = block.input if isinstance(block.input, dict) else {}
        try:
            ergebnis = await ausfuehren(block.name, eingabe)
            taten.append(jarvis.tat_satz(block.name, eingabe, True))
            return {
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": jarvis.als_ergebnis(ergebnis),
            }
        except Exception as err:
            # Der Fehler geht ans Modell zurück, nicht an den Benutzer:
            # Es soll ehrlich sagen können, *was* nicht geklappt hat.
            log.info("Jarvis: %s scheiterte: %s", block.name, err)
            taten.append(jarvis.tat_satz(block.name, eingabe, False))
            return {
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": str(getattr(err, "detail", None) or err) or "Fehler",
                "is_error": True,
            }
