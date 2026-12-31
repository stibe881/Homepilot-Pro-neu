"""Was ein zweiter Druck auf einen Szenenknopf tut - und warum (rein, testbar).

Der Anlass (Punkt 805): «Die Szene lässt sich nicht deaktivieren.» Es gibt
fünf ganz verschiedene Gründe, und von aussen sieht man nur den Knopf:

  * Die Szene ist auf «Löst nur aus» gestellt - dann gibt es nichts
    zurückzunehmen, und jeder Druck startet sie neu. Gewollt, aber wer es
    nicht eingestellt hat, wundert sich.
  * Kein einziger Schritt lässt sich am Gerät ablesen (nur Farbe, «umschalten»
    oder ein Befehl, dessen Wirkung der Hub nicht vorhersagt): Die Szene gilt
    **nie** als aktiv, also nimmt der zweite Druck nie zurück.
  * Der Raum steht nicht mehr so, wie die Szene ihn hinterlassen hat - wer
    danach ein Licht umgestellt hat, hat sie verlassen.
  * Sie gilt, aber der gespeicherte Rückweg fehlt, und ihre Schritte haben kein
    eindeutiges Gegenteil (Punkt 803).
  * Ein Schritt zeigt auf ein Gerät, das es nicht (mehr) gibt.

Dieses Modul ordnet jede Szene einem dieser Fälle zu. Es rechnet mit denselben
Funktionen wie der Hub (``szenenrueckweg``), damit die Antwort nie eine andere
Meinung hat als der Knopf.
"""

from __future__ import annotations

from typing import Any

from . import szenenausgang, szenenrueckweg

ABLAUF_BEFEHLE = ("automation_enable", "automation_disable")


def ablauf_eintraege(automations: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Abläufe in der Form der Geräte, unter Kennung **und** Name (rein, testbar).

    Ein Szenenschritt «Ablauf ein/aus» trägt Kennung oder Namen in
    ``entity_id`` (``scenes._ablauf_eintrag``). Ohne diese Einträge wären
    Weihnachts- und Büro-Szenen für die Prüfung «nichts prüfbar».
    """
    eintraege: dict[str, dict[str, Any]] = {}
    for ablauf in automations:
        eintrag = {
            "kind": "ablauf",
            "commands": list(ABLAUF_BEFEHLE),
            "state": {"ablauf": "an" if ablauf.get("enabled", True) else "aus"},
            "available": True,
            "changed": None,
        }
        for schluessel in (ablauf.get("id"), ablauf.get("alias") or ablauf.get("name")):
            if schluessel:
                eintraege[str(schluessel)] = eintrag
    return eintraege


def geraete_stand(
    entities: list[dict[str, Any]], automations: list[dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    """Die Geräte der API in der Form, die der Szenenkern liest (rein, testbar)."""
    stand = {
        str(e.get("id")): {
            "kind": str(e.get("kind") or ""),
            "commands": list(e.get("commands") or []),
            "state": dict(e.get("state") or {}),
            "available": bool(e.get("available", True)),
            "changed": None,
        }
        for e in entities
        if e.get("id")
    }
    return {**ablauf_eintraege(automations), **stand}


def _schritt(action: dict[str, Any]) -> str:
    return f"{action.get('entity_id')} ({action.get('command')})"


def szenenurteil(
    scene: dict[str, Any],
    geraete: dict[str, dict[str, Any]],
    aktiv: bool,
    umkehrbar: bool,
) -> dict[str, Any]:
    """Was der zweite Druck auf diese Szene tut (rein, testbar).

    Antwort: ``druck`` (ein kurzer Satz), ``ok`` (verhält sich die Szene so,
    wie ein Knopf mit «bleibt aktiv» es verspricht?), ``grund`` (warum) und
    ``schritte`` - die Schritte, die nichts zum Urteil beitragen können.
    """
    actions = [a for a in (scene.get("actions") or []) if a.get("entity_id")]
    fehlend = [_schritt(a) for a in actions if str(a.get("entity_id")) not in geraete]
    # Das «Danach» (Punkt 791): Die Büro-Abläufe schalten dort die Lampen der
    # Sync Box aus. Zeigt ein Schritt dort ins Leere, bleiben die Ambilights an -
    # und im Protokoll steht es nur als «nicht geschaltet».
    fehlend_danach = [
        _schritt(a)
        for a in (scene.get("exit_actions") or [])
        if a.get("entity_id") and str(a.get("entity_id")) not in geraete
    ]
    unpruefbar = [
        _schritt(a)
        for a in actions
        if str(a.get("entity_id")) in geraete and not szenenrueckweg.zielzustand(a)
    ]
    ergebnis: dict[str, Any] = {
        "druck": "",
        "ok": True,
        "grund": "",
        "fehlend": fehlend,
        "fehlend_danach": fehlend_danach,
        "unpruefbar": unpruefbar,
    }

    if not scene.get("toggles", True):
        ergebnis["druck"] = "löst neu aus"
        ergebnis["grund"] = (
            "Die Szene ist auf «Löst nur aus» gestellt - sie bleibt nie aktiv und "
            "hat nichts zurückzunehmen. Soll ein zweiter Druck sie beenden, im "
            "Szeneneditor «Nach dem Auslösen» auf «Bleibt aktiv» stellen."
        )
        return ergebnis

    if scene.get("exit_mode") == szenenausgang.EXIT_OFF:
        ergebnis["druck"] = "beendet sie (Ausgang)" if aktiv else "löst aus"
        ergebnis["grund"] = (
            "Läuft sie, schaltet der zweite Druck aus, was die Szene eingeschaltet hat."
            if aktiv
            else "Sie läuft gerade nicht."
        )
        return ergebnis

    geprueft = szenenrueckweg.massgebend(szenenrueckweg.pruefungen(actions, geraete))
    if not geprueft:
        ergebnis["druck"] = "löst jedes Mal neu aus"
        ergebnis["ok"] = False
        ergebnis["grund"] = (
            "Kein Schritt lässt sich am Gerät ablesen (An/Aus, Helligkeit, Stellung, "
            "Wiedergabe, App, Ablauf). Darum gilt die Szene nie als aktiv, und der "
            "zweite Druck nimmt nie zurück. Hilft: einen Schritt «Einschalten» "
            "oder «Helligkeit» hinzufügen."
        )
        return ergebnis

    if not aktiv:
        ergebnis["druck"] = "löst aus"
        ergebnis["grund"] = (
            "Die Szene gilt gerade nicht: "
            + szenenrueckweg.abweichungen_text(actions, geraete)
        )
        return ergebnis

    if umkehrbar:
        ergebnis["druck"] = "nimmt zurück"
        ergebnis["grund"] = "Der Zustand von vorhin ist gespeichert."
        return ergebnis

    befehle = szenenrueckweg.ausgang_ohne_rueckweg(actions, geraete)
    if befehle:
        ergebnis["druck"] = "verlässt ohne Rückweg"
        ergebnis["grund"] = (
            "Der Zustand von vorhin ist nicht gespeichert. Der Druck nimmt zurück, "
            "was ein eindeutiges Gegenteil hat: "
            + ", ".join(f"{b['entity_id']} → {b['command']}" for b in befehle)
        )
        return ergebnis

    ergebnis["druck"] = "löst neu aus"
    ergebnis["ok"] = False
    ergebnis["grund"] = (
        "Die Szene gilt, aber der Zustand von vorhin ist nicht gespeichert, und "
        "ihre Schritte haben kein eindeutiges Gegenteil (nur An bzw. Wiedergabe "
        "lassen sich zurücknehmen). Hilft: die Szene einmal auslösen, wenn die "
        "Geräte noch nicht in ihrem Zielzustand stehen."
    )
    return ergebnis


def ruhende_ablaeufe(
    scenes: list[dict[str, Any]],
    automations: list[dict[str, Any]],
    aktiv: dict[str, bool],
) -> list[dict[str, str]]:
    """Abläufe, die eine Szene ausgeschaltet hat und die noch aus sind, obwohl die Szene nicht gilt (rein, testbar).

    Das ist der Fall hinter «das Bewegungslicht geht nicht mehr» (Punkt 806):
    Die Szene hat den Ablauf ruhen lassen, ist aber nicht mehr aktiv - und
    niemand schaltet ihn wieder ein. Der Hub holt ihn seit Punkt 806 nach
    zehn Minuten von selbst zurück; hier steht, was gerade noch wartet oder
    was ein Hub vor der Änderung hinterliess.

    ``aktiv``: Szenenkennung → gilt sie gerade. Ein Ablauf, den jemand selbst
    ausgeschaltet hat, steht nur hier, wenn auch eine Szene ihn ausschaltet:
    Der Bericht kann nicht wissen, wer es war, und sagt deshalb «kann».
    """
    stand = {}
    for ablauf in automations:
        for schluessel in (ablauf.get("id"), ablauf.get("alias") or ablauf.get("name")):
            if schluessel:
                stand[str(schluessel)] = ablauf
    treffer: list[dict[str, str]] = []
    for scene in scenes:
        if aktiv.get(str(scene.get("id"))) or not scene.get("toggles", True):
            continue
        for action in scene.get("actions") or []:
            if str(action.get("command") or "") != "automation_disable":
                continue
            ablauf = stand.get(str(action.get("entity_id") or ""))
            if ablauf is not None and not ablauf.get("enabled", True):
                treffer.append(
                    {
                        "scene": str(scene.get("name") or scene.get("id")),
                        "ablauf": str(ablauf.get("alias") or ablauf.get("id")),
                    }
                )
    return treffer
