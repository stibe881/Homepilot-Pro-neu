"""Ein Körper mit einem Zeichen, das sich nicht schreiben lässt, kommt gar nicht erst zu den Routen.

Gültiges JSON darf ein einzelnes Surrogat tragen (``"a\\ud83d"``): Python liest es anstandslos,
aber als UTF-8 schreiben lässt es sich nicht. Gelangt es in den Datenbestand, wird jede
Antwort, die es enthält, zur 500, und der Hub schreibt nichts mehr - bis zum Neustart, und
mit einer Ersatzschreibweise auf der Platte sogar darüber hinaus. Die Routen der Durchsage
fangen das selbst ab (``kodierbar``, ``schreibbar``); die Bestandsrouten (Name eines Geräts,
eines Zimmers, einer Szene ...) kannten die Gefahr nicht, und jede neue Route kennt sie
auch nicht, solange sie es selbst wissen muss. Darum steht die Prüfung **einmal** vor allen
Routen: Wer so einen Körper schickt, bekommt eine 422 mit einem deutschen Satz, und der
Hub bleibt heil.

Gemessen wird der Rohtext des Körpers: Ohne ``\\u`` + ``d8``…``df`` darin und ohne NUL-Byte
(der Normalfall) kostet das einen Blick durch den Text und sonst nichts. Körper über
``MAX_GEPRUEFT`` gehen ungeprüft durch (siehe dort).
"""

from __future__ import annotations

import json
import re
from typing import Any

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

SATZ_UNSCHREIBBAR = "Der Text enthält ein Zeichen, das sich nicht speichern lässt."

#: Mehr puffert die Prüfung nicht: Ein Körper in dieser Grösse ist ein Bild oder eine Sicherung,
#: kein Name und kein Satz, und die Routen dafür prüfen selbst, was sie lesen.
MAX_GEPRUEFT = 4 * 1024 * 1024

_METHODEN = frozenset({"POST", "PUT", "PATCH", "DELETE"})

# Ein Escape im Bereich der Surrogate. Ein *Paar* (``💧``) macht Python zu einem
# einzigen Zeichen - ob es einzeln steht, entscheidet erst das Lesen des JSON.
_SURROGAT = re.compile(rb"\\u[dD][89a-fA-F][0-9a-fA-F]{2}")


def hat_unschreibbares(roh: bytes) -> bool:
    """Trägt dieser JSON-Text ein Zeichen, das sich nicht als UTF-8 schreiben lässt? (rein, testbar)

    Kein JSON ist **nicht** Sache dieser Prüfung (die Route antwortet dann wie bisher),
    und ein Paar (``\\ud83d\\udca7``) ist ein Zeichen wie jedes andere."""
    # Ein JSON-Text darf auch UTF-16 oder UTF-32 sein (``json.loads`` und FastAPI erkennen das
    # selbst): Dort steht «\\ud83d» zwischen NUL-Bytes und fällt durch die Suche im Rohtext.
    # NUL-Bytes im Körper heissen darum «genau lesen», nicht «sauber».
    if b"\x00" not in roh and not _SURROGAT.search(roh):
        return False
    try:
        wert: Any = json.loads(roh)
    except (ValueError, RecursionError):
        # Tief verschachtelt ist kein Zeichenproblem, sondern Sache der Route (400 wie bisher);
        # ohne diesen Fang wäre es vor der Anmeldung eine 500 mit Traceback.
        return False
    try:
        json.dumps(wert, ensure_ascii=False).encode("utf-8")
    except (TypeError, ValueError, RecursionError):
        return True
    return False


class UnschreibbarWaechter:
    """ASGI-Zwischenschicht: weist einen JSON-Körper mit unschreibbarem Zeichen mit 422 ab.

    Eine eigene Schicht statt ``BaseHTTPMiddleware``: Die liest den Körper nicht so, dass
    die Route ihn danach noch einmal bekäme. Hier wird gepuffert und **wieder
    abgespielt**; ist der Körper grösser als ``MAX_GEPRUEFT``, geht er unverändert durch.

    Der Inhaltstyp zählt **nicht**: Die Routen der Durchsage lesen den Körper unabhängig davon
    als JSON (eine Seite kann ``text/plain`` senden, ohne dass der Browser vorher fragt), und
    was kein JSON ist - ein Bild, eine Sicherung -, fällt an der Suche nach dem ``\\u`` + ``d8``…
    oder am Lesen durch, ohne etwas zu kosten."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] not in _METHODEN:
            await self.app(scope, receive, send)
            return
        gepuffert: list[Message] = []
        gesamt = 0
        vollstaendig = False
        while True:
            nachricht = await receive()
            gepuffert.append(nachricht)
            if nachricht["type"] != "http.request":
                break  # Die Gegenstelle ist weg: nichts zu prüfen, die Route erfährt es selbst.
            gesamt += len(nachricht.get("body", b""))
            if gesamt > MAX_GEPRUEFT:
                break
            if not nachricht.get("more_body", False):
                vollstaendig = True
                break
        if vollstaendig and hat_unschreibbares(
            b"".join(m.get("body", b"") for m in gepuffert if m["type"] == "http.request")
        ):
            antwort = JSONResponse({"detail": SATZ_UNSCHREIBBAR}, status_code=422)
            await antwort(scope, receive, send)
            return

        async def abspielen() -> Message:
            if gepuffert:
                return gepuffert.pop(0)
            return await receive()

        await self.app(scope, abspielen, send)
