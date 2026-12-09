"""Die Lizenztexte der Bibliotheken im Bündel reisen mit (Punkt 782).

NeonPlan 3D baut three.js (MIT) und Lit (BSD-3-Clause) in seine Bündel und
lässt dabei jeden Vermerk weg (``legalComments: "none"`` in seinem
``frontend/build.mjs``). Beide Lizenzen verlangen den Urheber- und
Erlaubnisvermerk bei jeder Weitergabe, also auch beim Hub, beim Rad und im
Abbild. Der Text liegt deshalb als ``DRITTE-LIZENZEN.txt`` neben
``neonplan/`` - nicht darin: Dort ändert sich keine Datei, und die
Prüfsummen bleiben, was sie sind.

Diese Tests sehen nach, dass der Text da ist und dass seine Fassungen die
sind, die im Bündel stecken. Ob der Wortlaut mit dem Paket übereinstimmt,
kann nur ein Blick ins Paket zeigen (``npm pack three@0.186.1``); dafür
braucht es Netz, und das hat dieser Prüflauf nicht.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[2]
PAKET = WURZEL / "hub" / "homepilot" / "haus3d"
NEONPLAN = PAKET / "neonplan"
LIZENZEN = (PAKET / "DRITTE-LIZENZEN.txt").read_text(encoding="utf-8")
HERKUNFT = (PAKET / "HERKUNFT.md").read_text(encoding="utf-8")

#: Woran man im Bündel erkennt, welche Fassung einer Bibliothek darin
#: steckt: Lit meldet sie beim Start in eine globale Liste, three.js trägt
#: die Revision als Zeichenkette. Die Namen sind die der Pakete im Text.
LIT_MARKEN = {
    "lit-html": "litHtmlVersions",
    "lit-element": "litElementVersions",
    "@lit/reactive-element": "reactiveElementVersions",
}


def fassungen_im_buendel() -> dict[str, set[str]]:
    """Welche Fassung jeder Bibliothek in den Bündeln steckt - liest sie nur."""
    gefunden: dict[str, set[str]] = {name: set() for name in ("three", *LIT_MARKEN)}
    for buendel in sorted(NEONPLAN.glob("neonplan3d*.js")):
        text = buendel.read_text(encoding="utf-8")
        gefunden["three"].update(re.findall(r'__THREE__="([0-9]+)"', text))
        for name, marke in LIT_MARKEN.items():
            gefunden[name].update(
                re.findall(rf'{marke}\?\?=\[\]\)\.push\("([0-9.]+)"\)', text)
            )
    return gefunden


def test_die_lizenzen_von_three_und_lit_reisen_mit():
    """Der Fall: Der Bau des fremden Projekts wirft die Vermerke weg, und
    weder das Repo noch das Rad noch das Abbild nennt sie danach irgendwo."""
    # three.js: MIT - «shall be included in all copies or substantial portions».
    assert "three.js authors" in LIZENZEN
    assert "Permission is hereby granted, free of charge" in LIZENZEN
    assert "The above copyright notice and this permission notice shall be included" in LIZENZEN
    # Lit: BSD-3-Clause - «Redistributions in binary form must reproduce …».
    assert "Google LLC" in LIZENZEN
    assert "Redistribution and use in source and binary forms" in LIZENZEN
    assert "Redistributions in binary form must reproduce the above copyright notice" in LIZENZEN


def test_die_fassungen_im_lizenztext_sind_die_im_buendel():
    """Der Fall: Ein Auffrischen bringt three.js r187 oder Lit 3.4 ins
    Bündel, und der Text nennt weiter die alten Fassungen - er veraltete
    unbemerkt. So wird er rot, bevor das Auffrischen eingecheckt ist."""
    gefunden = fassungen_im_buendel()
    # Nichts gefunden hiesse: Die Erkennung passt nicht mehr zum Bündel -
    # und der Test prüfte nichts.
    for name, fassungen in gefunden.items():
        assert fassungen, f"{name}: im Bündel keine Fassung gefunden"
    for revision in gefunden["three"]:
        assert re.search(rf"\bthree 0\.{revision}\.[0-9]+\b", LIZENZEN), (
            f"three r{revision} steckt im Bündel, der Lizenztext nennt sie nicht"
        )
    for name in LIT_MARKEN:
        for fassung in gefunden[name]:
            assert f"{name} {fassung}" in LIZENZEN, (
                f"{name} {fassung} steckt im Bündel, der Lizenztext nennt sie nicht"
            )
    # lit selbst hat keine Marke; seine Fassung ist die von lit-html.
    for fassung in gefunden["lit-html"]:
        assert f"lit {fassung}" in LIZENZEN


def test_die_dritten_lizenzen_liegen_ausserhalb_von_neonplan():
    """Der Fall: Jemand legt den Text zu den fremden Dateien, und damit
    ändert sich ``neonplan/`` - der Ordner, der unverändert bleiben muss."""
    summen = json.loads((PAKET / "pruefsummen.json").read_text(encoding="utf-8"))
    assert "DRITTE-LIZENZEN.txt" not in summen["dateien"]
    assert not (NEONPLAN / "DRITTE-LIZENZEN.txt").exists()


def test_die_herkunft_nennt_die_dritten_lizenzen():
    """Wer HERKUNFT.md liest, erfährt, dass three.js und Lit im Bündel
    stecken und wo ihre Texte liegen - sonst sucht niemand danach."""
    assert "DRITTE-LIZENZEN.txt" in HERKUNFT
    assert "three.js" in HERKUNFT and "Lit" in HERKUNFT
    assert "BSD-3-Clause" in HERKUNFT


def test_die_anleitung_nennt_die_dritten_lizenzen():
    anleitung = (WURZEL / "docs" / "haus3d.md").read_text(encoding="utf-8")
    assert "DRITTE-LIZENZEN.txt" in anleitung
