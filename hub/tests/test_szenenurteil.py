"""Was ein zweiter Druck auf eine Szene tut - und warum (Punkt 805)."""

from homepilot.core.config import ApiConfig, HubConfig
from homepilot.core.hub import Hub
from homepilot.core.szenenurteil import (
    ablauf_eintraege,
    geraete_stand,
    ruhende_ablaeufe,
    szenenurteil,
)
from homepilot.szenencheck import zeilen

LAMPE = {"id": "hue.bett", "kind": "light", "commands": ["turn_on", "turn_off", "set_brightness"],
         "state": {"state": "on", "brightness": 20}}
BOX = {"id": "cast.box", "kind": "media_player", "commands": ["play", "pause"],
       "state": {"state": "playing"}}


def _stand(*geraete, ablaeufe=()):
    return geraete_stand(list(geraete), list(ablaeufe))


def _szene(actions, **rest):
    return {"id": "s", "name": "Test", "actions": actions, "toggles": True,
            "exit_mode": "restore", **rest}


def test_eine_szene_die_nur_ausloest_sagt_das_und_ist_kein_fehler():
    urteil = szenenurteil(_szene([], toggles=False), _stand(), False, False)
    assert urteil["druck"] == "löst neu aus"
    assert urteil["ok"] is True
    assert "Löst nur aus" in urteil["grund"]


def test_eine_szene_ohne_ablesbaren_schritt_gilt_nie_als_aktiv():
    """Der Fall «lässt sich nicht deaktivieren»: nur Farbe und «umschalten»."""
    schritte = [
        {"entity_id": "hue.bett", "command": "set_color", "data": {"color": "#ff0000"}},
        {"entity_id": "hue.bett", "command": "toggle"},
    ]
    urteil = szenenurteil(_szene(schritte), _stand(LAMPE), False, False)
    assert urteil["ok"] is False
    assert urteil["druck"] == "löst jedes Mal neu aus"
    assert len(urteil["unpruefbar"]) == 2


def test_aktive_szene_mit_gespeichertem_rueckweg_nimmt_zurueck():
    schritte = [{"entity_id": "hue.bett", "command": "set_brightness", "data": {"brightness": 20}}]
    urteil = szenenurteil(_szene(schritte), _stand(LAMPE), True, True)
    assert urteil["druck"] == "nimmt zurück"
    assert urteil["ok"] is True


def test_aktive_szene_ohne_rueckweg_aber_mit_gegenbefehl_verlaesst_sie():
    schritte = [{"entity_id": "hue.bett", "command": "turn_on"}]
    urteil = szenenurteil(_szene(schritte), _stand(LAMPE), True, False)
    assert urteil["druck"] == "verlässt ohne Rückweg"
    assert "hue.bett → turn_off" in urteil["grund"]


def test_aktive_szene_ohne_rueckweg_und_ohne_gegenbefehl_loest_wieder_aus():
    """Nur eine Helligkeit: Es gibt kein eindeutiges Gegenteil (Punkt 803)."""
    schritte = [{"entity_id": "hue.bett", "command": "set_brightness", "data": {"brightness": 20}}]
    urteil = szenenurteil(_szene(schritte), _stand(LAMPE), True, False)
    assert urteil["ok"] is False
    assert urteil["druck"] == "löst neu aus"


def test_nicht_aktive_szene_nennt_den_schritt_der_nicht_mehr_stimmt():
    schritte = [{"entity_id": "hue.bett", "command": "set_brightness", "data": {"brightness": 80}}]
    urteil = szenenurteil(_szene(schritte), _stand(LAMPE), False, False)
    assert urteil["druck"] == "löst aus"
    assert "hue.bett" in urteil["grund"] and "brightness" in urteil["grund"]


def test_alles_ausschalten_modus_beendet_nur_eine_laufende_szene():
    szene = _szene([{"entity_id": "cast.box", "command": "play"}], exit_mode="off")
    assert szenenurteil(szene, _stand(BOX), True, True)["druck"] == "beendet sie (Ausgang)"
    assert szenenurteil(szene, _stand(BOX), False, False)["druck"] == "löst aus"


def test_ein_schritt_ohne_geraet_wird_gemeldet():
    schritte = [{"entity_id": "hue.weg", "command": "turn_on"}]
    urteil = szenenurteil(_szene(schritte), _stand(LAMPE), False, False)
    assert urteil["fehlend"] == ["hue.weg (turn_on)"]


def test_ablaeufe_stehen_unter_kennung_und_name_im_stand():
    eintraege = ablauf_eintraege(
        [{"id": "a1", "alias": "Licht Gang", "enabled": False}]
    )
    assert eintraege["a1"] is eintraege["Licht Gang"]
    assert eintraege["a1"]["state"] == {"ablauf": "aus"}
    schritte = [{"entity_id": "Licht Gang", "command": "automation_disable"}]
    urteil = szenenurteil(
        _szene(schritte), _stand(ablaeufe=[{"id": "a1", "alias": "Licht Gang", "enabled": False}]),
        True, True,
    )
    assert urteil["druck"] == "nimmt zurück"


def test_der_bericht_markiert_die_festgefahrene_szene_und_nennt_den_grund():
    scenes = [
        {**_szene([{"entity_id": "hue.bett", "command": "set_color", "data": {}}]),
         "id": "x", "name": "Sex Schlafzimmer", "active": False, "revertable": False},
        {**_szene([{"entity_id": "hue.bett", "command": "turn_on"}]),
         "id": "y", "name": "Gut", "active": False, "revertable": False},
    ]
    text = "\n".join(zeilen(scenes, [LAMPE], []))
    assert "Sex Schlafzimmer" in text and "<-- !" in text
    assert "Auffällig:" in text
    assert "Kein Schritt lässt sich am Gerät ablesen" in text
    zeile_gut = next(z for z in text.splitlines() if z.startswith("Gut"))
    assert "<-- !" not in zeile_gut


# ── Das Urteil stimmt mit dem echten Hub überein ──────────────────────────────


async def _echter_hub(szenen):
    hub = Hub(HubConfig(api=ApiConfig(), integrations=[{"integration": "demo"}]))
    await hub.start()
    hub.data.set("scenes", szenen)
    hub.reload_scenes()
    return hub


def _urteil_vom_hub(hub, szene_id):
    """Dasselbe Urteil, aber mit den Daten, die der Hub heute hat."""
    scene = hub.scenes.get(szene_id)
    aktiv = hub.scenes.ist_aktiv(scene)
    entities = [e.as_dict() for e in hub.registry.all()]
    return szenenurteil(
        scene.as_dict(), geraete_stand(entities, []), aktiv, hub.scenes.umkehrbar(scene, aktiv)
    )


async def test_das_urteil_sagt_voraus_dass_eine_szene_ohne_ablesbaren_schritt_nie_zurueckgenommen_wird():
    """Die festgefahrene Szene: Der echte zweite Druck löst tatsächlich wieder aus."""
    szene = {
        "id": "app_umschalten", "name": "Umschalten", "toggles": True,
        "actions": [{"entity_id": "demo.light_livingroom", "command": "toggle"}],
    }
    hub = await _echter_hub([szene])
    try:
        assert _urteil_vom_hub(hub, "app_umschalten")["ok"] is False
        await hub.scenes.toggle("app_umschalten")
        zweiter = await hub.scenes.toggle("app_umschalten")
        assert "reverted" not in zweiter
    finally:
        await hub.stop()


async def test_das_urteil_sagt_voraus_dass_eine_gewoehnliche_szene_zurueckgenommen_wird():
    szene = {
        "id": "app_an", "name": "An", "toggles": True,
        "actions": [{"entity_id": "demo.light_livingroom", "command": "turn_on"}],
    }
    hub = await _echter_hub([szene])
    try:
        await hub.integrations.dispatch_command("demo.light_livingroom", "turn_off", {})
        await hub.scenes.toggle("app_an")
        urteil = _urteil_vom_hub(hub, "app_an")
        assert urteil["druck"] == "nimmt zurück" and urteil["ok"] is True
        assert (await hub.scenes.toggle("app_an")).get("reverted") is True
    finally:
        await hub.stop()


# ── Abläufe, die eine Szene ruhen lässt (Punkt 806) ───────────────────────────

GANG_AUS = {"id": "a1", "alias": "Licht Gang", "enabled": False}
BESCHERUNG = {
    "id": "b", "name": "Bescherung", "toggles": True,
    "actions": [{"entity_id": "a1", "command": "automation_disable"}],
}


def test_ein_ruhender_ablauf_einer_nicht_mehr_geltenden_szene_wird_genannt() -> None:
    assert ruhende_ablaeufe([BESCHERUNG], [GANG_AUS], {"b": False}) == [
        {"scene": "Bescherung", "ablauf": "Licht Gang"}
    ]


def test_gilt_die_szene_noch_ruht_der_ablauf_mit_recht() -> None:
    assert ruhende_ablaeufe([BESCHERUNG], [GANG_AUS], {"b": True}) == []


def test_ein_eingeschalteter_ablauf_oder_eine_szene_die_nur_ausloest_wird_nicht_genannt() -> None:
    an = {**GANG_AUS, "enabled": True}
    assert ruhende_ablaeufe([BESCHERUNG], [an], {"b": False}) == []
    nur = {**BESCHERUNG, "toggles": False}
    assert ruhende_ablaeufe([nur], [GANG_AUS], {"b": False}) == []


def test_der_bericht_nennt_den_ruhenden_ablauf_in_einem_eigenen_abschnitt() -> None:
    szene = {**BESCHERUNG, "active": False, "revertable": False, "exit_mode": "restore"}
    text = "\n".join(zeilen([szene], [LAMPE], [GANG_AUS]))
    assert "«Licht Gang» steht aus (Szene «Bescherung»)" in text


def test_ein_schritt_im_danach_ohne_geraet_wird_gemeldet() -> None:
    szene = _szene(
        [{"entity_id": "hue.bett", "command": "turn_on"}],
        exit_actions=[{"entity_id": "hue.weg", "command": "turn_off"}],
    )
    urteil = szenenurteil(szene, _stand(LAMPE), False, False)
    assert urteil["fehlend_danach"] == ["hue.weg (turn_off)"]
    assert urteil["fehlend"] == []


def test_der_bericht_nennt_das_danach_und_den_grund_beim_verlassen_ohne_rueckweg() -> None:
    mit_danach = {
        **_szene(
            [{"entity_id": "hue.bett", "command": "turn_on"}],
            exit_actions=[{"entity_id": "hue.weg", "command": "turn_off"}],
        ),
        "id": "d", "name": "Mit Danach", "active": False, "revertable": False,
    }
    verlaesst = {
        **_szene([{"entity_id": "hue.bett", "command": "turn_on"}]),
        "id": "v", "name": "Verlässt", "active": True, "revertable": False,
    }
    text = "\n".join(zeilen([mit_danach, verlaesst], [LAMPE], []))
    assert "Schritte im «Danach» ohne Gerät" in text and "hue.weg (turn_off)" in text
    assert "Verlässt" in text and "Der Zustand von vorhin ist nicht gespeichert" in text
    assert "hue.bett → turn_off" in text
