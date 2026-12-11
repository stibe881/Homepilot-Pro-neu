"""Der geteilte Kontext der Routen-Module.

create_app() baut die Authentifizierungs-Helfer als Closures über dem Hub
und der Fehlversuchs-Bremse - die Routen-Module bekommen sie über dieses
Objekt gereicht, statt sie zu duplizieren.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ..core.hub import Hub


@dataclass
class ApiContext:
    hub: Hub
    # Die Fehlversuchs-Bremse - Anmelde- und Einlöse-Routen zählen dort
    # ihre eigenen Fehlschläge mit.
    throttle: Any
    current_user: Callable[..., Any]
    require: Callable[..., Any]
    user_payload: Callable[..., Any]
    visible: Callable[..., Any]
    user_name: Callable[..., Any]
    token_from: Callable[..., Any]
    # Wer zu einem Token gehört, und ob nur die Uhr dagegen ist - für
    # Routen, die das Token nicht aus einer Anfrage lesen können: Der
    # WebSocket des 3D-Hauses bekommt es in der ersten Nachricht (Punkt
    # 782). Ein Routenmodul, das die Auflösung nachbaut statt diese zu
    # nehmen, hängt irgendwann zurück - genau davor warnt der Docstring
    # von ``resolve_token`` in server.py.
    resolve_token: Callable[..., Any]
    fenster_zu: Callable[..., Any]
