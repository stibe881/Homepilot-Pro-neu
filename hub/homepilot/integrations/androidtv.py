"""Android TV – Fernbedienung über das Google-TV-Remote-Protokoll.

Konfiguration:
  - integration: androidtv
    devices:
      - host: 192.168.1.50
        name: Wohnzimmer TV
        # ime: false  # wenn die Bildschirmtastatur des Fernsehers bei
        #             # jedem Tastendruck kurz wegklappt - siehe will_ime()

Voraussetzung:  pip install "homepilot[androidtv]"  bzw.  pip install androidtvremote2

Einrichtung (einmalig pro Fernseher, der Fernseher muss dabei an sein):
  1. Den Geräteblock wie oben in die config.yaml eintragen, Hub starten.
  2. In der App auf der Fernsehkachel «Fernseher koppeln» antippen. Auf
     dem Fernseher erscheint ein sechsstelliger Code – in der App
     eintippen (api/routes/androidtv.py, pair_start/pair_finish).
     Von der Kommandozeile geht dasselbe weiterhin:
         python -m homepilot.integrations.androidtv -c config.yaml
  3. Die Kopplung liegt danach als Zertifikat neben der
     homepilot-data.json und hält dauerhaft. Wer sie von der
     Kommandozeile aus gemacht hat, wartet höchstens zehn Minuten: So
     lange braucht der laufende Hub, bis er es von selbst noch einmal
     versucht (PAIR_RETRY_SEKUNDEN). Über die App geht es sofort.

Das Protokoll authentifiziert über ein selbstsigniertes Client-Zertifikat,
das der Fernseher bei der PIN-Eingabe einmalig freischaltet – deshalb
braucht die Einrichtung einen Menschen vor dem Gerät, der Betrieb danach
nicht mehr. Die Bibliothek ist asyncio-nativ; ihre Rückrufe kommen direkt
im Event-Loop an.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from pathlib import Path
from typing import Any

from ..core import beamer
from ..core.entity import Entity, EntityKind
from ..core.errors import ConfigError
from ..core.integration import Integration

# Bekannte Apps: Paketname → Anzeigename. Unbekanntes zeigt den letzten
# Namensteil, damit die Kachel nie eine rohe Paket-ID anzeigt.
APP_NAMES = {
    "com.netflix.ninja": "Netflix",
    "com.google.android.youtube.tv": "YouTube",
    "com.google.android.youtube.tvmusic": "YouTube Music",
    "com.spotify.tv.android": "Spotify",
    "com.disney.disneyplus": "Disney+",
    "com.amazon.amazonvideo.livingroom": "Prime Video",
    "com.plexapp.android": "Plex",
    "com.zattoo.player": "Zattoo",
    # Joyn heisst im Paketnamen noch «7TV» - so hiess der Dienst, bevor
    # ProSiebenSat.1 ihn umtaufte. Der Play Store bestätigt die ID.
    "de.prosiebensat1digital.seventv": "Joyn",
    "com.google.android.apps.tv.launcherx": None,  # Startbildschirm
    "com.android.systemui": None,
    "com.google.android.tvlauncher": None,
}

# Was die Kachel zum Starten anbietet. Bewusst eine kurze Liste statt
# aller installierten Apps: Das Protokoll kennt keine Abfrage dafür - es
# kann Apps starten, aber nicht aufzählen. Wer eine andere App will,
# trägt sie in der config.yaml ein; den Paketnamen zeigt der Play-Store
# in der Adresszeile («?id=…»).
DEFAULT_APPS: list[dict[str, str]] = [
    {"name": "Plex", "app": "com.plexapp.android"},
    {"name": "Zattoo", "app": "com.zattoo.player"},
    {"name": "YouTube", "app": "com.google.android.youtube.tv"},
    {"name": "Netflix", "app": "com.netflix.ninja"},
    {"name": "Disney+", "app": "com.disney.disneyplus"},
    {"name": "Prime Video", "app": "com.amazon.amazonvideo.livingroom"},
    {"name": "Joyn", "app": "de.prosiebensat1digital.seventv"},
]

# Startadressen zu den bekannten Paketen. Der Fernseher öffnet beim
# App-Start eine Adresse wie einen Link - eine nackte Paket-ID startet
# seit einer Play-Store-Änderung auf vielen Geräten schlicht nichts
# mehr (so auch die Home-Assistant-Doku zu androidtv_remote). Genau so
# sah es im Haus aus: Jeder Knopf kam an, keiner tat etwas. Die Paket-ID
# bleibt trotzdem die Kennung der App (APP_NAMES, config.yaml) -
# übersetzt wird erst beim Senden. Unbekanntes geht unverändert hinaus:
# Wer in der config.yaml einen eigenen Link einträgt, behält ihn.
APP_LINKS: dict[str, str] = {
    "com.netflix.ninja": "https://www.netflix.com/title",
    "com.google.android.youtube.tv": "https://www.youtube.com",
    "com.amazon.amazonvideo.livingroom": "https://app.primevideo.com",
    "com.disney.disneyplus": "https://www.disneyplus.com",
    "com.plexapp.android": "plex://",
    "com.spotify.tv.android": "spotify://",
    "com.zattoo.player": "zattoo://zattoo.com",
    # Für Joyn kennt keine der Listen einen Link - die Web-Adresse ist
    # der übliche App-Link des Dienstes und der beste Kandidat.
    "de.prosiebensat1digital.seventv": "https://www.joyn.de",
}


def app_link(app: str) -> str:
    """Die Adresse, die den App-Start wirklich auslöst (rein, testbar)."""
    return APP_LINKS.get(app, app)


def app_list(block: dict[str, Any], device: dict[str, Any]) -> list[dict[str, str]]:
    """Welche Apps dieses Gerät anbietet (rein, testbar).

    Drei Ebenen, von unten nach oben: die Vorgabe, eine Liste für alle
    Geräte, eine Liste für dieses eine. Das Spezifischere gewinnt ganz -
    wer für den Schlafzimmer-Fernseher nur Plex will, soll nicht die
    ganze Vorgabe daneben stehen haben.

    Ein Eintrag darf auch nur ein Paketname sein; dann steht der bekannte
    Anzeigename dort, sonst der letzte Namensteil - eine rohe Paket-ID
    soll auf keinem Knopf stehen.
    """
    roh = device.get("apps")
    if roh is None:
        roh = block.get("apps")
    if roh is None:
        return list(DEFAULT_APPS)

    apps: list[dict[str, str]] = []
    for eintrag in roh:
        if isinstance(eintrag, str):
            paket = eintrag.strip()
            name = APP_NAMES.get(paket) or paket.rsplit(".", 1)[-1].title()
        elif isinstance(eintrag, dict):
            paket = str(eintrag.get("app") or "").strip()
            name = str(
                eintrag.get("name")
                or APP_NAMES.get(paket)
                or (paket.rsplit(".", 1)[-1].title() if paket else "")
            )
        else:
            continue
        if paket:
            apps.append({"name": name, "app": paket})
    return apps


# Kommando der App → Taste der Fernbedienung.
KEYMAP = {
    "play": "KEYCODE_MEDIA_PLAY_PAUSE",
    "pause": "KEYCODE_MEDIA_PLAY_PAUSE",
    "next": "KEYCODE_MEDIA_NEXT",
    "previous": "KEYCODE_MEDIA_PREVIOUS",
    "volume_up": "KEYCODE_VOLUME_UP",
    "volume_down": "KEYCODE_VOLUME_DOWN",
    "mute": "KEYCODE_VOLUME_MUTE",
    "home": "KEYCODE_HOME",
    "back": "KEYCODE_BACK",
    "dpad_up": "KEYCODE_DPAD_UP",
    "dpad_down": "KEYCODE_DPAD_DOWN",
    "dpad_left": "KEYCODE_DPAD_LEFT",
    "dpad_right": "KEYCODE_DPAD_RIGHT",
    "ok": "KEYCODE_DPAD_CENTER",
}


def app_name(app_id: str | None) -> str | None:
    """Übersetzt eine Android-Paket-ID in einen lesbaren Namen (rein, testbar)."""
    if not app_id:
        return None
    if app_id in APP_NAMES:
        return APP_NAMES[app_id]
    tail = app_id.rsplit(".", 1)[-1]
    return tail.capitalize() if tail else None


def tv_state(is_on: bool, current_app: str | None, volume_info: Any) -> dict[str, Any]:
    """Übersetzt den Bibliothekszustand in Entitäts-Attribute (rein, testbar)."""
    name = app_name(current_app) if is_on else None
    result: dict[str, Any] = {
        "state": "on" if is_on else "off",
        "app": name,
        # Die Media-Player-Kachel der App zeigt 'track' als Hauptzeile.
        "track": name,
        # Die Paket-ID daneben, roh (Punkt 644 der Werkbank): «app» ist
        # der Anzeigename, aber eine Szene startet eine App über ihre
        # Paket-ID (launch_app, data.app). Ohne dieses Feld liess sich
        # ein App-Start nirgends mit seinem Ziel vergleichen - eine
        # Szene, die nur die App wechselt, galt nie als «noch aktiv»,
        # und ein zweiter Druck auf den Knopf loeste sie einfach erneut
        # aus, statt zur vorherigen App zurückzukehren.
        "app_id": current_app if is_on else None,
    }
    level = getattr(volume_info, "level", None)
    maximum = getattr(volume_info, "max", None)
    if level is not None and maximum:
        result["volume"] = round(level / maximum * 100)
        result["muted"] = bool(getattr(volume_info, "muted", False))
    return result


# Was der Einschlaf-Timer anbietet. Halbe Stunden bis zweieinhalb - wer
# länger wach bleibt, schaltet ohnehin selbst aus.
SLEEP_MINUTES = [30, 60, 90, 120, 150]


def sleep_left(until: float | None, now: float) -> int | None:
    """Wie viele Minuten der Timer noch läuft (rein, testbar).

    Aufgerundet: In der letzten halben Minute steht «1 min» statt «0» -
    solange noch etwas läuft, soll auch etwas dastehen. `None` heisst:
    kein Timer.
    """
    if until is None:
        return None
    rest = until - now
    if rest <= 0:
        return None
    return max(1, int(rest // 60) + (1 if rest % 60 else 0))


def will_ime(device: dict[str, Any]) -> bool:
    """Ob sich die Fernbedienung beim Fernseher als Tastatur anmeldet (rein, testbar).

    Die Bibliothek meldet standardmässig das IME-Merkmal an - der
    Fernseher weiss dann: Diese Fernbedienung kann Text liefern. Das
    braucht es, um die laufende App zu erfahren (die Kachel zeigt
    «Netflix läuft»). Es hat aber eine Nebenwirkung: Steht auf dem
    Fernseher gerade ein Suchfeld mit Bildschirmtastatur offen, klappt
    diese bei jedem gesendeten Tastendruck kurz weg - der Fernseher
    erwartet den Text jetzt von uns, wir schicken aber keinen, und die
    Tastatur kommt zurück. Die Bibliothek selbst rät für solche Geräte:
    «Disable for devices that show 'Use keyboard on mobile device
    screen'».

    Wen das Wegklappen stört, setzt am Gerät ``ime: false`` und
    verzichtet dafür auf die Anzeige der laufenden App.
    """
    return bool(device.get("ime", True))


def cert_paths(cert_dir: str | Path, host: str) -> tuple[str, str]:
    """Zertifikat und Schlüssel für einen Fernseher – Integration und
    Pairing-Helfer müssen zwingend dieselben Pfade berechnen."""
    base = Path(cert_dir) / f"androidtv-{host.replace(':', '_')}"
    return (f"{base}.pem", f"{base}.key")


PAIR_HINT = (
    "nicht gekoppelt – in der App auf der Fernsehkachel «Fernseher koppeln» "
    "antippen (oder auf dem Hub-Rechner: "
    "python -m homepilot.integrations.androidtv -c config.yaml)"
)

#: So lange wartet der Hub, bis er eine abgelehnte Kopplung erneut
#: versucht.
#:
#: Vorher gab er endgültig auf: Ein Fernseher, der beim Start nicht
#: gekoppelt war, blieb es bis zum nächsten Neustart des Hubs - auch
#: wenn längst jemand mit dem Pairing-Helfer davor gestanden hatte. Die
#: Meldung «nicht gekoppelt» stand dann in der App, während das
#: Zertifikat schon auf der Platte lag. Genau so gemeldet worden.
#:
#: Über die App braucht es das Warten nicht: `pair_finish` wirft die
#: Geräteschleife selbst neu an. Der Weg über die Kommandozeile kommt
#: dort aber nie vorbei - und für ihn ist diese Wartezeit da.
#:
#: Zehn Minuten, weil das Koppeln einen Menschen vor dem Gerät braucht:
#: Häufiger zu fragen bringt nichts, seltener hiesse, dass man doch
#: wieder neu startet.
PAIR_RETRY_SEKUNDEN = 600
#: Lehnt ein Gerät, das eben noch verbunden war, die Anmeldung ab, fragt
#: der Hub erst ein paarmal rasch nach, bevor er das glaubt.
#:
#: Gemeldet am Beamer im Büro: «Der Beamer ist hier nicht erreichbar,
#: obwohl er läuft.» Ein Gerät, das gerade einschläft oder aufwacht,
#: bricht die verschlüsselte Anmeldung mittendrin ab - und die Bibliothek
#: liest jeden solchen Abbruch als «nicht gekoppelt» und **hört auf, es zu
#: versuchen**. Bei einem Fernseher, der nur das Bild abstellt, kommt das
#: selten vor; ein Beamer, der jeden Abend ganz aus- und wieder angeht,
#: trifft es regelmässig. Er blieb dann «nicht erreichbar», bis jemand
#: den Hub neu startete.
WIEDER_VERSUCHE = 6
WIEDER_PAUSE_SEKUNDEN = 20

# Was der Benutzer liest, wenn eine Taste ins Leere geht. Der Grund gehört
# dazu: «Der Befehl ist fehlgeschlagen» beantwortet keine einzige Frage,
# und die englische Meldung der Bibliothek («Called send_key_command after
# disconnect») erst recht nicht.
NICHT_ERREICHBAR = (
    "Fernseher nicht erreichbar – ist er am Strom und im selben Netz?"
)
# Die Kopplung selbst braucht weiterhin einen Menschen vor dem Fernseher -
# aber nicht mehr eine Kommandozeile auf dem Hub-Rechner. Der alte Satz
# endete auf «(siehe Hub-Protokoll)», und dort stand dann ein
# docker-exec-Aufruf: Wer abends den Einschlaf-Timer stellen will, hat
# weder Terminal noch Lust. Der Weg steht jetzt in der App, und deshalb
# nennt ihn auch die Absage.
NICHT_GEKOPPELT = (
    "Fernseher nicht gekoppelt – auf der Fernsehkachel «Fernseher koppeln» "
    "antippen; der Code erscheint dann auf dem Bildschirm."
)

# Warum eine Kopplung scheiterte. Die Bibliothek wirft englische
# Ausnahmen ohne Text («InvalidAuth»); ungefiltert stünde in der App ein
# leeres «Fehler».
PAIR_FEHLER: dict[str, str] = {
    "CannotConnect": "Fernseher nicht erreichbar – ist er an und im selben Netz?",
    "InvalidAuth": "Der Code stimmt nicht – bitte die Kopplung neu starten.",
    "ConnectionClosed": "Die Verbindung brach ab – bitte noch einmal von vorne.",
}


# So lange bleibt eine angefangene Kopplung offen. Zwischen «Code
# anzeigen» und «Code eintippen» steht jemand auf und geht ins
# Wohnzimmer - fünf Minuten sind dafür reichlich. Ohne Frist bliebe der
# Fernseher nach einem abgebrochenen Versuch bis zum nächsten Hub-Start
# ohne Verbindung: Die Geräteschleife ist für die Kopplung angehalten
# worden und würde von selbst nie wieder anlaufen.
PAIR_FRIST = 300.0

# Wo die laufenden Einschlaf-Timer liegen. Der Timer lebt im Hub und
# nicht in der App - wer einschläft, sperrt sein Telefon. Nur lebte er
# bisher auch nicht *über den Hub hinaus*: Ein Neustart (Update,
# Stromausfall, Container neu) liess ihn verschwinden, und in der Kachel
# stand danach «kein Timer». Wer im Bett liegt, merkt das erst, wenn der
# Fernseher um drei Uhr noch läuft.
SLEEP_KEY = "androidtv_sleep"


def timer_ablage(
    rows: list[dict[str, Any]] | None, tv_id: str, bis: float | None
) -> list[dict[str, Any]]:
    """Die Ablage nach dem Stellen oder Abbrechen eines Timers (rein, testbar).

    ``bis = None`` heisst «kein Timer mehr» und wirft die Zeile hinaus -
    ein abgebrochener Timer, der den Neustart überlebt, wäre schlimmer
    als gar keine Ablage.
    """
    behalten = [
        row
        for row in (rows or [])
        if isinstance(row, dict) and row.get("entity_id") != tv_id
    ]
    if bis is None:
        return behalten
    return [*behalten, {"entity_id": tv_id, "until": float(bis)}]


def offene_timer(rows: list[dict[str, Any]] | None, jetzt: float) -> dict[str, float]:
    """Welche Timer nach einem Neustart noch gelten (rein, testbar).

    Abgelaufene bleiben liegen. Der Hub weiss nicht, wie lange er weg
    war: Lief er acht Stunden nicht, ist der Wunsch von gestern Abend
    nicht mehr der von jetzt - und ein Fernseher, der beim Hochfahren
    des Hubs mitten im Film ausgeht, ist schlimmer als ein Timer, den
    man neu stellt.
    """
    offen: dict[str, float] = {}
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        entity_id = row.get("entity_id")
        try:
            bis = float(row.get("until"))
        except (TypeError, ValueError):
            continue
        if isinstance(entity_id, str) and entity_id and bis > jetzt:
            offen[entity_id] = bis
    return offen


def pair_absage(err: BaseException) -> str:
    """Warum die Kopplung nicht zustande kam (rein, testbar).

    Am Namen und nicht am Typ, aus demselben Grund wie in ``_senden``:
    ``androidtvremote2`` wird erst beim Gebrauch importiert, damit der
    Hub auch ohne die Bibliothek startet.
    """
    bekannt = PAIR_FEHLER.get(type(err).__name__)
    if bekannt is not None:
        return bekannt
    text = str(err).strip()
    return f"Kopplung fehlgeschlagen: {text}" if text else "Kopplung fehlgeschlagen."


def leitung_offen(remote: Any) -> bool | None:
    """Steht die Leitung zum Fernseher gerade wirklich? (rein, testbar)

    ``None`` heisst «weiss nicht» – dann wird gesendet wie bisher.

    **Warum das nötig ist**, steht in der Bibliothek: ``send_key_command``
    wirft ``ConnectionClosed`` nur, wenn das Protokollobjekt ganz fehlt.
    Ist bloss die *Verbindung* darunter im Zumachen, landet die Taste in
    ``_send_message`` – und das tut dann genau dies::

        if not self.transport or self.transport.is_closing():
            LOGGER.debug("Connection is closed!")
            return

    Sie verschwindet also lautlos: kein Fehler, keine Wirkung. Der Hub
    meldet «erledigt», die App schreibt «ging an den Hub», und der
    Fernseher tut nichts. Genau das Bild, das aus dem Haus gemeldet
    wurde.

    Deshalb hier ein Blick auf dieselben zwei Felder, bevor wir senden.
    Sie sind privat, und das ist der Haken: Benennt die Bibliothek sie
    um, weiss diese Funktion nichts mehr – dann gibt sie ``None`` zurück
    und alles läuft wie zuvor. Lieber gelegentlich blind als plötzlich
    stumm.
    """
    # «Feld fehlt» und «Feld ist None» sind zweierlei: Das erste heisst,
    # dass diese Funktion die Bibliothek nicht mehr versteht (Umbenennung,
    # anderer Aufbau) - dann gilt «weiss nicht» und es wird gesendet wie
    # zuvor. Das zweite heisst wirklich: keine Verbindung.
    if not hasattr(remote, "_remote_message_protocol"):
        return None
    protokoll = remote._remote_message_protocol
    if protokoll is None:
        return False
    if not hasattr(protokoll, "transport"):
        return None
    transport = protokoll.transport
    if transport is None:
        return False
    schliesst = getattr(transport, "is_closing", None)
    if not callable(schliesst):
        return None
    try:
        return not schliesst()
    except Exception:
        return None


def absage(gekoppelt: bool) -> str:
    """Warum eine Taste nicht ankam (rein, testbar).

    Zwei Fälle, zwei ganz verschiedene nächste Schritte: Ein nicht
    gekoppelter Fernseher braucht einen Menschen davor, ein nicht
    erreichbarer nur Strom und Netz. Sie zu vermengen hiesse, jemanden
    zum falschen Gerät zu schicken.
    """
    return NICHT_ERREICHBAR if gekoppelt else NICHT_GEKOPPELT


class AndroidTvIntegration(Integration):
    name = "androidtv"

    def __init__(self, hub: Any, config: dict[str, Any]) -> None:
        """Die Zustandstabellen entstehen hier und nicht in ``setup``.

        Ein Befehl kann eintreffen, bevor ``setup`` durch ist oder
        nachdem es fehlschlug – die Entitäten stehen dann längst in der
        Registry, und der Hub versucht das Setup erst in fünf Minuten
        wieder. Lagen die Tabellen im ``setup``, wurde aus der klaren
        Absage «Fernseher nicht erreichbar» ein ``AttributeError``.
        """
        super().__init__(hub, config)
        self._remotes: dict[str, Any] = {}
        # Ob die Kopplung je zustande kam. Entscheidet nur darüber, welche
        # Absage der Benutzer liest – die beiden Fälle haben verschiedene
        # nächste Schritte (siehe ``absage``).
        self._gekoppelt: dict[str, bool] = {}
        #: Wie oft ein Gerät, das schon verbunden war, noch rasch gefragt
        #: wird, bevor seine Absage als «nicht gekoppelt» gilt.
        self._nachsicht: dict[str, int] = {}
        # Laufende Einschlaf-Timer je Gerät.
        self._sleep: dict[str, asyncio.Task] = {}
        # Der Einschlaf-Timer als eigene Kachel: je Fernseher eine
        # Timer-Entität, die denselben Timer zeigt und stellt. Bisher gab
        # es ihn nur in der Fernsehkachel – wer ihn als Favorit griffbereit
        # wollte, musste den ganzen Fernseher favorisieren.
        self._timer_of: dict[str, str] = {}  # TV-Id → Timer-Id
        self._tv_of: dict[str, str] = {}  # Timer-Id → TV-Id
        # Was zu jedem Fernseher in der Konfiguration steht. Bisher lebte
        # das nur als Argument der Geräteschleife – für eine Kopplung aus
        # der App muss man es später noch einmal in die Hand nehmen
        # können, ohne die config.yaml erneut zu lesen.
        self._geraete: dict[str, dict[str, Any]] = {}
        # Die laufende Geräteschleife je Fernseher, damit die Kopplung sie
        # anhalten und danach frisch starten kann.
        self._loops: dict[str, asyncio.Task] = {}
        # Angefangene Kopplungen: Zwischen «Code anzeigen» und «Code
        # eingeben» liegt ein Mensch vor dem Fernseher, also zwei
        # getrennte Aufrufe – die Fernbedienung dazwischen muss dieselbe
        # bleiben, sonst zeigt der Fernseher beim zweiten einen neuen Code.
        self._pairing: dict[str, Any] = {}
        # Je angefangene Kopplung ein Wecker, der sie wieder aufräumt.
        self._pair_frist: dict[str, asyncio.Task] = {}

    async def setup(self) -> None:
        devices = self.config.get("devices") or []
        if not devices:
            raise ConfigError("androidtv braucht mindestens ein Gerät unter 'devices'")

        try:
            import androidtvremote2  # noqa: F401 – nur Verfügbarkeit prüfen
        except ImportError as err:
            raise ConfigError(
                "androidtvremote2 fehlt – installieren mit: pip install androidtvremote2"
            ) from err

        cert_dir = self.config.get("cert_dir") or str(Path(str(self.hub.config.data_file)).parent)

        for device in devices:
            host = device.get("host")
            if not host:
                raise ConfigError("androidtv: jedes Gerät braucht einen 'host'")
            entity = await self.add_entity(
                str(host).replace(".", "_"),
                EntityKind.MEDIA_PLAYER,
                device.get("name", f"Android TV {host}"),
                state={
                    "state": "off",
                    # Damit die App ihn nicht in die Boxenwahl des
                    # Musikplayers nimmt. Bisher erkannte sie ihn an
                    # Steuerkreuz und App-Start; das stimmt hier, ist
                    # aber ein Umweg – ein Fernseher darf es einfach
                    # sagen.
                    "has_screen": True,
                    "apps": app_list(self.config, device),
                    # Zeitpunkt, zu dem der Fernseher von selbst ausgeht -
                    # als Zeitstempel und nicht als Restminuten, damit die
                    # App mitzählen kann, ohne dass der Hub im Minutentakt
                    # etwas schickt.
                    "sleep_until": None,
                    "sleep_minutes": SLEEP_MINUTES,
                    # Anfangs «ja»: Solange nichts dagegen spricht, soll
                    # die Kachel nicht zum Koppeln auffordern. Erst wenn
                    # der Fernseher die Anmeldung wirklich ablehnt, wird
                    # daraus ein «nein» – und dann steht der Weg dorthin
                    # auf der Kachel.
                    "paired": True,
                },
                commands=[
                    "turn_on", "turn_off", "toggle",
                    "play", "pause", "next", "previous",
                    "volume_up", "volume_down", "mute",
                    "home", "back", "launch_app", "sleep_timer",
                    "dpad_up", "dpad_down", "dpad_left", "dpad_right", "ok",
                ],
                available=False,
            )
            timer = await self.add_entity(
                f"{str(host).replace('.', '_')}_timer",
                EntityKind.TIMER,
                f"{device.get('name', f'Android TV {host}')} Timer",
                state={
                    "state": "off",
                    "sleep_until": None,
                    "sleep_minutes": SLEEP_MINUTES,
                    # Auch hier: Die Timer-Kachel ist die zweite Stelle,
                    # an der die fehlende Kopplung auffällt - und aus dem
                    # Haus gemeldet wurde sie genau von dort («wenn ich
                    # den Timer für den Fernseher einschalten will»).
                    "paired": True,
                },
                commands=["sleep_timer"],
            )
            self._timer_of[entity.id] = timer.id
            self._tv_of[timer.id] = entity.id
            self._geraete[entity.id] = {
                "host": str(host),
                "cert_dir": cert_dir,
                "ime": will_ime(device),
                "name": device.get("name", f"Android TV {host}"),
            }
            self._starte_loop(entity.id)

        await self._timer_zurueckholen()

    async def _timer_zurueckholen(self) -> None:
        """Nach einem Neustart die Timer weiterlaufen lassen.

        Die Kacheln zeigen dabei denselben Zeitpunkt wie vorher, nicht
        eine frisch gerechnete Restzeit: Wer um 22:10 «in einer Stunde»
        gesagt hat, meint 23:10 - auch wenn der Hub dazwischen zehn
        Minuten weg war.
        """
        offen = offene_timer(self.hub.data.get(SLEEP_KEY), time.time())
        for tv_id, bis in offen.items():
            if tv_id not in self._geraete:
                continue
            await self._push_sleep(tv_id, bis)
            self._sleep[tv_id] = self.start_task(
                self._sleep_loop(tv_id, max(1.0, bis - time.time()))
            )
            self.log.info(
                "Einschlaf-Timer von %s weitergeführt: noch %.0f Minuten",
                tv_id,
                (bis - time.time()) / 60,
            )
        # Was abgelaufen ist, während der Hub weg war, fliegt hinaus -
        # sonst stünde es beim nächsten Start wieder zur Prüfung an.
        liegt = self.hub.data.get(SLEEP_KEY) or []
        if len(liegt) != len(offen):
            self.hub.data.set(
                SLEEP_KEY,
                [{"entity_id": tv_id, "until": bis} for tv_id, bis in offen.items()],
            )

    async def teardown(self) -> None:
        await super().teardown()
        for task in self._sleep.values():
            task.cancel()
        self._sleep.clear()
        for remote in self._remotes.values():
            try:
                remote.disconnect()
            except Exception:
                pass
        self._remotes.clear()
        self._gekoppelt.clear()
        self._loops.clear()
        for remote in self._pairing.values():
            try:
                remote.disconnect()
            except Exception:
                pass
        self._pairing.clear()
        for task in self._pair_frist.values():
            task.cancel()
        self._pair_frist.clear()

    # ── Gerät → Hub ────────────────────────────────────────────────────────

    async def _device_loop(
        self, entity_id: str, host: str, cert_dir: str, ime: bool = True
    ) -> None:
        from androidtvremote2 import AndroidTVRemote, InvalidAuth

        certfile, keyfile = cert_paths(cert_dir, host)
        remote = AndroidTVRemote("homepilot", certfile, keyfile, host, enable_ime=ime)
        await remote.async_generate_cert_if_missing()

        while True:
            try:
                await remote.async_connect()
                break
            except InvalidAuth:
                nachsicht = self._nachsicht.get(entity_id, 0)
                if nachsicht > 0:
                    # Eben noch verbunden: wahrscheinlich kein verlorenes
                    # Pairing, sondern ein Gerät im Aufwachen (siehe
                    # WIEDER_VERSUCHE). Rasch noch einmal, und «gekoppelt»
                    # bleibt stehen - sonst riefe die App zum Koppeln auf,
                    # wo nur zwanzig Sekunden Geduld fehlen.
                    self._nachsicht[entity_id] = nachsicht - 1
                    await self.hub.registry.update_state(
                        entity_id, {"state": "off"}, available=False
                    )
                    await asyncio.sleep(WIEDER_PAUSE_SEKUNDEN)
                    remote = AndroidTVRemote(
                        "homepilot", certfile, keyfile, host, enable_ime=ime
                    )
                    await remote.async_generate_cert_if_missing()
                    continue
                # Pairing braucht einen Menschen vor dem Fernseher -
                # deshalb nicht im Sekundentakt fragen. Aber auch nicht
                # aufgeben: Wer über die Kommandozeile koppelt, kommt
                # nie bei `pair_finish` vorbei, das die Schleife neu
                # anwirft. Der Hub blieb dann bei seinem Urteil, bis ihn
                # jemand neu startete - genau so gemeldet: «Ich habe neu
                # gekoppelt. Es hat auch funktioniert. Aber es kommt
                # immer noch die Meldung.»
                if self._gekoppelt.get(entity_id) is not False:
                    # Nur beim ersten Mal ins Log - sonst steht dieselbe
                    # Zeile alle zehn Minuten da und deckt alles zu.
                    self.log.warning("Android TV %s %s", host, PAIR_HINT)
                await self.hub.registry.update_state(
                    entity_id, {"state": "off"}, available=False
                )
                await self._push_gekoppelt(entity_id, False)
                await asyncio.sleep(PAIR_RETRY_SEKUNDEN)
                # Ein frisches Zertifikat liegt jetzt vielleicht da - und
                # gelesen wird es erst beim nächsten Verbinden.
                remote = AndroidTVRemote(
                    "homepilot", certfile, keyfile, host, enable_ime=ime
                )
                await remote.async_generate_cert_if_missing()
                continue
            except asyncio.CancelledError:
                raise
            except Exception as err:
                self.log.debug("Android TV %s nicht erreichbar (%s), neuer Versuch in 30s", host, err)
                await asyncio.sleep(30)

        # Erst jetzt eintragen. Vorher stand die Fernbedienung schon in
        # `_remotes`, während sie noch gar nicht verbunden war – die Prüfung
        # in `handle_command` lief damit ins Leere, und jeder Tastendruck
        # endete in der englischen Meldung der Bibliothek statt in einem
        # Satz, der sagt, was zu tun ist.
        self._remotes[entity_id] = remote
        self._nachsicht.pop(entity_id, None)
        await self._push_gekoppelt(entity_id, True)

        def push(*_args: Any) -> None:
            asyncio.get_running_loop().create_task(self._push_state(entity_id, remote))

        def availability(available: bool) -> None:
            asyncio.get_running_loop().create_task(
                self._push_state(entity_id, remote, available=available)
            )

        remote.add_is_on_updated_callback(push)
        remote.add_current_app_updated_callback(push)
        remote.add_volume_info_updated_callback(push)
        remote.add_is_available_updated_callback(availability)
        # Auch hier auf die Kachel und nicht bloss ins Protokoll: Genau so
        # geht eine Kopplung im Betrieb verloren – am Fernseher werden die
        # Daten des «Android TV Remote Service» gelöscht, und von da an
        # lehnt er jede Anmeldung ab. Stand das nur im Log, sah man in der
        # App bloss ein Gerät, das nichts mehr tut.
        remote.keep_reconnecting(
            invalid_auth_callback=lambda: self._kopplung_weg(entity_id, host)
        )
        await self._push_state(entity_id, remote)
        self.log.info("Mit Android TV %s verbunden", host)

    def _kopplung_weg(self, entity_id: str, host: str) -> None:
        """Die Bibliothek meldet aus ihrer Wiederverbindungs-Schleife heraus,
        dass der Fernseher die Anmeldung ablehnt – ein Rückruf ohne await."""
        # Die Bibliothek gibt an dieser Stelle für immer auf. Der Hub
        # nicht: Er wirft die Geräteschleife neu an. Die fragt zuerst
        # ein paarmal rasch (ein Gerät im Aufwachen), und erst wenn es
        # dabei bleibt, steht «nicht gekoppelt» da - danach fragt sie
        # alle zehn Minuten weiter, wie beim ersten Verbinden auch.
        self.log.warning("Android TV %s lehnt die Anmeldung ab - neuer Anlauf", host)
        asyncio.get_running_loop().create_task(self._neu_anlaufen(entity_id))

    async def _neu_anlaufen(self, entity_id: str) -> None:
        """Nach einer Absage im Betrieb von vorn verbinden - mit Nachsicht."""
        if entity_id not in self._geraete:
            return
        await self._loop_anhalten(entity_id)
        self._nachsicht[entity_id] = WIEDER_VERSUCHE
        self._starte_loop(entity_id)

    async def _push_gekoppelt(self, tv_id: str, ok: bool) -> None:
        """Den Kopplungsstand auf beide Kacheln schreiben.

        Wie beim Timer (``_push_sleep``): Die Timer-Kachel ist eine
        zweite Ansicht desselben Fernsehers, und eine Kachel, die zum
        Koppeln auffordert, während die andere schweigt, wäre schlimmer
        als gar kein Hinweis.
        """
        self._gekoppelt[tv_id] = ok
        await self.hub.registry.update_state(tv_id, {"paired": ok})
        timer_id = self._timer_of.get(tv_id)
        if timer_id is not None:
            await self.hub.registry.update_state(timer_id, {"paired": ok})

    # ── Kopplung aus der App ───────────────────────────────────────────────

    def tv_id(self, entity_id: str) -> str | None:
        """Welcher Fernseher steckt hinter dieser Kachel?

        Die Timer-Kachel gehört zu einem Fernseher und ist selbst keiner -
        gekoppelt wird trotzdem der Fernseher. ``None`` heisst: gehört
        nicht hierher.
        """
        if entity_id in self._geraete:
            return entity_id
        return self._tv_of.get(entity_id)

    def _starte_loop(self, entity_id: str) -> None:
        """Die Geräteschleife eines Fernsehers (neu) anwerfen."""
        geraet = self._geraete[entity_id]
        self._loops[entity_id] = self.start_task(
            self._device_loop(
                entity_id, geraet["host"], geraet["cert_dir"], geraet["ime"]
            )
        )

    async def _loop_anhalten(self, entity_id: str) -> None:
        """Alles kappen, was noch auf demselben Fernseher hängt.

        Vor einer Kopplung muss die Leitung weg sein: Der Fernseher lässt
        nur eine Anmeldung zu, und eine Wiederverbindungs-Schleife, die im
        Hintergrund weiterläuft, koppelt uns mitten in der PIN-Eingabe
        wieder ab.
        """
        task = self._loops.pop(entity_id, None)
        if task is not None and not task.done():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task
        remote = self._remotes.pop(entity_id, None)
        if remote is not None:
            try:
                remote.disconnect()
            except Exception:
                pass

    def _frist_loeschen(self, entity_id: str) -> None:
        task = self._pair_frist.pop(entity_id, None)
        if task is not None:
            task.cancel()

    async def _pair_verfaellt(self, entity_id: str) -> None:
        """Eine angefangene Kopplung nach der Frist wieder aufräumen."""
        await asyncio.sleep(PAIR_FRIST)
        self._pair_frist.pop(entity_id, None)
        remote = self._pairing.pop(entity_id, None)
        if remote is None:
            return
        try:
            remote.disconnect()
        except Exception:
            pass
        self.log.info(
            "Android TV %s: Kopplung abgebrochen (kein Code) – Verbindung wieder auf",
            entity_id,
        )
        self._starte_loop(entity_id)

    async def pair_start(self, entity_id: str, neu: bool = False) -> None:
        """Kopplung beginnen – danach steht der Code auf dem Fernseher.

        ``neu`` wirft das bestehende Zertifikat beiseite. Das ist der
        Fall, den der Kommandozeilen-Helfer mit ``--neu`` abdeckt und der
        einen ganzen Abend gekostet hat: Nach dem Datenlöschen am
        Fernseher nimmt der Dienst unsere TLS-Verbindung weiter an und
        wirft trotzdem jede Taste weg. Wer nur die App hat, braucht
        diesen Ausweg genauso.
        """
        from androidtvremote2 import AndroidTVRemote

        geraet = self._geraete.get(entity_id)
        if geraet is None:
            raise ValueError("Dieses Gerät ist kein Android-TV-Fernseher")

        await self._loop_anhalten(entity_id)
        self._frist_loeschen(entity_id)
        offen = self._pairing.pop(entity_id, None)
        if offen is not None:
            try:
                offen.disconnect()
            except Exception:
                pass

        certfile, keyfile = cert_paths(geraet["cert_dir"], geraet["host"])
        if neu:
            # Beiseite, nicht gelöscht: Wer «neu» sagt und dann abbricht,
            # soll zum alten Stand zurückkönnen.
            for datei in (certfile, keyfile):
                if Path(datei).exists():
                    Path(datei).rename(datei + ".alt")
                    self.log.info("Android TV: %s → %s.alt", datei, datei)

        remote = AndroidTVRemote("homepilot", certfile, keyfile, geraet["host"])
        await remote.async_generate_cert_if_missing()
        try:
            await remote.async_start_pairing()
        except asyncio.CancelledError:
            raise
        except Exception as err:
            try:
                remote.disconnect()
            except Exception:
                pass
            # Die Schleife wieder anwerfen: Ein misslungener Anlauf darf
            # den Fernseher nicht dauerhaft aus dem Hub nehmen.
            self._starte_loop(entity_id)
            raise ConnectionError(pair_absage(err)) from err

        self._pairing[entity_id] = remote
        self._pair_frist[entity_id] = self.start_task(self._pair_verfaellt(entity_id))
        self.log.info("Android TV %s: Kopplung begonnen", geraet["host"])

    async def pair_finish(self, entity_id: str, code: str) -> None:
        """Den Code vom Bildschirm nachreichen – und wieder verbinden."""
        remote = self._pairing.get(entity_id)
        if remote is None:
            raise ValueError(
                "Für diesen Fernseher läuft keine Kopplung – zuerst «Fernseher "
                "koppeln» antippen."
            )
        self._frist_loeschen(entity_id)
        try:
            await remote.async_finish_pairing(str(code).strip())
        except asyncio.CancelledError:
            raise
        except Exception as err:
            # Auch der falsche Code beendet den Versuch: Der Fernseher
            # schliesst die Sitzung und zeigt beim nächsten Anlauf einen
            # frischen Code. Ihn hier offenzuhalten hiesse, gegen einen
            # Code zu prüfen, der nicht mehr auf dem Bildschirm steht.
            self._pairing.pop(entity_id, None)
            try:
                remote.disconnect()
            except Exception:
                pass
            self._starte_loop(entity_id)
            raise ConnectionError(pair_absage(err)) from err

        self._pairing.pop(entity_id, None)
        try:
            remote.disconnect()
        except Exception:
            pass
        await self._push_gekoppelt(entity_id, True)
        self._starte_loop(entity_id)
        self.log.info("Android TV %s gekoppelt", self._geraete[entity_id]["host"])

    async def _push_state(self, entity_id: str, remote: Any, available: bool = True) -> None:
        zustand = tv_state(bool(remote.is_on), remote.current_app, remote.volume_info)
        # Wer den Fernseher selbst ausschaltet, meint es auch - dann läuft
        # kein Timer mehr, und in der Kachel steht auch keiner. Sonst
        # zählte dort eine Zahl herunter, die nichts mehr bewirkt.
        if zustand["state"] == "off" and entity_id in self._sleep:
            await self._set_sleep(entity_id, None)
        await self.hub.registry.update_state(entity_id, zustand, available=available)

    # ── Einschlaf-Timer ────────────────────────────────────────────────────

    async def _push_sleep(self, tv_id: str, bis: float | None) -> None:
        """Den Timer-Stand auf beide Kacheln schreiben.

        Der Fernseher und seine Timer-Entität zeigen denselben Timer –
        egal, von welcher der beiden er gestellt wurde. Eine Kachel, die
        weiterzählt, während die andere «aus» sagt, wäre schlimmer als
        keine zweite Kachel.
        """
        await self.hub.registry.update_state(tv_id, {"sleep_until": bis})
        timer_id = self._timer_of.get(tv_id)
        if timer_id is not None:
            await self.hub.registry.update_state(
                timer_id,
                {"sleep_until": bis, "state": "on" if bis is not None else "off"},
            )
        # Und in die Ablage, damit ein Neustart ihn nicht verschluckt.
        self.hub.data.set(
            SLEEP_KEY, timer_ablage(self.hub.data.get(SLEEP_KEY), tv_id, bis)
        )

    async def _set_sleep(self, entity_id: str, minutes: Any) -> None:
        """Timer setzen, verlängern oder abbrechen.

        Er lebt im Hub und nicht in der App: Wer einschläft, sperrt sein
        Telefon - ein Timer, der davon abhinge, wäre keiner.
        """
        laufend = self._sleep.pop(entity_id, None)
        if laufend is not None:
            laufend.cancel()

        try:
            zahl = int(minutes) if minutes is not None else 0
        except (TypeError, ValueError) as err:
            raise ValueError(
                "sleep_timer braucht data.minutes als Zahl (0 = aus)"
            ) from err

        if zahl <= 0:
            await self._push_sleep(entity_id, None)
            return

        bis = time.time() + zahl * 60
        await self._push_sleep(entity_id, bis)
        self._sleep[entity_id] = self.start_task(self._sleep_loop(entity_id, zahl * 60))

    async def _sleep_loop(self, entity_id: str, seconds: float) -> None:
        try:
            await asyncio.sleep(seconds)
        except asyncio.CancelledError:
            raise
        self._sleep.pop(entity_id, None)
        await self._push_sleep(entity_id, None)
        remote = self._remotes.get(entity_id)
        if remote is not None and remote.is_on:
            self.log.info("Einschlaf-Timer abgelaufen: %s geht aus", entity_id)
            try:
                self._taste(entity_id, remote, "KEYCODE_POWER")
            except ConnectionError as err:
                # Niemand steht davor, den man fragen könnte – der Timer ist
                # ohnehin schon abgeräumt. Also nur notieren.
                self.log.warning("Einschlaf-Timer konnte %s nicht ausschalten: %s",
                                 entity_id, err)

    # ── Hub → Gerät ────────────────────────────────────────────────────────

    async def handle_command(self, entity: Entity, command: str, data: dict[str, Any]) -> None:
        # Die Timer-Kachel kann genau eines: den Einschlaf-Timer ihres
        # Fernsehers stellen. Der Timer selbst läuft unter der TV-Id –
        # es gibt nur einen, egal von welcher Kachel gestellt.
        tv_id = self._tv_of.get(entity.id)
        if tv_id is not None:
            if command != "sleep_timer":
                raise ValueError("Die Timer-Kachel kennt nur sleep_timer")
            if self._remotes.get(tv_id) is None:
                raise ConnectionError(absage(self._gekoppelt.get(tv_id, True)))
            await self._set_sleep(tv_id, data.get("minutes"))
            return
        remote = self._remotes.get(entity.id)
        if remote is None:
            gekoppelt = self._gekoppelt.get(entity.id, True)
            if gekoppelt and command in ("turn_off", "pause"):
                # Ein gekoppelter Fernseher, den der Hub nicht erreicht,
                # ist vom Netz - und damit aus. «Mach ihn aus» ist dann
                # ein erfüllter Wunsch, kein Fehler.
                #
                # Das zu melden hielt einen ganzen Ablauf an: «Niemand
                # mehr zuhause» schaltet zwei Fernseher und ein Dutzend
                # Boxen ab und schliesst zuletzt die Türe. Ein Gerät, das
                # ohnehin schon aus war, brachte den Rest zum Stehen.
                #
                # Nur bei gekoppelten Geräten: Eine fehlende Kopplung ist
                # ein Einrichtungsfehler, den man sehen muss - da hilft
                # kein Schweigen.
                self.log.info(
                    "%s ist nicht erreichbar - «%s» gilt als erledigt",
                    entity.label,
                    command,
                )
                if command == "turn_off":
                    # Ein Beamer, dessen Fernbedienung fehlt, kann trotzdem
                    # laufen: ADB erreicht ihn auf einem zweiten Weg.
                    await self._beamer_standby(entity)
                return
            if gekoppelt and command in ("turn_on", "toggle") and self._wecker(entity):
                return
            raise ConnectionError(absage(gekoppelt))
        if command == "toggle":
            command = "turn_off" if entity.state.get("state") == "on" else "turn_on"
        if command == "turn_on" and leitung_offen(remote) is False and self._wecker(entity):
            # Die Fernbedienung gibt es noch, ihre Leitung nicht mehr -
            # der Beamer ist seit dem letzten Abend aus.
            return
        if command == "turn_on":
            # Die Leitung sieht offen aus - das heisst beim Beamer wenig:
            # Fällt er im Standby vom WLAN, schliesst niemand sie, und
            # die Power-Taste unten verschwindet lautlos. Der Dienst
            # klopft darum selbst an und weckt, wenn keiner aufmacht.
            self._wecker(entity, sicher=False)
        if command in ("turn_on", "turn_off"):
            # Es gibt nur eine Power-Taste; nichts tun, wenn der Zustand schon stimmt.
            if (command == "turn_on") != bool(remote.is_on):
                try:
                    self._taste(entity.id, remote, "KEYCODE_POWER")
                except ConnectionError:
                    # Gemeldet (Punkt 795): «Beamer Büro: Fernseher nicht
                    # erreichbar», und der Beamer lief weiter. Seine
                    # Fernbedienungsleitung war zu, er selbst nicht. Nur
                    # beim Ausschalten und nur beim Beamer gibt es den
                    # zweiten Weg; jeder andere Fernseher behält seine
                    # Absage - er bliebe im Standby im Netz, eine zu
                    # gewesene Leitung wäre dort eine Störung.
                    if command == "turn_on" or not await self._beamer_standby(entity):
                        raise
            return
        if command == "launch_app":
            app = data.get("app")
            if not app:
                raise ValueError("launch_app braucht data.app (Paket-ID oder Link)")
            ziel = app_link(str(app))
            self._senden(entity.id, lambda: remote.send_launch_app_command(ziel))
            # Wie bei den Tasten: Auch das Gelingen protokollieren - ein
            # leeres Log unterscheidet nicht zwischen «alles gut» und
            # «kam nie an», und genau dazwischen sucht man hier.
            self.log.info("App-Start %s an %s gesendet (%s)", app, entity.id, ziel)
            return
        if command == "sleep_timer":
            await self._set_sleep(entity.id, data.get("minutes"))
            return
        self._taste(entity.id, remote, KEYMAP[command])

    async def _beamer_standby(self, entity: Entity) -> bool:
        """«Aus» für den Beamer über ADB, wenn seine Fernbedienung nicht kann.

        ``True``: Der Beamer ist damit aus oder auf dem Weg dorthin - die
        Absage der Kachel entfällt. ``False``: kein Beamer, die Absage
        bleibt. Der Beamerdienst entscheidet, ob es «der Beamer» ist
        (Adresse), und meldet auch einen Beamer, den ADB nicht mehr
        erreicht, als erledigt: Ausgeschaltet ist er vom Netz.
        """
        geraet = self._geraete.get(entity.id) or {}
        dienst = getattr(self.hub, "beamer", None)
        standby = getattr(dienst, "standby_fuer", None)
        if not callable(standby):
            return False
        antwort = await standby(
            str(geraet.get("host") or ""), f"«{entity.label}» sollte ausgehen"
        )
        return antwort is not None

    def _wecker(self, entity: Entity, sicher: bool = True) -> bool:
        """Ein Gerät einschalten, das der Hub über das Netz nicht erreicht.

        Ein Fernseher im Standby bleibt im Netz und hört auf die
        Power-Taste. Ein Beamer nicht: Ausgeschaltet ist der XGIMI vom
        Netz, und nur sein Bluetooth-Wecker holt ihn zurück - den führt
        der Beamerdienst (Punkt 753). Ist dieses Gerät der dort
        eingetragene Beamer, geht «Einschalten» an ihn (Punkt 768).
        ``False`` heisst: kein Beamer, es bleibt bei der üblichen Absage.
        """
        geraet = self._geraete.get(entity.id) or {}
        dienst = getattr(self.hub, "beamer", None)
        fragen = getattr(dienst, "wecken_fuer", None)
        if not callable(fragen):
            return False
        anlass = f"«{entity.label}» sollte angehen"
        host = str(geraet.get("host") or "")
        if not sicher:
            # Nur ein Verdacht: Ohne Wecker bleibt es bei der Taste, und
            # eine Absage wäre hier falsch - vielleicht läuft er ja.
            return bool(fragen(host, anlass, sicher=False))
        antwort = fragen(host, anlass)
        if antwort is None:
            return False
        if antwort is False:
            raise ConnectionError(beamer.OHNE_WECKER)
        self.log.info("%s ist aus - der Bluetooth-Wecker des Beamers ist angestossen", entity.label)
        return True

    def _taste(self, entity_id: str, remote: Any, key: str) -> None:
        # Erst nachsehen, ob die Leitung steht: Eine Taste in eine
        # zumachende Verbindung verschwindet lautlos (siehe
        # `leitung_offen`). Eine Absage ist besser als ein «erledigt»,
        # das nichts bewirkt hat.
        if leitung_offen(remote) is False:
            self.log.info(
                "Taste %s an %s nicht gesendet – die Leitung ist zu", key, entity_id
            )
            raise ConnectionError(absage(self._gekoppelt.get(entity_id, True)))
        self._senden(entity_id, lambda: remote.send_key_command(key))
        # Auch das Gelingen protokollieren, nicht nur den Fehlschlag. Ein
        # leeres Log war doppeldeutig: «alles gut» und «es kam nie eine
        # Taste an» sahen gleich aus - und genau zwischen diesen beiden
        # wurde bei der Fehlersuche im Haus unterschieden. Tasten drückt
        # man einzeln; das Log verkraftet eine Zeile pro Druck.
        self.log.info("Taste %s an %s gesendet", key, entity_id)

    def _senden(self, entity_id: str, tun: Any) -> None:
        """Etwas an den Fernseher schicken – und Fehlschläge übersetzen.

        ``send_key_command`` ist nicht blockierend: Es legt die Taste in
        den Puffer und kommt sofort zurück. Ist die Verbindung inzwischen
        weg – der Fernseher wurde vom Netz genommen, das WLAN hakt, die
        Wiederverbindung läuft gerade –, wirft es ``ConnectionClosed``.
        Ungefiltert stand das dann als «Called send_key_command after
        disconnect» in der App: richtig, aber unbrauchbar.
        """
        try:
            tun()
        except Exception as err:
            # Am Namen und nicht am Typ: `androidtvremote2` wird bewusst
            # erst in `_device_loop` importiert, damit der Hub auch ohne
            # die Bibliothek startet (und die Tests ohne sie laufen). Ein
            # `except ConnectionClosed` hier oben bräuchte sie zur
            # Ladezeit des Moduls.
            if type(err).__name__ != "ConnectionClosed":
                raise
            # Die Verbindung ist weg; `keep_reconnecting` versucht es von
            # sich aus weiter. Hier zählt nur, dass die Taste nicht ankam.
            self.log.info("Taste an %s ging ins Leere: %s", entity_id, err)
            raise ConnectionError(
                absage(self._gekoppelt.get(entity_id, True))
            ) from err


INTEGRATION = AndroidTvIntegration


# ── Pairing-Helfer ─────────────────────────────────────────────────────────
# Aufruf:  python -m homepilot.integrations.androidtv -c config.yaml
# Liest die androidtv-Geräte aus der Konfiguration, prüft jede Kopplung und
# holt fehlende PINs interaktiv nach – mit exakt denselben Zertifikatspfaden,
# die der Hub später benutzt.


async def _pair_one(
    host: str, name: str, certfile: str, keyfile: str, neu: bool = False
) -> bool:
    from androidtvremote2 import AndroidTVRemote, CannotConnect, InvalidAuth

    if neu:
        # Die alten Dateien beiseite, nicht löschen: Wer «neu» sagt und
        # die Kopplung dann doch abbricht, soll zum alten Stand zurück
        # können.
        for datei in (certfile, keyfile):
            if Path(datei).exists():
                Path(datei).rename(datei + ".alt")
                print(f"  {datei} → {datei}.alt")

    remote = AndroidTVRemote("homepilot", certfile, keyfile, host)
    await remote.async_generate_cert_if_missing()
    try:
        await remote.async_connect()
        remote.disconnect()
        # Die Abkürzung, die einen ganzen Abend gekostet hat: «verbindet
        # noch» heisst nicht «ist noch als Eingabegerät geführt». Nach dem
        # Datenlöschen des Remote-Dienstes am Fernseher nahm der Dienst
        # unsere TLS-Verbindung weiter an, warf aber jede Taste stumm weg -
        # und dieser Helfer sagte trotzdem «bereits gekoppelt» und
        # koppelte nie neu. Deshalb gibt es jetzt --neu, und deshalb steht
        # der Hinweis hier.
        print(f"✓ {name} ({host}) ist bereits gekoppelt.")
        print("  (Verbindet er, aber Tasten wirken nicht: --neu erzwingt")
        print("   eine frische Kopplung mit neuem Zertifikat.)")
        return True
    except CannotConnect as err:
        print(f"✗ {name} ({host}) nicht erreichbar: {err}")
        print("  Ist der Fernseher an und im selben Netz?")
        return False
    except InvalidAuth:
        pass

    print(f"→ Kopple {name} ({host}) – auf dem Fernseher erscheint gleich ein Code.")
    try:
        await remote.async_start_pairing()
        code = input("  Code vom Fernseher: ").strip()
        await remote.async_finish_pairing(code)
    except Exception as err:
        print(f"✗ Kopplung fehlgeschlagen: {err}")
        return False
    finally:
        remote.disconnect()
    print(f"✓ {name} ({host}) gekoppelt.")
    return True


async def _pair_main(config_path: str, only_host: str | None, neu: bool = False) -> int:
    from ..core.config import load_config

    config = load_config(config_path)
    blocks = [b for b in config.integrations if b.get("integration") == "androidtv"]
    if not blocks:
        print("Kein androidtv-Block in der Konfiguration gefunden.")
        return 1
    block = blocks[0]
    cert_dir = block.get("cert_dir") or str(Path(str(config.data_file)).parent)
    Path(cert_dir).mkdir(parents=True, exist_ok=True)

    ok = True
    for device in block.get("devices") or []:
        host = str(device.get("host"))
        if only_host and host != only_host:
            continue
        certfile, keyfile = cert_paths(cert_dir, host)
        if not await _pair_one(host, device.get("name", host), certfile, keyfile, neu=neu):
            ok = False
    return 0 if ok else 1


async def _tasten_main(config_path: str, taste: str | None, debug: bool = False) -> int:
    """Was zwischen Hub und Fernseher wirklich passiert – roh.

    Der Anlass: «Die Fernbedienung funktioniert immer noch nicht.» Die
    App schickt nachweislich, der Hub nimmt an – und der Fernseher tut
    nichts. Dazwischen liegen drei Dinge, die man von aussen nicht
    unterscheiden kann: keine Kopplung, keine Verbindung, oder eine
    Taste, die in einer zumachenden Leitung verschwindet (siehe
    ``leitung_offen``).

    Hier sieht man alle drei auf einmal – und kann eine Taste von Hand
    schicken, ohne App dazwischen.
    """
    from ..core.config import load_config

    config = load_config(config_path)
    blocks = [b for b in config.integrations if b.get("integration") == "androidtv"]
    if not blocks:
        print(f"In {config_path} steht kein androidtv-Block.")
        return 1

    # Erst nach der Konfiguration: Ein Werkzeug zur Fehlersuche, das
    # selbst mit einem Traceback abbricht, ist keins.
    try:
        from androidtvremote2 import AndroidTVRemote, CannotConnect, InvalidAuth
    except ImportError:
        print("androidtvremote2 fehlt – installieren mit: pip install androidtvremote2")
        return 1

    if debug:
        # Das Debug-Log der Bibliothek ist hier die eigentliche Auskunft:
        # Beim Verbinden meldet der Fernseher, was er kann («Device
        # supports: [...]») - fehlt dort KEY, ignoriert er jede Taste,
        # und die Bibliothek weiss sogar die Abhilfe (Android TV Remote
        # Service: Daten löschen, neu koppeln). Ohne Debug sieht man von
        # alldem nichts.
        logging.basicConfig(
            level=logging.DEBUG, format="%(asctime)s %(name)s %(message)s"
        )
    block = blocks[0]
    cert_dir = block.get("cert_dir") or str(Path(str(config.data_file)).parent)

    for device in block.get("devices") or []:
        host = str(device.get("host"))
        name = device.get("name", host)
        certfile, keyfile = cert_paths(cert_dir, host)
        print(f"\n{name} ({host})")
        # Mit denselben Merkmalen anmelden wie der laufende Hub - sonst
        # prüft das Werkzeug eine andere Verbindung, als das Haus benutzt.
        remote = AndroidTVRemote(
            "homepilot", certfile, keyfile, host, enable_ime=will_ime(device)
        )
        await remote.async_generate_cert_if_missing()
        try:
            await remote.async_connect()
        except InvalidAuth:
            print(f"  ✗ {PAIR_HINT}")
            continue
        except CannotConnect as err:
            print(f"  ✗ nicht erreichbar: {err}")
            print("    Ist der Fernseher an und im selben Netz?")
            continue
        print("  ✓ verbunden")
        print(f"    eingeschaltet: {remote.is_on}")
        print(f"    Vordergrund:   {remote.current_app}")
        print(f"    Leitung offen: {leitung_offen(remote)}")
        if taste:
            # Ohne KEYCODE_ davor geht auch: Die Bibliothek setzt es
            # selbst davor, und die Home-Assistant-Liste schreibt sie so.
            print(f"    sende {taste} …")
            try:
                remote.send_key_command(taste)
            except Exception as err:
                print(f"    ✗ abgewiesen: {type(err).__name__}: {err}")
            else:
                # Kurz warten: `send_key_command` puffert nur.
                await asyncio.sleep(0.5)
                print(f"    ✓ rausgeschickt, Leitung danach: {leitung_offen(remote)}")
                print("      Tut der Fernseher nichts, liegt es an ihm oder")
                print("      an der App im Vordergrund - nicht am Hub.")
        remote.disconnect()
    return 0


if __name__ == "__main__":
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="Android-TV-Kopplung für HomePilot")
    parser.add_argument("-c", "--config", required=True, help="Pfad zur config.yaml des Hubs")
    parser.add_argument("--host", help="nur diesen Fernseher koppeln")
    parser.add_argument(
        "--tasten",
        action="store_true",
        help="nicht koppeln, sondern nachsehen: Verbindung, Zustand, Leitung",
    )
    parser.add_argument(
        "--taste",
        help="mit --tasten: diese Taste schicken, z.B. DPAD_DOWN oder KEYCODE_HOME",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="mit --tasten: das Protokoll der Bibliothek zeigen – darin steht,"
        " welche Fähigkeiten der Fernseher meldet (KEY!) und was er antwortet",
    )
    parser.add_argument(
        "--neu",
        action="store_true",
        help="Kopplung erzwingen: altes Zertifikat beiseitelegen und frisch"
        " koppeln – für den Fall «verbindet, aber Tasten wirken nicht»",
    )
    args = parser.parse_args()
    if args.tasten or args.taste:
        sys.exit(asyncio.run(_tasten_main(args.config, args.taste, args.debug)))
    sys.exit(asyncio.run(_pair_main(args.config, args.host, args.neu)))
