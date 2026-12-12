"""3D-Haus: der Dienst hinter der Oberfläche (Punkt 782 der Werkbank).

Die 3D-Oberfläche (NeonPlan 3D) redet mit ihrem Backend in Befehlen wie
``neonplan3d/building/save``. Dieser Dienst beantwortet sie: Er führt den
einen Plan des Hauses, seine Bilder und seine Wiederherstellungspunkte,
und er hält die Kennungen im Plan nach, wenn ein Gerät seine Art
wechselt. Was ein Plan ist und was der Hub antwortet, ohne etwas zu tun,
steht rein in core/haus3dplan.py; wo es liegt, in core/haus3dablage.py.

Wer etwas darf, entscheidet die Route und sagt es hier mit ``admin`` -
der Dienst setzt es durch, er verlässt sich nicht darauf, dass die
Oberfläche den Editor ausblendet.

Sieben Dinge, die man der Datei nicht ansieht:

- **Eine Sperre um alles Schreibende.** Zwischen «stimmt die Revision
  noch?» und dem fertigen Schreiben liegt ein ``await`` (geschrieben wird
  in einem Thread). Ohne Sperre bestünden zwei Tablets, die gleichzeitig
  speichern, beide die Prüfung, bekämen dieselbe neue Revision, und eines
  überschriebe das andere still - genau der Fall, für den es
  ``stale_plan`` gibt.
- **``stop()`` schreibt nichts.** Nach «Sicherung zurückspielen» liegen
  die zurückgelegten Dateien im Ordner, und eine Sekunde später hält der
  Hub an. Schriebe der Dienst dabei seinen Stand aus dem Speicher, wäre
  die Sicherung gleich wieder überschrieben.
- **Abwesenheit löscht nie aus dem Kennbuch.** Eine Integration, die
  beim Start nicht hochkommt oder neu geladen wird, nimmt ihre Geräte
  für Minuten weg. Vergässe der Dienst dabei ihre Kennungen, wüsste er
  beim Wiederkommen nicht mehr, welche im Plan steht.
- **Verglichen wird nur mit gesetztem ``registry.meta_provider``.** Ohne
  ihn rechnet die Registry die Art eines Geräts ohne die Wahl aus der
  App («Was ist das?») - der Plan zöge hin und beim nächsten Start
  wieder zurück.
- **Ein umbenannter Raum zieht nicht sofort um.** Die Umbenennen-Route
  ändert die Raumliste des laufenden Hubs nicht; der neue Name gilt erst
  nach der Änderung der config.yaml und einem Neustart. Zöge der Plan
  vorher um, zeigten seine Räume bis dahin ins Leere. Also wird
  vorgemerkt und beim Start nachgesehen.
- **Was von aussen kommt, wird auf die heutigen Kennungen gerichtet.**
  Nach einem Artwechsel steht im Kennbuch die neue Kennung, im Plan zieht
  sie der Dienst nach - aber der Entwurf eines offenen Editors, eine
  Sicherung von davor oder ein Punkt aus der Zeit nach einem
  zurückgespielten Archiv trägt noch die alte, und kein Vergleich fände
  das je wieder. Darum richtet ``_ablegen`` jeden Plan, bevor er liegt
  (``alte_kennungen``).
- **Der Bus wartet nie auf die Platte.** ``EventBus.publish`` wartet
  jeden Zuhörer ab. Zöge der Zuhörer hier selbst um, kehrte
  ``registry.add`` erst zurück, wenn das Kennbuch geschrieben ist - und
  eine Integration, die ein Gerät anmeldet, stünde so lange. Der Umzug
  läuft deshalb als eigene Aufgabe (wie ``_auf_zustand`` im
  Beamerdienst); ``abwarten()`` sagt, wann sie fertig ist.

Jeder schreibende Ruf hinterlässt eine Zeile ``haus3d ereignis=…`` im
Log - wer, was, welche Revision.
"""

from __future__ import annotations

import asyncio
import copy
import logging
import time
import uuid
from collections.abc import Awaitable, Callable, Coroutine, Iterable, Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from . import haus3d, haus3dablage, haus3dbildschirm, haus3ddurchsage, haus3dplan
from .haus3dablage import Ablage, Punkt
from .haus3dfolgendienst import Folgendienst
from .haus3dklangdienst import Gruppenstand
from .haus3dplan import HAUPTPLAN, PlanFehler
from .users import Capability, User

if TYPE_CHECKING:
    from .hub import Hub

log = logging.getLogger(__name__)

T = TypeVar("T")

#: So heisst das Ereignis auf dem Bus, Nutzlast ``{"plan": "main",
#: "revision": n}``. Die Route reicht es an jedes offene 3D-Haus weiter.
EREIGNIS = "haus3d_changed"

# Mehr vorgemerkte Raum-Umbenennungen hebt der Dienst nicht auf. Eine
# Vormerkung wird nur fällig, wenn jemand die config.yaml nachzieht - tut
# es niemand, bliebe sie für immer liegen.
_MAX_RAEUME_OFFEN = 50

# Wie oft ein Vergleich nachsieht, ob das Gerät währenddessen schon wieder
# gewechselt hat. Wer so schnell hin und her tippt, dass es länger dauert,
# bekommt den Rest bei der nächsten Zustandsmeldung.
_MAX_RUNDEN = 5

_N = "neonplan3d/"


def darf_zeichnen(user: User) -> bool:
    """Darf diese Person den Plan ändern? (rein, testbar)

    Wer Geräte einrichten darf - und kein Probierkonto. Diese zweite
    Bedingung gibt es bei anderen Schreibrouten nicht: Dort erreicht ein
    Befehl im Testmodus bloss kein Gerät. Hier gäbe es nichts, was man
    «nur zum Schein» tun könnte - ein gespeicherter Plan ist gespeichert.

    Die Route fragt damit für ``admin`` und für ``hass.user.is_admin``,
    damit die Oberfläche den Editor genau dann zeigt, wenn er auch
    speichern darf.
    """
    return user.can(Capability.EDIT_DEVICES) and not user.sandbox


def alte_kennungen(kennbuch: Mapping[str, str]) -> dict[str, str]:
    """Welche Kennungen ein Plan von aussen noch tragen kann - und wie sie heute heissen (rein, testbar).

    Die Kennung eines Geräts trägt vorn seine Art; der Teil hinter dem Punkt
    bleibt für ein Gerät in jeder Art derselbe (``haus3d.objektteil``).
    Zieht der Dienst einen Plan nach einem Artwechsel um, steht im Kennbuch
    die neue Kennung - aber was später von aussen kommt, kann die alte noch
    tragen: der Entwurf eines offenen Editors nach ``stale_plan``, die
    Sicherung der Oberfläche von vor dem Wechsel, ein Punkt, der nach
    «Sicherung zurückspielen» im Ordner liegen blieb. Kein Vergleich findet
    danach je wieder einen Unterschied (Buch und Gerät stimmen überein), die
    Platzierung zeigte für immer auf ein Gerät, das es nicht gibt.

    Zu jedem Gerät im Kennbuch (Hub-Kennung → Kennung im Plan) werden hier
    die Kennungen in jeder **anderen** Domäne gebildet und auf die heutige
    abgebildet. Ausgelassen wird, was nicht eindeutig wäre: eine Variante,
    die selbst die heutige Kennung eines Geräts ist, und eine, die zu zwei
    Geräten gehörte (zwei Hub-Kennungen, die gesäubert zusammenfallen).
    Einträge, deren Kennung nicht aus ihrer Hub-Kennung entstand, sagen
    nichts darüber, wie das Gerät anderswo hiesse.
    """
    domaenen = set(haus3d.ARTEN.values())
    heutige = set(kennbuch.values())
    wechsel: dict[str, str] = {}
    mehrdeutig: set[str] = set()
    for hub_id, heute in kennbuch.items():
        domaene, punkt, objekt = heute.partition(".")
        if not punkt or objekt != haus3d.objektteil(hub_id):
            continue
        for andere in domaenen - {domaene}:
            alt = f"{andere}.{objekt}"
            if alt in heutige:
                continue
            if wechsel.setdefault(alt, heute) != heute:
                mehrdeutig.add(alt)
    return {alt: neu for alt, neu in wechsel.items() if alt not in mehrdeutig}


def _abholen(aufgabe: asyncio.Future[Any]) -> None:
    """Das Ergebnis einer Aufgabe abholen, auf die niemand mehr wartet -
    sonst meldet asyncio eine «nie abgeholte Ausnahme»."""
    if not aufgabe.cancelled():
        aufgabe.exception()


class Haus3dDienst:
    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        self._ablage = Ablage(haus3dablage.ordner(hub.config.data_file))
        self._sperre = asyncio.Lock()
        # Die Uhr, austauschbar: Die Tests zum Abstand der
        # Wiederherstellungspunkte sollen nicht zehn Minuten warten.
        self.uhr: Callable[[], float] = time.time
        self._geladen = False
        self._revision = 0
        self._building: dict[str, Any] = haus3dplan.leerer_plan()
        # Wiederherstellungspunkte ohne ihre Pläne, älteste zuerst.
        self._verlauf: list[Punkt] = []
        # Hub-Kennung → die HA-Kennung, die im Plan steht.
        self._kennbuch: dict[str, str] = {}
        # Alter Raumname → neuer, bis die Raumliste es bestätigt.
        self._raeume_offen: dict[str, str] = {}
        # Was die Bildschirm-Ebene zeigt (Punkt 787), roh von der Platte - geprüft
        # wird beim Lesen (``bildschirme_lesen``), nie vertraut.
        self._bildschirme_roh: Any = None
        # Mit welcher Art ein Gerät zuletzt verglichen wurde - damit nicht
        # jede Zustandsmeldung im Haus eine Kennung ausrechnet.
        self._arten: dict[str, Any] = {}
        self._abmelden: list[Callable[[], None]] = []
        # Die Mitglieder der Cast-Gruppen für die Linien des Klangs (Punkt 789): im
        # Hintergrund gelesen, nie in einer Anfrage (core/haus3dklangdienst.py).
        self.klang = Gruppenstand(hub)
        # Die Aufträge «Musik folgt der Bewegung» (Punkt 790): nur im Speicher, mit eigenem Takt, der nur
        # läuft, solange es einen gibt. Die Uhr ist die dieses Dienstes: Wer sie ersetzt, ersetzt beide.
        self.folgen = Folgendienst(hub, uhr=lambda: self.uhr())
        # Was gerade schreibt oder darauf wartet - ``stop()`` und
        # ``abwarten()`` warten darauf.
        self._laufend: set[asyncio.Future[Any]] = set()
        # Geräte, deren Vergleich schon ansteht: Ein neues Gerät meldet
        # seinen Zustand oft mehrmals, bevor die Sperre frei wird.
        self._anstehend: set[str] = set()
        self._befehle: dict[str, Callable[[dict[str, Any], str], Awaitable[Any]]] = {
            _N + "building/get": self._plan_holen,
            _N + "building/save": self._plan_speichern,
            _N + "image/get": self._bild_holen,
            _N + "image/set": self._bild_ablegen,
            _N + "image/delete": self._bild_entfernen,
            _N + "history/list": self._verlauf_liste,
            _N + "history/snapshot": self._verlauf_punkt,
            _N + "history/restore": self._verlauf_zurueck,
            _N + "backup/export": self._sicherung_ausgeben,
            _N + "backup/import": self._sicherung_einspielen,
            _N + "plans/list": self._plaene,
        }

    # ── Start und Halt ─────────────────────────────────────────────────

    async def start(self) -> None:
        """Lesen, was da liegt, aufräumen, und Kennungen nachziehen.

        Im Hub **nach** den Integrationen gerufen: Erst dann gibt es die
        Geräte, mit denen verglichen wird, und die Raumliste, an der eine
        vorgemerkte Umbenennung fällig wird. Und **vor** den Abläufen,
        weil das Lesen die Ereignisschleife freigibt (siehe core/hub.py).
        """
        # Eine Sperre gehört der Ereignisschleife, in der zuerst jemand an
        # ihr warten musste. Ein Hub, der in einem Test zweimal läuft,
        # bekäme sonst die aus der ersten Runde.
        if not self._sperre.locked():
            self._sperre = asyncio.Lock()
        # Zuerst zuhören, dann vergleichen. Was während des Lesens
        # dazukommt, steht beim Vergleich unten schon in der Registry; was
        # während des Vergleichs dazukommt, stösst seinen eigenen an, und
        # der wartet an der Sperre.
        if not self._abmelden:
            self._abmelden = [
                self.hub.bus.subscribe("entity_added", self._auf_geraet),
                self.hub.bus.subscribe("state_changed", self._auf_geraet),
            ]
        melden: int | None = None
        async with self._sperre:
            geladen = await self._laden()
            # Was ein Absturz mitten im Schreiben liegen liess. Auch wenn
            # sich nicht alles lesen liess: Eine Zwischendatei nennt
            # niemand, und sie läge sonst in jeder Sicherung.
            reste = await asyncio.to_thread(self._ablage.reste_wegraeumen)
            if reste:
                log.info("haus3d ereignis=reste_aufgeraeumt anzahl=%d", reste)
            if geladen.vollstaendig:
                behalten = haus3dplan.bild_ids(self._building)
                for punkt in self._verlauf:
                    behalten |= punkt.bilder
                # Auch was der zur Seite gelegte Plan nennt: Er liegt da,
                # damit ihn jemand richten kann - und käme sonst ohne
                # seine Bilder zurück.
                behalten |= geladen.bilder_beiseite
                entfernt = await asyncio.to_thread(self._ablage.aufraeumen, behalten, self.uhr())
                if entfernt:
                    log.info("haus3d ereignis=bilder_aufgeraeumt anzahl=%d", entfernt)
            revision = await self._raeume_nachziehen()
            melden = revision if revision is not None else melden
            if self.hub.registry.meta_provider is not None:
                revision = await self._abgleichen_bis_ruhe(
                    [entity.id for entity in self.hub.registry.all()]
                )
                melden = revision if revision is not None else melden
        if melden is not None:
            await self._melden(melden)

    async def stop(self) -> None:
        """Nicht mehr zuhören - und **nichts** schreiben (siehe oben)."""
        for abmelden in self._abmelden:
            abmelden()
        self._abmelden = []
        await self.klang.stop()
        # Ein Neustart des Hubs beendet jeden Auftrag «Musik folgt der Bewegung»: Er wartet auf den Takt.
        await self.folgen.stop()
        # Was gerade schreibt, schreibt zu Ende; Neues kommt keines dazu.
        if self._laufend:
            await asyncio.wait(set(self._laufend), timeout=5)
        # Wer danach noch fragt, bekommt, was auf der Platte liegt - nicht,
        # was dieser Lauf im Speicher hatte.
        self._geladen = False

    async def abwarten(self) -> None:
        """Warten, bis nichts mehr schreibt und kein Umzug mehr ansteht.

        Die Kennungen zieht der Dienst im Hintergrund nach (siehe oben).
        Wer danach etwas voraussetzt - ein Test, ein Prüfwerkzeug -,
        wartet hier; die Oberfläche braucht es nicht, sie bekommt
        ``haus3d_changed``.
        """
        while self._laufend:
            await asyncio.wait(set(self._laufend))

    async def _laden(self) -> haus3dablage.Geladen:
        try:
            geladen = await asyncio.to_thread(self._ablage.laden)
        except OSError as err:
            # Nicht als leeres Haus weitermachen: Die erste Speicherung
            # überschriebe sonst einen Plan, der bloss gerade nicht zu
            # lesen war.
            log.error("haus3d ereignis=lesefehler fehler=%s", err)
            raise PlanFehler(
                "not_loaded", "Der Hub kann das 3D-Haus gerade nicht von der Platte lesen."
            ) from err
        self._revision = geladen.revision
        self._building = geladen.building
        self._verlauf = list(geladen.verlauf)
        self._kennbuch = dict(geladen.kennbuch)
        self._raeume_offen = dict(geladen.raeume_offen)
        self._bildschirme_roh = await asyncio.to_thread(self._ablage.bildschirme_lesen)
        self._arten = {}
        self._geladen = True
        return geladen

    async def _sicher_geladen(self) -> None:
        """Für den Ruf vor ``start()``: Sonst gälte ein leeres Haus, und die
        erste Speicherung überschriebe das auf der Platte."""
        if self._geladen:
            return
        async with self._sperre:
            if not self._geladen:
                await self._laden()

    # ── Werkzeug ───────────────────────────────────────────────────────

    async def _geschuetzt(self, ablauf: Coroutine[Any, Any, T]) -> T:
        """Einen schreibenden Ablauf zu Ende führen, auch wenn der Aufrufer
        abbricht.

        Wird eine Anfrage mitten im Schreiben abgebrochen, liefe der
        Thread weiter, während die Sperre schon wieder frei wäre - der
        nächste Schreiber träfe auf eine halb fertige Speicherung, und im
        Speicher stünde ein anderer Stand als auf der Platte.
        """
        aufgabe = asyncio.ensure_future(ablauf)
        self._laufend.add(aufgabe)
        aufgabe.add_done_callback(self._laufend.discard)
        try:
            return await asyncio.shield(aufgabe)
        except asyncio.CancelledError:
            if not aufgabe.done():
                aufgabe.add_done_callback(_abholen)
            raise

    async def _auf_platte(self, schritt: Callable[..., T], *args: Any) -> T:
        """Einen Schritt der Ablage im Thread ausführen. Scheitert er an der
        Platte, sagt es die Oberfläche - ein Plan, der nur im Speicher
        steht, wäre beim nächsten Neustart weg."""
        try:
            return await asyncio.to_thread(schritt, *args)
        except OSError as err:
            log.error("haus3d ereignis=schreibfehler fehler=%s", err)
            raise PlanFehler(
                "write_failed", "Der Hub konnte das nicht ablegen - die Platte nimmt nichts an."
            ) from err

    async def _melden(self, revision: int) -> None:
        await self.hub.bus.publish(EREIGNIS, {"plan": HAUPTPLAN, "revision": revision})

    @staticmethod
    def _nur_hauptplan(msg: dict[str, Any]) -> None:
        """Die Oberfläche lässt ``plan`` für den Hauptplan weg. Nennt sie
        einen anderen, gibt es ihn hier nicht (Entscheid 6)."""
        plan = msg.get("plan")
        if plan is not None and plan != HAUPTPLAN:
            raise PlanFehler("not_found", "Diesen Plan gibt es nicht - HomePilot führt nur einen.")

    # ── Der Eingang ────────────────────────────────────────────────────

    async def ruf(self, msg: dict[str, Any], *, admin: bool, benutzer: str) -> Any:
        """Einen ``callWS``-Aufruf der Oberfläche beantworten.

        Gibt zurück, was die Oberfläche als Ergebnis bekommt, oder wirft
        ``PlanFehler(code, message)``. ``admin`` sagt, ob der Rufende
        zeichnen darf (``darf_zeichnen``), ``benutzer`` steht im Log.
        """
        if not isinstance(msg, dict):
            raise PlanFehler("invalid_format", "Die Anfrage muss ein Objekt sein.")
        befehl = msg.get("type")
        if not isinstance(befehl, str) or not befehl:
            raise PlanFehler("invalid_format", "Der Anfrage fehlt der Befehl.")
        if befehl in haus3dplan.FESTE_ANTWORTEN:
            # Eine Kopie: Füllte ein Aufrufer die Liste der Packs in der
            # Antwort, stünde sie sonst für alle gefüllt in der Vorlage.
            return copy.deepcopy(haus3dplan.FESTE_ANTWORTEN[befehl])
        absage = haus3dplan.ABSAGEN.get(befehl)
        if absage is not None:
            raise PlanFehler(*absage)
        behandler = self._befehle.get(befehl)
        if behandler is None:
            # Den Namen des Befehls als Meldung, wie die Vorschau des
            # Originals: Auf diesen Code hin fragt die Oberfläche nicht
            # wieder. Gekürzt, weil der Name von aussen kommt.
            raise PlanFehler("unknown_command", befehl[:120])
        if befehl in haus3dplan.NUR_ADMIN and not admin:
            log.warning(
                "haus3d ereignis=abgelehnt grund=kein_recht benutzer=%s befehl=%s",
                benutzer,
                befehl,
            )
            raise PlanFehler("unauthorized", haus3dplan.SATZ_KEIN_RECHT)
        await self._sicher_geladen()
        return await behandler(msg, benutzer)

    def stand_plan(self) -> dict[str, Any]:
        """Für die Route: welche Revision gilt, und ist schon etwas gezeichnet?"""
        return {
            "revision": self._revision,
            "leer": not haus3dplan.hat_stockwerke(self._building),
        }

    def plan_lesen(self) -> tuple[int, dict[str, Any]]:
        """Die Revision und der Plan, wie sie jetzt gelten - nur zum Lesen (Punkt 786).

        Für die Routen, die aus dem Plan etwas **ableiten** (der Kamerablick
        rechnet Sichtfelder): Sie sollen den Plan nicht über ``_building``
        anfassen, und sie dürfen ihn nicht verändern. Gibt den Plan selbst
        zurück, keine Kopie - eine Kopie je Anfrage wäre für Dutzende
        Zuschauer alle paar Sekunden vergeudet; wer ihn verändert, bricht
        die Zusage, und ein Test sieht nach."""
        return self._revision, self._building

    # ── Bildschirme (Punkt 787) ────────────────────────────────────────

    def bildschirme_lesen(self) -> dict[str, dict[str, Any]]:
        """Was die Bildschirm-Ebene auf jedem Fernseher und Monitor zeigen soll - nur zum Lesen.

        Je Möbel des Plans, das eine Bildfläche hat (``tv_wall``, ``tv_board``, ``desk``),
        die Einstellung, wenn jemand eine gesetzt hat; **nach der Prüfung**, die
        auch das Speichern macht - die Datei kann aus einer Sicherung stammen.
        Eine Kopie je Aufruf: Wer sie verändert, ändert nichts am Dienst."""
        moebel = {m["id"]: m["art"] for m in haus3dbildschirm.bildschirm_moebel(self._building)}
        return haus3dbildschirm.gespeichert_lesen(self._bildschirme_roh, moebel)

    async def bildschirme_setzen(
        self,
        roh: Any,
        *,
        admin: bool,
        benutzer: str,
        kamera_ok: Callable[[str], bool] | None = None,
        fuehler_ok: Callable[[str], bool] | None = None,
    ) -> dict[str, dict[str, Any]]:
        """Die Einstellung der Bildschirm-Ebene setzen: genannte Bildschirme ersetzen ihre
        bisherige Einstellung, ``None`` setzt zurück, die übrigen bleiben.

        ``admin`` sagt die Route (Geräte einrichten, kein Probierkonto) - wie beim Plan
        setzt der Dienst es durch und verlässt sich nicht darauf, dass die Seite die
        Knöpfe ausblendet. Wirft ``ValueError`` mit einem deutschen Satz, wenn die
        Einstellung nicht passt (die Route macht daraus 422), und ``PlanFehler`` ohne
        Recht oder bei Plattenfehler. ``kamera_ok`` und ``fuehler_ok`` fragen, ob es die
        gewählte Kamera und die gewählten Fühler für den Einrichtenden gibt (die Route
        reicht sie herein; der Dienst kennt die Geräte nicht). Unter derselben Sperre
        wie der Plan: Zwischen dem Lesen des bisherigen Stands und dem Schreiben darf
        kein zweiter Aufruf dazwischenkommen - er läse denselben Stand, und einer der
        beiden schriebe die Änderung des anderen weg; und der Plan, gegen den geprüft
        wird, bleibt bis zum Schreiben der, der er war."""
        if not admin:
            raise PlanFehler("unauthorized", haus3dplan.SATZ_KEIN_RECHT)
        await self._sicher_geladen()
        return await self._geschuetzt(self._bildschirme_ablauf(roh, benutzer, kamera_ok, fuehler_ok))

    async def _bildschirme_ablauf(
        self,
        roh: Any,
        benutzer: str,
        kamera_ok: Callable[[str], bool] | None,
        fuehler_ok: Callable[[str], bool] | None,
    ) -> dict[str, dict[str, Any]]:
        async with self._sperre:
            moebel = {m["id"]: m["art"] for m in haus3dbildschirm.bildschirm_moebel(self._building)}
            bisher = haus3dbildschirm.gespeichert_lesen(self._bildschirme_roh, moebel)
            neu = haus3dbildschirm.einstellung_pruefen(
                roh, moebel, bisher, kamera_ok=kamera_ok, fuehler_ok=fuehler_ok
            )
            inhalt = {"bildschirme": neu}
            await self._auf_platte(self._ablage.bildschirme_schreiben, inhalt)
            self._bildschirme_roh = inhalt
            # Keine Namen, keine Titel, keine Kameras im Log: nur wer und wie viele.
            log.info("haus3d ereignis=bildschirme_gesetzt wer=%s anzahl=%d", benutzer, len(neu))
            return neu

    # ── Durchsage (Punkt 788) ──────────────────────────────────────────

    #: Wo in der Datendatei die Ruhezeiten, der Verlauf (ohne Text) und der
    #: Schalter «Kinder dürfen Durchsagen machen» liegen. Haushaltsangaben,
    #: nicht persönlich - die persönlichen Sätze stehen in den Einstellungen
    #: der Person (``durchsageRaeume``), nicht hier.
    DURCHSAGE_RUHE = "haus3d_durchsage_ruhe"
    DURCHSAGE_VERLAUF = "haus3d_durchsage_verlauf"
    DURCHSAGE_EINSTELLUNG = "haus3d_durchsage_einstellung"

    def etagen_lesen(self, raumnamen: Iterable[str]) -> list[dict[str, Any]]:
        """Die Etagen des Plans mit den Zimmern des Hubs darin - nur zum Lesen.

        Für die Durchsage: Der Hub kennt sonst keine Etagen. ``raumnamen`` sind die
        Zimmer, die die Person sehen darf; was sie nicht sieht, steht in keiner
        Etage (``haus3ddurchsage.etagen``). Der Plan selbst wird nicht herausgegeben."""
        return haus3ddurchsage.etagen(self._building, raumnamen)

    def durchsage_ruhe_lesen(self) -> dict[str, dict[str, Any]]:
        """Die Ruhezeiten je Zimmer, wie sie jetzt gelten (Zimmer → ``an``/``von``/``bis``)."""
        return haus3ddurchsage.ruhe_aus_zeilen(self.hub.data.get(self.DURCHSAGE_RUHE))

    def durchsage_ruhe_setzen(self, raum: str, eintrag: dict[str, Any] | None) -> None:
        """Die Ruhezeit eines Zimmers setzen; ``None`` nimmt sie weg.

        Die Prüfung (wer, welches Zimmer, welche Zeit) macht die Route - hier wird nur
        gespeichert."""
        ruhen = self.durchsage_ruhe_lesen()
        if eintrag is None:
            ruhen.pop(raum, None)
        else:
            ruhen[raum] = eintrag
        self.hub.data.set(self.DURCHSAGE_RUHE, haus3ddurchsage.ruhe_zu_zeilen(ruhen))

    def durchsage_verlauf_lesen(self, user: str) -> list[dict[str, Any]]:
        """Die eigenen Zeilen, neueste zuerst - ohne Text, nie die der anderen."""
        return haus3ddurchsage.verlauf_von(
            self.hub.data.get(self.DURCHSAGE_VERLAUF), user, self.uhr()
        )

    def durchsage_verlauf_anfuegen(self, user: str, ziel_text: str) -> None:
        """«Gesendet an X um …» festhalten. Kein Text, kein Zimmer ausser dem Zieltext."""
        zeilen = haus3ddurchsage.verlauf_anfuegen(
            self.hub.data.get(self.DURCHSAGE_VERLAUF), user, ziel_text, self.uhr()
        )
        self.hub.data.set(self.DURCHSAGE_VERLAUF, zeilen)

    def durchsage_verlauf_loeschen(self, user: str) -> None:
        """Den eigenen Verlauf sofort löschen - die Zeilen der anderen bleiben."""
        self.hub.data.set(
            self.DURCHSAGE_VERLAUF,
            haus3ddurchsage.verlauf_ohne(self.hub.data.get(self.DURCHSAGE_VERLAUF), user),
        )

    def durchsage_ruhende(self, boxen: Iterable[Any]) -> set[str]:
        """Welche dieser Boxen ruhen gerade? Für die alten Wege (Durchsage-Kachel,
        Abläufe), die keine Zimmer kennen. Ohne eingerichtete Ruhezeit leer - dann
        bleibt alles wie vor Punkt 788."""
        ruhen = self.durchsage_ruhe_lesen()
        if not ruhen:
            return set()
        return haus3ddurchsage.ruhende_boxen(
            [box.as_dict() for box in boxen], ruhen, haus3ddurchsage.minute_von(self.uhr())
        )

    def durchsage_kinder_erlaubt(self) -> bool:
        """Dürfen Kinder durchsagen? Standard: nein - der Besitzer schaltet es ein."""
        for zeile in self.hub.data.get(self.DURCHSAGE_EINSTELLUNG):
            if isinstance(zeile, dict):
                return zeile.get("kinder") is True
        return False

    def durchsage_kinder_setzen(self, erlaubt: bool) -> None:
        self.hub.data.set(self.DURCHSAGE_EINSTELLUNG, [{"kinder": bool(erlaubt)}])

    def _durchsage_raeume_umziehen(self, umbenannt: Mapping[str, str]) -> None:
        """Die Ruhezeiten folgen einem umbenannten Zimmer.

        Sie hängen am Namen: Ohne das gälte die Nachtruhe des Kinderzimmers nach dem
        Umbenennen nicht mehr - still, und nachts. Die persönlichen Sätze je Zimmer
        folgen nicht (sie stehen in den Einstellungen jeder Person und gehen bei einem
        neuen Namen schlicht leer aus)."""
        ruhen = self.durchsage_ruhe_lesen()
        geaendert = False
        for alt, neu in umbenannt.items():
            if alt in ruhen and neu not in ruhen:
                ruhen[neu] = ruhen.pop(alt)
                geaendert = True
        if geaendert:
            self.hub.data.set(self.DURCHSAGE_RUHE, haus3ddurchsage.ruhe_zu_zeilen(ruhen))

    # ── Plan ───────────────────────────────────────────────────────────

    async def _plan_holen(self, msg: dict[str, Any], benutzer: str) -> dict[str, Any]:
        self._nur_hauptplan(msg)
        # Ohne ``version``: Die Oberfläche vergleicht das Feld mit ihrer
        # eigenen Fassung und verlangt bei jedem Unterschied einen
        # Neustart von Home Assistant. Fehlt es, vergleicht sie nicht.
        return {"building": self._building, "revision": self._revision, "plan": HAUPTPLAN}

    @staticmethod
    def _basis(msg: dict[str, Any]) -> int | None:
        """Die Revision, auf der die Änderung entstand - oder ``None``.

        Zwei Speicherwege der Oberfläche (aus der 3D-Ansicht) schicken
        keine; die werden wie im Original ungeprüft angenommen.
        """
        roh = msg.get("base_revision")
        if roh is None:
            return None
        if isinstance(roh, bool) or not isinstance(roh, (int, float)):
            raise PlanFehler("invalid_format", "Die Revision muss eine Zahl sein.")
        if isinstance(roh, float) and not roh.is_integer():
            raise PlanFehler("invalid_format", "Die Revision muss eine ganze Zahl sein.")
        return int(roh)

    async def _plan_speichern(self, msg: dict[str, Any], benutzer: str) -> dict[str, Any]:
        self._nur_hauptplan(msg)
        building = haus3dplan.pruefen(msg.get("building"))
        basis = self._basis(msg)
        return await self._geschuetzt(self._speichern_ablauf(building, basis, benutzer))

    async def _speichern_ablauf(
        self, building: dict[str, Any], basis: int | None, benutzer: str
    ) -> dict[str, Any]:
        async with self._sperre:
            if basis is not None and basis != self._revision:
                log.info(
                    "haus3d ereignis=veraltet benutzer=%s basis=%d stand=%d",
                    benutzer,
                    basis,
                    self._revision,
                )
                raise PlanFehler(
                    "stale_plan",
                    "Der Plan wurde inzwischen woanders gespeichert "
                    f"(Revision {self._revision}).",
                )
            revision = await self._ablegen(building)
            floors, rooms, furniture = haus3dplan.kennzahlen(building)
            log.info(
                "haus3d ereignis=gespeichert benutzer=%s revision=%d stockwerke=%d "
                "raeume=%d moebel=%d",
                benutzer,
                revision,
                floors,
                rooms,
                furniture,
            )
        await self._melden(revision)
        return {"revision": revision}

    async def _ablegen(self, building: dict[str, Any]) -> int:
        """Den Plan ersetzen. **Unter der Sperre** gerufen.

        Der Stand davor wird zum Wiederherstellungspunkt, wenn der letzte
        älter als zehn Minuten ist und schon etwas gezeichnet war - so
        hinterlässt eine lange Sitzung eine Spur, ohne jeden Strich zu
        sichern.
        """
        # Was von aussen kommt, kann die Kennung von vor einem Artwechsel
        # noch tragen (siehe ``alte_kennungen``). Hier, an der einen Stelle,
        # durch die Speichern, Zurückholen und Einspielen gehen - und vor
        # der Revision, damit auch die Prüfung der Basis davor bleibt.
        building = self._auf_heutige_kennungen(building)
        # Hochgezählt wird gleich nach der Prüfung des Aufrufers, ohne ein
        # ``await`` dazwischen; gültig wird die neue Zahl aber erst
        # zusammen mit dem neuen Plan, wenn er auf der Platte liegt. Wer
        # währenddessen liest, bekommt nie die neue Zahl zum alten Plan.
        revision = self._revision + 1
        jetzt = self.uhr()
        letzter = self._verlauf[-1].saved_at if self._verlauf else 0.0
        if haus3dplan.hat_stockwerke(self._building) and jetzt - letzter > haus3dplan.VERLAUF_ABSTAND:
            try:
                await self._punkt_anlegen(jetzt)
            except PlanFehler:
                # Der Punkt ist die Zugabe, der Plan die Sache: Scheitert
                # die Zugabe, wird trotzdem gespeichert.
                log.warning("haus3d ereignis=punkt_fehlt grund=schreibfehler")
        await self._auf_platte(self._ablage.plan_ablegen, revision, building)
        self._building, self._revision = building, revision
        return revision

    def _auf_heutige_kennungen(self, building: dict[str, Any]) -> dict[str, Any]:
        """Jede Kennung im Plan, die bloss die alte eines Geräts im Kennbuch
        ist, durch die heutige ersetzen. Gibt es nichts zu richten, kommt
        derselbe Plan zurück - unveränderte Äste werden nie kopiert."""
        wechsel = alte_kennungen(self._kennbuch)
        if not wechsel:
            return building
        gerichtet: dict[str, Any]
        gerichtet, stellen = haus3dplan.umziehen(building, wechsel, {})
        if stellen:
            log.info("haus3d ereignis=kennungen_gerichtet stellen=%d", stellen)
        return gerichtet

    # ── Bilder ─────────────────────────────────────────────────────────

    async def _bild_holen(self, msg: dict[str, Any], benutzer: str) -> dict[str, Any]:
        image_id = msg.get("image_id")
        data = None
        if haus3dplan.bild_id_gueltig(image_id):
            data = await asyncio.to_thread(self._ablage.bild_lesen, image_id)
        if data is None:
            raise PlanFehler("not_found", "Dieses Bild gibt es nicht.")
        return {"data": data}

    async def _bild_ablegen(self, msg: dict[str, Any], benutzer: str) -> None:
        image_id, data = msg.get("image_id"), msg.get("data")
        haus3dplan.bild_pruefen(image_id, data)
        await self._geschuetzt(self._bild_ablegen_ablauf(str(image_id), str(data), benutzer))

    async def _bild_ablegen_ablauf(self, image_id: str, data: str, benutzer: str) -> None:
        async with self._sperre:
            haus3dplan.platz_pruefen(self._ablage.bilder(), image_id, len(data))
            await self._auf_platte(self._ablage.bild_schreiben, image_id, data)
        log.info(
            "haus3d ereignis=bild_abgelegt benutzer=%s bild=%s zeichen=%d",
            benutzer,
            image_id,
            len(data),
        )

    async def _bild_entfernen(self, msg: dict[str, Any], benutzer: str) -> None:
        self._nur_hauptplan(msg)
        image_id = msg.get("image_id")
        if not haus3dplan.bild_id_gueltig(image_id):
            raise PlanFehler("invalid_format", "Die Kennung des Bildes ist ungültig.")
        await self._geschuetzt(self._bild_entfernen_ablauf(image_id, benutzer))

    async def _bild_entfernen_ablauf(self, image_id: str, benutzer: str) -> None:
        async with self._sperre:
            # Wie das Original ein Bild behält, das ein anderer Plan noch
            # zeigt: Hier sind die anderen Pläne die
            # Wiederherstellungspunkte.
            if any(image_id in punkt.bilder for punkt in self._verlauf):
                log.info(
                    "haus3d ereignis=bild_bleibt grund=wiederherstellungspunkt "
                    "benutzer=%s bild=%s",
                    benutzer,
                    image_id,
                )
                return
            weg = await self._auf_platte(self._ablage.bild_loeschen, image_id)
        log.info(
            "haus3d ereignis=bild_entfernt benutzer=%s bild=%s gab_es=%s",
            benutzer,
            image_id,
            "ja" if weg else "nein",
        )

    # ── Wiederherstellungspunkte ───────────────────────────────────────

    async def _punkt_anlegen(self, jetzt: float) -> Punkt:
        """Den jetzigen Stand als Punkt festhalten. **Unter der Sperre.**"""
        punkt_id = uuid.uuid4().hex[:12]
        await self._auf_platte(
            self._ablage.punkt_schreiben,
            {
                "id": punkt_id,
                "revision": self._revision,
                "saved_at": jetzt,
                "building": self._building,
            },
        )
        punkt = haus3dablage.punkt_fuer(punkt_id, self._revision, jetzt, self._building)
        self._verlauf.append(punkt)
        ueberzaehlig = self._verlauf[: -haus3dplan.MAX_VERLAUF]
        self._verlauf = self._verlauf[-haus3dplan.MAX_VERLAUF :]
        for alt in ueberzaehlig:
            await asyncio.to_thread(self._ablage.punkt_loeschen, alt.id)
        return punkt

    async def _verlauf_liste(self, msg: dict[str, Any], benutzer: str) -> dict[str, Any]:
        self._nur_hauptplan(msg)
        return {"snapshots": [punkt.as_dict() for punkt in reversed(self._verlauf)]}

    async def _verlauf_punkt(self, msg: dict[str, Any], benutzer: str) -> None:
        self._nur_hauptplan(msg)
        await self._geschuetzt(self._verlauf_punkt_ablauf(benutzer))

    async def _verlauf_punkt_ablauf(self, benutzer: str) -> None:
        async with self._sperre:
            punkt = await self._punkt_anlegen(self.uhr())
        log.info(
            "haus3d ereignis=punkt_angelegt benutzer=%s punkt=%s revision=%d",
            benutzer,
            punkt.id,
            punkt.revision,
        )

    async def _verlauf_zurueck(self, msg: dict[str, Any], benutzer: str) -> dict[str, Any]:
        self._nur_hauptplan(msg)
        punkt_id = msg.get("snapshot_id")
        if not haus3dplan.bild_id_gueltig(punkt_id):
            raise PlanFehler("not_found", "Diesen Wiederherstellungspunkt gibt es nicht.")
        return await self._geschuetzt(self._verlauf_zurueck_ablauf(punkt_id, benutzer))

    async def _verlauf_zurueck_ablauf(self, punkt_id: str, benutzer: str) -> dict[str, Any]:
        async with self._sperre:
            building = None
            if any(punkt.id == punkt_id for punkt in self._verlauf):
                building = await asyncio.to_thread(self._ablage.punkt_lesen, punkt_id)
            if building is None:
                raise PlanFehler(
                    "not_found", "Diesen Wiederherstellungspunkt gibt es nicht (mehr)."
                )
            # Zuerst den jetzigen Stand sichern: Wer den falschen Punkt
            # erwischt, kommt so wieder zurück. Gelesen ist der alte Plan
            # da schon - der neue Punkt kann ihn aus der Liste drängen.
            await self._punkt_anlegen(self.uhr())
            revision = await self._ablegen(building)
            log.info(
                "haus3d ereignis=zurueckgeholt benutzer=%s punkt=%s revision=%d",
                benutzer,
                punkt_id,
                revision,
            )
        await self._melden(revision)
        return {"revision": revision}

    # ── Sicherung ──────────────────────────────────────────────────────

    async def _sicherung_ausgeben(self, msg: dict[str, Any], benutzer: str) -> dict[str, Any]:
        log.info(
            "haus3d ereignis=sicherung_ausgegeben benutzer=%s revision=%d",
            benutzer,
            self._revision,
        )
        return haus3dplan.sicherung(self._building)

    async def _sicherung_einspielen(self, msg: dict[str, Any], benutzer: str) -> dict[str, Any]:
        building = haus3dplan.pruefen(msg.get("building"))
        # ``main`` (Name, Symbol und Lage des Hauptplans) wird nicht
        # ausgewertet: In dieser Fassung gibt es nichts, wo es stünde.
        uebergangen = haus3dplan.uebergangen(msg)
        # Ein Zusatz nur der Brücke (der Knopf unter dem leeren Haus): «nur
        # wenn noch nichts gezeichnet ist». Die mitgelieferte Oberfläche sendet
        # das Feld nie - ihr «Komplett-Backup wiederherstellen» ersetzt das
        # Haus wie bisher, auch ein volles.
        nur_wenn_leer = msg.get("nur_wenn_leer")
        if nur_wenn_leer is not None and not isinstance(nur_wenn_leer, bool):
            raise PlanFehler("invalid_format", "«nur_wenn_leer» muss wahr oder falsch sein.")
        return await self._geschuetzt(
            self._sicherung_einspielen_ablauf(
                building, uebergangen, benutzer, nur_wenn_leer=nur_wenn_leer is True
            )
        )

    async def _sicherung_einspielen_ablauf(
        self,
        building: dict[str, Any],
        uebergangen: list[dict[str, str]],
        benutzer: str,
        *,
        nur_wenn_leer: bool = False,
    ) -> dict[str, Any]:
        async with self._sperre:
            # Hier und nicht in der Brücke: Zwischen ihrer letzten Frage nach
            # dem Plan und dem Einspielen vergeht die Zeit einer Anfrage, und
            # ein anderes Gerät kann darin zeichnen. Unter der Sperre des
            # Dienstes gibt es dieses Fenster nicht - und es wird nichts
            # geändert, auch kein Wiederherstellungspunkt angelegt.
            if nur_wenn_leer and not haus3dplan.ist_leer(self._building):
                log.info("haus3d ereignis=einspielen_abgelehnt grund=belegt benutzer=%s", benutzer)
                raise PlanFehler(haus3dplan.CODE_BELEGT, haus3dplan.SATZ_BELEGT)
            # Immer ein Punkt davor, auch wenn der letzte jung ist: Eine
            # eingespielte Sicherung ersetzt das ganze Haus auf einmal.
            await self._punkt_anlegen(self.uhr())
            revision = await self._ablegen(building)
            abgelegt = self._building
            log.info(
                "haus3d ereignis=sicherung_eingespielt benutzer=%s revision=%d uebergangen=%d",
                benutzer,
                revision,
                len(uebergangen),
            )
        await self._melden(revision)
        # Der Plan, wie er jetzt liegt: Die Oberfläche übernimmt ihn aus der
        # Antwort, und ein Plan mit alten Kennungen wäre dort noch der alte.
        # ``packs`` ist die Zahl der übernommenen Packs - immer null.
        return {"revision": revision, "building": abgelegt, "packs": 0, "skipped": uebergangen}

    async def _plaene(self, msg: dict[str, Any], benutzer: str) -> dict[str, Any]:
        return haus3dplan.planliste(self._revision, self._building)

    # ── Kennungen nachziehen ───────────────────────────────────────────

    def _auf_geraet(self, _typ: str, data: dict[str, Any]) -> None:
        """``entity_added`` und ``state_changed``: Hat das Gerät eine andere
        Kennung als die gemerkte?

        Fast immer nein, und dann kostet es einen Blick ins Wörterbuch:
        Hier kommt jede Zustandsmeldung des Hauses vorbei. Steht doch
        etwas an, läuft es als eigene Aufgabe - der Bus wartet jeden
        Zuhörer ab, und wer ein Gerät anmeldet, soll nicht auf die Platte
        des 3D-Hauses warten.
        """
        entity = data.get("entity")
        if not isinstance(entity, dict) or self.hub.registry.meta_provider is None:
            return
        # Ohne gelesenes Kennbuch gibt es nichts zu vergleichen. Das ist
        # so, solange ``start()`` noch liest (der Vergleich dort nimmt das
        # Gerät mit) - und wenn die Platte sich nicht lesen liess: Dann
        # soll nicht jede Zustandsmeldung des Hauses einen Leseversuch und
        # eine Warnung auslösen.
        if not self._geladen:
            return
        hub_id = str(entity.get("id") or "")
        if not hub_id:
            return
        art = entity.get("kind")
        if not entity.get("combined_into") and self._arten.get(hub_id) == art:
            return
        neu = haus3d.kennung(entity)
        if neu is None:
            # Nicht abgebildet (zusammengefasst, eine Art ohne Entsprechung):
            # Das Buch behält, was im Plan steht - vielleicht kommt es wieder.
            return
        if self._kennbuch.get(hub_id) == neu:
            self._arten[hub_id] = art
            return
        if hub_id in self._anstehend:
            return
        self._anstehend.add(hub_id)
        aufgabe = asyncio.ensure_future(self._nachziehen(hub_id))
        self._laufend.add(aufgabe)
        aufgabe.add_done_callback(self._nachgezogen)

    def _nachgezogen(self, aufgabe: asyncio.Future[Any]) -> None:
        """Auf diese Aufgabe wartet niemand - was in ihr schiefging, steht
        sonst nirgends."""
        self._laufend.discard(aufgabe)
        if aufgabe.cancelled():
            return
        fehler = aufgabe.exception()
        if fehler is not None:
            # Das Buch ist dann nicht nachgeführt: Die nächste Meldung des
            # Geräts oder der nächste Start versucht es wieder.
            log.warning("haus3d ereignis=umzug_gescheitert fehler=%s", fehler)

    async def _nachziehen(self, hub_id: str) -> None:
        revision: int | None = None
        try:
            async with self._sperre:
                # Ab hier gilt, was die Registry **jetzt** sagt - eine
                # Meldung, die später kommt, stösst wieder an.
                self._anstehend.discard(hub_id)
                # Zwischen der Meldung und der Sperre kann der Hub
                # angehalten haben: Dann vergleicht niemand mehr, und
                # geschrieben wird schon gar nichts.
                if not self._abmelden or not self._geladen:
                    return
                if self.hub.registry.meta_provider is None:
                    return
                revision = await self._abgleichen_bis_ruhe([hub_id])
        finally:
            self._anstehend.discard(hub_id)
        if revision is not None:
            await self._melden(revision)

    def _weicht_ab(self, hub_id: str) -> bool:
        """Heisst das Gerät **jetzt** anders, als das Kennbuch sagt?"""
        entity = self.hub.registry.get(hub_id)
        if entity is None:
            return False
        heute = haus3d.kennung(entity.as_dict())
        return heute is not None and heute != self._kennbuch.get(hub_id)

    async def _abgleichen_bis_ruhe(self, hub_ids: Iterable[str]) -> int | None:
        """Vergleichen, und danach noch einmal nachsehen, ob sich unterdessen
        etwas geändert hat. **Unter der Sperre.** Gibt die zuletzt
        entstandene Revision zurück.

        Ein Umzug dauert (Plan, Punkte, Kennbuch - auf einem Raspberry Pi
        Sekunden). Nimmt jemand die Wahl währenddessen zurück, sagt die
        Abkürzung in ``_auf_geraet`` «nichts geändert»: Buch und letzte Art
        stehen ja noch auf dem Stand vor dem Umzug. Der laufende Umzug
        endete dann auf einer Kennung, die das Gerät schon nicht mehr hat,
        bis es seinen Zustand das nächste Mal meldet - oder für immer, wenn
        es dabei nicht bleibt. Deshalb wird nach jeder Runde mit dem
        verglichen, was die Registry jetzt sagt; höchstens ``_MAX_RUNDEN``
        Mal, und nie mehr, wenn der Dienst unterdessen angehalten wurde.
        """
        revision: int | None = None
        offen = list(hub_ids)
        for runde in range(_MAX_RUNDEN):
            if runde and (not self._abmelden or not self._geladen):
                break
            geraete = [
                entity.as_dict()
                for hub_id in offen
                if (entity := self.hub.registry.get(hub_id)) is not None
            ]
            neu = await self._abgleichen(geraete)
            revision = neu if neu is not None else revision
            offen = [hub_id for hub_id in offen if self._weicht_ab(hub_id)]
            if not offen:
                break
        return revision

    async def _abgleichen(self, geraete: Iterable[dict[str, Any]]) -> int | None:
        """Die Kennungen dieser Geräte mit dem Buch vergleichen und den
        Plan nachziehen. **Unter der Sperre.** Gibt die neue Revision
        zurück, wenn sich der Plan geändert hat.

        Nur was da ist, wird verglichen - ein Gerät, das fehlt, behält
        seinen Eintrag.
        """
        buch = dict(self._kennbuch)
        wechsel: dict[str, str] = {}
        arten: dict[str, Any] = {}
        for entity in geraete:
            hub_id = str(entity.get("id") or "")
            neu = haus3d.kennung(entity)
            if not hub_id or neu is None:
                continue
            arten[hub_id] = entity.get("kind")
            alt = buch.get(hub_id)
            if alt == neu:
                continue
            if alt is not None:
                wechsel[alt] = neu
            buch[hub_id] = neu
        revision: int | None = None
        geaendert = buch != self._kennbuch
        if geaendert and wechsel:
            revision = await self._umziehen(wechsel, {}, "art")
        # Das Buch erst nach dem Umzug: Scheitert er, steht der alte
        # Eintrag noch da, und der nächste Vergleich versucht es wieder.
        # Buch und Art ziehen **zusammen** nach, noch vor dem Schreiben: Das
        # Buch im Speicher sagt nach dem Umzug, was im Plan steht, und die
        # Art muss dazu passen. Scheiterte erst das Schreiben und bliebe die
        # Art alt, hielte die Abkürzung in ``_auf_geraet`` den Wechsel
        # zurück für erledigt - und der Plan trüge die falsche Kennung.
        self._kennbuch = buch
        self._arten.update(arten)
        if geaendert:
            await self._auf_platte(
                self._ablage.kennungen_schreiben, self._kennbuch, self._raeume_offen
            )
        return revision

    async def _umziehen(
        self, geraete: dict[str, str], bereiche: dict[str, str], anlass: str
    ) -> int | None:
        """Kennungen im Plan **und** in allen Wiederherstellungspunkten
        ersetzen. **Unter der Sperre.** Gibt die neue Revision zurück, wenn
        sich der Plan selbst geändert hat.

        Die Punkte ziehen mit, weil ein zurückgeholter Stand sonst auf
        Geräte zeigte, die es unter dem alten Namen nicht mehr gibt.
        """
        punkte = await self._auf_platte(
            self._verlauf_umziehen, [p.id for p in self._verlauf], geraete, bereiche
        )
        plan, stellen = haus3dplan.umziehen(self._building, geraete, bereiche)
        revision: int | None = None
        if stellen:
            revision = self._revision + 1
            await self._auf_platte(self._ablage.plan_ablegen, revision, plan)
            self._building, self._revision = plan, revision
        if stellen or punkte:
            log.info(
                "haus3d ereignis=umgezogen anlass=%s stellen=%d punkte=%d revision=%d",
                anlass,
                stellen,
                punkte,
                self._revision,
            )
        return revision

    def _verlauf_umziehen(
        self, punkt_ids: list[str], geraete: dict[str, str], bereiche: dict[str, str]
    ) -> int:
        """Läuft im Thread: jeden Punkt lesen, umziehen und - nur wenn sich
        etwas geändert hat - wieder ablegen. Gibt zurück, wie viele."""
        geaendert = 0
        for punkt_id in punkt_ids:
            punkt = next((p for p in self._verlauf if p.id == punkt_id), None)
            building = self._ablage.punkt_lesen(punkt_id)
            if punkt is None or building is None:
                continue
            neu, stellen = haus3dplan.umziehen(building, geraete, bereiche)
            if not stellen:
                continue
            self._ablage.punkt_schreiben(
                {
                    "id": punkt.id,
                    "revision": punkt.revision,
                    "saved_at": punkt.saved_at,
                    "building": neu,
                }
            )
            geaendert += 1
        return geaendert

    # ── Räume ──────────────────────────────────────────────────────────

    async def raum_umbenannt(self, alt: str, neu: str) -> None:
        """Ein Raum heisst jetzt anders - vormerken, nicht umziehen.

        Von der Umbenennen-Route gerufen. Der Plan bleibt, wie er ist:
        Der laufende Hub führt den Raum weiter unter dem alten Namen, und
        die Oberfläche findet die Geräte eines Raums über genau diesen
        Bereich. Fällig wird die Vormerkung beim Start, sobald die
        Raumliste den neuen Namen führt und den alten nicht mehr.
        """
        alt, neu = str(alt or "").strip(), str(neu or "").strip()
        if not alt or not neu or alt == neu:
            return
        await self._sicher_geladen()
        await self._geschuetzt(self._raum_vormerken(alt, neu))

    async def _raum_vormerken(self, alt: str, neu: str) -> None:
        async with self._sperre:
            offen: dict[str, str] = {}
            for von, nach in self._raeume_offen.items():
                # Zweimal umbenannt, bevor die config.yaml nachzog: Im
                # Plan steht noch der erste Name, also zeigt er jetzt auf
                # den letzten.
                ziel = neu if nach == alt else nach
                if von != ziel:
                    offen[von] = ziel
            offen.pop(alt, None)
            offen[alt] = neu
            while len(offen) > _MAX_RAEUME_OFFEN:
                del offen[next(iter(offen))]
            if offen == self._raeume_offen:
                return
            self._raeume_offen = offen
            await self._auf_platte(
                self._ablage.kennungen_schreiben, self._kennbuch, self._raeume_offen
            )
        log.info("haus3d ereignis=raum_vorgemerkt alt=%r neu=%r", alt, neu)

    async def _raeume_nachziehen(self) -> int | None:
        """Vorgemerkte Umbenennungen vollziehen, die die Raumliste jetzt
        bestätigt. **Unter der Sperre.** Gibt die neue Revision zurück,
        wenn sich der Plan geändert hat."""
        if not self._raeume_offen:
            return None
        raeume = set(self.hub.known_rooms())
        faellig = {
            alt: neu
            for alt, neu in self._raeume_offen.items()
            if neu in raeume and alt not in raeume
        }
        if not faellig:
            return None
        bereiche = {haus3d.bereich_id(alt): haus3d.bereich_id(neu) for alt, neu in faellig.items()}
        self._durchsage_raeume_umziehen(faellig)
        revision = await self._umziehen({}, bereiche, "raum")
        self._raeume_offen = {
            alt: neu for alt, neu in self._raeume_offen.items() if alt not in faellig
        }
        await self._auf_platte(
            self._ablage.kennungen_schreiben, self._kennbuch, self._raeume_offen
        )
        return revision
