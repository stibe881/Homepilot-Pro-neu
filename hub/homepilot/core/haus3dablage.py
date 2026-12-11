"""3D-Haus: wo Plan, Bilder und Wiederherstellungspunkte liegen (Punkt 782).

Neben der Datendatei, im Ordner ``haus3d`` - nicht in ihr: Die
homepilot-data.json wird bei jeder Änderung ganz geschrieben und bei
jedem Start ganz gelesen, und ein gezeichnetes Haus mit seinen
Hintergrundbildern machte daraus einen Vorgang von Sekunden (dieselbe
Überlegung wie bei core/raumbilder.py).

  plan-main.json       {"revision": n, "building": {…}}
  verlauf/<id>.json    {"id", "revision", "saved_at", "building"} - je
                       Wiederherstellungspunkt **eine** Datei. Lägen alle
                       zwanzig in einer, schriebe jeder neue Punkt
                       zwanzig Pläne neu.
  bilder/<id>.json     {"data": "data:image/…"}
  kennungen.json       {"geraete": {Hub-Kennung: HA-Kennung},
                        "raeume_offen": {alter Raumname: neuer}}
  bildschirme.json     {"bildschirme": {Möbelkennung: {"quelle", "regeln"}}} -
                       was die eigene Bildschirm-Ebene des Hauses auf Fernsehern
                       und Monitoren zeigt (Punkt 787). Der Schlüssel ist das
                       **Möbel**, nicht das Gerät: Wird der Fernseher umgehängt,
                       bleibt die Einstellung. Nie im Plan selbst - das Format
                       des Plans gehört der Oberfläche.
  hoechststand-<n>     leer; die höchste Revision, die je vergeben wurde.
                       Die Zahl steht im **Namen**, nicht im Inhalt (siehe
                       ``stand_merken``).

Alles hier ist **gewöhnliches, blockierendes** Lesen und Schreiben. Der
Dienst (core/haus3ddienst.py) ruft es in einem Thread und hält dabei
seine Sperre - diese Klasse weiss von beidem nichts.

Drei Regeln, die nicht aus den Funktionen hervorgehen:

- **Beim Laden gilt dasselbe wie beim Schreiben.** Nach «Sicherung
  zurückspielen» liegen hier Dateien, die nie eine Prüfung sahen - das
  Archiv kann hochgeladen sein. Ein Plan, der die Prüfung nicht besteht,
  wird als leeres Haus geführt (die Datei bleibt liegen); ein Bild mit
  falschem Namen oder Inhalt gilt als nicht vorhanden. Nur die Grösse
  darf beim Laden das Doppelte sein (``pruefen_von_platte``): Der Umzug
  einer Kennung macht einen Plan manchmal länger, als er angenommen
  wurde.
- **Eine Datei, die da ist und sich nicht lesen lässt, ist nicht leer.**
  Für den Plan und das Kennbuch wirft das Laden dann (``_lesen_streng``),
  und der Dienst meldet ``not_loaded``. Kaputter *Inhalt* bleibt beim
  Weg «leer geführt, beim Überschreiben zur Seite gelegt».
- **Ohne Datendatei lebt alles im Speicher.** Das kommt nur in Tests vor,
  die ihre Konfiguration von Hand bauen - ein Hub aus einer YAML-Datei
  hat immer eine. So legt kein Test Dateien neben sich ab.
"""

from __future__ import annotations

import json
import logging
import os
import re
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import haus3dplan

log = logging.getLogger(__name__)

#: So heisst der Ordner neben der Datendatei - und so steht er in
#: ``persistence.BEILAGEN_ORDNER``, damit das Haus in der Sicherung ist.
ORDNER = "haus3d"

#: So lange bleibt ein Bild liegen, das kein Plan nennt. Die Oberfläche
#: lädt ein Bild hoch, **bevor** sie den Plan speichert, der es nennt -
#: und wer zwischen beidem den Hub neu startet, soll sein Bild behalten.
BILD_FRIST = 24 * 3600.0

_STAND = re.compile(r"hoechststand-(\d{1,15})")
_PLAN = f"plan-{haus3dplan.HAUPTPLAN}.json"
_PLAN_BEISEITE = f"plan-{haus3dplan.HAUPTPLAN}.unlesbar.json"
_KENNUNGEN = "kennungen.json"
_BILDSCHIRME = "bildschirme.json"
_VERLAUF = "verlauf"
_BILDER = "bilder"
# Was die Hülle {"data":""} um ein Bild an Zeichen kostet. Die Grösse
# eines Bildes liest die Ablage aus der Dateigrösse (eine Data-URL ist
# reines ASCII), statt beim Start jedes Bild zu öffnen.
_HUELLE = len(json.dumps({"data": ""}, separators=(",", ":")))


def ordner(data_file: str | None) -> Path | None:
    """Wo das 3D-Haus liegt. Ohne Datendatei (Tests) auch kein Ort."""
    if not data_file:
        return None
    return Path(data_file).parent / ORDNER


def revision_nach_hoechststand(revision: int, hoechststand: int) -> int:
    """Welche Revision gilt, wenn die Platte hinter dem Höchststand liegt (rein, testbar).

    Steht im Plan eine kleinere Nummer, als der Hub je vergeben hat, wurde
    ein älterer Plan zurückgelegt («Sicherung zurückspielen») oder der
    Plan liess sich nicht lesen. Dann gilt die Nummer **nach** dem
    Höchststand: Jede Nummer unterhalb gehört zu einem Inhalt, den es so
    nicht mehr gibt, und eine Seite, die sie noch hält, soll ihren Stand
    nicht für den neuen halten - Brücke und Oberfläche lesen eine gleiche
    Nummer als «nichts geändert».
    """
    return hoechststand + 1 if hoechststand > revision else revision


@dataclass(frozen=True)
class Punkt:
    """Ein Wiederherstellungspunkt, ohne seinen Plan.

    Den Plan selbst hält niemand im Speicher: Zwanzig Häuser als
    Python-Objekte wären ein Vielfaches ihrer Dateien, und gebraucht wird
    einer davon nur, wenn jemand ihn zurückholt.
    """

    id: str
    revision: int
    saved_at: float
    floors: int = 0
    rooms: int = 0
    furniture: int = 0
    #: Welche Bilder sein Plan nennt - sie bleiben liegen, solange es den
    #: Punkt gibt, sonst käme er mit grauen Flächen zurück.
    bilder: frozenset[str] = frozenset()

    def as_dict(self) -> dict[str, Any]:
        """So steht der Punkt in der Liste der Oberfläche."""
        return {
            "id": self.id,
            "revision": self.revision,
            "saved_at": self.saved_at,
            "floors": self.floors,
            "rooms": self.rooms,
            "furniture": self.furniture,
        }


@dataclass
class Geladen:
    """Was beim Start auf der Platte lag."""

    revision: int = 0
    building: dict[str, Any] = field(default_factory=haus3dplan.leerer_plan)
    #: Älteste zuerst.
    verlauf: list[Punkt] = field(default_factory=list)
    #: Liess sich alles lesen? Nur dann darf aufgeräumt werden: Aus einem
    #: Plan, der sich nicht lesen liess, liest auch niemand, welche Bilder
    #: er braucht.
    vollstaendig: bool = True
    #: Welche Bilder der Plan nennt, der zur Seite gelegt wurde
    #: (``plan-main.unlesbar.json``). Sie bleiben liegen, solange er da
    #: liegt: Wer ihn richtet und zurücklegt, bekäme ihn sonst mit grauen
    #: Rahmen und ohne Hintergrund.
    bilder_beiseite: frozenset[str] = frozenset()
    kennbuch: dict[str, str] = field(default_factory=dict)
    raeume_offen: dict[str, str] = field(default_factory=dict)


def _lesen(datei: Path) -> Any:
    """Eine JSON-Datei lesen - ``None``, wenn sie fehlt oder keine ist.

    Für Punkte und Bilder: Dort ist «lässt sich nicht lesen» dasselbe wie
    «gibt es nicht» - der Punkt fehlt in der Liste, das Bild ist grau, und
    überschrieben wird dadurch nichts.
    """
    try:
        return json.loads(datei.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None


def _lesen_streng(datei: Path) -> Any:
    """Wie ``_lesen``, aber ein Lesefehler ist **kein** «nichts da».

    Für den Plan und das Kennbuch. ``None`` heisst hier nur: Die Datei
    fehlt, oder ihr Inhalt ist kein JSON. Lässt sie sich dagegen gar nicht
    erst lesen (``EACCES`` an einer Datei, die jemand mit root in den
    Ordner kopiert hat, während der Hub als uid 1000 läuft; ``EIO`` einer
    müden SD-Karte), geht der Fehler hoch, und der Dienst meldet
    ``not_loaded``. Gälte das als «leer», nähme er die nächste Speicherung
    an und legte den heilen Plan zur Seite - und aus dem leeren Kennbuch
    baute der Start ein neues, ohne die vorgemerkten Räume.
    """
    try:
        text = datei.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except ValueError:
        # Kein UTF-8: Das ist kaputter Inhalt, kein Lesefehler.
        return None
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        return None


def _schreiben(ziel: Path, inhalt: Any) -> None:
    """Über eine Temporärdatei schreiben, nur für den Besitzer lesbar.

    Wie core/persistence.py: Bei einem Stromausfall mitten im Schreiben
    bliebe sonst ein halber Plan zurück - und ein halber Plan ist keiner.
    """
    ziel.parent.mkdir(parents=True, exist_ok=True)
    temporaer: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=ziel.parent,
            prefix=ziel.name,
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporaer = handle.name
            json.dump(inhalt, handle, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporaer, 0o600)
        os.replace(temporaer, ziel)
    except BaseException:
        # Den Rest nicht liegen lassen: Er läge sonst in jeder Sicherung.
        if temporaer is not None:
            _still_weg(Path(temporaer))
        raise


def _ist_zwischendatei(name: str) -> bool:
    """Heisst so eine Zwischendatei von ``_schreiben``? (rein, testbar)

    ``<ziel>.json<zufall>.tmp`` - und ``<ziel>.json.tmp``, so nennt das
    Zurückspielen einer Sicherung (core/persistence.py) die seine. Alles
    andere im Ordner hat jemand mit Absicht hingelegt.
    """
    return name.endswith(".tmp") and ".json" in name


def _still_weg(datei: Path) -> bool:
    try:
        datei.unlink()
        return True
    except FileNotFoundError:
        return False
    except OSError:
        log.warning("3D-Haus: %s liess sich nicht entfernen", datei.name)
        return False


def _auflisten(ordner_: Path) -> list[Path]:
    """Was in einem Ordner liegt, sortiert - nichts, wenn es ihn nicht gibt.

    Jeder andere Fehler geht hoch: Ein Ordner, den jemand mit root angelegt
    hat (``verlauf/`` mit 0700, der Hub läuft als uid 1000), wirft
    ``PermissionError`` - und ``glob`` verschwiege das und lieferte «leer».
    """
    try:
        return sorted(ordner_.iterdir())
    except (FileNotFoundError, NotADirectoryError):
        return []


def _eintraege(ordner_: Path) -> list[Path]:
    """Wie ``_auflisten``, aber ein Ordner, der sich nicht auflisten lässt,
    wird gemeldet und übergangen.

    Fürs Aufräumen und Wegräumen der Reste, die beide Zugabe sind: Sie
    dürfen den Start nicht abbrechen, sonst bliebe die vorgemerkte
    Raumumbenennung liegen und würde bei jedem Start wieder nicht vollzogen.
    """
    try:
        return _auflisten(ordner_)
    except OSError as err:
        log.warning("haus3d ereignis=ordner_unlesbar ordner=%s fehler=%s", ordner_.name, err)
        return []


def _dateien(ordner_: Path, name_passt: Callable[[str], bool] | None = None) -> list[Path]:
    """Die Dateien in einem Ordner, deren Name passt - und nie ein Fehler.

    Wie ``_eintraege`` für Aufräumen und Wegräumen, die beide Zugabe sind.
    Auch die Frage «ist das eine Datei?» kann scheitern: Ein Ordner, der
    sich auflisten, aber nicht durchsuchen lässt (Modus 0444, von root
    angelegt), zeigt seine Namen, und jedes ``stat`` darauf endet in
    ``EACCES``. ``is_file()`` reicht das als ``PermissionError`` weiter -
    gemessen unter Python 3.12.3 (das Abbild) und unter 3.13.18; still «nein»
    sagt es dort nicht. Ohne diesen Schutz bräche der Start ab, bevor er die
    vorgemerkte Raumumbenennung vollzieht, und bei jedem Start von neuem.

    Was sich nicht prüfen lässt, bleibt liegen. Gemeldet wird einmal je
    Ordner: Der Fehler trifft meist alle Einträge, und hundert Zeilen im Log
    sagten nichts, was eine nicht sagt.
    """
    gefunden: list[Path] = []
    fehler: OSError | None = None
    for eintrag in _eintraege(ordner_):
        if name_passt is not None and not name_passt(eintrag.name):
            continue
        try:
            if eintrag.is_file():
                gefunden.append(eintrag)
        except OSError as err:
            fehler = fehler or err
    if fehler is not None:
        log.warning("haus3d ereignis=ordner_unlesbar ordner=%s fehler=%s", ordner_.name, fehler)
    return gefunden


def _punkt_aus(roh: Any, erwartet: str) -> tuple[Punkt, dict[str, Any]] | None:
    """Aus dem Inhalt einer Verlaufsdatei ein Punkt samt Plan - oder nichts."""
    if not isinstance(roh, dict) or roh.get("id") != erwartet:
        return None
    revision, zeit, building = roh.get("revision"), roh.get("saved_at"), roh.get("building")
    if isinstance(revision, bool) or not isinstance(revision, int):
        return None
    if isinstance(zeit, bool) or not isinstance(zeit, (int, float)):
        return None
    try:
        plan = haus3dplan.pruefen_von_platte(building)
    except haus3dplan.PlanFehler:
        return None
    return punkt_fuer(erwartet, revision, float(zeit), plan), plan


def punkt_fuer(punkt_id: str, revision: int, saved_at: float, building: Any) -> Punkt:
    """Die Kurzfassung eines Punkts aus seinem Plan (rein, testbar)."""
    floors, rooms, furniture = haus3dplan.kennzahlen(building)
    return Punkt(
        punkt_id,
        revision,
        saved_at,
        floors,
        rooms,
        furniture,
        frozenset(haus3dplan.bild_ids(building)),
    )


def _namenspaare(roh: Any) -> dict[str, str]:
    """Nur Paare aus zwei nicht leeren Zeichenketten - der Rest einer Datei
    von der Platte ist nicht mehr wert als ihr Name."""
    if not isinstance(roh, dict):
        return {}
    return {
        alt: neu
        for alt, neu in roh.items()
        if isinstance(alt, str) and isinstance(neu, str) and alt and neu
    }


class Ablage:
    """Plan, Verlauf, Bilder und Kennbuch - als Dateien oder im Speicher."""

    def __init__(self, folder: Path | None) -> None:
        self.folder = folder
        # Liegt ein Plan auf der Platte, den niemand lesen konnte? Dann
        # wird er vor dem ersten Überschreiben zur Seite gelegt.
        self._plan_unlesbar = False
        # Grösse je Bild, in Zeichen - für die Gesamtgrenze.
        self._bildgroessen: dict[str, int] = {}
        # Nur ohne Ordner benutzt:
        self._plan: dict[str, Any] | None = None
        self._hoechststand = 0
        self._punkte: dict[str, dict[str, Any]] = {}
        self._bilder: dict[str, tuple[str, float]] = {}
        self._kennungen: dict[str, Any] = {}
        self._bildschirme: dict[str, Any] = {}

    @property
    def im_speicher(self) -> bool:
        return self.folder is None

    # ── Laden ──────────────────────────────────────────────────────────

    def laden(self) -> Geladen:
        """Alles lesen, was da ist - und nichts davon glauben."""
        geladen = Geladen()
        self._plan_laden(geladen)
        geladen.revision = revision_nach_hoechststand(
            geladen.revision, self._hoechststand_lesen()
        )
        self._beiseite_laden(geladen)
        self._verlauf_laden(geladen)
        self._bilder_zaehlen()
        kennungen = self._kennungen_roh()
        if isinstance(kennungen, dict):
            geladen.kennbuch = _namenspaare(kennungen.get("geraete"))
            geladen.raeume_offen = _namenspaare(kennungen.get("raeume_offen"))
        return geladen

    def _plan_laden(self, geladen: Geladen) -> None:
        self._plan_unlesbar = False
        if self.folder is None:
            roh: Any = self._plan
            vorhanden = roh is not None
        else:
            datei = self.folder / _PLAN
            vorhanden = datei.is_file()
            roh = _lesen_streng(datei) if vorhanden else None
        if not vorhanden:
            return
        revision = roh.get("revision") if isinstance(roh, dict) else None
        building = roh.get("building") if isinstance(roh, dict) else None
        if isinstance(revision, int) and not isinstance(revision, bool) and revision >= 0:
            # Die Zahl gilt auch über einem Plan, der nicht mehr stimmt:
            # Ein Tablet, das noch den alten Stand zeigt, soll merken,
            # dass sich etwas geändert hat.
            geladen.revision = revision
        try:
            geladen.building = haus3dplan.pruefen_von_platte(building)
        except haus3dplan.PlanFehler as err:
            self._plan_unlesbar = True
            geladen.vollstaendig = False
            log.warning(
                "haus3d ereignis=plan_unlesbar grund=%r - das Haus wird leer geführt, "
                "die Datei %s bleibt liegen",
                err.message,
                _PLAN,
            )

    def _beiseite_laden(self, geladen: Geladen) -> None:
        """Die Bilder des Plans merken, der zur Seite gelegt wurde.

        Der Start danach liest wieder einen heilen Plan und räumt auf -
        und die Fassung daneben fragte dabei niemand. Gesucht wird im
        Rohtext (eine Liste, die keine ist, lässt das Gerüst eines Plans
        ins Leere laufen) und an den Stellen eines Plans.

        Ist sie gar kein JSON mehr (abgeschnitten, fremd), liest niemand
        aus ihr, welche Bilder der Plan nannte: Was hinter der Bruchstelle
        stand, findet auch der Rohtext nicht. Dann wird in diesem Lauf
        nicht aufgeräumt - dieselbe Regel wie für den Plan selbst, solange
        er nicht zu lesen war, und sie gilt, bis jemand die Fassung richtet
        oder entfernt.
        """
        if self.folder is None:
            return
        try:
            # Was kein UTF-8 ist, wird ersetzt statt abgelehnt: Die
            # Kennungen sind reines ASCII und stehen auch dann noch da.
            text = (self.folder / _PLAN_BEISEITE).read_text(encoding="utf-8", errors="replace")
        except FileNotFoundError:
            return
        except OSError as err:
            # Welche Bilder sie braucht, weiss dann niemand - also bleibt
            # in diesem Lauf alles liegen. Das Haus selbst hält das nicht
            # auf: Es ist nur die Fassung daneben.
            geladen.vollstaendig = False
            log.warning("haus3d ereignis=beiseite_unlesbar datei=%s fehler=%s", _PLAN_BEISEITE, err)
            return
        try:
            roh = json.loads(text)
        except (ValueError, RecursionError):
            geladen.vollstaendig = False
            log.warning(
                "haus3d ereignis=beiseite_kein_json datei=%s - solange sie so daliegt, "
                "wird nicht aufgeräumt (ansehen, richten oder entfernen)",
                _PLAN_BEISEITE,
            )
            return
        gefunden = haus3dplan.bild_ids_im_text(text)
        if isinstance(roh, dict):
            gefunden |= haus3dplan.bild_ids(roh.get("building"))
        geladen.bilder_beiseite = frozenset(gefunden)

    def _verlauf_laden(self, geladen: Geladen) -> None:
        gefunden: list[Punkt] = []
        if self.folder is None:
            quellen: list[tuple[str, Any]] = list(self._punkte.items())
        else:
            try:
                dateien = [d for d in _auflisten(self.folder / _VERLAUF) if d.name.endswith(".json")]
            except OSError as err:
                # Nicht als leer führen: Die Punkte nennen Bilder, die der
                # Plan längst nicht mehr nennt - der Start räumte sie als
                # herrenlos weg. Das Haus selbst läuft weiter.
                geladen.vollstaendig = False
                log.warning("haus3d ereignis=verlauf_unlesbar fehler=%s", err)
                dateien = []
            quellen = [(datei.stem, datei) for datei in dateien]
        for name, quelle in quellen:
            roh = _lesen(quelle) if isinstance(quelle, Path) else quelle
            treffer = _punkt_aus(roh, name) if haus3dplan.bild_id_gueltig(name) else None
            if treffer is None:
                geladen.vollstaendig = False
                log.warning("haus3d ereignis=punkt_unlesbar datei=%s.json", name)
                continue
            gefunden.append(treffer[0])
        geladen.verlauf = sorted(gefunden, key=lambda p: (p.saved_at, p.id))

    def _bilder_zaehlen(self) -> None:
        if self.folder is None:
            self._bildgroessen = {name: len(data) for name, (data, _) in self._bilder.items()}
            return
        groessen: dict[str, int] = {}
        ordner_ = self.folder / _BILDER
        for datei in sorted(ordner_.glob("*.json")) if ordner_.is_dir() else []:
            if not haus3dplan.bild_id_gueltig(datei.stem):
                continue
            try:
                groessen[datei.stem] = max(0, datei.stat().st_size - _HUELLE)
            except OSError:
                continue
        self._bildgroessen = groessen

    def _kennungen_roh(self) -> Any:
        if self.folder is None:
            return self._kennungen
        return _lesen_streng(self.folder / _KENNUNGEN)

    # ── Plan ───────────────────────────────────────────────────────────

    def _hoechststand_lesen(self) -> int:
        """Die höchste Revision, die je vergeben wurde - 0, wo es keine Marke gibt.

        Ein Lesefehler am Ordner geht hoch wie bei Plan und Kennbuch: Ein
        Höchststand, den man nicht lesen konnte, ist nicht null.
        """
        if self.folder is None:
            return self._hoechststand
        try:
            eintraege = list(self.folder.iterdir())
        except FileNotFoundError:
            return 0
        hoechst = 0
        for eintrag in eintraege:
            treffer = _STAND.fullmatch(eintrag.name)
            if treffer is not None:
                hoechst = max(hoechst, int(treffer.group(1)))
        return hoechst

    def stand_merken(self, revision: int) -> None:
        """Festhalten, dass diese Revision vergeben ist.

        Die Revision stand nur in ``plan-main.json``. Spielt jemand eine
        Sicherung zurück, läuft sie dort rückwärts und zählt danach durch
        Nummern, die schon einmal für anderen Inhalt galten. Der Höchststand
        steht deshalb **im Namen** einer leeren Datei neben dem Plan: Das
        Zurückspielen ersetzt, was das Archiv kennt, und löscht nichts - die
        Marke von damals trägt eine kleinere Zahl und liegt neben der
        jüngeren, die das Archiv nicht kannte. Eine einzelne Datei mit der
        Zahl im Inhalt würde dagegen mit zurückgedreht. Im Ordner ``haus3d``
        und nirgends sonst, damit sie mit der Sicherung wandert und
        ohne eigene Regeln dort bleibt.

        Es bleibt nur die höchste Marke liegen. Ohne ``fsync``: Eine zu alte
        Zahl nach einem Stromausfall kostet höchstens eine doppelte Nummer
        in dem einen Fall, in dem auch eine Sicherung zurückgespielt wird.
        """
        if self.folder is None:
            self._hoechststand = max(self._hoechststand, revision)
            return
        if revision <= self._hoechststand_lesen():
            return
        self.folder.mkdir(parents=True, exist_ok=True)
        marke = self.folder / f"hoechststand-{revision}"
        marke.touch(mode=0o600)
        for eintrag in self.folder.iterdir():
            if eintrag != marke and _STAND.fullmatch(eintrag.name) is not None:
                _still_weg(eintrag)

    def plan_ablegen(self, revision: int, building: dict[str, Any]) -> None:
        """Den Plan so schreiben, wie der Dienst es tut: erst der Höchststand, dann der Plan.

        In dieser Reihenfolge, weil die Marke dem Plan nie hinterherlaufen
        darf: Stürbe der Hub dazwischen, ginge eine Nummer verloren (die
        nächste Revision hüpft um eins); umgekehrt läge der Plan vor der
        Marke, und eine zurückgespielte Sicherung könnte seine Nummer ein
        zweites Mal vergeben. Scheitert die Marke, wird der Plan nicht
        angefasst.
        """
        self.stand_merken(revision)
        self.plan_schreiben(revision, building)

    def plan_schreiben(self, revision: int, building: dict[str, Any]) -> None:
        inhalt = {"revision": revision, "building": building}
        if self.folder is None:
            self._plan = inhalt
            return
        ziel = self.folder / _PLAN
        if self._plan_unlesbar:
            # Der Plan, den niemand lesen konnte, wäre mit diesem
            # Schreiben für immer weg. Eine Fassung davon bleibt daneben
            # liegen - für den, der sie von Hand richten will.
            try:
                os.replace(ziel, self.folder / _PLAN_BEISEITE)
            except OSError:
                pass
            self._plan_unlesbar = False
        _schreiben(ziel, inhalt)

    # ── Wiederherstellungspunkte ───────────────────────────────────────

    def punkt_schreiben(self, punkt: dict[str, Any]) -> None:
        """Einen Punkt ablegen: ``{id, revision, saved_at, building}``."""
        name = str(punkt["id"])
        if self.folder is None:
            self._punkte[name] = punkt
            return
        _schreiben(self.folder / _VERLAUF / f"{name}.json", punkt)

    def punkt_lesen(self, punkt_id: str) -> dict[str, Any] | None:
        """Der Plan eines Punkts - ``None``, wenn es ihn nicht (mehr) gibt
        oder er die Prüfung nicht besteht."""
        if not haus3dplan.bild_id_gueltig(punkt_id):
            return None
        if self.folder is None:
            roh: Any = self._punkte.get(punkt_id)
        else:
            roh = _lesen(self.folder / _VERLAUF / f"{punkt_id}.json")
        treffer = _punkt_aus(roh, punkt_id)
        return None if treffer is None else treffer[1]

    def punkt_loeschen(self, punkt_id: str) -> None:
        if not haus3dplan.bild_id_gueltig(punkt_id):
            return
        if self.folder is None:
            self._punkte.pop(punkt_id, None)
            return
        _still_weg(self.folder / _VERLAUF / f"{punkt_id}.json")

    # ── Bilder ─────────────────────────────────────────────────────────

    def bilder(self) -> dict[str, int]:
        """Welche Bilder da liegen und wie gross jedes ist (Zeichen)."""
        return dict(self._bildgroessen)

    def bild_lesen(self, image_id: str) -> str | None:
        """Ein Bild als Data-URL - ``None``, wenn es fehlt **oder nicht
        stimmt**. Was hier herausgeht, setzt die Oberfläche in ein
        ``<img>``."""
        if not haus3dplan.bild_id_gueltig(image_id):
            return None
        if self.folder is None:
            eintrag = self._bilder.get(image_id)
            data: Any = eintrag[0] if eintrag else None
        else:
            roh = _lesen(self.folder / _BILDER / f"{image_id}.json")
            data = roh.get("data") if isinstance(roh, dict) else None
        return data if haus3dplan.bild_gueltig(data) else None

    def bild_schreiben(self, image_id: str, data: str) -> None:
        if self.folder is None:
            self._bilder[image_id] = (data, time.time())
        else:
            _schreiben(self.folder / _BILDER / f"{image_id}.json", {"data": data})
        self._bildgroessen[image_id] = len(data)

    def bild_loeschen(self, image_id: str) -> bool:
        if not haus3dplan.bild_id_gueltig(image_id):
            return False
        self._bildgroessen.pop(image_id, None)
        if self.folder is None:
            return self._bilder.pop(image_id, None) is not None
        return _still_weg(self.folder / _BILDER / f"{image_id}.json")

    def aufraeumen(self, behalten: set[str], jetzt: float | None = None) -> int:
        """Bilder wegwerfen, die niemand mehr nennt. Gibt zurück, wie viele.

        Nur beim Start gerufen, und nie etwas Junges (``BILD_FRIST``):
        Ein eben hochgeladenes Bild nennt noch kein Plan. Im Ordner der
        Bilder liegt nichts anderes - auch der Rest eines abgebrochenen
        Schreibens geht deshalb nach einem Tag mit.
        """
        jetzt = time.time() if jetzt is None else jetzt
        grenze = jetzt - BILD_FRIST
        weg = 0
        if self.folder is None:
            for name, (_, zeit) in list(self._bilder.items()):
                if name not in behalten and zeit < grenze:
                    del self._bilder[name]
                    self._bildgroessen.pop(name, None)
                    weg += 1
            return weg
        for datei in _dateien(self.folder / _BILDER):
            ist_bild = datei.suffix == ".json" and haus3dplan.bild_id_gueltig(datei.stem)
            if ist_bild and datei.stem in behalten:
                continue
            try:
                if datei.stat().st_mtime >= grenze:
                    continue
            except OSError:
                continue
            if _still_weg(datei):
                weg += 1
                if ist_bild:
                    self._bildgroessen.pop(datei.stem, None)
        return weg

    def reste_wegraeumen(self) -> int:
        """Zwischendateien wegnehmen, die ein Absturz mitten im Schreiben
        neben Plan, Kennbuch und Punkten hinterlassen hat. Gibt zurück,
        wie viele.

        ``_schreiben`` räumt seine Zwischendatei nur weg, wenn es die
        Ausnahme noch erlebt. Stirbt der Hub zwischen Zwischendatei und
        Umbenennen (Stromausfall, ``kill -9``), bleibt sie liegen - bis zu
        vier Megabyte, in jeder täglichen Sicherung und nach dem
        Zurückspielen wieder da. Im Ordner der Bilder nimmt ``aufraeumen``
        so etwas nach einem Tag mit; hier nähme es nie jemand weg.

        Ohne Frist, anders als bei den Bildern: Gerufen wird beim Start
        unter der Sperre des Dienstes, da schreibt niemand - und eine
        Zwischendatei nennt kein Plan, auf den man warten müsste.
        """
        if self.folder is None:
            return 0
        weg = 0
        for ordner_ in (self.folder, self.folder / _VERLAUF):
            for datei in _dateien(ordner_, _ist_zwischendatei):
                if _still_weg(datei):
                    weg += 1
        return weg

    # ── Kennbuch ───────────────────────────────────────────────────────

    def kennungen_schreiben(self, kennbuch: dict[str, str], raeume_offen: dict[str, str]) -> None:
        inhalt = {"geraete": dict(kennbuch), "raeume_offen": dict(raeume_offen)}
        if self.folder is None:
            self._kennungen = inhalt
            return
        _schreiben(self.folder / _KENNUNGEN, inhalt)

    # ── Bildschirme (Punkt 787) ────────────────────────────────────────

    def bildschirme_lesen(self) -> Any:
        """Die Einstellung der Bildschirm-Ebene, roh - ``None``, wo es sie nicht gibt.

        Eine Datei, die sich nicht lesen lässt, gilt hier als «nicht eingestellt»
        (nicht wie beim Plan als Fehler): Es steht nichts darin, was verloren
        gehen könnte, das Haus selbst bleibt unberührt, und beim nächsten
        Speichern wird sie ohnehin neu geschrieben. Geprüft wird beim Lesen
        durch den Aufrufer (``haus3dbildschirm.gespeichert_lesen``)."""
        if self.folder is None:
            return self._bildschirme or None
        return _lesen(self.folder / _BILDSCHIRME)

    def bildschirme_schreiben(self, inhalt: dict[str, Any]) -> None:
        if self.folder is None:
            self._bildschirme = dict(inhalt)
            return
        _schreiben(self.folder / _BILDSCHIRME, inhalt)
