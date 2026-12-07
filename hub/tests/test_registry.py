import pytest

from homepilot.core.entity import Entity, EntityKind
from homepilot.core.errors import UnknownEntityError
from homepilot.core.events import EventBus
from homepilot.core.registry import EntityRegistry


def make_light() -> Entity:
    return Entity(
        id="demo.light",
        kind=EntityKind.LIGHT,
        name="Testlicht",
        integration="demo",
        state={"state": "off"},
        commands=["turn_on"],
    )


async def test_add_and_get():
    registry = EntityRegistry(EventBus())
    await registry.add(make_light())
    assert registry.get("demo.light").name == "Testlicht"
    assert len(registry.all()) == 1


async def test_update_state_publishes_event():
    bus = EventBus()
    registry = EntityRegistry(bus)
    events = []
    bus.subscribe("state_changed", lambda t, d: events.append(d))

    await registry.add(make_light())
    await registry.update_state("demo.light", {"state": "on", "brightness": 50})

    assert len(events) == 1
    assert events[0]["old_state"] == {"state": "off"}
    assert events[0]["new_state"] == {"state": "on", "brightness": 50}
    assert registry.get("demo.light").state["brightness"] == 50


async def test_no_event_when_nothing_changed():
    bus = EventBus()
    registry = EntityRegistry(bus)
    events = []
    bus.subscribe("state_changed", lambda t, d: events.append(d))

    await registry.add(make_light())
    await registry.update_state("demo.light", {"state": "off"})
    assert events == []


async def test_unknown_entity_raises():
    registry = EntityRegistry(EventBus())
    with pytest.raises(UnknownEntityError):
        await registry.update_state("nope.nope", {"state": "on"})


async def test_room_provider_assigns_room():
    bus = EventBus()
    registry = EntityRegistry(bus)
    registry.rooms_provider = {"demo.light": ["Wohnzimmer"]}.get

    events = []
    bus.subscribe("entity_added", lambda t, d: events.append(d["entity"]))
    await registry.add(make_light())

    assert registry.get("demo.light").room == "Wohnzimmer"
    # Der Raum muss auch im Snapshot für die App stehen.
    assert events[0]["room"] == "Wohnzimmer"


async def test_ein_geraet_kann_in_mehreren_zimmern_zaehlen():
    """Punkt 539: Ein Klimafühler im offenen Wohnbereich gehört in beide
    Zimmer. Bisher gewann wortlos das zuletzt genannte."""
    bus = EventBus()
    registry = EntityRegistry(bus)
    registry.rooms_provider = {"demo.light": ["Wohnzimmer", "Esszimmer"]}.get

    events = []
    bus.subscribe("entity_added", lambda t, d: events.append(d["entity"]))
    await registry.add(make_light())

    entity = registry.get("demo.light")
    assert entity.rooms == ["Wohnzimmer", "Esszimmer"]
    # Der Standort bleibt das erste Zimmer - dort liegt seine Kachel.
    assert entity.room == "Wohnzimmer"
    assert events[0]["rooms"] == ["Wohnzimmer", "Esszimmer"]


async def test_ein_zimmer_aus_der_integration_steht_auch_in_der_liste():
    """Die meisten Integrationen setzen nur `room`. Ohne diese Zeile
    müsste jede Abfrage beide Felder zusammensuchen."""
    bus = EventBus()
    registry = EntityRegistry(bus)
    licht = make_light()
    licht.room = "Bad"
    await registry.add(licht)
    assert registry.get("demo.light").rooms == ["Bad"]


async def test_set_room_nimmt_mehrere_und_meldet_es_der_app():
    bus = EventBus()
    registry = EntityRegistry(bus)
    await registry.add(make_light())
    events = []
    bus.subscribe("state_changed", lambda t, d: events.append(d["entity"]))

    await registry.set_room("demo.light", ["Wohnzimmer", "Esszimmer"])
    assert registry.get("demo.light").rooms == ["Wohnzimmer", "Esszimmer"]
    assert events[-1]["rooms"] == ["Wohnzimmer", "Esszimmer"]

    # Ein einzelner Name geht weiter - so ruft die ältere App.
    await registry.set_room("demo.light", "Bad")
    assert registry.get("demo.light").rooms == ["Bad"]
    assert registry.get("demo.light").room == "Bad"

    # Und nichts nimmt es aus allen Zimmern.
    await registry.set_room("demo.light", None)
    assert registry.get("demo.light").rooms == []
    assert registry.get("demo.light").room is None


async def test_entity_without_room_stays_none():
    registry = EntityRegistry(EventBus())
    registry.rooms_provider = {}.get
    await registry.add(make_light())
    assert registry.get("demo.light").room is None


async def test_last_seen_follows_reporting_not_changing():
    """Ein Licht, das seit Tagen brennt, ist nicht «seit Tagen nicht gesehen».

    Der Fall aus dem Betrieb: Die Homematic meldet alle fünf Minuten
    denselben Zustand. Weil sich nichts *ändert*, blieb «zuletzt gesehen»
    auf dem letzten Schaltvorgang stehen – und die App zeigte bei einem
    kerngesunden Gerät «vor 7 Tagen».
    """
    registry = EntityRegistry(EventBus())
    await registry.add(make_light())
    await registry.update_state("demo.light", {"state": "on"})
    zuerst = registry.get("demo.light").last_seen
    assert zuerst is not None

    # Dieselbe Meldung noch einmal: kein Ereignis, aber ein Lebenszeichen.
    registry.get("demo.light").last_seen = zuerst - 3600
    await registry.update_state("demo.light", {"state": "on"})
    assert registry.get("demo.light").last_seen > zuerst - 3600


async def test_last_seen_stays_put_while_the_device_is_gone():
    registry = EntityRegistry(EventBus())
    await registry.add(make_light())
    await registry.update_state("demo.light", {"state": "on"})
    await registry.update_state("demo.light", {}, available=False)
    weg = registry.get("demo.light").last_seen

    # Der Abruf läuft weiter und meldet weiterhin «nicht erreichbar» –
    # das darf den Zeitpunkt nicht fortschreiben, sonst steht bei einem
    # seit Wochen toten Gerät «gerade eben».
    await registry.update_state("demo.light", {}, available=False)
    assert registry.get("demo.light").last_seen == weg


async def test_the_entity_remembers_why_it_changed():
    """«Warum ist das Licht um drei Uhr angegangen?»

    Die Antwort stand nur im Protokoll, einen eigenen Abruf je Gerät
    entfernt. Jetzt reist sie am Zustand mit - über dieselbe Leitung,
    die den Zustand ohnehin bringt.
    """
    from homepilot.core.source import as_source

    hub_registry = EntityRegistry(EventBus())
    await hub_registry.add(
        Entity(
            id="demo.licht",
            kind=EntityKind.LIGHT,
            name="Licht",
            integration="demo",
            state={"state": "off"},
        )
    )

    with as_source({"kind": "automation", "label": "Bewegung Flur"}):
        await hub_registry.update_state("demo.licht", {"state": "on"})
    licht = hub_registry.get("demo.licht")
    assert licht.last_source == {"kind": "automation", "label": "Bewegung Flur"}
    assert licht.last_change is not None
    gemerkt = licht.last_change

    # Eine neue Helligkeit am schon brennenden Licht ist kein Wechsel -
    # sonst stünde dort gleich «gerade eben», obwohl niemand geschaltet hat.
    await hub_registry.update_state("demo.licht", {"brightness": 40})
    assert hub_registry.get("demo.licht").last_change == gemerkt
    assert hub_registry.get("demo.licht").last_source["label"] == "Bewegung Flur"

    # Und was nicht über den Hub kam, meldet sich als Gerät - der
    # Wandschalter, die Hersteller-App, eine Zeitschaltung im Gerät.
    await hub_registry.update_state("demo.licht", {"state": "off"})
    assert hub_registry.get("demo.licht").last_source == {
        "kind": "device",
        "label": "Gerät",
    }


async def test_meta_marks_a_sensor_as_counting_only_for_its_room():
    """«Gilt für: nur diesen Raum» kommt aus dem Meta-Speicher.

    Vorgabe ist «das ganze Haus»; gespeichert wird nur die Abweichung,
    damit der Eintrag klein bleibt (siehe hub.set_entity_meta). Und sie
    muss im Schnappschuss für die App stehen - dort hängt die Zeile im
    Anpassen-Blatt daran.
    """
    registry = EntityRegistry(EventBus())
    registry.meta_provider = {"demo.light": {"room_only": True}}.get
    events: list[dict] = []
    registry.bus.subscribe("entity_added", lambda t, d: events.append(d["entity"]))
    await registry.add(make_light())

    assert registry.get("demo.light").room_only is True
    assert events[0]["room_only"] is True


async def test_a_sensor_counts_house_wide_unless_someone_says_otherwise():
    registry = EntityRegistry(EventBus())
    registry.meta_provider = {}.get
    await registry.add(make_light())
    assert registry.get("demo.light").room_only is False


def test_remote_scenes_lesen_klemmt_auf_zwei_ohne_duplikate():
    """Das Rechnen hinter Punkt 646 - geteilt von Registry und Hub."""
    from homepilot.core.entity import remote_scenes_lesen

    assert remote_scenes_lesen(["kino", "zocken"]) == ["kino", "zocken"]
    # Eine dritte wird verworfen, nicht die zweite ersetzt.
    assert remote_scenes_lesen(["kino", "zocken", "party"]) == ["kino", "zocken"]
    assert remote_scenes_lesen(["kino", "kino"]) == ["kino"]
    assert remote_scenes_lesen(["", None, "kino"]) == ["kino"]
    assert remote_scenes_lesen(None) == []
    assert remote_scenes_lesen("kino") == []


async def test_meta_gives_up_to_two_scenes_to_the_remote():
    """Punkt 646: «Man soll angeben können, welche Szene unten an der
    Fernbedienung angezeigt werden soll - bis zu zwei.»"""
    registry = EntityRegistry(EventBus())
    registry.meta_provider = {
        "demo.light": {"remote_scenes": ["kino", "zocken"]}
    }.get
    await registry.add(make_light())
    assert registry.get("demo.light").remote_scenes == ["kino", "zocken"]


async def test_a_device_without_a_choice_has_no_remote_scenes():
    registry = EntityRegistry(EventBus())
    registry.meta_provider = {}.get
    await registry.add(make_light())
    assert registry.get("demo.light").remote_scenes == []


async def test_meta_says_whether_a_contact_hangs_on_a_window_or_a_door():
    """Homematic meldet beides als «contact» - hier steht, was gilt.

    Geraten wird sonst am Namen, und ein Kontakt namens «Waschküche»
    galt damit als Fenster. Was jemand einträgt, muss stärker sein als
    das Raten - und alles ausser «window» und «door» heisst «weiss ich
    nicht».
    """
    registry = EntityRegistry(EventBus())
    registry.meta_provider = {"demo.light": {"contact_kind": "door"}}.get
    await registry.add(make_light())
    assert registry.get("demo.light").contact_kind == "door"

    zweite = EntityRegistry(EventBus())
    zweite.meta_provider = {"demo.light": {"contact_kind": "tuer"}}.get
    await zweite.add(make_light())
    assert zweite.get("demo.light").contact_kind is None


async def test_printer_reported_as_light_becomes_a_switch_when_marked_as_printer():
    # Punkt 757: Der 3D-Drucker kam als Licht herein - und ging bei
    # «alle Lichter aus» mit aus. Die Wahl ändert die Art selbst.
    registry = EntityRegistry(EventBus())
    registry.meta_provider = {"demo.light": {"device_art": "drucker"}}.get
    await registry.add(make_light())

    drucker = registry.get("demo.light")
    assert drucker.kind == EntityKind.SWITCH
    assert drucker.as_dict()["device_art"] == "drucker"
    # Was die Integration gemeldet hat, bleibt stehen - sonst gäbe es
    # keinen Weg zurück.
    assert drucker.as_dict()["native_kind"] == EntityKind.LIGHT


async def test_clearing_the_device_art_restores_the_reported_kind():
    registry = EntityRegistry(EventBus())
    registry.meta_provider = {"demo.light": {"device_art": "ventilator"}}.get
    await registry.add(make_light())

    await registry.set_meta("demo.light", {})

    assert registry.get("demo.light").kind == EntityKind.LIGHT
    assert registry.get("demo.light").device_art is None


async def test_device_art_is_ignored_for_unknown_words_and_other_kinds():
    registry = EntityRegistry(EventBus())
    registry.meta_provider = {
        "demo.light": {"device_art": "raumschiff"},
        "demo.store": {"device_art": "licht"},
    }.get
    await registry.add(make_light())
    await registry.add(
        Entity(id="demo.store", kind=EntityKind.COVER, name="Store", integration="demo")
    )

    assert registry.get("demo.light").kind == EntityKind.LIGHT
    # Aus einer Store wird kein Licht: Nur Licht und Schalter kennen
    # dieselben zwei Befehle.
    assert registry.get("demo.store").kind == EntityKind.COVER
    assert registry.get("demo.store").device_art is None


# ── Aus dem Namen schliessen ───────────────────────────────────────────
#
# Gemeldet mit Bild: «K2 Plus – Licht» und «Monitore – Licht», beide mit
# Glühbirne. Die Wahl «Was ist das?» gab es schon; nur traf sie niemand.


def _geraet(kennung: str, name: str, kind: str = EntityKind.LIGHT) -> Entity:
    return Entity(id=kennung, kind=kind, name=name, integration="demo", commands=["turn_on", "turn_off"])


def test_the_name_says_what_a_device_is_where_it_is_unmistakable():
    from homepilot.core import geraeteart

    aus_name = geraeteart.art_aus_name
    assert aus_name("K2 Plus") == "drucker"
    assert aus_name("Creality K2 Plus") == "drucker"
    assert aus_name("3D-Drucker Keller") is None  # «Keller»: könnte auch das Licht dort sein
    assert aus_name("Drucker") == "drucker"
    assert aus_name("Monitore") == "bildschirm"
    assert aus_name("Bildschirm links") == "bildschirm"
    assert aus_name("Ventilator") == "ventilator"
    # Wer von Licht spricht, meint Licht - auch neben einem Monitor.
    assert aus_name("Monitorlicht") is None
    assert aus_name("Lampe Drucker") is None
    # Und was nichts sagt, bleibt, wie es gemeldet ist.
    for name in ("Büro", "Stehlampe", "Decke", "Heizungsraum", "", None):
        assert aus_name(name) is None


async def test_a_printer_and_the_monitors_reported_as_lights_stop_being_lights_by_their_names():
    registry = EntityRegistry(EventBus())
    await registry.add(_geraet("demo.k2", "K2 Plus"))
    await registry.add(_geraet("demo.monitore", "Monitore"))
    await registry.add(_geraet("demo.decke", "Decke"))

    drucker, monitore, decke = (registry.get(k) for k in ("demo.k2", "demo.monitore", "demo.decke"))
    assert (drucker.kind, drucker.device_art, drucker.device_art_guessed) == (EntityKind.SWITCH, "drucker", True)
    assert (monitore.kind, monitore.device_art) == (EntityKind.SWITCH, "bildschirm")
    assert monitore.as_dict()["device_art_guessed"] is True
    # Was die Integration gemeldet hat, bleibt stehen.
    assert drucker.native_kind == EntityKind.LIGHT
    # Ein gewöhnliches Licht bleibt eines.
    assert (decke.kind, decke.device_art, decke.device_art_guessed) == (EntityKind.LIGHT, None, False)


async def test_a_choice_beats_the_name_also_the_choice_to_leave_it_as_reported():
    registry = EntityRegistry(EventBus())
    registry.meta_provider = {
        # Eine Lampe hinter dem Monitor, die jemand «Monitore» genannt hat.
        "demo.monitore": {"device_art": "licht"},
        # «Wie gemeldet», ausdrücklich: kein Raten mehr.
        "demo.k2": {"device_art": "gemeldet"},
    }.get
    await registry.add(_geraet("demo.monitore", "Monitore"))
    await registry.add(_geraet("demo.k2", "K2 Plus"))

    monitore, k2 = registry.get("demo.monitore"), registry.get("demo.k2")
    assert (monitore.kind, monitore.device_art, monitore.device_art_guessed) == (EntityKind.LIGHT, "licht", False)
    assert (k2.kind, k2.device_art, k2.device_art_guessed) == (EntityKind.LIGHT, None, False)


async def test_the_name_given_in_the_app_counts_and_renaming_takes_effect_at_once():
    registry = EntityRegistry(EventBus())
    await registry.add(_geraet("demo.dose", "Steckdose 3", EntityKind.SWITCH))
    assert registry.get("demo.dose").device_art is None

    await registry.set_meta("demo.dose", {"name": "Monitore"})
    dose = registry.get("demo.dose")
    # Eine Steckdose bleibt ein Schalter - aber sie heisst jetzt, was daran hängt.
    assert (dose.kind, dose.device_art, dose.device_art_guessed) == (EntityKind.SWITCH, "bildschirm", True)
