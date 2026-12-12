"""Das Bildschirmbild im 3D-Haus, die reine Hälfte (Punkt 787): core/haus3dbildschirm.py.

Die Routen und die Rechte je Konto stehen in test_haus3d_bildschirmrouten.py,
die Seite in test_haus3d_bildschirm.py.
"""

from __future__ import annotations

import json

import pytest

from homepilot.core import haus3dbildschirm as bs


def tv(id_, name="Fernseher", *, zustand="playing", app=None, track=None, raum="Wohnzimmer", **mehr):
    """Ein Gerät in der Form, die die Route an ``inhalt`` reicht."""
    state = {"state": zustand, "has_screen": True}
    if app is not None:
        state["app"] = app
    if track is not None:
        state["track"] = track
    state.update(mehr.pop("state", {}))
    return {
        "id": id_,
        "kind": "media_player",
        "name": name,
        "room": raum,
        "integration": mehr.pop("integration", "cast"),
        "state": state,
        "commands": mehr.pop("commands", []),
        "available": mehr.pop("available", True),
    }


def regel(fuehler="binary_sensor.demo_smoke_hall", vergleich="gleich", wert="on", **tafel):
    tafel = {"farbe": "rot", "symbol": "ausruf", "text": "Rauch", **tafel}
    return {"fuehler": fuehler, "vergleich": vergleich, "wert": wert, "tafel": tafel}


# ── Farbe und Lesbarkeit ────────────────────────────────────────────────


def test_kontrast_von_schwarz_auf_weiss_ist_einundzwanzig_und_gleiches_ist_eins():
    assert bs.kontrast("#000000", "#ffffff") == pytest.approx(21.0)
    assert bs.kontrast("#336699", "#336699") == pytest.approx(1.0)


def test_schrift_ist_weiss_auf_dunklem_und_fast_schwarz_auf_hellem_grund():
    assert bs.schriftfarbe("#1565c0") == "#ffffff"
    assert bs.schriftfarbe("#ffc800") == "#111111"


def test_eine_bekannte_app_bekommt_ihre_tabellenfarbe_gleichviel_wie_man_sie_schreibt():
    assert bs.app_farbe(None, "Netflix") == "#e50914"
    assert bs.app_farbe("x", "  PRIME   video ") == "#00a8e1"


def test_eine_unbekannte_app_bekommt_jedes_mal_dieselbe_farbe():
    assert bs.app_farbe("com.beispiel.app", "Beispiel") == bs.app_farbe("com.beispiel.app", "Beispiel")
    assert bs.app_farbe("com.beispiel.app", "Beispiel") != bs.app_farbe("com.anderes.app", "Anderes")


def test_ohne_kennung_und_ohne_namen_gibt_es_keine_farbe():
    assert bs.app_farbe(None, None) is None
    assert bs.app_farbe("", "  ") is None


def test_weisse_schrift_auf_jeder_abgeleiteten_appfarbe_erreicht_vier_komma_fuenf_zu_eins():
    """Mit fester Helligkeit fielen gut 30 von 2000 Kennungen durch (Gelb, Grün)."""
    for n in range(2000):
        farbe = bs.app_farbe(f"app.nummer.{n}", None)
        assert bs.kontrast(farbe, "#ffffff") >= 4.5, (n, farbe)  # die Zahl steht hier fest, nicht als Name aus dem Modul


def test_titel_aus_fremder_hand_verliert_steuerzeichen_und_wird_gekuerzt():
    assert bs.kuerzen("Tat\x00ort\n\tFolge  12") == "Tat ort Folge 12"
    lang = bs.kuerzen("x" * 200)
    assert len(lang) == bs.MAX_TITEL and lang.endswith("…")
    assert bs.kuerzen(None) == ""


def test_statt_eines_covers_steht_der_anfangsbuchstabe_des_titels():
    assert bs.anfangsbuchstabe("«tatort» Folge 12") == "T"
    assert bs.anfangsbuchstabe("  ...  ") is None
    assert bs.anfangsbuchstabe(None) is None


# ── Was ein Bildschirm zeigt ────────────────────────────────────────────


def test_ohne_geraet_gilt_der_bildschirm_als_an_und_zeigt_nichts_vom_geraet():
    assert bs.inhalt(None, []) == {"an": True, "app": None, "farbe": None, "schrift": None, "titel": None, "zeichen": None}


def test_ein_nicht_erreichbares_geraet_ist_aus():
    assert bs.inhalt(tv("a", available=False, app="Netflix"), [])["an"] is False


def test_ein_ausgeschalteter_fernseher_ist_aus_und_zeigt_keine_app():
    ergebnis = bs.inhalt(tv("a", zustand="off", app="Netflix"), [])
    assert ergebnis["an"] is False and ergebnis["app"] is None


def test_ein_laufender_fernseher_zeigt_app_farbe_schrift_und_titel_mit_buchstabe():
    e = tv("a", app="Plex", track="Tatort", state={"artist": "ARD"})
    assert bs.inhalt(e, []) == {
        "an": True,
        "app": "Plex",
        "farbe": "#e5a00d",
        "schrift": "#111111",
        "titel": "Tatort · ARD",
        "zeichen": "T",
    }


def test_der_titel_wiederholt_nicht_den_namen_der_app():
    """Beim Android TV ist ``track`` der App-Name."""
    ergebnis = bs.inhalt(tv("a", app="Netflix", track="netflix"), [])
    assert ergebnis["titel"] is None and ergebnis["zeichen"] is None


def test_ein_lautsprecher_ist_an_aber_zeigt_nichts():
    lautsprecher = tv("l", "Küche", app="Spotify", state={"has_screen": False})
    ergebnis = bs.inhalt(lautsprecher, [])
    assert ergebnis["an"] is True and ergebnis["app"] is None and ergebnis["farbe"] is None


def test_ein_licht_oder_schalter_ist_an_wenn_er_brennt_und_weiss_nichts_von_apps():
    licht = {"id": "l", "kind": "light", "name": "Lampe", "state": {"state": "on"}, "available": True}
    schalter = {"id": "s", "kind": "switch", "name": "Dose", "state": {"state": "off"}, "available": True}
    assert bs.inhalt(licht, [])["an"] is True
    assert bs.inhalt(schalter, [])["an"] is False
    assert bs.inhalt(licht, [])["app"] is None


def test_der_android_tv_zwilling_spendet_dem_cast_fernseher_die_app_wenn_der_betrachter_ihn_sieht():
    cast = tv("cast", "Fernseher Wohnzimmer", app="Netflix", track="Dark")
    android = tv("atv", "Fernseher im Wohnzimmer", zustand="on", integration="androidtv", commands=["dpad_up"])
    ergebnis = bs.inhalt(android, [cast, android])
    assert ergebnis["an"] is True and ergebnis["app"] == "Netflix"


def test_ein_zwilling_den_der_betrachter_nicht_sieht_spendet_weder_app_noch_titel():
    """Die Zusammenlegung verriete sonst, was im Haus läuft."""
    android = tv("atv", "Fernseher im Wohnzimmer", zustand="on", integration="androidtv", commands=["dpad_up"])
    # Der Cast-Zwilling («Netflix», «Dark») läuft im Haus, gehört aber nicht zu den sichtbaren Geräten.
    ergebnis = bs.inhalt(android, [android])
    assert ergebnis["app"] is None and ergebnis["titel"] is None and ergebnis["farbe"] is None
    assert "Netflix" not in json.dumps(ergebnis) and "Dark" not in json.dumps(ergebnis)


def test_das_geisterbild_des_zuspielers_gilt_nicht_als_laufender_bildschirm():
    """Cast hält die letzte Sitzung fest, der Android TV meldet verlässlich «aus»."""
    cast = tv("cast", "Fernseher Wohnzimmer", app="Zattoo")
    android = tv("atv", "Fernseher im Wohnzimmer", zustand="off", integration="androidtv", commands=["dpad_up"])
    assert bs.inhalt(cast, [cast, android])["an"] is False


def test_eine_konsole_bleibt_ein_eigener_bildschirm_und_leiht_nichts_vom_fernseher():
    konsole = tv("ps", "PlayStation", app="Gran Turismo 7", integration="playstation", raum="Wohnzimmer")
    fernseher = tv("tv", "Fernseher", app="Netflix", raum="Wohnzimmer")
    ergebnis = bs.inhalt(konsole, [konsole, fernseher])
    assert ergebnis["app"] == "Gran Turismo 7"


# ── Fühler-Regeln ───────────────────────────────────────────────────────


def test_gleich_vergleicht_ohne_beachtung_der_gross_und_kleinschreibung():
    r = regel(wert="ON")
    assert bs.regel_trifft(r, "on") and bs.regel_trifft(r, " On ")
    assert not bs.regel_trifft(r, "off")


def test_ueber_und_unter_brauchen_zahlen_auf_beiden_seiten():
    ueber = regel("sensor.temp", "ueber", "25")
    unter = regel("sensor.temp", "unter", "5")
    assert bs.regel_trifft(ueber, "25.5") and not bs.regel_trifft(ueber, "25")
    assert bs.regel_trifft(unter, "4.9") and not bs.regel_trifft(unter, "5")
    assert not bs.regel_trifft(ueber, "unavailable")
    assert not bs.regel_trifft(unter, "unknown")


def test_ein_unbekannter_fuehler_loest_keine_regel_aus():
    assert not bs.regel_trifft(regel(wert="unknown"), None)


def test_die_erste_zutreffende_regel_bestimmt_die_tafel():
    regeln = [
        regel("binary_sensor.a", wert="on", farbe="rot", text="A"),
        regel("binary_sensor.b", wert="on", farbe="blau", text="B"),
        regel("binary_sensor.c", wert="on", farbe="gruen", text="C"),
    ]
    tafel = bs.tafel_waehlen(regeln, {"binary_sensor.a": "off", "binary_sensor.b": "on", "binary_sensor.c": "on"})
    assert tafel is not None and tafel["text"] == "B" and tafel["farbe"] == bs.PALETTE["blau"]
    assert tafel["schrift"] == bs.schriftfarbe(bs.PALETTE["blau"])


def test_trifft_keine_regel_zu_gibt_es_keine_tafel():
    assert bs.tafel_waehlen([regel()], {"binary_sensor.demo_smoke_hall": "off"}) is None
    assert bs.tafel_waehlen([], {}) is None


def test_weisse_oder_dunkle_schrift_auf_jeder_palettenfarbe_ist_lesbar():
    for name, farbe in bs.PALETTE.items():
        assert max(bs.kontrast(farbe, "#ffffff"), bs.kontrast(farbe, "#111111")) >= 4.5, name


# ── Was ein Konto von einer Einstellung sieht ───────────────────────────


def test_eine_kamera_die_das_konto_nicht_sehen_darf_faellt_ohne_hinweis_auf_automatisch_zurueck():
    quelle = {"art": "kamera", "id": "camera.flur"}
    assert bs.quelle_fuer(quelle, lambda _id: False) == {"art": "auto"}
    assert bs.quelle_fuer(quelle, lambda _id: True) == quelle


def test_quelle_fuer_kennt_nur_die_festen_arten():
    assert bs.quelle_fuer(None, lambda _id: True) == {"art": "auto"}
    assert bs.quelle_fuer({"art": "irgendwas"}, lambda _id: True) == {"art": "auto"}
    assert bs.quelle_fuer({"art": "aus"}, lambda _id: True) == {"art": "aus"}
    assert bs.quelle_fuer({"art": "fuehler"}, lambda _id: True) == {"art": "fuehler"}


def test_regeln_mit_einem_fuehler_den_das_konto_nicht_sieht_fallen_weg():
    regeln = [regel("binary_sensor.a"), regel("binary_sensor.b")]
    assert [r["fuehler"] for r in bs.regeln_fuer(regeln, lambda k: k == "binary_sensor.b")] == ["binary_sensor.b"]
    assert bs.regeln_fuer(None, lambda _k: True) == []


# ── Die Form der Einstellung ────────────────────────────────────────────


@pytest.mark.parametrize("kennung", ["lock.haustuer", "alarm_control_panel.anlage", "camera.flur", "light.lampe", "binary_sensor"])
def test_eine_regel_nimmt_nur_sensoren_und_melder_als_fuehler(kennung):
    with pytest.raises(ValueError, match="Fühler"):
        bs.regel_pruefen(regel(kennung))


@pytest.mark.parametrize("kennung", ["sensor.temp_wohnzimmer", "binary_sensor.rauch_flur"])
def test_sensoren_und_melder_sind_gueltige_fuehler(kennung):
    assert bs.regel_pruefen(regel(kennung))["fuehler"] == kennung


def test_die_tafel_nimmt_die_farbe_nur_als_name_aus_der_palette():
    with pytest.raises(ValueError, match="Palette"):
        bs.regel_pruefen(regel(farbe="#ff0000"))
    with pytest.raises(ValueError, match="Palette"):
        bs.regel_pruefen(regel(farbe="magenta"))


@pytest.mark.parametrize("farbe", [["rot"], {"rot": 1}, 7, None, True])
def test_eine_farbe_die_kein_text_ist_gibt_den_deutschen_satz_und_keine_ausnahme_anderer_art(farbe):
    # Ein Listen- oder Objektwert ist als Schlüssel nicht hashbar: Der Vergleich mit der Palette
    # (einem dict) gäbe einen TypeError - per PUT eine 500, und aus einer handgeschriebenen
    # bildschirme.json hätte er jedes Lesen gestürzt.
    with pytest.raises(ValueError, match="Palette"):
        bs.regel_pruefen(regel(farbe=farbe))


def test_eine_gespeicherte_regel_mit_listenfarbe_wirft_das_lesen_nicht_um():
    roh = {
        "bildschirme": {
            "tv1": {"quelle": {"art": "fuehler"}, "regeln": [regel(farbe=["rot"])]},
            "tv2": {"quelle": {"art": "aus"}},
        }
    }
    gelesen = bs.gespeichert_lesen(roh, MOEBEL)
    assert "tv1" not in gelesen
    assert gelesen["tv2"]["quelle"]["art"] == "aus"


def test_die_tafel_nimmt_nur_symbole_aus_der_kleinen_auswahl():
    with pytest.raises(ValueError, match="Symbol"):
        bs.regel_pruefen(regel(symbol="totenkopf"))
    for symbol in bs.SYMBOLE:
        assert bs.regel_pruefen(regel(symbol=symbol))["tafel"]["symbol"] == symbol


def test_der_text_einer_tafel_hat_hoechstens_vierundzwanzig_zeichen():
    assert bs.regel_pruefen(regel(text="x" * 24))["tafel"]["text"] == "x" * 24
    with pytest.raises(ValueError, match="24"):
        bs.regel_pruefen(regel(text="x" * 25))
    with pytest.raises(ValueError, match="24"):
        bs.regel_pruefen(regel(wert="y" * 25))


def test_ein_text_mit_steuerzeichen_wird_abgelehnt():
    with pytest.raises(ValueError, match="Steuerzeichen"):
        bs.regel_pruefen(regel(text="Rau\x07ch"))


def test_eine_tafel_ohne_symbol_und_ohne_text_ist_leer_und_wird_abgelehnt():
    with pytest.raises(ValueError, match="Symbol oder einen Text"):
        bs.regel_pruefen(regel(symbol=None, text=""))
    assert bs.regel_pruefen(regel(symbol=None, text="Offen"))["tafel"]["symbol"] is None


def test_ueber_und_unter_nehmen_nur_zahlen_als_wert():
    with pytest.raises(ValueError, match="Zahl"):
        bs.regel_pruefen(regel("sensor.t", "ueber", "warm"))
    assert bs.regel_pruefen(regel("sensor.t", "unter", "4.5"))["wert"] == "4.5"


def test_ein_unbekannter_vergleich_oder_ein_fremdes_feld_wird_abgelehnt():
    with pytest.raises(ValueError, match="Vergleich"):
        bs.regel_pruefen(regel(vergleich="ungefaehr"))
    roh = regel()
    roh["bild"] = "data:image/png;base64,AAAA"
    with pytest.raises(ValueError, match="unbekanntes Feld"):
        bs.regel_pruefen(roh)


@pytest.mark.parametrize(
    "name", ["\ud800", "x\udfffy", "K" * 15000], ids=["surrogat", "surrogat_mitten", "15_kb_lang"]
)
def test_der_name_eines_unbekannten_feldes_steht_nicht_im_satz_und_bricht_keine_antwort(name):
    """Ein Surrogat im Schluessel liess die Antwort der Route nicht als UTF-8 schreiben (500); ein
    15 KB langer Name stand ganz im Satz. Der Satz wiederholt nie, was der Aufrufer schickte."""
    stellen = [
        lambda: bs.regel_pruefen({**regel(), name: 1}),
        lambda: bs.quelle_pruefen({"art": "auto", name: 1}),
        lambda: bs.bildschirm_pruefen({name: 1}),
        lambda: bs.einstellung_pruefen({name: 1}, MOEBEL),
        lambda: bs.einstellung_pruefen({"bildschirme": {"tv1": {name: 1}}}, MOEBEL),
        lambda: bs.regel_pruefen({**regel(), "tafel": {"farbe": "rot", "symbol": "ausruf", name: 1}}),
    ]
    for stelle in stellen:
        with pytest.raises(ValueError, match="unbekanntes Feld") as fehler:
            stelle()
        satz = str(fehler.value)
        assert name not in satz and len(satz) < 80
        satz.encode("utf-8")  # sonst wäre die Antwort der Route eine 500


def test_die_quelle_kennt_vier_arten_und_nur_die_kamera_hat_eine_kennung():
    assert bs.quelle_pruefen({"art": "auto"}) == {"art": "auto"}
    assert bs.quelle_pruefen({"art": "kamera", "id": "camera.flur"}) == {"art": "kamera", "id": "camera.flur"}
    with pytest.raises(ValueError, match="Kennung"):
        bs.quelle_pruefen({"art": "kamera"})
    with pytest.raises(ValueError, match="Kennung"):
        bs.quelle_pruefen({"art": "kamera", "id": "lock.haustuer"})
    with pytest.raises(ValueError, match="nur eine Kamera"):
        bs.quelle_pruefen({"art": "aus", "id": "camera.flur"})
    with pytest.raises(ValueError, match="Art"):
        bs.quelle_pruefen({"art": "video"})


def test_ein_bildschirm_hat_hoechstens_sechs_regeln():
    sechs = {"quelle": {"art": "fuehler"}, "regeln": [regel(f"binary_sensor.s{n}") for n in range(6)]}
    assert len(bs.bildschirm_pruefen(sechs)["regeln"]) == 6
    sechs["regeln"].append(regel("binary_sensor.s7"))
    with pytest.raises(ValueError, match="höchstens 6"):
        bs.bildschirm_pruefen(sechs)


def test_ein_bildschirm_ohne_angaben_steht_auf_automatisch_ohne_regeln():
    assert bs.bildschirm_pruefen({}) == {"quelle": {"art": "auto"}, "regeln": []}


MOEBEL = {"tv1": "tv_wall", "tv2": "tv_board", "pult": "desk", "sofa1": "sofa"}


def test_die_einstellung_nennt_nur_moebel_mit_bildflaeche_die_im_plan_stehen():
    ok = {"bildschirme": {"tv1": {"quelle": {"art": "aus"}}}}
    assert bs.einstellung_pruefen(ok, MOEBEL)["tv1"]["quelle"] == {"art": "aus"}
    with pytest.raises(ValueError, match="Bildfläche"):
        bs.einstellung_pruefen({"bildschirme": {"sofa1": {}}}, MOEBEL)
    with pytest.raises(ValueError, match="Bildfläche"):
        bs.einstellung_pruefen({"bildschirme": {"gibtsnicht": {}}}, MOEBEL)
    with pytest.raises(ValueError, match="Möbelkennung"):
        bs.einstellung_pruefen({"bildschirme": {"../x": {}}}, MOEBEL)


def test_die_einstellung_fuehrt_mit_der_bisherigen_zusammen_und_none_setzt_zurueck():
    bisher = {"tv1": {"quelle": {"art": "aus"}, "regeln": []}, "tv2": {"quelle": {"art": "aus"}, "regeln": []}}
    neu = bs.einstellung_pruefen({"bildschirme": {"tv1": None, "pult": {"quelle": {"art": "fuehler"}}}}, MOEBEL, bisher)
    assert set(neu) == {"tv2", "pult"}


def test_was_im_plan_nicht_mehr_steht_faellt_beim_zusammenfuehren_aus_der_einstellung():
    bisher = {"weg": {"quelle": {"art": "aus"}, "regeln": []}, "tv1": {"quelle": {"art": "aus"}, "regeln": []}}
    assert set(bs.einstellung_pruefen({"bildschirme": {}}, MOEBEL, bisher)) == {"tv1"}


def test_die_einstellung_fuehrt_hoechstens_vierzig_bildschirme():
    moebel = {f"m{n}": "tv_wall" for n in range(41)}
    vierzig = {"bildschirme": {f"m{n}": {"quelle": {"art": "aus"}} for n in range(40)}}
    assert len(bs.einstellung_pruefen(vierzig, moebel)) == 40
    einundvierzig = {"bildschirme": {f"m{n}": {"quelle": {"art": "aus"}} for n in range(41)}}
    with pytest.raises(ValueError, match="höchstens 40"):
        bs.einstellung_pruefen(einundvierzig, moebel)


def test_die_ganze_einstellung_bleibt_unter_sechzehn_kilobyte():
    moebel = {f"m{n}": "tv_wall" for n in range(40)}
    gross = {
        "bildschirme": {
            f"m{n}": {"quelle": {"art": "fuehler"}, "regeln": [regel(f"binary_sensor.{'s' * 60}{k}", text="x" * 24) for k in range(6)]}
            for n in range(40)
        }
    }
    with pytest.raises(ValueError, match="16 KB"):
        bs.einstellung_pruefen(gross, moebel)


def test_die_einstellung_ohne_bildschirme_oder_mit_fremdem_feld_wird_abgelehnt():
    with pytest.raises(ValueError, match="Form"):
        bs.einstellung_pruefen({}, MOEBEL)
    with pytest.raises(ValueError, match="Form"):
        bs.einstellung_pruefen({"bildschirme": []}, MOEBEL)
    with pytest.raises(ValueError, match="unbekanntes Feld"):
        bs.einstellung_pruefen({"bildschirme": {}, "bilder": {}}, MOEBEL)
    with pytest.raises(ValueError, match="Form"):
        bs.einstellung_pruefen("tv1", MOEBEL)


def test_von_der_platte_gelesen_wird_wieder_geprueft_und_was_nicht_besteht_gilt_als_nicht_eingestellt():
    """Die Datei kann aus einer Sicherung stammen, die nie eine Prüfung sah."""
    roh = {
        "bildschirme": {
            "tv1": {"quelle": {"art": "aus"}},
            "tv2": {"quelle": {"art": "video"}},
            "sofa1": {"quelle": {"art": "aus"}},
            "weg": {"quelle": {"art": "aus"}},
            "pult": {"quelle": {"art": "fuehler"}, "regeln": [regel("lock.haustuer")]},
        }
    }
    gelesen = bs.gespeichert_lesen(roh, MOEBEL)
    assert set(gelesen) == {"tv1"}
    assert bs.gespeichert_lesen([], MOEBEL) == {}
    assert bs.gespeichert_lesen({"bildschirme": 3}, MOEBEL) == {}


# ── Die Möbel des Plans ─────────────────────────────────────────────────


def plan(*moebel_je_etage):
    return {"floors": [{"id": f"f{i}", "furniture": list(m)} for i, m in enumerate(moebel_je_etage)]}


def test_aus_dem_plan_kommen_nur_moebel_mit_bildflaeche_samt_etage_und_geraet():
    p = plan(
        [
            {"id": "tv1", "type": "tv_wall", "entity": "media_player.fernseher"},
            {"id": "sofa", "type": "sofa"},
            {"id": "tv2", "type": "tv_board"},
        ],
        [{"id": "pult", "type": "desk", "entity": "switch.monitor"}],
    )
    assert bs.bildschirm_moebel(p) == [
        {"id": "tv1", "art": "tv_wall", "etage": "f0", "entity": "media_player.fernseher"},
        {"id": "tv2", "art": "tv_board", "etage": "f0", "entity": None},
        {"id": "pult", "art": "desk", "etage": "f1", "entity": "switch.monitor"},
    ]


@pytest.mark.parametrize("gebunden", ["lock.haustuer", "alarm_control_panel.anlage", "camera.flur", "irgendwas", 5])
def test_ein_moebel_das_an_ein_schloss_die_alarmanlage_oder_eine_kamera_gebunden_ist_gilt_als_ungebunden(gebunden):
    ergebnis = bs.bildschirm_moebel(plan([{"id": "tv1", "type": "tv_wall", "entity": gebunden}]))
    assert ergebnis[0]["entity"] is None


def test_was_die_gesperrte_erweiterung_im_moebel_ablegt_wird_weder_gelesen_noch_weitergegeben():
    fremd = {"id": "tv1", "type": "tv_wall", "pictures": ["x"], "frame_source": "https://aussen.example/"}
    ergebnis = bs.bildschirm_moebel(plan([fremd]))
    assert set(ergebnis[0]) == {"id", "art", "etage", "entity"}
    assert "aussen" not in json.dumps(ergebnis)


def test_moebel_mit_kaputter_kennung_oder_kaputtem_plan_werden_uebersprungen():
    p = plan([{"id": "../x", "type": "tv_wall"}, {"id": 3, "type": "tv_wall"}, "kein Objekt", {"id": "ok", "type": "desk"}])
    p["floors"].append("keine Etage")
    assert [m["id"] for m in bs.bildschirm_moebel(p)] == ["ok"]
    assert bs.bildschirm_moebel({}) == []
    assert bs.bildschirm_moebel({"floors": None}) == []


def test_die_mindestschwelle_der_lesbarkeit_ist_wcag_aa_vier_komma_fuenf():
    """Eine Zahl im Modul, die jemand «lockert», darf die Farbtests nicht mitnehmen."""
    assert bs.MIN_KONTRAST == 4.5


# ── Nachbesserung (Punkt 787): Surrogate, nicht endliche Zahlen, gewählte Quellen müssen es geben ──


@pytest.mark.parametrize("text", ["\ud800", "Rauch \udfff", "ab\udc00cd"])
def test_ein_einzelnes_surrogat_im_text_ist_ein_deutscher_satz_und_nicht_pythons_utf8_meldung(text):
    """JSON lässt ``"\\ud800"`` zu; als UTF-8 lässt es sich nicht schreiben. Ohne die Prüfung
    stand in der 422 «'utf-8' codec can't encode character … surrogates not allowed» - englisch
    und dem Einrichtenden im Blatt angezeigt."""
    roh = {"bildschirme": {"tv1": {"quelle": {"art": "fuehler"}, "regeln": [regel(wert=text)]}}}
    with pytest.raises(ValueError) as fehler:
        bs.einstellung_pruefen(roh, MOEBEL)
    assert "codec" not in str(fehler.value)
    assert "ungültiges Zeichen" in str(fehler.value)
    with pytest.raises(ValueError, match="ungültiges Zeichen"):
        bs.regel_pruefen(regel(text=text))


def test_ein_surrogat_in_der_titelzeile_vom_zuspieler_bleibt_nicht_stehen():
    """Titel kommen von jedem Sender im Heimnetz: Ein einzelnes Surrogat darf nicht in die
    Antwort, die der Hub als UTF-8 schreibt (sonst eine 500 für alle Betrachter)."""
    assert bs.kuerzen("Tat\ud800ort") == "Tat ort"
    antwort = bs.inhalt(tv("tv", app="Netflix", track="Tat\ud800ort"), [])
    json.dumps(antwort, ensure_ascii=False).encode("utf-8")


@pytest.mark.parametrize("wert", ["nan", "inf", "-inf", "Infinity", "1e999", "1_000", "0x10", "1,5", "12abc"])
def test_ueber_und_unter_nehmen_nur_endliche_zahlen_wie_die_seite_sie_liest(wert):
    """Die Seite lehnt «nan» und «inf» ab (``Number.isFinite``); der Hub nahm sie an, mit
    Pythons ``float``, und die Regel traf dann nie."""
    for vergleich in ("ueber", "unter"):
        with pytest.raises(ValueError, match="Zahl"):
            bs.regel_pruefen(regel("sensor.t", vergleich, wert))


@pytest.mark.parametrize("wert", ["21.5", "-3", "+4", "1e3", ".5", "7."])
def test_gewoehnliche_zahlen_bleiben_gueltig(wert):
    assert bs.regel_pruefen(regel("sensor.t", "ueber", wert))["wert"] == wert


def test_ein_fuehler_der_inf_meldet_trifft_keine_ueber_regel():
    assert not bs.regel_trifft(regel("sensor.t", "ueber", "25"), "inf")
    assert not bs.regel_trifft(regel("sensor.t", "unter", "25"), "-inf")
    assert not bs.regel_trifft(regel("sensor.t", "ueber", "25"), "nan")
    assert bs.regel_trifft(regel("sensor.t", "ueber", "25"), "26")


def test_eine_gewaehlte_kamera_die_es_fuer_den_einrichtenden_nicht_gibt_wird_abgelehnt():
    """Beim Lesen fällt eine unbekannte Kamera still auf «Automatisch» zurück; wer einrichtet,
    soll es merken, statt dass sein Bildschirm nie tut, was er gewählt hat."""
    roh = {"bildschirme": {"tv1": {"quelle": {"art": "kamera", "id": "camera.nix"}}}}
    with pytest.raises(ValueError, match="Kamera gibt es nicht"):
        bs.einstellung_pruefen(roh, MOEBEL, kamera_ok=lambda k: k == "camera.flur")
    ok = {"bildschirme": {"tv1": {"quelle": {"art": "kamera", "id": "camera.flur"}}}}
    assert bs.einstellung_pruefen(ok, MOEBEL, kamera_ok=lambda k: k == "camera.flur")["tv1"]["quelle"]["id"] == "camera.flur"


def test_ein_gewaehlter_fuehler_den_es_fuer_den_einrichtenden_nicht_gibt_wird_abgelehnt():
    roh = {"bildschirme": {"tv1": {"quelle": {"art": "fuehler"}, "regeln": [regel("sensor.nix")]}}}
    with pytest.raises(ValueError, match="Fühler gibt es nicht"):
        bs.einstellung_pruefen(roh, MOEBEL, fuehler_ok=lambda f: f == "sensor.da")
    ok = {"bildschirme": {"tv1": {"quelle": {"art": "fuehler"}, "regeln": [regel("sensor.da")]}}}
    assert bs.einstellung_pruefen(ok, MOEBEL, fuehler_ok=lambda f: f == "sensor.da")["tv1"]["regeln"]


def test_die_bisherige_einstellung_wird_nicht_noch_einmal_nach_kamera_und_fuehler_gefragt():
    """Eine Kamera kann kurz fehlen (Integration startet neu): Was schon gespeichert ist und
    nicht angefasst wird, bleibt gespeichert."""
    bisher = {"tv2": {"quelle": {"art": "kamera", "id": "camera.flur"}, "regeln": []}}
    neu = bs.einstellung_pruefen(
        {"bildschirme": {"tv1": {"quelle": {"art": "aus"}}}}, MOEBEL, bisher, kamera_ok=lambda _k: False, fuehler_ok=lambda _f: False
    )
    assert neu["tv2"] == bisher["tv2"]
    assert neu["tv1"]["quelle"] == {"art": "aus"}


def test_ohne_frage_prueft_die_einstellung_nur_die_form_wie_beim_lesen_vom_datentraeger():
    roh = {"bildschirme": {"tv1": {"quelle": {"art": "kamera", "id": "camera.nix"}}}}
    assert bs.einstellung_pruefen(roh, MOEBEL)["tv1"]["quelle"]["id"] == "camera.nix"
    assert bs.gespeichert_lesen(roh, MOEBEL)["tv1"]["quelle"]["id"] == "camera.nix"
