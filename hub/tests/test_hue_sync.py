"""Hue Sync Box: mehrere Boxen, jede mit ihren eigenen Befehlen (Punkt 751).

Der wichtigste Test ist der unscheinbarste: dass ein Befehl an die Box im
Wohnzimmer nicht im Büro ankommt. Genau das wäre mit einem zweiten Eintrag
in der config.yaml geschehen.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import aiohttp
import pytest
from fastapi.testclient import TestClient

from homepilot.api import create_app
from homepilot.core.config import ApiConfig, HubConfig
from homepilot.core.entity import Entity, EntityKind
from homepilot.core.errors import HomePilotError
from homepilot.core.hub import Hub
from homepilot.integrations import hue_sync

WOHNZIMMER = "192.168.1.25"
BUERO = "192.168.1.26"


def antwort_der_box(**ausfuehrung: Any) -> dict[str, Any]:
    return {
        "device": {"name": "Sync Box"},
        "execution": {
            "mode": "passthrough", "syncActive": False, "hdmiSource": "input1", "brightness": 100,
            "lastSyncMode": "video",
            "video": {"intensity": "moderate"}, "game": {"intensity": "high"}, "music": {"intensity": "subtle"},
            **ausfuehrung,
        },
        "hdmi": {
            "input1": {"name": "Apple TV", "status": "linked"},
            "input2": {"name": "PlayStation", "status": "plugged"},
            "input3": {"name": "HDMI 3", "status": "unplugged"},
            "input4": {"name": "", "status": "unplugged"},
        },
    }


# ── Die reinen Regeln ──────────────────────────────────────────────────


def test_the_state_lists_all_four_inputs_and_says_which_carry_a_device():
    zustand = hue_sync.parse_state(antwort_der_box(syncActive=True, mode="video", hdmiSource="input2"))
    assert zustand["state"] == "on"
    assert zustand["input"] == "PlayStation" and zustand["input_key"] == "input2"
    assert zustand["inputs"] == [
        {"key": "input1", "name": "Apple TV", "connected": True},
        {"key": "input2", "name": "PlayStation", "connected": True},
        {"key": "input3", "name": "HDMI 3", "connected": False},
        {"key": "input4", "name": "HDMI 4", "connected": False},
    ]
    # Die Box rechnet von 0 bis 200.
    assert zustand["brightness"] == 50 and zustand["brightness_raw"] == 100


def test_the_intensity_belongs_to_the_mode_that_runs_or_ran_last():
    assert hue_sync.parse_state(antwort_der_box(mode="game", syncActive=True))["intensity"] == "high"
    ruhe = hue_sync.parse_state(antwort_der_box(mode="passthrough", lastSyncMode="music"))
    assert ruhe["intensity"] == "subtle" and ruhe["sync_mode"] == "music"
    assert hue_sync.parse_state({})["intensity"] is None


def test_each_command_becomes_the_body_the_box_expects():
    an = {"state": "on", "sync_mode": "game"}
    assert hue_sync.befehl_koerper("turn_on", {}, {}) == {"syncActive": True}
    assert hue_sync.befehl_koerper("toggle", {}, an) == {"syncActive": False}
    assert hue_sync.befehl_koerper("select_input", {"input": "Input3"}, an) == {"hdmiSource": "input3"}
    assert hue_sync.befehl_koerper("set_mode", {"mode": "music"}, an) == {"mode": "music"}
    assert hue_sync.befehl_koerper("set_brightness", {"brightness": 75}, an) == {"brightness": 150}
    assert hue_sync.befehl_koerper("set_brightness", {"brightness": 400}, an) == {"brightness": 200}
    # Die Stärke gilt für den Modus, der läuft - sonst stellte man sie ins Leere.
    assert hue_sync.befehl_koerper("set_intensity", {"intensity": "intense"}, an) == {"game": {"intensity": "intense"}}
    assert hue_sync.befehl_koerper("set_intensity", {"intensity": "high"}, {}) == {"video": {"intensity": "high"}}


def test_ein_nimmt_eingang_und_modus_in_derselben_anfrage_mit():
    """Eine Szene hat je Gerät eine Aktion - «Kino» stellt damit alles auf einmal."""
    assert hue_sync.befehl_koerper("turn_on", {"input": "input2", "mode": "game"}, {}) == {
        "syncActive": True,
        "hdmiSource": "input2",
        "mode": "game",
    }
    assert hue_sync.befehl_koerper("turn_on", {"mode": "video"}, {}) == {"syncActive": True, "mode": "video"}
    # Ein Unsinn im Zusatz wird abgewiesen, statt halb ausgeführt zu werden.
    with pytest.raises(HomePilotError):
        hue_sync.befehl_koerper("turn_on", {"input": "hdmi9"}, {})
    # Ausschalten nimmt nichts mit: Der Eingang bliebe sonst an «aus» hängen.
    assert hue_sync.befehl_koerper("turn_off", {"input": "input2"}, {}) == {"syncActive": False}


def test_standby_versetzt_die_box_selbst_in_den_ruhezustand_und_turn_off_nur_das_lichtspiel():
    """Punkt 797: Das Aus am Ende einer Szene soll die Box ausschalten, nicht nur das Lichtspiel."""
    an = {"state": "on", "sync_mode": "game"}
    assert hue_sync.befehl_koerper("standby", {}, an) == {"mode": "powersave"}
    assert hue_sync.befehl_koerper("turn_off", {}, an) == {"syncActive": False}
    assert "standby" in hue_sync.BEFEHLE


def test_aus_dem_ruhezustand_startet_ein_den_zuletzt_gespielten_modus_ausdruecklich():
    ruhe = {"state": "off", "mode": "powersave", "sync_mode": "music"}
    assert hue_sync.befehl_koerper("turn_on", {}, ruhe) == {"syncActive": True, "mode": "music"}
    # Ohne gemerkten Modus: Video. Ein Modus aus der Szene gilt vor allem.
    assert hue_sync.befehl_koerper("turn_on", {}, {"mode": "powersave"}) == {"syncActive": True, "mode": "video"}
    assert hue_sync.befehl_koerper("turn_on", {"mode": "game"}, ruhe) == {"syncActive": True, "mode": "game"}
    # Aus der Durchleitung bleibt es beim blossen Start, wie die Kachel ihn schickt.
    assert hue_sync.befehl_koerper("turn_on", {}, {"mode": "passthrough", "sync_mode": "music"}) == {"syncActive": True}


def test_a_nonsense_value_is_refused_with_what_would_work():
    for befehl, daten, satz in (
        ("select_input", {"input": "input7"}, "input1 bis input4"),
        ("select_input", {}, "input1 bis input4"),
        ("set_mode", {"mode": "kino"}, "video, music und game"),
        ("set_brightness", {"brightness": "hell"}, "0 bis 100"),
        ("set_intensity", {"intensity": "viel"}, "subtle, moderate, high und intense"),
        ("fliegen", {}, "kennt die Sync Box nicht"),
    ):
        with pytest.raises(HomePilotError, match=satz):
            hue_sync.befehl_koerper(befehl, daten, {})


def test_boxes_come_from_config_and_from_pairing_and_each_only_once():
    boxen = hue_sync.boxen_lesen(
        {
            "host": WOHNZIMMER, "access_token": "t-wohn", "name": "Wohnzimmer",
            "boxes": [{"host": BUERO, "access_token": "t-config"}, {"host": "192.168.1.27"}, "unsinn"],
        },
        {"boxen": [{"host": BUERO, "token": "t-app", "name": "Büro"}, {"host": "192.168.1.28", "token": "t-28"}]},
    )
    assert [(b["host"], b["token"], b["quelle"]) for b in boxen] == [
        (WOHNZIMMER, "t-wohn", "config"),
        # Die config.yaml gewinnt gegen eine spätere Kopplung derselben Adresse.
        (BUERO, "t-config", "config"),
        ("192.168.1.28", "t-28", "app"),
    ]
    assert boxen[1]["name"] == "Hue Sync Box"
    assert hue_sync.boxen_lesen({}, None) == []
    assert hue_sync.boxen_lesen({}, ["kaputt"]) == []


def test_the_box_only_hands_out_access_while_its_button_was_pressed():
    assert hue_sync.koppel_antwort(200, {"registrationId": "1", "accessToken": "geheim"}) == "geheim"
    # «Invalid State»: Noch hat niemand den Knopf gehalten - kein Fehler, nur «noch nicht».
    assert hue_sync.koppel_antwort(400, {"code": 16, "message": "Invalid State"}) is None
    assert hue_sync.koppel_antwort(200, {}) is None
    assert hue_sync.koppel_antwort(200, "ok") is None


def test_the_first_box_keeps_the_tile_id_it_always_had():
    assert hue_sync.object_id("192.168.1.25") == "192_168_1_25"


# ── Boxen aus Pappe ────────────────────────────────────────────────────


class Pappbox:
    def __init__(self, token: str) -> None:
        self.token = token
        self.zustand = antwort_der_box()
        self.befehle: list[dict[str, Any]] = []
        self.aus = False
        self.knopf = False
        #: Sagt zu einer Anfrage Nein: gibt zurück, was die Box dazu meldet.
        self.mag_nicht: Any = None
        self.abgelehnt: list[dict[str, Any]] = []


class Antwort:
    def __init__(self, box: Pappbox | None, erlaubt: bool, payload: Any = None, status: int = 0) -> None:
        self.box, self.erlaubt, self.payload = box, erlaubt, payload
        self.status = status or (200 if erlaubt else 401)

    async def __aenter__(self) -> Antwort:
        if self.box is None or self.box.aus:
            raise aiohttp.ClientConnectionError("niemand da")
        return self

    async def __aexit__(self, *_: Any) -> None:
        return None

    def raise_for_status(self) -> None:
        if not self.erlaubt:
            raise aiohttp.ClientError("401")

    async def json(self, content_type: str | None = None) -> Any:
        return self.payload

    async def text(self) -> str:
        return str(self.payload)


class Pappsitzung:
    """Steht für die HTTP-Sitzung zu einer Box: Sie kennt nur ihren Zugang."""

    def __init__(self, haus: dict[str, Pappbox], token: str) -> None:
        self.haus, self.token, self.zu = haus, token, False

    def _box(self, url: str) -> Pappbox | None:
        return self.haus.get(url.split("//")[1].split("/")[0])

    def get(self, url: str) -> Antwort:
        box = self._box(url)
        return Antwort(box, bool(box and box.token == self.token), box.zustand if box else None)

    def put(self, url: str, json: dict[str, Any]) -> Antwort:
        box = self._box(url)
        erlaubt = bool(box and box.token == self.token)
        if box is not None and erlaubt and not box.aus and box.mag_nicht is not None:
            grund = box.mag_nicht(json)
            if grund is not None:
                box.abgelehnt.append(json)
                return Antwort(box, True, grund, status=400)
        if box is not None and erlaubt and not box.aus:
            box.befehle.append(json)
            ausfuehrung = box.zustand["execution"]
            for name, wert in json.items():
                if isinstance(wert, dict):
                    ausfuehrung[name] = {**ausfuehrung.get(name, {}), **wert}
                else:
                    ausfuehrung[name] = wert
            if json.get("mode") in hue_sync.MODI:
                ausfuehrung["syncActive"] = True
                # Die echte Box merkt sich, was zuletzt lief.
                ausfuehrung["lastSyncMode"] = json["mode"]
            if json.get("mode") == "powersave":
                # Im Ruhezustand spielt die Box nichts mehr (Punkt 797).
                ausfuehrung["syncActive"] = False
        return Antwort(box, erlaubt)

    async def close(self) -> None:
        self.zu = True


@pytest.fixture
def haus(monkeypatch) -> dict[str, Pappbox]:
    boxen = {WOHNZIMMER: Pappbox("t-wohn"), BUERO: Pappbox("t-buero")}

    def sitzung(self, **wahl: Any) -> Pappsitzung:
        return Pappsitzung(boxen, wahl["headers"]["Authorization"].split()[1])

    async def fragen(self, host: str) -> tuple[int, Any]:
        box = boxen.get(host)
        if box is None or box.aus:
            raise aiohttp.ClientConnectionError("niemand da")
        if not box.knopf:
            return 400, {"code": 16, "message": "Invalid State"}
        return 200, {"registrationId": "1", "accessToken": box.token}

    monkeypatch.setattr(hue_sync.HueSyncIntegration, "http_session", sitzung)
    monkeypatch.setattr(hue_sync.HueSyncIntegration, "_registrierung_fragen", fragen)
    return boxen


def hub_mit(tmp_path, **mehr: Any) -> Hub:
    eintrag = {
        "integration": "hue_sync", "host": WOHNZIMMER, "access_token": "t-wohn",
        "name": "Sync Box Wohnzimmer", "pair_timeout": 0.4, "pair_interval": 0.01, **mehr,
    }
    return Hub(HubConfig(api=ApiConfig(), integrations=[eintrag], data_file=str(tmp_path / "data.json")))


@pytest.fixture
async def zwei(tmp_path, haus):
    hub = hub_mit(tmp_path, boxes=[{"host": BUERO, "access_token": "t-buero", "name": "Sync Box Büro"}])
    await hub.start()
    yield hub, haus
    await hub.stop()


W = "hue_sync.192_168_1_25"
B = "hue_sync.192_168_1_26"


async def test_a_command_reaches_the_box_it_was_meant_for_and_no_other(zwei):
    hub, haus = zwei
    await hub.integrations.dispatch_command(B, "turn_on", {})
    assert haus[BUERO].befehle == [{"syncActive": True}]
    assert haus[WOHNZIMMER].befehle == []
    assert hub.registry.get(B).state["state"] == "on"
    assert hub.registry.get(W).state["state"] == "off"
    await hub.integrations.dispatch_command(W, "select_input", {"input": "input2"})
    assert haus[WOHNZIMMER].befehle == [{"hdmiSource": "input2"}]
    assert haus[BUERO].befehle == [{"syncActive": True}]


async def test_standby_legt_die_box_schlafen_und_ein_weckt_sie_mit_dem_zuletzt_gespielten_modus(zwei):
    """Punkt 797: Das Ende einer Szene schaltet die Box aus - und der nächste Start holt sie zurück."""
    hub, haus = zwei
    await hub.integrations.dispatch_command(B, "set_mode", {"mode": "music"})
    await hub.integrations.dispatch_command(B, "standby", {})
    assert haus[BUERO].befehle[-1] == {"mode": "powersave"}
    zustand = hub.registry.get(B).state
    assert zustand["state"] == "off" and zustand["mode"] == "powersave"
    await hub.integrations.dispatch_command(B, "turn_on", {})
    assert haus[BUERO].befehle[-1] == {"syncActive": True, "mode": "music"}
    assert hub.registry.get(B).state["state"] == "on"


async def test_zwei_eintraege_in_der_config_schalten_trotzdem_jede_kachel_ihre_eigene_box(tmp_path, haus):
    """Je Box ein «- integration: hue_sync» - so schreibt man es von selbst.

    Der Hub behält je Integration nur die zuletzt geladene Instanz. Ohne
    Vorkehrung hätte die Kachel der ersten Box niemanden mehr gehabt, der
    sie schaltet; mit der ersten Fassung von Punkt 751 stand das nur als
    Warnung in der Anleitung.
    """
    hub = Hub(HubConfig(
        api=ApiConfig(),
        integrations=[
            {"integration": "hue_sync", "host": WOHNZIMMER, "access_token": "t-wohn", "name": "Sync Box Wohnzimmer"},
            {"integration": "hue_sync", "host": BUERO, "access_token": "t-buero", "name": "Sync Box Büro"},
        ],
        data_file=str(tmp_path / "data.json"),
    ))
    await hub.start()
    try:
        assert (hub.registry.get(W).name, hub.registry.get(B).name) == ("Sync Box Wohnzimmer", "Sync Box Büro")
        await hub.integrations.dispatch_command(W, "turn_on", {})
        await hub.integrations.dispatch_command(B, "select_input", {"input": "input3"})
        assert haus[WOHNZIMMER].befehle == [{"syncActive": True}]
        assert haus[BUERO].befehle == [{"hdmiSource": "input3"}]
        # Eine Instanz führt beide - die App zeigt jede Box einmal.
        assert [box["host"] for box in hub.integrations.get("hue_sync").boxen()] == [WOHNZIMMER, BUERO]
    finally:
        await hub.stop()


def test_mehrere_eintraege_werden_in_der_reihenfolge_der_datei_zu_einem():
    erster = {"integration": "hue_sync", "host": "a", "access_token": "1"}
    zweiter = {"integration": "hue_sync", "boxes": [{"host": "b", "access_token": "2"}]}
    alle = [{"integration": "hue"}, erster, zweiter, "kaputt"]
    # Wer von beiden auch fragt: dieselbe Liste, in der Reihenfolge der Datei.
    assert hue_sync.alle_eintraege(zweiter, alle) == [erster, zweiter]
    assert hue_sync.alle_eintraege(erster, alle) == [erster, zweiter]
    # Direkt angelegt, ohne Datei: Der eigene Eintrag zählt trotzdem.
    assert hue_sync.alle_eintraege(erster, None) == [erster]
    zusammen = hue_sync.eintraege_zusammen([erster, zweiter])
    assert [b["host"] for b in hue_sync.boxen_lesen(zusammen, None)] == ["a", "b"]


# ── Wenn die Box Nein sagt (die erste echte im Büro: «400 Bad Request») ──


def test_the_state_says_how_the_box_stands_with_the_bridge_and_where_it_plays():
    payload = antwort_der_box(hueTarget="groups/3")
    payload["hue"] = {"connectionState": "connected", "groups": {"3": {"name": "Büro TV"}, "5": {"name": "Stube"}}}
    zustand = hue_sync.parse_state(payload)
    assert (zustand["bridge"], zustand["area"], zustand["areas"]) == ("connected", "Büro TV", 2)
    # Eine Box, die davon nichts meldet, bringt den Hub nicht ins Stolpern.
    leer = hue_sync.parse_state(antwort_der_box())
    assert (leer["bridge"], leer["area"], leer["areas"]) == (None, None, 0)


def test_after_a_refusal_the_other_spellings_of_the_interface_are_tried():
    # Mehrere Werte → jeder für sich; der Modus startet von selbst.
    assert hue_sync.ersatz_koerper({"syncActive": True, "hdmiSource": "input2", "mode": "game"}, {}) == [
        {"hdmiSource": "input2"}, {"mode": "game"},
    ]
    assert hue_sync.ersatz_koerper({"syncActive": True, "hdmiSource": "input2"}, {}) == [
        {"hdmiSource": "input2"}, {"syncActive": True},
    ]
    # Blosses Starten → der zuletzt benutzte Modus, ausdrücklich.
    assert hue_sync.ersatz_koerper({"syncActive": True}, {"sync_mode": "game"}) == [{"mode": "game"}]
    assert hue_sync.ersatz_koerper({"syncActive": True}, {}) == [{"mode": "video"}]
    # Die Stärke im Unterobjekt → als eigener Wert.
    assert hue_sync.ersatz_koerper({"game": {"intensity": "high"}}, {}) == [{"intensity": "high"}]
    # Wo es keine andere Schreibweise gibt, wird nichts erfunden.
    assert hue_sync.ersatz_koerper({"syncActive": False}, {}) == []
    assert hue_sync.ersatz_koerper({"hdmiSource": "input1"}, {}) == []


def test_the_hint_names_the_bridge_when_it_is_the_likely_reason():
    assert "nur eines aufs Mal" in hue_sync.hinweis({"bridge": "busy"})
    assert "kein Entertainment-Bereich" in hue_sync.hinweis({"bridge": "invalidgroup"})
    assert "kein Entertainment-Bereich" in hue_sync.hinweis({"bridge": "connected", "areas": 0})
    assert "«disconnected»" in hue_sync.hinweis({"bridge": "disconnected"})
    # Verbunden und mit Bereich: kein Rat, der in die Irre führt.
    assert hue_sync.hinweis({"bridge": "connected", "areas": 1}) == ""
    assert hue_sync.hinweis({}) == ""


def test_the_hint_names_the_box_that_holds_the_bridge():
    # Der Hub hat nachgesehen und kennt den Halter beim Namen.
    satz = hue_sync.hinweis({"bridge": "busy", "busy_by": ["Sync Box Wohnzimmer"]})
    assert "«Sync Box Wohnzimmer» spielt gerade" in satz and "Dort beenden, hier spielen" in satz
    # Nachgesehen, aber keine seiner Boxen: Dann ist es etwas ausserhalb.
    fremd = hue_sync.hinweis({"bridge": "busy", "busy_by": []})
    assert "keine der Sync Boxen im Hub" in fremd and "Hue-App" in fremd
    # Der naheliegende Fall zuerst: die zweite Box, die nie gekoppelt wurde.
    assert "noch nicht gekoppelt" in fremd
    for text in (satz, fremd):
        assert "Hue Bridge ist belegt" in text and "nur eines aufs Mal" in text


def test_only_another_box_that_plays_on_the_same_bridge_holds_it():
    boxen = [
        {"id": "b", "name": "Büro", "state": {"state": "off", "bridge_id": "br-1"}},
        {"id": "w", "name": "Wohnzimmer", "state": {"state": "on", "bridge_id": "br-1"}},
        {"id": "k", "name": "Keller", "state": {"state": "on", "bridge_id": "br-2"}},
        {"id": "g", "name": "Gast", "state": {"state": "off", "bridge_id": "br-1"}},
        {"id": "x", "name": "Unbekannt", "state": {"state": "on"}},
    ]
    # Die im Keller hängt an einer anderen Bridge; von «Unbekannt» weiss man es nicht - im Zweifel dieselbe.
    assert [b["name"] for b in hue_sync.belegt_von("b", boxen)] == ["Wohnzimmer", "Unbekannt"]
    # Die eigene zählt nie, auch wenn sie spielt.
    assert [b["id"] for b in hue_sync.belegt_von("w", boxen)] == ["x"]
    assert hue_sync.belegt_von("b", []) == []


def test_the_refusal_says_what_the_box_answered_and_what_was_sent():
    satz = hue_sync.absage_satz(400, {"code": 16, "message": "Invalid State"}, {"syncActive": True}, {"bridge": "busy"})
    assert "(400: 16 Invalid State)" in satz
    assert "Hue Bridge ist belegt" in satz
    assert satz.endswith('Gesendet: {"syncActive": true}')
    # Antwortet die Box ohne Begründung, bleibt es bei der Nummer.
    assert hue_sync.absage_satz(400, None, {"mode": "game"}, {}).startswith("Die Sync Box hat den Befehl abgelehnt (400).")


async def test_a_box_that_refuses_several_values_at_once_gets_them_one_by_one(zwei):
    hub, haus = zwei
    haus[BUERO].mag_nicht = lambda anfrage: {"code": 2, "message": "Invalid Body"} if len(anfrage) > 1 else None
    await hub.integrations.dispatch_command(B, "turn_on", {"input": "input2", "mode": "game"})
    assert haus[BUERO].abgelehnt == [{"syncActive": True, "hdmiSource": "input2", "mode": "game"}]
    assert haus[BUERO].befehle == [{"hdmiSource": "input2"}, {"mode": "game"}]
    zustand = hub.registry.get(B).state
    assert (zustand["state"], zustand["input_key"], zustand["mode"]) == ("on", "input2", "game")


async def test_a_box_that_will_not_start_says_why_instead_of_bad_request(zwei):
    hub, haus = zwei
    haus[BUERO].zustand["hue"] = {"connectionState": "busy", "groups": {"3": {"name": "Büro TV"}}}
    haus[BUERO].mag_nicht = lambda anfrage: {"code": 16, "message": "Invalid State"}
    with pytest.raises(HomePilotError) as gefangen:
        await hub.integrations.dispatch_command(B, "turn_on", {})
    satz = str(gefangen.value)
    assert "16 Invalid State" in satz and "Hue Bridge ist belegt" in satz
    assert 'Gesendet: {"syncActive": true}' in satz
    # Versucht wurde beides: das blosse Starten und der ausdrückliche Modus.
    assert haus[BUERO].abgelehnt == [{"syncActive": True}, {"mode": "video"}]
    # Die andere Box merkt davon nichts.
    assert haus[WOHNZIMMER].befehle == [] and haus[WOHNZIMMER].abgelehnt == []


async def test_both_boxes_are_tiles_with_their_own_names_and_inputs(zwei):
    hub, _ = zwei
    wohn, buero = hub.registry.get(W), hub.registry.get(B)
    assert (wohn.name, buero.name) == ("Sync Box Wohnzimmer", "Sync Box Büro")
    assert wohn.available and buero.available
    assert set(hue_sync.BEFEHLE) <= set(buero.commands)
    assert [e["name"] for e in buero.state["inputs"]] == ["Apple TV", "PlayStation", "HDMI 3", "HDMI 4"]


async def test_input_mode_brightness_and_intensity_can_be_set_and_read_back(zwei):
    hub, haus = zwei
    for befehl, daten in (
        ("select_input", {"input": "input2"}),
        ("set_mode", {"mode": "game"}),
        ("set_brightness", {"brightness": 30}),
        ("set_intensity", {"intensity": "intense"}),
    ):
        await hub.integrations.dispatch_command(B, befehl, daten)
    zustand = hub.registry.get(B).state
    assert zustand["input"] == "PlayStation" and zustand["input_key"] == "input2"
    assert zustand["mode"] == "game" and zustand["state"] == "on"
    assert zustand["brightness"] == 30
    assert zustand["intensity"] == "intense"
    assert haus[BUERO].befehle[-1] == {"game": {"intensity": "intense"}}


async def test_a_box_that_is_off_only_takes_its_own_tile_down(zwei):
    hub, haus = zwei
    haus[BUERO].aus = True
    dienst = hub.integrations.get("hue_sync")
    await asyncio.gather(dienst._refresh(W), dienst._refresh(B))
    assert hub.registry.get(B).available is False
    assert hub.registry.get(W).available is True
    with pytest.raises(HomePilotError, match="nicht erreichbar"):
        await hub.integrations.dispatch_command(B, "turn_on", {})


# ── Koppeln ────────────────────────────────────────────────────────────


@pytest.fixture
async def eine(tmp_path, haus):
    hub = hub_mit(tmp_path)
    await hub.start()
    yield hub, haus, tmp_path
    await hub.stop()


async def test_pairing_waits_for_the_button_then_the_new_box_is_a_tile_at_once(eine):
    hub, haus, tmp_path = eine
    dienst = hub.integrations.get("hue_sync")

    async def knopf_halten() -> None:
        await asyncio.sleep(0.08)
        haus[BUERO].knopf = True

    druck = asyncio.create_task(knopf_halten())
    box = await dienst.koppeln(BUERO, "Sync Box Büro")
    await druck
    assert box == {
        "entity_id": B, "host": BUERO, "name": "Sync Box Büro", "quelle": "app", "erreichbar": True,
        # Die Pappbox meldet keine Bridge - dann steht dort nichts, und kein Rat.
        "bridge": None, "bereich": None, "hinweis": "",
    }
    assert hub.registry.get(B).state["inputs"][0]["name"] == "Apple TV"
    # Der Zugang liegt neben der Datendatei - nicht in der config.yaml.
    gespeichert = json.loads((tmp_path / "hue-sync-token.json").read_text())
    assert gespeichert == {"boxen": [{"host": BUERO, "token": "t-buero", "name": "Sync Box Büro"}]}
    # Und die neue Box lässt sich gleich bedienen.
    await hub.integrations.dispatch_command(B, "set_mode", {"mode": "video"})
    assert haus[BUERO].befehle == [{"mode": "video"}]
    assert haus[WOHNZIMMER].befehle == []


async def test_without_the_button_pairing_gives_up_and_says_what_to_do(eine):
    hub, _, tmp_path = eine
    with pytest.raises(HomePilotError, match="drei Sekunden halten"):
        await hub.integrations.get("hue_sync").koppeln(BUERO)
    assert hub.registry.get(B) is None
    assert not (tmp_path / "hue-sync-token.json").exists()


async def test_pairing_an_address_without_a_box_or_one_already_set_up_is_refused(eine):
    hub, _, _ = eine
    dienst = hub.integrations.get("hue_sync")
    with pytest.raises(HomePilotError, match="antwortet keine Sync Box"):
        await dienst.koppeln("192.168.1.99")
    with pytest.raises(HomePilotError, match="schon eingerichtet"):
        await dienst.koppeln(WOHNZIMMER)


async def test_a_paired_box_survives_a_restart_and_can_be_removed_a_config_box_cannot(tmp_path, haus):
    haus[BUERO].knopf = True
    hub = hub_mit(tmp_path)
    await hub.start()
    await hub.integrations.get("hue_sync").koppeln(BUERO, "Sync Box Büro")
    await hub.stop()

    hub = hub_mit(tmp_path)
    await hub.start()
    try:
        dienst = hub.integrations.get("hue_sync")
        assert [(b["host"], b["quelle"]) for b in dienst.boxen()] == [(WOHNZIMMER, "config"), (BUERO, "app")]
        assert hub.registry.get(B).name == "Sync Box Büro"
        assert await dienst.entfernen(WOHNZIMMER) is False
        assert await dienst.entfernen(BUERO) is True
        assert hub.registry.get(B) is None
        assert json.loads((tmp_path / "hue-sync-token.json").read_text()) == {"boxen": []}
        assert await dienst.entfernen(BUERO) is False
    finally:
        await hub.stop()


async def test_the_integration_starts_without_any_box_so_one_can_be_paired(tmp_path, haus):
    hub = Hub(HubConfig(
        api=ApiConfig(), integrations=[{"integration": "hue_sync"}], data_file=str(tmp_path / "data.json"),
    ))
    await hub.start()
    try:
        assert hub.integrations.get("hue_sync").boxen() == []
    finally:
        await hub.stop()


# ── Die Tür ────────────────────────────────────────────────────────────

USERS = [
    {"name": "Stefan", "role": "besitzer", "token": "t-owner"},
    {"name": "Partnerin", "role": "bewohner", "token": "t-resident"},
]


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_only_who_may_edit_the_configuration_pairs_a_box(tmp_path, haus):
    haus[BUERO].knopf = True
    hub = Hub(HubConfig(
        api=ApiConfig(), users=USERS, data_file=str(tmp_path / "data.json"),
        integrations=[{"integration": "hue_sync", "host": WOHNZIMMER, "access_token": "t-wohn",
                       "pair_timeout": 0.3, "pair_interval": 0.01}],
    ))
    with TestClient(create_app(hub)) as client:
        fremd = client.post("/api/huesync/koppeln", json={"host": BUERO}, headers=auth("t-resident"))
        assert fremd.status_code == 403
        assert client.get("/api/huesync", headers=auth("t-resident")).status_code == 403
        unsinn = client.post("/api/huesync/koppeln", json={"host": "keine adresse!"}, headers=auth("t-owner"))
        assert unsinn.status_code == 400
        gut = client.post("/api/huesync/koppeln", json={"host": BUERO, "name": "Büro"}, headers=auth("t-owner"))
        assert gut.status_code == 200, gut.text
        assert gut.json()["box"]["name"] == "Büro"
        liste = client.get("/api/huesync", headers=auth("t-owner")).json()
        assert liste["geladen"] is True
        assert [b["host"] for b in liste["boxen"]] == [WOHNZIMMER, BUERO]
        # Bedienen darf danach, wer im Haus schalten darf.
        befehl = client.post(f"/api/entities/{B}/command", json={"command": "select_input", "data": {"input": "input2"}},
                             headers=auth("t-resident"))
        assert befehl.status_code == 200, befehl.text
        assert haus[BUERO].befehle == [{"hdmiSource": "input2"}]
        assert client.delete(f"/api/huesync/{WOHNZIMMER}", headers=auth("t-owner")).status_code == 400
        assert client.delete(f"/api/huesync/{BUERO}", headers=auth("t-owner")).json()["boxen"][0]["host"] == WOHNZIMMER


def test_without_the_integration_the_answer_says_how_to_get_it(tmp_path):
    hub = Hub(HubConfig(api=ApiConfig(), users=USERS, integrations=[{"integration": "demo"}]))
    with TestClient(create_app(hub)) as client:
        assert client.get("/api/huesync", headers=auth("t-owner")).json() == {"geladen": False, "boxen": []}
        antwort = client.post("/api/huesync/koppeln", json={"host": BUERO}, headers=auth("t-owner"))
        assert antwort.status_code == 503
        assert "- integration: hue_sync" in antwort.json()["detail"]


async def test_the_check_tool_gets_the_raw_answer_without_other_peoples_access(zwei):
    """Die Ausgabe landet in einem Chat oder einem Protokoll."""
    hub, haus = zwei
    haus[BUERO].zustand["registrations"] = {"1": {"appName": "fremd", "accessToken": "geheim"}}
    haus[BUERO].zustand["device"] = {"name": "Sync Box", "deviceType": "HSB1", "wifi": {"ssid": "Zuhause"}}
    haus[WOHNZIMMER].aus = True
    roh = await hub.integrations.get("hue_sync").roh()
    wohn, buero = roh
    assert wohn["host"] == WOHNZIMMER and "fehler" in wohn
    assert buero["execution"]["hdmiSource"] == "input1"
    assert buero["device"] == {"name": "Sync Box", "deviceType": "HSB1"}
    assert "registrations" not in buero and "geheim" not in json.dumps(roh)


def test_the_check_tool_says_bridge_area_and_the_likely_reason():
    from homepilot import synccheck

    box = {"name": "Sync Box Büro", "host": BUERO, **antwort_der_box(hueTarget="groups/3")}
    box["hue"] = {"connectionState": "busy", "groups": {"3": {"name": "Büro TV"}}}
    text = "\n".join(synccheck.zeilen(box))
    assert "Sync Box Büro (192.168.1.26)" in text
    assert "Bridge:     busy" in text and "Bereich:    Büro TV (von 1)" in text
    assert "input4: HDMI 4 (nichts angeschlossen)" in text
    assert "→ Die Hue Bridge ist belegt" in text
    # Eine Box, die aus ist, bekommt eine Zeile statt eines Absturzes.
    assert synccheck.zeilen({"name": "x", "host": "y", "fehler": "niemand da"})[1] == "  nicht erreichbar: niemand da"


# ── Feierabend: kein Bild mehr ─────────────────────────────────────────
#
# «Wenn ich die PlayStation in Standby mache oder den Beamer, schalten sich
# die Philips-Hue-Lichter nicht aus.»


def test_the_state_says_whether_a_picture_comes_in_and_whether_the_screen_takes_it():
    payload = antwort_der_box()
    payload["hdmi"]["output"] = {"name": "Beamer", "status": "linked"}
    zustand = hue_sync.parse_state(payload)
    assert (zustand["signal"], zustand["display"]) == (True, True)
    assert hue_sync.ohne_bild(zustand) is None
    payload["hdmi"]["input1"]["status"] = "plugged"
    assert hue_sync.ohne_bild(hue_sync.parse_state(payload)) == "am Eingang kommt kein Bild mehr"
    payload["hdmi"]["output"]["status"] = "plugged"
    assert hue_sync.ohne_bild(hue_sync.parse_state(payload)) == "der Bildschirm ist aus"
    # Eine Box, die dazu nichts sagt: kein Urteil - lieber einmal zu wenig ausschalten.
    ohne = antwort_der_box()
    ohne["hdmi"]["input1"].pop("status")
    assert hue_sync.parse_state(ohne)["signal"] is None and hue_sync.ohne_bild(hue_sync.parse_state(ohne)) is None


def test_ending_the_light_show_is_the_default_and_lamps_off_a_choice():
    assert hue_sync.auto_aus_lesen(None) == "beenden"
    assert hue_sync.auto_aus_lesen("LICHT") == "licht"
    assert hue_sync.auto_aus_lesen("alles aus") == "beenden"


async def abfragen(hub: Hub, kennung: str, mal: int = 1) -> None:
    for _ in range(mal):
        await hub.integrations.get("hue_sync")._refresh(kennung)


async def test_when_the_console_goes_to_standby_the_light_show_ends_by_itself(zwei):
    hub, haus = zwei
    await hub.integrations.dispatch_command(B, "turn_on", {})
    await abfragen(hub, B)
    haus[BUERO].befehle.clear()
    # Die PlayStation geht in den Standby: Am Eingang steckt sie noch, liefert aber kein Bild.
    haus[BUERO].zustand["hdmi"]["input1"]["status"] = "plugged"
    await abfragen(hub, B)
    # Einmal ist keinmal - ein Wechsel der Auflösung sieht genauso aus.
    assert haus[BUERO].befehle == []
    await abfragen(hub, B)
    assert haus[BUERO].befehle == [{"syncActive": False}]
    assert hub.registry.get(B).state["state"] == "off"
    # Die andere Box läuft weiter, als wäre nichts.
    assert haus[WOHNZIMMER].befehle == []


async def test_a_picture_that_only_flickers_does_not_end_the_evening(zwei):
    hub, haus = zwei
    await hub.integrations.dispatch_command(B, "turn_on", {})
    await abfragen(hub, B)
    haus[BUERO].befehle.clear()
    haus[BUERO].zustand["hdmi"]["input1"]["status"] = "plugged"
    await abfragen(hub, B)
    haus[BUERO].zustand["hdmi"]["input1"]["status"] = "linked"
    await abfragen(hub, B, 3)
    assert haus[BUERO].befehle == []
    assert hub.registry.get(B).state["state"] == "on"


async def test_a_light_show_started_before_the_console_is_not_cut_off_again(zwei):
    """Nur ein beobachteter Wechsel zählt: mit Bild gelaufen, dann ohne."""
    hub, haus = zwei
    haus[BUERO].zustand["hdmi"]["input1"]["status"] = "plugged"
    await hub.integrations.dispatch_command(B, "turn_on", {})
    haus[BUERO].befehle.clear()
    await abfragen(hub, B, 4)
    assert haus[BUERO].befehle == []


async def test_a_projector_in_standby_ends_the_light_show_too(zwei):
    hub, haus = zwei
    haus[BUERO].zustand["hdmi"]["output"] = {"name": "Beamer", "status": "linked"}
    await hub.integrations.dispatch_command(B, "turn_on", {})
    await abfragen(hub, B)
    haus[BUERO].befehle.clear()
    haus[BUERO].zustand["hdmi"]["output"]["status"] = "plugged"
    await abfragen(hub, B, 2)
    assert haus[BUERO].befehle == [{"syncActive": False}]


async def test_with_lamps_chosen_the_hue_lamps_of_the_room_go_off_and_nothing_else(zwei, monkeypatch):
    hub, haus = zwei
    await hub.registry.set_room(B, "Büro")

    async def lampe(kennung: str, integration: str, zimmer: str, an: bool = True) -> None:
        await hub.registry.add(Entity(
            id=kennung, kind=EntityKind.LIGHT, name=kennung, integration=integration,
            state={"state": "on" if an else "off"}, commands=["turn_on", "turn_off"],
        ))
        await hub.registry.set_room(kennung, zimmer)

    await lampe("hue.play_links", "hue", "Büro")
    await lampe("hue.play_aus", "hue", "Büro", an=False)
    await lampe("hue.stube", "hue", "Wohnzimmer")
    await lampe("zigbee.schreibtisch", "zigbee2mqtt", "Büro")
    geschaltet: list[tuple[str, str]] = []
    echt = hub.integrations.dispatch_command

    async def mitschreiben(entity_id: str, command: str, data: Any = None) -> Any:
        if entity_id.startswith("hue_sync."):
            return await echt(entity_id, command, data)
        geschaltet.append((entity_id, command))
        return None

    monkeypatch.setattr(hub.integrations, "dispatch_command", mitschreiben)
    await hub.integrations.dispatch_command(B, "set_auto_off", {"mode": "licht"})
    assert hub.registry.get(B).state["auto_off"] == "licht"
    await hub.integrations.dispatch_command(B, "turn_on", {})
    await abfragen(hub, B)
    haus[BUERO].zustand["hdmi"]["input1"]["status"] = "plugged"
    await abfragen(hub, B, 2)
    # Nur die Hue-Lampe im Büro, die an war: nicht die im Wohnzimmer, nicht
    # die Schreibtischlampe an der Steckdose, und was aus ist, bleibt aus.
    assert geschaltet == [("hue.play_links", "turn_off")]


async def test_who_chose_nothing_keeps_the_light_show_and_the_choice_survives_a_poll(zwei):
    hub, haus = zwei
    await hub.integrations.dispatch_command(B, "set_auto_off", {"mode": "nichts"})
    await hub.integrations.dispatch_command(B, "turn_on", {})
    await abfragen(hub, B)
    haus[BUERO].befehle.clear()
    haus[BUERO].zustand["hdmi"]["input1"]["status"] = "plugged"
    await abfragen(hub, B, 3)
    assert haus[BUERO].befehle == []
    assert hub.registry.get(B).state["auto_off"] == "nichts"
    # Die Wahl gilt je Box - die im Wohnzimmer hat die Vorgabe.
    await abfragen(hub, W)
    assert hub.registry.get(W).state["auto_off"] == "beenden"
    with pytest.raises(HomePilotError, match="nichts, beenden, licht"):
        await hub.integrations.dispatch_command(B, "set_auto_off", {"mode": "irgendwas"})


# ── Zwei Boxen, eine Bridge ───────────────────────────────────────────
#
# Gemeldet aus dem Haus: «Die Sync Box hat den Befehl abgelehnt (400: 16
# Invalid State). Die Hue Bridge ist belegt.» Eine Bridge führt nur ein
# Lichtspiel aufs Mal, und der Hub führt beide Boxen.


def eine_bridge(haus, hub, wohnzimmer_bild: str):
    """Das Wohnzimmer spielt und hält die Bridge; das Büro will auch."""
    hub.integrations.get("hue_sync")._uebernahme_pause = 0.0
    wohn, buero = haus[WOHNZIMMER], haus[BUERO]
    wohn.zustand["execution"].update(syncActive=True, mode="video")
    wohn.zustand["hdmi"]["input1"]["status"] = wohnzimmer_bild
    wohn.zustand["hue"] = {"connectionState": "streaming", "bridgeUniqueId": "br-1", "groups": {"1": {"name": "TV"}}}
    buero.zustand["hue"] = {"connectionState": "busy", "bridgeUniqueId": "br-1", "groups": {"3": {"name": "Büro"}}}

    def belegt(anfrage):
        if wohn.zustand["execution"]["syncActive"]:
            return {"code": 16, "message": "Invalid State"}
        buero.zustand["hue"]["connectionState"] = "connected"
        return None

    buero.mag_nicht = belegt


async def test_a_box_whose_bridge_is_held_names_the_other_box_before_anyone_presses_start(zwei):
    hub, haus = zwei
    eine_bridge(haus, hub, "linked")
    await hub.integrations.get("hue_sync")._refresh(W)
    await hub.integrations.get("hue_sync")._refresh(B)
    assert hub.registry.get(B).state["busy_by"] == ["Sync Box Wohnzimmer"]
    assert hub.registry.get(W).state["busy_by"] == []


async def test_a_light_show_running_without_a_picture_gives_way_to_the_box_that_wants_to_start(zwei):
    hub, haus = zwei
    eine_bridge(haus, hub, "plugged")
    await hub.integrations.get("hue_sync")._refresh(W)
    await hub.integrations.dispatch_command(B, "turn_on", {})
    assert haus[WOHNZIMMER].befehle == [{"syncActive": False}]
    assert hub.registry.get(W).state["state"] == "off"
    assert hub.registry.get(B).state["state"] == "on"


async def test_a_light_show_with_a_picture_is_not_ended_unasked(zwei):
    hub, haus = zwei
    eine_bridge(haus, hub, "linked")
    await hub.integrations.get("hue_sync")._refresh(W)
    with pytest.raises(HomePilotError, match="«Sync Box Wohnzimmer» spielt gerade"):
        await hub.integrations.dispatch_command(B, "turn_on", {})
    # Im Wohnzimmer läuft ein Film - der bleibt.
    assert haus[WOHNZIMMER].befehle == [] and hub.registry.get(W).state["state"] == "on"


async def test_taking_over_ends_the_other_light_show_and_starts_this_one(zwei):
    hub, haus = zwei
    eine_bridge(haus, hub, "linked")
    await hub.integrations.get("hue_sync")._refresh(W)
    await hub.integrations.dispatch_command(B, "take_over", {"mode": "game"})
    assert haus[WOHNZIMMER].befehle == [{"syncActive": False}]
    assert haus[BUERO].befehle == [{"syncActive": True, "mode": "game"}]
    assert hub.registry.get(B).state["state"] == "on" and hub.registry.get(W).state["state"] == "off"


async def test_a_bridge_held_by_something_outside_the_hub_is_named_as_such(zwei):
    hub, haus = zwei
    hub.integrations.get("hue_sync")._uebernahme_pause = 0.0
    haus[BUERO].zustand["hue"] = {"connectionState": "busy", "groups": {"3": {"name": "Büro"}}}
    haus[BUERO].mag_nicht = lambda anfrage: {"code": 16, "message": "Invalid State"}
    with pytest.raises(HomePilotError, match="keine der Sync Boxen im Hub spielt gerade"):
        await hub.integrations.dispatch_command(B, "take_over", {})
    assert haus[WOHNZIMMER].befehle == []
