"""Das Wetter draussen für das 3D-Haus (Punkt 785): Übersetzung, Quelle, Route.

Die Übersetzung (``core/haus3dwetter.py``) ist rein und läuft ohne Hub; die
Abfrage bei Open-Meteo (``integrations/weather.py``) mit einer nachgebauten
Antwort, die Route über den echten Hub mit Demo-Integration. Keine Verbindung
nach aussen: Die Feldnamen der neuen Wetterwerte stammen aus dem Wissen über
Open-Meteo, nicht aus einem Abruf - was davon im Haus stimmt, zeigt erst der
erste Lauf (``docs/haus3d.md``, «Am Gerät zu prüfen»).
"""

from __future__ import annotations

import asyncio
import json
import math
import time
from datetime import datetime
from types import SimpleNamespace
from typing import Any

import aiohttp
import pytest

from homepilot.core import haus3d, haus3dwetter
from homepilot.core.entity import Entity, EntityKind
from homepilot.core.users import Role
from homepilot.integrations import weather

from .test_haus3d_api import (
    BESITZER,
    BEWOHNER,
    GAST,
    KIND,
    KIND_ZIMMER,
    PROBE,
    auth,
    laufend,
)

# ── Die Tabelle der Codes ───────────────────────────────────────────────────


def test_die_tabelle_der_bilder_kennt_genau_die_codes_des_wetterdienstes():
    """Kommt ein Code zur Quelle dazu oder fällt einer weg, bleibt sonst ein Haus
    bei strömendem Regen trocken - oder zeichnet ein Wetter, das keiner meldet."""
    assert set(haus3dwetter.WMO_BILD) == set(weather.WMO)


def test_nur_die_gewittercodes_blitzen_und_82_regnet_stark_ohne_blitz():
    blitzt = {code for code, bild in haus3dwetter.WMO_BILD.items() if bild.blitz}
    assert blitzt == {95, 96, 99}
    # 82 heisst «heftige Regenschauer» (die Quelle ordnet ihm trotzdem das
    # Gewittersymbol zu): ein Blitz käme aus dem Nichts.
    bild = haus3dwetter.WMO_BILD[82]
    assert (bild.niederschlag, bild.staerke, bild.blitz, bild.hagel) == ("regen", 3, False, False)


def test_hagel_gibt_es_nur_im_gewitter():
    mit_hagel = {code for code, bild in haus3dwetter.WMO_BILD.items() if bild.hagel}
    assert mit_hagel == {96, 99}
    assert all(haus3dwetter.WMO_BILD[c].blitz for c in mit_hagel)


@pytest.mark.parametrize(
    ("codes", "art"),
    [
        ((71, 73, 75, 77, 85, 86), "schnee"),
        ((56, 57, 66, 67), "eisregen"),
        ((51, 53, 55), "niesel"),
        ((61, 63, 65, 80, 81, 82), "regen"),
        ((0, 1, 2, 3, 45, 48), "kein"),
    ],
)
def test_jeder_code_ergibt_die_art_niederschlag_die_sein_text_sagt(codes, art):
    for code in codes:
        assert haus3dwetter.WMO_BILD[code].niederschlag == art, code


def test_wo_nichts_faellt_ist_die_staerke_null_und_wo_etwas_faellt_nicht():
    for code, bild in haus3dwetter.WMO_BILD.items():
        assert (bild.niederschlag == "kein") == (bild.staerke == 0), code
        assert 0 <= bild.nebel <= 1 and 0 <= bild.wolken <= 1, code


def test_nebel_kommt_aus_den_nebelcodes_und_aus_keinem_anderen_starken():
    assert haus3dwetter.WMO_BILD[45].nebel >= 0.7
    assert haus3dwetter.WMO_BILD[48].nebel >= 0.7
    assert max(b.nebel for c, b in haus3dwetter.WMO_BILD.items() if c not in (45, 48)) < 0.3


# ── Lage ────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("jetzt", [None, {}, {"code": None}, {"code": 4}, {"code": "x"}, {"code": True}, {"code": 61.5}, "regen", [], {"code": float("nan")}])
def test_ohne_gueltigen_code_gibt_es_keine_lage(jetzt):
    """Es wird nie ein Wetter erfunden."""
    assert haus3dwetter.lage(jetzt) is None


def test_die_gemeldete_bewoelkung_gewinnt_gegen_die_schaetzung_aus_dem_code():
    assert haus3dwetter.lage({"code": 2})["wolken"] == haus3dwetter.WMO_BILD[2].wolken
    assert haus3dwetter.lage({"code": 2, "cloud": 10})["wolken"] == 0.1
    assert haus3dwetter.lage({"code": 2, "cloud": 250})["wolken"] == 1.0
    assert haus3dwetter.lage({"code": 2, "cloud": -5})["wolken"] == 0.0


def test_ohne_windwerte_steht_der_wind_still_und_ohne_richtung():
    wind = haus3dwetter.lage({"code": 63})["wind"]
    assert wind == {"staerke": 0.0, "boeen": 0.0, "woher": None}


def test_die_windrichtung_wird_auf_null_bis_360_gebracht():
    assert haus3dwetter.lage({"code": 0, "wind_dir": 405})["wind"]["woher"] == 45.0
    assert haus3dwetter.lage({"code": 0, "wind_dir": -90})["wind"]["woher"] == 270.0


def test_wind_staerke_ist_still_voll_und_dazwischen_gleichmaessig():
    assert haus3dwetter.wind_staerke(0) == 0.0
    assert haus3dwetter.wind_staerke(8) == 0.0
    assert haus3dwetter.wind_staerke(70) == 1.0
    assert haus3dwetter.wind_staerke(300) == 1.0
    assert haus3dwetter.wind_staerke(None) == 0.0
    assert haus3dwetter.wind_staerke(True) == 0.0
    assert haus3dwetter.wind_staerke(float("nan")) == 0.0
    werte = [haus3dwetter.wind_staerke(k) for k in range(8, 71, 2)]
    assert werte == sorted(werte)


def test_richtung_nach_welt_dreht_mit_dem_norden_des_plans():
    # Nordwind (woher 0) weht nach Süden; Norden liegt bei north=0 auf -z.
    assert haus3dwetter.richtung_nach_welt(0, 0) == (0.0, 1.0)
    # Ostwind weht nach Westen.
    assert haus3dwetter.richtung_nach_welt(90, 0) == (-1.0, 0.0)
    # Liegt Norden auf +x (north=90), weht der Nordwind nach -x.
    assert haus3dwetter.richtung_nach_welt(0, 90) == (-1.0, 0.0)
    assert haus3dwetter.richtung_nach_welt(None) is None
    assert haus3dwetter.richtung_nach_welt("x") is None
    x, z = haus3dwetter.richtung_nach_welt(225, 0)
    assert math.isclose(math.hypot(x, z), 1.0, abs_tol=1e-3)


def test_himmelsrichtungen_in_worten():
    assert haus3dwetter.himmelsrichtung(0) == "Nord"
    assert haus3dwetter.himmelsrichtung(225) == "Südwest"
    assert haus3dwetter.himmelsrichtung(359) == "Nord"
    assert haus3dwetter.himmelsrichtung(None) is None


# ── Der Satz ────────────────────────────────────────────────────────────────


def test_der_satz_nennt_wetter_temperatur_und_wind_in_worten():
    zustand = {"temperature": 6, "now": {"code": 61, "wind_kmh": 15, "wind_dir": 225}}
    assert haus3dwetter.satz(zustand) == "Leichter Regen, 6 °C, leichter Wind aus Südwest"
    # Ohne Windrichtung: nur die Stärke.
    assert haus3dwetter.satz({"temperature": -3, "now": {"code": 71, "wind_kmh": 30}}).endswith("-3 °C, Wind")
    assert haus3dwetter.satz({"temperature": 20, "now": {"code": 0, "wind_kmh": 2}}).endswith("windstill")
    assert haus3dwetter.satz({"temperature": 20, "now": {"code": 95, "wind_kmh": 80, "wind_dir": 270}}).endswith("Sturm aus West")


def test_der_satz_laesst_weg_was_fehlt_und_gibt_ohne_code_keinen():
    assert haus3dwetter.satz({"now": {"code": 3}}) == weather.WMO[3][0]
    assert haus3dwetter.satz({"temperature": 5, "now": {"code": 3}}).endswith("5 °C")
    assert haus3dwetter.satz({"temperature": 5, "now": {}}) == ""
    assert haus3dwetter.satz({"temperature": 5}) == ""
    assert haus3dwetter.satz(None) == ""
    assert "Wind" not in haus3dwetter.satz({"temperature": 5, "now": {"code": 3}})


def test_der_satz_hat_keine_kilometerzahl_und_kein_ss_fehler():
    satz = haus3dwetter.satz({"temperature": 6, "now": {"code": 63, "wind_kmh": 45, "wind_dir": 180}})
    assert "km" not in satz and "ß" not in satz
    assert satz == "Regen, 6 °C, starker Wind aus Süd"


# ── wetterbild ──────────────────────────────────────────────────────────────

JETZT = 1_800_000_000.0


def entitaet(**mehr: Any) -> dict[str, Any]:
    zustand = {
        "state": "Leichter Regen",
        "temperature": 6,
        "now": {"code": 61, "cloud": 90, "wind_kmh": 18, "gust_kmh": 30, "wind_dir": 225},
    }
    e: dict[str, Any] = {
        "id": "weather.forecast",
        "kind": "weather",
        "name": "Zell",
        "state": zustand,
        "available": True,
        "last_seen": JETZT - 60,
    }
    e.update(mehr)
    return e


def test_gibt_es_kein_wetter_oder_darf_man_es_nicht_sehen_sieht_es_gleich_aus():
    assert haus3dwetter.wetterbild(None, JETZT) == {"vorhanden": False}
    assert haus3dwetter.wetterbild("irgendwas", JETZT) == {"vorhanden": False}  # type: ignore[arg-type]


def test_eine_frische_lage_traegt_satz_alter_und_sonnenhoehe():
    antwort = haus3dwetter.wetterbild(entitaet(), JETZT, 12.34)
    assert antwort["vorhanden"] is True and antwort["grund"] is None
    assert antwort["alter_s"] == 60
    assert antwort["satz"] == "Leichter Regen, 6 °C, leichter Wind aus Südwest"
    assert antwort["sonnenhoehe"] == 12.3
    assert antwort["lage"]["niederschlag"] == "regen" and antwort["lage"]["staerke"] == 1


def test_ohne_sonnenhoehe_fehlt_das_feld():
    assert "sonnenhoehe" not in haus3dwetter.wetterbild(entitaet(), JETZT)
    assert "sonnenhoehe" not in haus3dwetter.wetterbild(entitaet(), JETZT, float("nan"))


def test_schweigt_die_quelle_gibt_es_keine_lage_mit_grund_nicht_erreichbar():
    antwort = haus3dwetter.wetterbild(entitaet(available=False), JETZT)
    assert antwort["vorhanden"] is True and antwort["lage"] is None
    assert antwort["grund"] == "nicht_erreichbar"


def test_ein_wert_ueber_zwei_stunden_zaehlt_nicht_mehr():
    gerade_noch = haus3dwetter.wetterbild(entitaet(last_seen=JETZT - 7200), JETZT)
    assert gerade_noch["lage"] is not None
    zu_alt = haus3dwetter.wetterbild(entitaet(last_seen=JETZT - 7201), JETZT)
    assert zu_alt["lage"] is None and zu_alt["grund"] == "zu_alt"


def test_ein_alter_der_sich_nicht_belegen_laesst_gilt_nicht_als_frisch():
    for last_seen in (None, "gestern", float("nan")):
        antwort = haus3dwetter.wetterbild(entitaet(last_seen=last_seen), JETZT)
        assert antwort["lage"] is None and antwort["grund"] == "zu_alt", last_seen
        assert antwort["alter_s"] is None


def test_eine_uhr_die_zurueckgeht_ergibt_kein_negatives_alter():
    assert haus3dwetter.wetterbild(entitaet(last_seen=JETZT + 500), JETZT)["alter_s"] == 0


def test_fehlt_der_code_oder_ist_er_unbekannt_gibt_es_den_grund_kein_code():
    for jetzt in ({}, {"code": 4}, None):
        antwort = haus3dwetter.wetterbild(entitaet(state={"temperature": 6, "now": jetzt}), JETZT)
        assert antwort["lage"] is None and antwort["grund"] == "kein_code", jetzt


def test_die_antwort_traegt_nie_koordinaten_ortsnamen_oder_kennung():
    e = entitaet(name="Zell LU", state={"temperature": 6, "latitude": 47.1384, "longitude": 7.9205, "now": {"code": 61}})
    text = json.dumps(haus3dwetter.wetterbild(e, JETZT, 10), ensure_ascii=False).lower()
    for verboten in ("47.13", "7.92", "zell", "latitude", "longitude", "weather.forecast", "forecast", "integration"):
        assert verboten not in text.replace("wetterdienst, zell", ""), verboten


def test_wetterbild_aendert_die_entitaet_nicht():
    e = entitaet()
    kopie = json.loads(json.dumps(e))
    haus3dwetter.wetterbild(e, JETZT, 5)
    assert e == kopie


def test_die_raumschranke_der_kinder_gilt_fuer_das_wetter_nicht_aber_gaeste_sehen_es_nie():
    assert haus3dwetter.darf_wetter_sehen(Role.OWNER)
    assert haus3dwetter.darf_wetter_sehen(Role.RESIDENT)
    assert haus3dwetter.darf_wetter_sehen(Role.KID)
    assert not haus3dwetter.darf_wetter_sehen(Role.GUEST)


def test_die_app_zeigt_einem_kind_mit_raumliste_das_wetter_nicht_das_3d_haus_schon():
    """Die Ausnahme im 3D-Haus ist ein Entscheid, keine Angleichung an die App: Dort
    filtert ``may_see`` das raumlose Wetter für ein Kind mit Raumliste weg. Wer die
    Begründung der Ausnahme je wieder mit «wie in der App» schreibt, stolpert hier."""
    from homepilot.core.users import User

    kind = User(name="Noah", role=Role.KID, token="t", rooms=["Flur"])
    assert kind.may_see("probewetter.forecast", "weather", "probewetter", None) is False
    assert haus3dwetter.darf_wetter_sehen(kind.role) is True
    ohne_liste = User(name="Mia", role=Role.KID, token="t2")
    assert ohne_liste.may_see("probewetter.forecast", "weather", "probewetter", None) is True


# ── Die Quelle: Open-Meteo ──────────────────────────────────────────────────


def test_der_block_now_traegt_wolken_und_wind_wenn_die_antwort_sie_hat():
    block = weather.jetzt_block(
        {"weather_code": 63, "cloud_cover": 88.4, "wind_speed_10m": 21.6, "wind_gusts_10m": 40.2, "wind_direction_10m": 231.0}
    )
    assert block == {"code": 63, "cloud": 88, "wind_kmh": 22, "gust_kmh": 40, "wind_dir": 231}


def test_fehlt_ein_feld_fehlt_es_im_block_und_alles_andere_bleibt():
    assert weather.jetzt_block({"weather_code": 3}) == {"code": 3}
    assert weather.jetzt_block({"weather_code": 3, "wind_speed_10m": None, "cloud_cover": "viel"}) == {"code": 3}
    assert weather.jetzt_block({"weather_code": True, "wind_speed_10m": float("nan")}) == {}
    assert weather.jetzt_block(None) == {}


def test_parse_forecast_legt_den_block_now_an_und_behaelt_die_alten_schluessel():
    payload = {
        "current": {"temperature_2m": 6.4, "weather_code": 61, "cloud_cover": 90, "wind_speed_10m": 18, "wind_direction_10m": 225},
        "daily": {"time": ["2026-08-15"], "weather_code": [3], "temperature_2m_max": [9], "temperature_2m_min": [3]},
    }
    state = weather.parse_forecast(payload, datetime(2026, 8, 15, 12, 0))
    assert state["now"] == {"code": 61, "cloud": 90, "wind_kmh": 18, "wind_dir": 225}
    assert state["temperature"] == 6 and state["state"] == "Leichter Regen"
    for schluessel in ("state", "icon", "temperature", "days", "hours"):
        assert schluessel in state, schluessel


def test_eine_antwort_ohne_die_neuen_felder_verhaelt_sich_wie_vorher():
    """Der Stand vor Punkt 785: nur Temperatur und Code. Nichts darf daran fehlen."""
    state = weather.parse_forecast(
        {"current": {"temperature_2m": 32.5, "weather_code": 1}, "daily": {"time": []}}, datetime(2026, 8, 15, 12, 0)
    )
    assert state["now"] == {"code": 1}
    assert state["state"] == "Meist klar" and state["temperature"] == 32
    # Und das Wetterbild zeichnet, was da ist: klare Luft, kein Wind.
    bild = haus3dwetter.lage(state["now"])
    assert bild is not None and bild["wind"]["woher"] is None


# Eine Integration ohne Hub: nur die Registry und die Sitzung sind nachgebaut.


class FalscheAntwort:
    def __init__(self, status: int, payload: dict[str, Any] | None = None, body: str = "") -> None:
        self.status = status
        self.payload = payload or {}
        self.body = body

    async def __aenter__(self) -> FalscheAntwort:
        return self

    async def __aexit__(self, *_: Any) -> None:
        return None

    def raise_for_status(self) -> None:
        if self.status >= 400:
            raise aiohttp.ClientResponseError(SimpleNamespace(real_url="https://wetter.example/"), (), status=self.status, message="Fehler")  # type: ignore[arg-type]

    async def json(self) -> dict[str, Any]:
        return self.payload

    async def text(self) -> str:
        return self.body


class FalscheSitzung:
    """Antwortet der Reihe nach; hält fest, was angefragt wurde."""

    def __init__(self, *antworten: FalscheAntwort | Exception) -> None:
        self.antworten = list(antworten)
        self.felder: list[str] = []

    def get(self, _url: str, params: dict[str, Any]) -> FalscheAntwort:
        self.felder.append(params["current"])
        antwort = self.antworten.pop(0)
        if isinstance(antwort, Exception):
            raise antwort
        return antwort


def integration(sitzung: FalscheSitzung):
    aufrufe: list[tuple[dict[str, Any], bool]] = []

    async def update_state(_id: str, state: dict[str, Any], available: bool = True) -> None:
        aufrufe.append((state, available))

    hub = SimpleNamespace(registry=SimpleNamespace(update_state=update_state))
    weg = weather.WeatherIntegration(hub, {})  # type: ignore[arg-type]
    weg._lat, weg._lon = 0.0, 0.0
    weg._erweitert = True
    weg._session = sitzung  # type: ignore[assignment]
    return weg, aufrufe


GUTE_ANTWORT = {"current": {"temperature_2m": 8, "weather_code": 61}, "daily": {"time": []}}


def test_die_abfrage_nennt_zuerst_die_erweiterten_felder():
    sitzung = FalscheSitzung(FalscheAntwort(200, {**GUTE_ANTWORT, "current": {**GUTE_ANTWORT["current"], "wind_speed_10m": 12}}))
    weg, aufrufe = integration(sitzung)
    asyncio.run(weg._refresh())
    assert sitzung.felder == [weather.CURRENT_ERWEITERT]
    assert aufrufe[0][1] is True and aufrufe[0][0]["now"]["wind_kmh"] == 12


def test_lehnt_der_dienst_die_neuen_felder_ab_fragt_der_hub_mit_dem_grundstock_nach():
    """Ein falscher Feldname darf die Wetterkarte, die Regenvorwarnung und das
    Giessen nicht mitreissen: 400 → zweite Anfrage ohne die neuen Felder."""
    sitzung = FalscheSitzung(FalscheAntwort(400), FalscheAntwort(200, GUTE_ANTWORT))
    weg, aufrufe = integration(sitzung)
    asyncio.run(weg._refresh())
    assert sitzung.felder == [weather.CURRENT_ERWEITERT, weather.CURRENT_GRUNDSTOCK]
    assert len(aufrufe) == 1 and aufrufe[0][1] is True
    assert aufrufe[0][0]["temperature"] == 8 and aufrufe[0][0]["now"] == {"code": 61}
    assert weg._erweitert is False


def test_der_grundstock_der_abfrage_ist_temperatur_und_code_wie_seit_je():
    """Wetterkarte, Vorwarnung, Giess-Erinnerung und Winterlage hängen an genau diesen
    zwei Feldern: Fiele ``weather_code`` aus dem Grundstock, verlöre die Rückfallanfrage
    nach einem 400 den Code - und mit ihm das ganze Wetter. Der Test vergleicht gegen den
    Wortlaut, nicht gegen die Konstante."""
    assert weather.CURRENT_GRUNDSTOCK == "temperature_2m,weather_code"
    assert weather.CURRENT_ERWEITERT.startswith("temperature_2m,weather_code,")
    assert {"cloud_cover", "wind_speed_10m", "wind_gusts_10m", "wind_direction_10m"} <= set(weather.CURRENT_ERWEITERT.split(","))


def test_nach_einer_ablehnung_bleibt_es_beim_grundstock_ohne_erneutes_probieren():
    sitzung = FalscheSitzung(FalscheAntwort(400), FalscheAntwort(200, GUTE_ANTWORT), FalscheAntwort(200, GUTE_ANTWORT))
    weg, _ = integration(sitzung)
    asyncio.run(weg._refresh())
    asyncio.run(weg._refresh())
    assert sitzung.felder[-1] == weather.CURRENT_GRUNDSTOCK and len(sitzung.felder) == 3


def test_die_warnzeile_nennt_den_abgelehnten_feldnamen_aus_dem_koerper_der_antwort(caplog):
    """Die Doku verlangt, am ersten Lauf im Haus im Log nachzusehen: Der Reason-Satz von
    aiohttp («Bad Request») nennt das Feld nicht, erst der Körper tut es."""
    koerper = '{"error":true,"reason":"Cannot initialize WeatherVariable from invalid String value cloud_coverx for key current"}'
    sitzung = FalscheSitzung(FalscheAntwort(400, body=koerper), FalscheAntwort(200, GUTE_ANTWORT))
    weg, _ = integration(sitzung)
    with caplog.at_level("WARNING"):
        asyncio.run(weg._refresh())
    zeilen = [r.getMessage() for r in caplog.records if "lehnt" in r.getMessage()]
    assert len(zeilen) == 1
    assert "invalid String value cloud_coverx" in zeilen[0]
    assert "reason" not in zeilen[0] and "{" not in zeilen[0]  # der Satz, nicht das JSON


def test_der_ablehnungsgrund_ist_der_reason_satz_gekuerzt_und_nie_ein_fehler():
    assert weather.ablehnungsgrund('{"error":true,"reason":"Feld  x\\nunbekannt"}') == "Feld x unbekannt"
    assert weather.ablehnungsgrund("  Bad\n  Request  ") == "Bad Request"
    assert weather.ablehnungsgrund("") == "" and weather.ablehnungsgrund("{kaputt") == "{kaputt"
    assert weather.ablehnungsgrund('{"reason": 5}') == '{"reason": 5}'
    assert len(weather.ablehnungsgrund("x" * 5000)) == weather.ABLEHNUNG_MAX


def test_ein_400_ohne_lesbaren_koerper_gibt_die_alte_zeile_und_die_rueckfallanfrage_laeuft_trotzdem():
    sitzung = FalscheSitzung(FalscheAntwort(400), FalscheAntwort(200, GUTE_ANTWORT))
    weg, aufrufe = integration(sitzung)
    asyncio.run(weg._refresh())
    assert aufrufe[0][1] is True and weg._erweitert is False


def test_ein_ablehnungsgrund_wird_nur_bei_400_gelesen():
    """Bei einem 500er steht im Körper eine Fehlerseite - die gehört nicht ins Log."""
    antwort = FalscheAntwort(500, body="<html>Interner Fehler</html>")
    sitzung = FalscheSitzung(antwort)
    weg, _ = integration(sitzung)
    gelesen: list[bool] = []

    async def text() -> str:
        gelesen.append(True)
        return antwort.body

    antwort.text = text  # type: ignore[method-assign]
    asyncio.run(weg._refresh())
    assert gelesen == []


def test_ein_400_auch_beim_grundstock_macht_die_entitaet_nicht_erreichbar():
    sitzung = FalscheSitzung(FalscheAntwort(400), FalscheAntwort(400))
    weg, aufrufe = integration(sitzung)
    asyncio.run(weg._refresh())
    assert aufrufe == [({}, False)]
    assert weg._erweitert is True  # nicht den Felder die Schuld geben, wenn auch das Alte scheitert


def test_ein_500er_oder_ein_netzfehler_loest_keine_rueckfallanfrage_aus():
    for fehler in (FalscheAntwort(503), OSError("kein Netz")):
        sitzung = FalscheSitzung(fehler)
        weg, aufrufe = integration(sitzung)
        asyncio.run(weg._refresh())
        assert len(sitzung.felder) == 1
        assert aufrufe == [({}, False)]
        assert weg._erweitert is True


# ── Die Route ───────────────────────────────────────────────────────────────


@pytest.fixture
def haus(tmp_path):
    with laufend(tmp_path) as paar:
        yield paar


def wetter_setzen(hub, client, jetzt: dict[str, Any] | None = None, temperatur: float = 6.0, alt_s: float = 0.0, erreichbar: bool = True):
    """Eine Wetter-Entität wie die der Integration, aber mit festen Werten."""
    eintrag = Entity(
        id="weather.forecast",
        kind=EntityKind.WEATHER,
        name="Wetter",
        integration="weather",
        state={},
        available=False,
    )
    client.portal.call(hub.registry.add, eintrag)
    zustand = {"state": "Leichter Regen", "temperature": temperatur, "days": [], "now": jetzt if jetzt is not None else {"code": 61, "cloud": 90, "wind_kmh": 18, "wind_dir": 225}}
    client.portal.call(lambda: hub.registry.update_state("weather.forecast", zustand, available=erreichbar))
    hub.registry.get("weather.forecast").last_seen = time.time() - alt_s


def holen(client, token: str = BESITZER):
    return client.get("/api/haus3d/wetter", headers=auth(token))


def test_ohne_wetter_im_haus_antwortet_die_route_mit_vorhanden_falsch(haus):
    _, client = haus
    antwort = holen(client)
    assert antwort.status_code == 200
    assert antwort.json() == {"vorhanden": False, "geteilt": False}


def test_bei_zwei_wetter_entitaeten_antwortet_die_route_mit_der_nach_kennung_ersten(haus):
    """Die Auswahl ist festgelegt, nicht Zufall der Ablage: Zwei Wetterdienste dürfen das Haus
    nicht von einem Lauf zum anderen zwischen zwei Lagen springen lassen."""
    hub, client = haus
    for kennung, name, zustand in (
        ("weather.zweiter", "Zweiter", {"state": "Klar", "temperature": 20.0, "days": [], "now": {"code": 0, "cloud": 5, "wind_kmh": 5, "wind_dir": 0}}),
        ("weather.erster", "Erster", {"state": "Leichter Regen", "temperature": 6.0, "days": [], "now": {"code": 61, "cloud": 90, "wind_kmh": 18, "wind_dir": 225}}),
    ):
        eintrag = Entity(id=kennung, kind=EntityKind.WEATHER, name=name, integration="weather", state={}, available=False)
        client.portal.call(hub.registry.add, eintrag)
        client.portal.call(lambda k=kennung, z=zustand: hub.registry.update_state(k, z, available=True))
    daten = holen(client).json()
    assert daten["lage"]["niederschlag"] == "regen"


@pytest.mark.parametrize("token", [BESITZER, BEWOHNER, KIND, KIND_ZIMMER, PROBE])
def test_jeder_der_ins_haus_darf_sieht_das_wetter_auch_ein_kind_mit_raumschranke(haus, token):
    hub, client = haus
    wetter_setzen(hub, client)
    antwort = holen(client, token)
    assert antwort.status_code == 200
    daten = antwort.json()
    assert daten["vorhanden"] is True and daten["grund"] is None
    assert daten["lage"]["niederschlag"] == "regen"
    assert daten["satz"] == "Leichter Regen, 6 °C, leichter Wind aus Südwest"
    assert isinstance(daten["sonnenhoehe"], float)


def test_ein_gast_bleibt_draussen(haus):
    hub, client = haus
    wetter_setzen(hub, client)
    assert holen(client, GAST).status_code == 403


def test_ohne_anmeldung_oder_mit_token_in_der_adresse_gibt_es_nichts(haus):
    hub, client = haus
    wetter_setzen(hub, client)
    assert client.get("/api/haus3d/wetter").status_code == 401
    assert client.get(f"/api/haus3d/wetter?token={BESITZER}").status_code == 401


def test_die_antwort_darf_nicht_zwischengespeichert_werden(haus):
    hub, client = haus
    wetter_setzen(hub, client)
    assert holen(client).headers["cache-control"] == "no-store"


def test_die_ausnahme_fuer_das_wetter_oeffnet_der_raumschranke_nichts_anderes(haus):
    """Ein Kind mit Raumliste sieht das Wetter - aber weiterhin nicht das Wohnzimmer
    und weder Schloss noch Wetter-Entität in ``stand`` (das Wetter bleibt aus dem Haus)."""
    hub, client = haus
    wetter_setzen(hub, client)
    stand = client.get("/api/haus3d/stand", headers=auth(KIND_ZIMMER)).json()
    assert "light.demo_light_livingroom" not in stand["states"]
    assert not [k for k in stand["states"] if k.startswith(("weather.", "lock."))]
    assert holen(client, KIND_ZIMMER).status_code == 200


def test_das_wetter_bleibt_aus_dem_stand_auch_fuer_den_besitzer(haus):
    """Es gibt keinen Weg, das Wetter im 3D-Haus als Gerät zu bedienen, und NeonPlans
    gesperrte Wetteranzeige springt davon nicht an: Es steht nicht im Stand."""
    hub, client = haus
    wetter_setzen(hub, client)
    antwort = client.get("/api/haus3d/stand", headers=auth(BESITZER))
    assert antwort.status_code == 200
    assert not [k for k in antwort.json()["states"] if k.startswith("weather.")]
    assert "weather" not in haus3d.ARTEN


def test_die_wetterroute_schaltet_nichts_und_nimmt_nur_get(haus):
    hub, client = haus
    wetter_setzen(hub, client)
    for methode in ("post", "put", "delete", "patch"):
        assert getattr(client, methode)("/api/haus3d/wetter", headers=auth(BESITZER)).status_code == 405


def test_die_antwort_der_route_hat_weder_ort_noch_koordinaten_noch_kennung(haus):
    hub, client = haus
    wetter_setzen(hub, client)
    text = holen(client).text.lower()
    for verboten in ("latitude", "longitude", "weather.forecast", "47.1", "7.92", "integration"):
        assert verboten not in text, verboten


@pytest.mark.parametrize(
    ("einstellung", "grund"),
    [
        ({"erreichbar": False}, "nicht_erreichbar"),
        ({"alt_s": 7201}, "zu_alt"),
        ({"jetzt": {}}, "kein_code"),
    ],
)
def test_ohne_gueltiges_wetter_sagt_die_route_warum_und_zeichnet_nichts(haus, einstellung, grund):
    hub, client = haus
    wetter_setzen(hub, client, **einstellung)
    daten = holen(client).json()
    assert daten["vorhanden"] is True and daten["lage"] is None and daten["grund"] == grund


def test_die_antwort_traegt_die_sonnenhoehe_in_grad_ohne_koordinaten(haus):
    hub, client = haus
    wetter_setzen(hub, client)
    hoehe = holen(client).json()["sonnenhoehe"]
    assert isinstance(hoehe, float) and -90 <= hoehe <= 90


def test_geteilte_wandtablets_werden_der_seite_gemeldet(tmp_path):
    from .test_haus3d_api import USERS

    nutzer = [*USERS, {"name": "Flur", "role": "bewohner", "token": "t-flur", "shared": True}]
    with laufend(tmp_path, users=nutzer) as (hub, client):
        wetter_setzen(hub, client)
        assert holen(client, "t-flur").json()["geteilt"] is True
        assert holen(client, BESITZER).json()["geteilt"] is False


def test_die_route_gibt_nie_401_403_oder_429_als_anwendungsfehler(haus):
    """Die Brücke deutet diese hausweit als «Zutritt verloren» oder «gebremst»."""
    hub, client = haus
    for einstellung in ({}, {"erreichbar": False}, {"alt_s": 9999}, {"jetzt": {}}):
        wetter_setzen(hub, client, **einstellung)
        assert holen(client).status_code == 200
