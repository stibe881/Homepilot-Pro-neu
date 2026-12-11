"""Der Bau verwendet Schichten wieder - und zwar die richtigen (Punkt 770).

Gemeldet: «Es dauert sehr lange, wenn ich auf den Update-Knopf klicke.»
Jeder Lauf installierte sämtliche Pakete neu, für Hub und App, auch für
eine einzige geänderte Zeile: Das Hub-Abbild entstand mit ``--no-cache``,
und in beiden Bau-Rezepten stand der Code VOR der Installation - womit
jede Änderung am Code die teure Schicht ungültig machte.

Die Reihenfolge ist das Ganze: Wer später eine COPY-Zeile nach oben
schiebt, macht jedes Update wieder minutenlang, und nichts wird rot.
Deshalb liest dieser Test die Rezepte als Text.
"""

from __future__ import annotations

import re
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[2]
DOCKERFILE = (WURZEL / "hub" / "Dockerfile").read_text(encoding="utf-8")
SKRIPT = (WURZEL / "deploy" / "rebuild-hub.sh").read_text(encoding="utf-8")


def befehle(text: str) -> str:
    """Das Rezept ohne Kommentarzeilen (rein) - dort stehen die alten Fehler beschrieben."""
    return "\n".join(z for z in text.splitlines() if not z.lstrip().startswith("#"))


def test_der_code_kommt_im_hub_abbild_nach_den_paketen():
    rezept = befehle(DOCKERFILE)
    pakete = rezept.index('pip install --no-cache-dir ".[')
    code = rezept.index("COPY homepilot ./homepilot")
    assert pakete < code, "Der Code steht wieder vor den Paketen - jede Zeile Code baut alle neu"
    # Und danach wird das echte Paket über den Platzhalter gelegt.
    assert "--no-deps" in rezept[code:]


def test_pakete_und_yt_dlp_veralten_trotz_der_schichten_nicht():
    """Wiederverwendet heisst sonst: für immer der Stand des ersten Baus."""
    rezept = befehle(DOCKERFILE)
    assert rezept.index("ARG PAKETE_STAND") < rezept.index("apt-get install")
    assert rezept.index("ARG YTDLP_STAND") < rezept.index('--upgrade "yt-dlp')
    assert '--build-arg "PAKETE_STAND=$(date +%Y-%m)"' in SKRIPT
    assert '--build-arg "YTDLP_STAND=$(date +%F)"' in SKRIPT


def test_ohne_cache_baut_das_skript_nur_noch_auf_wunsch():
    skript = befehle(SKRIPT)
    assert "docker build --no-cache" not in skript
    assert 'HOMEPILOT_NO_CACHE:-0}" = "1"' in skript


def test_die_app_installiert_ihre_pakete_vor_dem_code():
    rezept = re.search(r"FROM node:.*?\nDOCKERFILE", SKRIPT, re.DOTALL)
    assert rezept, "Das Rezept für die App-Abhängigkeiten fehlt im Skript"
    zeilen = befehle(rezept.group(0))
    assert (
        zeilen.index("COPY package.json package-lock.json ./")
        < zeilen.index("RUN npm ci")
        < zeilen.index("COPY . .")
    )
