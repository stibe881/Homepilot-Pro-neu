"""Der Kamerablick im Hub: Übersetzung, Fächer, Spur, Rechte, Bildablage (Punkt 786).

Reine Funktionen aus ``core/haus3dkamera.py`` und die Ablage aus
``core/haus3dbild.py``. Die Routen mit allen Konten stehen in
``test_haus3d_kamerarouten.py``, die Seite in ``test_haus3d_kamera.py``.
Pläne sind erfunden und klein.
"""

from __future__ import annotations

import asyncio
import io
import math
from datetime import UTC, datetime, timedelta

import pytest

from homepilot.core import haus3dbild
from homepilot.core import haus3dkamera as K

JETZT = datetime(2026, 5, 1, 12, 0, 0, tzinfo=UTC)
JETZT_S = JETZT.timestamp()


def vor(sekunden: float) -> str:
    return (JETZT - timedelta(seconds=sekunden)).isoformat()


def kamera(**zustand) -> dict:
    return {
        "id": "probecam.cam_a",
        "name": "Eingang",
        "kind": "camera",
        "available": True,
        "state": {"state": "online", "motion": "off", "privacy": "off", **zustand},
    }


# ── Ansicht ─────────────────────────────────────────────────────────────


def test_eine_ruhige_kamera_hat_weder_bewegung_noch_erkennung_aber_ein_bild():
    a = K.ansicht(kamera(), "camera.probecam_cam_a", None, JETZT_S)
    assert a["lage"] == "online" and a["bild"] is True
    assert a["bewegung"] == {"aktiv": False, "vor_s": None}
    assert a["erkannt"] == [] and a["zuletzt_s"] is None


def test_eine_erkennung_gilt_hoechstens_fuenf_minuten_und_eine_laufende_immer():
    a = K.ansicht(
        kamera(last_person=vor(299), last_vehicle=vor(301), detected_animal="on", last_animal=vor(900)),
        "camera.x",
        None,
        JETZT_S,
    )
    arten = {e["art"]: e for e in a["erkannt"]}
    assert set(arten) == {"person", "animal"}
    assert arten["person"]["aktiv"] is False and arten["person"]["vor_s"] == 299
    assert arten["animal"]["aktiv"] is True


def test_eine_laufende_erkennung_ohne_zeitpunkt_ist_jetzt_und_nicht_unbekannt():
    a = K.ansicht(kamera(detected_person="on"), "camera.x", None, JETZT_S)
    assert a["erkannt"] == [{"art": "person", "aktiv": True, "vor_s": 0}]
    assert a["zuletzt_s"] == 0


def test_eine_laufende_bewegung_ohne_zeitpunkt_zaehlt_als_jetzt():
    a = K.ansicht(kamera(motion="on"), "camera.x", None, JETZT_S)
    assert a["bewegung"] == {"aktiv": True, "vor_s": 0}


def test_eine_kamera_die_sich_nicht_meldet_hat_keine_laufende_bewegung_und_kein_bild():
    a = K.ansicht({**kamera(motion="on", detected_person="on"), "available": False}, "camera.x", None, JETZT_S)
    assert a["lage"] == "offline" and a["bild"] is False
    assert a["bewegung"]["aktiv"] is False and a["erkannt"] == []


def test_eine_kamera_im_privatmodus_hat_kein_bild_aber_bleibt_sichtbar():
    a = K.ansicht(kamera(privacy="on"), "camera.x", None, JETZT_S)
    assert a["lage"] == "privat" and a["bild"] is False


def test_ein_unlesbarer_zeitpunkt_wird_zu_keinem_alter_und_wirft_nicht():
    a = K.ansicht(kamera(last_motion="gestern", last_person=12345), "camera.x", None, JETZT_S)
    assert a["bewegung"]["vor_s"] is None and a["erkannt"] == []


def test_ein_zeitpunkt_in_der_zukunft_ist_alter_null():
    a = K.ansicht(kamera(last_person=vor(-40)), "camera.x", None, JETZT_S)
    assert a["erkannt"][0]["vor_s"] == 0


def test_die_ansicht_traegt_keine_adresse_keinen_zugang_und_nicht_die_kennung_des_hubs():
    roh = kamera(rtsp="rtsp://nutzer:geheim@10.0.0.5/s", token="abc", host="10.0.0.5", last_person=vor(5))
    roh["id"] = "probecam.cam_a"
    text = repr(K.ansicht(roh, "camera.probecam_cam_a", "wohnzimmer", JETZT_S))
    for verboten in ("rtsp", "geheim", "10.0.0.5", "token", "abc"):
        assert verboten not in text
    assert "probecam.cam_a" not in text.replace("camera.probecam_cam_a", "")


# ── Wer darf Kameras sehen und Bilder ───────────────────────────────────


@pytest.mark.parametrize(
    ("role", "rooms", "einfach", "erwartet"),
    [
        ("besitzer", [], [], True),
        ("bewohner", [], [], True),
        ("kind", ["Flur"], [], True),
        ("kind", [], ["Flur"], True),  # Rückgriff der Kinder-Rolle (kid_rooms)
        ("kind", [], [], False),  # Entscheid: ohne Raumliste keine Kamera
        ("gast", [], [], False),
    ],
)
def test_kameras_sieht_nur_wer_nicht_gast_und_nicht_kind_ohne_raumliste(role, rooms, einfach, erwartet):
    assert K.kameras_sichtbar_fuer(role, rooms, einfach) is erwartet


def test_ein_kind_ohne_raumliste_bekommt_aus_der_geraeteliste_alle_kameras_gestrichen_und_sonst_nichts():
    liste = [{"id": "a", "kind": "camera"}, {"id": "b", "kind": "light"}]
    assert K.ohne_gesperrte_kameras(liste, "kind", [], []) == [{"id": "b", "kind": "light"}]
    assert K.ohne_gesperrte_kameras(liste, "kind", ["Flur"], []) == liste
    assert K.ohne_gesperrte_kameras(liste, "besitzer", [], []) == liste


@pytest.mark.parametrize(
    ("kw", "erwartet"),
    [
        ({"gast": True, "probekonto": False, "sichtbar": True, "lage": "online"}, (False, "gast")),
        ({"gast": False, "probekonto": False, "sichtbar": False, "lage": "online"}, (False, "nicht_freigegeben")),
        ({"gast": False, "probekonto": True, "sichtbar": True, "lage": "online"}, (False, "probekonto")),
        ({"gast": False, "probekonto": False, "sichtbar": True, "lage": "offline"}, (False, "offline")),
        ({"gast": False, "probekonto": False, "sichtbar": True, "lage": "privat"}, (False, "privat")),
        ({"gast": False, "probekonto": False, "sichtbar": True, "lage": "online"}, (True, "")),
    ],
)
def test_die_bildpruefung_hat_je_grund_eine_antwort(kw, erwartet):
    assert K.bild_erlaubt(**kw) == erwartet


def test_wer_die_kamera_nicht_sehen_darf_erfaehrt_nichts_ueber_ihren_zustand():
    """Die Reihenfolge ist die Zusage: nicht freigegeben vor Probekonto vor Zustand."""
    assert K.bild_erlaubt(gast=False, probekonto=True, sichtbar=False, lage="privat")[1] == "nicht_freigegeben"
    assert K.bild_erlaubt(gast=False, probekonto=True, sichtbar=True, lage="privat")[1] == "probekonto"
    # Und ebenso bei «offline»: Stünde der Zustand der Kamera vor dem Probierkonto, erführe es
    # an der Absage, dass sie nicht erreichbar ist (und, gleich daneben, ob sie im Privatmodus ist).
    assert K.bild_erlaubt(gast=False, probekonto=True, sichtbar=True, lage="offline") == (False, "probekonto")
    assert K.bild_erlaubt(gast=False, probekonto=True, sichtbar=True, lage="online") == (False, "probekonto")


def test_das_probierkonto_erfaehrt_nie_ob_die_kamera_im_privatmodus_ist():
    assert K.hinweis_zum_bild("privat", True) == K.hinweis_zum_bild("online", True) == K.SATZ_TESTMODUS
    assert K.hinweis_zum_bild("privat", False) == K.SATZ_PRIVAT
    assert K.hinweis_zum_bild("offline", False) == K.SATZ_OFFLINE
    assert K.hinweis_zum_bild("online", False) is None


# ── Spur ────────────────────────────────────────────────────────────────


def ansichten(*alter: float | None) -> list[dict]:
    return [{"id": f"camera.k{i}", "zuletzt_s": a} for i, a in enumerate(alter)]


ORTE = {f"camera.k{i}": "f_eg" for i in range(6)}


def test_die_spur_geht_von_der_aeltesten_zur_juengsten_meldung():
    s = K.spur(ansichten(10, 70, 40), ORTE)
    assert [(x["von"], x["nach"]) for x in s] == [("camera.k1", "camera.k2"), ("camera.k2", "camera.k0")]
    assert s[0]["pause_s"] == 30 and s[1]["alter_s"] == 10


def test_die_spur_bricht_bei_einer_luecke_ueber_zwei_minuten():
    s = K.spur(ansichten(10, 200, 250), ORTE)
    assert [(x["von"], x["nach"]) for x in s] == [("camera.k2", "camera.k1")]


def test_eine_lücke_von_genau_hundertzwanzig_sekunden_gehoert_noch_dazu():
    s = K.spur(ansichten(10, 130), ORTE)
    assert len(s) == 1 and s[0]["pause_s"] == 120


def test_eine_einzelne_meldung_ist_keine_spur():
    assert K.spur(ansichten(10), ORTE) == []
    assert K.spur(ansichten(None, None), ORTE) == []


def test_eine_kamera_ohne_ort_im_plan_oder_mit_alter_meldung_fehlt_in_der_spur():
    assert K.spur(ansichten(10, 20, 400), {"camera.k0": "f", "camera.k1": "f"}) != []
    assert K.spur(ansichten(10, 20), {"camera.k0": "f"}) == []
    assert K.spur(ansichten(10, 301), ORTE) == []


def test_ein_etagenwechsel_in_der_spur_ist_gekennzeichnet():
    s = K.spur(ansichten(10, 40), {"camera.k0": "f_og", "camera.k1": "f_eg"})
    assert s[0]["etagenwechsel"] is True


# ── Sichtfeld ───────────────────────────────────────────────────────────


RAUM = [(0.0, 0.0, 6.0, 0.0), (6.0, 0.0, 6.0, 4.0), (6.0, 4.0, 0.0, 4.0), (0.0, 4.0, 0.0, 0.0)]


def test_null_grad_zeigt_nach_plus_z_und_neunzig_grad_nach_minus_x():
    """Richtungsregel von NeonPlan (am laufenden Bild nachgemessen): dx = -sin(r), dz = cos(r)."""
    nach_z = K.sichtfeld(3, 1, 0, 10, 2, [])
    assert nach_z[0] == (3, 1) and all(abs(x - 3) < 0.4 and z > 2.9 for x, z in nach_z[1:])
    nach_x = K.sichtfeld(3, 1, 90, 10, 2, [])
    assert all(x < 1.1 and abs(z - 1) < 0.4 for x, z in nach_x[1:])


def test_der_faecher_endet_an_der_wand_und_nicht_dahinter():
    f = K.sichtfeld(3, 1, 0, 90, 10, RAUM)
    assert max(z for _x, z in f) <= 4.0 + 1e-6
    assert min(z for _x, z in f) >= 0.0


def test_eine_kamera_in_der_ecke_sieht_in_den_raum_und_nicht_durch_die_eigene_wand():
    f = K.sichtfeld(0.0, 0.0, 315, 90, 4.5, RAUM)
    assert len(f) == 26
    assert all(x >= -1e-6 and z >= -1e-6 for x, z in f)


def test_ein_rundumfaecher_hat_keinen_mittelpunkt_und_schliesst_nicht_doppelt():
    ring = K.sichtfeld(3, 2, 0, 360, 1.0, [])
    assert (3, 2) not in ring
    assert len(ring) == K.STRAHLEN_RUNDUM
    assert len(set(ring)) == len(ring)
    assert all(abs(math.hypot(x - 3, z - 2) - 1.0) < 0.01 for x, z in ring)


def test_ein_faecher_mit_waenden_aus_dem_plan_wird_an_freien_waenden_gekappt():
    etage = {
        "rooms": [{"points": [[0, 0], [6, 0], [6, 4], [0, 4]]}],
        "walls": [{"a": [3, 0], "b": [3, 2.2]}],
    }
    waende = K.waende_der_etage(etage)
    assert len(waende) == 5
    f = K.sichtfeld(1.0, 1.0, 270, 40, 4.5, waende)
    assert max(x for x, _z in f) < 3.01


def test_kaputte_waende_im_plan_werden_uebersprungen_und_werfen_nicht():
    etage = {
        "rooms": [{"points": [[0, 0], ["x", 0], [6, 4]]}, "kein raum", {"points": "nein"}, {"points": [[1, 1]]}],
        "walls": [{"a": [1, 1], "b": None}, {"a": [float("nan"), 0], "b": [1, 1]}, "wand", {"a": [0, 0], "b": [2, 0]}],
    }
    waende = K.waende_der_etage(etage)
    assert (0.0, 0.0, 2.0, 0.0) in waende
    assert all(all(math.isfinite(v) for v in w) for w in waende)


def test_im_feld_sagt_ob_ein_punkt_im_faecher_liegt():
    f = K.sichtfeld(3, 1, 0, 90, 4, [])
    assert K.im_feld(f, (3, 3)) is True
    assert K.im_feld(f, (3, -1)) is False
    assert K.im_feld(f, (8, 3)) is False
    assert K.im_feld([], (0, 0)) is False and K.im_feld([(0, 0), (1, 1)], (0, 0)) is False


# ── Plan ────────────────────────────────────────────────────────────────


def plan(*plaetze, etage="f_eg", hoehe=2.5, waende=None) -> dict:
    return {
        "floors": [
            {
                "id": etage,
                "name": "Erdgeschoss",
                "height": hoehe,
                "rooms": [{"points": [[0, 0], [6, 0], [6, 4], [0, 4]]}],
                "walls": waende or [],
                "placements": list(plaetze),
            }
        ]
    }


def platz(entity_id, x, z, **mehr) -> dict:
    return {"id": "p", "entity_id": entity_id, "x": x, "z": z, "y": None, "rotation": 0, **mehr}


def test_ein_platz_ohne_angaben_bekommt_die_werte_von_neonplan_neunzig_grad_viereinhalb_meter():
    p = K.kameraplaetze(plan(platz("camera.a", 3, 1)))["camera.a"]
    assert (p["oeffnung"], p["reichweite"], p["decke"]) == (90, 4.5, False)
    assert p["y"] == K.HOEHE_WAND


def test_eine_deckenkamera_sieht_rundum_und_nur_drei_meter_und_haengt_unter_der_decke():
    p = K.kameraplaetze(plan(platz("camera.a", 3, 2, mount="ceiling"), hoehe=2.6))["camera.a"]
    assert (p["oeffnung"], p["reichweite"], p["decke"]) == (360, 3, True)
    assert p["y"] == pytest.approx(2.45)


def test_die_angaben_des_plans_gelten_vor_den_vorgaben_und_zahlen_werden_begrenzt():
    p = K.kameraplaetze(plan(platz("camera.a", 3, 1, fov=70, reach=6)))["camera.a"]
    assert (p["oeffnung"], p["reichweite"]) == (70, 6)
    absurd = K.kameraplaetze(plan(platz("camera.a", 3, 1, fov=9999, reach=4000)))["camera.a"]
    assert (absurd["oeffnung"], absurd["reichweite"]) == (360, K.MAX_REICHWEITE)
    schief = K.kameraplaetze(plan(platz("camera.a", 3, 1, fov=float("nan"), reach="weit", rotation=True)))["camera.a"]
    assert (schief["oeffnung"], schief["reichweite"], schief["richtung"]) == (90, 4.5, 0)


def test_nur_kameras_mit_zahlen_im_plan_haben_einen_platz():
    p = K.kameraplaetze(plan(platz("camera.a", "x", 1), platz("light.l", 1, 1), platz("camera.b", 1, None)))
    assert p == {}


def test_haengt_eine_kamera_zweimal_im_plan_gilt_die_erste():
    p = K.kameraplaetze(plan(platz("camera.a", 1, 1), platz("camera.a", 5, 3)))
    assert p["camera.a"]["x"] == 1


def test_der_platz_hat_nur_zahlen_und_namen_der_etage_nichts_aus_dem_hub():
    p = K.kameraplaetze(plan(platz("camera.a", 3, 1)))["camera.a"]
    assert set(p) == {
        "etage", "etage_name", "x", "y", "z", "richtung", "oeffnung", "reichweite", "decke", "fach",
    }


def test_geraeteplaetze_nennen_alles_ausser_kameras_mit_zahlen():
    g = K.geraeteplaetze(plan(platz("camera.a", 3, 1), platz("light.l", 1, 1), platz("light.k", None, 1)))
    assert g == [("f_eg", "light.l", 1.0, 1.0)]


def test_im_blickfeld_steht_nur_was_im_faecher_liegt_und_was_die_person_sehen_darf():
    b = plan(platz("camera.a", 3, 1), platz("light.nah", 3, 2.5), platz("light.fern", 3, 3.9),
             platz("light.hinten", 3, 0.4), platz("light.geheim", 3, 2))
    p = K.kameraplaetze(b)["camera.a"]
    ids = K.blick_kennungen(p["etage"], p["fach"], K.geraeteplaetze(b))
    assert set(ids) == {"light.nah", "light.fern", "light.geheim"}
    namen = {"light.nah": "Lampe nah", "light.fern": "Lampe fern", "light.hinten": "Hinten"}
    assert K.im_blick(ids, namen) == ["Lampe nah", "Lampe fern"]
    assert "geheim" not in repr(K.im_blick(ids, namen)).lower()


def test_im_blickfeld_nennt_nie_mehr_als_zwoelf_namen():
    ids = [f"light.l{i}" for i in range(40)]
    assert len(K.im_blick(ids, {i: i for i in ids})) == K.MAX_IM_BLICK


def test_ein_gerat_auf_einer_anderen_etage_steht_nicht_im_blickfeld():
    b = plan(platz("camera.a", 3, 1))
    b["floors"].append({"id": "f_og", "rooms": [], "walls": [], "placements": [platz("light.oben", 3, 2.5)]})
    p = K.kameraplaetze(b)["camera.a"]
    assert K.blick_kennungen(p["etage"], p["fach"], K.geraeteplaetze(b)) == []


# ── Zugriffsprotokoll ───────────────────────────────────────────────────


def test_der_protokolltext_nennt_blatt_oder_wand_und_kennt_sonst_nichts():
    assert K.zugriffstext("blatt") == "Kamerabild angesehen (3D-Haus, Blatt)"
    assert K.zugriffstext("wand") == "Kamerabild angesehen (3D-Haus, Wand)"
    assert K.zugriffstext("live") is None and K.zugriffstext("") is None


def test_dieselbe_person_und_kamera_stehen_nur_alle_dreissig_sekunden_im_protokoll():
    p = K.Protokollpause()
    assert p.faellig("A", "camera.x", "blatt", 100.0) is True
    assert p.faellig("A", "camera.x", "blatt", 129.9) is False
    assert p.faellig("A", "camera.x", "wand", 110.0) is True  # andere Art
    assert p.faellig("B", "camera.x", "blatt", 110.0) is True  # andere Person
    assert p.faellig("A", "camera.y", "blatt", 110.0) is True  # andere Kamera
    assert p.faellig("A", "camera.x", "blatt", 130.0) is True


def test_die_protokollpause_vergisst_abgelaufene_eintraege_und_waechst_nicht():
    p = K.Protokollpause()
    for i in range(500):
        p.faellig("A", f"camera.k{i}", "blatt", float(i))
    p.faellig("A", "camera.neu", "blatt", 10_000.0)
    assert p.umfang() == 1


def test_ein_ausgeliefertes_bild_ohne_meldung_der_seite_kommt_einmal_je_zusehen_ins_protokoll():
    """Das Protokoll hängt nicht allein an der Meldung der Seite: Wer das Bild mit dem Token von
    Hand holt, steht trotzdem darin - aber nicht bei jedem Bild, sonst füllte eine Wand mit
    sechzehn Kameras die tausend Zeilen in einer halben Stunde."""
    p = K.Protokollpause()
    assert p.bild_ausgeliefert("A", "camera.x", 100.0) is True
    for t in range(101, 160):  # alle Sekunde ein Bild: dasselbe Zusehen
        assert p.bild_ausgeliefert("A", "camera.x", float(t)) is False
    assert p.bild_ausgeliefert("A", "camera.x", 160.0) is False  # die Lücke zählt ab dem letzten Bild
    # Erst wenn lange kein Bild ging, ist es ein neuer Aufruf - und die Pause der alten Zeile ist vorbei.
    assert p.bild_ausgeliefert("A", "camera.x", 160.0 + K.BILD_LUECKE_S) is True
    assert p.bild_ausgeliefert("B", "camera.x", 160.0) is True  # andere Person
    assert p.bild_ausgeliefert("A", "camera.y", 160.0) is True  # andere Kamera


def test_hat_die_seite_das_oeffnen_gemeldet_schreibt_das_bild_keine_zweite_zeile_und_umgekehrt():
    """Beide Wege laufen durch dieselbe Klasse: Eine Person und Kamera stehen je Pause einmal darin."""
    p = K.Protokollpause()
    assert p.faellig("A", "camera.x", "wand", 100.0) is True
    assert p.bild_ausgeliefert("A", "camera.x", 100.5) is False  # die Meldung der Seite kam zuerst
    p = K.Protokollpause()
    assert p.bild_ausgeliefert("A", "camera.x", 100.0) is True
    assert p.faellig("A", "camera.x", "wand", 100.5) is False  # das Bild kam zuerst: die Meldung doppelt nichts
    assert p.faellig("A", "camera.x", "blatt", 101.0) is False
    assert p.faellig("A", "camera.y", "wand", 101.0) is True  # eine andere Kamera schon


def test_ein_konto_bringt_je_stunde_nur_begrenzt_viele_zeilen_ins_protokoll():
    """Die Pause hält nur enge Schleifen auf. Wer alle 31 Sekunden die Wand mit sechzehn Kameras
    öffnet, ersetzte sonst in einer Stunde den ganzen Puffer samt dem, was andere darin hinterliessen."""
    p = K.Protokollpause(pause_s=30.0, je_stunde=10)
    geschrieben = 0
    for runde in range(5):
        for kamera in range(4):
            if p.faellig("A", f"camera.k{kamera}", "wand", runde * 31.0):
                geschrieben += 1
    assert geschrieben == 10
    assert p.faellig("B", "camera.k0", "wand", 200.0) is True, "die Grenze gilt je Konto"
    # Nach einer Stunde ist wieder Platz.
    assert p.faellig("A", "camera.k0", "wand", 5 * 31.0 + 3600.0) is True
    # Auch der Weg über das Bild zählt.
    q = K.Protokollpause(je_stunde=2)
    assert [q.bild_ausgeliefert("A", f"camera.k{i}", 10.0) for i in range(4)] == [True, True, False, False]


def test_das_budget_meldet_sich_einmal_je_stunde_und_nur_wenn_wirklich_etwas_abgewiesen_wurde():
    p = K.Protokollpause(je_stunde=2)
    assert p.budget_hinweis("A", 0.0) is False, "noch nichts abgewiesen"
    assert p.faellig("A", "camera.k0", "wand", 1.0) and p.faellig("A", "camera.k1", "wand", 2.0)
    assert p.budget_hinweis("A", 3.0) is False, "das Budget ist voll, aber es wurde noch nichts abgewiesen"
    assert p.faellig("A", "camera.k2", "wand", 4.0) is False
    assert p.budget_hinweis("A", 5.0) is True
    assert p.budget_hinweis("A", 6.0) is False, "ein Hinweis genügt"
    assert p.faellig("A", "camera.k3", "wand", 7.0) is False
    assert p.budget_hinweis("A", 8.0) is False, "auch eine zweite Abweisung binnen der Stunde schweigt"
    assert p.budget_hinweis("B", 8.0) is False, "ein anderes Konto hat nichts verbraucht"
    # Nach einer Stunde darf es wieder sprechen - sobald wieder etwas abgewiesen wird.
    spaet = 5.0 + 3600.0
    assert p.faellig("A", "camera.k0", "wand", spaet) and p.faellig("A", "camera.k1", "wand", spaet + 1)
    assert p.faellig("A", "camera.k2", "wand", spaet + 2) is False
    assert p.budget_hinweis("A", spaet + 3) is True


def test_die_seite_kann_kein_bild_melden_das_schreibt_nur_der_hub():
    assert K.zugriffstext("bild") is None
    assert K.BILD_TEXT == "Kamerabild angesehen (3D-Haus)"


# ── Bildablage ──────────────────────────────────────────────────────────


def jpeg(breite: int = 1920, hoehe: int = 1080) -> bytes:
    from PIL import Image

    aus = io.BytesIO()
    Image.new("RGB", (breite, hoehe), (30, 70, 130)).save(aus, "JPEG", quality=85)
    return aus.getvalue()


@pytest.mark.parametrize(
    ("gewuenscht", "erwartet"),
    [
        (None, 640), (0, 640), (-5, 640), (1, 320), (320, 320), (321, 640), (517, 640),
        (640, 640), (641, 960), (960, 960), (1000, 1280), (1280, 1280), (99999, 1280),
    ],
)
def test_die_breite_rastet_auf_feste_stufen(gewuenscht, erwartet):
    assert haus3dbild.stufe(gewuenscht) == erwartet


@pytest.mark.parametrize(
    ("roh", "erwartet"),
    [("640", 640), (None, None), ("", None), ("6e2", None), (" 640", None), ("-5", None),
     ("640.5", None), ("٣٢٠", None), ("123456", None), ("0", 0)],
)
def test_die_breite_aus_der_adresse_gilt_nur_als_ziffern(roh, erwartet):
    assert haus3dbild.breite_lesen(roh) == erwartet


def test_nur_jpeg_und_png_sind_ein_standbild():
    assert haus3dbild.medientyp(b"\xff\xd8\xff\xe0abc") == "image/jpeg"
    assert haus3dbild.medientyp(b"\x89PNG\r\n\x1a\nabc") == "image/png"
    assert haus3dbild.medientyp(b"<html>") is None and haus3dbild.medientyp(b"") is None


class Uhr:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


def lauf(coro):
    return asyncio.run(coro)


class Zaehler:
    def __init__(self, daten: bytes | None, dauer: float = 0.0, fehler: Exception | None = None) -> None:
        self.daten, self.dauer, self.fehler, self.n = daten, dauer, fehler, 0

    async def __call__(self) -> bytes | None:
        self.n += 1
        if self.dauer:
            await asyncio.sleep(self.dauer)
        if self.fehler is not None:
            raise self.fehler
        return self.daten


def test_zwanzig_gleichzeitige_betrachter_loesen_einen_abruf_am_controller_aus():
    async def probe():
        ablage = haus3dbild.Bildablage()
        abruf = Zaehler(jpeg(), dauer=0.05)
        antworten = await asyncio.gather(*(ablage.holen("probecam.a", abruf) for _ in range(20)))
        return abruf.n, antworten

    n, antworten = lauf(probe())
    assert n == 1 and all(a is not None and a.daten == antworten[0].daten for a in antworten)


def test_ein_bild_juenger_als_eineinhalb_sekunden_wird_nicht_neu_geholt_und_danach_schon():
    async def probe():
        uhr = Uhr()
        ablage = haus3dbild.Bildablage(uhr=uhr)
        abruf = Zaehler(jpeg())
        await ablage.holen("k", abruf)
        uhr.t += 1.49
        await ablage.holen("k", abruf)
        davor = abruf.n
        uhr.t += 0.02
        await ablage.holen("k", abruf)
        return davor, abruf.n

    assert lauf(probe()) == (1, 2)


def test_ein_fehler_kommt_bei_allen_wartenden_an_und_wird_nicht_aufgehoben():
    async def probe():
        ablage = haus3dbild.Bildablage()
        kaputt = Zaehler(None, dauer=0.02, fehler=OSError("controller weg"))
        ergebnisse = await asyncio.gather(
            *(ablage.holen("k", kaputt) for _ in range(5)), return_exceptions=True
        )
        gut = Zaehler(jpeg())
        spaeter = await ablage.holen("k", gut)
        return kaputt.n, ergebnisse, spaeter, gut.n

    n, ergebnisse, spaeter, gut_n = lauf(probe())
    assert n == 1 and all(isinstance(e, OSError) for e in ergebnisse)
    assert spaeter is not None and gut_n == 1


def test_wenn_der_erste_betrachter_abbricht_bekommen_die_anderen_ihr_bild_trotzdem():
    async def probe():
        ablage = haus3dbild.Bildablage()
        abruf = Zaehler(jpeg(), dauer=0.05)
        erster = asyncio.ensure_future(ablage.holen("k", abruf))
        await asyncio.sleep(0.01)
        zweiter = asyncio.ensure_future(ablage.holen("k", abruf))
        await asyncio.sleep(0.01)
        erster.cancel()
        return abruf.n, await zweiter

    n, zweiter = lauf(probe())
    assert n == 1 and zweiter is not None


@pytest.mark.parametrize("daten", [None, b"", b"<html>nein</html>", b"\xff\xd8\xff" + b"0" * (haus3dbild.MAX_ROH_BYTES + 1)])
def test_was_kein_standbild_oder_viel_zu_gross_ist_wird_nicht_aufgehoben(daten):
    async def probe():
        ablage = haus3dbild.Bildablage()
        ergebnis = await ablage.holen("k", Zaehler(daten))
        return ergebnis, ablage.umfang()

    assert lauf(probe()) == (None, {"roh": 0, "klein": 0})


def test_ein_grosses_bild_wird_auf_die_stufe_verkleinert_und_ein_kleines_nie_vergroessert():
    from PIL import Image

    async def probe():
        ablage = haus3dbild.Bildablage()
        roh = await ablage.holen("k", Zaehler(jpeg(1920, 1080)))
        klein, typ = await ablage.klein("k", 517, roh)
        winzig = await ablage.holen("w", Zaehler(jpeg(200, 100)))
        original, _ = await ablage.klein("w", 1280, winzig)
        return klein, typ, original, winzig.daten

    klein, typ, original, winzig = lauf(probe())
    assert typ == "image/jpeg"
    assert Image.open(io.BytesIO(klein)).size == (640, 360)
    assert original == winzig


def test_dieselbe_stufe_wird_aus_demselben_rohbild_nur_einmal_gerechnet(monkeypatch):
    aufrufe = []
    echt = haus3dbild._verkleinert

    def zaehlend(roh, breite):
        aufrufe.append(breite)
        return echt(roh, breite)

    monkeypatch.setattr(haus3dbild, "_verkleinert", zaehlend)

    async def probe():
        ablage = haus3dbild.Bildablage()
        roh = await ablage.holen("k", Zaehler(jpeg()))
        await asyncio.gather(*(ablage.klein("k", 640, roh) for _ in range(10)))
        await ablage.klein("k", 600, roh)
        await ablage.klein("k", 320, roh)

    lauf(probe())
    assert aufrufe == [640, 320]


def test_ein_neues_rohbild_verwirft_die_verkleinerten_fassungen_des_alten():
    async def probe():
        uhr = Uhr()
        ablage = haus3dbild.Bildablage(uhr=uhr)
        roh = await ablage.holen("k", Zaehler(jpeg()))
        await ablage.klein("k", 320, roh)
        await ablage.klein("k", 640, roh)
        davor = ablage.umfang()["klein"]
        uhr.t += 2
        neu = await ablage.holen("k", Zaehler(jpeg(1280, 720)))
        return davor, ablage.umfang()["klein"], neu

    davor, danach, neu = lauf(probe())
    assert (davor, danach) == (2, 0) and neu is not None


def test_eine_fassung_aus_einem_veralteten_rohbild_wird_nicht_aufgehoben():
    async def probe():
        uhr = Uhr()
        ablage = haus3dbild.Bildablage(uhr=uhr)
        alt = await ablage.holen("k", Zaehler(jpeg()))
        uhr.t += 2
        await ablage.holen("k", Zaehler(jpeg()))
        await ablage.klein("k", 640, alt)
        return ablage.umfang()["klein"]

    assert lauf(probe()) == 0


def test_vergessen_wirft_alles_zu_einer_kamera_weg_und_beruehrt_die_anderen_nicht():
    async def probe():
        ablage = haus3dbild.Bildablage()
        for k in ("a", "b"):
            roh = await ablage.holen(k, Zaehler(jpeg()))
            await ablage.klein(k, 320, roh)
        ablage.vergessen("a")
        return ablage.umfang()

    assert lauf(probe()) == {"roh": 1, "klein": 1}


def test_die_ablage_waechst_nicht_ueber_die_obergrenze_und_nicht_mit_erfundenen_breiten():
    async def probe():
        uhr = Uhr()
        ablage = haus3dbild.Bildablage(uhr=uhr, max_kameras=5)
        for i in range(20):
            uhr.t += 0.1
            roh = await ablage.holen(f"k{i}", Zaehler(jpeg(640, 360)))
            for breite in (100, 317, 500, 700, 1000, 5000, 7):
                await ablage.klein(f"k{i}", breite, roh)
        return ablage.umfang()

    u = asyncio.run(probe())
    assert u["roh"] <= 5 and u["klein"] <= 5 * len(haus3dbild.STUFEN)


def test_ein_rohbild_das_lange_niemand_abgerufen_hat_geht_hinaus():
    async def probe():
        uhr = Uhr()
        ablage = haus3dbild.Bildablage(uhr=uhr)
        await ablage.holen("alt", Zaehler(jpeg(640, 360)))
        uhr.t += haus3dbild.VERFALL_S + 1
        await ablage.holen("neu", Zaehler(jpeg(640, 360)))
        return ablage.umfang()["roh"]

    assert lauf(probe()) == 1


def test_ohne_pillow_geht_das_original_hinaus_und_die_ablage_sagt_es(monkeypatch):
    monkeypatch.setattr(haus3dbild, "_pillow", lambda: None)
    assert haus3dbild.verkleinern_moeglich() is False

    async def probe():
        ablage = haus3dbild.Bildablage()
        roh = await ablage.holen("k", Zaehler(jpeg()))
        return roh.daten, await ablage.klein("k", 320, roh)

    original, (daten, typ) = lauf(probe())
    assert daten == original and typ == "image/jpeg"


def test_mit_pillow_sagt_die_ablage_dass_sie_verkleinern_kann():
    assert haus3dbild.verkleinern_moeglich() is True


def test_ein_unlesbares_bild_geht_unverkleinert_hinaus_und_wirft_nicht():
    kaputt = b"\xff\xd8\xff" + b"kein bild"

    async def probe():
        ablage = haus3dbild.Bildablage()
        roh = await ablage.holen("k", Zaehler(kaputt))
        return await ablage.klein("k", 320, roh)

    assert lauf(probe()) == (kaputt, "image/jpeg")


def test_ohne_pillow_warnt_das_log_einmal_und_nicht_bei_jedem_bild(monkeypatch, caplog):
    """Ohne Pillow gingen die Originale hinaus, zehnmal so gross, und es fiele nie auf."""
    monkeypatch.setattr(haus3dbild, "_pillow", lambda: None)
    monkeypatch.setattr(haus3dbild, "_ohne_pillow_gemeldet", False)
    with caplog.at_level("WARNING", logger=haus3dbild.log.name):
        original = jpeg()
        for _ in range(5):
            assert haus3dbild._verkleinert(original, 320) == (original, "image/jpeg")
    warnungen = [r for r in caplog.records if "bild_ohne_pillow" in r.getMessage()]
    assert len(warnungen) == 1


def test_pillow_ist_ein_eigenes_extra_und_das_abbild_installiert_es():
    """Früher hing Pillow nur am Extra ``ocr`` (Belegerkennung): Fiele das aus dem Abbild, gingen
    die Originale hinaus, ohne dass es jemand merkte. Jetzt hat das Bild ein eigenes Extra, und
    die Installationszeile des Abbilds nennt es."""
    from .test_extras_abbild import abbild_extras, pyproject_extras

    assert "bild" in pyproject_extras() and "bild" in abbild_extras()
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    zeile = next(z for z in text.splitlines() if z.startswith("bild ="))
    assert "Pillow" in zeile


def test_die_entwicklungsabhaengigkeiten_nennen_pillow_ausdruecklich():
    """Die Pixelbreiten-Tests setzen Pillow ohne Überspringen voraus. Es kam in der CI (``pip install
    -e ".[dev]"``) nur über python-roborock herein - eine Kette, die niemand mit den Tests verbindet.
    Ein Extra ohne Eintrag in ``dev`` ist kein Schutz."""
    import re
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    dev = re.search(r"^dev = \[(.*?)^\]", text, re.S | re.M)
    assert dev, "In der pyproject.toml steht keine Liste «dev» mehr"
    # Nur echte Einträge, keine Kommentare, die das Wort zufällig nennen.
    eintraege = [z.strip() for z in dev.group(1).splitlines() if z.strip() and not z.strip().startswith("#")]
    assert any(z.startswith('"Pillow') for z in eintraege)
