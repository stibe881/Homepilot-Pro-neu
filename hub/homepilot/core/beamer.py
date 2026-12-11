"""Beamer-Ambiente: was auf der Wand läuft und was am Beamer dafür verstellt wird.

Punkt 749 der Werkbank. Ein Beamer (XGIMI Halo+, Android TV) zeigt
Szenen - Kaminfeuer, Schlossfenster im Schneesturm, Aquarium -, die eine
Webseite zeichnet (app: ``screens/BeamerDisplay.web.tsx``). Der Hub hält
den Zustand, schiebt ihn der Anzeige zu und stellt den Beamer dafür ein.

Hier steht nur, was sich ohne Beamer und ohne Uhr entscheiden lässt: was
ein gültiger Zustand ist, wie die Eckpunkte der Trapezkorrektur aussehen
dürfen, wie man aus ``dumpsys`` liest, welche App vorn ist. Was dabei
geschieht, steht in ``core/beamerdienst.py``.

**Der Katalog der Szenen liegt in der App, nicht hier.** Die Szenen werden
dort gezeichnet (``app/src/beamer``); stünde ihre Liste ein zweites Mal im
Hub, liefen die beiden auseinander, und eine neue Szene bräuchte zwei
Lieferungen. Der Hub kennt eine Szene darum nur als Kennung mit Reglern
zwischen 0 und 1 - und prüft die Form, nicht die Bedeutung.

**Die Bildeinstellungen sind Befehlslisten, keine festen Schlüssel.** Wie
ein XGIMI Helligkeit und Bildmodus über ADB entgegennimmt, ist nirgends
dokumentiert und unterscheidet sich je Firmware. Darum stehen «Film»
(der Normalzustand) und die Szenenprofile als Listen von ADB-Befehlen in
den Einstellungen; ``python -m homepilot.xgimicheck`` hilft, die Schlüssel
am eigenen Gerät zu finden. Eine feste Liste hier wäre geraten gewesen -
und ein geratener Befehl an einem fremden Gerät ist schlimmer als keiner.
"""

from __future__ import annotations

import re
import shlex
from typing import Any
from urllib.parse import quote, urlsplit

from .verbindungen import gueltiger_host

#: Wo die Dinge in der Datendatei liegen.
STORE_EINSTELLUNGEN = "beamer_einstellungen"
STORE_ZUSTAND = "beamer_zustand"
STORE_SZENEN = "beamer_szenen"
STORE_SCHLUESSEL = "beamer_schluessel"

#: Das Format der Projektion: ein Fenster an der Wand oder die ganze Wand.
#: Jedes hat seine eigenen Eckpunkte - ein Fenster sitzt anders als ein
#: Panorama, und wer das eine ausgerichtet hat, will das andere nicht
#: verlieren.
TYPEN = ("fenster", "panorama")

#: Die Tonspuren des Ambientes. Die Anzeige erzeugt sie selbst (Web Audio);
#: der Hub reicht nur die Lautstärken durch.
TONSPUREN = ("wind", "feuer", "regen", "wasser", "meer")

#: Die Namen der Bildprofile, die eine Szene verlangen kann. «film» ist
#: der Normalzustand und kein Szenenprofil.
PROFILE = ("nacht", "warm", "kuehl", "party")

MAX_BEFEHLE = 20
MAX_BEFEHL_LAENGE = 300
MAX_PARAMETER = 16
MAX_EIGENE = 40
SCHLAF_WAHL = (15, 30, 45, 60, 90, 120)
#: Wie lange Bild und Ton am Ende des Sleep-Timers ausblenden (Sekunden).
AUSBLENDEN_SEKUNDEN = 20.0

#: Wie weit ein Eckpunkt über den Bildrand hinaus darf (Anteil der Breite
#: bzw. Höhe). Etwas Spiel braucht es - wer schräg projiziert, zieht eine
#: Ecke nach aussen -, aber ein Punkt weit draussen ist ein Tippfehler und
#: ergäbe ein Bild, das niemand mehr findet.
ECKEN_SPIEL = 0.5

ECKEN_STANDARD: list[list[float]] = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]

_KENNUNG = re.compile(r"[a-z0-9][a-z0-9_:\-]{0,63}")
_FARBE = re.compile(r"#[0-9a-fA-F]{6}")
_MAC = re.compile(r"(?:[0-9a-fA-F]{2}[:\-]){5}[0-9a-fA-F]{2}")
_PAKET = re.compile(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+")
_AKTIVITAET = re.compile(r"[A-Za-z0-9_.$/]{1,200}")
# «mCurrentFocus=Window{1a2b u0 com.plexapp.android/com.plexapp.MainActivity}»
_FOKUS = re.compile(
    r"m(?:CurrentFocus|FocusedApp)=.*?\s([A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+)/"
)


class BeamerFehler(ValueError):
    """Eine Eingabe, die nicht stimmt - mit einem Satz, den die App zeigen kann."""


def _anteil(wert: Any, ersatz: float, tief: float = 0.0, hoch: float = 1.0) -> float:
    """Eine Zahl zwischen zwei Grenzen - Unsinn wird zum Ersatz (rein, testbar)."""
    try:
        zahl = float(wert)
    except (TypeError, ValueError):
        return ersatz
    if zahl != zahl:  # NaN
        return ersatz
    return max(tief, min(hoch, zahl))


# ── Einstellungen ──────────────────────────────────────────────────────


def befehle_lesen(roh: Any) -> list[str]:
    """Eine Liste von ADB-Befehlen, bereinigt (rein, testbar).

    Leere Zeilen und Kommentare («# …») fallen heraus. Mehr als zwanzig
    sind keine Bildeinstellung mehr, sondern ein Skript - das gehört nicht
    in ein Einstellungsfeld.
    """
    if isinstance(roh, str):
        roh = roh.splitlines()
    if not isinstance(roh, list):
        return []
    raus: list[str] = []
    for zeile in roh:
        text = str(zeile or "").strip()
        if not text or text.startswith("#"):
            continue
        raus.append(text[:MAX_BEFEHL_LAENGE])
        if len(raus) >= MAX_BEFEHLE:
            break
    return raus


# ── Einschalten ────────────────────────────────────────────────────────
#
# Gemeldet aus dem Haus: «Wenn ich ein Video abspiele, schaltet sich der
# Beamer nicht ein.» Der Hub weckte bis dahin mit Wake-on-LAN und über
# ADB - beides geht übers Netz, und ein ausgeschalteter XGIMI ist nicht
# im Netz. Er hört nur noch auf eines: das Bluetooth-Signal, das seine
# Fernbedienung beim Druck auf «Ein» sendet. Der Rechner des Hubs hat
# kein Bluetooth (eine VM); senden kann es ein kleiner ESP32 neben dem
# Beamer, den der Hub über eine Adresse anstösst (docs/beamer.md).

#: So lange gilt Schweigen noch als «er fährt gerade hoch».
WECK_GEDULD = 10.0


#: Der Knopf, den die Vorlage `deploy/esphome/xgimi-wecker.yaml` anlegt.
WECK_PFAD = "/button/wecken/press"


def weck_adresse_lesen(roh: Any) -> str:
    """Die Adresse des Weckers, ergänzt um das, was fehlt (rein, testbar).

    Gemeldet aus dem Haus: Der Wecker war gebaut und eingetragen, sein
    Taster schaltete den Beamer ein - der Hub tat es nicht. Wer nur
    «192.168.1.90» eintrug, hatte danach ein leeres Feld (die Adresse fiel
    still durch), und wer «http://192.168.1.90» eintrug, liess den Hub die
    Startseite des Weckers aufrufen statt seines Knopfs. Beides sieht für
    den, der es eintippt, richtig aus. Darum ergänzt der Hub: ohne
    ``http://`` kommt es davor, ohne Pfad der Knopf der Vorlage dahinter.
    Ein eigener Pfad bleibt, wie er ist.
    """
    text = str(roh or "").strip()
    if not text or re.search(r"\s", text):
        return ""
    if "://" not in text:
        text = f"http://{text}"
    treffer = re.fullmatch(r"(https?://[A-Za-z0-9.\-]{1,253}(?::\d{1,5})?)(/[^\s]*)?", text)
    if treffer is None:
        return ""
    stamm, pfad = treffer.group(1), treffer.group(2) or ""
    if pfad in ("", "/"):
        pfad = WECK_PFAD
    return (stamm + pfad)[:300]


def weck_hinweis(hat_wecker: bool, wecker_fehler: str = "") -> str:
    """Was dasteht, solange der Beamer nach dem Wecken schweigt (rein, testbar).

    Kein Fehler, sondern eine Auskunft, was jetzt zu tun ist: Der Hub
    wartet weiter, und sobald der Beamer läuft, beginnt die Szene.
    """
    if hat_wecker and wecker_fehler:
        return (
            f"Der Bluetooth-Wecker antwortet nicht ({wecker_fehler}). Den Beamer mit der "
            "Fernbedienung einschalten - die Szene startet dann von selbst."
        )
    if hat_wecker:
        return "Das Wecksignal ist gesendet - der Beamer fährt hoch, die Szene startet gleich von selbst."
    return (
        "Der Beamer ist aus. Übers Netz lässt er sich nicht einschalten - er hört dann nur auf seine "
        "Fernbedienung. Bitte dort einschalten; die Szene startet danach von selbst."
    )


def weck_absage(minuten: int, hat_wecker: bool) -> str:
    """Der Satz, wenn der Beamer auch nach langem Warten nicht kam (rein, testbar)."""
    wie = (
        "Der Bluetooth-Wecker hat ihn nicht erreicht - steht er nah genug, und stimmt sein Kennwert?"
        if hat_wecker
        else "Einschalten kann ihn nur seine Fernbedienung (oder ein Bluetooth-Wecker, siehe «Beamer einrichten»)."
    )
    return f"Der Beamer antwortet nicht - auch nach {minuten} Minuten nicht. {wie}"


# ── Mit einem Gerät einschalten ────────────────────────────────────────
#
# «Wenn ich die PlayStation einschalte, schaltet sich der Beamer nicht
# ein.» Über das HDMI-Kabel (CEC, weiter unten) geht es am Halo+ nicht:
# Im Haus ausprobiert, alle Schalter standen richtig, die PlayStation war
# am Beamer zu sehen - und er blieb aus. Ausgeschaltet hört er nicht aufs
# Kabel. Also sieht der Hub selbst zu: Geht eines der gewählten Geräte
# an, stösst er den Bluetooth-Wecker an.

#: Was als «läuft» gilt. Eine PlayStation meldet «on», ein Fernseher
#: auch «playing» oder «paused»; «idle» und «standby» sind es nicht.
_LAEUFT = frozenset({"on", "playing", "paused"})

#: So lange klopft der Hub, wenn ein Gerät den Beamer wecken soll. Kürzer
#: als beim Start einer Szene: Dort wartet jemand vor der App, hier nicht.
WECK_GERAETE_FRIST = 120.0


def weck_geraete_lesen(roh: Any) -> list[str]:
    """Die Geräte, die den Beamer mit einschalten - Kennungen, ohne Doppelte (rein, testbar)."""
    if not isinstance(roh, list):
        return []
    raus: list[str] = []
    for eintrag in roh:
        kennung = str(eintrag or "").strip()
        if kennung and kennung not in raus:
            raus.append(kennung)
    return raus[:10]


def geht_an(alt: Any, neu: Any) -> bool:
    """Ist das Gerät gerade angegangen? (rein, testbar)

    Nur der Wechsel zählt. Eine PlayStation, die läuft und ihr Spiel
    wechselt, meldet sich auch - sie soll den Beamer nicht jedes Mal
    anstossen, den jemand vielleicht mit Absicht ausgeschaltet hat.
    """
    vorher = str((alt or {}).get("state") or "") if isinstance(alt, dict) else ""
    nachher = str((neu or {}).get("state") or "") if isinstance(neu, dict) else ""
    return nachher in _LAEUFT and vorher not in _LAEUFT


#: Das Wort im Feld «Nach dem Einschalten», das kein ADB-Befehl ist,
#: sondern ein Auftrag an den Hub: den HDMI-Eingang beim Beamer erfragen
#: und dorthin schalten (`hdmi_eingaenge`, `hdmi_befehle`).
HDMI_MARKE = "hdmi"

#: Die Fernbedienungstaste «HDMI 1» (KEYCODE_TV_INPUT_HDMI_1) - der
#: Notbehelf, wenn der Beamer keinen HDMI-Eingang nennt.
HDMI_TASTE = "input keyevent 243"

#: Was der Hub nach dem Wecken schickt, solange niemand etwas anderes
#: eingetragen hat.
NACH_WECKEN_VORGABE = [HDMI_MARKE]

#: So lange nach der ersten Antwort wartet der Hub damit: Der Beamer
#: antwortet über ADB, bevor seine Oberfläche steht, und ein Wechsel in
#: den Startbildschirm hinein geht verloren.
NACH_WECKEN_PAUSE = 6.0

#: Womit der Hub die Eingänge erfragt.
HDMI_FRAGE = "dumpsys tv_input"

_HDMI_EINGANG = re.compile(r"[\w.]+/[\w.$]*hdmi[\w.$]*/HW\d+", re.IGNORECASE)


def nach_wecken_lesen(roh: Any) -> list[str]:
    """Die Befehle nach dem Einschalten - ohne Eintrag die Vorgabe (rein, testbar).

    Gemeldet aus dem Haus: «PS zocken» schaltet Beamer und PlayStation
    ein, «aber ich muss noch manuell auf HDMI wechseln». Der Beamer
    startet in seine eigene Oberfläche; wer ihn für die Konsole weckt,
    will das Bild der Konsole. ``None`` (nie eingestellt) ergibt die
    Vorgabe, eine **leere** Liste heisst «nichts schicken» - sonst liesse
    es sich nicht abstellen.

    Die erste Vorgabe war die blosse Taste «HDMI 1»; der Halo+ im Haus
    nahm sie nicht. Wer genau sie gespeichert hat, hat sie nie gewählt -
    sie wird zur heutigen Vorgabe.
    """
    if roh is None:
        return list(NACH_WECKEN_VORGABE)
    befehle = befehle_lesen(roh)
    return list(NACH_WECKEN_VORGABE) if befehle == [HDMI_TASTE] else befehle


def hdmi_eingaenge(auskunft: str) -> list[str]:
    """Die HDMI-Eingänge aus ``dumpsys tv_input``, angeschlossene zuerst (rein, testbar).

    Die Taste «HDMI 1» zu raten ging am Halo+ nicht. Android TV führt
    seine Eingänge aber selbst, mit Kennungen wie
    ``com.mediatek.tvinput/.hdmi.HDMIInputService/HW5`` - welche Nummer
    es ist, weiss nur das Gerät. ``state: 0`` hinter einer Kennung
    heisst: Dort hängt etwas dran.
    """
    funde: list[str] = []
    verbunden: list[str] = []
    for zeile in str(auskunft or "").splitlines():
        for kennung in _HDMI_EINGANG.findall(zeile):
            if kennung not in funde:
                funde.append(kennung)
            if re.search(r"state:\s*0\b", zeile) and kennung not in verbunden:
                verbunden.append(kennung)
    return [*verbunden, *(k for k in funde if k not in verbunden)]


#: Die App, mit der ein XGIMI sein HDMI-Bild zeigt, und ihr Aufruf - am
#: Halo+ im Haus ausgelesen (`dumpsys package com.xgimi.xhplayer`).
XGIMI_HDMI = "-a com.xgimi.action.hdmiPlayer -n com.xgimi.xhplayer/.InputActivity"


def hdmi_befehle(eingang: str) -> list[str]:
    """Die ADB-Befehle, die auf diesen Eingang schalten - der Reihe nach zu versuchen (rein, testbar).

    Zuerst der übliche Weg auf Android TV: die Adresse des Eingangs
    ansehen lassen - die Fernseh-App des Geräts nimmt sie und zeigt sein
    Bild. Der Halo+ im Haus hat keine solche App («unable to resolve
    Intent»); er zeigt HDMI über seine eigene, und die muss man beim
    Namen nennen. Ohne die Adresse des Eingangs geht sie zwar auf,
    bleibt aber schwarz - am Gerät ausprobiert: erst mit beidem kam das
    Bild der PlayStation.
    """
    adresse = "content://android.media.tv/passthrough/" + quote(eingang, safe="")
    befehle = [f"am start -a android.intent.action.VIEW -d {adresse} -f 0x10000000"]
    if eingang.startswith("com.xgimi."):
        befehle.append(f"am start {XGIMI_HDMI} -d {adresse} -f 0x10000000")
    return befehle


def hdmi_satz(eingang: str, fehler: str = "") -> str:
    """Was nach dem Wechsel in den Beamer-Einstellungen steht (rein, testbar).

    Ohne diesen Satz wüsste niemand, ob der Hub es versucht hat: Der
    Beamer bleibt in seiner Oberfläche, und es gibt drei Gründe dafür.
    """
    if fehler:
        return f"Auf HDMI liess er sich nicht stellen ({fehler[:160]})."
    if not eingang:
        return "Er nennt keinen HDMI-Eingang - versucht ist die Taste «HDMI 1»."
    return f"Auf HDMI gestellt ({eingang.rsplit('/', 1)[-1]})."


def weck_geraet_satz(name: str, ergebnis: str, wecker_fehler: str = "", anlass: str = "") -> str:
    """Was nach «Gerät ging an» mit dem Beamer geschah (rein, testbar).

    `ergebnis`: ``lief`` (er war schon an), ``geweckt``, ``stumm`` (kam
    nicht) oder ``ohne`` (kein Wecker eingetragen). Der Satz steht in den
    Beamer-Einstellungen - sonst wüsste niemand, ob der Hub das
    Einschalten überhaupt bemerkt hat. `anlass` ersetzt den Satzanfang,
    wenn kein Gerät anging, sondern jemand den Beamer selbst einschalten
    wollte (Punkt 768).
    """
    kopf = anlass or f"{name} ging an"
    if ergebnis == "lief":
        return f"{kopf} - der Beamer lief schon."
    if ergebnis == "geweckt":
        return f"{kopf} - der Beamer ist geweckt."
    if ergebnis == "ohne":
        return (
            f"{kopf} - aber es ist kein Bluetooth-Wecker eingetragen, "
            "und anders lässt sich der Beamer nicht einschalten."
        )
    if wecker_fehler:
        return f"{kopf} - der Bluetooth-Wecker antwortet nicht ({wecker_fehler})."
    return (
        f"{kopf} - der Wecker hat gesendet, der Beamer kam nicht. "
        "Steht der Wecker nah genug, und ist die Fernbedienung angelernt?"
    )


#: Was «Einschalten» an der Kachel eines Beamers antwortet, für den kein
#: Wecker eingetragen ist (Punkt 768). Der Satz sagt, warum es nicht geht
#: und wo man es ändert - «ist er am Strom und im selben Netz?» schickte
#: jemanden zum Stecker, an dem nichts fehlte.
OHNE_WECKER = (
    "Der Beamer ist ausgeschaltet und dann nicht im Netz – er hört nur auf das "
    "Bluetooth-Signal seiner Fernbedienung. Mit einem Bluetooth-Wecker schaltet ihn "
    "der Hub ein: Beamer → «Beamer einrichten» → «Adresse eines Bluetooth-Weckers»."
)


def wecker_probe_satz() -> str:
    """Was nach einem geglückten «Wecker testen» dasteht (rein, testbar)."""
    return (
        "Der Wecker hat geantwortet. Leuchtet er blau, sendet er - der Beamer sollte jetzt "
        "angehen. Leuchtet er rot, kennt er die Fernbedienung noch nicht: seinen Taster zwei "
        "Sekunden halten und bei ausgeschaltetem Beamer die Ein-Taste der Fernbedienung drücken."
    )


# ── HDMI-CEC: die Quelle weckt den Beamer ──────────────────────────────
#
# «Wenn ich die PlayStation einschalte, schaltet sich der Beamer nicht
# ein. Ich muss ihn immer selber einschalten.» Verkabelt ist es so:
# PlayStation und Switch an der Hue Sync Box, die Box am Beamer.
#
# Übers Netz kann der Hub den Beamer nicht einschalten (siehe oben). Das
# HDMI-Kabel kann es: Schaltet eine Quelle ein, sagt sie es über CEC
# weiter («One Touch Play»), und ein Bildschirm, der darauf hört, geht mit
# an. Ob er hört, steht in zwei Android-Einstellungen - und die erreicht
# der Hub über ADB, solange der Beamer läuft. Einmal gesetzt, braucht es
# den Hub dafür nicht mehr.

#: Was die App nennt → der Schlüssel in den Android-Einstellungen
#: (Bereich «global», Android TV bis Version 11).
CEC_SCHLUESSEL = {
    # HDMI-Steuerung überhaupt.
    "steuerung": "hdmi_control_enabled",
    # «Fernseher automatisch einschalten»: geht an, wenn eine Quelle angeht.
    "einschalten": "hdmi_control_auto_wakeup_enabled",
    # «Gerät automatisch ausschalten»: nimmt die Quellen mit in den Standby.
    "ausschalten": "hdmi_control_auto_device_off_enabled",
}


def cec_lesen_befehl() -> str:
    """Ein Befehl, der alle drei Schalter als ``name=wert`` ausgibt (rein, testbar)."""
    namen = " ".join(CEC_SCHLUESSEL.values())
    return f'for k in {namen}; do echo "$k=$(settings get global $k)"; done'


def cec_stand(text: str) -> dict[str, bool | None]:
    """Die Antwort des Beamers als an/aus/nicht gestellt (rein, testbar).

    ``None`` heisst **nicht gestellt**, nicht «gibt es nicht»: ``settings
    get`` antwortet ``null`` für jeden Schlüssel, den noch niemand
    geschrieben hat, und dann gilt die Vorgabe des Systems. Die erste
    Fassung nannte das «kennt der Beamer nicht» - am Halo+ im Haus stand
    genau der wichtige Schalter (mit angehen) so da, und der Satz darunter
    behauptete, er gehe nicht mit an. Bei Android ist die Vorgabe: ja.
    """
    werte: dict[str, str] = {}
    for zeile in str(text or "").splitlines():
        name, _, wert = zeile.strip().partition("=")
        werte[name] = wert.strip()
    return {
        kurz: (None if werte.get(name) not in ("0", "1") else werte[name] == "1")
        for kurz, name in CEC_SCHLUESSEL.items()
    }


#: Was der Beamer selbst über sein HDMI-CEC sagt - nur die Zeilen, die
#: für «wer weckt wen» zählen.
CEC_AUSKUNFT_BEFEHL = (
    "dumpsys hdmi_control | grep -iE "
    "'wake|display_name|mHdmiControlEnabled|logical_address|mActiveSource|power_status' | head -40"
)
_CEC_NAME = re.compile(r"display_name:\s*(.*?)\s+(?:power_status|physical_address|port_id)\b")
_CEC_WECKEN = re.compile(r"mAutoWakeup:\s*(true|false)", re.IGNORECASE)


def cec_auskunft(dump: str) -> dict[str, Any]:
    """Was der Beamer am HDMI-Kabel sieht (rein, testbar).

    Die Schalter sagen, ob der Beamer hören *würde*. Ob überhaupt etwas
    bei ihm ankommt, sagt die Liste der Geräte, die sich über CEC bei ihm
    gemeldet haben: Steht die PlayStation darin, reicht die Sync Box das
    Signal durch. Steht nichts darin, endet CEC an der Box - dann kann
    die PlayStation den Beamer über dieses Kabel nicht wecken, wie auch
    immer er eingestellt ist.

    ``zeilen`` ist der rohe Ausschnitt: Die Ausgabe sieht je nach
    Hersteller anders aus, und was hier nicht erkannt wird, soll man
    wenigstens lesen können.
    """
    text = str(dump or "")
    wecken = _CEC_WECKEN.search(text)
    namen: list[str] = []
    for zeile in text.splitlines():
        # Adresse 0 ist der Bildschirm selbst. Am Halo+ im Haus stand er
        # mit in der Liste («XGIMI HALO+, PlayStation 5») - gefragt ist
        # aber, wer sich bei ihm gemeldet hat.
        if re.search(r"logical_address:\s*0x0?0\b", zeile):
            continue
        for name in _CEC_NAME.findall(zeile):
            sauber = name.strip()
            if sauber and sauber not in namen:
                namen.append(sauber)
    return {
        "auto_wecken": (wecken.group(1).lower() == "true") if wecken else None,
        "geraete": namen,
        "zeilen": [zeile.strip()[:160] for zeile in text.splitlines() if zeile.strip()][:25],
    }


def cec_befehle() -> list[str]:
    """Was «einschalten» am Beamer setzt (rein, testbar).

    Nur das Hören und das Mit-Angehen. «Gerät automatisch ausschalten»
    bleibt, wie es ist: Dass der Beamer beim Ausschalten die PlayStation
    mitnimmt, ist eine eigene Entscheidung - mitten im Download will man
    das nicht.
    """
    return [
        f"settings put global {CEC_SCHLUESSEL['steuerung']} 1",
        f"settings put global {CEC_SCHLUESSEL['einschalten']} 1",
    ]


def cec_satz(stand: dict[str, bool | None]) -> str:
    """Was der Stand bedeutet, in einem Satz (rein, testbar)."""
    steuerung, einschalten = stand.get("steuerung"), stand.get("einschalten")
    if steuerung is False:
        return "HDMI-CEC ist am Beamer aus - eine Quelle kann ihn so nicht wecken."
    if einschalten is False:
        return "HDMI-CEC ist an, aber der Beamer geht nicht mit an, wenn eine Quelle einschaltet."
    if steuerung and einschalten:
        return (
            "Der Beamer hört auf HDMI-CEC und geht mit an, wenn eine Quelle einschaltet. Bleibt er trotzdem "
            "aus, kommt das Signal nicht bei ihm an (die Sync Box dazwischen) - oder er hört ausgeschaltet "
            "nicht aufs Kabel."
        )
    return (
        "Nicht eigens gestellt - dann gilt die Vorgabe des Beamers (bei Android: er geht mit an). "
        "«Am Beamer einschalten» schreibt es fest, damit es nicht an der Vorgabe hängt."
    )


def einstellungen_lesen(roh: Any) -> dict[str, Any]:
    """Die Einstellungen des Beamers, vollständig und bereinigt (rein, testbar).

    Ohne Adresse gilt der Beamer als nicht eingerichtet: Die Anzeige und
    die Szenen gehen trotzdem (in jedem Browser), nur der Hub fasst kein
    Gerät an.
    """
    roh = roh if isinstance(roh, dict) else {}
    host = str(roh.get("host") or "").strip()
    mac = str(roh.get("mac") or "").strip()
    paket = str(roh.get("browser") or "").strip()
    aktivitaet = str(roh.get("aktivitaet") or "").strip()
    profile_roh = roh.get("profile")
    profile_roh = profile_roh if isinstance(profile_roh, dict) else {}
    lichter = roh.get("lichter")
    ecken_roh = roh.get("ecken") if isinstance(roh.get("ecken"), dict) else {}
    return {
        "host": host if gueltiger_host(host) else "",
        "port": int(_anteil(roh.get("port"), 5555, 1, 65535)),
        "mac": mac.lower().replace("-", ":") if _MAC.fullmatch(mac) else "",
        # Wer den Beamer wirklich einschalten kann (siehe `weck_hinweis`).
        "weck_adresse": weck_adresse_lesen(roh.get("weck_adresse")),
        # Geht eines davon an, stösst der Hub den Wecker an.
        "weck_geraete": weck_geraete_lesen(roh.get("weck_geraete")),
        # Welche App die Anzeige zeigt. Leer heisst: der Standardbrowser des
        # Beamers - dann kann der Wachhund aber nicht wissen, welche App
        # «die Anzeige» ist, und bleibt aus.
        "browser": paket if _PAKET.fullmatch(paket) else "",
        "aktivitaet": aktivitaet if _AKTIVITAET.fullmatch(aktivitaet) else "",
        # Die Adresse, unter der der Beamer den Hub erreicht. Leer: die
        # zuletzt von einer App gesehene Hub-Adresse.
        "adresse": str(roh.get("adresse") or "").strip().rstrip("/")[:200],
        "film": befehle_lesen(roh.get("film")),
        # Was der Hub schickt, sobald der geweckte Beamer läuft.
        "nach_wecken": nach_wecken_lesen(roh.get("nach_wecken")),
        "profile": {name: befehle_lesen(profile_roh.get(name)) for name in PROFILE},
        "licht_sync": bool(roh.get("licht_sync")),
        "lichter": [str(e) for e in lichter if str(e or "").strip()][:20]
        if isinstance(lichter, list)
        else [],
        "wachhund": roh.get("wachhund", True) is not False,
        "schlaf_standby": bool(roh.get("schlaf_standby")),
        "ecken": {typ: ecken_lesen(ecken_roh.get(typ)) for typ in TYPEN},
        "aufnahmen": aufnahmen_lesen(roh.get("aufnahmen")),
    }


# ── Echte Aufnahmen ────────────────────────────────────────────────────
#
# Gezeichnete Szenen sehen gezeichnet aus. Am ersten Abend am echten
# Beamer hiess es: «Es soll echt aussehen» - und echt sieht nur aus, was
# gefilmt ist. Darum kann jede Szene eine Aufnahme tragen: ein Video, das
# der Hub einmal von einer Adresse lädt und der Beamer in Schleife spielt.
# Die gezeichnete Fassung bleibt der Ersatz, solange keine geladen ist.

#: So gross darf eine geladene Aufnahme sein. Zehn Minuten in 4K sind
#: rund ein Gigabyte; mehr braucht eine Schleife nicht.
MAX_LADEN = 2 * 1024 * 1024 * 1024
LADE_TYPEN = {
    "video/mp4": ".mp4", "video/webm": ".webm", "video/quicktime": ".mov",
    "image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp",
}
_LADE_ENDUNGEN = {".mp4", ".webm", ".mov", ".jpg", ".png", ".webp"}
#: Seiten, die ein Video zeigen, aber keine Datei sind. Die Verwechslung
#: liegt nahe genug, dass sie eine eigene Antwort verdient.
_SEITEN_STATT_DATEIEN = ("vimeo.com", "netflix.com", "tiktok.com", "twitch.tv", "dailymotion.com")
_SZENE_ID = re.compile(r"[a-z0-9_]{1,40}")


# ── YouTube herunterladen ──────────────────────────────────────────────

_YOUTUBE = re.compile(
    r"^(?:https?://)?(?:www\.|m\.|music\.)?"
    r"(?:youtu\.be/|youtube(?:-nocookie)?\.com/(?:watch\?(?:[^#]*&)?v=|embed/|shorts/|live/))"
    r"([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])"
)
#: So viele Minuten vom Anfang holt der Hub, wenn die App nichts sagt.
YOUTUBE_MINUTEN = 10
YOUTUBE_MINUTEN_MAX = 60
#: Welche Fassung geholt wird, in dieser Reihenfolge: höchstens 1080
#: Zeilen (mehr zeigt der Beamer nicht, muss es aber entschlüsseln), und
#: zuerst H.264 - das kann sein Rechner von sich aus, während er VP9 und
#: AV1 oft mühsam selbst ausrechnet. Erst wenn es das nicht gibt, alles
#: andere bis 1080; ganz zuletzt, was YouTube überhaupt hat.
YOUTUBE_FORMAT = (
    "bv*[height<=1080][vcodec^=avc1]+ba[acodec^=mp4a]/"
    "bv*[height<=1080][vcodec^=avc1]+ba/"
    "b[height<=1080][vcodec^=avc1]/"
    "bv*[height<=1080]+ba/b[height<=1080]/b"
)


def youtube_kennung(adresse: Any) -> str | None:
    """Die Kennung eines YouTube-Videos aus seiner Adresse - oder None (rein, testbar).

    Dieselbe Regel wie in der App (``youtubeKennung`` in ``lib/beamer.ts``):
    Beide müssen sich einig sein, was YouTube ist.
    """
    treffer = _YOUTUBE.match(str(adresse or "").strip())
    return treffer.group(1) if treffer else None


def youtube_minuten(roh: Any) -> int:
    """Wie viele Minuten geholt werden (rein, testbar)."""
    try:
        wert = int(roh)
    except (TypeError, ValueError):
        return YOUTUBE_MINUTEN
    return max(1, min(YOUTUBE_MINUTEN_MAX, wert))


def youtube_absage(meldung: str) -> str:
    """Was der Mensch liest, wenn YouTube nichts herausgibt (rein, testbar).

    ``yt-dlp`` meldet auf Englisch und für Leute an der Kommandozeile. Die
    Fälle, die im Haus vorkommen, bekommen einen Satz mit dem Ausweg.
    """
    klein = meldung.lower()
    if "not a bot" in klein or "sign in to confirm you" in klein:
        return (
            "YouTube verlangt von diesem Anschluss gerade eine Anmeldung («kein Roboter») und gibt "
            "das Video nicht heraus. Später noch einmal versuchen - oder es direkt über YouTube abspielen."
        )
    if "age" in klein and ("confirm" in klein or "restricted" in klein):
        return "Dieses Video hat eine Altersbeschränkung; ohne Anmeldung gibt YouTube es nicht heraus."
    if "private video" in klein or "video unavailable" in klein or "has been removed" in klein:
        return "Dieses YouTube-Video gibt es nicht mehr, oder es ist privat."
    if "live" in klein and ("stream" in klein or "event" in klein):
        return "Das ist eine Live-Übertragung - herunterladen lässt sich nur ein fertiges Video."
    if "ffmpeg" in klein:
        return "Dem Hub fehlt ffmpeg zum Zuschneiden des Videos."
    if "requested format" in klein:
        return "YouTube bietet dieses Video in keiner Fassung an, die der Hub holen kann."
    kurz = re.sub(r"\s+", " ", re.sub(r"^ERROR:\s*(\[[^\]]*\]\s*)?([\w-]{11}:\s*)?", "", meldung)).strip()[:160]
    return (
        f"YouTube hat das Video nicht herausgegeben ({kurz}). Hilft ein «Update» des Hubs nicht, "
        "lässt es sich direkt über YouTube abspielen."
    )


def lade_adresse_lesen(roh: Any) -> str:
    """Die Adresse einer Aufnahme, geprüft (rein, testbar).

    Es muss die Adresse der **Datei** sein - eine Seite, die das Video
    zeigt, ist keine. YouTube und Verwandte werden beim Namen genannt,
    statt nach dem Laden mit «das ist kein Video» zu antworten.
    """
    adresse = str(roh or "").strip()
    teile = urlsplit(adresse)
    if teile.scheme not in ("http", "https") or not teile.hostname or len(adresse) > 1000:
        raise BeamerFehler("Die Adresse muss mit http:// oder https:// beginnen.")
    if teile.username or teile.password:
        raise BeamerFehler("Eine Adresse mit Benutzername und Passwort lädt der Hub nicht.")
    host = teile.hostname.lower()
    if host in ("youtu.be", "youtube.com") or host.endswith(".youtube.com"):
        # Ein YouTube-Video holt der Hub mit yt-dlp (integrations/youtube.py) -
        # aber nur, wenn die Adresse wirklich auf ein Video zeigt.
        kennung = youtube_kennung(adresse)
        if kennung is None:
            raise BeamerFehler("Das ist keine Adresse eines YouTube-Videos - etwa https://youtu.be/….")
        return f"https://youtu.be/{kennung}"
    if any(host == seite or host.endswith("." + seite) for seite in _SEITEN_STATT_DATEIEN):
        raise BeamerFehler(
            "Das ist eine Seite, keine Videodatei. Es braucht die Adresse der Datei selbst "
            "(endet meist auf .mp4) - etwa der Download-Link bei Pexels oder Pixabay."
        )
    return adresse


def lade_endung(typ: str, adresse: str) -> str | None:
    """Welche Dateiendung zu einer Antwort gehört - oder None (rein, testbar).

    Der Typ der Antwort entscheidet. Nur wenn der Server nichts Brauchbares
    sagt («octet-stream»), zählt die Endung in der Adresse: Viele Ablagen
    liefern Videos so aus. Eine HTML-Seite kommt nie durch.
    """
    art = (typ or "").split(";")[0].strip().lower()
    if art in LADE_TYPEN:
        return LADE_TYPEN[art]
    if art in ("", "application/octet-stream", "binary/octet-stream"):
        endung = "." + urlsplit(adresse).path.rsplit(".", 1)[-1].lower()
        if endung == ".jpeg":
            return ".jpg"
        if endung in _LADE_ENDUNGEN:
            return endung
    return None


def lade_absage(status: int) -> str:
    """Was der Mensch liest, wenn eine Adresse die Datei nicht herausgibt (rein, testbar).

    «403» sagt niemandem etwas. Die Fälle, die wirklich vorkommen: Die
    Seite gibt Dateien nur an angemeldete Browser heraus (Pixabay), oder
    die Adresse stimmt nicht mehr. Beides hat denselben Ausweg - am
    Rechner herunterladen und hochladen -, und der steht in der Antwort.
    """
    if status in (401, 403, 429):
        return (
            f"Die Seite gibt die Datei nicht an den Hub heraus ({status}) - viele tun das nur "
            "für angemeldete Browser. Das Video am Rechner oder Telefon herunterladen und hier "
            "hochladen."
        )
    if status in (404, 410):
        return f"Unter dieser Adresse liegt nichts ({status}). Ist sie vollständig kopiert?"
    return f"Die Adresse antwortet mit {status} statt mit der Datei."


def anzeige_meldung_lesen(roh: Any) -> str | None:
    """Was die Anzeige über ihr Video meldet (rein, testbar).

    ``None``: keine Meldung dieser Art (ein Lebenszeichen). Ein leerer
    Text heisst «das Video läuft», alles andere ist der Grund, warum nicht.
    Die Anzeige ist ein Browser im Wohnzimmer mit einem Schlüssel, der
    sonst nur lesen darf - darum wird gekürzt und nichts davon ausgeführt.
    """
    if not isinstance(roh, dict) or "film" not in roh:
        return None
    text = roh.get("film")
    return re.sub(r"\s+", " ", str(text or "")).strip()[:300]


def anzeige_stand_lesen(roh: Any) -> dict[str, Any] | None:
    """Was die Anzeige über ihre Leistung meldet, bereinigt (rein, testbar).

    Der Anlass: «Die Qualität ist sehr schlecht, obwohl es 4K-Videos sind,
    und es lädt immer wieder.» Ob es am Video, an der Leitung oder am
    Rechner im Beamer liegt, weiss nur die Anzeige selbst. Sie meldet
    Bildgrösse, die echte Auflösung des Videos, ausgelassene Bilder und wie
    oft es stockte; hier bleibt davon nur stehen, was Zahl oder kurzer Text
    ist. ``None``: keine Meldung dieser Art.
    """
    if not isinstance(roh, dict) or not isinstance(roh.get("stand"), dict):
        return None
    stand = roh["stand"]

    def zahl(quelle: dict[str, Any], name: str, hoechstens: float) -> float:
        try:
            wert = float(quelle.get(name) or 0)
        except (TypeError, ValueError):
            return 0.0
        return max(0.0, min(hoechstens, wert)) if wert == wert else 0.0

    def text(wert: Any, laenge: int = 60) -> str:
        return re.sub(r"[^A-Za-z0-9.:_\-\[\]]", "", str(wert or ""))[:laenge]

    raus: dict[str, Any] = {
        "breit": int(zahl(stand, "breit", 20000)),
        "hoch": int(zahl(stand, "hoch", 20000)),
        "dichte": round(zahl(stand, "dichte", 10) or 1.0, 2),
        "herkunft": text(stand.get("herkunft"), 120),
        "schaerfe": round(zahl(stand, "schaerfe", 1) or 1.0, 2),
        "film": None,
    }
    film = stand.get("film")
    if isinstance(film, dict) and film.get("art") in ("datei", "youtube"):
        raus["film"] = {
            "art": film["art"],
            "breit": int(zahl(film, "breit", 20000)),
            "hoch": int(zahl(film, "hoch", 20000)),
            "bilder": int(zahl(film, "bilder", 1e12)),
            "verloren": int(zahl(film, "verloren", 1e12)),
            "stockt": int(zahl(film, "stockt", 1e6)),
            "guete": text(film.get("guete"), 20),
            "moeglich": [text(g, 20) for g in film.get("moeglich", [])][:8]
            if isinstance(film.get("moeglich"), list)
            else [],
        }
    return raus


def lade_name(adresse: str) -> str:
    """Ein Dateiname aus der Adresse, ungefährlich gemacht (rein, testbar)."""
    letzter = urlsplit(adresse).path.rstrip("/").rsplit("/", 1)[-1].rsplit(".", 1)[0]
    return re.sub(r"[^a-z0-9]+", "-", letzter.lower()).strip("-")[:40] or "aufnahme"


def aufnahme_lesen(roh: Any) -> dict[str, Any] | None:
    """Die Aufnahme einer Szene - oder None, wenn keine gemeint ist (rein, testbar)."""
    if not isinstance(roh, dict):
        return None
    wert = str(roh.get("wert") or "").strip()[:1000]
    if not (wert.startswith("medien:") or re.match(r"https?://", wert)):
        return None
    return {"wert": wert, "ton": bool(roh.get("ton"))}


def aufnahmen_lesen(roh: Any) -> dict[str, dict[str, Any]]:
    """Welche Szene welche Aufnahme trägt (rein, testbar)."""
    raus: dict[str, dict[str, Any]] = {}
    if not isinstance(roh, dict):
        return raus
    for szene, eintrag in roh.items():
        aufnahme = aufnahme_lesen(eintrag)
        if aufnahme is not None and _SZENE_ID.fullmatch(str(szene)):
            raus[str(szene)] = aufnahme
        if len(raus) >= 40:
            break
    return raus


def eingerichtet(einstellungen: dict[str, Any]) -> bool:
    return bool(einstellungen.get("host"))


# ── Eckpunkte ──────────────────────────────────────────────────────────


def ecken_lesen(roh: Any) -> list[list[float]]:
    """Vier Eckpunkte der Projektion, als Anteile des Bildes (rein, testbar).

    Reihenfolge: oben links, oben rechts, unten rechts, unten links.
    (0,0) ist die linke obere Bildecke, (1,1) die rechte untere. Alles
    Unbrauchbare ergibt das unverzerrte Bild - eine halbe Kalibrierung
    wäre schlimmer als keine.
    """
    if not isinstance(roh, list) or len(roh) != 4:
        return [list(p) for p in ECKEN_STANDARD]
    raus: list[list[float]] = []
    for punkt, standard in zip(roh, ECKEN_STANDARD, strict=True):
        if not isinstance(punkt, (list, tuple)) or len(punkt) != 2:
            return [list(p) for p in ECKEN_STANDARD]
        raus.append([
            round(_anteil(punkt[0], standard[0], -ECKEN_SPIEL, 1 + ECKEN_SPIEL), 5),
            round(_anteil(punkt[1], standard[1], -ECKEN_SPIEL, 1 + ECKEN_SPIEL), 5),
        ])
    # Ein Viereck, das sich selbst kreuzt oder zu einer Linie zusammenfällt,
    # lässt sich nicht projizieren (die Matrix dazu gibt es nicht).
    if not _konvex(raus):
        return [list(p) for p in ECKEN_STANDARD]
    return raus


def _konvex(punkte: list[list[float]]) -> bool:
    """Liegen die vier Punkte als gewölbtes Viereck im Uhrzeigersinn? (rein, testbar)"""
    for i in range(4):
        ax, ay = punkte[i]
        bx, by = punkte[(i + 1) % 4]
        cx, cy = punkte[(i + 2) % 4]
        kreuz = (bx - ax) * (cy - by) - (by - ay) * (cx - bx)
        if kreuz <= 1e-6:
            return False
    return True


# ── Zustand ────────────────────────────────────────────────────────────


def kennung_lesen(roh: Any) -> str:
    text = str(roh or "").strip().lower()
    if not _KENNUNG.fullmatch(text):
        raise BeamerFehler("Diese Szene kennt der Beamer nicht.")
    return text


def parameter_lesen(roh: Any) -> dict[str, float]:
    """Die Regler einer Szene: Namen mit Werten zwischen 0 und 1 (rein, testbar)."""
    if not isinstance(roh, dict):
        return {}
    raus: dict[str, float] = {}
    for name, wert in roh.items():
        schluessel = str(name or "").strip().lower()
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,31}", schluessel):
            continue
        raus[schluessel] = round(_anteil(wert, 0.5), 4)
        if len(raus) >= MAX_PARAMETER:
            break
    return raus


def ton_lesen(roh: Any, bisher: dict[str, float] | None = None) -> dict[str, float]:
    """Die Lautstärken: gesamt («laut») und je Spur (rein, testbar)."""
    basis = dict(bisher or {})
    roh = roh if isinstance(roh, dict) else {}
    raus = {"laut": round(_anteil(roh.get("laut", basis.get("laut")), 0.6), 3)}
    for spur in TONSPUREN:
        raus[spur] = round(_anteil(roh.get(spur, basis.get(spur)), 0.0), 3)
    return raus


def licht_lesen(roh: Any) -> dict[str, Any] | None:
    """Die Raumfarbe einer Szene: Farbe und Helligkeit - oder nichts (rein, testbar)."""
    if not isinstance(roh, dict):
        return None
    farbe = str(roh.get("farbe") or "").strip()
    if not _FARBE.fullmatch(farbe):
        return None
    return {"farbe": farbe.lower(), "helligkeit": int(_anteil(roh.get("helligkeit"), 30, 1, 100))}


def licht_meldung(aktiv: bool, an: bool, lampen: int, hat_farbe: bool, probleme: list[str]) -> str:
    """Warum das Raumlicht (noch) nicht zur Szene passt - oder nichts (rein, testbar).

    Gemeldet aus dem Haus: «Ich habe dies aktiviert, aber die Leuchten
    gehen nicht an.» Der Schalter stand an, eine Lampe war gewählt - und
    was fehlte, stand nirgends: Der Hub färbte nur beim Start einer Szene,
    und was dabei scheiterte, schrieb er ins Log.
    """
    if not an:
        return ""
    if lampen == 0:
        return "Noch keine Lampe gewählt."
    if not aktiv:
        return "Die Lampen folgen, sobald eine Szene läuft."
    if not hat_farbe:
        return "Diese Szene hat keine Raumfarbe - eigene Szenen bekommen sie im Baukasten unter «Raumlicht»."
    return " ".join(probleme)


def eigene_lesen(roh: Any) -> dict[str, Any]:
    """Eine selbst gebaute Szene, bereinigt (rein, testbar).

    Drei Ebenen wie bei den eingebauten: Hintergrund (ein gezeichneter,
    ein Bild oder ein Video in Schleife), ein Rahmen davor und ein
    Partikeleffekt dazwischen. Die Namen der Bausteine prüft die App -
    sie zeichnet sie auch; hier wird nur die Form festgehalten.
    """
    if not isinstance(roh, dict):
        raise BeamerFehler("Eine Szene braucht einen Namen.")
    name = str(roh.get("name") or "").strip()[:60]
    if not name:
        raise BeamerFehler("Eine Szene braucht einen Namen.")
    hintergrund_roh = roh.get("hintergrund")
    hintergrund: dict[str, Any] = hintergrund_roh if isinstance(hintergrund_roh, dict) else {}
    art = str(hintergrund.get("art") or "szene")
    if art not in ("szene", "bild", "video"):
        raise BeamerFehler("Der Hintergrund ist eine Szene, ein Bild oder ein Video.")
    wert = str(hintergrund.get("wert") or "").strip()[:500]
    if art in ("bild", "video"):
        if not re.match(r"https?://", wert) and not wert.startswith("medien:"):
            raise BeamerFehler("Bild und Video brauchen eine Adresse (http… oder hochgeladen).")
    elif not re.fullmatch(r"[a-z0-9_]{1,40}", wert or "nacht"):
        raise BeamerFehler("Diesen Hintergrund gibt es nicht.")

    def baustein(schluessel: str) -> str:
        text = str(roh.get(schluessel) or "kein").strip().lower()
        return text if re.fullmatch(r"[a-z0-9_]{1,40}", text) else "kein"

    typ = str(roh.get("typ") or "panorama")
    kategorie = str(roh.get("kategorie") or "eigene").strip().lower()
    return {
        "id": str(roh.get("id") or "").strip()[:40],
        "name": name,
        "kategorie": kategorie if re.fullmatch(r"[a-z]{1,20}", kategorie) else "eigene",
        # `ton`: Das Video spielt seinen eigenen Ton (ein echtes Kaminfeuer
        # knistert besser als jedes Rauschen). Nur beim Video von Belang.
        "hintergrund": {
            "art": art,
            "wert": wert or "nacht",
            "ton": art == "video" and bool(hintergrund.get("ton")),
        },
        "rahmen": baustein("rahmen"),
        "partikel": baustein("partikel"),
        "typ": typ if typ in TYPEN else "panorama",
        "licht": licht_lesen(roh.get("licht")),
        "bild": str(roh.get("bild") or "") if roh.get("bild") in PROFILE else "",
    }


def ruhezustand() -> dict[str, Any]:
    """Nichts läuft: Die Anzeige ist schwarz (rein, testbar)."""
    return {
        "aktiv": False,
        "szene": "",
        "typ": "panorama",
        "parameter": {},
        "helligkeit": 1.0,
        "schwarzwert": 0.0,
        "ton": ton_lesen({}),
        "rahmen": True,
        "bild": "",
        "licht": None,
        "eigene": None,
        "kalibrieren": False,
        "gestartet": 0.0,
        "schlaf": None,
        "ausblenden": None,
    }


def start_lesen(roh: Any, bisher: dict[str, Any] | None = None) -> dict[str, Any]:
    """Der Zustand nach «Auf XGIMI starten» (rein, testbar).

    Helligkeit, Schwarzwert und Ton bleiben vom letzten Mal, wenn der
    Aufruf sie nicht nennt: Wer die Wand einmal eingestellt hat, will das
    nicht bei jedem Szenenwechsel wiederholen.
    """
    if not isinstance(roh, dict):
        raise BeamerFehler("Welche Szene?")
    alt = bisher or ruhezustand()
    typ = str(roh.get("typ") or "panorama")
    bild = str(roh.get("bild") or "")
    eigene = eigene_lesen(roh["eigene"]) if roh.get("eigene") else None
    return {
        **ruhezustand(),
        "aktiv": True,
        "szene": kennung_lesen(roh.get("szene")),
        "typ": typ if typ in TYPEN else "panorama",
        "parameter": parameter_lesen(roh.get("parameter")),
        "helligkeit": _anteil(roh.get("helligkeit", alt.get("helligkeit")), 1.0, 0.05, 1.0),
        "schwarzwert": _anteil(roh.get("schwarzwert", alt.get("schwarzwert")), 0.0, 0.0, 0.5),
        "ton": ton_lesen(roh.get("ton"), alt.get("ton")),
        "rahmen": roh.get("rahmen", True) is not False,
        "bild": bild if bild in PROFILE else "",
        "licht": licht_lesen(roh.get("licht")),
        "eigene": eigene,
    }


def aenderung_lesen(roh: Any, zustand: dict[str, Any]) -> dict[str, Any]:
    """Was ein Schieberegler am laufenden Zustand ändert (rein, testbar).

    Nur die Felder, die genannt sind; die Regler einer Szene werden
    **ergänzt**, nicht ersetzt - zwei Finger an zwei Reglern überschreiben
    sich sonst gegenseitig.
    """
    if not isinstance(roh, dict):
        return {}
    neu: dict[str, Any] = {}
    if "parameter" in roh:
        neu["parameter"] = {**zustand.get("parameter", {}), **parameter_lesen(roh["parameter"])}
    if "helligkeit" in roh:
        neu["helligkeit"] = _anteil(roh["helligkeit"], 1.0, 0.05, 1.0)
    if "schwarzwert" in roh:
        neu["schwarzwert"] = _anteil(roh["schwarzwert"], 0.0, 0.0, 0.5)
    if "ton" in roh:
        neu["ton"] = ton_lesen(roh["ton"], zustand.get("ton"))
    if "rahmen" in roh:
        neu["rahmen"] = bool(roh["rahmen"])
    if "kalibrieren" in roh:
        neu["kalibrieren"] = bool(roh["kalibrieren"])
    # Das Format wechselt nur fürs Ausrichten: Wer die Eckpunkte des
    # Fensters stellt, während ein Panorama (oder nichts) läuft, muss das
    # Testbild mit den Eckpunkten des Fensters sehen.
    if roh.get("typ") in TYPEN:
        neu["typ"] = roh["typ"]
    return neu


def ausblend_anteil(jetzt: float, fenster: dict[str, float] | None) -> float:
    """Wie hell Bild und Ton im Ausblenden noch sind: 1 bis 0 (rein, testbar)."""
    if not fenster:
        return 1.0
    von, bis = float(fenster.get("von", 0)), float(fenster.get("bis", 0))
    if bis <= von or jetzt <= von:
        return 1.0
    if jetzt >= bis:
        return 0.0
    return 1.0 - (jetzt - von) / (bis - von)


# ── Der Beamer selbst ──────────────────────────────────────────────────


def anzeige_adresse(basis: str, schluessel: str) -> str:
    """Die Adresse der Vollbild-Ansicht (rein, testbar).

    Der Schlüssel steht im Fragment (hinter «#»): Das schickt kein Browser
    an einen Server und es landet in keinem Zugriffsprotokoll.
    """
    return f"{basis.rstrip('/')}/beamer-display#key={schluessel}"


def oeffnen_befehl(adresse: str, paket: str = "", aktivitaet: str = "") -> str:
    """Der ADB-Befehl, der die Anzeige auf dem Beamer öffnet (rein, testbar).

    Mit Paket geht die Adresse an genau diesen Browser, mit Aktivität an
    genau diesen Bildschirm darin; ohne beides entscheidet Android.
    """
    befehl = f"am start -a android.intent.action.VIEW -d {shlex.quote(adresse)}"
    if paket and aktivitaet:
        ziel = aktivitaet if "/" in aktivitaet else f"{paket}/{aktivitaet}"
        return f"{befehl} -n {shlex.quote(ziel)}"
    if paket:
        return f"{befehl} -p {shlex.quote(paket)}"
    return befehl


def vordergrund(dumpsys: str) -> str | None:
    """Welche App gerade vorn ist, aus ``dumpsys window`` (rein, testbar).

    Gesucht wird ``mCurrentFocus`` (sonst ``mFocusedApp``). None heisst:
    nicht zu erkennen - etwa im Standby, wo nichts den Fokus hat.
    """
    for marke in ("mCurrentFocus", "mFocusedApp"):
        for zeile in (dumpsys or "").splitlines():
            if marke not in zeile:
                continue
            treffer = _FOKUS.search(zeile)
            if treffer:
                return treffer.group(1)
    return None


def fremde_app(paket: str | None, browser: str) -> bool:
    """Hat jemand die Anzeige verlassen? (rein, testbar)

    Nur ein **erkanntes fremdes** Paket zählt. «Nicht zu erkennen» ist kein
    Grund, die Bildeinstellungen umzuwerfen - und ohne festgelegten
    Browser weiss niemand, welches Paket die Anzeige ist.
    """
    return bool(browser) and bool(paket) and paket != browser


def wol_paket(mac: str) -> bytes:
    """Das Weckpaket für eine Netzwerkadresse (rein, testbar): sechsmal FF,
    dann sechzehnmal die Adresse."""
    if not _MAC.fullmatch(mac or ""):
        raise BeamerFehler("Die MAC-Adresse hat die Form aa:bb:cc:dd:ee:ff.")
    roh = bytes.fromhex(re.sub(r"[:\-]", "", mac))
    return b"\xff" * 6 + roh * 16


def einstellungen_unterschied(vorher: str, nachher: str) -> list[tuple[str, str, str]]:
    """Was sich zwischen zwei ``settings list`` geändert hat (rein, testbar).

    Für das Prüfwerkzeug: einmal ablesen, am Beamer eine Bildeinstellung
    ändern, nochmals ablesen - die Zeilen hier sind die Schlüssel dazu.
    Ergibt (Schlüssel, alt, neu), sortiert.
    """

    def als_dict(text: str) -> dict[str, str]:
        raus: dict[str, str] = {}
        for zeile in (text or "").splitlines():
            if "=" in zeile:
                name, _, wert = zeile.partition("=")
                raus[name.strip()] = wert.strip()
        return raus

    alt, neu = als_dict(vorher), als_dict(nachher)
    return sorted(
        (name, alt.get(name, "(fehlte)"), neu.get(name, "(entfernt)"))
        for name in set(alt) | set(neu)
        if alt.get(name) != neu.get(name)
    )
