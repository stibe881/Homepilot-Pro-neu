"""Beamer-Ambiente: wer was darf - und dass die Anzeige nur zusehen kann."""

from fastapi.testclient import TestClient

from homepilot.api import create_app
from homepilot.core.config import ApiConfig, HubConfig
from homepilot.core.hub import Hub

USERS = [
    {"name": "Stefan", "role": "besitzer", "token": "t-owner"},
    {"name": "Partnerin", "role": "bewohner", "token": "t-resident"},
    {"name": "Gast", "role": "gast", "token": "t-guest"},
]


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def make(tmp_path=None, web=False):
    kwargs = {}
    if tmp_path is not None:
        kwargs["data_file"] = str(tmp_path / "data.json")
        if web:
            (tmp_path / "web").mkdir()
            (tmp_path / "web" / "index.html").write_text("<html>app</html>")
            kwargs["web_root"] = str(tmp_path / "web")
    hub = Hub(HubConfig(api=ApiConfig(), integrations=[{"integration": "demo"}], users=USERS, **kwargs))
    return hub, TestClient(create_app(hub))


def test_a_guest_cannot_see_or_start_anything():
    _, client = make()
    with client:
        assert client.get("/api/beamer", headers=auth("t-guest")).status_code == 403
        assert client.post("/api/beamer/start", json={"szene": "kamin"}, headers=auth("t-guest")).status_code == 403
        assert client.post("/api/beamer/reset", headers=auth("t-guest")).status_code == 403


def test_a_resident_starts_changes_and_resets_a_scene():
    _, client = make()
    with client:
        start = client.post(
            "/api/beamer/start",
            json={"szene": "kamin", "typ": "fenster", "parameter": {"flammen": 0.7}},
            headers=auth("t-resident"),
        )
        assert start.status_code == 200
        assert start.json()["zustand"]["szene"] == "kamin"
        version = client.patch(
            "/api/beamer", json={"parameter": {"flammen": 0.2}}, headers=auth("t-resident")
        ).json()["version"]
        sicht = client.get("/api/beamer", headers=auth("t-resident")).json()
        assert sicht["zustand"]["parameter"]["flammen"] == 0.2
        assert sicht["zustand"]["version"] == version
        ende = client.post("/api/beamer/reset", headers=auth("t-resident")).json()
        assert ende["zustand"]["aktiv"] is False


def test_only_who_may_edit_the_configuration_changes_the_connection():
    _, client = make()
    with client:
        nein = client.put("/api/beamer/einstellungen", json={"host": "192.168.1.80"}, headers=auth("t-resident"))
        assert nein.status_code == 403
        ja = client.put("/api/beamer/einstellungen", json={"host": "192.168.1.80"}, headers=auth("t-owner"))
        assert ja.json()["eingerichtet"] is True
        # Der Lichtabgleich ist Alltag - den stellt auch die Mitbewohnerin um.
        licht = client.put("/api/beamer/einstellungen", json={"licht_sync": True}, headers=auth("t-resident"))
        assert licht.json()["einstellungen"]["licht_sync"] is True


def test_only_who_may_edit_the_configuration_reads_or_sets_cec_on_the_projector():
    _, client = make()
    with client:
        assert client.get("/api/beamer/cec", headers=auth("t-resident")).status_code == 403
        assert client.post("/api/beamer/cec", headers=auth("t-resident")).status_code == 403
        # Ohne eingerichteten Beamer: ein Satz, kein Absturz.
        ohne = client.get("/api/beamer/cec", headers=auth("t-owner"))
        assert ohne.status_code >= 400 and isinstance(ohne.json()["detail"], str)


def test_only_who_may_edit_the_configuration_presses_the_bluetooth_waker():
    _, client = make()
    with client:
        assert client.post("/api/beamer/wecker", headers=auth("t-resident")).status_code == 403
        # Kein Wecker eingetragen: ein Satz, kein Absturz.
        ohne = client.post("/api/beamer/wecker", headers=auth("t-owner"))
        assert ohne.status_code >= 400 and "kein Bluetooth-Wecker" in ohne.json()["detail"]
        # Die Geräteliste gehört zur Einrichtung, nicht zum Alltag.
        nein = client.put("/api/beamer/einstellungen", json={"weck_geraete": ["demo.tv"]}, headers=auth("t-resident"))
        assert nein.status_code == 403
        ja = client.put("/api/beamer/einstellungen", json={"weck_geraete": ["demo.tv"]}, headers=auth("t-owner"))
        assert ja.json()["einstellungen"]["weck_geraete"] == ["demo.tv"]


def test_the_adb_commands_are_shown_only_to_who_may_change_them():
    _, client = make()
    with client:
        client.put(
            "/api/beamer/einstellungen",
            json={"host": "192.168.1.80", "film": ["settings put system x 1"]},
            headers=auth("t-owner"),
        )
        assert "film" in client.get("/api/beamer", headers=auth("t-owner")).json()["einstellungen"]
        assert "film" not in client.get("/api/beamer", headers=auth("t-resident")).json()["einstellungen"]


def test_refusals_come_back_as_a_sentence():
    _, client = make()
    with client:
        antwort = client.post("/api/beamer/start", json={"szene": "Nicht Gültig!"}, headers=auth("t-owner"))
        assert antwort.status_code == 400
        assert "Szene" in antwort.json()["detail"]
        schlaf = client.post("/api/beamer/schlaf", json={"minuten": 30}, headers=auth("t-owner"))
        assert schlaf.status_code == 400
        ecken = client.put("/api/beamer/ecken/quer", json={"ecken": [[0, 0]]}, headers=auth("t-owner"))
        assert ecken.status_code == 400


def test_the_display_key_reads_the_state_and_nothing_else():
    hub, client = make()
    with client:
        schluessel = hub.beamer.schluessel()
        client.post("/api/beamer/start", json={"szene": "aquarium"}, headers=auth("t-owner"))
        stand = client.get(f"/api/beamer/anzeige?key={schluessel}")
        assert stand.status_code == 200
        assert stand.json()["szene"] == "aquarium"
        assert len(stand.json()["ecken"]) == 4
        assert client.get("/api/beamer/anzeige?key=geraten").status_code == 403
        assert client.get("/api/beamer/anzeige").status_code == 403
        # Mit dem Schlüssel der Anzeige kommt man nicht ins Haus.
        assert client.get("/api/entities", headers=auth(schluessel)).status_code == 401
        assert client.get(f"/api/beamer?key={schluessel}").status_code == 401
        assert client.post(f"/api/beamer/reset?key={schluessel}").status_code == 401


def test_the_display_socket_gets_every_change_pushed():
    hub, client = make()
    with client:
        schluessel = hub.beamer.schluessel()
        with client.websocket_connect(f"/api/beamer/anzeige/ws?key={schluessel}") as ws:
            assert ws.receive_json()["aktiv"] is False
            client.post("/api/beamer/start", json={"szene": "kamin"}, headers=auth("t-owner"))
            stand = ws.receive_json()
            while not stand["aktiv"]:
                stand = ws.receive_json()
            assert stand["szene"] == "kamin"
            client.patch("/api/beamer", json={"helligkeit": 0.4}, headers=auth("t-owner"))
            while stand["helligkeit"] != 0.4:
                stand = ws.receive_json()
            assert hub.beamer.anzeigen == 1


def test_the_display_socket_refuses_a_wrong_key():
    import pytest
    from starlette.websockets import WebSocketDisconnect

    _, client = make()
    with client:
        with pytest.raises(WebSocketDisconnect) as fehler:
            with client.websocket_connect("/api/beamer/anzeige/ws?key=falsch") as ws:
                ws.receive_json()
        assert fehler.value.code == 4403


def test_media_can_be_uploaded_and_fetched_with_the_display_key(tmp_path):
    hub, client = make(tmp_path)
    with client:
        hoch = client.post(
            "/api/beamer/medien?name=strand.png",
            content=b"\x89PNGdaten",
            headers={**auth("t-resident"), "Content-Type": "image/png"},
        )
        assert hoch.status_code == 200
        datei = hoch.json()["datei"]
        schluessel = hub.beamer.schluessel()
        assert client.get(f"/api/beamer/medien/{datei}?key={schluessel}").content == b"\x89PNGdaten"
        assert client.get(f"/api/beamer/medien/{datei}").status_code == 401
        falsch = client.post(
            "/api/beamer/medien?name=x.zip", content=b"zip",
            headers={**auth("t-resident"), "Content-Type": "application/zip"},
        )
        assert falsch.status_code == 400
        assert client.delete(f"/api/beamer/medien/{datei}", headers=auth("t-resident")).json() == {"ok": True}


def test_the_display_route_serves_the_web_app_or_says_why_not(tmp_path):
    _, mit = make(tmp_path, web=True)
    with mit:
        seite = mit.get("/beamer-display")
        assert seite.status_code == 200
        assert "app" in seite.text
    _, ohne = make()
    with ohne:
        antwort = ohne.get("/beamer-display")
        assert antwort.status_code == 404
        assert "web_root" in antwort.json()["detail"]


def test_finding_a_picture_key_needs_the_first_step_first():
    _, client = make()
    with client:
        client.put("/api/beamer/einstellungen", json={"host": "192.168.1.80"}, headers=auth("t-owner"))
        antwort = client.post("/api/beamer/diagnose/vergleich", headers=auth("t-owner"))
        assert antwort.status_code == 400
        assert "Stand merken" in antwort.json()["detail"]
        assert client.post("/api/beamer/diagnose/merken", headers=auth("t-resident")).status_code == 403


def test_opening_the_tab_teaches_the_hub_its_own_address():
    """Sonst hätte der Hub keine Adresse, die er auf dem Beamer öffnen kann,
    bis jemand zufällig eine Durchsage macht."""
    _, client = make()
    with client:
        # «testserver» ist seit Punkt 783 kein Heimnetz-Name mehr: Der Besitzer
        # öffnet den Reiter unter einer Heimnetz-Adresse.
        sicht = client.get(
            "/api/beamer", headers={**auth("t-owner"), "Host": "192.168.1.20:8000"}
        ).json()
        assert sicht["adresse"].startswith("http://192.168.1.20:8000/beamer-display#key=")
        # Eine in den Einstellungen gesetzte Adresse sticht.
        client.put("/api/beamer/einstellungen", json={"adresse": "http://192.168.1.10:8123/"}, headers=auth("t-owner"))
        sicht = client.get("/api/beamer", headers=auth("t-owner")).json()
        assert sicht["adresse"].startswith("http://192.168.1.10:8123/beamer-display#key=")


def test_a_resident_loads_footage_and_gives_it_to_a_scene_a_guest_cannot(tmp_path):
    hub, client = make(tmp_path)

    async def holen(adresse, ordner, fortschritt):
        (ordner / "kamin-ab12cd.mp4").write_bytes(b"video")
        return "kamin-ab12cd.mp4"

    hub.beamer._holen = holen
    with client:
        gast = client.post("/api/beamer/medien/laden", json={"adresse": "https://x.org/k.mp4"}, headers=auth("t-guest"))
        assert gast.status_code == 403
        seite = client.post(
            "/api/beamer/medien/laden", json={"adresse": "https://vimeo.com/123456"}, headers=auth("t-resident")
        )
        assert seite.status_code == 400 and "keine Videodatei" in seite.json()["detail"]
        laden = client.post("/api/beamer/medien/laden", json={"adresse": "https://x.org/k.mp4"}, headers=auth("t-resident"))
        assert laden.status_code == 200
        sicht = client.get("/api/beamer", headers=auth("t-resident")).json()
        assert sicht["laden"]["datei"] == "kamin-ab12cd.mp4"
        gesetzt = client.put(
            "/api/beamer/aufnahmen/kamin",
            json={"wert": "medien:kamin-ab12cd.mp4", "ton": True},
            headers=auth("t-resident"),
        )
        assert gesetzt.json()["einstellungen"]["aufnahmen"] == {"kamin": {"wert": "medien:kamin-ab12cd.mp4", "ton": True}}
        assert client.put(
            "/api/beamer/aufnahmen/kamin", json={"wert": "medien:fehlt.mp4"}, headers=auth("t-resident")
        ).status_code == 400
        assert client.put("/api/beamer/aufnahmen/kamin", json={}, headers=auth("t-guest")).status_code == 403
        weg = client.delete("/api/beamer/aufnahmen/kamin", headers=auth("t-resident"))
        assert weg.json()["einstellungen"]["aufnahmen"] == {}
        # «laden» ist kein Dateiname: Abbrechen löscht nichts.
        assert client.delete("/api/beamer/medien/laden", headers=auth("t-resident")).status_code == 200
        assert [m["datei"] for m in client.get("/api/beamer", headers=auth("t-resident")).json()["medien"]] == [
            "kamin-ab12cd.mp4"
        ]


def test_the_display_tells_the_hub_that_its_video_does_not_play():
    hub, client = make()
    with client:
        schluessel = hub.beamer.schluessel()
        with client.websocket_connect(f"/api/beamer/anzeige/ws?key={schluessel}") as ws:
            ws.receive_json()
            ws.send_text("ping")
            ws.send_text('{"film": "Format nicht unterstützt"}')
            ws.send_text("{kaputt")
            ws.receive_json()
            assert client.get("/api/beamer", headers=auth("t-resident")).json()["anzeige_fehler"] == (
                "Format nicht unterstützt"
            )


def test_a_youtube_address_goes_to_the_downloader_with_the_minutes_asked_for(tmp_path):
    hub, client = make(tmp_path)
    rufe = []

    def youtube_holen(adresse, ordner, minuten, fortschritt, abbruch):
        rufe.append((adresse, minuten))
        (ordner / "fenster-ab12cd.mp4").write_bytes(b"video")
        return "fenster-ab12cd.mp4"

    hub.beamer._youtube_holen = youtube_holen
    with client:
        laden = client.post(
            "/api/beamer/medien/laden",
            json={"adresse": "https://youtu.be/_7bhJYTi5e0", "minuten": 20},
            headers=auth("t-resident"),
        )
        assert laden.status_code == 200
        assert laden.json()["laden"]["phase"] == "Holt die ersten 20 Minuten von YouTube …"
        for _ in range(50):
            if not client.get("/api/beamer", headers=auth("t-resident")).json()["laden"]["laeuft"]:
                break
        sicht = client.get("/api/beamer", headers=auth("t-resident")).json()
        assert sicht["laden"]["datei"] == "fenster-ab12cd.mp4"
        assert rufe == [("https://youtu.be/_7bhJYTi5e0", 20)]
