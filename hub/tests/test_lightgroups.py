"""Mehrere Lampen als eine Leuchte.

Der Fall: Eine Deckenlampe besteht aus fünf Spots, und die Bridge meldet
fünf Lichter. Der Gewinn entsteht erst dadurch, dass die Spots danach
verschwinden – sonst steht bloss eine Kachel mehr da und die Zählung ist
doppelt.
"""

import asyncio

import pytest
from fastapi.testclient import TestClient

from homepilot.api import create_app
from homepilot.core.entity import Entity, EntityKind
from homepilot.core.hub import Hub
from homepilot.integrations.group import (
    combined_state,
    merged_commands,
    never_switched,
    slug,
)

from .conftest import make_config


class FakeMember:
    """Ein Mitglied, so viel davon wie combined_state braucht."""

    def __init__(self, state, commands=(), available=True):
        self.state = state
        self.commands = list(commands)
        self.available = available


def test_slug_stays_stable():
    """Die Kennung steht später in Szenen und Abläufen - sie darf sich
    nicht ändern, nur weil jemand den Namen anders schreibt."""
    assert slug("Deckenlampe Wohnzimmer") == "deckenlampe_wohnzimmer"
    assert slug("  Spot-Reihe #2 ") == "spot_reihe_2"
    assert slug("---") == "leuchte"


def test_one_lit_spot_means_the_lamp_is_on():
    """Das ist die Frage, die man beim Hereinkommen stellt."""
    members = [
        FakeMember({"state": "off"}),
        FakeMember({"state": "on"}),
        FakeMember({"state": "off"}),
    ]
    shaped = combined_state(members, True)
    assert shaped["state"] == "on"
    assert shaped["members"] == 3
    assert shaped["members_on"] == 1

    assert combined_state([FakeMember({"state": "off"})], True)["state"] == "off"


def test_brightness_averages_only_the_lit_spots():
    """Ein ausgeschalteter Spot mit gespeicherten 0 % zöge den Wert sonst
    nach unten, und die Anzeige wäre falsch."""
    members = [
        FakeMember({"state": "on", "brightness": 80}),
        FakeMember({"state": "on", "brightness": 60}),
        FakeMember({"state": "off", "brightness": 0}),
    ]
    assert combined_state(members, True)["brightness"] == 70
    # Ohne eingeschaltetes Mitglied gibt es keine Helligkeit zu zeigen.
    assert "brightness" not in combined_state([FakeMember({"state": "off"})], True)


def test_a_lamp_can_do_what_any_of_its_spots_can():
    """Bewusst die Vereinigung: Hat ein Spot Farbe und ein anderer nur
    Weiss, soll die Farbe trotzdem bedienbar sein."""
    members = [
        FakeMember({}, ["turn_on", "turn_off", "set_brightness"]),
        FakeMember({}, ["turn_on", "turn_off", "set_color"]),
    ]
    can = merged_commands(members, True)
    assert "set_brightness" in can and "set_color" in can
    # Schalten geht immer, auch wenn gerade kein Mitglied erreichbar ist.
    assert merged_commands([None], True)[:3] == ["turn_on", "turn_off", "toggle"]
    # Ein Schalter bekommt keine Lichtbefehle angedichtet.
    assert "set_color" not in merged_commands(members, False)


def test_die_leuchte_reicht_die_farbtemperatur_weiter():
    """Hier stand einmal `set_temperature` (der Sollwert eines
    Thermostats) und `set_white` (gibt es in keiner Integration) - die
    Farbtemperatur heisst überall `set_color_temp`. Folge: Eine
    Deckenlampe aus fünf Spots liess sich nirgends auf Warmweiss stellen,
    obwohl jeder Spot es kann."""
    members = [FakeMember({}, ["turn_on", "turn_off", "set_color_temp"])]
    assert "set_color_temp" in merged_commands(members, True)
    # Und nichts Erfundenes: Was kein Mitglied kann, steht auch nicht da.
    assert "set_temperature" not in merged_commands(members, True)
    assert "set_white" not in merged_commands(members, True)


def _hub():
    return Hub(
        make_config(
            token="geheim",
            users=[{"name": "Stefan", "role": "besitzer", "token": "t-stefan"}],
            integrations=[{"integration": "demo"}, {"integration": "group"}],
        )
    )


def test_members_disappear_from_the_normal_views():
    """Ohne das wäre nichts gewonnen - es stünde nur eine Kachel mehr da."""
    hub = _hub()
    with TestClient(create_app(hub)) as client:
        headers = {"Authorization": "Bearer t-stefan"}
        created = client.post(
            "/api/lightgroups",
            json={
                "name": "Deckenlampe Wohnzimmer",
                "members": ["demo.light_livingroom", "demo.light_bedroom"],
            },
            headers=headers,
        )
        assert created.status_code == 200
        assert created.json()["id"] == "group.deckenlampe_wohnzimmer"

        entities = {e["id"]: e for e in client.get("/api/entities", headers=headers).json()}
        # Die Leuchte gibt es …
        assert "group.deckenlampe_wohnzimmer" in entities
        # … und die Spots tragen jetzt, wozu sie gehören.
        for member in ("demo.light_livingroom", "demo.light_bedroom"):
            assert entities[member]["combined_into"] == "group.deckenlampe_wohnzimmer"

        # Schalten der Leuchte schaltet beide Spots.
        geschaltet = client.post(
            "/api/entities/group.deckenlampe_wohnzimmer/command",
            json={"command": "turn_on"},
            headers=headers,
        )
        assert geschaltet.status_code == 200
        for member in ("demo.light_livingroom", "demo.light_bedroom"):
            assert (
                client.get(f"/api/entities/{member}", headers=headers).json()["state"]["state"]
                == "on"
            )


def test_a_spot_belongs_to_one_lamp_only():
    """Sonst wäre unklar, welche Leuchte ihn schaltet."""
    hub = _hub()
    with TestClient(create_app(hub)) as client:
        headers = {"Authorization": "Bearer t-stefan"}
        client.post(
            "/api/lightgroups",
            json={"name": "Decke", "members": ["demo.light_livingroom", "demo.light_bedroom"]},
            headers=headers,
        )
        doppelt = client.post(
            "/api/lightgroups",
            json={"name": "Andere", "members": ["demo.light_livingroom", "demo.switch_coffee"]},
            headers=headers,
        )
        assert doppelt.status_code == 409

        # Eine Leuchte mit nur einem Mitglied fasst nichts zusammen.
        assert (
            client.post(
                "/api/lightgroups",
                json={"name": "Einzeln", "members": ["demo.switch_coffee"]},
                headers=headers,
            ).status_code
            == 400
        )


def test_dissolving_a_lamp_gives_the_spots_back():
    hub = _hub()
    with TestClient(create_app(hub)) as client:
        headers = {"Authorization": "Bearer t-stefan"}
        client.post(
            "/api/lightgroups",
            json={"name": "Decke", "members": ["demo.light_livingroom", "demo.light_bedroom"]},
            headers=headers,
        )
        assert client.delete("/api/lightgroups/group.decke", headers=headers).status_code == 200

        entities = {e["id"]: e for e in client.get("/api/entities", headers=headers).json()}
        assert "group.decke" not in entities
        for member in ("demo.light_livingroom", "demo.light_bedroom"):
            assert entities[member]["combined_into"] is None


def test_members_can_stay_visible_if_wanted():
    """Zwei Stehlampen, die man meist gemeinsam und manchmal einzeln
    schaltet: Dort ist das Ausblenden falsch. Bei der Deckenlampe mit
    fünf Spots ist es der ganze Sinn - deshalb ist es die Vorgabe."""
    hub = _hub()
    with TestClient(create_app(hub)) as client:
        headers = {"Authorization": "Bearer t-stefan"}
        client.post(
            "/api/lightgroups",
            json={
                "name": "Stehlampen",
                "members": ["demo.light_livingroom", "demo.light_bedroom"],
                "hide_members": False,
            },
            headers=headers,
        )
        entities = {e["id"]: e for e in client.get("/api/entities", headers=headers).json()}
        assert "group.stehlampen" in entities
        # Sichtbar geblieben - und trotzdem Mitglied.
        for member in ("demo.light_livingroom", "demo.light_bedroom"):
            assert entities[member]["combined_into"] is None

        # Geschaltet werden sie trotzdem gemeinsam.
        client.post(
            "/api/entities/group.stehlampen/command",
            json={"command": "turn_on"},
            headers=headers,
        )
        for member in ("demo.light_livingroom", "demo.light_bedroom"):
            assert (
                client.get(f"/api/entities/{member}", headers=headers).json()["state"]["state"]
                == "on"
            )


def _shared_hub():
    """Zwei Benutzer am selben Hub - Stefan darf einrichten, Livia nicht."""
    return Hub(
        make_config(
            token="geheim",
            users=[
                {"name": "Stefan", "role": "besitzer", "token": "t-stefan"},
                {"name": "Livia", "role": "bewohner", "token": "t-livia"},
            ],
            integrations=[{"integration": "demo"}, {"integration": "group"}],
        )
    )


def test_a_lamp_made_on_one_device_reaches_all_the_others():
    """Zusammenfassen ist eine Eigenschaft des Hauses, keine Ansichtssache
    des Geräts, auf dem man gerade tippt: Wer die Deckenlampe einmal
    anlegt, soll sie auf jedem Telefon und bei jeder Person vorfinden -
    ohne dort dasselbe noch einmal zu tun."""
    hub = _shared_hub()
    with TestClient(create_app(hub)) as client:
        stefan = {"Authorization": "Bearer t-stefan"}
        livia = {"Authorization": "Bearer t-livia"}

        # Livia hat die App offen, während Stefan zusammenfasst.
        with client.websocket_connect("/ws?token=t-livia") as livias_app:
            assert livias_app.receive_json()["type"] == "snapshot"

            client.post(
                "/api/lightgroups",
                json={
                    "name": "Deckenlampe Wohnzimmer",
                    "members": ["demo.light_livingroom", "demo.light_bedroom"],
                },
                headers=stefan,
            )

            # Ihr Gerät erfährt davon von selbst: die neue Leuchte kommt
            # dazu, die Spots melden, wozu sie jetzt gehören.
            angekommen: dict[str, str | None] = {}
            for _ in range(6):
                message = livias_app.receive_json()
                entity = message.get("entity") or {}
                if message["type"] == "entity_added":
                    angekommen[entity["id"]] = "neu"
                elif message["type"] == "state_changed":
                    angekommen[entity["id"]] = entity.get("combined_into")
                if "group.deckenlampe_wohnzimmer" in angekommen and len(angekommen) >= 3:
                    break

        assert angekommen.get("group.deckenlampe_wohnzimmer") == "neu"
        for member in ("demo.light_livingroom", "demo.light_bedroom"):
            assert angekommen.get(member) == "group.deckenlampe_wohnzimmer"

        # Und auch, wer erst später hinzukommt, sieht dasselbe Haus.
        entities = {e["id"]: e for e in client.get("/api/entities", headers=livia).json()}
        assert "group.deckenlampe_wohnzimmer" in entities
        assert entities["demo.light_livingroom"]["combined_into"] == (
            "group.deckenlampe_wohnzimmer"
        )
        assert [row["name"] for row in client.get("/api/lightgroups", headers=livia).json()[
            "groups"
        ]] == ["Deckenlampe Wohnzimmer"]

        # Einrichten bleibt trotzdem Sache der Besitzerin bzw. des
        # Besitzers - sonst löst das Kind die Deckenlampe versehentlich auf.
        verweigert = client.post(
            "/api/lightgroups",
            json={"name": "Noch eine", "members": ["demo.switch_coffee", "demo.light_kitchen"]},
            headers=livia,
        )
        assert verweigert.status_code == 403


def test_a_lamp_can_be_changed_without_losing_its_identity():
    """Ändern statt auflösen-und-neu-anlegen: Die Kennung «group.decke»
    steht in Szenen, Abläufen und der Raumzuordnung. Wer nur den Namen
    korrigieren will, darf sie nicht verlieren - sonst zeigen alle
    Verweise ins Leere, und niemand sieht, woran es lag."""
    hub = _hub()
    with TestClient(create_app(hub)) as client:
        headers = {"Authorization": "Bearer t-stefan"}
        client.post(
            "/api/lightgroups",
            json={"name": "Decke", "members": ["demo.light_livingroom", "demo.light_bedroom"]},
            headers=headers,
        )
        client.put(
            "/api/entities/group.decke/room",
            json={"room": "Wohnzimmer"},
            headers=headers,
        )

        geaendert = client.put(
            "/api/lightgroups/group.decke",
            json={
                "name": "Deckenlampe Wohnzimmer",
                "members": ["demo.light_livingroom", "demo.switch_coffee"],
            },
            headers=headers,
        )
        assert geaendert.status_code == 200
        # Die Kennung bleibt, obwohl der Name ein ganz anderer ist.
        assert geaendert.json()["id"] == "group.decke"

        entities = {e["id"]: e for e in client.get("/api/entities", headers=headers).json()}
        assert entities["group.decke"]["name"] == "Deckenlampe Wohnzimmer"
        # Der Raum überlebt den Neuaufbau - sonst stünde die Leuchte nach
        # jeder Namenskorrektur wieder raumlos da.
        assert entities["group.decke"]["room"] == "Wohnzimmer"
        # Neues Mitglied drin, altes wieder frei.
        assert entities["demo.switch_coffee"]["combined_into"] == "group.decke"
        assert entities["demo.light_bedroom"]["combined_into"] is None


def test_changing_a_lamp_keeps_the_rules_that_apply_when_creating_one():
    """Dieselben Grenzen wie beim Anlegen - sonst liesse sich über den
    Umweg «ändern» eine Lampe zwei Leuchten zuschlagen."""
    hub = _hub()
    with TestClient(create_app(hub)) as client:
        headers = {"Authorization": "Bearer t-stefan"}
        client.post(
            "/api/lightgroups",
            json={"name": "Decke", "members": ["demo.light_livingroom", "demo.light_bedroom"]},
            headers=headers,
        )
        client.post(
            "/api/lightgroups",
            json={"name": "Küche", "members": ["demo.switch_coffee", "demo.motion_hall"]},
            headers=headers,
        )

        # Eine Lampe der anderen Leuchte wegnehmen: nein.
        doppelt = client.put(
            "/api/lightgroups/decke",
            json={"name": "Decke", "members": ["demo.light_livingroom", "demo.switch_coffee"]},
            headers=headers,
        )
        assert doppelt.status_code == 409

        # Die eigenen Mitglieder behalten: selbstverständlich ja.
        gleich = client.put(
            "/api/lightgroups/decke",
            json={"name": "Decke oben", "members": ["demo.light_livingroom", "demo.light_bedroom"]},
            headers=headers,
        )
        assert gleich.status_code == 200

        # Zu wenige Mitglieder, und eine Leuchte, die es nicht gibt.
        assert (
            client.put(
                "/api/lightgroups/decke",
                json={"name": "Decke", "members": ["demo.light_livingroom"]},
                headers=headers,
            ).status_code
            == 400
        )
        assert (
            client.put(
                "/api/lightgroups/gibtsnicht",
                json={"name": "X", "members": ["demo.light_livingroom", "demo.light_bedroom"]},
                headers=headers,
            ).status_code
            == 404
        )


async def test_die_leuchte_lernt_dazu_wenn_ihre_spots_spaeter_kommen():
    """Der Fall aus dem Haus: «Hier kann ich immer noch nicht die
    Helligkeit, Farbe und wie weiss das Licht sein soll einstellen.»

    Die Befehlsliste einer Leuchte entsteht beim Anlegen aus den
    Mitgliedern, die *in dem Moment* schon registriert sind. Eine
    Hue-Bridge meldet sich langsamer, als der Hub startet: Dann ist
    keines da, und die Leuchte bleibt bei «ein, aus, umschalten» -
    bisher für immer, denn nachgezogen wurde nur der Zustand. Im
    Ablauf-Editor fehlten damit Helligkeit, Farbe und Weissanteil; die
    drei hängen an genau dieser Liste. Dass es mal ging und mal nicht,
    lag an der Reihenfolge beim Start.
    """
    from homepilot.core.entity import Entity, EntityKind

    hub = _hub()
    await hub.start()
    try:
        gruppe = hub.integrations.get("group")
        # Eine Leuchte, deren Spot es noch gar nicht gibt.
        await gruppe._build(
            [{"id": "decke", "name": "Decke", "members": ["hue.spot_1"]}]
        )
        leuchte = hub.registry.get("group.decke")
        assert leuchte is not None
        assert leuchte.commands == ["turn_on", "turn_off", "toggle"]

        # Jetzt meldet sich die Bridge.
        await hub.registry.add(
            Entity(
                id="hue.spot_1",
                kind=EntityKind.LIGHT,
                name="Spot 1",
                integration="hue",
                commands=["turn_on", "turn_off", "set_brightness", "set_color", "set_color_temp"],
                state={"state": "off"},
            )
        )
        await gruppe._recompute("group.decke")

        kann = hub.registry.get("group.decke").commands
        assert "set_brightness" in kann
        assert "set_color" in kann
        assert "set_color_temp" in kann
    finally:
        await hub.stop()


def test_die_leuchte_zeigt_die_farbe_nur_wenn_sich_alle_einig_sind():
    """Punkt 648: In der App war an einer Leuchte nie ein Farbpunkt
    markiert - `combined_state` reichte Farbe und Weisston gar nicht
    weiter. Man stellte Warmweiss ein und sah es nirgends.

    Fünf Spots in fünf Farben haben aber keine gemeinsame Farbe; dann
    bleibt der Punkt aus, und das ist die Wahrheit.
    """
    einig = [
        FakeMember({"state": "on", "color_temp": 370, "color_mode": "weiss"}),
        FakeMember({"state": "on", "color_temp": 370, "color_mode": "weiss"}),
    ]
    shaped = combined_state(einig, True)
    assert shaped["color_temp"] == 370
    assert shaped["color_mode"] == "weiss"

    uneinig = [
        FakeMember({"state": "on", "color_temp": 370}),
        FakeMember({"state": "on", "color_temp": 200}),
    ]
    assert "color_temp" not in combined_state(uneinig, True)


def test_ein_ausgeschalteter_spot_redet_bei_der_farbe_nicht_mit():
    """Dieselbe Überlegung wie bei der Helligkeit: Was nicht leuchtet,
    hat keine Farbe, die man sehen könnte - es trüge nur seinen
    gespeicherten Wert von gestern bei."""
    members = [
        FakeMember({"state": "on", "color": "#ff0000"}),
        FakeMember({"state": "off", "color": "#2e7cff"}),
    ]
    assert combined_state(members, True)["color"] == "#ff0000"


def test_ein_schalter_bekommt_keine_farbe_angedichtet():
    """`is_light` ist falsch - dann gibt es nichts einzufärben."""
    members = [FakeMember({"state": "on", "color": "#ff0000"})]
    assert "color" not in combined_state(members, False)


# ── Schloss und Alarmanlage ─────────────────────────────────────────────


# Die Anlage meldet sich entweder vor der Leuchte (wer «alarm» selbst vor
# «group» in die config.yaml schreibt) oder nach ihr (sonst hängt der Hub
# sie von selbst hinten an) - beides kommt vor, und beides muss gelten.
ANLAGE_VOR_UND_NACH_DER_LEUCHTE = pytest.mark.parametrize(
    "vorher", [[], [{"integration": "alarm"}]], ids=["anlage_nach_der_leuchte", "anlage_vor_der_leuchte"]
)


def _hub_mit_anlage_in_der_leuchte(vorher=()):
    """Eine Leuchte, in der die Alarmanlage und ein Schloss stecken - so,
    wie sie nur aus der config.yaml kommt: Die App bietet beides gar
    nicht an, und die Route nimmt beides nicht."""
    return Hub(
        make_config(
            token="geheim",
            users=[
                {"name": "Stefan", "role": "besitzer", "token": "t-stefan"},
                {"name": "Maja", "role": "kind", "token": "t-maja"},
            ],
            integrations=[
                {"integration": "demo"},
                *vorher,
                {
                    "integration": "group",
                    "groups": [
                        {
                            "id": "gehen",
                            "name": "Gehen",
                            "kind": "switch",
                            "members": ["demo.switch_coffee", "alarm.anlage", "nuki.tuer"],
                            "hide_members": False,
                        }
                    ],
                },
            ],
        )
    )


def _umgestelltes_schloss() -> Entity:
    """Ein Schloss, das jemand zum Schalter umgestellt hat und das (anders
    als die echten) Ein und Aus führt - der Fall, in dem nur noch
    ``native_kind`` sagt, was es ist."""
    return Entity(
        id="nuki.tuer",
        kind=EntityKind.SWITCH,
        native_kind=EntityKind.LOCK,
        name="Haustür",
        integration="nuki",
        state={"state": "locked"},
        commands=["lock", "unlock", "turn_on", "turn_off", "toggle"],
    )


def test_schloss_und_alarmanlage_zaehlen_nie_als_schaltbares_mitglied():
    """Beide Felder zählen, wie bei der Sperre des 3D-Hauses: Was als
    Schloss gemeldet ist, bleibt eines, egal was heute an der Kachel
    steht. Eine Lampe und eine Steckdose schaltet die Leuchte weiter."""
    schloss = Entity(id="nuki.tuer", kind=EntityKind.LOCK, name="Haustür", integration="nuki")
    anlage = Entity(id="alarm.anlage", kind=EntityKind.ALARM, name="Alarmanlage", integration="alarm")
    assert never_switched(schloss) and never_switched(anlage)
    assert never_switched(_umgestelltes_schloss())
    lampe = Entity(id="hue.spot_1", kind=EntityKind.LIGHT, name="Spot 1", integration="hue")
    dose = Entity(
        id="demo.switch_coffee",
        kind=EntityKind.SWITCH,
        native_kind=EntityKind.SWITCH,
        name="Kaffeemaschine",
        integration="demo",
    )
    assert not never_switched(lampe) and not never_switched(dose)


def test_eine_leuchte_schaltet_schloss_und_alarmanlage_nicht_mit(caplog):
    """Die Anlage führt «ein, aus, umschalten» mit Absicht - für den Knopf
    auf der Startseite. Als Mitglied einer Leuchte ging sie damit bei
    jedem «Leuchte aus» unscharf: für ein Kind an der Sperre der
    Befehlsroute vorbei (Punkt 497), im 3D-Haus an der Zusage «Schlösser
    und Alarmanlage nie» (Punkt 782). Die Kaffeemaschine daneben schaltet
    weiter - ein übersprungenes Mitglied ist kein Fehler der Leuchte."""
    hub = _hub_mit_anlage_in_der_leuchte()
    with TestClient(create_app(hub)) as client:
        stefan = {"Authorization": "Bearer t-stefan"}
        maja = {"Authorization": "Bearer t-maja"}
        client.portal.call(hub.registry.add, _umgestelltes_schloss())

        gesendet: list[tuple[str, str]] = []
        echt = hub.integrations.dispatch_command

        async def spion(entity_id, command, data=None):
            gesendet.append((entity_id, command))
            return await echt(entity_id, command, data)

        hub.integrations.dispatch_command = spion

        def befehl(kennung: str, command: str, kopf: dict, data: dict | None = None) -> int:
            return client.post(
                f"/api/entities/{kennung}/command",
                json={"command": command, "data": data or {}},
                headers=kopf,
            ).status_code

        def anlage() -> tuple[str, str | None]:
            zustand = hub.registry.get("alarm.anlage").state
            return zustand["state"], zustand["mode"]

        def kaffee() -> str:
            return hub.registry.get("demo.switch_coffee").state["state"]

        # Scharf, und die Kaffeemaschine läuft.
        assert befehl("alarm.anlage", "arm_night", stefan, {"force": True}) == 200
        assert befehl("demo.switch_coffee", "turn_on", stefan) == 200
        scharf = anlage()
        assert scharf[0] != "unscharf" and scharf[1] == "nacht"
        gesendet.clear()

        # «Aus» als Besitzer, dann «umschalten» zweimal als Kind: einmal
        # ein, einmal aus. Vorher hiess das: unscharf, scharf «ausser
        # Haus», wieder unscharf.
        with caplog.at_level("WARNING", logger="homepilot.integrations.group"):
            assert befehl("group.gehen", "turn_off", stefan) == 200
        assert kaffee() == "off" and anlage() == scharf
        assert befehl("group.gehen", "toggle", maja) == 200
        assert kaffee() == "on" and anlage() == scharf
        assert befehl("group.gehen", "toggle", maja) == 200
        assert kaffee() == "off" and anlage() == scharf
        assert {ziel for ziel, _ in gesendet} == {"group.gehen", "demo.switch_coffee"}
        assert hub.registry.get("nuki.tuer").state["state"] == "locked"
        # Wer sich über den stummen Schalter wundert, findet es im Log.
        zeilen = [zeile.getMessage() for zeile in caplog.records]
        assert any("alarm.anlage" in zeile and "group.gehen" in zeile for zeile in zeilen)

        # Der direkte Weg zur Anlage bleibt: Die Kachel entschärft.
        assert befehl("alarm.anlage", "turn_off", stefan) == 200
        assert anlage()[0] == "unscharf"
        gesendet.clear()
        # Und aus «unscharf» stellt die Leuchte auch nicht scharf.
        assert befehl("group.gehen", "turn_on", stefan) == 200
        assert kaffee() == "on" and anlage()[0] == "unscharf"
        assert gesendet == [("group.gehen", "turn_on"), ("demo.switch_coffee", "turn_on")]


def test_schloss_und_alarmanlage_nimmt_die_route_nicht_als_mitglied_an():
    """Der Besitzer soll es beim Anlegen erfahren, statt sich später über
    einen Schalter zu wundern, der die Anlage stumm auslässt."""
    hub = _hub()
    with TestClient(create_app(hub)) as client:
        headers = {"Authorization": "Bearer t-stefan"}
        client.portal.call(hub.registry.add, _umgestelltes_schloss())
        for heikel in ("alarm.anlage", "nuki.tuer"):
            abgelehnt = client.post(
                "/api/lightgroups",
                json={"name": "Abend", "members": ["demo.light_livingroom", heikel]},
                headers=headers,
            )
            assert abgelehnt.status_code == 400, heikel
            satz = abgelehnt.json()["detail"]
            assert "Schloss" in satz and "Alarmanlage" in satz and "ß" not in satz
        assert client.get("/api/lightgroups", headers=headers).json()["groups"] == []
        assert hub.registry.get("group.abend") is None

        # Dieselbe Grenze beim Ändern - sonst führte der Umweg hinein.
        client.post(
            "/api/lightgroups",
            json={"name": "Abend", "members": ["demo.light_livingroom", "demo.light_bedroom"]},
            headers=headers,
        )
        hinein = client.put(
            "/api/lightgroups/abend",
            json={"name": "Abend", "members": ["demo.light_livingroom", "alarm.anlage"]},
            headers=headers,
        )
        assert hinein.status_code == 400
        assert client.get("/api/lightgroups", headers=headers).json()["groups"][0]["members"] == [
            "demo.light_livingroom",
            "demo.light_bedroom",
        ]


def test_eine_alte_leuchte_mit_der_anlage_laesst_sich_aendern_wenn_die_anlage_dabei_geht():
    """Eine Leuchte, die die Anlage schon enthält (angelegt, bevor die
    Route das ablehnte): Sie darf nicht für immer festsitzen. Wer die
    Anlage herausnimmt, kommt durch - behalten lässt sie sich nicht."""
    hub = _hub()
    with TestClient(create_app(hub)) as client:
        headers = {"Authorization": "Bearer t-stefan"}
        hub.data.set(
            "light_groups",
            [
                {
                    "id": "gehen",
                    "name": "Gehen",
                    "members": ["demo.switch_coffee", "alarm.anlage"],
                    "kind": "switch",
                    "hide_members": False,
                }
            ],
        )
        client.portal.call(hub.integrations.get("group").rebuild)
        assert hub.registry.get("group.gehen") is not None

        behalten = client.put(
            "/api/lightgroups/gehen",
            json={
                "name": "Gehen neu",
                "members": ["demo.switch_coffee", "alarm.anlage"],
                "kind": "switch",
            },
            headers=headers,
        )
        assert behalten.status_code == 400
        assert hub.registry.get("group.gehen").name == "Gehen"

        ohne = client.put(
            "/api/lightgroups/gehen",
            json={
                "name": "Gehen",
                "members": ["demo.switch_coffee", "demo.light_bedroom"],
                "kind": "switch",
            },
            headers=headers,
        )
        assert ohne.status_code == 200
        assert client.get("/api/lightgroups", headers=headers).json()["groups"][0]["members"] == [
            "demo.switch_coffee",
            "demo.light_bedroom",
        ]


@ANLAGE_VOR_UND_NACH_DER_LEUCHTE
def test_eine_anlage_in_einer_leuchte_bleibt_sichtbar_weil_die_leuchte_sie_nicht_mitschaltet(
    vorher,
):
    """Der Rest nach der Sperre: Eine Leuchte aus der config.yaml, in der
    die Alarmanlage steckt, blendet ihre Mitglieder aus (Vorgabe
    ``hide_members``) - auch die Anlage. Die schaltet die Leuchte aber
    nicht mehr mit; sie stünde damit in keinem Zimmer, in keiner Suche und
    nicht im 3D-Haus, ohne dass die Leuchte sie ersetzte. Ausgeblendet
    wird nur, was die Leuchte auch wirklich führt."""
    hub = Hub(
        make_config(
            token="geheim",
            users=[{"name": "Stefan", "role": "besitzer", "token": "t-stefan"}],
            integrations=[
                {"integration": "demo"},
                *vorher,
                {
                    "integration": "group",
                    # Ohne ``hide_members``: Die Vorgabe ist das Ausblenden.
                    "groups": [
                        {
                            "id": "gehen",
                            "name": "Gehen",
                            "kind": "switch",
                            "members": ["demo.switch_coffee", "alarm.anlage"],
                        }
                    ],
                },
            ],
        )
    )
    with TestClient(create_app(hub)) as client:
        headers = {"Authorization": "Bearer t-stefan"}
        entities = {e["id"]: e for e in client.get("/api/entities", headers=headers).json()}
        assert "group.gehen" in entities
        # Die Kaffeemaschine geht in der Leuchte auf, die Anlage nicht.
        assert entities["demo.switch_coffee"]["combined_into"] == "group.gehen"
        assert entities["alarm.anlage"]["combined_into"] is None


async def test_ein_schloss_das_sich_spaeter_meldet_wird_nicht_in_die_leuchte_ausgeblendet(caplog):
    """Dasselbe für ein Mitglied, das sich nach dem Aufbau meldet: Beim
    Eintragen in die Registry weiss die Leuchte noch nicht, was es ist -
    die Art steht erst danach da. Spätestens beim Aufnehmen (``entity_added``)
    wird es richtiggestellt, sonst bliebe die Haustür für immer
    ausgeblendet, die Leuchte schaltete sie aber nicht. Und auch der
    Hinweis im Log kommt dann, nicht erst mit dem ersten Befehl."""
    hub = _hub()
    await hub.start()
    try:
        gruppe = hub.integrations.get("group")
        await gruppe._build(
            [{"id": "gehen", "name": "Gehen", "members": ["demo.switch_coffee", "nuki.tuer"]}]
        )
        assert hub.registry.get("demo.switch_coffee").combined_into == "group.gehen"

        with caplog.at_level("WARNING", logger="homepilot.integrations.group"):
            await hub.registry.add(_umgestelltes_schloss())
            await asyncio.gather(*gruppe._tasks)
        assert hub.registry.get("nuki.tuer").combined_into is None
        # Die Kaffeemaschine bleibt, wo sie war.
        assert hub.registry.get("demo.switch_coffee").combined_into == "group.gehen"
        zeilen = [zeile.getMessage() for zeile in caplog.records]
        assert len([z for z in zeilen if "group.gehen" in z and "nuki.tuer" in z]) == 1
    finally:
        await hub.stop()


@ANLAGE_VOR_UND_NACH_DER_LEUCHTE
def test_eine_leuchte_mit_der_anlage_sagt_beim_start_warum_sie_sie_nicht_mitschaltet(
    caplog, vorher
):
    """Wer eine Leuchte «Gehen» mit der Anlage als Mitglied in der
    config.yaml hat, bekommt sie seit der Sperre nicht mehr scharf. Der
    Befehl an die Leuchte meldet weiter «ok» - die Zeile im Log, die es
    erklärt, kam bisher erst mit dem ersten Befehl. Jetzt steht sie schon
    beim Start da, einmal je Mitglied."""
    hub = _hub_mit_anlage_in_der_leuchte(vorher)
    with caplog.at_level("WARNING", logger="homepilot.integrations.group"):
        with TestClient(create_app(hub)):
            pass
    zeilen = [
        zeile.getMessage()
        for zeile in caplog.records
        if "group.gehen" in zeile.getMessage() and "alarm.anlage" in zeile.getMessage()
    ]
    assert len(zeilen) == 1
    assert "nicht mitgeschaltet" in zeilen[0]
    # Die Kaffeemaschine ist ein gewöhnliches Mitglied - kein Wort darüber.
    assert not any("demo.switch_coffee" in zeile.getMessage() for zeile in caplog.records)
