"""YouTube-Videos als Datei holen - für das Beamer-Ambiente (Punkt 749).

Der Anlass: Über den eingebetteten Player sah ein Stimmungsvideo am
Beamer schlecht aus und lud immer wieder nach - YouTube bestimmt dort die
Güte nach Leitung und Gerät, und der Rechner im Beamer ist schwach. Als
Datei beim Hub spielt dasselbe Video in voller Güte, ohne Internet, ohne
Werbung und in nahtloser Schleife.

Geholt wird mit ``yt-dlp`` (Extra ``youtube``, im Abbild dabei) und nur
**ein Stück vom Anfang**: Diese Videos dauern oft zehn Stunden, und zehn
Stunden in 1080p sind fünfzehn Gigabyte. Für eine Schleife reichen
Minuten. Das Zuschneiden macht ffmpeg, das im Abbild ohnehin liegt.

**Was man wissen muss:**

- Herunterladen widerspricht den Nutzungsbedingungen von YouTube. Das ist
  eine Entscheidung des Haushalts, nicht des Codes; sie ist gefallen
  («ja», 1. Dezember), und der eingebettete Player bleibt der andere Weg.
- YouTube sperrt ``yt-dlp`` regelmässig aus, und ``yt-dlp`` zieht nach.
  Im ``pyproject.toml`` steht darum keine obere Grenze: Jeder Bau des
  Abbilds («Update») holt die neuste Fassung. Geht ein Download plötzlich
  nicht mehr, ist ein Update der erste Versuch.
- Seit 2025 löst ``yt-dlp`` YouTubes Rätsel mit einer JavaScript-Laufzeit
  (Deno, als Paket ``deno`` mit installiert). Fehlt sie, gibt YouTube
  weniger Formate heraus oder gar keine.

Alles hier blockiert - der Dienst ruft es in einem Thread
(``core/beamerdienst.py``).
"""

from __future__ import annotations

import logging
import secrets
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..core import beamer
from ..core.errors import HomePilotError

log = logging.getLogger(__name__)

Fortschritt = Callable[[int, int], None]
#: Kleiner ist kein Video: Eine Sekunde 1080p wiegt mehr.
MINDESTENS = 50_000


def holen(
    adresse: str,
    ordner: Path,
    minuten: int,
    fortschritt: Fortschritt,
    abbruch: threading.Event,
) -> str:
    """Den Anfang eines YouTube-Videos in den Ordner legen. Antwort: der Dateiname.

    ``abbruch``: gesetzt, sobald jemand in der App abbricht - ein Thread
    lässt sich von aussen nicht anhalten, er muss selbst nachsehen.
    """
    try:
        import yt_dlp
        from yt_dlp.utils import DownloadCancelled, DownloadError, download_range_func
    except ImportError as err:
        raise HomePilotError(
            "Auf diesem Hub fehlt das Werkzeug zum Herunterladen (yt-dlp). Den Hub über "
            "«Update» neu bauen - oder das Video direkt über YouTube abspielen."
        ) from err

    marke = f".laden-{secrets.token_hex(4)}"

    def haken(stand: dict[str, Any]) -> None:
        if abbruch.is_set():
            raise DownloadCancelled("abgebrochen")
        if stand.get("status") == "downloading":
            gesamt = stand.get("total_bytes") or stand.get("total_bytes_estimate") or 0
            fortschritt(int(stand.get("downloaded_bytes") or 0), int(gesamt))

    wahl: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,
        "format": beamer.YOUTUBE_FORMAT,
        "merge_output_format": "mp4",
        "outtmpl": str(ordner / f"{marke}.%(ext)s"),
        "download_ranges": download_range_func(None, [(0, minuten * 60)]),
        "progress_hooks": [haken],
        # Deno ist die Vorgabe; Node zählt nur, wenn es da und neu genug ist.
        "js_runtimes": {"deno": {}, "node": {}},
        "retries": 3,
        "socket_timeout": 30,
        "logger": _Stumm(),
    }
    try:
        with yt_dlp.YoutubeDL(wahl) as ydl:
            info = ydl.extract_info(adresse, download=True)
        geladen = [Path(d["filepath"]) for d in (info or {}).get("requested_downloads") or [] if d.get("filepath")]
        if not geladen or not geladen[0].is_file():
            raise HomePilotError("YouTube hat nichts geliefert.")
        quelle = geladen[0]
        # Bricht die Quelle mitten im Zuschneiden ab, hinterlässt ffmpeg
        # eine Datei aus ein paar hundert Bytes - ein Kopf ohne Bild. Für
        # yt-dlp ist das ein Erfolg; an der Wand wäre es Schwarz.
        if quelle.stat().st_size < MINDESTENS:
            raise HomePilotError(
                "Das Video kam nicht vollständig an (die Datei ist leer). Noch einmal versuchen."
            )
        if quelle.stat().st_size > beamer.MAX_LADEN:
            raise HomePilotError("Das Stück ist grösser als zwei Gigabyte - weniger Minuten wählen.")
        endung = quelle.suffix.lower() if quelle.suffix.lower() in (".mp4", ".webm", ".mov") else ".mp4"
        datei = f"{beamer.lade_name(str((info or {}).get('title') or 'youtube'))}-{secrets.token_hex(3)}{endung}"
        quelle.rename(ordner / datei)
        return datei
    except DownloadCancelled as err:
        raise HomePilotError("Abgebrochen.") from err
    except DownloadError as err:
        log.warning("Beamer: YouTube gab %s nicht heraus: %s", adresse, err)
        raise HomePilotError(beamer.youtube_absage(str(err))) from err
    finally:
        # Was halb geladen liegen blieb (auch die Einzelteile vor dem Zusammenfügen).
        for rest in ordner.glob(f"{marke}*"):
            try:
                rest.unlink()
            except OSError:
                pass


class _Stumm:
    """yt-dlp schreibt sonst jede Zeile ins Log des Hubs."""

    def debug(self, _text: str) -> None:
        pass

    def info(self, _text: str) -> None:
        pass

    def warning(self, text: str) -> None:
        log.info("yt-dlp: %s", text)

    def error(self, text: str) -> None:
        log.info("yt-dlp: %s", text)
