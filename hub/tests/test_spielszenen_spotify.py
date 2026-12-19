"""«Spotify Büro» - die vierte Szene, eine Kopie von «Kino Büro» (Punkt 793)."""

from __future__ import annotations

import copy

from homepilot.core import spielszenen
from homepilot.core.entity import EntityKind
from homepilot.core.hub import Hub

from .conftest import make_config
from .test_spielszenen_ausgang import alte_szene, haus_einrichten

KINO = {
    "id": "buero_kino",
    "name": "Kino Büro",
    "icon": "film-outline",
    "room": "Büro",
    "toggles": True,
    "auto_off": 90,
    "transition": 3,
    "actions": [
        {"entity_id": "hue.tisch", "command": "turn_off"},
        {"entity_id": "androidtv.beamer", "command": "turn_on"},
        {"entity_id": "playstation.ps5", "command": "key_sequence", "data": {"keys": "ps kreuz"}},
        {"entity_id": "hue_sync.box", "command": "turn_on", "data": {"input": "input3", "mode": "video"}},
    ],
    "exit_mode": "off",
    "exit_actions": [
        {"command": "wait", "data": {"seconds": 5}},
        {"entity_id": "hue.tisch", "command": "turn_on"},
    ],
}


# ── Die reine Funktion ─────────────────────────────────────────────────────


def test_die_kopie_traegt_name_symbol_zimmer_und_den_modus_musik() -> None:
    szene = spielszenen.spotify_szene(KINO, "Büro")
    assert szene is not None
    assert (szene["id"], szene["name"], szene["icon"], szene["room"]) == (
        "buero_spotify", "Spotify Büro", "mdi:spotify", "Büro",
    )
    box = szene["actions"][-1]
    # Der Eingang bleibt, nur der Modus wechselt.
    assert box == {"entity_id": "hue_sync.box", "command": "turn_on", "data": {"input": "input3", "mode": "music"}}
    # Alle übrigen Felder wie das Kino.
    for feld in ("toggles", "auto_off", "transition"):
        assert szene[feld] == KINO[feld]


def test_die_tastenfolge_des_kinos_wird_nicht_uebernommen_die_konsole_schaltet_nur_ein() -> None:
    szene = spielszenen.spotify_szene(KINO, "Büro")
    assert szene is not None
    assert szene["actions"] == [
        {"entity_id": "hue.tisch", "command": "turn_off"},
        {"entity_id": "androidtv.beamer", "command": "turn_on"},
        {"entity_id": "playstation.ps5", "command": "turn_on"},
        {"entity_id": "hue_sync.box", "command": "turn_on", "data": {"input": "input3", "mode": "music"}},
    ]
    assert "key_sequence" not in str(szene)


def test_hatte_das_kino_die_konsole_schon_eingeschaltet_gibt_es_keinen_zweiten_schritt() -> None:
    kino = copy.deepcopy(KINO)
    kino["actions"].insert(2, {"entity_id": "playstation.ps5", "command": "turn_on"})
    szene = spielszenen.spotify_szene(kino, "Büro")
    assert szene is not None
    assert [a["command"] for a in szene["actions"] if a["entity_id"] == "playstation.ps5"] == ["turn_on"]


def test_der_ausgang_wird_uebernommen_und_ist_eine_eigene_kopie() -> None:
    szene = spielszenen.spotify_szene(KINO, "Büro")
    assert szene is not None
    assert szene["exit_mode"] == "off"
    assert szene["exit_actions"] == KINO["exit_actions"]
    assert szene["exit_actions"] is not KINO["exit_actions"]


def test_die_kopie_ist_tief_eine_aenderung_daran_beruehrt_das_kino_nicht() -> None:
    vorher = copy.deepcopy(KINO)
    szene = spielszenen.spotify_szene(KINO, "Büro")
    assert szene is not None
    assert vorher == KINO, "die Funktion darf das Kino nicht verändern"
    szene["actions"][0]["command"] = "turn_on"
    szene["exit_actions"][1]["command"] = "turn_off"
    szene["actions"][-1]["data"]["input"] = "input9"
    assert vorher == KINO


def test_ein_kino_ohne_daten_an_der_box_bekommt_nur_den_modus() -> None:
    kino = copy.deepcopy(KINO)
    del kino["actions"][-1]["data"]
    szene = spielszenen.spotify_szene(kino, "Büro")
    assert szene is not None
    assert szene["actions"][-1]["data"] == {"mode": "music"}


def test_ein_kino_das_nur_ausloest_bleibt_ohne_ausgang_wie_es_ist() -> None:
    kino = copy.deepcopy(KINO)
    kino["toggles"] = False
    del kino["exit_mode"], kino["exit_actions"]
    szene = spielszenen.spotify_szene(kino, "Büro")
    assert szene is not None
    assert szene["toggles"] is False and "exit_mode" not in szene


def test_ohne_aktionen_oder_ohne_konsole_gibt_es_nichts_zu_kopieren() -> None:
    leer = {**KINO, "actions": []}
    assert spielszenen.spotify_szene(leer, "Büro") is None
    ohne_ps = copy.deepcopy(KINO)
    ohne_ps["actions"] = [a for a in ohne_ps["actions"] if not a["entity_id"].startswith("playstation.")]
    assert spielszenen.spotify_szene(ohne_ps, "Büro") is None


# ── Der Dienst ─────────────────────────────────────────────────────────────

PS = [("playstation.ps5", EntityKind.MEDIA_PLAYER)]


async def frisches_haus(hub) -> None:
    await haus_einrichten(hub, extra=PS)
    await spielszenen.einrichten(hub)


def szene_in_ablage(hub, kennung: str) -> dict:
    return next(s for s in hub.data.get("scenes") if s["id"] == kennung)


async def test_nach_dem_einrichten_entsteht_spotify_als_kopie_des_kinos_und_wird_vermerkt(hub) -> None:
    await frisches_haus(hub)
    kino_vorher = copy.deepcopy(szene_in_ablage(hub, "buero_kino"))
    dazu = await spielszenen.spotify_einrichten(hub)
    assert [s["id"] for s in dazu] == ["buero_spotify"]
    spotify = szene_in_ablage(hub, "buero_spotify")
    assert spotify["name"] == "Spotify Büro" and spotify["icon"] == "mdi:spotify"
    kino = szene_in_ablage(hub, "buero_kino")
    assert kino == kino_vorher, "die Szene des Nutzers bleibt, wie sie war"
    assert spotify["exit_mode"] == "off" and spotify["exit_actions"] == kino["exit_actions"]
    assert spotify["actions"][-1]["data"]["mode"] == "music"
    assert {"id": spielszenen.MERKER_SPOTIFY} in hub.data.get("einmalig")


async def test_die_neue_szene_ist_idempotent_und_der_marker_steht_nicht_doppelt(hub) -> None:
    await frisches_haus(hub)
    await spielszenen.spotify_einrichten(hub)
    szenen = copy.deepcopy(hub.data.get("scenes"))
    marker = copy.deepcopy(hub.data.get("einmalig"))
    assert await spielszenen.spotify_einrichten(hub) == []
    assert hub.data.get("scenes") == szenen and hub.data.get("einmalig") == marker


async def test_wer_spotify_buero_loescht_bekommt_sie_nicht_wieder(hub) -> None:
    await frisches_haus(hub)
    await spielszenen.spotify_einrichten(hub)
    hub.data.set("scenes", [s for s in hub.data.get("scenes") if s["id"] != "buero_spotify"])
    assert await spielszenen.spotify_einrichten(hub) == []
    assert not [s for s in hub.data.get("scenes") if s["id"] == "buero_spotify"]


async def test_ohne_kino_wird_nichts_angelegt_und_nichts_vermerkt(hub) -> None:
    """Beamer oder Sync Box fehlen: Es gibt kein Kino - der nächste Start versucht es wieder."""
    await haus_einrichten(hub, mit_box=False, extra=PS)
    await spielszenen.einrichten(hub)
    assert await spielszenen.spotify_einrichten(hub) == []
    assert not any(s["id"] == "buero_spotify" for s in hub.data.get("scenes"))
    assert not any(e.get("id") == spielszenen.MERKER_SPOTIFY for e in hub.data.get("einmalig"))


async def test_gibt_es_spotify_buero_schon_wird_nichts_angelegt_aber_vermerkt(hub) -> None:
    await frisches_haus(hub)
    von_hand = {**alte_szene("meine_musik", "spotify büro"), "icon": "musical-notes"}
    hub.data.set("scenes", [*hub.data.get("scenes"), von_hand])
    assert await spielszenen.spotify_einrichten(hub) == []
    assert [s["id"] for s in hub.data.get("scenes")].count("buero_spotify") == 0
    assert {"id": spielszenen.MERKER_SPOTIFY} in hub.data.get("einmalig")
    assert szene_in_ablage(hub, "meine_musik") == von_hand


async def test_gleiche_kennung_gilt_auch_dann_wenn_der_name_ein_anderer_ist(hub) -> None:
    await frisches_haus(hub)
    hub.data.set("scenes", [*hub.data.get("scenes"), alte_szene("buero_spotify", "Musik im Büro")])
    assert await spielszenen.spotify_einrichten(hub) == []
    assert {"id": spielszenen.MERKER_SPOTIFY} in hub.data.get("einmalig")


async def test_ein_kino_ohne_ausgang_wartet_auf_das_nachruesten(hub) -> None:
    """Die Reihenfolge im Start: erst ``nachruesten`` (791), dann Spotify - sonst
    erbte die Kopie ein Kino ohne zweiten Druck."""
    await haus_einrichten(hub, extra=PS)
    alt = alte_szene("buero_kino", "Kino Büro")
    hub.data.set("scenes", [alt])
    hub.data.set("einmalig", [{"id": spielszenen.MERKER}])
    assert await spielszenen.spotify_einrichten(hub) == []
    assert hub.data.get("scenes") == [alt]
    assert not any(e.get("id") == spielszenen.MERKER_SPOTIFY for e in hub.data.get("einmalig"))
    # Das Kino hat die Konsole nicht - nach dem Nachrüsten auch noch nicht:
    # keine PlayStation darin, also keine Spotify-Szene (und kein Marker).
    await spielszenen.nachruesten(hub)
    assert await spielszenen.spotify_einrichten(hub) == []
    assert not any(e.get("id") == spielszenen.MERKER_SPOTIFY for e in hub.data.get("einmalig"))


async def test_nach_dem_nachruesten_kommt_spotify_aus_dem_ausgang_des_kinos(hub) -> None:
    await haus_einrichten(hub, extra=PS)
    kino = {
        **alte_szene("buero_kino", "Kino Büro"),
        "actions": [
            {"entity_id": "androidtv.beamer", "command": "turn_on"},
            {"entity_id": "playstation.ps5", "command": "turn_on"},
            {"entity_id": "hue_sync.box", "command": "turn_on", "data": {"input": "input3", "mode": "video"}},
        ],
    }
    hub.data.set("scenes", [kino])
    hub.data.set("einmalig", [{"id": spielszenen.MERKER}])
    assert await spielszenen.spotify_einrichten(hub) == [], "noch ohne Ausgang"
    await spielszenen.nachruesten(hub)
    dazu = await spielszenen.spotify_einrichten(hub)
    assert [s["id"] for s in dazu] == ["buero_spotify"]
    assert dazu[0]["exit_mode"] == "off"
    assert dazu[0]["exit_actions"] == szene_in_ablage(hub, "buero_kino")["exit_actions"]


async def test_hat_der_nutzer_im_kino_eine_eigene_tastenfolge_und_kennung_gilt_die_kopie_davon(hub) -> None:
    await frisches_haus(hub)
    eigene = copy.deepcopy(szene_in_ablage(hub, "buero_kino"))
    eigene["id"] = "kino_von_hand"
    eigene["actions"] = [
        *[a for a in eigene["actions"] if a["entity_id"] != "playstation.ps5"],
        {"entity_id": "playstation.ps5", "command": "key_sequence", "data": {"keys": "ps r1 kreuz"}},
    ]
    hub.data.set(
        "scenes",
        [eigene if s["id"] == "buero_kino" else s for s in hub.data.get("scenes")],
    )
    dazu = await spielszenen.spotify_einrichten(hub)
    assert len(dazu) == 1
    assert "key_sequence" not in str(dazu[0])
    assert {"entity_id": "playstation.ps5", "command": "turn_on"} in dazu[0]["actions"]


async def test_ein_gast_sieht_die_neue_szene_nur_mit_allen_ihren_geraeten(hub) -> None:
    """Der Gast-Filter der Routen prüft ``entity_ids`` und ``exit_entity_ids``;
    beide müssen alle Geräte der Kopie nennen - sonst sähe er sie mit halbem Inhalt."""
    await frisches_haus(hub)
    await spielszenen.spotify_einrichten(hub)
    hub.reload_scenes()
    spotify = hub.scenes.get("buero_spotify")
    kino = hub.scenes.get("buero_kino")
    assert spotify is not None and kino is not None
    ihre = spotify.as_dict()
    seine = kino.as_dict()
    assert {"androidtv.beamer", "playstation.ps5", "hue_sync.box"} <= set(ihre["entity_ids"])
    assert set(ihre["entity_ids"]) == set(seine["entity_ids"])
    assert ihre["exit_entity_ids"] == seine["exit_entity_ids"] and ihre["exit_entity_ids"]
    assert spotify.exit_mode == "off" and spotify.toggles is True


# ── Der Start ──────────────────────────────────────────────────────────────


async def test_der_start_ruft_spotify_erst_nach_einrichten_und_nachruesten(monkeypatch) -> None:
    gerufen: list[str] = []

    def merken(name: str):
        async def aufruf(hub):
            gerufen.append(name)
            return []

        return aufruf

    for name in ("einrichten", "nachruesten", "spotify_einrichten"):
        monkeypatch.setattr(spielszenen, name, merken(name))
    hub = Hub(make_config())
    await hub.start()
    try:
        assert gerufen == ["einrichten", "nachruesten", "spotify_einrichten"]
    finally:
        await hub.stop()


# ── Nachbesserung nach der Prüfung (Punkt 793) ─────────────────────────────


def test_zwei_tastenfolgen_an_der_konsole_werden_zu_einem_einzigen_einschalten() -> None:
    kino = copy.deepcopy(KINO)
    kino["actions"].insert(3, {"entity_id": "playstation.ps5", "command": "key_sequence", "data": {"keys": "r1"}})
    szene = spielszenen.spotify_szene(kino, "Büro")
    assert szene is not None
    assert [a["command"] for a in szene["actions"] if a["entity_id"] == "playstation.ps5"] == ["turn_on"]


def test_ein_kino_mit_anderem_ausgang_bekommt_in_der_kopie_trotzdem_den_zweiten_druck_der_alles_beendet() -> None:
    """Der Sinn der Szene: Der zweite Druck beendet alles, auch wenn das Kino
    zum Beispiel auf «wie vorher» zurückstellte - und ein Kino ganz ohne
    Ausgangsfelder bekommt einen leeren Anschluss."""
    zurueck = copy.deepcopy(KINO)
    zurueck["exit_mode"] = "restore"
    szene = spielszenen.spotify_szene(zurueck, "Büro")
    assert szene is not None and szene["exit_mode"] == "off"

    ohne = copy.deepcopy(KINO)
    del ohne["exit_mode"], ohne["exit_actions"]
    szene = spielszenen.spotify_szene(ohne, "Büro")
    assert szene is not None
    assert szene["exit_mode"] == "off" and szene["exit_actions"] == []


def test_der_befehl_set_mode_an_der_sync_box_bekommt_ebenfalls_den_modus_musik() -> None:
    kino = copy.deepcopy(KINO)
    kino["actions"][-1] = {"entity_id": "hue_sync.box", "command": "set_mode", "data": {"mode": "video"}}
    szene = spielszenen.spotify_szene(kino, "Büro")
    assert szene is not None
    assert szene["actions"][-1] == {"entity_id": "hue_sync.box", "command": "set_mode", "data": {"mode": "music"}}


async def test_bei_zwei_gleichnamigen_kinos_gilt_das_vom_hub_angelegte(hub) -> None:
    await frisches_haus(hub)
    echt = szene_in_ablage(hub, "buero_kino")
    von_hand = copy.deepcopy(echt)
    von_hand["id"] = "kino_von_hand"
    von_hand["actions"] = [
        *von_hand["actions"],
        {"entity_id": "hue.tisch", "command": "turn_on", "data": {"marke": "von_hand"}},
    ]
    # Die von Hand gebaute steht zuerst in der Ablage.
    hub.data.set("scenes", [von_hand, *[s for s in hub.data.get("scenes") if s["id"] != "buero_kino"], echt])
    dazu = await spielszenen.spotify_einrichten(hub)
    assert len(dazu) == 1
    assert "von_hand" not in str(dazu[0]), "die Kopie stammt von der falschen Szene"


async def test_eine_spotify_szene_aus_der_config_yaml_zaehlt_als_vorhanden(hub) -> None:
    await frisches_haus(hub)
    hub.config.scenes = [alte_szene("aus_der_config", "Spotify Büro")]
    assert await spielszenen.spotify_einrichten(hub) == []
    assert not any(s["id"] == "buero_spotify" for s in hub.data.get("scenes"))
    assert {"id": spielszenen.MERKER_SPOTIFY} in hub.data.get("einmalig")
