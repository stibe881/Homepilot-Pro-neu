"""3D-Haus: der Dienst hinter der Oberfläche (Punkt 782).

Geprüft am echten Hub mit der Demo-Integration und einer Datendatei in
``tmp_path`` - was die Oberfläche auf jeden Befehl bekommt, wer was darf,
und die Regeln, die man dem Code nicht ansieht: eine Sperre um alles
Schreibende, ``stop()`` schreibt nichts, Abwesenheit löscht nie aus dem
Kennbuch, verglichen wird nur mit gesetztem ``meta_provider``, und ein
umbenannter Raum zieht erst mit der neuen Raumliste um.
"""

import asyncio
import contextlib
import json
import logging
import os
import re
import tarfile
import threading
import time
from pathlib import Path

import pytest

from homepilot.core import haus3d
from homepilot.core import haus3dplan as p
from homepilot.core.haus3ddienst import (
    EREIGNIS,
    Haus3dDienst,
    alte_kennungen,
    darf_zeichnen,
)
from homepilot.core.haus3dplan import PlanFehler
from homepilot.core.hub import Hub
from homepilot.core.users import User

from .conftest import make_config

N = "neonplan3d/"
BILD = "data:image/png;base64,iVBORw0KGgo="
TAG = 24 * 3600.0
LOG = "homepilot.core.haus3ddienst"

# Die Kaffeemaschine der Demo-Integration: eine Steckdose, aus der man in
# der App ein Licht machen kann («Was ist das?», Punkt 757).
KAFFEE = "demo.switch_coffee"
KAFFEE_SCHALTER = "switch.demo_switch_coffee"
KAFFEE_LICHT = "light.demo_switch_coffee"
STUBE = "light.demo_light_livingroom"
#: Die Eckpunkte eines Zimmers, wie der Editor sie ablegt: eine Liste von Zahlenpaaren.
ZIMMER = [[0, 0], [4, 0], [4, 3], [0, 3]]


def haus(*geraete, raeume=1, bereich=None, hintergrund=None, bilder=()):
    """Ein Plan mit einem Stockwerk, wie die Oberfläche ihn schickt."""
    stockwerk = {
        "id": "eg",
        "name": "Erdgeschoss",
        # Mit Eckpunkten und Namen, Möbel mit Art: Ohne sie lädt die Oberfläche den Plan
        # nicht, und der Hub nimmt ihn deshalb nicht mehr an (``haus3dplan._gestalt``).
        "rooms": [
            {"id": f"r{n}", "name": f"Raum {n + 1}", "area_id": bereich, "points": ZIMMER}
            for n in range(raeume)
        ],
        "placements": [{"id": f"g{n}", "entity_id": k} for n, k in enumerate(geraete)],
        "furniture": [{"id": "rahmen", "type": "frame", "pictures": [{"image": b} for b in bilder]}],
        "openings": [],
    }
    if hintergrund:
        stockwerk["background"] = {"image_id": hintergrund}
    return {**p.leerer_plan(), "floors": [stockwerk]}


def neuer_hub(tmp_path, **mehr):
    return Hub(make_config(data_file=str(tmp_path / "homepilot-data.json"), **mehr))


@contextlib.asynccontextmanager
async def laufend(tmp_path, **mehr):
    """Ein Hub von Start bis Halt - für die Fälle, die einen Neustart brauchen."""
    hub = neuer_hub(tmp_path, **mehr)
    await hub.start()
    try:
        yield hub
    finally:
        await hub.stop()


@pytest.fixture
async def zuhause(tmp_path):
    async with laufend(tmp_path) as hub:
        yield hub


@pytest.fixture
def ordner(tmp_path):
    return tmp_path / "haus3d"


async def ruf(hub, befehl, *, admin=True, benutzer="Stefan", **felder):
    return await hub.haus3d.ruf({"type": N + befehl, **felder}, admin=admin, benutzer=benutzer)


async def speichern(hub, gezeichnet, /, **felder):
    return await ruf(hub, "building/save", building=gezeichnet, **felder)


async def art_setzen(hub, kennung, art):
    """«Was ist das?» in der App - und warten, bis der Plan nachgezogen ist.

    Der Umzug läuft im Hintergrund: Der Bus soll nicht auf die Platte des
    3D-Hauses warten.
    """
    await hub.set_entity_meta(kennung, device_art=art)
    await hub.haus3d.abwarten()


async def art_melden(hub, kennung, art):
    """Die Art setzen, **während** jemand die Sperre des Dienstes hält.

    Mit einer Frist: Wartete der Bus wieder auf den Umzug, hinge der Test
    sonst für immer, statt rot zu werden.
    """
    await asyncio.wait_for(hub.set_entity_meta(kennung, device_art=art), timeout=5)


async def absage(hub, befehl, **felder):
    with pytest.raises(PlanFehler) as fehler:
        await ruf(hub, befehl, **felder)
    return fehler.value


async def punkte(hub):
    return (await ruf(hub, "history/list"))["snapshots"]


def mithoeren(hub):
    gehoert = []
    hub.bus.subscribe(EREIGNIS, lambda _typ, daten: gehoert.append(daten))
    return gehoert


def uhr_stellen(hub, zeit):
    """Die Uhr des Dienstes anhalten; ``stand[0]`` stellt sie weiter."""
    stand = [zeit]
    hub.haus3d.uhr = lambda: stand[0]
    return stand


def lesen(datei):
    return json.loads(datei.read_text("utf-8"))


def buch(ordner):
    return lesen(ordner / "kennungen.json")["geraete"]


def abbild(ordner):
    """Der ganze Ordner, Datei für Datei - um zu sehen, ob sich etwas tat."""
    return {
        str(datei.relative_to(ordner)): datei.read_bytes()
        for datei in sorted(ordner.rglob("*"))
        if datei.is_file()
    }


def altern(datei, tage):
    damals = time.time() - tage * TAG
    os.utime(datei, (damals, damals))


def sperren(monkeypatch, *dateien):
    """Diese Dateien sind da, lassen sich aber nicht lesen (EACCES).

    Über ``Path.read_text`` statt über die Rechte: Die Tests laufen auch
    als root, und root liest an jedem Modus vorbei.
    """
    echt = Path.read_text
    gesperrt = {Path(datei) for datei in dateien}

    def read_text(self, *args, **kwargs):
        if self in gesperrt:
            raise PermissionError(13, "Permission denied", str(self))
        return echt(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read_text)


def nicht_auflistbar(monkeypatch, *ordner_):
    """Diese Ordner sind da, lassen sich aber nicht auflisten (EACCES).

    Wie ``sperren``: über ``Path`` statt über die Rechte, weil root an
    jedem Modus vorbeiliest. ``iterdir`` wirft, ``glob`` findet - wie das
    echte - einfach nichts, ohne Fehler.
    """
    echt_iterdir, echt_glob = Path.iterdir, Path.glob
    gesperrt = {Path(ordner_) for ordner_ in ordner_}

    def iterdir(self):
        if self in gesperrt:
            raise PermissionError(13, "Permission denied", str(self))
        return echt_iterdir(self)

    def glob(self, *args, **kwargs):
        if self in gesperrt:
            return iter(())
        return echt_glob(self, *args, **kwargs)

    monkeypatch.setattr(Path, "iterdir", iterdir)
    monkeypatch.setattr(Path, "glob", glob)


def nicht_durchsuchbar(monkeypatch, *ordner_):
    """Diese Ordner lassen sich auflisten, aber nicht durchsuchen (0444, EACCES).

    Die Namen sind da, jedes ``stat`` auf einen Eintrag scheitert - und mit
    ihm ``is_file()``, das unter Python 3.12 (das Abbild) ``PermissionError``
    wirft. Über ``Path`` statt über die Rechte, weil root an jedem Modus
    vorbeiliest.
    """
    echt = {name: getattr(Path, name) for name in ("is_file", "stat", "unlink")}
    gesperrt = {Path(ordner_) for ordner_ in ordner_}

    def nachgeahmt(name):
        def ersatz(self, *args, **kwargs):
            if self.parent in gesperrt:
                raise PermissionError(13, "Permission denied", str(self))
            return echt[name](self, *args, **kwargs)

        monkeypatch.setattr(Path, name, ersatz)

    for name in echt:
        nachgeahmt(name)


def geraete_im_plan(building):
    return [g["entity_id"] for g in building["floors"][0]["placements"]]


def logzeilen(caplog):
    return [zeile.getMessage() for zeile in caplog.records if zeile.name == LOG]


# ── Holen und Speichern ─────────────────────────────────────────────────


async def test_ein_neues_haus_ist_leer_und_hat_die_revision_null(zuhause):
    antwort = await ruf(zuhause, "building/get")
    assert antwort == {"building": p.leerer_plan(), "revision": 0, "plan": "main"}
    # Kein ``version`` neben dem Plan: Die Oberfläche vergliche es mit ihrer
    # eigenen Fassung und verlangte einen Neustart von Home Assistant.
    assert "version" not in antwort


async def test_speichern_zaehlt_die_revision_hoch_und_meldet_es_auf_dem_bus(zuhause, ordner):
    gehoert = mithoeren(zuhause)
    assert await speichern(zuhause, haus(STUBE), base_revision=0) == {"revision": 1}
    assert await speichern(zuhause, haus(STUBE, raeume=2), base_revision=1) == {"revision": 2}
    assert gehoert == [{"plan": "main", "revision": 1}, {"plan": "main", "revision": 2}]
    assert await ruf(zuhause, "building/get") == {
        "building": haus(STUBE, raeume=2),
        "revision": 2,
        "plan": "main",
    }
    assert lesen(ordner / "plan-main.json") == {"revision": 2, "building": haus(STUBE, raeume=2)}


async def test_eine_speicherung_auf_veraltetem_stand_wird_abgelehnt(zuhause, ordner):
    """Zwei Tablets: Das zweite hat noch den Stand von vorhin."""
    await speichern(zuhause, haus(raeume=1), base_revision=0)
    gehoert = mithoeren(zuhause)
    fehler = await absage(zuhause, "building/save", building=haus(raeume=7), base_revision=0)
    assert fehler.code == "stale_plan"
    assert "Revision 1" in fehler.message
    assert (await ruf(zuhause, "building/get"))["building"] == haus(raeume=1)
    assert lesen(ordner / "plan-main.json")["revision"] == 1
    assert gehoert == []


async def test_speichern_ohne_base_revision_wird_angenommen(zuhause):
    """Zwei Speicherwege der Oberfläche (aus der 3D-Ansicht) schicken keine."""
    assert await speichern(zuhause, haus(raeume=1)) == {"revision": 1}
    assert await speichern(zuhause, haus(raeume=2)) == {"revision": 2}
    assert await speichern(zuhause, haus(raeume=3), base_revision=None) == {"revision": 3}
    assert (await ruf(zuhause, "building/get"))["building"] == haus(raeume=3)


async def test_zwei_gleichzeitige_speicherungen_genau_eine_gewinnt(zuhause, ordner):
    """Zwischen «stimmt die Revision noch?» und dem fertigen Schreiben liegt
    ein ``await``. Ohne die Sperre bestünden beide die Prüfung, bekämen
    beide die Revision 1, und eine überschriebe die andere still."""
    ablage = zuhause.haus3d._ablage
    echt = ablage.plan_schreiben

    def langsam(revision, building):
        time.sleep(0.05)
        echt(revision, building)

    ablage.plan_schreiben = langsam
    gehoert = mithoeren(zuhause)
    ergebnisse = await asyncio.gather(
        speichern(zuhause, haus(raeume=1), base_revision=0),
        speichern(zuhause, haus(raeume=2), base_revision=0),
        return_exceptions=True,
    )
    assert [e for e in ergebnisse if isinstance(e, dict)] == [{"revision": 1}]
    assert [e.code for e in ergebnisse if isinstance(e, PlanFehler)] == ["stale_plan"]
    # Und es gilt der Plan dessen, der gewonnen hat - im Speicher wie auf der Platte.
    gewinner = haus(raeume=1) if isinstance(ergebnisse[0], dict) else haus(raeume=2)
    assert await ruf(zuhause, "building/get") == {
        "building": gewinner, "revision": 1, "plan": "main",
    }
    assert lesen(ordner / "plan-main.json") == {"revision": 1, "building": gewinner}
    assert gehoert == [{"plan": "main", "revision": 1}]


async def test_gleichzeitige_speicherungen_ohne_base_revision_bekommen_jede_ihre_revision(
    zuhause, ordner
):
    ablage = zuhause.haus3d._ablage
    echt = ablage.plan_schreiben

    def langsam(revision, building):
        time.sleep(0.01)
        echt(revision, building)

    ablage.plan_schreiben = langsam
    ergebnisse = await asyncio.gather(
        *(speichern(zuhause, haus(raeume=n)) for n in range(1, 7))
    )
    assert sorted(e["revision"] for e in ergebnisse) == [1, 2, 3, 4, 5, 6]
    stand = await ruf(zuhause, "building/get")
    assert stand["revision"] == 6
    # Was im Speicher gilt, liegt auch auf der Platte - nicht der Plan eines anderen.
    assert lesen(ordner / "plan-main.json") == {"revision": 6, "building": stand["building"]}


@pytest.mark.parametrize("basis", ["0", True, 0.5, [0], {"n": 0}])
async def test_eine_revision_die_keine_ganze_zahl_ist_wird_abgelehnt(zuhause, basis):
    fehler = await absage(zuhause, "building/save", building=haus(), base_revision=basis)
    assert fehler.code == "invalid_format"
    assert (await ruf(zuhause, "building/get"))["revision"] == 0


async def test_ein_feld_das_der_hub_nicht_kennt_ist_kein_fehler(zuhause):
    """Die Oberfläche schickt mit jeder Fassung neue Felder. Wiese der Hub
    sie ab, läse sie das als «Backend zu alt» - und schickte die Speicherung
    ohne ``base_revision`` noch einmal."""
    antwort = await speichern(zuhause, haus(), base_revision=0, id=17, client="tablet", neu={})
    assert antwort == {"revision": 1}


@pytest.mark.parametrize(
    "plan",
    [
        None,
        "kein Plan",
        [],
        {},
        {"floors": "eg"},
        {"floors": [{"rooms": [], "placements": [], "furniture": []}]},
        {"floors": [{"rooms": [None], "placements": [], "furniture": [], "openings": []}]},
        {"floors": [{"rooms": [], "placements": [{}], "furniture": [], "openings": []}]},
        {"floors": [], "hoehe": float("nan")},
    ],
)
async def test_was_kein_plan_ist_wird_nicht_abgelegt(zuhause, ordner, plan):
    await speichern(zuhause, haus(raeume=1))
    fehler = await absage(zuhause, "building/save", building=plan, base_revision=1)
    assert fehler.code == "invalid_format"
    assert await ruf(zuhause, "building/get") == {
        "building": haus(raeume=1), "revision": 1, "plan": "main",
    }
    assert lesen(ordner / "plan-main.json")["revision"] == 1


async def test_ein_plan_ueber_der_groessengrenze_wird_abgelehnt(zuhause, monkeypatch):
    monkeypatch.setattr(p, "MAX_PLAN_ZEICHEN", 500)
    assert (await absage(zuhause, "building/save", building=haus(raeume=40))).code == "too_large"
    zu_viele = {**p.leerer_plan(), "floors": haus()["floors"] * 21}
    assert (await absage(zuhause, "building/save", building=zu_viele)).code == "too_large"
    assert (await ruf(zuhause, "building/get"))["revision"] == 0


async def test_einen_anderen_plan_als_den_hauptplan_gibt_es_nicht(zuhause):
    assert (await absage(zuhause, "building/get", plan="garten")).code == "not_found"
    fehler = await absage(zuhause, "building/save", plan="garten", building=haus())
    assert fehler.code == "not_found"
    assert (await absage(zuhause, "history/list", plan="garten")).code == "not_found"
    assert (await ruf(zuhause, "building/get"))["revision"] == 0
    # Die Oberfläche lässt das Feld für den Hauptplan weg - nennen darf sie ihn.
    assert await speichern(zuhause, haus(), plan="main") == {"revision": 1}
    assert (await ruf(zuhause, "building/get", plan="main"))["revision"] == 1


async def test_ein_zuhoerer_darf_im_ereignis_selbst_wieder_schreiben(zuhause):
    """Gemeldet wird nach der Sperre. Unter ihr wartete ein Zuhörer, der
    selbst etwas ablegt, auf sich selbst - für immer."""

    async def nachfassen(_typ, daten):
        if daten["revision"] == 1:
            await ruf(zuhause, "history/snapshot")

    zuhause.bus.subscribe(EREIGNIS, nachfassen)
    await asyncio.wait_for(speichern(zuhause, haus()), timeout=5)
    assert len(await punkte(zuhause)) == 1


async def test_stand_plan_sagt_die_revision_und_ob_schon_gezeichnet_ist(zuhause):
    assert zuhause.haus3d.stand_plan() == {"revision": 0, "leer": True}
    await speichern(zuhause, p.leerer_plan())
    assert zuhause.haus3d.stand_plan() == {"revision": 1, "leer": True}
    await speichern(zuhause, haus())
    assert zuhause.haus3d.stand_plan() == {"revision": 2, "leer": False}


# ── Wer darf ────────────────────────────────────────────────────────────


def test_zeichnen_darf_wer_geraete_einrichten_darf_und_kein_probierkonto_ist():
    assert darf_zeichnen(User("Stefan", "besitzer", "t"))
    assert darf_zeichnen(User("Livia", "bewohner", "t"))
    assert not darf_zeichnen(User("Mia", "kind", "t"))
    assert not darf_zeichnen(User("Besuch", "gast", "t"))
    # Ein gespeicherter Plan ist gespeichert - «nur zum Schein» gibt es hier nicht.
    assert not darf_zeichnen(User("Probe", "besitzer", "t", sandbox=True))
    assert not darf_zeichnen(User("Probe", "bewohner", "t", sandbox=True))


@pytest.mark.parametrize("befehl", sorted(p.NUR_ADMIN))
async def test_wer_nicht_zeichnen_darf_aendert_nichts_und_bekommt_das_haus_nicht_am_stueck(
    zuhause, ordner, befehl, caplog
):
    """Der Dienst setzt es durch - er verlässt sich nicht darauf, dass die
    Oberfläche den Editor ausblendet."""
    await speichern(zuhause, haus(raeume=1, bilder=("pic_abcd1234",)))
    await ruf(zuhause, "image/set", image_id="pic_abcd1234", data=BILD)
    await ruf(zuhause, "history/snapshot")
    punkt = (await punkte(zuhause))[0]["id"]
    vorher = abbild(ordner)
    gehoert = mithoeren(zuhause)
    with caplog.at_level(logging.WARNING, logger=LOG), pytest.raises(PlanFehler) as fehler:
        await zuhause.haus3d.ruf(
            {
                "type": befehl,
                "building": haus(raeume=9),
                "image_id": "pic_abcd1234",
                "data": BILD + "AAAA",
                "snapshot_id": punkt,
            },
            admin=False,
            benutzer="Besuch",
        )
    assert (fehler.value.code, fehler.value.message) == ("unauthorized", p.SATZ_KEIN_RECHT)
    assert abbild(ordner) == vorher
    assert gehoert == []
    assert (await ruf(zuhause, "building/get"))["revision"] == 1
    assert any(
        zeile.startswith("haus3d ereignis=abgelehnt ")
        and "benutzer=Besuch" in zeile
        and f"befehl={befehl}" in zeile
        for zeile in logzeilen(caplog)
    )


async def test_ansehen_darf_jeder_der_vor_dem_haus_steht(zuhause):
    await speichern(zuhause, haus(STUBE, hintergrund="img_ab12cd34"))
    await ruf(zuhause, "image/set", image_id="img_ab12cd34", data=BILD)
    plan = await ruf(zuhause, "building/get", admin=False, benutzer="Besuch")
    assert plan == {"building": haus(STUBE, hintergrund="img_ab12cd34"), "revision": 1, "plan": "main"}
    bild = await ruf(zuhause, "image/get", admin=False, benutzer="Besuch", image_id="img_ab12cd34")
    assert bild == {"data": BILD}
    assert (await ruf(zuhause, "plans/list", admin=False))["plans"][0]["id"] == "main"


# ── Logzeilen ───────────────────────────────────────────────────────────


async def test_jeder_schreibende_ruf_schreibt_eine_logzeile(zuhause, caplog):
    """Wer, was, welche Revision - sonst ist ein überschriebener Plan am
    nächsten Morgen nicht mehr zu erklären."""

    async def zeile_nach(befehl, **felder):
        caplog.clear()
        with caplog.at_level(logging.INFO, logger=LOG):
            await ruf(zuhause, befehl, benutzer="Livia", **felder)
        return logzeilen(caplog)

    def steht(zeilen, ereignis, *teile):
        return any(
            zeile.startswith(f"haus3d ereignis={ereignis} ")
            and "benutzer=Livia" in zeile
            and all(teil in zeile for teil in teile)
            for zeile in zeilen
        )

    zeilen = await zeile_nach("building/save", building=haus(bilder=("pic_abcd1234",)))
    assert steht(zeilen, "gespeichert", "revision=1", "stockwerke=1", "raeume=1"), zeilen
    zeilen = await zeile_nach("image/set", image_id="pic_abcd1234", data=BILD)
    assert steht(zeilen, "bild_abgelegt", "bild=pic_abcd1234"), zeilen
    zeilen = await zeile_nach("history/snapshot")
    assert steht(zeilen, "punkt_angelegt", "revision=1"), zeilen
    # Das Bild nennt jetzt ein Wiederherstellungspunkt - es bleibt, und das steht da.
    zeilen = await zeile_nach("image/delete", image_id="pic_abcd1234")
    assert steht(zeilen, "bild_bleibt", "bild=pic_abcd1234"), zeilen
    zeilen = await zeile_nach("image/delete", image_id="img_anderes1")
    assert steht(zeilen, "bild_entfernt", "bild=img_anderes1", "gab_es=nein"), zeilen
    zeilen = await zeile_nach("backup/export")
    assert steht(zeilen, "sicherung_ausgegeben", "revision=1"), zeilen
    zeilen = await zeile_nach("backup/import", building=haus(raeume=2), packs=[{"id": "x"}])
    assert steht(zeilen, "sicherung_eingespielt", "revision=2", "uebergangen=1"), zeilen
    punkt = (await punkte(zuhause))[-1]["id"]
    zeilen = await zeile_nach("history/restore", snapshot_id=punkt)
    assert steht(zeilen, "zurueckgeholt", f"punkt={punkt}", "revision=3"), zeilen


async def test_eine_abgelehnte_veraltete_speicherung_steht_im_log(zuhause, caplog):
    await speichern(zuhause, haus())
    with caplog.at_level(logging.INFO, logger=LOG):
        await absage(zuhause, "building/save", building=haus(), base_revision=0)
    assert any(
        zeile.startswith("haus3d ereignis=veraltet ") and "basis=0" in zeile and "stand=1" in zeile
        for zeile in logzeilen(caplog)
    )


# ── Wiederherstellungspunkte ────────────────────────────────────────────


async def test_von_selbst_gibt_es_hoechstens_alle_zehn_minuten_einen_punkt(zuhause):
    """So hinterlässt eine lange Sitzung eine Spur, ohne jeden Strich zu sichern."""
    zeit = uhr_stellen(zuhause, 100_000.0)
    await speichern(zuhause, haus(raeume=1))
    # Vorher war nichts gezeichnet - ein leeres Haus ist kein Stand zum Zurückholen.
    assert await punkte(zuhause) == []
    zeit[0] += 1
    await speichern(zuhause, haus(raeume=2))
    assert [(q["revision"], q["rooms"]) for q in await punkte(zuhause)] == [(1, 1)]
    zeit[0] += 600
    await speichern(zuhause, haus(raeume=3))
    assert len(await punkte(zuhause)) == 1
    zeit[0] += 1
    await speichern(zuhause, haus(raeume=4))
    assert [(q["revision"], q["rooms"]) for q in await punkte(zuhause)] == [(3, 3), (1, 1)]


async def test_die_liste_der_punkte_nennt_den_juengsten_zuerst_mit_seinen_kennzahlen(
    zuhause, ordner
):
    zeit = uhr_stellen(zuhause, 100_000.0)
    await speichern(zuhause, haus(raeume=2))
    assert await ruf(zuhause, "history/snapshot") is None
    zeit[0] += 5
    await speichern(zuhause, haus(raeume=3))
    await ruf(zuhause, "history/snapshot")
    liste = await punkte(zuhause)
    assert [{k: v for k, v in q.items() if k != "id"} for q in liste] == [
        {"revision": 2, "saved_at": 100_005.0, "floors": 1, "rooms": 3, "furniture": 1},
        {"revision": 1, "saved_at": 100_000.0, "floors": 1, "rooms": 2, "furniture": 1},
    ]
    # Je Punkt eine Datei, benannt nach seiner Kennung.
    assert sorted(d.stem for d in (ordner / "verlauf").iterdir()) == sorted(q["id"] for q in liste)
    assert lesen(ordner / "verlauf" / f"{liste[1]['id']}.json") == {
        "id": liste[1]["id"],
        "revision": 1,
        "saved_at": 100_000.0,
        "building": haus(raeume=2),
    }


async def test_einen_punkt_zurueckholen_sichert_zuerst_den_jetzigen_stand(zuhause, ordner):
    """Wer den falschen Punkt erwischt, kommt so wieder zurück."""
    zeit = uhr_stellen(zuhause, 100_000.0)
    await speichern(zuhause, haus(raeume=1))
    await ruf(zuhause, "history/snapshot")
    zeit[0] += 60
    await speichern(zuhause, haus(raeume=5))
    alter_punkt = (await punkte(zuhause))[0]["id"]
    gehoert = mithoeren(zuhause)
    zeit[0] += 60
    assert await ruf(zuhause, "history/restore", snapshot_id=alter_punkt) == {"revision": 3}
    assert await ruf(zuhause, "building/get") == {
        "building": haus(raeume=1), "revision": 3, "plan": "main",
    }
    assert lesen(ordner / "plan-main.json") == {"revision": 3, "building": haus(raeume=1)}
    assert gehoert == [{"plan": "main", "revision": 3}]
    assert [(q["revision"], q["rooms"]) for q in await punkte(zuhause)] == [(2, 5), (1, 1)]


@pytest.mark.parametrize("kennung", ["gibtesnicht00", "", None, 7, "../plan-main", "abc\n"])
async def test_einen_punkt_den_es_nicht_gibt_holt_niemand_zurueck(zuhause, kennung):
    await speichern(zuhause, haus())
    await ruf(zuhause, "history/snapshot")
    gehoert = mithoeren(zuhause)
    assert (await absage(zuhause, "history/restore", snapshot_id=kennung)).code == "not_found"
    assert (await ruf(zuhause, "building/get"))["revision"] == 1
    assert len(await punkte(zuhause)) == 1
    assert gehoert == []


async def test_es_bleiben_hoechstens_zwanzig_punkte_und_die_aeltesten_dateien_gehen(
    zuhause, ordner
):
    zeit = uhr_stellen(zuhause, 100_000.0)
    await speichern(zuhause, haus())
    for _ in range(23):
        zeit[0] += 1
        await ruf(zuhause, "history/snapshot")
    liste = await punkte(zuhause)
    assert [q["saved_at"] for q in liste] == [100_023.0 - n for n in range(20)]
    assert sorted(d.stem for d in (ordner / "verlauf").iterdir()) == sorted(q["id"] for q in liste)


async def test_die_punkte_ueberstehen_einen_neustart(tmp_path):
    async with laufend(tmp_path) as hub:
        zeit = uhr_stellen(hub, 100_000.0)
        await speichern(hub, haus(raeume=1))
        await ruf(hub, "history/snapshot")
        zeit[0] += 5
        await speichern(hub, haus(raeume=2))
        await ruf(hub, "history/snapshot")
        vorher = await punkte(hub)
    async with laufend(tmp_path) as hub:
        assert await punkte(hub) == vorher
        assert await ruf(hub, "history/restore", snapshot_id=vorher[1]["id"]) == {"revision": 3}
        assert (await ruf(hub, "building/get"))["building"] == haus(raeume=1)


# ── Bilder ──────────────────────────────────────────────────────────────


async def test_ein_bild_ablegen_und_wieder_holen(zuhause, ordner):
    assert await ruf(zuhause, "image/set", image_id="img_ab12cd34", data=BILD) is None
    assert await ruf(zuhause, "image/get", image_id="img_ab12cd34") == {"data": BILD}
    assert lesen(ordner / "bilder" / "img_ab12cd34.json") == {"data": BILD}
    assert (await absage(zuhause, "image/get", image_id="img_gibtsnicht")).code == "not_found"
    assert (await absage(zuhause, "image/get")).code == "not_found"


@pytest.mark.parametrize("kennung", ["img_a\n", "\nimg_a", "../plan-main", "a/b", "", "x" * 65, None, 5])
async def test_eine_bild_kennung_die_keine_ist_wird_nie_zum_dateinamen(zuhause, ordner, kennung):
    """Auch nicht mit einem Zeilenumbruch am Ende: An dem liess ein Muster
    mit ``$`` und ``match`` die Kennung durch, und sie wird zum Dateinamen."""
    await speichern(zuhause, haus())
    vorher = abbild(ordner)
    assert (await absage(zuhause, "image/set", image_id=kennung, data=BILD)).code == "invalid_format"
    assert (await absage(zuhause, "image/get", image_id=kennung)).code == "not_found"
    assert (await absage(zuhause, "image/delete", image_id=kennung)).code == "invalid_format"
    assert abbild(ordner) == vorher
    assert not (ordner / "bilder").exists()


@pytest.mark.parametrize(
    "inhalt",
    [
        "data:image/svg+xml;base64,PHN2Zz4=",
        "data:text/html;base64,PGh0bWw+",
        "javascript:alert(1)",
        "https://example.org/bild.png",
        BILD + "\n",
        "data:image/png;base64,",
        "",
        None,
        17,
    ],
)
async def test_was_kein_bild_ist_wird_nicht_abgelegt(zuhause, ordner, inhalt):
    """Was hier liegt, setzt die Oberfläche unverändert in ein ``<img>``."""
    fehler = await absage(zuhause, "image/set", image_id="img_ab12cd34", data=inhalt)
    assert fehler.code == "invalid_format"
    assert not (ordner / "bilder").exists()


async def test_ein_bild_ueber_der_einzelgrenze_wird_abgelehnt(zuhause, ordner, monkeypatch):
    monkeypatch.setattr(p, "MAX_BILD_ZEICHEN", len(BILD))
    await ruf(zuhause, "image/set", image_id="img_passt001", data=BILD)
    fehler = await absage(zuhause, "image/set", image_id="img_zugross1", data=BILD + "A")
    assert fehler.code == "too_large"
    assert not (ordner / "bilder" / "img_zugross1.json").exists()


async def test_ein_bild_ueber_der_gesamtgrenze_wird_abgelehnt(zuhause, ordner, monkeypatch):
    """Alle Bilder liegen in jeder täglichen Sicherung - die Grenze zählt zusammen."""
    monkeypatch.setattr(p, "MAX_BILDER_GESAMT_ZEICHEN", 2 * len(BILD) + 4)
    await ruf(zuhause, "image/set", image_id="img_eins0001", data=BILD)
    await ruf(zuhause, "image/set", image_id="img_zwei0001", data=BILD)
    fehler = await absage(zuhause, "image/set", image_id="img_drei0001", data=BILD)
    assert fehler.code == "too_large"
    assert not (ordner / "bilder" / "img_drei0001.json").exists()
    # Ein Bild ersetzen zählt nur mit dem Unterschied …
    await ruf(zuhause, "image/set", image_id="img_eins0001", data=BILD + "AAAA")
    assert (await absage(zuhause, "image/set", image_id="img_eins0001", data=BILD + "A" * 5)).code == (
        "too_large"
    )
    assert await ruf(zuhause, "image/get", image_id="img_eins0001") == {"data": BILD + "AAAA"}
    # … und ein gelöschtes macht Platz.
    await ruf(zuhause, "image/delete", image_id="img_zwei0001")
    await ruf(zuhause, "image/set", image_id="img_drei0001", data=BILD)


async def test_die_gesamtgrenze_gilt_auch_nach_einem_neustart(tmp_path, monkeypatch):
    monkeypatch.setattr(p, "MAX_BILDER_GESAMT_ZEICHEN", 2 * len(BILD) + 4)
    async with laufend(tmp_path) as hub:
        await ruf(hub, "image/set", image_id="img_eins0001", data=BILD)
        await ruf(hub, "image/set", image_id="img_zwei0001", data=BILD)
    async with laufend(tmp_path) as hub:
        assert (await absage(hub, "image/set", image_id="img_drei0001", data=BILD)).code == "too_large"
        await ruf(hub, "image/set", image_id="img_zwei0001", data=BILD + "AAAA")


async def test_mehr_bilder_als_die_hoechstzahl_nimmt_der_hub_nicht_an(zuhause, monkeypatch):
    monkeypatch.setattr(p, "MAX_BILDER", 2)
    await ruf(zuhause, "image/set", image_id="img_eins0001", data=BILD)
    await ruf(zuhause, "image/set", image_id="img_zwei0001", data=BILD)
    assert (await absage(zuhause, "image/set", image_id="img_drei0001", data=BILD)).code == "too_large"
    # Ein vorhandenes ersetzen ist kein neues.
    await ruf(zuhause, "image/set", image_id="img_zwei0001", data=BILD + "AAAA")


async def test_ein_bild_loeschen(zuhause, ordner):
    await ruf(zuhause, "image/set", image_id="img_ab12cd34", data=BILD)
    assert await ruf(zuhause, "image/delete", image_id="img_ab12cd34") is None
    assert (await absage(zuhause, "image/get", image_id="img_ab12cd34")).code == "not_found"
    assert list((ordner / "bilder").iterdir()) == []
    # Ein zweites Mal ist kein Fehler: Die Oberfläche räumt auf, ohne zu fragen.
    assert await ruf(zuhause, "image/delete", image_id="img_ab12cd34") is None


async def test_ein_bild_das_ein_wiederherstellungspunkt_noch_zeigt_bleibt_liegen(zuhause):
    """Sonst käme der zurückgeholte Stand mit grauen Rahmen."""
    await ruf(zuhause, "image/set", image_id="pic_abcd1234", data=BILD)
    await speichern(zuhause, haus(bilder=("pic_abcd1234",)))
    await ruf(zuhause, "history/snapshot")
    await speichern(zuhause, haus())
    assert await ruf(zuhause, "image/delete", image_id="pic_abcd1234") is None
    assert await ruf(zuhause, "image/get", image_id="pic_abcd1234") == {"data": BILD}


async def test_ein_bild_auf_der_platte_das_keines_ist_gibt_der_hub_nicht_heraus(tmp_path, ordner):
    """Nach «Sicherung zurückspielen» liegt hier, was nie geprüft wurde."""
    (ordner / "bilder").mkdir(parents=True)
    (ordner / "bilder" / "img_fremd001.json").write_text(
        '{"data": "data:image/svg+xml;base64,PHN2ZyBvbmxvYWQ9YWxlcnQoMSk+"}', "utf-8"
    )
    async with laufend(tmp_path) as hub:
        assert (await absage(hub, "image/get", image_id="img_fremd001")).code == "not_found"


# ── Aufräumen ───────────────────────────────────────────────────────────


async def test_ein_bild_das_noch_kein_plan_nennt_uebersteht_das_aufraeumen(tmp_path, ordner):
    """Die Oberfläche lädt ein Bild hoch, **bevor** sie den Plan speichert,
    der es nennt - und dazwischen kann der Hub neu starten."""
    async with laufend(tmp_path) as hub:
        await ruf(hub, "image/set", image_id="img_eben0001", data=BILD)
    async with laufend(tmp_path) as hub:
        assert await ruf(hub, "image/get", image_id="img_eben0001") == {"data": BILD}
        await speichern(hub, haus(hintergrund="img_eben0001"))
    altern(ordner / "bilder" / "img_eben0001.json", 30)
    async with laufend(tmp_path) as hub:
        assert await ruf(hub, "image/get", image_id="img_eben0001") == {"data": BILD}


async def test_beim_start_geht_nur_was_alt_ist_und_niemand_mehr_nennt(tmp_path, ordner, caplog):
    async with laufend(tmp_path) as hub:
        for kennung in ("img_verwaist", "img_jung0001", "img_plan0001", "pic_punkt001"):
            await ruf(hub, "image/set", image_id=kennung, data=BILD)
        await speichern(hub, haus(hintergrund="img_plan0001", bilder=("pic_punkt001",)))
        await ruf(hub, "history/snapshot")
        # Aus dem Plan genommen - nur noch der Wiederherstellungspunkt zeigt es.
        await speichern(hub, haus(hintergrund="img_plan0001"))
    for kennung in ("img_verwaist", "img_plan0001", "pic_punkt001"):
        altern(ordner / "bilder" / f"{kennung}.json", 2)
    with caplog.at_level(logging.INFO, logger=LOG):
        async with laufend(tmp_path) as hub:
            assert (await absage(hub, "image/get", image_id="img_verwaist")).code == "not_found"
            for kennung in ("img_jung0001", "img_plan0001", "pic_punkt001"):
                assert await ruf(hub, "image/get", image_id=kennung) == {"data": BILD}
    assert sorted(d.stem for d in (ordner / "bilder").iterdir()) == [
        "img_jung0001", "img_plan0001", "pic_punkt001",
    ]
    assert "haus3d ereignis=bilder_aufgeraeumt anzahl=1" in logzeilen(caplog)


async def test_aufgeraeumt_wird_nur_beim_start_nie_beim_speichern(tmp_path, ordner):
    async with laufend(tmp_path) as hub:
        await ruf(hub, "image/set", image_id="img_alt00001", data=BILD)
        altern(ordner / "bilder" / "img_alt00001.json", 30)
        await speichern(hub, haus())
        await ruf(hub, "history/snapshot")
        await ruf(hub, "backup/import", building=haus(raeume=2))
        assert await ruf(hub, "image/get", image_id="img_alt00001") == {"data": BILD}
    async with laufend(tmp_path) as hub:
        assert (await absage(hub, "image/get", image_id="img_alt00001")).code == "not_found"


async def test_liess_sich_der_plan_nicht_lesen_wird_nichts_aufgeraeumt(tmp_path, ordner):
    """Aus einem Plan, den niemand lesen konnte, liest auch niemand, welche
    Bilder er braucht."""
    async with laufend(tmp_path) as hub:
        await ruf(hub, "image/set", image_id="img_ab12cd34", data=BILD)
        await speichern(hub, haus(hintergrund="img_ab12cd34"))
    altern(ordner / "bilder" / "img_ab12cd34.json", 30)
    (ordner / "plan-main.json").write_text('{"revision": 1, "building": {"floors": [', "utf-8")
    async with laufend(tmp_path) as hub:
        assert await ruf(hub, "image/get", image_id="img_ab12cd34") == {"data": BILD}


async def test_die_bilder_eines_zur_seite_gelegten_plans_ueberstehen_die_naechsten_starts(
    tmp_path, ordner
):
    """Der Plan, den niemand lesen konnte, liegt nach der ersten
    Speicherung daneben - «für den, der ihn von Hand richten will». Beim
    Start danach ist der neue Plan lesbar, es wird wieder aufgeräumt, und
    die Bilder des alten nannte niemand mehr: Gerichtet und zurückgelegt
    käme er mit grauen Rahmen und ohne Hintergrund."""
    async with laufend(tmp_path) as hub:
        for kennung in ("img_hintergr1", "pic_rahmen01", "img_verwaist"):
            await ruf(hub, "image/set", image_id=kennung, data=BILD)
        await speichern(hub, haus(hintergrund="img_hintergr1", bilder=("pic_rahmen01",)))
    for kennung in ("img_hintergr1", "pic_rahmen01", "img_verwaist"):
        altern(ordner / "bilder" / f"{kennung}.json", 3)
    # Eine Liste, die keine ist - von Hand bearbeitet, aus einem fremden Archiv.
    kaputt = lesen(ordner / "plan-main.json")
    kaputt["building"]["floors"][0]["rooms"] = "keine Liste"
    (ordner / "plan-main.json").write_text(json.dumps(kaputt), "utf-8")
    async with laufend(tmp_path) as hub:
        assert hub.haus3d.stand_plan() == {"revision": 1, "leer": True}
        assert await speichern(hub, haus(raeume=2), base_revision=1) == {"revision": 2}
        assert (ordner / "plan-main.unlesbar.json").is_file()
    for _ in range(2):
        async with laufend(tmp_path) as hub:
            assert (await ruf(hub, "building/get"))["revision"] == 2
            for kennung in ("img_hintergr1", "pic_rahmen01"):
                assert await ruf(hub, "image/get", image_id=kennung) == {"data": BILD}
            # Was weder Plan noch Punkt noch die Fassung daneben nennt, geht weiter weg.
            assert (await absage(hub, "image/get", image_id="img_verwaist")).code == "not_found"
    # Erst wenn die Fassung daneben weg ist, gehen auch ihre Bilder.
    (ordner / "plan-main.unlesbar.json").unlink()
    async with laufend(tmp_path) as hub:
        assert (await absage(hub, "image/get", image_id="img_hintergr1")).code == "not_found"


async def test_laesst_sich_der_zur_seite_gelegte_plan_nicht_lesen_raeumt_dieser_start_nicht_auf(
    tmp_path, ordner, monkeypatch
):
    async with laufend(tmp_path) as hub:
        await ruf(hub, "image/set", image_id="img_hintergr1", data=BILD)
        await speichern(hub, haus())
    altern(ordner / "bilder" / "img_hintergr1.json", 3)
    (ordner / "plan-main.unlesbar.json").write_text('{"building": "img_hintergr1"}', "utf-8")
    with monkeypatch.context() as gesperrt:
        sperren(gesperrt, ordner / "plan-main.unlesbar.json")
        async with laufend(tmp_path) as hub:
            # Das Haus selbst läuft - es ist nur die Fassung daneben.
            assert (await ruf(hub, "building/get"))["revision"] == 1
            assert await ruf(hub, "image/get", image_id="img_hintergr1") == {"data": BILD}


async def test_ein_zur_seite_gelegter_plan_der_abgeschnitten_ist_haelt_das_aufraeumen_an(
    tmp_path, ordner, caplog
):
    """Hinter der Bruchstelle stehen Kennungen, die kein Suchen im Rest
    findet - und der Rest kann gar keine nennen. Räumte der Start trotzdem
    auf, wäre das Bild eines Plans, den jemand von Hand richten will, nach
    dem zweiten Start weg."""
    async with laufend(tmp_path) as hub:
        for kennung in ("img_hintergr1", "img_verwaist"):
            await ruf(hub, "image/set", image_id=kennung, data=BILD)
        await speichern(hub, haus(raeume=1))
    for kennung in ("img_hintergr1", "img_verwaist"):
        altern(ordner / "bilder" / f"{kennung}.json", 3)
    # Ein Plan, der mitten im Stockwerk abbricht - bevor er ein Bild nennt.
    (ordner / "plan-main.json").write_text(
        '{"revision": 1, "building": {"floors": [{"id": "eg", "rooms": [{"id": "r0"', "utf-8"
    )
    async with laufend(tmp_path) as hub:
        stand = hub.haus3d.stand_plan()
        assert stand["leer"] is True
        gespeichert = await speichern(hub, haus(raeume=2), base_revision=stand["revision"])
        assert (ordner / "plan-main.unlesbar.json").is_file()
    for _ in range(2):
        with caplog.at_level(logging.WARNING, logger="homepilot.core.haus3dablage"):
            caplog.clear()
            async with laufend(tmp_path) as hub:
                assert (await ruf(hub, "building/get"))["revision"] == gespeichert["revision"]
                for kennung in ("img_hintergr1", "img_verwaist"):
                    assert await ruf(hub, "image/get", image_id=kennung) == {"data": BILD}
        assert any("haus3d ereignis=beiseite_kein_json" in z.getMessage() for z in caplog.records)
    # Erst wenn die Fassung daneben weg ist, räumt der Start wieder auf.
    (ordner / "plan-main.unlesbar.json").unlink()
    async with laufend(tmp_path) as hub:
        assert (await absage(hub, "image/get", image_id="img_hintergr1")).code == "not_found"
        assert (await absage(hub, "image/get", image_id="img_verwaist")).code == "not_found"


async def test_ein_ordner_der_sich_nicht_auflisten_laesst_haelt_den_start_nicht_an(
    tmp_path, ordner, monkeypatch
):
    """``verlauf/`` von root angelegt (0700), der Hub läuft als uid 1000:
    Das Wegräumen der Reste wirft beim Auflisten. Der Start bräche ab, bevor
    er die vorgemerkte Raumumbenennung vollzieht - und das bei jedem Start
    von neuem."""
    async with laufend(tmp_path, rooms={"Küche": ["demo.light_livingroom"]}) as hub:
        await speichern(hub, haus(STUBE, bereich=KUECHE))
        await ruf(hub, "history/snapshot")
        punkt = (await punkte(hub))[0]["id"]
        await hub.haus3d.raum_umbenannt("Küche", "Kochen")
    rest = ordner / "plan-main.jsonabc.tmp"
    rest.write_text('{"revision": 2, "building": {"floo', "utf-8")
    nicht_auflistbar(monkeypatch, ordner / "verlauf")
    async with laufend(tmp_path, rooms={"Kochen": ["demo.light_livingroom"]}) as hub:
        stockwerk = (await ruf(hub, "building/get"))["building"]["floors"][0]
        assert stockwerk["rooms"][0]["area_id"] == KOCHEN
        assert lesen(ordner / "kennungen.json")["raeume_offen"] == {}
        # Was sich auflisten liess, ist weggeräumt; der Punkt ist unberührt.
        assert not rest.exists()
        assert (ordner / "verlauf" / f"{punkt}.json").is_file()


async def test_ein_ordner_der_sich_nicht_durchsuchen_laesst_haelt_den_start_nicht_an(
    tmp_path, ordner, monkeypatch
):
    """Derselbe Ordner von root, nur auflistbar (0444): ``is_file()`` wirft
    beim Wegräumen der Reste (``verlauf/``) und beim Aufräumen der Bilder
    (``bilder/``) ``PermissionError``. Der Start bräche ab, bevor er die
    vorgemerkte Raumumbenennung vollzieht."""
    async with laufend(tmp_path, rooms={"Küche": ["demo.light_livingroom"]}) as hub:
        await speichern(hub, haus(STUBE, bereich=KUECHE))
        await ruf(hub, "history/snapshot")
        punkt = (await punkte(hub))[0]["id"]
        await ruf(hub, "image/set", image_id="img_alt", data=BILD)
        await hub.haus3d.raum_umbenannt("Küche", "Kochen")
    altern(ordner / "bilder" / "img_alt.json", 3)
    rest = ordner / "verlauf" / f"{punkt}.jsonabc.tmp"
    rest.write_text('{"revision": 2, "building": {"floo', "utf-8")
    with monkeypatch.context() as gesperrt:
        nicht_durchsuchbar(gesperrt, ordner / "verlauf", ordner / "bilder")
        async with laufend(tmp_path, rooms={"Kochen": ["demo.light_livingroom"]}) as hub:
            stockwerk = (await ruf(hub, "building/get"))["building"]["floors"][0]
            assert stockwerk["rooms"][0]["area_id"] == KOCHEN
            assert lesen(ordner / "kennungen.json")["raeume_offen"] == {}
    # Nichts ging weg, was sich nicht prüfen liess - beim nächsten Start wie gewohnt.
    assert rest.exists() and (ordner / "bilder" / "img_alt.json").is_file()
    async with laufend(tmp_path, rooms={"Kochen": ["demo.light_livingroom"]}) as hub:
        assert not rest.exists()
        assert not (ordner / "bilder" / "img_alt.json").exists()


async def test_laesst_sich_der_verlauf_nicht_auflisten_raeumt_dieser_start_nicht_auf(
    tmp_path, ordner, monkeypatch
):
    """Ein Bild, das nur noch ein Wiederherstellungspunkt nennt, ist nicht
    herrenlos - auch wenn der Hub die Punkte gerade nicht sieht."""
    async with laufend(tmp_path) as hub:
        await ruf(hub, "image/set", image_id="img_nurpunkt", data=BILD)
        await speichern(hub, haus(hintergrund="img_nurpunkt"))
        await ruf(hub, "history/snapshot")
        await speichern(hub, haus(raeume=2))
    altern(ordner / "bilder" / "img_nurpunkt.json", 3)
    with monkeypatch.context() as gesperrt:
        nicht_auflistbar(gesperrt, ordner / "verlauf")
        async with laufend(tmp_path) as hub:
            assert (await ruf(hub, "building/get"))["revision"] == 2
            assert await ruf(hub, "image/get", image_id="img_nurpunkt") == {"data": BILD}
    # Der Punkt ist noch da, und mit ihm das Bild - beim nächsten Start wie gewohnt.
    async with laufend(tmp_path) as hub:
        assert len(await punkte(hub)) == 1
        assert await ruf(hub, "image/get", image_id="img_nurpunkt") == {"data": BILD}


async def test_ein_rest_vom_absturz_liegt_nicht_in_der_naechsten_sicherung(tmp_path, ordner):
    """Stirbt der Hub zwischen Zwischendatei und Umbenennen (Stromausfall,
    kill -9, zu wenig Speicher), bleibt «plan-main.json<zufall>.tmp»
    liegen - bis zu vier Megabyte, die nie jemand wegnähme, in jeder der
    vierzehn täglichen Sicherungen und nach dem Zurückspielen wieder da."""
    async with laufend(tmp_path) as hub:
        await speichern(hub, haus(raeume=1))
        await ruf(hub, "history/snapshot")
        punkt = (await punkte(hub))[0]["id"]
    reste = [
        ordner / "plan-main.jsondu_bzgee.tmp",
        ordner / "kennungen.jsonq7srnckq.tmp",
        ordner / "verlauf" / f"{punkt}.jsonnrlxx2ec.tmp",
    ]
    for rest in reste:
        rest.write_text('{"revision": 2, "building": {"floo', "utf-8")
    async with laufend(tmp_path) as hub:
        assert not any(rest.exists() for rest in reste)
        gemacht = hub.data.backup()
        with tarfile.open(tmp_path / "backups" / gemacht["name"]) as archiv:
            namen = [name for name in archiv.getnames() if name.startswith("haus3d/")]
        assert not [name for name in namen if name.endswith(".tmp")]
        assert {"haus3d/plan-main.json", f"haus3d/verlauf/{punkt}.json"} <= set(namen)
        # Der Stand selbst ist, wie er war.
        assert await ruf(hub, "building/get") == {
            "building": haus(raeume=1), "revision": 1, "plan": "main",
        }
        assert [q["id"] for q in await punkte(hub)] == [punkt]


async def test_der_rest_eines_absturzes_geht_auch_wenn_sich_der_plan_nicht_lesen_liess(
    tmp_path, ordner
):
    """Die Bilder bleiben dann liegen - aus dem Plan liest ja niemand,
    welche er braucht. Eine Zwischendatei dagegen nennt nie jemand."""
    ordner.mkdir()
    (ordner / "plan-main.json").write_text('{"revision": 1, "building": {"floors": [', "utf-8")
    rest = ordner / "plan-main.jsonabc.tmp"
    rest.write_text('{"revision": 2, "building": {"floo', "utf-8")
    async with laufend(tmp_path) as hub:
        assert hub.haus3d.stand_plan()["leer"] is True
        assert not rest.exists()
        assert (ordner / "plan-main.json").is_file()


# ── Sicherung der Oberfläche ────────────────────────────────────────────


async def test_die_sicherung_hat_die_form_des_originals(zuhause):
    await speichern(zuhause, haus(STUBE, raeume=2))
    assert await ruf(zuhause, "backup/export") == {
        "format": "neonplan3d-backup",
        "version": 2,
        "building": haus(STUBE, raeume=2),
        "main": {"name": None, "icon": None, "site": None},
        "plans": [],
        "packs": [],
    }


async def test_eine_sicherung_einspielen_ersetzt_den_plan_und_sichert_den_alten(zuhause, ordner):
    zeit = uhr_stellen(zuhause, 100_000.0)
    await speichern(zuhause, haus(raeume=1))
    await ruf(zuhause, "history/snapshot")
    zeit[0] += 5
    await speichern(zuhause, haus(raeume=2))
    gehoert = mithoeren(zuhause)
    zeit[0] += 5
    antwort = await ruf(
        zuhause, "backup/import", format="neonplan3d-backup", version=2, building=haus(raeume=4)
    )
    assert antwort == {"revision": 3, "building": haus(raeume=4), "packs": 0, "skipped": []}
    assert await ruf(zuhause, "building/get") == {
        "building": haus(raeume=4), "revision": 3, "plan": "main",
    }
    assert lesen(ordner / "plan-main.json") == {"revision": 3, "building": haus(raeume=4)}
    assert gehoert == [{"plan": "main", "revision": 3}]
    # Immer ein Punkt davor, auch wenn der letzte erst zehn Sekunden alt ist:
    # Eine Sicherung ersetzt das ganze Haus auf einmal.
    assert [(q["revision"], q["rooms"]) for q in await punkte(zuhause)] == [(2, 2), (1, 1)]


async def test_eine_sicherung_einspielen_uebergeht_packs_und_plaene_und_nennt_sie(zuhause, ordner):
    """Ein ungeprüft angenommenes Pack schaltete Bezahltes frei - das
    Original prüft Unterschrift und Bindung, und beides kann der Hub nicht."""
    antwort = await ruf(
        zuhause,
        "backup/import",
        format="neonplan3d-backup",
        version=2,
        building=haus(raeume=2),
        main={"name": "Zuhause", "icon": "mdi:home", "site": None},
        plans=[{"id": "garten", "name": "Garten", "building": haus(raeume=9)}],
        packs=[
            {"id": "pack_moebel_gold", "features": ["timetravel", "voice"], "signature": "AAAA"},
            {"id": "pack_zwei", "token": "eyJ"},
        ],
        license={"key": "NEON-1234", "active": True},
    )
    assert antwort == {
        "revision": 1,
        "building": haus(raeume=2),
        "packs": 0,
        "skipped": [
            {"id": "pack_moebel_gold", "reason": "not_supported"},
            {"id": "pack_zwei", "reason": "not_supported"},
            {"id": "Plan «Garten»", "reason": "single_plan"},
        ],
    }
    # Danach ist nichts freigeschaltet und nichts davon abgelegt.
    assert await ruf(zuhause, "packs/list") == {"packs": []}
    lizenz = await ruf(zuhause, "license/get")
    assert lizenz == p.LIZENZ_OHNE
    assert lizenz["active"] is False and lizenz["packs"] == []
    assert [plan["id"] for plan in (await ruf(zuhause, "plans/list"))["plans"]] == ["main"]
    auf_der_platte = b"".join(abbild(ordner).values())
    for spur in (b"pack_moebel_gold", b"timetravel", b"NEON-1234", b"Garten"):
        assert spur not in auf_der_platte


async def test_eine_sicherung_ohne_brauchbaren_plan_aendert_nichts(zuhause):
    await speichern(zuhause, haus(raeume=1))
    fehler = await absage(zuhause, "backup/import", building={"floors": "x"}, packs=[{"id": "y"}])
    assert fehler.code == "invalid_format"
    assert (await ruf(zuhause, "building/get"))["revision"] == 1
    assert await punkte(zuhause) == []


async def test_eine_abgelehnte_sicherung_hinterlaesst_keinen_wiederherstellungspunkt(
    zuhause, ordner
):
    """Ein Name, den die Oberfläche mit ``slice(0, 60)`` mitten im Emoji
    gekappt hat, ist als Text ein Plan und als UTF-8 keiner. Früher wurde
    er erst beim Schreiben abgewiesen - mit einer rohen Ausnahme («der Hub
    hat sich verschluckt»), und vorher legte jeder Versuch einen
    Wiederherstellungspunkt an: Wer es dreimal probierte, hatte drei
    echte Punkte verdrängt."""
    await speichern(zuhause, haus(raeume=1))
    vorher = abbild(ordner)
    halb = json.loads('"Pool \\ud83d"')
    kaputt = haus(raeume=2)
    kaputt["floors"][0]["name"] = halb
    for _ in range(3):
        fehler = await absage(zuhause, "backup/import", building=kaputt)
        assert fehler.code == "invalid_format"
        assert "unvollständiges Zeichen" in fehler.message
    # Auch die Speicherung nennt den Grund statt «verschluckt» - mit und
    # ohne Revision, wie die 3D-Ansicht sie schickt.
    for felder in ({}, {"base_revision": 1}):
        fehler = await absage(zuhause, "building/save", building=kaputt, **felder)
        assert fehler.code == "invalid_format"
    assert await punkte(zuhause) == []
    assert (await ruf(zuhause, "building/get"))["revision"] == 1
    assert abbild(ordner) == vorher


# ── Einspielen «nur wenn leer» (der Knopf der Brücke, Runde 3) ──
#
# Der Fall: Zwischen der letzten Frage der Brücke nach dem Plan und dem
# Einspielen vergeht die Zeit einer Anfrage - ein anderes Gerät kann darin
# zeichnen, und das Einspielen ersetzte seinen Plan. Verloren war nichts (der
# Hub legt vorher einen Wiederherstellungspunkt an), aber schliessen kann dieses
# Fenster nur der Hub unter seiner Sperre. Das Feld ist ein Zusatz der Brücke;
# die mitgelieferte Oberfläche sendet es nie.


async def test_nur_wenn_leer_lehnt_einen_belegten_plan_ab_und_aendert_nichts(zuhause, ordner):
    await speichern(zuhause, haus(raeume=1))
    vorher = abbild(ordner)
    gehoert = mithoeren(zuhause)
    fehler = await absage(
        zuhause, "backup/import", building=haus(raeume=3), packs=[], nur_wenn_leer=True
    )
    assert fehler.code == "belegt"
    assert fehler.message == p.SATZ_BELEGT
    # Nichts geändert: derselbe Plan, dieselbe Revision, kein Punkt, keine Meldung, nichts auf der Platte.
    assert await ruf(zuhause, "building/get") == {
        "building": haus(raeume=1), "revision": 1, "plan": "main",
    }
    assert await punkte(zuhause) == []
    assert gehoert == []
    assert abbild(ordner) == vorher


async def test_nur_wenn_leer_nimmt_den_ersten_an_und_lehnt_den_zweiten_ab(zuhause):
    """Zwei Geräte spielen nacheinander ein: Der erste Plan bleibt."""
    erster = await ruf(zuhause, "backup/import", building=haus(raeume=2), nur_wenn_leer=True)
    assert erster["revision"] == 1
    # Der Stand davor (das leere Haus) ist der einzige Punkt, den es gibt.
    vorher = await punkte(zuhause)
    assert [(q["revision"], q["rooms"]) for q in vorher] == [(0, 0)]
    fehler = await absage(zuhause, "backup/import", building=haus(raeume=5), nur_wenn_leer=True)
    assert fehler.code == "belegt"
    assert (await ruf(zuhause, "building/get"))["building"] == haus(raeume=2)
    assert (await ruf(zuhause, "building/get"))["revision"] == 1
    # Die Absage legt keinen Punkt an: Es wurde ja nichts ersetzt.
    assert await punkte(zuhause) == vorher


async def test_zwei_gleichzeitige_einspielungen_nur_wenn_leer_gewinnt_genau_eine(zuhause):
    """Genau gleichzeitig: Die Sperre des Dienstes entscheidet, nicht die Reihenfolge der Anfragen."""
    erste, zweite = await asyncio.gather(
        ruf(zuhause, "backup/import", building=haus(raeume=2), nur_wenn_leer=True),
        ruf(zuhause, "backup/import", building=haus(raeume=7), nur_wenn_leer=True),
        return_exceptions=True,
    )
    angenommen = [r for r in (erste, zweite) if isinstance(r, dict)]
    abgelehnt = [r for r in (erste, zweite) if isinstance(r, PlanFehler)]
    assert len(angenommen) == 1 and len(abgelehnt) == 1
    assert abgelehnt[0].code == "belegt"
    stand = await ruf(zuhause, "building/get")
    assert stand["revision"] == 1
    assert stand["building"] == angenommen[0]["building"]


async def test_eine_etage_ohne_raeume_zaehlt_fuer_nur_wenn_leer_als_leer(zuhause):
    """Dieselbe Regel wie die der Oberfläche («Noch kein Grundriss vorhanden»):
    keine Etage mit einem Raum. Wer nur «Etage hinzufügen» getippt hat, hat
    nichts gezeichnet - der Stand davor bekommt trotzdem seinen Punkt."""
    await speichern(zuhause, haus(raeume=0))
    antwort = await ruf(zuhause, "backup/import", building=haus(raeume=2), nur_wenn_leer=True)
    assert antwort["revision"] == 2
    assert [q["revision"] for q in await punkte(zuhause)] == [1]


@pytest.mark.parametrize("wert", [False, None])
async def test_ohne_nur_wenn_leer_ersetzt_das_einspielen_auch_einen_vollen_plan(zuhause, wert):
    """So, wie es die mitgelieferte Oberfläche braucht: Ihr «Komplett-Backup
    wiederherstellen» ersetzt das Haus immer."""
    await speichern(zuhause, haus(raeume=1))
    felder = {} if wert is None else {"nur_wenn_leer": wert}
    antwort = await ruf(zuhause, "backup/import", building=haus(raeume=4), **felder)
    assert antwort["revision"] == 2
    assert (await ruf(zuhause, "building/get"))["building"] == haus(raeume=4)
    assert [q["revision"] for q in await punkte(zuhause)] == [1]


@pytest.mark.parametrize("wert", ["ja", 1, 0, [], {}])
async def test_nur_wenn_leer_muss_wahr_oder_falsch_sein(zuhause, wert):
    await speichern(zuhause, haus(raeume=1))
    fehler = await absage(zuhause, "backup/import", building=haus(raeume=2), nur_wenn_leer=wert)
    assert fehler.code == "invalid_format"
    assert (await ruf(zuhause, "building/get"))["building"] == haus(raeume=1)


async def test_ein_beschaedigter_plan_wird_vor_dem_einspielen_abgewiesen_und_hinterlaesst_nichts(
    zuhause, ordner
):
    """Der Fall: Ein Raum ohne ``points`` bestand die Prüfung - das Haus warf
    danach «… is not a function», und der Editor lud den Plan nicht mehr."""
    await speichern(zuhause, haus(raeume=1))
    vorher = abbild(ordner)
    kaputt = haus(raeume=2)
    del kaputt["floors"][0]["rooms"][0]["points"]
    for befehl, felder in (
        ("backup/import", {"packs": []}),
        ("backup/import", {"packs": [], "nur_wenn_leer": True}),
        ("building/save", {}),
        ("building/save", {"base_revision": 1}),
    ):
        fehler = await absage(zuhause, befehl, building=kaputt, **felder)
        assert fehler.code == "invalid_format"
        assert "Raum 1" in fehler.message
    assert await punkte(zuhause) == []
    assert abbild(ordner) == vorher


async def test_ein_beschaedigter_plan_auf_der_platte_wird_nach_dem_update_nicht_unbrauchbar(
    tmp_path, ordner
):
    """Streng ist nur, was neu hereinkommt: Ein Plan, der schon da liegt, wird
    weiter geladen (sonst führte der Hub das Haus leer), und ein
    Wiederherstellungspunkt mit so einem Plan lässt sich weiter zurückholen."""
    async with laufend(tmp_path) as hub:
        await speichern(hub, haus(raeume=1))
    alt = lesen(ordner / "plan-main.json")
    del alt["building"]["floors"][0]["rooms"][0]["points"]
    (ordner / "plan-main.json").write_text(json.dumps(alt), "utf-8")
    async with laufend(tmp_path) as hub:
        stand = await ruf(hub, "building/get")
        assert stand["revision"] == 1
        assert "points" not in stand["building"]["floors"][0]["rooms"][0]


async def test_ein_wiederherstellungspunkt_mit_beschaedigtem_plan_laesst_sich_weiter_zurueckholen(
    tmp_path, ordner
):
    """Der Fall: Die strenge Prüfung gilt nur für das, was neu hereinkommt. Ein Punkt, der
    vor dem Update abgelegt wurde (Raum ohne Eckpunkte, Möbel ohne Art), ist der Weg zurück
    aus genau so einem Plan - er darf nicht daran scheitern, dass der Hub inzwischen
    strenger liest (``pruefen_von_platte`` statt ``pruefen``)."""
    async with laufend(tmp_path) as hub:
        await speichern(hub, haus(raeume=2))
        await ruf(hub, "history/snapshot")
        kennung = (await punkte(hub))[0]["id"]
    datei = ordner / "verlauf" / f"{kennung}.json"
    punkt = lesen(datei)
    del punkt["building"]["floors"][0]["rooms"][0]["points"]
    del punkt["building"]["floors"][0]["rooms"][1]["name"]
    del punkt["building"]["floors"][0]["furniture"][0]["type"]
    datei.write_text(json.dumps(punkt), "utf-8")
    async with laufend(tmp_path) as hub:
        assert await ruf(hub, "history/restore", snapshot_id=kennung) == {"revision": 2}
        stand = await ruf(hub, "building/get")
        raeume = stand["building"]["floors"][0]["rooms"]
        assert "points" not in raeume[0] and "name" not in raeume[1]


async def test_die_liste_der_plaene_nennt_den_einen_hauptplan(zuhause):
    await speichern(zuhause, haus(raeume=3))
    assert await ruf(zuhause, "plans/list") == {
        "plans": [
            {
                "id": "main", "name": None, "icon": None, "site": None, "created": None,
                "revision": 1, "floors": 1, "rooms": 3, "furniture": 1,
            }
        ],
        "trash": [],
        "locate_plan": "main",
    }


# ── Was der Hub antwortet, ohne etwas zu tun ────────────────────────────


@pytest.mark.parametrize("admin", [True, False])
async def test_die_liste_der_packs_ist_immer_leer_und_die_lizenz_immer_die_ehrliche(zuhause, admin):
    assert await ruf(zuhause, "packs/list", admin=admin) == {"packs": []}
    lizenz = await ruf(zuhause, "license/get", admin=admin)
    assert lizenz == p.LIZENZ_OHNE
    assert lizenz["active"] is False
    assert lizenz["packs"] == [] and lizenz["offers"] == [] and lizenz["trial"] is None
    assert lizenz["key_hint"] is None and lizenz["licensee"] is None
    # An ``packs[].features`` hängt in der Oberfläche alles Bezahlte.
    assert "features" not in json.dumps([lizenz, await ruf(zuhause, "previews/get", admin=admin)])


async def test_eine_feste_antwort_ist_jedes_mal_eine_frische(zuhause):
    """Füllte jemand die Liste der Packs in der Antwort, stünde sie sonst
    für alle gefüllt in der Vorlage."""
    lizenz = await ruf(zuhause, "license/get")
    lizenz["active"] = True
    lizenz["packs"].append({"id": "alles", "features": ["timetravel"]})
    (await ruf(zuhause, "packs/list"))["packs"].append({"id": "alles"})
    assert await ruf(zuhause, "license/get") == p.LIZENZ_OHNE
    assert p.LIZENZ_OHNE["active"] is False and p.LIZENZ_OHNE["packs"] == []
    assert await ruf(zuhause, "packs/list") == {"packs": []}


@pytest.mark.parametrize(
    "befehl, antwort",
    [
        ("previews/get", {"base": None, "packs": [], "items": [], "bundle": None}),
        ("diagnostics/client", {"enabled": False}),
        ("voice/settings", {"sentences": "off"}),
        ("screens/list", {"screens": []}),
        ("locate/ask", None),
        ("building/subscribe", None),
        ("plans/subscribe", None),
        ("voice/subscribe", None),
    ],
)
async def test_befehle_mit_fester_antwort(zuhause, befehl, antwort):
    """Ein Fehler wäre hier das Schlechtere: Die Oberfläche fragte immer wieder."""
    assert await ruf(zuhause, befehl, admin=False) == antwort


@pytest.mark.parametrize(
    "befehl", ["recorder/statistics_during_period", "history/history_during_period"]
)
async def test_die_verlaufskurven_von_home_assistant_bekommen_keine_daten(zuhause, befehl):
    assert await zuhause.haus3d.ruf({"type": befehl}, admin=False, benutzer="Stefan") == {}


@pytest.mark.parametrize(
    "befehl, code",
    [
        ("plans/create", "not_supported"),
        ("plans/update", "not_supported"),
        ("plans/order", "not_supported"),
        ("plans/delete", "not_supported"),
        ("plans/restore", "not_supported"),
        ("plans/locate", "not_supported"),
        ("license/activate", "not_supported"),
        ("license/remove", "not_supported"),
        ("license/trial_start", "not_supported"),
        ("packs/import", "not_supported"),
        ("packs/remove", "not_supported"),
        ("license/refresh", "no_key"),
        ("packs/install", "no_key"),
        ("timetravel/history", "not_unlocked"),
        ("locate/config", "not_supported"),
        ("locate/configure", "not_supported"),
        ("locate/nearby", "not_supported"),
        ("locate/calibrate", "not_supported"),
        ("locate/quality", "not_supported"),
        ("locate/subscribe", "not_supported"),
        ("locate/rec", "not_supported"),
    ],
)
async def test_was_es_hier_nicht_gibt_sagt_der_hub_ehrlich_ab(zuhause, ordner, befehl, code):
    vorher = abbild(ordner)
    fehler = await absage(
        zuhause,
        befehl,
        key="NEON-1234",
        name="Garten",
        pack={"id": "pack_alles", "features": ["timetravel"]},
        token="eyJ",
    )
    assert fehler.code == code
    assert fehler.message.endswith(".") and "HomePilot" in fehler.message or "Fassung" in fehler.message
    # Und danach ist nichts freigeschaltet, nichts angelegt.
    assert await ruf(zuhause, "packs/list") == {"packs": []}
    assert (await ruf(zuhause, "license/get"))["active"] is False
    assert [plan["id"] for plan in (await ruf(zuhause, "plans/list"))["plans"]] == ["main"]
    assert abbild(ordner) == vorher


@pytest.mark.parametrize(
    "befehl",
    [
        "neonplan3d/diagnostics/get",
        "neonplan3d/gibt/es/nicht",
        "neonplan3d/",
        "config/entity_registry/list",
        "building/save",
    ],
)
async def test_ein_unbekannter_befehl_bekommt_unknown_command_mit_seinem_namen(zuhause, befehl):
    """Auf diesen Code hin fragt die Oberfläche nicht wieder."""
    with pytest.raises(PlanFehler) as fehler:
        await zuhause.haus3d.ruf({"type": befehl, "building": haus()}, admin=True, benutzer="Stefan")
    assert (fehler.value.code, fehler.value.message) == ("unknown_command", befehl)
    assert (await ruf(zuhause, "building/get"))["revision"] == 0


async def test_der_name_eines_unbekannten_befehls_wird_gekuerzt(zuhause):
    with pytest.raises(PlanFehler) as fehler:
        await zuhause.haus3d.ruf({"type": N + "x" * 5000}, admin=True, benutzer="Stefan")
    assert fehler.value.code == "unknown_command"
    assert len(fehler.value.message) == 120


@pytest.mark.parametrize("msg", [None, [], "neonplan3d/building/get", {}, {"type": 5}, {"type": ""}])
async def test_eine_anfrage_ohne_befehl_wird_abgelehnt(zuhause, msg):
    with pytest.raises(PlanFehler) as fehler:
        await zuhause.haus3d.ruf(msg, admin=True, benutzer="Stefan")
    assert fehler.value.code == "invalid_format"


async def test_kein_fehlertext_des_dienstes_sagt_extra_keys_not_allowed(zuhause):
    """Genau diesen Wortlaut liest die Oberfläche als «Backend zu alt» und
    schickt dieselbe Speicherung ohne ``base_revision`` noch einmal - ohne
    den Schutz davor, einen neueren Plan zu überschreiben."""
    await speichern(zuhause, haus())
    muster = re.compile(r"extra keys not allowed.*base_revision", re.IGNORECASE | re.DOTALL)
    anfragen = [
        ({"type": N + "building/save", "building": haus(), "base_revision": 0}, True),
        ({"type": N + "building/save", "building": haus(), "base_revision": "x"}, True),
        ({"type": N + "building/save", "building": {"floors": 1}, "base_revision": 1}, True),
        ({"type": N + "building/save", "building": haus(), "base_revision": 1}, False),
        ({"type": N + "building/save", "plan": "x", "building": haus(), "base_revision": 1}, True),
        ({"type": N + "image/set", "image_id": "a\n", "data": BILD, "base_revision": 1}, True),
        ({"type": N + "history/restore", "snapshot_id": "x", "base_revision": 1}, True),
        ({"type": N + "plans/create", "base_revision": 1}, True),
        # Der Name eines unbekannten Befehls wird zur Meldung - auch dieser.
        ({"type": "extra keys not allowed @ data['base_revision']"}, True),
        ({"type": N + "Extra Keys Not Allowed base_revision"}, True),
    ]
    for msg, admin in anfragen:
        with pytest.raises(PlanFehler) as fehler:
            await zuhause.haus3d.ruf(msg, admin=admin, benutzer="Stefan")
        for text in (fehler.value.message, str(fehler.value), fehler.value.code):
            assert "extra keys not allowed" not in text.lower(), msg
            assert not muster.search(text), msg
    assert (await ruf(zuhause, "building/get"))["revision"] == 1


# ── Platte ──────────────────────────────────────────────────────────────


async def test_stop_schreibt_nichts(tmp_path, ordner):
    """Nach «Sicherung zurückspielen» liegen die zurückgelegten Dateien im
    Ordner, und eine Sekunde später hält der Hub an. Schriebe der Dienst
    dabei seinen Stand, wäre die Sicherung gleich wieder überschrieben."""
    async with laufend(tmp_path) as hub:
        await speichern(hub, haus(KAFFEE_SCHALTER, raeume=5))
        await ruf(hub, "history/snapshot")
        await ruf(hub, "image/set", image_id="img_ab12cd34", data=BILD)
        await hub.haus3d.raum_umbenannt("Büro", "Studio")
        # Das Zurückspielen: andere Dateien, am Dienst vorbei.
        (ordner / "plan-main.json").write_text(
            json.dumps({"revision": 7, "building": haus(raeume=2)}), "utf-8"
        )
        (ordner / "kennungen.json").write_text(
            json.dumps({"geraete": {"hue.flur": "light.hue_flur"}, "raeume_offen": {}}), "utf-8"
        )
        for datei in (ordner / "verlauf").iterdir():
            datei.unlink()
        vorher = abbild(ordner)
    assert abbild(ordner) == vorher
    async with laufend(tmp_path) as hub:
        assert await ruf(hub, "building/get") == {
            "building": haus(raeume=2), "revision": 7, "plan": "main",
        }
        assert await punkte(hub) == []
        assert buch(ordner)["hue.flur"] == "light.hue_flur"


async def test_nach_sicherung_zurueckspielen_gilt_der_zurueckgelegte_plan(tmp_path):
    """Der ganze Weg: sichern, weiterzeichnen, zurückspielen, Neustart."""
    async with laufend(tmp_path) as hub:
        await speichern(hub, haus(raeume=1))
        await ruf(hub, "image/set", image_id="img_ab12cd34", data=BILD)
        gemacht = hub.data.backup()
        assert gemacht is not None
        await speichern(hub, haus(raeume=6))
        await ruf(hub, "image/set", image_id="img_ab12cd34", data=BILD + "AAAA")
        hub.data.restore_backup(gemacht["name"])
    async with laufend(tmp_path) as hub:
        # Der Plan von damals, aber unter einer Nummer, die es noch nicht
        # gab: Die Revision 2 gehörte dem Plan, der gerade verworfen wurde.
        assert await ruf(hub, "building/get") == {
            "building": haus(raeume=1), "revision": 3, "plan": "main",
        }
        assert await ruf(hub, "image/get", image_id="img_ab12cd34") == {"data": BILD}


async def test_nach_dem_zurueckspielen_einer_sicherung_vergibt_der_hub_keine_revision_ein_zweites_mal(
    tmp_path, ordner
):
    """Die Revision stand nur in ``plan-main.json`` und lief nach dem
    Zurückspielen rückwärts. Ein Tablet, das schlief und seinen Stand unter
    derselben Nummer hielt, sah dann «nichts geändert» (Brücke und
    Oberfläche lesen eine gleiche Nummer so) - und durfte ihn speichern."""
    async with laufend(tmp_path) as hub:
        await speichern(hub, haus(raeume=1))
        gemacht = hub.data.backup()
        assert gemacht is not None
        assert await speichern(hub, haus(raeume=2)) == {"revision": 2}
        hub.data.restore_backup(gemacht["name"])
    async with laufend(tmp_path) as hub:
        stand = hub.haus3d.stand_plan()
        assert stand["revision"] > 2
        # Das Tablet mit Revision 2 hält den verworfenen Plan: abgewiesen.
        fehler = await absage(hub, "building/save", building=haus(raeume=2), base_revision=2)
        assert fehler.code == "stale_plan"
        gespeichert = await speichern(hub, haus(raeume=3), base_revision=stand["revision"])
        assert gespeichert["revision"] > stand["revision"]
    # Und die Marke wanderte nicht mit zurück: ein weiterer Neustart bleibt dabei.
    async with laufend(tmp_path) as hub:
        assert hub.haus3d.stand_plan()["revision"] == gespeichert["revision"]


async def test_der_hoechststand_der_revision_liegt_nur_im_ordner_des_hauses(tmp_path, ordner):
    """Kein Zustand neben dem Ordner und keiner in der Datendatei: Beides
    käme mit einer Sicherung nicht mit, oder mit ihr zurück."""
    async with laufend(tmp_path) as hub:
        await speichern(hub, haus(KAFFEE_SCHALTER))
        await speichern(hub, haus(KAFFEE_SCHALTER, raeume=2))
        await art_setzen(hub, KAFFEE, "licht")
    assert sorted(d.name for d in ordner.iterdir() if d.name.startswith("hoechststand-")) == [
        "hoechststand-3"
    ]
    draussen = [d for d in tmp_path.rglob("*hoechststand*") if ordner not in d.parents]
    assert draussen == []
    assert "hoechststand" not in (tmp_path / "homepilot-data.json").read_text("utf-8")


async def test_nach_dem_halt_gilt_was_auf_der_platte_liegt(zuhause, ordner):
    await speichern(zuhause, haus(raeume=1))
    await zuhause.haus3d.stop()
    (ordner / "plan-main.json").write_text(
        json.dumps({"revision": 12, "building": haus(raeume=3)}), "utf-8"
    )
    assert await ruf(zuhause, "building/get") == {
        "building": haus(raeume=3), "revision": 12, "plan": "main",
    }
    assert await speichern(zuhause, haus(raeume=4), base_revision=12) == {"revision": 13}


async def test_ein_plan_auf_der_platte_der_die_pruefung_nicht_besteht_wird_leer_gefuehrt(
    tmp_path, ordner
):
    """Die Oberfläche bricht an einer Liste, die keine ist - und zwar ganz:
    Dann liesse sich das Haus nicht einmal mehr öffnen, um es zu richten."""
    ordner.mkdir()
    roh = '{"revision": 4, "building": {"floors": [{"rooms": "keine Liste"}]}}'
    (ordner / "plan-main.json").write_text(roh, "utf-8")
    async with laufend(tmp_path) as hub:
        assert await ruf(hub, "building/get") == {
            "building": p.leerer_plan(), "revision": 4, "plan": "main",
        }
        assert hub.haus3d.stand_plan() == {"revision": 4, "leer": True}
        # Die Datei bleibt liegen, bis jemand wirklich etwas Neues speichert …
        assert (ordner / "plan-main.json").read_text("utf-8") == roh
        assert await speichern(hub, haus(), base_revision=4) == {"revision": 5}
        # … und dann liegt sie daneben, statt für immer weg zu sein.
        assert (ordner / "plan-main.unlesbar.json").read_text("utf-8") == roh
    async with laufend(tmp_path) as hub:
        assert (await ruf(hub, "building/get"))["revision"] == 5


async def test_scheitert_das_schreiben_bleibt_der_alte_stand_und_die_oberflaeche_erfaehrt_es(
    zuhause, ordner, monkeypatch
):
    """Ein Plan, der nur im Speicher steht, wäre beim nächsten Neustart weg."""
    await speichern(zuhause, haus(raeume=1))

    def voll(*_args):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(zuhause.haus3d._ablage, "plan_schreiben", voll)
    gehoert = mithoeren(zuhause)
    fehler = await absage(zuhause, "building/save", building=haus(raeume=2), base_revision=1)
    assert fehler.code == "write_failed"
    assert await ruf(zuhause, "building/get") == {
        "building": haus(raeume=1), "revision": 1, "plan": "main",
    }
    assert zuhause.haus3d.stand_plan()["revision"] == 1
    assert lesen(ordner / "plan-main.json")["revision"] == 1
    assert gehoert == []
    # Auch ein Bild, das nicht auf die Platte kommt, gilt nicht als abgelegt.
    monkeypatch.setattr(zuhause.haus3d._ablage, "bild_schreiben", voll)
    assert (await absage(zuhause, "image/set", image_id="img_a", data=BILD)).code == "write_failed"
    assert (await absage(zuhause, "image/get", image_id="img_a")).code == "not_found"


async def test_ist_die_plan_datei_da_aber_nicht_zu_lesen_gilt_kein_leeres_haus_und_sie_bleibt_unberuehrt(
    tmp_path, ordner, monkeypatch, caplog
):
    """Sonst überschriebe die erste Speicherung einen Plan, der bloss
    gerade nicht zu lesen war: mit root in den Ordner kopiert, während der
    Hub als uid 1000 läuft, oder eine SD-Karte, die einen Lesefehler
    meldet. Die Oberfläche zeigte dazu «Noch kein Grundriss vorhanden» und
    lüde zum Zeichnen ein."""
    async with laufend(tmp_path) as hub:
        await speichern(hub, haus(KAFFEE_SCHALTER, raeume=1))
    vorher = abbild(ordner)
    hub = neuer_hub(tmp_path)
    try:
        with monkeypatch.context() as gesperrt, caplog.at_level(logging.ERROR, logger=LOG):
            sperren(gesperrt, ordner / "plan-main.json")
            await hub.start()
            assert (await absage(hub, "building/get")).code == "not_loaded"
            # Mit und ohne Revision: Die 3D-Ansicht speichert ohne.
            for felder in ({}, {"base_revision": 0}, {"base_revision": 1}):
                fehler = await absage(hub, "building/save", building=haus(raeume=9), **felder)
                assert fehler.code == "not_loaded"
            assert (await absage(hub, "backup/import", building=haus(raeume=9))).code == "not_loaded"
            # Nichts angefasst - auch nicht «zur Seite gelegt».
            assert abbild(ordner) == vorher
            assert not (ordner / "plan-main.unlesbar.json").exists()
            assert any(z.startswith("haus3d ereignis=lesefehler ") for z in logzeilen(caplog))
        # Sobald sie sich lesen lässt, ist der Plan da, wie er war.
        assert await ruf(hub, "building/get") == {
            "building": haus(KAFFEE_SCHALTER, raeume=1), "revision": 1, "plan": "main",
        }
        assert await speichern(hub, haus(raeume=2), base_revision=1) == {"revision": 2}
    finally:
        await hub.stop()


async def test_ist_das_kennbuch_nicht_zu_lesen_bleiben_vorgemerkte_raeume_auf_der_platte(
    tmp_path, ordner, monkeypatch
):
    """Ein Kennbuch, das als leer gälte, baute der Start aus der Registry
    neu und schriebe es hin: Die vorgemerkte Umbenennung wäre weg, und ein
    Artwechsel aus der Zeit, in der der Hub stand, zöge nie mehr nach."""
    async with laufend(tmp_path, rooms={"Küche": ["demo.light_livingroom"]}) as hub:
        await speichern(hub, haus(KAFFEE_SCHALTER, bereich=KUECHE))
        await hub.haus3d.raum_umbenannt("Küche", "Kochen")
    vorher = abbild(ordner)
    neue_liste = {"Kochen": ["demo.light_livingroom"]}
    with monkeypatch.context() as gesperrt:
        sperren(gesperrt, ordner / "kennungen.json")
        async with laufend(tmp_path, rooms=neue_liste) as hub:
            # Die Steckdose ist jetzt ein Licht - verglichen wird trotzdem nicht.
            await hub.set_entity_meta(KAFFEE, device_art="licht")
            await hub.registry.update_state(KAFFEE, {"on": True})
            await hub.haus3d.abwarten()
            assert (await absage(hub, "building/get")).code == "not_loaded"
            assert (await absage(hub, "building/save", building=haus())).code == "not_loaded"
    assert abbild(ordner) == vorher
    assert lesen(ordner / "kennungen.json")["raeume_offen"] == {"Küche": "Kochen"}
    # Wieder lesbar: Der Raum zieht um, und die Steckdose von damals auch.
    async with laufend(tmp_path, rooms=neue_liste) as hub:
        stockwerk = (await ruf(hub, "building/get"))["building"]["floors"][0]
        assert stockwerk["rooms"][0]["area_id"] == KOCHEN
        assert [g["entity_id"] for g in stockwerk["placements"]] == [KAFFEE_LICHT]
        assert lesen(ordner / "kennungen.json")["raeume_offen"] == {}


async def test_der_hub_startet_auch_wenn_sich_das_3d_haus_nicht_laden_laesst(tmp_path, monkeypatch):
    echt = Haus3dDienst.start

    async def kaputt(self):
        raise RuntimeError("Platte weg")

    monkeypatch.setattr(Haus3dDienst, "start", kaputt)
    hub = neuer_hub(tmp_path)
    await hub.start()
    try:
        assert hub.started_at
        monkeypatch.setattr(Haus3dDienst, "start", echt)
        # Der Dienst liest dann beim ersten Aufruf.
        assert await speichern(hub, haus(), base_revision=0) == {"revision": 1}
    finally:
        await hub.stop()


async def test_der_dienst_startet_nach_den_integrationen_und_vor_den_ablaeufen(tmp_path):
    """Nach den Integrationen: Verglichen wird mit den Geräten, die es gibt.
    Vor den Abläufen: Der Dienst liest in einem Thread und gibt dabei die
    Ereignisschleife frei - ein Ablauf «Nach Stromausfall» liefe sonst an,
    bevor der Start fertig ist. Und beim Halt vor dem Abbau der
    Integrationen, solange die Registry ihre Angaben aus der App noch hat."""
    hub = neuer_hub(tmp_path)
    reihenfolge = []

    def merken(name, echt):
        async def gemerkt(*args, **kwargs):
            reihenfolge.append(name)
            return await echt(*args, **kwargs)

        return gemerkt

    hub.integrations.setup_all = merken("integrationen", hub.integrations.setup_all)
    hub.haus3d.start = merken("haus3d", hub.haus3d.start)
    hub.automations.start = merken("ablaeufe", hub.automations.start)
    await hub.start()
    assert reihenfolge == ["integrationen", "haus3d", "ablaeufe"]
    reihenfolge.clear()
    hub.haus3d.stop = merken("haus3d", hub.haus3d.stop)
    hub.integrations.teardown_all = merken("integrationen", hub.integrations.teardown_all)
    await hub.stop()
    assert reihenfolge == ["haus3d", "integrationen"]


async def test_eine_abgebrochene_speicherung_schreibt_zu_ende_und_haelt_die_sperre(zuhause, ordner):
    """Bricht die Anfrage mitten im Schreiben ab, liefe der Thread weiter,
    während die Sperre schon frei wäre - der nächste träfe auf eine halb
    fertige Speicherung."""
    ablage = zuhause.haus3d._ablage
    echt = ablage.plan_schreiben
    drin, weiter = threading.Event(), threading.Event()

    def angehalten(revision, building):
        drin.set()
        weiter.wait(5)
        echt(revision, building)

    ablage.plan_schreiben = angehalten
    erste = asyncio.ensure_future(speichern(zuhause, haus(raeume=1), base_revision=0))
    assert await asyncio.to_thread(drin.wait, 5)
    erste.cancel()
    with pytest.raises(asyncio.CancelledError):
        await erste
    zweite = asyncio.ensure_future(speichern(zuhause, haus(raeume=2), base_revision=0))
    await asyncio.sleep(0.05)
    # Die erste schreibt noch: Die zweite wartet, statt daneben zu schreiben.
    assert not zweite.done()
    weiter.set()
    with pytest.raises(PlanFehler) as fehler:
        await zweite
    assert fehler.value.code == "stale_plan"
    assert await ruf(zuhause, "building/get") == {
        "building": haus(raeume=1), "revision": 1, "plan": "main",
    }
    assert lesen(ordner / "plan-main.json") == {"revision": 1, "building": haus(raeume=1)}


async def test_stop_des_dienstes_stoppt_auch_die_abfragen_der_gruppen_des_klangs(zuhause):
    """Eine Abfrage der Mitglieder einer Cast-Gruppe läuft im Hintergrund (Punkt 789); ohne ``stop`` hinge sie nach dem
    Halt des Hubs weiter an der Box (die Mutation, den Aufruf zu streichen, blieb grün)."""
    gerufen: list[int] = []
    echt = zuhause.haus3d.klang.stop

    async def beobachtet() -> None:
        gerufen.append(1)
        await echt()

    zuhause.haus3d.klang.stop = beobachtet
    await zuhause.haus3d.stop()
    assert gerufen == [1]


async def test_stop_wartet_auf_eine_laufende_speicherung(zuhause, ordner):
    ablage = zuhause.haus3d._ablage
    echt = ablage.plan_schreiben
    drin, weiter = threading.Event(), threading.Event()

    def angehalten(revision, building):
        drin.set()
        weiter.wait(5)
        echt(revision, building)

    ablage.plan_schreiben = angehalten
    erste = asyncio.ensure_future(speichern(zuhause, haus(raeume=1), base_revision=0))
    assert await asyncio.to_thread(drin.wait, 5)
    halt = asyncio.ensure_future(zuhause.haus3d.stop())
    await asyncio.sleep(0.05)
    assert not halt.done()
    weiter.set()
    await halt
    assert await erste == {"revision": 1}
    assert lesen(ordner / "plan-main.json") == {"revision": 1, "building": haus(raeume=1)}


async def test_ohne_datendatei_laeuft_der_dienst_im_speicher(tmp_path, monkeypatch):
    """So legt kein Test, der seine Konfiguration von Hand baut, Dateien
    neben sich ab."""
    monkeypatch.chdir(tmp_path)
    hub = Hub(make_config())
    await hub.start()
    try:
        assert hub.haus3d._ablage.im_speicher
        assert await ruf(hub, "building/get") == {
            "building": p.leerer_plan(), "revision": 0, "plan": "main",
        }
        assert await speichern(hub, haus(KAFFEE_SCHALTER), base_revision=0) == {"revision": 1}
        assert (await absage(hub, "building/save", building=haus(), base_revision=0)).code == (
            "stale_plan"
        )
        await ruf(hub, "image/set", image_id="img_ab12cd34", data=BILD)
        assert await ruf(hub, "image/get", image_id="img_ab12cd34") == {"data": BILD}
        await ruf(hub, "history/snapshot")
        punkt = (await punkte(hub))[0]["id"]
        # Auch das Nachziehen der Kennungen geht ohne Platte.
        await art_setzen(hub, KAFFEE, "licht")
        assert geraete_im_plan((await ruf(hub, "building/get"))["building"]) == [KAFFEE_LICHT]
        assert await ruf(hub, "history/restore", snapshot_id=punkt) == {"revision": 3}
        assert geraete_im_plan((await ruf(hub, "building/get"))["building"]) == [KAFFEE_LICHT]
        await ruf(hub, "image/delete", image_id="img_ab12cd34")
    finally:
        await hub.stop()
    assert not list(tmp_path.rglob("*haus3d*"))
    assert not list(tmp_path.rglob("plan-main*"))


# ── Kennungen nachziehen ────────────────────────────────────────────────


async def test_beim_ersten_start_merkt_sich_der_dienst_die_kennung_jedes_geraets(zuhause, ordner):
    gemerkt = buch(ordner)
    assert gemerkt[KAFFEE] == KAFFEE_SCHALTER
    assert gemerkt["demo.light_livingroom"] == STUBE
    assert gemerkt["alarm.anlage"] == "alarm_control_panel.alarm_anlage"
    # Was im 3D-Haus nicht vorkommt, steht auch nicht im Buch.
    assert "demo.calendar_family" not in gemerkt and "brand.anlage" not in gemerkt
    assert gemerkt == haus3d.kennbuch(e.as_dict() for e in zuhause.registry.all())
    assert lesen(ordner / "kennungen.json")["raeume_offen"] == {}


async def test_ein_artwechsel_zieht_den_plan_und_die_wiederherstellungspunkte_nach(
    zuhause, ordner, caplog
):
    """Macht jemand aus der Steckdose ein Licht, heisst sie ``light.…`` -
    und der Plan zeigte sonst auf ein Gerät, das es nicht mehr gibt. Ein
    zurückgeholter Stand ebenso."""
    plan = haus(KAFFEE_SCHALTER, STUBE)
    plan["floors"][0]["furniture"][0]["pictures"] = [{"image": f"camera:{KAFFEE_SCHALTER}"}]
    plan["settings"]["je_geraet"] = {KAFFEE_SCHALTER: {"hoehe": 1.2}, STUBE: {"hoehe": 2.4}}
    await speichern(zuhause, plan)
    await ruf(zuhause, "history/snapshot")
    punkt = (await punkte(zuhause))[0]
    gehoert = mithoeren(zuhause)

    with caplog.at_level(logging.INFO, logger=LOG):
        await art_setzen(zuhause, KAFFEE, "licht")

    stand = await ruf(zuhause, "building/get")
    assert stand["revision"] == 2
    assert geraete_im_plan(stand["building"]) == [KAFFEE_LICHT, STUBE]
    assert stand["building"]["floors"][0]["furniture"][0]["pictures"] == [
        {"image": f"camera:{KAFFEE_LICHT}"}
    ]
    assert stand["building"]["settings"]["je_geraet"] == {
        KAFFEE_LICHT: {"hoehe": 1.2}, STUBE: {"hoehe": 2.4},
    }
    assert gehoert == [{"plan": "main", "revision": 2}]
    assert lesen(ordner / "plan-main.json") == {"revision": 2, "building": stand["building"]}
    assert buch(ordner)[KAFFEE] == KAFFEE_LICHT
    # Der Punkt zieht mit und behält seine Nummer und seine Zeit.
    datei = lesen(ordner / "verlauf" / f"{punkt['id']}.json")
    assert geraete_im_plan(datei["building"]) == [KAFFEE_LICHT, STUBE]
    assert (datei["revision"], datei["saved_at"]) == (1, punkt["saved_at"])
    assert await punkte(zuhause) == [punkt]
    assert any(
        zeile.startswith("haus3d ereignis=umgezogen anlass=art ")
        and "punkte=1" in zeile
        and "revision=2" in zeile
        for zeile in logzeilen(caplog)
    )
    # Und zurückgeholt zeigt er auf das Gerät, wie es heute heisst.
    assert await ruf(zuhause, "history/restore", snapshot_id=punkt["id"]) == {"revision": 3}
    assert geraete_im_plan((await ruf(zuhause, "building/get"))["building"]) == [KAFFEE_LICHT, STUBE]


async def test_die_ruecknahme_der_wahl_zieht_wieder_zurueck(zuhause, ordner):
    await speichern(zuhause, haus(KAFFEE_SCHALTER))
    await art_setzen(zuhause, KAFFEE, "licht")
    await art_setzen(zuhause, KAFFEE, None)
    stand = await ruf(zuhause, "building/get")
    assert (stand["revision"], geraete_im_plan(stand["building"])) == (3, [KAFFEE_SCHALTER])
    assert buch(ordner)[KAFFEE] == KAFFEE_SCHALTER


async def test_steht_das_geraet_nicht_im_plan_aendert_ein_artwechsel_nur_das_kennbuch(
    zuhause, ordner
):
    await speichern(zuhause, haus(STUBE))
    gehoert = mithoeren(zuhause)
    await art_setzen(zuhause, KAFFEE, "licht")
    assert await ruf(zuhause, "building/get") == {
        "building": haus(STUBE), "revision": 1, "plan": "main",
    }
    assert gehoert == []
    assert buch(ordner)[KAFFEE] == KAFFEE_LICHT


async def test_der_artwechsel_uebersteht_einen_neustart_ohne_zweiten_umzug(tmp_path, ordner):
    async with laufend(tmp_path) as hub:
        await speichern(hub, haus(KAFFEE_SCHALTER))
        await art_setzen(hub, KAFFEE, "licht")
    async with laufend(tmp_path) as hub:
        stand = await ruf(hub, "building/get")
        assert (stand["revision"], geraete_im_plan(stand["building"])) == (2, [KAFFEE_LICHT])
        assert buch(ordner)[KAFFEE] == KAFFEE_LICHT


def test_alte_kennungen_nennt_je_geraet_die_kennung_in_jeder_anderen_domaene():
    buch = {KAFFEE: KAFFEE_SCHALTER, "demo.light_livingroom": STUBE}
    wechsel = alte_kennungen(buch)
    assert wechsel[KAFFEE_LICHT] == KAFFEE_SCHALTER
    assert wechsel["cover.demo_switch_coffee"] == KAFFEE_SCHALTER
    assert wechsel["alarm_control_panel.demo_switch_coffee"] == KAFFEE_SCHALTER
    assert wechsel["switch.demo_light_livingroom"] == STUBE
    # Die heutige Kennung selbst ist kein Wechsel.
    assert KAFFEE_SCHALTER not in wechsel and STUBE not in wechsel
    assert alte_kennungen({}) == {}


def test_alte_kennungen_ignoriert_was_nicht_aus_der_hub_kennung_entstand():
    """Ein Eintrag im Buch, dessen Kennung nicht ``<Domäne>.<Objektteil der
    Hub-Kennung>`` ist (von Hand, aus einer anderen Fassung), sagt nichts
    darüber, wie das Gerät in einer anderen Domäne hiesse."""
    assert alte_kennungen({KAFFEE: "switch.etwas_ganz_anderes", "demo.x": "ohne_punkt"}) == {}


def test_alte_kennungen_laesst_aus_was_mehrdeutig_waere():
    """Zwei Hub-Kennungen, die gesäubert dieselbe Kennung ergeben (der
    Hash-Anhang hält sie auseinander - hier so gewählt, dass er selbst
    zusammenfällt): Aus dem Plan liesse sich nicht sagen, welches Gerät
    ein ``cover.…`` meint, und die Kennung des einen ist die Variante des
    anderen."""
    anhang = haus3d.objektteil("demo.Thing").rpartition("_")[2]
    gross, klein = "demo.Thing", f"demo.thing_{anhang}"
    assert haus3d.objektteil(gross) == haus3d.objektteil(klein)
    buch = {gross: f"light.{haus3d.objektteil(gross)}", klein: f"switch.{haus3d.objektteil(klein)}"}
    wechsel = alte_kennungen(buch)
    for kennung in buch.values():
        assert kennung not in wechsel
    assert not any(alt.startswith("cover.") for alt in wechsel)


async def test_ein_plan_von_aussen_mit_der_alten_kennung_wird_beim_ablegen_auf_die_heutige_gebracht(
    zuhause, ordner
):
    """Nach dem Umzug steht im Kennbuch die neue Kennung - und jeder Plan,
    der später von aussen kommt und noch die alte trägt, wurde so abgelegt,
    wie er kam, ohne dass je wieder ein Vergleich einen Unterschied fand:
    im 3D-Haus ein Gerät, das es nicht gibt, bis man es neu setzt."""
    await speichern(zuhause, haus(KAFFEE_SCHALTER, STUBE))
    await art_setzen(zuhause, KAFFEE, "licht")
    assert geraete_im_plan((await ruf(zuhause, "building/get"))["building"]) == [KAFFEE_LICHT, STUBE]
    # (a) Der offene Editor hatte noch Revision 1, bekommt ``stale_plan``,
    # hebt seinen Stand als Entwurf auf - und «übernehmen» speichert ihn
    # auf der neuen Revision.
    entwurf = haus(KAFFEE_SCHALTER, STUBE, raeume=2)
    fehler = await absage(zuhause, "building/save", building=entwurf, base_revision=1)
    assert fehler.code == "stale_plan"
    assert await speichern(zuhause, entwurf, base_revision=2) == {"revision": 3}
    stand = await ruf(zuhause, "building/get")
    assert geraete_im_plan(stand["building"]) == [KAFFEE_LICHT, STUBE]
    # Nur die Kennung änderte sich, der Rest des Entwurfs ist, wie er kam.
    assert len(stand["building"]["floors"][0]["rooms"]) == 2
    assert lesen(ordner / "plan-main.json") == {"revision": 3, "building": stand["building"]}
    # Die Eingabe selbst bleibt unberührt (ein Aufrufer, der sie weiterbenutzt).
    assert geraete_im_plan(entwurf) == [KAFFEE_SCHALTER, STUBE]
    # (b) Eine Sicherung der Oberfläche von vor dem Wechsel - und die
    # Antwort zeigt der Oberfläche, was wirklich im Plan steht.
    antwort = await ruf(
        zuhause, "backup/import", format="neonplan3d-backup", version=2,
        building=haus(KAFFEE_SCHALTER, raeume=3),
    )
    assert antwort["revision"] == 4
    assert geraete_im_plan(antwort["building"]) == [KAFFEE_LICHT]
    # Ohne ``base_revision``, wie zwei Speicherwege der 3D-Ansicht.
    assert await speichern(zuhause, haus(KAFFEE_SCHALTER, raeume=4)) == {"revision": 5}
    stand = await ruf(zuhause, "building/get")
    assert geraete_im_plan(stand["building"]) == [KAFFEE_LICHT]
    assert buch(ordner)[KAFFEE] == KAFFEE_LICHT


async def test_ein_zurueckgeholter_punkt_aus_der_zeit_nach_dem_wechsel_traegt_die_heutige_kennung(
    tmp_path, ordner
):
    """Nach «Sicherung zurückspielen» liegen jüngere Punkte noch im Ordner
    (das Archiv löscht nichts): Ihr Plan trägt die Kennung von nach dem
    Wechsel, das zurückgespielte Kennbuch die von davor."""
    async with laufend(tmp_path) as hub:
        await speichern(hub, haus(KAFFEE_SCHALTER))
        gemacht = hub.data.backup()
        assert gemacht is not None
        await art_setzen(hub, KAFFEE, "licht")
        await ruf(hub, "history/snapshot")
        hub.data.restore_backup(gemacht["name"])
    async with laufend(tmp_path) as hub:
        assert geraete_im_plan((await ruf(hub, "building/get"))["building"]) == [KAFFEE_SCHALTER]
        assert buch(ordner)[KAFFEE] == KAFFEE_SCHALTER
        juengster = (await punkte(hub))[0]
        datei = lesen(ordner / "verlauf" / f"{juengster['id']}.json")
        assert geraete_im_plan(datei["building"]) == [KAFFEE_LICHT]
        antwort = await ruf(hub, "history/restore", snapshot_id=juengster["id"])
        stand = await ruf(hub, "building/get")
        assert stand["revision"] == antwort["revision"]
        assert geraete_im_plan(stand["building"]) == [KAFFEE_SCHALTER]


async def test_eine_kennung_die_kein_geraet_des_hubs_ist_bleibt_beim_ablegen_wie_sie_ist(
    zuhause, ordner
):
    """Gerichtet wird nur, was genau die alte Kennung eines Geräts im Buch
    ist. Fremde Kennungen, Szenen, die Sonne, abgeleitete Fühler und ein
    Text, der eine Kennung bloss enthält, bleiben - und ohne etwas zu
    richten, ist es derselbe Plan, nicht eine Kopie."""
    plan = haus(KAFFEE_SCHALTER, "light.fremdes_ding", "scene.szene_kino", "sun.sun", STUBE)
    plan["floors"][0]["placements"].append({"id": "f", "entity_id": "sensor.demo_x_temp_ab12"})
    plan["floors"][0]["rooms"][0]["name"] = f"{KAFFEE_LICHT} im Flur"
    plan["settings"]["je_geraet"] = {"light.fremdes_ding": {"hoehe": 1.2}}
    await speichern(zuhause, plan)
    assert zuhause.haus3d._building is plan
    assert await ruf(zuhause, "building/get") == {"building": plan, "revision": 1, "plan": "main"}
    assert lesen(ordner / "plan-main.json")["building"] == plan
    # Gerichtet wird genau eine Stelle - und nur sie ändert sich.
    mit_alter = haus(KAFFEE_SCHALTER, KAFFEE_LICHT, STUBE)
    mit_alter["floors"][0]["rooms"][0]["name"] = f"{KAFFEE_LICHT} im Flur"
    assert await speichern(zuhause, mit_alter, base_revision=1) == {"revision": 2}
    gericht = (await ruf(zuhause, "building/get"))["building"]
    assert geraete_im_plan(gericht) == [KAFFEE_SCHALTER, KAFFEE_SCHALTER, STUBE]
    assert gericht["floors"][0]["rooms"][0]["name"] == f"{KAFFEE_LICHT} im Flur"


async def test_ein_plan_den_ein_umzug_ueber_die_grenze_hebt_ist_nach_dem_neustart_noch_da(
    tmp_path, ordner, monkeypatch
):
    """``light.x`` → ``switch.x`` kostet ein Zeichen je Stelle, und der
    Umzug schreibt Plan und Punkte ohne Prüfung. Ein Plan, der knapp unter
    der Grenze lag, kam so darüber - und galt beim nächsten Start als
    unlesbar: leeres Haus, und seine Punkte fehlten in der Liste."""
    monkeypatch.setattr(p, "MAX_PLAN_ZEICHEN", 3000)
    plan = haus(*[KAFFEE_LICHT] * 8, STUBE)
    plan["floors"][0]["notiz"] = ""
    leer = len(json.dumps(plan, ensure_ascii=False, separators=(",", ":")))
    plan["floors"][0]["notiz"] = "x" * (p.MAX_PLAN_ZEICHEN - leer)
    assert len(json.dumps(plan, ensure_ascii=False, separators=(",", ":"))) == p.MAX_PLAN_ZEICHEN
    async with laufend(tmp_path) as hub:
        await art_setzen(hub, KAFFEE, "licht")
        await speichern(hub, plan)
        await ruf(hub, "history/snapshot")
        # Die Wahl zurücknehmen: acht Mal ein Zeichen mehr.
        await art_setzen(hub, KAFFEE, None)
        gewachsen = (await ruf(hub, "building/get"))["building"]
        assert geraete_im_plan(gewachsen)[:2] == [KAFFEE_SCHALTER] * 2
        assert not p.plan_brauchbar(gewachsen)
        assert len(json.dumps(gewachsen, ensure_ascii=False, separators=(",", ":"))) > p.MAX_PLAN_ZEICHEN
    async with laufend(tmp_path) as hub:
        stand = await ruf(hub, "building/get")
        assert (stand["revision"], stand["building"]) == (2, gewachsen)
        assert [(q["revision"], q["floors"]) for q in await punkte(hub)] == [(1, 1)]
        # Von aussen gilt die Grenze weiter - und sagt es mit ihrem Satz.
        fehler = await absage(hub, "building/save", building=gewachsen, base_revision=2)
        assert fehler.code == "too_large"
        assert "zu gross" in fehler.message


async def test_beim_start_zieht_um_was_sich_geaendert_hat_waehrend_der_hub_stand(tmp_path, ordner):
    """Etwa ein Plan aus einer Sicherung von damals, als die Steckdose noch
    ein Licht war."""
    ordner.mkdir()
    (ordner / "plan-main.json").write_text(
        json.dumps({"revision": 3, "building": haus(KAFFEE_LICHT, STUBE)}), "utf-8"
    )
    (ordner / "kennungen.json").write_text(
        json.dumps({"geraete": {KAFFEE: KAFFEE_LICHT}, "raeume_offen": {}}), "utf-8"
    )
    hub = neuer_hub(tmp_path)
    gehoert = mithoeren(hub)
    await hub.start()
    try:
        stand = await ruf(hub, "building/get")
        assert (stand["revision"], geraete_im_plan(stand["building"])) == (4, [KAFFEE_SCHALTER, STUBE])
        assert gehoert == [{"plan": "main", "revision": 4}]
        assert buch(ordner)[KAFFEE] == KAFFEE_SCHALTER
    finally:
        await hub.stop()


async def test_ohne_meta_provider_wird_nicht_verglichen(zuhause, ordner):
    """Ohne ihn rechnet die Registry die Art ohne die Wahl aus der App -
    der Plan zöge hin und beim nächsten Start wieder zurück."""
    dienst = zuhause.haus3d
    await dienst.stop()
    # Der Stand: In der App ist die Steckdose ein Licht, und so steht sie im Plan.
    (ordner / "plan-main.json").write_text(
        json.dumps({"revision": 3, "building": haus(KAFFEE_LICHT)}), "utf-8"
    )
    (ordner / "kennungen.json").write_text(
        json.dumps({"geraete": {KAFFEE: KAFFEE_LICHT}, "raeume_offen": {}}), "utf-8"
    )
    vorher = abbild(ordner)
    geber = zuhause.registry.meta_provider
    zuhause.registry.meta_provider = None
    try:
        # Die Registry nennt sie jetzt «switch» - ohne die Wahl aus der App.
        assert zuhause.registry.get(KAFFEE).kind == "switch"
        await dienst.start()
        entity = zuhause.registry.get(KAFFEE).as_dict()
        await zuhause.bus.publish("state_changed", {"entity_id": KAFFEE, "entity": entity})
        await zuhause.bus.publish("entity_added", {"entity": entity})
        # Es steht nicht einmal ein Vergleich an.
        assert not dienst._laufend
        await dienst.abwarten()
        stand = await ruf(zuhause, "building/get")
        assert (stand["revision"], geraete_im_plan(stand["building"])) == (3, [KAFFEE_LICHT])
        assert abbild(ordner) == vorher
    finally:
        zuhause.registry.meta_provider = geber
    # Mit ihm wird verglichen - die Gegenprobe, dass oben wirklich etwas anstand.
    await dienst.stop()
    await dienst.start()
    stand = await ruf(zuhause, "building/get")
    assert (stand["revision"], geraete_im_plan(stand["building"])) == (4, [KAFFEE_SCHALTER])


async def test_haelt_der_hub_zwischen_meldung_und_umzug_an_zieht_nichts_mehr_um(zuhause, ordner):
    """Der Umzug wartet an der Sperre. Hält der Hub inzwischen an, hat die
    Registry ihre Angaben aus der App schon verloren - die Art, mit der
    die Meldung kam, gälte beim nächsten Start nicht mehr."""
    dienst = zuhause.haus3d
    await speichern(zuhause, haus(KAFFEE_SCHALTER))
    vorher = abbild(ordner)
    geber = zuhause.registry.meta_provider
    async with dienst._sperre:
        await art_melden(zuhause, KAFFEE, "licht")
        # Der Vergleich steht an und wartet - und jetzt fällt der Geber weg.
        assert len(dienst._laufend) == 1
        zuhause.registry.meta_provider = None
    try:
        await dienst.abwarten()
        assert abbild(ordner) == vorher
        assert (await ruf(zuhause, "building/get"))["revision"] == 1
    finally:
        zuhause.registry.meta_provider = geber


async def test_wartet_ein_umzug_noch_wenn_der_dienst_haelt_schreibt_er_nichts_mehr(zuhause, ordner):
    """``stop()`` schreibt nichts - auch nicht über einen Vergleich, der
    vor dem Halt angestossen wurde und erst danach an die Reihe kommt."""
    dienst = zuhause.haus3d
    await speichern(zuhause, haus(KAFFEE_SCHALTER))
    vorher = abbild(ordner)
    async with dienst._sperre:
        await art_melden(zuhause, KAFFEE, "licht")
        halt = asyncio.ensure_future(dienst.stop())
        await asyncio.sleep(0.05)
        assert not halt.done()
    await halt
    await dienst.abwarten()
    assert abbild(ordner) == vorher


async def test_ein_neues_geraet_wartet_nicht_auf_die_platte_des_3d_hauses(zuhause, ordner):
    """Der Bus wartet jeden Zuhörer ab. Zöge der Zuhörer selbst um, kehrte
    ``registry.add`` erst zurück, wenn das Kennbuch geschrieben ist - eine
    Integration, die gerade ihre Geräte anmeldet, stünde so lange (gesehen
    an tests/test_nintendo.py: Die Kachel war da, die Integration wusste
    es noch nicht)."""
    dienst = zuhause.haus3d
    echt = dienst._ablage.kennungen_schreiben
    drin, weiter = threading.Event(), threading.Event()

    def angehalten(kennbuch, raeume_offen):
        drin.set()
        weiter.wait(5)
        echt(kennbuch, raeume_offen)

    dienst._ablage.kennungen_schreiben = angehalten
    entity = zuhause.registry.get(KAFFEE)
    await zuhause.registry.remove(KAFFEE)
    zuhause._meta_by_entity[KAFFEE] = {"entity_id": KAFFEE, "device_art": "licht"}
    try:
        # Kehrt zurück, obwohl die Platte hängt.
        await asyncio.wait_for(zuhause.registry.add(entity), timeout=2)
        assert await asyncio.to_thread(drin.wait, 5)
        assert buch(ordner)[KAFFEE] == KAFFEE_SCHALTER
    finally:
        weiter.set()
    await dienst.abwarten()
    assert buch(ordner)[KAFFEE] == KAFFEE_LICHT


async def test_meldet_sich_ein_geraet_mehrmals_steht_nur_ein_vergleich_an(zuhause, ordner):
    """Ein neues Gerät meldet seinen Zustand oft mehrmals, bevor die Sperre
    frei wird."""
    dienst = zuhause.haus3d
    await speichern(zuhause, haus(KAFFEE_SCHALTER))
    async with dienst._sperre:
        await art_melden(zuhause, KAFFEE, "licht")
        for _ in range(5):
            await zuhause.registry.update_state(KAFFEE, {"on": True})
            await zuhause.registry.update_state(KAFFEE, {"on": False})
        assert len(dienst._laufend) == 1
    await dienst.abwarten()
    stand = await ruf(zuhause, "building/get")
    assert (stand["revision"], geraete_im_plan(stand["building"])) == (2, [KAFFEE_LICHT])


async def test_verglichen_wird_mit_dem_was_die_registry_dann_sagt(zuhause, ordner):
    """Zweimal umentschieden, bevor der erste Vergleich an der Reihe war:
    Es gilt der Stand von jetzt, nicht der aus der ersten Meldung - sonst
    zöge der Plan auf eine Kennung, die es schon nicht mehr gibt."""
    dienst = zuhause.haus3d
    await speichern(zuhause, haus(KAFFEE_SCHALTER))
    gehoert = mithoeren(zuhause)
    async with dienst._sperre:
        await art_melden(zuhause, KAFFEE, "licht")
        await art_melden(zuhause, KAFFEE, None)
    await dienst.abwarten()
    stand = await ruf(zuhause, "building/get")
    assert (stand["revision"], geraete_im_plan(stand["building"])) == (1, [KAFFEE_SCHALTER])
    assert gehoert == []
    assert buch(ordner)[KAFFEE] == KAFFEE_SCHALTER


def anhalten_beim_plan(ablage, monkeypatch):
    """Das Schreiben des Plans hält an, bis der Test es weitergehen lässt.

    Gibt ``(drin, weiter)`` zurück: ``drin`` wird gesetzt, sobald ein Umzug
    mitten im Schreiben steht; ``weiter.set()`` lässt ihn fertig werden.
    """
    echt = ablage.plan_schreiben
    drin, weiter = threading.Event(), threading.Event()

    def langsam(revision, building):
        drin.set()
        weiter.wait(5)
        echt(revision, building)

    monkeypatch.setattr(ablage, "plan_schreiben", langsam)
    return drin, weiter


async def test_ein_zweiter_artwechsel_waehrend_des_umzugs_wird_nicht_verschluckt(
    zuhause, ordner, monkeypatch
):
    """Die Abkürzung beim Zuhören verglich mit der Art, die erst am Ende
    eines Umzugs nachgeführt wird. Wer die Wahl zurücknahm, während der
    Plan noch schrieb, bekam seine Meldung als «nichts geändert»
    abgetan - und der laufende Umzug endete auf dem Stand von vorher."""
    dienst = zuhause.haus3d
    await speichern(zuhause, haus(KAFFEE_SCHALTER))
    drin, weiter = anhalten_beim_plan(dienst._ablage, monkeypatch)
    try:
        await zuhause.set_entity_meta(KAFFEE, device_art="licht")
        assert await asyncio.to_thread(drin.wait, 5)
        # Der Plan wird gerade geschrieben: jetzt die Wahl zurücknehmen.
        await art_melden(zuhause, KAFFEE, None)
    finally:
        weiter.set()
    await dienst.abwarten()
    assert zuhause.registry.get(KAFFEE).kind == "switch"
    stand = await ruf(zuhause, "building/get")
    assert geraete_im_plan(stand["building"]) == [KAFFEE_SCHALTER]
    assert lesen(ordner / "plan-main.json")["building"] == stand["building"]
    assert buch(ordner)[KAFFEE] == KAFFEE_SCHALTER
    # Und es bleibt so: Ohne Wechsel stösst eine Meldung nichts mehr an.
    revision = stand["revision"]
    await zuhause.registry.update_state(KAFFEE, {"on": True})
    await dienst.abwarten()
    assert (await ruf(zuhause, "building/get"))["revision"] == revision


async def test_wechselt_das_geraet_waehrend_der_dienst_beim_start_vergleicht_zieht_der_plan_nach(
    zuhause, ordner, monkeypatch
):
    """Derselbe Fall beim Start: Der Vergleich dort nimmt alle Geräte auf
    einmal mit und braucht länger als ein einzelner Umzug."""
    dienst = zuhause.haus3d
    await dienst.stop()
    (ordner / "plan-main.json").write_text(
        json.dumps({"revision": 3, "building": haus(KAFFEE_SCHALTER, STUBE)}), "utf-8"
    )
    (ordner / "kennungen.json").write_text(
        json.dumps({"geraete": {KAFFEE: KAFFEE_SCHALTER}, "raeume_offen": {}}), "utf-8"
    )
    await zuhause.set_entity_meta(KAFFEE, device_art="licht")
    drin, weiter = anhalten_beim_plan(dienst._ablage, monkeypatch)
    start = asyncio.ensure_future(dienst.start())
    try:
        assert await asyncio.to_thread(drin.wait, 5)
        await art_melden(zuhause, KAFFEE, None)
    finally:
        weiter.set()
    await asyncio.wait_for(start, timeout=5)
    await dienst.abwarten()
    stand = await ruf(zuhause, "building/get")
    assert geraete_im_plan(stand["building"]) == [KAFFEE_SCHALTER, STUBE]
    assert buch(ordner)[KAFFEE] == KAFFEE_SCHALTER


async def test_scheitert_das_schreiben_des_kennbuchs_zieht_der_wechsel_zurueck_den_plan_trotzdem_mit(
    zuhause, ordner, caplog
):
    """Der Plan zog um, das Kennbuch liess sich nicht schreiben - im
    Speicher stand es schon neu, die Art noch alt. Wechselte das Gerät
    danach zurück, hielt die Abkürzung das für erledigt: Der Plan trug
    für immer die andere Kennung, auch nach einem Neustart."""
    ablage = zuhause.haus3d._ablage
    echt = ablage.kennungen_schreiben
    await speichern(zuhause, haus(KAFFEE_SCHALTER))

    def voll(*_args):
        raise OSError(28, "No space left on device")

    ablage.kennungen_schreiben = voll
    with caplog.at_level(logging.WARNING, logger=LOG):
        await art_setzen(zuhause, KAFFEE, "licht")
    assert any(z.startswith("haus3d ereignis=umzug_gescheitert ") for z in logzeilen(caplog))
    stand = await ruf(zuhause, "building/get")
    assert (stand["revision"], geraete_im_plan(stand["building"])) == (2, [KAFFEE_LICHT])
    assert buch(ordner)[KAFFEE] == KAFFEE_SCHALTER
    ablage.kennungen_schreiben = echt
    await art_setzen(zuhause, KAFFEE, None)
    stand = await ruf(zuhause, "building/get")
    assert (stand["revision"], geraete_im_plan(stand["building"])) == (3, [KAFFEE_SCHALTER])
    assert buch(ordner)[KAFFEE] == KAFFEE_SCHALTER


async def test_nach_dem_halt_zieht_ein_umzug_nicht_noch_einmal_nach(zuhause, ordner, monkeypatch):
    """Die zweite Runde gehört zum Umzug, der schon läuft - und nur, solange
    der Dienst zuhört. ``stop()`` wartet auf den laufenden Umzug, danach
    schreibt nichts mehr."""
    dienst = zuhause.haus3d
    await speichern(zuhause, haus(KAFFEE_SCHALTER))
    drin, weiter = anhalten_beim_plan(dienst._ablage, monkeypatch)
    try:
        await zuhause.set_entity_meta(KAFFEE, device_art="licht")
        assert await asyncio.to_thread(drin.wait, 5)
        await art_melden(zuhause, KAFFEE, None)
        halt = asyncio.ensure_future(dienst.stop())
        await asyncio.sleep(0.05)
        assert not halt.done()
    finally:
        weiter.set()
    await halt
    stand = lesen(ordner / "plan-main.json")
    # Der Umzug, der schrieb, ist zu Ende geschrieben - einen zweiten gibt es nicht.
    assert (stand["revision"], geraete_im_plan(stand["building"])) == (2, [KAFFEE_LICHT])


async def test_scheitert_der_umzug_an_der_platte_steht_es_im_log_und_er_wird_nachgeholt(
    zuhause, ordner, caplog
):
    """Auf den Umzug wartet niemand - was in ihm schiefgeht, stünde sonst
    nirgends. Das Kennbuch bleibt beim alten Eintrag, damit die nächste
    Meldung des Geräts es wieder versucht."""
    ablage = zuhause.haus3d._ablage
    echt = ablage.plan_schreiben
    await speichern(zuhause, haus(KAFFEE_SCHALTER))

    def voll(*_args):
        raise OSError(28, "No space left on device")

    ablage.plan_schreiben = voll
    with caplog.at_level(logging.WARNING, logger=LOG):
        await art_setzen(zuhause, KAFFEE, "licht")
    assert any(z.startswith("haus3d ereignis=umzug_gescheitert ") for z in logzeilen(caplog))
    stand = await ruf(zuhause, "building/get")
    assert (stand["revision"], geraete_im_plan(stand["building"])) == (1, [KAFFEE_SCHALTER])
    assert buch(ordner)[KAFFEE] == KAFFEE_SCHALTER
    ablage.plan_schreiben = echt
    await zuhause.registry.update_state(KAFFEE, {"on": True})
    await zuhause.haus3d.abwarten()
    stand = await ruf(zuhause, "building/get")
    assert (stand["revision"], geraete_im_plan(stand["building"])) == (2, [KAFFEE_LICHT])
    assert buch(ordner)[KAFFEE] == KAFFEE_LICHT


async def test_liess_sich_das_haus_nicht_lesen_stoesst_keine_zustandsmeldung_etwas_an(
    tmp_path, ordner, caplog
):
    """Ohne gelesenes Kennbuch gibt es nichts zu vergleichen. Sonst löste
    bei einer Platte, die sich nicht lesen lässt, jede Zustandsmeldung des
    Hauses einen Leseversuch und eine Warnung aus."""
    hub = neuer_hub(tmp_path)
    ablage = hub.haus3d._ablage
    echt = ablage.laden
    versuche = []

    def gesperrt():
        versuche.append(1)
        raise PermissionError(13, "Permission denied")

    ablage.laden = gesperrt
    await hub.start()
    try:
        assert len(versuche) == 1
        # Der eine Fehler vom Start steht im Log - danach kommt keiner mehr dazu.
        assert logzeilen(caplog) == ["haus3d ereignis=lesefehler fehler=[Errno 13] Permission denied"]
        caplog.clear()
        with caplog.at_level(logging.WARNING, logger=LOG):
            await hub.set_entity_meta(KAFFEE, device_art="licht")
            for an in (True, False, True):
                await hub.registry.update_state(KAFFEE, {"on": an})
            assert not hub.haus3d._laufend
        assert len(versuche) == 1
        assert logzeilen(caplog) == []
        assert not ordner.exists()
        # Sobald sich das Haus lesen lässt, vergleicht die nächste Meldung wieder.
        ablage.laden = echt
        assert (await ruf(hub, "building/get"))["revision"] == 0
        await hub.registry.update_state(KAFFEE, {"on": False})
        await hub.haus3d.abwarten()
        assert buch(ordner)[KAFFEE] == KAFFEE_LICHT
    finally:
        await hub.stop()


async def test_ein_entferntes_geraet_bleibt_im_kennbuch_und_zieht_beim_wiederkommen_um(
    zuhause, ordner
):
    """Eine Integration, die neu geladen wird, nimmt ihre Geräte für
    Minuten weg. Vergässe der Dienst dabei ihre Kennungen, wüsste er beim
    Wiederkommen nicht mehr, welche im Plan steht."""
    await speichern(zuhause, haus(KAFFEE_SCHALTER))
    entity = zuhause.registry.get(KAFFEE)
    vorher = abbild(ordner)
    await zuhause.registry.remove(KAFFEE)
    assert abbild(ordner) == vorher
    assert buch(ordner)[KAFFEE] == KAFFEE_SCHALTER
    # Während es fehlt, sagt jemand in der App: Das ist ein Licht.
    zuhause._meta_by_entity[KAFFEE] = {"entity_id": KAFFEE, "device_art": "licht"}
    await zuhause.registry.add(entity)
    await zuhause.haus3d.abwarten()
    stand = await ruf(zuhause, "building/get")
    assert (stand["revision"], geraete_im_plan(stand["building"])) == (2, [KAFFEE_LICHT])
    assert buch(ordner)[KAFFEE] == KAFFEE_LICHT


async def test_ein_geraet_das_beim_start_fehlt_behaelt_seinen_eintrag(tmp_path, ordner):
    """Eine Integration, die beim Start nicht hochkommt, ist kein Grund,
    ihre Geräte zu vergessen."""
    ordner.mkdir()
    (ordner / "kennungen.json").write_text(
        json.dumps(
            {"geraete": {"hue.lampe_flur": "light.hue_lampe_flur", KAFFEE: KAFFEE_SCHALTER}}
        ),
        "utf-8",
    )
    async with laufend(tmp_path):
        gemerkt = buch(ordner)
        assert gemerkt["hue.lampe_flur"] == "light.hue_lampe_flur"
        assert gemerkt[KAFFEE] == KAFFEE_SCHALTER
        # Die anderen kommen dazu.
        assert gemerkt["demo.light_livingroom"] == STUBE
    async with laufend(tmp_path):
        assert buch(ordner)["hue.lampe_flur"] == "light.hue_lampe_flur"


async def test_ein_zusammengefasstes_geraet_behaelt_seinen_eintrag(zuhause, ordner):
    """Es wird nicht mehr abgebildet - aber vielleicht löst jemand die
    Gruppe wieder auf, und dann steht es noch im Plan."""
    await speichern(zuhause, haus("light.demo_light_bedroom"))
    vorher = abbild(ordner)
    await zuhause.registry.set_combined("demo.light_bedroom", "gruppe.schlafzimmer")
    await zuhause.haus3d.abwarten()
    assert abbild(ordner) == vorher
    await zuhause.registry.set_combined("demo.light_bedroom", None)
    await zuhause.haus3d.abwarten()
    assert abbild(ordner) == vorher
    assert (await ruf(zuhause, "building/get"))["revision"] == 1


async def test_eine_zustandsmeldung_ohne_artwechsel_stoesst_nichts_an(zuhause, ordner):
    """Hier kommt jede Zustandsmeldung des Hauses vorbei - sie kostet einen
    Blick ins Wörterbuch, keine Aufgabe und keinen Griff zur Platte."""
    dienst = zuhause.haus3d
    vorher = abbild(ordner)
    for entity in zuhause.registry.all():
        daten = {"entity_id": entity.id, "entity": entity.as_dict()}
        await zuhause.bus.publish("state_changed", daten)
        await zuhause.bus.publish("entity_added", daten)
    await zuhause.bus.publish("state_changed", {"entity_id": "x"})
    await zuhause.bus.publish("state_changed", {"entity": {"kind": "light"}})
    await zuhause.registry.update_state("demo.light_livingroom", {"on": True, "brightness": 40})
    assert not dienst._laufend
    assert abbild(ordner) == vorher


async def test_nach_dem_halt_hoert_der_dienst_nicht_mehr_zu(zuhause, ordner):
    """Beim Abbau verschwinden die Geräte, und die Registry verliert ihre
    Angaben aus der App - da soll niemand mehr Kennungen vergleichen."""
    await speichern(zuhause, haus(KAFFEE_SCHALTER))
    await zuhause.haus3d.stop()
    vorher = abbild(ordner)
    await art_setzen(zuhause, KAFFEE, "licht")
    assert abbild(ordner) == vorher


# ── Räume ───────────────────────────────────────────────────────────────

KUECHE = haus3d.bereich_id("Küche")
KOCHEN = haus3d.bereich_id("Kochen")


async def test_umbenennen_allein_aendert_den_plan_nicht(tmp_path, ordner, caplog):
    """Der laufende Hub führt den Raum weiter unter dem alten Namen, und
    die Oberfläche findet die Geräte eines Raums über genau diesen Bereich.
    Zöge der Plan sofort um, zeigten seine Räume bis zum Neustart ins Leere."""
    async with laufend(tmp_path, rooms={"Küche": ["demo.light_livingroom"]}) as hub:
        await speichern(hub, haus(STUBE, bereich=KUECHE))
        gehoert = mithoeren(hub)
        plan_vorher = (ordner / "plan-main.json").read_bytes()
        with caplog.at_level(logging.INFO, logger=LOG):
            assert await hub.haus3d.raum_umbenannt("Küche", "Kochen") is None
        assert await ruf(hub, "building/get") == {
            "building": haus(STUBE, bereich=KUECHE), "revision": 1, "plan": "main",
        }
        assert (ordner / "plan-main.json").read_bytes() == plan_vorher
        assert gehoert == []
        assert lesen(ordner / "kennungen.json")["raeume_offen"] == {"Küche": "Kochen"}
        assert any(
            zeile.startswith("haus3d ereignis=raum_vorgemerkt ") for zeile in logzeilen(caplog)
        )


async def test_die_umbenennung_wird_erst_mit_der_neuen_raumliste_vollzogen_und_nur_einmal(
    tmp_path, ordner
):
    async with laufend(tmp_path, rooms={"Küche": ["demo.light_livingroom"]}) as hub:
        await speichern(hub, haus(STUBE, bereich=KUECHE, raeume=2))
        await ruf(hub, "history/snapshot")
        punkt = (await punkte(hub))[0]["id"]
        await hub.haus3d.raum_umbenannt("Küche", "Kochen")
    # Neustart, aber die config.yaml sagt noch «Küche»: Es bleibt vorgemerkt.
    async with laufend(tmp_path, rooms={"Küche": ["demo.light_livingroom"]}) as hub:
        stand = await ruf(hub, "building/get")
        assert stand == {"building": haus(STUBE, bereich=KUECHE, raeume=2), "revision": 1, "plan": "main"}
        assert lesen(ordner / "kennungen.json")["raeume_offen"] == {"Küche": "Kochen"}
    # Solange es beide gibt, auch: Dann ist «Kochen» ein anderes Zimmer.
    beide = {"Küche": ["demo.light_livingroom"], "Kochen": ["demo.light_bedroom"]}
    async with laufend(tmp_path, rooms=beide) as hub:
        assert (await ruf(hub, "building/get"))["revision"] == 1
    # Jetzt steht «Kochen» in der config.yaml, und «Küche» gibt es nicht mehr.
    hub = neuer_hub(tmp_path, rooms={"Kochen": ["demo.light_livingroom"]})
    gehoert = mithoeren(hub)
    await hub.start()
    try:
        stand = await ruf(hub, "building/get")
        assert stand == {"building": haus(STUBE, bereich=KOCHEN, raeume=2), "revision": 2, "plan": "main"}
        assert gehoert == [{"plan": "main", "revision": 2}]
        assert lesen(ordner / "kennungen.json")["raeume_offen"] == {}
        # Der Wiederherstellungspunkt zieht mit.
        datei = lesen(ordner / "verlauf" / f"{punkt}.json")
        assert [r["area_id"] for r in datei["building"]["floors"][0]["rooms"]] == [KOCHEN, KOCHEN]
    finally:
        await hub.stop()
    async with laufend(tmp_path, rooms={"Kochen": ["demo.light_livingroom"]}) as hub:
        assert (await ruf(hub, "building/get"))["revision"] == 2


async def test_ein_raumname_im_plan_der_kein_bereich_ist_bleibt_stehen(tmp_path, ordner):
    """Nur unter ``area_id``: Dieselbe Zeichenkette kann der Name eines Möbels sein."""
    plan = haus(bereich=KUECHE)
    plan["floors"][0]["furniture"][0]["name"] = KUECHE
    async with laufend(tmp_path, rooms={"Küche": ["demo.light_livingroom"]}) as hub:
        await speichern(hub, plan)
        await hub.haus3d.raum_umbenannt("Küche", "Kochen")
    async with laufend(tmp_path, rooms={"Kochen": ["demo.light_livingroom"]}) as hub:
        stockwerk = (await ruf(hub, "building/get"))["building"]["floors"][0]
        assert stockwerk["rooms"][0]["area_id"] == KOCHEN
        assert stockwerk["furniture"][0]["name"] == KUECHE


async def test_zweimal_umbenannt_zeigt_der_erste_name_auf_den_letzten(zuhause, ordner):
    """Im Plan steht noch der erste Name - die config.yaml zog nie nach."""
    dienst = zuhause.haus3d
    await dienst.raum_umbenannt("Büro", "Arbeitszimmer")
    await dienst.raum_umbenannt("Arbeitszimmer", "Studio")
    assert lesen(ordner / "kennungen.json")["raeume_offen"] == {
        "Büro": "Studio", "Arbeitszimmer": "Studio",
    }
    # Und zurück auf den Anfang: Für «Büro» steht nichts mehr an.
    await dienst.raum_umbenannt("Studio", "Büro")
    offen = lesen(ordner / "kennungen.json")["raeume_offen"]
    assert "Büro" not in offen and offen["Studio"] == "Büro"


@pytest.mark.parametrize("alt, neu", [("Küche", "Küche"), ("", "Kochen"), ("Küche", " "), (None, None)])
async def test_eine_umbenennung_die_keine_ist_merkt_niemand_vor(zuhause, ordner, alt, neu):
    vorher = abbild(ordner)
    await zuhause.haus3d.raum_umbenannt(alt, neu)
    assert abbild(ordner) == vorher


async def test_mehr_als_fuenfzig_vormerkungen_hebt_der_dienst_nicht_auf(zuhause, ordner):
    """Fällig wird eine nur, wenn jemand die config.yaml nachzieht - tut es
    niemand, bliebe sie für immer liegen."""
    for n in range(55):
        await zuhause.haus3d.raum_umbenannt(f"Alt {n}", f"Neu {n}")
    offen = lesen(ordner / "kennungen.json")["raeume_offen"]
    assert len(offen) == 50
    assert "Alt 0" not in offen and offen["Alt 54"] == "Neu 54"


# ── Bildschirme (Punkt 787) ─────────────────────────────────────────────


def haus_mit_bildschirmen(*moebel):
    """Ein Plan, dessen Möbel die gegebenen sind (Kennung, Art)."""
    plan = haus()
    plan["floors"][0]["furniture"] = [{"id": k, "type": art, "x": 1, "z": 1, "w": 1, "d": 0.2, "h": 0.7} for k, art in moebel]
    return plan


AUS = {"quelle": {"art": "aus"}}


async def test_bildschirme_setzen_braucht_das_recht_zu_zeichnen_und_schreibt_sonst_nichts(zuhause, ordner):
    await speichern(zuhause, haus_mit_bildschirmen(("tv1", "tv_wall")))
    with pytest.raises(PlanFehler) as fehler:
        await zuhause.haus3d.bildschirme_setzen({"bildschirme": {"tv1": AUS}}, admin=False, benutzer="Noah")
    assert fehler.value.code == "unauthorized"
    assert not (ordner / "bildschirme.json").exists()
    assert zuhause.haus3d.bildschirme_lesen() == {}


async def test_bildschirme_setzen_speichert_liest_zurueck_und_aendert_die_revision_des_plans_nicht(zuhause, ordner):
    await speichern(zuhause, haus_mit_bildschirmen(("tv1", "tv_wall"), ("pult", "desk")))
    revision = zuhause.haus3d.plan_lesen()[0]
    neu = await zuhause.haus3d.bildschirme_setzen({"bildschirme": {"tv1": AUS}}, admin=True, benutzer="Stefan")
    assert neu == {"tv1": {"quelle": {"art": "aus"}, "regeln": []}}
    assert zuhause.haus3d.bildschirme_lesen() == neu
    assert (ordner / "bildschirme.json").exists()
    assert zuhause.haus3d.plan_lesen()[0] == revision


async def test_bildschirme_setzen_schreibt_wer_und_wie_viele_ins_log_aber_keine_namen(zuhause, caplog):
    await speichern(zuhause, haus_mit_bildschirmen(("tv1", "tv_wall")))
    regel = {"fuehler": "binary_sensor.geheim_im_flur", "vergleich": "gleich", "wert": "on", "tafel": {"farbe": "rot", "text": "Geheimtext"}}
    with caplog.at_level(logging.INFO, logger=LOG):
        await zuhause.haus3d.bildschirme_setzen(
            {"bildschirme": {"tv1": {"quelle": {"art": "fuehler"}, "regeln": [regel]}}}, admin=True, benutzer="Stefan"
        )
    zeilen = [r.getMessage() for r in caplog.records if "bildschirme_gesetzt" in r.getMessage()]
    assert zeilen == ["haus3d ereignis=bildschirme_gesetzt wer=Stefan anzahl=1"]
    assert "geheim" not in caplog.text.lower()


async def test_bildschirme_setzen_lehnt_ein_moebel_ab_das_nicht_im_plan_steht(zuhause, ordner):
    await speichern(zuhause, haus_mit_bildschirmen(("sofa", "sofa")))
    with pytest.raises(ValueError, match="Bildfläche"):
        await zuhause.haus3d.bildschirme_setzen({"bildschirme": {"sofa": AUS}}, admin=True, benutzer="Stefan")
    with pytest.raises(ValueError, match="Bildfläche"):
        await zuhause.haus3d.bildschirme_setzen({"bildschirme": {"fehlt": AUS}}, admin=True, benutzer="Stefan")
    assert not (ordner / "bildschirme.json").exists()


async def test_ein_moebel_das_aus_dem_plan_verschwindet_nimmt_seine_einstellung_mit(zuhause):
    await speichern(zuhause, haus_mit_bildschirmen(("tv1", "tv_wall")))
    await zuhause.haus3d.bildschirme_setzen({"bildschirme": {"tv1": AUS}}, admin=True, benutzer="Stefan")
    await speichern(zuhause, haus_mit_bildschirmen(("tv9", "tv_wall")))
    assert zuhause.haus3d.bildschirme_lesen() == {}


async def test_zwei_gleichzeitige_einstellungen_verlieren_einander_nicht(zuhause, ordner):
    """Beide lesen sonst denselben bisherigen Stand (leer), mischten je ihren Bildschirm dazu und
    schrieben nacheinander: Der zweite Schreiber nähme den ersten wieder weg, und niemand
    bemerkte es. Die Sperre macht aus den beiden eine Reihe (Nachbesserung zu Punkt 787)."""
    await speichern(zuhause, haus_mit_bildschirmen(("tv1", "tv_wall"), ("pult", "desk")))
    ablage = zuhause.haus3d._ablage
    echt = ablage.bildschirme_schreiben

    def langsam(inhalt):
        time.sleep(0.05)
        echt(inhalt)

    ablage.bildschirme_schreiben = langsam
    await asyncio.gather(
        zuhause.haus3d.bildschirme_setzen({"bildschirme": {"tv1": AUS}}, admin=True, benutzer="Stefan"),
        zuhause.haus3d.bildschirme_setzen({"bildschirme": {"pult": AUS}}, admin=True, benutzer="Livia"),
    )
    assert set(zuhause.haus3d.bildschirme_lesen()) == {"tv1", "pult"}
    assert set(lesen(ordner / "bildschirme.json")["bildschirme"]) == {"tv1", "pult"}


async def test_bildschirme_setzen_reicht_die_fragen_nach_kamera_und_fuehler_an_die_pruefung_weiter(zuhause):
    await speichern(zuhause, haus_mit_bildschirmen(("tv1", "tv_wall")))
    with pytest.raises(ValueError, match="Kamera gibt es nicht"):
        await zuhause.haus3d.bildschirme_setzen(
            {"bildschirme": {"tv1": {"quelle": {"art": "kamera", "id": "camera.flur"}}}},
            admin=True, benutzer="Stefan", kamera_ok=lambda _k: False,
        )
    assert zuhause.haus3d.bildschirme_lesen() == {}


async def test_nach_einem_neustart_gilt_die_einstellung_und_wird_beim_lesen_wieder_geprueft(tmp_path, ordner):
    async with laufend(tmp_path) as hub:
        await speichern(hub, haus_mit_bildschirmen(("tv1", "tv_wall"), ("pult", "desk")))
        await hub.haus3d.bildschirme_setzen({"bildschirme": {"tv1": AUS}}, admin=True, benutzer="Stefan")
    # Aus einer Sicherung, die nie eine Prüfung sah: ein Schloss als Fühler und eine fremde Quelle.
    datei = ordner / "bildschirme.json"
    gespeichert = json.loads(datei.read_text("utf-8"))
    gespeichert["bildschirme"]["pult"] = {
        "quelle": {"art": "fuehler"},
        "regeln": [{"fuehler": "lock.haustuer", "vergleich": "gleich", "wert": "on", "tafel": {"farbe": "rot", "text": "x"}}],
    }
    datei.write_text(json.dumps(gespeichert), "utf-8")
    async with laufend(tmp_path) as hub:
        assert hub.haus3d.bildschirme_lesen() == {"tv1": {"quelle": {"art": "aus"}, "regeln": []}}


# ── Durchsage (Punkt 788): Ablage in der Datendatei ──────────────────────

RUHE = {"an": True, "von": "22:00", "bis": "07:00"}


async def test_die_ruhezeit_je_zimmer_ueberlebt_einen_neustart_und_wird_beim_lesen_geprueft(tmp_path):
    async with laufend(tmp_path) as hub:
        assert hub.haus3d.durchsage_ruhe_lesen() == {}
        hub.haus3d.durchsage_ruhe_setzen("Küche", RUHE)
        hub.haus3d.durchsage_ruhe_setzen("Bad", {**RUHE, "an": False})
    async with laufend(tmp_path) as hub:
        assert hub.haus3d.durchsage_ruhe_lesen() == {"Küche": RUHE, "Bad": {**RUHE, "an": False}}
        hub.haus3d.durchsage_ruhe_setzen("Bad", None)
        assert list(hub.haus3d.durchsage_ruhe_lesen()) == ["Küche"]


async def test_eine_ruhezeit_aus_einer_alten_sicherung_mit_unlesbarer_zeit_gilt_nicht(tmp_path):
    async with laufend(tmp_path) as hub:
        hub.data.set(hub.haus3d.DURCHSAGE_RUHE, [{"raum": "Küche", "an": True, "von": "x", "bis": "07:00"}])
        assert hub.haus3d.durchsage_ruhe_lesen() == {}


async def test_der_kinderschalter_ist_ohne_eintrag_aus_und_ueberlebt_einen_neustart(tmp_path):
    async with laufend(tmp_path) as hub:
        assert hub.haus3d.durchsage_kinder_erlaubt() is False
        hub.haus3d.durchsage_kinder_setzen(True)
    async with laufend(tmp_path) as hub:
        assert hub.haus3d.durchsage_kinder_erlaubt() is True
        hub.haus3d.durchsage_kinder_setzen(False)
        assert hub.haus3d.durchsage_kinder_erlaubt() is False


async def test_ein_kaputter_schalter_in_der_datei_gilt_als_aus(tmp_path):
    """Ein Wert, der nicht ausdrücklich ``True`` ist, schaltet die Kinder nie frei."""
    async with laufend(tmp_path) as hub:
        for roh in ([{"kinder": "ja"}], [{"kinder": 1}], ["quatsch"], []):
            hub.data.set(hub.haus3d.DURCHSAGE_EINSTELLUNG, roh)
            assert hub.haus3d.durchsage_kinder_erlaubt() is False


async def test_der_verlauf_gehoert_der_person_und_loeschen_raeumt_nur_ihre_zeilen_weg(zuhause):
    dienst = zuhause.haus3d
    dienst.uhr = lambda: 1_700_000_000.0
    dienst.durchsage_verlauf_anfuegen("anna", "Küche")
    dienst.durchsage_verlauf_anfuegen("ben", "Alle Zimmer")
    assert [z["ziel_text"] for z in dienst.durchsage_verlauf_lesen("anna")] == ["Küche"]
    dienst.durchsage_verlauf_loeschen("anna")
    assert dienst.durchsage_verlauf_lesen("anna") == []
    assert [z["ziel_text"] for z in dienst.durchsage_verlauf_lesen("ben")] == ["Alle Zimmer"]


async def test_der_verlauf_in_der_datei_traegt_keinen_text(tmp_path):
    async with laufend(tmp_path) as hub:
        hub.haus3d.durchsage_verlauf_anfuegen("anna", "Küche")
        zeilen = hub.data.get(hub.haus3d.DURCHSAGE_VERLAUF)
        assert len(zeilen) == 1 and set(zeilen[0]) == {"user", "ziel_text", "at"}


async def test_ruhende_boxen_sind_ohne_eingerichtete_ruhezeit_leer_und_sonst_die_im_ruhenden_zimmer(tmp_path):
    async with laufend(tmp_path, rooms={"Küche": ["demo.speaker_kitchen"]}) as hub:
        dienst = hub.haus3d
        boxen = [e for e in hub.registry.all() if e.id == "demo.speaker_kitchen"]
        assert boxen
        dienst.uhr = lambda: time.mktime((2025, 1, 1, 23, 0, 0, 0, 0, -1))
        assert dienst.durchsage_ruhende(boxen) == set()
        dienst.durchsage_ruhe_setzen("Küche", RUHE)
        assert dienst.durchsage_ruhende(boxen) == {"demo.speaker_kitchen"}
        dienst.uhr = lambda: time.mktime((2025, 1, 1, 12, 0, 0, 0, 0, -1))
        assert dienst.durchsage_ruhende(boxen) == set()


async def test_die_ruhezeit_zieht_mit_einem_umbenannten_zimmer_um(tmp_path):
    """Sie hängt am Namen. Ohne das gälte die Nachtruhe des Kinderzimmers nach dem
    Umbenennen nicht mehr - still, und nachts."""
    async with laufend(tmp_path, rooms={"Küche": ["demo.light_livingroom"]}) as hub:
        hub.haus3d.durchsage_ruhe_setzen("Küche", RUHE)
        await hub.haus3d.raum_umbenannt("Küche", "Kochen")
    async with laufend(tmp_path, rooms={"Kochen": ["demo.light_livingroom"]}) as hub:
        assert hub.haus3d.durchsage_ruhe_lesen() == {"Kochen": RUHE}
