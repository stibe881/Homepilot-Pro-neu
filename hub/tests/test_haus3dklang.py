"""Klang im 3D-Haus (Punkt 789): die reinen Funktionen von ``core/haus3dklang.py``.

Geräte sind Wörterbücher in der Form von ``Entity.as_dict()``; die Uhr kommt von aussen. Jeder
Test nennt den Fall, gegen den er steht - viele stammen aus einer Messung am Wegwerf-Hub.
"""

from __future__ import annotations

import json

import pytest

from homepilot.core import haus3dklang as k

BEFEHLE = ["play", "pause", "toggle", "next", "previous", "set_volume", "mute"]


def box(ident="m.k", name="Küche Box", raum="Küche", **zustand):
    return {
        "id": ident, "kind": "media_player", "name": name, "room": raum, "available": True,
        "commands": list(BEFEHLE),
        "state": {"state": "playing", "track": "Sonntagmorgen", "artist": "Die Beispielband",
                  "volume": 35, "duration": 200.0, "position": 40.0, "position_at": 1000.0, **zustand},
    }


def traeger(ident="m.radio", befehle=("play_radio", "play_on"), **zustand):
    return {"id": ident, "kind": "media_player", "name": ident, "room": None, "available": True,
            "commands": list(befehle), "state": {"state": "playing", **zustand}}


# ── Wer ist ein Lautsprecher? ────────────────────────────────────────────


def test_ein_zuspieler_wie_radio_oder_spotify_ist_kein_lautsprecher_und_bekommt_keine_karte():
    """Am Messstand erschienen «Radio» und «Spotify» zuerst als Lautsprecher mit Karte."""
    for befehle in (("play_radio",), ("play_playlist",), ("play_on",)):
        z = traeger(befehle=befehle)
        assert k.ist_traeger(z) and not k.ist_lautsprecher(z)
    assert k.sichtbare_karten([traeger()], {"m.radio": "media_player.radio"}, 0) == []


def test_ein_fernseher_mit_bild_bekommt_keine_karte_er_gehoert_dem_bildschirmbild():
    tv = box("m.tv", "Fernseher", has_screen=True)
    assert not k.ist_lautsprecher(tv) and not k.ist_gruppe(tv)
    assert k.sichtbare_karten([tv], {"m.tv": "media_player.tv"}, 0) == []


def test_die_switch_und_der_plex_server_sind_keine_lautsprecher_und_kein_ziel():
    """Beide legen einen ``media_player`` an (Befehle ``set_limit`` bzw. nur Wiedergabe): Sie standen unter «Wo soll es
    spielen?», und ein Start dorthin fiel beim Zuspieler still auf eine andere Box zurück."""
    switch = {"id": "n.s", "kind": "media_player", "name": "Nintendo Switch", "room": "Büro", "available": True,
              "commands": ["set_limit"], "state": {"state": "playing", "track": "Mario"}}
    plex = {"id": "p.s", "kind": "media_player", "name": "Plex", "room": None, "available": True,
            "commands": ["play", "pause", "next"], "state": {"state": "playing", "track": "Film"}}
    for g in (switch, plex):
        assert not k.ist_lautsprecher(g) and not k.ist_gruppe(g) and not k.ist_ziel(g)
    assert k.sichtbare_karten([switch, plex], {"n.s": "media_player.s", "p.s": "media_player.p"}, 0) == []
    assert k.boxen_liste([switch, plex], {"n.s": "media_player.s", "p.s": "media_player.p"}) == []
    assert k.ist_ziel(box())


@pytest.mark.parametrize("befehl", ["set_volume", "volume_up", "play_url"])
def test_jeder_der_drei_laut_befehle_macht_ein_geraet_zum_lautsprecher(befehl):
    g = box()
    g["commands"] = [befehl]
    assert k.ist_lautsprecher(g) and k.ist_ziel(g)
    g["state"]["is_group"] = True
    assert k.ist_gruppe(g) and not k.ist_lautsprecher(g)


def test_die_laut_befehle_sind_dieselben_wie_die_des_tondienstes():
    """Ein dritter Weg, einen Lautsprecher zu erkennen, ginge irgendwann auseinander."""
    from homepilot.core import ton

    assert frozenset(ton.LAUT_BEFEHLE) == k.LAUTSPRECHER_BEFEHLE


def test_ein_geraet_das_sich_gruppe_nennt_aber_keinen_ton_ausgeben_kann_ist_weder_gruppe_noch_ziel():
    """``is_group`` allein macht keine Multiroom-Gruppe: Ein Gerät mit nur Wiedergabetasten (Plex, Switch) stünde sonst
    unter «Wo soll es spielen?», und ein Start dorthin fiele beim Zuspieler still auf eine andere Box zurück."""
    stumm = box("m.p", "Plex-Gruppe", raum=None, is_group=True)
    stumm["commands"] = ["play", "pause", "next"]
    assert not k.kann_ton(stumm)
    assert not k.ist_gruppe(stumm) and not k.ist_lautsprecher(stumm) and not k.ist_ziel(stumm)
    assert k.boxen_liste([stumm], {"m.p": "media_player.p"}) == []
    # Mit Lautstärke dagegen ist es eine.
    stumm["commands"].append("set_volume")
    assert k.ist_gruppe(stumm) and k.ist_ziel(stumm)


def test_eine_gruppe_ist_keine_einzelbox_aber_ein_ziel():
    g = box("m.g", "Ganze Wohnung", raum=None, is_group=True)
    assert k.ist_gruppe(g) and not k.ist_lautsprecher(g) and k.ist_ziel(g)
    assert k.ist_ziel(box()) and not k.ist_ziel(traeger())


def test_eine_gruppe_mit_bild_ist_keine_gruppe_dieser_stufe():
    assert not k.ist_gruppe(box(is_group=True, has_screen=True))


def test_eine_nicht_erreichbare_box_ist_auch_nicht_pausiert():
    g = box()
    g["state"]["state"] = "paused"
    assert k.pausiert(g) is True
    assert k.pausiert({**g, "available": False}) is False
    assert k.sichtbare_karten([{**g, "available": False}], {"m.k": "media_player.k"}, 0) == []


def test_stumm_ist_ja_nein_oder_unbekannt_und_nie_ein_anderer_wert():
    """Die Seite zeigt nur bei ``True`` «Ton wieder an»; ein erfundenes ``None`` machte jede Box zur gerade stummen."""
    assert k.karte(box(muted=True), "x", 0)["stumm"] is True
    assert k.karte(box(muted=False), "x", 0)["stumm"] is False
    assert k.karte(box(), "x", 0)["stumm"] is None
    assert k.karte(box(muted="ja"), "x", 0)["stumm"] is None


def test_ein_buchstabe_ist_immer_ein_zeichen_auch_bei_ss():
    """Grossgeschrieben wird «ß» zu «SS»: zwei Zeichen auf einer Kachel für eines."""
    assert k.anfangsbuchstabe("ßtrasse") == "S"
    assert len(k.anfangsbuchstabe("ǆ")) == 1


def test_eine_nicht_erreichbare_box_spielt_nicht():
    g = {**box(), "available": False}
    assert not k.spielt(g) and not k.pausiert(g)


@pytest.mark.parametrize("zustand,spielt,pausiert", [
    ("playing", True, False), ("buffering", True, False), ("paused", False, True),
    ("idle", False, False), ("off", False, False), ("standby", False, False),
])
def test_spielt_und_pausiert_unterscheiden_die_zustaende(zustand, spielt, pausiert):
    g = box(state=zustand)
    g["state"]["state"] = zustand
    assert (k.spielt(g), k.pausiert(g)) == (spielt, pausiert)


# ── Die Kachel statt des Covers ──────────────────────────────────────────


@pytest.mark.parametrize("texte,erwartet", [
    (("Sonntagmorgen", "Box"), "S"),
    (("...", "Küche Box"), "K"),
    ((None, "ärger"), "Ä"),
    (("  ", ""), "♪"),
    (("99 Luftballons",), "9"),
    ((None, None), "♪"),
])
def test_der_buchstabe_auf_der_kachel_ist_der_erste_buchstabe_des_titels_sonst_der_box(texte, erwartet):
    assert k.anfangsbuchstabe(*texte) == erwartet


def test_die_farbe_ist_stabil_und_liegt_in_der_festen_palette():
    namen = ["Sonntag", "Regen", "SRF 3", "Küche Box", "Gutenachtgeschichte", "x", "Ö"]
    farben = {n: k.farbindex(n) for n in namen}
    assert all(0 <= f < k.PALETTE_GROESSE for f in farben.values())
    assert farben == {n: k.farbindex(n) for n in namen}
    # Gross- und Kleinschreibung und Leerraum ändern die Farbe nicht.
    assert k.farbindex("  SRF   3 ") == k.farbindex("srf 3")


def test_die_farbe_stammt_nicht_von_hash_und_aendert_sich_nicht_mit_dem_neustart():
    """``hash()`` ist je Start anders: dieselbe Box wechselte mit jedem Neustart die Farbe. Gerechnet wird
    FNV-1a über die UTF-8-Bytes - von Hand nachgerechnet, damit die Seite (``farbindexFuer``) dieselbe
    Rechnung machen kann; ein Test in ``test_haus3d_klang.py`` hält beide gegeneinander."""
    stand = 0x811C9DC5
    for byte in b"sonntagmorgen":
        stand = ((stand ^ byte) * 0x01000193) & 0xFFFFFFFF
    assert k.farbindex("Sonntagmorgen") == stand % k.PALETTE_GROESSE == 5
    assert k.farbindex("  SONNTAG \t morgen ") == k.farbindex("sonntag morgen")


def test_die_farbe_rechnet_ueber_den_titel_und_nur_ohne_titel_ueber_die_box():
    """Eine Karte, deren Farbe vom Boxnamen kam, wechselte sie nicht mit dem Titel (Mutation blieb grün)."""
    titel, box_name = "Sonntagmorgen", "SRF 3 Live"
    assert k.farbindex(titel) != k.farbindex(box_name)
    assert k.farbindex(titel, box_name) == k.farbindex(titel) != k.farbindex(box_name, titel)


def test_die_farbe_kommt_vom_titel_und_ohne_titel_von_der_box():
    assert k.farbindex(None, "Küche Box") == k.farbindex("Küche Box")
    assert k.farbindex(None, None) == 0


# ── Die Karten ───────────────────────────────────────────────────────────


def test_die_karte_enthaelt_weder_adresse_noch_bild_noch_stempel():
    """Entscheid des Nutzers: kein Cover aus dem Netz. Auch ein Stempel der Adresse bliebe ein Hinweis darauf."""
    g = box(image="https://cdn.example.test/cover/sonntag.jpg")
    text = json.dumps(k.karte(g, "media_player.k", 1010.0))
    assert "http" not in text and "cdn.example" not in text and "image" not in text and "cover" not in text
    assert "buchstabe" in text and "farbe" in text


def test_die_karte_fuer_alle_felder_ist_genau_diese_form():
    karte = k.karte(box(), "media_player.k", 1010.0)
    assert set(karte) == {
        "id", "name", "raum", "spielt", "pausiert", "titel", "interpret", "app", "buchstabe", "farbe",
        "lautstaerke", "stumm", "dauer", "stelle", "stand", "kann",
    }


def test_die_stelle_laeuft_mit_der_zeit_weiter():
    assert k.karte(box(), "x", 1010.0)["stelle"] == 50.0


def test_die_stelle_geht_nie_ueber_die_dauer():
    assert k.karte(box(), "x", 5000.0)["stelle"] == 200.0


def test_die_stelle_steht_bei_pause_still():
    g = box()
    g["state"]["state"] = "paused"
    assert k.karte(g, "x", 5000.0)["stelle"] == 40.0


def test_ohne_position_gibt_es_keine_stelle_und_ohne_dauer_keine_dauer():
    g = box(duration=None, position=None)
    karte = k.karte(g, "x", 1010.0)
    assert karte["stelle"] is None and karte["dauer"] is None


@pytest.mark.parametrize("wert", [float("nan"), float("inf"), True, "7", -3])
def test_unsinnige_zahlen_der_box_machen_keine_karte_kaputt(wert):
    karte = k.karte(box(duration=wert, position=wert, volume=wert), "x", 1010.0)
    # ``allow_nan=False``: Das gewöhnliche ``json.dumps`` lässt NaN durch, die Antwort der Route (starlette) nicht -
    # ohne den Schutz in ``_zahl`` beantwortete sie die ganze Abfrage mit einem 500.
    json.dumps(karte, allow_nan=False)
    assert karte["dauer"] is None or karte["dauer"] > 0
    assert karte["lautstaerke"] is None or 0 <= karte["lautstaerke"] <= 100
    if wert is True or wert == "7" or wert != wert or wert == float("inf"):
        # Ein Wahrheitswert, ein Text und NaN/inf sind keine Zahl: lieber nichts als eine erfundene «1».
        assert karte["lautstaerke"] is None and karte["dauer"] is None and karte["stelle"] is None


def test_die_lautstaerke_wird_auf_null_bis_hundert_gehalten():
    assert k.karte(box(volume=250), "x", 0)["lautstaerke"] == 100
    assert k.karte(box(volume=-5), "x", 0)["lautstaerke"] == 0


def test_titel_und_interpret_werden_gesaeubert_und_leere_gelten_als_nichts():
    karte = k.karte(box(track="  ", artist=""), "x", 0)
    assert karte["titel"] is None and karte["interpret"] is None
    assert karte["buchstabe"] == "K"  # von der Box, wenn es keinen Titel gibt


def test_regler_gibt_es_nur_mit_set_volume_und_zurueck_nur_mit_previous():
    assert k.faehigkeiten(["pause", "next"]) == {
        "zurueck": False, "pause": True, "weiter": True, "lautstaerke": False, "stumm": False, "durchsage": False,
    }
    assert k.faehigkeiten(BEFEHLE)["lautstaerke"] and k.faehigkeiten(BEFEHLE)["zurueck"]
    assert k.faehigkeiten([]) == {
        "zurueck": False, "pause": False, "weiter": False, "lautstaerke": False, "stumm": False, "durchsage": False,
    }


def test_eine_box_kann_nur_durchsagen_wenn_sie_eine_adresse_abspielen_kann():
    """Der Knopf «Durchsage hierher» bot sich auch Boxen an, die in die Sackgasse «steht kein Lautsprecher» führten."""
    assert k.faehigkeiten(["play_url"])["durchsage"] is True
    assert k.faehigkeiten(BEFEHLE)["durchsage"] is False


def test_zwei_boxen_im_selben_zimmer_mit_derselben_musik_teilen_eine_karte():
    a, b = box("m.a", "Wohnzimmer Box", "Wohnzimmer"), box("m.b", "Wohnzimmer Regal", "Wohnzimmer")
    ids = {"m.a": "media_player.a", "m.b": "media_player.b"}
    karten = k.zusammenfassen(k.sichtbare_karten([b, a], ids, 0))
    assert [c["id"] for c in karten] == ["media_player.a"]  # die erste nach Namen: «Wohnzimmer Box»
    assert karten[0]["mit"] == ["media_player.b"]


def test_dasselbe_in_zwei_zimmern_bleiben_zwei_karten_und_verschiedene_titel_im_zimmer_auch():
    a, b = box("m.a", "A", "Küche"), box("m.b", "B", "Bad")
    c = box("m.c", "C", "Küche", track="Anderes")
    ids = {"m.a": "a", "m.b": "b", "m.c": "c"}
    assert len(k.zusammenfassen(k.sichtbare_karten([a, b, c], ids, 0))) == 3


def test_ohne_zimmer_oder_ohne_titel_wird_nichts_zusammengelegt():
    a, b = box("m.a", "A", None), box("m.b", "B", None)
    assert len(k.zusammenfassen(k.sichtbare_karten([a, b], {"m.a": "a", "m.b": "b"}, 0))) == 2
    c, d = box("m.c", "C", "Küche", track=None), box("m.d", "D", "Küche", track=None)
    assert len(k.zusammenfassen(k.sichtbare_karten([c, d], {"m.c": "c", "m.d": "d"}, 0))) == 2


def test_eine_spielende_und_eine_pausierte_box_mit_demselben_titel_teilen_keine_karte():
    a = box("m.a", "A", "Küche")
    b = box("m.b", "B", "Küche")
    b["state"]["state"] = "paused"
    assert len(k.zusammenfassen(k.sichtbare_karten([a, b], {"m.a": "a", "m.b": "b"}, 0))) == 2


def test_nur_spielende_und_pausierte_boxen_bekommen_eine_karte_und_spielende_stehen_vorn():
    still = box("m.s", "S")
    still["state"]["state"] = "idle"
    pausiert = box("m.p", "A Pause")
    pausiert["state"]["state"] = "paused"
    spielend = box("m.l", "Z Laut")
    ids = {"m.s": "s", "m.p": "p", "m.l": "l"}
    assert [c["id"] for c in k.sichtbare_karten([still, pausiert, spielend], ids, 0)] == ["l", "p"]


def test_eine_box_ohne_kennung_der_oberflaeche_kommt_nicht_vor():
    assert k.sichtbare_karten([box()], {"m.k": None}, 0) == []
    assert k.sichtbare_karten([box()], {}, 0) == []


def test_die_zahl_der_karten_ist_begrenzt():
    boxen = [box(f"m.{i}", f"Box {i:02d}", f"Z{i}", track=f"T{i}") for i in range(k.MAX_KARTEN + 9)]
    ids = {b["id"]: b["id"] for b in boxen}
    assert len(k.sichtbare_karten(boxen, ids, 0)) == k.MAX_KARTEN


def test_die_boxliste_nennt_auch_stille_boxen_und_gruppen_aber_keine_zuspieler_und_keine_bildschirme():
    still = box("m.s", "S")
    still["state"]["state"] = "idle"
    gruppe = box("m.g", "Ganze Wohnung", None, is_group=True)
    ids = {g["id"]: g["id"] for g in (still, gruppe, traeger(), box("m.t", "TV", has_screen=True))}
    liste = k.boxen_liste([traeger(), box("m.t", "TV", has_screen=True), gruppe, still], ids)
    assert [(z["id"], z["gruppe"]) for z in liste] == [("m.s", False), ("m.g", True)]


def test_eine_nicht_erreichbare_box_steht_in_der_liste_aber_nicht_waehlbar():
    g = {**box("m.s", "S"), "available": False}
    assert k.boxen_liste([g], {"m.s": "s"})[0]["erreichbar"] is False


# ── Gruppen ──────────────────────────────────────────────────────────────


def test_eine_gruppe_zeigt_nur_mitglieder_die_der_betrachter_sehen_darf():
    assert k.mitglieder_filtern(["a", "b", "c", "a"], ["a", "c", "z"]) == ["a", "c"]
    assert k.mitglieder_filtern([], ["a"]) == []


def _gruppe(spielend=True):
    g = box("m.g", "Ganze Wohnung", None, is_group=True)
    if not spielend:
        g["state"]["state"] = "idle"
    return g


def test_die_gruppenzeile_nennt_nur_sichtbare_mitglieder_und_nie_ein_verborgenes():
    a = box("m.a", "A", "Küche")
    ids = {"m.a": "media_player.a", "m.b": "media_player.b", "m.g": "media_player.g"}
    # Die Person sieht ``m.b`` nicht: Es steht nicht in der Geräteliste, die ihr gehört.
    zeilen = k.gruppen_zeilen([a, _gruppe()], ids, {"m.g": (["m.a", "m.b"], "gelesen")})
    assert zeilen == [{"id": "media_player.g", "name": "Ganze Wohnung", "spielt": True,
                       "mitglieder": ["media_player.a"], "stand": "gelesen"}]
    assert "media_player.b" not in json.dumps(zeilen)


def test_eine_stille_gruppe_bringt_keine_mitglieder_mit_denn_die_linien_gibt_es_nur_beim_spielen():
    a = box("m.a", "A", "Küche")
    zeilen = k.gruppen_zeilen([a, _gruppe(False)], {"m.a": "a", "m.g": "g"}, {"m.g": (["m.a"], "gelesen")})
    assert zeilen[0]["mitglieder"] == [] and zeilen[0]["spielt"] is False


def test_eine_gruppe_ohne_gelesene_mitglieder_meldet_unbekannt():
    zeilen = k.gruppen_zeilen([_gruppe()], {"m.g": "g"}, {})
    assert zeilen[0]["stand"] == "unbekannt" and zeilen[0]["mitglieder"] == []


def test_gibt_es_keine_gruppe_im_haus_ist_die_liste_leer():
    assert k.gruppen_zeilen([box()], {"m.k": "k"}, {}) == []


def test_ein_mitglied_das_selbst_ein_zuspieler_ist_wird_nicht_gezeichnet():
    """Nur Boxen mit Karte sind Mitglieder, die eine Linie bekommen."""
    z = traeger("m.radio")
    zeilen = k.gruppen_zeilen([z, _gruppe()], {"m.radio": "r", "m.g": "g"}, {"m.g": (["m.radio"], "gelesen")})
    assert zeilen[0]["mitglieder"] == []


# ── Sender, Playlists, Favoriten ─────────────────────────────────────────


RADIO = traeger("m.radio", ("play_radio", "play_on"), stations=["SRF 3", "Pilatus", "SRF 3", "  "])
SPOTIFY = traeger("m.spot", ("play_playlist", "play_on"), playlists=["Sonntag", "Kochen"])
ZUSPIELER = [("media_player.radio", RADIO), ("media_player.spot", SPOTIFY)]
SICHTBAR = ["media_player.radio", "media_player.spot"]


def test_quellen_sind_sender_und_playlists_der_sichtbaren_zuspieler_ohne_doppelte_und_leere():
    q = k.quellen(ZUSPIELER, [], SICHTBAR)
    assert q["sender"] == ["SRF 3", "Pilatus"] and q["playlists"] == ["Sonntag", "Kochen"]


def test_ein_unsichtbarer_zuspieler_bietet_nichts_an():
    q = k.quellen(ZUSPIELER, [], ["media_player.spot"])
    assert q["sender"] == [] and q["playlists"] == ["Sonntag", "Kochen"]
    assert k.quellen(ZUSPIELER, [], []) == {"favoriten": [], "sender": [], "playlists": []}


def test_ein_favorit_zaehlt_nur_wenn_ein_sichtbarer_zuspieler_seinen_namen_fuehrt():
    fav = [
        {"kind": "station", "name": "SRF 3", "device": "Küche"},
        {"kind": "station", "name": "Radio Erfunden"},
        {"kind": "playlist", "name": "Kochen"},
        {"kind": "playlist", "name": "SRF 3"},  # ein Sender ist keine Playlist
        {"kind": "album", "name": "Sonntag"},
        {"kind": "station", "name": ""},
    ]
    q = k.quellen(ZUSPIELER, fav, SICHTBAR)
    assert q["favoriten"] == [{"art": "station", "name": "SRF 3"}, {"art": "playlist", "name": "Kochen"}]
    assert k.quellen(ZUSPIELER, fav, ["media_player.spot"])["favoriten"] == [{"art": "playlist", "name": "Kochen"}]


def test_die_quellen_nennen_keine_geraetekennung_und_keinen_ziel_namen():
    fav = [{"kind": "station", "name": "SRF 3", "device": "Kinderzimmer Lautsprecher", "player": "x.radio"}]
    text = json.dumps(k.quellen(ZUSPIELER, fav, SICHTBAR))
    assert "Kinderzimmer" not in text and "media_player" not in text and "x.radio" not in text


def test_die_listen_sind_begrenzt():
    viele = traeger("m.r", ("play_radio",), stations=[f"S{i}" for i in range(200)])
    assert len(k.quellen([("r", viele)], [], ["r"])["sender"]) == k.MAX_LISTE


def test_ein_zu_langer_name_ist_kein_sender():
    lang = traeger("m.r", ("play_radio",), stations=["x" * (k.MAX_NAME + 1), "kurz"])
    assert k.quellen([("r", lang)], [], ["r"])["sender"] == ["kurz"]


def test_der_zuspieler_wird_unter_den_sichtbaren_gesucht_und_muss_den_namen_fuehren():
    assert k.quelle_finden("station", "SRF 3", ZUSPIELER, SICHTBAR) == ("m.radio", "play_radio", "station")
    assert k.quelle_finden("playlist", "Kochen", ZUSPIELER, SICHTBAR) == ("m.spot", "play_playlist", "name")


@pytest.mark.parametrize("art,name,sichtbar", [
    ("station", "Radio Erfunden", SICHTBAR),   # steht in keiner Liste
    ("playlist", "SRF 3", SICHTBAR),           # falsche Art
    ("station", "SRF 3", []),                  # Zuspieler nicht sichtbar
    ("album", "SRF 3", SICHTBAR),              # unbekannte Art
    ("station", 5, SICHTBAR),                  # kein Text
])
def test_kein_zuspieler_wenn_name_art_oder_sicht_nicht_stimmen(art, name, sichtbar):
    assert k.quelle_finden(art, name, ZUSPIELER, sichtbar) is None


def test_fuehren_zwei_zuspieler_denselben_namen_gewinnt_die_kleinere_kennung_nicht_die_reihenfolge():
    zweites = traeger("m.radio2", ("play_radio",), stations=["SRF 3"])
    vorwaerts = k.quelle_finden("station", "SRF 3", [("b", zweites), ("a", RADIO)], ["a", "b"])
    rueckwaerts = k.quelle_finden("station", "SRF 3", [("a", RADIO), ("b", zweites)], ["a", "b"])
    assert vorwaerts == rueckwaerts == ("m.radio", "play_radio", "station")


def test_ein_zuspieler_ohne_den_befehl_startet_nichts_auch_wenn_der_name_in_seiner_liste_steht():
    falsch = traeger("m.x", ("play_on",), stations=["SRF 3"])
    assert k.quelle_finden("station", "SRF 3", [("x", falsch)], ["x"]) is None


# ── Wer darf starten ─────────────────────────────────────────────────────


def test_kinder_starten_nie_etwas_auch_wenn_sie_den_zuspieler_sehen():
    ja, satz = k.darf_quellen(True, True, True)
    assert not ja and satz == k.SATZ_KEIN_RECHT


def test_wer_den_zuspieler_nicht_sieht_bekommt_einen_eigenen_satz():
    ja, satz = k.darf_quellen(False, True, False)
    assert not ja and satz == k.SATZ_KEIN_ZUSPIELER and satz != k.SATZ_KEIN_RECHT


def test_fehlt_der_zuspieler_im_ganzen_haus_sagt_der_satz_das_und_nicht_es_fehle_ein_recht():
    """Für einen Besitzer, der alles sieht, war «Dieses Konto sieht das Radio und Spotify nicht» falsch."""
    ja, satz = k.darf_quellen(False, True, False, False, False)
    assert not ja and satz == k.SATZ_KEIN_ZUSPIELER_IM_HAUS
    assert k.SATZ_KEIN_ZUSPIELER_IM_HAUS != k.SATZ_KEIN_ZUSPIELER
    # Gibt es einen im Haus, sieht ihn das Konto aber nicht, bleibt der Satz von der Sicht des Kontos.
    assert k.darf_quellen(False, True, False, False, True) == (False, k.SATZ_KEIN_ZUSPIELER)
    # Die Rechte gehen vor: Ein Kind erfährt nie etwas über das Haus.
    assert k.darf_quellen(True, True, False, False, False) == (False, k.SATZ_KEIN_RECHT)
    assert k.darf_quellen(False, True, False, True, False) == (False, k.SATZ_RAUMSCHRANKE)


def test_wer_nicht_steuern_darf_startet_nichts():
    assert k.darf_quellen(False, False, True) == (False, k.SATZ_KEIN_RECHT)


def test_ein_erwachsener_der_den_zuspieler_sieht_darf():
    assert k.darf_quellen(False, True, True) == (True, "")


def test_eine_raumschranke_verneint_auch_wenn_sie_den_zuspieler_sieht():
    """Entscheid: Zimmer-beschränkte Konten (Teilzeit) starten nichts. Das hing nur daran, dass Radio und Spotify in
    keinem Zimmer stehen - stünde einer in ihrem Zimmer, dürfte sie sonst starten (gemessen)."""
    ja, satz = k.darf_quellen(False, True, True, True)
    assert not ja and satz == k.SATZ_RAUMSCHRANKE
    assert k.SATZ_RAUMSCHRANKE not in (k.SATZ_KEIN_RECHT, k.SATZ_KEIN_ZUSPIELER)
    # Ein Kind bekommt den Satz der Kinder, auch mit Schranke: Der Entscheid «Kinder nie» steht vorn.
    assert k.darf_quellen(True, True, True, True) == (False, k.SATZ_KEIN_RECHT)


def test_die_befehlsroute_antwortet_je_statuscode_mit_einem_festen_satz_der_nichts_verraet():
    """Der Text der Befehlsroute trägt die Kennung der Box oder die Adresse der Integration."""
    saetze = {k.satz_zum_status(s) for s in (400, 403, 404, 500, 502, 409, 418)}
    assert saetze == {k.SATZ_BEFEHL_UNMOEGLICH, k.SATZ_BEFEHL_VERBOTEN, k.SATZ_BEFEHL_WEG, k.SATZ_BEFEHL_GESCHEITERT}
    assert k.satz_zum_status(400) == k.SATZ_BEFEHL_UNMOEGLICH
    assert k.satz_zum_status(403) == k.SATZ_BEFEHL_VERBOTEN
    assert k.satz_zum_status(404) == k.SATZ_BEFEHL_WEG
    assert k.satz_zum_status(500) == k.satz_zum_status(409) == k.SATZ_BEFEHL_GESCHEITERT
    for satz in saetze:
        assert "media_player" not in satz and "http" not in satz and "_" not in satz


def test_die_saetze_nennen_keine_kennung_und_kein_zimmer():
    for satz in (k.SATZ_KEIN_RECHT, k.SATZ_RAUMSCHRANKE, k.SATZ_KEIN_ZUSPIELER, k.SATZ_KEIN_ZUSPIELER_IM_HAUS, k.SATZ_KEINE_BOX, k.SATZ_UNBEKANNT, k.SATZ_FORM):
        assert "media_player" not in satz and "_" not in satz


# ── traeger_waehlen (Baustein für Stufe 7) ───────────────────────────────


def _kandidat(ident, geraet, zustand="playing"):
    return {"id": ident, "commands": ["play_on"], "state": {"state": zustand, "device": geraet}}


def test_den_traeger_stellt_nur_ein_spielender_zuspieler_dieser_box():
    kand = [_kandidat("radio", "Küche", "idle"), _kandidat("spot", "Küche")]
    assert k.traeger_waehlen("Küche", kand) == ("spot", "ok")


def test_der_erste_eingetragene_zuspieler_zaehlt_nicht_wenn_er_nichts_spielt():
    """Der Fehler von ``ton._umzugsfaehig``: Standen Radio und Spotify beide auf die Box eingetragen, zog das Radio um."""
    kand = [_kandidat("radio", "Küche", "idle"), _kandidat("spot", "Küche", "playing")]
    assert k.traeger_waehlen("Küche", kand)[0] == "spot"


def test_spielt_keiner_gibt_es_keinen_traeger_und_spielen_zwei_auch_keinen():
    assert k.traeger_waehlen("Küche", [_kandidat("a", "Küche", "paused")]) == (None, "keiner")
    assert k.traeger_waehlen("Küche", [_kandidat("a", "Bad")]) == (None, "keiner")
    assert k.traeger_waehlen("Küche", [_kandidat("a", "Küche"), _kandidat("b", "Küche")]) == (None, "mehrdeutig")


def test_ein_geraet_ohne_play_on_traegt_nichts():
    kand = [{"id": "a", "commands": ["play"], "state": {"state": "playing", "device": "Küche"}}]
    assert k.traeger_waehlen("Küche", kand) == (None, "keiner")


# ── Doppeltipp und Rate ──────────────────────────────────────────────────


def test_derselbe_start_innerhalb_von_zwei_sekunden_ist_ein_doppeltipp():
    s = k.Tippschutz()
    assert s.pruefen("Stefan", "a", 100.0) is None
    assert s.pruefen("Stefan", "a", 101.0) == k.SATZ_DOPPELT
    assert s.pruefen("Stefan", "a", 102.5) is None


def test_ein_anderer_start_oder_ein_anderes_konto_ist_kein_doppeltipp():
    s = k.Tippschutz()
    assert s.pruefen("Stefan", "a", 100.0) is None
    assert s.pruefen("Stefan", "b", 100.1) is None
    assert s.pruefen("Livia", "a", 100.1) is None


def test_mehr_als_zehn_starts_je_minute_sind_zu_viel_und_danach_geht_es_wieder():
    s = k.Tippschutz()
    for i in range(k.JE_MINUTE):
        assert s.pruefen("Stefan", f"s{i}", 100.0 + i * 3) is None
    assert s.pruefen("Stefan", "neu", 100.0 + k.JE_MINUTE * 3 - 1) == k.SATZ_ZU_OFT
    assert s.pruefen("Stefan", "neu", 100.0 + 70) is None


def test_ein_zurueckgenommener_start_darf_gleich_noch_einmal_und_zaehlt_nicht():
    s = k.Tippschutz()
    s.pruefen("Stefan", "a", 100.0)
    s.freigeben("Stefan", "a")
    assert s.pruefen("Stefan", "a", 100.5) is None
    s.freigeben("Stefan", "unbekannt")  # kein Fehler


def test_eine_uhr_die_zurueckspringt_blockiert_nichts():
    s = k.Tippschutz()
    s.pruefen("Stefan", "a", 500.0)
    assert s.pruefen("Stefan", "a", 100.0) is None
