"""Die drei Abläufe fürs Büro (Punkt 769): PS zocken, Switch zocken, Kino Büro."""

from __future__ import annotations

from homepilot.core import spielszenen
from homepilot.core.entity import Entity, EntityKind
from homepilot.integrations.hue import bereich_lampen


def geraet(kennung: str, kind: str, zimmer: str | None = "Büro", befehle=None, zustand=None) -> dict:
    return {
        "id": kennung,
        "kind": kind,
        "integration": kennung.split(".")[0],
        "room": zimmer,
        "rooms": [zimmer] if zimmer else [],
        "commands": befehle or ["turn_on", "turn_off"],
        "state": zustand or {},
    }


BOX = geraet(
    "hue_sync.box", "switch",
    zustand={"area": "Büro", "inputs": [
        {"key": "input1", "name": "HDMI 1"},
        {"key": "input3", "name": "Playstation"},
        {"key": "input2", "name": "Nintendo-Switch"},
    ]},
)
HAUS = [
    geraet("androidtv.beamer", "media_player"),
    geraet("androidtv.beamer_timer", "timer", befehle=["sleep_timer"]),
    BOX,
    geraet("playstation.ps5", "media_player", zimmer=None),
    geraet("google_cast.buero", "media_player", befehle=["pause", "turn_off"]),
    geraet("google_cast.kueche", "media_player", zimmer="Küche"),
    geraet("hue.leiste", "light", befehle=["turn_on", "turn_off", "set_color"]),
    geraet("hue.tisch", "light", befehle=["turn_on", "turn_off", "set_color"]),
    geraet("hue.spot", "light"),
    geraet("group.büro", "light"),
    geraet("hue.flur", "light", zimmer="Flur"),
]


def test_ps_zocken_schaltet_in_der_reihenfolge_von_hand():
    ps, switch, kino = spielszenen.spielszenen("Büro", HAUS, ["hue.leiste"])
    assert (ps["name"], ps["icon"], ps["room"]) == ("PS zocken", "logo-playstation", "Büro")
    assert ps["actions"] == [
        # Alles Licht, das nicht im Lichtspiel mitläuft - ohne die Gruppe
        # und ohne den Flur.
        {"entity_id": "hue.tisch", "command": "turn_off"},
        {"entity_id": "hue.spot", "command": "turn_off"},
        {"entity_id": "google_cast.buero", "command": "turn_off"},
        {"entity_id": "androidtv.beamer", "command": "turn_on"},
        {"entity_id": "playstation.ps5", "command": "turn_on"},
        # Der Eingang am Namen gefunden, nicht am Platz.
        {"entity_id": "hue_sync.box", "command": "turn_on", "data": {"input": "input3", "mode": "game"}},
    ]
    assert (kino["name"], kino["icon"]) == ("Kino Büro", "film-outline")
    assert kino["actions"][-1]["data"] == {"input": "input3", "mode": "video"}
    assert kino["actions"][:-1] == ps["actions"][:-1]
    assert len({ps["id"], switch["id"], kino["id"]}) == 3


def test_switch_zocken_laesst_die_playstation_in_ruhe():
    """Die Switch kann der Hub nicht einschalten - er stellt alles um sie herum."""
    _, switch, _ = spielszenen.spielszenen("Büro", HAUS, ["hue.leiste"])
    assert (switch["name"], switch["icon"]) == ("Switch zocken", "mdi:nintendo-switch")
    assert "playstation.ps5" not in [a["entity_id"] for a in switch["actions"]]
    assert switch["actions"][-1]["data"] == {"input": "input2", "mode": "game"}


def test_ohne_bekannten_bereich_bleiben_die_farbigen_lampen_stehen():
    """Antwortet die Bridge nicht, gehen nur die Lampen ohne Farbe aus -
    lieber eine zu viel an als das Lichtspiel im Dunkeln."""
    assert spielszenen.uebrige_lichter("Büro", HAUS, None) == ["hue.spot"]


def test_ohne_beamer_oder_box_gibt_es_keine_szenen():
    assert spielszenen.spielszenen("Büro", [g for g in HAUS if g is not BOX], []) == []
    assert spielszenen.spielszenen("Küche", HAUS, []) == []


def test_der_eingang_faellt_ohne_passenden_namen_auf_den_ueblichen_platz():
    assert spielszenen.eingang({"state": {"inputs": [{"key": "input4", "name": "Apple TV"}]}}, ("switch",), "input2") == "input2"


def test_was_es_schon_gibt_kommt_nicht_doppelt():
    neu = spielszenen.spielszenen("Büro", HAUS, [])
    da = [{"id": "app_1", "name": "kino büro", "room": "Büro"}]
    assert [s["name"] for s in spielszenen.fehlende(neu, da)] == ["PS zocken", "Switch zocken"]


def test_die_lampen_eines_entertainment_bereichs():
    bereiche = {"data": [
        {"metadata": {"name": "Wohnzimmer"}, "light_services": [{"rid": "w1", "rtype": "light"}]},
        {"metadata": {"name": "Büro"}, "light_services": [{"rid": "a", "rtype": "light"}, {"rid": "b", "rtype": "light"}]},
    ]}
    assert bereich_lampen(bereiche, "büro ") == ["a", "b"]
    assert bereich_lampen(bereiche, "Keller") is None
    # Ohne die (veraltete) Liste: über die Plätze des Bereichs.
    ohne = {"data": [{
        "metadata": {"name": "Büro"},
        "locations": {"service_locations": [{"service": {"rid": "e1", "rtype": "entertainment"}}]},
    }]}
    dienste = {"data": [{"id": "e1", "owner": {"rid": "d1", "rtype": "device"}}]}
    geraete = {"data": [{"id": "d1", "services": [{"rid": "l1", "rtype": "light"}, {"rid": "z", "rtype": "zigbee_connectivity"}]}]}
    assert bereich_lampen(ohne, "Büro") == []
    assert bereich_lampen(ohne, "Büro", dienste, geraete) == ["l1"]


async def test_der_hub_legt_die_ablaeufe_einmal_an_und_nie_wieder(hub):
    """Wer «Switch zocken» löscht, findet sie nach dem nächsten Start nicht wieder vor."""
    assert await spielszenen.einrichten(hub) == []  # kein Beamer: nichts, und nichts vermerkt
    assert hub.data.get("einmalig") == []

    for kennung, kind in (("androidtv.beamer", EntityKind.MEDIA_PLAYER), ("hue_sync.box", EntityKind.SWITCH), ("hue.spot", EntityKind.LIGHT)):
        await hub.registry.add(Entity(
            id=kennung, kind=kind, name=kennung, integration=kennung.split(".")[0],
            state={}, commands=["turn_on", "turn_off"],
        ))
        await hub.set_entity_room(kennung, "Büro")
    dazu = await spielszenen.einrichten(hub)
    assert [s["name"] for s in dazu] == ["PS zocken", "Switch zocken", "Kino Büro"]
    hub.reload_scenes()
    szene = hub.scenes.get("buero_switch_zocken")
    assert szene is not None and szene.room == "Büro" and szene.editable

    hub.data.set("scenes", [s for s in hub.data.get("scenes") if s["id"] != "buero_switch_zocken"])
    assert await spielszenen.einrichten(hub) == []
    assert len(hub.data.get("scenes")) == 2
