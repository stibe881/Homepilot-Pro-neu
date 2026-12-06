"""Jarvis: was er vom Haus weiss, und wie ein Gespräch offen bleibt."""

from datetime import date, datetime

from homepilot.core import jarvis

LICHT = {
    "id": "hue.arbeitslicht", "kind": "light", "name": "Arbeitslicht", "rooms": ["Büro"],
    "commands": ["turn_on", "turn_off"], "state": {"state": "off", "brightness": 80, "xy": [1, 2]},
    "available": True,
}
SCHLOSS = {
    "id": "nuki.haustuer", "kind": "lock", "name": "Haustür", "room": "Flur",
    "commands": ["lock", "unlock"], "state": {"state": "locked"}, "available": True,
}
KAMERA = {"id": "cam.garten", "kind": "camera", "name": "Garten", "room": "Garten", "state": {}}


def test_the_house_picture_keeps_what_changes_apart_from_what_stays():
    fest, lage = jarvis.hausbild([LICHT], [{"id": "kino", "name": "Kino", "room": None}])
    assert "hue.arbeitslicht | Arbeitslicht | Licht | turn_on, turn_off" in fest
    assert "kino | Kino" in fest
    # Der Zustand steht nur im zweiten Text - sonst entwertete jeder
    # Lichtschalter den Zwischenspeicher der Geräteliste.
    assert "brightness" not in fest
    assert "hue.arbeitslicht: state=off, brightness=80" in lage


def test_a_lock_is_shown_but_offers_no_commands():
    fest, _ = jarvis.hausbild([SCHLOSS], [])
    assert "nuki.haustuer | Haustür | Schloss | nur ansehen" in fest
    assert "unlock" not in fest


def test_cameras_do_not_take_up_room_in_the_house_picture():
    fest, lage = jarvis.hausbild([KAMERA], [])
    assert "cam.garten" not in fest + lage


def test_an_unreachable_device_says_so_instead_of_its_last_state():
    _, lage = jarvis.hausbild([{**LICHT, "available": False}], [])
    assert "hue.arbeitslicht: nicht erreichbar" in lage


def test_the_room_of_the_speaker_decides_what_the_light_means():
    kopf = jarvis.lage_kopf(datetime(2026, 12, 7, 8, 5), "Stefan", "Büro", "Homeoffice: Arbeitslicht an.")
    assert "Montag, 07.12.2026, 08:05 Uhr" in kopf
    assert "«Büro»" in kopf
    assert "Homeoffice: Arbeitslicht an." in kopf


def test_todays_appointments_come_in_order_and_skip_other_days():
    events = [
        {"summary": "Zahnarzt", "start": "2026-12-07T14:30:00", "end": "2026-12-07T15:00:00"},
        {"summary": "Standup", "start": "2026-12-07T09:00:00", "end": "2026-12-07T09:15:00"},
        {"summary": "Morgen erst", "start": "2026-12-08T09:00:00"},
    ]
    gefunden = jarvis.termine_am(events, date(2026, 12, 7))
    assert [(t["zeit"], t["titel"]) for t in gefunden] == [("09:00", "Standup"), ("14:30", "Zahnarzt")]


def test_an_all_day_event_counts_on_its_day_but_not_on_the_day_google_calls_its_end():
    ferien = {"summary": "Ferien", "start": "2026-12-07", "end": "2026-12-09", "all_day": True}
    assert jarvis.termine_am([ferien], date(2026, 12, 8))[0]["zeit"] == "ganztags"
    assert jarvis.termine_am([ferien], date(2026, 12, 9)) == []


def test_tomorrow_is_the_day_after():
    assert jarvis.tag_fuer("morgen", date(2026, 12, 31)) == date(2027, 1, 1)
    assert jarvis.tag_fuer("heute", date(2026, 12, 31)) == date(2026, 12, 31)


def test_a_question_at_the_end_keeps_the_conversation_open():
    assert jarvis.erwartet_antwort("Das Arbeitslicht ist an. Soll ich dir die Termine vorlesen?")
    assert jarvis.erwartet_antwort("Meinst du «Büro» oder «Wohnzimmer»? ")
    assert not jarvis.erwartet_antwort("Was für ein Tag? Egal. Das Licht ist an.")


def test_list_marks_are_not_read_aloud():
    assert jarvis.sprechbar("**Heute:**\n- Standup um neun\n- Zahnarzt") == "Heute: Standup um neun Zahnarzt"


def test_a_long_answer_ends_at_a_sentence():
    text = "Erster Satz ist da. " * 10
    gekuerzt = jarvis.sprechbar(text, hoechst=50)
    assert gekuerzt.endswith(".") and len(gekuerzt) <= 50


def test_a_yes_within_three_minutes_continues_the_conversation():
    gespraeche = jarvis.Gespraeche(offen=180)
    gespraeche.merken("stefan|Büro", [{"role": "user", "content": "Homeoffice"}], jetzt=1000)
    assert gespraeche.holen("stefan|Büro", jetzt=1100)
    assert gespraeche.holen("stefan|Büro", jetzt=1181) == []
    # Und im anderen Zimmer beginnt ein eigenes.
    assert gespraeche.holen("stefan|Küche", jetzt=1001) == []


def test_a_long_conversation_is_cut_before_a_spoken_sentence_never_inside_a_tool_exchange():
    verlauf = []
    for runde in range(10):
        verlauf += [
            {"role": "user", "content": f"Satz {runde}"},
            {"role": "assistant", "content": [{"type": "tool_use"}]},
            {"role": "user", "content": [{"type": "tool_result"}]},
            {"role": "assistant", "content": [{"type": "text"}]},
        ]
    gekuerzt = jarvis.kuerzen(verlauf, laenge=6)
    assert gekuerzt[0]["content"] == "Satz 9"
    assert len(gekuerzt) == 4


def test_a_failed_action_is_named_as_failed():
    assert jarvis.tat_satz("geraet_schalten", {"entity_id": "a.b", "command": "turn_on"}, False) == (
        "a.b: turn_on - nicht geklappt"
    )
