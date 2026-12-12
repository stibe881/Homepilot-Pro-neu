"""Die Regel «Musik folgt der Bewegung» (Punkt 790), rein: jede Grenze an ihrer Zahl.

Jeder Test nennt den Fall, gegen den er steht. Die Zahlen der Regel sind geschätzt und im Haus abzustimmen -
die Tests binden sich darum an die **benannten Konstanten**, nicht an Zahlen, die dort stehen könnten; nur die
Grenzfälle 44/45, 119/120, 7/8 und 2:59/3:00 sind zusätzlich als Zahl ausgeschrieben, damit ein versehentlich
verschobener Wert auffällt.
"""

from __future__ import annotations

import pytest

from homepilot.core import haus3dfolgen as f
from homepilot.core.haus3dfolgen import (
    BLEIBT,
    ENDET,
    ZIEHT_UM,
    Auftrag,
    folgen,
)
from homepilot.core.raumbelegung import Raumstand

T0 = 1_800_000_000.0
BOXEN = {"Küche": ["k"], "Wohnzimmer": ["w"], "Flur": ["f"]}


def still(vor: float) -> Raumstand:
    """Ein Zimmer, das seit ``vor`` Sekunden still ist."""
    return Raumstand(an=False, still_seit=T0 - vor)


AN = Raumstand(an=True, still_seit=None)


def urteil(*, quelle=None, ziele=None, auftrag=None, boxen=None, jetzt=T0, **mehr):
    belegung = {"Küche": quelle if quelle is not None else still(600)}
    belegung.update(ziele if ziele is not None else {"Wohnzimmer": AN})
    return folgen(auftrag or Auftrag("Küche", T0 - 60), belegung, boxen or BOXEN, jetzt, **mehr)


# ── Die Zahlen stehen oben benannt ─────────────────────────────────────────


def test_die_geschaetzten_zahlen_stehen_als_benannte_konstanten_in_der_datei():
    assert (f.LEERLAUF_S, f.SPERRE_S, f.MAX_SPRUENGE, f.MAX_DAUER_S) == (45.0, 120.0, 8, 3 * 3600.0)
    assert (f.TAKT_S, f.MAX_IM_HAUS, f.MAX_JE_KONTO) == (15.0, 4, 2)


def test_jeder_grund_der_regel_hat_einen_satz_ohne_zimmer_oder_namen():
    gruende = {
        "kein_melder", "noch_da", "still_unbekannt", "sperre", "niemand", "mehrdeutig", "mehrdeutig_box",
        "ziel_besetzt", "ruhezeit", "nachtruhe", "bewegung", "zeit", "zu_viele", "musik_haelt_an",
        "kein_traeger_keiner", "kein_traeger_mehrdeutig", "konto", "box_weg", "fehlgeschlagen",
        "spielt_nichts", "nicht_vom_hub", "mehrere_zuspieler", "kein_zimmer",
    }
    assert gruende <= set(f.SAETZE)
    for satz in f.SAETZE.values():
        assert satz and not any(zimmer in satz for zimmer in ("Küche", "Wohnzimmer", "Flur"))


# ── Leerlauf: 44 / 45 Sekunden ─────────────────────────────────────────────


def test_44_sekunden_stille_im_quellzimmer_genuegen_nicht():
    assert urteil(quelle=still(44)).grund == "noch_da"
    assert urteil(quelle=still(44)).art == BLEIBT


def test_45_sekunden_stille_im_quellzimmer_genuegen():
    u = urteil(quelle=still(45))
    assert (u.art, u.grund, u.ziel_box, u.ziel_raum) == (ZIEHT_UM, "bewegung", "w", "Wohnzimmer")


def test_solange_im_quellzimmer_etwas_gemeldet_wird_zieht_die_musik_nicht_um():
    assert urteil(quelle=AN).grund == "noch_da"


def test_ein_quellzimmer_ohne_melder_traegt_die_musik_nie_fort():
    # Ohne Melder wüsste der Hub nie, dass jemand gegangen ist - er sähe nur, dass es nebenan unruhig wird.
    u = folgen(Auftrag("Küche", T0 - 60), {"Wohnzimmer": AN}, BOXEN, T0)
    assert (u.art, u.grund) == (BLEIBT, "kein_melder")


def test_eine_stille_ohne_bekannten_zeitpunkt_ist_keine_stille():
    assert urteil(quelle=Raumstand(an=False, still_seit=None)).grund == "still_unbekannt"


# ── Sperre: 119 / 120 Sekunden ─────────────────────────────────────────────


def test_119_sekunden_nach_dem_letzten_sprung_bleibt_die_musik():
    u = urteil(auftrag=Auftrag("Küche", T0 - 600, letzter=T0 - 119, spruenge=1))
    assert (u.art, u.grund) == (BLEIBT, "sperre")


def test_120_sekunden_nach_dem_letzten_sprung_darf_sie_wieder_umziehen():
    u = urteil(auftrag=Auftrag("Küche", T0 - 600, letzter=T0 - 120, spruenge=1))
    assert u.art == ZIEHT_UM


def test_kein_hin_und_her_küche_wohnzimmer_flur_ohne_rueckprall():
    """Der Weg durch drei Zimmer: Küche → Wohnzimmer (Sprung), dann Flur - aber nicht zurück in die Küche."""
    boxen = {"Küche": ["k"], "Wohnzimmer": ["w"], "Flur": ["f"]}
    # t=0: Küche still, Wohnzimmer bewegt: Sprung in den Wohnraum.
    u1 = folgen(Auftrag("Küche", T0 - 300), {"Küche": still(600), "Wohnzimmer": AN}, boxen, T0)
    assert u1.ziel_raum == "Wohnzimmer"
    # 10 s später meldet die Küche wieder etwas (jemand kehrt um) - und die Musik ist eben erst umgezogen.
    spaeter = T0 + 10
    nach = Auftrag("Wohnzimmer", T0 - 300, letzter=T0, spruenge=1)
    belegung = {"Küche": AN, "Wohnzimmer": still(50), "Flur": AN}
    u2 = folgen(nach, belegung, boxen, spaeter)
    assert (u2.art, u2.grund) == (BLEIBT, "sperre")
    # Nach der Sperre gibt es zwei bewegte Zimmer: Die Regel sagt «mehrdeutig», nicht «zurück».
    u3 = folgen(nach, {"Küche": AN, "Wohnzimmer": still(300), "Flur": AN}, boxen, T0 + 130)
    assert (u3.art, u3.grund) == (BLEIBT, "mehrdeutig")
    # Ist nur noch der Flur bewegt, geht es dorthin - genau einmal vorwärts.
    u4 = folgen(nach, {"Küche": still(30), "Wohnzimmer": still(300), "Flur": AN}, boxen, T0 + 130)
    assert (u4.art, u4.ziel_raum) == (ZIEHT_UM, "Flur")


# ── Anzahl der Sprünge: 7 / 8 ──────────────────────────────────────────────


def test_nach_dem_siebten_sprung_darf_die_musik_noch_einmal_umziehen():
    u = urteil(auftrag=Auftrag("Küche", T0 - 600, letzter=T0 - 600, spruenge=7))
    assert u.art == ZIEHT_UM


def test_nach_dem_achten_sprung_endet_der_auftrag():
    u = urteil(auftrag=Auftrag("Küche", T0 - 600, letzter=T0 - 600, spruenge=8))
    assert (u.art, u.grund) == (ENDET, "zu_viele")


# ── Dauer: 2:59 / 3:00 ─────────────────────────────────────────────────────


def test_nach_zwei_stunden_59_minuten_laeuft_der_auftrag_noch():
    assert urteil(auftrag=Auftrag("Küche", T0 - (3 * 3600 - 60))).art == ZIEHT_UM


def test_nach_drei_stunden_endet_der_auftrag_von_selbst():
    u = urteil(auftrag=Auftrag("Küche", T0 - 3 * 3600))
    assert (u.art, u.grund) == (ENDET, "zeit")


def test_die_zeit_gilt_vor_allem_anderen_auch_wenn_nichts_mehr_spielt():
    u = urteil(auftrag=Auftrag("Küche", T0 - 3 * 3600), spielt=False)
    assert u.grund == "zeit"


# ── Ziel: wie viele belegte Zimmer, wie viele Boxen ────────────────────────


def test_ein_belegtes_nachbarzimmer_mit_einer_box_ist_das_ziel():
    assert urteil().ziel_box == "w"


def test_zwei_belegte_zimmer_mit_box_heissen_mehrdeutig_und_die_musik_bleibt():
    u = urteil(ziele={"Wohnzimmer": AN, "Flur": AN})
    assert (u.art, u.grund, u.ziel_box) == (BLEIBT, "mehrdeutig", None)


def test_ein_belegtes_zimmer_ohne_box_zaehlt_nicht_als_ziel_und_nicht_als_zweites_zimmer():
    boxen = {"Küche": ["k"], "Wohnzimmer": ["w"]}
    u = urteil(ziele={"Wohnzimmer": AN, "Flur": AN}, boxen=boxen)
    assert u.ziel_box == "w"


def test_ein_belegtes_zimmer_ohne_jede_box_ergibt_niemand():
    u = urteil(ziele={"Flur": AN}, boxen={"Küche": ["k"]})
    assert (u.art, u.grund) == (BLEIBT, "niemand")


def test_ist_nirgends_sonst_etwas_los_bleibt_die_musik():
    u = urteil(ziele={"Wohnzimmer": still(500)})
    assert (u.art, u.grund) == (BLEIBT, "niemand")


def test_ein_zielzimmer_mit_zwei_boxen_ist_kein_ziel_weil_keiner_weiss_welche():
    u = urteil(boxen={"Küche": ["k"], "Wohnzimmer": ["w1", "w2"]})
    assert (u.art, u.grund) == (BLEIBT, "mehrdeutig_box")


def test_ein_zielzimmer_mit_null_boxen_ist_kein_ziel():
    u = urteil(boxen={"Küche": ["k"], "Wohnzimmer": []})
    assert (u.art, u.grund) == (BLEIBT, "niemand")


def test_spielt_auf_der_zielbox_schon_etwas_anderes_zieht_die_musik_nicht_ein():
    u = urteil(besetzt=["w"])
    assert (u.art, u.grund) == (BLEIBT, "ziel_besetzt")


def test_das_quellzimmer_ist_nie_sein_eigenes_ziel():
    u = urteil(ziele={"Küche": AN}, quelle=AN)
    assert u.grund == "noch_da"


# ── Enden: Musik, Träger ───────────────────────────────────────────────────


def test_haelt_die_musik_an_endet_der_auftrag_statt_eine_stille_box_zu_besetzen():
    u = urteil(spielt=False)
    assert (u.art, u.grund) == (ENDET, "musik_haelt_an")


@pytest.mark.parametrize("traeger,grund", [("keiner", "kein_traeger_keiner"), ("mehrdeutig", "kein_traeger_mehrdeutig")])
def test_traegt_kein_zuspieler_mehr_oder_zwei_endet_der_auftrag_mit_dem_passenden_grund(traeger, grund):
    u = urteil(traeger=traeger)
    assert (u.art, u.grund) == (ENDET, grund)


def test_kurz_nach_einem_sprung_heisst_eine_noch_stille_box_unterwegs_und_nicht_vorbei():
    # Cast meldet «spielt» erst nach ein paar Sekunden, Spotify erst beim nächsten Abgleich.
    u = urteil(spielt=False, anlauf=True)
    assert (u.art, u.grund) == (BLEIBT, "sperre")
    u = urteil(traeger="keiner", anlauf=True)
    assert (u.art, u.grund) == (BLEIBT, "sperre")


def test_die_gnadenfrist_hebt_die_zeit_und_die_sprunggrenze_nicht_auf():
    assert urteil(auftrag=Auftrag("Küche", T0 - 3 * 3600), spielt=False, anlauf=True).grund == "zeit"
    assert urteil(auftrag=Auftrag("Küche", T0 - 600, letzter=T0 - 5, spruenge=8), spielt=False, anlauf=True).grund == "zu_viele"


def test_die_regel_nimmt_die_zeit_nur_als_parameter_und_schweigt_ueber_zimmernamen():
    u = urteil(jetzt=T0)
    assert "Küche" not in u.grund and "Wohnzimmer" not in u.grund
    import inspect

    quelle = inspect.getsource(f.folgen)
    assert "time." not in quelle and "datetime" not in quelle


# ── Was in die Regel hineingeht ────────────────────────────────────────────

LAUT = {"id": "l1", "kind": "media_player", "name": "Box", "room": "Küche", "rooms": ["Küche"], "available": True,
        "state": {"state": "playing"}, "commands": ["play", "pause", "set_volume"]}


def box(id_, raum, **zustand):
    return {**LAUT, "id": id_, "room": raum, "rooms": [raum] if raum else [], "state": {"state": "idle", **zustand}}


def test_ziele_sind_nur_einzelne_erreichbare_lautsprecher_nie_gruppe_fernseher_oder_zuspieler():
    geraete = [
        box("k", "Küche"),
        box("g", "Wohnzimmer", is_group=True),
        box("tv", "Wohnzimmer", has_screen=True),
        {**box("weg", "Flur"), "available": False},
        {**box("radio", None), "commands": ["play_on", "play_radio"]},
    ]
    assert f.ziel_boxen(geraete) == {"Küche": ["k"]}


def test_eine_box_in_zwei_zimmern_zaehlt_in_jedem():
    assert f.ziel_boxen([{**box("b", "Küche"), "rooms": ["Küche", "Wohnzimmer"]}]) == {"Küche": ["b"], "Wohnzimmer": ["b"]}


def test_besetzt_sind_nur_boxen_auf_denen_etwas_spielt():
    geraete = [box("a", "Küche", state="playing"), box("b", "Flur", state="paused"), box("c", "Flur")]
    assert f.besetzte_boxen([{**g, "state": g["state"]} for g in geraete]) == frozenset({"a"})


@pytest.mark.parametrize(
    "traeger,spielt,belegung,erwartet",
    [
        ("ok", "playing", {"Küche": still(100)}, (True, "ok")),
        ("ok", "idle", {"Küche": still(100)}, (False, "spielt_nichts")),
        ("ok", "paused", {"Küche": still(100)}, (False, "spielt_nichts")),
        ("keiner", "playing", {"Küche": still(100)}, (False, "nicht_vom_hub")),
        ("mehrdeutig", "playing", {"Küche": still(100)}, (False, "mehrere_zuspieler")),
        ("ok", "playing", {}, (False, "kein_melder")),
    ],
)
def test_der_schalter_wird_nur_angeboten_wo_es_geht_und_sonst_mit_dem_grund(traeger, spielt, belegung, erwartet):
    geraet = box("k", "Küche", state=spielt)
    assert f.box_moeglich(geraet, traeger, belegung) == erwartet


def test_eine_box_ohne_zimmer_laesst_sich_nicht_der_bewegung_folgen():
    assert f.box_moeglich(box("k", None, state="playing"), "ok", {}) == (False, "kein_zimmer")


def test_ein_fernseher_oder_eine_gruppe_bekommt_nie_den_schalter():
    assert f.box_moeglich(box("g", "Küche", state="playing", is_group=True), "ok", {"Küche": AN})[1] == "nicht_vom_hub"
    assert f.box_moeglich(box("t", "Küche", state="playing", has_screen=True), "ok", {"Küche": AN})[1] == "nicht_vom_hub"


# ── Ruhezeit ───────────────────────────────────────────────────────────────

RUHE = {"Wohnzimmer": {"an": True, "von": "22:00", "bis": "07:00"}}
ZIEL = {**box("w", "Wohnzimmer"), "state": {"state": "idle", "volume": 30}}


def test_ruht_das_zielzimmer_wartet_die_musik_auf_die_ruhezeit():
    assert f.ruhezeit_grund(ZIEL, RUHE, 23 * 60, None) == "ruhezeit"


def test_ausserhalb_der_ruhezeit_und_ohne_nachtruhe_zieht_die_musik_um():
    assert f.ruhezeit_grund(ZIEL, RUHE, 12 * 60, None) is None


def test_die_ruhezeit_eines_anderen_zimmers_haelt_die_musik_nicht_auf():
    assert f.ruhezeit_grund(box("f", "Flur"), RUHE, 23 * 60, None) is None


def test_eine_unlesbare_ruhezeit_gilt_nie():
    kaputt = {"Wohnzimmer": {"an": True, "von": "spät", "bis": "früh"}}
    assert f.ruhezeit_grund(ZIEL, kaputt, 23 * 60, None) is None


NACHT = {"on": True, "from": "22:00", "to": "07:00", "max": 20}


def test_die_nachtruhe_haelt_eine_lautere_zielbox_auf_ihr_umzug_wuerde_den_deckel_umgehen():
    assert f.ruhezeit_grund(ZIEL, {}, 23 * 60, NACHT) == "nachtruhe"


def test_eine_zielbox_unter_dem_deckel_nimmt_die_musik_auch_nachts():
    leise = {**ZIEL, "state": {"state": "idle", "volume": 15}}
    assert f.ruhezeit_grund(leise, {}, 23 * 60, NACHT) is None


def test_eine_zielbox_genau_auf_dem_deckel_ist_leise_genug_und_eine_darueber_nicht():
    # Der Deckel ist die Obergrenze, nicht eine Marke darunter: 20 bei Deckel 20 darf, 21 nicht.
    auf = {**ZIEL, "state": {"state": "idle", "volume": 20}}
    darueber = {**ZIEL, "state": {"state": "idle", "volume": 21}}
    assert f.ruhezeit_grund(auf, {}, 23 * 60, NACHT) is None
    assert f.ruhezeit_grund(darueber, {}, 23 * 60, NACHT) == "nachtruhe"


def test_meldet_die_zielbox_keine_lautstaerke_gilt_der_deckel_vorsorglich():
    stumm = {**ZIEL, "state": {"state": "idle"}}
    assert f.ruhezeit_grund(stumm, {}, 23 * 60, NACHT) == "nachtruhe"


def test_ausserhalb_der_nachtruhe_haelt_der_deckel_nichts_auf():
    assert f.ruhezeit_grund(ZIEL, {}, 12 * 60, NACHT) is None


# ── Rechte des Kontos ──────────────────────────────────────────────────────


def konto(**mehr):
    from homepilot.core.users import Role, User

    felder = {"name": "X", "role": Role.RESIDENT, "token": "t"}
    felder.update(mehr)
    return User(**felder)


def test_ein_bewohner_darf_der_bewegung_folgen_lassen_ein_kind_ein_gast_und_das_probierkonto_nie():
    from homepilot.core.users import Role

    assert f.folgen_recht(konto())[0] is True
    assert f.folgen_recht(konto(role=Role.OWNER))[0] is True
    for nein in (konto(role=Role.KID), konto(role=Role.GUEST), konto(sandbox=True), konto(role=Role.OWNER, sandbox=True)):
        ja, satz = f.folgen_recht(nein)
        assert ja is False and satz


def test_ein_kind_und_das_probierkonto_hoeren_je_ihren_eigenen_satz_nicht_den_allgemeinen_des_kontos():
    # Beide fielen schon an ``konto_grund`` durch - mit dem allgemeinen «Das darf dieses Konto nicht.». Der Satz
    # für das Kind und der fürs Probierkonto sagen aber, warum (Erwachsene; Testmodus), und die Seite zeigt ihn.
    from homepilot.core.users import Role

    assert f.folgen_recht(konto(role=Role.KID)) == (False, f.SATZ_RECHT_KIND)
    assert f.folgen_recht(konto(sandbox=True)) == (False, f.SATZ_RECHT_PROBE)
    assert f.folgen_recht(konto(role=Role.GUEST)) == (False, f.SATZ_RECHT_KONTO)
    assert f.SATZ_RECHT_KIND != f.SATZ_RECHT_KONTO != f.SATZ_RECHT_PROBE


def test_das_konto_wird_bei_jedem_takt_neu_beurteilt_gesperrt_kind_gast_probe_oder_weg():
    from homepilot.core.users import Role

    assert f.konto_grund(None) == "konto"
    assert f.konto_grund(konto()) is None
    for user in (konto(role=Role.KID), konto(role=Role.GUEST), konto(sandbox=True)):
        assert f.konto_grund(user) == "konto"
