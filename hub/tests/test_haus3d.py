"""3D-Haus: die Übersetzung zwischen dem Haus und der Sprache von Home Assistant.

Die Geräte sind blosse Wörterbücher in der Form von ``Entity.as_dict()``,
abgelesen an den echten Integrationen - mit ihren unschönen Kennungen
(Hue-UUID, Homematic in Grossbuchstaben, Overkiz mit drei Unterstrichen)
und ihren unschönen Zuständen (Store nach dem Neustart, lügender Fühler).
"""

import hashlib
import inspect
import re
from datetime import UTC, datetime

import pytest

from homepilot.core import haus3d as h
from homepilot.integrations.gremlin import UNSINN

START = datetime(2026, 12, 8, 6, 0, tzinfo=UTC)
START_ISO = "2026-12-08T06:00:00+00:00"
ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+00:00$")

# Zell LU - der Standort des Hauses.
LAT, LON = 47.14, 7.92

# ── Geräte, wie die Integrationen sie melden ────────────────────────────

# integrations/demo.py
LICHT = {
    "id": "demo.light_livingroom", "kind": "light", "name": "Stehlampe", "integration": "demo",
    "state": {"state": "off", "brightness": 100, "color": None, "color_temp": 370},
    "commands": ["turn_on", "turn_off", "toggle", "set_brightness", "set_color", "set_color_temp"],
    "available": True, "room": "Wohnzimmer", "rooms": ["Wohnzimmer"], "native_kind": "light",
    "combined_into": None, "last_change": None,
}
LICHT_AN = {**LICHT, "state": {"state": "on", "brightness": 40, "color": None, "color_temp": 370}}
DIMMER = {
    **LICHT, "id": "demo.light_bedroom", "name": "Nachttisch", "room": "Schlafzimmer",
    "rooms": ["Schlafzimmer"], "state": {"state": "on", "brightness": 60},
    "commands": ["turn_on", "turn_off", "toggle", "set_brightness"],
}
# integrations/hue.py: die Kennung ist die UUID der Bridge, und `color_mode`
# sagt, ob gerade die Farbe oder der Weisston leuchtet.
HUE_ID = "hue.3f2a9c1e-7b4d-4e2a-9f10-5c6d7e8f9a0b"
HUE = {
    "id": HUE_ID, "kind": "light", "name": "Sofa", "integration": "hue",
    "state": {
        "state": "on", "brightness": 80, "color": "#ff0000", "color_temp": 366,
        "color_mode": "weiss", "power_on": "wie_vorher",
    },
    "commands": ["turn_on", "turn_off", "toggle", "set_brightness", "set_color", "set_color_temp"],
    "available": True, "room": "Wohnzimmer", "rooms": ["Wohnzimmer"], "native_kind": "light",
}
# integrations/homematic_channels.py: eine Messsteckdose führt «power» in Watt.
STECKDOSE = {
    "id": "demo.switch_coffee", "kind": "switch", "name": "Kaffeemaschine", "integration": "demo",
    "state": {"state": "on", "power": 1180.4}, "commands": ["turn_on", "turn_off", "toggle"],
    "available": True, "room": "Küche", "rooms": ["Küche"], "native_kind": "switch",
}
STORE = {
    "id": "demo.cover_livingroom", "kind": "cover", "name": "Store Wohnzimmer", "integration": "demo",
    "state": {"state": "partial", "position": 40, "tilt": 70},
    "commands": ["open", "close", "stop", "set_position", "set_tilt"],
    "available": True, "room": "Wohnzimmer", "rooms": ["Wohnzimmer"], "native_kind": "cover",
}
# integrations/overkiz.py: die Geräteadresse `io://1234-5678-9012/12345678`
# mit `_` statt `/` und `:` - und nach jedem Neustart «unknown».
OVERKIZ_ID = "overkiz.io___1234-5678-9012_12345678"
OVERKIZ = {
    "id": OVERKIZ_ID, "kind": "cover", "name": "Store Essbereich", "integration": "overkiz",
    "state": {"state": "unknown"}, "commands": ["open", "close", "stop", "set_position"],
    "available": True, "room": "Essbereich", "rooms": ["Essbereich"], "native_kind": "cover",
}
FUEHLER = {
    "id": "demo.temp_livingroom", "kind": "sensor", "name": "Klima Wohnzimmer", "integration": "demo",
    "state": {"state": 21.5, "unit": "°C", "humidity": 47.0}, "commands": [],
    "available": True, "room": "Wohnzimmer", "rooms": ["Wohnzimmer"], "native_kind": "sensor",
    "last_change": 1_780_000_000.0,
}
# integrations/gremlin.py: liefert Unsinn statt Zahlen.
LUEGNER = {
    "id": "gremlin.sensor_luegner", "kind": "sensor", "name": "Lügner", "integration": "gremlin",
    "state": {"state": 21.0, "unit": "°C"}, "commands": [], "available": True, "room": None, "rooms": [],
}
# integrations/homematic.py: Kennungen in Grossbuchstaben; der zweite
# Messwert eines Geräts ist eine eigene Entität «…_humidity».
HM_KLIMA = {
    "id": "homematic.0006D8A9B12345_1", "kind": "sensor", "name": "Klima Büro",
    "integration": "homematic", "state": {"state": 20.3, "unit": "°C", "device_class": "temperature", "humidity": 51},
    "commands": [], "available": True, "room": "Büro", "rooms": ["Büro"],
}
HM_FEUCHTE = {
    "id": "homematic.0006D8A9B12345_1_humidity", "kind": "sensor", "name": "Klima Büro Feuchte",
    "integration": "homematic", "state": {"state": 51, "unit": "%", "device_class": "humidity"},
    "commands": [], "available": True, "room": "Büro", "rooms": ["Büro"],
}
FENSTER = {
    "id": "demo.window_kitchen", "kind": "binary_sensor", "name": "Küchenfenster", "integration": "demo",
    "state": {"state": "off", "device_class": "contact", "battery": 62}, "commands": [],
    "available": True, "room": "Küche", "rooms": ["Küche"], "contact_kind": None,
}
# Der Demo-Bewegungsmelder lässt sich zum Prüfen «einschalten».
BEWEGUNG = {
    "id": "demo.motion_hall", "kind": "binary_sensor", "name": "Bewegung Flur", "integration": "demo",
    "state": {"state": "on", "device_class": "motion", "illumination": 12},
    "commands": ["turn_on", "turn_off", "toggle"], "available": True, "room": "Flur", "rooms": ["Flur"],
}
# integrations/google_cast.py: der Integrationsname trägt selbst einen `_`.
LAUTSPRECHER = {
    "id": "google_cast.kueche", "kind": "media_player", "name": "Küche Mini", "integration": "google_cast",
    "state": {
        "state": "playing", "volume": 35, "muted": False, "track": "Lied", "artist": "Band",
        "app": "Spotify", "image": "https://bilder.example/cover.jpg",
    },
    "commands": [
        "play", "pause", "toggle", "next", "previous", "turn_off", "volume_up", "volume_down",
        "set_volume", "mute", "play_url", "seek",
    ],
    "available": True, "room": "Küche", "rooms": ["Küche"],
}
# integrations/androidtv.py: kennt lauter und leiser, aber keine feste Lautstärke.
FERNSEHER = {
    "id": "androidtv.beamer", "kind": "media_player", "name": "Beamer", "integration": "androidtv",
    "state": {"state": "on", "has_screen": True, "app": "Plex", "track": "Plex", "volume": 20, "muted": False},
    "commands": [
        "turn_on", "turn_off", "toggle", "play", "pause", "next", "previous", "volume_up",
        "volume_down", "mute", "home", "back", "launch_app",
    ],
    "available": True, "room": "Büro", "rooms": ["Büro"],
}
KAMERA = {
    "id": "unifi_protect.cam_garten", "kind": "camera", "name": "Garten", "integration": "unifi_protect",
    "state": {"state": "online"}, "commands": [], "available": True, "room": "Garten", "rooms": ["Garten"],
}
SAUGER = {
    "id": "roborock.s8", "kind": "vacuum", "name": "Sauger", "integration": "roborock",
    "state": {"state": "charging", "battery": 97},
    "commands": ["start", "pause", "stop", "dock", "locate", "clean_rooms"],
    "available": True, "room": "Flur", "rooms": ["Flur"],
}
SCHLOSS = {
    "id": "nuki.123456789", "kind": "lock", "name": "Haustür", "integration": "nuki",
    "state": {"state": "locked"}, "commands": ["unlock", "lock", "unlatch"],
    "available": True, "room": "Flur", "rooms": ["Flur"], "native_kind": "lock",
}
# integrations/alarm.py: die Anlage führt «turn_on», «turn_off» und «toggle».
ALARM = {
    "id": "alarm.anlage", "kind": "alarm", "name": "Alarmanlage", "integration": "alarm",
    "state": {"state": "unscharf", "mode": None},
    "commands": ["disarm", "arm_night", "arm_away", "arm_vacation", "arm", "turn_on", "turn_off", "toggle", "panic"],
    "available": True, "room": None, "rooms": [], "native_kind": "alarm",
}
# integrations/brand.py: dieselbe Art, aber keine Alarmanlage.
BRAND = {
    "id": "brand.anlage", "kind": "alarm", "name": "Brandmeldeanlage", "integration": "brand",
    "state": {"state": "ruhe"}, "commands": ["quittieren", "stumm", "probealarm"],
    "available": True, "room": None, "rooms": [],
}
# integrations/hue.py: eine auf der Bridge gespeicherte Lichtszene.
HUE_SZENE = {
    "id": "hue.scene_ab12", "kind": "scene", "name": "Entspannen", "integration": "hue",
    "state": {"state": "idle", "lights": [HUE_ID]}, "commands": ["activate"],
    "available": True, "room": "Wohnzimmer", "rooms": ["Wohnzimmer"],
}

ALLE = [
    LICHT, DIMMER, HUE, STECKDOSE, STORE, OVERKIZ, FUEHLER, LUEGNER, HM_KLIMA, HM_FEUCHTE, FENSTER,
    BEWEGUNG, LAUTSPRECHER, FERNSEHER, KAMERA, SAUGER, SCHLOSS, ALARM, BRAND, HUE_SZENE,
]

# Szenen des Hubs in der Form von Scene.as_dict() (core/scenes.py).
KINO = {
    "id": "kino", "name": "Kino", "room": "Wohnzimmer",
    "actions": [
        {"entity_id": "demo.light_livingroom", "command": "turn_off", "data": {}},
        {"command": "wait", "data": {"seconds": 3}},
        {"entity_id": "demo.cover_livingroom", "command": "close", "data": {}},
    ],
    "entity_ids": ["demo.light_livingroom", "demo.cover_livingroom"],
}
GEHEN = {
    "id": "gehen", "name": "Ich gehe", "room": None,
    "actions": [
        {"entity_id": "demo.light_livingroom", "command": "turn_off", "data": {}},
        {"entity_id": "nuki.123456789", "command": "lock", "data": {}},
    ],
    "entity_ids": ["demo.light_livingroom", "nuki.123456789"],
}
SCHARF = {
    "id": "nacht", "name": "Gute Nacht", "room": None,
    "actions": [{"entity_id": "alarm.anlage", "command": "arm_night", "data": {}}],
    "entity_ids": ["alarm.anlage"],
}
ELTERN = {
    "id": "eltern", "name": "Eltern schlafen", "room": "Schlafzimmer",
    "actions": [{"entity_id": "demo.light_bedroom", "command": "turn_off", "data": {}}],
    "entity_ids": ["demo.light_bedroom"],
}
SZENEN = [KINO, GEHEN, SCHARF, ELTERN]

# Was ein Kind mit Raumschranke sieht: nur das Wohnzimmer.
KIND_SIEHT = [g for g in ALLE if g.get("room") == "Wohnzimmer"]


def hash4(text: str) -> str:
    return hashlib.sha1(text.encode()).hexdigest()[:4]


def mit(geraet: dict, **zustand) -> dict:
    """Dasselbe Gerät mit geändertem Zustand."""
    return {**geraet, "state": {**geraet["state"], **zustand}}


def schritte(domain: str, service: str, data: dict, geraete=ALLE, szenen=SZENEN) -> list[tuple]:
    """Die Schritte eines Dienstaufrufs als schlichte Tupel."""
    return [
        (s.entity_id, s.command, s.data) if isinstance(s, h.Geraetebefehl) else ("szene", s.scene_id)
        for s in h.dienst(domain, service, data, geraete, szenen)
    ]


def absage(domain: str, service: str, data: dict, geraete=ALLE, szenen=SZENEN) -> h.Abgelehnt:
    with pytest.raises(h.Abgelehnt) as gefangen:
        h.dienst(domain, service, data, geraete, szenen)
    return gefangen.value


# ── Kennungen ───────────────────────────────────────────────────────────


def test_a_plain_hub_id_becomes_kind_dot_integration_and_name():
    assert h.kennung(LICHT) == "light.demo_light_livingroom"
    assert h.kennung(STECKDOSE) == "switch.demo_switch_coffee"
    assert h.kennung(ALARM) == "alarm_control_panel.alarm_anlage"


def test_a_hue_uuid_with_hyphens_gets_a_hash_suffix_from_the_hub_id():
    assert h.kennung(HUE) == f"light.hue_3f2a9c1e_7b4d_4e2a_9f10_5c6d7e8f9a0b_{hash4(HUE_ID)}"
    # Festgenagelt: Die Kennung steht im gespeicherten Plan. Wer die
    # Regel ändert, zieht jedem Gerät im Haus den Namen weg.
    assert h.kennung(HUE) == "light.hue_3f2a9c1e_7b4d_4e2a_9f10_5c6d7e8f9a0b_4fb4"


def test_a_homematic_id_in_capitals_gets_a_hash_suffix_because_lowercasing_changed_it():
    assert h.kennung(HM_KLIMA) == "sensor.homematic_0006d8a9b12345_1_d3f8"


def test_a_homematic_id_with_hyphen_space_and_colon_is_cleaned_to_single_underscores():
    rollladen = {"id": "homematic.HmIP-BROLL 0011:1", "kind": "cover", "integration": "homematic"}
    assert h.kennung(rollladen) == "cover.homematic_hmip_broll_0011_1_3a31"


def test_an_overkiz_id_with_three_underscores_is_collapsed_and_gets_a_hash_suffix():
    assert h.kennung(OVERKIZ) == "cover.overkiz_io_1234_5678_9012_12345678_1ada"


def test_every_id_has_only_lowercase_letters_digits_and_underscores():
    for geraet in ALLE:
        ha_id = h.kennung(geraet)
        if ha_id is not None:
            assert re.fullmatch(r"[a-z_]+\.[a-z0-9]+(_[a-z0-9]+)*", ha_id), ha_id


def test_hue_sync_can_never_fall_onto_an_id_of_hue():
    sync = {"id": "hue_sync.wohnzimmer", "kind": "switch", "integration": "hue_sync"}
    hue = {"id": "hue.sync_wohnzimmer", "kind": "switch", "integration": "hue"}
    assert h.kennung(hue) == "switch.hue_sync_wohnzimmer"
    assert h.kennung(sync) == f"switch.hue_sync_wohnzimmer_{hash4('hue_sync.wohnzimmer')}"


def test_an_integration_with_an_underscore_in_its_name_always_gets_the_hash_suffix():
    assert h.kennung(KAMERA) == f"camera.unifi_protect_cam_garten_{hash4('unifi_protect.cam_garten')}"
    assert h.kennung(LAUTSPRECHER) == f"media_player.google_cast_kueche_{hash4('google_cast.kueche')}"


def test_two_hub_ids_that_clean_to_the_same_text_stay_apart():
    gross = {"id": "homematic.ABC_1", "kind": "switch"}
    klein = {"id": "homematic.abc_1", "kind": "switch"}
    assert h.kennung(klein) == "switch.homematic_abc_1"
    assert h.kennung(gross) != h.kennung(klein)


def test_an_id_without_a_dot_can_never_fall_onto_a_real_one():
    # Der Hub vergibt keine solche Kennung; käme doch eine, sähe «demo_x»
    # gesäubert genau aus wie «demo.x».
    ohne_punkt = {"id": "demo_light_livingroom", "kind": "light"}
    assert h.kennung(ohne_punkt) == f"light.demo_light_livingroom_{hash4('demo_light_livingroom')}"
    assert h.kennung(ohne_punkt) != h.kennung(LICHT)


def test_the_id_of_a_device_does_not_depend_on_the_other_devices_or_their_order():
    allein = {g["id"]: h.kennung(g) for g in ALLE if h.kennung(g)}
    assert h.kennbuch(ALLE) == allein
    assert h.kennbuch(list(reversed(ALLE))) == allein
    assert h.kennbuch(KIND_SIEHT) == {k: v for k, v in allein.items() if k in {g["id"] for g in KIND_SIEHT}}


def test_a_socket_with_a_printer_is_a_switch_even_if_it_reports_itself_as_a_light():
    # Punkt 757: Es zählt die heutige Art, nicht die gemeldete - sonst
    # schaltet «alle Lichter im Raum» den Drucker.
    drucker = {**LICHT, "id": "hue.dose", "kind": "switch", "native_kind": "light", "name": "K2 Plus"}
    assert h.kennung(drucker) == "switch.hue_dose"


def test_a_socket_with_a_lamp_plugged_in_is_a_light():
    lampe = {**STECKDOSE, "kind": "light", "native_kind": "switch"}
    assert h.kennung(lampe) == "light.demo_switch_coffee"


def test_weather_grill_buttons_calendars_alerts_and_timers_stay_out():
    for art in ("weather", "appliance", "button", "calendar", "alert", "timer", "person", ""):
        assert h.kennung({"id": f"demo.ding_{art}", "kind": art, "name": "Ding"}) is None, art


def test_a_device_that_was_combined_into_another_stays_out():
    assert h.kennung({**LICHT, "combined_into": "group.wohnzimmer"}) is None
    assert h.abbild({**LICHT, "combined_into": "group.wohnzimmer"}) is None


def test_the_fire_alarm_panel_stays_out_but_the_alarm_system_is_a_panel():
    assert h.kennung(BRAND) is None
    assert h.zustand(BRAND) is None
    assert h.kennung(ALARM) == "alarm_control_panel.alarm_anlage"


def test_a_device_without_an_id_is_not_mapped():
    assert h.kennung({"kind": "light", "name": "Namenlos"}) is None


def test_the_kennbuch_lists_only_main_ids_of_mapped_devices():
    buch = h.kennbuch(ALLE)
    assert buch["demo.temp_livingroom"] == "sensor.demo_temp_livingroom"
    assert "brand.anlage" not in buch
    assert set(buch) == {g["id"] for g in ALLE} - {"brand.anlage"}
    # Die abgeleiteten Fühler stehen nicht darin - sie haben keine eigene
    # Hub-Kennung, zu der man sie nachschlagen könnte.
    assert h.fuehler_kennung("demo.temp_livingroom", "humidity") not in buch.values()
    assert h.fuehler_kennung("demo.switch_coffee", "power") not in buch.values()


def test_a_derived_sensor_carries_the_field_and_its_own_hash():
    assert h.fuehler_kennung("demo.temp_livingroom", "humidity") == (
        f"sensor.demo_temp_livingroom_humidity_{hash4('demo.temp_livingroom#humidity')}"
    )


def test_a_derived_humidity_sensor_never_collides_with_homematics_own_humidity_entity():
    # Homematic legt «…_1_humidity» selbst an, und das Feld «humidity» am
    # Temperaturfühler «…_1» ergäbe ohne Anhang denselben Namen.
    stand = h.stand([HM_KLIMA, HM_FEUCHTE], [], [], START, LAT, LON)
    fuehler = [k for k in stand["states"] if k.startswith("sensor.")]
    assert len(fuehler) == len(set(fuehler)) == 3
    assert h.kennung(HM_FEUCHTE) in fuehler
    assert h.fuehler_kennung(HM_KLIMA["id"], "humidity") in fuehler


def test_a_hub_scene_gets_the_prefix_szene_and_a_hash_only_when_cleaned():
    assert h.szenen_kennung("kino") == "scene.szene_kino"
    assert h.szenen_kennung("ps-zocken") == f"scene.szene_ps_zocken_{hash4('ps-zocken')}"


def test_a_hub_scene_can_not_collide_with_a_scene_of_the_bridge():
    assert h.szenen_kennung("hue_scene_ab12") != h.kennung(HUE_SZENE) == "scene.hue_scene_ab12"


# ── Bereiche ────────────────────────────────────────────────────────────


def test_a_room_in_lowercase_with_umlauts_is_only_transliterated():
    assert h.bereich_id("büro") == "raum_buero"
    assert h.bereich_id("strasse") == "raum_strasse"
    # Das scharfe S kommt in Raumnamen aus Deutschland vor.
    assert h.bereich_id("grünweiß") == "raum_gruenweiss"


def test_a_room_with_a_capital_letter_gets_a_hash_suffix_from_its_full_name():
    assert h.bereich_id("Wohnzimmer") == f"raum_wohnzimmer_{hash4('Wohnzimmer')}"
    assert h.bereich_id("Kinderzimmer 1") == f"raum_kinderzimmer_1_{hash4('Kinderzimmer 1')}"


def test_buero_with_and_without_umlaut_are_two_different_areas():
    assert h.bereich_id("Büro") != h.bereich_id("Buero")
    assert h.bereich_id("Büro").startswith("raum_buero_")


def test_a_room_name_without_any_usable_character_still_gets_an_id():
    assert h.bereich_id("!!!") == f"raum_{hash4('!!!')}"


def test_areas_carry_the_name_and_no_floor():
    areas = h.bereiche(["Wohnzimmer", "büro", "", "Wohnzimmer"])
    assert list(areas) == [h.bereich_id("Wohnzimmer"), "raum_buero"]
    assert areas["raum_buero"] == {
        "area_id": "raum_buero", "name": "büro", "floor_id": None, "icon": None, "picture": None,
    }


# ── Zustand: gemeinsame Regeln ──────────────────────────────────────────


def test_every_state_is_a_string_and_carries_the_home_assistant_frame():
    for geraet in ALLE:
        zustand = h.zustand(geraet, START)
        if zustand is None:
            continue
        assert set(zustand) == {"entity_id", "state", "attributes", "last_changed", "last_updated"}
        assert isinstance(zustand["state"], str) and zustand["state"], geraet["id"]
        assert zustand["attributes"]["friendly_name"] == geraet["name"]
        assert ISO.match(zustand["last_changed"]) and ISO.match(zustand["last_updated"])


def test_nothing_one_can_operate_is_ever_unknown_while_it_is_reachable():
    # «unknown» sperrt in NeonPlan jeden Knopf - auch wenn der Hub den
    # Zustand wirklich nicht kennt.
    for geraet in (LICHT, STECKDOSE, STORE, OVERKIZ, LAUTSPRECHER, FERNSEHER, SAUGER, SCHLOSS, ALARM, HUE_SZENE):
        for unklar in ("unknown", None, "", "etwas_neues"):
            assert h.zustand(mit(geraet, state=unklar), START)["state"] not in ("unknown", "unavailable")


def test_the_last_change_of_the_hub_becomes_an_iso_time():
    zustand = h.zustand(FUEHLER, START)
    assert zustand["last_changed"] == zustand["last_updated"] == "2026-05-28T20:26:40+00:00"


def test_without_a_known_last_change_the_fixed_time_of_the_caller_stands_in():
    assert h.zustand(LICHT, START)["last_changed"] == START_ISO
    assert h.zustand(LICHT)["last_changed"] == h.URZEIT


def test_a_fixed_time_without_a_timezone_is_refused():
    with pytest.raises(ValueError):
        h.zustand(LICHT, datetime(2026, 12, 8, 6, 0))


def test_a_silent_device_is_unavailable_and_loses_its_stale_values():
    zustand = h.zustand({**LICHT_AN, "available": False}, START)
    assert zustand["state"] == "unavailable"
    assert "brightness" not in zustand["attributes"] and "color_mode" not in zustand["attributes"]
    assert zustand["attributes"]["supported_color_modes"] == ["rgb", "color_temp"]
    assert h.zustand({**STORE, "available": False}, START)["state"] == "unavailable"
    assert h.zustand({**FUEHLER, "available": False}, START)["state"] == "unavailable"


def test_an_overkiz_blind_the_gateway_reports_absent_stays_drivable():
    # integrations/overkiz.py: «Nicht erreichbar» heisst dort «hat sich
    # länger nicht gemeldet», nicht «kann nichts empfangen» - ein Befehl
    # kommt meistens trotzdem an, und danach gilt die Store wieder als da.
    # «unavailable» sperrte in NeonPlan Auf, Stopp und Zu: Die Store blieb
    # gesperrt, bis ein Befehl durchkam, und genau den bot das Bild nicht an.
    abwesend = {**OVERKIZ, "available": False, "state": {"state": "closed", "position": 0}}
    zustand = h.zustand(abwesend, START)
    assert zustand["state"] == "closed"
    assert zustand["attributes"]["supported_features"] == 1 | 2 | 4 | 8
    # Die letzte Stellung bleibt weg: Wie alt sie ist, weiss niemand.
    assert "current_position" not in zustand["attributes"]
    assert h.zustand({**abwesend, "state": {"state": "unknown"}}, START)["state"] == "open"
    assert schritte("cover", "open_cover", {"entity_id": zustand["entity_id"]}, [abwesend], []) == [
        (OVERKIZ_ID, "open", {})
    ]
    # Nur Overkiz: Bei jeder anderen Store heisst «nicht erreichbar», was es sagt.
    assert h.zustand({**abwesend, "id": "demo.cover_x", "integration": "demo"}, START)["state"] == "unavailable"
    # Und nur die Store: Ein Fühler am selben Gateway misst nichts, solange er schweigt.
    fuehler = {**FUEHLER, "id": "overkiz.sonne", "integration": "overkiz", "available": False}
    assert h.zustand(fuehler, START)["state"] == "unavailable"


# ── Zustand: Licht und Schalter ─────────────────────────────────────────


def test_a_light_that_is_off_says_off_and_claims_no_brightness():
    zustand = h.zustand(LICHT, START)
    assert zustand["state"] == "off"
    assert "brightness" not in zustand["attributes"] and "color_temp_kelvin" not in zustand["attributes"]


def test_brightness_goes_from_percent_to_the_255_scale():
    assert h.zustand(LICHT_AN, START)["attributes"]["brightness"] == 102
    assert h.zustand(mit(LICHT_AN, brightness=100), START)["attributes"]["brightness"] == 255
    assert "brightness" not in h.zustand(mit(LICHT_AN, brightness=None), START)["attributes"]


def test_the_colour_modes_follow_the_commands_of_the_lamp():
    assert h.zustand(LICHT, START)["attributes"]["supported_color_modes"] == ["rgb", "color_temp"]
    assert h.zustand(DIMMER, START)["attributes"]["supported_color_modes"] == ["brightness"]
    nur_an = {**DIMMER, "commands": ["turn_on", "turn_off"]}
    assert h.zustand(nur_an, START)["attributes"]["supported_color_modes"] == ["onoff"]
    assert h.zustand(nur_an, START)["attributes"]["color_mode"] == "onoff"
    assert h.zustand(DIMMER, START)["attributes"]["color_mode"] == "brightness"


def test_a_hue_lamp_set_to_white_shows_its_white_tone_and_not_the_old_colour():
    # Die Bridge behält die letzte Farbe (#ff0000), auch wenn die Lampe
    # längst weiss leuchtet. NeonPlan malt `rgb_color`, wenn es dasteht.
    attribute = h.zustand(HUE, START)["attributes"]
    assert attribute["color_mode"] == "color_temp"
    assert attribute["color_temp_kelvin"] == 2732
    assert "rgb_color" not in attribute


def test_a_hue_lamp_set_to_a_colour_shows_the_colour_and_no_white_tone():
    attribute = h.zustand(mit(HUE, color_mode="farbe", color="#ff8800"), START)["attributes"]
    assert attribute["color_mode"] == "rgb"
    assert attribute["rgb_color"] == [255, 136, 0]
    assert "color_temp_kelvin" not in attribute


def test_a_lamp_with_only_a_white_tone_is_in_colour_temperature_mode():
    attribute = h.zustand(LICHT_AN, START)["attributes"]
    assert attribute["color_mode"] == "color_temp" and attribute["color_temp_kelvin"] == 2703


def test_a_lamp_with_only_a_colour_is_in_rgb_mode():
    attribute = h.zustand(mit(LICHT_AN, color="#00ff00", color_temp=None), START)["attributes"]
    assert attribute["color_mode"] == "rgb" and attribute["rgb_color"] == [0, 255, 0]


def test_a_lamp_with_colour_and_white_tone_but_no_word_which_one_claims_neither():
    attribute = h.zustand(mit(LICHT_AN, color="#00ff00", color_temp=300), START)["attributes"]
    assert attribute["color_mode"] == "brightness"
    assert "rgb_color" not in attribute and "color_temp_kelvin" not in attribute


def test_a_tuya_lamp_set_to_white_shows_its_white_tone_and_not_the_old_colour():
    # integrations/tuya_logic.py: Tuya meldet nur den geänderten Punkt -
    # die alte Farbe bleibt stehen, und welcher gilt, sagt `mode`.
    tuya = {**LICHT, "id": "tuya.stripe", "integration": "tuya", "name": "Lichtband"}
    weiss = {**tuya, "state": {"state": "on", "brightness": 50, "color": "#0000ff", "color_temp": 250, "mode": "white"}}
    attribute = h.zustand(weiss, START)["attributes"]
    assert attribute["color_mode"] == "color_temp" and attribute["color_temp_kelvin"] == 4000
    assert "rgb_color" not in attribute


def test_a_tuya_lamp_set_to_a_colour_shows_the_colour_and_no_white_tone():
    tuya = {**LICHT, "id": "tuya.stripe", "integration": "tuya", "name": "Lichtband"}
    farbig = {**tuya, "state": {"state": "on", "color": "#0000ff", "color_temp": 250, "mode": "colour"}}
    attribute = h.zustand(farbig, START)["attributes"]
    assert attribute["color_mode"] == "rgb" and attribute["rgb_color"] == [0, 0, 255]
    assert "color_temp_kelvin" not in attribute


def test_a_tuya_lamp_playing_a_scene_claims_neither_colour_nor_white_tone():
    tuya = {**LICHT, "id": "tuya.stripe", "integration": "tuya", "name": "Lichtband"}
    spielt = {**tuya, "state": {"state": "on", "color": "#0000ff", "color_temp": 250, "mode": "scene"}}
    attribute = h.zustand(spielt, START)["attributes"]
    assert "rgb_color" not in attribute and "color_temp_kelvin" not in attribute


def test_the_word_of_the_hub_wins_over_the_mode_field_of_another_integration():
    # Die Alarmanlage und Twinkly führen auch ein Feld `mode` - bei einer
    # Lampe mit `color_mode` hat es nichts zu sagen.
    attribute = h.zustand(mit(HUE, mode="colour"), START)["attributes"]
    assert attribute["color_mode"] == "color_temp" and "rgb_color" not in attribute


def test_the_colour_temperature_limits_are_left_out_because_the_hub_does_not_know_them():
    attribute = h.zustand(HUE, START)["attributes"]
    assert "min_color_temp_kelvin" not in attribute and "max_color_temp_kelvin" not in attribute


def test_a_switch_is_on_or_off():
    assert h.zustand(STECKDOSE, START)["state"] == "on"
    assert h.zustand(mit(STECKDOSE, state="off"), START)["state"] == "off"


# ── Zustand: Storen ─────────────────────────────────────────────────────


def test_a_partly_open_cover_is_open_with_its_position_and_tilt():
    zustand = h.zustand(STORE, START)
    assert zustand["state"] == "open"
    assert zustand["attributes"]["current_position"] == 40
    assert zustand["attributes"]["current_tilt_position"] == 70


def test_a_closed_cover_is_closed():
    assert h.zustand(mit(STORE, state="closed", position=0), START)["state"] == "closed"


def test_an_overkiz_cover_after_a_restart_is_open_without_a_position_and_stays_drivable():
    zustand = h.zustand(OVERKIZ, START)
    assert zustand["state"] == "open"
    assert "current_position" not in zustand["attributes"]
    assert zustand["attributes"]["supported_features"] == 1 | 2 | 4 | 8


def test_the_cover_features_follow_its_commands():
    def bits(*befehle: str) -> int:
        return h.zustand({**STORE, "commands": list(befehle)}, START)["attributes"]["supported_features"]

    assert bits("open", "close") == 3
    assert bits("open", "close", "stop") == 11
    assert bits("open", "close", "stop", "set_position", "set_tilt") == 143
    assert bits() == 0


def test_a_cover_that_only_knows_positions_can_still_open_and_close():
    zustand = h.zustand({**STORE, "commands": ["set_position"]}, START)
    assert zustand["attributes"]["supported_features"] == 1 | 2 | 4


def test_a_cover_never_offers_the_tilt_buttons_home_assistant_has_services_for():
    # Die Bits 16, 32 und 64 brächten Lamellenknöpfe mit Diensten, die es
    # im Hub nicht gibt.
    for geraet in (STORE, OVERKIZ, {**STORE, "commands": ["set_tilt"]}):
        assert h.zustand(geraet, START)["attributes"]["supported_features"] & (16 | 32 | 64) == 0


def test_an_awning_and_a_garage_door_are_recognised_by_their_name():
    assert h.zustand({**STORE, "name": "Markise Terrasse"}, START)["attributes"]["device_class"] == "awning"
    assert h.zustand({**STORE, "name": "Garagentor"}, START)["attributes"]["device_class"] == "garage"
    assert "device_class" not in h.zustand(STORE, START)["attributes"]


# ── Zustand: Fühler und Melder ──────────────────────────────────────────


def test_a_sensor_value_is_a_string_with_unit_class_and_measurement():
    zustand = h.zustand(FUEHLER, START)
    assert zustand["state"] == "21.5"
    assert zustand["attributes"]["unit_of_measurement"] == "°C"
    assert zustand["attributes"]["device_class"] == "temperature"
    assert zustand["attributes"]["state_class"] == "measurement"


@pytest.mark.parametrize("unsinn", UNSINN)
def test_the_lying_sensor_of_the_gremlin_is_unknown_instead_of_nonsense(unsinn):
    zustand = h.zustand(mit(LUEGNER, state=unsinn), START)
    assert zustand["state"] == "unknown"
    assert "state_class" not in zustand["attributes"]


def test_the_lying_sensor_is_a_number_again_once_it_measures():
    assert h.zustand(LUEGNER, START)["state"] == "21.0"


def test_a_cold_but_possible_temperature_is_not_thrown_away():
    assert h.zustand(mit(LUEGNER, state=-18.5), START)["state"] == "-18.5"


def test_a_measurement_does_not_drag_a_floating_point_tail_along():
    assert h.zustand(mit(FUEHLER, state=21.400000000000002), START)["state"] == "21.4"
    assert h.zustand(mit(HM_FEUCHTE, state=51), START)["state"] == "51"


# Ein fehlerhafter oder böswilliger Absender am eigenen MQTT-Broker kann
# Zahlen schicken, die ausserhalb des Rechenbereichs liegen
# (integrations/mqtt.py reicht ``Power`` unverändert durch). Eine ganze
# Zahl über 1.8e308 wirft schon bei ``math.isfinite``, ein Wert wie 1e306
# erst beim Umrechnen. Ein solches Gerät darf nicht das ganze Haus kosten.
KRUMME_ZAHLEN = [
    pytest.param(mit(STECKDOSE, power=10**400), id="power-ganze-zahl-mit-401-stellen"),
    pytest.param(mit(HM_KLIMA, humidity=10**400), id="humidity-ganze-zahl-mit-401-stellen"),
    pytest.param(mit(FUEHLER, state=10**400), id="fuehler-ganze-zahl-mit-401-stellen"),
    pytest.param({**FUEHLER, "last_change": 10**400}, id="last_change-ganze-zahl-mit-401-stellen"),
    pytest.param(mit(LICHT_AN, brightness=10**400), id="helligkeit-ganze-zahl-mit-401-stellen"),
    pytest.param(mit(LICHT_AN, brightness=1e306), id="helligkeit-1e306-an-brennender-lampe"),
    pytest.param(mit(LICHT_AN, color_temp=1e-320), id="weisston-nahe-null"),
]


@pytest.mark.parametrize("krumm", KRUMME_ZAHLEN)
def test_a_number_outside_the_range_of_calculation_is_no_measurement_and_no_crash(krumm):
    gesund = mit(DIMMER, state="on")
    krumm = {**krumm, "id": "probe.krumm"}
    assert h.abbild(krumm, START) is not None
    stand = h.stand([gesund, krumm], [], [], START, LAT, LON, START)
    assert h.kennung(gesund) in stand["states"]
    assert h.kennung(krumm) in stand["states"]


def test_a_huge_number_in_a_derived_field_leaves_that_sensor_out_and_keeps_the_device():
    krumm = mit(STECKDOSE, power=10**400)
    bild = h.abbild(krumm, START)
    assert bild is not None
    assert set(bild["teile"]) == {h.kennung(krumm)}
    assert bild["teile"][h.kennung(krumm)]["state"]["state"] == "on"


def test_a_huge_whole_number_as_the_main_value_of_a_sensor_is_unknown():
    assert h.zustand(mit(FUEHLER, state=10**400), START)["state"] == "unknown"
    assert h.zustand(mit(FUEHLER, state=-(10**400)), START)["state"] == "unknown"


def test_a_brightness_beyond_the_range_of_calculation_lights_fully_instead_of_raising():
    attribute = h.zustand(mit(LICHT_AN, brightness=1e306), START)["attributes"]
    assert attribute["brightness"] == 255
    assert h.zustand(mit(LICHT_AN, brightness=-5), START)["attributes"]["brightness"] == 0


def test_a_white_tone_so_small_that_it_has_no_kelvin_is_left_out():
    attribute = h.zustand(mit(LICHT_AN, color_temp=1e-320), START)["attributes"]
    assert "color_temp_kelvin" not in attribute
    assert h.zustand(mit(LICHT_AN, color_temp=370), START)["attributes"]["color_temp_kelvin"] == 2703


def test_a_bool_is_still_no_number_and_nan_and_inf_are_still_no_measurement():
    assert h._zahl(True) is None and h._zahl(False) is None
    assert h._zahl(float("nan")) is None and h._zahl(float("inf")) is None
    assert h._zahl(10**400) is None and h._zahl(-(10**400)) is None
    assert h._zahl(5) == 5.0 and h._zahl(21.5) == 21.5
    assert h._unsinn(10**400) and h._unsinn(float("inf")) and not h._unsinn(21)
    assert not h._unsinn(True)


def test_a_service_call_with_a_huge_number_becomes_a_sentence_and_not_an_error():
    daten = {"entity_id": h.kennung(LICHT_AN), "brightness": 10**400}
    ergebnis = dict(h.dienst_je_geraet("light", "turn_on", daten, ALLE, SZENEN))
    nein = ergebnis[h.kennung(LICHT_AN)]
    assert isinstance(nein, h.Abgelehnt) and nein.code == "invalid_format"
    daten = {"entity_id": h.kennung(LICHT_AN), "brightness_pct": 10**400}
    nein = dict(h.dienst_je_geraet("light", "turn_on", daten, ALLE, SZENEN))[h.kennung(LICHT_AN)]
    assert isinstance(nein, h.Abgelehnt) and nein.code == "invalid_format"


@pytest.mark.parametrize(
    ("einheit", "klasse"),
    # «hPa»: Der Luftdruck einer Homematic-Wetterstation kommt mit Einheit,
    # aber ohne Klasse (UNIT_BY_DATAPOINT in homematic_channels.py).
    [("°C", "temperature"), ("lx", "illuminance"), ("W", "power"), ("ppm", "carbon_dioxide"),
     ("hPa", "pressure")],
)
def test_without_a_reported_class_the_unit_tells_what_a_sensor_measures(einheit, klasse):
    fuehler = {**LUEGNER, "name": "Fühler", "state": {"state": 12, "unit": einheit}}
    assert h.zustand(fuehler, START)["attributes"]["device_class"] == klasse


def test_a_percent_value_is_humidity_only_when_the_name_says_so():
    prozent = {**LUEGNER, "id": "gremlin.sensor_wild", "name": "Wild", "state": {"state": 50.0, "unit": "%"}}
    assert "device_class" not in h.zustand(prozent, START)["attributes"]
    feuchte = {**prozent, "name": "Feuchte Keller"}
    assert h.zustand(feuchte, START)["attributes"]["device_class"] == "humidity"


def test_a_class_home_assistant_does_not_know_is_left_out_and_not_guessed_from_the_unit():
    # Homematic meldet die Funkauslastung als «duty_cycle» in Prozent.
    funk = {**LUEGNER, "name": "Funk Feuchtraum", "state": {"state": 12, "unit": "%", "device_class": "duty_cycle"}}
    assert "device_class" not in h.zustand(funk, START)["attributes"]


def test_a_contact_becomes_window_or_door_by_the_choice_at_the_device():
    assert h.zustand(FENSTER, START)["attributes"]["device_class"] == "opening"
    assert h.zustand({**FENSTER, "contact_kind": "window"}, START)["attributes"]["device_class"] == "window"
    assert h.zustand({**FENSTER, "contact_kind": "door"}, START)["attributes"]["device_class"] == "door"


def test_the_choice_at_the_device_wins_over_the_class_a_contact_reports():
    # Wie `kontaktArt` in der App: Was jemand eingetragen hat, gilt - sonst
    # hiesse derselbe Kontakt in der App «Fenster» und im 3D-Haus «Tür».
    tuer = mit(FENSTER, device_class="door")
    assert h.zustand(tuer, START)["attributes"]["device_class"] == "door"
    assert h.zustand({**tuer, "contact_kind": "window"}, START)["attributes"]["device_class"] == "window"
    tor = mit(FENSTER, device_class="garage")
    assert h.zustand(tor, START)["attributes"]["device_class"] == "garage_door"


def test_a_choice_left_over_at_a_motion_sensor_does_not_make_it_a_window():
    melder = {**BEWEGUNG, "contact_kind": "window"}
    assert h.zustand(melder, START)["attributes"]["device_class"] == "motion"


def test_a_contact_without_a_reported_class_is_known_by_its_name_as_everywhere_in_the_house():
    # Dieselbe Regel wie `open_contacts` (core/watchrules.py) und
    # `istKontakt` (App): Der Wächter meldet «Fenster Bad steht offen» -
    # dann darf es im 3D-Haus kein namenloser Melder sein.
    ohne_klasse = {**FENSTER, "name": "Fenster Bad", "state": {"state": "on"}}
    assert h.zustand(ohne_klasse, START)["attributes"]["device_class"] == "opening"
    assert h.zustand({**ohne_klasse, "contact_kind": "window"}, START)["attributes"]["device_class"] == "window"


def test_a_sensor_without_a_class_whose_name_says_nothing_gets_no_class():
    # Ein Melder, der keine Klasse meldet und dessen Name weder Fenster
    # noch Tür sagt - auch eine Wahl am Gerät macht daraus kein Fenster.
    # (Die Personen der Anwesenheit sind kein solcher Fall: Sie melden
    # «presence», siehe test_a_person_at_home_is_a_presence_sensor_that_is_on.)
    zone = {**FENSTER, "id": "geofence.zuhause", "name": "Zuhause", "state": {"state": "on"}}
    assert "device_class" not in h.zustand(zone, START)["attributes"]
    assert "device_class" not in h.zustand({**zone, "contact_kind": "door"}, START)["attributes"]


def test_motion_smoke_and_water_keep_their_class():
    assert h.zustand(BEWEGUNG, START)["state"] == "on"
    for klasse in ("motion", "occupancy", "presence", "smoke", "moisture", "gas"):
        melder = mit(BEWEGUNG, device_class=klasse)
        assert h.zustand(melder, START)["attributes"]["device_class"] == klasse


def test_a_person_at_home_is_a_presence_sensor_that_is_on():
    # integrations/geofence.py legt je Person einen Melder der Klasse
    # «presence» an, und der sagt nie «on»: Sein Zustand ist «home»,
    # «away», ein Ortsname oder «unknown» (core/presence.py). Alles ausser
    # «on» wurde «off» - zuhause, weg und in der Schule sahen im Bild
    # gleich aus, nämlich nach «niemand da».
    def person(lage: str, **mehr) -> dict:
        return {
            "id": "geofence.stefan", "kind": "binary_sensor", "name": "Stefan", "integration": "geofence",
            "state": {"state": lage, "device_class": "presence", "place": None, **mehr}, "commands": [],
            "available": True, "room": None, "rooms": [],
        }

    zuhause = h.zustand(person("home", place="home"), START)
    assert zuhause["state"] == "on" and zuhause["attributes"]["device_class"] == "presence"
    assert h.zustand(person("Home "), START)["state"] == "on"
    assert h.zustand(person("away"), START)["state"] == "off"
    assert h.zustand(person("schule", place="schule"), START)["state"] == "off"
    assert h.zustand(person("unknown"), START)["state"] == "unknown"
    # Die Sammelfrage «Jemand zuhause» sagt selbst «on» und «off».
    jemand = {**person("on"), "id": "geofence.anyone_home", "name": "Jemand zuhause"}
    assert h.zustand(jemand, START)["state"] == "on"
    assert h.zustand(mit(jemand, state="off"), START)["state"] == "off"
    # Nur bei dieser Klasse: «home» ist kein Wort eines Bewegungsmelders
    # oder Fensterkontakts, und dort bleibt ein fremdes Wort «off».
    assert h.zustand(mit(BEWEGUNG, state="home"), START)["state"] == "off"
    assert h.zustand(mit(FENSTER, state="home"), START)["state"] == "off"


def test_a_window_contact_that_has_not_reported_yet_is_unknown_and_not_closed():
    assert h.zustand(mit(FENSTER, state="unknown"), START)["state"] == "unknown"
    assert h.zustand(mit(FENSTER, state=None), START)["state"] == "unknown"


# ── Zustand: Abspieler, Kamera, Sauger ──────────────────────────────────


def test_a_playing_speaker_shows_volume_title_artist_and_app():
    zustand = h.zustand(LAUTSPRECHER, START)
    assert zustand["state"] == "playing"
    assert zustand["attributes"] | {"friendly_name": ""} == {
        "friendly_name": "", "device_class": "speaker", "supported_features": 1 | 4 | 8 | 16 | 32 | 256 | 16384,
        "volume_level": 0.35, "is_volume_muted": False, "media_title": "Lied",
        "media_artist": "Band", "app_name": "Spotify",
    }


def test_no_picture_of_a_foreign_server_ever_reaches_the_page():
    assert "entity_picture" not in h.zustand(LAUTSPRECHER, START)["attributes"]
    assert "bilder.example" not in str(h.abbild(LAUTSPRECHER, START))


def test_a_device_with_a_screen_is_a_tv():
    assert h.zustand(FERNSEHER, START)["attributes"]["device_class"] == "tv"
    assert h.zustand(FERNSEHER, START)["state"] == "on"


def test_a_tv_that_only_knows_louder_and_quieter_shows_no_volume_slider():
    # NeonPlan zeigt den Regler, sobald `volume_level` eine Zahl ist.
    attribute = h.zustand(FERNSEHER, START)["attributes"]
    assert "volume_level" not in attribute
    assert attribute["supported_features"] & 4 == 0


def test_a_sleeping_beamer_that_can_be_woken_is_off_and_not_unavailable():
    # Punkt 768: kein Riegel vor einem Einschaltbefehl.
    zustand = h.zustand({**FERNSEHER, "available": False}, START)
    assert zustand["state"] == "off"
    assert "media_title" not in zustand["attributes"] and "app_name" not in zustand["attributes"]


def test_a_silent_speaker_that_can_not_be_woken_is_unavailable():
    assert h.zustand({**LAUTSPRECHER, "available": False}, START)["state"] == "unavailable"


@pytest.mark.parametrize(
    ("hub", "ha"),
    [("playing", "playing"), ("buffering", "playing"), ("paused", "paused"), ("idle", "idle"),
     ("on", "on"), ("off", "off"), ("standby", "off"), ("unknown", "idle")],
)
def test_the_states_of_a_player_are_the_five_home_assistant_knows(hub, ha):
    assert h.zustand(mit(LAUTSPRECHER, state=hub), START)["state"] == ha


def test_a_camera_is_there_but_carries_no_picture():
    zustand = h.zustand(KAMERA, START)
    assert zustand["state"] == "idle"
    assert set(zustand["attributes"]) == {"friendly_name"}
    assert h.zustand(mit(KAMERA, state="offline"), START)["state"] == "unavailable"


@pytest.mark.parametrize(
    ("hub", "ha"),
    [("cleaning", "cleaning"), ("returning", "returning"), ("charging", "docked"), ("docked", "docked"),
     ("paused", "paused"), ("idle", "idle"), ("error", "error"), ("unknown", "idle")],
)
def test_the_states_of_the_vacuum_are_those_of_home_assistant(hub, ha):
    zustand = h.zustand(mit(SAUGER, state=hub), START)
    assert zustand["state"] == ha and zustand["attributes"]["battery_level"] == 97


# ── Zustand: Schloss, Alarmanlage, Szenen ───────────────────────────────


@pytest.mark.parametrize(
    ("nuki", "ha"),
    [("locked", "locked"), ("locking", "locking"), ("unlocked", "unlocked"), ("unlocking", "unlocking"),
     ("unlatched", "open"), ("unlatching", "opening"), ("motor_blocked", "jammed"),
     ("uncalibrated", "unlocked"), ("unknown", "unlocked")],
)
def test_every_state_nuki_reports_has_a_deliberate_home_assistant_state(nuki, ha):
    assert h.zustand(mit(SCHLOSS, state=nuki), START)["state"] == ha


def test_the_door_opener_of_ring_is_locked_while_online_and_unavailable_while_offline():
    oeffner = {**SCHLOSS, "id": "ring.intercom", "integration": "ring", "commands": ["open_door"]}
    assert h.zustand(mit(oeffner, state="online"), START)["state"] == "locked"
    assert h.zustand(mit(oeffner, state="offline"), START)["state"] == "unavailable"


@pytest.mark.parametrize(
    ("zustand", "modus", "ha"),
    [("unscharf", None, "disarmed"), ("scharfschaltend", "nacht", "arming"),
     ("scharf", "nacht", "armed_night"), ("scharf", "ausser_haus", "armed_away"),
     ("scharf", "urlaub", "armed_vacation"), ("scharf", "eigene_art", "armed_home"),
     ("eintritt", "ausser_haus", "pending"), ("verdacht", "nacht", "pending"),
     ("ausgeloest", "nacht", "triggered"), ("brand", "nacht", "disarmed")],
)
def test_the_alarm_system_speaks_home_assistants_words(zustand, modus, ha):
    assert h.zustand(mit(ALARM, state=zustand, mode=modus), START)["state"] == ha


def test_a_scene_of_the_bridge_always_has_a_time_as_state_even_when_the_bridge_is_silent():
    assert h.zustand(HUE_SZENE, START)["state"] == START_ISO
    assert h.zustand({**HUE_SZENE, "available": False}, START)["state"] == START_ISO
    aktiviert = h.zustand({**HUE_SZENE, "last_change": 1_780_000_000}, START)
    assert aktiviert["state"] == "2026-05-28T20:26:40+00:00"


def test_a_hub_scene_always_has_a_time_as_state():
    assert h.szenen_zustand(KINO, START)["state"] == START_ISO
    assert ISO.match(h.szenen_zustand(KINO)["state"])
    assert h.szenen_zustand({**KINO, "at": 1_780_000_000.0}, START)["state"] == "2026-05-28T20:26:40+00:00"
    assert h.szenen_zustand(KINO, START)["attributes"] == {"friendly_name": "Kino"}


# ── Abgeleitete Fühler ──────────────────────────────────────────────────


def test_a_thermometer_with_a_humidity_field_brings_a_humidity_sensor():
    bild = h.abbild(FUEHLER, START)
    feuchte = bild["teile"][h.fuehler_kennung("demo.temp_livingroom", "humidity")]
    assert feuchte["state"]["state"] == "47.0"
    assert feuchte["state"]["attributes"] == {
        "friendly_name": "Klima Wohnzimmer Luftfeuchtigkeit", "unit_of_measurement": "%",
        "device_class": "humidity", "state_class": "measurement",
    }


def test_a_socket_with_a_power_field_brings_a_power_sensor_on_the_same_device():
    bild = h.abbild(STECKDOSE, START)
    leistung = bild["teile"][h.fuehler_kennung("demo.switch_coffee", "power")]
    assert leistung["state"]["state"] == "1180.4"
    assert leistung["state"]["attributes"]["device_class"] == "power"
    assert leistung["state"]["attributes"]["unit_of_measurement"] == "W"
    # NeonPlan ordnet den Leistungsfühler nur über die gemeinsame
    # device_id zu (powerSensorOf).
    assert leistung["eintrag"]["device_id"] == bild["device_id"] == "geraet_demo_switch_coffee"
    assert bild["teile"]["switch.demo_switch_coffee"]["eintrag"]["device_id"] == bild["device_id"]
    assert leistung["eintrag"]["name"] == "Leistung"


def test_a_lamp_with_a_power_field_brings_a_power_sensor_too():
    assert h.fuehler_kennung(LICHT["id"], "power") in h.abbild(mit(LICHT, power=7.5), START)["teile"]


def test_the_power_on_behaviour_of_a_hue_lamp_is_not_a_power_sensor():
    assert list(h.abbild(HUE, START)["teile"]) == [h.kennung(HUE)]


def test_a_humidity_sensor_does_not_derive_itself_a_second_time():
    doppelt = mit(HM_FEUCHTE, humidity=51)
    assert list(h.abbild(doppelt, START)["teile"]) == [h.kennung(HM_FEUCHTE)]


def test_power_and_humidity_are_only_derived_where_they_belong():
    assert len(h.abbild(mit(STORE, power=40, humidity=50), START)["teile"]) == 1
    assert len(h.abbild(mit(STECKDOSE, humidity=50), START)["teile"]) == 2


def test_a_derived_sensor_of_a_silent_device_is_unavailable():
    bild = h.abbild({**STECKDOSE, "available": False}, START)
    assert {teil["state"]["state"] for teil in bild["teile"].values()} == {"unavailable"}


# ── Verzeichnis ─────────────────────────────────────────────────────────


def test_the_registry_entry_has_exactly_the_fields_the_page_reads():
    assert h.eintrag(LICHT) == {
        "entity_id": "light.demo_light_livingroom", "area_id": h.bereich_id("Wohnzimmer"),
        "device_id": "geraet_demo_light_livingroom", "name": "Stehlampe", "platform": "demo",
        "hidden": False, "entity_category": None, "labels": [],
    }


def test_the_device_entry_carries_id_area_and_name():
    assert h.geraete_eintrag(LICHT) == {
        "id": "geraet_demo_light_livingroom", "area_id": h.bereich_id("Wohnzimmer"), "name": "Stehlampe",
    }
    assert h.geraete_eintrag(BRAND) is None and h.eintrag(BRAND) is None


def test_the_area_comes_from_the_first_room_and_is_empty_without_one():
    assert h.eintrag({**LICHT, "room": None, "rooms": ["Büro", "Flur"]})["area_id"] == h.bereich_id("Büro")
    assert h.eintrag(ALARM)["area_id"] is None
    assert h.geraete_eintrag(ALARM)["area_id"] is None


def test_the_area_of_a_device_is_one_of_the_areas_of_the_room_list():
    assert h.eintrag(LICHT)["area_id"] in h.bereiche(["Wohnzimmer", "Küche"])


def test_a_hub_scene_has_an_entry_without_a_device():
    assert h.szenen_eintrag(KINO) == {
        "entity_id": "scene.szene_kino", "area_id": h.bereich_id("Wohnzimmer"), "device_id": None,
        "name": "Kino", "platform": "homepilot", "hidden": False, "entity_category": None, "labels": [],
    }


# ── Ein Gerät ganz ──────────────────────────────────────────────────────


def test_one_device_returns_everything_that_becomes_home_assistant_form():
    bild = h.abbild(FUEHLER, START)
    feuchte = h.fuehler_kennung("demo.temp_livingroom", "humidity")
    assert bild["hub_id"] == "demo.temp_livingroom"
    assert bild["kennung"] == "sensor.demo_temp_livingroom"
    assert bild["device_id"] == "geraet_demo_temp_livingroom"
    assert bild["geraet"] == h.geraete_eintrag(FUEHLER)
    assert list(bild["teile"]) == ["sensor.demo_temp_livingroom", feuchte]
    for ha_id, teil in bild["teile"].items():
        assert set(teil) == {"state", "eintrag"}
        assert teil["state"]["entity_id"] == teil["eintrag"]["entity_id"] == ha_id
        assert teil["eintrag"]["area_id"] == h.bereich_id("Wohnzimmer")
    assert bild["teile"]["sensor.demo_temp_livingroom"]["state"] == h.zustand(FUEHLER, START)


def test_a_device_that_is_not_mapped_returns_nothing():
    assert h.abbild(BRAND, START) is None
    assert h.abbild({"id": "demo.smoker", "kind": "appliance", "name": "Grill"}, START) is None


def test_the_same_device_gives_the_same_form_twice_so_the_route_can_compare():
    assert h.abbild(HUE, START) == h.abbild(dict(HUE), START)


def test_a_changed_kind_moves_the_device_to_a_new_id_and_leaves_none_at_the_old():
    vorher = h.abbild(STECKDOSE, START)
    nachher = h.abbild({**STECKDOSE, "kind": "light"}, START)
    assert vorher["kennung"] == "switch.demo_switch_coffee"
    assert nachher["kennung"] == "light.demo_switch_coffee"
    assert vorher["kennung"] not in nachher["teile"]
    # Das Gerät und sein Leistungsfühler bleiben dieselben.
    assert vorher["device_id"] == nachher["device_id"]
    assert h.fuehler_kennung("demo.switch_coffee", "power") in nachher["teile"]


# ── Szenen des Hubs ─────────────────────────────────────────────────────


def test_a_scene_is_allowed_when_all_its_devices_are_visible():
    assert h.szene_erlaubt(KINO, ALLE) is True


def test_a_wait_step_is_not_a_device_and_does_not_block_a_scene():
    assert h.szene_erlaubt({**KINO, "entity_ids": []}, [LICHT, STORE]) is True


def test_a_scene_with_a_lock_never_comes_into_the_3d_house():
    assert h.szene_erlaubt(GEHEN, ALLE) is False


def test_a_scene_that_arms_the_alarm_never_comes_into_the_3d_house():
    assert h.szene_erlaubt(SCHARF, ALLE) is False


def test_a_scene_whose_exit_steps_touch_a_lock_never_comes_into_the_3d_house():
    # «Danach» einer Szene mit Ausgang (Punkt 791): Beenden schaltet es mit.
    harmlos_aber_danach_schloss = {
        **KINO, "exit_actions": [{"entity_id": "nuki.123456789", "command": "unlock", "data": {}}],
    }
    assert h.szene_erlaubt(harmlos_aber_danach_schloss, ALLE) is False


def test_a_lock_listed_only_in_exit_entity_ids_also_keeps_a_scene_out_of_the_3d_house():
    nur_liste = {**KINO, "exit_entity_ids": ["nuki.123456789"]}
    assert h.szene_erlaubt(nur_liste, ALLE) is False


def test_a_child_does_not_get_a_scene_whose_exit_steps_touch_a_device_it_can_not_see():
    danach = {**KINO, "exit_actions": [{"entity_id": "demo.light_bedroom", "command": "turn_on", "data": {}}]}
    assert h.szene_erlaubt(danach, ALLE) is True
    assert h.szene_erlaubt(danach, KIND_SIEHT) is False


def test_a_scene_whose_exit_steps_name_a_device_that_no_longer_exists_is_not_allowed():
    abgebaut = {**KINO, "exit_actions": [{"entity_id": "demo.gibt_es_nicht", "command": "turn_on", "data": {}}]}
    assert h.szene_erlaubt(abgebaut, ALLE) is False


def test_a_wait_step_in_the_exit_steps_is_not_a_device_either():
    mit_pause = {**KINO, "exit_actions": [{"command": "wait", "data": {"seconds": 5}}]}
    assert h.szene_erlaubt(mit_pause, ALLE) is True


def test_a_scene_with_the_fire_alarm_panel_is_not_allowed_either():
    quittieren = {"id": "ruhe", "name": "Ruhe", "actions": [{"entity_id": "brand.anlage", "command": "stumm"}]}
    assert h.szene_erlaubt(quittieren, ALLE) is False


def test_a_child_does_not_get_a_scene_that_touches_a_device_it_can_not_see():
    # Die Szenenroute des Hubs prüft die Raumschranke nicht - über die
    # Szene käme das Kind sonst an das Licht im Elternschlafzimmer.
    assert h.szene_erlaubt(ELTERN, ALLE) is True
    assert h.szene_erlaubt(ELTERN, KIND_SIEHT) is False
    assert h.szene_erlaubt(KINO, KIND_SIEHT) is True


def test_a_scene_with_a_device_that_no_longer_exists_is_not_allowed():
    alt = {"id": "alt", "name": "Alt", "actions": [{"entity_id": "demo.gibt_es_nicht", "command": "turn_on"}]}
    assert h.szene_erlaubt(alt, ALLE) is False


def test_a_device_listed_only_in_entity_ids_counts_as_a_device_of_the_scene():
    versteckt = {"id": "x", "name": "X", "actions": [], "entity_ids": ["nuki.123456789"]}
    assert h.szene_erlaubt(versteckt, ALLE) is False


def test_a_lock_someone_relabelled_as_a_switch_still_blocks_a_scene():
    umgestellt = {**SCHLOSS, "kind": "switch", "native_kind": "lock"}
    assert h.szene_erlaubt(GEHEN, [LICHT, umgestellt]) is False


def test_the_allowed_scenes_are_filtered_from_the_whole_list():
    assert [s["id"] for s in h.erlaubte_szenen(SZENEN, ALLE)] == ["kino", "eltern"]
    assert [s["id"] for s in h.erlaubte_szenen(SZENEN, KIND_SIEHT)] == ["kino"]


def test_with_a_duplicate_scene_id_the_scene_the_hub_would_run_decides():
    # Zweimal dieselbe `id:` in der config.yaml weist der Hub nicht ab,
    # und er führt die ERSTE aus (SceneManager.get, core/scenes.py).
    # Geprüft wurde aber Szene für Szene: Die harmlose zweite kam durch,
    # stand als «Abend» im Bild - und ein Tipp darauf löste die erste
    # aus, samt Haustür.
    abend = "scene.szene_abend"
    mit_schloss = {**GEHEN, "id": "abend", "name": "Abend (alt)"}
    harmlos = {**ELTERN, "id": "abend", "name": "Abend"}
    doppelt = [mit_schloss, harmlos]
    assert h.erlaubte_szenen(doppelt, ALLE) == []
    assert abend not in h.geraete_nach_kennung(ALLE, doppelt)
    assert abend not in h.stand(ALLE, doppelt, [], START, LAT, LON)["states"]
    fehler = absage("scene", "turn_on", {"entity_id": abend}, ALLE, doppelt)
    assert (fehler.code, fehler.message) == ("not_allowed", h.SATZ_SCHLOSS)

    # Die erste fasst ein Gerät an, das dieses Kind nicht sieht: Dann gibt
    # es die Kennung für das Kind nicht - auch wenn die zweite ganz in
    # seinem Zimmer bliebe.
    fremd = {**ELTERN, "id": "abend", "name": "Abend (alt)"}
    im_zimmer = {**KINO, "id": "abend", "name": "Abend"}
    assert h.erlaubte_szenen([fremd, im_zimmer], KIND_SIEHT) == []
    assert absage("scene", "turn_on", {"entity_id": abend}, KIND_SIEHT, [fremd, im_zimmer]).code == "not_found"

    # Auch die Absage nennt den Grund der Szene, die liefe: Ist die erste
    # unsichtbar, verrät die zweite nicht, dass in ihr ein Schloss steckt.
    sieht = [LICHT, SCHLOSS]
    assert absage("scene", "turn_on", {"entity_id": abend}, sieht, [fremd, mit_schloss]).code == "not_found"

    # Umgekehrt entscheidet ebenfalls die erste - und sie ist es, die läuft.
    umgekehrt = [harmlos, mit_schloss]
    assert h.erlaubte_szenen(umgekehrt, ALLE) == [harmlos]
    assert h.geraete_nach_kennung(ALLE, umgekehrt)[abend].daten["name"] == "Abend"
    assert schritte("scene", "turn_on", {"entity_id": abend}, ALLE, umgekehrt) == [("szene", "abend")]


def test_a_hub_scene_comes_as_id_state_and_entry_in_one():
    bild = h.szenen_abbild(KINO, START)
    assert bild == {
        "scene_id": "kino", "kennung": "scene.szene_kino",
        "state": h.szenen_zustand(KINO, START), "eintrag": h.szenen_eintrag(KINO),
    }


# ── Sonne ───────────────────────────────────────────────────────────────


def test_the_sun_stands_high_in_the_south_east_on_a_june_morning_in_zell_and_rises():
    sonne = h.sonne(datetime(2026, 6, 21, 10, 0, tzinfo=UTC), LAT, LON)
    assert sonne["entity_id"] == "sun.sun" and sonne["state"] == "above_horizon"
    assert sonne["attributes"]["friendly_name"] == "Sonne"
    assert 58 < sonne["attributes"]["elevation"] < 63
    # Azimut wie in Home Assistant: 0 = Norden, im Uhrzeigersinn.
    assert 90 < sonne["attributes"]["azimuth"] < 180
    assert sonne["attributes"]["rising"] is True


def test_the_sun_sinks_in_the_west_in_the_afternoon():
    sonne = h.sonne(datetime(2026, 6, 21, 15, 0, tzinfo=UTC), LAT, LON)
    assert sonne["state"] == "above_horizon" and sonne["attributes"]["rising"] is False
    assert 180 < sonne["attributes"]["azimuth"] < 360


def test_the_sun_is_below_the_horizon_at_night():
    sonne = h.sonne(datetime(2026, 6, 21, 23, 0, tzinfo=UTC), LAT, LON)
    assert sonne["state"] == "below_horizon" and sonne["attributes"]["elevation"] < 0


def test_the_sun_refuses_a_time_without_a_timezone():
    with pytest.raises(ValueError):
        h.sonne(datetime(2026, 6, 21, 10, 0), LAT, LON)


def test_the_sun_carries_the_time_it_was_computed_for():
    sonne = h.sonne(datetime(2026, 6, 21, 10, 0, tzinfo=UTC), LAT, LON)
    assert sonne["last_changed"] == sonne["last_updated"] == "2026-06-21T10:00:00+00:00"


# ── Der ganze Stand ─────────────────────────────────────────────────────


def test_the_whole_state_has_states_entities_devices_and_areas():
    stand = h.stand(ALLE, SZENEN, ["Wohnzimmer", "Küche"], START, LAT, LON, START)
    assert set(stand) == {"states", "entities", "devices", "areas"}
    assert set(stand["areas"]) == {h.bereich_id("Wohnzimmer"), h.bereich_id("Küche")}
    # Jede Entität ausser der Sonne hat einen Eintrag, jedes Gerät einen.
    assert set(stand["states"]) - {"sun.sun"} == set(stand["entities"])
    assert stand["states"]["sun.sun"]["state"] in ("above_horizon", "below_horizon")
    for ha_id, zustand in stand["states"].items():
        assert zustand["entity_id"] == ha_id and isinstance(zustand["state"], str)
    geraete = {e["device_id"] for e in stand["entities"].values() if e["device_id"]}
    assert geraete == set(stand["devices"])
    assert len(stand["devices"]) == len(h.kennbuch(ALLE))


def test_the_whole_state_holds_what_each_device_gives_alone():
    stand = h.stand(ALLE, [], [], START, LAT, LON, START)
    for geraet in ALLE:
        bild = h.abbild(geraet, START)
        if bild is None:
            continue
        assert stand["devices"][bild["device_id"]] == bild["geraet"]
        for ha_id, teil in bild["teile"].items():
            assert stand["states"][ha_id] == teil["state"]
            assert stand["entities"][ha_id] == teil["eintrag"]


def test_the_whole_state_shows_lock_and_alarm_but_not_the_fire_panel():
    stand = h.stand(ALLE, SZENEN, [], START, LAT, LON)
    assert stand["states"]["lock.nuki_123456789"]["state"] == "locked"
    assert stand["states"]["alarm_control_panel.alarm_anlage"]["state"] == "disarmed"
    assert not any("brand" in ha_id for ha_id in stand["states"])


def test_the_whole_state_gives_out_only_allowed_scenes_even_from_the_full_list():
    stand = h.stand(ALLE, SZENEN, [], START, LAT, LON)
    szenen = {k for k in stand["states"] if k.startswith("scene.szene_")}
    assert szenen == {"scene.szene_kino", "scene.szene_eltern"}
    kind = h.stand(KIND_SIEHT, SZENEN, [], START, LAT, LON)
    assert {k for k in kind["states"] if k.startswith("scene.szene_")} == {"scene.szene_kino"}
    assert "light.demo_light_bedroom" not in kind["states"]


def test_the_way_back_knows_devices_derived_sensors_and_allowed_scenes():
    ziele = h.geraete_nach_kennung(ALLE, SZENEN)
    stand = h.stand(ALLE, SZENEN, [], START, LAT, LON)
    assert set(ziele) == set(stand["states"]) - {"sun.sun"}
    licht = ziele["light.demo_light_livingroom"]
    assert (licht.art, licht.id, licht.daten) == ("geraet", "demo.light_livingroom", LICHT)
    leistung = ziele[h.fuehler_kennung("demo.switch_coffee", "power")]
    assert (leistung.art, leistung.id, leistung.feld) == ("fuehler", "demo.switch_coffee", "power")
    kino = ziele["scene.szene_kino"]
    assert (kino.art, kino.id, kino.daten) == ("szene", "kino", KINO)
    assert "scene.szene_gehen" not in ziele


# ── Dienste: Licht ──────────────────────────────────────────────────────

L = "light.demo_light_livingroom"
L_ID = "demo.light_livingroom"


def test_turning_a_light_on_without_extras_is_a_plain_turn_on():
    assert schritte("light", "turn_on", {"entity_id": L}) == [(L_ID, "turn_on", {})]


def test_a_brightness_in_percent_becomes_set_brightness_and_nothing_else():
    # Im Hub nimmt «turn_on» eine Beilage nur bei Hue an - Zigbee, Tuya
    # und die Demo würfen die Helligkeit weg.
    assert schritte("light", "turn_on", {"entity_id": L, "brightness_pct": 60}) == [
        (L_ID, "set_brightness", {"brightness": 60})
    ]


def test_a_brightness_on_the_255_scale_is_converted_to_percent():
    assert schritte("light", "turn_on", {"entity_id": L, "brightness": 128}) == [
        (L_ID, "set_brightness", {"brightness": 50})
    ]
    assert schritte("light", "turn_on", {"entity_id": L, "brightness": 1}) == [
        (L_ID, "set_brightness", {"brightness": 1})
    ]


def test_brightness_zero_turns_the_light_off_as_in_home_assistant():
    assert schritte("light", "turn_on", {"entity_id": L, "brightness_pct": 0}) == [(L_ID, "turn_off", {})]


def test_a_colour_for_a_lamp_that_is_off_turns_it_on_first():
    assert schritte("light", "turn_on", {"entity_id": L, "rgb_color": [255, 136, 0]}) == [
        (L_ID, "turn_on", {}), (L_ID, "set_color", {"color": "#ff8800"}),
    ]


def test_a_white_tone_for_a_lamp_that_is_off_travels_with_the_turn_on():
    # Punkt 645: «Büro Spot 1 schaltete immer auf warmweiss.» Zwei
    # Anfragen nacheinander - erst «an», dann der Weisston - sind bei Hue
    # zwei PUT, und der zweite ging auf der Funkstrecke der Lampe unter.
    # Seither reist der Weisston mit dem Einschalten (hue.light_body,
    # core/automation.py); das 3D-Haus schickte wieder die alte Folge.
    from homepilot.integrations import hue

    aus = mit({**HUE, "commands": ["turn_on", "turn_off", "toggle", "set_brightness", "set_color_temp"]}, state="off")
    kennung = h.kennung(aus)
    folge = schritte("light", "turn_on", {"entity_id": kennung, "color_temp_kelvin": 4000}, [aus])
    assert folge == [
        (HUE_ID, "turn_on", {"color_temp": 250}), (HUE_ID, "set_color_temp", {"color_temp": 250}),
    ]
    # Bei Hue ist der erste Schritt damit EIN PUT: an, und gleich im Ton.
    assert hue.light_body(folge[0][1], folge[0][2], False) == {
        "on": {"on": True}, "color_temperature": {"mirek": 250},
    }
    # Der zweite Schritt bleibt: Zigbee2MQTT, Tuya, Matter und die Demo
    # lesen die Beilage am «turn_on» nicht.
    assert schritte("light", "turn_on", {"entity_id": L, "color_temp": 250}) == [
        (L_ID, "turn_on", {"color_temp": 250}), (L_ID, "set_color_temp", {"color_temp": 250}),
    ]
    # Eine Lampe, die schon brennt, bekommt weiter nur den Weisston ...
    assert schritte("light", "turn_on", {"entity_id": kennung, "color_temp_kelvin": 4000}, [mit(aus, state="on")]) == [
        (HUE_ID, "set_color_temp", {"color_temp": 250})
    ]
    # ... und ohne Angabe bleibt «turn_on» ohne Beilage.
    assert schritte("light", "turn_on", {"entity_id": kennung}, [aus]) == [(HUE_ID, "turn_on", {})]
    # Nur der Weisston: Eine Farbe - auch zusammen mit einem Weisston -
    # reist nicht mit. Eine Leuchte reichte sie sonst an jeden Spot
    # weiter, der «turn_on» führt, auch an einen ohne Farbe.
    farbig = mit(HUE, state="off")
    assert schritte(
        "light", "turn_on", {"entity_id": kennung, "rgb_color": [255, 0, 0], "color_temp_kelvin": 4000}, [farbig]
    ) == [
        (HUE_ID, "turn_on", {}),
        (HUE_ID, "set_color", {"color": "#ff0000"}),
        (HUE_ID, "set_color_temp", {"color_temp": 250}),
    ]
    # Kann die Lampe keinen Weisston, bleibt sie aus - nicht halb eingeschaltet.
    ohne_ton = {**aus, "commands": ["turn_on", "turn_off", "set_brightness"]}
    assert absage("light", "turn_on", {"entity_id": kennung, "color_temp_kelvin": 4000}, [ohne_ton]).code == (
        "not_supported"
    )


def test_a_colour_for_a_lamp_that_is_on_is_only_the_colour():
    assert schritte("light", "turn_on", {"entity_id": L, "rgb_color": [0, 0, 255]}, [LICHT_AN]) == [
        (L_ID, "set_color", {"color": "#0000ff"})
    ]


def test_a_white_tone_in_kelvin_goes_to_the_hub_in_mirek():
    assert schritte("light", "turn_on", {"entity_id": L, "color_temp_kelvin": 2700}, [LICHT_AN]) == [
        (L_ID, "set_color_temp", {"color_temp": 370})
    ]
    assert schritte("light", "turn_on", {"entity_id": L, "color_temp": 250}, [LICHT_AN]) == [
        (L_ID, "set_color_temp", {"color_temp": 250})
    ]


def test_several_extras_become_several_steps_in_a_fixed_order():
    data = {"entity_id": L, "color_temp_kelvin": 4000, "rgb_color": [255, 0, 0], "brightness_pct": 30}
    assert schritte("light", "turn_on", data) == [
        (L_ID, "set_brightness", {"brightness": 30}),
        (L_ID, "set_color", {"color": "#ff0000"}),
        (L_ID, "set_color_temp", {"color_temp": 250}),
    ]


def test_a_lamp_that_can_not_dim_says_so_instead_of_swallowing_the_slider():
    nur_an = {**DIMMER, "commands": ["turn_on", "turn_off"]}
    fehler = absage("light", "turn_on", {"entity_id": "light.demo_light_bedroom", "brightness_pct": 40}, [nur_an])
    assert fehler.code == "not_supported"
    assert fehler.message == "«Nachttisch» lässt sich nicht dimmen."


def test_a_lamp_without_colours_says_so():
    fehler = absage("light", "turn_on", {"entity_id": "light.demo_light_bedroom", "rgb_color": [1, 2, 3]})
    assert fehler.message == "«Nachttisch» kann keine Farben."
    fehler = absage("light", "turn_on", {"entity_id": "light.demo_light_bedroom", "color_temp_kelvin": 3000})
    assert fehler.message == "«Nachttisch» kann keinen Weisston."


@pytest.mark.parametrize(
    "beilage",
    [{"brightness_pct": "hell"}, {"rgb_color": [255, 0]}, {"rgb_color": [300, 0, 0]},
     {"rgb_color": "rot"}, {"color_temp_kelvin": 0}, {"color_temp_kelvin": None}],
)
def test_an_unusable_extra_is_refused_with_a_sentence(beilage):
    fehler = absage("light", "turn_on", {"entity_id": L, **beilage})
    assert fehler.code == "invalid_format" and fehler.message.endswith(".")


def test_turning_off_and_toggling_a_light_keep_their_names():
    assert schritte("light", "turn_off", {"entity_id": L}) == [(L_ID, "turn_off", {})]
    assert schritte("light", "toggle", {"entity_id": L}) == [(L_ID, "toggle", {})]


def test_toggling_a_lamp_without_a_toggle_command_decides_by_its_state():
    ohne = {**LICHT_AN, "commands": ["turn_on", "turn_off"]}
    assert schritte("light", "toggle", {"entity_id": L}, [ohne]) == [(L_ID, "turn_off", {})]
    assert schritte("light", "toggle", {"entity_id": L}, [mit(ohne, state="off")]) == [(L_ID, "turn_on", {})]


def test_all_lights_of_a_room_are_switched_in_the_order_of_the_call():
    data = {"entity_id": ["light.demo_light_bedroom", L, L]}
    assert schritte("light", "turn_on", data) == [
        ("demo.light_bedroom", "turn_on", {}), (L_ID, "turn_on", {}),
    ]


def test_all_lights_in_the_room_never_reach_the_printer_socket():
    # Punkt 757: Die Steckdose mit dem Drucker ist kein Licht.
    fehler = absage("light", "turn_off", {"entity_id": "switch.demo_switch_coffee"})
    assert fehler.code == "not_supported"
    assert fehler.message == "«light.turn_off» passt nicht zu «Kaffeemaschine»."


# ── Dienste: Schalter ───────────────────────────────────────────────────


@pytest.mark.parametrize("dienst", ["turn_on", "turn_off", "toggle"])
def test_a_switch_takes_the_three_services_under_their_own_names(dienst):
    assert schritte("switch", dienst, {"entity_id": "switch.demo_switch_coffee"}) == [
        ("demo.switch_coffee", dienst, {})
    ]


@pytest.mark.parametrize("domaene", ["input_boolean", "fan"])
def test_helper_switches_and_fans_are_plain_switches_for_the_hub(domaene):
    assert schritte(domaene, "toggle", {"entity_id": "switch.demo_switch_coffee"}) == [
        ("demo.switch_coffee", "toggle", {})
    ]


# ── Dienste: Storen ─────────────────────────────────────────────────────

S = "cover.demo_cover_livingroom"
S_ID = "demo.cover_livingroom"


@pytest.mark.parametrize(
    ("dienst", "data", "befehl", "beilage"),
    [("open_cover", {}, "open", {}), ("close_cover", {}, "close", {}), ("stop_cover", {}, "stop", {}),
     ("set_cover_position", {"position": 35}, "set_position", {"position": 35}),
     ("set_cover_tilt_position", {"tilt_position": 80}, "set_tilt", {"tilt": 80}),
     ("open_cover_tilt", {}, "set_tilt", {"tilt": 100}),
     ("close_cover_tilt", {}, "set_tilt", {"tilt": 0}),
     ("stop_cover_tilt", {}, "stop", {})],
)
def test_every_cover_service_has_its_hub_command(dienst, data, befehl, beilage):
    assert schritte("cover", dienst, {"entity_id": S, **data}) == [(S_ID, befehl, beilage)]


def test_a_cover_that_only_knows_positions_opens_to_100_and_closes_to_0():
    nur_stellung = {**STORE, "commands": ["set_position"]}
    assert schritte("cover", "open_cover", {"entity_id": S}, [nur_stellung]) == [
        (S_ID, "set_position", {"position": 100})
    ]
    assert schritte("cover", "close_cover", {"entity_id": S}, [nur_stellung]) == [
        (S_ID, "set_position", {"position": 0})
    ]


def test_toggling_a_closed_cover_opens_it_and_any_other_closes_it():
    assert schritte("cover", "toggle", {"entity_id": S}, [mit(STORE, state="closed")]) == [(S_ID, "open", {})]
    assert schritte("cover", "toggle", {"entity_id": S}) == [(S_ID, "close", {})]


def test_the_overkiz_cover_with_unknown_position_can_be_driven_after_a_restart():
    ha_id = h.kennung(OVERKIZ)
    assert schritte("cover", "close_cover", {"entity_id": ha_id}) == [(OVERKIZ_ID, "close", {})]
    assert schritte("cover", "set_cover_position", {"entity_id": ha_id, "position": 50}) == [
        (OVERKIZ_ID, "set_position", {"position": 50})
    ]


def test_a_cover_without_slats_says_so_when_asked_to_tilt():
    fehler = absage("cover", "set_cover_tilt_position", {"entity_id": h.kennung(OVERKIZ), "tilt_position": 50})
    assert fehler.code == "not_supported"
    assert fehler.message == "«Store Essbereich» hat keine verstellbaren Lamellen."


def test_a_position_that_is_not_a_number_is_refused():
    assert absage("cover", "set_cover_position", {"entity_id": S}).code == "invalid_format"
    assert absage("cover", "set_cover_position", {"entity_id": S, "position": "halb"}).code == "invalid_format"


def test_all_covers_up_drives_each_cover_of_the_list():
    data = {"entity_id": [S, h.kennung(OVERKIZ)]}
    assert schritte("cover", "open_cover", data) == [(S_ID, "open", {}), (OVERKIZ_ID, "open", {})]


# ── Dienste: homeassistant.* mit gemischten Listen ──────────────────────


def test_a_mixed_toggle_treats_every_device_by_its_own_kind():
    data = {"entity_id": [L, "switch.demo_switch_coffee", S, h.kennung(FERNSEHER), "scene.szene_kino"]}
    assert schritte("homeassistant", "toggle", data) == [
        (L_ID, "toggle", {}),
        ("demo.switch_coffee", "toggle", {}),
        (S_ID, "close", {}),
        ("androidtv.beamer", "turn_off", {}),
        ("szene", "kino"),
    ]


def test_everything_off_in_a_room_skips_the_cover_without_an_error():
    data = {"entity_id": [L, S, "switch.demo_switch_coffee"]}
    assert schritte("homeassistant", "turn_off", data) == [
        (L_ID, "turn_off", {}), ("demo.switch_coffee", "turn_off", {}),
    ]
    je_geraet = dict(h.dienst_je_geraet("homeassistant", "turn_off", data, ALLE, SZENEN))
    assert je_geraet[S] == []


def test_turning_a_cover_on_alone_is_refused_with_a_sentence():
    fehler = absage("homeassistant", "turn_on", {"entity_id": S})
    assert fehler.code == "not_supported"
    assert fehler.message == "Eine Store kennt kein Ein und Aus - «Store Wohnzimmer» fährt man auf oder zu."
    assert absage("homeassistant", "turn_off", {"entity_id": [S, h.kennung(OVERKIZ)]}).code == "not_supported"


def test_a_sleeping_beamer_is_toggled_on_and_a_running_one_off():
    ha_id = h.kennung(FERNSEHER)
    schlaeft = {**FERNSEHER, "available": False}
    assert schritte("homeassistant", "toggle", {"entity_id": ha_id}, [schlaeft]) == [
        ("androidtv.beamer", "turn_on", {})
    ]
    assert schritte("homeassistant", "toggle", {"entity_id": ha_id}, [mit(FERNSEHER, state="off")]) == [
        ("androidtv.beamer", "turn_on", {})
    ]
    assert schritte("homeassistant", "toggle", {"entity_id": ha_id}) == [("androidtv.beamer", "turn_off", {})]


def test_a_motion_sensor_with_test_commands_can_not_be_switched_from_the_3d_house():
    # Der Demo-Bewegungsmelder führt «turn_on» zum Prüfen.
    fehler = absage("homeassistant", "turn_on", {"entity_id": "binary_sensor.demo_motion_hall"})
    assert fehler.code == "not_supported"
    assert fehler.message == "«Bewegung Flur» lässt sich nicht ein- oder ausschalten."
    assert absage("switch", "turn_on", {"entity_id": "binary_sensor.demo_motion_hall"}).code == "not_supported"


def test_a_derived_sensor_is_no_switch():
    leistung = h.fuehler_kennung("demo.switch_coffee", "power")
    fehler = absage("homeassistant", "toggle", {"entity_id": leistung})
    assert fehler.message == "«Kaffeemaschine Leistung» lässt sich nicht ein- oder ausschalten."
    assert schritte("homeassistant", "turn_off", {"entity_id": [leistung, L]}) == [(L_ID, "turn_off", {})]


# ── Dienste: Abspieler ──────────────────────────────────────────────────

M = "media_player.google_cast_kueche_" + hash4("google_cast.kueche")
M_ID = "google_cast.kueche"


@pytest.mark.parametrize(
    ("dienst", "data", "befehl", "beilage"),
    [("media_play", {}, "play", {}), ("media_pause", {}, "pause", {}),
     ("media_play_pause", {}, "pause", {}), ("media_next_track", {}, "next", {}),
     ("media_previous_track", {}, "previous", {}), ("turn_off", {}, "turn_off", {}),
     ("volume_set", {"volume_level": 0.42}, "set_volume", {"volume": 42}),
     ("volume_mute", {"is_volume_muted": True}, "mute", {"muted": True}),
     ("volume_up", {}, "volume_up", {})],
)
def test_every_player_service_has_its_hub_command(dienst, data, befehl, beilage):
    assert schritte("media_player", dienst, {"entity_id": M, **data}) == [(M_ID, befehl, beilage)]


def test_play_pause_starts_a_player_that_is_not_playing():
    assert schritte("media_player", "media_play_pause", {"entity_id": M}, [mit(LAUTSPRECHER, state="paused")]) == [
        (M_ID, "play", {})
    ]


def test_stop_falls_back_to_pause_where_a_player_has_no_stop():
    assert schritte("media_player", "media_stop", {"entity_id": M}) == [(M_ID, "pause", {})]
    mit_stop = {**LAUTSPRECHER, "commands": [*LAUTSPRECHER["commands"], "stop"]}
    assert schritte("media_player", "media_stop", {"entity_id": M}, [mit_stop]) == [(M_ID, "stop", {})]


def test_muting_a_player_that_is_already_muted_sends_nothing():
    # Die Demo und der Android TV schalten bei «mute» nur um.
    stumm = mit(LAUTSPRECHER, muted=True)
    assert schritte("media_player", "volume_mute", {"entity_id": M, "is_volume_muted": True}, [stumm]) == []
    assert schritte("media_player", "volume_mute", {"entity_id": M, "is_volume_muted": False}, [stumm]) == [
        (M_ID, "mute", {"muted": False})
    ]


def test_a_fixed_volume_for_a_tv_that_only_knows_louder_and_quieter_is_refused_with_a_sentence():
    fehler = absage("media_player", "volume_set", {"entity_id": h.kennung(FERNSEHER), "volume_level": 0.5})
    assert fehler.code == "not_supported"
    assert fehler.message == "«Beamer» kennt nur lauter und leiser, keine feste Lautstärke."


def test_a_speaker_that_can_not_be_switched_on_says_so():
    fehler = absage("media_player", "turn_on", {"entity_id": M})
    assert fehler.code == "not_supported" and "Küche Mini" in fehler.message
    # Der Satz steht in der Oberfläche - ohne den Namen des Befehls.
    assert fehler.message == "«Küche Mini» lässt sich von hier nicht einschalten."


def test_the_power_button_of_an_idle_cast_speaker_is_refused_with_a_sentence():
    # integrations/google_cast.py: Im Leerlauf meldet die Box «standby»
    # und steht als «aus» im Bild; NeonPlan bietet dort «einschalten» an
    # (quick-menu.ts) - einen Befehl dafür führt sie nicht.
    leerlauf = mit(LAUTSPRECHER, state="standby")
    assert h.zustand(leerlauf, START)["state"] == "off"
    for dienst in ("turn_on", "toggle"):
        fehler = absage("media_player", dienst, {"entity_id": M}, [leerlauf])
        assert fehler.code == "not_supported"
        assert fehler.message == "«Küche Mini» lässt sich von hier nicht einschalten."


def test_a_player_without_an_off_command_says_that_it_can_not_be_switched_off():
    ohne = {**LAUTSPRECHER, "commands": ["play", "pause"]}
    fehler = absage("media_player", "turn_off", {"entity_id": M}, [ohne])
    assert fehler.message == "«Küche Mini» lässt sich von hier nicht ausschalten."


def test_choosing_a_source_or_starting_a_title_is_deliberately_refused():
    for dienst in ("play_media", "select_source"):
        fehler = absage("media_player", dienst, {"entity_id": M})
        assert fehler.code == "not_supported" and fehler.message.endswith("das geht in der App.")


# ── Dienste: Szenen und Sauger ──────────────────────────────────────────


def test_a_scene_of_the_bridge_is_activated_as_a_device_command():
    assert schritte("scene", "turn_on", {"entity_id": "scene.hue_scene_ab12"}) == [
        ("hue.scene_ab12", "activate", {})
    ]


def test_a_hub_scene_becomes_a_scene_call_and_not_a_device_command():
    aufrufe = h.dienst("scene", "turn_on", {"entity_id": "scene.szene_kino"}, ALLE, SZENEN)
    assert aufrufe == [h.Szenenaufruf("kino", "scene.szene_kino")]


def test_a_hub_scene_with_a_lock_is_refused_with_the_lock_sentence():
    for szene in ("scene.szene_gehen", "scene.szene_nacht"):
        fehler = absage("scene", "turn_on", {"entity_id": szene})
        assert fehler.code == "not_allowed" and fehler.message == h.SATZ_SCHLOSS
        assert absage("homeassistant", "turn_on", {"entity_id": szene}).code == "not_allowed"


def test_for_a_child_a_scene_with_a_foreign_device_does_not_exist():
    fehler = absage("scene", "turn_on", {"entity_id": "scene.szene_eltern"}, KIND_SIEHT)
    assert fehler.code == "not_found"
    # Auch nicht die Szene mit dem Schloss: Das Kind sieht das Schloss
    # nicht und soll nicht erfahren, dass es darin steckt.
    assert absage("scene", "turn_on", {"entity_id": "scene.szene_gehen"}, KIND_SIEHT).code == "not_found"
    assert schritte("scene", "turn_on", {"entity_id": "scene.szene_kino"}, KIND_SIEHT) == [("szene", "kino")]


def test_a_scene_can_be_triggered_but_not_switched_off():
    fehler = absage("homeassistant", "turn_off", {"entity_id": "scene.szene_kino"})
    assert fehler.code == "not_supported" and "Kino" in fehler.message
    assert schritte("homeassistant", "turn_on", {"entity_id": "scene.szene_kino"}) == [("szene", "kino")]


@pytest.mark.parametrize(
    ("dienst", "befehl"),
    [("start", "start"), ("pause", "pause"), ("stop", "stop"), ("return_to_base", "dock"), ("locate", "locate")],
)
def test_every_vacuum_service_has_its_hub_command(dienst, befehl):
    assert schritte("vacuum", dienst, {"entity_id": "vacuum.roborock_s8"}) == [("roborock.s8", befehl, {})]


def test_a_vacuum_that_can_not_return_says_so():
    ohne = {**SAUGER, "commands": ["start"]}
    fehler = absage("vacuum", "return_to_base", {"entity_id": "vacuum.roborock_s8"}, [ohne])
    assert fehler.code == "not_supported" and fehler.message == "«Sauger» kann das nicht (dock)."


# ── Dienste: Schloss und Alarmanlage ────────────────────────────────────

SCHLOSS_HA = "lock.nuki_123456789"
ALARM_HA = "alarm_control_panel.alarm_anlage"


def test_the_lock_sentence_is_the_agreed_one():
    assert h.SATZ_SCHLOSS == (
        "Schlösser und die Alarmanlage schaltet das 3D-Haus nicht - das geht in der App."
    )


@pytest.mark.parametrize(
    ("domaene", "dienst", "ziel"),
    [("lock", "unlock", SCHLOSS_HA), ("lock", "lock", SCHLOSS_HA), ("lock", "open", SCHLOSS_HA),
     ("alarm_control_panel", "alarm_disarm", ALARM_HA), ("alarm_control_panel", "alarm_arm_away", ALARM_HA),
     ("alarm_control_panel", "alarm_trigger", ALARM_HA), ("lock", "unlock", "lock.gibt_es_nicht")],
)
def test_no_service_of_lock_or_alarm_ever_becomes_a_step(domaene, dienst, ziel):
    fehler = absage(domaene, dienst, {"entity_id": ziel})
    assert fehler.code == "not_allowed" and fehler.message == h.SATZ_SCHLOSS


@pytest.mark.parametrize("dienst", ["turn_on", "turn_off", "toggle"])
@pytest.mark.parametrize("ziel", [SCHLOSS_HA, ALARM_HA])
def test_the_general_switch_services_do_not_reach_lock_or_alarm_either(dienst, ziel):
    # Die Alarmanlage führt im Hub «turn_on», «turn_off» und «toggle» -
    # genau deshalb reicht «führt das Gerät den Befehl?» hier nicht.
    fehler = absage("homeassistant", dienst, {"entity_id": ziel})
    assert fehler.code == "not_allowed" and fehler.message == h.SATZ_SCHLOSS


def test_a_lock_in_a_mixed_list_is_reported_and_never_switched():
    data = {"entity_id": [L, SCHLOSS_HA, ALARM_HA]}
    assert absage("homeassistant", "turn_off", data).code == "not_allowed"
    je_geraet = dict(h.dienst_je_geraet("homeassistant", "turn_off", data, ALLE, SZENEN))
    assert je_geraet[L] == [h.Geraetebefehl(L_ID, "turn_off", {}, L)]
    assert je_geraet[SCHLOSS_HA].code == je_geraet[ALARM_HA].code == "not_allowed"


def test_a_switch_service_aimed_at_the_lock_is_refused_as_a_lock():
    assert absage("switch", "turn_on", {"entity_id": SCHLOSS_HA}).code == "not_allowed"
    assert absage("scene", "turn_on", {"entity_id": ALARM_HA}).code == "not_allowed"


def test_a_lock_someone_relabelled_as_a_switch_is_still_not_switched():
    umgestellt = {**SCHLOSS, "kind": "switch", "native_kind": "lock", "commands": ["turn_on", "unlock"]}
    assert h.kennung(umgestellt) == "switch.nuki_123456789"
    fehler = absage("switch", "turn_on", {"entity_id": "switch.nuki_123456789"}, [umgestellt])
    assert fehler.code == "not_allowed" and fehler.message == h.SATZ_SCHLOSS


def test_no_translated_service_ever_yields_a_step_for_lock_alarm_or_fire_panel():
    gesperrt = {"nuki.123456789", "alarm.anlage", "brand.anlage"}
    alle_kennungen = [*h.geraete_nach_kennung(ALLE, SZENEN), "scene.szene_gehen", "scene.szene_nacht"]
    for domaene, dienste in h.DIENSTE.items():
        for dienst in dienste:
            data = {
                "entity_id": alle_kennungen, "brightness_pct": 50, "position": 50, "tilt_position": 50,
                "volume_level": 0.5, "is_volume_muted": True,
            }
            for _, wert in h.dienst_je_geraet(domaene, dienst, data, ALLE, SZENEN):
                for schritt in wert if isinstance(wert, list) else []:
                    if isinstance(schritt, h.Geraetebefehl):
                        assert schritt.entity_id not in gesperrt, (domaene, dienst)
                    else:
                        assert schritt.scene_id in ("kino", "eltern"), (domaene, dienst)


# ── Dienste: was es nicht gibt ──────────────────────────────────────────


def test_an_id_the_house_does_not_know_is_not_found():
    fehler = absage("light", "turn_on", {"entity_id": "light.gibt_es_nicht"})
    assert fehler.code == "not_found" and fehler.message == h.SATZ_NICHT_FREIGEGEBEN


def test_a_device_the_user_can_not_see_is_not_found_for_him():
    fehler = absage("light", "turn_on", {"entity_id": "light.demo_light_bedroom"}, KIND_SIEHT)
    assert fehler.code == "not_found"


def test_ein_geraet_das_der_benutzer_nicht_sieht_bekommt_einen_satz_ohne_kennung():
    """Ein Kind mit Zimmerliste sieht das ganze gezeichnete Haus - auch die
    Lampe in einem Zimmer, das nicht seines ist - und tippt sie an. Die
    Oberfläche zeigt die Absage als Meldung, und die lautete «light.demo_…
    gibt es im 3D-Haus nicht»: eine rohe Kennung, und sachlich falsch, denn
    die Lampe steht ja da. Der Satz sagt nun, was gilt - und ist für ein
    Gerät, das es nicht gibt, derselbe wie für eines, das der Benutzer nicht
    sehen darf: Sonst verriete er dem Kind, was im Haus steht."""
    ziele = [
        ("light", "toggle", "light.demo_light_bedroom"),  # ausserhalb der Zimmer des Kindes
        ("light", "toggle", "light.gibt_es_nicht"),
        ("scene", "turn_on", "scene.szene_gehen"),  # nennt Geräte, die es nicht sieht
    ]
    fehler = [absage(art, dienst, {"entity_id": kennung}, KIND_SIEHT) for art, dienst, kennung in ziele]
    assert {f.code for f in fehler} == {"not_found"}
    assert len({f.message for f in fehler}) == 1
    satz = fehler[0].message
    for _, _, kennung in ziele:
        assert kennung not in satz and kennung.partition(".")[2] not in satz
    # Und er behauptet nicht, das Gerät gebe es nicht: Es steht ja gezeichnet da.
    assert "gibt es im 3D-Haus nicht" not in satz
    assert satz == h.SATZ_NICHT_FREIGEGEBEN


def test_the_hub_id_is_not_accepted_in_place_of_the_home_assistant_id():
    assert absage("light", "turn_on", {"entity_id": "demo.light_livingroom"}).code == "not_found"


def test_the_sun_and_the_fire_panel_are_no_targets():
    assert absage("homeassistant", "toggle", {"entity_id": "sun.sun"}).code == "not_found"
    assert absage("homeassistant", "toggle", {"entity_id": "alarm_control_panel.brand_anlage"}).code == "not_found"


def test_an_unknown_service_is_named_in_the_refusal():
    fehler = absage("light", "blinken", {"entity_id": L})
    assert fehler.code == "unknown_service"
    assert fehler.message == "Den Dienst «light.blinken» kennt das 3D-Haus nicht."
    assert absage("gibt_es_nicht", "turn_on", {"entity_id": L}).code == "unknown_service"
    assert absage("", "", {"entity_id": L}).code == "unknown_service"


def test_a_call_without_a_device_is_refused():
    for data in ({}, None, {"entity_id": []}, {"entity_id": ""}, {"entity_id": 7}):
        assert absage("light", "turn_on", data).code == "invalid_format"


def test_a_call_naming_more_devices_than_a_house_has_is_refused_as_a_whole():
    # Die Grenze für den Aufruf als Ganzes: Wer 11 000 erfundene Kennungen
    # nennt, bekäme sonst 11 000 Absagen und 11 000 Logzeilen. Mit genau
    # so vielen wie erlaubt geht der Aufruf wie bisher durch.
    kennungen = [f"light.a{n}" for n in range(h.MAX_ZIELE)]
    je_geraet = h.dienst_je_geraet("light", "turn_on", {"entity_id": kennungen}, ALLE, SZENEN)
    assert [ha_id for ha_id, _ in je_geraet] == kennungen
    zu_viele = [*kennungen, f"light.a{h.MAX_ZIELE}"]
    with pytest.raises(h.Abgelehnt) as gefangen:
        h.dienst_je_geraet("light", "turn_on", {"entity_id": zu_viele}, ALLE, SZENEN)
    assert gefangen.value.code == "invalid_format"
    assert str(h.MAX_ZIELE) in gefangen.value.message


def test_the_limit_of_devices_per_call_lies_above_what_a_house_names_in_one_go():
    # «Alles aus» nennt jedes eingeschaltete Gerät in einem Aufruf. Die
    # Grenze darf nie unter die Geräte eines Hauses fallen - das Probehaus
    # der Prüfung hatte 319 Geräte und 418 Zustände.
    assert h.MAX_ZIELE >= 1000


def test_the_same_device_named_many_times_counts_once_against_the_limit():
    # ``_ziele`` zählt doppelte einmal: Das ist kein Weg, die Grenze zu reissen.
    daten = {"entity_id": [L] * (h.MAX_ZIELE * 3)}
    assert [ha_id for ha_id, _ in h.dienst_je_geraet("light", "turn_on", daten, ALLE, SZENEN)] == [L]


def test_a_target_block_is_not_read_only_entity_id_counts():
    assert absage("light", "turn_on", {"target": {"entity_id": L}}).code == "invalid_format"


def test_one_refused_device_stops_the_strict_call_but_not_the_per_device_one():
    data = {"entity_id": [L, "light.gibt_es_nicht", "light.demo_light_bedroom"]}
    assert absage("light", "turn_on", data).code == "not_found"
    je_geraet = h.dienst_je_geraet("light", "turn_on", data, ALLE, SZENEN)
    assert [ha_id for ha_id, _ in je_geraet] == data["entity_id"]
    assert je_geraet[0][1] == [h.Geraetebefehl(L_ID, "turn_on", {}, L)]
    assert isinstance(je_geraet[1][1], h.Abgelehnt) and je_geraet[1][1].code == "not_found"
    assert je_geraet[2][1] == [
        h.Geraetebefehl("demo.light_bedroom", "turn_on", {}, "light.demo_light_bedroom")
    ]


# Jeder Dienst, den die Oberfläche ruft - abgelesen in NeonPlan 3D 4.1.2
# (frontend/src/devices.ts: favoriteCall, coverCall; components/
# room-panel.ts, quick-menu.ts, view3d.ts, phone-shell.ts, phone-nav.ts).
RUFT_DIE_OBERFLAECHE = [
    "light.toggle", "light.turn_on", "light.turn_off",
    "switch.toggle", "switch.turn_on", "switch.turn_off",
    "input_boolean.toggle", "fan.toggle", "fan.turn_off",
    "cover.open_cover", "cover.close_cover", "cover.stop_cover", "cover.set_cover_position",
    "cover.set_cover_tilt_position", "cover.open_cover_tilt", "cover.close_cover_tilt",
    "cover.stop_cover_tilt",
    "climate.set_temperature", "climate.set_hvac_mode", "climate.turn_on", "climate.turn_off",
    "media_player.media_play", "media_player.media_pause", "media_player.media_play_pause",
    "media_player.media_previous_track", "media_player.media_next_track",
    "media_player.volume_set", "media_player.turn_on", "media_player.turn_off",
    "media_player.play_media", "media_player.select_source",
    "lock.lock", "lock.unlock",
    "scene.turn_on", "script.turn_on", "automation.trigger",
    "button.press", "input_button.press", "select.select_option",
    "homeassistant.toggle", "homeassistant.turn_on", "homeassistant.turn_off",
    "neonplan3d.reload_screens",
]


@pytest.mark.parametrize("ruf", RUFT_DIE_OBERFLAECHE)
def test_every_service_the_page_calls_is_translated_or_deliberately_refused_in_german(ruf):
    domaene, dienst = ruf.split(".")
    if dienst in h.DIENSTE.get(domaene, ()):
        return
    with pytest.raises(h.Abgelehnt) as gefangen:
        h.dienst(domaene, dienst, {"entity_id": L}, ALLE, SZENEN)
    fehler = gefangen.value
    # Bewusst abgelehnt heisst: mit einem eigenen Satz - nie als
    # «unknown_service», als hätte niemand an den Dienst gedacht.
    assert fehler.code in ("not_supported", "not_allowed"), ruf
    assert fehler.message.endswith(".") and fehler.message != fehler.code, ruf
    assert "3D-Haus" in fehler.message or "Home Assistant" in fehler.message, ruf


def test_every_refusal_is_a_sentence_in_swiss_spelling():
    aufrufe = [
        ("light", "turn_on", {"entity_id": "light.x"}), ("lock", "unlock", {"entity_id": SCHLOSS_HA}),
        ("climate", "turn_on", {"entity_id": L}), ("light", "turn_on", {}),
        ("homeassistant", "turn_on", {"entity_id": S}), ("cover", "set_cover_position", {"entity_id": S}),
        ("media_player", "volume_set", {"entity_id": h.kennung(FERNSEHER), "volume_level": 1}),
        ("x", "y", {"entity_id": L}),
    ]
    for domaene, dienst, data in aufrufe:
        fehler = absage(domaene, dienst, data)
        assert fehler.message and fehler.message != fehler.code
        assert fehler.message[-1] in ".!" and "ß" not in fehler.message
        assert str(fehler) == fehler.message


# ── Das Modul selbst ────────────────────────────────────────────────────


def test_the_module_has_no_clock_no_network_and_no_hub():
    quelle = inspect.getsource(h)
    for verboten in ("datetime.now", "time.time", "import time", "import asyncio", "aiohttp", "httpx",
                     "from .hub", "import requests", "os.environ"):
        assert verboten not in quelle, verboten
