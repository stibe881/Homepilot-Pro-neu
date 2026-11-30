"""ADB über WLAN zum Beamer (Punkt 749) - der Draht, nicht die Entscheidung.

Kein eigener Eintrag in der config.yaml und darum keine ``Integration``:
Adresse und Port stellt man in der App ein (Reiter «Beamer»), und der
Dienst in ``core/beamerdienst.py`` baut sich diesen Kanal daraus. Wer hier
ein Gerät sucht, findet keines - der Beamer hat keine Kachel, er hat einen
Reiter.

Gesprochen wird über die Bibliothek ``adb-shell`` (reines Python): Im
Abbild steckt damit kein ``adb``-Programm, und es läuft kein ADB-Server,
der neben dem Hub leben müsste.

**Beim ersten Mal fragt der Beamer nach.** ADB vertraut einem Rechner
erst, wenn jemand am Gerät «USB-Debugging zulassen» bestätigt (am besten
mit «Immer von diesem Computer»). Der Schlüssel dazu liegt in
``xgimi-token.json`` neben der Datendatei; geht er verloren, fragt der
Beamer erneut.
"""

from __future__ import annotations

import asyncio
import logging
import socket
import tempfile
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, Protocol

from ..core import beamer, tokenstore
from ..core.errors import HomePilotError

log = logging.getLogger(__name__)

#: Wie lange ein einzelner Befehl brauchen darf. Ein Beamer im WLAN
#: antwortet in Millisekunden oder gar nicht.
BEFEHL_FRIST = 8.0
#: Wie lange der Beamer Zeit hat, die Rückfrage «Debugging zulassen?» zu
#: beantworten - jemand muss dafür zur Fernbedienung greifen.
ANMELDE_FRIST = 25.0


class Geraet(Protocol):
    """Was der Kanal von der Bibliothek braucht - im Test eine Attrappe."""

    async def connect(self, **kwargs: Any) -> Any: ...
    async def shell(self, command: str, **kwargs: Any) -> Any: ...
    async def close(self) -> Any: ...


Fabrik = Callable[[str, int], Geraet]


def _echtes_geraet(host: str, port: int) -> Geraet:
    try:
        from adb_shell.adb_device_async import AdbDeviceTcpAsync
    except ImportError as err:
        raise HomePilotError(
            "Die Beamer-Steuerung braucht das Extra 'xgimi' (adb-shell) - "
            "im Abbild ist es dabei."
        ) from err
    geraet: Geraet = AdbDeviceTcpAsync(host, port, default_transport_timeout_s=BEFEHL_FRIST)
    return geraet


def schluessel_laden(datei: Path) -> Any:
    """Den ADB-Schlüssel lesen - oder einen anlegen, wenn es keinen gibt."""
    try:
        from adb_shell.auth.keygen import keygen
        from adb_shell.auth.sign_pythonrsa import PythonRSASigner
    except ImportError as err:
        raise HomePilotError(
            "Die Beamer-Steuerung braucht das Extra 'xgimi' (adb-shell)."
        ) from err
    daten = tokenstore.load(datei) or {}
    if not daten.get("privat") or not daten.get("oeffentlich"):
        # keygen schreibt zwei Dateien; hier sollen beide in der einen
        # Token-Datei liegen, die die .gitignore kennt und die nur der
        # Besitzer lesen darf (core/tokenstore.py).
        with tempfile.TemporaryDirectory() as ordner:
            pfad = Path(ordner) / "adbkey"
            keygen(str(pfad))
            daten = {
                "privat": pfad.read_text(encoding="utf-8"),
                "oeffentlich": pfad.with_suffix(".pub").read_text(encoding="utf-8"),
            }
        tokenstore.save(datei, daten)
        log.info("Beamer: neuer ADB-Schlüssel angelegt (%s)", datei)
    return PythonRSASigner(daten["oeffentlich"], daten["privat"])


class AdbKanal:
    """Eine Verbindung zum Beamer, die sich selbst wieder aufbaut."""

    def __init__(
        self,
        host: str,
        port: int,
        schluessel_datei: Path,
        fabrik: Fabrik = _echtes_geraet,
        schluessel: Callable[[Path], Any] = schluessel_laden,
    ) -> None:
        self.host = host
        self.port = port
        self._datei = schluessel_datei
        self._fabrik = fabrik
        self._schluessel = schluessel
        self._geraet: Geraet | None = None
        # Ein Befehl nach dem anderen: Zwei gleichzeitige Aufrufe über
        # dieselbe ADB-Verbindung verschränken ihre Antworten.
        self._schloss = asyncio.Lock()

    @property
    def verbunden(self) -> bool:
        return self._geraet is not None

    async def _verbinden(self) -> Geraet:
        geraet = self._fabrik(self.host, self.port)
        try:
            await asyncio.wait_for(
                geraet.connect(
                    rsa_keys=[self._schluessel(self._datei)],
                    auth_timeout_s=ANMELDE_FRIST,
                ),
                ANMELDE_FRIST + 5,
            )
        except HomePilotError:
            raise
        except Exception as err:
            text = str(err) or type(err).__name__
            if "auth" in text.lower() or isinstance(err, asyncio.TimeoutError):
                raise HomePilotError(
                    "Der Beamer hat die Verbindung nicht freigegeben. Am Beamer "
                    "erscheint «USB-Debugging zulassen?» - mit «Immer von diesem "
                    "Computer» bestätigen und nochmals versuchen."
                ) from err
            raise HomePilotError(
                f"Der Beamer ist unter {self.host}:{self.port} nicht erreichbar "
                f"({text}). Ist er an, und ist in den Entwickleroptionen «USB-Debugging» eingeschaltet?"
            ) from err
        self._geraet = geraet
        return geraet

    async def shell(self, befehl: str) -> str:
        """Einen Befehl am Beamer ausführen und seine Ausgabe zurückgeben.

        Scheitert er an einer toten Verbindung, wird einmal neu verbunden -
        ein Beamer, der zwischendurch im Standby war, hat die alte
        Verbindung still fallen lassen.
        """
        async with self._schloss:
            for versuch in (1, 2):
                try:
                    geraet = self._geraet or await self._verbinden()
                    antwort = await asyncio.wait_for(
                        geraet.shell(befehl, read_timeout_s=BEFEHL_FRIST), BEFEHL_FRIST + 4
                    )
                    return str(antwort or "")
                except HomePilotError:
                    await self._schliessen()
                    raise
                except Exception as err:
                    await self._schliessen()
                    if versuch == 2:
                        raise HomePilotError(
                            f"Der Beamer antwortet nicht ({str(err) or type(err).__name__})."
                        ) from err
        return ""

    async def _schliessen(self) -> None:
        geraet, self._geraet = self._geraet, None
        if geraet is not None:
            try:
                await geraet.close()
            except Exception:
                pass

    async def schliessen(self) -> None:
        async with self._schloss:
            await self._schliessen()


def wecken(mac: str, sender: Callable[[bytes], None] | None = None) -> bool:
    """Den Beamer über das Netz wecken (Wake-on-LAN). False ohne MAC-Adresse.

    Dreimal, an die Rundrufadresse: Ein einzelnes UDP-Paket geht im WLAN
    gern verloren, und ein überzähliges weckt niemanden zweimal.
    """
    if not mac:
        return False
    paket = beamer.wol_paket(mac)
    if sender is not None:
        sender(paket)
        return True
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for _ in range(3):
            s.sendto(paket, ("255.255.255.255", 9))
    return True


#: (Kanal) → nichts; für den Dienst, der den Kanal baut.
KanalFabrik = Callable[[str, int, Path], AdbKanal]
Warten = Callable[[float], Awaitable[None]]
