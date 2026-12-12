"""3D-Haus: die Seite, ihre Dateien und die Schnittstelle dahinter (Punkt 782).

Der Hub liefert eine fremde Oberfläche (NeonPlan 3D) unverändert aus und
spricht daneben ihre Sprache. Hier steht nur, was an der Tür geschieht:

  /haus3d/               die Seite, mit ihrer Content-Security-Policy
  /haus3d/bruecke.js|css die Brücke
  /haus3d/<name>.js      die eigenen Erweiterungen neben der Brücke - nur die
                         Namen aus ``EIGENE_SKRIPTE``, je eine Einzelroute
  /haus3d/neonplan/…     die mitgelieferte Oberfläche
  /api/haus3d/stand      das Haus in der Form von Home Assistant
  /api/haus3d/wetter     das Wetter draussen als fertiges Bild (Punkt 785)
  /api/haus3d/kameras, kamerabild, kamerazugriff   der Kamerablick (Punkt 786)
  /api/haus3d/bildschirme, bildschirmblatt   das Bildschirmbild (Punkt 787)
  /api/haus3d/ruf        die Backend-Befehle der Oberfläche (Plan, Bilder)
  /api/haus3d/dienst     Dienstaufrufe (``light.turn_on`` …)
  /api/haus3d/ws         was sich ändert, sofort
  /api/haus3d/uebergabe  einen Einmal-Code für das Öffnen im Browser ausstellen
  /api/haus3d/einloesen  den Code gegen das Token tauschen (offen, siehe unten)

Die Übersetzung steht in ``core/haus3d.py`` und weiss vom Hub nichts, Plan
und Ablage führt ``core/haus3ddienst.py``. Diese Datei setzt die Rechte
durch - die Oberfläche tut es nicht, sie zeigt bloss an:

- Gäste bekommen das 3D-Haus nicht, auf keinem der vier Wege.
- Der Zugang reist nie in der Adresse: Die Routen nehmen ihn nur im
  Kopf der Anfrage, die Leitung in ihrer ersten Nachricht. Ein
  ``?token=`` gilt hier nicht - anders als im Rest des Hubs.
- Im Fragment der Adresse, mit der die App den Browser öffnet, steht
  ebenso wenig ein Token: Der Browser schreibt die Adresse samt Fragment
  in seinen Verlauf, und ``replaceState`` säubert nur die Adresszeile. Dort
  steht ein Einmal-Code (``uebergabe``), den die Seite beim Start gegen das
  Token tauscht (``einloesen``) - danach ist der Verlaufseintrag wertlos.
  ``einloesen`` steht ohne Anmeldung am Hub offen - und gehört trotzdem nicht
  ins Internet: ``docs/oeffentliche-adresse.md`` gibt nur das Push-Bild (und,
  wenn eingerichtet, die drei Pfade für Google Home) frei, und der dortige
  nginx-Block lässt ``/api/haus3d/`` zu 404 werden. Er braucht keine
  Anmeldung, weil er sie erst herausgibt. Was ihn trägt: 256 Bit Zufall, einmalig, zwei Minuten, nur
  im Arbeitsspeicher (``core/haus3duebergabe.py``), der Code nur im Körper
  und nie in der Adresse - und ein toter Code ist kein Fehlversuch der
  Bremse, sonst sperrte ein aus dem Verlauf geöffneter Reiter das Gerät aus.
- Geräte gibt es nur über ``ctx.visible``: Was jemand in der App nicht
  sieht, steht auch hier nicht.
- Geschaltet wird **nur** durch die Routen-Funktion, durch die auch ein
  Tipp auf die Kachel geht. Dort greifen Kind-Sperre, Probierkonto,
  Alarm-PIN und Zugriffsprotokoll - stünde hier ein eigener Befehlsweg,
  hinge er irgendwann hinter jenem zurück.
- Szenen des Hubs prüfen von sich aus weder Probierkonto noch
  Raumschranke. Deshalb kommt eine Szene nur durch, wenn der Benutzer
  jedes ihrer Geräte sieht und keines ein Schloss oder die Alarmanlage
  ist (``haus3d.erlaubte_szenen``) - und für ein Probierkonto gar nicht.

Zeilen ``haus3d ereignis=… schluessel=wert`` im Log sagen, was abgelehnt
wurde.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.requests import ClientDisconnect

from ...core import (
    haus3d,
    haus3dbild,
    haus3dbildschirm,
    haus3ddienst,
    haus3dkamera,
    haus3dplan,
    haus3duebergabe,
    haus3dwetter,
    zugriff,
)
from ...core import throttle as throttle_module
from ...core.entity import EntityKind
from ...core.haus3dplan import HAUPTPLAN, PlanFehler
from ...core.users import Role, User
from ..context import ApiContext
from ..models import CommandRequest
from . import haus3ddurchsage as routen_durchsage
from . import haus3dklang as routen_klang

log = logging.getLogger(__name__)

# Seite, Brücke und die mitgelieferte Oberfläche liegen als Daten im Paket
# (``hub/homepilot/haus3d``) - von hier aus zwei Ordner höher.
ORDNER = Path(__file__).resolve().parents[2] / "haus3d"

# Die eigenen Dateien neben der Brücke, die sie nachlädt (Punkt 784) - HomePilots
# eigene Fassungen dessen, was NeonPlan als Erweiterung verkauft. Eine feste
# Liste von Namen, je mit einer eigenen Einzelroute nach dem Muster von
# ``/haus3d/bruecke.js`` und ohne Pfadparameter: Aus ``/haus3d/{name}`` könnte man
# ``seite.html`` ohne ihre Richtlinie, ``pruefsummen.json`` oder ``HERKUNFT.md``
# herausholen. Dieselbe Liste steht in bruecke.js (``ERWEITERUNGEN``); ein Test
# hält beide und die Dateien im Ordner gegeneinander. Offen, ohne Anmeldung, wie
# die Brücke selbst: Im Skript steht kein Geheimnis und nichts Persönliches.
EIGENE_SKRIPTE = ("buehne.js", "wetter.js", "kamera.js", "bildschirm.js", "durchsage.js", "klang.js")

# So viel nimmt ``ruf`` höchstens an. Ein Bild kommt als Data-URL und darf
# acht Megabyte haben (haus3dplan.MAX_BILD_ZEICHEN), eine Sicherung trägt
# den ganzen Plan; zwölf lassen beidem Luft. Der Hub selbst kennt keine
# Grenze - ohne diese läse er, was immer jemand schickt.
MAX_RUF = 12 * 1024 * 1024
# Ein Dienstaufruf nennt ein paar Geräte und ein paar Zahlen.
MAX_DIENST = 64 * 1024
# Der Körper von ``einloesen`` trägt einen Code von 43 Zeichen in einem
# Objekt - ein Kilobyte ist grosszügig. Die Route ist offen: Wer sie
# anruft, ist noch niemand, und so viel liest der Hub von ihm.
MAX_EINLOESEN = 1024
# Was der Browser über den WebSocket schickt, ist kurz: die Anmeldung mit
# dem Token, danach nur noch «ping» (Zeichen).
MAX_NACHRICHT = 4096
# So lange darf sie auf sich warten lassen (Sekunden).
ANMELDEFRIST = 10.0
# Der Körper von ``kamerazugriff``: eine Liste von Kennungen und ein Wort.
MAX_ZUGRIFF = 4096
# Der Körper von ``bildschirme``: die Einstellung (16 KB, wie sie auf der Platte
# höchstens liegt) mit etwas Luft für die Hülle; ``bildschirmblatt`` trägt nur eine Kennung.
MAX_BILDSCHIRME = 20 * 1024
MAX_BLATT = 512
# So lange wartet der Hub auf ein Standbild vom Controller einer Kamera
# (Sekunden); die Seite fragt im Takt weiter, ein Hängenbleiben kostet sie
# nur einen Takt.
BILDFRIST = 10.0
# So viele Meldungen dürfen für eine Leitung anstehen, die nicht abnimmt.
WARTESCHLANGE = 2000
# Der Takt für alles, wofür es kein Ereignis gibt: Sonne, Szenen (Sekunden).
TAKT = 300.0
# Ein Dienstaufruf wartet auf ein Gerät so lange, dann kommt das nächste
# dran (Sekunden). Die Integrationen haben ihre eigene Frist je Befehl -
# Tuya 15 s, Matter 30 s -, und ein stromloses Gerät kostet sie jedes Mal
# ganz. Hintereinander ergäbe das die 30 s, nach denen die Brücke aufgibt.
GEDULD = 2.0
# So lange wartet der ganze Aufruf höchstens - unter den 30 s, die die
# Brücke gibt (``WARTEN_DIENST`` in bruecke.js; ein Test hält es fest).
GESAMTFRIST = 20.0

# Zell LU - derselbe Ersatz wie überall, wo der Hub mit der Sonne rechnet
# (integrations/shading.py).
STANDORT = (47.13844, 7.92059)

# Geht auch als Grund durch den WebSocket, und der fasst 123 Bytes.
SATZ_GAST = "Das 3D-Haus ist für Gäste nicht freigegeben."
SATZ_ADRESSE = "Das 3D-Haus nimmt den Zugang nur im Kopf der Anfrage an, nicht in der Adresse."
SATZ_ZU_GROSS = "Das ist zu gross für den Hub - höchstens {grenze} je Anfrage."
SATZ_OHNE_LAENGE = "Der Anfrage fehlt die Angabe, wie lang sie ist."
SATZ_VERSCHLUCKT = "Der Hub hat sich dabei verschluckt - Näheres steht in seinem Log."
SATZ_ABGEBROCHEN = "Die Anfrage ist unterwegs abgebrochen."
SATZ_KEIN_BILD = "Die Kamera liefert gerade kein Bild."
SATZ_BLATT_FORM = "Der Aufruf braucht «moebel» (die Kennung eines Bildschirms)."
SATZ_ZUGRIFF_FORM = "Der Aufruf braucht «kameras» (eine Liste von Kennungen) und «wie» (blatt oder wand)."
# Für jeden Code, der nicht gilt - erfunden, schon eingelöst, abgelaufen:
# Der Hub unterscheidet es in der Antwort nicht (nur im Log).
SATZ_CODE_TOT = "Dieser Code gilt nicht mehr - öffne das 3D-Haus noch einmal aus HomePilot."
SATZ_CODE_ADRESSE = "Der Code gehört in den Körper der Anfrage, nicht in die Adresse."
# Der Satz für ein Gerät, das nach der Gesamtfrist noch nicht geantwortet
# hat - und das der Hub nicht abbricht: Ein Beamer oder eine PlayStation
# braucht zum Aufwachen länger (Punkt 768).
SATZ_NOCH_NICHT = "Antwortet noch nicht - der Hub versucht es weiter."

# Codes, mit denen die Leitung schliesst. Die ersten drei wie bei ``/ws``;
# 4404 gibt es nur hier, weil ein Gast dort hereindarf und hier nicht.
CODE_ABGEMELDET = 4401
CODE_FENSTER_ZU = 4403
CODE_KEIN_ZUTRITT = 4404
CODE_GEBREMST = 4429
# Für alles, was kein Rauswurf ist (keine Anmeldung, Leitung nimmt nicht
# ab): Die Brücke verbindet auf jeden anderen Code hin mit Pause neu.
CODE_REGELVERSTOSS = 1008
CODE_SPAETER = 1013

_HOST = re.compile(r"[A-Za-z0-9.\-:\[\]]+")
_ZONE = re.compile(r"[A-Za-z][A-Za-z0-9_+\-]*(?:/[A-Za-z0-9_+\-]+){1,2}|UTC")


def csp(host: str | None) -> str:
    """Die Content-Security-Policy der Seite (rein, testbar).

    Sie ist die Sicherung gegen gespeicherte Inhalte: Ein Plan oder eine
    eingespielte Sicherung trägt Namen und Texte, und die Oberfläche setzt
    an mindestens einer Stelle ``innerHTML``. Mit ``script-src 'self'``
    läuft daraus nichts - deshalb wird diese Zeile nie gelockert, um einen
    Hinweis in der Konsole loszuwerden.

    ``connect-src`` nennt neben ``'self'`` den Hub als WebSocket-Adresse:
    Ältere Safari-Fassungen zählen ``ws://`` nicht zu ``'self'``. Der Host
    kommt aus dem Kopf der Anfrage und damit von aussen - er geht nur
    hinein, wenn er nichts enthält, was in der Richtlinie etwas bedeutet
    (Leerzeichen, Strichpunkt, Anführungszeichen).
    """
    verbinden = "'self'"
    if host and len(host) <= 255 and _HOST.fullmatch(host):
        verbinden += f" ws://{host} wss://{host}"
    return "; ".join(
        (
            "default-src 'self'",
            "script-src 'self'",
            "worker-src 'none'",
            # Die Oberfläche setzt Stile an ihren Elementen.
            "style-src 'self' 'unsafe-inline'",
            "img-src 'self' data: blob:",
            "font-src 'self' data:",
            f"connect-src {verbinden}",
            # Die Web-Fassung der App rahmt die Seite ein - sonst niemand.
            "frame-ancestors 'self'",
            "base-uri 'none'",
            "form-action 'none'",
            "object-src 'none'",
        )
    )


def zeitzone(roh: str | None) -> str | None:
    """``TZ`` des Hubs, wenn es wie ein IANA-Name aussieht - sonst nichts (rein, testbar).

    Im Abbild steht dort «Europe/Zurich», anderswo auch eine POSIX-Regel
    («CET-1CEST,M3.5.0,M10.5.0/3») oder gar nichts. Die Oberfläche reicht
    den Wert an die Zeitrechnung des Browsers, und die kennt nur Namen -
    ohne Angabe nimmt sie die Zone des Browsers, was im eigenen Haus
    dasselbe ist.
    """
    name = (roh or "").strip().removeprefix(":")
    return name if _ZONE.fullmatch(name) else None


def einziges_ziel(data: Any) -> str:
    """Die eine Kennung, die ein Dienstaufruf nennt - sonst leer (rein, testbar).

    Für die Absage auf den Aufruf als Ganzes: Nennt er genau ein Gerät,
    setzt die Brücke dessen Namen vor den Satz.
    """
    ziel = data.get("entity_id") if isinstance(data, dict) else None
    if isinstance(ziel, list) and len(ziel) == 1:
        ziel = ziel[0]
    return ziel if isinstance(ziel, str) else ""


def meldung(
    ha_id: str,
    state: dict[str, Any] | None,
    eintrag: dict[str, Any] | None = None,
    geraet: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Eine Zustandsmeldung für die Leitung (rein, testbar).

    ``state: None`` heisst: Diese Entität gibt es nicht mehr. ``eintrag``
    und ``geraet`` als ``None`` heissen dagegen «unverändert».
    """
    return {
        "type": "zustand",
        "entity_id": ha_id,
        "state": state,
        "eintrag": eintrag,
        "geraet": geraet,
    }


class Gedaechtnis:
    """Was eine Leitung schon gesendet hat - und was daraufhin fällig ist.

    Ohne Hub und ohne Leitung: Geräte und Szenen kommen als Wörterbücher
    herein, heraus kommen die Nachrichten (testbar).

    Die Ereignisse des Hubs reichen für die Oberfläche nicht aus:
    ``entity_removed`` nennt nur die Hub-Kennung, nicht die Entitäten, die
    daraus geworden waren. Ein Gerät kann verschwinden, ohne entfernt zu
    sein (ein Kind verliert den Raum, zwei Geräte werden zusammengefasst).
    Wechselt die Art, trägt es eine neue Kennung, und die alte bliebe als
    Geist im Bild stehen. Und für Räume und Szenen gibt es gar kein
    Ereignis. Deshalb wird nicht das Ereignis weitergereicht, sondern
    verglichen: was jetzt gilt, gegen das, was zuletzt hinausging.
    """

    def __init__(self) -> None:
        # Hub-Kennung → Geräteeintrag und Entitäten, wie sie hinausgingen.
        self._geraete: dict[str, dict[str, Any]] = {}
        # HA-Kennung → das Hub-Gerät, dem sie gehört. Zwei Geräte mit
        # derselben Kennung dürfte es nicht geben; wenn doch, gilt das
        # erste - wie in ``haus3d.stand``.
        self._vergeben: dict[str, str] = {}
        self._szenen: dict[str, dict[str, Any]] = {}
        self._sonne: dict[str, Any] | None = None
        self._bereiche: dict[str, Any] | None = None

    def _eigene(self, hub_id: str, bild: haus3d.Abbild | None) -> dict[str, haus3d.Teil]:
        """Die Entitäten eines Geräts, die nicht schon einem anderen gehören."""
        if bild is None:
            return {}
        teile = {
            ha_id: teil
            for ha_id, teil in bild["teile"].items()
            if self._vergeben.get(ha_id, hub_id) == hub_id
        }
        # Ohne die Hauptentität gibt es das Gerät nicht (wie im Stand).
        return teile if bild["kennung"] in teile else {}

    def _szenen_jetzt(
        self, szenen: list[dict[str, Any]], geraete: list[dict[str, Any]], start: datetime | None
    ) -> dict[str, dict[str, Any]]:
        jetzt: dict[str, dict[str, Any]] = {}
        for szene in haus3d.erlaubte_szenen(szenen, geraete):
            bild = haus3d.szenen_abbild(szene, start)
            if bild["kennung"] not in self._vergeben and bild["kennung"] not in jetzt:
                jetzt[bild["kennung"]] = {"state": bild["state"], "eintrag": bild["eintrag"]}
        return jetzt

    def merken(
        self,
        geraete: list[dict[str, Any]],
        szenen: list[dict[str, Any]],
        bereiche: dict[str, Any],
        sonne: dict[str, Any] | None,
        start: datetime | None,
    ) -> None:
        """Festhalten, was mit dem ganzen Stand hinausgegangen ist.

        Dieselben Listen wie für ``haus3d.stand`` und in derselben
        Reihenfolge - sonst gälte bei doppelten Kennungen hier ein
        anderes Gerät als gesendet als im Stand.
        """
        self._geraete, self._vergeben = {}, {}
        for entity in geraete:
            hub_id = str(entity.get("id"))
            bild = haus3d.abbild(entity, start)
            teile = self._eigene(hub_id, bild)
            if bild is None or not teile:
                continue
            for ha_id in teile:
                self._vergeben[ha_id] = hub_id
            self._geraete[hub_id] = {"geraet": bild["geraet"], "teile": teile}
        self._szenen = self._szenen_jetzt(szenen, geraete, start)
        self._sonne = sonne
        self._bereiche = bereiche

    def kennungen(self) -> set[str]:
        """Jede Kennung, die die Oberfläche gerade für vorhanden hält."""
        gesendet = set(self._vergeben) | set(self._szenen)
        if self._sonne is not None:
            gesendet.add(str(self._sonne.get("entity_id")))
        return gesendet

    def geraet(
        self, hub_id: str, entity: dict[str, Any] | None, start: datetime | None
    ) -> list[dict[str, Any]]:
        """Ein Gerät, wie es jetzt ist - ``None``, wenn es für diesen Benutzer
        nicht (mehr) da ist. Gibt zurück, was sich dadurch in HA-Form ändert."""
        bild = haus3d.abbild(entity, start) if entity is not None else None
        teile = self._eigene(hub_id, bild)
        alt = self._geraete.get(hub_id)
        alte_teile: dict[str, Any] = alt["teile"] if alt else {}
        nachrichten: list[dict[str, Any]] = []
        # Erst, was es nicht mehr gibt: Nach einem Artwechsel trägt das
        # Gerät eine neue Kennung, und die alte muss weg sein, bevor die
        # neue kommt - sonst stünde es einen Augenblick doppelt im Haus.
        for ha_id in alte_teile:
            if ha_id not in teile:
                self._vergeben.pop(ha_id, None)
                nachrichten.append(meldung(ha_id, None))
        if bild is None or not teile:
            self._geraete.pop(hub_id, None)
            return nachrichten
        geraet_anders = alt is None or alt["geraet"] != bild["geraet"]
        for ha_id, teil in teile.items():
            vorher = alte_teile.get(ha_id)
            if vorher is None:
                # Neu für die Oberfläche: alles dazu. Auch der
                # Geräteeintrag - die Brücke räumt ein Gerät weg, sobald
                # kein Eintrag mehr darauf zeigt.
                self._vergeben[ha_id] = hub_id
                nachrichten.append(meldung(ha_id, teil["state"], teil["eintrag"], bild["geraet"]))
                continue
            eintrag_anders = vorher["eintrag"] != teil["eintrag"]
            # Ein geänderter Geräteeintrag (Name, Raum) reist mit der
            # Hauptentität - einmal genügt.
            mit_geraet = geraet_anders and ha_id == bild["kennung"]
            if not eintrag_anders and not mit_geraet and vorher["state"] == teil["state"]:
                continue
            nachrichten.append(
                meldung(
                    ha_id,
                    teil["state"],
                    teil["eintrag"] if eintrag_anders else None,
                    bild["geraet"] if mit_geraet else None,
                )
            )
        self._geraete[hub_id] = {"geraet": bild["geraet"], "teile": teile}
        return nachrichten

    def raeume(self, raeume: list[str]) -> list[dict[str, Any]]:
        """Die Raumliste gegen die gesendete halten - ein Raum entsteht im
        Hub, indem ihm ein Gerät zugewiesen wird, ohne eigenes Ereignis."""
        bereiche = haus3d.bereiche(raeume)
        if bereiche == self._bereiche:
            return []
        self._bereiche = bereiche
        return [{"type": "bereiche", "areas": bereiche}]

    def abgleich(
        self,
        geraete: list[dict[str, Any]],
        szenen: list[dict[str, Any]],
        raeume: list[str],
        sonne: dict[str, Any],
        start: datetime | None,
    ) -> list[dict[str, Any]]:
        """Alles gegen das Gesendete halten - der Lauf im Fünf-Minuten-Takt.

        Für die Sonne und die Szenen des Hubs ist er der einzige Weg. Die
        Geräte gehen mit durch, weil sich auch ändern kann, **wer** fragt:
        Bekommt ein Kind einen Raum weggenommen, meldet kein Gerät etwas.
        """
        nachrichten = self.raeume(raeume)
        sichtbar = {str(entity.get("id")): entity for entity in geraete}
        # Zuerst, was verschwunden ist - damit eine frei gewordene Kennung
        # frei ist, bevor ein anderes Gerät sie braucht.
        for hub_id in [k for k in self._geraete if k not in sichtbar]:
            nachrichten += self.geraet(hub_id, None, start)
        for hub_id, entity in sichtbar.items():
            nachrichten += self.geraet(hub_id, entity, start)
        jetzt = self._szenen_jetzt(szenen, geraete, start)
        for kennung in self._szenen:
            if kennung not in jetzt and kennung not in self._vergeben:
                nachrichten.append(meldung(kennung, None))
        for kennung, teil in jetzt.items():
            vorher = self._szenen.get(kennung)
            if vorher == teil:
                continue
            eintrag_anders = vorher is None or vorher["eintrag"] != teil["eintrag"]
            nachrichten.append(
                meldung(kennung, teil["state"], teil["eintrag"] if eintrag_anders else None)
            )
        self._szenen = jetzt
        if sonne != self._sonne:
            self._sonne = sonne
            nachrichten.append(meldung(str(sonne.get("entity_id")), sonne))
        return nachrichten


class Haus3dStatics(StaticFiles):
    """Die mitgelieferten Dateien, bei jedem Öffnen nachgefragt.

    Die Bündel tragen keinen Hash im Namen. Ohne ``no-cache`` hielte der
    Browser - vor allem die Homescreen-Fassung auf dem iPad - nach einem
    Update des Hubs die alte Oberfläche fest, während die Brücke daneben
    schon die neue ist. ``no-cache`` heisst nachfragen: Hat sich nichts
    geändert, antwortet ``StaticFiles`` mit 304 statt mit drei Megabyte.
    Eine Route mit ``FileResponse`` könnte das nicht - die beantwortet
    ``If-None-Match`` nicht.

    ``nosniff``, damit der Browser nichts aus diesem Ordner als etwas
    anderes liest, als die Endung sagt.
    """

    def file_response(self, *args: Any, **kwargs: Any) -> Response:
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response


def _fassung() -> str:
    """Welche Fassung der Oberfläche im Paket liegt - aus den Prüfsummen,
    damit die Zahl nicht an zwei Stellen steht."""
    try:
        angaben = json.loads((ORDNER / "pruefsummen.json").read_text("utf-8"))
    except (OSError, ValueError):
        return ""
    return str(angaben.get("fassung") or "") if isinstance(angaben, dict) else ""


def satz_zu_gross(grenze: int) -> str:
    """Der Satz für einen zu grossen Körper, mit der Grenze der **Route** (rein, testbar).

    Ein fester «höchstens 1 MB» log bei den kleinen Routen: ``kamerazugriff``
    nimmt 4096 Bytes, ``einloesen`` ein Kilobyte - wer 100 KB schickte, las
    «höchstens 1 MB» und fand die Absage unverständlich."""
    if grenze >= 1024 * 1024:
        return SATZ_ZU_GROSS.format(grenze=f"{max(1, grenze // (1024 * 1024))} MB")
    if grenze >= 1024:
        return SATZ_ZU_GROSS.format(grenze=f"{grenze // 1024} KB")
    return SATZ_ZU_GROSS.format(grenze=f"{grenze} Bytes")


async def _koerper(request: Request, grenze: int) -> bytes:
    """Den Körper einer Anfrage lesen - aber nie mehr als ``grenze`` Bytes.

    Erst die angesagte Länge, dann beim Lesen dieselbe Grenze noch
    einmal: Die Ansage stammt vom Absender. Ohne Ansage (stückweise
    gesendet) gibt es nichts, woran sich vorab messen liesse - ein Browser
    schickt sie immer mit.
    """
    zu_gross = satz_zu_gross(grenze)
    try:
        angesagt = int(request.headers.get("content-length", ""))
    except ValueError:
        raise HTTPException(status_code=413, detail=SATZ_OHNE_LAENGE) from None
    if angesagt < 0 or angesagt > grenze:
        raise HTTPException(status_code=413, detail=zu_gross)
    stuecke: list[bytes] = []
    gelesen = 0
    try:
        async for stueck in request.stream():
            gelesen += len(stueck)
            if gelesen > grenze:
                raise HTTPException(status_code=413, detail=zu_gross)
            stuecke.append(stueck)
    except ClientDisconnect:
        # Der Absender ist mitten im Hochladen gegangen (Reiter zu, WLAN
        # weg). Die übrigen Routen des Hubs bleiben dabei still, weil
        # FastAPI den Körper liest und daraus eine 400 macht, die niemand
        # mehr liest - dasselbe hier, statt eines «Exception in ASGI
        # application» mit ganzem Traceback, der im Log wie ein Absturz
        # aussieht. Nur dieser eine Abbruch, nichts anderes.
        raise HTTPException(status_code=400, detail=SATZ_ABGEBROCHEN) from None
    return b"".join(stuecke)


def _objekt(roh: bytes | str) -> dict[str, Any] | None:
    """Was da kam, als JSON-Objekt - ``None``, wenn es keines ist."""
    try:
        wert = json.loads(roh)
    except (ValueError, RecursionError):
        return None
    return wert if isinstance(wert, dict) else None


async def _text(websocket: WebSocket) -> str | None:
    """Die nächste Nachricht als Text - ``None`` für alles andere (Binärdaten)."""
    nachricht = await websocket.receive()
    if nachricht["type"] == "websocket.disconnect":
        raise WebSocketDisconnect(nachricht.get("code") or 1000)
    text = nachricht.get("text")
    return text if isinstance(text, str) else None


async def _schliessen(websocket: WebSocket, code: int, grund: str) -> None:
    """Die Leitung schliessen - auch wenn die Gegenseite schon weg ist."""
    try:
        await asyncio.wait_for(websocket.close(code=code, reason=grund), 5)
    except (RuntimeError, OSError, WebSocketDisconnect, TimeoutError):
        pass


def register(app: FastAPI, ctx: ApiContext) -> None:
    hub = ctx.hub
    fassung = _fassung()

    def endpunkt(pfad: str, methode: str) -> Any:
        """Die Funktion hinter einer Route des Hubs (wie in routes/googlehome.py)."""
        for route in app.routes:
            if getattr(route, "path", None) == pfad and methode in (
                getattr(route, "methods", None) or ()
            ):
                ziel = getattr(route, "endpoint", None)
                if ziel is not None:
                    return ziel
        raise RuntimeError(f"Die Route {pfad} fehlt.")

    def bewohner(request: Request) -> User:
        """Wer fragt - und Gäste bleiben draussen (Entscheid 4)."""
        # Kein Token in der Adresse (Entscheid 8): Der Rest des Hubs nimmt
        # ``?token=`` an, weil ein <img> keinen Kopf mitschicken kann - und
        # genau so landet ein Zugang im Verlauf, im Log eines Proxys, in
        # einem weitergeschickten Link. Hier gilt eine solche Adresse gar
        # nicht, auch nicht neben einem richtigen Kopf: Was nie
        # funktioniert, baut auch später niemand ein.
        if "token" in request.query_params:
            raise HTTPException(status_code=401, detail=SATZ_ADRESSE)
        user: User = ctx.current_user(request)
        if user.role == Role.GUEST:
            raise HTTPException(status_code=403, detail=SATZ_GAST)
        return user

    # Die offenen Codes liegen je App im Arbeitsspeicher und nirgends sonst:
    # Ein Neustart des Hubs vergisst sie, und das ist gewollt.
    uebergaben = haus3duebergabe.Uebergaben()

    def standort() -> tuple[float, float]:
        """Wo das Haus steht - wie die Beschattung es liest (integrations/shading.py)."""
        location = hub.config.location or {}
        try:
            return (
                float(location.get("latitude", STANDORT[0])),
                float(location.get("longitude", STANDORT[1])),
            )
        except (TypeError, ValueError):
            return STANDORT

    def startzeit() -> datetime:
        # Der Ersatz-Zeitpunkt für alles, dessen letzten Wechsel der Hub
        # nicht kennt - fest, damit derselbe Zustand zweimal gleich aussieht.
        return datetime.fromtimestamp(hub.started_at, UTC)

    def sichtbar(user: User, entities: Any) -> list[dict[str, Any]]:
        """Die Geräte, die dieses Konto im 3D-Haus sieht.

        ``ctx.visible`` plus eine Regel, die nur das 3D-Haus kennt: Ein Kind
        **ohne Raumliste** sieht keine Kamera (Punkt 786) - in der App gilt für
        «keine Raumliste» das ganze Haus. Eine Stelle für den Stand, den
        WebSocket, die Dienste und den Kamerablick: Was eine von ihnen
        verschweigt, nennt keine andere."""
        liste: list[dict[str, Any]] = ctx.visible(user, entities)
        return haus3dkamera.ohne_gesperrte_kameras(liste, user.role, user.rooms, user.simple_rooms)

    def lage(user: User) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Die Geräte, die dieser Benutzer sieht, und alle Szenen des Hubs.

        Welche Szenen davon erlaubt sind, entscheidet die Übersetzung an
        genau dieser Geräteliste.
        """
        geraete = sichtbar(user, hub.registry.all())
        return geraete, [szene.as_dict() for szene in hub.scenes.scenes]

    def stand_aus(
        user: User, geraete: list[dict[str, Any]], szenen: list[dict[str, Any]]
    ) -> dict[str, Any]:
        lat, lon = standort()
        config: dict[str, Any] = {
            "unit_system": {"temperature": "°C", "length": "km"},
            "language": "de",
        }
        # Keine Koordinaten (Entscheid 3): «Umgebung laden» schickte sie
        # sonst an einen fremden Kartendienst. Die Sonne rechnet der Hub.
        zone = zeitzone(os.environ.get("TZ"))
        if zone:
            config["time_zone"] = zone
        return {
            **haus3d.stand(
                geraete,
                szenen,
                hub.known_rooms(),
                datetime.now(UTC),
                lat,
                lon,
                start=startzeit(),
            ),
            # Dieselbe Frage wie beim Speichern: Die Oberfläche zeigt den
            # Editor genau dann, wenn er auch speichern darf.
            "user": {"name": user.name, "is_admin": haus3ddienst.darf_zeichnen(user)},
            "config": config,
            "plan": hub.haus3d.stand_plan(),
            "fassung": fassung,
        }

    # ── Seite und Dateien ───────────────────────────────────────────────
    #
    # Offen wie die Web-Fassung der App: Darin steht kein Geheimnis, und
    # anmelden muss sich die Seite ohnehin erst bei der Schnittstelle.

    paket = Haus3dStatics(directory=str(ORDNER), check_dir=False)
    if (ORDNER / "neonplan").is_dir():
        # Als Mount und vor ``_serve_web`` eingehängt: So gewinnt der Pfad
        # gegen die Web-Fassung der App, die auf «/» liegt.
        app.mount(
            "/haus3d/neonplan",
            Haus3dStatics(directory=str(ORDNER / "neonplan")),
            name="haus3d-neonplan",
        )
    else:
        # Ein Abbild ohne die Paketdaten (pyproject.toml, package-data):
        # Der Hub soll deswegen laufen - nur das 3D-Haus fehlt dann.
        log.warning("haus3d ereignis=paket_fehlt ordner=%s", ORDNER)

    @app.get("/haus3d", include_in_schema=False)
    async def haus3d_ohne_schraegstrich(request: Request) -> RedirectResponse:
        """Ohne Schrägstrich am Ende löste der Browser «bruecke.js» gegen
        «/» auf - und mit gesetztem ``web_root`` finge die Web-Fassung der
        App den Pfad ab. Bezogen statt fest, wie alles an der Seite: So
        stimmt es auch hinter einem Proxy, der den Hub unter einem
        Unterpfad führt. Das Fragment mit dem Zugang nimmt der Browser
        von selbst mit."""
        abfrage = request.url.query
        return RedirectResponse("haus3d/" + (f"?{abfrage}" if abfrage else ""), status_code=307)

    @app.get("/haus3d/", include_in_schema=False)
    async def haus3d_seite(request: Request) -> HTMLResponse:
        try:
            inhalt = await asyncio.to_thread((ORDNER / "seite.html").read_bytes)
        except OSError:
            raise HTTPException(
                status_code=404, detail="Das 3D-Haus fehlt in dieser Fassung des Hubs."
            ) from None
        return HTMLResponse(
            inhalt,
            headers={
                # Nachfragen statt festhalten: Nach einem Update des Hubs
                # soll die neue Seite kommen, nicht die von letzter Woche.
                "Cache-Control": "no-cache",
                "Content-Security-Policy": csp(request.headers.get("host")),
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
            },
        )

    # Die Brücke einzeln und nicht der ganze Ordner als Mount: ``seite.html``
    # darf nie ohne ihre Richtlinie hinausgehen.
    @app.get("/haus3d/bruecke.js", include_in_schema=False)
    async def haus3d_bruecke(request: Request) -> Response:
        return await paket.get_response("bruecke.js", request.scope)

    @app.get("/haus3d/bruecke.css", include_in_schema=False)
    async def haus3d_stil(request: Request) -> Response:
        return await paket.get_response("bruecke.css", request.scope)

    def eigenes_skript(name: str) -> None:
        # Eine Route je Name, der Name steht im Pfad ausgeschrieben - nie als
        # Parameter, nie aus der Anfrage gelesen.
        async def haus3d_skript(request: Request) -> Response:
            return await paket.get_response(name, request.scope)

        app.add_api_route(
            f"/haus3d/{name}", haus3d_skript, methods=["GET"], include_in_schema=False
        )

    for skript in EIGENE_SKRIPTE:
        eigenes_skript(skript)

    # ── Schnittstelle ───────────────────────────────────────────────────

    def absage(code: str, message: str) -> JSONResponse:
        return JSONResponse({"ok": False, "error": {"code": code, "message": message}})

    @app.get("/api/haus3d/stand")
    async def haus3d_stand(request: Request) -> JSONResponse:
        """Das ganze Haus, wie dieser Benutzer es sehen darf."""
        user = bewohner(request)
        return JSONResponse(stand_aus(user, *lage(user)))

    @app.get("/api/haus3d/wetter")
    async def haus3d_wetter(request: Request) -> JSONResponse:
        """Das Wetter draussen als fertiges Bild (Punkt 785) - nur lesend.

        Die Seite zeichnet daraus Wolken, Regen, Schnee, Nebel und Blitze
        (``wetter.js``). Sie bekommt nicht die Entität, sondern was gezeichnet
        wird (``core/haus3dwetter.py``), nie Koordinaten, Ortsname oder
        Kennung. Das Wetter bleibt aus ``stand``: Es gibt keinen Weg, es als
        Gerät zu bedienen, und NeonPlans gesperrte Wetteranzeige springt davon
        nicht an.

        Kinder sehen es auch mit Raumschranke - Entscheid des Nutzers: Das
        Wetter hat keinen Raum und ist nicht sensibel (``darf_wetter_sehen``;
        die App-Liste zeigt es einem Kind mit Raumliste *nicht* - hier ist es
        bewusst anders). Die Ausnahme gilt für
        diese eine Art: Gesucht werden nur Wetter-Entitäten, und kein anderes
        Gerät kommt dadurch an der Schranke vorbei. Gäste sind wie überall im
        3D-Haus draussen (``bewohner``). Ein Anwendungsfehler gibt es hier
        nicht; wo es nichts zu zeichnen gibt, sagt die Antwort es (``grund``).
        """
        user = bewohner(request)
        entity: dict[str, Any] | None = None
        if haus3dwetter.darf_wetter_sehen(user.role):
            wetter = sorted(
                (e for e in hub.registry.all() if e.kind == EntityKind.WEATHER),
                key=lambda e: e.id,
            )
            entity = wetter[0].as_dict() if wetter else None
        lat, lon = standort()
        hoehe = haus3d.sonne(datetime.now(UTC), lat, lon)["attributes"]["elevation"]
        antwort = haus3dwetter.wetterbild(entity, time.time(), hoehe)
        # Ob dieses Konto an einem geteilten Wandtablet hängt: Dort ist der
        # Regen von sich aus aus (Entscheid des Nutzers) - die Seite wählt
        # danach ihre Standardstufe. Eigenschaft des Kontos, kein Geheimnis.
        antwort["geteilt"] = bool(user.shared)
        return JSONResponse(antwort, headers={"Cache-Control": "no-store"})

    # ── Kamerablick (Punkt 786) ─────────────────────────────────────────

    bilder = haus3dbild.Bildablage()
    protokollpause = haus3dkamera.Protokollpause()

    def protokollbudget_melden(wer: str) -> None:
        """Ein Hinweis im Log, wenn ein Konto sein Stundenbudget an Protokollzeilen verbraucht hat."""
        if protokollpause.budget_hinweis(wer, time.monotonic()):
            log.warning(
                "haus3d ereignis=protokollbudget_leer wer=%s je_stunde=%d - weitere Kamerazugriffe "
                "dieses Kontos stehen bis zur nächsten Stunde nicht im Zugriffsprotokoll",
                wer, haus3dkamera.ZEILEN_JE_STUNDE,
            )

    # Was sich nur mit dem Plan ändert, wird je Revision gerechnet und
    # aufgehoben: die Plätze samt gekappten Fächern und die Kennungen der
    # Geräte darin. Die Namen kommen je Anfrage dazu, nach den Rechten.
    plan_stand: dict[str, Any] = {"revision": None, "plaetze": {}, "geraete": []}

    def plan_der_kameras() -> tuple[int, dict[str, dict[str, Any]], list[tuple[str, str, float, float]]]:
        revision, plan = hub.haus3d.plan_lesen()
        if plan_stand["revision"] != revision:
            plaetze = haus3dkamera.kameraplaetze(plan)
            gesehen = haus3dkamera.geraeteplaetze(plan)
            for platz in plaetze.values():
                platz["blick"] = haus3dkamera.blick_kennungen(platz["etage"], platz["fach"], gesehen)
            plan_stand.update(revision=revision, plaetze=plaetze, geraete=gesehen)
        return revision, plan_stand["plaetze"], plan_stand["geraete"]

    def kameras_von(user: User) -> dict[str, dict[str, Any]]:
        """Die Kameras, die dieses Konto sehen darf, nach ihrer Kennung der Oberfläche.

        Dieselbe Auswahl wie im Stand (``sichtbar``), nur auf Kameras
        eingeengt: Der Gleichheitstest in ``test_haus3d_kamera.py`` hält beide
        für jedes Konto gegeneinander."""
        sehen = sichtbar(
            user, [e for e in hub.registry.all() if e.kind == EntityKind.CAMERA]
        )
        aus: dict[str, dict[str, Any]] = {}
        for entity in sehen:
            ha_id = haus3d.kennung(entity)
            if ha_id is not None and ha_id.startswith("camera."):
                aus.setdefault(ha_id, entity)
        return aus

    @app.get("/api/haus3d/kameras")
    async def haus3d_kameras(request: Request) -> JSONResponse:
        """Die Kameras, die dieses Konto sieht - Zustand, Ort, Fächer, Spur (Punkt 786).

        Nur lesend, nie ein Bild und nie eine Adresse: Die Seite bekommt, was
        sie zeichnet (``core/haus3dkamera.py``), und holt ein Bild erst, wenn
        jemand eine Kamera öffnet (``kamerabild``). Wer keine Kamera sieht -
        ein Kind ohne Raumliste -, bekommt eine leere Liste, keine Absage:
        Die Seite soll nichts zeichnen, nicht zusammenbrechen.

        Ein Probierkonto sieht Marker und Zustand, aber ``bilder`` ist
        ``false``: Die Seite fragt dann gar nicht erst nach Bildern (jede
        Absage liesse die Brücke den Zutritt nachsehen)."""
        user = bewohner(request)
        jetzt = time.time()
        revision, plaetze, geraete = plan_der_kameras()
        sehen = kameras_von(user)
        bilder_ok = zugriff.kamerabild_erlaubt(user)
        namen: dict[str, str] = {}
        for entity in sichtbar(user, hub.registry.all()):
            ha_id = haus3d.kennung(entity)
            if ha_id is not None and not ha_id.startswith("camera."):
                namen.setdefault(ha_id, str(entity.get("name") or ha_id))
        ansichten: list[dict[str, Any]] = []
        for ha_id, entity in sorted(sehen.items()):
            eine = haus3dkamera.ansicht(entity, ha_id, haus3d._bereich(entity), jetzt)
            eine["hinweis"] = haus3dkamera.hinweis_zum_bild(eine["lage"], not bilder_ok)
            eine["bild"] = bool(eine["bild"]) and bilder_ok
            platz = plaetze.get(ha_id)
            if platz is None:
                eine["ort"] = None
            else:
                eine["ort"] = {k: v for k, v in platz.items() if k != "blick"}
                eine["im_blick"] = haus3dkamera.im_blick(platz["blick"], namen)
            ansichten.append(eine)
        etagen = []
        _revision, plan = hub.haus3d.plan_lesen()
        for etage in plan.get("floors") or []:
            if isinstance(etage, dict):
                etagen.append({"id": str(etage.get("id")), "name": str(etage.get("name") or "")})
        return JSONResponse(
            {
                "revision": revision,
                "bilder": bilder_ok,
                "geteilt": bool(user.shared),
                "etagen": etagen,
                "kameras": ansichten,
                "spur": haus3dkamera.spur(
                    ansichten, {k: v["etage"] for k, v in plaetze.items() if k in sehen}
                ),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/haus3d/kamerabild/{kennung}")
    async def haus3d_kamerabild(kennung: str, request: Request) -> Response:
        """Ein Standbild der Kamera - verkleinert, geteilt, nie im Zwischenspeicher (Punkt 786).

        Standbilder im Takt statt eines Stroms: Die Richtlinie der Seite bleibt,
        wie sie ist. Das Bild kommt mit dem Zugang im Kopf der Anfrage; mit
        ``?token=`` gibt die Route 401 (``bewohner``). Die Reihenfolge der
        Prüfungen ist die von ``bild_erlaubt``: **Eine** 404 für «gibt es
        nicht» und «für dich nicht freigegeben» - die Antwort verrät nicht,
        dass es die Kamera gibt. Danach das Probierkonto (403, mit dem Satz
        der übrigen Bildwege: Es sieht auf keinem Weg ein Kamerabild), dann
        was an der Kamera selbst ist (409: nicht erreichbar, im Privatmodus)."""
        user = bewohner(request)
        entity = kameras_von(user).get(kennung)
        if entity is None:
            raise HTTPException(status_code=404, detail="Diese Kamera gibt es nicht.")
        hub_id = str(entity.get("id"))
        lage = haus3dkamera.lage_der(entity)
        erlaubt, grund = haus3dkamera.bild_erlaubt(
            gast=user.role == Role.GUEST,
            probekonto=not zugriff.kamerabild_erlaubt(user),
            sichtbar=True,
            lage=lage,
        )
        if not erlaubt:
            if grund in ("offline", "privat"):
                # Nichts aufheben, was eine Kamera zuletzt zeigte, die jetzt
                # nicht zeigen soll.
                bilder.vergessen(hub_id)
            satz = haus3dkamera.hinweis_zum_bild(lage, grund == "probekonto") or "Kein Bild."
            if grund == "probekonto":
                raise HTTPException(status_code=403, detail=satz)
            raise HTTPException(status_code=409, detail=satz)
        integration = hub.integrations.get(str(entity.get("integration") or ""))
        if integration is None:
            raise HTTPException(status_code=409, detail=SATZ_KEIN_BILD)

        async def abruf() -> bytes | None:
            # Der Eintrag von jetzt, nicht der der Anfrage: Zwischen beiden
            # kann die Kamera aus der Registry verschwunden sein.
            aktuell = hub.registry.get(hub_id)
            if aktuell is None:
                return None
            return await asyncio.wait_for(integration.snapshot(aktuell), BILDFRIST)

        try:
            roh = await bilder.holen(hub_id, abruf)
        except Exception as fehler:
            # Die Kamera oder ihr Controller: nichts, woran die Seite etwas
            # ändern könnte - sie versucht es im nächsten Takt wieder.
            log.info("haus3d ereignis=kamerabild_fehler kamera=%s grund=%s", hub_id, type(fehler).__name__)
            raise HTTPException(status_code=502, detail=SATZ_KEIN_BILD) from None
        if roh is None:
            raise HTTPException(status_code=502, detail=SATZ_KEIN_BILD)
        daten, typ = await bilder.klein(
            hub_id, haus3dbild.breite_lesen(request.query_params.get("breite")), roh
        )
        # Das Protokoll hängt nicht allein an der Meldung der Seite: Wer das Bild
        # mit dem Token von Hand holt - oder wessen Seite die Meldung nie
        # abschickte -, steht trotzdem darin, sobald ein Bild an ihn geht.
        # Einmal je Zusehen (``bild_ausgeliefert``), nicht je Bild.
        if protokollpause.bild_ausgeliefert(user.name, kennung, time.monotonic()):
            hub.audit.record(
                user.name, hub.registry.get(hub_id) or entity, haus3dkamera.BILD_TEXT,
                throttle_module.client_address(request),
            )
            log.info("haus3d ereignis=kamerazugriff wer=%s wie=bild anzahl=1", user.name)
        else:
            protokollbudget_melden(user.name)
        return Response(
            content=daten,
            media_type=typ,
            headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
        )

    @app.post("/api/haus3d/kamerazugriff")
    async def haus3d_kamerazugriff(request: Request) -> JSONResponse:
        """Das Öffnen einer Kamera ins Zugriffsprotokoll schreiben (Punkt 786).

        Einmal je Öffnen eines Blatts oder der Wand - nie je Bild. Ins
        Protokoll kommt, **wer** **welche** Kamera **wann** ansah und ob am
        Blatt oder an der Wand; kein Text, kein Bild. Dasselbe Protokoll wie
        beim Schalten (``hub.audit``), damit «wer hat die Haustürkamera
        angesehen?» dort steht, wo man auch «wer hat das Licht geschaltet?»
        nachsieht. Dieselbe Person und dieselbe Kamera stehen höchstens alle
        30 Sekunden darin, sonst füllte das Öffnen und Schliessen die 1000
        Zeilen.

        Eine unbekannte oder nicht freigegebene Kamera in der Liste fällt weg;
        steht keine einzige bekannte darin, gibt es eine 404 (und nichts wird
        geschrieben). Ein Körper, der nicht passt, ist eine 422. Das
        Probierkonto sieht keine Bilder und hinterlässt keine Spur:
        ``protokolliert: false``.

        **Das ist die Meldung der Seite, nicht die einzige Quelle**: Die
        Bildroute schreibt ebenfalls, wenn ein Bild an eine Person geht, die
        diese Kamera in der Pause noch nicht im Protokoll hat (``kamerabild``).
        Der Weg an der Seite vorbei - ein Aufruf mit dem Token von Hand -
        hinterlässt damit dieselbe Zeile (ohne «Wand» oder «Blatt»). Wer den Hub
        ganz umgeht (Protect selbst), steht hier nicht darin."""
        user = bewohner(request)
        koerper = _objekt(await _koerper(request, MAX_ZUGRIFF))
        kennungen = koerper.get("kameras") if koerper is not None else None
        text = haus3dkamera.zugriffstext(str(koerper.get("wie"))) if koerper is not None else None
        if (
            text is None
            or not isinstance(kennungen, list)
            or not 0 < len(kennungen) <= haus3dkamera.MAX_ZUGRIFF_KAMERAS
            or not all(isinstance(k, str) for k in kennungen)
        ):
            raise HTTPException(status_code=422, detail=SATZ_ZUGRIFF_FORM)
        sehen = kameras_von(user)
        # Was dieses Konto nicht sehen darf, fällt weg, statt die ganze Meldung
        # zu verwerfen: Eine Kamera, die zwischen dem Öffnen und der Meldung
        # verschwindet (umgezogen, Raum entzogen), darf die der übrigen nicht
        # mitnehmen - die Seite wiederholte sonst eine Meldung, die nie gelingt.
        bekannte = [k for k in dict.fromkeys(kennungen) if k in sehen]
        if not bekannte:
            raise HTTPException(status_code=404, detail="Diese Kamera gibt es nicht.")
        if not zugriff.kamerabild_erlaubt(user):
            return JSONResponse({"ok": True, "protokolliert": False})
        wie = str(koerper.get("wie") if koerper is not None else "")
        jetzt = time.monotonic()
        geschrieben = 0
        for ha_id in bekannte:
            if not protokollpause.faellig(user.name, ha_id, wie, jetzt):
                continue
            entity = hub.registry.get(str(sehen[ha_id].get("id")))
            hub.audit.record(user.name, entity, text, throttle_module.client_address(request))
            geschrieben += 1
        log.info("haus3d ereignis=kamerazugriff wer=%s wie=%s anzahl=%d", user.name, wie, geschrieben)
        protokollbudget_melden(user.name)
        return JSONResponse({"ok": True, "protokolliert": geschrieben > 0})

    # ── Bildschirmbild (Punkt 787) ──────────────────────────────────────

    blattpause = haus3dkamera.Protokollpause(pause_s=30.0)

    def bildschirm_sicht(user: User) -> SimpleNamespace:
        """Was dieses Konto an Geräten, Kameras und Fühlern sieht (Punkt 787).

        Die eine Stelle, an der ``GET bildschirme``, ``bildschirmblatt`` und das Speichern
        entscheiden, was es für dieses Konto gibt: Alles kommt aus ``sichtbar`` - derselben
        Auswahl wie der Stand -, also ohne ein Gerät, das dieses Konto nicht sieht, und
        ohne Kamera für ein Kind ohne Raumliste. Wer speichert, wird an derselben Frage
        gemessen wie der, der liest: Eine Kamera, die er nicht sieht, wählt er nicht."""
        bilder_ok = zugriff.kamerabild_erlaubt(user)
        sehen = sichtbar(user, hub.registry.all())
        haupt: dict[str, dict[str, Any]] = {}
        zustaende: dict[str, str] = {}
        namen_fuehler: dict[str, str] = {}
        for entity in sehen:
            ha_id = haus3d.kennung(entity)
            if ha_id is None:
                continue
            haupt.setdefault(ha_id, entity)
            if entity.get("kind") not in ("sensor", "binary_sensor", "switch", "light"):
                continue
            bild = haus3d.abbild(entity)
            for teil_id, teil in (bild["teile"] if bild else {}).items():
                if teil_id.startswith(("sensor.", "binary_sensor.")):
                    zustaende[teil_id] = str(teil["state"]["state"])
                    namen_fuehler[teil_id] = str(teil["state"]["attributes"].get("friendly_name") or teil_id)
        kameras = {k: e for k, e in haupt.items() if k.startswith("camera.")}
        return SimpleNamespace(
            sehen=sehen,
            haupt=haupt,
            zustaende=zustaende,
            namen_fuehler=namen_fuehler,
            kameras=kameras,
            bilder_ok=bilder_ok,
        )

    def bildschirm_lage(user: User) -> dict[str, Any]:
        """Was dieses Konto von den Bildschirmen des Hauses sieht (Punkt 787).

        Eine Stelle für ``GET bildschirme`` und ``bildschirmblatt``: Was die
        eine verschweigt, nennt die andere nicht (Geräte, Kameras und Fühler: ``bildschirm_sicht``)."""
        revision, plan = hub.haus3d.plan_lesen()
        gespeichert = hub.haus3d.bildschirme_lesen()
        einrichten = haus3ddienst.darf_zeichnen(user)
        sicht = bildschirm_sicht(user)
        bilder_ok, sehen, haupt, zustaende = sicht.bilder_ok, sicht.sehen, sicht.haupt, sicht.zustaende
        kameras, namen_fuehler = sicht.kameras, sicht.namen_fuehler

        def sieht_kamera(kennung: str) -> bool:
            return kennung in kameras

        def sieht_fuehler(kennung: str) -> bool:
            return kennung in zustaende

        liste: list[dict[str, Any]] = []
        for moebel in sorted(haus3dbildschirm.bildschirm_moebel(plan), key=lambda m: str(m["id"])):
            einstellung = gespeichert.get(moebel["id"], {})
            gebunden = moebel["entity"]
            geraet = haupt.get(gebunden) if gebunden else None
            if gebunden and geraet is None:
                # Ein Gerät, das dieses Konto nicht sieht (oder das es nicht mehr gibt),
                # kommt nicht vor - kein leerer Eintrag, der verriete, dass dort eines steht.
                continue
            quelle = haus3dbildschirm.quelle_fuer(einstellung.get("quelle"), sieht_kamera)
            regeln = haus3dbildschirm.regeln_fuer(einstellung.get("regeln"), sieht_fuehler)
            if not gebunden and not einrichten and quelle["art"] not in ("kamera", "fuehler"):
                continue
            inhalt = haus3dbildschirm.inhalt(geraet, sehen)
            tafel = haus3dbildschirm.tafel_waehlen(regeln, zustaende) if quelle["art"] == "fuehler" else None
            eintrag: dict[str, Any] = {
                "moebel": moebel["id"],
                "art": moebel["art"],
                "etage": moebel["etage"],
                "entity": gebunden,
                "name": str(geraet.get("name") or "") if geraet else None,
                "an": inhalt["an"],
                "app": inhalt["app"],
                "farbe": inhalt["farbe"],
                "schrift": inhalt["schrift"],
                "titel": inhalt["titel"],
                "zeichen": inhalt["zeichen"],
                "quelle": quelle,
                # Ob die Seite ein Kamerabild holen soll: Das Probierkonto sieht keines.
                "bild": quelle["art"] == "kamera" and bilder_ok,
                "tafel": tafel,
                "beobachten": [k for k in dict.fromkeys([gebunden or "", *(r["fuehler"] for r in regeln)]) if k],
            }
            if einrichten:
                eintrag["regeln"] = regeln
            liste.append(eintrag)
        # Mehr als 40 Bildschirme zeichnet die Seite nicht (MAX_BILDSCHIRME dort, wie hier die
        # Grenze der Einstellung): Der Hub kappt selbst und sagt, wie viele fehlen, statt dass die
        # Seite es still tut - das Blatt nennt die Zahl.
        ausgelassen = max(0, len(liste) - haus3dbildschirm.MAX_BILDSCHIRME)
        antwort: dict[str, Any] = {
            "revision": revision,
            "geteilt": bool(user.shared),
            "darf_einrichten": einrichten,
            "bilder": bilder_ok,
            "bildschirme": liste[: haus3dbildschirm.MAX_BILDSCHIRME],
            "ausgelassen": ausgelassen,
        }
        if einrichten:
            kamera_liste = (
                [{"id": k, "name": str(e.get("name") or k)} for k, e in sorted(kameras.items())]
                if bilder_ok
                else []
            )
            fuehler_liste = [{"id": k, "name": n} for k, n in sorted(namen_fuehler.items())]
            antwort["auswahl"] = {
                "kameras": kamera_liste[: haus3dbildschirm.MAX_AUSWAHL],
                "fuehler": fuehler_liste[: haus3dbildschirm.MAX_AUSWAHL],
                "ausgelassen": {
                    "kameras": max(0, len(kamera_liste) - haus3dbildschirm.MAX_AUSWAHL),
                    "fuehler": max(0, len(fuehler_liste) - haus3dbildschirm.MAX_AUSWAHL),
                },
                "palette": [
                    {"name": n, "farbe": f, "schrift": haus3dbildschirm.schriftfarbe(f)}
                    for n, f in haus3dbildschirm.PALETTE.items()
                ],
                "symbole": list(haus3dbildschirm.SYMBOLE),
                "vergleiche": list(haus3dbildschirm.VERGLEICHE),
                "grenzen": {
                    "regeln": haus3dbildschirm.MAX_REGELN,
                    "text": haus3dbildschirm.MAX_TEXT,
                },
            }
        return antwort

    @app.get("/api/haus3d/bildschirme")
    async def haus3d_bildschirme(request: Request) -> JSONResponse:
        """Was auf den Fernsehern und Monitoren des Hauses steht (Punkt 787).

        Je Bildschirm im Plan, den dieses Konto sehen darf: ob er an ist, App
        (Name, Farbe, Titelzeile), die gewählte Quelle und - bei Fühler-Regeln -
        die Tafel, die gerade gilt. Nur lesend, nie ein Bild und nie eine
        Adresse; ein Kamerabild holt die Seite über ``kamerabild`` mit denselben
        Rechten wie der Kamerablick. Wer ein Gerät nicht sieht, bekommt keinen
        Eintrag dafür; eine Quelle, die er nicht sehen darf, fällt ohne Hinweis
        auf «Automatisch» zurück. ``regeln`` und ``auswahl`` nur für den, der
        einrichten darf."""
        user = bewohner(request)
        return JSONResponse(bildschirm_lage(user), headers={"Cache-Control": "no-store"})

    # Die Brücke kennt für ihre Erweiterungen nur GET und POST (``anfrage``): Dieselbe Einstellung
    # nimmt der Hub deshalb auch als POST an - ein Weg, eine Prüfung, eine Antwort.
    @app.put("/api/haus3d/bildschirme")
    @app.post("/api/haus3d/bildschirme")
    async def haus3d_bildschirme_setzen(request: Request) -> JSONResponse:
        """Die Einstellung der Bildschirme setzen - nur, wer den Plan ändern darf (Punkt 787).

        Körper ``{"bildschirme": {Möbelkennung: {"quelle", "regeln"} | null}}``:
        Genannte Bildschirme ersetzen ihre Einstellung, ``null`` setzt zurück, die
        übrigen bleiben. Dieselbe Frage wie beim Speichern des Plans
        (``darf_zeichnen``): Geräte einrichten, kein Probierkonto - ein gespeichertes
        Bild ist gespeichert, nichts «nur zum Schein». Ein Körper, der nicht passt, ist
        eine 422 mit einem Satz. Die einzige 403 hier ist die fehlende Berechtigung;
        jeder Anwendungsfehler ist 404, 409, 422 oder 503 (die Brücke liest 401/403/429
        hausweit als «Zutritt verloren» und «gebremst»)."""
        user = bewohner(request)
        if not haus3ddienst.darf_zeichnen(user):
            raise HTTPException(status_code=403, detail=haus3dplan.SATZ_KEIN_RECHT)
        koerper = _objekt(await _koerper(request, MAX_BILDSCHIRME))
        if koerper is None:
            raise HTTPException(status_code=422, detail=haus3dbildschirm.SATZ_FORM)
        # Gemessen an dem, was der Einrichtende selbst sieht - dieselbe Frage wie beim Lesen: Eine
        # Kamera oder ein Fühler, den es für ihn nicht gibt, ist ein Fehler mit einem Satz und
        # nicht eine Einstellung, die später still auf «Automatisch» zurückfällt.
        sicht = bildschirm_sicht(user)
        try:
            neu = await hub.haus3d.bildschirme_setzen(
                koerper,
                admin=True,
                benutzer=user.name,
                kamera_ok=lambda k: sicht.bilder_ok and k in sicht.kameras,
                fuehler_ok=lambda f: f in sicht.zustaende,
            )
        except ValueError as fehler:
            raise HTTPException(status_code=422, detail=str(fehler)) from None
        except PlanFehler as fehler:
            raise HTTPException(status_code=503, detail=str(fehler)) from None
        return JSONResponse(
            {"ok": True, "anzahl": len(neu)}, headers={"Cache-Control": "no-store"}
        )

    @app.post("/api/haus3d/bildschirmblatt")
    async def haus3d_bildschirmblatt(request: Request) -> JSONResponse:
        """Das Öffnen des Bildschirm-Blatts ins Log des Hubs schreiben (Punkt 787).

        Einmal je geöffnetem Blatt, nie je Bild: ``haus3d ereignis=bildschirm_blatt
        wer=…``. Weder Kameraname noch Titel noch Möbel stehen darin. Ein Bildschirm,
        den dieses Konto nicht sieht, ist eine 404 (und nichts wird geschrieben);
        ein Körper, der nicht passt, eine 422. Ein Kamerabild im Blatt steht im
        Zugriffsprotokoll wie jedes andere: Die Bildroute und ``kamerazugriff``
        schreiben es."""
        user = bewohner(request)
        koerper = _objekt(await _koerper(request, MAX_BLATT))
        kennung = koerper.get("moebel") if koerper is not None else None
        if not isinstance(kennung, str) or not kennung or len(kennung) > 64:
            raise HTTPException(status_code=422, detail=SATZ_BLATT_FORM)
        if all(b["moebel"] != kennung for b in bildschirm_lage(user)["bildschirme"]):
            raise HTTPException(status_code=404, detail="Diesen Bildschirm gibt es nicht.")
        if blattpause.faellig(user.name, kennung, "blatt", time.monotonic()):
            log.info("haus3d ereignis=bildschirm_blatt wer=%s", user.name)
        return JSONResponse({"ok": True}, headers={"Cache-Control": "no-store"})

    # Die Durchsage (Punkt 788) hat eine eigene Datei; sie bekommt dieselbe Anmeldung, dieselbe
    # Sicht und denselben Weg zur Befehlsroute wie alles hier - und baut keinen eigenen.
    routen_durchsage.registrieren(
        app,
        ctx,
        bewohner=bewohner,
        sichtbar=sichtbar,
        endpunkt=endpunkt,
        koerper=_koerper,
        objekt=_objekt,
    )

    # Der Klang (Punkt 789) ebenso: eigene Datei, dieselben Hilfen, kein eigener Weg zu den Geräten.
    routen_klang.registrieren(
        app,
        ctx,
        bewohner=bewohner,
        sichtbar=sichtbar,
        endpunkt=endpunkt,
        koerper=_koerper,
        objekt=_objekt,
    )

    @app.post("/api/haus3d/uebergabe")
    async def haus3d_uebergabe(request: Request) -> JSONResponse:
        """Einen Einmal-Code ausstellen, mit dem die Seite im Browser öffnet.

        Die App ruft das mit ihrem Token, **bevor** jemand auf «öffnen»
        tippt (der Browser lässt ein Fenster nur im Tipp selbst zu, ein
        Warten davor sperrte es), und gibt den Code ins Fragment der
        Adresse. Die Antwort trägt das Token nicht - nur den Code und die
        Sekunden, die er gilt. Das Token, mit dem gefragt wurde, merkt sich
        der Hub bis zum Einlösen; ein Gast oder ein Token in der Adresse
        kommt wie überall im 3D-Haus nicht hierher (``bewohner``).
        """
        user = bewohner(request)
        # Das Token genau so, wie es der Hub auch für die Anfrage gelesen hat -
        # die Auflösung selbst bleibt ``resolve_token`` und geschieht oben.
        token = str(ctx.token_from(request) or "")
        code, gilt = uebergaben.ausstellen(token, time.monotonic())
        log.info("haus3d ereignis=uebergabe benutzer=%s", user.name)
        return JSONResponse({"code": code, "gilt": gilt}, headers={"Cache-Control": "no-store"})

    @app.post("/api/haus3d/einloesen")
    async def haus3d_einloesen(request: Request) -> JSONResponse:
        """Den Code einlösen: das Token, das hinter ihm steht, **einmal**.

        Offen, ohne Anmeldung - die Brücke hat noch keine, das ist ihr Weg
        dazu. Dass das vertretbar ist, tragen sechs Dinge: 256 Bit Zufall,
        einmalig (auch ein abgelaufener Code ist danach weg), zwei
        Minuten, nur im Arbeitsspeicher, nur im Körper der Anfrage und nie
        in der Adresse (kein Protokoll eines Proxys sieht ihn), und die
        Bremse: Wer schon wegen falscher Tokens draussen ist, kommt auch
        hier nicht durch.

        Ein Code, der nicht gilt, ist **kein Fehlversuch** für die Bremse.
        Wer einen Verlaufseintrag mit totem Code öffnet - die Adresse steht
        nach dem Laden im Verlauf des Browsers, wertlos, aber da -, rät
        nicht; zählte es, sperrte ein paar Mal Antippen alter Einträge das
        ganze Gerät aus, auch von der Anmeldemaske der App. Raten ist bei
        256 Bit ohnehin aussichtslos, und eine Anfrage kostet den Hub einen
        Hash. Alles, was nicht gilt, bekommt dieselbe Antwort (404).
        """
        # Der Code steht nie in einer Adresse (Entscheid 8), und was hier nie
        # gilt, baut später auch niemand ein.
        if "code" in request.query_params:
            raise HTTPException(status_code=400, detail=SATZ_CODE_ADRESSE)
        adresse = throttle_module.client_address(request)
        warten = ctx.throttle.blocked_for(adresse)
        if warten > 0:
            raise HTTPException(
                status_code=429,
                detail=f"Zu viele Fehlversuche. In {round(warten)} Sekunden wieder.",
                headers={"Retry-After": str(round(warten))},
            )
        koerper = _objekt(await _koerper(request, MAX_EINLOESEN))
        # Ab hier kein ``await`` mehr bis zur Antwort: Das Einlösen selbst
        # ist unteilbar (``Lock``), und die Reihenfolge der Anfragen im
        # Ereignisfaden ist die, in der sie ankamen.
        ergebnis = uebergaben.einloesen(
            koerper.get("code") if koerper is not None else None, time.monotonic()
        )
        if ergebnis.token is None:
            # Nie der Code ins Log, nur wer fragte und warum es nicht ging.
            melden = log.info if ergebnis.grund == haus3duebergabe.GRUND_ABGELAUFEN else log.debug
            melden("haus3d ereignis=code_abgelehnt grund=%s adresse=%s", ergebnis.grund, adresse)
            raise HTTPException(status_code=404, detail=SATZ_CODE_TOT)
        return JSONResponse({"token": ergebnis.token}, headers={"Cache-Control": "no-store"})

    @app.post("/api/haus3d/ruf")
    async def haus3d_ruf(request: Request) -> JSONResponse:
        """Ein Backend-Befehl der Oberfläche (``neonplan3d/…``).

        Immer 200 mit ``ok`` - die Brücke macht daraus die Absage mit
        ``code``, die die Oberfläche auswertet (``stale_plan``). 401, 403
        und 429 gibt es nur für die Anmeldung selbst.

        Ohne Körper-Parameter, und das mit Absicht: FastAPI läse sonst
        alles, bevor hier jemand nach dem Token gefragt hat - zwölf
        Megabyte von jedem, der die Adresse kennt.
        """
        user = bewohner(request)
        koerper = _objekt(await _koerper(request, MAX_RUF))
        msg = koerper.get("msg") if koerper is not None else None
        if not isinstance(msg, dict):
            return absage("invalid_format", "Die Anfrage muss ein JSON-Objekt mit «msg» sein.")
        try:
            ergebnis = await hub.haus3d.ruf(
                msg, admin=haus3ddienst.darf_zeichnen(user), benutzer=user.name
            )
        except PlanFehler as fehler:
            return absage(fehler.code, fehler.message)
        except Exception:
            log.exception("haus3d ereignis=ruf_gescheitert benutzer=%s", user.name)
            return absage("unknown_error", SATZ_VERSCHLUCKT)
        try:
            # Gleich hier und in der Ereignisschleife zu Text gemacht: Der
            # Plan in der Antwort ist das lebende Objekt des Dienstes -
            # es wird gelesen, nie verändert, und kein Thread soll es
            # lesen, während der Dienst es umzieht.
            return JSONResponse({"ok": True, "result": ergebnis})
        except (TypeError, ValueError):
            log.exception("haus3d ereignis=antwort_unlesbar benutzer=%s", user.name)
            return absage("unknown_error", SATZ_VERSCHLUCKT)

    async def ausfuehren(schritt: haus3d.Schritt, user: User, request: Request) -> str | None:
        """Einen Schritt ausführen. Gibt den Satz zurück, wenn es nicht ging.

        Beide Wege führen durch die registrierte Routen-Funktion, mit
        derselben Anfrage - sie fragt selbst noch einmal, wer das ist, und
        entscheidet, was er darf.
        """
        try:
            if isinstance(schritt, haus3d.Szenenaufruf):
                if user.sandbox:
                    # Die Szenenroute kennt das Probierkonto nicht und
                    # schaltete wirklich (Entscheid 4). Wie beim einzelnen
                    # Gerät im Testmodus: Der Befehl kommt an und geht
                    # nirgends hin.
                    log.info(
                        "haus3d ereignis=szene_testmodus benutzer=%s szene=%r",
                        user.name,
                        schritt.scene_id,
                    )
                    return None
                ergebnis = await endpunkt("/api/scenes/{scene_id}/activate", "POST")(
                    schritt.scene_id, request
                )
                gescheitert = len((ergebnis or {}).get("failed") or [])
                if gescheitert:
                    return f"{gescheitert} Schritt(e) der Szene liessen sich nicht ausführen."
                return None
            await endpunkt("/api/entities/{entity_id}/command", "POST")(
                schritt.entity_id,
                CommandRequest(command=schritt.command, data=schritt.data),
                request,
            )
            return None
        except HTTPException as fehler:
            # Die Anmeldung selbst ist weg (abgemeldet, Zeitfenster zu,
            # gebremst): Das gilt für die ganze Anfrage, nicht für ein Gerät.
            if fehler.status_code in (401, 429) or isinstance(fehler.detail, dict):
                raise
            return str(fehler.detail)
        except Exception:
            log.exception("haus3d ereignis=schritt_gescheitert benutzer=%s", user.name)
            return SATZ_VERSCHLUCKT

    def ergebnis_dienst(ausgefuehrt: int, fehler: list[dict[str, str]]) -> JSONResponse:
        return JSONResponse({"ok": not fehler, "ausgefuehrt": ausgefuehrt, "fehler": fehler})

    def abgelehnt(
        user: User, domain: str, service: str, ziel: str, nein: haus3d.Abgelehnt
    ) -> None:
        """Ins Log, was das Haus nicht ausführt - ein Tipp auf ein Schloss
        soll nachzulesen sein, auch wenn nichts geschah. Was von aussen
        kommt, gekürzt und in Anführungszeichen: In einer Kennung kann
        ein Zeilenumbruch stehen."""
        melden = log.warning if nein.code == "not_allowed" else log.info
        melden(
            "haus3d ereignis=abgelehnt grund=%s benutzer=%s dienst=%r ziel=%r",
            nein.code,
            user.name,
            f"{domain}.{service}"[:80],
            ziel[:120],
        )

    async def ein_geraet(
        schritte: list[haus3d.Schritt],
        user: User,
        request: Request,
        nach: asyncio.Task[str | None] | None = None,
    ) -> str | None:
        """Die Schritte **eines** Geräts, einer nach dem andern. Gibt den Satz zurück,
        wenn einer nicht ging. Mit ``nach`` beginnt es erst, wenn jene Aufgabe zu
        Ende ist (egal wie)."""
        if nach is not None:
            await asyncio.wait({nach})
        for schritt in schritte:
            grund = await ausfuehren(schritt, user, request)
            if grund is not None:
                # Der Rest dieses Geräts entfällt: Nach einem
                # gescheiterten «einschalten» noch die Farbe zu
                # schicken, ergäbe die zweite Fehlermeldung zum
                # selben Tipp.
                return grund
        return None

    # Aufgaben, auf die niemand mehr wartet, aber noch laufen. Der Event-Loop
    # hält Aufgaben nur schwach fest: Ohne diese Menge dürfte der Müllsammler
    # eine davon mitten im Befehl einsammeln («Task was destroyed but it is
    # pending»).
    hintergrund: set[asyncio.Task[str | None]] = set()

    def nachlauf(aufgabe: asyncio.Task[str | None]) -> None:
        """Eine Aufgabe ist fertig: nicht mehr festhalten, ihren Ausgang abholen.

        Sonst stünde ein Fehler, den keiner liest, als «Task exception was
        never retrieved» im Log - ohne zu sagen, wessen.
        """
        hintergrund.discard(aufgabe)
        if not aufgabe.cancelled():
            aufgabe.exception()

    def spaet_gemeldet(
        ha_id: str, benutzer: str
    ) -> Callable[[asyncio.Task[str | None]], None]:
        """Was aus einem Gerät wurde, dessen Antwort der Aufruf nicht mehr abwartete.

        Die Seite hat «antwortet noch nicht» gelesen; im Log steht, wie es
        ausging - sonst bliebe offen, ob der Befehl doch noch ankam.
        """

        def melden_(aufgabe: asyncio.Task[str | None]) -> None:
            if aufgabe.cancelled():
                return
            fehler = aufgabe.exception()
            log.info(
                "haus3d ereignis=%s benutzer=%s ziel=%r grund=%r",
                "spaet_gescheitert" if fehler is not None else "spaet_fertig",
                benutzer,
                ha_id[:120],
                repr(fehler) if fehler is not None else aufgabe.result(),
            )

        return melden_

    async def fuehren(
        user: User,
        request: Request,
        domain: str,
        service: str,
        je_geraet: list[tuple[str, list[haus3d.Schritt] | haus3d.Abgelehnt]],
    ) -> tuple[int, list[dict[str, str]]]:
        """Die Geräte eines Dienstaufrufs ausführen: ``(ausgefuehrt, fehler)``.

        Eins nach dem andern, wie auf jedem Befehlsweg des Hubs - eine
        Hue-Bridge soll nicht dreissig Befehle auf einmal bekommen. Aber auf
        ein Gerät, das schweigt, warten die übrigen nur ``GEDULD``: Die
        Integrationen geben ihm je Befehl 15 s (Tuya) bis 30 s (Matter), und
        ein stromloses Gerät kostet sie jedes Mal ganz. Zwei davon in
        «Alle Lichter aus» reichten, damit die Brücke nach 30 s «nichts
        geschaltet» meldete, während der Hub noch arbeitete.

        Die ganze Anfrage endet nach ``GESAMTFRIST``; wer bis dahin nicht
        geantwortet hat, steht in ``fehler`` - und wird **nicht** abgebrochen
        (ein Beamer oder eine PlayStation braucht zum Aufwachen länger,
        Punkt 768). Die Absage der Anmeldung selbst (401, 429, Sperre mit
        Satz) gilt für die ganze Anfrage, auch wenn sie von einem Gerät
        kommt, auf das nicht mehr gewartet wurde.
        """
        uhr = asyncio.get_running_loop().time
        schluss = uhr() + GESAMTFRIST
        absagen: dict[int, str] = {}
        aufgaben: dict[int, asyncio.Task[str | None]] = {}
        # Die zuletzt gestartete Aufgabe, nachdem die Gesamtfrist schon um war.
        letzte_spaete: asyncio.Task[str | None] | None = None

        def einsammeln() -> None:
            for aufgabe in aufgaben.values():
                if aufgabe.done() and not aufgabe.cancelled():
                    gescheitert = aufgabe.exception()
                    if gescheitert is not None:
                        raise gescheitert

        try:
            for nummer, (ha_id, schritte) in enumerate(je_geraet):
                if isinstance(schritte, haus3d.Abgelehnt):
                    abgelehnt(user, domain, service, ha_id, schritte)
                    absagen[nummer] = schritte.message
                    continue
                if not schritte:
                    # Eine leere Liste heisst «für dieses Gerät nichts zu tun»
                    # (eine Store bei «alles aus») - weder Fehler noch Erfolg.
                    continue
                # Ist die Gesamtfrist um, wartet niemand mehr - aber die übrigen
                # Geräte gehen trotzdem eins nach dem andern hinaus und nicht
                # alle auf einmal: Ein grosses «Alles aus» mit lauter
                # antwortenden Geräten bräuchte sonst nur lange genug, damit
                # der Rest gleichzeitig auf eine Bridge träfe.
                vorbei = schluss - uhr() <= 0
                aufgabe = asyncio.create_task(
                    ein_geraet(schritte, user, request, letzte_spaete if vorbei else None)
                )
                if vorbei:
                    letzte_spaete = aufgabe
                hintergrund.add(aufgabe)
                aufgabe.add_done_callback(nachlauf)
                aufgaben[nummer] = aufgabe
                await asyncio.wait({aufgabe}, timeout=max(0.0, min(GEDULD, schluss - uhr())))
                einsammeln()
            offen = [aufgabe for aufgabe in aufgaben.values() if not aufgabe.done()]
            if offen:
                await asyncio.wait(offen, timeout=max(0.0, schluss - uhr()))
            einsammeln()
        finally:
            # Was jetzt noch läuft, läuft zu Ende - auch wenn die Anfrage
            # mit einem Fehler endet oder abgebrochen wird.
            for nummer, aufgabe in aufgaben.items():
                if not aufgabe.done():
                    aufgabe.add_done_callback(spaet_gemeldet(je_geraet[nummer][0], user.name))

        ausgefuehrt = 0
        fehler: list[dict[str, str]] = []
        # In der Reihenfolge des Aufrufs: Die Brücke zeigt den ersten.
        for nummer, (ha_id, _) in enumerate(je_geraet):
            if nummer in absagen:
                fehler.append({"entity_id": ha_id, "message": absagen[nummer]})
                continue
            lauf = aufgaben.get(nummer)
            if lauf is None:
                continue
            if not lauf.done():
                fehler.append({"entity_id": ha_id, "message": SATZ_NOCH_NICHT})
                continue
            grund = SATZ_VERSCHLUCKT if lauf.cancelled() else lauf.result()
            if grund is not None:
                fehler.append({"entity_id": ha_id, "message": grund})
            else:
                ausgefuehrt += 1
        return ausgefuehrt, fehler

    @app.post("/api/haus3d/dienst")
    async def haus3d_dienst(request: Request) -> JSONResponse:
        """Ein Dienstaufruf der Oberfläche (``light.turn_on`` …).

        ``ausgefuehrt`` zählt die Geräte und Szenen, bei denen alles
        ging; ``fehler`` nennt je Kennung, was nicht ging - ein Plan darf
        Geräte nennen, die dieser Benutzer nicht sieht, und «alle Lichter
        im Raum» soll deswegen nicht ganz ausfallen.
        """
        user = bewohner(request)
        koerper = _objekt(await _koerper(request, MAX_DIENST))
        if koerper is None:
            return ergebnis_dienst(
                0, [{"entity_id": "", "message": "Der Aufruf muss ein JSON-Objekt sein."}]
            )
        domain = str(koerper.get("domain") or "")
        service = str(koerper.get("service") or "")
        data = koerper.get("data")
        try:
            je_geraet = haus3d.dienst_je_geraet(domain, service, data, *lage(user))
        except haus3d.Abgelehnt as nein:
            abgelehnt(user, domain, service, einziges_ziel(data), nein)
            return ergebnis_dienst(
                0, [{"entity_id": einziges_ziel(data), "message": nein.message}]
            )
        ausgefuehrt, fehler = await fuehren(user, request, domain, service, je_geraet)
        return ergebnis_dienst(ausgefuehrt, fehler)

    # ── WebSocket ───────────────────────────────────────────────────────

    def zutritt(token: str) -> tuple[User | None, int, str]:
        """Wer zu diesem Token gehört - oder womit die Leitung schliesst.

        Die Auflösung selbst kommt aus dem Kontext (``resolve_token``,
        ``fenster_zu``): dieselbe wie bei HTTP und ``/ws``. Stünde sie
        hier ein zweites Mal, käme man irgendwann durch die Anmeldung,
        aber nicht mehr ins 3D-Haus.
        """
        user: User | None = ctx.resolve_token(token)
        grund = ctx.fenster_zu(user)
        if grund is not None and grund.gilt_ab is not None:
            # Eine Pause mit bekanntem Ende (Punkt 624): Der Grund ist
            # die Zeit, ab der es weitergeht - wie bei ``/ws``.
            return None, CODE_FENSTER_ZU, grund.gilt_ab.isoformat(timespec="minutes")
        if user is None or not user.active():
            return None, CODE_ABGEMELDET, "Ungültiges Token"
        if user.role == Role.GUEST:
            return None, CODE_KEIN_ZUTRITT, SATZ_GAST
        return user, 0, ""

    async def anmeldung(websocket: WebSocket) -> str | None:
        """Die erste Nachricht: ``{"type": "anmelden", "token": "…"}``.

        Das Token steht in der Nachricht und nicht in der Adresse
        (Entscheid 8) - Adressen landen in den Protokollen von Proxys.
        Gibt das Token zurück, oder ``None``, wenn die Leitung schon zu ist.
        """
        try:
            text = await asyncio.wait_for(_text(websocket), ANMELDEFRIST)
        except TimeoutError:
            await _schliessen(websocket, CODE_REGELVERSTOSS, "Anmeldung fehlt")
            return None
        except WebSocketDisconnect:
            return None
        # Erst die Länge, dann lesen: Die erste Nachricht kommt von
        # jemandem, den noch niemand kennt.
        nachricht = _objekt(text) if text is not None and len(text) <= MAX_NACHRICHT else None
        if nachricht is None or nachricht.get("type") != "anmelden":
            await _schliessen(websocket, CODE_REGELVERSTOSS, "Anmeldung unlesbar")
            return None
        token = nachricht.get("token")
        # Ein leeres Token ist beim offenen Zugang gültig.
        return token if isinstance(token, str) else ""

    @app.websocket("/api/haus3d/ws")
    async def haus3d_ws(websocket: WebSocket) -> None:
        adresse = throttle_module.client_address(websocket)
        # Erst annehmen, dann schliessen (Punkt 579): Ein close() vor dem
        # accept() kommt im Browser als «abgebrochen» an, ohne Code - und
        # die Brücke hielte einen Rauswurf für ein Netzproblem.
        await websocket.accept()
        warten = ctx.throttle.blocked_for(adresse)
        if warten > 0:
            await _schliessen(websocket, CODE_GEBREMST, str(round(warten)))
            return
        token = await anmeldung(websocket)
        if token is None:
            return
        # Noch einmal fragen: Zwischen Annehmen und erster Nachricht liegen
        # bis zu zehn Sekunden. Wer in dieser Zeit viele Leitungen öffnet,
        # **bevor** der erste Fehlversuch gezählt ist, kam sonst mit jeder
        # an der Sperre vorbei - «zehn Versuche je Viertelstunde» wären so
        # viele gewesen, wie sich in zehn Sekunden Leitungen öffnen lassen.
        # Von hier bis ``failed`` steht kein ``await`` (``zutritt`` ist
        # synchron): Käme eines dazwischen, wäre die Lücke wieder da.
        warten = ctx.throttle.blocked_for(adresse)
        if warten > 0:
            await _schliessen(websocket, CODE_GEBREMST, str(round(warten)))
            return
        user, code, grund = zutritt(token)
        if user is None:
            if code == CODE_ABGEMELDET:
                # Mit Fingerabdruck wie bei ``/ws``: Dasselbe tote Token
                # im Takt ist kein Rateversuch (core/throttle.py).
                gesperrt = ctx.throttle.failed(
                    adresse, kennung=throttle_module.fingerabdruck(token)
                )
                if gesperrt:
                    log.warning(
                        "haus3d ereignis=gesperrt adresse=%s grund=ungueltige_tokens", adresse
                    )
            await _schliessen(websocket, code, grund)
            return
        ctx.throttle.succeeded(adresse)
        await leitung(websocket, token, user)

    async def leitung(websocket: WebSocket, token: str, user: User) -> None:
        """Eine angemeldete Leitung: der Stand, dann alles, was sich ändert."""
        schlange: asyncio.Queue[tuple[str, Any]] = asyncio.Queue(maxsize=WARTESCHLANGE)
        voll = asyncio.Event()
        # Geräte, deren Vergleich schon ansteht - ein Fernseher meldet
        # sich beim Einschalten fünfmal in einer Sekunde, verglichen wird
        # ohnehin mit dem, was dann gilt.
        anstehend: set[str] = set()
        gedaechtnis = Gedaechtnis()

        def einreihen(art: str, wert: Any = None) -> None:
            try:
                schlange.put_nowait((art, wert))
            except asyncio.QueueFull:
                voll.set()

        def auf_bus(typ: str, data: dict[str, Any]) -> None:
            # Synchron, und nur einreihen: Der Bus wartet jeden Zuhörer
            # ab. Wer hier auf einen Browser wartete, der nicht abnimmt,
            # hielte jede Zustandsmeldung im ganzen Haus auf.
            if typ == haus3ddienst.EREIGNIS:
                einreihen("plan", data)
                return
            entity = data.get("entity")
            hub_id = str(
                data.get("entity_id") or (entity.get("id") if isinstance(entity, dict) else "") or ""
            )
            if hub_id and hub_id not in anstehend:
                anstehend.add(hub_id)
                einreihen("geraet", hub_id)

        def faellig(art: str, wert: Any) -> list[dict[str, Any]]:
            """Was auf einen Eintrag der Warteschlange hin hinausgeht."""
            if art == "pong":
                return [{"type": "pong"}]
            if art == "plan":
                return [
                    {
                        "type": "plan",
                        "plan": str(wert.get("plan") or HAUPTPLAN),
                        "revision": wert.get("revision"),
                    }
                ]
            if art == "geraet":
                # Gelesen wird, was **jetzt** gilt, nicht was das Ereignis
                # trug: So fallen ein entferntes, ein unsichtbar
                # gewordenes und ein geändertes Gerät in denselben
                # Vergleich, und Zwischenzustände gehen gar nicht erst
                # hinaus.
                anstehend.discard(wert)
                entity = hub.registry.get(wert)
                sicht = sichtbar(user, [entity]) if entity is not None else []
                return gedaechtnis.raeume(hub.known_rooms()) + gedaechtnis.geraet(
                    wert, sicht[0] if sicht else None, startzeit()
                )
            geraete, szenen = lage(user)
            return gedaechtnis.abgleich(
                geraete,
                szenen,
                hub.known_rooms(),
                haus3d.sonne(datetime.now(UTC), *standort()),
                startzeit(),
            )

        async def senden() -> None:
            nonlocal user
            while True:
                art, wert = await schlange.get()
                if art == "takt":
                    # Eine offene Leitung fragt sonst nie wieder, wer sie
                    # ist: Läuft die Sitzung ab, wird jemand zum Gast oder
                    # schliesst das Zeitfenster eines Kindes, bliebe das
                    # Bild einfach stehen.
                    aktuell, code, grund = zutritt(token)
                    if aktuell is None:
                        await _schliessen(websocket, code, grund)
                        return
                    user = aktuell
                try:
                    nachrichten = faellig(art, wert)
                except Exception:
                    # Ein Gerät, an dem die Übersetzung scheitert, soll
                    # nicht die Leitung für alle anderen kosten.
                    log.exception("haus3d ereignis=meldung_gescheitert art=%s", art)
                    continue
                for nachricht in nachrichten:
                    await websocket.send_json(nachricht)

        async def empfangen() -> None:
            while True:
                text = await _text(websocket)
                nachricht = _objekt(text) if text and len(text) <= MAX_NACHRICHT else None
                if nachricht is not None and nachricht.get("type") == "ping":
                    einreihen("pong")

        async def takten() -> None:
            while True:
                await asyncio.sleep(TAKT)
                einreihen("takt")

        def abholen(aufgabe: asyncio.Task[Any]) -> None:
            """Auf diese Aufgaben wartet niemand - was in ihnen schiefging,
            stünde sonst nirgends. Dass der Browser geht, ist der Normalfall."""
            if aufgabe.cancelled():
                return
            fehler = aufgabe.exception()
            if fehler is not None and not isinstance(fehler, WebSocketDisconnect | RuntimeError):
                log.warning("haus3d ereignis=leitung_gescheitert fehler=%r", fehler)

        # Erst zuhören, dann den Stand lesen: Was dazwischen geschieht,
        # steht in der Warteschlange und wird gegen das Gesendete gehalten.
        abos = [
            hub.bus.subscribe(typ, auf_bus)
            for typ in ("state_changed", "entity_added", "entity_removed", haus3ddienst.EREIGNIS)
        ]
        aufgaben: list[asyncio.Task[Any]] = []
        try:
            geraete, szenen = lage(user)
            stand = stand_aus(user, geraete, szenen)
            gedaechtnis.merken(
                geraete, szenen, stand["areas"], stand["states"].get("sun.sun"), startzeit()
            )
            await websocket.send_json({"type": "stand", **stand})
            for ablauf in (senden(), empfangen(), takten(), voll.wait()):
                aufgabe = asyncio.create_task(ablauf)
                aufgabe.add_done_callback(abholen)
                aufgaben.append(aufgabe)
            await asyncio.wait(aufgaben, return_when=asyncio.FIRST_COMPLETED)
        except WebSocketDisconnect:
            # Die Gegenseite ist schon weg.
            pass
        finally:
            # Hier wird auf nichts gewartet, wie bei ``/ws``: Wird die
            # Leitung von aussen abgebrochen (der Hub hält an), muss genau
            # dieser Abbruch weiter nach oben - ein ``await`` an dieser
            # Stelle ersetzte ihn durch den der eigenen Aufgaben.
            for abmelden in abos:
                abmelden()
            for aufgabe in aufgaben:
                aufgabe.cancel()
        if voll.is_set():
            # Der Browser nimmt nicht ab (verdeckter Reiter, Leitung
            # hängt). Schliessen statt weiter sammeln: Die Brücke
            # verbindet neu und holt den ganzen Stand.
            log.warning("haus3d ereignis=warteschlange_voll benutzer=%s", user.name)
            await _schliessen(websocket, CODE_SPAETER, "Zu viele Meldungen")
