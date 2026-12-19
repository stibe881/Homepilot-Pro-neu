"""Live-Video: RTSP der Kamera → HLS für die App.

Kameras liefern RTSP(S) – das spielt keine App direkt ab. Umgepackt wird es
auf zwei Wegen, je nachdem, was auf dem Rechner läuft:

**mediamtx** (bevorzugt) beherrscht Low-Latency-HLS: Statt ganzer Häppchen
liefert es Bruchstücke von 200 Millisekunden, und der Player fragt blockierend
nach dem nächsten, statt in Intervallen zu pollen. Das drückt den Rückstand
von rund zwei Sekunden auf unter eine. Apple hat das Verfahren in iOS
eingebaut, hls.js im Browser kann es ebenfalls – die App braucht also nichts
Neues. mediamtx zieht den Kamerastrom erst, wenn jemand zuschaut.

**ffmpeg** ist der Rückfall, wenn mediamtx nicht läuft. Gleiches Ergebnis,
nur mit gewöhnlichem HLS und entsprechend mehr Rückstand.

In beiden Fällen geht die Wiedergabeliste durch den Hub: Er kennt die
Sichtbarkeitsregeln, und so bleibt es beim gewohnten Token statt eines
zweiten, ungeschützten Zugangs zum Videostrom.
"""

from __future__ import annotations

import asyncio
import logging
import re
import shutil
import tempfile
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

import aiohttp

log = logging.getLogger(__name__)

# ── ffmpeg-Rückfall ──────────────────────────────────────────────────────

SEGMENT_SECONDS = 1
LIST_SIZE = 6
# Ohne Abruf wird nach dieser Zeit abgeschaltet. Der Player holt sich
# laufend Häppchen; 30 Sekunden überstehen auch eine kurze Störung.
IDLE_SECONDS = 30
# So lange darf ffmpeg brauchen, bis die erste Wiedergabeliste dasteht.
START_TIMEOUT = 15

# ── mediamtx ─────────────────────────────────────────────────────────────

MEDIAMTX_API = "http://127.0.0.1:9997"
MEDIAMTX_HLS = "http://127.0.0.1:8888"
# Interner Publish-Port von mediamtx (nur 127.0.0.1, siehe Compose).
MEDIAMTX_RTSP = "rtsp://127.0.0.1:8554"
# Wie lange mediamtx die Kamera nach dem letzten Zuschauer noch hält.
ON_DEMAND_CLOSE = "20s"


#: Was ffmpeg *vor* dem `-i` mitbekommt, damit es sofort loslegt.
#:
#: Gemeldet als «bis der Livestrom kommt, dauert es lange». Der grösste
#: Posten daran ist die Kamera selbst: Protect sendet im «Smart Codec»
#: nur alle 4-8 Sekunden ein vollständiges Bild, und vorher lässt sich
#: nichts dekodieren. Der zweitgrösste war ffmpeg - es untersucht den
#: Eingang vor dem ersten Ausgabebild und nimmt sich dafür ohne Weisung
#: bis zu fünf Sekunden Zeit (``analyzeduration`` 5 s, ``probesize``
#: 5 MB). Bei einer RTSP-Kamera ist das verschenkt: Was drin ist, steht
#: schon in der SDP-Beschreibung der Verbindung, und den Ton werfen wir
#: ohnehin weg.
#:
#: Eine Sekunde und ein halbes Megabyte reichen dafür mit Reserve.
#: Kleiner wäre riskant - findet ffmpeg die Bildspur nicht, gibt es gar
#: kein Bild statt eines späten.
EINGANG_SCHNELL = (
    "-fflags nobuffer -flags low_delay -probesize 500000 -analyzeduration 1000000"
)


def publish_command(source: str, name: str) -> str:
    """ffmpeg-Aufruf, mit dem mediamtx die Kamera bei Bedarf anzapft.

    Zwei Eingriffe, beide mit Grund:

    ``-an`` wirft den Ton weg. Die App spielt Kamera-Ton ohnehin nicht ab –
    aber die Tonspuren ruinieren das Low-Latency-HLS: Ihre Frame-Längen
    (AAC ~21 ms, Opus 20 ms) gehen nie glatt in die Part-Dauer auf, die
    dadurch schwankt – und daran scheitern iOS-Player. Opus versteht Apples
    HLS zudem gar nicht.

    Neu codiert wird mit einem Keyframe pro Sekunde. Protect-Kameras senden
    nur alle 4–8 Sekunden ein vollständiges Bild («Smart Codec»), und HLS
    kann Segmente nur an Keyframes schneiden: Mit 8-Sekunden-Segmenten hängt
    Apples Player (3 Segmente hinter der Gegenwart) ~25 Sekunden zurück.
    Mit 1-Sekunden-Keyframes sind es ~3, im Browser unter einer. Der Preis
    ist CPU – aber nur, solange tatsächlich jemand zuschaut; ohne Zuschauer
    läuft gar nichts.
    """
    return (
        "ffmpeg -nostdin -loglevel error "
        f"-rtsp_transport tcp {EINGANG_SCHNELL} -i {source} "
        # 720p reicht für Handy und Panel – und kostet nur einen Bruchteil
        # der CPU von 1512p. Kommt der Encoder nicht nach, wächst sonst der
        # Rückstand, bis der Strom abreisst.
        "-vf scale=-2:720 "
        # Konstante 25 fps: Die Zeitstempel der Kameras zittern, und jedes
        # Zittern zwingt die Player zu Sicherheitspuffern. Gleichmässige
        # Stempel machen Segmente exakt 1,000 s lang.
        "-r 25 -fps_mode cfr "
        "-c:v libx264 -preset superfast -tune zerolatency "
        "-g 25 -keyint_min 25 -sc_threshold 0 -bf 0 "
        "-crf 23 -maxrate 2500k -bufsize 5M -pix_fmt yuv420p "
        "-an -strict experimental "
        f"-rtsp_transport tcp -f rtsp {MEDIAMTX_RTSP}/{name}"
    )
# Blockierende Anfragen nach dem nächsten Bruchstück dürfen dauern – genau
# davon lebt Low-Latency-HLS.
PROXY_TIMEOUT = 20

# Dateinamen, die die beiden Wege vergeben: seg00001.ts (ffmpeg),
# init.mp4 / segment3.mp4 / part7.mp4 / stream.m3u8 (mediamtx).
SEGMENT_NAME = re.compile(r"[A-Za-z0-9_-]+\.(ts|mp4|m4s|m3u8)")
# URI="…" in Kopfzeilen wie EXT-X-MAP, EXT-X-PART und EXT-X-PRELOAD-HINT.
URI_ATTRIBUTE = re.compile(r'URI="([^"]+)"')

# Die Low-Latency-Zutaten einer HLS-Liste. EXT-X-MAP gehört nicht dazu –
# ohne die Initialisierung spielt auch gewöhnliches fMP4-HLS nicht.
LL_TAGS = (
    "#EXT-X-PART:",
    "#EXT-X-PART-INF",
    "#EXT-X-PRELOAD-HINT",
    "#EXT-X-SERVER-CONTROL",
    "#EXT-X-RENDITION-REPORT",
)


#: Voreingestellter Rückstand für Apple-Player, in Sekunden. Er ist der
#: Preis für Zuverlässigkeit - und der grösste Einzelposten am Rückstand
#: auf iPhone und iPad, deshalb steht er hier und nicht mitten im Code.
START_RUECKSTAND = 2.0


def apple_player(user_agent: str) -> bool:
    """Fragt hier ein Apple-Player die Liste ab? (rein, testbar)

    AVPlayer meldet sich als «AppleCoreMedia» - in der App und im
    Vollbild von Safari. Safari selbst fragt die Liste manchmal auch
    direkt ab; Chrome und der Android-Browser tragen «Safari/» aus
    historischen Gründen ebenfalls im Namen und müssen deshalb ausdrücklich
    heraus.
    """
    agent = user_agent or ""
    if "AppleCoreMedia" in agent:
        return True
    return "Safari/" in agent and "Chrome" not in agent and "Android" not in agent


def apple_schnell(streaming: dict | None) -> bool:
    """Darf auch Apple die Low-Latency-Fassung bekommen? (rein, testbar)

    Aus gutem Grund abschaltbar und aus gutem Grund voreingestellt aus:
    Die Sperre entstand, als die Part-Dauern zitterten (Tonspur, wackelnde
    Zeitstempel der Kameras). Beides ist inzwischen behoben - der Strom
    wird mit fester Bildrate und ohne Ton neu codiert -, also *könnte*
    AVPlayer heute mitspielen. Beweisen lässt sich das nur am Gerät, und
    ein Fehlversuch heisst schwarzes Bild statt einer Sekunde weniger
    Rückstand. Deshalb: ausprobierbar, nicht aufgezwungen.

    **Ausprobiert, am 9. September 2026, im Haus in Zell.** Der Schalter
    stand eine Weile auf `true` - und das Vollbild einer Kamera blieb
    schwarz, während unten rot «Live» stand. Kein Fehler, kein Eintrag im
    Protokoll: AVPlayer steigt bei ungleichen Part-Dauern wortlos aus.
    Die feste Bildrate und der fehlende Ton reichen also nicht; es bleibt
    beim Herausnehmen für Apple. Wer es erneut versuchen will, tut das
    mit einem Gerät in der Hand und nicht auf gut Glück - und weiss
    jetzt, wonach es aussieht, wenn es scheitert.
    """
    return bool((streaming or {}).get("apple_low_latency", False))


def start_rueckstand(streaming: dict | None) -> float:
    """Wie weit hinter dem Live-Rand Apple einsteigen soll (rein, testbar).

    Kleiner heisst näher an der Gegenwart und anfälliger fürs Stocken:
    Wer zu knapp einsteigt, wartet bei jeder Netzdelle auf das nächste
    Häppchen. Unter einer halben Sekunde lässt der Hub deshalb nicht zu,
    und Unlesbares fällt auf die Voreinstellung zurück statt den Strom
    zu zerlegen.
    """
    wert = (streaming or {}).get("start_offset", START_RUECKSTAND)
    try:
        sekunden = float(wert)
    except (TypeError, ValueError):
        return START_RUECKSTAND
    return max(0.5, min(10.0, sekunden))


def ohne_luecken(text: str) -> str:
    """Führende Lücken-Häppchen aus der Wiedergabeliste nehmen (rein, testbar).

    Gemessen im Haus, 9. September 2026, als eine Kamera im Vollbild
    schwarz blieb. Die Liste sah beim Anlaufen so aus::

        #EXT-X-MEDIA-SEQUENCE:1
        #EXT-X-MAP:URI="…_init.mp4"
        #EXT-X-GAP
        #EXTINF:1.00000,
        gap.mp4            ← sechsmal
        #EXTINF:1.00000,
        …_seg7.mp4         ← das einzige echte, 195 KB

    mediamtx füllt ein frisches Fenster mit Platzhaltern auf, damit die
    Nummerierung stimmt. ``gap.mp4`` gibt es nicht, und das ist richtig
    so: ``#EXT-X-GAP`` heisst «diesen Eintrag nicht laden».

    Nur nützt das dem Player wenig, wenn er *dort* einsteigen soll. Für
    Apple nehmen wir die Bruchstücke heraus und setzen
    ``EXT-X-START:TIME-OFFSET=-2`` - zwei Sekunden hinter dem Live-Rand,
    und genau dort liegen beim Anlaufen die Löcher. Der Player setzt die
    Nadel ins Leere und bleibt stehen: schwarz, ohne Fehler, ohne
    Protokolleintrag. Sechs Sekunden später sind die Lücken aus dem
    Fenster gerutscht - erlebt hat man dann längst «die Kamera ist
    kaputt».

    Deshalb: Was *vor* dem ersten echten Häppchen liegt, fliegt raus, und
    ``EXT-X-MEDIA-SEQUENCE`` zählt um so viel weiter. Nur führende, und
    nur bis zum ersten echten - eine Lücke *mitten* in der Liste ist
    eine echte Lücke in der Aufnahme, und die zu verschweigen hiesse,
    dem Player eine lückenlose Zeit vorzugaukeln.

    Besteht die Liste ausschliesslich aus Lücken, bleibt sie, wie sie
    ist: Der Strom hat dann noch gar kein Bild, und eine leere Liste
    wäre keine bessere Auskunft.
    """
    ergebnis: list[str] = []
    puffer: list[str] = []
    weggelassen = 0
    echtes = False
    for zeile in text.splitlines():
        # Diese beiden Zeilen gehören zum nächsten Häppchen und
        # entscheiden mit, ob es eines ist.
        if zeile.startswith(("#EXT-X-GAP", "#EXTINF")):
            puffer.append(zeile)
            continue
        if zeile.startswith("#") or not zeile.strip():
            ergebnis.extend(puffer)
            puffer = []
            ergebnis.append(zeile)
            continue
        # Eine Adresse: Hier endet ein Häppchen.
        luecke = any(z.startswith("#EXT-X-GAP") for z in puffer)
        if luecke and not echtes:
            weggelassen += 1
            puffer = []
            continue
        echtes = echtes or not luecke
        ergebnis.extend(puffer)
        puffer = []
        ergebnis.append(zeile)
    ergebnis.extend(puffer)
    if weggelassen == 0 or not echtes:
        return text

    gezaehlt: list[str] = []
    for zeile in ergebnis:
        if zeile.startswith("#EXT-X-MEDIA-SEQUENCE:"):
            try:
                nummer = int(zeile.split(":", 1)[1].strip())
            except ValueError:
                gezaehlt.append(zeile)
                continue
            # Ohne dieses Weiterzählen hielte der Player die verbliebenen
            # Häppchen für die weggelassenen und lüde sie beim nächsten
            # Abruf ein zweites Mal.
            gezaehlt.append(f"#EXT-X-MEDIA-SEQUENCE:{nummer + weggelassen}")
        else:
            gezaehlt.append(zeile)
    return "\n".join(gezaehlt) + "\n"


#: Wie lange die erste Wiedergabeliste warten darf, bis der Strom wirklich
#: ein Bild hat, und in welchem Takt dabei nachgesehen wird.
#:
#: Gemeldet als «im Browser bleibt es schwarz, auf dem Handy geht es -
#: und danach geht es auch im Browser». Genau das ist der Unterschied
#: zwischen einem geduldigen und einem ungeduldigen Player: mediamtx
#: zapft die Kamera erst an, wenn jemand zusieht, und eine Protect-Kamera
#: braucht bis zum ersten vollständigen Bild vier bis acht Sekunden. So
#: lange besteht die Liste nur aus Platzhaltern. AVPlayer fragt in dieser
#: Zeit einfach weiter - deshalb kommt auf dem Telefon nach drei bis fünf
#: Sekunden ein Bild. hls.js hängt sich an die leere Liste und bleibt
#: stehen, ohne Fehler und ohne Bild. Wer danach den Browser neu lud,
#: sah es: Der Strom lief ja inzwischen.
#:
#: Also wartet der Hub, statt eine Liste ohne Bilder herauszugeben. Er
#: weiss als Einziger, dass der Strom gerade anläuft.
BILD_FRIST = 10.0
BILD_TAKT = 0.3


def hat_echtes_haeppchen(text: str) -> bool:
    """Steht in dieser Wiedergabeliste ein Häppchen, das es gibt? (rein, testbar)

    Ein Platzhalter (``#EXT-X-GAP``) zählt nicht: Er heisst ausdrücklich
    «diesen Eintrag nicht laden». Eine Liste, die nur daraus besteht, ist
    für einen Player wertlos - er hat nichts zu holen und zeigt schwarz.
    """
    luecke = False
    for zeile in text.splitlines():
        if zeile.startswith("#EXT-X-GAP"):
            luecke = True
            continue
        if zeile.startswith("#") or not zeile.strip():
            continue
        # Eine Adresse: Hier endet ein Häppchen.
        if not luecke:
            return True
        luecke = False
    return False


def strip_low_latency(text: str, rueckstand: float = START_RUECKSTAND) -> str:
    """Macht aus einer Low-Latency-Liste gewöhnliches HLS (rein, testbar).

    Apple-Player verlangen, dass alle Bruchstücke exakt die angekündigte
    Länge haben – die Zeitstempel der Protect-Kameras zittern aber um ±1 ms,
    womit die Part-Dauer nie konstant ist und AVPlayer aussteigt. Ohne die
    Part-Zeilen spielt derselbe Strom als gewöhnliches HLS mit ganzen
    Sekunden-Häppchen: zwei, drei Sekunden Rückstand statt unter einer,
    dafür zuverlässig. Browser bekommen weiterhin die schnelle Fassung.

    EXT-X-START sagt dem Player zusätzlich, nahe der Gegenwart einzusteigen –
    ohne die Zeile hält sich AVPlayer standardmässig drei ganze Segmente
    hinter dem Live-Rand.
    """
    lines = [line for line in text.splitlines() if not line.startswith(LL_TAGS)]
    if lines and lines[0].startswith("#EXTM3U") and not any(
        line.startswith("#EXT-X-START") for line in lines
    ):
        lines.insert(1, f"#EXT-X-START:TIME-OFFSET=-{rueckstand:g}")
    return "\n".join(lines) + "\n"


class StreamError(RuntimeError):
    """Der Strom liess sich nicht starten – mit erklärendem Text."""


@dataclass
class Target:
    """Woher die Wiedergabeliste kommt: aus einer Datei oder von mediamtx."""

    path: Path | None = None
    url: str | None = None


def ffmpeg_command(source: str, directory: Path) -> list[str]:
    """Der Aufruf, der aus RTSP eine HLS-Wiedergabeliste macht (rein, testbar).

    ``-c copy`` heisst: Bild und Ton werden nur umgepackt, nicht neu
    berechnet. Das hält einen Mini-PC auch bei mehreren Kameras kühl.
    """
    return [
        "ffmpeg",
        "-nostdin",
        "-loglevel", "error",
        # TCP statt UDP: über WLAN gehen sonst Pakete verloren und das Bild
        # zerfällt in Blöcke.
        "-rtsp_transport", "tcp",
        # Nicht erst eine Sekunde lang zuschauen, bevor es losgeht -
        # siehe EINGANG_SCHNELL.
        *EINGANG_SCHNELL.split(),
        "-i", source,
        "-c", "copy",
        "-f", "hls",
        "-hls_time", str(SEGMENT_SECONDS),
        "-hls_list_size", str(LIST_SIZE),
        # delete_segments: alte Häppchen wegräumen, sonst läuft die Platte
        # voll. omit_endlist: der Player weiss, dass es weitergeht.
        "-hls_flags", "delete_segments+omit_endlist+independent_segments",
        "-hls_segment_type", "mpegts",
        "-hls_segment_filename", str(directory / "seg%05d.ts"),
        str(directory / "index.m3u8"),
    ]


def is_available() -> bool:
    """Ist ffmpeg installiert?"""
    return shutil.which("ffmpeg") is not None


# ── Kurzer Mitschnitt ────────────────────────────────────────────────────

# Acht Sekunden: lang genug, um zu sehen, in welche Richtung jemand ging,
# kurz genug, dass die Datei ein paar hundert Kilobyte bleibt.
CLIP_SECONDS = 8
# Reissleine, falls ffmpeg an einer stummen Kamera hängen bleibt.
CLIP_TIMEOUT = 30


def clip_command(source: str, target: Path, seconds: int = CLIP_SECONDS) -> list[str]:
    """Der Aufruf, der ein paar Sekunden RTSP in eine MP4-Datei legt
    (rein, testbar).

    ``-c copy`` auch hier: Ein Mini-PC soll beim Alarm nicht mit dem
    Umrechnen von Video beschäftigt sein. ``+faststart`` schiebt die
    Sprungtabelle an den Anfang – sonst muss ein Player erst die ganze
    Datei geladen haben, bevor er losspielt.
    """
    return [
        "ffmpeg",
        "-nostdin",
        "-loglevel", "error",
        "-rtsp_transport", "tcp",
        "-i", source,
        "-t", str(int(seconds)),
        "-c", "copy",
        "-movflags", "+faststart",
        "-y",
        str(target),
    ]


async def record_clip(source: str, seconds: int = CLIP_SECONDS) -> bytes | None:
    """Ein paar Sekunden mitschneiden – oder ``None``, wenn es nicht klappt.

    Jeder Fehlschlag endet still: Ein Alarm darf nicht daran scheitern,
    dass ffmpeg fehlt oder die Kamera schweigt.
    """
    if not is_available():
        log.info("Kein ffmpeg – Alarm ohne Mitschnitt")
        return None
    with tempfile.TemporaryDirectory(prefix="homepilot-clip-") as folder:
        target = Path(folder) / "clip.mp4"
        try:
            process = await asyncio.create_subprocess_exec(
                *clip_command(source, target, seconds),
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                _, error = await asyncio.wait_for(
                    process.communicate(), timeout=seconds + CLIP_TIMEOUT
                )
            except TimeoutError:
                process.kill()
                log.warning("Mitschnitt abgebrochen: ffmpeg antwortet nicht")
                return None
            if process.returncode != 0:
                log.warning(
                    "Mitschnitt fehlgeschlagen: %s",
                    (error or b"").decode("utf-8", "replace")[:200],
                )
                return None
            return target.read_bytes() if target.exists() else None
        except Exception as err:
            log.warning("Mitschnitt fehlgeschlagen: %s", err)
            return None


def path_name(entity_id: str) -> str:
    """Entitäts-ID → Pfadname in mediamtx (rein, testbar).

    mediamtx erlaubt in Pfadnamen keine Punkte, die Entitäts-IDs haben aber
    welche (``unifi_protect.eingang``).
    """
    return re.sub(r"[^A-Za-z0-9_-]", "_", entity_id)


def rewrite_playlist(text: str, prefix: str, token: str | None) -> str:
    """Schreibt alle Adressen einer Wiedergabeliste auf den Hub um.

    Ein Videoplayer schickt beim Abarbeiten der Liste keine eigenen
    Kopfzeilen mit – das Token muss deshalb in jeder Adresse stehen. Bei
    Low-Latency-HLS stecken Adressen nicht nur in eigenen Zeilen, sondern
    auch in Kopfzeilen als ``URI="…"`` (Bruchstücke und Vorab-Hinweise).
    """

    def rewrite(uri: str) -> str:
        if "://" in uri or uri.startswith("/"):
            return uri  # fremde Adresse: unangetastet lassen
        name, _, query = uri.partition("?")
        # Vorhandene token-Parameter fliegen raus (mediamtx reicht die Query
        # durch – sonst stünde das Token doppelt), und das eine angehängte
        # wird URL-kodiert: Tokens enthalten '+', '/' und '=', und ein rohes
        # '+' wird beim nächsten Abruf als Leerzeichen gelesen → 401.
        parts = [
            part
            for part in query.split("&")
            if part and not part.startswith("token=")
        ]
        if token:
            parts.append("token=" + urllib.parse.quote(token, safe=""))
        suffix = "?" + "&".join(parts) if parts else ""
        return f"{prefix}{name}{suffix}"

    lines = []
    for line in text.splitlines():
        if line.startswith("#"):
            lines.append(
                URI_ATTRIBUTE.sub(lambda m: f'URI="{rewrite(m.group(1))}"', line)
            )
        elif line.strip():
            lines.append(rewrite(line))
        else:
            lines.append(line)
    return "\n".join(lines) + "\n"


class _Stream:
    def __init__(self, source: str, directory: Path) -> None:
        self.source = source
        self.directory = directory
        self.process: asyncio.subprocess.Process | None = None
        self.last_access = 0.0

    @property
    def playlist(self) -> Path:
        return self.directory / "index.m3u8"


class StreamManager:
    """Sorgt dafür, dass zu jeder angeschauten Kamera ein Strom läuft."""

    def __init__(
        self,
        api_url: str = MEDIAMTX_API,
        hls_url: str = MEDIAMTX_HLS,
        idle_seconds: float = IDLE_SECONDS,
    ) -> None:
        self._api = api_url.rstrip("/")
        self._hls = hls_url.rstrip("/")
        self._streams: dict[str, _Stream] = {}
        self._idle = idle_seconds
        self._lock = asyncio.Lock()
        self._reaper: asyncio.Task | None = None
        self._session: aiohttp.ClientSession | None = None
        # None = noch nicht nachgesehen, ob mediamtx läuft. Ein «läuft
        # nicht» wird regelmässig neu geprüft – der Container kann auch
        # nach dem Hub starten oder sich später erholen.
        self._mediamtx: bool | None = None
        self._mediamtx_checked = 0.0
        # Bereits in mediamtx eingerichtete Pfade: Name → Quelle
        self._paths: dict[str, str] = {}

    # ── Gemeinsamer Einstieg ──────────────────────────────────────────────

    async def playlist(self, entity_id: str, source: str) -> Target:
        """Wiedergabeliste einer Kamera – startet den Strom bei Bedarf."""
        if await self._use_mediamtx():
            name = await self._ensure_path(entity_id, source)
            return Target(url=f"{self._hls}/{name}/index.m3u8")
        return Target(path=await self._ffmpeg_playlist(entity_id, source))

    async def locate(self, entity_id: str, name: str) -> Target:
        """Adresse eines einzelnen Häppchens oder einer Unterliste."""
        if await self._use_mediamtx():
            return Target(url=f"{self._hls}/{path_name(entity_id)}/{name}")
        directory = self.directory(entity_id)
        if directory is None:
            raise StreamError("Kein laufendes Live-Bild")
        self.touch(entity_id)
        return Target(path=directory / name)

    async def fetch(self, target: Target, query: str = "") -> tuple[bytes, str]:
        """Holt Inhalt und Medientyp von mediamtx."""
        session = await self._http()
        url = f"{target.url}?{query}" if query else target.url
        try:
            async with session.get(
                str(url), timeout=aiohttp.ClientTimeout(total=PROXY_TIMEOUT)
            ) as response:
                if response.status >= 400:
                    raise StreamError(
                        f"mediamtx antwortet mit {response.status} – "
                        "liefert die Kamera gerade kein Bild?"
                    )
                return await response.read(), response.headers.get(
                    "content-type", "application/octet-stream"
                )
        except TimeoutError as err:
            raise StreamError("mediamtx antwortet nicht") from err
        except aiohttp.ClientError as err:
            raise StreamError(f"mediamtx nicht erreichbar: {err}") from err

    # ── mediamtx ──────────────────────────────────────────────────────────

    async def _http(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def _use_mediamtx(self) -> bool:
        """Läuft mediamtx? Ja bleibt gemerkt, Nein wird nach 60s neu geprüft."""
        now = asyncio.get_running_loop().time()
        if self._mediamtx or (
            self._mediamtx is False and now - self._mediamtx_checked < 60
        ):
            return bool(self._mediamtx)
        was = self._mediamtx
        self._mediamtx_checked = now
        session = await self._http()
        try:
            async with session.get(
                f"{self._api}/v3/config/global/get",
                timeout=aiohttp.ClientTimeout(total=3),
            ) as response:
                self._mediamtx = response.status < 400
        except (TimeoutError, aiohttp.ClientError, OSError):
            self._mediamtx = False
        if self._mediamtx != was:
            log.info(
                "Live-Bild über %s",
                "mediamtx (Low-Latency-HLS)" if self._mediamtx else "ffmpeg (HLS)",
            )
        # Hier ist der Wert immer gesetzt (Antwort oder Fehler); «bool()» sagt
        # das auch der Typprüfung, die ein Feld «bool | None» sonst bemängelt.
        return bool(self._mediamtx)

    async def _ensure_path(self, entity_id: str, source: str) -> str:
        """Legt den Pfad in mediamtx an – oder zieht ihn nach, wenn sich die
        Kamera-Adresse geändert hat."""
        name = path_name(entity_id)
        if self._paths.get(name) == source:
            return name
        session = await self._http()
        body = {
            # Erst starten, wenn jemand zuschaut – und kurz danach wieder
            # loslassen. Sonst läuft der Kamerastrom rund um die Uhr.
            "runOnDemand": publish_command(source, name),
            "runOnDemandRestart": True,
            "runOnDemandCloseAfter": ON_DEMAND_CLOSE,
        }
        exists = name in self._paths
        # replace statt patch: Nach einem Hub-Neustart darf keine alte
        # Pfad-Konfiguration (z.B. ein früheres 'source') übrig bleiben.
        verb = "replace" if exists else "add"
        try:
            async with session.post(
                f"{self._api}/v3/config/paths/{verb}/{name}",
                json=body,
                timeout=aiohttp.ClientTimeout(total=5),
            ) as response:
                if response.status >= 400 and not exists:
                    # Schon vorhanden (z.B. nach einem Neustart des Hubs):
                    # dann ersetzen statt scheitern.
                    async with session.post(
                        f"{self._api}/v3/config/paths/replace/{name}",
                        json=body,
                        timeout=aiohttp.ClientTimeout(total=5),
                    ) as retry:
                        if retry.status >= 400:
                            raise StreamError(
                                f"mediamtx lehnt den Pfad ab ({retry.status})"
                            )
        except aiohttp.ClientError as err:
            raise StreamError(f"mediamtx nicht erreichbar: {err}") from err
        self._paths[name] = source
        return name

    # ── ffmpeg ────────────────────────────────────────────────────────────

    async def _ffmpeg_playlist(self, entity_id: str, source: str) -> Path:
        if not is_available():
            raise StreamError(
                "Weder mediamtx noch ffmpeg vorhanden – ohne eines von beiden "
                "gibt es kein Live-Bild. Hub neu bauen (deploy/rebuild-hub.sh)."
            )
        async with self._lock:
            stream = self._streams.get(entity_id)
            # Wechselt die Adresse (andere Qualität, neue Kamera), muss der
            # alte Prozess weg – sonst liefe er ins Leere weiter.
            if stream is not None and stream.source != source:
                await self._stop(entity_id)
                stream = None
            if (
                stream is None
                or stream.process is None
                or stream.process.returncode is not None
            ):
                stream = await self._start(entity_id, source)
            self.touch(entity_id)
        await self._wait_for_playlist(stream)
        return stream.playlist

    def touch(self, entity_id: str) -> None:
        """Merkt sich, dass gerade jemand zuschaut."""
        stream = self._streams.get(entity_id)
        if stream is not None:
            stream.last_access = asyncio.get_running_loop().time()

    def directory(self, entity_id: str) -> Path | None:
        stream = self._streams.get(entity_id)
        return stream.directory if stream else None

    async def _start(self, entity_id: str, source: str) -> _Stream:
        directory = Path(tempfile.mkdtemp(prefix="homepilot-stream-"))
        stream = _Stream(source, directory)
        try:
            stream.process = await asyncio.create_subprocess_exec(
                *ffmpeg_command(source, directory),
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError as err:
            shutil.rmtree(directory, ignore_errors=True)
            raise StreamError("ffmpeg liess sich nicht starten") from err
        self._streams[entity_id] = stream
        log.info("Live-Bild für %s gestartet", entity_id)
        if self._reaper is None or self._reaper.done():
            self._reaper = asyncio.create_task(self._reap_loop())
        return stream

    async def _wait_for_playlist(self, stream: _Stream) -> None:
        """Wartet, bis ffmpeg die erste Wiedergabeliste geschrieben hat."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + START_TIMEOUT
        while loop.time() < deadline:
            if stream.playlist.exists() and stream.playlist.stat().st_size > 0:
                return
            if stream.process is not None and stream.process.returncode is not None:
                raise StreamError(await self._describe_failure(stream))
            await asyncio.sleep(0.25)
        raise StreamError("Kamera liefert kein Bild (Zeitüberschreitung)")

    async def _describe_failure(self, stream: _Stream) -> str:
        """Die Meldung von ffmpeg weiterreichen statt sie zu verschlucken."""
        message = ""
        if stream.process is not None and stream.process.stderr is not None:
            try:
                data = await asyncio.wait_for(stream.process.stderr.read(400), timeout=2)
                message = data.decode("utf-8", "replace").strip().replace("\n", " ")
            except (TimeoutError, ValueError):
                pass
        return f"Kamerastrom abgebrochen: {message}" if message else "Kamerastrom abgebrochen"

    async def _reap_loop(self) -> None:
        while self._streams:
            await asyncio.sleep(5)
            now = asyncio.get_running_loop().time()
            for entity_id, stream in list(self._streams.items()):
                if now - stream.last_access > self._idle:
                    log.info("Live-Bild für %s beendet (niemand schaut zu)", entity_id)
                    async with self._lock:
                        await self._stop(entity_id)

    async def _stop(self, entity_id: str) -> None:
        stream = self._streams.pop(entity_id, None)
        if stream is None:
            return
        process = stream.process
        if process is not None and process.returncode is None:
            process.terminate()
            try:
                await asyncio.wait_for(process.wait(), timeout=5)
            except TimeoutError:
                process.kill()
        shutil.rmtree(stream.directory, ignore_errors=True)

    async def stop_all(self) -> None:
        if self._reaper is not None:
            self._reaper.cancel()
            self._reaper = None
        for entity_id in list(self._streams):
            await self._stop(entity_id)
        if self._session is not None and not self._session.closed:
            await self._session.close()
        self._session = None
