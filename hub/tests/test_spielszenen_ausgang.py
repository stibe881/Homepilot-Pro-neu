"""Der Ausgang der drei Büro-Abläufe und das Nachrüsten (Punkt 791)."""

from __future__ import annotations

import copy

from homepilot.core import spielszenen
from homepilot.core.entity import Entity, EntityKind

from .test_spielszenen import HAUS, geraet


def lampe(kennung: str, name: str, zimmer: str | None = "Büro", befehle=None, integration=None) -> dict:
    eintrag = geraet(kennung, "light", zimmer=zimmer, befehle=befehle)
    eintrag["name"] = name
    if integration:
        eintrag["integration"] = integration
    return eintrag


# ── Das «Danach» der drei Abläufe ──────────────────────────────────────────


def test_jeder_ablauf_beendet_sich_mit_alles_ausschalten_und_hat_sein_eigenes_danach() -> None:
    ps, switch, kino = spielszenen.spielszenen("Büro", HAUS, ["hue.leiste"])
    for szene in (ps, switch, kino):
        assert szene["exit_mode"] == "off"
        assert szene["toggles"] is True
    assert ps["exit_actions"] == switch["exit_actions"] == kino["exit_actions"]
    # Eigene Listen: Wer eine Szene ändert, ändert nicht alle drei.
    assert ps["exit_actions"] is not kino["exit_actions"]
    assert ps["exit_actions"][0] is not kino["exit_actions"][0]


def test_das_danach_wartet_dann_schaltet_das_lichtspiel_aus_und_das_deckenlicht_an() -> None:
    ps, _, _ = spielszenen.spielszenen("Büro", HAUS, ["hue.leiste"])
    assert ps["exit_actions"] == [
        # Die Bridge setzt die Lampen nach dem Lichtspiel selbst zurück -
        # erst danach darf «aus» gelten.
        {"command": "wait", "data": {"seconds": spielszenen.WARTE_NACH_LICHTSPIEL}},
        {"entity_id": "hue.leiste", "command": "turn_off"},
        # Genau die Lampen, die die Szene beim Auslösen ausgeschaltet hat.
        {"entity_id": "hue.tisch", "command": "turn_on"},
        {"entity_id": "hue.spot", "command": "turn_on"},
    ]
    ausgeschaltet = [a["entity_id"] for a in ps["actions"] if a["command"] == "turn_off" and a["entity_id"].startswith("hue.")]
    eingeschaltet = [a["entity_id"] for a in ps["exit_actions"] if a["command"] == "turn_on"]
    assert eingeschaltet == ausgeschaltet


def test_die_wartepause_im_danach_dauert_ein_paar_sekunden_nicht_null_und_nicht_minuten() -> None:
    # Die Bridge setzt die Lampen nach dem Ende des Lichtspiels selbst
    # zurück - das braucht ein paar Sekunden. Null hiesse: «aus» kommt
    # davor und wird überschrieben; Minuten hiessen: das Deckenlicht
    # bleibt lange aus.
    ps, _, _ = spielszenen.spielszenen("Büro", HAUS, ["hue.leiste"])
    assert ps["exit_actions"][0]["command"] == "wait"
    assert 3 <= ps["exit_actions"][0]["data"]["seconds"] <= 15


def test_ist_der_entertainment_bereich_unbekannt_fehlen_wartepause_und_aus_schritte() -> None:
    ps, _, _ = spielszenen.spielszenen("Büro", HAUS, None)
    # Ohne Bereich bleiben die farbigen Lampen stehen - und nur die
    # übrigen, die ausgeschaltet wurden, kommen wieder.
    assert ps["exit_actions"] == [{"entity_id": "hue.spot", "command": "turn_on"}]


def test_eine_unbekannte_sync_lampe_wird_nicht_ausgeschaltet() -> None:
    schritte = spielszenen.danach("Büro", HAUS, ["hue.leiste", "hue.gibt.es.nicht"])
    assert {"entity_id": "hue.gibt.es.nicht", "command": "turn_off"} not in schritte
    assert {"entity_id": "hue.leiste", "command": "turn_off"} in schritte


def test_ohne_sync_lampen_gibt_es_keine_wartepause_die_nichts_wartet() -> None:
    schritte = spielszenen.danach("Büro", HAUS, [])
    assert all(s["command"] != "wait" for s in schritte)


# ── Nachrüsten ─────────────────────────────────────────────────────────────


async def haus_einrichten(hub, mit_box: bool = True, extra=()) -> None:
    teile = [("androidtv.beamer", EntityKind.MEDIA_PLAYER), ("hue.tisch", EntityKind.LIGHT), ("hue.spot", EntityKind.LIGHT)]
    if mit_box:
        teile.append(("hue_sync.box", EntityKind.SWITCH))
    for kennung, kind in (*teile, *extra):
        await hub.registry.add(Entity(
            id=kennung, kind=kind, name=kennung, integration=kennung.split(".")[0],
            state={}, commands=["turn_on", "turn_off"],
        ))
        await hub.set_entity_room(kennung, "Büro")


def alte_szene(kennung: str, name: str, **mehr) -> dict:
    return {
        "id": kennung, "name": name, "icon": "alt", "room": "Büro", "toggles": True,
        "actions": [{"entity_id": "hue.tisch", "command": "turn_off"}, {"entity_id": "androidtv.beamer", "command": "turn_on"}],
        **mehr,
    }


async def test_das_nachruesten_ergaenzt_nur_die_fehlenden_felder_und_vermerkt_sich(hub) -> None:
    await haus_einrichten(hub)
    alt = [alte_szene("buero_ps_zocken", "PS zocken"), alte_szene("von_hand", "kino büro")]
    hub.data.set("scenes", copy.deepcopy(alt))
    hub.data.set("einmalig", [{"id": spielszenen.MERKER}])

    ergaenzt = await spielszenen.nachruesten(hub)

    assert sorted(ergaenzt) == ["PS zocken", "kino büro"]
    for neu, vorher in zip(hub.data.get("scenes"), alt, strict=True):
        assert neu["exit_mode"] == "off"
        # Ohne lesbaren Entertainment-Bereich: die Lampen ohne Farbe kommen wieder an.
        assert neu["exit_actions"] == [
            {"entity_id": "hue.tisch", "command": "turn_on"},
            {"entity_id": "hue.spot", "command": "turn_on"},
        ]
        # Name, Symbol und Aktionen bleiben, wie sie waren.
        for feld in ("id", "name", "icon", "room", "actions", "toggles"):
            assert neu[feld] == vorher[feld]
    assert {"id": spielszenen.MERKER_AUSGANG} in hub.data.get("einmalig")


async def test_das_nachruesten_ist_idempotent(hub) -> None:
    await haus_einrichten(hub)
    hub.data.set("scenes", [alte_szene("buero_ps_zocken", "PS zocken")])
    await spielszenen.nachruesten(hub)
    nach_erstem = copy.deepcopy(hub.data.get("scenes"))
    marker = copy.deepcopy(hub.data.get("einmalig"))
    assert await spielszenen.nachruesten(hub) == []
    assert hub.data.get("scenes") == nach_erstem
    assert hub.data.get("einmalig") == marker  # der Marker steht nicht doppelt


async def test_eine_szene_die_exit_mode_schon_traegt_bleibt_unberuehrt(hub) -> None:
    await haus_einrichten(hub)
    eigene = alte_szene(
        "buero_ps_zocken", "PS zocken",
        exit_mode="restore", exit_actions=[{"entity_id": "hue.spot", "command": "turn_off"}],
    )
    hub.data.set("scenes", [copy.deepcopy(eigene)])
    assert await spielszenen.nachruesten(hub) == []
    assert hub.data.get("scenes") == [eigene]


async def test_eine_szene_die_nur_ausloest_bekommt_keinen_ausgang(hub) -> None:
    await haus_einrichten(hub)
    hub.data.set("scenes", [alte_szene("buero_ps_zocken", "PS zocken", toggles=False)])
    assert await spielszenen.nachruesten(hub) == []
    assert "exit_mode" not in hub.data.get("scenes")[0]


async def test_ohne_beamer_oder_sync_box_wird_nichts_vermerkt_und_nichts_geaendert(hub) -> None:
    await haus_einrichten(hub, mit_box=False)
    hub.data.set("scenes", [alte_szene("buero_ps_zocken", "PS zocken")])
    assert await spielszenen.nachruesten(hub) == []
    assert "exit_mode" not in hub.data.get("scenes")[0]
    assert hub.data.get("einmalig") == []
    # Der nächste Start versucht es wieder - jetzt ist die Box da.
    await hub.registry.add(Entity(
        id="hue_sync.box", kind=EntityKind.SWITCH, name="Box", integration="hue_sync",
        state={}, commands=["turn_on", "turn_off"],
    ))
    await hub.set_entity_room("hue_sync.box", "Büro")
    assert await spielszenen.nachruesten(hub) == ["PS zocken"]


async def test_szenen_die_nicht_zu_den_abläufen_gehoeren_bleiben_unberuehrt(hub) -> None:
    await haus_einrichten(hub)
    fremd = [
        alte_szene("abend", "Abend"),
        alte_szene("buero_ps_zocken", "PS zocken", room="Küche", id="anders"),
    ]
    hub.data.set("scenes", copy.deepcopy(fremd))
    assert await spielszenen.nachruesten(hub) == []
    assert hub.data.get("scenes") == fremd


async def test_frisch_eingerichtete_abläufe_haben_den_ausgang_schon_und_nachruesten_aendert_nichts(hub) -> None:
    await haus_einrichten(hub)
    dazu = await spielszenen.einrichten(hub)
    assert all(s["exit_mode"] == "off" for s in dazu)
    vorher = copy.deepcopy(hub.data.get("scenes"))
    assert await spielszenen.nachruesten(hub) == []
    assert hub.data.get("scenes") == vorher
    assert {"id": spielszenen.MERKER_AUSGANG} in hub.data.get("einmalig")


async def test_die_geladene_szene_traegt_den_ausgang(hub) -> None:
    await haus_einrichten(hub)
    await spielszenen.einrichten(hub)
    hub.reload_scenes()
    szene = hub.scenes.get("buero_ps_zocken")
    assert szene is not None and szene.exit_mode == "off" and szene.exit_actions


# ── «Arbeiten» ─────────────────────────────────────────────────────────────

LAMPEN = [
    lampe("hue.schreibtisch", "Schreibtisch"),
    lampe("hue.decke_links", "Decke links"),
    lampe("hue.regal", "Regal"),
    lampe("group.alle", "Büro", integration="group"),
    lampe("hue.flur_decke", "Decke Flur", zimmer="Flur"),
]


def test_arbeiten_zweig_eins_die_lampen_die_sie_selbst_ausschaltet_kommen_danach_wieder_an() -> None:
    szene = {"name": "Arbeiten", "actions": [
        {"entity_id": "hue.regal", "command": "turn_off"},
        {"entity_id": "hue.schreibtisch", "command": "turn_on"},
        {"entity_id": "hue.regal", "command": "turn_off"},
        {"entity_id": "group.alle", "command": "turn_off"},
    ]}
    assert spielszenen.arbeiten_danach(szene, LAMPEN, "Büro") == [
        {"entity_id": "hue.regal", "command": "turn_on"},
    ]


def test_arbeiten_zweig_zwei_ohne_eigenes_aus_die_deckenleuchten_des_zimmers() -> None:
    szene = {"name": "Arbeiten", "actions": [{"entity_id": "hue.schreibtisch", "command": "turn_on"}]}
    assert spielszenen.arbeiten_danach(szene, LAMPEN, "Büro") == [
        {"entity_id": "hue.decke_links", "command": "turn_on"},
    ]


def test_arbeiten_zweig_drei_findet_sich_nichts_bleibt_das_danach_leer() -> None:
    szene = {"name": "Arbeiten", "actions": [{"entity_id": "hue.schreibtisch", "command": "turn_on"}]}
    assert spielszenen.arbeiten_danach(szene, [LAMPEN[0], LAMPEN[2]], "Büro") == []


async def test_das_nachruesten_findet_arbeiten_ohne_gross_klein_und_ohne_zimmer(hub) -> None:
    await haus_einrichten(hub, extra=[("hue.decke_links", EntityKind.LIGHT)])
    hub.registry.get("hue.decke_links").display_name = "Decke links"
    arbeiten = {"id": "a", "name": "  ARBEITEN ", "room": None, "toggles": True,
                "actions": [{"entity_id": "hue.tisch", "command": "turn_on"}]}
    hub.data.set("scenes", [arbeiten])
    assert await spielszenen.nachruesten(hub) == ["  ARBEITEN "]
    neu = hub.data.get("scenes")[0]
    assert neu["exit_mode"] == "off"
    assert neu["exit_actions"] == [{"entity_id": "hue.decke_links", "command": "turn_on"}]
    assert neu["actions"] == arbeiten["actions"] and neu["name"] == "  ARBEITEN "


async def test_arbeiten_in_einem_anderen_zimmer_bleibt_unberuehrt(hub) -> None:
    await haus_einrichten(hub)
    hub.data.set("scenes", [{"id": "a", "name": "Arbeiten", "room": "Küche", "toggles": True,
                             "actions": [{"entity_id": "hue.tisch", "command": "turn_off"}]}])
    assert await spielszenen.nachruesten(hub) == []
    assert "exit_mode" not in hub.data.get("scenes")[0]


async def test_arbeiten_ohne_lampe_bekommt_off_und_ein_leeres_danach_samt_logzeile(hub, caplog) -> None:
    await haus_einrichten(hub)
    hub.data.set("scenes", [{"id": "a", "name": "Arbeiten", "room": "Büro", "toggles": True,
                             "actions": [{"entity_id": "androidtv.beamer", "command": "turn_on"}]}])
    with caplog.at_level("WARNING"):
        assert await spielszenen.nachruesten(hub) == ["Arbeiten"]
    neu = hub.data.get("scenes")[0]
    assert neu["exit_mode"] == "off" and neu["exit_actions"] == []
    assert "Kein «Danach» gefunden" in caplog.text


async def test_arbeiten_idempotent_und_eine_vom_nutzer_gesetzte_wahl_bleibt(hub) -> None:
    await haus_einrichten(hub)
    hub.data.set("scenes", [{"id": "a", "name": "Arbeiten", "room": "Büro", "toggles": True,
                             "actions": [{"entity_id": "hue.tisch", "command": "turn_off"}]}])
    await spielszenen.nachruesten(hub)
    erst = copy.deepcopy(hub.data.get("scenes"))
    assert erst[0]["exit_actions"] == [{"entity_id": "hue.tisch", "command": "turn_on"}]
    assert await spielszenen.nachruesten(hub) == []
    assert hub.data.get("scenes") == erst

