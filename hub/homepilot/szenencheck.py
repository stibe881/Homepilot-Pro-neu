"""Warum nimmt der zweite Druck auf diese Szene nichts zurück?

Aufruf auf dem Docker-Host:
    docker exec homepilot-hub python -m homepilot.szenencheck

Der Anlass (Punkt 805): «Die Szene lässt sich nicht deaktivieren.» Von aussen
sieht man nur den Knopf; dahinter stecken ganz verschiedene Gründe (siehe
``core/szenenurteil.py``). Hier steht je Szene, ob sie aktiv bleibt, ob sie
gerade gilt, was ein zweiter Druck täte - und bei den auffälligen, warum.

Das Werkzeug liest nur (Szenen, Geräte, Abläufe über die API des Hubs) und
schaltet nichts. Die Namen der Szenen und Geräte erscheinen im Terminal.

Meldet Python «No module named homepilot.szenencheck», läuft noch ein altes
Abbild - dann zuerst das Update in der App auslösen.
"""

import functools
import json
import urllib.error
import urllib.request
from typing import Any

from .core.szenenurteil import geraete_stand, ruhende_ablaeufe, szenenurteil
from .storencheck import token_und_port

# docker exec ohne Terminal puffert blockweise - jede Zeile sofort raus.
print = functools.partial(print, flush=True)


def _holen(port: str, token: str, pfad: str) -> Any:
    bitte = urllib.request.Request(
        f"http://127.0.0.1:{port}{pfad}", headers={"Authorization": f"Bearer {token}"}
    )
    with urllib.request.urlopen(bitte, timeout=15) as antwort:
        return json.load(antwort)


def zeilen(
    scenes: list[dict[str, Any]],
    entities: list[dict[str, Any]],
    automations: list[dict[str, Any]],
) -> list[str]:
    """Der ganze Bericht als Zeilen (rein, testbar)."""
    stand = geraete_stand(entities, automations)
    kopf = f"{'Szene':<28} {'bleibt aktiv':<13} {'jetzt aktiv':<12} 2. Druck"
    aus = [kopf, "-" * 78]
    auffaellig: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for scene in scenes:
        urteil = szenenurteil(
            scene, stand, bool(scene.get("active")), bool(scene.get("revertable"))
        )
        modus = "ja" if scene.get("toggles", True) else "nein (löst nur aus)"
        aus.append(
            f"{str(scene.get('name') or scene.get('id'))[:27]:<28} "
            f"{modus:<13} {'ja' if scene.get('active') else 'nein':<12} "
            f"{urteil['druck']}{'' if urteil['ok'] else '  <-- !'}"
        )
        if (
            not urteil["ok"]
            or urteil["fehlend"]
            or urteil["fehlend_danach"]
            or urteil["druck"] == "verlässt ohne Rückweg"
        ):
            auffaellig.append((scene, urteil))
    ruhend = ruhende_ablaeufe(
        scenes, automations, {str(sc.get("id")): bool(sc.get("active")) for sc in scenes}
    )
    if ruhend:
        aus += ["", "Abläufe, die eine Szene ausschaltet - die Szene gilt aber nicht mehr:"]
        aus += [
            f"  «{r['ablauf']}» steht aus (Szene «{r['scene']}»). Der Hub schaltet ihn zehn "
            "Minuten nach dem Verlassen der Szene von selbst wieder ein; steht er "
            "länger so, hat ihn jemand von Hand ausgeschaltet - in der App unter "
            "Abläufe wieder einschalten."
            for r in ruhend
        ]
    if not auffaellig:
        aus += ["", "Keine auffällige Szene."]
        return aus
    aus += ["", "Auffällig:"]
    for scene, urteil in auffaellig:
        aus.append(f"\n  {scene.get('name') or scene.get('id')}")
        if not urteil["ok"] or urteil["druck"] == "verlässt ohne Rückweg":
            aus.append(f"    {urteil['grund']}")
        if urteil["fehlend_danach"]:
            aus.append(
                "    Schritte im «Danach» ohne Gerät (die laufen ins Leere, etwa die "
                "Ambilights bleiben an): " + ", ".join(urteil["fehlend_danach"])
            )
        if urteil["fehlend"]:
            aus.append(
                "    Schritte ohne Gerät (gibt es nicht mehr?): "
                + ", ".join(urteil["fehlend"])
            )
        if urteil["unpruefbar"]:
            aus.append(
                "    Schritte, die der Hub nicht ablesen kann (zählen nicht mit): "
                + ", ".join(urteil["unpruefbar"])
            )
    return aus


def main() -> None:
    token, port = token_und_port()
    if not token:
        raise SystemExit("Kein Token - weder in der Umgebung noch in der Konfiguration")
    try:
        scenes = _holen(port, token, "/api/scenes")
        entities = _holen(port, token, "/api/entities")
    except urllib.error.URLError as err:
        raise SystemExit(f"Der Hub antwortet nicht: {err}") from err
    try:
        automations = _holen(port, token, "/api/automations").get("automations") or []
    except (urllib.error.URLError, ValueError):
        # Ohne Ablaufliste gelten Abläufe als «nicht prüfbar» - der Bericht
        # sagt das dann ehrlich, statt abzubrechen.
        automations = []
    for zeile in zeilen(scenes, entities, automations):
        print(zeile)


if __name__ == "__main__":
    main()
