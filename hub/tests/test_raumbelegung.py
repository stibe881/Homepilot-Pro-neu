"""Die gemeinsame Raumbelegung von Durchsage und «Musik folgt der Bewegung» (Punkt 790).

Zwei Funktionen stellen dieselbe Frage an dieselben Melder; zwei Lesarten gehen früher oder später
auseinander. Darum gibt es sie einmal (``core/raumbelegung.py``), und diese Tests halten beides fest: dass die
Durchsage dasselbe Ding benutzt wie vorher, und dass die neue Frage («seit wann ist es still?») dieselben
Melder liest wie die alte («wo war kürzlich etwas?»).
"""

from __future__ import annotations

from homepilot.core import haus3ddurchsage, raumbelegung
from homepilot.core.raumbelegung import Raumstand, bewegungsstand

T0 = 1_800_000_000.0


def melder(raum, an=False, vor=None, **mehr):
    zustand = {"state": "on" if an else "off", "device_class": "motion"}
    return {"id": f"m_{raum}", "kind": "binary_sensor", "name": f"Bewegung {raum}", "room": raum, "rooms": [raum],
            "state": zustand, "last_change": None if vor is None else T0 - vor, **mehr}


def kamera(raum, **zustand):
    return {"id": f"c_{raum}", "kind": "camera", "name": "Kamera", "room": raum, "rooms": [raum], "state": dict(zustand)}


def test_die_durchsage_fuehrt_ihre_alten_namen_als_verweise_auf_die_gemeinsame_belegung_weiter():
    for name in ("belegung", "melder_raeume", "ist_melder", "art_von", "raeume_von"):
        assert getattr(haus3ddurchsage, name) is getattr(raumbelegung, name)
    assert haus3ddurchsage.NACHLAUF_S == raumbelegung.NACHLAUF_S and haus3ddurchsage.KAMERA_S == raumbelegung.KAMERA_S


def test_ein_melder_auf_an_macht_das_zimmer_bewegt_und_ohne_stillezeit():
    assert bewegungsstand([melder("Küche", an=True, vor=5)], T0) == {"Küche": Raumstand(True, T0 - 5)}


def test_ein_melder_auf_aus_nennt_seit_wann_es_still_ist():
    assert bewegungsstand([melder("Küche", vor=90)], T0) == {"Küche": Raumstand(False, T0 - 90)}


def test_zwei_melder_im_zimmer_das_zimmer_ist_bewegt_sobald_einer_meldet():
    stand = bewegungsstand([melder("Küche", vor=500), {**melder("Küche", an=True, vor=2), "id": "zweiter"}], T0)
    assert stand["Küche"].an is True


def test_zwei_stille_melder_im_zimmer_still_ist_es_seit_dem_juengsten_wechsel():
    stand = bewegungsstand([melder("Küche", vor=500), {**melder("Küche", vor=60), "id": "zweiter"}], T0)
    assert stand["Küche"] == Raumstand(False, T0 - 60)


def test_ein_melder_ohne_bekannten_wechsel_gibt_keine_stillezeit_denn_eine_unbekannte_zeit_ist_keine_stille():
    assert bewegungsstand([melder("Küche")], T0) == {"Küche": Raumstand(False, None)}


def test_ein_zimmer_ohne_melder_fehlt_ganz():
    assert bewegungsstand([{"id": "l", "kind": "light", "room": "Flur", "rooms": ["Flur"], "state": {}}], T0) == {}


def test_ein_nicht_erreichbarer_melder_sagt_nichts_und_zaehlt_nicht_als_still():
    assert bewegungsstand([melder("Küche", vor=500, available=False)], T0) == {}


def test_eine_kamera_ohne_jede_bewegungsangabe_ist_kein_melder_sonst_waere_jedes_zimmer_mit_kamera_unbrauchbar():
    assert bewegungsstand([kamera("Küche", state="idle")], T0) == {}


def test_eine_kamera_mit_erkannter_bewegung_zaehlt_und_still_ist_sie_seit_der_letzten_bewegung():
    heute = kamera("Küche", motion="on", last_motion=T0 - 20)
    assert bewegungsstand([heute], T0) == {"Küche": Raumstand(True, T0 - 20)}
    vorbei = kamera("Küche", motion="off", last_motion=T0 - 400)
    assert bewegungsstand([vorbei], T0) == {"Küche": Raumstand(False, T0 - 400)}


def test_eine_kamera_die_seit_langem_bewegung_meldet_gilt_nicht_mehr_als_bewegt():
    haengt = kamera("Küche", motion="on", last_motion=T0 - 10_000)
    assert bewegungsstand([haengt], T0)["Küche"].an is False


def test_bewegt_ist_ein_zimmer_genau_dann_wenn_die_alte_belegung_es_jetzt_nennt():
    geraete = [
        melder("Küche", an=True, vor=5),
        melder("Flur", vor=100),
        melder("Wohnzimmer", vor=5000),
        kamera("Kinderzimmer", motion="on", last_motion=T0 - 30),
    ]
    neu = {r for r, s in bewegungsstand(geraete, T0).items() if s.an}
    alt = {r for r, w in raumbelegung.belegung(geraete, T0).items() if w == "jetzt"}
    assert neu == alt == {"Küche", "Kinderzimmer"}
