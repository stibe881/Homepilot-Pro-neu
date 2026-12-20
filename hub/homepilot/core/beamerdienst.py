"""Beamer-Ambiente: der Dienst, der den Zustand hält und den Beamer führt.

Die Regeln stehen in ``core/beamer.py`` (rein, getestet), der Draht zum
Gerät in ``integrations/xgimi_adb.py``. Hier ist, was dazwischen liegt:

- **Der Zustand** - welche Szene läuft, mit welchen Reglern. Jede Änderung
  geht als ``beamer_changed`` über den Ereignisbus; die Anzeige auf dem
  Beamer hängt an ihrem eigenen WebSocket und zeichnet sofort um.
- **Das Hochfahren** - wecken, Anzeige öffnen, Bildprofil der Szene
  setzen. Läuft im Hintergrund, damit ein Beamer, der zwanzig Sekunden
  zum Aufwachen braucht, die App nicht so lange warten lässt.
- **Der Rückweg auf «Film»** - und der ist der wichtigste Teil. Eine
  Szene dreht am Bild (dunkler für die Nacht, wärmer fürs Feuer); wer
  danach einen Film schaut, soll davon nichts merken. Drei Wege führen
  zurück, und alle enden in derselben Funktion:

  1. der Knopf «Film-Modus» in der App,
  2. der Sleep-Timer,
  3. der **Wachhund**: Verlässt jemand die Anzeige mit der Fernbedienung
     (Startbildschirm, Netflix, Plex), merkt er das an ``dumpsys window``
     und stellt zurück, ohne dass jemand daran denken muss.

  Erreicht der Hub den Beamer in dem Moment nicht (ausgeschaltet, WLAN
  weg), bleibt der Rückweg **offen** und wird nachgeholt, sobald der
  Beamer wieder antwortet - auch über einen Neustart des Hubs hinweg.
  Sonst liefe der nächste Film mit den Werten vom Aquarium.
"""

from __future__ import annotations

import asyncio
import logging
import re
import secrets
import threading
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

import aiohttp

from ..integrations import xgimi_adb, youtube
from . import beamer, say, tokenstore
from .errors import HomePilotError

if TYPE_CHECKING:
    from .hub import Hub

log = logging.getLogger(__name__)

#: Wie lange «Beamer aus» über ADB höchstens wartet (Sekunden).
STANDBY_FRIST = 10.0

#: Wie oft der Dienst nachsieht (Sleep-Timer, Wachhund).
TAKT = 2.0
#: Wie oft der Wachhund den Vordergrund prüft (Sekunden).
WACH_ABSTAND = 5.0
#: Wie lange nach dem Start der Wachhund schweigt: Der Browser braucht
#: einen Moment, bis er vorn ist - vorher sähe der Startbildschirm aus wie
#: «jemand hat die Anzeige verlassen».
WACH_SCHONFRIST = 25.0
#: Wie viele Prüfungen in Folge eine fremde App zeigen müssen. Zwei, weil
#: ein Systemdialog (Lautstärke, «Update verfügbar») kurz den Fokus nimmt.
WACH_FREMD = 2
#: Nach so vielen vergeblichen Prüfungen in Folge gilt der Beamer als aus.
WACH_STUMM = 6
#: Wie lange das Hochfahren auf einen schlafenden Beamer wartet.
WECK_FRIST = 300.0
#: So oft geht das Wecksignal während des Wartens noch einmal hinaus.
WECK_NOCHMAL = 20.0
#: So lange darf das Anklopfen am Port des Beamers dauern.
NETZ_FRIST = 2.0
#: So lange nach dem Start des Hubs weckt kein Gerät den Beamer: Dann
#: melden sich alle neu, auch die, die längst laufen.
WECK_SCHONFRIST = 90.0
#: Wie oft ein offener Rückweg auf «Film» neu versucht wird (Sekunden).
RESET_ABSTAND = 15.0

MAX_BILD = 20 * 1024 * 1024
MAX_VIDEO = 400 * 1024 * 1024
MEDIEN_TYPEN = {
    "image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp",
    "video/mp4": ".mp4", "video/webm": ".webm", "video/quicktime": ".mov",
}
_DATEINAME = re.compile(r"[a-z0-9][a-z0-9_\-]{0,60}\.(?:jpg|png|webp|mp4|webm|mov)")

KanalFabrik = Callable[[str, int, Path], xgimi_adb.AdbKanal]
#: Meldet beim Laden einer Aufnahme: so viele Bytes von so vielen.
Fortschritt = Callable[[int, int], None]
LADE_STUECK = 256 * 1024
#: Wie ein Browser fragen: Mit einem eigenen Namen («HomePilot») weisen
#: die Ablagen freier Videos den Hub ab, obwohl dieselbe Adresse im Browser
#: sofort lädt - sie halten alles Unbekannte für einen Abgrasroboter.
LADE_KOPF = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0 Safari/537.36"
    ),
    "Accept": "video/*,image/*;q=0.9,*/*;q=0.5",
}


def lade_ruhe() -> dict[str, Any]:
    # `phase`: was gerade geschieht, wenn es keine Bytes zu zählen gibt -
    # beim Zuschneiden eines YouTube-Videos meldet ffmpeg keinen Fortschritt,
    # und «Verbinde …» wäre nach drei Minuten gelogen.
    return {
        "laeuft": False, "adresse": "", "bytes": 0, "gesamt": 0, "fehler": "", "datei": "", "phase": "",
    }


async def _wecker_rufen(adresse: str) -> None:
    """Den Bluetooth-Wecker anstossen: ein POST an seine Adresse.

    Gedacht für einen ESP32 mit ESPHome neben dem Beamer - dessen
    Web-Schnittstelle drückt einen Knopf mit ``POST /button/<name>/press``,
    und der Knopf sendet das Signal der Fernbedienung (docs/beamer.md).
    Kurz befristet: Schweigt der Wecker, soll das Warten auf den Beamer
    nicht daran hängen.
    """
    frist = aiohttp.ClientTimeout(total=5)
    async with aiohttp.ClientSession(timeout=frist) as sitzung:
        async with sitzung.post(adresse) as antwort:
            if antwort.status >= 400:
                raise HomePilotError(f"Antwort {antwort.status}")


class Beamerdienst:
    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        self._zustand: dict[str, Any] = beamer.ruhezustand()
        self._version = 0
        #: Was am Gerät gerade geschieht - für die Zeile unter dem Startknopf.
        self._geraet: dict[str, str] = {"lage": "ruhe", "text": ""}
        self._kanal: xgimi_adb.AdbKanal | None = None
        self._kanal_fabrik: KanalFabrik = xgimi_adb.AdbKanal
        self._wecken: Callable[[str], bool] = xgimi_adb.wecken
        #: Den Bluetooth-Wecker anstossen (eine Adresse im Hausnetz).
        self._wecker_rufen: Callable[[str], Awaitable[None]] = _wecker_rufen
        self._hochfahren_task: asyncio.Task[None] | None = None
        self._task: asyncio.Task[None] | None = None
        #: Ein Gerät ging an, der Beamer wird geweckt (`_aufwecken`).
        self._weck_task: asyncio.Task[None] | None = None
        self._abmelden: Callable[[], None] | None = None
        #: Seit wann der Dienst läuft - für die Schonfrist nach dem Start.
        self._gestartet = 0.0
        #: Was zuletzt geschah, als ein Gerät anging: {"zeit", "text"}.
        self._weck_zuletzt: dict[str, Any] | None = None
        #: Der Rückweg auf «Film» steht noch aus (Beamer war nicht erreichbar).
        self._reset_offen = False
        #: Wie die Lampen standen, bevor eine Szene sie färbte.
        self._licht_vorher: dict[str, dict[str, Any]] = {}
        #: Welche Lampe sich beim letzten Färben nicht fügte, und warum.
        self._licht_probleme: list[str] = []
        self._anzeige_offen = False
        #: Wie viele Anzeigen gerade am WebSocket hängen.
        self.anzeigen = 0
        self._fremd = 0
        self._stumm = 0
        self._wach_zuletzt = 0.0
        self._reset_zuletzt = 0.0
        #: Der gemerkte Stand der Beamer-Einstellungen (Prüfwerkzeug).
        self._gemerkt: dict[str, str] = {}
        #: Kurze Pausen beim Wecken - im Test null.
        self._pause = 2.0
        #: Die Wartezeit vor den Befehlen nach dem Wecken - im Test null.
        self._nach_wecken_pause = beamer.NACH_WECKEN_PAUSE
        #: Warum die Anzeige ihr Video nicht abspielen kann - oder leer.
        self._anzeige_fehler = ""
        #: Was die Anzeige zuletzt über ihre Leistung meldete - oder None.
        self._anzeige_stand: dict[str, Any] | None = None
        #: Die Aufnahme, die gerade von einer Adresse geladen wird.
        self._laden: dict[str, Any] = lade_ruhe()
        self._lade_task: asyncio.Task[None] | None = None
        #: Im Test eine Attrappe statt des Netzes.
        self._holen: Callable[[str, Path, Fortschritt], Any] = self._http_holen
        #: Dasselbe für YouTube: (Adresse, Ordner, Minuten, Fortschritt, Abbruch) → Dateiname.
        self._youtube_holen: Callable[..., str] = youtube.holen

    # ── Speicher ───────────────────────────────────────────────────────

    def restore(self) -> None:
        zeilen = self.hub.data.get(beamer.STORE_ZUSTAND)
        roh = zeilen[0] if zeilen and isinstance(zeilen[0], dict) else {}
        self._reset_offen = bool(roh.get("reset_offen"))
        vorher = roh.get("licht_vorher")
        self._licht_vorher = vorher if isinstance(vorher, dict) else {}
        gemerkt = roh.get("zustand")
        if isinstance(gemerkt, dict) and gemerkt.get("aktiv"):
            try:
                neu = beamer.start_lesen(gemerkt)
            except beamer.BeamerFehler:
                return
            # Schlaf und Startzeit gehören zum laufenden Zustand, nicht zu
            # dem, was «starten» annimmt - sie reisen eigens mit.
            neu["gestartet"] = float(gemerkt.get("gestartet") or time.time())
            neu["schlaf"] = gemerkt.get("schlaf") if isinstance(gemerkt.get("schlaf"), dict) else None
            self._zustand = neu
            self._anzeige_offen = True
        elif isinstance(gemerkt, dict):
            # Helligkeit und Ton vom letzten Mal - für den nächsten Start.
            self._zustand = {
                **beamer.ruhezustand(),
                "helligkeit": beamer._anteil(gemerkt.get("helligkeit"), 1.0, 0.05, 1.0),
                "schwarzwert": beamer._anteil(gemerkt.get("schwarzwert"), 0.0, 0.0, 0.5),
                "ton": beamer.ton_lesen(gemerkt.get("ton")),
            }

    def _sichern(self) -> None:
        self.hub.data.set(
            beamer.STORE_ZUSTAND,
            [{
                "zustand": self._zustand,
                "reset_offen": self._reset_offen,
                "licht_vorher": self._licht_vorher,
            }],
        )

    def einstellungen(self) -> dict[str, Any]:
        zeilen = self.hub.data.get(beamer.STORE_EINSTELLUNGEN)
        return beamer.einstellungen_lesen(zeilen[0] if zeilen else {})

    def einstellungen_setzen(self, roh: Any) -> dict[str, Any]:
        """Einzelne Einstellungen ändern - was nicht genannt ist, bleibt."""
        if not isinstance(roh, dict):
            raise HomePilotError("Welche Einstellung?")
        alt = self.einstellungen()
        if "host" in roh and str(roh["host"] or "").strip():
            from .verbindungen import gueltiger_host

            if not gueltiger_host(str(roh["host"])):
                raise HomePilotError("Das ist keine Adresse - etwa 192.168.1.80.")
        if str(roh.get("mac") or "").strip():
            try:
                beamer.wol_paket(str(roh["mac"]).strip())
            except beamer.BeamerFehler as err:
                raise HomePilotError(str(err)) from err
        profile = {**alt["profile"], **(roh["profile"] if isinstance(roh.get("profile"), dict) else {})}
        neu = beamer.einstellungen_lesen({**alt, **roh, "profile": profile, "ecken": alt["ecken"]})
        self.hub.data.set(beamer.STORE_EINSTELLUNGEN, [neu])
        if (neu["host"], neu["port"]) != (alt["host"], alt["port"]):
            self._kanal_wegwerfen()
        self._melden()
        return neu

    def ecken_setzen(self, typ: str, roh: Any) -> list[list[float]]:
        """Die Eckpunkte für ein Format speichern - und sofort zeigen."""
        if typ not in beamer.TYPEN:
            raise HomePilotError("Dieses Format gibt es nicht.")
        einst = self.einstellungen()
        einst["ecken"][typ] = beamer.ecken_lesen(roh)
        self.hub.data.set(beamer.STORE_EINSTELLUNGEN, [einst])
        self._melden()
        return list(einst["ecken"][typ])

    def schluessel(self) -> str:
        """Der Schlüssel der Anzeige: Wer ihn hat, darf zusehen, sonst nichts.

        Er steht in der Adresse, die der Hub auf dem Beamer öffnet. Ein
        gewöhnlicher Zugang wäre dort falsch: Der Browser des Beamers
        läge dann mit einem Schlüssel zum ganzen Haus im Wohnzimmer.
        """
        zeilen = self.hub.data.get(beamer.STORE_SCHLUESSEL)
        if zeilen and isinstance(zeilen[0], dict) and zeilen[0].get("wert"):
            return str(zeilen[0]["wert"])
        wert = secrets.token_urlsafe(24)
        self.hub.data.set(beamer.STORE_SCHLUESSEL, [{"wert": wert}])
        return wert

    def schluessel_passt(self, wert: str | None) -> bool:
        return bool(wert) and secrets.compare_digest(str(wert), self.schluessel())

    # ── Eigene Szenen ──────────────────────────────────────────────────

    def eigene(self) -> list[dict[str, Any]]:
        return [z for z in self.hub.data.get(beamer.STORE_SZENEN) if isinstance(z, dict)]

    def eigene_setzen(self, roh: Any) -> dict[str, Any]:
        try:
            szene = beamer.eigene_lesen(roh)
        except beamer.BeamerFehler as err:
            raise HomePilotError(str(err)) from err
        liste = self.eigene()
        if not szene["id"]:
            if len(liste) >= beamer.MAX_EIGENE:
                raise HomePilotError(f"Mehr als {beamer.MAX_EIGENE} eigene Szenen gehen nicht.")
            szene["id"] = secrets.token_hex(4)
        # Eine geänderte Szene bleibt an ihrem Platz - sonst spränge ihre
        # Karte bei jedem Speichern ans Ende der Reihe.
        if any(z.get("id") == szene["id"] for z in liste):
            liste = [szene if z.get("id") == szene["id"] else z for z in liste]
        else:
            liste = [*liste, szene]
        self.hub.data.set(beamer.STORE_SZENEN, liste)
        self._melden()
        return szene

    def eigene_entfernen(self, szene_id: str) -> bool:
        liste = self.eigene()
        neu = [z for z in liste if z.get("id") != szene_id]
        if len(neu) == len(liste):
            return False
        self.hub.data.set(beamer.STORE_SZENEN, neu)
        self._melden()
        return True

    # ── Medien für eigene Szenen ───────────────────────────────────────

    def medien_ordner(self) -> Path | None:
        datei = getattr(self.hub.config, "data_file", None)
        return Path(datei).parent / "beamer" if datei else None

    def medien(self) -> list[dict[str, Any]]:
        ordner = self.medien_ordner()
        if ordner is None or not ordner.is_dir():
            return []
        return [
            {"datei": p.name, "bytes": p.stat().st_size, "video": p.suffix in (".mp4", ".webm", ".mov")}
            for p in sorted(ordner.iterdir())
            if _DATEINAME.fullmatch(p.name)
        ]

    def medium_speichern(self, daten: bytes, typ: str, name: str = "") -> dict[str, Any]:
        endung = MEDIEN_TYPEN.get((typ or "").split(";")[0].strip().lower())
        if endung is None:
            raise HomePilotError("Möglich sind JPEG, PNG, WebP, MP4, WebM und MOV.")
        grenze = MAX_VIDEO if endung in (".mp4", ".webm", ".mov") else MAX_BILD
        if not daten:
            raise HomePilotError("Die Datei ist leer.")
        if len(daten) > grenze:
            raise HomePilotError(
                f"Die Datei ist zu gross (höchstens {grenze // (1024 * 1024)} MB). "
                "Grössere Videos lädt der Hub von einer Adresse."
            )
        ordner = self.medien_ordner()
        if ordner is None:
            raise HomePilotError("Dieser Hub hat keine Datendatei - Medien brauchen einen Ort.")
        ordner.mkdir(parents=True, exist_ok=True)
        stamm = re.sub(r"[^a-z0-9]+", "-", name.lower().rsplit(".", 1)[0]).strip("-")[:40] or "medium"
        datei = f"{stamm}-{secrets.token_hex(3)}{endung}"
        (ordner / datei).write_bytes(daten)
        return {"datei": datei, "bytes": len(daten), "video": endung in (".mp4", ".webm", ".mov")}

    def medium_pfad(self, datei: str) -> Path | None:
        ordner = self.medien_ordner()
        if ordner is None or not _DATEINAME.fullmatch(datei or ""):
            return None
        pfad = ordner / datei
        return pfad if pfad.is_file() else None

    def medium_entfernen(self, datei: str) -> bool:
        pfad = self.medium_pfad(datei)
        if pfad is None:
            return False
        pfad.unlink()
        # Eine Szene, die auf die gelöschte Datei zeigte, zeigte sonst ins
        # Leere - an der Wand stünde Schwarz, und niemand wüsste warum.
        einst = self.einstellungen()
        bleibt = {s: a for s, a in einst["aufnahmen"].items() if a["wert"] != f"medien:{datei}"}
        if len(bleibt) != len(einst["aufnahmen"]):
            self.hub.data.set(beamer.STORE_EINSTELLUNGEN, [{**einst, "aufnahmen": bleibt}])
        self._melden()
        return True

    # ── Echte Aufnahmen: von einer Adresse laden, einer Szene geben ────

    async def medium_laden(self, adresse: Any, minuten: Any = None) -> dict[str, Any]:
        """Eine Aufnahme von einer Adresse holen - im Hintergrund.

        Ein Video von einem halben Gigabyte braucht Minuten. Die Antwort
        kommt darum sofort, und der Fortschritt steht in der Sicht
        (``laden``); die App fragt nach, solange es läuft.

        Eine YouTube-Adresse holt ``yt-dlp`` - und davon nur die ersten
        ``minuten`` (``integrations/youtube.py``).
        """
        try:
            ziel = beamer.lade_adresse_lesen(adresse)
        except beamer.BeamerFehler as err:
            raise HomePilotError(str(err)) from err
        if self._laden["laeuft"]:
            raise HomePilotError("Es lädt schon eine Aufnahme - erst abwarten oder abbrechen.")
        ordner = self.medien_ordner()
        if ordner is None:
            raise HomePilotError("Dieser Hub hat keine Datendatei - Medien brauchen einen Ort.")
        ordner.mkdir(parents=True, exist_ok=True)
        dauer = beamer.youtube_minuten(minuten) if beamer.youtube_kennung(ziel) else 0
        self._laden = {
            **lade_ruhe(), "laeuft": True, "adresse": ziel,
            "phase": f"Holt die ersten {dauer} Minuten von YouTube …" if dauer else "",
        }
        self._lade_task = asyncio.create_task(self._laden_lauf(ziel, ordner, dauer))
        self._melden()
        return dict(self._laden)

    async def _laden_lauf(self, adresse: str, ordner: Path, youtube_minuten: int = 0) -> None:
        def fortschritt(geladen: int, gesamt: int) -> None:
            self._laden["bytes"] = geladen
            self._laden["gesamt"] = gesamt

        # yt-dlp läuft in einem Thread, und den hält von aussen niemand an:
        # Er sieht selbst nach, ob dieses Zeichen gesetzt ist.
        abbruch = threading.Event()
        try:
            if youtube_minuten:
                datei = await asyncio.to_thread(
                    self._youtube_holen, adresse, ordner, youtube_minuten, fortschritt, abbruch
                )
            else:
                datei = await self._holen(adresse, ordner, fortschritt)
            self._laden.update(laeuft=False, datei=datei)
        except asyncio.CancelledError:
            abbruch.set()
            raise
        except HomePilotError as err:
            self._laden.update(laeuft=False, fehler=str(err))
        except (aiohttp.ClientError, TimeoutError, OSError) as err:
            log.warning("Beamer: Aufnahme liess sich nicht laden (%s): %s", adresse, err)
            self._laden.update(laeuft=False, fehler=f"Das Laden ist gescheitert: {err}")
        self._melden()

    async def _http_holen(self, adresse: str, ordner: Path, fortschritt: Fortschritt) -> str:
        """Die Datei stückweise in den Medienordner schreiben. Antwort: ihr Name."""
        # Kein Gesamtlimit: Wie lange ein Gigabyte braucht, weiss niemand.
        # Aber eine Leitung, die eine Minute lang nichts liefert, ist tot.
        frist = aiohttp.ClientTimeout(total=None, sock_connect=20, sock_read=60)
        async with aiohttp.ClientSession(timeout=frist) as sitzung:
            async with sitzung.get(adresse, headers=LADE_KOPF) as antwort:
                if antwort.status != 200:
                    raise HomePilotError(beamer.lade_absage(antwort.status))
                endung = beamer.lade_endung(antwort.headers.get("Content-Type", ""), str(antwort.url))
                if endung is None:
                    raise HomePilotError(
                        "Unter der Adresse liegt keine Video- oder Bilddatei. Es braucht die "
                        "Adresse der Datei selbst, nicht die der Seite, die sie zeigt."
                    )
                gesamt = int(antwort.headers.get("Content-Length") or 0)
                if gesamt > beamer.MAX_LADEN:
                    raise HomePilotError("Die Datei ist grösser als zwei Gigabyte.")
                teil = ordner / f".laden-{secrets.token_hex(4)}.teil"
                geladen = 0
                try:
                    with teil.open("wb") as ablage:
                        async for stueck in antwort.content.iter_chunked(LADE_STUECK):
                            geladen += len(stueck)
                            if geladen > beamer.MAX_LADEN:
                                raise HomePilotError("Die Datei ist grösser als zwei Gigabyte.")
                            ablage.write(stueck)
                            fortschritt(geladen, gesamt)
                    if geladen == 0:
                        raise HomePilotError("Die Datei ist leer.")
                    datei = f"{beamer.lade_name(adresse)}-{secrets.token_hex(3)}{endung}"
                    teil.rename(ordner / datei)
                    return datei
                finally:
                    # Bleibt nur liegen, wenn etwas schiefging (auch beim Abbrechen).
                    teil.unlink(missing_ok=True)

    def anzeige_meldet(self, roh: Any) -> None:
        """Die Anzeige sagt, ob ihr Video läuft.

        Vorher blieb die Wand schwarz, und in der App stand «Läuft»: Eine
        Adresse, die keine Videodatei ist, oder ein Format, das der Browser
        des Beamers nicht kennt, scheitert erst dort - und der Hub erfuhr
        es nie.
        """
        stand = beamer.anzeige_stand_lesen(roh)
        if stand is not None:
            # Ohne Meldung an die App: Die Zahlen kommen alle paar Sekunden,
            # und jede Meldung schickte den ganzen Zustand zurück an die
            # Wand. Die App holt sie mit ihrem eigenen Takt.
            self._anzeige_stand = stand
            return
        text = beamer.anzeige_meldung_lesen(roh)
        if text is None or text == self._anzeige_fehler:
            return
        self._anzeige_fehler = text
        if text:
            log.warning("Beamer: Die Anzeige kann das Video nicht abspielen: %s", text)
        self._melden()

    async def laden_abbrechen(self) -> bool:
        task = self._lade_task
        if task is None or task.done():
            return False
        task.cancel()
        try:
            await task
        except (asyncio.CancelledError, Exception):
            pass
        # Hier und nicht im Lauf selbst: Ein Laden, das abgebrochen wird,
        # bevor es überhaupt anläuft, käme dort nie vorbei - und stünde für
        # immer auf «lädt».
        self._laden = {**lade_ruhe(), "fehler": "Abgebrochen."}
        self._melden()
        return True

    def aufnahme_setzen(self, szene: str, roh: Any) -> dict[str, Any]:
        """Einer Szene eine Aufnahme geben - oder sie ihr nehmen (``None``)."""
        einst = self.einstellungen()
        aufnahmen = dict(einst["aufnahmen"])
        if roh is None:
            aufnahmen.pop(szene, None)
        else:
            aufnahme = beamer.aufnahme_lesen(roh)
            if aufnahme is None:
                raise HomePilotError("Eine Aufnahme ist eine geladene Datei oder eine Adresse.")
            if aufnahme["wert"].startswith("medien:") and self.medium_pfad(aufnahme["wert"][7:]) is None:
                raise HomePilotError("Diese Datei gibt es nicht mehr.")
            aufnahmen[szene] = aufnahme
        neu = beamer.einstellungen_lesen({**einst, "aufnahmen": aufnahmen})
        if roh is not None and szene not in neu["aufnahmen"]:
            raise HomePilotError("Diese Szene gibt es nicht.")
        self.hub.data.set(beamer.STORE_EINSTELLUNGEN, [neu])
        self._melden()
        return neu["aufnahmen"]

    # ── Sicht für App und Anzeige ──────────────────────────────────────

    def adresse(self) -> str | None:
        """Unter welcher Adresse die Anzeige läuft - None, wenn unbekannt."""
        basis = self.einstellungen()["adresse"] or say.base_url(self.hub)
        return beamer.anzeige_adresse(basis, self.schluessel()) if basis else None

    def anzeige(self) -> dict[str, Any]:
        """Was die Anzeige zeichnet: Zustand, Eckpunkte, Uhr des Hubs."""
        einst = self.einstellungen()
        return {
            **self._zustand,
            "ecken": einst["ecken"][self._zustand["typ"]],
            "version": self._version,
            # Die Uhr des Beamers geht gern falsch; mit der des Hubs
            # rechnet die Anzeige ihr Ausblenden auf dieselbe Sekunde.
            "jetzt": time.time(),
        }

    def sicht(self) -> dict[str, Any]:
        """Alles, was der Reiter in der App braucht."""
        einst = self.einstellungen()
        return {
            "zustand": self.anzeige(),
            "geraet": dict(self._geraet),
            "einstellungen": einst,
            "eingerichtet": beamer.eingerichtet(einst),
            "eigene": self.eigene(),
            "medien": self.medien(),
            "laden": dict(self._laden),
            "anzeige_fehler": self._anzeige_fehler,
            "anzeige_stand": self._anzeige_stand if self.anzeigen > 0 else None,
            "adresse": self.adresse(),
            "anzeigen": self.anzeigen,
            "reset_offen": self._reset_offen,
            "schlaf_wahl": list(beamer.SCHLAF_WAHL),
            # Warum das Raumlicht (noch) nicht passt - steht in der App
            # unter dem Schalter statt nur im Log.
            "licht_text": beamer.licht_meldung(
                bool(self._zustand.get("aktiv")),
                bool(einst["licht_sync"]),
                len(einst["lichter"]),
                bool(self._zustand.get("licht")),
                self._licht_probleme,
            ),
            # Was geschah, als zuletzt ein Gerät den Beamer wecken sollte.
            "weck_zuletzt": dict(self._weck_zuletzt) if self._weck_zuletzt else None,
        }

    def _melden(self) -> None:
        self._version += 1
        try:
            asyncio.get_running_loop().create_task(
                self.hub.bus.publish("beamer_changed", {"version": self._version})
            )
        except RuntimeError:
            pass  # keine Ereignisschleife (Test, Start)

    def _lage(self, lage: str, text: str = "") -> None:
        self._geraet = {"lage": lage, "text": text}
        self._melden()

    # ── Starten, ändern, zurück ────────────────────────────────────────

    async def starten(self, roh: Any) -> dict[str, Any]:
        """«Auf XGIMI starten»: Szene setzen, Beamer im Hintergrund hochfahren."""
        try:
            neu = beamer.start_lesen(roh, self._zustand)
        except beamer.BeamerFehler as err:
            raise HomePilotError(str(err)) from err
        neu["gestartet"] = time.time()
        # Ein laufender Sleep-Timer überlebt den Szenenwechsel: Wer vom
        # Feuer aufs Aquarium wechselt, will trotzdem um elf schlafen.
        neu["schlaf"] = self._zustand.get("schlaf") if self._zustand.get("aktiv") else None
        self._zustand = neu
        self._reset_offen = False
        self._fremd = self._stumm = 0
        self._anzeige_fehler = ""
        self._sichern()
        self._melden()
        await self._licht_setzen(neu.get("licht"))
        if beamer.eingerichtet(self.einstellungen()):
            if self._hochfahren_task is not None:
                self._hochfahren_task.cancel()
            self._hochfahren_task = asyncio.create_task(self._hochfahren(neu))
        else:
            self._lage("ruhe", "")
        return self.sicht()

    def aendern(self, roh: Any) -> dict[str, Any]:
        """Ein Regler bewegt sich: sofort an die Anzeige, ohne zu speichern."""
        self._zustand = {**self._zustand, **beamer.aenderung_lesen(roh, self._zustand)}
        self._melden()
        return self.anzeige()

    def schlaf_setzen(self, minuten: Any) -> dict[str, Any]:
        """Den Sleep-Timer stellen - ``None`` oder 0 stellt ihn ab."""
        if not minuten:
            self._zustand = {**self._zustand, "schlaf": None, "ausblenden": None}
        else:
            try:
                wert = int(minuten)
            except (TypeError, ValueError) as err:
                raise HomePilotError("Wie viele Minuten?") from err
            if not 1 <= wert <= 480:
                raise HomePilotError("Zwischen einer Minute und acht Stunden.")
            if not self._zustand["aktiv"]:
                raise HomePilotError("Der Sleep-Timer braucht eine laufende Szene.")
            self._zustand = {
                **self._zustand,
                "schlaf": {"bis": time.time() + wert * 60, "minuten": wert},
                "ausblenden": None,
            }
        self._sichern()
        self._melden()
        return self.anzeige()

    async def zuruecksetzen(self, grund: str = "App") -> dict[str, Any]:
        """Die Szene beenden und den Beamer auf «Film» stellen.

        ``grund``: «App» (Knopf), «Sleep-Timer», «Fernbedienung» (Wachhund)
        oder «Beamer aus». Nur wenn jemand in der App oder der Timer
        beendet, geht der Beamer auf den Startbildschirm - bei der
        Fernbedienung ist er schon dort, wo jemand hinwollte.
        """
        if self._hochfahren_task is not None:
            self._hochfahren_task.cancel()
            self._hochfahren_task = None
        war_aktiv = bool(self._zustand["aktiv"])
        alt = self._zustand
        self._zustand = {
            **beamer.ruhezustand(),
            "helligkeit": alt["helligkeit"],
            "schwarzwert": alt["schwarzwert"],
            "ton": alt["ton"],
        }
        self._anzeige_offen = False
        self._fremd = self._stumm = 0
        self._melden()
        await self._licht_zurueck()
        einst = self.einstellungen()
        if beamer.eingerichtet(einst) and grund != "Beamer aus":
            ok = await self._film_setzen(einst)
            self._reset_offen = not ok
            if ok and war_aktiv and grund in ("App", "Sleep-Timer"):
                taste = (
                    "KEYCODE_SLEEP"
                    if grund == "Sleep-Timer" and einst["schlaf_standby"]
                    else "KEYCODE_HOME"
                )
                try:
                    await self._shell(f"input keyevent {taste}")
                except HomePilotError:
                    pass
            self._lage(
                "ruhe" if ok else "fehler",
                f"Film-Modus ({grund})"
                if ok
                else "Der Beamer war nicht erreichbar - «Film» wird nachgeholt, sobald er antwortet.",
            )
        elif beamer.eingerichtet(einst):
            self._reset_offen = bool(einst["film"])
            self._lage("ruhe", "Der Beamer ist aus.")
        else:
            self._lage("ruhe", "")
        self._sichern()
        log.info("Beamer: Szene beendet (%s)%s", grund, " - Film steht noch aus" if self._reset_offen else "")
        return self.sicht()

    # ── Der Beamer ─────────────────────────────────────────────────────

    def _kanal_holen(self) -> xgimi_adb.AdbKanal:
        einst = self.einstellungen()
        if not beamer.eingerichtet(einst):
            raise HomePilotError("Der Beamer ist nicht eingerichtet (Adresse fehlt).")
        if self._kanal is None:
            datei = tokenstore.token_file(getattr(self.hub.config, "data_file", None), None, "xgimi")
            self._kanal = self._kanal_fabrik(einst["host"], einst["port"], datei)
        return self._kanal

    def _kanal_wegwerfen(self) -> None:
        kanal, self._kanal = self._kanal, None
        if kanal is not None:
            try:
                asyncio.get_running_loop().create_task(kanal.schliessen())
            except RuntimeError:
                pass

    async def _shell(self, befehl: str) -> str:
        return await self._kanal_holen().shell(befehl)

    async def pruefen(self) -> dict[str, Any]:
        """«Verbindung testen» in den Einstellungen: antwortet der Beamer?"""
        modell = (await self._shell("getprop ro.product.model")).strip()
        fokus = beamer.vordergrund(
            await self._shell("dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'")
        )
        return {"ok": True, "modell": modell, "vordergrund": fokus}

    async def cec(self, einschalten: bool = False) -> dict[str, Any]:
        """Hört der Beamer auf HDMI-CEC? Auf Wunsch vorher einschalten.

        Gelesen wird immer zurück, auch nach dem Setzen: Ob der Beamer
        den Wert angenommen hat, sagt nur er selbst.
        """
        if einschalten:
            await self._befehle(beamer.cec_befehle())
        stand = beamer.cec_stand(await self._shell(beamer.cec_lesen_befehl()))
        # Was der Beamer selbst über sein CEC sagt. Eine Beigabe: Kennt er
        # den Befehl nicht, bleibt die Auskunft leer und die Schalter
        # oben stehen trotzdem da.
        try:
            kabel = beamer.cec_auskunft(await self._shell(beamer.CEC_AUSKUNFT_BEFEHL))
        except HomePilotError:
            kabel = beamer.cec_auskunft("")
        return {"stand": stand, "satz": beamer.cec_satz(stand), "kabel": kabel}

    async def _abbild(self) -> dict[str, str]:
        """Alle Android-Einstellungen des Beamers, je Bereich als Text."""
        return {
            bereich: await self._shell(f"settings list {bereich}")
            for bereich in ("system", "secure", "global")
        }

    async def diagnose_merken(self) -> dict[str, Any]:
        """Den Stand der Einstellungen festhalten - der erste Schritt, um
        den Schlüssel einer Bildeinstellung zu finden."""
        self._gemerkt = await self._abbild()
        return {"zeilen": sum(len(t.splitlines()) for t in self._gemerkt.values())}

    async def diagnose_vergleich(self) -> list[dict[str, str]]:
        """Was sich seit dem Merken geändert hat - samt dem Befehl, der es
        wieder so setzt. Dazwischen stellt jemand am Beamer etwas um."""
        if not self._gemerkt:
            raise HomePilotError("Erst «Stand merken», dann am Beamer etwas ändern.")
        jetzt = await self._abbild()
        raus: list[dict[str, str]] = []
        for bereich, text in jetzt.items():
            for name, alt, neu in beamer.einstellungen_unterschied(self._gemerkt[bereich], text):
                raus.append({
                    "bereich": bereich, "schluessel": name, "alt": alt, "neu": neu,
                    "befehl_alt": f"settings put {bereich} {name} {alt}",
                    "befehl_neu": f"settings put {bereich} {name} {neu}",
                })
        return raus

    async def _befehle(self, befehle: list[str]) -> None:
        for befehl in befehle:
            await self._shell(befehl)

    async def _film_setzen(self, einst: dict[str, Any]) -> bool:
        """Die Film-Werte setzen. False, wenn der Beamer nicht antwortete."""
        if not einst["film"]:
            return True
        try:
            await self._befehle(einst["film"])
            return True
        except HomePilotError as err:
            log.warning("Beamer: Film-Werte nicht gesetzt: %s", err)
            return False

    async def _wecksignal(self, einst: dict[str, Any]) -> str:
        """Alles senden, was den Beamer wecken könnte. Antwort: warum der Wecker schwieg."""
        if einst["mac"]:
            try:
                self._wecken(einst["mac"])
            except OSError as err:
                log.info("Beamer: Wake-on-LAN ging nicht hinaus: %s", err)
        if not einst["weck_adresse"]:
            return ""
        try:
            await self._wecker_rufen(einst["weck_adresse"])
            return ""
        except Exception as err:
            log.warning("Beamer: Der Wecker unter %s antwortet nicht: %s", einst["weck_adresse"], err)
            return str(err) or type(err).__name__

    # ── Ein Gerät geht an: den Beamer wecken ───────────────────────────

    def _auf_zustand(self, _event_type: str, data: dict[str, Any]) -> None:
        """Geht eines der gewählten Geräte an, den Beamer wecken."""
        kennung = str(data.get("entity_id") or "")
        if not beamer.geht_an(data.get("old_state"), data.get("new_state")):
            return
        einst = self.einstellungen()
        if kennung not in einst["weck_geraete"] or not beamer.eingerichtet(einst):
            return
        # Nach einem Neustart des Hubs melden sich alle Geräte neu, und
        # eine PlayStation, die seit Stunden läuft, «geht an». Das ist
        # kein Einschalten - der Beamer bleibt, wie er ist.
        if time.monotonic() - self._gestartet < WECK_SCHONFRIST:
            return
        # Startet gerade eine Szene, weckt die schon; und zweimal
        # nebeneinander klopfen bringt nichts.
        for task in (self._hochfahren_task, self._weck_task):
            if task is not None and not task.done():
                return
        roh = data.get("entity")
        name = str((roh.get("name") if isinstance(roh, dict) else "") or kennung)
        self._weck_task = asyncio.create_task(self._aufwecken(name))

    def _weck_merken(self, text: str) -> None:
        self._weck_zuletzt = {"zeit": time.time(), "text": text}
        log.info("Beamer: %s", text)
        self._melden()

    async def _erreichbar(self) -> bool:
        try:
            await self._shell("echo ok")
            return True
        except HomePilotError:
            return False

    async def _im_netz(self, einst: dict[str, Any]) -> bool:
        """Nimmt der Beamer gerade eine Verbindung an? Schnell, ohne ADB.

        `_erreichbar` läuft an einem ausgeschalteten Beamer bis zu einer
        halben Minute ins Leere; ein blosses Anklopfen an seinem Port
        sagt dasselbe in zwei Sekunden.
        """
        try:
            _, writer = await asyncio.wait_for(
                asyncio.open_connection(einst["host"], einst["port"]), NETZ_FRIST
            )
        except (OSError, TimeoutError):
            return False
        writer.close()
        return True

    async def _wecken_falls_weg(self, anlass: str) -> None:
        """Den Beamer nur wecken, wenn er wirklich vom Netz ist.

        Das Wecksignal ist der Ein-Knopf der Fernbedienung - an einem
        laufenden Beamer schaltete es ihn aus. Darum erst anklopfen.
        """
        try:
            if await self._im_netz(self.einstellungen()):
                return
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Beamer: Anklopfen vor dem Wecken fehlgeschlagen")
            return
        await self._aufwecken("", anlass, gleich=True)

    def wecken_fuer(self, host: str, anlass: str, sicher: bool = True) -> bool | None:
        """Jemand will das Gerät unter ``host`` einschalten - ist es der Beamer?

        Gemeldet (Punkt 768): «Beamer Büro: Fernseher nicht erreichbar –
        ist er am Strom und im selben Netz?», am Beamer im Standby. Seine
        Kachel gehört der Android-TV-Integration, und die kennt nur die
        Power-Taste über das Netz - an einem Gerät, das ausgeschaltet gar
        nicht im Netz ist. Der Wecker, der ihn wirklich einschaltet, hing
        nur am Start einer Szene und an «ein Gerät ging an». Jetzt fragt
        die Kachel hier nach.

        ``sicher=False``: Die Kachel hat noch eine Leitung, traut ihr
        aber nicht - dann klopft der Dienst zuerst an und weckt nur
        einen Beamer, der nicht antwortet.

        ``None``: nicht der Beamer. ``False``: der Beamer, aber ohne
        Wecker. ``True``: Das Wecken läuft (im Hintergrund, wie bei
        `_auf_zustand`; wie es ausging, steht in den Beamer-Einstellungen).
        """
        einst = self.einstellungen()
        if not host or einst["host"] != host:
            return None
        if not einst["weck_adresse"]:
            return False
        for task in (self._hochfahren_task, self._weck_task):
            if task is not None and not task.done():
                return True
        if not sicher:
            # Gemeldet: «Wenn der Beamer eine Zeit lang auf Standby ist,
            # schaltet er sich nicht mehr ein.» Die Kachel hielt ihre
            # Leitung noch für offen - ein Beamer, der vom WLAN fällt,
            # verabschiedet sich nicht -, und die Power-Taste ging ins
            # Leere. Wer nicht sicher ist, lässt hier nachsehen.
            self._weck_task = asyncio.create_task(self._wecken_falls_weg(anlass))
            return True
        # `gleich`: Wer hier fragt, hat den Beamer schon vergeblich
        # gesucht - die Kachel ruft nur, wenn seine Leitung fehlt.
        self._weck_task = asyncio.create_task(self._aufwecken("", anlass, gleich=True))
        return True

    async def standby_fuer(self, host: str, anlass: str) -> bool | None:
        """Jemand will das Gerät unter ``host`` ausschalten - ist es der Beamer?

        Gemeldet (Punkt 795): Der zweite Druck auf «PS zocken» schaltete die
        Konsole aus, am Beamer stand «Fernseher nicht erreichbar». Die Kachel
        des Beamers gehört der Android-TV-Integration, und die kennt nur die
        Power-Taste ihrer Fernbedienung - deren Leitung ein Beamer fallen
        lässt, ohne sich zu verabschieden. Der Dienst hat einen zweiten Weg
        zu ihm, ADB, und der drückt auch ohne Fernbedienung.

        ``KEYCODE_SLEEP`` und nicht die Power-Taste: Jene wechselt hin und
        her, diese tut bei einem Beamer, der schon schläft, nichts.

        ``None``: nicht der Beamer (oder keine Adresse eingetragen) - die
        Kachel bleibt bei ihrer Absage. ``True``: der Befehl ging hinaus.
        ``False``: der Beamer, aber auch über ADB nicht zu erreichen - ein
        Beamer im Standby ist vom Netz, und «mach ihn aus» ist dann ein
        erfüllter Wunsch, kein Fehler.
        """
        einst = self.einstellungen()
        if not host or einst["host"] != host or not beamer.eingerichtet(einst):
            return None
        try:
            # Eine Obergrenze: Ein Beamer, der vom Netz ist, antwortet gar
            # nicht, und der Ablauf wartet auf jeden Schritt einzeln.
            await asyncio.wait_for(self._shell("input keyevent KEYCODE_SLEEP"), STANDBY_FRIST)
        except (TimeoutError, HomePilotError) as err:
            log.info("Beamer: %s - über ADB nicht erreichbar (%s), er gilt als aus", anlass, err)
            return False
        log.info("Beamer: %s - Standby über ADB geschickt", anlass)
        return True

    async def _aufwecken(self, name: str, anlass: str = "", gleich: bool = False) -> None:
        """Den Beamer wecken, weil ein Gerät anging - und festhalten, wie es ausging.

        Zuerst nachsehen, ob er schon läuft: Dann wird nichts gesendet.
        Das Wecksignal ist dasselbe wie der Ein-Knopf der Fernbedienung,
        und was der an einem laufenden Beamer auslöst, soll niemand
        herausfinden müssen.

        ``gleich``: ohne dieses Nachsehen senden. Gemeldet aus dem Haus:
        «Es dauert ca. 30 Sekunden, bis der Beamer eingeschaltet ist.»
        Das Nachsehen ist ein Verbindungsversuch über ADB, und an einem
        ausgeschalteten Beamer läuft der bis zu einer halben Minute ins
        Leere - erst danach ging das Wecksignal hinaus. Wer über die
        Kachel kommt, weiss schon, dass er aus ist.
        """
        einst = self.einstellungen()
        try:
            fehler = ""
            if gleich and einst["weck_adresse"]:
                fehler = await self._wecksignal(einst)
            elif await self._erreichbar():
                self._weck_merken(beamer.weck_geraet_satz(name, "lief", anlass=anlass))
                return
            if not einst["weck_adresse"]:
                self._weck_merken(beamer.weck_geraet_satz(name, "ohne", anlass=anlass))
                return
            beginn = time.monotonic()
            zuletzt = beginn
            if not gleich:
                fehler = await self._wecksignal(einst)
            while True:
                if await self._erreichbar():
                    self._weck_merken(beamer.weck_geraet_satz(name, "geweckt", anlass=anlass))
                    await self._nach_wecken(einst)
                    return
                jetzt = time.monotonic()
                if jetzt - beginn >= beamer.WECK_GERAETE_FRIST:
                    self._weck_merken(beamer.weck_geraet_satz(name, "stumm", fehler, anlass=anlass))
                    return
                if jetzt - zuletzt >= WECK_NOCHMAL:
                    zuletzt = jetzt
                    fehler = await self._wecksignal(einst)
                await asyncio.sleep(self._pause)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Beamer: Wecken nach «%s ging an» fehlgeschlagen", name or anlass)

    async def _nach_wecken(self, einst: dict[str, Any]) -> None:
        """Den frisch geweckten Beamer auf den Eingang stellen (etwa HDMI).

        Nur hier, nicht beim Start einer Szene: Dort öffnet der Hub seine
        eigene Anzeige, und ein Wechsel auf HDMI nähme sie gleich wieder
        weg. Wie es ausging, kommt hinter den Satz vom Wecken - ein
        Fehlschlag ändert nichts daran, dass der Beamer läuft.
        """
        if not einst["nach_wecken"]:
            return
        await asyncio.sleep(self._nach_wecken_pause)
        notiz = ""
        try:
            for befehl in einst["nach_wecken"]:
                if befehl.strip().lower() == beamer.HDMI_MARKE:
                    notiz = await self._auf_hdmi()
                else:
                    await self._shell(befehl)
            log.info("Beamer: nach dem Wecken gesendet: %s", "; ".join(einst["nach_wecken"]))
        except HomePilotError as err:
            log.warning("Beamer: Befehle nach dem Wecken gingen nicht durch: %s", err)
            notiz = beamer.hdmi_satz("", str(err) or type(err).__name__)
        if notiz and self._weck_zuletzt:
            self._weck_merken(f"{self._weck_zuletzt['text']} {notiz}")

    async def _auf_hdmi(self) -> str:
        """Den HDMI-Eingang erfragen und dorthin schalten. Antwort: der Satz dazu."""
        eingaenge = beamer.hdmi_eingaenge(await self._shell(beamer.HDMI_FRAGE))
        if not eingaenge:
            await self._shell(beamer.HDMI_TASTE)
            return beamer.hdmi_satz("")
        antwort = ""
        for befehl in beamer.hdmi_befehle(eingaenge[0]):
            antwort = await self._shell(befehl)
            # `am start` meldet ein Scheitern im Text, nicht im Rückgabewert.
            if "error" not in antwort.lower():
                break
        else:
            await self._shell(beamer.HDMI_TASTE)
            return beamer.hdmi_satz("", antwort.strip().splitlines()[-1] if antwort.strip() else "")
        return beamer.hdmi_satz(eingaenge[0])

    async def wecker_testen(self) -> dict[str, Any]:
        """Den Bluetooth-Wecker einmal anstossen - beim Einrichten.

        Anders als beim Start einer Szene ist ein stummer Wecker hier
        ein Fehler: Genau danach wurde gefragt.
        """
        adresse = self.einstellungen()["weck_adresse"]
        if not adresse:
            raise HomePilotError("Es ist kein Bluetooth-Wecker eingetragen.")
        try:
            await self._wecker_rufen(adresse)
        except Exception as err:
            raise HomePilotError(
                f"Der Wecker unter {adresse} antwortet nicht ({str(err) or type(err).__name__}). "
                "Ist er am Strom und im WLAN, und stimmt die Adresse?"
            ) from err
        return {"ok": True, "text": beamer.wecker_probe_satz()}

    async def _hochfahren(self, zustand: dict[str, Any]) -> None:
        """Wecken, Anzeige öffnen, Bildprofil setzen - im Hintergrund."""
        einst = self.einstellungen()
        try:
            self._lage("verbinde", "Wecke den Beamer …")
            wecker_fehler = await self._wecksignal(einst)
            # Ein ausgeschalteter XGIMI ist nicht im Netz: Wake-on-LAN und
            # ADB erreichen ihn nicht, nur das Bluetooth-Signal seiner
            # Fernbedienung (oder eines Weckers, der es nachmacht). Vorher
            # gab der Hub nach 45 Sekunden mit «antwortet nicht» auf - und
            # wer dann die Fernbedienung nahm, musste die Szene noch einmal
            # starten. Jetzt sagt er nach ein paar Sekunden, was zu tun
            # ist, und wartet: Sobald der Beamer läuft, beginnt die Szene.
            beginn = time.monotonic()
            gesagt = False
            zuletzt = beginn
            while True:
                try:
                    await self._shell("input keyevent KEYCODE_WAKEUP")
                    break
                except HomePilotError:
                    jetzt = time.monotonic()
                    if jetzt - beginn >= WECK_FRIST:
                        raise HomePilotError(
                            beamer.weck_absage(max(1, round(WECK_FRIST / 60)), bool(einst["weck_adresse"]))
                        ) from None
                    if not gesagt and jetzt - beginn >= beamer.WECK_GEDULD:
                        gesagt = True
                        self._lage("verbinde", beamer.weck_hinweis(bool(einst["weck_adresse"]), wecker_fehler))
                    if jetzt - zuletzt >= WECK_NOCHMAL:
                        zuletzt = jetzt
                        await self._wecksignal(einst)
                    await asyncio.sleep(self._pause)
            if not (self._anzeige_offen and self.anzeigen > 0):
                adresse = self.adresse()
                if adresse is None:
                    raise HomePilotError(
                        "Die Adresse des Hubs ist unbekannt - in den Beamer-Einstellungen "
                        "unter «Adresse des Hubs» eintragen."
                    )
                self._lage("verbinde", "Öffne die Anzeige …")
                await self._shell(
                    beamer.oeffnen_befehl(adresse, einst["browser"], einst["aktivitaet"])
                )
                self._anzeige_offen = True
            profil = einst["profile"].get(zustand.get("bild") or "", [])
            # Erst «Film», dann das Profil der Szene: Sonst bliebe beim
            # Wechsel vom Feuer aufs Aquarium das Warme vom Feuer stehen.
            await self._befehle(einst["film"] + profil)
            self._lage("bereit", "Läuft auf dem Beamer.")
        except asyncio.CancelledError:
            raise
        except HomePilotError as err:
            self._lage("fehler", str(err))
        except Exception as err:
            log.exception("Beamer: Hochfahren fehlgeschlagen")
            self._lage("fehler", f"Unerwarteter Fehler: {err}")

    # ── Licht ──────────────────────────────────────────────────────────

    async def licht_nachziehen(self, vorher: dict[str, Any]) -> None:
        """Nach einer Änderung an Schalter oder Lampenwahl: sofort wirken.

        Vorher färbte der Hub nur in dem Moment, in dem eine Szene
        startete. Wer den Schalter umlegte oder eine Lampe ankreuzte,
        während das Aquarium schon lief, sah nichts - bis zum nächsten
        Start. Jetzt bekommt eine neu gewählte Lampe ihre Farbe gleich,
        und eine abgewählte geht zurück auf ihren Stand von vorher.
        """
        einst = self.einstellungen()
        wollte = set(vorher["lichter"]) if vorher["licht_sync"] else set()
        will = set(einst["lichter"]) if einst["licht_sync"] else set()
        if not self._zustand.get("aktiv"):
            return
        if wollte - will:
            await self._licht_zurueck(nur=wollte - will)
        if will:
            await self._licht_setzen(self._zustand.get("licht"))
        else:
            self._licht_probleme = []
        self._melden()

    async def _lichtspiel_beenden(self, lampen: list[str]) -> None:
        """Eine Hue Sync Box im Zimmer der Lampen anhalten, bevor sie gefärbt werden.

        Gemeldet: «Auch wenn ich Film-Modus (Reset) klicke und anschliessend
        die Szene auswähle, kommt kein Licht.» Die Lampe war das Ambilight
        im Büro - und dort lief die Sync Box. Solange ihr Lichtspiel
        läuft, gehören die Lampen ihr: Sie überschreibt jede Farbe im
        selben Augenblick, und weil der Beamer dann die Szene zeigt und
        nicht das HDMI-Bild, färbt sie nach einem schwarzen Bild - dunkel.

        Welche Lampen eine Box führt, weiss der Hub nicht; er nimmt das
        Zimmer. Eine Box in einem anderen Zimmer bleibt unberührt.
        """
        zimmer = {
            lampe.room
            for lampe in (self.hub.registry.get(kennung) for kennung in lampen)
            if lampe is not None and lampe.room
        }
        if not zimmer:
            return
        for box in self.hub.registry.all():
            if box.integration != "hue_sync" or box.room not in zimmer:
                continue
            if box.state.get("state") != "on" or not box.available:
                continue
            try:
                await self.hub.integrations.dispatch_command(box.id, "turn_off", {})
                self._licht_probleme.append(
                    f"Das Lichtspiel von «{box.name}» lief und hätte die Farbe überstimmt - beendet."
                )
            except Exception as err:
                log.info("Beamer: Lichtspiel %s liess sich nicht beenden: %s", box.id, err)
                self._licht_probleme.append(
                    f"«{box.name}» färbt die Lampen gerade selbst und liess sich nicht anhalten: {err}"
                )

    async def _licht_setzen(self, licht: dict[str, Any] | None) -> None:
        einst = self.einstellungen()
        self._licht_probleme = []
        if not einst["licht_sync"] or not licht:
            return
        await self._lichtspiel_beenden(einst["lichter"])
        for kennung in einst["lichter"]:
            entity = self.hub.registry.get(kennung)
            if entity is None:
                self._licht_probleme.append(f"«{kennung}» kennt der Hub nicht mehr.")
                continue
            if not entity.available:
                self._licht_probleme.append(f"«{entity.name}» ist nicht erreichbar.")
                continue
            # Nur beim ersten Mal merken: Beim Wechsel vom Feuer aufs
            # Aquarium ist «vorher» nicht das Orange vom Feuer.
            if kennung not in self._licht_vorher:
                self._licht_vorher[kennung] = {
                    k: entity.state.get(k) for k in ("state", "brightness", "color", "color_temp")
                }
            try:
                if "set_color" in entity.commands:
                    await self.hub.integrations.dispatch_command(
                        kennung, "set_color", {"color": licht["farbe"]}
                    )
                if "set_brightness" in entity.commands:
                    await self.hub.integrations.dispatch_command(
                        kennung, "set_brightness", {"brightness": licht["helligkeit"]}
                    )
                elif "turn_on" in entity.commands:
                    await self.hub.integrations.dispatch_command(kennung, "turn_on", {})
            except Exception as err:
                # In die App damit, nicht nur ins Log: «Die Leuchten gehen
                # nicht an» liess sich sonst von aussen nicht erklären.
                log.info("Beamer: Licht %s liess sich nicht färben: %s", kennung, err)
                self._licht_probleme.append(f"«{entity.name}» liess sich nicht färben: {err}")
        self._sichern()

    async def _licht_zurueck(self, nur: set[str] | None = None) -> None:
        """Lampen auf ihren Stand von vorher - alle, oder nur die genannten."""
        if nur is None:
            vorher, self._licht_vorher = self._licht_vorher, {}
            self._licht_probleme = []
        else:
            vorher = {k: self._licht_vorher.pop(k) for k in list(self._licht_vorher) if k in nur}
        for kennung, stand in vorher.items():
            entity = self.hub.registry.get(kennung)
            if entity is None:
                continue
            try:
                if str(stand.get("state") or "") != "on":
                    await self.hub.integrations.dispatch_command(kennung, "turn_off", {})
                    continue
                if stand.get("color") and "set_color" in entity.commands:
                    await self.hub.integrations.dispatch_command(
                        kennung, "set_color", {"color": stand["color"]}
                    )
                elif stand.get("color_temp") and "set_color_temp" in entity.commands:
                    await self.hub.integrations.dispatch_command(
                        kennung, "set_color_temp", {"color_temp": stand["color_temp"]}
                    )
                if stand.get("brightness") is not None and "set_brightness" in entity.commands:
                    await self.hub.integrations.dispatch_command(
                        kennung, "set_brightness", {"brightness": stand["brightness"]}
                    )
            except Exception as err:
                log.info("Beamer: Licht %s liess sich nicht zurückstellen: %s", kennung, err)

    # ── Takt: Sleep-Timer und Wachhund ─────────────────────────────────

    def start(self) -> None:
        self.restore()
        self._gestartet = time.monotonic()
        self._abmelden = self.hub.bus.subscribe("state_changed", self._auf_zustand)
        self._task = asyncio.create_task(self._lauf())

    async def stop(self) -> None:
        if self._abmelden is not None:
            self._abmelden()
            self._abmelden = None
        for name in ("_task", "_hochfahren_task", "_lade_task", "_weck_task"):
            task = getattr(self, name)
            if task is not None:
                task.cancel()
                try:
                    await task
                except (asyncio.CancelledError, Exception):
                    pass
                setattr(self, name, None)
        if self._kanal is not None:
            await self._kanal.schliessen()
            self._kanal = None

    async def _lauf(self) -> None:
        while True:
            await asyncio.sleep(TAKT)
            try:
                await self.tick()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("Beamer: Durchgang fehlgeschlagen")

    async def tick(self, jetzt: float | None = None) -> None:
        """Ein Durchgang: Sleep-Timer, Wachhund, offener Rückweg."""
        jetzt = jetzt or time.time()
        schlaf = self._zustand.get("schlaf")
        if self._zustand["aktiv"] and schlaf:
            bis = float(schlaf["bis"])
            if jetzt >= bis:
                await self.zuruecksetzen("Sleep-Timer")
                return
            if jetzt >= bis - beamer.AUSBLENDEN_SEKUNDEN and not self._zustand.get("ausblenden"):
                self._zustand = {
                    **self._zustand,
                    "ausblenden": {"von": bis - beamer.AUSBLENDEN_SEKUNDEN, "bis": bis},
                }
                self._melden()
        einst = self.einstellungen()
        if not beamer.eingerichtet(einst):
            return
        if self._zustand["aktiv"]:
            await self._wachen(einst, jetzt)
        elif self._reset_offen and jetzt - self._reset_zuletzt >= RESET_ABSTAND:
            self._reset_zuletzt = jetzt
            if await self._film_setzen(einst):
                self._reset_offen = False
                self._sichern()
                self._lage("ruhe", "Film-Modus nachgeholt.")
                log.info("Beamer: Film-Werte nachgeholt")

    async def _wachen(self, einst: dict[str, Any], jetzt: float) -> None:
        """Der Wachhund: Ist die Anzeige noch vorn?"""
        if not einst["wachhund"] or not einst["browser"]:
            return
        if self._geraet["lage"] != "bereit":
            return  # noch am Hochfahren, oder es ging gar nicht erst los
        if jetzt - float(self._zustand.get("gestartet") or 0) < WACH_SCHONFRIST:
            return
        if jetzt - self._wach_zuletzt < WACH_ABSTAND:
            return
        self._wach_zuletzt = jetzt
        try:
            ausgabe = await self._shell("dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'")
        except HomePilotError:
            self._stumm += 1
            if self._stumm >= WACH_STUMM:
                await self.zuruecksetzen("Beamer aus")
            return
        self._stumm = 0
        if beamer.fremde_app(beamer.vordergrund(ausgabe), einst["browser"]):
            self._fremd += 1
            if self._fremd >= WACH_FREMD:
                await self.zuruecksetzen("Fernbedienung")
        else:
            self._fremd = 0
