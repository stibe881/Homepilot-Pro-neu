"""Die Bildablage des Kamerablicks: ein Abruf je Kamera, egal wie viele zusehen (Punkt 786).

Der Controller einer Kamera (Protect) antwortet auf ein Standbild in etwa einer
Zehntelsekunde bis einer halben Sekunde und verträgt keinen Sturm. Zusehen
aber mehrere: Wandtablets, Telefone, ein zweites Fenster desselben Hauses -
und jedes fragt im Takt. Ohne Ablage wüchse die Last am Controller mit der
Zahl der Zuschauer; mit ihr bleibt es **ein Abruf je Kamera und 1,5 Sekunden**,
und alle, die gleichzeitig fragen, teilen sich ihn.

Drei Dinge, die man dem Code nicht ansieht:

* **Die Breite rastet auf feste Stufen** (320/640/960/1280). Wer ``?breite=517``
  schickt, bekommt 640 - sonst legte jede erfundene Zahl einen eigenen
  Eintrag an, und der Speicher des Hubs wüchse mit der Fantasie der Anfrage.
* **Ein neues Rohbild verwirft die verkleinerten Fassungen des alten.** Sie
  gehören zu einem Zeitpunkt; ein Bild von gestern darf nicht neben einem von
  jetzt weiterleben.
* **Pillow ist freiwillig** (``pyproject.toml``: Extra ``bild``, das das Abbild
  installiert). Fehlt es, geht das Original hinaus, ``verkleinern_moeglich()``
  sagt es und das Log warnt einmal je Lauf - ein Test hält die Wege fest. Ein
  Bild, das sich nicht lesen lässt, geht ebenfalls unverkleinert hinaus statt
  als Fehler: Die Kamera hat geantwortet, das ist mehr, als eine zweite
  Meldung wert wäre.

Die Uhr kommt von aussen (``uhr``), damit ein Test sie vorstellen kann.
"""

from __future__ import annotations

import asyncio
import io
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import partial
from typing import Any

log = logging.getLogger(__name__)

# So lange gilt ein Rohbild als «jetzt».
TTL_S = 1.5
# Die Breiten, die es gibt. Die kleinste reicht für eine Kachel der Wand, die
# grösste für das Blatt auf einem iPad.
STUFEN = (320, 640, 960, 1280)
STANDARD_BREITE = 640
# Ein Rohbild von mehr als dieser Grösse stammt nicht von einer Kamera.
MAX_ROH_BYTES = 12 * 1024 * 1024
# So viele Kameras hält die Ablage gleichzeitig; ein Haus hat Dutzende, nicht
# Tausende - und eine Kennung, die jemand erfindet, kommt hier nicht herein
# (die Route prüft zuerst, ob es die Kamera gibt).
MAX_KAMERAS = 48
# Ein Rohbild, das so lange nicht abgerufen wurde, wandert hinaus: Niemand
# sieht diese Kamera mehr zu, und ein Standbild von vor einer Stunde gehört
# nirgends hin.
VERFALL_S = 60.0
# Qualität der verkleinerten Fassung - ein Standbild, kein Archivbild.
JPEG_QUALITAET = 70


def stufe(breite: int | None) -> int:
    """Die Breite, die tatsächlich ausgeliefert wird (rein, testbar).

    Die kleinste Stufe, die mindestens so breit ist wie gewünscht; wer mehr
    will als die grösste, bekommt die grösste. Ohne Wunsch und bei Unsinn
    (null, negativ) gilt ``STANDARD_BREITE``."""
    if breite is None or breite <= 0:
        return STANDARD_BREITE
    for s in STUFEN:
        if breite <= s:
            return s
    return STUFEN[-1]


def breite_lesen(roh: str | None) -> int | None:
    """Die Breite aus der Adresse als Zahl oder ``None`` (rein, testbar).

    Nur Ziffern: ``"640"`` gilt, ``"6e2"``, ``" 640"``, ``"-5"`` und ``"640.5"``
    nicht - die Antwort darauf ist ``STANDARD_BREITE``, kein Fehler."""
    if roh is None or not roh.isascii() or not roh.isdigit() or len(roh) > 5:
        return None
    return int(roh)


def medientyp(daten: bytes) -> str | None:
    """JPEG oder PNG - alles andere ist kein Standbild (rein, testbar)."""
    if daten.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if daten.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    return None


def _pillow() -> Any:
    """Das Modul ``PIL.Image`` oder ``None`` (Pillow ist nur im Abbild des Hubs sicher da).

    Erst beim Gebrauch geholt statt beim Laden des Moduls: Ein Hub ohne
    Pillow startet trotzdem, und ein Test kann es wegnehmen."""
    try:
        from PIL import Image
    except ImportError:
        return None
    return Image


_ohne_pillow_gemeldet = False


def _ohne_pillow_melden() -> None:
    """Einmal je Lauf ins Log sagen, dass Originale hinausgehen (Pillow fehlt).

    Sonst fiele es nie auf: Die Bilder kommen an, nur zehnmal so gross. Einmal
    genügt - es steht nach jedem Start wieder da, aber nicht bei jedem Bild."""
    global _ohne_pillow_gemeldet  # noqa: PLW0603 - ein Merker je Prozess
    if not _ohne_pillow_gemeldet:
        _ohne_pillow_gemeldet = True
        log.warning(
            "haus3d ereignis=bild_ohne_pillow folge=originale_gehen_hinaus "
            "hilfe=pip_install_Pillow (Extra «bild» in pyproject.toml)"
        )


def verkleinern_moeglich() -> bool:
    """Gibt es Pillow in dieser Umgebung? Ohne geht das Original hinaus."""
    return _pillow() is not None


def _verkleinert(roh: bytes, breite: int) -> tuple[bytes, str]:
    """Das Bild auf höchstens ``breite`` Pixel Breite, als JPEG (blockierend).

    Läuft in einem Faden (``asyncio.to_thread``): Ein 1920er Bild zu öffnen
    und zu verkleinern kostet 10 bis 40 Millisekunden, und die gehören nicht
    in die Schleife des Hubs. Nie vergrössern: Ein schmales Bild bleibt, wie es
    ist. Gibt ``(daten, medientyp)`` zurück."""
    typ = medientyp(roh)
    if typ is None:
        raise ValueError("kein Standbild")
    pillow = _pillow()
    if pillow is None:
        _ohne_pillow_melden()
        return roh, typ
    try:
        bild = pillow.open(io.BytesIO(roh))
        if bild.width <= breite:
            return roh, typ
        hoehe = max(1, round(bild.height * breite / bild.width))
        if bild.format == "JPEG":
            # Der JPEG-Decoder verkleinert beim Lesen um ganze Zweierpotenzen
            # und spart den grössten Teil der Arbeit.
            bild.draft("RGB", (breite, hoehe))
        bild.thumbnail((breite, hoehe))
        aus = io.BytesIO()
        bild.convert("RGB").save(aus, "JPEG", quality=JPEG_QUALITAET)
        return aus.getvalue(), "image/jpeg"
    except Exception as fehler:  # noqa: BLE001 - jedes unlesbare Bild geht unverkleinert hinaus
        log.warning("haus3d ereignis=bild_nicht_verkleinert grund=%s", type(fehler).__name__)
        return roh, typ


@dataclass(frozen=True)
class Roh:
    zeit: float
    daten: bytes


class Bildablage:
    """Je Kamera ein Rohbild und höchstens vier verkleinerte Fassungen davon.

    ``holen`` ruft ``abruf`` nur auf, wenn kein Bild jünger als ``ttl`` da ist
    und niemand gerade eines holt; wer währenddessen fragt, wartet auf
    denselben Abruf. Ein Fehler wird **nicht** aufgehoben: Der nächste
    Zuschauer versucht es selbst.
    """

    def __init__(
        self,
        uhr: Callable[[], float] = time.monotonic,
        ttl: float = TTL_S,
        max_kameras: int = MAX_KAMERAS,
    ) -> None:
        self._uhr = uhr
        self._ttl = ttl
        self._max = max_kameras
        self._roh: dict[str, Roh] = {}
        self._klein: dict[tuple[str, int], tuple[float, bytes, str]] = {}
        self._unterwegs: dict[str, asyncio.Task[bytes | None]] = {}
        self._klein_unterwegs: dict[tuple[str, int], asyncio.Task[tuple[bytes, str]]] = {}

    # ── Rohbild ─────────────────────────────────────────────────────────

    def _aufraeumen(self) -> None:
        """Alte Rohbilder hinaus, die Zahl der Kameras begrenzen."""
        jetzt = self._uhr()
        for hub_id in [k for k, r in self._roh.items() if jetzt - r.zeit > VERFALL_S]:
            self.vergessen(hub_id)
        while len(self._roh) > self._max:
            aeltester = min(self._roh, key=lambda k: self._roh[k].zeit)
            self.vergessen(aeltester)

    def vergessen(self, hub_id: str) -> None:
        """Alles zu dieser Kamera wegwerfen.

        Die Route ruft es, sobald eine Kamera im Privatmodus ist oder sich
        nicht mehr meldet: Ihr letztes Bild bliebe sonst höchstens eineinhalb
        Sekunden, aber **jedes** Mal wieder für den, der es noch nicht hat."""
        self._roh.pop(hub_id, None)
        for schluessel in [k for k in self._klein if k[0] == hub_id]:
            del self._klein[schluessel]

    def _frisch(self, hub_id: str) -> Roh | None:
        roh = self._roh.get(hub_id)
        if roh is not None and 0.0 <= self._uhr() - roh.zeit < self._ttl:
            return roh
        return None

    async def _abrufen(
        self, hub_id: str, abruf: Callable[[], Awaitable[bytes | None]]
    ) -> bytes | None:
        daten = await abruf()
        if not daten or len(daten) > MAX_ROH_BYTES or medientyp(daten) is None:
            return None
        # Ein neues Rohbild macht die verkleinerten Fassungen des alten ungültig.
        for schluessel in [k for k in self._klein if k[0] == hub_id]:
            del self._klein[schluessel]
        self._roh[hub_id] = Roh(self._uhr(), daten)
        self._aufraeumen()
        return daten

    async def holen(
        self, hub_id: str, abruf: Callable[[], Awaitable[bytes | None]]
    ) -> Roh | None:
        """Das aktuelle Rohbild der Kamera oder ``None``, wenn sie keines liefert.

        Ein Fehler von ``abruf`` kommt bei **allen** an, die auf denselben
        Abruf warten - und wird nicht gemerkt."""
        frisch = self._frisch(hub_id)
        if frisch is not None:
            return frisch
        lauf = self._unterwegs.get(hub_id)
        if lauf is None:
            # Als eigene Aufgabe, nicht als Teil dessen, der zuerst fragte:
            # Bricht der seine Anfrage ab, sollen die anderen weiter warten
            # dürfen.
            lauf = asyncio.ensure_future(self._abrufen(hub_id, abruf))
            self._unterwegs[hub_id] = lauf
            lauf.add_done_callback(partial(self._fertig, hub_id))
        daten = await asyncio.shield(lauf)
        if daten is None:
            return None
        roh = self._roh.get(hub_id)
        return roh if roh is not None and roh.daten is daten else Roh(self._uhr(), daten)

    def _fertig(self, hub_id: str, aufgabe: asyncio.Task[bytes | None]) -> None:
        if self._unterwegs.get(hub_id) is aufgabe:
            del self._unterwegs[hub_id]
        # Die Ausnahme gehört denen, die warten; ohne diesen Blick meldete
        # asyncio sie bei einer Aufgabe, auf die keiner mehr wartet.
        if not aufgabe.cancelled():
            aufgabe.exception()

    # ── Verkleinerte Fassung ────────────────────────────────────────────

    async def klein(self, hub_id: str, breite: int | None, roh: Roh) -> tuple[bytes, str]:
        """Das Bild in der gewünschten Stufe: ``(daten, medientyp)``.

        Aufgehoben wird je Kamera und Stufe nur eine Fassung, und nur solange
        sie zum Rohbild gehört, aus dem sie entstand."""
        s = stufe(breite)
        schluessel = (hub_id, s)
        vorhanden = self._klein.get(schluessel)
        if vorhanden is not None and vorhanden[0] == roh.zeit:
            return vorhanden[1], vorhanden[2]
        lauf = self._klein_unterwegs.get(schluessel)
        if lauf is None:
            lauf = asyncio.ensure_future(asyncio.to_thread(_verkleinert, roh.daten, s))
            self._klein_unterwegs[schluessel] = lauf
            lauf.add_done_callback(partial(self._klein_fertig, schluessel))
        daten, typ = await asyncio.shield(lauf)
        # Nur aufheben, was noch zum jetzigen Rohbild gehört: Kam währenddessen
        # ein neues, wäre diese Fassung schon beim Ablegen veraltet.
        aktuell = self._roh.get(hub_id)
        if aktuell is not None and aktuell.zeit == roh.zeit:
            self._klein[schluessel] = (roh.zeit, daten, typ)
        return daten, typ

    def _klein_fertig(
        self, schluessel: tuple[str, int], aufgabe: asyncio.Task[tuple[bytes, str]]
    ) -> None:
        if self._klein_unterwegs.get(schluessel) is aufgabe:
            del self._klein_unterwegs[schluessel]
        if not aufgabe.cancelled():
            aufgabe.exception()

    # ── Für Prüfungen ───────────────────────────────────────────────────

    def umfang(self) -> dict[str, int]:
        """Wie viel die Ablage hält - für den Test «wächst nicht»."""
        return {"roh": len(self._roh), "klein": len(self._klein)}
