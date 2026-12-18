"""Die Remote-Play-Sitzung der PlayStation sauber und sofort beenden (Punkt 792).

Der Fall aus dem Haus: Die PS5 verweigert Spotify, solange eine
Remote-Play-Sitzung besteht, und im Protokoll der Konsole stand zwölf
Minuten nach der letzten Szene noch ein «PC» als verbunden. Zwei Ursachen,
beide hier festgehalten:

- ``pyremoteplay`` schliesst eine Sitzung, ohne der Konsole das
  Disconnect-Paket zu schicken (``Session.stop()`` setzt das Stop-Ereignis
  vor ``RPStream.stop()``, und das sendet nur bei noch **nicht** gesetztem
  Ereignis). Die Attrappe unten stellt genau diese Reihenfolge nach.
- Der Hub hielt die Sitzung nach einer Tastenfolge offen (bis zum
  Leerlauf, bei ``session_idle: 0`` für immer).
"""

from __future__ import annotations

import asyncio
import logging
import sys
from typing import Any

import pytest

from homepilot.integrations import playstation
from homepilot.integrations.playstation import (
    disconnect_senden,
    leerlauf_warnung,
    sauber_trennen,
)

from .test_playstation import ANTWORT_AN, ANTWORT_RUHE
from .test_playstation_kopplung import (  # noqa: F401  (fake_bibliothek ist ein Fixture)
    FakeController,
    FakeDevice,
    FakeSession,
    aufbau,
    fake_bibliothek,
    gekoppelt,
)

# ── Eine Bibliothek, die sich wie die echte benimmt ────────────────────


class Draht:
    """Was bei der «Konsole» ankommt, und was in der Sitzung geschieht - der Reihe nach."""

    ereignisse: list[str] = []
    offen_zugleich = 0
    offen_hoechstens = 0

    @classmethod
    def zuruecksetzen(cls) -> None:
        cls.ereignisse = []
        cls.offen_zugleich = 0
        cls.offen_hoechstens = 0


class DrahtStream:
    """RPStream: ``stop()`` sendet nur, wenn das Stop-Ereignis noch nicht gesetzt ist."""

    def __init__(self, stop_event: asyncio.Event):
        self.stop_event = stop_event

    def _disconnect(self) -> None:
        Draht.ereignisse.append("disconnect-paket")

    def stop(self) -> None:
        if not self.stop_event.is_set():
            self.stop_event.set()
            self._disconnect()


class DrahtSession(FakeSession):
    """Session: ``stop()`` setzt das Ereignis **zuerst** - wie in pyremoteplay 0.7.6."""

    def __init__(self) -> None:
        super().__init__()
        self.stop_event = asyncio.Event()
        self.stream = DrahtStream(self.stop_event)
        self.is_running = True

    def stop(self) -> None:
        self.stop_event.set()
        if self.stream is not None:
            self.stream.stop()
        self.is_running = False
        Draht.ereignisse.append("sitzung-zu")
        Draht.offen_zugleich -= 1


class StreamOhneGriff:
    """Ein Datenstrom einer anderen Bibliotheksversion: stoppt, hat aber kein ``_disconnect``."""

    def stop(self) -> None:
        return None


class DrahtController(FakeController):
    def stop(self) -> None:
        super().stop()
        Draht.ereignisse.append("controller-halt")


class DrahtDevice(FakeDevice):
    def __init__(self, host: str):
        super().__init__(host)
        self.controller = DrahtController()

    def create_session(self, user, profiles=None, receiver=None, **_kw):
        sitzung = super().create_session(user, profiles=profiles, receiver=receiver)
        if sitzung is None:
            return None
        self.session = DrahtSession()
        Draht.offen_zugleich += 1
        Draht.offen_hoechstens = max(Draht.offen_hoechstens, Draht.offen_zugleich)
        return self.session

    def disconnect(self) -> None:
        # Wie RPDevice.disconnect(): nur eine laufende Sitzung wird gestoppt.
        if self.session is not None and self.session.is_running:
            self.session.stop()
        self.getrennt += 1
        self.session = None


@pytest.fixture(autouse=True)
def echte_reihenfolge(monkeypatch, request):
    # Erst die Attrappe der Bibliothek (aus test_playstation_kopplung), dann
    # deren Gerät gegen das mit der echten Reihenfolge tauschen.
    request.getfixturevalue("fake_bibliothek")
    Draht.zuruecksetzen()
    playstation._GEWARNT.clear()
    monkeypatch.setattr(sys.modules["pyremoteplay"], "RPDevice", DrahtDevice)
    # Die Wartezeiten einer Folge: nichts davon soll den Test aufhalten.
    monkeypatch.setattr(playstation, "FOLGE_VORLAUF", 0.0)
    yield


def pakete() -> int:
    return Draht.ereignisse.count("disconnect-paket")


async def warte_bis(bedingung, sekunden: float = 2.0) -> None:
    for _ in range(int(sekunden / 0.01)):
        if bedingung():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("Bedingung wurde nicht wahr")


# ── Der Baustein ───────────────────────────────────────────────────────


def sitzung_mit_stream() -> DrahtDevice:
    device = DrahtDevice("10.0.0.60")
    device.session = DrahtSession()
    Draht.offen_zugleich += 1
    device.controller.start()
    return device


def test_die_alte_reihenfolge_der_bibliothek_schickt_kein_disconnect_paket():
    """Der Fehler selbst, nachgestellt: ``device.disconnect()`` allein schliesst
    die Sitzung, ohne dass die Konsole es erfährt."""
    device = sitzung_mit_stream()
    device.disconnect()
    assert pakete() == 0
    assert "sitzung-zu" in Draht.ereignisse


def test_sauber_trennen_haelt_erst_den_controller_an_dann_das_paket_dann_schliesst_es():
    device = sitzung_mit_stream()
    assert sauber_trennen(device) is True
    assert Draht.ereignisse == ["controller-halt", "disconnect-paket", "sitzung-zu"]
    assert device.getrennt == 1


def test_eine_sitzung_die_nicht_mehr_laeuft_hat_nichts_zu_senden(caplog):
    device = sitzung_mit_stream()
    device.session.is_running = False
    with caplog.at_level(logging.WARNING):
        assert sauber_trennen(device) is False
    assert pakete() == 0
    assert device.getrennt == 1
    assert caplog.records == [], "kein Grund zu warnen: Es gab nichts zu sagen"
    # Und eine Konsole ohne Sitzung überhaupt.
    leer = DrahtDevice("10.0.0.60")
    assert disconnect_senden(leer) is False


def test_eine_bibliothek_ohne_den_privaten_griff_faellt_zurueck_und_warnt_einmal(caplog):
    """Andere Version von pyremoteplay: kein ``_disconnect`` am Datenstrom. Dann
    bleibt es beim alten Verhalten - die Sitzung schliesst trotzdem."""
    gewarnt = []
    for _ in range(3):
        device = sitzung_mit_stream()
        device.session.stream = StreamOhneGriff()
        with caplog.at_level(logging.WARNING, logger="homepilot.integrations.playstation"):
            assert sauber_trennen(device) is False
        gewarnt.append(len(caplog.records))
        assert device.getrennt == 1, "das alte device.disconnect() läuft weiter"
    assert gewarnt == [1, 1, 1], "gewarnt wird einmal, nicht bei jedem Trennen"
    assert "Disconnect-Paket" in caplog.records[0].getMessage()

    # Auch ganz ohne Datenstrom (die Sitzung hat noch keinen) kein Absturz.
    device = sitzung_mit_stream()
    device.session.stream = None
    assert sauber_trennen(device) is False
    assert device.getrennt == 1


def test_ein_fehler_beim_disconnect_paket_verhindert_das_schliessen_nicht(caplog):
    device = sitzung_mit_stream()

    def kaputt() -> None:
        raise OSError("Socket zu")

    device.session.stream._disconnect = kaputt
    with caplog.at_level(logging.WARNING, logger="homepilot.integrations.playstation"):
        assert sauber_trennen(device) is False
    assert "Socket zu" in caplog.records[0].getMessage()
    assert device.getrennt == 1 and "sitzung-zu" in Draht.ereignisse


def test_ein_fehler_im_controller_stoppt_die_folgeschritte_nicht():
    device = sitzung_mit_stream()

    def kaputt() -> None:
        raise RuntimeError("Faden weg")

    device.controller.stop = kaputt
    assert sauber_trennen(device) is True
    assert pakete() == 1 and device.getrennt == 1


# ── session_idle: 0 ────────────────────────────────────────────────────


def test_session_idle_null_bekommt_eine_warnung_der_rest_nicht():
    for wert in (0, "0", -5, 0.0):
        assert "session_idle" in (leerlauf_warnung(wert) or "")
    for wert in (None, "", 120, "45", "quatsch"):
        assert leerlauf_warnung(wert) is None
    text = leerlauf_warnung(0) or ""
    assert "Spotify" in text and "entfernen" in text


async def test_setup_warnt_bei_session_idle_null_genau_einmal(hub, tmp_path, monkeypatch, caplog):
    with caplog.at_level(logging.WARNING, logger="homepilot.integrations.playstation"):
        integration = playstation.PlaystationIntegration(
            hub,
            {
                "devices": [{"host": "10.0.0.60", "name": "PlayStation 5"}],
                "token_file": str(tmp_path / "playstation-token.json"),
                "profile_file": str(tmp_path / "playstation-profile.json"),
                "session_idle": 0,
            },
        )
        monkeypatch.setattr(integration, "_starte_loop", lambda entity_id: None)
        await integration.setup()
    warnungen = [r for r in caplog.records if "session_idle" in r.getMessage()]
    assert len(warnungen) == 1
    await integration.teardown()

    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="homepilot.integrations.playstation"):
        gewoehnlich, _, _ = await aufbau(hub, tmp_path, monkeypatch)
    assert not [r for r in caplog.records if "session_idle" in r.getMessage()]
    await gewoehnlich.teardown()


# ── Tastenfolgen ───────────────────────────────────────────────────────


async def folge_starten(hub, integration, entity, tasten: str = "kreuz rechts kreuz") -> None:
    integration._folge_tempo = 0.002
    await integration.handle_command(entity, "key_sequence", {"keys": tasten})


async def test_nach_einer_tastenfolge_ist_keine_sitzung_offen_auch_bei_session_idle_null(
    hub, tmp_path, monkeypatch, caplog
):
    integration, _, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    integration.config["session_idle"] = 0
    vorher = len(FakeDevice.alle)
    with caplog.at_level(logging.INFO, logger="homepilot.integrations.playstation"):
        await folge_starten(hub, integration, entity)
        await warte_bis(lambda: Draht.ereignisse.count("sitzung-zu") == 1)
    assert entity.id not in integration._sitzungen
    device = FakeDevice.alle[-1]
    assert len(FakeDevice.alle) == vorher + 1
    assert device.controller.tasten == ["CROSS", "RIGHT", "CROSS"]
    assert pakete() == 1, "die Konsole hat den Abschied bekommen"
    assert Draht.ereignisse[-3:] == ["controller-halt", "disconnect-paket", "sitzung-zu"]
    zeilen = [r.getMessage() for r in caplog.records]
    assert "Remote-Play-Sitzung mit 10.0.0.60 offen" in zeilen
    assert "Remote-Play-Sitzung mit 10.0.0.60 getrennt (Tastenfolge fertig)" in zeilen
    assert zeilen.index("Remote-Play-Sitzung mit 10.0.0.60 offen") < zeilen.index(
        "Remote-Play-Sitzung mit 10.0.0.60 getrennt (Tastenfolge fertig)"
    )
    await integration.teardown()


async def test_die_folge_trennt_auch_bei_einem_fehler_in_der_mitte(
    hub, tmp_path, monkeypatch, caplog
):
    integration, _, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    integration.config["session_idle"] = 0

    async def zweite_taste_scheitert(self, name, action="tap"):
        self.tasten.append(name)
        if len(self.tasten) == 2:
            raise RuntimeError("Konsole schweigt")

    monkeypatch.setattr(FakeController, "async_button", zweite_taste_scheitert)
    with caplog.at_level(logging.INFO, logger="homepilot.integrations.playstation"):
        await folge_starten(hub, integration, entity)
        await warte_bis(lambda: Draht.ereignisse.count("sitzung-zu") == 1)
    assert entity.id not in integration._sitzungen
    assert FakeDevice.alle[-1].controller.tasten == ["CROSS", "RIGHT"], "danach wird nichts mehr gedrückt"
    assert pakete() == 1
    assert any("getrennt (Fehler)" in r.getMessage() for r in caplog.records)
    await integration.teardown()


async def test_eine_verworfene_folge_laesst_keine_sitzung_zurueck(hub, tmp_path, monkeypatch, caplog):
    """Die Konsole kam nicht hoch - eine offene Sitzung (etwa von einer
    Einzeltaste) darf die Folge dann nicht überleben."""
    monkeypatch.setattr(playstation, "FOLGE_WARTEN", 0.03)
    integration, _, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    integration.config["session_idle"] = 0
    await integration.handle_command(entity, "ok", {})
    assert entity.id in integration._sitzungen
    # Die Kachel meldet «aus», ohne dass die Schleife die Sitzung schon
    # weggeräumt hätte; mit ``available`` gibt ``an`` in handle_command falsch.
    await hub.registry.update_state(entity.id, {"state": "off"})
    integration._wecken = _nichts
    with caplog.at_level(logging.INFO, logger="homepilot.integrations.playstation"):
        await folge_starten(hub, integration, entity)
        await warte_bis(lambda: entity.id not in integration._sitzungen)
    assert any("getrennt (Tastenfolge verworfen)" in r.getMessage() for r in caplog.records)
    assert pakete() == 1
    await integration.teardown()


async def _nichts(*_args: Any) -> None:
    return None


async def test_eine_einzeltaste_laesst_die_sitzung_bis_zum_leerlauf_offen(hub, tmp_path, monkeypatch, caplog):
    """Wer durch Menüs tippt, soll nicht bei jeder Taste neu verbinden."""
    integration, _, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    integration.config["session_idle"] = 0.15
    with caplog.at_level(logging.INFO, logger="homepilot.integrations.playstation"):
        await integration.handle_command(entity, "ok", {})
        await asyncio.sleep(0.05)
        assert entity.id in integration._sitzungen, "kurz nach der Taste ist sie noch offen"
        await integration.handle_command(entity, "dpad_down", {})
        await asyncio.sleep(0.1)
        assert entity.id in integration._sitzungen, "jede Taste stellt den Wecker neu"
        await warte_bis(lambda: entity.id not in integration._sitzungen)
    assert pakete() == 1, "auch der Leerlauf sagt der Konsole Bescheid"
    assert any("getrennt (keine Taste mehr)" in r.getMessage() for r in caplog.records)
    await integration.teardown()


async def test_eine_einzeltaste_bleibt_bei_session_idle_null_offen_bis_zum_ruhemodus(
    hub, tmp_path, monkeypatch
):
    integration, kanal, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    integration.config["session_idle"] = 0
    await integration.handle_command(entity, "ok", {})
    await asyncio.sleep(0.1)
    assert entity.id in integration._sitzungen
    # Geht die Konsole in den Ruhemodus, räumt die Geräteschleife auf.
    kanal.antwort = ANTWORT_RUHE
    await integration._refresh(entity.id)
    assert entity.id not in integration._sitzungen
    assert pakete() == 1
    await integration.teardown()


async def test_zwei_folgen_nacheinander_oeffnen_und_schliessen_je_eine_sitzung(
    hub, tmp_path, monkeypatch
):
    """Nie zwei Folgen zugleich, und die fertige schliesst nicht die Sitzung
    unter der zweiten."""
    integration, _, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    integration.config["session_idle"] = 0
    vorher = len(FakeDevice.alle)
    await folge_starten(hub, integration, entity, "kreuz kreuz kreuz")
    await folge_starten(hub, integration, entity, "kreis kreis")
    await warte_bis(lambda: Draht.ereignisse.count("sitzung-zu") == 2 and not integration._folgen)
    erste, zweite = FakeDevice.alle[vorher:]
    assert erste.controller.tasten == ["CROSS", "CROSS", "CROSS"]
    assert zweite.controller.tasten == ["CIRCLE", "CIRCLE"]
    assert erste.getrennt == 1 and zweite.getrennt == 1
    assert Draht.offen_hoechstens == 1, "zwei Sitzungen zugleich offen"
    assert pakete() == 2
    assert entity.id not in integration._sitzungen
    assert not integration._folgen and not integration._folge_tasks
    await integration.teardown()


async def test_standby_waehrend_einer_folge_bricht_sie_ab_sendet_und_trennt(
    hub, tmp_path, monkeypatch, caplog
):
    """Der Ausgang einer Szene: Die laufende Folge hört auf zu tasten, der
    Ruhemodus geht hinaus, die Sitzung schliesst - mit Abschied, und nur einmal."""
    integration, _, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    integration.config["session_idle"] = 0
    vorher = len(FakeDevice.alle)
    integration._folge_tempo = 1.0
    with caplog.at_level(logging.INFO, logger="homepilot.integrations.playstation"):
        await integration.handle_command(entity, "key_sequence", {"keys": "kreuz warten:30 kreis"})
        await warte_bis(lambda: len(FakeDevice.alle) > vorher and FakeDevice.alle[-1].controller.tasten)
        device = FakeDevice.alle[-1]
        await integration.handle_command(entity, "turn_off", {})
    assert device.controller.tasten == ["CROSS"], "nach dem Standby wird nichts mehr gedrückt"
    assert device.session is None
    assert len(FakeDevice.alle) == vorher + 1, "der Standby nutzt die offene Sitzung weiter"
    assert pakete() == 1
    assert entity.id not in integration._sitzungen
    assert not integration._folgen
    zeilen = [r.getMessage() for r in caplog.records]
    assert any("getrennt (Ruhemodus)" in z for z in zeilen)
    assert not any("Tastenfolge)" in z for z in zeilen if "getrennt" in z), "die Folge trennte nicht selbst"
    assert entity.state["standby"] is True
    await integration.teardown()


async def test_ein_standby_an_einer_noch_hochfahrenden_konsole_bricht_die_wartende_folge_ab(
    hub, tmp_path, monkeypatch
):
    """Zweiter Druck auf die Szene, während die Konsole noch wacht: Die Folge,
    die auf sie wartet, darf danach nicht mehr tasten."""
    integration, kanal, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    kanal.antwort = ANTWORT_RUHE
    await integration._refresh(entity.id)
    integration._wecken = _nichts
    await folge_starten(hub, integration, entity)
    await asyncio.sleep(0.02)
    assert integration._folgen.get(entity.id) == 1
    await integration.handle_command(entity, "turn_off", {})  # ruht schon: gilt als erledigt
    await warte_bis(lambda: not integration._folgen)
    kanal.antwort = ANTWORT_AN
    await integration._refresh(entity.id)
    await asyncio.sleep(0.1)
    assert all(not d.controller.tasten for d in FakeDevice.alle), "es wurde nichts gedrückt"
    await integration.teardown()


async def test_wartet_eine_zweite_folge_am_schloss_bricht_der_standby_beide_ab(hub, tmp_path, monkeypatch):
    integration, _, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    integration._folge_tempo = 1.0
    await integration.handle_command(entity, "key_sequence", {"keys": "kreuz warten:30"})
    await integration.handle_command(entity, "key_sequence", {"keys": "kreis"})
    await warte_bis(lambda: FakeDevice.alle[-1].controller.tasten)
    assert integration._folgen[entity.id] == 2
    await integration.handle_command(entity, "turn_off", {})
    assert all("CIRCLE" not in d.controller.tasten for d in FakeDevice.alle)
    assert not integration._folgen and entity.id not in integration._sitzungen
    await integration.teardown()


async def test_teardown_trennt_offene_sitzungen_mit_disconnect_paket(hub, tmp_path, monkeypatch, caplog):
    integration, _, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    integration.config["session_idle"] = 0
    await integration.handle_command(entity, "ok", {})
    assert entity.id in integration._sitzungen
    with caplog.at_level(logging.INFO, logger="homepilot.integrations.playstation"):
        await integration.teardown()
    assert entity.id not in integration._sitzungen
    assert pakete() == 1
    assert any("getrennt (Neustart)" in r.getMessage() for r in caplog.records)


async def test_ein_teardown_mitten_in_der_folge_trennt_mit_dem_grund_neustart(
    hub, tmp_path, monkeypatch, caplog
):
    integration, _, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    integration._folge_tempo = 1.0
    await integration.handle_command(entity, "key_sequence", {"keys": "kreuz warten:30"})
    await warte_bis(lambda: FakeDevice.alle[-1].controller.tasten)
    with caplog.at_level(logging.INFO, logger="homepilot.integrations.playstation"):
        await integration.teardown()
    assert pakete() == 1 and entity.id not in integration._sitzungen
    assert any("getrennt (Neustart)" in r.getMessage() for r in caplog.records)


# ── Anmeldung nach dem Wecken ──────────────────────────────────────────


async def konsole_schlaeft_und_wird_geweckt(hub, integration, kanal, entity, befehl, daten):
    kanal.antwort = ANTWORT_RUHE
    await integration._refresh(entity.id)
    kanal.antwort = ANTWORT_AN
    await integration.handle_command(entity, befehl, daten)
    await integration._refresh(entity.id)


async def test_die_anmeldung_nach_dem_wecken_haelt_die_sitzung_nur_kurz_auch_bei_idle_null(
    hub, tmp_path, monkeypatch, caplog
):
    monkeypatch.setattr(playstation, "WECKEN_ANMELDEN_TAKT", 0.01)
    monkeypatch.setattr(playstation, "ANMELDEN_HALTEN", 0.1)
    integration, kanal, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    integration.config["session_idle"] = 0
    with caplog.at_level(logging.INFO, logger="homepilot.integrations.playstation"):
        kanal.antwort = ANTWORT_RUHE
        await integration._refresh(entity.id)
        kanal.antwort = ANTWORT_AN
        await integration.handle_command(entity, "turn_on", {})
        await warte_bis(lambda: entity.id in integration._sitzungen)
        await warte_bis(lambda: entity.id not in integration._sitzungen)
    assert pakete() == 1
    assert any("getrennt (keine Taste mehr)" in r.getMessage() for r in caplog.records)
    await integration.teardown()


async def test_eine_taste_nach_der_anmeldung_stellt_den_gewoehnlichen_leerlauf_wieder_ein(
    hub, tmp_path, monkeypatch
):
    monkeypatch.setattr(playstation, "WECKEN_ANMELDEN_TAKT", 0.01)
    monkeypatch.setattr(playstation, "ANMELDEN_HALTEN", 0.15)
    integration, kanal, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    integration.config["session_idle"] = 0
    kanal.antwort = ANTWORT_RUHE
    await integration._refresh(entity.id)
    kanal.antwort = ANTWORT_AN
    await integration.handle_command(entity, "turn_on", {})
    await integration._refresh(entity.id)
    await warte_bis(lambda: entity.id in integration._sitzungen)
    await integration.handle_command(entity, "ok", {})
    await asyncio.sleep(0.4)
    assert entity.id in integration._sitzungen, "Einzeltasten behalten ihren Leerlauf (hier: nie)"
    await integration.teardown()


async def test_wecken_mit_tastenfolge_endet_ohne_offene_sitzung_auch_bei_idle_null(
    hub, tmp_path, monkeypatch
):
    """Die Szene weckt über die Folge; die Anmeldung läuft daneben her. Wie
    die beiden sich auch überholen - am Ende steht keine Sitzung mehr."""
    monkeypatch.setattr(playstation, "WECKEN_ANMELDEN_TAKT", 0.01)
    monkeypatch.setattr(playstation, "ANMELDEN_HALTEN", 0.1)
    integration, kanal, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    integration.config["session_idle"] = 0
    kanal.antwort = ANTWORT_RUHE
    await integration._refresh(entity.id)
    kanal.antwort = ANTWORT_AN
    integration._folge_tempo = 0.002
    await integration.handle_command(entity, "key_sequence", {"keys": "kreuz rechts"})
    await integration._refresh(entity.id)
    await warte_bis(lambda: any(d.controller.tasten for d in FakeDevice.alle))
    await asyncio.sleep(0.5)
    assert entity.id not in integration._sitzungen
    assert Draht.offen_zugleich == 0
    assert Draht.offen_hoechstens == 1
    await integration.teardown()


# ── Sichtbar ───────────────────────────────────────────────────────────


async def test_health_sagt_ob_eine_sitzung_des_hubs_offen_ist_ohne_die_kachel_anzufassen(
    hub, tmp_path, monkeypatch
):
    integration, _, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    assert integration.health()["sitzung_offen"] == {entity.id: False}
    zustand_vorher = dict(entity.state)
    await integration.handle_command(entity, "ok", {})
    assert integration.health()["sitzung_offen"] == {entity.id: True}
    assert integration.health()["session_idle"] == playstation.SITZUNG_LEERLAUF
    assert entity.state == zustand_vorher, "kein neues Feld an der Kachel: Das wäre Rauschen im Strom"
    await integration.teardown()


# ── Nachbesserung nach der Prüfung (Punkt 792) ─────────────────────────


async def test_ein_abgebrochener_aufbau_trennt_das_halb_aufgebaute_geraet_mit_abschied(
    hub, tmp_path, monkeypatch
):
    """Standby oder Neustart brechen eine Anmeldung ab, die gerade verbindet:
    Die Bibliothek hat die Sitzung dann schon «laufend», und ohne Abschied
    führt die Konsole sie weiter als verbunden."""
    integration, _, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    haengt = asyncio.Event()

    async def haengende_verbindung(self):
        self.verbunden += 1
        await haengt.wait()
        return True

    monkeypatch.setattr(DrahtDevice, "connect", haengende_verbindung)
    task = asyncio.ensure_future(integration.handle_command(entity, "ok", {}))
    await warte_bis(lambda: FakeDevice.alle and FakeDevice.alle[-1].verbunden == 1)
    assert Draht.offen_zugleich == 1, "die Sitzung steht in der Bibliothek schon"
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    device = FakeDevice.alle[-1]
    assert device.getrennt == 1
    assert Draht.offen_zugleich == 0
    assert pakete() == 1, "die Konsole hat den Abschied bekommen"
    assert entity.id not in integration._sitzungen
    await integration.teardown()


async def test_ein_aufbau_der_nicht_bereit_wird_sagt_der_konsole_ebenfalls_bescheid(
    hub, tmp_path, monkeypatch
):
    integration, _, entity = await gekoppelt(hub, tmp_path, monkeypatch)

    async def nicht_bereit(self, *_a):
        return False

    monkeypatch.setattr(DrahtSession, "async_wait", nicht_bereit)
    with pytest.raises(ConnectionError):
        await integration.handle_command(entity, "ok", {})
    assert pakete() == 1 and Draht.offen_zugleich == 0
    assert entity.id not in integration._sitzungen
    await integration.teardown()


def test_eine_sitzung_ohne_datenstrom_meldet_nichts_und_warnt_nicht(caplog):
    """Kein Datenstrom heisst: Es gibt nichts zu sagen - die Bibliotheksversion
    ist in Ordnung und darf nicht als veraltet im Protokoll stehen."""
    device = sitzung_mit_stream()
    device.session.stream = None
    with caplog.at_level(logging.WARNING, logger="homepilot.integrations.playstation"):
        assert sauber_trennen(device) is False
    assert caplog.records == []
    assert "disconnect-griff" not in playstation._GEWARNT
    assert device.getrennt == 1


async def test_ein_standby_der_vorzeitig_endet_laesst_die_abgebrochene_folge_nicht_offen(
    hub, tmp_path, monkeypatch, caplog
):
    """Die abgebrochene Folge trennt absichtlich nicht (der Standby soll die
    Sitzung nutzen). Kommt der Standby nicht dazu - die Kachel steht schon auf
    «aus» -, bliebe sie bei ``session_idle: 0`` für immer offen."""
    integration, _, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    integration.config["session_idle"] = 0
    integration._folge_tempo = 1.0
    await integration.handle_command(entity, "key_sequence", {"keys": "kreuz warten:30 kreis"})
    await warte_bis(lambda: FakeDevice.alle and FakeDevice.alle[-1].controller.tasten)
    assert entity.id in integration._sitzungen
    await hub.registry.update_state(entity.id, {"state": "off"})
    with caplog.at_level(logging.INFO, logger="homepilot.integrations.playstation"):
        await integration.handle_command(entity, "turn_off", {})
    assert entity.id not in integration._sitzungen
    assert Draht.offen_zugleich == 0 and pakete() == 1
    assert any("getrennt (Ruhemodus)" in r.getMessage() for r in caplog.records)
    await integration.teardown()


async def test_ein_standby_der_an_der_pruefung_scheitert_laesst_keine_sitzung_offen(
    hub, tmp_path, monkeypatch
):
    integration, _, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    integration.config["session_idle"] = 0
    integration._folge_tempo = 1.0
    await integration.handle_command(entity, "key_sequence", {"keys": "kreuz warten:30 kreis"})
    await warte_bis(lambda: FakeDevice.alle and FakeDevice.alle[-1].controller.tasten)

    def lehnt_ab(_entity_id):
        raise ConnectionError("nicht erreichbar")

    monkeypatch.setattr(integration, "_sitzung_pruefen", lehnt_ab)
    with pytest.raises(ConnectionError):
        await integration.handle_command(entity, "turn_off", {})
    assert entity.id not in integration._sitzungen
    assert Draht.offen_zugleich == 0
    await integration.teardown()


async def test_ein_standby_waehrend_die_folge_noch_weckt_verwirft_sie_bevor_sie_tastet(
    hub, tmp_path, monkeypatch
):
    """Das Wecken dauert bis zu acht Sekunden und hat noch keinen Task, den der
    Standby abbrechen könnte: Die Folge muss den Ausgang trotzdem bemerken."""
    integration, kanal, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    kanal.antwort = ANTWORT_RUHE
    await integration._refresh(entity.id)
    freigabe = asyncio.Event()

    async def langsames_wecken(*_args: Any) -> None:
        await freigabe.wait()

    integration._wecken = langsames_wecken
    kanal.antwort = ANTWORT_AN
    integration._folge_tempo = 0.002
    start = asyncio.ensure_future(integration.handle_command(entity, "key_sequence", {"keys": "kreuz rechts"}))
    await warte_bis(lambda: integration._folgen.get(entity.id) == 1)
    await integration.handle_command(entity, "turn_off", {})  # Konsole ruht noch: gilt als erledigt
    freigabe.set()
    await start
    await integration._refresh(entity.id)
    await asyncio.sleep(0.1)
    assert all(not d.controller.tasten for d in FakeDevice.alle), "nach dem Ausgang wurde getastet"
    assert not integration._folgen and not integration._folge_tasks
    await integration.teardown()


async def test_eine_folge_die_nach_einem_fruehen_standby_neu_beginnt_wird_nicht_verworfen(
    hub, tmp_path, monkeypatch
):
    """Die Marke gilt nur für Folgen, die vor dem Standby angenommen wurden."""
    integration, _, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    await integration.handle_command(entity, "turn_off", {})
    integration._folge_tempo = 0.002
    await hub.registry.update_state(entity.id, {"state": "on"})
    await integration.handle_command(entity, "key_sequence", {"keys": "kreuz"})
    await warte_bis(lambda: any(d.controller.tasten == ["CROSS"] for d in FakeDevice.alle))
    await integration.teardown()


# ── Was die Prüfung als Lücke fand: die harte Regel «nicht abschneiden» ──


async def test_eine_folge_laenger_als_session_idle_wird_nicht_mitten_drin_getrennt(
    hub, tmp_path, monkeypatch
):
    """Der Leerlauf-Wecker gilt Einzeltasten. Eine Folge, die länger dauert als
    ``session_idle``, behält ihre Sitzung bis zum letzten Schritt."""
    integration, _, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    integration.config["session_idle"] = 0.1
    integration._folge_tempo = 1.0
    await integration.handle_command(entity, "key_sequence", {"keys": "kreuz warten:0.5 kreis"})
    await warte_bis(lambda: FakeDevice.alle and FakeDevice.alle[-1].controller.tasten == ["CROSS"])
    await asyncio.sleep(0.3)
    assert entity.id in integration._sitzungen, "mitten in der Folge getrennt"
    assert Draht.ereignisse.count("sitzung-zu") == 0
    await warte_bis(lambda: Draht.ereignisse.count("sitzung-zu") == 1)
    assert FakeDevice.alle[-1].controller.tasten == ["CROSS", "CIRCLE"]
    assert pakete() == 1
    await integration.teardown()


async def test_ein_wecker_aus_einer_einzeltaste_schneidet_die_danach_beginnende_folge_nicht_ab(
    hub, tmp_path, monkeypatch
):
    """Der Wecker der Einzeltaste läuft schon, als die Folge dieselbe Sitzung
    übernimmt: Beim Ablauf muss er die Folge bemerken."""
    integration, _, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    integration.config["session_idle"] = 0.15
    await integration.handle_command(entity, "ok", {})
    integration._folge_tempo = 1.0
    await integration.handle_command(entity, "key_sequence", {"keys": "kreuz warten:0.5 kreis"})
    await asyncio.sleep(0.3)
    assert entity.id in integration._sitzungen, "der alte Wecker hat die Folge abgeschnitten"
    await warte_bis(lambda: entity.id not in integration._sitzungen)
    assert "CIRCLE" in FakeDevice.alle[-1].controller.tasten
    await integration.teardown()


async def test_eine_folge_die_am_wecken_scheitert_stellt_den_wecker_der_sitzung_neu(
    hub, tmp_path, monkeypatch
):
    """Während die Folge weckt, zählt sie schon - ein ablaufender Wecker lässt
    die Sitzung dann in Ruhe. Scheitert das Wecken, braucht die Sitzung einen
    neuen, sonst bleibt sie offen."""
    integration, _, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    integration.config["session_idle"] = 0.1
    await integration.handle_command(entity, "ok", {})
    await hub.registry.update_state(entity.id, {"state": "off"})
    freigabe = asyncio.Event()

    async def scheiterndes_wecken(*_args: Any) -> None:
        await freigabe.wait()
        raise ConnectionError("niemand antwortet")

    integration._wecken = scheiterndes_wecken
    start = asyncio.ensure_future(integration.handle_command(entity, "key_sequence", {"keys": "kreuz"}))
    await warte_bis(lambda: integration._folgen.get(entity.id) == 1)
    await asyncio.sleep(0.25)
    assert entity.id in integration._sitzungen, "der Wecker hat die Folge respektiert"
    freigabe.set()
    with pytest.raises(ConnectionError):
        await start
    await warte_bis(lambda: entity.id not in integration._sitzungen)
    assert pakete() == 1
    await integration.teardown()


async def test_ein_standby_bricht_die_anmeldung_nach_dem_wecken_ab(hub, tmp_path, monkeypatch):
    """Der Ausgang einer Szene, während die Anmeldung noch auf die Konsole
    wartet: Sie darf danach keine Sitzung mehr öffnen."""
    monkeypatch.setattr(playstation, "WECKEN_ANMELDEN_TAKT", 0.3)
    integration, kanal, entity = await gekoppelt(hub, tmp_path, monkeypatch)
    kanal.antwort = ANTWORT_RUHE
    await integration._refresh(entity.id)
    kanal.antwort = ANTWORT_AN
    vorher = len(FakeDevice.alle)
    await integration.handle_command(entity, "turn_on", {})
    assert entity.id in integration._anmelden and not integration._anmelden[entity.id].done()
    await integration.handle_command(entity, "turn_off", {})
    assert entity.id not in integration._anmelden
    await asyncio.sleep(0.6)
    assert len(FakeDevice.alle) == vorher, "die Anmeldung hat nach dem Standby noch eine Sitzung geöffnet"
    assert entity.id not in integration._sitzungen
    await integration.teardown()
