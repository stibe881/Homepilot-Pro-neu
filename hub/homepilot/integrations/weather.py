"""Wetterlage, Mehrtagesvorhersage und Regen-Vorwarnung über Open-Meteo.

Konfiguration:
  - integration: weather
    latitude: 47.13844        # Zell LU
    longitude: 7.92059
    name: Zell LU
    scan_interval: 1800

Open-Meteo ist kostenlos und braucht keinen Schlüssel. Geliefert werden
der aktuelle Wert und die nächsten sieben Tage – die App zeigt heute plus
die Woche.

Dazu die Viertelstundenwerte der nächsten Stunden: Daraus wird die
einzige Zahl gerechnet, die man am Fenster braucht - in wie vielen
Minuten es anfängt (core/regen.py). «60 % heute» beantwortet die Frage
«muss ich die Wäsche jetzt hereinholen?» nicht.
"""

from __future__ import annotations

import asyncio
import json
import math
from datetime import datetime, timedelta
from typing import Any

import aiohttp

from ..core import giessen, regen
from ..core.entity import EntityKind
from ..core.integration import Integration

API = "https://api.open-meteo.com/v1/forecast"

#: Was bei Open-Meteo unter «current» angefragt wird. Der Grundstock trägt
#: seit je die Wetterkarte, die Vorwarnung, die Giess-Erinnerung und die
#: Winterlage - er darf nie an etwas Neuem hängen.
CURRENT_GRUNDSTOCK = "temperature_2m,weather_code"
#: Dazu das, was das 3D-Haus für sein Wetterbild braucht (Punkt 785): Wolken
#: und Wind. Die Namen stammen aus dem Wissen über Open-Meteo, nicht aus
#: einem Abruf - ob sie stimmen, zeigt erst der erste Lauf im Haus (im Log:
#: «Open-Meteo lehnt …»). Siehe ``_refresh``: Lehnt der Dienst sie mit 400 ab,
#: fragt der Hub mit dem Grundstock allein nach, und alles Übrige läuft weiter.
CURRENT_ERWEITERT = CURRENT_GRUNDSTOCK + ",cloud_cover,wind_speed_10m,wind_gusts_10m,wind_direction_10m"

ABLEHNUNG_MAX = 200


def ablehnungsgrund(koerper: str) -> str:
    """Der Grund einer Ablehnung (400) aus dem Körper der Antwort. (rein, testbar)

    Open-Meteo antwortet mit ``{"error": true, "reason": "..."}``; der Satz nennt das
    Feld (bei einem falschen Breitengrad auch dessen Wert - das Log bleibt im
    Haus). Alles andere wird auf eine Zeile gekürzt. Höchstens
    ``ABLEHNUNG_MAX`` Zeichen: Das Log bekommt eine Zeile, keine Seite.
    """
    text = koerper.strip()
    if text.startswith("{"):
        try:
            roh = json.loads(text)
        except ValueError:
            roh = None
        if isinstance(roh, dict) and isinstance(roh.get("reason"), str):
            text = roh["reason"]
    return " ".join(text.split())[:ABLEHNUNG_MAX]

# WMO-Wettercodes → (Kurztext, Ionicons-Symbol). Bewusst zusammengefasst:
# die App braucht ein erkennbares Bild, keine 28 Feinabstufungen.
WMO = {
    0: ("Klar", "sunny-outline"),
    1: ("Meist klar", "partly-sunny-outline"),
    2: ("Bewölkt", "partly-sunny-outline"),
    3: ("Bedeckt", "cloud-outline"),
    45: ("Nebel", "cloud-outline"),
    48: ("Reifnebel", "cloud-outline"),
    51: ("Leichter Niesel", "rainy-outline"),
    53: ("Niesel", "rainy-outline"),
    55: ("Starker Niesel", "rainy-outline"),
    56: ("Gefrierender Niesel", "rainy-outline"),
    57: ("Gefrierender Niesel", "rainy-outline"),
    61: ("Leichter Regen", "rainy-outline"),
    63: ("Regen", "rainy-outline"),
    65: ("Starker Regen", "rainy-outline"),
    66: ("Gefrierender Regen", "rainy-outline"),
    67: ("Gefrierender Regen", "rainy-outline"),
    71: ("Leichter Schnee", "snow-outline"),
    73: ("Schnee", "snow-outline"),
    75: ("Starker Schnee", "snow-outline"),
    77: ("Schneegriesel", "snow-outline"),
    80: ("Regenschauer", "rainy-outline"),
    81: ("Regenschauer", "rainy-outline"),
    82: ("Heftige Schauer", "thunderstorm-outline"),
    85: ("Schneeschauer", "snow-outline"),
    86: ("Schneeschauer", "snow-outline"),
    95: ("Gewitter", "thunderstorm-outline"),
    96: ("Gewitter mit Hagel", "thunderstorm-outline"),
    99: ("Schweres Gewitter", "thunderstorm-outline"),
}


# Schnee und gefrierender Niederschlag (Punkt 585 der Werkbank): Bei
# diesen Codes gilt die Winterlage - Auto freikratzen, Kinder mit
# Stiefeln, zehn Minuten früher los. Die vier gefrierenden sind eigens
# markiert: Glatteis kommt ohne einen Zentimeter Schnee.
GEFRIEREND = frozenset({56, 57, 66, 67})
WINTER = GEFRIEREND | frozenset({71, 73, 75, 77, 85, 86})

#: So weit zurück zählt «über Nacht» - vom Vorabend bis jetzt.
NACHT_STUNDEN = 12


def ist_winter(code: Any) -> bool:
    """Schnee oder gefrierender Niederschlag? (rein, testbar)"""
    try:
        return int(code) in WINTER
    except (TypeError, ValueError):
        return False


def nachtschnee_cm(hourly: Any, jetzt: datetime) -> float:
    """Wie viel Schnee in den letzten zwölf Stunden fiel (rein, testbar).

    Summe der stündlichen ``snowfall``-Werte (Open-Meteo liefert sie in
    Zentimetern) vom Vorabend bis zur angebrochenen Stunde. Die
    Vergangenheitsstunden stehen dank ``past_days`` in derselben
    Antwort. Ohne Werte 0.0 - erfunden wird nichts.
    """
    if not isinstance(hourly, dict):
        return 0.0
    times = hourly.get("time") or []
    schnee = hourly.get("snowfall") or []
    von = jetzt - timedelta(hours=NACHT_STUNDEN)
    summe = 0.0
    for index, roh in enumerate(times):
        zeit = _zeitpunkt(roh)
        if zeit is None or zeit < von or zeit > jetzt:
            continue
        summe += _round_mm(schnee[index] if index < len(schnee) else None)
    return round(summe, 1)


def describe_code(code: Any) -> tuple[str, str]:
    """WMO-Code → (Text, Symbol); Unbekanntes bleibt neutral."""
    try:
        return WMO[int(code)]
    except (KeyError, TypeError, ValueError):
        return ("—", "cloud-outline")


def stunden_heute(hourly: Any, jetzt: datetime) -> list[dict[str, Any]]:
    """Die restlichen Stunden des heutigen Tages (rein, testbar).

    Für die aufgeklappte Wetterkarte: Ein Tipp darauf soll sagen, wie
    der Tag wird - Stunde für Stunde. Vergangene Stunden fallen weg
    (nur die angebrochene bleibt: In ihr steht man ja gerade), und
    morgen auch - dafür ist die Wochenzeile da. Open-Meteo liefert in
    derselben Liste nämlich beides, die Vergangenheitstage (past_days)
    und die ganze Woche voraus.
    """
    if not isinstance(hourly, dict):
        return []
    times = hourly.get("time") or []
    temps = hourly.get("temperature_2m") or []
    codes = hourly.get("weather_code") or []
    rain = hourly.get("precipitation_probability") or []
    # Die Menge zusätzlich zur Wahrscheinlichkeit: Der Schulweg-Hinweis
    # (core/regen.py, Punkt 584) rechnet wie die Vorwarnung mit
    # Millimetern - «60 %» heisst nicht, dass es um vier Uhr regnet.
    mengen = hourly.get("precipitation") or []
    ab = jetzt.replace(minute=0, second=0, microsecond=0)
    heute = jetzt.date()
    zeilen: list[dict[str, Any]] = []
    for index, roh in enumerate(times):
        zeit = _zeitpunkt(roh)
        if zeit is None or zeit < ab or zeit.date() != heute:
            continue
        text, icon = describe_code(codes[index] if index < len(codes) else None)
        zeilen.append(
            {
                "time": str(roh),
                "temp": _round(temps[index] if index < len(temps) else None),
                "text": text,
                "icon": icon,
                "rain": rain[index] if index < len(rain) else None,
                "mm": _round_mm(mengen[index] if index < len(mengen) else None),
            }
        )
    return zeilen


def jetzt_block(current: Any) -> dict[str, Any]:
    """Der Block ``now`` der Entität: was das 3D-Haus draussen zeichnet (rein, testbar).

    ``code`` (WMO), ``cloud`` (Prozent), ``wind_kmh``, ``gust_kmh``,
    ``wind_dir`` (Grad, woher der Wind kommt). Was die Antwort nicht
    liefert, **fehlt im Block** - erfunden wird nichts, und das Bild
    zeichnet nur, was da ist. Das ist auch der Fall, wenn Open-Meteo einen
    der neuen Namen nicht kennt (dann gilt die Rückfallanfrage, siehe
    ``WeatherIntegration._refresh``): Der Code allein trägt Regen, Schnee,
    Nebel und Gewitter.
    """
    if not isinstance(current, dict):
        return {}
    block: dict[str, Any] = {}
    for ziel, quelle in (
        ("code", "weather_code"),
        ("cloud", "cloud_cover"),
        ("wind_kmh", "wind_speed_10m"),
        ("gust_kmh", "wind_gusts_10m"),
        ("wind_dir", "wind_direction_10m"),
    ):
        wert = current.get(quelle)
        # ``bool`` ist in Python ein ``int``: ein ``True`` ist keine Windstärke.
        if isinstance(wert, (int, float)) and not isinstance(wert, bool) and math.isfinite(wert):
            block[ziel] = round(wert)
    return block


def parse_forecast(
    payload: dict[str, Any], jetzt: datetime | None = None
) -> dict[str, Any]:
    """Übersetzt die Open-Meteo-Antwort in Entitäts-Attribute (rein, testbar)."""
    current = payload.get("current") or {}
    text, icon = describe_code(current.get("weather_code"))
    # Die Uhr der Antwort, nicht die des Hubs: Open-Meteo liefert seine
    # Zeiten in der angefragten Zone (Europe/Zurich), und ein Hub, der
    # in einem Container auf UTC läuft, läge damit zwei Stunden daneben -
    # jeder Schauer sähe aus, als käme er in zwei Stunden.
    if jetzt is None:
        jetzt = _zeitpunkt(current.get("time")) or datetime.now()
    daily = payload.get("daily") or {}
    days_out = []
    times = daily.get("time") or []
    codes = daily.get("weather_code") or []
    highs = daily.get("temperature_2m_max") or []
    lows = daily.get("temperature_2m_min") or []
    rain = daily.get("precipitation_probability_max") or []
    uv = daily.get("uv_index_max") or []
    summe = daily.get("precipitation_sum") or []
    heute_iso = jetzt.date().isoformat()
    # Die vergangenen Tage stehen in derselben Liste wie die kommenden
    # (past_days) - sie gehören aber nicht in die Wochenansicht, sondern
    # nur in die Trockenheits-Rechnung.
    vergangen: list[dict[str, Any]] = []
    for index, day in enumerate(times):
        day_text, day_icon = describe_code(codes[index] if index < len(codes) else None)
        regen_mm = _round_mm(summe[index] if index < len(summe) else None)
        if str(day) < heute_iso:
            vergangen.append({"date": day, "rain_mm": regen_mm})
            continue
        days_out.append(
            {
                "date": day,
                "code": codes[index] if index < len(codes) else None,
                "text": day_text,
                "icon": day_icon,
                "high": _round(highs[index] if index < len(highs) else None),
                "low": _round(lows[index] if index < len(lows) else None),
                "rain": rain[index] if index < len(rain) else None,
                "uv": _round(uv[index] if index < len(uv) else None),
                "rain_mm": regen_mm,
            }
        )
    return {
        "state": text,
        "icon": icon,
        "temperature": _round(current.get("temperature_2m")),
        # Wolken, Wind und der rohe Code für das 3D-Haus (Punkt 785,
        # core/haus3dwetter.py). Ein eigener Block: Die Schlüssel darüber
        # und darunter bleiben, wie sie die App und die Wächter lesen.
        "now": jetzt_block(current),
        "days": days_out,
        # Der heutige Tag Stunde für Stunde - die Antwort auf den Tipp
        # auf die Wetterkarte. Nur die restlichen Stunden: Was vorbei
        # ist, braucht keine Vorhersage mehr.
        "hours": stunden_heute(payload.get("hourly"), jetzt),
        # Regenjacke in den Thek? Die Zeile für die Wetterkarte; der
        # Morgengruss rechnet sie zur Meldestunde frisch (Punkt 584).
        "schulweg": regen.schulweg_hinweis(
            stunden_heute(payload.get("hourly"), jetzt), jetzt
        ),
        # Der Tageshöchstwert heute, griffbereit: Die Karte und der
        # Morgen-Hinweis fragen genau danach, nicht nach der Woche.
        "uv_today": days_out[0]["uv"] if days_out else None,
        # Wie lange es nicht geregnet hat, was noch kommt und wie warm
        # es heute wird - die drei Zahlen der Giess-Erinnerung
        # (core/giessen.py).
        "dry_days": giessen.trockentage(vergangen, days_out[0] if days_out else None),
        "rain_next": giessen.regen_kommt(days_out),
        "high": days_out[0]["high"] if days_out else None,
        # Die Winterlage (Punkt 585): Neuschnee über Nacht in Zentimetern
        # und der aktuelle Code, wenn er Schnee oder gefrierenden
        # Niederschlag meint - sonst None. Der Morgengruss sagt daraus
        # «freikratzen», der Losfahr-Wecker rechnet länger.
        "snow_tonight_cm": nachtschnee_cm(payload.get("hourly"), jetzt),
        "winter_code": (
            int(current["weather_code"])
            if ist_winter(current.get("weather_code"))
            else None
        ),
        # Die Vorwarnung fährt am selben Zustand mit: Die App zeigt sie
        # auf der Wetterkarte, der Wächter meldet sie, wenn dabei ein
        # Fenster offen steht - beide lesen dieselbe Entität.
        "rain": {
            **regen.analyse(payload.get("minutely_15"), jetzt),
            # Die Reihe hinter dem Satz: acht Viertelstunden für die
            # kleine Grafik auf der Wetterkarte.
            "bars": regen.balken(payload.get("minutely_15"), jetzt),
            # Und die gröbere Frage für den Rest des Tages: Steht in den
            # nächsten zwei Stunden nichts an, sagt die Karte trotzdem,
            # wie lange man noch hat.
            "hours": regen.naechste_stunden(payload.get("hourly"), jetzt),
        },
    }


def _round_mm(wert: Any) -> float:
    """Niederschlag in Millimetern, eine Nachkommastelle (rein)."""
    try:
        return round(float(wert), 1)
    except (TypeError, ValueError):
        return 0.0


def _zeitpunkt(wert: Any) -> datetime | None:
    """«2026-08-27T22:15» → datetime; alles andere → None (rein)."""
    try:
        return datetime.fromisoformat(str(wert))
    except (TypeError, ValueError):
        return None


def _round(value: Any) -> Any:
    return round(float(value)) if isinstance(value, (int, float)) else None


class WeatherIntegration(Integration):
    name = "weather"

    async def setup(self) -> None:
        self._lat = float(self.config.get("latitude", 47.13844))
        self._lon = float(self.config.get("longitude", 7.92059))
        self._interval = self.scan_interval()
        self._session = self.http_session(timeout=aiohttp.ClientTimeout(total=30))
        # Mit den Wolken- und Windfeldern fragen, bis Open-Meteo sie ablehnt.
        self._erweitert = True

        await self.add_entity(
            "forecast",
            EntityKind.WEATHER,
            self.config.get("name", "Wetter"),
            state={"state": "—", "days": []},
            available=False,
        )
        await self._refresh()
        self.start_task(self._poll_loop())

    async def _poll_loop(self) -> None:
        while True:
            await asyncio.sleep(self._interval)
            await self._refresh()

    async def _refresh(self) -> None:
        entity_id = self.entity_id("forecast")
        params: dict[str, str | int | float] = {
            "latitude": self._lat,
            "longitude": self._lon,
            "current": CURRENT_ERWEITERT if self._erweitert else CURRENT_GRUNDSTOCK,
            # Viertelstundenwerte für die Vorwarnung; feiner gibt es
            # bei Open-Meteo nicht, und feiner tun als die Quelle wäre
            # eine erfundene Zahl (core/regen.py).
            "minutely_15": "precipitation",
            # Stundenwerte für die aufgeklappte Wetterkarte: Wie wird
            # der heutige Tag? Der Parser behält nur die restlichen
            # Stunden von heute (stunden_heute).
            # 'precipitation' dazu: Daraus rechnet sich, in wie vielen
            # Stunden es anfängt (core/regen.py, naechste_stunden). Die
            # Wahrscheinlichkeit allein taugt dafür nicht - «60 %» heisst
            # nicht, dass es um vier Uhr regnet.
            # 'snowfall' für die Winterlage (Punkt 585): Wie viel über
            # Nacht fiel, steht in den Vergangenheitsstunden derselben
            # Antwort.
            "hourly": "temperature_2m,weather_code,precipitation_probability,"
            "precipitation,snowfall",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
            "precipitation_probability_max,uv_index_max,precipitation_sum,"
            "snowfall_sum",
            # Fünf Tage zurück: Daraus rechnet sich, wie lange es nicht
            # mehr geregnet hat (core/giessen.py). Sie stehen in
            # derselben Antwort - eine zweite Anfrage dafür wäre eine
            # zweite Fehlerquelle.
            "past_days": "5",
            "timezone": "Europe/Zurich",
            "forecast_days": "7",
        }
        try:
            payload = await self._abrufen(params)
        except aiohttp.ClientResponseError as err:
            # Die neuen Felder (Wolken, Wind) sind aus dem Wissen über
            # Open-Meteo geschrieben, nicht aus einem Abruf. Hiesse eines
            # anders, wäre das ein 400 - und mit ihm fielen die Wetterkarte,
            # die Regenvorwarnung, das Giessen, die Winterlage und der
            # Schulweg aus, nur weil das 3D-Haus Wind zeichnen möchte. Darum
            # eine zweite Anfrage mit dem Grundstock allein: Gelingt sie,
            # lag es an den neuen Feldern (sie bleiben bis zum nächsten Start
            # draussen, das Haus zeichnet dann ohne Wind), und alles andere
            # läuft, als wäre nichts gewesen.
            if err.status != 400 or not self._erweitert:
                await self._nicht_erreichbar(entity_id, err)
                return
            params["current"] = CURRENT_GRUNDSTOCK
            try:
                payload = await self._abrufen(params)
            except Exception as zweiter:
                await self._nicht_erreichbar(entity_id, zweiter)
                return
            self._erweitert = False
            self.log.warning(
                "Open-Meteo lehnt die Felder %s ab (%s) - ohne sie geht es weiter, "
                "das 3D-Haus zeichnet ohne Wolken- und Windwerte",
                CURRENT_ERWEITERT.removeprefix(CURRENT_GRUNDSTOCK + ","),
                err.message,
            )
        except Exception as err:
            await self._nicht_erreichbar(entity_id, err)
            return
        await self.hub.registry.update_state(
            entity_id, parse_forecast(payload), available=True
        )

    async def _abrufen(self, params: dict[str, str | int | float]) -> dict[str, Any]:
        async with self._session.get(API, params=params) as response:
            try:
                response.raise_for_status()
            except aiohttp.ClientResponseError as err:
                if err.status != 400:
                    raise
                # Welches Feld Open-Meteo ablehnt, steht nur im Körper der
                # Antwort - der Reason-Satz von aiohttp («Bad Request») sagt es
                # nicht, und ohne den Namen liesse sich ein falsch geschriebenes
                # Feld nicht finden (docs/haus3d.md, «Am Gerät zu prüfen»).
                try:
                    grund = ablehnungsgrund(await response.text())
                except Exception:
                    grund = ""
                if not grund:
                    raise
                raise aiohttp.ClientResponseError(
                    err.request_info,
                    err.history,
                    status=err.status,
                    message=f"{err.message}: {grund}",
                    headers=err.headers,
                ) from err
            payload: dict[str, Any] = await response.json()
            return payload

    async def _nicht_erreichbar(self, entity_id: str, err: Exception) -> None:
        self.log.warning("Open-Meteo nicht erreichbar: %s", err)
        await self.hub.registry.update_state(entity_id, {}, available=False)


INTEGRATION = WeatherIntegration
