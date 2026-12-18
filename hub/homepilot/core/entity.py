"""Einheitliches Entitätsmodell.

Jede Integration übersetzt ihre Geräte in Entities. Konvention für den
Zustand: der Hauptwert liegt immer unter dem Schlüssel ``state``
(z.B. "on"/"off" bei Lichtern, ein Messwert bei Sensoren), weitere
Attribute (brightness, unit, ...) liegen daneben. Automationen und die
App verlassen sich auf diese Konvention.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class EntityKind:
    LIGHT = "light"
    SWITCH = "switch"
    SENSOR = "sensor"
    BINARY_SENSOR = "binary_sensor"
    ALERT = "alert"
    MEDIA_PLAYER = "media_player"
    CAMERA = "camera"
    VACUUM = "vacuum"
    APPLIANCE = "appliance"
    CALENDAR = "calendar"
    # Türöffner (z.B. Ring Intercom). Bewusst nicht in den Gast-Standards –
    # wer die Haustür öffnen darf, bekommt sie explizit freigegeben.
    LOCK = "lock"
    # Storen/Rollläden/Markisen (auf/ab/stopp, Position).
    COVER = "cover"
    # Wetterlage mit heutigem Wert und Mehrtagesvorhersage.
    WEATHER = "weather"
    # Wandtaster und Fernbedienungen. Sie haben keinen Zustand, den man
    # ablesen könnte – sie melden einen Druck. Der Zustand ist deshalb der
    # letzte Druck («short»/«long»); ein Ablauf kann darauf auslösen.
    BUTTON = "button"
    # Die Alarmanlage selbst: scharf/unscharf und in welchem Modus. Gäste
    # sehen sie bewusst nie – wer scharfschalten darf, ist eine Frage der
    # Rolle, nicht der Freigabe einzelner Bereiche.
    ALARM = "alarm"
    # Eine auf einer Bridge gespeicherte Lichtszene (Philips Hue). Sie hat
    # keinen Zustand, den man stellen könnte: Farben und Helligkeiten
    # liegen auf der Bridge, und nur sie kann alles in einem Zug setzen.
    # Der Hub ruft sie auf – ein Knopf, kein Regler.
    #
    # Als Entität und nicht als blosse Namensliste, weil das der einzige
    # Weg ist, sie überall dorthin zu bringen, wo ein Gerät steht: in eine
    # Szene des Hubs, in einen Ablauf, als Kachel in den Raum. Die Liste
    # gab es schon – aber nur im Ablauf-Editor, und in einer Szene liess
    # sich eine Hue-Szene deshalb gar nicht verwenden.
    SCENE = "scene"
    # Ein Timer als eigene Kachel – etwa der Einschlaf-Timer des
    # Fernsehers. Er steckt schon in der Fernsehkachel; als Entität kann
    # er zusätzlich dort stehen, wo Kacheln eben stehen: unter Geräte,
    # in den Favoriten, in einem Raum. Der Zustand gehört weiter dem
    # Gerät, dem er dient – die Timer-Entität spiegelt ihn nur.
    TIMER = "timer"


#: Höchstens so viele Szenen unten an der Fernbedienung (Punkt 646) -
#: zwei, damit der Filmabend und das Zocken beide Platz haben, ohne
#: dass die Reihe zu einer zweiten Geräteliste wird.
REMOTE_SCENES_MAX = 2


def remote_scenes_lesen(wert: Any) -> list[str]:
    """Bis zu zwei Szenen-Kennungen für die Fernbedienung (rein, testbar).

    Nur Zeichenketten, ohne Duplikate, nie mehr als ``REMOTE_SCENES_MAX``.
    Geklemmt wird hier und nicht erst in der App: Wer die Route von Hand
    aufruft, soll trotzdem nicht mehr als zwei bekommen - eine dritte
    angegebene Kennung wird stillschweigend verworfen.
    """
    if not isinstance(wert, list):
        return []
    ergebnis: list[str] = []
    for eintrag in wert:
        kennung = str(eintrag or "").strip()
        if kennung and kennung not in ergebnis:
            ergebnis.append(kennung)
        if len(ergebnis) >= REMOTE_SCENES_MAX:
            break
    return ergebnis


@dataclass
class Entity:
    id: str  # "<integration>.<object_id>"
    kind: str
    name: str
    integration: str
    state: dict[str, Any] = field(default_factory=dict)
    commands: list[str] = field(default_factory=list)
    # Antwortet das Gerät? – und *nur* das.
    #
    # Dreissig Stellen setzen dieses Feld, und sie meinten nicht alle
    # dasselbe. Die App macht daraus ein einziges «nicht erreichbar»,
    # also braucht es eine einzige Bedeutung:
    #
    # **False heisst: Der Hub hat es versucht und keine Antwort bekommen.**
    # Ein Funkgerät, das nicht mehr meldet. Eine Bridge, die einen Fehler
    # zurückgibt. Eine Cloud, die nicht antwortet.
    #
    # **False heisst ausdrücklich nicht:**
    #
    # - «ausgeschaltet» – das steht in ``state``. Eine Steckdose, die aus
    #   ist, ist erreichbar.
    # - «hat noch nie etwas gemeldet» – ein Wandtaster hat keinen Zustand,
    #   den man abfragen könnte; er ist trotzdem da.
    # - «kann diesen Befehl nicht» – das steht in ``commands``.
    # - «Cloud gerade langsam» – ein einzelner Zeitablauf ist kein
    #   Ausfall. Erst wenn mehrere Versuche in Folge scheitern, ist es
    #   einer; sonst blinkt die halbe Wohnung im Minutentakt rot.
    #
    # ``last_seen`` gehört dazu und wird zentral in der Registry gesetzt:
    # bei jeder Meldung, nicht nur bei jeder Änderung. Ein Gerät, das
    # unverändert weiterberichtet, ist gesehen worden.
    available: bool = True
    # Raum aus der Konfiguration; die App gruppiert danach.
    room: str | None = None
    # Alle Zimmer, für die dieses Gerät zählt - ``room`` ist das erste
    # davon (Punkt 539 der Werkbank).
    #
    # Gewünscht im Haus: «man soll einen Sensor auch mehreren Räumen
    # zuweisen können». Der Fall ist der offene Wohnbereich: *ein*
    # Klimafühler, und Wohnzimmer wie Esszimmer sollen ihn zeigen. Wer
    # ihn bisher unter beiden Zimmern aufführte, bekam wortlos nur das
    # zuletzt genannte - die Zuordnung war ein Dict mit einem Schlüssel
    # je Gerät.
    #
    # ``room`` bleibt daneben stehen und ist das erste der Zimmer: Es
    # beantwortet die Frage «wo *steht* das Gerät» (dort liegt seine
    # Kachel, daher kommt sein Namensvorschlag), und daran hängt zu
    # viel, um es zu einer Liste zu machen. ``rooms`` beantwortet die
    # andere Frage: «für welche Zimmer zählt es mit».
    rooms: list[str] = field(default_factory=list)
    # In der App vergebener Anzeigename (überschreibt den der Integration).
    display_name: str | None = None
    # Auf der Startseite als Favorit anzeigen.
    favorite: bool = False
    # Frei wählbare Anzeige-Kategorie (z.B. «Decke»), rein zum Sortieren
    # innerhalb eines Raums. Sie fasst nichts zusammen.
    group: str | None = None
    # Nur für Szenen einer Integration (Hue): Bleibt die Szene aktiv, so
    # dass der zweite Druck den Zustand von vorher wiederherstellt - oder
    # löst sie nur aus?
    #
    # Eigene Szenen tragen dasselbe als `toggles` in ihrer Konfiguration
    # (core/scenes.py). Die Bridge kann eine Szene nicht zurücknehmen;
    # den Rückweg merkt sich der Hub selbst, und hier steht, ob er ihn
    # überhaupt merken soll. Vorgabe «ja»: So verhalten sich die eigenen
    # Szenen auch, und ein Knopf, der zurücknimmt, überrascht weniger als
    # einer, der es nicht tut.
    scene_toggles: bool = True
    # Zählt dieser Fühler nur für seinen eigenen Raum?
    #
    # Der Temperatur- und Feuchtefühler in der Waschküche steht neben dem
    # Rack und misst 30 Grad. Als «die» Temperatur der Wohnung oben in der
    # Kopfzeile ist das falsch, in der Raumübersicht daneben, und im
    # Hitze-Hinweis («drinnen wird es warm») zieht er den Mittelwert nach
    # oben, bis der Vorschlag an einem kühlen Tag kommt. Im Raum selbst
    # ist die Zahl richtig - dort bleibt sie auch stehen.
    room_only: bool = False
    # Hängt dieser Kontakt an einem Fenster oder an einer Türe?
    #
    # «window» oder «door», sonst None. Homematic weiss es nicht: Der
    # Fensterkontakt meldet die Klasse `contact`, und ob er am Fenster
    # oder an der Wohnungstüre klebt, wusste bisher nur der Gerätename -
    # ein Kontakt namens «Waschküche» blieb damit ein Fenster. Der
    # Raumkopf sagt aber «Fenster zu» oder «Türe zu», und die Alarmanlage
    # entscheidet daran, was nachts mitwacht. Wer es weiss, trägt es hier
    # ein (Geräte → Anpassen).
    contact_kind: str | None = None
    # Welche Batterie drinsteckt - «CR2032», «AAA» … (Punkt 633). Weder
    # Hub noch Gerät wissen das; wer es einträgt (Geräte → Anpassen oder
    # die Batterienliste), bekommt es in der Warnung und auf der
    # Einkaufsliste wieder. Nur Werte aus watchrules.BATTERIETYPEN.
    battery_type: str | None = None
    # Was das Gerät im Haushalt ist, wenn die Integration es nicht weiss
    # (Punkt 757, core/geraeteart.py): «drucker», «ventilator» … Der
    # 3D-Drucker kam als Licht herein und ging bei «alle Lichter aus»
    # mit aus. Die Wahl ändert darum ``kind`` selbst; was die Integration
    # gemeldet hat, bleibt in ``native_kind`` stehen - sonst gäbe es
    # keinen Weg zurück.
    device_art: str | None = None
    #: Die Art stammt aus dem Namen, nicht aus einer Wahl - die App sagt
    #: das im Blatt «Was ist das?», damit man es dort berichtigen kann.
    device_art_guessed: bool = False
    native_kind: str | None = None
    # Kennung der Lampe, in der diese Entität aufgeht – gesetzt, wenn sie
    # Mitglied einer zusammengefassten Leuchte ist. Eine Deckenlampe mit
    # fünf Spots soll ein Licht sein, nicht fünf: Wer das hier stehen hat,
    # verschwindet aus Räumen, Suche und Zählung und ist nur noch unter
    # Geräte zu finden. Bedienen lässt er sich dort weiterhin einzeln –
    # zum Ausrichten beim Einbau braucht man das.
    combined_into: str | None = None
    # Bis zu zwei Szenen, die unten an der Fernbedienung stehen (Punkt
    # 646) - für Fernseher und Spielkonsole, die eine haben
    # (has_screen). Ohne Auswahl bleibt es beim alten Verhalten: die
    # Szene «Kino», wenn es genau eine mit diesem Namen gibt
    # (app/src/lib/kinoszene.ts). Wer eine eigene Auswahl trifft (Geräte
    # → Verbindungen), sieht die - der Filmabend beginnt oft anders als
    # das Zocken, und beide sollen einen eigenen Griff haben.
    remote_scenes: list[str] = field(default_factory=list)
    # Zeitpunkt (Epoch-Sekunden), zu dem das Gerät zuletzt erreichbar war –
    # für «zuletzt gesehen vor …» bei offline-Geräten.
    last_seen: float | None = None
    # Wann sich der Zustand zuletzt wirklich geändert hat, und wodurch.
    #
    # «Warum ist das Licht um drei Uhr angegangen?» stand bisher nur im
    # Protokoll – einen Abruf je Gerät entfernt. Hier reist die Antwort
    # mit dem Zustand mit: dieselbe Leitung, keine zusätzliche Anfrage.
    # Gezählt wird wie im Protokoll (eventlog.worth_recording): ein
    # echter Wechsel, keine Helligkeitszappelei am brennenden Licht.
    last_change: float | None = None
    #: Wann sich die *Erreichbarkeit* zuletzt gewendet hat (Epoch-Sekunden).
    #: Ein Gerät, das nur «nicht erreichbar» meldet und seinen Zustand stehen
    #: lässt, ändert ``last_change`` nie - Szenen mit Ausgang (Punkt 791)
    #: brauchen aber den Zeitpunkt, ab dem es nicht mehr läuft. Nicht in
    #: ``as_dict``: nur der Hub rechnet damit.
    last_availability_change: float | None = None
    #: {"kind": "automation", "label": "Bewegung Flur"}. Was nicht über
    #: den Hub kam, meldet sich als {"kind": "device"} – Wandschalter,
    #: Hersteller-App, Zeitschaltung im Gerät selbst (siehe core/source).
    last_source: dict[str, Any] | None = None

    @property
    def label(self) -> str:
        """Wie das Gerät heisst, wenn ein Mensch es liest (rein).

        `name` ist, was die Integration liefert - beim Matter-Kontakt am
        Küchenfenster heisst das «Aqara Door and Window Sensor P2». Das
        steht auf der Verpackung und beantwortet keine Frage: In der
        Mitteilung «… steht offen» will man wissen, *welches* Fenster.

        Die App zeigt seit je den selbst vergebenen Namen (`as_dict`
        unten). Alles, was der Hub in Worte fasst - Mitteilungen,
        Ansagen, Ablauf-Sätze -, gehört an dieselbe Quelle.
        """
        return self.display_name or self.name

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "name": self.label,
            "integration": self.integration,
            "state": dict(self.state),
            "commands": list(self.commands),
            "available": self.available,
            "room": self.room,
            "rooms": list(self.rooms),
            "favorite": self.favorite,
            "group": self.group,
            "scene_toggles": self.scene_toggles,
            "room_only": self.room_only,
            "contact_kind": self.contact_kind,
            "battery_type": self.battery_type,
            "device_art": self.device_art,
            "device_art_guessed": self.device_art_guessed,
            "native_kind": self.native_kind or self.kind,
            "combined_into": self.combined_into,
            "remote_scenes": list(self.remote_scenes),
            "last_seen": self.last_seen,
            "last_change": self.last_change,
            "last_source": dict(self.last_source) if self.last_source else None,
        }
