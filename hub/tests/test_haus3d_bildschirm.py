"""Das Bildschirmbild im 3D-Haus (Punkt 787): ``bildschirm.js`` ohne Browser, und was an ihr hängt.

``tests/js/bildschirm_harness.mjs`` lädt die echte Datei in node, gegen eine Attrappe der
Bühnenhilfe (``buehne.js``), und prüft die reinen Rechnungen (Bildfläche je Möbelart,
Abbildung, Vorderseite, Urteile, Antwort des Hubs, Zeichnen, Regeln) und das Verhalten (was
angefragt wird, wann, und was nicht). Was das **nicht** misst: das Zeichnen auf einer echten
Bühne, die Strahlenprobe gegen die echte Szene, Layout und Safari - das steht im Bericht der
Stufe (Messung im Chromium) und unter «Am Gerät zu prüfen» in ``docs/haus3d.md``. Die
Hub-Seite (Übersetzung, Routen, Rechte) prüfen ``test_haus3dbildschirm.py`` und
``test_haus3d_bildschirmrouten.py``.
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
HARNESS = Path(__file__).resolve().parent / "js" / "bildschirm_harness.mjs"
BILDSCHIRM = (PAKET / "bildschirm.js").read_text(encoding="utf-8")
BRUECKE = (PAKET / "bruecke.js").read_text(encoding="utf-8")
BUEHNE = (PAKET / "buehne.js").read_text(encoding="utf-8")
BUENDEL = (PAKET / "neonplan" / "neonplan3d-3d.js").read_text(encoding="utf-8")
ROUTEN = (PAKET.parent / "api" / "routes" / "haus3d.py").read_text(encoding="utf-8")

NODE = shutil.which("node")
braucht_node = pytest.mark.skipif(NODE is None, reason="node ist nicht installiert")


def szene(name: str) -> dict:
    lauf = subprocess.run(
        [NODE, str(HARNESS), str(PAKET / "bildschirm.js"), name],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr
    return json.loads(lauf.stdout.strip().splitlines()[-1])


@braucht_node
def test_bildschirm_js_ist_gueltiges_javascript_und_ein_modul():
    lauf = subprocess.run([NODE, "--check", str(PAKET / "bildschirm.js")], capture_output=True, text=True, check=False)
    assert lauf.returncode == 0, lauf.stderr


@braucht_node
def test_das_laden_der_datei_setzt_nichts_in_gang():
    """Die Brücke lädt jede Datei der Liste für jeden: Ohne ``start`` gibt es keinen
    Zeitgeber, keinen Bildabruf und keinen Hörer."""
    r = szene("laden_ohne_nebenwirkung")
    assert r["vorher"] == r["nachher"] == {"timeout": 0, "interval": 0, "frame": 0, "hoerer": 0}
    assert {"start", "ruhen", "weiter", "ende", "diagnose"} <= set(r["exporte"])


@braucht_node
def test_die_festen_zahlen_sind_die_zugesagten_und_nicht_nur_dieselben_wie_im_code():
    r = szene("konstanten")
    assert r == {
        "abfrageMs": 5000, "bildMs": 5000, "blattMs": 3000, "breiteBild": 320, "breiteBlatt": 640,
        "leerlaufMs": 180000, "maxGleichzeitig": 4, "maxBildschirme": 40, "sprungPx": 8, "ruheMs": 150,
        "fruehAbstandMs": 1500, "flaecheB": 320, "spalten": 7, "zeilen": 5, "toleranzM": 0.15,
        "verdecktAnteil": 0.15, "maxText": 24, "maxRegeln": 6,
        "speicherKey": "homepilot.haus3d.bildschirme", "arten": ["tv_wall", "tv_board", "desk"],
        "alterMaxMs": 30000, "spielraumMs": 250, "maxAuswahl": 200,
        "symbole": ["ausruf", "haken", "kreuz", "tuer", "tropfen", "person"],
    }


@braucht_node
def test_die_breiten_der_bilder_sind_stufen_der_bildablage():
    """Die Seite bittet nur um Breiten, die der Hub kennt (Stufe 3: dieselbe Bildablage)."""
    from homepilot.core import haus3dbild

    r = szene("konstanten")
    stufen = getattr(haus3dbild, "BREITEN", None) or getattr(haus3dbild, "STUFEN", None)
    assert stufen is not None, "die Breitenstufen der Bildablage heissen anders - Test nachführen"
    assert r["breiteBild"] in stufen and r["breiteBlatt"] in stufen


@braucht_node
def test_gespeicherte_einstellungen_werden_geprueft_und_nie_geworfen():
    r = szene("einstellung_und_standard")
    assert r["leer"] == r["kaputt"] == r["liste"] == r["keinBoolean"] == {"an": None}
    assert r["fremd"] == {"an": True} and r["aus"] == {"an": False}
    assert r["farben"] == ["#aabbcc", None, None, None, None]


@braucht_node
def test_auf_einem_geteilten_tablet_ist_standardmaessig_alles_aus_sonst_alles_an():
    r = szene("einstellung_und_standard")
    assert r["standardNormal"] is True and r["standardOhne"] is True
    assert r["standardGeteilt"] is False
    # Ein gewählter Schalter gilt vor dem Standard, in beide Richtungen.
    assert r["gewaehltGiltVorStandard"] == [True, False, True, False]


# ── Die Bildfläche je Möbelart: feste Zahlen aus der Messung ────────────────


@braucht_node
def test_die_bildflaeche_je_moebelart_hat_die_gemessenen_masse():
    """Die Zahlen stammen aus NeonPlan 4.1.2 (Pixelprobe in docs/haus3d.md); ändert sich eine,
    liegt das Bild neben dem Leuchten."""
    r = szene("flaeche_je_moebelart")
    assert r["wand"] == {
        "lokal": {"x0": -0.58, "x1": 0.58, "y0": 0.97, "y1": 1.63, "z": 0.053},
        "masse": {"breite": 1.16, "hoehe": 0.66}, "elementHoehe": 182,
    }
    assert r["brett"] == {
        "lokal": {"x0": -0.54, "x1": 0.54, "y0": 1.02, "y1": 1.6072, "z": -0.035},
        "masse": {"breite": 1.08, "hoehe": 0.5872}, "elementHoehe": 174,
    }
    assert r["pult"] == {
        "lokal": {"x0": -0.28, "x1": 0.28, "y0": 0.85, "y1": 1.15, "z": -0.235},
        "masse": {"breite": 0.56, "hoehe": 0.3}, "elementHoehe": 171,
    }


@braucht_node
def test_ein_sehr_breiter_fernseher_auf_dem_brett_bleibt_bei_1_komma_45_m_gedeckelt():
    r = szene("flaeche_je_moebelart")
    assert r["brettGedeckelt"] == {"breite": 1.41, "hoehe": 0.772}


@braucht_node
def test_ohne_brauchbare_zahlen_oder_mit_anderer_art_gibt_es_keine_flaeche():
    r = szene("flaeche_je_moebelart")
    assert r["unbrauchbar"] == [None, None, None, None, None]
    assert r["elementHoeheOhneMasse"] == 180
    assert r["elementHoeheGeklemmt"] == [640, 40]


@braucht_node
def test_die_ecken_liegen_mit_der_ist_hoehe_der_etage_und_der_drehung_im_raum():
    r = szene("ecken_im_raum")
    assert r["wand"] == [[2.42, 1.63, 0.153], [3.58, 1.63, 0.153], [3.58, 0.97, 0.153], [2.42, 0.97, 0.153]]
    # Eine Etage höher: dieselben Ecken um die Höhe der Etage nach oben.
    assert [e[1] for e in r["wandObergeschoss"]] == [4.23, 4.23, 3.57, 3.57]
    # Um 90 Grad gedreht schaut die Fläche nach -x/+x statt +z: x = X - lz*sin(r).
    assert {e[0] for e in r["wandGedreht90"]} == {2.947}
    # Der Schreibtisch dreht sich um 180 Grad: links und rechts tauschen, die Fläche liegt hinter der Mitte.
    assert r["pult180"][0][0] > r["pult180"][1][0] and r["pult180"][0][2] == pytest.approx(3.435)
    assert r["ohneBasis"] is None and r["ohneLage"] is None
    assert r["mitte"]["x"] == pytest.approx(3.0) and r["mitte"]["y"] == pytest.approx(1.3)
    assert r["obenLinks"]["x"] == pytest.approx(2.42) and r["obenLinks"]["y"] == pytest.approx(1.63)


@braucht_node
def test_die_abbildung_trifft_die_vier_ecken_auf_weniger_als_fuenf_hundertstel_pixel():
    r = szene("abbildung")
    assert r["matrix"] == 16
    assert r["maxAbweichung"] < 0.05
    assert r["rechteck"] == [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 10, 20, 0, 1]
    assert r["text"] is True


@braucht_node
def test_ein_entartetes_viereck_bildet_nichts_ab():
    r = szene("abbildung")
    # Vier gleiche Punkte, eine Gerade, zu wenige oder nicht endliche Ecken, Breite null.
    assert r["entartet"] == [None, None, None, None, None]
    assert r["matrixTextEntartet"] is None


@braucht_node
def test_vorderseite_ist_die_positive_flaeche_in_bildschirmkoordinaten():
    r = szene("vorderseite_bild_sprung")
    assert r["vorn"] is True and r["hinten"] is False and r["flach"] is False


@braucht_node
def test_im_bild_ist_was_zumindest_zum_teil_im_fenster_liegt():
    r = szene("vorderseite_bild_sprung")
    assert r["imBildGanz"] is True and r["imBildTeils"] is True and r["imBildNicht"] == [False, False]


@braucht_node
def test_ein_sprung_ist_mehr_als_acht_pixel_an_einer_ecke_und_ohne_frueheren_stand_nie():
    r = szene("vorderseite_bild_sprung")
    assert r["sprungKlein"] is False and r["sprungGross"] is True and r["sprungAchtGenau"] is False
    assert r["sprungOhneAlt"] == [False, False, False]


@braucht_node
def test_mehr_als_fuenfzehn_prozent_verdeckt_heisst_kein_bild():
    r = szene("urteile")
    # 35 Strahlen: bis 5 verdeckte (14,3 %) bleiben, ab 6 (17,1 %) fällt das Bild weg - ganz.
    assert r["verdeckt"] == [False, False, True, True]
    assert r["verdecktRand"] == [False, True]  # genau 15 von 100: noch erlaubt, 16: nicht mehr
    assert r["verdecktUnsinn"] == [True, True, True]


@braucht_node
def test_das_urteil_nennt_den_ersten_grund_und_ohne_pruefung_gibt_es_kein_bild():
    r = szene("urteile")
    assert r["zeigt"] == {"zeigen": True, "grund": None}
    assert r["etage"]["grund"] == "etage" and r["bewegungRuhig"]["grund"] == "bewegung"
    assert r["hinterKamera"]["grund"] == "ausserhalb" and r["rueckseite"]["grund"] == "rueckseite"
    assert r["nichtImBild"]["grund"] == "ausserhalb" and r["bewegt"]["grund"] == "bewegung"
    assert r["verdecktGrund"]["grund"] == "verdeckt"
    # Noch nicht geprüft (kein Urteil der Strahlenprobe): nichts zeigen.
    assert r["nochNichtGeprueft"] == {"zeigen": False, "grund": "pruefung"}
    assert r["reihenfolge"] == ["etage", "rueckseite"]
    assert all(r[k]["zeigen"] is False for k in ("etage", "bewegungRuhig", "hinterKamera", "rueckseite", "nichtImBild", "bewegt", "verdecktGrund"))


@braucht_node
def test_die_saetze_zu_den_gruenden_sind_deutsch_und_unbekanntes_gibt_nichts():
    r = szene("urteile")
    assert r["saetze"]["etage"] == "Dieses Stockwerk ist nicht gewählt."
    assert r["saetze"]["verdeckt"] == "Etwas steht davor."
    assert r["saetze"]["rueckseite"] == "Du siehst den Bildschirm von hinten."
    assert r["saetze"]["nein"] == "" and r["saetze"]["null"] == ""
    assert r["grundTextProto"] == ""
    assert all("ß" not in satz for satz in r["saetze"].values())


# ── Möbel aus dem Haus lesen (die Probe der gelesenen Felder) ───────────────


@braucht_node
def test_die_moebel_kommen_aus_den_etagen_der_oberflaeche_nur_mit_bildflaeche_und_brauchbaren_zahlen():
    r = szene("moebel_lesen")
    assert r["ids"] == ["a", "b", "c"] and r["etagen"] == ["eg", "eg", "og"]
    assert r["fehltKeines"] is None and r["leerOk"] is None
    assert r["muellIds"] == ["z", "gut"]
    assert r["schiefeRotation"] == 0


@braucht_node
def test_aus_dem_moebel_wird_nur_gelesen_was_die_flaeche_braucht():
    r = szene("moebel_lesen")
    assert r["felder"] == ["d", "etage", "h", "id", "rotation", "type", "w", "x", "z"]


@braucht_node
def test_fehlt_ein_feld_der_oberflaeche_nennt_die_probe_es_und_wirft_nie():
    """Eine aufgefrischte Fassung von NeonPlan kann ein Feld umbenennen: Die Ebene schaltet sich
    dann still ab, statt mit Werten aus dem Nichts zu zeichnen."""
    r = szene("moebel_lesen")
    assert r["ohneFloors"] == r["ohneListe"] == r["ohneNull"] == "floors"
    assert r["ohneFurniture"] == r["ohneFloor"] == "furniture"


# ── Die Antwort des Hubs ────────────────────────────────────────────────────


@braucht_node
def test_die_antwort_des_hubs_wird_geprueft_und_geklemmt():
    r = szene("antwort_auswerten")
    assert (r["revision"], r["geteilt"], r["darfEinrichten"], r["bilder"]) == (4, True, True, True)
    assert r["farbe"] == "#e5a00d"
    assert r["quelle"] == {"art": "kamera", "id": "camera.flur"}
    assert r["tafel"] == {"farbe": "#c62828", "schrift": "#ffffff", "symbol": "ausruf", "text": "Rauch"}
    assert r["regel"]["vergleich"] == "ueber" and r["regel"]["tafel"]["text"] == "Heiss"
    assert r["auswahlKameras"] == [{"id": "camera.flur", "name": "Flur"}]
    # Eine Palettenfarbe, die keine ``#rrggbb`` ist, kommt nie in die Seite.
    assert r["auswahlPalette"] == [{"name": "rot", "farbe": "#c62828", "schrift": "#ffffff"}]


@braucht_node
def test_aus_fremder_antwort_kommt_keine_farbe_aus_dem_netz_und_keine_kamera_die_keine_ist():
    r = szene("antwort_auswerten")
    assert r["boeseAnzahl"] == 1  # das Sofa, die Null und der Eintrag ohne Text-Kennung fallen weg
    assert r["boeseFarbe"] is None and r["boeseSchrift"] is None
    assert r["boeseMoebelLaenge"] == 64 and r["boeseAppLaenge"] == 24 and r["boeseTitelLaenge"] == 60
    assert r["boeseAn"] is False and r["boeseBild"] is False
    assert r["boeseZeichen"] == "Ä"
    # Ein Schloss ist keine Kamera: Die Quelle fällt auf «Automatisch».
    assert r["boeseQuelle"] == {"art": "auto"}
    assert r["boeseTafel"] is None and r["boeseRegeln"] is None
    assert r["boeseBeobachten"] == ["a"]


@braucht_node
def test_die_auswahl_zum_einrichten_kommt_nur_mit_dem_recht_und_hoechstens_vierzig_bildschirme():
    r = szene("antwort_auswerten")
    assert r["keineAuswahlOhneRecht"] is None
    assert r["keineAntwort"] == [None, None, None, None]
    assert r["hoechstens40"] == 40


# ── Was gezeichnet wird ─────────────────────────────────────────────────────


@braucht_node
def test_der_inhalt_richtet_sich_nach_quelle_erlaubnis_und_geraet():
    art = szene("inhalt_art_und_ziele")["art"]
    assert art["app"] == "app" and art["nichts"] == "nichts"
    assert art["aus"] == "nichts" and art["geraetAus"] == "nichts"
    assert art["ohneApp"] == "nichts" and art["ohneFarbe"] == "nichts"
    assert art["tafel"] == "tafel" and art["fuehlerOhneTafelFaelltAufApp"] == "app"
    assert art["kameraWarten"] == "warten" and art["kameraBild"] == "kamera"


@braucht_node
def test_ohne_erlaubnis_des_hubs_zeigt_ein_bildschirm_nie_ein_kamerabild_sondern_die_farbflaeche():
    """Das Probierkonto: Die Kamera ist gewählt, der Hub sagt ``bild: false`` - die Seite zeichnet
    dieselbe Farbfläche wie bei «Automatisch», ohne Spur und ohne Satz, der etwas verriete."""
    art = szene("inhalt_art_und_ziele")["art"]
    assert art["kameraOhneErlaubnis"] == "app"
    assert art["kameraOhneErlaubnisMitBitmap"] == "app"


@braucht_node
def test_der_schluessel_aendert_sich_nur_wenn_neu_gezeichnet_werden_muss():
    s = szene("inhalt_art_und_ziele")["schluessel"]
    assert s["app"] != s["appAndererTitel"]
    assert s["kamera"][0] != s["kamera"][1]
    assert s["nichts"] == "nichts" and s["tafel"].startswith("tafel|")


@braucht_node
def test_je_kamera_wird_ein_bild_geholt_auch_wenn_mehrere_bildschirme_sie_zeigen():
    z = szene("inhalt_art_und_ziele")["ziele"]
    assert z["zweiGleicheKamerasEineHolung"] == [{"id": "camera.a", "breite": 320, "blatt": False}]
    assert z["nurGezeigte"] == [{"id": "camera.b", "breite": 320, "blatt": False}]
    assert z["blattGrosser"] == [{"id": "camera.a", "breite": 640, "blatt": True}]
    assert z["blattAuchUngezeigt"] == [{"id": "camera.a", "breite": 640, "blatt": True}]


@braucht_node
def test_ohne_bilderlaubnis_ohne_kamera_quelle_oder_ohne_kennung_wird_nichts_geholt():
    z = szene("inhalt_art_und_ziele")["ziele"]
    assert z["ohneErlaubnis"] == z["keineKameraQuelle"] == z["ohneId"] == z["leer"] == []


@braucht_node
def test_die_rechnungen_zu_stempel_abfrage_leerlauf_und_frueher_abfrage():
    r = szene("takt_und_stempel")
    assert r["stempel"] == "on|off||"
    assert r["stempelOhneZustaende"] == ["", ""]
    assert r["beobachtete"] == ["a.x", "b.y"]
    # Die erste Frage stellt immer; danach nur, wenn etwas gezeigt wird.
    assert r["abfrage"] == [True, False, True, True]
    # Nach genau drei Minuten ruht es - nur, wo es gilt.
    assert r["leerlauf"] == [True, False, False, False]
    assert r["frueh"] == [True, False, True]


@braucht_node
def test_die_tafel_schreibt_ihren_text_nur_als_text_und_nichts_wird_nur_geleert():
    r = szene("zeichnen")
    assert r["appTexte"] == ["D", "Netflix", "Dark Matter · Folge 3"]
    assert r["appBuchstabeBlass"] is True
    assert r["tafelTexte"] == ["Rauch im Flur"]
    assert r["tafelNurSymbolTexte"] == [] and r["tafelNurSymbolHatLinien"] is True
    # Markup aus dem Hub bleibt ein Text, der gezeichnet wird - nie ein Element.
    assert r["markupBleibtText"] == ["<img src=x onerror=alert(1)>"]
    assert r["nichts"] == ["clearRect"] and r["nurClearBeiNichts"] is True


@braucht_node
def test_ein_kamerabild_wird_fuellend_in_die_flaeche_gelegt_und_ohne_bild_bleibt_sie_leer():
    r = szene("zeichnen")
    assert r["kameraBildGemalt"] == 1
    assert r["kameraGemalt"][2] == pytest.approx(320) and r["kameraGemalt"][3] == pytest.approx(180)
    assert r["kameraOhneBild"] == ["clearRect"]
    assert r["warten"] == ["clearRect", "=fillStyle", "fillRect"]


@braucht_node
def test_text_wird_auf_hoechstens_die_gegebene_zahl_zeilen_verteilt_und_nie_leer():
    r = szene("umbrechen_und_symbole")
    assert r["kurz"] == ["Kein Rauch"]
    assert r["zweiZeilen"] == ["Fenster in der", "Küche ist offen"]
    assert len(r["langesWort"]) == 3 and r["langesWort"][-1].endswith("…")
    assert len(r["abgeschnitten"]) == 2 and r["abgeschnitten"][-1].endswith("…")
    assert r["leer"] == [[], [], []] and r["keineLeereZeile"] is True


@braucht_node
def test_jedes_symbol_ist_nur_ein_linienzug_ohne_schrift_und_stellt_den_zustand_wieder_her():
    sym = szene("umbrechen_und_symbole")["alleSymbole"]
    for name in ("ausruf", "haken", "kreuz", "tuer", "tropfen", "person"):
        assert sym[name]["linien"] >= 1 and sym[name]["schrift"] is False and sym[name]["gerettet"] is True, name
    assert sym["gibtsnicht"]["linien"] == 0 and sym["gibtsnicht"]["gerettet"] is True


# ── Regeln und Speichern im Blatt ───────────────────────────────────────────


@braucht_node
def test_eine_regel_nimmt_nur_sensoren_als_fuehler_und_haelt_die_grenzen():
    f = szene("regeln_und_speichern")["fehler"]
    assert f["vollstaendig"] is None and f["nurText"] is None
    for name in ("schloss", "alarm", "kamera", "ohneFuehler", "nichts"):
        assert f[name] == "Wähle für jede Regel einen Fühler.", name
    assert f["wertVierundzwanzig"] is None and "24" in f["wertZuLang"] and "24" in f["textZuLang"]
    assert "Zahl" in f["ueberOhneZahl"] and f["ueberMitZahl"] is None
    assert f["ohneWert"].startswith("Jede Regel braucht einen Wert") and f["vergleichUnbekannt"] == "Der Vergleich ist unbekannt."
    assert f["tafelLeer"] == "Eine Tafel braucht ein Symbol oder einen Text."


@braucht_node
def test_der_entwurf_beginnt_beim_ersten_fuehler_und_ohne_auswahl_leer():
    r = szene("regeln_und_speichern")
    assert r["neu"] == {"fuehler": "binary_sensor.rauch", "vergleich": "gleich", "wert": "on", "tafel": {"farbe": "rot", "symbol": "ausruf", "text": ""}}
    assert r["neuOhneAuswahl"] == ""
    assert r["entwurf"]["art"] == "kamera" and r["entwurf"]["kamera"] == "camera.flur"
    assert r["entwurfLeer"] == {"art": "auto", "kamera": "", "regeln": []}


@braucht_node
def test_der_speicherkoerper_hat_die_form_die_der_hub_prueft_und_sagt_sonst_einen_satz():
    s = szene("regeln_und_speichern")["speichern"]
    assert s["auto"]["koerper"] == {"bildschirme": {"tv1": {"quelle": {"art": "auto"}, "regeln": []}}}
    assert s["aus"]["koerper"]["bildschirme"]["tv1"]["quelle"] == {"art": "aus"}
    assert s["kameraGut"]["koerper"]["bildschirme"]["tv1"]["quelle"] == {"art": "kamera", "id": "camera.flur"}
    assert s["unbekannt"] == s["ohneEntwurf"] == {"fehler": "Wähle eine Quelle."}
    # Nur eine Kamera, die in der Auswahl steht (also eine, die der Betrachter sehen darf).
    assert s["kameraOhneWahl"] == s["kameraUnbekannt"] == {"fehler": "Wähle eine Kamera."}
    assert s["fuehlerOhneRegel"] == {"fehler": "Lege mindestens eine Regel an."}
    assert "fehler" in s["fuehlerMitFehler"]
    regel = s["fuehlerGut"]["koerper"]["bildschirme"]["tv1"]["regeln"][0]
    assert regel["wert"] == "on" and regel["tafel"]["text"] == "Rauch"  # ohne Leerraum
    # Mit einer anderen Quelle bleiben die vollständigen Regeln erhalten, die halben nicht.
    assert len(s["autoBehaeltVollstaendige"]["koerper"]["bildschirme"]["tv1"]["regeln"]) == 1
    assert s["siebenRegeln"] == 6


@braucht_node
def test_das_fenster_sitzt_ueber_dem_dock_und_wird_in_niedrigen_fenstern_kompakt():
    r = szene("fenster_und_saetze")["raum"]
    assert r["mitDock"] == {"unten": 68, "maxHoehe": 620, "kompakt": False}
    assert r["ohneDock"] == {"unten": 112, "maxHoehe": 576, "kompakt": False}
    assert r["niedrig"]["kompakt"] is True
    assert r["unsinn"] == {"unten": 112, "maxHoehe": 0, "kompakt": True}
    assert r["dockAusserhalb"]["unten"] == 112


@braucht_node
def test_die_saetze_zu_quelle_und_zustand_sind_deutsch_und_sagen_ehrlich_was_los_ist():
    r = szene("fenster_und_saetze")
    assert r["quelle"]["auto"] == "Automatisch" and r["quelle"]["kamera"] == "Kamera «Flur»"
    # Eine Kamera, die nicht in der Auswahl steht: kein Name, nur das Wort.
    assert r["quelle"]["kameraUnbekannt"] == "Kamera" and r["quelle"]["kameraOhneAuswahl"] == "Kamera"
    assert r["laeuft"]["an"] == "An: Netflix · Dark" and r["laeuft"]["aus"] == "Aus."
    assert r["laeuft"]["ohneGeraet"] == "Kein Gerät an diesem Bildschirm."
    assert r["laeuft"]["abgeschaltet"] == "Das Bild ist abgeschaltet." and r["laeuft"]["nichts"] == ""


# ── Verhalten gegen die Attrappe ────────────────────────────────────────────


@braucht_node
def test_einrichten_meldet_knopf_takte_ebenen_und_den_haken_ohne_etwas_anzufragen():
    r = szene("einrichten_ohne_anfragen")
    assert r["knopf"] == "Bildschirmbild" and r["knopfId"] == "bildschirmbild"
    assert r["takte"] == ["bildschirm-bilder", "bildschirm-lage", "bildschirm-zustand"]
    assert r["ebenen"] == {"bildschirm-ebene": "vor", "bildschirm-fenster": "oben"}
    assert r["braucht"] == ["scene", "rayAt", "renderer"]
    assert r["gruppen"] == ["bildschirm"] and r["hatHaken"] is True
    assert r["anfragen"] == 0
    assert r["gelesen"] == "homepilot.haus3d.bildschirme"
    assert r["lageMs"] == 5000 and r["bildMs"] == 5000
    # Ein zweites ``start`` richtet nichts doppelt ein.
    assert r["knopfNochEiner"] == 3


@braucht_node
def test_der_haken_nimmt_nur_bildschirme_dieses_hauses_und_das_blatt_meldet_sich_einmal():
    r = szene("die_erste_frage_stellt_immer_und_der_haken_nimmt_nur_bildschirme_dieses_hauses")
    assert r["hatDaten"] is True and r["bildschirme"] == 2
    # Ein anderes Gerät oder Unsinn bleibt der Brücke überlassen (sie öffnet die Meldezeile).
    assert r["fremd"] is False and r["keinText"] is False
    assert r["vorherAnfragen"] == 0
    assert r["eigen"] is True and r["blatt"] == "tv1" and r["fensterOffen"] is True
    assert r["nachherBlatt"] == 1 and r["nachZweitem"] == 1
    assert r["gruppeGeoeffnet"] == ["bildschirm"]


@braucht_node
def test_die_seite_fragt_nur_nach_lage_blatt_bild_und_protokoll_und_schaltet_nie():
    r = szene("die_erste_frage_stellt_immer_und_der_haken_nimmt_nur_bildschirme_dieses_hauses")
    assert r["pfade"] == ["bildschirmblatt", "bildschirme"]
    assert r["schaltet"] == []


@braucht_node
def test_ein_geteiltes_tablet_ist_ohne_wahl_still_und_oeffnet_kein_blatt():
    r = szene("ein_geteiltes_tablet_ist_ohne_wahl_still")
    assert r == {"geteilt": True, "ebeneAn": False, "haken": False, "blatt": None}


@braucht_node
def test_ein_gewaehlter_schalter_gilt_auch_auf_dem_geteilten_tablet():
    r = szene("ein_gewaehlter_schalter_gilt_auch_auf_dem_geteilten_tablet")
    assert r == {"geteilt": True, "ebeneAn": True, "gewaehlt": {"an": True}}


@braucht_node
def test_ein_blatt_mit_kamera_holt_gross_und_meldet_je_oeffnen_einmal_ins_zugriffsprotokoll():
    r = szene("ein_blatt_mit_kamera_holt_gross_und_meldet_je_oeffnen_einmal")
    assert r["vorBlatt"] == 0
    assert r["zugriffe"] == [{"kameras": ["camera.eingang"], "wie": "blatt"}]
    assert r["bildPfade"] == ["kamerabild/camera.eingang?breite=640"]
    assert r["blattMeldungen"] == 1
    assert r["keinePfadeMitToken"] is True


@braucht_node
def test_ohne_bilderlaubnis_gibt_es_nie_ein_bild_und_kein_kameraprotokoll():
    """Das Probierkonto öffnet das Blatt, bekommt aber weder ein Bild noch einen Eintrag im Zugriffsprotokoll."""
    r = szene("ohne_bilderlaubnis_gibt_es_nie_ein_bild_und_kein_kameraprotokoll")
    assert r["pfade"] == ["bildschirmblatt", "bildschirme"]
    assert r["blatt"] == "tv1" and r["bildAbrufe"] == 0 and r["kameraBilder"] == 0


@braucht_node
def test_eine_absage_des_hubs_wirft_das_kamerabild_weg_und_gibt_es_frei():
    r = szene("eine_absage_des_hubs_wirft_das_kamerabild_weg")
    assert r["mit"] == [True] and r["danach"] == [False]
    assert r["geschlossen"] == 1 and r["bildFehler"] == 1


@braucht_node
def test_ein_verborgenes_haus_holt_keine_bilder():
    assert szene("ein_verborgenes_haus_holt_keine_bilder") == {"neueAnfragen": 0}


@braucht_node
def test_ruhen_schliesst_alles_und_ende_traegt_takte_haken_und_gruppe_ab():
    r = szene("ruhen_und_ende_geben_alles_frei")
    assert r["offen"] == {"fenster": True, "blatt": "tv1"}
    assert r["ruht"] == {"fenster": False, "blatt": None, "daten": False, "ebeneAn": False}
    assert r["nachRuhenKeineAnfragen"] is True
    assert r["takteNachEnde"] == [] and r["hakenNachEnde"] is None and r["gruppenNachEnde"] == []


# ── NeonPlan: Die Fläche liegt dort, wo die Oberfläche sie malt ──────────────


def test_die_masse_der_bildflaeche_stehen_in_der_oberflaeche_von_neonplan_unveraendert_da():
    """Die Fläche je Möbelart ist **gemessen** (Pixelprobe, docs/haus3d.md), nicht gelesen: NeonPlan
    gibt sie nicht her. Dieselben Zahlen stehen aber im Bündel selbst. Ändert eine aufgefrischte
    Fassung eine davon (oder benennt die Variablen so um, dass dieser Test sie nicht mehr findet),
    muss die Pixelprobe wiederholt werden - bevor ein Bild neben dem Leuchten liegt."""
    assert re.search(r"x0:-\w/2\+\.02,x1:\w/2-\.02,y0:\w\+\.02,y1:\w\+\w-\.02,z:\w/2\+\.003", BUENDEL)  # tv_wall
    assert re.search(r"Math\.min\(\w\*\.8,1\.45\),\w=\w\*\.56;return\{x0:-\w/2\+\.02,x1:\w/2-\.02,y0:\w\+\.12,y1:\w\+\.08\+\w,z:-\w/2\+\.165\}", BUENDEL)  # tv_board
    assert re.search(r"x0:-\.28,x1:\.28,y0:\w\+\.1,y1:\w\+\.4,z:-\w/2\+\.115", BUENDEL)  # desk
    assert 'case"tv_wall":return Math.max(0,1.3-i.h/2)' in BUENDEL


def test_die_felder_der_oberflaeche_die_bildschirm_js_liest_kommen_im_buendel_vor():
    """Hält zusammen mit den Probe-Tests der Bühnenhilfe (test_haus3d_buehne.py): ``braucht`` nennt
    ``scene``, ``rayAt`` und ``renderer``; die Möbel kommen aus ``floors[i].floor.furniture``."""
    for feld in ("rayAt(", "renderer.domElement", "floorBase", "floors.push({floor:", "furniture", "hass-more-info"):
        assert feld in BUENDEL or feld in (PAKET / "neonplan" / "neonplan3d.js").read_text(encoding="utf-8"), feld
    for art in ("tv_wall", "tv_board", '"desk"'):
        assert art in BUENDEL, art
    assert "braucht: ['scene', 'rayAt', 'renderer']" in BILDSCHIRM


def test_bildschirm_js_liest_nur_felder_die_in_der_probe_der_buehnenhilfe_oder_im_buendel_stehen():
    gelesen = set(re.findall(r"viewer\.(\w+)", BILDSCHIRM)) | set(re.findall(r"\bz\.viewer\.(\w+)", BILDSCHIRM))
    assert gelesen <= {"floors", "camera", "rayAt", "scene", "renderer", "floorBase", "floorId", "viewKey", "devices"}, gelesen


# ── Das Paket: Namen, Wächter, Verdrahtung ──────────────────────────────────

GESPERRT = (
    "setWeather", "setScreens", "setSound", "lookThrough", "setAnchors",
    "camera-look", "camera-wall", "frame_source", "license/get", "packs/list", "pictures",
)


def test_bildschirm_js_beruehrt_keine_gesperrte_funktion_von_neonplan():
    for name in GESPERRT:
        assert name not in BILDSCHIRM, name
    assert not re.search(r"viewer\s*\.\s*(weather|screens|sound|anchors)\b", BILDSCHIRM)


def test_bildschirm_js_nennt_keinen_bezahlnamen_und_keinen_gesperrten_menuepunkt_als_beschriftung():
    for name in ("Kamera-Cockpit", "Bildschirme live", "Wetter draussen", "Durchsagen-Modul", "Klang & Kino"):
        assert name not in BILDSCHIRM, name
    gesperrt = {"Kameras", "Spur", "Wetter", "Zeitreise", "Durch die Kamera schauen", "Live", "Screens"}
    beschriftungen = re.findall(r"""(?:name|titel|textContent|aria-label)\s*[:=]\s*['"`]([^'"`]+)['"`]""", BILDSCHIRM)
    beschriftungen += re.findall(r"""\bel\(\s*'[a-z]+'\s*,\s*(?:'[^']*'|`[^`]*`)\s*,\s*'([^']+)'""", BILDSCHIRM)
    beschriftungen += re.findall(r"""\bchip\(\s*'([^']+)'""", BILDSCHIRM)
    for b in beschriftungen:
        assert b.strip() not in gesperrt, b
    # Das Fenster trägt einen eigenen Namen.
    assert "name: 'Bildschirmbild'" in BILDSCHIRM and "'Bildschirmbild'" in BILDSCHIRM


def test_der_dock_knopf_heisst_bildschirmbild_und_die_gruppe_homepilot():
    assert "name: 'Bildschirmbild'" in BILDSCHIRM
    assert "dockKnopf('bildschirmbild'" in BILDSCHIRM
    assert "HomePilot" in BUEHNE


def test_bildschirm_js_ist_in_beiden_listen_eingetragen_und_der_schluessel_in_der_whitelist():
    assert "['bildschirm.js', () => import('./bildschirm.js')]" in BRUECKE
    assert '"bildschirm.js"' in ROUTEN
    assert "'homepilot.haus3d.bildschirme'" in BUEHNE
    assert "export const SPEICHER_KEY = 'homepilot.haus3d.bildschirme'" in BILDSCHIRM


def test_der_einstellungsschluessel_steht_in_der_uebersicht_der_einstellungen():
    text = (DOKU / "einstellungen.md").read_text(encoding="utf-8")
    assert "homepilot.haus3d.bildschirme" in text


def test_bildschirm_js_hat_keine_eigene_schleife_und_keine_eigene_sichtbarkeitspruefung():
    """Die gemeinsame Grundlage der Stufe 1: ein Taktgeber, eine Bildschleife, ein Dock."""
    for roh in ("requestAnimationFrame", "setInterval", "IntersectionObserver", "visibilitychange", "visibilityState"):
        assert roh not in BILDSCHIRM, roh
    assert "takt('bildschirm-lage', ABFRAGE_MS" in BILDSCHIRM
    assert "takt('bildschirm-bilder'" in BILDSCHIRM
    assert "anfrage('bildschirme'" in BILDSCHIRM and "anfrage('bildschirmblatt'" in BILDSCHIRM
    assert "anfrage('kamerazugriff'" in BILDSCHIRM
    # Das Bild kommt aus der vorhandenen Bildablage (Stufe 3), nicht aus einer zweiten.
    assert "`kamerabild/${ziel.id}?breite=${ziel.breite}`" in BILDSCHIRM


def test_bildschirm_js_laesst_kein_bild_ins_dokument_ausser_auf_einer_zeichenflaeche():
    """Die Seite erlaubt Bilder nur von sich selbst, ``data:`` und ``blob:`` - und der Wächter
    verbietet ein ``img``-Element. Das Bild geht über ``createImageBitmap`` auf ein ``canvas``;
    eine Blob-Adresse entsteht nie (also muss auch keine freigegeben werden)."""
    assert "createImageBitmap(" in BILDSCHIRM
    assert "createObjectURL" not in BILDSCHIRM
    assert "createElement('img')" not in BILDSCHIRM and "el('img'" not in BILDSCHIRM
    assert re.search(r"\bsrc\b\s*=", BILDSCHIRM) is None
    assert BILDSCHIRM.count(".close()") >= 1 and "bitmapFreigeben" in BILDSCHIRM


def test_bildschirm_js_setzt_nie_markup_und_baut_nie_eine_adresse_mit_token():
    for roh in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", "?token=", "searchParams"):
        assert roh not in BILDSCHIRM, roh
    # Text aus dem Hub kommt nur über ``fillText`` oder ``textContent`` in die Seite.
    assert "fillText(" in BILDSCHIRM and "textContent" in BILDSCHIRM


def test_bildschirm_js_nennt_keine_adresse_nach_aussen_und_kein_cover():
    """Nichts verlässt das Haus: kein Cover aus dem Netz (Entscheid des Nutzers), keine fremde Adresse."""
    assert not re.search(r"https?://|wss?://|(?<![:\w])//[a-z0-9.-]+\.[a-z]{2,}", BILDSCHIRM)
    for roh in ("artwork", "entity_picture", "albumart", "media_image"):
        assert roh not in BILDSCHIRM.lower(), roh


def test_bildschirm_js_schaltet_nichts_und_nennt_weder_befehlsroute_noch_dienst():
    """Das Blatt schaltet NICHTS (Entscheid des Hausherrn); kein eigener Weg zu einem Befehl."""
    for roh in ("dispatch", "/ruf", "'ruf'", "call_service", "callService", "turn_on", "turn_off", "/dienst", "befehl"):
        assert roh not in BILDSCHIRM, roh
    anfragen = set(re.findall(r"anfrage\(\s*[`'\"]([a-z]+)", BILDSCHIRM))
    assert anfragen == {"bildschirme", "bildschirmblatt", "kamerazugriff", "kamerabild"}, anfragen


def test_die_neuen_routen_sind_in_den_routen_eingetragen_und_fassen_die_csp_nicht_an():
    for pfad in ('"/api/haus3d/bildschirme"', '"/api/haus3d/bildschirmblatt"'):
        assert pfad in ROUTEN, pfad
    assert "media-src" not in ROUTEN
    assert "img-src 'self' data: blob:" in ROUTEN  # unverändert: kein Netz, kein Strom
    assert "default-src 'self'" in ROUTEN


def test_der_hub_kennt_keine_bildablage_fuer_bildschirme_ausser_der_der_kameras():
    """Eine zweite Bildablage gäbe es nicht: Kamera-Standbilder gehen über ``kamerabild``."""
    assert not (PAKET.parent / "core" / "haus3dbildschirmbild.py").exists()
    assert "bildschirm" not in (PAKET.parent / "core" / "haus3dbild.py").read_text(encoding="utf-8").lower()


# ── Nachbesserung (Punkt 787) ───────────────────────────────────────────


@braucht_node
def test_die_symbole_der_seite_sind_die_des_hubs_in_derselben_reihenfolge():
    """Die Seite bietet die Symbole an, der Hub prüft sie: Ein Symbol nur auf einer Seite wäre
    entweder nicht wählbar oder eine 422 beim Speichern."""
    from homepilot.core import haus3dbildschirm

    assert szene("konstanten")["symbole"] == list(haus3dbildschirm.SYMBOLE)
    assert szene("konstanten")["maxAuswahl"] == haus3dbildschirm.MAX_AUSWAHL
    assert szene("konstanten")["maxBildschirme"] == haus3dbildschirm.MAX_BILDSCHIRME


@braucht_node
def test_ein_kamerabild_gilt_dreissig_sekunden_und_ein_abruf_ist_nach_seinem_abstand_fuellig():
    r = szene("nachbesserung_rechnungen")
    assert r["frisch"] == [False, True, False]
    f = r["faellig"]
    assert f["nieGeholt"] and not f["normalZuFrueh"] and f["normalGenau"]
    # Im Blatt-Takt (3 s) ist nur das Bild des Blatts nach drei Sekunden wieder dran.
    assert not f["andereNachDrei"] and f["blattNachDrei"] and not f["blattZuFrueh"]
    # Verlangt das Blatt ein grösseres Bild, kommt es sofort.
    assert f["blattGroesserSofort"]


@braucht_node
def test_eine_strahlenprobe_ohne_ergebnis_gilt_als_verdeckt():
    assert szene("nachbesserung_rechnungen")["verdecktAus"] == {
        "keinErgebnis": True, "undefiniert": True, "frei": False, "zuVielVerdeckt": True,
    }


@braucht_node
def test_die_zielliste_nennt_ob_das_bild_zu_einem_offenen_blatt_gehoert():
    z = szene("nachbesserung_rechnungen")["ziele"]
    assert z["blattFlag"] == [
        {"id": "camera.a", "breite": 640, "blatt": True}, {"id": "camera.b", "breite": 320, "blatt": False},
    ]
    assert z["geteilteKameraBlattGewinnt"] == [{"id": "camera.a", "breite": 640, "blatt": True}]


@braucht_node
def test_ein_betrachter_ohne_bild_liest_im_blatt_kein_wort_ueber_die_kamera_die_er_nicht_sieht():
    """Das Probierkonto sieht die Kamera im Stand, aber kein Bild: Die Ebene zeichnet die Farbfläche
    «Automatisch», und das Blatt sagt dasselbe - nicht «Quelle: Kamera» (Nachbesserung zu 787)."""
    r = szene("nachbesserung_rechnungen")
    assert r["wirksameQuelle"] == {
        "auto": "auto", "kameraMitBild": "kamera", "kameraOhneBild": "auto", "fuehler": "fuehler", "nichts": "auto",
    }
    assert r["quelleText"] == {
        "kameraMitBild": "Kamera «Flur»", "kameraOhneBild": "Automatisch", "kameraOhneBildUndAuswahl": "Automatisch",
    }
    assert "wirksameQuelle(e) !== 'auto'" in BILDSCHIRM, "auch der Satz «Die Quelle richtet ein …» hängt daran"


@braucht_node
def test_wo_der_hub_kappt_sagt_das_blatt_wie_viele_fehlen():
    s = szene("nachbesserung_rechnungen")["saetze"]
    assert s["keine"] == ["", "", "", ""] and s["auswahlKeine"] == ""
    assert s["eins"] == "Es gibt 1 Bildschirm mehr, als die Liste führt (höchstens 40)."
    assert s["mehrere"] == "Es gibt 9 Bildschirme mehr, als die Liste führt (höchstens 40)."
    assert s["auswahlFuehler"].startswith("Es gibt 12 Fühler mehr") and "200" in s["auswahlFuehler"]
    assert s["auswahlKameras"].startswith("Es gibt 3 Kameras mehr")


@braucht_node
def test_die_seite_liest_die_zahl_der_ausgelassenen_und_kappt_selbst_bei_200_und_beim_tafeltext():
    a = szene("nachbesserung_rechnungen")["auswerten"]
    assert a["ausgelassen"] == 7 and a["ausgelassenUnsinn"] == [0, 0, 0]
    assert a["auswahlAusgelassen"] == {"kameras": 2, "fuehler": 40}
    assert a["auswahlAusgelassenUnsinn"] == {"kameras": 0, "fuehler": 0}
    assert a["auswahlGekappt"] == 200
    # Ein Hub, der (aus Versehen) 9999 Zeichen auf eine Tafel schickt: Die Seite zeichnet 24.
    assert a["tafelTextLaenge"] == 24
    # ... und auch in der Regel, die das Blatt dem Einrichtenden zeigt (Wert und Tafeltext).
    assert a["regelTextLaengen"] == [24, 24]


@braucht_node
def test_ein_eingefrorenes_kamerabild_verschwindet_nach_dreissig_sekunden_und_ein_neues_gilt_wieder():
    """Hängt der Controller und antwortet nur noch mit 502, blieb das letzte Bild unbegrenzt stehen
    und sah auf dem Fernseher aus wie das jetzige."""
    r = szene("ein_eingefrorenes_kamerabild_wird_nach_dreissig_sekunden_nicht_mehr_gezeigt")
    assert r["frisch"] == [True]
    assert r["nachZehn"] == [True], "kurze Aussetzer lassen das letzte Bild stehen"
    assert r["nachFuenfunddreissig"] == [False]
    assert r["wieder"] == [True]


@braucht_node
def test_ein_bild_das_beim_malen_zu_alt_ist_wird_nicht_mehr_gemalt_auch_ohne_neuen_abruf():
    """Zweite Sicherung neben dem Aufräumen im Abruf: Bleibt der Takt aus (Fenster zu, Seite im
    Hintergrund) und die Bühne zeichnet später neu, darf kein altes Standbild auf dem Fernseher
    erscheinen."""
    r = szene("ein_bild_das_beim_malen_zu_alt_ist_wird_nicht_mehr_gemalt_auch_ohne_neuen_abruf")
    assert r["mitBild"] == [True], "das Bitmap bleibt liegen - nur das Malen entscheidet"
    assert r["frisch"] >= 1
    assert r["nachVierzig"] == 0


@braucht_node
def test_auch_eine_zeitueberschreitung_laesst_das_bild_hoechstens_dreissig_sekunden_stehen():
    r = szene("ein_zeitueberschreitung_beim_bildabruf_laesst_das_bild_hoechstens_dreissig_sekunden_stehen")
    assert r["mitBild"] == [False] and r["bildFehler"] == 1


@braucht_node
def test_im_blatt_takt_kommt_nur_das_bild_des_blatts_alle_drei_sekunden_die_anderen_alle_fuenf():
    r = szene("im_blatt_takt_holt_nur_das_bild_des_blatts_so_oft")
    assert r["gezeigt"] == ["pult", "tv1"]
    assert r["ohneBlatt"] == ["kamerabild/camera.eingang?breite=320", "kamerabild/camera.garten?breite=320"]
    # Das Blatt von tv1 (Garten): Das grosse Bild kommt sofort, Eingang gar nicht.
    assert r["nachOeffnen"] == ["kamerabild/camera.garten?breite=640"]
    assert r["nachDrei"] == ["kamerabild/camera.garten?breite=640"]
    assert r["nachFuenf"] == ["kamerabild/camera.eingang?breite=320"]


@braucht_node
def test_ein_ruhendes_geraet_raeumt_nur_einmal_auf_und_der_zaehler_stimmt():
    r = szene("ein_ruhendes_geraet_raeumt_nur_einmal_auf")
    assert r["nachEinem"] == 1 and r["nachMehreren"] == 1
    assert r["schlaeft"] is True and r["ebeneAn"] is False


@braucht_node
def test_die_ruhe_gilt_am_wandgeraet_und_am_geteilten_tablet_und_an_keinem_sonst():
    """Beide Wege einzeln: Ein geteiltes Tablet ohne Wandgerät-Flag ruht (J13), ein Wandgerät,
    das nicht geteilt ist, auch; ein gewöhnliches Gerät nie. Die Ebene ist in der Ruhe aus
    (``ebeneAn`` kennt ``schlaeft``), und eine Berührung weckt sie und fragt neu."""
    r = szene("die_ruhe_gilt_am_wandgeraet_am_geteilten_tablet_und_sonst_nicht")
    for wer in ("wandgeraet", "geteiltOhneWandgeraet"):
        assert r[wer]["gilt"] and r[wer]["schlaeftNachher"] and not r[wer]["schlaeftVorher"], wer
        assert r[wer]["ebeneAnNachher"] is False and r[wer]["leerlauf"] == 1, wer
        assert r[wer]["hoerer"] and r[wer]["geweckt"] and r[wer]["ebeneWiederAn"] and r[wer]["neueAnfrageNachBeruehrung"], wer
    g = r["gewoehnlich"]
    assert not g["gilt"] and not g["schlaeftNachher"] and g["ebeneAnNachher"] and g["leerlauf"] == 0 and not g["hoerer"]


@braucht_node
def test_die_beruehrungshoerer_haengen_nur_am_wandgeraet_und_am_geteilten_tablet_und_gehen_beim_ruhen():
    r = szene("beruehrungshoerer_haengen_nur_dort_wo_die_ruhe_gilt")
    assert r["gewoehnlich"] == {"mit": 0, "nachRuhen": 0}
    assert r["gewoehnlichMitBlatt"] == {"mit": 0, "nachRuhen": 0}
    assert r["geteiltOhneWahl"] == {"mit": 0, "nachRuhen": 0}
    assert r["wandgeraet"]["mit"] == 5 and r["wandgeraet"]["nachRuhen"] == 0
    assert r["geteiltMitSchalter"]["mit"] == 5 and r["geteiltMitSchalter"]["nachRuhen"] == 0


@braucht_node
def test_der_dock_knopf_ist_ohne_bildschirm_und_ohne_recht_zum_einrichten_verborgen():
    r = szene("der_knopf_ist_ohne_bildschirm_und_ohne_recht_verborgen")
    assert r["leerOhneRecht"]["danach"] is True
    assert r["leerMitRecht"]["danach"] is False and r["mitBildschirmen"]["danach"] is False


@braucht_node
def test_eine_verlorene_blattmeldung_wird_dreimal_versucht_eine_404_und_eine_200_nur_einmal():
    r = szene("eine_verlorene_blattmeldung_wird_dreimal_versucht_eine_404_gar_nicht_wiederholt")
    assert r["fehler500"]["blatt"] == 3, "ein Hub, der gerade nicht annimmt: drei Versuche, dann Schluss"
    assert r["nichtGefunden404"]["blatt"] == 1, "eine 404 heisst: Das Blatt gibt es nicht - kein zweiter Versuch"
    assert r["ok200"]["blatt"] == 1
    assert r["mitKamera500"]["kamera"] == 1


@braucht_node
def test_eine_aenderung_am_zustand_holt_die_lage_vorzeitig_aber_hoechstens_alle_anderthalb_sekunden():
    r = szene("eine_aenderung_am_zustand_holt_die_lage_vorzeitig_aber_nicht_zu_oft")
    assert r["ohneAenderung"] == 0
    assert r["nachAenderung"] == 1
    assert r["zuFrueh"] == 1, "die zweite Änderung nach 0,5 s wartet auf den nächsten Takt"


@braucht_node
def test_jede_anfrage_der_seite_hat_eine_frist_damit_ein_haengender_hub_sie_nicht_festhaelt():
    assert szene("jede_anfrage_der_seite_hat_eine_frist") == {
        "bildschirme": 10000, "bildschirmblatt": 5000, "kamerazugriff": 5000, "kamerabild": 8000,
    }


@braucht_node
def test_die_ebene_zeichnet_nur_auf_der_gewaehlten_etage_mit_der_basis_der_etage_und_in_ruhe():
    """Die Aufrufstelle in ``flaechenZeichnen``: Etage gewählt UND sichtbar, Basis der Etage des
    Möbels (nicht der gewählten), «Alle Etagen» zeigt nichts, gleitende Etage keinen Inhalt."""
    r = szene("die_bildflaeche_folgt_etage_basis_und_ruhe_der_buehne")
    assert r["normal"]["flaechen"][0]["zeigt"] is True
    assert r["etageNichtSichtbar"]["flaechen"][0]["grund"] == "etage"
    # Ein Möbel im Obergeschoss, gewählt ist das Erdgeschoss: nicht zeichnen - und mit der Basis des Obergeschosses gerechnet.
    anders = r["moebelAufAndererEtage"]
    assert anders["flaechen"][0]["zeigt"] is False and anders["flaechen"][0]["grund"] == "etage"
    assert anders["basisAufrufe"] == ["og", "og"] and anders["flaechen"][0]["ecken"][0][1] < 50
    oben = r["moebelAufGewaehlterEtageOben"]
    assert oben["flaechen"][0]["zeigt"] is True and oben["flaechen"][0]["ecken"][0][1] < 50
    assert r["normal"]["flaechen"][0]["ecken"][0][1] > 400
    assert r["alleEtagen"]["flaechen"] == [] and r["alleEtagen"]["basisAufrufe"] == []
    assert r["etageGleitet"]["flaechen"][0]["zeigt"] is False and r["etageGleitet"]["flaechen"][0]["grund"] == "bewegung"


@braucht_node
def test_eine_strahlenprobe_die_nicht_geht_heisst_kein_bild_und_nicht_ein_bild_auf_dem_schrank():
    """Wirft ``rayAt`` oder fehlt es (eine aufgefrischte NeonPlan-Fassung), gibt es kein Bild."""
    r = szene("eine_strahlenprobe_die_nicht_geht_heisst_kein_bild")
    assert r["frei"]["zeigt"] is True and r["etwasDahinter"]["zeigt"] is True
    for fall in ("werfendesRayAt", "ohneRayAt", "etwasDavor"):
        assert r[fall]["zeigt"] is False and r[fall]["grund"] == "verdeckt" and r[fall]["verdeckt"] == [True], fall
    assert r["werfendesRayAt"]["probenFehler"] == 1


def test_die_doku_hat_ihre_abschnitte_noch_und_nennt_das_bildschirmbild_in_der_dateitabelle():
    """Ein Doku-Commit hatte beim Einfügen des Abschnitts «Bildschirmbild» gut hundert Zeilen
    Fremdes mitgenommen: «Wo es liegt», «Kennungen», die Übersetzung der Geräte und die Hinweise
    für die Arbeit an der Brücke. Fehlen sie, steht die Dateitabelle nicht mehr da, in der jede
    Stufe ihre Stellen nennt."""
    doku = (DOKU / "haus3d.md").read_text(encoding="utf-8")
    for ueberschrift in (
        "## Wo es liegt", "### Kennungen", "### Wie der Hub Geräte übersetzt - und wo er abweicht",
        "### Wer an der Brücke oder an NeonPlan arbeitet", "## Die gemeinsame Grundlage der eigenen Erweiterungen",
        "## Wetterlage im 3D-Haus", "## Kamerablick im 3D-Haus", "## Bildschirmbild im 3D-Haus",
    ):
        assert f"\n{ueberschrift}\n" in doku, ueberschrift
    tabelle = doku.split("## Wo es liegt", 1)[1].split("\n## ", 1)[0]
    zeile = next(z for z in tabelle.splitlines() if z.startswith("| Bildschirmbild (Punkt 787)"))
    for stelle in (
        "core/haus3dbildschirm.py", "haus3d/bildschirm.js", "test_haus3dbildschirm.py",
        "test_haus3d_bildschirmrouten.py", "test_haus3d_bildschirm.py", "tests/js/bildschirm_harness.mjs",
    ):
        assert stelle in zeile, stelle
    # Und die Stellen gibt es.
    hub = PAKET.parent.parent
    for datei in (
        "homepilot/core/haus3dbildschirm.py", "homepilot/haus3d/bildschirm.js", "tests/test_haus3dbildschirm.py",
        "tests/test_haus3d_bildschirmrouten.py", "tests/test_haus3d_bildschirm.py", "tests/js/bildschirm_harness.mjs",
    ):
        assert (hub / datei).exists(), datei


@braucht_node
def test_das_fenster_nennt_die_zahl_der_ausgelassenen_und_schweigt_ueber_eine_quelle_die_der_betrachter_nicht_sieht():
    r = szene("das_fenster_sagt_was_gekappt_ist_und_nichts_ueber_eine_quelle_die_der_betrachter_nicht_sieht")
    assert "Es gibt 3 Bildschirme mehr, als die Liste führt (höchstens 40)." in r["listeMitAusgelassenen"]
    assert not [t for t in r["listeOhne"] if "mehr, als die Liste" in t]
    assert "Es gibt 40 Fühler mehr, als die Liste zeigt (die ersten 200, nach Kennung geordnet)." in r["blattFuehler"]
    # Das Probierkonto: «Automatisch» und der Satz eines Blatts, das nur anzeigt - nichts von einer Kamera.
    assert "Quelle: Automatisch" in r["probeBlatt"]
    assert "Das Blatt zeigt nur an - geschaltet wird an der Kachel im Raum." in r["probeBlatt"]
    assert not [t for t in r["probeBlatt"] if "Kamera" in t or "richtet ein" in t]
