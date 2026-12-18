"""Szenen mit Ausgang, Nachbesserung nach der Prüfung (Punkt 791).

Jeder Test hier hält einen Fehler fest, den die Prüfer am Stand davor
gemessen haben: der Merker, der ohne Frage stehen blieb, das Gerät, das nur
«nicht erreichbar» meldet, das Nachrüsten ohne Bridge, die Beilage, die kein
Wörterbuch ist, und die Lücken der Mutationsprobe.
"""

from __future__ import annotations

import asyncio
import copy
import time

import pytest

from homepilot.core import spielszenen, szenenausgang
from homepilot.core.config import ApiConfig, HubConfig
from homepilot.core.hub import Hub

from .test_szenen_ausgang_dienst import (
    BEAMER,
    DECKE,
    KONSOLE,
    LAMPE,
    RESTORE,
    ZOCKEN,
    Uhr,
    beenden_moeglich,
    hub_mit,
    make_config,
    schalte,
    zustand,
)
from .test_szenen_ausgang_routen import auth, stand  # noqa: F401  (Fixture)


@pytest.fixture
async def hub():
    h = await hub_mit([ZOCKEN])
    yield h
    await h.stop()


async def von_hand_alles_aus(hub, kennungen=(BEAMER, KONSOLE, LAMPE)) -> None:
    """Alles ausschalten - und die Wechsel auf die Uhr der Szenen stempeln."""
    for kennung in kennungen:
        await schalte(hub, kennung, "turn_off")
        hub.registry.get(kennung).last_change = hub.scenes._jetzt.jetzt


# ── hub1-M1: der Merker räumt sich auf, auch wenn niemand fragt ────────────


async def test_der_waechter_raeumt_den_merker_auf_wenn_niemand_dazwischen_fragt(hub) -> None:
    await hub.scenes.toggle("app_zocken")
    hub.scenes._jetzt.weiter(1800)
    await von_hand_alles_aus(hub)
    hub.scenes._jetzt.weiter(10 * 3600)

    # Kein ist_aktiv, kein GET /api/scenes: nur der Zeitgeber des Hubs.
    hub.scenes._waechter_blick("app_zocken")

    assert hub.scenes.merker_fuer("app_zocken") is None
    # Am nächsten Tag den Beamer von Hand einschalten: keine leuchtende Szene.
    await schalte(hub, BEAMER, "turn_on")
    assert hub.scenes.ist_aktiv(hub.scenes.get("app_zocken")) is False


async def test_der_waechter_ist_nach_dem_ausloesen_gestellt_und_nach_dem_beenden_weg(hub) -> None:
    assert hub.scenes._waechter == {}
    await hub.scenes.toggle("app_zocken")
    assert "app_zocken" in hub.scenes._waechter
    await beenden_moeglich(hub)
    await hub.scenes.toggle("app_zocken")
    assert hub.scenes._waechter == {}


async def test_der_waechter_bleibt_gestellt_solange_die_szene_laeuft(hub) -> None:
    await hub.scenes.toggle("app_zocken")
    alter = hub.scenes._waechter["app_zocken"]

    hub.scenes._waechter_blick("app_zocken")

    # Neu gestellt (ein neuer Zeitgeber), und die Szene gilt weiter.
    assert hub.scenes._waechter["app_zocken"] is not alter
    assert hub.scenes.merker_fuer("app_zocken") is not None


async def test_der_waechter_stellt_sich_auf_das_ende_der_frist_und_nicht_auf_den_takt(hub) -> None:
    await hub.scenes.toggle("app_zocken")
    hub.scenes._jetzt.weiter(1800)
    await von_hand_alles_aus(hub)
    hub.scenes._jetzt.weiter(10)
    ausloesungen: list[float] = []
    echt = hub.scenes._waechter_stellen
    hub.scenes._waechter_stellen = lambda kennung, sek: (ausloesungen.append(sek), echt(kennung, sek))[1]

    hub.scenes._waechter_blick("app_zocken")

    # Noch 50 Sekunden Leerdauer, und der Takt ist 30: der Takt gilt.
    assert ausloesungen == [pytest.approx(szenenausgang.WAECHTER_TAKT)]
    hub.scenes._jetzt.weiter(35)
    hub.scenes._waechter_blick("app_zocken")
    # Jetzt fehlen 15 Sekunden: genau dann, mit dem kleinen Nachschlag.
    assert ausloesungen[-1] == pytest.approx(15 + szenenausgang.WAECHTER_NACHSCHLAG)


async def test_der_zeitgeber_laeuft_wirklich_und_raeumt_ohne_frage_auf(monkeypatch) -> None:
    monkeypatch.setattr(szenenausgang, "WAECHTER_TAKT", 0.05)
    hub = await hub_mit([ZOCKEN])
    try:
        await hub.scenes.toggle("app_zocken")
        hub.scenes._jetzt.weiter(1800)
        await von_hand_alles_aus(hub)
        hub.scenes._jetzt.weiter(10 * 3600)

        for _ in range(40):
            if hub.scenes.merker_fuer("app_zocken") is None:
                break
            await asyncio.sleep(0.05)

        assert hub.scenes.merker_fuer("app_zocken") is None
        assert hub.scenes._waechter == {}
    finally:
        await hub.stop()


async def test_nach_einem_neustart_der_szenen_ist_der_waechter_wieder_da(hub) -> None:
    await hub.scenes.toggle("app_zocken")
    hub.scenes._waechter_stoppen("app_zocken")
    assert hub.scenes._waechter == {}

    hub.reload_scenes()

    assert "app_zocken" in hub.scenes._waechter


async def test_wird_die_szene_geloescht_gibt_es_auch_keinen_waechter_mehr(hub) -> None:
    await hub.scenes.toggle("app_zocken")
    hub.data.set("scenes", [])
    hub.reload_scenes()
    assert hub.scenes._waechter == {}


async def test_der_hub_haelt_beim_beenden_alle_waechter_an() -> None:
    hub = await hub_mit([ZOCKEN])
    await hub.scenes.toggle("app_zocken")
    zeitgeber = hub.scenes._waechter["app_zocken"]
    await hub.stop()
    assert zeitgeber.cancelled()
    assert hub.scenes._waechter == {}


async def test_ein_fehler_beim_nachsehen_laesst_den_waechter_nicht_sterben(hub, monkeypatch) -> None:
    await hub.scenes.toggle("app_zocken")

    def kaputt(*_a):
        raise RuntimeError("kaputt")

    monkeypatch.setattr(hub.scenes, "_merker_gilt", kaputt)
    hub.scenes._waechter_blick("app_zocken")
    assert "app_zocken" in hub.scenes._waechter


# ── hub1-M2: ein Gerät, das nur «nicht erreichbar» meldet ──────────────────

NUR_LAMPE = {
    **ZOCKEN,
    "id": "app_nur_lampe",
    "actions": [{"entity_id": LAMPE, "command": "turn_on"}],
    "exit_actions": [],
}


async def nicht_erreichbar(hub, kennung: str, erreichbar: bool) -> None:
    """Die Erreichbarkeit wechselt, der Zustand bleibt - gestempelt auf die Uhr der Szenen."""
    await hub.registry.update_state(kennung, {}, available=erreichbar)
    hub.registry.get(kennung).last_availability_change = hub.scenes._jetzt.jetzt


async def test_die_registry_stempelt_nur_den_wechsel_der_erreichbarkeit() -> None:
    hub = await hub_mit([ZOCKEN])
    try:
        lampe = hub.registry.get(LAMPE)
        assert lampe.last_availability_change is None
        await hub.registry.update_state(LAMPE, {}, available=True)  # keine Wende
        assert lampe.last_availability_change is None
        await hub.registry.update_state(LAMPE, {}, available=False)
        erster = lampe.last_availability_change
        assert erster is not None
        await hub.registry.update_state(LAMPE, {}, available=False)  # wieder keine
        assert lampe.last_availability_change == erster
    finally:
        await hub.stop()


async def test_ein_nur_unerreichbares_geraet_gilt_erst_nach_der_leerdauer_als_aus() -> None:
    hub = await hub_mit([NUR_LAMPE])
    try:
        szene = hub.scenes.get("app_nur_lampe")
        await hub.scenes.toggle("app_nur_lampe")
        assert zustand(hub, LAMPE) == "on"
        hub.scenes._jetzt.weiter(2 * 3600)
        hub.registry.get(LAMPE).last_change = hub.scenes._jetzt.jetzt - 2 * 3600

        await nicht_erreichbar(hub, LAMPE, False)

        # Der Zustand steht auf «on», gewechselt hat nur die Erreichbarkeit.
        assert zustand(hub, LAMPE) == "on"
        assert hub.scenes.ist_aktiv(szene) is True
        hub.scenes._jetzt.weiter(szenenausgang.LEER_DAUER + 1)
        assert hub.scenes.ist_aktiv(szene) is False
        assert hub.scenes.merker_fuer("app_nur_lampe") is None
    finally:
        await hub.stop()


async def test_kommt_das_geraet_innerhalb_der_leerdauer_zurueck_gilt_die_szene_weiter() -> None:
    hub = await hub_mit([NUR_LAMPE])
    try:
        szene = hub.scenes.get("app_nur_lampe")
        await hub.scenes.toggle("app_nur_lampe")
        hub.scenes._jetzt.weiter(2 * 3600)
        hub.registry.get(LAMPE).last_change = hub.scenes._jetzt.jetzt - 2 * 3600
        await nicht_erreichbar(hub, LAMPE, False)
        hub.scenes._jetzt.weiter(20)

        await nicht_erreichbar(hub, LAMPE, True)

        hub.scenes._jetzt.weiter(szenenausgang.ANLAUF + 100)
        assert hub.scenes.ist_aktiv(szene) is True
    finally:
        await hub.stop()


def test_die_frist_rechnet_den_wechsel_der_erreichbarkeit_mit() -> None:
    """Rein: ``changed`` ist der spätere von Zustandswechsel und Ausfall."""
    aktionen = [{"entity_id": "a", "command": "turn_on"}]
    geraete = {
        "a": {"kind": "light", "state": {"state": "on"}, "available": False, "changed": 7000.0}
    }
    rest = szenenausgang.verlassen_fruehestens(aktionen, geraete, jetzt=7030.0, seit=0.0)
    assert rest == pytest.approx(szenenausgang.LEER_DAUER - 30)


# ── hub1-M3: Nachrüsten, wenn die Bridge schweigt ──────────────────────────


class BridgeAttrappe:
    """Eine Hue-Anbindung, die den Entertainment-Bereich (nicht) herausgibt."""

    name = "hue"

    def __init__(self, lampen: list[str] | None) -> None:
        self.lampen = lampen
        self.gefragt = 0

    async def teardown(self) -> None:
        return None

    async def bereich_lampen(self, _name: str) -> list[str] | None:
        self.gefragt += 1
        return self.lampen


async def buero_haus(hub, bridge: BridgeAttrappe | None) -> list[dict]:
    from .test_spielszenen_ausgang import alte_szene, haus_einrichten

    await haus_einrichten(hub)
    if bridge is not None:
        hub.integrations._integrations["hue"] = bridge
    alt = [alte_szene("buero_ps_zocken", "PS zocken")]
    hub.data.set("scenes", copy.deepcopy(alt))
    hub.data.set("einmalig", [{"id": spielszenen.MERKER}])
    return alt


async def test_antwortet_die_bridge_nicht_aendert_das_nachruesten_nichts_und_versucht_es_wieder(hub) -> None:
    alt = await buero_haus(hub, BridgeAttrappe(None))

    assert await spielszenen.nachruesten(hub) == []

    assert hub.data.get("scenes") == alt
    assert {"id": spielszenen.MERKER_AUSGANG} not in hub.data.get("einmalig")


async def test_antwortet_die_bridge_beim_naechsten_start_kommt_der_ausgang_dazu(hub) -> None:
    bridge = BridgeAttrappe(None)
    await buero_haus(hub, bridge)
    await spielszenen.nachruesten(hub)

    bridge.lampen = ["hue.tisch"]
    ergaenzt = await spielszenen.nachruesten(hub)

    assert ergaenzt == ["PS zocken"]
    szene = hub.data.get("scenes")[0]
    # Jetzt kennt der Hub den Bereich: Die Sync-Lampe geht aus, die übrige an.
    assert {"entity_id": "hue.tisch", "command": "turn_off"} in szene["exit_actions"]
    assert {"entity_id": "hue.spot", "command": "turn_on"} in szene["exit_actions"]
    assert {"id": spielszenen.MERKER_AUSGANG} in hub.data.get("einmalig")


async def test_ohne_hue_anbindung_gilt_was_es_gibt_und_der_marker_steht(hub) -> None:
    """Dann kommt die Antwort nie - ein Versuch bei jedem Start wäre vergeblich."""
    await buero_haus(hub, None)
    assert await spielszenen.nachruesten(hub) == ["PS zocken"]
    assert {"id": spielszenen.MERKER_AUSGANG} in hub.data.get("einmalig")


# ── hub1-N1: eine Beilage, die kein Wörterbuch ist ─────────────────────────

KAPUTT = {
    **ZOCKEN,
    "id": "app_kaputt",
    "actions": [
        {"entity_id": LAMPE, "command": "turn_on"},
        {"entity_id": DECKE, "command": "set_brightness", "data": "hell"},
    ],
}


def test_die_beilage_ist_immer_ein_woerterbuch() -> None:
    assert szenenausgang.daten_von({"data": "text"}) == {}
    assert szenenausgang.daten_von({"data": ["a"]}) == {}
    assert szenenausgang.daten_von({"data": None}) == {}
    assert szenenausgang.daten_von({}) == {}
    assert szenenausgang.daten_von({"data": {"x": 1}}) == {"x": 1}
    assert szenenausgang.daten_von("kein Wörterbuch") == {}


def test_eine_aktion_mit_text_als_beilage_ist_keine_gueltige_aktion() -> None:
    assert szenenausgang.aktion_ok({"entity_id": "a", "command": "turn_on", "data": "x"}) is False
    assert szenenausgang.aktion_ok({"entity_id": "a", "command": "turn_on", "data": {}}) is True
    assert szenenausgang.aktion_ok({"entity_id": "a", "command": "turn_on"}) is True


async def test_gespeicherter_unsinn_in_data_bringt_weder_die_liste_noch_den_druck_zu_fall() -> None:
    hub = await hub_mit([KAPUTT])
    try:
        szene = hub.scenes.get("app_kaputt")
        await hub.scenes.toggle("app_kaputt")
        # Früher: AttributeError an jedem Blick auf die Szene.
        assert hub.scenes.ist_aktiv(szene) is True
        await beenden_moeglich(hub)
        result = await hub.scenes.toggle("app_kaputt")
        assert result["ended"] is True
    finally:
        await hub.stop()


async def test_gespeicherter_unsinn_in_data_bringt_auch_restore_nicht_zu_fall() -> None:
    hub = await hub_mit([{**KAPUTT, "exit_mode": "restore"}])
    try:
        result = await hub.scenes.toggle("app_kaputt")
        assert "failed" in result  # früher: AttributeError im ersten Druck
        assert hub.scenes.ist_aktiv(hub.scenes.get("app_kaputt")) in (True, False)
    finally:
        await hub.stop()


def test_die_route_lehnt_text_als_data_ab_in_den_aktionen_und_im_danach(stand) -> None:  # noqa: F811
    client, _ = stand
    aktionen = [{"entity_id": LAMPE, "command": "set_brightness", "data": "hell"}]
    antwort = client.post(
        "/api/scenes", json={"name": "X", "actions": aktionen}, headers=auth()
    )
    assert antwort.status_code == 400
    danach = client.post(
        "/api/scenes",
        json={
            "name": "X",
            "actions": [{"entity_id": LAMPE, "command": "turn_on"}],
            "exit_actions": aktionen,
        },
        headers=auth(),
    )
    assert danach.status_code == 400


# ── hub1-N2: Lücken der Mutationsprobe ─────────────────────────────────────


async def test_der_start_ruestet_den_ausgang_nach(monkeypatch) -> None:
    aufrufe: list[Hub] = []

    async def merken(h: Hub) -> list[str]:
        aufrufe.append(h)
        return []

    monkeypatch.setattr(spielszenen, "nachruesten", merken)
    hub = Hub(HubConfig(api=ApiConfig(), integrations=[{"integration": "demo"}]))
    await hub.start()
    try:
        assert aufrufe == [hub]
    finally:
        await hub.stop()


def test_loest_nur_aus_wird_auch_im_gespeicherten_eintrag_verworfen(stand) -> None:  # noqa: F811
    from .test_szenen_ausgang_routen import SZENE, anlegen

    client, hub = stand
    kennung = anlegen(client)
    client.put(f"/api/scenes/{kennung}", json={**SZENE, "toggles": False}, headers=auth())
    eintrag = next(e for e in hub.data.get("scenes") if e["id"] == kennung)
    assert eintrag["exit_mode"] == "restore" and eintrag["exit_actions"] == []


def test_hoechstens_vierzig_danach_schritte() -> None:
    from .test_szenen_ausgang_routen import SZENE

    assert szenenausgang.MAX_EXIT_ACTIONS == 40
    schritt = {"entity_id": DECKE, "command": "turn_on"}
    assert len(szenenausgang.exit_actions_lesen([schritt] * 41)) == 40
    assert SZENE["exit_actions"]


def test_die_route_nimmt_vierzig_danach_schritte_und_lehnt_einundvierzig_ab(stand) -> None:  # noqa: F811
    from .test_szenen_ausgang_routen import SZENE

    client, _ = stand
    schritt = {"entity_id": DECKE, "command": "turn_on"}
    assert client.post("/api/scenes", json={**SZENE, "exit_actions": [schritt] * 40}, headers=auth()).status_code == 200
    assert client.post("/api/scenes", json={**SZENE, "exit_actions": [schritt] * 41}, headers=auth()).status_code == 422


async def test_das_danach_schaltet_sofort_auch_wenn_die_szene_einen_uebergang_hat() -> None:
    szene = {
        **ZOCKEN,
        "transition": 20,
        "actions": [{"entity_id": LAMPE, "command": "turn_on"}],
        "exit_actions": [{"entity_id": DECKE, "command": "set_brightness", "data": {"brightness": 40}}],
    }
    hub = await hub_mit([szene])
    try:
        await hub.scenes.toggle("app_zocken")
        await beenden_moeglich(hub)
        await hub.scenes.toggle("app_zocken")
        # Keine Rampe über zwanzig Sekunden: gesetzt, bevor der Druck zurück ist.
        assert hub.registry.get(DECKE).state.get("brightness") == 40
        assert hub.scenes._fades == set()
    finally:
        await hub.stop()


async def test_wer_von_restore_auf_alles_ausschalten_umstellt_verliert_den_alten_rueckweg() -> None:
    restore = {**ZOCKEN, "exit_mode": "restore", "exit_actions": []}
    hub = await hub_mit([restore])
    try:
        await hub.scenes.toggle("app_zocken")
        assert hub.scenes.undo_fuer("app_zocken") != []

        hub.data.set("scenes", [ZOCKEN])
        hub.reload_scenes()
        hub.scenes._jetzt.weiter(10)
        await hub.scenes.toggle("app_zocken")

        # Der Rückweg von gestern gälte einem Zustand, den niemand mehr will.
        assert hub.scenes.undo_fuer("app_zocken") == []
    finally:
        await hub.stop()


# ── hub1-N3: Szenen, die Geräte teilen ─────────────────────────────────────

KINO = {
    **ZOCKEN,
    "id": "app_kino",
    "name": "Kino",
    "actions": [
        {"entity_id": BEAMER, "command": "turn_on"},
        {"entity_id": KONSOLE, "command": "turn_on"},
    ],
    "exit_actions": [],
}
ALLEIN = {
    **ZOCKEN,
    "id": "app_allein",
    "name": "Allein",
    "actions": [{"entity_id": BEAMER, "command": "turn_on"}, {"entity_id": LAMPE, "command": "turn_on"}],
    "exit_actions": [],
}


def test_mitbeendet_ist_eine_szene_nur_wenn_alles_was_sie_traegt_ausgeschaltet_wurde() -> None:
    aktionen = [
        {"entity_id": "beamer", "command": "turn_on"},
        {"entity_id": "konsole", "command": "turn_on"},
    ]
    geraete = {k: {"kind": "media_player", "state": {}} for k in ("beamer", "konsole")}
    assert szenenausgang.mitbeendet(aktionen, geraete, {"beamer", "konsole", "decke"}) is True
    assert szenenausgang.mitbeendet(aktionen, geraete, {"beamer"}) is False
    # Eine Szene, die nichts prüfbar einschaltet, wird nie mitbeendet.
    assert szenenausgang.mitbeendet([], {}, {"beamer"}) is False


async def test_wer_eine_szene_beendet_beendet_die_mit_die_nur_an_denselben_geraeten_hing() -> None:
    hub = await hub_mit([ZOCKEN, KINO])
    try:
        await hub.scenes.toggle("app_zocken")
        await hub.scenes.toggle("app_kino")
        assert hub.scenes.merker_fuer("app_kino") is not None
        await beenden_moeglich(hub)

        await hub.scenes.toggle("app_zocken")

        # Sonst stünde «Kino» noch bis zu drei Minuten leuchtend da, und ein
        # Druck darauf beendete sie, statt sie zu starten.
        assert hub.scenes.merker_fuer("app_kino") is None
        assert hub.scenes.ist_aktiv(hub.scenes.get("app_kino")) is False
        assert hub.scenes._waechter.get("app_kino") is None
    finally:
        await hub.stop()


async def test_eine_szene_mit_einem_eigenen_geraet_laeuft_nach_dem_beenden_einer_anderen_weiter() -> None:
    hub = await hub_mit([KINO, ALLEIN])
    try:
        await hub.scenes.toggle("app_kino")
        await hub.scenes.toggle("app_allein")
        await beenden_moeglich(hub)

        # «Kino» schaltet Beamer und Konsole aus; die Lampe trägt «Allein» weiter.
        await hub.scenes.toggle("app_kino")

        assert zustand(hub, BEAMER) == "off" and zustand(hub, LAMPE) == "on"
        assert hub.scenes.merker_fuer("app_allein") is not None
        assert hub.scenes.ist_aktiv(hub.scenes.get("app_allein")) is True
    finally:
        await hub.stop()


# ── Nachprüfung: Lücken der zweiten Mutationsprobe (hub1-N2, hub2-T1) ──────


def danach_mit_rampe(basis: dict) -> dict:
    """Eine Szene mit Übergangszeit, deren «Danach» eine Helligkeit setzt."""
    return {
        **basis,
        "transition": 20,
        "exit_actions": [{"entity_id": DECKE, "command": "set_brightness", "data": {"brightness": 40}}],
    }


async def test_das_danach_einer_restore_szene_schaltet_sofort_auch_mit_uebergang() -> None:
    # Der Weg «Rückweg, dann Danach» (``_zuruecknehmen``) ist ein anderer
    # als der des Ausgangs «Alles ausschalten»: derselbe Fehler, eine
    # Rampe über zwanzig Sekunden im «Danach», liesse sich dort einschleppen,
    # ohne dass der Test des anderen Wegs es merkt.
    hub = await hub_mit([danach_mit_rampe(RESTORE)])
    try:
        await hub.scenes.toggle("app_kino")
        await beenden_moeglich(hub)
        await asyncio.wait_for(hub.scenes.toggle("app_kino"), 5)
        assert hub.registry.get(DECKE).state.get("brightness") == 40
        assert hub.scenes._fades == set()
    finally:
        await hub.stop()


async def test_das_danach_nach_der_selbst_ausschalt_uhr_schaltet_sofort_auch_mit_uebergang() -> None:
    hub = await hub_mit([danach_mit_rampe({**RESTORE, "auto_off": 30})])
    try:
        await hub.scenes.toggle("app_kino")
        szene = hub.scenes.get("app_kino")
        eintrag = next(e for e in hub.scenes._undo_lesen() if e.get("scene") == "app_kino")
        # Die Uhr selbst klingelt erst nach einer halben Stunde - hier ihr Handgriff.
        await asyncio.wait_for(hub.scenes._auto_aus(szene, eintrag), 5)
        assert hub.registry.get(DECKE).state.get("brightness") == 40
        assert hub.scenes._fades == set()
    finally:
        await hub.stop()


async def test_wer_die_szene_beendet_stoppt_auch_ihre_selbst_ausschalt_uhr() -> None:
    hub = await hub_mit([{**ZOCKEN, "auto_off": 30}])
    try:
        await hub.scenes.toggle("app_zocken")
        assert "app_zocken" in hub.scenes._uhren
        await beenden_moeglich(hub)
        await hub.scenes.toggle("app_zocken")
        # Sonst klingelte sie später an einer Szene, die längst aus ist.
        assert "app_zocken" not in hub.scenes._uhren
    finally:
        await hub.stop()


async def test_das_nachruesten_sagt_der_ablage_dass_sich_die_szenen_geaendert_haben(hub) -> None:
    # Die Szenen werden an Ort und Stelle ergänzt - ohne ``data.set`` bliebe
    # es im Speicher und ginge mit dem nächsten Neustart verloren.
    from .test_spielszenen_ausgang import alte_szene, haus_einrichten

    await haus_einrichten(hub)
    hub.data.set("scenes", [alte_szene("buero_ps_zocken", "PS zocken")])
    hub.data.set("einmalig", [{"id": spielszenen.MERKER}])
    geschrieben: list[tuple[str, list[dict]]] = []
    echt = hub.data.set

    def merken(schluessel: str, eintraege: list[dict]) -> None:
        geschrieben.append((schluessel, copy.deepcopy(eintraege)))
        echt(schluessel, eintraege)

    hub.data.set = merken  # type: ignore[method-assign]

    await spielszenen.nachruesten(hub)

    szenen = [e for k, e in geschrieben if k == "scenes"]
    assert szenen and szenen[-1][0]["exit_mode"] == "off"
    vermerke = [e for k, e in geschrieben if k == "einmalig"]
    assert vermerke and {"id": spielszenen.MERKER_AUSGANG} in vermerke[-1]


async def test_nach_einem_neustart_rechnet_das_nachsehen_ab_dem_start_nicht_ab_dem_alten_ausloesen(tmp_path) -> None:
    daten = str(tmp_path / "daten.json")
    nur_konsole = {**ZOCKEN, "actions": [{"entity_id": KONSOLE, "command": "turn_on"}], "exit_actions": []}
    hub = await hub_nach_ausloesen(nur_konsole, daten)
    # Ausgelöst vor einer Stunde (vor dem nächtlichen Update).
    hub.scenes._merker_setzen("app_zocken", time.time() - 3600)
    await hub.stop()

    neu = Hub(make_config(data_file=daten))
    await neu.start()
    try:
        szene = neu.scenes.get("app_zocken")
        neu.scenes._jetzt = Uhr(neu.started_at + 5)
        # Die Konsole meldet sich nach dem Start noch nicht: Der Anlauf zählt
        # ab dem Start. Ab dem alten Auslösen gerechnet wäre er längst um, der
        # Knopf ginge sofort aus und die App sähe nie wieder nach.
        assert neu.scenes.nachsehen_in(szene) == pytest.approx(szenenausgang.ANLAUF - 5, abs=1)
    finally:
        await neu.stop()


async def hub_nach_ausloesen(szene: dict, daten: str):
    hub = await hub_mit([szene], data_file=daten)
    await hub.scenes.toggle(szene["id"])
    return hub


def test_die_zahlen_des_ausgangs_stehen_wie_in_der_doku() -> None:
    # Die Doku (docs/szenen-ausgang.md) nennt diese Zahlen; wer eine ändert,
    # ändert dort den Satz mit - und merkt, dass die Geräte im Haus damit
    # anders umgehen müssen (der Beamer braucht gut eine halbe Minute).
    assert szenenausgang.ANLAUF == 180.0
    assert szenenausgang.LEER_DAUER == 60.0
    assert szenenausgang.RUHE_NACH_DRUCK == 2.0
    assert szenenausgang.WAECHTER_TAKT == 30.0
    assert szenenausgang.WAECHTER_NACHSCHLAG == 0.5
    assert szenenausgang.MAX_EXIT_ACTIONS == 40


def test_der_waechter_schaut_eine_halbe_sekunde_nach_dem_ende_der_frist_nach() -> None:
    assert szenenausgang.naechstes_nachsehen(10.0) == pytest.approx(10.5)
    # Nie später als der Takt.
    assert szenenausgang.naechstes_nachsehen(500.0) == szenenausgang.WAECHTER_TAKT
    assert szenenausgang.naechstes_nachsehen(None) == szenenausgang.WAECHTER_TAKT
