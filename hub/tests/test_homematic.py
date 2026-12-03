import asyncio
import logging
import xmlrpc.client

import pytest

from homepilot.integrations import homematic
from homepilot.integrations.homematic import (
    HomematicIntegration,
    command_error,
    command_to_value,
    describe_channels,
    group_by_device,
    is_timeout,
    power_to_state,
    press_to_state,
    switch_channel,
    value_to_state,
)


def test_value_to_state_switch():
    assert value_to_state(True, "STATE", False) == {"state": "on"}
    assert value_to_state(False, "STATE", False) == {"state": "off"}


def test_value_to_state_dimmer():
    # Homematic liefert 0…1, die App erwartet Prozent.
    assert value_to_state(0.5, "LEVEL", True) == {"state": "on", "brightness": 50}
    assert value_to_state(0.0, "LEVEL", True) == {"state": "off", "brightness": 0}
    assert value_to_state(1.0, "LEVEL", True) == {"state": "on", "brightness": 100}


def test_value_to_state_sensor():
    assert value_to_state(21.5, "ACTUAL_TEMPERATURE", False) == {"state": 21.5}


def test_command_to_value_switch():
    assert command_to_value("turn_on", {}, False, {}) == ("STATE", True)
    assert command_to_value("turn_off", {}, False, {}) == ("STATE", False)


def test_toggle_uses_current_state():
    assert command_to_value("toggle", {}, False, {"state": "on"}) == ("STATE", False)
    assert command_to_value("toggle", {}, False, {"state": "off"}) == ("STATE", True)


def test_command_to_value_dimmer():
    assert command_to_value("set_brightness", {"brightness": 80}, True, {}) == (
        "LEVEL",
        0.8,
    )
    assert command_to_value("turn_off", {}, True, {}) == ("LEVEL", 0.0)
    # Ohne Angabe die zuletzt bekannte Helligkeit wiederherstellen.
    assert command_to_value("turn_on", {}, True, {"brightness": 40}) == ("LEVEL", 0.4)


def test_brightness_is_clamped():
    assert command_to_value("set_brightness", {"brightness": 500}, True, {}) == (
        "LEVEL",
        1.0,
    )
    assert command_to_value("set_brightness", {"brightness": -20}, True, {}) == (
        "LEVEL",
        0.0,
    )


def test_unsupported_command_raises():
    with pytest.raises(ValueError):
        command_to_value("set_brightness", {}, False, {})


def test_power_to_state():
    assert power_to_state(1451.25) == {"power": 1451.2}
    assert power_to_state("0.4") == {"power": 0.4}
    # Unlesbare Werte dürfen das bisherige Attribut nicht überschreiben.
    assert power_to_state(None) == {}
    assert power_to_state("") == {}


class _FakeCCU:
    """Ersetzt die XML-RPC-Aufrufe, merkt sich aber, was gefragt wurde."""

    def __init__(self, values: dict[tuple[str, str], object]) -> None:
        self.values = values
        self.calls: list[tuple[str, tuple, int]] = []

    async def call(self, method: str, *args, port: int = 0):
        self.calls.append((method, args, port))
        if method == "listDevices":
            return [
                {"ADDRESS": address, "TYPE": "HmIP-PSM", "PARENT": address.split(":")[0]}
                for address, _ in self.values
            ]
        if method == "getValue":
            return self.values[(args[0], args[1])]
        return ""


async def _setup(hub, ccu: _FakeCCU, devices: list[dict]) -> HomematicIntegration:
    integration = HomematicIntegration(
        hub,
        {
            "integration": "homematic",
            "host": "127.0.0.1",
            "port": 2001,
            "callback_port": 0,  # ohne Callback-Server, rein lesend
            "devices": devices,
        },
    )
    integration._call = ccu.call  # type: ignore[method-assign]
    await integration.setup()
    return integration


async def test_measuring_socket_reports_watts(hub):
    """Schalt-Messsteckdose: Schaltkanal und Messkanal ergeben eine Kachel."""
    ccu = _FakeCCU(
        {
            ("0001D3C99C6A2B:3", "STATE"): True,
            ("0001D3C99C6A2B:6", "POWER"): 1450.0,
        }
    )
    integration = await _setup(
        hub,
        ccu,
        [
            {
                "address": "0001D3C99C6A2B:3",
                "port": 2010,
                "name": "Tumbler",
                "kind": "switch",
                "power_address": "0001D3C99C6A2B:6",
            }
        ],
    )
    try:
        entity = hub.registry.get("homematic.0001D3C99C6A2B_3")
        assert entity is not None
        assert entity.state["state"] == "on"
        assert entity.state["power"] == 1450.0
        # Homematic-IP-Geräte müssen über ihren eigenen Port abgefragt werden.
        assert {port for method, _, port in ccu.calls if method == "getValue"} == {2010}
    finally:
        await integration.teardown()


async def test_power_events_update_the_same_entity(hub):
    ccu = _FakeCCU(
        {
            ("0001D3C99C6A2B:3", "STATE"): True,
            ("0001D3C99C6A2B:6", "POWER"): 1450.0,
        }
    )
    integration = await _setup(
        hub,
        ccu,
        [
            {
                "address": "0001D3C99C6A2B:3",
                "port": 2010,
                "name": "Tumbler",
                "kind": "switch",
                "power_address": "0001D3C99C6A2B:6",
            }
        ],
    )
    try:
        entity_id = "homematic.0001D3C99C6A2B_3"
        assert integration._by_power[("0001D3C99C6A2B:6", "POWER")] == entity_id
        await hub.registry.update_state(entity_id, power_to_state(3.2))
        entity = hub.registry.get(entity_id)
        # Der Schaltzustand bleibt erhalten, nur die Leistung fällt.
        assert entity is not None
        assert entity.state["state"] == "on"
        assert entity.state["power"] == 3.2
    finally:
        await integration.teardown()


async def test_devices_without_port_use_the_default(hub):
    ccu = _FakeCCU({("ABC1234567:1", "STATE"): False})
    integration = await _setup(
        hub, ccu, [{"address": "ABC1234567:1", "name": "Licht Küche", "kind": "switch"}]
    )
    try:
        assert {port for method, _, port in ccu.calls if method == "getValue"} == {2001}
    finally:
        await integration.teardown()


# Kanalliste einer HmIP-Schalt-Messsteckdose, wie die CCU sie meldet.
PSM_CHANNELS = {
    "001015699EA263:0": "MAINTENANCE",
    "001015699EA263:2": "SWITCH_TRANSMITTER",
    "001015699EA263:3": "SWITCH_VIRTUAL_RECEIVER",
    "001015699EA263:4": "SWITCH_VIRTUAL_RECEIVER",
    "001015699EA263:5": "SWITCH_VIRTUAL_RECEIVER",
    "001015699EA263:6": "ENERGIE_METER_TRANSMITTER",
}


def test_switch_channel_redirects_measuring_channel():
    # Der Messkanal kann nicht schalten – der kleinste Schaltkanal gewinnt.
    assert switch_channel("001015699EA263:6", PSM_CHANNELS) == "001015699EA263:3"
    # Auch der Sendekanal ist keiner zum Schalten.
    assert switch_channel("001015699EA263:2", PSM_CHANNELS) == "001015699EA263:3"


def test_switch_channel_leaves_working_channels_alone():
    assert switch_channel("001015699EA263:3", PSM_CHANNELS) is None
    # Unbekannte Adressen fasst der Hub nicht an.
    assert switch_channel("ABC:1", PSM_CHANNELS) is None


def test_switch_channel_without_any_switch_channel():
    only_sensor = {"XYZ:1": "ENERGIE_METER_TRANSMITTER"}
    assert switch_channel("XYZ:1", only_sensor) is None


def test_command_error_explains_fault_minus_five():
    fault = xmlrpc.client.Fault(-5, "Invalid parameter or value")
    message = command_error("001015699EA263:6", "STATE", fault)
    assert "001015699EA263:6" in message
    assert "STATE" in message
    # Der Hinweis auf den Schaltkanal ist der eigentliche Nutzen.
    assert ":3" in message


def test_command_error_passes_other_faults_through():
    fault = xmlrpc.client.Fault(-1, "Zugriff verweigert")
    assert "Zugriff verweigert" in command_error("A:1", "STATE", fault)


def test_is_timeout_recognises_the_ccu_wording():
    assert is_timeout(xmlrpc.client.Fault(-1, "Generic error (TIMEOUT)"))
    assert is_timeout(xmlrpc.client.Fault(-1, "timeout"))
    assert not is_timeout(xmlrpc.client.Fault(-5, "Invalid parameter or value"))


def test_command_error_explains_a_radio_timeout():
    fault = xmlrpc.client.Fault(-1, "Generic error (TIMEOUT)")
    message = command_error("001015699EA263:3", "STATE", fault)
    assert "001015699EA263:3" in message
    assert "Funk-Timeout" in message
    # Der Kanal ist hier gerade nicht das Problem – das darf nicht behauptet
    # werden, sonst sucht man an der falschen Stelle.
    assert "Datenpunkt" not in message


# ── Melder und Taster ──────────────────────────────────────────────────────


def test_motion_and_presence_report_on_and_off():
    """Der Punkt, an dem es sonst stillschweigend scheitert: Ein
    Bewegungsmelder meldet auf MOTION, ein Präsenzmelder auf
    PRESENCE_DETECTION_STATE. Die Alarmanlage sucht nach «on» – ein rohes
    True würde sie nie sehen."""
    assert value_to_state(True, "MOTION", False) == {"state": "on"}
    assert value_to_state(False, "MOTION", False) == {"state": "off"}
    assert value_to_state(True, "PRESENCE_DETECTION_STATE", False) == {"state": "on"}


def test_smoke_detector_alarm_status():
    # 0 = Ruhe, alles andere ist ein Alarm – welcher, steht daneben.
    assert value_to_state(0, "SMOKE_DETECTOR_ALARM_STATUS", False) == {
        "state": "off",
        "alarm_status": 0,
    }
    assert value_to_state(1, "SMOKE_DETECTOR_ALARM_STATUS", False)["state"] == "on"
    # Manche CCU-Firmware antwortet mit dem Namen statt der Zahl.
    assert value_to_state("IDLE_OFF", "SMOKE_DETECTOR_ALARM_STATUS", False)["state"] == "off"
    assert value_to_state("PRIMARY_ALARM", "SMOKE_DETECTOR_ALARM_STATUS", False)["state"] == "on"


def test_press_to_state_distinguishes_short_and_long():
    assert press_to_state("PRESS_SHORT", 100.0) == {"state": "short", "last_press": 100.0}
    assert press_to_state("PRESS_LONG", 100.0)["state"] == "long"


def test_press_to_state_carries_a_timestamp():
    """Zweimal dieselbe Taste hiesse sonst «Zustand unverändert» – der
    zweite Druck käme in keinem Ablauf an."""
    first = press_to_state("PRESS_SHORT", 100.0)
    second = press_to_state("PRESS_SHORT", 101.5)
    assert first != second


async def test_a_wall_button_is_never_polled(hub):
    """PRESS_SHORT ist ein Ereignis, kein Wert – ein getValue darauf endet
    in «Fault -5». Der Taster darf also gar nicht erst gefragt werden."""
    ccu = _FakeCCU({})
    integration = await _setup(
        hub,
        ccu,
        [
            {
                "address": "0001D8A9B12348:1",
                "port": 2010,
                "name": "Wandtaster Küche oben",
                "kind": "button",
            }
        ],
    )
    try:
        entity = hub.registry.get("homematic.0001D8A9B12348_1")
        assert entity is not None
        # Da, aber noch ohne Druck – nicht «nicht erreichbar».
        assert entity.available is True
        # Auf dem Tastenkanal wird nichts gelesen. Der Wartungskanal schon:
        # Ein Taster läuft auf Batterie, und die will man kennen.
        read = [args[0] for method, args, _ in ccu.calls if method == "getValue"]
        assert "0001D8A9B12348:1" not in read
    finally:
        await integration.teardown()


async def test_a_button_press_arrives_as_state(hub):
    ccu = _FakeCCU({})
    integration = await _setup(
        hub,
        ccu,
        [
            {
                "address": "0001D8A9B12348:1",
                "port": 2010,
                "name": "Wandtaster Küche oben",
                "kind": "button",
            }
        ],
    )
    try:
        entity_id = "homematic.0001D8A9B12348_1"
        # Kurz und lang laufen auf demselben Kanal ein.
        assert integration._by_datapoint[("0001D8A9B12348:1", "PRESS_SHORT")] == entity_id
        assert integration._by_datapoint[("0001D8A9B12348:1", "PRESS_LONG")] == entity_id

        integration._on_event("id", "0001D8A9B12348:1", "PRESS_SHORT", True)
        await asyncio.sleep(0.01)
        entity = hub.registry.get(entity_id)
        assert entity is not None
        assert entity.state["state"] == "short"
        first = entity.state["last_press"]

        integration._on_event("id", "0001D8A9B12348:1", "PRESS_LONG", True)
        await asyncio.sleep(0.01)
        assert hub.registry.get(entity_id).state["state"] == "long"

        # Das Loslassen meldet die CCU als zweites Ereignis mit False – das
        # ist kein Druck und darf nichts auslösen.
        integration._on_event("id", "0001D8A9B12348:1", "PRESS_LONG", False)
        await asyncio.sleep(0.01)
        assert hub.registry.get(entity_id).state["state"] == "long"
        assert hub.registry.get(entity_id).state["last_press"] >= first
    finally:
        await integration.teardown()


def test_group_by_device_puts_a_devices_channels_together():
    """Nach Kanalart sortiert war die Liste beim Einrichten unbrauchbar –
    bei über hundert Tastenkanälen fiel das gesuchte Gerät hinten heraus."""
    channels = {
        "00085F299F4355:0": "MAINTENANCE",
        "00085F299F4355:4": "SWITCH_VIRTUAL_RECEIVER",
        "00085F299F4355:1": "KEY_TRANSCEIVER",
        "00085F299F4355:2": "KEY_TRANSCEIVER",
        "000C18A98B90E7:1": "PRESENCEDETECTOR_TRANSCEIVER",
    }
    grouped = group_by_device(channels)
    assert set(grouped) == {"00085F299F4355", "000C18A98B90E7"}
    # Nach Kanalnummer, nicht nach Text – sonst käme 10 vor 2.
    assert describe_channels(grouped["00085F299F4355"]) == (
        "0 MAINTENANCE, 1 KEY_TRANSCEIVER, 2 KEY_TRANSCEIVER, "
        "4 SWITCH_VIRTUAL_RECEIVER"
    )


def test_group_by_device_survives_odd_addresses():
    grouped = group_by_device({"OHNEKANAL": "MAINTENANCE", "ABC:x": "KEY_TRANSCEIVER"})
    assert describe_channels(grouped["OHNEKANAL"]) == "0 MAINTENANCE"
    assert describe_channels(grouped["ABC"]) == "0 KEY_TRANSCEIVER"


async def test_a_pong_confirms_the_registration(hub, monkeypatch):
    """Die CCU vergisst ihre Clients bei jedem Dienstneustart. Der Hub
    fragt deshalb mit einem Ping nach; das PONG ist die Bestätigung."""
    monkeypatch.setattr(homematic, "PING_TIMEOUT", 1.0)
    ccu = _FakeCCU({("0001D3C99C6A2B:3", "STATE"): True})
    integration = await _setup(
        hub,
        ccu,
        [{"address": "0001D3C99C6A2B:3", "port": 2010, "name": "Tumbler", "kind": "switch"}],
    )
    try:
        async def answer():
            await asyncio.sleep(0.05)
            integration._on_event("id", "homepilot-2010", "PONG", "homepilot-2010")

        asyncio.create_task(answer())
        assert await integration._check_registration(2010) is True
        assert ("ping", ("homepilot-2010",), 2010) in ccu.calls
    finally:
        await integration.teardown()


async def test_without_a_pong_the_hub_registers_again(hub, monkeypatch):
    """Der gemeldete Fall: Nach einem Neustart der CCU kam kein einziges
    Ereignis mehr an – kein Tastendruck, keine Sensormeldung – und im Log
    stand nichts. Der Hub hatte sich einmal beim Start angemeldet und nie
    wieder nachgesehen."""
    monkeypatch.setattr(homematic, "PING_TIMEOUT", 0.3)
    ccu = _FakeCCU({("0001D3C99C6A2B:3", "STATE"): True})
    integration = await _setup(
        hub,
        ccu,
        [{"address": "0001D3C99C6A2B:3", "port": 2010, "name": "Tumbler", "kind": "switch"}],
    )
    try:
        # Niemand antwortet – die CCU kennt uns nicht mehr.
        assert await integration._check_registration(2010) is False
    finally:
        await integration.teardown()


async def test_a_callback_the_ccu_cannot_reach_says_so_right_away(hub, monkeypatch, caplog):
    """«Bei der CCU für Events angemeldet» - und trotzdem kam nie ein
    Tastendruck an. Die CCU nimmt jede Rückrufadresse entgegen und merkt
    erst beim Zustellen, dass dort niemand zuhört; bis der Wächter das
    bemerkte, verging eine Ping-Runde, und der System-Bildschirm zeigte
    solange «Anmeldung noch nicht bestätigt» - genau in den Minuten nach
    einem Update, in denen man hinschaut."""
    monkeypatch.setattr(homematic, "PING_TIMEOUT", 0.2)
    ccu = _FakeCCU({("0001D3C99C6A2B:3", "STATE"): True})
    integration = await _setup(
        hub,
        ccu,
        [{"address": "0001D3C99C6A2B:3", "port": 2010, "name": "Tumbler", "kind": "switch"}],
    )
    integration._callback_url = "http://172.17.0.5:9125"
    try:
        with caplog.at_level(logging.WARNING):
            await integration._erste_pruefung()
        # Die Adresse gehört in die Warnung: Sie ist die Antwort.
        assert "172.17.0.5:9125" in caplog.text
        assert "callback_host" in caplog.text
    finally:
        await integration.teardown()


async def test_a_confirmed_callback_stays_quiet(hub, monkeypatch, caplog):
    """Antwortet die CCU, gibt es nichts zu melden - und die Bestätigung
    steht sofort im System-Bildschirm statt erst nach zwei Minuten."""
    monkeypatch.setattr(homematic, "PING_TIMEOUT", 1.0)
    ccu = _FakeCCU({("0001D3C99C6A2B:3", "STATE"): True})
    integration = await _setup(
        hub,
        ccu,
        [{"address": "0001D3C99C6A2B:3", "port": 2010, "name": "Tumbler", "kind": "switch"}],
    )
    integration._callback_url = "http://192.168.1.20:9125"
    try:
        async def answer():
            await asyncio.sleep(0.05)
            integration._on_event("id", "homepilot-2010", "PONG", "homepilot-2010")

        asyncio.create_task(answer())
        with caplog.at_level(logging.WARNING):
            await integration._erste_pruefung()
        assert "erreicht den Hub" not in caplog.text
        assert integration.health()["registered"] == ["homepilot-2010"]
    finally:
        await integration.teardown()


def test_the_maintenance_channel_explains_a_silent_device():
    """Eine Schlüsselbund-Fernbedienung meldet sich nur beim Drücken. Ohne
    Druck gibt es genau eine Auskunft über sie, und die steht im
    Wartungskanal: Hält die CCU sie für unerreichbar, wartet noch eine
    Konfiguration, hat sie das Gerät je gehört?"""
    from homepilot.integrations.homematic import wartungszeile

    zeile = wartungszeile(
        {
            "UNREACH": False,
            "CONFIG_PENDING": True,
            "LOW_BAT": False,
            "RSSI_DEVICE": -63,
            "OPERATING_VOLTAGE": 3.0,
        }
    )
    assert "UNREACH=nein" in zeile
    assert "CONFIG_PENDING=ja" in zeile
    assert "-63 dBm" in zeile
    assert "3.0 V" in zeile

    # Nie gehört ist etwas anderes als «gut gehört» - und der Unterschied
    # ist die halbe Diagnose. Die CCU sagt beides mit einer 0.
    assert "noch nie gehört" in wartungszeile({"RSSI_DEVICE": 0})
    assert wartungszeile({}) == "keine Angaben"


def test_the_tool_says_whether_the_device_is_configured_at_all():
    """Die Kanalliste beantwortet «kennt die CCU das Gerät?». Die andere
    Hälfte fehlte: Steht es überhaupt beim Hub? Ein Eintrag, der beim
    Speichern verloren ging, sieht von aussen aus wie ein Funkproblem."""
    from homepilot.integrations.homematic import eintraege_zum_geraet

    devices = [
        {"address": "0009E4099211F6:1", "name": "Schlüssel Levin", "kind": "button"},
        {"address": "0009E4099211F6:2", "name": "Schlüssel Licht", "kind": "button"},
        {"address": "001A58A9A24256:1", "name": "Taster Küche", "kind": "button"},
    ]
    gefunden = eintraege_zum_geraet(devices, "0009E4099211F6")
    assert len(gefunden) == 2
    assert "0009E4099211F6:1 «Schlüssel Levin» (kind: button)" in gefunden[0]
    # Ein anderes Gerät gehört nicht dazu, auch wenn der Kanal gleich heisst.
    assert all("001A58A9A24256" not in zeile for zeile in gefunden)
    # Und gar kein Eintrag ist die wichtigste Antwort von allen.
    assert eintraege_zum_geraet(devices, "0009E4099211AA") == []


def test_the_datapoint_tells_what_kind_of_sensor_it_is():
    """Ohne diese Zuordnung ist ein Melder für den Hub bloss ein Ja/Nein –
    und der Wächter kann weder vor einem offenen Fenster noch vor Wasser
    warnen."""
    from homepilot.integrations.homematic import guess_device_class

    assert guess_device_class("STATE") == "contact"
    assert guess_device_class("MOTION") == "motion"
    assert guess_device_class("WATER_DETECTED") == "moisture"
    assert guess_device_class("SMOKE_DETECTOR_ALARM_STATUS") == "smoke"
    # Messwerte tragen ihre Bedeutung ebenfalls: Ohne sie findet die
    # Klima-Zeile der App den Aussenfühler nicht (lib/klimachip.ts).
    assert guess_device_class("ACTUAL_TEMPERATURE") == "temperature"
    assert guess_device_class("HUMIDITY") == "humidity"
    # Unklares bleibt offen: Eine falsche Angabe wäre schlimmer als keine.
    assert guess_device_class("SOMETHING_ELSE") is None
    assert guess_device_class(None) is None


def test_illumination_becomes_a_measurable_value():
    """Melder messen nebenbei die Helligkeit - genau die will man in einem
    Ablauf vergleichen. «Nur wenn unter 20 Lux» ist die ehrliche Regel für
    «es ist dunkel»; der Sonnenstand weiss nichts von einem trüben
    Novembernachmittag."""
    from homepilot.integrations.homematic import lux_to_state

    assert lux_to_state(23.456) == {"illumination": 23.5}
    # Stockdunkel ist ein Messwert, kein fehlender Wert.
    assert lux_to_state(0) == {"illumination": 0.0}
    # Alles, was keine Zahl ist, wird verworfen statt als 0 Lux
    # eingetragen - sonst liefe «unter 20 Lux» am hellen Mittag.
    assert lux_to_state(None) == {}
    assert lux_to_state(True) == {}
    assert lux_to_state("") == {}
    # Manche Fassungen liefern Zahlen als Text.
    assert lux_to_state("42") == {"illumination": 42.0}


def test_duty_cycle_of_reads_only_usable_values():
    """Der Sendespeicher – aber nur, wo die CCU wirklich einen liefert."""
    from homepilot.integrations.homematic import duty_cycle_of

    werte = duty_cycle_of(
        [
            {"ADDRESS": "OEQ1234567", "DUTY_CYCLE": 12, "CONNECTED": True},
            {"ADDRESS": "HmIP-RCV-1", "DUTY_CYCLE": -1},
            {"ADDRESS": "OHNE", "DUTY_CYCLE": None},
            {"ADDRESS": "", "DUTY_CYCLE": 5},
            {"ADDRESS": "TEXT", "DUTY_CYCLE": "unbekannt"},
            {"ADDRESS": "RUND", "DUTY_CYCLE": 17.6},
        ]
    )
    assert werte == {"OEQ1234567": 12, "RUND": 18}


def test_duty_cycle_of_survives_nonsense():
    from homepilot.integrations.homematic import duty_cycle_of

    assert duty_cycle_of(None) == {}
    assert duty_cycle_of([]) == {}
    assert duty_cycle_of(["kein dict"]) == {}
    # True ist in Python eine Zahl – als Prozentwert wäre das Unsinn.
    assert duty_cycle_of([{"ADDRESS": "A", "DUTY_CYCLE": True}]) == {}


async def test_duty_cycle_becomes_a_sensor(hub):
    """Man soll das Volllaufen kommen sehen, statt vor einer stummen
    Funkstrecke zu stehen."""

    class _CCUmitInterface(_FakeCCU):
        async def call(self, method: str, *args, port: int = 0):
            if method == "listBidcosInterfaces":
                return [{"ADDRESS": "OEQ1234567", "DUTY_CYCLE": 42}]
            return await super().call(method, *args, port=port)

    ccu = _CCUmitInterface({("0001D3C99C6A2B:3", "STATE"): True})
    integration = await _setup(
        hub,
        ccu,
        [
            {
                "address": "0001D3C99C6A2B:3",
                "port": 2001,
                "name": "Tumbler",
                "kind": "switch",
            }
        ],
    )
    try:
        sensor = hub.registry.get("homematic.duty_cycle_OEQ1234567")
        assert sensor is not None
        assert sensor.state["state"] == 42
        assert sensor.state["unit"] == "%"
    finally:
        await integration.teardown()


async def test_no_duty_cycle_sensor_without_a_value(hub):
    """Eine Schnittstelle, die nichts meldet, bekommt keinen Messwert –
    einer, der ewig auf null steht, wäre schlimmer als keiner."""
    ccu = _FakeCCU({("0001D3C99C6A2B:3", "STATE"): True})
    integration = await _setup(
        hub,
        ccu,
        [
            {
                "address": "0001D3C99C6A2B:3",
                "port": 2001,
                "name": "Tumbler",
                "kind": "switch",
            }
        ],
    )
    try:
        assert not [
            entity
            for entity in hub.registry.all()
            if "duty_cycle" in entity.id
        ]
    finally:
        await integration.teardown()


# ── Ein Kanal, den es gibt, dessen Wert die CCU aber nicht einzeln hergibt ──
# Aus dem Betrieb: Die beiden Rack-Fühler in der Waschküche standen als
# «nie gesehen». Die CCU antwortete auf getValue(…, "HUMIDITY") mit
# «Fault -5: Unknown Parameter» – und zählte HUMIDITY in der Beschreibung
# desselben Kanals seelenruhig mit auf. Kein Widerspruch: getValue liest
# den Wertespeicher der CCU, und der ist für einen Datenpunkt leer, bis
# das Gerät zum ersten Mal gesendet hat. Bei einem batteriebetriebenen
# HmIP-Fühler ist das nach jedem CCU-Neustart erst einmal so.


class _CCUOhneEinzelwerte:
    """CCU, die nur das ganze Wertepaket herausrückt."""

    def __init__(self, paket: dict[str, object], address: str) -> None:
        self.paket = paket
        self.address = address
        self.calls: list[tuple[str, tuple]] = []

    async def call(self, method: str, *args, port: int = 0):
        self.calls.append((method, args))
        if method == "listDevices":
            return [
                {
                    "ADDRESS": self.address,
                    "TYPE": "HmIP-STHD",
                    "PARENT": self.address.split(":")[0],
                }
            ]
        if method == "getValue":
            raise xmlrpc.client.Fault(
                -5, f"Unknown Parameter value for value key: {args[1]}"
            )
        if method == "getParamset":
            return dict(self.paket)
        if method == "getParamsetDescription":
            return {name: {} for name in self.paket}
        return ""


def _zaehle(ccu, method: str, datapoint: str | None = None) -> int:
    """Aufrufe zählen – auf Wunsch nur die zu einem Datenpunkt.

    Ohne die Einschränkung zählt der Wartungskanal (LOW_BAT) mit, den
    _refresh_batteries in jeder Runde liest.
    """
    return len(
        [
            1
            for name, args in ccu.calls
            if name == method and (datapoint is None or datapoint in args)
        ]
    )


async def test_a_value_the_ccu_only_gives_as_a_whole_paramset_still_arrives(hub):
    ccu = _CCUOhneEinzelwerte(
        {"HUMIDITY": 54.0, "ACTUAL_TEMPERATURE": 18.3}, "000ED709B2834F:1"
    )
    integration = await _setup(
        hub,
        ccu,
        [
            {
                "address": "000ED709B2834F:1",
                "port": 2010,
                "datapoint": "HUMIDITY",
                "name": "Luftfeuchtigkeit Rack",
                "kind": "sensor",
            }
        ],
    )
    try:
        sensor = hub.registry.get("homematic.000ED709B2834F_1")
        assert sensor is not None
        assert sensor.available is True
        assert sensor.state["state"] == 54.0
        # Und keine Fehlermeldung an der Kachel: Der Wert kam ja an.
        assert not sensor.state.get("problem")
    finally:
        await integration.teardown()


async def test_the_detour_is_only_taken_once_and_then_remembered(hub):
    """Der Umweg kostet einen Aufruf. Ein Kanal, der ihn einmal brauchte,
    braucht ihn immer – also nicht bei jedem Takt erneut anklopfen."""
    ccu = _CCUOhneEinzelwerte({"HUMIDITY": 54.0}, "000ED709B2834F:1")
    integration = await _setup(
        hub,
        ccu,
        [
            {
                "address": "000ED709B2834F:1",
                "port": 2010,
                "datapoint": "HUMIDITY",
                "name": "Luftfeuchtigkeit Rack",
                "kind": "sensor",
            }
        ],
    )
    try:
        vorher = _zaehle(ccu, "getValue", "HUMIDITY")
        await integration._refresh_all()
        assert _zaehle(ccu, "getValue", "HUMIDITY") == vorher
        assert _zaehle(ccu, "getParamset") >= 2
    finally:
        await integration.teardown()


async def test_a_datapoint_that_is_in_no_paramset_says_so_on_the_tile(hub):
    """Kennt auch das Wertepaket den Namen nicht, ist es wirklich der
    falsche – und dann gehört der Grund an die Kachel."""
    ccu = _CCUOhneEinzelwerte({"ACTUAL_TEMPERATURE": 18.3}, "000ED709B2834F:1")
    integration = await _setup(
        hub,
        ccu,
        [
            {
                "address": "000ED709B2834F:1",
                "port": 2010,
                "datapoint": "HUMIDITY",
                "name": "Luftfeuchtigkeit Rack",
                "kind": "sensor",
            }
        ],
    )
    try:
        sensor = hub.registry.get("homematic.000ED709B2834F_1")
        assert sensor is not None
        assert sensor.available is False
        grund = str(sensor.state.get("problem"))
        assert "HUMIDITY" in grund
        assert "ACTUAL_TEMPERATURE" in grund  # was der Kanal stattdessen kennt
    finally:
        await integration.teardown()


# ── Ein Taster, der schweigt ───────────────────────────────────────────────
#
# Der gemeldete Fall: ein HmIP-BSL (Schaltaktor mit Signalleuchte für
# Markenschalter), eingetragen auf einem seiner Schaltausgänge. Alles
# richtig geschrieben, den Kanal gibt es, die Kachel steht da - und meldet
# bis in alle Ewigkeit «Bereit, noch kein Druck».

# Kanalliste eines Geräts mit Wippen *und* Schaltausgängen, wie die CCU
# sie meldet. Die Nummern hängen von der Fassung ab; entscheidend ist die
# Kanalart - ein SWITCH_VIRTUAL_RECEIVER sendet nichts.
BSL_CHANNELS = {
    "001A58A9A24256:0": "MAINTENANCE",
    "001A58A9A24256:1": "KEY_TRANSCEIVER",
    "001A58A9A24256:2": "KEY_TRANSCEIVER",
    "001A58A9A24256:3": "SWITCH_VIRTUAL_RECEIVER",
    "001A58A9A24256:4": "SWITCH_VIRTUAL_RECEIVER",
    "001A58A9A24256:7": "NOTIFICATION_LIGHT_CHANNEL",
}


def test_button_hinweis_nennt_die_tastenkanaele():
    hinweis = homematic.button_hinweis("001A58A9A24256:4", BSL_CHANNELS)
    assert hinweis is not None
    # Was falsch ist …
    assert "SWITCH_VIRTUAL_RECEIVER" in hinweis
    # … und wo es stattdessen ankommt. «Falscher Kanal» allein hilft
    # niemandem, der gerade zum dritten Mal auf seinen Schalter drückt.
    assert "001A58A9A24256:1" in hinweis
    assert "001A58A9A24256:2" in hinweis


def test_button_hinweis_schweigt_beim_richtigen_kanal():
    assert homematic.button_hinweis("001A58A9A24256:1", BSL_CHANNELS) is None


def test_button_hinweis_schweigt_bei_unbekannten_kanaelen():
    """Dafür warnt schon die Kanalliste – zweimal dasselbe hilft nicht."""
    assert homematic.button_hinweis("ABC:1", BSL_CHANNELS) is None


def test_button_hinweis_ohne_jeden_tastenkanal():
    nur_steckdose = {
        "001015699EA263:3": "SWITCH_VIRTUAL_RECEIVER",
        "001015699EA263:6": "ENERGIE_METER_TRANSMITTER",
    }
    hinweis = homematic.button_hinweis("001015699EA263:3", nur_steckdose)
    assert hinweis is not None
    assert "kein" in hinweis.lower()


def test_key_channels_sortiert_nach_nummer():
    assert homematic.key_channels("001A58A9A24256:4", BSL_CHANNELS) == [
        "001A58A9A24256:1",
        "001A58A9A24256:2",
    ]


async def test_every_press_writes_a_line(hub, caplog):
    """Ein Druck auf einen *eingetragenen* Kanal änderte bisher nur den
    Zustand und schrieb nichts. Damit war «kommt überhaupt etwas an?» nur
    zu beantworten, wenn man im richtigen Moment auf die Kachel schaute -
    und genau diese Frage steht am Anfang jeder stummen Taste."""
    ccu = _FakeCCU({})
    integration = await _setup(
        hub,
        ccu,
        [{"address": "0009E4099211F6:4", "port": 2010, "name": "Schlüssel", "kind": "button"}],
    )
    try:
        with caplog.at_level(logging.INFO):
            integration._on_event("id", "0009E4099211F6:4", "PRESS_SHORT", True)
        assert "0009E4099211F6:4 PRESS_SHORT" in caplog.text

        # Das Loslassen ist kein Druck und schreibt nichts.
        caplog.clear()
        with caplog.at_level(logging.INFO):
            integration._on_event("id", "0009E4099211F6:4", "PRESS_SHORT", False)
        assert "PRESS_SHORT" not in caplog.text
    finally:
        await integration.teardown()


async def test_the_companions_of_a_long_press_prove_the_ccu_forwards(hub, caplog):
    """PRESS_LONG_START und PRESS_LONG_RELEASE lösen bewusst nichts aus -
    sonst käme ein langer Druck dreimal an. Lautlos verschwinden dürfen
    sie trotzdem nicht: Sie sind der Beweis, dass die CCU weiterreicht,
    und ohne den steht die Suche nach einer stummen Taste am Anfang."""
    ccu = _FakeCCU({})
    integration = await _setup(
        hub,
        ccu,
        [{"address": "0009E4099211F6:4", "port": 2010, "name": "Schlüssel", "kind": "button"}],
    )
    try:
        with caplog.at_level(logging.INFO):
            integration._on_event("id", "0009E4099211F6:4", "PRESS_LONG_START", True)
        assert "PRESS_LONG_START" in caplog.text
        assert "Verbindung" in caplog.text
        # Der Zustand bleibt unberührt - ausgelöst wird nichts.
        assert hub.registry.get("homematic.0009E4099211F6_4").state["state"] == "unknown"

        # Und je Kanal genügt es einmal, sonst wäre es ein Protokoll.
        caplog.clear()
        with caplog.at_level(logging.INFO):
            integration._on_event("id", "0009E4099211F6:4", "PRESS_LONG_START", True)
        assert caplog.text == ""
    finally:
        await integration.teardown()


def test_fremder_druck_liefert_die_zeile_fuer_die_config():
    """Die nützlichste Zeile im Log: einmal drücken, abschreiben, fertig."""
    text = homematic.fremder_druck("001A58A9A24256:1", "PRESS_SHORT")
    assert 'address: "001A58A9A24256:1"' in text
    assert "kind: button" in text


class _FakeCCUMitArten(_FakeCCU):
    """Eine CCU, die je Kanal eine eigene Kanalart meldet."""

    def __init__(self, arten: dict[str, str]) -> None:
        super().__init__({})
        self.arten = arten

    async def call(self, method: str, *args, port: int = 0):
        self.calls.append((method, args, port))
        if method == "listDevices":
            return [
                {"ADDRESS": address, "TYPE": art, "PARENT": address.split(":")[0]}
                for address, art in self.arten.items()
            ]
        return ""


async def test_taster_auf_dem_schaltausgang_sagt_es_auf_der_kachel(hub):
    """Im Log liest es, wer sucht - auf der Kachel steht es dem im Weg,
    der sich gerade wundert."""
    ccu = _FakeCCUMitArten(BSL_CHANNELS)
    integration = await _setup(
        hub,
        ccu,
        [
            {
                "address": "001A58A9A24256:4",
                "port": 2001,
                "name": "Licht Gäste Bad",
                "kind": "button",
            }
        ],
    )
    try:
        entity = hub.registry.get("homematic.001A58A9A24256_4")
        assert entity is not None
        fehler = entity.state.get("error")
        assert fehler and "001A58A9A24256:1" in fehler
    finally:
        await integration.teardown()


async def test_taster_auf_dem_tastenkanal_bleibt_ohne_fehler(hub):
    ccu = _FakeCCUMitArten(BSL_CHANNELS)
    integration = await _setup(
        hub,
        ccu,
        [
            {
                "address": "001A58A9A24256:1",
                "port": 2001,
                "name": "Licht Gäste Bad",
                "kind": "button",
            }
        ],
    )
    try:
        entity = hub.registry.get("homematic.001A58A9A24256_1")
        assert entity is not None
        assert not entity.state.get("error")
    finally:
        await integration.teardown()


async def test_ein_druck_von_einem_fremden_kanal_landet_im_log(hub, caplog):
    """Einmal drücken, ins Log schauen, den Kanal kennen."""
    ccu = _FakeCCUMitArten(BSL_CHANNELS)
    integration = await _setup(
        hub,
        ccu,
        [
            {
                "address": "001A58A9A24256:1",
                "port": 2001,
                "name": "Licht Gäste Bad",
                "kind": "button",
            }
        ],
    )
    try:
        with caplog.at_level("INFO"):
            integration._handle_event("001A58A9A24256:2", "PRESS_SHORT", True)
            # Loslassen ist kein Druck.
            integration._handle_event("001A58A9A24256:2", "PRESS_SHORT", False)
            # Und ein zweiter Druck sagt es nicht noch einmal.
            integration._handle_event("001A58A9A24256:2", "PRESS_SHORT", True)
        zeilen = [
            eintrag.getMessage()
            for eintrag in caplog.records
            if "001A58A9A24256:2" in eintrag.getMessage()
        ]
        assert len(zeilen) == 1
        assert "kind: button" in zeilen[0]
    finally:
        await integration.teardown()


# ── Was ein Kanal hergibt ──────────────────────────────────────────────────
#
# Die Kanalart allein entscheidet nicht, was in die config.yaml gehört:
# Ein HmIP-Eingang kann als Taster *oder* als Ja/Nein-Kontakt eingerichtet
# sein (CHANNEL_OPERATION_MODE), und dann heisst derselbe Kanal einmal
# PRESS_SHORT und einmal STATE.


def test_kanal_rat_erkennt_einen_taster_an_seinen_datenpunkten():
    assert (
        homematic.kanal_rat("KEY_TRANSCEIVER", {"PRESS_SHORT", "PRESS_LONG"})
        == "kind: button"
    )
    # Auch dann, wenn die Art nach etwas anderem aussieht - der Datenpunkt
    # sticht.
    assert (
        homematic.kanal_rat("MULTI_MODE_INPUT_TRANSMITTER", {"PRESS_SHORT"})
        == "kind: button"
    )


def test_kanal_rat_unterscheidet_schalten_und_melden():
    assert "light" in homematic.kanal_rat("SWITCH_VIRTUAL_RECEIVER", {"STATE"})
    # Derselbe Datenpunkt auf einem Kanal, der nicht schalten kann, ist
    # eine Meldung.
    assert "binary_sensor" in homematic.kanal_rat("SHUTTER_CONTACT", {"STATE"})


def test_kanal_rat_kennt_dimmer_und_messkanal():
    assert "dimmable: true" in homematic.kanal_rat(
        "DIMMER_VIRTUAL_RECEIVER", {"STATE", "LEVEL"}
    )
    # Die Signalleuchte eines Markenschalters kann zusätzlich Farbe.
    assert "Signalleuchte" in homematic.kanal_rat(
        "DIMMER_VIRTUAL_RECEIVER", {"COLOR", "LEVEL"}
    )
    assert "power_address" in homematic.kanal_rat("ENERGIE_METER_TRANSMITTER", {"POWER"})


def test_kanal_rat_bei_einem_kanal_ohne_alles():
    assert "nichts" in homematic.kanal_rat("VIRTUAL_KEY", set())


def test_kanal_rat_kennt_den_wartungskanal():
    """Eine eigene Zeile dafür wäre eine Kachel «UNREACH»."""
    rat = homematic.kanal_rat("MAINTENANCE", {"UNREACH", "LOW_BAT"})
    assert "Wartungskanal" in rat


def test_kanal_rat_warnt_vor_sendekanaelen():
    """Sie führen dieselben Datenpunkte wie ihr Empfänger und lassen sich
    trotzdem nicht schalten - jedes setValue endet in Fault -5."""
    assert "nicht eintragen" in homematic.kanal_rat(
        "SWITCH_TRANSMITTER", {"STATE", "PROCESS"}
    )
    # Aber ein Eingang, der zufällig so heisst, bleibt ein Eingang.
    assert "button" in homematic.kanal_rat(
        "MULTI_MODE_INPUT_TRANSMITTER", {"PRESS_SHORT"}
    )


def test_lesbare_datenpunkte_laesst_reine_schreibpunkte_weg():
    """Ein Datenpunkt, den man nur schreiben kann, meldet auch nichts."""
    beschreibung = {
        "PRESS_SHORT": {"OPERATIONS": 4},  # meldet Ereignisse
        "STATE": {"OPERATIONS": 7},  # lesen, schreiben, melden
        "INSTALL_TEST": {"OPERATIONS": 2},  # nur schreiben
    }
    assert homematic.lesbare_datenpunkte(beschreibung) == {"PRESS_SHORT", "STATE"}


def test_lesbare_datenpunkte_ohne_angaben():
    """Fehlt die Angabe, lieber einer zu viel als einer zu wenig."""
    assert homematic.lesbare_datenpunkte({"STATE": {}}) == {"STATE"}
    assert homematic.lesbare_datenpunkte({"STATE": "unerwartet"}) == {"STATE"}


class _FakeCCUMitDatenpunkten(_FakeCCUMitArten):
    """Eine CCU, die auch sagt, welche Datenpunkte ein Kanal hat."""

    def __init__(self, arten: dict[str, str], punkte: dict[str, dict]) -> None:
        super().__init__(arten)
        self.punkte = punkte

    async def call(self, method: str, *args, port: int = 0):
        if method == "getParamsetDescription":
            self.calls.append((method, args, port))
            return self.punkte.get(args[0], {})
        return await super().call(method, *args, port=port)


async def test_der_datenpunkt_sticht_die_kanalart(hub):
    """Ein Kanal, der PRESS_SHORT kennt, ist ein Taster - was immer die
    CCU als Art meldet. Sonst warnte der Hub Leute an, bei denen alles
    stimmt."""
    ccu = _FakeCCUMitDatenpunkten(
        {"001A58A9A24256:4": "SWITCH_VIRTUAL_RECEIVER"},
        {"001A58A9A24256:4": {"PRESS_SHORT": {"OPERATIONS": 4}}},
    )
    integration = await _setup(
        hub,
        ccu,
        [
            {
                "address": "001A58A9A24256:4",
                "port": 2001,
                "name": "Licht Gäste Bad",
                "kind": "button",
            }
        ],
    )
    try:
        entity = hub.registry.get("homematic.001A58A9A24256_4")
        assert entity is not None
        assert not entity.state.get("error")
    finally:
        await integration.teardown()


async def test_ein_kanal_ohne_press_sagt_was_er_stattdessen_kann(hub):
    """Der umgekehrte Fall: Die Art sieht nach Taster aus, der Kanal ist
    aber als Ja/Nein-Kontakt eingerichtet (CHANNEL_OPERATION_MODE)."""
    ccu = _FakeCCUMitDatenpunkten(
        {
            "001A58A9A24256:1": "MULTI_MODE_INPUT_TRANSMITTER",
            "001A58A9A24256:4": "MULTI_MODE_INPUT_TRANSMITTER",
        },
        {"001A58A9A24256:4": {"STATE": {"OPERATIONS": 7}}},
    )
    integration = await _setup(
        hub,
        ccu,
        [
            {
                "address": "001A58A9A24256:4",
                "port": 2001,
                "name": "Licht Gäste Bad",
                "kind": "button",
            }
        ],
    )
    try:
        entity = hub.registry.get("homematic.001A58A9A24256_4")
        assert entity is not None
        fehler = entity.state.get("error")
        assert fehler is not None
        # Was der Kanal kann …
        assert "STATE" in fehler
        # … und wo die Drücke stattdessen ankommen.
        assert "001A58A9A24256:1" in fehler
    finally:
        await integration.teardown()


async def test_ein_befehl_waehrend_einer_laufenden_abfrage_kommt_durch(hub):
    """Befehl und Abfrage dürfen sich die Verbindung zur CCU nicht teilen.

    Der Anlass: `test_command_reaches_the_ccu` war in der Prüfung über
    Wochen rot («ResponseNotReady: Idle», «Bad file descriptor»). Ein
    einziger ServerProxy je Port hält genau eine HTTP-Verbindung, und die
    Aufrufe laufen in Threads: Schaltet jemand, während der Hub gerade
    liest, schreibt der zweite Thread in die Verbindung des ersten. Im
    Haus hiess das: Der Tipp aufs Licht verpufft, wenn er auf eine Abfrage
    trifft.
    """
    import threading
    import time
    from socketserver import ThreadingMixIn
    from xmlrpc.server import SimpleXMLRPCServer

    class Langsam(ThreadingMixIn, SimpleXMLRPCServer):
        daemon_threads = True

    def get_value(address: str, datapoint: str) -> str:
        # Lang genug, dass die Aufrufe sicher übereinander liegen.
        time.sleep(0.2)
        return f"{address}/{datapoint}"

    server = Langsam(("127.0.0.1", 0), logRequests=False)
    server.register_function(get_value, "getValue")
    faden = threading.Thread(target=server.serve_forever, daemon=True)
    faden.start()
    try:
        integration = HomematicIntegration(
            hub,
            {
                "integration": "homematic",
                "host": "127.0.0.1",
                "port": server.server_address[1],
                "callback_port": 0,
                "devices": [],
            },
        )
        await integration.setup()
        antworten = await asyncio.gather(
            *(integration._call("getValue", f"GERAET{nr}:1", "STATE") for nr in range(6))
        )
        assert antworten == [f"GERAET{nr}:1/STATE" for nr in range(6)]
    finally:
        server.shutdown()
        server.server_close()
