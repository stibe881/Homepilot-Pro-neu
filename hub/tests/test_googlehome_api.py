"""Google Home über die drei Türen: verknüpfen, fragen, schalten, trennen."""

from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from homepilot.api import create_app
from homepilot.core.config import ApiConfig, HubConfig
from homepilot.core.entity import Entity, EntityKind
from homepilot.core.hub import Hub

USERS = [
    {"name": "Stefan", "role": "besitzer", "token": "t-owner"},
    {"name": "Maja", "role": "kind", "token": "t-maja"},
]
LICHT = "demo.light_livingroom"
RUECK = "https://oauth-redirect.googleusercontent.com/r/mein-projekt"
CLIENT = {"client_id": "google-client", "client_secret": "sehr-geheim"}


def auth(token: str = "t-owner") -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def haus(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_HOME_CLIENT_ID", CLIENT["client_id"])
    monkeypatch.setenv("GOOGLE_HOME_CLIENT_SECRET", CLIENT["client_secret"])
    monkeypatch.setenv("GOOGLE_HOME_PROJECT_ID", "mein-projekt")
    hub = Hub(
        HubConfig(
            api=ApiConfig(), integrations=[{"integration": "demo"}], users=USERS,
            data_file=str(tmp_path / "homepilot-data.json"),
        )
    )
    with TestClient(create_app(hub), follow_redirects=False) as client:
        hub.registry._entities["nuki.tuer"] = Entity(
            id="nuki.tuer", kind=EntityKind.LOCK, name="Haustür", integration="nuki",
            state={"state": "locked"}, commands=["unlock"],
        )
        yield hub, client


def verknuepfen(client: TestClient) -> dict:
    """Der ganze Weg, wie Google ihn geht: Code aus der App, Zustimmung, Tausch."""
    code = client.post("/api/googlehome/code", headers=auth()).json()["code"]
    antwort = client.post("/oauth/authorize", data={
        "client_id": CLIENT["client_id"], "redirect_uri": RUECK, "state": "abc", "kopplungscode": code,
    })
    assert antwort.status_code == 302, antwort.text
    ziel = urlparse(antwort.headers["location"])
    assert antwort.headers["location"].startswith(RUECK + "?")
    felder = parse_qs(ziel.query)
    assert felder["state"] == ["abc"]
    tokens = client.post("/oauth/token", data={
        **CLIENT, "grant_type": "authorization_code", "code": felder["code"][0], "redirect_uri": RUECK,
    })
    assert tokens.status_code == 200, tokens.text
    return tokens.json()


def smarthome(client: TestClient, zugriff: str, absicht: str, nutzlast: dict | None = None):
    eingabe = {"intent": f"action.devices.{absicht}"}
    if nutzlast is not None:
        eingabe["payload"] = nutzlast
    return client.post(
        "/smarthome", json={"requestId": "r-9", "inputs": [eingabe]}, headers=auth(zugriff)
    )


def test_without_the_secrets_the_doors_do_not_exist(haus, monkeypatch):
    _, client = haus
    monkeypatch.delenv("GOOGLE_HOME_CLIENT_SECRET")
    assert client.get("/oauth/authorize").status_code == 404
    assert client.post("/oauth/token", data={}).status_code == 404
    assert client.post("/smarthome", json={}).status_code == 404
    assert client.post("/api/googlehome/code", headers=auth()).status_code == 400


def test_the_consent_page_only_opens_for_googles_own_redirect(haus):
    _, client = haus
    gut = client.get("/oauth/authorize", params={
        "client_id": CLIENT["client_id"], "redirect_uri": RUECK, "state": "x\"><script>", "response_type": "code",
    })
    assert gut.status_code == 200 and "Kopplungscode" in gut.text
    # Was Google mitschickt, landet maskiert in der Seite.
    assert "<script>" not in gut.text
    fremd = client.get("/oauth/authorize", params={
        "client_id": CLIENT["client_id"], "redirect_uri": "https://boese.example/r/mein-projekt",
    })
    assert fremd.status_code == 400
    assert client.get("/oauth/authorize", params={"client_id": "anderer", "redirect_uri": RUECK}).status_code == 400


def test_a_wrong_pairing_code_shows_the_page_again_and_issues_nothing(haus):
    _, client = haus
    client.post("/api/googlehome/code", headers=auth())
    antwort = client.post("/oauth/authorize", data={
        "client_id": CLIENT["client_id"], "redirect_uri": RUECK, "state": "s", "kopplungscode": "00000000",
    })
    assert antwort.status_code == 400 and "stimmt nicht" in antwort.text


def test_a_pairing_code_works_exactly_once(haus):
    _, client = haus
    code = client.post("/api/googlehome/code", headers=auth()).json()["code"]
    felder = {"client_id": CLIENT["client_id"], "redirect_uri": RUECK, "state": "s", "kopplungscode": code}
    assert client.post("/oauth/authorize", data=felder).status_code == 302
    assert client.post("/oauth/authorize", data=felder).status_code == 400


def test_only_who_may_edit_the_configuration_gets_a_pairing_code(haus):
    _, client = haus
    assert client.post("/api/googlehome/code", headers=auth("t-maja")).status_code == 403


def test_the_token_door_wants_the_right_secret_and_a_fresh_code(haus):
    _, client = haus
    falsch = client.post("/oauth/token", data={
        "client_id": CLIENT["client_id"], "client_secret": "geraten", "grant_type": "authorization_code", "code": "x",
    })
    assert falsch.status_code == 401 and falsch.json() == {"error": "invalid_client"}
    alt = client.post("/oauth/token", data={**CLIENT, "grant_type": "authorization_code", "code": "gibt-es-nicht"})
    assert alt.status_code == 400 and alt.json() == {"error": "invalid_grant"}
    art = client.post("/oauth/token", data={**CLIENT, "grant_type": "password"})
    assert art.json() == {"error": "unsupported_grant_type"}


def test_linking_then_sync_lists_the_house_without_the_lock(haus):
    hub, client = haus
    tokens = verknuepfen(client)
    assert tokens["token_type"] == "Bearer" and tokens["refresh_token"] and tokens["expires_in"] == 3600
    antwort = smarthome(client, tokens["access_token"], "SYNC")
    assert antwort.status_code == 200, antwort.text
    nutzlast = antwort.json()["payload"]
    assert nutzlast["agentUserId"] == "homepilot-Stefan"
    kennungen = [g["id"] for g in nutzlast["devices"]]
    assert LICHT in kennungen and "nuki.tuer" not in kennungen
    # In der Datei liegt kein Token im Klartext.
    datei = (hub.googlehome._datei()).read_text()
    assert tokens["access_token"] not in datei and tokens["refresh_token"] not in datei
    assert client.get("/api/googlehome", headers=auth()).json()["verknuepfungen"][0]["benutzer"] == "Stefan"


def test_execute_switches_the_real_device_as_the_linked_user(haus):
    hub, client = haus
    zugriff = verknuepfen(client)["access_token"]
    antwort = smarthome(client, zugriff, "EXECUTE", {"commands": [{
        "devices": [{"id": LICHT}],
        "execution": [{"command": "action.devices.commands.OnOff", "params": {"on": True}}],
    }]})
    befehl = antwort.json()["payload"]["commands"][0]
    assert befehl["status"] == "SUCCESS" and befehl["states"]["on"] is True
    assert hub.registry.get(LICHT).state["state"] == "on"
    stand = smarthome(client, zugriff, "QUERY", {"devices": [{"id": LICHT}]})
    assert stand.json()["payload"]["devices"][LICHT]["on"] is True


def test_google_cannot_reach_the_lock_even_by_naming_it(haus):
    _, client = haus
    zugriff = verknuepfen(client)["access_token"]
    antwort = smarthome(client, zugriff, "EXECUTE", {"commands": [{
        "devices": [{"id": "nuki.tuer"}],
        "execution": [{"command": "action.devices.commands.OnOff", "params": {"on": True}}],
    }]})
    assert antwort.json()["payload"]["commands"][0]["errorCode"] == "deviceNotFound"


def test_a_guessed_or_expired_access_token_is_turned_away(haus):
    hub, client = haus
    assert smarthome(client, "geraten", "SYNC").status_code == 401
    tokens = verknuepfen(client)
    # Eine Stunde später gilt das Zugriffstoken nicht mehr ...
    eintraege = hub.googlehome._laden()
    eintraege[0]["zugriff_bis"] = 1
    hub.googlehome._speichern(eintraege)
    assert smarthome(client, tokens["access_token"], "SYNC").status_code == 401
    # ... und das Auffrischungstoken holt ein neues.
    neu = client.post("/oauth/token", data={
        **CLIENT, "grant_type": "refresh_token", "refresh_token": tokens["refresh_token"],
    })
    assert neu.status_code == 200 and "refresh_token" not in neu.json()
    assert smarthome(client, neu.json()["access_token"], "SYNC").status_code == 200


def test_the_app_token_of_a_resident_is_not_a_google_token(haus):
    _, client = haus
    verknuepfen(client)
    assert smarthome(client, "t-owner", "SYNC").status_code == 401


def test_disconnect_from_google_and_from_the_app_both_end_the_link(haus):
    _, client = haus
    tokens = verknuepfen(client)
    assert smarthome(client, tokens["access_token"], "DISCONNECT").status_code == 200
    assert smarthome(client, tokens["access_token"], "SYNC").status_code == 401
    weg = client.post("/oauth/token", data={
        **CLIENT, "grant_type": "refresh_token", "refresh_token": tokens["refresh_token"],
    })
    assert weg.json() == {"error": "invalid_grant"}
    zugriff = verknuepfen(client)["access_token"]
    assert client.delete("/api/googlehome", headers=auth()).json()["verknuepfungen"] == []
    assert smarthome(client, zugriff, "SYNC").status_code == 401


def test_three_lines_in_the_secrets_file_are_enough(tmp_path, monkeypatch):
    # Die secrets.env landet nicht in der Umgebung - der Dienst liest sie selbst.
    for name in ("GOOGLE_HOME_CLIENT_ID", "GOOGLE_HOME_CLIENT_SECRET", "GOOGLE_HOME_PROJECT_ID"):
        monkeypatch.delenv(name, raising=False)
    (tmp_path / "secrets.env").write_text(
        "GOOGLE_HOME_CLIENT_ID=aus-der-datei\nGOOGLE_HOME_CLIENT_SECRET='geheim'\nGOOGLE_HOME_PROJECT_ID=projekt\n"
    )
    hub = Hub(HubConfig(api=ApiConfig(), integrations=[], source_path=str(tmp_path / "config.yaml")))
    assert hub.googlehome.eingerichtet()
    assert hub.googlehome.client_stimmt("aus-der-datei", "geheim")
    # Was im Container gesetzt ist, gewinnt - wie bei der config.yaml.
    monkeypatch.setenv("GOOGLE_HOME_CLIENT_ID", "aus-dem-container")
    assert hub.googlehome.client_id() == "aus-dem-container"
