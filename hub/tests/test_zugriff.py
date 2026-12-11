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
from homepilot.core import cliparchiv, say, sprachnotiz, zugriff
from homepilot.core.config import ApiConfig, HubConfig
from homepilot.core.entity import Entity, EntityKind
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
    alle = zugriff.urteil_durchsage(kind, boxen, None, kinder_erlaubt=True)
    assert alle.frei and alle.ziele == ["demo.eigen"]
    fremd = zugriff.urteil_durchsage(kind, boxen, ["demo.fremd"], kinder_erlaubt=True)
    assert fremd.art == zugriff.UNSICHTBAR
    # Ein Kind ohne eigene Zimmer hat keine, in die es rufen dürfte - nicht «überall».
    ohne = zugriff.urteil_durchsage(_user("kind"), boxen, None, kinder_erlaubt=True)
    assert ohne.art == zugriff.KEINE_ZIELE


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
        sprachnotiz_senden(client, token, [KUECHE]),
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
    assert sprachnotiz_senden(client, BEWOHNER_ZIMMER).status_code == 200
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
        ("http://127.0.0.1:8199", True),
        ("http://100.101.102.103:8123", True),  # VPN (Tailscale)
        ("http://[::1]:8123", True),
        ("http://[fd00::1]:8123", True),
        ("http://homepilot.local:8123", True),
        ("http://homepilot:8123", True),
        ("http://testserver", True),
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
