"""Ein Körper mit einem Zeichen, das sich nicht schreiben lässt, erreicht keine Route (Punkt 788).

``"a\\ud83d"`` ist gültiges JSON; Python liest es als einzelnes Surrogat, schreiben lässt es sich
nicht. Die Bestandsroute ``PUT /api/entities/{id}/meta`` (der Name eines Geräts) und die
Umbenennung eines Zimmers kannten die Gefahr nicht: Der Name kam in den Bestand, jede Liste der
Geräte war danach eine 500, und die Ersatzschreibweise auf der Platte brachte den Fehler nach dem
Neustart zurück. Die Schicht vor den Routen hält ihn draussen, für jede Route.
"""

from __future__ import annotations

import json

import pytest

from homepilot.api import unschreibbar
from homepilot.api.unschreibbar import SATZ_UNSCHREIBBAR, hat_unschreibbares

from .test_haus3d_api import BESITZER, auth, laufend

GIFT = '{"name": "a\\ud83d"}'


def test_ein_einzelnes_surrogat_im_koerper_wird_erkannt_ein_paar_und_normaler_text_nicht():
    assert hat_unschreibbares(GIFT.encode())
    assert hat_unschreibbares(b'{"k": ["x", {"tief": "\\udc00"}]}')
    assert hat_unschreibbares(b'{"\\ud800": 1}')  # auch im Schlüssel
    # Ein Paar ist ein Zeichen wie jedes andere (ein Tropfen), Umlaute und Escapes sowieso.
    assert not hat_unschreibbares(b'{"name": "Pool \\ud83d\\udca7 K\\u00fcche"}')
    assert not hat_unschreibbares('{"name": "Küche 💧"}'.encode())
    # Das Escape darf gross geschrieben sein (``\\uD83D``): Es ist dasselbe Zeichen.
    assert hat_unschreibbares(b'{"name": "a\\uD83D"}')
    assert hat_unschreibbares(b'{"name": "a\\uDC00"}')
    # Ein maskierter Backslash vor «ud83d» ist kein Escape, sondern Text.
    assert not hat_unschreibbares(b'{"name": "\\\\ud83d"}')
    # Was kein JSON ist, ist nicht Sache dieser Prüfung.
    assert not hat_unschreibbares(b"kein json \\ud83d")


@pytest.fixture
def haus(tmp_path):
    with laufend(tmp_path) as (hub, client):
        yield hub, client


def roh(client, methode: str, pfad: str, koerper: str, typ: str = "application/json"):
    return client.request(
        methode, pfad, content=koerper.encode("utf-8"), headers={**auth(BESITZER), "Content-Type": typ}
    )


def hub_heil(hub, client) -> None:
    """Nach einem Giftkörper: Die Liste der Geräte antwortet, der Hub schreibt noch."""
    assert client.get("/api/entities", headers=auth(BESITZER)).status_code == 200
    hub.data.flush()
    hub.data.set("probe_nachher", [{"x": 1}])
    hub.data.flush()
    daten = hub.data.path.read_text(encoding="utf-8")
    assert "probe_nachher" in daten and "ud83d" not in daten.lower()


def test_ein_geraetename_mit_surrogat_ist_ein_422_und_der_hub_bleibt_heil(haus):
    """Der gemessene Fall: PUT meta mit ``{"name": "a\\ud83d"}`` war eine 500, danach auch jede Liste."""
    hub, client = haus
    vorher = client.get("/api/entities", headers=auth(BESITZER)).json()
    antwort = roh(client, "PUT", "/api/entities/demo.light_livingroom/meta", GIFT)
    assert antwort.status_code == 422 and antwort.json()["detail"] == SATZ_UNSCHREIBBAR
    assert client.get("/api/entities", headers=auth(BESITZER)).json() == vorher
    hub_heil(hub, client)


def test_ein_zimmername_mit_surrogat_ist_ein_422(haus):
    hub, client = haus
    zimmer = hub.known_rooms()[0]
    antwort = roh(client, "POST", f"/api/rooms/{zimmer}/umbenennen", GIFT)
    assert antwort.status_code == 422 and antwort.json()["detail"] == SATZ_UNSCHREIBBAR
    assert zimmer in hub.known_rooms()
    hub_heil(hub, client)


def test_derselbe_name_mit_gueltigem_paar_geht_durch_die_schicht_unverfaelscht(haus):
    """Die Schicht spielt den Körper wieder ab: Die Route bekommt ihn ganz und unverändert."""
    hub, client = haus
    antwort = roh(
        client, "PUT", "/api/entities/demo.light_livingroom/meta", '{"name": "Pool \\ud83d\\udca7 Küche"}'
    )
    assert antwort.status_code == 200, antwort.text
    assert hub.registry.get("demo.light_livingroom").label == "Pool 💧 Küche"


def test_der_inhaltstyp_schuetzt_nicht_die_durchsage_routen_lesen_jeden_koerper_als_json(haus):
    """Eine fremde Seite kann ``text/plain`` senden, ohne dass der Browser vorher fragt - und die Routen
    der Durchsage lesen den Körper unabhängig vom Typ. Die Schicht fragt deshalb nicht nach dem Typ."""
    hub, client = haus
    antwort = roh(client, "PUT", "/api/entities/demo.light_livingroom/meta", GIFT, typ="text/plain")
    assert antwort.status_code == 422 and antwort.json()["detail"] == SATZ_UNSCHREIBBAR
    antwort = roh(
        client, "POST", "/api/haus3d/durchsage/saetze", '{"raum": "Wohnzimmer", "saetze": ["a\\ud83d"]}', typ="text/plain"
    )
    assert antwort.status_code == 422 and antwort.json()["detail"] == SATZ_UNSCHREIBBAR
    hub_heil(hub, client)


def test_lesende_aufrufe_und_grosse_koerper_laufen_unangetastet_durch(haus, monkeypatch):
    """Gelesen wird nur, was geschrieben wird - und nur bis ``MAX_GEPRUEFT``: Darüber (ein Bild, eine
    Sicherung) geht der Körper unverändert an die Route, die ihn selbst prüft."""
    hub, client = haus
    assert client.get("/api/entities", headers=auth(BESITZER)).status_code == 200
    monkeypatch.setattr(unschreibbar, "MAX_GEPRUEFT", 4)
    antwort = roh(client, "PUT", "/api/entities/demo.light_livingroom/meta", '{"name": "Zu gross für die Prüfung"}')
    assert antwort.status_code == 200 and hub.registry.get("demo.light_livingroom").label == "Zu gross für die Prüfung"


def test_die_abweisung_traegt_die_cors_kopfzeilen_damit_der_browser_den_satz_lesen_darf(haus):
    """Die Schicht liegt **innerhalb** der CORS-Schicht: Sonst sähe die Web-Fassung nur «Failed to fetch»."""
    _hub, client = haus
    antwort = client.request(
        "PUT",
        "/api/entities/demo.light_livingroom/meta",
        content=GIFT.encode(),
        headers={**auth(BESITZER), "Content-Type": "application/json", "Origin": "https://app.example"},
    )
    assert antwort.status_code == 422
    assert antwort.headers.get("access-control-allow-origin") in ("*", "https://app.example")
    assert json.loads(antwort.content)["detail"] == SATZ_UNSCHREIBBAR


@pytest.mark.parametrize("kodierung", ["utf-16", "utf-16-le", "utf-32"])
def test_ein_koerper_in_utf16_oder_utf32_entkommt_der_suche_im_rohtext_nicht(kodierung):
    """``json.loads`` und FastAPI erkennen UTF-16/32 selbst: Dort steht das Escape zwischen NUL-Bytes, und
    die Suche nach «\\ud83d» im Rohtext fand nichts - das Surrogat kam bis zur Route durch."""
    assert hat_unschreibbares(GIFT.encode(kodierung))
    # Ein Paar und normaler Text bleiben auch in dieser Schreibweise unbeanstandet.
    assert not hat_unschreibbares('{"name": "Pool \\ud83d\\udca7 Küche"}'.encode(kodierung))


def test_ein_giftkoerper_in_utf16_ist_ein_422_und_der_hub_bleibt_heil(haus):
    hub, client = haus
    antwort = client.request(
        "PUT",
        "/api/entities/demo.light_livingroom/meta",
        content=GIFT.encode("utf-16"),
        headers={**auth(BESITZER), "Content-Type": "application/json"},
    )
    assert antwort.status_code == 422 and antwort.json()["detail"] == SATZ_UNSCHREIBBAR
    hub_heil(hub, client)


def test_tief_verschachteltes_json_ist_nicht_sache_der_schicht_und_keine_500():
    """Eine Rekursionsgrenze ist ein ``RecursionError``, kein ``ValueError``: Ohne Fang wäre das vor
    der Anmeldung eine 500 mit Traceback. Die Route antwortet wie bisher (400/401)."""
    tief = ("[" * 100_000 + '"\\ud83d"' + "]" * 100_000).encode()
    assert hat_unschreibbares(tief) is False


@pytest.mark.parametrize("methode", ["POST", "PUT", "PATCH", "DELETE"])
def test_jede_schreibende_methode_laeuft_durch_die_schicht(methode):
    """Eine Route mit PATCH (``/api/beamer``) oder DELETE mit Körper ist so gefährdet wie ein PUT -
    die Schicht darf keine Methode auslassen. Eine kleine Gegenstelle ohne Routen prüft sie einzeln."""
    import asyncio

    angekommen: list[bytes] = []
    antworten: list[int] = []

    async def app(scope, receive, send):
        angekommen.append((await receive()).get("body", b""))
        await send({"type": "http.response.start", "status": 204, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    async def lauf(koerper: bytes) -> None:
        nachrichten = [{"type": "http.request", "body": koerper, "more_body": False}]

        async def receive():
            return nachrichten.pop(0)

        async def send(nachricht):
            if nachricht["type"] == "http.response.start":
                antworten.append(nachricht["status"])

        await unschreibbar.UnschreibbarWaechter(app)({"type": "http", "method": methode}, receive, send)

    asyncio.run(lauf(GIFT.encode()))
    assert antworten == [422] and angekommen == []
    antworten.clear()
    gut = '{"name": "Küche"}'.encode()
    asyncio.run(lauf(gut))
    assert antworten == [204] and angekommen == [gut]
