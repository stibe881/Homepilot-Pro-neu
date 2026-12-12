"""Die eine Schrittfolge, auf der ein Befehl an ein Gerät läuft (Punkt 790).

Die Befehlsroute (``POST /api/entities/{id}/command``) macht der Reihe nach: Urteil (sichtbar? darf ein
Kind das? Probierkonto?), Zugriffsprotokoll, Testmodus-Abkürzung, die PIN der Alarmanlage am geteilten
Wandtablet, die Quelle des Befehls, den Sonderfall der Szenen einer Integration und zuletzt den Befehl
selbst. Bis hierher kannte nur die Route diese Folge - und wer **ohne Anfrage** handeln wollte, hätte
sie nachbauen müssen: eine zweite Kopie der Kindersperre, des Probierkontos und des Protokolls, die
irgendwann hinter dem Original zurückbleibt.

Der erste, der ohne Anfrage handelt, ist die **Musik, die der Bewegung folgt** (``haus3dfolgendienst``):
Sie zieht nach einer Weile von allein um, im Namen der Person, die sie eingeschaltet hat. Darum steht die
Folge jetzt **hier**, und die Route und der Dienst rufen dieselbe Funktion. Ein Test hält fest, dass beide
für jedes Konto und jedes Gerät dasselbe tun (``tests/test_befehlsweg.py``), und ein Quelltext-Wächter,
dass der Dienst nie selbst an die Integrationen greift.

Was die Funktion **nicht** tut: die Fähigkeit prüfen (``CONTROL``). Die Route fragt sie vorher
(``require``), der Dienst bei jedem Durchlauf in seiner Anleger-Prüfung.

Der Rest ist rein und testbar: ``protokollbefehl`` (was im Protokoll steht) und ``befehlsdaten``
(was an das Gerät geht).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from . import zugriff
from .errors import HomePilotError, UnknownEntityError, UnsupportedCommandError
from .source import as_source, user_source

if TYPE_CHECKING:
    from .hub import Hub
    from .users import User


@dataclass(frozen=True)
class Ausgang:
    """Wie ein Befehl ausging: ``status`` 200 heisst angenommen (``testmodus``: nur angenommen), jeder andere Zahl
    ist die Absage, die die Route als Statuscode weitergibt, mit dem Satz dazu."""

    status: int = 200
    satz: str = ""
    entity: Any = None
    testmodus: bool = False
    #: ``True``, wenn das **Urteil** über Sicht und Rechte den Befehl abwies (404/403), ``False`` bei jeder Absage, die
    #: erst das Gerät gab. Ein 404 hat beide Herkünfte: «die Box sieht das Konto nicht» und «der Zuspieler kennt die
    #: Kennung nicht». Wer nur den Statuscode liest (der Dienst tat es), nennt den zweiten Fall falsch «Konto».
    abgewiesen: bool = False

    @property
    def ok(self) -> bool:
        return self.status == 200


def protokollbefehl(command: str, sandbox: bool, zusatz: str = "") -> str:
    """Der Befehl, wie er im Zugriffsprotokoll steht (rein, testbar).

    Ohne Zusatz genau, was die Route immer schrieb: ``play`` oder ``play (Testmodus)``. Ein Zusatz sagt, **wer
    oder was** ihn ausgelöst hat, wenn es nicht die Hand der Person war («folgt der Bewegung»); im Testmodus
    steht beides, der Zusatz zuerst."""
    if zusatz:
        return f"{command} ({zusatz}, Testmodus)" if sandbox else f"{command} ({zusatz})"
    return f"{command} (Testmodus)" if sandbox else command


def befehlsdaten(user: User, entity: Any, data: dict[str, Any] | None) -> dict[str, Any] | None:
    """Was an das Gerät geht (rein, testbar): die Daten des Befehls, am geteilten Wandtablet mit Pflicht-PIN
    für die Alarmanlage.

    Am Wandtablet ist die PIN auch über die Kachel auf der Startseite Pflicht. Ohne das hier führte der Weg
    über den Alarm-Bildschirm durch die PIN, der kurze Weg daneben vorbei - und der kurze Weg ist der, den man
    nimmt."""
    if user.shared and entity.integration == "alarm":
        return {**(data or {}), "require_pin": True}
    return data


async def befehl_ausfuehren(
    hub: Hub,
    user: User,
    entity_id: str,
    command: str,
    data: dict[str, Any] | None,
    *,
    adresse: str | None = None,
    zusatz: str = "",
    gegen: Sequence[str] | None = None,
) -> Ausgang:
    """Einen Befehl so ausführen, wie es die Befehlsroute immer tat - mit der Rolle, den Sperren und dem Protokoll.

    Reihenfolge: ``zugriff.urteil_steuern`` (unsichtbar → 404, verboten → 403), Zugriffsprotokoll, Testmodus
    (angenommen, nicht ausgeführt), Daten (Alarm-PIN), Quelle des Befehls, Szenen-Sonderfall, Befehl. Die
    Übersetzung der Fehler in Statuscodes ist die der Route (unbekannt 404, nicht unterstützt 400, sonst 500).

    ``gegen`` gibt es für **einen** Fall: Ein Zuspieler (Radio, Spotify) steht in keinem Zimmer, eine Person mit
    Raumschranke sieht ihn nie - und doch darf sie die Musik zwischen den Boxen umziehen lassen, die sie sieht
    (so wie ``/api/media/{id}/move``: die Box, von der, und die Box, auf die). Wer den Befehl an den Zuspieler
    schickt, nennt in ``gegen`` die Boxen, auf die sich der Befehl auswirkt; geprüft wird dann **jede** davon wie
    ein Befehl an sie (sichtbar, nicht für ein Kind gesperrt, nicht im Testmodus) und der Zuspieler selbst
    nicht. Fehlt eine Box in der Registry, ist das ein 404. Ohne ``gegen`` (die Route, jeder andere Weg) gilt das
    Urteil über das Gerät, an das der Befehl geht - wie immer.
    """
    entity = hub.registry.get(entity_id)
    if gegen is None:
        urteile = [(entity, entity_id)]
    else:
        urteile = [(hub.registry.get(kennung), kennung) for kennung in gegen]
        if entity is None:
            urteile.append((None, entity_id))
    testmodus = False
    for pruef, kennung in urteile:
        urteil = zugriff.urteil_steuern(user, pruef, kennung)
        if pruef is None or urteil.art in (zugriff.UNSICHTBAR, zugriff.VERBOTEN):
            return Ausgang(status=urteil.status, satz=urteil.satz, abgewiesen=True)
        testmodus = testmodus or urteil.art == zugriff.TESTMODUS
    if entity is None:  # pragma: no cover - oben schon als unsichtbar abgewiesen
        return Ausgang(status=404, satz=zugriff.unbekannt_satz(entity_id), abgewiesen=True)
    hub.audit.record(user.name, entity, protokollbefehl(command, user.sandbox, zusatz), adresse)
    if testmodus:
        # Punkt 665 der Werkbank: Der Befehl kommt an - Rückmeldung,
        # Zugriffsprotokoll, alles wie sonst -, geht aber nie an die
        # Integration. Kein Zustand wird vorgetäuscht: Wer schaltet,
        # sieht schlicht keine Änderung an der Kachel, und genau das
        # ist der Testmodus - kein Haus, das lügt.
        return Ausgang(entity=entity, testmodus=True)
    daten = befehlsdaten(user, entity, data)
    try:
        with as_source(user_source(user.name)):
            # Szenen einer Integration (Hue) gehen über die
            # Szenen-Verwaltung: Die Bridge kann eine Szene nur
            # aufrufen, das Zurücknehmen beim zweiten Druck merkt
            # sich der Hub selbst (core/scenes.py, fremde_szene).
            if (
                command == "activate"
                and str(getattr(entity.kind, "value", entity.kind)) == "scene"
                and entity.state.get("lights")
            ):
                await hub.scenes.fremde_szene(entity)
                entity = hub.registry.get(entity_id) or entity
            else:
                entity = await hub.integrations.dispatch_command(entity_id, command, daten)
    except UnknownEntityError as err:
        return Ausgang(status=404, satz=str(err))
    except UnsupportedCommandError as err:
        return Ausgang(status=400, satz=str(err))
    except HomePilotError as err:
        return Ausgang(status=500, satz=str(err))
    return Ausgang(entity=entity)
