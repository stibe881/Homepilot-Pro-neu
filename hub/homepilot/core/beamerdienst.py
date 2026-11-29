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
import time
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ..integrations import xgimi_adb
from . import beamer, say, tokenstore
from .errors import HomePilotError

if TYPE_CHECKING:
    from .hub import Hub

log = logging.getLogger(__name__)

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
WECK_FRIST = 45.0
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
        self._hochfahren_task: asyncio.Task[None] | None = None
        self._task: asyncio.Task[None] | None = None
        #: Der Rückweg auf «Film» steht noch aus (Beamer war nicht erreichbar).
        self._reset_offen = False
        #: Wie die Lampen standen, bevor eine Szene sie färbte.
        self._licht_vorher: dict[str, dict[str, Any]] = {}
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
        liste = [z for z in liste if z.get("id") != szene["id"]] + [szene]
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
            raise HomePilotError(f"Die Datei ist zu gross (höchstens {grenze // (1024 * 1024)} MB).")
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
        return True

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
            "adresse": self.adresse(),
            "anzeigen": self.anzeigen,
            "reset_offen": self._reset_offen,
            "schlaf_wahl": list(beamer.SCHLAF_WAHL),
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

    async def _hochfahren(self, zustand: dict[str, Any]) -> None:
        """Wecken, Anzeige öffnen, Bildprofil setzen - im Hintergrund."""
        einst = self.einstellungen()
        try:
            self._lage("verbinde", "Wecke den Beamer …")
            if einst["mac"]:
                try:
                    self._wecken(einst["mac"])
                except OSError as err:
                    log.info("Beamer: Wake-on-LAN ging nicht hinaus: %s", err)
            # Ein Beamer im Standby nimmt ADB oft erst nach ein paar
            # Sekunden wieder an: geduldig anklopfen statt beim ersten
            # Schweigen aufgeben.
            ende = time.monotonic() + WECK_FRIST
            while True:
                try:
                    await self._shell("input keyevent KEYCODE_WAKEUP")
                    break
                except HomePilotError:
                    if time.monotonic() >= ende:
                        raise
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

    async def _licht_setzen(self, licht: dict[str, Any] | None) -> None:
        einst = self.einstellungen()
        if not einst["licht_sync"] or not licht:
            return
        for kennung in einst["lichter"]:
            entity = self.hub.registry.get(kennung)
            if entity is None or not entity.available:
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
                log.info("Beamer: Licht %s liess sich nicht färben: %s", kennung, err)
        self._sichern()

    async def _licht_zurueck(self) -> None:
        vorher, self._licht_vorher = self._licht_vorher, {}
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
        self._task = asyncio.create_task(self._lauf())

    async def stop(self) -> None:
        for name in ("_task", "_hochfahren_task"):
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
