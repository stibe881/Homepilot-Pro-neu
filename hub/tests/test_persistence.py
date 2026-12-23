"""Was in der App entsteht, muss einen Neustart überleben."""

import json
import os

from fastapi.testclient import TestClient

from homepilot.api import create_app
from homepilot.core import persistence
from homepilot.core.config import ApiConfig, HubConfig
from homepilot.core.hub import Hub
from homepilot.core.persistence import DataStore, rettungsmeldung

OWNER = {"name": "Stefan", "role": "besitzer", "token": "t-owner"}


def make_config(data_file):
    return HubConfig(
        api=ApiConfig(),
        integrations=[{"integration": "demo"}],
        users=[OWNER],
        data_file=str(data_file),
    )


def auth(token="t-owner"):
    return {"Authorization": f"Bearer {token}"}


def test_datastore_writes_atomically(tmp_path):
    path = tmp_path / "daten.json"
    store = DataStore(path)
    store.set("users", [{"name": "Gast", "token": "g"}])

    assert json.loads(path.read_text())["users"][0]["name"] == "Gast"
    # Keine halben Dateien liegen lassen.
    assert list(tmp_path.glob("*.tmp")) == []
    # Tokens stehen darin – niemand sonst soll sie lesen.
    assert oct(path.stat().st_mode)[-3:] == "600"


def test_a_burst_of_writes_becomes_one_write(tmp_path):
    """Drei set() in einer Runde (Energie-Tage, -Stunden, Ablauf-Verlauf)
    sollen die Datei einmal schreiben, nicht dreimal - und flush() holt
    den Rest nach, ohne dass etwas verloren geht."""
    path = tmp_path / "daten.json"
    store = DataStore(path)
    store.set("users", [{"name": "Gast", "token": "g"}])
    # Der erste Schreibvorgang landet sofort …
    assert json.loads(path.read_text())["users"][0]["name"] == "Gast"

    # … der Schwall direkt danach nur im Speicher.
    store.set("audit", [{"was": "eins"}])
    store.set("audit", [{"was": "zwei"}])
    assert json.loads(path.read_text())["audit"] == []

    # flush() (im Hub im Takt und beim Halt) bringt den letzten Stand.
    store.flush()
    assert json.loads(path.read_text())["audit"] == [{"was": "zwei"}]
    # Und ohne Vorgemerktes schreibt flush() nicht erneut.
    before = path.stat().st_mtime_ns
    store.flush()
    assert path.stat().st_mtime_ns == before


def test_broken_file_does_not_stop_the_hub(tmp_path):
    path = tmp_path / "kaputt.json"
    path.write_text("{kein json", encoding="utf-8")
    assert DataStore(path).load()["users"] == []


# Punkt 589: Eine unlesbare Datendatei wurde beim ersten Schreiben durch
# eine leere ersetzt - und die Tagessicherung kopierte danach den leeren
# Stand, bis keine gute mehr übrig war.


def _gute_sicherung(path, users, name="homepilot-data-2026-01-01_030000"):
    """Eine echte Sicherung über den Store selbst - Archiv wie im Betrieb."""
    store = DataStore(path)
    store.set("users", users)
    made = store.backup()
    assert made is not None
    folder = path.parent / "backups"
    ziel = folder / f"{name}.tar.gz"
    (folder / made["name"]).rename(ziel)
    return ziel


def test_unlesbare_datei_wird_beiseitegelegt_statt_ueberschrieben(tmp_path):
    path = tmp_path / "homepilot-data.json"
    path.write_text('{"users": [{"name": "Stefan"', encoding="utf-8")

    store = DataStore(path)
    store.load()
    # Was der Start direkt danach tut (hub.py: data.set("lauf", …)).
    store.set("lauf", [{"state": "laeuft"}])

    kaputt = list(tmp_path.glob("homepilot-data.json.kaputt-*"))
    assert len(kaputt) == 1
    assert kaputt[0].read_text(encoding="utf-8") == '{"users": [{"name": "Stefan"'
    assert store.zustand()["kaputt"] == [kaputt[0].name]


def test_unlesbare_datei_laedt_die_juengste_lesbare_sicherung(tmp_path):
    path = tmp_path / "homepilot-data.json"
    _gute_sicherung(path, [{"name": "Alt", "token": "a"}], "homepilot-data-2026-01-01_030000")
    _gute_sicherung(path, [{"name": "Neu", "token": "n"}], "homepilot-data-2026-01-02_030000")
    # Die jüngste ist auf derselben Platte mitbeschädigt - dann eben die davor.
    juengste = tmp_path / "backups" / "homepilot-data-2026-01-03_030000.json"
    juengste.write_text("{halb", encoding="utf-8")
    for alter, datei in enumerate(sorted((tmp_path / "backups").iterdir())):
        os.utime(datei, (1_000_000 + alter, 1_000_000 + alter))
    path.write_text("\x00\x00", encoding="utf-8")

    store = DataStore(path)
    assert [u["name"] for u in store.load()["users"]] == ["Neu"]
    assert store.rettung is not None
    assert store.rettung["sicherung"] == "homepilot-data-2026-01-02_030000.tar.gz"
    # Gleich auf der Platte, damit der zweite load() beim Start ihn liest.
    assert json.loads(path.read_text())["users"][0]["name"] == "Neu"
    assert [u["name"] for u in store.load()["users"]] == ["Neu"]


def test_kaputtes_utf8_und_fremde_form_gelten_auch_als_unlesbar(tmp_path):
    for inhalt in (b"\xff\xfe{}", b"[1, 2]", b"null"):
        ordner = tmp_path / str(len(list(tmp_path.iterdir())))
        ordner.mkdir()
        path = ordner / "homepilot-data.json"
        path.write_bytes(inhalt)
        store = DataStore(path)
        assert store.load()["users"] == []
        assert store.rettung is not None
        assert list(ordner.glob("homepilot-data.json.kaputt-*"))


def test_im_notlauf_entsteht_keine_neue_sicherung(tmp_path):
    """Sonst verdrängt der gerettete - oder gar leere - Stand die ältesten guten."""
    path = tmp_path / "homepilot-data.json"
    _gute_sicherung(path, [{"name": "Stefan", "token": "s"}])
    path.write_text("{kaputt", encoding="utf-8")
    store = DataStore(path)
    store.load()
    vorher = sorted(p.name for p in (tmp_path / "backups").iterdir())

    assert store.backup() is None
    assert sorted(p.name for p in (tmp_path / "backups").iterdir()) == vorher


def test_zurueckspielen_beendet_den_notlauf(tmp_path):
    path = tmp_path / "homepilot-data.json"
    sicherung = _gute_sicherung(path, [{"name": "Stefan", "token": "s"}])
    path.write_text("{kaputt", encoding="utf-8")
    store = DataStore(path)
    store.load()

    store.restore_backup(sicherung.name)
    assert store.rettung is None
    assert store.backup() is not None


def test_ohne_lesbare_sicherung_startet_er_leer_und_meldet_es(tmp_path):
    path = tmp_path / "homepilot-data.json"
    path.write_text("{kaputt", encoding="utf-8")
    store = DataStore(path)
    assert store.load()["users"] == []
    assert store.rettung is not None
    assert store.rettung["sicherung"] is None
    titel, text = rettungsmeldung(store.rettung)
    assert titel == "Datendatei unlesbar"
    assert "keine Sicherung" in text
    assert store.rettung["kaputt"] in text


def test_laesst_sie_sich_nicht_beiseitelegen_wird_nichts_darueber_geschrieben(
    tmp_path, monkeypatch
):
    path = tmp_path / "homepilot-data.json"
    path.write_text("{kaputt", encoding="utf-8")

    def verweigert(*_args, **_kwargs):
        raise PermissionError("nur lesbar")

    monkeypatch.setattr(persistence.os, "replace", verweigert)
    store = DataStore(path)
    store.load()
    monkeypatch.undo()

    store.set("lauf", [{"state": "laeuft"}])
    store.flush()
    assert path.read_text(encoding="utf-8") == "{kaputt"
    assert store.rettung is not None and store.rettung["gesperrt"] is True
    assert "speichert der Hub nichts" in rettungsmeldung(store.rettung)[1]


def test_ein_gescheiterter_schreibvorgang_bleibt_vorgemerkt(tmp_path, monkeypatch, caplog):
    """Früher stand _dirty = False vor dem Schreiben: Bei voller Platte war
    die Änderung bis zum nächsten set() still weg."""
    path = tmp_path / "homepilot-data.json"
    store = DataStore(path)
    store.set("users", [{"name": "Alt", "token": "a"}])

    echt = persistence.os.fsync

    def voll(_fd):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(persistence.os, "fsync", voll)
    store._last_write = 0.0
    store.set("users", [{"name": "Neu", "token": "n"}])
    store._last_write = 0.0
    store.flush()
    assert store.zustand()["schreibfehler"]["error"].endswith("No space left on device")
    # Im Log nur einmal, obwohl der Takt es jede Sekunde wieder versucht.
    assert sum("nicht speichern" in r.message for r in caplog.records) == 1
    assert list(tmp_path.glob("*.tmp")) == []

    monkeypatch.setattr(persistence.os, "fsync", echt)
    store._last_write = 0.0
    store.flush()
    assert json.loads(path.read_text())["users"][0]["name"] == "Neu"
    assert store.zustand()["schreibfehler"] is None


def test_der_hub_meldet_die_rettung_den_besitzern(tmp_path):
    import asyncio

    path = tmp_path / "daten.json"
    _gute_sicherung(path, [{"name": "Lina", "role": "bewohner", "token": "t-lina"}])
    path.write_text("{kaputt", encoding="utf-8")
    hub = Hub(make_config(path))
    hub.data.load()
    hub._load_stored_users()

    gesendet: list[dict] = []
    empfaenger: list[tuple] = []

    def recipients(users, to="all", category=None):
        empfaenger.append((to, category))
        return ["tok"]

    async def fake_send(tokens, title, body, data=None, category=None, **_):
        gesendet.append({"title": title, "body": body, "category": category})

    hub.push.recipients = recipients  # type: ignore[assignment]
    hub.push.send = fake_send  # type: ignore[assignment]
    asyncio.run(hub._melde_rettung())

    assert empfaenger == [("besitzer", "data_rescue")]
    assert gesendet[0]["title"] == "Daten aus Sicherung geladen"
    assert gesendet[0]["category"] == "data_rescue"
    assert hub.status()["data_store"]["rettung"]["sicherung"].endswith(".tar.gz")


def test_ohne_rettung_meldet_der_hub_nichts(tmp_path):
    import asyncio

    hub = Hub(make_config(tmp_path / "daten.json"))
    hub.data.load()

    async def fake_send(*_args, **_kwargs):
        raise AssertionError("keine Meldung erwartet")

    hub.push.send = fake_send  # type: ignore[assignment]
    asyncio.run(hub._melde_rettung())
    assert hub.status()["data_store"] == {"rettung": None, "schreibfehler": None, "kaputt": []}


def test_created_user_survives_a_restart(tmp_path):
    data_file = tmp_path / "daten.json"

    with TestClient(create_app(Hub(make_config(data_file)))) as client:
        created = client.post(
            "/api/users", json={"name": "Ferienwohnung", "role": "gast"}, headers=auth()
        )
        token = created.json()["user"]["token"]
        assert created.json()["user"]["editable"] is True

    # Neuer Hub, dieselbe Datei – der Zugang muss weiterhin gelten.
    with TestClient(create_app(Hub(make_config(data_file)))) as client:
        me = client.get("/api/me", headers=auth(token))
        assert me.status_code == 200
        assert me.json()["role"] == "gast"


def test_config_users_stay_read_only(tmp_path):
    with TestClient(create_app(Hub(make_config(tmp_path / "d.json")))) as client:
        response = client.delete("/api/users/Stefan", headers=auth())
        # Sich selbst löschen ist ohnehin gesperrt; entscheidend ist,
        # dass Konfigurationsbenutzer nicht in der Datei landen.
        assert response.status_code == 400
        assert client.get("/api/users", headers=auth()).json()[0]["editable"] is False


def test_automation_can_be_created_changed_and_deleted(tmp_path):
    data_file = tmp_path / "daten.json"
    neu = {
        "alias": "Abendlicht",
        "trigger": [{"type": "state", "entity_id": "demo.motion_hall", "to": "on"}],
        "action": [{"type": "command", "entity_id": "demo.light_bedroom",
                    "command": "turn_on"}],
    }

    with TestClient(create_app(Hub(make_config(data_file)))) as client:
        created = client.post("/api/automations", json=neu, headers=auth())
        assert created.status_code == 200
        automation_id = created.json()["automation"]["id"]

        listing = client.get("/api/automations", headers=auth()).json()["automations"]
        entry = next(item for item in listing if item["id"] == automation_id)
        assert entry["alias"] == "Abendlicht"
        assert entry["editable"] is True

        # Ändern
        assert (
            client.put(
                f"/api/automations/{automation_id}",
                json={**neu, "alias": "Abendlicht neu"},
                headers=auth(),
            ).status_code
            == 200
        )

    # Nach dem Neustart noch da – und wirksam.
    with TestClient(create_app(Hub(make_config(data_file)))) as client:
        listing = client.get("/api/automations", headers=auth()).json()["automations"]
        assert any(item["alias"] == "Abendlicht neu" for item in listing)

        client.post(
            "/api/entities/demo.motion_hall/command",
            json={"command": "turn_on"},
            headers=auth(),
        )
        entity = client.get(
            "/api/entities/demo.light_bedroom", headers=auth()
        ).json()
        assert entity["state"]["state"] == "on"

        assert (
            client.delete(f"/api/automations/{automation_id}", headers=auth()).status_code
            == 200
        )


def test_config_automations_cannot_be_edited(tmp_path):
    config = make_config(tmp_path / "d.json")
    config.automations = [{"id": "aus_config", "alias": "Fest", "trigger": [], "action": []}]
    with TestClient(create_app(Hub(config))) as client:
        assert (
            client.delete("/api/automations/aus_config", headers=auth()).status_code == 404
        )
        listing = client.get("/api/automations", headers=auth()).json()["automations"]
        assert listing[0]["editable"] is False


def test_backup_writes_dated_copy_and_prunes(tmp_path):
    path = tmp_path / "daten.json"
    store = DataStore(path)
    store.set("users", [{"name": "A", "token": "x"}])

    result = store.backup(keep=2)
    assert result is not None
    backups = store.backups()
    assert len(backups) == 1
    # Inhalt der Sicherung entspricht den Daten - seit Punkt 593 liegt die
    # Datendatei in einem Archiv, neben dem, was sonst neben ihr liegt.
    import tarfile

    with tarfile.open(tmp_path / "backups" / backups[0]["name"], mode="r:gz") as archiv:
        datei = archiv.extractfile("homepilot-data.json")
        assert datei is not None
        saved = json.loads(datei.read().decode("utf-8"))
    assert saved["users"][0]["name"] == "A"

    # Mehr als «keep» Sicherungen werden auf die jüngsten gestutzt.
    for _ in range(4):
        store.backup(keep=2)
    assert len(store.backups()) <= 2


def test_backup_endpoint_lists_and_creates(tmp_path):
    with TestClient(create_app(Hub(make_config(tmp_path / "daten.json")))) as client:
        # Der Start legt bereits eine automatische Sicherung an.
        listed = client.get("/api/system/backups", headers=auth())
        assert listed.status_code == 200

        made = client.post("/api/system/backup", headers=auth())
        assert made.status_code == 200
        assert made.json()["ok"] is True
        assert len(made.json()["backups"]) >= 1


def test_due_task_reminder_pushes_once_per_day(tmp_path):
    import asyncio

    hub = Hub(make_config(tmp_path / "daten.json"))
    hub.data.load()
    hub.data.set("family_tasks", [{"id": "1", "text": "Zimmer", "due": "2000-01-01"}])

    sent: list[dict] = []

    async def fake_send(tokens, title, body, data=None, **_):
        sent.append({"title": title, "body": body})
        return len(tokens)

    hub.push.send = fake_send  # type: ignore[assignment]

    asyncio.run(hub._remind_due_tasks())
    assert len(sent) == 1
    assert "1 offen" in sent[0]["body"]

    # Zweiter Aufruf am selben Tag erinnert nicht erneut.
    asyncio.run(hub._remind_due_tasks())
    assert len(sent) == 1


def test_favorite_survives_a_restart_and_reaches_every_device(tmp_path):
    """Der Stern gehört dem Haus, nicht dem Telefon.

    Er lag einmal im Speicher der App - also nur auf dem Gerät, auf dem
    jemand ihn gesetzt hatte, und nach einer Neuinstallation war er weg.
    Jetzt steht er beim Gerät auf dem Hub; jede App, die die Liste holt,
    sieht ihn. Das ist die ganze Zusage, und dieser Test hält sie fest.
    """
    data_file = tmp_path / "daten.json"

    with TestClient(create_app(Hub(make_config(data_file)))) as client:
        response = client.put(
            "/api/entities/demo.light_livingroom/meta",
            json={"favorite": True},
            headers=auth(),
        )
        assert response.status_code == 200

    # Neuer Hub, dieselbe Datei - und eine App, die nichts von vorher weiss.
    with TestClient(create_app(Hub(make_config(data_file)))) as client:
        entities = {e["id"]: e for e in client.get("/api/entities", headers=auth()).json()}
        assert entities["demo.light_livingroom"]["favorite"] is True
        # Und nur dieses eine - ein Stern färbt nicht auf die Nachbarn ab.
        assert [e["id"] for e in entities.values() if e["favorite"]] == [
            "demo.light_livingroom"
        ]

    # Wieder gelöst, bleibt gelöst.
    with TestClient(create_app(Hub(make_config(data_file)))) as client:
        client.put(
            "/api/entities/demo.light_livingroom/meta",
            json={"favorite": False},
            headers=auth(),
        )
    with TestClient(create_app(Hub(make_config(data_file)))) as client:
        entities = {e["id"]: e for e in client.get("/api/entities", headers=auth()).json()}
        assert entities["demo.light_livingroom"]["favorite"] is False


def test_house_prefs_are_shared_and_survive_a_restart(tmp_path):
    """Was jemand anpasst, gilt für alle - und bleibt.

    Der Unterschied zu /api/prefs ist der ganze Zweck: Dort liegt je
    Benutzer, was nur ihn angeht; hier liegt einmal, wie das Haus
    aussieht. Ein zweites Telefon soll die Wohnung so vorfinden, wie sie
    eingerichtet ist - nicht leer.
    """
    data_file = tmp_path / "daten.json"

    with TestClient(create_app(Hub(make_config(data_file)))) as client:
        angelegt = client.post(
            "/api/users", json={"name": "Livia", "role": "bewohner"}, headers=auth()
        )
        livia_token = angelegt.json()["user"]["token"]
        response = client.put(
            "/api/houseprefs",
            json={"prefs": {"hidden": ["demo.temp_livingroom"], "locked": []}},
            headers=auth(),
        )
        assert response.status_code == 200

    with TestClient(create_app(Hub(make_config(data_file)))) as client:
        # Dieselbe Antwort für jede angemeldete Person.
        for token in ("t-owner", livia_token):
            prefs = client.get("/api/houseprefs", headers=auth(token)).json()["prefs"]
            assert prefs["hidden"] == ["demo.temp_livingroom"]

        # Und wer schalten darf, darf auch anpassen - sonst müsste für
        # jede ausgeblendete Kachel die Besitzerin herhalten.
        response = client.put(
            "/api/houseprefs",
            json={"prefs": {"hidden": [], "locked": ["demo.light_livingroom"]}},
            headers=auth(livia_token),
        )
        assert response.status_code == 200
        prefs = client.get("/api/houseprefs", headers=auth()).json()["prefs"]
        assert prefs["locked"] == ["demo.light_livingroom"]


def test_house_prefs_stay_out_of_the_personal_ones(tmp_path):
    """Zwei Ablagen, die sich nicht ins Gehege kommen."""
    data_file = tmp_path / "daten.json"
    with TestClient(create_app(Hub(make_config(data_file)))) as client:
        client.put("/api/houseprefs", json={"prefs": {"hidden": ["a"]}}, headers=auth())
        client.put("/api/prefs", json={"prefs": {"seenChanges": "abc"}}, headers=auth())

        assert client.get("/api/houseprefs", headers=auth()).json()["prefs"] == {
            "hidden": ["a"]
        }
        assert client.get("/api/prefs", headers=auth()).json()["prefs"] == {
            "seenChanges": "abc"
        }


def test_house_prefs_have_an_upper_bound(tmp_path):
    """Eine Ablage für Listen von Kennungen, nicht für Beliebiges."""
    with TestClient(create_app(Hub(make_config(tmp_path / "d.json")))) as client:
        riesig = {"order": {"devices": ["x" * 1000 for _ in range(200)]}}
        response = client.put("/api/houseprefs", json={"prefs": riesig}, headers=auth())
        assert response.status_code == 413


def test_the_hub_token_is_no_person(tmp_path):
    """Das api.token ist ein Zugang, kein Mensch.

    Es stand in der Benutzerverwaltung zwischen den anderen - liess sich
    aber weder anlegen noch ändern noch löschen, weil es aus der
    Konfiguration kommt. Eine Zeile, die nur Fragen aufwarf. Der Zugang
    selbst bleibt: Skripte und das Wandpanel kommen damit weiterhin
    herein, und im Protokoll steht der Name auch weiterhin.
    """
    from homepilot.core.config import ApiConfig, HubConfig

    config = HubConfig(
        api=ApiConfig(token="t-hub"),
        integrations=[{"integration": "demo"}],
        users=[OWNER],
        data_file=str(tmp_path / "daten.json"),
    )
    with TestClient(create_app(Hub(config))) as client:
        namen = [entry["name"] for entry in client.get("/api/users", headers=auth()).json()]
        assert namen == ["Stefan"]

        # Aber hereinkommen tut er weiterhin, und zwar als Besitzer.
        me = client.get("/api/me", headers={"Authorization": "Bearer t-hub"})
        assert me.status_code == 200
        assert me.json()["role"] == "besitzer"


def test_export_leaves_the_secrets_at_home():
    """Ein Export landet in einer Mail – Token dürfen nicht mitfahren."""
    store = DataStore(None)
    store.set("users", [{"name": "Stefan", "role": "besitzer", "token": "geheim"}])
    store.set("automations", [{"id": "a1", "alias": "Flurlicht"}])
    store.set("sessions", [{"hash": "abc"}])
    store.set("audit", [{"who": "Stefan", "what": "turn_on"}])
    store.set("push_devices", [{"token": "ExponentPushToken[x]"}])

    daten = store.export()

    assert daten["automations"][0]["alias"] == "Flurlicht"
    # Wer im Haushalt lebt, gehört zum eigenen Bestand – sein Schlüssel nicht.
    assert daten["users"][0]["name"] == "Stefan"
    assert daten["users"][0]["role"] == "besitzer"
    assert "token" not in daten["users"][0]
    for heikel in ("sessions", "audit", "push_devices", "alarm_pin"):
        assert heikel not in daten


def test_strip_users_keeps_everything_harmless():
    from homepilot.core.persistence import strip_users

    users = strip_users([{"name": "Livia", "role": "bewohner", "rooms": ["Küche"], "token": "x"}])
    assert users[0]["rooms"] == ["Küche"]
    assert "token" not in users[0]


def test_export_over_the_api_is_a_download_without_secrets(tmp_path):
    hub = Hub(make_config(tmp_path / "d.json"))
    with TestClient(create_app(hub)) as client:
        hub.data.set("sessions", [{"hash": "abc"}])
        hub.data.set("automations", [{"id": "a1", "alias": "Flurlicht"}])
        response = client.get("/api/system/export", headers=auth())
        assert response.status_code == 200
        assert "attachment" in response.headers["content-disposition"]
        daten = response.json()
        assert daten["automations"][0]["alias"] == "Flurlicht"
        assert "sessions" not in daten


def test_export_laesst_fremde_private_gutscheine_zuhause(tmp_path):
    """Punkt 460: «privat» gilt auch vor dem, der exportieren darf."""
    hub = Hub(make_config(tmp_path / "d.json"))
    with TestClient(create_app(hub)) as client:
        hub.data.set(
            "family_vouchers",
            [
                {"id": "1", "shop": "Brack", "shared": "privat", "author": "Livia",
                 "number": "GEHEIM"},
                {"id": "2", "shop": "Coop", "shared": "privat", "author": "Stefan"},
                {"id": "3", "shop": "Migros", "shared": "familie", "author": "Livia"},
            ],
        )
        daten = client.get("/api/system/export", headers=auth()).json()
        assert [row["id"] for row in daten["family_vouchers"]] == ["2", "3"]
        # Die Sicherung dagegen behält alles - sie bleibt im Haus.
        assert len(hub.data.get("family_vouchers")) == 3


def test_ein_einzelnes_surrogat_im_bestand_legt_das_schreiben_nicht_lahm(tmp_path, caplog):
    """Gültiges JSON darf ``"a\\ud83d"`` tragen, Python liest es - als UTF-8 schreiben lässt es sich nicht.
    Früher scheiterte ``_write`` dort mit einem ``UnicodeEncodeError`` (kein ``OSError``), liess eine halbe
    temporäre Datei liegen, und jeder weitere Schreibvorgang und der Takt des Hubs scheiterten mit."""
    path = tmp_path / "daten.json"
    store = DataStore(path)
    store.set("gift", [{"text": "a\ud83d"}])
    store.flush()
    # Die Datei steht und ist gültiges JSON; das Zeichen ist ersetzt, nicht verewigt.
    assert json.loads(path.read_text(encoding="utf-8"))["gift"][0]["text"] == "a\ufffd"
    assert list(tmp_path.glob("*.tmp")) == []
    # Alles Weitere schreibt wie gewohnt.
    store.set("nachher", [{"x": "Grüsse"}])
    store.flush()
    gelesen = json.loads(path.read_text(encoding="utf-8"))
    assert gelesen["nachher"] == [{"x": "Grüsse"}] and "gift" in gelesen
    # Und eine Sicherung bricht daran nicht ab.
    assert store.backup() is not None
    assert DataStore(path).load()["gift"][0]["text"] == "a\ufffd"


def test_das_giftzeichen_steht_nach_dem_schreiben_weder_auf_der_platte_noch_im_speicher(tmp_path):
    """Die Ersatzschreibweise ``\\ud83d`` verewigte den Giftwert: Nach einem Neustart las der Hub ihn
    wieder ein, und dieselbe Antwort (zum Beispiel die Liste der Geräte) war wieder eine 500. Jetzt ist
    das Zeichen ersetzt - in der Datei und im Bestand, den die Leser in der Hand halten."""
    path = tmp_path / "daten.json"
    store = DataStore(path)
    zeilen = [{"name": "a\ud83d", "tief": {"liste": ["\udc00x"]}, "k\ud800": 1}]
    store.set("gift", zeilen)
    store.flush()
    roh = path.read_text(encoding="utf-8")
    assert "\\ud83d" not in roh.lower() and "\\udc00" not in roh.lower() and "\\ud800" not in roh.lower()
    # Dieselbe Liste, die der Leser in der Hand hält: heil und ohne Surrogat.
    json.dumps(zeilen, ensure_ascii=False).encode("utf-8")
    assert zeilen[0]["tief"]["liste"] == ["\ufffdx"]
    assert "k\ufffd" in zeilen[0]


def test_ein_wert_der_sich_nicht_als_json_schreiben_laesst_wirft_nicht_und_laesst_nichts_liegen(tmp_path):
    path = tmp_path / "daten.json"
    store = DataStore(path)
    store.set("gut", [{"x": 1}])
    store.flush()
    store.set("kaputt", [{"x": object()}])  # darf nicht werfen
    store.flush()
    assert list(tmp_path.glob("*.tmp")) == []
    assert json.loads(path.read_text(encoding="utf-8"))["gut"] == [{"x": 1}]


def test_ein_wert_der_sich_nicht_in_text_wandeln_laesst_legt_das_schreiben_nicht_lahm(tmp_path, caplog):
    """Ein Kreis in den Daten wirft beim Umwandeln einen ``ValueError`` («Circular reference»), keinen
    ``TypeError``: ``_write`` muss beide fangen, sonst scheitert jeder weitere Schreibvorgang und der
    Takt des Hubs, der ihn ruft, mit."""
    path = tmp_path / "daten.json"
    store = DataStore(path)
    kreis: list = []
    kreis.append(kreis)
    store.set("kreis", kreis)
    store.flush()  # darf nicht werfen
    assert "Konnte" in caplog.text
    store.set("kreis", [])
    store.set("nachher", [{"x": 1}])
    store.flush()
    assert json.loads(path.read_text(encoding="utf-8"))["nachher"] == [{"x": 1}]


def test_die_sicherung_traegt_das_giftzeichen_nicht_weiter(tmp_path):
    """Das Archiv wird aus dem Speicher geschrieben, nicht von der Platte: Ohne dieselbe Sicherung
    gegen Surrogate wie die Datendatei bräche die Sicherung am ``UnicodeEncodeError`` ab - oder
    trüge das Zeichen ins Archiv, und ein Zurückspielen brächte die 500 zurück."""
    import tarfile

    from homepilot.core.persistence import ARCHIV_DATENDATEI

    path = tmp_path / "daten.json"
    store = DataStore(path)
    store.set("gift", [{"text": "a\ud83d"}])
    eintrag = store.backup()
    assert eintrag is not None
    archive = sorted((tmp_path / "backups").glob("homepilot-data-*.tar.gz")) or sorted(
        tmp_path.rglob("homepilot-data-*.tar.gz")
    )
    assert archive, "Die Sicherung liegt als Archiv vor"
    with tarfile.open(archive[0], mode="r:gz") as tar:
        inhalt = tar.extractfile(ARCHIV_DATENDATEI).read().decode("utf-8")  # type: ignore[union-attr]
    assert json.loads(inhalt)["gift"][0]["text"] == "a\ufffd"
