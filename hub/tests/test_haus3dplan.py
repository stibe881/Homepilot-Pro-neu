"""3D-Haus: was für den gezeichneten Plan gilt (Punkt 782).

Rein geprüft, ohne Hub und ohne Platte: was als Plan durchgeht, welche
Bilder er nennt, wie eine Kennung in ihm umzieht - und dass der Hub auf
die Fragen nach Bezahltem nur antwortet, was wahr ist.
"""

import copy
import json
import math
import re
from pathlib import Path

import pytest

from homepilot.core import haus3dplan as p

N = "neonplan3d/"


def stockwerk(**mehr):
    """Ein Stockwerk, wie die Oberfläche es speichert - mit seinen vier Listen."""
    return {
        "id": "f_eg", "name": "Erdgeschoss", "elevation": 0, "height": 2.5,
        "rooms": [], "placements": [], "furniture": [], "openings": [], "background": None,
        **mehr,
    }


def plan(*floors, **mehr):
    return {**p.leerer_plan(), "floors": list(floors) or [stockwerk()], **mehr}


def absage(building) -> p.PlanFehler:
    with pytest.raises(p.PlanFehler) as fehler:
        p.pruefen(building)
    return fehler.value


# ── Der leere Plan ──────────────────────────────────────────────────────


def test_der_leere_plan_hat_keine_stockwerke_und_die_drei_wandmasse():
    assert p.leerer_plan() == {
        "version": 1,
        "floors": [],
        "settings": {"wall_exterior": 0.24, "wall_interior": 0.12, "grid": 0.05},
    }
    assert p.pruefen(p.leerer_plan()) == p.leerer_plan()
    assert p.hat_stockwerke(p.leerer_plan()) is False


def test_jeder_leere_plan_ist_ein_eigenes_woerterbuch():
    """Wer in den einen zeichnet, zeichnet nicht in den nächsten."""
    erster = p.leerer_plan()
    erster["floors"].append(stockwerk())
    erster["settings"]["grid"] = 1
    assert p.leerer_plan()["floors"] == []
    assert p.leerer_plan()["settings"]["grid"] == 0.05


# ── Prüfen ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize("kein_plan", [None, [], "plan", 7, True])
def test_ein_plan_muss_ein_objekt_sein(kein_plan):
    assert absage(kein_plan).code == "invalid_format"


@pytest.mark.parametrize("floors", [None, {}, "eg", 3])
def test_ohne_die_liste_der_stockwerke_ist_es_kein_plan(floors):
    assert absage({"version": 1, "floors": floors}).code == "invalid_format"
    assert absage({"version": 1}).code == "invalid_format"


def test_zwanzig_stockwerke_gehen_einundzwanzig_nicht():
    p.pruefen(plan(*[stockwerk(id=f"f{n}") for n in range(20)]))
    fehler = absage(plan(*[stockwerk(id=f"f{n}") for n in range(21)]))
    assert fehler.code == "too_large"
    assert "20" in fehler.message


def test_ein_stockwerk_muss_ein_objekt_sein():
    assert absage(plan("Erdgeschoss")).code == "invalid_format"


@pytest.mark.parametrize("feld", ["rooms", "placements", "furniture", "openings"])
def test_einem_stockwerk_darf_keine_seiner_vier_listen_fehlen(feld):
    """Die Oberfläche ruft beim Laden ``.map`` auf jeder davon - fehlt
    eine, lädt das ganze Haus nicht mehr."""
    ohne = stockwerk()
    del ohne[feld]
    fehler = absage(plan(ohne))
    assert fehler.code == "invalid_format"
    assert feld in fehler.message
    assert absage(plan(stockwerk(**{feld: None}))).code == "invalid_format"
    assert absage(plan(stockwerk(**{feld: {}}))).code == "invalid_format"


@pytest.mark.parametrize("feld", ["rooms", "placements", "furniture", "openings"])
def test_ein_eintrag_der_kein_objekt_ist_wird_abgewiesen(feld):
    """``normalizeBuilding`` liest von jedem Eintrag ein Feld - an einem
    ``null`` in der Liste bricht das Laden ab, und niemand käme mehr in
    den Editor, um es zu richten."""
    assert absage(plan(stockwerk(**{feld: [None]}))).code == "invalid_format"
    assert absage(plan(stockwerk(**{feld: ["x"]}))).code == "invalid_format"


def test_ein_platziertes_geraet_muss_seine_kennung_nennen():
    """Die Oberfläche ruft darauf ``.startsWith`` (model.ts, normalizeBuilding)."""
    p.pruefen(plan(stockwerk(placements=[{"entity_id": "light.demo_x", "x": 1, "z": 2}])))
    assert absage(plan(stockwerk(placements=[{"x": 1, "z": 2}]))).code == "invalid_format"
    assert absage(plan(stockwerk(placements=[{"entity_id": None}]))).code == "invalid_format"


# ── Die Gestalt eines Raums und der Wände (Runde 3 des Dateiknopfs) ──
#
# Der Fall: Ein Plan mit einem Raum ohne ``points``, mit ``points`` als Text
# oder ``walls`` als Text bestand die Prüfung der vier Listen - und liess das
# Haus danach ``….map is not a function`` werfen. Der Hinweis unter dem leeren
# Haus ist dann weg (der Plan ist nicht leer), und auch der Editor lädt den
# Plan nicht mehr; zurück ging es nur über einen Wiederherstellungspunkt.

RAUM = {"id": "r1", "name": "Stube", "points": [[0, 0], [4, 0], [4, 3], [0, 3]]}

KAPUTTE_GESTALT = {
    "raum_ohne_points": stockwerk(rooms=[{"id": "r1", "name": "Raum 1"}]),
    "points_null": stockwerk(rooms=[{"id": "r1", "name": "Raum 1", "points": None}]),
    "points_text": stockwerk(rooms=[{"id": "r1", "name": "Raum 1", "points": "abc"}]),
    "points_zahl": stockwerk(rooms=[{"id": "r1", "name": "Raum 1", "points": 7}]),
    "points_flach": stockwerk(rooms=[{"id": "r1", "name": "Raum 1", "points": [1, 2, 3, 4]}]),
    "points_buchstaben": stockwerk(rooms=[{"id": "r1", "name": "Raum 1", "points": [["a", "b"], ["c", "d"]]}]),
    "points_nur_ein_wert": stockwerk(rooms=[{"id": "r1", "name": "Raum 1", "points": [[0], [1]]}]),
    "points_wahrheitswerte": stockwerk(rooms=[{"id": "r1", "name": "Raum 1", "points": [[True, False]]}]),
    "points_leere_paare": stockwerk(rooms=[{"id": "r1", "name": "Raum 1", "points": [[], []]}]),
    # Gemischte Paare: Jede Zahl jedes Paares zählt, nicht nur die erste, nicht nur das erste Paar.
    "points_zahl_und_text": stockwerk(rooms=[{"id": "r1", "name": "Raum 1", "points": [1, "x"]}]),
    "points_zweites_paar_text": stockwerk(rooms=[{"id": "r1", "name": "Raum 1", "points": [[1, 2], ["x", "y"]]}]),
    "points_zweite_zahl_text": stockwerk(rooms=[{"id": "r1", "name": "Raum 1", "points": [[1, "y"]]}]),
    "points_zweites_paar_wahrheitswerte": stockwerk(
        rooms=[{"id": "r1", "name": "Raum 1", "points": [[1, 2], [True, False]]}]),
    "points_zweite_zahl_wahrheitswert": stockwerk(rooms=[{"id": "r1", "name": "Raum 1", "points": [[1, True]]}]),
    "zweiter_raum_kaputt": stockwerk(rooms=[RAUM, {"id": "r2", "name": "Raum 2", "points": "x"}]),
    "walls_text": stockwerk(rooms=[RAUM], walls="abc"),
    "walls_zahlen": stockwerk(rooms=[RAUM], walls=[1, 2]),
    "walls_kein_objekt": stockwerk(rooms=[RAUM], walls=[None]),
    "walls_objekt": stockwerk(rooms=[RAUM], walls={"a": 1}),
    "outdoor_text": stockwerk(rooms=[RAUM], outdoor="abc"),
    "outdoor_kein_objekt": stockwerk(rooms=[RAUM], outdoor=["x"]),
    "outdoor_points_text": stockwerk(rooms=[RAUM], outdoor=[{"id": "o1", "points": "abc"}]),
    # Runde 4, am laufenden Bild gemessen: Diese Pläne nahm der Hub an, und der Editor
    # lud sie danach nicht mehr (``Cannot read properties of undefined (reading 'map')``).
    "aussenflaeche_ohne_eckpunkte": stockwerk(rooms=[RAUM], outdoor=[{"id": "o1", "type": "terrace"}]),
    "aussenflaeche_eckpunkte_null": stockwerk(rooms=[RAUM], outdoor=[{"id": "o1", "points": None}]),
    "aussenflaeche_leer": stockwerk(rooms=[RAUM], outdoor=[{}]),
    "wand_leer": stockwerk(rooms=[RAUM], walls=[{}]),
    "wand_ohne_anfang": stockwerk(rooms=[RAUM], walls=[{"id": "w1", "b": [4, 0]}]),
    "wand_ende_text": stockwerk(rooms=[RAUM], walls=[{"id": "w1", "a": "xy", "b": [4, 0]}]),
    "wand_ohne_ende": stockwerk(rooms=[RAUM], walls=[{"id": "w1", "a": [0, 0]}]),
    "wand_ende_ein_wert": stockwerk(rooms=[RAUM], walls=[{"id": "w1", "a": [0], "b": [4, 0]}]),
    "moebel_leer": stockwerk(rooms=[RAUM], furniture=[{}]),
    "moebel_art_zahl": stockwerk(rooms=[RAUM], furniture=[{"id": "m1", "type": 5}]),
    "raum_ohne_namen": stockwerk(rooms=[{"id": "r1", "points": [[0, 0], [4, 0], [4, 3]]}]),
    "raum_name_zahl": stockwerk(rooms=[{"id": "r1", "name": 7, "points": []}]),
    "raum_name_null": stockwerk(rooms=[{"id": "r1", "name": None, "points": []}]),
}

#: Was schon die Prüfung der Listen abweist - auch beim Laden von der Platte (``streng=False``).
#: Im Korpus, den die Brücke gegen den Hub hält: Ihre Prüfung dieser Fälle gibt es nur dort,
#: und eine, die nie ein Test ansieht, könnte sich unbemerkt lockern.
KAPUTTE_LISTEN = {
    "etage_kein_objekt": "Erdgeschoss",
    "etage_ohne_raumliste": {k: v for k, v in stockwerk().items() if k != "rooms"},
    "oeffnungen_text": stockwerk(rooms=[RAUM], openings="abc"),
    "moebel_null": stockwerk(rooms=[RAUM], furniture=[None]),
    "geraet_kennung_zahl": stockwerk(rooms=[RAUM], placements=[{"entity_id": 5, "x": 1, "z": 2}]),
}


@pytest.mark.parametrize("name", sorted(KAPUTTE_GESTALT))
def test_ein_raum_ohne_eckpunkte_und_wande_die_keine_listen_sind_werden_abgewiesen(name):
    fehler = absage(plan(KAPUTTE_GESTALT[name]))
    assert fehler.code == "invalid_format"
    # Der Satz sagt, wo: Stockwerk und - bei einem Raum - welcher.
    assert "Stockwerk 1" in fehler.message


def test_der_satz_zu_einem_kaputten_raum_nennt_den_raum_und_das_feld():
    fehler = absage(plan(stockwerk(rooms=[RAUM, RAUM, {"id": "r3", "points": "x"}])))
    assert "Raum 3" in fehler.message and "points" in fehler.message
    assert "extra keys" not in fehler.message.lower()


@pytest.mark.parametrize("name", sorted(KAPUTTE_LISTEN))
def test_eine_etage_ohne_ihre_listen_wird_auch_von_der_platte_nicht_gelesen(name):
    """Gegenstück: Was an den Listen scheitert, lädt die Oberfläche auch von der Platte nicht -
    dort bleibt der Hub so streng wie vorher (``pruefen_von_platte`` lockert nur die Gestalt)."""
    haus = plan(KAPUTTE_LISTEN[name])
    for pruefung in (p.pruefen, p.pruefen_von_platte):
        with pytest.raises(p.PlanFehler) as fehler:
            pruefung(haus)
        assert fehler.value.code == "invalid_format"
    assert p.plan_brauchbar(haus) is False


@pytest.mark.parametrize("name", sorted(KAPUTTE_GESTALT))
def test_was_schon_auf_der_platte_liegt_bleibt_so_nachsichtig_wie_vorher(name):
    """Ein Plan, der vor dem Update abgelegt wurde, darf nach dem Update nicht
    «unbrauchbar» sein: Der Hub führte das Haus sonst leer. Streng ist nur,
    was NEU hereinkommt (Speichern, Einspielen)."""
    haus = plan(KAPUTTE_GESTALT[name])
    assert p.pruefen_von_platte(haus) is haus
    assert p.plan_brauchbar(haus) is True
    with pytest.raises(p.PlanFehler):
        p.pruefen(haus)


def test_was_der_editor_selbst_ablegt_geht_durch():
    """Gemessen am laufenden Bild (Editor: Raum aufziehen, speichern; ein
    eingespielter Plan mit 20 Räumen, Wänden und Aussenflächen, vom Editor neu
    gespeichert): Räume tragen ``points`` als Paare, ``walls`` und ``outdoor``
    sind Listen von Objekten, und eine Aussenfläche trägt ``points``. Hier mit
    erfundenen Zahlen."""
    editor = stockwerk(
        rooms=[
            {"id": "room_ubxv1ol9", "name": "Raum 1", "area_id": None, "floor_material": "wood",
             "points": [[0.1, 0.75], [5.7, 0.75], [5.7, 5.3], [0.1, 5.3]]},
            {"id": "room_vieleck", "name": "Raum 2", "points": [[0, 0], [2, 0], [3, 1], [2.5, 2.25], [1, 2], [0, 1]]},
        ],
        walls=[{"id": "w1", "a": [0, 0], "b": [4, 0], "thickness": 0.12}],
        outdoor=[{"id": "o1", "name": "Terrasse", "type": "terrace", "points": [[0, 3], [4, 3], [4, 5]]}],
        furniture=[{"id": "m1", "type": "sofa", "x": 1, "z": 1, "rotation": 0, "w": 2, "d": 1, "h": 0.8, "variant": None}],
    )
    haus = plan(editor)
    assert p.pruefen(haus) is haus


@pytest.mark.parametrize(
    "stock",
    [
        # Keine Mindestzahl von Punkten: Was der Editor selbst weniger speichern
        # könnte, darf nicht daran scheitern.
        stockwerk(rooms=[{"id": "r1", "name": "Raum 1", "points": []}]),
        stockwerk(rooms=[{"id": "r1", "name": "Raum 1", "points": [[0, 0]]}]),
        # Ein dritter Wert stört die Oberfläche nicht (sie liest die ersten zwei).
        stockwerk(rooms=[{"id": "r1", "name": "Raum 1", "points": [[0, 0, 5], [1, 0, 5]]}]),
        # Ein Raum mit leerem Namen: Das Namensfeld des Editors kann leer sein - ein Text bleibt es.
        stockwerk(rooms=[{"id": "r1", "name": "", "points": []}]),
        # Fehlt ``walls`` oder ``outdoor``, setzt die Oberfläche selbst ``[]`` ein.
        stockwerk(rooms=[RAUM]),
        stockwerk(rooms=[RAUM], walls=None, outdoor=None),
        # Eine Aussenfläche ohne Eckpunkte gibt es nicht (der Editor legt sie nie so an):
        # eine mit leerer Liste schon, wie ein Raum ohne Eckpunkte.
        stockwerk(rooms=[RAUM], outdoor=[{"id": "o1", "type": "terrace", "points": []}]),
        # Ein Stockwerk ohne Kennung, Höhe oder Höhenlage: Das 3D-Bild verträgt es nicht
        # überall, aber ein Eingabefeld des Editors kann sie leer hinterlassen - der Hub ist
        # dort nicht strenger als die Oberfläche (siehe ``_gestalt``).
        {k: v for k, v in stockwerk(rooms=[RAUM]).items() if k not in ("height", "elevation")},
    ],
)
def test_was_die_oberflaeche_selbst_laden_kann_wird_nicht_abgewiesen(stock):
    p.pruefen(plan(stock))


@pytest.mark.parametrize(
    ("stock", "leer"),
    [
        (stockwerk(), True),
        (stockwerk(rooms=[RAUM]), False),
        # Nach derselben Regel wie die Oberfläche und die Brücke: keine Etage mit einem Raum.
        (stockwerk(rooms=[], furniture=[{"id": "m1"}]), True),
    ],
)
def test_ein_plan_ist_leer_wenn_keine_etage_einen_raum_hat(stock, leer):
    assert p.ist_leer(plan(stock)) is leer
    assert p.ist_leer(plan(stockwerk(), stock)) is leer


@pytest.mark.parametrize("kaputt", [None, [], {}, {"floors": None}, {"floors": [None, {"rooms": 3}]}])
def test_ist_leer_wirft_nie_und_ein_plan_ohne_lesbare_raeume_ist_leer(kaputt):
    assert p.ist_leer(kaputt) is True
    assert p.ist_leer(p.leerer_plan()) is True


def test_unbekannte_felder_gehen_durch_und_bleiben_erhalten():
    """Geprüft wird die Form, nicht der Inhalt: Was die Oberfläche morgen
    an Feldern dazuerfindet, darf der Hub nicht wegwerfen."""
    haus = plan(
        stockwerk(neues_feld={"a": [1, 2]}, rooms=[{"id": "r1", "name": "Stube", "kuerzel": "wz", "points": []}]),
        energy={"solar": []}, etwas_von_morgen=True,
    )
    vorher = copy.deepcopy(haus)
    assert p.pruefen(haus) is haus
    assert haus == vorher


def test_ein_plan_ueber_vier_megabyte_ist_zu_gross():
    gross = plan(stockwerk(notiz="x" * (p.MAX_PLAN_ZEICHEN + 1)))
    fehler = absage(gross)
    assert fehler.code == "too_large"
    assert "gross" in fehler.message
    p.pruefen(plan(stockwerk(notiz="x" * 1000)))


def test_von_der_platte_gilt_eine_grosszuegigere_groessengrenze_als_von_aussen(monkeypatch):
    """Ein Umzug der Kennungen kann einen Plan wachsen lassen (``light.x``
    → ``switch.x``: ein Zeichen je Stelle), und der Hub schreibt ihn ohne
    Prüfung. Läse er seine eigene Datei danach mit der Grenze, die für das
    gilt, was von aussen kommt, wäre sie beim nächsten Start unlesbar -
    und das ganze Haus leer."""
    monkeypatch.setattr(p, "MAX_PLAN_ZEICHEN", 500)
    gewachsen = plan(stockwerk(notiz="x" * 700))
    assert absage(gewachsen).code == "too_large"
    assert p.pruefen_von_platte(gewachsen) is gewachsen
    # Eine Decke bleibt auch dort: Nach «Sicherung zurückspielen» kann eine
    # hochgeladene Datei im Ordner liegen.
    with pytest.raises(p.PlanFehler) as fehler:
        p.pruefen_von_platte(plan(stockwerk(notiz="x" * 1200)))
    assert fehler.value.code == "too_large"
    # Alles andere gilt beim Laden unverändert.
    for kaputt in (None, {"floors": "x"}, plan(stockwerk(rooms=[None])), plan(stockwerk(height=math.nan))):
        with pytest.raises(p.PlanFehler) as fehler:
            p.pruefen_von_platte(kaputt)
        assert fehler.value.code == "invalid_format"
    with pytest.raises(p.PlanFehler) as fehler:
        p.pruefen_von_platte(plan(*[stockwerk() for _ in range(30)]))
    assert fehler.value.code == "too_large"


@pytest.mark.parametrize("unzahl", [math.nan, math.inf, -math.inf])
def test_eine_zahl_die_keine_ist_wird_abgewiesen(unzahl):
    """Python schriebe «NaN» in die Datei - und kein Browser könnte den
    Plan danach wieder lesen."""
    assert absage(plan(stockwerk(height=unzahl))).code == "invalid_format"


def test_ein_halbes_emoji_im_plan_wird_mit_einem_satz_abgelehnt():
    """``trim().slice(0, 60)`` der Oberfläche kappt ein Emoji auf der
    Grenze mittendrin; ``JSON.stringify`` schreibt die Hälfte als
    ``\\ud83d``, und ``json.loads`` macht daraus ein einzelnes Surrogat.
    Als Text lässt sich das ablegen, als UTF-8 nicht - das Schreiben
    schlüge mit einer rohen Ausnahme fehl, und jede weitere Speicherung
    desselben Plans ebenso, ohne dass jemand sagt, woran."""
    halb = json.loads('"Pool \\ud83d"')
    fehler = absage(plan(stockwerk(name=halb)))
    assert fehler.code == "invalid_format"
    assert "unvollständiges Zeichen" in fehler.message
    assert "Emoji" in fehler.message
    # Auch als Schlüssel und tief im Plan.
    assert absage(plan(stockwerk(mods={"a": [{halb: 1}]}))).code == "invalid_format"
    # Ein ganzes Emoji, Umlaute und ein Paar aus zwei Hälften bestehen.
    ganz = json.loads('"Pool \\ud83d\\udca7 Küche"')
    assert ganz == "Pool \U0001f4a7 Küche"
    haus = plan(stockwerk(name=ganz))
    assert p.pruefen(haus) is haus


def test_ein_zu_tief_verschachtelter_plan_wird_abgewiesen():
    tief: dict = {}
    zeiger = tief
    for _ in range(p.MAX_TIEFE + 5):
        zeiger["x"] = {}
        zeiger = zeiger["x"]
    assert absage(plan(stockwerk(mods=tief))).code == "invalid_format"
    # Und weit jenseits dessen, was eine Rekursion aushielte - ohne Absturz.
    sehr_tief: list = []
    zeiger_liste = sehr_tief
    for _ in range(50_000):
        zeiger_liste.append([])
        zeiger_liste = zeiger_liste[0]
    assert absage(plan(stockwerk(mods=sehr_tief))).code == "invalid_format"


def test_ein_gewoehnlich_verschachtelter_plan_ist_nicht_zu_tief():
    mods = {"rahmen": {"bilder": [{"quellen": [{"id": "pic_abcd1234"}]}]}}
    p.pruefen(plan(stockwerk(furniture=[{"id": "m1", "type": "frame", "mods": mods}])))


def test_plan_brauchbar_ist_die_pruefung_als_frage():
    assert p.plan_brauchbar(plan()) is True
    assert p.plan_brauchbar({"floors": "nein"}) is False


def test_kein_fehlertext_sagt_extra_keys_not_allowed():
    """Die Oberfläche liest genau diesen Wortlaut als «Backend zu alt» und
    schickt die Speicherung dann ohne ``base_revision`` noch einmal."""
    schlechte = [
        None, {}, {"floors": 1}, plan("x"), plan(stockwerk(rooms=None)),
        plan(stockwerk(rooms=[1])), plan(stockwerk(placements=[{}])),
        plan(stockwerk(height=math.nan)), plan(*[stockwerk() for _ in range(30)]),
        plan(stockwerk(notiz="x" * (p.MAX_PLAN_ZEICHEN + 1))),
    ]
    texte = [absage(haus).message for haus in schlechte]
    texte += [satz for _, satz in p.ABSAGEN.values()]
    texte += [p.SATZ_KEIN_RECHT, p.SATZ_EIN_PLAN, p.SATZ_SHOP]
    for was in [("img\n", "data:image/png;base64,AA"), ("img", "kein bild"), ("img", 5)]:
        with pytest.raises(p.PlanFehler) as fehler:
            p.bild_pruefen(*was)
        texte.append(fehler.value.message)
    assert texte and all("extra keys" not in text.lower() for text in texte)


def test_der_satz_zum_zeichenrecht_nennt_auch_den_testmodus():
    """Der Fall: ``darf_zeichnen`` verlangt «Geräte einrichten» UND kein
    Probierkonto. Wer im Testmodus den Plan ändern wollte, las «ändert nur,
    wer Geräte einrichten darf» - und durfte das, nur eben nicht im Testmodus.
    Der Satz nennt jetzt beide Bedingungen; die Brücke sagt unter dem leeren
    Haus dasselbe (``test_haus3d_paket.py``)."""
    satz = p.SATZ_KEIN_RECHT
    assert "Geräte einrichten" in satz
    assert "Testmodus" in satz
    assert satz.endswith(".")


def test_auch_ein_fremder_text_bringt_den_wortlaut_nicht_in_eine_absage():
    """Der Name eines unbekannten Befehls wird zur Meldung - und der kommt
    von aussen."""
    fehler = p.PlanFehler("unknown_command", "Extra Keys NOT allowed @ data['base_revision']")
    assert "extra keys not allowed" not in fehler.message.lower()
    assert "extra keys not allowed" not in str(fehler).lower()
    assert "base_revision" in fehler.message


def test_eine_absage_traegt_code_und_satz():
    fehler = p.PlanFehler("stale_plan", "Der Plan wurde woanders gespeichert.")
    assert (fehler.code, fehler.message) == ("stale_plan", "Der Plan wurde woanders gespeichert.")
    assert str(fehler) == "Der Plan wurde woanders gespeichert."
    assert p.PlanFehler("not_found").message == "not_found"


# ── Kennzahlen ──────────────────────────────────────────────────────────


def test_kennzahlen_zaehlen_stockwerke_raeume_und_moebel():
    haus = plan(
        stockwerk(rooms=[{"id": "r1"}, {"id": "r2"}], furniture=[{"id": "m1"}]),
        stockwerk(rooms=[{"id": "r3"}], furniture=[{"id": "m2"}, {"id": "m3"}]),
    )
    assert p.kennzahlen(haus) == (2, 3, 3)
    assert p.kennzahlen(p.leerer_plan()) == (0, 0, 0)
    assert p.hat_stockwerke(haus) is True


@pytest.mark.parametrize("kaputt", [None, [], {"floors": None}, {"floors": [None, {"rooms": 3}]}])
def test_kennzahlen_zaehlen_auch_an_einem_plan_der_nicht_stimmt(kaputt):
    """Die Liste der Wiederherstellungspunkte soll nicht an einem davon scheitern."""
    floors, rooms, furniture = p.kennzahlen(kaputt)
    assert (rooms, furniture) == (0, 0)
    assert floors >= 0


# ── Bilder ──────────────────────────────────────────────────────────────


def test_bild_ids_nennt_hintergruende_moebelbilder_und_rahmenfotos():
    haus = plan(
        stockwerk(
            background={"image_id": "img_grundriss", "x": 0, "z": 0, "width": 10},
            furniture=[
                {"id": "tv", "pictures": [{"image": "pic_standbild"}, {"image": "eigenes.bild"}]},
                {"id": "rahmen", "frame_source": "pic_ferien, https://beispiel.ch/a.jpg,pic_ab"},
            ],
        ),
        stockwerk(background=None),
    )
    assert p.bild_ids(haus) == {
        "img_grundriss", "pic_standbild", "eigenes.bild", "pic_ferien", "pic_ab",
    }


def test_eine_adresse_und_eine_kamera_sind_keine_abgelegten_bilder():
    haus = plan(
        stockwerk(
            furniture=[
                {"id": "tv", "pictures": [
                    {"image": "https://beispiel.ch/bild.png"},
                    {"image": "http://beispiel.ch/bild.png"},
                    {"image": "camera:camera.demo_cam"},
                ]},
            ]
        )
    )
    assert p.bild_ids(haus) == set()


def test_bild_ids_findet_bildkennungen_an_jeder_stelle_des_plans():
    """Das Original zählt die Stellen auf und hat zweimal eine vergessen -
    die Fotos waren nach dem nächsten Start weg. Hier zählt jede
    Zeichenkette, die wie eine Bildkennung der Oberfläche aussieht."""
    haus = plan(
        stockwerk(
            furniture=[{"id": "m", "mods": {"rahmen": {"fotos": ["pic_aaaa1111", "pic_bbbb2222"]}}}],
            outdoor=[{"id": "garten", "mods": {"schild": "pic_cccc3333,pic_dddd4444"}}],
            etwas_von_morgen={"bild": "img_eeee5555"},
        ),
        settings={"grid": 0.05, "mods": {"logo": "pic_ffff6666"}},
    )
    assert p.bild_ids(haus) == {
        "pic_aaaa1111", "pic_bbbb2222", "pic_cccc3333", "pic_dddd4444",
        "img_eeee5555", "pic_ffff6666",
    }


def test_was_nur_aehnlich_aussieht_ist_keine_bildkennung():
    haus = plan(stockwerk(name="pic_", notiz="img_ab", furniture=[{"id": "epic_abcd1234"}]))
    assert p.bild_ids(haus) == set()


def test_bild_ids_nennt_nichts_was_nicht_als_datei_liegen_koennte():
    haus = plan(stockwerk(background={"image_id": "../../etc/passwd"}))
    assert p.bild_ids(haus) == set()


@pytest.mark.parametrize(
    "kaputt",
    [None, [], {"floors": "x"}, {"floors": [None, {"background": "x", "furniture": [None, {"pictures": [None, {}]}]}]}],
)
def test_bild_ids_scheitert_nicht_an_einem_plan_der_nicht_stimmt(kaputt):
    assert p.bild_ids(kaputt) == set()


def test_bild_ids_im_text_findet_die_kennungen_auch_in_einer_datei_die_kein_json_mehr_ist():
    """Für den Plan, der zur Seite gelegt wurde, weil ihn niemand lesen
    konnte: halb geschrieben, oder eine Liste, die keine ist. Seine Bilder
    sollen bleiben, bis jemand ihn gerichtet hat."""
    halb = '{"revision":4,"building":{"floors":[{"background":{"image_id":"img_hintergr1"},'
    halb += '"furniture":[{"frame_source":"pic_rahmen01, pic_rahmen02"},{"pictures":[{"image":"pic_'
    assert p.bild_ids_im_text(halb) == {"img_hintergr1", "pic_rahmen01", "pic_rahmen02"}
    assert p.bild_ids_im_text("") == set()
    assert p.bild_ids_im_text("kein Bild weit und breit, nur img_ und pic_ab") == set()


BILD = "data:image/png;base64,iVBORw0KGgo="


def test_eine_bildkennung_mit_angehaengtem_zeilenumbruch_ist_ungueltig():
    """Mit ``$`` und ``match`` ginge sie durch - und die Datei bekäme einen
    Zeilenumbruch im Namen."""
    assert p.bild_id_gueltig("img_ab12cd34") is True
    assert p.bild_id_gueltig("img_ab12cd34\n") is False
    with pytest.raises(p.PlanFehler) as fehler:
        p.bild_pruefen("img_ab12cd34\n", BILD)
    assert fehler.value.code == "invalid_format"


@pytest.mark.parametrize(
    "kennung", ["", "a/b", "..\\x", "a b", "ä", "x" * 65, None, 5, ["img_a"], "img_a\x00"]
)
def test_eine_bildkennung_ist_ein_harmloser_dateiname(kennung):
    assert p.bild_id_gueltig(kennung) is False


def test_eine_bildkennung_darf_vierundsechzig_zeichen_lang_sein():
    assert p.bild_id_gueltig("x" * 64) is True
    assert p.bild_id_gueltig("Bild-1_a.b") is True


def test_ein_bild_mit_angehaengtem_zeilenumbruch_ist_keines():
    assert p.bild_gueltig(BILD) is True
    assert p.bild_gueltig(BILD + "\n") is False
    with pytest.raises(p.PlanFehler):
        p.bild_pruefen("img_a", BILD + "\n")


@pytest.mark.parametrize(
    "data",
    [
        "", "data:image/svg+xml;base64,AAAA", "data:image/gif;base64,AAAA",
        "data:text/html;base64,AAAA", "data:image/png;base64,", "data:image/png;base64,AA AA",
        "https://beispiel.ch/bild.png", "data:image/png;base64,AAAA\"><script>",
        None, 5, {"data": BILD},
    ],
)
def test_nur_png_jpeg_und_webp_als_base64_sind_ein_bild(data):
    """Die Data-URL geht unverändert in ein ``<img>`` - ein SVG darin
    könnte Skript tragen."""
    assert p.bild_gueltig(data) is False
    with pytest.raises(p.PlanFehler) as fehler:
        p.bild_pruefen("img_a", data)
    assert fehler.value.code == "invalid_format"


@pytest.mark.parametrize("typ", ["png", "jpeg", "webp"])
def test_die_drei_bildformate_der_oberflaeche_gehen_durch(typ):
    p.bild_pruefen("img_a", f"data:image/{typ};base64,AAAA+/==")


def test_ein_bild_ueber_acht_megabyte_ist_zu_gross():
    kopf = "data:image/jpeg;base64,"
    genau = kopf + "A" * (p.MAX_BILD_ZEICHEN - len(kopf))
    p.bild_pruefen("img_a", genau)
    with pytest.raises(p.PlanFehler) as fehler:
        p.bild_pruefen("img_a", genau + "A")
    assert fehler.value.code == "too_large"
    assert p.bild_gueltig(genau + "A") is False


def test_das_zweihunderterste_bild_wird_abgewiesen_ein_ersetztes_nicht():
    bestand = {f"img_{n:04d}": 10 for n in range(p.MAX_BILDER)}
    with pytest.raises(p.PlanFehler) as fehler:
        p.platz_pruefen(bestand, "img_neu", 10)
    assert fehler.value.code == "too_large"
    assert str(p.MAX_BILDER) in fehler.value.message
    p.platz_pruefen(bestand, "img_0007", 10)


def test_ein_bild_ueber_der_gesamtgrenze_wird_abgewiesen():
    """Zweihundert mal acht Megabyte lägen sonst in jeder täglichen Sicherung."""
    mb = 1024 * 1024
    bestand = {"img_a": 30 * mb, "img_b": 30 * mb}
    p.platz_pruefen(bestand, "img_c", 4 * mb)
    with pytest.raises(p.PlanFehler) as fehler:
        p.platz_pruefen(bestand, "img_c", 4 * mb + 1)
    assert fehler.value.code == "too_large"
    assert "64" in fehler.value.message


def test_ein_ersetztes_bild_zaehlt_nur_mit_dem_unterschied():
    mb = 1024 * 1024
    bestand = {"img_a": 30 * mb, "img_b": 30 * mb}
    p.platz_pruefen(bestand, "img_b", 34 * mb)
    with pytest.raises(p.PlanFehler):
        p.platz_pruefen(bestand, "img_b", 34 * mb + 1)


# ── Umziehen ────────────────────────────────────────────────────────────

ALT, NEU = "switch.demo_switch_coffee", "light.demo_switch_coffee"


def test_umziehen_ersetzt_die_kennung_als_wert_auch_in_listen():
    haus = plan(
        stockwerk(
            placements=[{"entity_id": ALT, "x": 1, "z": 2}],
            furniture=[{"id": "m", "entity": ALT, "lights": [ALT, "light.demo_andere", ALT]}],
            rooms=[{"id": "r", "panel": [{"entity": ALT}]}],
        )
    )
    neu, anzahl = p.umziehen(haus, {ALT: NEU}, {})
    floor = neu["floors"][0]
    assert floor["placements"][0]["entity_id"] == NEU
    assert floor["furniture"][0]["entity"] == NEU
    assert floor["furniture"][0]["lights"] == [NEU, "light.demo_andere", NEU]
    assert floor["rooms"][0]["panel"][0]["entity"] == NEU
    assert anzahl == 5


def test_umziehen_ersetzt_nur_die_genaue_kennung():
    haus = plan(
        stockwerk(
            furniture=[
                {"id": "a", "entity": ALT + "_2"},
                {"id": "b", "entity": "x" + ALT},
                {"id": "c", "name": f"Schalter {ALT}"},
                {"id": "d", "entity": ALT.upper()},
            ]
        )
    )
    neu, anzahl = p.umziehen(haus, {ALT: NEU}, {})
    assert (neu, anzahl) == (haus, 0)


def test_umziehen_ersetzt_die_kamera_bildquelle():
    """Ein Bildschirm zeigt eine Kamera als ``camera:<Kennung>``."""
    haus = plan(
        stockwerk(
            furniture=[
                {"id": "tv", "pictures": [{"image": "camera:camera.demo_cam"}, {"image": "pic_a"}]},
            ]
        )
    )
    neu, anzahl = p.umziehen(haus, {"camera.demo_cam": "sensor.demo_cam"}, {})
    bilder = neu["floors"][0]["furniture"][0]["pictures"]
    assert bilder == [{"image": "camera:sensor.demo_cam"}, {"image": "pic_a"}]
    assert anzahl == 1


def test_umziehen_ersetzt_die_kennung_als_schluessel():
    """Die Oberfläche führt an mehreren Stellen Einstellungen je Gerät in
    einem Objekt, dessen Schlüssel die Kennung ist."""
    haus = plan(
        stockwerk(),
        settings={"grid": 0.05, "items": {ALT: {"hide": True, "partner": ALT}, "light.x": {}}},
    )
    neu, anzahl = p.umziehen(haus, {ALT: NEU}, {})
    assert neu["settings"]["items"] == {NEU: {"hide": True, "partner": NEU}, "light.x": {}}
    assert list(neu["settings"]["items"]) == [NEU, "light.x"]
    assert anzahl == 2


def test_umziehen_ueberschreibt_keinen_eintrag_der_unter_dem_neuen_schluessel_schon_steht():
    haus = plan(stockwerk(), settings={"items": {ALT: {"von": "alt"}, NEU: {"von": "neu"}}})
    neu, anzahl = p.umziehen(haus, {ALT: NEU}, {})
    assert neu["settings"]["items"] == {ALT: {"von": "alt"}, NEU: {"von": "neu"}}
    assert anzahl == 0


def test_umziehen_ersetzt_den_bereich_eines_raums():
    haus = plan(
        stockwerk(
            rooms=[
                {"id": "r1", "name": "Büro", "area_id": "raum_buero_1a2b"},
                {"id": "r2", "name": "Küche", "area_id": "raum_kueche_3c4d"},
                {"id": "r3", "name": "Abstellraum", "area_id": None},
            ],
            outdoor=[{"id": "o1", "area_id": "raum_buero_1a2b"}],
        )
    )
    neu, anzahl = p.umziehen(haus, {}, {"raum_buero_1a2b": "raum_arbeitszimmer_5e6f"})
    floor = neu["floors"][0]
    assert [r["area_id"] for r in floor["rooms"]] == [
        "raum_arbeitszimmer_5e6f", "raum_kueche_3c4d", None,
    ]
    assert floor["outdoor"][0]["area_id"] == "raum_arbeitszimmer_5e6f"
    assert anzahl == 2


def test_umziehen_fasst_einen_bereich_nur_unter_area_id_an():
    """``raum_kueche`` könnte auch ein Möbel heissen - eine Gerätekennung
    mit ihrem Punkt nicht."""
    haus = plan(
        stockwerk(
            rooms=[{"id": "raum_alt", "name": "raum_alt", "area_id": "raum_alt"}],
            furniture=[{"id": "m", "type": "raum_alt", "tags": ["raum_alt"]}],
        ),
        settings={"items": {"raum_alt": {"x": 1}}},
    )
    neu, anzahl = p.umziehen(haus, {}, {"raum_alt": "raum_neu"})
    assert anzahl == 1
    floor = neu["floors"][0]
    assert floor["rooms"][0] == {"id": "raum_alt", "name": "raum_alt", "area_id": "raum_neu"}
    assert floor["furniture"] == haus["floors"][0]["furniture"]
    assert neu["settings"] == haus["settings"]


def test_umziehen_fasst_unter_area_id_keine_geraetekennung_an():
    haus = plan(stockwerk(rooms=[{"id": "r", "area_id": ALT}]))
    assert p.umziehen(haus, {ALT: NEU}, {})[1] == 0


def test_umziehen_zieht_geraete_und_bereiche_in_einem_gang_um():
    haus = plan(
        stockwerk(rooms=[{"id": "r", "area_id": "raum_a"}], placements=[{"entity_id": ALT}])
    )
    neu, anzahl = p.umziehen(haus, {ALT: NEU}, {"raum_a": "raum_b"})
    assert neu["floors"][0]["rooms"][0]["area_id"] == "raum_b"
    assert neu["floors"][0]["placements"][0]["entity_id"] == NEU
    assert anzahl == 2


def test_umziehen_veraendert_die_eingabe_nicht():
    haus = plan(
        stockwerk(
            placements=[{"entity_id": ALT}],
            rooms=[{"id": "r", "area_id": "raum_a"}],
            furniture=[{"id": "m", "lights": [ALT]}],
        ),
        settings={"items": {ALT: {"a": 1}}},
    )
    vorher = copy.deepcopy(haus)
    als_text = json.dumps(haus, sort_keys=True)
    neu, anzahl = p.umziehen(haus, {ALT: NEU}, {"raum_a": "raum_b"})
    assert anzahl == 4
    assert haus == vorher
    assert json.dumps(haus, sort_keys=True) == als_text
    assert neu != haus


def test_umziehen_ohne_treffer_gibt_denselben_plan_zurueck():
    """Daran erkennt der Dienst, dass nichts zu schreiben ist."""
    haus = plan(stockwerk(placements=[{"entity_id": "light.demo_x"}]))
    assert p.umziehen(haus, {ALT: NEU}, {"raum_a": "raum_b"}) == (haus, 0)
    assert p.umziehen(haus, {ALT: NEU}, {})[0] is haus
    assert p.umziehen(haus, {}, {})[0] is haus
    assert p.umziehen(haus, {ALT: ALT}, {"raum_a": "raum_a"})[0] is haus


def test_umziehen_tauscht_in_einem_gang_ohne_kette():
    """Zwei Geräte wechseln gleichzeitig - keines darf auf dem Umweg über
    das andere landen."""
    haus = plan(stockwerk(furniture=[{"id": "m", "lights": ["a.x", "b.x"]}]))
    neu, anzahl = p.umziehen(haus, {"a.x": "b.x", "b.x": "c.x"}, {})
    assert neu["floors"][0]["furniture"][0]["lights"] == ["b.x", "c.x"]
    assert anzahl == 2


def test_umziehen_laesst_stehen_was_tiefer_liegt_als_ein_plan_reicht():
    tief: dict = {"entity": ALT}
    for _ in range(p.MAX_TIEFE + 10):
        tief = {"x": tief}
    neu, anzahl = p.umziehen({"floors": [], "mods": tief}, {ALT: NEU}, {})
    assert anzahl == 0
    assert neu["mods"] is tief


# ── Was der Hub antwortet, ohne etwas zu tun ────────────────────────────


def test_die_liste_der_packs_ist_leer():
    assert p.FESTE_ANTWORTEN[N + "packs/list"] == {"packs": []}


def test_die_lizenzauskunft_ist_die_ehrliche_keine_lizenz():
    """Feld für Feld, was das Original ohne eingetragenen Schlüssel antwortet."""
    lizenz = p.FESTE_ANTWORTEN[N + "license/get"]
    assert lizenz is p.LIZENZ_OHNE
    assert lizenz == {
        "instance": lizenz["instance"],
        "active": False,
        "key_hint": None,
        "licensee": None,
        "checked_at": None,
        "error": None,
        "shop_url": "https://mastershort.de/neonplan3d/",
        "packs": [],
        "offers": [],
        "loyalty": None,
        "supporter": None,
        "newsletter": None,
        "updates": [],
        "trial": None,
    }
    assert len(lizenz["instance"]) == 16
    assert set(lizenz["instance"]) <= set("0123456789abcdef")


def test_keine_feste_antwort_schaltet_bezahltes_frei():
    """An ``packs[].features`` hängt in der Oberfläche alles Bezahlte. Die
    Vorschau im fremden Repository füllt es mit einem erfundenen Pack -
    hier steht es in keiner Antwort, in keiner Form."""
    als_text = json.dumps(p.FESTE_ANTWORTEN)
    for wort in ("features", "demo.pro", '"active": true', "time_travel", "energy_pro"):
        assert wort not in als_text
    assert p.LIZENZ_OHNE["active"] is False
    assert p.LIZENZ_OHNE["packs"] == [] and p.LIZENZ_OHNE["trial"] is None


def test_die_uebrigen_festen_antworten_sind_die_des_originals_ohne_shop():
    assert p.FESTE_ANTWORTEN[N + "previews/get"] == {
        "base": None, "packs": [], "items": [], "bundle": None,
    }
    assert p.FESTE_ANTWORTEN[N + "diagnostics/client"] == {"enabled": False}
    assert p.FESTE_ANTWORTEN[N + "voice/settings"] == {"sentences": "off"}
    assert p.FESTE_ANTWORTEN[N + "screens/list"] == {"screens": []}
    assert p.FESTE_ANTWORTEN[N + "locate/ask"] is None


@pytest.mark.parametrize("abo", ["building/subscribe", "plans/subscribe", "voice/subscribe"])
def test_ein_abo_antwortet_mit_nichts(abo):
    """Die Ereignisse verteilt die Route über den WebSocket."""
    assert p.FESTE_ANTWORTEN[N + abo] is None


@pytest.mark.parametrize(
    "befehl", ["recorder/statistics_during_period", "history/history_during_period"]
)
def test_die_verlaufsfragen_von_home_assistant_bekommen_ein_leeres_objekt(befehl):
    assert p.FESTE_ANTWORTEN[befehl] == {}


@pytest.mark.parametrize("was", ["create", "update", "order", "delete", "restore", "locate"])
def test_mehrere_plaene_gibt_es_nicht(was):
    code, satz = p.ABSAGEN[N + f"plans/{was}"]
    assert code == "not_supported"
    assert satz == "Mehrere Pläne gibt es in dieser Fassung nicht."


@pytest.mark.parametrize(
    "befehl",
    ["license/activate", "license/remove", "license/trial_start", "packs/import", "packs/remove"],
)
def test_shop_und_packs_lehnt_der_hub_mit_einem_deutschen_satz_ab(befehl):
    code, satz = p.ABSAGEN[N + befehl]
    assert code == "not_supported"
    assert "HomePilot" in satz


ORTUNGSBEFEHLE = ["config", "configure", "nearby", "calibrate", "quality", "subscribe", "rec"]


@pytest.mark.parametrize("befehl", ORTUNGSBEFEHLE)
def test_die_ortung_lehnt_der_hub_mit_einem_deutschen_satz_ab(befehl):
    """«Ortung einrichten» in den Einstellungen des Editors setzt, was der Hub
    antwortet, ungeprüft als Meldung ins Fenster - in allen vier Reitern. Mit
    dem blossen Befehlsnamen (``unknown_command``) stand dort nur
    «neonplan3d/locate/config», rot und in Schreibmaschinenschrift."""
    code, satz = p.ABSAGEN[N + f"locate/{befehl}"]
    assert code == "not_supported"
    assert satz == p.SATZ_ORTUNG
    assert "HomePilot" in satz and satz.endswith(".")
    assert "neonplan3d" not in satz and "locate" not in satz


def test_jeder_ortungsbefehl_der_mitgelieferten_oberflaeche_bekommt_eine_antwort():
    """Wer die Oberfläche erneuert und einen Befehl der Ortung dazubekommt,
    hätte ihn sonst nur als blossen Namen in einem Fenster stehen: Gelesen
    wird, was die Dateien selbst rufen, nicht eine Liste, die jemand führt.
    ``locate/ask`` bekommt «nichts», alle anderen eine Absage mit Satz."""
    ordner = Path(p.__file__).resolve().parents[1] / "haus3d" / "neonplan"
    gerufen = {
        name
        for datei in ordner.glob("*.js")
        for name in re.findall(r"neonplan3d/locate/[a-z_]+", datei.read_text("utf-8"))
    }
    # Sonst suchte der Test ins Leere, wenn die Dateien einmal anders heissen.
    assert {N + f"locate/{befehl}" for befehl in ORTUNGSBEFEHLE} <= gerufen
    for befehl in sorted(gerufen):
        assert befehl in p.FESTE_ANTWORTEN or befehl in p.ABSAGEN, befehl


@pytest.mark.parametrize("befehl", ["license/refresh", "packs/install"])
def test_wo_das_original_nach_dem_schluessel_fragt_ist_keiner_da(befehl):
    """``no_key`` kennt die Oberfläche und sagt dazu selbst das Richtige."""
    assert p.ABSAGEN[N + befehl][0] == "no_key"


def test_die_zeitreise_ist_nicht_freigeschaltet():
    assert p.ABSAGEN[N + "timetravel/history"][0] == "not_unlocked"


def test_kein_befehl_ist_zugleich_fest_beantwortet_und_abgelehnt():
    assert not set(p.FESTE_ANTWORTEN) & set(p.ABSAGEN)
    assert not p.NUR_ADMIN & set(p.FESTE_ANTWORTEN)
    assert not p.NUR_ADMIN & set(p.ABSAGEN)


def test_alles_schreibende_ist_nur_fuer_den_der_zeichnen_darf():
    erwartet = {
        N + "building/save", N + "image/set", N + "image/delete",
        N + "history/list", N + "history/snapshot", N + "history/restore",
        N + "backup/export", N + "backup/import",
    }
    assert erwartet == p.NUR_ADMIN


def test_die_planliste_nennt_den_einen_hauptplan_mit_seinen_zahlen():
    haus = plan(stockwerk(rooms=[{"id": "r1"}, {"id": "r2"}], furniture=[{"id": "m"}]))
    assert p.planliste(7, haus) == {
        "plans": [
            {
                "id": "main", "name": None, "icon": None, "site": None, "created": None,
                "revision": 7, "floors": 1, "rooms": 2, "furniture": 1,
            }
        ],
        "trash": [],
        "locate_plan": "main",
    }


def test_die_sicherung_hat_die_form_des_originals_ohne_plaene_und_packs():
    haus = plan()
    assert p.sicherung(haus) == {
        "format": "neonplan3d-backup",
        "version": 2,
        "building": haus,
        "main": {"name": None, "icon": None, "site": None},
        "plans": [],
        "packs": [],
    }


def test_packs_und_plaene_einer_sicherung_werden_als_uebergangen_genannt():
    liste = p.uebergangen(
        {
            "building": plan(),
            "packs": [{"id": "demo.pro", "features": ["time_travel"]}, {"name": "ohne id"}, "x"],
            "plans": [{"id": "p0123456789", "name": "Gartenhaus", "building": plan()}, {"id": "p1"}],
            "main": {"name": "Zuhause"},
        }
    )
    assert liste == [
        {"id": "demo.pro", "reason": "not_supported"},
        {"id": "?", "reason": "not_supported"},
        {"id": "?", "reason": "not_supported"},
        {"id": "Plan «Gartenhaus»", "reason": "single_plan"},
        {"id": "Plan «p1»", "reason": "single_plan"},
    ]


def test_ohne_packs_und_plaene_wird_nichts_uebergangen():
    assert p.uebergangen({"building": plan()}) == []
    assert p.uebergangen({"building": plan(), "packs": [], "plans": [], "main": {}}) == []
    assert p.uebergangen({"building": plan(), "packs": None, "plans": "x"}) == []
