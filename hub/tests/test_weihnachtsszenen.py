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


def test_beide_szenen_stehen_auf_der_startseite_und_loesen_nur_aus() -> None:
    szenen, _ = weihnachtsszenen.weihnachtsszenen(HAUS, ABLAEUFE)
    assert [s["name"] for s in szenen] == ["Weihnachten", "Bescherung"]
    for szene in szenen:
        assert szene["on_start"] is True
        # Ein ausgeschalteter Ablauf geht nicht von selbst wieder an: ein
        # zweiter Druck dürfte darum nichts «zurücknehmen».
        assert szene["toggles"] is False
        assert szene["room"] is None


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
