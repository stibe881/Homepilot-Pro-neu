"""Durchsage im 3D-Haus, die reinen Rechnungen (Punkt 788): ``core/haus3ddurchsage.py``.

Keine Ein- und Ausgabe, keine Uhr, kein Hub: Geräte sind Wörterbücher wie die, die
``ctx.visible`` liefert. Die Routen (Rechte, Senden, Ruhezeit auf den alten Wegen) prüft
``test_haus3d_durchsagerouten.py``, die Seite ``test_haus3d_durchsage.py``.
"""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from homepilot.core import haus3ddurchsage as d
from homepilot.core.users import Role

WURZEL = Path(__file__).resolve().parents[2]
APP = WURZEL / "app" / "src" / "lib"

JETZT = 1_700_000_000.0


def box(kennung: str, *zimmer: str, **zustand) -> dict:
    return {
        "id": kennung,
        "kind": "media_player",
        "name": kennung,
        "commands": ["play_url"],
        "available": True,
        "rooms": list(zimmer),
        "state": zustand,
    }


def melder(kennung: str, *zimmer: str, an: bool = False, seit: float | None = None, klasse: str = "motion") -> dict:
    return {
        "id": kennung,
        "kind": "binary_sensor",
        "name": kennung,
        "available": True,
        "rooms": list(zimmer),
        "state": {"state": "on" if an else "off", "device_class": klasse},
        "last_change": seit,
    }


def kamera(kennung: str, *zimmer: str, **zustand) -> dict:
    return {"id": kennung, "kind": "camera", "name": kennung, "available": True, "rooms": list(zimmer), "state": zustand}


# ── Ziele ────────────────────────────────────────────────────────────────


def test_ein_cast_lautsprecher_ist_ziel_ein_fernseher_mit_bild_und_eine_gruppe_nie():
    assert d.ist_ziel(box("a", "Küche"))
    assert not d.ist_ziel(box("tv", "Wohnen", has_screen=True))
    assert not d.ist_ziel(box("g", "Wohnen", is_group=True))


def test_ein_lautsprecher_ohne_play_url_oder_nicht_erreichbar_ist_kein_ziel():
    ohne = box("a", "Küche")
    ohne["commands"] = ["volume"]
    weg = box("b", "Küche")
    weg["available"] = False
    licht = {"id": "l", "kind": "light", "commands": ["play_url"], "state": {}}
    assert not d.ist_ziel(ohne) and not d.ist_ziel(weg) and not d.ist_ziel(licht)


def test_die_boxen_stehen_je_zimmer_und_eine_box_ohne_zimmer_unter_leer():
    je = d.boxen_je_raum([box("a", "Küche"), box("b", "Küche", "Essen"), box("c"), box("tv", "Küche", has_screen=True)])
    assert [g["id"] for g in je["Küche"]] == ["a", "b"]
    assert [g["id"] for g in je["Essen"]] == ["b"]
    assert [g["id"] for g in je[""]] == ["c"]


def test_ein_zimmer_wird_aus_rooms_gelesen_und_ersatzweise_aus_room():
    assert d.raeume_von({"rooms": ["A", "B"], "room": "C"}) == ["A", "B"]
    assert d.raeume_von({"room": "C"}) == ["C"]
    assert d.raeume_von({}) == []


# ── Belegung ─────────────────────────────────────────────────────────────


def test_ein_melder_auf_an_ist_jetzt_und_einer_der_vor_kurzem_ausfiel_kuerzlich():
    geraete = [
        melder("m1", "Flur", an=True),
        melder("m2", "Küche", seit=JETZT - 599),
        melder("m3", "Bad", seit=JETZT - 601),
        melder("m4", "Büro", seit=None),
    ]
    assert d.belegung(geraete, JETZT) == {"Flur": "jetzt", "Küche": "kuerzlich"}


def test_ein_zimmer_ohne_melder_ist_nie_belegt_und_steht_nicht_in_melder_raeume():
    geraete = [melder("m1", "Flur", an=True), box("b", "Küche")]
    assert "Küche" not in d.belegung(geraete, JETZT)
    assert d.melder_raeume(geraete) == {"Flur"}


def test_jetzt_schlaegt_kuerzlich_wenn_zwei_melder_im_selben_zimmer_stehen():
    geraete = [melder("m1", "Flur", seit=JETZT - 10), melder("m2", "Flur", an=True)]
    assert d.belegung(geraete, JETZT) == {"Flur": "jetzt"}
    assert d.belegung(list(reversed(geraete)), JETZT) == {"Flur": "jetzt"}


def test_ein_nicht_erreichbarer_melder_zaehlt_nicht():
    weg = melder("m1", "Flur", an=True)
    weg["available"] = False
    assert d.belegung([weg], JETZT) == {}


def test_eine_kamera_zaehlt_nur_mit_frischer_bewegung_hoechstens_hundertachtzig_sekunden_alt():
    frisch = kamera("k1", "Eingang", motion="on", last_motion=JETZT - 179)
    alt = kamera("k2", "Garage", motion="on", last_motion=JETZT - 181)
    erkannt = kamera("k3", "Garten", detected_person="on", last_motion=JETZT - 5)
    still = kamera("k4", "Keller", motion="off", last_motion=JETZT - 5)
    assert d.belegung([frisch, alt, erkannt, still], JETZT) == {"Eingang": "jetzt", "Garten": "jetzt"}


def test_ein_bewegungsmelder_wird_an_klasse_oder_namen_erkannt_ein_tuerkontakt_nicht():
    assert d.ist_melder(melder("m", "A", klasse="motion"))
    assert d.ist_melder(melder("m", "A", klasse="presence"))
    assert not d.ist_melder(melder("m", "A", klasse="door"))
    ohne_klasse = {"kind": "binary_sensor", "name": "Bewegung Flur", "state": {}}
    assert d.ist_melder(ohne_klasse)
    assert not d.ist_melder({"kind": "binary_sensor", "name": "Tür Flur", "state": {}})
    assert not d.ist_melder({"kind": "light", "name": "Bewegung", "state": {}})


def test_die_frist_der_kamera_ist_die_der_app():
    quelle = (APP / "bewegung.ts").read_text(encoding="utf-8")
    assert re.search(r"KAMERA_BEWEGUNG_MS\s*=\s*3\s*\*\s*60_000", quelle)
    assert d.KAMERA_S == 3 * 60


# ── Etagen ───────────────────────────────────────────────────────────────


def plan(*etagen) -> dict:
    return {"floors": list(etagen)}


def test_etagen_ordnen_zimmer_ueber_die_area_id_zu_und_nie_ueber_den_namen_im_plan():
    from homepilot.core.haus3d import bereich_id

    p = plan(
        {"id": "eg", "name": "Erdgeschoss", "rooms": [
            {"id": "r1", "name": "Küche", "area_id": bereich_id("Küche")},
            # Der Name im Plan sagt «Wohnzimmer», die Zuordnung sagt «Büro»: Es gilt die Zuordnung.
            {"id": "r2", "name": "Wohnzimmer", "area_id": bereich_id("Büro")},
            {"id": "r3", "name": "Kinderzimmer"},
        ]},
    )
    ergebnis = d.etagen(p, ["Küche", "Büro", "Kinderzimmer"])
    assert ergebnis == [
        {"id": "eg", "name": "Erdgeschoss", "raeume": ["Küche", "Büro"], "plan": [{"id": "r1", "raum": "Küche"}, {"id": "r2", "raum": "Büro"}]}
    ]


def test_ein_zimmer_das_die_person_nicht_sieht_steht_in_keiner_etage():
    from homepilot.core.haus3d import bereich_id

    p = plan({"id": "eg", "name": "EG", "rooms": [
        {"id": "r1", "area_id": bereich_id("Küche")}, {"id": "r2", "area_id": bereich_id("Kinderzimmer")},
    ]})
    ergebnis = d.etagen(p, ["Küche"])
    assert ergebnis[0]["raeume"] == ["Küche"]
    assert "Kinderzimmer" not in str(ergebnis)


def test_etagen_vertragen_einen_fehlenden_oder_kaputten_plan():
    assert d.etagen(None, ["Küche"]) == []
    assert d.etagen({"floors": ["x", {"id": "eg", "rooms": ["y"]}]}, ["Küche"])[0]["raeume"] == []


# ── Ruhezeit ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("minute", "gilt"),
    [(22 * 60, True), (23 * 60 + 59, True), (0, True), (6 * 60 + 59, True), (7 * 60, False), (12 * 60, False), (21 * 60 + 59, False)],
)
def test_ein_ruhefenster_ueber_mitternacht_gilt_abends_nachts_und_endet_morgens(minute, gilt):
    assert d.ruhe_gilt({"an": True, "von": "22:00", "bis": "07:00"}, minute) is gilt


def test_eine_ruhezeit_die_aus_ist_oder_unlesbar_gilt_nie():
    assert not d.ruhe_gilt({"an": False, "von": "22:00", "bis": "07:00"}, 23 * 60)
    assert not d.ruhe_gilt({"an": True, "von": "spaet", "bis": "07:00"}, 23 * 60)
    assert not d.ruhe_gilt({"an": True, "von": "22:00"}, 23 * 60)
    assert not d.ruhe_gilt(None, 23 * 60)


def test_ein_tagesfenster_ohne_mitternacht_gilt_nur_innen():
    e = {"an": True, "von": "13:00", "bis": "15:00"}
    assert d.ruhe_gilt(e, 14 * 60) and not d.ruhe_gilt(e, 15 * 60) and not d.ruhe_gilt(e, 12 * 60)


def test_die_ruhezeit_wird_gepruefte_und_genormt():
    assert d.ruhe_pruefen({"an": True, "von": "7:05", "bis": "22:00"}) == {"an": True, "von": "07:05", "bis": "22:00"}
    for kaputt in (None, [], {"an": "ja", "von": "22:00", "bis": "07:00"}, {"an": True, "von": "25:00", "bis": "07:00"},
                   {"an": True, "von": "22:00", "bis": "22:00"}, {"an": True, "von": "22:00"}):
        with pytest.raises(ValueError):
            d.ruhe_pruefen(kaputt)


def test_die_gespeicherten_ruhezeiten_gehen_hin_und_zurueck_und_unlesbares_faellt_weg():
    zeilen = [
        {"raum": "Küche", "an": True, "von": "22:00", "bis": "07:00"},
        {"raum": "Bad", "an": True, "von": "kaputt", "bis": "07:00"},
        {"raum": 5, "an": True, "von": "22:00", "bis": "07:00"},
        "quatsch",
    ]
    ruhen = d.ruhe_aus_zeilen(zeilen)
    assert ruhen == {"Küche": {"an": True, "von": "22:00", "bis": "07:00"}}
    assert d.ruhe_aus_zeilen(d.ruhe_zu_zeilen(ruhen)) == ruhen


def test_eine_box_ruht_sobald_eines_ihrer_zimmer_ruht():
    ruhen = {"Kinder": {"an": True, "von": "22:00", "bis": "07:00"}}
    geraete = [box("a", "Kinder"), box("b", "Kinder", "Flur"), box("c", "Flur")]
    assert d.ruhende_boxen(geraete, ruhen, 23 * 60) == {"a", "b"}
    assert d.ruhende_boxen(geraete, ruhen, 12 * 60) == set()


def test_sobald_irgendwo_ruhe_gilt_ruhen_auch_gruppen_und_boxen_ohne_zimmer():
    """Eine Cast-Gruppe spielt auf ihren Mitgliedern mit, eine Box ohne Zimmer kann im Kinderzimmer
    stehen: Auf den alten Wegen war «alle Boxen» sonst der Weg um die Nachtruhe herum."""
    ruhen = {"Kinder": {"an": True, "von": "22:00", "bis": "07:00"}}
    geraete = [box("a", "Kinder"), box("c", "Flur"), box("g", "Flur", is_group=True), box("gg", is_group=True), box("z")]
    assert d.ruhende_boxen(geraete, ruhen, 23 * 60) == {"a", "g", "gg", "z"}
    # Gilt gerade nirgends Ruhezeit (Fenster zu, aus, keine eingerichtet), ruht auch keine Gruppe und keine zimmerlose Box.
    assert d.ruhende_boxen(geraete, ruhen, 12 * 60) == set()
    assert d.ruhende_boxen(geraete, {"Kinder": {"an": False, "von": "22:00", "bis": "07:00"}}, 23 * 60) == set()
    assert d.ruhende_boxen(geraete, {}, 23 * 60) == set()


def test_irgendwo_ruhe_fragt_nach_dem_fenster_nicht_nach_dem_eintrag():
    ein = {"an": True, "von": "22:00", "bis": "07:00"}
    assert d.irgendwo_ruhe({"A": ein, "B": {**ein, "an": False}}, 23 * 60)
    assert not d.irgendwo_ruhe({"A": ein}, 12 * 60)
    assert not d.irgendwo_ruhe({}, 23 * 60)


def test_die_minute_kommt_aus_der_ortszeit_des_hubs(monkeypatch):
    import time

    monkeypatch.setattr(time, "localtime", lambda _t: time.struct_time((2025, 1, 1, 22, 15, 0, 2, 1, 0)))
    assert d.minute_von(0) == 22 * 60 + 15


# ── Wer die Ruhezeit übergehen darf, was dringend ist ────────────────────


@pytest.mark.parametrize(
    ("rolle", "geteilt", "probe", "darf"),
    [
        (Role.OWNER, False, False, True),
        (Role.RESIDENT, False, False, True),
        (Role.KID, False, False, False),
        (Role.GUEST, False, False, False),
        (Role.RESIDENT, True, False, False),
        (Role.OWNER, True, False, False),
        (Role.RESIDENT, False, True, False),
    ],
)
def test_trotzdem_senden_duerfen_besitzer_und_bewohner_nicht_kind_wandtablet_oder_probekonto(rolle, geteilt, probe, darf):
    nutzer = SimpleNamespace(role=rolle, shared=geteilt, sandbox=probe)
    assert d.darf_ruhe_uebergehen(nutzer) is darf


def test_brand_und_alarm_sind_dringend_alles_andere_nicht():
    assert d.ist_dringend(SimpleNamespace(kind="alarm", state={"state": "ausgeloest"}))
    assert d.ist_dringend(SimpleNamespace(kind="alarm", state={"state": "brand"}))
    assert d.ist_dringend(SimpleNamespace(kind="binary_sensor", state={"device_class": "smoke", "state": "on"}))
    assert d.ist_dringend(SimpleNamespace(kind="binary_sensor", state={"device_class": "gas", "state": "on"}))
    assert not d.ist_dringend(SimpleNamespace(kind="binary_sensor", state={"device_class": "motion", "state": "on"}))
    assert not d.ist_dringend(SimpleNamespace(kind="switch", state={}))
    assert not d.ist_dringend(None)


def test_eine_kamera_mit_bewegung_ist_nicht_dringend_eine_kamera_die_rauch_hoert_schon():
    """Die Brandmeldeanlage zählt eine Kamera mit ``detected_smoke_alarm`` als Rauchmelder; ein Ablauf auf
    diesen Auslöser durfte in der Ruhezeit trotzdem schweigen, während die Anlage selbst Alarm gab."""
    assert not d.ist_dringend(SimpleNamespace(kind="camera", state={"motion": "on", "state": "on"}))
    # Das Feld da, aber nichts erkannt: kein Notfall, auch wenn sich etwas bewegt.
    assert not d.ist_dringend(SimpleNamespace(kind="camera", state={"detected_smoke_alarm": "off", "motion": "on"}))
    assert d.ist_dringend(SimpleNamespace(kind="camera", state={"detected_smoke_alarm": "on"}))
    assert d.ist_dringend(SimpleNamespace(kind="camera", state={"detected_co_alarm": "on", "detected_smoke_alarm": "off"}))


def test_dringend_fragt_die_brandmeldeanlage_nicht_eine_zweite_liste():
    """Ein neues Melderfeld der Anlage (oder eine neue Klasse) gilt hier ohne weiteres Zutun."""
    from homepilot.core import brandmelder

    for feld in brandmelder.KAMERA_FELDER:
        assert d.ist_dringend(SimpleNamespace(kind="camera", state={feld: "on"}))
    for klasse in brandmelder.KLASSEN:
        assert d.ist_dringend(SimpleNamespace(kind="binary_sensor", state={"device_class": klasse, "state": "on"}))


def test_nur_der_zustand_im_alarm_ist_dringend_nicht_die_art_des_geraets():
    """Ein Ablauf auf «Anlage wird scharf» um 22:30 oder «Rauchmelder wieder aus» ist kein Notfall."""
    for zustand in ("unscharf", "scharf", "scharfschaltend", "eintritt", "verdacht", "", None):
        assert not d.ist_dringend(SimpleNamespace(kind="alarm", state={"state": zustand}))
    assert not d.ist_dringend(SimpleNamespace(kind="alarm", state={}))
    for zustand in ("off", "", None):
        assert not d.ist_dringend(SimpleNamespace(kind="binary_sensor", state={"device_class": "smoke", "state": zustand}))
        assert not d.ist_dringend(SimpleNamespace(kind="binary_sensor", state={"device_class": "gas", "state": zustand}))


def test_die_alarmzustaende_sind_die_der_alarmanlage():
    """Ein Zustand, den die Anlage umbenennt, darf die Ausnahme nicht still verlieren."""
    from homepilot.integrations import alarm_rules

    assert set(d.ALARM_ZUSTAENDE) == {alarm_rules.TRIGGERED, alarm_rules.BRAND}


# ── Ziel prüfen und auflösen ─────────────────────────────────────────────


def test_das_ziel_wird_geprueft_und_doppelte_zimmer_fallen_weg():
    assert d.ziel_pruefen({"art": "alle"}) == {"art": "alle"}
    assert d.ziel_pruefen({"art": "belegt", "extra": 1}) == {"art": "belegt"}
    assert d.ziel_pruefen({"art": "raeume", "raeume": ["A", "A", " ", 5, "B"]}) == {"art": "raeume", "raeume": ["A", "B"]}
    assert d.ziel_pruefen({"art": "etage", "etage": "eg"}) == {"art": "etage", "etage": "eg"}


@pytest.mark.parametrize(
    "kaputt",
    [None, "alle", {}, {"art": "nirgends"}, {"art": "raeume"}, {"art": "raeume", "raeume": []},
     {"art": "raeume", "raeume": [" "]}, {"art": "raeume", "raeume": "A"}, {"art": "raeume", "raeume": ["x"] * 41},
     {"art": "etage"}, {"art": "etage", "etage": ""}, {"art": "etage", "etage": 3}],
)
def test_ein_unklares_ziel_wird_mit_einem_satz_abgelehnt(kaputt):
    with pytest.raises(ValueError) as fehler:
        d.ziel_pruefen(kaputt)
    assert str(fehler.value)


def aufloesen(ziel, geraete, *, sichtbar=("Wohnen", "Küche", "Kinder", "Büro"), etagen=(), ruhen=None, minute=12 * 60, uebergehen=False):
    return d.aufloesen(ziel, geraete, list(etagen), list(sichtbar), ruhen or {}, JETZT, minute, ruhe_uebergehen=uebergehen)


GERAETE = [box("w", "Wohnen"), box("k", "Küche"), box("kd", "Kinder"), melder("m", "Wohnen", an=True), melder("mb", "Büro", an=True)]


def test_alle_zimmer_nimmt_jede_box_und_nennt_zimmer_ohne_box_nicht():
    r = aufloesen({"art": "alle"}, GERAETE)
    assert r["boxen"] == ["w", "k", "kd"]
    assert r["raeume"] == ["Wohnen", "Küche", "Kinder"]
    assert r["uebersprungen"] == [] and r["ziel_text"] == "Alle Zimmer"


def test_ein_gewaehltes_zimmer_ohne_box_wird_mit_grund_uebersprungen():
    r = aufloesen({"art": "raeume", "raeume": ["Büro", "Küche"]}, GERAETE)
    assert r["boxen"] == ["k"]
    assert r["uebersprungen"] == [{"raum": "Büro", "grund": "keine_box"}]
    assert r["ziel_text"] == "Büro, Küche"


def test_ein_zimmer_das_die_person_nicht_sieht_kommt_weder_als_ziel_noch_als_uebersprungen_vor():
    """Die Raumschranke: aufgelöst wird nur die sichtbare Liste. «Kinder (Ruhezeit)» würde
    verraten, dass dort eine Box steht und Nachtruhe gilt."""
    sicht = ("Wohnen", "Küche")
    ruhen = {"Kinder": {"an": True, "von": "22:00", "bis": "07:00"}}
    sichtbare = [g for g in GERAETE if not set(d.raeume_von(g)) - set(sicht)]
    r = aufloesen({"art": "raeume", "raeume": ["Kinder", "Küche"]}, sichtbare, sichtbar=sicht, ruhen=ruhen, minute=23 * 60)
    assert r["boxen"] == ["k"] and r["uebersprungen"] == []
    assert "Kinder" not in str(r)
    alle = aufloesen({"art": "alle"}, sichtbare, sichtbar=sicht, ruhen=ruhen, minute=23 * 60)
    assert alle["boxen"] == ["w", "k"] and "Kinder" not in str(alle)


def test_eine_etage_nimmt_ihre_zimmer_und_unbekannte_etage_gibt_nichts():
    etagen = [{"id": "eg", "name": "Erdgeschoss", "raeume": ["Wohnen", "Küche", "Büro"], "plan": []}]
    r = aufloesen({"art": "etage", "etage": "eg"}, GERAETE, etagen=etagen)
    assert r["boxen"] == ["w", "k"] and r["ziel_text"] == "Erdgeschoss"
    assert r["uebersprungen"] == [{"raum": "Büro", "grund": "keine_box"}]
    unbekannt = aufloesen({"art": "etage", "etage": "xx"}, GERAETE, etagen=etagen)
    assert unbekannt["boxen"] == [] and unbekannt["raeume"] == []


def test_wo_sich_etwas_bewegt_nimmt_nur_zimmer_mit_box_und_bewegung():
    r = aufloesen({"art": "belegt"}, GERAETE)
    # «Büro» bewegt sich, hat aber keine Box: Es zählt nicht; «Wohnen» schon.
    assert r["boxen"] == ["w"] and r["uebersprungen"] == []


def test_wo_sich_nirgends_etwas_bewegt_geht_nichts_hinaus_und_der_grund_steht_da():
    still = [box("w", "Wohnen"), melder("m", "Wohnen", an=False)]
    r = aufloesen({"art": "belegt"}, still)
    assert r["boxen"] == [] and r["raeume"] == []
    assert r["uebersprungen"] == [{"raum": "", "grund": "niemand"}]


def test_die_ruhezeit_nimmt_das_zimmer_heraus_und_trotzdem_senden_holt_es_zurueck():
    ruhen = {"Küche": {"an": True, "von": "22:00", "bis": "07:00"}}
    r = aufloesen({"art": "alle"}, GERAETE, ruhen=ruhen, minute=23 * 60)
    assert r["boxen"] == ["w", "kd"]
    assert r["uebersprungen"] == [{"raum": "Küche", "grund": "ruhe"}]
    wieder = aufloesen({"art": "alle"}, GERAETE, ruhen=ruhen, minute=23 * 60, uebergehen=True)
    assert wieder["boxen"] == ["w", "k", "kd"] and wieder["uebersprungen"] == []


def test_eine_box_in_zwei_zimmern_ruht_sobald_eines_ruht_und_kommt_nur_einmal_vor():
    zwei = [box("o", "Wohnen", "Küche"), box("w", "Wohnen")]
    ruhen = {"Küche": {"an": True, "von": "22:00", "bis": "07:00"}}
    r = aufloesen({"art": "raeume", "raeume": ["Wohnen", "Küche"]}, zwei, ruhen=ruhen, minute=23 * 60)
    assert r["boxen"] == ["w"]
    assert {"raum": "Küche", "grund": "ruhe"} in r["uebersprungen"]
    ohne_ruhe = aufloesen({"art": "raeume", "raeume": ["Wohnen", "Küche"]}, zwei)
    assert ohne_ruhe["boxen"] == ["o", "w"]


def test_eine_box_ohne_zimmer_gehoert_nur_zu_alle():
    mit = GERAETE + [box("z")]
    assert aufloesen({"art": "alle"}, mit)["boxen"] == ["w", "k", "kd", "z"]
    assert "z" not in aufloesen({"art": "raeume", "raeume": ["Wohnen"]}, mit)["boxen"]


def test_eine_box_ohne_zimmer_bleibt_bei_alle_still_solange_irgendwo_ruhe_gilt():
    """Der Hub weiss nicht, wo sie steht - vielleicht im ruhenden Kinderzimmer. Der Eintrag nennt
    kein Zimmer (wo Ruhezeit gilt, geht die Person nichts an, die es nicht sehen darf)."""
    mit = GERAETE + [box("z")]
    ruhen = {"Küche": {"an": True, "von": "22:00", "bis": "07:00"}}
    r = aufloesen({"art": "alle"}, mit, ruhen=ruhen, minute=23 * 60)
    assert r["boxen"] == ["w", "kd"]
    assert {"raum": "", "grund": "ruhe"} in r["uebersprungen"]
    # «Trotzdem senden» nimmt sie mit; tagsüber ohnehin.
    assert aufloesen({"art": "alle"}, mit, ruhen=ruhen, minute=23 * 60, uebergehen=True)["boxen"] == ["w", "k", "kd", "z"]
    assert aufloesen({"art": "alle"}, mit, ruhen=ruhen, minute=12 * 60)["boxen"] == ["w", "k", "kd", "z"]


def test_wenn_nur_eine_box_ohne_zimmer_da_ist_und_irgendwo_ruhe_gilt_geht_nichts_hinaus():
    ruhen = {"Küche": {"an": True, "von": "22:00", "bis": "07:00"}}
    r = aufloesen({"art": "alle"}, [box("z")], ruhen=ruhen, minute=23 * 60)
    assert r["boxen"] == [] and r["uebersprungen"] == [{"raum": "", "grund": "ruhe"}]


def test_der_verlauf_nennt_die_erreichten_zimmer_wenn_nicht_alle_dran_waren():
    ruhen = {"Küche": {"an": True, "von": "22:00", "bis": "07:00"}}
    # Alle dran: «Alle Zimmer». Eines ruhte: die Zimmer, die es waren.
    assert aufloesen({"art": "alle"}, GERAETE)["ziel_text"] == "Alle Zimmer"
    assert aufloesen({"art": "alle"}, GERAETE, ruhen=ruhen, minute=23 * 60)["ziel_text"] == "Wohnen, Kinder"
    # «Wo sich etwas bewegt» sagt später gelesen nichts - die Zimmer stehen dabei.
    assert aufloesen({"art": "belegt"}, GERAETE + [melder("mw", "Wohnen", an=True)])["ziel_text"] == "Wo sich etwas bewegt (Wohnen)"


def test_ein_fernseher_mit_bild_und_eine_gruppe_kommen_auch_bei_alle_nicht_vor():
    mit = GERAETE + [box("tv", "Wohnen", has_screen=True), box("g", "Wohnen", is_group=True)]
    assert aufloesen({"art": "alle"}, mit)["boxen"] == ["w", "k", "kd"]


# ── Text und Lautstärke ──────────────────────────────────────────────────


def test_der_satz_wird_gesaeubert_und_auf_zweihundert_zeichen_begrenzt():
    assert d.text_pruefen("  Essen   ist\nfertig!  ") == "Essen ist fertig!"
    assert d.text_pruefen("x" * 200) == "x" * 200
    for kaputt in (None, 5, "", "   \n ", "x" * 201):
        with pytest.raises(ValueError):
            d.text_pruefen(kaputt)


def test_die_lautstaerke_ist_eine_der_vier_stufen_und_ein_kind_hoechstens_siebzig():
    assert d.lautstaerke_pruefen(None) == 70
    assert [d.lautstaerke_pruefen(w) for w in (30, 50, 70, 90)] == [30, 50, 70, 90]
    assert [d.lautstaerke_pruefen(w, kind=True) for w in (30, 50, 70, 90)] == [30, 50, 70, 70]
    for kaputt in (0, 55, 100, 70.5, True, "70", [70]):
        with pytest.raises(ValueError):
            d.lautstaerke_pruefen(kaputt)


def test_die_stufen_und_saetze_sind_die_der_app():
    app = (APP / "durchsage.ts").read_text(encoding="utf-8")
    texte = re.search(r"STANDARDTEXTE = \[(.*?)\] as const", app, re.S)
    assert texte and re.findall(r"'([^']+)'", texte.group(1)) == list(d.STANDARDSAETZE)
    stufen = re.search(r"LAUTSTAERKEN = \[([\d, ]+)\] as const", app)
    assert stufen and [int(z) for z in stufen.group(1).split(",")] == list(d.LAUTSTAERKEN)
    assert re.search(r"HOECHSTENS_EIGENE = (\d+)", app).group(1) == str(d.MAX_SAETZE_PERSOENLICH)


def test_die_obergrenze_des_textes_ist_die_der_app_und_des_hubs():
    from homepilot.core import say

    assert d.MAX_TEXT == say.MAX_TEXT


# ── Sätze ────────────────────────────────────────────────────────────────


def test_saetze_bereinigen_kuerzt_entdoppelt_und_zaehlt_hoechstens():
    roh = ["  A  ", "a", "B", "", 5, None, "C" * 300, "D", "E"]
    aus = d.saetze_bereinigen(roh, 4)
    assert aus == ["A", "B", "C" * 200, "D"]
    assert d.saetze_bereinigen("kein Liste", 4) == [] and d.saetze_bereinigen(None, 4) == []


def test_ein_kind_bekommt_nur_die_festen_saetze_nie_eigene_listen():
    prefs = {"durchsage": {"texte": ["Gib mir Geld"]}, "durchsageRaeume": {"Küche": ["Alle sofort her"]}}
    kind = d.saetze_fuer(prefs, True)
    assert kind == {"standard": list(d.STANDARDSAETZE), "meine": [], "raeume": {}}
    erwachsen = d.saetze_fuer(prefs, False)
    assert erwachsen["meine"] == ["Gib mir Geld"] and erwachsen["raeume"] == {"Küche": ["Alle sofort her"]}


def test_ohne_eigene_liste_gilt_der_startbestand_und_eine_leere_liste_bleibt_leer():
    assert d.saetze_fuer({}, False)["meine"] == list(d.STANDARDSAETZE)
    assert d.saetze_fuer(None, False)["meine"] == list(d.STANDARDSAETZE)
    assert d.saetze_fuer({"durchsage": {"texte": []}}, False)["meine"] == []


def test_die_saetze_je_zimmer_sind_auf_acht_gekuerzt_und_leere_zimmer_fehlen():
    prefs = {"durchsageRaeume": {"Küche": [f"s{i}" for i in range(20)], "Bad": [], "": ["x"], "Büro": "kein Liste", 7: ["x"]}}
    r = d.saetze_fuer(prefs, False)["raeume"]
    assert list(r) == ["Küche"] and len(r["Küche"]) == 8


def test_ein_fester_satz_wird_ohne_gross_und_leerraum_erkannt_alles_andere_ist_freitext():
    assert d.ist_fester_satz("gute   nacht!")
    assert d.ist_fester_satz("ESSEN IST FERTIG!")
    assert not d.ist_fester_satz("Pizza ist da")
    assert not d.ist_fester_satz("Gute Nacht")
    # Auch ein Satz mit Anhang ist Freitext.
    assert not d.ist_fester_satz("Gute Nacht! Und mehr.")


def test_ein_satz_aus_den_eigenen_listen_ist_kein_fester_satz():
    """Die eigenen Sätze (persönlich und je Zimmer) schreibt jeder Erwachsene frei; als «Liste»
    zählten sie sonst als Weg, Freitext ohne lokale Stimme an Google zu schicken."""
    assert not d.ist_fester_satz("Kommt bitte.")
    assert not d.ist_fester_satz("Der Film beginnt.")


def test_ein_satz_mit_einzelnem_surrogat_ist_nicht_kodierbar_und_fliegt_aus_den_listen():
    """Gültiges JSON (``"a\\ud83d"``), nicht als UTF-8 zu schreiben: In der Ablage legte er den Hub lahm."""
    assert d.kodierbar("Grüsse 😀 aus Zell") and d.kodierbar("")
    assert not d.kodierbar("a\ud83d") and not d.kodierbar("\udc00")
    assert d.saetze_bereinigen(["a\ud83d", "Gut", "\ud800 x"], 8) == ["Gut"]
    with pytest.raises(ValueError, match="Zeichen"):
        d.text_pruefen("Hallo \ud800 Welt")
    # Auch was schon in den Einstellungen steht, kommt nie ins Blatt.
    prefs = {"durchsage": {"texte": ["x\ud83d", "Ok"]}, "durchsageRaeume": {"Küche": ["\ud83d", "Fein"]}}
    gelesen = d.saetze_fuer(prefs, False)
    assert gelesen["meine"] == ["Ok"] and gelesen["raeume"] == {"Küche": ["Fein"]}


def test_ein_kind_spricht_nie_lauter_als_siebzig_ohne_angabe_bleibt_ohne_angabe():
    assert d.kind_lautstaerke(None) is None
    assert d.kind_lautstaerke(100) == 70 and d.kind_lautstaerke(90) == 70 and d.kind_lautstaerke(70) == 70
    assert d.kind_lautstaerke(30) == 30


# ── Verlauf ──────────────────────────────────────────────────────────────


def test_der_verlauf_traegt_ziel_und_zeit_und_nie_einen_text():
    zeilen = d.verlauf_anfuegen([], "anna", "Küche", JETZT)
    assert zeilen == [{"user": "anna", "ziel_text": "Küche", "at": JETZT}]
    zeilen = d.verlauf_anfuegen(zeilen, "anna", "Alle Zimmer", JETZT + 5)
    assert all(set(z) == {"user", "ziel_text", "at"} for z in zeilen)


def test_der_verlauf_behaelt_zehn_zeilen_je_person_und_laesst_die_der_anderen_in_ruhe():
    zeilen: list = []
    zeilen = d.verlauf_anfuegen(zeilen, "ben", "Küche", JETZT)
    for i in range(14):
        zeilen = d.verlauf_anfuegen(zeilen, "anna", f"Ziel {i}", JETZT + i + 1)
    assert len([z for z in zeilen if z["user"] == "anna"]) == 10
    assert [z["ziel_text"] for z in zeilen if z["user"] == "anna"][0] == "Ziel 4"
    assert len([z for z in zeilen if z["user"] == "ben"]) == 1


def test_der_verlauf_vergisst_nach_sieben_tagen_und_sieht_nur_die_eigenen_zeilen_neueste_zuerst():
    jetzt = JETZT + 8 * 86400
    zeilen = [
        {"user": "anna", "ziel_text": "alt", "at": JETZT},
        {"user": "anna", "ziel_text": "gestern", "at": jetzt - 86400},
        {"user": "anna", "ziel_text": "eben", "at": jetzt - 5},
        {"user": "ben", "ziel_text": "fremd", "at": jetzt - 5},
        {"user": "anna", "ziel_text": "Zukunft", "at": jetzt + 3 * 86400},
        {"user": "anna", "ziel_text": "kaputt", "at": "gestern"},
        "quatsch",
    ]
    assert [z["ziel_text"] for z in d.verlauf_von(zeilen, "anna", jetzt)] == ["eben", "gestern"]
    assert all(set(z) == {"ziel_text", "at"} for z in d.verlauf_von(zeilen, "anna", jetzt))
    assert d.verlauf_ohne(zeilen[:4], "anna") == [zeilen[3]]


# ── Doppeltipp und Rate ──────────────────────────────────────────────────


def test_derselbe_satz_an_dasselbe_ziel_innerhalb_von_drei_sekunden_ist_ein_doppeltipp():
    schutz = d.Tippschutz()
    assert schutz.pruefen("anna", "a|b", 100.0) is None
    assert schutz.pruefen("anna", "a|b", 102.9) == d.SATZ_DOPPELT
    assert schutz.pruefen("anna", "a|b", 103.2) is None
    assert schutz.pruefen("ben", "a|b", 100.1) is None  # je Konto


def test_hoechstens_acht_durchsagen_je_minute_und_je_konto():
    schutz = d.Tippschutz()
    for i in range(8):
        assert schutz.pruefen("anna", f"s{i}", 100.0 + i * 3.1) is None
    assert schutz.pruefen("anna", "neu", 100.0 + 8 * 3.1) == d.SATZ_ZU_OFT
    assert schutz.pruefen("ben", "neu", 130.0) is None
    assert schutz.pruefen("anna", "neu2", 100.0 + 61) is None


def test_ein_abgewiesener_versuch_zaehlt_nicht_gegen_die_rate():
    schutz = d.Tippschutz()
    assert schutz.pruefen("anna", "x", 10.0) is None
    for i in range(30):
        assert schutz.pruefen("anna", "x", 10.5 + i * 0.01) == d.SATZ_DOPPELT
    assert schutz.pruefen("anna", "y", 14.0) is None


def test_eine_freigegebene_durchsage_belegt_weder_den_doppeltipp_noch_einen_platz_je_minute():
    schutz = d.Tippschutz()
    for i in range(7):
        assert schutz.pruefen("anna", f"s{i}", 100.0 + i * 3.1) is None
    assert schutz.pruefen("anna", "kaputt", 125.0) is None
    schutz.freigeben("anna", "kaputt")
    # Gleich noch einmal: kein «Eben schon gesendet», und der achte Platz ist wieder frei.
    assert schutz.pruefen("anna", "kaputt", 125.5) is None
    assert schutz.pruefen("anna", "neu", 126.0) == d.SATZ_ZU_OFT
    # Etwas, das nie belegt war, freizugeben tut nichts - auch den Zähler nicht.
    schutz.freigeben("anna", "nie-da")
    assert schutz.pruefen("anna", "neu", 126.0) == d.SATZ_ZU_OFT


def test_die_absagen_sind_saetze_und_keine_statuszahlen():
    for satz in (d.SATZ_DOPPELT, d.SATZ_ZU_OFT, d.SATZ_RUHE, d.SATZ_NIEMAND, d.SATZ_KEINE_STIMME):
        assert re.search(r"[A-Za-zäöü]{4,}", satz)
        assert not re.search(r"\b(401|403|429)\b", satz)


# ── Wo die Ruhezeit gilt: ein Wächter, damit die Doku nicht lügt ────────────


def _stellen_die_sprechen() -> set[str]:
    """Alle Dateien unter ``homepilot/``, die ``say.speak(...)`` oder ``say.play_audio(...)`` aufrufen (AST)."""
    import ast
    from pathlib import Path

    wurzel = Path(__file__).resolve().parents[1] / "homepilot"
    gefunden = set()
    for datei in wurzel.rglob("*.py"):
        baum = ast.parse(datei.read_text(encoding="utf-8"))
        for knoten in ast.walk(baum):
            if (
                isinstance(knoten, ast.Call)
                and isinstance(knoten.func, ast.Attribute)
                and knoten.func.attr in ("speak", "play_audio")
                and isinstance(knoten.func.value, ast.Name)
                and knoten.func.value.id == "say"
            ):
                gefunden.add(datei.relative_to(wurzel).as_posix())
    return gefunden


#: Die zwei Stellen von ``say``, die die Ruhezeit fragen (die dritte, das 3D-Blatt, spricht nicht über ``say``).
FRAGEN_DIE_RUHEZEIT = {"api/routes/haus.py", "core/automation.py"}

#: Wer spricht, ohne zu fragen - und warum. Wer hier eine Datei einträgt, entscheidet es mit Absicht und
#: führt «Nicht erfasst» in docs/haus3d.md nach; wer eine neue sprechende Datei anlegt, fällt hier durch.
FRAGEN_NICHT = {
    "integrations/alarm.py": "Alarmanlage - die Ausnahme der Ruhezeit",
    "integrations/brand.py": "Brandmeldeanlage - die Ausnahme der Ruhezeit",
    "api/routes/jarvis.py": "Jarvis: eigene Regeln, noch ohne Raumschranke (Punkt 783)",
    "core/konsolenwache.py": "Konsolenzeit: Ansage auf den Boxen im Raum der Konsole, eine Regel der Eltern",
    "core/watchdog.py": "Ofen-Wächter: Der Ofen läuft, auch nachts",
    "core/heimgruss.py": "Heimgruss beim Nachhausekommen: kennt seine eigene Nachtruhe (core/nachtruhe.py)",
    "core/scenes.py": "Durchsage-Schritt einer Szene: eine Szene kann aus einem Alarm-Ablauf kommen",
    "core/timers.py": "Küchen-Timer: der Ablauf der Zeit, die jemand selbst gestellt hat",
    "core/ton.py": "Klingelton samt Ansage: hat den Nachtruhe-Deckel des Tonmeisters, nicht die Ruhezeit",
}


def test_jede_stelle_die_spricht_ist_entweder_in_der_ruhezeit_oder_mit_grund_ausgenommen():
    """Die Doku nannte die Ruhezeit zuerst «auf jedem Weg» - und neun Stellen sprechen, ohne zu fragen. Eine
    neue sprechende Datei muss sich hier einordnen, sonst liest sich die Doku wieder grösser, als der Code ist."""
    stellen = _stellen_die_sprechen()
    assert stellen == FRAGEN_DIE_RUHEZEIT | set(FRAGEN_NICHT), (
        "neu:", sorted(stellen - FRAGEN_DIE_RUHEZEIT - set(FRAGEN_NICHT)),
        "weg:", sorted((FRAGEN_DIE_RUHEZEIT | set(FRAGEN_NICHT)) - stellen),
    )
    assert not FRAGEN_DIE_RUHEZEIT & set(FRAGEN_NICHT)


def test_die_stellen_die_die_ruhezeit_fragen_tun_es_wirklich():
    from pathlib import Path

    wurzel = Path(__file__).resolve().parents[1] / "homepilot"
    for datei in FRAGEN_DIE_RUHEZEIT:
        assert "durchsage_ruhende" in (wurzel / datei).read_text(encoding="utf-8"), datei
    for datei in FRAGEN_NICHT:
        assert "durchsage_ruhende" not in (wurzel / datei).read_text(encoding="utf-8"), (
            datei, "fragt jetzt die Ruhezeit: aus FRAGEN_NICHT nehmen und die Doku nachführen",
        )


def test_gesperrte_saetze_ohne_stimme_sind_nur_freitext_ohne_vorrat():
    saetze = {"standard": list(d.STANDARDSAETZE), "meine": ["Wir gehen los.", "Pizza  ist da", "pizza ist da"],
              "raeume": {"Küche": ["Kaffee!", "Essen ist fertig!"], "Büro": ["Kaffee!"]}}
    assert d.gesperrte_saetze(saetze, True, lambda _t: False) == []
    assert d.gesperrte_saetze(saetze, False, lambda _t: False) == ["Pizza  ist da", "Kaffee!"]
    assert d.gesperrte_saetze(saetze, False, lambda t: t == "Kaffee!") == ["Pizza  ist da"]
    assert d.gesperrte_saetze({}, False, lambda _t: False) == []
