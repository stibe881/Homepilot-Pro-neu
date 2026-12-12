"""Musik folgt der Bewegung im 3D-Haus (Punkt 790): die Regel, rein.

Der Hub weiss **nicht, wer** sich bewegt. Er kennt Bewegungsmelder und Kameras je Zimmer; ob dort der
Mensch geht, der die Musik angestellt hat, ein Kind, eine Katze oder ein Luftzug am Vorhang, steht in
keinem Zustand. Die Funktion heisst darum «Musik folgt der Bewegung», und die Regel ist **eng**: lieber
bleibt die Musik, wo sie ist, als dass sie dem Falschen nachläuft.

Alles hier ist rein und testbar: ``jetzt`` kommt von aussen (keine Uhr), kein Hub, keine Ausgabe.
``haus3dfolgendienst.py`` verbindet das mit dem Takt, den Rechten und dem Befehl.

**Die Regel** (``folgen``), jede Zeile hat ihren Fall:

* Das **Quellzimmer** (wo die Musik gerade spielt) muss einen **Melder** haben. Ohne ihn wüsste der Hub nie, dass
  jemand gegangen ist - die Musik bliebe, wo sie ist.
* Es muss seit ``LEERLAUF_S`` **still** sein: Wer nur kurz um die Ecke ist, soll die Musik nicht mitnehmen.
* Es darf **genau ein** anderes Zimmer mit Box als bewegt gemeldet sein. Zwei heissen «mehrere Menschen
  oder ein Haustier»: dann bleibt die Musik.
* Im Zielzimmer muss **genau eine** Lautsprecher-Box stehen, die die Person sehen darf. Gruppen, Fernseher,
  Beamer und Zuspieler sind nie Ziel. Mehrere Boxen: bleibt (welche?).
* Auf der Zielbox darf nichts anderes spielen: Ein Umzug übernähme sonst die Box eines anderen mitten
  im Lied.
* Zwischen zwei Sprüngen liegen ``SPERRE_S`` - kein Hin und Her (Küche → Wohnzimmer → Küche).
* Nach ``MAX_SPRUENGE`` Sprüngen oder ``MAX_DAUER_S`` endet der Auftrag. Spielt die Musik nicht mehr
  oder trägt kein Zuspieler sie mehr, endet er auch: Was nichts zu tragen hat, soll keine Box besetzen.
  **Das gilt auch für eine Pause von Hand und für eine Durchsage auf die Quellbox:** Hält die Musik an und läuft sie
  beim nächsten Takt nicht wieder, ist der Auftrag zu Ende - auch wenn die Durchsage sie danach wieder aufnimmt (nur
  die ``ANLAUF_S`` nach einem Sprung sind geschützt). Wer weiter folgen lassen will, schaltet neu ein; eine
  Gnadenfrist für «spielt nicht» würde Boxen besetzen, die nichts tragen.

**Die Zahlen sind geschätzt** und im Haus abzustimmen: Melder haben eigene Nachlaufzeiten (ein Gerät fällt nach
einer, ein anderes nach fünf Minuten auf «aus»), und ob 45 Sekunden Stille «der Mensch ist weg» heissen, weiss
nur das eigene Flurlicht. Darum stehen sie hier als benannte Zahlen und nirgends sonst.

**Grund ist ein Schlüsselwort**, kein Text aus Zimmernamen: Was im Log oder in einer Antwort steht, verrät
nichts über das Haus. Den Satz dazu liefert ``SAETZE``.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from . import haus3dklang, ton
from .haus3ddurchsage import ruhe_gilt
from .raumbelegung import Raumstand, raeume_von
from .users import Capability, Role, User

# ── Die Zahlen (geschätzt, im Haus abzustimmen) ─────────────────────────────

#: So lange muss das Quellzimmer still sein, bevor die Musik umziehen darf (Sekunden). Kürzer: Wer kurz um die
#: Ecke geht, verliert die Musik. Länger: Wer geht, wartet auf die Musik. 45 s sind eine Schätzung; manche
#: Melder halten ihr «an» selbst eine Minute.
LEERLAUF_S = 45.0
#: Zwischen zwei Sprüngen mindestens so lange (Sekunden): kein Hin und Her.
SPERRE_S = 120.0
#: So viele Sprünge, dann endet der Auftrag.
MAX_SPRUENGE = 8
#: So lange nach einem Sprung gilt «die Musik ist noch unterwegs» (Sekunden): Die neue Box meldet erst nach ein
#: paar Sekunden, dass sie spielt (Cast), der Zuspieler erst beim nächsten Abgleich (Spotify fragt alle 30 s).
#: Ohne diese Gnadenfrist sähe der nächste Takt eine Box, die noch nicht spielt, und beendete den Auftrag
#: gerade dann, wenn er funktioniert hat.
ANLAUF_S = 60.0
#: So lange läuft ein Auftrag höchstens (Sekunden): drei Stunden. Wer länger will, schaltet neu ein.
MAX_DAUER_S = 3 * 3600.0
#: Der Takt des Dienstes (Sekunden): so oft wird gelesen, solange es einen Auftrag gibt.
TAKT_S = 15.0
#: So viele Aufträge im ganzen Haus und je Konto.
MAX_IM_HAUS = 4
MAX_JE_KONTO = 2
#: So lange bleibt ein beendeter Auftrag in der Antwort stehen, damit die Seite den Grund zeigen kann (Sekunden).
ENDE_BLEIBT_S = 600.0

# ── Die Arten und Gründe ────────────────────────────────────────────────────

BLEIBT = "bleibt"
ZIEHT_UM = "zieht_um"
ENDET = "endet"

#: Der Satz zu jedem Grund - Hub und Seite sagen dasselbe, die Seite rechnet keinen eigenen. Kein Satz
#: nennt ein Zimmer, eine Box oder eine Person.
SAETZE: Mapping[str, str] = {
    # bleibt
    "kein_melder": "Im Zimmer gibt es keinen Bewegungsmelder - so merkt der Hub nicht, wann es leer wird.",
    "noch_da": "Im Zimmer bewegt sich noch etwas.",
    "still_unbekannt": "Der Hub weiss nicht, seit wann es im Zimmer still ist.",
    "sperre": "Die Musik ist gerade erst umgezogen.",
    "niemand": "Nirgends sonst bewegt sich etwas.",
    "mehrdeutig": "In mehreren Zimmern bewegt sich etwas - die Musik bleibt.",
    "mehrdeutig_box": "Im Zielzimmer stehen mehrere Boxen - die Musik bleibt.",
    "ziel_besetzt": "Auf der Box im Zielzimmer spielt schon etwas anderes.",
    "ruhezeit": "Wartet auf die Ruhezeit.",
    "nachtruhe": "Wartet auf die Ruhezeit.",
    # zieht um
    "bewegung": "Die Musik zieht um.",
    # endet
    "zeit": "Nach drei Stunden endet das von selbst.",
    "zu_viele": "Die Musik ist achtmal umgezogen - jetzt ist Schluss.",
    "musik_haelt_an": "Die Musik hat angehalten.",
    "kein_traeger_keiner": "Es gibt nichts mehr mitzunehmen - die Musik kommt nicht mehr vom Hub.",
    "kein_traeger_mehrdeutig": "Auf der Box spielen mehrere Zuspieler - der Hub weiss nicht, welche er mitnehmen soll.",
    "konto": "Das Konto darf das nicht mehr.",
    "box_weg": "Die Box ist nicht mehr da oder wird nicht mehr gezeigt.",
    "fehlgeschlagen": "Der Umzug hat nicht geklappt.",
    "beendet": "Beendet.",
    # Was die Seite vor dem Einschalten sagt (``box_moeglich``)
    "spielt_nichts": "Gerade spielt nichts.",
    "nicht_vom_hub": "Diese Musik hat der Hub nicht gestartet - sie lässt sich nicht mitnehmen.",
    "mehrere_zuspieler": "Mehrere Zuspieler spielen auf dieser Box.",
    "kein_zimmer": "Diese Box steht in keinem Zimmer.",
}

#: Gründe, aus denen der Dienst wartet, ohne dass die Regel es sagt (der Auftrag bleibt, der Stand nennt es).
WARTE_GRUENDE = ("ruhezeit", "nachtruhe")


@dataclass(frozen=True)
class Auftrag:
    """Was die Regel von einem Auftrag wissen muss: wo die Musik spielt, seit wann der Auftrag läuft, wann sie
    zuletzt umzog (``None``: noch nie) und wie oft."""

    raum: str
    seit: float
    letzter: float | None = None
    spruenge: int = 0


@dataclass(frozen=True)
class Urteil:
    """Was die Regel sagt: ``art`` (bleibt, zieht um, endet), der ``grund`` als Schlüsselwort und, wenn sie umzieht,
    das Ziel (Kennung der Box und Name des Zimmers)."""

    art: str
    grund: str
    ziel_box: str | None = None
    ziel_raum: str | None = None

    @property
    def satz(self) -> str:
        return SAETZE.get(self.grund, "")


def folgen(
    auftrag: Auftrag,
    belegung: Mapping[str, Raumstand],
    boxen: Mapping[str, Sequence[str]],
    jetzt: float,
    *,
    spielt: bool = True,
    traeger: str = "ok",
    besetzt: Iterable[str] = (),
    anlauf: bool = False,
) -> Urteil:
    """Zieht die Musik jetzt um, und wohin? (rein, testbar)

    ``belegung``: Zimmer → ``Raumstand`` (``raumbelegung.bewegungsstand``) - nur Zimmer, die die Person sieht.
    ``boxen``: Zimmer → die Kennungen der Boxen, die dort Ziel sein könnten (``ziel_boxen``). ``spielt``: spielt
    die Quellbox noch. ``traeger``: ``ok``, ``keiner`` oder ``mehrdeutig`` (``ton.traeger_fuer``).
    ``besetzt``: Boxen, auf denen schon etwas spielt. ``anlauf``: der letzte Sprung ist erst kurz her
    (``ANLAUF_S``): Dass die neue Box noch nicht spielt oder noch kein Zuspieler sie trägt, heisst dann «unterwegs»,
    nicht «vorbei».

    Reihenfolge: erst die Enden (Zeit, Sprünge, Musik, Träger), dann das Quellzimmer (Melder, Stille), dann die
    Sperre, dann das Ziel. Jede Grenze gilt **genau** an ihrer Zahl: 45 s Stille genügen, 44 nicht; 120 s Sperre
    genügen, 119 nicht; der achte Sprung ist der letzte; drei Stunden sind das Ende."""
    if jetzt - auftrag.seit >= MAX_DAUER_S:
        return Urteil(ENDET, "zeit")
    if auftrag.spruenge >= MAX_SPRUENGE:
        return Urteil(ENDET, "zu_viele")
    if anlauf and (not spielt or traeger != "ok"):
        return Urteil(BLEIBT, "sperre")
    if not spielt:
        return Urteil(ENDET, "musik_haelt_an")
    if traeger != "ok":
        return Urteil(ENDET, "kein_traeger_mehrdeutig" if traeger == "mehrdeutig" else "kein_traeger_keiner")

    quelle = belegung.get(auftrag.raum)
    if quelle is None:
        # Das Quellzimmer hat keinen Melder, der etwas sagt: Es lässt sich nicht erkennen, dass jemand geht.
        return Urteil(BLEIBT, "kein_melder")
    if quelle.an:
        return Urteil(BLEIBT, "noch_da")
    if quelle.still_seit is None:
        # Eine Zeit, die keiner kennt, ist keine Stille.
        return Urteil(BLEIBT, "still_unbekannt")
    if jetzt - quelle.still_seit < LEERLAUF_S:
        return Urteil(BLEIBT, "noch_da")
    if auftrag.letzter is not None and jetzt - auftrag.letzter < SPERRE_S:
        return Urteil(BLEIBT, "sperre")

    ziele = [raum for raum, stand in belegung.items() if raum != auftrag.raum and stand.an and boxen.get(raum)]
    if not ziele:
        return Urteil(BLEIBT, "niemand")
    if len(ziele) > 1:
        return Urteil(BLEIBT, "mehrdeutig")
    raum = ziele[0]
    if len(boxen[raum]) != 1:
        return Urteil(BLEIBT, "mehrdeutig_box")
    box = boxen[raum][0]
    if box in set(besetzt):
        return Urteil(BLEIBT, "ziel_besetzt")
    return Urteil(ZIEHT_UM, "bewegung", box, raum)


# ── Was in die Regel hineingeht ─────────────────────────────────────────────


def ziel_boxen(geraete: Iterable[Mapping[str, Any]]) -> dict[str, list[str]]:
    """Zimmer → Kennungen der Boxen, auf die die Musik ziehen dürfte (rein, testbar).

    Nur einzelne Lautsprecher, die erreichbar sind: Gruppen, Fernseher, Beamer und Zuspieler (Radio, Spotify)
    sind nie Ziel (``haus3dklang.ist_lautsprecher``). ``geraete`` ist die Liste, die die Person **sieht** - eine
    Box in einem Zimmer, das sie nicht sieht, steht nirgends: Die Musik zieht nie in ein Zimmer, das sie nicht
    sieht. Eine Box ohne Zimmer ist kein Ziel (``folgen`` sucht Zimmer), eine mit mehreren Zimmern zählt in
    jedem."""
    ergebnis: dict[str, list[str]] = {}
    for g in geraete:
        if not haus3dklang.ist_lautsprecher(g) or g.get("available", True) is False:
            continue
        for raum in raeume_von(g):
            ergebnis.setdefault(raum, []).append(str(g.get("id")))
    return ergebnis


def besetzte_boxen(geraete: Iterable[Mapping[str, Any]]) -> frozenset[str]:
    """Die Boxen, auf denen gerade etwas spielt (rein, testbar)."""
    return frozenset(str(g.get("id")) for g in geraete if haus3dklang.ist_lautsprecher(g) and haus3dklang.spielt(g))


def box_moeglich(box: Mapping[str, Any], traeger: str, belegung: Mapping[str, Raumstand]) -> tuple[bool, str]:
    """Lässt sich die Musik auf dieser Box der Bewegung folgen? (rein, testbar)

    Ergibt ``(ja, Grund)``; ``Grund`` ist ein Schlüssel aus ``SAETZE`` (bei «ja»: ``ok``). Die Seite bietet den
    Schalter nur, wo es geht, und sagt sonst mit einem Satz, warum nicht. ``traeger``: ``ok``, ``keiner``,
    ``mehrdeutig`` (``ton.traeger_fuer``). Ein Quellzimmer ohne Melder ist ein Nein **schon vor dem Einschalten**:
    Der Auftrag liefe sonst, ohne je etwas zu tun."""
    if not haus3dklang.ist_lautsprecher(box):
        return False, "nicht_vom_hub"
    if not haus3dklang.spielt(box):
        return False, "spielt_nichts"
    if traeger == "mehrdeutig":
        return False, "mehrere_zuspieler"
    if traeger != "ok":
        return False, "nicht_vom_hub"
    raum = box.get("room")
    if not raum:
        return False, "kein_zimmer"
    if str(raum) not in belegung:
        return False, "kein_melder"
    return True, "ok"


def ruhezeit_grund(
    ziel: Mapping[str, Any],
    ruhen: Mapping[str, Mapping[str, Any]],
    minute: int,
    nachtruhe: Mapping[str, Any] | None,
) -> str | None:
    """Darf die Musik jetzt auf diese Box ziehen? ``None``, oder der Grund, warum sie wartet (rein, testbar).

    Zwei Ruhen gelten, und keine wird umgangen:

    * **Die Ruhezeit des Zimmers** (``haus3ddurchsage.ruhe_gilt``, dieselbe wie bei der Durchsage): Ruht das
      Zielzimmer, zieht die Musik nicht ein. Wer nachts im Flur geht, soll nicht das Kinderzimmer beschallen.
    * **Der Deckel der Nachtruhe** (``ton.deckel_jetzt``): Gilt er, und die Box steht lauter als er (oder
      meldet keine Lautstärke), zieht die Musik nicht ein - ein Umzug stellt keine Lautstärke ein, und die
      Box spielte mit dem Pegel los, den sie zuletzt hatte. Steht sie ohnehin leiser, geht es.

    Der Auftrag bleibt in beiden Fällen bestehen und wartet; der Stand sagt es («wartet auf die Ruhezeit»)."""
    if any(ruhe_gilt(ruhen.get(raum), minute) for raum in raeume_von(ziel)):
        return "ruhezeit"
    deckel = ton.deckel_jetzt(dict(nachtruhe) if nachtruhe else None, minute)
    if deckel is not None:
        zustand = ziel.get("state") or {}
        pegel = zustand.get("volume") if isinstance(zustand, Mapping) else None
        if isinstance(pegel, bool) or not isinstance(pegel, (int, float)) or pegel > deckel:
            return "nachtruhe"
    return None


SATZ_RECHT_KIND = "Die Musik der Bewegung folgen lassen die Erwachsenen im Haus."
SATZ_RECHT_PROBE = "Im Testmodus bewegt sich die Musik echter Boxen nicht - das gibt es hier nicht."
SATZ_RECHT_KONTO = "Das darf dieses Konto nicht."
#: Der Satz zu einem falschen Körper der Folgenroute. Er darf **nicht** der der Start-Route sein («braucht eine Box,
#: «station» oder «playlist» …»): Der führte jemanden, der die Folgen-Route falsch ruft, zu den falschen Feldern.
SATZ_FORM = "Die Anfrage passt nicht - sie braucht eine Box und «an»: wahr oder falsch."


def folgen_recht(user: User) -> tuple[bool, str]:
    """Darf dieses Konto die Musik der Bewegung folgen lassen? Ergibt ``(ja, Satz)`` (rein, testbar).

    **Kind: nein.** Ein Kind in einem Zimmer ist genau die Bewegung, die die Musik mitnähme - und es soll nicht
    entscheiden, wohin die Musik im Haus wandert. **Probierkonto: nein**, obwohl dort sonst jede Taste «nur zum
    Schein» angenommen wird: Hier gäbe es nichts zum Schein - der Auftrag liefe als echter, und der Dienst
    bewegte nach einer Weile die Musik echter Boxen, ohne dass jemand eine Taste drückt. Besitzer, Bewohner und das
    geteilte Wandtablet dürfen; mit Raumschranke nur auf Boxen und in Zimmern, die das Konto sieht (das prüfen
    Route und Dienst an der Box, nicht diese Frage)."""
    if user.role == Role.KID:
        return False, SATZ_RECHT_KIND
    if user.sandbox:
        return False, SATZ_RECHT_PROBE
    if konto_grund(user) is not None:
        return False, SATZ_RECHT_KONTO
    return True, ""


def konto_grund(user: User | None) -> str | None:
    """Darf dieses Konto die Musik **jetzt** der Bewegung folgen lassen? ``None``, oder ``konto`` (rein, testbar).

    Jeder Sprung ist eine Handlung des Anlegers und braucht genau dessen Rechte - **jetzt**, nicht beim Anlegen.
    Das Konto muss bestehen und gerade hereindürfen (``zugangsgrund``: gesperrt, abgelaufen, ausserhalb des
    Zeitfensters), es muss steuern dürfen und darf weder ein Kind noch ein Gast noch ein Probierkonto sein. Ein
    Konto, das sich in eines davon verwandelt hat, beendet den Auftrag beim nächsten Takt."""
    if user is None or user.zugangsgrund() is not None:
        return "konto"
    if user.role in (Role.KID, Role.GUEST) or user.sandbox or not user.can(Capability.CONTROL):
        return "konto"
    return None
