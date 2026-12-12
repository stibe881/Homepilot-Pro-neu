"""Der Zwischenspeicher für die Mitglieder der Gruppen (Punkt 789): nie in der Anfrage, nie doppelt, nie dauernd."""

from __future__ import annotations

import asyncio

import pytest

from homepilot.core import haus3dklangdienst as dienst
from homepilot.core.haus3dklangdienst import Gruppenstand


class Uhr:
    def __init__(self) -> None:
        self.jetzt = 1000.0

    def __call__(self) -> float:
        return self.jetzt


def gebaut(antwort=None, dauer=0.0, fehler=None):
    aufrufe: list[str] = []

    async def leser(gruppe: str) -> list[str]:
        aufrufe.append(gruppe)
        if dauer:
            await asyncio.sleep(dauer)
        if fehler:
            raise fehler
        return list(antwort if antwort is not None else ["a", "b"])

    stand = Gruppenstand(None, leser)
    uhr = Uhr()
    stand.uhr = uhr
    return stand, uhr, aufrufe


async def fertig(stand: Gruppenstand) -> None:
    while stand._laeuft:
        await asyncio.sleep(0)


def test_vor_der_ersten_abfrage_ist_der_stand_unbekannt_und_ohne_mitglieder():
    stand, _u, _a = gebaut()
    assert stand.mitglieder("g") == ([], "unbekannt") and stand.alle() == {}


@pytest.mark.asyncio
async def test_anfordern_wartet_nie_und_liest_erst_im_hintergrund():
    stand, _u, aufrufe = gebaut(dauer=0.05)
    assert stand.anfordern("g", True) is True
    assert stand.mitglieder("g") == ([], "unbekannt") and aufrufe == []
    await fertig(stand)
    assert stand.mitglieder("g") == (["a", "b"], "gelesen") and aufrufe == ["g"]


@pytest.mark.asyncio
async def test_eine_laufende_abfrage_wird_nicht_ein_zweites_mal_gestartet():
    stand, _u, aufrufe = gebaut(dauer=0.05)
    assert [stand.anfordern("g", True) for _ in range(5)] == [True, False, False, False, False]
    await fertig(stand)
    assert aufrufe == ["g"]


@pytest.mark.asyncio
async def test_eine_stille_gruppe_wird_nicht_gefragt():
    stand, _u, aufrufe = gebaut()
    assert stand.anfordern("g", False) is False
    await asyncio.sleep(0.01)
    assert aufrufe == []


@pytest.mark.asyncio
async def test_ein_gelesener_stand_gilt_zehn_minuten_dann_wird_erneuert():
    stand, uhr, aufrufe = gebaut()
    stand.anfordern("g", True)
    await fertig(stand)
    uhr.jetzt += dienst.ERNEUERN_S - 1
    assert stand.anfordern("g", True) is False
    uhr.jetzt += 2
    assert stand.anfordern("g", True) is True
    await fertig(stand)
    assert aufrufe == ["g", "g"]


@pytest.mark.asyncio
async def test_ein_alter_stand_bleibt_stehen_wenn_die_gruppe_nicht_mehr_spielt():
    stand, uhr, aufrufe = gebaut()
    stand.anfordern("g", True)
    await fertig(stand)
    uhr.jetzt += 10 * dienst.ERNEUERN_S
    assert stand.anfordern("g", False) is False
    assert stand.mitglieder("g")[1] == "gelesen" and len(aufrufe) == 1


@pytest.mark.asyncio
async def test_eine_leere_antwort_gilt_als_ungelesen_und_wird_nach_zwei_minuten_wiederholt_nicht_nach_zehn():
    """``gruppen_mitglieder`` gibt bei einem Fehler eine leere Liste statt eines Fehlers."""
    stand, uhr, aufrufe = gebaut(antwort=[])
    stand.anfordern("g", True)
    await fertig(stand)
    assert stand.mitglieder("g") == ([], "unbekannt")
    uhr.jetzt += dienst.FEHLER_PAUSE_S - 1
    assert stand.anfordern("g", True) is False
    uhr.jetzt += 2
    assert stand.anfordern("g", True) is True
    await fertig(stand)
    assert len(aufrufe) == 2


@pytest.mark.asyncio
async def test_ein_fehler_der_abfrage_bleibt_in_der_abfrage_und_der_dienst_geht_weiter():
    stand, uhr, _a = gebaut(fehler=RuntimeError("Box schweigt"))
    stand.anfordern("g", True)
    await fertig(stand)
    assert stand.mitglieder("g") == ([], "unbekannt")
    uhr.jetzt += dienst.FEHLER_PAUSE_S + 1
    assert stand.anfordern("g", True) is True
    await fertig(stand)


@pytest.mark.asyncio
async def test_eine_abfrage_die_haengt_wird_nach_der_frist_abgebrochen(monkeypatch):
    monkeypatch.setattr(dienst, "FRIST_S", 0.05)
    stand, _u, _a = gebaut(dauer=5)
    stand.anfordern("g", True)
    await asyncio.wait_for(fertig(stand), 1)
    assert stand.mitglieder("g")[1] == "unbekannt"


@pytest.mark.asyncio
async def test_hoechstens_zwei_gruppen_fragen_zugleich():
    laeuft = 0
    spitze = 0

    async def leser(_g: str) -> list[str]:
        nonlocal laeuft, spitze
        laeuft += 1
        spitze = max(spitze, laeuft)
        await asyncio.sleep(0.03)
        laeuft -= 1
        return ["x"]

    stand = Gruppenstand(None, leser)
    for nr in range(5):
        stand.anfordern(f"g{nr}", True)
    await fertig(stand)
    assert spitze == dienst.GLEICHZEITIG and len(stand.alle()) == 5


@pytest.mark.asyncio
async def test_stop_bricht_offene_abfragen_ab_und_wartet_nicht_auf_die_box():
    stand, _u, _a = gebaut(dauer=30)
    stand.anfordern("g", True)
    await asyncio.sleep(0)
    await asyncio.wait_for(stand.stop(), 1)
    assert stand._laeuft == {}


def test_ausserhalb_einer_schleife_geschieht_nichts_und_nichts_stuerzt():
    stand, _u, aufrufe = gebaut()
    assert stand.anfordern("g", True) is False and aufrufe == []


@pytest.mark.asyncio
async def test_ohne_hub_und_ohne_leser_ist_die_antwort_leer_und_die_gruppe_ungelesen():
    stand = Gruppenstand()
    stand.anfordern("g", True)
    await fertig(stand)
    assert stand.mitglieder("g") == ([], "unbekannt")


@pytest.mark.asyncio
async def test_der_hub_weg_fragt_die_integration_der_gruppe_und_gibt_kennungen_des_hubs():
    class Integration:
        async def gruppen_mitglieder(self, entity_id):
            return [{"entity_id": "cast.a", "name": "A"}, {"name": "ohne"}, "kaputt"]

    class Entity:
        integration = "cast"

    class Hub:
        class registry:  # noqa: N801
            @staticmethod
            def get(_k):
                return Entity()

        class integrations:  # noqa: N801
            @staticmethod
            def get(_n):
                return Integration()

    stand = Gruppenstand(Hub())  # type: ignore[arg-type]
    stand.anfordern("cast.g", True)
    await fertig(stand)
    assert stand.mitglieder("cast.g") == (["cast.a"], "gelesen")


@pytest.mark.asyncio
async def test_die_zwei_minuten_nach_einem_fehler_sind_wirklich_zwei_und_nicht_null():
    """Wie bei den zehn Minuten: Die Tests oben rechnen mit ``FEHLER_PAUSE_S`` selbst. Mit 0 fragte jeder Abruf einer Box, die
    schweigt, sofort wieder - und der Hub hielte eine Cast-Gruppe im Dauerfeuer."""
    assert dienst.FEHLER_PAUSE_S == 120.0
    stand, uhr, aufrufe = gebaut(antwort=[])
    stand.anfordern("g", True)
    await fertig(stand)
    uhr.jetzt += 119
    assert stand.anfordern("g", True) is False
    uhr.jetzt += 2
    assert stand.anfordern("g", True) is True
    await fertig(stand)
    assert len(aufrufe) == 2


@pytest.mark.asyncio
async def test_die_zehn_minuten_sind_wirklich_zehn_und_nicht_eine_zahl_aus_dem_modul():
    """Die anderen Tests rechnen mit ``ERNEUERN_S`` selbst und merkten nicht, wenn der Wert schrumpft."""
    assert dienst.ERNEUERN_S == 600.0
    stand, uhr, aufrufe = gebaut()
    stand.anfordern("g", True)
    await fertig(stand)
    uhr.jetzt += 599
    assert stand.anfordern("g", True) is False
    uhr.jetzt += 2
    assert stand.anfordern("g", True) is True
    await fertig(stand)
    assert len(aufrufe) == 2


@pytest.mark.asyncio
async def test_eine_langsame_erneuerung_wird_nicht_von_einer_zweiten_abgeloest():
    """Bei einem alten Stand ist die Zeit längst um; nur der Vermerk «läuft» hält die zweite Verbindung zurück."""
    tor = asyncio.Event()
    aufrufe: list[str] = []

    async def leser(gruppe: str) -> list[str]:
        aufrufe.append(gruppe)
        if len(aufrufe) > 1:
            await tor.wait()
        return ["a"]

    stand = Gruppenstand(None, leser)
    uhr = Uhr()
    stand.uhr = uhr
    stand.anfordern("g", True)
    await fertig(stand)
    uhr.jetzt += 2 * dienst.ERNEUERN_S
    assert stand.anfordern("g", True) is True
    await asyncio.sleep(0)
    uhr.jetzt += 5 * dienst.ERNEUERN_S
    assert [stand.anfordern("g", True) for _ in range(3)] == [False, False, False]
    tor.set()
    await fertig(stand)
    assert aufrufe == ["g", "g"]
