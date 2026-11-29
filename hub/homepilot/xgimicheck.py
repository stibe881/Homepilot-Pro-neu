"""Antwortet der Beamer - und wie heissen seine Bildeinstellungen?

Aufruf auf dem Docker-Host:
    docker exec homepilot-hub python -m homepilot.xgimicheck
    docker exec homepilot-hub python -m homepilot.xgimicheck --merken
    docker exec homepilot-hub python -m homepilot.xgimicheck --vergleich

Der Anlass: Das Beamer-Ambiente (Punkt 749) stellt für eine Szene das Bild
um und danach zurück auf «Film». Wie ein XGIMI Helligkeit und Bildmodus
über ADB entgegennimmt, steht aber nirgends - die Schlüssel sind je Gerät
und Firmware andere. Dieses Werkzeug findet sie am eigenen Beamer:

1. ``--merken`` liest alle Android-Einstellungen des Beamers.
2. Am Beamer **eine** Sache ändern (Bildmodus, Helligkeit).
3. ``--vergleich`` zeigt, welche Schlüssel sich geändert haben - samt dem
   Befehl, der den alten und den neuen Wert setzt. Den trägt man in der
   App unter Beamer → Einstellungen bei «Film» oder einem Profil ein.

Ändert sich nichts, liegt die Einstellung nicht in den Android-
Einstellungen (manche Geräte halten sie in einer eigenen Datenbank) -
dann lässt sie sich über ADB nicht setzen, und das Profil bleibt leer.

Ohne Schalter: Modell und die App, die gerade vorn ist. Die braucht man
für «Browser» in den Einstellungen - den Browser am Beamer öffnen, dann
hier ablesen.

Dasselbe steht in der App unter Beamer → Einstellungen; das Werkzeug ist
für den Fall, dass man ohnehin am Rechner sitzt.
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

from .storencheck import token_und_port


def _ruf(pfad: str, token: str, port: str) -> dict:
    bitte = urllib.request.Request(
        f"http://127.0.0.1:{port}{pfad}",
        data=b"{}",
        method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(bitte, timeout=90) as antwort:
            return json.load(antwort)
    except urllib.error.HTTPError as err:
        try:
            grund = json.load(err).get("detail")
        except ValueError:
            grund = None
        raise SystemExit(f"Der Hub sagt: {grund or err}") from err


def main() -> None:
    token, port = token_und_port()
    if not token:
        raise SystemExit("Kein Token - weder in der Umgebung noch in der Konfiguration")
    schalter = sys.argv[1] if len(sys.argv) > 1 else ""

    if schalter == "--merken":
        stand = _ruf("/api/beamer/diagnose/merken", token, port)
        print(f"{stand['zeilen']} Einstellungen gemerkt.")
        print("Jetzt am Beamer EINE Sache ändern, dann:  --vergleich")
        return

    if schalter == "--vergleich":
        geaendert = _ruf("/api/beamer/diagnose/vergleich", token, port)["geaendert"]
        if not geaendert:
            print("Nichts hat sich geändert - diese Einstellung liegt nicht in den")
            print("Android-Einstellungen und lässt sich über ADB so nicht setzen.")
            return
        for zeile in geaendert:
            print(f"{zeile['bereich']}/{zeile['schluessel']}: {zeile['alt']} → {zeile['neu']}")
            print(f"    wie vorher:  {zeile['befehl_alt']}")
            print(f"    wie jetzt:   {zeile['befehl_neu']}")
        return

    stand = _ruf("/api/beamer/pruefen", token, port)
    print(f"Modell:        {stand.get('modell') or '?'}")
    print(f"Vorn ist:      {stand.get('vordergrund') or 'nicht zu erkennen (Standby?)'}")
    print()
    print("Für «Browser» in den Einstellungen: den Browser am Beamer öffnen")
    print("und dieses Werkzeug nochmals laufen lassen.")


if __name__ == "__main__":
    main()
