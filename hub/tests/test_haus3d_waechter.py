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


# ═══════════════════════════════════════════════════════════════════════════
# Punkt 784: Die Regeln für ALLE eigenen Brückendateien
# ═══════════════════════════════════════════════════════════════════════════
#
# Die Prüfungen in ``test_haus3d_paket.py`` lesen nur ``bruecke.js``. Die
# eigenen Erweiterungen (``buehne.js`` und was nach ihr kommt) laufen im
# selben Skriptraum und dürfen dasselbe nicht - und sie sollen **von selbst**
# unter die Prüfung fallen: ``eigene_dateien()`` sucht im Ordner, es gibt
# keine Liste, in die jemand eine neue Datei eintragen müsste (und vergessen
# könnte). Wer eine Regel brechen muss, schreibt die Ausnahme mit Zahl und
# Begründung in ``AUSNAHMEN`` - sichtbar im Diff, nicht still im Code.

#: Regel -> Muster auf dem Text ohne Kommentare (Zeichenketten bleiben stehen).
#: Jedes Muster hat einen Grund; steht er nicht dabei, ist die Regel zu breit.
REGELN: dict[str, re.Pattern[str]] = {
    # Text vom Hub (Namen, Meldungen) kommt als Text ins Dokument, nie als Markup;
    # die Richtlinie verbietet ``eval``, und ``Function`` ist dasselbe in grün.
    "markup": re.compile(
        r"\b(?:innerHTML|outerHTML|insertAdjacentHTML|srcdoc)\b|\bdocument\s*\.\s*write(?:ln)?\b"
        r"|\beval\s*\(|\bFunction\s*\(|\bnew\s+Function\b"
        # Dasselbe wie ``innerHTML``, nur anders geschrieben: ein Bereich oder ein
        # Parser, der aus Text Knoten baut (und ``setHTML`` der neuen Bereinigungs-Schnittstelle).
        r"|\bcreateContextualFragment\b|\bDOMParser\b|\bparseFromString\b|\bsetHTML(?:Unsafe)?\b"
        r"|\bset(?:Timeout|Interval)\s*\(\s*[`'\"]"
    ),
    # Anfragen gehen über ``anfrage()`` der Brücke - dort liegen Frist, Token im
    # Kopf und die Deutung von 401/403/429. Ein zweiter Weg hätte nichts davon.
    "netz": re.compile(
        r"\bfetch\s*\(|\bXMLHttpRequest\b|\bEventSource\b|\bsendBeacon\b|\bimportScripts\b"
        r"|\bnew\s+(?:Shared)?Worker\b|\bserviceWorker\b|\bWebSocket\b"
    ),
    # Navigation der obersten Ebene hält keine Richtlinie auf (Punkt 783).
    "navigation": re.compile(
        r"\bwindow\s*\.\s*open\b|\b(?:top|parent|self|window)\s*\.\s*(?:name|opener)\b"
        r"|\.\s*open\s*\(|\bpostMessage\s*\("
    ),
    # Ein Element, das beim Anhängen etwas lädt oder wegnavigiert.
    "element": re.compile(
        r"\b(?:createElement|createElementNS|el)\(\s*(?:[^,)]*,\s*)?['\"`]"
        r"(?:a|iframe|frame|script|link|form|object|embed|base|meta|img|video|audio|source|track|use)['\"`]"
        r"|\.\s*(?:src|href|srcdoc|action|formAction)\s*=(?!=)"
        r"|\.\s*setAttribute\(\s*['\"`](?:href|src|srcdoc|action|formaction|data|xlink:href|on\w+)['\"`]"
        r"|<\s*(?:script|iframe|object|embed|link|meta|base)\b"
    ),
    # Ein Token gehört in den Kopf der Anfrage, nie in eine Adresse.
    "token": re.compile(r"[?&]\w*token\s*=|[?&]zugang\s*=|\bsearchParams\b|\bURLSearchParams\b", re.I),
    # Nichts aus dem Browser-Speicher, das nicht in einer festen Liste steht.
    "speicher": re.compile(r"\b(?:localStorage|sessionStorage|indexedDB|caches|cookieStore)\b|\bdocument\s*\.\s*cookie\b"),
    # Rückschau in einem Muster: auf dem iPhone ab iOS 16.4, davor ein Syntaxfehler
    # beim Laden der ganzen Datei (und damit ein leeres Haus).
    "rueckschau": re.compile(r"\(\?<[=!]"),
    # Bezahltes bleibt gesperrt: nie ein Pack, nie eine Lizenz.
    "packs": re.compile(r"\bpacks/|\blicense/|\blicence/", re.I),
}

#: Die Namen aus dem Vertrag der gesperrten Erweiterungen. Sie kommen **nirgends**
#: vor - auch nicht in Kommentaren oder Zeichenketten: Eine Datei, die sie nennt,
#: antwortet auf sie oder ruft sie, und beides haben wir zugesagt zu lassen.
GESPERRTE_NAMEN = re.compile(
    r"\b(?:setWeather|setScreens|setSound|lookThrough|setAnchors|frame_source|pictures)\b"
    # ``camera-wall``, ``camera_wall``, ``cameraWall`` - so heisst der Vertrag in jeder
    # Schreibweise, in der man ihn als Bezeichner oder Nachricht antrifft.
    r"|(?i:camera[-_]?(?:look|wall))"
    r"|\bviewer\s*\.\s*(?:weather|screens|sound|anchors)\b",
)

#: Wie die bezahlten Erweiterungen heissen und wie NeonPlan seine gesperrten
#: Menüpunkte nennt. Wir haben eigene Namen; wer so beschriftet, nennt etwas,
#: das es hier nicht gibt. Die Packnamen zählen als Teil jeder Zeichenkette, die
#: Menüpunkte nur, wenn sie die ganze Beschriftung sind (``'Spur'`` ja,
#: ``'Spur der Ereignisse'`` nein).
#: Auch in den Schreibweisen, in denen man sie beim Abtippen findet: mit Bindestrich,
#: Leerzeichen oder zusammen, mit scharfem S, «Klang und Kino», «Klang + Kino».
PACKNAMEN = re.compile(
    r"Kamera[-\s_]*Cockpit|Bildschirme[-\s_]*live|Wetter[-\s_]*drau(?:ss|ß)en|Durchsagen[-\s_]*Modul"
    r"|Klang\s*(?:&|&amp;|und|and|\+)\s*Kino",
    re.I,
)
MENUEPUNKTE = re.compile(
    r"""(['"`])\s*(?:\S{1,3}\s+)?(?:Kameras|Spur|Wetter|Zeitreise|Durch die Kamera schauen|Durchsagen|Kino)\s*\1"""
)

#: Wo eine Datei eine Regel brechen darf, mit der erlaubten Zahl (und warum).
AUSNAHMEN: dict[str, dict[str, int]] = {
    # fetch: ``anfrage()`` selbst; WebSocket: die Leitung zum Hub (new + OPEN);
    # window.open: der Riegel, der Verweise nach aussen erst fragt (Überschreibung
    # und ``.bind``); element: die zwei Zuweisungen des Rückwegs (feste Ziele,
    # ``test_die_zwei_ziele_des_rueckwegs_sind_feste_adressen``) und der Anker, den
    # der Dateiknopf für den Download des Plans baut (``blob:``-Adresse);
    # Speicher: Merker der Sitzung und die App-Einstellungen; ``packs/``: die
    # eine Antwort «Liste leer» auf ``neonplan3d/packs/list``.
    "bruecke.js": {
        "netz": 3,
        "navigation": 2,
        "element": 4,
        "speicher": 6,
        "packs": 1,
    },
    # Der Speicher nur über ``lesen``/``speichern``, und die prüfen jeden
    # Schlüssel gegen ``SPEICHER_SCHLUESSEL`` (``test_..._speicher...``).
    "buehne.js": {"speicher": 2},
}


def eigene_liste() -> list[str]:
    """Die Dateinamen aus ``ERWEITERUNGEN`` in ``bruecke.js`` (rein, testbar)."""
    text = ohne_kommentare((PAKET / "bruecke.js").read_text(encoding="utf-8"))
    return re.findall(r"\['([a-z0-9_]+\.js)', \(\) => import\('\./[a-z0-9_]+\.js'\)\]", text)


def import_ziele(text: str) -> list[str]:
    """Wohin eine Datei importiert, ob dynamisch oder statisch (rein, testbar)."""
    sauber = ohne_kommentare(text)
    dynamisch = re.findall(r"\bimport\s*\(\s*([^)]*?)\s*\)", sauber)
    statisch = re.findall(r"^\s*(?:import|export)\b[^;\n]*?\bfrom\s*(['\"][^'\"]*['\"])", sauber, re.M)
    blank = re.findall(r"^\s*import\s*(['\"][^'\"]*['\"])", sauber, re.M)
    return dynamisch + statisch + blank


def verstoesse(name: str, text: str) -> list[str]:
    """Jede Verletzung der Regeln in einer eigenen Datei, als lesbare Zeile
    (rein, testbar). Die Ausnahmen aus ``AUSNAHMEN`` sind schon abgezogen:
    erlaubt ist genau die dort genannte Zahl, eine mehr ist ein Verstoss -
    und eine weniger auch, damit eine Ausnahme nicht stehen bleibt, wenn der
    Grund gegangen ist."""
    sauber = ohne_kommentare(text)
    gefunden: list[str] = []
    erlaubt = AUSNAHMEN.get(name, {})
    for regel, muster in REGELN.items():
        zahl = len(muster.findall(sauber))
        if zahl != erlaubt.get(regel, 0):
            gefunden.append(f"{regel}: {zahl}x, erlaubt {erlaubt.get(regel, 0)}x")
    for treffer in GESPERRTE_NAMEN.finditer(text):
        gefunden.append(f"gesperrter Name: {treffer.group(0)}")
    for treffer in PACKNAMEN.finditer(sauber):
        gefunden.append(f"Name einer Bezahl-Erweiterung: {treffer.group(0)}")
    for treffer in MENUEPUNKTE.finditer(sauber):
        gefunden.append(f"gesperrter Menüpunkt als Beschriftung: {treffer.group(0)}")
    erlaubt_importe = {f"'./{datei}'" for datei in eigene_liste()}
    if name == "bruecke.js":
        erlaubt_importe.add("'./neonplan/neonplan3d.js'")
    for ziel in import_ziele(text):
        if ziel not in erlaubt_importe:
            gefunden.append(f"Import ausserhalb der festen Liste: {ziel}")
    return gefunden


def test_die_regeln_sind_gesetzt_wie_die_liste_der_erweiterungen_es_will():
    """Die Liste in ``bruecke.js`` ist die feste Liste der eigenen Dateien: nicht
    leer, nur Namen ohne Pfad, und jede liegt als Datei neben der Brücke."""
    liste = eigene_liste()
    assert liste and len(set(liste)) == len(liste)
    for datei in liste:
        assert "/" not in datei
        assert (PAKET / datei).is_file(), datei


@pytest.mark.parametrize("datei", eigene_dateien(), ids=lambda d: d.name)
def test_keine_eigene_datei_bricht_die_regeln_der_brueckendateien(datei):
    """Der Wächter über alles, was HomePilot im Ordner des 3D-Hauses schreibt:
    kein Markup aus Text, kein zweiter Weg ins Netz, keine Navigation, kein
    Token in einer Adresse, kein Speicher ausserhalb der festen Liste, keine
    Namen der gesperrten Verträge, keine Beschriftung der Bezahl-Erweiterungen,
    Importe nur aus der festen Liste. ``seite.html`` wird mitgelesen: Dort
    zählt genau dasselbe, nur ohne ein Skript ausser der Brücke."""
    text = datei.read_text(encoding="utf-8", errors="replace")
    if datei.name == "seite.html":
        # Die Seite lädt die Brücke als Modul und sonst nichts; das prüft der
        # Test der Seite (``test_bruecke_seite_und_stil_laden_nichts_von_aussen``).
        text = re.sub(r"<script\b[^>]*\bsrc=\"bruecke\.js\"[^>]*>\s*</script>", "", text)
        text = re.sub(r"<link\b[^>]*\bhref=\"bruecke\.css\"[^>]*>", "", text)
        text = re.sub(r"<meta\b[^>]*>", "", text)
    assert verstoesse(datei.name, text) == []


@pytest.mark.parametrize(
    ("regel", "zeile"),
    [
        ("markup", "knoten.innerHTML = text;"),
        ("markup", "knoten.outerHTML = text;"),
        ("markup", "knoten.insertAdjacentHTML('beforeend', text);"),
        ("markup", "document.write(text);"),
        ("markup", "document.writeln(text);"),
        ("markup", "eval(text);"),
        ("markup", "const f = new Function('return 1');"),
        ("markup", "const f = Function('return 1');"),
        ("markup", "setTimeout('alarm()', 10);"),
        ("markup", "const f = bereich.createContextualFragment(text);"),
        ("markup", "const d = new DOMParser().parseFromString(text, 'text/html');"),
        ("markup", "knoten.setHTMLUnsafe(text);"),
        ("markup", "knoten.setHTML(text);"),
        ("netz", "const a = await fetch(adresse);"),
        ("netz", "const a = new XMLHttpRequest();"),
        ("netz", "const a = new WebSocket(adresse);"),
        ("netz", "const a = new EventSource(adresse);"),
        ("netz", "navigator.sendBeacon(adresse, daten);"),
        ("netz", "const w = new Worker(adresse);"),
        ("netz", "importScripts(adresse);"),
        ("netz", "navigator.serviceWorker.register(adresse);"),
        ("navigation", "window.open(adresse);"),
        ("navigation", "fenster.open(adresse);"),
        ("navigation", "window.name = daten;"),
        ("navigation", "parent.postMessage(daten, '*');"),
        ("element", "const a = document.createElement('a');"),
        ("element", "const f = document.createElement(\"iframe\");"),
        ("element", "const s = el('script', '', '');"),
        ("element", "bild.src = adresse;"),
        ("element", "anker.href = adresse;"),
        ("element", "knoten.setAttribute('href', adresse);"),
        ("element", "knoten.setAttribute('onclick', code);"),
        ("element", "const t = '<iframe src=x>';"),
        ("token", "const a = '/api/x?token=' + token;"),
        ("token", "const a = '/api/x?foo=1&access_token=' + token;"),
        ("token", "const a = '/api/x?zugang=' + code;"),
        ("token", "const a = new URL(adresse).searchParams;"),
        ("token", "const a = new URLSearchParams({ x });"),
        ("speicher", "localStorage.setItem('x', 'y');"),
        ("speicher", "sessionStorage.getItem('x');"),
        ("speicher", "indexedDB.open('x');"),
        ("speicher", "document.cookie = 'x=1';"),
        ("rueckschau", "const m = /(?<=a)b/;"),
        ("rueckschau", "const m = /(?<!a)b/;"),
        ("packs", "anfrage('neonplan3d/packs/install');"),
        ("packs", "anfrage('neonplan3d/license/get');"),
    ],
)
def test_der_waechter_erkennt_jede_art_der_verletzung(regel, zeile):
    """Ein Wächter, der nie rot wird, ist keiner: Jede Zeile hier ist eine
    Schreibweise, die er treffen muss - in einer Datei ohne Ausnahme."""
    gefunden = verstoesse("neu.js", zeile)
    assert any(eintrag.startswith(regel) for eintrag in gefunden), (zeile, gefunden)


@pytest.mark.parametrize(
    "zeile",
    [
        "const a = viewer.weather;",
        "const a = viewer.screens;",
        "window.setWeather(x);",
        "api.setScreens(x);",
        "api.setSound(x);",
        "api.lookThrough(x);",
        "api.setAnchors(x);",
        "if (art === 'camera-look') return;",
        "if (art === 'camera-wall-add') return;",
        # Der Vertragsname in den anderen Schreibweisen (Bezeichner, Nachrichtenart).
        "const q = camera_wall;",
        "const q = cameraWall;",
        "const q = camera_look;",
        "const q = cameraLook;",
        "const q = CAMERA_WALL;",
        "const a = frame_source;",
        "const a = pictures;",
        "// camera-look steht im Vertrag der gesperrten Erweiterung",
        "/* setWeather */",
    ],
)
def test_die_namen_der_gesperrten_vertraege_kommen_in_keiner_eigenen_datei_vor(zeile):
    """Auch im Kommentar: Wer sie nennt, antwortet auf sie oder ruft sie."""
    gefunden = verstoesse("neu.js", zeile)
    assert any(eintrag.startswith("gesperrter Name") for eintrag in gefunden), (zeile, gefunden)


@pytest.mark.parametrize(
    "zeile",
    [
        "const t = 'Kamera-Cockpit';",
        "const t = 'Bildschirme live';",
        "const t = `Wetter draussen`;",
        "const t = 'Durchsagen-Modul';",
        "const t = 'Klang & Kino';",
        "const t = 'Klang &amp; Kino';",
        # Abgewandelte Schreibweisen: ohne Bindestrich, zusammen, mit «und», scharfem S.
        "const t = 'Kamera Cockpit';",
        "const t = 'KameraCockpit';",
        "const t = 'Kamera_Cockpit';",
        "const t = 'Bildschirme Live';",
        "const t = 'Bildschirme-live';",
        "const t = 'Wetter-draussen';",
        "const t = 'Wetter draußen';",
        "const t = 'Durchsagen Modul';",
        "const t = 'Durchsagenmodul';",
        "const t = 'Klang und Kino';",
        "const t = 'Klang + Kino';",
        "const t = 'Klang&Kino';",
        "const t = 'Das Kamera-Cockpit öffnen';",
        "const t = 'Kameras';",
        "const t = 'Spur';",
        "const t = 'Wetter';",
        "const t = 'Zeitreise';",
        "const t = '🔒 Zeitreise';",
        "const t = 'Durch die Kamera schauen';",
        # Die Durchsage (Punkt 788) heisst im Singular; der Plural ist der Menüpunkt der Bezahl-Erweiterung.
        "const t = 'Durchsagen';",
        "const t = '📢 Durchsagen';",
        # Der Klang (Punkt 789) heisst «Klang»; «Kino» allein war der halbe Name der Bezahl-Erweiterung.
        "const t = 'Kino';",
        "const t = '🎬 Kino';",
    ],
)
def test_keine_beschriftung_traegt_den_namen_einer_bezahl_erweiterung(zeile):
    """Entscheid des Nutzers: eigene Namen («Kamerablick», «Wetterlage», «Klang»),
    nie die der Bezahl-Erweiterungen und nie die gesperrten Menüpunkte von
    NeonPlan. Die Packnamen zählen auch mitten in einer Zeichenkette, die
    Menüpunkte nur als ganze Beschriftung."""
    gefunden = verstoesse("neu.js", zeile)
    assert any("Bezahl-Erweiterung" in e or "Menüpunkt" in e for e in gefunden), (zeile, gefunden)


@pytest.mark.parametrize(
    "zeile",
    [
        "const t = 'Kamerablick';",
        "const t = 'Zuletzt bewegt';",
        "const t = 'Wetterlage';",
        "const t = 'Durchsage';",
        "const t = 'Klang';",
        "const t = 'Kinderzimmer';",
        "const t = 'Wohnzimmer Kino Ecke';",
        "const t = 'Spur der Ereignisse';",
        "const t = 'HomePilot';",
        "// Kamera-Cockpit nennt NeonPlan seine Erweiterung - bei uns «Kamerablick».",
        "const a = anfrage('/api/haus3d/stand');",
        "const a = location.pathname;",
        "const k = document.createElement(tag);",
        "knoten.style.cssText = css;",
        "knoten.setAttribute('data-hp-ebene', name);",
        "knoten.setAttribute('aria-pressed', 'true');",
        "const m = import('./buehne.js');",
    ],
)
def test_der_waechter_laesst_unverfaengliches_in_ruhe(zeile):
    """Die Gegenprobe: Was die Erweiterungen täglich tun, bleibt grün. Ein
    Kommentar darf die Namen der Bezahl-Erweiterungen erwähnen (er sagt, was
    wir anders nennen), eine Beschriftung nicht."""
    assert verstoesse("neu.js", zeile) == [], zeile


@pytest.mark.parametrize(
    ("text", "ziel"),
    [
        ("const m = import('./neonplan/neonplan3d.js');", "'./neonplan/neonplan3d.js'"),
        ("const m = import(adresse);", "adresse"),
        ("const m = import('https://fremd/x.js');", "'https://fremd/x.js'"),
        ("const m = import('./../x.js');", "'./../x.js'"),
        ("import { a } from './unbekannt.js';", "'./unbekannt.js'"),
        ("export * from 'https://fremd/x.js';", "'https://fremd/x.js'"),
        ("import './unbekannt.js';", "'./unbekannt.js'"),
    ],
)
def test_ein_import_ausserhalb_der_festen_liste_ist_ein_verstoss(text, ziel):
    """Dynamische Importe nur aus der festen Liste - und in den Dateien neben
    der Brücke nicht einmal NeonPlan selbst (das lädt nur ``bruecke.js``)."""
    gefunden = verstoesse("neu.js", text)
    assert f"Import ausserhalb der festen Liste: {ziel}" in gefunden, gefunden


def test_ein_import_aus_der_festen_liste_ist_erlaubt():
    erste = eigene_liste()[0]
    assert verstoesse("neu.js", f"const m = import('./{erste}');") == []
    assert verstoesse("neu.js", f"import {{ x }} from './{erste}';") == []


def test_eine_neue_datei_mit_verstoss_faellt_von_selbst_durch(tmp_path):
    """Die Probe, auf die es ankommt: Eine Wegwerf-Datei, die gegen die Regeln
    verstösst, wird vom Glob gefunden und ist rot - ohne dass jemand sie
    irgendwo eintragen müsste. Die saubere Nachbarin bleibt grün."""
    (tmp_path / "neonplan").mkdir()
    (tmp_path / "neonplan" / "fremd.js").write_text("eval(x); fetch(y);", encoding="utf-8")
    (tmp_path / "sauber.js").write_text("export const a = 1;\n", encoding="utf-8")
    (tmp_path / "boese.js").write_text(
        "export async function los(t) {\n  knoten.innerHTML = t;\n  await fetch('/x?token=' + t);\n}\n",
        encoding="utf-8",
    )
    ergebnis = {
        datei.name: verstoesse(datei.name, datei.read_text(encoding="utf-8"))
        for datei in eigene_dateien(tmp_path)
    }
    assert ergebnis["sauber.js"] == []
    assert any(e.startswith("markup") for e in ergebnis["boese.js"])
    assert any(e.startswith("netz") for e in ergebnis["boese.js"])
    assert any(e.startswith("token") for e in ergebnis["boese.js"])
    assert "fremd.js" not in ergebnis


def test_eine_ausnahme_die_nicht_mehr_gebraucht_wird_faellt_auf():
    """Die Zahlen in ``AUSNAHMEN`` gelten genau: Verschwindet der Grund (die
    Stelle in ``bruecke.js`` ist weg), bleibt die Ausnahme sonst als offene Tür
    für die nächste Zeile derselben Art stehen."""
    text = (PAKET / "bruecke.js").read_text(encoding="utf-8")
    assert verstoesse("bruecke.js", text) == []
    # Ohne die einzige Anfrage-Stelle: Die Ausnahme «netz: 3» wäre zu weit.
    ohne = text.replace("await fetch(adresse, {", "await anfragen(adresse, {", 1)
    assert any(e.startswith("netz") for e in verstoesse("bruecke.js", ohne))


def test_buehne_fasst_den_speicher_nur_ueber_lesen_und_speichern_an():
    """``buehne.js`` hat genau zwei Zugriffe (``getItem`` in ``lesen``, ``setItem``
    in ``speichern``), und beide prüfen den Schlüssel gegen die feste Liste
    vor dem Zugriff."""
    text = ohne_kommentare((PAKET / "buehne.js").read_text(encoding="utf-8"))
    assert len(re.findall(r"\blocalStorage\b", text)) == 2
    for funktion in ("lesen", "speichern"):
        rumpf = text[text.index(f"export function {funktion}(") :]
        rumpf = rumpf[: rumpf.index("\n}\n")]
        assert rumpf.index("schluesselPruefen(schluessel)") < rumpf.index("localStorage")
