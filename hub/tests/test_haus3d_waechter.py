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


#: Was kein Browser als Code ausführt: Stile, Daten, Text, Schriften, Bilder und
#: Python. Alles andere - ``.cjs``, ``.jsx``, ``.ts``, ``.htm``, ein ``.svg`` mit
#: ``<script>``, eine Datei ohne Endung - wird gelesen. Früher zählte eine
#: Liste der Endungen, die man *kennt* (``.js``, ``.mjs``, ``.html``); eine neue
#: Art Datei blieb damit ungesehen, obwohl die Doku «jede eigene Datei» sagt.
KEIN_CODE = frozenset(
    {
        ".css", ".json", ".md", ".txt", ".py", ".pyc",
        ".woff", ".woff2", ".ttf", ".otf",
        ".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".ico",
    }
)


def eigene_dateien(ordner: Path = PAKET) -> list[Path]:
    """Alles, was HomePilot hier selbst schreibt - nie das, was NeonPlan mitbringt
    (dessen Unverändertheit halten die Prüfsummen fest).

    Rekursiv und nach dem Ausschlussprinzip: Eine Ebene in ``haus3d/ebenen/``,
    ein Lader in einem Unterordner oder eine Datei mit ungewohnter Endung ist
    genauso eigener Code wie ``bruecke.js`` - ein flacher Glob oder eine Liste
    bekannter Endungen sähe sie nicht. Ausgenommen sind nur ``neonplan/`` und
    Dateien, die ein Browser nicht ausführt (``KEIN_CODE``)."""
    return [
        datei
        for datei in sorted(ordner.rglob("*"))
        if datei.is_file()
        and "neonplan" not in datei.relative_to(ordner).parts
        and datei.suffix.lower() not in KEIN_CODE
    ]


#: Lesen darf die Seite ihre Adresse nach Belieben. Alles andere an
#: ``location`` - ein Alias, ``Object.assign(location, …)``, eine Zerlegung,
#: ``location.assign`` - ist verdächtig und soll jemand ansehen.
LESEN = r"(?:href|pathname|search|hash|host|hostname|origin|protocol|port|reload)"

#: ``location = …``, ``window.location.href = …``, ``top.location['href'] = …``,
#: ``location.href += …`` - auch über mehrere Zeilen (``\s`` schliesst den
#: Zeilenumbruch ein) - und die Aufrufe, die dasselbe tun.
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

#: ``location`` (oder ``['location']``) in einer anderen Rolle als dem Lesen
#: einer Eigenschaft: als Wert weitergereicht, in einen Alias gelegt,
#: zerlegt. Danach kann eine Zuweisung an der Prüfung vorbeigehen
#: (``const ort = window.location; ort.href = x``).
ALIAS = re.compile(
    r"""
      (?:\blocation|\[\s*['"]location['"]\s*\])
      (?!\s*\.\s*""" + LESEN + r"""\b)
      (?!\s*[-+*/%|&^]?=(?!=))              # Zuweisungen findet ZUWEISUNG
      (?!\s*\.\s*(?:assign|replace)\s*\()
      (?!\w|-)
    """,
    re.VERBOSE,
)

#: Die einzigen Zuweisungen der Seite an ihre eigene Adresse: der Rückweg in
#: die App (``zurueck()``), beide auf feste Ziele. Verglichen wird der Teil bis
#: zum Gleichheitszeichen - wohin die Zuweisung zielt, hält
#: ``test_die_zwei_ziele_des_rueckwegs_sind_feste_adressen`` fest.
ERLAUBT = {"bruecke.js": ["location.href =", "location.href ="]}

#: Die festen Ziele selbst. Ändert jemand sie, soll er hier stehen bleiben und
#: fragen, ob das Ziel noch zur Zusage passt.
FESTE_ZIELE = (
    "const ZUR_APP_IM_BROWSER = new URL('../', SEITE).href;",
    "const ZUR_APP_AM_GERAET = 'homepilot://';",
)


def ohne_kommentare(text: str) -> str:
    """Der Text ohne Kommentare, Zeile für Zeile an derselben Stelle (rein).

    Kommentare werden durch Leerzeichen ersetzt, Zeilenumbrüche bleiben: Ein
    Kommentar darf von ``location.href = …`` erzählen, und Code hinter einem
    ``/* … */`` in derselben Zeile bleibt sichtbar (der alte Wächter sprang
    über jede Zeile, die mit ``/*`` begann). Zeichenketten werden erkannt,
    damit ``'http://…'`` nicht als Zeilenkommentar zählt; Regex-Literale
    nicht - ein Anführungszeichen darin könnte den Rest einer Datei
    verschlucken. Das ist ein Schutz vor Versehen, kein Beweis gegen
    Absicht."""
    aus: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        zeichen = text[i]
        zwei = text[i : i + 2]
        if zwei == "//":
            while i < n and text[i] != "\n":
                aus.append(" ")
                i += 1
        elif zwei == "/*":
            ende = text.find("*/", i + 2)
            ende = n if ende < 0 else ende + 2
            aus.extend(" " if c != "\n" else "\n" for c in text[i:ende])
            i = ende
        elif text.startswith("<!--", i):
            ende = text.find("-->", i + 4)
            ende = n if ende < 0 else ende + 3
            aus.extend(" " if c != "\n" else "\n" for c in text[i:ende])
            i = ende
        elif zeichen in "'\"`":
            aus.append(zeichen)
            i += 1
            while i < n and text[i] != zeichen:
                if text[i] == "\\" and i + 1 < n:
                    aus.append(text[i])
                    i += 1
                if text[i] == "\n" and zeichen != "`":
                    break
                aus.append(text[i])
                i += 1
            if i < n and text[i] == zeichen:
                aus.append(zeichen)
                i += 1
        else:
            aus.append(zeichen)
            i += 1
    return "".join(aus)


def zuweisungen(text: str) -> list[str]:
    """Jede Zuweisung an die Adresse, bis zum Gleichheitszeichen, mit
    zusammengezogenem Weissraum."""
    return [
        re.sub(r"\s+", " ", treffer.group(0))
        for treffer in ZUWEISUNG.finditer(ohne_kommentare(text))
    ]


def aliase(text: str) -> list[str]:
    """Jede Stelle, an der ``location`` mehr tut als gelesen zu werden."""
    sauber = ohne_kommentare(text)
    return [
        sauber[max(0, treffer.start() - 20) : treffer.end() + 20].replace("\n", " ")
        for treffer in ALIAS.finditer(sauber)
    ]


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
    text = datei.read_text(encoding="utf-8", errors="replace")
    gefunden = zuweisungen(text)
    assert gefunden == ERLAUBT.get(datei.name, []), (
        f"{datei.name} weist der Seite eine Adresse zu. Erlaubt ist nur der "
        f"Rückweg in die App (zurueck() in bruecke.js)."
    )
    assert aliase(text) == [], (
        f"{datei.name} reicht ``location`` weiter oder legt sie in einen Alias: "
        "Danach sieht der Wächter eine Zuweisung nicht mehr. Nur Eigenschaften "
        "lesen (location.href, .pathname, .search, .hash, .reload())."
    )


def test_die_zwei_ziele_des_rueckwegs_sind_feste_adressen():
    text = (PAKET / "bruecke.js").read_text(encoding="utf-8")
    for zeile in FESTE_ZIELE:
        assert text.count(zeile) == 1, zeile
    # Beide Zuweisungen stehen in zurueck() - nicht irgendwo, wo ein Wert aus
    # dem Hub oder aus der Adresse sie speisen könnte.
    koerper = text[text.index("function zurueck()") :]
    koerper = koerper[: koerper.index("\n}\n")]
    assert zuweisungen(koerper) == ERLAUBT["bruecke.js"]
    assert "location.href = ZUR_APP_IM_BROWSER;" in koerper
    assert "location.href = ZUR_APP_AM_GERAET;" in koerper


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
    assert len(zuweisungen(zeile)) == 1, zeile


@pytest.mark.parametrize(
    "text",
    [
        # Auf getrennte Zeilen verteilt - der alte Wächter las Zeile für Zeile.
        "location\n  .href\n  = adresse;",
        "window.location.href\n= adresse;",
        "location.assign(\n  adresse);",
        "window['location']\n  .replace(adresse);",
        # Code hinter einem Blockkommentar in derselben Zeile.
        "/* Rückweg */ location.href = adresse;",
        "/* a */ /* b */ window.location = adresse; // fertig",
    ],
)
def test_der_waechter_erkennt_auch_mehrzeilige_zuweisungen_und_code_hinter_kommentaren(text):
    assert len(zuweisungen(text)) == 1, text


@pytest.mark.parametrize(
    "text",
    [
        "const ort = window.location;\nort.href = adresse;",
        "const ort = location;",
        "Object.assign(location, { href: adresse });",
        "Object.assign(window.location, { href: adresse });",
        "const { href } = location;",
        "const { assign } = window.location;",
        "const weiter = location.assign;",
        "const ort = window['location'];",
        "with (location) { href = adresse; }",
        "go(location);",
    ],
)
def test_der_waechter_erkennt_aliase_und_die_zerlegung_der_adresse(text):
    """Danach sähe eine Zuweisung nicht mehr nach ``location`` aus - darum ist schon
    das Weiterreichen verdächtig."""
    assert aliase(text) != [], text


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
    assert aliase(zeile) == []


def test_ein_doppelter_schraegstrich_in_einer_zeichenkette_ist_kein_kommentar():
    """Sonst verschwände der Code dahinter - und mit ihm eine Zuweisung."""
    text = "const a = 'http://hub.local/'; location.href = a;"
    assert zuweisungen(text) == ["location.href ="]


def test_ein_kommentar_ueber_mehrere_zeilen_darf_von_zuweisungen_erzaehlen():
    text = "/*\n location.href = x;\n window.location = y;\n*/\nconst ok = 1;\n<!-- location = z; -->"
    assert zuweisungen(text) == []


def test_eine_neue_brueckendatei_kommt_von_selbst_in_die_wacht(tmp_path):
    """Wer neben ``bruecke.js`` eine Datei anlegt (eine Ebene, einen Lader), muss
    nicht an diesen Test denken: Die Suche ist ein Glob über den Ordner."""
    (tmp_path / "neonplan").mkdir()
    (tmp_path / "neonplan" / "fremd.js").write_text("location = 'x';", encoding="utf-8")
    neu = tmp_path / "wetterlage.js"
    neu.write_text("function los(a) {\n  window.location = a;\n}\n", encoding="utf-8")
    assert [datei.name for datei in eigene_dateien(tmp_path)] == ["wetterlage.js"]
    assert zuweisungen(neu.read_text(encoding="utf-8")) == ["location ="]


def test_auch_eine_datei_in_einem_unterordner_kommt_in_die_wacht(tmp_path):
    """Der Glob war flach: ``haus3d/ebenen/regen.js`` blieb ungesehen."""
    (tmp_path / "ebenen").mkdir()
    (tmp_path / "neonplan" / "tief").mkdir(parents=True)
    (tmp_path / "neonplan" / "tief" / "fremd.js").write_text("location = 'x';", encoding="utf-8")
    tief = tmp_path / "ebenen" / "regen.js"
    tief.write_text("location = a;", encoding="utf-8")
    assert [datei.relative_to(tmp_path).as_posix() for datei in eigene_dateien(tmp_path)] == [
        "ebenen/regen.js"
    ]


@pytest.mark.parametrize(
    "name",
    ["neu.cjs", "neu.jsx", "neu.ts", "neu.tsx", "neu.svg", "neu.htm", "neu.xhtml", "neu.js.map", "ohne_endung", "NEU.JS"],
)
def test_jede_eigene_datei_kommt_in_die_wacht_auch_mit_ungewohnter_endung(tmp_path, name):
    """Die Doku sagt «jede eigene Datei»; der Wächter las nur ``.js``, ``.mjs`` und
    ``.html``. Eine ``neu.cjs`` oder ein ``.svg`` mit ``<script>`` und
    ``location.href = …`` blieb grün."""
    datei = tmp_path / name
    datei.write_text('location.href = "x";', encoding="utf-8")
    assert [d.name for d in eigene_dateien(tmp_path)] == [name]
    assert zuweisungen(datei.read_text(encoding="utf-8")) == ["location.href ="]


def test_stile_daten_schriften_und_bilder_sind_kein_code_und_bleiben_aussen_vor(tmp_path):
    for name in ("a.css", "b.json", "c.md", "d.txt", "e.woff2", "f.png", "g.JPG", "h.py"):
        (tmp_path / name).write_bytes(b"\xff\xd8 location.href = 'x'")
    assert eigene_dateien(tmp_path) == []
