"""Zwei Hue Bridges, eine Instanz – ohne echte Bridge.

Aus dem Haus: Eine Bridge führt nur ein Lichtspiel aufs Mal. Mit einer
Sync Box im Wohnzimmer und einer im Büro kam eine zweite Bridge dazu.
Geprüft wird, was dabei schiefgehen kann: dass ein Befehl an die falsche
Bridge geht, dass die Szenen der einen die der anderen verdrängen, und
dass der Ausfall der einen das ganze Haus als «nicht erreichbar» zeigt.
"""

from typing import Any

from homepilot.core.config import ApiConfig, HubConfig
from homepilot.core.hub import Hub
from homepilot.integrations.hue import HueIntegration, bruecken_lesen


def test_every_bridge_of_the_config_is_read_once():
    erste = {"integration": "hue", "host": "10.0.0.2", "app_key": "a"}
    zweite = {"integration": "hue", "host": "10.0.0.3", "app_key": "b"}
    alle = [erste, {"integration": "mqtt", "host": "10.0.0.9"}, zweite]
    soll = [{"host": "10.0.0.2", "app_key": "a"}, {"host": "10.0.0.3", "app_key": "b"}]
    # Egal, welche der beiden Instanzen fragt: Beide sehen beide Bridges.
    assert bruecken_lesen(erste, alle) == soll
    assert bruecken_lesen(zweite, alle) == soll


def test_bridges_may_also_stand_under_one_entry_and_broken_ones_fall_out():
    eintrag = {
        "integration": "hue",
        "host": "10.0.0.2",
        "app_key": "a",
        "bridges": [
            {"host": "10.0.0.3", "app_key": "b"},
            {"host": "10.0.0.2", "app_key": "nochmal"},  # dieselbe Adresse
            {"host": "10.0.0.4"},  # ohne Schlüssel
            "unsinn",
        ],
    }
    assert bruecken_lesen(eintrag, None) == [
        {"host": "10.0.0.2", "app_key": "a"},
        {"host": "10.0.0.3", "app_key": "b"},
    ]
    assert bruecken_lesen({"integration": "hue"}, []) == []


class Antwort:
    def __init__(self, sitzung: "Sitzung") -> None:
        self._sitzung = sitzung

    async def __aenter__(self) -> "Antwort":
        if self._sitzung.tot:
            raise ConnectionError("Bridge weg")
        return self

    async def __aexit__(self, *_: Any) -> None:
        return None

    def raise_for_status(self) -> None:
        return None


class Sitzung:
    """Merkt sich, was an diese Bridge ging."""

    def __init__(self) -> None:
        self.gesendet: list[tuple[str, dict[str, Any]]] = []
        self.tot = False

    def put(self, adresse: str, json: dict[str, Any], **_: Any) -> Antwort:
        self.gesendet.append((adresse, json))
        return Antwort(self)


async def _zwei_bruecken() -> tuple[Hub, HueIntegration, Sitzung, Sitzung]:
    hub = Hub(HubConfig(api=ApiConfig(), integrations=[], automations=[], rooms={}))
    await hub.start()
    hue = HueIntegration(hub, {"host": "10.0.0.2", "app_key": "a"})
    wohnen, buero = Sitzung(), Sitzung()
    hue._bruecken = [
        {"host": "10.0.0.2", "base": "https://10.0.0.2", "session": wohnen, "scenes": []},
        {"host": "10.0.0.3", "base": "https://10.0.0.3", "session": buero, "scenes": []},
    ]
    hue._heimat = {}
    hue._scenes = []
    licht = {"on": {"on": False}, "dimming": {"brightness": 50}}
    await hue._apply_light({"id": "sofa", "metadata": {"name": "Sofa"}, **licht}, hue._bruecken[0])
    await hue._apply_light({"id": "pult", "metadata": {"name": "Pult"}, **licht}, hue._bruecken[1])
    return hub, hue, wohnen, buero


async def test_a_command_goes_to_the_bridge_the_lamp_hangs_on():
    hub, hue, wohnen, buero = await _zwei_bruecken()
    try:
        await hue.handle_command(hub.registry.get("hue.pult"), "turn_on", {})
        await hue.handle_command(hub.registry.get("hue.sofa"), "turn_off", {})
        assert [adresse for adresse, _ in buero.gesendet] == ["https://10.0.0.3/clip/v2/resource/light/pult"]
        assert [adresse for adresse, _ in wohnen.gesendet] == ["https://10.0.0.2/clip/v2/resource/light/sofa"]
        assert hub.registry.get("hue.pult").state["state"] == "on"
    finally:
        await hub.stop()


async def test_a_scene_is_recalled_on_its_own_bridge_and_both_lists_stay():
    hub, hue, wohnen, buero = await _zwei_bruecken()

    def szene(kennung: str, name: str) -> dict[str, Any]:
        return {"data": [{"id": kennung, "metadata": {"name": name}, "status": {"active": "inactive"}}]}

    async def holen(resource: str, bruecke: dict[str, Any] | None = None) -> dict[str, Any]:
        if resource != "scene":
            return {"data": []}
        return szene("s-buero", "Zocken") if bruecke is hue._bruecken[1] else szene("s-wohnen", "Kino")

    hue._get = holen  # type: ignore[method-assign]
    try:
        await hue._load_scenes(hue._bruecken[0])
        await hue._load_scenes(hue._bruecken[1])
        # Das Nachladen der einen Bridge räumt die Szenen der anderen nicht weg.
        await hue._load_scenes(hue._bruecken[0])
        assert hub.registry.get("hue.scene_s-wohnen") is not None
        assert hub.registry.get("hue.scene_s-buero") is not None
        await hue.handle_command(hub.registry.get("hue.scene_s-buero"), "activate", {})
        assert buero.gesendet[-1][0] == "https://10.0.0.3/clip/v2/resource/scene/s-buero"
        assert wohnen.gesendet == []
    finally:
        await hub.stop()


async def test_one_silent_bridge_does_not_take_the_other_rooms_with_it():
    hub, hue, wohnen, buero = await _zwei_bruecken()

    async def holen(resource: str, bruecke: dict[str, Any] | None = None) -> dict[str, Any]:
        if bruecke is hue._bruecken[1]:
            raise ConnectionError("Bridge weg")
        return {"data": []}

    hue._get = holen  # type: ignore[method-assign]
    try:
        await hue._refresh()
        assert hub.registry.get("hue.pult").available is False
        assert hub.registry.get("hue.sofa").available is True
    finally:
        await hub.stop()

