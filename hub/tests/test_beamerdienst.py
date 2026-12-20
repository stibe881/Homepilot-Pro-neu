"""Beamer-Ambiente: der Dienst mit einem Beamer aus Pappe.

Der wichtigste Teil sind die Wege zurück auf «Film» - Knopf, Sleep-Timer,
Wachhund - und dass ein Rückweg, der am ausgeschalteten Beamer scheitert,
nachgeholt wird.
"""

from __future__ import annotations

import asyncio

import pytest

from homepilot.core import beamer, beamerdienst
from homepilot.core.entity import Entity, EntityKind
from homepilot.core.errors import HomePilotError

BROWSER = "de.ozerov.fully"
EINST = {
    "host": "192.168.1.80",
    "mac": "aa:bb:cc:dd:ee:ff",
    "browser": BROWSER,
    "adresse": "http://192.168.1.10:8123",
    "film": ["settings put system bild film"],
    "profile": {"nacht": ["settings put system bild nacht"], "warm": ["settings put system bild warm"]},
}
FOKUS_ANZEIGE = f"mCurrentFocus=Window{{1 u0 {BROWSER}/.MainActivity}}"
FOKUS_NETFLIX = "mCurrentFocus=Window{2 u0 com.netflix.ninja/.MainActivity}"


class Pappbeamer:
    """Nimmt Befehle an, merkt sie sich - und kann ausfallen."""

    def __init__(self) -> None:
        self.befehle: list[str] = []
        self.aus = False
        self.fokus = FOKUS_ANZEIGE
        #: Die Android-Einstellungen im Bereich «global» (für HDMI-CEC).
        self.global_: dict[str, str] = {}
        #: Was `dumpsys hdmi_control` antwortet.
        self.cec_dump = ""
        #: Was `dumpsys tv_input` antwortet.
        self.eingaenge = ""
        #: Wie der Halo+: Den üblichen Android-TV-Aufruf nimmt niemand an.
        self.ohne_fernseh_app = False

    async def shell(self, befehl: str) -> str:
        if self.aus:
            raise HomePilotError("Der Beamer antwortet nicht.")
        self.befehle.append(befehl)
        if befehl.startswith("settings put global "):
            name, wert = befehl.split(" ")[3:5]
            self.global_[name] = wert
        if befehl.startswith("for k in "):
            return "\n".join(
                f"{name}={self.global_.get(name, 'null')}" for name in beamer.CEC_SCHLUESSEL.values()
            )
        if befehl.startswith("dumpsys hdmi_control"):
            return self.cec_dump
        if befehl == "dumpsys tv_input":
            return self.eingaenge
        if befehl.startswith("am start -a android.intent.action.VIEW") and self.ohne_fernseh_app:
            return "Error: Activity not started, unable to resolve Intent { act=android.intent.action.VIEW }"
        return self.fokus if befehl.startswith("dumpsys") else ""

    async def schliessen(self) -> None:
        pass

    def bild(self) -> list[str]:
        return [b.rsplit(" ", 1)[1] for b in self.befehle if "bild" in b]


@pytest.fixture
async def dienst(hub):
    d = hub.beamer
    d.pappe = Pappbeamer()
    d._kanal_fabrik = lambda host, port, datei: d.pappe
    d.geweckt = []
    d._wecken = lambda mac: d.geweckt.append(mac) or True
    d._pause = 0.0
    d._nach_wecken_pause = 0.0
    d.einstellungen_setzen(EINST)
    return d


async def hochgefahren(dienst, szene="kamin", **mehr):
    await dienst.starten({"szene": szene, **mehr})
    await dienst._hochfahren_task
    return dienst


# ── Starten ────────────────────────────────────────────────────────────


async def test_starting_wakes_the_projector_opens_the_display_and_sets_the_picture(dienst):
    await hochgefahren(dienst, bild="warm")
    assert dienst.geweckt == ["aa:bb:cc:dd:ee:ff"]
    assert dienst.pappe.befehle[0] == "input keyevent KEYCODE_WAKEUP"
    oeffnen = next(b for b in dienst.pappe.befehle if b.startswith("am start"))
    assert "/beamer-display#key=" in oeffnen and oeffnen.endswith(f"-p {BROWSER}")
    # Erst Film, dann das Profil: Sonst bliebe das Bild der vorigen Szene stehen.
    assert dienst.pappe.bild() == ["film", "warm"]
    assert dienst.sicht()["geraet"]["lage"] == "bereit"


async def test_the_app_gets_its_answer_before_the_projector_is_awake(dienst):
    sicht = await dienst.starten({"szene": "kamin"})
    assert sicht["zustand"]["aktiv"] is True
    assert sicht["geraet"]["lage"] in ("verbinde", "ruhe")
    await dienst._hochfahren_task


async def test_a_sleeping_projector_is_knocked_on_until_it_answers(dienst, monkeypatch):
    dienst.pappe.aus = True
    await dienst.starten({"szene": "kamin"})
    await asyncio.sleep(0.01)
    dienst.pappe.aus = False
    await dienst._hochfahren_task
    assert dienst.sicht()["geraet"]["lage"] == "bereit"


async def test_a_projector_that_stays_off_is_reported_with_a_reason(dienst, monkeypatch):
    monkeypatch.setattr(beamerdienst, "WECK_FRIST", 0.0)
    dienst.pappe.aus = True
    await hochgefahren(dienst)
    geraet = dienst.sicht()["geraet"]
    assert geraet["lage"] == "fehler"
    assert "antwortet nicht" in geraet["text"]
    # Die Szene läuft trotzdem - die Anzeige geht in jedem Browser auf.
    assert dienst.sicht()["zustand"]["aktiv"] is True


# ── Einschalten: ein ausgeschalteter XGIMI ist nicht im Netz ──────────
#
# «Wenn ich ein Video abspiele, schaltet sich der Beamer nicht ein.»


async def test_a_projector_that_is_off_is_asked_for_by_name_and_the_scene_starts_once_it_is_on(dienst, monkeypatch):
    """Der Hub kann ihn nicht einschalten - aber er sagt es und wartet."""
    monkeypatch.setattr(beamerdienst.beamer, "WECK_GEDULD", 0.0)
    dienst.pappe.aus = True
    await dienst.starten({"szene": "aquarium"})
    await asyncio.sleep(0.02)
    geraet = dienst.sicht()["geraet"]
    # Kein Fehler: Es ist noch etwas zu tun, und zwar von Hand.
    assert geraet["lage"] == "verbinde"
    assert "Fernbedienung" in geraet["text"] and "startet danach von selbst" in geraet["text"]
    # Jemand drückt «Ein» auf der Fernbedienung.
    dienst.pappe.aus = False
    await dienst._hochfahren_task
    assert dienst.sicht()["geraet"]["lage"] == "bereit"
    assert any(b.startswith("am start") for b in dienst.pappe.befehle)


async def test_the_bluetooth_waker_is_called_and_called_again_while_the_projector_is_silent(dienst, monkeypatch):
    monkeypatch.setattr(beamerdienst.beamer, "WECK_GEDULD", 0.0)
    monkeypatch.setattr(beamerdienst, "WECK_NOCHMAL", 0.0)
    gerufen: list[str] = []

    async def wecker(adresse: str) -> None:
        gerufen.append(adresse)

    dienst._wecker_rufen = wecker
    dienst.einstellungen_setzen({**EINST, "weck_adresse": "http://192.168.1.90/button/xgimi_wecken/press"})
    dienst.pappe.aus = True
    await dienst.starten({"szene": "kamin"})
    await asyncio.sleep(0.02)
    assert "Wecksignal ist gesendet" in dienst.sicht()["geraet"]["text"]
    dienst.pappe.aus = False
    await dienst._hochfahren_task
    # Einmal gleich, und noch einmal, solange er schwieg - ein Funksignal geht gern verloren.
    assert len(gerufen) >= 2 and set(gerufen) == {"http://192.168.1.90/button/xgimi_wecken/press"}
    assert dienst.sicht()["geraet"]["lage"] == "bereit"


async def test_a_waker_that_does_not_answer_is_named_instead_of_waited_for(dienst, monkeypatch):
    monkeypatch.setattr(beamerdienst.beamer, "WECK_GEDULD", 0.0)

    async def stumm(adresse: str) -> None:
        raise OSError("keine Verbindung")

    dienst._wecker_rufen = stumm
    dienst.einstellungen_setzen({**EINST, "weck_adresse": "http://192.168.1.90/button/xgimi_wecken/press"})
    dienst.pappe.aus = True
    await dienst.starten({"szene": "kamin"})
    await asyncio.sleep(0.02)
    text = dienst.sicht()["geraet"]["text"]
    assert "Bluetooth-Wecker antwortet nicht (keine Verbindung)" in text and "Fernbedienung" in text
    dienst.pappe.aus = False
    await dienst._hochfahren_task


# ── Ein Gerät geht an: der Hub weckt den Beamer ───────────────────────
#
# Über das HDMI-Kabel ging es am Halo+ nicht (im Haus ausprobiert): Die
# PlayStation war am Beamer zu sehen, alle Schalter standen richtig, und
# er blieb aus. Also sieht der Hub zu und stösst den Wecker an.

WECKER = "http://192.168.1.90/button/wecken/press"


@pytest.fixture
async def mit_konsole(dienst, hub, monkeypatch):
    """Eine ausgeschaltete PlayStation, die den Beamer mit einschalten soll."""
    monkeypatch.setattr(beamerdienst, "WECK_SCHONFRIST", 0.0)
    monkeypatch.setattr(beamerdienst, "WECK_NOCHMAL", 0.0)
    await hub.registry.add(
        Entity(
            id="playstation.ps5", kind=EntityKind.MEDIA_PLAYER, name="PlayStation", integration="playstation",
            state={"state": "off"}, commands=["turn_on", "turn_off"],
        )
    )
    dienst.gerufen = []

    async def wecker(adresse: str) -> None:
        dienst.gerufen.append(adresse)

    dienst._wecker_rufen = wecker
    dienst.einstellungen_setzen({**EINST, "weck_adresse": WECKER, "weck_geraete": ["playstation.ps5"]})
    return dienst


async def test_the_playstation_switching_on_wakes_the_projector_through_the_bluetooth_waker(mit_konsole, hub):
    dienst = mit_konsole
    dienst.pappe.aus = True
    await hub.registry.update_state("playstation.ps5", {"state": "on"})
    await asyncio.sleep(0.02)
    assert dienst.gerufen and set(dienst.gerufen) == {WECKER}
    dienst.pappe.aus = False
    await dienst._weck_task
    assert dienst.sicht()["weck_zuletzt"]["text"].startswith("PlayStation ging an - der Beamer ist geweckt.")
    # Keine Szene gestartet: Wer spielen will, will kein Kaminfeuer.
    assert dienst.sicht()["zustand"]["aktiv"] is False


async def test_a_projector_that_already_runs_gets_no_wake_signal(mit_konsole, hub):
    dienst = mit_konsole
    await hub.registry.update_state("playstation.ps5", {"state": "on"})
    await dienst._weck_task
    assert dienst.gerufen == []
    assert "lief schon" in dienst.sicht()["weck_zuletzt"]["text"]


async def test_a_console_that_only_changes_its_game_does_not_knock_again(mit_konsole, hub):
    dienst = mit_konsole
    await hub.registry.update_state("playstation.ps5", {"state": "on"})
    await dienst._weck_task
    erster = dienst._weck_task
    await hub.registry.update_state("playstation.ps5", {"state": "on", "app": "Astro Bot"})
    assert dienst._weck_task is erster


async def test_a_device_that_is_not_chosen_leaves_the_projector_alone(mit_konsole, hub):
    dienst = mit_konsole
    dienst.einstellungen_setzen({"weck_geraete": []})
    dienst.pappe.aus = True
    await hub.registry.update_state("playstation.ps5", {"state": "on"})
    await asyncio.sleep(0.02)
    assert dienst._weck_task is None and dienst.gerufen == []


async def test_devices_reporting_after_a_hub_restart_do_not_wake_the_projector(mit_konsole, hub, monkeypatch):
    # Nach «Update» melden sich alle neu - eine laufende PlayStation «geht an».
    monkeypatch.setattr(beamerdienst, "WECK_SCHONFRIST", 90.0)
    dienst = mit_konsole
    dienst.pappe.aus = True
    await hub.registry.update_state("playstation.ps5", {"state": "on"})
    await asyncio.sleep(0.02)
    assert dienst._weck_task is None and dienst.gerufen == []


async def test_a_projector_that_stays_dark_is_reported_with_what_to_check(mit_konsole, hub, monkeypatch):
    monkeypatch.setattr(beamerdienst.beamer, "WECK_GERAETE_FRIST", 0.0)
    dienst = mit_konsole
    dienst.pappe.aus = True
    await hub.registry.update_state("playstation.ps5", {"state": "on"})
    await dienst._weck_task
    text = dienst.sicht()["weck_zuletzt"]["text"]
    assert "der Beamer kam nicht" in text and "angelernt" in text


async def test_without_a_waker_the_note_says_that_nothing_can_switch_the_projector_on(mit_konsole, hub):
    dienst = mit_konsole
    dienst.einstellungen_setzen({"weck_adresse": ""})
    dienst.pappe.aus = True
    await hub.registry.update_state("playstation.ps5", {"state": "on"})
    await dienst._weck_task
    assert "kein Bluetooth-Wecker eingetragen" in dienst.sicht()["weck_zuletzt"]["text"]


async def test_testing_the_waker_presses_it_once_and_names_a_silent_one(mit_konsole):
    dienst = mit_konsole
    antwort = await dienst.wecker_testen()
    assert dienst.gerufen == [WECKER] and "blau" in antwort["text"]

    async def stumm(adresse: str) -> None:
        raise OSError("keine Verbindung")

    dienst._wecker_rufen = stumm
    with pytest.raises(HomePilotError, match="antwortet nicht .keine Verbindung"):
        await dienst.wecker_testen()
    dienst.einstellungen_setzen({"weck_adresse": ""})
    with pytest.raises(HomePilotError, match="kein Bluetooth-Wecker"):
        await dienst.wecker_testen()


# ── HDMI-CEC: die PlayStation weckt den Beamer ────────────────────────
#
# «Wenn ich die PlayStation einschalte, schaltet sich der Beamer nicht ein.»


async def test_the_hub_reads_whether_the_projector_listens_to_hdmi_cec(dienst):
    dienst.einstellungen_setzen(EINST)
    dienst.pappe.global_ = {"hdmi_control_enabled": "1", "hdmi_control_auto_wakeup_enabled": "0"}
    dienst.pappe.cec_dump = (
        "mHdmiControlEnabled: true\n  mAutoWakeup: true\n"
        "  CEC: logical_address: 0x04 device_type: 4 vendor_id: 524486 display_name: PlayStation 5 "
        "power_status: 0 physical_address: 0x1000 port_id: 1\n"
    )
    stand = await dienst.cec()
    assert stand["stand"] == {"steuerung": True, "einschalten": False, "ausschalten": None}
    assert "geht nicht mit an" in stand["satz"]
    # Und was am Kabel ankommt: Die PlayStation hat sich über die Sync Box gemeldet.
    assert stand["kabel"]["geraete"] == ["PlayStation 5"] and stand["kabel"]["auto_wecken"] is True
    # Nur gelesen: Nichts am Beamer wurde gestellt.
    assert not any(b.startswith("settings put") for b in dienst.pappe.befehle)


async def test_a_switch_nobody_ever_set_is_reported_as_default_not_as_off(dienst):
    """So stand es am Halo+ im Haus: «mit angehen» war nie gestellt.

    Die erste Fassung schrieb dazu «kennt der Beamer nicht» und darunter
    «geht nicht mit an» - beides falsch: ``null`` heisst, die Vorgabe gilt.
    """
    dienst.einstellungen_setzen(EINST)
    dienst.pappe.global_ = {"hdmi_control_enabled": "1", "hdmi_control_auto_device_off_enabled": "0"}
    stand = await dienst.cec()
    assert stand["stand"] == {"steuerung": True, "einschalten": None, "ausschalten": False}
    assert "Vorgabe" in stand["satz"] and "geht nicht mit an" not in stand["satz"]
    # Ohne Auskunft vom Beamer bleibt die Liste leer statt zu stolpern.
    assert stand["kabel"] == {"auto_wecken": None, "geraete": [], "zeilen": []}


async def test_switching_cec_on_sets_listening_and_waking_and_leaves_auto_off_alone(dienst):
    dienst.einstellungen_setzen(EINST)
    dienst.pappe.global_ = {"hdmi_control_enabled": "0", "hdmi_control_auto_device_off_enabled": "0"}
    stand = await dienst.cec(einschalten=True)
    assert dienst.pappe.global_ == {
        "hdmi_control_enabled": "1",
        "hdmi_control_auto_wakeup_enabled": "1",
        # Dass der Beamer die PlayStation mit ausschaltet, hat niemand verlangt.
        "hdmi_control_auto_device_off_enabled": "0",
    }
    # Zurückgelesen, nicht angenommen.
    assert stand["stand"]["steuerung"] is True and stand["stand"]["einschalten"] is True
    assert "geht mit an" in stand["satz"]


async def test_switching_scenes_does_not_reload_a_display_that_is_already_showing(dienst):
    await hochgefahren(dienst)
    dienst.anzeigen = 1
    dienst.pappe.befehle.clear()
    await hochgefahren(dienst, "aquarium", bild="nacht")
    assert not any(b.startswith("am start") for b in dienst.pappe.befehle)
    assert dienst.pappe.bild() == ["film", "nacht"]


async def test_without_an_address_scenes_still_run_and_nothing_is_touched(hub):
    sicht = await hub.beamer.starten({"szene": "kamin"})
    assert sicht["eingerichtet"] is False
    assert sicht["zustand"]["aktiv"] is True
    assert hub.beamer._hochfahren_task is None


async def test_an_unknown_scene_shape_is_refused_with_a_sentence(dienst):
    with pytest.raises(HomePilotError):
        await dienst.starten({"szene": "Nicht Erlaubt!"})


# ── Regler ─────────────────────────────────────────────────────────────


async def test_a_slider_reaches_the_display_at_once(dienst):
    await hochgefahren(dienst, parameter={"flammen": 0.5})
    vorher = dienst.anzeige()["version"]
    stand = dienst.aendern({"parameter": {"flammen": 0.9}, "helligkeit": 0.6})
    assert stand["parameter"]["flammen"] == 0.9
    assert stand["helligkeit"] == 0.6
    assert stand["version"] > vorher


async def test_corners_are_kept_per_format(dienst):
    schief = [[0.1, 0.0], [1.0, 0.05], [0.95, 1.0], [0.0, 0.9]]
    dienst.ecken_setzen("fenster", schief)
    await hochgefahren(dienst, typ="fenster")
    assert dienst.anzeige()["ecken"] == schief
    await hochgefahren(dienst, typ="panorama")
    assert dienst.anzeige()["ecken"] == beamer.ECKEN_STANDARD


# ── Zurück auf Film ────────────────────────────────────────────────────


async def test_the_film_button_resets_the_picture_and_goes_home(dienst):
    await hochgefahren(dienst, bild="warm")
    dienst.pappe.befehle.clear()
    sicht = await dienst.zuruecksetzen("App")
    assert dienst.pappe.bild() == ["film"]
    assert dienst.pappe.befehle[-1] == "input keyevent KEYCODE_HOME"
    assert sicht["zustand"]["aktiv"] is False
    assert sicht["reset_offen"] is False


async def test_the_watchdog_resets_when_someone_leaves_with_the_remote(dienst):
    await hochgefahren(dienst, bild="warm")
    start = dienst._zustand["gestartet"]
    dienst.pappe.fokus = FOKUS_NETFLIX
    dienst.pappe.befehle.clear()
    await dienst.tick(start + 30)
    assert dienst._zustand["aktiv"] is True  # einmal ist noch kein Urteil
    await dienst.tick(start + 36)
    assert dienst._zustand["aktiv"] is False
    assert dienst.pappe.bild() == ["film"]
    # Wer zu Netflix gewechselt hat, wird nicht auf den Startbildschirm geworfen.
    assert "input keyevent KEYCODE_HOME" not in dienst.pappe.befehle


async def test_the_watchdog_keeps_quiet_while_the_display_is_in_front(dienst):
    await hochgefahren(dienst)
    start = dienst._zustand["gestartet"]
    for sekunde in (30, 36, 42, 48):
        await dienst.tick(start + sekunde)
    assert dienst._zustand["aktiv"] is True


async def test_the_watchdog_waits_while_the_browser_is_still_coming_up(dienst):
    await hochgefahren(dienst)
    start = dienst._zustand["gestartet"]
    dienst.pappe.fokus = "mCurrentFocus=Window{3 u0 com.google.android.tvlauncher/.MainActivity}"
    await dienst.tick(start + 5)
    await dienst.tick(start + 11)
    assert dienst._zustand["aktiv"] is True


async def test_a_brief_system_dialog_is_not_a_reason_to_reset(dienst):
    await hochgefahren(dienst)
    start = dienst._zustand["gestartet"]
    dienst.pappe.fokus = FOKUS_NETFLIX
    await dienst.tick(start + 30)
    dienst.pappe.fokus = FOKUS_ANZEIGE
    await dienst.tick(start + 36)
    dienst.pappe.fokus = FOKUS_NETFLIX
    await dienst.tick(start + 42)
    assert dienst._zustand["aktiv"] is True


async def test_without_a_named_browser_the_watchdog_stays_off(dienst):
    """Dann weiss niemand, welche App «die Anzeige» ist."""
    dienst.einstellungen_setzen({"browser": ""})
    await hochgefahren(dienst)
    start = dienst._zustand["gestartet"]
    dienst.pappe.fokus = FOKUS_NETFLIX
    await dienst.tick(start + 30)
    await dienst.tick(start + 36)
    assert dienst._zustand["aktiv"] is True


async def test_a_reset_that_cannot_reach_the_projector_is_caught_up_later(dienst):
    await hochgefahren(dienst, bild="warm")
    dienst.pappe.aus = True
    sicht = await dienst.zuruecksetzen("App")
    assert sicht["reset_offen"] is True
    assert sicht["geraet"]["lage"] == "fehler"
    dienst.pappe.aus = False
    dienst.pappe.befehle.clear()
    await dienst.tick(1_000_000.0)
    assert dienst.pappe.bild() == ["film"]
    assert dienst.sicht()["reset_offen"] is False


async def test_an_open_reset_survives_a_hub_restart(dienst, hub):
    await hochgefahren(dienst, bild="warm")
    dienst.pappe.aus = True
    await dienst.zuruecksetzen("App")
    neu = beamerdienst.Beamerdienst(hub)
    neu.restore()
    assert neu._reset_offen is True


async def test_a_projector_switched_off_mid_scene_ends_the_scene_and_owes_the_film_values(dienst):
    await hochgefahren(dienst, bild="warm")
    start = dienst._zustand["gestartet"]
    dienst.pappe.aus = True
    for n in range(beamerdienst.WACH_STUMM):
        await dienst.tick(start + 30 + n * 6)
    assert dienst._zustand["aktiv"] is False
    assert dienst.sicht()["reset_offen"] is True


async def test_starting_a_new_scene_clears_an_open_reset(dienst):
    dienst._reset_offen = True
    await hochgefahren(dienst)
    assert dienst.sicht()["reset_offen"] is False


# ── Sleep-Timer ────────────────────────────────────────────────────────


async def test_the_sleep_timer_fades_out_then_resets(dienst):
    await hochgefahren(dienst)
    stand = dienst.schlaf_setzen(30)
    bis = stand["schlaf"]["bis"]
    await dienst.tick(bis - 60)
    assert dienst._zustand["ausblenden"] is None
    await dienst.tick(bis - 10)
    assert dienst._zustand["ausblenden"] == {"von": bis - beamer.AUSBLENDEN_SEKUNDEN, "bis": bis}
    await dienst.tick(bis + 1)
    assert dienst._zustand["aktiv"] is False
    assert dienst.pappe.befehle[-1] == "input keyevent KEYCODE_HOME"


async def test_the_sleep_timer_can_put_the_projector_to_standby(dienst):
    dienst.einstellungen_setzen({"schlaf_standby": True})
    await hochgefahren(dienst)
    bis = dienst.schlaf_setzen(15)["schlaf"]["bis"]
    await dienst.tick(bis + 1)
    assert dienst.pappe.befehle[-1] == "input keyevent KEYCODE_SLEEP"


async def test_the_sleep_timer_survives_a_scene_change_and_can_be_cancelled(dienst):
    await hochgefahren(dienst)
    dienst.schlaf_setzen(60)
    await hochgefahren(dienst, "aquarium")
    assert dienst._zustand["schlaf"]["minuten"] == 60
    assert dienst.schlaf_setzen(None)["schlaf"] is None


async def test_the_sleep_timer_needs_a_running_scene(dienst):
    with pytest.raises(HomePilotError, match="laufende Szene"):
        dienst.schlaf_setzen(30)


# ── Licht ──────────────────────────────────────────────────────────────


@pytest.fixture
async def mit_lampe(dienst, hub, monkeypatch):
    await hub.registry.add(
        Entity(
            id="hue.stehlampe", kind=EntityKind.LIGHT, name="Stehlampe", integration="hue",
            state={"state": "on", "brightness": 80, "color": "#ffffff"},
            commands=["turn_on", "turn_off", "set_brightness", "set_color"],
        )
    )
    befehle: list[tuple[str, str, dict]] = []

    async def dispatch(entity_id, command, data=None):
        befehle.append((entity_id, command, data or {}))

    monkeypatch.setattr(hub.integrations, "dispatch_command", dispatch)
    dienst.einstellungen_setzen({"licht_sync": True, "lichter": ["hue.stehlampe"]})
    dienst.licht = befehle
    return dienst


async def test_the_room_light_follows_the_scene_and_returns_afterwards(mit_lampe):
    d = mit_lampe
    await hochgefahren(d, licht={"farbe": "#ff8a3d", "helligkeit": 35})
    assert ("hue.stehlampe", "set_color", {"color": "#ff8a3d"}) in d.licht
    assert ("hue.stehlampe", "set_brightness", {"brightness": 35}) in d.licht
    d.licht.clear()
    await d.zuruecksetzen("App")
    assert d.licht == [
        ("hue.stehlampe", "set_color", {"color": "#ffffff"}),
        ("hue.stehlampe", "set_brightness", {"brightness": 80}),
    ]


async def test_switching_scenes_remembers_the_light_from_before_the_first_one(mit_lampe):
    d = mit_lampe
    await hochgefahren(d, licht={"farbe": "#ff8a3d", "helligkeit": 35})
    await hochgefahren(d, "aquarium", licht={"farbe": "#2a6cff", "helligkeit": 20})
    assert d._licht_vorher["hue.stehlampe"]["color"] == "#ffffff"


async def test_with_light_sync_off_no_lamp_is_touched(mit_lampe):
    d = mit_lampe
    d.einstellungen_setzen({"licht_sync": False})
    await hochgefahren(d, licht={"farbe": "#ff8a3d", "helligkeit": 35})
    assert d.licht == []


# «Ich habe dies aktiviert, aber die Leuchten gehen nicht an.»


async def umstellen(dienst, **neu):
    """Wie die Route: speichern, dann sofort nachziehen."""
    vorher = dienst.einstellungen()
    dienst.einstellungen_setzen(neu)
    await dienst.licht_nachziehen(vorher)


async def test_switching_the_light_sync_on_while_a_scene_runs_colours_the_lamp_at_once(mit_lampe):
    """Vorher wirkte der Schalter erst beim nächsten Start einer Szene."""
    d = mit_lampe
    d.einstellungen_setzen({"licht_sync": False})
    await hochgefahren(d, "aquarium", licht={"farbe": "#2a6cff", "helligkeit": 20})
    assert d.licht == []
    await umstellen(d, licht_sync=True)
    assert d.licht == [
        ("hue.stehlampe", "set_color", {"color": "#2a6cff"}),
        ("hue.stehlampe", "set_brightness", {"brightness": 20}),
    ]
    assert d.sicht()["licht_text"] == ""


async def test_a_lamp_ticked_while_a_scene_runs_joins_and_an_unticked_one_goes_back(mit_lampe, hub):
    d = mit_lampe
    await hub.registry.add(Entity(
        id="hue.ambilight", kind=EntityKind.LIGHT, name="Büro Ambilight", integration="hue",
        state={"state": "off"}, commands=["turn_on", "turn_off", "set_brightness", "set_color"],
    ))
    await hochgefahren(d, "aquarium", licht={"farbe": "#2a6cff", "helligkeit": 20})
    d.licht.clear()
    await umstellen(d, lichter=["hue.stehlampe", "hue.ambilight"])
    assert ("hue.ambilight", "set_color", {"color": "#2a6cff"}) in d.licht
    d.licht.clear()
    # Abgewählt: zurück auf den Stand von vorher - die Lampe war aus.
    await umstellen(d, lichter=["hue.stehlampe"])
    assert d.licht[0] == ("hue.ambilight", "turn_off", {})
    # Und beim Reset wird sie nicht ein zweites Mal angefasst.
    d.licht.clear()
    await d.zuruecksetzen("App")
    assert not any(kennung == "hue.ambilight" for kennung, _, _ in d.licht)


async def test_without_a_running_scene_the_switch_touches_no_lamp_but_says_when_it_will(mit_lampe):
    d = mit_lampe
    await umstellen(d, licht_sync=True)
    assert d.licht == []
    assert d.sicht()["licht_text"] == "Die Lampen folgen, sobald eine Szene läuft."


async def test_a_lamp_that_does_not_follow_is_named_in_the_app_not_only_in_the_log(mit_lampe, hub, monkeypatch):
    d = mit_lampe

    async def kaputt(entity_id, command, data=None):
        raise HomePilotError("Die Bridge antwortet nicht")

    monkeypatch.setattr(hub.integrations, "dispatch_command", kaputt)
    await hochgefahren(d, "aquarium", licht={"farbe": "#2a6cff", "helligkeit": 20})
    assert d.sicht()["licht_text"] == "«Stehlampe» liess sich nicht färben: Die Bridge antwortet nicht"
    # Eine Lampe, die gerade vom Strom ist, wird ebenso beim Namen genannt.
    await hub.registry.update_state("hue.stehlampe", {}, available=False)
    await hochgefahren(d, "kamin", licht={"farbe": "#ff8a3d", "helligkeit": 35})
    assert d.sicht()["licht_text"] == "«Stehlampe» ist nicht erreichbar."


async def test_a_sync_box_in_the_lamps_room_is_stopped_before_the_lamps_are_coloured(mit_lampe, hub):
    """Das Ambilight im Büro gehörte der Sync Box - sie färbte es nach einem schwarzen Bild."""
    d = mit_lampe
    await hub.registry.set_room("hue.stehlampe", "Büro")
    for kennung, zimmer in (("hue_sync.buero", "Büro"), ("hue_sync.stube", "Wohnzimmer")):
        await hub.registry.add(Entity(
            id=kennung, kind=EntityKind.SWITCH, name=f"Sync {zimmer}", integration="hue_sync",
            state={"state": "on"}, commands=["turn_on", "turn_off"],
        ))
        await hub.registry.set_room(kennung, zimmer)
    await hochgefahren(d, "aquarium", licht={"farbe": "#2a6cff", "helligkeit": 20})
    # Zuerst die Box im selben Zimmer, dann die Farbe - und die Box im Wohnzimmer gar nicht.
    assert d.licht[0] == ("hue_sync.buero", "turn_off", {})
    assert d.licht[1] == ("hue.stehlampe", "set_color", {"color": "#2a6cff"})
    assert not any(kennung == "hue_sync.stube" for kennung, _, _ in d.licht)
    assert "Lichtspiel von «Sync Büro» lief" in d.sicht()["licht_text"]


async def test_a_scene_without_a_room_colour_says_so(mit_lampe):
    d = mit_lampe
    await hochgefahren(d, "kamin")
    assert "hat keine Raumfarbe" in d.sicht()["licht_text"]


# ── Einstellungen, eigene Szenen, Medien ───────────────────────────────


async def test_changing_one_setting_keeps_the_rest(dienst):
    dienst.einstellungen_setzen({"port": 5556})
    einst = dienst.einstellungen()
    assert einst["port"] == 5556
    assert einst["host"] == "192.168.1.80"
    assert einst["profile"]["warm"] == ["settings put system bild warm"]


async def test_a_bad_address_is_refused_instead_of_silently_dropped(dienst):
    with pytest.raises(HomePilotError, match="keine Adresse"):
        dienst.einstellungen_setzen({"host": "das ist keine"})
    with pytest.raises(HomePilotError, match="MAC"):
        dienst.einstellungen_setzen({"mac": "falsch"})


async def test_the_display_key_stays_the_same_and_opens_nothing_else(dienst):
    schluessel = dienst.schluessel()
    assert dienst.schluessel() == schluessel
    assert dienst.schluessel_passt(schluessel) is True
    assert dienst.schluessel_passt("geraten") is False
    assert dienst.schluessel_passt(None) is False


async def test_custom_scenes_can_be_saved_changed_and_removed(dienst):
    szene = dienst.eigene_setzen({"name": "Strand", "partikel": "blasen"})
    assert szene["id"]
    dienst.eigene_setzen({**szene, "name": "Strand am Abend"})
    assert [s["name"] for s in dienst.eigene()] == ["Strand am Abend"]
    assert dienst.eigene_entfernen(szene["id"]) is True
    assert dienst.eigene() == []


async def test_media_are_stored_next_to_the_data_file_under_safe_names(dienst, hub, tmp_path, monkeypatch):
    monkeypatch.setattr(hub.config, "data_file", str(tmp_path / "data.json"))
    abgelegt = dienst.medium_speichern(b"\x89PNG....", "image/png", "../../Böser Name.png")
    assert abgelegt["datei"].startswith("b-ser-name-") and abgelegt["datei"].endswith(".png")
    assert dienst.medium_pfad(abgelegt["datei"]).read_bytes() == b"\x89PNG...."
    assert dienst.medium_pfad("../data.json") is None
    assert [m["datei"] for m in dienst.medien()] == [abgelegt["datei"]]
    assert dienst.medium_entfernen(abgelegt["datei"]) is True
    with pytest.raises(HomePilotError, match="Möglich sind"):
        dienst.medium_speichern(b"x", "application/zip", "a.zip")
    with pytest.raises(HomePilotError, match="leer"):
        dienst.medium_speichern(b"", "image/png", "a.png")


async def test_the_key_of_a_picture_setting_is_found_by_comparing_before_and_after(dienst):
    """Wie ein XGIMI sein Bild über ADB entgegennimmt, steht nirgends -
    der Vergleich findet den Schlüssel am eigenen Gerät."""
    listen = {"system": "screen_brightness=120\nfoo=1\n", "secure": "a=1\n", "global": "b=2\n"}

    async def shell(befehl):
        return listen[befehl.rsplit(" ", 1)[1]]

    dienst.pappe.shell = shell
    with pytest.raises(HomePilotError, match="Stand merken"):
        await dienst.diagnose_vergleich()
    assert (await dienst.diagnose_merken())["zeilen"] == 4
    listen["system"] = "screen_brightness=60\nfoo=1\n"
    assert await dienst.diagnose_vergleich() == [{
        "bereich": "system", "schluessel": "screen_brightness", "alt": "120", "neu": "60",
        "befehl_alt": "settings put system screen_brightness 120",
        "befehl_neu": "settings put system screen_brightness 60",
    }]


# ── Echte Aufnahmen ────────────────────────────────────────────────────


@pytest.fixture
async def ablage(dienst, hub, tmp_path, monkeypatch):
    """Der Dienst mit einem Medienordner - und einem Netz aus Pappe."""
    monkeypatch.setattr(hub.config, "data_file", str(tmp_path / "data.json"))
    dienst.geholt = []

    async def holen(adresse, ordner, fortschritt):
        dienst.geholt.append(adresse)
        fortschritt(5, 10)
        if "kaputt" in adresse:
            raise HomePilotError("Unter der Adresse liegt keine Video- oder Bilddatei.")
        fortschritt(10, 10)
        (ordner / "kamin-ab12cd.mp4").write_bytes(b"0123456789")
        return "kamin-ab12cd.mp4"

    dienst._holen = holen
    return dienst


async def test_footage_is_fetched_in_the_background_and_shows_up_as_a_file(ablage):
    stand = await ablage.medium_laden("https://videos.example.org/kamin.mp4")
    assert stand["laeuft"] is True
    await ablage._lade_task
    laden = ablage.sicht()["laden"]
    assert laden == {
        "laeuft": False, "adresse": "https://videos.example.org/kamin.mp4",
        "bytes": 10, "gesamt": 10, "fehler": "", "datei": "kamin-ab12cd.mp4", "phase": "",
    }
    assert [m["datei"] for m in ablage.medien()] == ["kamin-ab12cd.mp4"]


async def test_a_failed_download_says_why_instead_of_staying_busy(ablage):
    await ablage.medium_laden("https://videos.example.org/kaputt")
    await ablage._lade_task
    laden = ablage.sicht()["laden"]
    assert laden["laeuft"] is False
    assert "keine Video- oder Bilddatei" in laden["fehler"]
    # Und der nächste Versuch ist nicht gesperrt.
    await ablage.medium_laden("https://videos.example.org/kamin.mp4")
    await ablage._lade_task
    assert ablage.sicht()["laden"]["datei"] == "kamin-ab12cd.mp4"


async def test_a_youtube_address_is_fetched_with_the_downloader_and_only_its_first_minutes(ablage):
    rufe = []

    def youtube_holen(adresse, ordner, minuten, fortschritt, abbruch):
        rufe.append((adresse, minuten, abbruch.is_set()))
        (ordner / "schlossfenster-ab12cd.mp4").write_bytes(b"video")
        return "schlossfenster-ab12cd.mp4"

    ablage._youtube_holen = youtube_holen
    stand = await ablage.medium_laden("https://www.youtube.com/watch?v=_7bhJYTi5e0&t=30s", minuten=5)
    assert stand["phase"] == "Holt die ersten 5 Minuten von YouTube …"
    await ablage._lade_task
    # Die kurze Form der Adresse, die gewünschten Minuten - und nicht über den Dateiweg.
    assert rufe == [("https://youtu.be/_7bhJYTi5e0", 5, False)]
    assert ablage.geholt == []
    assert ablage.sicht()["laden"]["datei"] == "schlossfenster-ab12cd.mp4"
    # Ohne Angabe zehn Minuten, und nie mehr als eine Stunde.
    await ablage.medium_laden("https://youtu.be/_7bhJYTi5e0")
    await ablage._lade_task
    await ablage.medium_laden("https://youtu.be/_7bhJYTi5e0", minuten=600)
    await ablage._lade_task
    assert [r[1] for r in rufe] == [5, 10, 60]


async def test_a_refused_youtube_download_says_why_and_cancelling_tells_the_thread(ablage):
    def absage(adresse, ordner, minuten, fortschritt, abbruch):
        raise HomePilotError("YouTube verlangt von diesem Anschluss gerade eine Anmeldung.")

    ablage._youtube_holen = absage
    await ablage.medium_laden("https://youtu.be/_7bhJYTi5e0")
    await ablage._lade_task
    assert "Anmeldung" in ablage.sicht()["laden"]["fehler"]

    import threading

    gesehen: list[threading.Event] = []
    weiter = threading.Event()

    def langsam(adresse, ordner, minuten, fortschritt, abbruch):
        gesehen.append(abbruch)
        weiter.wait(5)
        return "nie.mp4"

    ablage._youtube_holen = langsam
    await ablage.medium_laden("https://youtu.be/_7bhJYTi5e0")
    for _ in range(100):
        if gesehen:
            break
        await asyncio.sleep(0.01)
    assert await ablage.laden_abbrechen() is True
    # Der Thread läuft weiter, bis er selbst nachsieht - das Zeichen steht.
    assert gesehen[0].is_set()
    weiter.set()
    assert ablage.sicht()["laden"]["laeuft"] is False


async def test_a_page_address_is_refused_before_anything_is_fetched(ablage):
    with pytest.raises(HomePilotError, match="Seite, keine Videodatei"):
        await ablage.medium_laden("https://vimeo.com/123456")
    assert ablage.geholt == []


async def test_only_one_download_runs_at_a_time_and_it_can_be_cancelled(ablage):
    warten = asyncio.Event()

    async def langsam(adresse, ordner, fortschritt):
        await warten.wait()
        return "nie.mp4"

    ablage._holen = langsam
    await ablage.medium_laden("https://videos.example.org/gross.mp4")
    with pytest.raises(HomePilotError, match="lädt schon"):
        await ablage.medium_laden("https://videos.example.org/zweite.mp4")
    assert await ablage.laden_abbrechen() is True
    assert ablage.sicht()["laden"]["laeuft"] is False
    assert await ablage.laden_abbrechen() is False


async def test_a_scene_gets_footage_and_loses_it_when_the_file_is_deleted(ablage):
    await ablage.medium_laden("https://videos.example.org/kamin.mp4")
    await ablage._lade_task
    assert ablage.aufnahme_setzen("kamin", {"wert": "medien:kamin-ab12cd.mp4", "ton": True}) == {
        "kamin": {"wert": "medien:kamin-ab12cd.mp4", "ton": True}
    }
    with pytest.raises(HomePilotError, match="gibt es nicht mehr"):
        ablage.aufnahme_setzen("aquarium", {"wert": "medien:fehlt.mp4"})
    with pytest.raises(HomePilotError, match="geladene Datei oder eine Adresse"):
        ablage.aufnahme_setzen("aquarium", {"wert": "irgendwas"})
    # Die übrigen Einstellungen bleiben, wie sie waren.
    assert ablage.einstellungen()["host"] == "192.168.1.80"
    assert ablage.medium_entfernen("kamin-ab12cd.mp4") is True
    assert ablage.einstellungen()["aufnahmen"] == {}


async def test_footage_can_be_taken_from_a_scene_again(ablage):
    ablage.aufnahme_setzen("polarlicht", {"wert": "https://videos.example.org/nordlicht.webm"})
    assert "polarlicht" in ablage.einstellungen()["aufnahmen"]
    assert ablage.aufnahme_setzen("polarlicht", None) == {}


async def test_the_real_download_writes_the_file_and_refuses_a_web_page(dienst, tmp_path):
    """Der echte Weg, gegen einen Server auf diesem Rechner."""
    from aiohttp import web

    async def video(request):
        return web.Response(body=b"V" * 700_000, content_type="video/mp4")

    async def seite(request):
        return web.Response(text="<html>kein Video</html>", content_type="text/html")

    app = web.Application()
    app.router.add_get("/Kamin Feuer.mp4", video)
    app.router.add_get("/seite.mp4", seite)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    schritte: list[tuple[int, int]] = []
    try:
        datei = await dienst._http_holen(
            f"http://127.0.0.1:{port}/Kamin%20Feuer.mp4", tmp_path, lambda a, b: schritte.append((a, b))
        )
        assert datei.startswith("kamin-20feuer-") and datei.endswith(".mp4")
        assert (tmp_path / datei).read_bytes() == b"V" * 700_000
        assert schritte[-1] == (700_000, 700_000) and len(schritte) > 1
        with pytest.raises(HomePilotError, match="keine Video- oder Bilddatei"):
            await dienst._http_holen(f"http://127.0.0.1:{port}/seite.mp4", tmp_path, lambda a, b: None)
        with pytest.raises(HomePilotError, match="liegt nichts"):
            await dienst._http_holen(f"http://127.0.0.1:{port}/fehlt.mp4", tmp_path, lambda a, b: None)
        # Nichts Halbes bleibt liegen.
        assert sorted(p.name for p in tmp_path.iterdir()) == [datei]
    finally:
        await runner.cleanup()


async def test_the_display_reports_a_video_it_cannot_play_and_a_new_start_forgets_it(dienst):
    await hochgefahren(dienst)
    dienst.anzeige_meldet({"film": "Der Browser kann dieses Video nicht abspielen."})
    assert dienst.sicht()["anzeige_fehler"] == "Der Browser kann dieses Video nicht abspielen."
    # Ein Lebenszeichen ändert daran nichts.
    dienst.anzeige_meldet({"ping": 1})
    assert dienst.sicht()["anzeige_fehler"] != ""
    # Läuft es doch, oder startet jemand neu, ist die Meldung weg.
    dienst.anzeige_meldet({"film": ""})
    assert dienst.sicht()["anzeige_fehler"] == ""
    dienst.anzeige_meldet({"film": "kaputt"})
    await hochgefahren(dienst, szene="aquarium")
    assert dienst.sicht()["anzeige_fehler"] == ""


async def test_an_edited_scene_keeps_its_place_and_its_id(dienst):
    erste = dienst.eigene_setzen({"name": "Strand", "hintergrund": {"art": "szene", "wert": "aquarium"}})
    zweite = dienst.eigene_setzen({"name": "Wald", "hintergrund": {"art": "szene", "wert": "regenwald"}})
    geaendert = dienst.eigene_setzen(
        {"id": erste["id"], "name": "Strand am Abend", "hintergrund": {"art": "video", "wert": "medien:strand-ab12cd.mp4"}}
    )
    assert geaendert["id"] == erste["id"]
    assert [(s["id"], s["name"]) for s in dienst.eigene()] == [
        (erste["id"], "Strand am Abend"), (zweite["id"], "Wald"),
    ]
    assert dienst.eigene()[0]["hintergrund"]["wert"] == "medien:strand-ab12cd.mp4"


async def test_the_display_s_figures_reach_the_app_without_waking_the_wall(dienst):
    version = dienst.sicht()["zustand"]["version"]
    dienst.anzeigen = 1
    dienst.anzeige_meldet({"stand": {"breit": 1920, "hoch": 1080, "film": {"art": "youtube", "guete": "large", "stockt": 4}}})
    sicht = dienst.sicht()
    assert sicht["anzeige_stand"]["film"]["guete"] == "large"
    assert sicht["anzeige_stand"]["film"]["stockt"] == 4
    # Die Zahlen kommen alle paar Sekunden - sie dürfen nicht jedes Mal
    # den ganzen Zustand an die Wand zurückschicken.
    assert sicht["zustand"]["version"] == version
    # Ohne verbundene Anzeige sind es Zahlen von gestern.
    dienst.anzeigen = 0
    assert dienst.sicht()["anzeige_stand"] is None


# ── «Einschalten» an der Kachel des Beamers (Punkt 768) ─────────────────


async def test_switching_the_projector_tile_on_calls_the_bluetooth_waker(mit_konsole, hub):
    """Gemeldet: «Beamer Büro: Fernseher nicht erreichbar – ist er am Strom
    und im selben Netz?», am Beamer im Standby. Die Kachel gehört der
    Android-TV-Integration, und die erreicht ein ausgeschaltetes Gerät
    nicht; der Wecker schon."""
    from homepilot.integrations.androidtv import AndroidTvIntegration

    dienst = mit_konsole
    dienst.pappe.aus = True
    tv = AndroidTvIntegration(hub, {})
    tv._geraete["androidtv.192_168_1_80"] = {"host": "192.168.1.80"}
    kachel = Entity(
        id="androidtv.192_168_1_80", kind=EntityKind.MEDIA_PLAYER, name="Beamer Büro",
        integration="androidtv", state={"state": "off"}, commands=["turn_on"],
    )
    await tv.handle_command(kachel, "turn_on", {})
    await asyncio.sleep(0.02)
    assert dienst.gerufen and set(dienst.gerufen) == {WECKER}
    dienst.pappe.aus = False
    await dienst._weck_task
    assert dienst.sicht()["weck_zuletzt"]["text"].startswith("«Beamer Büro» sollte angehen - der Beamer ist geweckt.")
    # Nennt der Beamer keinen HDMI-Eingang, bleibt die Taste «HDMI 1» -
    # und der Satz sagt, dass es nur ein Versuch war.
    assert dienst.pappe.befehle[-1] == "input keyevent 243"
    assert dienst.sicht()["weck_zuletzt"]["text"].endswith("versucht ist die Taste «HDMI 1».")


async def test_after_waking_the_hub_asks_the_projector_for_its_hdmi_input(mit_konsole, hub):
    """Gemeldet: «Es wechselt immer noch nicht auf die PlayStation.» Die
    Taste «HDMI 1» nahm der Halo+ nicht; welcher Eingang es ist, weiss
    nur er selbst."""
    dienst = mit_konsole
    dienst.pappe.eingaenge = (
        "  com.google.android.videos/.tv.TvInputService: {info: TvInputInfo{id=x}, state: 0}\n"
        "  com.mediatek.tvinput/.hdmi.HDMIInputService/HW5: {info: TvInputInfo{"
        "id=com.mediatek.tvinput/.hdmi.HDMIInputService/HW5}, state: 0}\n"
    )
    assert dienst.wecken_fuer("192.168.1.80", "«Beamer» sollte angehen") is True
    await dienst._weck_task
    assert dienst.pappe.befehle[-1] == (
        "am start -a android.intent.action.VIEW -d content://android.media.tv/passthrough/"
        "com.mediatek.tvinput%2F.hdmi.HDMIInputService%2FHW5 -f 0x10000000"
    )
    assert dienst.sicht()["weck_zuletzt"]["text"].endswith("Auf HDMI gestellt (HW5).")


async def test_the_tile_sends_the_wake_signal_before_it_looks_for_the_projector(mit_konsole, hub):
    """Gemeldet: «Es dauert ca. 30 Sekunden, bis der Beamer eingeschaltet
    ist.» Das Nachsehen über ADB lief am ausgeschalteten Beamer ins Leere,
    und erst danach ging das Signal hinaus."""
    dienst = mit_konsole
    dienst.pappe.aus = True
    reihenfolge: list[str] = []

    async def wecker(adresse: str) -> None:
        reihenfolge.append("signal")

    async def erreichbar() -> bool:
        reihenfolge.append("nachsehen")
        return True

    dienst._wecker_rufen = wecker
    dienst._erreichbar = erreichbar
    dienst.pappe.aus = False
    assert dienst.wecken_fuer("192.168.1.80", "«Beamer» sollte angehen") is True
    await dienst._weck_task
    assert reihenfolge[:2] == ["signal", "nachsehen"]


async def test_a_projector_that_dropped_off_the_network_is_woken_despite_an_open_line(mit_konsole, hub):
    """Gemeldet: «Wenn der Beamer eine Zeit lang auf Standby ist, schaltet
    er sich nicht mehr ein, wenn ich die Szene drücke.» Die Kachel hielt
    ihre Leitung für offen und drückte nur die Power-Taste ins Leere."""
    dienst = mit_konsole
    signale: list[str] = []

    async def wecker(adresse: str) -> None:
        signale.append(adresse)

    async def weg(einst) -> bool:
        return False

    dienst._wecker_rufen = wecker
    dienst._im_netz = weg
    assert dienst.wecken_fuer("192.168.1.80", "«Beamer» sollte angehen", sicher=False) is True
    await dienst._weck_task
    assert len(signale) >= 1


async def test_a_running_projector_never_gets_the_wake_signal_on_a_mere_suspicion(mit_konsole, hub):
    """Das Wecksignal ist der Ein-Knopf der Fernbedienung: An einem
    laufenden Beamer schaltete es ihn aus."""
    dienst = mit_konsole
    signale: list[str] = []

    async def wecker(adresse: str) -> None:
        signale.append(adresse)

    async def da(einst) -> bool:
        return True

    dienst._wecker_rufen = wecker
    dienst._im_netz = da
    assert dienst.wecken_fuer("192.168.1.80", "«Beamer» sollte angehen", sicher=False) is True
    await dienst._weck_task
    assert signale == []


async def test_an_empty_list_switches_the_input_change_off(mit_konsole, hub):
    dienst = mit_konsole
    dienst.einstellungen_setzen({**dienst.einstellungen(), "nach_wecken": []})
    assert dienst.wecken_fuer("192.168.1.80", "«Beamer» sollte angehen") is True
    await dienst._weck_task
    assert "input keyevent 243" not in dienst.pappe.befehle
    assert "dumpsys tv_input" not in dienst.pappe.befehle


async def test_without_a_waker_the_projector_tile_says_what_is_missing(dienst, hub):
    from homepilot.integrations.androidtv import NICHT_ERREICHBAR, AndroidTvIntegration

    tv = AndroidTvIntegration(hub, {})
    tv._geraete["androidtv.192_168_1_80"] = {"host": "192.168.1.80"}
    tv._geraete["androidtv.192_168_1_81"] = {"host": "192.168.1.81"}

    def kachel(host: str) -> Entity:
        return Entity(
            id=f"androidtv.{host.replace('.', '_')}", kind=EntityKind.MEDIA_PLAYER, name="Gerät",
            integration="androidtv", state={"state": "off"}, commands=["turn_on"],
        )

    with pytest.raises(ConnectionError) as ohne:
        await tv.handle_command(kachel("192.168.1.80"), "turn_on", {})
    assert str(ohne.value) == beamer.OHNE_WECKER
    # Ein gewöhnlicher Fernseher bleibt bei seiner Absage - für ihn gibt
    # es keinen Wecker.
    with pytest.raises(ConnectionError) as fernseher:
        await tv.handle_command(kachel("192.168.1.81"), "turn_on", {})
    assert str(fernseher.value) == NICHT_ERREICHBAR


async def test_the_tile_has_the_service_knock_even_when_its_own_line_looks_open(hub, monkeypatch):
    """Fällt der Beamer im Standby vom WLAN, schliesst niemand die
    Leitung der Fernbedienung - sie sieht offen aus, und die Power-Taste
    verschwindet. Die Kachel fragt darum bei jedem «ein» den Dienst."""
    from homepilot.integrations.androidtv import AndroidTvIntegration

    gefragt: list[tuple[str, bool]] = []

    def wecken_fuer(host: str, anlass: str, sicher: bool = True) -> bool:
        gefragt.append((host, sicher))
        return True

    class Remote:
        is_on = False

    monkeypatch.setattr(hub.beamer, "wecken_fuer", wecken_fuer)
    tv = AndroidTvIntegration(hub, {})
    tv._geraete["androidtv.192_168_1_80"] = {"host": "192.168.1.80"}
    tv._remotes["androidtv.192_168_1_80"] = Remote()
    tasten: list[str] = []
    tv._taste = lambda entity_id, remote, name: tasten.append(name)
    kachel = Entity(
        id="androidtv.192_168_1_80", kind=EntityKind.MEDIA_PLAYER, name="Beamer",
        integration="androidtv", state={"state": "off"}, commands=["turn_on"],
    )
    await tv.handle_command(kachel, "turn_on", {})
    assert gefragt == [("192.168.1.80", False)]
    # Die Taste geht trotzdem hinaus: Ein Beamer, der nur döst und noch
    # im Netz ist, hört auf sie.
    assert tasten == ["KEYCODE_POWER"]


async def test_an_xgimi_without_a_tv_app_gets_its_own_hdmi_player_called_by_name(mit_konsole, hub):
    """Aus dem Haus: «unable to resolve Intent» auf den üblichen Aufruf -
    der Halo+ zeigt HDMI über seine eigene App, und nur mit der Adresse
    des Eingangs kam das Bild."""
    dienst = mit_konsole
    dienst.pappe.ohne_fernseh_app = True
    dienst.pappe.eingaenge = (
        "  com.xgimi.tvinput/.inputservice.Hdmi1TvInputService/HW1: {info: TvInputInfo{"
        "id=com.xgimi.tvinput/.inputservice.Hdmi1TvInputService/HW1}, state: 0}\n"
    )
    assert dienst.wecken_fuer("192.168.1.80", "«Beamer» sollte angehen") is True
    await dienst._weck_task
    assert dienst.pappe.befehle[-1] == (
        "am start -a com.xgimi.action.hdmiPlayer -n com.xgimi.xhplayer/.InputActivity -d content://android.media.tv/"
        "passthrough/com.xgimi.tvinput%2F.inputservice.Hdmi1TvInputService%2FHW1 -f 0x10000000"
    )
    assert dienst.sicht()["weck_zuletzt"]["text"].endswith("Auf HDMI gestellt (HW1).")


# ── «Aus» über ADB, wenn die Fernbedienung nicht mehr kann (Punkt 795) ──


class ZugeFernbedienung:
    """Wie ein Beamer, der seine Fernbedienungsleitung hat fallen lassen.

    Das Objekt gibt es noch, ihr Protokoll nicht mehr - dann verschwindet
    jede Taste lautlos, und die Kachel sagt «nicht erreichbar».
    """

    is_on = True
    _remote_message_protocol = None


def _beamer_kachel(host: str = "192.168.1.80") -> Entity:
    return Entity(
        id=f"androidtv.{host.replace('.', '_')}", kind=EntityKind.MEDIA_PLAYER, name="Beamer Büro",
        integration="androidtv", state={"state": "on"}, commands=["turn_on", "turn_off"],
    )


def _fernseher_integration(hub, *hosts: str):
    from homepilot.integrations.androidtv import AndroidTvIntegration

    tv = AndroidTvIntegration(hub, {})
    for host in hosts:
        eid = f"androidtv.{host.replace('.', '_')}"
        tv._geraete[eid] = {"host": host}
        tv._remotes[eid] = ZugeFernbedienung()
    return tv


async def test_a_projector_whose_remote_line_is_closed_is_still_put_to_standby_over_adb(dienst, hub):
    """Gemeldet: Der zweite Druck auf «PS zocken» schaltete die Konsole aus,
    am Beamer stand «Fernseher nicht erreichbar» - und er lief weiter."""
    tv = _fernseher_integration(hub, "192.168.1.80")
    await tv.handle_command(_beamer_kachel(), "turn_off", {})
    assert dienst.pappe.befehle == ["input keyevent KEYCODE_SLEEP"]


async def test_a_projector_without_any_remote_line_is_also_put_to_standby_over_adb(dienst, hub):
    tv = _fernseher_integration(hub, "192.168.1.80")
    tv._remotes.clear()
    await tv.handle_command(_beamer_kachel(), "turn_off", {})
    assert dienst.pappe.befehle == ["input keyevent KEYCODE_SLEEP"]


async def test_an_ordinary_tv_with_a_closed_line_keeps_its_refusal_and_gets_no_adb_command(dienst, hub):
    from homepilot.integrations.androidtv import NICHT_ERREICHBAR

    tv = _fernseher_integration(hub, "192.168.1.80", "192.168.1.81")
    with pytest.raises(ConnectionError) as absage:
        await tv.handle_command(_beamer_kachel("192.168.1.81"), "turn_off", {})
    assert str(absage.value) == NICHT_ERREICHBAR
    assert dienst.pappe.befehle == []


async def test_a_projector_that_adb_cannot_reach_either_counts_as_off_instead_of_stopping_the_scene(dienst, hub):
    """Im Standby ist ein XGIMI vom Netz: Auch ADB erreicht ihn dann nicht,
    und «mach ihn aus» ist ein erfüllter Wunsch."""
    dienst.pappe.aus = True
    tv = _fernseher_integration(hub, "192.168.1.80")
    await tv.handle_command(_beamer_kachel(), "turn_off", {})
    assert dienst.pappe.befehle == []


class ConnectionClosed(Exception):
    """Heisst wie die Ausnahme der Bibliothek: Die Integration erkennt sie am Namen."""


class OffeneLeitungDieEinreisst:
    """Die Leitung sieht offen aus, die Taste scheitert trotzdem."""

    class _Transport:
        @staticmethod
        def is_closing() -> bool:
            return False

    class _Protokoll:
        transport = None

    def __init__(self, is_on: bool) -> None:
        self.is_on = is_on
        self._remote_message_protocol = self._Protokoll()
        self._remote_message_protocol.transport = self._Transport()

    def send_key_command(self, key: str) -> None:
        raise ConnectionClosed("Called send_key_command after disconnect")


async def test_a_key_that_fails_on_an_open_looking_line_is_also_caught_up_over_adb(dienst, hub):
    tv = _fernseher_integration(hub, "192.168.1.80")
    tv._remotes["androidtv.192_168_1_80"] = OffeneLeitungDieEinreisst(is_on=True)
    await tv.handle_command(_beamer_kachel(), "turn_off", {})
    assert dienst.pappe.befehle == ["input keyevent KEYCODE_SLEEP"]


async def test_switching_a_projector_on_never_sends_standby_even_when_the_key_fails(dienst, hub):
    """Der zweite Weg gilt nur dem Ausschalten: Wer «ein» will, bekommt
    seine Absage, aber nie einen Befehl in die falsche Richtung."""
    tv = _fernseher_integration(hub, "192.168.1.80")
    tv._remotes["androidtv.192_168_1_80"] = OffeneLeitungDieEinreisst(is_on=False)
    with pytest.raises(ConnectionError):
        await tv.handle_command(_beamer_kachel(), "turn_on", {})
    assert "input keyevent KEYCODE_SLEEP" not in dienst.pappe.befehle


async def test_the_standby_waits_only_a_short_while_for_a_silent_projector(dienst, monkeypatch):
    async def stumm(befehl: str) -> str:
        await asyncio.sleep(30)
        return ""

    monkeypatch.setattr(dienst.pappe, "shell", stumm)
    monkeypatch.setattr(beamerdienst, "STANDBY_FRIST", 0.05)
    assert await dienst.standby_fuer("192.168.1.80", "«Beamer» sollte ausgehen") is False


async def test_the_standby_question_is_not_answered_for_other_devices_or_without_an_address(dienst, hub):
    assert await dienst.standby_fuer("192.168.1.99", "«Fernseher» sollte ausgehen") is None
    assert await dienst.standby_fuer("", "«Fernseher» sollte ausgehen") is None
    dienst.einstellungen_setzen({"host": ""})
    assert await dienst.standby_fuer("192.168.1.80", "«Beamer» sollte ausgehen") is None
    assert dienst.pappe.befehle == []
