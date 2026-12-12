"""Das 3D-Haus an der Tür: Seite, Dateien, Schnittstelle, WebSocket (Punkt 782).

Was hier steht, sind die Regeln, die der Hub durchsetzt - die Oberfläche
tut es nicht. Jeder Test nennt den Fall, gegen den er steht.
"""

import asyncio
import contextlib
import hashlib
import inspect
import itertools
import json
import re
import string
import threading
import time
from datetime import UTC, datetime, timedelta
from urllib.parse import urljoin

import pytest
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from homepilot.api import create_app
from homepilot.api.routes import haus3d as routen
from homepilot.core import haus3d, haus3ddienst, haus3dplan
from homepilot.core.config import ApiConfig, HubConfig
from homepilot.core.entity import Entity, EntityKind
from homepilot.core.haus3duebergabe import JE_TOKEN
from homepilot.core.hub import Hub

BESITZER = "t-besitzer"
BEWOHNER = "t-bewohner"
KIND = "t-kind"
KIND_ZIMMER = "t-kind-zimmer"
GAST = "t-gast"
PROBE = "t-probe"

USERS = [
    {"name": "Stefan", "role": "besitzer", "token": BESITZER},
    {"name": "Livia", "role": "bewohner", "token": BEWOHNER},
    # Ein Kind ohne Raumschranke: sieht alles, darf aber keine Geräte
    # einrichten - und damit auch nicht zeichnen.
    {"name": "Maja", "role": "kind", "token": KIND},
    {"name": "Noah", "role": "kind", "token": KIND_ZIMMER, "rooms": ["Kinderzimmer"]},
    {"name": "Besuch", "role": "gast", "token": GAST, "features": ["licht", "raeume"]},
    # Ein Probierkonto mit der höchsten Rolle: Es dürfte alles - und
    # erreicht trotzdem kein Gerät und keinen Plan.
    {"name": "Probe", "role": "besitzer", "token": PROBE, "sandbox": True},
]
ROOMS = {"Wohnzimmer": ["demo.light_livingroom"], "Kinderzimmer": ["demo.light_bedroom"]}
SCENES = [
    {
        "id": "kino",
        "name": "Kino",
        "actions": [{"entity_id": "demo.light_livingroom", "command": "turn_on"}],
    },
    {
        # Eine Szene, die auch die Haustür anfasst.
        "id": "gehen",
        "name": "Gehen",
        "actions": [
            {"entity_id": "demo.light_livingroom", "command": "turn_on"},
            {"entity_id": "nuki.tuer", "command": "unlock"},
        ],
    },
]

STUBE = "demo.light_livingroom"
STUBE_HA = "light.demo_light_livingroom"
ZIMMER = "demo.light_bedroom"
ZIMMER_HA = "light.demo_light_bedroom"
KAFFEE = "demo.switch_coffee"
KAFFEE_SCHALTER = "switch.demo_switch_coffee"
KAFFEE_LICHT = "light.demo_switch_coffee"
TUER = "nuki.tuer"
TUER_HA = "lock.nuki_tuer"
ANLAGE_HA = "alarm_control_panel.alarm_anlage"
KINO = "scene.szene_kino"
GEHEN = "scene.szene_gehen"
BILD = "data:image/png;base64,iVBORw0KGgo="
MIB = 1024 * 1024


def auth(token: str = BESITZER) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def neuer_hub(tmp_path, **mehr) -> Hub:
    felder = {
        "api": ApiConfig(),
        "integrations": [{"integration": "demo"}],
        "automations": [],
        "users": USERS,
        "rooms": ROOMS,
        "scenes": SCENES,
        "data_file": str(tmp_path / "homepilot-data.json"),
        **mehr,
    }
    return Hub(HubConfig(**felder))


@contextlib.contextmanager
def laufend(tmp_path, **mehr):
    hub = neuer_hub(tmp_path, **mehr)
    with TestClient(create_app(hub), follow_redirects=False) as client:
        # Ein Schloss, wie Nuki es meldet - die Demo hat keines.
        client.portal.call(
            hub.registry.add,
            Entity(
                id=TUER,
                kind=EntityKind.LOCK,
                name="Haustür",
                integration="nuki",
                state={"state": "locked"},
                commands=["lock", "unlock"],
            ),
        )
        yield hub, client


@pytest.fixture
def haus(tmp_path):
    with laufend(tmp_path) as paar:
        yield paar


def stand(client, token: str = BESITZER) -> dict:
    antwort = client.get("/api/haus3d/stand", headers=auth(token))
    assert antwort.status_code == 200, antwort.text
    return antwort.json()


def ruf(client, befehl: str, token: str = BESITZER, **felder) -> dict:
    antwort = client.post(
        "/api/haus3d/ruf",
        json={"msg": {"type": f"neonplan3d/{befehl}", **felder}},
        headers=auth(token),
    )
    assert antwort.status_code == 200, antwort.text
    return antwort.json()


def dienst(client, domain: str, service: str, data: dict, token: str = BESITZER) -> dict:
    antwort = client.post(
        "/api/haus3d/dienst",
        json={"domain": domain, "service": service, "data": data},
        headers=auth(token),
    )
    assert antwort.status_code == 200, antwort.text
    return antwort.json()


def plan(*geraete: str) -> dict:
    """Ein Plan mit einem Stockwerk, wie die Oberfläche ihn schickt."""
    stockwerk = {
        "id": "eg",
        "name": "Erdgeschoss",
        "rooms": [{"id": "r0", "name": "Stube", "area_id": None, "points": [[0, 0], [4, 0], [4, 3], [0, 3]]}],
        "placements": [{"id": f"g{n}", "entity_id": k} for n, k in enumerate(geraete)],
        "furniture": [],
        "openings": [],
    }
    return {**haus3dplan.leerer_plan(), "floors": [stockwerk]}


def mitschreiben(hub, monkeypatch) -> list[tuple[str, str]]:
    """Jeden Befehl festhalten, der wirklich an eine Integration geht."""
    befehle: list[tuple[str, str]] = []
    echt = hub.integrations.dispatch_command

    async def spion(entity_id, command, data=None):
        befehle.append((entity_id, command))
        return await echt(entity_id, command, data)

    monkeypatch.setattr(hub.integrations, "dispatch_command", spion)
    return befehle


def haengen_lassen(hub, monkeypatch, *kennungen: str, hoechstens: float = 3.0):
    """Befehle an diese Geräte hängen lassen, bis ``frei`` gesetzt wird.

    Wie ein Tuya-Gerät am stromlosen Wandschalter (15 s) oder ein Matter-Gerät
    (30 s): Der Befehl kommt an und antwortet lange nicht. Danach geht er
    wirklich durch - der Hub schaltet weiter. Der Wecker (``hoechstens``)
    nur, damit ein Test, der auf die Frist nicht wartet, rot wird statt zu
    hängen. Gibt ``(frei, angekommen)`` zurück: ``frei.set`` über
    ``client.portal.call``, ``angekommen`` als Liste von ``(Kennung, Befehl)``.
    """
    echt = hub.integrations.dispatch_command
    angekommen: list[tuple[str, str]] = []
    frei = asyncio.Event()

    async def haengt(entity_id, command, data=None):
        angekommen.append((entity_id, command))
        if entity_id in kennungen:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(frei.wait(), hoechstens)
        return await echt(entity_id, command, data)

    monkeypatch.setattr(hub.integrations, "dispatch_command", haengt)
    return frei, angekommen


def warten_bis(bedingung, hoechstens: float = 3.0) -> bool:
    """Kurz warten, bis etwas im Hintergrund fertig ist - ohne zu hängen."""
    ende = time.monotonic() + hoechstens
    while time.monotonic() < ende:
        if bedingung():
            return True
        time.sleep(0.01)
    return bedingung()


def zustand_im_hub(hub, kennung: str) -> dict:
    return hub.registry.get(kennung).state


def richtlinie(antwort) -> dict[str, list[str]]:
    """Die Content-Security-Policy einer Antwort, Zeile für Zeile."""
    teile = [t.split() for t in antwort.headers["content-security-policy"].split(";")]
    return {teil[0]: teil[1:] for teil in teile if teil}


@contextlib.contextmanager
def leitung(client, token: str = BESITZER):
    """Eine angemeldete Leitung - der Stand ist schon gelesen."""
    with client.websocket_connect("/api/haus3d/ws") as ws:
        ws.send_json({"type": "anmelden", "token": token})
        erster = ws.receive_json()
        assert erster["type"] == "stand", erster
        yield ws, erster


def bis_pong(ws) -> list[dict]:
    """Alles, was bis hierher für die Leitung anstand.

    Die Leitung hat **eine** Warteschlange: Was vor dem «ping»
    eingereiht wurde, kommt vor dem «pong». So wartet kein Test auf eine
    Nachricht, die nie kommt.
    """
    ws.send_json({"type": "ping"})
    gelesen = []
    while True:
        nachricht = ws.receive_json()
        if nachricht == {"type": "pong"}:
            return gelesen
        gelesen.append(nachricht)


def zu_mit(ws, angemeldet: bool = False, hoechstens: int = 300) -> WebSocketDisconnect:
    """Lesen, bis der Hub die Leitung schliesst - und sagen, womit.

    Mit «ping» vor jedem Lesen: Bleibt die Leitung offen, kommt immer ein
    «pong», und der Test wird rot, statt für immer zu warten. Nur vor
    der Anmeldung nicht - dort wäre der «ping» selbst die erste Nachricht.
    """
    with pytest.raises(WebSocketDisconnect) as ende:
        if not angemeldet:
            ws.receive_json()
        for _ in range(hoechstens):
            ws.send_json({"type": "ping"})
            ws.receive_json()
    return ende.value


def naechste_zu(ws, kennung: str, hoechstens: int = 400) -> dict:
    """Die nächste Meldung zu dieser Kennung - für alles, was im Takt kommt.

    Wieder mit «ping»: Käme die Meldung nie, wird der Test rot, statt zu
    hängen. Die kurze Pause lässt dem Takt Zeit.
    """
    for _ in range(hoechstens):
        ws.send_json({"type": "ping"})
        nachricht = ws.receive_json()
        if nachricht.get("entity_id") == kennung:
            return nachricht
        time.sleep(0.01)
    raise AssertionError(f"Zu {kennung} kam nichts.")


def abgewiesen(client, erste_nachricht, pfad: str = "/api/haus3d/ws") -> WebSocketDisconnect:
    with client.websocket_connect(pfad) as ws:
        ws.send_json(erste_nachricht)
        return zu_mit(ws)


def zuhoerer(hub) -> int:
    """Wie viele Leitungen des 3D-Hauses am Bus hängen."""
    return sum(
        1
        for rueckruf in hub.bus._listeners["state_changed"]
        if rueckruf.__module__ == routen.__name__
    )


# ── Die Seite und ihre Dateien ──────────────────────────────────────────


def test_die_seite_kommt_ohne_web_root_und_ohne_anmeldung(haus):
    hub, client = haus
    assert not hub.config.web_root
    antwort = client.get("/haus3d/")
    assert antwort.status_code == 200
    assert antwort.headers["content-type"].startswith("text/html")
    assert '<script type="module" src="bruecke.js"></script>' in antwort.text
    assert antwort.headers["cache-control"] == "no-cache"
    assert antwort.headers["referrer-policy"] == "no-referrer"
    assert antwort.headers["x-content-type-options"] == "nosniff"
    assert "content-security-policy" in antwort.headers


def test_die_richtlinie_laesst_kein_fremdes_skript_und_keine_fremde_verbindung_zu(haus):
    """Die Sicherung gegen gespeicherte Inhalte aus Plan und Sicherung.
    Wer sie lockert, um einen Hinweis in der Konsole loszuwerden, baut
    sie aus - deshalb steht sie hier Wort für Wort."""
    _, client = haus
    antwort = client.get("/haus3d/")
    regeln = richtlinie(antwort)
    assert regeln["script-src"] == ["'self'"]
    assert regeln["default-src"] == ["'self'"]
    assert regeln["connect-src"] == ["'self'", "ws://testserver", "wss://testserver"]
    assert regeln["worker-src"] == ["'none'"]
    assert regeln["object-src"] == ["'none'"]
    assert regeln["base-uri"] == ["'none'"]
    assert regeln["form-action"] == ["'none'"]
    # Die Web-Fassung der App rahmt die Seite ein - sonst niemand.
    assert regeln["frame-ancestors"] == ["'self'"]
    assert regeln["img-src"] == ["'self'", "data:", "blob:"]
    assert regeln["font-src"] == ["'self'", "data:"]
    assert regeln["style-src"] == ["'self'", "'unsafe-inline'"]
    kopf = antwort.headers["content-security-policy"]
    assert "unsafe-eval" not in kopf
    assert kopf.count("unsafe-inline") == 1
    assert "http:" not in kopf and "https:" not in kopf and "*" not in kopf


@pytest.mark.parametrize(
    "host",
    [
        "boese.example; script-src *",
        "boese.example 'unsafe-inline'",
        "boese.example,https://anderswo.example",
        "boese.example/pfad",
        "a" * 300,
        "",
    ],
)
def test_ein_boeser_host_kopf_landet_nicht_in_der_richtlinie(haus, host):
    _, client = haus
    antwort = client.get("/haus3d/", headers={"Host": host})
    assert antwort.status_code == 200
    regeln = richtlinie(antwort)
    assert regeln["connect-src"] == ["'self'"]
    assert regeln["script-src"] == ["'self'"]
    assert "boese" not in antwort.headers["content-security-policy"]
    assert "anderswo" not in antwort.headers["content-security-policy"]


@pytest.mark.parametrize("host", ["hub.local:8123", "192.168.1.20:8123", "[fe80::1]:8123"])
def test_der_eigene_host_steht_als_websocket_adresse_in_der_richtlinie(host):
    """Ältere Safari-Fassungen zählen ws:// nicht zu 'self'."""
    assert f"connect-src 'self' ws://{host} wss://{host};" in routen.csp(host)
    assert routen.csp(None).count("connect-src 'self';") == 1


def test_ohne_schraegstrich_leitet_der_hub_auf_die_seite_weiter(haus):
    _, client = haus
    antwort = client.get("/haus3d?plan=main")
    assert antwort.status_code == 307
    ziel = urljoin("http://testserver/haus3d?plan=main", antwort.headers["location"])
    assert ziel == "http://testserver/haus3d/?plan=main"
    # Bezogen, nicht fest: So stimmt es auch unter einem Unterpfad.
    assert urljoin("https://aussen.example/hub/haus3d", antwort.headers["location"]).startswith(
        "https://aussen.example/hub/haus3d/"
    )


def test_mit_web_fassung_gewinnt_das_3d_haus_gegen_den_mount_auf_der_wurzel(tmp_path):
    """Die Web-Fassung der App liegt auf «/» und finge sonst alles ab."""
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("<html>App</html>", "utf-8")
    with laufend(tmp_path, web_root=str(web)) as (_, client):
        assert client.get("/").text == "<html>App</html>"
        assert client.get("/haus3d").status_code == 307
        seite = client.get("/haus3d/")
        assert "bruecke.js" in seite.text and "content-security-policy" in seite.headers
        assert client.get("/haus3d/neonplan/neonplan3d.js").status_code == 200
        assert client.get("/haus3d/bruecke.js").status_code == 200


@pytest.mark.parametrize(
    "pfad", ["/haus3d/neonplan/neonplan3d.js", "/haus3d/bruecke.js", "/haus3d/bruecke.css"]
)
def test_eine_mitgelieferte_datei_wird_nachgefragt_und_nicht_neu_geladen(haus, pfad):
    """no-cache heisst nachfragen. Ohne 304 lüde jedes Öffnen drei
    Megabyte neu - und ohne Nachfragen bliebe nach einem Update die alte
    Oberfläche im Browser."""
    _, client = haus
    erste = client.get(pfad)
    assert erste.status_code == 200 and erste.content
    assert erste.headers["cache-control"] == "no-cache"
    assert erste.headers["x-content-type-options"] == "nosniff"
    art = "text/css" if pfad.endswith(".css") else "javascript"
    assert art in erste.headers["content-type"]
    zweite = client.get(pfad, headers={"If-None-Match": erste.headers["etag"]})
    assert zweite.status_code == 304
    assert zweite.content == b""
    assert zweite.headers["cache-control"] == "no-cache"
    # Die Bündel laden ihre Teile mit einer Abfrage dahinter.
    assert client.get(pfad + "?v=abc123").status_code == 200


def test_aus_dem_ordner_fuehrt_kein_weg_hinaus(haus):
    """Vor allem nicht zur Seite ohne ihre Richtlinie."""
    _, client = haus
    for pfad in (
        "/haus3d/neonplan/../seite.html",
        "/haus3d/neonplan/%2e%2e/seite.html",
        "/haus3d/neonplan/..%2fseite.html",
        "/haus3d/neonplan/%2e%2e%2fpruefsummen.json",
        "/haus3d/neonplan/../../core/users.py",
        "/haus3d/neonplan/%2e%2e/%2e%2e/core/users.py",
        "/haus3d/seite.html",
        "/haus3d/pruefsummen.json",
        "/haus3d/HERKUNFT.md",
        "/haus3d/neonplan/",
    ):
        antwort = client.get(pfad)
        assert antwort.status_code == 404, pfad
        assert "tafel" not in antwort.text, pfad


# ── Wer hereindarf ──────────────────────────────────────────────────────


def test_ohne_token_gibt_es_nichts(haus):
    _, client = haus
    assert client.get("/api/haus3d/stand").status_code == 401
    assert client.post("/api/haus3d/ruf", json={"msg": {}}).status_code == 401
    assert client.post("/api/haus3d/dienst", json={}).status_code == 401
    assert client.get("/api/haus3d/stand", headers=auth("falsch")).status_code == 401


def test_ein_token_in_der_adresse_gilt_auf_keiner_route(haus, monkeypatch):
    """Entscheid 8: Der Rest des Hubs nimmt ``?token=`` an - das 3D-Haus
    nicht, auch nicht neben dem richtigen Kopf."""
    hub, client = haus
    befehle = mitschreiben(hub, monkeypatch)
    gerufen: list[dict] = []

    async def merken(msg, **_):
        gerufen.append(msg)
        return {}

    monkeypatch.setattr(hub.haus3d, "ruf", merken)
    koerper = {
        "/api/haus3d/ruf": {"msg": {"type": "neonplan3d/building/get"}},
        "/api/haus3d/dienst": {
            "domain": "light",
            "service": "turn_on",
            "data": {"entity_id": STUBE_HA},
        },
    }
    for kopf in ({}, auth(BESITZER)):
        antworten = [client.get(f"/api/haus3d/stand?token={BESITZER}", headers=kopf)]
        antworten += [
            client.post(f"{pfad}?token={BESITZER}", json=inhalt, headers=kopf)
            for pfad, inhalt in koerper.items()
        ]
        for antwort in antworten:
            assert antwort.status_code == 401
            assert antwort.json() == {"detail": routen.SATZ_ADRESSE}
    assert befehle == [] and gerufen == []
    assert zustand_im_hub(hub, STUBE)["state"] == "off"
    # Die Seite selbst ist offen - dort stört eine Abfrage nicht.
    assert client.get("/haus3d/?token=irgendwas").status_code == 200


def test_ein_gast_bekommt_das_3d_haus_auf_keinem_weg(haus, monkeypatch):
    hub, client = haus
    befehle = mitschreiben(hub, monkeypatch)
    antworten = [
        client.get("/api/haus3d/stand", headers=auth(GAST)),
        client.post(
            "/api/haus3d/ruf",
            json={"msg": {"type": "neonplan3d/building/get"}},
            headers=auth(GAST),
        ),
        client.post(
            "/api/haus3d/dienst",
            json={"domain": "light", "service": "turn_on", "data": {"entity_id": STUBE_HA}},
            headers=auth(GAST),
        ),
    ]
    for antwort in antworten:
        assert antwort.status_code == 403
        assert antwort.json() == {"detail": "Das 3D-Haus ist für Gäste nicht freigegeben."}
    assert befehle == []
    assert zustand_im_hub(hub, STUBE)["state"] == "off"


def test_ausserhalb_des_zeitfensters_sagt_der_hub_ab_wann(tmp_path):
    """Punkt 624: eine Pause mit bekanntem Ende, kein Rauswurf - über HTTP
    wie über die Leitung."""
    von = datetime.now() + timedelta(hours=2)
    fenster = {"from": von.strftime("%H:%M"), "to": (von + timedelta(hours=1)).strftime("%H:%M")}
    users = [*USERS, {"name": "Levin", "role": "bewohner", "token": "t-levin", "hours": fenster}]
    with laufend(tmp_path, users=users) as (_, client):
        antwort = client.get("/api/haus3d/stand", headers=auth("t-levin"))
        assert antwort.status_code == 403
        assert datetime.fromisoformat(antwort.json()["detail"]["gilt_ab"]) > datetime.now()
        ende = abgewiesen(client, {"type": "anmelden", "token": "t-levin"})
        assert ende.code == 4403
        assert datetime.fromisoformat(ende.reason) > datetime.now()


# ── Der Stand ───────────────────────────────────────────────────────────


def test_der_stand_spricht_home_assistant_und_nennt_keine_hub_kennung(haus):
    _, client = haus
    haus_ = stand(client)
    assert set(haus_) == {
        "states", "entities", "devices", "areas", "user", "config", "plan", "fassung",
    }
    for kennung, zustand in haus_["states"].items():
        assert re.fullmatch(r"[a-z_]+\.[a-z0-9_]+", kennung), kennung
        assert zustand["entity_id"] == kennung
        assert isinstance(zustand["state"], str)
        assert not kennung.startswith(("demo.", "nuki.", "alarm."))
    for kennung in (STUBE_HA, ZIMMER_HA, KAFFEE_SCHALTER, TUER_HA, ANLAGE_HA, KINO, "sun.sun"):
        assert kennung in haus_["states"], kennung
    assert haus_["states"][TUER_HA]["state"] == "locked"
    assert haus_["entities"][STUBE_HA]["device_id"] in haus_["devices"]
    assert {b["name"] for b in haus_["areas"].values()} == {"Wohnzimmer", "Kinderzimmer"}
    assert haus_["entities"][STUBE_HA]["area_id"] in haus_["areas"]
    assert haus_["plan"] == {"revision": 0, "leer": True}
    assert haus_["fassung"] == "4.1.2"


def test_der_stand_zeigt_nur_was_der_benutzer_sehen_darf(haus):
    """Ein Kind mit Raumschranke sieht sein Zimmer - nicht das Wohnzimmer,
    nicht die Haustür, und keine Szene, die etwas davon anfasst."""
    _, client = haus
    haus_ = stand(client, KIND_ZIMMER)
    assert set(haus_["states"]) == {ZIMMER_HA, "sun.sun"}
    assert set(haus_["entities"]) == {ZIMMER_HA}
    assert list(haus_["devices"]) == [haus_["entities"][ZIMMER_HA]["device_id"]]
    assert "Haustür" not in json.dumps(haus_, ensure_ascii=False)
    assert "Kino" not in json.dumps(haus_, ensure_ascii=False)


_FEST = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


class _FesteUhr(datetime):
    """Eine Uhr, die um 12 Uhr UTC stehen bleibt: Mittags in Zell, mitten in
    der Nacht in Wellington - die Sonne steht dort um gut 45 Grad anders.

    Dieselbe Zeit auch in einer anderen Zone (derselbe Augenblick, nur
    anders beschriftet) - sonst stünde die Uhr dort um Stunden daneben."""

    @classmethod
    def now(cls, tz=None):
        return _FEST.astimezone(tz) if tz is not None else _FEST.replace(tzinfo=None)


def test_der_stand_verraet_nicht_wo_das_haus_steht(tmp_path, monkeypatch):
    """Stünden die Koordinaten in hass.config, schickte «Umgebung laden»
    sie an einen fremden Kartendienst. Die Sonne rechnet der Hub selbst -
    mit dem Standort aus der config.yaml, wie die Beschattung."""
    monkeypatch.setenv("TZ", "Europe/Zurich")
    # Mit der echten Uhr stand der Test zweimal am Tag rot da, je fünf bis
    # sieben Minuten lang (am 9. Dezember um 07:25 und 16:10 UTC; die Zeiten
    # wandern übers Jahr): Die Sonne steht dann in Zell und in Wellington
    # zufällig gleich hoch, und «sie unterscheiden sich» liess sich nicht
    # mehr belegen - obwohl der Hub richtig rechnete. Die Prüfung auf
    # GitHub wäre irgendwann daran gescheitert, ohne dass jemand etwas
    # geändert hätte.
    monkeypatch.setattr(routen, "datetime", _FesteUhr)
    ort = {"latitude": -41.28664, "longitude": 174.77557}
    with laufend(tmp_path, location=ort) as (_, client):
        haus_ = stand(client)
    assert haus_["config"] == {
        "unit_system": {"temperature": "°C", "length": "km"},
        "language": "de",
        "time_zone": "Europe/Zurich",
    }
    text = json.dumps(haus_)
    for wort in ("latitude", "longitude", "41.28", "174.77"):
        assert wort not in text, wort
    sonne = haus_["states"]["sun.sun"]
    wann = datetime.fromisoformat(sonne["last_changed"])
    dort = haus3d.sonne(wann, ort["latitude"], ort["longitude"])["attributes"]
    daheim = haus3d.sonne(wann, *routen.STANDORT)["attributes"]
    assert sonne["attributes"]["elevation"] == pytest.approx(dort["elevation"], abs=0.05)
    assert abs(dort["elevation"] - daheim["elevation"]) > 1


def test_ein_unlesbarer_standort_kostet_nicht_den_ganzen_stand(tmp_path):
    with laufend(tmp_path, location={"latitude": "irgendwo"}) as (_, client):
        sonne = stand(client)["states"]["sun.sun"]
    assert sonne["state"] in ("above_horizon", "below_horizon")


@pytest.mark.parametrize(
    ("roh", "erwartet"),
    [
        ("Europe/Zurich", "Europe/Zurich"),
        (":Europe/Zurich", "Europe/Zurich"),
        ("America/Argentina/Buenos_Aires", "America/Argentina/Buenos_Aires"),
        ("Etc/GMT+1", "Etc/GMT+1"),
        ("UTC", "UTC"),
        # Eine POSIX-Regel kennt die Zeitrechnung des Browsers nicht.
        ("CET-1CEST,M3.5.0,M10.5.0/3", None),
        ("CET", None),
        ("../etc/passwd", None),
        ("", None),
        (None, None),
    ],
)
def test_die_zeitzone_geht_nur_als_name_hinaus(roh, erwartet):
    assert routen.zeitzone(roh) == erwartet


def test_ohne_brauchbare_zeitzone_fehlt_das_feld(haus, monkeypatch):
    """Die Oberfläche nimmt dann die Zone des Browsers."""
    _, client = haus
    monkeypatch.setenv("TZ", "CET-1CEST,M3.5.0,M10.5.0/3")
    assert "time_zone" not in stand(client)["config"]


@pytest.mark.parametrize(
    ("token", "darf"),
    [(BESITZER, True), (BEWOHNER, True), (KIND, False), (KIND_ZIMMER, False), (PROBE, False)],
)
def test_zeichnen_darf_wer_geraete_einrichtet_und_kein_probierkonto_ist(haus, token, darf):
    """hass.user.is_admin und das Speichern fragen dieselbe Funktion: Die
    Oberfläche zeigt den Editor genau dann, wenn er auch speichern darf."""
    hub, client = haus
    haus_ = stand(client, token)
    assert haus_["user"]["is_admin"] is darf
    assert haus_["user"]["is_admin"] is haus3ddienst.darf_zeichnen(
        hub.users.by_name(haus_["user"]["name"])
    )
    antwort = ruf(client, "building/save", token, building=plan(), base_revision=0)
    assert antwort["ok"] is darf


# ── Die Backend-Befehle ─────────────────────────────────────────────────


def test_bezahltes_bleibt_gesperrt(haus):
    """Entscheid 2: keine Packs, keine Lizenz - und nichts schaltet sie frei."""
    _, client = haus
    assert ruf(client, "packs/list") == {"ok": True, "result": {"packs": []}}
    lizenz = ruf(client, "license/get")["result"]
    assert lizenz["active"] is False
    assert lizenz["packs"] == []
    assert not lizenz.get("features")
    assert lizenz["key_hint"] is None and lizenz["licensee"] is None
    for befehl in ("license/activate", "license/trial_start", "packs/import", "packs/install"):
        antwort = ruf(client, befehl, key="NP3D-AAAA", pack={"id": "demo.pro"})
        assert antwort["ok"] is False, befehl
        assert antwort["error"]["code"] in ("not_supported", "no_key"), befehl
    # Auch danach: nichts.
    assert ruf(client, "packs/list")["result"] == {"packs": []}
    assert ruf(client, "license/get")["result"]["active"] is False


@pytest.mark.parametrize("token", [KIND, KIND_ZIMMER, PROBE])
def test_wer_nicht_zeichnen_darf_aendert_nichts_und_zieht_keine_sicherung(haus, token):
    hub, client = haus
    assert ruf(client, "building/save", building=plan(STUBE_HA), base_revision=0)["ok"]
    felder = {
        "building/save": {"building": plan()},
        "image/set": {"image_id": "img_ab12cd34", "data": BILD},
        "image/delete": {"image_id": "img_ab12cd34"},
        "history/list": {},
        "history/snapshot": {},
        "history/restore": {"id": "x"},
        "backup/export": {},
        "backup/import": {"building": plan()},
    }
    assert {f"neonplan3d/{befehl}" for befehl in felder} == haus3dplan.NUR_ADMIN
    for befehl, beilage in felder.items():
        antwort = ruf(client, befehl, token, **beilage)
        assert antwort == {
            "ok": False,
            "error": {"code": "unauthorized", "message": haus3dplan.SATZ_KEIN_RECHT},
        }, befehl
    # Lesen darf jeder, der hereindarf - und sieht den unveränderten Plan.
    gelesen = ruf(client, "building/get", token)
    assert gelesen["result"] == {"building": plan(STUBE_HA), "revision": 1, "plan": "main"}
    assert hub.haus3d.stand_plan() == {"revision": 1, "leer": False}


def test_wer_zeichnen_darf_speichert_und_die_revision_steigt(haus):
    _, client = haus
    assert ruf(client, "building/save", building=plan(STUBE_HA), base_revision=0) == {
        "ok": True,
        "result": {"revision": 1},
    }
    assert stand(client)["plan"] == {"revision": 1, "leer": False}
    # Eine Bewohnerin darf es auch: Sie richtet Geräte ein.
    assert ruf(client, "building/save", BEWOHNER, building=plan(), base_revision=1) == {
        "ok": True,
        "result": {"revision": 2},
    }
    assert ruf(client, "image/set", image_id="img_ab12cd34", data=BILD) == {
        "ok": True,
        "result": None,
    }
    assert ruf(client, "image/get", KIND, image_id="img_ab12cd34")["result"]["data"] == BILD
    assert ruf(client, "backup/export")["result"]["building"] == plan()


def test_ein_veralteter_plan_wird_nicht_ueberschrieben(haus):
    """Zwei offene Editoren: Der zweite bekommt stale_plan - genau diesen
    Code wertet die Oberfläche aus."""
    _, client = haus
    assert ruf(client, "building/save", building=plan(STUBE_HA), base_revision=0)["ok"]
    antwort = ruf(client, "building/save", BEWOHNER, building=plan(), base_revision=0)
    assert antwort["ok"] is False
    assert antwort["error"]["code"] == "stale_plan"
    assert ruf(client, "building/get")["result"]["building"] == plan(STUBE_HA)


def test_ein_einspielen_nur_wenn_leer_sagt_belegt_und_aendert_nichts(haus):
    """Der Knopf unter dem leeren Haus sendet ``nur_wenn_leer``: Hat ein
    anderes Gerät inzwischen gezeichnet, antwortet der Hub mit dem Code
    ``belegt`` (den die Brücke kennt) - und hat nichts geändert."""
    hub, client = haus
    assert ruf(client, "building/save", building=plan(STUBE_HA), base_revision=0)["ok"]
    antwort = ruf(client, "backup/import", building=plan(), packs=[], nur_wenn_leer=True)
    assert antwort == {
        "ok": False,
        "error": {"code": "belegt", "message": haus3dplan.SATZ_BELEGT},
    }
    assert ruf(client, "building/get")["result"]["building"] == plan(STUBE_HA)
    assert ruf(client, "history/list")["result"]["snapshots"] == []
    assert hub.haus3d.stand_plan() == {"revision": 1, "leer": False}
    # Ohne das Feld ersetzt es - wie die mitgelieferte Oberfläche es braucht.
    assert ruf(client, "backup/import", building=plan(), packs=[])["ok"] is True


def test_ein_beschaedigter_plan_bekommt_ueber_die_route_einen_satz_und_wird_nicht_abgelegt(haus):
    _, client = haus
    kaputt = plan()
    kaputt["floors"][0]["rooms"][0]["points"] = "abc"
    for befehl in ("building/save", "backup/import"):
        antwort = ruf(client, befehl, building=kaputt)
        assert antwort["ok"] is False and antwort["error"]["code"] == "invalid_format"
        assert "Raum 1" in antwort["error"]["message"]
    assert stand(client)["plan"] == {"revision": 0, "leer": True}


def test_auch_unsinn_bekommt_eine_antwort_mit_code(haus):
    """Immer 200 mit ok - die Brücke macht daraus die Absage, die die
    Oberfläche lesen kann. Ein 500 wäre für sie ein unbekannter Fehler."""
    _, client = haus
    for koerper in (b"kein json", b"[]", b"{}", b'{"msg": "building/get"}', b""):
        antwort = client.post(
            "/api/haus3d/ruf",
            content=koerper,
            headers={**auth(), "Content-Type": "application/json"},
        )
        assert antwort.status_code == 200, koerper
        assert antwort.json()["ok"] is False
        assert antwort.json()["error"]["code"] == "invalid_format"
    assert ruf(client, "gibt/es/nicht")["error"]["code"] == "unknown_command"
    assert ruf(client, "plans/create")["error"]["code"] == "not_supported"


def test_ein_fehler_im_dienst_wird_ein_satz_und_kein_500(haus, monkeypatch):
    hub, client = haus

    async def kaputt(*_, **__):
        raise RuntimeError("Platte brennt")

    monkeypatch.setattr(hub.haus3d, "ruf", kaputt)
    antwort = ruf(client, "building/get")
    assert antwort == {
        "ok": False,
        "error": {"code": "unknown_error", "message": routen.SATZ_VERSCHLUCKT},
    }
    assert "Platte" not in json.dumps(antwort)


def test_dreizehn_megabyte_nimmt_der_hub_nicht_an_und_fragt_den_dienst_nicht(haus, monkeypatch):
    hub, client = haus
    gerufen = []

    async def spion(msg, **_):
        gerufen.append(msg)

    monkeypatch.setattr(hub.haus3d, "ruf", spion)
    brocken = b" " * (13 * MIB)
    kopf = {"Content-Type": "application/json"}
    antwort = client.post("/api/haus3d/ruf", content=brocken, headers={**auth(), **kopf})
    assert antwort.status_code == 413
    assert "zu gross" in antwort.json()["detail"] and "12 MB" in antwort.json()["detail"]
    # Wer fragt, wird **vor** dem Körper geprüft: Ohne Token und als Gast
    # kommt die Absage zur Person, nicht zur Grösse.
    assert client.post("/api/haus3d/ruf", content=brocken, headers=kopf).status_code == 401
    assert (
        client.post("/api/haus3d/ruf", content=brocken, headers={**auth(GAST), **kopf}).status_code
        == 403
    )
    assert gerufen == []
    # Genau zwölf gehen durch - ein Byte mehr nicht.
    frage = b'{"msg": {"type": "neonplan3d/packs/list"}}'
    passend = b" " * (12 * MIB - len(frage)) + frage
    assert len(passend) == 12 * MIB == routen.MAX_RUF
    antwort = client.post("/api/haus3d/ruf", content=b" " + passend, headers={**auth(), **kopf})
    assert antwort.status_code == 413
    assert gerufen == []
    antwort = client.post("/api/haus3d/ruf", content=passend, headers={**auth(), **kopf})
    assert antwort.status_code == 200
    assert gerufen == [{"type": "neonplan3d/packs/list"}]


def test_ohne_laengenangabe_und_mit_gelogener_liest_der_hub_nicht_weiter(haus, monkeypatch):
    """Die Ansage stammt vom Absender. Stückweise gesendet fehlt sie -
    und eine zu kleine darf nicht heissen, dass der Rest trotzdem
    gelesen wird."""
    hub, client = haus
    gerufen = []

    async def spion(msg, **_):
        gerufen.append(msg)

    monkeypatch.setattr(hub.haus3d, "ruf", spion)
    monkeypatch.setattr(routen, "MAX_RUF", 64)
    stueckweise = client.post(
        "/api/haus3d/ruf", content=iter([b'{"msg": {}}']), headers=auth()
    )
    assert "content-length" not in stueckweise.request.headers
    assert stueckweise.status_code == 413
    gelogen = client.post(
        "/api/haus3d/ruf", content=b" " * 500, headers={**auth(), "Content-Length": "10"}
    )
    assert gelogen.request.headers["content-length"] == "10"
    assert gelogen.status_code == 413
    assert gerufen == []


def test_ein_abgebrochenes_hochladen_endet_still_statt_als_absturz_im_log():
    """Reiter zu oder WLAN weg mitten in einem Plan oder Bild: Starlette
    wirft ``ClientDisconnect``, und uvicorn schriebe daraus einen
    «Exception in ASGI application» mit ganzem Traceback ins Log. Die
    übrigen Routen des Hubs bleiben bei demselben Abbruch still, weil
    FastAPI ihren Körper liest und daraus eine 400 macht, die niemand
    mehr liest - hier liest ``_koerper`` selbst, also macht es dasselbe."""
    ereignisse = iter(
        [
            {"type": "http.request", "body": b'{"msg": ', "more_body": True},
            {"type": "http.disconnect"},
        ]
    )

    async def empfangen():
        return next(ereignisse)

    anfrage = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/api/haus3d/ruf",
            "headers": [(b"content-length", b"5000")],
        },
        empfangen,
    )
    with pytest.raises(HTTPException) as fehler:
        asyncio.run(routen._koerper(anfrage, routen.MAX_RUF))
    assert fehler.value.status_code == 400
    assert "abgebrochen" in fehler.value.detail


# ── Schalten ────────────────────────────────────────────────────────────


def test_ein_dienstaufruf_schaltet_die_lampe_und_stellt_ihre_helligkeit(haus, monkeypatch):
    hub, client = haus
    befehle = mitschreiben(hub, monkeypatch)
    assert dienst(client, "light", "turn_on", {"entity_id": STUBE_HA}) == {
        "ok": True,
        "ausgefuehrt": 1,
        "fehler": [],
    }
    assert zustand_im_hub(hub, STUBE)["state"] == "on"
    assert dienst(client, "light", "turn_on", {"entity_id": [STUBE_HA], "brightness_pct": 40})["ok"]
    assert zustand_im_hub(hub, STUBE)["brightness"] == 40
    assert dienst(client, "light", "turn_off", {"entity_id": STUBE_HA})["ok"]
    assert zustand_im_hub(hub, STUBE)["state"] == "off"
    assert befehle == [(STUBE, "turn_on"), (STUBE, "set_brightness"), (STUBE, "turn_off")]


def test_ein_befehl_aus_dem_3d_haus_steht_im_zugriffsprotokoll(haus):
    """Er geht durch dieselbe Routen-Funktion wie ein Tipp auf die Kachel -
    mit Protokoll und mit dem Namen dessen, der geschaltet hat."""
    hub, client = haus
    dienst(client, "light", "turn_on", {"entity_id": STUBE_HA}, BEWOHNER)
    eintrag = hub.audit.entries(entity_id=STUBE)[0]
    assert (eintrag["user"], eintrag["command"]) == ("Livia", "turn_on")
    assert hub.registry.get(STUBE).last_source == {"kind": "user", "label": "Livia"}


def test_mehrere_geraete_in_einem_aufruf_und_eines_davon_gibt_es_nicht(haus):
    """«Alle Lichter im Raum»: Ein Plan darf Geräte nennen, die es nicht
    mehr gibt - die übrigen schalten trotzdem."""
    hub, client = haus
    antwort = dienst(
        client, "light", "turn_on", {"entity_id": [STUBE_HA, "light.gibt_es_nicht", ZIMMER_HA]}
    )
    assert antwort["ok"] is False
    assert antwort["ausgefuehrt"] == 2
    assert [f["entity_id"] for f in antwort["fehler"]] == ["light.gibt_es_nicht"]
    assert zustand_im_hub(hub, STUBE)["state"] == "on"
    assert zustand_im_hub(hub, ZIMMER)["state"] == "on"


def test_tippt_ein_kind_auf_ein_gezeichnetes_geraet_das_nicht_seines_ist_steht_keine_kennung_in_der_meldung(
    haus, monkeypatch
):
    """Die Oberfläche zeichnet das ganze Haus; das Kind mit Raumschranke
    bekommt aber nur sein Zimmer als Gerät. Tippt es die Lampe im Wohnzimmer
    an, las es «light.demo_light_livingroom gibt es im 3D-Haus nicht» - roh
    und falsch zugleich. Geschaltet wird auch jetzt nichts."""
    hub, client = haus
    befehle = mitschreiben(hub, monkeypatch)
    assert STUBE_HA not in stand(client, KIND_ZIMMER)["states"]
    antwort = dienst(client, "light", "toggle", {"entity_id": STUBE_HA}, KIND_ZIMMER)
    assert antwort["ok"] is False and antwort["ausgefuehrt"] == 0
    satz = antwort["fehler"][0]["message"]
    assert "light." not in satz and "demo_light" not in satz
    assert antwort["fehler"] == [{"entity_id": STUBE_HA, "message": haus3d.SATZ_NICHT_FREIGEGEBEN}]
    assert befehle == []
    assert zustand_im_hub(hub, STUBE)["state"] == "off"


def test_der_stand_kommt_auch_wenn_ein_geraet_eine_unmoegliche_zahl_meldet(haus):
    """Ein fehlerhafter Absender am eigenen MQTT-Broker kann einer
    Steckdose eine Leistung mit 401 Stellen anhängen. Das war 500 für
    jeden, der das Gerät sieht, und eine neue Leitung schloss ohne Code -
    «Hub nicht erreichbar», bis jemand den Wert überschrieb."""
    hub, client = haus
    client.portal.call(hub.registry.update_state, KAFFEE, {"state": "on", "power": 10**400})
    for token in (BESITZER, BEWOHNER):
        gelesen = stand(client, token)
        assert KAFFEE_SCHALTER in gelesen["states"] and STUBE_HA in gelesen["states"]
        # Der Leistungsfühler fällt weg, die Steckdose bleibt.
        assert gelesen["states"][KAFFEE_SCHALTER]["state"] == "on"
        assert not [k for k in gelesen["states"] if k.startswith("sensor.demo_switch_coffee")]
    with leitung(client) as (_, erster):
        assert KAFFEE_SCHALTER in erster["states"]
    # Schon offene Leitung: Auch der Fünf-Minuten-Abgleich übersetzt jedes Gerät.
    with leitung(client) as (ws, _):
        client.portal.call(hub.registry.update_state, KAFFEE, {"power": 10**401})
        assert bis_pong(ws) == []


def test_ein_dienstaufruf_mit_unmoeglicher_zahl_wird_ein_satz_und_kein_500(haus):
    _, client = haus
    for feld in ("brightness", "brightness_pct", "color_temp_kelvin", "color_temp"):
        antwort = dienst(client, "light", "turn_on", {"entity_id": STUBE_HA, feld: 10**400})
        assert antwort["ok"] is False and antwort["ausgefuehrt"] == 0, feld
        assert antwort["fehler"][0]["entity_id"] == STUBE_HA
        assert antwort["fehler"][0]["message"]


def test_ein_geraet_das_nicht_antwortet_haelt_die_uebrigen_lichter_nicht_auf(
    haus, monkeypatch, caplog
):
    """«Alle Lichter aus» in einem Raum mit einem stromlosen Tuya-Gerät:
    Jedes hängende Gerät kostete seine volle Frist (15 s, Matter 30 s),
    und die Brücke gab nach 30 s auf mit «nichts geschaltet» - obwohl der
    Hub erreichbar war und ein Teil der Lampen schon aus. Jetzt wartet der
    Aufruf je Gerät nur kurz, geht zum nächsten und sagt am Ende ehrlich,
    wer noch nicht geantwortet hat. Abgebrochen wird nichts: Ein Beamer
    braucht zum Aufwachen länger (Punkt 768), und der Befehl gilt weiter."""
    hub, client = haus
    monkeypatch.setattr(routen, "GEDULD", 0.05)
    monkeypatch.setattr(routen, "GESAMTFRIST", 0.4)
    frei, angekommen = haengen_lassen(hub, monkeypatch, ZIMMER)
    start = time.monotonic()
    with caplog.at_level("INFO", logger=routen.log.name):
        antwort = dienst(
            client,
            "homeassistant",
            "turn_on",
            {"entity_id": [ZIMMER_HA, "light.gibt_es_nicht", STUBE_HA, KAFFEE_SCHALTER]},
        )
        dauer = time.monotonic() - start
        # Innerhalb der Gesamtfrist - nicht erst, wenn das Gerät sich meldet.
        assert dauer < routen.GESAMTFRIST + 1.0
        # Die Reihenfolge der Fehler ist die des Aufrufs: Die Brücke zeigt
        # den ersten.
        assert antwort == {
            "ok": False,
            "ausgefuehrt": 2,
            "fehler": [
                {"entity_id": ZIMMER_HA, "message": routen.SATZ_NOCH_NICHT},
                {"entity_id": "light.gibt_es_nicht", "message": antwort["fehler"][1]["message"]},
            ],
        }
        assert routen.SATZ_NOCH_NICHT == "Antwortet noch nicht - der Hub versucht es weiter."
        assert zustand_im_hub(hub, STUBE)["state"] == "on"
        assert zustand_im_hub(hub, KAFFEE)["state"] == "on"
        assert zustand_im_hub(hub, ZIMMER)["state"] == "off"
        # Nichts abgebrochen: Antwortet das Gerät doch noch, geht der Befehl durch.
        client.portal.call(frei.set)
        assert warten_bis(lambda: zustand_im_hub(hub, ZIMMER)["state"] == "on")
        # Und was daraus wurde, steht im Log - wer die Meldung «antwortet
        # noch nicht» las, kann nachlesen, dass es doch noch ging.
        assert warten_bis(lambda: "ereignis=spaet_fertig" in caplog.text)
    assert ZIMMER_HA in caplog.text
    assert [k for k, _ in angekommen].count(ZIMMER) == 1


def test_wer_antwortet_wird_wie_bisher_der_reihe_nach_bedient(haus, monkeypatch):
    """Die Geduld ändert nichts am Normalfall: Antwortet ein Gerät, kommt
    erst dann das nächste - eine Hue-Bridge soll nicht dreissig Befehle auf
    einmal bekommen."""
    hub, client = haus
    befehle = mitschreiben(hub, monkeypatch)
    antwort = dienst(
        client, "homeassistant", "turn_on", {"entity_id": [ZIMMER_HA, STUBE_HA, KAFFEE_SCHALTER]}
    )
    assert antwort == {"ok": True, "ausgefuehrt": 3, "fehler": []}
    assert befehle == [(ZIMMER, "turn_on"), (STUBE, "turn_on"), (KAFFEE, "turn_on")]


def test_die_schritte_eines_geraets_bleiben_in_ihrer_reihenfolge_auch_wenn_es_haengt(
    haus, monkeypatch
):
    """Erst einschalten, dann die Farbe: Hängt das Einschalten, geht der
    zweite Schritt nicht schon vorweg hinaus - und kommt nach der Antwort."""
    hub, client = haus
    monkeypatch.setattr(routen, "GEDULD", 0.05)
    monkeypatch.setattr(routen, "GESAMTFRIST", 0.3)
    frei, angekommen = haengen_lassen(hub, monkeypatch, STUBE)
    antwort = dienst(client, "light", "turn_on", {"entity_id": STUBE_HA, "rgb_color": [255, 0, 0]})
    assert [f["entity_id"] for f in antwort["fehler"]] == [STUBE_HA]
    assert angekommen == [(STUBE, "turn_on")]
    client.portal.call(frei.set)
    assert warten_bis(lambda: zustand_im_hub(hub, STUBE).get("color") == "#ff0000")
    assert angekommen == [(STUBE, "turn_on"), (STUBE, "set_color")]


def test_ist_die_gesamtfrist_um_gehen_die_uebrigen_geraete_der_reihe_nach_hinaus(haus, monkeypatch):
    """Wer nicht mehr wartet, schickt trotzdem nicht alles auf einmal: Ein
    grosses «Alles aus» mit lauter antwortenden Geräten, das die Frist
    sprengt, liesse den Rest sonst gleichzeitig auf die Bridge treffen -
    das tut kein anderer Weg im Hub."""
    hub, client = haus
    monkeypatch.setattr(routen, "GEDULD", 0.3)
    monkeypatch.setattr(routen, "GESAMTFRIST", 0.05)
    frei, angekommen = haengen_lassen(hub, monkeypatch, ZIMMER, STUBE)
    antwort = dienst(
        client, "homeassistant", "turn_on", {"entity_id": [ZIMMER_HA, STUBE_HA, KAFFEE_SCHALTER]}
    )
    assert antwort["ausgefuehrt"] == 0
    assert [f["entity_id"] for f in antwort["fehler"]] == [ZIMMER_HA, STUBE_HA, KAFFEE_SCHALTER]
    assert {f["message"] for f in antwort["fehler"]} == {routen.SATZ_NOCH_NICHT}
    # Das zweite Gerät ist unterwegs und hängt - das dritte wartet auf es.
    assert warten_bis(lambda: (STUBE, "turn_on") in angekommen)
    assert (KAFFEE, "turn_on") not in angekommen
    client.portal.call(frei.set)
    assert warten_bis(lambda: zustand_im_hub(hub, KAFFEE)["state"] == "on")
    assert [k for k, _ in angekommen] == [ZIMMER, STUBE, KAFFEE]


def test_ein_geraet_das_nicht_antwortet_wird_nicht_abgebrochen_und_haelt_den_hub_nicht_auf(
    haus, monkeypatch
):
    """Eine Aufgabe, auf die niemand mehr wartet, geht nicht verloren (kein
    «Task was destroyed but it is pending») und bleibt nicht liegen."""
    hub, client = haus
    monkeypatch.setattr(routen, "GEDULD", 0.02)
    monkeypatch.setattr(routen, "GESAMTFRIST", 0.1)
    frei, _ = haengen_lassen(hub, monkeypatch, ZIMMER)
    dienst(client, "light", "turn_on", {"entity_id": ZIMMER_HA})
    # Der Hub antwortet weiter - auch auf anderen Wegen.
    assert stand(client)["states"][STUBE_HA]
    client.portal.call(frei.set)
    assert warten_bis(lambda: zustand_im_hub(hub, ZIMMER)["state"] == "on")
    # Nach dem Zu-Ende-Laufen hält der Hub keine Aufgabe mehr fest.
    assert warten_bis(
        lambda: not [t for t in client.portal.call(asyncio.all_tasks) if "ein_geraet" in repr(t)]
    )


def test_eine_abgelaufene_anmeldung_beendet_den_aufruf_auch_wenn_ein_geraet_noch_haengt(
    haus, monkeypatch
):
    """401 gilt für die ganze Anfrage, nicht für ein Gerät: Wer unterwegs
    abgemeldet wird, bekommt die Absage - nicht erst, wenn das hängende
    Gerät sich meldet."""
    hub, client = haus
    monkeypatch.setattr(routen, "GEDULD", 0.05)
    monkeypatch.setattr(routen, "GESAMTFRIST", 0.5)
    frei, _ = haengen_lassen(hub, monkeypatch, ZIMMER, hoechstens=2.5)
    echt = hub.integrations.dispatch_command
    livia = hub.users.by_name("Livia")

    async def abmelden_und_haengen(entity_id, command, data=None):
        if entity_id == ZIMMER:
            livia.enabled = False
        return await echt(entity_id, command, data)

    monkeypatch.setattr(hub.integrations, "dispatch_command", abmelden_und_haengen)
    start = time.monotonic()
    antwort = client.post(
        "/api/haus3d/dienst",
        json={"domain": "light", "service": "turn_on", "data": {"entity_id": [ZIMMER_HA, STUBE_HA]}},
        headers=auth(BEWOHNER),
    )
    assert antwort.status_code == 401
    assert time.monotonic() - start < 2.0
    client.portal.call(frei.set)


def test_tausende_unbekannte_kennungen_ergeben_eine_absage_und_eine_logzeile(haus, caplog):
    """Ein angemeldeter Nicht-Gast - auch ein Kind - konnte mit 11 000
    erfundenen Kennungen (58 kB) 11 000 Logzeilen, 700 kB Antwort und rund
    200 Millisekunden Stillstand der Ereignisschleife bestellen. Die Zeile
    je abgelehntem Gerät bleibt (ein Tipp auf ein Schloss soll
    nachzulesen sein) - aber ein Aufruf nennt nicht mehr Geräte, als ein
    Haus hat."""
    _, client = haus
    # Kurze Kennungen und ohne Leerzeichen dazwischen: nur so passen
    # zehntausend unter die 64 KiB, die ein Dienstaufruf haben darf.
    zeichen = itertools.product(string.ascii_letters + string.digits, repeat=3)
    kennungen = ["".join(kurz) for kurz in itertools.islice(zeichen, 10_000)]
    koerper = json.dumps(
        {"domain": "light", "service": "turn_on", "data": {"entity_id": kennungen}},
        separators=(",", ":"),
    )
    assert len(koerper) < routen.MAX_DIENST
    with caplog.at_level("INFO", logger=routen.log.name):
        gesendet = client.post("/api/haus3d/dienst", content=koerper, headers=auth(KIND))
    assert gesendet.status_code == 200, gesendet.text
    antwort = gesendet.json()
    assert antwort["ok"] is False and antwort["ausgefuehrt"] == 0
    assert len(antwort["fehler"]) == 1
    assert str(haus3d.MAX_ZIELE) in antwort["fehler"][0]["message"]
    zeilen = [z for z in caplog.records if "ereignis=abgelehnt" in z.getMessage()]
    assert len(zeilen) == 1


def test_unter_der_grenze_bekommt_jede_unbekannte_kennung_ihre_eigene_absage(haus, caplog):
    _, client = haus
    kennungen = [f"a.{n}" for n in range(300)]
    with caplog.at_level("INFO", logger=routen.log.name):
        antwort = dienst(client, "light", "turn_on", {"entity_id": kennungen}, KIND)
    assert [f["entity_id"] for f in antwort["fehler"]] == kennungen
    assert len([z for z in caplog.records if "ereignis=abgelehnt" in z.getMessage()]) == 300


def test_ein_unbekannter_dienst_wird_ein_satz(haus):
    _, client = haus
    antwort = dienst(client, "light", "explode", {"entity_id": STUBE_HA})
    assert antwort["ok"] is False and antwort["ausgefuehrt"] == 0
    assert antwort["fehler"][0]["entity_id"] == STUBE_HA
    assert antwort["fehler"][0]["message"]
    kaputt = client.post(
        "/api/haus3d/dienst", content=b"kein json", headers={**auth(), "Content-Length": "9"}
    )
    assert kaputt.status_code == 200 and kaputt.json()["ok"] is False


def test_ein_zu_grosser_dienstaufruf_wird_nicht_gelesen(haus):
    _, client = haus
    antwort = client.post("/api/haus3d/dienst", content=b" " * (routen.MAX_DIENST + 1), headers=auth())
    assert antwort.status_code == 413


@pytest.mark.parametrize(
    ("domain", "service"),
    [("lock", "unlock"), ("lock", "open"), ("homeassistant", "turn_on"), ("homeassistant", "toggle")],
)
def test_ein_schloss_schaltet_das_3d_haus_nicht(haus, monkeypatch, domain, service):
    """Entscheid 5: Ein versehentlicher Tipp in einer 3D-Ansicht soll keine
    Haustür öffnen - auch nicht für den Besitzer."""
    hub, client = haus
    befehle = mitschreiben(hub, monkeypatch)
    antwort = dienst(client, domain, service, {"entity_id": TUER_HA})
    assert antwort == {
        "ok": False,
        "ausgefuehrt": 0,
        "fehler": [{"entity_id": TUER_HA, "message": haus3d.SATZ_SCHLOSS}],
    }
    assert befehle == []
    assert zustand_im_hub(hub, TUER)["state"] == "locked"
    assert hub.audit.entries(entity_id=TUER) == []


def test_die_alarmanlage_schaltet_das_3d_haus_nicht(haus, monkeypatch):
    hub, client = haus
    befehle = mitschreiben(hub, monkeypatch)
    vorher = dict(zustand_im_hub(hub, "alarm.anlage"))
    for service in ("alarm_disarm", "alarm_arm_away"):
        antwort = dienst(client, "alarm_control_panel", service, {"entity_id": ANLAGE_HA})
        assert antwort["ok"] is False
        assert antwort["fehler"] == [{"entity_id": ANLAGE_HA, "message": haus3d.SATZ_SCHLOSS}]
    assert befehle == []
    assert zustand_im_hub(hub, "alarm.anlage") == vorher


def test_alles_aus_laesst_das_schloss_in_ruhe_und_schaltet_den_rest(haus, monkeypatch):
    hub, client = haus
    dienst(client, "light", "turn_on", {"entity_id": STUBE_HA})
    befehle = mitschreiben(hub, monkeypatch)
    antwort = dienst(client, "homeassistant", "turn_off", {"entity_id": [STUBE_HA, TUER_HA]})
    assert antwort["ausgefuehrt"] == 1
    assert antwort["fehler"] == [{"entity_id": TUER_HA, "message": haus3d.SATZ_SCHLOSS}]
    assert befehle == [(STUBE, "turn_off")]
    assert zustand_im_hub(hub, TUER)["state"] == "locked"


def test_ein_kind_schaltet_nichts_ausserhalb_seiner_raeume(haus, monkeypatch):
    hub, client = haus
    befehle = mitschreiben(hub, monkeypatch)
    antwort = dienst(client, "light", "turn_on", {"entity_id": STUBE_HA}, KIND_ZIMMER)
    assert antwort["ok"] is False and antwort["ausgefuehrt"] == 0
    assert antwort["fehler"][0]["entity_id"] == STUBE_HA
    assert zustand_im_hub(hub, STUBE)["state"] == "off"
    assert befehle == []
    # Das eigene Zimmer geht.
    assert dienst(client, "light", "turn_on", {"entity_id": ZIMMER_HA}, KIND_ZIMMER)["ok"]
    assert zustand_im_hub(hub, ZIMMER)["state"] == "on"
    assert befehle == [(ZIMMER, "turn_on")]


def test_ein_kind_kommt_auch_ueber_eine_szene_nicht_ins_wohnzimmer(haus, monkeypatch):
    """Die Szenenroute des Hubs prüft keine Raumschranke - deshalb kommt
    die Szene für dieses Kind gar nicht erst ins Haus."""
    hub, client = haus
    befehle = mitschreiben(hub, monkeypatch)
    assert KINO not in stand(client, KIND_ZIMMER)["states"]
    antwort = dienst(client, "scene", "turn_on", {"entity_id": KINO}, KIND_ZIMMER)
    assert antwort["ok"] is False and antwort["ausgefuehrt"] == 0
    assert befehle == []
    assert zustand_im_hub(hub, STUBE)["state"] == "off"


def test_eine_szene_des_hubs_laesst_sich_ausloesen(haus, monkeypatch):
    hub, client = haus
    befehle = mitschreiben(hub, monkeypatch)
    assert KINO in stand(client)["states"]
    assert dienst(client, "scene", "turn_on", {"entity_id": KINO}) == {
        "ok": True,
        "ausgefuehrt": 1,
        "fehler": [],
    }
    assert befehle == [(STUBE, "turn_on")]
    assert zustand_im_hub(hub, STUBE)["state"] == "on"


def test_eine_szene_mit_schloss_steht_nicht_im_haus_und_laeuft_nicht(haus, monkeypatch):
    """Sonst öffnete ein Tipp auf «Gehen» die Haustür - am Riegel für das
    einzelne Schloss vorbei."""
    hub, client = haus
    befehle = mitschreiben(hub, monkeypatch)
    ausgeloest = []
    monkeypatch.setattr(hub.scenes, "activate", lambda *a: ausgeloest.append(a))
    for token in (BESITZER, BEWOHNER, KIND):
        haus_ = stand(client, token)
        assert GEHEN not in haus_["states"] and GEHEN not in haus_["entities"]
        for domain in ("scene", "homeassistant"):
            antwort = dienst(client, domain, "turn_on", {"entity_id": GEHEN}, token)
            assert antwort == {
                "ok": False,
                "ausgefuehrt": 0,
                "fehler": [{"entity_id": GEHEN, "message": haus3d.SATZ_SCHLOSS}],
            }
    assert befehle == [] and ausgeloest == []
    assert zustand_im_hub(hub, TUER)["state"] == "locked"
    assert zustand_im_hub(hub, STUBE)["state"] == "off"


def test_ein_probierkonto_schaltet_nichts_auch_nicht_ueber_eine_szene(haus, monkeypatch, caplog):
    """Punkt 665: Der Befehl kommt an und geht nirgends hin. Die
    Szenenroute des Hubs kennt das Probierkonto nicht und schaltete
    wirklich - also ruft das 3D-Haus sie für ein solches Konto nicht."""
    hub, client = haus
    befehle = mitschreiben(hub, monkeypatch)
    ausgeloest = []
    echt = hub.scenes.activate

    async def szenenspion(scene_id):
        ausgeloest.append(scene_id)
        return await echt(scene_id)

    monkeypatch.setattr(hub.scenes, "activate", szenenspion)
    assert dienst(client, "light", "turn_on", {"entity_id": STUBE_HA}, PROBE) == {
        "ok": True,
        "ausgefuehrt": 1,
        "fehler": [],
    }
    assert hub.audit.entries(entity_id=STUBE)[0]["command"] == "turn_on (Testmodus)"
    assert KINO in stand(client, PROBE)["states"]
    with caplog.at_level("INFO", logger=routen.log.name):
        assert dienst(client, "scene", "turn_on", {"entity_id": KINO}, PROBE) == {
            "ok": True,
            "ausgefuehrt": 1,
            "fehler": [],
        }
    assert any("ereignis=szene_testmodus" in zeile.getMessage() for zeile in caplog.records)
    assert befehle == [] and ausgeloest == []
    assert zustand_im_hub(hub, STUBE)["state"] == "off"
    # Die Gegenprobe: Für den Besitzer läuft dieselbe Szene.
    assert dienst(client, "scene", "turn_on", {"entity_id": KINO})["ok"]
    assert ausgeloest == ["kino"] and befehle == [(STUBE, "turn_on")]


def test_geschaltet_wird_durch_die_befehlsroute_mit_derselben_anfrage(haus, monkeypatch):
    """Kein eigener Befehlsweg: Das 3D-Haus reicht den Befehl samt der
    Anfrage an die Routen-Funktion hinter der Kachel. Was sie ablehnt,
    lehnt auch das 3D-Haus ab - mit ihrem Satz."""
    hub, client = haus
    befehle = mitschreiben(hub, monkeypatch)
    route = next(
        r for r in client.app.routes if getattr(r, "path", "") == "/api/entities/{entity_id}/command"
    )
    gesehen = []

    async def tuersteher(entity_id, body, request):
        gesehen.append(
            (entity_id, body.command, body.data, request.url.path, request.headers["authorization"])
        )
        raise HTTPException(status_code=403, detail="Heute nicht.")

    monkeypatch.setattr(route, "endpoint", tuersteher)
    antwort = dienst(
        client, "light", "turn_on", {"entity_id": STUBE_HA, "brightness_pct": 40}, BEWOHNER
    )
    assert gesehen == [
        (STUBE, "set_brightness", {"brightness": 40}, "/api/haus3d/dienst", f"Bearer {BEWOHNER}")
    ]
    assert antwort == {
        "ok": False,
        "ausgefuehrt": 0,
        "fehler": [{"entity_id": STUBE_HA, "message": "Heute nicht."}],
    }
    assert befehle == []


def test_das_routenmodul_greift_nicht_an_den_rechten_vorbei():
    """Weder ein direkter Griff an die Integrationen noch eine eigene
    Auflösung des Tokens: Beides hinge irgendwann hinter dem Original
    zurück - und dann gälte im 3D-Haus eine Sperre nicht mehr."""
    quelle = inspect.getsource(routen)
    for wort in ("dispatch_command", "by_token", "sessions.identity", "scenes.activate"):
        assert wort not in quelle, wort


def test_das_umbenennen_eines_raums_merkt_das_3d_haus_vor(haus, tmp_path):
    """Der Plan führt je Raum den Bereich, und der heisst nach dem Zimmer.
    Ohne diese Meldung zöge ein umbenannter Raum im 3D-Haus nie um."""
    hub, client = haus
    assert ruf(client, "building/save", building=plan(STUBE_HA), base_revision=0)["ok"]
    antwort = client.post(
        "/api/rooms/Wohnzimmer/umbenennen", json={"name": "Stube"}, headers=auth()
    )
    assert antwort.status_code == 200, antwort.text
    buch = json.loads((tmp_path / "haus3d" / "kennungen.json").read_text("utf-8"))
    assert buch["raeume_offen"] == {"Wohnzimmer": "Stube"}
    # Nur vorgemerkt: Der laufende Hub führt den Raum unter dem alten Namen.
    assert hub.haus3d.stand_plan()["revision"] == 1


def test_scheitert_das_vormerken_bleibt_der_raum_trotzdem_umbenannt(haus, monkeypatch):
    hub, client = haus

    async def kaputt(alt, neu):
        raise haus3dplan.PlanFehler("write_failed", "Die Platte nimmt nichts an.")

    monkeypatch.setattr(hub.haus3d, "raum_umbenannt", kaputt)
    antwort = client.post(
        "/api/rooms/Wohnzimmer/umbenennen", json={"name": "Stube"}, headers=auth()
    )
    assert antwort.status_code == 200
    assert antwort.json()["ok"] is True


# ── Die Leitung ─────────────────────────────────────────────────────────


def test_ohne_anmeldung_schliesst_die_leitung(haus, monkeypatch):
    """Die erste Nachricht ist die Anmeldung - alles andere ist keine. Und
    ein Token in der Adresse zählt nicht (Entscheid 8)."""
    _, client = haus
    for erste in ({"type": "ping"}, {"token": BESITZER}, ["anmelden", BESITZER], "anmelden"):
        ende = abgewiesen(client, erste)
        assert (ende.code, ende.reason) == (1008, "Anmeldung unlesbar")
    zu_lang = {"type": "anmelden", "token": BESITZER, "fuellung": "x" * 5000}
    assert abgewiesen(client, zu_lang).code == 1008
    # Mit dem Token in der Adresse statt in der Nachricht: nicht angemeldet.
    mit_adresse = f"/api/haus3d/ws?token={BESITZER}"
    assert abgewiesen(client, {"type": "ping"}, mit_adresse).code == 1008
    assert abgewiesen(client, {"type": "anmelden"}, mit_adresse).code == 4401
    assert abgewiesen(client, {"type": "anmelden", "token": ""}, mit_adresse).code == 4401


def test_wer_nichts_sagt_haelt_die_leitung_nicht_offen(haus, monkeypatch):
    _, client = haus
    monkeypatch.setattr(routen, "ANMELDEFRIST", 0.05)
    with client.websocket_connect("/api/haus3d/ws") as ws:
        # Der Wecker nur, damit der Test rot wird statt zu hängen, falls
        # die Frist nicht greift: Dann schliesst der «ping» die Leitung -
        # mit einem anderen Grund.
        wecker = threading.Timer(5, ws.send_json, [{"type": "ping"}])
        wecker.start()
        try:
            ende = zu_mit(ws)
        finally:
            wecker.cancel()
    assert (ende.code, ende.reason) == (1008, "Anmeldung fehlt")


def test_ein_falsches_token_schliesst_mit_4401_und_fuettert_die_bremse(haus):
    _, client = haus
    for nummer in range(10):
        ende = abgewiesen(client, {"type": "anmelden", "token": f"falsch{nummer}"})
        assert (ende.code, ende.reason) == (4401, "Ungültiges Token")
    # Jetzt ist die Adresse draussen, auch mit dem richtigen Token.
    ende = abgewiesen(client, {"type": "anmelden", "token": BESITZER})
    assert ende.code == 4429
    assert int(ende.reason) > 0
    assert client.get("/api/haus3d/stand", headers=auth()).status_code == 429


def test_wer_erst_viele_leitungen_oeffnet_und_dann_raet_kommt_nicht_an_der_bremse_vorbei(haus):
    """Zwischen Annehmen und erster Nachricht liegen bis zu zehn Sekunden.

    Wer zwölf Leitungen öffnet, **bevor** der erste Fehlversuch gezählt
    ist, sah die Sperre nur beim Öffnen - und danach nie wieder. Jede
    Leitung wertete ihr Token aus, das richtige an zwölfter Stelle kam
    durch. Gilt die Grenze von zehn, gilt sie auch für Leitungen, die
    schon offen stehen.
    """
    _, client = haus
    with contextlib.ExitStack() as offen:
        leitungen = [
            offen.enter_context(client.websocket_connect("/api/haus3d/ws")) for _ in range(12)
        ]
        enden = []
        for nummer, ws in enumerate(leitungen[:11]):
            ws.send_json({"type": "anmelden", "token": f"falsch{nummer}"})
            enden.append(zu_mit(ws))
        # Das richtige Token, auf der längst offenen zwölften Leitung.
        leitungen[11].send_json({"type": "anmelden", "token": BESITZER})
        richtig = zu_mit(leitungen[11])
    assert [e.code for e in enden] == [4401] * 10 + [4429]
    assert int(enden[10].reason) > 0
    assert (richtig.code, int(richtig.reason) > 0) == (4429, True)
    assert client.get("/api/haus3d/stand", headers=auth()).status_code == 429


def test_eine_verstuemmelte_anmeldung_ist_kein_rateversuch(haus):
    _, client = haus
    for _ in range(12):
        assert abgewiesen(client, {"type": "ping"}).code == 1008
    with leitung(client) as (_, erster):
        assert erster["user"]["name"] == "Stefan"


def test_ein_gast_wird_an_der_leitung_mit_4404_und_einem_satz_abgewiesen(haus):
    _, client = haus
    ende = abgewiesen(client, {"type": "anmelden", "token": GAST})
    assert (ende.code, ende.reason) == (4404, "Das 3D-Haus ist für Gäste nicht freigegeben.")
    # Der Grund einer schliessenden Leitung fasst 123 Bytes.
    assert len(routen.SATZ_GAST.encode()) <= 123


def test_beim_offenen_zugang_gilt_das_leere_token(tmp_path):
    """Ein Hub ohne Benutzer und ohne Token: Die Brücke hat nichts zu
    schicken - und das ist dort der Schlüssel."""
    with laufend(tmp_path, users=[]) as (_, client):
        with leitung(client, "") as (_, erster):
            assert erster["user"] == {"name": "Offener Zugang", "is_admin": True}


def test_nach_der_anmeldung_kommt_der_stand_wie_ueber_http(haus):
    _, client = haus
    with leitung(client, KIND_ZIMMER) as (_, erster):
        ueber_http = stand(client, KIND_ZIMMER)
        assert set(erster) == {"type", *ueber_http}
        assert set(erster["states"]) == set(ueber_http["states"]) == {ZIMMER_HA, "sun.sun"}
        for feld in ("entities", "devices", "areas", "user", "config", "plan", "fassung"):
            assert erster[feld] == ueber_http[feld], feld
        assert erster["states"][ZIMMER_HA] == ueber_http["states"][ZIMMER_HA]


def test_ein_zustandswechsel_kommt_in_ha_form(haus):
    hub, client = haus
    with leitung(client) as (ws, _):
        assert dienst(client, "light", "turn_on", {"entity_id": STUBE_HA})["ok"]
        gekommen = bis_pong(ws)
    assert len(gekommen) == 1
    nachricht = gekommen[0]
    assert nachricht["type"] == "zustand"
    assert nachricht["entity_id"] == STUBE_HA
    assert nachricht["state"]["entity_id"] == STUBE_HA
    assert nachricht["state"]["state"] == "on"
    assert nachricht["state"]["attributes"]["friendly_name"] == "Licht Wohnzimmer"
    # Verzeichnis und Gerät haben sich nicht geändert: «unverändert».
    assert nachricht["eintrag"] is None and nachricht["geraet"] is None
    assert STUBE not in json.dumps(nachricht)


def test_was_sich_in_ha_form_nicht_aendert_geht_nicht_hinaus(haus):
    """Der Hub meldet auch, was die Oberfläche nichts angeht (Funkstärke,
    eine zweite Meldung desselben Zustands)."""
    hub, client = haus
    with leitung(client) as (ws, _):
        client.portal.call(hub.registry.update_state, STUBE, {"linkquality": 77})
        client.portal.call(
            hub.bus.publish,
            "state_changed",
            {"entity_id": ZIMMER, "entity": hub.registry.get(ZIMMER).as_dict()},
        )
        assert bis_pong(ws) == []


def test_ein_entferntes_geraet_kommt_als_null_fuer_jede_seiner_kennungen(haus):
    """entity_removed nennt nur die Hub-Kennung - die Leitung weiss, was
    sie daraus gemacht hatte, auch den Feuchtefühler am Thermometer."""
    hub, client = haus
    with leitung(client) as (ws, erster):
        geraet = erster["entities"]["sensor.demo_temp_livingroom"]["device_id"]
        kennungen = {k for k, e in erster["entities"].items() if e["device_id"] == geraet}
        assert len(kennungen) == 2
        client.portal.call(hub.registry.remove, "demo.temp_livingroom")
        gekommen = bis_pong(ws)
    assert {n["entity_id"] for n in gekommen} == kennungen
    for nachricht in gekommen:
        assert nachricht == {
            "type": "zustand",
            "entity_id": nachricht["entity_id"],
            "state": None,
            "eintrag": None,
            "geraet": None,
        }


def test_ein_geraet_das_unsichtbar_wird_verschwindet_und_kommt_wieder(haus):
    """Kein Ereignis sagt «für dieses Kind nicht mehr»: Das Gerät zieht
    bloss um. Bliebe es stehen, zeigte das Bild weiter seinen Zustand."""
    hub, client = haus
    with leitung(client, KIND_ZIMMER) as (ws, erster):
        assert ZIMMER_HA in erster["states"]
        client.portal.call(hub.set_entity_room, ZIMMER, "Wohnzimmer")
        weg = bis_pong(ws)
        assert [(n["entity_id"], n["state"]) for n in weg] == [(ZIMMER_HA, None)]
        client.portal.call(hub.set_entity_room, STUBE, "Kinderzimmer")
        da = bis_pong(ws)
    assert [n["entity_id"] for n in da] == [STUBE_HA]
    assert da[0]["state"]["state"] == "off"
    # Neu für die Oberfläche: mit Verzeichniseintrag und Gerät.
    assert da[0]["eintrag"]["entity_id"] == STUBE_HA
    assert da[0]["geraet"]["id"] == da[0]["eintrag"]["device_id"]


def test_nach_einem_artwechsel_geht_erst_die_alte_kennung_dann_kommt_die_neue(haus):
    """«Was ist das?» macht aus der Steckdose ein Licht - mit neuer
    Kennung. Die alte bliebe sonst als Geist im Bild stehen."""
    hub, client = haus
    assert ruf(client, "building/save", building=plan(KAFFEE_SCHALTER), base_revision=0)["ok"]

    async def umstellen():
        await hub.set_entity_meta(KAFFEE, device_art="licht")
        await hub.haus3d.abwarten()

    with leitung(client) as (ws, erster):
        assert KAFFEE_SCHALTER in erster["states"] and KAFFEE_LICHT not in erster["states"]
        client.portal.call(umstellen)
        gekommen = bis_pong(ws)
    zustaende = [n for n in gekommen if n["type"] == "zustand"]
    assert [(n["entity_id"], n["state"] is None) for n in zustaende] == [
        (KAFFEE_SCHALTER, True),
        (KAFFEE_LICHT, False),
    ]
    assert zustaende[1]["eintrag"]["entity_id"] == KAFFEE_LICHT
    assert zustaende[1]["geraet"]["id"] == zustaende[1]["eintrag"]["device_id"]
    # Der Plan ist nachgezogen - die Oberfläche lädt ihn neu.
    assert {"type": "plan", "plan": "main", "revision": 2} in gekommen
    assert ruf(client, "building/get")["result"]["building"] == plan(KAFFEE_LICHT)


def test_ein_neuer_raum_kommt_als_bereich_vor_dem_geraet_das_darin_steht(haus):
    """Für Räume gibt es kein Ereignis: Ein Raum entsteht, indem ihm ein
    Gerät zugewiesen wird."""
    hub, client = haus
    with leitung(client) as (ws, erster):
        assert "Küche" not in {b["name"] for b in erster["areas"].values()}
        client.portal.call(hub.set_entity_room, KAFFEE, "Küche")
        gekommen = bis_pong(ws)
    assert [n["type"] for n in gekommen] == ["bereiche", "zustand"]
    kueche = next(k for k, b in gekommen[0]["areas"].items() if b["name"] == "Küche")
    assert set(erster["areas"]) < set(gekommen[0]["areas"])
    assert gekommen[1]["entity_id"] == KAFFEE_SCHALTER
    assert gekommen[1]["eintrag"]["area_id"] == kueche
    assert gekommen[1]["geraet"]["area_id"] == kueche


def test_nach_dem_speichern_erfaehrt_jede_offene_leitung_die_neue_revision(haus):
    _, client = haus
    with leitung(client) as (ws, _), leitung(client, KIND) as (ws_kind, _):
        assert ruf(client, "building/save", building=plan(STUBE_HA), base_revision=0)["ok"]
        assert bis_pong(ws) == [{"type": "plan", "plan": "main", "revision": 1}]
        assert bis_pong(ws_kind) == [{"type": "plan", "plan": "main", "revision": 1}]


def test_auf_ping_kommt_pong_und_unsinn_stoert_die_leitung_nicht(haus):
    _, client = haus
    with leitung(client) as (ws, _):
        ws.send_text("kein json")
        ws.send_bytes(b"\x00\x01")
        ws.send_json({"type": "command", "entity_id": STUBE, "command": "turn_on"})
        assert bis_pong(ws) == []
        assert bis_pong(ws) == []


def test_die_leitung_schaltet_nichts(haus, monkeypatch):
    """Der Befehlsweg von /ws ist hier nicht nachgebaut: Geschaltet wird
    über /api/haus3d/dienst, wo die Rechte geprüft werden."""
    hub, client = haus
    befehle = mitschreiben(hub, monkeypatch)
    with leitung(client) as (ws, _):
        ws.send_json({"type": "command", "entity_id": STUBE, "command": "turn_on"})
        ws.send_json({"type": "dienst", "domain": "lock", "service": "unlock"})
        bis_pong(ws)
    assert befehle == []


def test_im_takt_kommen_die_sonne_und_neue_szenen(haus, monkeypatch):
    """Für beides gibt es kein Ereignis im Hub."""
    hub, client = haus
    monkeypatch.setattr(routen, "TAKT", 0.03)
    neu = {
        "id": "lesen",
        "name": "Lesen",
        "actions": [{"entity_id": ZIMMER, "command": "turn_on"}],
    }
    with leitung(client) as (ws, erster):
        assert "scene.szene_lesen" not in erster["states"]
        nachricht = naechste_zu(ws, "sun.sun")
        assert nachricht["state"]["state"] in ("above_horizon", "below_horizon")
        assert nachricht["eintrag"] is None and nachricht["geraet"] is None
        client.portal.call(hub.scenes.load, [*SCENES, neu], None)
        nachricht = naechste_zu(ws, "scene.szene_lesen")
        assert nachricht["state"]["attributes"]["friendly_name"] == "Lesen"
        assert nachricht["eintrag"]["entity_id"] == "scene.szene_lesen"
        client.portal.call(hub.scenes.load, SCENES, None)
        assert naechste_zu(ws, "scene.szene_lesen")["state"] is None


@pytest.mark.parametrize(
    ("aenderung", "code"), [({"enabled": False}, 4401), ({"role": "gast"}, 4404)]
)
def test_wer_den_zutritt_verliert_verliert_auch_die_offene_leitung(haus, monkeypatch, aenderung, code):
    """Eine offene Leitung fragte sonst nie wieder, wer sie ist: gesperrt
    oder zum Gast gemacht, liefe das Bild einfach weiter."""
    hub, client = haus
    monkeypatch.setattr(routen, "TAKT", 0.03)
    with leitung(client, BEWOHNER) as (ws, _):
        livia = hub.users.by_name("Livia")
        for feld, wert in aenderung.items():
            setattr(livia, feld, wert)
        assert zu_mit(ws, angemeldet=True).code == code


def test_im_takt_verschwindet_was_der_benutzer_nicht_mehr_sehen_darf(haus, monkeypatch):
    """Bekommt ein Kind einen Raum weggenommen, meldet kein Gerät etwas."""
    hub, client = haus
    monkeypatch.setattr(routen, "TAKT", 0.03)
    with leitung(client, KIND) as (ws, erster):
        assert STUBE_HA in erster["states"]
        hub.users.by_name("Maja").rooms = ["Kinderzimmer"]
        assert naechste_zu(ws, STUBE_HA)["state"] is None


def test_laeuft_die_warteschlange_voll_schliesst_die_leitung(haus, monkeypatch):
    """Ein Browser, der nicht abnimmt, darf im Hub nichts ansammeln. Die
    Brücke verbindet neu und holt den ganzen Stand."""
    hub, client = haus
    monkeypatch.setattr(routen, "WARTESCHLANGE", 3)
    vorher = zuhoerer(hub)

    async def flut():
        # Ohne Atempause: Die Leitung kommt nicht zum Senden.
        for entity in hub.registry.all():
            await hub.bus.publish("state_changed", {"entity_id": entity.id, "entity": entity.as_dict()})

    with leitung(client) as (ws, _):
        assert zuhoerer(hub) == vorher + 1
        client.portal.call(flut)
        ende = zu_mit(ws, angemeldet=True)
    assert ende.code == 1013
    assert zuhoerer(hub) == vorher


def test_der_rueckruf_am_bus_wartet_auf_niemanden(haus):
    """Der Bus wartet jeden Zuhörer ab. Ein Rückruf, der auf einen
    hängenden Browser wartete, hielte jede Zustandsmeldung im Haus auf."""
    hub, client = haus
    with leitung(client):
        eigene = [
            rueckruf
            for typ in ("state_changed", "entity_added", "entity_removed", haus3ddienst.EREIGNIS)
            for rueckruf in hub.bus._listeners[typ]
            if rueckruf.__module__ == routen.__name__
        ]
        assert len(eigene) == 4
        for rueckruf in eigene:
            assert not inspect.iscoroutinefunction(rueckruf)
            assert rueckruf("state_changed", {"entity_id": STUBE}) is None


def test_eine_geschlossene_leitung_hoert_nicht_mehr_zu(haus):
    hub, client = haus
    vorher = zuhoerer(hub)
    with leitung(client), leitung(client, KIND):
        assert zuhoerer(hub) == vorher + 2
    assert zuhoerer(hub) == vorher
    assert not [
        r for r in hub.bus._listeners[haus3ddienst.EREIGNIS] if r.__module__ == routen.__name__
    ]


def test_ein_unerwarteter_fehler_in_der_leitung_steht_im_log_und_raeumt_auf(
    haus, monkeypatch, caplog
):
    """Auf die Aufgaben einer Leitung wartet niemand: Was in ihnen
    schiefgeht, darf weder still verschwinden noch den Zuhörer am Bus
    zurücklassen."""
    hub, client = haus
    vorher = zuhoerer(hub)

    def kaputt(_roh):
        raise ValueError("kaputt")

    with leitung(client) as (ws, _), caplog.at_level("WARNING", logger=routen.log.name):
        assert zuhoerer(hub) == vorher + 1
        monkeypatch.setattr(routen, "_objekt", kaputt)
        ws.send_json({"type": "ping"})
        frist = time.monotonic() + 5
        while zuhoerer(hub) != vorher and time.monotonic() < frist:
            time.sleep(0.02)
        assert zuhoerer(hub) == vorher
    assert "haus3d ereignis=leitung_gescheitert fehler=ValueError('kaputt')" in caplog.text


# ── Das Gedächtnis einer Leitung (rein) ─────────────────────────────────

START = datetime(2026, 1, 1, tzinfo=UTC)
LAMPE = {
    "id": "hue.stube", "kind": "light", "name": "Stube", "integration": "hue",
    "state": {"state": "off"}, "commands": ["turn_on", "turn_off"], "available": True,
    "room": "Wohnzimmer",
}
THERMO = {
    "id": "z2m.thermo", "kind": "sensor", "name": "Thermo", "integration": "z2m",
    "state": {"state": 21.5, "unit": "°C", "humidity": 40.0}, "commands": [], "available": True,
    "room": "Wohnzimmer",
}
SZENE = {"id": "abend", "name": "Abend", "actions": [{"entity_id": "hue.stube", "command": "turn_on"}]}


def gemerkt(geraete, szenen=()):
    """Ein Gedächtnis nach dem ersten Stand - wie die Leitung es füllt."""
    sonne = haus3d.sonne(START, *routen.STANDORT)
    haus_ = haus3d.stand(geraete, szenen, ["Wohnzimmer"], START, *routen.STANDORT, start=START)
    gedaechtnis = routen.Gedaechtnis()
    gedaechtnis.merken(list(geraete), list(szenen), haus_["areas"], sonne, START)
    return gedaechtnis, haus_, sonne


def test_das_gedaechtnis_haelt_genau_fest_was_im_stand_steht():
    """Auch bei zwei Geräten mit derselben Kennung - dann gilt das erste,
    im Stand wie im Gedächtnis."""
    doppelt = {**LAMPE, "name": "Zwilling"}
    gedaechtnis, haus_, _ = gemerkt([LAMPE, THERMO, doppelt], [SZENE])
    assert gedaechtnis.kennungen() == set(haus_["states"])
    assert len(haus_["states"]) == 5  # Lampe, Thermometer, Feuchte, Szene, Sonne


def test_ohne_aenderung_ist_nichts_faellig():
    gedaechtnis, _, sonne = gemerkt([LAMPE, THERMO], [SZENE])
    assert gedaechtnis.geraet("hue.stube", LAMPE, START) == []
    assert gedaechtnis.raeume(["Wohnzimmer"]) == []
    assert gedaechtnis.abgleich([LAMPE, THERMO], [SZENE], ["Wohnzimmer"], sonne, START) == []


def test_ein_neuer_name_reist_als_eintrag_und_geraet_mit_der_hauptentitaet():
    gedaechtnis, _, _ = gemerkt([THERMO])
    umbenannt = {**THERMO, "name": "Fühler"}
    faellig = gedaechtnis.geraet("z2m.thermo", umbenannt, START)
    haupt = next(n for n in faellig if n["entity_id"] == "sensor.z2m_thermo")
    assert haupt["eintrag"]["name"] == "Fühler"
    assert haupt["geraet"]["name"] == "Fühler"
    # Der Geräteeintrag geht einmal hinaus, nicht mit jedem Fühler.
    assert sum(1 for n in faellig if n["geraet"] is not None) == 1
    assert gedaechtnis.geraet("z2m.thermo", umbenannt, START) == []


def test_ein_raumwechsel_gleich_nach_dem_erscheinen_schickt_den_geraeteeintrag_nur_mit_der_hauptentitaet():
    """Das Gegenstück zur Brücke (test_haus3d_paket.py, «ein neuer
    Geräteeintrag überholt …»): Hier steht fest, was der Hub in dieser
    Folge sendet - der Geräteeintrag reist nur mit der Hauptentität, der
    Fühler trägt bloss seinen eigenen Eintrag. Die Brücke muss mit genau
    dieser Form zurechtkommen; ändert sich eine Seite, soll die andere
    mitgehen und nicht stillschweigend auseinanderlaufen."""
    ohne_raum = {**THERMO, "room": None}
    gedaechtnis, _, _ = gemerkt([LAMPE])
    kommt = gedaechtnis.geraet("z2m.thermo", ohne_raum, START)
    # Neu für die Oberfläche: Jeder Teil geht mit dem Geräteeintrag hinaus.
    assert len(kommt) == 2 and all(n["geraet"] is not None for n in kommt)
    assert {n["geraet"]["area_id"] for n in kommt} == {None}
    # Gleich danach bekommt es einen Raum.
    im_raum = gedaechtnis.geraet("z2m.thermo", THERMO, START)
    assert len(im_raum) == 2
    haupt = next(n for n in im_raum if n["entity_id"] == "sensor.z2m_thermo")
    fuehler = next(n for n in im_raum if n is not haupt)
    assert haupt["eintrag"]["area_id"] is not None
    assert haupt["geraet"]["area_id"] == haupt["eintrag"]["area_id"]
    assert fuehler["geraet"] is None
    assert fuehler["eintrag"]["area_id"] == haupt["eintrag"]["area_id"]


def test_ein_unsichtbares_geraet_raeumt_alle_seine_kennungen():
    gedaechtnis, haus_, _ = gemerkt([LAMPE, THERMO])
    faellig = gedaechtnis.geraet("z2m.thermo", None, START)
    assert {n["entity_id"] for n in faellig} == set(haus_["states"]) - {
        "light.hue_stube", "sun.sun",
    }
    assert all(n["state"] is None for n in faellig)
    assert gedaechtnis.geraet("z2m.thermo", None, START) == []


def test_der_abgleich_findet_szenen_die_kamen_und_gingen():
    gedaechtnis, _, sonne = gemerkt([LAMPE])
    gekommen = gedaechtnis.abgleich([LAMPE], [SZENE], ["Wohnzimmer"], sonne, START)
    assert [(n["entity_id"], n["eintrag"] is not None) for n in gekommen] == [
        ("scene.szene_abend", True)
    ]
    # Die Lampe wird unsichtbar: Sie geht - und die Szene mit ihr.
    gegangen = gedaechtnis.abgleich([], [SZENE], ["Wohnzimmer"], sonne, START)
    assert {(n["entity_id"], n["state"]) for n in gegangen} == {
        ("light.hue_stube", None),
        ("scene.szene_abend", None),
    }


def test_der_abgleich_meldet_die_sonne_nur_wenn_sie_sich_bewegt_hat():
    gedaechtnis, _, sonne = gemerkt([LAMPE])
    spaeter = haus3d.sonne(START + timedelta(minutes=5), *routen.STANDORT)
    faellig = gedaechtnis.abgleich([LAMPE], [], ["Wohnzimmer"], spaeter, START)
    assert faellig == [routen.meldung("sun.sun", spaeter)]
    assert gedaechtnis.abgleich([LAMPE], [], ["Wohnzimmer"], spaeter, START) == []


def test_nennt_ein_aufruf_genau_ein_geraet_steht_es_bei_der_absage():
    assert routen.einziges_ziel({"entity_id": "lock.tuer"}) == "lock.tuer"
    assert routen.einziges_ziel({"entity_id": ["lock.tuer"]}) == "lock.tuer"
    assert routen.einziges_ziel({"entity_id": ["a.b", "c.d"]}) == ""
    assert routen.einziges_ziel({"entity_id": [7]}) == ""
    assert routen.einziges_ziel(None) == ""


def test_die_fassung_kommt_aus_den_pruefsummen_des_pakets():
    """Eine Zahl, eine Stelle: Wer die Oberfläche erneuert, ändert nur
    die Prüfsummen."""
    angaben = json.loads((routen.ORDNER / "pruefsummen.json").read_text("utf-8"))
    assert routen._fassung() == angaben["fassung"]


def test_ohne_mitgeliefertes_paket_startet_der_hub_trotzdem(tmp_path, monkeypatch):
    """Ein Abbild ohne die Paketdaten soll das 3D-Haus kosten, nicht den Hub."""
    monkeypatch.setattr(routen, "ORDNER", tmp_path / "nichts")
    with laufend(tmp_path) as (_, client):
        assert client.get("/api/health").status_code == 200
        assert client.get("/haus3d/").status_code == 404
        assert client.get("/haus3d/bruecke.js").status_code == 404
        assert client.get("/haus3d/neonplan/neonplan3d.js").status_code == 404
        assert stand(client)["fassung"] == ""


# ── Übersetzung und Sperren: was die Prüfung gefunden hat ───────────────


def test_eine_gruppe_mit_der_alarmanlage_schaltet_die_anlage_aus_dem_3d_haus_nicht(
    tmp_path, monkeypatch
):
    """Entscheid 5 auch auf dem Umweg: Die Anlage führt «ein, aus,
    umschalten», und als Mitglied einer Leuchte ging sie mit jedem Dienst
    auf die Leuchte mit - und mit jeder Hub-Szene, die die Leuchte
    schaltet. Die Übersetzung sieht einer Leuchte ihre Mitglieder nicht
    an; gehalten wird es dort, wo weitergereicht wird
    (integrations/group.py)."""
    gruppe, gruppe_ha, weg = "group.gehen", "switch.group_gehen", "scene.szene_weg"
    with laufend(
        tmp_path,
        integrations=[
            {"integration": "demo"},
            {
                "integration": "group",
                "groups": [
                    {
                        "id": "gehen",
                        "name": "Gehen",
                        "kind": "switch",
                        "members": [KAFFEE, "alarm.anlage"],
                        "hide_members": False,
                    }
                ],
            },
        ],
        scenes=[
            {
                "id": "weg",
                "name": "Weg",
                # Ohne Umschalter: Der zweite Druck soll wieder ausschalten,
                # nicht den ersten zurücknehmen.
                "toggles": False,
                "actions": [{"entity_id": gruppe, "command": "turn_off"}],
            }
        ],
    ) as (hub, client):
        befehle = mitschreiben(hub, monkeypatch)

        def kachel(kennung: str, command: str, data: dict | None = None) -> None:
            """Der direkte Weg: die Befehlsroute der Kachel, als Besitzer."""
            antwort = client.post(
                f"/api/entities/{kennung}/command",
                json={"command": command, "data": data or {}},
                headers=auth(),
            )
            assert antwort.status_code == 200, antwort.text

        def anlage() -> tuple[str, str | None]:
            zustand = zustand_im_hub(hub, "alarm.anlage")
            return zustand["state"], zustand["mode"]

        assert gruppe_ha in stand(client)["states"]
        for token in (BESITZER, KIND):
            assert weg in stand(client, token)["states"]
            for domain, service, ziel in (
                ("switch", "turn_off", gruppe_ha),
                ("homeassistant", "toggle", gruppe_ha),
                ("scene", "turn_on", weg),
            ):
                kachel("alarm.anlage", "arm_night", {"force": True})
                kachel(KAFFEE, "turn_on")
                scharf = anlage()
                assert scharf[0] != "unscharf" and scharf[1] == "nacht"
                befehle.clear()
                assert dienst(client, domain, service, {"entity_id": ziel}, token) == {
                    "ok": True,
                    "ausgefuehrt": 1,
                    "fehler": [],
                }
                # Die Kaffeemaschine hat geschaltet, die Anlage hat nichts gehört.
                assert zustand_im_hub(hub, KAFFEE)["state"] == "off", (token, service)
                assert [b for b in befehle if b[0] == "alarm.anlage"] == []
                assert (KAFFEE, "turn_off") in befehle
                assert anlage() == scharf

        # Und in der anderen Richtung: Aus «unscharf» stellt ein «Ein» auf
        # die Leuchte nicht scharf. Entschärft wird über die Kachel - der
        # direkte Weg bleibt, wie er war.
        kachel("alarm.anlage", "disarm")
        assert anlage()[0] == "unscharf"
        kachel(KAFFEE, "turn_off")
        befehle.clear()
        assert dienst(client, "switch", "turn_on", {"entity_id": gruppe_ha}, KIND)["ok"]
        assert befehle == [(gruppe, "turn_on"), (KAFFEE, "turn_on")]
        assert anlage()[0] == "unscharf"
        assert zustand_im_hub(hub, KAFFEE)["state"] == "on"


def test_bei_doppelter_kennung_laeuft_aus_dem_3d_haus_nie_die_szene_mit_dem_schloss(
    tmp_path, monkeypatch
):
    """Zweimal dieselbe `id:` in der config.yaml: Der Hub führt die erste
    aus. Das 3D-Haus prüfte Szene für Szene, zeigte die harmlose zweite -
    auch dem Kind mit Raumschranke - und löste mit ihr die erste aus,
    samt Haustür und Wohnzimmer."""
    abend = "scene.szene_abend"
    mit_schloss = {
        "id": "abend",
        "name": "Abend (alt)",
        "actions": [
            {"entity_id": STUBE, "command": "turn_on"},
            {"entity_id": TUER, "command": "unlock"},
        ],
    }
    harmlos = {
        "id": "abend",
        "name": "Abend",
        "actions": [{"entity_id": ZIMMER, "command": "turn_on"}],
    }
    with laufend(tmp_path, scenes=[mit_schloss, harmlos]) as (hub, client):
        assert hub.scenes.get("abend").name == "Abend (alt)"
        befehle = mitschreiben(hub, monkeypatch)
        saetze = {}
        for token in (BESITZER, KIND_ZIMMER):
            haus_ = stand(client, token)
            assert abend not in haus_["states"] and abend not in haus_["entities"]
            antwort = dienst(client, "scene", "turn_on", {"entity_id": abend}, token)
            assert antwort["ok"] is False and antwort["ausgefuehrt"] == 0
            saetze[token] = antwort["fehler"][0]["message"]
        # Der Besitzer liest, woran es liegt; für das Kind gibt es die
        # Szene nicht - es sieht das Schloss nicht einmal.
        assert saetze[BESITZER] == haus3d.SATZ_SCHLOSS
        assert saetze[KIND_ZIMMER] == haus3d.SATZ_NICHT_FREIGEGEBEN
        assert befehle == []
        assert zustand_im_hub(hub, TUER)["state"] == "locked"
        assert zustand_im_hub(hub, STUBE)["state"] == "off"
        assert zustand_im_hub(hub, ZIMMER)["state"] == "off"

    # Die Gegenprobe: Steht die harmlose zuerst, ist sie es, die der Hub
    # ausführt - dann steht sie im Haus und läuft.
    ordner = tmp_path / "umgekehrt"
    ordner.mkdir()
    with laufend(ordner, scenes=[harmlos, mit_schloss]) as (hub, client):
        befehle = mitschreiben(hub, monkeypatch)
        assert stand(client, KIND_ZIMMER)["states"][abend]["attributes"]["friendly_name"] == "Abend"
        assert dienst(client, "scene", "turn_on", {"entity_id": abend}, KIND_ZIMMER)["ok"]
        assert befehle == [(ZIMMER, "turn_on")]
        assert zustand_im_hub(hub, TUER)["state"] == "locked"


def test_die_anlage_in_einer_ausblendenden_leuchte_steht_im_3d_haus_und_bleibt_gesperrt(
    tmp_path, monkeypatch
):
    """Der Rest nach der Sperre der Leuchte: Mit der Vorgabe
    ``hide_members`` verschwand die Anlage aus dem 3D-Haus, obwohl die
    Leuchte sie gar nicht mehr schaltet - und eine Absage lautete dann
    «gibt es im 3D-Haus nicht» statt des Satzes, der sagt, wo es geht. Nun
    steht sie da, und gesperrt ist sie wie jede Anlage; die Kaffeemaschine
    geht in der Leuchte auf."""
    with laufend(
        tmp_path,
        integrations=[
            {"integration": "demo"},
            {
                "integration": "group",
                "groups": [
                    {
                        "id": "gehen",
                        "name": "Gehen",
                        "kind": "switch",
                        "members": [KAFFEE, "alarm.anlage"],
                    }
                ],
            },
        ],
    ) as (hub, client):
        befehle = mitschreiben(hub, monkeypatch)
        zustaende = stand(client)["states"]
        assert "switch.group_gehen" in zustaende
        assert KAFFEE_SCHALTER not in zustaende
        assert ANLAGE_HA in zustaende

        antwort = dienst(client, "alarm_control_panel", "alarm_disarm", {"entity_id": ANLAGE_HA})
        assert antwort["ok"] is False and antwort["ausgefuehrt"] == 0
        assert antwort["fehler"] == [{"entity_id": ANLAGE_HA, "message": haus3d.SATZ_SCHLOSS}]
        assert befehle == []


# ── Die Übergabe an den Browser: ein Einmal-Code statt des Tokens ───────
#
# Der Fall: Die App öffnet das 3D-Haus im Browser und gab ihm das Token im
# Fragment der Adresse mit. Chromium schreibt die Adresse samt Fragment in
# seinen Verlauf; ``replaceState`` säubert nur die Adresszeile. Der Eintrag
# war ein fertiger Anmelde-Link für die ganze Schnittstelle. Jetzt steht im
# Fragment ein Code, der einmal und kurz gilt.


def uebergabe(client, token: str = BEWOHNER):
    return client.post("/api/haus3d/uebergabe", headers=auth(token))


def einloesen(client, code, **kopf):
    return client.post("/api/haus3d/einloesen", json={"code": code}, headers=kopf)


class _Uhr:
    """Eine Uhr, die der Test vorstellt - für ``time.monotonic`` der Route."""

    def __init__(self) -> None:
        self.jetzt = 1000.0

    def monotonic(self) -> float:
        return self.jetzt


@pytest.fixture
def uhr(monkeypatch):
    stellbar = _Uhr()
    monkeypatch.setattr(routen, "time", stellbar)
    return stellbar


def test_ein_uebergabe_code_gilt_genau_einmal_und_nur_kurz(haus, tmp_path, uhr):
    """Der Verlaufseintrag mit dem Code bleibt im Browser stehen. Er darf
    nach dem Laden der Seite nichts mehr hergeben - und nach zwei Minuten
    auch dann nichts, wenn ihn nie jemand geladen hat."""
    _, client = haus
    antwort = uebergabe(client)
    assert antwort.status_code == 200
    koerper = antwort.json()
    assert set(koerper) == {"code", "gilt"}
    assert koerper["gilt"] == 120
    # Das Token steht nicht in der Antwort - nur der Code.
    assert BEWOHNER not in antwort.text
    assert antwort.headers["cache-control"] == "no-store"

    # Einlösen braucht keine Anmeldung und gibt das Token heraus, mit dem gefragt wurde.
    eingeloest = einloesen(client, koerper["code"])
    assert eingeloest.status_code == 200
    assert eingeloest.json() == {"token": BEWOHNER}
    assert eingeloest.headers["cache-control"] == "no-store"
    # Das zweite Mal - der Verlaufseintrag, wieder geöffnet - bekommt nichts.
    zweites = einloesen(client, koerper["code"])
    assert zweites.status_code == 404
    assert zweites.json() == {"detail": routen.SATZ_CODE_TOT}
    assert BEWOHNER not in zweites.text

    # Ein Code, den niemand einlöst, ist nach der Frist tot - und danach auch
    # dann, wenn die Uhr wieder zurückläuft.
    liegt = uebergabe(client).json()["code"]
    uhr.jetzt += 119
    ablaufend = uebergabe(client).json()["code"]
    uhr.jetzt += 2
    assert einloesen(client, liegt).status_code == 404
    uhr.jetzt -= 100
    assert einloesen(client, liegt).status_code == 404
    # Der jüngere hat seine zwei Minuten noch nicht gebraucht.
    assert einloesen(client, ablaufend).json() == {"token": BEWOHNER}

    # Nichts davon liegt auf der Platte: weder der Code noch sein Fingerabdruck.
    fingerabdruck = hashlib.sha256(koerper["code"].encode("utf-8")).hexdigest()
    for datei in tmp_path.rglob("*"):
        if datei.is_file():
            inhalt = datei.read_bytes()
            assert koerper["code"].encode("utf-8") not in inhalt, datei
            assert fingerabdruck.encode("utf-8") not in inhalt, datei


@pytest.mark.parametrize("token", [BESITZER, BEWOHNER, KIND, KIND_ZIMMER, PROBE])
def test_jeder_bewohner_bekommt_einen_code_der_sein_eigenes_token_zurueckgibt(haus, token):
    _, client = haus
    code = uebergabe(client, token).json()["code"]
    assert einloesen(client, code).json() == {"token": token}


def test_auch_die_sitzung_aus_email_und_passwort_geht_durch_die_uebergabe(haus):
    """Beide Arten Token führen zum selben Benutzer (``resolve_token``): das
    feste aus der Konfiguration (QR-Code) und die Sitzung der Anmeldung. Die
    Übergabe gibt zurück, was die App geschickt hat - und die Seite meldet
    sich damit an wie die App."""
    hub, client = haus
    sitzung = hub.sessions.create("Livia", "iPhone", email="livia@example.ch")
    assert sitzung != BEWOHNER
    code = uebergabe(client, sitzung).json()["code"]
    token = einloesen(client, code).json()["token"]
    assert token == sitzung
    # Mit diesem Token geht die Seite durch die Tür wie die App selbst.
    assert stand(client, token)["user"]["name"] == "Livia"


def test_ohne_anmeldung_gast_und_token_in_der_adresse_gibt_es_keinen_code(haus):
    """Die Übergabe steht hinter derselben Tür wie der Rest des 3D-Hauses
    (``bewohner``): Gäste bleiben draussen, ein Token in der Adresse gilt
    nicht (Entscheid 8)."""
    _, client = haus
    assert client.post("/api/haus3d/uebergabe").status_code == 401
    assert client.post("/api/haus3d/uebergabe", headers=auth("falsch")).status_code == 401
    gast = uebergabe(client, GAST)
    assert gast.status_code == 403
    assert gast.json() == {"detail": routen.SATZ_GAST}
    assert "code" not in gast.text
    for kopf in ({}, auth(BEWOHNER)):
        mit_adresse = client.post(f"/api/haus3d/uebergabe?token={BEWOHNER}", headers=kopf)
        assert mit_adresse.status_code == 401
        assert mit_adresse.json() == {"detail": routen.SATZ_ADRESSE}


def test_ausserhalb_des_zeitfensters_gibt_es_keinen_code(tmp_path):
    von = datetime.now() + timedelta(hours=2)
    fenster = {"from": von.strftime("%H:%M"), "to": (von + timedelta(hours=1)).strftime("%H:%M")}
    users = [*USERS, {"name": "Levin", "role": "bewohner", "token": "t-levin", "hours": fenster}]
    with laufend(tmp_path, users=users) as (_, client):
        antwort = uebergabe(client, "t-levin")
        assert antwort.status_code == 403
        assert "code" not in antwort.text


def test_ein_unbekannter_oder_unsinniger_code_bekommt_dieselbe_absage(haus):
    """Der Hub sagt nicht, WARUM ein Code nicht gilt (erfunden, schon
    eingelöst, abgelaufen): Wer rät, soll daraus nichts lernen."""
    _, client = haus
    absage = {"detail": routen.SATZ_CODE_TOT}
    for roh in ("erfunden", "", "x" * 500, None, 12, ["a"], {"a": 1}):
        antwort = einloesen(client, roh)
        assert (antwort.status_code, antwort.json()) == (404, absage), roh
    # Kein JSON, ein JSON ohne Objekt, ein Objekt ohne «code».
    for inhalt in (b"kein json", b"[1, 2]", b"{}", b'{"token": "x"}'):
        antwort = client.post(
            "/api/haus3d/einloesen", content=inhalt, headers={"Content-Length": str(len(inhalt))}
        )
        assert (antwort.status_code, antwort.json()) == (404, absage), inhalt


def test_ein_code_in_der_adresse_gilt_nicht_und_bleibt_unverbraucht(haus):
    """Entscheid 8 gilt auch für den Code: Eine Adresse steht im Protokoll
    jedes Proxys. Wer ihn dorthin legt, bekommt nichts - und verbrennt ihn
    nicht, damit der Weg über den Körper danach noch geht."""
    _, client = haus
    code = uebergabe(client).json()["code"]
    antwort = client.post(f"/api/haus3d/einloesen?code={code}")
    assert antwort.status_code == 400
    assert antwort.json() == {"detail": routen.SATZ_CODE_ADRESSE}
    antwort = client.post(f"/api/haus3d/einloesen?code={code}", json={"code": code})
    assert antwort.status_code == 400
    assert einloesen(client, code).json() == {"token": BEWOHNER}


def test_ein_kopf_mit_falschem_token_stoert_das_einloesen_nicht_und_zaehlt_nicht(haus):
    """Das Einlösen löst kein Token auf (``resolve_token`` bleibt die einzige
    Stelle dafür): Ein mitgeschickter Kopf wird weder geprüft noch als
    Fehlversuch gezählt."""
    _, client = haus
    code = uebergabe(client).json()["code"]
    assert einloesen(client, code, **auth("falsch")).json() == {"token": BEWOHNER}
    for nummer in range(12):
        einloesen(client, f"tot{nummer}", **auth(f"falsch{nummer}"))
    assert client.get("/api/haus3d/stand", headers=auth(BEWOHNER)).status_code == 200


def test_ein_toter_code_ist_kein_fehlversuch_und_sperrt_das_geraet_nicht_aus(haus):
    """Der Fall: Jemand öffnet nacheinander mehrere Einträge aus dem Verlauf
    seines Browsers, jeder mit einem anderen, toten Code. Zählte jeder als
    Fehlversuch (zehn je fünf Minuten), wäre die Adresse draussen - und mit
    ihr die Anmeldemaske der App (Punkt 579)."""
    _, client = haus
    for nummer in range(40):
        assert einloesen(client, f"verbraucht-{nummer}").status_code == 404
    assert client.get("/api/haus3d/stand", headers=auth(BEWOHNER)).status_code == 200
    assert uebergabe(client).status_code == 200


def test_wer_schon_wegen_falscher_tokens_draussen_ist_loest_auch_keinen_code_ein(haus):
    """Die Bremse gilt am offenen Pfad wie überall: Eine Adresse, die Tokens
    raten wollte, bekommt hier kein Token zu sehen - auch nicht mit einem
    gültigen Code."""
    _, client = haus
    code = uebergabe(client).json()["code"]
    for nummer in range(10):
        client.get("/api/haus3d/stand", headers=auth(f"falsch{nummer}"))
    antwort = einloesen(client, code)
    assert antwort.status_code == 429
    assert int(antwort.headers["retry-after"]) > 0
    assert BEWOHNER not in antwort.text


def test_der_koerper_beim_einloesen_ist_klein_begrenzt(haus):
    """Der Pfad ist offen: Wer ihn anruft, ist noch niemand, und so viel
    liest der Hub von ihm - ein Kilobyte, nicht zwölf Megabyte."""
    _, client = haus
    code = uebergabe(client).json()["code"]
    # Die Grenze steht hier als feste Zahl und nicht nur als die Konstante
    # selbst: Höbe jemand sie später auf den Wert eines anderen Pfads (MAX_RUF,
    # zwölf Megabyte), bliebe ein Vergleich mit der Konstante grün - und der
    # Pfad ist ohne Anmeldung offen.
    assert routen.MAX_EINLOESEN <= 4096
    gross = client.post("/api/haus3d/einloesen", content=b" " * (routen.MAX_EINLOESEN + 1))
    assert gross.status_code == 413
    assert client.post("/api/haus3d/einloesen", content=b" " * 2048).status_code == 413
    # Ein Körper deutlich über dem, was ein Code braucht, aber unter der Grenze, geht durch.
    assert client.post("/api/haus3d/einloesen", content=b" " * 600 + b"{}").status_code in (400, 404)
    ohne_laenge = client.post(
        "/api/haus3d/einloesen", content=iter([b'{"code": "x"}']), headers={"Transfer-Encoding": "chunked"}
    )
    assert ohne_laenge.status_code == 413
    # Abgewiesen vor dem Lesen: Der Code ist dabei nicht verbraucht worden.
    assert einloesen(client, code).json() == {"token": BEWOHNER}


def test_zwei_gleichzeitige_einloesungen_desselben_codes_gewinnt_genau_eine(haus):
    """Der Fall: Der Reiter lädt zweimal, die zwei Anfragen treffen zugleich
    ein. Nur eine bekommt das Token."""
    _, client = haus
    for _ in range(5):
        code = uebergabe(client).json()["code"]
        start = threading.Barrier(8)
        antworten: list[tuple[int, dict]] = []

        def los(start=start, code=code, antworten=antworten) -> None:
            start.wait()
            antwort = einloesen(client, code)
            antworten.append((antwort.status_code, antwort.json()))

        faeden = [threading.Thread(target=los) for _ in range(8)]
        for faden in faeden:
            faden.start()
        for faden in faeden:
            faden.join()
        assert sorted(status for status, _ in antworten) == [200] + [404] * 7
        assert [k for status, k in antworten if status == 200] == [{"token": BEWOHNER}]


def test_nach_einem_neustart_des_hubs_sind_alle_codes_weg(tmp_path):
    """Gewollt: Die Codes liegen nur im Arbeitsspeicher. Wer eben öffnen
    wollte, tippt noch einmal."""
    with laufend(tmp_path) as (_, client):
        code = uebergabe(client).json()["code"]
    with laufend(tmp_path) as (_, client):
        assert einloesen(client, code).status_code == 404
        # Und der neue Hub stellt wieder welche aus.
        neu = uebergabe(client).json()["code"]
        assert einloesen(client, neu).json() == {"token": BEWOHNER}


def test_wer_viele_codes_holt_verdraengt_nur_seine_eigenen(haus):
    """Der Speicher des Hubs wächst nicht mit den Anfragen - und ein
    Bewohner, der in einer Schleife holt, verdrängt nicht die der anderen."""
    _, client = haus
    fremd = uebergabe(client, BESITZER).json()["code"]
    eigene = [uebergabe(client, BEWOHNER).json()["code"] for _ in range(JE_TOKEN + 3)]
    gelten = [einloesen(client, code).status_code == 200 for code in eigene]
    assert gelten == [False] * 3 + [True] * JE_TOKEN
    assert einloesen(client, fremd).json() == {"token": BESITZER}


def test_der_code_und_das_token_stehen_in_keinem_log(haus, caplog):
    """Das Log nennt, WER einen Code geholt hat und warum einer nicht galt -
    nie den Code und nie ein Token."""
    caplog.set_level("DEBUG")
    _, client = haus
    code = uebergabe(client).json()["code"]
    einloesen(client, code)
    einloesen(client, code)
    einloesen(client, "erfunden-" + "x" * 40)
    text = caplog.text
    assert "ereignis=uebergabe benutzer=Livia" in text
    assert "ereignis=code_abgelehnt grund=unbekannt" in text
    assert code not in text
    assert BEWOHNER not in text


def test_ohne_anmeldung_stehen_nur_die_seite_und_das_einloesen_offen():
    """Wer eine Route ohne ``bewohner`` zufügt, öffnet sie für jeden. Die
    Liste der Routen ohne Anmeldung steht hier ausdrücklich - eine neue
    muss jemand bewusst dazuschreiben (der WebSocket meldet sich in seiner
    ersten Nachricht an)."""
    quelle = inspect.getsource(routen)
    ohne_anmeldung = {
        "haus3d_ohne_schraegstrich",
        "haus3d_seite",
        "haus3d_bruecke",
        "haus3d_stil",
        "haus3d_skript",
        "haus3d_einloesen",
        "haus3d_ws",
    }
    gefunden = set(re.findall(r"async def (haus3d_\w+)\(", quelle))
    angemeldet = gefunden - ohne_anmeldung
    assert angemeldet == {
        "haus3d_stand",
        "haus3d_ruf",
        "haus3d_dienst",
        "haus3d_uebergabe",
        "haus3d_wetter",
        "haus3d_kameras",
        "haus3d_kamerabild",
        "haus3d_kamerazugriff",
        "haus3d_bildschirme",
        "haus3d_bildschirme_setzen",
        "haus3d_bildschirmblatt",
    }
    for name in angemeldet:
        kopf, _, rumpf = quelle.partition(f"async def {name}(")
        rumpf = rumpf.split("    @app.", 1)[0]
        assert "bewohner(request)" in rumpf, name
