"""ADB zum Beamer: Der Kanal baut sich wieder auf und sagt, woran es liegt."""

import pytest

from homepilot.core.errors import HomePilotError
from homepilot.integrations import xgimi_adb


class Attrappe:
    def __init__(self, antworten=None, verbinden_fehler=None):
        self.antworten = list(antworten or [])
        self.verbinden_fehler = verbinden_fehler
        self.befehle = []
        self.verbunden = 0
        self.geschlossen = 0

    async def connect(self, **kwargs):
        if self.verbinden_fehler:
            raise self.verbinden_fehler
        self.verbunden += 1

    async def shell(self, command, **kwargs):
        self.befehle.append(command)
        antwort = self.antworten.pop(0) if self.antworten else ""
        if isinstance(antwort, Exception):
            raise antwort
        return antwort

    async def close(self):
        self.geschlossen += 1


def kanal(geraete):
    liste = list(geraete)
    return xgimi_adb.AdbKanal(
        "192.168.1.80", 5555, None, fabrik=lambda host, port: liste.pop(0), schluessel=lambda datei: "schluessel"
    )


async def test_a_command_returns_what_the_projector_says():
    geraet = Attrappe(["XGIMI Halo+\n"])
    assert await kanal([geraet]).shell("getprop ro.product.model") == "XGIMI Halo+\n"
    assert geraet.verbunden == 1


async def test_a_dead_connection_is_rebuilt_once():
    """Nach dem Standby hat der Beamer die alte Verbindung still fallen lassen."""
    tot = Attrappe([ConnectionResetError("weg")])
    frisch = Attrappe(["ok"])
    assert await kanal([tot, frisch]).shell("echo") == "ok"
    assert tot.geschlossen == 1


async def test_a_projector_that_is_off_gives_a_readable_reason():
    aus = Attrappe(verbinden_fehler=OSError("No route to host"))
    with pytest.raises(HomePilotError, match="nicht erreichbar"):
        await kanal([aus, Attrappe(verbinden_fehler=OSError("x"))]).shell("echo")


async def test_a_missing_confirmation_on_the_projector_says_what_to_press():
    wartet = Attrappe(verbinden_fehler=RuntimeError("Auth failed"))
    with pytest.raises(HomePilotError, match="USB-Debugging zulassen"):
        await kanal([wartet]).shell("echo")


def test_waking_sends_the_magic_packet_and_does_nothing_without_an_address():
    gesendet = []
    assert xgimi_adb.wecken("aa:bb:cc:dd:ee:ff", sender=gesendet.append) is True
    assert len(gesendet[0]) == 102
    assert xgimi_adb.wecken("", sender=gesendet.append) is False


def test_the_adb_key_is_created_once_and_kept_in_the_token_file(tmp_path):
    pytest.importorskip("adb_shell")
    datei = tmp_path / "xgimi-token.json"
    xgimi_adb.schluessel_laden(datei)
    erster = datei.read_text()
    assert "PRIVATE KEY" in erster
    xgimi_adb.schluessel_laden(datei)
    assert datei.read_text() == erster
