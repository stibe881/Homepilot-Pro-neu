"""Die Wetterlage im 3D-Haus (Punkt 785): ``wetter.js`` ohne Browser, und was an ihr hängt.

``tests/js/wetter_harness.mjs`` lädt die echte Datei in node und ruft die reinen
Rechnungen auf (Dach-Gitter, Blickpunkt, Blitzkurve, Tönung, Windrichtung,
Zeichenplan). Was das **nicht** misst: Zeichnen, Layout, Safari - das steht im
Bericht der Stufe (Messung im Chromium) und unter «Am Gerät zu prüfen» in
``docs/haus3d.md``. Die Hub-Seite (Übersetzung, Quelle, Route) prüft
``test_haus3dwetter.py``.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from homepilot.core import haus3dwetter

PAKET = Path(__file__).resolve().parents[1] / "homepilot" / "haus3d"
HARNESS = Path(__file__).resolve().parent / "js" / "wetter_harness.mjs"
WETTER = (PAKET / "wetter.js").read_text(encoding="utf-8")
BRUECKE = (PAKET / "bruecke.js").read_text(encoding="utf-8")
BUENDEL = (PAKET / "neonplan" / "neonplan3d-3d.js").read_text(encoding="utf-8")

NODE = shutil.which("node")
braucht_node = pytest.mark.skipif(NODE is None, reason="node ist nicht installiert")


def szene(name: str) -> dict:
    lauf = subprocess.run(
        [NODE, str(HARNESS), str(PAKET / "wetter.js"), name],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr
    return json.loads(lauf.stdout.strip().splitlines()[-1])


@braucht_node
def test_wetter_js_ist_gueltiges_javascript_und_ein_modul():
    lauf = subprocess.run([NODE, "--check", str(PAKET / "wetter.js")], capture_output=True, text=True, check=False)
    assert lauf.returncode == 0, lauf.stderr


@braucht_node
def test_das_laden_der_datei_setzt_nichts_in_gang():
    """Die Brücke lädt jede Datei der Liste für jeden: Ohne ``start`` gibt es keinen
    Zeitgeber, keinen Bildabruf und keinen Hörer."""
    r = szene("laden_ohne_nebenwirkung")
    assert r["vorher"] == r["nachher"] == {"timeout": 0, "interval": 0, "frame": 0, "hoerer": 0}
    assert {"start", "ruhen", "weiter", "ende", "diagnose"} <= set(r["exporte"])


# ── Das Dach-Gitter ─────────────────────────────────────────────────────────


@braucht_node
def test_das_dach_gitter_kennt_die_l_form_und_die_hoechste_deckende_etage():
    r = szene("dach_gitter")
    assert r["imL"] == 3 and r["imLEcke"] == 3
    # In der Kerbe der L-Form ist kein Dach: Dort fällt der Regen bis zum Boden.
    assert r["ausserhalbLKerbe"] == 0 and r["weitDraussen"] == 0
    # Über dem kleinen Raum liegt das Dach des Obergeschosses, nicht das darunter.
    assert r["unterObergeschoss"] == 6
    assert r["typ"] == "Int16Array"


@braucht_node
def test_eine_etage_die_nicht_deckt_faengt_keinen_regen():
    """Ausgeblendet oder als Geist abgeblendet: Man sieht durch sie hindurch, also
    muss der Regen es auch."""
    r = szene("dach_gitter")
    assert r["leer"] is True and r["nurGeist"] is True
    # Ein Geist-Obergeschoss über einem deckenden Erdgeschoss: Das Dach liegt auf dem Erdgeschoss (3), nicht auf dem Geist (6).
    assert r["geistDarueber"] == 3
    assert r["geistOben"] == 0  # das Erdgeschoss ist Geist: ausserhalb des kleinen Raums nichts
    assert r["geistMitObergeschoss"] == 6
    assert r["keinGitter"] == 0.5  # ohne Gitter gilt der Boden


@braucht_node
def test_das_gitter_haelt_die_zellengrenze_auch_bei_riesigen_plaenen():
    r = szene("dach_gitter_bleibt_unter_der_zellengrenze")
    assert r["zellen"] <= r["grenze"]
    assert r["zelle"] > 0.25


@braucht_node
def test_im_rundgang_unter_einem_dach_gibt_es_von_innen_keinen_niederschlag():
    r = szene("unter_dem_dach")
    assert r == {"drinnen": True, "auf_dem_dach": False, "draussen": False, "ohneGitter": False}


@braucht_node
def test_etagen_werden_nach_ist_hoehe_geordnet_und_kaputte_raeume_uebersprungen():
    r = szene("etagen_lesen")
    assert r["reihenfolge"] == ["ug", "eg", "og"]
    assert r["oben"] == [0, 2.5, 5.1]
    # Zwei kaputte Räume (zwei Punkte, NaN) und ein ``null`` fallen weg.
    assert r["raeume"] == [0, 1, 1]
    # Das Geist-Obergeschoss und das ausgeblendete Untergeschoss tragen kein Dach.
    assert r["deckt"] == [False, True, False]
    assert r["ohneViewer"] == [] and r["ohneBasis"] == []


@braucht_node
def test_das_gitter_wird_nicht_neu_gerechnet_wenn_nur_die_hoehen_gleiten():
    r = szene("etagen_lesen")
    assert r["schluesselGleich"] is True
    assert r["schluesselAndersBeiGeist"] is True


# ── Blickpunkt und Projektion ───────────────────────────────────────────────


@braucht_node
def test_der_blickpunkt_ist_der_schnittpunkt_der_blickachse_mit_der_ebene():
    r = szene("blickpunkt")
    assert r["schraeg"] == {"x": 0, "z": 0, "d": 14.14}
    for nichts in ("waagerecht", "nachOben", "nan", "zuNah"):
        assert r[nichts] is None, nichts
    assert r["weitMinimum"] == 4 and r["weitMaximum"] == 70
    assert 4 < r["weitMitte"] < 70


@braucht_node
def test_ein_fast_waagerechter_blick_trifft_die_ebene_nicht_aber_ein_etwas_steilerer_schon():
    """Die Grenze liegt bei 0,05 Neigung: Aus 1000 m Höhe wäre der Blickpunkt sonst
    Kilometer entfernt - das Volumen um ihn herum ergäbe keinen Regen mehr."""
    r = szene("blickpunkt")
    assert r["fastWaagerecht"] is None
    assert r["geradeSteilGenug"] is not None and r["geradeSteilGenug"]["d"] > 1000


@braucht_node
def test_die_projektion_der_wetterdatei_gleicht_der_der_buehnenhilfe():
    r = szene("projektion_gleicht_der_buehne")
    assert r["funktionen"] == "function"
    assert max(r["abweichung"]) < 1e-6


# ── Blitz ───────────────────────────────────────────────────────────────────


@braucht_node
def test_ein_blitz_hat_hoechstens_zwei_spitzen_in_einer_sekunde_und_klingt_ab():
    r = szene("blitz_kurve_und_abstand")
    assert len(r["spitzen"]) == 2 and r["jeSekunde"] <= 2
    assert r["max"] <= 1.0
    assert r["vorDemEinsatz"] == 0
    assert r["nachEinerSekunde"] < 0.01


@braucht_node
def test_zwischen_zwei_blitzen_liegen_mindestens_sechs_sekunden():
    r = szene("blitz_kurve_und_abstand")
    assert r["abstandMin"] >= 6 and r["deckel"]["abstand"] == 6
    assert r["abstandMax"] <= 40
    # Unsinn rechnet sich in eine gültige Zahl, nie in NaN oder unter die Grenze.
    assert all(6 <= a <= 40 for a in r["abstandUnsinn"])


@braucht_node
def test_die_aufhellung_durch_blitze_ist_gedeckelt():
    r = szene("blitz_kurve_und_abstand")
    assert r["deckel"]["hinten"] == 0.16 and r["deckel"]["vorn"] == 0.05


def test_der_blitzabstand_wird_nach_jedem_blitz_und_beim_ersten_neu_gesetzt():
    """Quelltext-Probe: Der erste Blitz eines Gewitters kommt nach einer Weile, nicht
    beim ersten Bild, und jeder Blitz hält den Mindestabstand zum vorigen ein."""
    assert "blitzNaechster = zeit + 1.5" in WETTER
    assert "zeit - letzterBlitz >= BLITZ_ABSTAND_MIN" in WETTER
    assert "blitzNaechster = zeit + blitzAbstand(" in WETTER


# ── Tönung, Wind, Teilchen ──────────────────────────────────────────────────


@braucht_node
def test_die_toenung_ist_nie_dichter_als_62_prozent_und_nachts_schwaecher():
    r = szene("toenung_und_helle")
    assert r["klarTag"] == 0 and r["vollTag"] == 0.62 and r["ueber"] == 0.62 and r["unter"] == 0
    assert 0 < r["vollNacht"] < r["vollTag"]
    assert r["nan"] == 0
    assert r["helleNacht"] == 0 and r["helleTag"] == 1 and r["helleUnbekannt"] == 0.6


@braucht_node
def test_die_windrichtung_rechnet_in_js_und_python_gleich():
    r = szene("wind_richtung_und_vektor")
    for woher, north, name in ((0, 0, "nordwind"), (90, 0, "ostwind"), (225, 0, "suedwest"), (0, 90, "gedreht")):
        py = haus3dwetter.richtung_nach_welt(woher, north)
        assert py is not None
        assert [round(x, 3) for x in py] == r[name], name
    assert r["ohneRichtung"] is None and r["nanRichtung"] is None


@braucht_node
def test_boeen_machen_den_wind_nie_staerker_als_das_1_45_fache_und_ohne_wind_steht_alles():
    r = szene("wind_richtung_und_vektor")
    assert r["still"] == [0, 0]
    assert r["groesstesVerhaeltnis"] <= 1.45 + 1e-9
    assert r["ohneRichtungFest"] == [6.3, 2.7]
    assert r["schneeLangsamer"] is True


@braucht_node
def test_nie_mehr_als_600_teilchen_und_ohne_art_oder_guete_keines():
    r = szene("teilchen_anzahl")
    assert r["deckel"] == 600 and r["riesig"] == 600
    assert r["gueteNull"] == 0 and r["unsinn"] == [0, 0, 0]
    assert r["alle"]["kein"] == [0, 0, 0, 0]
    for art in ("niesel", "regen", "eisregen", "schnee"):
        werte = r["alle"][art]
        assert werte[0] == 0 and werte == sorted(werte) and max(werte) <= 600, art
    assert r["alle"]["regen"][1] < r["zwischen"] < r["alle"]["regen"][2]


@braucht_node
def test_der_waechter_senkt_die_guete_bei_langsamen_bildern_und_hebt_sie_langsam_wieder():
    r = szene("waechter_senkt_die_guete")
    assert r["anlaufGuete"] == [1]  # die ersten Bilder zählen nicht
    assert r["tief"] == 0.25 and r["boden"] is True
    assert 0.25 < r["danach"] <= 1
    assert r["altUnveraendert"] is True  # reine Funktion


@braucht_node
def test_glaetten_und_klemmen_sind_gutartig():
    r = szene("glaetten_und_klemmen")
    assert r == {"zielNach5Tau": True, "ohneZeit": 0.3, "tauNull": True, "klemme": [1, 0, 0.5]}


# ── Stufen, Standard, Zeichenplan ───────────────────────────────────────────


@braucht_node
def test_auf_wandgeraeten_und_geteilten_tablets_ist_der_regen_von_selbst_aus():
    r = szene("standard_und_speicher")
    assert (r["normal"], r["ohneArgument"]) == ("voll", "voll")
    assert r["wand"] == "sparsam" and r["geteilt"] == "sparsam"


@braucht_node
def test_gespeicherte_einstellungen_werden_geprueft_und_nie_geworfen():
    r = szene("standard_und_speicher")
    assert r["gut"] == {"stufe": "aus", "blitz": False}
    for kaputt in ("leer", "kaputt", "feld", "fremdeStufe"):
        assert r[kaputt] == {"stufe": None, "blitz": True}, kaputt
    assert r["schluessel"] == "homepilot.haus3d.wetter"


@braucht_node
def test_der_leerlauf_gilt_nur_auf_wandgeraeten_nach_drei_minuten():
    r = szene("standard_und_speicher")
    assert r["leerlaufNein"] is False and r["leerlaufJa"] is True and r["leerlaufNochNicht"] is False


@braucht_node
def test_der_zeichenplan_haelt_stufen_blitzschalter_und_bewegung_reduzieren_ein():
    r = szene("zeichenplan_matrix")
    # aus und keine Lage: nichts.
    for nichts in ("aus", "keineLage"):
        assert not any(r[nichts][k] for k in ("an", "toenung", "wolkenbank", "blitz", "hagel")), nichts
        assert r[nichts]["art"] == "kein"
    # sparsam: getönt, mit Wolken und Nebel hinten - nie ein Teilchen, nie ein Blitz.
    for name in ("sparsamRegen", "sparsamGewitter"):
        assert r[name]["toenung"] and r[name]["wolkenbank"]
        assert r[name]["art"] == "kein" and r[name]["staerke"] == 0 and not r[name]["blitz"], name
        assert r[name]["nebelVorn"] == 0 and r[name]["nebelHinten"] > 0
    assert r["vollRegen"]["art"] == "regen" and r["vollRegen"]["staerke"] == 2
    assert r["vollGewitter"]["blitz"] is True and r["vollGewitter"]["hagel"] is True
    # Blitze nur im Gewitter und nur mit dem Schalter.
    assert r["vollRegenMitBlitzSchalter"]["blitz"] is False
    assert r["vollGewitterOhneBlitzSchalter"]["blitz"] is False
    # Bewegung reduzieren: keine Teilchen, kein Blitz, keine wandernden Wolken.
    ruhe = r["wenigBewegung"]
    assert ruhe["art"] == "kein" and ruhe["staerke"] == 0 and not ruhe["blitz"] and not ruhe["wolkenWandern"]
    assert ruhe["toenung"] is True
    # Leerlauf eines Wandgeräts und Rundgang: nur noch die Tönung.
    for name in ("leerlauf", "innen"):
        assert r[name]["art"] == "kein" and not r[name]["blitz"] and r[name]["toenung"], name
    assert r["innen"]["nebelVorn"] == 0
    assert r["klarVoll"]["art"] == "kein" and r["klarVoll"]["blitz"] is False


@braucht_node
def test_die_antwort_des_hubs_wird_geklemmt_und_ein_altes_bild_nicht_gezeichnet():
    r = szene("antwort_auswerten")
    gut = r["gut"]["lage"]
    assert gut["staerke"] == 3 and gut["nebel"] == 0 and gut["wolken"] == 1
    assert gut["hagel"] is False  # nur ein echtes ``true`` zählt
    assert gut["wind"] == {"staerke": 1, "boeen": 0, "woher": 225}
    assert r["gut"]["satz"].startswith("Leichter Regen") and r["gut"]["sonnenhoehe"] == 12.5
    for kein in ("nichts", "kein", "keineLage", "zuAltImHub", "zuAltUnterwegs", "ohneAlter", "fremdeArt"):
        assert r[kein]["lage"] is None, kein
    assert r["zuAltImHub"]["grund"] == "zu_alt" and r["zuAltUnterwegs"]["grund"] == "zu_alt"
    assert r["geradeNoch"]["lage"] is not None
    assert r["keineLage"]["grund"] == "nicht_erreichbar" and r["fremdeArt"]["grund"] == "kein_code"
    # Ohne Niederschlag fällt nichts und blitzt nichts - auch wenn jemand es mitschickt.
    k = r["keinMitStaerke"]["lage"]
    assert k["staerke"] == 0 and k["blitz"] is False and k["hagel"] is False
    assert r["langerSatz"] == 160
    assert r["ohneWind"] == {"staerke": 0, "boeen": 0, "woher": None}


# ── Das Paket: Namen, Wächter, Verdrahtung ──────────────────────────────────

GESPERRT = (
    "setWeather", "setScreens", "setSound", "lookThrough", "setAnchors",
    "camera-look", "camera-wall", "frame_source", "license/get", "packs/list", "skyDisc", "weatherBox",
)


def test_wetter_js_beruehrt_keine_gesperrte_funktion_von_neonplan():
    for name in GESPERRT:
        assert name not in WETTER, name
    # Die Wetterfelder des Engine-Objekts: nie gelesen, nie geschrieben.
    assert not re.search(r"viewer\s*\.\s*(weather|screens|sound|anchors)\b", WETTER)
    assert not re.search(r"\.(rain|snow|mist)\s*=", WETTER)


def test_wetter_js_nennt_keinen_bezahlnamen_und_keinen_gesperrten_menuepunkt_als_beschriftung():
    for name in ("Wetter draussen", "Kamera-Cockpit", "Bildschirme live", "Durchsagen-Modul", "Klang & Kino"):
        assert name not in WETTER, name
    beschriftungen = re.findall(r"""(?:name|titel|textContent|aria-label)\s*[:=]\s*['"`]([^'"`]+)['"`]""", WETTER)
    for b in beschriftungen:
        assert b.strip() not in {"Wetter", "Kameras", "Spur", "Zeitreise", "Durch die Kamera schauen"}, b
    assert "name: 'Wetterlage'" in WETTER or "'Wetterlage'" in WETTER


def test_die_gelesenen_felder_des_engine_objekts_kommen_im_neonplan_buendel_vor():
    """Ändert ein Auffrischen von NeonPlan einen dieser Namen, soll das hier auffallen,
    nicht erst, wenn kein Regen mehr fällt."""
    for feld in (
        "projectionMatrix", "matrixWorldInverse", "settings.north", "floor.height", "floor.elevation",
        "floors.push({floor:", ".rooms", ".points", "viewKey", "group:",
    ):
        assert feld in BUENDEL, feld


def test_wetter_js_liest_nur_felder_die_in_der_probe_der_buehnenhilfe_oder_im_buendel_stehen():
    gelesen = set(re.findall(r"z\.viewer\.(\w+)", WETTER)) | set(re.findall(r"viewer\.(\w+)", WETTER))
    assert gelesen <= {"camera", "floors", "viewKey", "building"}, gelesen


def test_wetter_js_ist_in_beiden_listen_eingetragen_und_der_schluessel_in_der_whitelist():
    assert "['wetter.js', () => import('./wetter.js')]" in BRUECKE
    buehne = (PAKET / "buehne.js").read_text(encoding="utf-8")
    # Der Schlüssel der Wetterlage steht in der Liste (der des Kamerablicks kommt dazu, Punkt 786).
    assert re.search(r"SPEICHER_SCHLUESSEL = Object\.freeze\(\['homepilot\.haus3d\.wetter'(?:, '[a-z.0-9]+')*\]\)", buehne)
    assert "const SPEICHER_KEY = 'homepilot.haus3d.wetter'" in WETTER.replace("export ", "")


def test_wetter_js_hat_keine_eigene_schleife_und_keine_eigene_sichtbarkeitspruefung():
    """Die gemeinsame Grundlage der Stufe 1: ein Taktgeber, eine Bildschleife, ein Dock."""
    for roh in ("requestAnimationFrame", "setInterval", "IntersectionObserver", "visibilitychange", "visibilityState"):
        assert roh not in WETTER, roh
    assert "takt('wetter-lage', ABFRAGE_MS" in WETTER
    assert "dockKnopf('wetterlage'" in WETTER
    assert "anfrage('wetter'" in WETTER


def test_der_dock_knopf_heisst_wetterlage_und_gehoert_zur_gruppe_homepilot():
    assert "name: 'Wetterlage'" in WETTER
    buehne = (PAKET / "buehne.js").read_text(encoding="utf-8")
    assert "HomePilot" in buehne


# ── Festgenagelte Zusagen (die Zahlen stehen auch in der Doku) ───────────────


@braucht_node
def test_die_festen_zahlen_sind_die_zugesagten_und_nicht_nur_dieselben_wie_im_code():
    """Ein Test gegen die Konstante selbst fiele nie auf: Abfrage alle zwei Minuten,
    zwanzig Bilder je Sekunde, drei Minuten bis zum Leerlauf, höchstens 600 Teilchen."""
    r = szene("konstanten")
    assert r["abfrageMs"] == 120000
    assert r["bilderJeSekunde"] == 20
    assert r["leerlaufMs"] == 180000
    assert r["maxTeilchen"] == 600
    assert r["fensterUnten"] == 112
    # Auflösung der Ebenen (Anteil der Bühne) und Aufprallringe: sie bestimmen, was das Zeichnen kostet.
    assert (r["skalaVoll"], r["skalaSparsam"]) == (0.75, 0.6)
    assert r["maxRinge"] == 40
    # Nachfragen beim Stand: frühestens nach dem halben Takt.
    assert r["weiterAbstandMs"] == 60000


@braucht_node
def test_die_wolkenbank_gilt_erst_ueber_fuenf_prozent_und_nie_ohne_plan():
    r = szene("wolkenbank_und_abfrage")
    assert r["klar"] is False and r["fastKlar"] is True and r["bewoelkt"] is True
    assert r["ohneBankImPlan"] is False and r["keinPlan"] is False and r["unsinn"] is False


def test_die_wolkenwanderung_haengt_an_derselben_frage_wie_die_anzeige_der_bank():
    """Bei klarem Himmel ist die Bank mit ``display:none`` verborgen. Läuft ihre
    Animation weiter, tickt Chromium sie auf dem Hauptfaden (gemessen: 60
    Stilberechnungen je Sekunde, 6 bis 8 % einer CPU, bei null Zeichnungen).
    Anzeige und Wanderung dürfen deshalb nicht verschieden entscheiden."""
    bild = WETTER[WETTER.index("function bild("):]
    assert "const bank = wolkenbankSichtbar(plan, ist.wolken);" in bild
    assert "k.wolken.style.display = bank ? '' : 'none';" in bild
    assert "wolkenWandern(plan.wolkenWandern && bank);" in bild
    assert "wolkenWandern(plan.wolkenWandern && plan.wolkenbank)" not in WETTER


@braucht_node
def test_mit_stufe_aus_und_geschlossenem_fenster_fragt_der_takt_nicht():
    r = szene("wolkenbank_und_abfrage")
    assert r["abfrageAus"] is False
    assert r["abfrageAusMitFenster"] is True and r["abfrageSparsam"] is True and r["abfrageVoll"] is True
    # Auch am echten Takt: nichts geht an den Hub, solange nichts zu sehen und nichts offen ist.
    f = szene("fenster_und_ruhen")
    assert f["anfragenAusZu"] == 0
    assert f["fensterOffen"] is True and f["anfragenAusOffen"] == 1


@braucht_node
def test_das_wetterfenster_teilt_sich_den_platz_mit_der_kamerawand_in_beide_richtungen():
    """Beide Fenster sitzen rechts über dem Dock: Öffnet eines, schliesst sich das andere (Punkt 786;
    gemessen bei 1180 x 820, dass der Text des Wetterfensters durch die Wand schimmerte)."""
    r = szene("das_fenster_teilt_sich_den_platz_mit_der_kamerawand")
    assert r["angemeldet"] == ["wetter"]
    assert r["nachAuf"] == {"offen": True, "kameraZu": 1}
    assert r["nachFremderOeffnung"] == {"offen": False}
    # Wieder auf (die Kamerawand wird ein zweites Mal gerufen), dann zu.
    assert r["nachZu"] == {"offen": False, "kameraZu": 2}
    assert r["nachEnde"] == ["kamera"], "das Wetterfenster hat sich abgemeldet (der Rest ist die Attrappe der Kamera)"


@braucht_node
def test_die_vorschau_verschwindet_mit_dem_fenster_und_ruhen_schliesst_es():
    f = szene("fenster_und_ruhen")
    assert f["vorschauGesetzt"] == "Regen"
    assert f["nachSchliessen"] == {"offen": False, "vorschau": None, "knopfAn": False}
    # Der Zugang pausiert (Abmeldung, Seite verborgen ...): kein offenes Fenster, kein Probelauf bleibt.
    assert f["vorRuhen"] == {"offen": True, "vorschau": "Schnee"}
    assert f["nachRuhen"] == {"offen": False, "vorschau": None, "knopfAn": False}


@braucht_node
def test_nach_dem_abschalten_beginnt_der_blitz_neu_und_nicht_mitten_im_schlag():
    r = szene("blitz_zustand")
    assert r["anfang"] == {"beginn": -1, "naechster": 0}
    assert r["geplant"]["naechster"] == 1.5 and r["geplant"]["beginn"] == -1
    assert r["laeuft"]["beginn"] == 2
    # Schalter, «Bewegung reduzieren», Leerlauf und Rundgang gelten sofort.
    assert r["abgeschaltet"] == {"beginn": -1, "naechster": 0}
    assert r["neuGeplant"]["naechster"] == 21.5 and r["neuGeplant"]["beginn"] == -1


# ── Das Fenster über dem Dock ────────────────────────────────────────────────


@braucht_node
def test_das_fenster_sitzt_ueber_der_oberkante_des_docks_und_ohne_dock_im_festen_abstand():
    """NeonPlans Dock liegt über der Bühne: Ragt das Fenster hinein, malt «Anzeige»
    über die Stufenzeile (gemessen 320 × 568)."""
    r = szene("fenster_raum")
    # Bühne 100 bis 900, Dock ab 840: 60 Schritte darüber plus 8 Abstand.
    assert r["dockUnten"] == {"unten": 68, "maxHoehe": 720, "kompakt": False}
    assert r["dockHoch"]["unten"] == 408
    for ohne in ("ohneDock", "dockAusserhalb", "dockUeberBuehne", "dockNaN"):
        assert r[ohne]["unten"] == 112, ohne
    # Gemessen auf 320 × 568: Das Dock beginnt bei 424, die Bühne bei 267 bis 568.
    assert r["niedrig"] == {"unten": 152, "maxHoehe": 137, "kompakt": True}


@braucht_node
def test_wenig_hoehe_laesst_die_nebensaetze_weg_und_die_grenze_liegt_bei_300():
    r = szene("fenster_raum")
    assert r["kompaktUnter"] == 300
    assert r["grenzeGenau"] == {"unten": 188, "maxHoehe": 300, "kompakt": False}
    assert r["grenzeKnapp"] == {"unten": 189, "maxHoehe": 299, "kompakt": True}
    assert r["kaputteBuehne"]["kompakt"] is True and r["kaputteBuehne"]["maxHoehe"] == 0


def test_das_fenster_wird_bei_jeder_aenderung_der_buehne_neu_gelegt():
    assert "zeichnen: fensterLegen" in WETTER
    assert "fensterLegen();" in WETTER[WETTER.index("function fensterAuf()"):]


# ── Wann die Wetterdatei den Hub fragt ───────────────────────────────────────


@braucht_node
def test_zehn_staende_in_einer_sekunde_holen_das_wetter_nur_einmal():
    """Die Brücke ruft ``weiter`` bei jedem Stand. Ohne WebSocket (Proxy ohne WS) kommt
    der Stand per HTTP im Sekundentakt: gemessen holte das 8 Wetterabrufe in 100 s, wo
    der Takt einen gäbe."""
    r = szene("weiter_fragt_nur_wenn_noetig")
    assert r["zehnStaende"] == 1
    # Nach dem halben Takt darf es wieder sein, nicht früher.
    assert r["nachMindestabstand"] == 2
    assert r["rein"] == {
        "pausiertImmer": True,
        "nochNieGefragt": True,
        "geradeGefragt": False,
        "knappDavor": False,
        "genau": True,
        "abstand": 60000,
    }


@braucht_node
def test_nach_einer_pause_holt_der_naechste_stand_die_vergessene_lage_sofort():
    r = szene("weiter_fragt_nur_wenn_noetig")
    assert r["nachRuhen"] is False  # die Lage ist vergessen ...
    assert r["nachPause"] == 3 and r["hatWiederDaten"] is True  # ... und sofort wieder da


@braucht_node
def test_ein_verborgenes_haus_fragt_nicht_und_die_pause_gilt_danach_noch():
    r = szene("weiter_fragt_nur_wenn_noetig")
    assert r["verborgen"] == r["nachPause"]
    assert r["dannSichtbar"] == r["verborgen"] + 1


@braucht_node
def test_bei_stufe_aus_und_geschlossenem_fenster_fragt_auch_weiter_nicht():
    assert szene("weiter_bei_stufe_aus_fragt_nicht") == {"anfragen": 0}


@braucht_node
def test_die_antwort_geteilt_setzt_ohne_gespeicherte_wahl_die_stufe_sparsam():
    """Die Verdrahtung, nicht nur ``standardStufe``: Ein geteiltes Wandtablet erfährt es
    erst aus der Antwort des Hubs."""
    r = szene("abfrage_geteilt_sperre_und_fehler")
    assert (r["vorher"], r["geteiltStufe"], r["geteiltMerker"]) == ("voll", "sparsam", True)
    assert r["nichtGeteilt"] == "voll"
    # Wer gewählt hat, behält seine Wahl - auch auf einem geteilten Tablet.
    assert r["gewaehltBleibt"] == "voll"


@braucht_node
def test_zwei_abrufe_zugleich_sind_eine_anfrage():
    r = szene("abfrage_geteilt_sperre_und_fehler")
    assert r["doppel"] == 1
    assert r["nachAntwort"] == 2  # danach darf wieder gefragt werden


@braucht_node
def test_ein_fehler_beim_abruf_laesst_die_letzte_lage_stehen():
    """Sie altert von selbst aus (``zu_alt``); ein kurzer Aussetzer löscht das Wetter nicht."""
    r = szene("abfrage_geteilt_sperre_und_fehler")
    assert r["vorFehler"] is True
    assert r["nachFehler"] == {"hatDaten": True, "fehler": 1}
    assert r["nachFehlerStatus"] == {"hatDaten": True, "fehler": 2}


@braucht_node
def test_das_oeffnen_des_fensters_fragt_frisch_nach_wenn_die_lage_aelter_als_eine_minute_ist():
    r = szene("abfrage_geteilt_sperre_und_fehler")
    assert r["fensterErstes"] == 1
    assert r["fensterZweitesGleich"] == 1  # von eben: keine neue Anfrage
    assert r["fensterNachMinute"] == 2
    assert szene("fenster_und_ruhen")["anfragenBeimOeffnen"] == 1


# ── Wandgeräte: was als Berührung gilt ───────────────────────────────────────


@braucht_node
def test_ein_wandgeraet_ist_nur_ein_zugang_mit_panel_genau_true():
    """Ein Gerät ohne Angabe wäre sonst ein Wandgerät: Stufe «sparsam», Leerlauf nach
    drei Minuten, Hörer auf jede Berührung."""
    r = szene("ist_wandgeraet")
    assert r["keinZugang"] == [False, False]
    assert r["ohneFeld"] is False and r["falsch"] is False
    assert r["truthy"] == [False, False]
    assert r["wahr"] is True


@braucht_node
def test_jede_art_von_beruehrung_setzt_die_leerlaufuhr_zurueck():
    r = szene("beruehrung_am_wandgeraet")
    assert r["hoererWand"] == ["keydown", "pointerdown", "pointermove", "touchstart", "wheel"]
    assert all(r["jeArtSetztDieUhrZurueck"].values()), r["jeArtSetztDieUhrZurueck"]


@braucht_node
def test_die_hoerer_gehen_mit_der_pause_und_kommen_mit_weiter_zurueck_und_nur_am_wandgeraet():
    r = szene("beruehrung_am_wandgeraet")
    assert r["hoererNachRuhen"] == 0 and r["hoererNachWeiter"] == 5
    assert r["hoererGewoehnlich"] == 0


@braucht_node
def test_ein_stand_vom_hub_ist_keine_beruehrung_der_leerlauf_greift_auch_ohne_websocket():
    """Ohne WebSocket kommt der Stand alle paar Sekunden per HTTP. Stellte jeder Stand die
    Uhr zurück, gälte der Leerlauf des Wandtablets nur bei stehendem WebSocket."""
    r = szene("beruehrung_am_wandgeraet")
    assert r["uhrNachZehnStaenden"] is True
    assert r["leerlaufNachVierMinuten"] is True


@braucht_node
def test_nach_der_pause_fragt_nur_der_erste_stand_nicht_jeder_weitere():
    r = szene("weiter_fragt_nur_wenn_noetig")
    assert r["folgendeStaende"] == 0


# ── Welt und Fenster ─────────────────────────────────────────────────────────


@braucht_node
def test_der_boden_ist_die_tiefste_kante_der_sichtbaren_etagen():
    r = szene("welt_grenzen")
    # Ein ausgeblendetes Untergeschoss (-2,5) und ein ausgeblendetes Dachgeschoss (12) zählen nicht.
    assert r["sichtbare"] == {"boden": 0, "oben": 5}
    assert r["keine"] == {"boden": None, "oben": None}  # JSON: Infinity wird zu null


@braucht_node
def test_bei_wenig_hoehe_verbirgt_das_fenster_seine_nebensaetze_und_sonst_zeigt_es_sie():
    """Gemessen auf 320 × 568: drei Nebensätze (Quelle, Stufentext, Hinweis) fallen weg,
    auf 390 × 844 nicht."""
    r = szene("fenster_legt_sich_ueber_das_dock")
    assert r["knapp"] == {"bottom": "152px", "maxHoehe": "137px", "versteckt": 3}
    assert r["hoch"]["versteckt"] == 0
    assert r["hoch"]["bottom"] == "72px"  # Dock ab 780 in einer Bühne bis 844, plus 8
    assert r["ohneDock"]["bottom"] == "112px"

