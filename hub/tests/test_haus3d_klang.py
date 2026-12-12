"""Der Klang im 3D-Haus (Punkt 789): ``klang.js`` ohne Browser, und was an ihr hängt.

``tests/js/klang_harness.mjs`` lädt die echte Datei in node, gegen eine Attrappe der Bühnenhilfe
(``buehne.js``) und des Browsers, und prüft die reinen Rechnungen (Palette, Stufen der Ringe, Stelle im
Titel, Zusammenlegen, Ausweichen, Baum der Gruppe, Vorwahl der Box) und das Verhalten (was gezeichnet,
angefragt und gesendet wird, wann, und was nicht). Was das **nicht** misst: Layout, Stapelfolge, Berührung
im echten Browser, das Zusammenspiel mit der Oberfläche von NeonPlan und Safari - das steht im Bericht der
Stufe (Messung im Chromium) und unter «Am Gerät zu prüfen» in ``docs/haus3d.md``. Die Hub-Seite (Rechte,
Starten, Gruppen) prüfen ``test_haus3dklang.py``, ``test_haus3dklangdienst.py`` und
``test_haus3d_klangrouten.py``.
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
HARNESS = Path(__file__).resolve().parent / "js" / "klang_harness.mjs"
KLANG = (PAKET / "klang.js").read_text(encoding="utf-8")
BRUECKE = (PAKET / "bruecke.js").read_text(encoding="utf-8")
BUEHNE = (PAKET / "buehne.js").read_text(encoding="utf-8")
SEITE = (PAKET / "seite.html").read_text(encoding="utf-8")

NODE = shutil.which("node")
braucht_node = pytest.mark.skipif(NODE is None, reason="node ist nicht installiert")


def szene(name: str) -> dict:
    lauf = subprocess.run(
        [NODE, str(HARNESS), str(PAKET / "klang.js"), name],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr
    return json.loads(lauf.stdout.strip().splitlines()[-1])


# ── Die Datei selbst ─────────────────────────────────────────────────────


@braucht_node
def test_klang_js_ist_gueltiges_javascript_und_ein_modul():
    lauf = subprocess.run([NODE, "--check", str(PAKET / "klang.js")], capture_output=True, text=True, check=False)
    assert lauf.returncode == 0, lauf.stderr


@braucht_node
def test_das_laden_der_datei_setzt_nichts_in_gang():
    """Die Brücke lädt jede Datei der Liste für jeden: Ohne ``start`` gibt es keinen Zeitgeber,
    keinen Hörer und keine Anfrage."""
    r = szene("laden_ohne_nebenwirkung")
    assert r["vorher"] == r["nachher"] == {"timeout": 0, "interval": 0, "frame": 0, "hoerer": 0}
    assert {"start", "ruhen", "weiter", "ende", "diagnose"} <= set(r["exporte"])


@braucht_node
def test_die_festen_zahlen_sind_die_zugesagten():
    r = szene("konstanten")
    assert r["key"] == "homepilot.haus3d.klang"
    assert r["modi"] == ["aus", "ruhig", "bewegt"] and r["standard"] == "ruhig"
    assert r["breitAb"] == 700 and r["maxKarten"] == 6
    assert r["beruehrt"] == 10_000 and r["offen"] == 5_000 and r["ruhe"] == 30_000
    assert r["luft"] == 8


@braucht_node
def test_die_palette_der_seite_hat_so_viele_farben_wie_der_hub_indizes_vergibt():
    """Der Hub schickt einen Index (``farbindex``); hätte die Seite weniger Farben, fielen zwei Boxen
    zusammen, hätte sie mehr, blieben Farben ungenutzt."""
    from homepilot.core import haus3dklang

    assert szene("konstanten")["palette"] == haus3dklang.PALETTE_GROESSE


# ── Reine Rechnungen ─────────────────────────────────────────────────────


@braucht_node
def test_jeder_index_des_hubs_ergibt_eine_farbe_der_palette_und_der_buchstabe_nie_ein_leeres_feld():
    r = szene("farbe_und_buchstabe")
    assert r["alleInPalette"] is True
    assert r["farben"][0] == r["farben"][3] and r["farben"][1] == r["farben"][4]
    assert len(set(r["farben"][:3])) == 3
    assert r["kaputt"] == [r["farben"][0]] * 3
    # Umlaute bleiben, Satzzeichen zählen nicht, ohne Text steht eine Note.
    assert r["buchstaben"] == ["S", "Ä", "K", "♪", "7", "♪", "X"]


@braucht_node
def test_die_ringe_laufen_nur_auf_wunsch_nur_nach_beruehrung_und_nie_bei_reduzierter_bewegung():
    r = szene("modus_und_ringart")
    assert r["lesen"] == ["aus", "ruhig", "bewegt", "bewegt", "ruhig", "ruhig", "ruhig"]
    a = r["art"]
    assert a["aus"] == "aus" and a["ruhig"] == "still"
    assert a["bewegtBeruehrt"] == "bewegt" and a["bewegtKnappDrunter"] == "bewegt"
    assert a["bewegtLangeNicht"] == "still" and a["bewegtNieBeruehrt"] == "still" and a["bewegtOhneZeit"] == "still"
    assert a["bewegtReduziert"] == "still" and a["ruhigReduziert"] == "still"
    assert r["breit"] == [False, True, False, False, False]


@braucht_node
def test_die_stelle_rechnet_weiter_nie_ueber_die_dauer_und_steht_bei_pause_still():
    r = szene("stelle")
    assert r["weiter"] == 15 and r["nieUeberDieDauer"] == 100 and r["pauseSteht"] == 10
    # Ohne Dauer oder Stelle gibt es keinen Balken.
    assert r["ohneDauer"] is None and r["ohneStelle"] is None and r["dauerNull"] is None and r["ohneKarte"] is None
    assert r["uhrRueckwaerts"] == 10
    assert r["text"] == ["0:00", "1:05", "59:59", "0:00", "0:00", "1:00"]


@braucht_node
def test_titel_interpret_und_pegel_kommen_live_aus_dem_zustand_und_eine_stille_box_faellt_weg():
    r = szene("karten_modell")
    assert r["ids"] == ["media_player.a", "media_player.b", "media_player.d"]
    assert r["a"] == {"titel": "Neuer Titel", "interpret": "Neue Band", "pegel": 50, "stumm": True, "app": "TuneIn", "spielt": True}
    assert r["b"]["pausiert"] is True and r["b"]["spielt"] is False
    assert r["b"]["titel"] is None and r["b"]["buchstabe"] == "B"
    # Ohne Live-Zustand gilt, was der Hub sagte.
    assert r["d"] == {"spielt": False, "pausiert": True}
    assert r["ohneLive"] == ["media_player.a", "media_player.b", "media_player.c", "media_player.d"]
    assert r["kaputt"] == [[], [], 1]
    assert r["mitBleibt"] == ["media_player.r"]
    assert r["texte"]["titel"] == ["T", "A", "N"]
    assert r["texte"]["unter"] == ["I", "N + 1", "I + 2"]
    assert r["texte"]["chip"] == "Küche · Sonntagmorgen" and len(r["texte"]["chipLang"]) <= 28
    assert r["texte"]["hoehe"][0] < r["texte"]["hoehe"][1] < r["texte"]["hoehe"][2]


@braucht_node
def test_eine_karte_sitzt_mittig_acht_punkt_ueber_dem_pin_und_weicht_erst_seitwaerts_dann_nach_oben_aus():
    r = szene("karten_setzen")
    eine = r["eine"]
    assert eine["mitte"] == 500 and eine["oben"] == 300 - 8 - r["H"] and eine["fuehrung"] is None
    # An den Rändern in die Bühne geschoben, ohne Führungslinie (die Karte steht noch über dem Pin).
    assert r["links"]["links"] == 4 and r["rechts"]["rechtsRand"] <= 996
    # Zwei Pins 60 pt auseinander: die zweite Karte rückt neben die erste, auf derselben Höhe, mit Führungslinie.
    zwei = r["zwei"]
    assert zwei["a"][1] == zwei["b"][1] and zwei["ueberlappt"] is False and zwei["fuehrungB"] is True
    assert zwei["abstandSeitwaerts"] == r["B"] + 6
    # Auf einer engen Bühne ist seitwärts bald kein Platz mehr: dann nach oben, immer im Bild.
    eng = r["eng"]
    assert eng["ueberlappt"] is False and eng["alleImBild"] is True and eng["oben"][2] < eng["oben"][0]
    # Höchstens sechs Karten; der Rest zählt als «weitere»; spielende gehen vor.
    assert r["viele"] == {"platziert": 6, "weitere": 3, "ueberlappt": False}
    assert r["vorrang"]["hatSpielende"] is True and r["vorrang"]["weitere"] == 1
    # Ganz oben im Bild bleibt nur der Platz unter dem Pin - sonst fehlte die Karte still.
    assert r["oben"] == {"platziert": 1, "weitere": 0}
    assert all(k == {"platziert": [], "weitere": 0} for k in r["kaputt"])
    # Eine aufgeklappte Karte wächst nach oben, nicht über den Pin.
    assert r["aufgeklappt"] < eine["oben"]
    # NeonPlans Pins liegen über der Ebene: Ein Pin auf der Taste machte sie unbedienbar (an der Messung gesehen).
    # Die Karte meidet fremde Pins; ihr eigener und ein ferner stören sie nicht.
    assert r["pins"] == {"trifftFremden": False, "verschoben": True, "fuehrung": True, "eigenerStoertNicht": True}


@braucht_node
def test_der_baum_der_gruppe_verbindet_jede_box_mit_der_naechsten_und_nicht_jede_mit_jeder():
    r = szene("baum")
    assert r["fuenf"] == ["a-b", "b-c", "c-d", "d-e"]
    assert r["anzahl"] == [1, 0, 0, 0] and r["kaputt"] == 0
    assert r["zusammenhaengend"] == {"kanten": 11, "erreicht": 12}


@braucht_node
def test_linien_gibt_es_nur_fuer_eine_spielende_gelesene_gruppe_und_nur_zwischen_sichtbaren_mitgliedern():
    g = szene("baum")["gruppe"]
    assert g["spielt"] == ["a-b", "b-c"]
    assert g["still"] == [] and g["ungelesen"] == [] and g["nurEiner"] == [] and g["ohneListe"] == [] and g["ohneGruppe"] == []
    assert g["fehlendesMitgliedFehltAuch"] == ["a-b"]


@braucht_node
def test_die_box_im_gewaehlten_zimmer_ist_vorgewaehlt_und_eine_unerreichbare_nie():
    r = szene("blatt_rechnungen")
    v = r["vorwahl"]
    assert v["bisher"] == "b" and v["bisherWeg"] == "a" and v["imRaum"] == "b"
    assert v["keinRaumSpielend"] == "b" and v["nurErste"] == "a"
    assert v["unerreichbarNie"] is None and v["keine"] is None and v["kaputt"] is None
    # Der Bereich für Sender erscheint nur, wo der Hub ihn erlaubt und Boxen kennt.
    assert r["anbieten"] == [True, False, False, False, False]
    assert r["lage"]["auf"]["bis"] <= 700 - 10 and r["lage"]["ohneDock"]["bis"] == 820 - 70
    assert r["lage"]["dockUeberChips"]["von"] >= 8


@braucht_node
def test_die_antwort_auf_einen_start_ist_ein_satz_des_hubs_nie_eine_rohe_kennung():
    m = szene("blatt_rechnungen")["meldung"]
    assert m["ok"] == {"text": "«Radio SRF 3» wird gestartet.", "art": "ok"}
    assert m["test"]["text"] == "Testmodus: Es wurde nichts gestartet."
    assert m["kind"] == {"text": "Sender und Playlists starten die Erwachsenen im Haus.", "art": "fehler"}
    for schlecht in ("ohneSatz", "keinKoerper", "keinText"):
        assert m[schlecht] == {"text": "Das hat nicht geklappt.", "art": "fehler"}


# ── Verhalten ────────────────────────────────────────────────────────────


@braucht_node
def test_beim_start_entsteht_nur_die_ebene_der_knopf_die_takte_und_der_haken_aber_keine_anfrage():
    r = szene("start_ohne_anfrage")
    assert r["anfragen"] == 0 and r["ebenen"] == ["klang"] and r["takte"] == ["klang", "klang-live"]
    assert r["knopf"][0] == "Klang" and r["knopf"][1] == "klang"
    assert r["fenster"] == ["klang"] and r["haken"] == 1 and r["gelesen"] == "homepilot.haus3d.klang"
    assert r["schicht"] == "vor"
    # Ohne Karte alle 30 s, mit offener Karte alle 5 s; der Live-Blick fragt den Hub nie.
    assert r["taktMs"] == [30_000, 2_000] and r["taktOffen"] == 5_000


@braucht_node
def test_auf_der_breiten_buehne_stehen_karten_ringe_und_linien_ohne_bild_nur_mit_kachel():
    r = szene("karten_breit")
    assert r["karten"] == ["media_player.kueche", "media_player.wohnen"] and r["leiste"] == 0
    # Die zwei Boxen im Wohnzimmer teilen eine Karte («+ 1»), und beide haben Ringe.
    assert any("+ 1" in t for t in r["texte"])
    assert r["ringe"] == ["media_player.kueche", "media_player.wohnen", "media_player.wohnen2"]
    # Drei Mitglieder auf der Etage: zwei Linien, nicht drei.
    assert r["linien"] == 2
    # Die Kachel mit dem Anfangsbuchstaben statt eines Covers: Es entsteht nie ein Bildelement.
    assert "img" not in r["tags"] and "canvas" not in r["tags"]
    assert r["kachelFarben"] == [1, 1, 0] and r["texte"][0] == "S"
    assert r["knopfAnzahl"] == 6


@braucht_node
def test_auf_der_schmalen_buehne_stehen_keine_karten_sondern_chips_und_ein_tipp_oeffnet_das_blatt():
    r = szene("karten_schmal")
    # Neben NeonPlans «Rundgang» (oben rechts) hat auf dem Telefon nur ein Chip Platz, der Rest steht hinter «+ n».
    assert r["karten"] == 0 and r["chips"] == ["media_player.kueche", "mehr"]
    assert r["chips600"] == ["media_player.kueche", "media_player.wohnen"]
    assert r["leistenChips"] == [1, 1, 2, 2, 1, 124]
    # Im offenen Zimmer stehen dessen Boxen vorn (auch wenn nur das zweite Gerät einer geteilten Karte dort steht).
    assert r["imRaumZuerst"] == [["b", "a", "d"], ["d", "a", "b"], ["a", "b", "d"], ["a", "b", "d"], []]
    assert "Küche · Sonntagmorgen" in r["chipTexte"]
    assert r["ringe"] == 3 and r["blattOffen"] is True


@braucht_node
def test_aus_alle_etagen_und_eine_andere_etage_zeichnen_nichts():
    r = szene("nichts_zu_zeigen")
    assert r["aus"] == {"karten": 0, "ringe": 0}
    assert r["alleEtagen"] == {"karten": 0, "ringe": 0}
    assert r["ohneDaten"] == {"karten": 0}
    assert r["andereEtage"] == {"karten": 0}


@braucht_node
def test_die_knoepfe_der_karte_gehen_nur_als_dienst_an_die_befehlsroute_und_nie_woanders_hin():
    r = szene("knoepfe_nur_ueber_die_dienstroute")
    assert r["gefunden"] == [True, True, True]
    assert [d["service"] for d in r["dienste"]] == ["media_previous_track", "media_pause", "media_next_track"]
    assert all(d["domain"] == "media_player" and d["data"] == {"entity_id": "media_player.kueche"} for d in r["dienste"])
    assert r["pfade"] == ["dienst", "klang"] and r["fehlerMeldungen"] == 0


@braucht_node
def test_aufgeklappt_hat_die_karte_regler_stumm_balken_und_durchsage_und_der_regler_sendet_beim_loslassen():
    r = szene("regler_und_stumm")
    assert r["zuKinder"] == 1 and r["offenReglerDa"] is True and r["balken"] is True
    # Ein Regler, der gerade gezogen wird, wird nicht unter dem Finger neu gebaut.
    assert r["reglerBleibt"] is True
    # Das Loslassen auf dem Regler ist ein Klick und darf die Karte nicht zuklappen (an der Messung gesehen).
    assert r["reglerKlickGestoppt"] is True
    assert r["dienste"][0] == {"domain": "media_player", "service": "volume_set", "data": {"entity_id": "media_player.kueche", "volume_level": 0.42}}
    assert r["dienste"][1]["service"] == "volume_mute" and r["dienste"][1]["data"]["is_volume_muted"] is True
    # «Durchsage hierher» löst nur das Ereignis der Durchsage aus - gesendet wird dort, mit deren Rechten.
    assert r["durchsageKnopf"] is True and r["ereignis"] == [["homepilot:durchsage-oeffnen", {"raum": "Küche"}]]


@braucht_node
def test_das_blatt_bietet_durchsage_hierher_und_schliesst_sich_dafuer_nur_wer_steuern_darf():
    r = szene("blatt_hat_durchsage_hierher_fuer_das_telefon")
    # Eine Zeile je spielende Box mit Zimmer; der Tipp löst nur das Ereignis der Durchsage aus und
    # schliesst das Klang-Blatt (zwei Blätter übereinander wären auf dem Telefon Durcheinander).
    assert r["anzahl"] == 2 and r["offenVorher"] is True and r["blattDanach"] is False
    assert [e[0] for e in r["ereignis"]] == ["homepilot:durchsage-oeffnen"]
    assert r["ohneRecht"] == 0


@braucht_node
def test_wer_nicht_steuern_darf_sieht_keine_knoepfe_und_wer_nicht_starten_darf_keinen_bereich_dafuer():
    r = szene("ohne_steuerrecht_keine_knoepfe")
    assert r["knoepfe"] == 0 and r["hinweis"] is True
    assert r["sender"] is False and r["wo"] is False
    assert r["blattKnoepfe"] == ["×", "Aus", "Ruhig", "Bewegt"]


@braucht_node
def test_ein_tipp_startet_genau_einmal_auf_der_gewaehlten_box_und_ein_doppeltipp_sendet_nicht_zweimal():
    r = szene("blatt_startet_genau_einmal_auf_der_gewaehlten_box")
    # Vorgewählt ist die Box im Zimmer, das in NeonPlan gewählt ist; eine unerreichbare lässt sich nicht wählen.
    assert r["gewaehltVorher"] == "media_player.wohnen" and r["flurGewaehlt"] == "media_player.wohnen" and r["unerreichbarAus"] is True
    assert r["spielen"] == 1 and r["posts"] == [{"box": "media_player.kueche", "art": "station", "name": "Radio Pilatus"}]
    assert r["sektionen"] == ["Jetzt läuft", "Wo soll es spielen?", "Favoriten", "Sender", "Playlists", "Gruppen", "Karten und Ringe im Haus"]
    assert r["meldung"] == ["«Radio Pilatus» wird gestartet."]
    assert r["gruppeZeile"] == ["Ganze Wohnung · 3 Boxen · spielt"]


@braucht_node
def test_testmodus_absage_und_doppeltipp_stehen_als_satz_im_blatt():
    r = szene("testmodus_und_absage_im_blatt")
    assert r["test"] == ["Testmodus: Es wurde nichts gestartet."]
    assert r["absage"] == ["Sender und Playlists starten die Erwachsenen im Haus."]
    assert r["doppelt"] == ["Eben schon gestartet."]


@braucht_node
def test_ein_tipp_auf_den_pin_einer_spielenden_box_klappt_die_karte_auf_oder_oeffnet_das_blatt():
    r = szene("mehr_info_haken")
    assert r["fremd"] is False and r["keineKarte"] is False and r["keinText"] is False
    assert r["karte"] is True and r["mitBox"] is True and r["offen"] == "media_player.wohnen" and r["blattNochZu"] is False
    assert r["schmal"] is True and r["schmalBlatt"] is True
    # Bei «aus» gibt es keine Karte, also nimmt der Haken nichts an (die Meldezeile bleibt).
    assert r["aus"] is False
    # Und zwar wegen des Modus, nicht weil noch keine Daten da wären (sonst prüfte das nichts): Das Blatt hat sie geholt.
    assert r["ausHatDaten"] is True and r["ausBlattZuVorher"] is True and r["ausBlatt"] is False


@braucht_node
def test_titel_und_pegel_ohne_nachfrage_live_und_eine_neu_spielende_box_loest_hoechstens_eine_nachfrage_aus():
    r = szene("live_aus_dem_zustand")
    assert r["neuGezeichnet"] is True and r["karten"] == ["media_player.kueche"]
    assert "Live-Titel" in r["titel"] and "Live-Band" in r["titel"]
    assert r["ohneAnfrage"] == 0
    assert r["nachfragen"] == 1


@braucht_node
def test_ringe_stehen_still_ausser_auf_wunsch_nach_beruehrung_und_nie_bei_reduzierter_bewegung():
    r = szene("ringe_still_und_bewegt")
    assert r["ruhig"] == {"ringe": 3, "anim": 0, "art": "still"}
    assert r["nieBeruehrt"] == {"anim": 0, "art": "still"}
    # Drei Ringe mit je zwei Kreisen: sechs Bewegungen, nach zehn Sekunden Ruhe wieder keine.
    assert r["beruehrt"] == {"anim": 6, "art": "bewegt"}
    assert r["spaeter"] == {"anim": 0, "art": "still"}
    assert r["reduziert"] == {"anim": 0, "art": "still"}


@braucht_node
def test_die_stufe_wird_je_geraet_gelesen_und_gespeichert_und_ein_unsinn_heisst_ruhig():
    r = szene("einstellung_wird_je_geraet_gemerkt")
    assert r["gelesenKey"] == "homepilot.haus3d.klang" and r["gelesen"] == "ruhig"
    assert r["gespeichert"] == [["homepilot.haus3d.klang", "bewegt"], ["homepilot.haus3d.klang", "aus"]]


@braucht_node
def test_ruhen_weiter_und_ende_raeumen_blatt_hoerer_knopf_ebene_takte_und_haken_ab():
    r = szene("ruhen_weiter_ende")
    assert r["offen"] is True
    assert r["nachRuhen"]["blatt"] is False and r["nachRuhen"]["daten"] is False
    assert r["nachRuhen"]["neueAnfragen"] == 0 and r["nachRuhen"]["blattNeu"] is False and r["nachRuhen"]["hoererAn"] == 0
    assert r["weiter"] == 4
    assert r["ende"] == {"ebene": 1, "knopf": 1, "takte": [], "gruppen": [], "haken": 0}


@braucht_node
def test_nach_dem_wechsel_editor_zu_3d_zeichnet_die_ebene_neu_ohne_knoten_doppelt_anzulegen():
    r = szene("nach_dem_aufraeumen_baut_die_ebene_sich_neu")
    assert r["vorher"] == r["nachher"] == r["doppelt"] == r["wieder"] == 2 and r["svgs"] == 1


@braucht_node
def test_die_seite_baut_nie_ein_bild_und_fragt_nur_klang_und_dienst():
    """Selbst wenn der Hub je ein Bildfeld schickte (er tut es nicht), hat die Seite keine Stelle dafür."""
    r = szene("nie_ein_bild_nie_eine_adresse")
    assert "img" not in r["tags"] and "canvas" not in r["tags"] and "video" not in r["tags"]
    assert r["pfade"] == ["klang"]


@braucht_node
def test_ohne_aufruf_der_buehnenhilfe_verursacht_die_datei_keine_anfrage_keinen_zeitgeber_und_keine_zeichnung():
    r = szene("verborgen_macht_nichts")
    assert r == {"anfragen": 0, "uhren": 0, "neu": 0, "zeichnungen": 0}


# ── Die Datei im Paket ───────────────────────────────────────────────────


def test_die_bruecke_laedt_den_klang_ueber_ihre_feste_liste_und_der_hub_liefert_ihn_aus():
    assert "['klang.js', () => import('./klang.js')]" in BRUECKE
    from homepilot.api.routes import haus3d

    assert "klang.js" in haus3d.EIGENE_SKRIPTE
    # Der gemeinsame Lader bleibt einer: kein zweiter ``import(`` für diese Datei.
    assert BRUECKE.count("import('./klang.js')") == 1


def test_der_speicherschluessel_steht_in_der_festen_liste_und_in_der_doku():
    assert "'homepilot.haus3d.klang'" in BUEHNE
    assert "homepilot.haus3d.klang" in (DOKU / "einstellungen.md").read_text(encoding="utf-8")


def test_die_seite_laedt_den_klang_nicht_selbst_und_die_csp_bleibt_wie_sie_war():
    """Kein Cover aus dem Netz heisst auch: Die Content-Security-Policy hat dafür nichts bekommen."""
    assert "klang" not in SEITE.lower()
    from homepilot.api.routes import haus3d

    csp = haus3d.csp("192.168.1.5:8000")
    assert "media-src" not in csp and "klang" not in csp.lower()
    assert "img-src 'self' data: blob:" in csp and "default-src 'self'" in csp
    assert not re.search(r"https?://(?!192\.168\.1\.5)", csp)


def test_der_klang_benutzt_nur_den_weg_der_bruecke_und_nichts_von_den_gesperrten_namen():
    for verboten in ("fetch(", "XMLHttpRequest", "WebSocket", "EventSource", "sendBeacon", "innerHTML", "outerHTML", "insertAdjacentHTML", "eval(", "new Function", "document.write", "localStorage", "?token", "token=", "Image(", "createObjectURL", "blob:"):
        assert verboten not in KLANG, verboten
    for gesperrt in ("setWeather", "setScreens", "setSound", "lookThrough", "setAnchors", "camera-look", "camera-wall", "frame_source", "pictures", "packs/", "license/"):
        assert gesperrt not in KLANG, gesperrt
    # Anfragen nur über ``frage`` (``anfrage`` der Bühnenhilfe), nur an diese vier Pfade (der vierte seit Punkt 790).
    pfade = set(re.findall(r"frage\('([^']+)'", KLANG))
    assert pfade == {"klang", "dienst", "klang/spielen", "klang/folgen"}
    assert "import { anmelden, anfrage, dockKnopf, fensterGruppe, lesen, melden, speichern, sichtbar, takt } from './buehne.js';" in KLANG


def test_der_klang_kennt_keine_adresse_ausser_dem_namensraum_von_svg_und_holt_nie_ein_bild():
    adressen = set(re.findall(r"""['"`]([a-z][a-z0-9+.-]*://[^'"`\s]*)""", KLANG))
    assert adressen <= {"http://www.w3.org/2000/svg"}, adressen
    # Kein Cover: weder ein Bildelement noch ein Feld für ein Bild, noch eine Cover-Route.
    sauber = re.sub(r"//.*|/\*[\s\S]*?\*/", "", KLANG)
    for wort in ("'img'", "new Image", "cover", "Cover", ".src", "image"):
        assert wort not in sauber, wort


def test_der_klang_hat_keine_eigene_schleife_und_nur_zeitgeber_fuer_beruehrung_und_blatt():
    """Die Schleife und der Taktgeber gehören der Bühnenhilfe. Hier laufen ``setTimeout`` nur für das
    Schliessen eines Wandblatts, das Entprellen des Beobachters, das Nachlesen nach einem Befehl, die
    Nachfrage nach den Mitgliedern einer Gruppe und das Ende der zehn Sekunden Bewegung - nie ein
    ``setInterval`` und nie ein Bildtakt."""
    assert "setInterval" not in KLANG and "requestAnimationFrame" not in KLANG
    assert len(re.findall(r"setTimeout\(", KLANG)) == 5


def test_der_klang_liest_nur_felder_die_in_der_probe_der_buehnenhilfe_stehen():
    """NeonPlan 4.1.2: Die Datei liest vom Engine-Objekt nur ``devicePins`` (aus der Probe) und von den
    Geräten ``id``, ``x``, ``z``, ``floorId`` (und ``roomId`` fehlertolerant)."""
    gelesen = set(re.findall(r"z\.viewer\.(\w+)", KLANG)) | set(re.findall(r"\bviewer\.(\w+)", KLANG))
    probe = re.search(r"PROBE_FELDER = Object\.freeze\(\[([^\]]*)\]", BUEHNE).group(1)
    assert gelesen <= set(re.findall(r"'(\w+)'", probe)), gelesen
    assert gelesen == {"devicePins"}
    gerate = set(re.findall(r"\bd\.(\w+)", KLANG))
    assert gerate <= {"id", "x", "y", "z", "floorId", "roomId"}, gerate


def test_die_beschriftungen_tragen_eigene_namen_und_nie_einen_der_bezahl_erweiterung_oder_gesperrten_menuepunkte():
    for name in ("Kamera-Cockpit", "Bildschirme live", "Wetter draussen", "Durchsagen-Modul", "Klang & Kino", "Kino"):
        assert name not in KLANG, name
    gesperrt = {"Kameras", "Spur", "Wetter", "Zeitreise", "Durch die Kamera schauen", "Kino"}
    beschriftungen = re.findall(r"""(?:name|titel|textContent|aria-label)\s*[:=]\s*['"`]([^'"`]+)['"`]""", KLANG)
    beschriftungen += re.findall(r"""\bchip\(\s*'([^']+)'""", KLANG) + re.findall(r"""\bel\(\s*'[a-z]+'\s*,\s*(?:'[^']*'|`[^`]*`)\s*,\s*'([^']+)'""", KLANG)
    for b in beschriftungen:
        assert b.strip() not in gesperrt, b
    assert "name: 'Klang'" in KLANG


def test_der_klang_fragt_nie_die_bestandswege_der_musik_und_verspricht_nie_ein_folgen_mir_oder_dir():
    """``/api/media/…`` gibt es nur in der App. «Musik folgt der Bewegung» (Punkt 790) geht über ``klang/folgen``;
    der Hub kennt Bewegungsmelder und keine Personen, darum steht nirgends «folgt mir» oder «folgt dir»."""
    sauber = re.sub(r"//.*|/\*[\s\S]*?\*/", "", KLANG)
    assert "api/media" not in sauber and "/move" not in sauber and "/members" not in sauber and "favorites" not in sauber
    assert not re.search(r"folgt\s+(mir|dir|uns|euch)", sauber, re.IGNORECASE)
    assert sauber.count("'klang/folgen'") == 1


def test_der_klang_hat_einen_eintrag_in_der_doku_der_3d_seite():
    text = (DOKU / "haus3d.md").read_text(encoding="utf-8")
    assert "Klang im 3D-Haus" in text and "klang.js" in text


# ── Nachbesserung nach der ersten Prüfung ───────────────────────────────


@braucht_node
def test_die_seite_rechnet_die_farbe_wie_der_hub_und_der_buchstabe_ist_immer_ein_zeichen():
    """Die Seite rechnet Buchstabe und Farbe aus dem Titel, den sie live hat; wich ihre Rechnung von der des Hubs ab,
    wechselte die Kachel bei der nächsten Abfrage plötzlich die Farbe. Texte mit Umlauten, «ß», geschütztem Leerzeichen
    und griechischen Buchstaben, bei denen sich ``lower()`` und ``toLowerCase()`` leicht unterscheiden könnten."""
    from homepilot.core import haus3dklang

    r = szene("farbindex_wie_der_hub")
    texte = ["Sonntagmorgen", "SRF 3 Live", "Küche Box", "  Gute   Nacht ", "ÄÖÜ", "Straße", "Radio Pilatus",
             "Ünderstand", "", "   ", "x", "Ωmega ΣΑΣ",
             # Zeichen, die Python und JavaScript verschieden für Leerraum halten (U+001F, U+0085, U+FEFF) und solche,
             # die beide so sehen: Die Kachel wechselte sonst bei einem solchen Zeichen im Titel die Farbe.
             "a\x1fb", "a\x85b", "a\ufeffb", "a\u00a0b", "a\u3000b", "a\u2028b", "a\u200bb", "a\x0bb", "a\x1cb"]
    assert r["farben"] == [haus3dklang.farbindex(t) for t in texte]
    # Nur Texte zählen: Eine Zahl überspringt die Seite (kommt nie vor), der Hub ist hier nicht massgeblich.
    assert r["ersterBrauchbarer"] == [
        haus3dklang.farbindex(None, "Küche Box"), haus3dklang.farbindex("", "  ", "x"), 0, haus3dklang.farbindex("x"),
    ]
    # Nicht jede Farbe ist dieselbe: eine Rechnung, die immer 0 gäbe, bestünde den Vergleich oben sonst auch.
    assert len(set(r["farben"])) >= 4
    # Was beide als Leerraum sehen, trennt Wörter (wie ein Leerzeichen); was nur eine Seite so sieht, ist keiner.
    leer = haus3dklang.farbindex("a b")
    assert all(haus3dklang.farbindex(f"a{z}b") == leer for z in ("\u00a0", "\u3000", "\u2028", "\x0b"))
    assert all(haus3dklang.farbindex(f"a{z}b") != leer for z in ("\x1f", "\x85", "\ufeff", "\u200b"))
    assert r["buchstaben"] == [haus3dklang.anfangsbuchstabe("ßtrasse"), "Ǆ", "É"]
    assert r["laenge"] == [1, 1]


@braucht_node
def test_nach_einem_titelwechsel_traegt_die_kachel_sofort_den_buchstaben_und_die_farbe_des_neuen_titels():
    """Der Titel kam live aus ``hass.states``, Buchstabe und Farbe blieben aus der letzten Antwort des Hubs stehen (bis 30 s)."""
    r = szene("titelwechsel_aendert_buchstabe_und_farbe")
    assert r["neu"][0] == "Z" and r["neu"][1] == r["neu"][2]
    assert r["alt"] == ["S", 5]
    assert r["ohneTitelNimmtDieBox"] == "K"


@braucht_node
def test_der_knopf_durchsage_hierher_steht_nur_wo_der_hub_es_erlaubt_und_die_box_es_kann():
    """Ein Kind sah ihn und bekam danach «Durchsagen machen die Erwachsenen»; eine Box ohne ``play_url`` führte in eine Sackgasse."""
    r = szene("durchsage_nur_wo_erlaubt")
    assert r["erlaubt"] == [1, 1]  # in der aufgeklappten Karte und im Blatt
    assert r["kindOhneErlaubnis"] == [0, 0] and r["boxOhnePlayUrl"] == [0, 0] and r["feldFehlt"] == [0, 0]
    assert r["rein"] == [True, False, False, False, False]


@braucht_node
def test_die_karten_weichen_der_etagenleiste_und_dem_raumblatt_von_neonplan_aus():
    """Gemessen: «Zurück» lag unter der Etagenleiste, die Karte der Wohnzimmerbox ganz unter dem Raumblatt - ein Tipp
    traf die Fläche von NeonPlan statt der Taste."""
    r = szene("karten_weichen_der_oberflaeche")
    assert r["ohneTrifftLeiste"] == 1, "ohne die Fläche sässe die Karte darunter - der Fall ist wirklich da"
    assert r["treffer"] == {"leiste": 0, "blatt": 0}
    assert r["anzahl"] == 2


@braucht_node
def test_die_aufgeklappte_karte_hat_vorrang_und_findet_sie_keinen_platz_oeffnet_sich_das_blatt():
    """Gemessen: Karte angetippt, aufgeklappt (grösser) - und weg, hinter «+ n weitere», ohne Rückmeldung; ``offeneKarte``
    blieb gesetzt. Jetzt sortiert die Anordnung die aufgeklappte Karte vor alles, und passt sie nirgends hin, öffnet sich das
    Blatt mit ihrer Box, statt dass sie still verschwindet."""
    r = szene("offene_karte_hat_vorrang_und_ohne_platz_oeffnet_das_blatt")
    # Rein: Die siebte Karte, ganz rechts, bleibt; ohne Vorrang fiele sie heraus (so war es).
    assert r["rein"]["hatOffene"] is True and r["rein"]["weitere"] == 1 and len(r["rein"]["ids"]) == 6
    assert r["ohneVorrangHatOffene"] is False
    # Gezeichnet: Eine Box hinter «+ 3 weitere» klappt auf dem Mehr-Info der Oberfläche auf und steht da.
    assert r["vorher"] == {"karten": 6, "hatV8": False} and r["haken"] is True
    assert r["nachher"]["hatV8"] is True and r["nachher"]["aufgeklappt"] is True and r["nachher"]["karten"] == 6
    assert r["nachher"]["blatt"] is False
    # Ohne Platz selbst für die aufgeklappte Karte: nicht «offen und unsichtbar», sondern das Blatt mit dieser Box.
    assert r["eng"]["zugeklappt"] == 1
    assert r["eng"]["nachTipp"] == {"offen": None, "blatt": True, "blattBox": "media_player.kueche"}
    assert r["eng"]["blaetterNachNochmal"] == 0, "eine weitere Zeichnung öffnet nicht noch ein Blatt"


@braucht_node
def test_der_weitere_knopf_steht_links_vom_rundgang_nie_darunter_und_keine_karte_liegt_unter_ihm():
    """Er lag auf der breiten Bühne ganz unter NeonPlans «Rundgang» (``right: 8px``); ein Tipp öffnete den Rundgang."""
    r = szene("weitere_steht_neben_dem_rundgang_und_oeffnet_das_blatt")
    assert r["karten"] == 6 and r["weitere"] == ["3"]
    assert f"right:{r['leisteRechts']}px" in r["stil"][0] and "top:8px" in r["stil"][0]
    assert r["kartenUnterKnopf"] == 0
    assert r["knoepfeNachDreiZeichnungen"] == 1 and r["derselbeKnopf"] is True, "ein Knopf, an Ort und Stelle fortgeschrieben"
    assert r["blattOffen"] is True


@braucht_node
def test_keine_karte_liegt_unter_der_flaeche_des_weitere_knopfs_auch_wenn_die_erste_zeichnung_ihn_nicht_kannte():
    """Der Knopf wird erst im zweiten Durchlauf reserviert, weil es ihn nur gibt, wenn etwas übrig bleibt. Fiele die
    Reservierung weg, bliebe der Test davor grün (er misst nur die Lage des Knopfs), und ein Tipp träfe die Karte statt
    des Knopfs: Hier stünde die erste Karte ohne sie genau darunter (Mutation belegt)."""
    r = szene("keine_karte_liegt_unter_der_flaeche_des_weitere_knopfs_auch_ohne_sperre_der_ersten_zeichnung")
    assert r["karten"] == 6 and r["weitere"] == "3"
    assert r["darunter"] == []
    assert min(r["oben"]) < 46, "der Fall ist wirklich da: Karten stehen in der Höhe des Knopfs"


@braucht_node
def test_der_editor_schliesst_das_blatt_ein_verborgener_rahmen_fragt_nichts_mehr_und_ein_scheiternder_befehl_hat_einen_satz():
    """Die Seite im ``display:none`` darf keine Anfrage verursachen - auch nicht die letzte, die ein Zeitgeber von vorhin noch
    auslöste (Nachlesen 2,5 s nach einem Befehl, Nachfrage nach den Mitgliedern einer Gruppe nach 4 s). Der Beobachter
    schliesst ein offenes Blatt, sobald die Seite nicht mehr zu sehen ist - beim Wechsel in den Editor, denn er sieht nur
    das Panel; in einem ``display:none``-Rahmen bleibt das Blatt offen, aber stumm. Und eine Taste, deren Befehl scheitert,
    sagt es."""
    r = szene("der_editor_schliesst_das_blatt_ein_verborgener_rahmen_fragt_nichts_und_ein_fehler_hat_einen_satz")
    assert r["blattOffen"] is True and r["beobachter"] == 1
    assert r["sichtbarBleibtOffen"] is True and r["verborgenGeschlossen"] is True
    # Das Nachlesen gibt es wirklich (sonst bewiese «keine Anfrage» nichts) und fragt nur, solange die Seite zu sehen ist.
    assert r["nachlesenGeplant"] == 1 and r["verborgenFragtNichts"] == 0 and r["sichtbarFragt"] == 1
    assert r["gruppeGeplant"] == 1 and r["gruppeVerborgenFragtNichts"] == 0
    satz = [["Das hat nicht geklappt.", "fehler"]]
    assert r["fehler"] == {"absage": satz, "fehlerliste": satz, "nichtOk": satz, "gut": []}


@braucht_node
def test_bei_einer_spielenden_gruppe_ohne_gelesene_mitglieder_fragt_die_seite_nach_vier_sekunden_noch_einmal():
    """Die Linien der Gruppe erschienen erst nach dem Ruhetakt (30 s), nach jedem Neustart des Hubs aufs Neue."""
    r = szene("gruppe_wird_nachgefragt_bis_sie_gelesen_ist")
    assert r["nachErsterAntwort"] == 1 and r["anfragen1"] == 1
    assert r["nachNachfrage"] == {"anfragen": 2, "stand": 1}
    assert r["versuche"] == {"nachfragen": 3, "anfragen": 4, "max": 3}, "höchstens drei Nachfragen, dann gilt der Ruhetakt"
    assert r["still"] == 0 and r["gelesen"] == 0
    assert r["rein"] == [True, False, False, False, False, False]


@braucht_node
def test_im_modus_aus_fragt_die_seite_nichts_solange_kein_blatt_offen_ist():
    """Der Takt lief auch bei «aus» alle 30 s weiter: jede Anfrage ohne etwas zu zeigen."""
    r = szene("aus_fragt_nichts_und_ruhig_holt_gleich_nach")
    assert r["imAus"] == 0 and r["nachZu"] == 0
    assert r["mitBlatt"] == 1 and r["nachRuhig"] == 1


@braucht_node
def test_das_probekonto_erfaehrt_dass_seine_tasten_nichts_schalten_alle_anderen_nicht():
    r = szene("probekonto_tasten_sagen_testmodus")
    assert r["probe"] == ["Testmodus: Es wurde nichts geschaltet."] and r["normal"] == []


@braucht_node
def test_ein_tipp_auf_den_chip_oeffnet_das_blatt_mit_dieser_box_zuoberst():
    """Der Chip «Küche» öffnete das Blatt mit dem Kinderzimmer zuoberst (alphabetisch vorn)."""
    r = szene("blatt_beginnt_mit_der_angetippten_box")
    assert r["chips"] == ["media_player.kinder", "media_player.kueche"]
    assert r["nachTipp"] == ["media_player.kueche", "media_player.kinder"]
    assert r["nachZweitem"][0] == "media_player.kinder"
    assert r["ueberKnopf"] == ["media_player.kinder", "media_player.kueche"]
    assert r["rein"] == [["d", "a", "b"], ["b", "a", "d"], ["d", "a", "b"], ["a", "b"], []]


@braucht_node
def test_die_leiste_stellt_die_box_des_offenen_zimmers_voran():
    """Nur die reine Funktion war geprüft; der Zeichner rief sie nicht mehr (Mutation blieb grün)."""
    r = szene("leiste_stellt_das_offene_zimmer_voran")
    assert r["ohneRaum"][0] == "media_player.kueche" and r["wohnzimmer"][0] == "media_player.wohnen"
    assert r["kueche"][0] == "media_player.kueche"


@braucht_node
def test_ein_wandgeraet_schliesst_das_blatt_nach_genau_einer_minute_ein_telefon_nie():
    r = szene("wandgeraet_schliesst_das_blatt_nach_einer_minute")
    assert r["konstante"] == 60_000 and r["uhr"] is True and r["offenVorher"] is True
    assert r["nachMinute"] is False and r["keineUhrAmTelefon"] == 0


@braucht_node
def test_nach_drei_fehlern_in_folge_stehen_keine_karten_mehr_nach_zwei_noch():
    """Ein Hub, der nicht antwortet, soll keine Karten stehen lassen, die längst nicht mehr stimmen (Mutation blieb grün)."""
    r = szene("ein_stummer_hub_laesst_die_karten_nach_drei_fehlern_fallen")
    assert r["erst"] is True and r["nachZwei"] is True and r["nachDrei"] is False
    assert r["wieder"] is True and r["nachZweiNeuen"] is True, "eine gute Antwort setzt die Zählung zurück"
    assert r["gast"] is False


# ── Musik folgt der Bewegung (Punkt 790) ───────────────────────────────────


@braucht_node
def test_die_rechnungen_zu_musik_folgt_der_bewegung_sagen_nur_was_der_hub_sagt():
    r = szene("folgen_rechnungen")
    assert r["titel"] == "Musik folgt der Bewegung"
    assert r["hinweis"] == (
        "Der Hub erkennt Bewegung, nicht Personen: Ein Kind oder ein Haustier im Nachbarzimmer kann die Musik mitnehmen. "
        "Für Kinder- und Schlafzimmer die Ruhezeit der Durchsage setzen, sonst kann die Musik dorthin ziehen."
    )
    # Ohne Block, ohne Recht, ohne Box: gar nichts anbieten - auch keinen Satz.
    assert r["verborgen"] == ["verborgen"] * 5
    assert r["aus"] == "aus" and r["an"] == "an"
    assert r["nein"]["art"] == "nein" and r["nein"]["satz"].startswith("Diese Musik hat der Hub nicht gestartet")
    assert r["fremd"]["art"] == "fremd"
    assert r["beendetNurMitBox"] == "nein"


@braucht_node
def test_die_aufgeklappte_karte_rechnet_den_bereich_der_bewegung_mit_damit_nichts_abgeschnitten_wird():
    # Am Messstand schnitt die feste Kartenhöhe «endet in 2 h 59 min» unten ab: Der Bereich steht in der Karte,
    # also muss ihn die Platzierung mitrechnen (Schalter 30 + 3, je Zeile 15, je Text 3 Abstand).
    r = szene("folgen_rechnungen")
    ohne, leer, voll, karte = r["hoehe"]
    assert ohne == 0
    assert leer == 15 + 3
    assert voll == 30 + 3 + 4 * 15 + 3 * 3  # 38 Zeichen = eine Zeile, 39 = zwei, «kurz» = eine
    assert karte > 0


@braucht_node
def test_die_restzeit_steht_in_stunden_und_minuten_und_nie_negativ():
    r = szene("folgen_rechnungen")
    assert r["endet"] == ["weniger als eine Minute", "weniger als eine Minute", "1 min", "1 min", "59 min", "1 h", "1 h 1 min", "2 h 10 min", "3 h", "", "", ""]


@braucht_node
def test_die_zeilen_unter_dem_schalter_nennen_den_weg_die_ruhezeit_und_das_ende():
    r = szene("folgen_rechnungen")
    assert r["zeilenVoll"] == ["folgt der Bewegung: Küche → Wohnzimmer", "wartet auf die Ruhezeit", "endet in 2 h 10 min"]
    assert r["zeilenOhneVon"] == ["folgt der Bewegung: Wohnzimmer", "endet in 2 h 10 min"]
    # Das Zimmer, das die Person nicht sehen darf, kommt vom Hub als null: dann steht es nirgends.
    assert r["zeilenOhneRaum"] == ["folgt der Bewegung"]
    # Die Seite rechnet mit der Uhr des Hubs plus der Zeit seit der Antwort, nie mit ihrer eigenen Uhr gegen die des Hubs.
    assert r["zeilenVergangen"][-1] == "endet in 2 h"
    assert r["zeilenFremd"] == []


@braucht_node
def test_nach_dem_ende_steht_der_grund_des_hubs_und_nach_einem_neustart_ein_satz():
    r = szene("folgen_rechnungen")
    assert r["beendet"] == [
        "Folgt der Bewegung nicht mehr: Die Musik hat angehalten.",
        "Folgt der Bewegung nicht mehr.",
        "Folgt der Bewegung nicht mehr.",
    ]
    assert r["neustart"] == [True, False, False, False, False]
    assert r["neustartSichtbar"] == [True, True, False, False, False]
    assert r["eigener"] == [True, False, False]
    assert r["fehler"] == [None, "Gerade spielt nichts.", "Das hat nicht geklappt.", "Das hat nicht geklappt.", "Das hat nicht geklappt."]


@braucht_node
def test_der_schalter_an_der_karte_ruft_den_hub_einmal_liest_danach_nach_und_zeigt_die_zeilen():
    r = szene("folgen_schalter_an_der_karte_ruft_den_hub_und_liest_nach")
    assert r["zu"] == 0  # Die zugeklappte Karte hat keinen Schalter.
    assert r["vorher"]["rolle"] == "switch" and r["vorher"]["an"] == "false"
    # Ein Doppeltipp vor der Antwort ist ein Aufruf.
    assert r["posts"] == [{"box": "media_player.kueche", "an": True}]
    # Ein Weg, kein Raten: erst die Anfrage, dann das Nachlesen des Standes.
    assert r["reihe"] == ["klang/folgen", "klang"]
    assert r["nachher"]["an"] == "true"
    assert r["nachher"]["texte"][1:] == ["folgt der Bewegung: Küche → Wohnzimmer", "wartet auf die Ruhezeit", "endet in 2 h 10 min"]
    # Wo es nicht geht, steht der Satz des Hubs statt des Schalters.
    assert r["wohnenSchalter"] == 0 and r["wohnenSchalterOffen"] == 0
    assert r["wohnenSatz"] == ["Diese Musik hat der Hub nicht gestartet - sie lässt sich nicht mitnehmen."]


@braucht_node
def test_ausschalten_schickt_an_false_und_die_zeilen_verschwinden():
    r = szene("folgen_aus_ruft_den_hub_mit_an_false")
    assert r["vorher"] == "true" and r["nachher"] == "false" and r["zeilen"] == []
    assert r["posts"] == [{"box": "media_player.kueche", "an": False}]


@braucht_node
def test_ohne_recht_gibt_es_weder_schalter_noch_satz_noch_hinweis_auch_bei_einem_aelteren_hub():
    r = szene("folgen_ohne_recht_gibt_es_nichts_nicht_einmal_einen_satz")
    assert r["karte"] == [] and r["schalter"] == 0 and r["blatt"] == [] and r["bereiche"] == 0
    assert r["alterHub"] == {"schalter": 0, "hinweis": 0}


@braucht_node
def test_das_blatt_zeigt_schalter_den_offenen_satz_den_grund_nach_dem_ende_und_den_neustart_genau_einmal():
    r = szene("folgen_im_blatt_mit_satz_beendet_zeile_und_neustart")
    assert r["schalter"] == 1 and r["hinweis"] == 1 and r["wohnen"] == 1
    assert r["beendet"] == ["Folgt der Bewegung nicht mehr: Die Musik hat angehalten."]
    assert r["neustart"] == 1
    # Ohne eigenen Auftrag davor ist ein Wechsel von ``hub_seit`` kein Grund für ein Wort.
    assert r["neustartOhneAuftrag"] == 0


@braucht_node
def test_ein_neustart_des_hubs_wird_auch_nach_einer_pause_ueber_drei_abfragen_gemeldet():
    """Befund bild2-N1: Nach drei Fehlschlägen wirft die Seite ihre Daten weg; dass der Auftrag einmal da war,
    steht in einer eigenen Merkzahl (``hatteAuftrag``). Ohne sie schwieg die Seite nach jedem echten Neustart
    (er dauert länger als 15 s) - der Schalter stand aus, ohne ein Wort."""
    r = szene("folgen_neustart_nach_langer_pause_des_hubs_wird_trotzdem_gemeldet")
    assert r["vorher"] is True
    assert r["hatDatenWaehrendDerPause"] is False and r["merktAuftragWaehrendDerPause"] is True
    assert r["neustart"] == 1
    assert r["hatteDanach"] is False
    # Lief der Hub durch, ist die lange Pause kein Neustart; ohne eigenen Auftrag oder nach dessen Ende gibt es nichts zu melden.
    assert r["ohneNeustart"] == 0
    assert r["ohneAuftrag"] == 0
    assert r["endeVorDerPause"] is False and r["geendetVorPause"] == 0


@braucht_node
def test_nach_ruhen_loest_der_schalter_keinen_aufruf_aus_und_der_hubstand_ist_vergessen():
    """Ein verborgener Rahmen macht null Anfragen: auch nicht über einen Schalter, den ein früheres Blatt hielt
    (der Guard «pausiert» in ``folgenSetzen``), und der Stand des Hubs bleibt nicht im Speicher (``hubSeit``)."""
    r = szene("folgen_nach_ruhen_ist_der_schalter_stumm_und_der_hubstand_vergessen")
    assert r["hubSeitVorher"] == 1000 and r["hubSeitNachher"] is None
    assert r["hatteVorher"] is True and r["hatteNachher"] is False
    assert r["anfragenImRuhen"] == 0 and r["posts"] == 0


@braucht_node
def test_eine_absage_des_hubs_steht_als_satz_da_und_der_schalter_bleibt_aus():
    r = szene("folgen_absage_des_hubs_steht_als_satz_und_der_schalter_bleibt")
    assert r == {"satz": 1, "an": "false", "netz": 1}


@braucht_node
def test_ein_fremder_auftrag_zeigt_nur_dass_er_laeuft_und_beenden_nur_wo_der_hub_es_erlaubt():
    r = szene("folgen_fremder_auftrag_zeigt_nur_laeuft_schon")
    assert r["nurSatz"] == {"schalter": 0, "an": None, "satz": 1, "zeilen": 0}
    assert r["darfBeenden"]["schalter"] == 1 and r["darfBeenden"]["zeilen"] == 0
    assert r["darfBeenden"]["post"] == [{"box": "media_player.kueche", "an": False}]


@braucht_node
def test_musik_folgt_der_bewegung_braucht_keinen_zeitgeber_und_ein_verborgener_rahmen_fragt_nichts():
    r = szene("folgen_ohne_zeitgeber_und_ein_verborgener_rahmen_fragt_nichts")
    assert r["neueZeitgeber"] == 0 and r["takte"] is True and r["zeichnungen"] is True
    assert r["verborgen"] == {"anfragen": 0, "uhren": 0, "neu": 0}


def test_klang_js_baut_den_neuen_bereich_nur_mit_textcontent_und_nur_ueber_die_anfrage_der_bruecke():
    sauber = re.sub(r"//.*|/\*[\s\S]*?\*/", "", KLANG)
    for verboten in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", "fetch(", "XMLHttpRequest",
                     "sendBeacon", "new WebSocket", "EventSource", "new Worker", "?token=", "location."):
        assert verboten not in sauber, verboten


def test_die_beschriftung_des_schalters_nennt_keine_bezahl_erweiterung_und_kein_gesperrtes_menue():
    for name in ("Kamera-Cockpit", "Bildschirme live", "Wetter draussen", "Durchsagen-Modul", "Klang & Kino"):
        assert name not in KLANG, name
