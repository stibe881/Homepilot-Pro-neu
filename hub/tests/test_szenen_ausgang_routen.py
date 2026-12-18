"""Szenen mit Ausgang über die API (Punkt 791): anlegen, ändern, beenden, Gäste."""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from homepilot.api import create_app
from homepilot.core import szenenausgang
from homepilot.core.config import ApiConfig, HubConfig
from homepilot.core.hub import Hub

USERS = [
    {"name": "Stefan", "role": "besitzer", "token": "t-owner"},
    {"name": "Gast", "role": "gast", "token": "t-guest"},
]

DECKE = "demo.light_bedroom"
LAMPE = "demo.light_livingroom"
# Gäste sehen nur Lampen und Schalter (tests/test_api_roles.py) - ein Fernseher bleibt ihnen verborgen.
VERBORGEN = "demo.tv_livingroom"

SZENE = {
    "name": "Zocken",
    "icon": "logo-playstation",
    "actions": [
        {"entity_id": DECKE, "command": "turn_off"},
        {"entity_id": LAMPE, "command": "turn_on"},
    ],
    "exit_mode": "off",
    "exit_actions": [{"entity_id": DECKE, "command": "turn_on"}],
}


def auth(token: str = "t-owner") -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class Uhr:
    def __init__(self) -> None:
        self.jetzt = time.time()

    def __call__(self) -> float:
        return self.jetzt


@pytest.fixture
def stand():
    hub = Hub(HubConfig(api=ApiConfig(), integrations=[{"integration": "demo"}], users=USERS))
    with TestClient(create_app(hub)) as client:
        hub.scenes._jetzt = Uhr()
        yield client, hub


def anlegen(client, **aenderung) -> str:
    antwort = client.post("/api/scenes", json={**SZENE, **aenderung}, headers=auth())
    assert antwort.status_code == 200, antwort.text
    return str(antwort.json()["scene"]["id"])


def szene(client, kennung: str, token: str = "t-owner") -> dict:
    liste = client.get("/api/scenes", headers=auth(token)).json()
    return next(s for s in liste if s["id"] == kennung)


def test_ausgang_und_danach_werden_gespeichert_und_geliefert(stand) -> None:
    client, _ = stand
    kennung = anlegen(client)
    s = szene(client, kennung)
    assert s["exit_mode"] == "off"
    assert s["exit_actions"] == SZENE["exit_actions"]
    # Die Zimmer-Zuordnung der App liest entity_ids: das «Danach» gehört nicht dazu.
    assert s["entity_ids"] == [DECKE, LAMPE]
    assert s["exit_entity_ids"] == [DECKE]


def test_ohne_die_felder_gilt_restore_und_leer(stand) -> None:
    client, _ = stand
    antwort = client.post(
        "/api/scenes",
        json={"name": "Alt", "actions": SZENE["actions"]},
        headers=auth(),
    )
    s = szene(client, antwort.json()["scene"]["id"])
    assert s["exit_mode"] == "restore" and s["exit_actions"] == []


def test_ein_unbekannter_ausgang_ist_ein_422_kein_401_403_429(stand) -> None:
    client, _ = stand
    antwort = client.post("/api/scenes", json={**SZENE, "exit_mode": "kaputt"}, headers=auth())
    assert antwort.status_code == 422


def test_zu_viele_danach_schritte_sind_ein_422(stand) -> None:
    client, _ = stand
    viele = [{"entity_id": DECKE, "command": "turn_on"}] * (szenenausgang.MAX_EXIT_ACTIONS + 1)
    assert client.post("/api/scenes", json={**SZENE, "exit_actions": viele}, headers=auth()).status_code == 422
    genau = viele[:-1]
    assert client.post("/api/scenes", json={**SZENE, "exit_actions": genau}, headers=auth()).status_code == 200


@pytest.mark.parametrize(
    "schritt", [{"command": "turn_on"}, {"entity_id": DECKE}, {"entity_id": DECKE, "command": ""}]
)
def test_ein_danach_schritt_ohne_geraet_oder_kommando_ist_ein_400(stand, schritt) -> None:
    client, _ = stand
    antwort = client.post("/api/scenes", json={**SZENE, "exit_actions": [schritt]}, headers=auth())
    assert antwort.status_code == 400
    assert "Danach" in antwort.json()["detail"]


def test_ein_warte_schritt_im_danach_ist_erlaubt(stand) -> None:
    client, _ = stand
    kennung = anlegen(client, exit_actions=[{"command": "wait", "data": {"seconds": 3}}, *SZENE["exit_actions"]])
    assert szene(client, kennung)["exit_actions"][0]["command"] == "wait"
    # Der Warte-Schritt taucht nicht als Gerät auf.
    assert szene(client, kennung)["exit_entity_ids"] == [DECKE]


def test_loest_nur_aus_verwirft_ausgang_und_danach(stand) -> None:
    client, _ = stand
    kennung = anlegen(client, toggles=False)
    s = szene(client, kennung)
    assert s["exit_mode"] == "restore" and s["exit_actions"] == []


def test_aendern_nach_loest_nur_aus_verwirft_die_alten_felder(stand) -> None:
    client, _ = stand
    kennung = anlegen(client)
    client.put(f"/api/scenes/{kennung}", json={**SZENE, "toggles": False}, headers=auth())
    s = szene(client, kennung)
    assert s["exit_mode"] == "restore" and s["exit_actions"] == []


def test_ein_aelterer_client_ohne_die_felder_laesst_den_ausgang_stehen(stand) -> None:
    """Wer in einer alten App den Namen ändert, verliert den Ausgang nicht."""
    client, _ = stand
    kennung = anlegen(client)
    alt = {k: v for k, v in SZENE.items() if not k.startswith("exit_")}
    assert client.put(f"/api/scenes/{kennung}", json={**alt, "name": "Neu"}, headers=auth()).status_code == 200
    s = szene(client, kennung)
    assert s["name"] == "Neu"
    assert s["exit_mode"] == "off" and s["exit_actions"] == SZENE["exit_actions"]


def test_ausdruecklich_restore_und_leer_setzt_zurueck(stand) -> None:
    client, _ = stand
    kennung = anlegen(client)
    client.put(f"/api/scenes/{kennung}", json={**SZENE, "exit_mode": "restore", "exit_actions": []}, headers=auth())
    s = szene(client, kennung)
    assert s["exit_mode"] == "restore" and s["exit_actions"] == []


def test_fassungen_tragen_die_felder_mit_und_wiederherstellen_holt_sie_zurueck(stand) -> None:
    client, _ = stand
    kennung = anlegen(client)
    client.put(
        f"/api/scenes/{kennung}",
        json={**SZENE, "exit_mode": "restore", "exit_actions": [], "name": "Zweite"},
        headers=auth(),
    )
    versionen = client.get(f"/api/edit-history/scene/{kennung}", headers=auth()).json()["versions"]
    assert versionen
    antwort = client.post(
        f"/api/edit-history/scene/{kennung}/restore", json={"at": versionen[0]["at"]}, headers=auth()
    )
    assert antwort.status_code == 200
    s = szene(client, kennung)
    assert s["name"] == "Zocken"
    assert s["exit_mode"] == "off" and s["exit_actions"] == SZENE["exit_actions"]


def test_papierkorb_holt_die_felder_zurueck(stand) -> None:
    client, _ = stand
    kennung = anlegen(client)
    client.delete(f"/api/scenes/{kennung}", headers=auth())
    assert client.post(f"/api/trash/scene/{kennung}/restore", headers=auth()).status_code == 200
    assert szene(client, kennung)["exit_mode"] == "off"


def test_toggle_ueber_die_route_aktiv_dann_beendet(stand) -> None:
    client, hub = stand
    kennung = anlegen(client)
    assert szene(client, kennung)["active"] is False

    erste = client.post(f"/api/scenes/{kennung}/toggle", headers=auth()).json()
    assert erste["failed"] == [] and "reverted" not in erste
    s = szene(client, kennung)
    assert s["active"] is True and s["revertable"] is True
    assert hub.registry.get(DECKE).state["state"] == "off"

    hub.scenes._jetzt.jetzt += szenenausgang.RUHE_NACH_DRUCK + 1
    zweite = client.post(f"/api/scenes/{kennung}/toggle", headers=auth())
    assert zweite.status_code == 200
    assert zweite.json()["ended"] is True and zweite.json()["reverted"] is True
    s = szene(client, kennung)
    assert s["active"] is False and s["revertable"] is False
    assert hub.registry.get(LAMPE).state["state"] == "off"
    assert hub.registry.get(DECKE).state["state"] == "on"


def test_die_liste_nennt_wann_ein_nachsehen_sich_lohnt_nur_bei_laufender_szene(stand) -> None:
    client, hub = stand
    kennung = anlegen(client)
    assert szene(client, kennung)["recheck_in"] is None
    client.post(f"/api/scenes/{kennung}/toggle", headers=auth())
    for entity in (LAMPE,):
        hub.registry.get(entity)  # läuft: keine Frist
    assert szene(client, kennung)["recheck_in"] is None
    client.post(f"/api/entities/{LAMPE}/command", json={"command": "turn_off"}, headers=auth())
    assert 0 < szene(client, kennung)["recheck_in"] <= szenenausgang.ANLAUF


def test_ein_doppeltipp_ueber_die_route_ist_kein_fehler(stand) -> None:
    client, _ = stand
    kennung = anlegen(client)
    client.post(f"/api/scenes/{kennung}/toggle", headers=auth())
    zweiter = client.post(f"/api/scenes/{kennung}/toggle", headers=auth())
    assert zweiter.status_code == 200
    assert zweiter.json()["busy"] is True
    assert szene(client, kennung)["active"] is True


def test_revert_ueber_die_route_beendet_eine_alles_ausschalten_szene(stand) -> None:
    client, hub = stand
    kennung = anlegen(client)
    client.post(f"/api/scenes/{kennung}/activate", headers=auth())
    hub.scenes._jetzt.jetzt += szenenausgang.RUHE_NACH_DRUCK + 1
    antwort = client.post(f"/api/scenes/{kennung}/revert", headers=auth())
    assert antwort.status_code == 200 and antwort.json()["ended"] is True


def test_restore_szenen_melden_revertable_wie_bisher(stand) -> None:
    client, _ = stand
    kennung = anlegen(client, exit_mode="restore", exit_actions=[])
    assert szene(client, kennung)["revertable"] is False
    client.post(f"/api/scenes/{kennung}/toggle", headers=auth())
    s = szene(client, kennung)
    assert s["revertable"] is True


# ── Gäste ──────────────────────────────────────────────────────────────────


def test_ein_gast_sieht_die_szene_nur_wenn_er_auch_die_geraete_des_danach_sehen_darf(stand) -> None:
    client, _ = stand
    sichtbar = anlegen(client)
    verborgen = anlegen(
        client,
        name="Heimlich",
        exit_actions=[{"entity_id": VERBORGEN, "command": "turn_on"}],
    )
    ids = [s["id"] for s in client.get("/api/scenes", headers=auth("t-guest")).json()]
    assert sichtbar in ids
    assert verborgen not in ids


def test_ein_gast_darf_eine_szene_nicht_ausloesen_beenden_oder_zuruecknehmen_wenn_das_danach_ein_verborgenes_geraet_schaltet(stand) -> None:
    client, _ = stand
    verborgen = anlegen(client, exit_actions=[{"entity_id": VERBORGEN, "command": "turn_on"}])
    for weg in ("activate", "toggle", "revert"):
        antwort = client.post(f"/api/scenes/{verborgen}/{weg}", headers=auth("t-guest"))
        assert antwort.status_code == 403, weg
    # Und es ist nichts geschehen.
    assert szene(client, verborgen)["active"] is False


def test_ein_danach_mit_einem_geraet_das_es_nicht_gibt_bleibt_dem_gast_verschlossen_ohne_absturz(stand) -> None:
    client, _ = stand
    # Ein Gerät, das inzwischen abgebaut wurde: Die Registry kennt es nicht
    # mehr - weder die Liste noch die Sperre dürfen daran stolpern.
    unbekannt = anlegen(client, exit_actions=[{"entity_id": "demo.gibt_es_nicht", "command": "turn_on"}])
    ids = [s["id"] for s in client.get("/api/scenes", headers=auth("t-guest")).json()]
    assert unbekannt not in ids
    for weg in ("activate", "toggle", "revert"):
        antwort = client.post(f"/api/scenes/{unbekannt}/{weg}", headers=auth("t-guest"))
        assert antwort.status_code == 403, weg


def test_ein_gast_darf_eine_szene_mit_sichtbarem_danach_ausloesen_und_beenden(stand) -> None:
    client, hub = stand
    kennung = anlegen(client)
    assert client.post(f"/api/scenes/{kennung}/toggle", headers=auth("t-guest")).status_code == 200
    hub.scenes._jetzt.jetzt += szenenausgang.RUHE_NACH_DRUCK + 1
    antwort = client.post(f"/api/scenes/{kennung}/toggle", headers=auth("t-guest"))
    assert antwort.status_code == 200 and antwort.json()["ended"] is True


def test_ein_warte_schritt_im_danach_haelt_keinen_gast_auf(stand) -> None:
    client, _ = stand
    kennung = anlegen(client, exit_actions=[{"command": "wait", "data": {"seconds": 0}}, *SZENE["exit_actions"]])
    assert client.post(f"/api/scenes/{kennung}/toggle", headers=auth("t-guest")).status_code == 200


def test_ein_geraetetausch_schreibt_auch_das_danach_um(stand) -> None:
    client, _ = stand
    kennung = anlegen(client)
    antwort = client.post(f"/api/entities/{DECKE}/replace/{LAMPE}", headers=auth())
    assert antwort.status_code == 200
    s = szene(client, kennung)
    assert s["exit_actions"][0]["entity_id"] == LAMPE
