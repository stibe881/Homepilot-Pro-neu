"""Eine Szene darf einen Ablauf nicht für immer ruhen lassen (Punkt 806).

Der Anlass: Das Bewegungslicht im Gang schaltete weder ein noch aus. Der Ablauf
«Licht Gang» stand auf «aus», seit die Szene «Bescherung» ihn ruhen liess - und
niemand hatte ihn wieder eingeschaltet.
"""

import pytest

from homepilot.core import szenenrueckweg
from homepilot.core.config import ApiConfig, HubConfig
from homepilot.core.hub import Hub

LAMPE = "demo.light_livingroom"
SZENE = {
    "id": "besch",
    "name": "Bescherung",
    "actions": [
        {"entity_id": "licht_gang", "command": "automation_disable"},
        {"entity_id": LAMPE, "command": "turn_off"},
    ],
}


class Uhr:
    def __init__(self) -> None:
        self.jetzt = 1_000_000.0

    def __call__(self) -> float:
        return self.jetzt


@pytest.fixture
async def hub():
    haus = Hub(
        HubConfig(
            api=ApiConfig(),
            integrations=[{"integration": "demo"}],
            automations=[
                {"id": "licht_gang", "alias": "Licht Gang",
                 "trigger": {"type": "state", "entity_id": "demo.motion_hall", "to": "on"},
                 "actions": [{"type": "service", "entity_id": LAMPE, "command": "turn_on"}]},
            ],
        )
    )
    await haus.start()
    haus.scenes.load([SZENE], [])
    haus.scenes._jetzt = Uhr()
    yield haus
    await haus.stop()


def gang(hub):
    return next(a for a in hub.automations.automations if a.id == "licht_gang")


async def lampe(hub, befehl: str) -> None:
    await hub.integrations.dispatch_command(LAMPE, befehl, {})


# ── Der Fehler selbst ─────────────────────────────────────────────────────────


async def test_wer_die_szene_nach_dem_verlassen_neu_ausloest_bekommt_den_ablauf_beim_zurueck_wieder(
    hub,
) -> None:
    """Der Weg, auf dem «Licht Gang» tot blieb: auslösen, Licht an, erneut auslösen, zurück."""
    await lampe(hub, "turn_on")
    await hub.scenes.activate("besch")
    assert gang(hub).enabled is False
    await lampe(hub, "turn_on")  # jemand macht Licht: die Szene gilt nicht mehr
    assert hub.scenes.ist_aktiv(hub.scenes.get("besch")) is False
    await hub.scenes.toggle("besch")  # erneut ausgelöst - der Gang-Ablauf steht schon aus
    assert hub.scenes.ist_aktiv(hub.scenes.get("besch")) is True
    antwort = await hub.scenes.toggle("besch")
    assert antwort.get("reverted") is True
    assert gang(hub).enabled is True


async def test_ein_ablauf_den_jemand_von_hand_eingeschaltet_hat_bleibt_bei_dieser_entscheidung(
    hub,
) -> None:
    await hub.scenes.activate("besch")
    hub.automations.ablauf_stellen("licht_gang", "enable", "von Hand")
    await lampe(hub, "turn_on")
    await hub.scenes.toggle("besch")
    # Der Gang-Ablauf wurde von der Szene neu ausgeschaltet: Der Rückweg kennt
    # den Stand «an» von vorhin, so wie beim ersten Mal.
    assert gang(hub).enabled is False
    await hub.scenes.toggle("besch")
    assert gang(hub).enabled is True


# ── Die Freigabe ──────────────────────────────────────────────────────────────


async def test_nach_dem_auslösen_ist_die_freigabe_gestellt(hub) -> None:
    await hub.scenes.activate("besch")
    assert "besch" in hub.scenes._ruhe


async def test_die_szene_gilt_noch_dann_bleibt_der_ablauf_auch_nach_stunden_ruhend(hub) -> None:
    await lampe(hub, "turn_on")
    await hub.scenes.activate("besch")
    for _ in range(50):
        hub.scenes._jetzt.jetzt += 3600
        hub.scenes._ruhe_blick("besch")
    assert gang(hub).enabled is False


async def test_gilt_die_szene_nicht_mehr_springt_der_ablauf_nach_der_gnadenfrist_wieder_an(hub) -> None:
    await lampe(hub, "turn_on")
    await hub.scenes.activate("besch")
    await lampe(hub, "turn_on")  # verlassen
    hub.scenes._ruhe_blick("besch")  # erster Blick: merkt sich nur, seit wann
    assert gang(hub).enabled is False
    hub.scenes._jetzt.jetzt += hub.scenes.RUHE_GNADE - 1
    hub.scenes._ruhe_blick("besch")
    assert gang(hub).enabled is False
    hub.scenes._jetzt.jetzt += 2
    hub.scenes._ruhe_blick("besch")
    assert gang(hub).enabled is True


async def test_nach_der_freigabe_bleibt_vom_rueckweg_nur_das_licht_uebrig(hub) -> None:
    await lampe(hub, "turn_on")
    await hub.scenes.activate("besch")
    await lampe(hub, "turn_on")
    hub.scenes._ruhe_blick("besch")
    hub.scenes._jetzt.jetzt += hub.scenes.RUHE_GNADE + 1
    hub.scenes._ruhe_blick("besch")
    rest = hub.scenes.undo_fuer("besch")
    assert szenenrueckweg.ablauf_befehle(rest) == []
    assert [b["entity_id"] for b in rest] == [LAMPE]
    # Es gibt nichts mehr, wofür die Freigabe noch nachsehen müsste.
    assert "besch" not in hub.scenes._ruhe


async def test_ein_kurzes_licht_an_und_wieder_aus_setzt_die_gnadenfrist_zurueck(hub) -> None:
    await lampe(hub, "turn_on")
    await hub.scenes.activate("besch")
    await lampe(hub, "turn_on")
    hub.scenes._ruhe_blick("besch")
    hub.scenes._jetzt.jetzt += hub.scenes.RUHE_GNADE - 10
    await lampe(hub, "turn_off")  # die Szene gilt wieder
    hub.scenes._ruhe_blick("besch")
    await lampe(hub, "turn_on")  # und wieder nicht
    hub.scenes._jetzt.jetzt += 20
    hub.scenes._ruhe_blick("besch")
    hub.scenes._jetzt.jetzt += hub.scenes.RUHE_GNADE - 10
    hub.scenes._ruhe_blick("besch")
    assert gang(hub).enabled is False


async def test_ein_ablauf_der_schon_vor_der_szene_aus_war_bleibt_aus(hub) -> None:
    hub.automations.ablauf_stellen("licht_gang", "disable", "von Hand")
    await lampe(hub, "turn_on")
    await hub.scenes.activate("besch")
    await lampe(hub, "turn_on")
    for _ in range(5):
        hub.scenes._jetzt.jetzt += 3600
        hub.scenes._ruhe_blick("besch")
    assert gang(hub).enabled is False


async def test_eine_szene_die_nur_ausloest_hat_keine_freigabe(hub) -> None:
    hub.scenes.load([{**SZENE, "toggles": False}], [])
    await hub.scenes.activate("besch")
    assert "besch" not in hub.scenes._ruhe
    hub.scenes._ruhe_blick("besch")
    assert gang(hub).enabled is False


async def test_nach_einem_neustart_steht_die_freigabe_wieder(hub) -> None:
    await lampe(hub, "turn_on")
    await hub.scenes.activate("besch")
    hub.scenes._ruhe_stoppen("besch")
    assert "besch" not in hub.scenes._ruhe
    hub.scenes.load([SZENE], [])
    assert "besch" in hub.scenes._ruhe


# ── Die reinen Regeln ─────────────────────────────────────────────────────────

ACTIONS = [{"entity_id": "g", "command": "automation_disable"}]
ALT = [{"entity_id": "g", "command": "automation_enable"}]


def test_der_alte_ablauf_schritt_wird_uebernommen_wenn_der_ablauf_noch_so_steht() -> None:
    jetzt = {"g": {"state": {"ablauf": "aus"}}}
    assert szenenrueckweg.ablauf_rueckweg_behalten([], ALT, jetzt, ACTIONS) == ALT


def test_der_alte_ablauf_schritt_wird_nicht_uebernommen_wenn_jemand_ihn_umgestellt_hat() -> None:
    jetzt = {"g": {"state": {"ablauf": "an"}}}
    assert szenenrueckweg.ablauf_rueckweg_behalten([], ALT, jetzt, ACTIONS) == []


def test_ein_neuer_schritt_fuer_denselben_ablauf_bleibt_wie_er_ist() -> None:
    neu = [{"entity_id": "g", "command": "automation_disable"}]
    jetzt = {"g": {"state": {"ablauf": "aus"}}}
    assert szenenrueckweg.ablauf_rueckweg_behalten(neu, ALT, jetzt, ACTIONS) == neu


def test_ruhe_urteil_gibt_erst_nach_durchgehender_gnadenfrist_frei() -> None:
    assert szenenrueckweg.ruhe_urteil(True, 5.0, 100.0, 60.0) == (False, None)
    assert szenenrueckweg.ruhe_urteil(False, None, 100.0, 60.0) == (False, 100.0)
    assert szenenrueckweg.ruhe_urteil(False, 100.0, 159.0, 60.0) == (False, 100.0)
    assert szenenrueckweg.ruhe_urteil(False, 100.0, 160.0, 60.0) == (True, 100.0)
