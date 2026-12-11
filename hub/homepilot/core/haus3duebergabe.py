"""3D-Haus: der Einmal-Code für die Übergabe des Zugangs (Punkt 782).

Die App öffnet das 3D-Haus im Browser, wo sie es nicht einrahmen kann
(iPhone, iPad, Web-Fassung auf fremder Herkunft), und muss der Seite
sagen, wer da kommt. Ins Fragment der Adresse kommt dafür **nie** das
Token. Gemessen (Chromium): Der Browser schreibt die Adresse samt
Fragment beim Laden in seinen Verlauf; ``history.replaceState`` säubert
nur die Adresszeile und legt daneben einen zweiten Eintrag an - der erste
bleibt, und die Adresszeile schlägt ihn vor. Ein Token darin wäre ein
fertiger Anmelde-Link für die ganze Schnittstelle, der das Schliessen des
Reiters und beim festen Token sogar das Abmelden überlebt.

Also reist im Fragment ein Einmal-Code, und die Brücke tauscht ihn beim
Hub gegen das Token. Hier steht, was für den Code gilt - ohne Netz, ohne
Platte, ohne eigene Uhr (die kommt von aussen):

- **Einmal.** Wer einen Code einlöst, nimmt ihn heraus - auch einen
  abgelaufenen. Der Verlaufseintrag ist danach wertlos: Ein zweites
  Einlösen bekommt dieselbe Absage wie ein erfundener Code.
- **Kurz.** Zwei Minuten reichen von der App bis zum geladenen Reiter.
- **Nur im Arbeitsspeicher.** Ein Neustart des Hubs vergisst alle offenen
  Codes, und das ist gewollt: Wer gerade öffnen wollte, tippt noch einmal.
  Der Code selbst wird nicht aufbewahrt, nur sein Fingerabdruck - das
  Token dahinter muss der Hub freilich halten, bis es eingelöst ist, und
  tut es genau so lange.
- **Begrenzt.** Der Speicher wächst nicht mit den Anfragen: Es gibt eine
  Obergrenze insgesamt und eine je Token, und die ältesten fliegen zuerst.
  Ein Bewohner, der in einer Schleife Codes holt, verdrängt so nicht die
  der anderen.
- **Ein Faden zur Zeit.** Zwei gleichzeitige Einlösungen desselben Codes
  gewinnt genau eine (``Lock``) - auch dann, wenn die Routen einmal nicht
  mehr alle im selben Ereignisfaden liefen.

Wer das Token zu einem Code **ist**, entscheidet die Route
(``api/routes/haus3d.py``); hier wird es nur mitgeführt.
"""

from __future__ import annotations

import hashlib
import secrets
import threading
from collections.abc import Callable
from typing import NamedTuple

#: So lange gilt ein Code (Sekunden). Die App holt ihn, bevor jemand
#: tippt, und erneuert ihn vor dem Ablauf (``hausCodeErneuernNach`` in
#: ``app/src/lib/haus3d.ts``).
GILT = 120.0
#: So viele Codes stehen höchstens gleichzeitig offen - im ganzen Haus.
HOECHSTENS = 64
#: Und so viele je Token (je Anmeldung).
JE_TOKEN = 8
#: Länger ist kein Code von hier (``token_urlsafe(32)`` hat 43 Zeichen):
#: Was darüber liegt, wird gar nicht erst gerechnet.
MAX_LAENGE = 128

#: Warum ein Code nicht galt - nur fürs Log, nie für die Antwort.
GRUND_ABGELAUFEN = "abgelaufen"
GRUND_UNBEKANNT = "unbekannt"


class Einloesung(NamedTuple):
    """Was beim Einlösen herauskam: das Token - oder, warum keines."""

    token: str | None
    grund: str = ""


class _Eintrag(NamedTuple):
    token: str
    bis: float


def fingerabdruck(code: str) -> str:
    """Der Schlüssel, unter dem ein Code im Speicher steht (rein, testbar).

    Der volle SHA-256 und nicht die gekürzte Form der Bremse
    (``throttle.fingerabdruck``): Dies ist ein Schlüssel für einen Zugang,
    kein Kennzeichen für eine Statistik.
    """
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def neuer_code() -> str:
    """Ein frischer Code: 256 Bit, URL-tauglich (43 Zeichen)."""
    return secrets.token_urlsafe(32)


class Uebergaben:
    """Die offenen Einmal-Codes (rein, testbar - die Uhr kommt von aussen).

    ``jetzt`` ist eine monotone Zeit in Sekunden (``time.monotonic()``):
    Eine Uhr, die zurückgestellt wird, soll einen Code weder verlängern
    noch verkürzen.
    """

    def __init__(
        self,
        gilt: float = GILT,
        hoechstens: int = HOECHSTENS,
        je_token: int = JE_TOKEN,
        code_quelle: Callable[[], str] = neuer_code,
    ) -> None:
        self.gilt = gilt
        self.hoechstens = max(1, hoechstens)
        self.je_token = max(1, je_token)
        self._code_quelle = code_quelle
        # Fingerabdruck des Codes → (Token, Ablauf). Ein dict behält die
        # Reihenfolge des Einfügens; weil jeder Code gleich lange gilt, ist
        # das auch die Reihenfolge des Ablaufs, und ``_aufraeumen`` rechnet
        # trotzdem nicht darauf.
        self._offen: dict[str, _Eintrag] = {}
        self._sperre = threading.Lock()

    def ausstellen(self, token: str, jetzt: float) -> tuple[str, float]:
        """Einen Code für dieses Token ausstellen: ``(code, gilt_sekunden)``.

        Ist die Obergrenze erreicht, verdrängt der neue den ältesten - der
        eben Ausgestellte gilt immer.
        """
        with self._sperre:
            self._aufraeumen(jetzt)
            code = self._code_quelle()
            self._offen[fingerabdruck(code)] = _Eintrag(token, jetzt + self.gilt)
            # Je Token zuerst: Wer viele holt, verdrängt seine eigenen.
            eigene = [schluessel for schluessel, e in self._offen.items() if e.token == token]
            for schluessel in eigene[: -self.je_token]:
                del self._offen[schluessel]
            while len(self._offen) > self.hoechstens:
                del self._offen[next(iter(self._offen))]
            return code, self.gilt

    def einloesen(self, code: object, jetzt: float) -> Einloesung:
        """Den Code einlösen - **genau einmal**.

        Der Eintrag ist nach dem Aufruf weg, ob er galt oder nicht: Ein
        abgelaufener Code bleibt nicht liegen, und ein zweiter Versuch mit
        demselben ist ein Fehlschlag wie jeder andere. Was kein Text ist
        oder nicht nach einem Code aussieht, wird nicht gerechnet.
        """
        if not isinstance(code, str) or not code or len(code) > MAX_LAENGE:
            return Einloesung(None, GRUND_UNBEKANNT)
        with self._sperre:
            eintrag = self._offen.pop(fingerabdruck(code), None)
            self._aufraeumen(jetzt)
        if eintrag is None:
            return Einloesung(None, GRUND_UNBEKANNT)
        if jetzt >= eintrag.bis:
            return Einloesung(None, GRUND_ABGELAUFEN)
        return Einloesung(eintrag.token)

    def _aufraeumen(self, jetzt: float) -> None:
        """Abgelaufene Codes wegwerfen - nur unter der Sperre rufen."""
        for schluessel in [k for k, e in self._offen.items() if jetzt >= e.bis]:
            del self._offen[schluessel]

    def __len__(self) -> int:
        with self._sperre:
            return len(self._offen)
