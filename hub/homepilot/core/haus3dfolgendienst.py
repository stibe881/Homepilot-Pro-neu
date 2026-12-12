"""Musik folgt der Bewegung im 3D-Haus (Punkt 790): der Dienst mit dem Takt.

Ein Dienst, der **von allein** Befehle an Geräte schickt, ist der heikelste Teil der ganzen Erweiterung:
Niemand drückt eine Taste, wenn die Musik umzieht. Darum gelten hier fünf Regeln, jede mit einem Test:

* **Jeder Sprung ist eine Handlung des Anlegers, und er hat genau dessen Rechte - jetzt.** Nicht die vom
  Anlegen: Das Konto kann inzwischen gelöscht, gesperrt, abgelaufen, zum Kind gemacht oder auf einzelne
  Zimmer beschränkt sein. Bei **jedem** Takt wird der Anleger neu gelesen und geprüft (``konto_grund``),
  und vor einem Sprung noch einmal Quell- **und** Zielbox (``befehl_ausfuehren`` mit ``gegen``).
* **Kein Weg an der Befehlsroute vorbei.** Der Sprung geht ausschliesslich durch ``befehlsweg.befehl_ausfuehren``
  - dieselbe Schrittfolge wie die Befehlsroute der Kacheln (Kindersperre, Probierkonto, Zugriffsprotokoll mit
  dem Zusatz «folgt der Bewegung»). Der Dienst greift nie selbst an eine Integration; ein Quelltext-Wächter
  sucht danach. Auch die Wege ``/api/media/{id}/move`` und ``ton.verschieben`` benutzt er nicht.
* **Nur Musik, die der Hub gestartet hat.** Ein Zuspieler (Spotify, Radio) trägt sie (``ton.traeger_fuer``);
  gibt es keinen oder zwei, endet der Auftrag, statt das Falsche zu bewegen. Befohlen wird nur ``play_on``:
  Schlösser und die Alarmanlage kommen hier nicht vor.
* **Keine Aufträge, die einen Neustart oder einen Rollenwechsel überleben.** Alles liegt im Speicher; ein
  Neustart des Hubs beendet jeden Auftrag, und die Seite sagt es. Eine Rolle wird bei jedem Takt neu gelesen.
* **Die Ruhe gilt.** Ruht das Zielzimmer, oder gedeckelt die Nachtruhe die Box (``ruhezeit_grund``), zieht
  die Musik nicht um; der Stand sagt «wartet auf die Ruhezeit». Eine Durchsage darf Brand und Alarm wegen die
  Ruhe übergehen - Musik nie.

Der Takt läuft **nur**, solange es einen Auftrag gibt, und hält danach an. Der Fehler **eines** Auftrags
(ein Zuspieler, der eine Ausnahme wirft) reisst den Takt für die anderen nicht ab: Am Messstand gab ein
Fehler im zweiten Auftrag den Fehler für alle. Jeder Auftrag hat sein eigenes ``try``; der Fehler beendet nur
ihn (Grund «fehlgeschlagen»). Das Log nennt Zahlen und Schlüsselwörter, nie ein Zimmer, eine Box oder eine
Person.

Ein Auftrag je **Box**, nicht je Person: Zwei Aufträge auf derselben Box zogen am Messstand die Musik zweimal
um. Höchstens vier im Haus und zwei je Konto.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from . import befehlsweg, haus3dklang, zugriff
from .haus3ddurchsage import minute_von
from .haus3dfolgen import (
    ANLAUF_S,
    BLEIBT,
    ENDE_BLEIBT_S,
    ENDET,
    MAX_DAUER_S,
    MAX_IM_HAUS,
    MAX_JE_KONTO,
    SAETZE,
    TAKT_S,
    ZIEHT_UM,
    Auftrag,
    besetzte_boxen,
    box_moeglich,
    folgen,
    konto_grund,
    ruhezeit_grund,
    ziel_boxen,
)
from .raumbelegung import bewegungsstand
from .users import Role, User

if TYPE_CHECKING:
    from .hub import Hub

log = logging.getLogger(__name__)

#: So viele beendete Aufträge merkt sich der Dienst für die Anzeige.
MAX_BEENDET = 8

#: Der Satz für einen Auftrag eines anderen Kontos: nur, dass es ihn gibt - nie wessen oder wohin.
SATZ_LAEUFT_SCHON = "Die Musik folgt hier schon der Bewegung."
SATZ_ZU_VIELE_HAUS = "Im Haus folgt die Musik schon an vier Stellen - zuerst eine beenden."
SATZ_ZU_VIELE_KONTO = "Dieses Konto lässt die Musik schon an zwei Stellen der Bewegung folgen."
SATZ_KONTO = "Das Konto darf das nicht."
SATZ_KEINE_BOX = "Diese Box gibt es nicht."

Warten = Callable[[float], Awaitable[Any]]


@dataclass
class Eintrag:
    """Ein laufender Auftrag. ``box`` ist die Kennung des Hubs der Box, auf der die Musik **gerade** spielt."""

    anleger: str
    box: str
    raum: str
    seit: float
    #: Das Token des Kontos beim Anlegen. Ein Konto, das gelöscht und mit demselben Namen neu angelegt wurde, ist ein
    #: anderes Konto: Es erbt keinen Auftrag, und der Anleger sieht ihn beim nächsten Takt als «Konto weg».
    schluessel: str = ""
    letzter: float | None = None
    spruenge: int = 0
    von: str | None = None
    wartet: str | None = None
    grund: str = "niemand"


@dataclass
class Beendet:
    anleger: str
    box: str
    grund: str
    um: float
    #: Das Token des Anlegers (wie bei ``Eintrag``): Nach Namen allein sähe ein gelöschtes und gleichnamig neu angelegtes
    #: Konto zehn Minuten lang den Grund des alten - ein Auftrag, der nie seiner war.
    schluessel: str = ""


@dataclass(frozen=True)
class Anlage:
    """Das Ergebnis von ``anlegen``: ``ok`` (neu), ``schon`` (lief schon, derselbe Anleger) oder ``nein`` mit Grund."""

    art: str
    grund: str = ""
    satz: str = ""


@dataclass
class Folgendienst:
    hub: Hub
    #: Die Uhr (Sekunden seit 1970): Melder melden Epochen, und die Ruhezeit ist Ortszeit. Die Tests ersetzen sie.
    uhr: Callable[[], float] = time.time
    #: Der Takt und das Warten darauf - austauschbar, damit kein Test fünfzehn Sekunden schläft.
    takt_s: float = TAKT_S
    warte: Warten = asyncio.sleep
    _auftraege: dict[str, Eintrag] = field(default_factory=dict)
    _beendet: list[Beendet] = field(default_factory=list)
    _takt: asyncio.Task[None] | None = None
    #: Wie viele Durchläufe der Takt gemacht hat (für Messungen und Tests).
    durchlaeufe: int = 0

    # ── Wer ───────────────────────────────────────────────────────────

    def _konto(self, name: str) -> User | None:
        """Das Konto zum Namen, **jetzt** gelesen. ``None``: es gibt es nicht mehr."""
        nutzer: Any = self.hub.users
        user: User | None = nutzer.by_name(name)
        if user is None and getattr(nutzer, "open_access", False):
            # Ohne Konten im Hub (nur im eigenen Netz) gilt jeder als Besitzer.
            return User(name=name, role=Role.OWNER, token="")
        return user

    def _sichtbar(self, user: User) -> list[dict[str, Any]]:
        """Die Geräte, die dieses Konto sieht (dieselbe Frage wie ``urteil_steuern``: ``zugriff.sieht``)."""
        return [e.as_dict() for e in self.hub.registry.all() if zugriff.sieht(user, e)]

    # ── Anlegen und Beenden ───────────────────────────────────────────

    def anzahl(self) -> int:
        return len(self._auftraege)

    def anlegen(self, user: User, box_id: str) -> Anlage:
        """Einen Auftrag für diese Box anlegen - nach **allen** Prüfungen, auch denen, die die Route schon machte.

        Die Route fragt Rolle und Sicht für ihren Statuscode zuerst; der Dienst fragt noch einmal, denn er
        ist die Stelle, an der ein Auftrag entsteht - ein Aufrufer, der eine Prüfung vergässe, soll hier
        scheitern, nicht stillschweigend einen Auftrag anlegen."""
        if konto_grund(user) is not None:
            return Anlage("nein", "konto", SATZ_KONTO)
        entity = self.hub.registry.get(box_id)
        if entity is None or not zugriff.urteil_steuern(user, entity, box_id).frei:
            return Anlage("nein", "keine_box", SATZ_KEINE_BOX)
        vorhanden = self._auftraege.get(box_id)
        if vorhanden is not None:
            if vorhanden.anleger == user.name:
                return Anlage("schon")
            return Anlage("nein", "laeuft_schon", SATZ_LAEUFT_SCHON)
        jetzt = self.uhr()
        geraete = self._sichtbar(user)
        box = next((g for g in geraete if g.get("id") == box_id), None)
        if box is None:  # pragma: no cover - ``urteil_steuern`` hat die Sicht schon bejaht
            return Anlage("nein", "keine_box", SATZ_KEINE_BOX)
        _traeger, tgrund = self._ton().traeger_fuer(entity)
        moeglich, grund = box_moeglich(box, tgrund, bewegungsstand(geraete, jetzt))
        if not moeglich:
            return Anlage("nein", grund, SAETZE.get(grund, ""))
        if len(self._auftraege) >= MAX_IM_HAUS:
            return Anlage("nein", "zu_viele_im_haus", SATZ_ZU_VIELE_HAUS)
        if sum(1 for e in self._auftraege.values() if e.anleger == user.name) >= MAX_JE_KONTO:
            return Anlage("nein", "zu_viele_konto", SATZ_ZU_VIELE_KONTO)
        self._beendet = [b for b in self._beendet if b.box != box_id]
        self._auftraege[box_id] = Eintrag(
            anleger=user.name, box=box_id, raum=str(box.get("room")), seit=jetzt, schluessel=user.token
        )
        log.info("haus3d_folgen ereignis=an auftraege=%d", len(self._auftraege))
        self._takt_sicherstellen()
        return Anlage("ok")

    def beenden(self, user: User, box_id: str, darf_alle: bool) -> str:
        """Einen Auftrag beenden: ``ok``, ``keiner`` (gab es nicht, ein Doppeltipp ist kein Fehler) oder ``fremd``.

        Beenden darf, wer ihn angelegt hat, und wer das Haus einrichten darf (``darf_alle``, entscheidet die
        Route). Wer die Box nicht sieht, erfährt nicht, ob dort etwas läuft: Das prüft die Route vorher."""
        eintrag = self._auftraege.get(box_id)
        if eintrag is None:
            return "keiner"
        if eintrag.anleger != user.name and not darf_alle:
            return "fremd"
        self._entfernen(eintrag, None)
        log.info("haus3d_folgen ereignis=aus auftraege=%d", len(self._auftraege))
        return "ok"

    def _entfernen(self, eintrag: Eintrag, grund: str | None) -> None:
        if self._auftraege.get(eintrag.box) is eintrag:
            del self._auftraege[eintrag.box]
        if grund is not None:
            self._beendet.append(Beendet(eintrag.anleger, eintrag.box, grund, self.uhr(), eintrag.schluessel))
            self._beendet = self._beendet[-MAX_BEENDET:]
            log.info(
                "haus3d_folgen ereignis=ende grund=%s spruenge=%d auftraege=%d", grund, eintrag.spruenge, len(self._auftraege)
            )

    # ── Was die Seite sieht ───────────────────────────────────────────

    def ansicht(
        self, user: User, kennungen: Mapping[str, str | None], darf_alle: bool
    ) -> dict[str, list[dict[str, Any]]]:
        """Die Aufträge, die dieses Konto sehen darf (``auftraege``), und seine eben beendeten (``beendet``).

        ``kennungen``: Hub-Kennung → Kennung der Oberfläche, nur für die Boxen, die dieses Konto sieht. Ein Auftrag
        auf einer Box, die es nicht sieht, steht nirgends. **Der eines anderen Kontos** erscheint als «läuft schon»:
        weder wessen noch wohin noch wie oft - die Wege der Musik durchs Haus sind ein Anwesenheitsprofil. Zimmer
        nennt die Antwort nur, wo das Konto sie sehen darf."""
        jetzt = self.uhr()
        auftraege: list[dict[str, Any]] = []
        for e in self._auftraege.values():
            ha = kennungen.get(e.box)
            if not ha:
                continue
            if e.anleger != user.name:
                auftraege.append(
                    {"box": ha, "eigener": False, "darf_beenden": bool(darf_alle), "satz": SATZ_LAEUFT_SCHON}
                )
                continue
            auftraege.append(
                {
                    "box": ha,
                    "eigener": True,
                    "darf_beenden": True,
                    "seit": e.seit,
                    "endet_um": e.seit + MAX_DAUER_S,
                    "spruenge": e.spruenge,
                    "raum": e.raum if user.darf_raum(e.raum) else None,
                    "von": e.von if e.von and user.darf_raum(e.von) else None,
                    "wartet": e.wartet,
                    "grund": e.grund,
                    "satz": SAETZE.get(e.grund, ""),
                }
            )
        beendet = [
            {"box": kennungen[b.box], "grund": b.grund, "satz": SAETZE.get(b.grund, ""), "um": b.um}
            for b in self._beendet
            if b.anleger == user.name and b.schluessel == user.token and kennungen.get(b.box) and 0 <= jetzt - b.um <= ENDE_BLEIBT_S
        ]
        auftraege.sort(key=lambda a: str(a["box"]))
        return {"auftraege": auftraege, "beendet": beendet}

    # ── Der Takt ──────────────────────────────────────────────────────

    def _takt_sicherstellen(self) -> None:
        """Den Takt anlaufen lassen, wenn er nicht läuft. Er läuft nur, solange es einen Auftrag gibt."""
        if self._takt is not None and not self._takt.done():
            return
        try:
            schleife = asyncio.get_running_loop()
        except RuntimeError:
            return
        self._takt = schleife.create_task(self._lauf())

    async def _lauf(self) -> None:
        while self._auftraege:
            await self.warte(self.takt_s)
            if not self._auftraege:
                break
            await self.durchlauf()
        # Kein Auftrag mehr: Der Takt hält an. Kein Zeitgeber im Leerlauf.

    async def durchlauf(self) -> None:
        """Ein Durchgang über alle Aufträge - jeder in seinem eigenen ``try``."""
        self.durchlaeufe += 1
        jetzt = self.uhr()
        self._beendet = [b for b in self._beendet if 0 <= jetzt - b.um <= ENDE_BLEIBT_S]
        vergeben: set[str] = set()
        for eintrag in list(self._auftraege.values()):
            if self._auftraege.get(eintrag.box) is not eintrag:
                continue
            try:
                await self._schritt(eintrag, jetzt, vergeben)
            except asyncio.CancelledError:
                raise
            except Exception as fehler:
                # Der Fehler beendet diesen einen Auftrag. Nur die Art im Log: Der Text einer Ausnahme der
                # Zuspieler nennt Boxen.
                log.error("haus3d_folgen ereignis=fehler art=%s", type(fehler).__name__)
                self._entfernen(eintrag, "fehlgeschlagen")

    def _ton(self) -> Any:
        return self.hub.ton

    async def _schritt(self, eintrag: Eintrag, jetzt: float, vergeben: set[str]) -> None:
        user = self._konto(eintrag.anleger)
        if user is None or user.token != eintrag.schluessel or konto_grund(user) is not None:
            self._entfernen(eintrag, "konto")
            return
        quelle = self.hub.registry.get(eintrag.box)
        if quelle is None:
            self._entfernen(eintrag, "box_weg")
            return
        if not zugriff.urteil_steuern(user, quelle, eintrag.box).frei:
            # Die Raumschranke wurde gesetzt oder die Rolle geändert: Das Konto sieht die Box nicht mehr.
            self._entfernen(eintrag, "konto")
            return
        geraete = self._sichtbar(user)
        if not any(g.get("id") == eintrag.box and haus3dklang.ist_lautsprecher(g) for g in geraete):
            self._entfernen(eintrag, "box_weg")
            return
        quell_dict = next(g for g in geraete if g.get("id") == eintrag.box)
        # Das Zimmer der Quellbox wird bei **jedem** Takt neu gelesen, nicht nur beim Anlegen und nach einem Sprung: Wer
        # die Box in ein anderes Zimmer verlegt, hat der Musik damit ein anderes Quellzimmer gegeben. Mit dem alten
        # rechnete die Regel weiter («noch da» oder «kein Melder» bis zur Drei-Stunden-Grenze) - wie bei den Konten
        # gilt, was **jetzt** ist. Steht die Box in gar keinem Zimmer mehr, gibt es nichts, woran die Bewegung zu
        # messen wäre.
        raum = quell_dict.get("room")
        if not raum:
            self._entfernen(eintrag, "kein_zimmer")
            return
        eintrag.raum = str(raum)
        traeger, tgrund = self._ton().traeger_fuer(quelle)
        andere = {box for box in self._auftraege if box != eintrag.box}
        anlauf = eintrag.letzter is not None and jetzt - eintrag.letzter < ANLAUF_S
        urteil = folgen(
            Auftrag(eintrag.raum, eintrag.seit, eintrag.letzter, eintrag.spruenge),
            bewegungsstand(geraete, jetzt),
            ziel_boxen(geraete),
            jetzt,
            spielt=haus3dklang.spielt(quell_dict),
            traeger=tgrund,
            besetzt=besetzte_boxen(geraete) | vergeben | andere,
            anlauf=anlauf,
        )
        if urteil.art == ENDET:
            self._entfernen(eintrag, urteil.grund)
            return
        if urteil.art == BLEIBT:
            eintrag.grund, eintrag.wartet = urteil.grund, None
            return
        if urteil.art != ZIEHT_UM or urteil.ziel_box is None or urteil.ziel_raum is None or traeger is None:
            return  # pragma: no cover - ``folgen`` kennt nur diese drei Arten
        await self._umziehen(eintrag, user, geraete, traeger, urteil.ziel_box, urteil.ziel_raum, jetzt, vergeben)

    async def _umziehen(
        self,
        eintrag: Eintrag,
        user: User,
        geraete: list[dict[str, Any]],
        traeger: Any,
        ziel_box: str,
        ziel_raum: str,
        jetzt: float,
        vergeben: set[str],
    ) -> None:
        ziel = self.hub.registry.get(ziel_box)
        ziel_dict = next((g for g in geraete if g.get("id") == ziel_box), None)
        if ziel is None or ziel_dict is None:
            self._entfernen(eintrag, "box_weg")
            return
        ruhe = ruhezeit_grund(
            ziel_dict,
            self.hub.haus3d.durchsage_ruhe_lesen(),
            minute_von(jetzt),
            self._ton().nachtruhe(),
        )
        if ruhe is not None:
            # Kein Umgehen der Ruhe: Der Auftrag bleibt und wartet, und der Stand sagt es.
            eintrag.grund, eintrag.wartet = ruhe, ruhe
            return
        # Der Zuspieler steht in keinem Zimmer. Geprüft wird darum, was die Person bewegt: die Box, von der, und
        # die Box, auf die (``gegen``) - wie bei ``/api/media/{id}/move``, nur dass es hier durch die Schrittfolge
        # der Befehlsroute geht, mit Protokoll.
        ausgang = await befehlsweg.befehl_ausfuehren(
            self.hub,
            user,
            traeger.id,
            "play_on",
            {"device": ziel.name},
            zusatz="folgt der Bewegung",
            gegen=[eintrag.box, ziel_box],
        )
        if not ausgang.ok or ausgang.testmodus:
            # Nur das **Urteil** (Sicht, Rechte, Testmodus) heisst «das Konto darf das nicht mehr». Jede Absage, die
            # erst das Gerät gab - der Zuspieler wirft einen ``HomePilotError`` (500), kennt den Befehl nicht (400)
            # oder die Kennung nicht (404) -, ist ein misslungener Umzug: Mit dem Statuscode allein wurde der
            # 404 des Zuspielers dem Konto angelastet («Das Konto darf das nicht mehr.»).
            grund = "konto" if ausgang.abgewiesen or ausgang.testmodus else "fehlgeschlagen"
            self._entfernen(eintrag, grund)
            return
        # Während der Befehl lief, ging der Takt nicht weiter, die Anfragen aber schon: Wurde der Auftrag eben beendet,
        # bleibt er beendet (die Musik ist umgezogen, mehr nicht) - er wird nicht auf der neuen Box wieder angelegt.
        if self._auftraege.get(eintrag.box) is not eintrag:
            return
        # Hat in dieser Zeit ein anderes Konto einen Auftrag auf der Zielbox angelegt, gilt «ein Auftrag je Box»: Der
        # ältere, dieser hier, endet; er überschreibt keinen fremden.
        if ziel_box in self._auftraege:
            self._entfernen(eintrag, "ziel_besetzt")
            return
        # Der neue Platz: Der Auftrag gehört jetzt der Zielbox (ein Auftrag je Box).
        del self._auftraege[eintrag.box]
        eintrag.von, eintrag.raum, eintrag.box = eintrag.raum, ziel_raum, ziel_box
        eintrag.letzter, eintrag.spruenge = jetzt, eintrag.spruenge + 1
        eintrag.grund, eintrag.wartet = "bewegung", None
        self._auftraege[ziel_box] = eintrag
        vergeben.add(ziel_box)
        log.info("haus3d_folgen ereignis=sprung spruenge=%d", eintrag.spruenge)

    # ── Halt ──────────────────────────────────────────────────────────

    async def stop(self) -> None:
        """Den Takt anhalten und alle Aufträge vergessen: Ein Neustart des Hubs beendet sie."""
        takt, self._takt = self._takt, None
        self._auftraege.clear()
        self._beendet.clear()
        if takt is not None and not takt.done():
            takt.cancel()
            await asyncio.gather(takt, return_exceptions=True)
