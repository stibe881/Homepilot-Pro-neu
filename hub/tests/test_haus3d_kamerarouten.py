"""Der Kamerablick an der Tür des Hubs: wer was sieht, was ins Protokoll kommt (Punkt 786).

Jeder Test nennt den Fall, gegen den er steht. Die Kameras sind erfunden
(``probecam``), ihr Standbild kommt von einer Attrappe, die zählt, wie oft der
«Controller» gefragt wird. Die Pläne sind klein und erfunden.
"""

from __future__ import annotations

import asyncio
import io
import json
from datetime import UTC, datetime, timedelta

import pytest

from homepilot.core import haus3d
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
    ROOMS,
    auth,
    laufend,
    stand,
)

ANDERE = "t-geteilt"

#: Die Kameras: (Kennung im Hub, Name, Raum).
KAMERAS = (
    ("probecam.eingang", "Eingang", "Wohnzimmer"),
    ("probecam.kinder", "Kinderzimmer", "Kinderzimmer"),
    ("probecam.garten", "Garten", "Wohnzimmer"),
)
EINGANG = "camera.probecam_eingang"
KINDER = "camera.probecam_kinder"
GARTEN = "camera.probecam_garten"


def jpeg(breite: int = 1280, hoehe: int = 720) -> bytes:
    from PIL import Image

    aus = io.BytesIO()
    Image.new("RGB", (breite, hoehe), (40, 90, 150)).save(aus, "JPEG", quality=85)
    return aus.getvalue()


class Attrappe(Integration):
    name = "probecam"

    def __init__(self) -> None:  # noqa: D107 - keine Verbindung, nur ein Zähler
        self._tasks: list = []
        self._sessions: list = []
        self.rufe: dict[str, int] = {}
        self.fehler: Exception | None = None
        self.dauer = 0.0
        self.bild: bytes | None = jpeg()

    async def setup(self) -> None:  # pragma: no cover - nie aufgerufen
        return None

    async def snapshot(self, entity):  # type: ignore[override]
        self.rufe[entity.id] = self.rufe.get(entity.id, 0) + 1
        if self.dauer:
            await asyncio.sleep(self.dauer)
        if self.fehler is not None:
            raise self.fehler
        return self.bild


def vor(sekunden: float) -> str:
    return (datetime.now(UTC) - timedelta(seconds=sekunden)).isoformat()


def platz(entity_id: str, x: float, z: float, **mehr) -> dict:
    return {"id": "p" + entity_id[-4:], "entity_id": entity_id, "x": x, "z": z, "y": None, "rotation": 0, **mehr}


def plan_mit(*plaetze: dict, zweite: list[dict] | None = None) -> dict:
    etagen = [
        {
            "id": "eg",
            "name": "Erdgeschoss",
            "rooms": [{"id": "r0", "name": "Stube", "area_id": None, "points": [[0, 0], [6, 0], [6, 4], [0, 4]]}],
            "walls": [],
            "placements": list(plaetze),
            "furniture": [],
            "openings": [],
        }
    ]
    if zweite is not None:
        etagen.append(
            {"id": "og", "name": "Obergeschoss", "rooms": [], "walls": [], "placements": zweite,
             "furniture": [], "openings": []}
        )
    return {**leerer_plan(), "floors": etagen}


@pytest.fixture
def kameras(tmp_path):
    """Ein laufender Hub mit drei Kameras, einer Attrappe als Integration und einem Plan."""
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
                Entity(
                    id=hub_id,
                    kind=EntityKind.CAMERA,
                    name=name,
                    integration="probecam",
                    room=raum,
                    state={"state": "online", "motion": "off", "privacy": "off", "rtsp": "rtsp://u:geheim@10.0.0.9/x"},
                    commands=[],
                ),
            )
        plan = plan_mit(
            platz(EINGANG, 1.0, 1.0, rotation=0, fov=90, reach=4),
            platz(KINDER, 5.0, 1.0, rotation=0),
            platz(GARTEN, 3.0, 3.0, rotation=180),
            platz("light.demo_light_livingroom", 1.0, 2.5),
            platz("light.demo_light_bedroom", 5.0, 2.5),
        )
        antwort = client.post(
            "/api/haus3d/ruf",
            json={"msg": {"type": "neonplan3d/building/save", "building": plan, "base_revision": 0}},
            headers=auth(),
        )
        assert antwort.json()["ok"], antwort.text
        yield hub, client, attrappe


def get(client, pfad: str, token: str = BESITZER):
    return client.get(pfad, headers=auth(token))


def liste(client, token: str = BESITZER) -> dict:
    antwort = get(client, "/api/haus3d/kameras", token)
    assert antwort.status_code == 200, antwort.text
    return antwort.json()


def ids(antwort: dict) -> set[str]:
    return {k["id"] for k in antwort["kameras"]}


def setzen(hub, client, hub_id: str, **zustand) -> None:
    client.portal.call(hub.registry.update_state, hub_id, zustand)


# ── Wer welche Kameras sieht, und dass Stand und Kamerablick gleich sehen ─


@pytest.mark.parametrize(
    ("token", "erwartet"),
    [
        (BESITZER, {EINGANG, KINDER, GARTEN}),
        (BEWOHNER, {EINGANG, KINDER, GARTEN}),
        (KIND_ZIMMER, {KINDER}),
        (KIND, set()),  # Entscheid: ein Kind ohne Raumliste sieht keine Kamera
        (PROBE, {EINGANG, KINDER, GARTEN}),  # Marker und Zustand ja, Bild nein
        (ANDERE, {EINGANG, KINDER, GARTEN}),
    ],
)
def test_jedes_konto_sieht_genau_seine_kameras_und_der_stand_nennt_dieselben(kameras, token, erwartet):
    _hub, client, _a = kameras
    assert ids(liste(client, token)) == erwartet
    # Dieselbe Frage an den Stand: Was dort als Kamera steht, steht auch hier.
    # (Das Gerät, nicht die Spiegelung: ``states`` und ``entities`` gehen aus
    # derselben Liste hervor.)
    voll = stand(client, token)
    assert {k for k in voll["states"] if k.startswith("camera.")} == erwartet
    assert {k for k in voll["entities"] if k.startswith("camera.")} == erwartet


def test_ein_kind_ohne_raumliste_hat_keine_kamera_auch_nicht_in_der_spur_und_im_blickfeld(kameras):
    hub, client, _a = kameras
    setzen(hub, client, "probecam.eingang", motion="on", detected_person="on")
    antwort = liste(client, KIND)
    assert antwort["kameras"] == [] and antwort["spur"] == []
    assert "Eingang" not in json.dumps(antwort)


def test_ein_kind_mit_raumliste_sieht_nur_die_kameras_seiner_raeume_und_nennt_keine_fremden_namen(kameras):
    hub, client, _a = kameras
    setzen(hub, client, "probecam.eingang", motion="on", last_motion=vor(5))
    setzen(hub, client, "probecam.kinder", motion="on", last_motion=vor(10))
    antwort = liste(client, KIND_ZIMMER)
    assert ids(antwort) == {KINDER}
    # Die Spur kennt die Eingangskamera nicht, und im Blickfeld steht kein Name
    # eines Geräts aus einem anderen Raum.
    assert antwort["spur"] == []
    text = json.dumps(antwort, ensure_ascii=False)
    assert "Eingang" not in text and "livingroom" not in text.lower()


def test_im_blickfeld_stehen_nur_geraete_die_das_konto_sehen_darf(kameras):
    _hub, client, _a = kameras
    besitzer = {k["id"]: k for k in liste(client)["kameras"]}
    kind = {k["id"]: k for k in liste(client, KIND_ZIMMER)["kameras"]}
    wohnzimmer = set(besitzer[EINGANG]["im_blick"])
    assert wohnzimmer, "die Lampe im Wohnzimmer liegt im Fächer der Eingangskamera"
    kinderzimmer = set(besitzer[KINDER]["im_blick"])
    assert kinderzimmer, "die Lampe im Kinderzimmer liegt im Fächer der Kamera dort"
    # Das Kind sieht das Kinderzimmer, nicht das Wohnzimmer: Was dort liegt,
    # steht nicht in seiner Antwort, auch nicht als «ein Gerät».
    assert set(kind[KINDER]["im_blick"]) == kinderzimmer
    assert not wohnzimmer & kinderzimmer
    assert all(n not in json.dumps(kind, ensure_ascii=False) for n in wohnzimmer)


def test_eine_kamera_nach_dem_einzug_in_einen_anderen_raum_wechselt_fuer_das_kind_die_sicht(kameras):
    hub, client, _a = kameras
    client.portal.call(hub.registry.set_room, "probecam.eingang", "Kinderzimmer")
    assert ids(liste(client, KIND_ZIMMER)) == {KINDER, EINGANG}


def test_der_gast_bekommt_403_und_ohne_zugang_gibt_es_401(kameras):
    _hub, client, _a = kameras
    assert get(client, "/api/haus3d/kameras", GAST).status_code == 403
    assert get(client, f"/api/haus3d/kamerabild/{EINGANG}", GAST).status_code == 403
    assert client.get("/api/haus3d/kameras").status_code == 401
    assert client.get(f"/api/haus3d/kamerabild/{EINGANG}").status_code == 401


def test_mit_token_in_der_adresse_gibt_es_401_auch_neben_dem_richtigen_kopf(kameras):
    _hub, client, a = kameras
    for pfad in ("/api/haus3d/kameras", f"/api/haus3d/kamerabild/{EINGANG}"):
        assert client.get(f"{pfad}?token={BESITZER}").status_code == 401
        assert client.get(f"{pfad}?token={BESITZER}", headers=auth()).status_code == 401
    assert a.rufe == {}


# ── Die Antwort ─────────────────────────────────────────────────────────


def test_die_antwort_traegt_keine_adresse_keinen_zugang_und_nicht_die_kennung_des_hubs(kameras):
    _hub, client, _a = kameras
    text = json.dumps(liste(client), ensure_ascii=False)
    for verboten in ("rtsp", "geheim", "10.0.0.9", "probecam.eingang", "token", BESITZER):
        assert verboten not in text
    # Die HA-Form, die NeonPlan ohnehin bekommt, steht darin.
    assert EINGANG in text


def test_die_antwort_ist_nie_im_zwischenspeicher_und_nennt_revision_und_etagen(kameras):
    _hub, client, _a = kameras
    antwort = get(client, "/api/haus3d/kameras")
    assert antwort.headers["cache-control"] == "no-store"
    k = antwort.json()
    assert k["revision"] >= 1 and k["etagen"] == [{"id": "eg", "name": "Erdgeschoss"}]
    assert k["geteilt"] is False and k["bilder"] is True


def test_ein_geteiltes_wandtablet_meldet_geteilt_und_ein_normales_konto_nicht(kameras):
    _hub, client, _a = kameras
    assert liste(client, ANDERE)["geteilt"] is True
    assert liste(client, BEWOHNER)["geteilt"] is False


def test_jede_kamera_traegt_ort_faecher_und_hinweis_nur_wo_es_einen_gibt(kameras):
    hub, client, _a = kameras
    setzen(hub, client, "probecam.garten", privacy="on")
    k = {x["id"]: x for x in liste(client)["kameras"]}
    ort = k[EINGANG]["ort"]
    assert ort["etage"] == "eg" and ort["oeffnung"] == 90 and ort["reichweite"] == 4
    assert len(ort["fach"]) == 26 and "blick" not in ort
    assert k[EINGANG]["bild"] is True and k[EINGANG]["hinweis"] is None
    assert k[GARTEN]["bild"] is False and "Privatmodus" in k[GARTEN]["hinweis"]


def test_eine_kamera_die_nicht_im_plan_haengt_hat_keinen_ort_aber_steht_in_der_liste(kameras):
    hub, client, _a = kameras
    client.portal.call(
        hub.registry.add,
        Entity(id="probecam.neu", kind=EntityKind.CAMERA, name="Neu", integration="probecam",
               room="Wohnzimmer", state={"state": "online"}, commands=[]),
    )
    k = {x["id"]: x for x in liste(client)["kameras"]}
    assert k["camera.probecam_neu"]["ort"] is None


def test_die_spur_folgt_der_reihenfolge_der_meldungen_und_bricht_bei_einer_luecke(kameras):
    hub, client, _a = kameras
    setzen(hub, client, "probecam.eingang", last_person=vor(80), detected_person="off")
    setzen(hub, client, "probecam.garten", last_person=vor(30))
    schritte = liste(client)["spur"]
    assert [(s["von"], s["nach"]) for s in schritte] == [(EINGANG, GARTEN)]
    setzen(hub, client, "probecam.eingang", last_person=vor(290))
    assert liste(client)["spur"] == []


def test_ein_geaenderter_plan_aendert_die_faecher_sofort(kameras):
    hub, client, _a = kameras
    vorher = {k["id"]: k for k in liste(client)["kameras"]}[EINGANG]["ort"]["x"]
    neu = plan_mit(platz(EINGANG, 2.0, 1.0, rotation=0, fov=90, reach=4))
    rev = liste(client)["revision"]
    antwort = client.post(
        "/api/haus3d/ruf",
        json={"msg": {"type": "neonplan3d/building/save", "building": neu, "base_revision": rev}},
        headers=auth(),
    )
    assert antwort.json()["ok"], antwort.text
    k = liste(client)
    assert {x["id"]: x for x in k["kameras"]}[EINGANG]["ort"]["x"] == 2.0 != vorher
    assert k["revision"] == rev + 1


# ── Das Bild ────────────────────────────────────────────────────────────


def bild(client, kennung: str = EINGANG, token: str = BESITZER, breite: str | None = None):
    pfad = f"/api/haus3d/kamerabild/{kennung}" + (f"?breite={breite}" if breite is not None else "")
    return get(client, pfad, token)


def test_ein_bewohner_bekommt_das_standbild_verkleinert_und_nie_im_zwischenspeicher(kameras):
    from PIL import Image

    _hub, client, _a = kameras
    antwort = bild(client, token=BEWOHNER, breite="517")
    assert antwort.status_code == 200 and antwort.headers["content-type"] == "image/jpeg"
    assert antwort.headers["cache-control"] == "no-store"
    assert antwort.headers["x-content-type-options"] == "nosniff"
    assert Image.open(io.BytesIO(antwort.content)).size == (640, 360)


def test_ohne_breite_gilt_640_und_unsinn_wird_zu_640_nicht_zu_einem_fehler(kameras):
    from PIL import Image

    _hub, client, _a = kameras
    for breite in (None, "abc", "-3", "6e2", "99999999999", ""):
        antwort = bild(client, breite=breite)
        assert antwort.status_code == 200, breite
        assert Image.open(io.BytesIO(antwort.content)).width in (640, 1280), breite


def test_das_probierkonto_sieht_kein_kamerabild_403_mit_dem_satz_der_uebrigen_wege(kameras):
    _hub, client, a = kameras
    antwort = bild(client, token=PROBE)
    assert antwort.status_code == 403
    assert antwort.json()["detail"] == "Im Testmodus zeigt der Hub keine Kamerabilder."
    assert a.rufe == {}, "der Controller wird für das Probierkonto nie gefragt"


def test_das_probierkonto_sieht_auf_der_alten_route_ebenfalls_kein_bild_mit_demselben_satz(kameras):
    """Die alte Route antwortet wie für «gibt es nicht» (404), der Satz ist derselbe (Punkt 783)."""
    _hub, client, _a = kameras
    alt = get(client, "/api/entities/probecam.eingang/snapshot", PROBE)
    assert alt.status_code == 404
    assert alt.json()["detail"] == bild(client, token=PROBE).json()["detail"]


def test_unbekannt_und_nicht_freigegeben_sind_dieselbe_404_ohne_unterschied_im_text(kameras):
    _hub, client, a = kameras
    erfunden = bild(client, "camera.gibt_es_nicht")
    fremd = bild(client, EINGANG, KIND_ZIMMER)
    ohne_raumliste = bild(client, KINDER, KIND)
    kein_geraet = bild(client, "light.demo_light_livingroom")
    for antwort in (erfunden, fremd, ohne_raumliste, kein_geraet):
        assert antwort.status_code == 404
    assert erfunden.json() == fremd.json() == ohne_raumliste.json() == kein_geraet.json()
    assert a.rufe == {}


def test_das_probierkonto_erfaehrt_bei_unbekannt_404_und_nur_bei_bekannt_403(kameras):
    _hub, client, _a = kameras
    assert bild(client, "camera.gibt_es_nicht", PROBE).status_code == 404
    assert bild(client, EINGANG, PROBE).status_code == 403


def test_eine_kamera_im_privatmodus_oder_ohne_verbindung_gibt_409_und_fragt_den_controller_nicht(kameras):
    hub, client, a = kameras
    setzen(hub, client, "probecam.eingang", privacy="on")
    privat = bild(client)
    assert privat.status_code == 409 and "Privatmodus" in privat.json()["detail"]
    setzen(hub, client, "probecam.eingang", privacy="off", state="offline")
    offline = bild(client)
    assert offline.status_code == 409 and "meldet sich" in offline.json()["detail"]
    assert a.rufe == {}


def test_der_privatmodus_wirft_das_letzte_bild_der_kamera_aus_der_ablage(kameras):
    hub, client, a = kameras
    assert bild(client).status_code == 200
    setzen(hub, client, "probecam.eingang", privacy="on")
    assert bild(client).status_code == 409
    setzen(hub, client, "probecam.eingang", privacy="off")
    assert bild(client).status_code == 200
    assert a.rufe["probecam.eingang"] == 2, "nach dem Privatmodus wird neu geholt, nicht das alte Bild gezeigt"


def test_der_controller_wird_je_kamera_hoechstens_einmal_in_eineinhalb_sekunden_gefragt(kameras):
    _hub, client, a = kameras
    for _ in range(12):
        assert bild(client, token=BESITZER).status_code == 200
        assert bild(client, token=BEWOHNER, breite="320").status_code == 200
    assert a.rufe["probecam.eingang"] == 1


def test_ein_fehler_des_controllers_wird_eine_502_ohne_eine_zahl_aus_der_zutrittsgruppe(kameras):
    _hub, client, a = kameras
    a.fehler = OSError("controller weg: http://10.0.0.9/secret")
    antwort = bild(client)
    assert antwort.status_code == 502
    assert "10.0.0.9" not in antwort.text and "secret" not in antwort.text
    a.fehler = None
    assert bild(client).status_code == 200


def test_eine_kamera_ohne_bild_oder_mit_unsinn_als_bild_gibt_502(kameras):
    _hub, client, a = kameras
    a.bild = None
    assert bild(client).status_code == 502
    a.bild = b"<html>kein bild</html>"
    assert bild(client).status_code == 502


def test_der_pfad_nimmt_keine_kennung_mit_schraegstrichen_oder_punkten_zum_ordner_hin(kameras):
    _hub, client, _a = kameras
    for kennung in ("..%2F..%2Fetc%2Fpasswd", "%2e%2e", "camera.", "a" * 5000):
        assert get(client, f"/api/haus3d/kamerabild/{kennung}").status_code in (404, 405, 414)


# ── Zugriffsprotokoll ───────────────────────────────────────────────────


def protokoll(hub) -> list[dict]:
    return [r for r in hub.data.get("audit") if "Kamerabild" in str(r.get("command"))]


def zugriff(client, kameras_: list[str], wie: str = "blatt", token: str = BESITZER):
    return client.post("/api/haus3d/kamerazugriff", json={"kameras": kameras_, "wie": wie}, headers=auth(token))


def test_das_oeffnen_eines_blatts_steht_genau_einmal_im_protokoll_mit_wer_welche_kamera_und_wie(kameras):
    hub, client, _a = kameras
    antwort = zugriff(client, [EINGANG])
    assert antwort.status_code == 200 and antwort.json() == {"ok": True, "protokolliert": True}
    zeilen = protokoll(hub)
    assert len(zeilen) == 1
    assert zeilen[0]["user"] == "Stefan" and zeilen[0]["entity"] == "Eingang"
    assert zeilen[0]["entity_id"] == "probecam.eingang"
    assert zeilen[0]["command"] == "Kamerabild angesehen (3D-Haus, Blatt)"


def test_ein_bild_holen_schreibt_nichts_ins_protokoll_nur_das_oeffnen_tut_es(kameras):
    hub, client, _a = kameras
    for _ in range(10):
        bild(client)
    assert protokoll(hub) == []


def test_oeffnen_und_schliessen_im_dreissig_sekunden_takt_fuellt_das_protokoll_nicht(kameras):
    hub, client, _a = kameras
    for _ in range(25):
        zugriff(client, [EINGANG])
    assert len(protokoll(hub)) == 1
    assert zugriff(client, [EINGANG], "wand").json()["protokolliert"] is True
    assert zugriff(client, [GARTEN]).json()["protokolliert"] is True
    assert len(protokoll(hub)) == 3


def test_die_wand_mit_mehreren_kameras_schreibt_je_kamera_eine_zeile_und_doppelte_nur_einmal(kameras):
    hub, client, _a = kameras
    assert zugriff(client, [EINGANG, GARTEN, EINGANG], "wand").json()["protokolliert"] is True
    assert sorted(r["entity_id"] for r in protokoll(hub)) == ["probecam.eingang", "probecam.garten"]
    assert all(r["command"].endswith("Wand)") for r in protokoll(hub))


def test_eine_unbekannte_oder_fremde_kamera_in_der_liste_macht_alles_zu_einer_404_und_schreibt_nichts(kameras):
    hub, client, _a = kameras
    assert zugriff(client, [KINDER, "camera.erfunden"]).status_code == 404
    assert zugriff(client, [EINGANG], token=KIND_ZIMMER).status_code == 404
    assert zugriff(client, [EINGANG], token=KIND).status_code == 404
    assert protokoll(hub) == []


def test_das_probierkonto_hinterlaesst_keine_spur_im_protokoll(kameras):
    hub, client, _a = kameras
    antwort = zugriff(client, [EINGANG], token=PROBE)
    assert antwort.status_code == 200 and antwort.json() == {"ok": True, "protokolliert": False}
    assert protokoll(hub) == []


def test_der_gast_darf_nicht_ins_protokoll_schreiben(kameras):
    hub, client, _a = kameras
    assert zugriff(client, [EINGANG], token=GAST).status_code == 403
    assert protokoll(hub) == []


@pytest.mark.parametrize(
    "koerper",
    [
        b"", b"nein", b"[]", b"null", b"{}",
        json.dumps({"kameras": [], "wie": "blatt"}).encode(),
        json.dumps({"kameras": "camera.x", "wie": "blatt"}).encode(),
        json.dumps({"kameras": [1, 2], "wie": "blatt"}).encode(),
        json.dumps({"kameras": [EINGANG], "wie": "live"}).encode(),
        json.dumps({"kameras": [EINGANG]}).encode(),
        json.dumps({"kameras": [f"camera.k{i}" for i in range(25)], "wie": "wand"}).encode(),
    ],
)
def test_ein_koerper_der_nicht_passt_ist_eine_422_und_nie_eine_zutrittszahl(kameras, koerper):
    hub, client, _a = kameras
    antwort = client.post("/api/haus3d/kamerazugriff", content=koerper, headers={**auth(), "content-type": "application/json"})
    assert antwort.status_code == 422, (koerper, antwort.status_code)
    assert protokoll(hub) == []


def test_ein_zu_grosser_koerper_wird_abgelehnt_bevor_er_gelesen_wird(kameras):
    _hub, client, _a = kameras
    antwort = client.post("/api/haus3d/kamerazugriff", content=b"x" * 100_000, headers=auth())
    assert antwort.status_code == 413


def test_die_protokollzeile_traegt_kein_bild_und_keine_adresse(kameras):
    hub, client, _a = kameras
    zugriff(client, [EINGANG])
    text = json.dumps(protokoll(hub))
    for verboten in ("10.0.0.9", "rtsp", "geheim", "image", "base64", "jpeg"):
        assert verboten not in text.lower()


# ── Nichts davon ändert die Zusagen des Hauses ──────────────────────────


def test_kein_neuer_weg_fuehrt_zu_einem_befehl_das_cockpit_hat_keinen_schaltweg(kameras):
    hub, client, _a = kameras
    befehle = []
    echt = hub.integrations.dispatch_command

    async def spion(entity_id, command, data=None):
        befehle.append((entity_id, command))
        return await echt(entity_id, command, data)

    hub.integrations.dispatch_command = spion
    for pfad in ("/api/haus3d/kameras", f"/api/haus3d/kamerabild/{EINGANG}"):
        get(client, pfad)
    zugriff(client, [EINGANG])
    assert befehle == []


def test_die_kamera_bleibt_fuer_neonplan_ein_gerat_ohne_dienst_und_ohne_bild(kameras):
    _hub, client, _a = kameras
    s = stand(client)
    text = json.dumps(s)
    assert EINGANG in text
    assert "entity_picture" not in text and "access_token" not in text and "stream" not in text.lower().replace("streaming", "")
    assert haus3d.DIENSTE.get("camera") is None
