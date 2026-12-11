"""Live-Karten auf dem iPhone-Sperrbildschirm - eine Form, viele Inhalte.

Die Haustür-Karte (liveaktivitaet.py) war die erste; hier kommen die
übrigen dazu: Küchen-Timer, laufende Waschmaschine, Grill-Temperatur,
Saugroboter, fällige Erinnerungen und die Alarmanlage. Statt je Karte
eine eigene Swift-Struktur zu bauen, gibt es **eine** generische
(HausAktivitaetAttributes in der App): Titel, Text, Symbol, wahlweise
Countdown und Fortschritt. Was auf der Karte steht, entscheidet allein
der Hub - eine neue Kartenart ist damit reiner Hub-Code.

Der Ablauf je Runde (TAKT_SEKUNDEN):

  1. Aus dem Zustand des Hauses die *gewünschten* Karten rechnen - reine
     Funktionen je Treiber, eine je Kartenart.
  2. Mit den *laufenden* Karten abgleichen: Neues starten (APNs
     «push-to-start»), Geändertes aktualisieren, Verschwundenes beenden.
  3. Merken, was läuft - samt der Aktivitäts-Tokens, die die App nach
     dem Start zurückmeldet (nur damit lässt sich aktualisieren und
     beenden).

Der Versand läuft über denselben Draht wie die Haustür-Karte
(liveaktivitaet.ApnsVersand); ohne apns-Block bleibt alles aus. Der
Profil-Schalter («Live-Aktivitäten», user_prefs.liveTuer) gilt auch
hier.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from typing import Any
from urllib.parse import quote

from . import brandmelder, grillmeldung, laufzeit, liveaktivitaet, presence

log = logging.getLogger(__name__)

TAKT_SEKUNDEN = 20.0

#: Muss wortgleich zum Strukturnamen in der App sein (modules/
#: live-aktivitaet und targets/widget) - Apple ordnet den Start-Push
#: allein über diesen Namen zu.
ATTRIBUTES_TYPE = "HausAktivitaetAttributes"

#: «push-to-start»-Tokens der Telefone für die generische Karte - ein
#: eigener Topf, denn Apple stellt sie **je Strukturtyp** aus; das
#: Haustür-Token passt hier nicht.
START_KEY = "live_start_tokens"

#: Was gerade läuft: {user, art, stand, activity_tokens, aktualisiert}.
KARTEN_KEY = "live_cards"

#: Frühestens alle so viele Sekunden ein Update je Karte - der Grill
#: meldet sonst im Sekundentakt, und Apple deckelt das Budget je
#: Aktivität ohnehin.
UPDATE_ABSTAND = 45.0

#: Der Grill darf öfter (Punkt 558): Er misst alle dreissig Sekunden
#: (integrations/pitboss.py, scan_interval), die Kachel in der App zeigt
#: jeden Messwert sofort - und die Karte auf dem Sperrbildschirm hing
#: mit 45 s Abstand auf einem 20-s-Takt bis zu anderthalb Minuten
#: hinterher: «In der Live-Aktivität steht 108, der Grill hat aber schon
#: 110.» Jeder Takt, in dem sich etwas geändert hat, darf jetzt senden;
#: öfter als der Grill misst, wird es dadurch nicht. Das Budget von
#: Apple trägt das - die App meldet häufige Updates an
#: (NSSupportsLiveActivitiesFrequentUpdates in app.json).
GRILL_UPDATE_ABSTAND = 15.0

#: So lange bleibt eine Karte vorgemerkt, deren Ende mangels Token nicht
#: rausging - danach hat iOS sie ohnehin selbst abgeräumt.
NACHHALL_SEKUNDEN = 12 * 3600.0

#: So lange gilt eine Karte, die der Hub nicht beenden konnte, noch als
#: «liegt da» - kommt ihre Art in dieser Zeit wieder, übernimmt er sie,
#: statt eine zweite daneben zu legen.
#:
#: Gemeldet mit Bild: dreimal «PlayStation 5 - eingeschaltet»
#: untereinander. «Dies sollte doch nur einmal da sein.» Die Konsole
#: galt dem Hub kurz als aus und gleich wieder als an; das Ende der
#: Karte ging mangels Token nicht hinaus, also lag sie noch - und der
#: Hub startete eine zweite, dann eine dritte. «Lieber eine Karte zu
#: viel» war die Lehre aus einem anderen Fehler (siehe `liegt_noch`),
#: und sie bleibt für den Fall, dass zwischen Aus und An wirklich Zeit
#: liegt. Innerhalb von zehn Minuten aber ist die alte Karte mit
#: Sicherheit noch da: Der Hub selbst hat sie nicht wegbekommen.
WIEDERKEHR_SEKUNDEN = 600.0


# ── Registrierung (rein, testbar) ─────────────────────────────────────────


def registrieren(rows: Any, user: str, token: str, label: str = "") -> list[dict[str, Any]]:
    """Ein Telefon für die generische Karte anmelden - ersetzt statt doppelt.

    Je Telefon und nicht je Token, aus demselben Grund wie bei der
    Haustür-Karte (liveaktivitaet.registrieren): Apple stellt das
    Start-Token immer wieder neu aus, und jede stehengebliebene Zeile
    ist später eine weitere Karte auf demselben Sperrbildschirm.

    Und wie dort: Eine Anmeldung MIT Gerätenamen räumt die namenlosen
    Zeilen desselben Kontos gleich mit weg - sie stammen aus Fassungen
    vor den Namen und sind fast sicher dasselbe Telefon von früher;
    jede war sonst eine doppelte Karte.
    """
    name = str(label or "")
    neue = [
        row
        for row in (rows or [])
        if isinstance(row, dict)
        and row.get("token") != token
        and not (
            name
            and str(row.get("user") or "") == user
            and str(row.get("label") or "") in ("", name)
        )
    ]
    neue.append({"user": user, "token": token, "label": label})
    return neue


def abmelden(rows: Any, token: str) -> list[dict[str, Any]]:
    return [
        row
        for row in (rows or [])
        if isinstance(row, dict) and row.get("token") != token
    ]


#: Tokens liegen gebliebener Karten - fürs Nach-Beenden im nächsten Takt.
#:
#: Der Fall dahinter, gemeldet am Fernseher: Die Karte startet per Push,
#: während das Telefon gesperrt ist - ihr Token meldet die App erst beim
#: nächsten Öffnen. Geht der Fernseher vorher aus, will der Hub beenden,
#: hat aber kein Token, und die Karte bleibt stundenlang liegen. Kommt
#: das Token dann endlich an und es gibt zu seiner Art keine laufende
#: Karte mehr, gehört genau diese Aktivität beendet - dasselbe Muster
#: wie bei der Türkarte (liveaktivitaet.VERWAIST_KEY).
VERWAIST_KEY = "live_cards_verwaist"


def hat_karte(rows: Any, user: str, art: str) -> bool:
    """Läuft laut Hub eine Karte dieser Art für diese Person? (rein, testbar)"""
    return any(
        isinstance(row, dict) and row.get("user") == user and row.get("art") == art
        for row in rows or []
    )


def verwaist_merken(rows: Any, user: str, token: str) -> list[dict[str, Any]]:
    """Ein Token zum Nach-Beenden vormerken (rein, testbar)."""
    neue = [
        row
        for row in (rows or [])
        if isinstance(row, dict) and row.get("token") != token
    ]
    return [*neue, {"user": user, "token": token}]


def token_merken(rows: Any, user: str, art: str, token: str) -> list[Any]:
    """Das Aktivitäts-Token einer laufenden Karte nachtragen (rein, testbar).

    Die App meldet es nach dem Start zurück; erst damit lassen sich
    Updates und das Ende schicken. Je Karte eine Liste - eine Person hat
    unter Umständen zwei Telefone, und beide zeigen dieselbe Karte.
    """
    neue = []
    for row in rows or []:
        if (
            isinstance(row, dict)
            and row.get("user") == user
            and row.get("art") == art
            and token not in (row.get("activity_tokens") or [])
        ):
            row = {**row, "activity_tokens": [*(row.get("activity_tokens") or []), token]}
        neue.append(row)
    return neue


# ── Die Treiber: aus Hauszustand werden gewünschte Karten ─────────────────


def erreichbar(entity: Any) -> bool:
    """Weiss der Hub gerade wirklich, wie es um das Gerät steht? (rein, testbar)

    Der gemeldete Fall: Beide Fernseher waren längst aus, ihre Karten
    lagen trotzdem noch auf dem Sperrbildschirm - «Küche · Relaxing
    Sounds» und «Fernseher Wohnzimmer · eingeschaltet». Ein
    Cast-Gerät fällt mit dem Ausschalten aus dem Netz, und die
    Integration setzt dann nur ``available=False``, ohne den Zustand
    anzufassen (integrations/google_cast.py: ``update_state(id, {},
    available=False)``). Für den Hub lief die Sitzung damit ewig
    weiter: Er *wollte* die Karte weiter, beendete sie nie - und selbst
    das Nach-Beenden beim App-Start griff nicht, weil zu dieser Art ja
    noch eine Karte laufen sollte (hat_karte).

    Also: Was der Hub nicht erreicht, läuft für die Karte nicht. Der
    letzte Zustand ist dann eine Erinnerung und kein Messwert - und
    eine Karte, die man nicht mehr loswird, ist schlimmer als eine, die
    einen Takt zu früh geht.
    """
    return getattr(entity, "available", True) is not False

#
# Jede Karte: {"art": eindeutig, "user": Name oder None (= alle),
# "state": {titel, text, symbol, farbe?, endet?, fortschritt?, url?},
# "ende": {state?, sichtbar?}} - `ende` sagt, was beim Abräumen kurz
# stehen bleibt (die Waschmaschine darf «Fertig» sagen).


#: So lange bleibt «Abgelaufen» auf dem Sperrbildschirm stehen (Punkt
#: 605). Kürzer als die Waschmaschine (900 s): Ein Timer ruft, die
#: Maschine wartet.
TIMER_NACHKLANG = 600


def timer_knoepfe(timer_id: str) -> list[dict[str, Any]]:
    """Die zwei Griffe auf der Timer-Karte: Stopp und +5 min (rein, testbar).

    Punkt 605 der Werkbank: Anders als Sauger und Fernseher trug die
    Timer-Karte keine Knöpfe - Stoppen ging nur über App oder Uhr, mit
    Teigfingern der lange Weg. Beides als POST, weil der Karten-Knopf
    nur das kann (api/routes/haus.py). Harmlos im Sinne der
    Sperrbildschirm-Regel: Schlimmstenfalls klingelt der Eierwecker fünf
    Minuten später oder gar nicht.
    """
    pfad = f"/api/timers/{quote(str(timer_id), safe='')}"
    return [
        {"symbol": "stop.fill", "pfad": f"{pfad}/abbrechen", "body": ""},
        {"symbol": "plus", "pfad": f"{pfad}/verlaengern", "body": json.dumps({"minutes": 5})},
    ]


def karten_timer(timers: Any) -> list[dict[str, Any]]:
    """Je laufendem Küchen-Timer eine Karte mit Countdown.

    Mit Schluss-Bild (Punkt 605): Der Hub nimmt den Timer aus der Liste,
    *bevor* er meldet (core/timers.py, _run) - damit fiel die Karte in
    der Sekunde vom Sperrbildschirm, in der er klingelte, und wer das
    Brummen verpasst hatte, fand nichts mehr vor. Jetzt bleibt
    «Abgelaufen - Pasta» zehn Minuten in Orange stehen, wie die
    Waschmaschine ihr «Fertig».
    """
    karten = []
    for eintrag in timers or []:
        if not isinstance(eintrag, dict) or not eintrag.get("id"):
            continue
        text = str(eintrag.get("text") or "")
        karten.append(
            {
                "art": f"timer:{eintrag['id']}",
                "user": None,
                "state": {
                    "titel": "Küchen-Timer",
                    "text": text,
                    "symbol": "timer",
                    "endet": float(eintrag.get("ends_at") or 0) or None,
                    "url": "homepilot://timer",
                    "knoepfe": timer_knoepfe(str(eintrag["id"])),
                },
                "ende": {
                    "state": {
                        "titel": "Küchen-Timer",
                        "text": f"Abgelaufen - {text}" if text else "Abgelaufen",
                        "symbol": "timer",
                        "farbe": "orange",
                        "url": "homepilot://timer",
                    },
                    "sichtbar": TIMER_NACHKLANG,
                },
            }
        )
    return karten


def raum_url(entity: Any) -> str | None:
    """Wohin ein Tipp auf die Geräte-Karte führt (rein, testbar).

    In den Raum des Geräts: Der Geschirrspüler steht in der Küche, die
    Waschmaschine in der Waschküche - dort ist die Kachel mit allem, was
    man nach dem Tipp wissen oder tun will. Vorher trug die Karte gar
    keine Adresse, und der Tipp öffnete bloss die Startseite.

    Ohne Raum keine Adresse: Dann bleibt es beim bisherigen Verhalten,
    statt in einen Raum zu springen, der nicht stimmt. Der Name wird
    kodiert - «Waschküche» trägt einen Umlaut, und die App entschlüsselt
    ihn wieder (decodeURIComponent im Adress-Handler).
    """
    raum = getattr(entity, "room", None)
    if not raum:
        return None
    return f"homepilot://raum/{quote(str(raum))}"


def grill_url(entity: Any) -> str:
    """Wohin ein Tipp auf die Grillkarte führt (rein, testbar).

    Nicht bloss in den Raum wie bei der Waschmaschine (raum_url): Beim
    Grill will man nach dem Tipp sofort die vier Fühler sehen und ein
    Ziel setzen können, und das steht im Vollbild der Kachel
    (screens/dashboard/Grillvollbild.tsx). Der Weg über den Raum liesse
    einen auf der Raumseite stehen, mit der Kachel irgendwo dazwischen -
    genau der Zwischenschritt, den man mit heissen Händen nicht macht.

    Die Kennung wird kodiert; sie trägt einen Punkt und darf auch
    Zeichen enthalten, die in einer Adresse etwas anderes bedeuten.
    """
    return f"homepilot://grill/{quote(str(entity.id), safe='')}"


def _geraete_symbol(label: str) -> str:
    tief = label.lower()
    if "geschirr" in tief:
        return "dishwasher"
    if "trockner" in tief or "tumbler" in tief:
        return "dryer"
    return "washer"


def karten_geraete(
    entities: list[Any], cycles: Any = None, jetzt_s: float | None = None
) -> list[dict[str, Any]]:
    """Laufende Haushaltsgeräte - mit Countdown und Balken.

    Der Grill ist auch ein «appliance», bekommt aber seine eigene Karte
    (karten_grill) - erkennbar am Temperaturziel, das eine Waschmaschine
    nicht führt.

    Die Karte gab es schon, sie war aber blosser Text: «Buntwäsche · noch
    ~23 min», und diese Zahl blieb stehen, bis der nächste Push kam. Auf
    dem Sperrbildschirm, wo man im Vorbeigehen hinsieht, ist eine
    Minutenzahl von vor drei Minuten aber schlechter als keine.

    Zwei Felder, die die Karte längst kann (targets/widget/index.swift):
    ``endet`` zählt von selbst herunter - ohne einen einzigen weiteren
    Push -, und ``fortschritt`` zeigt, ob das viel oder wenig ist. Die
    Programmdauer wird dafür nicht geraten, sondern aus den letzten
    Läufen desselben Geräts geschätzt; ohne genug Läufe bleibt der
    Balken weg (core/laufzeit.py).
    """
    jetzt = time.time() if jetzt_s is None else jetzt_s
    karten = []
    for entity in entities:
        if entity.kind != "appliance" or entity.state.get("state") != "running":
            continue
        if not erreichbar(entity):
            continue
        if entity.state.get("target") is not None:
            continue
        minuten = entity.state.get("minutes_left")
        programm = str(entity.state.get("program") or "läuft")
        try:
            rest = float(minuten) if minuten is not None else None
        except (TypeError, ValueError):
            rest = None
        # Mit Countdown gehört die Zahl nicht mehr in den Text: Sie
        # stünde zweimal da, einmal davon veraltet.
        text = programm if rest else (f"{programm} · noch ~{int(minuten)} min" if minuten else programm)
        anteil = laufzeit.fortschritt(rest, laufzeit.typische_dauer(cycles, entity.id))
        url = raum_url(entity)
        karten.append(
            {
                "art": f"geraet:{entity.id}",
                "user": None,
                "state": {
                    "titel": entity.label,
                    "text": text,
                    "symbol": _geraete_symbol(entity.label),
                    **({"endet": round(jetzt + rest * 60, 1)} if rest else {}),
                    **({"fortschritt": anteil} if anteil is not None else {}),
                    **({"url": url} if url else {}),
                },
                # Beim Programmende kurz «Fertig» stehen lassen - genau
                # der Moment, in dem die Karte ihren Zweck erfüllt.
                "ende": {
                    "state": {
                        "titel": entity.label,
                        "text": "Fertig - ausräumen",
                        "symbol": _geraete_symbol(entity.label),
                        # Auch auf «Fertig» führt der Tipp in den Raum -
                        # gerade dann will man zur Maschine.
                        **({"url": url} if url else {}),
                    },
                    "sichtbar": 900,
                },
            }
        )
    return karten


#: Welche Farbe welcher Fleischfühler auf der Karte bekommt.
#:
#: Fest je Nummer und nicht der Reihe nach vergeben: Fühler 2 ist am
#: Sonntag derselbe wie am Montag, und wer beim Blick aufs Telefon «der
#: gelbe ist das Nackenstück» denkt, soll das auch beim zweiten Stück
#: Fleisch noch dürfen. Vier Farben, vier Fühler (Punkt 553).
# Die Farben, die der Grill selbst seinen Fühlern gibt - abgelesen aus
# der Hersteller-App (Punkt 557): 1 grün, 2 gelb, 3 rot, 4 violett.
# Vorher stand hier «1 blau, 4 grün», geraten; wer die gelbe 2 auf dem
# Gerät sucht, soll auf der Karte dieselbe finden.
FUEHLERFARBEN = {1: "gruen", 2: "gelb", 3: "rot", 4: "violett"}


def grilltext(ist: Any, ziel: float, einheit: str) -> str:
    """Die Zeile unter der grossen Zahl (rein, testbar).

    «Heizt auf 110°» statt «104° → 110°»: Die Ist-Temperatur steht auf
    der neuen Karte gross daneben, und zweimal dieselbe Zahl auf einer
    Karte liest niemand zweimal. Steht der Grill auf Temperatur, sagt
    die Zeile das - «heizt auf 110°», während er seit einer Stunde 110°
    hält, wäre falsch.
    """
    ziel_text = f"{round(ziel)}{einheit}"
    if ist is None:
        return f"Ziel {ziel_text}"
    # Derselbe Spielraum wie bei der Meldung «ist auf Temperatur»
    # (core/grillmeldung.py): Stünde hier eine eigene Zahl, sagte die
    # Karte «Hält 110°», während die Push noch nicht gekommen ist - und
    # man suchte den Fehler bei der Push.
    if grillmeldung.auf_temperatur(ist, ziel):
        return f"Hält {ziel_text}"
    return f"Heizt auf {ziel_text}"


def fuehlerwerte(
    entity: Any, einheit: str, ziele: dict[int, float] | None = None
) -> list[dict[str, Any]]:
    """Die belegten Fleischfühler als Kreise für die Karte (rein, testbar).

    Nur die eingesteckten: Ein leerer Kreis mit «–» sagt nichts und
    nimmt den übrigen den Platz (integrations/pitboss.py,
    probe_temperatures führt nur belegte).

    Mit Ziel trägt der Kreis seinen Anteil (Punkt 570): Der Ring wächst
    auf das Ziel zu, wie im Grillblatt und in der Hersteller-App. Ohne
    Ziel fehlt das Feld, und das Widget zeichnet den vollen Ring.
    """
    werte = []
    for nummer in (1, 2, 3, 4):
        temp = entity.state.get(f"probe_{nummer}")
        if temp is None:
            continue
        ziel = (ziele or {}).get(nummer)
        anteil = grillmeldung.fuehleranteil(temp, ziel)
        werte.append(
            {
                "nummer": str(nummer),
                "wert": f"{round(float(temp))}{einheit}",
                "farbe": FUEHLERFARBEN[nummer],
                **({"anteil": round(anteil, 3)} if anteil is not None else {}),
            }
        )
    return werte


def grill_link(entity: Any) -> dict[str, Any]:
    """Was unten in der Mitte der Grillkarte steht (rein, testbar).

    In der Hersteller-App ist es «SET TIMER» (Punkt 556), und das ist
    beim Grillen genau der zweite Griff nach dem Blick auf die
    Temperatur - «in vierzig Minuten nachsehen». Gestellt wird der Timer
    seit Punkt 561 im Grillblatt selbst, also führt der Griff dorthin -
    vorher in die Küche zum Küchen-Timer, «und nicht auf die
    Küchen-Timer», hiess es dann aus dem Haus.
    Als Inhalt vom Hub und nicht fest im Widget: Die Karte ist eine Form
    für alles, und was auf ihr steht, entscheidet allein der Hub.
    """
    return {"symbol": "timer", "text": "Timer stellen", "url": grill_url(entity)}


def karten_grill(
    entities: list[Any], ziele_zeilen: Any = None
) -> list[dict[str, Any]]:
    """Der Grill: Ist- gegen Zieltemperatur, live - samt Fleischfühlern.

    Die Form stammt aus der Hersteller-App, und zwar auf Wunsch aus dem
    Haus (Punkt 553): die Gartemperatur gross, darunter wohin sie will
    und ein Balken, und rechts je ein Kreis für die eingesteckten
    Fühler. Das ist beim Grillen genau die Reihenfolge, in der man
    hinsieht - erst «ist der Ofen so weit», dann «ist das Fleisch so
    weit».
    """
    karten = []
    for entity in entities:
        if entity.kind != "appliance" or entity.state.get("state") != "running":
            continue
        if not erreichbar(entity):
            continue
        ziel = entity.state.get("target")
        if ziel is None:
            continue
        ist = entity.state.get("temperature")
        # Die Einheit kommt vom Gerät: Ein Grill in Fahrenheit meldet
        # 350, und «350°C» wäre eine Behauptung über glühendes Blech.
        einheit = str(entity.state.get("unit") or "°")
        fuehler = fuehlerwerte(
            entity, einheit, grillmeldung.fuehlerziele(ziele_zeilen, entity.id)
        )
        url = grill_url(entity)
        karten.append(
            {
                "art": f"grill:{entity.id}",
                "user": None,
                # So oft, wie der Grill misst - siehe GRILL_UPDATE_ABSTAND.
                "abstand": GRILL_UPDATE_ABSTAND,
                "state": {
                    "titel": entity.label,
                    "text": grilltext(ist, float(ziel), einheit),
                    "symbol": "flame",
                    # Die grosse Zahl. Sie macht aus der schmalen Zeile
                    # die Karte, die man vom Sofa aus lesen kann - eine
                    # ältere App-Hülle überliest das Feld einfach und
                    # zeigt weiter die Zeile (Codable).
                    **(
                        {"gross": f"{round(float(ist))}{einheit}"}
                        if ist is not None
                        else {}
                    ),
                    # Ohne eingesteckten Fühler bleibt das Feld weg,
                    # statt eine leere Liste zu schicken: Die Karte soll
                    # keinen Platz für Kreise reservieren, die es nicht
                    # gibt.
                    **({"werte": fuehler} if fuehler else {}),
                    "link": grill_link(entity),
                    # Wie nah dran - für den Fortschrittsbalken.
                    "fortschritt": (
                        max(0.0, min(1.0, float(ist) / float(ziel)))
                        if ist is not None and float(ziel) > 0
                        else None
                    ),
                    **({"url": url} if url else {}),
                },
            }
        )
    return karten


def sauger_knoepfe(entity: Any) -> list[dict[str, Any]]:
    """Die Griffe auf der Sauger-Karte (rein, testbar).

    Pause bzw. Weiter je nach Zustand, dazu «zur Station» - und nur
    Befehle, die dieser Sauger wirklich kennt. Das Widget versteht die
    Knöpfe nicht: Es zeichnet das Symbol und ruft Pfad samt Body auf
    (targets/widget/index.swift, KartenBefehlIntent) - dieselbe
    Arbeitsteilung wie bei den Widget-Knöpfen. Alles Harmlose im Sinne
    der Sperrbildschirm-Regel (lib/mitteilungsknoepfe.ts): Wer das
    Telefon vom Tisch nimmt, kann höchstens den Sauger heimschicken.
    """
    befehle = getattr(entity, "commands", None) or []
    pfad = f"/api/entities/{entity.id}/command"

    def knopf(symbol: str, command: str) -> dict[str, Any]:
        return {"symbol": symbol, "pfad": pfad, "body": json.dumps({"command": command})}

    laeuft = entity.state.get("state") == "cleaning"
    knoepfe = []
    if laeuft and "pause" in befehle:
        knoepfe.append(knopf("pause.fill", "pause"))
    if not laeuft and "start" in befehle:
        # `start` setzt eine pausierte Reinigung fort - derselbe Befehl
        # wie in der App (VacuumHome).
        knoepfe.append(knopf("play.fill", "start"))
    if "dock" in befehle:
        knoepfe.append(knopf("house.fill", "dock"))
    return knoepfe


def karten_sauger(entities: list[Any]) -> list[dict[str, Any]]:
    """Der Saugroboter, solange er unterwegs ist.

    «cleaning» deckt seit integrations/roborock.py (zustand_name) auch
    das Reinigen einzelner Räume ab. Vorher blieb die Live-Karte beim
    Segmentreinigen ganz aus - also genau dann, wenn man den Sauger
    gezielt in die Küche geschickt hat und zusieht.

    «paused» gehört seit den Karten-Knöpfen dazu: Wer auf der Karte
    Pause drückt, soll dort auch Weiter drücken können - verschwände
    die Karte mit der Pause, nähme der eine Knopf den anderen mit.
    """
    karten = []
    for entity in entities:
        if entity.kind != "vacuum" or entity.state.get("state") not in (
            "cleaning",
            "paused",
        ):
            continue
        if not erreichbar(entity):
            continue
        akku = entity.state.get("battery")
        flaeche = entity.state.get("clean_area_m2")
        teile = ["saugt" if entity.state.get("state") == "cleaning" else "pausiert"]
        if flaeche:
            teile.append(f"{flaeche} m²")
        if akku is not None:
            teile.append(f"Akku {int(akku)} %")
        url = raum_url(entity)
        knoepfe = sauger_knoepfe(entity)
        karten.append(
            {
                "art": f"sauger:{entity.id}",
                "user": None,
                "state": {
                    "titel": entity.label,
                    "text": " · ".join(teile),
                    "symbol": "fan",
                    **({"url": url} if url else {}),
                    **({"knoepfe": knoepfe} if knoepfe else {}),
                },
            }
        )
    return karten


#: Wann ein Fernseher als eingeschaltet gilt. «idle» und «standby»
#: fehlen bewusst: Ein Cast-Fernseher im Hintergrundbild ist kein
#: Fernsehabend, und eine Karte dafür wäre Dauermöblierung.
TV_AN = frozenset({"on", "playing", "paused", "buffering"})


def _tv_app(entity: Any) -> str | None:
    app = entity.state.get("app") or entity.state.get("track")
    return str(app) if app else None


def eigenstaendig(entity: Any) -> bool:
    """Ist das ein eigenes Gerät mit eigener Fernbedienung? (rein, testbar)

    Punkt 643: Die PlayStation hat ein Steuerkreuz, ist aber kein
    zweiter Draht zum selben Bildschirm - sie ist ein Zuspieler mit
    eigener Fernbedienung. Zählte sie als Steuerkreuz-Zwilling, zerfiele
    im Wohnzimmer die Zusammenlegung von Cast und Android TV (zwei
    Steuerkreuze → «es wird nicht geraten»), und das Geisterbild des
    Zuspielers käme zurück. Also steht sie ausserhalb der Zwillingsregel:
    eigene Karte, eigene Fernbedienung, kein Einfluss auf die anderen.
    """
    return getattr(entity, "integration", None) == "playstation"


def tv_symbol(entity: Any) -> str:
    """Das Symbol der Karte (rein, testbar): Controller für die Konsole, sonst Fernseher."""
    return "gamecontroller" if eigenstaendig(entity) else "tv"


def tv_text(entity: Any, app: str | None) -> str:
    """Der Text der Karte (rein, testbar).

    Beim Fernseher steht die App allein («Netflix»), bei der Konsole das
    Spiel mit Vorsatz («Spielt: Gran Turismo 7») - der Spielname sagt
    ohne ihn nicht, was gerade geschieht.
    """
    if not app:
        return "eingeschaltet"
    return f"Spielt: {app}" if eigenstaendig(entity) else app


def _tv_name(label: Any) -> str:
    """Der Name ohne Füllwörter, zum Vergleichen (rein).

    «Fernseher Wohnzimmer» und «Fernseher im Wohnzimmer» meinen
    dasselbe Gerät - dieselbe Regel wie in der App
    (lib/geraeteart.ts, deviceKindLabel-Umfeld): Füllwörter zählen
    nicht.
    """
    kurz = " ".join(str(label or "").lower().split())
    return re.sub(r"\bim\b ?", "", kurz).strip()


def sind_zwillinge(a: Any, b: Any) -> bool:
    """Meinen zwei Einträge denselben Bildschirm? (rein, testbar)

    Zwei Wege dorthin, und einer genügt: derselbe Raum - oder derselbe
    Name bis auf Füllwörter. Der Namensweg ist kein Luxus: Der
    Cast-Eintrag eines Fernsehers hat oft gar keinen Raum zugeordnet,
    und genau daran scheiterte die Zusammenlegung zuerst - es lagen
    wieder zwei Karten übereinander, und der Tipp auf die des
    Zuspielers öffnete die falsche Fernbedienung.
    """
    raum_a = getattr(a, "room", None)
    if raum_a is not None and raum_a == getattr(b, "room", None):
        return True
    name_a = _tv_name(getattr(a, "label", None))
    return bool(name_a) and name_a == _tv_name(getattr(b, "label", None))


def geisterbild(entity: Any, entities: list[Any]) -> bool:
    """Behauptet nur der Zuspieler den Fernsehabend? (rein, testbar)

    Der gemeldete Fall: Alle Fernseher aus - und trotzdem liegt
    «Fernseher im Wohnzimmer, Zattoo» auf dem Sperrbildschirm. Der
    Cast-Eintrag hält seine letzte Sitzung fest (Zattoo pausiert im
    Hintergrund weiter), während der Android-TV-Zwilling verlässlich
    «aus» meldet: Seine Fernbedienungs-Verbindung steht auch im
    Standby, «aus» heisst dort wirklich dunkler Bildschirm.

    Also sticht der Zwilling: Meldet das einzige Steuerkreuz-Gerät
    unter den Zwillingen *erreichbar* «off», ist die Sitzung des
    Zuspielers ein Geisterbild und bekommt keine Karte. Nur dann -
    ist der Zwilling gerade nicht erreichbar (Kopplung weg, Kabel
    gezogen), weiss es niemand besser, und die Zuspieler-Karte bleibt:
    Genau so lief der Plex-Abend, an dem der Hub den Android TV nicht
    erreichte.
    """
    if "dpad_up" in (getattr(entity, "commands", None) or []):
        return False
    kreuze = [
        kandidat
        for kandidat in entities
        if kandidat is not entity
        and getattr(kandidat, "kind", None) == "media_player"
        and "dpad_up" in (getattr(kandidat, "commands", None) or [])
        and not eigenstaendig(kandidat)
        and sind_zwillinge(entity, kandidat)
    ]
    if len(kreuze) != 1:
        return False
    zwilling = kreuze[0]
    return (
        getattr(zwilling, "available", True) is True
        and str(zwilling.state.get("state") or "") == "off"
    )


def kino_knopf(szenen: list[Any]) -> dict[str, Any] | None:
    """Der Kino-Griff auf der Fernseher-Karte (rein, testbar).

    Der Fall: Der Film beginnt, das Licht ist noch hell - und die Szene
    «Kino» liegt vier Tipps tief in der App, während die Fernbedienung
    längst auf dem Sperrbildschirm liegt. Der Griff gehört daneben.

    Gefunden wird die Szene über ihren Namen: «Kino», Gross- und
    Kleinschreibung egal. Kein eigenes Einstellfeld - wer die Szene so
    nennt, hat sie für genau diesen Moment gebaut. Heisst keine so,
    gibt es keinen Knopf; heissen zwei so, auch nicht - lieber keiner
    als der falsche. Harmlos im Sinne der Sperrbildschirm-Regel
    (lib/mitteilungsknoepfe.ts): Die Szene ist ein selbst gewählter
    Lichtgriff, und der Hub prüft die Rechte ohnehin noch einmal.
    """
    treffer = [
        szene
        for szene in szenen or []
        if str(getattr(szene, "name", "") or "").strip().casefold() == "kino"
    ]
    if len(treffer) != 1:
        return None
    return {
        "symbol": "film.fill",
        "pfad": f"/api/scenes/{quote(str(treffer[0].id))}/activate",
        "body": "",
    }


def tv_auswahl(laufend: list[Any]) -> list[tuple[Any, str | None]]:
    """Je Bildschirm ein Gerät - Zwillinge zusammengelegt (rein, testbar).

    Derselbe Fernseher steht oft zweimal im Raum: als Zuspieler ohne
    Steuerkreuz (Cast, Plex) und als Android TV mit. Laufen beide, lagen
    zwei Karten für einen Bildschirm auf dem Sperrbildschirm -
    «Fernseher Wohnzimmer, eingeschaltet» über «Fernseher im Wohnzimmer,
    Plex». Genau so wurde es gemeldet.

    Dieselbe Regel wie auf der Raumkachel (app/src/lib/raumkarte.ts,
    fernbedienungFuer): Ein laufender Fernseher ohne Steuerkreuz gehört
    zum *einzigen* Steuerkreuz-Gerät unter seinen Zwillingen - bei
    zweien wird nicht geraten. Zwilling heisst: derselbe Raum oder
    derselbe Name bis auf Füllwörter (sind_zwillinge). Der Text des
    Zuspielers wandert mit: Er weiss, was läuft («Plex»), das
    Steuerkreuz-Gerät sagt oft nur «eingeschaltet».
    """
    gruppen: list[list[Any]] = []
    for entity in laufend:
        # Eine Konsole bildet ihre eigene Gruppe und nimmt niemanden auf
        # (eigenstaendig): Sie teilt sich den Bildschirm, nicht die Karte.
        ziel = (
            None
            if eigenstaendig(entity)
            else next(
                (
                    gruppe
                    for gruppe in gruppen
                    if not eigenstaendig(gruppe[0])
                    and any(sind_zwillinge(entity, mitglied) for mitglied in gruppe)
                ),
                None,
            )
        )
        if ziel is None:
            gruppen.append([entity])
        else:
            ziel.append(entity)

    auswahl: list[tuple[Any, str | None]] = []
    for gruppe in gruppen:
        kreuze = [
            entity
            for entity in gruppe
            if "dpad_up" in (getattr(entity, "commands", None) or [])
        ]
        if len(gruppe) == 1 or len(kreuze) != 1:
            auswahl.extend((entity, _tv_app(entity)) for entity in gruppe)
            continue
        gewinner = kreuze[0]
        app = _tv_app(gewinner)
        if not app:
            app = next(
                (
                    _tv_app(entity)
                    for entity in gruppe
                    if entity is not gewinner and _tv_app(entity)
                ),
                None,
            )
        auswahl.append((gewinner, app))
    return auswahl


def fernbedienung_ziel(entity: Any, entities: list[Any]) -> str:
    """Wessen Fernbedienung der Tipp auf die Karte öffnet (rein, testbar).

    Am liebsten die eigene. Hat das Gerät selbst kein Steuerkreuz - der
    Cast/Plex-Zuspieler eines Fernsehers, der daneben auch als Android
    TV im Raum steht -, gilt der Zwilling: derselbe Bildschirm, nur der
    andere Draht. Gemeldet wurde genau das: Der Tipp auf die Live-Karte
    öffnete eine andere Fernbedienung als die App - die App wählt über
    die Raumkachel längst den Zwilling (lib/raumkarte.ts,
    fernbedienungFuer), die Karte zeigte stur auf sich selbst.

    Der Zwilling zählt hier auch, wenn er gerade «aus» ist oder nicht
    antwortet: Die Karte kommt vom Zuspieler, wenn der Hub den
    Fernseher selbst nicht erreicht - und gerade dann soll der Tipp
    trotzdem bei der richtigen Fernbedienung landen. Zwilling heisst
    wie beim Zusammenlegen: derselbe Raum oder derselbe Name bis auf
    Füllwörter (sind_zwillinge). Bei zwei Steuerkreuzen wird nicht
    geraten - dann bleibt es bei der eigenen.
    """
    if "dpad_up" in (getattr(entity, "commands", None) or []):
        return str(entity.id)
    kreuze = [
        kandidat
        for kandidat in entities
        if kandidat is not entity
        and getattr(kandidat, "kind", None) == "media_player"
        and "dpad_up" in (getattr(kandidat, "commands", None) or [])
        and not eigenstaendig(kandidat)
        and sind_zwillinge(entity, kandidat)
    ]
    if len(kreuze) != 1:
        return str(entity.id)
    return str(kreuze[0].id)


def karten_tv(
    entities: list[Any],
    ohne: list[str] | None = None,
    szenen: list[Any] | None = None,
) -> list[dict[str, Any]]:
    """Der laufende Fernseher - ein Tipp öffnet seine Fernbedienung.

    Der Fall dahinter: Man sitzt vor dem Fernseher, das Telefon liegt
    daneben - und die Fernbedienung ist vier Tipps entfernt (App öffnen,
    Raum suchen, Kachel, Knopf). Solange er läuft, liegt sie jetzt einen
    Tipp weit auf dem Sperrbildschirm.

    Fernseher heisst: Medienspieler mit Bildschirm (``has_screen`` -
    dasselbe Merkmal, an dem auch die App Fernseher von Musikboxen
    trennt). Die Adresse führt zur Fernbedienung, nicht in den Raum:
    Wer auf die Karte tippt, will umschalten, nicht nachsehen - und
    zwar zur *richtigen* Fernbedienung, notfalls der des
    Steuerkreuz-Zwillings (fernbedienung_ziel). Je Bildschirm eine
    Karte, auch wenn er zweimal im Hub steht (tv_auswahl).

    ``ohne`` sind die Leute, die gerade nachweislich nicht zuhause sind
    (nicht_zuhause) - für sie liegt keine Karte: Eine Fernbedienung im
    Zug ist nur eine Karte im Weg.

    ``szenen`` sind die Szenen des Hauses: Gibt es darunter genau eine
    namens «Kino», trägt die Karte deren Griff (kino_knopf).
    """
    laufend = [
        entity
        for entity in entities
        if entity.kind == "media_player"
        and entity.state.get("has_screen")
        and str(entity.state.get("state") or "") in TV_AN
        # Erreichbar muss er auch sein: Ein Fernseher, der mit dem
        # Ausschalten aus dem Netz fällt, behält seinen letzten Zustand
        # (erreichbar) - genau daran blieben die Karten hängen.
        and erreichbar(entity)
        # Kein Geisterbild: Hält nur der Zuspieler die Sitzung fest,
        # während der Steuerkreuz-Zwilling erreichbar «aus» meldet, ist
        # der Bildschirm dunkel - und eine Karte dafür Dauermöblierung.
        and not geisterbild(entity, entities)
    ]
    knopf = kino_knopf(szenen or [])
    karten = []
    for entity, app in tv_auswahl(laufend):
        karten.append(
            {
                "art": f"tv:{entity.id}",
                "user": None,
                **({"ohne": list(ohne)} if ohne else {}),
                "state": {
                    "titel": entity.label,
                    # Die laufende App als Text - «Netflix» sagt mehr als
                    # «an»; bei der Konsole «Spielt: …» (Punkt 643).
                    "text": tv_text(entity, app),
                    "symbol": tv_symbol(entity),
                    "url": (
                        "homepilot://fernbedienung/"
                        f"{quote(fernbedienung_ziel(entity, entities))}"
                    ),
                    **({"knoepfe": [knopf]} if knopf else {}),
                },
            }
        )
    return karten


def nicht_zuhause(benutzer: list[str], zustaende: dict[str, str]) -> list[str]:
    """Wer ist nachweislich weg? (rein, testbar)

    «Weg» ist nur, wer ausdrücklich anderswo steht - ``away`` oder ein
    benannter Ort («schule»). Unbekannt zählt als zuhause: Wessen
    Telefon gerade nichts meldet (oder wer gar keine Ortung hat), soll
    die Fernseher-Karte trotzdem bekommen - dieselbe vorsichtige
    Richtung wie bei «jemand ist zuhause» (presence.anyone_home_state),
    nur dass hier im Zweifel eine Karte zu viel liegt statt das Haus
    herunterzufahren.
    """
    weg = []
    for name in benutzer:
        zustand = str(zustaende.get(name) or presence.UNKNOWN).strip().lower()
        if zustand not in (presence.HOME, "", presence.UNKNOWN):
            weg.append(name)
    return weg


def karten_erinnerungen(reminders: Any, jetzt_ms: float) -> list[dict[str, Any]]:
    """Fällige Erinnerungen - je Person, bis sie bestätigt hat.

    Dieselben Regeln wie das Vollbild in der App (lib/erinnerungen.ts):
    fällig, fürs Anzeigen bestimmt, nicht erledigt - und wer für sich
    quittiert hat, bekommt keine Karte mehr, die anderen schon. Darum
    sind das die einzigen Karten mit user=je Person statt «alle»: Die
    Empfänger stehen im Eintrag selbst (Abgleich in abgleich()).
    """
    karten = []
    for row in reminders or []:
        if not isinstance(row, dict) or not row.get("id"):
            continue
        if row.get("done") or row.get("anzeigen") is False:
            continue
        try:
            at = float(row.get("at") or 0)
        except (TypeError, ValueError):
            continue
        if not (0 < at <= jetzt_ms):
            continue
        quittiert = row.get("quittiert")
        karten.append(
            {
                "art": f"erinnerung:{row['id']}",
                "user": None,
                # Wer schon für sich bestätigt hat, fällt beim Abgleich
                # heraus - die Karte selbst ist für alle dieselbe.
                "ohne": [str(name) for name in quittiert]
                if isinstance(quittiert, list)
                else [],
                "state": {
                    "titel": "Erinnerung",
                    "text": str(row.get("text") or ""),
                    "symbol": "alarm",
                    "farbe": "orange",
                    # Punkt 606: Ein Tipp öffnet das Vollbild, das die
                    # App für Fälliges ohnehin zeigt - vorher führte er
                    # bloss auf die Startseite. Die Knöpfe sind die aus
                    # der Push-Mitteilung: «Erledigt» (nur bei mir) und
                    # «Später»; beide harmlos, beide über POST-Routen,
                    # weil der Karten-Knopf nur das kann.
                    "url": f"homepilot://erinnerung/{quote(str(row['id']), safe='')}",
                    "knoepfe": erinnerung_knoepfe(str(row["id"])),
                },
            }
        )
    return karten


def erinnerung_knoepfe(reminder_id: str) -> list[dict[str, Any]]:
    """«Erledigt» und «Später» als Griffe der Erinnerungs-Karte (rein, testbar)."""
    pfad = f"/api/family/reminders/{quote(str(reminder_id), safe='')}"
    return [
        {"symbol": "checkmark", "pfad": f"{pfad}/quittieren", "body": ""},
        {"symbol": "clock.arrow.circlepath", "pfad": f"{pfad}/spaeter", "body": ""},
    ]


def karten_alarm(entities: list[Any], jetzt_s: float) -> list[dict[str, Any]]:
    """Die Alarmanlage: Countdown beim Scharfschalten, Rot beim Alarm.

    Kein Dauerzustand: «scharf» bekommt bewusst keine Karte - eine
    Live-Aktivität endet nach spätestens zwölf Stunden, und eine Nacht
    ist länger. Dafür gibt es das Widget.

    Die Brandmeldeanlage ist auch eine Entität der Art «alarm», gehört
    aber nicht hierher (Punkt 604 der Werkbank): Bei Rauch lag sonst
    eine Karte «Alarmanlage · Alarm ausgelöst!», die zur Einbruchanlage
    führte. Sie bekommt ihre eigene Karte (karten_brand) - dieselbe
    Trennung, die die App längst macht (integration === 'brand').
    """
    karten = []
    for entity in entities:
        if entity.kind != "alarm" or ist_brandanlage(entity):
            continue
        zustand = str(entity.state.get("state") or "")
        if zustand == "scharfschaltend":
            rest = entity.state.get("seconds_left")
            karten.append(
                {
                    "art": f"alarm:{entity.id}",
                    "user": None,
                    "state": {
                        "titel": "Alarmanlage",
                        "text": "wird scharf",
                        "symbol": "shield",
                        "endet": (jetzt_s + float(rest)) if rest else None,
                        "url": "homepilot://alarm",
                    },
                }
            )
        elif zustand == "ausgeloest":
            karten.append(
                {
                    "art": f"alarm:{entity.id}",
                    "user": None,
                    "state": {
                        "titel": "Alarmanlage",
                        "text": "Alarm ausgelöst!",
                        "symbol": "bell.badge",
                        "farbe": "rot",
                        "url": "homepilot://alarm",
                    },
                }
            )
    return karten


def ist_brandanlage(entity: Any) -> bool:
    """Ist diese Alarm-Entität die Brandmeldeanlage? (rein, testbar)

    Am Namen der Integration erkannt, wie in der App - die Anlage heisst
    im Hub immer «brand» (integrations/brand.py), gleich, wie sie in der
    config.yaml beschriftet ist.
    """
    return getattr(entity, "kind", None) == "alarm" and str(
        getattr(entity, "integration", "") or ""
    ) == "brand"


def brand_titel(melder: list[Any]) -> str:
    """«Rauch», «Gas» oder beides - nach dem, was anschlägt (rein, testbar).

    Nicht «Brandmeldeanlage»: Wer nachts aufs Telefon schaut, will
    wissen, *was* los ist, nicht, welche Anlage es meldet. Ohne
    erkennbare Melder (die Liste ist leer, weil die Kennungen nicht mehr
    zu finden sind) bleibt «Rauch» - das ist der häufige Fall, und ein
    falsches Wort ist hier besser als gar keines.
    """
    klassen = {
        str((getattr(entity, "state", None) or {}).get("device_class") or "")
        for entity in melder
    }
    if "gas" in klassen and "smoke" not in klassen and not any(
        getattr(entity, "kind", "") == "camera" for entity in melder
    ):
        return "Gas"
    if "gas" in klassen:
        return "Rauch und Gas"
    return "Rauch"


def brand_text(melder: list[Any], quittiert_von: str = "") -> str:
    """Wo es anschlägt, Raum vor Gerätename (rein, testbar).

    «Flur · Küche» statt «Rauchmelder Flur, Rauchmelder Küche»: Auf der
    Karte ist Platz für eine Zeile, und der Raum ist das, wohin man
    läuft. Ohne Raum bleibt der Gerätename - besser als eine leere
    Zeile. Hat jemand quittiert, steht das dahinter: Dann weiss man,
    dass sich schon jemand kümmert.
    """
    orte: list[str] = []
    for entity in melder:
        ort = str(getattr(entity, "room", None) or "") or str(
            getattr(entity, "label", None) or ""
        )
        if ort and ort not in orte:
            orte.append(ort)
    text = " · ".join(orte) if orte else "Melder ausgelöst"
    if quittiert_von:
        text = f"{text} · quittiert von {quittiert_von}"
    return text


def karten_brand(entities: list[Any]) -> list[dict[str, Any]]:
    """Die Brandmeldeanlage: eine rote Karte, solange ein Melder anschlägt.

    Punkt 604 der Werkbank. Anders als die Einbruchanlage kennt sie
    keinen Countdown und keine Betriebsart - es gibt nur «es brennt»
    und «es brennt nicht». Die Karte liegt, solange die Anlage
    «ausgeloest» oder «quittiert» meldet: Quittieren heisst «ich weiss
    Bescheid», nicht «der Rauch ist weg» - und wer das Telefon vom
    Nachttisch nimmt, soll sehen, dass ein anderer schon dran ist.

    Ein Tipp führt in den Brand-Bereich der App (homepilot://brand); der
    Knopf «Stumm» ruft /api/brand/stumm - harmlos im Sinne der
    Sperrbildschirm-Regel (lib/mitteilungsknoepfe.ts): Er nimmt nur den
    Sirenen den Ton, die Melder selbst bleiben scharf. Quittieren steht
    bewusst nicht auf der Karte - das soll jemand tun, der die Lage
    gesehen hat, nicht jemand, der im Halbschlaf auf einen Knopf
    tippt.
    """
    karten = []
    for entity in entities:
        if not ist_brandanlage(entity):
            continue
        zustand = str(entity.state.get("state") or "")
        if zustand not in (brandmelder.AUSGELOEST, brandmelder.QUITTIERT):
            continue
        kennungen = {str(k) for k in (entity.state.get("alarm") or [])}
        melder = [kandidat for kandidat in entities if str(kandidat.id) in kennungen]
        quittiert_von = (
            str(entity.state.get("acknowledged_by") or "")
            if zustand == brandmelder.QUITTIERT
            else ""
        )
        karten.append(
            {
                "art": f"brand:{entity.id}",
                "user": None,
                "state": {
                    "titel": brand_titel(melder),
                    "text": brand_text(melder, quittiert_von),
                    "symbol": "flame.fill",
                    "farbe": "rot",
                    "url": "homepilot://brand",
                    "knoepfe": [
                        {"symbol": "speaker.slash.fill", "pfad": "/api/brand/stumm", "body": ""}
                    ],
                },
            }
        )
    return karten


# ── Der Abgleich (rein, testbar) ──────────────────────────────────────────


def _stand(state: dict[str, Any]) -> str:
    return json.dumps(state, sort_keys=True, ensure_ascii=False)


def liegt_noch(alt: dict[str, Any], jetzt_s: float) -> bool:
    """Liegt diese Karte plausibel noch auf dem Sperrbildschirm? (rein, testbar)

    Der Fall, der das gekostet hat: «Es kommt jetzt keine Live-Aktivität
    mehr, wenn der Fernseher eingeschaltet wird.» Eine Zeile in
    ``live_cards`` heisst für den Abgleich «läuft schon» - und dann wird
    nicht gestartet, sondern höchstens aktualisiert. Stimmt die Zeile
    nicht mehr, kommt nie wieder eine Karte:

    - Eine Karte mit offenem Ende (``ende_offen``) konnte der Hub nicht
      beenden. Ob sie noch liegt, weiss er also gerade nicht - und ein
      «vielleicht» darf keinen Start verhindern. Lieber eine Karte zu
      viel: Doppelte derselben Art räumt die App beim nächsten Öffnen
      selbst ab (LiveAktivitaetModule.beobachten).
    - Eine Karte, die älter ist als NACHHALL_SEKUNDEN, gibt es sicher
      nicht mehr: iOS beendet eine Live-Aktivität von selbst und nimmt
      sie danach vom Sperrbildschirm. Die Zeile wäre sonst eine
      Sperre, die einen halben Tag lang jede neue Karte verhindert -
      und genau das ist passiert, weil auch das Wegwischen von Hand
      hier nie ankommt.
    """
    if alt.get("ende_offen"):
        # Ausser sie ist eben erst liegen geblieben: Dann liegt sie
        # sicher noch, und eine zweite daneben wäre die doppelte Karte
        # aus dem Haus (WIEDERKEHR_SEKUNDEN).
        seit = alt.get("ende_seit")
        try:
            return seit is not None and jetzt_s - float(seit) < WIEDERKEHR_SEKUNDEN
        except (TypeError, ValueError):
            return False
    begonnen = alt.get("gestartet")
    if begonnen is None:
        # Zeilen aus einer Fassung ohne Startzeitpunkt: Der letzte
        # Anfassen-Zeitpunkt ist die einzige Zahl, die es gibt.
        begonnen = alt.get("aktualisiert")
    try:
        return jetzt_s - float(begonnen) < NACHHALL_SEKUNDEN
    except (TypeError, ValueError):
        return False


def abgleich(
    rows: Any,
    gewuenscht: list[dict[str, Any]],
    benutzer: list[str],
    jetzt_s: float,
    update_abstand: float = UPDATE_ABSTAND,
    abbestellt: dict[str, set[str]] | None = None,
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    """Laufende Karten mit den gewünschten abgleichen (rein, testbar).

    Zurück kommen die neue Liste und drei Arbeitsaufträge:
    starten [{user, art, state}], aktualisieren [{tokens, state}],
    beenden [{tokens, state, sichtbar}].

    Updates frühestens alle `update_abstand` Sekunden je Karte - ein
    verworfenes Update geht nicht verloren, es kommt in einer späteren
    Runde, weil der gespeicherte Stand erst beim Senden nachzieht. Eine
    Karte darf einen eigenen Abstand mitbringen (``abstand``): Der Grill
    misst alle dreissig Sekunden, und seine Karte soll das auch zeigen
    (GRILL_UPDATE_ABSTAND).

    Eine Karte, deren Ende mangels Token nicht rausgeht, bleibt als
    ``ende_offen`` in der Liste stehen (bis NACHHALL_SEKUNDEN). Sie
    wurde früher trotzdem gestrichen - danach wusste der Hub nichts
    mehr von ihr, und das Telefon behielt sie. Als *laufend* zählt sie
    dabei nicht mehr: Wird ihre Art wieder gewollt, wird neu gestartet
    (liegt_noch).
    """
    soll: dict[tuple[str, str], dict[str, Any]] = {}
    for karte in gewuenscht:
        empfaenger = [karte["user"]] if karte.get("user") else benutzer
        ohne = set(karte.get("ohne") or [])
        # «grill:pitboss.grill» gehört zur Kartenart «grill» - genau die
        # steht in der Abbestell-Liste der Person.
        gattung = str(karte["art"]).split(":", 1)[0]
        for name in empfaenger:
            if name in ohne:
                continue
            if gattung in (abbestellt or {}).get(name, set()):
                continue
            soll[(name, karte["art"])] = karte

    alte = {
        (str(row.get("user")), str(row.get("art"))): row
        for row in (rows or [])
        if isinstance(row, dict)
    }

    neue: list[dict[str, Any]] = []
    starten: list[dict[str, Any]] = []
    aktualisieren: list[dict[str, Any]] = []
    beenden: list[dict[str, Any]] = []

    for schluessel, karte in soll.items():
        user, art = schluessel
        stand = _stand(karte["state"])
        alt = alte.pop(schluessel, None)
        if alt is not None and not liegt_noch(alt, jetzt_s):
            # Die Zeile behauptet eine Karte, die es so nicht mehr gibt
            # (liegt_noch erklärt, woran das liegt). Von vorn - sonst
            # bliebe es beim Aktualisieren einer Karte, die niemand
            # sieht.
            alt = None
        # Das Schluss-Bild wandert in die Zeile (Punkt 605): Beim
        # Beenden ist die Karte gerade *nicht* mehr unter den
        # gewünschten - ein Timer, der klingelt, steht nicht mehr in der
        # Liste, eine fertige Waschmaschine läuft nicht mehr. Der Blick
        # in `gewuenscht` unten fand das Ende also nie, und «Fertig -
        # ausräumen» stand seit seiner Einführung auf keinem
        # Sperrbildschirm; die Karte verschwand sofort.
        ende = karte.get("ende")
        if alt is not None and alt.get("ende_offen"):
            # Eben noch zum Beenden vorgemerkt, jetzt wieder gewollt -
            # und sie liegt noch (liegt_noch): Dieselbe Karte gilt
            # weiter, die Vormerkung fällt weg.
            alt = {k: v for k, v in alt.items() if k not in ("ende_offen", "ende_seit")}
        if alt is None:
            starten.append({"user": user, "art": art, "state": karte["state"]})
            neue.append(
                {
                    "user": user,
                    "art": art,
                    "stand": stand,
                    "activity_tokens": [],
                    "gestartet": jetzt_s,
                    "aktualisiert": jetzt_s,
                    **({"ende": ende} if ende else {}),
                }
            )
            continue
        tokens = alt.get("activity_tokens") or []
        abstand = float(karte.get("abstand") or update_abstand)
        if (
            stand != alt.get("stand")
            and tokens
            and jetzt_s - float(alt.get("aktualisiert") or 0) >= abstand
        ):
            aktualisieren.append({"tokens": tokens, "state": karte["state"]})
            neue.append(
                {
                    **alt,
                    "stand": stand,
                    "aktualisiert": jetzt_s,
                    **({"ende": ende} if ende else {}),
                }
            )
        else:
            neue.append(alt)

    for alt in alte.values():
        karte = None
        # Das Ende der Karte kennt nur der Treiber - er hat es beim
        # Start in die Zeile gelegt (oben). Der Blick in `gewuenscht`
        # bleibt als Netz für Zeilen aus einer Fassung ohne das Feld und
        # für den Fall, dass die Karte nur für diese Person wegfällt.
        for kandidat in gewuenscht:
            if kandidat["art"] == alt.get("art"):
                karte = kandidat
                break
        ende = alt.get("ende") or (karte or {}).get("ende") or {}
        tokens = alt.get("activity_tokens") or []
        beenden.append(
            {
                # Art und Person nur fürs Protokoll: Ohne sie hiess die
                # Zeile im Log «Ende ohne Token - vorgemerkt», und beim
                # dritten «die Fernseher-Karte liegt immer noch da» war
                # daraus nicht zu lesen, um welche Karte es ging.
                "art": alt.get("art"),
                "user": alt.get("user"),
                # Stand die Zeile schon in der vorigen Runde als
                # vorgemerkt da? Dann ist das hier keine Neuigkeit mehr,
                # und der Takt schweigt darüber (siehe `_runde`).
                "schon_vorgemerkt": bool(alt.get("ende_offen")),
                "tokens": tokens,
                "state": ende.get("state"),
                "sichtbar": float(ende.get("sichtbar") or 0),
            }
        )
        # Die Zeile bleibt stehen, bis das Ende wirklich draussen war.
        # Ausgetragen wird sie erst vom Takt, und nur für die Karten,
        # deren Ende Apple angenommen hat (`_runde`, beendet).
        #
        # Zwei Fälle, in denen das Ende nicht rausgeht, und beide kamen
        # aus dem Haus:
        #
        # - **Kein Token.** Die Karte startete per Push, während das
        #   Telefon gesperrt war; ihr Token meldet die App erst beim
        #   nächsten Öffnen. Meldet sie es nach
        #   (/api/liveactivity/activity), landet es an genau dieser
        #   Zeile, und der nächste Takt beendet die Karte wirklich.
        # - **Der Versand scheiterte.** Apple nicht erreichbar, ein
        #   Zeitüberlauf, ein abgelehnter Schlüssel - `senden` gibt dann
        #   False zurück. Das wurde hier lange verworfen: Die Zeile fiel
        #   weg, der Hub wusste nichts mehr von der Karte, und sie lag
        #   bis zum Ende des Tages auf dem Sperrbildschirm. Kein
        #   späterer Takt konnte sie noch abräumen - er kannte sie nicht
        #   mehr. Genau so wurde es dreimal gemeldet («der Fernseher ist
        #   aus, die Karte ist immer noch da»), und genau danach sah es
        #   im tvcheck aus wie «eine Leiche aus einer früheren Fassung».
        #
        # Das ist dieselbe Lehre wie beim Starten ein paar Zeilen
        # weiter unten, bloss in die andere Richtung: Eine Zeile
        # entsteht mit der Karte und verschwindet mit ihrem Ende - nicht
        # mit dem Auftrag dazu.
        #
        # Der Umweg über VERWAIST_KEY greift nur, wenn der Hub die Art
        # gar nicht mehr kennt - er ist das Netz darunter, nicht der Weg.
        if jetzt_s - float(alt.get("aktualisiert") or 0) < NACHHALL_SEKUNDEN:
            # Seit wann sie liegen geblieben ist - einmal gesetzt,
            # nicht in jeder Runde neu (WIEDERKEHR_SEKUNDEN zählt ab da).
            neue.append({**alt, "ende_offen": True, "ende_seit": alt.get("ende_seit") or jetzt_s})
    return neue, starten, aktualisieren, beenden


# ── Push-Inhalte (rein, testbar) ──────────────────────────────────────────


def start_payload(art: str, state: dict[str, Any], jetzt_s: float) -> dict[str, Any]:
    return {
        "aps": {
            "timestamp": int(jetzt_s),
            "event": "start",
            "content-state": state,
            "attributes-type": ATTRIBUTES_TYPE,
            "attributes": {"art": art},
            # Pflicht beim Start-Ereignis - ohne alert nimmt Apple den
            # Push an, aber iOS stellt still keine Karte auf (der Fall
            # steht ausführlich in liveaktivitaet.start_payload).
            "alert": {
                "title": str(state.get("titel") or "HomePilot"),
                "body": str(state.get("text") or ""),
            },
            "stale-date": int(
                (state.get("endet") or jetzt_s + 8 * 3600) + 300
            ),
            "relevance-score": 100 if state.get("farbe") == "rot" else 75,
        }
    }


def update_payload(state: dict[str, Any], jetzt_s: float) -> dict[str, Any]:
    return {
        "aps": {
            "timestamp": int(jetzt_s),
            "event": "update",
            "content-state": state,
            "stale-date": int((state.get("endet") or jetzt_s + 8 * 3600) + 300),
        }
    }


def ende_payload(
    state: dict[str, Any] | None, sichtbar: float, jetzt_s: float
) -> dict[str, Any]:
    aps: dict[str, Any] = {
        "timestamp": int(jetzt_s),
        "event": "end",
        # Ohne eigenes Schluss-Bild verschwindet die Karte sofort.
        "dismissal-date": int(jetzt_s + max(0.0, sichtbar)),
    }
    if state:
        aps["content-state"] = state
    return {"aps": aps}


# ── Der Takt ───────────────────────────────────────────────────────────────


async def karten_loop(hub: Any) -> None:
    config = liveaktivitaet.parse_apns(getattr(hub.config, "apns", None))
    if config is None:
        # Dieselbe Entscheidung wie bei der Haustür-Karte: Ohne
        # apns-Block ist das nicht eingerichtet, kein Fehler.
        return
    versand = liveaktivitaet.ApnsVersand(config)
    while True:
        await asyncio.sleep(TAKT_SEKUNDEN)
        try:
            await _runde(hub, versand)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Live-Karten: Runde fehlgeschlagen")


def _zonen_zustaende(hub: Any, benutzer: list[str]) -> dict[str, str]:
    """Je Benutzer der Stand seiner Geofence-Zone («home», «away», Ort).

    Derselbe Weg wie bei der Haustür-Karte (liveaktivitaet._weg_stand):
    Zone über den Namen finden, Zustand am Zonen-Entity ablesen. Wer
    keine Zone hat, fehlt im Ergebnis - und zählt damit als zuhause
    (nicht_zuhause erklärt, warum das die richtige Richtung ist).
    """
    geofence = hub.integrations.get("geofence") if hub.integrations else None
    zones = getattr(geofence, "_zones", None) or {}
    namen = {
        zone_id: getattr(hub.registry.get(entity_id), "label", zone_id)
        for zone_id, entity_id in zones.items()
    }
    zustaende: dict[str, str] = {}
    for name in benutzer:
        zone_id = presence.zone_fuer(name, namen)
        if zone_id is None:
            continue
        entity = hub.registry.get(zones[zone_id])
        zustand_roh = (entity.state if entity else {}) or {}
        zustaende[name] = str(zustand_roh.get("state") or presence.UNKNOWN)
    return zustaende


def _gewuenscht(hub: Any, jetzt_s: float, benutzer: list[str]) -> list[dict[str, Any]]:
    entities = hub.registry.all()
    return [
        *karten_timer(hub.timers.list()),
        *karten_geraete(entities, hub.data.get("appliance_cycles"), jetzt_s),
        # Mit den Fühlerzielen aus der Ablage - der Ring auf der Karte
        # wächst darauf zu (Punkt 570).
        *karten_grill(entities, hub.data.get(grillmeldung.GRILLZIELE_KEY)),
        *karten_sauger(entities),
        # Die Fernbedienung nur für die, die zuhause sind - unterwegs
        # ist sie bloss eine Karte im Weg. Die Szenen für den Kino-Griff.
        *karten_tv(
            entities,
            nicht_zuhause(benutzer, _zonen_zustaende(hub, benutzer)),
            szenen=getattr(hub.scenes, "scenes", None) or [],
        ),
        *karten_erinnerungen(hub.data.get("family_reminders"), jetzt_s * 1000),
        *karten_alarm(entities, jetzt_s),
        *karten_brand(entities),
    ]


async def _runde(hub: Any, versand: liveaktivitaet.ApnsVersand) -> None:
    jetzt = time.time()
    # Zuerst die liegen gebliebenen Karten abräumen: Ihr Ende wurde
    # übersprungen, weil das Token damals fehlte - jetzt ist es da
    # (VERWAIST_KEY, gefüllt von /api/liveactivity/activity). Vor dem
    # frühen Ausstieg unten: Auch wer sich gerade abgemeldet hat, soll
    # keine tote Karte behalten.
    verwaiste = hub.data.get(VERWAIST_KEY)
    if verwaiste:
        for eintrag in verwaiste:
            if not isinstance(eintrag, dict) or not eintrag.get("token"):
                continue
            await versand.senden(str(eintrag["token"]), ende_payload(None, 0.0, jetzt))
            log.info(
                "Live-Karte: liegen gebliebene Karte von %s beendet",
                eintrag.get("user"),
            )
        hub.data.set(VERWAIST_KEY, [])
    start_rows = hub.data.get(START_KEY)
    prefs_rows = hub.data.get("user_prefs")
    gesperrt = liveaktivitaet.abgeschaltet(prefs_rows)
    benutzer = sorted(
        {
            str(row.get("user") or "")
            for row in start_rows
            if isinstance(row, dict) and str(row.get("user") or "") not in gesperrt
        }
    )
    # Ohne angemeldetes Telefon nichts *starten* - aber sehr wohl noch
    # beenden. Vorher stieg die Runde hier ganz aus, und damit blieb
    # jede laufende Karte für immer stehen: Wer die Live-Aktivitäten
    # abschaltet oder sein Telefon neu anmeldet, behielt die alte Karte
    # auf dem Sperrbildschirm, obwohl der Hub sie längst nicht mehr
    # wollte. Ein leeres Soll heisst nicht «nichts tun», es heisst
    # «nichts soll laufen» - derselbe Gedanke wie beim Abräumen der
    # liegen gebliebenen Karten oben.
    neue, starten, aktualisieren, beenden = abgleich(
        hub.data.get(KARTEN_KEY),
        _gewuenscht(hub, jetzt, benutzer) if benutzer else [],
        benutzer,
        jetzt,
        abbestellt=liveaktivitaet.abbestellte(prefs_rows),
    )
    # Starts, von denen kein einziger ankam - ihre Zeile darf nicht
    # stehen bleiben (siehe unten).
    gescheitert: set[tuple[str, str]] = set()
    for auftrag in starten:
        tokens = [
            str(row.get("token"))
            for row in start_rows
            if isinstance(row, dict) and row.get("user") == auftrag["user"]
        ]
        angekommen = 0
        for token in tokens:
            if await versand.senden(
                token, start_payload(auftrag["art"], auftrag["state"], jetzt)
            ):
                angekommen += 1
        if angekommen:
            log.info(
                "Live-Karte %s für %s gestartet (%d von %d Telefonen)",
                auftrag["art"],
                auftrag["user"],
                angekommen,
                len(tokens),
            )
        else:
            gescheitert.add((auftrag["user"], auftrag["art"]))
            log.warning(
                "Live-Karte %s für %s: kein Start angekommen (%d Telefone)",
                auftrag["art"],
                auftrag["user"],
                len(tokens),
            )
    for auftrag in aktualisieren:
        for token in auftrag["tokens"]:
            await versand.senden(str(token), update_payload(auftrag["state"], jetzt))
    # Enden, die wirklich draussen waren - nur deren Zeile darf weg.
    # Alles andere bleibt vorgemerkt und wird im nächsten Takt erneut
    # versucht (siehe abgleich, ende_offen).
    beendet: set[tuple[str, str]] = set()
    for auftrag in beenden:
        schluessel = (str(auftrag.get("user")), str(auftrag.get("art")))
        if not auftrag["tokens"]:
            # Kein Token, kein Ende - die Karte bleibt vorgemerkt
            # (abgleich, ende_offen), bis die App ihres nachmeldet.
            # Sie kommt, sobald die App einmal läuft: Beim Start per
            # Push weckt iOS sie kurz auf, damit sie das Token abholt
            # (app/modules/live-aktivitaet, LiveAktivitaetModule).
            #
            # **Einmal je Karte, nicht in jeder Runde.** Der Takt läuft
            # alle zwanzig Sekunden, eine Zeile bleibt bis zu zwölf
            # Stunden vorgemerkt - das sind über zweitausend gleiche
            # Zeilen je Karte. Im Haus hing ein Wandtablet, das zu
            # keiner Karte je ein Token meldete: drei Karten, alle
            # zwanzig Sekunden drei Zeilen, Tag und Nacht. Docker hält
            # 3 × 10 MB (docker-compose.yml); nach ein paar Tagen stand
            # nichts anderes mehr im Protokoll. Als es darauf ankam -
            # «warum verschwindet die Karte nicht?» -, war die Antwort
            # darin längst überschrieben, und zwar von der Meldung über
            # genau dieses Problem.
            #
            # Wie es gerade steht, sagt der tvcheck; ein Protokoll ist
            # für Ereignisse da, nicht für Zustände.
            if not auftrag.get("schon_vorgemerkt"):
                log.info(
                    "Live-Karte %s für %s: Ende ohne Token - vorgemerkt, "
                    "bis die App eines nachmeldet",
                    auftrag.get("art"),
                    auftrag.get("user"),
                )
            continue
        offen = 0
        for token in auftrag["tokens"]:
            if await versand.senden(
                str(token), ende_payload(auftrag["state"], auftrag["sichtbar"], jetzt)
            ):
                continue
            # Ein Token, das Apple endgültig ablehnt, hält keine Karte
            # mehr fest - die Aktivität dahinter ist längst vorbei.
            # Erneut zu senden hiesse, zwölf Stunden lang alle zwanzig
            # Sekunden gegen eine Wand zu klopfen.
            if str(token) not in versand.tote:
                offen += 1
        if offen:
            # Auch hier nur beim ersten Mal - aus demselben Grund wie
            # oben. Klappt es später, verschwindet die Zeile; scheitert
            # es erneut, steht es wieder da.
            if not auftrag.get("schon_vorgemerkt"):
                log.warning(
                    "Live-Karte %s für %s: Ende kam nicht an (%d Token) - "
                    "bleibt vorgemerkt, nächster Takt erneut",
                    auftrag.get("art"),
                    auftrag.get("user"),
                    offen,
                )
            continue
        beendet.add(schluessel)
    # Eine Zeile entsteht mit dem Auftrag, nicht mit der Karte - und das
    # war falsch: Lehnt Apple den Start ab (totes push-to-start-Token,
    # abgelaufener Schlüssel), liegt keine Karte, aber die Zeile sagt
    # «läuft schon». Danach wird nur noch aktualisiert, nie gestartet,
    # und es kommt nie wieder eine Karte. Also raus damit, dann
    # versucht es der nächste Takt erneut.
    if gescheitert:
        neue = [
            row
            for row in neue
            if (str(row.get("user")), str(row.get("art"))) not in gescheitert
        ]
    # Und die Gegenrichtung: Was beendet ist, darf die Liste verlassen.
    # Ohne das stünde jede beendete Karte zwölf Stunden lang als
    # «ende_offen» darin und liesse den Takt alle zwanzig Sekunden ein
    # Ende an eine Karte schicken, die es nicht mehr gibt.
    if beendet:
        neue = [
            row
            for row in neue
            if not (
                row.get("ende_offen")
                and (str(row.get("user")), str(row.get("art"))) in beendet
            )
        ]
    # Telefone, deren Token Apple endgültig abgelehnt hat, austragen -
    # dieselbe Regel wie bei der Haustür-Karte (liveaktivitaet.tuer_loop).
    # Ohne das schickt der Hub jeden Takt an ein Gerät, das es so nicht
    # mehr gibt, und jeder Start scheitert für immer.
    if versand.tote:
        uebrig = [
            row
            for row in start_rows
            if isinstance(row, dict) and row.get("token") not in versand.tote
        ]
        if len(uebrig) < len(start_rows):
            log.info(
                "Live-Karten: %d Telefon(e) ausgetragen - Apple kennt das "
                "Token nicht mehr",
                len(start_rows) - len(uebrig),
            )
            hub.data.set(START_KEY, uebrig)
        versand.tote.clear()

    # Nur schreiben, wenn sich wirklich etwas geändert hat: Eine
    # vorgemerkte Karte (ende_offen) steht in jeder Runde erneut unter
    # «beenden», und «gab es Aufträge?» hätte damit alle 20 Sekunden
    # eine Speicherung ausgelöst, ohne dass sich eine Zeile ändert.
    if neue != hub.data.get(KARTEN_KEY):
        hub.data.set(KARTEN_KEY, neue)
