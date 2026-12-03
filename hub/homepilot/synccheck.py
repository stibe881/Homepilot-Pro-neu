"""Was eine Hue Sync Box von sich sagt - und warum sie einen Befehl ablehnt.

Aufruf auf dem Docker-Host:
    docker exec homepilot-hub python -m homepilot.synccheck

Der Anlass (Punkt 751 der Werkbank): Die zweite Box im Büro wies einen
Befehl mit «400 Bad Request» ab. Geprüft war bis dahin alles nur gegen
eine nachgebaute Box, und die Meldung des Hubs verschluckte, was die echte
dazu sagte. Hier steht je Box, was für ein Lichtspiel zählt:

- **Bridge** - wie die Box zur Hue Bridge steht. Ohne Verbindung läuft
  nichts an; «busy» heisst, auf der Bridge läuft schon ein Lichtspiel
  (eine Bridge führt nur eines aufs Mal - mit zwei Boxen der naheliegende
  Grund).
- **Bereich** - in welchem Entertainment-Bereich die Box spielt. Den
  wählt man in der Hue-Sync-App, nicht hier.
- **Modus, Eingang, Helligkeit** - der Stand, von dem aus ein Befehl
  angenommen oder abgelehnt wird.

Mit ``--roh`` kommt darunter die ganze Antwort der Box als JSON - das ist,
was man braucht, wenn die Zeilen oben nichts Auffälliges zeigen.

Meldet Python «No module named homepilot.synccheck», läuft noch ein altes
Abbild - dann zuerst über «Update» neu bauen.
"""

import functools
import json
import sys
import urllib.error
import urllib.request

from .integrations.hue_sync import hinweis, parse_state
from .storencheck import token_und_port

# docker exec ohne Terminal puffert blockweise - jede Zeile sofort raus.
print = functools.partial(print, flush=True)


def main() -> None:
    token, port = token_und_port()
    anfrage = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/huesync/roh",
        headers={"Authorization": f"Bearer {token}"},
    )
    try:
        with urllib.request.urlopen(anfrage, timeout=40) as antwort:
            boxen = json.load(antwort).get("boxen") or []
    except urllib.error.HTTPError as err:
        print(f"Der Hub antwortet mit {err.code}: {err.read().decode('utf-8', 'replace')[:300]}")
        return
    except (OSError, ValueError) as err:
        print(f"Der Hub ist nicht erreichbar: {err}")
        return
    if not boxen:
        print("Der Hub kennt keine Sync Box. Koppeln: Einstellungen → Verbindungen → «Hue Sync Box».")
        return
    for box in boxen:
        print()
        for zeile in zeilen(box):
            print(zeile)
        if "--roh" in sys.argv:
            print(json.dumps(box, ensure_ascii=False, indent=2))


def zeilen(box: dict) -> list[str]:
    """Was zu einer Box dasteht (rein, testbar)."""
    raus = [f"{box.get('name')} ({box.get('host')})"]
    if box.get("fehler"):
        return [*raus, f"  nicht erreichbar: {box['fehler']}"]
    zustand = parse_state(box)
    geraet = box.get("device") or {}
    ausfuehrung = box.get("execution") or {}
    raus.append(f"  Gerät:      {geraet.get('deviceType') or '?'} · Firmware {geraet.get('firmwareVersion') or '?'}")
    raus.append(f"  Bridge:     {zustand['bridge'] or 'keine Angabe'}")
    raus.append(f"  Bereich:    {zustand['area'] or 'keiner gewählt'} (von {zustand['areas']})")
    raus.append(
        f"  Lichtspiel: {'läuft' if zustand['state'] == 'on' else 'aus'} · Modus {zustand['mode']}"
        f" · zuletzt {ausfuehrung.get('lastSyncMode')} · HDMI aktiv: {ausfuehrung.get('hdmiActive')}"
    )
    raus.append(f"  Eingang:    {zustand['input']} ({zustand['input_key']}) · Helligkeit {zustand['brightness']} %")
    for eingang in zustand["inputs"]:
        raus.append(f"    {eingang['key']}: {eingang['name']}{'' if eingang['connected'] else ' (nichts angeschlossen)'}")
    rat = hinweis(zustand)
    if rat:
        raus.append(f"  → {rat}")
    return raus


if __name__ == "__main__":
    main()
