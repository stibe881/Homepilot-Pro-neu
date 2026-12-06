"""Jarvis über die Route: Er handelt als der, der spricht."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from homepilot.api import create_app
from homepilot.core.config import ApiConfig, HubConfig
from homepilot.core.entity import Entity, EntityKind
from homepilot.core.hub import Hub

USERS = [
    {"name": "Stefan", "role": "besitzer", "token": "t-owner"},
    {"name": "Maja", "role": "kind", "token": "t-maja"},
]
LICHT = "demo.light_livingroom"
SCHLOSS = "nuki.haustuer"


def auth(token: str = "t-owner") -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def text(inhalt: str):
    return SimpleNamespace(type="text", text=inhalt)


def aufruf(name: str, eingabe: dict, kennung: str = "tu_1"):
    return SimpleNamespace(type="tool_use", id=kennung, name=name, input=eingabe)


class Ersatzmodell:
    """Antwortet der Reihe nach mit dem, was der Test vorgibt, und merkt
    sich, was es gefragt wurde."""

    def __init__(self, antworten: list) -> None:
        self.antworten = list(antworten)
        self.anfragen: list[dict] = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    async def _create(self, **anfrage):
        # Die Nachrichtenliste wächst nach dem Aufruf weiter - festhalten,
        # wie sie *jetzt* aussieht.
        self.anfragen.append({**anfrage, "messages": list(anfrage["messages"])})
        inhalt = self.antworten.pop(0)
        grund = "tool_use" if any(b.type == "tool_use" for b in inhalt) else "end_turn"
        return SimpleNamespace(content=inhalt, stop_reason=grund)


@pytest.fixture
def haus(tmp_path):
    hub = Hub(
        HubConfig(
            api=ApiConfig(),
            integrations=[{"integration": "demo"}],
            users=USERS,
            data_file=str(tmp_path / "homepilot-data.json"),
        )
    )
    with TestClient(create_app(hub)) as client:
        hub.registry._entities[SCHLOSS] = Entity(
            id=SCHLOSS, kind=EntityKind.LOCK, name="Haustür", integration="nuki",
            state={"state": "locked"}, commands=["unlock"],
        )
        yield hub, client


def einrichten(hub: Hub, antworten: list) -> Ersatzmodell:
    modell = Ersatzmodell(antworten)
    hub.jarvis._client_factory = lambda _schluessel: modell
    hub.jarvis.schluessel_setzen("sk-ant-test-0123456789abcdef")
    return modell


def test_without_a_key_jarvis_says_where_to_enter_one(haus, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    _, client = haus
    assert client.get("/api/jarvis", headers=auth()).json()["eingerichtet"] is False
    antwort = client.post("/api/jarvis", json={"text": "Licht an"}, headers=auth())
    assert antwort.status_code == 400
    assert "Verbindungen" in antwort.json()["detail"]


def test_a_sentence_switches_the_light_and_reports_what_was_done(haus):
    hub, client = haus
    modell = einrichten(hub, [
        [aufruf("geraet_schalten", {"entity_id": LICHT, "command": "turn_on"})],
        [text("Das Licht im Wohnzimmer ist an.")],
    ])
    antwort = client.post("/api/jarvis", json={"text": "mach Licht", "raum": "Wohnzimmer"}, headers=auth())
    assert antwort.status_code == 200, antwort.text
    daten = antwort.json()
    assert daten["antwort"] == "Das Licht im Wohnzimmer ist an."
    assert daten["taten"] == [f"{LICHT}: turn_on"]
    assert daten["offen"] is False
    assert hub.registry.get(LICHT).state["state"] == "on"
    # Das Ergebnis ging ans Modell zurück, zum Aufruf passend.
    ergebnis = modell.anfragen[1]["messages"][-1]["content"][0]
    assert ergebnis["tool_use_id"] == "tu_1" and "is_error" not in ergebnis
    # Und das Haus stand im System-Text, die Geräteliste vor der Marke.
    system = modell.anfragen[0]["system"]
    assert LICHT in system[0]["text"] and "cache_control" in system[0]
    assert "«Wohnzimmer»" in system[1]["text"]


def test_a_follow_up_question_keeps_the_conversation_and_yes_answers_it(haus):
    hub, client = haus
    modell = einrichten(hub, [
        [text("Das Arbeitslicht ist an. Soll ich dir die Termine von heute vorlesen?")],
        [text("Heute steht nichts an.")],
    ])
    erste = client.post("/api/jarvis", json={"text": "ich arbeite im Homeoffice"}, headers=auth()).json()
    assert erste["offen"] is True
    zweite = client.post("/api/jarvis", json={"text": "ja"}, headers=auth()).json()
    assert zweite["offen"] is False
    # Das «ja» kam mit der Frage davor beim Modell an.
    verlauf = modell.anfragen[1]["messages"]
    assert [n["role"] for n in verlauf] == ["user", "assistant", "user"]
    assert verlauf[0]["content"] == "ich arbeite im Homeoffice" and verlauf[2]["content"] == "ja"


def test_after_an_answer_without_a_question_the_next_sentence_starts_fresh(haus):
    hub, client = haus
    modell = einrichten(hub, [[text("Erledigt.")], [text("Gern.")]])
    client.post("/api/jarvis", json={"text": "Licht aus"}, headers=auth())
    client.post("/api/jarvis", json={"text": "danke"}, headers=auth())
    assert len(modell.anfragen[1]["messages"]) == 1


def test_jarvis_never_opens_a_lock_even_for_the_owner(haus):
    hub, client = haus
    modell = einrichten(hub, [
        [aufruf("geraet_schalten", {"entity_id": SCHLOSS, "command": "unlock"})],
        [text("Die Haustür öffne ich nicht - das geht in der App.")],
    ])
    daten = client.post("/api/jarvis", json={"text": "mach die Tür auf"}, headers=auth()).json()
    assert daten["taten"] == [f"{SCHLOSS}: unlock - nicht geklappt"]
    ergebnis = modell.anfragen[1]["messages"][-1]["content"][0]
    assert ergebnis["is_error"] is True and "App" in ergebnis["content"]


def test_an_unknown_device_goes_back_to_the_model_as_an_error_not_to_the_user(haus):
    hub, client = haus
    modell = einrichten(hub, [
        [aufruf("geraet_schalten", {"entity_id": "gibt.esnicht", "command": "turn_on"})],
        [text("Dieses Gerät kenne ich nicht.")],
    ])
    antwort = client.post("/api/jarvis", json={"text": "x"}, headers=auth())
    assert antwort.status_code == 200
    assert modell.anfragen[1]["messages"][-1]["content"][0]["is_error"] is True


def test_two_actions_in_one_round_return_both_results_in_one_message(haus):
    hub, client = haus
    modell = einrichten(hub, [
        [
            aufruf("geraet_schalten", {"entity_id": LICHT, "command": "turn_on"}, "tu_a"),
            aufruf("termine_lesen", {"tag": "heute"}, "tu_b"),
        ],
        [text("Licht ist an, Termine hast du keine.")],
    ])
    client.post("/api/jarvis", json={"text": "x"}, headers=auth())
    ergebnisse = modell.anfragen[1]["messages"][-1]["content"]
    assert [e["tool_use_id"] for e in ergebnisse] == ["tu_a", "tu_b"]


def test_only_who_may_edit_the_configuration_sets_the_key_and_the_habits(haus):
    _, client = haus
    koerper = {"api_key": "sk-ant-test-0123456789abcdef"}
    assert client.put("/api/jarvis/schluessel", json=koerper, headers=auth("t-maja")).status_code == 403
    assert client.put("/api/jarvis/schluessel", json=koerper, headers=auth()).status_code == 200
    gewohnt = {"text": "Homeoffice: Arbeitslicht im Büro an, dann nach den Terminen fragen."}
    assert client.put("/api/jarvis/gewohnheiten", json=gewohnt, headers=auth("t-maja")).status_code == 403
    assert client.put("/api/jarvis/gewohnheiten", json=gewohnt, headers=auth()).status_code == 200
    assert client.get("/api/jarvis", headers=auth()).json()["gewohnheiten"] == gewohnt["text"]
    assert "gewohnheiten" not in client.get("/api/jarvis", headers=auth("t-maja")).json()


def test_the_habits_reach_the_model(haus):
    hub, client = haus
    modell = einrichten(hub, [[text("Gut.")]])
    hub.jarvis.gewohnheiten_setzen("Homeoffice heisst: Arbeitslicht an.")
    client.post("/api/jarvis", json={"text": "Homeoffice"}, headers=auth())
    assert "Homeoffice heisst: Arbeitslicht an." in modell.anfragen[0]["system"][1]["text"]
