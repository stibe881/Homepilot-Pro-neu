"""Die Pydantic-Modelle der API - auf Modulebene, wie FastAPI sie braucht.

Herausgelöst aus server.py (Punkt 16 der Werkbank).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..core import guestpass
from ..core.szenenausgang import MAX_EXIT_ACTIONS
from ..core.users import Role


class CommandRequest(BaseModel):
    command: str
    data: dict[str, Any] = {}


class PauseRequest(BaseModel):
    seconds: float = 7200


class SnoozeRequest(BaseModel):
    """Bis wann ein Ablauf ruht - None weckt ihn sofort."""

    until: str | float | None = None


class ProbeStepRequest(BaseModel):
    """Ein einzelner Ablauf-Schritt zum Ausprobieren (Punkt 164)."""

    action: dict[str, Any]


class RestoreVersionRequest(BaseModel):
    # Der Zeitstempel ist die Kennung der Fassung (siehe editversions.py).
    at: float


class PushRegistration(BaseModel):
    token: str
    label: str = ""


class LiveActivityTokenRequest(BaseModel):
    """Ein ActivityKit-Token vom iPhone - zum Starten oder Beenden.

    Für den Start das «push-to-start»-Token des Geräts, fürs Beenden das
    Token der laufenden Aktivität (core/liveaktivitaet.py).
    """

    token: str
    label: str = ""
    # 'tuer' = Haustür-Karte, 'haus' = die generische Karte (Timer,
    # Geräte, Grill, …) - Apple stellt die Start-Tokens je Strukturtyp aus.
    typ: str = "tuer"
    # Beim Aktivitäts-Token: zu welcher Karte es gehört (livekarten.py).
    art: str = ""


class PushSnoozeRequest(BaseModel):
    """Eine Meldung noch einmal, später – der Knopf in der Mitteilung."""

    title: str
    body: str = ""
    category: str | None = None
    # Ohne Angabe gilt, was die Person eingestellt hat (spaeter.eigene_minuten).
    minutes: int | None = None


class PushQuittierenRequest(BaseModel):
    """«Passt so» aus der Mitteilung – zurückgelegte Fassungen ausreihen."""

    title: str


class ErinnerungRequest(BaseModel):
    """«Sag mir später Bescheid» zu einem Gerät."""

    minutes: int = 120


class BabysitterRequest(BaseModel):
    """Den Babysitter-Modus ein- oder ausschalten.

    ``hours`` kommt aus dem früheren Gästemodus und ist freiwillig:
    Ohne Frist läuft der Modus, bis jemand ausschaltet (der
    Babysitter-Abend), mit Frist endet er von selbst (der Besuch, an
    den danach niemand mehr denkt). Ein ``lights`` von älteren
    App-Fassungen wird stillschweigend ignoriert - das Empfangslicht
    ist zurückgebaut.
    """

    active: bool = False
    hours: float | None = None


class GiessenQuittungRequest(BaseModel):
    """Die Antwort auf die Giess-Erinnerung: «gegossen» oder «passt».

    Alles andere zählt als «gegossen» - lieber eine Erinnerung zu früh
    als ein vertrockneter Balkon (core/giessen.py, quittung).
    """

    art: str = "gegossen"


class BabysitterAllowRequest(BaseModel):
    """Einen einzelnen Ablauf für den Modus freigeben."""

    allow: bool = False


class AutomationRequest(BaseModel):
    alias: str
    trigger: list[dict[str, Any]] = []
    condition: list[dict[str, Any]] = []
    action: list[dict[str, Any]] = []
    # Was stattdessen läuft, wenn die Bedingungen nicht passen.
    otherwise: list[dict[str, Any]] = []
    enabled: bool = True
    # Was geschieht, wenn er noch läuft und erneut ausgelöst wird:
    # «single» verwirft den zweiten Auslöser, «restart» beginnt von vorn
    # (Nachlauf, siehe core/automation.py).
    mode: str = "single"
    # «all» = alle Bedingungen müssen stimmen, «any» = eine genügt.
    match: str = "all"
    # Frei gewählter Name zum Gruppieren in der App.
    category: str | None = None
    # Bis wann der Ablauf ruht: Unix-Sekunden oder ein ISO-Zeitstempel.
    # Anders als «enabled: false» meldet er sich von selbst zurück.
    quiet_until: float | str | None = None
    # Frühestens wieder nach so vielen Sekunden – gegen den zuckenden
    # Melder im Wind, der aus einer Durchsage zwanzig macht.
    cooldown: float = 0
    # Nachts (22–8 Uhr, oder die zwei Stunden unten) keine Nachricht und
    # keine Durchsage; der Rest des Ablaufs läuft weiter.
    quiet_night: bool = False
    # Eigene Stunden statt 22-8 (Punkt 379). None heisst: die Vorgabe.
    quiet_from: int | None = None
    quiet_to: int | None = None
    # Restzeit anzeigen: «geht in 12 Min aus» an Kachel, Raumkarte und
    # im «Lichter an»-Blatt (core/abschaltung.py).
    countdown: bool = False
    # Bis wann der Ablauf überhaupt gilt (Punkt 464): «YYYY-MM-DD», der
    # Tag selbst zählt noch. Danach schaltet der Hub ihn aus und lässt
    # ihn stehen - nicht dasselbe wie `quiet_until`, das eine Pause ist.
    valid_until: str | None = None
    # In welcher Reihenfolge er drankommt, wenn mehrere gleichzeitig
    # dran sind (Punkt 466). Kleiner zuerst, 0 heisst «egal».
    order: int = 0


class SceneRequest(BaseModel):
    name: str
    icon: str = "sparkles-outline"
    actions: list[dict[str, Any]] = []
    room: str | None = None
    # Auf der Startseite als Schnellaktion anzeigen.
    on_start: bool = False
    # Frei gewählter Name zum Gruppieren in der App.
    category: str | None = None
    # Übergangszeit in Sekunden: Helligkeiten werden angefahren statt
    # gesetzt – Lichtwecker, Einschlaflicht.
    transition: int = 0
    # Bleibt die Szene aktiv (Knopf leuchtet, zweiter Druck nimmt zurück)?
    # Aus für Handlungen wie «Alles aus», die keinen Zustand herstellen.
    toggles: bool = True
    # Nach so vielen Sekunden nimmt sich die Szene von selbst zurück
    # (0 = nie). Wirkt nur zusammen mit toggles.
    auto_off: int = 0
    # Was der zweite Druck tut (Punkt 791): «restore» stellt den Zustand
    # von vorher her, «off» schaltet alles aus, was die Szene eingeschaltet
    # hat. Ein anderer Wert ist ein Fehler (422) - beim Laden alter Daten
    # gilt still «restore», bei der Eingabe nicht. Ältere Clients kennen
    # das Feld nicht und senden es nicht: Es fehlt, also «restore».
    exit_mode: Literal["restore", "off"] = "restore"
    # «Danach»: Schritte nach dem Rückweg beziehungsweise dem Aus, dieselbe
    # Form wie actions. Beides wirkt nur zusammen mit toggles.
    exit_actions: list[dict[str, Any]] = Field(default_factory=list, max_length=MAX_EXIT_ACTIONS)


class HomeRequest(BaseModel):
    """Der Hausstandort, von der aktuellen Position übernommen."""

    latitude: float
    longitude: float
    # Wie weit «zuhause» reicht. Ein Bauernhof braucht mehr als eine
    # Wohnung im Block.
    radius: float | None = None


class PlaceRequest(BaseModel):
    """Ein Ort, den jemand in der App anlegt - meist ein Laden.

    Die Koordinaten kommen von der aktuellen Position: Wer davorsteht,
    drückt einen Knopf. Abgetippte Koordinaten liegen zu oft daneben, und
    ein Ort, der 300 m danebenliegt, meldet sich nie.
    """

    name: str
    latitude: float
    longitude: float
    radius: float | None = None
    # Beim Verschieben eines bestehenden Ortes: seine Kennung. Ohne
    # Angabe entsteht sie aus dem Namen.
    id: str | None = None


class RaumNameRequest(BaseModel):
    """Der neue Name eines Zimmers (Punkt 495 der Werkbank)."""

    name: str


class PushPrefsRequest(BaseModel):
    """Abbestellte Nachrichtenarten eines Benutzers."""

    muted: list[str] = []
    # Für welches Gerät (Punkt 471) - leer heisst «für mich, überall».
    # Der Token, nicht der Anzeigename: Der ändert sich, der Token nicht.
    token: str = ""
    # Wie lange «Später» in der Mitteilung heisst; None lässt es, wie es ist.
    snooze_minutes: int | None = None


class PushStufeRequest(BaseModel):
    """Die Dringlichkeit einer Kategorie ändern - fürs ganze Haus."""

    category: str
    stufe: str


class PushTestmodusRequest(BaseModel):
    """Testmodus einer Kategorie ein- oder ausschalten (Punkt 712).

    Wer die einzige Empfängerin wird, ist immer die angemeldete Person
    selbst (aus dem Token) - nicht Teil der Anfrage, sonst liesse sich
    darüber jemand anderes zur Testperson machen.
    """

    category: str
    an: bool


class PushGruppeRequest(BaseModel):
    """Eine Empfängergruppe (push.gruppen_lesen)."""

    name: str
    members: list[str] = []


class PushGruppenRequest(BaseModel):
    """Alle Empfängergruppen auf einmal - die Liste ist klein."""

    groups: list[PushGruppeRequest] = []


class PushRuhezeitRequest(BaseModel):
    """Die Nacht einer Person: von wann bis wann nichts brummt.

    Ganze Stunden, weil man seine Nachtruhe in ganzen Stunden denkt -
    «ab 22:15» wäre eine Genauigkeit, die niemand braucht und die den
    Einsteller doppelt so gross macht.
    """

    enabled: bool = False
    von: int = 22
    bis: int = 7
    # An welchen Wochentagen sie gilt (0 = Montag), leer = alle
    # (Punkt 479 der Werkbank). Samstagmorgen ist nicht Dienstagmorgen.
    tage: list[int] = []
    # Für welches Gerät (Punkt 471) - leer heisst «für mich, überall».
    # Der Token, nicht der Anzeigename: Der ändert sich, der Token nicht.
    token: str = ""


class PushStillRequest(BaseModel):
    """Eine Kategorie auf Zeit stillstellen (0 hebt es wieder auf)."""

    category: str
    stunden: float = 24.0


class BatteryPrefsRequest(BaseModel):
    """Erinnerungsstunde und Schwelle der Batteriewarnung (Punkt 258)."""

    hour: int | None = None
    threshold: int | None = None


class VoucherPrefsRequest(BaseModel):
    """Erinnerungsstufen der Gutscheine in Tagen vor dem Verfall (Punkt 264)."""

    first_days: int | None = None
    second_days: int | None = None


class NotifyRuleRequest(BaseModel):
    """Änderung an einer eingebauten Wächter-Nachricht (Abläufe → Push)."""

    enabled: bool = True
    params: dict[str, float] = {}


class LaundryRequest(BaseModel):
    """Welcher Kontakt als Türe der Waschküche zählt.

    ``None`` heisst nicht «keine», sondern «wieder raten»: Der Hub sucht
    dann selbst nach einem Kontakt im passenden Raum.
    """

    door: str | None = None


class GrillZielRequest(BaseModel):
    """Das Kerntemperatur-Ziel eines Fühlers (Punkt 554).

    `ziel: null` nimmt es wieder weg - «kein Ziel» ist ein gültiger
    Wunsch, und ein Feld weglassen hiesse hier «lass, wie es ist».
    """

    #: Der Grill, an dem der Fühler steckt.
    entity_id: str
    #: Welcher Fühler: 1 bis 4.
    nummer: int
    #: In der Einheit des Grills - er meldet sie selbst mit.
    ziel: float | None = None


class CoverGuardRequest(BaseModel):
    """Worauf die Wächter-Regeln sehen und was sie anfassen.

    `None` lässt die jeweilige Auswahl unangetastet; eine leere Liste
    heisst «alle» - das ist die Vorgabe, mit der die Wächter auch ohne
    jede Einstellung wirken (core/storenwaechter.py).

    `storm` und `heat` sind Storen, `temp` und `humidity` die Fühler,
    auf die der Hitze-Hinweis hört (Punkt 540).
    """

    #: Temperaturfühler, die im Mittel für «drinnen» stehen.
    temp: list[str] | None = None
    #: Feuchtefühler - ohne Auswahl steht keine Feuchte in der Nachricht.
    humidity: list[str] | None = None
    storm: list[str] | None = None
    heat: list[str] | None = None


class DoorbellSpeaker(BaseModel):
    """Eine gewählte Box - mit ihrer eigenen Lautstärke und Zeitspanne.

    Beides gehört je Box und nicht ins Haus: Die Küchenbox steht neben
    dem Esstisch und darf leise sein, im Keller hört man sonst nichts;
    und die Box im Kinderzimmer soll abends nicht mehr losgehen, während
    die im Flur immer darf.
    """

    id: str
    volume: int | None = None
    #: Von wann bis wann es auf dieser Box klingelt («07:00»). Über
    #: Mitternacht hinweg gilt die Spanne umgekehrt - siehe
    #: core/klingelton.py, in_spanne.
    from_: str | None = Field(default=None, alias="from")
    to: str | None = None

    model_config = ConfigDict(populate_by_name=True)


class DoorbellSoundRequest(BaseModel):
    """Welcher Klingelton auf welchen Boxen spielt, wenn es klingelt.

    Anders als bei den Storen darüber heisst eine leere Liste hier nicht
    «alle», sondern «keine» - siehe Kopf von core/klingelton.py.

    ``speakers`` nimmt beide Formen: blosse Kennungen wie früher (dann
    gelten die Vorgaben) oder Einträge mit Lautstärke und Zeitspanne.
    Eine ältere App darf weiter schreiben, ohne dabei Einstellungen zu
    löschen, die sie gar nicht kennt.
    """

    sound: str | None = None
    speakers: list[DoorbellSpeaker | str] | None = None
    # Nachts (Punkt 518): {mode: normal|leise|still, from, to} in Stunden.
    night: dict[str, Any] | None = None
    # Die Ansage nach dem Ton (Punkt 519) - an/aus und der Satz.
    announce: bool | None = None
    announce_text: str | None = None


class DoorbellSoundTestRequest(BaseModel):
    """Die Testtaste: Ton und Boxen anhören, bevor sie gespeichert werden.

    Beides optional - ohne Angabe gilt die schon gespeicherte Wahl.
    """

    sound: str | None = None
    speakers: list[str] | None = None


class GoodNightRequest(BaseModel):
    """Einstellungen des Gute-Nacht-Knopfs."""

    night_lights: list[str] = []
    arm_alarm: bool = False


class UndoRecordRequest(BaseModel):
    """Den Rückweg zu einem grossen Griff hinterlegen – vor dem Schalten."""

    title: str = "Griff"
    entity_ids: list[str] = []
    command: str = "turn_off"


class VoucherRequest(BaseModel):
    """Ein WLAN-Gutschein fürs Captive Portal."""

    hours: float = 24
    note: str = ""


class TimerRequest(BaseModel):
    """Ein Küchen-Timer: Minuten und was danach gesagt wird."""

    minutes: float
    text: str = ""


class RecipeImportRequest(BaseModel):
    """Eine Rezeptseite, aus der das Rezept gelesen werden soll."""

    url: str


class BroadcastRequest(BaseModel):
    """Eine Durchsage an die Lautsprecher im Haus."""

    text: str
    # Leer = alle Cast-Boxen; sonst nur die genannten.
    speakers: list[str] = []
    # Lautstärke in Prozent für die Durchsage (None = so lassen).
    volume: int | None = None
    # «Trotzdem senden»: die Ruhezeit eines Zimmers übergehen (Punkt 788).
    # Nur Besitzer und Bewohner dürfen; für alle anderen gilt sie weiter.
    ruhe_uebergehen: bool = False


class SpeakerRequest(BaseModel):
    """Eine gefundene Box, die in die Konfiguration soll."""

    name: str
    host: str
    # Gruppen laufen auf der Adresse einer ihrer Boxen, mit eigenem Port.
    port: int = 8009


class UserRequest(BaseModel):
    name: str
    role: str = Role.RESIDENT
    token: str | None = None
    # Initialpasswort für die Anmeldung mit Name und Passwort. Wer es
    # bekommt, muss beim ersten Anmelden ein eigenes setzen - das hier
    # kennt ja der Verwalter. Leer heisst: nur Token (wie bisher).
    password: str | None = None
    allow: list[str] = []
    # Freigegebene Bereiche für Gäste (Schlüssel aus GUEST_FEATURES).
    features: list[str] = []
    expires: str | None = None
    hours: dict[str, str] = {}
    # Nur an diesen Wochentagen (0 = Montag); leer heisst alle Tage.
    # Für den wiederkehrenden Gast: «jeden Donnerstag 8-12».
    days: list[int] = []
    # Kinder-Ansicht: nur diese Räume, als grosse Knöpfe.
    simple_rooms: list[str] = []
    # Rechte je Raum: leer = ganzes Haus, sonst nur diese Räume. Anders
    # als simple_rooms eine Schranke und keine Ansicht (core/users.py).
    rooms: list[str] = []
    # Gemeinschaftsgerät (Wandtablet, Küchendisplay) statt einer Person.
    shared: bool = False


class SelfNameRequest(BaseModel):
    # Der neue Name des angemeldeten Benutzers - Profil und
    # Benutzerverwaltung zeigen denselben.
    name: str


class UserUpdateRequest(BaseModel):
    enabled: bool | None = None
    features: list[str] | None = None
    # Ablaufdatum als "JJJJ-MM-TT"; leerer Text hebt es auf.
    expires: str | None = None
    # Zeitfenster {"from": "07:00", "to": "20:00"}; leer hebt es auf.
    hours: dict[str, str] | None = None
    # Wochentage (0 = Montag); leere Liste heisst wieder alle Tage.
    days: list[int] | None = None
    # Kinder-Ansicht an/aus bzw. Räume ändern; leere Liste hebt sie auf.
    simple_rooms: list[str] | None = None
    # Rechte je Raum; leere Liste gibt das ganze Haus wieder frei.
    rooms: list[str] | None = None
    # Gemeinschaftsgerät statt Person – siehe core/users.py.
    shared: bool | None = None
    # Testmodus (Punkt 665): Befehle kommen an, erreichen aber nie die
    # Integration – siehe core/users.py.
    sandbox: bool | None = None
    # Passwort vor den persönlichen Bereichen; leerer Text nimmt es weg.
    # Nur setzbar, nie lesbar – zurück kommt bloss 'area_locked'.
    area_password: str | None = None
    # Rolle: besitzer, bewohner oder gast. Nur der Besitzer darf das, und
    # der letzte Besitzer kommt aus seiner Rolle nicht heraus.
    role: str | None = None
    # Neues Initialpasswort («Passwort zurücksetzen» durch den Verwalter):
    # Beim nächsten Anmelden muss wieder ein eigenes her. Leerer Text
    # nimmt den Passwort-Zugang ganz weg.
    password: str | None = None


class PasswortWechselRequest(BaseModel):
    """Der Benutzer tauscht sein (Initial-)Passwort gegen ein eigenes."""

    old: str
    new: str


class AreaUnlockRequest(BaseModel):
    """Das Passwort vor den persönlichen Bereichen."""

    password: str = ""


class TemplateRequest(BaseModel):
    """Eine eigene Ablauf-Vorlage sichern.

    `draft` ist der Entwurf, wie ihn der Editor der App führt - der Hub
    reicht ihn unverändert durch und kennt seine Form nicht.
    """

    id: str | None = None
    draft: dict[str, Any] = {}
    icon: str = "flash-outline"


class TemplateHideRequest(BaseModel):
    """Eine eingebaute Vorlage ausblenden (oder wieder zeigen)."""

    label: str
    on: bool = True


class ConflictAckRequest(BaseModel):
    """Einen gegensätzlichen Ablauf abhaken - oder das rückgängig machen."""

    key: str
    on: bool = True


class LoginRequest(BaseModel):
    """Anmeldung mit E-Mail und Passwort."""

    email: str
    password: str
    # Name des Geräts – damit man in der Sitzungsliste sieht, welches
    # Telefon das war.
    label: str = ""


class PasswordRequest(BaseModel):
    """Passwort setzen mit dem Ticket aus der Einladungs-E-Mail."""

    access_token: str
    password: str


class RecoverRequest(BaseModel):
    email: str


class UpdateTriggerRequest(BaseModel):
    """Was der Update-Knopf mitschickt. Auf Modulebene, wie alle Modelle
    hier - lokal definiert hielte FastAPI den Body für Query-Parameter."""

    # Zusätzlich einen iOS-Build auf den EAS-Servern anstossen. Kostet
    # Bauminuten im Kontingent und erzeugt eine TestFlight-Fassung -
    # deshalb eine bewusste Wahl in der App, nie die Vorgabe.
    ios: bool = False


class EmailRequest(BaseModel):
    """Anmelde-Adresse eines Benutzers setzen (leer = löschen)."""

    email: str | None = None


class PositionRequest(BaseModel):
    """Wo ein Telefon gerade ist – der ganze Zustand, keine Flanke.

    Die Bauart, auf die es ankommt: `GeofenceRequest` meldet «ich habe
    eine Grenze gekreuzt», und eine verlorene Meldung ist für immer weg.
    Hier kommt die Position, und der Hub rechnet selbst. Damit heilt die
    nächste beliebige Meldung jeden vorigen Verlust.
    """

    latitude: float
    longitude: float
    # Streuung in Metern. Ein Fix mit 400 m Streuung sagt über eine
    # 150-m-Zone nichts, und «weg» ist keine harmlose Antwort - daran
    # hängen Alarmanlage und «alles aus». Ohne Angabe wird die Messung
    # für bare Münze genommen, wie es die alten Melder erwarten.
    accuracy: float = 0.0
    # Ohne Zone gilt der Name des angemeldeten Benutzers.
    zone: str | None = None
    battery: int | None = None
    # Zeitpunkt der Messung in Sekunden seit 1970, nicht des Empfangs.
    # Das Telefon hebt auf, was es nicht loswurde; ohne diese Angabe legt
    # sich eine nachgereichte Messung über eine neuere.
    at: float | None = None


class GeofenceRequest(BaseModel):
    """Ortswechsel eines Telefons: enter/leave (oder home/away)."""

    event: str
    # Ohne Zone gilt der Name des angemeldeten Benutzers.
    zone: str | None = None
    # Welcher Ort betreten oder verlassen wurde («home», «schule»).
    # Ohne Angabe «home» - so melden die alten Kurzbefehle weiter.
    place: str | None = None
    # Akkustand des Telefons in Prozent, wenn der Melder ihn kennt. Die
    # häufigste Ursache für eine tote Ortung ist ein leeres Telefon, und
    # das kündigt sich an.
    battery: int | None = None


class PassTarget(BaseModel):
    entity_id: str
    command: str = "unlatch"


class PassRequest(BaseModel):
    """Ein Einmal-Link: ein bis mehrere Türen, wenige Minuten.

    Mehrere, weil im Mehrfamilienhaus ein Paket beides braucht – Haustüre
    und Wohnungstüre. Die alte Form mit einem einzelnen Gerät bleibt
    gültig, damit bestehende Kurzbefehle weiterlaufen.
    """

    targets: list[PassTarget] | None = None
    entity_id: str | None = None
    command: str = "unlatch"
    minutes: int = guestpass.DEFAULT_MINUTES
    # Festes Fenster statt «ab jetzt für N Minuten» – ISO-Zeitpunkte mit
    # Zone, so wie sie das Telefon kennt. Ohne beides zählen die Minuten.
    starts: str | None = None
    ends: str | None = None
    label: str = ""

    def wanted(self) -> list[PassTarget]:
        if self.targets:
            return self.targets
        if self.entity_id:
            return [PassTarget(entity_id=self.entity_id, command=self.command)]
        return []


def moment(text: str | None) -> float:
    """ISO-Zeitpunkt aus der App in Unix-Zeit (rein, testbar).

    Die App schickt die Zone mit ("2026-08-21T09:00:00+02:00"). Fehlt sie
    trotzdem, gilt die Zeit des Hubs – der steht im selben Haus wie die
    Türe, das ist die vernünftigere Annahme als UTC.
    """
    if not text:
        return 0.0
    try:
        stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as err:
        raise ValueError(f"Unlesbarer Zeitpunkt: {text}") from err
    if stamp.tzinfo is None:
        stamp = stamp.astimezone()
    return stamp.timestamp()


class LightGroupRequest(BaseModel):
    """Mehrere Lampen zu einer Leuchte zusammenfassen."""

    name: str
    members: list[str]
    # light (Standard) oder switch.
    kind: str = "light"
    # Sollen die Einzelnen aus Räumen, Suche und Zählung verschwinden?
    # Standard ja - das ist der Fall, für den es die Zusammenfassung gibt.
    hide_members: bool = True


class PrefsRequest(BaseModel):
    prefs: dict[str, Any]


class GrundrissBildRequest(BaseModel):
    """Das Wohnungsbild als data-URI (JPEG/PNG/WebP, siehe core/bilder.py)."""

    image: str


class GrundrissPunkteRequest(BaseModel):
    """Alle Geräte-Punkte des Grundrisses - geprüft in core/grundriss.py."""

    punkte: list[dict[str, Any]] = []


# Obergrenze der persönlichen Einstellungen je Benutzer - genug für viele
# Reihenfolgen, zu wenig, um die Datendatei zu fluten.
PREFS_BYTES = 32_768

# Dasselbe für die haushaltsweiten Einstellungen. Grosszügiger, weil dort
# die Reihenfolgen aller Ansichten zusammenkommen - aber immer noch eine
# Grenze: Was hier landet, ist eine Handvoll Listen von Kennungen, keine
# Ablage für Beliebiges.
HOUSE_PREFS_BYTES = 131_072


class ConfigRequest(BaseModel):
    content: str


class ConfigEditRequest(BaseModel):
    """Eine gezielte Änderung an der Konfiguration – gerechnet, nicht gespeichert.

    Der Hub gibt den geänderten Text zurück; gespeichert wird er wie jede
    Änderung über PUT /api/config. So gibt es genau einen Speicherweg mit
    Prüfung, Verlauf und Neustart – die Bedienoberfläche ist bloss eine
    andere Art, den Text zu erzeugen.
    """

    content: str
    # Entweder einen Bereich ersetzen …
    start: int | None = None
    end: int | None = None
    text: str | None = None
    # … oder einen einzelnen Wert setzen (path leer = nichts tun).
    path: list[str] = []
    # Null nimmt den Wert zurück; Zahlen und Wahrheitswerte bleiben, was
    # sie sind.
    value: str | int | float | bool | None = None
    # Ausdrücklich löschen – sonst wäre «value: null» nicht von «nicht
    # mitgeschickt» zu unterscheiden.
    remove: bool = False
    # … oder einen Bereich aus- bzw. wieder einkommentieren: der übliche
    # Weg, eine Anbindung vorübergehend stillzulegen.
    enabled: bool | None = None


class RoomRequest(BaseModel):
    #: Der Standort - wo das Gerät steht. Null nimmt es aus allen Zimmern.
    room: str | None = None
    #: Alle Zimmer, für die es zählt (Punkt 539). Fehlt das Feld, gilt
    #: allein `room` - so schreibt eine ältere App weiter, ohne dass sie
    #: dabei eine Mehrfachzuordnung löscht, die sie gar nicht kennt.
    rooms: list[str] | None = None


class AlarmArmRequest(BaseModel):
    mode: str
    # Trotz offener Fenster scharf schalten – bewusste Entscheidung des
    # Benutzers, nachdem ihm gesagt wurde, was offen ist.
    force: bool = False
    # Nur diese Zone (Punkt 398 der Werkbank) - leer/fehlend heisst das
    # ganze Haus, wie bisher.
    zone: str | None = None


class AlarmDisarmRequest(BaseModel):
    """Entschärfen – mit PIN, falls eine gesetzt ist."""

    pin: str = ""


class AlarmPinRequest(BaseModel):
    """PIN fürs Entschärfen setzen; leer = entfernen.

    Punkt 399 der Werkbank: je Person. Ohne ``user`` gilt die eigene -
    das ist der Regelfall (Selbstverwaltung). Eine fremde zu setzen
    braucht die Benutzerverwaltung, siehe die Route.
    """

    pin: str = ""
    user: str | None = None


class AlarmZwangPinRequest(BaseModel):
    """Die Zwangs-PIN setzen oder entfernen (Punkt 400)."""

    pin: str = ""
    user: str | None = None


class AlarmWartungRequest(BaseModel):
    """Den Wartungsmodus starten (Punkt 489 der Werkbank).

    Fensterputzen, Handwerker, Umzugstag: Alles steht offen, und die
    einzige Antwort darauf war «ganz unscharf» - danach blieb sie es.
    """

    # Stunden; geklemmt in core/alarmpflege.py statt hier abgelehnt.
    stunden: float = 3.0


class AlarmUrteilRequest(BaseModel):
    """War das echt? (Punkt 490 der Werkbank)

    «echt», «fehlalarm» oder «test» - mehr braucht es nicht. Wer mehr
    Abstufungen anbietet, bekommt Antworten, die niemand auswertet.
    """

    urteil: str


class AlarmSensorTestRequest(BaseModel):
    mode: str


class MetaRequest(BaseModel):
    """Anzeigename, Favorit oder Gruppe – nur gesetzte Felder ändern sich."""

    name: str | None = None
    favorite: bool | None = None
    group: str | None = None
    #: Nur für Szenen einer Integration: Bleibt sie aktiv (zweiter Druck
    #: nimmt zurück) oder löst sie nur aus? Siehe core/scenes.py.
    scene_toggles: bool | None = None
    #: Nur für Klimafühler: Zählt der Wert nur für seinen Raum - also
    #: nicht in der Kopfzeile, der Raumübersicht und den Hitze-Hinweisen?
    room_only: bool | None = None
    #: Nur für Fenster- und Türkontakte: «window» oder «door». Homematic
    #: meldet beides als `contact`; hier steht, was der Raumkopf sagen
    #: soll. None heisst «raten» (Geräteklasse, sonst Name).
    contact_kind: str | None = None
    #: Nur für Batteriegeräte: welche Batterie drinsteckt («CR2032»,
    #: «AAA», …; watchrules.BATTERIETYPEN). None heisst «unbekannt».
    battery_type: str | None = None
    #: Nur für Fernseher und Spielkonsole (has_screen, Punkt 646): bis zu
    #: zwei Szenen, die unten an der Fernbedienung stehen. None heisst
    #: unverändert, eine leere Liste räumt die Auswahl weg - siehe
    #: core/entity.py, remote_scenes_lesen.
    remote_scenes: list[str] | None = None
    #: Nur für Licht und Schalter (Punkt 757): was das Gerät wirklich
    #: ist - «drucker», «ventilator», … (core/geraeteart.ARTEN). None
    #: heisst «wie die Integration es meldet».
    device_art: str | None = None


class EinladungRequest(BaseModel):
    """Einladung mit Link und Passwort statt Token im Chat.

    Das Passwort reist auf einem anderen Weg als der Link – darum steht
    es hier und wird nie gespeichert, nur sein Abdruck.
    """

    password: str = ""
    minutes: int | None = None


class MeldungRequest(BaseModel):
    """Ein Schalter auf der Seite «Familie und Freunde».

    Einer je Anfrage, nicht die ganze Karte: Zwei offene Telefone würden
    sich sonst gegenseitig überschreiben, und wer gerade den Akku
    abgestellt hat, bekäme ihn vom Tablet nebenan zurück.
    """

    key: str
    enabled: bool


class VerbindungGeraet(BaseModel):
    """Eine Cast-Box für die Verbindungen-Seite - eintragen oder entfernen."""

    host: str
    name: str = ""
    # Gruppen laufen auf der Adresse einer ihrer Boxen, mit eigenem Port.
    port: int = 8009


class VerbindungRequest(BaseModel):
    """Eine Änderung an einer Dienst-Verbindung (Kalender, Spotify, Google Home).

    Alles optional: Geschickt wird nur, was sich ändern soll. Welche
    Felder zu welchem Dienst gehören, entscheidet die Route - ein
    `calendar_ids` an Spotify ist ein Fehler, kein stilles Nichts.
    """

    enabled: bool | None = None
    # Kalender: die Mail-Adressen der Kalender und der Erinnerungs-Vorlauf.
    calendar_ids: list[str] | None = None
    remind_minutes: int | None = None
    # Kalender und Spotify: die Zugangsdaten der Entwickler-Konsole. Sie
    # landen in der secrets.env neben der config.yaml - zurück zur App
    # geht nur, OB sie gesetzt sind, nie der Wert.
    client_id: str | None = None
    client_secret: str | None = None
    # Google Home: eine Box eintragen oder entfernen.
    geraet_hinzu: VerbindungGeraet | None = None
    geraet_weg: VerbindungGeraet | None = None


class AnmeldungRequest(BaseModel):
    """Der zweite Schritt der Browser-Anmeldung eines Dienstes.

    `antwort` ist, was aus der Adresszeile des Browsers kommt - die ganze
    Redirect-Adresse oder nur der Code daraus. Der Hub fischt den Code
    heraus und tauscht ihn selbst gegen das Token; das Geheimnis dazu
    bleibt bei ihm.
    """

    antwort: str


class RaumbildRequest(BaseModel):
    """Das Foto eines Zimmers, als data-URI.

    Als Text und nicht als Datei-Upload: Die App hat das Bild nach dem
    Verkleinern ohnehin als Base64 in der Hand (siehe RecipeBook), und ein
    zweiter Weg mit multipart bringt nichts als eine zweite Fehlerquelle.
    """

    image: str


class PersonenbildRequest(BaseModel):
    """Das Foto einer Person, als data-URI (Punkt 415) - dieselbe Form wie
    beim Zimmerfoto, aus demselben Grund."""

    image: str
