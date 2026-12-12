"""Alle Wege zum Gerät fragen dieselbe Stelle (Punkt 783 der Werkbank).

Vor Punkt 783 prüfte nur die Befehlsroute, ob jemand ein Gerät sehen und
schalten darf. Die Durchsage, das Einblenden, der Umzug einer Wiedergabe,
der Schlummer-Timer, der Favorit und die Kamerabilder hatten schwächere
eigene Prüfungen - und wer die Regeln einer Route umgehen wollte, nahm eine
andere. Gemessen: Ein Gast stellte die Küchenbox von 35 auf 100, ein Kind
sprach in fremde Zimmer, das Probierkonto sah die Kameras, und ein Gast
vergiftete mit einem Host-Kopf die Adresse, von der die Boxen später
laden.

Jeder Test nennt den Fall, gegen den er steht.
"""

from __future__ import annotations

import contextlib
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from homepilot.api import create_app
from homepilot.core import (
    bildarchiv,
    cliparchiv,
    heimgruss,
    klingelton,
    say,
    sprachnotiz,
    zugriff,
)
from homepilot.core import musik as musik_module
from homepilot.core import timers as timers_module
from homepilot.core.config import ApiConfig, HubConfig
from homepilot.core.entity import Entity, EntityKind
from homepilot.core.errors import HomePilotError
from homepilot.core.hub import Hub
from homepilot.core.users import User

BESITZER = "t-besitzer"
BEWOHNER = "t-bewohner"
KIND = "t-kind"
KIND_ZIMMER = "t-kind-zimmer"
GAST = "t-gast"
GAST_BOXEN = "t-gast-boxen"
PROBE = "t-probe"
TEILZEIT_OFFEN = "t-teilzeit-offen"
TEILZEIT_ZU = "t-teilzeit-zu"
BEWOHNER_ZIMMER = "t-bewohner-zimmer"
BEWOHNER_GARTEN = "t-bewohner-garten"
PROBE_ZIMMER = "t-probe-zimmer"

KUECHE = "demo.speaker_kitchen"
GRUPPE = "demo.speaker_group"
MUSIK = "demo.music"
KAMERA = "demo.cam_kinderzimmer"
KAMERA_FLUR = "demo.cam_flur"

_HEUTE = datetime.now().weekday()
_MORGEN = (datetime.now() + timedelta(days=1)).weekday()

USERS = [
    {"name": "Stefan", "role": "besitzer", "token": BESITZER},
    {"name": "Livia", "role": "bewohner", "token": BEWOHNER},
    {"name": "Maja", "role": "kind", "token": KIND},
    {"name": "Noah", "role": "kind", "token": KIND_ZIMMER, "rooms": ["Kinderzimmer"]},
    {"name": "Besuch", "role": "gast", "token": GAST, "features": ["licht"]},
    # Ein Gast, dem die Boxen ausdrücklich freigegeben sind: Er sieht sie,
    # darf sie bedienen - aber nicht durchsagen.
    {"name": "Besuch2", "role": "gast", "token": GAST_BOXEN, "allow": ["demo.speaker_*"]},
    {"name": "Probe", "role": "besitzer", "token": PROBE, "sandbox": True},
    # Teilzeit: Zugang nur an bestimmten Wochentagen. Heute offen, heute zu.
    {"name": "Putz", "role": "bewohner", "token": TEILZEIT_OFFEN, "days": [_HEUTE]},
    {"name": "Putz2", "role": "bewohner", "token": TEILZEIT_ZU, "days": [_MORGEN]},
    {"name": "Hilfe", "role": "bewohner", "token": BEWOHNER_ZIMMER, "rooms": ["Kinderzimmer"]},
    {"name": "Garten", "role": "bewohner", "token": BEWOHNER_GARTEN, "rooms": ["Garten"]},
    # Ein Probierkonto mit Raumschranke: Für es soll dieselbe Antwort gelten wie
    # für ein echtes Konto mit derselben Schranke.
    {"name": "ProbeZimmer", "role": "bewohner", "token": PROBE_ZIMMER, "sandbox": True, "rooms": ["Kinderzimmer"]},
]
ROOMS = {
    "Küche": [KUECHE],
    "Kinderzimmer": ["demo.light_bedroom", GRUPPE, KAMERA],
    "Wohnzimmer": ["demo.light_livingroom", "demo.tv_livingroom"],
    "Flur": [KAMERA_FLUR],
    "Garten": [],
}

KONTEN = {
    "besitzer": BESITZER,
    "bewohner": BEWOHNER,
    "kind": KIND,
    "kind_zimmer": KIND_ZIMMER,
    "gast": GAST,
    "gast_boxen": GAST_BOXEN,
    "probe": PROBE,
    "teilzeit_offen": TEILZEIT_OFFEN,
    "bewohner_zimmer": BEWOHNER_ZIMMER,
}

JPEG = b"\xff\xd8\xff\xe0 ein-bild"


def auth(token: str, **mehr: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", **mehr}


def neuer_hub(tmp_path, **mehr) -> Hub:
    felder = {
        "api": ApiConfig(),
        "integrations": [{"integration": "demo"}],
        "automations": [],
        "users": USERS,
        "rooms": ROOMS,
        "data_file": str(tmp_path / "homepilot-data.json"),
        **mehr,
    }
    return Hub(HubConfig(**felder))


@contextlib.contextmanager
def laufend(tmp_path, **mehr):
    hub = neuer_hub(tmp_path, **mehr)
    with TestClient(create_app(hub), follow_redirects=False) as client:
        for kennung, raum in ((KAMERA, "Kinderzimmer"), (KAMERA_FLUR, "Flur")):
            client.portal.call(
                hub.registry.add,
                Entity(
                    id=kennung,
                    kind=EntityKind.CAMERA,
                    name=f"Kamera {raum}",
                    integration="demo",
                    state={"state": "idle"},
                    commands=[],
                    room=raum,
                ),
            )
        demo = hub.integrations.get("demo")

        async def bild(_entity):
            return JPEG

        async def aufnahme(_entity, _start, _ende=None):
            return b"mp4-bytes"

        async def keine_quelle(_entity):
            return None

        demo.snapshot = bild
        demo.clip = aufnahme
        demo.stream_url = keine_quelle
        yield hub, client


@pytest.fixture
def haus(tmp_path):
    with laufend(tmp_path) as paar:
        yield paar


class Spion:
    """Merkt sich, was die Sprachausgabe bekam - und ob überhaupt."""

    def __init__(self) -> None:
        self.aufrufe: list[dict] = []

    async def speak(self, hub, text, speakers=None, volume=None, base=None, source=None, limit=200):
        self.aufrufe.append(
            {"art": "speak", "speakers": speakers, "base": base, "volume": volume}
        )
        return {"sent": ["Box"], "errors": []}

    async def play_audio(self, hub, audio, address, speakers=None, volume=None, source=None):
        self.aufrufe.append(
            {"art": "play_audio", "speakers": speakers, "base": address, "volume": volume}
        )
        return {"sent": ["Box"], "errors": []}


@pytest.fixture
def spion(monkeypatch):
    spion = Spion()
    monkeypatch.setattr(say, "speak", spion.speak)
    monkeypatch.setattr(say, "play_audio", spion.play_audio)
    monkeypatch.setattr(sprachnotiz, "pruefen", lambda audio: None)
    return spion


def durchsagen(client, token, speakers=None, **kopf):
    return client.post(
        "/api/broadcast",
        json={"text": "Essen ist fertig", "speakers": speakers or []},
        headers=auth(token, **kopf),
    )


def sprachnotiz_senden(client, token, speakers=None, **kopf):
    abfrage = f"?speakers={','.join(speakers)}" if speakers else ""
    return client.post(
        f"/api/broadcast/voice{abfrage}",
        content=b"x" * 2000,
        headers=auth(token, **{"Content-Type": "audio/webm", **kopf}),
    )


# ── Die reine Funktion: Wer darf ans Gerät ──────────────────────────────────


def _entity(kennung, art=EntityKind.LIGHT, raum=None, integration="demo", commands=()):
    return Entity(
        id=kennung,
        kind=art,
        name=kennung,
        integration=integration,
        state={},
        commands=list(commands),
        room=raum,
    )


def _user(rolle, **felder):
    return User(name="x", role=rolle, token="t", **felder)


def test_ein_unbekanntes_geraet_ist_fuer_alle_ein_404_ohne_verrat():
    for rolle in ("besitzer", "bewohner", "kind", "gast"):
        urteil = zugriff.urteil_steuern(_user(rolle), None, "gibt.es.nicht")
        assert urteil.art == zugriff.UNSICHTBAR
        assert urteil.status == 404
        assert "gibt.es.nicht" in urteil.satz


def test_die_raumschranke_macht_ein_geraet_unsichtbar_und_nicht_verboten():
    """Ein 403 verriete, dass es das Gerät gibt - hier wie an der Befehlsroute 404."""
    kind = _user("kind", rooms=["Kinderzimmer"])
    fremd = _entity("demo.box", EntityKind.MEDIA_PLAYER, raum="Küche")
    eigen = _entity("demo.box2", EntityKind.MEDIA_PLAYER, raum="Kinderzimmer")
    assert zugriff.urteil_steuern(kind, fremd, "demo.box").art == zugriff.UNSICHTBAR
    assert zugriff.urteil_steuern(kind, eigen, "demo.box2").art == zugriff.FREI


def test_ein_kind_schaltet_nie_ein_schloss_auch_nicht_im_eigenen_zimmer():
    kind = _user("kind", rooms=["Flur"])
    schloss = _entity("nuki.tuer", EntityKind.LOCK, raum="Flur")
    assert zugriff.urteil_steuern(kind, schloss).art == zugriff.VERBOTEN
    assert zugriff.urteil_sehen(kind, schloss).art == zugriff.FREI


def test_das_probierkonto_wird_angenommen_aber_nicht_ausgefuehrt():
    probe = _user("besitzer", sandbox=True)
    licht = _entity("demo.licht")
    assert zugriff.urteil_steuern(probe, licht).art == zugriff.TESTMODUS


def test_ein_unbekannter_zielname_geht_nur_beim_vollen_haus_durch():
    boxen = [_entity("demo.a", EntityKind.MEDIA_PLAYER, raum="Küche")]
    assert zugriff.urteil_ziel(_user("bewohner"), boxen, "Irgendeine Box").frei
    assert zugriff.urteil_ziel(_user("gast"), boxen, "Irgendeine Box").art == zugriff.UNSICHTBAR
    kind = _user("kind", rooms=["Kinderzimmer"])
    assert zugriff.urteil_ziel(kind, boxen, "Irgendeine Box").art == zugriff.UNSICHTBAR


def test_ein_ziel_wird_auch_ueber_seinen_namen_geprueft_nicht_nur_ueber_die_kennung():
    """Eine Wiedergabe nennt ihr Ziel oft als Namen der Box. Wer nur die
    Kennung prüft, lässt «Küche Lautsprecher» an der Schranke vorbei."""
    box = Entity(
        id="demo.speaker_kitchen",
        kind=EntityKind.MEDIA_PLAYER,
        name="Küche Lautsprecher",
        integration="demo",
        state={},
        commands=[],
        room="Küche",
    )
    kind = _user("kind", rooms=["Kinderzimmer"])
    assert zugriff.urteil_ziel(kind, [box], "küche lautsprecher").art == zugriff.UNSICHTBAR
    assert zugriff.urteil_ziel(kind, [box], "demo.speaker_kitchen").art == zugriff.UNSICHTBAR
    assert zugriff.urteil_ziel(_user("besitzer"), [box], "Küche Lautsprecher").frei


def test_kamerabilder_sieht_das_probierkonto_nie_andere_geraete_mit_bild_schon():
    probe = _user("besitzer", sandbox=True)
    kamera = _entity("demo.cam", EntityKind.CAMERA)
    sauger = _entity("demo.sauger", EntityKind.VACUUM)
    assert zugriff.urteil_kamerabild(probe, kamera).art == zugriff.TESTMODUS
    assert zugriff.urteil_kamerabild(probe, sauger).frei
    assert zugriff.urteil_kamerabild(_user("besitzer"), kamera).frei


def test_die_durchsage_ist_fuer_gast_und_kind_verboten_fuer_das_probierkonto_stumm():
    boxen = [_entity("demo.a", EntityKind.MEDIA_PLAYER, raum="Küche", commands=["play_url"])]
    assert zugriff.urteil_durchsage(_user("gast"), boxen, None).art == zugriff.VERBOTEN
    assert zugriff.urteil_durchsage(_user("kind"), boxen, None).art == zugriff.VERBOTEN
    probe = zugriff.urteil_durchsage(_user("besitzer", sandbox=True), boxen, None)
    assert probe.art == zugriff.TESTMODUS
    assert probe.satz == "Testmodus: Die Durchsage wurde nicht gemacht."


def test_ein_gast_im_testmodus_bekommt_das_verbot_nicht_die_stille_annahme():
    """Wer nie durchsagen darf, soll das auch im Üben erfahren."""
    boxen = [_entity("demo.a", EntityKind.MEDIA_PLAYER, commands=["play_url"])]
    gast = _user("gast", sandbox=True)
    assert zugriff.urteil_durchsage(gast, boxen, None).art == zugriff.VERBOTEN


def test_durchsagen_darf_ein_kind_nur_wenn_der_besitzer_es_erlaubt_und_nur_in_seine_zimmer():
    boxen = [
        _entity("demo.eigen", EntityKind.MEDIA_PLAYER, raum="Kinderzimmer", commands=["play_url"]),
        _entity("demo.fremd", EntityKind.MEDIA_PLAYER, raum="Küche", commands=["play_url"]),
    ]
    kind = _user("kind", rooms=["Kinderzimmer"])
    satz = "Essen ist fertig!"
    alle = zugriff.urteil_durchsage(kind, boxen, None, kinder_erlaubt=True, kind_text=satz)
    assert alle.frei and alle.ziele == ["demo.eigen"]
    fremd = zugriff.urteil_durchsage(
        kind, boxen, ["demo.fremd"], kinder_erlaubt=True, kind_text=satz
    )
    assert fremd.art == zugriff.UNSICHTBAR
    # Ein Kind ohne eigene Zimmer hat keine, in die es rufen dürfte - nicht «überall».
    ohne = zugriff.urteil_durchsage(
        _user("kind"), boxen, None, kinder_erlaubt=True, kind_text=satz
    )
    assert ohne.art == zugriff.KEINE_ZIELE


def test_ein_kind_sagt_auch_mit_schalter_nur_die_festen_saetze_und_nie_ohne_text():
    """Punkt 788: «Kinder dürfen Durchsagen machen» heisst: aus der Liste. Ein freier
    Satz wäre eine Durchsage in fremdem Namen, und Wege ohne Text zum Prüfen
    (Sprachnotiz, Timer, Jarvis) kennen die Liste gar nicht."""
    boxen = [_entity("demo.a", EntityKind.MEDIA_PLAYER, raum="Kinderzimmer", commands=["play_url"])]
    kind = _user("kind", rooms=["Kinderzimmer"])
    frei = zugriff.urteil_durchsage(
        kind, boxen, None, kinder_erlaubt=True, kind_text="Alle sofort herkommen"
    )
    assert frei.art == zugriff.VERBOTEN
    ohne_text = zugriff.urteil_durchsage(kind, boxen, None, kinder_erlaubt=True)
    assert ohne_text.art == zugriff.VERBOTEN
    gross = zugriff.urteil_durchsage(
        kind, boxen, None, kinder_erlaubt=True, kind_text="  gute   NACHT! "
    )
    assert gross.frei
    aus = zugriff.urteil_durchsage(kind, boxen, None, kind_text="Gute Nacht!")
    assert aus.art == zugriff.VERBOTEN


def test_eine_leere_zielliste_heisst_bei_raumschranke_nie_alle_boxen():
    """Die Sprachausgabe liest «leer» als «alle»: Ein eingeschränktes Konto ohne
    sichtbare Box darf nie mit einer leeren Liste durchkommen."""
    boxen = [_entity("demo.a", EntityKind.MEDIA_PLAYER, raum="Küche", commands=["play_url"])]
    garten = _user("bewohner", rooms=["Garten"])
    urteil = zugriff.urteil_durchsage(garten, boxen, None)
    assert urteil.art == zugriff.KEINE_ZIELE
    assert urteil.ziele is None
    assert urteil.status == 400


def test_kein_urteil_ist_je_ein_401_oder_429():
    """Die Brücke des 3D-Hauses deutet beide hausweit (Zutritt verloren,
    gebremst): ein Anwendungsfehler darf sie nie auslösen."""
    for art in (zugriff.UNSICHTBAR, zugriff.VERBOTEN, zugriff.TESTMODUS, zugriff.KEINE_ZIELE, zugriff.FREI):
        assert zugriff.Urteil(art).status not in (401, 429)


# ── Gleichheit mit der Befehlsroute ─────────────────────────────────────────

ENTITIES = [KUECHE, GRUPPE, MUSIK, "demo.light_livingroom", "demo.light_bedroom"]


def befehl_klasse(client, token, kennung) -> str:
    """Wie die Befehlsroute dieses Konto am Gerät behandelt: 404, 403,
    «Testmodus» oder «frei»."""
    antwort = client.post(
        f"/api/entities/{kennung}/command", json={"command": "turn_off"}, headers=auth(token)
    )
    if antwort.status_code in (404, 403):
        return str(antwort.status_code)
    assert antwort.status_code == 200, antwort.text
    return "testmodus" if antwort.json().get("sandbox") else "frei"


def klasse_der_antwort(antwort) -> str:
    if antwort.status_code in (404, 403):
        return str(antwort.status_code)
    assert antwort.status_code in (200, 400), antwort.text
    if antwort.status_code == 200 and antwort.json().get("sandbox"):
        return "testmodus"
    return "frei"


@pytest.mark.parametrize("konto", sorted(KONTEN))
@pytest.mark.parametrize("kennung", ENTITIES)
def test_einblenden_umziehen_und_schlummer_urteilen_wie_die_befehlsroute(haus, konto, kennung):
    _hub, client = haus
    token = KONTEN[konto]
    soll = befehl_klasse(client, token, kennung)
    wege = (
        client.post(f"/api/media/{kennung}/fade", json={"volume": 40}, headers=auth(token)),
        client.post(f"/api/media/{kennung}/sleep", json={"minutes": 5}, headers=auth(token)),
        # Das Ziel ist die Box selbst: Der Umzug scheitert fachlich (400),
        # nie an den Rechten - hier zählt nur, wer überhaupt so weit kommt.
        client.post(f"/api/media/{kennung}/move", json={"to": kennung}, headers=auth(token)),
    )
    for weg in wege:
        assert klasse_der_antwort(weg) == soll, (konto, kennung, weg.request.url)


@pytest.mark.parametrize("konto", sorted(KONTEN))
def test_die_mitglieder_einer_gruppe_sieht_nur_wer_die_box_sieht(haus, konto):
    _hub, client = haus
    token = KONTEN[konto]
    soll = befehl_klasse(client, token, GRUPPE)
    antwort = client.get(f"/api/media/{GRUPPE}/members", headers=auth(token))
    if soll == "404":
        assert antwort.status_code == 404
    else:
        # Auch das Probierkonto darf nachsehen: Es ändert nichts.
        assert antwort.status_code == 200


def test_der_gast_stellt_die_lautstaerke_einer_box_die_er_nicht_sieht_nicht_um(haus):
    """Der gemessene Fall: Gast, 35 -> 100 über /fade, 200."""
    hub, client = haus
    vorher = hub.registry.get(KUECHE).state.get("volume")
    antwort = client.post(
        f"/api/media/{KUECHE}/fade", json={"volume": 100, "seconds": 2}, headers=auth(GAST)
    )
    assert antwort.status_code == 404
    assert hub.registry.get(KUECHE).state.get("volume") == vorher


def test_das_kind_ausserhalb_der_raumschranke_blendet_keine_fremde_box_ein(haus):
    _hub, client = haus
    fremd = client.post(f"/api/media/{KUECHE}/fade", json={"volume": 100}, headers=auth(KIND_ZIMMER))
    eigen = client.post(f"/api/media/{GRUPPE}/fade", json={"volume": 20}, headers=auth(KIND_ZIMMER))
    assert fremd.status_code == 404
    assert eigen.status_code == 200


def test_das_probierkonto_stellt_nichts_wirklich_es_steht_im_protokoll(haus):
    hub, client = haus
    antwort = client.post(
        f"/api/media/{KUECHE}/fade", json={"volume": 100, "seconds": 0.1}, headers=auth(PROBE)
    )
    assert antwort.status_code == 200
    assert antwort.json()["sandbox"] is True
    assert hub.ton._blenden == {}
    zeilen = [z for z in hub.audit.entries() if z["entity_id"] == KUECHE]
    assert zeilen and "(Testmodus)" in zeilen[0]["command"]


def test_ein_schlummer_des_probierkontos_startet_keinen_timer(haus):
    hub, client = haus
    antwort = client.post(f"/api/media/{KUECHE}/sleep", json={"minutes": 5}, headers=auth(PROBE))
    assert antwort.status_code == 200 and antwort.json()["sandbox"] is True
    assert hub.musik.schlummer_stand() == []


def test_die_liste_der_schlummer_timer_nennt_nur_boxen_die_man_sieht(haus):
    hub, client = haus
    assert client.post(f"/api/media/{KUECHE}/sleep", json={"minutes": 5}, headers=auth(BESITZER)).status_code == 200
    assert client.post(f"/api/media/{GRUPPE}/sleep", json={"minutes": 5}, headers=auth(BESITZER)).status_code == 200
    sieht = {z["entity_id"] for z in client.get("/api/media/sleep", headers=auth(KIND_ZIMMER)).json()["timers"]}
    assert sieht == {GRUPPE}
    gast = client.get("/api/media/sleep", headers=auth(GAST)).json()["timers"]
    assert gast == []
    hub.musik.schlummer_abbrechen(KUECHE)
    hub.musik.schlummer_abbrechen(GRUPPE)


def test_ein_schlummer_der_fremden_box_laesst_sich_nicht_abbrechen(haus):
    hub, client = haus
    client.post(f"/api/media/{KUECHE}/sleep", json={"minutes": 5}, headers=auth(BESITZER))
    assert client.delete(f"/api/media/{KUECHE}/sleep", headers=auth(KIND_ZIMMER)).status_code == 404
    assert [z["entity_id"] for z in hub.musik.schlummer_stand()] == [KUECHE]
    hub.musik.schlummer_abbrechen(KUECHE)


def test_ein_umzug_geht_nicht_auf_eine_box_ausserhalb_der_raumschranke(haus):
    _hub, client = haus
    eigen = client.post(f"/api/media/{GRUPPE}/move", json={"to": KUECHE}, headers=auth(KIND_ZIMMER))
    assert eigen.status_code == 404, "Das Ziel Küche liegt ausserhalb der Schranke"
    nach_name = client.post(
        f"/api/media/{GRUPPE}/move", json={"to": "Küche Lautsprecher"}, headers=auth(KIND_ZIMMER)
    )
    assert nach_name.status_code == 404


def _favorit(client, spieler="") -> str:
    angelegt = client.post(
        "/api/media/favorites",
        json={"kind": "station", "name": "SRF 3", "player": spieler},
        headers=auth(BESITZER),
    )
    assert angelegt.status_code == 200, angelegt.text
    return angelegt.json()["id"]


def test_ein_kind_mit_raumschranke_startet_keinen_sender_denn_das_radio_hat_keinen_raum(haus):
    """Radio und Spotify gehören keinem Zimmer - wer nur Zimmer hat, sieht sie
    nicht und startet nichts."""
    hub, client = haus
    client.portal.call(
        hub.registry.add,
        Entity(
            id="tunein.radio",
            kind=EntityKind.MEDIA_PLAYER,
            name="Radio",
            integration="demo",
            state={"state": "idle"},
            commands=["play_radio"],
        ),
    )
    kennung = _favorit(client, "tunein.radio")
    assert client.post(f"/api/media/favorites/{kennung}/play", headers=auth(KIND_ZIMMER)).status_code == 404
    assert client.post(f"/api/media/favorites/{kennung}/play", headers=auth(GAST)).status_code == 404
    probe = client.post(f"/api/media/favorites/{kennung}/play", headers=auth(PROBE))
    assert probe.status_code == 200 and probe.json()["sandbox"] is True


def test_ein_wecker_laesst_sich_nicht_auf_einer_unsichtbaren_box_stellen(haus):
    _hub, client = haus
    koerper = {"time": "07:00", "player": KUECHE, "device": ""}
    assert client.put("/api/media/alarms", json=koerper, headers=auth(KIND_ZIMMER)).status_code == 404
    assert client.put("/api/media/alarms", json=koerper, headers=auth(GAST)).status_code == 404
    probe = client.put("/api/media/alarms", json=koerper, headers=auth(PROBE))
    assert probe.status_code == 200 and probe.json()["sandbox"] is True
    assert client.get("/api/media/alarms", headers=auth(BESITZER)).json()["alarms"] == []
    assert client.put("/api/media/alarms", json=koerper, headers=auth(BESITZER)).status_code == 200


# ── Durchsagen: Rechtematrix ────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("konto", "erwartet"),
    [
        ("besitzer", 200),
        ("bewohner", 200),
        ("teilzeit_offen", 200),
        ("kind", 403),
        ("kind_zimmer", 403),
        ("gast", 403),
        ("gast_boxen", 403),
        ("probe", 200),
    ],
)
def test_wer_durchsagen_darf_gleich_welcher_weg(haus, spion, konto, erwartet):
    _hub, client = haus
    token = KONTEN[konto]
    for antwort in (
        durchsagen(client, token, [KUECHE]),
        # Die Aufnahme braucht eine Adresse, unter der die Boxen laden
        # («testserver» ist kein Heimnetz-Name mehr).
        sprachnotiz_senden(client, token, [KUECHE], Host="192.168.1.20:8123"),
    ):
        assert antwort.status_code == erwartet, (konto, antwort.text)
        if erwartet == 403:
            assert "Durchsagen" in antwort.json()["detail"]
    # Nur wer wirklich durchsagt, erreicht die Sprachausgabe - zweimal (getippt
    # und gesprochen); Verbot und Testmodus erreichen sie nie.
    gesprochen = erwartet == 200 and konto != "probe"
    assert len(spion.aufrufe) == (2 if gesprochen else 0)


def test_ein_teilzeitkonto_ausserhalb_seines_tages_kommt_gar_nicht_erst_bis_zur_durchsage(haus, spion):
    _hub, client = haus
    antwort = durchsagen(client, TEILZEIT_ZU, [KUECHE])
    assert antwort.status_code == 403
    assert spion.aufrufe == []


def test_das_probierkonto_macht_keinen_ton_und_ruft_keine_box_an(haus, spion):
    hub, client = haus
    for antwort in (
        durchsagen(client, PROBE, [KUECHE]),
        durchsagen(client, PROBE),
        sprachnotiz_senden(client, PROBE),
    ):
        assert antwort.status_code == 200
        koerper = antwort.json()
        assert koerper["sandbox"] is True
        assert koerper["message"] == "Testmodus: Die Durchsage wurde nicht gemacht."
        assert koerper["sent"] == [] and koerper["errors"] == []
    assert spion.aufrufe == []
    assert hub.registry.get(KUECHE).state.get("state") == "idle"
    assert any("(Testmodus)" in z["command"] for z in hub.audit.entries())


def test_ein_probekonto_legt_keine_nachricht_aufs_band(haus, spion):
    hub, client = haus
    antwort = client.post(
        "/api/heimgruss/voice", content=b"x" * 2000, headers=auth(PROBE, **{"Content-Type": "audio/webm"})
    )
    assert antwort.status_code == 200 and antwort.json()["message"] is None
    assert client.get("/api/heimgruss", headers=auth(BESITZER)).json()["message"] is None


@pytest.mark.parametrize("token", [GAST, GAST_BOXEN, KIND, KIND_ZIMMER])
def test_wer_nicht_durchsagen_darf_legt_auch_nichts_aufs_band(haus, spion, token):
    """Das Band spielt später im Namen des Hubs - ein Weg um die Prüfung."""
    _hub, client = haus
    antwort = client.post(
        "/api/heimgruss/voice", content=b"x" * 2000, headers=auth(token, **{"Content-Type": "audio/webm"})
    )
    assert antwort.status_code == 403
    assert client.get("/api/heimgruss", headers=auth(BESITZER)).json()["message"] is None


def test_eine_durchsage_an_eine_fremde_box_ist_fuer_ein_eingeschraenktes_konto_ein_404(haus, spion):
    _hub, client = haus
    antwort = durchsagen(client, BEWOHNER_ZIMMER, [KUECHE])
    assert antwort.status_code == 404
    assert spion.aufrufe == []
    assert sprachnotiz_senden(client, BEWOHNER_ZIMMER, [KUECHE]).status_code == 404


def test_wer_alle_sagt_bekommt_mit_raumschranke_nur_die_sichtbaren_boxen(haus, spion):
    _hub, client = haus
    assert durchsagen(client, BEWOHNER_ZIMMER).status_code == 200
    assert sprachnotiz_senden(client, BEWOHNER_ZIMMER, Host="192.168.1.20:8123").status_code == 200
    assert [a["speakers"] for a in spion.aufrufe] == [[GRUPPE], [GRUPPE]]


def test_wer_keine_sichtbare_box_hat_bekommt_keine_durchsage_an_alle(haus, spion):
    """Eine leere Liste hiesse für die Sprachausgabe «alle Boxen»."""
    _hub, client = haus
    antwort = durchsagen(client, BEWOHNER_GARTEN)
    assert antwort.status_code == 400
    assert "Lautsprecher" in antwort.json()["detail"]
    assert spion.aufrufe == []


def test_der_besitzer_ohne_schranke_darf_an_alle_und_eine_alte_kennung_stoert_nicht(haus, spion):
    _hub, client = haus
    assert durchsagen(client, BESITZER).status_code == 200
    assert durchsagen(client, BESITZER, ["demo.gibt_es_nicht"]).status_code == 200
    assert [a["speakers"] for a in spion.aufrufe] == [None, ["demo.gibt_es_nicht"]]


def test_eine_durchsage_steht_im_zugriffsprotokoll_ohne_ihren_text(haus, spion):
    hub, client = haus
    assert durchsagen(client, BESITZER, [KUECHE]).status_code == 200
    zeilen = [z for z in hub.audit.entries() if z["entity_id"] == KUECHE]
    assert zeilen and zeilen[0]["user"] == "Stefan" and zeilen[0]["command"] == "durchsage"
    assert "Essen" not in str(zeilen)


def test_die_antwort_einer_durchsage_wird_nie_ein_401_oder_429(haus, spion):
    _hub, client = haus
    for token in (BESITZER, BEWOHNER, KIND, KIND_ZIMMER, GAST, PROBE, BEWOHNER_GARTEN):
        for antwort in (durchsagen(client, token, [KUECHE]), durchsagen(client, token)):
            assert antwort.status_code not in (401, 429), (token, antwort.status_code)


def test_brand_und_alarm_rufen_die_sprachausgabe_weiter_ohne_diese_pruefung():
    """Eine Rauchmeldung darf an keiner Rolle hängen."""
    from pathlib import Path

    import homepilot.integrations.brand as brand

    quelle = Path(brand.__file__).read_text(encoding="utf-8")
    assert "say.speak(" in quelle
    assert "zugriff" not in quelle


# ── Die Adresse, von der die Boxen laden ────────────────────────────────────


def test_ein_gast_vergiftet_mit_dem_host_kopf_die_adresse_der_boxen_nicht(haus, spion):
    """Der gemessene Fall: Gast mit Token, `Host: evil.example:80`, danach
    stand `hub_base = http://evil.example:80` in der Datendatei."""
    hub, client = haus
    assert hub.data.get("hub_base") == []
    antwort = durchsagen(client, GAST, [KUECHE], Host="evil.example:80")
    assert antwort.status_code == 403
    assert hub.data.get("hub_base") == []
    assert say.base_url(hub) is None


@pytest.mark.parametrize("token", [BESITZER, BEWOHNER, KIND, GAST, PROBE, BEWOHNER_ZIMMER])
def test_kein_konto_lernt_aus_einem_fremden_host_kopf_eine_adresse(haus, spion, token):
    hub, client = haus
    durchsagen(client, token, [KUECHE], Host="evil.example:80")
    client.get("/api/beamer", headers=auth(token, Host="evil.example:80"))
    client.post("/api/timers", json={"minutes": 1, "text": "Eier"}, headers=auth(token, Host="evil.example:80"))
    assert hub.data.get("hub_base") == []


def test_auch_die_adresse_dieser_einen_durchsage_kommt_nicht_vom_fremden_host(haus, spion):
    """Die Boxen laden den Ton unter dieser Adresse: Wer den Host-Kopf setzt,
    bestimmte sonst, von wo."""
    _hub, client = haus
    assert durchsagen(client, BESITZER, [KUECHE], Host="evil.example").status_code == 200
    assert spion.aufrufe[0]["base"] is None
    assert sprachnotiz_senden(client, BESITZER, [KUECHE], Host="evil.example").status_code == 400


def test_der_besitzer_im_heimnetz_lehrt_den_hub_seine_adresse(haus, spion):
    hub, client = haus
    assert durchsagen(client, BESITZER, [KUECHE], Host="192.168.1.20:8123").status_code == 200
    assert say.base_url(hub) == "http://192.168.1.20:8123"
    assert spion.aufrufe[0]["base"] == "http://192.168.1.20:8123"


def test_ein_bewohner_lehrt_den_hub_keine_adresse_darf_sie_aber_fuer_seine_durchsage_nutzen(haus, spion):
    hub, client = haus
    assert durchsagen(client, BEWOHNER, [KUECHE], Host="192.168.1.20:8123").status_code == 200
    assert hub.data.get("hub_base") == []
    assert spion.aufrufe[0]["base"] == "http://192.168.1.20:8123"


def test_die_eingestellte_oeffentliche_adresse_gilt_auch_ausserhalb_des_heimnetzes(tmp_path, spion):
    with laufend(tmp_path, push={"public_url": "https://haus.example.ch"}) as (hub, client):
        assert durchsagen(client, BESITZER, [KUECHE], Host="haus.example.ch").status_code == 200
        assert say.base_url(hub) == "http://haus.example.ch"
        assert durchsagen(client, BESITZER, [KUECHE], Host="anders.example.ch").status_code == 200
        assert say.base_url(hub) == "http://haus.example.ch"


def test_eine_frueher_eingeschleuste_adresse_in_der_datendatei_wird_nicht_mehr_benutzt(haus):
    hub, _client = haus
    hub.data.set("hub_base", [{"url": "http://evil.example:80"}])
    assert say.base_url(hub) is None
    hub.data.set("hub_base", [{"url": "http://10.0.0.5:8123"}])
    assert say.base_url(hub) == "http://10.0.0.5:8123"


@pytest.mark.parametrize(
    ("adresse", "soll"),
    [
        ("http://192.168.1.5:8123", True),
        ("http://10.10.1.20", True),
        ("http://172.16.0.4:8123", True),
        ("http://127.0.0.1:8199", False),  # Schleife: keine Box erreicht den Hub dort
        ("http://100.101.102.103:8123", True),  # VPN (Tailscale)
        ("http://[::1]:8123", False),
        ("http://[fd00::1]:8123", True),
        ("http://homepilot.local:8123", True),
        ("http://homepilot:8123", True),
        ("http://testserver", False),  # ein beliebiges Einzelwort gilt nicht mehr
        ("https://hub.fritz.box", True),
        ("http://evil.example:80", False),
        ("http://8.8.8.8", False),
        ("http://[2001:4860:4860::8888]", False),
        ("http://192.168.1.5@evil.example", False),
        ("http://user:pw@192.168.1.5", False),
        ("ftp://192.168.1.5", False),
        ("javascript://192.168.1.5", False),
        ("http://192.168.1.5:abc", False),
        ("http://0.0.0.0", False),
        ("http://224.0.0.1", False),
        ("", False),
        ("evil.example", False),
    ],
)
def test_welche_adressen_sich_der_hub_als_seine_merken_darf(adresse, soll):
    assert say.adresse_lernbar(adresse) is soll


def test_die_eingestellte_adresse_gilt_nur_fuer_ihren_eigenen_host():
    assert say.adresse_lernbar("https://haus.example.ch", "https://haus.example.ch")
    assert say.adresse_lernbar("http://haus.example.ch:8123", "https://haus.example.ch")
    assert not say.adresse_lernbar("https://evil.example.ch", "https://haus.example.ch")
    assert not say.adresse_lernbar("https://haus.example.ch.evil.example", "https://haus.example.ch")


# ── Kamerabilder ────────────────────────────────────────────────────────────


@pytest.mark.parametrize("weg", ["snapshot", "clip", "stream"])
def test_das_probierkonto_sieht_auf_keinem_weg_ein_kamerabild(haus, weg):
    _hub, client = haus
    pfade = {
        "snapshot": f"/api/entities/{KAMERA}/snapshot",
        "clip": f"/api/entities/{KAMERA}/clip?start=1",
        "stream": f"/api/entities/{KAMERA}/stream.m3u8",
    }
    antwort = client.get(pfade[weg], headers=auth(PROBE))
    assert antwort.status_code == 404
    assert antwort.json()["detail"] == zugriff.SATZ_KAMERA_TESTMODUS
    # Und mit dem Token in der Adresse, wie es Videoplayer tun.
    mit_token = client.get(pfade[weg] + ("&" if "?" in pfade[weg] else "?") + f"token={PROBE}")
    assert mit_token.status_code == 404
    assert mit_token.json()["detail"] == zugriff.SATZ_KAMERA_TESTMODUS


def test_auch_ein_haeppchen_des_livebilds_bekommt_das_probierkonto_nicht(haus):
    _hub, client = haus
    antwort = client.get(f"/api/entities/{KAMERA}/stream/segment1.ts", headers=auth(PROBE))
    assert antwort.status_code == 404
    assert antwort.json()["detail"] == zugriff.SATZ_KAMERA_TESTMODUS


def test_dieselbe_kamera_zeigt_dem_besitzer_ihr_bild(haus):
    """Gegenprobe: Es ist der Riegel am Probierkonto, nicht ein kaputter Weg."""
    _hub, client = haus
    bild = client.get(f"/api/entities/{KAMERA}/snapshot", headers=auth(BESITZER))
    assert bild.status_code == 200 and bild.content == JPEG
    aufnahme = client.get(f"/api/entities/{KAMERA}/clip?start=1", headers=auth(BESITZER))
    assert aufnahme.status_code == 200 and aufnahme.content == b"mp4-bytes"


@pytest.mark.parametrize("konto", sorted(KONTEN))
def test_ein_kamerabild_hat_dieselbe_sichtbarkeit_wie_die_kachel(haus, konto):
    """Wer die Kamera nicht sehen darf, bekommt auf keinem Weg ein Bild; wer
    sie sieht (und kein Probierkonto ist), bekommt es auf jedem."""
    _hub, client = haus
    token = KONTEN[konto]
    for kennung in (KAMERA, KAMERA_FLUR):
        sichtbar = client.get(f"/api/entities/{kennung}", headers=auth(token)).status_code == 200
        bild = client.get(f"/api/entities/{kennung}/snapshot", headers=auth(token))
        soll = 200 if sichtbar and konto != "probe" else 404
        assert bild.status_code == soll, (konto, kennung)


def test_das_probierkonto_sieht_auch_im_clip_archiv_nichts(tmp_path):
    with laufend(tmp_path) as (hub, client):
        ordner = cliparchiv.ordner(hub.config.data_file)
        kennung = "20260101-120000-abcdef01"
        cliparchiv.ablegen(
            ordner,
            b"mp4",
            cliparchiv.eintrag(kennung, KAMERA, "Bewegung", 1.0, room="Kinderzimmer", integration="demo"),
        )
        assert [c["id"] for c in client.get("/api/clips", headers=auth(BESITZER)).json()["clips"]] == [kennung]
        assert client.get(f"/api/clips/{kennung}", headers=auth(BESITZER)).status_code == 200
        assert client.get("/api/clips", headers=auth(PROBE)).json()["clips"] == []
        assert client.get(f"/api/clips/{kennung}", headers=auth(PROBE)).status_code == 404


def test_die_karte_eines_saugers_bleibt_dem_probierkonto(haus):
    """Der Entscheid gilt Kamerabildern - eine Karte zeigt keine Person."""
    hub, client = haus
    client.portal.call(
        hub.registry.add,
        Entity(
            id="demo.sauger",
            kind=EntityKind.VACUUM,
            name="Sauger",
            integration="demo",
            state={},
            commands=[],
        ),
    )
    assert client.get("/api/entities/demo.sauger/snapshot", headers=auth(PROBE)).status_code == 200


# ── Die Befehlsroute selbst bleibt, wie sie war ─────────────────────────────


def test_die_befehlsroute_urteilt_wie_zuvor_fuer_jedes_konto(haus):
    """Der Umbau auf die gemeinsame Funktion ändert an ihr nichts: dieselben
    Antworten wie vor Punkt 783 (404, 403 für das Schloss des Kindes,
    Testmodus, sonst 200)."""
    hub, client = haus
    client.portal.call(
        hub.registry.add,
        Entity(
            id="nuki.tuer",
            kind=EntityKind.LOCK,
            name="Haustür",
            integration="nuki",
            state={"state": "locked"},
            commands=["lock", "unlock"],
        ),
    )
    # (Konto, Gerät) -> Statuscode, wie ihn die Befehlsroute seit Punkt 497 und
    # 665 gibt. Das Schloss kennt «lock»; das Licht «turn_on».
    soll = {
        BESITZER: {"demo.light_livingroom": 200, "nuki.tuer": 500},
        KIND: {"demo.light_livingroom": 200, "nuki.tuer": 403},
        KIND_ZIMMER: {"demo.light_livingroom": 404, "nuki.tuer": 404},
        GAST: {"demo.light_livingroom": 200, "nuki.tuer": 404},
        PROBE: {"demo.light_livingroom": 200, "nuki.tuer": 200},
    }
    for token, erwartet in soll.items():
        for kennung, status in erwartet.items():
            befehl = "lock" if kennung == "nuki.tuer" else "turn_on"
            antwort = client.post(
                f"/api/entities/{kennung}/command", json={"command": befehl}, headers=auth(token)
            )
            if status == 500:
                # Die Integration «nuki» gibt es hier nicht: Der Befehl kam an
                # der Prüfung vorbei (es steht im Zugriffsprotokoll) und
                # scheiterte erst beim Gerät.
                assert antwort.status_code != 403
                assert any(
                    z["user"] == "Stefan" and z["entity_id"] == "nuki.tuer"
                    for z in hub.audit.entries()
                )
                continue
            assert antwort.status_code == status, (token, kennung, antwort.status_code)
    # Die anderen Konten haben das Licht geschaltet; das Probierkonto soll es
    # jetzt wieder ausschalten - und es bleibt an.
    assert hub.registry.get("demo.light_livingroom").state["state"] == "on"
    probe = client.post(
        "/api/entities/demo.light_livingroom/command", json={"command": "turn_off"}, headers=auth(PROBE)
    )
    assert probe.json()["sandbox"] is True
    assert hub.registry.get("demo.light_livingroom").state["state"] == "on"


# ── Archivierte Standbilder und Clips (Nachbesserung zu Punkt 783) ──────────
#
# Bis hierher prüften nur die Livebild-Wege und die Clip-Routen, wer eine
# Kamera sieht. Das Ereignisblatt des Alarms listete Standbilder und Clips des
# Zeitfensters ungefiltert, `/api/alarm/bild` und `/api/automations/bild`
# gaben jedes Bild an jedes Konto mit dem Recht heraus - Probierkonto, Gast und
# Kinder ausserhalb ihrer Zimmer eingeschlossen.


def _bilder_ablegen(hub, jetzt):
    """Ein Standbild je Kamera (Kinderzimmer, Flur) und ein Clip dazu."""
    kennungen = {}
    for kamera, raum in ((KAMERA, "Kinderzimmer"), (KAMERA_FLUR, "Flur")):
        kennung = cliparchiv.neue_kennung(jetzt - (10 if raum == "Flur" else 20))
        bildarchiv.ablegen(
            bildarchiv.ordner(hub.config.data_file),
            JPEG,
            cliparchiv.eintrag(
                kennung, kamera, "Bewegung", jetzt - 30, room=raum, integration="demo"
            ),
        )
        clip = cliparchiv.neue_kennung(jetzt - (40 if raum == "Flur" else 50))
        cliparchiv.ablegen(
            cliparchiv.ordner(hub.config.data_file),
            b"mp4",
            cliparchiv.eintrag(
                clip, kamera, "Bewegung", jetzt - 35, room=raum, integration="demo"
            ),
        )
        kennungen[kamera] = (kennung, clip)
    return kennungen


@pytest.mark.parametrize("konto", sorted(KONTEN))
def test_ein_archiviertes_standbild_hat_dieselbe_sichtbarkeit_wie_seine_kamera(haus, konto):
    """Das Ereignisblatt und beide Bildwege fragen die Kamera, nicht nur das Recht
    «schalten» oder «Verlauf lesen»; das Probierkonto sieht keines."""
    import time

    hub, client = haus
    token = KONTEN[konto]
    jetzt = time.time()
    abgelegt = _bilder_ablegen(hub, jetzt)
    blatt = client.get(f"/api/alarm/ereignis?at={jetzt}", headers=auth(token))
    if blatt.status_code != 200:
        # Ohne das Recht «schalten» gibt es das Blatt gar nicht.
        assert konto == "teilzeit_offen" or blatt.status_code == 403, blatt.text
        return
    gelistet = {meta["id"] for meta in blatt.json()["bilder"]}
    geclippt = {meta["id"] for meta in blatt.json()["clips"]}
    for kamera, (bild, clip) in abgelegt.items():
        sichtbar = client.get(f"/api/entities/{kamera}", headers=auth(token)).status_code == 200
        soll = sichtbar and konto != "probe"
        assert (bild in gelistet) is soll, (konto, kamera, "Blatt: Bild")
        assert (clip in geclippt) is soll, (konto, kamera, "Blatt: Clip")
        direkt = client.get(f"/api/alarm/bild/{bild}", headers=auth(token))
        assert direkt.status_code == (200 if soll else 404), (konto, kamera, "alarm/bild")
        ablauf = client.get(f"/api/automations/bild/{bild}", headers=auth(token))
        if not soll:
            assert ablauf.status_code != 200, (konto, kamera, "automations/bild")


def test_das_probierkonto_sieht_kein_archiviertes_standbild_auf_keinem_weg(haus):
    import time

    hub, client = haus
    jetzt = time.time()
    (bild, _clip), _flur = _bilder_ablegen(hub, jetzt).values()
    assert client.get(f"/api/alarm/bild/{bild}", headers=auth(PROBE)).status_code == 404
    assert client.get(f"/api/automations/bild/{bild}", headers=auth(PROBE)).status_code == 404
    blatt = client.get(f"/api/alarm/ereignis?at={jetzt}", headers=auth(PROBE)).json()
    assert blatt["bilder"] == [] and blatt["clips"] == []
    # Gegenprobe: Der Besitzer bekommt dasselbe Bild.
    assert client.get(f"/api/alarm/bild/{bild}", headers=auth(BESITZER)).content == JPEG
    assert client.get(f"/api/automations/bild/{bild}", headers=auth(BESITZER)).content == JPEG


def test_ein_kind_im_kinderzimmer_sieht_nur_die_bilder_seines_zimmers(haus):
    import time

    hub, client = haus
    jetzt = time.time()
    abgelegt = _bilder_ablegen(hub, jetzt)
    blatt = client.get(f"/api/alarm/ereignis?at={jetzt}", headers=auth(KIND_ZIMMER)).json()
    assert [meta["id"] for meta in blatt["bilder"]] == [abgelegt[KAMERA][0]]
    assert client.get(f"/api/alarm/bild/{abgelegt[KAMERA_FLUR][0]}", headers=auth(KIND_ZIMMER)).status_code == 404
    assert client.get(f"/api/alarm/bild/{abgelegt[KAMERA][0]}", headers=auth(KIND_ZIMMER)).status_code == 200


def test_ein_bild_ohne_metadaten_gibt_der_hub_nicht_heraus(haus):
    """Ohne Metadaten liesse sich die Kamera nicht prüfen."""
    hub, client = haus
    ordner = bildarchiv.ordner(hub.config.data_file)
    ordner.mkdir(parents=True, exist_ok=True)
    kennung = cliparchiv.neue_kennung(1000.0)
    (ordner / f"{kennung}.jpg").write_bytes(JPEG)
    assert client.get(f"/api/alarm/bild/{kennung}", headers=auth(BESITZER)).status_code == 404


def test_die_pruefung_der_archivierten_bilder_ist_die_der_clips():
    """Dieselbe Funktion für beide: Wer eine Kamera nicht sehen darf, bekommt weder
    ihr Bild noch ihren Clip."""
    meta = cliparchiv.eintrag("k", KAMERA, "x", 1.0, room="Kinderzimmer", integration="demo")
    assert zugriff.bild_sichtbar(_user(zugriff.Role.OWNER), meta)
    assert not zugriff.bild_sichtbar(_user(zugriff.Role.OWNER, sandbox=True), meta)
    assert not zugriff.bild_sichtbar(_user(zugriff.Role.RESIDENT, rooms=["Flur"]), meta)
    assert zugriff.bild_sichtbar(_user(zugriff.Role.RESIDENT, rooms=["Kinderzimmer"]), meta)


# ── Der Küchen-Timer, Jarvis: zwei weitere Türen zur Durchsage ──────────────


def _timer_starten(client, token, text="Text vom Starter"):
    return client.post(
        "/api/timers", json={"minutes": 1, "text": text}, headers=auth(token)
    )


@pytest.mark.parametrize(
    ("konto", "spricht"),
    [
        ("besitzer", True),
        ("bewohner", True),
        ("kind", False),
        ("kind_zimmer", False),
        ("gast", False),
        ("gast_boxen", False),
    ],
)
def test_ein_timer_sagt_seinen_text_nur_durch_wenn_der_starter_durchsagen_darf(haus, spion, konto, spricht):
    """Der Text ist frei wählbar: Wer nicht durchsagen darf, darf es auch nicht über
    den Eierwecker. Die Push an alle bleibt."""
    hub, client = haus
    assert _timer_starten(client, KONTEN[konto]).status_code == 200
    (eintrag,) = hub.timers.list()
    assert eintrag["sprechen"] is spricht
    client.portal.call(hub.timers._announce, eintrag)
    assert [a["art"] for a in spion.aufrufe] == (["speak"] if spricht else [])


def test_der_timer_einer_raumschranke_spricht_nur_auf_den_sichtbaren_boxen(haus, spion):
    hub, client = haus
    assert _timer_starten(client, BEWOHNER_ZIMMER).status_code == 200
    (eintrag,) = hub.timers.list()
    client.portal.call(hub.timers._announce, eintrag)
    assert [a["speakers"] for a in spion.aufrufe] == [[GRUPPE]]


def test_das_probierkonto_startet_keinen_timer_und_nichts_geht_an_die_hausbewohner(haus, spion):
    hub, client = haus
    antwort = _timer_starten(client, PROBE)
    assert antwort.status_code == 200 and antwort.json()["sandbox"] is True
    assert hub.timers.list() == []
    assert hub.data.get(timers_module.STORE_KEY) == []
    assert spion.aufrufe == []


def test_ein_timer_aus_der_zeit_vor_der_regel_spricht_weiter_wie_bisher(haus, spion):
    hub, client = haus
    import time

    hub.data.set(
        timers_module.STORE_KEY,
        [{"id": "alt", "text": "Eier", "ends_at": time.time() + 600, "minutes": 10, "by": "Stefan"}],
    )
    client.portal.call(hub.timers.restore)
    (eintrag,) = hub.timers.list()
    assert eintrag["sprechen"] is True


def test_ein_timer_eintrag_traegt_fest_ob_er_sprechen_darf():
    stumm = timers_module.neuer_eintrag(5, " Eier ", "Gast", 1000.0, sprechen=False)
    assert stumm["sprechen"] is False and stumm["ziele"] is None and stumm["text"] == "Eier"
    laut = timers_module.neuer_eintrag(5, "", "Stefan", 1000.0, ziele=["a"])
    assert laut["sprechen"] is True and laut["ziele"] == ["a"] and laut["ends_at"] == 1300.0
    with pytest.raises(HomePilotError):
        timers_module.neuer_eintrag(0, "x", "y", 0.0)


def _jarvis_stub(hub, monkeypatch, werkzeuge, antwort="Hallo"):
    """Das Sprachmodell durch ein Skript ersetzen: Es ruft die Werkzeuge auf, die
    man ihm vorgibt - und meldet, was sie antworteten."""
    ergebnisse: list[str] = []

    async def fragen(text, sprecher, raum, entities, scenes, ausfuehren):
        for name, eingabe in werkzeuge:
            try:
                ergebnisse.append(str(await ausfuehren(name, eingabe)))
            except Exception as err:
                ergebnisse.append(f"FEHLER {err}")
        return {"antwort": antwort, "taten": []}

    monkeypatch.setattr(hub.jarvis, "fragen", fragen)
    return ergebnisse


@pytest.mark.parametrize(
    ("konto", "spricht"),
    [("besitzer", True), ("bewohner", True), ("kind", False), ("kind_zimmer", False), ("gast", False), ("probe", False)],
)
def test_jarvis_sagt_nur_durch_wo_die_person_durchsagen_darf(haus, spion, monkeypatch, konto, spricht):
    hub, client = haus
    ergebnisse = _jarvis_stub(hub, monkeypatch, [("durchsage", {"text": "Hallo", "lautsprecher": [KUECHE]})])
    antwort = client.post("/api/jarvis", json={"text": "sag Hallo"}, headers=auth(KONTEN[konto]))
    assert antwort.status_code == 200, antwort.text
    assert [a["art"] for a in spion.aufrufe] == (["speak"] if spricht else []), ergebnisse
    if konto in ("kind", "kind_zimmer", "gast"):
        assert ergebnisse[0].startswith("FEHLER Durchsagen machen die")


def test_jarvis_durchsage_an_eine_unsichtbare_box_scheitert_mit_raumschranke(haus, spion, monkeypatch):
    hub, client = haus
    ergebnisse = _jarvis_stub(hub, monkeypatch, [("durchsage", {"text": "Hallo", "lautsprecher": [KUECHE]})])
    client.post("/api/jarvis", json={"text": "x"}, headers=auth(BEWOHNER_ZIMMER))
    assert spion.aufrufe == []
    assert ergebnisse[0].startswith("FEHLER Unbekannte Entität")


@pytest.mark.parametrize(
    ("konto", "gesprochen"),
    [("besitzer", True), ("bewohner", True), ("kind", False), ("gast", False), ("probe", False)],
)
def test_die_antwort_von_jarvis_klingt_nur_aus_einer_box_die_die_person_ansprechen_darf(
    haus, spion, monkeypatch, konto, gesprochen
):
    hub, client = haus
    _jarvis_stub(hub, monkeypatch, [])
    antwort = client.post(
        "/api/jarvis", json={"text": "x", "lautsprecher": KUECHE}, headers=auth(KONTEN[konto])
    ).json()
    assert antwort["gesprochen"] is gesprochen
    assert len(spion.aufrufe) == (1 if gesprochen else 0)
    if konto in ("kind", "gast"):
        assert "Durchsagen" in antwort["sprechfehler"]
    assert antwort["antwort"] == "Hallo"


def test_die_antwort_von_jarvis_geht_nicht_auf_eine_box_ausserhalb_der_schranke(haus, spion, monkeypatch):
    hub, client = haus
    _jarvis_stub(hub, monkeypatch, [])
    antwort = client.post(
        "/api/jarvis", json={"text": "x", "lautsprecher": KUECHE}, headers=auth(BEWOHNER_ZIMMER)
    ).json()
    assert antwort["gesprochen"] is False and "sprechfehler" in antwort
    assert spion.aufrufe == []


# ── Die übrigen Wege der Musik: Einstellungen, Favoriten, Wecker ────────────


def test_ein_gast_aendert_keine_einstellung_der_musik_fuers_ganze_haus(haus):
    hub, client = haus
    vorher = client.get("/api/media/settings", headers=auth(BESITZER)).json()["night"]
    for token in (GAST, GAST_BOXEN):
        nacht = client.put("/api/media/settings", json={"on": True, "max": 5, "wait": False}, headers=auth(token))
        assert nacht.status_code == 403 and "Hausbewohner" in nacht.json()["detail"]
        plan = client.put("/api/media/volumeplan", json={"plans": []}, headers=auth(token))
        assert plan.status_code == 403
        fav = client.post("/api/media/favorites", json={"kind": "station", "name": "x"}, headers=auth(token))
        assert fav.status_code == 403
    assert client.get("/api/media/settings", headers=auth(BESITZER)).json()["night"] == vorher


def test_das_probierkonto_schreibt_in_der_musik_nichts_wirklich(haus):
    hub, client = haus
    vorher = client.get("/api/media/settings", headers=auth(BESITZER)).json()
    nacht = client.put("/api/media/settings", json={"on": True, "max": 5, "wait": True}, headers=auth(PROBE))
    assert nacht.status_code == 200 and nacht.json()["sandbox"] is True
    assert client.get("/api/media/settings", headers=auth(BESITZER)).json() == vorher
    plan = client.put("/api/media/volumeplan", json={"plans": []}, headers=auth(PROBE))
    assert plan.status_code == 200 and plan.json()["sandbox"] is True
    fav = client.post("/api/media/favorites", json={"kind": "station", "name": "Nur Probe"}, headers=auth(PROBE))
    assert fav.status_code == 200 and fav.json()["sandbox"] is True
    assert client.get("/api/media/favorites", headers=auth(BESITZER)).json()["favorites"] == []
    # Auch im Testmodus wird geprüft: ein falscher Eintrag scheitert wie im Ernst.
    falsch = client.post("/api/media/favorites", json={"kind": "unsinn", "name": "x"}, headers=auth(PROBE))
    assert falsch.status_code == 400


def test_das_probierkonto_loescht_keinen_favoriten_und_keinen_wecker(haus):
    hub, client = haus
    kennung = _favorit(client)
    wecker = client.put(
        "/api/media/alarms", json={"time": "07:00", "player": KUECHE}, headers=auth(BESITZER)
    ).json()
    assert client.delete(f"/api/media/favorites/{kennung}", headers=auth(PROBE)).json()["sandbox"] is True
    assert client.delete(f"/api/media/alarms/{wecker['id']}", headers=auth(PROBE)).json()["sandbox"] is True
    assert len(client.get("/api/media/favorites", headers=auth(BESITZER)).json()["favorites"]) == 1
    assert len(client.get("/api/media/alarms", headers=auth(BESITZER)).json()["alarms"]) == 1
    assert client.delete(f"/api/media/alarms/{wecker['id']}", headers=auth(BESITZER)).json() == {"ok": True}


def test_ein_wecker_auf_einer_unsichtbaren_box_ist_fuer_diese_person_nicht_da(haus):
    """Nicht in der Liste, nicht zu löschen, nicht per Kennung zu überschreiben."""
    hub, client = haus
    wecker = client.put(
        "/api/media/alarms", json={"time": "07:00", "player": KUECHE}, headers=auth(BESITZER)
    ).json()
    kennung = wecker["id"]
    zimmer = auth(BEWOHNER_ZIMMER)
    assert client.get("/api/media/alarms", headers=zimmer).json()["alarms"] == []
    assert client.delete(f"/api/media/alarms/{kennung}", headers=zimmer).status_code == 404
    ueberschrieben = client.put(
        "/api/media/alarms", json={"id": kennung, "time": "03:00", "player": GRUPPE}, headers=zimmer
    )
    assert ueberschrieben.status_code == 404
    stand = client.get("/api/media/alarms", headers=auth(BESITZER)).json()["alarms"]
    assert [(w["id"], w["time"], w["player"]) for w in stand] == [(kennung, "07:00", KUECHE)]
    # Wer die Box sieht, darf: Der Wecker einer sichtbaren Box ist ihr eigener.
    eigener = client.put(
        "/api/media/alarms", json={"time": "06:00", "player": GRUPPE}, headers=zimmer
    ).json()
    assert client.delete(f"/api/media/alarms/{eigener['id']}", headers=zimmer).status_code == 200


def test_ein_wecker_auf_einer_sichtbaren_box_mit_unsichtbarem_ziel_ist_ein_404(haus):
    """Das Ziel (`device`) ist eine zweite Box: Wer sie nicht sieht, schickt die
    Musik nicht dorthin."""
    _hub, client = haus
    koerper = {"time": "07:00", "player": GRUPPE, "device": KUECHE}
    assert client.put("/api/media/alarms", json=koerper, headers=auth(BEWOHNER_ZIMMER)).status_code == 404
    assert client.put("/api/media/alarms", json=koerper, headers=auth(BESITZER)).status_code == 200


def test_favoriten_und_verlauf_nennen_nur_boxen_die_man_sieht(haus):
    hub, client = haus
    in_kueche = _favorit(client, KUECHE)
    ohne_box = _favorit(client, "")
    hub.data.set(
        musik_module.VERLAUF_KEY,
        [
            {"track": "Küchenlied", "artist": "x", "player": KUECHE, "at": 1.0},
            {"track": "Kinderlied", "artist": "x", "player": GRUPPE, "at": 2.0},
        ],
    )
    sichtbar = lambda token: {  # noqa: E731
        f["id"] for f in client.get("/api/media/favorites", headers=auth(token)).json()["favorites"]
    }
    assert sichtbar(BESITZER) == {in_kueche, ohne_box}
    assert sichtbar(BEWOHNER_ZIMMER) == {ohne_box}
    titel = lambda token: [  # noqa: E731
        z["track"] for z in client.get("/api/media/history", headers=auth(token)).json()["history"]
    ]
    assert set(titel(BESITZER)) == {"Küchenlied", "Kinderlied"}
    assert titel(BEWOHNER_ZIMMER) == ["Kinderlied"]
    # Und löschen lässt sich der Favorit einer fremden Box auch nicht.
    assert client.delete(f"/api/media/favorites/{in_kueche}", headers=auth(BEWOHNER_ZIMMER)).status_code == 404
    legen = client.post(
        "/api/media/favorites", json={"kind": "station", "name": "x", "player": KUECHE}, headers=auth(BEWOHNER_ZIMMER)
    )
    assert legen.status_code == 404


def test_ein_wecker_prueft_auch_sein_ziel_nicht_nur_den_spieler(haus):
    """Die Mutation «ziel_pruefen aus set_alarm» blieb ohne diesen Fall unbemerkt."""
    _hub, client = haus
    ziel = client.put(
        "/api/media/alarms", json={"time": "07:00", "player": GRUPPE, "device": "demo.speaker_kitchen"},
        headers=auth(KIND_ZIMMER),
    )
    assert ziel.status_code == 404


def test_eine_nachricht_aufs_band_traegt_nur_die_geprueften_boxen(haus, spion):
    """Beim Heimgruss wird später ohne Anfrage gespielt: Gespeichert wird, was das
    Urteil erlaubt - bei «alle» die sichtbaren Boxen, nie eine leere Liste (die
    Sprachausgabe läse sie als alle)."""
    hub, client = haus
    antwort = client.post(
        "/api/heimgruss/voice", content=b"x" * 2000,
        headers=auth(BEWOHNER_ZIMMER, **{"Content-Type": "audio/webm"}),
    )
    assert antwort.status_code == 200, antwort.text
    (eintrag,) = hub.data.get(heimgruss.KEY)
    assert eintrag["speakers"] == [GRUPPE]


# ── Das Zugriffsprotokoll der Durchsage ─────────────────────────────────────


def test_eine_durchsage_die_scheitert_steht_nicht_im_zugriffsprotokoll(haus, monkeypatch):
    """Sie hat niemanden angesprochen; das Protokoll (Grenze 1000 Zeilen) füllte sich
    sonst mit Durchsagen, die es nie gab."""
    hub, client = haus

    async def kaputt(*_args, **_kwargs):
        raise HomePilotError("Sprachausgabe nicht installiert")

    monkeypatch.setattr(say, "speak", kaputt)
    monkeypatch.setattr(say, "play_audio", kaputt)
    monkeypatch.setattr(sprachnotiz, "pruefen", lambda audio: None)
    say.remember_base(hub, "http://10.0.0.5:8123")
    assert durchsagen(client, BESITZER, [KUECHE]).status_code == 400
    assert sprachnotiz_senden(client, BESITZER, [KUECHE]).status_code == 400
    assert [z for z in hub.audit.entries() if "durchsage" in z["command"]] == []


def test_im_testmodus_stehen_nur_die_genannten_boxen_im_protokoll(haus, spion):
    hub, client = haus
    assert durchsagen(client, PROBE, [KUECHE]).status_code == 200
    zeilen = [z for z in hub.audit.entries() if "durchsage" in z["command"]]
    assert {z["entity_id"] for z in zeilen} == {KUECHE}
    assert all("(Testmodus)" in z["command"] for z in zeilen)


def test_das_probierkonto_mit_raumschranke_bekommt_an_eine_fremde_box_dasselbe_404(haus, spion):
    """Erst die Boxen, dann der Testmodus: Sonst lernte das Probierkonto «200» für
    eine Box, die ein echtes Konto mit derselben Schranke nie erreicht."""
    hub, client = haus
    for weg in (
        lambda token: durchsagen(client, token, [KUECHE]),
        lambda token: sprachnotiz_senden(client, token, [KUECHE]),
    ):
        assert weg(BEWOHNER_ZIMMER).status_code == 404
        assert weg(PROBE_ZIMMER).status_code == 404
    assert durchsagen(client, PROBE_ZIMMER, [GRUPPE]).status_code == 200
    assert [z for z in hub.audit.entries() if "durchsage" in z["command"]
            and z["entity_id"] == KUECHE] == []


# ── Die Adresse: Nachbesserungen ────────────────────────────────────────────


@pytest.mark.parametrize(
    "adresse",
    [
        "http://evil",
        "http://evil:8080",
        "http://ai",
        "http://134744072",  # liest ein Browser als 8.8.8.8
        "http://0x08080808",
        "http://0177.0.0.1",
        "http://localhost:8123",  # keine Box erreicht den Hub dort
        "http://127.0.0.1:8123",
        "http://[::1]:8123",
        "http://169.254.169.254",  # Link-Local, Metadaten-Dienst der Wolken
        "http://[fe80::1]",
    ],
)
def test_diese_adressen_merkt_sich_der_hub_nicht_auch_nicht_als_einzelnes_wort(adresse):
    assert say.adresse_lernbar(adresse) is False


@pytest.mark.parametrize("adresse", ["http://homepilot:8123", "http://homepilot-hub", "http://hub", "http://192.168.1.5"])
def test_feste_einzelnamen_und_heimnetzadressen_bleiben_lernbar(adresse):
    assert say.adresse_lernbar(adresse) is True


def test_der_eigene_rechnername_ist_lernbar(monkeypatch):
    monkeypatch.setattr(say, "_eigener_name", lambda: "wohnzimmer-pc")
    assert say.adresse_lernbar("http://wohnzimmer-pc:8123")
    assert not say.adresse_lernbar("http://anderer-pc:8123")


def test_eine_gemerkte_schleifenadresse_gilt_weiter_aber_wird_nicht_gelernt(haus):
    """Tests und Entwicklungsaufbauten, in denen die Boxen auf demselben Rechner
    laufen, merken sich die Adresse roh - das Lesen lässt sie durch."""
    hub, _client = haus
    say.remember_base(hub, "http://127.0.0.1:18191")
    assert say.base_url(hub) == "http://127.0.0.1:18191"
    assert say.adresse_lernbar("http://127.0.0.1:18191", loopback=True)
    assert not say.adresse_lernbar("http://127.0.0.1:18191")


def test_ein_besitzer_ueber_localhost_ueberschreibt_die_gute_adresse_nicht(haus, spion):
    hub, client = haus
    assert durchsagen(client, BESITZER, [KUECHE], Host="192.168.1.20:8123").status_code == 200
    assert say.base_url(hub) == "http://192.168.1.20:8123"
    durchsagen(client, BESITZER, [KUECHE], Host="localhost:8123")
    client.get("/api/me", headers=auth(BESITZER, Host="localhost:8123"))
    assert say.base_url(hub) == "http://192.168.1.20:8123"
    # Und für die einzelne Durchsage gilt die gemerkte, nicht die der Schleife.
    assert spion.aufrufe[-1]["base"] == "http://192.168.1.20:8123"


def test_das_probierkonto_lernt_auch_aus_einer_heimnetzadresse_nichts(haus, spion):
    """Der Fall der Maskierung: Mit einer fremden Adresse scheiterte das Probierkonto
    schon an der Adresse, nicht an seiner eigenen Regel."""
    hub, client = haus
    for aufruf in (
        lambda: durchsagen(client, PROBE, [KUECHE], Host="192.168.1.20:8123"),
        lambda: client.post("/api/timers", json={"minutes": 1, "text": "x"}, headers=auth(PROBE, Host="192.168.1.20:8123")),
        lambda: client.get("/api/me", headers=auth(PROBE, Host="192.168.1.20:8123")),
        lambda: client.get("/api/beamer", headers=auth(PROBE, Host="192.168.1.20:8123")),
    ):
        aufruf()
    assert hub.data.get("hub_base") == []


def test_der_besitzer_lernt_die_adresse_schon_beim_oeffnen_der_app(haus):
    """Klingelton, Heimgruss und der Countdown der Alarmanlage sprechen ohne Anfrage:
    Früher lernte jeder bei jeder Anfrage; jetzt lernt der Besitzer an `/api/me` -
    nicht erst, wenn er zufällig einen Timer stellt."""
    hub, client = haus
    assert hub.data.get("hub_base") == []
    for token in (BEWOHNER, KIND, GAST, PROBE, BEWOHNER_ZIMMER):
        client.get("/api/me", headers=auth(token, Host="192.168.1.20:8123"))
    assert hub.data.get("hub_base") == []
    client.get("/api/me", headers=auth(BESITZER, Host="evil.example"))
    assert hub.data.get("hub_base") == []
    assert client.get("/api/me", headers=auth(BESITZER, Host="192.168.1.20:8123")).status_code == 200
    assert say.base_url(hub) == "http://192.168.1.20:8123"


def test_die_warnung_ueber_eine_ungueltige_gemerkte_adresse_kommt_einmal_nicht_bei_jedem_aufruf(haus, caplog):
    hub, _client = haus
    say._GEWARNT.clear()
    hub.data.set("hub_base", [{"url": "http://evil.example:80"}])
    with caplog.at_level("WARNING", logger="homepilot.core.say"):
        for _ in range(5):
            assert say.base_url(hub) is None
    warnungen = [r for r in caplog.records if "Gemerkte Hub-Adresse" in r.getMessage()]
    assert len(warnungen) == 1


def test_der_satz_zur_unbekannten_adresse_nennt_die_wege_die_wirklich_lernen():
    assert "push.public_url" in say.ADRESSE_UNBEKANNT
    assert "öffentlichen Namen" in say.ADRESSE_UNBEKANNT


# ── Nachbesserung (3): die Wege, die die zweite Runde noch offen fand ───────


def test_ein_favorit_hinter_einer_unsichtbaren_box_laesst_sich_nicht_per_kennung_ueberschreiben(haus):
    """Beim Wecker war die Lücke zu; beim Favoriten fehlte dieselbe Prüfung: Ein
    Kind mit Raumschranke machte aus dem Favoriten der Küchenbox einen eigenen."""
    _hub, client = haus
    kennung = _favorit(client, KUECHE)
    antwort = client.post(
        "/api/media/favorites",
        json={"kind": "station", "name": "GEHACKT", "id": kennung},
        headers=auth(KIND_ZIMMER),
    )
    assert antwort.status_code == 404
    favoriten = client.get("/api/media/favorites", headers=auth(BESITZER)).json()["favorites"]
    assert [(f["id"], f["name"], f["player"]) for f in favoriten] == [(kennung, "SRF 3", KUECHE)]
    # Wer die Box sieht, überschreibt seinen eigenen - und das Probierkonto
    # bekommt dieselbe Antwort wie ein echtes Konto derselben Schranke.
    assert client.post(
        "/api/media/favorites",
        json={"kind": "station", "name": "Neu", "id": kennung, "player": KUECHE},
        headers=auth(BESITZER),
    ).status_code == 200
    assert client.post(
        "/api/media/favorites",
        json={"kind": "station", "name": "x", "id": kennung},
        headers=auth(PROBE_ZIMMER),
    ).status_code == 404


def test_das_probierkonto_bekommt_am_wecker_bei_falscher_uhrzeit_dasselbe_400_wie_ein_echtes_konto(haus):
    """Sonst lernte es «25:99 geht» - ein Verhalten, das für echte Konten nicht gilt."""
    _hub, client = haus
    falsch = {"time": "25:99", "player": KUECHE}
    echt = client.put("/api/media/alarms", json=falsch, headers=auth(BESITZER))
    probe = client.put("/api/media/alarms", json=falsch, headers=auth(PROBE))
    assert echt.status_code == probe.status_code == 400
    assert echt.json()["detail"] == probe.json()["detail"]
    gut = client.put("/api/media/alarms", json={"time": "07:00", "player": KUECHE}, headers=auth(PROBE))
    assert gut.status_code == 200 and gut.json()["sandbox"] is True


def test_ein_favorit_den_man_nicht_sieht_startet_mit_derselben_antwort_wie_ein_unbekannter(haus):
    """Sonst verriete der Unterschied («Dafür bräuchte es Radio» gegen «gibt es nicht
    mehr»), dass es die Kennung gibt."""
    _hub, client = haus
    fremd = _favorit(client, KUECHE)
    antworten = {
        kennung: client.post(f"/api/media/favorites/{kennung}/play", headers=auth(BEWOHNER_ZIMMER))
        for kennung in (fremd, "gibt-es-nicht")
    }
    assert {a.status_code for a in antworten.values()} == {404}
    assert antworten[fremd].json() == antworten["gibt-es-nicht"].json()


def test_ein_favorit_mit_unsichtbarem_ziel_startet_nicht_obwohl_der_spieler_sichtbar_ist(haus):
    """Ohne `ziel_pruefen` in `play_favorite` liefe die Musik auf einer Box, die diese
    Person nicht bedienen darf."""
    hub, client = haus
    kennung = client.post(
        "/api/media/favorites",
        json={"kind": "station", "name": "x", "player": GRUPPE, "device": KUECHE},
        headers=auth(BESITZER),
    ).json()["id"]
    # Der Favorit nennt eine fremde Box als Ziel: Er ist für diese Person unsichtbar.
    assert client.post(f"/api/media/favorites/{kennung}/play", headers=auth(BEWOHNER_ZIMMER)).status_code == 404
    # Der Favorit selbst ist sichtbar (Spieler im eigenen Zimmer, kein festes
    # Ziel) - aber wer das Ziel nachreicht (`?device=`), schickt die Musik auf
    # eine Box, die er nicht bedienen darf.
    client.portal.call(
        hub.registry.add,
        Entity(
            id="demo.radio_kinderzimmer",
            kind=EntityKind.MEDIA_PLAYER,
            name="Radio Kinderzimmer",
            integration="demo",
            state={"state": "idle"},
            commands=["play_radio"],
            room="Kinderzimmer",
        ),
    )
    eigener = client.post(
        "/api/media/favorites",
        json={"kind": "station", "name": "y", "player": "demo.radio_kinderzimmer"},
        headers=auth(BEWOHNER_ZIMMER),
    ).json()["id"]
    umleiten = client.post(
        f"/api/media/favorites/{eigener}/play", params={"device": KUECHE}, headers=auth(BEWOHNER_ZIMMER)
    )
    assert umleiten.status_code == 404, umleiten.text


def test_die_wartenden_lautstaerkewuensche_nennen_nur_boxen_die_man_sieht(haus):
    """Jede Zeile trägt eine Kennung - die Liste verriet fremde Boxen."""
    hub, client = haus
    hub.data.set(
        "ton_nachtrag",
        [
            {"entity_id": KUECHE, "volume": 20, "source": {}, "at": 1.0},
            {"entity_id": GRUPPE, "volume": 30, "source": {}, "at": 2.0},
        ],
    )
    assert [z["entity_id"] for z in hub.ton.nachtrag()] == [KUECHE, GRUPPE], "Aufbau des Tests"
    kennungen = lambda token: [  # noqa: E731
        z["entity_id"] for z in client.get("/api/media/settings", headers=auth(token)).json()["pending"]
    ]
    assert kennungen(BESITZER) == [KUECHE, GRUPPE]
    assert kennungen(BEWOHNER_ZIMMER) == [GRUPPE]
    antwort = client.put("/api/media/settings", json={"duck": True}, headers=auth(BEWOHNER_ZIMMER))
    assert [z["entity_id"] for z in antwort.json()["pending"]] == [GRUPPE]


# Die Klingelton-Probe: dieselbe Frage wie die Durchsage


class _Klingelspion:
    def __init__(self) -> None:
        self.aufrufe: list[dict] = []

    async def abspielen(self, sound=None, speakers=None, nacht=True):
        self.aufrufe.append({"sound": sound, "speakers": speakers, "nacht": nacht})
        return ["Box"]


@pytest.fixture
def klingel(haus, monkeypatch):
    hub, client = haus
    spion = _Klingelspion()
    monkeypatch.setattr(hub.ton, "klingelton_abspielen", spion.abspielen)
    return client, spion, hub


@pytest.mark.parametrize(
    ("konto", "erwartet"),
    [
        ("besitzer", 200),
        ("bewohner", 200),
        ("teilzeit_offen", 200),
        ("kind", 403),
        ("kind_zimmer", 403),
        ("gast", 403),
        ("gast_boxen", 403),
        ("probe", 200),
    ],
)
def test_die_klingeltonprobe_spielt_nur_fuer_wen_durchsagen_darf(klingel, konto, erwartet):
    client, spion, _hub = klingel
    antwort = client.post("/api/push/doorbell-sound/test", json={"speakers": [KUECHE]}, headers=auth(KONTEN[konto]))
    assert antwort.status_code == erwartet, antwort.text
    spielt = konto in ("besitzer", "bewohner", "teilzeit_offen")
    assert [a["speakers"] for a in spion.aufrufe] == ([[KUECHE]] if spielt else [])
    if konto == "probe":
        assert antwort.json()["sandbox"] is True


def test_die_klingeltonprobe_erreicht_mit_raumschranke_nur_die_sichtbaren_boxen(klingel):
    client, spion, hub = klingel
    fremd = client.post("/api/push/doorbell-sound/test", json={"speakers": [KUECHE]}, headers=auth(BEWOHNER_ZIMMER))
    assert fremd.status_code == 404
    unbekannt = client.post("/api/push/doorbell-sound/test", json={"speakers": ["gibt.es.nicht"]}, headers=auth(BEWOHNER_ZIMMER))
    assert unbekannt.status_code == 404
    assert spion.aufrufe == []
    assert client.post("/api/push/doorbell-sound/test", json={"speakers": [GRUPPE]}, headers=auth(BEWOHNER_ZIMMER)).status_code == 200
    # Ohne Angabe gilt die gespeicherte Wahl - und die wird ebenso geprüft.
    hub.data.set(klingelton.DATA_KEY, [{"sound": klingelton.STANDARD, "speakers": [KUECHE]}])
    spion.aufrufe.clear()
    assert client.post("/api/push/doorbell-sound/test", json={}, headers=auth(BEWOHNER_ZIMMER)).status_code == 404
    assert spion.aufrufe == []
    # Das ganze Haus spielt wie bisher die gespeicherte Wahl (speakers=None).
    assert client.post("/api/push/doorbell-sound/test", json={}, headers=auth(BESITZER)).status_code == 200
    assert [a["speakers"] for a in spion.aufrufe] == [None]


def test_die_klingeltonprobe_ohne_gewaehlte_box_bleibt_still_auch_im_testmodus(klingel):
    """«Keine Box gewählt» heisst still, nicht alle (Kopf von klingelton.py)."""
    client, spion, _hub = klingel
    for token in (BESITZER, PROBE, BEWOHNER_ZIMMER):
        antwort = client.post("/api/push/doorbell-sound/test", json={"speakers": []}, headers=auth(token))
        assert antwort.status_code == 400, token
    assert spion.aufrufe == []


# Der Probealarm der Brandmeldeanlage


class _Brandanlage:
    name = "brand"

    def __init__(self) -> None:
        self.ausgeloest: list[str] = []

    async def teardown(self) -> None:
        return None

    async def probealarm(self, by=""):
        self.ausgeloest.append(by)
        return {"ok": True}


@pytest.mark.parametrize(
    ("konto", "erwartet", "ausgeloest"),
    [
        ("besitzer", 200, True),
        ("bewohner", 200, True),
        ("teilzeit_offen", 200, True),
        ("bewohner_zimmer", 200, True),
        ("kind", 403, False),
        ("kind_zimmer", 403, False),
        ("gast", 403, False),
        ("gast_boxen", 403, False),
        ("probe", 200, False),
    ],
)
def test_den_probealarm_loest_nur_ein_hausbewohner_aus_das_probierkonto_wird_angenommen(
    haus, konto, erwartet, ausgeloest
):
    """Er weckt das ganze Haus: Push an alle, Ton auf allen Boxen, Schaltbefehle ohne
    Kindersperre. Gast, Kind und Probierkonto lösten ihn bis dahin alle aus."""
    hub, client = haus
    anlage = _Brandanlage()
    hub.integrations._integrations["brand"] = anlage
    antwort = client.post("/api/brand/probealarm", headers=auth(KONTEN[konto]))
    assert antwort.status_code == erwartet, antwort.text
    assert bool(anlage.ausgeloest) is ausgeloest
    if konto == "probe":
        assert antwort.json()["sandbox"] is True


def test_quittieren_und_stummschalten_der_brandanlage_bleiben_fuer_jeden_der_es_hoert(haus):
    """Die Ausnahme gilt der Taste «Probealarm», nicht dem echten Fall: Wer nachts vom
    Melder geweckt wird, muss quittieren können."""
    hub, client = haus

    class _Anlage(_Brandanlage):
        async def quittieren(self, by=""):
            return {"ok": True}

        async def stumm(self, by=""):
            return {"ok": True}

    hub.integrations._integrations["brand"] = _Anlage()
    for token in (KIND, GAST, BEWOHNER):
        assert client.post("/api/brand/quittieren", headers=auth(token)).status_code == 200
        assert client.post("/api/brand/stumm", headers=auth(token)).status_code == 200


# Die Timer-Liste trägt keine Kennungen fremder Boxen


def test_die_timerliste_der_app_nennt_keine_boxen_und_kein_sprechen(haus, spion):
    """Der Eintrag trägt `ziele` (Kennungen der Boxen des Starters): Ein Gast oder
    Kind sah so Boxen, die für sie unsichtbar sind."""
    hub, client = haus
    gestellt = client.post("/api/timers", json={"minutes": 5, "text": "Pasta"}, headers=auth(BEWOHNER_ZIMMER))
    assert gestellt.status_code == 200, gestellt.text
    assert "ziele" not in gestellt.json()["timer"] and "sprechen" not in gestellt.json()["timer"]
    for token in (BESITZER, GAST, KIND, PROBE, BEWOHNER_ZIMMER):
        liste = client.get("/api/timers", headers=auth(token))
        assert liste.status_code == 200
        assert liste.json()["timers"], token
        for timer in liste.json()["timers"]:
            assert "ziele" not in timer and "sprechen" not in timer, token
    # Im Hub bleibt beides: Beim Ablauf spricht der Timer nur dort, wo er darf.
    (innen,) = hub.timers.list()
    assert innen["ziele"] == [GRUPPE] and innen["sprechen"] is True
    (gespeichert,) = hub.data.get(timers_module.STORE_KEY)
    assert gespeichert["ziele"] == [GRUPPE]
    verlaengert = client.post(f"/api/timers/{innen['id']}/verlaengern", headers=auth(BESITZER))
    assert "ziele" not in verlaengert.json()["timer"]
    assert all("ziele" not in t for t in verlaengert.json()["timers"])


def test_die_probe_eines_timers_nennt_keine_boxen(haus):
    _hub, client = haus
    antwort = client.post("/api/timers", json={"minutes": 5, "text": "x"}, headers=auth(PROBE))
    assert antwort.json()["sandbox"] is True
    assert "ziele" not in antwort.json()["timer"] and "sprechen" not in antwort.json()["timer"]


def test_oeffentlich_nimmt_nur_die_felder_des_hubs_heraus():
    eintrag = timers_module.neuer_eintrag(5, "x", "y", 0.0, sprechen=True, ziele=["a.b"])
    assert set(eintrag) - set(timers_module.oeffentlich(eintrag)) == {"sprechen", "ziele"}


# Die Hub-Adresse folgt nicht dem zuletzt öffnenden Gerät


@pytest.mark.parametrize(
    ("alt", "neu", "ersetzt"),
    [
        ("http://192.168.1.50:8000", "http://100.64.1.2:8000", False),  # Heimnetz vor VPN
        ("http://100.64.1.2:8000", "http://192.168.1.50:8000", True),  # besser ersetzt schlechter
        ("http://192.168.1.50:8000", "http://192.168.1.51:8000", True),  # gleich gut: aktuell gilt
        ("http://100.64.1.2:8000", "http://100.64.9.9:8000", True),
        ("http://192.168.1.50:8000", "https://haus.example.ch", False),  # Heimnetz vor eingestellt
        ("https://haus.example.ch", "http://192.168.1.50:8000", True),
        ("https://haus.example.ch", "http://100.64.1.2:8000", False),
    ],
)
def test_eine_schlechtere_adresse_ersetzt_keine_bessere(tmp_path, alt, neu, ersetzt):
    with laufend(tmp_path, push={"public_url": "https://haus.example.ch"}) as (hub, _client):
        say.remember_base(hub, alt)
        besitzer = hub.users.by_token(BESITZER)
        say.adresse_lernen(hub, besitzer, neu)
        assert say.base_url(hub) == (neu if ersetzt else alt)


def test_ein_besitzer_der_zwischen_heimnetz_und_tailscale_wechselt_schreibt_die_datendatei_nicht_neu(haus, monkeypatch):
    """Gemessen: LAN, VPN, LAN, VPN schrieb viermal `hub_base` - und unterwegs stand eine
    Adresse da, die keine Box zuhause erreicht."""
    hub, client = haus
    schreibungen: list[str] = []
    echt = hub.data.set

    def merken(schluessel, wert):
        if schluessel == "hub_base":
            schreibungen.append(str(wert))
        return echt(schluessel, wert)

    monkeypatch.setattr(hub.data, "set", merken)
    for host in ("192.168.1.50:8000", "100.64.1.2:8000", "192.168.1.50:8000", "100.64.1.2:8000"):
        client.get("/api/me", headers=auth(BESITZER, Host=host))
        assert say.base_url(hub) == "http://192.168.1.50:8000"
    assert len(schreibungen) == 1


def test_nur_der_besitzer_lernt_aus_einer_heimnetzadresse_jedes_andere_konto_nicht(haus):
    """Die Rollenprüfung wird hier an einer *gültigen* Adresse bewiesen: Mit einem
    fremden Host scheiterte jede Rolle schon an der Adresse und die Prüfung der Rolle
    blieb ungeprüft."""
    hub, client = haus
    for name, token in KONTEN.items():
        if name == "besitzer":
            continue
        hub.data.set("hub_base", [])
        client.get("/api/me", headers=auth(token, Host="192.168.1.20:8123"))
        client.post("/api/timers", json={"minutes": 1, "text": "x"}, headers=auth(token, Host="192.168.1.20:8123"))
        assert hub.data.get("hub_base") == [], name
    client.get("/api/me", headers=auth(BESITZER, Host="192.168.1.20:8123"))
    assert say.base_url(hub) == "http://192.168.1.20:8123"


def test_der_satz_zur_unbekannten_adresse_verspricht_nicht_dass_public_url_allein_genuegt():
    assert "einmal als Besitzer" in say.ADRESSE_UNBEKANNT
    assert "push.public_url" in say.ADRESSE_UNBEKANNT


# Mutationen der zweiten Runde, die ungemerkt überlebten


def test_jarvis_durchsage_ohne_nennung_erreicht_mit_raumschranke_nur_die_sichtbaren_boxen(haus, spion, monkeypatch):
    """`speakers=urteil.ziele` statt `boxen or None`: Eine leere Liste hiesse für die
    Sprachausgabe «alle» - ein Bewohner mit Raumschranke erreichte jede Box."""
    hub, client = haus
    _jarvis_stub(hub, monkeypatch, [("durchsage", {"text": "Hallo", "lautsprecher": []})])
    client.post("/api/jarvis", json={"text": "x"}, headers=auth(BEWOHNER_ZIMMER))
    assert [a["speakers"] for a in spion.aufrufe] == [[GRUPPE]]


def test_das_probierkonto_stellt_mit_unbekanntem_spieler_keinen_wecker(haus):
    """Probierkonto ohne Raumschranke: Der Spieler ist dem Hub unbekannt, das Urteil
    der Box entfällt - der Wecker darf trotzdem nicht wirklich gestellt werden."""
    _hub, client = haus
    antwort = client.put("/api/media/alarms", json={"time": "07:00", "player": "gibt.es.nicht"}, headers=auth(PROBE))
    assert antwort.status_code == 200 and antwort.json()["sandbox"] is True
    assert client.get("/api/media/alarms", headers=auth(BESITZER)).json()["alarms"] == []


def test_eine_durchsage_an_eine_unbekannte_kennung_ist_mit_schranke_dasselbe_404_wie_an_eine_fremde_box(haus, spion):
    """Sonst unterschiede ein «400 Kein Lautsprecher» bekannte von unbekannter Box."""
    _hub, client = haus
    for token in (BEWOHNER_ZIMMER, PROBE_ZIMMER):
        fremd = durchsagen(client, token, [KUECHE])
        unbekannt = durchsagen(client, token, ["gibt.es.nicht"])
        assert fremd.status_code == unbekannt.status_code == 404, token
    assert spion.aufrufe == []


# Die Senderliste des Hauses (TuneIn)


def test_das_probierkonto_aendert_die_senderliste_nicht_und_ein_gast_auch_nicht(tmp_path):
    with laufend(tmp_path, integrations=[{"integration": "demo"}, {"integration": "tunein", "stations": ["SRF 3"]}]) as (_hub, client):
        namen = lambda token: [  # noqa: E731
            s["name"] for s in client.get("/api/radio/stations", headers=auth(token)).json()["stations"]
        ]
        assert client.post("/api/radio/stations", json={"name": "Radio Pilatus"}, headers=auth(GAST)).status_code == 403
        probe = client.post("/api/radio/stations", json={"name": "Radio Pilatus"}, headers=auth(PROBE))
        assert probe.status_code == 200 and probe.json()["sandbox"] is True
        assert namen(BESITZER) == ["SRF 3"]
        # Geprüft wird trotzdem: ein Sender ohne Namen scheitert wie im Ernst.
        assert client.post("/api/radio/stations", json={"name": " "}, headers=auth(PROBE)).status_code == 400
        # Wirklich anlegen und löschen darf, wer hier wohnt.
        assert client.post("/api/radio/stations", json={"name": "Radio Pilatus"}, headers=auth(BEWOHNER)).status_code == 200
        assert namen(BESITZER) == ["SRF 3", "Radio Pilatus"]
        assert client.delete("/api/radio/stations/Radio Pilatus", headers=auth(GAST)).status_code == 403
        weg = client.delete("/api/radio/stations/Radio Pilatus", headers=auth(PROBE))
        assert weg.status_code == 200 and weg.json()["sandbox"] is True
        assert namen(BESITZER) == ["SRF 3", "Radio Pilatus"]
        assert client.delete("/api/radio/stations/Nicht gemerkt", headers=auth(PROBE)).status_code == 404
        assert client.delete("/api/radio/stations/Radio Pilatus", headers=auth(BEWOHNER)).status_code == 200
        assert namen(BESITZER) == ["SRF 3"]


# ── Der Lautstärkeplan: gilt fürs ganze Haus, nennt aber Boxen ──────────────

_PLAN = {
    "plans": [
        {"entities": [KUECHE], "steps": [{"at": "00:00", "volume": 99}]},
        {"entities": [KUECHE, GRUPPE], "steps": [{"at": "00:00", "volume": 40}]},
        {"entities": [], "steps": [{"at": "00:00", "volume": 30}]},
    ]
}


def test_der_lautstaerkeplan_nennt_wem_er_nicht_gehoert_keine_fremde_box(haus):
    hub, client = haus
    assert client.put("/api/media/volumeplan", json=_PLAN, headers=auth(BESITZER)).status_code == 200
    for token in (KIND_ZIMMER, BEWOHNER_ZIMMER, PROBE_ZIMMER):
        antwort = client.get("/api/media/volumeplan", headers=auth(token)).json()
        gesehen = {k for p in antwort["plans"] for k in p["entities"]}
        # Die Küchenbox liegt im Kinderzimmer-Konto ausserhalb der Schranke.
        assert KUECHE not in gesehen, token
        assert len(antwort["now"]) == len(antwort["plans"])
    # Wer die Gruppe im Zimmer hat, sieht den zweiten Plan - ohne die Küche darin.
    zimmer = client.get("/api/media/volumeplan", headers=auth(KIND_ZIMMER)).json()["plans"]
    assert [p["entities"] for p in zimmer] == [[GRUPPE], []]
    # Der Plan ohne Nennung gilt allen Boxen und nennt keine: bleibt sichtbar.
    # Der erste Plan nannte nur die Küche und fehlt ganz.
    besitzer = client.get("/api/media/volumeplan", headers=auth(BESITZER)).json()["plans"]
    assert [p["entities"] for p in besitzer] == [[KUECHE], [KUECHE, GRUPPE], []]


def test_wer_nur_seine_zimmer_hat_stellt_den_lautstaerkeplan_nicht(haus):
    hub, client = haus
    client.put("/api/media/volumeplan", json=_PLAN, headers=auth(BESITZER))
    vorher = client.get("/api/media/volumeplan", headers=auth(BESITZER)).json()["plans"]
    for token in (KIND_ZIMMER, BEWOHNER_ZIMMER, BEWOHNER_GARTEN, PROBE_ZIMMER):
        antwort = client.put("/api/media/volumeplan", json={"plans": []}, headers=auth(token))
        assert antwort.status_code == 403, token
        assert "Raumschranke" in antwort.json()["detail"]
    assert client.get("/api/media/volumeplan", headers=auth(BESITZER)).json()["plans"] == vorher
    # Ein Kind ohne Raumliste sieht das ganze Haus: Für es ändert sich nichts
    # (die Raumliste ist der Schnitt, nicht die Rolle).
    assert client.put("/api/media/volumeplan", json=_PLAN, headers=auth(KIND)).status_code == 200


def test_der_lautstaerkeplan_bleibt_fuer_besitzer_bewohner_und_probierkonto_wie_er_war(haus):
    hub, client = haus
    for token in (BESITZER, BEWOHNER):
        antwort = client.put("/api/media/volumeplan", json=_PLAN, headers=auth(token))
        assert antwort.status_code == 200 and antwort.json().get("sandbox") is None
    gelesen = client.get("/api/media/volumeplan", headers=auth(BEWOHNER)).json()["plans"]
    assert len(gelesen) == 3 and gelesen[0]["entities"] == [KUECHE]
    probe = client.put("/api/media/volumeplan", json={"plans": []}, headers=auth(PROBE))
    assert probe.status_code == 200 and probe.json()["sandbox"] is True
    assert len(client.get("/api/media/volumeplan", headers=auth(BESITZER)).json()["plans"]) == 3
