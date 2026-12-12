"""Die Durchsage im 3D-Haus an der Tür des Hubs (Punkt 788): wer was darf, was zur Box geht.

Jeder Test nennt den Fall, gegen den er steht. Die Lautsprecher sind erfunden
(``probecast``): Sie nehmen ``play_url`` an und schreiben auf, was, wann und wie viele
gleichzeitig. Die Stimme ist ein Stummel (keine Bibliothek, kein Netz); der Plan ist klein
und erfunden, mit zwei Etagen.
"""

from __future__ import annotations

import asyncio
import logging
import sys
import threading
import time
import types
from concurrent.futures import ThreadPoolExecutor

import pytest

from homepilot.api import unschreibbar
from homepilot.api.routes import haus3ddurchsage as routen
from homepilot.core import haus3d, haus3ddurchsage, say
from homepilot.core.entity import Entity, EntityKind
from homepilot.core.haus3dplan import leerer_plan
from homepilot.core.integration import Integration

from .test_haus3d_api import (
    BESITZER,
    BEWOHNER,
    GAST,
    KIND,
    KIND_ZIMMER,
    PROBE,
    auth,
    laufend,
)

BEWOHNER_KUECHE = "t-bewohner-kueche"
WAND = "t-wand"
FREMD = "t-fremd"

NUTZER = [
    {"name": "Stefan", "role": "besitzer", "token": BESITZER},
    {"name": "Livia", "role": "bewohner", "token": BEWOHNER},
    {"name": "Karin", "role": "bewohner", "token": BEWOHNER_KUECHE, "rooms": ["Küche"]},
    {"name": "Maja", "role": "kind", "token": KIND},  # keine Raumliste
    {"name": "Noah", "role": "kind", "token": KIND_ZIMMER, "rooms": ["Kinderzimmer"]},
    {"name": "Besuch", "role": "gast", "token": GAST, "features": ["licht", "raeume"]},
    {"name": "Probe", "role": "besitzer", "token": PROBE, "sandbox": True},
    {"name": "Wand", "role": "bewohner", "token": WAND, "shared": True},
]
RAEUME = {"Wohnzimmer": [], "Küche": [], "Kinderzimmer": [], "Büro": [], "Keller": []}

#: Die Boxen: (Kennung, Name, Zimmer).
BOXEN = (
    ("probecast.wohnen", "Box Wohnzimmer", "Wohnzimmer"),
    ("probecast.kueche", "Box Küche", "Küche"),
    ("probecast.kinder", "Box Kinderzimmer", "Kinderzimmer"),
    ("probecast.buero", "Box Büro", "Büro"),
)
WOHNEN, KUECHE, KINDER, BUERO = (kennung for kennung, _n, _r in BOXEN)

#: Ein Satz aus der Liste, und einer, der in keiner steht (Freitext).
LISTENSATZ = "Essen ist fertig!"
FREITEXT = "Bitte den Hund hereinlassen"

#: Der Kinderschalter und die Ruhezeit, wie sie die Seite sendet.
RUHE = {"an": True, "von": "11:00", "bis": "13:00"}


def mittag() -> float:
    """Ein Zeitpunkt um zwölf Uhr, Ortszeit - mitten in ``RUHE``."""
    return time.mktime((2026, 3, 12, 12, 0, 0, 0, 0, -1))


class Attrappe(Integration):
    name = "probecast"

    def __init__(self) -> None:  # noqa: D107 - keine Verbindung, nur ein Protokoll
        self._tasks: list = []
        self._sessions: list = []
        self.befehle: list[tuple[str, str, dict]] = []
        self.ablauf: list[str] = []
        self.dauer = 0.0
        self.laeuft = 0
        self.gleichzeitig = 0
        self.fehler: dict[str, Exception] = {}

    async def setup(self) -> None:  # pragma: no cover - nie aufgerufen
        return None

    async def handle_command(self, entity, command, data):  # type: ignore[override]
        self.laeuft += 1
        self.gleichzeitig = max(self.gleichzeitig, self.laeuft)
        try:
            self.ablauf.append(f"{command}:{entity.id}")
            if entity.id in self.fehler:
                raise self.fehler[entity.id]
            if self.dauer:
                await asyncio.sleep(self.dauer)
            self.befehle.append((entity.id, command, dict(data)))
        finally:
            self.laeuft -= 1

    def play_urls(self) -> list[tuple[str, dict]]:
        return [(box, daten) for box, befehl, daten in self.befehle if befehl == "play_url"]


def zimmer(name: str) -> dict:
    return {
        "id": "r_" + haus3d.bereich_id(name),
        "name": "Raum im Plan",  # der Name im Plan zählt nie
        "area_id": haus3d.bereich_id(name),
        "points": [[0, 0], [3, 0], [3, 3], [0, 3]],
    }


def etage(kennung: str, name: str, *raeume: str) -> dict:
    return {
        "id": kennung, "name": name, "rooms": [zimmer(r) for r in raeume], "walls": [],
        "placements": [], "furniture": [], "openings": [],
    }


@pytest.fixture
def stimme(monkeypatch):
    """Eine Stimme ohne Bibliothek und ohne Netz: gTTS und Piper schreiben auf, was sie hörten."""
    gehoert: dict[str, list[str]] = {"gtts": [], "piper": []}
    monkeypatch.setitem(sys.modules, "gtts", types.ModuleType("gtts"))

    def gtts(text: str) -> bytes:
        gehoert["gtts"].append(text)
        return b"MP3"

    def piper(text: str, voice: str, bin_path: str = "piper") -> bytes:
        gehoert["piper"].append(text)
        return b"WAV"

    monkeypatch.setattr(say, "synthesize", gtts)
    monkeypatch.setattr(say, "synthesize_piper", piper)
    return gehoert


@pytest.fixture
def haus(tmp_path, stimme):
    """Ein laufender Hub mit vier Lautsprechern, einem Fernseher, einer Gruppe und zwei Etagen."""
    with laufend(tmp_path, users=NUTZER, rooms=RAEUME) as (hub, client):
        attrappe = Attrappe()
        hub.integrations._integrations["probecast"] = attrappe
        # Die Lautsprecher der Demo (ohne Zimmer) stünden bei «an alle» mit im Weg dieser Zahlen.
        for demo in ("demo.speaker_kitchen", "demo.speaker_group", "demo.tv_livingroom"):
            client.portal.call(hub.registry.remove, demo)
        # Die gemeinsame Lage: mit eigenem Zustand je Box, wie ihn ein Cast-Lautsprecher meldet.
        weitere = (
            ("probecast.tv", "Fernseher", "Wohnzimmer", {"has_screen": True}),
            ("probecast.gruppe", "Alle Boxen", "Wohnzimmer", {"is_group": True}),
            ("probecast.stumm", "Box Keller", "Keller", {}),
        )
        for kennung, name, raum in BOXEN:
            weitere += ((kennung, name, raum, {}),)
        for kennung, name, raum, zusatz in weitere:
            client.portal.call(
                hub.registry.add,
                Entity(
                    id=kennung, kind=EntityKind.MEDIA_PLAYER, name=name, integration="probecast",
                    room=raum, rooms=[raum],
                    state={"state": "idle", "volume": 35, **zusatz},
                    commands=["play_url", "set_volume", "play", "pause"],
                    available=kennung != "probecast.stumm",
                ),
            )
        plan = {
            **leerer_plan(),
            "floors": [
                etage("eg", "Erdgeschoss", "Wohnzimmer", "Küche", "Kinderzimmer", "Keller"),
                etage("og", "Obergeschoss", "Büro"),
            ],
        }
        antwort = client.post(
            "/api/haus3d/ruf",
            json={"msg": {"type": "neonplan3d/building/save", "building": plan, "base_revision": 0}},
            headers=auth(),
        )
        assert antwort.json()["ok"], antwort.text
        hub.haus3d.uhr = mittag
        # Der Hub merkt sich nur eine Heimnetz-Adresse (Punkt 783): «testserver» wäre keine.
        client.headers["Host"] = "192.168.1.5:8000"
        yield hub, client, attrappe


def lesen(client, token: str = BESITZER):
    return client.get("/api/haus3d/durchsage", headers=auth(token))


def senden(client, token: str, text: str, ziel: dict, **mehr):
    return client.post(
        "/api/haus3d/durchsage",
        json={"text": text, "ziel": ziel, **mehr},
        headers=auth(token),
    )


def raum(*namen: str) -> dict:
    return {"art": "raeume", "raeume": list(namen)}


def alle() -> dict:
    return {"art": "alle"}


def ruhe_setzen(client, name: str, eintrag: dict = RUHE, token: str = BESITZER):
    return client.post(
        "/api/haus3d/durchsage/ruhe", json={"raum": name, **eintrag}, headers=auth(token)
    )


def einschalten(client, an: bool = True):
    antwort = client.post("/api/haus3d/durchsage/einstellung", json={"kinder": an}, headers=auth())
    assert antwort.status_code == 200, antwort.text


def warten_bis(bedingung, sekunden: float = 3.0) -> None:
    ende = time.monotonic() + sekunden
    while not bedingung():
        assert time.monotonic() < ende, "Die Bedingung wurde nicht wahr."
        time.sleep(0.02)


# ── Lesen: was das Blatt sieht ──────────────────────────────────────────────


def test_ohne_token_mit_token_in_der_adresse_und_als_gast_kommt_niemand_hinein(haus):
    _hub, client, _a = haus
    assert client.get("/api/haus3d/durchsage").status_code == 401
    assert client.get("/api/haus3d/durchsage", params={"token": BESITZER}).status_code == 401
    assert lesen(client, GAST).status_code == 403


def test_das_blatt_listet_nur_boxen_die_ein_ziel_sind_nie_fernseher_gruppe_oder_unerreichbare(haus):
    _hub, client, _a = haus
    antwort = lesen(client).json()
    boxen = {b["id"] for r in antwort["raeume"] for b in r["boxen"]}
    assert boxen == {WOHNEN, KUECHE, KINDER, BUERO}
    assert "probecast.tv" not in boxen and "probecast.gruppe" not in boxen
    assert "probecast.stumm" not in boxen


def test_das_blatt_bringt_etagen_mit_der_zuordnung_plan_raum_zu_zimmer_ohne_den_namen_im_plan(haus):
    _hub, client, _a = haus
    etagen = {e["id"]: e for e in lesen(client).json()["etagen"]}
    assert etagen["og"]["raeume"] == ["Büro"]
    assert {p["raum"] for p in etagen["eg"]["plan"]} == {"Wohnzimmer", "Küche", "Kinderzimmer", "Keller"}
    assert "Raum im Plan" not in str(etagen)


def test_ein_bewohner_mit_raumschranke_sieht_fremde_zimmer_weder_als_zimmer_noch_in_einer_etage(haus):
    _hub, client, _a = haus
    antwort = lesen(client, BEWOHNER_KUECHE).json()
    assert [r["name"] for r in antwort["raeume"]] == ["Küche"]
    assert [e["raeume"] for e in antwort["etagen"] if e["id"] == "eg"] == [["Küche"]]
    for fremd in ("Wohnzimmer", "Kinderzimmer", "Büro"):
        assert fremd not in str(antwort), fremd


def test_die_antwort_sagt_wer_was_darf_je_konto(haus):
    _hub, client, _a = haus
    #                   senden ruhe_einrichten ruhe_uebergehen kinder_schalter
    erwartet = {
        BESITZER: (True, True, True, True),
        BEWOHNER: (True, True, True, False),
        # Ein geteiltes Wandtablet übergeht keine Ruhezeit - und stellt sie auch nicht ein.
        WAND: (True, False, False, False),
        KIND_ZIMMER: (False, False, False, False),  # solange der Besitzer es nicht erlaubt hat
        PROBE: (True, False, False, False),
    }
    for token, soll in erwartet.items():
        darf = lesen(client, token).json()["darf"]
        ist = (darf["senden"], darf["ruhe_einrichten"], darf["ruhe_uebergehen"], darf["kinder_schalter"])
        assert ist == soll, token


def test_mit_dem_kinderschalter_darf_ein_kind_senden_und_das_blatt_bietet_es_dann_an(haus):
    _hub, client, _a = haus
    einschalten(client)
    antwort = lesen(client, KIND_ZIMMER).json()
    assert antwort["darf"]["senden"] is True
    assert antwort["max_lautstaerke"] == 70
    assert lesen(client).json()["max_lautstaerke"] == 90


def test_der_kinderschalter_steht_nur_beim_besitzer_in_der_antwort(haus):
    _hub, client, _a = haus
    assert lesen(client).json()["kinder_erlaubt"] is False
    for token in (BEWOHNER, KIND_ZIMMER, PROBE, WAND):
        assert "kinder_erlaubt" not in lesen(client, token).json(), token


def test_ein_kind_sieht_nur_die_festen_saetze_nie_listen_die_es_selbst_schreiben_koennte(haus):
    hub, client, _a = haus
    client.put(
        "/api/prefs",
        json={"prefs": {"durchsage": {"texte": ["Ich darf alles"]}, "durchsageRaeume": {"Küche": ["x"]}}},
        headers=auth(KIND_ZIMMER),
    )
    saetze = lesen(client, KIND_ZIMMER).json()["saetze"]
    assert saetze["standard"] == list(haus3ddurchsage.STANDARDSAETZE)
    assert saetze["meine"] == [] and saetze["raeume"] == {}


def test_ohne_lokale_stimme_meldet_das_blatt_die_saetze_die_der_hub_ablehnen_wuerde(haus, stimme):
    """Zimmersätze und persönliche Sätze sind Freitext und enden ohne Piper in 409 ``keine_stimme``. Das Blatt
    bekommt sie als gesperrt gemeldet (und graut sie aus), statt sie als gewöhnliche Knöpfe anzubieten."""
    hub, client, box = haus
    client.post(
        "/api/haus3d/durchsage/saetze", json={"raum": "Küche", "saetze": ["Der Kaffee ist fertig"]}, headers=auth()
    )
    client.put(
        "/api/prefs", json={"prefs": {"durchsage": {"texte": ["Wir gehen los.", "Pizza ist da"]}}}, headers=auth()
    )
    antwort = lesen(client).json()
    assert antwort["saetze_gesperrt"] == ["Pizza ist da", "Der Kaffee ist fertig"]
    # Genau diese lehnt der Hub ab - und kein anderer.
    for satz in antwort["saetze_gesperrt"]:
        assert senden(client, BESITZER, satz, raum("Küche")).json()["grund"] == "keine_stimme"
    assert senden(client, BESITZER, "Wir gehen los.", raum("Küche")).status_code == 200
    # Was schon einmal gesprochen wurde (Vorrat), geht auch ohne Stimme - das Blatt sperrt es nicht.
    say.store_audio(say.cache_dir(hub), "Pizza ist da", b"VORRAT")
    assert lesen(client).json()["saetze_gesperrt"] == ["Der Kaffee ist fertig"]
    # Mit lokaler Stimme ist nichts gesperrt.
    hub.config.speech = {"engine": "piper", "voice": "de-x"}
    assert lesen(client).json()["saetze_gesperrt"] == []


def test_freitext_moeglich_nur_mit_lokaler_stimme(haus):
    hub, client, _a = haus
    assert lesen(client).json()["freitext_moeglich"] is False
    hub.config.speech = {"engine": "piper", "voice": "de-x"}
    assert lesen(client).json()["freitext_moeglich"] is True


# ── Senden: bis zur Box ─────────────────────────────────────────────────────


def test_eine_durchsage_an_ein_zimmer_erreicht_genau_diese_box_genau_einmal_mit_siebzig(haus, stimme):
    hub, client, box = haus
    antwort = senden(client, BESITZER, LISTENSATZ, raum("Küche"), lautstaerke=70)
    assert antwort.status_code == 200, antwort.text
    assert antwort.json()["gesendet"] == 1 and antwort.json()["ok"] is True
    (kennung, daten), = box.play_urls()
    assert kennung == KUECHE and daten["volume"] == 70
    assert daten["url"].endswith(".mp3") and "/api/broadcast/" in daten["url"]
    assert stimme["gtts"] == [LISTENSATZ]


def test_ohne_lautstaerke_gilt_siebzig_und_nur_die_vier_stufen_sind_erlaubt(haus):
    _hub, client, box = haus
    assert senden(client, BESITZER, LISTENSATZ, raum("Küche")).status_code == 200
    assert box.play_urls()[0][1]["volume"] == 70
    for falsch in (55, "70", 0, True, 100):
        assert senden(client, BESITZER, "Wir gehen los.", raum("Küche"), lautstaerke=falsch).status_code == 422, falsch


def test_der_ton_liegt_unter_einer_zufallsadresse_die_die_box_ohne_anmeldung_holt(haus):
    hub, client, box = haus
    senden(client, BESITZER, LISTENSATZ, raum("Küche"))
    pfad = box.play_urls()[0][1]["url"].split("/api/", 1)[1]
    antwort = client.get("/api/" + pfad)
    assert antwort.status_code == 200 and antwort.content == b"MP3"


def test_die_adresse_kommt_nie_aus_einem_fremden_host_kopf(haus):
    hub, client, box = haus
    antwort = client.post(
        "/api/haus3d/durchsage",
        json={"text": LISTENSATZ, "ziel": raum("Küche")},
        headers={**auth(), "Host": "boese.example"},
    )
    urls = [d["url"] for _b, d in box.play_urls()]
    assert all("boese.example" not in u for u in urls)
    assert antwort.status_code in (200, 409)
    assert say.base_url(hub) is None or "boese.example" not in say.base_url(hub)


def test_an_alle_geht_an_jede_box_aber_nie_an_den_fernseher_oder_die_gruppe(haus):
    _hub, client, box = haus
    antwort = senden(client, BESITZER, LISTENSATZ, alle()).json()
    assert antwort["gesendet"] == 4
    assert {b for b, _d in box.play_urls()} == {WOHNEN, KUECHE, KINDER, BUERO}


def test_ein_lautsprecher_ohne_zimmer_hoert_nur_bei_an_alle_zu(haus):
    hub, client, box = haus
    client.portal.call(
        hub.registry.add,
        Entity(id="probecast.flur", kind=EntityKind.MEDIA_PLAYER, name="Box ohne Zimmer",
               integration="probecast", state={"state": "idle"}, commands=["play_url"]),
    )
    senden(client, BESITZER, LISTENSATZ, raum("Küche"))
    assert {b for b, _d in box.play_urls()} == {KUECHE}
    box.befehle.clear()
    assert senden(client, "t-besitzer", "Wir gehen los.", alle()).json()["gesendet"] == 5
    assert "probecast.flur" in {b for b, _d in box.play_urls()}


def test_eine_etage_erreicht_nur_ihre_zimmer(haus):
    _hub, client, box = haus
    senden(client, BESITZER, LISTENSATZ, {"art": "etage", "etage": "og"})
    assert {b for b, _d in box.play_urls()} == {BUERO}


def test_ein_unbekanntes_ziel_oder_eine_unbekannte_etage_ist_ein_fehler_mit_satz_nie_ein_still_an_alle(haus):
    _hub, client, box = haus
    assert senden(client, BESITZER, LISTENSATZ, {"art": "unsinn"}).status_code == 422
    assert senden(client, BESITZER, LISTENSATZ, {"art": "etage", "etage": "dach"}).status_code == 409
    assert senden(client, BESITZER, LISTENSATZ, raum("Nirgendwo")).status_code == 409
    assert box.befehle == []


def test_ein_zimmer_ohne_lautsprecher_ist_eine_absage_mit_dem_grund(haus):
    _hub, client, box = haus
    antwort = senden(client, BESITZER, LISTENSATZ, raum("Keller"))
    assert antwort.status_code == 409
    assert antwort.json()["uebersprungen"] == [{"raum": "Keller", "grund": "keine_box"}]
    assert box.befehle == []


def test_alle_boxen_werden_gleichzeitig_angesprochen_nicht_nacheinander(haus):
    _hub, client, box = haus
    box.dauer = 0.3
    start = time.monotonic()
    antwort = senden(client, BESITZER, LISTENSATZ, alle())
    dauer = time.monotonic() - start
    assert antwort.json()["gesendet"] == 4
    assert box.gleichzeitig == 4
    assert dauer < 1.0, f"nacheinander wären es 1.2 s gewesen, es dauerte {dauer:.2f}"


def test_nie_mehr_als_acht_boxen_gleichzeitig(haus, monkeypatch):
    hub, client, box = haus
    for n in range(10):
        client.portal.call(
            hub.registry.add,
            Entity(
                id=f"probecast.extra{n}", kind=EntityKind.MEDIA_PLAYER, name=f"Extra {n}",
                integration="probecast", room="Wohnzimmer", rooms=["Wohnzimmer"],
                state={"state": "idle"}, commands=["play_url"],
            ),
        )
    box.dauer = 0.1
    antwort = senden(client, BESITZER, LISTENSATZ, alle()).json()
    assert antwort["gesendet"] == 14
    assert box.gleichzeitig == routen.GLEICHZEITIG == 8


def test_der_zustand_der_box_wird_gemerkt_bevor_der_befehl_die_lautstaerke_aendert(haus):
    hub, client, box = haus
    ereignisse: list[str] = []
    echt = hub.ton.zustand_merken

    def merken(ids):
        ereignisse.append(f"merken:{','.join(ids)}")
        return echt(ids)

    hub.ton.zustand_merken = merken
    box.ablauf = ereignisse
    senden(client, BESITZER, LISTENSATZ, raum("Küche"))
    assert ereignisse[:2] == [f"merken:{KUECHE}", f"play_url:{KUECHE}"]
    assert not any(e.startswith("set_volume") for e in ereignisse), "Die Lautstärke setzt play_url selbst"


def test_nach_der_durchsage_wird_der_alte_zustand_als_eigene_aufgabe_zurueckgestellt(haus):
    hub, client, box = haus
    zurueck: list[dict] = []

    async def merken_zurueck(gemerkt, frist=60.0):
        zurueck.append(gemerkt)

    hub.ton.durchsage_zurueck = merken_zurueck
    senden(client, BESITZER, LISTENSATZ, raum("Küche"))
    warten_bis(lambda: zurueck)
    assert zurueck[0][KUECHE]["volume"] == 35


def test_eine_zweite_durchsage_auf_dieselbe_box_wartet_bis_die_erste_zurueckgestellt_ist(haus):
    hub, client, box = haus
    frei = threading.Event()
    ereignisse: list[str] = []

    async def zurueck(gemerkt, frist=60.0):
        ereignisse.append("zurueck-beginnt")
        while not frei.is_set():
            await asyncio.sleep(0.02)
        ereignisse.append("zurueck-fertig")

    hub.ton.durchsage_zurueck = zurueck
    box.ablauf = ereignisse
    with ThreadPoolExecutor(2) as pool:
        erste = pool.submit(senden, client, BESITZER, LISTENSATZ, raum("Küche"))
        erste.result(timeout=5)
        warten_bis(lambda: "zurueck-beginnt" in ereignisse)
        zweite = pool.submit(senden, client, BESITZER, "Wir gehen los.", raum("Küche"))
        time.sleep(0.4)
        assert ereignisse.count(f"play_url:{KUECHE}") == 1, "Die zweite darf nicht vorher auf die Box"
        frei.set()
        antwort = zweite.result(timeout=10)
    assert antwort.json()["gesendet"] == 1
    assert ereignisse.index("zurueck-fertig") < len(ereignisse) - 1 - ereignisse[::-1].index(f"play_url:{KUECHE}")


def test_eine_box_die_zu_lange_spricht_wird_der_zweiten_durchsage_mit_einem_satz_gemeldet(haus, monkeypatch):
    hub, client, box = haus
    monkeypatch.setattr(routen, "BOXFRIST", 0.3)
    frei = threading.Event()

    async def zurueck(gemerkt, frist=60.0):
        while not frei.is_set():
            await asyncio.sleep(0.02)

    hub.ton.durchsage_zurueck = zurueck
    senden(client, BESITZER, LISTENSATZ, raum("Küche"))
    antwort = senden(client, BESITZER, "Wir gehen los.", raum("Küche")).json()
    frei.set()
    assert antwort["gesendet"] == 0 and antwort["ok"] is False
    assert antwort["fehler"] == [{"box": "Box Küche", "grund": routen.SATZ_BELEGT}]


def test_eine_box_die_fehlt_bringt_die_anderen_nicht_um(haus):
    _hub, client, box = haus
    box.fehler[KUECHE] = RuntimeError("Box antwortet nicht")
    antwort = senden(client, BESITZER, LISTENSATZ, raum("Küche", "Wohnzimmer")).json()
    assert antwort["gesendet"] == 1
    assert [f["box"] for f in antwort["fehler"]] == ["Box Küche"]
    assert {b for b, _d in box.play_urls()} == {WOHNEN}


def test_die_sperre_der_box_ist_nach_einer_gescheiterten_durchsage_wieder_frei(haus, monkeypatch):
    # Eine Box, die den Befehl ablehnt, darf die nächste Durchsage nicht bis zur Frist
    # blockieren: Sonst bliebe sie nach einem einzigen Fehler stumm, bis der Hub neu startet.
    _hub, client, box = haus
    monkeypatch.setattr(routen, "BOXFRIST", 0.3)
    box.fehler[KUECHE] = RuntimeError("Box antwortet nicht")
    erste = senden(client, BESITZER, LISTENSATZ, raum("Küche")).json()
    assert erste["gesendet"] == 0
    del box.fehler[KUECHE]
    zweite = senden(client, BESITZER, "Wir gehen los.", raum("Küche")).json()
    assert zweite["gesendet"] == 1 and zweite["fehler"] == []


def test_doppeltipp_innerhalb_von_drei_sekunden_ist_ein_409_nie_ein_429(haus):
    _hub, client, box = haus
    assert senden(client, BESITZER, LISTENSATZ, raum("Küche")).status_code == 200
    zweite = senden(client, BESITZER, LISTENSATZ, raum("Küche"))
    assert zweite.status_code == 409
    assert zweite.json()["detail"] == haus3ddurchsage.SATZ_DOPPELT
    assert len(box.play_urls()) == 1
    # Derselbe Satz an ein anderes Ziel ist kein Doppeltipp.
    assert senden(client, BESITZER, LISTENSATZ, raum("Wohnzimmer")).status_code == 200


def test_mehr_als_acht_durchsagen_in_der_minute_sind_ein_409_nie_ein_429(haus):
    hub, client, box = haus
    hub.config.speech = {"engine": "piper", "voice": "de-x"}  # damit freie Sätze gehen
    for n in range(haus3ddurchsage.JE_MINUTE):
        assert senden(client, BESITZER, f"Satz {n}", raum("Küche"), ruhe_uebergehen=False).status_code in (200, 409)
    antwort = senden(client, BESITZER, "Noch ein Satz", raum("Küche"))
    assert antwort.status_code == 409 and antwort.json()["grund"] == "zu_schnell"
    assert antwort.json()["detail"] == haus3ddurchsage.SATZ_ZU_OFT


def test_eine_abgelehnte_durchsage_verbraucht_den_doppeltippschutz_nicht(haus):
    """Wer «niemand» zur Antwort bekam und es noch einmal versucht, soll nicht lesen
    «eben schon gesendet»: Es ging ja nichts."""
    _hub, client, box = haus
    assert senden(client, BESITZER, LISTENSATZ, {"art": "belegt"}).status_code == 409
    assert senden(client, BESITZER, LISTENSATZ, {"art": "belegt"}).json()["grund"] == "niemand_erreichbar"


# ── Wo sich etwas bewegt ────────────────────────────────────────────────────


def melder(hub, client, an: bool, raum_: str = "Küche") -> None:
    kennung = "probesensor.kueche_bewegung"
    if hub.registry.get(kennung) is None:
        client.portal.call(
            hub.registry.add,
            Entity(
                id=kennung, kind=EntityKind.BINARY_SENSOR, name="Bewegung Küche",
                integration="probesensor", room=raum_, rooms=[raum_],
                state={"state": "off", "device_class": "motion"},
            ),
        )
    client.portal.call(hub.registry.update_state, kennung, {"state": "on" if an else "off"})


def test_wo_sich_etwas_bewegt_geht_ohne_bewegung_nirgends_hin_und_sagt_es(haus):
    _hub, client, box = haus
    antwort = senden(client, BESITZER, LISTENSATZ, {"art": "belegt"})
    assert antwort.status_code == 409
    assert antwort.json()["detail"] == "Gerade hat sich nirgends etwas bewegt."
    assert box.befehle == []


def test_wo_sich_etwas_bewegt_erreicht_nur_das_zimmer_mit_dem_laufenden_melder(haus):
    hub, client, box = haus
    melder(hub, client, True)
    antwort = senden(client, BESITZER, LISTENSATZ, {"art": "belegt"}).json()
    assert antwort["gesendet"] == 1 and antwort["raeume"] == ["Küche"]
    assert {b for b, _d in box.play_urls()} == {KUECHE}


def test_ein_zimmer_ohne_melder_gilt_nie_als_belegt(haus):
    hub, client, box = haus
    melder(hub, client, True)
    zimmer_ = {r["name"]: r for r in lesen(client).json()["raeume"]}
    assert zimmer_["Küche"]["melder"] is True and zimmer_["Küche"]["belegt"] == "jetzt"
    assert zimmer_["Wohnzimmer"]["melder"] is False and zimmer_["Wohnzimmer"]["belegt"] is None


# ── Ruhezeit ────────────────────────────────────────────────────────────────


def test_in_der_ruhezeit_eines_zimmers_spricht_dessen_box_nicht_und_der_grund_wird_gesagt(haus):
    _hub, client, box = haus
    assert ruhe_setzen(client, "Küche").status_code == 200
    antwort = senden(client, BESITZER, LISTENSATZ, raum("Küche"))
    assert antwort.status_code == 409
    assert antwort.json()["detail"] == haus3ddurchsage.SATZ_RUHE
    assert antwort.json()["uebersprungen"] == [{"raum": "Küche", "grund": "ruhe"}]
    assert box.befehle == []


def test_an_alle_laesst_das_ruhende_zimmer_aus_und_sagt_welches(haus):
    _hub, client, box = haus
    ruhe_setzen(client, "Kinderzimmer")
    antwort = senden(client, BESITZER, LISTENSATZ, alle()).json()
    assert antwort["gesendet"] == 3
    assert {"raum": "Kinderzimmer", "grund": "ruhe"} in antwort["uebersprungen"]
    assert KINDER not in {b for b, _d in box.play_urls()}


def test_besitzer_und_bewohner_duerfen_die_ruhezeit_mit_trotzdem_senden_uebergehen(haus):
    _hub, client, box = haus
    ruhe_setzen(client, "Küche")
    assert senden(client, BESITZER, LISTENSATZ, raum("Küche"), ruhe_uebergehen=True).json()["gesendet"] == 1
    assert senden(client, BEWOHNER, "Wir gehen los.", raum("Küche"), ruhe_uebergehen=True).json()["gesendet"] == 1


@pytest.mark.parametrize("token", [PROBE, WAND, KIND_ZIMMER])
def test_probierkonto_wandtablet_und_kind_duerfen_die_ruhezeit_nie_uebergehen(haus, token):
    _hub, client, box = haus
    einschalten(client)
    ruhe_setzen(client, "Kinderzimmer")
    antwort = senden(client, token, LISTENSATZ, raum("Kinderzimmer", "Küche"), ruhe_uebergehen=True)
    assert antwort.status_code == 403, token
    assert box.befehle == []


def test_die_ruhezeit_geht_ueber_mitternacht_und_gilt_um_zwoelf_nicht(haus):
    _hub, client, box = haus
    assert ruhe_setzen(client, "Küche", {"an": True, "von": "22:00", "bis": "07:00"}).status_code == 200
    assert senden(client, BESITZER, LISTENSATZ, raum("Küche")).status_code == 200


def test_eine_ausgeschaltete_ruhezeit_gilt_nicht(haus):
    _hub, client, _a = haus
    ruhe_setzen(client, "Küche", {**RUHE, "an": False})
    assert senden(client, BESITZER, LISTENSATZ, raum("Küche")).status_code == 200


@pytest.mark.parametrize(
    ("token", "erlaubt"),
    [(BESITZER, True), (BEWOHNER, True), (WAND, False), (KIND_ZIMMER, False), (PROBE, False), (GAST, False)],
)
def test_ruhezeit_einrichten_darf_nur_wer_geraete_bearbeiten_darf_nie_das_probierkonto_und_kein_wandtablet(haus, token, erlaubt):
    _hub, client, _a = haus
    antwort = ruhe_setzen(client, "Küche", token=token)
    assert antwort.status_code == (200 if erlaubt else 403), (token, antwort.text)
    if not erlaubt:
        assert lesen(client).json()["raeume"][1]["ruhe"] is None


def test_ruhezeit_fuer_ein_unbekanntes_oder_unsichtbares_zimmer_ist_404_und_unsinn_422(haus):
    _hub, client, _a = haus
    assert ruhe_setzen(client, "Nirgendwo").status_code == 404
    assert ruhe_setzen(client, "Wohnzimmer", token=BEWOHNER_KUECHE).status_code == 404
    assert ruhe_setzen(client, "Küche", {"an": True, "von": "22:00", "bis": "22:00"}).status_code == 422
    assert ruhe_setzen(client, "Küche", {"an": "ja", "von": "22:00", "bis": "07:00"}).status_code == 422
    assert ruhe_setzen(client, "Küche", {"an": True, "von": "25:00", "bis": "07:00"}).status_code == 422


def test_die_ruhezeit_nehmen_wir_wieder_weg(haus):
    _hub, client, _a = haus
    ruhe_setzen(client, "Küche")
    antwort = client.post(
        "/api/haus3d/durchsage/ruhe", json={"raum": "Küche", "entfernen": True}, headers=auth()
    )
    assert antwort.status_code == 200 and antwort.json()["ruhe"] is None
    assert senden(client, BESITZER, LISTENSATZ, raum("Küche")).status_code == 200


def test_die_ruhezeit_folgt_einem_umbenannten_zimmer(haus):
    hub, client, _a = haus
    ruhe_setzen(client, "Küche")
    hub.haus3d._durchsage_raeume_umziehen({"Küche": "Kochnische"})
    assert "Kochnische" in hub.haus3d.durchsage_ruhe_lesen()
    assert "Küche" not in hub.haus3d.durchsage_ruhe_lesen()


# ── Ruhezeit auf den alten Wegen ────────────────────────────────────────────


def test_die_durchsage_kachel_der_app_haelt_die_ruhezeit_ein(haus):
    _hub, client, box = haus
    ruhe_setzen(client, "Küche")
    antwort = client.post(
        "/api/broadcast", json={"text": LISTENSATZ, "speakers": [KUECHE]}, headers=auth()
    )
    assert antwort.status_code == 409 and antwort.json()["detail"] == haus3ddurchsage.SATZ_RUHE
    assert box.befehle == []


def test_die_durchsage_kachel_laesst_die_ruhenden_boxen_aus_und_sagt_welche(haus):
    _hub, client, box = haus
    ruhe_setzen(client, "Küche")
    antwort = client.post(
        "/api/broadcast", json={"text": LISTENSATZ, "speakers": [KUECHE, WOHNEN]}, headers=auth()
    )
    assert antwort.status_code == 200, antwort.text
    assert antwort.json()["geruht"] == ["Box Küche"]
    assert {b for b, _d in box.play_urls()} == {WOHNEN}


def test_die_durchsage_kachel_ohne_nennung_meint_alle_und_die_ruhe_gilt_auch_dort(haus):
    _hub, client, box = haus
    ruhe_setzen(client, "Kinderzimmer")
    client.post("/api/broadcast", json={"text": LISTENSATZ}, headers=auth())
    assert KINDER not in {b for b, _d in box.play_urls()}
    assert {WOHNEN, KUECHE, BUERO} <= {b for b, _d in box.play_urls()}


def zimmerlose_box(hub, client, kennung: str = "probecast.flur") -> str:
    client.portal.call(
        hub.registry.add,
        Entity(id=kennung, kind=EntityKind.MEDIA_PLAYER, name="Box ohne Raum", integration="probecast",
               state={"state": "idle"}, commands=["play_url"]),
    )
    return kennung


def test_auf_dem_alten_weg_schweigen_gruppen_und_boxen_ohne_zimmer_solange_irgendwo_ruhe_gilt(haus):
    """Eine Cast-Gruppe spielt auf ihren Mitgliedern mit, eine Box ohne Zimmer kann im Kinderzimmer
    stehen: «An alle» war sonst der Weg um die Nachtruhe herum."""
    hub, client, box = haus
    flur = zimmerlose_box(hub, client)
    ruhe_setzen(client, "Küche")
    antwort = client.post("/api/broadcast", json={"text": LISTENSATZ}, headers=auth())
    assert antwort.status_code == 200, antwort.text
    gespielt = {b for b, _d in box.play_urls()}
    assert "probecast.gruppe" not in gespielt and flur not in gespielt and KUECHE not in gespielt
    assert {WOHNEN, KINDER, BUERO} <= gespielt
    assert "Box ohne Raum" in antwort.json()["geruht"] and "Alle Boxen" in antwort.json()["geruht"]
    # Wer die Gruppe ausdrücklich nennt, bekommt die Absage - und «Trotzdem senden» hilft den Erwachsenen.
    box.befehle.clear()
    nur = {"text": LISTENSATZ, "speakers": ["probecast.gruppe", flur]}
    assert client.post("/api/broadcast", json=nur, headers=auth()).status_code == 409
    assert client.post("/api/broadcast", json={**nur, "ruhe_uebergehen": True}, headers=auth()).status_code == 200


def test_ohne_irgendeine_ruhezeit_die_gerade_gilt_sprechen_auch_gruppen_und_boxen_ohne_zimmer(haus):
    hub, client, box = haus
    flur = zimmerlose_box(hub, client)
    ruhe_setzen(client, "Küche", {"an": True, "von": "02:00", "bis": "03:00"})  # mittags nicht
    client.post("/api/broadcast", json={"text": LISTENSATZ}, headers=auth())
    assert {"probecast.gruppe", flur, KUECHE} <= {b for b, _d in box.play_urls()}


def test_im_3d_weg_bleibt_die_box_ohne_zimmer_bei_an_alle_still_solange_irgendwo_ruhe_gilt(haus):
    hub, client, box = haus
    flur = zimmerlose_box(hub, client)
    ruhe_setzen(client, "Küche")
    antwort = senden(client, BESITZER, LISTENSATZ, alle()).json()
    assert flur not in {b for b, _d in box.play_urls()} and antwort["gesendet"] == 3
    assert {"raum": "", "grund": "ruhe"} in antwort["uebersprungen"]
    box.befehle.clear()
    ohne = senden(client, BESITZER, "Wir gehen los.", alle(), ruhe_uebergehen=True).json()
    assert flur in {b for b, _d in box.play_urls()} and ohne["gesendet"] == 5


def test_ohne_ruhezeit_aendert_sich_an_der_durchsage_kachel_nichts(haus):
    _hub, client, box = haus
    antwort = client.post(
        "/api/broadcast", json={"text": LISTENSATZ, "speakers": [KUECHE]}, headers=auth()
    )
    assert antwort.status_code == 200 and "geruht" not in antwort.json()
    assert {b for b, _d in box.play_urls()} == {KUECHE}


def test_die_durchsage_kachel_kann_die_ruhezeit_mit_trotzdem_senden_uebergehen_aber_nur_erwachsene(haus):
    _hub, client, box = haus
    ruhe_setzen(client, "Küche")
    für = {"text": LISTENSATZ, "speakers": [KUECHE], "ruhe_uebergehen": True}
    assert client.post("/api/broadcast", json=für, headers=auth(BESITZER)).status_code == 200
    assert {b for b, _d in box.play_urls()} == {KUECHE}
    box.befehle.clear()
    # Ein Wandtablet bleibt unter der Ruhezeit - auch auf dem alten Weg.
    assert client.post("/api/broadcast", json=für, headers=auth(WAND)).status_code == 409
    assert box.befehle == []


def test_die_sprachnotiz_haelt_die_ruhezeit_ein(haus, monkeypatch):
    _hub, client, box = haus
    from homepilot.core import sprachnotiz

    monkeypatch.setattr(sprachnotiz, "pruefen", lambda _audio: None)
    ruhe_setzen(client, "Küche")
    antwort = client.post(
        f"/api/broadcast/voice?speakers={KUECHE}", content=b"ton", headers=auth()
    )
    assert antwort.status_code == 409 and box.befehle == []
    uebergangen = client.post(
        f"/api/broadcast/voice?speakers={KUECHE}&ruhe_uebergehen=1", content=b"ton", headers=auth()
    )
    assert uebergangen.status_code == 200 and {b for b, _d in box.play_urls()} == {KUECHE}


async def test_ein_ablauf_haelt_die_ruhezeit_ein(tmp_path, monkeypatch):
    from homepilot.core.automation import Automation
    from homepilot.core.config import ApiConfig, HubConfig
    from homepilot.core.hub import Hub

    hub = Hub(HubConfig(api=ApiConfig(), integrations=[{"integration": "demo"}], automations=[],
                        data_file=str(tmp_path / "d.json")))
    await hub.start()
    try:
        attrappe = Attrappe()
        hub.integrations._integrations["probecast"] = attrappe
        for kennung, name, raum_ in BOXEN:
            await hub.registry.add(
                Entity(id=kennung, kind=EntityKind.MEDIA_PLAYER, name=name, integration="probecast",
                       room=raum_, rooms=[raum_], state={"state": "idle"}, commands=["play_url"])
            )
        gesagt: list[list[str] | None] = []

        async def sprechen(hub_, text, speakers=None, **_):
            gesagt.append(speakers)
            return {"sent": [], "errors": []}

        monkeypatch.setattr(say, "speak", sprechen)
        hub.haus3d.uhr = mittag
        hub.haus3d.durchsage_ruhe_setzen("Küche", dict(RUHE))
        ablauf = Automation(id="a", alias="Waschküche", triggers=[], actions=[])
        aktion = {"type": "broadcast", "text": "Waschmaschine ist fertig"}

        # Alle gemeinten Boxen ruhen: nichts wird gesagt, der Lauf sagt warum.
        notiz = await hub.automations._execute_action(ablauf, {**aktion, "speakers": [KUECHE]})
        assert gesagt == [] and notiz is not None and "Ruhezeit" in notiz

        # Ein Teil ruht: Der Rest bekommt die Durchsage.
        await hub.automations._execute_action(ablauf, {**aktion, "speakers": [KUECHE, WOHNEN]})
        assert gesagt == [[WOHNEN]]

        # Brand und Alarm gehen durch: Ein Rauchmelder als Auslöser übergeht die Ruhezeit.
        await hub.registry.add(
            Entity(id="probe.rauch", kind=EntityKind.BINARY_SENSOR, name="Rauchmelder", integration="probe",
                   room="Küche", rooms=["Küche"], state={"state": "on", "device_class": "smoke"})
        )
        await hub.registry.add(
            Entity(id="probe.bewegung", kind=EntityKind.BINARY_SENSOR, name="Bewegung", integration="probe",
                   room="Küche", rooms=["Küche"], state={"state": "on", "device_class": "motion"})
        )
        gesagt.clear()
        await hub.automations._execute_action(
            ablauf, {**aktion, "speakers": [KUECHE]}, ausloeser="probe.rauch"
        )
        assert gesagt == [[KUECHE]]
        # Eine gewöhnliche Bewegung hat dieses Vorrecht nicht.
        gesagt.clear()
        notiz = await hub.automations._execute_action(
            ablauf, {**aktion, "speakers": [KUECHE]}, ausloeser="probe.bewegung"
        )
        assert gesagt == [] and "Ruhezeit" in (notiz or "")
        # Die Anlage übergeht sie nur im Alarm - nicht beim Scharfschalten um halb elf.
        await hub.registry.add(
            Entity(id="probe.alarm", kind=EntityKind.ALARM, name="Alarmanlage", integration="probe",
                   state={"state": "scharf"})
        )
        gesagt.clear()
        notiz = await hub.automations._execute_action(
            ablauf, {**aktion, "speakers": [KUECHE]}, ausloeser="probe.alarm"
        )
        assert gesagt == [] and "Ruhezeit" in (notiz or "")
        await hub.registry.update_state("probe.alarm", {"state": "ausgeloest"})
        await hub.automations._execute_action(
            ablauf, {**aktion, "speakers": [KUECHE]}, ausloeser="probe.alarm"
        )
        assert gesagt == [[KUECHE]]
        # Ein Rauchmelder, der wieder auf «aus» fiel, ist keiner mehr.
        await hub.registry.update_state("probe.rauch", {"state": "off"})
        gesagt.clear()
        notiz = await hub.automations._execute_action(
            ablauf, {**aktion, "speakers": [KUECHE]}, ausloeser="probe.rauch"
        )
        assert gesagt == [] and "Ruhezeit" in (notiz or "")
        # Eine Kamera mit Bewegung zählt nicht als Notfall.
        await hub.registry.add(
            Entity(id="probe.kamera", kind=EntityKind.CAMERA, name="Kamera", integration="probe",
                   room="Küche", rooms=["Küche"], state={"state": "on", "motion": "on"})
        )
        gesagt.clear()
        notiz = await hub.automations._execute_action(
            ablauf, {**aktion, "speakers": [KUECHE]}, ausloeser="probe.kamera"
        )
        assert gesagt == [] and "Ruhezeit" in (notiz or "")
        # Ohne Auslöser (zeitgesteuert) gilt die Ruhezeit.
        gesagt.clear()
        notiz = await hub.automations._execute_action(ablauf, {**aktion, "speakers": [KUECHE]})
        assert gesagt == [] and "Ruhezeit" in (notiz or "")
    finally:
        await hub.stop()


# ── Freitext und die Stimme ─────────────────────────────────────────────────


def test_ein_freier_satz_ohne_lokale_stimme_wird_abgelehnt_und_nichts_geht_an_google(haus, stimme):
    _hub, client, box = haus
    antwort = senden(client, BESITZER, FREITEXT, raum("Küche"))
    assert antwort.status_code == 409
    assert antwort.json()["detail"] == haus3ddurchsage.SATZ_KEINE_STIMME
    assert antwort.json()["detail"].startswith(
        "Für eigene Sätze braucht der Hub eine lokale Stimme - sonst ginge der Text an Google."
    )
    assert stimme == {"gtts": [], "piper": []} and box.befehle == []


def test_die_stimme_wird_vor_dem_ziel_geprueft_ein_freier_satz_ohne_stimme_sagt_nie_niemand(haus, stimme):
    """Reihenfolge der Absagen: Ohne lokale Stimme ist der Satz der Grund - nicht, dass sich
    nirgends etwas bewegt hat. Sonst probierte man es ohne Not an anderen Zielen aus."""
    _hub, client, box = haus
    antwort = senden(client, BESITZER, FREITEXT, {"art": "belegt"})
    assert antwort.status_code == 409 and antwort.json()["grund"] == "keine_stimme"
    assert box.befehle == [] and stimme == {"gtts": [], "piper": []}


def test_ein_freier_satz_mit_piper_wird_lokal_gesprochen_und_nie_an_gtts_gegeben(haus, stimme):
    hub, client, box = haus
    hub.config.speech = {"engine": "piper", "voice": "de-x"}
    assert senden(client, BESITZER, FREITEXT, raum("Küche")).json()["gesendet"] == 1
    assert stimme == {"gtts": [], "piper": [FREITEXT]}


def test_scheitert_piper_geht_ein_freier_satz_nie_an_gtts(haus, stimme, monkeypatch):
    hub, client, box = haus
    hub.config.speech = {"engine": "piper", "voice": "de-x"}

    def kaputt(*_a, **_k):
        raise RuntimeError("keine Stimme")

    monkeypatch.setattr(say, "synthesize_piper", kaputt)
    antwort = senden(client, BESITZER, FREITEXT, raum("Küche"))
    assert antwort.status_code == 409 and stimme["gtts"] == [] and box.befehle == []


def test_ein_satz_aus_der_liste_laeuft_wie_in_der_app_auch_ohne_piper(haus, stimme):
    _hub, client, box = haus
    assert senden(client, BESITZER, LISTENSATZ, raum("Küche")).json()["gesendet"] == 1
    assert stimme["gtts"] == [LISTENSATZ]


def test_ein_eigener_satz_je_zimmer_ist_freitext_und_geht_ohne_lokale_stimme_nie_an_google(haus, stimme):
    """Wer ohne Piper keinen Freitext sagen kann, soll ihn nicht als «eigenen Satz» ablegen und dann
    doch an Google schicken: Derselbe Text, nur ein Umweg."""
    _hub, client, box = haus
    antwort = client.post(
        "/api/haus3d/durchsage/saetze",
        json={"raum": "Küche", "saetze": ["Anna, ruf Dr. Meier an"]},
        headers=auth(BEWOHNER),
    )
    assert antwort.status_code == 200
    gesendet = senden(client, BEWOHNER, "Anna, ruf Dr. Meier an", raum("Küche"))
    assert gesendet.status_code == 409 and gesendet.json()["grund"] == "keine_stimme"
    assert stimme == {"gtts": [], "piper": []} and box.befehle == []


def test_ein_persoenlicher_satz_aus_den_einstellungen_ist_freitext_und_geht_ohne_stimme_nie_an_google(haus, stimme):
    _hub, client, box = haus
    client.put(
        "/api/prefs", json={"prefs": {"durchsage": {"texte": ["Der Hund muss raus"]}}}, headers=auth(BEWOHNER)
    )
    assert senden(client, BEWOHNER, "Der Hund muss raus", raum("Küche")).json()["grund"] == "keine_stimme"
    assert stimme == {"gtts": [], "piper": []} and box.befehle == []


def test_ein_eigener_satz_je_zimmer_geht_mit_piper_lokal_und_ist_persoenlich(haus, stimme):
    hub, client, box = haus
    hub.config.speech = {"engine": "piper", "voice": "de-x"}
    client.post(
        "/api/haus3d/durchsage/saetze",
        json={"raum": "Küche", "saetze": ["Die Pizza ist da"]},
        headers=auth(BEWOHNER),
    )
    assert senden(client, BEWOHNER, "Die Pizza ist da", raum("Küche")).json()["gesendet"] == 1
    assert stimme == {"gtts": [], "piper": ["Die Pizza ist da"]}
    assert lesen(client).json()["saetze"]["raeume"] == {}, "Die Liste ist persönlich"


def test_ein_satz_aus_dem_vorrat_braucht_keine_stimme_auch_wenn_er_nicht_in_der_liste_steht(haus, stimme, tmp_path):
    hub, client, box = haus
    ordner = say.cache_dir(hub)
    say.store_audio(ordner, FREITEXT, b"VORRAT")
    assert senden(client, BESITZER, FREITEXT, raum("Küche")).json()["gesendet"] == 1
    assert stimme == {"gtts": [], "piper": []}


def test_freitext_landet_nicht_im_vorrat_auf_der_platte_ein_fester_satz_schon(haus, stimme):
    """Der Verlauf hat keinen Text - aber der Ton des Satzes lag im Vorrat (bis zu 40 Dateien, überlebt
    den Neustart, «Verlauf löschen» räumt ihn nicht). Freitext bleibt jetzt dort, wo er hingehört: nirgends."""
    hub, client, _box = haus
    hub.config.speech = {"engine": "piper", "voice": "de-x"}
    ordner = say.cache_dir(hub)
    assert senden(client, BESITZER, FREITEXT, raum("Küche")).json()["gesendet"] == 1
    assert stimme["piper"] == [FREITEXT]
    assert say.cached_audio(ordner, FREITEXT) is None
    assert not (ordner.exists() and list(ordner.glob("*.mp3")))
    # Die festen Sätze sind für jeden da und bleiben im Vorrat (so wie die App es seit je tut).
    assert senden(client, BESITZER, LISTENSATZ, raum("Küche")).json()["gesendet"] == 1
    assert say.cached_audio(ordner, LISTENSATZ) is not None
    # Ein Zimmersatz ist Freitext, auch wenn er in einer Liste steht.
    client.post(
        "/api/haus3d/durchsage/saetze",
        json={"raum": "Küche", "saetze": ["Der Kaffee ist fertig"]},
        headers=auth(BESITZER),
    )
    assert senden(client, BESITZER, "Der Kaffee ist fertig", raum("Küche")).json()["gesendet"] == 1
    assert say.cached_audio(ordner, "Der Kaffee ist fertig") is None


@pytest.mark.parametrize("text", ["", "   ", None, 7, ["x"], "x" * 201])
def test_ein_leerer_oder_zu_langer_text_ist_ein_422(haus, text):
    _hub, client, box = haus
    assert senden(client, BESITZER, text, raum("Küche")).status_code == 422
    assert box.befehle == []


# ── Kinder ──────────────────────────────────────────────────────────────────


def test_ein_kind_darf_nicht_durchsagen_solange_der_besitzer_es_nicht_erlaubt_hat(haus):
    _hub, client, box = haus
    antwort = senden(client, KIND_ZIMMER, LISTENSATZ, raum("Kinderzimmer"))
    assert antwort.status_code == 403 and box.befehle == []


def test_mit_dem_schalter_darf_ein_kind_einen_festen_satz_in_sein_zimmer(haus):
    _hub, client, box = haus
    einschalten(client)
    antwort = senden(client, KIND_ZIMMER, "Gute Nacht!", raum("Kinderzimmer"))
    assert antwort.status_code == 200 and antwort.json()["gesendet"] == 1
    assert {b for b, _d in box.play_urls()} == {KINDER}


def test_ein_kind_sagt_nie_freitext_auch_nicht_mit_dem_schalter_und_nicht_mit_piper(haus, stimme):
    hub, client, box = haus
    hub.config.speech = {"engine": "piper", "voice": "de-x"}
    einschalten(client)
    assert senden(client, KIND_ZIMMER, FREITEXT, raum("Kinderzimmer")).status_code == 403
    assert box.befehle == [] and stimme == {"gtts": [], "piper": []}


def test_ein_kind_kommt_mit_eigenen_listen_nicht_am_freitext_vorbei(haus):
    _hub, client, box = haus
    einschalten(client)
    client.put(
        "/api/prefs",
        json={"prefs": {"durchsage": {"texte": ["Ich darf alles"]}}},
        headers=auth(KIND_ZIMMER),
    )
    assert senden(client, KIND_ZIMMER, "Ich darf alles", raum("Kinderzimmer")).status_code == 403


def test_ein_kind_erreicht_nur_seine_zimmer_auch_mit_an_alle_und_ohne_hinweis_auf_fremde(haus):
    _hub, client, box = haus
    einschalten(client)
    antwort = senden(client, KIND_ZIMMER, "Gute Nacht!", alle()).json()
    assert antwort["gesendet"] == 1 and {b for b, _d in box.play_urls()} == {KINDER}
    box.befehle.clear()
    fremd = senden(client, KIND_ZIMMER, "Gute Nacht!", raum("Küche"))
    assert fremd.status_code == 409 and fremd.json()["uebersprungen"] == []
    assert box.befehle == []


def test_ein_kind_ohne_raumliste_hat_kein_zimmer_zu_dem_es_sprechen_darf(haus):
    _hub, client, box = haus
    einschalten(client)
    antwort = senden(client, KIND, "Gute Nacht!", alle())
    assert antwort.status_code == 409 and box.befehle == []


def test_das_blatt_eines_kindes_ohne_raumliste_bietet_nichts_an_was_der_hub_ablehnt(haus):
    """Gemessen: Das Blatt listete alle Zimmer samt «Geht an: Küche Lautsprecher» und ``senden: true`` -
    und jeder Satz scheiterte mit «Kein Lautsprecher erreichbar». Es gilt dieselbe Rechnung wie beim Senden."""
    _hub, client, box = haus
    einschalten(client)
    for token in (KIND, KIND_ZIMMER):
        antwort = lesen(client, token).json()
        senden_erlaubt = antwort["darf"]["senden"]
        if token == KIND:
            assert senden_erlaubt is False
            assert antwort["raeume"] == [] and antwort["ohne_zimmer"] == 0
            assert all(not e["raeume"] and not e["plan"] for e in antwort["etagen"])
            assert antwort["hinweis"] == routen.SATZ_KIND_OHNE_ZIMMER
        else:
            # Ein Kind mit Zimmerliste bleibt, wie es war: nur das eigene Zimmer, senden erlaubt.
            assert senden_erlaubt is True
            assert [r["name"] for r in antwort["raeume"]] == ["Kinderzimmer"] and "hinweis" not in antwort
    assert box.befehle == []


def test_was_das_blatt_anbietet_geht_auch_beim_senden_fuer_jedes_konto(haus):
    """Die Probe gegen eine zweite Rechnung: ``darf.senden`` und das Senden an das erste angebotene Zimmer
    sind für jedes Konto, das Zimmer sieht, dieselbe Antwort."""
    _hub, client, box = haus
    einschalten(client)
    for token in (BESITZER, BEWOHNER, BEWOHNER_KUECHE, WAND, KIND, KIND_ZIMMER):
        antwort = lesen(client, token).json()
        if not antwort["darf"]["senden"] or not antwort["raeume"]:
            continue
        ziel = next(r["name"] for r in antwort["raeume"] if r["boxen"])
        box.befehle.clear()
        # Ein fester Satz, damit kein Konto an der Stimme scheitert; das Zimmer ist dem Konto sichtbar.
        gesendet = senden(client, token, "Gute Nacht!", raum(ziel))
        assert gesendet.status_code in (200, 409), (token, gesendet.text)
        assert gesendet.json().get("grund") != "keine_box", token


def test_die_lautstaerke_eines_kindes_ist_hoechstens_siebzig(haus):
    _hub, client, box = haus
    einschalten(client)
    senden(client, KIND_ZIMMER, "Gute Nacht!", raum("Kinderzimmer"), lautstaerke=90)
    assert box.play_urls()[0][1]["volume"] == 70


def test_ein_kind_im_verlauf_sieht_nur_sich_und_ohne_text(haus):
    _hub, client, _a = haus
    einschalten(client)
    senden(client, BESITZER, LISTENSATZ, raum("Küche"))
    senden(client, KIND_ZIMMER, "Gute Nacht!", raum("Kinderzimmer"))
    verlauf = lesen(client, KIND_ZIMMER).json()["verlauf"]
    assert [z["ziel_text"] for z in verlauf] == ["Kinderzimmer"]


@pytest.mark.parametrize(
    ("token", "erlaubt"),
    [(BESITZER, True), (BEWOHNER, False), (KIND_ZIMMER, False), (WAND, False), (PROBE, False), (GAST, False)],
)
def test_den_kinderschalter_stellt_nur_der_besitzer(haus, token, erlaubt):
    _hub, client, _a = haus
    antwort = client.post("/api/haus3d/durchsage/einstellung", json={"kinder": True}, headers=auth(token))
    assert antwort.status_code == (200 if erlaubt else 403), (token, antwort.text)
    assert lesen(client).json()["kinder_erlaubt"] is erlaubt


def test_der_kinderschalter_gilt_auch_auf_dem_alten_weg_der_durchsage_kachel(haus):
    _hub, client, box = haus
    aus = client.post(
        "/api/broadcast", json={"text": "Gute Nacht!", "speakers": [KINDER]}, headers=auth(KIND_ZIMMER)
    )
    assert aus.status_code == 403
    einschalten(client)
    an = client.post(
        "/api/broadcast", json={"text": "Gute Nacht!", "speakers": [KINDER]}, headers=auth(KIND_ZIMMER)
    )
    assert an.status_code == 200 and {b for b, _d in box.play_urls()} == {KINDER}
    frei = client.post(
        "/api/broadcast", json={"text": FREITEXT, "speakers": [KINDER]}, headers=auth(KIND_ZIMMER)
    )
    assert frei.status_code == 403
    fremd = client.post(
        "/api/broadcast", json={"text": "Gute Nacht!", "speakers": [KUECHE]}, headers=auth(KIND_ZIMMER)
    )
    assert fremd.status_code == 404


def test_die_sprachnotiz_bleibt_fuer_kinder_zu_auch_mit_dem_schalter(haus):
    _hub, client, box = haus
    einschalten(client)
    antwort = client.post(
        f"/api/broadcast/voice?speakers={KINDER}", content=b"ton", headers=auth(KIND_ZIMMER)
    )
    assert antwort.status_code == 403 and box.befehle == []


# ── Gäste, Probierkonto, Wandtablet, Raumschranke ───────────────────────────


@pytest.mark.parametrize(
    "pfad",
    ["durchsage", "durchsage/ruhe", "durchsage/saetze", "durchsage/verlauf", "durchsage/einstellung"],
)
def test_ein_gast_kommt_an_keine_durchsage_route_vorbei(haus, pfad):
    _hub, client, box = haus
    antwort = client.post(f"/api/haus3d/{pfad}", json={}, headers=auth(GAST))
    assert antwort.status_code == 403 and box.befehle == []


def test_das_probierkonto_macht_keinen_ton_ruft_keine_box_und_steht_im_protokoll_als_testmodus(haus, stimme):
    hub, client, box = haus
    antwort = senden(client, PROBE, LISTENSATZ, raum("Küche")).json()
    assert antwort["testmodus"] is True and antwort["gesendet"] == 1
    assert box.befehle == [] and stimme == {"gtts": [], "piper": []}
    zeilen = [e for e in hub.audit.entries() if e.get("user") == "Probe"]
    assert zeilen and all("(Testmodus)" in str(z) for z in zeilen)
    assert lesen(client, PROBE).json()["verlauf"] == []


def test_das_probierkonto_sieht_das_blatt_kann_aber_keine_ruhezeit_einrichten(haus):
    _hub, client, _a = haus
    assert lesen(client, PROBE).status_code == 200
    assert ruhe_setzen(client, "Küche", token=PROBE).status_code == 403


def test_ein_geteiltes_wandtablet_darf_durchsagen_wie_ein_bewohner_mit_ruhezeit(haus):
    _hub, client, box = haus
    assert senden(client, WAND, LISTENSATZ, raum("Küche")).json()["gesendet"] == 1
    ruhe_setzen(client, "Wohnzimmer")
    assert senden(client, WAND, "Wir gehen los.", raum("Wohnzimmer")).status_code == 409


def test_ein_bewohner_mit_raumschranke_erreicht_an_alle_nur_sein_zimmer(haus):
    _hub, client, box = haus
    assert senden(client, BEWOHNER_KUECHE, LISTENSATZ, alle()).json()["gesendet"] == 1
    assert {b for b, _d in box.play_urls()} == {KUECHE}


def test_ein_bewohner_mit_raumschranke_erfaehrt_nichts_ueber_fremde_zimmer(haus):
    _hub, client, box = haus
    ruhe_setzen(client, "Wohnzimmer")
    antwort = senden(client, BEWOHNER_KUECHE, LISTENSATZ, raum("Wohnzimmer", "Küche"))
    assert antwort.json()["gesendet"] == 1
    assert antwort.json()["uebersprungen"] == []
    assert "Wohnzimmer" not in antwort.text
    leer = senden(client, BEWOHNER_KUECHE, "Wir gehen los.", raum("Wohnzimmer"))
    assert leer.status_code == 409 and leer.json()["uebersprungen"] == []


def test_ein_bewohner_mit_raumschranke_sieht_die_ruhezeit_fremder_zimmer_nicht(haus):
    _hub, client, _a = haus
    ruhe_setzen(client, "Wohnzimmer")
    assert "Wohnzimmer" not in lesen(client, BEWOHNER_KUECHE).text


# ── Verlauf, Sätze, Log ─────────────────────────────────────────────────────


def test_der_verlauf_nennt_ziel_und_zeit_aber_nie_den_text(haus):
    hub, client, _a = haus
    senden(client, BESITZER, LISTENSATZ, raum("Küche"))
    verlauf = lesen(client).json()["verlauf"]
    assert [z["ziel_text"] for z in verlauf] == ["Küche"]
    assert set(verlauf[0]) == {"ziel_text", "at"}
    assert LISTENSATZ not in str(hub.data.get(hub.haus3d.DURCHSAGE_VERLAUF))


def test_der_verlauf_ist_je_person_hoechstens_zehn_zeilen(haus):
    hub, client, _a = haus
    for n in range(14):
        hub.haus3d.durchsage_verlauf_anfuegen("Stefan", f"Ziel {n}")
    assert len(hub.haus3d.durchsage_verlauf_lesen("Stefan")) == haus3ddurchsage.VERLAUF_ZEILEN == 10


def test_ein_verlauf_ist_nur_der_eigene_und_loeschen_trifft_nur_die_eigenen_zeilen(haus):
    hub, client, _a = haus
    senden(client, BESITZER, LISTENSATZ, raum("Küche"))
    senden(client, BEWOHNER, LISTENSATZ, raum("Wohnzimmer"))
    assert [z["ziel_text"] for z in lesen(client, BEWOHNER).json()["verlauf"]] == ["Wohnzimmer"]
    antwort = client.post("/api/haus3d/durchsage/verlauf", json={}, headers=auth(BEWOHNER))
    assert antwort.status_code == 200 and antwort.json()["verlauf"] == []
    assert [z["ziel_text"] for z in lesen(client).json()["verlauf"]] == ["Küche"]


def test_eine_durchsage_die_nirgends_ankam_steht_nicht_im_verlauf(haus):
    _hub, client, box = haus
    box.fehler[KUECHE] = RuntimeError("tot")
    senden(client, BESITZER, LISTENSATZ, raum("Küche"))
    assert lesen(client).json()["verlauf"] == []


def test_das_log_nennt_wer_wie_weit_und_wie_viele_aber_nie_text_zimmer_oder_namen_der_boxen(haus, caplog):
    _hub, client, _a = haus
    with caplog.at_level(logging.DEBUG):
        senden(client, BESITZER, LISTENSATZ, raum("Küche"))
    zeilen = [r.getMessage() for r in caplog.records if "haus3d_durchsage" in r.getMessage()]
    assert zeilen == ["haus3d_durchsage user=Stefan ziel=raeume boxen=1 ok=1"]
    alles = "\n".join(r.getMessage() for r in caplog.records)
    assert LISTENSATZ not in alles and "Küche" not in alles and "Box Küche" not in alles


def test_das_zugriffsprotokoll_nennt_die_box_und_den_befehl_nie_den_text(haus):
    hub, client, _a = haus
    senden(client, BESITZER, LISTENSATZ, raum("Küche"))
    zeilen = [e for e in hub.audit.entries() if e.get("user") == "Stefan"]
    assert zeilen and all(LISTENSATZ not in str(z) for z in zeilen)
    assert any("play_url" in str(z) for z in zeilen)


def test_eigene_saetze_je_zimmer_hoechstens_acht_je_200_zeichen_und_nur_persoenlich(haus):
    hub, client, _a = haus
    viele = [f"Satz {n}" for n in range(12)] + ["x" * 300]
    antwort = client.post(
        "/api/haus3d/durchsage/saetze", json={"raum": "Küche", "saetze": viele}, headers=auth(BEWOHNER)
    )
    assert antwort.status_code == 200
    gespeichert = lesen(client, BEWOHNER).json()["saetze"]["raeume"]["Küche"]
    assert len(gespeichert) == 8 and all(len(s) <= 200 for s in gespeichert)
    assert lesen(client).json()["saetze"]["raeume"] == {}, "Die Sätze gehören der Person, nicht dem Haus"


def test_saetze_speichern_laesst_die_uebrigen_einstellungen_der_person_stehen(haus):
    _hub, client, _a = haus
    client.put("/api/prefs", json={"prefs": {"theme": "dunkel"}}, headers=auth(BEWOHNER))
    client.post(
        "/api/haus3d/durchsage/saetze", json={"raum": "Küche", "saetze": ["Hallo"]}, headers=auth(BEWOHNER)
    )
    prefs = client.get("/api/prefs", headers=auth(BEWOHNER)).json()["prefs"]
    assert prefs["theme"] == "dunkel" and prefs["durchsageRaeume"] == {"Küche": ["Hallo"]}


def test_saetze_fuer_ein_unsichtbares_zimmer_sind_404_fuer_ein_kind_403_und_leere_listen_loeschen(haus):
    _hub, client, _a = haus
    post = lambda token, **k: client.post(  # noqa: E731
        "/api/haus3d/durchsage/saetze", json=k, headers=auth(token)
    )
    assert post(BEWOHNER_KUECHE, raum="Wohnzimmer", saetze=["x"]).status_code == 404
    assert post(KIND_ZIMMER, raum="Kinderzimmer", saetze=["x"]).status_code == 403
    assert post(BEWOHNER, raum="Küche", saetze="kaputt").status_code == 422
    post(BEWOHNER, raum="Küche", saetze=["Hallo"])
    assert post(BEWOHNER, raum="Küche", saetze=[]).status_code == 200
    assert lesen(client, BEWOHNER).json()["saetze"]["raeume"] == {}


# ── Der Rest des Hauses bleibt, wie er war ──────────────────────────────────


def test_die_befehlsroute_hat_jeden_play_url_befehl_protokolliert_je_box(haus):
    hub, client, _a = haus
    senden(client, BESITZER, LISTENSATZ, alle())
    boxen = {e["entity"] for e in hub.audit.entries() if "play_url" in str(e)}
    assert len(boxen) == 4


def test_die_antworten_der_durchsage_tragen_nie_401_403_oder_429_fuer_anwendungsfehler(haus):
    _hub, client, _a = haus
    ruhe_setzen(client, "Küche")
    faelle = [
        senden(client, BESITZER, LISTENSATZ, raum("Küche")),
        senden(client, BESITZER, FREITEXT, raum("Wohnzimmer")),
        senden(client, BESITZER, LISTENSATZ, raum("Küche")),
        senden(client, BESITZER, LISTENSATZ, {"art": "belegt"}),
        senden(client, BESITZER, "", alle()),
        senden(client, BESITZER, LISTENSATZ, raum("Keller")),
    ]
    assert {a.status_code for a in faelle} <= {200, 404, 409, 422}


def test_der_ton_der_durchsage_verlaesst_das_haus_nie_der_text_geht_nur_in_die_stimme(haus, stimme):
    """Die Zusage «nichts verlässt das Haus»: ein freier Satz erreicht gTTS nie."""
    _hub, client, _a = haus
    senden(client, BESITZER, FREITEXT, raum("Küche"))
    assert FREITEXT not in stimme["gtts"]


# ── Nachbesserung: Surrogate, Wandtablet, Kind, Lücken der ersten Fassung ───


def roh(client, pfad: str, koerper: str, token: str = BESITZER, methode: str = "post"):
    """Ein Körper als Rohtext: ``\\ud83d`` ist gültiges JSON, aber kein Zeichen, das sich schreiben lässt."""
    return getattr(client, methode)(
        pfad, content=koerper.encode("utf-8"), headers={**auth(token), "Content-Type": "application/json"}
    )


@pytest.fixture
def ohne_schicht(monkeypatch):
    """Die Zwischenschicht vor den Routen (``api/unschreibbar.py``) tritt zur Seite.

    Sie fängt ein Giftzeichen schon vor der Route ab - die Prüfungen **in** den Routen bleiben
    die zweite Linie (für Körper über ``MAX_GEPRUEFT``), und diese Tests halten sie fest."""
    monkeypatch.setattr(unschreibbar, "MAX_GEPRUEFT", 1)


def hub_schreibt_noch(hub, client) -> None:
    """Nach einem Giftkörper: Der Hub schreibt, antwortet und liest noch - für jedes Konto."""
    hub.data.flush()
    hub.data.set("probe_nachher", [{"x": 1}])
    hub.data.flush()
    assert "probe_nachher" in hub.data.path.read_text(encoding="utf-8")
    for token in (BESITZER, BEWOHNER, WAND):
        assert lesen(client, token).status_code == 200
        assert client.get("/api/prefs", headers=auth(token)).status_code == 200


@pytest.mark.parametrize("token", [BESITZER, BEWOHNER, WAND, PROBE])
def test_ein_satz_mit_einzelnem_surrogat_ist_ein_422_und_legt_den_hub_nicht_lahm(haus, ohne_schicht, token):
    """Gültiges JSON (``"a\\ud83d"``): In der Ablage liess es jeden späteren Schreibvorgang und jede Antwort
    mit diesem Satz zur 500 werden, bis zum Neustart - für jedes Konto, das Sätze schreiben darf."""
    hub, client, _a = haus
    antwort = roh(client, "/api/haus3d/durchsage/saetze", '{"raum": "Küche", "saetze": ["a\\ud83d", "Gut"]}', token)
    assert antwort.status_code == 422 and antwort.json()["detail"] == haus3ddurchsage.SATZ_UNLESBAR
    assert lesen(client, token).json()["saetze"]["raeume"] == {}
    gut = client.post(
        "/api/haus3d/durchsage/saetze", json={"raum": "Küche", "saetze": ["Gut"]}, headers=auth(token)
    )
    assert gut.status_code == 200
    hub_schreibt_noch(hub, client)


def test_ein_text_mit_surrogat_ist_ein_422_mit_satz_nie_eine_500(haus, stimme, ohne_schicht):
    hub, client, box = haus
    for piper in (False, True):
        if piper:
            hub.config.speech = {"engine": "piper", "voice": "de-x"}
        antwort = roh(client, "/api/haus3d/durchsage", '{"text": "Hallo \\ud800 Welt", "ziel": {"art": "alle"}}')
        assert antwort.status_code == 422, (piper, antwort.text)
        assert antwort.json()["detail"] == haus3ddurchsage.SATZ_UNLESBAR
    assert box.befehle == [] and stimme == {"gtts": [], "piper": []}


def test_ein_text_mit_surrogat_ist_auch_auf_dem_alten_weg_ein_422(haus, ohne_schicht):
    _hub, client, box = haus
    antwort = roh(client, "/api/broadcast", '{"text": "Hallo \\ud800 Welt"}')
    assert antwort.status_code == 422 and box.befehle == []


@pytest.mark.parametrize("pfad", ["/api/prefs", "/api/houseprefs"])
def test_ein_einzelnes_surrogat_in_den_einstellungen_wird_abgewiesen_der_hub_bleibt_heil(haus, ohne_schicht, pfad):
    """Dieselbe Fehlerklasse an der Nachbartür: PUT /api/prefs und /api/houseprefs."""
    hub, client, _a = haus
    antwort = roh(client, pfad, '{"prefs": {"x": "a\\ud83d"}}', methode="put")
    assert antwort.status_code == 422
    assert "x" not in client.get(pfad, headers=auth()).json()["prefs"]
    hub_schreibt_noch(hub, client)


@pytest.mark.parametrize(
    ("methode", "pfad", "koerper"),
    [
        ("post", "/api/haus3d/durchsage/saetze", '{"raum": "Küche", "saetze": ["a\\ud83d"]}'),
        ("post", "/api/haus3d/durchsage", '{"text": "a\\ud83d", "ziel": {"art": "alle"}}'),
        ("post", "/api/broadcast", '{"text": "a\\ud83d"}'),
        ("put", "/api/prefs", '{"prefs": {"x": "a\\ud83d"}}'),
        ("put", "/api/houseprefs", '{"prefs": {"x": "a\\ud83d"}}'),
    ],
)
def test_die_schicht_vor_den_routen_weist_das_giftzeichen_auf_jedem_dieser_wege_ab(haus, methode, pfad, koerper):
    """Die erste Linie: Der Körper kommt gar nicht erst zur Route (eine für alle, auch die künftigen)."""
    hub, client, box = haus
    antwort = roh(client, pfad, koerper, methode=methode)
    assert antwort.status_code == 422 and antwort.json()["detail"] == unschreibbar.SATZ_UNSCHREIBBAR
    assert box.befehle == []
    hub_schreibt_noch(hub, client)


def test_eine_schon_gespeicherte_surrogat_zeile_legt_das_blatt_nicht_lahm(haus):
    """Auch was vor der Prüfung in die Ablage kam (oder von Hand), kommt nie ins Blatt."""
    hub, client, _a = haus
    hub.data.set("user_prefs", [{"user": "Livia", "prefs": {"durchsageRaeume": {"Küche": ["x\ud83d", "Fein"]}}}])
    antwort = lesen(client, BEWOHNER)
    assert antwort.status_code == 200 and antwort.json()["saetze"]["raeume"] == {"Küche": ["Fein"]}


def test_ein_geteiltes_wandtablet_stellt_die_ruhezeit_nicht_ein_und_umgeht_sie_so_nicht(haus):
    """Es darf die Ruhezeit nicht übergehen - und wer sie einfach ausschalten könnte, bevor er sendet,
    hätte sie nur umständlicher übergangen."""
    _hub, client, box = haus
    ruhe_setzen(client, "Küche")
    aus = ruhe_setzen(client, "Küche", {**RUHE, "an": False}, token=WAND)
    assert aus.status_code == 403
    entfernt = client.post("/api/haus3d/durchsage/ruhe", json={"raum": "Küche", "entfernen": True}, headers=auth(WAND))
    assert entfernt.status_code == 403
    assert senden(client, WAND, LISTENSATZ, raum("Küche")).status_code == 409 and box.befehle == []


@pytest.mark.parametrize("zusatz", ["Gute Nacht! Und mehr.", "Bitte. Gute Nacht!", "Gute Nacht!!", "Wir gehen los. Und der Hund auch"])
def test_ein_kind_sagt_einen_festen_satz_mit_anhang_nie_auf_keinem_weg(haus, stimme, zusatz):
    """Die Prüfung ist Gleichheit, nicht «kommt darin vor»: Sonst sagte ein Kind Freitext, den es hinter
    einen festen Satz hängt."""
    hub, client, box = haus
    hub.config.speech = {"engine": "piper", "voice": "de-x"}
    einschalten(client)
    assert senden(client, KIND_ZIMMER, zusatz, raum("Kinderzimmer")).status_code == 403
    alt = client.post("/api/broadcast", json={"text": zusatz, "speakers": [KINDER]}, headers=auth(KIND_ZIMMER))
    assert alt.status_code == 403
    assert box.befehle == [] and stimme == {"gtts": [], "piper": []}


def test_ein_kind_spricht_auch_auf_dem_alten_weg_nie_lauter_als_siebzig(haus):
    _hub, client, box = haus
    einschalten(client)
    for laut, soll in ((100, 70), (90, 70), (50, 50), (None, 70)):
        box.befehle.clear()
        koerper = {"text": "Gute Nacht!", "speakers": [KINDER]}
        if laut is not None:
            koerper["volume"] = laut
        assert client.post("/api/broadcast", json=koerper, headers=auth(KIND_ZIMMER)).status_code == 200
        assert box.play_urls()[0][1]["volume"] == soll, laut
        # Zwischen zwei gleichen Durchsagen liegt nichts, was sie aufhielte (der alte Weg kennt keinen Doppeltipp).
    # Die Erwachsenen bleiben bei ihrer Zahl.
    box.befehle.clear()
    client.post("/api/broadcast", json={"text": LISTENSATZ, "speakers": [KUECHE], "volume": 100}, headers=auth())
    assert box.play_urls()[0][1]["volume"] == 100


def test_die_groessenpruefung_der_eigenen_saetze_gilt_die_einstellungen_der_person_wachsen_nicht_ueber_32_kb(haus):
    hub, client, _a = haus
    # Der Bestand ist fast voll: Ein kleiner Zug darf ihn nicht darüber hinausschieben.
    gross = "x" * 300
    client.put(
        "/api/prefs", json={"prefs": {"fuellung": [gross] * 105}}, headers=auth(BEWOHNER)
    )
    zeilen = [z for z in hub.data.get("user_prefs") if z["user"] == "Livia"]
    assert zeilen, "Der Bestand liegt in der Ablage"
    antwort = client.post(
        "/api/haus3d/durchsage/saetze", json={"raum": "Küche", "saetze": [f"{n}" + "y" * 199 for n in range(8)]}, headers=auth(BEWOHNER)
    )
    assert antwort.status_code == 422 and "zu gross" in antwort.json()["detail"]
    assert lesen(client, BEWOHNER).json()["saetze"]["raeume"] == {}


def test_ohne_zimmer_zaehlt_nur_was_die_person_sieht_nie_die_boxen_fremder_zimmer(haus):
    """Sonst verriete die Zahl «Dazu n Lautsprecher ohne Zimmer», wie viele Boxen es gibt, die man nicht
    sehen darf - und eine Box, die eine Raumschranke ausblendet, zählte als zimmerlos."""
    hub, client, _a = haus
    assert lesen(client).json()["ohne_zimmer"] == 0
    zimmerlose_box(hub, client)
    assert lesen(client).json()["ohne_zimmer"] == 1
    # Noah sieht nur das Kinderzimmer: Die zimmerlose Box sieht er so wenig wie die der anderen Zimmer.
    einschalten(client)
    assert lesen(client, KIND_ZIMMER).json()["ohne_zimmer"] == 0
    assert lesen(client, BEWOHNER_KUECHE).json()["ohne_zimmer"] == 0


def test_die_antwort_auf_das_senden_wird_nie_zwischengespeichert(haus):
    """Sie nennt Zimmer und Verlauf: no-store, wie das Lesen - auch bei einer Absage und im Testmodus."""
    _hub, client, _a = haus
    for token, ziel in ((BESITZER, raum("Küche")), (BESITZER, {"art": "belegt"}), (PROBE, raum("Küche"))):
        antwort = senden(client, token, LISTENSATZ, ziel)
        assert antwort.headers["cache-control"] == "no-store", (token, ziel)
    assert senden(client, BESITZER, "", alle()).headers["cache-control"] == "no-store"


def test_scheitert_der_ton_gibt_die_durchsage_ihren_platz_im_doppeltippschutz_frei(haus, stimme, monkeypatch):
    """Sonst bliebe derselbe Satz drei Sekunden als «Eben schon gesendet» gesperrt, obwohl nichts ging."""
    _hub, client, box = haus

    def kaputt(_text):
        raise RuntimeError("kein Netz")

    monkeypatch.setattr(say, "synthesize", kaputt)
    erste = senden(client, BESITZER, LISTENSATZ, raum("Küche"))
    assert erste.status_code == 409 and erste.json()["grund"] == "ton"
    monkeypatch.setattr(say, "synthesize", lambda text: b"MP3")
    zweite = senden(client, BESITZER, LISTENSATZ, raum("Küche"))
    assert zweite.status_code == 200 and zweite.json()["gesendet"] == 1


def test_erreicht_keine_box_den_befehl_darf_derselbe_satz_gleich_noch_einmal(haus):
    _hub, client, box = haus
    box.fehler[KUECHE] = RuntimeError("weg")
    erste = senden(client, BESITZER, LISTENSATZ, raum("Küche"))
    assert erste.json()["gesendet"] == 0 and erste.json()["ok"] is False
    del box.fehler[KUECHE]
    zweite = senden(client, BESITZER, LISTENSATZ, raum("Küche"))
    assert zweite.status_code == 200 and zweite.json()["gesendet"] == 1


def test_die_freigabe_gilt_nur_fuer_eine_durchsage_die_nirgends_ankam(haus):
    """Wer erreicht wurde, bleibt unter dem Doppeltippschutz."""
    _hub, client, box = haus
    assert senden(client, BESITZER, LISTENSATZ, raum("Küche")).status_code == 200
    assert senden(client, BESITZER, LISTENSATZ, raum("Küche")).status_code == 409


def test_der_verlauf_nennt_die_erreichten_zimmer_nicht_alle_zimmer_wenn_eines_ruhte(haus):
    hub, client, _a = haus
    ruhe_setzen(client, "Kinderzimmer")
    antwort = senden(client, BESITZER, LISTENSATZ, alle()).json()
    assert antwort["ziel_text"] == "Wohnzimmer, Küche, Büro"
    assert lesen(client).json()["verlauf"][0]["ziel_text"] == "Wohnzimmer, Küche, Büro"
    # Wo sich etwas bewegt: mit den Zimmern, die es waren.
    melder(hub, client, an=True)
    belegt = senden(client, BESITZER, "Wir gehen los.", {"art": "belegt"}).json()
    assert belegt["ziel_text"] == "Wo sich etwas bewegt (Küche)"


def test_ein_kind_ohne_raumliste_sieht_auch_die_boxen_ohne_zimmer_nicht(haus):
    """Ohne Zimmer keine Geräte: Die Zahl «Dazu n Lautsprecher ohne Zimmer» wäre sonst eine Auskunft über
    das Haus, die ein Kind ohne Zimmer nichts angeht - und das Blatt böte «An alle» an, das es nie sendet."""
    hub, client, _box = haus
    zimmerlose_box(hub, client)
    einschalten(client)
    assert lesen(client).json()["ohne_zimmer"] == 1  # der Besitzer sieht sie
    assert lesen(client, KIND).json()["ohne_zimmer"] == 0


def test_der_hinweis_zum_fehlenden_zimmer_steht_nur_wenn_der_kinderschalter_an_ist(haus):
    """Ist der Schalter aus, gilt für das Kind der Satz «Kinder dürfen keine Durchsagen machen» - der
    Hinweis «Dir ist noch kein Zimmer zugeteilt» wäre dann eine Zusage, die nicht gilt."""
    _hub, client, _box = haus
    assert "hinweis" not in lesen(client, KIND).json()
    einschalten(client)
    assert lesen(client, KIND).json()["hinweis"] == routen.SATZ_KIND_OHNE_ZIMMER
    einschalten(client, an=False)
    assert "hinweis" not in lesen(client, KIND).json()
