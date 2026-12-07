"""Google Home: die Kontoverknüpfung (Punkt 767 der Werkbank).

Google verlangt für eine Smart-Home-Anbindung OAuth 2.0: Der Bewohner
stimmt einmal zu, Google bekommt einen Code, tauscht ihn gegen ein
Zugriffstoken (eine Stunde gültig) und ein Auffrischungstoken (bis zum
Trennen). Mit dem Zugriffstoken kommen dann SYNC, QUERY und EXECUTE.

Zugestimmt wird mit einem **Kopplungscode aus der App**, nicht mit
Benutzername und Passwort: Die Zustimmungsseite ist die einzige Seite
des Hubs, die offen im Internet steht, und ein Anmeldeformular dort wäre
eine Einladung zum Raten. Den Code erzeugt, wer in der App schon
angemeldet ist; er gilt zehn Minuten und genau einmal. Google handelt
danach mit den Rechten dieses Benutzers.

Geheimnisse kommen aus der Umgebung (``hub/secrets.env``), nie aus dem
Repository:

  GOOGLE_HOME_CLIENT_ID      frei gewählt, in Googles Konsole eingetragen
  GOOGLE_HOME_CLIENT_SECRET  ebenso - ``openssl rand -hex 32``
  GOOGLE_HOME_PROJECT_ID     die Projekt-Kennung aus Googles Konsole

Die Tokens liegen als Fingerabdruck in ``google-home-token.json`` neben
der Datendatei.
"""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from . import googlehome, tokenstore
from .config import SECRETS_FILE, brauchbar, read_secrets

if TYPE_CHECKING:
    from .hub import Hub

log = logging.getLogger(__name__)

CODE_GUELTIG = 600.0
ZUGRIFF_GUELTIG = 3600


@dataclass
class Einmalcode:
    benutzer: str
    bis: float
    # Nur beim Anmeldecode: Google muss beim Tausch dieselbe
    # Umleitungsadresse nennen wie bei der Zustimmung.
    umleitung: str = ""


class OAuthFehler(Exception):
    """Eine Absage am Token-Endpunkt, in den Worten von RFC 6749."""

    def __init__(self, fehler: str, status: int = 400) -> None:
        super().__init__(fehler)
        self.fehler = fehler
        self.status = status


class GoogleHomeDienst:
    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        # Beide Sorten Codes nur im Arbeitsspeicher: Sie leben zehn
        # Minuten, und ein Neustart darf sie ruhig entwerten.
        self._kopplung: dict[str, Einmalcode] = {}
        self._anmeldung: dict[str, Einmalcode] = {}

    # ── Einrichtung ─────────────────────────────────────────────────────

    def _umgebung(self, name: str) -> str:
        """Eine Angabe aus der Umgebung, sonst aus der secrets.env.

        Die secrets.env landet nicht von selbst in der Umgebung - der Hub
        liest sie nur, um ``${NAME}`` in der config.yaml zu ersetzen. Hier
        soll aber genau das genügen: drei Zeilen in dieser Datei, ohne
        einen Block in der config.yaml. Die Reihenfolge ist dieselbe wie
        dort: Was im Container gesetzt ist, gewinnt.
        """
        wert = brauchbar(os.environ.get(name))
        if wert is None and self.hub.config.source_path:
            datei = Path(self.hub.config.source_path).parent / SECRETS_FILE
            wert = brauchbar(read_secrets(datei).get(name))
        return (wert or "").strip()

    def client_id(self) -> str:
        return self._umgebung("GOOGLE_HOME_CLIENT_ID")

    def projekt(self) -> str:
        return self._umgebung("GOOGLE_HOME_PROJECT_ID")

    def eingerichtet(self) -> bool:
        return bool(
            self.client_id() and self._umgebung("GOOGLE_HOME_CLIENT_SECRET") and self.projekt()
        )

    def client_stimmt(self, client_id: str, secret: str | None = None) -> bool:
        if not self.eingerichtet() or not googlehome.gleich(client_id, self.client_id()):
            return False
        if secret is None:
            return True
        return googlehome.gleich(secret, self._umgebung("GOOGLE_HOME_CLIENT_SECRET"))

    # ── Die Ablage der Verknüpfungen ────────────────────────────────────

    def _datei(self) -> Any:
        return tokenstore.token_file(self.hub.config.data_file, None, "google-home")

    def _laden(self) -> list[dict[str, Any]]:
        daten = tokenstore.load(self._datei()) or {}
        eintraege = daten.get("verknuepfungen")
        return [e for e in eintraege if isinstance(e, dict)] if isinstance(eintraege, list) else []

    def _speichern(self, eintraege: list[dict[str, Any]]) -> None:
        tokenstore.save(self._datei(), {"verknuepfungen": eintraege})

    def verknuepfungen(self) -> list[dict[str, Any]]:
        """Wer verknüpft ist und seit wann - ohne die Fingerabdrücke."""
        return [
            {"benutzer": e.get("benutzer"), "seit": e.get("seit"), "zuletzt": e.get("zuletzt")}
            for e in self._laden()
        ]

    def trennen(self, benutzer: str | None = None) -> int:
        """Verknüpfungen lösen - eines Benutzers oder alle. Gibt die Zahl zurück."""
        eintraege = self._laden()
        bleiben = [e for e in eintraege if benutzer is not None and e.get("benutzer") != benutzer]
        self._speichern(bleiben)
        return len(eintraege) - len(bleiben)

    # ── Kopplungscode (App) → Anmeldecode (Google) ──────────────────────

    def _abgelaufene_weg(self, jetzt: float) -> None:
        for ablage in (self._kopplung, self._anmeldung):
            for code in [c for c, e in ablage.items() if e.bis <= jetzt]:
                del ablage[code]

    def kopplungscode(self, benutzer: str, jetzt: float | None = None) -> str:
        jetzt = time.time() if jetzt is None else jetzt
        self._abgelaufene_weg(jetzt)
        # Ein Benutzer, ein Code: Wer zweimal tippt, hat nicht zwei
        # gültige Codes herumliegen.
        for code in [c for c, e in self._kopplung.items() if e.benutzer == benutzer]:
            del self._kopplung[code]
        code = googlehome.neuer_kopplungscode()
        self._kopplung[code] = Einmalcode(benutzer, jetzt + CODE_GUELTIG)
        return code

    def zustimmen(self, kopplungscode: str, umleitung: str, jetzt: float | None = None) -> str | None:
        """Den Kopplungscode einlösen: gibt den Anmeldecode für Google zurück.

        None bei falschem oder abgelaufenem Code - der Aufrufer zählt das
        als Fehlversuch.
        """
        jetzt = time.time() if jetzt is None else jetzt
        self._abgelaufene_weg(jetzt)
        eintrag = self._kopplung.pop("".join(kopplungscode.split()), None)
        if eintrag is None:
            return None
        code = googlehome.neues_token()
        self._anmeldung[code] = Einmalcode(eintrag.benutzer, jetzt + CODE_GUELTIG, umleitung)
        return code

    # ── Token-Endpunkt ──────────────────────────────────────────────────

    def _ausstellen(self, eintrag: dict[str, Any], jetzt: float) -> dict[str, Any]:
        zugriff = googlehome.neues_token()
        eintrag["zugriff"] = googlehome.fingerabdruck(zugriff)
        eintrag["zugriff_bis"] = jetzt + ZUGRIFF_GUELTIG
        return {"token_type": "Bearer", "access_token": zugriff, "expires_in": ZUGRIFF_GUELTIG}

    def code_tauschen(self, code: str, umleitung: str, jetzt: float | None = None) -> dict[str, Any]:
        jetzt = time.time() if jetzt is None else jetzt
        self._abgelaufene_weg(jetzt)
        eintrag = self._anmeldung.pop(code, None)
        if eintrag is None or (umleitung and umleitung != eintrag.umleitung):
            raise OAuthFehler("invalid_grant")
        auffrischung = googlehome.neues_token()
        neu: dict[str, Any] = {
            "benutzer": eintrag.benutzer,
            "auffrischung": googlehome.fingerabdruck(auffrischung),
            "seit": jetzt,
        }
        antwort = self._ausstellen(neu, jetzt)
        # Eine Verknüpfung je Benutzer: Wer neu verknüpft, ersetzt die
        # alte - sonst sammelten sich Tokens, die niemand mehr kennt.
        self._speichern([e for e in self._laden() if e.get("benutzer") != eintrag.benutzer] + [neu])
        log.info("google_home ereignis=verknuepft benutzer=%s", eintrag.benutzer)
        return {**antwort, "refresh_token": auffrischung}

    def auffrischen(self, auffrischung: str, jetzt: float | None = None) -> dict[str, Any]:
        jetzt = time.time() if jetzt is None else jetzt
        abdruck = googlehome.fingerabdruck(auffrischung)
        eintraege = self._laden()
        for eintrag in eintraege:
            if googlehome.gleich(str(eintrag.get("auffrischung") or ""), abdruck):
                antwort = self._ausstellen(eintrag, jetzt)
                self._speichern(eintraege)
                return antwort
        raise OAuthFehler("invalid_grant")

    def benutzer_fuer(self, zugriff: str, jetzt: float | None = None) -> str | None:
        """Wem ein Zugriffstoken gehört - None, wenn es keines (mehr) ist."""
        if not zugriff:
            return None
        jetzt = time.time() if jetzt is None else jetzt
        abdruck = googlehome.fingerabdruck(zugriff)
        for eintrag in self._laden():
            if googlehome.gleich(str(eintrag.get("zugriff") or ""), abdruck):
                if float(eintrag.get("zugriff_bis") or 0) <= jetzt:
                    return None
                return str(eintrag.get("benutzer") or "") or None
        return None
