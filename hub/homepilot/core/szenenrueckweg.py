"""Szenen rückgängig machen – und zwar nur das, was sie geändert haben.

Eine Szene «Kino» schaltet Musik ein, das Licht aus und den Fernseher
aus. Der zweite Druck soll das zurücknehmen. Der Reiz liegt im Detail:

  * War der Fernseher vorher **an**, gehört er beim Rückgängigmachen
    wieder an.
  * War er vorher schon **aus**, hat die Szene an ihm nichts geändert –
    dann darf der Rückweg ihn auch nicht einschalten. Sonst geht beim
    zweiten Druck ein Gerät an, das den ganzen Abend aus war.

Deshalb wird nicht der Vorzustand aller beteiligten Geräte gespeichert,
sondern nur der jener, die sich durch die Szene tatsächlich verändert
haben. Was gleich blieb, taucht im Rückweg gar nicht erst auf.

Hier steht nur das Rechnen: Zustand rein, Befehle raus. Wer sie
ausführt, ist der SceneManager.
"""

from __future__ import annotations

from typing import Any

from .szenenausgang import daten_von

#: Gerätearten, die kein Rückgängig kennen. Eine Alarmanlage schaltet
#: man nicht aus Versehen scharf und wieder unscharf, und ein
#: Saugroboter, der mitten im Raum umkehrt, hilft niemandem.
OHNE_RUECKWEG = frozenset({"alarm", "vacuum", "camera"})


def _zahl(wert: Any) -> int | None:
    try:
        return round(float(wert))
    except (TypeError, ValueError):
        return None


def zielzustand(action: dict[str, Any]) -> dict[str, Any]:
    """Was diese Aktion aus dem Gerät macht (rein, testbar).

    Gibt die Felder zurück, die sich danach am Gerät ablesen lassen
    müssten - genau die werden später verglichen. Ein leeres Ergebnis
    heisst «lässt sich nicht vorhersagen» (etwa `toggle`), und dann wird
    das Gerät vom Rückweg ausgenommen: Raten wäre hier schlimmer als
    nichts tun.
    """
    command = str(action.get("command") or "")
    data = daten_von(action)
    if command == "turn_on":
        return {"state": "on"}
    if command == "turn_off":
        return {"state": "off"}
    if command == "set_brightness":
        hell = _zahl(data.get("brightness"))
        return {"state": "off" if hell == 0 else "on", "brightness": hell}
    if command == "set_position":
        return {"position": _zahl(data.get("position"))}
    if command == "open":
        return {"position": 100, "state": "open"}
    if command == "close":
        return {"position": 0, "state": "closed"}
    if command == "lock":
        return {"state": "locked"}
    if command in ("unlock", "unlatch", "open_door"):
        return {"state": "unlocked"}
    if command in ("play", "play_playlist", "play_url"):
        return {"state": "playing"}
    if command == "pause":
        return {"state": "paused"}
    if command == "set_volume":
        return {"volume": _zahl(data.get("volume"))}
    if command == "launch_app":
        # Verglichen wird die rohe Paket-ID (androidtv.py, tv_state) und
        # nicht der Anzeigename: Die Aktion trägt die ID, der Zustand bis
        # Punkt 644 nur den übersetzten Namen - zwei Vokabulare, die nie
        # zusammenpassten (Punkt 644 der Werkbank).
        app = str(data.get("app") or "").strip()
        return {"app_id": app} if app else {}
    if command == "activate":
        # Eine Szene der Bridge (hue.py, demo.py) - sie meldet sich nach
        # dem Aufruf mit `state: "active"`, ohne dass ein zweiter Befehl
        # das noch bestätigen müsste (Punkt 650 der Werkbank). Bestand
        # eine Szene nur aus solchen Bridge-Aufrufen und Befehlen, die
        # sich bereits erledigt hatten (z.B. Geräte, die schon ausgeschaltet
        # waren), blieb `ist_aktiv` immer False - derselbe Fehler, der bei
        # `launch_app` steckte, nur an einer anderen Aktion.
        return {"state": "active"}
    return {}


#: Zustände, die eine Box nach «pause» genauso gültig zeigen darf wie
#: «paused» selbst: Sie hat schlicht nichts abgespielt, das Pausieren
#: war ein Leerlauf (integrations/google_cast.py, handle_command - eine
#: Box ohne laufende Wiedergabe hat nichts anzuhalten, und meldet
#: weiterhin idle oder standby, nie «paused»). Ohne diese Gleichsetzung
#: galt eine Szene, die eine ruhige Box «pausiert», nie als noch aktiv,
#: und ihr Rückweg hätte eine nie spielende Box fälschlich «angehalten»
#: - der gemeldete Fall «Kino» (Punkt 650 der Werkbank).
PAUSIERT_GLEICHWERTIG = frozenset({"paused", "idle", "standby"})


#: Eine Cast-Box kennt kein «aus» im Sinn von state="off". `turn_off`
#: setzt den Zustand optimistisch direkt auf "idle" (google_cast.py,
#: handle_command - ohne Umweg über cast_state_name), und ein später
#: eintreffender echter Bericht meldet je nach Gerät "idle" oder
#: "standby" (Lautsprecher ohne Bildschirm kennen keinen Standby-Sinn -
#: `cast_state_name` liest ihn nur aus HDMI-CEC-Feldern, die ein reiner
#: Lautsprecher gar nicht führt). Ohne diese Gleichsetzung scheiterte
#: szene_gilt_noch an genau diesem einen Gerät, selbst wenn alles
#: andere an der Szene noch stimmte - der gemeldete Fall
#: «Zocken / Kino», dessen einzige zwei Aktionen ein google_cast-
#: turn_off und ein hue-activate sind (Punkt 653 der Werkbank).
AUS_GLEICHWERTIG = frozenset({"off", "standby", "idle"})


def stimmt_ueberein(feld: str, wert: Any, ist: Any) -> bool:
    """Ob ein einzelnes Feld zum Sollwert passt (rein, testbar).

    Eigene Funktion statt eines blossen Stringvergleichs, weil «pause»
    und «aus» je eine Ausnahme brauchen (siehe PAUSIERT_GLEICHWERTIG und
    AUS_GLEICHWERTIG) - dieselbe Regel gilt fürs Prüfen (szene_gilt_noch)
    und fürs Rückgängigmachen (hat_sich_geaendert), sonst widersprächen
    sich beide.

    Öffentlich (kein führender Unterstrich mehr, Punkt 740 der
    Werkbank), weil core/wirkung.py dieselbe Frage stellt - «wirkte der
    Befehl?» ist derselbe Vergleich wie «gilt die Szene noch?». Vorher
    hatte wirkung.py einen eigenen, blossen Stringvergleich und kannte
    die beiden Gruppen nicht: Eine Cast-Box, die eine Szene schon
    korrekt als «gilt noch» zeigte, meldete ein Ablauf mit derselben
    Aktion trotzdem als «wirkungslos» - zwei Antworten auf dieselbe
    Frage, aus zwei Rechnungen, die sich widersprachen.
    """
    if feld == "state" and wert == "paused":
        return str(ist or "").strip().lower() in PAUSIERT_GLEICHWERTIG
    if feld == "state" and wert == "off":
        return str(ist or "").strip().lower() in AUS_GLEICHWERTIG
    return str(ist or "") == str(wert)


def hat_sich_geaendert(vorher: dict[str, Any], ziel: dict[str, Any]) -> bool:
    """Ändert die Aktion am Gerät überhaupt etwas? (rein, testbar)

    Der Fernseher, der schon aus war, ist der ganze Punkt: An ihm hat die
    Szene nichts getan, also gibt es an ihm auch nichts rückgängig zu
    machen.
    """
    if not ziel:
        # Nicht vorhersagbar (z.B. «umschalten») - dann lieber nicht raten.
        return False
    for feld, wert in ziel.items():
        if wert is None:
            continue
        alt = vorher.get(feld)
        if feld in ("brightness", "position", "volume"):
            alt_zahl = _zahl(alt)
            # Ein Licht, das aus war, hat keine Helligkeit im heutigen
            # Sinn - dass die Szene eine setzt, ist eine Änderung.
            if alt_zahl is None or alt_zahl != wert:
                return True
            continue
        if not stimmt_ueberein(feld, wert, alt):
            return True
    return False


def rueckbefehl(
    kind: str, commands: list[str], vorher: dict[str, Any]
) -> dict[str, Any] | None:
    """Der Befehl, der den Zustand von vorher wiederherstellt (rein, testbar).

    None heisst «lässt sich nicht wiederherstellen» - dann bleibt das
    Gerät beim Rückgängigmachen unangetastet. Auch das ist eine Antwort:
    Ein halb zurückgesetzter Raum ist schlimmer als einer, bei dem man
    weiss, was fehlt.
    """
    if kind in OHNE_RUECKWEG:
        return None
    zustand = str(vorher.get("state") or "")

    if kind == "cover":
        position = _zahl(vorher.get("position"))
        if position is not None and "set_position" in commands:
            return {"command": "set_position", "data": {"position": position}}
        if zustand == "open" and "open" in commands:
            return {"command": "open"}
        if zustand == "closed" and "close" in commands:
            return {"command": "close"}
        return None

    if kind == "lock":
        # Nur zuschliessen, nie aufschliessen: Eine Türe, die sich beim
        # Rückgängigmachen öffnet, ist ein Sicherheitsloch.
        if zustand == "locked" and "lock" in commands:
            return {"command": "lock"}
        return None

    if kind == "media_player":
        # Vor dem blossen «ein»: Lief vorher eine bestimmte App, gehört
        # die zurück - sonst käme man aus «Zocken» in einen Fernseher,
        # der zwar an ist, aber noch das Spiel zeigt (Punkt 644).
        app_id = str(vorher.get("app_id") or "").strip()
        if app_id and "launch_app" in commands:
            return {"command": "launch_app", "data": {"app": app_id}}
        if zustand == "playing" and "play" in commands:
            return {"command": "play"}
        # Punkt 650: «standby» gehört zu derselben Gruppe wie «idle» -
        # eine Box ohne Wiedergabe, egal ob sie das als Leerlauf oder als
        # Bildschirmschoner meldet (google_cast.py, cast_state).
        if zustand in PAUSIERT_GLEICHWERTIG and "pause" in commands:
            return {"command": "pause"}
        if zustand == "on" and "turn_on" in commands:
            return {"command": "turn_on"}
        if zustand == "off" and "turn_off" in commands:
            return {"command": "turn_off"}
        return None

    if zustand == "on":
        hell = _zahl(vorher.get("brightness"))
        if hell is not None and hell > 0 and "set_brightness" in commands:
            return {"command": "set_brightness", "data": {"brightness": hell}}
        if "turn_on" in commands:
            return {"command": "turn_on"}
        return None
    if zustand == "off" and "turn_off" in commands:
        return {"command": "turn_off"}
    return None


def plane_rueckweg(
    actions: list[dict[str, Any]], geraete: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    """Der Rückweg zu einer Szene (rein, testbar).

    ``geraete`` bildet Entitäts-ID auf {kind, commands, state} ab - den
    Stand *vor* dem Auslösen. Zurück kommen die Befehle, die ihn
    wiederherstellen, und zwar nur für Geräte, an denen die Szene
    wirklich etwas verändert hat.

    Die Reihenfolge ist umgekehrt zur Szene: Was zuletzt geschaltet
    wurde, wird zuerst zurückgenommen. Bei Geräten, die voneinander
    abhängen (erst Fernseher an, dann App starten), ist das die
    richtige.
    """
    gesehen: set[str] = set()
    befehle: list[dict[str, Any]] = []
    for action in actions:
        entity_id = str(action.get("entity_id") or "")
        if not entity_id or entity_id in gesehen:
            # Nur die erste Aktion je Gerät: Ihr Vorzustand ist der, den
            # es wiederherzustellen gilt.
            continue
        gesehen.add(entity_id)
        info = geraete.get(entity_id)
        if not info:
            continue
        vorher = dict(info.get("state") or {})
        if not hat_sich_geaendert(vorher, zielzustand(action)):
            continue
        befehl = rueckbefehl(
            str(info.get("kind") or ""), list(info.get("commands") or []), vorher
        )
        if befehl is None:
            continue
        befehle.append({"entity_id": entity_id, **befehl})
    return list(reversed(befehle))


def szene_gilt_noch(
    actions: list[dict[str, Any]], geraete: dict[str, dict[str, Any]]
) -> bool:
    """Steht der Raum noch so, wie die Szene ihn hinterlassen hat? (rein)

    Danach entscheidet sich, ob der Knopf gefüllt aussieht. Wer nach der
    Szene das Licht von Hand wieder anschaltet, hat sie verlassen - dann
    wäre ein leuchtender Knopf eine Lüge, und der zweite Druck darauf
    eine Überraschung.

    Aktionen, deren Wirkung sich nicht ablesen lässt, zählen nicht mit.
    Bleibt gar nichts Prüfbares übrig, gilt die Szene als nicht aktiv:
    Lieber ein Knopf, der nicht leuchtet, als einer, der immer leuchtet.
    """
    geprueft = 0
    for action in actions:
        ziel = zielzustand(action)
        if not ziel:
            continue
        info = geraete.get(str(action.get("entity_id") or ""))
        if not info:
            continue
        zustand = dict(info.get("state") or {})
        for feld, wert in ziel.items():
            if wert is None:
                continue
            geprueft += 1
            if feld in ("brightness", "position", "volume"):
                ist = _zahl(zustand.get(feld))
                # Ein Prozentpunkt Abweichung ist kein Verlassen der
                # Szene: Dimmer runden, und Storen kommen selten genau
                # auf dem Wert zum Stehen.
                if ist is None or abs(ist - wert) > 2:
                    return False
            elif not stimmt_ueberein(feld, wert, zustand.get(feld)):
                return False
    return geprueft > 0


def aus_befehle(
    entity_ids: list[str], geraete: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    """Die Aus-Befehle für die Geräte, die eine Szene verändert hat
    (rein, testbar).

    Für die Selbst-Ausschalt-Uhr der Szenen: Nach der Frist soll alles
    *aus*, was die Szene angefasst hat - nicht zurück in den vorherigen
    Zustand. Der Sternenhimmel um 19:30 soll um 20:15 dunkel sein, auch
    wenn das Licht vor der Szene an war: «vorher» ist nach einer Stunde
    kein Zustand mehr, den jemand zurückwill.

    Je Gerät der passende Aus-Befehl: turn_off, sonst pause (eine Box),
    sonst stop (eine Store hält wenigstens an). Kennt ein Gerät keinen
    davon, bleibt es unangetastet - lieber ein Licht zu viel an als ein
    Befehl, den es nicht gibt.
    """
    befehle: list[dict[str, Any]] = []
    gesehen: set[str] = set()
    for entity_id in entity_ids:
        if not entity_id or entity_id in gesehen:
            continue
        gesehen.add(entity_id)
        commands = (geraete.get(entity_id) or {}).get("commands") or []
        aus = next(
            (name for name in ("turn_off", "pause", "stop") if name in commands), None
        )
        if aus is not None:
            befehle.append({"entity_id": entity_id, "command": aus})
    return befehle

