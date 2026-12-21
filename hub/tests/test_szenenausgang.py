"""Szenen mit Ausgang - die reinen Rechnungen (Punkt 791).

«PS zocken» bleibt aktiv, und der zweite Druck schaltet alles aus, was die
Szene eingeschaltet hat. Hier steht, was das genau heisst - ohne Hub.
"""

from __future__ import annotations

import pytest

from homepilot.core import szenenausgang as ausgang


def geraet(kind, commands=None, state="off", available=True, changed=None, **zustand):
    return {
        "kind": kind,
        "commands": commands if commands is not None else ["turn_on", "turn_off"],
        "state": {"state": state, **zustand},
        "available": available,
        "changed": changed,
    }


# Die Szene «PS zocken» im Kleinen: Deckenlicht aus, Beamer, Konsole, Box an.
PS = [
    {"entity_id": "hue.decke", "command": "turn_off"},
    {"entity_id": "androidtv.beamer", "command": "turn_on"},
    {"entity_id": "playstation.ps5", "command": "turn_on"},
    {"entity_id": "hue_sync.box", "command": "turn_on", "data": {"input": "input3", "mode": "game"}},
]
BUERO = {
    "hue.decke": geraet("light", state="off"),
    "androidtv.beamer": geraet("media_player", state="on"),
    "playstation.ps5": geraet("media_player", state="on"),
    "hue_sync.box": geraet("switch", state="on"),
}


class TestExitModeLesen:
    @pytest.mark.parametrize("roh", [None, "", "unfug", 3, [], "RESTORE ", "zurueck"])
    def test_alles_unbekannte_ist_restore(self, roh) -> None:
        assert ausgang.exit_mode_lesen(roh) == "restore"

    def test_off_wird_auch_gross_und_mit_leerraum_erkannt(self) -> None:
        assert ausgang.exit_mode_lesen(" Off ") == "off"


class TestExitActionsLesen:
    def test_kaputte_eintraege_fallen_weg_statt_den_start_zu_verhindern(self) -> None:
        roh = [
            {"entity_id": "a", "command": "turn_on"},
            "kein dict",
            {"entity_id": "b"},  # kein Kommando
            {"command": "turn_on"},  # keine Entität
            {"command": "wait", "data": {"seconds": 3}},
        ]
        assert ausgang.exit_actions_lesen(roh) == [roh[0], roh[4]]

    def test_keine_liste_ist_leer(self) -> None:
        assert ausgang.exit_actions_lesen("x") == []
        assert ausgang.exit_actions_lesen(None) == []

    def test_mehr_als_das_maximum_wird_abgeschnitten(self) -> None:
        roh = [{"entity_id": f"l{i}", "command": "turn_on"} for i in range(ausgang.MAX_EXIT_ACTIONS + 5)]
        assert len(ausgang.exit_actions_lesen(roh)) == ausgang.MAX_EXIT_ACTIONS


class TestEinschaltZiele:
    def test_nur_was_die_szene_einschaltet_nicht_was_sie_ausschaltet(self) -> None:
        assert ausgang.einschalt_ziele(PS, BUERO) == [
            "androidtv.beamer", "playstation.ps5", "hue_sync.box",
        ]

    def test_eine_lampe_die_erst_an_und_dann_aus_geht_gilt_nicht_als_eingeschaltet(self) -> None:
        actions = [
            {"entity_id": "a", "command": "turn_on"},
            {"entity_id": "a", "command": "turn_off"},
        ]
        assert ausgang.einschalt_ziele(actions, {}) == []

    def test_aus_und_dann_wieder_an_gilt_als_eingeschaltet(self) -> None:
        actions = [
            {"entity_id": "a", "command": "turn_off"},
            {"entity_id": "a", "command": "turn_on"},
        ]
        assert ausgang.einschalt_ziele(actions, {}) == ["a"]

    def test_helligkeit_null_ist_aus_und_ueber_null_ist_ein(self) -> None:
        actions = [
            {"entity_id": "dunkel", "command": "set_brightness", "data": {"brightness": 0}},
            {"entity_id": "hell", "command": "set_brightness", "data": {"brightness": 40}},
        ]
        assert ausgang.einschalt_ziele(actions, {}) == ["hell"]

    @pytest.mark.parametrize(
        "befehl",
        ["set_color", "set_color_temp", "launch_app", "play", "play_playlist", "play_url", "key_sequence"],
    )
    def test_diese_befehle_schalten_ein(self, befehl) -> None:
        assert ausgang.einschalt_ziele([{"entity_id": "x", "command": befehl}], {}) == ["x"]

    @pytest.mark.parametrize("befehl", ["pause", "stop", "turn_off", "toggle", "set_volume", "wait", "announce"])
    def test_diese_befehle_schalten_nichts_ein(self, befehl) -> None:
        assert ausgang.einschalt_ziele([{"entity_id": "x", "command": befehl}], {}) == []

    def test_eine_bridge_szene_bringt_ihre_lampen_mit(self) -> None:
        stand = {
            "hue.entspannen": {"kind": "scene", "commands": ["activate"], "state": {"lights": ["hue.a", "hue.b"]}},
        }
        actions = [{"entity_id": "hue.entspannen", "command": "activate"}]
        assert ausgang.einschalt_ziele(actions, stand) == ["hue.a", "hue.b"]

    def test_eine_bridge_szene_die_der_hub_nicht_kennt_bringt_nichts(self) -> None:
        assert ausgang.einschalt_ziele([{"entity_id": "hue.weg", "command": "activate"}], {}) == []

    def test_activate_an_einem_gewoehnlichen_geraet_ist_kein_einschalten(self) -> None:
        stand = {"x": geraet("light")}
        assert ausgang.einschalt_ziele([{"entity_id": "x", "command": "activate"}], stand) == []

    def test_nur_die_bridge_lampen_die_die_szene_nicht_selbst_ausschaltet(self) -> None:
        stand = {"hue.s": {"kind": "scene", "commands": ["activate"], "state": {"lights": ["hue.a", "hue.b"]}}}
        actions = [
            {"entity_id": "hue.s", "command": "activate"},
            {"entity_id": "hue.b", "command": "turn_off"},
        ]
        assert ausgang.einschalt_ziele(actions, stand) == ["hue.a"]


class TestAusBefehl:
    def test_die_sync_box_geht_in_den_ruhezustand_statt_nur_das_lichtspiel_zu_beenden(self) -> None:
        # Punkt 797: «turn_off» der Box beendet nur das Lichtspiel, sie bliebe
        # in der Durchleitung an und leuchtete weiter.
        assert ausgang.aus_befehl(geraet("switch", ["turn_on", "turn_off", "standby"])) == "standby"

    def test_ein_schalter_ohne_standby_bekommt_turn_off_wie_zuvor(self) -> None:
        assert ausgang.aus_befehl(geraet("switch", ["turn_on", "turn_off"])) == "turn_off"

    def test_der_ausgang_schickt_der_sync_box_standby_und_dem_beamer_turn_off(self) -> None:
        stand = {
            "hue_sync.box": geraet("switch", ["turn_on", "turn_off", "standby"], state="on"),
            "androidtv.beamer": geraet("media_player", ["turn_on", "turn_off"], state="on"),
        }
        actions = [
            {"entity_id": "androidtv.beamer", "command": "turn_on"},
            {"entity_id": "hue_sync.box", "command": "turn_on"},
        ]
        befehle, unberuehrt = ausgang.ausgang_befehle(actions, stand)
        assert befehle == [
            {"entity_id": "hue_sync.box", "command": "standby"},
            {"entity_id": "androidtv.beamer", "command": "turn_off"},
        ]
        assert unberuehrt == []

    def test_turn_off_vor_pause(self) -> None:
        assert ausgang.aus_befehl(geraet("media_player", ["pause", "turn_off"])) == "turn_off"

    def test_eine_box_ohne_turn_off_bekommt_pause(self) -> None:
        assert ausgang.aus_befehl(geraet("media_player", ["play", "pause", "stop"])) == "pause"

    def test_nie_stop(self) -> None:
        assert ausgang.aus_befehl(geraet("media_player", ["stop", "play"])) is None

    def test_eine_lampe_ohne_turn_off_bleibt_unberuehrt_auch_wenn_sie_pause_kennte(self) -> None:
        assert ausgang.aus_befehl(geraet("light", ["pause"])) is None

    @pytest.mark.parametrize("kind", ["lock", "cover", "alarm", "camera", "vacuum", "scene", "appliance", "climate"])
    def test_diese_arten_schaltet_der_ausgang_nie(self, kind) -> None:
        assert ausgang.aus_befehl(geraet(kind, ["turn_off", "pause", "open", "lock", "unlock"])) is None


class TestAusgangBefehle:
    def test_umgekehrte_reihenfolge_was_zuletzt_kam_geht_zuerst(self) -> None:
        befehle, unberuehrt = ausgang.ausgang_befehle(PS, BUERO)
        assert [b["entity_id"] for b in befehle] == ["hue_sync.box", "playstation.ps5", "androidtv.beamer"]
        assert {b["command"] for b in befehle} == {"turn_off"}
        assert unberuehrt == []

    def test_das_deckenlicht_das_die_szene_ausschaltet_wird_nicht_angefasst(self) -> None:
        befehle, _ = ausgang.ausgang_befehle(PS, BUERO)
        assert "hue.decke" not in [b["entity_id"] for b in befehle]

    def test_ein_geraet_steht_nur_einmal_darin(self) -> None:
        actions = [
            {"entity_id": "a", "command": "turn_on"},
            {"entity_id": "b", "command": "turn_on"},
            {"entity_id": "a", "command": "set_brightness", "data": {"brightness": 50}},
        ]
        stand = {"a": geraet("light"), "b": geraet("light")}
        befehle, _ = ausgang.ausgang_befehle(actions, stand)
        assert [b["entity_id"] for b in befehle] == ["a", "b"]

    def test_geraete_ohne_passenden_befehl_werden_genannt_und_nicht_angefasst(self) -> None:
        actions = [
            {"entity_id": "ok", "command": "turn_on"},
            {"entity_id": "stumm", "command": "turn_on"},
            {"entity_id": "schloss", "command": "turn_on"},
            {"entity_id": "unbekannt", "command": "turn_on"},
        ]
        stand = {
            "ok": geraet("light"),
            "stumm": geraet("light", ["turn_on"]),
            "schloss": geraet("lock", ["turn_on", "turn_off"]),
        }
        befehle, unberuehrt = ausgang.ausgang_befehle(actions, stand)
        assert [b["entity_id"] for b in befehle] == ["ok"]
        assert sorted(unberuehrt) == ["schloss", "stumm", "unbekannt"]

    def test_eine_bridge_szene_schaltet_ihre_lampen_aus(self) -> None:
        stand = {
            "hue.s": {"kind": "scene", "commands": ["activate"], "state": {"lights": ["hue.a"]}},
            "hue.a": geraet("light"),
        }
        befehle, _ = ausgang.ausgang_befehle([{"entity_id": "hue.s", "command": "activate"}], stand)
        assert befehle == [{"entity_id": "hue.a", "command": "turn_off"}]

    def test_nur_ausschalten_gibt_keinen_ausgang(self) -> None:
        befehle, unberuehrt = ausgang.ausgang_befehle(
            [{"entity_id": "hue.decke", "command": "turn_off"}], BUERO
        )
        assert (befehle, unberuehrt) == ([], [])


class TestSzeneLaeuftNoch:
    JETZT = 10_000.0

    def lauf(self, stand, seit=0.0, **kw):
        return ausgang.szene_laeuft_noch(PS, stand, self.JETZT, seit, **kw)

    def test_alle_geraete_aus_ist_verlassen(self) -> None:
        stand = {k: geraet(v["kind"], state="off") for k, v in BUERO.items()}
        assert self.lauf(stand) is False

    def test_ein_einziges_laufendes_geraet_haelt_die_szene_aktiv(self) -> None:
        """Die Sync Box beendet ihr Lichtspiel selbst - der Beamer läuft noch."""
        stand = {k: geraet(v["kind"], state="off") for k, v in BUERO.items()}
        stand["androidtv.beamer"] = geraet("media_player", state="on")
        assert self.lauf(stand) is True

    @pytest.mark.parametrize("zustand", ["on", "playing", "active", "buffering", "ON"])
    def test_diese_zustaende_gelten_als_laufend(self, zustand) -> None:
        stand = {k: geraet(v["kind"], state="off") for k, v in BUERO.items()}
        stand["playstation.ps5"] = geraet("media_player", state=zustand)
        assert self.lauf(stand) is True

    @pytest.mark.parametrize("zustand", ["off", "idle", "standby", "paused", "unavailable", ""])
    def test_diese_zustaende_gelten_nicht_als_laufend(self, zustand) -> None:
        assert ausgang.laeuft(geraet("media_player", state=zustand)) is False

    def test_ein_geraet_das_nicht_antwortet_zaehlt_als_aus(self) -> None:
        stand = {k: geraet(v["kind"], state="on", available=False) for k, v in BUERO.items()}
        assert self.lauf(stand) is False

    def test_innerhalb_des_anlaufs_gilt_sie_was_immer_die_geraete_melden(self) -> None:
        """Der Beamer braucht eine gute halbe Minute, bis er «an» meldet."""
        stand = {k: geraet(v["kind"], state="off") for k, v in BUERO.items()}
        assert self.lauf(stand, seit=self.JETZT - ausgang.ANLAUF + 1) is True
        assert self.lauf(stand, seit=self.JETZT - ausgang.ANLAUF - 1) is False

    def test_ein_kurzes_aus_ist_noch_kein_ende(self) -> None:
        """Der Beamer meldet sich beim Eingangswechsel kurz als aus."""
        stand = {k: geraet(v["kind"], state="off", changed=self.JETZT - 5) for k, v in BUERO.items()}
        assert self.lauf(stand) is True

    def test_nach_der_leerdauer_ist_es_ein_ende(self) -> None:
        stand = {
            k: geraet(v["kind"], state="off", changed=self.JETZT - ausgang.LEER_DAUER - 1)
            for k, v in BUERO.items()
        }
        assert self.lauf(stand) is False

    def test_die_letzte_aenderung_irgendeines_geraets_zaehlt(self) -> None:
        stand = {
            k: geraet(v["kind"], state="off", changed=self.JETZT - 3600) for k, v in BUERO.items()
        }
        stand["hue_sync.box"]["changed"] = self.JETZT - 10
        assert self.lauf(stand) is True

    def test_ist_nichts_pruefbar_entscheidet_der_merker_allein(self) -> None:
        # Eine Szene, die nur Lampen ausschaltet, hat nichts, das laufen könnte.
        nur_aus = [{"entity_id": "hue.decke", "command": "turn_off"}]
        assert ausgang.szene_laeuft_noch(nur_aus, BUERO, self.JETZT, 0.0) is True

    def test_kennt_der_hub_die_geraete_nicht_entscheidet_der_merker_allein(self) -> None:
        assert ausgang.szene_laeuft_noch(PS, {}, self.JETZT, 0.0) is True

    def test_eine_art_ausserhalb_des_ausgangs_ist_nicht_pruefbar(self) -> None:
        actions = [{"entity_id": "tuer", "command": "turn_on"}]
        stand = {"tuer": geraet("lock", state="off")}
        assert ausgang.szene_laeuft_noch(actions, stand, self.JETZT, 0.0) is True


class TestRuhe:
    def test_ohne_letzten_druck_nie_zu_frueh(self) -> None:
        assert ausgang.zu_frueh(None, 100.0) is False

    def test_innerhalb_der_ruhe_ist_es_zu_frueh_danach_nicht(self) -> None:
        assert ausgang.zu_frueh(100.0, 100.0 + ausgang.RUHE_NACH_DRUCK - 0.1) is True
        assert ausgang.zu_frueh(100.0, 100.0 + ausgang.RUHE_NACH_DRUCK) is False

    def test_eine_zurueckgestellte_uhr_sperrt_nicht_fuer_immer(self) -> None:
        assert ausgang.zu_frueh(100.0, 50.0) is False


def test_hat_ausgang_nur_mit_den_neuen_einstellungen() -> None:
    assert ausgang.hat_ausgang("restore", []) is False
    assert ausgang.hat_ausgang("off", []) is True
    assert ausgang.hat_ausgang("restore", [{"entity_id": "a", "command": "turn_on"}]) is True


class TestDanachLicht:
    HAUS = [
        {"id": "hue.decke_links", "kind": "light", "integration": "hue", "room": "Büro", "rooms": ["Büro"], "name": "Decke links", "commands": ["turn_on", "turn_off"]},
        {"id": "hue.deckenspot", "kind": "light", "integration": "hue", "room": "Büro", "rooms": ["Büro"], "name": "DECKENSPOT", "commands": ["turn_on"]},
        {"id": "hue.tisch", "kind": "light", "integration": "hue", "room": "Büro", "rooms": ["Büro"], "name": "Tisch", "commands": ["turn_on"]},
        {"id": "group.decke", "kind": "light", "integration": "group", "room": "Büro", "rooms": ["Büro"], "name": "Decke", "commands": ["turn_on"]},
        {"id": "hue.decke_flur", "kind": "light", "integration": "hue", "room": "Flur", "rooms": ["Flur"], "name": "Decke Flur", "commands": ["turn_on"]},
        {"id": "hue.decke_stumm", "kind": "light", "integration": "hue", "room": "Büro", "rooms": ["Büro"], "name": "Decke stumm", "commands": ["turn_off"]},
    ]

    def test_nur_einzelne_lampen_des_zimmers_mit_decke_im_namen(self) -> None:
        assert ausgang.danach_licht("Büro", self.HAUS) == ["hue.decke_links", "hue.deckenspot"]

    def test_findet_sich_keine_ist_die_liste_leer(self) -> None:
        assert ausgang.danach_licht("Keller", self.HAUS) == []


class TestSzeneLesen:
    """Wie Ausgang und «Danach» aus der config.yaml und den gespeicherten Daten kommen."""

    def test_die_felder_kommen_in_die_szene_und_ihre_antwort(self) -> None:
        from homepilot.core.scenes import parse_scenes

        szene = parse_scenes([{
            "id": "s", "actions": [{"entity_id": "a", "command": "turn_on"}],
            "exit_mode": "off", "exit_actions": [{"entity_id": "b", "command": "turn_on"}, {"command": "wait"}],
        }])[0]
        antwort = szene.as_dict()
        assert antwort["exit_mode"] == "off"
        assert antwort["exit_actions"] == [
            {"entity_id": "b", "command": "turn_on"}, {"command": "wait"},
        ]
        assert antwort["exit_entity_ids"] == ["b"]
        # Die Zimmer-Zuordnung liest entity_ids: unverändert nur die Aktionen.
        assert antwort["entity_ids"] == ["a"]

    def test_ohne_die_felder_gilt_restore_und_leer(self) -> None:
        from homepilot.core.scenes import parse_scenes

        antwort = parse_scenes([{"id": "s", "actions": [{"entity_id": "a", "command": "turn_on"}]}])[0].as_dict()
        assert (antwort["exit_mode"], antwort["exit_actions"], antwort["exit_entity_ids"]) == ("restore", [], [])

    def test_loest_nur_aus_ignoriert_die_felder_in_der_datei(self) -> None:
        from homepilot.core.scenes import parse_scenes

        szene = parse_scenes([{
            "id": "s", "toggles": False, "actions": [{"entity_id": "a", "command": "turn_on"}],
            "exit_mode": "off", "exit_actions": [{"entity_id": "b", "command": "turn_on"}],
        }])[0]
        assert (szene.exit_mode, szene.exit_actions) == ("restore", [])

    def test_ein_kaputter_schritt_wird_mit_warnung_ausgelassen(self, caplog) -> None:
        from homepilot.core.scenes import parse_scenes

        with caplog.at_level("WARNING"):
            szene = parse_scenes([{
                "id": "s", "actions": [{"entity_id": "a", "command": "turn_on"}],
                "exit_actions": [{"entity_id": "b", "command": "turn_on"}, {"command": "turn_on"}],
            }])[0]
        assert len(szene.exit_actions) == 1
        assert "unbrauchbar" in caplog.text


def test_das_3d_haus_nimmt_eine_szene_nicht_auf_die_im_danach_ein_schloss_anfasst() -> None:
    from homepilot.core import haus3d as h

    lampe = {"id": "demo.l", "kind": "light", "name": "L", "state": {"state": "off"}, "commands": ["turn_on"]}
    schloss = {"id": "nuki.tuer", "kind": "lock", "name": "Tür", "state": {"state": "locked"}, "commands": ["unlock"]}
    szene = {"id": "s", "name": "S", "actions": [{"entity_id": "demo.l", "command": "turn_on"}], "entity_ids": ["demo.l"]}
    assert h.szene_erlaubt(szene, [lampe, schloss]) is True
    mit_danach = {**szene, "exit_actions": [{"entity_id": "nuki.tuer", "command": "unlock"}], "exit_entity_ids": ["nuki.tuer"]}
    assert h.szene_erlaubt(mit_danach, [lampe, schloss]) is False


class TestVerlassenFruehestens:
    JETZT = 10_000.0

    def aus(self, **kw):
        return {k: geraet(v["kind"], state="off", **kw) for k, v in BUERO.items()}

    def test_laeuft_ein_geraet_gibt_es_keine_frist(self) -> None:
        stand = self.aus()
        stand["androidtv.beamer"] = geraet("media_player", state="on")
        assert ausgang.verlassen_fruehestens(PS, stand, self.JETZT, 0.0) is None

    def test_ist_nichts_pruefbar_gibt_es_keine_frist(self) -> None:
        assert ausgang.verlassen_fruehestens(PS, {}, self.JETZT, 0.0) is None

    def test_die_frist_ist_der_spaetere_von_anlauf_und_leerdauer(self) -> None:
        # Anlauf zu Ende in 30 s, die Leerdauer erst in 50 s: 50 gewinnt.
        stand = self.aus(changed=self.JETZT - (ausgang.LEER_DAUER - 50))
        assert ausgang.verlassen_fruehestens(
            PS, stand, self.JETZT, self.JETZT - (ausgang.ANLAUF - 30)
        ) == pytest.approx(50)
        # Umgekehrt: Der Anlauf dauert länger.
        stand = self.aus(changed=self.JETZT - 3600)
        assert ausgang.verlassen_fruehestens(
            PS, stand, self.JETZT, self.JETZT - (ausgang.ANLAUF - 30)
        ) == pytest.approx(30)

    def test_ist_die_frist_um_ist_sie_null_und_die_szene_verlassen(self) -> None:
        stand = self.aus(changed=self.JETZT - 3600)
        assert ausgang.verlassen_fruehestens(PS, stand, self.JETZT, 0.0) == 0.0
        assert ausgang.szene_laeuft_noch(PS, stand, self.JETZT, 0.0) is False
