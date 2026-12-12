"""Wer darf an dieses Gerät - eine Antwort für alle Wege (Punkt 783 der Werkbank).

Die Befehlsroute (`POST /api/entities/{id}/command`) prüft der Reihe nach:
Sieht diese Person das Gerät? (`may_see`: Raumschranke, Gast-Freigaben)
Darf ein Kind das schalten? (Schlösser und Alarmanlage nie) Und ist es
ein Probierkonto? (Der Befehl kommt an und geht nirgends hin.) Genau diese
Reihenfolge hatte bis hierher nur die Befehlsroute: Die Durchsage, das
Ausblenden, der Umzug einer Wiedergabe, der Schlummer-Timer und die
Kamerabilder hatten eigene, schwächere Prüfungen - ein Gast stellte so
über `/fade` die Küchenbox von 35 auf 100, ein Kind sprach in fremde
Zimmer, und das Probierkonto sah die Kameras. Wer die Regeln einer Route
umgehen wollte, nahm eine andere.

Darum steht die Antwort hier **einmal**, ohne Seiteneffekte, und jede
Route übersetzt sie in ihren Statuscode. Die Befehlsroute selbst benutzt
dieselbe Funktion: Ein Test hält fest, dass beide für jedes Konto und
jedes Gerät dasselbe sagen (`tests/test_zugriff.py`).

Alles hier ist rein und testbar. Brand und Alarm (`integrations/brand.py`,
`alarm_rules`) rufen die Sprachausgabe weiter selbst auf und gehen nicht
durch diese Prüfungen: Eine Rauchmeldung darf an keiner Rolle hängen.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from .haus3ddurchsage import STANDARDSAETZE
from .users import Role, User, kid_rooms, kind_darf_schalten

# Die Antworten. Die Route macht daraus den Statuscode; hier steht nur, was
# der Fall ist.
FREI = "frei"
# Gibt es nicht - oder nicht für diese Person. Beides sieht gleich aus (404),
# sonst verriete ein «verboten», dass es das Gerät gibt.
UNSICHTBAR = "unsichtbar"
# Gibt es und ist sichtbar, aber diese Rolle darf es nicht (403).
VERBOTEN = "verboten"
# Probierkonto: angenommen, nicht ausgeführt.
TESTMODUS = "testmodus"
# Die Person darf, aber nichts davon ist für sie erreichbar (400, wie
# «Kein Lautsprecher erreichbar» der Sprachausgabe selbst).
KEINE_ZIELE = "keine_ziele"

SATZ_SCHLOSS_KIND = "Türschloss und Alarmanlage schalten die Erwachsenen."
SATZ_DURCHSAGE_GAST = "Durchsagen machen die Hausbewohner."
SATZ_DURCHSAGE_KIND = "Durchsagen machen die Erwachsenen."
SATZ_DURCHSAGE_KIND_LISTE = "Kinder sagen nur die fertigen Sätze aus der Liste."
SATZ_DURCHSAGE_TESTMODUS = "Testmodus: Die Durchsage wurde nicht gemacht."
SATZ_KEINE_BOX = "Kein Lautsprecher erreichbar, der Durchsagen kann."
SATZ_EINSTELLUNG_GAST = "Die Einstellungen der Musik ändern die Hausbewohner."
SATZ_LAUTPLAN_EINGESCHRAENKT = "Den Lautstärkeplan fürs ganze Haus stellen die Erwachsenen ohne Raumschranke."
SATZ_KAMERA_TESTMODUS = "Im Testmodus zeigt der Hub keine Kamerabilder."


def unbekannt_satz(entity_id: str) -> str:
    """Der Satz der Befehlsroute für «gibt es nicht» (rein, testbar)."""
    return f"Unbekannte Entität: {entity_id}"


def art_von(entity: Any) -> str:
    """Die Geräteart als Text, ob Aufzählung oder schon Text (rein, testbar)."""
    return str(getattr(entity.kind, "value", entity.kind))


@dataclass(frozen=True)
class Urteil:
    """Die Antwort auf «darf diese Person das?» samt dem Satz dazu."""

    art: str
    satz: str = ""

    @property
    def frei(self) -> bool:
        return self.art == FREI

    @property
    def status(self) -> int:
        """Der Statuscode, den eine Route daraus macht. Nie 401 und nie 429:
        Die Brücke des 3D-Hauses deutet beide hausweit (Zutritt verloren,
        gebremst) - ein Anwendungsfehler darf sie nicht auslösen."""
        return {
            UNSICHTBAR: 404,
            VERBOTEN: 403,
            KEINE_ZIELE: 400,
            # Ein Probierkonto, dem etwas abgelehnt wird, bekommt 404 wie
            # bei einem unsichtbaren Gerät (Kamerabilder); wo es nur
            # «angenommen» heisst, entscheidet die Route selbst.
            TESTMODUS: 404,
        }.get(self.art, 200)


def sieht(user: User, entity: Any) -> bool:
    """Darf diese Person dieses Gerät sehen? (rein, testbar)

    Die eine Stelle für die Frage - `may_see` mit den Feldern der
    Entität -, damit keine Route sie sich noch einmal selbst
    zusammensetzt."""
    return entity is not None and user.may_see(
        entity.id, entity.kind, entity.integration, entity.room
    )


def urteil_sehen(user: User, entity: Any, entity_id: str = "", unbekannt: str | None = None) -> Urteil:
    """Nur nachsehen, nichts ändern (rein, testbar)."""
    if not sieht(user, entity):
        return Urteil(UNSICHTBAR, unbekannt or unbekannt_satz(entity_id))
    return Urteil(FREI)


def urteil_steuern(
    user: User, entity: Any, entity_id: str = "", unbekannt: str | None = None
) -> Urteil:
    """Darf diese Person dieses Gerät schalten? (rein, testbar)

    Genau die Reihenfolge der Befehlsroute, die sie seit Punkt 497 und 665
    hat: erst sichtbar, dann Kind-Sperre, dann Testmodus. «Frei» heisst:
    wirklich ausführen; «Testmodus» heisst: festhalten, antworten, nichts
    anfassen."""
    if not sieht(user, entity):
        return Urteil(UNSICHTBAR, unbekannt or unbekannt_satz(entity_id))
    if not kind_darf_schalten(user.role, art_von(entity)):
        return Urteil(VERBOTEN, SATZ_SCHLOSS_KIND)
    if user.sandbox:
        return Urteil(TESTMODUS)
    return Urteil(FREI)


def ist_standardsatz(text: str) -> bool:
    """Ist das einer der festen Sätze, die ein Kind sagen darf? (rein, testbar)

    Gross- und Kleinschreibung und Leerraum zählen nicht. Die Liste steht in
    ``haus3ddurchsage.STANDARDSAETZE`` (ein Test hält sie der der App gleich)."""
    gesucht = " ".join(str(text).split()).casefold()
    return any(" ".join(satz.split()).casefold() == gesucht for satz in STANDARDSAETZE)


def hat_ganzes_haus(user: User) -> bool:
    """Gilt für diese Person das ganze Haus - ohne Raumschranke, ohne
    Gast-Freigaben? (rein, testbar)

    Nur dann darf ein Name, den der Hub nicht als Gerät kennt (eine Box,
    die eine Wiedergabe als «Ziel» trägt), unbesehen durchgehen. Wer
    eingeschränkt ist, kann ihn nicht prüfen lassen und bekommt ihn
    nicht."""
    if user.role == Role.GUEST:
        return False
    return not kid_rooms(user.role, user.rooms, user.simple_rooms)


def ziel_gefunden(entities: Iterable[Any], ziel: str) -> Any | None:
    """Das Gerät hinter einem Ziel - Kennung, Name oder Bezeichnung (rein,
    testbar).

    Eine Wiedergabe nennt ihr Ziel als Kennung oder als Namen der Box
    (``play_on``/``device``): Wer nur die Kennung prüft, lässt den Namen
    durch."""
    wort = (ziel or "").strip()
    if not wort:
        return None
    alle = list(entities)
    for entity in alle:
        if entity.id == wort:
            return entity
    klein = wort.casefold()
    for entity in alle:
        if str(entity.name).casefold() == klein or str(getattr(entity, "label", "")).casefold() == klein:
            return entity
    return None


def urteil_ziel(user: User, entities: Iterable[Any], ziel: str) -> Urteil:
    """Darf diese Person eine Wiedergabe *dorthin* schicken? (rein, testbar)

    Bekannte Box: dieselbe Prüfung wie für das Schalten. Unbekannter Name:
    nur wer das ganze Haus hat."""
    wort = (ziel or "").strip()
    if not wort:
        return Urteil(FREI)
    entity = ziel_gefunden(entities, wort)
    if entity is None:
        if hat_ganzes_haus(user):
            return Urteil(FREI)
        return Urteil(UNSICHTBAR, unbekannt_satz(wort))
    urteil = urteil_sehen(user, entity, wort)
    return urteil


def urteil_haus_einstellung(user: User) -> Urteil:
    """Darf diese Person etwas ändern, das für das ganze Haus gilt?
    (rein, testbar)

    Gilt für die Einstellungen der Musik (Nachtruhe, Lautstärkeplan) und für
    die Favoriten: Sie gehören keinem Gerät, also hilft die Frage «sieht
    diese Person das Gerät?» nicht. Ein Gast ändert nichts am Haus, das ihn
    beherbergt (403); das Probierkonto wird angenommen und ändert nichts
    (Testmodus), wie überall sonst."""
    if user.role == Role.GUEST:
        return Urteil(VERBOTEN, SATZ_EINSTELLUNG_GAST)
    if user.sandbox:
        return Urteil(TESTMODUS)
    return Urteil(FREI)


def kamerabild_erlaubt(user: User) -> bool:
    """Sieht diese Person überhaupt Kamerabilder? (rein, testbar)

    Entscheid des Hausherrn: **Das Probierkonto sieht keine Kamerabilder**,
    auf keinem Weg - weder Standbild noch Aufnahme noch Livebild noch
    archivierte Clips. Ein Konto, das zum Üben da ist, braucht nicht zu
    sehen, wer vor der Haustüre steht. Welche Kamera jemand sehen darf,
    entscheidet weiter `sieht` (Raumschranke, Gast-Freigabe)."""
    return not user.sandbox


def bild_sichtbar(user: User, meta: dict[str, Any]) -> bool:
    """Darf diese Person das archivierte Bild oder den Clip mit diesen
    Metadaten sehen? (rein, testbar)

    Dieselbe Prüfung wie am Live-Bild - aus den Metadaten statt der
    Registry, denn ein Archivstück überlebt seine Kamera (`room` und
    `integration` reisen deshalb mit, siehe `cliparchiv.eintrag`).
    Probierkonto: nie. Raumschranke und Gast-Freigaben: wie für die
    Kamera selbst. Ein Standbild im Archiv ist dasselbe Bild wie das
    Livebild - wer die Kamera nicht sehen darf, bekommt auch ihr
    Archiv nicht, ob als Clip, als Standbild im Ereignisblatt oder
    als Bild eines Ablaufs."""
    return kamerabild_erlaubt(user) and user.may_see(
        str(meta.get("camera") or ""),
        "camera",
        str(meta.get("integration") or ""),
        meta.get("room"),
    )


def urteil_kamerabild(user: User, entity: Any, entity_id: str = "") -> Urteil:
    """Darf diese Person von diesem Gerät ein Bild bekommen? (rein, testbar)

    Gilt für Standbild, Aufnahme und Livebild. Andere Geräte mit Bild
    (die Karte eines Saugers) bleiben dem Probierkonto - es ist keine
    Person auf dem Bild."""
    urteil = urteil_sehen(user, entity, entity_id)
    if not urteil.frei:
        return urteil
    if art_von(entity) == "camera" and not kamerabild_erlaubt(user):
        return Urteil(TESTMODUS, SATZ_KAMERA_TESTMODUS)
    return Urteil(FREI)


@dataclass(frozen=True)
class Durchsageurteil:
    """Wer darf wohin durchsagen: die Antwort samt den Zielen.

    ``ziele`` ist ``None``, wenn die Durchsage an alle Boxen gehen darf
    (nur bei vollem Haus), sonst die Kennungen der erlaubten Boxen - nie
    eine leere Liste: Die Sprachausgabe liest «leer» als «alle»."""

    art: str
    satz: str = ""
    ziele: list[str] | None = None

    @property
    def frei(self) -> bool:
        return self.art == FREI

    @property
    def status(self) -> int:
        return Urteil(self.art).status


def urteil_durchsage(
    user: User,
    entities: Iterable[Any],
    gewuenscht: Iterable[str] | None,
    kinder_erlaubt: bool = False,
    kind_text: str | None = None,
) -> Durchsageurteil:
    """Darf diese Person durchsagen - und auf welche Boxen? (rein, testbar)

    - **Gast: nein.** Ein Gast schaltet das Licht, das er sieht; er ruft
      nicht durchs Haus.
    - **Kind: nein**, ausser der Besitzer hat es erlaubt (`kinder_erlaubt`);
      dann nur in die Räume seiner Schranke und **nur mit einem Satz aus der
      festen Liste** (`kind_text`, Punkt 788): Ein Weg ohne Text zum Prüfen
      (Sprachnotiz, Band, Timer, Jarvis) gibt `kind_text=None` - dort kommt ein
      Kind nie durch, auch nicht bei eingeschaltetem Schalter.
    - **Probierkonto: kein Ton.** Wie bei Jarvis: angenommen, nicht
      gemacht, und die Box wird nie angerufen.
    - Wer die Boxen nennt, bekommt genau die, die er sehen darf; eine
      fremde Kennung ist ein 404 wie bei der Befehlsroute. Wer «alle»
      sagt (leere Liste), bekommt bei Raumschranke alle *sichtbaren*
      Boxen - und gar nichts, wenn es keine gibt.

    Brand und Alarm kommen hier nicht vorbei (siehe Kopf der Datei)."""
    if user.role == Role.GUEST:
        return Durchsageurteil(VERBOTEN, SATZ_DURCHSAGE_GAST)
    if user.role == Role.KID and not (kinder_erlaubt and kind_text is not None):
        return Durchsageurteil(VERBOTEN, SATZ_DURCHSAGE_KIND)
    if user.role == Role.KID and not ist_standardsatz(kind_text or ""):
        return Durchsageurteil(VERBOTEN, SATZ_DURCHSAGE_KIND_LISTE)
    if user.role == Role.KID and not kid_rooms(user.role, user.rooms, user.simple_rooms):
        # Erlaubt, aber ohne eigene Zimmer: «nur in die eigenen Räume»
        # heisst dann nirgends - nicht «überall», wie es bei einem Kind ohne
        # Schranke sonst gälte.
        return Durchsageurteil(KEINE_ZIELE, SATZ_KEINE_BOX)

    # Erst die Boxen, dann der Testmodus: Das Probierkonto soll an eine
    # fremde oder unbekannte Box dieselbe Antwort bekommen wie die Befehlsroute
    # (404) - sonst lernt es ein Verhalten, das für ein echtes Konto nicht
    # gilt, und das Zugriffsprotokoll bekäme Zeilen für Boxen, die es nie
    # genannt hat.
    alle = list(entities)
    genannt = [kennung for kennung in (gewuenscht or []) if kennung]
    unbeschraenkt = hat_ganzes_haus(user)
    ziele: list[str] | None
    if genannt:
        bekannt = {entity.id: entity for entity in alle}
        ziele = []
        for kennung in genannt:
            entity = bekannt.get(kennung)
            if entity is None:
                if unbeschraenkt:
                    # Eine alte Kennung aus den gemerkten Einstellungen der
                    # App: Die Sprachausgabe überspringt sie, wie bisher.
                    ziele.append(kennung)
                    continue
                return Durchsageurteil(UNSICHTBAR, unbekannt_satz(kennung))
            if not sieht(user, entity):
                return Durchsageurteil(UNSICHTBAR, unbekannt_satz(kennung))
            ziele.append(kennung)
    elif unbeschraenkt:
        ziele = None
    else:
        ziele = [
            entity.id
            for entity in alle
            if "play_url" in getattr(entity, "commands", ()) and sieht(user, entity)
        ]
        if not ziele:
            return Durchsageurteil(KEINE_ZIELE, SATZ_KEINE_BOX)
    if user.sandbox:
        return Durchsageurteil(TESTMODUS, SATZ_DURCHSAGE_TESTMODUS, ziele)
    return Durchsageurteil(FREI, ziele=ziele)
