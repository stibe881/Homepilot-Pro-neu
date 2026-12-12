"""Das Bildschirmbild an der Tür des Hubs: wer was sieht, wer einrichtet, was ins Log kommt (Punkt 787).

Jeder Test nennt den Fall, gegen den er steht. Fernseher, Fühler und Kameras
sind erfunden, die Pläne klein und erfunden.
"""

from __future__ import annotations

import json
import logging

import pytest

from homepilot.api import unschreibbar
from homepilot.core import haus3d
from homepilot.core.entity import Entity, EntityKind
from homepilot.core.haus3dplan import leerer_plan

from .test_haus3d_api import (
    BESITZER,
    BEWOHNER,
    GAST,
    KIND,
    KIND_ZIMMER,
    PROBE,
    ROOMS,
    auth,
    laufend,
    stand,
)
from .test_haus3d_kamerarouten import ANDERE, EINGANG, KAMERAS, KINDER, Attrappe

TV_STUBE = "probetv.stube"
TV_KINDER = "probetv.kinder"
TV_STUBE_HA = haus3d.kennung({"id": TV_STUBE, "kind": "media_player"})
TV_KINDER_HA = haus3d.kennung({"id": TV_KINDER, "kind": "media_player"})
KONTAKT = "probesensor.fenster"
KONTAKT_HA = haus3d.kennung({"id": KONTAKT, "kind": "binary_sensor"})
KONTAKT_KINDER = "probesensor.spielzeug"
KONTAKT_KINDER_HA = haus3d.kennung({"id": KONTAKT_KINDER, "kind": "binary_sensor"})
SCHLOSS_HA = "lock.nuki_tuer"

#: Die Möbel des Plans: (Kennung, Art, gebundenes Gerät).
MOEBEL = (
    ("m_wand", "tv_wall", TV_STUBE_HA),
    ("m_brett", "tv_board", TV_KINDER_HA),
    ("m_pult", "desk", None),
    ("m_schloss", "tv_wall", SCHLOSS_HA),
)
ALLE = {"m_wand", "m_brett", "m_pult", "m_schloss"}

TAFEL = {"farbe": "rot", "symbol": "ausruf", "text": "Fenster offen"}


def plan_mit_moebel() -> dict:
    etage = {
        "id": "eg",
        "name": "Erdgeschoss",
        "rooms": [{"id": "r0", "name": "Stube", "area_id": None, "points": [[0, 0], [6, 0], [6, 4], [0, 4]]}],
        "walls": [],
        "placements": [],
        "furniture": [
            {"id": kennung, "type": art, "x": 1.0 + i, "z": 1.0, "rotation": 0, "w": 1.2, "d": 0.4, "h": 0.8,
             "entity": gebunden}
            for i, (kennung, art, gebunden) in enumerate(MOEBEL)
        ]
        + [{"id": "m_sofa", "type": "sofa", "x": 3, "z": 3, "rotation": 0, "w": 2, "d": 1, "h": 0.8}],
        "openings": [],
    }
    return {**leerer_plan(), "floors": [etage]}


@pytest.fixture
def bild(tmp_path):
    """Ein laufender Hub: zwei Fernseher, zwei Melder, drei Kameras, ein Plan mit vier Bildschirmen."""
    nutzer = [
        {"name": "Stefan", "role": "besitzer", "token": BESITZER},
        {"name": "Livia", "role": "bewohner", "token": BEWOHNER},
        {"name": "Maja", "role": "kind", "token": KIND},  # keine Raumliste
        {"name": "Noah", "role": "kind", "token": KIND_ZIMMER, "rooms": ["Kinderzimmer"]},
        {"name": "Besuch", "role": "gast", "token": GAST, "features": ["licht", "raeume"]},
        {"name": "Probe", "role": "besitzer", "token": PROBE, "sandbox": True},
        {"name": "Wand", "role": "bewohner", "token": ANDERE, "shared": True},
    ]
    with laufend(tmp_path, users=nutzer, rooms=ROOMS) as (hub, client):
        attrappe = Attrappe()
        hub.integrations._integrations["probecam"] = attrappe
        for hub_id, name, raum in KAMERAS:
            client.portal.call(
                hub.registry.add,
                Entity(id=hub_id, kind=EntityKind.CAMERA, name=name, integration="probecam", room=raum,
                       state={"state": "online", "motion": "off", "privacy": "off"}, commands=[]),
            )
        for hub_id, name, raum, geheim in (
            (TV_STUBE, "Fernseher Stube", "Wohnzimmer", "Wetterbericht"),
            (TV_KINDER, "Fernseher Kinder", "Kinderzimmer", "Kindersendung"),
        ):
            client.portal.call(
                hub.registry.add,
                Entity(id=hub_id, kind=EntityKind.MEDIA_PLAYER, name=name, integration="probetv", room=raum,
                       state={"state": "playing", "has_screen": True, "app": "YouTube",
                              "app_id": "com.google.android.youtube.tv", "track": geheim},
                       commands=["dpad_up"]),
            )
        for hub_id, name, raum in ((KONTAKT, "Fenster", "Wohnzimmer"), (KONTAKT_KINDER, "Spielzeug", "Kinderzimmer")):
            client.portal.call(
                hub.registry.add,
                Entity(id=hub_id, kind=EntityKind.BINARY_SENSOR, name=name, integration="probesensor", room=raum,
                       state={"state": "on"}, commands=[]),
            )
        antwort = client.post(
            "/api/haus3d/ruf",
            json={"msg": {"type": "neonplan3d/building/save", "building": plan_mit_moebel(), "base_revision": 0}},
            headers=auth(),
        )
        assert antwort.json()["ok"], antwort.text
        yield hub, client, attrappe


def lage(client, token: str = BESITZER) -> dict:
    antwort = client.get("/api/haus3d/bildschirme", headers=auth(token))
    assert antwort.status_code == 200, antwort.text
    return antwort.json()


def moebel_ids(antwort: dict) -> set[str]:
    return {b["moebel"] for b in antwort["bildschirme"]}


def eintrag(antwort: dict, kennung: str) -> dict:
    return next(b for b in antwort["bildschirme"] if b["moebel"] == kennung)


def setzen(client, bildschirme: dict, token: str = BESITZER):
    return client.put("/api/haus3d/bildschirme", json={"bildschirme": bildschirme}, headers=auth(token))


# ── Wer welche Bildschirme sieht ────────────────────────────────────────


@pytest.mark.parametrize(
    ("token", "erwartet"),
    [
        # Wer einrichten darf, sieht auch die Bildschirme ohne Gerät (``m_pult``, ``m_schloss``:
        # das Möbel am Schloss gilt als ungebunden); alle anderen nur, was ein Gerät zeigt.
        (BESITZER, {"m_wand", "m_brett", "m_pult", "m_schloss"}),
        (BEWOHNER, {"m_wand", "m_brett", "m_pult", "m_schloss"}),
        (ANDERE, {"m_wand", "m_brett", "m_pult", "m_schloss"}),
        (PROBE, {"m_wand", "m_brett"}),
        (KIND, {"m_wand", "m_brett"}),  # Kind ohne Raumliste: das ganze Haus
        (KIND_ZIMMER, {"m_brett"}),
    ],
)
def test_jedes_konto_sieht_genau_die_bildschirme_seiner_geraete(bild, token, erwartet):
    _hub, client, _a = bild
    antwort = lage(client, token)
    assert moebel_ids(antwort) == erwartet


def test_kind_mit_raumschranke_sieht_keinen_bildschirm_im_wohnzimmer(bild):
    _hub, client, _a = bild
    antwort = lage(client, KIND_ZIMMER)
    assert "m_wand" not in moebel_ids(antwort)
    # Auch nirgends sonst in der Antwort: weder die Kennung des Fernsehers noch sein Titel.
    text = json.dumps(antwort, ensure_ascii=False)
    assert TV_STUBE_HA not in text and "Wetterbericht" not in text and "Fernseher Stube" not in text


def test_ein_bildschirm_am_schloss_zeigt_nichts_vom_schloss(bild):
    _hub, client, _a = bild
    for token in (BESITZER, KIND, ANDERE):
        antwort = lage(client, token)
        # Das Möbel am Schloss ist ein Bildschirm ohne Gerät: für den Besitzer sichtbar zum
        # Einrichten, aber ohne Schloss, Zustand oder Namen.
        text = json.dumps(antwort, ensure_ascii=False)
        assert SCHLOSS_HA not in text and "Haustür" not in text
    assert eintrag(lage(client), "m_schloss")["entity"] is None


def test_der_gast_bekommt_ein_403_und_wer_nichts_schickt_ein_401(bild):
    _hub, client, _a = bild
    assert client.get("/api/haus3d/bildschirme", headers=auth(GAST)).status_code == 403
    assert client.get("/api/haus3d/bildschirme").status_code == 401


def test_ein_token_in_der_adresse_gibt_401_auch_bei_einem_gueltigen_token(bild):
    _hub, client, _a = bild
    assert client.get(f"/api/haus3d/bildschirme?token={BESITZER}").status_code == 401
    assert client.put(f"/api/haus3d/bildschirme?token={BESITZER}", json={"bildschirme": {}}).status_code == 401


def test_die_antwort_wird_nie_zwischengespeichert(bild):
    _hub, client, _a = bild
    assert client.get("/api/haus3d/bildschirme", headers=auth()).headers["cache-control"] == "no-store"


def test_stand_und_bildschirme_nennen_je_konto_dieselben_geraete(bild):
    _hub, client, _a = bild
    gebunden = {t for _k, _a2, t in MOEBEL if t}
    for token in (BESITZER, BEWOHNER, KIND, KIND_ZIMMER, PROBE, ANDERE):
        im_stand = set(stand(client, token)["states"])
        hier = {b["entity"] for b in lage(client, token)["bildschirme"] if b["entity"]}
        assert hier == {g for g in gebunden if g in im_stand and not g.startswith("lock.")}, token


# ── Was auf dem Bildschirm steht ────────────────────────────────────────


def test_der_fernseher_der_stube_zeigt_app_farbe_und_titel(bild):
    _hub, client, _a = bild
    wand = eintrag(lage(client), "m_wand")
    assert wand["an"] is True
    assert wand["app"] == "YouTube"
    assert wand["titel"] == "Wetterbericht" and wand["zeichen"] == "W"
    assert wand["farbe"].startswith("#") and wand["schrift"].startswith("#")
    assert wand["name"] == "Fernseher Stube"


def test_ein_ausgeschalteter_fernseher_ist_aus(bild):
    hub, client, _a = bild
    client.portal.call(hub.registry.update_state, TV_STUBE, {"state": "off"})
    wand = eintrag(lage(client), "m_wand")
    assert wand["an"] is False and wand["titel"] is None


def test_ohne_geraet_ist_ein_unbelegter_bildschirm_nur_fuer_den_sichtbar_der_einrichtet(bild):
    _hub, client, _a = bild
    assert "m_pult" in moebel_ids(lage(client, BESITZER))
    assert eintrag(lage(client, BESITZER), "m_pult")["entity"] is None
    for token in (KIND, KIND_ZIMMER, PROBE):
        assert "m_pult" not in moebel_ids(lage(client, token)), token


# ── Einrichten: nur, wer den Plan ändern darf ──────────────────────────


@pytest.mark.parametrize(
    ("token", "status"),
    [
        (BESITZER, 200),
        (BEWOHNER, 200),
        (KIND, 403),
        (KIND_ZIMMER, 403),
        (GAST, 403),
        (PROBE, 403),
    ],
)
def test_einrichten_darf_nur_wer_den_plan_aendern_darf(bild, token, status):
    _hub, client, _a = bild
    assert setzen(client, {"m_pult": {"quelle": {"art": "aus"}}}, token).status_code == status


def test_das_probekonto_kann_die_einstellung_nicht_speichern_und_sieht_sie_nicht_veraendert(bild):
    _hub, client, _a = bild
    assert setzen(client, {"m_pult": {"quelle": {"art": "aus"}}}, PROBE).status_code == 403
    assert eintrag(lage(client), "m_pult")["quelle"] == {"art": "auto"}


def test_wer_nicht_einrichten_darf_bekommt_weder_regeln_noch_auswahl_noch_den_knopf(bild):
    _hub, client, _a = bild
    antwort = lage(client, KIND)
    assert antwort["darf_einrichten"] is False
    assert "auswahl" not in antwort
    assert all("regeln" not in b for b in antwort["bildschirme"])
    assert lage(client, BESITZER)["darf_einrichten"] is True and "auswahl" in lage(client, BESITZER)


def test_gespeichertes_kommt_zurueck_und_ueberlebt_einen_neuen_hub_start(bild):
    hub, client, _a = bild
    regel = {"fuehler": KONTAKT_HA, "vergleich": "gleich", "wert": "on", "tafel": TAFEL}
    assert setzen(client, {"m_pult": {"quelle": {"art": "fuehler"}, "regeln": [regel]}}).status_code == 200
    pult = eintrag(lage(client), "m_pult")
    assert pult["quelle"] == {"art": "fuehler"}
    assert pult["regeln"][0]["tafel"]["text"] == "Fenster offen"
    assert pult["tafel"]["text"] == "Fenster offen" and pult["tafel"]["farbe"] == "#c62828"
    assert pult["beobachten"] == [KONTAKT_HA]
    # Auf der Platte, neben dem Plan, nicht im Plan.
    plan = client.get("/api/haus3d/stand", headers=auth()).json()
    assert "bildschirme" not in json.dumps(plan.get("building", {}))
    assert (hub.haus3d._ablage.folder / "bildschirme.json").exists()


def test_eine_fuehler_regel_die_den_zustand_nicht_trifft_zeigt_keine_tafel(bild):
    hub, client, _a = bild
    regel = {"fuehler": KONTAKT_HA, "vergleich": "gleich", "wert": "off", "tafel": TAFEL}
    setzen(client, {"m_pult": {"quelle": {"art": "fuehler"}, "regeln": [regel]}})
    assert eintrag(lage(client), "m_pult")["tafel"] is None
    client.portal.call(hub.registry.update_state, KONTAKT, {"state": "off"})
    assert eintrag(lage(client), "m_pult")["tafel"]["text"] == "Fenster offen"


def test_eine_regel_deren_fuehler_das_konto_nicht_sieht_faellt_ohne_spur_weg(bild):
    _hub, client, _a = bild
    regel = {"fuehler": KONTAKT_HA, "vergleich": "gleich", "wert": "on", "tafel": TAFEL}
    setzen(client, {"m_brett": {"quelle": {"art": "fuehler"}, "regeln": [regel]}})
    antwort = lage(client, KIND_ZIMMER)  # sieht den Melder im Wohnzimmer nicht
    pult = eintrag(antwort, "m_brett")
    assert pult["tafel"] is None and pult["beobachten"] == [TV_KINDER_HA]
    assert KONTAKT_HA not in json.dumps(antwort) and "Fenster offen" not in json.dumps(antwort)
    # Der Besitzer sieht dieselbe Regel.
    assert eintrag(lage(client), "m_brett")["tafel"]["text"] == "Fenster offen"


def test_eine_kamera_quelle_die_das_konto_nicht_sehen_darf_faellt_ohne_spur_auf_automatisch(bild):
    _hub, client, _a = bild
    setzen(client, {"m_brett": {"quelle": {"art": "kamera", "id": EINGANG}}})
    assert eintrag(lage(client, BESITZER), "m_brett")["quelle"] == {"art": "kamera", "id": EINGANG}
    for token in (KIND, KIND_ZIMMER):
        antwort = lage(client, token)
        assert eintrag(antwort, "m_brett")["quelle"] == {"art": "auto"}, token
        assert eintrag(antwort, "m_brett")["bild"] is False
        assert EINGANG not in json.dumps(antwort)


def test_ein_kind_darf_die_kamera_seines_zimmers_als_quelle_sehen_und_eines_ohne_raumliste_keine(bild):
    _hub, client, _a = bild
    setzen(client, {"m_brett": {"quelle": {"art": "kamera", "id": KINDER}}})
    brett = eintrag(lage(client, KIND_ZIMMER), "m_brett")
    assert brett["quelle"] == {"art": "kamera", "id": KINDER} and brett["bild"] is True
    # Ein Kind ohne Raumliste sieht keine Kamera - auch nicht als Quelle eines Bildschirms.
    assert eintrag(lage(client, KIND), "m_brett")["quelle"] == {"art": "auto"}


def test_das_probekonto_bekommt_keine_bildfreigabe_und_kein_bild_an_der_bildroute(bild):
    _hub, client, _a = bild
    setzen(client, {"m_wand": {"quelle": {"art": "kamera", "id": EINGANG}}})
    antwort = lage(client, PROBE)
    assert antwort["bilder"] is False and eintrag(antwort, "m_wand")["bild"] is False
    assert client.get(f"/api/haus3d/kamerabild/{EINGANG}?breite=320", headers=auth(PROBE)).status_code == 403
    assert client.get(f"/api/haus3d/kamerabild/{EINGANG}?breite=320", headers=auth()).status_code == 200


def test_die_auswahl_nennt_nur_kameras_und_fuehler_die_der_einrichter_sieht(bild):
    _hub, client, _a = bild
    auswahl = lage(client, BEWOHNER)["auswahl"]
    assert {k["id"] for k in auswahl["kameras"]} >= {EINGANG, KINDER}
    assert KONTAKT_HA in {f["id"] for f in auswahl["fuehler"]}
    assert all(f["id"].startswith(("sensor.", "binary_sensor.")) for f in auswahl["fuehler"])
    assert auswahl["grenzen"] == {"regeln": 6, "text": 24}


def test_ein_geteiltes_wandtablet_meldet_das_in_der_antwort(bild):
    _hub, client, _a = bild
    assert lage(client, ANDERE)["geteilt"] is True and lage(client, BESITZER)["geteilt"] is False


# ── Fehler sind nie 401/403/429 ausser dem Recht ───────────────────────


@pytest.mark.parametrize(
    "koerper",
    [
        {"bildschirme": {"m_gibtsnicht": {"quelle": {"art": "aus"}}}},
        {"bildschirme": {"m_sofa": {"quelle": {"art": "aus"}}}},
        {"bildschirme": {"m_pult": {"regeln": [{"fuehler": SCHLOSS_HA, "vergleich": "gleich", "wert": "on",
                                                 "tafel": TAFEL}]}}},
        {"bildschirme": {"m_pult": {"quelle": {"art": "video"}}}},
        {"bildschirme": {"m_pult": {"regeln": [{"fuehler": KONTAKT_HA, "vergleich": "gleich", "wert": "on",
                                                 "tafel": {"farbe": "pink", "text": "x"}}]}}},
        {"bildschirme": {"m_pult": {"quelle": {"art": "aus"}, "bild": "x"}}},
        {"nein": 1},
        {"bildschirme": []},
    ],
)
def test_eine_einstellung_die_nicht_passt_ist_eine_422_mit_einem_satz(bild, koerper):
    _hub, client, _a = bild
    antwort = client.put("/api/haus3d/bildschirme", json=koerper, headers=auth())
    assert antwort.status_code == 422, antwort.text
    assert isinstance(antwort.json()["detail"], str) and antwort.json()["detail"]


def test_ein_kaputter_koerper_ist_eine_422_und_ein_zu_grosser_nie_401_403_429(bild):
    _hub, client, _a = bild
    assert client.put("/api/haus3d/bildschirme", content=b"{kaputt", headers=auth()).status_code == 422
    gross = client.put("/api/haus3d/bildschirme", content=b"{" + b" " * 40000 + b"}", headers=auth())
    assert gross.status_code not in (401, 403, 429) and gross.status_code >= 400


def test_zurueckgesetzt_wird_mit_null_und_der_rest_bleibt(bild):
    _hub, client, _a = bild
    setzen(client, {"m_pult": {"quelle": {"art": "aus"}}, "m_wand": {"quelle": {"art": "aus"}}})
    assert setzen(client, {"m_pult": None}).status_code == 200
    antwort = lage(client)
    assert eintrag(antwort, "m_pult")["quelle"] == {"art": "auto"}
    assert eintrag(antwort, "m_wand")["quelle"] == {"art": "aus"}


def test_ein_bildschirm_der_aus_dem_plan_verschwindet_nimmt_seine_einstellung_mit(bild):
    hub, client, _a = bild
    setzen(client, {"m_pult": {"quelle": {"art": "aus"}}})
    plan = plan_mit_moebel()
    plan["floors"][0]["furniture"] = [m for m in plan["floors"][0]["furniture"] if m["id"] != "m_pult"]
    revision = hub.haus3d.stand_plan()["revision"]
    client.post("/api/haus3d/ruf", json={"msg": {"type": "neonplan3d/building/save", "building": plan,
                                                 "base_revision": revision}}, headers=auth())
    assert "m_pult" not in moebel_ids(lage(client))
    setzen(client, {"m_wand": {"quelle": {"art": "aus"}}})
    gespeichert = json.loads((hub.haus3d._ablage.folder / "bildschirme.json").read_text())
    assert "m_pult" not in gespeichert["bildschirme"]


def test_der_plan_selbst_traegt_nichts_von_der_einstellung_und_bleibt_unveraendert(bild):
    hub, client, _a = bild
    vorher = client.post("/api/haus3d/ruf", json={"msg": {"type": "neonplan3d/building/get"}}, headers=auth()).json()
    setzen(client, {"m_pult": {"quelle": {"art": "aus"}}})
    nachher = client.post("/api/haus3d/ruf", json={"msg": {"type": "neonplan3d/building/get"}}, headers=auth()).json()
    assert vorher == nachher


# ── Das Blatt ins Log ──────────────────────────────────────────────────


def test_ein_geoeffnetes_blatt_steht_einmal_im_log_ohne_namen_und_titel(bild, caplog):
    _hub, client, _a = bild
    with caplog.at_level(logging.INFO, logger="homepilot.api.routes.haus3d"):
        for _ in range(3):
            assert client.post("/api/haus3d/bildschirmblatt", json={"moebel": "m_wand"},
                               headers=auth(BEWOHNER)).status_code == 200
    zeilen = [r.getMessage() for r in caplog.records if "ereignis=bildschirm_blatt" in r.getMessage()]
    assert zeilen == ["haus3d ereignis=bildschirm_blatt wer=Livia"]


def test_ein_blatt_fuer_einen_bildschirm_den_das_konto_nicht_sieht_ist_eine_404_ohne_log(bild, caplog):
    _hub, client, _a = bild
    with caplog.at_level(logging.INFO, logger="homepilot.api.routes.haus3d"):
        antwort = client.post("/api/haus3d/bildschirmblatt", json={"moebel": "m_wand"}, headers=auth(KIND_ZIMMER))
    assert antwort.status_code == 404
    assert not [r for r in caplog.records if "bildschirm_blatt" in r.getMessage()]


@pytest.mark.parametrize("koerper", [{}, {"moebel": 3}, {"moebel": ""}, {"moebel": "x" * 100}, []])
def test_ein_blatt_ohne_brauchbare_kennung_ist_eine_422(bild, koerper):
    _hub, client, _a = bild
    assert client.post("/api/haus3d/bildschirmblatt", json=koerper, headers=auth()).status_code == 422


def test_das_blatt_verlangt_ein_bewohnerkonto(bild):
    _hub, client, _a = bild
    assert client.post("/api/haus3d/bildschirmblatt", json={"moebel": "m_wand"}).status_code == 401
    assert client.post("/api/haus3d/bildschirmblatt", json={"moebel": "m_wand"}, headers=auth(GAST)).status_code == 403
    assert client.post(f"/api/haus3d/bildschirmblatt?token={BESITZER}", json={"moebel": "m_wand"}).status_code == 401


def test_das_speichern_steht_im_log_ohne_titel_und_kameranamen(bild, caplog):
    _hub, client, _a = bild
    with caplog.at_level(logging.INFO):
        setzen(client, {"m_pult": {"quelle": {"art": "kamera", "id": EINGANG}}})
    zeilen = [r.getMessage() for r in caplog.records if "bildschirme_gesetzt" in r.getMessage()]
    assert zeilen and all(EINGANG not in z and "Eingang" not in z for z in zeilen)


# ── Nachbesserung (Punkt 787) ───────────────────────────────────────────


def test_ein_zwilling_den_das_konto_nicht_sieht_spendet_weder_app_noch_titel(bild):
    """Der Cast-Eintrag desselben Fernsehers steht oft in einem anderen Raum (oder gar keinem) und
    weiss, was läuft; das Android-TV-Gerät im Kinderzimmer sagt nur «an». Das Kind sieht den
    Cast-Eintrag im Wohnzimmer nicht: Hinge sein Titel doch an der Kachel, verriete die
    Zusammenlegung, was dort läuft. Der Test hängt an der Verdrahtung in der Route
    (``inhalt(geraet, sehen)``), nicht nur am reinen Modul."""
    hub, client, _a = bild
    # Das Gerät am Möbel weiss nichts mehr von App und Titel; der Cast-Zwilling im Wohnzimmer schon.
    client.portal.call(hub.registry.update_state, TV_KINDER, {"state": "on", "app": None, "track": None})
    client.portal.call(
        hub.registry.add,
        Entity(id="probecast.kinder", kind=EntityKind.MEDIA_PLAYER, name="Fernseher Kinder", integration="probecast",
               room="Wohnzimmer",
               state={"state": "playing", "has_screen": True, "app": "Netflix", "track": "GEHEIMTITEL"}, commands=[]),
    )
    besitzer = eintrag(lage(client, BESITZER), "m_brett")
    assert besitzer["app"] == "Netflix" and "GEHEIMTITEL" in besitzer["titel"], "ohne diese Zusage prüft der Test nichts"
    kind = lage(client, KIND_ZIMMER)
    assert "GEHEIMTITEL" not in json.dumps(kind) and "Netflix" not in json.dumps(kind)
    assert eintrag(kind, "m_brett")["app"] is None and eintrag(kind, "m_brett")["titel"] is None


def test_ein_blatt_bleibt_unter_512_bytes_und_die_einstellung_unter_20_kilobytes(bild):
    _hub, client, _a = bild
    gross_blatt = client.post("/api/haus3d/bildschirmblatt", json={"moebel": "m_wand", "x": "a" * 600}, headers=auth())
    assert gross_blatt.status_code == 413
    knapp_blatt = client.post("/api/haus3d/bildschirmblatt", json={"moebel": "m_wand", "x": "a" * 100}, headers=auth())
    assert knapp_blatt.status_code == 200
    gross = client.put("/api/haus3d/bildschirme", content=b"{" + b" " * (21 * 1024) + b"}", headers=auth())
    assert gross.status_code == 413
    knapp = client.put("/api/haus3d/bildschirme", content=b"{" + b" " * (19 * 1024) + b"}", headers=auth())
    assert knapp.status_code == 422, "unter der Grenze liest der Hub den Körper und lehnt nur den Inhalt ab"


def test_die_blattpause_gilt_je_konto_und_nicht_fuer_alle_zusammen(bild, caplog):
    """Zwei Menschen öffnen dasselbe Blatt kurz nacheinander: Beide stehen im Log. Mit einer
    Pause für alle zusammen schwiege das Log für den zweiten."""
    _hub, client, _a = bild
    with caplog.at_level(logging.INFO, logger="homepilot.api.routes.haus3d"):
        for token in (BEWOHNER, BESITZER, BEWOHNER, BESITZER):
            assert client.post("/api/haus3d/bildschirmblatt", json={"moebel": "m_wand"}, headers=auth(token)).status_code == 200
    zeilen = [r.getMessage() for r in caplog.records if "ereignis=bildschirm_blatt" in r.getMessage()]
    assert zeilen == ["haus3d ereignis=bildschirm_blatt wer=Livia", "haus3d ereignis=bildschirm_blatt wer=Stefan"]


def test_eine_kamera_die_es_nicht_gibt_ist_eine_422_und_wird_nicht_gespeichert(bild):
    _hub, client, _a = bild
    antwort = setzen(client, {"m_pult": {"quelle": {"art": "kamera", "id": "camera.nix"}}})
    assert antwort.status_code == 422 and "Kamera gibt es nicht" in antwort.json()["detail"]
    assert eintrag(lage(client), "m_pult")["quelle"] == {"art": "auto"}
    assert setzen(client, {"m_pult": {"quelle": {"art": "kamera", "id": EINGANG}}}).status_code == 200


def test_ein_fuehler_den_es_nicht_gibt_ist_eine_422_und_ein_gesehener_geht(bild):
    _hub, client, _a = bild
    regel = {"vergleich": "gleich", "wert": "on", "tafel": TAFEL}
    schlecht = setzen(client, {"m_pult": {"quelle": {"art": "fuehler"}, "regeln": [{**regel, "fuehler": "binary_sensor.nix"}]}})
    assert schlecht.status_code == 422 and "Fühler gibt es nicht" in schlecht.json()["detail"]
    gut = setzen(client, {"m_pult": {"quelle": {"art": "fuehler"}, "regeln": [{**regel, "fuehler": KONTAKT_HA}]}})
    assert gut.status_code == 200


@pytest.mark.parametrize("wert", ["nan", "inf", "1e999"])
def test_ueber_mit_nicht_endlicher_zahl_ist_eine_422_wie_auf_der_seite(bild, wert):
    _hub, client, _a = bild
    regel = {"fuehler": KONTAKT_HA, "vergleich": "ueber", "wert": wert, "tafel": TAFEL}
    antwort = setzen(client, {"m_pult": {"quelle": {"art": "fuehler"}, "regeln": [regel]}})
    assert antwort.status_code == 422 and "Zahl" in antwort.json()["detail"]


@pytest.mark.parametrize("schicht", [True, False])
def test_ein_einzelnes_surrogat_ist_eine_422_in_deutsch_und_nicht_pythons_meldung(bild, monkeypatch, schicht):
    """Zwei Linien: die Zwischenschicht vor allen Routen (``api/unschreibbar.py``, Satz «… lässt sich nicht
    speichern») und, wo sie zur Seite tritt (Körper über ``MAX_GEPRUEFT``), die Prüfung der Route selbst."""
    if not schicht:
        monkeypatch.setattr(unschreibbar, "MAX_GEPRUEFT", 1)
    _hub, client, _a = bild
    roh = json.dumps({"bildschirme": {"m_pult": {"quelle": {"art": "fuehler"}, "regeln": [
        {"fuehler": KONTAKT_HA, "vergleich": "gleich", "wert": "XX", "tafel": TAFEL}]}}}).replace("XX", "\\ud800")
    assert "\\ud800" in roh
    antwort = client.put("/api/haus3d/bildschirme", content=roh.encode(), headers={**auth(), "content-type": "application/json"})
    assert antwort.status_code == 422
    satz = antwort.json()["detail"]
    assert "codec" not in satz and ("nicht speichern" if schicht else "ungültiges Zeichen") in satz


@pytest.mark.parametrize(
    "koerper",
    [
        '{"\\ud800":1}',
        '{"bildschirme":{"m_pult":{"\\ud800":1}}}',
        '{"bildschirme":{"m_pult":{"quelle":{"art":"auto","\\ud800":1}}}}',
        '{"bildschirme":{"m_pult":{"regeln":[{"\\ud800":1}]}}}',
        '{"bildschirme":{"m_pult":{"regeln":[{"fuehler":"@FUEHLER@","wert":"on","tafel":{"farbe":"rot","text":"a","\\ud800":1}}]}}}',
    ],
    ids=["einstellung", "bildschirm", "quelle", "regel", "tafel"],
)
@pytest.mark.parametrize("schicht", [True, False])
def test_ein_surrogat_im_namen_eines_unbekannten_feldes_ist_eine_422_und_keine_500(bild, monkeypatch, koerper, schicht):
    """Zwei Linien (siehe oben): mit der Zwischenschicht vor den Routen, und ohne sie die der Route selbst."""
    if not schicht:
        monkeypatch.setattr(unschreibbar, "MAX_GEPRUEFT", 1)
    _hub, client, _a = bild
    koerper = koerper.replace("@FUEHLER@", KONTAKT_HA)  # ein Fühler, den es gibt: die Regel kommt bis zur Tafel
    antwort = client.put("/api/haus3d/bildschirme", content=koerper.encode(), headers={**auth(), "content-type": "application/json"})
    assert antwort.status_code == 422, antwort.text
    satz = antwort.json()["detail"]
    assert ("nicht speichern" if schicht else "unbekanntes Feld") in satz and "codec" not in satz


def test_ein_sehr_langer_feldname_steht_nicht_im_satz(bild):
    _hub, client, _a = bild
    antwort = setzen(client, {"m_pult": {"K" * 15000: 1}})
    assert antwort.status_code == 422 and len(antwort.json()["detail"]) < 100


def test_die_auswahl_kappt_bei_200_und_sagt_wie_viele_fehlen(bild):
    hub, client, _a = bild
    vorher = len(lage(client)["auswahl"]["fuehler"])
    for n in range(210):
        client.portal.call(
            hub.registry.add,
            Entity(id=f"probesensor.masse_{n:03d}", kind=EntityKind.SENSOR, name=f"Fühler {n}", integration="probesensor",
                   room="Wohnzimmer", state={"state": "20"}, commands=[]),
        )
    auswahl = lage(client)["auswahl"]
    assert len(auswahl["fuehler"]) == 200
    assert auswahl["ausgelassen"] == {"kameras": 0, "fuehler": vorher + 210 - 200}


def test_die_auswahl_kappt_auch_die_kameras_bei_200_und_sagt_wie_viele_fehlen(bild):
    """Bisher war nur die Fühler-Hälfte der Kappung gehalten: Ohne Kappung bekäme das Blatt jede Kamera
    des Hauses, ohne den Zähler sagte es nie, dass welche fehlen."""
    hub, client, _a = bild
    vorher = len(lage(client)["auswahl"]["kameras"])
    for n in range(250):
        client.portal.call(
            hub.registry.add,
            Entity(id=f"probecam.masse_{n:03d}", kind=EntityKind.CAMERA, name=f"Kamera {n}", integration="probecam",
                   room="Wohnzimmer", state={"state": "online", "motion": "off", "privacy": "off"}, commands=[]),
        )
    auswahl = lage(client)["auswahl"]
    assert len(auswahl["kameras"]) == 200
    assert auswahl["ausgelassen"]["kameras"] == vorher + 250 - 200
    # Die Kappung lässt die Fühler unberührt, und wer nicht einrichtet, bekommt gar keine Auswahl.
    assert auswahl["ausgelassen"]["fuehler"] == 0
    assert "auswahl" not in lage(client, KIND_ZIMMER)


def test_die_liste_kappt_bei_40_bildschirmen_und_sagt_wie_viele_fehlen(bild):
    hub, client, _a = bild
    plan = plan_mit_moebel()
    plan["floors"][0]["furniture"] += [
        {"id": f"p{n:02d}", "type": "desk", "x": 1.0, "z": 1.0, "rotation": 0, "w": 1.2, "d": 0.4, "h": 0.8} for n in range(45)
    ]
    revision = hub.haus3d.stand_plan()["revision"]
    antwort = client.post("/api/haus3d/ruf", json={"msg": {"type": "neonplan3d/building/save", "building": plan,
                                                           "base_revision": revision}}, headers=auth())
    assert antwort.json()["ok"], antwort.text
    voll = lage(client)
    assert len(voll["bildschirme"]) == 40 and voll["ausgelassen"] == 4 + 45 - 40
    assert lage(client, KIND_ZIMMER)["ausgelassen"] == 0
