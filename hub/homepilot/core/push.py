"""Push-Benachrichtigungen über den Expo-Dienst.

Die App meldet beim Start ihren Push-Token an (/api/push/register); der Hub
merkt sich, welcher Benutzer dahintersteht. Automationen können dann per
Aktion ``notify`` an alle, an eine Rolle oder an einzelne Personen senden.

Ohne angemeldetes Gerät passiert schlicht nichts – der Hub läuft weiter.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any

import aiohttp

from . import pushruhe
from .users import Role

log = logging.getLogger(__name__)

EXPO_ENDPOINT = "https://exp.host/--/api/v2/push/send"

# ── Dringlichkeit ──────────────────────────────────────────────────────────
#
# Ohne Angabe verschickt Expo jede Nachricht mit normaler Dringlichkeit.
# Was danach mit ihr geschieht, steht in keiner Zeile hier und war deshalb
# lange nicht zu sehen: Android hält normale Nachrichten zurück, solange
# das Telefon in Doze liegt, und stellt sie gesammelt beim nächsten
# Aufwachen zu - je nach Standby-Eimer Minuten später. Apple beschreibt
# seine Stufe 5 selbst als «zu einem Zeitpunkt, der Strom spart».
#
# Für eine schwache Batterie ist das genau richtig. Für eine Türklingel
# ist es die ganze Störung: Es klingelt, der Hub meldet «angenommen», und
# das Telefon sagt Bescheid, wenn es ihm gerade passt. Von aussen sieht
# das aus wie ein langsamer Hub - dabei liegt die Nachricht längst beim
# Betriebssystem und wartet dort.
#
# Deshalb ist die Voreinstellung hier umgekehrt: dringend, ausser es
# steht ausdrücklich anders. Wer eine Nachricht einrichtet, will von ihr
# hören; die Ausnahmen sind aufzählbar und stehen unten.

#: Android-Kanal für alles, was sofort kommen muss.
KANAL_DRINGEND = "dringend"
#: Android-Kanal für das, was warten darf.
KANAL_LEISE = "leise"

# Was warten darf. Bewusst kurz und namentlich: Jede Kategorie hier ist
# eine Entscheidung, dass ihre Nachricht auch eine Viertelstunde später
# noch denselben Wert hat. Alles andere - Alarm, Wasser, Klingeln, Timer,
# Medikament und jeder selbst gebaute Ablauf - gilt als dringend.
LEISE: frozenset[str] = frozenset(
    {
        # Die Hitze-Empfehlung darf warten - der Sturm nicht: storm_covers
        # bleibt absichtlich dringend, da ist schon gehandelt worden und
        # man will wissen, warum es im Haus gerade heller wurde.
        "heat_covers",
        "battery",
        "disk",
        "outage",
        "flattern",
        "device_down",
        "maintenance",
        "shopping",
        "birthday",
        "packlist",
        "weekahead",
        "morning",
        "weekly_report",
        # Sieben Tage vor dem Verfall ist eine Viertelstunde egal.
        "vouchers",
        # «Livia ist um 15:42 heimgekommen» stimmt auch eine Viertelstunde
        # später noch (Punkt 616).
        "door",
        # Und sechzig Tage vor dem Ablauf eines Passes erst recht (Punkt 623).
        "documents",
    }
)


#: So viel vom Antworttext des Push-Dienstes wird durchgereicht. Hier
#: standen 120 Zeichen - und die Fehlermeldung von Expo beginnt mit
#: hundert Zeichen JSON-Gerüst. Abgeschnitten wurde also genau der Satz,
#: der sagt, was falsch ist: «…"message":"Must correct one of the
#: following issues: [\"$\": Expecte…». Wer das liest, weiss nichts.
FEHLERTEXT_LAENGE = 400


def push_fehlertext(status: int, body: str) -> str:
    """Aus der Antwort des Push-Dienstes einen lesbaren Satz (rein, testbar).

    Expo antwortet mit einem JSON-Gerüst um die eigentliche Auskunft
    herum. Interessant ist ausschliesslich, was in `errors[].message`
    steht - alles davor ist immer dasselbe und frisst den Platz.
    """
    text = str(body or "").strip()
    try:
        daten = json.loads(text)
    except (ValueError, TypeError):
        return f"Push-Dienst antwortet mit {status}: {text[:FEHLERTEXT_LAENGE]}"
    fehler = daten.get("errors") if isinstance(daten, dict) else None
    saetze = []
    for eintrag in fehler or []:
        if not isinstance(eintrag, dict):
            continue
        satz = str(eintrag.get("message") or "").strip()
        code = str(eintrag.get("code") or "").strip()
        if satz and code:
            saetze.append(f"{satz} ({code})")
        elif satz:
            saetze.append(satz)
    if not saetze:
        return f"Push-Dienst antwortet mit {status}: {text[:FEHLERTEXT_LAENGE]}"
    return (
        f"Push-Dienst antwortet mit {status}: "
        + " · ".join(saetze)[:FEHLERTEXT_LAENGE]
    )


# ── Knöpfe in der Mitteilung ───────────────────────────────────────────────
#
# Eine Meldung ohne Handgriff ist eine Meldung, die man wegwischt: «Fenster
# offen» um halb elf, App öffnen, Raum suchen, Storen zu - vier Griffe für
# eine Bewegung. iOS und Android können Knöpfe direkt in der Mitteilung
# anbieten; welche das sind, sagt eine Kennung («categoryId»), die die App
# vorher angemeldet hat (app/src/lib/mitteilungsknoepfe.ts).
#
# Bewusst nur zwei Handgriffe, und beide harmlos: «später erinnern» und
# «erledigt». Was Schaden anrichten kann - aufschliessen, entschärfen -
# gehört nicht auf einen Sperrbildschirm, den jeder sieht, der das Telefon
# in die Hand nimmt.

#: Erinnert später noch einmal an dieselbe Meldung.
KNOEPFE_SPAETER = "spaeter"
#: Erinnert später und lässt sich abhaken (Batterie, Wartung).
KNOEPFE_ERLEDIGT = "erledigt"
#: «Erledigt», «Auf die Einkaufsliste» und «Später» - für die Batterie
#: (Punkt 633). Der Einkauf gehört dazu, weil die Meldung sagt, *welche*
#: Batterie fehlt; im Laden ist die Frage sonst wieder offen.
KNOEPFE_BATTERIE = "batterie"
#: «Ich mach's» – die volle Maschine übernimmt jemand. Die Meldung geht
#: an alle, und ohne dieses Zeichen geht danach entweder niemand
#: hinunter (jeder nimmt an, ein anderer tue es) oder zwei gleichzeitig.
KNOEPFE_WAESCHE = "waesche"
#: «Passt so» plus «Später» - für die offene Türe. Die steht oft
#: absichtlich offen (lüften, Grillabend): «Passt so» heisst dann Ruhe
#: für diese Öffnung - auch für zurückgelegte «Später»-Erinnerungen.
#: Erst zu und wieder offen beginnt von vorn (der Wächter meldet ohnehin
#: einmal je Öffnung, core/watchdog.py).
KNOEPFE_OFFEN = "offen"
#: «Gegossen» plus «Passt so» - für die Giess-Erinnerung. Gegossen
#: zählt wie Regen, passt so heisst Ruhe für diese Trockenperiode
#: (core/giessen.py). Ohne die Knöpfe kam die Meldung jeden Abend
#: wieder, als wäre nichts geschehen.
KNOEPFE_GIESSEN = "giessen"

# Einmal durch alle Kategorien gegangen, und die Frage war jedes Mal
# dieselbe: Gibt es hier einen Handgriff, den man mit einem Daumen auf
# dem Sperrbildschirm erledigen kann - und stimmt seine Beschriftung?
#
# Drei Gruppen sind absichtlich leer geblieben:
#
# - **Da läuft man hin.** Wasser, Klingel, ein weinendes Kind, der
#   abgelaufene Timer, der vorgeheizte Ofen. Wer «später» drückt,
#   verschiebt nichts, er verpasst es.
# - **Da gibt es nichts zu tun.** Ausfall, Flattern, gefahrene Storen,
#   die Morgen-Zusammenfassung, der Wochenausblick, das leere Telefon,
#   die scharf geschaltete Anlage. Ein Knopf wäre eine Attrappe.
# - **Da wäre «später» die falsche Auskunft.** Termin und Losfahren
#   hängen an einer Uhrzeit; in dreissig Minuten ist der Termin
#   vorbei. Und beim Alarm gehört das, was hilft, ohnehin nicht auf
#   einen Bildschirm, den jeder sieht, der das Telefon vom Tisch nimmt.
#
# «Erledigt» steht nur dort, wo der Druck wirklich etwas quittiert -
# also bei der Batterie, die ihre Kennung mitschickt. Bei der Wartung
# stand er auch einmal, ohne dass eine Kennung mitreiste: Die App fand
# nichts zu quittieren und tat schlicht nichts. Ein Knopf, der nichts
# tut und «Erledigt» heisst, ist schlimmer als keiner.
_KNOEPFE: dict[str, str] = {
    "open": KNOEPFE_OFFEN,
    "plants": KNOEPFE_GIESSEN,
    "appliance": KNOEPFE_WAESCHE,
    "shopping": KNOEPFE_SPAETER,
    "medication": KNOEPFE_SPAETER,
    "battery": KNOEPFE_BATTERIE,
    # Nachsehen geht man, wenn man ohnehin unten ist.
    "device_down": KNOEPFE_SPAETER,
    "maintenance": KNOEPFE_SPAETER,
    "vacuum": KNOEPFE_SPAETER,
    # Aufräumen tut man am Rechner, nicht am Telefon - erinnern lassen
    # ist hier der einzig ehrliche Handgriff.
    "disk": KNOEPFE_SPAETER,
    # Die Pflanzen holt man herein, wenn man das nächste Mal aufsteht.
    "frost": KNOEPFE_SPAETER,
    "rain": KNOEPFE_SPAETER,
    # Ein Vorschlag, kein Befehl: In einer halben Stunde nochmal fragen
    # ist genau das, was man damit macht.
    "heat_covers": KNOEPFE_SPAETER,
    # «Erledigt» wäre gelogen, solange der Druck das Ämtli nicht
    # wirklich abhakt - «später» ist es nicht.
    "tasks": KNOEPFE_SPAETER,
    "birthday": KNOEPFE_SPAETER,
    "packlist": KNOEPFE_SPAETER,
    "vouchers": KNOEPFE_SPAETER,
    "documents": KNOEPFE_SPAETER,
    # Die selbst gestellte Erinnerung (Punkt 603): Ausgerechnet die
    # Meldung, die jemand bewusst für sich gesetzt hat, liess sich am
    # Sperrbildschirm nicht verschieben - die Wäsche-Mahnung schon.
    "reminder": KNOEPFE_SPAETER,
}


def knoepfe(category: str | None) -> str | None:
    """Welche Knöpfe unter diese Meldung gehören (rein, testbar).

    Nichts für alles, was keinen sinnvollen Handgriff hat - beim Alarm
    wäre «später erinnern» die falsche Auskunft, und entschärfen darf man
    hier ohnehin nicht.
    """
    return _KNOEPFE.get(str(category or ""))


#: Die drei Stufen, die eine Kategorie haben kann. «kritisch» ist
#: Apples «critical alert»: durchbricht auch «Nicht stören» und den
#: Stummschalter - und braucht eine gesonderte Berechtigung von Apple
#: (Punkt 392). Ohne sie (``push.critical_alerts`` in der config.yaml
#: fehlt) verhält sich «kritisch» wie «dringend».
STUFEN = ("leise", "dringend", "kritisch")
STUFE_LEISE, STUFE_DRINGEND, STUFE_KRITISCH = STUFEN
#: Schlüssel in hub.data, unter dem die geänderten Stufen liegen.
STUFEN_KEY = "push_stufen"


def stufe_standard(category: str | None) -> str:
    """Die eingebaute Stufe einer Kategorie (rein, testbar)."""
    if category is not None and category in LEISE:
        return STUFE_LEISE
    return STUFE_DRINGEND


def stufen_lesen(rows: Any) -> dict[str, str]:
    """Die geänderten Stufen aus der Ablage (rein, testbar).

    Nur bekannte Kategorien und nur die drei Stufen: Eine umbenannte
    Kategorie soll nicht als Geist weiterleben, und ein Tippfehler in
    der Datei nicht zu einer vierten Stufe werden.
    """
    stufen: dict[str, str] = {}
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        category = str(row.get("category") or "")
        stufe = str(row.get("stufe") or "")
        if known(category) and stufe in STUFEN and stufe != stufe_standard(category):
            stufen[category] = stufe
    return stufen


def stufen_setzen(rows: Any, category: str, stufe: str) -> list[dict[str, Any]]:
    """Eine Stufe ändern - zurück auf den Standard heisst: Zeile weg (rein, testbar)."""
    uebrig = [
        row
        for row in rows or []
        if isinstance(row, dict) and str(row.get("category") or "") != category
    ]
    if stufe in STUFEN and stufe != stufe_standard(category):
        uebrig.append({"category": category, "stufe": stufe})
    return uebrig


def stufe_von(category: str | None, stufen: dict[str, str] | None = None) -> str:
    """Die geltende Stufe: die geänderte, sonst die eingebaute (rein, testbar)."""
    if category is not None and stufen and category in stufen:
        return stufen[category]
    return stufe_standard(category)


#: Wo der Testmodus einer Kategorie liegt (Punkt 712 der Werkbank) -
#: fürs Haus wie die Stufen, nicht je Person: Ob eine Kategorie neu und
#: ungeprüft ist, hängt nicht davon ab, wer gerade hinschaut.
TEST_KEY = "push_test"


def test_lesen(rows: Any) -> dict[str, str]:
    """Kategorien im Testmodus: Kategorie → einzige Empfängerin (rein,
    testbar). Punkt 712 der Werkbank.

    Eine neue Kategorie ginge beim ersten Lauf sonst gleich ans ganze
    Haus - mit ihren Knöpfen, ihrer Dringlichkeit, allem, was noch
    niemand ausprobiert hat. Im Testmodus geht sie stattdessen nur an
    die Person, die ihn eingeschaltet hat, bis dieselbe ihn wieder
    ausschaltet (``test_setzen`` mit leerem Benutzernamen).
    """
    test: dict[str, str] = {}
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        category = str(row.get("category") or "")
        user = str(row.get("user") or "")
        if known(category) and user:
            test[category] = user
    return test


def test_setzen(rows: Any, category: str, user: str) -> list[dict[str, Any]]:
    """Testmodus ein- oder ausschalten - leerer Benutzername heisst
    frei für alle (rein, testbar)."""
    uebrig = [
        row
        for row in rows or []
        if isinstance(row, dict) and str(row.get("category") or "") != category
    ]
    if user:
        uebrig.append({"category": category, "user": user})
    return uebrig


def dringlichkeit(
    category: str | None,
    stufen: dict[str, str] | None = None,
    kritisch_erlaubt: bool = False,
) -> dict[str, Any]:
    """Die Zustellfelder für eine Kategorie (rein, testbar).

    ``stufen`` sind die im Haus geänderten Stufen (``stufen_lesen``):
    Wer die Batteriewarnung dringend haben will, bekommt sie so - und wer
    die Gäste-Ankunft leise, auch. ``kritisch_erlaubt`` sagt, ob Apple
    dem Haus critical alerts gestattet hat; ohne das wird «kritisch» zu
    «dringend», damit die Meldung nicht an einem Schlüssel scheitert,
    den das Telefon nicht kennt.

    ``priority`` entscheidet, ob Android die Nachricht durch Doze
    durchlässt und ob Apple sie sofort ausliefert. ``channelId`` sagt
    Android, mit welcher Wichtigkeit sie anzuzeigen ist - ohne Kanal
    landet alles im Sammelkanal mit mittlerer Wichtigkeit, also ohne
    Einblendung. ``interruptionLevel`` ist die iOS-Seite davon: Ohne sie
    nützt die hohe Priorität nichts, sobald ein Fokus aktiv ist - die
    Nachricht ist dann sofort da und wird bloss nicht gezeigt.
    """
    stufe = stufe_von(category, stufen)
    if stufe == STUFE_LEISE:
        return {"priority": "normal", "channelId": KANAL_LEISE}
    if stufe == STUFE_KRITISCH and kritisch_erlaubt:
        return {
            "priority": "high",
            "channelId": KANAL_DRINGEND,
            "interruptionLevel": "critical",
            # Der Ton macht die Meldung kritisch, nicht die Stufe: Erst
            # ``critical`` im Ton lässt iOS den Stummschalter übergehen.
            "sound": {"critical": True, "name": "default", "volume": 1.0},
        }
    return {
        "priority": "high",
        "channelId": KANAL_DRINGEND,
        # Mit Bindestrich, nicht in Binnenmajuskel. Apples eigener
        # Schlüssel heisst «timeSensitive»; Expo nimmt an dieser Stelle
        # aber nur 'active', 'critical', 'passive' oder 'time-sensitive'
        # entgegen und weist die ganze Sendung mit 400 ab, wenn etwas
        # anderes dasteht. Nicht diese eine Nachricht - die ganze: Es ist
        # ein Schema-Fehler, kein Zustellfehler. Damit kam von diesem Hub
        # keine einzige Push mehr an, auch der Test nicht.
        "interruptionLevel": "time-sensitive",
    }

# ── Verfall: wie lange eine Nachricht noch etwas wert ist ──────────────────
#
# Ohne Verfallsdatum halten Apple und Google eine Nachricht bis zu einem
# Monat zurück, wenn das Telefon gerade kein Netz hat - und liefern sie
# dann nach. Eine Klingel-Meldung, die eine Stunde später ankommt, ist
# schlimmer als keine: Man rennt zur Türe, und da steht niemand mehr.
# Genau dieser Fall steht als Anlass in pushcheck.py; das Werkzeug misst
# ihn, verhindert hat ihn bisher nichts (Punkt 600 der Werkbank).
#
# Deshalb je Kategorie eine Frist in Sekunden, nach der die Push-Dienste
# die Nachricht wegwerfen statt nachliefern. Nur was namentlich hier
# steht, verfällt: Alarm, Wasser, Rauch, Batterie sollen auch verspätet
# kommen - ein Wasserschaden ist eine Stunde später immer noch einer.
VERFALL: dict[str, int] = {
    # Wer nicht in anderthalb Minuten an der Türe war, kommt zu spät.
    "doorbell": 90,
    # Die Eier sind nach fünf Minuten so oder so hart.
    "timer": 300,
    # Der Ofen bleibt warm - eine Weile.
    "oven": 600,
    "grill": 600,
    # Ein Kind, das vor fünf Minuten geweint hat, hat entweder aufgehört
    # oder jemand ist längst dort.
    "baby_cry": 300,
    # Bewegung von vorhin sieht man im Verlauf, nicht in der Meldung.
    "camera_motion": 600,
    # Das Paket liegt auch in einer Stunde noch da - aber die Meldung mit
    # dem Bild vom Boten ist dann keine Nachricht mehr, und die
    # Abend-Erinnerung sagt ohnehin, ob es noch draussen liegt.
    "package": 3600,
    # Der Wecker geht Fahrzeit plus Puffer vor dem Termin los - eine halbe
    # Stunde später ist der Termin selbst der Wecker. «Bis Terminbeginn»
    # wäre genauer, aber die Frist hängt an der Kategorie, nicht an der
    # Meldung, und die Fahrzeit im Haus liegt praktisch immer darunter.
    "departure": 1800,
    # «Maja hat ihre Zeit aufgebraucht» hilft nach einer halben Stunde
    # niemandem mehr: Dann ist sie längst im Bett oder wieder dran.
    "konsolenzeit": 1800,
}


def verfall_sekunden(category: str | None) -> int | None:
    """Wie lange diese Meldung nachgeliefert werden darf (rein, testbar).

    ``None`` heisst: kein Verfall - die Push-Dienste heben sie auf,
    bis das Telefon wieder da ist.
    """
    if not category:
        return None
    return VERFALL.get(str(category))


# Die Arten von Nachrichten, die der Hub verschickt. Jede hat einen festen
# Schlüssel, damit sich einzelne davon je Benutzer abstellen lassen – wer
# nachts nicht wegen einer schwachen Batterie geweckt werden will, soll
# deswegen nicht den Alarm mit abschalten müssen.
CATEGORIES: dict[str, str] = {
    "alarm": "Alarm ausgelöst",
    "alarm_arming": "Alarmanlage scharf/unscharf",
    "camera_motion": "Kamera sieht Bewegung (wenn scharf)",
    "outage": "Integration ausgefallen",
    "flattern": "Anbindung verbindet dauernd neu",
    "device_down": "Überwachtes Gerät antwortet nicht",
    "battery": "Batterie schwach",
    "open": "Fenster/Tür steht offen",
    "leak": "Wasser gemeldet",
    # Die Brandmeldeanlage (Punkt 543): Rauch oder Gas gemeldet, die
    # Wiederholung, die Entwarnung und der Probealarm.
    "smoke": "Rauch gemeldet",
    # Wer die Türe aufgeschlossen hat, und womit (Punkt 616): das
    # Keypad-Kind, das ohne Telefon heimkommt.
    "door": "Türe aufgeschlossen - wer und womit",
    "doorbell": "Es klingelt an der Türe",
    "baby_cry": "Ein Baby weint",
    # Die Kamera erkennt das Paket, das Haus sagt es jemandem (Punkt 617).
    "package": "Paket vor der Haustüre",
    "disk": "Speicherplatz wird knapp",
    # Punkt 589: Die Datendatei war unlesbar, der Hub läuft aus einer
    # Sicherung. Dringend, also nicht in LEISE: Jede Stunde im Notlauf
    # ist eine Stunde, deren Änderungen niemand vermisst, bis es zu spät ist.
    "data_rescue": "Datendatei unlesbar, aus Sicherung geladen",
    "frost": "Frost angekündigt",
    "rain": "Regen kommt",
    "storm_covers": "Sturm/Hagel: Storen hochgefahren",
    "heat_covers": "Sommerhitze: Storen-Empfehlung",
    "plants": "Pflanzen giessen",
    "appliance": "Haushaltgerät fertig",
    "oven": "Backofen parat/fertig",
    "grill": "Grill auf Temperatur / Fühler am Ziel",
    "departure": "Losfahren zum Termin",
    "vacuum": "Saugroboter meldet ein Problem",
    "tasks": "Fällige Aufgaben",
    "timer": "Küchen-Timer",
    "maintenance": "Wartung fällig",
    # Zwei Anlässe, ein Thema: die Erinnerung im Laden und der
    # Vorrat, den der Hub selbst auf die Liste setzt.
    "shopping": "Einkaufsliste",
    "calendar": "Termin steht an",
    "medication": "Medikament fällig",
    "birthday": "Geburtstag heute",
    "packlist": "Packliste für morgen",
    "morning": "Morgen-Zusammenfassung",
    "weekly_report": "Wöchentlicher Gesundheitscheck",
    "presence": "Ortung: schwacher Akku, Funkstille",
    # Punkt 626: Eine neue Anmeldung an deinem Konto - und für die
    # Besitzer: an einem Gast- oder Kinderkonto, oder eine gesperrte
    # Adresse nach zu vielen falschen Passwörtern.
    "login": "Neue Anmeldung an deinem Konto",
    "weekahead": "Wochenausblick am Sonntag",
    # Gutscheine (Punkt 264): dreissig und sieben Tage vor dem Verfall.
    "vouchers": "Gutschein läuft bald ab",
    # Dokumente (Punkt 623): sechzig und vierzehn Tage vor dem Ablauf.
    "documents": "Dokument läuft bald ab",
    # Konsolenzeit der Kinder (Punkt 748): Zeit aufgebraucht, oder eine
    # Konsole läuft, ohne dass sich jemand angemeldet hat.
    "konsolenzeit": "Konsolenzeit der Kinder",
    # Die selbst gestellten Erinnerungen von der Familienseite (Punkt
    # 603). Lange ohne Kategorie unterwegs - und damit ohne Ziel, ohne
    # Knopf, ohne Zeile in den Einstellungen und ohne Beispiel.
    "reminder": "Erinnerung (selbst gestellt)",
    "test": "Push-Test",
}


# ── Unterkategorien ────────────────────────────────────────────────────────
#
# Zwanzig gleich aussehende Schalter beantworten die eigentliche Frage
# nicht: «Was weckt mich nachts, was ist bloss Betrieb?» Deshalb gehören
# die Kategorien in Gruppen - und zwar hier, nicht in der App: Dieselbe
# Einteilung braucht die Liste im Profil (was will ich bekommen?) und die
# unter «Abläufe → Push» (was schickt der Hub überhaupt?). Zwei Listen
# liefen früher oder später auseinander.
#
# Reihenfolge ist Absicht: Was aufweckt, steht oben.
GROUPS: list[tuple[str, tuple[str, ...]]] = [
    # Die Klingel steht ganz vorn: Sie ist die Nachricht, auf die man
    # sofort reagiert - und die einzige, bei der ein paar Sekunden
    # Verzögerung den Zweck zunichte machen.
    ("Sicherheit", ("doorbell", "alarm", "alarm_arming", "camera_motion", "leak", "smoke",
                    "door", "login")),
    ("Haus", ("open", "appliance", "oven", "grill", "vacuum", "frost", "rain",
              "storm_covers", "heat_covers", "plants", "timer", "maintenance",
              "package")),
    # «Baby weint» steht vorn und bei der Familie, nicht bei der
    # Sicherheit: Gesucht wird die Nachricht dort, wo die Kinder sind.
    # Dringend bleibt sie unabhängig von der Gruppe - die Einteilung
    # sortiert nur die Schalter, über die Zustellung entscheidet LEISE.
    ("Familie", ("baby_cry", "birthday", "calendar", "departure", "medication",
                 "tasks", "shopping", "packlist", "weekahead", "presence",
                 "vouchers", "documents", "reminder", "konsolenzeit")),
    ("Betrieb", ("outage", "flattern", "device_down", "battery", "disk", "data_rescue",
                 "morning", "weekly_report")),
    # Leer, und trotzdem hier: Unter dieser Überschrift stehen die
    # Nachrichten aus selbst gebauten Abläufen. Sie haben keinen festen
    # Schlüssel - jeder Ablauf, der meldet, bringt seinen eigenen mit
    # (siehe AUTOMATION_PREFIX). Wer seinem Ablauf eine Kategorie gegeben
    # hat, findet ihn unter deren Namen.
    ("Aus Abläufen", ()),
]

# So beginnt der Schlüssel einer Nachricht aus einem selbst gebauten
# Ablauf. Früher liefen sie alle unter der einen Kategorie «Nachricht aus
# einem Ablauf»: Wer die Gefriertruhe nicht mehr gemeldet haben wollte,
# schaltete damit auch «Jemand weint im Kinderzimmer» ab. Jetzt bringt
# jeder meldende Ablauf seinen eigenen Schalter mit - benannt wie er
# selbst, einsortiert unter seiner Kategorie.
AUTOMATION_PREFIX = "automation:"


def automation_key(automation_id: str) -> str:
    """Der Schlüssel zu einem Ablauf (rein, testbar).

    An der Kennung, nicht am Namen: Ein umbenannter Ablauf soll nicht
    stillschweigend wieder bei allen aufpoppen, die ihn abbestellt haben.
    """
    return f"{AUTOMATION_PREFIX}{automation_id}"


def is_automation(key: str) -> bool:
    """Gehört dieser Schlüssel zu einem Ablauf? (rein, testbar)"""
    return str(key or "").startswith(AUTOMATION_PREFIX)


def known(key: str) -> bool:
    """Gibt es diese Kategorie? (rein, testbar)

    Die eingebauten stehen in CATEGORIES; die aus Abläufen entstehen zur
    Laufzeit und werden am Vorsatz erkannt. Ob es den Ablauf noch gibt,
    prüft hier bewusst niemand: Ein Ablauf, der gerade nicht läuft, soll
    seine Abbestellung behalten.
    """
    return key in CATEGORIES or is_automation(key)


def sendet_push(automation: Any) -> bool:
    """Schickt dieser Ablauf eine Nachricht? (rein, testbar)

    Auch aus dem Sonst-Zweig: «hat nicht geklappt» ist genau die
    Nachricht, die man bekommen will.
    """
    aktionen = list(getattr(automation, "actions", []) or []) + list(
        getattr(automation, "otherwise", []) or []
    )
    return any(
        isinstance(aktion, dict) and str(aktion.get("type")) == "notify"
        for aktion in aktionen
    )


def automation_categories(automations: Any) -> list[dict[str, str]]:
    """Je meldendem Ablauf eine Kategorie (rein, testbar).

    Die Gruppe ist die Kategorie des Ablaufs - wer seine Push-Abläufe
    «Push» nennt, findet sie im Profil unter «Push». Ohne Kategorie
    stehen sie unter «Aus Abläufen».
    """
    zeilen = []
    for automation in automations or []:
        if not sendet_push(automation):
            continue
        kategorie = str(getattr(automation, "category", "") or "").strip()
        zeilen.append(
            {
                "key": automation_key(str(getattr(automation, "id", ""))),
                "label": str(getattr(automation, "alias", "") or "Ohne Namen"),
                "group": kategorie or "Aus Abläufen",
            }
        )
    return zeilen


def migrate_muted(raw: Any, automation_keys: list[str]) -> list[dict[str, Any]] | None:
    """Die alte Sammelkategorie in einzelne Schalter übersetzen (rein).

    Wer «Nachricht aus einem Ablauf» abbestellt hatte, meinte alle - also
    werden daraus die Schlüssel aller meldenden Abläufe. Sie stehen dann
    im Profil einzeln da und lassen sich einzeln wieder einschalten;
    stillschweigend wieder alles zu schicken wäre die schlechtere
    Richtung. Gibt None zurück, wenn nichts zu tun ist.
    """
    zeilen = []
    geaendert = False
    for eintrag in raw or []:
        if not isinstance(eintrag, dict):
            continue
        stumm = [str(key) for key in eintrag.get("muted") or []]
        if "automation" in stumm:
            geaendert = True
            stumm = sorted({key for key in stumm if key != "automation"} | set(automation_keys))
        zeilen.append({**eintrag, "muted": stumm})
    return zeilen if geaendert else None

# Wohin eine Kategorie gehört, die in keiner Gruppe steht. Sie
# verschwinden zu lassen wäre der schlechtere Handel: Eine neue Kategorie
# wäre dann unsichtbar, statt bloss unsortiert.
OTHER_GROUP = "Weiteres"


def group_of(key: str) -> str:
    """Zu welcher Unterkategorie gehört diese Art Nachricht? (rein, testbar)"""
    for name, keys in GROUPS:
        if key in keys:
            return name
    return OTHER_GROUP


def group_order() -> list[str]:
    """Die Gruppen in Anzeige-Reihenfolge, «Weiteres» zuletzt (rein)."""
    return [name for name, _ in GROUPS] + [OTHER_GROUP]


def parse_muted(raw: Any) -> dict[str, set[str]]:
    """Gespeicherte Abbestellungen einlesen (rein, testbar).

    Unbekannte Schlüssel fliegen raus: Eine umbenannte Kategorie soll nicht
    stillschweigend jemanden stumm schalten.
    """
    result: dict[str, set[str]] = {}
    for entry in raw or []:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("user") or "")
        if not name:
            continue
        result[name] = {
            str(key) for key in entry.get("muted") or [] if known(str(key))
        }
    return result
EXPO_RECEIPTS = "https://exp.host/--/api/v2/push/getReceipts"

#: So lange wird nach dem Senden gewartet, bevor der Hub nach der
#: Zustell-Quittung fragt (Punkt 475 der Werkbank).
#:
#: Expo braucht ein paar Sekunden, bis eine dasteht; sofort zu fragen
#: hiesse, immer «noch nicht da» zu lesen. Fünfzehn Sekunden sind lang
#: genug für den Normalfall und kurz genug, dass die Antwort noch zur
#: Meldung gehört - wer nach einer Minute nachsieht, hat die Frage
#: «kam das an?» längst anders beantwortet.
QUITTUNG_NACH = 15.0

# Fehler, nach denen ein Token dauerhaft tot ist – App deinstalliert oder
# Berechtigung entzogen. Das Gerät fliegt dann aus der Liste.
DEAD_TOKEN_ERRORS = frozenset({"DeviceNotRegistered"})

# Was die Expo-Fehlercodes für uns bedeuten – roh sind sie wenig hilfreich.
ERROR_HINTS = {
    "DeviceNotRegistered": (
        "Das Gerät nimmt keine Nachrichten mehr an (App deinstalliert oder "
        "Benachrichtigungen entzogen). Es wurde abgemeldet – App einmal "
        "öffnen, dann meldet sie sich neu an."
    ),
    "InvalidCredentials": (
        "Expo hat für dieses Projekt keine gültigen Push-Zugangsdaten. Bei "
        "einem eigenen Build müssen sie einmal erzeugt werden "
        "(eas credentials)."
    ),
    "MessageTooBig": "Die Nachricht ist zu lang.",
    "MessageRateExceeded": "Zu viele Nachrichten in kurzer Zeit – später erneut.",
}

# Was Apple selbst ablehnt, reicht Expo im Klartext durch, ohne eigenen
# Code. Die Rohtexte sind zwar lesbar, sagen aber nicht, was zu tun ist.
APNS_HINTS = {
    "TopicDisallowed": (
        "Apple lehnt die Nachricht ab: Der Push-Token gehört zu einer "
        "anderen App-Kennung, als das hinterlegte Zertifikat abdeckt. "
        "Meist ein alter Token – noch von Expo Go oder einem früheren "
        "Build. Unter System → Push-Geräte die alten Einträge entfernen "
        "und die App einmal öffnen; sie meldet sich neu an. Bleibt es "
        "dabei, fehlt der App-Kennung im Apple-Konto die Berechtigung "
        "«Push Notifications» (Developer-Portal → Identifiers)."
    ),
    "BadDeviceToken": (
        "Apple kennt diesen Token nicht (mehr) – oder er stammt aus einem "
        "Build für die Entwicklungsumgebung, während produktiv gesendet "
        "wird. Gerät unter System → Push-Geräte entfernen und die App "
        "einmal öffnen."
    ),
    "DeviceTokenNotForTopic": (
        "Der Token gehört zu einer anderen App. Unter System → "
        "Push-Geräte entfernen und neu anmelden lassen."
    ),
    "ExpiredProviderToken": (
        "Expos Zugangsdaten für Apple sind abgelaufen. Einmal "
        "«npx eas-cli credentials -p ios» und den Push-Schlüssel erneuern."
    ),
}


#: Das Zeichen, an dem man einen Testversand erkennt.
#:
#: Ohne das läuft jemand los, weil «Wasser gemeldet» auf dem Telefon
#: steht - der Text ist ja absichtlich derselbe wie im Ernstfall. Vorn,
#: nicht hinten: Auf dem Sperrbildschirm wird der Titel abgeschnitten,
#: und das Ende sieht niemand. Hier und nicht in ``pushbeispiel``, weil
#: ``send`` daran erkennt, dass die Probe nicht auf den Tagesdeckel
#: zählt - und ``pushbeispiel`` dieses Modul schon importiert.
PROBE = "Probe: "

#: Vorsatz, mit dem ein Empfänger «eine Gruppe» heisst: to="gruppe:Eltern".
GRUPPE_PREFIX = "gruppe:"
#: Schlüssel in hub.data für die Empfängergruppen.
GRUPPEN_KEY = "push_gruppen"


def gruppen_lesen(rows: Any) -> dict[str, list[str]]:
    """Empfängergruppen aus der Ablage (rein, testbar).

    «Eltern» statt «Stefan und Livia» in jedem Ablauf: Kommt ein Kind
    dazu oder zieht jemand aus, ändert man eine Liste, nicht zwanzig
    Abläufe. Leere Gruppen fliegen raus - eine Gruppe ohne Mitglieder
    ist ein Ziel, das niemanden erreicht, und das merkt man erst, wenn
    die Meldung ausbleibt.
    """
    gruppen: dict[str, list[str]] = {}
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        name = str(row.get("name") or "").strip()
        mitglieder = [
            str(m).strip()
            for m in row.get("members") or []
            if isinstance(m, str) and str(m).strip()
        ]
        if name and mitglieder:
            gruppen[name] = list(dict.fromkeys(mitglieder))
    return gruppen


def gruppe_aus(to: str | None) -> str | None:
    """Der Gruppenname aus einem Ziel - oder None (rein, testbar)."""
    if to and to.startswith(GRUPPE_PREFIX):
        return to[len(GRUPPE_PREFIX):].strip() or None
    return None


# ── Bewegliche Ziele: wer gerade da ist (Punkt 599) ────────────────────────
#
# Der Hub weiss, wer zuhause ist - aber kein Empfänger hiess so. «Fenster
# Bad steht offen» ging um 22 Uhr auch an den, der in Zürich sitzt, und
# «Es klingelt» an alle, obwohl die Person im Flur die Klingel hört und
# nur die unterwegs das Bild braucht. Zwei Ziele nach dem Muster der
# Gruppen, nur dass ihre Mitglieder sich mit jedem Zonenwechsel ändern.

#: Ziel «wer gerade zuhause ist».
ZIEL_ANWESEND = "anwesend"
#: Ziel «wer nachweislich unterwegs ist».
ZIEL_UNTERWEGS = "unterwegs"
ANWESENHEITS_ZIELE = (ZIEL_ANWESEND, ZIEL_UNTERWEGS)

#: Was als «zuhause» zählt - dieselben Schreibweisen wie in
#: presence.anyone_home_state.
_ZUHAUSE = ("home", "on", "true")
#: Was weder zuhause noch weg ist: kein Telefon, keine Meldung.
_UNBEKANNT = ("", "unknown")


def anwesende(to: str | None, zustaende: dict[str, str] | None) -> set[str] | None:
    """Wer zu einem Anwesenheitsziel gehört (rein, testbar).

    ``zustaende`` ist Name → Ortungszustand. ``None`` heisst: ``to`` ist
    gar kein solches Ziel. Sonst die Namen - «anwesend» ist, wer
    ausdrücklich zuhause steht; «unterwegs», wer ausdrücklich anderswo
    steht (``away`` oder ein benannter Ort). Unbekannt zählt zu keinem
    von beiden: Über jemanden, dessen Telefon schweigt, sagt man weder
    das eine noch das andere (dieselbe Vorsicht wie in
    livekarten.nicht_zuhause).
    """
    if to not in ANWESENHEITS_ZIELE:
        return None
    namen: set[str] = set()
    for name, zustand in (zustaende or {}).items():
        wert = str(zustand or "").strip().lower()
        zuhause = wert in _ZUHAUSE
        weg = not zuhause and wert not in _UNBEKANNT
        if (to == ZIEL_ANWESEND and zuhause) or (to == ZIEL_UNTERWEGS and weg):
            namen.add(str(name))
    return namen


def is_expo_token(token: str) -> bool:
    return token.startswith("ExponentPushToken[") or token.startswith("ExpoPushToken[")


@dataclass
class PushResult:
    """Was aus einem Sendeversuch geworden ist.

    ``accepted`` sind die vom Expo-Dienst angenommenen Nachrichten – das ist
    noch keine Zustellung. Ob sie wirklich ankamen, sagt erst die Quittung
    zu ``ticket_ids``.
    """

    accepted: int = 0
    errors: list[str] = field(default_factory=list)
    ticket_ids: list[str] = field(default_factory=list)
    #: Gesetzt, wenn gar nicht erst gesendet wurde - Tagesdeckel,
    #: Ruhezeit, stillgestellt. Kein Fehler: Die Meldung steht auf dem
    #: Nachlese-Zettel, sie hat bloss nicht gebrummt. Ohne dieses Feld
    #: sähe «0 angenommen, 0 Fehler» aus wie ein stiller Ausfall.
    zurueckgehalten: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "accepted": self.accepted,
            "errors": list(self.errors),
            "ticket_ids": list(self.ticket_ids),
            "zurueckgehalten": self.zurueckgehalten,
        }


def explain(code: str, message: str) -> str:
    """Aus einem Expo-Fehlercode einen brauchbaren Satz machen (rein).

    Zwei Quellen: Expos eigene Codes und das, was Apple ablehnt. Letzteres
    kommt ohne Code, nur als Text – deshalb wird darin nach dem Grund
    gesucht, statt ihn wörtlich durchzureichen. «TopicDisallowed» sagt
    einem niemandem etwas; «der Token gehört zu einer anderen App-Kennung»
    schon.
    """
    hint = ERROR_HINTS.get(code)
    if hint:
        return hint
    for reason, text in APNS_HINTS.items():
        if reason in message or reason == code:
            return text
    return message or code or "Unbekannter Fehler des Push-Dienstes"


def parse_tickets(payload: Any, tokens: list[str]) -> tuple[PushResult, list[str]]:
    """Wertet die Antwort des Expo-Dienstes aus (rein, testbar).

    Expo antwortet auch dann mit HTTP 200, wenn einzelne Nachrichten
    abgelehnt werden – der Status steht je Nachricht in ``data``. Genau
    dort steht auch, warum nichts ankommt.

    Gibt das Ergebnis zurück und die Tokens, die endgültig tot sind.
    """
    result = PushResult()
    dead: list[str] = []
    if not isinstance(payload, dict):
        result.errors.append("Unerwartete Antwort des Push-Dienstes")
        return result, dead

    # Fehler auf Anfrageebene (z.B. kaputtes JSON) stehen ganz oben.
    for entry in payload.get("errors") or []:
        if isinstance(entry, dict):
            result.errors.append(explain(str(entry.get("code", "")), str(entry.get("message", ""))))

    tickets = payload.get("data")
    if not isinstance(tickets, list):
        return result, dead

    for index, ticket in enumerate(tickets):
        if not isinstance(ticket, dict):
            continue
        if ticket.get("status") == "ok":
            result.accepted += 1
            if ticket.get("id"):
                result.ticket_ids.append(str(ticket["id"]))
            continue
        details = ticket.get("details") or {}
        code = str(details.get("error", "")) if isinstance(details, dict) else ""
        result.errors.append(explain(code, str(ticket.get("message", ""))))
        if code in DEAD_TOKEN_ERRORS and index < len(tokens):
            dead.append(tokens[index])
    return result, dead


def parse_receipts(payload: Any) -> list[str]:
    """Zustell-Quittungen auswerten (rein, testbar).

    Erst hier zeigt sich, ob Apple bzw. Google die Nachricht angenommen
    hat – der Sendevorgang selbst weiss davon nichts. Zurück kommen die
    Fehlertexte; eine leere Liste heisst: alles zugestellt.
    """
    if not isinstance(payload, dict):
        return []
    receipts = payload.get("data")
    if not isinstance(receipts, dict):
        return []
    problems: list[str] = []
    for receipt in receipts.values():
        if not isinstance(receipt, dict) or receipt.get("status") == "ok":
            continue
        details = receipt.get("details") or {}
        code = str(details.get("error", "")) if isinstance(details, dict) else ""
        problems.append(explain(code, str(receipt.get("message", ""))))
    return problems


@dataclass
class PushDevice:
    token: str
    user: str
    label: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {"token": self.token, "user": self.user, "label": self.label}


class PushService:
    # Benutzername → abbestellte Kategorien. Der Hub füllt das aus den
    # gespeicherten Einstellungen.
    muted: dict[str, set[str]]
    # Benutzername → Ruhezeit, und Benutzername → was gerade auf Zeit
    # stillsteht. Aus derselben Quelle wie ``muted`` und aus demselben
    # Grund hier: Der Push-Dienst soll die Ablage nicht kennen müssen,
    # aber die Auswahl der Empfänger ist die eine Stelle, an der über
    # persönliche Einstellungen entschieden wird (core/pushruhe.py).
    ruhe: dict[str, dict[str, Any]]
    still: dict[str, dict[str, float]]
    # Abweichungen je Gerät (Punkt 471 der Werkbank): Token → eigene
    # Abbestellungen bzw. eigene Ruhezeit. Wer hier fehlt, folgt der
    # Person - das ist der Normalfall und war bis Punkt 471 der einzige.
    geraete_muted: dict[str, set[str]]
    geraete_ruhe: dict[str, dict[str, Any]]
    # Kategorie → einzige Empfängerin, solange der Testmodus läuft
    # (Punkt 712 der Werkbank). Fehlt eine Kategorie hier, gilt sie wie
    # bisher für alle Empfänger.
    test_kategorien: dict[str, str]

    def __init__(self, session_factory=None) -> None:
        self._devices: dict[str, PushDevice] = {}
        # Wird vom Hub gesetzt: Ruf mich, wenn sich die Geräteliste
        # ändert. Bewusst ein Rückruf und kein DataStore hier - der
        # Push-Dienst soll nichts über die Ablage wissen müssen.
        self.on_change: Any = None
        # Wird vom Hub gesetzt: Ruf mich mit jeder verschickten Meldung -
        # für den Nachlese-Zettel (core/pushverlauf.py). Derselbe Schnitt
        # wie bei on_change: kein DataStore hier drin.
        self.on_sent: Any = None
        # Wird vom Hub gesetzt: Trag nach, dass eine Meldung nicht
        # zugestellt wurde (Punkt 475). Derselbe Schnitt wie on_sent -
        # der Push-Dienst kennt die Ablage nicht.
        self.on_receipt: Any = None
        # Die laufenden Quittungs-Abfragen. Gehalten nur, damit der
        # Sammler sie nicht mitten im Warten abräumt.
        self._quittungen: set[asyncio.Task] = set()
        self.muted = {}
        self.ruhe = {}
        self.still = {}
        self.geraete_muted = {}
        self.geraete_ruhe = {}
        self.test_kategorien = {}
        # Im Haus geänderte Dringlichkeiten (``stufen_lesen``) und ob
        # Apple critical alerts erlaubt - beides setzt der Hub aus der
        # Ablage und der config.yaml, derselbe Schnitt wie bei ``muted``.
        self.stufen: dict[str, str] = {}
        self.kritisch_erlaubt = False
        # Empfängergruppen: Name → Benutzernamen (``gruppen_lesen``).
        self.gruppen: dict[str, list[str]] = {}
        # Wird von der Ortung gesetzt (integrations/geofence.py): «Wer
        # steht gerade wo?» als Name → Zustand, für die Ziele «anwesend»
        # und «unterwegs» (Punkt 599). Ohne Ortung bleibt es None, und
        # beide Ziele meinen dann alle.
        self.zustaende: Any = None
        # Wird vom Hub gesetzt: «Darf diese Kategorie jetzt noch?» Der
        # Tagesdeckel braucht einen Zählerstand, der Neustarts übersteht,
        # und der liegt in der hub.data. Ein Rückruf statt eines
        # DataStore - derselbe Schnitt wie bei on_change und on_sent.
        # Gibt den Grund zurück oder None - und zählt *nicht*: Das tut
        # ``zaehlen``, und zwar erst, wenn eine Nachricht wirklich
        # hinausgeht (Fehler aus der Runde 579 der Werkbank).
        self.bremse: Any = None
        # Wird vom Hub gesetzt: «Eine Meldung dieser Kategorie ist raus.»
        self.zaehlen: Any = None
        self._session_factory = session_factory or (
            lambda: aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15))
        )

    @property
    def devices(self) -> list[PushDevice]:
        return list(self._devices.values())

    def restore(self, rows: list[dict[str, Any]]) -> None:
        """Gespeicherte Anmeldungen zurückholen (beim Start).

        Ein Token, das inzwischen tot ist, merkt der erste Sendeversuch -
        Expo meldet DeviceNotRegistered, und der Eintrag fliegt dann von
        selbst raus. Beim Laden zu prüfen wäre eine Netzanfrage im
        Startpfad und brächte nichts.
        """
        for row in rows:
            token = str(row.get("token") or "")
            if is_expo_token(token):
                self._devices[token] = PushDevice(
                    token=token,
                    user=str(row.get("user") or ""),
                    label=str(row.get("label") or ""),
                )

    def _changed(self) -> None:
        if self.on_change is not None:
            self.on_change([device.as_dict() for device in self.devices])

    def register(self, token: str, user: str, label: str = "") -> PushDevice:
        device = PushDevice(token=token, user=user, label=label)
        # Nach Token abgelegt: Meldet sich dasselbe Gerät erneut an, wird der
        # Eintrag ersetzt statt verdoppelt.
        self._devices[token] = device
        self._changed()
        return device

    def umbenennen(self, alt: str, neu: str) -> int:
        """Geräte-Anmeldungen auf einen neuen Benutzernamen umschreiben.

        Beim Umbenennen eines Benutzers: Die Telefone sind nach Namen
        angemeldet, und ohne das hier gingen Push-Nachrichten an den
        alten Namen - also an niemanden - bis sich jede App das nächste
        Mal von selbst neu anmeldet.
        """
        betroffen = [d for d in self._devices.values() if d.user == alt]
        for device in betroffen:
            device.user = neu
        if betroffen:
            self._changed()
        if alt in self.muted:
            self.muted[neu] = self.muted.pop(alt)
        return len(betroffen)

    def unregister(self, token: str) -> bool:
        gone = self._devices.pop(token, None) is not None
        if gone:
            self._changed()
        return gone

    def zurueckhaltung(
        self, name: str, category: str | None, token: str | None = None
    ) -> str | None:
        """Warum diese Person diese Meldung gerade nicht bekommt (rein genug).

        Nicht das Abbestellen - das ist eine Entscheidung auf Dauer und
        steht in ``muted``. Hier geht es um das, was von selbst wieder
        aufhört: die Nacht und das Stillstellen auf Zeit. Was nie
        zurückgehalten wird, steht in ``pushruhe.IMMER_DURCH``.

        Die Stunde *und der Wochentag* kommen aus der Ortszeit des Hubs -
        dieselbe Uhr, nach der der Wächter seine Morgenmeldung schickt.
        Der Wochentag seit Punkt 479: Samstagmorgen ist nicht
        Dienstagmorgen.

        ``token`` ist das Gerät (Punkt 471). Hat es eine eigene Ruhezeit,
        gilt die - das iPad im Wohnzimmer darf nachts klingeln, das
        Telefon neben dem Bett nicht.
        """
        if not category:
            return None
        jetzt = time.localtime()
        ruhe = self.ruhe.get(name)
        if token is not None:
            eigene = self.geraete_ruhe.get(token)
            if eigene is not None:
                ruhe = eigene
        return pushruhe.haelt_zurueck(
            category,
            ruhe=ruhe,
            still=self.still.get(name),
            stunde=jetzt.tm_hour,
            wochentag=jetzt.tm_wday,
        )

    def recipients(
        self, users: list[Any], to: str = "all", category: str | None = None
    ) -> list[str]:
        """Wählt die Empfänger aus.

        ``to`` ist "all", eine Rolle ("bewohner"), ein Benutzername,
        eine Gruppe ("gruppe:Eltern", siehe ``gruppen_lesen``) oder eines
        der beweglichen Ziele "anwesend"/"unterwegs" (``anwesende``,
        Punkt 599). Gäste bekommen nur etwas, wenn sie ausdrücklich
        gemeint sind.

        Fällt niemand in «anwesend» oder «unterwegs» - weil die Ortung
        fehlt oder alle Telefone schweigen -, geht die Meldung an alle:
        Eine Meldung darf nicht an der Ortung scheitern.

        ``category`` ist die Art der Nachricht. Wer sie in seinem Profil
        abbestellt hat, fällt hier heraus – das ist die einzige Stelle, an
        der das geprüft wird, damit keine Nachrichtenart die Einstellung
        versehentlich übergeht. Dasselbe gilt seit Neuestem für die
        Ruhezeit und das Stillstellen auf Zeit: Auch sie gehören hierher
        und nicht an die dreissig Stellen, die melden.

        Steht ``category`` im Testmodus (Punkt 712), gilt ``to`` nicht -
        es geht ausschliesslich an die eine hinterlegte Person, ganz
        gleich ob sonst «all», eine Rolle oder eine Gruppe gemeint war.
        """
        by_name = {user.name: user for user in users}
        gruppe = gruppe_aus(to)
        mitglieder = set(self.gruppen.get(gruppe, ())) if gruppe else set()
        anwesend = anwesende(to, self.zustaende() if self.zustaende is not None else None)
        if anwesend is not None:
            if anwesend:
                gruppe, mitglieder = to, anwesend
            else:
                to = "all"
        tester = self.test_kategorien.get(category or "")
        tokens = []
        for device in self._devices.values():
            user = by_name.get(device.user)
            if user is None:
                continue
            if tester and device.user != tester:
                continue
            # Abbestellt - je Gerät, wo es dort etwas Eigenes gibt
            # (Punkt 471), sonst wie bisher je Person.
            stumm = self.geraete_muted.get(device.token)
            if stumm is None:
                stumm = self.muted.get(device.user, set())
            if category and category in stumm:
                continue
            if self.zurueckhaltung(device.user, category, device.token) is not None:
                continue
            if to == "all":
                if user.role != Role.GUEST:
                    tokens.append(device.token)
            elif to in Role.ALL:
                if user.role == to:
                    tokens.append(device.token)
            elif gruppe is not None:
                if device.user in mitglieder:
                    tokens.append(device.token)
            elif to == device.user:
                tokens.append(device.token)
        return tokens

    async def send(
        self,
        tokens: list[str],
        title: str,
        body: str,
        data: dict[str, Any] | None = None,
        image: str | None = None,
        category: str | None = None,
    ) -> PushResult:
        """Verschickt die Nachricht und sagt, was der Dienst dazu meint.

        Wichtig: ``accepted`` heisst «von Expo angenommen», nicht «beim
        Empfänger angekommen». Für die Zustellung gibt es ``delivered``.

        ``category`` ist dieselbe wie bei ``recipients`` und entscheidet
        hier über die Dringlichkeit - siehe ``dringlichkeit``. Fehlt sie,
        geht die Nachricht dringend raus: Das ist die Voreinstellung, bei
        der niemand etwas verpasst.

        ``image`` ist eine Adresse, die das *Telefon* selbst aufruft, während
        es die Nachricht anzeigt – ohne Anmeldung, denn die App läuft zu dem
        Zeitpunkt noch gar nicht. Was das bedeutet, steht in
        ``core/snapshots.py``.
        """
        valid = [token for token in tokens if is_expo_token(token)]

        # Wer ein Telefon angemeldet hat, die Kategorie nicht abbestellt
        # hat und trotzdem nichts bekommt: Ruhezeit oder stillgestellt.
        # ``recipients`` hat diese Tokens schon aussortiert - hier wird
        # bloss noch aufgeschrieben, wem etwas entgeht. Ohne das wäre die
        # Nacht ein Loch: Die Meldung käme nirgends an und stünde auch
        # auf keinem Zettel.
        #
        # Je *Gerät* gerechnet, nicht je Person - dieselbe Rechnung wie in
        # ``recipients`` (Fehler aus der Runde 579 der Werkbank). Vorher
        # stand hier nur die Ruhezeit der Person: Hatte allein das
        # Telefon eine eigene Ruhezeit (Punkt 471), fand der Zettel keinen
        # Grund, und die Meldung stand nirgends. Und hatte das iPad die
        # Kategorie abbestellt, die Person aber eine Ruhezeit, stand
        # «verpasst: Ruhezeit» da, obwohl das Telefon gebrummt hatte.
        # Deshalb: Wer auf irgendeinem Gerät erreicht wurde, hat nichts
        # verpasst; für alle anderen zählt das Gerät.
        durchgelassen = set(valid)
        erreicht = {
            device.user for device in self.devices if device.token in durchgelassen
        }
        zurueck: dict[str, str] = {}
        for device in self.devices:
            if not device.user or device.user in erreicht:
                continue
            stumm = self.geraete_muted.get(device.token)
            if stumm is None:
                stumm = self.muted.get(device.user, set())
            if category and category in stumm:
                continue
            grund = self.zurueckhaltung(device.user, category, device.token)
            if grund is not None:
                zurueck[device.user] = grund

        # Der Tagesdeckel gilt fürs Haus, nicht für eine Person: Er
        # begrenzt, was der Hub *schickt*. Erreicht heisst, dass niemand
        # sie bekommt - nachlesen kann man sie trotzdem. ``bremse`` liest
        # nur; gezählt wird weiter unten, wenn feststeht, dass wirklich
        # etwas hinausgeht (``zaehlen``).
        deckel = self.bremse(category) if (category and self.bremse is not None) else None
        if deckel:
            valid = []

        grund = deckel or (sorted(set(zurueck.values()))[0] if zurueck else None)
        if not tokens and grund is None:
            # Kein Telefon angemeldet - das ist kein Zurückhalten, und
            # ein Zettel, den niemand lesen kann, hilft niemandem. Auf
            # ``tokens`` geprüft und nicht auf ``valid``: Ein Token, den
            # Expo nie ausgestellt hat, ist ein Fehler und soll unten
            # als solcher gemeldet werden, nicht hier still verschwinden.
            return PushResult()
        stufe = dringlichkeit(category, self.stufen, self.kritisch_erlaubt)
        kategorie_knoepfe = knoepfe(category)
        verfall = verfall_sekunden(category)
        # Die Kategorie reist auch in den Nutzdaten mit: Beim
        # «Später»-Knopf reicht die App sie an /api/push/snooze zurück,
        # und die Wiedervorlage läuft dann unter derselben Kategorie.
        # Vorher stand sie nur oben als categoryId - die App fand in den
        # Daten nichts, die Wiedervorlage fiel auf «outage» zurück und
        # kam ohne Knöpfe; wer «outage» abbestellt hatte, bekam sie gar
        # nicht. Ein ausdrückliches data["category"] bleibt unangetastet.
        nutzdaten = dict(data or {})
        if category and "category" not in nutzdaten:
            nutzdaten["category"] = category
        messages = [
            {
                "to": token,
                "title": title,
                "body": body,
                "sound": "default",
                "data": nutzdaten,
                **stufe,
                # Die Knöpfe hängen an der Art der Meldung, nicht an ihrem
                # Text - deshalb reicht die Kennung; die Beschriftungen
                # kennt die App (core/push.py: knoepfe).
                **({"categoryId": kategorie_knoepfe} if kategorie_knoepfe else {}),
                **({"richContent": {"image": image}} if image else {}),
                # Das Verfallsdatum (Punkt 600): ``ttl`` in Sekunden ist
                # das Feld der Expo-Push-API, das an Apples apns-expiration
                # und Googles ttl weitergereicht wird.
                **({"ttl": verfall} if verfall else {}),
            }
            for token in valid
        ]

        # Der Zeitstempel der Zeile auf dem Nachlese-Zettel - daran
        # hängt der Quittungs-Vermerk (Punkt 475). None, wenn kein Zettel
        # geführt wird.
        marke: Any = None
        if self.on_sent is not None:
            # Vor dem Versand vermerkt: Auch eine Meldung, die bei Expo
            # hängenbleibt, war eine Meldung - und der Zettel soll nicht
            # vom Netz abhängen.
            empfaenger = sorted(
                {
                    device.user
                    for device in self.devices
                    if device.token in valid and device.user
                }
            )
            alle = {device.user for device in self.devices if device.user}
            # Wer zurückgehalten wurde, steht mit auf dem Zettel - für
            # ihn ist es genau die Meldung, die er verpasst hat. Der
            # Grund reist mit, sonst liest sich der Zettel wie eine
            # Meldung, die man übersehen hat.
            gesehen = sorted(set(empfaenger) | set(zurueck))
            marke = self.on_sent(
                {
                    "title": title,
                    "body": body,
                    "category": category,
                    # Ging es an alle Telefone, bleibt die Liste leer -
                    # «an alle» soll auch für morgen Angemeldete gelten.
                    "to": [] if set(gesehen) >= alle and not zurueck else gesehen,
                    "held": grund,
                    "held_for": sorted(zurueck),
                    # Wohin ein Tipp führt - der Posteingang braucht es
                    # (Punkt 472), und die Zeile kennt es ohnehin schon.
                    "ziel": nutzdaten.get("ziel"),
                }
            )

        if not messages:
            if grund is not None:
                log.info("Push «%s» zurückgehalten: %s", title, grund)
                return PushResult(zurueckgehalten=grund)
            return PushResult(errors=["Kein gültiger Expo-Push-Token angemeldet"])

        # Erst jetzt zählt der Tagesdeckel mit (Fehler aus der Runde 579
        # der Werkbank): Vorher zählte ``bremse`` beim Lesen, also auch
        # drei nächtliche Meldungen, die die Ruhezeit aller aufhielt -
        # und am Morgen war der Tag halb verbraucht, ohne dass jemand
        # etwas bekommen hatte. Die Probe zählt nicht: Wer die Vorschau
        # dreimal ansieht, soll damit nicht die echte Warnung verbrauchen.
        if category and self.zaehlen is not None and not title.startswith(PROBE):
            self.zaehlen(category)

        session = self._session_factory()
        try:
            async with session.post(EXPO_ENDPOINT, json=messages) as response:
                text = await response.text()
                if response.status >= 400:
                    # Ganz ins Log, gekürzt in die App: Wer per SSH
                    # nachsieht, will alles; wer in der App eine Meldung
                    # liest, will den Satz und nicht das JSON-Gerüst.
                    log.warning(
                        "Push fehlgeschlagen (%s): %s", response.status, text[:2000]
                    )
                    return PushResult(
                        errors=[push_fehlertext(response.status, text)]
                    )
                payload = await response.json(content_type=None)
        except Exception as err:
            # Eine gescheiterte Benachrichtigung darf die Automation nicht
            # abbrechen, die sie ausgelöst hat.
            log.warning("Push nicht zustellbar: %s", err)
            return PushResult(errors=[f"Push-Dienst nicht erreichbar: {err}"])
        finally:
            await session.close()

        result, dead = parse_tickets(payload, valid)
        for token in dead:
            # Tote Tokens sammeln sich sonst für immer an und verfälschen
            # jede Zählung «an n Geräte verschickt».
            self.unregister(token)
            log.info("Push-Gerät abgemeldet, Token wird von Expo abgelehnt")
        for message in result.errors:
            log.warning("Push abgelehnt: %s", message)
        # Immer eine Zeile, auch wenn alles glattging: Sonst lässt sich im
        # Log nicht unterscheiden, ob nichts schiefging oder ob überhaupt
        # nie etwas gesendet wurde.
        log.info(
            "Push «%s»: %d von %d angenommen%s",
            title,
            result.accepted,
            len(messages),
            f", {len(result.errors)} abgelehnt" if result.errors else "",
        )
        # Ob sie wirklich ankam, weiss erst die Quittung (Punkt 475 der
        # Werkbank). Nebenher und nicht hier: Der Ablauf, der gemeldet
        # hat, soll nicht zwanzig Sekunden auf Apple warten.
        if result.ticket_ids and marke is not None:
            self._quittung_nachfassen(result.ticket_ids, marke, title)
        return result

    def _quittung_nachfassen(
        self, ticket_ids: list[str], marke: Any, title: str
    ) -> None:
        """Nach den Zustell-Quittungen sehen - später und nebenher.

        Expo braucht ein paar Sekunden, bis eine Quittung dasteht; sofort
        zu fragen hiesse, immer «noch nicht da» zu lesen. Fünfzehn
        Sekunden sind lang genug für den Normalfall und kurz genug, dass
        die Antwort noch zur Meldung gehört.

        Fehler werden geschluckt: Eine Quittung, die sich nicht abholen
        lässt, ist kein Grund, irgendetwas anderes scheitern zu lassen.
        Der Zettel bleibt dann eben ohne Vermerk - das ist derselbe Stand
        wie vor Punkt 475.
        """

        async def nachsehen() -> None:
            try:
                await asyncio.sleep(QUITTUNG_NACH)
                probleme = await self.delivered(ticket_ids)
                if probleme and self.on_receipt is not None:
                    self.on_receipt(marke, probleme)
                    log.warning(
                        "Push «%s» nicht zugestellt: %s", title, "; ".join(probleme)
                    )
            except asyncio.CancelledError:
                raise
            except Exception:
                log.debug("Quittung nicht auswertbar", exc_info=True)

        try:
            task = asyncio.create_task(nachsehen())
        except RuntimeError:
            # Kein laufender Ereignisschleifen-Kontext (Test, Skript) -
            # dann gibt es eben keinen Vermerk.
            return
        self._quittungen.add(task)
        task.add_done_callback(self._quittungen.discard)

    async def delivered(self, ticket_ids: list[str]) -> list[str]:
        """Holt die Zustell-Quittungen zu bereits gesendeten Nachrichten.

        Der Sendevorgang endet bei Expo; ob Apple oder Google die Nachricht
        wirklich ausgeliefert haben, steht erst in der Quittung. Zurück
        kommen die Fehlertexte – leer heisst: zugestellt.
        """
        if not ticket_ids:
            return []
        session = self._session_factory()
        try:
            async with session.post(EXPO_RECEIPTS, json={"ids": ticket_ids}) as response:
                if response.status >= 400:
                    return []
                payload = await response.json(content_type=None)
        except Exception as err:
            log.warning("Quittungen nicht abrufbar: %s", err)
            return []
        finally:
            await session.close()
        problems = parse_receipts(payload)
        for message in problems:
            log.warning("Push nicht zugestellt: %s", message)
        if not problems:
            log.info("Push zugestellt (%d Quittung(en) ohne Beanstandung)", len(ticket_ids))
        return problems
