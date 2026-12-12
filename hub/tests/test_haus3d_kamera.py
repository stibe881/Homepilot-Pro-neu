"""Der Kamerablick im 3D-Haus (Punkt 786): ``kamera.js`` ohne Browser, und was an ihr hängt.

``tests/js/kamera_harness.mjs`` lädt die echte Datei in node, gegen eine Attrappe der
Bühnenhilfe (``buehne.js``), und zählt, was sie beim Hub anfragt, was sie zeichnet und
was sie am Fenster aufhängt. Was das **nicht** misst: das Zeichnen auf einer echten
Bühne, das Layout und Safari - das steht im Bericht der Stufe (Messung im Chromium)
und unter «Am Gerät zu prüfen» in ``docs/haus3d.md``. Die Hub-Seite (Übersetzung,
Bildablage, Routen, Rechte) prüfen ``test_haus3dkamera.py`` und
``test_haus3d_kamerarouten.py``.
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
HARNESS = Path(__file__).resolve().parent / "js" / "kamera_harness.mjs"
KAMERA = (PAKET / "kamera.js").read_text(encoding="utf-8")
BRUECKE = (PAKET / "bruecke.js").read_text(encoding="utf-8")
BUEHNE = (PAKET / "buehne.js").read_text(encoding="utf-8")

NODE = shutil.which("node")
braucht_node = pytest.mark.skipif(NODE is None, reason="node ist nicht installiert")


def szene(name: str) -> dict:
    lauf = subprocess.run(
        [NODE, str(HARNESS), str(PAKET / "kamera.js"), name],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr
    return json.loads(lauf.stdout.strip().splitlines()[-1])


@braucht_node
def test_kamera_js_ist_gueltiges_javascript_und_ein_modul():
    lauf = subprocess.run([NODE, "--check", str(PAKET / "kamera.js")], capture_output=True, text=True, check=False)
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
    """Ein Test gegen die Konstante selbst fiele nie auf: Lage alle 5 Sekunden, Wandbilder
    alle 3, Blattbilder alle 1,5, drei Minuten bis zum Leerlauf, höchstens 16 Kacheln,
    Erkennungen höchstens 5 Minuten, und die Breiten sind Stufen des Hubs."""
    r = szene("konstanten")
    assert (r["abfrageMs"], r["wandMs"], r["blattMs"]) == (5000, 3000, 1500)
    assert (r["breiteWand"], r["breiteBlatt"]) == (320, 960)
    assert r["leerlaufMs"] == 180000 and r["maxKacheln"] == 16 and r["frischeS"] == 300
    assert r["gleichzeitig"] == 4
    assert r["speicherKey"] == "homepilot.haus3d.kamera"
    assert r["arten"] == ["person", "vehicle", "animal", "package"]


@braucht_node
def test_die_breiten_der_seite_sind_stufen_des_hubs_und_die_frische_gleicht_der_des_hubs():
    """Fragt die Seite eine Breite, die der Hub nicht kennt, rundet er auf - und ein Bild
    wäre grösser als nötig; und zwei Zahlen für «frisch» liessen Marker und Hub
    auseinanderlaufen."""
    from homepilot.core import haus3dbild, haus3dkamera

    r = szene("konstanten")
    assert r["breiteWand"] in haus3dbild.STUFEN and r["breiteBlatt"] in haus3dbild.STUFEN
    assert haus3dbild.stufe(r["breiteWand"]) == r["breiteWand"]
    assert haus3dbild.stufe(r["breiteBlatt"]) == r["breiteBlatt"]
    assert r["frischeS"] == haus3dkamera.FRISCHE_S
    assert r["arten"] == list(haus3dkamera.PIN_ARTEN)


# ── Einstellung und Standard ────────────────────────────────────────────────


@braucht_node
def test_gespeicherte_einstellungen_werden_geprueft_und_nie_geworfen():
    r = szene("einstellung_und_standard")
    leer = {"marker": None, "kegel": None, "spur": None, "bilder": None}
    assert r["leer"] == r["kaputt"] == r["liste"] == leer
    # Fremde Schlüssel und falsche Typen fallen weg; nur echte Wahrheitswerte zählen.
    assert r["fremd"] == {"marker": None, "kegel": None, "spur": False, "bilder": True}


@braucht_node
def test_auf_einem_geteilten_tablet_ist_standardmaessig_alles_aus_sonst_alles_an():
    r = szene("einstellung_und_standard")
    assert r["standardGeteilt"] == {"marker": False, "kegel": False, "spur": False, "bilder": False}
    assert r["standardNormal"] == r["standardOhne"] == {"marker": True, "kegel": True, "spur": True, "bilder": True}
    # Wer etwas gewählt hat, behält es - der Standard füllt nur die Lücken.
    assert r["wirksamGewaehlt"] == {"marker": False, "kegel": False, "spur": False, "bilder": True}


@braucht_node
def test_ein_gewaehlter_schalter_gilt_auch_auf_dem_geteilten_tablet():
    r = szene("ein_gewaehlter_schalter_gilt_auch_auf_dem_geteilten_tablet")
    assert r["einst"] == {"marker": True, "kegel": False, "spur": False, "bilder": True}


# ── Die Antwort des Hubs ────────────────────────────────────────────────────


@braucht_node
def test_die_antwort_des_hubs_wird_geprueft_und_geklemmt():
    r = szene("antwort_wird_geprueft_und_geklemmt")
    assert r["anzahl"] == 2
    assert r["erste"]["id"] == "camera.eingang" and r["erste"]["ort"]["etageName"] == "Erdgeschoss"
    assert r["erste"]["bewegung"] == {"aktiv": True, "vorS": 4}
    # Keine Liste, kein Objekt, nichts: keine Lage (die letzte bleibt stehen und altert aus).
    assert r["keineListe"] is None and r["keinObjekt"] is None and r["nichts"] is None
    # Nur ``camera.``-Kennungen; Doppelte einmal; ein ``1`` ist kein ``true``.
    assert r["wildIds"] == ["camera.ok", "camera.zwei"]
    assert r["wildBilder"] is False and r["wildGeteilt"] is False and r["wildBild"] is False
    assert r["wildLage"] == "offline" and r["wildName"] == 80
    # Unbekannte Arten fallen weg; ein Ort ohne Zahl ist kein Ort; Namen sind Text.
    assert r["wildErkannt"] == [{"art": "person", "aktiv": False, "vorS": None}]
    assert r["wildOrt"] is None and r["wildBlick"] == ["a"]
    assert r["wildZweiOeffnung"] == 360 and r["wildZweiReichweite"] == 0.1
    assert r["wildZweiFach"] == [[1, 1], [2, 2], [3, 3], [4, 4]]
    # Eine Folge nennt nur Kameras, die da sind.
    assert [(s["von"], s["nach"]) for s in r["wildSpur"]] == [("camera.ok", "camera.zwei")]


@braucht_node
def test_abzeichen_verschwinden_nach_fuenf_minuten_auch_wenn_keine_antwort_mehr_kommt():
    r = szene("abzeichen_und_texte")
    assert [a[0] for a in r["frisch"]] == ["person", "vehicle", "animal"]  # laufende zuerst, dann nach Alter
    assert [a[0] for a in r["nachDreissig"]] == ["person", "vehicle"]
    assert [a[0] for a in r["nachZehnMinuten"]] == ["person"]  # nur, was noch läuft
    assert r["zeile"] == "Person erkannt" and r["ruhig"] == "Ruhig" and r["bewegung"] == "Bewegung"
    assert r["bewegungAlt"] == "Bewegung vor 45 s" and r["bewegungZuAlt"] == "Ruhig"
    assert r["offline"] == "Meldet sich gerade nicht" and r["privat"].startswith("Privatmodus")


@braucht_node
def test_das_alter_wird_in_worten_gesagt_und_unsinn_gibt_nichts():
    r = szene("abzeichen_und_texte")
    assert r["alter"] == [
        "eben", "eben", "vor 5 s", "vor 12 s", "vor 89 s", "vor 2 Min.", "vor 5 Min.",
        "vor 90 Min.", "vor 2 Std.", "vor 6 Std.", "", "", "",
    ]


@braucht_node
def test_die_spur_sagt_ehrlich_dass_sie_nur_eine_reihenfolge_ist_und_kein_weg():
    r = szene("abzeichen_und_texte")
    assert r["kette"] == "Garten → Flur → Eingang"
    # Zwei Teilstücke, die nicht zusammenhängen, stehen hintereinander statt als erfundener Weg.
    assert r["ketteGetrennt"] == "A → B → C → D"
    assert r["keineKette"] == ""
    assert "Reihenfolge" in r["hinweis"] and "kein gemessener Weg" in r["hinweis"]


# ── Projektion ──────────────────────────────────────────────────────────────


@braucht_node
def test_der_marker_sitzt_dort_wo_die_buehne_den_punkt_hinwirft_mit_der_ist_hoehe_der_etage():
    r = szene("marker_und_kegel_nach_der_projektion")
    assert r["normal"] == {"x": 200, "y": 450, "vor": True}
    # Das Obergeschoss rechnet mit seiner Ist-Höhe (2,6 m), nicht mit dem Ziel der Ansicht.
    assert r["obergeschoss"]["y"] == 300 and abs(r["obergeschoss"]["x"] - 460) < 1e-6


@braucht_node
def test_in_alle_etagen_und_auf_anderen_etagen_gibt_es_weder_marker_noch_kegel():
    r = szene("marker_und_kegel_nach_der_projektion")
    for nichts in ("alleEtagen", "andereEtage", "unsichtbar", "ohneBasis", "ohneOrt", "kegelAlleEtagen"):
        assert r[nichts] is None, nichts


@braucht_node
def test_ein_punkt_hinter_der_kamera_weit_draussen_oder_nicht_endlich_wird_nicht_gezeichnet():
    r = szene("marker_und_kegel_nach_der_projektion")
    for nichts in ("hinterDerKamera", "weitDraussen", "kaputteZahl", "kegelHinten", "kegelZuWenig"):
        assert r[nichts] is None, nichts
    assert len(r["kegel"]) == 3


# ── Wann gefragt, wann geschlossen ──────────────────────────────────────────


@braucht_node
def test_die_rechnungen_zu_abfrage_leerlauf_ziehen_und_fenster():
    r = szene("wann_gefragt_wird")
    assert r["ersteFrageImmer"] is True and r["allesAus"] is False
    assert r["marker"] and r["wand"] and r["blatt"]
    assert r["weiterNachPause"] and r["weiterNieGefragt"] and not r["weiterZuFrueh"] and r["weiterGenug"]
    assert not r["leerlaufNein"] and r["leerlaufJa"] and not r["leerlaufGiltNicht"]
    assert not r["bewegtErstes"] and r["bewegtDicht"] and not r["bewegtRuhig"]
    assert r["fensterNormal"]["unten"] == 108 and r["fensterNormal"]["kompakt"] is False
    assert r["fensterNiedrig"]["maxHoehe"] == 310
    assert r["fensterOhneDock"]["unten"] == 112 and r["fensterLeer"]["kompakt"] is True


@braucht_node
def test_die_texte_zu_einem_fehlenden_bild_sind_deutsch_und_gekuerzt():
    r = szene("wann_gefragt_wird")
    assert r["fehler409"] == "Die Kamera ist im Privatmodus."
    assert r["fehler403"].startswith("Im Testmodus")
    assert r["fehler404"] == "Diese Kamera ist nicht mehr da."
    assert r["fehler502"] == r["fehlerNetz"] == "Das Bild kommt gerade nicht."
    assert r["fehlerSatzLang"] == 160


@braucht_node
def test_ein_bild_holt_nur_wer_es_zeigt_und_ins_protokoll_kommt_nur_wer_ein_bild_zeigt():
    r = szene("welche_kameras_ein_bild_holen_und_ins_protokoll_kommen")
    assert r["zu"] == [] and r["ohneDaten"] == []
    assert [z["id"] for z in r["wand"]] == ["camera.eingang", "camera.garten"]
    assert {z["breite"] for z in r["wand"]} == {320}
    # Bilder aus oder dem Konto verwehrt: nichts holen, nichts melden.
    for nichts in ("wandBilderAus", "wandKeineBilder", "protOhneBilder", "protBilderAus"):
        assert r[nichts] == [], nichts
    # Eine Kamera ohne Bild (offline, privat) wird nicht abgerufen und nicht gemeldet.
    assert [z["id"] for z in r["wandEineOffline"]] == ["camera.eingang"]
    assert r["protWandOffline"] == ["camera.eingang"] and r["blattOffline"] == []
    # Das Blatt holt nur seine Kamera, in der grossen Breite, und die Wand pausiert dann.
    assert r["blatt"] == [{"id": "camera.garten", "breite": 960}] and r["blattFremd"] == []
    assert r["protBlatt"] == ["camera.eingang"]
    assert r["vieleWand"] == 16
    # Die Breiten sind feste Stufen des Hubs (320/640/960/1280), die Takte die zugesagten.
    assert r["breiten"] == [320, 960, 3000, 1500]


# ── Verhalten gegen die Attrappe der Bühnenhilfe ────────────────────────────


@braucht_node
def test_einrichten_meldet_knopf_takte_ebenen_und_den_haken_ohne_etwas_anzufragen():
    r = szene("einrichten_meldet_knopf_takte_ebenen_und_den_haken")
    assert r["knopf"] == "Kamerablick"
    assert r["takte"] == {"kamera-lage": 5000, "kamera-bilder": "fn"}
    assert r["ebenen"] == {"kamera-faecher": "vor", "kamera-marker": "oben", "kamera-fenster": "oben"}
    assert r["haken"] == "function"
    assert r["anfragenBeimStart"] == 0
    # Auch kein Hörer am Fenster: Er hängt nur an einem Wandgerät mit offener Wand.
    assert r["hoererBeimStart"] == 0


@braucht_node
def test_die_erste_frage_stellt_immer_und_danach_nur_wenn_etwas_gezeigt_wird():
    r = szene("die_erste_frage_stellt_immer_und_danach_nur_wenn_etwas_gezeigt_wird")
    assert r["nachErster"] == 1 and r["nachMarker"] == 2
    assert r["markerAn"] is True and r["markerJetzt"] is False
    # Marker aus und zugeklappt: die Takte fragen nicht mehr.
    assert r["nachSchweigen"] == r["vorSchweigen"]


@braucht_node
def test_die_wand_holt_bilder_nur_offen_und_meldet_das_oeffnen_genau_einmal():
    r = szene("wand_holt_bilder_nur_offen_und_meldet_das_oeffnen_genau_einmal")
    assert r["zu"] == 0
    assert r["protokoll"] == [{"kameras": ["camera.eingang", "camera.garten"], "wie": "wand"}]
    assert r["weitereProtokolle"] == 1  # zwei Bildrunden und drei neue Lagen, ein Protokolleintrag
    assert r["bilderPfade"] == ["kamerabild/camera.eingang?breite=320", "kamerabild/camera.garten?breite=320"]
    assert r["bilderAnzahl"] == 4
    assert r["frist"] == {"alsBlob": True, "frist": 8000}
    assert r["mitZugangInAdresse"] is False
    assert r["takteMs"] == 3000


@braucht_node
def test_nach_dem_schliessen_der_wand_sind_alle_bilder_freigegeben():
    r = szene("wand_holt_bilder_nur_offen_und_meldet_das_oeffnen_genau_einmal")
    assert r["nachZuBilder"] == 0 and r["bitmapsOffen"] == 0 and r["geschlossen"] == 4


@braucht_node
def test_das_blatt_holt_nur_seine_kamera_im_schnellen_takt_und_meldet_je_oeffnen_einmal():
    r = szene("das_blatt_holt_nur_seine_kamera_im_schnellen_takt_und_meldet_einmal")
    # «Livebild öffnen» von NeonPlan: nur eine bekannte Kamera wird übernommen.
    assert r["uebernommen"] is True and r["fremd"] is False and r["unbekannt"] is False
    assert r["seither"] == ["kamerabild/camera.garten?breite=960"]
    assert r["blattKameras"] == [["camera.garten"]]
    assert r["nachZweitem"] == 1  # dasselbe Blatt noch einmal: kein zweiter Eintrag
    assert r["nachAnderem"] == 2  # eine andere Kamera: ein neuer
    assert r["takt"] == 1500 and r["blattId"] == "camera.eingang"


@braucht_node
def test_ohne_bilderlaubnis_gibt_es_nie_eine_anfrage_nach_einem_bild_oder_ein_protokoll():
    """Das Probierkonto bekommt vom Hub ``bilder: false``: Marker ja, Bild nein - und der
    Browser fragt gar nicht erst (ein 403 würde die Brücke als Zutrittsverlust deuten)."""
    r = szene("ohne_bilderlaubnis_gibt_es_nie_eine_anfrage_nach_einem_bild_oder_ein_protokoll")
    assert r["pfade"] == ["kameras"]
    assert r["hinweisWand"] == r["platzhalter"] == "Im Testmodus zeigt der Hub keine Kamerabilder."
    assert r["markerBleiben"] == 2


@braucht_node
def test_bilder_aus_auf_diesem_geraet_holt_nichts_und_beim_einschalten_steht_das_oeffnen_im_protokoll():
    r = szene("bilder_aus_auf_diesem_geraet_holt_nichts_und_schreibt_nichts_ins_protokoll")
    assert r["ohne"] == ["kameras"]
    assert r["danach"] == [
        "kamerabild/camera.eingang?breite=320", "kamerabild/camera.garten?breite=320", "kamerazugriff",
    ]
    assert r["gespeichert"][-1]["bilder"] is True


@braucht_node
def test_ein_geteiltes_tablet_zeigt_marker_kegel_spur_und_bilder_nicht_von_selbst():
    r = szene("ein_geteiltes_tablet_zeigt_nichts_von_selbst")
    assert r["geteilt"] is True and r["leerlaufGilt"] is True
    assert r["einst"] == {"marker": False, "kegel": False, "spur": False, "bilder": False}
    assert r["sichtbarMarker"] == 0
    assert r["neueAnfragen"] == 0  # auch keine Abfrage mehr, solange nichts gezeigt wird


@braucht_node
def test_ein_wandgeraet_schliesst_wand_und_blatt_nach_drei_minuten_ohne_beruehrung():
    r = szene("ein_wandgeraet_schliesst_wand_und_blatt_nach_drei_minuten_ruhe")
    assert r["offen"]["wand"] is True and r["offen"]["blatt"] == "camera.garten"
    assert r["offen"]["hoerer"] == 5  # nur dort und nur solange offen
    assert r["fast"]["wand"] is True
    assert r["nachBeruehrung"]["wand"] is True  # die Berührung hat die Uhr zurückgestellt
    assert r["zu"] == {"wand": False, "blatt": None, "bilder": 0}
    assert r["leerlauf"] == 1 and r["hoererNachZu"] == 0


@braucht_node
def test_ein_gewoehnliches_geraet_schliesst_die_wand_nie_von_selbst_und_haengt_nichts_ans_fenster():
    r = szene("ein_gewoehnliches_geraet_schliesst_die_wand_nie_von_selbst")
    assert r["wand"] is True
    assert r["hoererOffen"] == 0 and r["hoererZu"] == 0


@braucht_node
def test_ruhen_schliesst_alles_gibt_bilder_frei_und_weiter_fragt_neu():
    r = szene("ruhen_schliesst_alles_gibt_bitmaps_frei_und_weiter_holt_die_lage_neu")
    assert r["vorher"]["wand"] is True and r["vorher"]["offeneBitmaps"] == 1
    assert r["nach"] == {"wand": False, "blatt": None, "bilder": 0, "hatDaten": False}
    assert r["nachRuhenOffeneBitmaps"] == 0 and r["hoererNachRuhen"] is False
    assert r["weiterFragt"] == 1


@braucht_node
def test_ein_verborgenes_haus_fragt_nicht_und_ende_traegt_alles_ab():
    r = szene("ein_verborgenes_haus_fragt_nicht_und_ende_traegt_alles_ab")
    assert r["verborgen"] == []  # null Anfragen im verborgenen Rahmen, auch bei offener Wand und offenem Blatt
    assert r["wieder"] == ["kamerabild/camera.garten?breite=960"]  # sichtbar: das Blatt holt sein Bild
    assert r["takteNachEnde"] == [] and r["hakenNachEnde"] is None and r["hoerer"] == 0


@braucht_node
def test_eine_spaete_antwort_gibt_ihr_bild_frei_statt_in_ein_geleertes_fenster_zu_schreiben():
    r = szene("eine_spaete_antwort_schreibt_nicht_in_ein_geleertes_fenster")
    assert r["offeneBitmaps"] == 0 and r["bilder"] == 0


@braucht_node
def test_ein_konto_ohne_kameras_bekommt_keinen_knopf_und_keinen_marker():
    """Ein Kind ohne Raumliste: Der Hub nennt keine Kamera, und das Dock zeigt keinen Knopf,
    der nur eine leere Wand öffnete. Vor der ersten Antwort bleibt der Knopf stehen."""
    r = szene("ein_konto_ohne_kameras_bekommt_keinen_knopf_und_keinen_marker")
    assert r["vorDerAntwort"] in (False, None, 0) or not r["vorDerAntwort"]
    assert r["ohne"] == {"verborgen": True, "marker": 0}
    assert r["mit"] == {"verborgen": False, "kameras": 2}


@braucht_node
def test_je_kamera_ein_marker_und_keiner_in_alle_etagen_oder_auf_anderen_etagen():
    r = szene("marker_folgen_dem_haus_und_ein_marker_pro_kamera")
    assert r["eins"] == r["zwei"] == [2, 2] and r["knoten"] == 2  # kein Knoten mehr bei jeder Zeichnung
    assert r["alleEtagen"] == [2, 0] and r["andereEtage"] == [2, 0]
    # Die Mitte des Markers liegt auf dem Punkt der Bühne (100/550); der Knopf ist 44 px gross.
    assert r["transform"] == "translate(78.0px,528.0px)"
    assert r["beschriftung"] == "Eingang: Person erkannt"
    assert r["plakette"] == "Person" and r["plakettenStil"] == "block"


@braucht_node
def test_kegel_und_spur_ruhen_beim_ziehen_die_marker_nicht():
    r = szene("kegel_und_spur_ruhen_waehrend_des_ziehens_die_marker_nicht")
    assert r["ersteZeichnung"] == 1 and r["beimZiehen"] == 1  # dicht hintereinander: nicht neu gezeichnet
    assert r["nachRuhe"] == 2  # nach einer Pause wieder
    assert r["markerWaehrendDesZiehens"] == 2


# ── Zweite Runde: Protokoll, Bildalter, Sperre, Fenster ─────────────────────


@braucht_node
def test_bild_und_protokoll_nehmen_ihre_kameras_aus_derselben_liste_wie_die_kacheln():
    """Bei mehr als sechzehn Kameras und Ausfällen darunter holte die Seite früher Bilder und meldete
    Zugriffe für Kameras, die keine Kachel hatte (die Kacheln nahmen die ersten 16 aller Kameras, die
    Ziele die ersten 16 mit Bild)."""
    r = szene("neue_reine_rechnungen")
    assert r["kacheln"] == 16
    assert r["zieleAlleAufKacheln"] and r["protAlleAufKacheln"]
    assert r["zieleAnzahl"] == r["protAnzahl"] == 15  # eine der ersten sechzehn hat kein Bild
    assert r["ohneDaten"] == []


@braucht_node
def test_was_noch_zu_melden_ist_und_was_auf_eine_antwort_des_hubs_folgt():
    r = szene("neue_reine_rechnungen")
    assert r["offen"] == ["camera.a", "camera.c"] and r["offenNichts"] == []
    # Ein kaputtes Netz, ein Fehler des Hubs und eine Bremse werden wiederholt; eine Absage, die
    # sich nicht bessert, nicht (sonst fragte jeder Takt von vorn).
    ausgang = dict(zip([200, 404, 409, 413, 422, 0, 401, 403, 429, 500, 502, 503, 204, None], r["ausgang"], strict=True))
    assert {k: v for k, v in ausgang.items() if v == "fertig"} == {200: "fertig"}
    assert [c for c, v in ausgang.items() if v == "aufgeben"] == [404, 409, 413, 422]
    assert r["versuche"] == 3


@braucht_node
def test_ein_geteiltes_tablet_ist_erst_freigegeben_wenn_dort_etwas_gewaehlt_wurde():
    r = szene("neue_reine_rechnungen")
    # Normales Gerät, geteiltes ohne Wahl, geteiltes mit einer Wahl, geteiltes mit lauter «aus» (auch das ist eine Wahl).
    assert r["frei"] == [True, False, True, True]


@braucht_node
def test_das_alter_eines_bildes_wird_ab_acht_sekunden_gesagt_und_ab_fuenfzehn_wird_es_gedaempft():
    r = szene("neue_reine_rechnungen")
    assert r["schwellen"] == [8000, 15000]
    ohne, knapp, genau, gedaempft, zukunft, unsinn = r["alter"]
    assert ohne == zukunft == unsinn == {"alterS": 0, "alt": False, "abgeblendet": False}
    assert knapp["alt"] is False and genau["alt"] is True and genau["abgeblendet"] is False
    assert gedaempft["alt"] is True and gedaempft["abgeblendet"] is True
    assert r["alterSatz"] == "Das Bild ist von vor 12 s. Ein neues kommt gerade nicht."
    # Nennt der Hub einen Grund, steht er da - der allgemeine Satz nicht noch einmal daneben.
    assert r["alterSatzGrund"] == "Das Bild ist von vor 40 s. Von dieser Kamera gibt es gerade kein Bild."
    assert r["alterSatzOhneZahl"].startswith("Das Bild ist nicht mehr frisch.")


@braucht_node
def test_das_blatt_geht_auf_dem_telefon_mit_livebild_oeffnen_nach_oben_und_endet_ueber_dem_raumblatt():
    """Das Raumblatt von NeonPlan liegt dann unten und über unserem Blatt (gemessen bei 390 x 844:
    vom Blatt sah man den Titel und 25 px des Bildes). Das Raumblatt belegt die unteren 44 Prozent der
    Bühne (gemessen: oben 295 von 673 px), das Blatt endet bei 42 Prozent."""
    r = szene("neue_reine_rechnungen")
    assert r["lageTablet"]["oben"] == "12px" and r["lageTablet"]["links"] == "50%"
    assert r["lageTabletLinks"]["links"] == "12px" and r["lageTabletLinks"]["transform"] == "none"
    assert r["lageTelefon"]["unten"] == "112px" and r["lageTelefon"]["oben"] == "auto"
    assert r["lageTelefonLinks"]["oben"] == "12px" and r["lageTelefonLinks"]["unten"] == "auto"
    assert r["lageTelefonLinks"]["maxHoehe"] == 342  # 42 Prozent von 844 minus Rand: endet über dem Raumblatt
    assert r["lageTelefonLinksNiedrig"]["maxHoehe"] == 120  # nie weniger als etwas Lesbares


@braucht_node
def test_der_marker_ist_ein_ziel_von_44_pixeln_mit_einem_kreis_von_30():
    r = szene("neue_reine_rechnungen")
    assert r["markerZiel"] == [44, 30]
    b = szene("blatt_wand_und_marker_liegen_dem_finger_und_dem_raumblatt_nicht_im_weg")
    assert "width:44px;height:44px" in b["markerStil"] and b["markerKinder"] == 2  # Kreis, Abzeichen


@braucht_node
def test_nur_kennungen_im_muster_des_hubs_kommen_aus_der_antwort_in_die_seite():
    """Kennungen sind Namen von Knoten im Dokument und Teil von Adressen: ein Schrägstrich, ein Leerzeichen,
    Grossbuchstaben, ein Umlaut oder ein Punkt am Ende gehören nicht dazu; 80 Zeichen nach «camera.» sind die Grenze."""
    r = szene("neue_reine_rechnungen")
    assert r["kennungen"] == [len("camera.ok_1"), len("camera.") + 80]


@braucht_node
def test_ein_geteiltes_tablet_zeigt_die_wand_ohne_wahl_leer_und_kein_blatt():
    """Entscheid des Hausherrn: Auf dem geteilten Wandtablet ist die Kamerawand standardmässig aus. Marker,
    Kegel und Bilder waren es schon, die Wand selbst nannte aber alle Kameras mit «Person erkannt»."""
    r = szene("ein_geteiltes_tablet_zeigt_in_der_wand_ohne_wahl_weder_namen_noch_zustand")
    assert "Eingang" not in r["vorher"]["text"] and "Garten" not in r["vorher"]["text"]
    assert "Person" not in r["vorher"]["text"] and "Tier" not in r["vorher"]["text"]
    assert "Auf diesem Gerät einschalten" in r["vorher"]["text"] and r["vorher"]["sperre"] == "block"
    # Auch «Livebild öffnen» öffnet kein Blatt, und der Haken gibt die Kamera der Brücke zurück.
    assert r["hakenAbgelehnt"] is False and r["blattDa"] is False and r["blattId"] is None
    assert r["nachTakt"] == 0, "eine gesperrte Wand fragt den Hub nicht im Takt"
    # Genau die eine erste Frage (sie klärt, dass das Gerät geteilt ist). Ein Tipp auf den Knopf fragt nicht
    # noch einmal nach Namen, die die Wand gar nicht zeigt - auch nicht, wenn die Lage älter als vier
    # Sekunden ist. Nach einer Pause ist die Lage vergessen: eine neue erste Frage, danach wieder keine.
    assert r["lagen"] == {"nachStart": 1, "nachOeffnen": 1, "nachPause": 2, "nachPauseOeffnen": 2, "nachWeiter": 2}
    # Einschalten: alle vier Schalter, gespeichert wie eine Wahl; danach die Kameras, das Protokoll, die Bilder.
    assert r["nachher"]["gewaehlt"] == {"marker": True, "kegel": True, "spur": True, "bilder": True}
    assert r["nachher"]["gespeichert"] == [r["nachher"]["gewaehlt"]]
    assert "Eingang" in r["nachher"]["text"] and "Garten" in r["nachher"]["text"]
    assert r["nachher"]["protokoll"] == ["wand"] and r["nachher"]["bilder"] is True
    assert r["nachher"]["hakenNun"] is True


@braucht_node
def test_eine_verlorene_meldung_ins_protokoll_wird_wiederholt_aber_nicht_endlos_und_nicht_bei_absage():
    r = szene("eine_verlorene_meldung_wird_wiederholt_und_eine_hoffnungslose_nicht")
    assert r["sofortGut"]["posts"] == 1
    # Zweimal kein Netz oder 503, dann geht es: drei Versuche, dann Ruhe (kein vierter in den weiteren Takten).
    assert r["zweimalKeinNetz"]["posts"] == 3 and r["zweimal503"]["posts"] == 3
    # Immer kein Netz: höchstens drei, nicht jeder Takt.
    assert r["immerKeinNetz"]["posts"] == 3
    # Eine Absage, die sich nicht bessert (404, 422), wird nicht wiederholt.
    assert r["immer404"]["posts"] == 1 and r["immer422"]["posts"] == 1


@braucht_node
def test_wand_zu_und_wieder_auf_steht_zweimal_im_protokoll_und_eine_spaete_kamera_wird_nachgemeldet():
    """Je Öffnen eine Meldung - und die Kamera, die erst nach dem Öffnen online kam (Bild ist da), steht
    ebenfalls darin, die erste nicht noch einmal."""
    r = szene("wand_zu_und_wieder_auf_steht_zweimal_im_protokoll_und_eine_spaete_kamera_wird_nachgemeldet")
    assert r["erste"] == [["wand", ["camera.eingang"]]]
    assert r["nachOnline"] == [["wand", ["camera.eingang"]], ["wand", ["camera.garten"]]]
    assert r["nochEinTakt"] == 2
    assert r["nachWiederAuf"][2] == ["wand", ["camera.eingang", "camera.garten"]]
    assert len(r["nachWiederAuf"]) == 3


@braucht_node
def test_ein_altes_bild_im_blatt_sagt_sein_alter_wird_gedaempft_und_eine_absage_mit_grund_wirft_es_weg():
    """Fiel der Hub oder der Controller aus, blieb das letzte Standbild stehen und sah wie ein Livebild
    aus (gemessen: nach neun Sekunden unverändert, nur die Meldezeile der Brücke warnte)."""
    r = szene("ein_altes_bild_sagt_sein_alter_und_wird_abgeblendet_eine_absage_mit_grund_wirft_es_weg")
    assert r["frisch"] == {"warnung": "none", "deckkraft": "1", "mitBild": 1}
    assert r["alt"]["warnung"] == "block" and r["alt"]["deckkraft"] == "1" and r["alt"]["mitBild"] == 1
    assert r["alt"]["text"] == "Das Bild ist von vor 9 s. Ein neues kommt gerade nicht."
    assert r["abgeblendet"] == {"warnung": "block", "deckkraft": "0.35"}
    assert r["wieder"] == {"warnung": "none", "deckkraft": "1"}
    # Eine Absage mit Grund ist kein Netzfehler: Was die Kamera eben noch zeigte, bleibt nicht stehen.
    assert r["privat"] == {"mitBild": 0, "offeneBitmaps": 0}


@braucht_node
def test_an_der_wand_steht_das_alter_in_der_zeile_und_das_alte_bild_wird_gedaempft():
    r = szene("an_der_wand_steht_das_alter_in_der_zeile_und_ein_altes_bild_ist_gedaempft")
    assert "Bild vor" not in r["frisch"]["zeile"] and r["frisch"]["deckkraft"] == "1"
    assert r["alt"]["zeile"].endswith("· Bild vor 9 s") and r["alt"]["deckkraft"] == "1"
    assert r["abgeblendet"]["deckkraft"] == "0.35"


@braucht_node
def test_schliesst_das_blatt_gibt_es_sein_grosses_bild_frei_auch_wenn_die_wand_offen_bleibt():
    """Mit geschlossener Wand räumte ``bilderLeeren`` ohnehin alles auf - der Zweig im Blatt selbst
    fiel nie auf. Hier bleibt die Wand offen, und nur das grosse Bild des Blatts muss zugehen."""
    r = szene("schliesst_das_blatt_gibt_es_sein_grosses_bild_frei_obwohl_die_wand_offen_bleibt")
    assert r["mitBlatt"] == {"offen": 2, "bilder": 2}
    assert r["nachZu"] == {"offen": 1, "bilder": 1, "wand": True, "blatt": None}


@braucht_node
def test_ein_bild_das_erst_nach_dem_aufraeumen_fertig_entschluesselt_wird_wird_freigegeben():
    """Der Fall nach der Antwort, während ``createImageBitmap`` läuft (der andere, vor der Antwort,
    steht oben): Das Fenster ist weg, das Bild darf nirgends bleiben."""
    r = szene("ein_bild_das_nach_dem_aufraeumen_fertig_wird_wird_nicht_behalten")
    assert r == {"gemacht": 1, "offen": 0, "bilder": 0}


@braucht_node
def test_ein_bild_aus_einem_frueheren_lauf_wird_freigegeben_auch_wenn_ein_neuer_eintrag_dieselbe_kamera_zeigt():
    """Nach einer Pause und einem neuen Öffnen gibt es für dieselbe Kamera schon wieder einen Eintrag.
    Das alte, spät fertige Bild gehört nicht dorthin und nicht in einen verwaisten Eintrag, den niemand
    mehr aufräumt: Es muss zugehen. (Die Prüfung «gibt es den Eintrag noch?» allein erkennt das nicht.)"""
    r = szene("ein_altes_bild_aus_einem_frueheren_lauf_ueberschreibt_kein_neues")
    assert r["mitNeuem"] == {"offen": 1, "bilderMitBild": 1}
    assert r["nachAltem"] == {"offen": 1, "gemacht": 2, "bilderMitBild": 1}


@braucht_node
def test_auf_dem_telefon_tritt_die_wand_hinter_das_blatt_und_auf_niedrigen_fenstern_bleiben_die_schalter_in_einer_zeile():
    r = szene("blatt_wand_und_marker_liegen_dem_finger_und_dem_raumblatt_nicht_im_weg")
    # Mit «Livebild öffnen»: Blatt oben, endet über dem Raumblatt; die Wand ist solange weg (ihr Kopf
    # schaute sonst über dem Blatt hervor).
    assert r["telefon"]["wand"] == "none"
    assert r["telefon"]["blatt"] == {"top": "12px", "bottom": "auto", "maxHeight": "342px"}
    # Über den Marker: unten über dem Dock wie bisher.
    assert r["ueberMarker"]["blatt"] == {"top": "auto", "bottom": "112px"} and r["ueberMarker"]["wand"] == "none"
    # Blatt zu: die Wand ist wieder da - und zwar sofort, ohne dass die Bühne dazwischen neu zeichnet
    # (sonst blieb sie unsichtbar, obwohl der Knopf leuchtete und die Bilder weiterliefen).
    assert r["wiederDa"] == "" and r["wandNachBlatt"] == {"offen": True, "blatt": None}
    # Der Knopf bei offenem Blatt öffnet die Wand sichtbar und schliesst das Blatt, das sie verdeckt hätte.
    assert r["blattAllein"] == "camera.garten"
    assert r["wandBeiBlatt"] == {"blatt": None, "offen": True, "anzeige": ""}
    # Liegt die offene Wand hinter dem Blatt, zeigt der erste Tipp sie - er schliesst sie nicht unsichtbar.
    assert r["verborgen"] == {"blatt": "camera.garten", "offen": True, "anzeige": "none"}
    assert r["verborgenGetippt"] == {"blatt": None, "offen": True, "anzeige": ""}
    # Tablet: nebeneinander.
    assert r["tablet"] == {"wand": "", "blattLinks": "12px"}
    assert "nowrap" in r["niedrig"] and "nowrap" not in r["hoch"] and "wrap" in r["hoch"]
    # Im niedrigen Fenster liegen die Kacheln in einer Reihe, im hohen im umbrechenden Raster.
    assert r["gitterNiedrig"]["fluss"] == ["column"] and r["gitterHoch"] == ["row"]
    # Dasselbe für das Bild im Blatt: Im niedrigen Fenster (400 px Bühne) hat es eine Obergrenze und
    # steht eingepasst, im hohen nicht.
    assert r["bildNiedrig"]["passung"] == "contain" and r["bildNiedrig"]["maxHeight"].endswith("px")
    assert r["bildHoch"] == {"maxHeight": "", "passung": ""}


@braucht_node
def test_in_einem_niedrigen_fenster_bekommt_das_bild_eine_obergrenze_und_die_kacheln_liegen_in_einer_reihe():
    """Telefon quer (844 x 390): Das Fenster ist 193 px hoch, das Bild füllte mit 16:9 die ganze Breite
    (427 px) und die zweite Kachelreihe lag unter dem Rand - beides sah man nur durch Scrollen."""
    r = szene("neue_reine_rechnungen")
    assert r["bildHoehe"] == [None, 229, 123, 60, None]  # ab 300 px keine Grenze; sonst Kopf und Rand abgezogen, nie unter 60
    assert r["lageNiedrigQuer"]["maxHoehe"] == 193 and r["lageNiedrigQuer"]["bildMaxHoehe"] == 123
    assert r["gitterKompakt"]["gridAutoFlow"] == "column" and r["gitterKompakt"]["gridAutoColumns"] == "150px"
    assert r["gitterNormal"]["gridAutoFlow"] == "row" and "auto-fill" in r["gitterNormal"]["gridTemplateColumns"]


@braucht_node
def test_die_wand_tritt_nur_auf_dem_telefon_und_nur_hinter_ein_offenes_blatt_zurueck():
    r = szene("neue_reine_rechnungen")
    assert r["wandZurueck"] == [True, False, False, False]


@braucht_node
def test_geht_ein_fenster_am_selben_platz_auf_schliesst_sich_das_andere_in_beide_richtungen():
    """Wand und Wetterfenster lagen am selben Platz übereinander, und der Text des Wetterfensters
    schimmerte durch die Wand (gemessen bei 1180 x 820). Die Bühnenhilfe trägt die Schliesser ein."""
    r = szene("oeffnet_ein_fenster_am_selben_platz_schliesst_sich_das_andere")
    assert r["nachWand"]["wetterZu"] == 1 and r["nachWand"]["gruppen"] == ["kamera"]
    assert r["nachWetter"] == {"wand": False}
    assert r["nachBlatt"]["wetterZu"] == 2 and r["nachBlatt"]["blatt"] == "camera.garten"
    assert r["blattZu"] is None
    assert r["gruppenNachEnde"] == ["wetter"], "nach dem Ende steht kamera nicht mehr in der Gruppe"


@braucht_node
def test_das_blatt_zeigt_die_spur_nur_wenn_der_schalter_an_ist():
    r = szene("das_blatt_zeigt_die_spur_nur_wenn_der_schalter_an_ist")
    assert r["an"] == {"kopf": "block", "text": True}
    assert r["aus"] == {"kopf": "none", "text": False}


# ── Das Paket: Namen, Wächter, Verdrahtung ──────────────────────────────────

GESPERRT = (
    "setWeather", "setScreens", "setSound", "lookThrough", "setAnchors",
    "camera-look", "camera-wall", "frame_source", "license/get", "packs/list", "pictures",
)


def test_kamera_js_beruehrt_keine_gesperrte_funktion_von_neonplan():
    for name in GESPERRT:
        assert name not in KAMERA, name
    assert not re.search(r"viewer\s*\.\s*(weather|screens|sound|anchors)\b", KAMERA)


def test_kamera_js_nennt_keinen_bezahlnamen_und_keinen_gesperrten_menuepunkt_als_beschriftung():
    for name in ("Kamera-Cockpit", "Bildschirme live", "Wetter draussen", "Durchsagen-Modul", "Klang & Kino"):
        assert name not in KAMERA, name
    gesperrt = {"Kameras", "Spur", "Wetter", "Zeitreise", "Durch die Kamera schauen"}
    beschriftungen = re.findall(r"""(?:name|titel|textContent|aria-label)\s*[:=]\s*['"`]([^'"`]+)['"`]""", KAMERA)
    beschriftungen += re.findall(r"""\bel\(\s*'[a-z]+'\s*,\s*(?:'[^']*'|`[^`]*`)\s*,\s*'([^']+)'""", KAMERA)
    beschriftungen += re.findall(r"""\[\s*'[a-z]+'\s*,\s*'([^']+)'\s*\]""", KAMERA)
    for b in beschriftungen:
        assert b.strip() not in gesperrt, b
    # Die Wand und das Blatt tragen eigene Namen.
    assert "'Kamerablick'" in KAMERA and "'Zuletzt bewegt'" in KAMERA and "'Im Blickfeld'" in KAMERA


def test_der_dock_knopf_heisst_kamerablick_und_die_gruppe_homepilot():
    assert "name: 'Kamerablick'" in KAMERA
    assert "dockKnopf('kamerablick'" in KAMERA
    assert "HomePilot" in BUEHNE


def test_kamera_js_ist_in_beiden_listen_eingetragen_und_der_schluessel_in_der_whitelist():
    assert "['kamera.js', () => import('./kamera.js')]" in BRUECKE
    routen = (PAKET.parent / "api" / "routes" / "haus3d.py").read_text(encoding="utf-8")
    assert '"kamera.js"' in routen
    assert "'homepilot.haus3d.kamera'" in BUEHNE
    assert "export const SPEICHER_KEY = 'homepilot.haus3d.kamera'" in KAMERA


def test_der_einstellungsschluessel_steht_in_der_uebersicht_der_einstellungen():
    text = (DOKU / "einstellungen.md").read_text(encoding="utf-8")
    assert "homepilot.haus3d.kamera" in text


def test_kamera_js_hat_keine_eigene_schleife_und_keine_eigene_sichtbarkeitspruefung():
    """Die gemeinsame Grundlage der Stufe 1: ein Taktgeber, eine Bildschleife, ein Dock."""
    for roh in ("requestAnimationFrame", "setInterval", "IntersectionObserver", "visibilitychange", "visibilityState"):
        assert roh not in KAMERA, roh
    assert "takt('kamera-lage', ABFRAGE_MS" in KAMERA
    assert "takt('kamera-bilder'" in KAMERA
    assert "anfrage('kameras'" in KAMERA and "anfrage('kamerazugriff'" in KAMERA
    assert "`kamerabild/${ziel.id}?breite=${ziel.breite}`" in KAMERA


def test_kamera_js_laesst_kein_bild_ins_dokument_ausser_auf_einer_zeichenflaeche():
    """Die Seite erlaubt Bilder nur von sich selbst, ``data:`` und ``blob:`` - und der Wächter
    verbietet ein ``img``-Element. Das Bild geht darum über ``createImageBitmap`` auf ein
    ``canvas``; eine Blob-Adresse entsteht nie (also muss auch keine freigegeben werden)."""
    assert "createImageBitmap(" in KAMERA
    assert "URL.createObjectURL" not in KAMERA and "createObjectURL" not in KAMERA
    assert "createElement('img')" not in KAMERA and "el('img'" not in KAMERA
    assert re.search(r"\bsrc\b\s*=", KAMERA) is None
    # Die Bitmaps werden geschlossen, wo sie ersetzt oder verworfen werden.
    assert KAMERA.count(".close()") >= 1 and "bitmapFreigeben" in KAMERA


def test_kamera_js_haengt_den_zugang_nie_an_eine_adresse():
    assert "token" not in KAMERA.lower().replace("pointerdown", "")
    assert "?breite=" in KAMERA and "?token" not in KAMERA and "access_token" not in KAMERA


def test_kamera_js_liest_von_der_buehne_nur_was_die_buehnenhilfe_kennt():
    gelesen = set(re.findall(r"\bz\.(\w+)", KAMERA))
    assert gelesen <= {
        "etage", "etageSichtbar", "basis", "projiziere", "breite", "hoehe", "dpr",
    }, gelesen


def test_der_haken_fuer_livebild_oeffnen_gibt_nur_bekannte_kameras_frei():
    assert "werkzeug.beiMehrInfo(" in KAMERA
    assert "id.startsWith('camera.')" in KAMERA and "kameraVon(id)" in KAMERA
    # Und die Brücke bietet ihn an, ohne dass ein Haken die Meldezeile beim Ablehnen verschluckt.
    assert "mehrInfoHaken" in BRUECKE and "beiMehrInfo" in BRUECKE
