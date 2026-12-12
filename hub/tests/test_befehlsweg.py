"""Die eine Schrittfolge der Befehle (Punkt 790): die Route tut nach dem Umbau genau, was sie vorher tat.

Gleichheit heisst hier: dieselbe Antwort, derselbe Statuscode, derselbe Eintrag im Zugriffsprotokoll und
derselbe Befehl an die Integration - je Konto und Gerät. Als Massstab steht unten eine **Abschrift der
Befehlsroute vor dem Umbau** (``alter_weg``); sie ruft dieselben Hilfen (``zugriff``, ``audit``), nur nicht
``befehlsweg``. Wird die Route künftig geändert, ohne diese Abschrift mitzunehmen, fällt es hier auf - das
ist gewollt: Eine Änderung an der Kindersperre soll jemand bewusst an beiden Stellen vornehmen.
"""

from __future__ import annotations

import inspect
from pathlib import Path

import pytest

from homepilot.core import befehlsweg, zugriff
from homepilot.core.entity import Entity, EntityKind
from homepilot.core.errors import (
    HomePilotError,
    UnknownEntityError,
    UnsupportedCommandError,
)
from homepilot.core.integration import Integration
from homepilot.core.source import as_source, user_source
from homepilot.core.users import Capability

from .folgenwelt import KUECHE, NAME, NUTZER, RAEUME, TEILZEIT, WAND, welt  # noqa: F401
from .test_haus3d_api import BESITZER, BEWOHNER, GAST, KIND, KIND_ZIMMER, PROBE, auth

SCHLOSS = "nuki.tuer"
ALARM = "alarm.anlage"
SZENE = "hue.szene_abend"
SZENE_LAMPEN = "hue.szene_lampen"
LICHT = "probefolgen.lampe"
PIN = "t-pin"


class Fremd(Integration):
    """Schreibt jeden Befehl samt Daten auf; ``scheitert`` löst einen Fehler der gewünschten Art aus."""

    def __init__(self, name: str) -> None:  # noqa: D107
        self.name = name
        self._tasks: list = []
        self._sessions: list = []
        self.befehle: list[tuple[str, str, object]] = []
        self.fehler: Exception | None = None

    async def setup(self) -> None:  # pragma: no cover
        return None

    async def handle_command(self, entity, command, data):  # type: ignore[override]
        self.befehle.append((entity.id, command, data))
        if self.fehler is not None:
            raise self.fehler


async def alter_weg(hub, user, entity_id, command, data, adresse):
    """Die Befehlsroute, wie sie vor dem Umbau war - als Funktion. Ergibt ``(status, antwort)``."""
    if not user.can(Capability.CONTROL):
        return 403, None
    entity = hub.registry.get(entity_id)
    urteil = zugriff.urteil_steuern(user, entity, entity_id)
    if entity is None or urteil.art in (zugriff.UNSICHTBAR, zugriff.VERBOTEN):
        return urteil.status, urteil.satz
    hub.audit.record(user.name, entity, f"{command} (Testmodus)" if user.sandbox else command, adresse)
    if urteil.art == zugriff.TESTMODUS:
        return 200, {"ok": True, "entity": entity.as_dict(), "sandbox": True}
    daten = data
    if user.shared and entity.integration == "alarm":
        daten = {**(data or {}), "require_pin": True}
    try:
        with as_source(user_source(user.name)):
            # Der Sonderfall der Hue-Szenen mit Lampen: Sie gehen über die Szenen-Verwaltung der Route.
            if command == "activate" and str(getattr(entity.kind, "value", entity.kind)) == "scene" and entity.state.get("lights"):
                await hub.scenes.fremde_szene(entity)
                entity = hub.registry.get(entity_id) or entity
            else:
                entity = await hub.integrations.dispatch_command(entity_id, command, daten)
    except UnknownEntityError as err:
        return 404, str(err)
    except UnsupportedCommandError as err:
        return 400, str(err)
    except HomePilotError as err:
        return 500, str(err)
    return 200, {"ok": True, "entity": entity.as_dict()}


@pytest.fixture
def haus(tmp_path):
    with welt(tmp_path) as w:
        w.fremd = {}
        for name in ("nuki", "alarm", "hue"):
            w.fremd[name] = Fremd(name)
            w.hub.integrations._integrations[name] = w.fremd[name]
        w.aufruf(w.hub.registry.remove, SCHLOSS)
        for kennung, art, integ, name, raum, befehle in (
            (SCHLOSS, EntityKind.LOCK, "nuki", "Haustür", "Flur", ["lock", "unlock"]),
            (ALARM, EntityKind.ALARM, "alarm", "Alarmanlage", None, ["arm", "disarm"]),
            (SZENE, EntityKind.SCENE, "hue", "Abend", "Wohnzimmer", ["activate"]),
            (SZENE_LAMPEN, EntityKind.SCENE, "hue", "Lampenabend", "Wohnzimmer", ["activate"]),
            (LICHT, EntityKind.LIGHT, "probefolgen", "Lampe", "Küche", ["turn_on", "turn_off"]),
        ):
            zustand: dict = {"state": "off"}
            if kennung == SZENE_LAMPEN:
                # Eine Hue-Szene, die ihre Lampen kennt: Nur sie geht über ``hub.scenes.fremde_szene``.
                zustand["lights"] = [{"id": LICHT, "on": True}]
            w.aufruf(
                w.hub.registry.add,
                Entity(id=kennung, kind=art, name=name, integration=integ, room=raum, rooms=[raum] if raum else [],
                       state=zustand, commands=befehle),
            )
        yield w


def audit(hub) -> list[tuple]:
    return [(r["user"], r["entity_id"], r["command"], r.get("address")) for r in hub.data.get("audit")]


def befehle(w) -> list:
    return [b for f in w.fremd.values() for b in f.befehle] + w.attrappe.befehle


def zuruecksetzen(w) -> None:
    w.hub.data.set("audit", [])
    for f in w.fremd.values():
        f.befehle.clear()
    w.attrappe.befehle.clear()


FAELLE = [
    ("Besitzer-Licht", BESITZER, LICHT, "turn_on", {}),
    ("Bewohner-Licht", BEWOHNER, LICHT, "turn_on", {"brightness": 50}),
    ("Bewohner-Schloss", BEWOHNER, SCHLOSS, "unlock", {}),
    ("Kind-Licht", KIND, LICHT, "turn_on", {}),
    ("Kind-Schloss", KIND, SCHLOSS, "unlock", {}),
    ("Kind-Alarmanlage", KIND, ALARM, "disarm", {}),
    ("Kind-im-Zimmer-fremdes-Licht", KIND_ZIMMER, LICHT, "turn_on", {}),
    ("Teilzeit-fremdes-Zimmer", TEILZEIT, SCHLOSS, "unlock", {}),
    ("Probekonto-Licht", PROBE, LICHT, "turn_on", {}),
    ("Probekonto-Schloss", PROBE, SCHLOSS, "unlock", {}),
    ("Wandtablet-Alarmanlage-mit-PIN", WAND, ALARM, "disarm", {"pin": "1234"}),
    ("Wandtablet-Alarmanlage-ohne-Daten", WAND, ALARM, "disarm", {}),
    ("Besitzer-Alarmanlage", BESITZER, ALARM, "disarm", {"pin": "1234"}),
    ("Besitzer-Szene", BESITZER, SZENE, "activate", {}),
    ("Besitzer-Hue-Szene-mit-Lampen", BESITZER, SZENE_LAMPEN, "activate", {}),
    ("Besitzer-unbekanntes-Geraet", BESITZER, "gibt.es_nicht", "turn_on", {}),
    ("Gast", GAST, LICHT, "turn_on", {}),
]


@pytest.mark.parametrize("fall,token,gerät,befehl,daten", FAELLE, ids=[f[0] for f in FAELLE])
def test_die_route_antwortet_und_protokolliert_wie_vor_dem_umbau(haus, fall, token, gerät, befehl, daten):
    w = haus
    user = w.hub.users.by_token(token)
    # Erst der alte Weg als Massstab, dann die Route; zwischen beiden wird alles zurückgesetzt.
    zuruecksetzen(w)
    status_alt, antwort_alt = w.aufruf(alter_weg, w.hub, user, gerät, befehl, daten, "testclient")
    audit_alt, befehle_alt = audit(w.hub), befehle(w)
    zuruecksetzen(w)
    neu = w.client.post(f"/api/entities/{gerät}/command", json={"command": befehl, "data": daten}, headers=auth(token))
    if status_alt == 200:
        assert neu.status_code == 200 and neu.json() == antwort_alt
    else:
        assert neu.status_code == status_alt
        if antwort_alt is not None:
            assert neu.json() == {"detail": antwort_alt}
    # Der Eintrag im Protokoll trägt die Adresse des Aufrufers; der alte Weg bekam hier einen festen Wert.
    assert [r[:3] for r in audit(w.hub)] == [r[:3] for r in audit_alt]
    assert befehle(w) == befehle_alt


def test_der_befehl_geht_mit_dem_konto_als_quelle_an_die_integration_und_danach_ist_die_quelle_wieder_frei(haus, monkeypatch):
    """Im Verlauf des Geräts steht, **wer** es schaltete (``core/source``). Ohne die Quelle stünde dort «Gerät» -
    ein Sprung der Musik liesse sich nicht mehr einem Konto zuordnen."""
    from homepilot.core import source

    w = haus
    gesehen = []
    echt = w.hub.integrations.dispatch_command

    async def spaeter(entity_id, command, daten):
        gesehen.append(source.current())
        return await echt(entity_id, command, daten)

    monkeypatch.setattr(w.hub.integrations, "dispatch_command", spaeter)
    user = w.hub.users.by_token(BESITZER)
    antwort = w.client.post(f"/api/entities/{LICHT}/command", json={"command": "turn_on", "data": {}}, headers=auth(BESITZER))
    assert antwort.status_code == 200
    assert gesehen == [user_source(user.name)]
    assert source.current() == source.DEVICE


@pytest.mark.parametrize(
    "fehler,status",
    [(UnknownEntityError("weg"), 404), (UnsupportedCommandError("nuki.tuer", "unlock"), 400), (HomePilotError("kaputt"), 500)],
)
def test_ein_fehler_der_integration_wird_wie_vorher_zu_404_400_und_500(haus, fehler, status):
    w = haus
    w.fremd["nuki"].fehler = fehler
    antwort = w.client.post(f"/api/entities/{SCHLOSS}/command", json={"command": "unlock", "data": {}}, headers=auth(BESITZER))
    assert antwort.status_code == status and antwort.json() == {"detail": str(fehler)}


def test_eine_hue_szene_mit_lampen_geht_ueber_die_szenenverwaltung_und_eine_ohne_lampen_direkt_an_die_integration(haus, monkeypatch):
    """Der Sonderfall wanderte mit der Schrittfolge in ``befehlsweg``; ohne diesen Test hielt ihn nichts fest (die
    Mutation «and entity.state.get('lights')» → «and False» blieb grün - schon vor dem Umbau)."""
    w = haus
    ueber_verwaltung: list[str] = []
    echt = w.hub.scenes.fremde_szene

    async def merken(entity):
        ueber_verwaltung.append(entity.id)
        return await echt(entity)

    monkeypatch.setattr(w.hub.scenes, "fremde_szene", merken)
    for kennung in (SZENE_LAMPEN, SZENE):
        antwort = w.client.post(
            f"/api/entities/{kennung}/command", json={"command": "activate", "data": {}}, headers=auth(BESITZER)
        )
        assert antwort.status_code == 200
    assert ueber_verwaltung == [SZENE_LAMPEN]
    # Beide Szenen erreichen die Hue-Integration, und zwar mit ``activate``.
    assert [(b[0], b[1]) for b in w.fremd["hue"].befehle] == [(SZENE_LAMPEN, "activate"), (SZENE, "activate")]


def test_am_wandtablet_geht_die_alarmanlage_nur_mit_pflicht_pin_an_die_integration(haus):
    w = haus
    w.client.post(f"/api/entities/{ALARM}/command", json={"command": "disarm", "data": {"pin": "1"}}, headers=auth(WAND))
    assert w.fremd["alarm"].befehle[-1][2] == {"pin": "1", "require_pin": True}
    w.client.post(f"/api/entities/{ALARM}/command", json={"command": "disarm", "data": {"pin": "1"}}, headers=auth(BESITZER))
    assert w.fremd["alarm"].befehle[-1][2] == {"pin": "1"}


def test_das_probierkonto_erreicht_nie_eine_integration_aber_das_protokoll_steht(haus):
    w = haus
    zuruecksetzen(w)
    antwort = w.client.post(f"/api/entities/{LICHT}/command", json={"command": "turn_on", "data": {}}, headers=auth(PROBE))
    assert antwort.status_code == 200 and antwort.json()["sandbox"] is True
    assert befehle(w) == []
    assert audit(w.hub)[0][2] == "turn_on (Testmodus)"


# ── Die Schrittfolge selbst ────────────────────────────────────────────────


def test_das_protokoll_traegt_ohne_zusatz_genau_den_alten_text_und_mit_zusatz_den_ausloeser():
    assert befehlsweg.protokollbefehl("play", False) == "play"
    assert befehlsweg.protokollbefehl("play", True) == "play (Testmodus)"
    assert befehlsweg.protokollbefehl("play_on", False, "folgt der Bewegung") == "play_on (folgt der Bewegung)"
    assert befehlsweg.protokollbefehl("play_on", True, "folgt der Bewegung") == "play_on (folgt der Bewegung, Testmodus)"


def test_befehlsdaten_haengt_die_pin_pflicht_nur_am_wandtablet_und_nur_an_die_alarmanlage():
    from homepilot.core.users import Role, User

    wand = User(name="W", role=Role.RESIDENT, token="t", shared=True)
    haus_user = User(name="H", role=Role.RESIDENT, token="t")
    alarm = Entity(id="a", kind=EntityKind.ALARM, name="A", integration="alarm")
    licht = Entity(id="l", kind=EntityKind.LIGHT, name="L", integration="demo")
    assert befehlsweg.befehlsdaten(wand, alarm, {"pin": "1"}) == {"pin": "1", "require_pin": True}
    assert befehlsweg.befehlsdaten(wand, alarm, None) == {"require_pin": True}
    assert befehlsweg.befehlsdaten(wand, licht, {"x": 1}) == {"x": 1}
    assert befehlsweg.befehlsdaten(haus_user, alarm, {"pin": "1"}) == {"pin": "1"}


def test_mit_gegen_wird_jede_genannte_box_geprueft_und_nicht_der_zuspieler(haus):
    """Teilzeit sieht das Radio nie (es steht in keinem Zimmer) - und darf doch die Musik zwischen ihren Boxen umziehen."""
    from .folgenwelt import RADIO, WOHNEN

    w = haus
    karin = w.hub.users.by_name("Karin")
    ohne = w.aufruf(lambda: befehlsweg.befehl_ausfuehren(w.hub, karin, RADIO, "play_on", {"device": NAME[WOHNEN]}))
    assert ohne.status == 404
    mit = w.aufruf(
        lambda: befehlsweg.befehl_ausfuehren(
            w.hub, karin, RADIO, "play_on", {"device": NAME[WOHNEN]}, zusatz="folgt der Bewegung", gegen=[KUECHE, WOHNEN]
        )
    )
    assert mit.ok


def test_mit_gegen_scheitert_der_befehl_schon_an_einer_unsichtbaren_box(haus):
    from .folgenwelt import FLUR, RADIO, WOHNEN

    w = haus
    karin = w.hub.users.by_name("Karin")  # sieht Küche und Wohnzimmer, nicht den Flur
    aus = w.aufruf(
        lambda: befehlsweg.befehl_ausfuehren(
            w.hub, karin, RADIO, "play_on", {"device": NAME[FLUR]}, gegen=[WOHNEN, FLUR]
        )
    )
    assert aus.status == 404
    assert w.attrappe.play_on() == []


def test_mit_gegen_traegt_das_protokoll_den_zusatz(haus):
    from .folgenwelt import RADIO, WOHNEN

    w = haus
    stefan = w.hub.users.by_name("Stefan")
    zuruecksetzen(w)
    aus = w.aufruf(
        lambda: befehlsweg.befehl_ausfuehren(
            w.hub, stefan, RADIO, "play_on", {"device": NAME[WOHNEN]}, zusatz="folgt der Bewegung", gegen=[KUECHE, WOHNEN]
        )
    )
    assert aus.ok
    assert audit(w.hub)[0][:3] == ("Stefan", RADIO, "play_on (folgt der Bewegung)")


def test_mit_gegen_gilt_die_kindersperre_und_das_probierkonto_an_den_boxen(haus):
    from .folgenwelt import RADIO, WOHNEN

    w = haus
    zuruecksetzen(w)
    probe = w.hub.users.by_name("Probe")
    aus = w.aufruf(
        lambda: befehlsweg.befehl_ausfuehren(w.hub, probe, RADIO, "play_on", {"device": NAME[WOHNEN]}, gegen=[KUECHE, WOHNEN])
    )
    assert aus.ok and aus.testmodus
    assert w.attrappe.play_on() == []
    assert audit(w.hub)[0][2] == "play_on (Testmodus)"


# ── Wächter ────────────────────────────────────────────────────────────────


def test_die_befehlsroute_enthaelt_die_schrittfolge_nicht_mehr_selbst():
    quelle = Path(inspect.getsourcefile(__import__("homepilot.api.routes.entities", fromlist=["x"]))).read_text(encoding="utf-8")
    anfang = quelle.index('@app.post("/api/entities/{entity_id}/command")')
    ende = quelle.index('@app.put("/api/entities/{entity_id}/room")')
    roh = quelle[anfang:ende]
    assert "befehlsweg.befehl_ausfuehren" in roh
    for verboten in ("dispatch_command", "audit.record", "urteil_steuern", "as_source"):
        assert verboten not in roh, f"{verboten} gehört in core/befehlsweg.py, nicht in die Route"


def code_woerter(modul: str) -> set[str]:
    """Alles, was im Code eines Moduls als Name, Attribut oder Text vorkommt - ohne Kommentare und Docstrings.

    Ein Wächter, der den Quelltext durchsucht, soll den Code treffen, nicht die Erklärung, warum etwas nicht
    benutzt wird."""
    import ast

    pfad = Path(inspect.getsourcefile(__import__(modul, fromlist=["x"])))
    baum = ast.parse(pfad.read_text(encoding="utf-8"))
    doku = {
        id(n.body[0].value)
        for n in ast.walk(baum)
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        and n.body
        and isinstance(n.body[0], ast.Expr)
        and isinstance(getattr(n.body[0], "value", None), ast.Constant)
    }
    woerter: set[str] = set()
    for n in ast.walk(baum):
        if isinstance(n, ast.Name):
            woerter.add(n.id)
        elif isinstance(n, ast.Attribute):
            woerter.add(n.attr)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doku:
            woerter.add(n.value)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            woerter.update(a.name for a in n.names)
            if isinstance(n, ast.ImportFrom) and n.module:
                woerter.add(n.module)
    return woerter


def test_der_folgendienst_greift_nie_selbst_an_die_integrationen_sondern_ruft_nur_die_gemeinsame_funktion():
    woerter = code_woerter("homepilot.core.haus3dfolgendienst")
    assert "befehl_ausfuehren" in woerter and "befehlsweg" in woerter
    for verboten in (
        "dispatch_command", "handle_command", "verschieben", "move", "record", "as_source", "durchsage_zurueck",
        "zustand_merken", "durchsage", "favorites", "integrations",
    ):
        assert verboten not in woerter, f"Der Dienst darf {verboten!r} nicht benutzen"
    assert not any("/api/" in w for w in woerter)


def test_der_dienst_befiehlt_nur_play_on_nie_schloss_oder_alarmanlage():
    woerter = code_woerter("homepilot.core.haus3dfolgendienst")
    assert {"unlock", "lock", "disarm", "arm", "open", "close"} & woerter == set()
    assert "play_on" in woerter
