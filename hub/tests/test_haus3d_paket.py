"""Was das 3D-Haus mitliefert, ist das, was es zu sein vorgibt (Punkt 782).

Unter ``hub/homepilot/haus3d/neonplan/`` liegen drei Megabyte fremder,
verkleinerter Code: die gebaute Oberfläche von NeonPlan 3D. Er läuft auf
der Herkunft der Web-App und kann mit den Rechten des angemeldeten
Benutzers die Schnittstelle rufen. Lesen kann ihn niemand - also hält
dieser Test fest, woran sich das Vertrauen sonst nicht festmachen liesse:

  - **Unverändert.** Jede Datei trägt die Prüfsumme, die
    ``scripts/neonplan_holen.py`` beim Holen geschrieben hat. Wer im Bündel
    «nur schnell» eine Stelle anpasst, oder wem ein Werkzeug die
    Zeilenenden umschreibt, macht diesen Test rot.
  - **Nichts dazu, nichts weg.** Eine Datei ohne Prüfsumme im Ordner wäre
    ausgelieferter Code, den nie jemand geholt hat.
  - **Die Brücke hält ihre vier Versprechen als Text**: kein Token in einer
    Adresse, kein Inline-Skript, nichts von aussen, nichts Bezahltes
    freigeschaltet. Das laufende Bild prüft das genauer - aber dieser Test
    läuft bei jedem Push, und das laufende Bild nicht.

Ein Auffrischen der Oberfläche ändert ``pruefsummen.json`` und die Bündel
im selben Commit; der Test bleibt grün, und der Diff zeigt, dass es
geschehen ist.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import pytest

WURZEL = Path(__file__).resolve().parents[2]
PAKET = WURZEL / "hub" / "homepilot" / "haus3d"
NEONPLAN = PAKET / "neonplan"
SUMMEN = json.loads((PAKET / "pruefsummen.json").read_text(encoding="utf-8"))
BRUECKE = (PAKET / "bruecke.js").read_text(encoding="utf-8")
SEITE = (PAKET / "seite.html").read_text(encoding="utf-8")
STIL = (PAKET / "bruecke.css").read_text(encoding="utf-8")
HERKUNFT = (PAKET / "HERKUNFT.md").read_text(encoding="utf-8")

#: Womit eine Datei beginnt, die Git LFS nur als Verweis ausgecheckt hat.
LFS_ZEIGER = b"version https://git-lfs.github.com/spec/"

#: Die einzige Adresse mit Schema, die in der Brücke stehen darf: der
#: Namensraum von SVG. Er wird nie geladen - ``createElementNS`` braucht ihn
#: als Namen.
SVG_NAMENSRAUM = "http://www.w3.org/2000/svg"


def _holen():
    pfad = WURZEL / "scripts" / "neonplan_holen.py"
    spec = importlib.util.spec_from_file_location("neonplan_holen", pfad)
    assert spec is not None and spec.loader is not None
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


holen = _holen()


def ausgeliefert() -> dict[str, Path]:
    """Jede Datei unter ``neonplan/``, nach ihrem Pfad mit Schrägstrichen."""
    return {
        p.relative_to(NEONPLAN).as_posix(): p for p in sorted(NEONPLAN.rglob("*")) if p.is_file()
    }


def ohne_kommentare(html: str) -> str:
    """Die Seite ohne ihre Kommentare (rein) - dort steht der Fehler beschrieben."""
    return re.sub(r"<!--.*?-->", "", html, flags=re.DOTALL)


def adressen(text: str) -> set[str]:
    """Alles, was wie eine Adresse mit Rechner aussieht (rein).

    Auch die Form ohne Schema (``//rechner/pfad``) - der Browser lädt sie
    genauso von aussen. Zeilenkommentare beginnen ebenfalls mit zwei
    Schrägstrichen, aber dahinter steht ein Leerzeichen und kein Rechner.
    """
    mit_schema = set(re.findall(r"\b[a-z][a-z0-9+.\-]*://[^\s'\"`<>)]+", text))
    ohne_schema = set(re.findall(r"""(?<=['"`(=\s])//[A-Za-z0-9][^\s'"`<>)]*""", text))
    return mit_schema | ohne_schema


# ── Die mitgelieferte Oberfläche ────────────────────────────────────────────


def test_im_ordner_liegt_genau_was_die_pruefsummen_nennen():
    """Der Fall: Jemand legt eine Datei dazu (oder eine fällt beim
    Zusammenführen weg). Dazugelegtes wäre Code, den der Hub ausliefert,
    ohne dass ihn je jemand aus der Quelle geholt hat."""
    assert set(ausgeliefert()) == set(SUMMEN["dateien"])


def test_jede_mitgelieferte_datei_ist_byte_fuer_byte_die_aus_der_quelle():
    """«Unverändert» ist die Zusage aus Entscheid 1 - hier ist sie geprüft
    statt behauptet."""
    abweichend = [
        name
        for name, pfad in ausgeliefert().items()
        if hashlib.sha256(pfad.read_bytes()).hexdigest() != SUMMEN["dateien"].get(name)
    ]
    assert abweichend == [], (
        "Geändert gegenüber pruefsummen.json - die Oberfläche wird nur als Ganzes "
        "aufgefrischt (scripts/neonplan_holen.py), nie von Hand angepasst"
    )


def test_die_neun_buendel_sind_alle_da():
    """Das Hauptbündel lädt die anderen erst bei Bedarf nach: Fehlt eines,
    fällt das nicht beim Öffnen auf, sondern erst beim Tipp auf «Bearbeiten»."""
    buendel = sorted(n for n in SUMMEN["dateien"] if n.endswith(".js"))
    assert buendel == [
        "neonplan3d-3d.js",
        "neonplan3d-card-editor.js",
        "neonplan3d-editor.js",
        "neonplan3d-fun.js",
        "neonplan3d-locate.js",
        "neonplan3d-osm.js",
        "neonplan3d-timetravel.js",
        "neonplan3d-voice.js",
        "neonplan3d.js",
    ]


def test_die_lizenzen_reisen_mit():
    """MIT verlangt, dass der Text mitreist; die Schriften stehen unter der
    OFL, die Symbole der Brücke unter Apache-2.0 - dasselbe."""
    lizenz = (NEONPLAN / "LICENSE").read_text(encoding="utf-8")
    assert "MIT License" in lizenz
    assert "Permission is hereby granted, free of charge" in lizenz
    for schrift in ("bricolage-grotesque", "figtree"):
        assert (NEONPLAN / "fonts" / f"{schrift}.woff2").is_file()
        text = (NEONPLAN / "fonts" / f"{schrift}-LICENSE.txt").read_text(encoding="utf-8")
        assert "SIL Open Font License" in text
    symbole = (PAKET / "SYMBOLE-LIZENZ.txt").read_text(encoding="utf-8")
    assert "Pictogrammers Free License" in symbole
    assert "Apache License" in symbole and "Version 2.0, January 2004" in symbole


def test_keine_datei_ist_nur_ein_lfs_zeiger():
    """Ein Klon ohne Git LFS checkt statt der Datei drei Zeilen Text aus.
    Die Prüfsumme stimmte dann sogar - mit sich selbst."""
    zeiger = [n for n, p in ausgeliefert().items() if p.read_bytes()[:64].startswith(LFS_ZEIGER)]
    assert zeiger == []
    assert all(p.stat().st_size > 0 for p in ausgeliefert().values())
    # Das Hauptbündel ist gebauter Code und kein Platzhalter.
    assert (NEONPLAN / "neonplan3d.js").stat().st_size > 100_000


def test_der_sprachordner_bleibt_draussen():
    """Deutsch und Englisch stecken im Bündel, und die Brücke gibt nur diese
    beiden heraus. Die 28 Sprachdateien würde nie jemand laden."""
    assert not (NEONPLAN / "lang").exists()
    assert not [n for n in ausgeliefert() if n.startswith("lang/") or n.endswith(".json")]


def test_nichts_aus_der_vorschau_des_fremden_repos_ist_mitgekommen():
    """Die Vorschau dort (``preview/index.html``) schaltet mit einem
    erfundenen Pack alles Bezahlte frei. Aus dem fremden Repo kommt nur die
    gebaute Oberfläche - keine Seite, kein Pack."""
    assert not [n for n in ausgeliefert() if n.endswith((".html", ".fp3dpack"))]
    for name, pfad in ausgeliefert().items():
        if name.endswith(".js"):
            assert "demo.pro" not in pfad.read_text(encoding="utf-8"), name


def test_die_fassung_in_den_pruefsummen_ist_die_im_buendel():
    """Der Hub nennt die Fassung im Stand, die Herkunft nennt sie im Text -
    beide lesen sie von hier. Sie soll die sein, die wirklich läuft."""
    fassung = SUMMEN["fassung"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", fassung)
    assert fassung in (NEONPLAN / "neonplan3d.js").read_text(encoding="utf-8")
    assert re.fullmatch(r"[0-9a-f]{40}", SUMMEN["commit"])
    assert SUMMEN["quelle"] == "https://github.com/mastershort/neonplan3d"


def test_die_herkunft_nennt_was_wirklich_ausgeliefert_wird():
    """Die Datei für Menschen und die Datei für den Test dürfen nicht
    auseinanderlaufen - sonst steht in der einen ein Commit, den es im
    Ordner nicht mehr gibt."""
    assert SUMMEN["commit"] in HERKUNFT
    assert f"Fassung: {SUMMEN['fassung']}" in HERKUNFT
    assert SUMMEN["quelle"] in HERKUNFT
    assert "unverändert" in HERKUNFT
    assert "python3 -I scripts/neonplan_holen.py" in HERKUNFT
    assert "@mdi/js" in HERKUNFT and "Apache-2.0" in HERKUNFT


def test_die_paketdaten_nehmen_das_3d_haus_mit():
    """Der Fall: Aus dem Arbeitsbaum läuft alles, im Abbild antwortet
    ``/haus3d/`` mit 404 - ``pip install .`` nimmt ohne diesen Eintrag nur
    Python-Dateien mit."""
    projekt = tomllib.loads((WURZEL / "hub" / "pyproject.toml").read_text(encoding="utf-8"))
    daten = projekt["tool"]["setuptools"]["package-data"]["homepilot"]
    assert "haus3d/**/*" in daten
    assert "changes.txt" in daten


# ── Die drei Fenster ────────────────────────────────────────────────────────


def stille_fenster() -> dict[str, str]:
    """Die Schlüssel, die die Brücke vor dem Laden setzt, samt Wert."""
    block = re.search(r"const STILLE_FENSTER = \[(.*?)\n\];", BRUECKE, re.DOTALL)
    assert block, "STILLE_FENSTER fehlt in bruecke.js"
    return dict(re.findall(r"\['([^']+)',\s*'([^']*)'\]", block.group(1)))


def test_die_bruecke_stellt_genau_die_drei_fenster_ab():
    assert stille_fenster() == {
        "neonplan3d.news.fun_gifts_winter_2026": "never",
        "neonplan3d.mapStart": "0",
        "neonplan3d.starAsk": "0",
    }


def test_die_drei_stillen_fenster_gibt_es_im_buendel_noch():
    """Der Fall: Eine neue Fassung bringt eine neue Aktion mit neuer Kennung
    (die jetzige trägt «winter_2026» im Namen). Der Schlüssel der Brücke
    träfe dann nichts mehr, und im Haus ginge über dem Grundriss wieder ein
    Fenster «Kostenloses Konto anlegen» auf, das jeden Tipp abfängt.

    Das Bündel setzt den ersten Schlüssel aus Vorsilbe und Kennung
    zusammen - deshalb werden die beiden Teile einzeln gesucht."""
    alles = "".join(
        p.read_text(encoding="utf-8") for n, p in ausgeliefert().items() if n.endswith(".js")
    )
    vorsilbe = "neonplan3d.news."
    for schluessel in stille_fenster():
        if schluessel.startswith(vorsilbe):
            assert vorsilbe in alles, vorsilbe
            assert schluessel.removeprefix(vorsilbe) in alles, schluessel
        else:
            assert schluessel in alles, schluessel
    for schluessel in stille_fenster():
        assert schluessel in HERKUNFT, f"{schluessel} fehlt in HERKUNFT.md"


# ── Brücke und Seite ────────────────────────────────────────────────────────


def test_die_bruecke_schaltet_nichts_bezahltes_frei():
    """Entscheid 2. Die Vorschau des fremden Repos tut es mit einem Pack
    namens «demo.pro»; nichts davon gehört hierher."""
    for text in (BRUECKE, SEITE):
        assert "demo.pro" not in text
        assert "fp3dpack" not in text
    # Was immer der Hub auf «packs/list» antwortet: Die Brücke gibt leer weiter.
    assert "packs: []" in BRUECKE


def test_das_token_steht_in_keiner_adresse():
    """Entscheid 8. Eine Adresse landet im Verlauf, im Zugriffsprotokoll
    jedes Proxys und im Referer - ein Kopf und eine WebSocket-Nachricht
    nicht."""
    for text in (BRUECKE, SEITE):
        assert not re.search(r"[?&]token=", text)
        assert not re.search(r"[?&]zugang=", text)
        assert "access_token" not in text
    assert "searchParams" not in BRUECKE
    assert "Authorization" in BRUECKE and "Bearer " in BRUECKE


def test_die_bruecke_legt_den_zugang_nie_dauerhaft_ab():
    """Auf einem geteilten Gerät liefe das 3D-Haus sonst nach dem Abmelden
    als die vorige Person weiter. In ``localStorage`` schreibt die Brücke
    nur die Schlüssel der drei Fenster."""
    geschrieben = re.findall(r"localStorage\.setItem\(([^)]*)\)", BRUECKE)
    assert geschrieben == ["schluessel, wert"]
    assert "document.cookie" not in BRUECKE


def test_die_seite_hat_kein_inline_skript():
    """Die Seite läuft unter ``script-src 'self'``. Ein Inline-Skript bliebe
    stumm - und wer deswegen die Richtlinie lockert, baut die Sicherung
    gegen gespeicherte Inhalte aus Plan und Sicherung aus."""
    seite = ohne_kommentare(SEITE)
    skripte = re.findall(r"<script\b([^>]*)>(.*?)</script>", seite, re.DOTALL | re.IGNORECASE)
    assert skripte == [(' type="module" src="bruecke.js"', "")]
    assert not re.search(r"\son[a-z]+\s*=", seite, re.IGNORECASE), "Ereignis-Attribut in der Seite"
    assert "javascript:" not in seite.lower()
    assert "<base" not in seite.lower()
    assert "<iframe" not in seite.lower()


def test_die_bruecke_fuehrt_keinen_text_als_code_aus():
    """Dasselbe von der anderen Seite: Die Richtlinie verbietet ``eval``, und
    Text vom Hub (Namen, Meldungen) kommt als Text ins Dokument, nicht als
    Markup."""
    for verboten in ("eval(", "new Function", "innerHTML", "outerHTML", "insertAdjacentHTML"):
        assert verboten not in BRUECKE, verboten
    assert "document.write" not in BRUECKE


def test_bruecke_seite_und_stil_laden_nichts_von_aussen():
    """Entscheid 3. Was hier stünde, lüde der Browser - oder die
    Content-Security-Policy hielte es auf, und ein Stück der Seite fehlte."""
    assert adressen(BRUECKE) - {SVG_NAMENSRAUM, "homepilot://"} == set()
    assert adressen(ohne_kommentare(SEITE)) == set()
    assert adressen(STIL) == set()
    assert "@import" not in STIL
    quellen = re.findall(r"""\b(?:src|href)\s*=\s*["']([^"']*)["']""", ohne_kommentare(SEITE))
    assert sorted(quellen) == ["bruecke.css", "bruecke.js"]
    # Geladen wird genau ein Modul, und zwar das mitgelieferte.
    assert re.findall(r"\bimport\(([^)]*)\)", BRUECKE) == ["'./neonplan/neonplan3d.js'"]
    assert not re.search(r"^\s*import\s", BRUECKE, re.MULTILINE)


def test_die_seite_traegt_den_titel_und_die_plaetze_der_bruecke():
    """Die Brücke sucht ihre Plätze über diese Kennungen - fehlt eine, steht
    das Haus ohne Meldezeile da und schweigt bei jedem Fehler."""
    assert "<title>3D-Haus · HomePilot</title>" in SEITE
    assert 'name="viewport"' in SEITE
    for kennung in ("haus", "tafel", "tafel-titel", "tafel-text", "tafel-knoepfe", "meldungen"):
        assert f'id="{kennung}"' in SEITE, kennung
        assert f"'{kennung}'" in BRUECKE, kennung


def test_jedes_symbol_der_bruecke_steht_in_der_herkunft():
    """Die Symbole stammen aus einem fremden Paket (Apache-2.0). Wer eines
    ergänzt, trägt es auch dort ein, wo die Lizenz dazu genannt ist."""
    tabelle = re.search(r"const SYMBOLE = \{(.*?)\n\};", BRUECKE, re.DOTALL)
    assert tabelle
    in_der_bruecke = set(re.findall(r"^  '?([a-z0-9-]+)'?:", tabelle.group(1), re.MULTILINE))
    liste = re.search(r"```\n(lightbulb .*?)```", HERKUNFT, re.DOTALL)
    assert liste, "Die Liste der Symbole fehlt in HERKUNFT.md"
    assert in_der_bruecke == set(liste.group(1).split())
    # Ein Pfad ist ein Pfad: nur die Zeichen, aus denen SVG-Pfade bestehen.
    for pfad in re.findall(r"^    '([^']*)',$", tabelle.group(1), re.MULTILINE):
        assert re.fullmatch(r"[MmLlHhVvCcSsQqTtAaZz0-9 ,.\-]+", pfad)


def test_die_bruecke_ist_gueltiges_javascript():
    """Die Brücke hat keinen Bauschritt - niemand übersetzt sie, bevor sie
    im Haus läuft. Ein Tippfehler zeigte sich sonst als leere Seite."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node ist nicht installiert")
    lauf = subprocess.run(
        [node, "--check", str(PAKET / "bruecke.js")],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert lauf.returncode == 0, lauf.stderr


# ── Die Brücke am Werk, ohne Browser ────────────────────────────────────────
#
# Die Brücke ist ein einziges Modul ohne Bauschritt, und sie fängt beim Laden
# an zu arbeiten - einbinden lässt sie sich nicht. Also liest die Probe sie
# als Text, schneidet den Anlauf (``start();``) ab und lässt den Rest in einer
# nachgestellten Seite laufen: mit einem Hub, der antwortet, was die Probe
# vorgibt, und einem Dokument, das nur mitschreibt. Was dabei herauskommt,
# druckt sie als JSON - geprüft wird hier, in Python.
#
# Das ersetzt das laufende Bild nicht (dort steht die echte Oberfläche davor).
# Aber es läuft bei jedem Push, und es hält die Regeln fest, die man der
# Brücke von aussen nicht ansieht: welche Objekte ihre Identität behalten,
# dass nie ein Paket durchkommt, dass ``callService`` nie wirft.

BRUECKEN_PROBE = r"""
const fs = require('fs');
const quelle = fs.readFileSync(process.argv[2], 'utf8');
const schnitt = quelle.lastIndexOf('\nstart();');
if (schnitt < 0) throw new Error('Der Anlauf «start();» fehlt am Ende der Brücke');

// ── die nachgestellte Seite ──
class Ding {
  constructor() { this.kinder = []; this.eltern = null; this.textContent = ''; this.gezeigt = false; }
  set hidden(wert) { if (!wert) this.gezeigt = true; }
  append(...neue) { for (const k of neue) { k.eltern = this; this.kinder.push(k); } }
  prepend(...neue) { for (const k of neue) { k.eltern = this; this.kinder.unshift(k); } }
  replaceChildren(...neue) { this.kinder = []; this.append(...neue); }
  remove() { if (this.eltern) this.eltern.kinder = this.eltern.kinder.filter((k) => k !== this); this.eltern = null; }
  addEventListener() {} removeEventListener() {} setAttribute() {} focus() {}
}
const orte = {};
const speicher = () => {
  const karte = new Map();
  return {
    getItem: (k) => (karte.has(k) ? karte.get(k) : null),
    setItem: (k, w) => void karte.set(k, String(w)),
    removeItem: (k) => void karte.delete(k),
    alles: () => Object.fromEntries(karte),
  };
};
const fenster = { open: () => null, addEventListener() {}, removeEventListener() {} };
fenster.self = fenster;
fenster.top = fenster;
const anfragen = [];
const getilgt = [];
let hub = () => ({ status: 200, koerper: { ok: true, result: null } });
const welt = {
  window: fenster,
  location: { href: 'http://hub.test:8080/haus3d/', origin: 'http://hub.test:8080', pathname: '/haus3d/', search: '', hash: '' },
  document: {
    getElementById: (id) => (orte[id] = orte[id] || new Ding()),
    createElement: () => new Ding(),
    addEventListener() {},
    visibilityState: 'visible',
    body: new Ding(),
  },
  navigator: { maxTouchPoints: 0 },
  history: { replaceState: (_z, _t, adresse) => void getilgt.push(adresse) },
  sessionStorage: speicher(),
  localStorage: speicher(),
  customElements: { define() {}, get() {} },
  HTMLElement: class {},
  HTMLAnchorElement: class {},
  WebSocket: class {},
  requestAnimationFrame: (tun) => tun(),
  // Keine Uhr läuft wirklich: Eine Meldung räumte sich sonst erst nach acht Sekunden ab.
  setTimeout: () => 0,
  clearTimeout: () => {},
  fetch: async (adresse, wahl) => {
    const frage = {
      adresse: String(adresse),
      methode: wahl.method,
      kopf: wahl.headers,
      inhalt: wahl.body === undefined ? null : JSON.parse(wahl.body),
    };
    anfragen.push(frage);
    const antwort = hub(frage);
    if (antwort === null) throw new TypeError('Failed to fetch');
    return {
      status: antwort.status,
      headers: { get: (name) => (antwort.kopf || {})[name] ?? null },
      json: async () => {
        if (antwort.koerper === undefined) throw new SyntaxError('kein JSON');
        return antwort.koerper;
      },
      blob: async () => antwort.bild ?? { size: 0, type: '' },
    };
  },
};
const heraus =
  'zugangAusFragment, gleicheHerkunft, zugangFinden, absageLesen, fensterSatz, abgleichen, ' +
  'zustandFertig, einstellungenFertig, spracheFertig, symbolPfad, zustandWort, fremdesZiel, ' +
  'planIstLeer, standEinarbeiten, vormerken, zuweisen, callWS, callService, callApi, ' +
  'subscribeMessage, SYMBOLE, ERSATZ_SYMBOL, grundrissHolen, grundrissJetzt: () => grundriss, ' +
  'hintergrundSatz, ' +
  'gleich, hassJetzt: () => hass, alsZugang: (neu) => { zugang = neu; }, ' +
  // Ein Stand auf dem Weg, den er auch im Browser nimmt: vormerken, dann zuweisen.
  'standKommt: (stand) => { offen.stand = stand; zuweisen(); }';
const laden = (umgebung) =>
  new Function(...Object.keys(umgebung), `${quelle.slice(0, schnitt)}\nreturn { ${heraus} };`)(
    ...Object.values(umgebung),
  );
const b = laden(welt);
// Dieselbe Brücke noch einmal - diesmal in einem Rahmen: Über ihrem Fenster
// liegt ein anderes (das der App). Ob sie eingerahmt ist, liest sie beim
// Laden, also braucht es dafür eine zweite Seite mit eigenem Speicher.
const rahmen = { open: () => null, addEventListener() {}, removeEventListener() {} };
rahmen.self = rahmen;
rahmen.top = fenster;
const getilgtImRahmen = [];
const weltImRahmen = {
  ...welt,
  window: rahmen,
  location: { ...welt.location },
  history: { replaceState: (_z, _t, adresse) => void getilgtImRahmen.push(adresse) },
  sessionStorage: speicher(),
  localStorage: speicher(),
};
const r = laden(weltImRahmen);

const marke = (zugang) => '#zugang=' + encodeURIComponent(JSON.stringify(zugang));
const meldung = () => {
  const zeilen = (orte.meldungen || new Ding()).kinder;
  return zeilen.length ? zeilen[zeilen.length - 1].kinder[0].textContent : null;
};
const versuch = async (tun) => {
  try {
    return { gut: true, wert: (await tun()) ?? null };
  } catch (fehler) {
    return { gut: false, fehler: fehler instanceof Error ? { name: fehler.name } : fehler };
  }
};

(async () => {
  const aus = {};
  const HIER = 'http://hub.test:8080';
  // Wie viele Meldungszeilen unten angekommen sind: Eine Meldung ersetzt die
  // vorige, und im Bild steht immer nur die letzte - gezählt wird hier.
  const zeilen = { n: 0 };
  const meldeort = welt.document.getElementById('meldungen');
  const echtAnhaengen = meldeort.append.bind(meldeort);
  meldeort.append = (...neue) => {
    zeilen.n += neue.length;
    echtAnhaengen(...neue);
  };

  aus.fragment = {
    gut: b.zugangAusFragment(marke({ url: 'https://hub.test', token: 'abc', name: 'Stibe' })),
    ohne_marke: b.zugangAusFragment('#etwas=anderes'),
    kaputt: b.zugangAusFragment('#zugang=%7Bhalb'),
    ohne_token: b.zugangAusFragment(marke({ url: 'https://hub.test', token: '  ' })),
    ohne_adresse: b.zugangAusFragment(marke({ token: 'abc' })),
    kein_objekt: b.zugangAusFragment('#zugang=%22abc%22'),
  };

  aus.herkunft = {
    gleich: b.gleicheHerkunft(HIER, HIER),
    mit_pfad: b.gleicheHerkunft(HIER + '/irgendwo/', HIER),
    anderer_port: b.gleicheHerkunft('http://hub.test:9000', HIER),
    anderer_rechner: b.gleicheHerkunft('https://anderswo.test', HIER),
    unsinn: b.gleicheHerkunft('keine adresse', HIER),
    nichts: b.gleicheHerkunft(undefined, HIER),
  };

  // Woher der Zugang kommt - in der Reihenfolge, in der die Brücke nachsieht.
  const finden = (hash, einstellungen) => {
    welt.location.hash = hash;
    welt.sessionStorage.removeItem('homepilot.haus3d.zugang');
    if (einstellungen) welt.localStorage.setItem('homepilot.settings', JSON.stringify(einstellungen));
    else welt.localStorage.removeItem('homepilot.settings');
    getilgt.length = 0;
    const zugang = b.zugangFinden();
    return { zugang, getilgt: [...getilgt], sitzung: welt.sessionStorage.alles(), dauerhaft: welt.localStorage.alles() };
  };
  aus.zugang = {
    aus_link: finden(marke({ url: 'https://haus.example', token: 'aus-dem-link' }), { url: HIER, token: 'aus-der-app' }),
    aus_app: finden('', { url: HIER + '/', token: ' aus-der-app ', panel: true }),
    app_offen: finden('', { url: HIER, token: '' }),
    anderer_hub: finden('', { url: 'http://192.168.1.50:8080', token: 'fremd' }),
    nichts: finden('', null),
    kaputter_link: finden('#zugang=%7Bhalb', null),
  };
  // Im eigenen Fenster: Was der Reiter sich aus einem Link gemerkt hat, gilt
  // vor der Anmeldung der App (Entwurf 6.3 Nr. 1, Reihenfolge b vor c).
  welt.location.hash = '';
  welt.sessionStorage.setItem('homepilot.haus3d.zugang', JSON.stringify({ token: 'gemerkt-aus-dem-link' }));
  welt.localStorage.setItem('homepilot.settings', JSON.stringify({ url: HIER, token: 'aus-der-app' }));
  aus.zugang.gemerkt_vor_app = b.zugangFinden();
  welt.localStorage.removeItem('homepilot.settings');
  welt.sessionStorage.removeItem('homepilot.haus3d.zugang');

  // Dasselbe im Rahmen der App: Dort gilt nur ihre Anmeldung.
  const imRahmen = (hash, gemerkt, einstellungen) => {
    weltImRahmen.location.hash = hash;
    if (gemerkt) weltImRahmen.sessionStorage.setItem('homepilot.haus3d.zugang', JSON.stringify({ token: gemerkt }));
    else weltImRahmen.sessionStorage.removeItem('homepilot.haus3d.zugang');
    if (einstellungen) weltImRahmen.localStorage.setItem('homepilot.settings', JSON.stringify(einstellungen));
    else weltImRahmen.localStorage.removeItem('homepilot.settings');
    getilgtImRahmen.length = 0;
    const zugang = r.zugangFinden();
    return { zugang, getilgt: [...getilgtImRahmen], sitzung: weltImRahmen.sessionStorage.alles() };
  };
  aus.im_rahmen = {
    // Die vorige Person war über einen Link hier, jetzt ist in der App jemand anderes angemeldet.
    gemerkter_link: imRahmen('', 'von-der-vorigen-person', { url: HIER, token: 'aus-der-app', panel: true }),
    fragment: imRahmen(marke({ url: HIER, token: 'aus-dem-link' }), null, { url: HIER, token: 'aus-der-app' }),
    ohne_app: imRahmen('', 'von-der-vorigen-person', null),
    app_fuer_anderen_hub: imRahmen('', 'von-der-vorigen-person', { url: 'http://192.168.1.50:8080', token: 'fremd' }),
    app_offen: imRahmen('', null, { url: HIER, token: '' }),
  };

  aus.absage = {
    satz: b.absageLesen({ detail: 'Gäste sehen das 3D-Haus nicht.' }, null),
    fenster: b.absageLesen(
      { detail: { message: 'Dein Zugang gilt ab 07:00 wieder.', grund: 'zeitfenster', gilt_ab: '2026-01-05T07:00:00' } },
      null,
    ),
    bremse: b.absageLesen({ detail: 'Zu viele Fehlversuche.' }, '42'),
    nichts: b.absageLesen(null, null),
    unlesbar: b.absageLesen({ detail: [{ msg: 'x' }] }, 'bald'),
  };

  aus.fenstersatz = {
    morgen_frueh: b.fensterSatz(new Date(2026, 0, 5, 7, 0), new Date(2026, 0, 4, 21, 30)),
    uebermorgen: b.fensterSatz(new Date(2026, 0, 9, 8, 5), new Date(2026, 0, 7, 21, 30)),
  };

  const alt = { a: { x: 1 }, b: { y: [1, 2] } };
  const dasselbe = b.abgleichen(alt, { a: { x: 1 }, b: { y: [1, 2] } });
  const einer = b.abgleichen(alt, { a: { x: 1 }, b: { y: [1, 3] } });
  const dazu = b.abgleichen(alt, { a: { x: 1 }, b: { y: [1, 2] }, c: {} });
  const weg = b.abgleichen(alt, { a: { x: 1 } });
  aus.abgleich = {
    gleicher_inhalt_ist_die_alte_karte: dasselbe === alt,
    eine_aenderung: einer !== alt && einer.a === alt.a && einer.b !== alt.b,
    einer_dazu: dazu !== alt && dazu.a === alt.a && dazu.b === alt.b && 'c' in dazu,
    einer_weg: weg !== alt && weg.a === alt.a && !('b' in weg),
  };

  aus.gleich = {
    andere_reihenfolge: b.gleich({ a: 1, b: { c: [1, 2], d: null } }, { b: { d: null, c: [1, 2] }, a: 1 }),
    anderer_wert: b.gleich({ a: 1, b: 2 }, { a: 1, b: 3 }),
    feld_mehr: b.gleich({ a: 1 }, { a: 1, b: undefined }),
    liste_anders_gereiht: b.gleich([1, 2], [2, 1]),
    liste_gegen_objekt: b.gleich([], {}),
    nichts_gegen_objekt: b.gleich(null, {}),
    zahl_gegen_text: b.gleich({ a: 1 }, { a: '1' }),
  };

  aus.zustand = {
    zahl: b.zustandFertig('sensor.a', { state: 21.4, attributes: { unit_of_measurement: '°C' } }),
    ohne_alles: b.zustandFertig('sensor.b', {}),
    falsche_kennung: b.zustandFertig('light.richtig', { entity_id: 'light.falsch', state: 'on', attributes: null }),
    nichts: b.zustandFertig('sensor.c', null),
  };

  aus.config = b.einstellungenFertig({
    latitude: 47.14, longitude: 7.99, elevation: 590, country: 'CH',
    time_zone: 'Europe/Zurich', language: 'de', unit_system: { temperature: '°C' },
  });
  aus.config_aus_nichts = b.einstellungenFertig(null);
  aus.sprache = Object.fromEntries(['de', 'de-CH', 'en', 'en_GB', 'fr', 'dev', '', null].map((s) => [String(s), b.spracheFertig(s)]));

  aus.symbol = {
    lampe: b.symbolPfad('mdi:lightbulb') === b.SYMBOLE.lightbulb,
    ohne_vorsilbe: b.symbolPfad('sofa') === b.SYMBOLE.sofa,
    gross_geschrieben: b.symbolPfad(' MDI:Sofa ') === b.SYMBOLE.sofa,
    unbekannt_ist_der_ring: b.symbolPfad('mdi:gibt-es-nicht') === b.ERSATZ_SYMBOL,
    // «constructor» steht an jedem Objekt - als Symbolname darf das keinen Fund ergeben.
    geerbtes_ist_kein_symbol: b.symbolPfad('mdi:constructor') === b.ERSATZ_SYMBOL,
    leer: b.symbolPfad(''),
    nichts: b.symbolPfad(null),
    anzahl: Object.keys(b.SYMBOLE).length,
  };

  const wort = (entity_id, state, attributes = {}) => b.zustandWort({ entity_id, state, attributes });
  aus.wort = {
    lampe: wort('light.a', 'on'),
    store: wort('cover.a', 'closed'),
    fuehler: wort('sensor.a', '21.4', { unit_of_measurement: '°C' }),
    rauch: wort('binary_sensor.a', 'on', { device_class: 'smoke' }),
    tuer: wort('binary_sensor.b', 'off', { device_class: 'door' }),
    melder_ohne_art: wort('binary_sensor.c', 'on'),
    szene: wort('scene.a', '2026-01-05T07:00:00'),
    weg: wort('light.b', 'unavailable'),
  };

  const ziel = (adresse) => {
    const gefunden = b.fremdesZiel(adresse, HIER + '/haus3d/');
    return gefunden ? gefunden.href : null;
  };
  aus.ziel = {
    shop: ziel('https://mastershort.de/neonplan3d/?lang=de'),
    ohne_schema: ziel('//mastershort.de/x'),
    anderer_port: ziel('http://hub.test:9000/'),
    eigene_seite: ziel('/haus3d/neonplan/LICENSE'),
    relativ: ziel('neonplan/LICENSE'),
    blob: ziel('blob:http://hub.test:8080/1234'),
    post: ziel('mailto:jemand@example.org'),
    leer: ziel(''),
  };

  aus.plan_leer = {
    nichts: b.planIstLeer(null),
    keine_etage: b.planIstLeer({ floors: [] }),
    etage_ohne_raum: b.planIstLeer({ floors: [{ rooms: [] }] }),
    ein_raum: b.planIstLeer({ floors: [{ rooms: [] }, { rooms: [{ id: 'r' }] }] }),
  };

  // ── das hass-Objekt ──
  const stand = () => ({
    states: {
      'light.a': { entity_id: 'light.a', state: 'off', attributes: { friendly_name: 'Stehlampe' } },
      'cover.a': { entity_id: 'cover.a', state: 'open', attributes: { current_position: 100 } },
    },
    entities: {
      'light.a': { entity_id: 'light.a', area_id: 'raum_stube', device_id: 'geraet_a' },
      'cover.a': { entity_id: 'cover.a', area_id: 'raum_stube', device_id: 'geraet_b' },
    },
    devices: { geraet_a: { id: 'geraet_a', name: 'Stehlampe' }, geraet_b: { id: 'geraet_b', name: 'Store' } },
    areas: { raum_stube: { area_id: 'raum_stube', name: 'Stube' } },
    user: { name: 'Probe', is_admin: true },
    config: { latitude: 47.14, longitude: 7.99, language: 'de', time_zone: 'Europe/Zurich' },
    plan: { revision: 7, leer: false },
  });
  b.standKommt(stand());
  const h1 = b.hassJetzt();
  b.vormerken({ type: 'zustand', entity_id: 'light.a', state: { state: 'on', attributes: { friendly_name: 'Stehlampe', brightness: 128 } }, eintrag: null, geraet: null });
  b.zuweisen();
  const h2 = b.hassJetzt();
  b.zuweisen();
  const h3 = b.hassJetzt();
  // Dieselbe Meldung noch einmal: inhaltsgleich, also keine neue Zuweisung.
  b.vormerken({ type: 'zustand', entity_id: 'light.a', state: { state: 'on', attributes: { friendly_name: 'Stehlampe', brightness: 128 } }, eintrag: null, geraet: null });
  b.zuweisen();
  const h4 = b.hassJetzt();
  // Der ganze Stand noch einmal, wie nach einem Neuverbinden (Lampe inzwischen an) -
  // die Felder des Zustands stehen dabei in anderer Reihenfolge als in der Meldung.
  const wieder = stand();
  wieder.states['light.a'] = { attributes: { brightness: 128, friendly_name: 'Stehlampe' }, entity_id: 'light.a', state: 'on' };
  b.standKommt(wieder);
  const h5 = b.hassJetzt();
  // Ein neues Gerät - und wieder weg.
  b.vormerken({
    type: 'zustand', entity_id: 'switch.neu', state: { state: 'off', attributes: {} },
    eintrag: { entity_id: 'switch.neu', area_id: 'raum_stube', device_id: 'geraet_neu' },
    geraet: { id: 'geraet_neu', name: 'Steckdose' },
  });
  b.zuweisen();
  const h6 = b.hassJetzt();
  b.vormerken({ type: 'zustand', entity_id: 'switch.neu', state: null, eintrag: null, geraet: null });
  b.zuweisen();
  const h7 = b.hassJetzt();
  aus.hass = {
    felder: Object.keys(h1).sort(),
    ohne_ort: !('latitude' in h1.config) && !('longitude' in h1.config) && h1.config.time_zone === 'Europe/Zurich',
    etagen: h1.floors,
    sprache: [h1.language, h1.locale],
    benutzer: h1.user,
    neues_hass: h2 !== h1,
    neue_karte: h2.states !== h1.states,
    lampe_neu: h2.states['light.a'] !== h1.states['light.a'] && h2.states['light.a'].state === 'on',
    lampe_traegt_ihre_kennung: h2.states['light.a'].entity_id,
    store_derselbe: h2.states['cover.a'] === h1.states['cover.a'],
    verzeichnisse_dieselben: ['entities', 'devices', 'areas', 'floors', 'config', 'user', 'locale', 'connection', 'callWS', 'callService', 'callApi'].filter((teil) => h2[teil] !== h1[teil]),
    nichts_neues_kein_neues_hass: h3 === h2,
    gleiche_meldung_kein_neues_hass: h4 === h2,
    gleicher_stand_aendert_nichts: h5 === h2,
    neues_geraet: 'switch.neu' in h6.states && 'switch.neu' in h6.entities && 'geraet_neu' in h6.devices && h6.areas === h2.areas && h6.entities !== h2.entities && h6.devices !== h2.devices,
    geraet_weg: !('switch.neu' in h7.states) && !('switch.neu' in h7.entities) && !('geraet_neu' in h7.devices) && 'geraet_a' in h7.devices,
  };
  // Ein neuer Geräteeintrag überholt, was ein Fühler desselben Geräts im selben
  // Bild noch vorgemerkt hat: Der Hub schickt ihn nur mit der Hauptentität mit,
  // und der Fühler erbte danach das ALTE Gerät aus seiner früheren Meldung und
  // schrieb es über das neue. Ein Gerät gehört dem Gerät, nicht der Kennung.
  const gAlt = { id: 'geraet_thermo', name: 'Thermometer', area_id: null };
  const gNeu = { id: 'geraet_thermo', name: 'Thermometer', area_id: 'raum_stube' };
  const teil = (id, raum, geraet) =>
    b.vormerken({
      type: 'zustand', entity_id: id, state: { state: '21', attributes: {} },
      eintrag: { entity_id: id, area_id: raum, device_id: 'geraet_thermo' }, geraet,
    });
  teil('sensor.thermo', null, gAlt);
  teil('sensor.thermo_humidity', null, gAlt);
  teil('sensor.thermo', 'raum_stube', gNeu);
  teil('sensor.thermo_humidity', 'raum_stube', null);
  // Ein anderes Gerät im selben Bild behält seinen eigenen Eintrag.
  b.vormerken({
    type: 'zustand', entity_id: 'switch.fremd', state: { state: 'off', attributes: {} },
    eintrag: { entity_id: 'switch.fremd', area_id: null, device_id: 'geraet_fremd' },
    geraet: { id: 'geraet_fremd', name: 'Fremd', area_id: null },
  });
  b.zuweisen();
  const h8 = b.hassJetzt();
  aus.geraet_ueberholt = {
    geraet: h8.devices.geraet_thermo,
    eintraege: [h8.entities['sensor.thermo'].area_id, h8.entities['sensor.thermo_humidity'].area_id],
    fremdes: h8.devices.geraet_fremd,
  };
  // Und der Eintrag des Fühlers (nicht das Gerät) erbt weiter: Ein späteres
  // «nichts Neues am Eintrag» wischt den früheren desselben Bildes nicht weg.
  b.vormerken({ type: 'zustand', entity_id: 'sensor.thermo', state: { state: '22', attributes: {} }, eintrag: { entity_id: 'sensor.thermo', area_id: 'raum_keller', device_id: 'geraet_thermo' }, geraet: null });
  b.vormerken({ type: 'zustand', entity_id: 'sensor.thermo', state: { state: '23', attributes: {} }, eintrag: null, geraet: null });
  b.zuweisen();
  aus.eintrag_erbt_weiter = b.hassJetzt().entities['sensor.thermo'].area_id;

  // «Darf zeichnen» gilt nur bei einem echten true.
  const als = (user) => {
    const s = stand();
    s.user = user;
    b.standKommt(s);
    return b.hassJetzt().user.is_admin;
  };
  aus.admin = { wahr: als({ name: 'a', is_admin: true }), wort: als({ name: 'a', is_admin: 'ja' }), eins: als({ name: 'a', is_admin: 1 }), fehlt: als({ name: 'a' }), nichts: als(null) };

  // ── callWS, subscribeMessage, callApi ──
  b.alsZugang({ token: 'geheim', quelle: 'app', panel: false });
  const ruf = async (antwort, nachricht) => {
    hub = () => antwort;
    return versuch(() => b.callWS(nachricht));
  };
  aus.ruf = {
    pakete: await ruf({ status: 200, koerper: { ok: true, result: { packs: [{ id: 'probe.voll', features: ['weather'] }] } } }, { type: 'neonplan3d/packs/list' }),
    durchgereicht: await ruf({ status: 200, koerper: { ok: true, result: { active: false, packs: [] } } }, { type: 'neonplan3d/license/get' }),
    ohne_ergebnis: await ruf({ status: 200, koerper: { ok: true } }, { type: 'neonplan3d/building/subscribe' }),
    veraltet: await ruf({ status: 200, koerper: { ok: false, error: { code: 'stale_plan', message: 'Inzwischen anders gespeichert.' } } }, { type: 'neonplan3d/building/save', building: {} }),
    absage_ohne_code: await ruf({ status: 200, koerper: { ok: false } }, { type: 'x' }),
    zu_gross: await ruf({ status: 413, koerper: { detail: 'Das ist zu gross für den Hub.' } }, { type: 'neonplan3d/image/set' }),
    kaputt: await ruf({ status: 500 }, { type: 'x' }),
    kein_json: await ruf({ status: 200 }, { type: 'x' }),
    netz_weg: await ruf(null, { type: 'x' }),
    api: await versuch(() => b.callApi('GET', 'config')),
  };
  // Eigenes Speichern: Wer den Plan beobachtet, erfährt die Revision VOR der Antwort.
  const folge = [];
  hub = () => ({ status: 200, koerper: { ok: true, result: null } });
  const abmelden = await b.subscribeMessage((ereignis) => folge.push(['abo', ereignis]), { type: 'neonplan3d/building/subscribe' });
  hub = () => ({ status: 200, koerper: { ok: true, result: { revision: 8 } } });
  const gespeichert = await b.callWS({ type: 'neonplan3d/building/save', building: { floors: [] }, base_revision: 7 });
  folge.push(['antwort', gespeichert]);
  await b.callWS({ type: 'neonplan3d/building/save', building: { floors: [] }, base_revision: 8 });
  const nach_gleicher = folge.length;
  await abmelden();
  hub = () => ({ status: 200, koerper: { ok: true, result: { revision: 9 } } });
  await b.callWS({ type: 'neonplan3d/history/restore', id: 'x' });
  hub = () => ({ status: 200, koerper: { ok: false, error: { code: 'unauthorized', message: 'nein' } } });
  aus.abo = {
    folge,
    nach_gleicher_revision: nach_gleicher,
    nach_dem_abmelden: folge.length,
    abgelehnt: await versuch(() => b.subscribeMessage(() => {}, { type: 'neonplan3d/plans/subscribe' })),
  };

  // ── callService ──
  const dienst = async (antworten, ...argumente) => {
    const ab = anfragen.length;
    hub = (frage) => antworten[frage.adresse.split('/').pop()] ?? null;
    const lauf = await versuch(() => b.callService(...argumente));
    await new Promise((weiter) => setImmediate(weiter));
    return {
      lauf,
      meldung: meldung(),
      tafel: orte.tafel && orte.tafel.gezeigt ? orte['tafel-titel'].textContent : null,
      gefragt: anfragen.slice(ab).map((frage) => `${frage.methode} ${frage.adresse}`),
    };
  };
  const gut = { status: 200, koerper: { ok: true, ausgefuehrt: 1, fehler: [] } };
  const stand_gut = { status: 200, koerper: stand() };
  aus.dienst = {
    gut: await dienst({ dienst: gut }, 'light', 'turn_on', { entity_id: 'light.a', brightness: 128 }),
    fehlerliste: await dienst({ dienst: { status: 200, koerper: { ok: false, ausgefuehrt: 0, fehler: [{ entity_id: 'light.a', message: 'Gerät antwortet nicht' }, { entity_id: 'cover.a', message: 'x' }] } } }, 'light', 'turn_on', { entity_id: ['light.a', 'cover.a'] }),
    kein_json: await dienst({ dienst: { status: 200 } }, 'light', 'turn_on', {}),
    kaputt: await dienst({ dienst: { status: 500, koerper: { detail: 'Interner Fehler' } } }, 'light', 'turn_on', {}),
    netz_weg: await dienst({}, 'light', 'turn_on', {}),
    unsinn: await dienst({ dienst: gut }, undefined, null),
    // Der Hub lehnt EINEN Befehl ab - das Haus bleibt offen, die Brücke sieht nur beim Stand nach.
    ein_befehl_verboten: await dienst({ dienst: { status: 403, koerper: { detail: 'Türschloss und Alarmanlage schalten die Erwachsenen.' } }, stand: stand_gut }, 'lock', 'unlock', { entity_id: 'lock.a' }),
  };
  const letzte = anfragen.filter((frage) => frage.adresse.endsWith('/dienst'));
  aus.dienst_form = { erste: letzte[0].inhalt, unsinn: letzte[letzte.length - 2].inhalt };
  // Erst wenn auch der Stand absagt, ist der Zutritt wirklich weg.
  aus.dienst_zutritt_weg = await dienst({ dienst: { status: 403, koerper: { detail: 'Gäste sehen das 3D-Haus nicht.' } }, stand: { status: 403, koerper: { detail: 'Gäste sehen das 3D-Haus nicht.' } } }, 'light', 'turn_on', {});

  // ── der Hintergrund, der hier nie lädt ──
  // «Hintergrund → Bild» verlangt ein Bild, das die Seite laden dürfte: Eine
  // Adresse von aussen sperrt die Richtlinie (nichts verlässt das Haus), und
  // «/local/…» gibt es nur in Home Assistant. Gespeichert wird es trotzdem -
  // der Hub prüft den Plan nicht auf Inhalt -, und das Bild fehlte ohne ein Wort.
  const BASIS = HIER + '/haus3d/';
  const bild = (adresse, art = 'image') => ({ floors: [], settings: { backdrop: { kind: art, image: adresse, dim: 0.45 } } });
  aus.hintergrund_satz = {
    local: b.hintergrundSatz(bild('/local/foto.jpg'), BASIS),
    fremd: b.hintergrundSatz(bild('https://bilder.example/foto.jpg'), BASIS),
    ohne_schema: b.hintergrundSatz(bild('//bilder.example/foto.jpg'), BASIS),
    anderer_port: b.hintergrundSatz(bild(HIER.replace('8080', '9000') + '/foto.jpg'), BASIS),
    eigene_herkunft: b.hintergrundSatz(bild(HIER + '/haus3d/neonplan/images/solar-pro.jpg'), BASIS),
    eigener_pfad: b.hintergrundSatz(bild('/haus3d/neonplan/images/solar-pro.jpg'), BASIS),
    daten: b.hintergrundSatz(bild('data:image/png;base64,iVBORw0KGgo='), BASIS),
    farbe: b.hintergrundSatz(bild('/local/foto.jpg', 'color'), BASIS),
    ohne_bild: b.hintergrundSatz(bild(null), BASIS),
    ohne_hintergrund: b.hintergrundSatz({ floors: [], settings: {} }, BASIS),
    unsinn: [null, undefined, 7, 'x', [], { settings: 5 }, { settings: { backdrop: 'bild' } }].map((x) => b.hintergrundSatz(x, BASIS)),
  };
  let stand_nr = 100;
  const speichern = async (building, art = 'neonplan3d/building/save') => {
    stand_nr += 1;
    hub = () => ({ status: 200, koerper: { ok: true, result: art === 'neonplan3d/backup/import' ? { revision: stand_nr, building } : { revision: stand_nr } } });
    const ab = anfragen.length;
    const vorher = zeilen.n;
    await b.callWS({ type: art, building, base_revision: stand_nr - 1 });
    const gereicht = anfragen[anfragen.length - 1].inhalt.msg.building;
    return {
      meldungen: zeilen.n - vorher,
      text: zeilen.n - vorher ? meldung() : null,
      // Der Plan geht unverändert an den Hub - die Brücke sagt nur etwas dazu.
      unveraendert: anfragen.length === ab + 1 && JSON.stringify(gereicht) === JSON.stringify(building),
    };
  };
  aus.hintergrund = {
    local: await speichern(bild('/local/foto.jpg')),
    local_nochmal: await speichern(bild('/local/foto.jpg')),
    fremd: await speichern(bild('https://bilder.example/foto.jpg')),
    fremd_nochmal: await speichern(bild('https://bilder.example/foto.jpg')),
    daten: await speichern(bild('data:image/png;base64,iVBORw0KGgo=')),
    eigener_pfad: await speichern(bild('/haus3d/neonplan/images/solar-pro.jpg')),
    farbe: await speichern(bild('/local/foto.jpg', 'color')),
    ohne: await speichern({ floors: [] }),
    // Dieselbe Adresse noch einmal, nachdem dazwischen etwas anderes galt: wieder ein Satz.
    local_wieder: await speichern(bild('/local/foto.jpg')),
    eingespielt: await speichern(bild('https://bilder.example/sicherung.jpg'), 'neonplan3d/backup/import'),
  };
  // Wer nur zuschaut, bekommt keinen Satz: Er kann nichts daran ändern.
  hub = () => ({ status: 200, koerper: { ok: true, result: { building: bild('/local/foto.jpg'), revision: 200 } } });
  const vorLesen = zeilen.n;
  await b.callWS({ type: 'neonplan3d/building/get' });
  aus.hintergrund_nur_gelesen = zeilen.n - vorLesen;

  // ── der 2D-Grundriss als Vorlage ──
  // Erst die Auskunft, dann das Bild - und das Bild nur, wenn eines hinterlegt ist.
  const grundriss = async (antworten) => {
    const ab = anfragen.length;
    hub = (frage) => antworten[frage.adresse.split('/api/')[1]] ?? { status: 404, koerper: { detail: 'Not Found' } };
    await b.grundrissHolen();
    return {
      gefragt: anfragen.slice(ab).map((frage) => `${frage.methode} ${frage.adresse}`),
      ab_400: anfragen.slice(ab).filter((frage) => hub(frage).status >= 400).length,
      bild: b.grundrissJetzt() ? b.grundrissJetzt().type : b.grundrissJetzt(),
    };
  };
  const png = { status: 200, bild: { size: 2048, type: 'image/png' } };
  aus.grundriss = {
    keiner: await grundriss({ grundriss: { status: 200, koerper: { bild: null, punkte: [] } } }),
    einer: await grundriss({ grundriss: { status: 200, koerper: { bild: '/api/grundriss/bild?v=abc123', punkte: [] } }, 'grundriss/bild': png }),
    auskunft_scheitert: await grundriss({ grundriss: { status: 500 }, 'grundriss/bild': png }),
    auskunft_unlesbar: await grundriss({ grundriss: { status: 200, koerper: [] }, 'grundriss/bild': png }),
    kein_bild_dahinter: await grundriss({ grundriss: { status: 200, koerper: { bild: '/api/grundriss/bild?v=abc123' } }, 'grundriss/bild': { status: 200, bild: { size: 12, type: 'text/html' } } }),
  };

  // ── was über die Leitung ging ──
  aus.anfragen = {
    anzahl: anfragen.length,
    adressen: [...new Set(anfragen.map((frage) => frage.adresse))].sort(),
    ohne_kopf: anfragen.filter((frage) => frage.kopf.Authorization !== 'Bearer geheim').length,
    ruf_form: anfragen.find((frage) => frage.adresse.endsWith('/ruf')).inhalt,
  };
  b.alsZugang({ token: '', quelle: 'offen', panel: false });
  hub = () => gut;
  const ab = anfragen.length;
  await b.callService('light', 'turn_on', {});
  aus.anfragen.ohne_token = Object.keys(anfragen[ab].kopf).sort();

  console.log(JSON.stringify(aus));
})().catch((fehler) => {
  console.error(fehler && fehler.stack ? fehler.stack : fehler);
  process.exit(1);
});
"""


@pytest.fixture(scope="module")
def bruecke() -> dict[str, Any]:
    """Was die Brücke in der nachgestellten Seite getan hat (ein Lauf für alle Tests)."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node ist nicht installiert")
    lauf = subprocess.run(
        [node, "-", str(PAKET / "bruecke.js")],
        input=BRUECKEN_PROBE,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )
    assert lauf.returncode == 0, lauf.stderr
    ergebnis: dict[str, Any] = json.loads(lauf.stdout)
    return ergebnis


def test_ein_neuer_geraeteeintrag_ueberholt_was_der_fuehler_im_selben_bild_noch_vorgemerkt_hat(
    bruecke,
):
    """Der Fall: Ein Thermometer erscheint und wechselt den Raum, bevor das
    nächste Bild gezeichnet wird (ein Reiter im Hintergrund zeichnet gar
    nicht). Die Hauptentität trägt das neue Gerät, der Fühler nicht - und
    erbte aus seiner früheren Meldung das alte, das er dann über das neue
    schrieb. ``hass.devices`` blieb veraltet; der Hub hielt das neue für
    gesendet, und auch der Fünf-Minuten-Takt reparierte nichts."""
    assert bruecke["geraet_ueberholt"]["geraet"] == {
        "id": "geraet_thermo",
        "name": "Thermometer",
        "area_id": "raum_stube",
    }
    assert bruecke["geraet_ueberholt"]["eintraege"] == ["raum_stube", "raum_stube"]
    # Ein anderes Gerät im selben Bild bleibt, wie es war.
    assert bruecke["geraet_ueberholt"]["fremdes"] == {
        "id": "geraet_fremd",
        "name": "Fremd",
        "area_id": None,
    }


def test_der_eintrag_einer_entitaet_erbt_weiter_nur_das_geraet_gehoert_dem_geraet(bruecke):
    """Gegenprobe zur Behebung: Was der Kennung gehört (``eintrag``), erbt
    sie weiter - ein späteres «nichts Neues» wischt den Eintrag nicht weg."""
    assert bruecke["eintrag_erbt_weiter"] == "raum_keller"


def test_ein_hintergrundbild_das_hier_nie_laedt_bekommt_beim_speichern_einen_satz(bruecke):
    """Der Fall: «Einstellungen → Hintergrund → Bild» nennt im Hilfetext
    «/local/dateiname.jpg» - den Ordner gibt es nur in Home Assistant -, und
    eine Adresse von aussen sperrt die Richtlinie (nichts verlässt das
    Haus). Gespeichert wurde beides, und es erschien weder Bild noch ein Wort.
    Die Sperre bleibt; die Brücke sagt einen Satz."""
    hg = bruecke["hintergrund"]
    assert hg["local"]["meldungen"] == 1
    assert "/local/" in hg["local"]["text"] and "Farbe" in hg["local"]["text"]
    assert hg["fremd"]["meldungen"] == 1
    assert "von aussen" in hg["fremd"]["text"] and "Farbverlauf" in hg["fremd"]["text"]
    assert hg["eingespielt"]["meldungen"] == 1
    assert "von aussen" in hg["eingespielt"]["text"]
    # Der Editor speichert 700 ms nach jeder Änderung - dieselbe Adresse
    # sagt nur einmal etwas, auch wenn daneben etwas anderes geändert wird.
    assert hg["local_nochmal"]["meldungen"] == 0
    assert hg["fremd_nochmal"]["meldungen"] == 0
    # Was hier lädt, bekommt nichts zu hören.
    for fall in ("daten", "eigener_pfad", "farbe", "ohne"):
        assert hg[fall]["meldungen"] == 0, fall
    # Ging dazwischen etwas anderes, gilt dieselbe Adresse wieder als neu.
    assert hg["local_wieder"]["meldungen"] == 1
    # Und der Plan geht unverändert an den Hub: Er prüft ihn nicht auf Inhalt.
    assert all(fall["unveraendert"] for fall in hg.values())
    # Wer nur zuschaut, kann nichts daran ändern.
    assert bruecke["hintergrund_nur_gelesen"] == 0


def test_der_hintergrundsatz_trifft_nur_adressen_die_hier_nie_laden(bruecke):
    satz = bruecke["hintergrund_satz"]
    assert "/local/" in satz["local"]
    for fremd in ("fremd", "ohne_schema", "anderer_port"):
        assert "von aussen" in satz[fremd], fremd
    for geht in ("eigene_herkunft", "eigener_pfad", "daten", "farbe", "ohne_bild", "ohne_hintergrund"):
        assert satz[geht] is None, geht
    assert satz["unsinn"] == [None] * 7


def test_die_gesamtfrist_des_dienstaufrufs_liegt_unter_der_frist_der_bruecke():
    """Gibt die Brücke vor dem Hub auf, steht im Haus «Hub nicht erreichbar -
    nichts geschaltet», während der Hub noch arbeitet. Der Hub muss also
    **vor** ihr antworten - mit ehrlichem Satz je Gerät."""
    from homepilot.api.routes import haus3d as routen

    frist = re.search(r"const WARTEN_DIENST = (\d+);", BRUECKE)
    assert frist is not None
    assert int(frist.group(1)) > routen.GESAMTFRIST * 1000
    assert routen.GEDULD < routen.GESAMTFRIST


def test_aus_dem_fragment_kommt_nur_das_token(bruecke):
    """Dieselbe Regel wie ``zugangAusFragment`` in der App - aber die Adresse
    aus dem Zugang nimmt die Brücke gar nicht erst mit: Sie spricht nur mit
    dem Hub, der die Seite ausliefert."""
    assert bruecke["fragment"] == {
        "gut": {"token": "abc"},
        "ohne_marke": None,
        "kaputt": None,
        "ohne_token": None,
        "ohne_adresse": None,
        "kein_objekt": None,
    }


def test_der_zugang_aus_dem_link_liegt_nur_im_speicher_des_reiters(bruecke):
    """Entscheid 8 und Nr. 1: Das Fragment wird getilgt, das Token liegt in
    ``sessionStorage`` - und dort NUR das Token. Der Link gewinnt gegen die
    Einstellungen der Web-Fassung."""
    link = bruecke["zugang"]["aus_link"]
    assert link["zugang"] == {"token": "aus-dem-link", "quelle": "link", "panel": False}
    assert link["getilgt"] == ["/haus3d/"]
    assert link["sitzung"] == {"homepilot.haus3d.zugang": '{"token":"aus-dem-link"}'}
    # Dauerhaft liegt nur, was die Web-Fassung selbst hingelegt hat.
    assert list(link["dauerhaft"]) == ["homepilot.settings"]
    # Auch ein kaputter Link verschwindet aus der Adresszeile - und gilt nicht.
    kaputt = bruecke["zugang"]["kaputter_link"]
    assert kaputt["getilgt"] == ["/haus3d/"]
    assert kaputt["zugang"] == {"token": "", "quelle": "offen", "panel": False}
    assert kaputt["sitzung"] == {}


def test_im_eigenen_fenster_gilt_der_gemerkte_link_vor_der_anmeldung_der_app(bruecke):
    """Entwurf 6.3 Nr. 1, Reihenfolge (b) vor (c): Wer das 3D-Haus aus der
    App am Telefon geöffnet hat und die Seite neu lädt, bleibt die Person
    aus dem Link - auch wenn im selben Browser die Web-Fassung als jemand
    anderes angemeldet ist."""
    assert bruecke["zugang"]["gemerkt_vor_app"] == {
        "token": "gemerkt-aus-dem-link",
        "quelle": "link",
        "panel": False,
    }


def test_im_rahmen_der_app_gilt_nur_ihre_anmeldung(bruecke):
    """Der Fall: Jemand war im selben Reiter über einen Link mit
    ``#zugang=`` im 3D-Haus, danach öffnet dort die App - angemeldet als
    jemand anderes. Rahmen und App teilen sich den Speicher des Reiters; mit
    der Reihenfolge des eigenen Fensters liefe das Haus im Rahmen als die
    vorige Person weiter, mit deren Rechten. Eingerahmt zählt deshalb weder
    der gemerkte Link noch ein Fragment."""
    rahmen = bruecke["im_rahmen"]
    assert rahmen["gemerkter_link"]["zugang"] == {
        "token": "aus-der-app",
        "quelle": "app",
        "panel": True,
    }
    # Ein Fragment gibt die App dem Rahmen nicht mit. Steht doch eines da,
    # verschwindet es aus der Adresse - gilt aber nicht und wird nicht gemerkt.
    fragment = rahmen["fragment"]
    assert fragment["zugang"] == {"token": "aus-der-app", "quelle": "app", "panel": False}
    assert fragment["getilgt"] == ["/haus3d/"]
    assert fragment["sitzung"] == {}
    # Ohne Anmeldung der App für DIESEN Hub: nicht der alte Zugang, sondern keiner.
    offen = {"token": "", "quelle": "offen", "panel": False}
    assert rahmen["ohne_app"]["zugang"] == offen
    assert rahmen["app_fuer_anderen_hub"]["zugang"] == offen
    assert rahmen["app_offen"]["zugang"] == {"token": "", "quelle": "app", "panel": False}


def test_die_einstellungen_der_web_fassung_gelten_nur_fuer_diesen_hub(bruecke):
    """Der Fall: Die Web-Fassung auf dieser Herkunft zeigt auf einen anderen
    Hub. Dessen Token wäre hier fremd, zählte als Fehlversuch - und ginge an
    einen Hub, für den es nie gedacht war."""
    zugang = bruecke["zugang"]
    assert zugang["aus_app"]["zugang"] == {"token": "aus-der-app", "quelle": "app", "panel": True}
    assert zugang["app_offen"]["zugang"] == {"token": "", "quelle": "app", "panel": False}
    assert zugang["anderer_hub"]["zugang"] == {"token": "", "quelle": "offen", "panel": False}
    assert zugang["nichts"]["zugang"] == {"token": "", "quelle": "offen", "panel": False}
    for fall in ("aus_app", "app_offen", "anderer_hub", "nichts"):
        assert zugang[fall]["sitzung"] == {}, fall
        assert zugang[fall]["getilgt"] == [], fall
    assert bruecke["herkunft"] == {
        "gleich": True,
        "mit_pfad": True,
        "anderer_port": False,
        "anderer_rechner": False,
        "unsinn": False,
        "nichts": False,
    }


def test_eine_absage_des_hubs_wird_in_beiden_formen_gelesen(bruecke):
    """``detail`` ist ein Satz - oder ein Objekt, wenn nur die Uhr dagegen
    ist (Punkt 624). Wer nur eine Form liest, zeigt «[object Object]»."""
    absage = bruecke["absage"]
    assert absage["satz"] == {
        "satz": "Gäste sehen das 3D-Haus nicht.",
        "giltAb": None,
        "sekunden": None,
    }
    assert absage["fenster"] == {
        "satz": "Dein Zugang gilt ab 07:00 wieder.",
        "giltAb": "2026-01-05T07:00:00",
        "sekunden": None,
    }
    assert absage["bremse"]["sekunden"] == 42
    assert absage["nichts"] == {"satz": "", "giltAb": None, "sekunden": None}
    assert absage["unlesbar"] == {"satz": "", "giltAb": None, "sekunden": None}


def test_der_satz_zur_pause_nennt_ab_einem_tag_das_datum(bruecke):
    """Am Freitagabend hiesse «ab 08:00» morgen früh - gemeint ist
    vielleicht der Montag."""
    assert bruecke["fenstersatz"] == {
        "morgen_frueh": "Dein Zugang gilt ab 07:00 wieder.",
        "uebermorgen": "Dein Zugang gilt ab 09.01. 08:05 wieder.",
    }


def test_ein_gleicher_stand_behaelt_jedes_objekt(bruecke):
    """Die Identitätsregel für einen ganzen Stand: Nach einem Neuverbinden
    kommt alles noch einmal. Ohne den Abgleich zeichnete die Oberfläche bei
    jedem Wackler der Leitung das ganze Haus neu."""
    assert bruecke["abgleich"] == {
        "gleicher_inhalt_ist_die_alte_karte": True,
        "eine_aenderung": True,
        "einer_dazu": True,
        "einer_weg": True,
    }


def test_gleich_ist_was_denselben_inhalt_hat_egal_in_welcher_reihenfolge(bruecke):
    """Der Fall: Der Hub schreibt einen Zustand im Stand als ``{entity_id,
    state, attributes}`` und in der Meldung über die Leitung in anderer
    Reihenfolge. Als Text verglichen gälte nach jedem Neuverbinden jedes
    inzwischen geschaltete Gerät als geändert."""
    assert bruecke["gleich"] == {
        "andere_reihenfolge": True,
        "anderer_wert": False,
        "feld_mehr": False,
        "liste_anders_gereiht": False,
        "liste_gegen_objekt": False,
        "nichts_gegen_objekt": False,
        "zahl_gegen_text": False,
    }


def test_ein_zustandswechsel_gibt_nur_dem_einen_geraet_ein_neues_objekt(bruecke):
    """Die Identitätsregel (Entwurf 6.3 Nr. 3): neues ``hass``, neue
    Zustandskarte, neues Objekt für die Lampe - und alles andere bleibt
    dasselbe Objekt. Daran hängt der Verzeichnis-Zwischenspeicher der
    Oberfläche."""
    hass = bruecke["hass"]
    assert hass["neues_hass"] and hass["neue_karte"] and hass["lampe_neu"]
    assert hass["store_derselbe"]
    assert hass["verzeichnisse_dieselben"] == []
    assert hass["lampe_traegt_ihre_kennung"] == "light.a"


def test_ohne_aenderung_gibt_es_kein_neues_hass(bruecke):
    """Jede Zuweisung lässt die Oberfläche neu rechnen. Dieselbe Meldung
    zweimal oder derselbe Stand nach dem Neuverbinden sind keine Änderung."""
    hass = bruecke["hass"]
    assert hass["nichts_neues_kein_neues_hass"]
    assert hass["gleiche_meldung_kein_neues_hass"]
    assert hass["gleicher_stand_aendert_nichts"]


def test_ein_geraet_kommt_und_geht_samt_eintrag_im_verzeichnis(bruecke):
    """``state: null`` heisst: weg. Bliebe der Eintrag stehen, böte der
    Editor ein Gerät zum Platzieren an, das es nicht mehr gibt."""
    assert bruecke["hass"]["neues_geraet"]
    assert bruecke["hass"]["geraet_weg"]


def test_hass_traegt_was_die_oberflaeche_liest_und_keine_koordinaten(bruecke):
    """Entscheid 3: Mit Koordinaten in ``hass.config`` schickte «Umgebung
    laden» den Standort des Hauses an einen Kartendienst. Die Brücke nimmt
    sie heraus, was auch immer der Hub schickt."""
    hass = bruecke["hass"]
    assert hass["felder"] == sorted(
        [
            "states",
            "entities",
            "devices",
            "areas",
            "floors",
            "config",
            "language",
            "locale",
            "user",
            "connection",
            "callWS",
            "callService",
            "callApi",
        ]
    )
    assert hass["ohne_ort"]
    assert hass["etagen"] == {}
    assert hass["sprache"] == ["de", {"language": "de"}]
    assert hass["benutzer"] == {"name": "Probe", "is_admin": True}
    assert bruecke["config"] == {
        "time_zone": "Europe/Zurich",
        "language": "de",
        "unit_system": {"temperature": "°C"},
    }
    assert bruecke["config_aus_nichts"] == {}


def test_zeichnen_darf_nur_wer_ausdruecklich_admin_ist(bruecke):
    """Ein fehlendes oder verbogenes Feld darf nie heissen «darf zeichnen» -
    sonst zeigte die Oberfläche den Editor, und der Hub lehnte jedes
    Speichern ab."""
    assert bruecke["admin"] == {
        "wahr": True,
        "wort": False,
        "eins": False,
        "fehlt": False,
        "nichts": False,
    }


def test_die_sprache_ist_deutsch_oder_englisch(bruecke):
    """Jede andere holte die Oberfläche aus dem Ordner ``lang/`` - und den
    liefert der Hub nicht mit."""
    assert bruecke["sprache"] == {
        "de": "de",
        "de-CH": "de-CH",
        "en": "en",
        "en_GB": "en_GB",
        "fr": "de",
        "dev": "de",
        "": "de",
        "null": "de",
    }


def test_ein_zustand_hat_immer_einen_text_und_attribute(bruecke):
    """Die Oberfläche greift an hundert Stellen ungeprüft auf
    ``st.attributes.x`` zu - ein Zustand ohne Attribute wäre dort ein
    Absturz."""
    zustand = bruecke["zustand"]
    assert zustand["zahl"]["state"] == "21.4"
    assert zustand["ohne_alles"] == {"entity_id": "sensor.b", "state": "unknown", "attributes": {}}
    assert zustand["falsche_kennung"] == {
        "entity_id": "light.richtig",
        "state": "on",
        "attributes": {},
    }
    assert zustand["nichts"] is None


def test_ein_unbekanntes_symbol_bekommt_den_ring(bruecke):
    """Ein leeres Feld sähe aus wie ein Fehler der Markierung."""
    symbol = bruecke["symbol"]
    assert symbol["lampe"] and symbol["ohne_vorsilbe"] and symbol["gross_geschrieben"]
    assert symbol["unbekannt_ist_der_ring"]
    assert symbol["geerbtes_ist_kein_symbol"]
    assert symbol["leer"] == "" and symbol["nichts"] == ""
    assert symbol["anzahl"] >= 60


def test_ein_rauchmelder_sagt_rauch_und_nicht_an(bruecke):
    """Bei Meldern heisst «on» je nach Art etwas anderes - «Rauchmelder: an»
    läse sich wie «eingeschaltet»."""
    assert bruecke["wort"] == {
        "lampe": "an",
        "store": "geschlossen",
        "fuehler": "21.4 °C",
        "rauch": "Rauch!",
        "tuer": "geschlossen",
        "melder_ohne_art": "an",
        "szene": "",
        "weg": "nicht erreichbar",
    }


def test_nur_was_aus_dem_haus_fuehrt_bekommt_die_rueckfrage(bruecke):
    """Entscheid 3. Der Speichern-Dialog der Sicherung ist ein ``blob:`` und
    gehört dem Haus; ein anderer Port auf demselben Rechner ist schon
    draussen."""
    assert bruecke["ziel"] == {
        "shop": "https://mastershort.de/neonplan3d/?lang=de",
        "ohne_schema": "http://mastershort.de/x",
        "anderer_port": "http://hub.test:9000/",
        "eigene_seite": None,
        "relativ": None,
        "blob": None,
        "post": None,
        "leer": None,
    }


def test_ein_plan_ohne_raum_gilt_als_leer(bruecke):
    """Dieselbe Regel, nach der die Oberfläche «Noch kein Grundriss
    vorhanden» zeigt: keine Etage mit einem Raum."""
    assert bruecke["plan_leer"] == {
        "nichts": True,
        "keine_etage": True,
        "etage_ohne_raum": True,
        "ein_raum": False,
    }


def test_kein_erweiterungspaket_kommt_bei_der_oberflaeche_an(bruecke):
    """Entscheid 2: Bezahltes hängt in der Oberfläche allein an den Paketen
    aus ``packs/list``. Selbst wenn der Hub eines schickte - die Brücke gibt
    eine leere Liste weiter. Alles andere reicht sie unverändert durch."""
    ruf = bruecke["ruf"]
    assert ruf["pakete"] == {"gut": True, "wert": {"packs": []}}
    assert ruf["durchgereicht"] == {"gut": True, "wert": {"active": False, "packs": []}}
    assert ruf["ohne_ergebnis"] == {"gut": True, "wert": None}


def test_callws_lehnt_mit_code_und_satz_ab(bruecke):
    """So prüft die Oberfläche (``err.code === "stale_plan"``). Ein Error
    ohne ``code`` wäre für sie ein unbekannter Fehler."""
    ruf = bruecke["ruf"]
    assert ruf["veraltet"] == {
        "gut": False,
        "fehler": {"code": "stale_plan", "message": "Inzwischen anders gespeichert."},
    }
    assert ruf["absage_ohne_code"]["fehler"]["code"] == "unknown_error"
    assert ruf["zu_gross"]["fehler"] == {
        "code": "too_large",
        "message": "Das ist zu gross für den Hub.",
    }
    assert ruf["kaputt"]["fehler"]["code"] == "http_500"
    assert ruf["kein_json"]["fehler"]["code"] == "invalid_response"
    assert ruf["netz_weg"]["fehler"]["code"] == "not_connected"
    assert ruf["api"]["fehler"]["code"] == "not_supported"
    for fall in ("veraltet", "absage_ohne_code", "zu_gross", "kaputt", "kein_json", "netz_weg"):
        assert isinstance(ruf[fall]["fehler"]["message"], str) and ruf[fall]["fehler"]["message"]


def test_wer_den_plan_beobachtet_erfaehrt_die_revision_vor_der_antwort(bruecke):
    """Der Fall: Sicherung einspielen. Der Editor speichert gleich danach
    mit der Revision, die er kennt - käme die neue erst nach der Antwort,
    lehnte der Hub das als veraltet ab (``stale_plan``)."""
    abo = bruecke["abo"]
    assert abo["folge"] == [
        ["abo", {"revision": 8, "plan": "main"}],
        ["antwort", {"revision": 8}],
    ]
    # Dieselbe Revision ein zweites Mal wird nicht noch einmal weitergesagt …
    assert abo["nach_gleicher_revision"] == 2
    # … und wer sich abgemeldet hat, hört nichts mehr.
    assert abo["nach_dem_abmelden"] == 2
    assert abo["abgelehnt"] == {"gut": False, "fehler": {"code": "unauthorized", "message": "nein"}}


def test_callservice_wirft_nie_und_sagt_was_nicht_ging(bruecke):
    """Die Oberfläche ruft an dreissig Stellen ``void hass.callService(…)``
    ohne zu fangen. Was nicht ging, steht als Meldung unten - nicht als
    unbehandelter Fehler in der Konsole."""
    dienst = bruecke["dienst"]
    for fall, lauf in dienst.items():
        assert lauf["lauf"] == {"gut": True, "wert": None}, fall
    assert dienst["gut"]["meldung"] is None
    assert dienst["fehlerliste"]["meldung"] == "Stehlampe: Gerät antwortet nicht (und 1 weitere)"
    assert dienst["kein_json"]["meldung"] == "Das hat nicht geklappt."
    assert dienst["kaputt"]["meldung"] == "Interner Fehler"
    assert dienst["netz_weg"]["meldung"] == "Hub nicht erreichbar - nichts geschaltet."
    assert bruecke["dienst_form"]["erste"] == {
        "domain": "light",
        "service": "turn_on",
        "data": {"entity_id": "light.a", "brightness": 128},
    }
    assert bruecke["dienst_form"]["unsinn"] == {
        "domain": "undefined",
        "service": "null",
        "data": {},
    }


def test_ein_abgelehnter_befehl_sperrt_nicht_das_ganze_haus(bruecke):
    """Der Hub lehnt mit 403 auch EINEN Befehl ab («Türschloss und
    Alarmanlage schalten die Erwachsenen»). Das ist kein «Kein Zutritt» für
    die Seite: Die Brücke zeigt den Satz und sieht beim Stand nach - erst
    wenn auch der absagt, steht die Tafel."""
    einer = bruecke["dienst"]["ein_befehl_verboten"]
    assert einer["meldung"] == "Türschloss und Alarmanlage schalten die Erwachsenen."
    assert einer["tafel"] is None
    assert einer["gefragt"] == [
        "POST http://hub.test:8080/api/haus3d/dienst",
        "GET http://hub.test:8080/api/haus3d/stand",
    ]
    weg = bruecke["dienst_zutritt_weg"]
    assert weg["lauf"] == {"gut": True, "wert": None}
    assert weg["tafel"] == "Kein Zutritt"


def test_nach_dem_grundriss_wird_gefragt_bevor_das_bild_geholt_wird(bruecke):
    """Der Fall: Beim leeren Haus holte die Brücke das Bild des
    2D-Grundrisses direkt - ohne Grundriss (die meisten Häuser) antwortet
    der Hub darauf mit 404, und der Browser schreibt jede Antwort ab 400
    als Fehler in die Konsole. Die Auskunft ``/api/grundriss`` antwortet
    immer mit 200 und sagt, ob es ein Bild gibt."""
    grundriss = bruecke["grundriss"]
    keiner = grundriss["keiner"]
    assert keiner["gefragt"] == ["GET http://hub.test:8080/api/grundriss"]
    assert keiner["ab_400"] == 0
    assert keiner["bild"] is False
    einer = grundriss["einer"]
    # Das Bild unter seiner festen Adresse, ohne die Abfrage aus der Auskunft:
    # Was der Hub als Adresse nennt, wird nicht angerufen.
    assert einer["gefragt"] == [
        "GET http://hub.test:8080/api/grundriss",
        "GET http://hub.test:8080/api/grundriss/bild",
    ]
    assert einer["bild"] == "image/png"
    # Ohne brauchbare Auskunft wird das Bild gar nicht erst versucht.
    for fall in ("auskunft_scheitert", "auskunft_unlesbar"):
        assert grundriss[fall]["gefragt"] == ["GET http://hub.test:8080/api/grundriss"], fall
        assert grundriss[fall]["bild"] is False, fall
    # Was kein Bild ist, wird keine Vorlage.
    assert grundriss["kein_bild_dahinter"]["bild"] is False


def test_jede_anfrage_geht_an_die_eigene_herkunft_und_traegt_das_token_im_kopf(bruecke):
    """Entscheid 8 am Werk: Die Brücke kennt keine Hub-Adresse, nur Pfade
    neben der Seite; das Token steht im Kopf und nie in der Adresse. Ohne
    Token schickt sie gar keinen Kopf - «Bearer » mit nichts dahinter wäre
    ein kaputter Kopf, kein leeres Token."""
    anfragen = bruecke["anfragen"]
    assert anfragen["anzahl"] > 15
    assert anfragen["adressen"] == [
        "http://hub.test:8080/api/grundriss",
        "http://hub.test:8080/api/grundriss/bild",
        "http://hub.test:8080/api/haus3d/dienst",
        "http://hub.test:8080/api/haus3d/ruf",
        "http://hub.test:8080/api/haus3d/stand",
    ]
    assert anfragen["ohne_kopf"] == 0
    assert anfragen["ruf_form"] == {"msg": {"type": "neonplan3d/packs/list"}}
    assert anfragen["ohne_token"] == ["Content-Type"]


# ── Das Skript, das holt ────────────────────────────────────────────────────


def test_ein_lfs_zeiger_wird_als_solcher_erkannt():
    zeiger = (
        b"version https://git-lfs.github.com/spec/v1\n"
        b"oid sha256:4d7a214614ab2935c943f9e0ff69d22eadbb8f32b1258daaa5e2ca24d17e2393\n"
        b"size 12345\n"
    )
    assert holen.ist_lfs_zeiger(zeiger)
    assert not holen.ist_lfs_zeiger(b"/*! NeonPlan 3D */ const a = 1;")
    assert not holen.ist_lfs_zeiger(b"")


def test_ein_auffrischen_laesst_stehen_was_von_hand_in_der_herkunft_steht():
    """Der feste Abschnitt gehört dem Skript, der Rest den Menschen: wie man
    auffrischt, die drei Schlüssel, die Symbole. Ein Lauf, der das
    wegschriebe, nähme der nächsten Person die Anleitung."""
    summen = {"LICENSE": "0" * 64, "neonplan3d.js": "1" * 64}
    alt = holen.herkunft_abschnitt("a" * 40, "4.1.2", summen, 1000)
    neu = holen.herkunft_abschnitt("b" * 40, "4.2.0", summen, 2000)
    text = f"# Kopf\n\nvon Hand davor\n\n{alt}\n\nvon Hand danach\n"

    ersetzt = holen.abschnitt_einsetzen(text, neu)

    assert ersetzt.startswith("# Kopf\n\nvon Hand davor\n\n")
    assert ersetzt.endswith("\n\nvon Hand danach\n")
    assert "b" * 40 in ersetzt and "a" * 40 not in ersetzt
    assert "Fassung: 4.2.0" in ersetzt
    # Derselbe Lauf noch einmal ändert nichts.
    assert holen.abschnitt_einsetzen(ersetzt, neu) == ersetzt


def test_die_herkunft_ist_so_wie_das_skript_sie_schriebe():
    """Der feste Abschnitt ist nicht von Hand nachgezogen: Aus den
    Prüfsummen neu erzeugt, steht er genau so in der Datei."""
    groesse = sum(p.stat().st_size for p in ausgeliefert().values())
    abschnitt = holen.herkunft_abschnitt(
        SUMMEN["commit"], SUMMEN["fassung"], SUMMEN["dateien"], groesse
    )
    assert abschnitt in HERKUNFT


def test_eine_leere_herkunft_bekommt_den_abschnitt_angehaengt():
    abschnitt = holen.herkunft_abschnitt("c" * 40, "4.1.2", {"LICENSE": "0" * 64}, 10)
    assert holen.abschnitt_einsetzen("", abschnitt) == abschnitt + "\n"
    assert holen.abschnitt_einsetzen("# Kopf\n", abschnitt) == f"# Kopf\n\n{abschnitt}\n"
