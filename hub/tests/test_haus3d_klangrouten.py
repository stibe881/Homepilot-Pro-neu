"""Der Klang im 3D-Haus an der Tür des Hubs (Punkt 789): wer was sieht und startet, was zur Box geht.

Jeder Test nennt den Fall, gegen den er steht. Die Boxen sind erfunden (``probeklang``): Sie
schreiben auf, welchen Befehl sie bekommen. Zuspieler (Radio, Spotify) stehen in keinem Zimmer,
wie im echten Haus - darum sehen sie nur Konten ohne Raumschranke.
"""

from __future__ import annotations

import ast
import asyncio
import json
import logging
import time
from pathlib import Path

import pytest

from homepilot.api.routes import haus3dklang as routen
from homepilot.core import haus3dklang
from homepilot.core.entity import Entity, EntityKind
from homepilot.core.haus3dklangdienst import Gruppenstand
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

TEILZEIT = "t-teilzeit"
WAND = "t-wand"
FREMD = "t-fremd"

NUTZER = [
    {"name": "Stefan", "role": "besitzer", "token": BESITZER},
    {"name": "Livia", "role": "bewohner", "token": BEWOHNER},
    {"name": "Karin", "role": "bewohner", "token": TEILZEIT, "rooms": ["Küche", "Wohnzimmer"]},
    {"name": "Maja", "role": "kind", "token": KIND},  # keine Raumliste
    {"name": "Noah", "role": "kind", "token": KIND_ZIMMER, "rooms": ["Kinderzimmer"]},
    {"name": "Besuch", "role": "gast", "token": GAST, "features": ["licht", "raeume"]},
    {"name": "Probe", "role": "besitzer", "token": PROBE, "sandbox": True},
    {"name": "Wand", "role": "bewohner", "token": WAND, "shared": True},
]
RAEUME = {"Wohnzimmer": [], "Küche": [], "Kinderzimmer": [], "Schlafzimmer": [], "Flur": []}

#: Die Kennungen im Hub und in der Oberfläche (``<art>.<integration>_<name>``).
KUECHE, WOHNEN, WOHNEN2, KINDER, SCHLAF, FLUR, TV, GRUPPE, RADIO, SPOTIFY = (
    f"probeklang.{n}" for n in ("kueche", "wohnen", "wohnen2", "kinder", "schlaf", "flur", "tv", "gruppe", "radio", "spotify")
)
HA = {k: "media_player." + k.replace(".", "_") for k in (KUECHE, WOHNEN, WOHNEN2, KINDER, SCHLAF, FLUR, TV, GRUPPE, RADIO, SPOTIFY)}

BEFEHLE = ["play", "pause", "toggle", "next", "previous", "set_volume", "mute"]
COVER = "https://cdn.example.test/cover/sonntag.jpg"
ALLE = {"Stefan": BESITZER, "Livia": BEWOHNER, "Karin": TEILZEIT, "Maja": KIND, "Noah": KIND_ZIMMER, "Probe": PROBE, "Wand": WAND}


class Attrappe(Integration):
    name = "probeklang"

    def __init__(self) -> None:  # noqa: D107 - keine Verbindung, nur ein Protokoll
        self._tasks: list = []
        self._sessions: list = []
        self.befehle: list[tuple[str, str, dict]] = []

    async def setup(self) -> None:  # pragma: no cover - nie aufgerufen
        return None

    async def handle_command(self, entity, command, data):  # type: ignore[override]
        self.befehle.append((entity.id, command, dict(data)))

    def starts(self) -> list[tuple[str, str, dict]]:
        return [b for b in self.befehle if b[1] in ("play_radio", "play_playlist")]


def spiel(titel, **mehr):
    return {"state": "playing", "track": titel, "artist": "Die Beispielband", "volume": 35, "image": COVER,
            "duration": 200.0, "position": 10.0, "position_at": time.time(), "app": "Spotify", **mehr}


@pytest.fixture
def haus(tmp_path):
    """Ein laufender Hub mit Boxen in fünf Zimmern, einem Fernseher, einer Gruppe, Radio und Spotify."""
    with laufend(tmp_path, users=NUTZER, rooms=RAEUME) as (hub, client):
        attrappe = Attrappe()
        hub.integrations._integrations["probeklang"] = attrappe
        for demo in ("demo.speaker_kitchen", "demo.speaker_group", "demo.tv_livingroom", "demo.music"):
            client.portal.call(hub.registry.remove, demo)
        zeilen = (
            (KUECHE, "Küche Box", "Küche", spiel("Sonntagmorgen")),
            (WOHNEN, "Wohnzimmer Box", "Wohnzimmer", spiel("SRF 3 Live", app="TuneIn")),
            (WOHNEN2, "Wohnzimmer Regal", "Wohnzimmer", spiel("SRF 3 Live", app="TuneIn")),
            (KINDER, "Kinderzimmer Box", "Kinderzimmer", spiel("Gutenachtgeschichte")),
            (SCHLAF, "Schlafzimmer Box", "Schlafzimmer", {**spiel("Regen"), "state": "paused"}),
            (FLUR, "Flur Box", "Flur", {"state": "idle", "volume": 30}),
            (TV, "Fernseher", "Wohnzimmer", {**spiel("Film"), "has_screen": True}),
            (GRUPPE, "Ganze Wohnung", None, spiel("Sonntagmorgen", is_group=True)),
        )
        for kennung, name, raum, zustand in zeilen:
            client.portal.call(
                hub.registry.add,
                Entity(id=kennung, kind=EntityKind.MEDIA_PLAYER, name=name, integration="probeklang",
                       room=raum, rooms=[raum] if raum else [], state=dict(zustand), commands=list(BEFEHLE)),
            )
        client.portal.call(
            hub.registry.add,
            Entity(id=RADIO, kind=EntityKind.MEDIA_PLAYER, name="Radio", integration="probeklang", room=None,
                   state={"state": "playing", "stations": ["Radio SRF 3", "Radio Pilatus"], "image": COVER},
                   commands=["play_radio", "play", "pause", "play_on", "set_volume"]),
        )
        client.portal.call(
            hub.registry.add,
            Entity(id=SPOTIFY, kind=EntityKind.MEDIA_PLAYER, name="Spotify", integration="probeklang", room=None,
                   state={"state": "idle", "playlists": ["Sonntag", "Kochen"], "image": COVER},
                   commands=["play_playlist", "play_on", "play", "pause"]),
        )
        hub.data.set("musik_favoriten", [
            {"id": "f1", "kind": "station", "name": "Radio SRF 3", "player": "", "device": "Kinderzimmer Box"},
            {"id": "f2", "kind": "playlist", "name": "Kochen", "player": "", "device": ""},
            {"id": "f3", "kind": "playlist", "name": "Gelöscht", "player": "", "device": ""},
        ])
        yield hub, client, attrappe


def lesen(client, token: str = BESITZER, **kopf):
    return client.get("/api/haus3d/klang", headers={**auth(token), **kopf})


def spielen(client, token: str, box: str, art: str, name: str):
    return client.post("/api/haus3d/klang/spielen", json={"box": box, "art": art, "name": name}, headers=auth(token))


def ids(antwort, feld="karten"):
    return sorted(k["id"] for k in antwort.json()[feld])


# ── Lesen: wer sieht was ──────────────────────────────────────────────────


def test_der_besitzer_sieht_jede_spielende_oder_pausierte_box_und_zusammengelegt_eine_karte_je_zimmer(haus):
    _hub, client, _a = haus
    antwort = lesen(client)
    assert antwort.status_code == 200
    # Zwei Boxen im Wohnzimmer mit demselben Titel: eine Karte, die zweite steht unter ``mit``.
    assert ids(antwort) == sorted([HA[KUECHE], HA[WOHNEN], HA[KINDER], HA[SCHLAF]])
    wohnen = next(k for k in antwort.json()["karten"] if k["id"] == HA[WOHNEN])
    assert wohnen["mit"] == [HA[WOHNEN2]]


def test_ein_fernseher_und_die_zuspieler_bekommen_nie_eine_karte(haus):
    _h, client, _a = haus
    for konto in ALLE.values():
        antwort = lesen(client, konto)
        gesehen = ids(antwort)
        assert HA[TV] not in gesehen and HA[RADIO] not in gesehen and HA[SPOTIFY] not in gesehen and HA[GRUPPE] not in gesehen


def test_eine_person_mit_raumschranke_sieht_nur_die_karten_ihrer_zimmer(haus):
    _h, client, _a = haus
    assert ids(lesen(client, TEILZEIT)) == sorted([HA[KUECHE], HA[WOHNEN]])


def test_ein_kind_im_zimmer_sieht_nur_die_eigene_box(haus):
    _h, client, _a = haus
    assert ids(lesen(client, KIND_ZIMMER)) == [HA[KINDER]]


def test_ein_kind_ohne_raumliste_sieht_wie_in_der_app_das_ganze_haus_aber_ohne_sender(haus):
    _h, client, _a = haus
    antwort = lesen(client, KIND)
    assert HA[KUECHE] in ids(antwort)
    daten = antwort.json()
    assert daten["darf"]["quellen"] is False and daten["sender"] == [] and daten["playlists"] == [] and daten["boxen"] == []


def test_ein_gast_hat_kein_3d_haus_und_bekommt_403(haus):
    _h, client, _a = haus
    assert lesen(client, GAST).status_code == 403
    assert spielen(client, GAST, HA[KUECHE], "station", "Radio SRF 3").status_code == 403


def test_ohne_token_und_mit_falschem_token_ist_es_401(haus):
    _h, client, _a = haus
    assert client.get("/api/haus3d/klang").status_code == 401
    assert client.get("/api/haus3d/klang", headers=auth(FREMD)).status_code == 401
    assert client.post("/api/haus3d/klang/spielen", json={}).status_code == 401


def test_ein_token_in_der_adresse_gilt_nie_auch_nicht_neben_dem_richtigen_kopf(haus):
    _h, client, _a = haus
    assert client.get(f"/api/haus3d/klang?token={BESITZER}").status_code == 401
    assert client.get(f"/api/haus3d/klang?token={BESITZER}", headers=auth()).status_code == 401
    antwort = client.post(f"/api/haus3d/klang/spielen?token={BESITZER}", json={"box": HA[KUECHE], "art": "station", "name": "Radio SRF 3"}, headers=auth())
    assert antwort.status_code == 401


def test_die_antwort_traegt_nie_eine_adresse_nie_ein_bild_und_nie_no_cache_fehlt_nicht(haus):
    """Entscheid des Nutzers: kein Cover aus dem Netz. Die Adressen stehen im Zustand der Boxen - hier nicht."""
    _h, client, _a = haus
    for konto in ALLE.values():
        antwort = lesen(client, konto)
        text = antwort.text
        assert "http" not in text and "cdn.example" not in text and "cover" not in text and "image" not in text
        assert antwort.headers["cache-control"] == "no-store"


def test_es_gibt_keine_route_fuer_cover(haus):
    """Cover aus dem Netz: nein (Entscheid). «Musik folgt der Bewegung» hat seit Punkt 790 ihre eigene Route
    (``tests/test_haus3dfolgenrouten.py``); ein Bild gibt es dort nicht."""
    _h, client, _a = haus
    pfad = "/api/haus3d/klang/cover/media_player.probeklang_kueche"
    assert client.get(pfad, headers=auth()).status_code in (404, 405)
    assert client.post(pfad, json={"box": "x"}, headers=auth()).status_code in (404, 405)


def test_die_karte_hat_buchstabe_und_farbe_statt_eines_covers(haus):
    _h, client, _a = haus
    karte = next(k for k in lesen(client).json()["karten"] if k["id"] == HA[KUECHE])
    assert karte["buchstabe"] == "S" and 0 <= karte["farbe"] < haus3dklang.PALETTE_GROESSE
    assert karte["kann"]["lautstaerke"] is True and karte["dauer"] == 200.0


def test_eine_box_die_ihren_zustand_wechselt_zeigt_beim_naechsten_lesen_den_neuen(haus):
    hub, client, _a = haus
    client.portal.call(hub.registry.update_state, KUECHE, {"state": "idle"})
    assert HA[KUECHE] not in ids(lesen(client))


# ── Rechte beim Starten ───────────────────────────────────────────────────


def test_der_besitzer_startet_einen_sender_auf_einer_box_ueber_einen_einzigen_befehl_des_zuspielers(haus):
    _h, client, attrappe = haus
    antwort = spielen(client, BESITZER, HA[KUECHE], "station", "Radio SRF 3")
    assert antwort.status_code == 200 and antwort.json()["ok"] is True and antwort.json()["sandbox"] is False
    assert attrappe.starts() == [(RADIO, "play_radio", {"station": "Radio SRF 3", "device": "Küche Box"})]


def test_eine_playlist_geht_an_spotify_mit_dem_namen_der_box(haus):
    _h, client, attrappe = haus
    assert spielen(client, BEWOHNER, HA[WOHNEN], "playlist", "Kochen").status_code == 200
    assert attrappe.starts() == [(SPOTIFY, "play_playlist", {"name": "Kochen", "device": "Wohnzimmer Box"})]


def test_eine_gruppe_ist_ein_ziel(haus):
    _h, client, attrappe = haus
    assert spielen(client, BESITZER, HA[GRUPPE], "station", "Radio Pilatus").status_code == 200
    assert attrappe.starts()[0][2]["device"] == "Ganze Wohnung"


def test_ein_geteiltes_wandtablet_startet_wie_ein_bewohner(haus):
    _h, client, attrappe = haus
    assert spielen(client, WAND, HA[KUECHE], "station", "Radio SRF 3").status_code == 200
    assert len(attrappe.starts()) == 1


@pytest.mark.parametrize("token", [KIND, KIND_ZIMMER])
def test_kinder_starten_nie_einen_sender_auch_nicht_in_ihrem_eigenen_zimmer_403_mit_satz(haus, token):
    _h, client, attrappe = haus
    antwort = spielen(client, token, HA[KINDER], "station", "Radio SRF 3")
    assert antwort.status_code == 403 and antwort.json()["detail"] == haus3dklang.SATZ_KEIN_RECHT
    assert attrappe.starts() == []


def test_eine_person_mit_raumschranke_startet_nichts_403_mit_eigenem_satz_auch_wenn_sie_den_zuspieler_sieht(haus):
    """Entscheid: Zimmer-beschränkte Konten (Teilzeit) bekommen 403. Das hing nur daran, dass Radio und Spotify in
    keinem Zimmer stehen; dieser Test stellt eines in ihre Küche - dann sieht sie es, und es bleibt beim 403."""
    hub, client, attrappe = haus
    antwort = spielen(client, TEILZEIT, HA[KUECHE], "station", "Radio SRF 3")
    assert antwort.status_code == 403 and antwort.json()["detail"] == haus3dklang.SATZ_RAUMSCHRANKE
    assert attrappe.starts() == []
    assert lesen(client, TEILZEIT).json()["darf"] == {
        "steuern": True, "quellen": False, "durchsage": True, "folgen": True, "testmodus": False,
    }
    # Das Radio im Zimmer der Teilzeit: Sie sieht es jetzt - und darf trotzdem nichts starten.
    client.portal.call(
        hub.registry.add,
        Entity(id="probeklang.radio_kueche", kind=EntityKind.MEDIA_PLAYER, name="Küchenradio", integration="probeklang",
               room="Küche", rooms=["Küche"], state={"state": "idle", "stations": ["Radio Pilatus"]},
               commands=["play_radio", "play_on"]),
    )
    daten = lesen(client, TEILZEIT).json()
    assert daten["darf"]["quellen"] is False and daten["sender"] == daten["boxen"] == []
    assert daten["hinweis"] == haus3dklang.SATZ_RAUMSCHRANKE
    nochmal = spielen(client, TEILZEIT, HA[KUECHE], "station", "Radio Pilatus")
    assert nochmal.status_code == 403 and attrappe.starts() == []
    # Der Besitzer sieht dasselbe Radio und startet darüber.
    assert spielen(client, BESITZER, HA[KUECHE], "station", "Radio Pilatus").status_code == 200
    assert len(attrappe.starts()) == 1


def test_der_knopf_durchsage_hierher_wird_nur_angeboten_wo_das_durchsage_blatt_senden_laesst(haus):
    """``darf.durchsage`` ist dieselbe Rechnung wie ``darf.senden`` des Durchsage-Blatts. Ein Kind sah den Knopf und bekam
    danach «Durchsagen machen die Erwachsenen im Haus» (Befund); ein Kind ohne Zimmer darf auch bei erlaubtem Schalter nicht."""
    hub, client, _a = haus

    def durchsage(konto):
        return lesen(client, konto).json()["darf"]["durchsage"]

    assert [durchsage(t) for t in (BESITZER, BEWOHNER, TEILZEIT, WAND, PROBE)] == [True] * 5
    assert durchsage(KIND) is False and durchsage(KIND_ZIMMER) is False
    hub.haus3d.durchsage_kinder_setzen(True)
    assert durchsage(KIND_ZIMMER) is True
    assert durchsage(KIND) is False  # ohne eigene Zimmer heisst «nur in die eigenen» nirgends
    # Und das Durchsage-Blatt sagt dasselbe.
    for konto in (KIND, KIND_ZIMMER, BEWOHNER):
        blatt = client.get("/api/haus3d/durchsage", headers=auth(konto)).json()
        assert blatt["darf"]["senden"] is durchsage(konto), konto


def test_nur_boxen_mit_play_url_bieten_die_durchsage_an(haus):
    _h, client, _a = haus
    # Die Boxen des Messstands können (noch) kein play_url: kein Knopf. Eine, die es kann, bekommt ihn.
    assert all(k["kann"]["durchsage"] is False for k in lesen(client).json()["karten"])


def test_das_probierkonto_wird_der_seite_als_testmodus_gemeldet_alle_anderen_nicht(haus):
    _h, client, _a = haus
    assert lesen(client, PROBE).json()["darf"]["testmodus"] is True
    assert all(lesen(client, t).json()["darf"]["testmodus"] is False for t in (BESITZER, BEWOHNER, TEILZEIT, KIND_ZIMMER, WAND))


def test_die_switch_und_der_plex_server_stehen_weder_unter_den_boxen_noch_nehmen_sie_einen_start_an(haus):
    """Beide sind ``media_player`` ohne Lautstärke und Adresse: Ein Start auf «Nintendo Switch» fiel beim Zuspieler still auf
    eine andere Box zurück, und die Seite meldete trotzdem «wird gestartet» (Befund)."""
    hub, client, attrappe = haus
    for kennung, name, befehle in (
        ("probeklang.switch", "Nintendo Switch", ["set_limit"]),
        ("probeklang.plex", "Plex", ["play", "pause", "next"]),
    ):
        client.portal.call(
            hub.registry.add,
            Entity(id=kennung, kind=EntityKind.MEDIA_PLAYER, name=name, integration="probeklang", room="Küche",
                   rooms=["Küche"], state=spiel("Etwas"), commands=befehle),
        )
    daten = lesen(client).json()
    assert {"Nintendo Switch", "Plex"}.isdisjoint({b["name"] for b in daten["boxen"]})
    assert {"Nintendo Switch", "Plex"}.isdisjoint({k["name"] for k in daten["karten"]})
    antwort = spielen(client, BESITZER, "media_player.probeklang_switch", "station", "Radio SRF 3")
    assert antwort.status_code == 404 and antwort.json()["detail"] == haus3dklang.SATZ_KEINE_BOX
    assert attrappe.starts() == []


def test_der_bereich_ist_im_blatt_gar_nicht_angeboten_wenn_darf_quellen_verneint(haus):
    _h, client, _a = haus
    for konto in (KIND, KIND_ZIMMER, TEILZEIT):
        daten = lesen(client, konto).json()
        assert daten["darf"]["quellen"] is False
        assert daten["sender"] == daten["playlists"] == daten["favoriten"] == daten["boxen"] == []
        assert daten["hinweis"]


def test_ohne_radio_und_spotify_im_haus_sagt_das_blatt_das_und_nicht_dem_besitzer_ihm_fehle_ein_recht(haus):
    """Der Besitzer sah «Dieses Konto sieht das Radio und Spotify nicht», obwohl er alles sieht: Es gab schlicht keinen
    Zuspieler im Haus. Ein Konto, dem die Zuspieler fehlen, weil es sie nicht sieht, bekommt weiter den alten Satz
    (dieser Fall steht rein im Kern, ``test_fehlt_der_zuspieler_im_ganzen_haus...``: Hier sieht jedes Konto, das Zuspieler sehen
    darf, alle)."""
    hub, client, _a = haus
    assert "hinweis" not in lesen(client).json()
    client.portal.call(hub.registry.remove, RADIO)
    client.portal.call(hub.registry.remove, SPOTIFY)
    for konto in (BESITZER, BEWOHNER, WAND):
        daten = lesen(client, konto).json()
        assert daten["darf"]["quellen"] is False
        assert daten["hinweis"] == haus3dklang.SATZ_KEIN_ZUSPIELER_IM_HAUS
    # Der Start sagt es ebenso (als Anwendungsfehler, nicht als 401/429), und die Box bleibt stumm.
    antwort = spielen(client, BESITZER, HA[KUECHE], "station", "Radio SRF 3")
    # 409, nicht 403: Niemandem fehlt ein Recht, es gibt schlicht nichts zu starten (Anwendungsfehler, wie die Regel der Datei).
    assert antwort.status_code == 409 and antwort.json()["detail"] == haus3dklang.SATZ_KEIN_ZUSPIELER_IM_HAUS
    assert antwort.json()["grund"] == "kein_zuspieler"
    # Kinder und Teilzeit behalten ihre eigenen Sätze: Dort fehlt ein Recht, nicht der Zuspieler.
    assert lesen(client, KIND).json()["hinweis"] == haus3dklang.SATZ_KEIN_RECHT
    assert lesen(client, TEILZEIT).json()["hinweis"] == haus3dklang.SATZ_RAUMSCHRANKE


def test_das_probierkonto_sieht_alles_aber_nichts_startet_antwort_sandbox_und_protokoll_testmodus(haus):
    hub, client, attrappe = haus
    daten = lesen(client, PROBE).json()
    assert daten["darf"]["quellen"] is True and "Radio SRF 3" in daten["sender"]
    antwort = spielen(client, PROBE, HA[KUECHE], "station", "Radio SRF 3")
    assert antwort.status_code == 200 and antwort.json()["sandbox"] is True
    assert attrappe.starts() == []
    assert any("play_radio (Testmodus)" in z["command"] and z["user"] == "Probe" for z in hub.audit.entries())


def test_ein_start_steht_im_zugriffsprotokoll_unter_dem_namen_des_kontos(haus):
    hub, client, _a = haus
    spielen(client, BEWOHNER, HA[KUECHE], "playlist", "Sonntag")
    zeilen = [z for z in hub.audit.entries() if z["command"] == "play_playlist"]
    assert zeilen and zeilen[0]["user"] == "Livia"


def test_der_besitzer_sieht_sender_playlists_favoriten_und_boxen(haus):
    _h, client, _a = haus
    daten = lesen(client).json()
    assert daten["sender"] == ["Radio Pilatus", "Radio SRF 3"] or sorted(daten["sender"]) == ["Radio Pilatus", "Radio SRF 3"]
    assert sorted(daten["playlists"]) == ["Kochen", "Sonntag"]
    # Der Favorit «Gelöscht» steht in keiner Liste: Er liesse sich nicht starten, also steht er nicht da.
    assert daten["favoriten"] == [{"art": "station", "name": "Radio SRF 3"}, {"art": "playlist", "name": "Kochen"}]
    namen = [b["name"] for b in daten["boxen"]]
    assert "Flur Box" in namen and "Ganze Wohnung" in namen and "Fernseher" not in namen and "Radio" not in namen


def test_ein_favorit_nennt_nie_die_box_auf_die_er_zeigt(haus):
    _h, client, _a = haus
    assert "Kinderzimmer" not in json.dumps(lesen(client).json()["favoriten"])


# ── Form und Fehler ───────────────────────────────────────────────────────


@pytest.mark.parametrize("koerper", [
    {}, {"box": HA[KUECHE]}, {"box": HA[KUECHE], "art": "album", "name": "x"}, {"box": "", "art": "station", "name": "x"},
    {"box": HA[KUECHE], "art": "station", "name": ""}, {"box": HA[KUECHE], "art": "station", "name": "   "},
    {"box": 5, "art": "station", "name": "x"}, {"box": HA[KUECHE], "art": None, "name": "x"},
    {"box": HA[KUECHE], "art": "station", "name": "x" * 500}, [], "text", 7,
    # Der Typ von ``art`` kommt vor der Suche in der Liste der Arten: Eine Liste oder ein Objekt ist nicht hashbar
    # und endete als 500 mit Traceback (gemessen).
    {"box": HA[KUECHE], "art": ["station"], "name": "x"}, {"box": HA[KUECHE], "art": {"a": 1}, "name": "x"},
    {"box": HA[KUECHE], "art": 5, "name": "x"}, {"box": HA[KUECHE], "art": True, "name": "x"},
    {"box": HA[KUECHE] + "x" * 200, "art": "station", "name": "Radio SRF 3"},
])
def test_eine_unpassende_anfrage_ist_422_mit_satz_und_nie_401_403_oder_429(haus, koerper):
    _h, client, attrappe = haus
    antwort = client.post("/api/haus3d/klang/spielen", json=koerper, headers=auth())
    assert antwort.status_code == 422 and antwort.json()["detail"] == haus3dklang.SATZ_FORM
    assert attrappe.starts() == []


def test_ein_koerper_der_kein_json_ist_oder_zu_gross_ist_geht_nicht_durch(haus):
    _h, client, attrappe = haus
    roh = client.post("/api/haus3d/klang/spielen", content=b"{kaputt", headers={**auth(), "Content-Type": "application/json"})
    assert roh.status_code in (400, 413, 422)
    gross = client.post("/api/haus3d/klang/spielen", content=b" " * 5000 + b"{}", headers={**auth(), "Content-Type": "application/json"})
    assert gross.status_code in (400, 413, 422)
    assert attrappe.starts() == []


def test_ein_gueltiger_start_der_ueber_zwei_kilobyte_gross_ist_wird_abgewiesen_und_startet_nichts(haus):
    """Die Körpergrenze zählt für sich: Ein gültiger Start mit einem langen Zusatzfeld ging früher nur deshalb nicht
    durch, weil das Leerzeichen-Polster kein JSON ist (die Mutation auf 2 MB blieb grün)."""
    _h, client, attrappe = haus
    assert routen.MAX_KOERPER == 2048  # fest, nicht gegen sich selbst gemessen: Die Grenze ist die Zusage
    koerper = json.dumps({"box": HA[KUECHE], "art": "station", "name": "Radio SRF 3", "zusatz": "x" * 2100})
    antwort = client.post("/api/haus3d/klang/spielen", content=koerper.encode(), headers={**auth(), "Content-Type": "application/json"})
    assert antwort.status_code in (400, 413, 422) and attrappe.starts() == []
    knapp = json.dumps({"box": HA[KUECHE], "art": "station", "name": "Radio SRF 3"})
    assert len(knapp) < routen.MAX_KOERPER
    assert client.post("/api/haus3d/klang/spielen", content=knapp.encode(), headers={**auth(), "Content-Type": "application/json"}).status_code == 200


def test_ein_gepolsterter_name_startet_den_sender_ohne_polster(haus):
    _h, client, attrappe = haus
    assert spielen(client, BESITZER, HA[KUECHE], "station", "  Radio SRF 3 \t").status_code == 200
    assert [b[2].get("station") for b in attrappe.starts()] == ["Radio SRF 3"]


def test_jede_antwort_der_startroute_traegt_no_store_auch_die_absagen(haus):
    """Die Antwort kann «gestartet», einen Fehlersatz oder ein Recht enthalten: Kein Zwischenspeicher behält sie."""
    _h, client, _a = haus
    antworten = [
        spielen(client, BESITZER, HA[KUECHE], "station", "Radio SRF 3"),  # 200
        spielen(client, BESITZER, HA[KUECHE], "station", "Radio SRF 3"),  # 409 Doppeltipp
        spielen(client, BESITZER, HA[KUECHE], "station", "Gibt es nicht"),  # 404
        client.post("/api/haus3d/klang/spielen", json={}, headers=auth()),  # 422
    ]
    assert [a.status_code for a in antworten] == [200, 409, 404, 422]
    assert all(a.headers.get("cache-control") == "no-store" for a in antworten)


def test_eine_box_die_es_nicht_gibt_oder_kein_ziel_ist_ist_404(haus):
    _h, client, attrappe = haus
    for box in ("media_player.erfunden", HA[RADIO], HA[SPOTIFY], HA[TV], "light.demo_light_livingroom", "../x"):
        antwort = spielen(client, BESITZER, box, "station", "Radio SRF 3")
        assert antwort.status_code == 404, box
        assert antwort.json()["detail"] == haus3dklang.SATZ_KEINE_BOX
    assert attrappe.starts() == []


def test_ein_name_den_kein_zuspieler_fuehrt_erreicht_keinen_zuspieler(haus):
    _h, client, attrappe = haus
    for art, name in (("station", "Radio Erfunden"), ("playlist", "Radio SRF 3"), ("station", "Kochen")):
        antwort = spielen(client, BESITZER, HA[KUECHE], art, name)
        assert antwort.status_code == 404 and antwort.json()["detail"] == haus3dklang.SATZ_UNBEKANNT
    assert attrappe.befehle == []


def test_eine_box_die_nicht_antwortet_ist_ein_409_und_kein_befehl(haus):
    hub, client, attrappe = haus
    client.portal.call(hub.registry.update_state, FLUR, {"state": "idle"}, False)
    antwort = spielen(client, BESITZER, HA[FLUR], "station", "Radio SRF 3")
    assert antwort.status_code == 409 and antwort.json()["detail"] == haus3dklang.SATZ_NICHT_ERREICHBAR
    assert attrappe.starts() == []


def test_ein_doppeltipp_ist_ein_409_und_der_befehl_geht_genau_einmal_hinaus(haus):
    _h, client, attrappe = haus
    erste = spielen(client, BESITZER, HA[KUECHE], "station", "Radio SRF 3")
    zweite = spielen(client, BESITZER, HA[KUECHE], "station", "Radio SRF 3")
    assert erste.status_code == 200 and zweite.status_code == 409
    assert zweite.json()["grund"] == "zu_schnell" and zweite.json()["detail"] == haus3dklang.SATZ_DOPPELT
    assert len(attrappe.starts()) == 1


def test_zwei_verschiedene_sender_kurz_nacheinander_auf_dieselbe_box_sind_kein_doppeltipp(haus):
    """Entscheid: Der Doppeltipp-Schlüssel trägt den Namen. Wer sich binnen zwei Sekunden für einen anderen Sender
    entscheidet, will den anderen - ein 409 «Eben schon gestartet» wäre falsch, und der Wunsch ginge verloren. Gleicher
    Sender, gleiche Box bleibt der Doppeltipp (der Test darüber)."""
    _h, client, attrappe = haus
    erste = spielen(client, BESITZER, HA[KUECHE], "station", "Radio SRF 3")
    zweite = spielen(client, BESITZER, HA[KUECHE], "station", "Radio Pilatus")
    dritte = spielen(client, BESITZER, HA[KUECHE], "playlist", "Kochen")
    assert (erste.status_code, zweite.status_code, dritte.status_code) == (200, 200, 200)
    assert [b[2].get("station") or b[2].get("name") for b in attrappe.starts()] == ["Radio SRF 3", "Radio Pilatus", "Kochen"]
    assert spielen(client, BESITZER, HA[KUECHE], "playlist", "Kochen").status_code == 409


def test_zu_viele_starts_in_der_minute_sind_ein_409_nie_ein_429(haus):
    _h, client, _a = haus
    codes = []
    for i in range(haus3dklang.JE_MINUTE + 2):
        art, name = (("station", "Radio SRF 3"), ("station", "Radio Pilatus"), ("playlist", "Kochen"), ("playlist", "Sonntag"))[i % 4]
        box = (HA[KUECHE], HA[WOHNEN], HA[SCHLAF], HA[KINDER], HA[FLUR], HA[GRUPPE])[i % 6]
        codes.append(spielen(client, BESITZER, box, art, name).status_code)
    assert 429 not in codes and codes[-1] == 409 and codes[0] == 200


def test_eine_absage_der_befehlsroute_kommt_als_satz_409_zurueck_und_gibt_den_platz_frei(haus, monkeypatch):
    hub, client, attrappe = haus

    async def kaputt(entity, command, data):
        raise RuntimeError("Spotify kennt die Box nicht")

    monkeypatch.setattr(attrappe, "handle_command", kaputt)
    antwort = spielen(client, BESITZER, HA[KUECHE], "playlist", "Kochen")
    assert antwort.status_code == 409 and antwort.json()["ok"] is False and antwort.json()["detail"]
    assert "Spotify" not in antwort.text  # die Meldung der Box bleibt im Log, nicht im Blatt
    assert antwort.json()["grund"] == "verschluckt"
    # Der Platz im Doppeltipp-Schutz war frei: derselbe Start gleich noch einmal ist kein Doppeltipp.
    assert spielen(client, BESITZER, HA[KUECHE], "playlist", "Kochen").json()["grund"] == "verschluckt"


@pytest.mark.parametrize("status", [401, 429])
def test_ist_die_anmeldung_selbst_weg_geht_der_code_unveraendert_durch_und_wird_kein_satz(haus, monkeypatch, status):
    """401 und 429 gelten für die ganze Anfrage (die Brücke liest sie als «Zutritt verloren» und «gebremst»), nicht für
    diese Box: Sie dürfen nicht als Satz mit 409 im Blatt landen - und der Platz im Doppeltipp-Schutz wird frei."""
    from fastapi import HTTPException

    _h, client, attrappe = haus

    async def weg(entity, command, data):
        raise HTTPException(status_code=status, detail="Anmeldung weg")

    monkeypatch.setattr(attrappe, "handle_command", weg)
    antwort = spielen(client, BESITZER, HA[KUECHE], "playlist", "Kochen")
    assert antwort.status_code == status
    monkeypatch.undo()
    assert spielen(client, BESITZER, HA[KUECHE], "playlist", "Kochen").status_code == 200


def test_der_satz_zu_einer_absage_der_befehlsroute_ist_ein_fester_und_traegt_weder_adresse_noch_boxnamen(haus, monkeypatch):
    """Der Text eines ``HomePilotError`` der Integration (oft mit Adresse) ging früher ungefiltert ins Blatt."""
    from homepilot.core.errors import HomePilotError

    _h, client, attrappe = haus

    async def kaputt(entity, command, data):
        raise HomePilotError("Keine der 2 Adressen ... for url 'http://10.1.2.3:8009/stream' (Küche Box)")

    monkeypatch.setattr(attrappe, "handle_command", kaputt)
    antwort = spielen(client, BESITZER, HA[KUECHE], "playlist", "Kochen")
    assert antwort.status_code == 409 and antwort.json()["grund"] == "box"
    assert antwort.json()["detail"] == haus3dklang.SATZ_BEFEHL_GESCHEITERT
    for verboten in ("10.1.2.3", "http", "Küche", "media_player", "Adressen"):
        assert verboten not in antwort.text


def test_eine_ausnahme_des_zuspielers_steht_im_log_nur_als_art_ohne_text_und_ohne_traceback(haus, monkeypatch, caplog):
    """Der Text einer ValueError des Zuspielers nennt alle Boxen («Sichtbar sind: …»); ``log.exception`` schrieb ihn samt
    Traceback ins Log, obwohl die Doku sagt, das Log nenne nie einen Boxnamen (gemessen: zwei Zeilen mit den Namen)."""
    _h, client, attrappe = haus

    async def kaputt(entity, command, data):
        raise ValueError("'Küche Box' liess sich nicht erreichen. Sichtbar sind: Kinderzimmer Box, Küche Box")

    monkeypatch.setattr(attrappe, "handle_command", kaputt)
    with caplog.at_level(logging.DEBUG):
        antwort = spielen(client, BESITZER, HA[KUECHE], "playlist", "Kochen")
    assert antwort.json()["grund"] == "verschluckt" and antwort.json()["detail"] == routen.SATZ_VERSCHLUCKT
    zeilen = [z for z in caplog.text.splitlines() if "haus3d_klang" in z]
    assert zeilen and any("fehler=ValueError" in z for z in zeilen)
    assert "Traceback" not in caplog.text
    for verboten in ("Küche", "Kinderzimmer", "Sichtbar", "Kochen", "liess sich"):
        assert verboten not in caplog.text, verboten


def test_eine_absage_mit_status_steht_im_log_nur_als_zahl(haus, monkeypatch, caplog):
    from fastapi import HTTPException

    _h, client, attrappe = haus

    async def abgelehnt(entity, command, data):
        raise HTTPException(status_code=409, detail="Die Box 'Küche Box' unter 10.1.2.3 ist nicht bereit.")

    monkeypatch.setattr(attrappe, "handle_command", abgelehnt)
    with caplog.at_level(logging.DEBUG):
        spielen(client, BESITZER, HA[KUECHE], "playlist", "Kochen")
    text = "\n".join(z for z in caplog.text.splitlines() if "haus3d_klang" in z)
    assert "ok=0 status=409" in text
    for verboten in ("Küche", "10.1.2.3", "Kochen"):
        assert verboten not in text


def test_das_log_nennt_nur_zahlen_nie_titel_box_oder_sender(haus, caplog):
    _h, client, _a = haus
    with caplog.at_level(logging.INFO):
        spielen(client, BESITZER, HA[KINDER], "station", "Radio SRF 3")
        lesen(client)
    text = caplog.text
    assert "haus3d_klang user=Stefan art=station ok=1" in text
    for verboten in ("Radio SRF 3", "Kinderzimmer", "Gutenacht", "Küche", "Sonntagmorgen"):
        assert verboten not in "\n".join(z for z in text.splitlines() if "haus3d_klang" in z)


# ── Knöpfe und Regler: nur über die Dienstroute ──────────────────────────


def dienst(client, token, service, entity, **daten):
    return client.post("/api/haus3d/dienst", json={"domain": "media_player", "service": service,
                                                  "data": {"entity_id": entity, **daten}}, headers=auth(token))


def test_weiter_und_lautstaerke_gehen_ueber_die_dienstroute_auf_sichtbare_boxen(haus):
    _h, client, attrappe = haus
    assert dienst(client, BEWOHNER, "media_next_track", HA[KUECHE]).json()["ausgefuehrt"] == 1
    assert dienst(client, BEWOHNER, "volume_set", HA[KUECHE], volume_level=0.5).json()["ausgefuehrt"] == 1
    assert [(b[1], b[2]) for b in attrappe.befehle] == [("next", {}), ("set_volume", {"volume": 50})]


def test_ein_kind_steuert_nur_die_box_im_eigenen_zimmer(haus):
    _h, client, attrappe = haus
    assert dienst(client, KIND_ZIMMER, "media_pause", HA[KINDER]).json()["ausgefuehrt"] == 1
    fremd = dienst(client, KIND_ZIMMER, "media_pause", HA[KUECHE]).json()
    assert fremd["ausgefuehrt"] == 0 and fremd["fehler"]
    assert [b[0] for b in attrappe.befehle] == [KINDER]


def test_eine_person_mit_raumschranke_erreicht_die_box_im_kinderzimmer_nicht(haus):
    _h, client, attrappe = haus
    assert dienst(client, TEILZEIT, "media_next_track", HA[KINDER]).json()["ausgefuehrt"] == 0
    assert attrappe.befehle == []


def test_das_probierkonto_drueckt_knoepfe_aber_keine_box_erreicht_der_befehl(haus):
    hub, client, attrappe = haus
    assert dienst(client, PROBE, "media_next_track", HA[KUECHE]).json()["ausgefuehrt"] == 1
    assert attrappe.befehle == []
    assert any("(Testmodus)" in z["command"] for z in hub.audit.entries())


def test_einen_titel_starten_kann_die_dienstroute_weiter_nicht(haus):
    """``media_player.play_media`` bleibt für NeonPlan abgelehnt: Starten geht nur über ``klang/spielen``."""
    _h, client, attrappe = haus
    antwort = dienst(client, BESITZER, "play_media", HA[KUECHE], media_content_id="x", media_content_type="music")
    assert antwort.json()["ausgefuehrt"] == 0 and "3D-Haus" in antwort.json()["fehler"][0]["message"]
    assert attrappe.befehle == []


# ── Gruppen: nur gezeigt, nur sichtbare Mitglieder, nie in der Anfrage ──


@pytest.fixture
def mit_gruppe(haus):
    hub, client, attrappe = haus
    aufrufe: list[str] = []

    async def leser(gruppe: str) -> list[str]:
        aufrufe.append(gruppe)
        await asyncio.sleep(0.15)
        return [KUECHE, WOHNEN, WOHNEN2, KINDER, SCHLAF]

    hub.haus3d.klang = Gruppenstand(hub, leser)
    # Die Gruppe steht im Wohnzimmer: Wer die Boxen dort nicht sieht, sieht auch sie nicht.
    gruppe = hub.registry.get(GRUPPE)
    client.portal.call(hub.registry.remove, GRUPPE)
    client.portal.call(hub.registry.add, Entity(
        id=GRUPPE, kind=EntityKind.MEDIA_PLAYER, name=gruppe.name, integration="probeklang",
        room="Wohnzimmer", rooms=["Wohnzimmer"], state=dict(gruppe.state), commands=list(BEFEHLE)))
    return hub, client, attrappe, aufrufe


def warten(client, sekunden=0.4):
    client.portal.call(asyncio.sleep, sekunden)


def test_die_mitglieder_kommen_nie_in_der_anfrage_sondern_beim_naechsten_lesen(mit_gruppe):
    _h, client, _a, aufrufe = mit_gruppe
    t0 = time.monotonic()
    erste = lesen(client)
    assert time.monotonic() - t0 < 0.12  # die Abfrage dauert 0,15 s: die Anfrage wartet nicht darauf
    gruppe = erste.json()["gruppen"][0]
    assert gruppe["stand"] == "unbekannt" and gruppe["mitglieder"] == []
    warten(client)
    zweite = lesen(client).json()["gruppen"][0]
    assert zweite["stand"] == "gelesen" and len(zweite["mitglieder"]) == 5 and aufrufe == [GRUPPE]


def test_zwei_lesende_in_kurzer_folge_loesen_hoechstens_eine_abfrage_je_gruppe_aus(mit_gruppe):
    _h, client, _a, aufrufe = mit_gruppe
    for _ in range(4):
        lesen(client)
    warten(client)
    for _ in range(3):
        lesen(client)
    assert aufrufe == [GRUPPE]


def test_eine_person_mit_raumschranke_sieht_von_der_gruppe_nur_ihre_mitglieder(mit_gruppe):
    _h, client, _a, _aufrufe = mit_gruppe
    lesen(client, TEILZEIT)
    warten(client)
    gruppe = lesen(client, TEILZEIT).json()["gruppen"][0]
    assert sorted(gruppe["mitglieder"]) == sorted([HA[KUECHE], HA[WOHNEN], HA[WOHNEN2]])
    text = json.dumps(lesen(client, TEILZEIT).json())
    assert HA[KINDER] not in text and HA[SCHLAF] not in text


def test_ein_kind_im_zimmer_sieht_keine_gruppe_ohne_eigene_mitglieder_aber_nie_die_der_anderen(mit_gruppe):
    _h, client, _a, _aufrufe = mit_gruppe
    lesen(client, KIND_ZIMMER)
    warten(client)
    daten = lesen(client, KIND_ZIMMER).json()
    # Die Gruppe selbst hat kein Zimmer und ist für das Kind unsichtbar - und mit ihr alle Mitglieder.
    assert daten["gruppen"] == []
    assert HA[KUECHE] not in json.dumps(daten)


def test_ohne_gruppe_im_haus_gibt_es_keine_gruppen_und_keine_abfrage(haus):
    hub, client, _a = haus
    client.portal.call(hub.registry.remove, GRUPPE)
    assert lesen(client).json()["gruppen"] == []
    assert hub.haus3d.klang.abfragen == 0


def test_eine_stille_gruppe_wird_nicht_nachgelesen(mit_gruppe):
    hub, client, _a, aufrufe = mit_gruppe
    client.portal.call(hub.registry.update_state, GRUPPE, {"state": "idle"})
    lesen(client)
    warten(client)
    assert aufrufe == []


# ── Keine Wege neben der Befehlsroute ────────────────────────────────────

QUELLEN = [
    Path(routen.__file__),
    Path(routen.__file__).parents[2] / "core" / "haus3dklang.py",
    Path(routen.__file__).parents[2] / "core" / "haus3dklangdienst.py",
]


def _aufrufe_von(baum: ast.AST, name: str) -> list[ast.Call]:
    return [n for n in ast.walk(baum) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == name]


def test_die_routen_benutzen_genau_eine_route_des_hubs_die_befehlsroute_der_kacheln():
    baum = ast.parse(QUELLEN[0].read_text(encoding="utf-8"))
    pfade = {
        aufruf.args[0].value
        for aufruf in _aufrufe_von(baum, "endpunkt")
        if aufruf.args and isinstance(aufruf.args[0], ast.Constant)
    }
    assert pfade == {"/api/entities/{entity_id}/command"}


@pytest.mark.parametrize("name", [
    "verschieben", "umziehen", "favorit_abspielen", "abspielen", "group_members", "favorit_ziel",
    "dispatch_command", "durchsage_zurueck", "zustand_merken", "ausblenden", "einblenden",
])
def test_die_bestandswege_move_members_und_favorites_play_und_ton_verschieben_werden_nie_benutzt(name):
    """``/api/media/{id}/move``, ``…/members`` und ``/favorites/{id}/play`` prüfen die Sichtbarkeit nicht
    selbst; ``ton.verschieben`` wählt den ersten Zuspieler statt des spielenden. Keine der drei Dateien
    greift darauf zu - weder als Aufruf noch als Attribut."""
    for datei in QUELLEN:
        baum = ast.parse(datei.read_text(encoding="utf-8"))
        angriffe = [n.attr for n in ast.walk(baum) if isinstance(n, ast.Attribute)]
        angriffe += [n.id for n in ast.walk(baum) if isinstance(n, ast.Name)]
        assert name not in angriffe, f"{datei.name}: {name}"


def test_kein_text_der_drei_dateien_ruft_eine_adresse_der_medienrouten_auf():
    for datei in QUELLEN:
        baum = ast.parse(datei.read_text(encoding="utf-8"))
        for knoten in ast.walk(baum):
            if isinstance(knoten, ast.Constant) and isinstance(knoten.value, str) and not knoten.value.endswith(("\n", ".")):
                assert "/api/media" not in knoten.value, datei.name


def test_die_dienstdatei_fuehrt_nichts_aus_sie_liest_nur_mitglieder():
    text = QUELLEN[2].read_text(encoding="utf-8")
    for wort in ("dispatch_command", "handle_command", ".dispatch(", "audit"):
        assert wort not in text


def test_der_quellwaechter_des_3d_hauses_sieht_alle_drei_neuen_dateien_und_findet_sie_sauber():
    from .test_haus3d_erweiterungen import VERBOTEN, routenquellen

    namen = {d.name for d in routenquellen()}
    assert {"haus3dklang.py", "haus3dklangdienst.py"} <= namen
    for datei in routenquellen():
        if "klang" in datei.name:
            text = datei.read_text(encoding="utf-8")
            assert not any(w in text for w in VERBOTEN)


def test_eine_absage_mit_satz_der_befehlsroute_gibt_den_platz_im_doppeltipp_schutz_frei(haus, monkeypatch):
    """Der Platz wird auch frei, wenn die Befehlsroute mit einer Absage antwortet (nicht nur bei einem Absturz)."""
    from fastapi import HTTPException

    hub, client, attrappe = haus

    async def abgelehnt(entity, command, data):
        raise HTTPException(status_code=409, detail="Die Box ist gerade nicht bereit.")

    monkeypatch.setattr(attrappe, "handle_command", abgelehnt)
    erste = spielen(client, BESITZER, HA[KUECHE], "playlist", "Kochen")
    zweite = spielen(client, BESITZER, HA[KUECHE], "playlist", "Kochen")
    assert erste.status_code == 409 and zweite.status_code == 409
    assert zweite.json()["grund"] != "zu_schnell"
