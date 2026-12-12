"""Durchsagen: Text zu Sprache auf die Cast-Boxen.

Ausgelagert aus dem API-Endpunkt, damit auch Abläufe durchsagen können
(«Es hat geklingelt», «Waschmaschine ist fertig»). Der Endpunkt und die
Ablauf-Aktion teilen sich denselben Weg: Text → MP3 (gTTS) → kurzlebige
Adresse im Schnappschuss-Speicher → play_url auf die Boxen.

Die Basis-Adresse merkt sich der Hub von den Anfragen der App: Dieselbe
Adresse, unter der die App den Hub erreicht, erreichen im Normalfall
auch die Lautsprecher. Gespeichert wird sie mit, damit ein Ablauf auch
direkt nach einem Neustart durchsagen kann. Gelernt wird sie nur vom
Besitzer und nur, wenn sie eine Heimnetz-Adresse oder die eingestellte
ist (`adresse_lernen`) - der Host-Kopf einer Anfrage ist Eingabe des
Absenders und bestimmt nicht, wohin die Boxen später greifen.

gTTS braucht Internet - und «Es hat geklingelt» soll auch durchkommen,
wenn die Leitung gerade tot ist. Deshalb wandert jedes erzeugte MP3 in
einen kleinen Vorrat auf der Platte; ein schon einmal gesprochener Satz
kommt von dort, mit oder ohne Netz. Die immergleichen Ablauf-Durchsagen
liegen so nach dem ersten Mal dauerhaft bereit.

Wahlweise spricht statt gTTS **Piper**, lokal auf dem Hub: bessere
Stimme, kein Netz, keine Wolke. In der config.yaml:

  speech:
    engine: piper
    voice: /config/de_DE-thorsten-medium.onnx

Das Stimmmodell (samt .onnx.json daneben) gibt es frei bei
https://github.com/rhasspy/piper - einmal herunterladen, neben die
config legen, fertig. Piper liefert WAV; die Boxen spielen es über
play_url genauso. Fehlt Piper oder die Stimme, fällt die Durchsage auf
gTTS zurück und sagt es einmal im Log - eine stumme Box wäre die
schlechtere Antwort.
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import ipaddress
import logging
from contextlib import nullcontext
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

from .errors import HomePilotError
from .source import as_source

if TYPE_CHECKING:
    from .hub import Hub

log = logging.getLogger(__name__)

MAX_TEXT = 200

# Lautstärke einer Durchsage, wenn niemand eine nennt - in Prozent.
DURCHSAGE_VOLUME = 70

# So viele gesprochene Sätze bleiben im Vorrat. Ein MP3 sind ~20-50 KB;
# die Standardsätze eines Haushalts sind eine Handvoll.
CACHE_LIMIT = 40


def cache_dir(hub: Hub) -> Path | None:
    """Wo der Vorrat liegt: neben der Datendatei. Ohne sie (Tests, Demo
    im Speicher) auch kein Vorrat."""
    if not hub.config.data_file:
        return None
    return Path(hub.config.data_file).parent / "say-cache"


def cache_file(folder: Path, text: str) -> Path:
    """Die Datei zu einem Satz (rein, testbar). Der Name ist ein Hash -
    Umlaute, Länge und Schrägstriche im Text gehen ihn nichts an."""
    key = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
    return folder / f"{key}.mp3"


def cached_audio(folder: Path, text: str) -> bytes | None:
    """Den Satz aus dem Vorrat holen, wenn er da ist."""
    try:
        return cache_file(folder, text).read_bytes()
    except OSError:
        return None


def store_audio(folder: Path, text: str, audio: bytes) -> None:
    """Den Satz in den Vorrat legen - still bei jedem Fehler: Der Vorrat
    ist eine Zugabe, keine Voraussetzung fürs Durchsagen."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
        cache_file(folder, text).write_bytes(audio)
        # Die ältesten hinauswerfen, wenn es zu viele werden.
        files = sorted(folder.glob("*.mp3"), key=lambda f: f.stat().st_mtime)
        for stale in files[: max(0, len(files) - CACHE_LIMIT)]:
            stale.unlink(missing_ok=True)
    except OSError as err:
        log.debug("Durchsage-Vorrat nicht schreibbar: %s", err)


# Namen, die nur im Heimnetz auflösen.
LOKALE_ENDUNGEN = (".local", ".lan", ".home.arpa", ".internal", ".localdomain", ".fritz.box")

# Einzelne Wörter ohne Domäne gelten nur aus dieser Liste (und der eigene
# Rechnername). Früher galt *jedes* Wort ohne Punkt als lokal - mit der
# Begründung, es habe «keine Domäne, die einem Fremden gehören könnte». Das
# stimmt nicht: Wurzelnamen wie `ai` lösen im Internet auf, und die Schreibweisen
# `134744072` und `0x08080808` liest ein Browser als 8.8.8.8. Wer den Hub
# unter einem anderen Namen erreicht, stellt `push.public_url` ein.
LOKALE_NAMEN = frozenset({"homepilot", "homepilot-hub", "hub", "raspberrypi"})

# Der Adressraum, den Tailscale und andere VPNs benutzen (RFC 6598) - für
# Python weder «privat» noch «öffentlich», für den Hub zuhause.
_VPN_ADRESSEN = ipaddress.ip_network("100.64.0.0/10")

# `push.public_url` allein genügt dem Hub nicht: Er lernt seine Adresse nur aus
# einer Anfrage des Besitzers (`adresse_lernen`), und eingestellte Adresse heisst
# nur, dass sie dabei als gültig gilt. Wer den Hub über einen öffentlichen Namen
# erreicht, stellt ihn ein *und* öffnet die App einmal als Besitzer darunter.
ADRESSE_UNBEKANNT = (
    "Die Hub-Adresse ist noch unbekannt - einmal die App als Besitzer im "
    "Heimnetz öffnen, dann kennt der Hub sie. Wer den Hub nur über einen "
    "öffentlichen Namen (DynDNS, MagicDNS) erreicht, trägt ihn als "
    "push.public_url in die config.yaml ein und öffnet die App einmal als "
    "Besitzer unter diesem Namen."
)


def _eigener_name() -> str:
    """Der Rechnername dieses Hubs, kleingeschrieben - leer, wenn unbekannt."""
    import socket

    try:
        return socket.gethostname().lower().strip()
    except OSError:
        return ""


def adresse_lernbar(url: str, public_url: str = "", *, loopback: bool = False) -> bool:
    """Darf der Hub sich diese Adresse als *seine* merken? (rein, testbar)

    Die Boxen laden die Durchsage unter dieser Adresse. Sie kam bisher aus
    dem Host-Kopf jeder Anfrage - und den schreibt der Absender selbst:
    Ein Gast mit Token schickte `Host: evil.example`, und von da an holten
    Alarm, Klingelton und Heimgruss ihren Ton von dort (gemessen, Punkt
    783). Darum gilt nur noch:

    - die in der config.yaml eingestellte Adresse (`push.public_url`), oder
    - eine Adresse im Heimnetz: private und VPN-Adressen, `.local` und
      Verwandte, ein paar feste Einzelnamen (`LOKALE_NAMEN`) und der
      Rechnername des Hubs.

    Alles andere - ein fremder Name, ein beliebiges Einzelwort, eine
    öffentliche IP, Zugangsdaten in der Adresse, ein anderes Schema als
    http(s) - merkt sich der Hub nicht. Auch nicht `localhost` und
    Link-Local (169.254.x.x, fe80::): Keine Box erreicht den Hub unter
    seiner Schleifenadresse, und wer sie lernte, überschriebe eine gute
    Adresse, sobald der Besitzer die App über `localhost` öffnet. Nur das
    Lesen einer schon gemerkten Adresse lässt die Schleife durch
    (`loopback=True`): So rechnen Tests und Entwicklungsaufbauten, in denen
    die Boxen auf demselben Rechner laufen."""
    try:
        teile = urlsplit(str(url or "").strip())
        host = (teile.hostname or "").lower().rstrip(".")
        teile.port  # noqa: B018 - prüft nur, dass die Portangabe eine Zahl ist
    except ValueError:
        return False
    if teile.scheme not in ("http", "https") or not host:
        return False
    if teile.username is not None or teile.password is not None:
        return False
    try:
        eingestellt = (urlsplit(str(public_url or "").strip()).hostname or "").lower().rstrip(".")
    except ValueError:
        eingestellt = ""
    if eingestellt and host == eingestellt:
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        if "." not in host:
            return host in LOKALE_NAMEN or (bool(_eigener_name()) and host == _eigener_name())
        return host.endswith(LOKALE_ENDUNGEN)
    if ip.is_unspecified or ip.is_multicast or ip.is_link_local:
        return False
    if ip.is_loopback:
        return loopback
    return ip.is_private or (ip.version == 4 and ip in _VPN_ADRESSEN)


def _eingestellte_adresse(hub: Hub) -> str:
    return str((getattr(hub.config, "push", None) or {}).get("public_url") or "")


# Adressen, über die base_url schon geklagt hat.
_GEWARNT: set[str] = set()


def base_url(hub: Hub) -> str | None:
    """Die gemerkte Hub-Adresse - oder None, wenn noch keine App vorbeikam.

    Auch beim Lesen geprüft: In der Datendatei kann von früher eine Adresse
    stehen, die ein Fremder über den Host-Kopf eingeschleust hat. Sie gilt
    nicht mehr - und sobald der Besitzer die App im Heimnetz öffnet, steht
    wieder eine echte da."""
    eingestellt = _eingestellte_adresse(hub)
    for entry in hub.data.get("hub_base"):
        if isinstance(entry, dict) and entry.get("url"):
            adresse = str(entry["url"]).rstrip("/")
            if adresse_lernbar(adresse, eingestellt, loopback=True):
                return adresse
            # Einmal je Adresse: Dieser Weg läuft bei jeder Durchsage, jedem
            # Klingelton und jedem Timer - eine Zeile je Aufruf füllte das Log.
            if adresse not in _GEWARNT:
                _GEWARNT.add(adresse)
                log.warning(
                    "Gemerkte Hub-Adresse %r gilt nicht (weder Heimnetz noch "
                    "push.public_url) - sie wird nicht benutzt. Öffnet der "
                    "Besitzer die App im Heimnetz, steht danach eine gültige "
                    "da; wer den Hub nur über einen öffentlichen Namen "
                    "erreicht, setzt push.public_url.",
                    adresse[:120],
                )
            return None
    return None


def remember_base(hub: Hub, url: str) -> None:
    """Die Adresse festhalten (nur bei Änderung - sonst schriebe jede
    Anfrage die Datendatei neu).

    Roh und ohne Prüfung: Wer aus einer *Anfrage* lernt, geht über
    `adresse_lernen`."""
    cleaned = str(url).rstrip("/")
    if not cleaned or base_url(hub) == cleaned:
        return
    hub.data.set("hub_base", [{"url": cleaned}])


def adresse_rang(url: str, public_url: str = "") -> int:
    """Wie gut erreichen die Boxen den Hub unter dieser Adresse? (rein, testbar)

    3: eine Heimnetz-Adresse (privat, `.local`, Rechnername) - dort stehen
    die Boxen auch. 2: die in der config.yaml eingestellte Adresse. 1: eine
    VPN-Adresse (Tailscale, 100.64.0.0/10) - der Besitzer erreicht den Hub
    darüber von unterwegs, die Boxen zuhause nicht.

    Gelernt wird nie etwas Schlechteres, als schon gemerkt ist: Öffnet der
    Besitzer die App unterwegs über Tailscale, soll danach nicht eine Adresse
    in der Datendatei stehen, die kein Lautsprecher erreicht - Klingelton,
    Heimgruss und der Countdown der Alarmanlage blieben still, bis zu Hause
    wieder jemand die App öffnet (gemessen: LAN, VPN, LAN, VPN schrieb viermal)."""
    try:
        host = (urlsplit(str(url or "").strip()).hostname or "").lower().rstrip(".")
        eingestellt = (urlsplit(str(public_url or "").strip()).hostname or "").lower().rstrip(".")
    except ValueError:
        return 0
    if eingestellt and host == eingestellt:
        return 2
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return 3
    return 1 if ip.version == 4 and ip in _VPN_ADRESSEN else 3


def adresse_lernen(hub: Hub, user: Any, url: str) -> bool:
    """Die Adresse aus einer App-Anfrage merken - wenn sie taugt, die Person
    dazu berechtigt ist und sie nicht schlechter ist als die gemerkte.
    Gibt zurück, ob sie jetzt gemerkt ist.

    Nur der Besitzer, kein Probierkonto: Die Adresse gilt für alles, was der
    Hub später von sich aus ansagt, und das ist keine Sache jedes Kontos,
    das ein Token hat. Dazu muss die Adresse selbst taugen
    (`adresse_lernbar`) und darf nicht tiefer stehen als die gemerkte
    (`adresse_rang`: Heimnetz vor eingestellter Adresse vor VPN)."""
    if user is None or getattr(user, "sandbox", False) or not user.can("edit_config"):
        return False
    eingestellt = _eingestellte_adresse(hub)
    if not adresse_lernbar(url, eingestellt):
        return False
    bisher = base_url(hub)
    if bisher and adresse_rang(url, eingestellt) < adresse_rang(bisher, eingestellt):
        return False
    remember_base(hub, url)
    return True


def adresse_der_anfrage(hub: Hub, url: str) -> str | None:
    """Unter welcher Adresse holen die Boxen den Ton *dieser* Durchsage?
    (rein genug)

    Die der Anfrage, wenn sie taugt - sonst die gemerkte. Ein Absender
    kann damit nicht bestimmen, von wo die Boxen laden."""
    if adresse_lernbar(url, _eingestellte_adresse(hub)):
        return str(url).rstrip("/")
    return base_url(hub)


def synthesize(text: str) -> bytes:
    """Text zu MP3 - blockierend, deshalb von aussen in einen Thread."""
    from gtts import gTTS

    buffer = io.BytesIO()
    gTTS(text=text, lang="de").write_to_fp(buffer)
    return buffer.getvalue()


def piper_kommando(voice: str, bin_path: str = "piper") -> list[str]:
    """Der Piper-Aufruf (rein, testbar): WAV nach stdout."""
    return [bin_path, "--model", voice, "--output_file", "-"]


def synthesize_piper(text: str, voice: str, bin_path: str = "piper") -> bytes:
    """Text zu WAV über das lokale Piper - blockierend, in einen Thread.

    Als Unterprozess und nicht als Python-Bibliothek: Piper zieht
    onnxruntime mit, und das gehört nicht in den Hub-Prozess - ein
    Absturz beim Sprechen darf keine Automation mitreissen.
    """
    import subprocess

    lauf = subprocess.run(
        piper_kommando(voice, bin_path),
        input=text.encode("utf-8"),
        capture_output=True,
        timeout=30,
        check=True,
    )
    if not lauf.stdout:
        raise HomePilotError("Piper hat nichts geliefert")
    return lauf.stdout


def spricht_piper(hub: Hub) -> str | None:
    """Der Pfad zur Piper-Stimme, wenn Piper sprechen soll (rein).

    None heisst: gTTS wie bisher. Der Block muss ausdrücklich
    `engine: piper` sagen - eine Stimme allein schaltet nicht um.
    """
    speech = getattr(hub.config, "speech", None) or {}
    if str(speech.get("engine") or "").lower() != "piper":
        return None
    return str(speech.get("voice") or "") or None


async def audio_fuer(hub: Hub, text: str, *, nur_lokal: bool = False, merken: bool = True) -> bytes:
    """Den Ton zu einem Satz: Vorrat, sonst Piper, sonst gTTS. Wirft HomePilotError.

    Herausgelöst aus ``speak`` (Punkt 788), damit die Durchsage im 3D-Haus denselben Ton
    bekommt wie die der App und nicht ihre eigene Sprachausgabe baut: ein schon
    gesprochener Satz kommt aus dem Vorrat, mit oder ohne Netz.

    ``nur_lokal`` ist für Sätze, die nicht aus der Liste stammen: Der Text geht dann nie an
    Google. Der Vorrat und Piper sind erlaubt, gTTS nicht - und scheitert Piper, gibt es
    keinen Ausweg über die Wolke, sondern einen Fehler. ``speak`` ruft ohne dieses Wort
    und bleibt, wie es war.

    ``merken=False`` legt den Ton **nicht** in den Vorrat. Der 3D-Weg setzt es für Freitext: Der
    Vorrat liegt bis zu 40 Sätze lang auf der Platte, überdauert den Neustart und wird von
    «Verlauf löschen» nicht berührt - ein Verlauf «ohne Text», dessen Ton daneben im Vorrat
    läge, wäre keiner. Piper ist lokal und schnell; das Nachsprechen kostet nichts."""
    cleaned = (text or "").strip()
    folder = cache_dir(hub)
    audio = cached_audio(folder, cleaned) if folder else None
    if audio is not None:
        return audio
    piper_voice = spricht_piper(hub)
    if piper_voice:
        try:
            audio = await asyncio.to_thread(
                synthesize_piper,
                cleaned,
                piper_voice,
                str((getattr(hub.config, "speech", None) or {}).get("bin") or "piper"),
            )
            if folder and merken:
                store_audio(folder, cleaned, audio)
            return audio
        except Exception as err:
            if nur_lokal:
                log.warning("Piper scheiterte (%s) - ein eigener Satz geht nicht an gTTS", err)
                raise HomePilotError(
                    "Die lokale Stimme hat nichts geliefert - ein eigener Satz geht nicht an Google."
                ) from err
            # Zurück auf gTTS statt stumm: Eine Durchsage, die wegen
            # einer fehlenden Stimme ausfällt, wäre die schlechtere
            # Antwort. Einmal im Log reicht.
            log.warning("Piper scheiterte (%s) - weiche auf gTTS aus", err)
    if nur_lokal:
        raise HomePilotError(
            "Für eigene Sätze braucht der Hub eine lokale Stimme - sonst ginge der Text an Google."
        )
    # Erst hier nach gTTS fragen: Ein Satz aus dem Vorrat braucht
    # weder die Bibliothek noch Internet.
    try:
        import gtts  # noqa: F401
    except ImportError as err:
        raise HomePilotError(
            "Sprachausgabe nicht installiert - das Abbild braucht das "
            "Extra 'speech' (gTTS)."
        ) from err
    try:
        audio = await asyncio.to_thread(synthesize, cleaned)
    except Exception as err:
        raise HomePilotError(
            f"Sprachausgabe fehlgeschlagen (braucht Internet, und dieser "
            f"Satz liegt noch nicht im Vorrat): {err}"
        ) from err
    if folder and merken:
        store_audio(folder, cleaned, audio)
    return audio


async def speak(
    hub: Hub,
    text: str,
    speakers: list[str] | None = None,
    volume: int | None = None,
    base: str | None = None,
    source: dict[str, Any] | None = None,
    limit: int = MAX_TEXT,
) -> dict[str, Any]:
    """Eine Durchsage machen. Wirft HomePilotError mit lesbarem Grund.

    ``limit`` hebt nur Jarvis an (Punkt 766): «Deine fünf Termine von
    heute» passen nicht in die Länge, die für «Essen ist fertig» gedacht
    ist. Für Durchsagen aus App und Abläufen bleibt es bei MAX_TEXT.
    """
    # Ohne Wunsch aus App oder Ablauf: eine feste, verständliche
    # Lautstärke. Vorher spielte die Ansage so laut, wie die Box gerade
    # stand - nach leiser Abendmusik war «Essen ist fertig» ein Flüstern,
    # nach einer Party ein Schreck. Gesetzt wird sie von der Box direkt
    # vor dem Abspielen; zurück auf vorher stellt durchsage_zurueck.
    if volume is None:
        volume = DURCHSAGE_VOLUME
    cleaned = (text or "").strip()
    if not cleaned:
        raise HomePilotError("Ohne Text keine Durchsage.")
    if len(cleaned) > limit:
        raise HomePilotError(
            "Bitte kurz halten - eine Durchsage ist kein Vortrag "
            f"(höchstens {limit} Zeichen)."
        )
    address = (base or "").rstrip("/") or base_url(hub)
    if not address:
        raise HomePilotError(ADRESSE_UNBEKANNT)

    audio = await audio_fuer(hub, cleaned)

    return await play_audio(
        hub, audio, address, speakers=speakers, volume=volume, source=source
    )


def lautsprecher(hub: Hub, speakers: list[str] | None = None) -> list[Any]:
    """Die Boxen, die eine Durchsage jetzt bekämen: erreichbar und mit
    `play_url`; ohne Nennung alle (rein genug).

    Herausgelöst, damit die Route dieselbe Auswahl ins Zugriffsprotokoll
    schreiben kann, die dann auch wirklich spielt."""
    wanted = set(speakers or [])
    return [
        entity
        for entity in hub.registry.all()
        if "play_url" in entity.commands
        and entity.available
        and (not wanted or entity.id in wanted)
    ]


async def play_audio(
    hub: Hub,
    audio: bytes,
    address: str,
    speakers: list[str] | None = None,
    volume: int | dict[str, int] | None = None,
    source: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Fertigen Ton auf die Boxen legen.

    Herausgelöst aus speak(): Woher die Töne kommen, ist ab hier egal -
    gTTS, Piper oder ein ins Mikrofon gesprochener Satz (Sprachnotiz)
    gehen denselben Weg. Der Weg selbst ist das Heikle daran und soll
    nur einmal dastehen: kurzlebige Adresse, Lautstärke setzen, danach
    den vorherigen Zustand der Boxen wiederherstellen.

    ``volume`` darf auch eine Zuordnung Kennung → Lautstärke sein. Eine
    Zahl fürs ganze Haus reicht nämlich nicht überall: Die Küchenbox
    steht neben dem Esstisch und darf leise sein, im Keller hört man
    sonst nichts (Klingelton, core/klingelton.py). Was in der Zuordnung
    fehlt, bekommt die übliche Lautstärke.
    """
    if volume is None:
        volume = DURCHSAGE_VOLUME
    token = hub.snapshots.put(audio)
    url = f"{address}/api/broadcast/{token}.mp3"

    targets = lautsprecher(hub, speakers)
    if not targets:
        raise HomePilotError("Kein Lautsprecher erreichbar, der Durchsagen kann.")

    # Was auf den Boxen lief, bevor die Ansage kommt - danach soll es
    # wieder so sein. Vorher blieb die Box auf der Lautstärke der
    # Durchsage stehen und die Musik aus.
    ton = getattr(hub, "ton", None)
    davor = ton.zustand_merken([entity.id for entity in targets]) if ton else {}

    sent: list[str] = []
    errors: list[str] = []
    for entity in targets:
        try:
            # Ohne eigene Quelle die des Aufrufers behalten - ein Ablauf
            # läuft schon unter seinem Namen, den darf speak() nicht
            # mit «Gerät» überschreiben.
            laut = (
                volume.get(entity.id, DURCHSAGE_VOLUME)
                if isinstance(volume, dict)
                else volume
            )
            with as_source(source) if source is not None else nullcontext():
                await hub.integrations.dispatch_command(
                    entity.id, "play_url", {"url": url, "volume": laut}
                )
            sent.append(entity.label)
        except Exception as err:
            errors.append(f"{entity.label}: {err}")
    if ton is not None and sent:
        # Als eigene Aufgabe: Die Durchsage ist unterwegs, und die
        # Antwort an die App soll nicht warten, bis sie durch ist.
        asyncio.create_task(ton.durchsage_zurueck(davor))
    return {"sent": sent, "errors": errors}
