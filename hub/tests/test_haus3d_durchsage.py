"""Die Durchsage im 3D-Haus (Punkt 788): ``durchsage.js`` ohne Browser, und was an ihr hängt.

``tests/js/durchsage_harness.mjs`` lädt die echte Datei in node, gegen eine Attrappe der
Bühnenhilfe (``buehne.js``) und des Browsers, und prüft die reinen Rechnungen (Ziele, Vorschau
«Geht an: …», Sätze, Antworten des Hubs, Einstellung) und das Verhalten (was angefragt wird,
wann, und was nicht). Was das **nicht** misst: Layout, Fokus und Tastatur im echten Browser, das
Zusammenspiel mit dem Raumblatt von NeonPlan und Safari - das steht im Bericht der Stufe
(Messung im Chromium) und unter «Am Gerät zu prüfen» in ``docs/haus3d.md``. Die Hub-Seite
(Rechte, Ruhezeit, Senden) prüfen ``test_haus3ddurchsage.py`` und ``test_haus3d_durchsagerouten.py``.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

PAKET = Path(__file__).resolve().parents[1] / "homepilot" / "haus3d"
DOKU = Path(__file__).resolve().parents[2] / "docs"
HARNESS = Path(__file__).resolve().parent / "js" / "durchsage_harness.mjs"
DURCHSAGE = (PAKET / "durchsage.js").read_text(encoding="utf-8")
BRUECKE = (PAKET / "bruecke.js").read_text(encoding="utf-8")
BUEHNE = (PAKET / "buehne.js").read_text(encoding="utf-8")
SEITE = (PAKET / "seite.html").read_text(encoding="utf-8")

NODE = shutil.which("node")
braucht_node = pytest.mark.skipif(NODE is None, reason="node ist nicht installiert")


def szene(name: str) -> dict:
    lauf = subprocess.run(
        [NODE, str(HARNESS), str(PAKET / "durchsage.js"), name],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr
    return json.loads(lauf.stdout.strip().splitlines()[-1])


# ── Die Datei selbst ─────────────────────────────────────────────────────


@braucht_node
def test_durchsage_js_ist_gueltiges_javascript_und_ein_modul():
    lauf = subprocess.run([NODE, "--check", str(PAKET / "durchsage.js")], capture_output=True, text=True, check=False)
    assert lauf.returncode == 0, lauf.stderr


@braucht_node
def test_das_laden_der_datei_setzt_nichts_in_gang():
    """Die Brücke lädt jede Datei der Liste für jeden: Ohne ``start`` gibt es keinen
    Zeitgeber, keinen Hörer und keine Anfrage."""
    r = szene("laden_ohne_nebenwirkung")
    assert r["vorher"] == r["nachher"] == {"timeout": 0, "interval": 0, "frame": 0, "hoerer": 0}
    assert {"start", "ruhen", "weiter", "ende", "diagnose"} <= set(r["exporte"])


@braucht_node
def test_die_festen_zahlen_sind_die_zugesagten():
    assert szene("konstanten") == {
        "laut": [30, 50, 70, 90], "standard": 70, "schliesstNach": 5000, "wand": 60000,
        "maxText": 200, "key": "homepilot.haus3d.durchsage",
    }


def test_die_zahlen_der_seite_sind_die_des_hubs():
    """Die Seite zeigt die Stufen, die der Hub annimmt - dieselben Zahlen, nicht nur ähnliche."""
    from homepilot.core import haus3ddurchsage

    assert list(haus3ddurchsage.LAUTSTAERKEN) == [30, 50, 70, 90]
    assert haus3ddurchsage.STANDARD_LAUTSTAERKE == 70
    assert haus3ddurchsage.MAX_TEXT == 200


# ── Reine Rechnungen ─────────────────────────────────────────────────────


@braucht_node
def test_die_einstellung_dieses_geraets_ist_streng_und_vertraegt_muell():
    r = szene("einstellung")
    standard = {"lautstaerke": 70, "bleibt": False}
    assert r["leer"] == r["kaputt"] == r["liste"] == r["unmoeglich"] == standard
    assert r["fremd"] == {"lautstaerke": 50, "bleibt": True}
    assert r["schreiben"] == {"lautstaerke": 30, "bleibt": True}
    assert r["schreibenKaputt"] == standard


@braucht_node
def test_ein_kind_bekommt_nie_eine_lautere_stufe_als_der_hub_erlaubt():
    r = szene("lautstaerke")
    assert r["alle"] == [30, 50, 70, 90]
    assert r["kind"] == [30, 50, 70]
    assert r["ohneAngabe"] == []
    # 50 bleibt; 90 bei Höchstwert 70 wird 70; 12 gibt es nicht; 90 bei Höchstwert 50 wird 50.
    assert r["gewaehlt"] == [50, 70, 70, 50]


@braucht_node
def test_das_zimmer_kommt_aus_der_zuordnung_des_hubs_nie_aus_einem_namen():
    r = szene("raum_von_plan")
    assert (r["wohn"], r["keller"]) == ("Wohnzimmer", "Keller")
    for schluessel in ("unbekannt", "leer", "keinString", "ohneDaten", "ohneEtagen", "nurName", "raumAlsKennung"):
        assert r[schluessel] is None, schluessel


@braucht_node
def test_die_ziele_sind_nur_die_die_es_gibt():
    r = szene("ziele")
    assert [z["schluessel"] for z in r["imWohnzimmer"]] == ["raum", "alle", "etage:eg", "etage:ug", "belegt"]
    assert [z["text"] for z in r["imWohnzimmer"]] == ["Dieser Raum", "Alle Zimmer", "Erdgeschoss", "Untergeschoss", "Wo sich etwas bewegt"]
    # Ein Zimmer ohne Lautsprecher bietet «Dieser Raum» nicht an; die Etage «Dach» (nur ein Zimmer
    # ohne Lautsprecher) steht nie da; ohne Melder gibt es «Wo sich etwas bewegt» nicht.
    assert r["imFlurOhneBox"] == r["ohneRaum"] == ["alle", "etage:eg", "etage:ug", "belegt"]
    assert r["ohneMelder"] == ["raum", "alle", "etage:eg", "etage:ug"]
    assert r["ohneDaten"] == []
    # Fällt «Dieser Raum» weg (Zimmer ohne Lautsprecher, Zimmer ohne Zuordnung), gilt **kein** Ziel -
    # nie von selbst «Alle Zimmer»; ein ausdrücklich gewähltes «alle» bleibt.
    assert r["gueltig"] == ["raum", "", "raum", "belegt", "alle", "raum", "", "alle", ""]
    assert r["koerper"] == [
        {"art": "raeume", "raeume": ["Wohnzimmer"]}, None, {"art": "alle"}, {"art": "belegt"},
        {"art": "etage", "etage": "eg"}, None, None,
    ]


@braucht_node
def test_die_zeile_geht_an_sagt_vor_dem_senden_wer_drankommt_und_wer_ausfaellt():
    r = szene("vorschau")
    assert r["raum"]["boxen"] == ["Box Wohnzimmer"]
    assert r["raumRuhe"] == {"boxen": [], "uebersprungen": [{"raum": "Küche", "grund": "ruhe"}], "niemand": False}
    assert r["raumOhneBox"]["uebersprungen"] == [{"raum": "Flur", "grund": "keine_box"}]
    # «Alle Zimmer» nennt Zimmer ohne Lautsprecher nicht (sonst eine lange Liste von Lärm), ein Etagenziel schon.
    assert r["alle"]["boxen"] == ["Box Wohnzimmer", "Box Keller"]
    assert r["alle"]["uebersprungen"] == [{"raum": "Küche", "grund": "ruhe"}]
    assert {"raum": "Flur", "grund": "keine_box"} in r["etage"]["uebersprungen"]
    assert r["belegt"]["boxen"] == ["Box Wohnzimmer"]
    assert r["niemand"] == {"boxen": [], "uebersprungen": [{"raum": "", "grund": "niemand"}], "niemand": True}
    assert r["nurOhneBox"] == r["niemand"]
    assert r["ohneDaten"] == {"boxen": [], "uebersprungen": [], "niemand": False}
    assert r["keineWahl"] == {"boxen": [], "uebersprungen": [], "niemand": False, "keineWahl": True, "raum": "Flur"}
    assert r["keineWahlOhneRaum"]["keineWahl"] is True
    assert r["texte"]["keineWahl"] == "In Flur steht kein Lautsprecher - wähle ein Ziel."
    assert r["texte"]["keineWahlOhneRaum"] == "Tippe ein Zimmer im Haus an oder wähle ein Ziel."
    # Zimmerlose Lautsprecher: still, solange irgendwo Ruhezeit gilt; ohne Ruhezeit nicht.
    assert {"raum": "", "grund": "ruhe"} in r["alleMitZimmerlosen"]["uebersprungen"]
    assert r["alleMitZimmerlosenOhneRuhe"]["uebersprungen"] == []
    assert r["texte"]["raum"] == "Geht an: Box Wohnzimmer."
    assert r["texte"]["ruhe"] == "Geht an: niemanden. Fällt aus: Küche (Ruhezeit)."
    assert r["texte"]["alle"] == "Geht an: Box Wohnzimmer, Box Keller. Fällt aus: Küche (Ruhezeit)."
    assert r["texte"]["niemand"] == "Gerade hat sich nirgends etwas bewegt."
    assert r["texte"]["keiner"] == "Geht an: niemanden."
    assert r["texte"]["leer"] == ""
    assert r["uebersprungen"] == "Küche (Ruhezeit), Flur (kein Lautsprecher), niemand dort, X (neu)"


@braucht_node
def test_die_saetze_stehen_je_einmal_in_der_ersten_gruppe_in_der_sie_vorkommen():
    r = szene("saetze")
    assert r["imRaum"] == [
        {"titel": "Für Wohnzimmer", "saetze": ["Der Film beginnt.", "essen ist fertig!"]},
        {"titel": "Meine Sätze", "saetze": ["Kommt bitte."]},
        {"titel": "Fertige Sätze", "saetze": ["Gute Nacht!"]},
    ]
    # Die Sätze eines Zimmers zählen nur, wenn dieses Zimmer das Ziel ist.
    assert [g["titel"] for g in r["ohneRaumWahl"]] == ["Meine Sätze", "Fertige Sätze"]
    # Ein Kind hat vom Hub nur die fertigen: eine Gruppe, ohne «Meine».
    assert r["kind"] == [{"titel": "Sätze", "saetze": ["Essen ist fertig!"]}]
    assert r["nurMeine"] == [{"titel": "Sätze", "saetze": ["A"]}]
    assert r["leer"] == []


@braucht_node
def test_eigene_saetze_aus_dem_feld_sind_gekuerzt_ohne_doppelte_und_hoechstens_acht():
    r = szene("saetze")
    aus = r["ausFeld"]
    assert aus[:2] == ["Eins", "Zwei drei"]
    assert len(aus) == 8 and all(len(s) <= 200 for s in aus)
    assert r["uhrzeit"] == [True, False, False, False, False]


@braucht_node
def test_jede_antwort_des_hubs_wird_zu_einem_ehrlichen_satz():
    r = szene("rueckmeldung")
    assert r["ok"] == {"text": "Gesendet an Wohnzimmer.", "art": "ok", "hilfe": None}
    assert r["okMitAusfall"]["art"] == "warn"
    assert "Übersprungen: Küche (Ruhezeit)" in r["okMitAusfall"]["text"]
    assert "Nicht erreicht: Box Keller (Zeit überschritten)" in r["okMitAusfall"]["text"]
    assert r["test"]["text"] == "Testmodus: Es wurde nichts gesprochen."
    assert r["keineGegangen"]["art"] == "fehler"
    # Ruhezeit: der Satz des Hubs, ohne doppeltes «Küche (Ruhezeit)» dahinter, und der Weg «Trotzdem senden».
    assert r["ruhe"] == {"text": "In den Zimmern ist gerade Ruhezeit.", "art": "warn", "hilfe": "uebergehen"}
    assert r["niemand"] == {"text": "Gerade hat sich nirgends etwas bewegt.", "art": "warn", "hilfe": "alle"}
    assert r["keineStimme"]["text"].startswith("Für eigene Sätze braucht der Hub eine lokale Stimme")
    assert r["recht"]["text"] == "Dafür fehlt die Berechtigung."
    assert r["unlesbar"]["art"] == r["netzfehlerAehnlich"]["art"] == "fehler"


@braucht_node
def test_der_verlauf_zeigt_nur_ziel_und_zeit_nie_einen_text():
    r = szene("verlauf_ohne_text")
    assert r["zeile"] == "Gesendet an Wohnzimmer um 22:13"
    assert "GEHEIM" not in json.dumps(r)
    assert r["ohneZiel"] == "Gesendet an die Lautsprecher um 22:13"
    assert r["uhrzeitKaputt"] == ""


# ── Verhalten ────────────────────────────────────────────────────────────


@braucht_node
def test_nach_dem_start_gibt_es_im_leerlauf_keine_anfrage_keinen_zeitgeber_keinen_beobachter():
    """Entscheid: kein Zeitgeber im Leerlauf. Gefragt wird beim Öffnen und nach dem Senden."""
    r = szene("start_ohne_anfrage_und_ohne_zeitgeber")
    assert r["anfragen"] == 0 and r["uhren"] == 0 and r["takte"] == [] and r["beobachter"] == 0
    assert r["blattDa"] is False
    assert r["knopf"] == "Durchsage" and r["knopfId"] == "durchsage"
    assert r["ebenen"] == ["durchsage"] and r["gruppen"] == ["durchsage"]
    assert r["gelesen"] == "homepilot.haus3d.durchsage"
    assert r["diag"]["zaehler"] == {"anfragen": 0, "gesendet": 0, "zeichnungen": 0}


@braucht_node
def test_der_dock_knopf_oeffnet_das_blatt_und_ein_zweiter_tipp_raeumt_alles_weg():
    r = szene("knopf_oeffnet_und_schliesst")
    offen, zu = r["offen"], r["zu"]
    assert offen["blattDa"] and offen["rolle"] == "dialog"
    assert offen["anfragen"] == ["durchsage"]
    assert offen["beobachter"] == 1 and offen["knopfAktiv"] == [True] and offen["gruppeGeoeffnet"] == ["durchsage"]
    # Deckend und über dem Raumblatt, unter den Meldungen der Brücke (900) und ihrer Frage (1100).
    assert "z-index:800" in offen["stil"] and "position:fixed" in offen["stil"]
    assert "background:rgb(14,21,38)" in offen["stil"]
    assert (offen["links"], offen["breite"]) == ("174px", "340px")
    assert zu["blattDa"] is False and zu["beobachter"] == 0 and zu["offeneUhren"] == 0
    assert zu["diag"]["hatDaten"] is False and zu["knopfAktiv"] == [True, False]
    # Nur der Hörer für das Ereignis bleibt; der für die Fenstergrösse ist weg.
    assert zu["fenster"] == 1


@braucht_node
def test_auf_dem_telefon_liegt_das_blatt_als_bodenblatt_unten():
    r = szene("blatt_auf_dem_telefon_liegt_unten")
    assert r == {"links": "8px", "rechts": "8px", "unten": "8px", "oben": "auto", "breite": "auto"}


@braucht_node
def test_das_blatt_zeigt_zimmer_ziele_saetze_lautstaerke_und_die_zeile_geht_an():
    r = szene("zeigt_zimmer_und_ziele")
    texte = r["texte"]
    assert texte[0] == "Durchsage · Wohnzimmer"
    for noetig in ("Dieser Raum", "Alle Zimmer", "Erdgeschoss", "Wo sich etwas bewegt", "Geht an: Box Wohnzimmer.", "Gute Nacht!", "Lautstärke", "70"):
        assert noetig in texte, noetig
    assert (r["wahl"], r["raum"]) == ("raum", "Wohnzimmer")


@braucht_node
def test_ein_zimmer_ohne_lautsprecher_bietet_dieser_raum_nicht_an_und_waehlt_nicht_alle_zimmer_vor():
    r = szene("ein_zimmer_ohne_box_bietet_dieser_raum_nicht_an")
    # Kein Ziel vorgewählt, die Sätze gesperrt: «Zimmer antippen, Satz antippen» darf nie ins ganze Haus gehen.
    assert r == {"wahl": "", "hatDieserRaum": False, "hatAlle": True, "gesperrt": True}


@braucht_node
def test_ein_tipp_auf_einen_satz_sendet_ihn_ans_gewaehlte_zimmer_mit_lautstaerke_siebzig():
    r = szene("satz_senden_geht_an_den_hub")
    assert r["posts"] == [
        {"pfad": "durchsage", "inhalt": {"text": "Gute Nacht!", "ziel": {"art": "raeume", "raeume": ["Wohnzimmer"]}, "lautstaerke": 70}, "frist": 30000}
    ]
    assert r["meldung"] == ["Gesendet an Wohnzimmer."]
    assert r["gesendet"] == 1


@braucht_node
def test_das_blatt_schliesst_fuenf_sekunden_nach_dem_senden():
    r = szene("das_blatt_schliesst_fuenf_sekunden_nach_dem_senden")
    assert r == {"geplant": 1, "vorher": True, "nachher": False}


@braucht_node
def test_wer_ins_blatt_tippt_haelt_es_offen():
    r = szene("eine_beruehrung_haelt_das_blatt_offen")
    assert r == {"vorher": 1, "nachher": 0}


@braucht_node
def test_blatt_bleibt_offen_nur_wenn_gewaehlt_und_nie_auf_einem_wandgeraet():
    r = szene("bleibt_offen_wenn_gewaehlt_aber_nie_auf_dem_wandgeraet")
    # Gewählt «bleibt offen»: keine Planung zum Schliessen. Auf dem Wandgerät gilt die Wahl nicht:
    # Es schliesst trotzdem (5 s) und räumt nach 60 s ohne Berührung selbst auf.
    assert r["normal"] == {"planung": 0, "leerlauf": 0}
    assert r["wand"] == {"planung": 1, "leerlauf": 1}


@braucht_node
def test_ein_wandgeraet_raeumt_das_blatt_nach_einer_minute_ohne_beruehrung_weg():
    r = szene("wandgeraet_schliesst_nach_leerlauf")
    assert r == {"geplant": 1, "offenVorher": True, "offenNachher": False}


@braucht_node
def test_wo_sich_nichts_bewegt_wird_nichts_gesendet_und_alle_nur_auf_ausdruecklichen_tipp():
    """Entscheid (d): kein stiller Rückfall auf «alle»; der Knopf «An alle senden?» fragt."""
    r = szene("niemand_bewegt_bietet_an_alle_zu_senden")
    assert r["erster"] == [{"art": "belegt"}]
    assert r["hatKnopf"] is True
    assert r["alle"] == [{"art": "belegt"}, {"art": "alle"}]


@braucht_node
def test_trotzdem_senden_gibt_es_nur_fuer_wen_der_hub_es_erlaubt():
    r = szene("ruhezeit_bietet_trotzdem_senden_nur_wer_es_darf")
    assert r["darf"]["knopf"] is True
    assert r["darf"]["zweiter"] == {"text": "Gute Nacht!", "ziel": {"art": "raeume", "raeume": ["Küche"]}, "lautstaerke": 70, "ruhe_uebergehen": True}
    # Ohne Recht bietet die Seite den Knopf nicht an: Der Hub antwortete mit 403, und die Brücke
    # liest 403 hausweit als «Zutritt prüfen».
    assert r["darfNicht"]["knopf"] is False
    assert any("Ruhezeit" in t for t in r["darfNicht"]["texte"])


@braucht_node
def test_wer_nicht_senden_darf_sieht_keine_saetze_und_kein_zahnrad():
    r = szene("ohne_senderecht_gibt_es_keine_saetze")
    assert r["satzKnoepfe"] == 0 and r["zahnrad"] is False
    assert "Durchsagen machen die Erwachsenen im Haus." in r["texte"]


@braucht_node
def test_ein_eigener_satz_geht_nur_mit_lokaler_stimme_und_nie_fuer_ein_kind():
    r = szene("freitext_nur_mit_lokaler_stimme")
    assert r["mit"] == {"feld": True, "hinweis": False}
    assert r["ohne"] == {"feld": False, "hinweis": True}
    assert r["kind"] == {"feld": False}


@braucht_node
def test_ein_eigener_satz_wird_bereinigt_gesendet_und_das_feld_geleert():
    r = szene("freitext_senden_und_feld_leeren")
    assert r["post"] == [{"text": "Pizza ist da", "ziel": {"art": "raeume", "raeume": ["Wohnzimmer"]}, "lautstaerke": 70}]
    assert r["leer"] == ""


@braucht_node
def test_die_lautstaerke_wird_gemerkt_und_beim_kind_gedeckelt():
    r = szene("lautstaerke_wird_gemerkt_und_vom_kind_gedeckelt")
    assert r["gemerkt"] == [["homepilot.haus3d.durchsage", {"lautstaerke": 30, "bleibt": False}]]
    assert r["gesendet"] == [30]
    assert r["kindStufen"] == ["30", "50", "70"] and r["kindLaut"] == 70
    assert szene("standardlautstaerke_ist_siebzig") == {"laut": [70]}


@braucht_node
def test_waehrend_eine_durchsage_laeuft_geht_kein_zweiter_tipp_hinaus():
    r = szene("doppeltes_senden_waehrend_es_laeuft_gibt_es_nicht")
    assert r == {"posts": 1, "sendet": True}


@braucht_node
def test_ohne_gewaehltes_zimmer_sendet_ein_satz_nirgends_hin_erst_alle_zimmer_gewaehlt_sendet_ins_haus():
    r = szene("ohne_zimmer_im_haus_geht_nichts_an_ein_leeres_ziel")
    assert r == {
        "wahl": "", "gesperrt": True, "zielOhneWahl": [], "gesperrtNachWahl": False, "ziel": [{"art": "alle"}],
    }


@braucht_node
def test_jedes_oeffnen_beginnt_beim_zimmer_und_nicht_bei_einem_frueher_gewaehlten_alle_zimmer():
    r = szene("geoeffnet_beginnt_beim_zimmer_nie_bei_einer_alten_wahl")
    assert r == {"gewaehlt": "alle", "neu": ""}


@braucht_node
def test_das_ereignis_fuer_die_lautsprecher_oeffnet_das_blatt_fuer_ein_zimmer_des_hubs():
    """Der Vertrag für Stufe 6: ``homepilot:durchsage-oeffnen`` mit ``{ raum }``."""
    r = szene("ereignis_oeffnet_das_blatt_fuer_ein_zimmer")
    assert r == {"hoerer": ["homepilot:durchsage-oeffnen"], "offen": True, "raum": "Küche", "wahl": "raum"}


@braucht_node
def test_im_verborgenen_haus_oeffnet_das_ereignis_nichts_und_fragt_nichts():
    assert szene("ereignis_im_verborgenen_haus_tut_nichts") == {"offen": False, "anfragen": 0, "blattDa": False}


@braucht_node
def test_der_wechsel_in_den_editor_schliesst_das_blatt_und_es_oeffnet_sich_nicht_von_selbst_wieder():
    r = szene("editor_wechsel_schliesst_das_blatt")
    assert r == {"geplant": 1, "vorher": True, "nachher": False, "offen": False, "zurueck": False}


@braucht_node
def test_ruhen_weiter_und_ende_raeumen_blatt_hoerer_knopf_ebene_und_gruppe_ab():
    r = szene("ruhen_schliesst_und_baut_den_hoerer_ab")
    assert r["ruhend"] == {"offen": False, "blattDa": False, "hoerer": 0, "nachTipp": {"offen": False, "neueAnfragen": 0}}
    assert r["weiter"] == {"hoerer": 1}
    assert r["ende"] == {"hoerer": 0, "knopfEntfernt": 1, "ebeneAbgemeldet": 1, "gruppeAbgemeldet": 1}


@braucht_node
def test_das_blatt_folgt_dem_zimmer_das_im_haus_gewaehlt_wird():
    r = szene("raumwechsel_im_haus_folgt_das_blatt")
    assert (r["eins"], r["zwei"], r["drei"]) == ("Wohnzimmer", "Keller", None)
    assert r["kopf"] == "Durchsage"


@braucht_node
def test_die_ruhezeit_je_zimmer_wird_geprueft_und_gespeichert():
    r = szene("einrichten_ruhezeit_speichern")
    assert r["ansicht"] == "einrichten"
    assert r["posts"] == [{"raum": "Wohnzimmer", "an": False, "von": "21:30", "bis": "06:45"}]
    # Von = bis ist keine Ruhezeit: Nichts geht an den Hub.
    assert r["gleicheZeit"] == 0


@braucht_node
def test_das_zahnrad_zeigt_nur_was_die_person_einrichten_darf():
    r = szene("einrichten_zeigt_nur_was_die_person_darf")
    assert r["keinRecht"] == {"zahnrad": False}
    assert "Ruhezeit je Zimmer" in r["nurRuhe"]["texte"] and "Kinder" not in r["nurRuhe"]["texte"]
    assert "Kinder" in r["nurKinder"]["texte"] and "Ruhezeit je Zimmer" not in r["nurKinder"]["texte"]
    assert "Eigene Sätze je Zimmer" in r["nurSaetze"]["texte"] and "Ruhezeit je Zimmer" not in r["nurSaetze"]["texte"]


@braucht_node
def test_der_kinderschalter_geht_als_ein_wert_an_den_hub():
    r = szene("kinderschalter_geht_an_den_hub")
    assert r["posts"] == [{"kinder": True}]


@braucht_node
def test_den_verlauf_loescht_ein_tipp_und_die_antwort_leert_die_anzeige():
    r = szene("verlauf_loeschen")
    assert r["posts"] == [{}] and r["danach"] is True


@braucht_node
def test_eigene_saetze_je_zimmer_gehen_bereinigt_ans_zimmer_des_blatts():
    r = szene("saetze_je_zimmer_speichern")
    assert r["vorbelegt"] == "Der Film beginnt.\nessen ist fertig!"
    assert r["posts"] == [{"raum": "Wohnzimmer", "saetze": ["Eins", "zwei"]}]


@braucht_node
def test_die_seite_fragt_nur_die_eigenen_pfade_und_nie_mit_token_in_der_adresse():
    r = szene("nur_der_eigene_pfad_und_kein_token_in_der_adresse")
    assert r == {"pfade": ["durchsage", "durchsage/verlauf"], "mitToken": 0}


@braucht_node
def test_was_im_feld_stand_bleibt_nach_dem_schliessen_nirgends_stehen():
    """Der Verlauf hat keinen Text, und die Seite behält auch keinen: nicht im Blatt, nicht im Speicher."""
    r = szene("nach_dem_schliessen_bleibt_nichts_vom_text")
    assert r == {"feld": "", "speicher": False}


@braucht_node
def test_ein_netzfehler_beim_senden_wird_gemeldet_und_haengt_nichts_auf():
    r = szene("hubfehler_wird_ehrlich_gemeldet")
    assert "Der Hub antwortet nicht - es wurde nichts gesendet." in r["meldung"] and r["sendet"] is False


@braucht_node
def test_ohne_antwort_beim_oeffnen_steht_ein_satz_im_blatt_statt_einer_leeren_flaeche():
    r = szene("ohne_antwort_beim_oeffnen_steht_ein_satz_da")
    assert "Der Hub antwortet gerade nicht." in r["texte"] and r["hatDaten"] is False


@braucht_node
def test_die_beschriftungen_tragen_eigene_namen_und_nie_den_einer_bezahl_erweiterung():
    r = szene("bei_jeder_beschriftung_sind_nur_eigene_namen")
    assert r["knopfName"] == "Durchsage"
    text = "\n".join(r["alles"])
    for verboten in ("Durchsagen-Modul", "Durchsagen Modul", "Kamera-Cockpit", "Klang & Kino", "Wetter draussen", "Bildschirme live"):
        assert verboten not in text
    assert "Durchsagen" not in r["alles"]


# ── Die Datei im Paket ───────────────────────────────────────────────────


def test_die_bruecke_laedt_die_durchsage_ueber_ihre_feste_liste_und_der_hub_liefert_sie_aus():
    assert "['durchsage.js', () => import('./durchsage.js')]" in BRUECKE
    from homepilot.api.routes import haus3d

    assert "durchsage.js" in haus3d.EIGENE_SKRIPTE


def test_der_speicherschluessel_steht_in_der_festen_liste_und_in_der_doku():
    assert "'homepilot.haus3d.durchsage'" in BUEHNE
    assert "homepilot.haus3d.durchsage" in (DOKU / "einstellungen.md").read_text(encoding="utf-8")
    assert "durchsageRaeume" in (DOKU / "einstellungen.md").read_text(encoding="utf-8")


def test_die_seite_laedt_die_durchsage_nicht_selbst_und_die_csp_bleibt_wie_sie_war():
    """Die Datei kommt über die Liste der Brücke, nicht über ein eigenes ``<script>``; und die
    Content-Security-Policy hat dafür nichts bekommen (kein ``media-src``, keine fremde Adresse)."""
    assert "durchsage" not in SEITE.lower()
    from homepilot.api.routes import haus3d

    csp = haus3d.csp("192.168.1.5:8000")
    assert "media-src" not in csp and "durchsage" not in csp.lower()
    assert "img-src 'self' data: blob:" in csp and "default-src 'self'" in csp
    assert not re.search(r"https?://(?!192\.168\.1\.5)", csp)


def test_die_durchsage_benutzt_nur_den_weg_der_bruecke_und_nichts_von_den_gesperrten_namen():
    for verboten in ("fetch(", "XMLHttpRequest", "WebSocket", "EventSource", "sendBeacon", "innerHTML", "outerHTML", "insertAdjacentHTML", "eval(", "new Function", "document.write", "localStorage", "?token", "token="):
        assert verboten not in DURCHSAGE, verboten
    for gesperrt in ("setWeather", "setScreens", "setSound", "lookThrough", "setAnchors", "camera-look", "camera-wall", "frame_source", "pictures", "packs/", "license/"):
        assert gesperrt not in DURCHSAGE, gesperrt
    # Anfragen nur über ``anfrage`` aus der Bühnenhilfe; die Pfade sind relativ zu /api/haus3d/.
    pfade = set(re.findall(r"frage\('([^']+)'", DURCHSAGE))
    assert pfade == {"durchsage", "durchsage/ruhe", "durchsage/saetze", "durchsage/einstellung", "durchsage/verlauf"}
    assert "import { anmelden, anfrage, dockKnopf, fensterGruppe, lesen, sichtbar, speichern } from './buehne.js';" in DURCHSAGE


def test_die_durchsage_hat_keinen_eigenen_zeitgeber_im_leerlauf_und_keine_eigene_schleife():
    """Der gemeinsame Taktgeber und die Schleife gehören der Bühnenhilfe. Hier gibt es einen
    einzigen ``setInterval``-freien Weg: Zeitgeber (``setTimeout``) nur für das Schliessen und das
    Entprellen des Beobachters, beide nur bei offenem Blatt."""
    assert "setInterval" not in DURCHSAGE and "requestAnimationFrame" not in DURCHSAGE
    assert "takt(" not in DURCHSAGE.replace("takt(name", "")


def test_das_blatt_liegt_an_body_unter_den_meldungen_der_bruecke():
    assert "document.body.append(blatt)" in DURCHSAGE
    assert "z-index:800" in DURCHSAGE
    meldungen = re.search(r"#meldungen[^{]*\{[^}]*z-index:\s*(\d+)", (PAKET / "bruecke.css").read_text(encoding="utf-8"))
    assert meldungen and int(meldungen.group(1)) > 800


# ── Nachbesserung der zweiten Prüfung: Lage, gesperrte Sätze, Kind ohne Zimmer ──


@braucht_node
def test_das_blatt_liegt_unter_den_chips_und_ueber_dem_dock_auch_mit_der_einstellungsleiste_von_neonplan():
    """Früher: Chips plus fester Zuschlag von 62 pt. Bei offener Einstellungsleiste (Chips 85 pt tiefer) deckte
    das Blatt «Obergeschoss», «Erdgeschoss» und «Küche» (1180 × 820)."""
    r = szene("blatt_lage")
    assert r["min"] == 200
    assert r["gross"] == {"von": 121, "bis": 762}
    assert r["grossMitLeiste"] == {"von": 206, "bis": 762}, "Die Einstellungsleiste schiebt die Chips, das Blatt folgt"
    assert r["niedrig"] == {"von": 121, "bis": 500}, "10 pt über dem Dock (1024 × 600)"
    assert r["telefonQuer"]["bis"] == 328 and r["telefonQuer"]["von"] == 121
    # Zu wenig Platz: nach oben über die Chips, nie über den Dock (die gemessene Grenze von 700 × 350).
    assert r["winzig"] == {"von": 112, "bis": 312}
    assert r["ohneDock"] == {"von": 121, "bis": 750}
    assert r["eng"]["von"] == 8 and r["eng"]["bis"] - r["eng"]["von"] >= 120


@braucht_node
def test_das_blatt_beginnt_direkt_unter_der_buehne_nicht_62_pt_tiefer():
    """Die Bühne beginnt unter dem Chip-Streifen von NeonPlan; das Blatt liegt 8 pt darunter. Der feste Zuschlag von
    62 pt (Chips plus 62) deckte bei offener Einstellungsleiste die Chips zu."""
    assert szene("blatt_im_fenster") == {"top": "8px", "left": "174px", "width": "340px", "maxHeight": "742px"}


@braucht_node
def test_ohne_lokale_stimme_sind_zimmer_und_persoenliche_saetze_grau_mit_grund_und_senden_nichts():
    """Gemessen: Sie standen als gewöhnliche Knöpfe da und endeten in 409 ``keine_stimme``."""
    r = szene("saetze_ohne_stimme")
    assert r["meine"]["gesperrt"] is True and r["zimmer"]["gesperrt"] is True
    assert "lokalen Stimme" in r["meine"]["titel"]
    assert r["fest"]["gesperrt"] is False, "Die fertigen Sätze gehen auch ohne Stimme"
    assert r["hinweis"] == 2, "Der Hinweis steht unter jeder Gruppe mit einem grauen Satz"
    assert r["eigener"] == 1, "Der Hinweis beim eigenen Satz sagt nicht mehr «Die Sätze oben gehen weiter»"
    assert r["postsNachGesperrtemTipp"] == 0
    assert r["postsNachFestemTipp"] == 1
    assert r["pur"] == {"treffer": True, "fest": False, "leer": False, "ohneDaten": False, "keineListe": False}


@braucht_node
def test_mit_stimme_ist_kein_satz_grau():
    assert szene("mit_stimme_ist_nichts_grau") == {"grau": 0, "kommt": False}


@braucht_node
def test_ein_kind_ohne_zimmer_liest_den_satz_des_hubs_sonst_gilt_der_allgemeine():
    r = szene("kind_ohne_zimmer_bekommt_den_satz_des_hubs")
    assert "Dir ist noch kein Zimmer zugeteilt." in r["mit"] and "Durchsagen machen die Erwachsenen im Haus." not in r["mit"]
    assert "Durchsagen machen die Erwachsenen im Haus." in r["ohne"]


def test_die_seite_kennt_die_felder_die_der_hub_fuer_die_sperre_schickt():
    """Seite und Hub benennen dasselbe Feld gleich: Ein umbenanntes Feld liesse alle Sätze wieder anklickbar."""
    assert "saetze_gesperrt" in DURCHSAGE
    assert "saetze_gesperrt" in (PAKET.parent / "api" / "routes" / "haus3ddurchsage.py").read_text(encoding="utf-8")
    assert "daten.hinweis" in DURCHSAGE
    assert '"hinweis"' in (PAKET.parent / "api" / "routes" / "haus3ddurchsage.py").read_text(encoding="utf-8")
