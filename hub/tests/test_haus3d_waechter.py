"""Wächter über alle Dateien des 3D-Hauses, die HomePilot selbst schreibt (Punkt 783).

Die Prüfungen in ``test_haus3d_paket.py`` lesen nur ``bruecke.js``. Was neben
ihr dazukommt (eigene Ebenen, eigene Brückendateien), sähe keine von ihnen -
und läuft doch im selben Skriptraum wie drei Megabyte fremder Code.

Der erste Wächter hier betrifft die Zusage «nichts verlässt das Haus» und
ihre ehrliche Grenze. Die Content-Security-Policy der Seite hält
**Verbindungen** auf (``fetch``, ``sendBeacon``, ``WebSocket``, Bilder,
Vorabruf) - gemessen am Prüfstand von Punkt 783 aber **nicht** das
Wegnavigieren der obersten Ebene: ``location.href = 'http://fremd/…'``
erreichte den fremden Server, und ``navigate-to`` gibt es in keinem
Browser. Gegen Navigation hilft nur, sie im Code nicht zu tun. Darum steht
hier fest, wo die Seite sich selbst eine neue Adresse zuweist: nirgends,
ausser an den zwei Stellen von ``zurueck()`` in ``bruecke.js``, und die
zielen auf feste Adressen.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

PAKET = Path(__file__).resolve().parents[1] / "homepilot" / "haus3d"


def eigene_dateien(ordner: Path = PAKET) -> list[Path]:
    """Alles, was HomePilot hier selbst schreibt - nie das, was NeonPlan mitbringt
    (dessen Unverändertheit halten die Prüfsummen fest)."""
    gefunden = [
        datei
        for muster in ("*.js", "*.mjs", "*.html")
        for datei in sorted(ordner.glob(muster))
    ]
    return [datei for datei in gefunden if "neonplan" not in datei.relative_to(ordner).parts]


#: ``location = …``, ``window.location.href = …``, ``top.location['href'] = …``,
#: ``location.href += …`` - und die Aufrufe, die dasselbe tun.
ZUWEISUNG = re.compile(
    r"""
      (?:\blocation|\[\s*['"]location['"]\s*\])            # location oder ['location']
      (?:\s*\.\s*(?:href|pathname|search|hash|host|hostname|protocol|port)
         |\s*\[[^\]]*\])?                                  # .href oder ['href']
      \s*[-+*/%|&^]?=(?!=)                                 # = (nicht ==, ===)
    | \blocation\s*\.\s*(?:assign|replace)\s*\(            # location.assign(…)
    | \[\s*['"]location['"]\s*\]\s*\.\s*(?:assign|replace)\s*\(
    """,
    re.VERBOSE,
)

#: Die einzigen Zuweisungen der Seite an ihre eigene Adresse: der Rückweg in
#: die App (``zurueck()``), beide auf feste Ziele.
ERLAUBT = {
    "bruecke.js": [
        "location.href = ZUR_APP_IM_BROWSER;",
        "location.href = ZUR_APP_AM_GERAET;",
    ]
}

#: Die festen Ziele selbst. Ändert jemand sie, soll er hier stehen bleiben und
#: fragen, ob das Ziel noch zur Zusage passt.
FESTE_ZIELE = (
    "const ZUR_APP_IM_BROWSER = new URL('../', SEITE).href;",
    "const ZUR_APP_AM_GERAET = 'homepilot://';",
)


def code_ohne_kommentare(text: str) -> list[tuple[int, str]]:
    """Zeilen ohne ganze Kommentarzeilen: (Zeilennummer, Zeile). Ein
    Kommentar darf von ``location.href = …`` erzählen."""
    zeilen = []
    im_block = False
    for nummer, zeile in enumerate(text.splitlines(), start=1):
        rest = zeile.strip()
        if im_block:
            if "*/" in rest:
                im_block = False
            continue
        if rest.startswith("/*"):
            im_block = "*/" not in rest
            continue
        if rest.startswith("//") or rest.startswith("*"):
            continue
        zeilen.append((nummer, rest))
    return zeilen


def zuweisungen(text: str) -> list[str]:
    return [zeile for _nummer, zeile in code_ohne_kommentare(text) if ZUWEISUNG.search(zeile)]


def test_die_wachtliste_nennt_die_bruecke_und_nie_den_ordner_des_fremden_codes():
    namen = {datei.name for datei in eigene_dateien()}
    assert "bruecke.js" in namen
    assert "seite.html" in namen
    assert all("neonplan" not in datei.relative_to(PAKET).parts for datei in eigene_dateien())


@pytest.mark.parametrize("datei", eigene_dateien(), ids=lambda d: d.name)
def test_keine_eigene_datei_weist_der_seite_eine_neue_adresse_zu_ausser_dem_rueckweg(datei):
    """Die Navigation der obersten Ebene hält keine CSP auf (gemessen): Sie ist
    der Weg, auf dem Kamerabilder, Belegung und Titel hinausgereicht werden
    könnten. Neue Brückendateien weisen nie eine Adresse zu; ``bruecke.js`` nur
    an den zwei Stellen des Rückwegs."""
    gefunden = zuweisungen(datei.read_text(encoding="utf-8"))
    assert gefunden == ERLAUBT.get(datei.name, []), (
        f"{datei.name} weist der Seite eine Adresse zu. Erlaubt ist nur der "
        f"Rückweg in die App (zurueck() in bruecke.js)."
    )


def test_die_zwei_ziele_des_rueckwegs_sind_feste_adressen():
    text = (PAKET / "bruecke.js").read_text(encoding="utf-8")
    for zeile in FESTE_ZIELE:
        assert text.count(zeile) == 1, zeile
    # Beide Zuweisungen stehen in zurueck() - nicht irgendwo, wo ein Wert aus
    # dem Hub oder aus der Adresse sie speisen könnte.
    koerper = text[text.index("function zurueck()") :]
    koerper = koerper[: koerper.index("\n}\n")]
    for zeile in ERLAUBT["bruecke.js"]:
        assert zeile in koerper


@pytest.mark.parametrize(
    "zeile",
    [
        "location.href = adresse;",
        "location = adresse;",
        "window.location = adresse;",
        "window.location.href=adresse;",
        "document.location.href = adresse;",
        "top.location.href = adresse;",
        "self.location.pathname = '/x';",
        "location['href'] = adresse;",
        "window['location'] = adresse;",
        "window['location'].href = adresse;",
        "location.href += '?x';",
        "location.assign(adresse);",
        "window.location.replace(adresse);",
        "window['location'].assign(adresse);",
        "location.hash = '#x';",
    ],
)
def test_der_waechter_erkennt_jede_art_der_adresszuweisung(zeile):
    """Ein Wächter, der nie rot wird, ist keiner: Das sind die Schreibweisen, die er
    treffen muss."""
    assert zuweisungen(zeile) == [zeile]


@pytest.mark.parametrize(
    "zeile",
    [
        "const SEITE = new URL('./', location.href);",
        "if (location.pathname + location.search === HEIM) return;",
        "if (location.hash !== '') return;",
        "const HEIM = SEITE.pathname + location.search;",
        "location.reload();",
        "history.replaceState(null, '', location.pathname + location.search);",
        "window.addEventListener('location-changed', ortGewechselt);",
        "const ziel = fremdesZiel(anker.href, location.href);",
        "// location.href = adresse;",
        "const ort = location.pathname;",
        "if (location.href === alt) {",
    ],
)
def test_der_waechter_laesst_das_lesen_der_adresse_in_ruhe(zeile):
    assert zuweisungen(zeile) == []


def test_eine_neue_brueckendatei_kommt_von_selbst_in_die_wacht(tmp_path):
    """Wer neben ``bruecke.js`` eine Datei anlegt (eine Ebene, einen Lader), muss
    nicht an diesen Test denken: Die Suche ist ein Glob über den Ordner."""
    (tmp_path / "neonplan").mkdir()
    (tmp_path / "neonplan" / "fremd.js").write_text("location = 'x';", encoding="utf-8")
    neu = tmp_path / "wetterlage.js"
    neu.write_text("function los(a) {\n  window.location = a;\n}\n", encoding="utf-8")
    assert [datei.name for datei in eigene_dateien(tmp_path)] == ["wetterlage.js"]
    assert zuweisungen(neu.read_text(encoding="utf-8")) == ["window.location = a;"]
