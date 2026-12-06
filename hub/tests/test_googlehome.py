"""Google Home: die Übersetzung zwischen Googles Schema und dem Haus."""

import asyncio

from homepilot.core import googlehome as gh

LICHT = {
    "id": "hue.arbeitslicht", "kind": "light", "name": "Arbeitslicht", "rooms": ["Büro"],
    "commands": ["turn_on", "turn_off", "set_brightness", "set_color"],
    "state": {"state": "on", "brightness": 80, "color": "#ff8800"}, "available": True,
}
STORE = {
    "id": "hm.store", "kind": "cover", "name": "Store Büro", "room": "Büro",
    "commands": ["open", "close", "set_position"], "state": {"position": 40}, "available": True,
}
STORE_EINFACH = {**STORE, "id": "hm.markise", "commands": ["open", "close"]}
FUEHLER = {
    "id": "z.klima", "kind": "sensor", "name": "Klima Büro", "room": "Büro",
    "commands": [], "state": {"temperature": 21.44}, "available": True,
}
SCHLOSS = {"id": "nuki.tuer", "kind": "lock", "name": "Haustür", "commands": ["unlock"], "state": {}}
SAUGER = {"id": "r.sauger", "kind": "vacuum", "name": "Sauger", "commands": ["start"], "state": {}}
SZENE = {"id": "homeoffice", "name": "Homeoffice", "room": "Büro"}


class Probehaus:
    """Ein Haus, das nur mitschreibt, was es tun sollte."""

    def __init__(self, geraete, szenen=()):
        self._geraete = list(geraete)
        self._szenen = list(szenen)
        self.getan: list[tuple] = []
        self.scheitert: set[str] = set()

    def geraete(self):
        return self._geraete

    def szenen(self):
        return self._szenen

    async def befehl(self, entity_id, command, data):
        if entity_id in self.scheitert:
            raise RuntimeError("antwortet nicht")
        self.getan.append((entity_id, command, data))
        return {"state": "on" if command == "turn_on" else "off", "brightness": data.get("brightness", 80)}

    async def szene(self, scene_id):
        self.getan.append(("szene", scene_id))


def frage(absicht: str, nutzlast: dict | None = None) -> dict:
    eingabe = {"intent": f"action.devices.{absicht}"}
    if nutzlast is not None:
        eingabe["payload"] = nutzlast
    return {"requestId": "r-1", "inputs": [eingabe]}


def erfuellen(haus, anfrage):
    return asyncio.run(gh.erfuellen(anfrage, haus, "homepilot-Stefan"))


def test_a_light_brings_exactly_the_traits_it_can_do():
    geraet = gh.geraet_fuer_google(LICHT)
    assert geraet["type"] == "action.devices.types.LIGHT"
    assert geraet["traits"] == [
        "action.devices.traits.OnOff",
        "action.devices.traits.Brightness",
        "action.devices.traits.ColorSetting",
    ]
    assert geraet["roomHint"] == "Büro" and geraet["willReportState"] is False


def test_a_socket_with_a_lamp_plugged_in_goes_to_google_as_a_light():
    steckdose = {"id": "z.dose", "kind": "switch", "name": "Stehlampe", "commands": ["turn_on", "turn_off"]}
    assert gh.geraet_fuer_google(steckdose)["type"].endswith("OUTLET")
    assert gh.geraet_fuer_google({**steckdose, "device_art": "light"})["type"].endswith("LIGHT")


def test_locks_alarm_and_what_has_no_honest_google_form_stay_at_home():
    assert gh.geraet_fuer_google(SCHLOSS) is None
    assert gh.geraet_fuer_google({**SCHLOSS, "kind": "alarm"}) is None
    assert gh.geraet_fuer_google(SAUGER) is None


def test_sync_lists_devices_and_scenes_under_the_linked_user():
    absicht, antwort = erfuellen(Probehaus([LICHT, SCHLOSS, STORE], [SZENE]), frage("SYNC"))
    assert absicht == "SYNC" and antwort["requestId"] == "r-1"
    assert antwort["payload"]["agentUserId"] == "homepilot-Stefan"
    assert [g["id"] for g in antwort["payload"]["devices"]] == ["hm.store", "hue.arbeitslicht", "szene:homeoffice"]
    szene = antwort["payload"]["devices"][-1]
    assert szene["type"].endswith("SCENE") and szene["attributes"] == {"sceneReversible": False}


def test_query_reports_the_state_in_googles_fields():
    haus = Probehaus([LICHT, STORE, FUEHLER], [SZENE])
    _, antwort = erfuellen(haus, frage("QUERY", {"devices": [
        {"id": "hue.arbeitslicht"}, {"id": "hm.store"}, {"id": "z.klima"},
        {"id": "szene:homeoffice"}, {"id": "gibt.esnicht"},
    ]}))
    geraete = antwort["payload"]["devices"]
    assert geraete["hue.arbeitslicht"] == {
        "online": True, "status": "SUCCESS", "on": True, "brightness": 80,
        "color": {"spectrumRgb": 0xFF8800},
    }
    assert geraete["hm.store"]["openPercent"] == 40
    assert geraete["z.klima"]["temperatureAmbientCelsius"] == 21.4
    assert geraete["szene:homeoffice"]["status"] == "SUCCESS"
    assert geraete["gibt.esnicht"]["errorCode"] == "deviceNotFound"


def test_an_unreachable_device_is_offline_for_google_too():
    assert gh.zustand_fuer_google({**LICHT, "available": False}) == {"online": False, "status": "OFFLINE"}


def test_execute_translates_googles_commands_and_reports_the_new_state():
    haus = Probehaus([LICHT, STORE])
    _, antwort = erfuellen(haus, frage("EXECUTE", {"commands": [
        {"devices": [{"id": "hue.arbeitslicht"}], "execution": [
            {"command": "action.devices.commands.OnOff", "params": {"on": False}}]},
        {"devices": [{"id": "hue.arbeitslicht"}], "execution": [
            {"command": "action.devices.commands.ColorAbsolute", "params": {"color": {"spectrumRGB": 255}}}]},
        {"devices": [{"id": "hm.store"}], "execution": [
            {"command": "action.devices.commands.OpenClose", "params": {"openPercent": 30}}]},
    ]}))
    assert haus.getan == [
        ("hue.arbeitslicht", "turn_off", {}),
        ("hue.arbeitslicht", "set_color", {"color": "#0000ff"}),
        ("hm.store", "set_position", {"position": 30}),
    ]
    erste = antwort["payload"]["commands"][0]
    assert erste["ids"] == ["hue.arbeitslicht"] and erste["status"] == "SUCCESS"
    assert erste["states"]["on"] is False and erste["states"]["online"] is True


def test_a_blind_that_only_knows_open_and_close_takes_half_as_the_line():
    assert gh.befehl_uebersetzen(STORE_EINFACH, "action.devices.commands.OpenClose", {"openPercent": 70}) == ("open", {})
    assert gh.befehl_uebersetzen(STORE_EINFACH, "action.devices.commands.OpenClose", {"openPercent": 20}) == ("close", {})
    assert gh.geraet_fuer_google(STORE_EINFACH)["attributes"] == {"discreteOnlyOpenClose": True}


def test_activating_a_scene_runs_it_and_taking_it_back_is_refused():
    haus = Probehaus([], [SZENE])
    szene = {"devices": [{"id": "szene:homeoffice"}]}
    an = {"command": "action.devices.commands.ActivateScene", "params": {"deactivate": False}}
    _, antwort = erfuellen(haus, frage("EXECUTE", {"commands": [{**szene, "execution": [an]}]}))
    assert haus.getan == [("szene", "homeoffice")]
    assert antwort["payload"]["commands"][0]["status"] == "SUCCESS"
    zurueck = {**an, "params": {"deactivate": True}}
    _, antwort = erfuellen(haus, frage("EXECUTE", {"commands": [{**szene, "execution": [zurueck]}]}))
    assert antwort["payload"]["commands"][0]["errorCode"] == "functionNotSupported"


def test_one_failing_device_does_not_take_the_others_down():
    haus = Probehaus([LICHT, {**LICHT, "id": "hue.zweites"}, SCHLOSS])
    haus.scheitert.add("hue.zweites")
    an = [{"command": "action.devices.commands.OnOff", "params": {"on": True}}]
    _, antwort = erfuellen(haus, frage("EXECUTE", {"commands": [{
        "devices": [{"id": "hue.arbeitslicht"}, {"id": "hue.zweites"}, {"id": "nuki.tuer"}],
        "execution": an,
    }]}))
    nach_id = {e["ids"][0]: e for e in antwort["payload"]["commands"]}
    assert nach_id["hue.arbeitslicht"]["status"] == "SUCCESS"
    assert nach_id["hue.zweites"]["errorCode"] == "hardError"
    # Das Schloss hat Google nie bekommen - also gibt es das für Google nicht.
    assert nach_id["nuki.tuer"]["errorCode"] == "deviceNotFound"


def test_a_command_the_device_cannot_do_is_named_as_such():
    haus = Probehaus([{**LICHT, "commands": ["turn_on", "turn_off"]}])
    hell = [{"command": "action.devices.commands.BrightnessAbsolute", "params": {"brightness": 5}}]
    _, antwort = erfuellen(haus, frage("EXECUTE", {"commands": [
        {"devices": [{"id": "hue.arbeitslicht"}], "execution": hell}]}))
    assert antwort["payload"]["commands"][0]["errorCode"] == "functionNotSupported"
    assert haus.getan == []


def test_the_redirect_only_goes_to_googles_address_for_our_project():
    assert gh.umleitung_erlaubt("https://oauth-redirect.googleusercontent.com/r/mein-projekt", "mein-projekt")
    assert gh.umleitung_erlaubt("https://oauth-redirect-sandbox.googleusercontent.com/r/mein-projekt", "mein-projekt")
    assert not gh.umleitung_erlaubt("https://oauth-redirect.googleusercontent.com/r/fremdes", "mein-projekt")
    assert not gh.umleitung_erlaubt("https://boese.example/r/mein-projekt", "mein-projekt")
    assert not gh.umleitung_erlaubt("https://oauth-redirect.googleusercontent.com/r/", "")


def test_a_sensor_whose_state_is_the_number_is_a_temperature_sensor_too():
    fuehler = {"id": "d.temp", "kind": "sensor", "name": "Temperatur", "state": {"state": 21.5, "unit": "°C"}}
    assert gh.geraet_fuer_google(fuehler)["type"].endswith("SENSOR")
    assert gh.zustand_fuer_google(fuehler)["temperatureAmbientCelsius"] == 21.5
    # Ein Fühler, der Helligkeit misst, ist keiner für Google.
    assert gh.geraet_fuer_google({**fuehler, "state": {"state": 300, "unit": "lx"}}) is None


def test_switching_off_everything_in_a_room_does_not_break_on_the_blind():
    haus = Probehaus([STORE])
    aus = [{"command": "action.devices.commands.OnOff", "params": {"on": False}}]
    _, antwort = erfuellen(haus, frage("EXECUTE", {"commands": [{"devices": [{"id": "hm.store"}], "execution": aus}]}))
    assert antwort["payload"]["commands"][0]["errorCode"] == "functionNotSupported"
    assert haus.getan == []
