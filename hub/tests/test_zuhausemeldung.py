"""Nachrichten aus Abläufen, die nur zuhause gelten (Punkt 796).

Der Fall aus dem Haus: «Waschmaschine ist fertig» und «Geschirrspüler ist
fertig» kamen auch aufs Telefon dessen, der unterwegs war. Der Schalter
«Nur zuhause» hält sie zurück - und liefert sie nach, wenn die Person
heimkommt und die Maschine noch immer fertig ist.

Geprüft wird beides, denn nur zusammen ergeben sie den Sinn: dass
unterwegs nichts brummt, und dass beim Heimkommen nichts verloren ist.
"""

from __future__ import annotations

import pytest

from homepilot.core import zuhausemeldung as zm
from homepilot.core.config import ApiConfig, HubConfig
from homepilot.core.entity import Entity, EntityKind
from homepilot.core.hub import Hub

# ── Rein ──────────────────────────────────────────────────────────────────


def test_nur_wer_ausdruecklich_weg_ist_wartet():
    tokens = ["a", "b", "c", "d"]
    wem = {"a": "Stefan", "b": "Livia", "c": "Bine", "d": "Gast"}
    zustaende = {"Stefan": "away", "Livia": "home", "Bine": "unknown"}

    sofort, wartende = zm.trennen(tokens, wem, zustaende)

    # Livia ist da, Bine unbekannt (ihr Telefon schweigt), Gast hat keine
    # Ortung - alle bekommen sofort. Eine Meldung darf nicht an der
    # Ortung scheitern.
    assert wartende == ["Stefan"]
    assert sofort == ["b", "c", "d"]


def test_ein_benannter_ort_zaehlt_als_weg():
    _, wartende = zm.trennen(["a"], {"a": "Stefan"}, {"Stefan": "schule"})
    assert wartende == ["Stefan"]


def test_ohne_ortung_geht_alles_sofort_raus():
    sofort, wartende = zm.trennen(["a", "b"], {"a": "Stefan", "b": "Livia"}, None)
    assert (sofort, wartende) == (["a", "b"], [])
    sofort, wartende = zm.trennen(["a"], {"a": "Stefan"}, {})
    assert (sofort, wartende) == (["a"], [])


def test_wer_zwei_telefone_hat_wartet_mit_beiden_und_wird_einmal_genannt():
    sofort, wartende = zm.trennen(
        ["iphone", "ipad"], {"iphone": "Stefan", "ipad": "Stefan"}, {"Stefan": "away"}
    )
    assert sofort == []
    assert wartende == ["Stefan"]


def _eintrag(**extra):
    return {
        "user": "Stefan",
        "automation": "waschmaschine",
        "ausloeser": "demo.waschmaschine",
        "stand": "idle",
        "title": "Waschmaschine ist fertig",
        "body": "Die Wäsche ist parat",
        **extra,
    }


def test_dieselbe_meldung_steht_nur_einmal_da():
    # Lief die Maschine nachmittags zweimal durch, genügt beim Heimkommen
    # eine Nachricht - die neuere.
    rows = zm.vormerken([], _eintrag(body="erste"), 1000.0)
    rows = zm.vormerken(rows, _eintrag(body="zweite"), 2000.0)
    assert [row["body"] for row in rows] == ["zweite"]


def test_verschiedene_geraete_stehen_nebeneinander():
    rows = zm.vormerken([], _eintrag(), 1000.0)
    rows = zm.vormerken(rows, _eintrag(automation="geschirrspueler"), 1001.0)
    assert {row["automation"] for row in rows} == {"waschmaschine", "geschirrspueler"}


def test_abgelaufenes_wird_beim_vormerken_weggeraeumt():
    rows = zm.vormerken([], _eintrag(automation="alt"), 0.0)
    rows = zm.vormerken(rows, _eintrag(), zm.GUELTIG_SEKUNDEN + 1)
    assert [row["automation"] for row in rows] == ["waschmaschine"]


def test_die_ablage_waechst_nicht_ins_unendliche():
    rows: list = []
    for nummer in range(zm.HOECHSTENS + 20):
        rows = zm.vormerken(rows, _eintrag(ausloeser=f"demo.{nummer}"), 1000.0 + nummer)
    assert len(rows) == zm.HOECHSTENS
    # Die ältesten fallen heraus, nicht die neuesten.
    assert rows[-1]["ausloeser"] == f"demo.{zm.HOECHSTENS + 19}"


def test_der_zustand_des_ausloesers_wird_mitgeschrieben():
    gerat = Entity(
        id="demo.waschmaschine",
        kind=EntityKind.APPLIANCE,
        name="Waschmaschine",
        integration="demo",
        state={"state": "idle"},
        commands=[],
    )
    assert zm.stand_von(gerat) == "idle"
    # Ohne Gerät (Zeitauslöser) gibt es nichts zu vergleichen.
    assert zm.stand_von(None) is None


def test_eine_meldung_gilt_noch_solange_der_ausloeser_gleich_dasteht():
    row = {**_eintrag(), "seit": 1000.0}
    assert zm.noch_aktuell(row, 2000.0, ablauf_aktiv=True, stand_jetzt="idle")


def test_laeuft_die_maschine_wieder_ist_fertig_ueberholt():
    row = {**_eintrag(), "seit": 1000.0}
    assert not zm.noch_aktuell(row, 2000.0, ablauf_aktiv=True, stand_jetzt="running")


def test_ein_verschwundener_ausloeser_ist_ueberholt():
    row = {**_eintrag(), "seit": 1000.0}
    assert not zm.noch_aktuell(row, 2000.0, ablauf_aktiv=True, stand_jetzt=None)


def test_ein_abgeschalteter_ablauf_meldet_nichts_mehr_nach():
    row = {**_eintrag(), "seit": 1000.0}
    assert not zm.noch_aktuell(row, 2000.0, ablauf_aktiv=False, stand_jetzt="idle")


def test_nach_zwoelf_stunden_ist_es_zu_spaet():
    row = {**_eintrag(), "seit": 1000.0}
    spaet = 1000.0 + zm.GUELTIG_SEKUNDEN
    assert not zm.noch_aktuell(row, spaet, ablauf_aktiv=True, stand_jetzt="idle")


def test_ohne_auslosergeraet_zaehlt_nur_das_alter():
    # Ein Zeitauslöser hat keinen Zustand zum Vergleichen.
    row = {**_eintrag(stand=None, ausloeser=None), "seit": 1000.0}
    assert zm.noch_aktuell(row, 2000.0, ablauf_aktiv=True, stand_jetzt=None)


def test_eine_zeile_ohne_zeitpunkt_gilt_als_abgelaufen():
    # Lieber verlieren als nach Jahren noch ausliefern.
    assert zm.abgelaufen({"user": "Stefan"}, 1000.0)
    assert zm.abgelaufen({"seit": "gestern"}, 1000.0)


def test_beim_heimkommen_geht_raus_was_noch_gilt_und_der_rest_bleibt():
    rows = [
        {**_eintrag(user="Stefan"), "seit": 1000.0},
        {**_eintrag(user="Livia"), "seit": 1000.0},
        {**_eintrag(user="Bine"), "seit": 1000.0},
    ]
    zustaende = {"Stefan": "home", "Livia": "away", "Bine": "unknown"}

    senden, behalten = zm.abfertigen(rows, zustaende, 2000.0, lambda row: True)

    assert [row["user"] for row in senden] == ["Stefan"]
    # Livia ist noch unterwegs, Bines Telefon schweigt - beide warten weiter.
    assert [row["user"] for row in behalten] == ["Livia", "Bine"]


def test_wer_heimkommt_und_dessen_meldung_ueberholt_ist_verliert_sie_still():
    rows = [{**_eintrag(user="Stefan"), "seit": 1000.0}]
    senden, behalten = zm.abfertigen(rows, {"Stefan": "home"}, 2000.0, lambda row: False)
    assert senden == [] and behalten == []


def test_abgelaufenes_geht_weder_raus_noch_bleibt_es():
    rows = [{**_eintrag(user="Stefan"), "seit": 0.0}]
    senden, behalten = zm.abfertigen(
        rows, {"Stefan": "home"}, zm.GUELTIG_SEKUNDEN + 1, lambda row: True
    )
    assert senden == [] and behalten == []


# ── Im Hub: vom Auslösen bis zum Heimkommen ───────────────────────────────


def waschmaschine(zustand: str = "idle") -> Entity:
    return Entity(
        id="demo.waschmaschine",
        kind=EntityKind.APPLIANCE,
        name="Waschmaschine",
        integration="demo",
        state={"state": zustand},
        commands=[],
        room="Waschküche",
    )


class Haus:
    """Ein Hub mit zwei Telefonen und einer Ortung, die sich umstellen lässt."""

    def __init__(self, hub: Hub) -> None:
        self.hub = hub
        self.zustaende = {"Stefan": "away", "Livia": "home"}
        self.gesendet: list[dict] = []
        hub.push.zustaende = lambda: dict(self.zustaende)

        async def merken(tokens, title, body, data=None, image=None, category=None, **_):
            self.gesendet.append({"tokens": list(tokens), "title": title, "data": data})
            return 1

        hub.push.send = merken  # type: ignore[method-assign]
        hub.push.register("ExponentPushToken[stefan]", "Stefan")
        hub.push.register("ExponentPushToken[livia]", "Livia")

    def wer_bekam(self) -> list[str]:
        namen = {"ExponentPushToken[stefan]": "Stefan", "ExponentPushToken[livia]": "Livia"}
        return sorted(namen[t] for eintrag in self.gesendet for t in eintrag["tokens"])


AKTION = {
    "type": "notify",
    "to": "all",
    "title": "Waschmaschine ist fertig",
    "body": "Die Wäsche ist parat für den Tumbler.",
    "home_only": True,
}


async def neuer_hub() -> Hub:
    hub = Hub(
        HubConfig(
            api=ApiConfig(),
            integrations=[{"integration": "demo"}],
            # Ohne Benutzer löst ``recipients`` kein Telefon auf.
            users=[
                {"name": "Stefan", "role": "besitzer", "token": "t-stefan"},
                {"name": "Livia", "role": "bewohner", "token": "t-livia"},
            ],
        )
    )
    await hub.start()
    await hub.registry.add(waschmaschine())
    return hub


def ablauf(hub: Hub):
    # Ein echter Ablauf in der Liste, damit «gibt es ihn noch?» stimmt.
    ablauf = type(
        "A", (), {"id": "waschmaschine", "alias": "Waschmaschine", "enabled": True}
    )()
    hub.automations.automations.append(ablauf)
    return ablauf


@pytest.mark.asyncio
async def test_unterwegs_wird_nichts_geschickt_und_beim_heimkommen_schon():
    hub = await neuer_hub()
    try:
        haus = Haus(hub)
        automation = ablauf(hub)

        await hub.automations._notify(automation, dict(AKTION), "demo.waschmaschine")

        # Livia ist da und bekommt es sofort, Stefan nicht.
        assert haus.wer_bekam() == ["Livia"]

        # Stefan ist noch weg: ein Durchgang ändert nichts.
        assert await hub.zuhausewache.tick() == 0
        assert haus.wer_bekam() == ["Livia"]

        # Er kommt heim - und die Maschine steht noch auf «fertig».
        haus.zustaende["Stefan"] = "home"
        assert await hub.zuhausewache.tick() == 1
        assert haus.wer_bekam() == ["Livia", "Stefan"]
        # Die Nachricht ist dieselbe, mit demselben Ziel.
        nachgeliefert = haus.gesendet[-1]
        assert nachgeliefert["title"] == "Waschmaschine ist fertig"
        assert nachgeliefert["data"]["automation_id"] == "waschmaschine"

        # Und nur einmal: Der nächste Durchgang findet nichts mehr.
        assert await hub.zuhausewache.tick() == 0
        assert hub.data.get(zm.STORE_KEY) == []
    finally:
        await hub.stop()


@pytest.mark.asyncio
async def test_ist_die_maschine_inzwischen_wieder_gestartet_kommt_nichts():
    hub = await neuer_hub()
    try:
        haus = Haus(hub)
        automation = ablauf(hub)
        await hub.automations._notify(automation, dict(AKTION), "demo.waschmaschine")
        assert haus.wer_bekam() == ["Livia"]

        # Jemand hat ausgeräumt und eine neue Ladung gestartet.
        await hub.registry.update_state("demo.waschmaschine", {"state": "running"})

        haus.zustaende["Stefan"] = "home"
        assert await hub.zuhausewache.tick() == 0
        assert haus.wer_bekam() == ["Livia"]
        # Und die überholte Meldung ist weg, nicht nur aufgeschoben.
        assert hub.data.get(zm.STORE_KEY) == []
    finally:
        await hub.stop()


@pytest.mark.asyncio
async def test_ohne_schalter_bleibt_alles_wie_bisher():
    hub = await neuer_hub()
    try:
        haus = Haus(hub)
        automation = ablauf(hub)
        aktion = {k: v for k, v in AKTION.items() if k != "home_only"}

        await hub.automations._notify(automation, aktion, "demo.waschmaschine")

        # Auch Stefan, der weg ist: Der Schalter ist bewusst eine Wahl.
        assert haus.wer_bekam() == ["Livia", "Stefan"]
        assert hub.data.get(zm.STORE_KEY) == []
    finally:
        await hub.stop()


@pytest.mark.asyncio
async def test_ist_niemand_weg_geht_es_sofort_und_nichts_wird_vorgemerkt():
    hub = await neuer_hub()
    try:
        haus = Haus(hub)
        haus.zustaende["Stefan"] = "home"
        automation = ablauf(hub)

        await hub.automations._notify(automation, dict(AKTION), "demo.waschmaschine")

        assert haus.wer_bekam() == ["Livia", "Stefan"]
        assert hub.data.get(zm.STORE_KEY) == []
    finally:
        await hub.stop()


@pytest.mark.asyncio
async def test_ohne_ortung_geht_die_nachricht_trotz_schalter_raus():
    hub = await neuer_hub()
    try:
        haus = Haus(hub)
        hub.push.zustaende = None
        automation = ablauf(hub)

        await hub.automations._notify(automation, dict(AKTION), "demo.waschmaschine")

        assert haus.wer_bekam() == ["Livia", "Stefan"]
    finally:
        await hub.stop()


@pytest.mark.asyncio
async def test_ein_abgeschalteter_ablauf_liefert_nichts_mehr_nach():
    hub = await neuer_hub()
    try:
        haus = Haus(hub)
        automation = ablauf(hub)
        await hub.automations._notify(automation, dict(AKTION), "demo.waschmaschine")

        automation.enabled = False
        haus.zustaende["Stefan"] = "home"

        assert await hub.zuhausewache.tick() == 0
        assert haus.wer_bekam() == ["Livia"]
    finally:
        await hub.stop()


@pytest.mark.asyncio
async def test_die_vormerkung_uebersteht_einen_neustart_weil_sie_in_der_ablage_steht():
    hub = await neuer_hub()
    try:
        haus = Haus(hub)
        automation = ablauf(hub)
        await hub.automations._notify(automation, dict(AKTION), "demo.waschmaschine")

        zeilen = hub.data.get(zm.STORE_KEY)
        assert [(z["user"], z["automation"]) for z in zeilen] == [("Stefan", "waschmaschine")]
        # Ohne Bild: Ein Standbild von vor Stunden wäre keine Hilfe.
        assert "camera" not in zeilen[0]["data"]
        assert haus.wer_bekam() == ["Livia"]
    finally:
        await hub.stop()


def test_die_beschreibung_im_ablauf_nennt_den_schalter():
    from homepilot.core.automation import describe_action

    text = describe_action(dict(AKTION))
    assert "nur wenn zuhause" in text
    ohne = describe_action({k: v for k, v in AKTION.items() if k != "home_only"})
    assert "nur wenn zuhause" not in ohne
