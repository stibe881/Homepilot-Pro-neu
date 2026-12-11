"""Die Bühnenhilfe der eigenen Erweiterungen (Punkt 784): ``buehne.js`` ohne Browser.

``tests/js/buehne_harness.mjs`` ersetzt Dokument, Uhr und das Engine-Objekt
von NeonPlan durch Attrappen - gerade genug, damit die Schleife läuft und jede
Szene beobachtbar ist. Die Uhr ist virtuell: «60 Sekunden verborgen» dauern
Millisekunden, und jeder Schritt wird gezählt.

Was das **nicht** misst: echtes Zeichnen, echte Layout-Flächen, Safari. Das
steht in ``docs/haus3d.md`` unter «Am Gerät zu prüfen»; die Messung im
Chromium (zwei Etagen, iPad- und Telefonfenster, display:none-Rahmen) liegt
im Bericht dieser Stufe.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

PAKET = Path(__file__).resolve().parents[1] / "homepilot" / "haus3d"
HARNESS = Path(__file__).resolve().parent / "js" / "buehne_harness.mjs"
BRUECKE = (PAKET / "bruecke.js").read_text(encoding="utf-8")

NODE = shutil.which("node")
braucht_node = pytest.mark.skipif(NODE is None, reason="node ist nicht installiert")


def szene(name: str) -> dict:
    lauf = subprocess.run(
        [NODE, str(HARNESS), str(PAKET / "buehne.js"), name],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr
    return json.loads(lauf.stdout.strip().splitlines()[-1])


@braucht_node
def test_buehne_js_ist_gueltiges_javascript_und_ein_modul():
    lauf = subprocess.run([NODE, "--check", str(PAKET / "buehne.js")], capture_output=True, text=True, check=False)
    assert lauf.returncode == 0, lauf.stderr


# ── Das Gerüst tut nichts, solange niemand darauf baut ──────────────────────


@braucht_node
def test_das_laden_der_datei_setzt_nichts_in_gang():
    """Die Brücke lädt ``buehne.js`` für jeden - auch dort, wo keine spätere
    Stufe darauf baut. Dann darf kein Zeitgeber, kein Bildabruf und kein Hörer
    entstehen: Das Gerüst ändert am Haus nichts."""
    ergebnis = szene("laden_ohne_nebenwirkung")
    assert ergebnis["vorher"] == ergebnis["nachher"]
    assert ergebnis["nachher"] == {"z": 0, "b": 0, "h": 0, "kinder": 0}
    assert ergebnis["diagnose"]["laeuft"] is False
    assert {
        "anmelden", "takt", "sichtbar", "dockKnopf", "ruhen", "weiter", "ende", "start",
        "probe", "anfrage", "blobMerken", "blobFreigeben", "ablage", "lesen", "speichern", "diagnose",
    } <= set(ergebnis["exporte"])


@braucht_node
def test_start_allein_startet_keine_schleife():
    ergebnis = szene("start_allein_startet_nichts")
    assert ergebnis["z"] == 0 and ergebnis["b"] == 0 and ergebnis["h"] == 0
    assert ergebnis["diagnose"]["gestartet"] is True
    assert ergebnis["diagnose"]["laeuft"] is False


@braucht_node
def test_eine_ebene_vor_dem_start_wartet_und_laeuft_danach_an():
    """Die Reihenfolge der Dateien in der Liste ist nicht zugesagt: Eine Stufe,
    die sich vor dem ``start`` der Hilfe meldet, geht nicht verloren."""
    ergebnis = szene("eine_ebene_vor_dem_start_wartet_und_laeuft_dann_an")
    assert ergebnis["vorher"] == {"zeichnungen": 0, "zeitgeber": 0, "bilder": 0}
    assert ergebnis["nachher"] >= 1


@braucht_node
def test_die_letzte_ebene_abmelden_stoppt_schleife_und_hoerer():
    ergebnis = szene("die_letzte_ebene_abmelden_stoppt_die_schleife_und_die_hoerer")
    assert ergebnis["laeuft"]["laeuft"] is True and ergebnis["laeuft"]["hoerer"] > 0
    assert ergebnis["danach"] == {"hoerer": 0, "laeuft": False, "zeitgeber": 0, "bilder": 0}


# ── Reine Hilfen ─────────────────────────────────────────────────────────────


@braucht_node
def test_die_reinen_hilfen_der_buehne():
    r = szene("reine_funktionen")
    assert r["probeGut"] is None
    assert r["probeNull"] == "viewer"
    # Jedes der acht Felder wird beim Fehlen mit eigenem Namen gemeldet.
    assert r["probeFehlt"] == {
        feld: feld
        for feld in ("camera", "devices", "devicePins", "viewKey", "roomId", "floorId", "floorBase", "floors")
    }
    assert r["probeMatrix"] == "camera" and r["probeNan"] == "camera"
    assert r["probeEtage"] == "floors" and r["probeGeraet"] == "devices"
    assert r["probeBraucht"] == "weitere" and r["probeBrauchtDa"] is None
    # «Alle Etagen» im Haus mit mehreren Etagen: keine gewählt; mit einer: diese.
    assert r["alleEtagen"] is None and r["gewaehlt"] == "og" and r["einzige"] == "eg"
    # floorBase ist das Ziel (8,6), der Ist-Wert die gleitende Höhe (5).
    assert r["istBasis"] == 5 and r["zielBasis"] == 8.6 and r["basisUnbekannt"] is None
    assert r["gleitetRuhig"] is False and r["angekommenRuhig"] is True
    # Eine Etage, die NeonPlan auf 0,22 abblendet oder ausblendet, deckt nicht.
    assert r["deckt"] == [False, True, False, False]
    assert r["mitte"] == [400, 300, True] and r["rechtsOben"] == [800, 0]
    assert r["hinter"] == [False, True]
    assert r["sichtbar"] == {
        "ja": True, "nochUnbekannt": True, "verborgen": False,
        "keineBreite": False, "keineHoehe": False, "ausserhalb": False,
    }
    assert r["faellig"] == [False, True, True]
    assert r["stempel"] == [True, False, False, False, False, False, False]


# ── Ebenen: hängen, zeichnen, überleben, folgen ─────────────────────────────


@braucht_node
def test_eine_ebene_haengt_vor_den_pins_ohne_die_bedienung_zu_fangen_und_zeichnet_nur_bei_aenderung():
    r = szene("ebene_haengt_vor_den_pins_und_zeichnet_nur_bei_aenderung")
    # Über dem WebGL-Bild, unter Etagenkarten, Knöpfen und Pins (``.fp3d-labels``).
    assert r["reihenfolge"] == ["canvas.fp3d-canvas", "probe-ebene", "nav.fp3d-thumbs", "div.fp3d-labels"]
    assert "pointer-events:none" in r["zeigerEreignisse"]
    assert r["gehaengt"] == 1
    # Ein ruhendes Bild wird nicht neu gezeichnet; Kamera, Etage und «neu» zeichnen.
    assert r["nachDem"] == 1 and r["ruhend"] == 1
    assert r["bewegt"] == 2 and r["etagenwechsel"] == 3 and r["nachNeu"] == 4
    assert r["erster"]["breite"] == 800 and r["erster"]["hoehe"] == 600


@braucht_node
def test_ebenen_haengen_hinter_vor_und_ueber_dem_haus_in_dieser_reihenfolge():
    assert szene("ebene_schichten") == ["hinten", "fp3d-canvas", "vorn", "fp3d-thumbs", "fp3d-labels", "oben"]


@braucht_node
def test_ebene_und_dock_ueberleben_den_wechsel_vom_editor_zurueck_in_die_3d_ansicht():
    """Gemessen am echten Haus: Beim Wechsel Editor → 3D baut NeonPlan Ansicht,
    Bühne und Dock neu. Die Hilfe sieht nach, ob ihre Knoten noch im Dokument
    stehen, und hängt Ebene und Dock an die neuen - ``gehaengt`` wird erneut gerufen."""
    r = szene("ebene_ueberlebt_editor_nach_3d")
    assert r["vorher"] == {"an": True, "dock": 1, "zeichnungen": 1}
    assert r["dazwischen"] == {"buehne": False, "sichtbar": False}
    n = r["nachher"]
    assert n["anNeuer"] and n["nichtAnAlter"]
    assert n["dockNeu"] == 1 and n["dockAlt"] == 0
    assert n["gehaengt"] == 2 and n["zeichnungen"] == 2 and n["knopfDa"]


@braucht_node
def test_eine_ebene_rechnet_mit_der_ist_hoehe_der_etage_und_nie_mit_dem_ziel():
    """Gemessen: ``floorBase`` springt beim Etagenwechsel in einem Bild auf den
    Zielwert, die Etage gleitet rund eine Sekunde dorthin. Wer mit dem Ziel
    rechnet, schwebt eine Sekunde lang daneben. ``z.basis`` liest
    ``group.position.y``: Es stimmt in jedem Bild des Gleitens mit dem
    gezeichneten Haus überein."""
    r = szene("ebene_folgt_der_etage_mit_dem_ist_wert")
    assert r["gleichAmIst"] is True
    assert r["spruenge"] == 0, "z.basis darf nicht in einem Bild auf das Ziel springen"
    assert r["erstesRuhig"] is False
    assert r["amEnde"]["basis"] == pytest.approx(8.6) and r["amEnde"]["ruhig"] is True
    assert r["amEnde"]["etage"] == "og"


@braucht_node
def test_bei_alle_etagen_bekommt_die_ebene_keine_etage():
    """NeonPlan zeigt bei «Alle Etagen» im Mehr-Etagen-Haus keinen Pin (gemessen);
    eine Ebene soll dort auch nichts an ein Gerät heften."""
    r = szene("alle_etagen_heisst_keine_etage")
    assert r == {"mitEtage": "eg", "alle": None, "einzige": "eg"}


# ── Probe: Fehlt ein Feld, schalten sich die Ebenen still ab ────────────────


@braucht_node
@pytest.mark.parametrize(
    "feld",
    ["camera", "devices", "devicePins", "viewKey", "roomId", "floorId", "floorBase", "floors"],
)
def test_fehlt_ein_feld_der_oberflaeche_schalten_sich_die_ebenen_still_ab(feld):
    """Eine aufgefrischte Fassung von NeonPlan kann ein Feld umbenennen. Die
    Ebenen zeichnen dann nicht mit Werten aus dem Nichts (ein Pin am falschen
    Ort), sondern räumen auf und ruhen - mit einer einzigen Zeile in der
    Konsole."""
    r = szene("die_probe_nennt_jedes_der_acht_felder")[feld]
    assert r["abgeschaltet"] == feld
    assert r["neueZeichnungen"] == 0
    assert r["aufgeraeumt"] == ["probe"]


@braucht_node
def test_die_probe_meldet_einmal_und_die_ebenen_erholen_sich_wenn_das_feld_zurueckkommt():
    r = szene("ein_fehlendes_feld_schaltet_die_ebenen_still_ab")
    assert r["waehrend"] == {"zeichnungen": 0, "aufgeraeumt": ["probe"], "abgeschaltet": "floors", "warnungen": 1}
    assert r["spaeter"] == {"warnungen": 1, "zeichnungen": 0}
    assert r["erholt"] == {"abgeschaltet": None, "zeichnungen": 1}


@braucht_node
def test_ein_zusaetzliches_feld_das_nur_eine_ebene_liest_sperrt_nur_diese():
    r = szene("eine_ebene_mit_eigenem_fehlenden_feld_sperrt_nur_sich")
    assert r["a"] == 0 and r["b"] is True
    assert r["aAufgeraeumt"] == ["probe"]
    assert r["gesperrt"] == [["braucht-mehr", "weather"]]


# ── Sichtbar? und der Taktgeber ─────────────────────────────────────────────


@braucht_node
def test_im_verborgenen_rahmen_gibt_es_in_sechzig_sekunden_null_anfragen_und_null_zeichnungen():
    """Die Web-Fassung der App hält das Haus nach dem ersten Besuch mit
    display:none am Leben, und ``requestAnimationFrame`` läuft dort weiter
    (gemessen). Ohne Fläche gibt es weder Zeichnung noch Anfrage; die Schleife
    sieht nur einmal in der Sekunde nach. Die Gegenprobe im selben Aufbau,
    sichtbar, tut beides."""
    r = szene("im_verborgenen_rahmen_gibt_es_null_arbeit")
    assert r["verborgen"]["zeichnungen"] == 0
    assert r["verborgen"]["takte"] == 0
    assert r["verborgen"]["anfragen"] == 0
    assert r["verborgen"]["sichtbar"] is False
    assert r["verborgen"]["schritte"] <= 61, "nur ein Blick je Sekunde"
    assert r["sichtbar"]["sichtbar"] is True
    assert r["sichtbar"]["zeichnungen"] >= 1 and r["sichtbar"]["takte"] >= 10 and r["sichtbar"]["anfragen"] >= 10


@braucht_node
def test_jede_der_drei_ursachen_macht_das_haus_unsichtbar_und_haelt_die_takte_an():
    r = szene("nicht_sichtbar_ist_jede_der_drei_ursachen")
    assert r["sichtbarLaeuft"]["sichtbar"] is True and r["sichtbarLaeuft"]["takte"] >= 2
    ursachen = {e["ursache"]: e for e in r["ergebnisse"]}
    for name in ("hidden", "ausserhalb", "keine-flaeche"):
        assert ursachen[name]["neu"] == 0, name
        assert ursachen[name]["sichtbar"] is False, name
    assert ursachen["wieder-sichtbar"]["neu"] >= 5
    assert ursachen["wieder-sichtbar"]["sichtbar"] is True


@braucht_node
def test_der_taktgeber_haelt_die_takte_der_stufen_ein_und_startet_keinen_doppelt():
    """Kameras 5 s, Bildschirme 15 s, Wetter 120 s, Klang 5/30 s - EIN Geber.
    Die Schleife schläft in Schritten von 300 ms; ein Takt kommt also höchstens
    300 ms später, nie früher. Ein Auftrag, dessen Antwort nie kommt, wird nicht
    zum zweiten Mal gestartet, und ein werfender hält die übrigen nicht auf."""
    r = szene("der_taktgeber_haelt_jeden_takt_ein_und_startet_keinen_doppelt")
    n = r["nach60"]
    assert n["kamera"] in (11, 12)
    assert n["bildschirm"] in (4, 5)
    assert n["wetter"] == 1
    assert n["klang"] == 2
    assert n["haengend"] == 1
    assert 45 <= n["wirft"] <= 60
    assert r["klangOffen"] in (11, 12)
    # Ruhe: rund 3 Schritte je Sekunde, nicht 60.
    assert r["schritteGesamt120s"] < 600


@braucht_node
def test_ein_takt_laesst_sich_aendern_und_abmelden():
    r = szene("ein_takt_laesst_sich_aendern_und_abmelden")
    assert r["langsam"] == 4 and r["schnell"] >= 8
    assert r["nachAbmelden"] == 0
    assert r["diagnose"]["laeuft"] is False and r["zeitgeber"] == 0 and r["bilder"] == 0


@braucht_node
def test_eine_ruhende_ansicht_haelt_die_schleife_im_langsamen_takt():
    """Wandtablets schonen: Nach zwölf unveränderten Bildern fragt die Schleife
    nur noch alle 300 ms nach (rund 33 Schritte in 10 s statt 600)."""
    r = szene("ruhende_ansicht_haelt_die_schleife_im_langsamen_takt")
    assert r["schritteIn10s"] <= 40
    assert r["zeichnungen"] == 1


@braucht_node
def test_ein_zeigerereignis_weckt_die_schlafende_schleife_sofort():
    r = szene("ein_zeigerereignis_weckt_die_schlafende_schleife")
    assert r["zeichnungenNachWecken"] == 2
    assert {"pointerdown", "pointermove", "pointerup", "wheel", "touchstart", "keydown"} == set(r["arten"])


# ── Aufräumen ───────────────────────────────────────────────────────────────


@braucht_node
def test_ruhen_raeumt_auf_haelt_alles_an_und_weiter_nimmt_es_wieder_auf():
    """Zugang pausiert (Zeitfenster zu, Bremse, Seite verlassen): blob:-Adressen
    frei, Bilder und Verläufe im Seitenspeicher weg, Ebenen räumen auf und
    hängen nicht mehr an der Bühne, das Dock ist weg, keine Hörer, kein
    Zeitgeber - und 30 Sekunden lang weder Takt noch Zeichnung."""
    r = szene("abmelden_raeumt_alles_auf_und_haelt_die_schleife_an")
    assert r["vor"]["blobs"] == 2 and r["vor"]["ablageGroesse"] == 2 and r["vor"]["dock"] == 1
    g = r["gleich"]
    assert g["freigegeben"] == ["blob:a", "blob:b"]
    assert g["blobs"] == 0 and g["ablageGroesse"] == 0
    assert g["aufgeraeumt"] == ["pause"]
    assert g["wurzel"] == 0 and g["dock"] == 0
    assert g["hoerer"] == 0 and g["zeitgeber"] == 0 and g["bilder"] == 0
    assert g["laeuft"] is False and g["sichtbar"] is False
    assert r["still"] == {"takte": 0, "zeichnungen": 0}
    w = r["wieder"]
    assert w["wurzel"] == 1 and w["dock"] == 1 and w["knopfDa"] is True
    assert w["takte"] >= 2 and w["zeichnungen"] >= 1


@braucht_node
def test_ende_ist_endgueltig_und_spaetere_anmeldungen_tun_nichts():
    """Abgemeldet oder ohne Zutritt: alles weg - und was sich danach noch
    anmeldet (eine Antwort, die zu spät kommt), bekommt eine tote Hülle."""
    r = szene("abmelden_ist_endgueltig_und_spaetere_anmeldungen_tun_nichts")
    n = r["nach"]
    assert n["beendet"] is True
    assert n["ebenen"] == [] and n["takte"] == [] and n["knoepfe"] == []
    assert n["blobs"] == 0 and n["freigegeben"] == ["blob:a"]
    assert n["aufgeraeumt"] == ["abgemeldet"]
    assert n["hoerer"] == 0 and n["zeitgeber"] == 0 and n["bilder"] == 0
    assert n["dock"] == 0 and n["wurzeln"] == 0
    assert r["neueWurzel"] is None and r["neuerKnopf"] is None
    assert r["nochNichtsDa"] == {"takte": 0, "zeichnungen": 0, "diagnose": 0}
    assert r["zeitgeber"] == 0


@braucht_node
def test_blobs_werden_einzeln_freigegeben_und_doppeltes_freigeben_ist_harmlos():
    r = szene("blobs_lassen_sich_einzeln_freigeben_und_doppelt_ist_harmlos")
    assert r == {"freigaben": ["blob:a"], "blobs": 0}


@braucht_node
def test_eine_ebene_die_immer_wirft_wird_abgemeldet_und_die_uebrigen_laufen_weiter():
    r = szene("eine_ebene_die_immer_wirft_wird_abgemeldet_die_uebrigen_laufen")
    assert r["ebenen"] == ["brave-ebene"]
    assert r["bravZeichnungen"] >= 3
    assert r["boeseAufgeraeumt"] == ["abgemeldet"]


@braucht_node
def test_ein_einzelner_wurf_wird_beim_naechsten_bild_wiederholt():
    r = szene("ein_wurf_in_einer_ebene_wird_beim_naechsten_bild_wiederholt")
    assert r["ebenen"] == ["probe-ebene"] and r["zeichnungen"] == 1


# ── Dock ────────────────────────────────────────────────────────────────────


@braucht_node
def test_das_dock_ist_ohne_knopf_unsichtbar_und_haengt_im_overlay_von_neonplan():
    r = szene("das_dock_ist_leer_unsichtbar_und_haengt_im_overlay_von_neonplan")
    assert r["ohneKnopf"] == {"kinder": 0}, "ohne Knopf hängt auch keine Gruppe im Dock"
    assert r["imOverlay"] is True and r["ort"] == "dock"
    assert r["sichtbarMitKnopf"] == "flex"
    assert r["aufschrift"] == ["HomePilot", "Probe"]
    assert r["ariaLabel"] == "HomePilot"
    assert r["getippt"] == 1 and r["aktiv"] == "true"
    assert r["nachEntfernen"] == "none" and r["knoepfe"] == []


@braucht_node
def test_fehlt_das_dock_von_neonplan_haengt_eine_eigene_leiste_in_der_buehne():
    r = szene("ohne_overlay_von_neonplan_haengt_eine_eigene_leiste_in_der_buehne")
    assert r["ort"] == "leiste" and r["vorhanden"] is True
    assert "position:absolute" in r["stil"]


@braucht_node
def test_das_dock_haengt_auch_wenn_das_haus_verborgen_ist():
    """Sonst fehlte es, sobald das Haus wieder auftaucht."""
    assert szene("das_dock_haengt_auch_wenn_das_haus_verborgen_ist") == {"imDock": 1}


# ── Namen, Speicher, Anfragen ───────────────────────────────────────────────


@braucht_node
def test_ungueltige_namen_und_ebenen_werden_abgelehnt():
    r = szene("ungueltige_namen_und_ebenen_werden_abgelehnt")
    assert all(isinstance(wert, str) and wert for wert in r.values()), r


@braucht_node
def test_der_browser_speicher_steht_nur_fuer_schluessel_aus_der_festen_liste_offen():
    r = szene("der_speicher_kennt_nur_schluessel_aus_der_festen_liste")
    assert r["liste"] == []
    assert "SPEICHER_SCHLUESSEL" in r["lesen"] and "SPEICHER_SCHLUESSEL" in r["speichern"]


@braucht_node
def test_anfragen_gehen_nur_ueber_das_werkzeug_der_bruecke():
    r = szene("anfragen_gehen_nur_ueber_das_werkzeug_der_bruecke")
    assert "noch nicht gestartet" in r["ohneStart"]
    assert r["anfragen"] == [["stand", {"frist": 1000}]]


@braucht_node
def test_nur_der_erste_start_zaehlt():
    assert szene("eine_zweite_start_meldung_aendert_das_werkzeug_nicht") == {"a": 1, "b": 0}


# ── Die Verdrahtung in bruecke.js ───────────────────────────────────────────


def funktionskoerper(text: str, kopf: str) -> str:
    """Der Rumpf einer Funktion aus bruecke.js (rein, testbar)."""
    start = text.index(kopf)
    ende = text.index("\n}\n", start)
    return text[start:ende]


@pytest.mark.parametrize(
    ("funktion", "aufruf"),
    [
        ("function abgemeldet(", "erweiterungenRufen('ende', 'abgemeldet')"),
        ("function keinZutritt(", "erweiterungenRufen('ende', 'kein-zutritt')"),
        ("function pause(", "erweiterungenRufen('ruhen', 'pause')"),
        ("function gebremst(", "erweiterungenRufen('ruhen', 'bremse')"),
        ("function beimVerlassen(", "erweiterungenRufen('ruhen', 'verlassen')"),
        ("function standGekommen(", "erweiterungenRufen('weiter')"),
    ],
)
def test_jeder_weg_aus_dem_zugang_ruft_die_erweiterungen_zum_aufraeumen(funktion, aufruf):
    """Wo die Brücke ihr eigenes Haus anhält, halten auch die Erweiterungen an.
    Fehlt der Aufruf, bleiben blob:-Adressen, Bilder und Takte nach dem
    Abmelden stehen - und ein Takt fragt weiter den Hub, der ihn nicht mehr kennt."""
    text = BRUECKE
    vorkommen = [m.start() for m in re.finditer(re.escape(funktion), text)]
    assert vorkommen, funktion
    koerper = funktionskoerper(text, funktion)
    assert aufruf in koerper, (funktion, aufruf)


def test_ein_neuer_zugang_ruft_ruhen_bevor_er_den_alten_ersetzt():
    stelle = BRUECKE.index("erweiterungenRufen('ruhen', 'neuer-zugang')")
    zuweisung = BRUECKE.index("zugang = ", stelle)
    assert stelle < zuweisung < stelle + 400


def test_die_erweiterungen_laden_erst_nachdem_das_buendel_haengt():
    """Eine Erweiterung, die die Ansicht sucht, bevor NeonPlan sie gebaut hat,
    fände nichts - und eine, die den Start des Hauses verzögert, gäbe es nicht."""
    buendel = funktionskoerper(BRUECKE, "async function buendelLaden(")
    assert "erweiterungenLaden();" in buendel
    assert "await erweiterungenLaden()" not in buendel, "der Start des Hauses wartet nie auf sie"
    assert buendel.index("einhaengen()") < buendel.index("erweiterungenLaden()")


def regex_aus_der_bruecke(name: str) -> re.Pattern[str]:
    treffer = re.search(rf"const {name} = /(.*)/(\w*);", BRUECKE)
    assert treffer, name
    # ``$`` heisst in JavaScript «Ende des Texts», in Python auch «vor einem
    # letzten Zeilenumbruch»: ``\Z`` ist das Gleiche wie das JS-``$``.
    muster = treffer.group(1).replace("\\/", "/").replace("$", r"\Z")
    return re.compile(muster, re.I if "i" in treffer.group(2) else 0)


@pytest.mark.parametrize(
    "pfad",
    [
        "stand",
        "kamera/bild",
        "kamera/bild?id=1&breite=640",
        "wetter",
        "klang/status?ort=Zimmer%201",
    ],
)
def test_ein_erweiterungspfad_innerhalb_von_api_haus3d_ist_erlaubt(pfad):
    erlaubt = regex_aus_der_bruecke("ERWEITERUNG_PFAD")
    zugang = regex_aus_der_bruecke("ERWEITERUNG_ZUGANG")
    assert erlaubt.match(pfad) and not zugang.search(pfad) and ".." not in pfad


@pytest.mark.parametrize(
    "pfad",
    [
        "https://fremd.example/x",
        "//fremd.example/x",
        "/api/anderes",
        "../x",
        "a/../b",
        "javascript:alert(1)",
        "x?token=abc",
        "x?a=1&token=abc",
        "x?access_token=abc",
        "x?zugang=abc",
        "x?TOKEN=abc",
        "x y",
        "x\nHost: fremd",
        "stand\n",
        "",
        " stand",
        "a" * 200,
    ],
)
def test_ein_pfad_ausserhalb_oder_mit_zugang_wird_von_der_bruecke_abgewiesen(pfad):
    """Der einzige Weg einer Erweiterung zum Hub: kein Schema, kein Host, kein
    ``..``, kein Zugang in der Adresse. Die Regeln stehen in bruecke.js; hier
    laufen sie gegen schlechte Eingaben."""
    erlaubt = regex_aus_der_bruecke("ERWEITERUNG_PFAD")
    zugang = regex_aus_der_bruecke("ERWEITERUNG_ZUGANG")
    abgewiesen = (not erlaubt.match(pfad)) or ".." in pfad or bool(zugang.search(pfad))
    assert abgewiesen, pfad


def test_das_werkzeug_der_erweiterungen_gibt_nur_diese_drei_dinge_her():
    """Anfrage, Meldezeile, Panel - nicht den Zugang, nicht ``anfrage`` der Brücke
    mit freier Adresse, nicht das Dokument."""
    treffer = re.search(r"const WERKZEUG = Object\.freeze\(\{(.*?)\}\);", BRUECKE, re.S)
    assert treffer
    schluessel = re.findall(r"^\s*(\w+)\s*[:,]", treffer.group(1), re.M)
    assert schluessel == ["anfrage", "melden", "panel"]
    assert "anfrage: erweiterungAnfragen" in treffer.group(1)
    assert "zugang" not in treffer.group(1).lower()


def test_die_feste_liste_ist_ein_eingefrorenes_feld_mit_ausgeschriebenen_importen():
    liste = re.search(r"const ERWEITERUNGEN = Object\.freeze\(\[(.*?)\]\);", BRUECKE, re.S)
    assert liste
    eintraege = re.findall(r"\['([a-z0-9_]+\.js)', \(\) => import\('\./([a-z0-9_]+\.js)'\)\]", liste.group(1))
    assert eintraege and all(a == b for a, b in eintraege)
    # Nichts in der Liste ausser solchen Paaren: kein Name aus einer Variablen.
    uebrig = re.sub(r"\['[a-z0-9_]+\.js', \(\) => import\('\./[a-z0-9_]+\.js'\)\],?", "", liste.group(1))
    assert uebrig.strip() == ""
