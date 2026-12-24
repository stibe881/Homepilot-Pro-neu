"""Szenen mit Ausgang im Hub: auslösen, aktiv bleiben, beenden (Punkt 791).

Mit den Demo-Geräten: das Licht im Schlafzimmer ist das «Deckenlicht», der
Fernseher der «Beamer», die Kaffeemaschine die «Konsole». Die Uhr der Szenen
ist ersetzbar (``hub.scenes._jetzt``) - kein Test wartet auf eine Frist, ausser
dem einen, der die Selbst-Ausschalt-Uhr beim Klingeln ansieht.
"""

from __future__ import annotations

import asyncio
import time

import pytest

from homepilot.core import szenenausgang
from homepilot.core.config import ApiConfig, HubConfig
from homepilot.core.entity import Entity, EntityKind
from homepilot.core.errors import HomePilotError
from homepilot.core.hub import Hub

DECKE = "demo.light_bedroom"
BEAMER = "demo.tv_livingroom"
KONSOLE = "demo.switch_coffee"
LAMPE = "demo.light_livingroom"

ZOCKEN = {
    "id": "app_zocken",
    "name": "Zocken",
    "icon": "logo-playstation",
    "room": "Büro",
    "toggles": True,
    "exit_mode": "off",
    "actions": [
        {"entity_id": DECKE, "command": "turn_off"},
        {"entity_id": BEAMER, "command": "turn_on"},
        {"entity_id": KONSOLE, "command": "turn_on"},
        {"entity_id": LAMPE, "command": "turn_on"},
    ],
    "exit_actions": [
        {"command": "wait", "data": {"seconds": 0.01}},
        {"entity_id": DECKE, "command": "turn_on"},
    ],
}


class Uhr:
    """Eine Uhr, die nur vorgeht, wenn der Test es sagt.

    Sie beginnt bei der echten Zeit: Die Geräte stempeln ihre Wechsel mit der
    Uhr des Systems, und gegen eine beliebige Zahl liessen sie sich nicht
    vergleichen."""

    def __init__(self, start: float | None = None) -> None:
        self.jetzt = time.time() if start is None else start

    def __call__(self) -> float:
        return self.jetzt

    def weiter(self, sekunden: float) -> None:
        self.jetzt += sekunden


def make_config(**kw) -> HubConfig:
    return HubConfig(api=ApiConfig(), integrations=[{"integration": "demo"}], **kw)


async def hub_mit(scenes, **kw):
    hub = Hub(make_config(**kw))
    await hub.start()
    hub.data.set("scenes", scenes)
    hub.reload_scenes()
    hub.scenes._jetzt = Uhr()
    return hub


def zustand(hub, kennung: str) -> str:
    return str(hub.registry.get(kennung).state.get("state"))


async def schalte(hub, kennung: str, befehl: str) -> None:
    await hub.integrations.dispatch_command(kennung, befehl, {})


def mitschreiben(hub, wirft: dict[tuple[str, str], Exception] | None = None):
    """Alle Befehle der Szene aufzeichnen - und einzelne scheitern lassen."""
    echt = hub.integrations.dispatch_command
    protokoll: list[tuple[str, str]] = []

    async def spaeter(entity_id, command, data=None):
        protokoll.append((entity_id, command))
        if wirft and (entity_id, command) in wirft:
            raise wirft[(entity_id, command)]
        return await echt(entity_id, command, data)

    hub.integrations.dispatch_command = spaeter
    return protokoll


@pytest.fixture
async def hub():
    h = await hub_mit([ZOCKEN])
    yield h
    await h.stop()


async def beenden_moeglich(hub) -> None:
    """Die Ruhe nach dem letzten Druck verstreichen lassen."""
    hub.scenes._jetzt.weiter(szenenausgang.RUHE_NACH_DRUCK + 1)


# ── Auslösen und aktiv bleiben ─────────────────────────────────────────────


async def test_nach_dem_ausloesen_ist_die_szene_aktiv_und_beendbar(hub) -> None:
    szene = hub.scenes.get("app_zocken")
    assert hub.scenes.ist_aktiv(szene) is False

    result = await hub.scenes.toggle("app_zocken")

    assert result["failed"] == []
    assert zustand(hub, BEAMER) == "on" and zustand(hub, KONSOLE) == "on"
    assert hub.scenes.ist_aktiv(szene) is True
    assert hub.scenes.umkehrbar(szene, True) is True
    # Kein Rückweg: Der zweite Druck stellt nichts von vorher her.
    assert hub.scenes.undo_fuer("app_zocken") == []
    assert hub.scenes.merker_fuer("app_zocken") == hub.scenes._jetzt.jetzt


async def test_der_zweite_druck_schaltet_alles_aus_und_danach_das_deckenlicht_an(hub) -> None:
    await hub.scenes.toggle("app_zocken")
    assert zustand(hub, DECKE) == "off"
    await beenden_moeglich(hub)

    result = await hub.scenes.toggle("app_zocken")

    assert result["reverted"] is True and result["ended"] is True
    assert result["failed"] == []
    # Aus, was die Szene eingeschaltet hat - das Deckenlicht, das sie
    # selbst ausgeschaltet hatte, ist danach wieder an.
    assert zustand(hub, BEAMER) == "off"
    assert zustand(hub, KONSOLE) == "off"
    assert zustand(hub, LAMPE) == "off"
    assert zustand(hub, DECKE) == "on"
    assert hub.scenes.ist_aktiv(hub.scenes.get("app_zocken")) is False
    assert hub.scenes.merker_fuer("app_zocken") is None


async def test_die_reihenfolge_umgekehrt_dann_danach_mit_der_wartepause(hub) -> None:
    await hub.scenes.toggle("app_zocken")
    await beenden_moeglich(hub)
    protokoll = mitschreiben(hub)

    await hub.scenes.toggle("app_zocken")

    assert protokoll == [
        (LAMPE, "turn_off"),
        (KONSOLE, "turn_off"),
        (BEAMER, "turn_off"),
        # Der Warte-Schritt steht nicht im Protokoll (kein Gerät) - aber das
        # Deckenlicht kommt erst danach, nie vor dem letzten Aus.
        (DECKE, "turn_on"),
    ]


async def test_die_wartepause_im_danach_wird_wirklich_gewartet(hub, monkeypatch) -> None:
    await hub.scenes.toggle("app_zocken")
    await beenden_moeglich(hub)
    gewartet: list[float] = []
    echt = asyncio.sleep

    async def sleep(sekunden, *a):
        if sekunden:
            gewartet.append(sekunden)
        await echt(0)

    monkeypatch.setattr("homepilot.core.scenes.asyncio.sleep", sleep)
    await hub.scenes.toggle("app_zocken")
    assert gewartet == [0.01]


async def test_der_knopf_geht_aus_noch_bevor_das_danach_fertig_ist(hub) -> None:
    """Eine Pause im «Danach» darf den Knopf nicht Sekunden lang leuchten lassen."""
    await hub.scenes.toggle("app_zocken")
    await beenden_moeglich(hub)
    szene = hub.scenes.get("app_zocken")
    gesehen: list[bool] = []
    echt = hub.integrations.dispatch_command

    async def pruefen(entity_id, command, data=None):
        if (entity_id, command) == (DECKE, "turn_on"):
            gesehen.append(hub.scenes.ist_aktiv(szene))
        return await echt(entity_id, command, data)

    hub.integrations.dispatch_command = pruefen
    await hub.scenes.toggle("app_zocken")
    assert gesehen == [False]


async def test_die_quelle_im_protokoll_heisst_beendet(hub) -> None:
    quellen: list[str] = []
    hub.bus.subscribe("state_changed", lambda t, d: quellen.append((d["source"] or {}).get("label")))
    await hub.scenes.toggle("app_zocken")
    await beenden_moeglich(hub)
    quellen.clear()
    await hub.scenes.toggle("app_zocken")
    assert quellen and set(quellen) == {"Zocken beendet"}


async def test_ein_geraet_das_nicht_antwortet_haelt_den_rest_nicht_auf(hub) -> None:
    await hub.scenes.toggle("app_zocken")
    await beenden_moeglich(hub)
    mitschreiben(hub, {(KONSOLE, "turn_off"): ConnectionError("keine Antwort")})

    result = await hub.scenes.toggle("app_zocken")

    assert [f["entity_id"] for f in result["failed"]] == [KONSOLE]
    assert "keine Antwort" in result["failed"][0]["error"]
    assert zustand(hub, BEAMER) == "off"
    assert zustand(hub, DECKE) == "on"
    # Die Szene ist trotzdem beendet - sonst käme man nie mehr heraus.
    assert hub.scenes.merker_fuer("app_zocken") is None


async def test_ein_fehler_im_danach_wird_gemeldet_und_die_uebrigen_schritte_laufen(hub) -> None:
    hub.data.set("scenes", [{**ZOCKEN, "exit_actions": [
        {"entity_id": "gibt.es.nicht", "command": "turn_on"},
        {"entity_id": DECKE, "command": "turn_on"},
    ]}])
    hub.reload_scenes()
    await hub.scenes.toggle("app_zocken")
    await beenden_moeglich(hub)
    result = await hub.scenes.toggle("app_zocken")
    assert [f["entity_id"] for f in result["failed"]] == ["gibt.es.nicht"]
    assert zustand(hub, DECKE) == "on"


async def test_geraete_ohne_aus_befehl_bleiben_unberuehrt_und_werden_genannt() -> None:
    hub = await hub_mit([{**ZOCKEN, "actions": [
        {"entity_id": BEAMER, "command": "turn_on"},
        {"entity_id": "demo.kamera", "command": "turn_on"},
        {"entity_id": "demo.schloss", "command": "turn_on"},
    ]}])
    try:
        for kennung, kind in (("demo.kamera", EntityKind.CAMERA), ("demo.schloss", EntityKind.LOCK)):
            await hub.registry.add(Entity(
                id=kennung, kind=kind, name=kennung, integration="demo",
                state={"state": "on"}, commands=["turn_on", "turn_off", "unlock"],
            ))
        await hub.scenes.toggle("app_zocken")
        await beenden_moeglich(hub)
        protokoll = mitschreiben(hub)

        result = await hub.scenes.toggle("app_zocken")

        assert sorted(result["untouched"]) == ["demo.kamera", "demo.schloss"]
        assert (("demo.kamera", "turn_off") not in protokoll) and (("demo.schloss", "turn_off") not in protokoll)
        assert zustand(hub, BEAMER) == "off"
    finally:
        await hub.stop()


async def test_der_ausgang_oeffnet_nie_ein_schloss_und_verfaehrt_keine_store() -> None:
    hub = await hub_mit([{**ZOCKEN, "exit_actions": [], "actions": [
        {"entity_id": LAMPE, "command": "turn_on"},
        {"entity_id": "demo.schloss", "command": "unlock"},
        {"entity_id": "demo.store", "command": "open"},
    ]}])
    try:
        for kennung, kind, befehle in (
            ("demo.schloss", EntityKind.LOCK, ["lock", "unlock"]),
            ("demo.store", EntityKind.COVER, ["open", "close", "stop"]),
        ):
            await hub.registry.add(Entity(
                id=kennung, kind=kind, name=kennung, integration="demo", state={}, commands=befehle,
            ))
        await hub.scenes.toggle("app_zocken")
        await beenden_moeglich(hub)
        protokoll = mitschreiben(hub)
        await hub.scenes.toggle("app_zocken")
        assert protokoll == [(LAMPE, "turn_off")]
    finally:
        await hub.stop()


# ── Aktiv-Merker: wann die Szene als verlassen gilt ────────────────────────


async def test_die_sync_box_beendet_ihr_lichtspiel_und_die_szene_bleibt_aktiv(hub) -> None:
    """Der Hub schaltet das Lichtspiel selbst ab, wenn kein Bild kommt - die Szene gilt weiter."""
    await hub.scenes.toggle("app_zocken")
    szene = hub.scenes.get("app_zocken")
    hub.scenes._jetzt.weiter(szenenausgang.ANLAUF + szenenausgang.LEER_DAUER + 10)
    await schalte(hub, KONSOLE, "turn_off")  # die «Box» ist aus ...
    assert zustand(hub, BEAMER) == "on"  # ... der Beamer läuft noch
    assert hub.scenes.ist_aktiv(szene) is True


async def test_wer_alle_geraete_von_hand_ausschaltet_hat_die_szene_verlassen(hub) -> None:
    await hub.scenes.toggle("app_zocken")
    szene = hub.scenes.get("app_zocken")
    # Der Anlauf ist längst vorbei: ausgelöst vor einer halben Stunde.
    hub.scenes._jetzt.weiter(1800)
    hub.started_at -= 3600
    for kennung in (BEAMER, KONSOLE, LAMPE):
        await schalte(hub, kennung, "turn_off")
    # Die Wechsel sind eben erst geschehen: ein kurzes «aus» ist kein Ende.
    for kennung in (BEAMER, KONSOLE, LAMPE):
        hub.registry.get(kennung).last_change = hub.scenes._jetzt.jetzt
    assert hub.scenes.ist_aktiv(szene) is True
    hub.scenes._jetzt.weiter(szenenausgang.LEER_DAUER + 1)

    assert hub.scenes.ist_aktiv(szene) is False
    # Aufgeräumt - und der nächste Druck löst aus, statt zu beenden.
    assert hub.scenes.merker_fuer("app_zocken") is None
    result = await hub.scenes.toggle("app_zocken")
    assert "reverted" not in result
    assert zustand(hub, BEAMER) == "on"


async def test_der_hub_nennt_den_zeitpunkt_zu_dem_ein_nachsehen_sich_lohnt(hub) -> None:
    """Wer alles von Hand ausschaltet, hört von den Geräten nichts mehr - der Knopf soll trotzdem ausgehen."""
    szene = hub.scenes.get("app_zocken")
    assert hub.scenes.nachsehen_in(szene) is None  # läuft nicht
    await hub.scenes.toggle("app_zocken")
    # Alles läuft: nur ein Ereignis kann etwas ändern.
    assert hub.scenes.nachsehen_in(szene) is None
    for kennung in (BEAMER, KONSOLE, LAMPE):
        await schalte(hub, kennung, "turn_off")
    frist = hub.scenes.nachsehen_in(szene)
    assert frist is not None and 0 < frist <= szenenausgang.ANLAUF
    hub.scenes._jetzt.weiter(frist + 1)
    assert hub.scenes.ist_aktiv(szene) is False


async def test_von_hand_eingeschaltet_ohne_dass_die_szene_lief_macht_sie_nicht_aktiv(hub) -> None:
    for kennung in (BEAMER, KONSOLE, LAMPE):
        await schalte(hub, kennung, "turn_on")
    assert hub.scenes.ist_aktiv(hub.scenes.get("app_zocken")) is False
    assert hub.scenes.merker_fuer("app_zocken") is None


async def test_ist_keine_aktion_gelungen_gibt_es_keinen_merker() -> None:
    hub = await hub_mit([{**ZOCKEN, "actions": [
        {"entity_id": "gibt.es.nicht", "command": "turn_on"},
        {"entity_id": "gibt.es.auch.nicht", "command": "turn_on"},
    ]}])
    try:
        result = await hub.scenes.toggle("app_zocken")
        assert len(result["failed"]) == 2
        assert hub.scenes.merker_fuer("app_zocken") is None
        assert hub.scenes.ist_aktiv(hub.scenes.get("app_zocken")) is False
    finally:
        await hub.stop()


async def test_eine_gelungene_aktion_genuegt_fuer_den_merker() -> None:
    hub = await hub_mit([{**ZOCKEN, "actions": [
        {"entity_id": "gibt.es.nicht", "command": "turn_on"},
        {"entity_id": BEAMER, "command": "turn_on"},
    ]}])
    try:
        result = await hub.scenes.toggle("app_zocken")
        assert len(result["failed"]) == 1
        assert hub.scenes.ist_aktiv(hub.scenes.get("app_zocken")) is True
    finally:
        await hub.stop()


async def test_der_merker_steht_schon_waehrend_die_szene_noch_laeuft() -> None:
    """Eine Szene mit Wartepause soll nicht Sekunden lang dunkel bleiben, obwohl das Licht brennt."""
    hub = await hub_mit([{**ZOCKEN, "actions": [
        {"entity_id": BEAMER, "command": "turn_on"},
        {"command": "wait", "data": {"seconds": 0.2}},
        {"entity_id": KONSOLE, "command": "turn_on"},
    ]}])
    try:
        aufgabe = asyncio.create_task(hub.scenes.toggle("app_zocken"))
        await asyncio.sleep(0.05)
        assert hub.scenes.ist_aktiv(hub.scenes.get("app_zocken")) is True
        await aufgabe
    finally:
        await hub.stop()


async def test_der_merker_ueberlebt_einen_neustart(tmp_path) -> None:
    daten = str(tmp_path / "daten.json")
    hub = await hub_mit([ZOCKEN], data_file=daten)
    await hub.scenes.toggle("app_zocken")
    await hub.stop()

    neu = Hub(make_config(data_file=daten))
    await neu.start()
    try:
        szene = neu.scenes.get("app_zocken")
        # Nach dem Neustart melden sich die Geräte erst nach und nach (die
        # Demo-Geräte stehen wieder auf «aus»): Der Start zählt wie ein
        # neues Auslösen.
        assert neu.scenes.ist_aktiv(szene) is True
        neu.scenes._jetzt = Uhr(neu.started_at + szenenausgang.ANLAUF - 5)
        assert neu.scenes.ist_aktiv(szene) is True
        await beenden_moeglich(neu)
        result = await neu.scenes.toggle("app_zocken")
        assert result["ended"] is True
    finally:
        await neu.stop()


async def test_nach_dem_neustart_gilt_die_szene_nicht_ewig_wenn_nichts_mehr_laeuft(tmp_path) -> None:
    daten = str(tmp_path / "daten.json")
    # Nur die «Konsole»: Der Demo-Fernseher stünde nach dem Neustart wieder auf «an».
    nur_konsole = {**ZOCKEN, "actions": [{"entity_id": KONSOLE, "command": "turn_on"}], "exit_actions": []}
    hub = await hub_mit([nur_konsole], data_file=daten)
    await hub.scenes.toggle("app_zocken")
    await hub.stop()

    neu = Hub(make_config(data_file=daten))
    await neu.start()
    try:
        szene = neu.scenes.get("app_zocken")
        assert neu.scenes.ist_aktiv(szene) is True  # der Start zählt wie ein Auslösen
        neu.scenes._jetzt = Uhr(neu.started_at + szenenausgang.ANLAUF + szenenausgang.LEER_DAUER + 5)
        assert neu.scenes.ist_aktiv(szene) is False
    finally:
        await neu.stop()


async def test_ein_alter_merker_gilt_nach_dem_neustart_wieder_den_anlauf_lang(tmp_path) -> None:
    daten = str(tmp_path / "daten.json")
    nur_konsole = {**ZOCKEN, "actions": [{"entity_id": KONSOLE, "command": "turn_on"}], "exit_actions": []}
    hub = await hub_mit([nur_konsole], data_file=daten)
    await hub.scenes.toggle("app_zocken")
    # Ausgelöst vor einer Stunde (gestern abend, vor dem nächtlichen Update).
    hub.scenes._merker_setzen("app_zocken", time.time() - 3600)
    await hub.stop()

    neu = Hub(make_config(data_file=daten))
    await neu.start()
    try:
        szene = neu.scenes.get("app_zocken")
        # Die Konsole meldet sich nach dem Neustart noch nicht (die Demo-
        # Steckdose steht auf «aus»): Der Start zählt, nicht das alte Auslösen.
        neu.scenes._jetzt = Uhr(neu.started_at + szenenausgang.ANLAUF - 5)
        assert neu.scenes.ist_aktiv(szene) is True
        neu.scenes._jetzt = Uhr(neu.started_at + szenenausgang.ANLAUF + szenenausgang.LEER_DAUER + 5)
        assert neu.scenes.ist_aktiv(szene) is False
    finally:
        await neu.stop()


async def test_wird_die_szene_geloescht_raeumt_der_hub_ihren_merker_auf(hub) -> None:
    await hub.scenes.toggle("app_zocken")
    assert hub.data.get("scene_active")
    hub.data.set("scenes", [])
    hub.reload_scenes()
    assert hub.data.get("scene_active") == []


async def test_wird_die_szene_auf_restore_umgestellt_raeumt_der_hub_ihren_merker_auf(hub) -> None:
    await hub.scenes.toggle("app_zocken")
    hub.data.set("scenes", [{**ZOCKEN, "exit_mode": "restore"}])
    hub.reload_scenes()
    assert hub.data.get("scene_active") == []


async def test_umbenennen_behaelt_den_merker(hub) -> None:
    """Die Kennung bleibt - und damit das Aktiv-Sein."""
    await hub.scenes.toggle("app_zocken")
    hub.data.set("scenes", [{**ZOCKEN, "name": "Zocken im Büro"}])
    hub.reload_scenes()
    assert hub.scenes.ist_aktiv(hub.scenes.get("app_zocken")) is True


# ── Doppeltipp ─────────────────────────────────────────────────────────────


async def test_ein_zweiter_druck_waehrend_der_ausgang_laeuft_tut_nichts() -> None:
    hub = await hub_mit([ZOCKEN])
    try:
        await hub.scenes.toggle("app_zocken")
        await beenden_moeglich(hub)
        tor = asyncio.Event()
        echt = hub.integrations.dispatch_command
        aus_befehle: list[str] = []

        async def langsam(entity_id, command, data=None):
            if command == "turn_off":
                aus_befehle.append(entity_id)
                await tor.wait()
            return await echt(entity_id, command, data)

        hub.integrations.dispatch_command = langsam
        erster = asyncio.create_task(hub.scenes.toggle("app_zocken"))
        await asyncio.sleep(0.05)

        # Mit Frist: Ohne Sperre liefe der zweite Druck selbst in den Ausgang und
        # wartete ewig am Tor - der Test hinge, statt rot zu werden.
        zweiter = await asyncio.wait_for(hub.scenes.toggle("app_zocken"), 3)

        assert zweiter["busy"] is True and zweiter["failed"] == []
        assert "reverted" not in zweiter
        tor.set()
        ergebnis = await erster
        assert ergebnis["ended"] is True
        # Der Ausgang lief genau einmal: jedes Gerät einmal aus.
        assert sorted(aus_befehle) == sorted([LAMPE, KONSOLE, BEAMER])
    finally:
        await hub.stop()


async def test_ein_zweiter_druck_waehrend_das_ausloesen_laeuft_tut_nichts() -> None:
    hub = await hub_mit([ZOCKEN])
    try:
        tor = asyncio.Event()
        echt = hub.integrations.dispatch_command

        async def langsam(entity_id, command, data=None):
            if entity_id == BEAMER:
                await tor.wait()
            return await echt(entity_id, command, data)

        hub.integrations.dispatch_command = langsam
        erster = asyncio.create_task(hub.scenes.toggle("app_zocken"))
        await asyncio.sleep(0.05)
        zweiter = await asyncio.wait_for(hub.scenes.toggle("app_zocken"), 3)
        assert zweiter["busy"] is True
        tor.set()
        await erster
        assert hub.scenes.ist_aktiv(hub.scenes.get("app_zocken")) is True
    finally:
        await hub.stop()


async def test_ein_doppeltipp_nach_dem_ausloesen_beendet_die_szene_nicht_sofort(hub) -> None:
    await hub.scenes.toggle("app_zocken")
    hub.scenes._jetzt.weiter(0.3)  # der zweite Tipp, 300 ms später
    ergebnis = await hub.scenes.toggle("app_zocken")
    assert ergebnis["busy"] is True
    assert hub.scenes.ist_aktiv(hub.scenes.get("app_zocken")) is True
    assert zustand(hub, BEAMER) == "on"


async def test_ein_doppeltipp_nach_dem_beenden_loest_die_szene_nicht_sofort_wieder_aus(hub) -> None:
    await hub.scenes.toggle("app_zocken")
    await beenden_moeglich(hub)
    await hub.scenes.toggle("app_zocken")
    hub.scenes._jetzt.weiter(0.3)
    ergebnis = await hub.scenes.toggle("app_zocken")
    assert ergebnis["busy"] is True
    assert zustand(hub, BEAMER) == "off"
    # Wer es wirklich will, drückt nach der Ruhe noch einmal.
    await beenden_moeglich(hub)
    await hub.scenes.toggle("app_zocken")
    assert zustand(hub, BEAMER) == "on"


# ── revert und die Uhr ─────────────────────────────────────────────────────


async def test_revert_fuehrt_bei_alles_ausschalten_den_ausgang_aus(hub) -> None:
    await hub.scenes.toggle("app_zocken")
    result = await hub.scenes.revert("app_zocken")
    assert result["ended"] is True
    assert zustand(hub, BEAMER) == "off" and zustand(hub, DECKE) == "on"


async def test_revert_einer_szene_die_nur_ausloest_bleibt_ein_fehler() -> None:
    hub = await hub_mit([{**ZOCKEN, "toggles": False}])
    try:
        with pytest.raises(HomePilotError, match="löst nur aus"):
            await hub.scenes.revert("app_zocken")
    finally:
        await hub.stop()


async def test_die_selbst_ausschalt_uhr_fuehrt_denselben_ausgang_mit_dem_danach() -> None:
    hub = await hub_mit([{**ZOCKEN, "auto_off": 1}])
    try:
        # Die echte Uhr: Der Ausgang prüft nicht gegen die Testuhr.
        hub.scenes._jetzt = time.time
        await hub.scenes.toggle("app_zocken")
        assert zustand(hub, BEAMER) == "on"
        for _ in range(60):
            await asyncio.sleep(0.05)
            if hub.scenes.merker_fuer("app_zocken") is None:
                break
        await asyncio.sleep(0.1)
        assert hub.scenes.merker_fuer("app_zocken") is None
        assert zustand(hub, BEAMER) == "off"
        # Nicht nur das Aus: auch das Deckenlicht, wie beim zweiten Druck.
        assert zustand(hub, DECKE) == "on"
    finally:
        await hub.stop()


async def test_die_uhr_tut_nichts_wenn_die_szene_inzwischen_beendet_wurde() -> None:
    """Sonst ginge um neun das Deckenlicht an, weil jemand um acht alles abgestellt hat."""
    hub = await hub_mit([{**ZOCKEN, "auto_off": 1}])
    try:
        hub.scenes._jetzt = time.time
        await hub.scenes.toggle("app_zocken")
        hub.scenes._jetzt = Uhr(time.time() + 10)
        await hub.scenes.toggle("app_zocken")  # von Hand beendet
        await schalte(hub, DECKE, "turn_off")
        await asyncio.sleep(1.4)
        assert zustand(hub, DECKE) == "off"
    finally:
        await hub.stop()


async def test_die_uhr_tut_nichts_wenn_die_szene_von_hand_verlassen_wurde() -> None:
    hub = await hub_mit([{**ZOCKEN, "auto_off": 1}])
    try:
        echte_zeit = time.time
        hub.scenes._jetzt = echte_zeit
        await hub.scenes.toggle("app_zocken")
        for kennung in (BEAMER, KONSOLE, LAMPE):
            await schalte(hub, kennung, "turn_off")
        # Die Uhr geht weit vor: alles ist seit langem aus.
        hub.scenes._jetzt = lambda: echte_zeit() + szenenausgang.ANLAUF + szenenausgang.LEER_DAUER + 100
        await asyncio.sleep(1.4)
        assert zustand(hub, DECKE) == "off"
        assert hub.scenes.merker_fuer("app_zocken") is None
    finally:
        await hub.stop()


# ── Szenen ohne die neuen Einstellungen ────────────────────────────────────

RESTORE = {
    "id": "app_kino",
    "name": "Kino",
    "toggles": True,
    "actions": [{"entity_id": LAMPE, "command": "turn_on"}],
}


async def test_eine_restore_szene_verhaelt_sich_wie_bisher_ohne_sperre_und_ohne_merker() -> None:
    hub = await hub_mit([RESTORE])
    try:
        szene = hub.scenes.get("app_kino")
        assert szene.exit_mode == "restore" and szene.exit_actions == []
        await hub.scenes.toggle("app_kino")
        assert hub.scenes.undo_fuer("app_kino")
        assert hub.scenes.merker_fuer("app_kino") is None
        assert hub.scenes.ist_aktiv(szene) is True
        # Kein Doppeltipp-Schutz: der zweite Druck nimmt gleich zurück.
        result = await hub.scenes.toggle("app_kino")
        assert result == {"scene": szene.as_dict(), "failed": [], "reverted": True}
        assert zustand(hub, LAMPE) == "off"
        assert "app_kino" not in hub.scenes._sperren
    finally:
        await hub.stop()


async def test_eine_restore_szene_stellt_zurueck_und_fuehrt_danach_das_danach_aus() -> None:
    hub = await hub_mit([{**RESTORE, "exit_actions": [{"entity_id": DECKE, "command": "turn_on"}]}])
    try:
        await schalte(hub, DECKE, "turn_off")
        await hub.scenes.toggle("app_kino")
        await beenden_moeglich(hub)
        protokoll = mitschreiben(hub)

        result = await hub.scenes.toggle("app_kino")

        assert result["reverted"] is True and "ended" not in result
        # Erst der Rückweg (die Lampe war vorher aus), dann das «Danach».
        assert protokoll == [(LAMPE, "turn_off"), (DECKE, "turn_on")]
        assert zustand(hub, DECKE) == "on"
    finally:
        await hub.stop()


async def test_bei_restore_hat_das_danach_auch_nach_der_selbst_ausschalt_uhr_seinen_platz() -> None:
    hub = await hub_mit([{**RESTORE, "auto_off": 1, "exit_actions": [{"entity_id": DECKE, "command": "turn_on"}]}])
    try:
        await schalte(hub, DECKE, "turn_off")
        await hub.scenes.toggle("app_kino")
        for _ in range(60):
            await asyncio.sleep(0.05)
            if not hub.scenes.undo_fuer("app_kino"):
                break
        await asyncio.sleep(0.1)
        assert zustand(hub, LAMPE) == "off"
        assert zustand(hub, DECKE) == "on"
    finally:
        await hub.stop()


async def test_bei_restore_ohne_gespeicherten_rueckweg_nimmt_der_druck_zurueck_was_sich_eindeutig_zuruecknehmen_laesst() -> None:
    """Aktiv, aber ohne Rückweg (Punkt 803): Der Druck verlässt die Szene.

    Früher löste er sie hier wieder aus - und der Knopf blieb für immer auf
    «aktiv». Jetzt geht zurück, was ein eindeutiges Gegenteil hat (das Licht,
    das die Szene eingeschaltet hat, geht aus), und das «Danach» läuft.
    """
    hub = await hub_mit([{**RESTORE, "exit_actions": [{"entity_id": DECKE, "command": "turn_on"}]}])
    try:
        await schalte(hub, LAMPE, "turn_off")
        await schalte(hub, DECKE, "turn_off")
        await hub.scenes.toggle("app_kino")
        assert zustand(hub, LAMPE) == "on"
        hub.scenes._undo_setzen("app_kino", None)
        await beenden_moeglich(hub)
        result = await hub.scenes.toggle("app_kino")
        assert result.get("reverted") is True
        assert zustand(hub, LAMPE) == "off"
        assert zustand(hub, DECKE) == "on"
    finally:
        await hub.stop()


async def test_bei_restore_ohne_rueckweg_und_ohne_eindeutiges_gegenteil_loest_der_druck_wieder_aus() -> None:
    """Was sich nicht eindeutig zurücknehmen lässt, bleibt beim alten Verhalten."""
    gedimmt = {
        "id": "app_gedimmt",
        "name": "Gedimmt",
        "toggles": True,
        "actions": [
            {"entity_id": LAMPE, "command": "set_brightness", "data": {"brightness": 30}}
        ],
    }
    hub = await hub_mit([gedimmt])
    try:
        await hub.scenes.toggle("app_gedimmt")
        hub.scenes._undo_setzen("app_gedimmt", None)
        await beenden_moeglich(hub)
        result = await hub.scenes.toggle("app_gedimmt")
        assert "reverted" not in result
    finally:
        await hub.stop()


async def test_ein_erneutes_ausloesen_laesst_den_rueckweg_der_laufenden_szene_stehen() -> None:
    """Punkt 803: «Vorhin» ist der Stand vor dem ersten Druck, nicht der der Szene selbst."""
    hub = await hub_mit([RESTORE])
    try:
        await schalte(hub, LAMPE, "turn_off")
        await hub.scenes.activate("app_kino")
        erster = hub.scenes.undo_fuer("app_kino")
        assert erster
        await hub.scenes.activate("app_kino")  # Szene läuft schon: nichts neu rechnen
        assert hub.scenes.undo_fuer("app_kino") == erster
        await beenden_moeglich(hub)
        result = await hub.scenes.toggle("app_kino")
        assert result.get("reverted") is True
        assert zustand(hub, LAMPE) == "off"
    finally:
        await hub.stop()


async def test_loest_nur_aus_verwirft_ausgang_und_danach() -> None:
    hub = await hub_mit([{**ZOCKEN, "toggles": False}])
    try:
        szene = hub.scenes.get("app_zocken")
        assert szene.exit_mode == "restore" and szene.exit_actions == []
        await hub.scenes.toggle("app_zocken")
        assert hub.scenes.ist_aktiv(szene) is False
        assert hub.scenes.merker_fuer("app_zocken") is None
    finally:
        await hub.stop()


async def test_kaputte_werte_in_den_daten_ergeben_still_restore() -> None:
    hub = await hub_mit([{**RESTORE, "exit_mode": "kaputt", "exit_actions": "auch kaputt"}])
    try:
        szene = hub.scenes.get("app_kino")
        assert szene.exit_mode == "restore" and szene.exit_actions == []
    finally:
        await hub.stop()


async def test_eine_bridge_szene_wird_beim_beenden_ueber_ihre_lampen_ausgeschaltet() -> None:
    hub = await hub_mit([{**ZOCKEN, "exit_actions": [], "actions": [
        {"entity_id": "demo.scene_relax", "command": "activate"},
    ]}])
    try:
        szene_entity = hub.registry.get("demo.scene_relax")
        await hub.registry.update_state(
            "demo.scene_relax", {"lights": [LAMPE, DECKE], "state": "active"}
        )
        assert szene_entity.state["lights"] == [LAMPE, DECKE]
        await schalte(hub, LAMPE, "turn_on")
        await hub.scenes.toggle("app_zocken")
        await beenden_moeglich(hub)
        protokoll = mitschreiben(hub)
        await hub.scenes.toggle("app_zocken")
        assert protokoll == [(DECKE, "turn_off"), (LAMPE, "turn_off")]
    finally:
        await hub.stop()
