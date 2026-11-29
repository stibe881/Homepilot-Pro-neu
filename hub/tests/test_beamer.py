"""Beamer-Ambiente: die Regeln, ohne Beamer und ohne Uhr."""

import pytest

from homepilot.core import beamer

# ── Einstellungen ──────────────────────────────────────────────────────


def test_without_an_address_the_beamer_counts_as_not_set_up():
    einst = beamer.einstellungen_lesen({})
    assert beamer.eingerichtet(einst) is False
    assert einst["port"] == 5555
    assert einst["wachhund"] is True
    assert einst["ecken"]["fenster"] == beamer.ECKEN_STANDARD


def test_garbage_settings_become_safe_values():
    einst = beamer.einstellungen_lesen(
        {"host": "nicht eine adresse!", "port": 999999, "mac": "kaputt", "browser": "kein paket",
         "film": "settings put system a 1\n\n# Kommentar\n  settings put system b 2  ",
         "profile": {"nacht": ["x"], "gibtsnicht": ["y"]}, "lichter": ["hue.a", "", None]}
    )
    assert einst["host"] == ""
    assert einst["port"] == 65535
    assert einst["mac"] == ""
    assert einst["browser"] == ""
    assert einst["film"] == ["settings put system a 1", "settings put system b 2"]
    assert set(einst["profile"]) == set(beamer.PROFILE)
    assert einst["profile"]["nacht"] == ["x"]
    assert einst["lichter"] == ["hue.a"]


def test_a_command_list_is_capped_so_it_stays_a_setting_not_a_script():
    assert len(beamer.befehle_lesen([f"echo {i}" for i in range(99)])) == beamer.MAX_BEFEHLE


def test_a_mac_address_is_normalised():
    assert beamer.einstellungen_lesen({"mac": "AA-BB-CC-DD-EE-FF"})["mac"] == "aa:bb:cc:dd:ee:ff"


# ── Eckpunkte ──────────────────────────────────────────────────────────


def test_corners_are_kept_when_they_form_a_proper_quad():
    ecken = [[0.05, 0.02], [0.97, 0.0], [1.0, 0.98], [0.0, 1.0]]
    assert beamer.ecken_lesen(ecken) == ecken


def test_a_quad_that_crosses_itself_falls_back_to_the_plain_image():
    """Dafür gibt es keine Projektion - und ein halb kaputtes Bild wäre
    schlimmer als ein unverzerrtes."""
    gekreuzt = [[0, 0], [1, 1], [1, 0], [0, 1]]
    assert beamer.ecken_lesen(gekreuzt) == beamer.ECKEN_STANDARD


def test_a_corner_far_outside_is_pulled_back():
    ecken = beamer.ecken_lesen([[-9, 0], [1, 0], [1, 1], [0, 1]])
    assert ecken[0][0] == -beamer.ECKEN_SPIEL


@pytest.mark.parametrize("roh", [None, "x", [[0, 0]], [[0, 0], [1, 0], [1, 1], "x"]])
def test_broken_corners_give_the_plain_image(roh):
    assert beamer.ecken_lesen(roh) == beamer.ECKEN_STANDARD


# ── Zustand ────────────────────────────────────────────────────────────


def test_starting_a_scene_keeps_brightness_and_sound_from_last_time():
    vorher = {**beamer.ruhezustand(), "helligkeit": 0.4, "ton": beamer.ton_lesen({"laut": 0.2, "feuer": 0.9})}
    neu = beamer.start_lesen({"szene": "kamin", "typ": "fenster", "parameter": {"flammen": 0.8}}, vorher)
    assert neu["aktiv"] is True
    assert neu["helligkeit"] == 0.4
    assert neu["ton"]["feuer"] == 0.9
    assert neu["parameter"] == {"flammen": 0.8}


def test_a_scene_id_that_is_not_an_id_is_refused():
    with pytest.raises(beamer.BeamerFehler):
        beamer.start_lesen({"szene": "../../etc"})
    with pytest.raises(beamer.BeamerFehler):
        beamer.start_lesen({})


def test_sliders_are_clamped_and_strange_names_dropped():
    werte = beamer.parameter_lesen({"schnee": 7, "wind": -1, "Böse Taste": 0.5, "x": "abc"})
    assert werte == {"schnee": 1.0, "wind": 0.0, "x": 0.5}


def test_moving_one_slider_does_not_reset_the_others():
    zustand = beamer.start_lesen({"szene": "kamin", "parameter": {"flammen": 0.8, "funken": 0.2}})
    neu = beamer.aenderung_lesen({"parameter": {"funken": 0.9}}, zustand)
    assert neu["parameter"] == {"flammen": 0.8, "funken": 0.9}


def test_a_change_touches_only_what_it_names():
    zustand = beamer.start_lesen({"szene": "kamin"})
    assert beamer.aenderung_lesen({"helligkeit": 0.5}, zustand) == {"helligkeit": 0.5}
    assert beamer.aenderung_lesen({"ton": {"regen": 1}}, zustand)["ton"]["regen"] == 1.0
    assert beamer.aenderung_lesen("unsinn", zustand) == {}


def test_brightness_never_goes_fully_dark_by_slider():
    """Sonst sähe «Regler ganz links» aus wie ein kaputter Beamer."""
    assert beamer.aenderung_lesen({"helligkeit": 0}, beamer.ruhezustand())["helligkeit"] == 0.05


def test_room_light_needs_a_proper_colour():
    assert beamer.licht_lesen({"farbe": "#FF8A3D", "helligkeit": 40}) == {"farbe": "#ff8a3d", "helligkeit": 40}
    assert beamer.licht_lesen({"farbe": "orange"}) is None
    assert beamer.licht_lesen(None) is None


def test_fading_out_runs_from_full_to_nothing():
    fenster = {"von": 100.0, "bis": 120.0}
    assert beamer.ausblend_anteil(90, fenster) == 1.0
    assert beamer.ausblend_anteil(110, fenster) == 0.5
    assert beamer.ausblend_anteil(130, fenster) == 0.0
    assert beamer.ausblend_anteil(110, None) == 1.0


# ── Eigene Szenen ──────────────────────────────────────────────────────


def test_a_custom_scene_needs_a_name_and_a_usable_background():
    szene = beamer.eigene_lesen(
        {"name": "Strand", "hintergrund": {"art": "video", "wert": "medien:strand-ab12cd.mp4"},
         "rahmen": "bullauge", "partikel": "blasen", "typ": "fenster"}
    )
    assert szene["hintergrund"] == {"art": "video", "wert": "medien:strand-ab12cd.mp4"}
    assert szene["rahmen"] == "bullauge"
    with pytest.raises(beamer.BeamerFehler):
        beamer.eigene_lesen({"name": ""})
    with pytest.raises(beamer.BeamerFehler):
        beamer.eigene_lesen({"name": "x", "hintergrund": {"art": "bild", "wert": "javascript:alert(1)"}})


# ── Der Beamer selbst ──────────────────────────────────────────────────


def test_the_display_address_carries_the_key_behind_the_hash():
    assert (
        beamer.anzeige_adresse("http://192.168.1.10:8123/", "abc")
        == "http://192.168.1.10:8123/beamer-display#key=abc"
    )


def test_the_open_command_quotes_the_address_and_names_the_browser():
    befehl = beamer.oeffnen_befehl("http://hub/beamer-display#key=a b", "de.ozerov.fully")
    assert befehl == (
        "am start -a android.intent.action.VIEW -d 'http://hub/beamer-display#key=a b' -p de.ozerov.fully"
    )
    mit = beamer.oeffnen_befehl("http://hub/x", "org.pkg", ".MainActivity")
    assert mit.endswith("-n org.pkg/.MainActivity")
    assert " -p " not in beamer.oeffnen_befehl("http://hub/x")


def test_the_foreground_app_is_read_from_dumpsys():
    ausgabe = (
        "  mCurrentFocus=Window{9f3c1a u0 com.netflix.ninja/com.netflix.ninja.MainActivity}\n"
        "  mFocusedApp=AppWindowToken{aa token=Token{bb ActivityRecord{cc u0 com.netflix.ninja/.MainActivity t12}}}\n"
    )
    assert beamer.vordergrund(ausgabe) == "com.netflix.ninja"
    assert beamer.vordergrund("mCurrentFocus=null\n") is None
    assert beamer.vordergrund("") is None


def test_only_a_recognised_other_app_counts_as_leaving_the_display():
    """«Nicht zu erkennen» ist kein Grund, das Bild umzuwerfen."""
    assert beamer.fremde_app("com.netflix.ninja", "de.ozerov.fully") is True
    assert beamer.fremde_app("de.ozerov.fully", "de.ozerov.fully") is False
    assert beamer.fremde_app(None, "de.ozerov.fully") is False
    assert beamer.fremde_app("com.netflix.ninja", "") is False


def test_the_wake_packet_is_six_ff_and_sixteen_times_the_address():
    paket = beamer.wol_paket("aa:bb:cc:dd:ee:ff")
    assert len(paket) == 102
    assert paket[:6] == b"\xff" * 6
    assert paket[6:12] == bytes.fromhex("aabbccddeeff")
    with pytest.raises(beamer.BeamerFehler):
        beamer.wol_paket("nein")


def test_the_settings_diff_shows_what_a_picture_setting_changed():
    vorher = "screen_brightness=120\npicture_mode=0\nfoo=1\n"
    nachher = "screen_brightness=60\npicture_mode=0\nneu=5\n"
    assert beamer.einstellungen_unterschied(vorher, nachher) == [
        ("foo", "1", "(entfernt)"),
        ("neu", "(fehlte)", "5"),
        ("screen_brightness", "120", "60"),
    ]


def test_calibrating_can_switch_to_the_format_being_aligned():
    """Sonst sähe man beim Ausrichten des Fensters die Ecken des Panoramas."""
    neu = beamer.aenderung_lesen({"kalibrieren": True, "typ": "fenster"}, beamer.ruhezustand())
    assert neu == {"kalibrieren": True, "typ": "fenster"}
    assert "typ" not in beamer.aenderung_lesen({"typ": "quer"}, beamer.ruhezustand())
