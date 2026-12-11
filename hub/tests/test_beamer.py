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
    # Ohne Angabe bleibt das Video stumm - der Ton kommt aus den Spuren.
    assert szene["hintergrund"] == {"art": "video", "wert": "medien:strand-ab12cd.mp4", "ton": False}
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


# ── Echte Aufnahmen ────────────────────────────────────────────────────


def test_a_download_address_must_be_a_file_not_a_page_that_shows_one():
    assert beamer.lade_adresse_lesen(" https://videos.example.org/kamin.mp4 ") == "https://videos.example.org/kamin.mp4"
    for falsch in ("", "ftp://example.org/a.mp4", "kamin.mp4", "https://", "https://nutzer:geheim@example.org/a.mp4"):
        with pytest.raises(beamer.BeamerFehler):
            beamer.lade_adresse_lesen(falsch)
    # Der naheliegende Irrtum bekommt eine Antwort, die weiterhilft.
    with pytest.raises(beamer.BeamerFehler, match="Seite, keine Videodatei"):
        beamer.lade_adresse_lesen("https://vimeo.com/123456")
    # Ein YouTube-Video geht durch - in der kurzen Form seiner Adresse.
    assert beamer.lade_adresse_lesen("https://www.youtube.com/watch?v=_7bhJYTi5e0&t=30s") == "https://youtu.be/_7bhJYTi5e0"
    # Eine YouTube-Seite ohne Video nicht.
    for kein_video in ("https://www.youtube.com/", "https://www.youtube.com/watch?v=abc"):
        with pytest.raises(beamer.BeamerFehler, match="keine Adresse eines YouTube-Videos"):
            beamer.lade_adresse_lesen(kein_video)


def test_the_answer_type_decides_what_a_download_is_and_a_web_page_never_passes():
    assert beamer.lade_endung("video/mp4", "https://x.org/a") == ".mp4"
    assert beamer.lade_endung("video/webm; codecs=vp9", "https://x.org/a.mp4") == ".webm"
    # Viele Ablagen sagen nur «Bytes» - dann zählt die Endung der Adresse.
    assert beamer.lade_endung("application/octet-stream", "https://x.org/pfad/Kamin.MP4?dl=1") == ".mp4"
    assert beamer.lade_endung("", "https://x.org/bild.jpeg") == ".jpg"
    assert beamer.lade_endung("text/html", "https://x.org/kamin.mp4") is None
    assert beamer.lade_endung("application/octet-stream", "https://x.org/archiv.zip") is None


def test_a_downloaded_file_gets_a_harmless_name():
    assert beamer.lade_name("https://x.org/videos/Kamin Feuer (4K).mp4?dl=1") == "kamin-feuer-4k"
    assert beamer.lade_name("https://x.org/") == "aufnahme"
    assert beamer.lade_name("https://x.org/../../etc/passwd") == "passwd"


def test_footage_per_scene_keeps_only_files_and_addresses():
    gelesen = beamer.aufnahmen_lesen({
        "kamin": {"wert": "medien:kamin-ab12cd.mp4", "ton": 1},
        "aquarium": {"wert": "https://x.org/riff.webm"},
        "polarlicht": {"wert": "/etc/passwd"},
        "Böse Szene!": {"wert": "medien:a.mp4"},
        "iss": "medien:a.mp4",
    })
    assert gelesen == {
        "kamin": {"wert": "medien:kamin-ab12cd.mp4", "ton": True},
        "aquarium": {"wert": "https://x.org/riff.webm", "ton": False},
    }
    assert beamer.einstellungen_lesen({})["aufnahmen"] == {}


def test_a_video_background_may_bring_its_own_sound_a_picture_cannot():
    video = beamer.eigene_lesen({"name": "Kamin", "hintergrund": {"art": "video", "wert": "medien:k.mp4", "ton": True}})
    assert video["hintergrund"] == {"art": "video", "wert": "medien:k.mp4", "ton": True}
    bild = beamer.eigene_lesen({"name": "Strand", "hintergrund": {"art": "bild", "wert": "medien:s.jpg", "ton": True}})
    assert bild["hintergrund"]["ton"] is False


def test_a_refused_download_tells_the_way_out_instead_of_a_number():
    assert "herunterladen und hier hochladen" in beamer.lade_absage(403)
    assert "(403)" in beamer.lade_absage(403)
    assert "vollständig kopiert" in beamer.lade_absage(404)
    assert beamer.lade_absage(500) == "Die Adresse antwortet mit 500 statt mit der Datei."


def test_the_display_may_only_say_whether_its_video_plays():
    assert beamer.anzeige_meldung_lesen({"film": "Format nicht unterstützt"}) == "Format nicht unterstützt"
    assert beamer.anzeige_meldung_lesen({"film": ""}) == ""
    assert beamer.anzeige_meldung_lesen({"film": None}) == ""
    # Ein Lebenszeichen oder etwas ganz anderes ist keine Meldung.
    assert beamer.anzeige_meldung_lesen({"ping": 1}) is None
    assert beamer.anzeige_meldung_lesen("film") is None
    assert len(beamer.anzeige_meldung_lesen({"film": "x" * 5000})) == 300
    assert beamer.anzeige_meldung_lesen({"film": "eine\n  Zeile"}) == "eine Zeile"


def test_the_display_reports_what_it_really_plays_and_nothing_else_gets_through():
    stand = beamer.anzeige_stand_lesen({"stand": {
        "breit": 960, "hoch": 540, "dichte": 2, "herkunft": "homepilot.example.ch", "schaerfe": 0.66,
        "film": {"art": "datei", "breit": 3840, "hoch": 2160, "bilder": 9000, "verloren": 1800, "stockt": 7},
        "fremd": "<script>",
    }})
    assert stand == {
        "breit": 960, "hoch": 540, "dichte": 2.0, "herkunft": "homepilot.example.ch", "schaerfe": 0.66,
        "film": {
            "art": "datei", "breit": 3840, "hoch": 2160, "bilder": 9000, "verloren": 1800, "stockt": 7,
            "guete": "", "moeglich": [],
        },
    }
    youtube = beamer.anzeige_stand_lesen({"stand": {"film": {
        "art": "youtube", "guete": "large<b>", "moeglich": ["hd2160", "hd1080", 5], "stockt": "viel",
    }}})
    assert youtube["film"]["guete"] == "largeb"
    assert youtube["film"]["moeglich"] == ["hd2160", "hd1080", "5"]
    assert youtube["film"]["stockt"] == 0
    # Unbekannte Art, kein Stand, ein Lebenszeichen: nichts.
    assert beamer.anzeige_stand_lesen({"stand": {"film": {"art": "anderes"}}})["film"] is None
    assert beamer.anzeige_stand_lesen({"film": "x"}) is None
    assert beamer.anzeige_stand_lesen("ping") is None


def test_youtube_is_recognised_the_same_way_as_in_the_app():
    for adresse in (
        "https://youtu.be/_7bhJYTi5e0", "https://youtu.be/_7bhJYTi5e0?si=abc&t=30",
        "https://www.youtube.com/watch?v=_7bhJYTi5e0", "https://www.youtube.com/watch?list=PL1&v=_7bhJYTi5e0",
        "https://m.youtube.com/watch?v=_7bhJYTi5e0", "https://www.youtube.com/shorts/_7bhJYTi5e0",
        "https://www.youtube.com/live/_7bhJYTi5e0?feature=share", "  youtu.be/_7bhJYTi5e0  ",
    ):
        assert beamer.youtube_kennung(adresse) == "_7bhJYTi5e0", adresse
    for adresse in (
        "", None, "https://videos.example.org/kamin.mp4", "https://www.youtube.com/",
        "https://www.youtube.com/watch?v=zu-kurz", "https://nicht-youtube.com/watch?v=_7bhJYTi5e0",
        "https://example.org/?u=https://youtu.be/_7bhJYTi5e0",
    ):
        assert beamer.youtube_kennung(adresse) is None, adresse


def test_only_a_piece_of_a_youtube_video_is_fetched():
    assert beamer.youtube_minuten(None) == 10
    assert beamer.youtube_minuten("5") == 5
    assert beamer.youtube_minuten(0) == 1
    assert beamer.youtube_minuten(600) == 60
    assert beamer.youtube_minuten("viele") == 10


def test_the_projector_gets_h264_at_no_more_than_1080_lines_first():
    erste = beamer.YOUTUBE_FORMAT.split("/")[0]
    assert "height<=1080" in erste and "vcodec^=avc1" in erste
    # Und nie etwas über 1080, solange es darunter etwas gibt.
    assert all("height<=1080" in teil for teil in beamer.YOUTUBE_FORMAT.split("/")[:-1])


def test_a_youtube_refusal_is_translated_with_the_way_out():
    bot = "ERROR: [youtube] _7bhJYTi5e0: Sign in to confirm you\u2019re not a bot. Use --cookies-from-browser"
    assert "Anmeldung" in beamer.youtube_absage(bot) and "direkt über YouTube" in beamer.youtube_absage(bot)
    assert "privat" in beamer.youtube_absage("ERROR: [youtube] x: Private video. Sign in if you've been granted access")
    assert "privat" in beamer.youtube_absage("ERROR: [youtube] abc: Video unavailable")
    assert "Live-Übertragung" in beamer.youtube_absage("ERROR: This live event will begin in 3 hours")
    unbekannt = beamer.youtube_absage("ERROR: [youtube] _7bhJYTi5e0: Something   new\nhappened")
    assert "Something new happened" in unbekannt and "Update" in unbekannt


# ── Einschalten ────────────────────────────────────────────────────────


def test_the_waker_address_is_a_plain_http_address_or_nothing():
    lesen = beamer.weck_adresse_lesen
    assert lesen(" http://192.168.1.90/button/xgimi_wecken/press ") == "http://192.168.1.90/button/xgimi_wecken/press"
    assert lesen("https://wecker.haus/an") == "https://wecker.haus/an"
    for unsinn in ("", None, "ftp://x/y", "http://a b/c", "javascript:alert(1)"):
        assert lesen(unsinn) == ""
    assert beamer.einstellungen_lesen({"weck_adresse": "http://10.0.0.9/button/w/press"})["weck_adresse"].endswith("/press")
    assert beamer.einstellungen_lesen({})["weck_adresse"] == ""


def test_after_waking_the_projector_goes_to_hdmi_unless_someone_says_otherwise():
    lesen = beamer.nach_wecken_lesen
    # Nie eingestellt: die Vorgabe. Leer: ausdrücklich nichts.
    assert lesen(None) == ["hdmi"]
    assert lesen([]) == []
    assert lesen("# nichts\nam start -n x/.y") == ["am start -n x/.y"]
    # Die erste Vorgabe (die blosse Taste) hat niemand gewählt - sie wandert mit.
    assert lesen(["input keyevent 243"]) == ["hdmi"]
    assert beamer.einstellungen_lesen({})["nach_wecken"] == ["hdmi"]
    assert beamer.einstellungen_lesen({"nach_wecken": []})["nach_wecken"] == []


def test_the_hdmi_inputs_come_from_the_projector_connected_ones_first():
    auskunft = (
        "  com.mediatek.tvinput/.hdmi.HDMIInputService/HW4: {info: TvInputInfo{"
        "id=com.mediatek.tvinput/.hdmi.HDMIInputService/HW4}, state: 2}\n"
        "  com.mediatek.tvinput/.hdmi.HDMIInputService/HW5: {info: TvInputInfo{"
        "id=com.mediatek.tvinput/.hdmi.HDMIInputService/HW5}, state: 0}\n"
        "  com.netflix.ninja/.TvInput: {info: x, state: 0}\n"
    )
    assert beamer.hdmi_eingaenge(auskunft) == [
        "com.mediatek.tvinput/.hdmi.HDMIInputService/HW5",
        "com.mediatek.tvinput/.hdmi.HDMIInputService/HW4",
    ]
    assert beamer.hdmi_eingaenge("") == []
    assert beamer.hdmi_befehle("a.b/.hdmi.X/HW5") == [
        "am start -a android.intent.action.VIEW -d content://android.media.tv/passthrough/a.b%2F.hdmi.X%2FHW5 -f 0x10000000"
    ]
    # Der Halo+ im Haus: Seine eigene HDMI-App, beim Namen genannt und
    # **mit** der Adresse des Eingangs - ohne sie blieb das Bild schwarz.
    assert beamer.hdmi_befehle("com.xgimi.tvinput/.inputservice.Hdmi1TvInputService/HW1")[1] == (
        "am start -a com.xgimi.action.hdmiPlayer -n com.xgimi.xhplayer/.InputActivity -d content://android.media.tv/"
        "passthrough/com.xgimi.tvinput%2F.inputservice.Hdmi1TvInputService%2FHW1 -f 0x10000000"
    )
    assert "nicht stellen (Error: nix)" in beamer.hdmi_satz("", "Error: nix")


def test_a_bare_waker_address_gets_its_scheme_and_the_button_of_the_template():
    # Aus dem Haus: Der Wecker war eingetragen, sein Taster weckte den
    # Beamer, der Hub nicht - die blosse Adresse fiel still durch.
    lesen = beamer.weck_adresse_lesen
    ziel = "http://192.168.1.90/button/wecken/press"
    assert lesen("192.168.1.90") == ziel
    assert lesen("http://192.168.1.90") == ziel
    assert lesen("http://192.168.1.90/") == ziel
    assert lesen("xgimi-wecker.local") == "http://xgimi-wecker.local/button/wecken/press"
    # Ein eigener Pfad bleibt - nicht jeder Wecker stammt aus der Vorlage.
    assert lesen("192.168.1.90/button/xgimi_wecken/press") == "http://192.168.1.90/button/xgimi_wecken/press"


def test_while_the_projector_is_silent_the_text_says_what_to_do_not_what_failed():
    ohne = beamer.weck_hinweis(False)
    assert "Der Beamer ist aus" in ohne and "Fernbedienung" in ohne and "von selbst" in ohne
    assert "Wecksignal ist gesendet" in beamer.weck_hinweis(True)
    kaputt = beamer.weck_hinweis(True, "Antwort 404")
    assert "antwortet nicht (Antwort 404)" in kaputt and "Fernbedienung" in kaputt


def test_after_minutes_of_silence_the_refusal_names_the_only_ways_to_switch_it_on():
    assert beamer.weck_absage(5, False).startswith("Der Beamer antwortet nicht - auch nach 5 Minuten nicht.")
    assert "Fernbedienung" in beamer.weck_absage(5, False)
    assert "nah genug" in beamer.weck_absage(5, True)


# ── HDMI-CEC ───────────────────────────────────────────────────────────


def test_only_switching_on_counts_not_a_running_device_reporting_again():
    an = beamer.geht_an
    assert an({"state": "off"}, {"state": "on"})
    assert an({"state": "standby"}, {"state": "playing"})
    assert an(None, {"state": "on"})
    # Läuft schon: Spielwechsel, Pause, neue Lautstärke.
    assert not an({"state": "on"}, {"state": "on", "app": "Astro Bot"})
    assert not an({"state": "playing"}, {"state": "paused"})
    # Geht aus, oder döst nur.
    assert not an({"state": "on"}, {"state": "off"})
    assert not an({"state": "off"}, {"state": "idle"})
    assert not an({"state": "off"}, None)


def test_the_devices_that_wake_the_projector_are_kept_as_a_clean_list():
    lesen = beamer.weck_geraete_lesen
    assert lesen(["playstation.ps5", " ", "playstation.ps5", None, "androidtv.stube"]) == [
        "playstation.ps5", "androidtv.stube",
    ]
    assert lesen("playstation.ps5") == [] and lesen(None) == []
    assert beamer.einstellungen_lesen({})["weck_geraete"] == []
    assert beamer.einstellungen_lesen({"weck_geraete": ["a.b"]})["weck_geraete"] == ["a.b"]


def test_the_note_after_a_device_switched_on_says_how_it_ended():
    satz = beamer.weck_geraet_satz
    assert satz("PlayStation", "geweckt") == "PlayStation ging an - der Beamer ist geweckt."
    assert "lief schon" in satz("PlayStation", "lief")
    assert "kein Bluetooth-Wecker" in satz("PlayStation", "ohne")
    assert "antwortet nicht (Antwort 404)" in satz("PlayStation", "stumm", "Antwort 404")
    assert "nah genug" in satz("PlayStation", "stumm")


def test_the_waker_firmware_offers_the_address_the_app_suggests():
    """Die Vorlage für den ESP32 und das Beispiel in der App müssen zusammenpassen:
    Wer die Adresse abschreibt, soll den Knopf treffen."""
    from pathlib import Path

    wurzel = Path(__file__).resolve().parents[2]
    vorlage = (wurzel / "deploy" / "esphome" / "xgimi-wecker.yaml").read_text(encoding="utf-8")
    assert 'name: "wecken"' in vorlage
    app = (wurzel / "app" / "src" / "screens" / "beamer" / "einstellungen.tsx").read_text(encoding="utf-8")
    assert "/button/wecken/press" in app
    assert "/button/wecken/press" in (wurzel / "docs" / "beamer.md").read_text(encoding="utf-8")


def test_the_cec_answer_becomes_on_off_or_unknown():
    text = "hdmi_control_enabled=1\nhdmi_control_auto_wakeup_enabled=0\nhdmi_control_auto_device_off_enabled=null\n"
    assert beamer.cec_stand(text) == {"steuerung": True, "einschalten": False, "ausschalten": None}
    # Ein Beamer, der gar nichts oder Unsinn antwortet: alles unbekannt, kein Absturz.
    assert beamer.cec_stand("") == {"steuerung": None, "einschalten": None, "ausschalten": None}
    assert beamer.cec_stand("Fehler: settings nicht gefunden") == {"steuerung": None, "einschalten": None, "ausschalten": None}
    assert all(name in beamer.cec_lesen_befehl() for name in beamer.CEC_SCHLUESSEL.values())


def test_the_cec_sentence_says_where_to_look_next():
    assert "ist am Beamer aus" in beamer.cec_satz({"steuerung": False, "einschalten": True})
    assert "geht nicht mit an" in beamer.cec_satz({"steuerung": True, "einschalten": False})
    fertig = beamer.cec_satz({"steuerung": True, "einschalten": True})
    # Ist am Beamer alles an, liegt es woanders - und der Satz sagt, wo.
    assert "Sync Box" in fertig and "ausgeschaltet" in fertig


def test_an_unset_switch_means_the_default_applies_not_that_it_is_off():
    for stand in (
        {"steuerung": True, "einschalten": None, "ausschalten": False},
        {"steuerung": None, "einschalten": None, "ausschalten": None},
    ):
        satz = beamer.cec_satz(stand)
        assert "Vorgabe" in satz and "geht nicht mit an" not in satz and "kennt" not in satz


def test_the_projector_tells_which_devices_reached_it_over_the_cable():
    dump = (
        "mHdmiControlEnabled: true\n"
        "  mAutoWakeup: false\n"
        "  CEC: logical_address: 0x04 device_type: 4 vendor_id: 524486 display_name: PlayStation 5 "
        "power_status: 1 physical_address: 0x1000 port_id: 1\n"
        "  CEC: logical_address: 0x08 device_type: 4 vendor_id: 1 display_name: Nintendo Switch "
        "power_status: 1 physical_address: 0x2000 port_id: 1\n"
        "  CEC: logical_address: 0x04 device_type: 4 vendor_id: 524486 display_name: PlayStation 5 "
        "power_status: 0 physical_address: 0x1000 port_id: 1\n"
    )
    auskunft = beamer.cec_auskunft(dump)
    assert auskunft["geraete"] == ["PlayStation 5", "Nintendo Switch"]
    # Der Beamer selbst (Adresse 0) zählt nicht mit - so stand es am Halo+ im Haus.
    selbst = (
        "  CEC: logical_address: 0x00 device_type: 0 vendor_id: 1 display_name: XGIMI HALO+ "
        "power_status: 0 physical_address: 0x0000 port_id: 0\n" + dump
    )
    assert beamer.cec_auskunft(selbst)["geraete"] == ["PlayStation 5", "Nintendo Switch"]
    assert auskunft["auto_wecken"] is False
    assert auskunft["zeilen"][0] == "mHdmiControlEnabled: true"
    # Eine Ausgabe in fremder Form: nichts erkannt, aber lesbar weitergereicht.
    fremd = beamer.cec_auskunft("HdmiCec: enabled\n  one touch play = 1\n")
    assert fremd["geraete"] == [] and fremd["auto_wecken"] is None and len(fremd["zeilen"]) == 2
    assert beamer.cec_auskunft("") == {"auto_wecken": None, "geraete": [], "zeilen": []}


def test_switching_cec_on_never_touches_auto_device_off():
    befehle = beamer.cec_befehle()
    assert befehle == [
        "settings put global hdmi_control_enabled 1",
        "settings put global hdmi_control_auto_wakeup_enabled 1",
    ]


# ── Raumlicht ──────────────────────────────────────────────────────────


def test_the_room_light_message_names_the_one_thing_that_is_missing():
    meldung = beamer.licht_meldung
    assert meldung(True, False, 1, True, ["egal"]) == ""
    assert meldung(True, True, 0, True, []) == "Noch keine Lampe gewählt."
    assert meldung(False, True, 1, True, []) == "Die Lampen folgen, sobald eine Szene läuft."
    assert "keine Raumfarbe" in meldung(True, True, 1, False, [])
    assert meldung(True, True, 2, True, ["«A» ist nicht erreichbar.", "«B» streikt."]) == "«A» ist nicht erreichbar. «B» streikt."
    assert meldung(True, True, 1, True, []) == ""

