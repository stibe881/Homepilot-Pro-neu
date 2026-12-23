"""Szenen mit Ausgang: bis zum zweiten Druck aktiv, dann alles aus (Punkt 791).

Der Wunsch aus dem Haus, fürs Büro: «PS zocken», «Switch zocken» und
«Kino Büro» sollen aktiv **bleiben** - der Knopf leuchtet, solange man
zockt -, und der zweite Druck soll nicht «wie vorher» herstellen,
sondern einen festen Ausgang: alles der Szene aus (Beamer und Konsole in
den Standby), danach das Deckenlicht an.

Zwei Dinge unterscheiden das vom gewöhnlichen «Bleibt aktiv»
(szenenrueckweg.py):

* **Wohin der zweite Druck führt.** Dort: in den Zustand von vorher,
  einen Rückweg, den der Hub beim Auslösen berechnet hat. Hier: «aus»,
  und danach ein paar Schritte, die der Besitzer aufgeschrieben hat
  (``exit_actions``, in der App «Danach»).
* **Woran «aktiv» hängt.** Dort allein am Zustand aller geprüften Felder.
  Das trägt bei den Büro-Abläufen schlecht: Der Hub beendet das Lichtspiel
  der Sync Box von selbst, wenn kein Bild kommt (die Switch lässt sich
  nicht einschalten), der Beamer meldet sich kurz als aus, eine Cast-Box
  wechselt den Zustand. Dann gälte die Szene «nicht mehr», der Knopf
  leuchtete nicht, und der nächste Druck löste sie erneut aus. Hier merkt
  sich der Hub, dass die Szene lief (ein Zeitstempel in ``hub.data``), und
  fragt die Geräte nur noch, ob die Szene **verlassen** wurde: Läuft
  keines der Geräte mehr, die sie eingeschaltet hat, ist sie vorbei.

Hier steht nur das Rechnen: Aktionen und Zustand rein, Befehle und Urteile
raus. Wer sie ausführt, ist der SceneManager (scenes.py).
"""

from __future__ import annotations

from typing import Any

#: Der zweite Druck stellt den Zustand von vorher her (das Verhalten
#: jeder Szene, die nichts anderes einstellt).
EXIT_RESTORE = "restore"
#: Der zweite Druck schaltet alles aus, was die Szene eingeschaltet hat.
EXIT_OFF = "off"
EXIT_MODES = (EXIT_RESTORE, EXIT_OFF)

#: Mehr «Danach»-Schritte als hier sind kein Ausgang mehr, sondern ein
#: Ablauf. Dieselbe Rolle wie ``MAX_WAIT`` bei der Wartezeit.
MAX_EXIT_ACTIONS = 40

#: Wie lange eine frisch ausgelöste Szene als aktiv gilt, **was immer die
#: Geräte melden** (Sekunden). Der Beamer braucht vom Wecksignal bis zum
#: Bild eine gute halbe Minute (Punkt 753), die Konsole etwas weniger, und
#: bis dahin steht er in der Registry auf «aus» - ohne diese Frist wäre
#: die Szene verlassen, bevor sie angekommen ist.
ANLAUF = 180.0

#: Wie lange *alle* eingeschalteten Geräte aus sein müssen, bevor die
#: Szene als verlassen gilt (Sekunden). Der Beamer meldet sich beim
#: Umschalten des Eingangs kurz als aus, eine Cast-Box wechselt zwischen
#: «playing» und «idle»: Ein Augenblick, in dem gerade nichts läuft, ist
#: kein Verlassen.
LEER_DAUER = 60.0

#: Nach einem Druck (Auslösen oder Ausgang) ist der Knopf so lange taub
#: (Sekunden). Ein Doppeltipp kommt nach 200 bis 400 Millisekunden: Der
#: zweite Tipp fände sonst eine Szene, die gerade erst begonnen hat, und
#: beendete sie auf der Stelle - oder fände die eben beendete und löste
#: sie sofort wieder aus.
RUHE_NACH_DRUCK = 2.0

#: Wie oft der Hub nachsieht, ob eine laufende Szene verlassen wurde
#: (Sekunden), solange keine Frist läuft. Er tut es **von sich aus**: Wer
#: abends alles von Hand ausschaltet und am nächsten Tag den Beamer von Hand
#: einschaltet, darf keine Szene leuchten sehen, die niemand ausgelöst hat -
#: und gefragt hat dazwischen niemand. Halb so lang wie ``LEER_DAUER``,
#: damit kein Aus von einer Minute zwischen zwei Blicken durchschlüpft.
#: Der Takt gilt nur, **solange eine Szene läuft**; ohne laufende Szene
#: gibt es keinen Zeitgeber.
WAECHTER_TAKT = 30.0

#: Eine halbe Sekunde über der Frist: Zur genauen Sekunde wäre das Urteil
#: noch «gerade nicht verlassen», und der Wächter käme ein zweites Mal.
WAECHTER_NACHSCHLAG = 0.5

#: Geräte, bei denen «aus» eine klare Sache ist: Lampe, Steckdose, ein
#: Fernseher, Beamer, eine Konsole oder die Sync Box (die zählt als
#: Schalter). Nie Schlösser, Storen, Alarmanlagen, Kameras, Sauger oder
#: Szenen: Ein Ausgang, der «alles aus» heisst, darf keine Tür öffnen
#: und keine Anlage entschärfen. Eine eigene Art «Ventilator» gibt es im
#: Hub nicht (EntityKind) - ein Ventilator hängt an einer Steckdose.
AUSGANGS_ARTEN = frozenset({"light", "switch", "media_player"})

#: Befehle, die ein Gerät einschalten oder in Gang setzen. «toggle» fehlt
#: mit Absicht: Was daraus wird, hängt vom Zustand davor ab - raten wäre
#: hier schlimmer als nichts tun (wie in szenenrueckweg.zielzustand).
EIN_BEFEHLE = frozenset(
    {
        "turn_on",
        "set_color",
        "set_color_temp",
        "launch_app",
        "play",
        "play_playlist",
        "play_url",
        # Die Konsole weckt die Tastenfolge selbst (playstation.py).
        "key_sequence",
    }
)

#: Befehle, die ein Gerät ausschalten oder anhalten. Wer erst «aus» und
#: später nichts mehr an einem Gerät tut, hat es nicht eingeschaltet.
AUS_BEFEHLE = frozenset({"turn_off", "standby", "pause", "stop"})

#: Szenenschritte, die einen **Ablauf** statt eines Geräts schalten
#: (Punkt 798): Befehl → was der Motor tut (``automation.ablauf_stellen``).
#: In ``entity_id`` steht der Name oder die Kennung des Ablaufs. Der
#: Ausgang und der Rückweg einer Szene lassen sie unberührt - ein
#: ausgeschalteter Ablauf geht nicht von selbst wieder an.
ABLAUF_BEFEHLE = {"automation_enable": "enable", "automation_disable": "disable"}

#: Zustände, in denen ein Gerät «läuft». «buffering» gehört dazu: Eine
#: Cast-Box meldet es in den ersten Sekunden nach «play_url», und eine
#: Szene, die dann als verlassen gälte, wäre es, bevor sie begann.
AN_ZUSTAENDE = frozenset({"on", "playing", "active", "buffering"})


def exit_mode_lesen(wert: Any) -> str:
    """Der Ausgang aus alten oder kaputten Daten (rein, testbar).

    Alles Unbekannte heisst «restore»: Wer eine Szene mit einem Wert
    lädt, den es nicht mehr oder noch nicht gibt (eine ältere Fassung
    aus ``edit_versions``, eine von Hand bearbeitete config.yaml), soll
    das Verhalten von früher bekommen und keinen Fehler.
    """
    text = str(wert or "").strip().lower()
    return text if text in EXIT_MODES else EXIT_RESTORE


def daten_von(aktion: Any) -> dict[str, Any]:
    """Die Beilage einer Aktion - immer ein Wörterbuch (rein, testbar).

    ``data`` aus gespeicherten oder von Hand geschriebenen Szenen kann
    alles sein, auch ein Text. Wer es mit ``.get`` liest, stürzt dann an
    jedem Aufruf ab, der die Szene ansieht - und die Liste aller Szenen
    gibt es nur im Ganzen. Was kein Wörterbuch ist, zählt als leer.
    """
    daten = aktion.get("data") if isinstance(aktion, dict) else None
    return daten if isinstance(daten, dict) else {}


def aktion_ok(aktion: Any) -> bool:
    """Hat die Aktion die Form, die eine Szene verlangt? (rein, testbar)

    Dieselbe Regel wie bei ``actions``: ein Kommando, und ausser beim
    Warte-Schritt eine Entität. ``data``, wenn vorhanden, ein Wörterbuch.
    """
    if not isinstance(aktion, dict) or not aktion.get("command"):
        return False
    if aktion.get("data") is not None and not isinstance(aktion.get("data"), dict):
        return False
    return aktion.get("command") == "wait" or bool(aktion.get("entity_id"))


def exit_actions_lesen(wert: Any) -> list[dict[str, Any]]:
    """Die «Danach»-Schritte aus gespeicherten Daten (rein, testbar).

    Nachsichtig, anders als die Eingabe über die Route: Ein kaputter
    Eintrag in den Daten fällt weg, statt den Start des Hubs zu
    verhindern - die Szene selbst bleibt dann nutzbar.
    """
    if not isinstance(wert, list):
        return []
    return [a for a in wert if aktion_ok(a)][:MAX_EXIT_ACTIONS]


def hat_ausgang(exit_mode: str, exit_actions: list[dict[str, Any]]) -> bool:
    """Trägt die Szene eine der neuen Einstellungen? (rein, testbar)

    Nur dann gelten die Sperre und die Ruhe nach dem Druck: Eine Szene
    ohne sie verhält sich unverändert, auch beim Doppeltipp.
    """
    return exit_mode == EXIT_OFF or bool(exit_actions)


def zu_frueh(letzter_druck: float | None, jetzt: float, ruhe: float = RUHE_NACH_DRUCK) -> bool:
    """Ist der Knopf nach dem letzten Druck noch taub? (rein, testbar)"""
    if letzter_druck is None:
        return False
    return 0 <= jetzt - letzter_druck < ruhe


def _zahl(wert: Any) -> float | None:
    try:
        return float(wert)
    except (TypeError, ValueError):
        return None


def _wirkung(aktion: dict[str, Any]) -> str | None:
    """«ein», «aus» oder None - was die Aktion mit ihrem Gerät macht (rein)."""
    befehl = str(aktion.get("command") or "")
    if befehl in EIN_BEFEHLE or befehl == "activate":
        return "ein"
    if befehl in AUS_BEFEHLE:
        return "aus"
    if befehl == "set_brightness":
        hell = _zahl(daten_von(aktion).get("brightness"))
        # Helligkeit null ist «aus»; eine unleserliche Zahl lassen wir
        # als «ein» gelten - die Aktion tut etwas mit der Lampe.
        return "aus" if hell is not None and hell <= 0 else "ein"
    return None


def einschalt_ziele(
    actions: list[dict[str, Any]], geraete: dict[str, dict[str, Any]]
) -> list[str]:
    """Die Geräte, die die Szene am Ende eingeschaltet hinterlässt (rein, testbar).

    Je Gerät zählt, was die Szene zuletzt mit ihm tut: Wer eine Lampe
    erst anschaltet und dann ausschaltet, hat sie nicht eingeschaltet -
    und «Danach: Licht an» der Büro-Szenen schaltet nur ein, was die
    Szene vorher ausgeschaltet hatte. Die Reihenfolge ist die des
    letzten Einschaltens.

    Eine Bridge-Szene ruft Lampen auf, die in ihr stehen: Welche, sagt
    die Szenen-Entität selbst (``state.lights``, integrations/hue.py;
    dieselbe Quelle wie ``_bridge_lichter_rueckweg``).
    """
    reihe: list[str] = []
    for aktion in actions:
        wirkung = _wirkung(aktion)
        kennung = str(aktion.get("entity_id") or "")
        if wirkung is None or not kennung:
            continue
        ziele = [kennung]
        info = geraete.get(kennung) or {}
        if wirkung == "ein" and aktion.get("command") == "activate" and info.get("kind") == "scene":
            ziele = [
                str(x) for x in (info.get("state") or {}).get("lights") or [] if str(x)
            ]
        elif aktion.get("command") == "activate":
            # «activate» an etwas, das keine Bridge-Szene ist, sagt
            # nichts darüber, was daran angeht.
            continue
        for ziel in ziele:
            if ziel in reihe:
                reihe.remove(ziel)
            if wirkung == "ein":
                reihe.append(ziel)
    return reihe


def aus_befehl(info: dict[str, Any]) -> str | None:
    """Der Befehl, der dieses Gerät ausschaltet (rein, testbar).

    ``standby``, wo ein Gerät ihn kennt (die Sync Box, Punkt 797: ihr
    ``turn_off`` beendet nur das Lichtspiel, die Box bliebe an und
    leuchtete weiter), sonst ``turn_off``, sonst ``pause`` (eine Box, die nichts anderes kennt),
    **nie** ``stop``: Bei einer Store hielte es nur an, und bei
    Lautsprechern beendete es die Wiedergabe so, dass sie nicht mehr
    fortzusetzen ist. Kein passender Befehl: None - das Gerät bleibt, wie
    es ist.
    """
    if str(info.get("kind") or "") not in AUSGANGS_ARTEN:
        return None
    befehle = list(info.get("commands") or [])
    if "standby" in befehle:
        return "standby"
    if "turn_off" in befehle:
        return "turn_off"
    if "pause" in befehle and info.get("kind") == "media_player":
        return "pause"
    return None


def ausgang_befehle(
    actions: list[dict[str, Any]], geraete: dict[str, dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[str]]:
    """Die automatischen Aus-Befehle einer Szene (rein, testbar).

    ``geraete`` bildet Entitäts-ID auf {kind, commands, state} ab, wie bei
    ``plane_rueckweg``. Zurück kommen die Befehle und die Geräte, die die
    Szene eingeschaltet hat, die der Ausgang aber nicht ausschalten kann
    (kein Befehl dafür, eine Art ausserhalb von ``AUSGANGS_ARTEN``, dem
    Hub unbekannt): Sie bleiben unangetastet, und die Antwort nennt sie,
    statt sie still zu übergehen.

    Die Reihenfolge ist umgekehrt zur Szene: Was zuletzt kam, geht
    zuerst - die Sync Box vor dem Beamer, die Konsole vor beiden. Jedes
    Gerät steht einmal darin.
    """
    befehle: list[dict[str, Any]] = []
    unberuehrt: list[str] = []
    for kennung in reversed(einschalt_ziele(actions, geraete)):
        befehl = aus_befehl(geraete.get(kennung) or {})
        if befehl is None:
            unberuehrt.append(kennung)
        else:
            befehle.append({"entity_id": kennung, "command": befehl})
    return befehle, unberuehrt


def laeuft(info: dict[str, Any]) -> bool:
    """Läuft dieses Gerät? Ein Gerät, das nicht antwortet, läuft nicht (rein, testbar)."""
    if info.get("available") is False:
        return False
    return str((info.get("state") or {}).get("state") or "").strip().lower() in AN_ZUSTAENDE


def verlassen_fruehestens(
    actions: list[dict[str, Any]],
    geraete: dict[str, dict[str, Any]],
    jetzt: float,
    seit: float,
    anlauf: float = ANLAUF,
    leer_dauer: float = LEER_DAUER,
) -> float | None:
    """In wie vielen Sekunden die Szene frühestens als verlassen gelten kann (rein, testbar).

    ``None`` heisst: von allein nie. Entweder läuft eines der Geräte, die
    sie eingeschaltet hat (dann ändert nur ein Ereignis etwas, und das
    meldet sich von selbst), oder es ist nichts prüfbar (dann entscheidet
    der Merker allein). Sonst die Frist, die noch verstreichen muss: der
    Anlauf nach dem Auslösen und die Leerdauer nach der letzten Änderung
    - der spätere der beiden Zeitpunkte. ``0`` heisst: jetzt.

    ``geraete`` trägt je Gerät ausser dem Zustand ``available`` und
    ``changed`` (wann sich der Zustand zuletzt wirklich geändert hat).
    ``seit`` ist der Zeitpunkt, ab dem die Geräte zählen: das Auslösen
    oder der Start des Hubs, was später war (nach einem Neustart melden
    sich die Geräte erst nach und nach).
    """
    pruefbar = [
        geraete[kennung]
        for kennung in einschalt_ziele(actions, geraete)
        if kennung in geraete and str(geraete[kennung].get("kind") or "") in AUSGANGS_ARTEN
    ]
    if not pruefbar or any(laeuft(info) for info in pruefbar):
        return None
    zuletzt = max((_zahl(info.get("changed")) or 0.0 for info in pruefbar), default=0.0)
    return max(0.0, max(seit + anlauf, zuletzt + leer_dauer) - jetzt)


def naechstes_nachsehen(
    frist: float | None,
    takt: float = WAECHTER_TAKT,
    nachschlag: float = WAECHTER_NACHSCHLAG,
) -> float:
    """In wie vielen Sekunden der Wächter wieder nachsieht (rein, testbar).

    ``frist`` ist die Antwort von ``verlassen_fruehestens``. Ohne Frist
    (``None``: ein Gerät läuft, oder es ist nichts prüfbar) kommt der Takt;
    mit Frist der Moment, in dem sie verstrichen ist - genau dann, nicht
    erst beim nächsten Takt, sonst stünde die Szene bis zu dreissig
    Sekunden länger da, als sie gilt. Nie später als der Takt: Ein Gerät,
    das sich in der Zwischenzeit wieder meldet, soll nicht eine lange
    Frist überdauern.
    """
    if frist is None:
        return takt
    return min(takt, max(0.0, frist) + nachschlag)


def mitbeendet(
    actions: list[dict[str, Any]],
    geraete: dict[str, dict[str, Any]],
    ausgeschaltet: set[str],
) -> bool:
    """Hat das Beenden einer anderen Szene diese hier mit beendet? (rein, testbar)

    Szenen, die Geräte teilen («PS zocken» und «Kino Büro»: Beamer, Konsole,
    Sync Box), liefen sonst nach dem Beenden der einen noch eine Frist lang
    als aktiv weiter - bis zu ``ANLAUF`` Sekunden: Wer «PS zocken» beendet
    und gleich «Kino Büro» drückt, fände sie leuchtend und beendete sie
    statt sie zu starten. Mitbeendet ist sie, wenn **alles**, was sie
    eingeschaltet hat und der Hub prüfen kann, eben ausgeschaltet wurde -
    ein Gerät, das sie allein trägt, hält sie am Laufen.
    """
    ziele = [
        kennung
        for kennung in einschalt_ziele(actions, geraete)
        if kennung in geraete and str(geraete[kennung].get("kind") or "") in AUSGANGS_ARTEN
    ]
    return bool(ziele) and all(kennung in ausgeschaltet for kennung in ziele)


def szene_laeuft_noch(
    actions: list[dict[str, Any]],
    geraete: dict[str, dict[str, Any]],
    jetzt: float,
    seit: float,
    anlauf: float = ANLAUF,
    leer_dauer: float = LEER_DAUER,
) -> bool:
    """Ist die Szene noch nicht verlassen? (rein, testbar)

    * Innerhalb der ``anlauf``-Frist gilt sie immer: Die Geräte fahren
      noch hoch.
    * Läuft eines der Geräte, die sie eingeschaltet hat, gilt sie. Die
      Sync Box darf ihr Lichtspiel selbst beenden und die Cast-Box ihren
      Zustand wechseln, solange Beamer oder Konsole laufen.
    * Läuft keines mehr, gilt sie noch ``leer_dauer`` Sekunden nach der
      letzten Änderung eines von ihnen - ein kurzes «aus» des Beamers ist
      kein Ende.
    * Ist gar nichts davon prüfbar (die Szene schaltet nichts ein, oder
      der Hub kennt die Geräte nicht), entscheidet der Merker allein.
    """
    frist = verlassen_fruehestens(actions, geraete, jetzt, seit, anlauf, leer_dauer)
    return frist is None or frist > 0


def danach_licht(
    zimmer: str, geraete: list[dict[str, Any]]
) -> list[str]:
    """Die Deckenleuchten eines Zimmers: Lampen, deren Name «decke» enthält (rein, testbar).

    Für die vom Nutzer gebaute Szene «Arbeiten» (spielszenen.nachruesten),
    wenn sie selbst keine Lampe ausschaltet, an der man das «Danach»
    ablesen könnte. Einzelne Lampen, keine Gruppen.
    """
    treffer: list[str] = []
    for geraet in geraete:
        if geraet.get("kind") != "light" or geraet.get("integration") == "group":
            continue
        if geraet.get("room") != zimmer and zimmer not in (geraet.get("rooms") or []):
            continue
        if "turn_on" not in (geraet.get("commands") or []):
            continue
        if "decke" in str(geraet.get("name") or "").casefold():
            treffer.append(str(geraet["id"]))
    return treffer
