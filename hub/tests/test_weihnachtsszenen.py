"""«Weihnachten» und «Bescherung» (Punkt 798) und der Szenenschritt «Ablauf ein/aus»."""

from __future__ import annotations

import pytest

from homepilot.core import weihnachtsszenen
from homepilot.core.automation import ablauf_finden
from homepilot.core.config import ApiConfig, HubConfig
from homepilot.core.entity import Entity, EntityKind
from homepilot.core.errors import HomePilotError
from homepilot.core.hub import Hub


def geraet(kennung: str, kind: str = "light", name: str | None = None, befehle=None) -> dict:
    return {
        "id": kennung,
        "kind": kind,
        "integration": kennung.split(".")[0],
        "name": name or kennung,
        "commands": befehle or ["turn_on", "turn_off"],
        "state": {},
    }


BAUM = geraet("twinkly.192_168_1_9", name="Weihnachtsbaum")
SPOTIFY = geraet("spotify.konto", "media_player", befehle=["play_playlist", "set_volume", "repeat"])
HAUS = [
    BAUM,
    SPOTIFY,
    geraet("hue.flur"),
    geraet("hue.decke"),
    {**geraet("hue.diele", name="Diele"), "room": "Eingang"},
    geraet("group.gang", name="Gang"),
    geraet("group.alle"),
    geraet("homematic.lueftung", "switch"),
]
ABLAEUFE = [
    {"id": "a1", "alias": "Licht Eingang"},
    {"id": "a2", "alias": "licht gang"},
    {"id": "a3", "alias": "Bewegung Keller"},
]


# ── Suchen ─────────────────────────────────────────────────────────────────


def test_der_baum_wird_am_namen_gefunden_und_zwei_treffer_sind_keiner() -> None:
    assert weihnachtsszenen.baum_finden(HAUS) == "twinkly.192_168_1_9"
    zweiter = geraet("hue.baum", name="weihnachtsbaum")
    assert weihnachtsszenen.baum_finden([*HAUS, zweiter]) is None
    assert weihnachtsszenen.baum_finden([g for g in HAUS if g is not BAUM]) is None


def test_ein_baum_der_sich_nicht_einschalten_laesst_zaehlt_nicht() -> None:
    stumm = geraet("twinkly.x", name="Weihnachtsbaum", befehle=["turn_off"])
    assert weihnachtsszenen.baum_finden([stumm]) is None


def test_ablaeufe_werden_am_namen_ohne_rucksicht_auf_gross_und_klein_gefunden() -> None:
    assert weihnachtsszenen.ablauf_finden(ABLAEUFE, "Licht Gang") == "a2"
    assert weihnachtsszenen.ablauf_finden(ABLAEUFE, "Licht Keller") is None
    doppelt = [*ABLAEUFE, {"id": "a9", "alias": "LICHT EINGANG"}]
    assert weihnachtsszenen.ablauf_finden(doppelt, "Licht Eingang") is None


# ── Die beiden Szenen ──────────────────────────────────────────────────────


def test_weihnachten_schaltet_den_baum_ein_den_eingang_aus_und_startet_die_musik() -> None:
    szenen, fehlt = weihnachtsszenen.weihnachtsszenen(HAUS, ABLAEUFE)
    weihnachten = next(s for s in szenen if s["id"] == "weihnachten")
    assert fehlt == []
    assert weihnachten["actions"] == [
        {"entity_id": "twinkly.192_168_1_9", "command": "turn_on"},
        {"entity_id": "a1", "command": "automation_disable"},
        # Der Ablauf zuerst, dann das Licht - sonst schaltete er es wieder ein.
        {"entity_id": "hue.diele", "command": "turn_off"},
        {
            "entity_id": "spotify.konto",
            "command": "play_playlist",
            "data": {
                "uri": "spotify:playlist:3kP8EhF3mMqOcUX2jlAzM3",
                "device": "Wohnung",
                "shuffle": True,
                "repeat": "all",
                "volume": 20,
            },
        },
    ]


def test_bescherung_macht_erst_alle_lampen_aus_dann_den_baum_an_und_laesst_beide_abl_ruhen() -> None:
    szenen, _ = weihnachtsszenen.weihnachtsszenen(HAUS, ABLAEUFE)
    bescherung = next(s for s in szenen if s["id"] == "bescherung")
    assert bescherung["actions"] == [
        {"entity_id": "hue.flur", "command": "turn_off"},
        {"entity_id": "hue.decke", "command": "turn_off"},
        {"entity_id": "hue.diele", "command": "turn_off"},
        # «Eingang» und «Gang» sind Gruppen: Auch sie gehen aus.
        {"entity_id": "group.gang", "command": "turn_off"},
        {"entity_id": "group.alle", "command": "turn_off"},
        {"entity_id": "twinkly.192_168_1_9", "command": "turn_on"},
        {"entity_id": "a2", "command": "automation_disable"},
        {"entity_id": "a1", "command": "automation_disable"},
    ]


def test_der_baum_geht_in_der_bescherung_nie_mit_aus_obwohl_er_ein_licht_ist() -> None:
    szenen, _ = weihnachtsszenen.weihnachtsszenen(HAUS, ABLAEUFE)
    bescherung = next(s for s in szenen if s["id"] == "bescherung")
    baum_schritte = [a for a in bescherung["actions"] if a.get("entity_id") == BAUM["id"]]
    assert baum_schritte == [{"entity_id": BAUM["id"], "command": "turn_on"}]


def test_beide_szenen_stehen_auf_der_startseite_und_bleiben_aktiv() -> None:
    szenen, _ = weihnachtsszenen.weihnachtsszenen(HAUS, ABLAEUFE)
    assert [s["name"] for s in szenen] == ["Weihnachten", "Bescherung"]
    for szene in szenen:
        assert szene["on_start"] is True
        # Punkt 799: kein «löst nur aus» mehr - der zweite Druck stellt den
        # Stand von vorhin her.
        assert "toggles" not in szene and "exit_mode" not in szene
        assert szene["room"] is None


def test_gelesen_halten_beide_szenen_den_zustand_und_nehmen_ihn_zurueck() -> None:
    from homepilot.core import szenenausgang
    from homepilot.core.scenes import parse_scenes

    szenen, _ = weihnachtsszenen.weihnachtsszenen(HAUS, ABLAEUFE)
    for szene in parse_scenes(szenen):
        assert szene.toggles is True
        assert szene.exit_mode == szenenausgang.EXIT_RESTORE


def test_ohne_baum_gibt_es_keine_szenen() -> None:
    szenen, fehlt = weihnachtsszenen.weihnachtsszenen([g for g in HAUS if g is not BAUM], ABLAEUFE)
    assert szenen == [] and fehlt == ["Weihnachtsbaum"]


def test_fehlt_ein_ablauf_oder_spotify_entsteht_die_szene_ohne_den_schritt_und_nennt_es() -> None:
    szenen, fehlt = weihnachtsszenen.weihnachtsszenen(
        [g for g in HAUS if g is not SPOTIFY], [a for a in ABLAEUFE if a["id"] != "a1"]
    )
    weihnachten = next(s for s in szenen if s["id"] == "weihnachten")
    assert weihnachten["actions"] == [
        {"entity_id": "twinkly.192_168_1_9", "command": "turn_on"},
        {"entity_id": "hue.diele", "command": "turn_off"},
    ]
    assert fehlt == ["Ablauf «Licht Eingang»", "Spotify"]


def test_eingang_lichter_werden_am_zimmer_oder_am_namen_gefunden_und_der_baum_nie() -> None:
    nach_name = geraet("group.eingang", name="Licht Eingang")
    haus = [*HAUS, nach_name, {**BAUM, "room": "Eingang"}]
    assert weihnachtsszenen.eingang_lichter(haus, {BAUM["id"]}) == ["hue.diele", "group.eingang"]
    assert weihnachtsszenen.eingang_lichter([BAUM, geraet("hue.flur")], {BAUM["id"]}) == []


def test_findet_sich_kein_licht_im_eingang_sagt_die_szene_es() -> None:
    ohne = [g for g in HAUS if g["id"] != "hue.diele"]
    szenen, fehlt = weihnachtsszenen.weihnachtsszenen(ohne, ABLAEUFE)
    assert "Lichter im Eingang" in fehlt


# ── Das Anlegen ────────────────────────────────────────────────────────────


async def haus(hub: Hub, mit_baum: bool = True) -> None:
    teile = [("hue.flur", EntityKind.LIGHT, "Flur")]
    if mit_baum:
        teile.append(("twinkly.baum", EntityKind.LIGHT, "Weihnachtsbaum"))
    for kennung, kind, name in teile:
        await hub.registry.add(
            Entity(
                id=kennung, kind=kind, name=name, integration=kennung.split(".")[0],
                state={}, commands=["turn_on", "turn_off"],
            )
        )


@pytest.fixture
async def hub_mit_ablaeufen():
    hub = Hub(
        HubConfig(
            api=ApiConfig(),
            integrations=[{"integration": "demo"}],
            automations=[
                {"id": "licht_eingang", "alias": "Licht Eingang", "trigger": {"type": "state", "entity_id": "demo.motion_hall", "to": "on"},
                 "actions": [{"type": "service", "entity_id": "demo.light_livingroom", "command": "turn_on"}]},
                {"id": "licht_gang", "alias": "Licht Gang", "trigger": {"type": "state", "entity_id": "demo.motion_hall", "to": "on"},
                 "actions": [{"type": "service", "entity_id": "demo.light_livingroom", "command": "turn_on"}]},
            ],
        )
    )
    await hub.start()
    yield hub
    await hub.stop()


async def test_einrichten_legt_beide_szenen_einmal_an_und_vermerkt_es(hub_mit_ablaeufen) -> None:
    hub = hub_mit_ablaeufen
    await haus(hub)
    dazu = await weihnachtsszenen.einrichten(hub)
    assert [s["id"] for s in dazu] == ["weihnachten", "bescherung"]
    bescherung = next(s for s in hub.data.get("scenes") if s["id"] == "bescherung")
    # Die Kennung der Abläufe, nicht ihr Name: Eine Umbenennung entwertet sie nicht.
    assert {"entity_id": "licht_gang", "command": "automation_disable"} in bescherung["actions"]
    assert any(e["id"] == weihnachtsszenen.MERKER for e in hub.data.get("einmalig"))
    # Ein zweites Mal geschieht nichts - auch nicht, wenn jemand sie gelöscht hat.
    hub.data.set("scenes", [])
    assert await weihnachtsszenen.einrichten(hub) == []
    assert hub.data.get("scenes") == []


async def test_einrichten_ohne_baum_legt_nichts_an_und_vermerkt_nichts(hub_mit_ablaeufen) -> None:
    hub = hub_mit_ablaeufen
    await haus(hub, mit_baum=False)
    assert await weihnachtsszenen.einrichten(hub) == []
    assert not any(e["id"] == weihnachtsszenen.MERKER for e in hub.data.get("einmalig"))
    # Kommt der Baum später (die Twinkly-Anbindung), klappt es beim nächsten Mal.
    await haus(hub)
    assert len(await weihnachtsszenen.einrichten(hub)) == 2


# ── Der Szenenschritt «Ablauf ein/aus» ─────────────────────────────────────


def test_ablauf_finden_nimmt_zuerst_die_kennung_dann_den_namen() -> None:
    class A:
        def __init__(self, kennung: str, alias: str) -> None:
            self.id, self.alias = kennung, alias

    liste = [A("licht_eingang", "Licht Eingang"), A("x", "Licht Gang"), A("y", "licht gang")]
    assert ablauf_finden(liste, "licht_eingang") is liste[0]
    assert ablauf_finden(liste, "LICHT EINGANG") is liste[0]
    # Zwei gleich heissende: lieber keiner als der falsche.
    assert ablauf_finden(liste, "Licht Gang") is None
    assert ablauf_finden(liste, "") is None


async def test_eine_szene_schaltet_einen_ablauf_aus_und_wieder_ein(hub_mit_ablaeufen) -> None:
    hub = hub_mit_ablaeufen
    hub.scenes.load(
        [
            {"id": "aus", "name": "Aus", "actions": [{"entity_id": "Licht Eingang", "command": "automation_disable"}]},
            {"id": "an", "name": "An", "actions": [{"entity_id": "licht_eingang", "command": "automation_enable"}]},
        ],
        [],
    )
    ziel = next(a for a in hub.automations.automations if a.id == "licht_eingang")
    andere = next(a for a in hub.automations.automations if a.id == "licht_gang")
    assert ziel.enabled is True

    antwort = await hub.scenes.activate("aus")
    assert antwort["failed"] == []
    assert ziel.enabled is False
    assert andere.enabled is True

    await hub.scenes.activate("an")
    assert ziel.enabled is True


async def test_ein_unbekannter_ablauf_ist_ein_fehler_der_schritte_danach_nicht_aufhaelt(hub_mit_ablaeufen) -> None:
    hub = hub_mit_ablaeufen
    hub.scenes.load(
        [
            {
                "id": "x",
                "name": "X",
                "actions": [
                    {"entity_id": "Gibt es nicht", "command": "automation_disable"},
                    {"entity_id": "licht_gang", "command": "automation_disable"},
                ],
            }
        ],
        [],
    )
    antwort = await hub.scenes.activate("x")
    assert [f["entity_id"] for f in antwort["failed"]] == ["Gibt es nicht"]
    assert next(a for a in hub.automations.automations if a.id == "licht_gang").enabled is False


async def test_ablauf_stellen_lehnt_ruhen_und_ausfuehren_ab(hub_mit_ablaeufen) -> None:
    with pytest.raises(HomePilotError):
        hub_mit_ablaeufen.automations.ablauf_stellen("licht_gang", "snooze", "Test")


# ── Die Playlist: Wiederholung und Lautstärke nach dem Start ───────────────


def test_die_wuensche_lautstaerke_und_wiederholung_werden_gelesen_und_geprueft() -> None:
    from homepilot.integrations.spotify import lautstaerke_wunsch, repeat_wunsch

    assert lautstaerke_wunsch({"volume": 20}) == 20
    assert lautstaerke_wunsch({"volume": "35"}) == 35
    assert lautstaerke_wunsch({"volume": 250}) == 100 and lautstaerke_wunsch({"volume": -5}) == 0
    # Nicht angerührt: eine Szene, die nur eine Playlist startet, lässt die Lautstärke des Hauses.
    assert lautstaerke_wunsch({}) is None and lautstaerke_wunsch({"volume": ""}) is None
    with pytest.raises(ValueError):
        lautstaerke_wunsch({"volume": "laut"})

    assert repeat_wunsch({"repeat": "all"}) == "context"
    assert repeat_wunsch({"repeat": "off"}) == "off"
    assert repeat_wunsch({}) is None
    with pytest.raises(ValueError):
        repeat_wunsch({"repeat": "ewig"})


class _SpotifyAufzeichnung:
    """Spotify, so weit play_playlist es braucht - zeichnet jeden Anruf auf."""

    def __init__(self) -> None:
        import types

        self._device_ids = {"Wohnung": "id-wohnung"}
        self._playlists: list[dict[str, str]] = []
        self.anrufe: list[tuple[str, str]] = []
        self.lautstaerke: list[int] = []
        self.log = types.SimpleNamespace(
            debug=lambda *a, **k: None, info=lambda *a, **k: None, warning=lambda *a, **k: None
        )
        self.hub = types.SimpleNamespace(integrations=types.SimpleNamespace(get=lambda _n: None))

    async def _load_devices(self):
        return self._device_ids

    async def _wake_and_find(self, name):
        return None

    async def _call(self, method, path, json=None, **kw):
        self.anrufe.append((method, path))
        return {}

    async def _shuffle(self, on, device_id=None):
        self.anrufe.append(("SHUFFLE", f"{on}@{device_id}"))

    async def _announce(self, _daten):
        return None

    async def _cast_lautstaerke(self, entity, ziel):
        self.lautstaerke.append(ziel)
        return True

    def _device_name(self, device_id):
        return next((n for n, k in self._device_ids.items() if k == device_id), None)


def _spotify_echt(monkeypatch):
    from homepilot.integrations import spotify
    from homepilot.integrations.spotify import SpotifyIntegration

    monkeypatch.setattr(spotify, "LAUTSTAERKE_PAUSE", 0.0)
    fake = _SpotifyAufzeichnung()
    fake.handle_command = SpotifyIntegration.handle_command.__get__(fake)
    fake._anzeige_paare = SpotifyIntegration._anzeige_paare.__get__(fake)
    return fake


async def test_die_playlist_startet_in_der_gruppe_mischt_wiederholt_und_stellt_die_lautstaerke(monkeypatch) -> None:
    import types

    fake = _spotify_echt(monkeypatch)
    entity = types.SimpleNamespace(state={"volume": 80})
    await fake.handle_command(
        entity,
        "play_playlist",
        {"uri": weihnachtsszenen.PLAYLIST_URI, "device": "Wohnung", "shuffle": True, "repeat": "all", "volume": 20},
    )
    wege = [pfad for _m, pfad in fake.anrufe]
    # Erst der Start, dann die Wiederholung - beide auf die Box der Gruppe.
    start = next(i for i, p in enumerate(wege) if p.startswith("/me/player/play"))
    wiederholen = next(i for i, p in enumerate(wege) if p.startswith("/me/player/repeat"))
    assert start < wiederholen
    assert wege[wiederholen] == "/me/player/repeat?state=context&device_id=id-wohnung"
    # «Gemischt» gilt vor und nach dem Start (die Box schläft evtl. beim ersten Mal).
    assert [a for a in fake.anrufe if a[0] == "SHUFFLE"] == [("SHUFFLE", "True@id-wohnung")] * 2
    # Die Lautstärke geht über Cast - Spotify antwortet bei Gruppen mit «nicht erlaubt».
    assert fake.lautstaerke == [20]


async def test_ein_unsinniger_wunsch_bricht_ab_bevor_die_musik_laeuft(monkeypatch) -> None:
    import types

    fake = _spotify_echt(monkeypatch)
    entity = types.SimpleNamespace(state={})
    for daten in ({"repeat": "ewig"}, {"volume": "laut"}):
        with pytest.raises(ValueError):
            await fake.handle_command(
                entity, "play_playlist", {"uri": weihnachtsszenen.PLAYLIST_URI, "device": "Wohnung", **daten}
            )
    assert fake.anrufe == []


async def test_ohne_wunsch_bleiben_wiederholung_und_lautstaerke_unberuehrt(monkeypatch) -> None:
    import types

    fake = _spotify_echt(monkeypatch)
    await fake.handle_command(
        types.SimpleNamespace(state={}), "play_playlist", {"uri": weihnachtsszenen.PLAYLIST_URI, "device": "Wohnung"}
    )
    assert not any("repeat" in pfad or "volume" in pfad for _m, pfad in fake.anrufe)
    assert fake.lautstaerke == []


# ── Der Rückweg (Punkt 799) ────────────────────────────────────────────────

from homepilot.core import szenenrueckweg  # noqa: E402

PLAYLIST = "spotify:playlist:3kP8EhF3mMqOcUX2jlAzM3"
ALTE_PLAYLIST = "spotify:playlist:alt"


def _stand(kennung: str, kind: str, befehle: list[str], **zustand) -> dict:
    return {kennung: {"kind": kind, "commands": befehle, "state": zustand}}


def test_ein_ablauf_der_vorher_an_war_wird_beim_zweiten_druck_wieder_eingeschaltet() -> None:
    aktionen = [{"entity_id": "a1", "command": "automation_disable"}]
    stand = _stand("a1", "ablauf", ["automation_enable", "automation_disable"], ablauf="an")
    assert szenenrueckweg.plane_rueckweg(aktionen, stand) == [
        {"entity_id": "a1", "command": "automation_enable"}
    ]


def test_ein_ablauf_der_schon_aus_war_bleibt_beim_zweiten_druck_aus() -> None:
    aktionen = [{"entity_id": "a1", "command": "automation_disable"}]
    stand = _stand("a1", "ablauf", ["automation_enable", "automation_disable"], ablauf="aus")
    assert szenenrueckweg.plane_rueckweg(aktionen, stand) == []


def test_eine_szene_gilt_nicht_mehr_wenn_jemand_den_ablauf_von_hand_einschaltet() -> None:
    aktionen = [{"entity_id": "a1", "command": "automation_disable"}]
    aus = _stand("a1", "ablauf", [], ablauf="aus")
    an = _stand("a1", "ablauf", [], ablauf="an")
    assert szenenrueckweg.szene_gilt_noch(aktionen, aus) is True
    assert szenenrueckweg.szene_gilt_noch(aktionen, an) is False


def test_eine_andere_playlist_ueber_der_laufenden_zaehlt_als_aenderung() -> None:
    aktion = {"entity_id": "spotify.konto", "command": "play_playlist", "data": {"uri": PLAYLIST}}
    laeuft_anders = {"state": "playing", "context_uri": ALTE_PLAYLIST}
    assert szenenrueckweg.wechselt_playlist(aktion, laeuft_anders) is True
    # Dieselbe Playlist läuft schon: nichts zu ändern, nichts zurückzunehmen.
    assert szenenrueckweg.wechselt_playlist(aktion, {"state": "playing", "context_uri": PLAYLIST}) is False
    # Eine Adresse oder ein Name lässt sich nicht mit dem Kontext vergleichen.
    assert szenenrueckweg.wechselt_playlist(
        {"command": "play_playlist", "data": {"uri": "https://open.spotify.com/playlist/x"}}, laeuft_anders
    ) is False
    assert szenenrueckweg.wechselt_playlist(
        {"command": "play", "data": {"uri": PLAYLIST}}, laeuft_anders
    ) is False


SPOTIFY_BEFEHLE = ["play", "pause", "play_playlist", "set_volume"]


def test_lief_vorher_eine_playlist_startet_der_zweite_druck_sie_wieder() -> None:
    aktion = {"entity_id": "spotify.konto", "command": "play_playlist", "data": {"uri": PLAYLIST}}
    vorher = {
        "state": "playing", "context_uri": ALTE_PLAYLIST, "device": "Küche",
        "shuffle": False, "repeat": "off",
    }
    rueck = szenenrueckweg.plane_rueckweg(
        [aktion], {"spotify.konto": {"kind": "media_player", "commands": SPOTIFY_BEFEHLE, "state": vorher}}
    )
    assert rueck == [{
        "entity_id": "spotify.konto", "command": "play_playlist",
        "data": {"uri": ALTE_PLAYLIST, "device": "Küche", "shuffle": False, "repeat": "off"},
    }]


@pytest.mark.parametrize(
    "vorher",
    [
        {"state": "standby", "context_uri": None},  # nichts lief
        {"state": "paused", "context_uri": ALTE_PLAYLIST},  # lag auf Pause
        {"state": "playing", "context_uri": None},  # ein einzelner Titel: nicht wiederherzustellen
    ],
)
def test_lief_vorher_nichts_wiederherstellbares_wird_die_weihnachtsmusik_angehalten(vorher) -> None:
    aktion = {"entity_id": "spotify.konto", "command": "play_playlist", "data": {"uri": PLAYLIST}}
    rueck = szenenrueckweg.plane_rueckweg(
        [aktion], {"spotify.konto": {"kind": "media_player", "commands": SPOTIFY_BEFEHLE, "state": vorher}}
    )
    assert rueck == [{"entity_id": "spotify.konto", "command": "pause"}]


def test_lief_schon_dieselbe_playlist_gibt_es_nichts_zurueckzunehmen() -> None:
    aktion = {"entity_id": "spotify.konto", "command": "play_playlist", "data": {"uri": PLAYLIST}}
    stand = _stand("spotify.konto", "media_player", SPOTIFY_BEFEHLE, state="playing", context_uri=PLAYLIST)
    assert szenenrueckweg.plane_rueckweg([aktion], stand) == []


def test_ein_gewoehnliches_play_nach_pause_setzt_die_wiedergabe_fort_wie_bisher() -> None:
    """Der Zweig für play_playlist darf den Rückweg anderer Szenen nicht verändern."""
    aktion = {"entity_id": "spotify.konto", "command": "pause"}
    stand = _stand("spotify.konto", "media_player", SPOTIFY_BEFEHLE, state="playing", context_uri=PLAYLIST)
    assert szenenrueckweg.plane_rueckweg([aktion], stand) == [
        {"entity_id": "spotify.konto", "command": "play"}
    ]


BOXEN = [
    {"id": "cast.wohnung", "name": "Wohnung", "volume": 55},
    {"id": "cast.kueche", "name": "Küche", "volume": 30},
]
LAUT = {"entity_id": "spotify.konto", "command": "play_playlist", "data": {"uri": PLAYLIST, "device": "wohnung", "volume": 20}}


def test_die_lautstaerke_der_gruppe_kommt_auf_den_stand_von_vorhin_zurueck() -> None:
    assert szenenrueckweg.lautstaerke_rueckweg([LAUT], BOXEN) == [
        {"entity_id": "cast.wohnung", "command": "set_volume", "data": {"volume": 55}}
    ]


def test_die_lautstaerke_bleibt_wenn_sie_schon_stimmte_oder_die_box_unbekannt_ist() -> None:
    gleich = [{"id": "cast.wohnung", "name": "Wohnung", "volume": 20}]
    assert szenenrueckweg.lautstaerke_rueckweg([LAUT], gleich) == []
    assert szenenrueckweg.lautstaerke_rueckweg([LAUT], [BOXEN[1]]) == []
    ohne_wunsch = {**LAUT, "data": {"uri": PLAYLIST, "device": "Wohnung"}}
    assert szenenrueckweg.lautstaerke_rueckweg([ohne_wunsch], BOXEN) == []


async def test_der_zweite_druck_stellt_ablauf_und_licht_wieder_her_und_der_knopf_leuchtet_dazwischen(
    hub_mit_ablaeufen,
) -> None:
    hub = hub_mit_ablaeufen
    hub.scenes.load(
        [
            {
                "id": "x",
                "name": "X",
                "actions": [
                    {"entity_id": "demo.light_livingroom", "command": "turn_off"},
                    {"entity_id": "licht_gang", "command": "automation_disable"},
                    {"entity_id": "licht_eingang", "command": "automation_disable"},
                ],
            }
        ],
        [],
    )
    # Der Eingang war schon aus: Die Szene ändert dort nichts, also bleibt er es.
    hub.automations.ablauf_stellen("licht_eingang", "disable", "Test")
    await hub.integrations.dispatch_command("demo.light_livingroom", "turn_on")
    szene = hub.scenes.get("x")
    gang = next(a for a in hub.automations.automations if a.id == "licht_gang")
    eingang = next(a for a in hub.automations.automations if a.id == "licht_eingang")

    await hub.scenes.activate("x")
    assert gang.enabled is False and eingang.enabled is False
    assert hub.registry.get("demo.light_livingroom").state["state"] == "off"
    assert hub.scenes.ist_aktiv(szene) is True

    antwort = await hub.scenes.toggle("x")
    assert antwort["failed"] == []
    assert gang.enabled is True
    assert eingang.enabled is False
    assert hub.registry.get("demo.light_livingroom").state["state"] == "on"
    assert hub.scenes.ist_aktiv(szene) is False


async def test_schaltet_jemand_den_ablauf_von_hand_ein_hat_er_die_szene_verlassen(
    hub_mit_ablaeufen,
) -> None:
    hub = hub_mit_ablaeufen
    hub.scenes.load(
        [{"id": "x", "name": "X", "actions": [{"entity_id": "licht_gang", "command": "automation_disable"}]}],
        [],
    )
    await hub.scenes.activate("x")
    assert hub.scenes.ist_aktiv(hub.scenes.get("x")) is True
    hub.automations.ablauf_stellen("licht_gang", "enable", "Test")
    assert hub.scenes.ist_aktiv(hub.scenes.get("x")) is False


async def test_die_musik_wird_angehalten_und_die_gruppe_kommt_auf_ihre_lautstaerke_zurueck(
    hub_mit_ablaeufen,
) -> None:
    """Der ganze Weg im Demo-Haus: Playlist an, Lautstärke 20 %, zweiter Druck."""
    hub = hub_mit_ablaeufen
    hub.scenes.load(
        [
            {
                "id": "x",
                "name": "X",
                "actions": [
                    {
                        "entity_id": "demo.music",
                        "command": "play_playlist",
                        "data": {"uri": PLAYLIST, "device": "Ganze Wohnung", "volume": 20},
                    }
                ],
            }
        ],
        [],
    )
    await hub.scenes.activate("x")
    # Das tut Spotify nach dem Start - das Demo-Haus kennt «volume» nicht.
    await hub.integrations.dispatch_command("demo.speaker_group", "set_volume", {"volume": 20})
    assert hub.registry.get("demo.speaker_group").state["volume"] == 20

    gespeichert = hub.scenes.undo_fuer("x")
    assert {"entity_id": "demo.speaker_group", "command": "set_volume", "data": {"volume": 30}} in gespeichert

    antwort = await hub.scenes.toggle("x")
    assert antwort["failed"] == []
    assert hub.registry.get("demo.speaker_group").state["volume"] == 30
    assert hub.registry.get("demo.music").state["state"] != "playing"


# ── Häuser, die die Szenen vor Punkt 799 bekamen ───────────────────────────


async def test_nachruesten_nimmt_den_beiden_alten_szenen_nur_das_loest_nur_aus_ab(hub_mit_ablaeufen) -> None:
    hub = hub_mit_ablaeufen
    alt = [
        {"id": "weihnachten", "name": "Weihnachten", "toggles": False, "icon": "mdi:x", "actions": [{"entity_id": "a", "command": "turn_on"}]},
        {"id": "bescherung", "name": "Bescherung", "toggles": False, "actions": []},
        {"id": "eigene", "name": "Eigene", "toggles": False, "actions": []},
    ]
    hub.data.set("scenes", alt)
    hub.data.set("einmalig", [{"id": weihnachtsszenen.MERKER}])

    assert await weihnachtsszenen.nachruesten(hub) == ["Weihnachten", "Bescherung"]
    szenen = {s["id"]: s for s in hub.data.get("scenes")}
    assert "toggles" not in szenen["weihnachten"] and "toggles" not in szenen["bescherung"]
    # Sonst nichts angefasst: weder Symbol und Schritte noch fremde Szenen.
    assert szenen["weihnachten"]["icon"] == "mdi:x"
    assert szenen["weihnachten"]["actions"] == [{"entity_id": "a", "command": "turn_on"}]
    assert szenen["eigene"]["toggles"] is False


async def test_nachruesten_laeuft_nur_einmal_und_nie_ohne_die_alte_anlage(hub_mit_ablaeufen) -> None:
    hub = hub_mit_ablaeufen
    hub.data.set("scenes", [{"id": "weihnachten", "name": "Weihnachten", "toggles": False, "actions": []}])
    # Nie angelegt: nichts zu tun, und nichts vermerkt (einrichten legt es später neu an).
    hub.data.set("einmalig", [])
    assert await weihnachtsszenen.nachruesten(hub) == []
    assert not any(e["id"] == weihnachtsszenen.MERKER_RUECKWEG for e in hub.data.get("einmalig"))

    hub.data.set("einmalig", [{"id": weihnachtsszenen.MERKER}])
    await weihnachtsszenen.nachruesten(hub)
    # Danach stellt jemand die Szene bewusst wieder auf «löst nur aus» - das gilt.
    hub.data.set("scenes", [{"id": "weihnachten", "name": "Weihnachten", "toggles": False, "actions": []}])
    assert await weihnachtsszenen.nachruesten(hub) == []
    assert hub.data.get("scenes")[0]["toggles"] is False


async def test_eine_frisch_angelegte_szene_wird_nie_nachgeruestet(hub_mit_ablaeufen) -> None:
    hub = hub_mit_ablaeufen
    await haus(hub)
    await weihnachtsszenen.einrichten(hub)
    ids = {e["id"] for e in hub.data.get("einmalig")}
    assert {weihnachtsszenen.MERKER, weihnachtsszenen.MERKER_RUECKWEG} <= ids
    assert await weihnachtsszenen.nachruesten(hub) == []


# ── Warum ein Druck neu auslöst (Punkt 802) ────────────────────────────────
#
# Der Fall: Der Nutzer drückte «Weihnachten» ein zweites Mal, und die Szene
# startete neu, statt sich zurückzunehmen. Von aussen war nicht zu sehen,
# welcher Schritt nicht mehr so stand - jetzt nennt es das Protokoll.


def test_pruefungen_nennen_je_schritt_soll_ist_und_urteil() -> None:
    aktionen = [
        {"entity_id": "twinkly.baum", "command": "turn_on"},
        {"entity_id": "spotify.konto", "command": "play_playlist", "data": {"uri": PLAYLIST}},
        {"entity_id": "licht_gang", "command": "automation_disable"},
        {"entity_id": "unbekannt.gerät", "command": "turn_off"},
        {"entity_id": "hue.flur", "command": "toggle"},
    ]
    stand = {
        "twinkly.baum": _stand("twinkly.baum", "light", ["turn_on"], state="on")["twinkly.baum"],
        "spotify.konto": _stand("spotify.konto", "media_player", ["pause"], state="standby")[
            "spotify.konto"
        ],
        "licht_gang": {"kind": "ablauf", "commands": [], "state": {"ablauf": "aus"}},
    }
    geprueft = szenenrueckweg.pruefungen(aktionen, stand)
    # Unbekanntes Gerät und «umschalten» lassen sich nicht ablesen und fehlen.
    assert [(p["entity_id"], p["stimmt"]) for p in geprueft] == [
        ("twinkly.baum", True),
        ("spotify.konto", False),
        ("licht_gang", True),
    ]
    musik = geprueft[1]
    assert (musik["feld"], musik["soll"], musik["ist"]) == ("state", "playing", "standby")


def test_szene_gilt_noch_und_pruefungen_sind_dieselbe_rechnung() -> None:
    aktionen = [{"entity_id": "licht_gang", "command": "automation_disable"}]
    aus = {"licht_gang": {"kind": "ablauf", "commands": [], "state": {"ablauf": "aus"}}}
    an = {"licht_gang": {"kind": "ablauf", "commands": [], "state": {"ablauf": "an"}}}
    assert szenenrueckweg.szene_gilt_noch(aktionen, aus) is True
    assert szenenrueckweg.szene_gilt_noch(aktionen, an) is False
    # Nichts Prüfbares: gilt nie als aktiv, wie bisher.
    assert szenenrueckweg.szene_gilt_noch([], aus) is False


def test_die_zeile_im_protokoll_nennt_nur_die_schritte_die_nicht_mehr_stimmen() -> None:
    nur_musik = [{"entity_id": "spotify.konto", "command": "play_playlist", "data": {"uri": PLAYLIST}}]
    stand = {
        **_stand("twinkly.baum", "light", ["turn_on"], state="on"),
        **_stand("spotify.konto", "media_player", ["pause"], state="paused"),
    }
    zeile = szenenrueckweg.abweichungen_text(nur_musik, stand)
    assert "spotify.konto (play_playlist): state soll playing, ist paused" in zeile
    assert "twinkly" not in zeile
    assert szenenrueckweg.abweichungen_text([], stand) == "nichts prüfbar"


async def test_ein_druck_der_neu_ausloest_nennt_im_protokoll_den_schritt_der_nicht_mehr_stimmt(
    hub_mit_ablaeufen, caplog
) -> None:
    hub = hub_mit_ablaeufen
    hub.scenes.load(
        [
            {
                "id": "x",
                "name": "X",
                "actions": [
                    {"entity_id": "demo.light_livingroom", "command": "turn_off"},
                    {"entity_id": "licht_gang", "command": "automation_disable"},
                ],
            }
        ],
        [],
    )
    await hub.integrations.dispatch_command("demo.light_livingroom", "turn_on")
    await hub.scenes.activate("x")
    assert hub.scenes.undo_fuer("x")
    # Jemand schaltet den Ablauf von Hand wieder ein: die Szene gilt nicht mehr.
    hub.automations.ablauf_stellen("licht_gang", "enable", "Test")

    with caplog.at_level("INFO", logger="homepilot.core.scenes"):
        await hub.scenes.toggle("x")

    zeilen = [r.getMessage() for r in caplog.records if "löst neu aus" in r.getMessage()]
    assert len(zeilen) == 1
    assert "licht_gang (automation_disable): ablauf soll aus, ist an" in zeilen[0]
    assert "demo.light_livingroom" not in zeilen[0]


async def test_ein_normaler_zweiter_druck_und_ein_erster_druck_schreiben_nichts(
    hub_mit_ablaeufen, caplog
) -> None:
    hub = hub_mit_ablaeufen
    hub.scenes.load(
        [{"id": "x", "name": "X", "actions": [{"entity_id": "licht_gang", "command": "automation_disable"}]}],
        [],
    )
    with caplog.at_level("INFO", logger="homepilot.core.scenes"):
        await hub.scenes.toggle("x")  # erster Druck: löst aus
        await hub.scenes.toggle("x")  # zweiter Druck: nimmt zurück
    assert not [r for r in caplog.records if "löst neu aus" in r.getMessage()]


MISCHSZENE = [
    {"entity_id": "twinkly.baum", "command": "turn_on"},
    {"entity_id": "licht_gang", "command": "automation_disable"},
    {"entity_id": "spotify.konto", "command": "play_playlist", "data": {"uri": PLAYLIST}},
]


def _haus(musik: str, baum: str = "on", gang: str = "aus", lautstaerke: int | None = None) -> dict:
    zustand = {"state": musik, **({"volume": lautstaerke} if lautstaerke is not None else {})}
    return {
        **_stand("twinkly.baum", "light", ["turn_on"], state=baum),
        **_stand("spotify.konto", "media_player", ["pause"], **zustand),
        "licht_gang": {"kind": "ablauf", "commands": [], "state": {"ablauf": gang}},
    }


def test_wer_die_musik_anhaelt_hat_die_szene_nicht_verlassen() -> None:
    """Der Fall aus Punkt 802: Musik angehalten, zweiter Druck startete neu."""
    assert szenenrueckweg.szene_gilt_noch(MISCHSZENE, _haus("playing")) is True
    assert szenenrueckweg.szene_gilt_noch(MISCHSZENE, _haus("paused")) is True
    assert szenenrueckweg.szene_gilt_noch(MISCHSZENE, _haus("standby")) is True


def test_wer_die_lautstaerke_aendert_hat_die_szene_nicht_verlassen() -> None:
    aktionen = [*MISCHSZENE, {"entity_id": "spotify.konto", "command": "set_volume", "data": {"volume": 20}}]
    assert szenenrueckweg.szene_gilt_noch(aktionen, _haus("playing", lautstaerke=65)) is True


def test_licht_baum_und_ablauf_bleiben_das_mass_auch_wenn_die_musik_stimmt() -> None:
    assert szenenrueckweg.szene_gilt_noch(MISCHSZENE, _haus("playing", baum="off")) is False
    assert szenenrueckweg.szene_gilt_noch(MISCHSZENE, _haus("playing", gang="an")) is False


def test_eine_szene_nur_mit_musik_wird_weiter_an_der_wiedergabe_gemessen() -> None:
    nur_musik = [MISCHSZENE[2]]
    assert szenenrueckweg.szene_gilt_noch(nur_musik, _haus("playing")) is True
    assert szenenrueckweg.szene_gilt_noch(nur_musik, _haus("paused")) is False


def test_das_protokoll_nennt_bei_gemischter_szene_nicht_die_musik_sondern_den_harten_schritt() -> None:
    zeile = szenenrueckweg.abweichungen_text(MISCHSZENE, _haus("paused", gang="an"))
    assert "licht_gang" in zeile
    assert "spotify" not in zeile


async def test_nach_angehaltener_musik_beendet_der_zweite_druck_die_szene(hub_mit_ablaeufen) -> None:
    hub = hub_mit_ablaeufen
    hub.scenes.load(
        [
            {
                "id": "x",
                "name": "X",
                "actions": [
                    {"entity_id": "licht_gang", "command": "automation_disable"},
                    {"entity_id": "demo.music", "command": "play_playlist", "data": {"uri": PLAYLIST}},
                ],
            }
        ],
        [],
    )
    await hub.scenes.activate("x")
    gang = next(a for a in hub.automations.automations if a.id == "licht_gang")
    assert gang.enabled is False
    # Jemand hält die Musik an.
    await hub.integrations.dispatch_command("demo.music", "pause")
    assert hub.registry.get("demo.music").state["state"] != "playing"
    assert hub.scenes.ist_aktiv(hub.scenes.get("x")) is True

    antwort = await hub.scenes.toggle("x")
    assert antwort.get("reverted") is True
    assert gang.enabled is True


async def test_die_festgefahrene_szene_aktiv_ohne_rueckweg_laesst_sich_beenden(hub_mit_ablaeufen) -> None:
    """Der Fall aus Punkt 803: Knopf immer «aktiv», der Druck startet nur neu."""
    hub = hub_mit_ablaeufen
    hub.scenes.load(
        [{"id": "x", "name": "X", "actions": [{"entity_id": "licht_gang", "command": "automation_disable"}]}],
        [],
    )
    gang = next(a for a in hub.automations.automations if a.id == "licht_gang")
    await hub.scenes.activate("x")
    # Der Rückweg ging verloren (früher: erneutes Auslösen rechnete ihn neu).
    hub.scenes._undo_setzen("x", None)
    assert hub.scenes.ist_aktiv(hub.scenes.get("x")) is True
    assert gang.enabled is False

    antwort = await hub.scenes.toggle("x")
    assert antwort.get("reverted") is True
    assert gang.enabled is True
    assert hub.scenes.ist_aktiv(hub.scenes.get("x")) is False


async def test_ein_zweites_activate_zerstoert_den_rueckweg_nicht(hub_mit_ablaeufen) -> None:
    hub = hub_mit_ablaeufen
    hub.scenes.load(
        [{"id": "x", "name": "X", "actions": [{"entity_id": "licht_gang", "command": "automation_disable"}]}],
        [],
    )
    gang = next(a for a in hub.automations.automations if a.id == "licht_gang")
    await hub.scenes.activate("x")
    erster = hub.scenes.undo_fuer("x")
    assert erster
    await hub.scenes.activate("x")
    assert hub.scenes.undo_fuer("x") == erster
    antwort = await hub.scenes.toggle("x")
    assert antwort.get("reverted") is True
    assert gang.enabled is True
