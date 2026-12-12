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


@braucht_node
def test_ein_takt_dessen_ms_wirft_haelt_weder_die_schleife_noch_die_ebenen_an():
    """Die Zeit, die ein Takt liefert (Klang gibt eine Funktion), ist Code der
    Erweiterung. Sie lief ausserhalb jedes ``try``: Wirft sie, brach der Schritt ab,
    ohne den nächsten einzutragen - EINE Schleife für alle Ebenen stand still."""
    r = szene("ein_werfender_takt_haelt_die_schleife_und_die_ebenen_nicht_an")
    assert r["laeuft"] is True
    assert r["nachher"] > r["vorher"], "die Ebene zeichnet nach der Bewegung der Kamera weiter"
    assert r["gut"] >= 5, "der brave Takt daneben tickt weiter"
    assert r["fehler"] > 0


@braucht_node
def test_ein_wurf_beim_anhaengen_trifft_nur_diese_ebene():
    r = szene("ein_wurf_beim_anhaengen_trifft_nur_diese_ebene")
    assert r["laeuft"] is True
    assert r["ebenen"] == ["brave-ebene"], "nach drei Fehlern in Folge abgemeldet"
    assert r["boeseAufgeraeumt"] == ["abgemeldet"] and r["boeseZeichnungen"] == 0
    assert r["bravZeichnungen"] >= 2
    # Auch der Fehler beim Anhängen zählt: Wer die Zahl ablesen will (Messungen,
    # Fehlersuche), sieht sonst nur die Würfe im Zeichnen.
    assert r["fehler"] == 3


@braucht_node
def test_eine_ebene_die_sich_im_zeichnen_neu_anstoesst_bekommt_keinen_zweiten_wecker():
    """``neu()`` trägt mitten im Schritt schon einen Wecker ein; der Schritt legt
    danach keinen zweiten daneben. Ohne den Riegel in ``naechsterSchritt`` bliebe
    der erste herrenlos im Zeitgeber (gemessen: zwei offene Wecker statt einer)."""
    r = szene("eine_ebene_die_im_zeichnen_neu_ruft_bekommt_keinen_zweiten_wecker")
    assert r["laeuft"] is True
    assert r["zeichnungen"] >= 13, "jedes ``neu()`` führt zu einer weiteren Zeichnung"
    assert r["hoechstens"] == 1, "zu jeder Zeit höchstens ein offener Wecker"


@braucht_node
def test_ein_wurf_im_zeichnen_haelt_die_schleife_nicht_an_und_wird_nachgeholt():
    """Der Schritt trägt den nächsten immer ein; und was in ihm an der Ansicht
    geändert war, aber nicht gezeichnet wurde, holt der nächste nach."""
    r = szene("ein_wurf_im_zeichnen_haelt_die_schleife_nicht_an_und_wird_nachgeholt")
    assert r["waehrend"]["laeuft"] is True and r["waehrend"]["fehler"] > 0
    assert r["waehrend"]["zeichnungen"] == r["vorher"]
    assert r["danach"] == r["vorher"] + 1 and r["laeuft"] is True


@braucht_node
def test_kein_takt_tickt_schneller_als_einmal_je_sekunde():
    """Ohne Untergrenze liess ``takt('x', 0, …)`` die Abfrage so oft laufen,
    wie die Schleife dreht (gemessen: 22 Anfragen in 3 s von einer Seite)."""
    r = szene("kein_takt_tickt_schneller_als_einmal_je_sekunde")
    # 1,5 s bzw. 10 s Uhr: höchstens ein Lauf je volle Sekunde (und der erste sofort).
    assert r["null"] <= 12 and r["funktion"] <= 12 and r["aendern"] <= 11
    assert r["null"] >= 8 and r["aendern"] >= 8


@braucht_node
def test_dieselbe_ebene_zweimal_anmelden_ersetzt_die_erste_und_raeumt_sie_auf():
    r = szene("dieselbe_ebene_zweimal_anmelden_ersetzt_die_erste")
    assert r["ebenen"] == ["probe-ebene"]
    assert r["aAufgeraeumt"] == ["abgemeldet"]
    assert r["aNachher"] == 1, "die alte Ebene zeichnet nicht mehr"
    assert r["bZeichnungen"] >= 2
    assert r["wurzeln"] == 1 and r["alteWurzelDa"] is False


@braucht_node
def test_ruhen_gibt_einen_haengenden_takt_frei_damit_er_nach_weiter_wieder_laeuft():
    """Eine Anfrage, deren Antwort wegen der Pause nie kommt, sperrte ihren Takt
    für immer («läuft noch»); ``ruhen`` setzt es zurück."""
    assert szene("ruhen_setzt_haengende_takte_zurueck_damit_weiter_sie_wieder_startet") == {"vorRuhen": 1, "nachWeiter": 2}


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
    # Mit vier bis fünf Knöpfen ist die Gruppe breiter als ein Telefon: Sie bricht
    # um und bleibt im Dock, statt beidseitig aus dem Fenster zu laufen (gemessen).
    assert "flex-wrap:wrap" in r["stil"] and "max-width:100%" in r["stil"]
    assert not re.search(r"(^|;)\s*height:", r["stil"]), "eine feste Höhe verträgt keinen Umbruch"


@braucht_node
def test_fehlt_das_dock_von_neonplan_haengt_eine_eigene_leiste_in_der_buehne():
    r = szene("ohne_overlay_von_neonplan_haengt_eine_eigene_leiste_in_der_buehne")
    assert r["ort"] == "leiste" and r["vorhanden"] is True
    assert "position:absolute" in r["stil"]
    assert "flex-wrap:wrap" in r["stil"] and "max-width:calc(100% - 24px)" in r["stil"]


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
def test_fenster_am_selben_platz_schliessen_sich_gegenseitig_und_ein_haengendes_haelt_die_anderen_nicht_auf():
    """Wetterfenster und Kamerawand liegen am selben Platz (Punkt 786): Wer aufgeht, schliesst die
    übrigen eingetragenen Fenster, nie sich selbst. Die Hilfe kennt die Fenster nicht."""
    r = szene("fenster_am_selben_platz_schliessen_sich_gegenseitig")
    assert r["nachA"] == {"a": 0, "b": 1, "c": 1}
    assert r["nachB"] == {"a": 1, "b": 1, "c": 2}
    assert r["nachAbmelden"] == {"a": 1, "b": 1, "c": 3}, "b ist abgemeldet und wird nicht mehr gerufen"
    assert all(isinstance(satz, str) and satz for satz in r["abgelehnt"])
    assert r["nachEnde"] == {"a": 0, "b": 0, "c": 0}


@braucht_node
def test_der_browser_speicher_steht_nur_fuer_schluessel_aus_der_festen_liste_offen():
    r = szene("der_speicher_kennt_nur_schluessel_aus_der_festen_liste")
    # Zurzeit gibt es vier Schlüssel: Stufe und Blitze der Wetterlage (Punkt 785), die Schalter
    # des Kamerablicks (Punkt 786), der Schalter des Bildschirmbilds (Punkt 787) und die Einstellung der Durchsage (Punkt 788).
    assert r["liste"] == ["homepilot.haus3d.wetter", "homepilot.haus3d.kamera", "homepilot.haus3d.bildschirme", "homepilot.haus3d.durchsage", "homepilot.haus3d.klang"]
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


BRUECKEN_HARNESS = Path(__file__).resolve().parent / "js" / "bruecke_erweiterung_harness.mjs"


def bruecke_szene(name: str, eingabe: object = None) -> dict:
    """Die echte Brücke in einer nachgestellten Seite (``js/bruecke_erweiterung_harness.mjs``)."""
    befehl = [NODE, str(BRUECKEN_HARNESS), str(PAKET / "bruecke.js"), name]
    if eingabe is not None:
        befehl.append(json.dumps(eingabe))
    lauf = subprocess.run(befehl, capture_output=True, text=True, timeout=60, check=False)
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr
    ergebnis: dict = json.loads(lauf.stdout.strip().splitlines()[-1])
    return ergebnis


ERLAUBTE_PFADE = [
    "stand",
    "kamera/bild",
    "kamera/bild?id=1&breite=640",
    "wetter",
    "klang/status?ort=Zimmer%201",
    # Prozentschreibung in einem Wert ist erlaubt, solange der Schlüssel kein Zugang ist.
    "x?a=%2574oken=1",
    # Ein wörtliches Prozentzeichen im Wert (korrekt kodiert): kein Zugang, kein Fehler.
    "klang/suche?q=50%25",
    "klang/suche?q=100%25%25",
    "klang/suche?q=Radio%20Z%C3%BCri",
    "klang/suche?q=%2525",
    # Zeichen, die encodeURIComponent unkodiert lässt: eine Suche nach «Radio (Zürich)»
    # oder «It's» ist eine gültige Adresse, kein Fehler.
    "klang/suche?q=Radio%20(Z%C3%BCrich)",
    "klang/suche?q=It's",
    "klang/suche?q=Wow!*~",
]

ABGEWIESENE_PFADE = [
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
    "x?mytoken=1",
    # Ohne Gleichheitszeichen: ``?token`` allein ist für manche Server derselbe Schlüssel.
    "x?token",
    "x?a=1&token",
    "x?zugang&b=2",
    # In Prozentschreibung, auch mehrfach: nach dem Dekodieren steht dort ``token=``.
    "x?%74oken=x",
    "x?t%6Fken=abc",
    "x?access%5Ftoken=1",
    "x?zu%67ang=1",
    "x?a=1%26token=2",
    "x?%2574oken=x",
    "x?%252574oken=x",
    # Nicht dekodierbar oder nach vier Runden noch immer Prozent: abgewiesen.
    "x?a=%zz",
    "x?a=%25252525252574oken",
    # Roh muss jedes Prozentzeichen ein Paar einleiten: Freitext kommt kodiert.
    "klang/suche?q=100%",
    "klang/suche?q=50%2",
    # Nach einem wörtlichen Prozentzeichen steht ein Zugang trotzdem im Weg.
    "x?q=50%25&token=1",
    "x?q=100%25%26%2574oken=1",
    # Die zusätzlichen Zeichen machen den Zugangsriegel nicht blind.
    "x?q=(a)&token=1",
    "x?q=It's&zugang=1",
    # Doppelte Schrägstriche und ``..`` im Pfad.
    "a//b",
    "kamera//bild",
    "x y",
    "x\nHost: fremd",
    "stand\n",
    "",
    " stand",
    "a" * 200,
]


@braucht_node
def test_ein_erweiterungspfad_innerhalb_von_api_haus3d_ist_erlaubt():
    ergebnis = bruecke_szene("pfade", ERLAUBTE_PFADE)
    assert ergebnis == dict.fromkeys(ERLAUBTE_PFADE, True)


@braucht_node
def test_ein_pfad_ausserhalb_oder_mit_zugang_wird_von_der_bruecke_abgewiesen():
    """Der einzige Weg einer Erweiterung zum Hub: kein Schema, kein Host, kein
    ``..``, kein ``//``, kein Zugang in der Adresse - auch nicht in
    Prozentschreibung oder ohne Gleichheitszeichen. Gelaufen wird die echte
    Funktion der Brücke, nicht eine Abschrift ihres Ausdrucks: Ein ``?%74oken=x``
    ging durch die Abschrift, weil das Prozentzeichen im Abfrageteil erlaubt ist."""
    ergebnis = bruecke_szene("pfade", ABGEWIESENE_PFADE)
    assert ergebnis == dict.fromkeys(ABGEWIESENE_PFADE, False)


@braucht_node
def test_ein_abgewiesener_pfad_erreicht_den_hub_nie_und_wirft_einen_typfehler():
    ergebnis = bruecke_szene("abgewiesene_pfade_erreichen_den_hub_nie", ABGEWIESENE_PFADE)
    assert ergebnis["anfragen"] == 0
    assert set(ergebnis["aus"].values()) == {"TypeError"}


@braucht_node
def test_die_absage_auf_eine_anfrage_einer_erweiterung_wirkt_wie_im_ganzen_haus():
    """Die Verdrahtung in ``erweiterungAnfragen``: Das 401, 403 und 429 auf einen
    Aufruf einer Erweiterung deutet die Brücke hausweit. Darum dürfen die Routen
    einen Anwendungsfehler nie so beantworten (409, 422 und 404 lassen alles
    in Ruhe, siehe ``fehler_409``)."""
    r = bruecke_szene("eine_absage_auf_den_aufruf_wirkt_wie_im_ganzen_haus")
    stand = "/api/haus3d/stand"
    aufruf = "/api/haus3d/kamera/x"
    assert r["ok"] == {"status": 200, "rufe": [], "adressen": [aufruf]}
    assert r["fehler_409"] == {"status": 409, "rufe": [], "adressen": [aufruf]}
    # 401: Die Brücke sieht am Stand nach, und erst dessen Absage macht sie zum Ende.
    assert r["401_und_stand_401"]["rufe"] == [["ende", "abgemeldet"]]
    assert r["401_und_stand_401"]["adressen"] == [aufruf, stand]
    assert r["401_aber_stand_gut"] == {"status": 401, "rufe": [], "adressen": [aufruf, stand]}
    # 403: ohne Frist ebenso nachsehen; mit Frist ist es eine Pause, bei Gästen das Ende.
    assert r["403_ohne_frist_stand_gut"] == {"status": 403, "rufe": [], "adressen": [aufruf, stand]}
    assert r["403_und_stand_403"]["rufe"] == [["ende", "kein-zutritt"]]
    assert r["403_mit_frist"]["rufe"] == [["ruhen", "pause"]]
    # 429 setzt die Bremse sofort.
    assert r["429"]["rufe"] == [["ruhen", "bremse"]]


def test_das_werkzeug_der_erweiterungen_gibt_nur_diese_fuenf_dinge_her():
    """Anfrage, Meldezeile, Wandgerät: ja oder nein (Punkt 785), Panel und den Haken
    ``beiMehrInfo`` (Punkt 786) - nicht den Zugang, nicht ``anfrage`` der Brücke mit freier
    Adresse, nicht das Dokument. Der Name sagt die Zahl: Kommt ein sechstes Ding dazu, steht
    hier mit Absicht ein Name, der nicht mehr stimmt - und jemand liest die Liste neu."""
    treffer = re.search(r"const WERKZEUG = Object\.freeze\(\{(.*?)\}\);", BRUECKE, re.S)
    assert treffer
    schluessel = re.findall(r"^\s*(\w+)\s*[:,]", treffer.group(1), re.M)
    assert len(schluessel) == 5
    assert schluessel == ["anfrage", "melden", "wandgeraet", "panel", "beiMehrInfo"]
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
