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

Seit Punkt 799 gehören auch **Abläufe** (Eintrag der Art «ablauf»: an/aus
wie vorher), die **Playlist** (lief davor eine andere, startet sie wieder;
sonst wird angehalten) und die **Lautstärke der Box** dazu, die
``play_playlist`` in ihren Zusatzdaten setzt.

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
    if command in ("automation_enable", "automation_disable"):
        # Ein Ablauf (Punkt 798/799): kein Gerät, aber dieselbe Frage - steht
        # er noch so, wie die Szene ihn gestellt hat, und wie stand er davor?
        # Der Hub trägt ihn als Eintrag der Art «ablauf» in den Stand ein
        # (scenes.py, _geraete_stand).
        return {"ablauf": "an" if command == "automation_enable" else "aus"}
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
    kind: str, commands: list[str], vorher: dict[str, Any], aktion: str = ""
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

    if kind == "ablauf":
        # Ein Ablauf kennt nur an und aus. Eine Ruhezeit (quiet_until) gehört
        # nicht dazu - die liest der Hub nicht als «aus», und sie wird auch
        # nicht zurückgestellt.
        if vorher.get("ablauf") == "an":
            return {"command": "automation_enable"}
        if vorher.get("ablauf") == "aus":
            return {"command": "automation_disable"}
        return None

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
        if aktion == "play_playlist" and zustand == "playing":
            # Die Szene hat eine andere Playlist über die gelaufene gelegt
            # (plane_rueckweg: Wechsel des Kontexts zählt als Änderung). «play»
            # liesse unsere Musik einfach weiterlaufen. Also die frühere
            # Playlist wieder starten - von vorn, mitten im Titel kann Spotify
            # das von aussen nicht. Lief davor nichts Wiederherstellbares
            # (ein einzelner Titel, die Warteschlange), bleibt nur anhalten.
            kontext = str(vorher.get("context_uri") or "").strip()
            if kontext and "play_playlist" in commands:
                daten: dict[str, Any] = {"uri": kontext}
                if vorher.get("device"):
                    daten["device"] = str(vorher["device"])
                if isinstance(vorher.get("shuffle"), bool):
                    daten["shuffle"] = vorher["shuffle"]
                if vorher.get("repeat") in ("off", "all", "one"):
                    daten["repeat"] = vorher["repeat"]
                return {"command": "play_playlist", "data": daten}
            if "pause" in commands:
                return {"command": "pause"}
            return None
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


def wechselt_playlist(action: dict[str, Any], vorher: dict[str, Any]) -> bool:
    """Legt die Aktion eine andere Playlist über die, die gerade läuft? (rein, testbar)

    «Läuft» ist hier gleich vor und nach dem Start - der Zustandsvergleich
    allein sähe darin keine Änderung, und der zweite Druck liesse die
    Weihnachtsmusik dann weiterspielen, weil vorher schon etwas lief. Nur
    für eine Kennung der Form ``spotify:…``: Eine Adresse oder einen Namen
    kann der Hub nicht mit dem laufenden Kontext vergleichen.
    """
    if str(action.get("command") or "") != "play_playlist":
        return False
    uri = str(daten_von(action).get("uri") or "").strip()
    if not uri.startswith("spotify:"):
        return False
    return str(vorher.get("state") or "") == "playing" and (
        str(vorher.get("context_uri") or "") != uri
    )


def lautstaerke_rueckweg(
    actions: list[dict[str, Any]], boxen: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Die Lautstärke der Box wieder auf den Stand von vorhin (rein, testbar).

    ``play_playlist`` setzt die Lautstärke **in** seinen Zusatzdaten, nicht
    als eigenen Schritt - der Rückweg einer Szene sieht sie deshalb nicht,
    und nach der Weihnachtsmusik auf 20 % bliebe die Gruppe leise. Hier
    wird sie nachgeholt, für die Box, die der Schritt beim Namen nennt.

    ``boxen``: [{id, name, volume}] der Boxen, die sich einstellen lassen
    (Name wie in den Zusatzdaten, gross und klein egal). Eine Box, die der
    Hub unter diesem Namen nicht kennt, bleibt, wie sie ist - Spotify nennt
    seine Geräte oft anders als Cast, und Raten wäre hier schlimmer.
    """
    befehle: list[dict[str, Any]] = []
    gesehen: set[str] = set()
    for action in actions:
        if str(action.get("command") or "") != "play_playlist":
            continue
        daten = daten_von(action)
        name = str(daten.get("device") or "").strip().casefold()
        ziel = _zahl(daten.get("volume"))
        if not name or ziel is None:
            continue
        for box in boxen:
            kennung = str(box.get("id") or "")
            if not kennung or kennung in gesehen:
                continue
            if str(box.get("name") or "").strip().casefold() != name:
                continue
            frueher = _zahl(box.get("volume"))
            gesehen.add(kennung)
            if frueher is None or frueher == ziel:
                continue
            befehle.append(
                {"entity_id": kennung, "command": "set_volume", "data": {"volume": frueher}}
            )
    return befehle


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
        if not (
            hat_sich_geaendert(vorher, zielzustand(action))
            or wechselt_playlist(action, vorher)
        ):
            continue
        befehl = rueckbefehl(
            str(info.get("kind") or ""),
            list(info.get("commands") or []),
            vorher,
            str(action.get("command") or ""),
        )
        if befehl is None:
            continue
        befehle.append({"entity_id": entity_id, **befehl})
    return list(reversed(befehle))


#: Die Rückbefehle, die einen Ablauf betreffen (kein Gerät).
ABLAUF_RUECK = ("automation_enable", "automation_disable")


def ablauf_befehle(rueckweg: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Die Schritte eines Rückwegs, die einen Ablauf stellen (rein, testbar)."""
    return [b for b in rueckweg if str(b.get("command") or "") in ABLAUF_RUECK]


def ablauf_rueckweg_behalten(
    neu: list[dict[str, Any]],
    alt: list[dict[str, Any]],
    vorher: dict[str, dict[str, Any]],
    actions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Der neue Rückweg, ergänzt um die Abläufe, die die Szene noch hält (rein, testbar).

    Der Fehler (Punkt 806): Löst man eine Szene erneut aus, obwohl sie nicht
    mehr gilt (jemand hat ein Licht angemacht), rechnet der Hub den Rückweg
    neu - und sieht den Ablauf «Licht Gang» **schon ausgeschaltet**. Dort
    hat die Szene nichts zu ändern, also steht er nicht im neuen Rückweg,
    und der alte, der ihn wieder eingeschaltet hätte, wird überschrieben.
    Der zweite Druck schaltet dann alles zurück, nur den Gang-Ablauf nicht -
    und das Bewegungslicht im Gang bleibt tot, bis jemand es merkt.

    ``alt``: der bisherige Rückweg, ``vorher``: der Stand jetzt. Übernommen
    wird der alte Schritt nur für einen Ablauf, der noch so steht, wie die
    Szene ihn gestellt hat: Hat ihn jemand seither von Hand umgestellt, ist
    das seine Entscheidung und gilt.
    """
    ergebnis = list(neu)
    belegt = {str(b.get("entity_id") or "") for b in ergebnis}
    alte = {str(b.get("entity_id") or ""): b for b in ablauf_befehle(alt)}
    for action in actions:
        if str(action.get("command") or "") not in ABLAUF_RUECK:
            continue
        ref = str(action.get("entity_id") or "")
        if not ref or ref in belegt or ref not in alte:
            continue
        ziel = zielzustand(action).get("ablauf")
        jetzt = (vorher.get(ref) or {}).get("state", {}).get("ablauf")
        if ziel is not None and jetzt == ziel:
            ergebnis.append(alte[ref])
            belegt.add(ref)
    return ergebnis


def ruhe_urteil(
    gilt: bool, seit: float | None, jetzt: float, gnade: float
) -> tuple[bool, float | None]:
    """Soll ein Ablauf, den die Szene ruhen liess, wieder anspringen? (rein, testbar)

    Antwort: ``(freigeben, seit)`` - ``seit`` ist, seit wann die Szene nicht
    mehr gilt (None: sie gilt). Erst wenn sie **durchgehend** ``gnade``
    Sekunden nicht mehr gilt, wird freigegeben: Wer ein Licht kurz anmacht
    und wieder aus, hat die Szene nicht verlassen, und in den ersten
    Sekunden nach dem Auslösen steht der Raum noch nicht so, wie sie ihn
    haben will.
    """
    if gilt:
        return False, None
    if seit is None:
        return False, jetzt
    return jetzt - seit >= gnade, seit


#: Was einen Schritt ungeschehen macht, wenn man «vorhin» nicht mehr kennt.
#: Bewusst klein: Nur Befehle, deren Gegenteil eindeutig ist. Ein Licht, das die
#: Szene ausgeschaltet hat, bleibt aus - ob es vorher brannte, weiss hier niemand.
GEGENBEFEHL = {
    "turn_on": "turn_off",
    "automation_disable": "automation_enable",
    "automation_enable": "automation_disable",
    "play": "pause",
    "play_playlist": "pause",
    "play_url": "pause",
}


def ausgang_ohne_rueckweg(
    actions: list[dict[str, Any]], geraete: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    """Wie eine aktive Szene ohne gespeicherten Rückweg verlassen wird (rein, testbar).

    Der Fall (Punkt 803): Die Szene gilt als aktiv, aber niemand weiss mehr,
    wie es vorher aussah - der Rückweg ging verloren. Statt sie bei jedem
    Druck neu zu starten, nimmt der Hub zurück, was sich eindeutig
    zurücknehmen lässt: Baum und Geräte aus, Abläufe wieder ein, Musik
    angehalten. Was die Szene ausgeschaltet oder gestellt hat, bleibt, wie es
    ist - Raten wäre hier schlimmer als nichts tun.

    Leer, wenn nichts davon geht; dann bleibt es beim erneuten Auslösen.
    """
    gesehen: set[str] = set()
    befehle: list[dict[str, Any]] = []
    for action in actions:
        entity_id = str(action.get("entity_id") or "")
        if not entity_id or entity_id in gesehen:
            continue
        gesehen.add(entity_id)
        info = geraete.get(entity_id)
        gegen = GEGENBEFEHL.get(str(action.get("command") or ""))
        if not info or gegen is None or gegen not in (info.get("commands") or []):
            continue
        befehle.append({"entity_id": entity_id, "command": gegen})
    return list(reversed(befehle))


#: Befehle, deren Wirkung der Mensch im Lauf der Szene ständig ändert: Musik
#: anhalten, überspringen, lauter drehen. Ihr Zustand sagt nichts darüber,
#: ob jemand die Szene verlassen hat (Punkt 802).
WEICHE_BEFEHLE = frozenset({"play", "play_playlist", "play_url", "pause", "set_volume"})


def pruefungen(
    actions: list[dict[str, Any]], geraete: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    """Jeder prüfbare Schritt einer Szene mit Soll, Ist und Urteil (rein, testbar).

    Die eine Rechnung hinter «gilt die Szene noch?»: ``szene_gilt_noch``
    fragt nur, ob alle Urteile stimmen, und der Hub nennt im Protokoll die,
    die nicht stimmen (Punkt 802). Vorher gab es nur das Ja oder Nein - und
    wenn ein zweiter Druck neu auslöste, statt zurückzunehmen, sah man von
    aussen nicht, an welchem Schritt es lag.

    Aktionen, deren Wirkung sich nicht ablesen lässt, und Geräte, die der
    Hub nicht kennt, kommen nicht vor.
    """
    liste: list[dict[str, Any]] = []
    for action in actions:
        ziel = zielzustand(action)
        if not ziel:
            continue
        entity_id = str(action.get("entity_id") or "")
        info = geraete.get(entity_id)
        if not info:
            continue
        zustand = dict(info.get("state") or {})
        for feld, wert in ziel.items():
            if wert is None:
                continue
            ist = zustand.get(feld)
            if feld in ("brightness", "position", "volume"):
                zahl = _zahl(ist)
                # Ein Prozentpunkt Abweichung ist kein Verlassen der
                # Szene: Dimmer runden, und Storen kommen selten genau
                # auf dem Wert zum Stehen.
                stimmt = zahl is not None and abs(zahl - wert) <= 2
            else:
                stimmt = stimmt_ueberein(feld, wert, ist)
            liste.append(
                {
                    "entity_id": entity_id,
                    "command": str(action.get("command") or ""),
                    "feld": feld,
                    "soll": wert,
                    "ist": ist,
                    "stimmt": stimmt,
                    "weich": str(action.get("command") or "") in WEICHE_BEFEHLE,
                }
            )
    return liste


def massgebend(geprueft: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Die Prüfungen, die über «gilt noch» entscheiden (rein, testbar).

    Wiedergabe und Lautstärke zählen **nur dann**, wenn die Szene sonst
    nichts Prüfbares hat. Wer mitten in der Bescherung die Musik anhält
    oder lauter dreht, hat die Szene nicht verlassen - und ein zweiter
    Druck soll sie dann beenden, nicht von vorn starten (Punkt 802). Licht,
    Baum, Abläufe und Schalter bleiben das Mass.

    Eine Szene, die *nur* Musik macht («Radio an»), hat sonst nichts, woran
    man ihren Zustand läse: Dort entscheidet weiter die Wiedergabe.
    """
    harte = [p for p in geprueft if not p["weich"]]
    return harte or geprueft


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
    Musik und Lautstärke zählen nur, wenn es sonst nichts zu prüfen gibt
    (``massgebend``).
    """
    geprueft = massgebend(pruefungen(actions, geraete))
    return bool(geprueft) and all(p["stimmt"] for p in geprueft)


def abweichungen_text(
    actions: list[dict[str, Any]], geraete: dict[str, dict[str, Any]]
) -> str:
    """Die Schritte, an denen «gilt noch» scheitert, als eine Zeile (rein, testbar).

    Für das Protokoll: «Spotify: state soll playing, ist standby». Leer,
    wenn alles stimmt; «nichts prüfbar», wenn es keinen prüfbaren Schritt
    gibt - dann gilt eine Szene nie als aktiv.
    """
    geprueft = massgebend(pruefungen(actions, geraete))
    if not geprueft:
        return "nichts prüfbar"
    return "; ".join(
        f"{p['entity_id']} ({p['command']}): {p['feld']} soll {p['soll']}, ist {p['ist']}"
        for p in geprueft
        if not p["stimmt"]
    )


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

