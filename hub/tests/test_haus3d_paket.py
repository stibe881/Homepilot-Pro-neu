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

from homepilot.core import haus3dplan
from homepilot.core.haus3d import SATZ_NICHT_FREIGEGEBEN

from .test_haus3dplan import KAPUTTE_GESTALT, KAPUTTE_LISTEN, RAUM
from .test_haus3dplan import plan as hub_plan
from .test_haus3dplan import stockwerk as hub_stockwerk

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


def test_der_einmal_code_geht_nur_im_koerper_hinaus_und_nie_in_einer_adresse():
    """Entscheid 8 für den Code: Auch er stünde sonst im Protokoll jedes
    Proxys. Und die Anfrage, die ihn einlöst, trägt keinen Zugang - sie
    holt ihn erst."""
    assert not re.search(r"[?&]code=", BRUECKE)
    assert BRUECKE.count("'einloesen'") == 1
    assert "new URL('einloesen', API)" in BRUECKE
    einloesen = BRUECKE[BRUECKE.index("new URL('einloesen', API)") :][:200]
    assert "inhalt: { code }" in einloesen
    assert "ohneZugang: true" in einloesen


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
    # Geladen wird NeonPlan selbst und die feste Liste der eigenen Dateien
    # (Punkt 784) - je ein ausgeschriebenes ``import('./name.js')``, nie ein
    # Name aus Daten oder Adressen. Früher stand hier "genau ein Import"; die
    # Liste ist die Verallgemeinerung, nicht eine Lockerung: Jede Datei darin
    # muss im Paket liegen, auf der Hub-Seite eine Einzelroute haben und
    # neben der Brücke (nie in neonplan/) wohnen - test_haus3d_erweiterungen.py.
    importe = re.findall(r"\bimport\(([^)]*)\)", BRUECKE)
    liste = re.findall(r"\['([a-z0-9_]+\.js)', \(\) => import\('\./([a-z0-9_]+\.js)'\)\]", BRUECKE)
    assert liste and all(a == b for a, b in liste)
    assert importe == ["'./neonplan/neonplan3d.js'"] + [f"'./{name}'" for name, _ in liste]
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
    gut: b.zugangAusFragment(marke({ url: 'https://hub.test', code: 'einmal-code', name: 'Stibe' })),
    ohne_marke: b.zugangAusFragment('#etwas=anderes'),
    kaputt: b.zugangAusFragment('#zugang=%7Bhalb'),
    ohne_code: b.zugangAusFragment(marke({ url: 'https://hub.test', code: '  ' })),
    code_kein_text: b.zugangAusFragment(marke({ url: 'https://hub.test', code: 12 })),
    ohne_adresse: b.zugangAusFragment(marke({ code: 'einmal-code' })),
    kein_objekt: b.zugangAusFragment('#zugang=%22abc%22'),
    // Ein Token im Fragment ist kein Zugang mehr - auch nicht neben einem Code.
    nur_token: b.zugangAusFragment(marke({ url: 'https://hub.test', token: 'abc' })),
    token_neben_code: b.zugangAusFragment(marke({ url: 'https://hub.test', token: 'abc', code: 'einmal-code' })),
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
    aus_link: finden(marke({ url: 'https://haus.example', code: 'einmal-code' }), { url: HIER, token: 'aus-der-app' }),
    // Ein Token im Fragment gilt nicht (und steht danach trotzdem nicht mehr in der Adresse):
    // Die Brücke fällt auf die Anmeldung der Web-Fassung zurück, als stünde nichts da.
    token_im_link: finden(marke({ url: HIER, token: 'aus-dem-link' }), { url: HIER, token: 'aus-der-app' }),
    token_im_link_ohne_app: finden(marke({ url: HIER, token: 'aus-dem-link' }), null),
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
    fragment: imRahmen(marke({ url: HIER, code: 'einmal-code' }), null, { url: HIER, token: 'aus-der-app' }),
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
  // Der Satz, mit dem der Hub «gibt es nicht» und «darfst du nicht sehen» gleich
  // beantwortet - er kommt vom Hub (dritter Aufrufwert), nicht aus einer Abschrift.
  const SATZ_NICHT_FREIGEGEBEN = process.argv[3];
  const absage = (...paare) => ({
    dienst: { status: 200, koerper: { ok: false, ausgefuehrt: 0, fehler: paare.map(([entity_id, message]) => ({ entity_id, message })) } },
  });
  aus.dienst = {
    gut: await dienst({ dienst: gut }, 'light', 'turn_on', { entity_id: 'light.a', brightness: 128 }),
    fehlerliste: await dienst({ dienst: { status: 200, koerper: { ok: false, ausgefuehrt: 0, fehler: [{ entity_id: 'light.a', message: 'Gerät antwortet nicht' }, { entity_id: 'cover.a', message: 'x' }] } } }, 'light', 'turn_on', { entity_id: ['light.a', 'cover.a'] }),
    // Ein Gerät, das die Brücke nicht kennt (ein Kind sieht ein fremdes weder im
    // Stand noch bei den Einträgen): Der Hub lässt die Kennung bewusst aus dem
    // Satz - sie wieder davorzusetzen verriete, was im Haus steht.
    unbekanntes_geraet: await dienst(absage(['light.demo_light_livingroom', SATZ_NICHT_FREIGEGEBEN]), 'light', 'turn_on', { entity_id: 'light.demo_light_livingroom' }),
    unbekanntes_geraet_und_weitere: await dienst(absage(['light.demo_light_livingroom', SATZ_NICHT_FREIGEGEBEN], ['light.demo_light_kitchen', SATZ_NICHT_FREIGEGEBEN]), 'light', 'turn_on', { entity_id: ['light.demo_light_livingroom', 'light.demo_light_kitchen'] }),
    // Bekannt, aber ohne eigenen Namen: Die Kennung ist auch hier kein Name.
    geraet_ohne_namen: await dienst(absage(['cover.a', 'Gerät antwortet nicht']), 'cover', 'open_cover', { entity_id: 'cover.a' }),
    ohne_kennung: await dienst(absage([undefined, 'Das geht nicht.']), 'light', 'turn_on', {}),
    // Nennt der Satz das Gerät schon beim Namen (so sagt es der Hub bei einem
    // Fernseher: «Wohnzimmer TV» kennt nur lauter und leiser), steht er nicht doppelt davor.
    satz_nennt_den_namen: await dienst(absage(['light.a', '«Stehlampe» kennt nur lauter und leiser, keine feste Lautstärke.']), 'light', 'turn_on', { entity_id: 'light.a' }),
    satz_nennt_den_namen_klein: await dienst(absage(['light.a', 'Die stehlampe antwortet nicht.']), 'light', 'turn_on', { entity_id: 'light.a' }),
    // Ein Wortstück ist kein Name: «Stehlampen-Gruppe» ist nicht «Stehlampe».
    satz_nennt_nur_ein_wortstueck: await dienst(absage(['light.a', 'Die Stehlampen-Gruppe antwortet nicht.']), 'light', 'turn_on', { entity_id: 'light.a' }),
    // Das Wortstück steht VOR dem echten Wort: Wer nur die erste Fundstelle
    // prüfte, setzte den Namen doppelt davor.
    satz_nennt_den_namen_nach_einem_wortstueck: await dienst(absage(['light.a', 'Die Stehlampen-Gruppe und die Stehlampe antworten nicht.']), 'light', 'turn_on', { entity_id: 'light.a' }),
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
        [node, "-", str(PAKET / "bruecke.js"), SATZ_NICHT_FREIGEGEBEN],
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


def test_im_fragment_steht_nur_ein_einmal_code_und_ein_token_darin_gilt_nicht(bruecke):
    """Der Fall: Chromium schreibt die Adresse samt Fragment beim Laden in
    seinen Verlauf; ``replaceState`` säubert nur die Adresszeile. Stünde
    das Token im Fragment, wäre der Eintrag ein Anmelde-Link für die ganze
    Schnittstelle. Also liest die Brücke dort einen Code und sonst nichts -
    und die Adresse aus dem Zugang nimmt sie gar nicht erst mit: Sie spricht
    nur mit dem Hub, der die Seite ausliefert."""
    assert bruecke["fragment"] == {
        "gut": {"code": "einmal-code"},
        "ohne_marke": None,
        "kaputt": None,
        "ohne_code": None,
        "code_kein_text": None,
        "ohne_adresse": None,
        "kein_objekt": None,
        # Ein Token im Fragment ist kein Zugang - auch nicht neben einem Code.
        "nur_token": None,
        "token_neben_code": {"code": "einmal-code"},
    }


def test_der_code_aus_dem_link_wird_getilgt_und_noch_nichts_gemerkt(bruecke):
    """Entscheid 8 und Nr. 1: Das Fragment wird getilgt. Gemerkt wird erst das
    Token, und das erst, wenn der Hub den Code eingelöst hat (``verbinden``,
    siehe die Probe unten) - vorher liegt nichts im Speicher des Reiters, und
    der Zugang wartet mit seinem Code. Der Link gewinnt gegen die
    Einstellungen der Web-Fassung."""
    link = bruecke["zugang"]["aus_link"]
    assert link["zugang"] == {"token": "", "quelle": "link", "panel": False, "code": "einmal-code"}
    assert link["getilgt"] == ["/haus3d/"]
    assert link["sitzung"] == {}
    # Dauerhaft liegt nur, was die Web-Fassung selbst hingelegt hat.
    assert list(link["dauerhaft"]) == ["homepilot.settings"]
    # Ein Token im Fragment verschwindet aus der Adresszeile und gilt nicht:
    # Es gilt, was ohne Link gälte.
    token = bruecke["zugang"]["token_im_link"]
    assert token["getilgt"] == ["/haus3d/"]
    assert token["zugang"] == {"token": "aus-der-app", "quelle": "app", "panel": False}
    assert token["sitzung"] == {}
    ohne_app = bruecke["zugang"]["token_im_link_ohne_app"]
    assert ohne_app["getilgt"] == ["/haus3d/"]
    assert ohne_app["zugang"] == {"token": "", "quelle": "offen", "panel": False}
    assert "aus-dem-link" not in json.dumps(ohne_app)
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


def test_die_meldezeile_setzt_die_kennung_eines_unbekannten_geraets_nicht_vor_den_satz(bruecke):
    """Der Fall: Ein Kind schaltet ein Gerät, das für es nicht freigegeben ist
    (die Oberfläche zeigt das ganze gezeichnete Haus). Der Hub antwortet mit
    ``SATZ_NICHT_FREIGEGEBEN`` und lässt die Kennung bewusst aus dem Satz -
    die Brücke setzte sie als «Name: » wieder davor, denn ``nameVon`` gibt für
    ein unbekanntes Gerät die Kennung selbst zurück. In der Meldezeile stand
    «light.demo_light_livingroom: Das lässt sich von hier nicht schalten …»:
    ein Kind erfuhr so die Kennung eines Geräts, das es nicht sehen darf."""
    dienst = bruecke["dienst"]
    einzeln = dienst["unbekanntes_geraet"]["meldung"]
    assert einzeln == SATZ_NICHT_FREIGEGEBEN
    # «(und N weitere)» gilt weiter - und auch dort steht keine Kennung.
    mehrere = dienst["unbekanntes_geraet_und_weitere"]["meldung"]
    assert mehrere == f"{SATZ_NICHT_FREIGEGEBEN} (und 1 weitere)"
    for meldung in (einzeln, mehrere):
        assert "light." not in meldung and "demo_" not in meldung
    # Ein bekanntes Gerät ohne eigenen Namen heisst auch nicht wie seine Kennung.
    assert dienst["geraet_ohne_namen"]["meldung"] == "Gerät antwortet nicht"
    assert dienst["ohne_kennung"]["meldung"] == "Das geht nicht."
    # Der Name eines bekannten Geräts bleibt vorn - er ist das, was man sieht.
    assert dienst["fehlerliste"]["meldung"].startswith("Stehlampe: ")


def test_die_meldezeile_nennt_den_namen_nicht_doppelt_wenn_der_satz_ihn_schon_nennt(bruecke):
    """Der Fall: Der Hub sagt bei einem Fernseher, der Wohnzimmer TV heisst,
    «Wohnzimmer TV» kennt nur lauter und leiser (mit Anführungszeichen, dann
    der Rest des Satzes). Die Brücke setzte «Wohnzimmer TV: » davor - der
    Name stand zweimal in einer Zeile, die acht Sekunden hält. Gemeint ist
    der Name als Wort: «Stehlampen-Gruppe» nennt die «Stehlampe» nicht, und
    dort bleibt der Vorsatz, sonst wüsste man nicht, welches Gerät nicht
    antwortet."""
    dienst = bruecke["dienst"]
    assert (
        dienst["satz_nennt_den_namen"]["meldung"]
        == "«Stehlampe» kennt nur lauter und leiser, keine feste Lautstärke."
    )
    assert dienst["satz_nennt_den_namen_klein"]["meldung"] == "Die stehlampe antwortet nicht."
    assert (
        dienst["satz_nennt_nur_ein_wortstueck"]["meldung"]
        == "Stehlampe: Die Stehlampen-Gruppe antwortet nicht."
    )
    # Auch wenn ein Wortstück früher im Satz steht als das echte Wort.
    assert (
        dienst["satz_nennt_den_namen_nach_einem_wortstueck"]["meldung"]
        == "Die Stehlampen-Gruppe und die Stehlampe antworten nicht."
    )


def test_der_name_zaehlt_als_genannt_nur_wenn_er_als_ganzes_wort_im_satz_steht(bedienung):
    """Die Ränder von ``nenntName``, einzeln festgehalten: Ein Satz, der mit
    dem blossen Namen beginnt, nennt ihn schon (sonst stünde er doppelt); ein
    längeres Wort davor («Wandstehlampe») oder eine Ziffer dahinter
    («Lampe 20» für «Lampe 2») nennt ihn nicht - dort bleibt der Vorsatz, sonst
    wüsste man nicht, welches Gerät nicht antwortet."""
    n = bedienung["nennt_name"]
    assert n["am_satzanfang"] is True
    assert n["in_anfuehrungszeichen"] is True
    assert n["am_satzende"] is True
    assert n["wortanfang_davor"] is False
    assert n["ziffer_dahinter"] is False
    assert n["ziffer_davor"] is False
    assert n["leerer_name"] is False


def test_ein_grosser_plan_ausserhalb_des_schliessens_geht_gewoehnlich_hinaus(bedienung):
    """Gegenprobe zur sofortigen Absage: Sie gilt nur, wenn die Seite gerade
    verlassen wird. Sonst wäre jeder Plan über 60000 Bytes im Alltag abgelehnt."""
    g = bedienung["gross_ohne_verlassen"]
    assert g["gefragt"] == [{"art": "neonplan3d/building/save", "keepalive": False}]
    assert g["ausgang"]["gut"] is True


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


# ── Bedienung, Frist und Zugang: die Brücke mit nachgestellter Tastatur und Uhr ──
#
# Die erste Probe stellt eine Seite nach, die nur mitschreibt. Was hier folgt,
# braucht mehr: wo der Fokus steht, was gesperrt ist (``inert``), welche Wecker
# gestellt sind und was ein Wechsel des Fragments auslöst. Also eine zweite
# Probe mit einer Seite, die das weiss - und einer Uhr, die nur läuft, wenn
# die Probe sie auslöst. Ein Name, den die Brücke (noch) nicht hat, ist dort
# ``undefined`` und lässt nur den Fall scheitern, der ihn braucht.
#
# Den Weg der Tab-Taste durch die echte Oberfläche misst nur ein Browser
# (scripts/probe.mjs); hier steht, was die Brücke dafür tut.

BEDIENUNGS_PROBE = r"""
const fs = require('fs');
const quelle = fs.readFileSync(process.argv[2], 'utf8');
const schnitt = quelle.lastIndexOf('\nstart();');
if (schnitt < 0) throw new Error('Der Anlauf «start();» fehlt am Ende der Brücke');

const HIER = 'http://hub.test:8080';
const BASIS = HIER + '/haus3d/';

// Eine Ablehnung, die niemand auffängt, stünde im Browser nur in der Konsole, und der Knopf
// behielte seinen Zustand «es läuft»: Hier wird sie mitgeschrieben, statt die Probe abzubrechen.
const unbehandelt = [];
process.on('unhandledRejection', (grund) => unbehandelt.push(grund && grund.message ? grund.message : String(grund)));

// ── eine frische, nachgestellte Seite ──
// Anders als die erste Probe weiss sie, wo der Fokus steht, was gesperrt ist
// (inert), welche Wecker gestellt sind und was ein Fragment-Wechsel auslöst.
function seite({ imRahmen = false, hash = '' } = {}) {
  const gewesen = { fokus: [], versucht: 0, neuGeladen: 0, getilgt: [], dateiauswahl: [] };
  const zustand = { hatFokus: true, imTipp: false };
  const wecker = [];
  const hoerer = {};
  const dok = {};
  let hub = () => null;
  const enthaelt = (wurzel, k) => {
    for (let x = k; x; x = x.eltern) if (x === wurzel) return true;
    return false;
  };
  const gesperrt = (k) => {
    for (let x = k; x; x = x.eltern) if (x.inert) return true;
    return false;
  };
  class Ding {
    constructor(tag = 'div') {
      this.tag = tag; this.kinder = []; this.eltern = null; this.textContent = '';
      this.attribute = {}; this.id = ''; this.className = ''; this.hoerer = {};
      this.entfernt = false; this._inert = false; this._hidden = false; this.gezeigt = false;
      // Für ein Dateifeld: was ein Browser daran kennt (Auswahl, Endungen, Wert).
      this.files = null; this.value = ''; this.accept = ''; this.type = '';
    }
    // Ein Klick auf ein Dateifeld öffnet die Auswahl - und der Browser erlaubt das
    // nur, solange der Tipp läuft (Safari: nur synchron). Die Probe hält fest, ob
    // der Aufruf IM Tipp kam und was das Feld da trug. Sonst löst der Klick die Hörer aus.
    click() {
      if (this.tag === 'input' && this.type === 'file') {
        gewesen.dateiauswahl.push({ im_tipp: zustand.imTipp === true, accept: this.accept, im_dokument: enthaelt(dok.body, this), versteckt: this.hidden === true, wert_leer: this.value === '' });
        return;
      }
      for (const tun of this.hoerer.click || []) tun({ target: this });
    }
    set hidden(wert) { this._hidden = Boolean(wert); if (!wert) this.gezeigt = true; }
    get hidden() { return this._hidden; }
    // Ein Browser nimmt dem Fokus, was er gesperrt hat.
    set inert(wert) {
      this._inert = Boolean(wert);
      if (this._inert && enthaelt(this, dok.activeElement)) dok.activeElement = dok.body;
    }
    get inert() { return this._inert; }
    get isConnected() { return !this.entfernt; }
    append(...neue) { for (const k of neue) { k.eltern = this; k.entfernt = false; this.kinder.push(k); } }
    // Wie im Browser, soweit die Brücke es braucht: vor ein Kind setzen (ohne Bezug ans Ende) und suchen nach Tag oder .Klasse.
    insertBefore(neu, bezug) {
      neu.eltern = this; neu.entfernt = false;
      const stelle = bezug ? this.kinder.indexOf(bezug) : -1;
      if (stelle < 0) this.kinder.push(neu); else this.kinder.splice(stelle, 0, neu);
      return neu;
    }
    querySelectorAll(wahl) {
      const passt = (k) => (wahl.startsWith('.') ? k.className.split(' ').includes(wahl.slice(1)) : k.tag === wahl);
      const treffer = [];
      const lauf = (wurzel) => { for (const k of wurzel.kinder) { if (passt(k)) treffer.push(k); lauf(k); } };
      lauf(this);
      return treffer;
    }
    querySelector(wahl) { return this.querySelectorAll(wahl)[0] ?? null; }
    prepend(...neue) { for (const k of neue) { k.eltern = this; k.entfernt = false; this.kinder.unshift(k); } }
    replaceChildren(...neue) { for (const k of [...this.kinder]) k.remove(); this.append(...neue); }
    remove() {
      if (enthaelt(this, dok.activeElement)) dok.activeElement = dok.body;
      if (this.eltern) this.eltern.kinder = this.eltern.kinder.filter((k) => k !== this);
      this.eltern = null; this.entfernt = true;
    }
    setAttribute(name, wert) { this.attribute[name] = String(wert); }
    getAttribute(name) { return name in this.attribute ? this.attribute[name] : null; }
    hasAttribute(name) { return name in this.attribute; }
    removeAttribute(name) { delete this.attribute[name]; }
    addEventListener(art, tun) { (this.hoerer[art] ||= []).push(tun); }
    removeEventListener() {}
    contains(k) { return enthaelt(this, k); }
    get firstElementChild() { return this.kinder[0] ?? null; }
    // Wie im Browser: die Kinder als Liste und der Tag gross geschrieben (die Brücke sucht danach den Knopf, auf dem der Fokus stand).
    get children() { return this.kinder; }
    get tagName() { return this.tag.toUpperCase(); }
    // Ein gesperrtes oder abgehängtes Element nimmt keinen Fokus - wie im Browser.
    focus() {
      gewesen.versucht += 1;
      if (gesperrt(this) || this.entfernt) return;
      gewesen.fokus.push(this);
      dok.activeElement = this;
    }
  }
  const suche = (wurzel, id) => {
    if (wurzel.id === id && !wurzel.entfernt) return wurzel;
    for (const k of wurzel.kinder) { const f = suche(k, id); if (f) return f; }
    return null;
  };
  const baue = (tag, id, ...kinder) => { const d = new Ding(tag); d.id = id; d.append(...kinder); return d; };
  const titel = baue('h1', 'tafel-titel'); titel.textContent = '3D-Haus';
  const text = baue('p', 'tafel-text'); text.textContent = 'Wird geladen …';
  const haus = baue('main', 'haus');
  const tafel = baue('div', 'tafel', baue('div', '', titel, text, baue('div', 'tafel-knoepfe')));
  const meldungen = baue('div', 'meldungen');
  dok.body = baue('body', '', haus, tafel, meldungen);
  dok.activeElement = dok.body;
  dok.getElementById = (id) => suche(dok.body, id);
  dok.createElement = (tag) => new Ding(tag);
  dok.addEventListener = (art, tun) => { (dok.hoerer ||= {})[art] = [...((dok.hoerer || {})[art] || []), tun]; };
  dok.hasFocus = () => zustand.hatFokus;
  dok.visibilityState = 'visible';

  const speicher = () => {
    const karte = new Map();
    return {
      getItem: (k) => (karte.has(k) ? karte.get(k) : null),
      setItem: (k, w) => void karte.set(k, String(w)),
      removeItem: (k) => void karte.delete(k),
      alles: () => Object.fromEntries(karte),
    };
  };
  const location = { href: BASIS + hash, origin: HIER, pathname: '/haus3d/', search: '', hash, reload: () => { gewesen.neuGeladen += 1; } };
  const fenster = {
    open: () => null,
    addEventListener: (art, tun) => { (hoerer[art] ||= []).push(tun); },
    removeEventListener() {},
    matchMedia: () => ({ matches: false, addEventListener() {} }),
  };
  fenster.self = fenster;
  fenster.top = imRahmen ? {} : fenster;
  const welt = {
    window: fenster,
    location,
    document: dok,
    navigator: { maxTouchPoints: 0 },
    history: {
      replaceState: (_z, _t, adresse) => {
        gewesen.getilgt.push(adresse);
        const i = String(adresse).indexOf('#');
        location.hash = i < 0 ? '' : String(adresse).slice(i);
      },
    },
    sessionStorage: speicher(),
    localStorage: speicher(),
    customElements: { define() {}, get() {} },
    HTMLElement: class {},
    HTMLAnchorElement: class {},
    WebSocket: class {},
    requestAnimationFrame: (tun) => tun(),
    // Keine Uhr läuft wirklich: Die Probe löst gestellte Wecker selbst aus.
    setTimeout: (tun, frist) => { const w = { tun, frist, weg: false }; wecker.push(w); return w; },
    clearTimeout: (w) => { if (w) w.weg = true; },
    setInterval: () => 0,
    fetch: async (adresse, wahl) => {
      let antwort = hub({
        adresse: String(adresse),
        methode: wahl.method,
        inhalt: wahl.body === undefined ? null : JSON.parse(wahl.body),
        keepalive: wahl.keepalive === true,
        kopf: wahl.headers,
      });
      // Ein Hub, der erst später antwortet (die Probe gibt die Antwort frei, wann
      // sie will): Nur dann wird gewartet - alle anderen Fälle bleiben im selben Takt.
      if (antwort && typeof antwort.then === 'function') antwort = await antwort;
      if (antwort === null) throw new TypeError('Failed to fetch');
      // Der Körper kommt nicht: Er endet erst, wenn die Anfrage abgebrochen wird.
      const haengt = () =>
        new Promise((_, nein) =>
          wahl.signal.addEventListener('abort', () =>
            nein(Object.assign(new Error('The operation was aborted.'), { name: 'AbortError' })),
          ),
        );
      return {
        status: antwort.status,
        headers: { get: () => null },
        json: async () => {
          if (antwort.haengt) return haengt();
          if (antwort.koerper === undefined) throw new SyntaxError('kein JSON');
          return antwort.koerper;
        },
        blob: async () => (antwort.haengt ? haengt() : antwort.bild ?? { size: 0, type: '' }),
      };
    },
  };
  return {
    welt, Ding, dok, location, gewesen, zustand, wecker, hoerer,
    orte: { haus, tafel, meldungen },
    finde: (id) => dok.getElementById(id),
    hubSetzen: (neu) => { hub = neu; },
    // Die Texte der Elemente, auf die eine Liste von Kennungen zeigt.
    texte: (kennungen) =>
      String(kennungen ?? '').split(/\s+/).filter(Boolean).map((id) => { const d = dok.getElementById(id); return d ? d.textContent : null; }),
    // Die Zeilen unten: Text und Knöpfe je Zeile.
    zeilen: () => meldungen.kinder.map((z) => ({ text: z.kinder[0].textContent, knoepfe: z.kinder.filter((k) => k.tag === 'button').map((k) => k.textContent), klasse: z.className })),
  };
}

// Die Namen, die die Probe aus der Brücke braucht. Ein Name, den es (noch)
// nicht gibt, ist hier `undefined` und lässt nur den Fall scheitern, der ihn
// braucht - nicht die ganze Probe.
const NAMEN = [
  'start', 'knopf', 'tafelZeigen', 'tafelWeg', 'pause', 'standGekommen', 'fremdesZiel', 'shopZusatz',
  'nachFragen', 'frageZu', 'frageTaste', 'planHinweis', 'callWS', 'callService', 'verbinden',
  'grundrissHolen', 'ohneSchlusspunkt', 'nachHashwechsel', 'beimVerlassen', 'passtZumUeberleben', 'nenntName',
  // Ein Grundriss aus einer Datei: die reinen Teile und die Grenzen, die dem Hub gleichen müssen.
  'subscribeMessage', 'melden', 'meldeDauer', 'dateiAuswerten', 'bilderAuswaehlen', 'eingespieltSatz', 'planZahlen',
  'planGroesseSatz', 'dateiGroesseSatz', 'mitPunkt', 'HUB_PLAN_ZEICHEN', 'HUB_BILD_ZEICHEN', 'HUB_BILDER',
  'HUB_BILDER_GESAMT', 'HUB_TIEFE', 'DATEI_HOECHSTENS', 'DATEI_ENDUNGEN', 'dazwischenGespeichert', 'planBeschaffenheitSatz',
  // Runde 3: ein offener Ausgang, die Form der Räume, was ein Plan an Bildern nennt.
  'ausgangUnklar', 'unklarSatz', 'planTexte', 'planGestaltSatz', 'SATZ_UNKLAR', 'SATZ_ABGERISSEN', 'SATZ_SCHON_GEZEICHNET',
  // Runde 4: wann sich ein Bild nachholen lässt.
  'istWiederholbar', 'SATZ_BILD_NACHHOLEN', 'planZeile',
];
const laden = (welt) =>
  new Function(
    ...Object.keys(welt),
    `${quelle.slice(0, schnitt)}
return {
  ${NAMEN.map((name) => `${name}: typeof ${name} === 'undefined' ? undefined : ${name}`).join(',\n  ')},
  alsPanel: (neu) => { panel = neu; },
  alsLeitung: (neu) => { ws = neu; },
  alsPlanLeer: (wert) => { planLeer = wert; },
  alsNutzer: (neu) => { kern.user = neu; },
  alsGrundriss: (neu) => { grundriss = neu; },
  grundrissJetzt: () => grundriss,
  planLeerJetzt: () => planLeer,
  einspielenJetzt: () => (typeof einspielenLaeuft === 'undefined' ? false : einspielenLaeuft),
};`,
  )(...Object.values(welt));

const versuch = async (tun) => {
  try {
    return { gut: true, wert: (await tun()) ?? null };
  } catch (fehler) {
    return { gut: false, fehler: fehler instanceof Error ? { name: fehler.name, text: fehler.message } : fehler };
  }
};
const weiter = () => new Promise((fertig) => setImmediate(fertig));
const warten = async (mal = 2) => { for (let i = 0; i < mal; i += 1) await weiter(); };
const marke = (zugang) => '#zugang=' + encodeURIComponent(JSON.stringify(zugang));

// Das Haus steht: ein Wirt mit einem Knopf im Schatten, auf dem der Fokus sitzt.
const hausStellen = (s, b) => {
  const wirt = new s.Ding('neonplan3d-panel');
  s.orte.haus.append(wirt);
  const imHaus = new s.Ding('a');
  imHaus.textContent = 'Problem melden';
  wirt.shadowRoot = { activeElement: imHaus };
  s.dok.activeElement = wirt;
  b.alsPanel(wirt);
  return { wirt, imHaus };
};
const leerStand = { states: {}, entities: {}, devices: {}, areas: {}, config: {}, user: { name: 'Probe', is_admin: false }, plan: { revision: 1, leer: false } };

(async () => {
  const aus = {};

  // ── Verweise nach aussen: wer bekommt welchen Satz (Befund 3) ──
  {
    const s = seite();
    const b = laden(s.welt);
    const ziele = {
      shop: 'https://mastershort.de/neonplan3d/?lang=de',
      konto: 'https://mastershort.de/my-account/?lang=de&src=neonplan-app',
      www: 'https://www.mastershort.de/neonplan3d/',
      druck: 'https://print.mastershort.de/',
      umwandler: 'https://neonplan3d.mastershort.de/import/?lang=de',
      handbuch: 'https://neonplan.app/docs/',
      github: 'https://github.com/Mastershort/neonplan3d/issues/new/choose',
      aehnlich: 'https://mastershort.de.example.org/',
      angehaengt: 'https://notmastershort.de/',
      // Dieselben Gegenfälle MIT einem Pfad, auf dem der echte Shop warnt: Die
      // Warnung hängt am Host UND am Pfad, und ein Host, der bloss so endet
      // oder so beginnt, ist nicht der Shop - auch nicht unter dem Shop-Pfad.
      druck_mit_shop_pfad: 'https://print.mastershort.de/neonplan3d/',
      druck_mit_konto_pfad: 'https://print.mastershort.de/my-account/',
      umwandler_mit_shop_pfad: 'https://neonplan3d.mastershort.de/neonplan3d/?lang=de',
      angehaengt_mit_shop_pfad: 'https://notmastershort.de/neonplan3d/',
      aehnlich_mit_konto_pfad: 'https://mastershort.de.example.org/my-account/',
      aehnlich_mit_shop_pfad: 'https://mastershort.de.example.org/en/neonplan3d/',
      www_unter_fremdem_host: 'https://www.notmastershort.de/my-account/',
      // Dieselbe Herkunft, aber nicht jede Seite dort ist der Shop.
      shop_en: 'https://mastershort.de/en/neonplan3d/?lang=en',
      supporter: 'https://mastershort.de/neonplan3d/unterstuetzer/?lang=de',
      supporter_en: 'https://mastershort.de/en/neonplan3d/supporters/?lang=en',
      konto_unter: 'https://mastershort.de/my-account/orders/',
      datenschutz: 'https://mastershort.de/datenschutz/',
      datenschutz_www: 'https://www.mastershort.de/datenschutz/',
      aehnlicher_pfad: 'https://mastershort.de/neonplan3d-spiel/',
      gross: 'https://MASTERSHORT.de//Neonplan3D/',
    };
    aus.zusatz = {};
    aus.rueckfrage_texte = {};
    for (const [name, adresse] of Object.entries(ziele)) {
      const ziel = b.fremdesZiel(adresse, BASIS);
      aus.zusatz[name] = await versuch(() => b.shopZusatz(ziel));
      b.nachFragen(ziel);
      const frage = s.finde('frage');
      aus.rueckfrage_texte[name] = frage.kinder[0].kinder.filter((k) => k.tag === 'p').map((k) => k.textContent);
      b.frageZu();
    }
  }

  // ── Die Rückfrage: Name, Sperre, Fokus (Befund 13) ──
  {
    const s = seite();
    const b = laden(s.welt);
    const { imHaus } = hausStellen(s, b);
    const ziel = b.fremdesZiel('https://github.com/Mastershort/neonplan3d/issues/new/choose', BASIS);
    b.nachFragen(ziel);
    const frage = s.finde('frage');
    const knoepfe = frage.kinder[0].kinder.find((k) => k.tag === 'div' && k.className === 'knoepfe').kinder;
    const [nein, ja] = knoepfe;
    aus.frage_offen = {
      rolle: frage.getAttribute('role'),
      modal: frage.getAttribute('aria-modal'),
      name: s.texte(frage.getAttribute('aria-labelledby')),
      beschreibung: s.texte(frage.getAttribute('aria-describedby')),
      haus_gesperrt: s.orte.haus.inert,
      meldungen_gesperrt: s.orte.meldungen.inert,
      fokus: s.dok.activeElement.textContent,
    };
    // Tab am Ende der Rückfrage geht zum Anfang, Umschalt+Tab am Anfang zum Ende.
    const taste = (key, shiftKey, aktiv) => {
      aktiv.focus();
      const merk = { verhindert: 0, angehalten: 0 };
      b.frageTaste({ key, shiftKey, preventDefault: () => { merk.verhindert += 1; }, stopPropagation: () => { merk.angehalten += 1; } });
      return { fokus: s.dok.activeElement.textContent, ...merk };
    };
    aus.frage_tab = {
      von_oeffnen_vor: taste('Tab', false, ja),
      von_abbrechen_zurueck: taste('Tab', true, nein),
      von_abbrechen_vor: taste('Tab', false, nein),
    };
    // Eine zweite Rückfrage über der ersten: Der Fokus kehrt dorthin zurück, wo er VOR der ersten war.
    b.nachFragen(b.fremdesZiel('https://discord.gg/SSdVVFsev7', BASIS));
    aus.frage_ersetzt = { offen: s.finde('frage') !== null, haus_gesperrt: s.orte.haus.inert };
    const escape = taste('Escape', false, s.finde('frage').kinder[0].kinder.find((k) => k.className === 'knoepfe').kinder[0]);
    aus.frage_zu = {
      weg: s.finde('frage') === null,
      haus_gesperrt: s.orte.haus.inert,
      meldungen_gesperrt: s.orte.meldungen.inert,
      fokus_wieder_im_haus: s.dok.activeElement === imHaus,
      escape_angehalten: escape.angehalten,
    };
    // Steht die Tafel über dem Haus, gibt das Schliessen der Rückfrage es nicht frei.
    b.tafelZeigen('Pause', 'Dein Zugang gilt ab 07:00 wieder.', []);
    b.nachFragen(ziel);
    aus.frage_ueber_tafel = { tafel_gesperrt: s.orte.tafel.inert, haus_gesperrt: s.orte.haus.inert };
    b.frageZu();
    aus.frage_ueber_tafel_zu = { tafel_gesperrt: s.orte.tafel.inert, haus_gesperrt: s.orte.haus.inert };
    b.tafelWeg();
    aus.frage_ueber_tafel_weg = { haus_gesperrt: s.orte.haus.inert, meldungen_gesperrt: s.orte.meldungen.inert };
  }

  // ── Wohin der Fokus geht, wenn die Rückfrage oder die Tafel zugeht (Nachlese zu 13 und 14) ──
  {
    const taste = (s, b, key) => b.frageTaste({ key, shiftKey: false, preventDefault() {}, stopPropagation() {} });
    const ziel = (b) => b.fremdesZiel('https://github.com/Mastershort/neonplan3d/issues/new/choose', BASIS);
    // Die Rückfrage steht, dann kommt die Pause darüber: Escape gibt die Rückfrage frei,
    // die Tafel steht noch - der Fokus gehört ihr, nicht dem gesperrten Haus.
    {
      const s = seite();
      const b = laden(s.welt);
      const { imHaus } = hausStellen(s, b);
      b.nachFragen(ziel(b));
      const zurueck = b.knopf('Zurück zu HomePilot', () => {}, true);
      b.tafelZeigen('Pause', 'Dein Zugang gilt ab 07:00 wieder.', [zurueck]);
      const waehrend = { in_frage: s.finde('frage').contains(s.dok.activeElement) };
      taste(s, b, 'Escape');
      aus.fokus_frage_ueber_tafel = {
        waehrend_offen: waehrend,
        nach_escape_auf_tafelknopf: s.dok.activeElement === zurueck,
        haus_gesperrt: s.orte.haus.inert,
        tafel_gesperrt: s.orte.tafel.inert,
      };
      // Und erst wenn die Tafel geht, kehrt er dorthin zurück, wo er vor allem war.
      b.tafelWeg();
      aus.fokus_frage_ueber_tafel.nach_tafel_wieder_im_haus = s.dok.activeElement === imHaus;
    }
    // Dieselbe Rückfrage über einer Tafel ohne Knopf: der Fokus geht auf die Tafel selbst.
    {
      const s = seite();
      const b = laden(s.welt);
      hausStellen(s, b);
      b.nachFragen(ziel(b));
      b.tafelZeigen('Kein Zutritt', 'Gäste sehen das 3D-Haus nicht.', []);
      taste(s, b, 'Escape');
      aus.fokus_frage_ueber_tafel_ohne_knopf = {
        auf_tafel: s.dok.activeElement === s.orte.tafel,
        tabindex: s.orte.tafel.getAttribute('tabindex'),
      };
    }
    // Die Tafel geht, während die Rückfrage noch offen ist: Der Fokus bleibt in der Rückfrage
    // und kehrt erst mit ihr ins Haus zurück.
    {
      const s = seite();
      const b = laden(s.welt);
      const { imHaus } = hausStellen(s, b);
      b.nachFragen(ziel(b));
      b.tafelZeigen('Pause', 'Dein Zugang gilt ab 07:00 wieder.', [b.knopf('Zurück zu HomePilot', () => {}, true)]);
      b.tafelWeg();
      const waehrend = { in_frage: s.finde('frage').contains(s.dok.activeElement), haus_gesperrt: s.orte.haus.inert };
      taste(s, b, 'Escape');
      aus.fokus_tafel_geht_unter_frage = { waehrend_offen: waehrend, danach_im_haus: s.dok.activeElement === imHaus };
    }
    // Die Tafel kommt und geht: Der Fokus ist danach wieder im Haus, auch nach mehreren Tafeln hintereinander.
    {
      const s = seite();
      const b = laden(s.welt);
      const { imHaus } = hausStellen(s, b);
      b.tafelZeigen('Hub nicht erreichbar', 'Der nächste Versuch läuft von selbst.', [b.knopf('Jetzt versuchen', () => {})]);
      b.tafelZeigen('Hub nicht erreichbar', 'Der nächste Versuch läuft von selbst.', [b.knopf('Jetzt versuchen', () => {})]);
      b.pause('2099-01-01T07:00:00', '');
      const auf_tafel = s.orte.tafel.contains(s.dok.activeElement);
      b.standGekommen(leerStand, false);
      aus.fokus_nach_tafel = {
        auf_tafel_gewesen: auf_tafel,
        wieder_im_haus: s.dok.activeElement === imHaus,
        haus_gesperrt: s.orte.haus.inert,
      };
      // Jeder weitere Stand ruft tafelWeg() auf - ohne Tafel nimmt das niemandem den Fokus.
      const anderer = new s.Ding('button');
      s.orte.haus.append(anderer);
      anderer.focus();
      const vorher = s.gewesen.versucht;
      b.tafelWeg();
      b.standGekommen(leerStand, false);
      aus.fokus_ohne_tafel = { aufrufe: s.gewesen.versucht - vorher, bei_anderem: s.dok.activeElement === anderer };
    }
    // Hat der Stand das Element inzwischen ersetzt, bleibt es beim Fokus-Ziel ohne Fehler: kein Aufruf ins Leere.
    {
      const s = seite();
      const b = laden(s.welt);
      const { imHaus } = hausStellen(s, b);
      b.pause('2099-01-01T07:00:00', '');
      imHaus.remove();
      const vorher = s.gewesen.versucht;
      b.standGekommen(leerStand, false);
      aus.fokus_nach_tafel_element_weg = { aufrufe: s.gewesen.versucht - vorher, haus_gesperrt: s.orte.haus.inert };
    }
  }

  // ── Die Tafel über einem stehenden Haus (Befund 14) ──
  {
    const s = seite();
    const b = laden(s.welt);
    hausStellen(s, b);
    const tafel = s.orte.tafel;
    b.pause('2099-01-01T07:00:00', '');
    aus.tafel_ueber_haus = {
      titel: s.finde('tafel-titel').textContent,
      sichtbar: !tafel.hidden,
      haus_gesperrt: s.orte.haus.inert,
      meldungen_gesperrt: s.orte.meldungen.inert,
      fokus: s.dok.activeElement.textContent,
      fokus_in_tafel: tafel.contains(s.dok.activeElement),
    };
    b.standGekommen(leerStand, false);
    aus.tafel_weg = { sichtbar: !tafel.hidden, haus_gesperrt: s.orte.haus.inert, meldungen_gesperrt: s.orte.meldungen.inert };
    // Ohne Knopf bekommt die Tafel selbst den Fokus.
    b.tafelZeigen('Kein Zutritt', 'Gäste sehen das 3D-Haus nicht.', []);
    aus.tafel_ohne_knopf = { fokus_auf_tafel: s.dok.activeElement === tafel, tabindex: tafel.getAttribute('tabindex') };
    // Wird der Knopf ersetzt (jeder neue Versuch tut das), liegt der Fokus auf dem neuen.
    const erster = b.knopf('Jetzt versuchen', () => {});
    b.tafelZeigen('Hub nicht erreichbar', 'Der nächste Versuch läuft von selbst.', [erster]);
    const zweiter = b.knopf('Jetzt versuchen', () => {});
    b.tafelZeigen('Hub nicht erreichbar', 'Der nächste Versuch läuft von selbst.', [zweiter]);
    aus.tafel_neuer_knopf = { fokus_auf_neuem: s.dok.activeElement === zweiter, alter_ist_weg: erster.entfernt };
  }
  // Im Rahmen der App: gesperrt wird, aber der Fokus wird nicht aus der App gezogen.
  {
    const bild = {};
    for (const hatFokus of [false, true]) {
      const s = seite({ imRahmen: true });
      s.zustand.hatFokus = hatFokus;
      const b = laden(s.welt);
      hausStellen(s, b);
      b.tafelZeigen('Hub nicht erreichbar', 'Der nächste Versuch läuft von selbst.', [b.knopf('Jetzt versuchen', () => {})]);
      bild[hatFokus ? 'mit_fokus' : 'ohne_fokus'] = {
        fokus_aufrufe: s.gewesen.fokus.length,
        haus_gesperrt: s.orte.haus.inert,
        fokus_auf_knopf: s.dok.activeElement.textContent === 'Jetzt versuchen',
      };
      // Auch der Weg zurück zieht den Fokus nicht aus der App.
      b.tafelWeg();
      bild[hatFokus ? 'mit_fokus' : 'ohne_fokus'].fokus_aufrufe_nach_weg = s.gewesen.fokus.length;
    }
    aus.tafel_im_rahmen = bild;
  }

  // ── Zweiter Link im selben Reiter (Befunde 10 und 15) ──
  // Im Fragment steht ein Einmal-Code; die Brücke tauscht ihn beim Hub gegen das
  // Token (``einloesen``) und lädt erst dann neu. Ein Hub, der den Code nicht
  // kennt oder nicht antwortet, lässt alles, wie es ist.
  {
    const wechsel = async ({ imRahmen = false, vorher = null, hash, hub: antwortDesHubs = () => ({ status: 200, koerper: { token: 'neues-token' } }) }) => {
      const s = seite({ imRahmen });
      if (vorher) s.welt.sessionStorage.setItem('homepilot.haus3d.zugang', JSON.stringify({ token: vorher }));
      if (imRahmen) s.welt.localStorage.setItem('homepilot.settings', JSON.stringify({ url: HIER, token: 'aus-der-app' }));
      const b = laden(s.welt);
      b.start();
      await warten();
      const horcher = [...(s.hoerer.hashchange || [])];
      const gefragt = [];
      s.hubSetzen((frage) => {
        gefragt.push({ ziel: frage.adresse.replace(/^.*\/api\/haus3d\//, ''), inhalt: frage.inhalt, kopf: frage.kopf });
        return frage.adresse.endsWith('/einloesen') ? antwortDesHubs(frage) : null;
      });
      s.location.hash = hash;
      s.gewesen.getilgt.length = 0;
      for (const tun of horcher) tun({});
      await warten();
      return {
        horcher: horcher.length,
        getilgt: [...s.gewesen.getilgt],
        hash: s.location.hash,
        sitzung: s.welt.sessionStorage.alles(),
        neu_geladen: s.gewesen.neuGeladen,
        gefragt,
      };
    };
    const gueltig = marke({ url: HIER, code: 'code-neu' });
    aus.hashchange = {
      zweiter_link: await wechsel({ vorher: 'altes-token', hash: gueltig }),
      erster_link_im_leeren_reiter: await wechsel({ hash: gueltig }),
      kaputt: await wechsel({ vorher: 'altes-token', hash: '#zugang=%7Bhalb' }),
      ohne_marke: await wechsel({ vorher: 'altes-token', hash: '#irgendwas' }),
      im_rahmen: await wechsel({ imRahmen: true, hash: gueltig }),
      // Der Eintrag aus dem Verlauf: Der Hub kennt den Code nicht mehr.
      toter_code: await wechsel({ vorher: 'altes-token', hash: gueltig, hub: () => ({ status: 404, koerper: { detail: 'Dieser Code gilt nicht mehr.' } }) }),
      hub_weg: await wechsel({ vorher: 'altes-token', hash: gueltig, hub: () => null }),
      hub_kaputt: await wechsel({ vorher: 'altes-token', hash: gueltig, hub: () => ({ status: 500, koerper: undefined }) }),
      antwort_ohne_token: await wechsel({ vorher: 'altes-token', hash: gueltig, hub: () => ({ status: 200, koerper: { ok: true } }) }),
      // Ein Token im Fragment gilt nicht mehr: getilgt, nichts gefragt, nichts gemerkt.
      nur_token: await wechsel({ vorher: 'altes-token', hash: marke({ url: HIER, token: 'neues-token' }) }),
    };
  }

  // ── Der Code beim Start: tauschen, merken, verbinden ──
  // Die Seite wird aus der App geöffnet, im Fragment steht ein Einmal-Code. Die
  // Brücke löst ihn über eine relative Adresse ein - ohne Zugang im Kopf, den
  // Code im Körper - und legt erst das Token in den Speicher des Reiters.
  {
    const mit = async ({ hash, hub, einstellungen = null, gemerkt = null, danach = 0 }) => {
      const s = seite({ hash });
      // Jeder Satz, der auf der Tafel stand - nicht nur der letzte: Dass das Bündel in
      // dieser Probe nicht lädt, schriebe zuletzt noch seine eigene Tafel darüber.
      const tafelTexte = [];
      {
        const feld = s.finde('tafel-text');
        let jetzt = feld.textContent;
        Object.defineProperty(feld, 'textContent', { get: () => jetzt, set: (neuer) => { jetzt = neuer; tafelTexte.push(neuer); } });
      }
      if (einstellungen) s.welt.localStorage.setItem('homepilot.settings', JSON.stringify(einstellungen));
      if (gemerkt) s.welt.sessionStorage.setItem('homepilot.haus3d.zugang', JSON.stringify({ token: gemerkt }));
      const gefragt = [];
      s.hubSetzen((frage) => {
        gefragt.push({ ziel: frage.adresse.replace(/^.*\/api\/haus3d\//, ''), methode: frage.methode, inhalt: frage.inhalt, kopf: frage.kopf, adresse: frage.adresse });
        return hub(frage);
      });
      const b = laden(s.welt);
      b.start();
      await warten(4);
      const bericht = () => ({
        tafel: [...tafelTexte],
        gefragt: gefragt.map((f) => ({ ...f })),
        sitzung: s.welt.sessionStorage.alles(),
        getilgt: [...s.gewesen.getilgt],
        wecker: s.wecker.filter((w) => !w.weg).map((w) => w.frist),
      });
      const erster = bericht();
      return { s, b, gefragt, erster, bericht };
    };
    const code = marke({ url: 'https://anderswo.example', code: 'einmal-code' });
    const stand = { status: 200, koerper: { states: {}, entities: {}, devices: {}, areas: {}, config: {}, user: { name: 'Livia', is_admin: false }, plan: { revision: 1, leer: true } } };
    const wieDerHub = (einloesen) => (frage) => {
      if (frage.adresse.endsWith('/einloesen')) return einloesen(frage);
      if (frage.adresse.endsWith('/stand')) return frage.kopf.Authorization === 'Bearer livias-token' ? stand : { status: 401, koerper: { detail: 'Ungültiges Token' } };
      return null;
    };
    aus.einloesen = {};
    // Der Weg, der gelten soll: Code tauschen, Token merken, mit dem Token verbinden.
    aus.einloesen.gut = (await mit({ hash: code, hub: wieDerHub(() => ({ status: 200, koerper: { token: 'livias-token' } })) })).erster;
    // Der Hub kennt den Code nicht mehr (der Verlaufseintrag, wieder geöffnet): kein
    // weiterer Anruf, nur die Tafel - und nichts im Speicher.
    aus.einloesen.tot = (await mit({ hash: code, hub: wieDerHub(() => ({ status: 404, koerper: { detail: 'Dieser Code gilt nicht mehr.' } })) })).erster;
    // Sonst gilt, was der Reiter oder die Web-Fassung hat - der tote Code stört nicht.
    aus.einloesen.tot_mit_merker = (await mit({ hash: code, gemerkt: 'livias-token', hub: wieDerHub(() => ({ status: 404, koerper: {} })) })).erster;
    aus.einloesen.tot_mit_app = (await mit({ hash: code, einstellungen: { url: HIER, token: 'livias-token' }, hub: wieDerHub(() => ({ status: 404, koerper: {} })) })).erster;
    // Neuladen im selben Reiter: Das Fragment ist weg, das Token liegt im Reiter - kein zweites Einlösen.
    aus.einloesen.neuladen = (await mit({ hash: '', gemerkt: 'livias-token', hub: wieDerHub(() => ({ status: 404, koerper: {} })) })).erster;
    // Ein Token im Fragment (der alte Weg): getilgt, nicht gefragt, kein Zugang.
    aus.einloesen.token_im_fragment = (await mit({ hash: marke({ url: HIER, token: 'livias-token' }), hub: wieDerHub(() => ({ status: 200, koerper: { token: 'x' } })) })).erster;
    // Diese Adresse ist wegen falscher Tokens draussen: Tafel mit Frist, kein Verbinden.
    aus.einloesen.gebremst = (await mit({ hash: code, hub: wieDerHub(() => ({ status: 429, koerper: { detail: 'Zu viele Fehlversuche. In 42 Sekunden wieder.' } })) })).erster;
    // Der Hub antwortet nicht: Der Code steht noch, und der nächste Versuch löst ihn wieder ein.
    {
      let antwortet = false;
      const lauf = await mit({ hash: code, hub: wieDerHub(() => (antwortet ? { status: 200, koerper: { token: 'livias-token' } } : null)) });
      const vorher = lauf.bericht();
      antwortet = true;
      await lauf.b.verbinden();
      await warten(2);
      aus.einloesen.netz = { vorher, nachher: lauf.bericht() };
    }
    // Ein Fehler des Hubs (500) oder eine Antwort ohne Token: dasselbe wie «nicht erreichbar».
    aus.einloesen.fehler_500 = (await mit({ hash: code, hub: wieDerHub(() => ({ status: 500, koerper: undefined })) })).erster;
    aus.einloesen.ohne_token = (await mit({ hash: code, hub: wieDerHub(() => ({ status: 200, koerper: { ok: true } })) })).erster;
    // Ein Hub ohne Benutzer: Der Code taugt, das Token ist leer - nichts zu merken, und der Stand geht ohne Zugang.
    aus.einloesen.token_leer = (await mit({ hash: code, hub: (frage) => (frage.adresse.endsWith('/einloesen') ? { status: 200, koerper: { token: '' } } : frage.adresse.endsWith('/stand') ? stand : null) })).erster;

    // Ein Hub, bei dem der Code genau einmal gilt - und dessen erste Antwort die
    // Probe zurückhält, bis sie sie freigibt (ein WLAN, das stockt). Jeder weitere
    // Anruf mit demselben Code bekommt, was der echte Hub antwortet: 404.
    const einmalHub = () => {
      let anrufe = 0;
      let freigeben = () => {};
      const erste = new Promise((fertig) => {
        freigeben = () => fertig({ status: 200, koerper: { token: 'livias-token' } });
      });
      return {
        hub: wieDerHub(() => {
          anrufe += 1;
          return anrufe === 1 ? erste : { status: 404, koerper: { detail: 'Dieser Code gilt nicht mehr.' } };
        }),
        freigeben: () => freigeben(),
      };
    };
    // Zwei weitere Läufe (der Knopf «Jetzt versuchen», ein aufwachendes Tablet),
    // während der erste Anruf noch hängt: Der Code gilt nur einmal, also darf nur
    // ein einziger Anruf hinausgehen - alle drei Läufe warten auf dessen Antwort.
    {
      const h = einmalHub();
      const lauf = await mit({ hash: code, hub: h.hub });
      const vorher = lauf.bericht();
      const weitere = [lauf.b.verbinden(), lauf.b.verbinden()];
      await warten();
      const waehrend = lauf.bericht();
      h.freigeben();
      await Promise.all(weitere);
      await warten(3);
      aus.einloesen.ueberlappung = { vorher, waehrend, nachher: lauf.bericht() };
    }
    // Der Lauf wird abgelöst, bevor der Hub antwortet (die Seite wandert in den
    // Zwischenspeicher des Browsers, `pagehide` mit `persisted`), und die Antwort
    // kommt trotzdem: Das Token darf nicht verloren sein, wenn die Seite
    // zurückkehrt und wieder verbindet.
    {
      const h = einmalHub();
      const lauf = await mit({ hash: code, hub: h.hub });
      lauf.b.beimVerlassen({ persisted: true });
      h.freigeben();
      await warten(3);
      const abgeloest = lauf.bericht();
      await lauf.b.verbinden();
      await warten(2);
      aus.einloesen.laufwechsel = { abgeloest, nachher: lauf.bericht() };
    }
    // Derselbe Link noch einmal in den offenen Reiter eingefügt, während sein Code
    // noch eingelöst wird: Auch der zweite Weg (`nachHashwechsel`) fragt den Hub
    // nicht noch einmal nach einem Code, der schon unterwegs ist.
    {
      const h = einmalHub();
      const lauf = await mit({ hash: code, hub: h.hub });
      lauf.s.location.hash = code;
      for (const tun of lauf.s.hoerer.hashchange || []) tun({});
      await warten();
      h.freigeben();
      await warten(4);
      aus.einloesen.derselbe_link_nochmal = lauf.bericht();
    }
    // Ein ANDERER Link (eine andere Person) im offenen Reiter, während der erste
    // Code noch eingelöst wird: Er hat seinen eigenen Code und fragt für ihn - mit
    // dem Anruf des ersten geteilt, bekäme er das Token der ersten Person.
    {
      let freigeben = () => {};
      const erste = new Promise((fertig) => {
        freigeben = () => fertig({ status: 200, koerper: { token: 'livias-token' } });
      });
      const lauf = await mit({
        hash: code,
        hub: wieDerHub((frage) => (frage.inhalt.code === 'einmal-code' ? erste : { status: 200, koerper: { token: 'stefans-token' } })),
      });
      lauf.s.location.hash = marke({ url: 'https://anderswo.example', code: 'anderer-code' });
      for (const tun of lauf.s.hoerer.hashchange || []) tun({});
      await warten(3);
      aus.einloesen.anderer_link = { ...lauf.bericht(), neu_geladen: lauf.s.gewesen.neuGeladen };
      freigeben();
    }
  }

  // ── Eine Änderung der letzten 700 Millisekunden beim Schliessen des Fensters ──
  // NeonPlan speichert 700 ms nach der letzten Änderung und hört weder auf
  // pagehide noch auf unload; sichern tut es nur, wenn sein Element aus dem
  // Dokument genommen wird. Die Brücke nimmt es beim Verlassen heraus -
  // dort, wo die Seite ohnehin stirbt - und schickt das Speichern mit keepalive.
  {
    const gross = (zeichen, anzahl) => ({ floors: [], settings: {}, notiz: zeichen.repeat(anzahl) });
    // Eine Seite mit einem «Haus», dessen Entfernen tut, was NeonPlan tut:
    // das Gehaltene sofort (ohne Warten) speichern.
    const verlassen = async ({ persisted, haelt = gross('a', 10), art = 'neonplan3d/building/save', vorher = null, ohne_haus = false, mal = 1 }) => {
      const s = seite();
      const b = laden(s.welt);
      b.start();
      await warten();
      const gefragt = [];
      s.hubSetzen((frage) => {
        if (frage.adresse.endsWith('/ruf')) gefragt.push({ art: frage.inhalt.msg.type, keepalive: frage.keepalive });
        return { status: 200, koerper: { ok: true, result: { revision: 8 } } };
      });
      // Die Leitung steht offen, und ein Wiederverbinden ist gestellt (der Hub
      // hat vorher nicht geantwortet): Beides muss mit der Seite zu Ende gehen.
      const leitung = { zu: 0, close() { this.zu += 1; } };
      b.alsLeitung(leitung);
      const wartende = () => s.wecker.filter((w) => !w.weg && w.tun === b.verbinden).length;
      const wartende_vorher = wartende();
      let entfernt = 0;
      let wirt = null;
      let ausgang = null;
      if (!ohne_haus) {
        wirt = new s.Ding('neonplan3d-panel');
        s.orte.haus.append(wirt);
        const echt = wirt.remove.bind(wirt);
        wirt.remove = () => {
          entfernt += 1;
          echt();
          // Wie NeonPlan: das Gehaltene sofort speichern - und festhalten, wie
          // es ausgeht, denn eine Absage legt dort den Entwurf im Browser an.
          if (haelt) {
            ausgang = 'offen';
            b.callWS({ type: art, building: haelt, base_revision: 7 }).then(
              () => { ausgang = { gut: true }; },
              (fehler) => { ausgang = { gut: false, fehler }; },
            );
          }
        };
        b.alsPanel(wirt);
      }
      if (vorher) await b.callWS({ type: vorher.art, building: gross('a', 10), base_revision: 6 });
      const vor = gefragt.length;
      // Alle, die auf pagehide hören, wie der Browser sie ruft - und OHNE
      // dazwischen zu warten: Was nach dem Ereignis kommt, erlebt die Seite nicht mehr.
      for (let i = 0; i < mal; i += 1) for (const tun of s.hoerer.pagehide || []) tun({ persisted });
      const gleich = gefragt.slice(vor);
      // Eine Absage, die schon beim Aufruf feststeht, kommt noch im Mikrotakt
      // des Ereignisses an - ohne dass ein Netz oder ein Wecker dazwischen
      // wäre. Nur so erlebt NeonPlan sie in seinem catch, bevor die Seite stirbt.
      for (let i = 0; i < 20; i += 1) await Promise.resolve();
      const ausgang_im_mikrotakt = ausgang;
      await warten(3);
      return {
        horcher: (s.hoerer.pagehide || []).length,
        entfernt,
        noch_im_dokument: wirt ? wirt.isConnected : null,
        gleich,
        gefragt_danach: gefragt.slice(vor).length,
        ausgang,
        ausgang_im_mikrotakt,
        leitung_zu: leitung.zu,
        wartende_vorher,
        wartende_nachher: wartende(),
      };
    };
    aus.verlassen = {
      geschlossen: await verlassen({ persisted: false }),
      // Die Seite kommt in den Zwischenspeicher und wird lebendig zurückgeholt:
      // Das Haus bleibt stehen, sonst kehrte man in ein leeres Fenster zurück.
      zwischenspeicher: await verlassen({ persisted: true }),
      gross: await verlassen({ persisted: false, haelt: gross('a', 70000) }),
      knapp_darunter: await verlassen({ persisted: false, haelt: gross('a', 50000) }),
      // Zeichen sind keine Bytes: 40000 Umlaute sind 80000 Bytes.
      umlaute: await verlassen({ persisted: false, haelt: gross('ä', 40000) }),
      anderer_befehl: await verlassen({ persisted: false, art: 'neonplan3d/image/set' }),
      ohne_gehaltenes: await verlassen({ persisted: false, haelt: null }),
      ohne_haus: await verlassen({ persisted: false, ohne_haus: true }),
      // Das Ereignis kommt ein zweites Mal: Das Haus ist schon draussen, es gibt nichts mehr zu sichern.
      zweimal: await verlassen({ persisted: false, mal: 2 }),
      // Ein Speichern vor dem Schliessen geht nicht mit keepalive hinaus.
      speichern_vorher: await verlassen({ persisted: true, vorher: { art: 'neonplan3d/building/save' } }),
    };
    // Die Seite kommt nach einem pagehide doch zurück (ein Browser, der sie
    // behält): Das Haus, das `beimVerlassen` herausgenommen hat, muss wieder
    // stehen - sonst bleibt «Wird geladen …» bis zum Neuladen.
    const zurueck = async (wie, { verlassen_vorher = true, persisted = true } = {}) => {
      const s = seite();
      const b = laden(s.welt);
      b.start();
      await warten();
      const gefragt = [];
      s.hubSetzen((frage) => {
        gefragt.push({ methode: frage.methode, ziel: frage.adresse.replace(/^.*\/api\/haus3d\//, ''), keepalive: frage.keepalive });
        return frage.adresse.endsWith('/ruf') ? { status: 200, koerper: { ok: true, result: { revision: 8 } } } : null;
      });
      const wirt = new s.Ding('neonplan3d-panel');
      s.orte.haus.append(wirt);
      // Wie oft das Haus aus dem Dokument genommen wird: Ein Zurückholen, das
      // nichts zurückzuholen hat, risse es heraus und hängte es wieder ein.
      let entfernt = 0;
      const echt = wirt.remove.bind(wirt);
      wirt.remove = () => { entfernt += 1; echt(); };
      b.alsPanel(wirt);
      if (verlassen_vorher) for (const tun of s.hoerer.pagehide || []) tun({ persisted: false });
      const nach_dem_verlassen = wirt.isConnected;
      const entfernt_beim_verlassen = entfernt;
      gefragt.length = 0;
      if (wie === 'pageshow') for (const tun of s.hoerer.pageshow || []) tun({ persisted });
      // Beim echten Verlassen kommt nach dem pagehide noch ein «hidden» - das
      // ist kein Grund, das Haus zurückzuholen.
      if (wie === 'versteckt') { s.dok.visibilityState = 'hidden'; for (const tun of (s.dok.hoerer || {}).visibilitychange || []) tun(); }
      if (wie === 'sichtbar') for (const tun of (s.dok.hoerer || {}).visibilitychange || []) tun();
      await warten(3);
      const verbunden_neu = gefragt.some((f) => f.methode === 'GET' && f.ziel === 'stand');
      gefragt.length = 0;
      await b.callWS({ type: 'neonplan3d/building/save', building: gross('a', 10), base_revision: 7 });
      return {
        nach_dem_verlassen,
        im_dokument: wirt.isConnected,
        im_haus: s.orte.haus.kinder.filter((k) => k === wirt).length,
        danach_entfernt: entfernt - entfernt_beim_verlassen,
        verbunden_neu,
        speichern: gefragt.filter((f) => f.ziel === 'ruf').map((f) => f.keepalive),
      };
    };
    aus.zurueck = {
      pageshow: await zurueck('pageshow'),
      sichtbar: await zurueck('sichtbar'),
      // Gegenproben: Wo nichts herausgenommen wurde, wird auch nichts doppelt eingehängt.
      pageshow_ohne_verlassen: await zurueck('pageshow', { verlassen_vorher: false }),
      sichtbar_ohne_verlassen: await zurueck('sichtbar', { verlassen_vorher: false }),
      // Das erste Laden meldet auch ein ``pageshow`` - ohne ``persisted``, und ohne dass etwas neu verbunden wird.
      pageshow_beim_laden: await zurueck('pageshow', { verlassen_vorher: false, persisted: false }),
      // Die Seite stirbt wirklich: Nach dem pagehide kommt «hidden» - das Haus bleibt draussen.
      versteckt: await zurueck('versteckt'),
    };
    const s = seite();
    const b = laden(s.welt);
    const passt = async (text) => (await versuch(() => b.passtZumUeberleben(text))).wert;
    aus.ueberleben = {
      klein: await passt('{"a":1}'),
      grenze: await passt('a'.repeat(60000)),
      drueber: await passt('a'.repeat(60001)),
      umlaute: await passt('ä'.repeat(30001)),
      kein_text: await passt(undefined),
    };
    // Die Ränder von nenntName: Das Zeichen DAVOR zählt so gut wie das danach,
    // Ziffern gehören zum Wort, und ein Satz darf mit dem blossen Namen beginnen.
    const nennt = async (satz, name) => (await versuch(() => b.nenntName(satz, name))).wert;
    aus.nennt_name = {
      am_satzanfang: await nennt('Stehlampe antwortet nicht.', 'Stehlampe'),
      wortanfang_davor: await nennt('Die Wandstehlampe antwortet nicht.', 'Stehlampe'),
      ziffer_dahinter: await nennt('Lampe 20 antwortet nicht.', 'Lampe 2'),
      ziffer_davor: await nennt('Die 2Lampe antwortet nicht.', 'Lampe'),
      in_anfuehrungszeichen: await nennt('«Lampe 2» antwortet nicht.', 'Lampe 2'),
      am_satzende: await nennt('Es antwortet nur die Stehlampe', 'Stehlampe'),
      leerer_name: await nennt('Irgendein Satz.', ''),
    };
    // Ein grosser Plan ausserhalb des Schliessens ist ein gewöhnliches Speichern:
    // Er geht hinaus, ohne keepalive und ohne Absage. Ohne diese Gegenprobe
    // lehnte eine fehlende Wache «nur beim Schliessen» jeden grösseren Plan
    // und jedes grössere Bild ab - ein stiller Totalausfall des Speicherns.
    {
      const s2 = seite();
      const b2 = laden(s2.welt);
      b2.start();
      await warten();
      const gefragt = [];
      s2.hubSetzen((frage) => {
        if (frage.adresse.endsWith('/ruf')) gefragt.push({ art: frage.inhalt.msg.type, keepalive: frage.keepalive });
        return { status: 200, koerper: { ok: true, result: { revision: 8 } } };
      });
      const grosser = { floors: [], settings: {}, notiz: 'a'.repeat(70000) };
      aus.gross_ohne_verlassen = {
        gefragt,
        ausgang: await versuch(() => b2.callWS({ type: 'neonplan3d/building/save', building: grosser, base_revision: 7 })),
      };
    }
  }

  // ── Die Frist gilt bis zum letzten Byte (Befund 12) ──
  {
    const mitFrist = async (s, tun) => {
      const vor = s.wecker.length;
      let ergebnis = 'haengt';
      tun().then(
        (wert) => { ergebnis = { gut: true, wert: wert ?? null }; },
        (fehler) => { ergebnis = { gut: false, fehler }; },
      );
      // Die Kopfzeilen sind da, der Körper kommt nicht.
      await warten();
      const noch = s.wecker.slice(vor).filter((w) => !w.weg);
      // Die Uhr der Brücke läuft ab: Jeder Wecker, der jetzt noch steht, geht los.
      for (const w of noch) { w.weg = true; w.tun(); }
      await warten(4);
      return { noch_gestellt: noch.length, ergebnis };
    };
    const haengend = () => ({ status: 200, haengt: true });
    const frisch = () => {
      const s = seite();
      const b = laden(s.welt);
      s.hubSetzen(haengend);
      return { s, b };
    };
    aus.frist = {};
    {
      const { s, b } = frisch();
      aus.frist.ruf = await mitFrist(s, () => b.callWS({ type: 'neonplan3d/building/get' }));
    }
    {
      const { s, b } = frisch();
      const r = await mitFrist(s, () => b.callService('light', 'turn_on', {}));
      aus.frist.dienst = { ...r, zeilen: s.zeilen().map((z) => z.text) };
    }
    {
      const { s, b } = frisch();
      const r = await mitFrist(s, () => b.verbinden());
      aus.frist.verbinden = {
        ...r,
        tafel: s.finde('tafel-titel').textContent,
        naechster_versuch: s.wecker.some((w) => w.frist === 1000 && !w.weg),
      };
    }
    {
      const { s, b } = frisch();
      s.hubSetzen((frage) => (frage.adresse.endsWith('/api/grundriss') ? { status: 200, koerper: { bild: '/api/grundriss/bild' } } : { status: 200, haengt: true }));
      const r = await mitFrist(s, () => b.grundrissHolen());
      aus.frist.grundriss = { ...r, bild: b.grundrissJetzt() };
    }
    // Gegenprobe: Kommt alles an, bleibt kein Wecker stehen - sonst bräche er später eine fremde Anfrage ab.
    {
      const s = seite();
      const b = laden(s.welt);
      s.hubSetzen(() => ({ status: 200, koerper: { ok: true, result: { x: 1 } } }));
      const r = await versuch(() => b.callWS({ type: 'neonplan3d/building/get' }));
      s.hubSetzen(() => ({ status: 200, koerper: { ok: true, ausgefuehrt: 1, fehler: [] } }));
      await b.callService('light', 'turn_on', {});
      aus.frist.gegenprobe = { ruf: r, stehen_geblieben: s.wecker.filter((w) => !w.weg && [30000, 120000].includes(w.frist)).length };
    }
  }

  // ── Der Hinweis unter dem leeren Haus (Befunde 5 und 7) ──
  {
    const s = seite();
    const b = laden(s.welt);
    b.alsPanel(new s.Ding('neonplan3d-panel'));
    b.alsPlanLeer(true);
    b.alsNutzer({ name: 'Probe', is_admin: false });
    b.planHinweis();
    const ohne_recht = s.zeilen();
    b.alsNutzer({ name: 'Stefan', is_admin: true });
    b.alsGrundriss({ size: 5, type: 'image/png' });
    b.planHinweis();
    aus.leerer_plan = { ohne_recht, mit_grundriss: s.zeilen() };
  }

  // ── Ein Grundriss aus einer Datei (Punkt 782): der Knopf unter dem leeren Haus ──
  // Lauter erfundene, kleine Pläne: Der Grundriss einer echten Wohnung gehört in
  // kein Repository und in keinen Test.
  {
    const MiB = 1024 * 1024;
    const raum = (id) => ({ id, name: `Raum ${id}`, points: [] });
    const etage = (name, raeume, mehr = {}) => ({ id: `f-${name}`, name, rooms: raeume, openings: [], furniture: [], placements: [], ...mehr });
    const plan = (...etagen) => ({ version: 1, settings: {}, floors: etagen });
    const erfunden = () => plan(etage('EG', [raum('a'), raum('b')], { openings: [{ id: 'o1' }, { id: 'o2' }, { id: 'o3' }], background: { image_id: 'img_x', x: 0, z: 0, width: 10, opacity: 0.5 } }));
    const anderswo = () => plan(etage('Anderswo', [raum('z')]));
    const PNG = 'data:image/png;base64,AAAA';
    // n ineinandergeschachtelte Listen.
    const nest = (n) => { let x = 1; for (let i = 0; i < n; i += 1) x = [x]; return x; };
    const sicherung = (building, mehr = {}) => ({ format: 'neonplan3d-backup', version: 2, building, images: {}, packs: [], plans: [], ...mehr });
    const datei = (inhalt) => {
      const text = typeof inhalt === 'string' ? inhalt : JSON.stringify(inhalt);
      return { name: 'plan.json', size: Buffer.byteLength(text), text: async () => text };
    };
    const KNOPF = 'Grundriss aus Datei einspielen …';

    // Ein Hub, der Plan, Bilder und Einspielen beantwortet und mitschreibt. `antwort[art]`
    // darf eine eigene Antwort geben (`null`: das Netz ist weg) oder mit `undefined`
    // die gewöhnliche lassen - und dabei den Stand des Plans verändern (ein anderes Gerät zeichnet).
    const planHub = (s, { building = plan(), revision = 0, bilder = {}, antwort = {} } = {}) => {
      const stand = { building, revision, bilder: { ...bilder }, geloescht: [] };
      const rufe = [];
      const adressen = [];
      const zaehler = {};
      const gewoehnlich = (msg) => {
        if (msg.type === 'neonplan3d/building/get') return { status: 200, koerper: { ok: true, result: { building: stand.building, revision: stand.revision } } };
        if (msg.type === 'neonplan3d/backup/import') {
          // Wie der Hub unter seiner Sperre: «nur wenn leer» (keine Etage mit einem Raum), sonst «belegt» - und nichts wird angefasst.
          if (msg.nur_wenn_leer === true && stand.building.floors.some((e) => Array.isArray(e.rooms) && e.rooms.length > 0)) {
            return { status: 200, koerper: { ok: false, error: { code: 'belegt', message: 'Im Haus ist inzwischen etwas gezeichnet.' } } };
          }
          stand.building = msg.building;
          stand.revision += 1;
          return { status: 200, koerper: { ok: true, result: { revision: stand.revision, building: stand.building, packs: 0, skipped: [] } } };
        }
        // Bilder wie beim Hub: holen (gibt es nicht: «not_found»), ablegen, wegnehmen.
        if (msg.type === 'neonplan3d/image/get') {
          if (msg.image_id in stand.bilder) return { status: 200, koerper: { ok: true, result: { data: stand.bilder[msg.image_id] } } };
          return { status: 200, koerper: { ok: false, error: { code: 'not_found', message: 'Dieses Bild gibt es nicht.' } } };
        }
        if (msg.type === 'neonplan3d/image/set') stand.bilder[msg.image_id] = msg.data;
        if (msg.type === 'neonplan3d/image/delete') { delete stand.bilder[msg.image_id]; stand.geloescht.push(msg.image_id); }
        return { status: 200, koerper: { ok: true, result: null } };
      };
      s.hubSetzen((frage) => {
        adressen.push(frage.adresse);
        const msg = frage.inhalt && frage.inhalt.msg;
        if (!msg) return { status: 404 };
        rufe.push(msg);
        zaehler[msg.type] = (zaehler[msg.type] || 0) + 1;
        const eigene = antwort[msg.type];
        if (typeof eigene !== 'function') return gewoehnlich(msg);
        const r = eigene({ msg, nr: zaehler[msg.type], stand });
        // Ein Versprechen: Die Antwort kommt erst, wenn die Probe es einlöst - danach gilt die gewöhnliche.
        if (r && typeof r.then === 'function') return r.then(() => gewoehnlich(msg));
        return r === undefined ? gewoehnlich(msg) : r;
      });
      return { stand, rufe, adressen };
    };
    const hubAbsage = (code, message) => () => ({ status: 200, koerper: { ok: false, error: { code, message } } });

    const einrichten = ({ admin = true, grundriss = false, leer = true, hub = {} } = {}) => {
      const s = seite();
      const b = laden(s.welt);
      b.alsPanel(new s.Ding('neonplan3d-panel'));
      b.alsNutzer({ name: admin ? 'Stefan' : 'Probe', is_admin: admin });
      b.alsGrundriss(grundriss);
      const h = planHub(s, hub);
      b.alsPlanLeer(leer);
      b.planHinweis();
      const knopf = () => s.orte.meldungen.kinder.flatMap((z) => z.kinder).find((k) => k.tag === 'button' && k.textContent === KNOPF);
      // Ein Tipp: Die Handler laufen im Takt des Tipps - was die Brücke davor `await`et, kommt zu spät.
      const tippen = (k) => {
        s.zustand.imTipp = true;
        try { for (const tun of k.hoerer.click || []) tun({ target: k }); } finally { s.zustand.imTipp = false; }
      };
      const fertig = async () => { for (let i = 0; i < 500 && b.einspielenJetzt(); i += 1) await weiter(); await warten(); };
      const feld = () => s.dok.body.kinder.find((k) => k.tag === 'input');
      const waehlen = async (gewaehlt) => {
        const f = feld();
        f.files = gewaehlt ? [gewaehlt] : [];
        // Ein Browser trägt den Namen der Datei ein; leert die Brücke ihn nicht, löst dieselbe Datei kein zweites Mal «change» aus.
        f.value = gewaehlt ? `C:\\fakepath\\${gewaehlt.name}` : '';
        for (const tun of f.hoerer.change || []) tun({ target: f });
        await fertig();
      };
      const bericht = () => ({
        zeilen: s.zeilen(),
        rufe: h.rufe.map((m) => m.type.replace('neonplan3d/', '')),
        gesendet: h.rufe.filter((m) => /image\/set|backup\/import/.test(m.type)).map((m) => ({
          art: m.type.replace('neonplan3d/', ''), image_id: m.image_id, daten: m.data === undefined ? undefined : m.data.length,
          building: m.building, packs: m.packs, nur_wenn_leer: m.nur_wenn_leer, schluessel: Object.keys(m),
        })),
        auswahl: s.gewesen.dateiauswahl.map((a) => ({ ...a })),
        felder: s.dok.body.kinder.filter((k) => k.tag === 'input').length,
        fokus: s.dok.activeElement.textContent,
        fokus_id: s.dok.activeElement.id,
        haus_tabindex: s.finde('haus').getAttribute('tabindex'),
        feld_wert: feld() ? feld().value : null,
        bilder_beim_hub: Object.keys(h.stand.bilder),
        geloescht: [...h.stand.geloescht],
        plan_beim_hub: JSON.parse(JSON.stringify({ building: h.stand.building, revision: h.stand.revision })),
        adressen: [...h.adressen],
        plan_leer: b.planLeerJetzt(),
        wecker: s.wecker.filter((w) => !w.weg).map((w) => w.frist),
      });
      return { s, b, h, knopf, tippen, waehlen, fertig, bericht };
    };
    // Tippen, Datei wählen, abwarten, berichten.
    const einspielen = async (gewaehlt, wahl = {}) => {
      const x = einrichten(wahl);
      x.tippen(x.knopf());
      await x.waehlen(gewaehlt);
      return x.bericht();
    };

    aus.datei = {};
    const fall = async (name, tun) => { aus.datei[name] = await versuch(tun); };

    // -- Wer den Knopf sieht --
    await fall('knopf_ohne_grundriss', async () => einrichten().s.zeilen());
    await fall('knopf_mit_grundriss', async () => einrichten({ grundriss: { size: 5, type: 'image/png' } }).s.zeilen());
    await fall('ohne_recht', async () => { const x = einrichten({ admin: false }); return { zeilen: x.s.zeilen(), felder: x.bericht().felder }; });
    await fall('plan_nicht_leer', async () => einrichten({ leer: false }).s.zeilen());
    await fall('zeile_bleibt_stehen', async () => {
      // Der Plan wird bei jedem Speichern gelesen: Die Zeile darf sich dabei nicht jedes Mal ersetzen.
      const x = einrichten();
      const erste = x.s.orte.meldungen.kinder[0];
      const knopfVorher = x.knopf();
      x.b.planHinweis(); x.b.planHinweis();
      const unveraendert = x.s.orte.meldungen.kinder[0] === erste && x.knopf() === knopfVorher && x.s.orte.meldungen.kinder.length === 1;
      // Kommt der 2D-Grundriss dazu, bekommt sie den zweiten Knopf - ohne dass die Zeile oder ein Knopf ersetzt wird.
      x.b.alsGrundriss({ size: 5, type: 'image/png' });
      x.b.planHinweis();
      const zeile = x.s.orte.meldungen.kinder[0];
      return { unveraendert, zeile_dieselbe: zeile === erste, knopf_derselbe: x.knopf() === knopfVorher, danach: x.s.zeilen()[0].knoepfe };
    });

    // -- Die Dateiauswahl geht im Tipp auf --
    await fall('tipp', async () => {
      const x = einrichten();
      const vorher = x.bericht();
      x.tippen(x.knopf());
      const nach = x.bericht();
      // Eine Auswahl, die ohne Datei endet, lässt den Namen der letzten im Feld stehen.
      x.s.dok.body.kinder.find((k) => k.tag === 'input').value = 'C:\\fakepath\\alt.json';
      x.tippen(x.knopf());
      return { vorher_felder: vorher.felder, vorher_rufe: vorher.rufe, nach_auswahl: nach.auswahl, nach_rufe: nach.rufe, zweiter_tipp_felder: x.bericht().felder, zweiter_tipp_auswahl: x.bericht().auswahl.length, zweiter_tipp_wert_leer: x.bericht().auswahl[1].wert_leer };
    });
    await fall('abbruch_ohne_datei', async () => {
      const x = einrichten();
      x.tippen(x.knopf());
      await x.waehlen(null);
      return x.bericht();
    });

    // -- Die beiden Dateiarten --
    await fall('sicherung_mit_bild', async () => einspielen(datei(sicherung(erfunden(), { images: { img_x: PNG }, packs: [{ id: 'bezahlt', name: 'Bezahltes Paket' }], plans: [{ id: 'zweit' }] }))));
    await fall('sicherung_ohne_bild', async () => einspielen(datei(sicherung(erfunden()))));
    await fall('plandatei', async () => einspielen(datei({ format: 'neonplan3d', version: 1, building: erfunden() })));
    await fall('nackter_plan', async () => einspielen(datei(erfunden())));
    await fall('abonnenten_bekommen_die_revision_vor_der_antwort', async () => {
      const x = einrichten({ hub: { revision: 4 } });
      const ereignisse = [];
      // Zu sehen, ob die Bestätigung schon steht, wenn das Ereignis kommt: Das Haus (der Editor)
      // muss die neue Revision haben, BEVOR die Antwort verarbeitet wird.
      await x.b.subscribeMessage((e) => ereignisse.push({ ...e, bestaetigung_steht: x.s.zeilen().some((z) => /eingespielt/.test(z.text)) }), { type: 'neonplan3d/building/subscribe' });
      x.tippen(x.knopf());
      await x.waehlen(datei(sicherung(erfunden())));
      return { ereignisse, hub: x.h.stand.revision, ...x.bericht() };
    });
    await fall('nach_altem_plan', async () => einspielen(datei(sicherung(erfunden())), { hub: { building: plan(etage('Alt', [])), revision: 2 } }));

    // -- Fehlerfälle: nichts geschieht am Plan --
    const nichts = async (name, gewaehlt, wahl) => fall(name, async () => einspielen(gewaehlt, wahl));
    await nichts('leer', datei(''));
    await nichts('nur_leerraum', datei('  \n '));
    await nichts('kein_json', datei('{"format": "neonplan3d-backup", '));
    await nichts('andere_art', datei({ hallo: 'welt' }));
    await nichts('liste', datei([1, 2, 3]));
    await nichts('home_assistant', datei({ format: 'home-assistant', version: 1, entities: [] }));
    await nichts('sicherung_ohne_plan', datei({ format: 'neonplan3d-backup', version: 2 }));
    await nichts('plandatei_falsche_fassung', datei({ ...erfunden(), version: 2 }));
    await nichts('ohne_raum', datei({ format: 'neonplan3d', version: 1, building: plan(etage('EG', [])) }));
    // `1e999` liest JSON.parse als «unendlich», und JSON.stringify schriebe daraus still `null`.
    await nichts('zahl_ohne_zahl', datei('{"version":1,"settings":{},"floors":[{"id":"f","name":"EG","rooms":[{"id":"a","points":[[0,1e999]]}],"openings":[],"furniture":[],"placements":[]}]}'));
    await nichts('zu_tief_verschachtelt', datei(sicherung(plan(etage('EG', [raum('a')], { extra: nest(70) })))));
    await fall('datei_zu_gross', async () => {
      let gelesen = 0;
      const x = einrichten();
      x.tippen(x.knopf());
      await x.waehlen({ name: 'gross.json', size: 80 * MiB, text: async () => { gelesen += 1; return '{}'; } });
      return { gelesen, ...x.bericht() };
    });
    await nichts('plan_zu_gross', datei(sicherung(plan(etage('EG', [{ ...raum('a'), name: 'x'.repeat(4100000) }])))));
    await fall('nicht_lesbar', async () => {
      const x = einrichten();
      x.tippen(x.knopf());
      await x.waehlen({ name: 'x.json', size: 10, text: async () => { throw new Error('gesperrt'); } });
      return x.bericht();
    });
    await nichts('bild_zu_gross', datei(sicherung(erfunden(), { images: { img_x: 'x'.repeat(8 * MiB + 1) } })));
    await nichts('bild_vom_hub_abgelehnt', datei(sicherung(erfunden(), { images: { img_x: 'kein-bild' } })), {
      hub: { antwort: { 'neonplan3d/image/set': hubAbsage('invalid_format', 'Möglich sind Bilder als PNG, JPEG oder WebP.') } },
    });
    // Der Hub antwortet nicht oder gerade nicht: Der Plan geht ohne die Vorlage hinaus, und die Zeile sagt, wie man sie nachholt.
    await nichts('bild_hub_antwortet_502', datei(sicherung(erfunden(), { images: { img_x: PNG } })), {
      hub: { antwort: { 'neonplan3d/image/set': () => ({ status: 502 }) } },
    });
    await nichts('bild_hub_zu_viele_anfragen', datei(sicherung(erfunden(), { images: { img_x: PNG } })), {
      hub: { antwort: { 'neonplan3d/image/set': () => ({ status: 429, koerper: { detail: 'Zu viele Anfragen.' } }) } },
    });

    // -- Der Hub und das Netz --
    await nichts('hub_lehnt_ab', datei(sicherung(erfunden())), { hub: { antwort: { 'neonplan3d/backup/import': hubAbsage('invalid_format', 'Stockwerk 1: Die Liste «rooms» fehlt.') } } });
    await nichts('ohne_recht_beim_hub', datei(sicherung(erfunden())), { hub: { antwort: { 'neonplan3d/backup/import': hubAbsage('unauthorized', 'Den Plan des 3D-Hauses ändert nur, wer Geräte einrichten darf (im Testmodus nicht).') } } });
    await nichts('netz_weg_von_anfang_an', datei(sicherung(erfunden())), { hub: { antwort: { 'neonplan3d/building/get': () => null } } });
    await nichts('netz_weg_beim_bild', datei(sicherung(erfunden(), { images: { img_x: PNG } })), { hub: { antwort: { 'neonplan3d/image/set': () => null } } });
    await nichts('netz_reisst_beim_einspielen_ab', datei(sicherung(erfunden())), { hub: { antwort: { 'neonplan3d/backup/import': () => null } } });
    await nichts('hub_lehnt_ab_ohne_punkt', datei(sicherung(erfunden())), { hub: { antwort: { 'neonplan3d/backup/import': hubAbsage('invalid_format', 'Ein Satz ohne Punkt') } } });
    await nichts('netz_weg_bei_der_bildfrage', datei(sicherung(erfunden(), { images: { img_x: PNG } })), { hub: { antwort: { 'neonplan3d/image/get': () => null } } });
    await nichts('stand_ohne_plan', datei(sicherung(erfunden())), { hub: { antwort: { 'neonplan3d/building/get': () => ({ status: 200, koerper: { ok: true, result: { revision: 3 } } }) } } });

    // -- Inzwischen ist etwas gezeichnet: überschrieben wird nie --
    await fall('beim_tipp_schon_gezeichnet', async () => {
      // Die Zeile steht noch, der Stand hat sich aber geändert (ein anderes Gerät).
      const x = einrichten();
      const k = x.knopf();
      x.b.alsPlanLeer(false);
      x.tippen(k);
      return x.bericht();
    });
    await nichts('nach_dem_lesen_schon_gezeichnet', datei(sicherung(erfunden(), { images: { img_x: PNG } })), { hub: { building: anderswo(), revision: 7 } });
    await nichts('nach_den_bildern_schon_gezeichnet', datei(sicherung(erfunden(), { images: { img_x: PNG } })), {
      hub: { antwort: { 'neonplan3d/building/get': ({ nr, stand }) => { if (nr === 2) { stand.building = anderswo(); stand.revision = 9; } } } },
    });
    // -- Bilder, die ein nicht angenommener Plan nie nennt, gehen wieder weg --
    const abgelehntMitBild = { 'neonplan3d/backup/import': hubAbsage('too_large', 'Ein Plan hat höchstens 20 Stockwerke.') };
    await nichts('plan_abgelehnt_bild_geht_zurueck', datei(sicherung(erfunden(), { images: { img_x: PNG } })), { hub: { antwort: abgelehntMitBild } });
    await nichts('plan_abgelehnt_bild_war_schon_da', datei(sicherung(erfunden(), { images: { img_x: PNG } })), { hub: { bilder: { img_x: 'data:image/png;base64,ALT' }, antwort: abgelehntMitBild } });
    await nichts('plan_abgelehnt_ein_bild_nicht_abgelegt', datei(sicherung(erfunden(), { images: { img_x: 'kein-bild' } })), {
      hub: { antwort: { ...abgelehntMitBild, 'neonplan3d/image/set': hubAbsage('invalid_format', 'Möglich sind Bilder als PNG, JPEG oder WebP.') } },
    });
    await nichts('netz_reisst_mit_bild', datei(sicherung(erfunden(), { images: { img_x: PNG } })), { hub: { antwort: { 'neonplan3d/backup/import': () => null } } });
    // Das Netz fällt mitten in den Bildern aus: Das erste liegt schon beim Hub, das zweite kommt nicht an.
    await nichts('netz_weg_beim_zweiten_bild', datei(sicherung(erfunden(), { images: { a: PNG, b: PNG } })), { hub: { antwort: { 'neonplan3d/image/set': ({ nr }) => (nr === 2 ? null : undefined) } } });
    // Der Hub antwortet auf die Frage nach dem Bild mit etwas anderem als «gibt es nicht»: Im Zweifel war es schon da.
    await nichts('plan_abgelehnt_bildfrage_unklar', datei(sicherung(erfunden(), { images: { img_x: PNG } })), {
      hub: { antwort: { ...abgelehntMitBild, 'neonplan3d/image/get': hubAbsage('unknown_error', 'Das ging nicht.') } },
    });
    await fall('bilder_mit_verschiedenen_gruenden', async () => einspielen(datei(sicherung(erfunden(), { images: { gross: 'x'.repeat(8 * MiB + 1), leer: '', keins: 'kein-bild' } })), {
      hub: { antwort: { 'neonplan3d/image/set': hubAbsage('invalid_format', 'Möglich sind Bilder als PNG, JPEG oder WebP.') } },
    }));
    await fall('bilder_mit_demselben_grund', async () => einspielen(datei(sicherung(erfunden(), { images: { a: 'x'.repeat(8 * MiB + 1), b: 'y'.repeat(8 * MiB + 1) } }))));

    // -- Wer dazwischen gespeichert hat --
    // Das andere Gerät speichert nach dem letzten Nachsehen und vor dem Einspielen: Die Revision springt um zwei.
    // Eine Etage ohne Raum («Etage hinzufügen»): Der Plan gilt weiter als leer, sonst sagte der Hub «belegt».
    const dazwischen = { 'neonplan3d/backup/import': ({ stand }) => { stand.building = plan(etage('Nur eine Etage', [])); stand.revision += 1; } };
    await fall('dazwischen_gespeichert', async () => einspielen(datei(sicherung(erfunden())), { hub: { antwort: dazwischen } }));
    await fall('dazwischen_gespeichert_mit_bild', async () => einspielen(datei(sicherung(erfunden(), { images: { img_x: PNG } })), { hub: { antwort: dazwischen } }));
    // Nennt der Hub keine Revision, lässt sich nichts vergleichen - und es wird auch nichts behauptet.
    await fall('revision_unbekannt', async () => einspielen(datei(sicherung(erfunden())), {
      hub: { antwort: { 'neonplan3d/building/get': ({ stand }) => ({ status: 200, koerper: { ok: true, result: { building: stand.building } } }) } },
    }));

    // -- Der Fokus nach dem Einspielen --
    await fall('fokus_geht_ins_haus', async () => einspielen(datei(sicherung(erfunden()))));
    await fall('fokus_bleibt_wo_er_ist', async () => {
      let frei;
      const warte = new Promise((fertig) => { frei = fertig; });
      const x = einrichten({ hub: { antwort: { 'neonplan3d/backup/import': () => warte } } });
      x.tippen(x.knopf());
      const f = x.s.dok.body.kinder.find((k) => k.tag === 'input');
      f.files = [datei(sicherung(erfunden()))];
      for (const tun of f.hoerer.change || []) tun({ target: f });
      await warten(20);
      // Während es läuft, tippt die Person woanders hin.
      const woanders = new x.s.Ding('button');
      woanders.id = 'woanders';
      x.s.dok.body.append(woanders);
      woanders.focus();
      frei();
      await x.fertig();
      return x.bericht();
    });

    // -- Der Dateiknopf und das Kreuz, die Ausnahme --
    await fall('kreuz_schliesst_und_bleibt_zu', async () => {
      const x = einrichten();
      const kreuz = x.s.orte.meldungen.kinder.flatMap((z) => z.kinder).find((k) => k.tag === 'button' && k.textContent === '×');
      x.tippen(kreuz);
      const nach_kreuz = x.s.zeilen();
      // Jeder gelesene Stand ruft den Hinweis noch einmal; er bleibt zu.
      x.b.planHinweis(); x.b.alsGrundriss({ size: 5, type: 'image/png' }); x.b.planHinweis();
      return { nach_kreuz, danach: x.s.zeilen() };
    });
    await fall('unerwartete_ausnahme', async () => {
      const x = einrichten();
      x.tippen(x.knopf());
      // Eine Datei, die schon beim Ansehen wirft: nichts, womit die Brücke rechnet.
      await x.waehlen({ name: 'x.json', get size() { throw new Error('unerwartet'); }, text: async () => '' });
      const erst = { zeilen: x.s.zeilen(), laeuft: x.b.einspielenJetzt(), knopf: Boolean(x.knopf()) };
      // Danach geht derselbe Knopf noch einmal.
      x.tippen(x.knopf());
      await x.waehlen(datei(sicherung(erfunden())));
      return { erst, danach: x.bericht() };
    });
    await fall('hintergrund_von_aussen', async () => {
      const mitHintergrund = erfunden();
      mitHintergrund.settings = { backdrop: { kind: 'image', image: 'https://bild.example.org/x.png' } };
      return einspielen(datei(sicherung(mitHintergrund)));
    });

    await fall('beim_einspielen_laeuft_kein_zweiter_start', async () => {
      let frei;
      const warte = new Promise((fertig) => { frei = fertig; });
      const x = einrichten({ hub: { antwort: { 'neonplan3d/backup/import': () => warte } } });
      // Die Antwort hängt, bis die Probe sie freigibt.
      x.tippen(x.knopf());
      const f = x.s.dok.body.kinder.find((k) => k.tag === 'input');
      f.files = [datei(sicherung(erfunden()))];
      for (const tun of f.hoerer.change || []) tun({ target: f });
      await warten(20);
      const waehrend = { zeilen: x.s.zeilen(), laeuft: x.b.einspielenJetzt() };
      // Eine zweite Datei während des Laufs: wird nicht angefasst.
      f.files = [datei(sicherung(anderswo()))];
      for (const tun of f.hoerer.change || []) tun({ target: f });
      await warten(20);
      frei();
      await x.fertig();
      return { waehrend, nachher: x.bericht() };
    });

    // -- Der Hub hat den Plan angewendet und antwortet nicht eindeutig (M1) --
    // Er schreibt, und danach geht etwas schief: ein Proxy davor meldet 502 oder 504, die Antwort ist
    // kein JSON, oder er «verschluckt» sich (200 mit unknown_error - das tut er auch nach dem Schreiben).
    const wendetAn = (antwort) => ({ 'neonplan3d/backup/import': ({ msg, stand }) => { stand.building = msg.building; stand.revision += 1; return antwort; } });
    const mitBild = () => datei(sicherung(erfunden(), { images: { img_x: PNG } }));
    const unklareAntworten = {
      '502': { status: 502 },
      '504': { status: 504, koerper: { detail: 'Gateway Timeout' } },
      unlesbar: { status: 200 },
      verschluckt: { status: 200, koerper: { ok: false, error: { code: 'unknown_error', message: 'Das ging nicht.' } } },
    };
    for (const [name, antwort] of Object.entries(unklareAntworten)) {
      await fall(`unklar_${name}`, async () => einspielen(mitBild(), { hub: { antwort: wendetAn(antwort) } }));
    }
    // Eine Absage VOR dem Schreiben (400): Dort ändert sich nichts, und das neue Bild geht wieder weg.
    await fall('abgesagt_400', async () => einspielen(mitBild(), { hub: { antwort: { 'neonplan3d/backup/import': () => ({ status: 400, koerper: { detail: 'Das ist keine Anfrage.' } }) } } }));

    // -- Aufräumen darf kein Bild eines Plans nehmen, den ein anderes Gerät eingespielt hat (M2) --
    // Beide spielen DIESELBE Sicherung ein, der Plan des anderen nennt dasselbe Bild. Der Hub schützt beim
    // Löschen nur, was ein Wiederherstellungspunkt nennt, nicht den jetzigen Plan.
    await fall('zwei_geraete_dieselbe_datei_belegt', async () => einspielen(mitBild(), {
      hub: { antwort: { 'neonplan3d/building/get': ({ nr, stand }) => { if (nr === 2) { stand.building = erfunden(); stand.revision = 1; } } } },
    }));
    await fall('abgelehnt_aber_der_plan_nennt_das_bild', async () => einspielen(mitBild(), {
      hub: { antwort: { 'neonplan3d/backup/import': ({ stand }) => { stand.building = erfunden(); stand.revision += 1; return hubAbsage('too_large', 'Ein Plan hat höchstens 20 Stockwerke.')(); } } },
    }));
    await fall('abgelehnt_und_der_plan_laesst_sich_nicht_lesen', async () => einspielen(mitBild(), {
      hub: { antwort: { ...abgelehntMitBild, 'neonplan3d/building/get': ({ nr }) => (nr === 3 ? null : undefined) } },
    }));
    // Der Hub antwortet auf das Nachlesen, aber ohne Plan (kein «building» im Ergebnis): Nichts, woran sich
    // ablesen liesse, was der Plan nennt - also bleibt jedes Bild liegen (sonst rechnete die Brücke mit
    // «der Plan nennt nichts» und nähme auch ein Bild weg, das er nennt).
    await fall('abgelehnt_und_der_plan_nennt_kein_building', async () => einspielen(mitBild(), {
      hub: { antwort: { ...abgelehntMitBild, 'neonplan3d/building/get': ({ nr }) => (nr === 3 ? { status: 200, koerper: { ok: true, result: { revision: 0 } } } : undefined) } },
    }));

    // -- Zwei neue Bilder, ein abgelehnter Plan: beide gehen wieder, und fällt das Netz aus, hört es auf --
    const zweiBilder = () => datei(sicherung(erfunden(), { images: { a: PNG, b: PNG } }));
    await fall('abgelehnt_zwei_neue_bilder', async () => einspielen(zweiBilder(), { hub: { antwort: abgelehntMitBild } }));
    await fall('abgelehnt_netz_weg_beim_aufraeumen', async () => einspielen(zweiBilder(), {
      hub: { antwort: { ...abgelehntMitBild, 'neonplan3d/image/delete': () => null } },
    }));

    // -- Gleichzeitig: zwischen dem letzten Nachsehen und dem Einspielen zeichnet ein anderes Gerät (N6) --
    // Der Hub prüft «nur wenn leer» unter seiner Sperre und sagt «belegt», ohne etwas anzufassen.
    await fall('gleichzeitig_gezeichnet', async () => einspielen(datei(sicherung(erfunden())), {
      hub: { antwort: { 'neonplan3d/backup/import': ({ stand }) => { stand.building = anderswo(); stand.revision += 1; } } },
    }));
    await fall('gleichzeitig_gezeichnet_mit_bild', async () => einspielen(mitBild(), {
      hub: { antwort: { 'neonplan3d/backup/import': ({ stand }) => { stand.building = anderswo(); stand.revision += 1; } } },
    }));

    // -- Die Bestätigung zählt, was der Hub abgelegt hat, nicht was in der Datei stand (N3e) --
    await fall('zahlen_aus_der_antwort_des_hubs', async () => einspielen(datei(sicherung(erfunden())), {
      hub: { antwort: { 'neonplan3d/backup/import': ({ msg, stand }) => {
        stand.building = msg.building; stand.revision += 1;
        return { status: 200, koerper: { ok: true, result: { revision: stand.revision, building: plan(etage('EG', [raum('q')])), packs: 0, skipped: [] } } };
      } } },
    }));

    // -- Eine beschädigte Plandatei geht gar nicht erst hinaus (M3) --
    await nichts('beschaedigt_raum_ohne_eckpunkte', datei(sicherung(plan(etage('EG', [raum('a'), { id: 'b', name: 'Raum b' }])))));
    await nichts('beschaedigt_eckpunkte_text', datei(sicherung(plan(etage('EG', [{ ...raum('a'), points: 'abc' }])))));
    await nichts('beschaedigt_waende_text', datei(sicherung(plan(etage('EG', [raum('a')], { walls: 'abc' })))));
    await nichts('beschaedigt_mit_bild', datei(sicherung(plan(etage('EG', [{ ...raum('a'), points: [['a', 'b']] }])), { images: { img_x: PNG } })));
    await nichts('beschaedigt_aussenflaeche_ohne_eckpunkte', datei(sicherung(plan(etage('EG', [raum('a')], { outdoor: [{ id: 'o1', type: 'terrace' }] })))));
    await nichts('beschaedigt_wand_ohne_anfang', datei(sicherung(plan(etage('EG', [raum('a')], { walls: [{ id: 'w1', b: [4, 0] }] })))));
    await nichts('beschaedigt_raum_ohne_namen', datei(sicherung(plan(etage('EG', [{ id: 'a', points: [[0, 0], [4, 0], [4, 3]] }])))));
    await nichts('beschaedigt_moebel_ohne_art', datei(sicherung(plan(etage('EG', [raum('a')], { furniture: [{ id: 'm1' }] })))));

    // -- Das Gewicht kommt zuerst: Ein riesiger Plan mit einer unendlichen Zahl heisst «zu gross» (N2) --
    await fall('zu_gross_vor_unendlicher_zahl', async () => {
      const grosser = JSON.stringify(sicherung(plan(etage('EG', [{ ...raum('a'), name: 'x'.repeat(4100000) }])))).replace('"points":[]', '"points":[[0,1e999]]');
      return einspielen(datei(grosser));
    });

    // -- Der Fokus bleibt, wo er war, wenn sich die Zeile neu baut (N1) --
    await fall('fokus_beim_spaeten_grundriss', async () => {
      const x = einrichten();
      const alt = x.knopf();
      const zeileVorher = x.s.orte.meldungen.kinder[0];
      alt.focus();
      x.b.alsGrundriss({ size: 5, type: 'image/png' });
      x.b.planHinweis();
      const neu = x.knopf();
      const zeileNachher = x.s.orte.meldungen.kinder[0];
      return {
        gleich_geblieben: neu === alt,
        zeile_gleich: zeileNachher === zeileVorher,
        zeilen_anzahl: x.s.orte.meldungen.kinder.length,
        fokus_auf_neuem: x.s.dok.activeElement === neu,
        fokus_text: x.s.dok.activeElement.textContent,
        zeilen: x.s.zeilen(),
      };
    });
    await fall('fokus_auf_dem_kreuz_beim_spaeten_grundriss', async () => {
      const x = einrichten();
      const kreuzSuchen = () => x.s.orte.meldungen.kinder.flatMap((z) => z.kinder).find((k) => k.tag === 'button' && k.textContent === '×');
      const kreuz = kreuzSuchen();
      kreuz.focus();
      x.b.alsGrundriss({ size: 5, type: 'image/png' });
      x.b.planHinweis();
      const neues = kreuzSuchen();
      return { kreuz_gleich: neues === kreuz, fokus_auf_neuem_kreuz: x.s.dok.activeElement === neues, fokus_text: x.s.dok.activeElement.textContent };
    });
    // Der Tipp des 2D-Knopfs und der Dateiknopf nach dem Erweitern: Beide tun, was sie sollen (der zweite Knopf
    // kommt mit seiner eigenen Handlung, der erste behält seine - auch den Merker `dateiKnopf`).
    await fall('knoepfe_nach_dem_erweitern_der_zeile', async () => {
      const x = einrichten();
      const merker = x.knopf();
      x.b.alsGrundriss({ size: 5, type: 'image/png' });
      x.b.planHinweis();
      const zeile = x.s.orte.meldungen.kinder[0];
      const knoepfe = zeile.kinder.filter((k) => k.tag === 'button');
      return {
        reihenfolge: knoepfe.map((k) => k.textContent),
        klassen: zeile.className,
        satz: zeile.kinder[0].textContent,
        dateiknopf_ist_der_alte: knoepfe[0] === merker,
        zweiter_hat_eine_handlung: (knoepfe[1].hoerer.click || []).length === 1,
      };
    });
    // Eine Handlung, die ihren Knopf im Dokument wiederfinden will (`merken`, wie beim Dateiknopf), bekommt auch den
    // Knopf, den die erweiterte Zeile neu hinzufügt - sonst wüsste die Brücke nach dem Erweitern nichts von ihm.
    await fall('erweitern_gibt_neuen_knoepfen_ihren_merker', async () => {
      const x = einrichten();
      const dateiText = x.knopf().textContent;
      let gemerkt = null;
      x.b.planZeile('datei+bild', 'Neuer Satz', {
        aktionen: [
          { text: dateiText, tun() {} },
          { text: 'Zusatz', tun() {}, merken(schalter) { gemerkt = schalter; } },
        ],
        zu() {},
      });
      const zeile = x.s.orte.meldungen.kinder[0];
      const knoepfe = zeile.kinder.filter((k) => k.tag === 'button');
      return {
        reihenfolge: knoepfe.map((k) => k.textContent),
        gemerkt_ist_der_neue: gemerkt !== null && gemerkt === knoepfe.find((k) => k.textContent === 'Zusatz'),
        zeilen_anzahl: x.s.orte.meldungen.kinder.length,
      };
    });
    await fall('fokus_wird_nicht_geholt', async () => {
      // Steht der Fokus woanders (die Person arbeitet im Haus), nimmt der Neubau ihn niemandem weg.
      const x = einrichten();
      const woanders = new x.s.Ding('button');
      woanders.id = 'woanders';
      x.s.dok.body.append(woanders);
      woanders.focus();
      x.b.alsGrundriss({ size: 5, type: 'image/png' });
      x.b.planHinweis();
      return { fokus_id: x.s.dok.activeElement.id };
    });

    // -- Die reinen Teile und die Grenzen des Hubs --
    await fall('rein', async () => {
      const b = laden(seite().welt);
      const kurz = (r) => (r.ok ? { ok: true, form: r.form, bilder: r.bilder, weitere: r.weitere, schluessel: Object.keys(r), etagen: r.building.floors.map((e) => ({ name: e.name, background: e.background })) } : r);
      const viele = Array.from({ length: 201 }, (_, i) => [`b${i}`, 'x']);
      const acht = 'y'.repeat(8 * MiB);
      return {
        auswerten_sicherung: kurz(b.dateiAuswerten(JSON.stringify(sicherung(erfunden(), { images: { img_x: PNG }, packs: [{ id: 'p' }], plans: [1, 2] })))),
        auswerten_plan_in_huelle: kurz(b.dateiAuswerten(JSON.stringify({ format: 'neonplan3d', version: 1, building: erfunden() }))),
        auswerten_nackter_plan: kurz(b.dateiAuswerten(JSON.stringify(erfunden()))),
        // Mit einem Raum, damit es an der Form liegt und nicht daran, dass nichts drinsteht.
        auswerten_nicht: Object.fromEntries(Object.entries({
          ohne_einstellungen: { version: 1, floors: erfunden().floors },
          einstellungen_keine_karte: { version: 1, settings: [], floors: erfunden().floors },
          ohne_etagen: { version: 1, settings: {} },
          etagen_keine_liste: { version: 1, settings: {}, floors: {} },
          huelle_ohne_etagen: { format: 'neonplan3d', version: 1, building: { version: 1, settings: {} } },
          huelle_ohne_einstellungen: { format: 'neonplan3d', version: 1, building: { version: 1, floors: erfunden().floors } },
        }).map(([name, inhalt]) => [name, (({ ok, satz }) => ({ ok, satz }))(b.dateiAuswerten(JSON.stringify(inhalt)))])),
        tiefe: Object.fromEntries([61, 62].map((n) => [n, (({ ok, satz }) => ({ ok, satz }))(b.dateiAuswerten(JSON.stringify(plan(etage('EG', [raum('a')], { extra: nest(n) })))))])),
        // Tausende Ebenen: JSON.stringify käme nicht mehr durch - die Brücke darf es gar nicht erst versuchen.
        tiefe_tausende: (() => {
          // Fehlte die Prüfung, bräche JSON.stringify hier an der Tiefe: Das soll einen Test rot machen, nicht die ganze Probe.
          // Und was zurückkommt, darf nicht den ganzen Plan tragen: Der liesse sich nicht mehr in den Bericht schreiben.
          try {
            const { ok, satz } = b.dateiAuswerten(`{"version":1,"settings":{},"floors":[{"id":"f","name":"EG","rooms":[{"id":"a","points":[]}],"openings":[],"furniture":[],"placements":[],"extra":${'['.repeat(5000)}1${']'.repeat(5000)}}]}`);
            return { ok, satz };
          } catch (fehler) { return { ausnahme: String(fehler && fehler.message) }; }
        })(),
        zahl_unendlich: b.dateiAuswerten('{"version":1,"settings":{},"floors":[{"id":"f","rooms":[{"id":"a","points":[[0,1e999]]}],"openings":[],"furniture":[],"placements":[]}]}'),
        zahl_gross_aber_endlich: b.planBeschaffenheitSatz(plan(etage('EG', [raum('a')], { extra: 1.7e308, zeit: 1.7e12, minus: -3 }))),
        dazwischen: { eine: b.dazwischenGespeichert(4, 5), zwei: b.dazwischenGespeichert(4, 6), null_eins: b.dazwischenGespeichert(0, 1), vorher_fehlt: b.dazwischenGespeichert(undefined, 5), nachher_fehlt: b.dazwischenGespeichert(4, undefined), zurueck: b.dazwischenGespeichert(4, 3) },
        punkte: { mit: b.mitPunkt('Fertig.'), ohne: b.mitPunkt('Fertig'), ausruf: b.mitPunkt('Halt!'), auslassung: b.mitPunkt('Wie bitte…'), leerraum: b.mitPunkt('  Fertig  '), leer: b.mitPunkt('') },
        auswerten_huelle_ohne_plan: b.dateiAuswerten(JSON.stringify({ format: 'neonplan3d', version: 1 })).ok,
        bilder_zu_viele: (() => { const r = b.bilderAuswaehlen(viele); return { gesendet: r.senden.length, weg: r.weg.map((w) => w.satz) }; })(),
        bilder_zu_viel_zusammen: (() => { const r = b.bilderAuswaehlen(Array.from({ length: 9 }, (_, i) => [`b${i}`, acht])); return { gesendet: r.senden.length, weg: r.weg.map((w) => w.satz) }; })(),
        bilder_leer: b.bilderAuswaehlen([['a', ''], ['b', null]]).weg.map((w) => w.satz),
        satz_einzahl: b.eingespieltSatz({ etagen: 1, raeume: 1, oeffnungen: 1 }, { abgelegt: 0, fehlend: [] }),
        satz_mehrzahl: b.eingespieltSatz({ etagen: 2, raeume: 20, oeffnungen: 0 }, { abgelegt: 2, fehlend: [] }),
        satz_mit_rest: b.eingespieltSatz({ etagen: 1, raeume: 2, oeffnungen: 3 }, { abgelegt: 1, fehlend: ['Das Bild ist zu gross.', 'Das Bild ist zu gross.'] }, ['Noch ein Satz.']),
        satz_gruende: {
          zwei: b.eingespieltSatz({ etagen: 1, raeume: 1, oeffnungen: 1 }, { abgelegt: 0, fehlend: ['Erster Grund.', 'Zweiter Grund'] }),
          viele: b.eingespieltSatz({ etagen: 1, raeume: 1, oeffnungen: 1 }, { abgelegt: 0, fehlend: ['A.', 'B.', 'C.', 'A.'] }),
          einer_von_zwei_bildern: b.eingespieltSatz({ etagen: 1, raeume: 1, oeffnungen: 1 }, { abgelegt: 1, fehlend: ['Nur einer.'] }),
        },
        zahlen_kaputt: b.planZahlen({ floors: [null, { rooms: 'x', openings: [1] }, { rooms: [1, 2] }] }),
        dauer: { hinweis_kurz: b.meldeDauer('Kurz.', 'hinweis'), fehler_kurz: b.meldeDauer('Kurz.', 'fehler'), lang: b.meldeDauer('x'.repeat(200), 'hinweis'), sehr_lang: b.meldeDauer('x'.repeat(2000), 'fehler') },
        unklar: Object.fromEntries(['not_connected', 'invalid_response', 'unknown_error', 'http_500', 'http_502', 'http_504', 'http_599', 'belegt', 'invalid_format', 'too_large', 'unauthorized', 'http_400', 'http_401', 'http_403', 'http_429', 'http_5', 'http_5000', 'http_50x', 'xhttp_502', 'http_502x', '', 'stale_plan'].map((code) => [code, b.ausgangUnklar({ code })])),
        wiederholbar: Object.fromEntries(['not_connected', 'invalid_response', 'unknown_error', 'http_502', 'http_429', 'http_408', 'invalid_format', 'too_large', 'unauthorized', 'http_400', 'http_401', 'http_413', 'not_found'].map((code) => [code, b.istWiederholbar({ code })])),
        wiederholbar_ohne_code: [b.istWiederholbar(null), b.istWiederholbar({})],
        unklar_ohne_code: [b.ausgangUnklar(null), b.ausgangUnklar(undefined), b.ausgangUnklar({}), b.ausgangUnklar({ code: 502 }), b.ausgangUnklar('http_502')],
        unklar_saetze: { netz: b.unklarSatz({ code: 'not_connected' }), antwort: b.unklarSatz({ code: 'http_502' }), nichts: b.unklarSatz(null) },
        plan_texte: [...b.planTexte({ a: 'x, y', b: [{ c: 'z' }], n: 5, leer: null, tief: { t: { u: ['v,w'] } } })].sort(),
        grenzen: {
          plan: b.HUB_PLAN_ZEICHEN, bild: b.HUB_BILD_ZEICHEN, bilder: b.HUB_BILDER, bilder_gesamt: b.HUB_BILDER_GESAMT, tiefe: b.HUB_TIEFE,
          datei: b.DATEI_HOECHSTENS, endungen: b.DATEI_ENDUNGEN,
          // `{"x":"` und `"}` sind acht Zeichen: mit N-8 ist das kompakte JSON genau N lang.
          plan_satz_genau: b.planGroesseSatz({ x: 'a'.repeat(b.HUB_PLAN_ZEICHEN - 8) }),
          plan_satz_ueber: b.planGroesseSatz({ x: 'a'.repeat(b.HUB_PLAN_ZEICHEN - 7) }),
          datei_satz_genau: b.dateiGroesseSatz(b.DATEI_HOECHSTENS),
          datei_satz_ueber: b.dateiGroesseSatz(b.DATEI_HOECHSTENS + 1),
        },
      };
    });
  }

  // ── Dieselben Pläne, die der Hub prüft: Die Brücke sagt es vor dem Senden, der Hub bleibt die Wahrheit ──
  if (process.argv[3]) {
    const korpus = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
    const b = laden(seite().welt);
    aus.gestalt = Object.fromEntries(Object.entries(korpus).map(([name, building]) => {
      const r = b.dateiAuswerten(JSON.stringify({ format: 'neonplan3d-backup', version: 2, building, images: {}, packs: [], plans: [] }));
      return [name, { ok: r.ok, satz: r.ok ? null : r.satz }];
    }));
  }

  // ── Der Fehlersatz beim Speichern (Befund 9) ──
  {
    const s = seite();
    const b = laden(s.welt);
    const ruf = async (antwort, art) => {
      s.hubSetzen(() => antwort);
      return versuch(() => b.callWS({ type: art, building: { floors: [] }, base_revision: 1 }));
    };
    const speichern = 'neonplan3d/building/save';
    aus.speichern = {
      netz_weg: await ruf(null, speichern),
      kaputt: await ruf({ status: 500 }, speichern),
      platte: await ruf({ status: 200, koerper: { ok: false, error: { code: 'write_failed', message: 'Der Hub konnte das nicht ablegen - die Platte nimmt nichts an.' } } }, speichern),
      zu_gross: await ruf({ status: 413, koerper: { detail: 'Das ist zu gross für den Hub: höchstens 12 MB je Anfrage.' } }, speichern),
      ohne_punkt: await ruf({ status: 200, koerper: { ok: false, error: { code: 'x', message: 'Ohne Punkt am Ende' } } }, speichern),
      veraltet: await ruf({ status: 200, koerper: { ok: false, error: { code: 'stale_plan', message: 'Inzwischen anders gespeichert.' } } }, speichern),
      anderer_befehl_netz_weg: await ruf(null, 'neonplan3d/history/restore'),
      anderer_befehl_abgelehnt: await ruf({ status: 200, koerper: { ok: false, error: { code: 'x', message: 'Das ging nicht.' } } }, 'neonplan3d/backup/import'),
    };
    aus.schlusspunkt = Object.fromEntries(
      ['Hub nicht erreichbar.', 'Hub nicht erreichbar. ', 'Ohne Punkt', 'Wird fortgesetzt...', 'Wie bitte…', '', '.'].map((satz) => [satz, b.ohneSchlusspunkt ? b.ohneSchlusspunkt(satz) : undefined]),
    );
  }

  await weiter();
  aus.unbehandelt = unbehandelt;
  console.log(JSON.stringify(aus));
})().catch((fehler) => {
  console.error(fehler && fehler.stack ? fehler.stack : fehler);
  process.exit(1);
});
"""


#: Pläne, die der Hub annimmt und die Oberfläche lädt - was der Editor selbst ablegt, auch mit
#: wenigen oder gar keinen Eckpunkten (keine Mindestzahl: Der Editor könnte weniger speichern).
GUTE_GESTALT = {
    "vom_editor": hub_stockwerk(
        rooms=[
            {"id": "room_a", "name": "Raum 1", "area_id": None, "floor_material": "wood",
             "points": [[0.1, 0.75], [5.7, 0.75], [5.7, 5.3], [0.1, 5.3]]},
            {"id": "room_b", "name": "Raum 2", "points": [[0, 0], [2, 0], [3, 1], [2.5, 2.25], [1, 2], [0, 1]]},
        ],
        walls=[{"id": "w1", "a": [0, 0], "b": [4, 0], "thickness": 0.12}],
        outdoor=[{"id": "o1", "name": "Terrasse", "type": "terrace", "points": [[0, 3], [4, 3], [4, 5]]}],
        furniture=[{"id": "m1", "type": "sofa", "x": 1, "z": 1, "rotation": 0, "w": 2, "d": 1, "h": 0.8, "variant": None}],
    ),
    "ohne_eckpunkte": hub_stockwerk(rooms=[{"id": "r1", "name": "Raum 1", "points": []}]),
    "ein_eckpunkt": hub_stockwerk(rooms=[{"id": "r1", "name": "Raum 1", "points": [[0, 0]]}]),
    "dritter_wert": hub_stockwerk(rooms=[{"id": "r1", "name": "Raum 1", "points": [[0, 0, 5], [1, 0, 5]]}]),
    "leerer_name": hub_stockwerk(rooms=[{"id": "r1", "name": "", "points": []}]),
    "ohne_waende": hub_stockwerk(rooms=[RAUM]),
    "waende_null": hub_stockwerk(rooms=[RAUM], walls=None, outdoor=None),
    "aussenflaeche_ohne_ecken": hub_stockwerk(rooms=[RAUM], outdoor=[{"id": "o1", "type": "terrace", "points": []}]),
    # Höhe, Höhenlage und Kennung der Etage verlangt der Hub nicht: Ein Eingabefeld des Editors
    # kann sie leer hinterlassen, und er wäre dann strenger als die Oberfläche.
    "etage_ohne_hoehe": {k: v for k, v in hub_stockwerk(rooms=[RAUM]).items() if k not in ("height", "elevation", "id")},
}


@pytest.fixture(scope="module")
def bedienung(tmp_path_factory) -> dict[str, Any]:
    """Was die Brücke in der Seite mit Fokus, Sperre und Uhr getan hat (ein Lauf für alle)."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node ist nicht installiert")
    # Dieselben Pläne, an denen der Hub seine Prüfung übt: Die Probe liest sie aus dieser Datei.
    korpus = tmp_path_factory.mktemp("gestalt") / "korpus.json"
    korpus.write_text(
        json.dumps({name: hub_plan(stock) for name, stock in {**KAPUTTE_GESTALT, **KAPUTTE_LISTEN, **GUTE_GESTALT}.items()}),
        encoding="utf-8",
    )
    lauf = subprocess.run(
        [node, "-", str(PAKET / "bruecke.js"), str(korpus)],
        input=BEDIENUNGS_PROBE,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )
    assert lauf.returncode == 0, lauf.stderr
    ergebnis: dict[str, Any] = json.loads(lauf.stdout)
    return ergebnis


def test_vor_dem_shop_steht_dass_sich_gekauftes_hier_nicht_einspielen_laesst(bedienung):
    """Der Fall: Die Oberfläche hat Verweise zum Shop von mastershort.de
    (Konto, Packs). Die Rückfrage nannte nur «führt nach draussen» - wer dort
    ein Pack kauft, bekommt es nie ins Haus (``packs/list`` bleibt leer, die
    Lizenzauskunft ehrlich). Das erfährt er besser vorher als nach dem
    Bezahlen: ein Satz zwischen der Frage und der Adresse."""
    zusatz = bedienung["zusatz"]
    # Auch die englischen Seiten, die Konto-Unterseiten und die Seite zum
    # Supporter-Pass: Dort wird gekauft (der Pass gibt eine Beta-Erweiterung).
    for wer in ("shop", "konto", "www", "shop_en", "supporter", "supporter_en", "konto_unter", "gross"):
        assert zusatz[wer]["gut"], wer
        assert zusatz[wer]["wert"] == (
            "Achtung: Was man dort kauft oder gratis holt, lässt sich in HomePilot nicht einspielen."
        ), wer
    texte = bedienung["rueckfrage_texte"]
    # Frage, Warnung, Adresse - in dieser Reihenfolge, die Adresse bleibt zuletzt.
    assert texte["shop"][0].startswith("Dieser Verweis führt zu mastershort.de,")
    assert texte["shop"][1].startswith("Achtung:")
    assert texte["shop"][2] == "https://mastershort.de/neonplan3d/?lang=de"


def test_die_warnung_vor_dem_shop_trifft_nur_den_shop_und_nichts_das_ihm_gleicht(bedienung):
    """Gegenprobe zur Warnung: Der Druckdienst und der Umwandler liegen auf
    Unterdomänen von mastershort.de und verkaufen nichts - eine Warnung dort
    wäre falsch und stumpfte die echte ab. Auch ``mastershort.de.example.org``
    und ``notmastershort.de`` sind nicht der Shop - und das gilt auch dann,
    wenn ihr Pfad der des Shops ist (``/neonplan3d/``, ``/my-account/``): Seit
    die Warnung am Host UND am Pfad hängt, wies der Pfad die Fälle mit
    Wurzelpfad ohnehin ab - der Vergleich des Hosts war nicht mehr festgehalten,
    ein «endet auf mastershort.de» blieb grün."""
    zusatz = bedienung["zusatz"]
    for wer in (
        "druck",
        "umwandler",
        "handbuch",
        "github",
        "aehnlich",
        "angehaengt",
        # Dieselben Hosts, aber mit einem Pfad, auf dem der Shop selbst warnt.
        # Mit Wurzelpfad allein bliebe ein Vergleich «endet auf mastershort.de»
        # unbemerkt: Die Pfadprüfung schlösse die Fälle aus, nicht der Host.
        "druck_mit_shop_pfad",
        "druck_mit_konto_pfad",
        "umwandler_mit_shop_pfad",
        "angehaengt_mit_shop_pfad",
        "aehnlich_mit_konto_pfad",
        "aehnlich_mit_shop_pfad",
        "www_unter_fremdem_host",
    ):
        assert zusatz[wer]["gut"], wer
        assert zusatz[wer]["wert"] is None, wer
        assert len(bedienung["rueckfrage_texte"][wer]) == 2, wer


def test_die_datenschutzerklaerung_auf_dem_host_des_shops_bekommt_keine_warnung(bedienung):
    """Der Fall: Unter «Hilf mit» führt die «Datenschutzerklärung» der
    Oberfläche nach ``mastershort.de/datenschutz/``. Die Warnung hing am
    ganzen Host und stand auch dort - wo nichts verkauft wird. Eine Warnung,
    die nicht stimmt, stumpft die ab, die stimmt. Sie gilt den Seiten, auf
    denen man kauft (Shop, Konto, Supporter-Pass), und nur dort."""
    zusatz = bedienung["zusatz"]
    for wer in ("datenschutz", "datenschutz_www", "aehnlicher_pfad"):
        assert zusatz[wer]["gut"], wer
        assert zusatz[wer]["wert"] is None, wer
        # Frage und Adresse, sonst nichts dazwischen.
        assert len(bedienung["rueckfrage_texte"][wer]) == 2, wer
    assert bedienung["rueckfrage_texte"]["datenschutz"][1] == "https://mastershort.de/datenschutz/"


def test_wer_das_fenster_schliesst_verliert_die_aenderung_der_letzten_700_millisekunden_nicht(
    bedienung,
):
    """Der Fall: NeonPlan speichert 700 ms nach der letzten Änderung. Wer
    in dieser Zeit das Fenster schliesst oder neu lädt, verlor die Änderung -
    gemessen am laufenden Bild: Name der Etage getippt, Tab, Neuladen: Der Hub
    hatte den alten Namen. NeonPlan hört weder auf ``pagehide`` noch auf
    ``unload``; es sichert nur, wenn sein Element aus dem Dokument genommen
    wird. Das tut die Brücke beim Verlassen der Seite, und das Speichern
    geht mit ``keepalive`` hinaus: Eine Anfrage ohne überlebt das Neuladen
    nicht."""
    v = bedienung["verlassen"]["geschlossen"]
    assert v["horcher"] >= 1
    assert v["entfernt"] == 1
    # SOFORT, ohne dazwischen zu warten: Eine Anfrage, die erst nach dem
    # Ereignis ausgelöst wird, erlebt die Seite nicht mehr.
    assert v["gleich"] == [{"art": "neonplan3d/building/save", "keepalive": True}]
    # Und es kommt als Erfolg an - die Oberfläche hält die Änderung dann für gesichert.
    assert v["ausgang"] == {"gut": True}
    # Kommt das Ereignis ein zweites Mal, wird nichts noch einmal gesichert.
    z = bedienung["verlassen"]["zweimal"]
    assert z["entfernt"] == 1
    assert z["gleich"] == [{"art": "neonplan3d/building/save", "keepalive": True}]


def test_kommt_die_seite_in_den_zwischenspeicher_bleibt_das_haus_stehen(bedienung):
    """Gegenprobe: ``pagehide`` kommt auch, wenn der Browser die Seite nur
    einfriert (Wischen «zurück» am iPad) und später lebendig zurückholt. Das
    Haus abzubauen hiesse, in ein leeres Fenster zurückzukehren."""
    v = bedienung["verlassen"]["zwischenspeicher"]
    assert v["horcher"] >= 1
    assert v["entfernt"] == 0
    assert v["noch_im_dokument"] is True
    assert v["gleich"] == [] and v["gefragt_danach"] == 0
    # Und ein Speichern von vorher bekam kein keepalive angehängt, das später hängen bliebe.
    assert bedienung["verlassen"]["speichern_vorher"]["gefragt_danach"] == 0


def test_beim_verlassen_wird_die_leitung_geschlossen_und_kein_wiederverbinden_mehr_gestellt(bedienung):
    """Der Fall: Die Seite stirbt. Eine offene Leitung gehört dann sauber
    geschlossen (der Hub merkt es, statt auf ein Ping zu warten), und ein
    gestellter Wecker zum Wiederverbinden darf nicht mehr ablaufen - er
    öffnete in der sterbenden Seite eine neue. Beides gilt auch für den
    Zwischenspeicher: Die Rückkehr verbindet von sich aus neu."""
    for fall in ("geschlossen", "zwischenspeicher", "ohne_haus"):
        v = bedienung["verlassen"][fall]
        # Vorbedingung, sonst misst der Fall nichts: Es war ein Wecker gestellt.
        assert v["wartende_vorher"] == 1, fall
        assert v["wartende_nachher"] == 0, fall
        assert v["leitung_zu"] == 1, fall


def test_kommt_die_seite_nach_dem_pagehide_doch_zurueck_steht_das_haus_wieder(bedienung):
    """Der Fall: ``pagehide`` ohne ``persisted`` heisst «die Seite stirbt» -
    die Brücke nimmt das Haus heraus, damit NeonPlan sichert. Behält ein
    Browser die Seite trotzdem (gemessen: ``pageshow`` mit ``persisted``
    nach einem ``pagehide`` ohne), blieb «Wird geladen …» bis zum Neuladen:
    Das Element war weg, und nichts hängte es wieder ein. Jetzt tut es
    ``hausZurueck`` - bei ``pageshow`` und wenn die Seite wieder sichtbar
    wird -, verbindet neu und lässt das nächste Speichern wieder gewöhnlich
    hinaus (nicht mit keepalive: Die Seite lebt ja)."""
    z = bedienung["zurueck"]
    for wie in ("pageshow", "sichtbar"):
        v = z[wie]
        # Vorbedingung: Es war wirklich herausgenommen.
        assert v["nach_dem_verlassen"] is False, wie
        assert v["im_dokument"] is True and v["im_haus"] == 1, wie
        assert v["verbunden_neu"] is True, wie
        assert v["speichern"] == [False], wie
    # Gegenprobe: Wo nichts herausgenommen wurde, wird nichts doppelt eingehängt.
    for wie in ("pageshow_ohne_verlassen", "sichtbar_ohne_verlassen", "pageshow_beim_laden"):
        v = z[wie]
        assert v["nach_dem_verlassen"] is True, wie
        assert v["im_dokument"] is True and v["im_haus"] == 1, wie
        assert v["danach_entfernt"] == 0, wie
        assert v["speichern"] == [False], wie
    assert z["pageshow_beim_laden"]["verbunden_neu"] is False
    for wie in ("pageshow", "sichtbar"):
        assert z[wie]["danach_entfernt"] == 0, wie
    # Gegenprobe 2: Stirbt die Seite wirklich, kommt nach dem ``pagehide`` noch
    # ein ``visibilitychange`` auf «hidden». Es holt das Haus nicht zurück und
    # verbindet nicht neu - ein zurückgeholtes Haus gäbe NeonPlan eine zweite
    # Runde in einer Seite, die gleich weg ist, und nähme dem Speichern das keepalive.
    v = z["versteckt"]
    assert v["nach_dem_verlassen"] is False
    assert v["im_dokument"] is False and v["im_haus"] == 0
    assert v["verbunden_neu"] is False
    assert v["speichern"] == [True]


def test_ein_plan_ueber_dem_keepalive_limit_wird_beim_schliessen_nicht_gesendet_sondern_sofort_abgelehnt(
    bedienung,
):
    """Der Fall: Der Browser lässt allen laufenden keepalive-Anfragen zusammen
    64 KiB (in Chromium gemessen: eine mit 65 523 Bytes geht, eine mit 65 587
    nicht). Eine gewöhnliche Anfrage überlebt das Neuladen nicht, und die
    Ablehnung eines zu grossen keepalive-Körpers kommt beim Entladen nie im
    JavaScript an (gemessen: kein ``catch`` läuft). Beides liess die Änderung
    still verschwinden: nicht gesendet, kein Entwurf, keine Meldung. Die Brücke
    sendet deshalb gar nichts und lehnt sofort ab - im selben Mikrotakt des
    Ereignisses; NeonPlan legt dann selbst seinen Entwurf im Browser an und
    bietet ihn beim nächsten Öffnen an («Übernehmen und speichern»). Auch kein
    Senden «nebenher»: Käme die Anfrage doch an, bliebe der Entwurf veraltet
    stehen und überschriebe später den Stand eines anderen Geräts.
    Gezählt wird in Bytes: 40000 Umlaute sind 80000."""
    v = bedienung["verlassen"]
    for fall in ("gross", "umlaute"):
        assert v[fall]["gleich"] == [] and v[fall]["gefragt_danach"] == 0, fall
        absage = {"gut": False, "fehler": v[fall]["ausgang_im_mikrotakt"]["fehler"]}
        assert v[fall]["ausgang_im_mikrotakt"] == absage, fall
        assert v[fall]["ausgang"] == absage, fall
        # Ein Code, den die Oberfläche als gewöhnlichen Fehler behandelt (nicht
        # «stale_plan»: Das hiesse «ein anderes Gerät war schneller»), und ein
        # Satz, der stimmt - er steht in ihrem «Speichern fehlgeschlagen: …».
        assert absage["fehler"] == {"code": "not_connected", "message": "Die Seite wird gerade verlassen"}, fall
    assert v["knapp_darunter"]["gleich"] == [{"art": "neonplan3d/building/save", "keepalive": True}]
    u = bedienung["ueberleben"]
    assert u == {"klein": True, "grenze": True, "drueber": False, "umlaute": False, "kein_text": False}


def test_beim_schliessen_ueberlebt_nur_das_speichern_des_plans(bedienung):
    """Gegenprobe: Ein Befehl, der gross sein darf (ein Bild bis acht
    Megabyte), bekommt nie keepalive - er würde abgelehnt. Wo nichts gehalten
    wird oder das Haus fehlt (das Bündel hat nie geladen), geschieht nichts
    und nichts bricht."""
    v = bedienung["verlassen"]
    assert v["anderer_befehl"]["gleich"] == [{"art": "neonplan3d/image/set", "keepalive": False}]
    assert v["ohne_gehaltenes"]["entfernt"] == 1 and v["ohne_gehaltenes"]["gleich"] == []
    assert v["ohne_haus"]["entfernt"] == 0 and v["ohne_haus"]["gleich"] == []


def test_neonplan_sichert_von_selbst_nur_wenn_sein_element_aus_dem_dokument_genommen_wird():
    """Der Fall: Die Brücke rettet die Änderung der letzten 700 ms, indem sie
    das Haus beim Verlassen der Seite aus dem Dokument nimmt. Das ist der
    einzige Weg, auf dem NeonPlan von selbst sichert: Der Speicher-Wächter
    ruft in ``hostDisconnected`` ``flush``. Auf ``unload`` oder
    ``beforeunload`` hört es nicht, und gesendet wird nichts mit
    ``keepalive`` oder ``sendBeacon``. Das ist am gebauten Bündel gemessen.

    Wer die Oberfläche auffrischt und daran etwas ändert, wird hier rot - und
    misst am laufenden Bild neu (Name der Etage tippen, Tab, Neuladen, am
    Hub nachsehen), bevor er die Brücke anfasst: Sichert NeonPlan künftig
    selbst, sendete die Brücke dasselbe zweimal."""
    haupt = (NEONPLAN / "neonplan3d.js").read_text(encoding="utf-8", errors="replace")
    stelle = haupt.index("hostDisconnected(){this.connected=!1")
    assert "this.flush()" in haupt[stelle : stelle + 300]
    # Der Zeitgeber, den die Brücke nicht abwartet: 700 ms nach der letzten Änderung.
    assert re.search(r"\bvar \w+=700,", haupt)
    alles = "".join(
        p.read_text(encoding="utf-8", errors="replace")
        for n, p in ausgeliefert().items()
        if n.endswith(".js")
    )
    for wort in ("beforeunload", "unload", "sendBeacon", "keepalive"):
        assert wort not in alles, wort
    # Auf «pagehide» hört das Bündel genau einmal: die Diagnose, die der Hub
    # abschaltet (``diagnostics/client`` meldet ``enabled: False``) - sie sichert
    # nichts. Ein zweiter Hörer wäre ein Sichern, das die Brücke nicht kennt:
    # Sie sendete dasselbe doppelt.
    hoerer = re.findall(r'addEventListener\("pagehide",(\w+)\)', alles)
    assert len(hoerer) == 1, hoerer


def test_der_hinweis_zum_grundriss_nennt_die_stelle_wie_sie_im_editor_heisst(bedienung):
    """Der Fall: Der Satz schickte Leute zum «Hintergrundbild» - so heisst
    nichts im Editor. Die Stelle heisst «Vorlage (Grundriss-Bild)» und gehört
    zu einer Etage, die man vorher anlegt. Die Namen kommen aus dem fremden
    Bündel; wer es auffrischt und sie ändert, wird hier rot."""
    editor = (NEONPLAN / "neonplan3d-editor.js").read_text(encoding="utf-8", errors="replace")
    assert "Vorlage (Grundriss-Bild)" in editor
    assert "Etage hinzuf" in editor
    hinweis = bedienung["leerer_plan"]["mit_grundriss"][0]
    assert "Vorlage (Grundriss-Bild)" in hinweis["text"]
    assert "Etage" in hinweis["text"]
    assert "Hintergrundbild" not in hinweis["text"]
    assert "2D-Grundriss als Vorlage herunterladen" in hinweis["knoepfe"]


def test_der_hinweis_unter_dem_leeren_haus_nennt_auch_den_testmodus(bedienung):
    """Der Fall: Wer im Probierkonto (Testmodus) angemeldet ist, darf
    Geräte nicht einrichten - und damit den Plan nicht zeichnen. Der Satz
    «das kann, wer Geräte einrichten darf» liess ihn raten, ob er nur falsch
    angemeldet ist. Der Hub sagt dasselbe in ``SATZ_KEIN_RECHT``; beide
    Sätze enden gleich (der Test dazu steht in test_haus3dplan.py)."""
    hinweis = bedienung["leerer_plan"]["ohne_recht"][0]
    assert hinweis["text"] == (
        "Noch nichts gezeichnet - das kann, wer Geräte einrichten darf (im Testmodus nicht)."
    )


# ── Ein Grundriss aus einer Datei: der Knopf unter dem leeren Haus ──
#
# Der Fall: Wer seinen Grundriss als Datei hat (eine Sicherung aus NeonPlan 3D),
# musste ihn über Editor → Einstellungen → Sicherung → «Komplett-Backup
# wiederherstellen …» einspielen - drei Ebenen weit weg von dem leeren Haus, das
# er vor sich sah. Die Brücke bietet es jetzt dort an. Die Proben stehen in
# ``BEDIENUNGS_PROBE`` (Abschnitt «Ein Grundriss aus einer Datei»); alle Pläne
# darin sind erfunden - ein echter Grundriss gehört in kein Repository.

DATEI_KNOPF = "Grundriss aus Datei einspielen …"
NICHTS_GEAENDERT = "Am Plan hat sich nichts geändert."
SCHON_GEZEICHNET = (
    "Inzwischen ist im Haus etwas gezeichnet - es wurde nichts eingespielt und nichts "
    "überschrieben. Die Datei lässt sich im Editor unter Einstellungen → Sicherung einspielen."
)


def _datei(bedienung, name):
    """Ein Fall der Probe - und dass er überhaupt gelaufen ist."""
    fall = bedienung["datei"][name]
    assert fall["gut"], (name, fall)
    return fall["wert"]


def _zeilen_mit(bericht, anfang):
    return [z for z in bericht["zeilen"] if z["text"].startswith(anfang)]


def test_unter_dem_leeren_haus_steht_der_dateiknopf_auch_wenn_es_keinen_2d_grundriss_gibt(bedienung):
    """Der Fall: Der Hinweis zeigte für Admins nur dann etwas, wenn es einen
    2D-Grundriss gab. Wer ihn nicht hat, sah gar nichts - und der Weg über die
    Sicherung blieb versteckt. Der Dateiknopf steht jetzt immer da, der Satz
    sagt in einem Satz, wofür er gut ist."""
    zeilen = _datei(bedienung, "knopf_ohne_grundriss")
    assert len(zeilen) == 1
    assert zeilen[0]["knoepfe"] == [DATEI_KNOPF, "×"]
    assert "Datei von NeonPlan 3D" in zeilen[0]["text"]
    assert "spielst du hier ein" in zeilen[0]["text"]
    # Auch mit einem einzigen Knopf stapelt die Zeile (Satz über dem Knopf): Daneben quetschte der Knopf
    # den Satz am iPhone auf 31 Punkte Breite. Ohne Knopf (nur das Kreuz) steht der Satz allein davor.
    assert "stapel" in zeilen[0]["klasse"]
    assert "stapel" not in _datei(bedienung, "ohne_recht")["zeilen"][0]["klasse"]


def test_neben_dem_dateiknopf_bleibt_der_2d_grundriss_zum_herunterladen_stehen(bedienung):
    """Der Fall: Die Zeile kannte nur eine Aktion. Mit zwei bleiben beide da -
    der Dateiknopf zuerst (er führt zum fertigen Plan), das Herunterladen
    daneben -, und das Kreuz steht zuletzt, damit die Tab-Taste so geht,
    wie man liest."""
    zeilen = _datei(bedienung, "knopf_mit_grundriss")
    assert len(zeilen) == 1
    assert zeilen[0]["knoepfe"] == [DATEI_KNOPF, "2D-Grundriss als Vorlage herunterladen", "×"]
    # Der Satz nennt weiter die Stelle im Editor, wie sie dort heisst (Befund 5).
    assert "Vorlage (Grundriss-Bild)" in zeilen[0]["text"]
    assert "spielst du hier ein" in zeilen[0]["text"]
    # Zwei Knöpfe und ein Satz in einer Reihe wären auf dem Telefon nur ein Streifen: Der Satz steht darüber.
    assert "stapel" in zeilen[0]["klasse"]
    # Der Satz nennt die Dinge in der Reihenfolge der Knöpfe: erst die Datei, dann das Bild.
    text = zeilen[0]["text"]
    assert text.index("spielst du hier ein") < text.index("Bild herunterladen")


def test_wer_nicht_zeichnen_darf_bekommt_weder_knopf_noch_dateifeld(bedienung):
    """Der Fall: Kind, Gast und das Probierkonto (der Hub meldet es als
    «kein Admin») dürfen den Plan nicht ändern; der Hub lehnte die Datei ab.
    Ein Knopf, der nur in eine Absage läuft, wäre schlimmer als keiner."""
    fall = _datei(bedienung, "ohne_recht")
    assert fall["zeilen"][0]["knoepfe"] == ["×"]
    assert fall["felder"] == 0


def test_ist_im_haus_schon_etwas_gezeichnet_steht_kein_dateiknopf(bedienung):
    """Der Fall: Der Hinweis gehört unter das LEERE Haus. Steht der Plan,
    steht auch der Knopf nicht mehr - die Zeile verschwindet von selbst."""
    assert _datei(bedienung, "plan_nicht_leer") == []


def test_die_hinweiszeile_baut_sich_nicht_bei_jedem_gelesenen_stand_neu_auf(bedienung):
    """Der Fall: Der Plan wird bei jeder Speicherung gelesen, und der Hinweis
    richtet sich danach. Eine Zeile, die sich dabei jedes Mal ersetzt, nähme
    einem Finger auf dem Knopf den Knopf weg und der Tab-Taste den Fokus.
    Kommt der 2D-Grundriss dazu, bekommt die stehende Zeile den zweiten Knopf -
    die Zeile und der Dateiknopf bleiben, was sie waren."""
    fall = _datei(bedienung, "zeile_bleibt_stehen")
    assert fall["unveraendert"] is True
    assert fall["zeile_dieselbe"] is True
    assert fall["knopf_derselbe"] is True
    assert fall["danach"] == [DATEI_KNOPF, "2D-Grundriss als Vorlage herunterladen", "×"]


def test_die_dateiauswahl_geht_im_tipp_selbst_auf_und_davor_wird_nichts_gefragt(bedienung):
    """Der Fall: Safari auf dem iPad lässt eine Dateiauswahl nur zu, wenn sie
    aus der Berührung heraus aufgeht. Ein ``await`` davor - etwa eine Frage
    an den Hub, ob der Plan noch leer ist - und sie bliebe stumm zu. Die
    Probe hält fest, dass der Klick auf das Dateifeld IM Tipp kam, dass die
    Endungen stimmen, dass es ein einziges verstecktes Feld im Dokument
    gibt (auch nach einem zweiten Tipp) und dass bis zur Wahl der Datei
    kein Wort zum Hub ging."""
    fall = _datei(bedienung, "tipp")
    assert fall["vorher_felder"] == 0
    assert fall["vorher_rufe"] == []
    assert fall["nach_rufe"] == []
    assert fall["nach_auswahl"] == [
        {
            "im_tipp": True,
            "accept": ".json,application/json",
            "im_dokument": True,
            "versteckt": True,
            "wert_leer": True,
        }
    ]
    assert fall["zweiter_tipp_felder"] == 1
    assert fall["zweiter_tipp_auswahl"] == 2
    # Eine Auswahl, die ohne Datei endete, lässt den Namen der letzten im Feld stehen; wäre er
    # beim nächsten Tipp noch da, löste dieselbe Datei kein «change» aus, und es geschähe nichts.
    assert fall["nach_auswahl"][0]["wert_leer"] is True
    assert fall["zweiter_tipp_wert_leer"] is True


def test_eine_abgebrochene_dateiauswahl_ist_kein_fehler_und_schickt_nichts(bedienung):
    """Der Fall: Wer die Auswahl ohne Datei schliesst, hat nichts falsch
    gemacht. Keine Zeile, keine Anfrage, der Knopf steht wie zuvor."""
    fall = _datei(bedienung, "abbruch_ohne_datei")
    assert fall["rufe"] == []
    assert [z["knoepfe"] for z in fall["zeilen"]] == [[DATEI_KNOPF, "×"]]
    assert fall["plan_beim_hub"]["revision"] == 0


def test_eine_sicherung_legt_das_bild_vor_dem_plan_ab_und_spielt_den_plan_ohne_packs_ein(bedienung):
    """Der Fall: Die Oberfläche spielt erst den Plan ein und legt danach die
    Bilder ab. Dazwischen meldet der Hub «neue Revision»; ist der Editor
    offen und braucht das Bild lange (gemessen mit vier Sekunden), lädt er
    den Plan, fragt nach dem Bild der Etage, bekommt «gibt es nicht»
    (``image/get``: ``not_found``) - und die Vorlage fehlt bis zum Neuladen.
    Mit den Bildern zuerst ist sie da. Bei einem Bild, das in Millisekunden
    ankommt, zeigt sich der Unterschied nicht. Hier gehen die Bilder VOR dem
    Plan hinaus. Der Plan geht unverändert und mit ``packs: []`` an den Hub -
    dieselbe Form wie bei «Komplett-Backup wiederherstellen»."""
    fall = _datei(bedienung, "sicherung_mit_bild")
    # Vor dem Bild wird gefragt, ob es das beim Hub schon gibt (nur ein neues räumt ein abgelehnter Plan wieder weg).
    assert fall["rufe"] == ["building/get", "image/get", "image/set", "building/get", "backup/import"]
    assert fall["geloescht"] == []
    bild, einspielen = fall["gesendet"]
    assert bild["image_id"] == "img_x"
    assert bild["daten"] == len("data:image/png;base64,AAAA")
    assert bild["schluessel"] == ["type", "image_id", "data"]
    assert einspielen["schluessel"] == ["type", "building", "packs", "nur_wenn_leer"]
    assert einspielen["packs"] == []
    # Der Hub prüft unter seiner Sperre, ob noch nichts gezeichnet ist (Punkt 782, Runde 3).
    assert einspielen["nur_wenn_leer"] is True
    # Die Etage behält die Verweise auf ihr Bild: Es liegt beim Hub, bevor der Plan es nennt.
    assert einspielen["building"]["floors"][0]["background"]["image_id"] == "img_x"
    assert [r["id"] for r in einspielen["building"]["floors"][0]["rooms"]] == ["a", "b"]
    assert fall["plan_beim_hub"]["revision"] == 1


def test_packs_und_weitere_plaene_aus_der_datei_gehen_nie_zum_hub_und_packs_werden_nicht_gemeldet(
    bedienung,
):
    """Der Fall: Eine Komplett-Sicherung kann Packs (gekauft oder gratis) und
    weitere Pläne tragen. Bezahltes bleibt gesperrt: Kein Pack geht in die
    Anfrage, keiner steht in der Bestätigung. Die weiteren Pläne gibt es in
    dieser Fassung nicht - das sagt die Bestätigung ehrlich, ohne sie zu
    übernehmen."""
    fall = _datei(bedienung, "sicherung_mit_bild")
    gesendet = json.dumps(fall["gesendet"], ensure_ascii=False)
    assert "bezahlt" not in gesendet
    assert "Bezahltes" not in gesendet
    assert "zweit" not in gesendet
    text = fall["zeilen"][0]["text"]
    assert "Pack" not in text
    assert "Bezahlt" not in text
    assert "Übernommen ist nur der Hauptplan - weitere Pläne (1) gibt es in dieser Fassung nicht." in text


@pytest.mark.parametrize("name", ["plandatei", "nackter_plan"])
def test_eine_plandatei_kommt_ohne_hintergrund_an_wie_es_die_oberflaeche_selbst_tut(bedienung, name):
    """Der Fall: Die einfache Plandatei (``format: neonplan3d``, auch ohne
    Hülle) trägt keine Bilder. Die Oberfläche nimmt beim Lesen den Hintergrund
    jeder Etage weg (``background = null``), weil seine Bildkennung zu dem
    Haus gehört, aus dem die Datei stammt. Die Brücke tut dasselbe - sonst
    zeigte die Etage auf ein Bild, das es hier nie gab. Bilder gehen dabei
    keine hinaus."""
    fall = _datei(bedienung, name)
    assert fall["rufe"] == ["building/get", "backup/import"]
    (einspielen,) = fall["gesendet"]
    assert einspielen["building"]["floors"][0]["background"] is None
    assert einspielen["packs"] == []
    assert fall["zeilen"][0]["text"] == "Grundriss eingespielt: 1 Etage, 2 Räume, 3 Öffnungen."


def test_nach_dem_einspielen_ist_der_hinweis_weg_und_eine_bestaetigung_steht_an_seiner_stelle(bedienung):
    """Der Fall: Der Plan ist da, der Hinweis «Datei einspielen» darf nicht
    stehen bleiben - und Schweigen wäre auch nichts. Eine kurze Zeile nennt,
    was jetzt im Haus steht; sie ist keine Fehlermeldung und trägt keinen
    Knopf."""
    for name in ("sicherung_ohne_bild", "plandatei"):
        fall = _datei(bedienung, name)
        assert fall["plan_leer"] is False, name
        assert len(fall["zeilen"]) == 1, name
        assert fall["zeilen"][0]["knoepfe"] == [], name
        assert fall["zeilen"][0]["klasse"] == "zeile", name
    assert _datei(bedienung, "sicherung_ohne_bild")["zeilen"][0]["text"] == "Grundriss eingespielt: 1 Etage, 2 Räume, 3 Öffnungen."
    assert _datei(bedienung, "sicherung_mit_bild")["zeilen"][0]["text"].startswith(
        "Grundriss eingespielt: 1 Etage, 2 Räume, 3 Öffnungen, 1 Bild."
    )


def test_der_editor_bekommt_die_neue_revision_bevor_die_bestaetigung_steht(bedienung):
    """Der Fall: Der Weg geht über ``callWS`` - wie jeder Befehl der
    Oberfläche. Damit bekommen die Abonnenten (der Editor, das 3D-Bild)
    die neue Revision, bevor die Antwort verarbeitet wird, und das Haus zeigt
    den Plan ohne Neuladen. Nach dem Einspielen speichert der Editor sofort
    mit der Revision, die er kennt - käme sie später, lehnte der Hub das als
    veraltet ab."""
    fall = _datei(bedienung, "abonnenten_bekommen_die_revision_vor_der_antwort")
    assert fall["ereignisse"] == [{"revision": 5, "plan": "main", "bestaetigung_steht": False}]
    assert fall["hub"] == 5


def test_war_schon_eine_etage_da_nennt_die_bestaetigung_den_wiederherstellungspunkt(bedienung):
    """Der Fall: Eine Etage ohne Raum zählt als «leer» (wie in der
    Oberfläche) und darf überschrieben werden - der Hub legt davor immer
    einen Wiederherstellungspunkt an. Die Bestätigung sagt, wo der Stand
    davor liegt; ohne vorherige Etage fehlt der Satz (nichts zum Zurückholen)."""
    mit = _datei(bedienung, "nach_altem_plan")["zeilen"][0]["text"]
    assert mit.endswith("Der Stand davor liegt unter Einstellungen → Sicherung als Wiederherstellungspunkt.")
    ohne = _datei(bedienung, "sicherung_ohne_bild")["zeilen"][0]["text"]
    assert "Wiederherstellungspunkt" not in ohne


@pytest.mark.parametrize(
    ("name", "satz"),
    [
        ("leer", "Die Datei ist leer."),
        ("nur_leerraum", "Die Datei ist leer."),
        ("kein_json", "Das ist keine Plandatei von NeonPlan 3D - die Datei ist kein JSON."),
        ("andere_art", "Das ist keine Plandatei von NeonPlan 3D."),
        ("liste", "Das ist keine Plandatei von NeonPlan 3D."),
        ("home_assistant", "Das ist keine Plandatei von NeonPlan 3D."),
        ("sicherung_ohne_plan", "Das ist keine Plandatei von NeonPlan 3D."),
        ("plandatei_falsche_fassung", "Das ist keine Plandatei von NeonPlan 3D."),
        ("ohne_raum", "In der Datei ist noch nichts gezeichnet - es gibt keinen Raum zum Einspielen."),
        ("nicht_lesbar", "Die Datei liess sich nicht lesen."),
    ],
)
def test_eine_unbrauchbare_datei_bekommt_einen_satz_und_am_plan_aendert_sich_nichts(bedienung, name, satz):
    """Der Fall: Leer, kein JSON, ein JSON anderer Art (eine Liste, eine
    Home-Assistant-Datei, eine Sicherung ohne Plan, eine Plandatei einer
    anderen Fassung), ein Plan ohne Raum, eine Datei, die sich nicht lesen
    lässt. Jedes Mal: ein kurzer Satz auf Deutsch, der sagt, dass nichts
    geschah - und kein Wort an den Hub. Der Knopf steht weiter da und hat
    den Fokus, damit man es mit der richtigen Datei noch einmal versuchen kann."""
    fall = _datei(bedienung, name)
    assert fall["rufe"] == []
    assert fall["plan_beim_hub"]["revision"] == 0
    assert fall["plan_leer"] is True
    hinweis, meldung = fall["zeilen"]
    assert hinweis["knoepfe"] == [DATEI_KNOPF, "×"]
    assert meldung["text"] == f"{satz} {NICHTS_GEAENDERT}"
    assert "fehler" in meldung["klasse"]
    assert fall["fokus"] == DATEI_KNOPF


def test_eine_zu_grosse_datei_wird_abgelehnt_bevor_sie_gelesen_wird(bedienung):
    """Der Fall: Der Hub nimmt höchstens soviel an, wie ein Plan mit allen
    erlaubten Bildern ergibt. Was darüber liegt, wird nicht erst Stück für
    Stück in den Speicher des Telefons gelesen - der Satz kommt VOR dem Lesen,
    und er nennt die Grenze."""
    fall = _datei(bedienung, "datei_zu_gross")
    assert fall["gelesen"] == 0
    assert fall["rufe"] == []
    assert fall["zeilen"][1]["text"] == (
        f"Die Datei ist zu gross (80 MB) - der Hub nimmt höchstens 72 MB an. {NICHTS_GEAENDERT}"
    )


def test_ein_zu_grosser_plan_wird_abgelehnt_bevor_etwas_hinausgeht(bedienung):
    """Der Fall: Der Hub lehnt einen Plan über 4 000 000 Zeichen ab
    (``MAX_PLAN_ZEICHEN``). Das erfährt man besser vor dem Senden als nach dem
    Warten auf eine Anfrage von vier Megabyte. Kein Bild und kein Einspielen
    gehen hinaus."""
    fall = _datei(bedienung, "plan_zu_gross")
    assert fall["rufe"] == []
    assert fall["zeilen"][1]["text"].startswith("Der Plan in der Datei ist zu gross (")
    assert fall["zeilen"][1]["text"].endswith(f" kB) - der Hub nimmt höchstens 4000 kB an. {NICHTS_GEAENDERT}")


@pytest.mark.parametrize(
    ("name", "grund", "rufe"),
    [
        ("bild_zu_gross", "Das Bild ist zu gross (höchstens 8 MB).", ["building/get", "backup/import"]),
        (
            "bild_vom_hub_abgelehnt",
            "Möglich sind Bilder als PNG, JPEG oder WebP.",
            ["building/get", "image/get", "image/set", "building/get", "backup/import"],
        ),
    ],
)
def test_ein_bild_das_der_hub_nicht_nimmt_haelt_den_plan_nicht_auf_und_wird_genannt(
    bedienung, name, grund, rufe
):
    """Der Fall: Das Foto hinter dem Plan ist zu gross oder kein Bild. Der
    Plan ist die Sache, das Bild die Zugabe: Er kommt an, und die Zeile sagt -
    als Warnung, nicht als Erfolg -, dass ein Bild fehlt und warum. Ein
    Bild über der Grenze geht nicht einmal als Anfrage hinaus (acht Megabyte
    für eine Absage)."""
    fall = _datei(bedienung, name)
    assert fall["rufe"] == rufe
    assert fall["plan_beim_hub"]["revision"] == 1
    (zeile,) = fall["zeilen"]
    assert zeile["text"] == f"Grundriss eingespielt: 1 Etage, 2 Räume, 3 Öffnungen. Ein Bild wurde nicht abgelegt: {grund}"
    assert "fehler" in zeile["klasse"]


@pytest.mark.parametrize(
    ("name", "satz"),
    [
        ("hub_lehnt_ab", "Stockwerk 1: Die Liste «rooms» fehlt."),
        # Der Hub setzt nicht immer einen Punkt; die Brücke setzt genau einen, nie zwei.
        ("hub_lehnt_ab_ohne_punkt", "Ein Satz ohne Punkt."),
        (
            "ohne_recht_beim_hub",
            "Den Plan des 3D-Hauses ändert nur, wer Geräte einrichten darf (im Testmodus nicht).",
        ),
    ],
)
def test_lehnt_der_hub_ab_steht_sein_satz_da_und_der_plan_bleibt_wie_er_war(bedienung, name, satz):
    """Der Fall: Der Hub kennt den Grund besser als die Brücke (die Prüfung
    des Plans, das fehlende Recht im Testmodus). Sein Satz steht da, mit
    Punkt, und dahinter, dass sich nichts geändert hat."""
    fall = _datei(bedienung, name)
    assert fall["rufe"] == ["building/get", "backup/import"]
    assert fall["plan_beim_hub"]["revision"] == 0
    assert fall["zeilen"][1]["text"] == f"{satz} {NICHTS_GEAENDERT}"
    assert fall["fokus"] == DATEI_KNOPF


@pytest.mark.parametrize(
    ("name", "rufe"),
    [
        ("netz_weg_von_anfang_an", ["building/get"]),
        ("netz_weg_beim_bild", ["building/get", "image/get", "image/set"]),
        ("netz_weg_bei_der_bildfrage", ["building/get", "image/get"]),
    ],
)
def test_ist_der_hub_nicht_zu_erreichen_sagt_es_die_zeile_und_nichts_wurde_geaendert(bedienung, name, rufe):
    """Der Fall: Das Netz ist weg, bevor der Plan hinausgeht (beim Nachsehen
    oder beim ersten Bild). Der Plan ging nicht hinaus - das darf die Zeile
    behaupten. Und sie wartet nicht auf jedes weitere Bild, wenn der Hub
    schon weg ist - auch nicht darauf, ein schon abgelegtes wieder wegzunehmen
    (kein ``image/delete`` in der Liste)."""
    fall = _datei(bedienung, name)
    assert fall["rufe"] == rufe
    assert fall["zeilen"][1]["text"] == f"Der Hub ist nicht erreichbar. {NICHTS_GEAENDERT}"
    assert fall["plan_beim_hub"]["revision"] == 0


def test_reisst_die_verbindung_beim_einspielen_ab_behauptet_die_zeile_nicht_dass_nichts_geschah(bedienung):
    """Der Fall: Der Plan ist hinausgegangen, die Antwort kam nicht. Der Hub
    kann ihn angenommen haben. «Am Plan hat sich nichts geändert» wäre dann
    falsch. Die Zeile sagt, dass sie es nicht weiss, und wohin man schaut."""
    fall = _datei(bedienung, "netz_reisst_beim_einspielen_ab")
    text = fall["zeilen"][1]["text"]
    assert text.startswith("Die Verbindung zum Hub ist während des Einspielens abgerissen")
    assert NICHTS_GEAENDERT not in text
    assert "versuch es noch einmal" in text
    # Es ist eine Warnung am Rand der Zeile und kein Erfolg.
    assert "fehler" in fall["zeilen"][1]["klasse"]


@pytest.mark.parametrize(
    ("name", "rufe", "revision"),
    [
        ("nach_dem_lesen_schon_gezeichnet", ["building/get"], 7),
        (
            "nach_den_bildern_schon_gezeichnet",
            ["building/get", "image/get", "image/set", "building/get"],
            9,
        ),
    ],
)
def test_ein_plan_der_inzwischen_gezeichnet_ist_wird_nie_ueberschrieben(bedienung, name, rufe, revision):
    """Der Fall: Zwischen dem Anzeigen des Knopfs und dem Senden kann ein
    anderes Gerät gezeichnet haben - nach dem Lesen der Datei oder, weil
    die Bilder Zeit brauchen, noch nach den Bildern. Die Brücke fragt den
    Hub (nicht ihr Gedächtnis), und sie fragt zum zweiten Mal, so spät es
    geht. Gezeichnet: Es geht kein «backup/import» hinaus, der Plan des
    anderen Geräts bleibt, und die Zeile nennt den Weg über den Editor."""
    fall = _datei(bedienung, name)
    assert fall["rufe"] == rufe
    assert "backup/import" not in fall["rufe"]
    assert fall["plan_beim_hub"]["revision"] == revision
    assert [e["name"] for e in fall["plan_beim_hub"]["building"]["floors"]] == ["Anderswo"]
    assert fall["zeilen"] == [
        {"text": SCHON_GEZEICHNET, "knoepfe": [], "klasse": "zeile fehler"}
    ]
    assert fall["plan_leer"] is False


def test_ist_beim_tipp_schon_etwas_gezeichnet_geht_die_dateiauswahl_gar_nicht_auf(bedienung):
    """Der Fall: Die Zeile steht noch, der Plan hat sich aber schon geändert.
    Der Tipp öffnet keine Dateiauswahl (die Datei käme zu nichts), nennt den
    Grund und nimmt den Hinweis weg - und es ist keine Anfrage nötig, um das
    zu wissen."""
    fall = _datei(bedienung, "beim_tipp_schon_gezeichnet")
    assert fall["auswahl"] == []
    assert fall["felder"] == 0
    assert fall["rufe"] == []
    assert fall["zeilen"] == [{"text": SCHON_GEZEICHNET, "knoepfe": [], "klasse": "zeile fehler"}]


def test_waehrend_das_einspielen_laeuft_gibt_es_keinen_knopf_und_keinen_zweiten_start(bedienung):
    """Der Fall: Eine Datei von mehreren Megabyte braucht auf dem Telefon einen
    Augenblick. Ein zweiter Tipp (oder eine zweite Datei) spielte dasselbe
    ein zweites Mal ein. Solange es läuft, steht eine Zeile ohne Knopf, und
    eine zweite Datei wird nicht angefasst."""
    fall = _datei(bedienung, "beim_einspielen_laeuft_kein_zweiter_start")
    assert fall["waehrend"] == {
        "zeilen": [{"text": "Grundriss wird eingespielt …", "knoepfe": [], "klasse": "zeile"}],
        "laeuft": True,
    }
    assert fall["nachher"]["rufe"] == ["building/get", "backup/import"]
    assert fall["nachher"]["zeilen"][0]["text"] == "Grundriss eingespielt: 1 Etage, 2 Räume, 3 Öffnungen."


def test_das_einspielen_spricht_nur_den_hub_an_und_nennt_kein_token_in_einer_adresse(bedienung):
    """Der Fall: Vier Zusagen gelten für das 3D-Haus; zwei davon betreffen
    diesen Knopf. Nichts verlässt das Haus - jede Anfrage geht an die eine
    Adresse der Befehle (``/api/haus3d/ruf``), auch mit Bildern -, und kein
    Token steht in einer Adresse (der Zugang reist im Kopf, nie in der
    Adresse)."""
    fall = _datei(bedienung, "sicherung_mit_bild")
    assert set(fall["adressen"]) == {"http://hub.test:8080/api/haus3d/ruf"}
    assert len(fall["adressen"]) == 5
    assert "?" not in fall["adressen"][0]


DAZWISCHEN = (
    "Zwischendurch wurde im Haus noch etwas gespeichert - dieser Stand ist jetzt ersetzt und liegt "
    "unter Einstellungen → Sicherung als Wiederherstellungspunkt."
)


def test_ein_plan_der_nicht_angenommen_wird_nimmt_seine_neuen_bilder_wieder_mit(bedienung):
    """Der Fall: Die Bilder gehen vor dem Plan hinaus (sonst fehlt die Vorlage
    im offenen Editor). Lehnt der Hub den Plan danach ab - hier: mehr als 20
    Stockwerke -, blieben sie liegen, ohne dass einer sie nennt, und der Hub
    räumt solche erst beim Start nach einem Tag weg; bis dahin zählen sie gegen
    seine Grenze von 200 Bildern und 64 MB. Die Brücke nimmt wieder weg, was sie
    selbst neu abgelegt hat."""
    fall = _datei(bedienung, "plan_abgelehnt_bild_geht_zurueck")
    # Vor dem Wegnehmen wird der Plan gelesen: Was er nennt, bleibt (siehe unten).
    assert fall["rufe"] == [
        "building/get",
        "image/get",
        "image/set",
        "building/get",
        "backup/import",
        "building/get",
        "image/delete",
    ]
    assert fall["geloescht"] == ["img_x"]
    assert fall["bilder_beim_hub"] == []
    assert fall["zeilen"][1]["text"] == f"Ein Plan hat höchstens 20 Stockwerke. {NICHTS_GEAENDERT}"


def test_ein_bild_das_es_beim_hub_schon_gab_bleibt_auch_wenn_der_plan_abgelehnt_wird(bedienung):
    """Der Fall: Spielt jemand die Sicherung seines eigenen Hauses wieder ein,
    gibt es die Bilder schon - ein Stockwerk des Hauses kann eines zeigen. Der
    Hub schützt nur, was ein Wiederherstellungspunkt nennt, nicht was der
    jetzige Plan zeigt: Ein ``image/delete`` darauf risse die Vorlage einer
    Etage weg, die nichts mit diesem Einspielen zu tun hat. Darum wird vor dem
    Ablegen gefragt, und nur Neues geht wieder."""
    fall = _datei(bedienung, "plan_abgelehnt_bild_war_schon_da")
    assert fall["rufe"] == ["building/get", "image/get", "image/set", "building/get", "backup/import"]
    assert fall["geloescht"] == []
    assert fall["bilder_beim_hub"] == ["img_x"]


def test_ein_bild_das_der_hub_gar_nicht_nahm_wird_auch_nicht_weggenommen(bedienung):
    """Der Fall: Der Hub lehnte das Bild ab und danach den Plan. Es liegt nichts
    beim Hub, also gibt es nichts wegzunehmen - kein Befehl ins Leere."""
    fall = _datei(bedienung, "plan_abgelehnt_ein_bild_nicht_abgelegt")
    assert "image/delete" not in fall["rufe"]
    assert fall["bilder_beim_hub"] == []


def test_faellt_das_netz_mitten_in_den_bildern_aus_wird_nicht_auch_noch_aufgeraeumt(bedienung):
    """Der Fall: Das erste Bild liegt beim Hub, das zweite kommt nicht an. Der Hub
    ist weg - ein Wegnehmen des ersten wartete nur auf seine Frist, und niemand
    sähe etwas davon. Die Zeile sagt, dass der Hub nicht erreichbar ist."""
    fall = _datei(bedienung, "netz_weg_beim_zweiten_bild")
    assert fall["rufe"] == ["building/get", "image/get", "image/set", "image/get", "image/set"]
    assert fall["zeilen"][1]["text"] == f"Der Hub ist nicht erreichbar. {NICHTS_GEAENDERT}"
    assert fall["geloescht"] == []
    assert fall["bilder_beim_hub"] == ["a"]


def test_ist_unklar_ob_es_das_bild_schon_gab_wird_es_nicht_weggenommen(bedienung):
    """Der Fall: Der Hub antwortet auf «gibt es das Bild?» mit einem Fehler, der
    nicht «gibt es nicht» heisst. Dann ist nicht sicher, dass es neu ist - und
    was nicht sicher neu ist, nimmt die Brücke nicht weg: Es könnte die Vorlage
    einer Etage sein, die da ist."""
    fall = _datei(bedienung, "plan_abgelehnt_bildfrage_unklar")
    assert fall["rufe"] == ["building/get", "image/get", "image/set", "building/get", "backup/import"]
    assert fall["geloescht"] == []
    assert fall["bilder_beim_hub"] == ["img_x"]


def test_reisst_die_verbindung_beim_einspielen_ab_bleiben_die_bilder_liegen(bedienung):
    """Der Fall: Der Plan ging hinaus, die Antwort kam nicht. Er kann
    angekommen sein und das Bild nennen - es wegzunehmen risse die Vorlage
    einer Etage weg, die da ist. Und beim Netzausfall wartete jedes Wegnehmen
    auf seine Frist."""
    fall = _datei(bedienung, "netz_reisst_mit_bild")
    assert fall["rufe"][-1] == "backup/import"
    assert "image/delete" not in fall["rufe"]
    assert fall["bilder_beim_hub"] == ["img_x"]


def test_zeichnet_jemand_zwischen_dem_nachsehen_und_dem_einspielen_sagt_es_die_bestaetigung(bedienung):
    """Der Fall: Ein Plan mit Räumen lässt der Hub nicht ersetzen (``nur_wenn_leer``),
    aber «Etage hinzufügen» legt eine Etage OHNE Raum an - der Plan gilt weiter
    als leer, und das Einspielen ersetzt diesen Stand. Zwischen dem letzten
    Nachsehen und dem Einspielen kann ein anderes Gerät so speichern; sein Stand
    läge nur noch als Wiederherstellungspunkt da - ohne dass die Zeile ein Wort
    davon sagte. Die Revision verrät es: Nach dem Nachsehen zählt der Hub genau
    eine hoch (das Einspielen), war es mehr, hat jemand dazwischen gespeichert.
    Die Zeile sagt es - als Warnung -, und sagt, wo der Stand liegt."""
    for name in ("dazwischen_gespeichert", "dazwischen_gespeichert_mit_bild"):
        fall = _datei(bedienung, name)
        assert fall["plan_beim_hub"]["revision"] == 2, name
        (zeile,) = fall["zeilen"]
        assert zeile["text"].endswith(DAZWISCHEN), name
        assert "fehler" in zeile["klasse"], name
        # Nicht doppelt: Der gewöhnliche Satz zum Stand davor passt hier nicht (es war ein anderer).
        assert zeile["text"].count("Wiederherstellungspunkt") == 1, name


def test_nennt_der_hub_keine_revision_wird_auch_nichts_behauptet(bedienung):
    """Der Fall: Ohne Revision lässt sich nichts vergleichen. Eine Warnung, die
    niemand belegen kann, wäre Lärm - und der Erfolg bliebe ein Erfolg."""
    fall = _datei(bedienung, "revision_unbekannt")
    assert fall["zeilen"][0]["text"] == "Grundriss eingespielt: 1 Etage, 2 Räume, 3 Öffnungen."
    assert fall["zeilen"][0]["klasse"] == "zeile"


def test_die_revision_zwischen_zwei_staenden_wird_richtig_gelesen(bedienung):
    """Der Fall: Genau eine Revision mehr (das Einspielen selbst) ist
    ungestört - auch ab null. Alles andere ist «dazwischen»: zwei mehr, aber
    auch weniger (ein Hub, der zurückgesetzt wurde). Fehlt eine Zahl, gilt «nein»."""
    d = _datei(bedienung, "rein")["dazwischen"]
    assert d == {
        "eine": False,
        "zwei": True,
        "null_eins": False,
        "vorher_fehlt": False,
        "nachher_fehlt": False,
        "zurueck": True,
    }


def test_nach_dem_einspielen_geht_der_fokus_ins_haus_und_wird_niemandem_weggenommen(bedienung):
    """Der Fall: Mit der Zeile ist der Knopf weg, auf dem die Tastatur stand.
    Der Fokus fiele auf ``<body>``, und weil die Zeilen am Ende des Dokuments
    stehen, verliesse die nächste Tab-Taste die Seite (gemessen: der Fokus
    blieb auf ``body``). Er geht ins Haus - dorthin, wo man jetzt
    weiterarbeitet. Hat die Person inzwischen woanders hingetippt, bleibt er
    dort."""
    fall = _datei(bedienung, "fokus_geht_ins_haus")
    assert fall["fokus_id"] == "haus"
    assert fall["haus_tabindex"] == "-1"
    # Auch nach einem Erfolg mit Warnung (ein Bild fehlte).
    assert _datei(bedienung, "bilder_mit_demselben_grund")["fokus_id"] == "haus"
    assert _datei(bedienung, "fokus_bleibt_wo_er_ist")["fokus_id"] == "woanders"


def test_ohne_einspielen_aendert_sich_am_fokus_nichts_ausser_dass_der_knopf_ihn_zurueckbekommt(bedienung):
    """Der Fall: Der Fokus ins Haus gilt nur für den Erfolg. Bei einer Absage steht
    der Knopf wieder da und hat ihn (das Haus bleibt unberührt)."""
    fall = _datei(bedienung, "hub_lehnt_ab")
    assert fall["fokus"] == DATEI_KNOPF
    assert fall["haus_tabindex"] is None


def test_mehrere_gruende_fuer_fehlende_bilder_stehen_beide_da_und_derselbe_nur_einmal(bedienung):
    """Der Fall: Fünf Bilder fehlten aus drei Gründen, und die Zeile nannte den
    Grund des ersten - als hätte er für alle gegolten. Sind es verschiedene,
    sagt sie es und nennt die ersten beiden; ist es derselbe, steht er einmal."""
    verschieden = _datei(bedienung, "bilder_mit_verschiedenen_gruenden")["zeilen"][0]["text"]
    assert verschieden == (
        "Grundriss eingespielt: 1 Etage, 2 Räume, 3 Öffnungen. "
        "3 Bilder wurden nicht abgelegt, aus verschiedenen Gründen - zum Beispiel: "
        "Das Bild ist zu gross (höchstens 8 MB). Das Bild in der Datei ist leer oder unlesbar."
    )
    gleich = _datei(bedienung, "bilder_mit_demselben_grund")["zeilen"][0]["text"]
    assert gleich.endswith("2 Bilder wurden nicht abgelegt: Das Bild ist zu gross (höchstens 8 MB).")
    rein = _datei(bedienung, "rein")["satz_gruende"]
    assert rein["zwei"].endswith(
        "2 Bilder wurden nicht abgelegt, aus verschiedenen Gründen - zum Beispiel: Erster Grund. Zweiter Grund."
    )
    # Vier Bilder, drei Gründe, einer doppelt: Gezählt werden alle Bilder, genannt höchstens zwei Gründe.
    assert rein["viele"].endswith("4 Bilder wurden nicht abgelegt, aus verschiedenen Gründen - zum Beispiel: A. B.")
    assert rein["einer_von_zwei_bildern"].endswith("Ein Bild wurde nicht abgelegt: Nur einer.")


@pytest.mark.parametrize(
    ("name", "satz"),
    [
        ("zahl_ohne_zahl", "Das ist keine Plandatei von NeonPlan 3D - im Plan steht eine Zahl, die keine ist."),
        ("zu_tief_verschachtelt", "Das ist keine Plandatei von NeonPlan 3D - der Plan ist zu tief verschachtelt."),
    ],
)
def test_ein_plan_mit_unmoeglicher_zahl_oder_tiefe_wird_vor_dem_senden_abgelehnt(bedienung, name, satz):
    """Der Fall: ``1e999`` liest ``JSON.parse`` als «unendlich», und
    ``JSON.stringify`` schreibt daraus still ``null`` - der Hub bekäme einen
    Plan mit einem Loch und sähe nie, dass etwas fehlt. Eine Datei mit
    Tausenden Ebenen lehnte er erst beim Lesen der Anfrage ab, mit einem Satz
    über die Anfrage, der die Datei nicht erwähnt. Beides sagt die Brücke
    selbst, vor dem Senden, und am Plan ändert sich nichts."""
    fall = _datei(bedienung, name)
    assert fall["rufe"] == []
    assert fall["plan_beim_hub"]["revision"] == 0
    assert fall["zeilen"][1]["text"] == f"{satz} {NICHTS_GEAENDERT}"


@pytest.mark.parametrize("ebenen", [61, 62])
def test_die_tiefe_der_bruecke_ist_die_des_hubs_auf_die_ebene_genau(bedienung, ebenen):
    """Der Fall: Die Brücke sagt «zu tief», wo der Hub es sagte - nicht eine
    Ebene früher (ein brauchbarer Plan würde abgewiesen) und nicht eine später
    (der Hub risse ihn nach dem Warten ab, und seine Bilder lägen schon da)."""
    from homepilot.core import haus3dplan

    tief: Any = 1
    for _ in range(ebenen):
        tief = [tief]
    plan = {
        "version": 1,
        "settings": {},
        "floors": [
            {
                "id": "f-EG",
                "name": "EG",
                "rooms": [{"id": "a", "name": "Raum a", "points": []}],
                "openings": [],
                "furniture": [],
                "placements": [],
                "extra": tief,
            }
        ],
    }
    try:
        haus3dplan.pruefen(plan)
        hub_nimmt_an = True
    except haus3dplan.PlanFehler:
        hub_nimmt_an = False
    rein = _datei(bedienung, "rein")
    assert rein["tiefe"][str(ebenen)]["ok"] is hub_nimmt_an
    # Wie tief auch immer: ohne dass JSON.stringify daran scheitert (es käme ab einigen Tausend nicht mehr durch).
    assert rein["tiefe_tausende"] == {
        "ok": False,
        "satz": "Das ist keine Plandatei von NeonPlan 3D - der Plan ist zu tief verschachtelt.",
    }


def test_eine_grosse_aber_endliche_zahl_ist_kein_grund_zur_ablehnung(bedienung):
    """Der Fall: Eine Obergrenze für Zahlen im Plan wäre geraten (ein Zeitstempel in
    Millisekunden hat zwölf Stellen, die Oberfläche kennt keine Grenze für
    Koordinaten, und wie sich der Editor an einer sehr grossen Zahl verhält,
    liegt bei ihm). Abgelehnt wird nur, was gar keine Zahl ist."""
    rein = _datei(bedienung, "rein")
    assert rein["zahl_gross_aber_endlich"] is None
    assert rein["zahl_unendlich"]["ok"] is False


def test_nennt_der_hub_den_stand_des_plans_nicht_wird_nichts_eingespielt(bedienung):
    """Der Fall: Der Hub antwortet auf die Frage nach dem Plan ohne Plan. Ob
    noch nichts gezeichnet ist, weiss die Brücke dann nicht - und überschriebe
    im Zweifel nichts."""
    fall = _datei(bedienung, "stand_ohne_plan")
    assert fall["rufe"] == ["building/get"]
    assert fall["zeilen"][1]["text"] == (
        f"Der Hub hat den Stand des Plans nicht genannt. {NICHTS_GEAENDERT}"
    )


def test_geschieht_etwas_unerwartetes_ist_der_knopf_danach_nicht_tot(bedienung):
    """Der Fall: Etwas, womit die Brücke nicht rechnet (eine Datei, die schon beim
    Ansehen wirft), darf nicht lautlos enden und nicht den Knopf sperren: Ein
    ``einspielenLaeuft``, das für immer wahr bliebe, hiesse für immer «es
    läuft schon». Die Zeile sagt, dass nichts geändert ist, der Knopf steht
    wieder da, und ein zweiter Versuch geht durch."""
    fall = _datei(bedienung, "unerwartete_ausnahme")
    erst = fall["erst"]
    assert erst["zeilen"][1] == {
        "text": f"Beim Einspielen ist etwas schiefgegangen. {NICHTS_GEAENDERT}",
        "knoepfe": [],
        "klasse": "zeile fehler",
    }
    assert erst["laeuft"] is False
    assert erst["knopf"] is True
    assert fall["danach"]["zeilen"][0]["text"] == "Grundriss eingespielt: 1 Etage, 2 Räume, 3 Öffnungen."


def test_ein_hintergrund_von_aussen_wird_in_der_bestaetigung_genannt_und_nicht_geladen(bedienung):
    """Der Fall: Eine Datei kann als Hintergrund eine Adresse im Netz tragen. Das
    3D-Haus lädt nichts von aussen (die Content-Security-Policy sperrt es): Die
    Bestätigung sagt es, damit niemand einen leeren Hintergrund sucht. ``callWS``
    meldet den Satz zwar schon selbst, aber diese Bestätigung ersetzt ihn
    gleich - er gehört hierher. Es geht nur eine Zeile hinaus: der Erfolg."""
    fall = _datei(bedienung, "hintergrund_von_aussen")
    assert fall["zeilen"] == [
        {
            "text": (
                "Grundriss eingespielt: 1 Etage, 2 Räume, 3 Öffnungen. "
                "Bilder von aussen lädt das 3D-Haus nicht - nichts verlässt das Haus. "
                "Nimm eine Farbe oder einen Farbverlauf."
            ),
            "knoepfe": [],
            "klasse": "zeile",
        }
    ]
    assert set(fall["adressen"]) == {"http://hub.test:8080/api/haus3d/ruf"}


def test_das_kreuz_schliesst_den_hinweis_und_jeder_gelesene_stand_laesst_ihn_zu(bedienung):
    """Der Fall: Wer den Hinweis wegklickt, will ihn nicht mehr. Jede Speicherung
    liest den Plan neu und ruft den Hinweis noch einmal; er darf nicht
    wiederkommen, auch nicht, wenn der 2D-Grundriss dazukommt."""
    fall = _datei(bedienung, "kreuz_schliesst_und_bleibt_zu")
    assert fall["nach_kreuz"] == []
    assert fall["danach"] == []


def test_nach_der_wahl_ist_das_dateifeld_wieder_leer_damit_dieselbe_datei_noch_einmal_geht(bedienung):
    """Der Fall: Ein Browser löst kein «change» aus, wenn dieselbe Datei noch
    einmal gewählt wird - und das ist der übliche Fall nach einer Absage und
    einer Korrektur an der Datei. Das Feld trägt nach der Wahl den Namen der
    Datei; die Brücke leert es gleich, nachdem sie die Datei in der Hand hat."""
    for name in ("sicherung_ohne_bild", "hub_lehnt_ab", "leer"):
        assert _datei(bedienung, name)["feld_wert"] == "", name


def test_es_bleibt_keine_ablehnung_unbehandelt(bedienung):
    """Der Fall: Etwas, womit die Brücke nicht rechnet, darf nicht als
    «unbehandelte Ablehnung» enden - im Browser stünde sie nur in der Konsole,
    und der Knopf behielte den Zustand «es läuft» für immer."""
    assert bedienung["unbehandelt"] == []


# ── Runde 3: der Dateiknopf nach der Gegenprüfung ──────────────────────────

UNKLAR = (
    "Der Hub hat nicht eindeutig geantwortet - ob der Grundriss angekommen ist, zeigt das Haus. "
    "Steht danach noch der Hinweis, versuch es noch einmal."
)


@pytest.mark.parametrize("name", ["unklar_502", "unklar_504", "unklar_unlesbar", "unklar_verschluckt"])
def test_hat_der_hub_den_plan_angewendet_und_antwortet_unklar_bleibt_die_vorlage_und_die_zeile_behauptet_nichts(
    bedienung, name
):
    """Der Fall: Der Hub wendet den Plan an und antwortet dann nicht eindeutig -
    ein Proxy davor meldet 502 oder 504, die Antwort ist kein JSON, oder er
    «verschluckt» sich (``unknown_error`` kommt auch NACH dem Schreiben). Der Plan
    liegt (Revision 1, mit der Vorlage); die Zeile sagte «Am Plan hat sich nichts
    geändert», und die Brücke nahm die gerade abgelegte Vorlage per
    ``image/delete`` wieder weg - der Plan nannte sie weiter, die Vorlage war
    verloren (sie liesse sich nur aus der Datei holen: Der Wiederherstellungspunkt
    enthält sie nicht). Jetzt: kein Wegnehmen, und der Satz sagt, dass es offen ist."""
    fall = _datei(bedienung, name)
    assert fall["rufe"] == ["building/get", "image/get", "image/set", "building/get", "backup/import"]
    assert fall["geloescht"] == []
    assert fall["bilder_beim_hub"] == ["img_x"]
    assert fall["plan_beim_hub"]["revision"] == 1
    zeile = fall["zeilen"][1]
    assert zeile["text"] == UNKLAR
    assert NICHTS_GEAENDERT not in zeile["text"]
    assert "fehler" in zeile["klasse"]


def test_eine_absage_vor_dem_schreiben_bleibt_ein_nichts_geaendert_und_raeumt_das_neue_bild_auf(bedienung):
    """Der Gegenfall zu «unklar»: Ein 400 kommt, bevor der Hub schreibt. Dort
    stimmt «Am Plan hat sich nichts geändert», und das neue Bild geht wieder weg."""
    fall = _datei(bedienung, "abgesagt_400")
    assert fall["zeilen"][1]["text"] == f"Das ist keine Anfrage. {NICHTS_GEAENDERT}"
    assert fall["geloescht"] == ["img_x"]
    assert fall["bilder_beim_hub"] == []
    assert fall["plan_beim_hub"]["revision"] == 0


def test_welche_antworten_den_ausgang_offen_lassen_und_welche_nicht(bedienung):
    """Der Fall: Die Unterscheidung steckt in einer reinen Funktion. Offen:
    Netz, unlesbare Antwort, «verschluckt», jeder 5xx. Nicht offen: jede Absage
    mit Code und Satz, 401, 403, 429, 400 - und was nur so aussieht (``http_5``,
    ``http_502x``, ein Code mit etwas davor). Ohne Code (eine Ausnahme auf dem
    Rückweg): offen."""
    rein = _datei(bedienung, "rein")
    offen = {code for code, wert in rein["unklar"].items() if wert}
    assert offen == {"not_connected", "invalid_response", "unknown_error", "http_500", "http_502", "http_504", "http_599"}
    # Ohne Code (eine Ausnahme irgendwo auf dem Rückweg, nachdem der Hub geschrieben haben kann): offen -
    # «nichts geändert» zu sagen und Bilder wegzunehmen wäre dort das Teure, wenn es falsch ist.
    assert rein["unklar_ohne_code"] == [True, True, True, True, True]
    assert rein["unklar_saetze"]["netz"].startswith("Die Verbindung zum Hub ist während des Einspielens abgerissen")
    assert rein["unklar_saetze"]["antwort"] == UNKLAR
    assert rein["unklar_saetze"]["nichts"] == UNKLAR


@pytest.mark.parametrize(
    ("name", "grund"),
    [("bild_hub_antwortet_502", "Der Hub antwortet mit 502."), ("bild_hub_zu_viele_anfragen", "Zu viele Anfragen.")],
)
def test_kommt_ein_bild_nicht_an_weil_der_hub_nicht_konnte_sagt_die_zeile_wie_man_es_nachholt(bedienung, name, grund):
    """Der Fall: Beim Ablegen der Vorlage antwortet der Hub nicht oder gerade nicht (502, 429).
    Der Plan geht ohne sie ein - ein zweiter Versuch mit derselben Datei geht hier nicht mehr (der
    Plan ist nicht mehr leer). Die Zeile sagt, dass die Vorlage fehlt, und nennt den Weg, der bleibt:
    dieselbe Datei im Editor unter Einstellungen → Sicherung einspielen. Warnung, nicht Erfolg."""
    fall = _datei(bedienung, name)
    assert fall["plan_beim_hub"]["revision"] == 1
    (zeile,) = fall["zeilen"]
    assert zeile["text"] == (
        "Grundriss eingespielt: 1 Etage, 2 Räume, 3 Öffnungen. "
        f"Ein Bild wurde nicht abgelegt: {grund} "
        "Die Vorlage holst du nach, wenn du dieselbe Datei im Editor unter Einstellungen → Sicherung noch einmal einspielst."
    ), zeile["text"]
    assert "fehler" in zeile["klasse"]


def test_ein_bild_das_der_hub_selbst_ablehnt_bekommt_keinen_hinweis_zum_nachholen(bedienung):
    """Gegenprobe: Lehnt der Hub das Bild als Bild ab (kein PNG, JPEG, WebP), hülfe ein zweiter Versuch
    nicht - der Satz verspräche etwas, das nicht stimmt."""
    (zeile,) = _datei(bedienung, "bild_vom_hub_abgelehnt")["zeilen"]
    assert "Die Vorlage holst du nach" not in zeile["text"]
    rein = _datei(bedienung, "rein")
    nachholbar = {code for code, wert in rein["wiederholbar"].items() if wert}
    assert nachholbar == {"not_connected", "invalid_response", "unknown_error", "http_502", "http_429", "http_408"}
    assert rein["wiederholbar_ohne_code"] == [True, True]


def test_spielen_zwei_geraete_dieselbe_datei_ein_behaelt_der_fertige_plan_sein_bild(bedienung):
    """Der Fall: Beide Geräte spielen DIESELBE Sicherung mit Bild ein; der Plan des
    anderen nennt dieselbe Bildkennung. Der Hub schützt beim ``image/delete`` nur
    Bilder, die ein Wiederherstellungspunkt nennt - nicht die des jetzigen Plans.
    Nachgestellt: A legt das Bild ab, B ist fertig (Revision 1, sein Plan nennt das
    Bild), A findet «belegt» und räumte auf - das Bild war weg, der Plan nannte
    es weiter (stiller Verlust der Vorlage). Bei «belegt» wird nicht aufgeräumt."""
    fall = _datei(bedienung, "zwei_geraete_dieselbe_datei_belegt")
    assert fall["rufe"] == ["building/get", "image/get", "image/set", "building/get"]
    assert fall["geloescht"] == []
    assert fall["bilder_beim_hub"] == ["img_x"]
    assert fall["zeilen"] == [{"text": SCHON_GEZEICHNET, "knoepfe": [], "klasse": "zeile fehler"}]


def test_vor_dem_aufraeumen_wird_der_plan_gelesen_und_was_er_nennt_bleibt(bedienung):
    """Der Fall: Lehnt der Hub den Plan ab, nimmt die Brücke ihre neuen Bilder wieder
    weg - aber nicht, was der Plan inzwischen nennt (ein anderes Gerät hat dieselbe
    Datei eingespielt, ehe unsere Absage kam), und nichts, wenn sich der Plan nicht
    lesen lässt (im Zweifel liegen lassen: Der Hub räumt Bilder, die keiner nennt,
    beim Start von selbst weg)."""
    nennt = _datei(bedienung, "abgelehnt_aber_der_plan_nennt_das_bild")
    assert nennt["rufe"][-2:] == ["backup/import", "building/get"]
    assert nennt["geloescht"] == []
    assert nennt["bilder_beim_hub"] == ["img_x"]
    unlesbar = _datei(bedienung, "abgelehnt_und_der_plan_laesst_sich_nicht_lesen")
    assert unlesbar["rufe"][-2:] == ["backup/import", "building/get"]
    assert "image/delete" not in unlesbar["rufe"]
    assert unlesbar["bilder_beim_hub"] == ["img_x"]
    # Auch wenn die Antwort lesbar ist, aber keinen Plan enthält: nichts löschen.
    ohne_plan = _datei(bedienung, "abgelehnt_und_der_plan_nennt_kein_building")
    assert ohne_plan["rufe"][-2:] == ["backup/import", "building/get"]
    assert "image/delete" not in ohne_plan["rufe"]
    assert ohne_plan["bilder_beim_hub"] == ["img_x"]


def test_alle_neuen_bilder_eines_abgelehnten_plans_gehen_wieder_nicht_nur_das_erste(bedienung):
    """Der Fall: Zwei Bilder liegen neu beim Hub, der Plan wird abgelehnt - beide gehen
    wieder (eine Schleife, die nach dem ersten aufhörte, bliebe unbemerkt)."""
    fall = _datei(bedienung, "abgelehnt_zwei_neue_bilder")
    assert fall["geloescht"] == ["a", "b"]
    assert fall["bilder_beim_hub"] == []
    assert fall["rufe"][-3:] == ["building/get", "image/delete", "image/delete"]


def test_faellt_das_netz_beim_aufraeumen_aus_wird_kein_zweites_bild_mehr_versucht(bedienung):
    """Der Fall: Der Hub ist beim Wegnehmen des ersten Bildes weg. Das zweite
    wartete nur auf seine Frist - die Brücke hört auf, und der Satz bleibt der des Hubs."""
    fall = _datei(bedienung, "abgelehnt_netz_weg_beim_aufraeumen")
    assert fall["rufe"].count("image/delete") == 1
    assert fall["bilder_beim_hub"] == ["a", "b"]
    assert fall["zeilen"][1]["text"] == f"Ein Plan hat höchstens 20 Stockwerke. {NICHTS_GEAENDERT}"


@pytest.mark.parametrize("name", ["gleichzeitig_gezeichnet", "gleichzeitig_gezeichnet_mit_bild"])
def test_zeichnet_ein_anderes_geraet_genau_zwischen_nachsehen_und_einspielen_sagt_der_hub_belegt(bedienung, name):
    """Der Fall: Das letzte Nachsehen der Brücke und das Einspielen liegen eine
    Anfrage auseinander; dazwischen kann ein anderes Gerät zeichnen. Die Brücke
    sendet ``nur_wenn_leer``, der Hub prüft unter seiner Sperre und sagt «belegt»,
    ohne etwas anzufassen. Die Zeile nennt den Weg über den Editor, der Plan des
    anderen Geräts bleibt (Revision 1, «Anderswo»), und nichts wird aufgeräumt:
    Das Bild kann der Plan des anderen nennen (siehe oben). Der Stand wird danach
    noch einmal gelesen, damit der Hinweis mit dem Knopf verschwindet."""
    fall = _datei(bedienung, name)
    assert fall["rufe"][-2:] == ["backup/import", "building/get"]
    assert "image/delete" not in fall["rufe"]
    assert [e["name"] for e in fall["plan_beim_hub"]["building"]["floors"]] == ["Anderswo"]
    assert fall["plan_beim_hub"]["revision"] == 1
    assert fall["zeilen"] == [{"text": SCHON_GEZEICHNET, "knoepfe": [], "klasse": "zeile fehler"}]
    assert fall["plan_leer"] is False
    assert fall["gesendet"][-1]["nur_wenn_leer"] is True


def test_die_bestaetigung_zaehlt_den_plan_aus_der_antwort_des_hubs_nicht_den_der_datei(bedienung):
    """Der Fall: Was der Hub ablegt, kann von der Datei abweichen (er zieht Kennungen
    nach, räumt auf). Die Bestätigung nennt, was er zurückgibt - «1 Raum» - und nicht,
    was in der Datei stand (2 Räume, 3 Öffnungen)."""
    fall = _datei(bedienung, "zahlen_aus_der_antwort_des_hubs")
    assert fall["zeilen"][0]["text"] == "Grundriss eingespielt: 1 Etage, 1 Raum, 0 Öffnungen."


def test_die_mitgelieferte_oberflaeche_kennt_nur_wenn_leer_nicht_und_sendet_es_nie():
    """Der Fall: Das Feld ist eine Zugabe der Brücke. Die Oberfläche von NeonPlan
    (fremder Code, unverändert) schickt ``backup/import`` ohne - dort bleibt das
    Verhalten wie vorher: Wer unter Sicherung wiederherstellt, ersetzt den Plan."""
    for datei in sorted(NEONPLAN.rglob("*")):
        if datei.is_file() and datei.stat().st_size > 0:
            assert b"nur_wenn_leer" not in datei.read_bytes(), datei.name


@pytest.mark.parametrize(
    "name", sorted(n for n in {**KAPUTTE_GESTALT, **KAPUTTE_LISTEN, **GUTE_GESTALT})
)
def test_die_bruecke_sagt_vor_dem_senden_was_der_hub_sagen_wuerde(bedienung, name):
    """Der Fall: Raum ohne ``points``, ``points`` als Text oder als Buchstabenpaare,
    ``walls`` als Text: Der Hub nahm das an (Revision 1), danach warf das Haus
    ``….map is not a function``, der Editor lud nicht mehr, und der Hinweis mit dem
    Knopf war weg. Die Brücke prüft vor dem Senden mit denselben Plänen wie der Hub
    (``test_haus3dplan.KAPUTTE_GESTALT``) - und dem, was der Editor selbst ablegt:
    Wo der Hub abweist, weist sie ab, wo er annimmt, nimmt sie an."""
    plan = hub_plan({**KAPUTTE_GESTALT, **KAPUTTE_LISTEN, **GUTE_GESTALT}[name])
    try:
        haus3dplan.pruefen(plan)
        hub_nimmt_an = True
    except haus3dplan.PlanFehler:
        hub_nimmt_an = False
    bruecke = bedienung["gestalt"][name]
    assert bruecke["ok"] is hub_nimmt_an, (name, bruecke)
    assert hub_nimmt_an is (name in GUTE_GESTALT), name
    if not hub_nimmt_an:
        assert bruecke["satz"].startswith("Die Plandatei ist beschädigt - Etage 1"), bruecke["satz"]


@pytest.mark.parametrize(
    ("name", "satz"),
    [
        ("beschaedigt_raum_ohne_eckpunkte", "Die Plandatei ist beschädigt - Etage 1, Raum 2: Die Eckpunkte («points») fehlen oder sind keine Zahlenpaare."),
        ("beschaedigt_eckpunkte_text", "Die Plandatei ist beschädigt - Etage 1, Raum 1: Die Eckpunkte («points») fehlen oder sind keine Zahlenpaare."),
        ("beschaedigt_waende_text", "Die Plandatei ist beschädigt - Etage 1: «walls» muss eine Liste von Objekten sein."),
        ("beschaedigt_mit_bild", "Die Plandatei ist beschädigt - Etage 1, Raum 1: Die Eckpunkte («points») fehlen oder sind keine Zahlenpaare."),
        # Runde 4: Am laufenden Bild gemessen brachen Editor (Aussenfläche, Wand) und Haus samt
        # Editor (Name, Art) an diesen Plänen - der Hub nahm sie an.
        ("beschaedigt_aussenflaeche_ohne_eckpunkte", "Die Plandatei ist beschädigt - Etage 1, Aussenfläche 1: Die Eckpunkte («points») fehlen oder sind keine Zahlenpaare."),
        ("beschaedigt_wand_ohne_anfang", "Die Plandatei ist beschädigt - Etage 1, Wand 1: Anfang und Ende («a» und «b») fehlen oder sind keine Zahlenpaare."),
        ("beschaedigt_raum_ohne_namen", "Die Plandatei ist beschädigt - Etage 1, Raum 1: Der Name («name») fehlt oder ist kein Text."),
        ("beschaedigt_moebel_ohne_art", "Die Plandatei ist beschädigt - Etage 1, Möbel 1: Die Art («type») fehlt oder ist kein Text."),
    ],
)
def test_eine_beschaedigte_plandatei_geht_gar_nicht_erst_hinaus_auch_ihre_bilder_nicht(bedienung, name, satz):
    """Der Fall: Die Prüfung steht vor dem Nachsehen beim Hub - es geht keine
    einzige Anfrage hinaus (auch kein Bild), der Satz nennt Etage und Raum, und am
    Plan ändert sich nichts."""
    fall = _datei(bedienung, name)
    assert fall["rufe"] == []
    assert fall["plan_beim_hub"]["revision"] == 0
    assert fall["zeilen"][1]["text"] == f"{satz} {NICHTS_GEAENDERT}"


def test_die_groesse_wird_vor_der_beschaffenheit_geprueft(bedienung):
    """Der Fall: Die Prüfung der Zahlen und der Tiefe legt je Wert ein Paar an
    (gemessen: 30 Millionen Zahlen, 57 MB, also unter der Grenze für die Datei,
    brauchten 5,1 Sekunden und 2,9 Gigabyte), und danach erst hiess es «zu
    gross». Die billige Frage zuerst: Ein Plan über der Grenze des Hubs mit einer
    unendlichen Zahl darin heisst «zu gross», nicht «Zahl, die keine ist»."""
    fall = _datei(bedienung, "zu_gross_vor_unendlicher_zahl")
    assert fall["rufe"] == []
    satz = fall["zeilen"][1]["text"]
    assert satz.startswith("Der Plan in der Datei ist zu gross (4")
    assert "Zahl, die keine ist" not in satz


def test_kommt_der_2d_grundriss_spaet_bleibt_die_zeile_stehen_und_der_dateiknopf_behaelt_fokus_und_tipp(bedienung):
    """Der Fall: Der 2D-Grundriss kommt nach ein paar Sekunden an. Die Zeile baute sich
    dann mit dem zweiten Knopf neu auf: ``document.activeElement`` war danach ``body``
    (ein Tipp genau dann ging verloren, die Tab-Taste begann von vorn), und ein Tippen,
    dessen Druck vor und dessen Loslassen nach dem Neubau lag, öffnete keine
    Dateiauswahl (gemessen am laufenden Bild). Jetzt wird die stehende Zeile erweitert:
    Dieselbe Zeile, derselbe Dateiknopf, derselbe Fokus - der neue Knopf steht zwischen
    ihm und dem Kreuz, das im Dokument das Letzte bleibt."""
    spaet = _datei(bedienung, "fokus_beim_spaeten_grundriss")
    assert spaet["gleich_geblieben"] is True
    assert spaet["zeile_gleich"] is True
    assert spaet["zeilen_anzahl"] == 1
    assert spaet["fokus_auf_neuem"] is True
    assert spaet["fokus_text"] == DATEI_KNOPF
    assert spaet["zeilen"][0]["knoepfe"] == [DATEI_KNOPF, "2D-Grundriss als Vorlage herunterladen", "×"]
    kreuz = _datei(bedienung, "fokus_auf_dem_kreuz_beim_spaeten_grundriss")
    assert kreuz == {"kreuz_gleich": True, "fokus_auf_neuem_kreuz": True, "fokus_text": "×"}
    assert _datei(bedienung, "fokus_wird_nicht_geholt")["fokus_id"] == "woanders"
    neu = _datei(bedienung, "knoepfe_nach_dem_erweitern_der_zeile")
    assert neu["reihenfolge"] == [DATEI_KNOPF, "2D-Grundriss als Vorlage herunterladen", "×"]
    assert neu["klassen"] == "zeile stapel"
    assert neu["satz"].startswith("Einen fertigen Grundriss aus einer Datei von NeonPlan 3D spielst du hier ein.")
    assert neu["dateiknopf_ist_der_alte"] is True
    assert neu["zweiter_hat_eine_handlung"] is True
    merker = _datei(bedienung, "erweitern_gibt_neuen_knoepfen_ihren_merker")
    assert merker == {
        "reihenfolge": [DATEI_KNOPF, "Zusatz", "×"],
        "gemerkt_ist_der_neue": True,
        "zeilen_anzahl": 1,
    }


def test_die_bildkennungen_eines_plans_werden_wie_beim_hub_gesucht(bedienung):
    """Der Fall: Was ein Plan nennt, bleibt beim Aufräumen - auch ein Teil einer
    Komma-Liste und was tief im Plan steht; Zahlen und ``null`` nennen nichts."""
    assert _datei(bedienung, "rein")["plan_texte"] == ["v", "w", "x", "y", "z"]


def test_ein_satz_bekommt_genau_einen_punkt(bedienung):
    """Der Fall: Sätze des Hubs haben mal einen Punkt, mal keinen; dahinter steht
    «Am Plan hat sich nichts geändert.» Ohne Punkt hiesse es «… fehlt Am Plan»,
    mit zwei Punkten sähe es schlampig aus. Ein Ausrufezeichen und ein
    Auslassungszeichen zählen als Ende, Leerraum zählt nicht."""
    assert _datei(bedienung, "rein")["punkte"] == {
        "mit": "Fertig.",
        "ohne": "Fertig.",
        "ausruf": "Halt!",
        "auslassung": "Wie bitte…",
        "leerraum": "Fertig.",
        "leer": "",
    }


def test_die_reinen_teile_lesen_beide_dateiarten_so_streng_wie_die_oberflaeche(bedienung):
    """Der Fall: Beide Dateiformen von NeonPlan gehen. Die Komplett-Sicherung
    (``neonplan3d-backup``) braucht ihr Kennzeichen und einen Plan; ihre
    Bilder und die Zahl der weiteren Pläne werden gelesen, Packs nicht einmal
    angesehen. Die Plandatei (``neonplan3d``, auch ohne Hülle) braucht
    Fassung 1, Etagen und Einstellungen - und verliert den Hintergrund jeder
    Etage, wie in der Oberfläche."""
    rein = _datei(bedienung, "rein")
    sicherung = rein["auswerten_sicherung"]
    assert sicherung["form"] == "sicherung"
    assert sicherung["bilder"] == [["img_x", "data:image/png;base64,AAAA"]]
    assert sicherung["weitere"] == 2
    # Packs stehen nirgends im Ergebnis: Sie werden nie gelesen.
    assert "packs" not in sicherung["schluessel"]
    assert sicherung["etagen"][0]["background"]["image_id"] == "img_x"
    for name in ("auswerten_plan_in_huelle", "auswerten_nackter_plan"):
        assert rein[name]["form"] == "plan", name
        assert rein[name]["bilder"] == [], name
        assert rein[name]["etagen"] == [{"name": "EG", "background": None}], name
    assert rein["auswerten_huelle_ohne_plan"] is False
    # Etagen müssen eine Liste sein, Einstellungen eine Karte - sonst bräche die Oberfläche beim
    # Lesen. Jede Datei hier trägt einen Raum (oder hat gar keine Etagen): Es soll an der Form
    # liegen und nicht daran, dass nichts drinsteht.
    assert set(rein["auswerten_nicht"]) == {
        "ohne_einstellungen",
        "einstellungen_keine_karte",
        "ohne_etagen",
        "etagen_keine_liste",
        "huelle_ohne_etagen",
        "huelle_ohne_einstellungen",
    }
    for name, ergebnis in rein["auswerten_nicht"].items():
        assert ergebnis == {"ok": False, "satz": "Das ist keine Plandatei von NeonPlan 3D."}, name


def test_die_reinen_teile_halten_die_bildgrenzen_des_hubs_ein_und_zaehlen_richtig(bedienung):
    """Der Fall: Der Hub nimmt höchstens 200 Bilder und 64 MB zusammen
    (``MAX_BILDER``, ``MAX_BILDER_GESAMT_ZEICHEN``); was darüber liegt, geht
    nicht hinaus und wird mit Grund genannt. Die Bestätigung zählt richtig
    (eine Etage, nicht «1 Etagen») und lässt Bildzahlen weg, die es nicht gibt."""
    rein = _datei(bedienung, "rein")
    assert rein["bilder_zu_viele"] == {"gesendet": 200, "weg": ["Der Hub nimmt höchstens 200 Bilder an."]}
    assert rein["bilder_zu_viel_zusammen"] == {
        "gesendet": 8,
        "weg": ["Alle Bilder zusammen dürfen 64 MB nicht übersteigen."],
    }
    assert rein["bilder_leer"] == ["Das Bild in der Datei ist leer oder unlesbar."] * 2
    assert rein["satz_einzahl"] == "Grundriss eingespielt: 1 Etage, 1 Raum, 1 Öffnung."
    assert rein["satz_mehrzahl"] == "Grundriss eingespielt: 2 Etagen, 20 Räume, 0 Öffnungen, 2 Bilder."
    assert rein["satz_mit_rest"] == (
        "Grundriss eingespielt: 1 Etage, 2 Räume, 3 Öffnungen, 1 Bild. "
        "2 Bilder wurden nicht abgelegt: Das Bild ist zu gross. Noch ein Satz."
    )
    # Ein Plan, der nicht ganz stimmt (der Hub prüft ihn danach), bringt die Zählung nicht zu Fall.
    assert rein["zahlen_kaputt"] == {"etagen": 2, "raeume": 2, "oeffnungen": 1}


def test_die_grenzen_der_bruecke_sind_die_des_hubs_und_jede_anfrage_passt_unter_die_des_hubs(bedienung):
    """Der Fall: Die Brücke nennt VOR dem Senden, was der Hub ablehnt. Das
    stimmt nur, solange ihre Zahlen die des Hubs sind - hier stehen sie
    nebeneinander. Und auch der schlimmste Plan (vier Millionen Zeichen zu
    drei Bytes) und das grösste Bild passen in eine Anfrage, die der Hub noch
    annimmt (``MAX_RUF``): Sonst wiese er sie als «zu gross» ab, und die
    Brücke hätte sie durchgewinkt."""
    from homepilot.api.routes.haus3d import MAX_RUF
    from homepilot.core import haus3dplan

    grenzen = _datei(bedienung, "rein")["grenzen"]
    assert grenzen["plan"] == haus3dplan.MAX_PLAN_ZEICHEN
    assert grenzen["bild"] == haus3dplan.MAX_BILD_ZEICHEN
    assert grenzen["bilder"] == haus3dplan.MAX_BILDER
    assert grenzen["bilder_gesamt"] == haus3dplan.MAX_BILDER_GESAMT_ZEICHEN
    assert grenzen["tiefe"] == haus3dplan.MAX_TIEFE
    # Die Datei: der grösste Plan plus alle Bilder, mit Luft für die Hülle der Sicherung.
    assert grenzen["datei"] >= haus3dplan.MAX_PLAN_ZEICHEN + haus3dplan.MAX_BILDER_GESAMT_ZEICHEN
    umschlag = 1024
    assert haus3dplan.MAX_PLAN_ZEICHEN * 3 + umschlag <= MAX_RUF
    assert haus3dplan.MAX_BILD_ZEICHEN + umschlag <= MAX_RUF
    # Genau an der Grenze geht der Plan durch; ein Zeichen mehr, und der Satz steht da.
    assert grenzen["plan_satz_genau"] is None
    assert grenzen["plan_satz_ueber"] is not None
    assert grenzen["datei_satz_genau"] is None
    assert grenzen["datei_satz_ueber"].startswith("Die Datei ist zu gross (")


def test_die_dateiarten_und_kennzeichen_der_bruecke_sind_die_des_mitgelieferten_editors():
    """Der Fall: Die Brücke erkennt eine Sicherung am ``format``, und die
    Dateiauswahl bietet dieselben Endungen an wie die des Editors. Beides
    kommt aus dem fremden Bündel: Wer es auffrischt und ein Kennzeichen oder
    die Endungen ändert, wird hier rot - bevor jemand eine Datei wählt, die
    die Brücke nicht mehr erkennt."""
    editor = (NEONPLAN / "neonplan3d-editor.js").read_text(encoding="utf-8", errors="replace")
    assert "neonplan3d-backup" in editor
    assert '"neonplan3d"' in editor
    assert 'accept="application/json,.json"' in editor
    assert "const FORMAT_SICHERUNG = 'neonplan3d-backup';" in BRUECKE
    assert "const FORMAT_PLAN = 'neonplan3d';" in BRUECKE
    assert "const DATEI_ENDUNGEN = '.json,application/json';" in BRUECKE


def test_eine_kurze_meldung_steht_so_lange_wie_man_zum_lesen_braucht(bedienung):
    """Der Fall: Jede Meldung stand fünf (Fehler: acht) Sekunden. Die Sätze
    zum Einspielen sind lang («Inzwischen ist im Haus etwas gezeichnet - ...»,
    zwei Sätze); wer sie in der Hälfte der Zeit lesen sollte, las sie nicht.
    Kurze Sätze bleiben, wie sie waren; lange stehen länger, höchstens zwanzig
    Sekunden - und ein Tipp schliesst sie weiter."""
    dauer = _datei(bedienung, "rein")["dauer"]
    assert dauer == {"hinweis_kurz": 5000, "fehler_kurz": 8000, "lang": 15000, "sehr_lang": 20000}
    # Im Gebrauch: Der Satz «schon gezeichnet» hält länger als die acht Sekunden eines kurzen Fehlers.
    wecker = _datei(bedienung, "beim_tipp_schon_gezeichnet")["wecker"]
    assert wecker == [2000 + 65 * len(SCHON_GEZEICHNET)]
    assert wecker[0] > 8000


def test_am_finger_sind_alle_knoepfe_der_zeilen_44_punkte_hoch_und_der_satz_steht_ueber_ihnen():
    """Der Fall: Auf dem iPad und am Wandpanel sind 34 Punkte hohe Knöpfe
    schwer zu treffen - der Dateiknopf ist die erste Handlung unter dem
    leeren Haus. Am groben Zeiger (``pointer: coarse``) sind es 44 Punkte,
    in jeder Zeile gleich (auch das Kreuz), und eine Zeile mit Knöpfen
    bricht um, sodass der Satz auf dem Telefon nicht zu einem Streifen wird
    (gemessen: 31 Punkte Breite bei 390 Punkten Fensterbreite)."""
    grob = re.search(r"@media \(pointer: coarse\) \{(.*?)\n\}", STIL, re.DOTALL)
    assert grob, "keine Regel für den groben Zeiger"
    assert re.search(r"\.zeile \.knopf \{\s*min-height: 44px;", grob.group(1))
    assert re.search(r"\.zeile \.zu \{\s*min-width: 44px;\s*min-height: 44px;", grob.group(1))
    assert re.search(r"\.zeile\.stapel \{\s*flex-wrap: wrap;", STIL)
    assert re.search(r"\.zeile\.stapel span \{\s*flex: 1 1 100%;", STIL)


def _ohne_medienregeln(stil: str) -> str:
    """Der Stil ohne seine ``@media``-Blöcke - nur, was in jedem Fenster gilt."""
    return re.sub(r"@media [^{]*\{.*?\n\}", "", stil, flags=re.DOTALL)


def test_das_kreuz_steht_in_jeder_breite_oben_rechts_statt_in_einer_eigenen_reihe():
    """Der Fall: Mit dem Dateiknopf (233 Punkte) und dem 2D-Grundriss (277
    Punkte) füllen die Knöpfe schon die 560 Punkte der Zeile. Das Kreuz stand
    nur unter 481 Punkten Breite oben rechts; darüber (iPad quer, Wandpanel)
    stand es allein in einer dritten Reihe - 193 statt 140 Punkte Höhe, und die
    Zeile deckte mehr vom leeren Haus. Es geht in jeder Breite in die obere
    rechte Ecke; der Satz lässt ihm Platz, aber nur neben den ersten Zeilen (ein
    Rand für den ganzen Satz machte ihn länger). Im Dokument steht es weiter
    hinter den Knöpfen: Die Tab-Taste geht, wie sie ging."""
    immer = _ohne_medienregeln(STIL)
    assert re.search(r"\.zeile\.stapel \{\s*flex-wrap: wrap;\s*position: relative;", immer)
    assert re.search(
        r"\.zeile\.stapel \.zu \{\s*position: absolute;\s*top: 4px;\s*right: 4px;\s*margin-left: 0;", immer
    )
    assert re.search(r"\.zeile\.stapel span::before \{\s*content: '';\s*float: right;\s*width: 34px;", immer)
    # Das alte «ans Ende der Reihe schieben» ist weg: Es liess das Kreuz in eine eigene Reihe fallen.
    assert not re.search(r"\.zeile\.stapel \.zu \{[^}]*margin-left: auto", STIL)


def test_in_einem_niedrigen_fenster_steht_die_zeile_in_einer_reihe_und_deckt_editor_oeffnen_nicht_zu():
    """Der Fall: Ein Telefon quer (844 x 390) und ein 7-Zoll-Wandpanel (800 x
    480) sind nur 390 und 480 Punkte hoch. Die Zeile stand dort als Stapel aus
    Satz und zwei Knöpfen 193 Punkte hoch und deckte «Editor öffnen» zu, den
    Knopf von NeonPlan mitten im leeren Haus (gemessen: 50 Prozent ohne, 100
    Prozent mit 2D-Grundriss). Ab 640 Punkten Breite stehen Satz und Knöpfe
    unter 520 Punkten Höhe in einer Reihe (70 und 89 Punkte hoch, gemessen: keine
    Überdeckung), die Aufschrift der Knöpfe bricht um, und das Kreuz behält seine
    Ecke."""
    breit = re.search(r"@media \(max-height: 520px\) and \(min-width: 640px\) \{(.*?)\n\}", STIL, re.DOTALL)
    assert breit, "keine Regel für das niedrige, breite Fenster"
    regeln = breit.group(1)
    assert re.search(r"\.zeile\.stapel \{\s*flex-wrap: nowrap;", regeln)
    assert re.search(r"\.zeile\.stapel span \{\s*flex: 1 1 0;", regeln)
    # Der Rand für das Kreuz hängt dann am Rand der Zeile, nicht mehr am Satz.
    assert re.search(r"\.zeile\.stapel span::before \{\s*display: none;", regeln)
    assert re.search(r"padding: 8px 52px 8px 12px;", regeln)
    assert re.search(r"\.zeile\.stapel \.knopf \{[^}]*white-space: normal;", regeln)
    niedrig = re.search(r"@media \(max-height: 520px\) \{(.*?)\n\}", STIL, re.DOTALL)
    assert niedrig, "keine Regel für das niedrige Fenster"
    assert re.search(r"#meldungen \{\s*bottom: max\(8px,", niedrig.group(1))


def test_die_reihe_gilt_nicht_in_einem_schmalen_fenster_dort_wurde_der_satz_zur_saeule():
    """Der Fall: Die erste Fassung der Reihe galt in jedem Fenster unter 520
    Punkten Höhe. Ohne Umbruch blieb dem Satz neben zwei Knöpfen unter etwa 560
    Punkten Breite keine Breite mehr: bei 440 mal 500 Punkten war die Zeile 981,
    bei 412 mal 360 und 360 mal 300 Punkten 2873 Punkte hoch, das Kreuz lag
    ausserhalb des Bildschirms (mit 2D-Grundriss). ``nowrap`` steht darum nur in
    der Regel, die zugleich eine Mindestbreite verlangt - in der für jedes niedrige
    Fenster nicht. Dort teilen sich die Knöpfe die Reihe unter dem Satz (gemessen:
    568 mal 320 Punkte 137 statt 185, 412 mal 360 Punkte 171, alles auf dem Bildschirm)."""
    niedrig = re.search(r"@media \(max-height: 520px\) \{(.*?)\n\}", STIL, re.DOTALL)
    assert niedrig
    assert "nowrap" not in niedrig.group(1)
    assert "flex-wrap" not in niedrig.group(1)
    assert re.search(r"\.zeile\.stapel \.knopf \{[^}]*flex: 1 1 140px;", niedrig.group(1))
    # Jede Regel mit ``nowrap`` an der Zeile hängt an einer Mindestbreite.
    for block in re.finditer(r"@media ([^{]*)\{(.*?)\n\}", STIL, re.DOTALL):
        if "nowrap" in block.group(2) and "stapel" in block.group(2):
            assert "min-width" in block.group(1), block.group(1)


def test_ein_gescheitertes_speichern_endet_im_band_nicht_mit_zwei_punkten(bedienung):
    """Der Fall: Die Oberfläche packt den Grund in ihren eigenen Satz
    «Speichern fehlgeschlagen: {error}. Deine Änderungen bleiben …». Endet
    der Grund schon auf einen Punkt (unsere Absagen tun es), stehen dort
    zwei. Die Brücke nimmt ihn beim Speichern weg - nur dort, nur den
    einen am Ende, und nicht bei «stale_plan» (den behandelt die
    Oberfläche selbst und zeigt ihn nicht)."""
    buendel = (NEONPLAN / "neonplan3d.js").read_text(encoding="utf-8", errors="replace")
    assert "Speichern fehlgeschlagen: {error}. Deine" in buendel
    speichern = bedienung["speichern"]
    for fall in ("netz_weg", "kaputt", "platte", "zu_gross", "ohne_punkt"):
        assert not speichern[fall]["fehler"]["message"].endswith("."), fall
    assert speichern["netz_weg"]["fehler"] == {
        "code": "not_connected",
        "message": "Hub nicht erreichbar",
    }
    # Der Code bleibt, wie er war - die Oberfläche entscheidet danach.
    assert speichern["veraltet"]["fehler"] == {
        "code": "stale_plan",
        "message": "Inzwischen anders gespeichert.",
    }
    # Andere Befehle gehen unverändert durch: Ihr Satz steht nirgends in einem Satz.
    assert speichern["anderer_befehl_netz_weg"]["fehler"]["message"] == "Hub nicht erreichbar."
    assert speichern["anderer_befehl_abgelehnt"]["fehler"]["message"] == "Das ging nicht."
    # Nur ein einzelner Punkt am Ende fällt weg; Auslassungspunkte und ein
    # nackter Punkt bleiben stehen.
    assert bedienung["schlusspunkt"] == {
        "Hub nicht erreichbar.": "Hub nicht erreichbar",
        "Hub nicht erreichbar. ": "Hub nicht erreichbar",
        "Ohne Punkt": "Ohne Punkt",
        "Wird fortgesetzt...": "Wird fortgesetzt...",
        "Wie bitte…": "Wie bitte…",
        "": "",
        ".": ".",
    }


def test_ein_zweiter_link_im_selben_reiter_wird_getilgt_und_gilt(bedienung):
    """Der Fall: Der Reiter ist schon im 3D-Haus, jemand öffnet denselben
    Link mit einem anderen ``#zugang=`` (Hash-Wechsel, die Seite lädt nicht
    neu). Vorher blieb der Zugang in der Adresszeile stehen und galt nicht:
    Die Seite lief als die vorige Person weiter. Jetzt wird das Fragment
    getilgt, sein Code beim Hub gegen das Token getauscht, das Token gemerkt
    und die Seite neu geladen - und nur bei einem Code, der gegolten hat,
    sonst bliebe sie in einer Schleife."""
    wechsel = bedienung["hashchange"]
    for fall in ("zweiter_link", "erster_link_im_leeren_reiter"):
        w = wechsel[fall]
        assert w["horcher"] == 1, fall
        assert w["getilgt"] == ["/haus3d/"], fall
        assert w["hash"] == "", fall
        assert w["sitzung"] == {"homepilot.haus3d.zugang": '{"token":"neues-token"}'}, fall
        assert w["neu_geladen"] == 1, fall
        # Eine Anfrage, der Code im Körper - und kein Zugang im Kopf, auch nicht
        # der der Person, die vorher im Reiter war.
        assert w["gefragt"] == [
            {"ziel": "einloesen", "inhalt": {"code": "code-neu"}, "kopf": {"Content-Type": "application/json"}}
        ], fall
    # Ein kaputter Link verschwindet aus der Adresse - und ändert nichts.
    kaputt = wechsel["kaputt"]
    assert kaputt["getilgt"] == ["/haus3d/"]
    assert kaputt["hash"] == ""
    assert kaputt["sitzung"] == {"homepilot.haus3d.zugang": '{"token":"altes-token"}'}
    assert kaputt["neu_geladen"] == 0
    assert kaputt["gefragt"] == []
    # Ein Fragment ohne unsere Marke gehört jemand anderem: unberührt.
    fremd = wechsel["ohne_marke"]
    assert fremd["getilgt"] == []
    assert fremd["hash"] == "#irgendwas"
    assert fremd["neu_geladen"] == 0
    # Im Rahmen der App gilt nie ein Link: getilgt, nichts gefragt, nicht gemerkt, nicht neu geladen.
    rahmen = wechsel["im_rahmen"]
    assert rahmen["getilgt"] == ["/haus3d/"]
    assert rahmen["sitzung"] == {}
    assert rahmen["neu_geladen"] == 0
    assert rahmen["gefragt"] == []


def test_ein_toter_oder_unbeantworteter_code_im_offenen_reiter_aendert_nichts(bedienung):
    """Der Fall: Jemand holt den Eintrag mit dem Code aus dem Verlauf des
    Browsers in den offenen Reiter. Der Code ist eingelöst (der Hub sagt 404);
    der Reiter bleibt, wer er war, und lädt nicht neu - sonst stünde dort
    nach dem Neuladen eine Tafel «Öffne das 3D-Haus aus HomePilot.», und wer
    gerade zeichnet, verlöre den Entwurf. Dasselbe gilt für einen Hub, der
    nicht antwortet oder Unsinn schickt: Der Code ist dann vielleicht noch
    gut, aber nichts spricht dafür, die Seite neu zu laden."""
    wechsel = bedienung["hashchange"]
    for fall in ("toter_code", "hub_weg", "hub_kaputt", "antwort_ohne_token"):
        w = wechsel[fall]
        assert w["getilgt"] == ["/haus3d/"], fall
        assert w["hash"] == "", fall
        assert w["sitzung"] == {"homepilot.haus3d.zugang": '{"token":"altes-token"}'}, fall
        assert w["neu_geladen"] == 0, fall
        assert [f["ziel"] for f in w["gefragt"]] == ["einloesen"], fall


def test_ein_token_im_fragment_wird_getilgt_aber_nie_gefragt_oder_gemerkt(bedienung):
    """Der alte Weg (eine App, die das Token ins Fragment schreibt): Die
    Brücke tilgt es aus der Adresszeile, nimmt es aber nicht als Zugang -
    weder im offenen Reiter noch beim Start."""
    w = bedienung["hashchange"]["nur_token"]
    assert w["getilgt"] == ["/haus3d/"]
    assert w["gefragt"] == []
    assert w["sitzung"] == {"homepilot.haus3d.zugang": '{"token":"altes-token"}'}
    assert w["neu_geladen"] == 0
    start = bedienung["einloesen"]["token_im_fragment"]
    assert start["getilgt"] == ["/haus3d/"]
    assert start["sitzung"] == {}
    # Es gilt, was ohne Link gälte - hier nichts: Die Seite fragt ohne Token,
    # und der Hub sagt Nein (401) - die Tafel steht.
    assert [(f["ziel"], f["kopf"]) for f in start["gefragt"]] == [("stand", {})]
    assert "Öffne das 3D-Haus aus HomePilot." in start["tafel"]
    assert "livias-token" not in json.dumps(start)


def test_beim_start_wird_der_code_eingeloest_und_erst_das_token_im_reiter_gemerkt(bedienung):
    """Der Fall: Die App öffnet die Seite mit ``#zugang=`` und einem Code.
    Die Brücke tauscht ihn über eine relative Adresse gegen das Token - die
    Anfrage trägt keinen Zugang im Kopf und den Code im Körper, nie in der
    Adresse -, merkt das Token im Reiter (nur dort) und fragt dann mit
    diesem Token nach dem Stand. Der Code steht danach nirgends mehr."""
    gut = bedienung["einloesen"]["gut"]
    assert [f["ziel"] for f in gut["gefragt"]] == ["einloesen", "stand"]
    einloesen, stand = gut["gefragt"]
    assert einloesen["methode"] == "POST"
    assert einloesen["adresse"] == "http://hub.test:8080/api/haus3d/einloesen"
    assert einloesen["inhalt"] == {"code": "einmal-code"}
    assert einloesen["kopf"] == {"Content-Type": "application/json"}
    assert "einmal-code" not in einloesen["adresse"]
    assert stand["kopf"] == {"Authorization": "Bearer livias-token"}
    assert "einmal-code" not in stand["adresse"]
    assert gut["sitzung"] == {"homepilot.haus3d.zugang": '{"token":"livias-token"}'}
    assert gut["getilgt"] == ["/haus3d/"]
    # Auf der Tafel stand nichts von «Öffne das 3D-Haus» oder «nicht erreichbar».
    assert all("HomePilot" not in satz and "Versuch" not in satz for satz in gut["tafel"][:-1])
    # Neuladen im selben Reiter: kein zweites Einlösen, das Token liegt im Reiter.
    neu = bedienung["einloesen"]["neuladen"]
    assert [f["ziel"] for f in neu["gefragt"]] == ["stand"]
    assert neu["gefragt"][0]["kopf"] == {"Authorization": "Bearer livias-token"}


def test_ein_toter_code_beim_start_ist_kein_fehlversuch_und_zeigt_nur_die_tafel(bedienung):
    """Der Fall: Der Eintrag aus dem Verlauf, in einem neuen Reiter geöffnet.
    Der Hub kennt den Code nicht mehr. Die Brücke fragt danach den Hub nichts
    mehr: ein Stand ohne Token wäre ein 401 und ginge als Fehlversuch an die
    Bremse - ein paar solche Einträge nacheinander sperrten das Gerät aus.
    Die Tafel «Öffne das 3D-Haus aus HomePilot.» genügt."""
    tot = bedienung["einloesen"]["tot"]
    assert [f["ziel"] for f in tot["gefragt"]] == ["einloesen"]
    assert tot["tafel"][0] == "Öffne das 3D-Haus aus HomePilot."
    assert tot["sitzung"] == {}
    assert tot["wecker"] == []
    assert tot["getilgt"] == ["/haus3d/"]


def test_ein_toter_code_beim_start_laesst_gelten_was_der_reiter_oder_die_web_fassung_hat(bedienung):
    """Gilt noch ein im Reiter gemerkter Zugang (ein kopierter Reiter) oder
    ist die Web-Fassung der App auf diesem Hub angemeldet, stört ein toter
    Code nicht: Es geht weiter wie ohne Link."""
    for fall, sitzung in (
        ("tot_mit_merker", {"homepilot.haus3d.zugang": '{"token":"livias-token"}'}),
        ("tot_mit_app", {}),
    ):
        w = bedienung["einloesen"][fall]
        assert [f["ziel"] for f in w["gefragt"]] == ["einloesen", "stand"], fall
        assert w["gefragt"][1]["kopf"] == {"Authorization": "Bearer livias-token"}, fall
        assert w["sitzung"] == sitzung, fall
        assert "Öffne das 3D-Haus aus HomePilot." not in w["tafel"], fall


def test_ist_der_hub_beim_einloesen_nicht_da_bleibt_der_code_fuer_den_naechsten_versuch(bedienung):
    """Der Fall: Das WLAN ist in genau dem Augenblick weg. Der Code steht
    nicht mehr in der Adresse (getilgt), aber noch im Speicher der Seite: Der
    nächste Versuch löst ihn ein - ``verbinden`` ist derselbe Weg, den auch
    die Pause und der Knopf «Jetzt versuchen» nehmen. Ein Fehler des Hubs oder
    eine Antwort ohne Token ist dasselbe wie «nicht erreichbar»."""
    netz = bedienung["einloesen"]["netz"]
    assert "Der nächste Versuch läuft von selbst." in netz["vorher"]["tafel"]
    assert netz["vorher"]["wecker"] == [1000]
    assert netz["vorher"]["sitzung"] == {}
    assert [f["ziel"] for f in netz["nachher"]["gefragt"]] == ["einloesen", "einloesen", "stand"]
    assert [f["inhalt"] for f in netz["nachher"]["gefragt"][:2]] == [{"code": "einmal-code"}] * 2
    assert netz["nachher"]["sitzung"] == {"homepilot.haus3d.zugang": '{"token":"livias-token"}'}
    for fall in ("fehler_500", "ohne_token"):
        w = bedienung["einloesen"][fall]
        assert "Der nächste Versuch läuft von selbst." in w["tafel"], fall
        assert [f["ziel"] for f in w["gefragt"]] == ["einloesen"], fall
        assert w["sitzung"] == {}, fall
        assert w["wecker"] == [1000], fall


def test_ein_leeres_token_aus_dem_einloesen_wird_nicht_gemerkt_und_der_stand_geht_ohne_zugang(bedienung):
    """Ein Hub ohne Benutzer lässt jeden herein: Der Code taugt, das Token
    darin ist leer. Im Speicher des Reiters bliebe damit ein Eintrag, der
    nichts trägt - und der Stand geht ohne Zugang im Kopf."""
    leer = bedienung["einloesen"]["token_leer"]
    assert [f["ziel"] for f in leer["gefragt"]] == ["einloesen", "stand"]
    assert leer["gefragt"][1]["kopf"] == {}
    assert leer["sitzung"] == {}
    assert all("HomePilot" not in satz and "Versuch" not in satz for satz in leer["tafel"][:-1])


def test_ein_zweiter_verbindungsversuch_waehrend_der_erste_noch_einloest_fragt_den_hub_nicht_noch_einmal(
    bedienung,
):
    """Der Fall: Der Hub antwortet auf das Einlösen langsam (ein WLAN, das
    stockt). Wer in der Zeit «Jetzt versuchen» antippt oder das Tablet
    aufweckt, startet ein zweites ``verbinden`` mit demselben Code. Der gilt
    nur einmal: Der zweite Anruf bekam 404, die Brücke zeigte «Öffne das
    3D-Haus aus HomePilot.» - und das Token, das der Hub dem ersten Anruf
    längst herausgegeben hatte, warf der abgelöste Lauf weg. Jetzt geht für
    einen Code genau ein Anruf hinaus, und alle Läufe warten auf seine Antwort;
    der neueste setzt damit fort."""
    lauf = bedienung["einloesen"]["ueberlappung"]
    # Drei Läufe, auch kurz vor der Antwort: ein Anruf, noch kein Stand, keine Tafel.
    assert [f["ziel"] for f in lauf["waehrend"]["gefragt"]] == ["einloesen"]
    assert lauf["waehrend"]["sitzung"] == {}
    assert "Öffne das 3D-Haus aus HomePilot." not in lauf["waehrend"]["tafel"]
    # Danach geht es mit dem Token weiter, als wäre nichts gewesen.
    nachher = lauf["nachher"]
    assert [f["ziel"] for f in nachher["gefragt"]] == ["einloesen", "stand"]
    assert nachher["gefragt"][0]["inhalt"] == {"code": "einmal-code"}
    assert nachher["gefragt"][1]["kopf"] == {"Authorization": "Bearer livias-token"}
    assert nachher["sitzung"] == {"homepilot.haus3d.zugang": '{"token":"livias-token"}'}
    assert "Öffne das 3D-Haus aus HomePilot." not in nachher["tafel"]
    assert "Anmeldung abgelaufen" not in nachher["tafel"]


def test_ein_token_das_der_hub_herausgegeben_hat_geht_nicht_verloren_wenn_der_lauf_inzwischen_abgeloest_wurde(
    bedienung,
):
    """Der Fall: Der Browser legt die Seite in seinen Zwischenspeicher
    (``pagehide`` mit ``persisted``), während der Hub den Code einlöst. Der
    Hub hat das Token herausgegeben, der Lauf ist aber abgelöst - und warf es
    weg. Kehrt die Seite zurück (``pageshow``) und verbindet neu, steht der
    Code noch im Speicher, der Hub sagt 404, und das Haus bleibt zu, obwohl
    alles in Ordnung war. Ein Token, das der Hub herausgegeben hat, wird
    gemerkt, auch wenn kein Lauf mehr darauf wartet."""
    lauf = bedienung["einloesen"]["laufwechsel"]
    # Der abgelöste Lauf macht nichts weiter (kein Stand, keine Tafel) - aber das Token ist gesichert.
    assert [f["ziel"] for f in lauf["abgeloest"]["gefragt"]] == ["einloesen"]
    assert lauf["abgeloest"]["sitzung"] == {"homepilot.haus3d.zugang": '{"token":"livias-token"}'}
    assert "Öffne das 3D-Haus aus HomePilot." not in lauf["abgeloest"]["tafel"]
    # Das nächste Verbinden löst nichts mehr ein, sondern fragt mit dem Token nach dem Stand.
    nachher = lauf["nachher"]
    assert [f["ziel"] for f in nachher["gefragt"]] == ["einloesen", "stand"]
    assert nachher["gefragt"][1]["kopf"] == {"Authorization": "Bearer livias-token"}
    assert "Öffne das 3D-Haus aus HomePilot." not in nachher["tafel"]


def test_derselbe_link_noch_einmal_im_offenen_reiter_loest_einen_laufenden_code_nicht_zweimal_ein(
    bedienung,
):
    """Der Fall: Der Code aus dem Link wird gerade eingelöst, und derselbe Link
    wird noch einmal in die Adresszeile eingefügt. Beide Wege (der Start und
    der Hashwechsel) fragen den Hub nach demselben Code - der zweite Anruf
    bekäme 404 und der erste hinge als Verlierer da. Es geht ein einziger
    Anruf hinaus."""
    lauf = bedienung["einloesen"]["derselbe_link_nochmal"]
    assert [f["ziel"] for f in lauf["gefragt"]] == ["einloesen", "stand"]
    assert lauf["gefragt"][1]["kopf"] == {"Authorization": "Bearer livias-token"}
    assert lauf["sitzung"] == {"homepilot.haus3d.zugang": '{"token":"livias-token"}'}
    assert "Öffne das 3D-Haus aus HomePilot." not in lauf["tafel"]


def test_ein_anderer_link_waehrend_ein_code_noch_eingeloest_wird_fragt_fuer_seinen_eigenen_code(
    bedienung,
):
    """Der Fall: Der Reiter löst den Code des ersten Links noch ein, da kommt
    ein zweiter Link mit einem anderen Code - ein anderer Mensch, der sich hier
    anmeldet. Geteilt wird nur der Anruf für denselben Code. Der zweite fragt
    für seinen eigenen und bekommt dessen Token; mit dem Anruf des ersten
    geteilt, bekäme er das Token der ersten Person, und das Haus liefe mit
    ihren Rechten."""
    lauf = bedienung["einloesen"]["anderer_link"]
    assert [(f["ziel"], f["inhalt"]) for f in lauf["gefragt"]] == [
        ("einloesen", {"code": "einmal-code"}),
        ("einloesen", {"code": "anderer-code"}),
    ]
    assert lauf["sitzung"] == {"homepilot.haus3d.zugang": '{"token":"stefans-token"}'}
    assert lauf["neu_geladen"] == 1


def test_eine_gebremste_adresse_loest_beim_start_nichts_ein_und_nennt_ihre_frist(bedienung):
    gebremst = bedienung["einloesen"]["gebremst"]
    # Nicht «der erste Satz»: In der Probe scheitert das Bündel immer und schreibt
    # seine eigene Tafel - ob vor oder nach dem Satz der Bremse, hängt nur davon ab,
    # wie viele Takte die Antwort des Hubs braucht, nicht vom Verhalten der Brücke.
    assert any("Der Hub nimmt von diesem Gerät gerade nichts an." in satz for satz in gebremst["tafel"])
    assert [f["ziel"] for f in gebremst["gefragt"]] == ["einloesen"]
    assert gebremst["sitzung"] == {}
    # Von selbst weiter, wenn die Frist um ist (60 s + 1 s Luft).
    assert gebremst["wecker"] == [61000]


def test_die_frist_einer_anfrage_gilt_bis_der_koerper_gelesen_ist(bedienung):
    """Der Fall: Der Hub schickt die Kopfzeilen und dann nichts mehr. Die
    Frist (``AbortController``) endete mit den Kopfzeilen - der Körper blieb
    ohne Uhr, ``await`` hing für immer: der Plan lud nicht, ein Schalter
    drehte ohne Ende, die Verbindung kam nie wieder. Jetzt läuft die Uhr, bis
    der Körper da ist; läuft sie ab, gilt das wie jede andere Absage."""
    frist = bedienung["frist"]
    # Der Wecker steht noch, wenn der Körper aussteht - und sein Ablauf löst es.
    for ort in ("ruf", "dienst", "verbinden", "grundriss"):
        assert frist[ort]["noch_gestellt"] == 1, ort
        assert frist[ort]["ergebnis"] != "haengt", ort
    assert frist["ruf"]["ergebnis"] == {
        "gut": False,
        "fehler": {"code": "not_connected", "message": "Hub nicht erreichbar."},
    }
    assert frist["dienst"]["zeilen"] == ["Hub nicht erreichbar - nichts geschaltet."]
    assert frist["verbinden"]["tafel"] == "Hub nicht erreichbar"
    assert frist["verbinden"]["naechster_versuch"] is True
    assert frist["grundriss"]["bild"] is False
    # Gegenprobe: Kommt alles an, bleibt kein Wecker stehen - er bräche sonst
    # später eine fremde Anfrage ab.
    assert frist["gegenprobe"]["ruf"] == {"gut": True, "wert": {"x": 1}}
    assert frist["gegenprobe"]["stehen_geblieben"] == 0


def test_die_rueckfrage_traegt_ihre_frage_als_namen_und_gibt_den_fokus_zurueck(bedienung):
    """Der Fall: Die Rückfrage vor einem Verweis nach aussen war ein Kasten
    ohne Namen - ein Screenreader las nur «Öffnen, Abbrechen». Und der
    Fokus lief in das Haus dahinter (``Tab`` nahm ihr den Knopf), nach dem
    Schliessen stand er im Nichts. Jetzt: ``role=dialog``, ``aria-modal``,
    die Frage als Name, die Adresse als Beschreibung; das Haus ist solange
    ``inert``; der Fokus geht auf «Abbrechen» (der sichere Knopf) und nach
    dem Schliessen dorthin zurück, wo er war."""
    offen = bedienung["frage_offen"]
    assert offen["rolle"] == "dialog"
    assert offen["modal"] == "true"
    assert offen["name"] == ["Dieser Verweis führt zu github.com, ausserhalb des Hauses. Öffnen?"]
    assert offen["beschreibung"] == ["https://github.com/Mastershort/neonplan3d/issues/new/choose"]
    assert offen["haus_gesperrt"] is True
    assert offen["meldungen_gesperrt"] is True
    assert offen["fokus"] == "Abbrechen"
    zu = bedienung["frage_zu"]
    assert zu["weg"] is True
    assert zu["haus_gesperrt"] is False
    assert zu["meldungen_gesperrt"] is False
    assert zu["fokus_wieder_im_haus"] is True
    # Escape schliesst - und geht nicht weiter an die Oberfläche dahinter,
    # sonst schlösse es mit dem Dialog auch deren Blatt.
    assert zu["escape_angehalten"] == 1


def test_in_der_rueckfrage_bleibt_die_tab_taste_im_dialog_und_eine_zweite_ersetzt_die_erste(
    bedienung,
):
    """Zweiter Teil desselben Falls: Die Tab-Taste läuft zwischen «Abbrechen»
    und «Öffnen» im Kreis, statt hinter den Dialog zu springen. Und zwei
    Rückfragen übereinander gibt es nicht - die zweite ersetzt die erste, das
    Haus bleibt gesperrt (nicht doppelt gezählt und beim Schliessen frei)."""
    tab = bedienung["frage_tab"]
    assert tab["von_oeffnen_vor"] == {"fokus": "Abbrechen", "verhindert": 1, "angehalten": 0}
    assert tab["von_abbrechen_zurueck"] == {"fokus": "Öffnen", "verhindert": 1, "angehalten": 0}
    # Von «Abbrechen» vor zu «Öffnen» ist der Lauf des Browsers selbst.
    assert tab["von_abbrechen_vor"]["verhindert"] == 0
    assert bedienung["frage_ersetzt"] == {"offen": True, "haus_gesperrt": True}


def test_die_rueckfrage_ueber_der_tafel_gibt_die_tafel_und_das_haus_in_der_richtigen_reihenfolge_frei(
    bedienung,
):
    """Die Rückfrage kann über einer Tafel aufgehen (etwa bei einer Pause).
    Dann ist die Tafel mit gesperrt - und kommt nach dem Schliessen der
    Frage wieder dran; das Haus bleibt gesperrt, solange die Tafel steht.
    Verschwindet die Tafel hinter der offenen Frage, wird erst mit der Frage
    alles frei."""
    assert bedienung["frage_ueber_tafel"] == {"tafel_gesperrt": True, "haus_gesperrt": True}
    assert bedienung["frage_ueber_tafel_zu"] == {"tafel_gesperrt": False, "haus_gesperrt": True}
    assert bedienung["frage_ueber_tafel_weg"] == {"haus_gesperrt": False, "meldungen_gesperrt": False}


def test_schliesst_man_die_rueckfrage_ueber_einer_stehenden_tafel_bekommt_die_tafel_den_fokus(
    bedienung,
):
    """Der Fall: Die Rückfrage steht, darunter geht die Pause auf. Escape gab
    den Fokus an das Element im Haus zurück - und das ist unter der Tafel
    gesperrt, ``focus()`` bleibt wirkungslos: Der Fokus lag auf ``<body>``,
    ein Tastaturnutzer hörte den Titel der Tafel nicht, und erst die
    nächste Tab-Taste fand ihren Knopf. Jetzt gehört der Fokus der Tafel
    (ihrem Knopf, ohne Knopf ihr selbst); ins Haus kehrt er erst zurück, wenn
    auch sie geht."""
    fall = bedienung["fokus_frage_ueber_tafel"]
    assert fall["waehrend_offen"] == {"in_frage": True}
    assert fall["nach_escape_auf_tafelknopf"] is True
    assert fall["haus_gesperrt"] is True
    assert fall["tafel_gesperrt"] is False
    assert fall["nach_tafel_wieder_im_haus"] is True
    ohne = bedienung["fokus_frage_ueber_tafel_ohne_knopf"]
    assert ohne == {"auf_tafel": True, "tabindex": "-1"}


def test_nach_dem_wegfall_der_tafel_steht_der_fokus_wieder_im_haus(bedienung):
    """Der Fall: Die Tafel sperrt das Haus (``inert``), und der Browser nimmt
    dem Element darin den Fokus. Ging die Tafel (ein Wackler der Leitung,
    «Zu viele Fehlversuche»), blieb er auf ``<body>``: Wer im Editor an einem
    Knopf stand, fing mit der nächsten Tab-Taste wieder ganz oben an. Jetzt
    merkt sich die erste Tafel, wo er war, und gibt ihn zurück - nach
    mehreren Tafeln hintereinander auch, denn nur die erste merkt sich etwas
    (die zweite fände ihren eigenen Knopf)."""
    fall = bedienung["fokus_nach_tafel"]
    assert fall["auf_tafel_gewesen"] is True
    assert fall["wieder_im_haus"] is True
    assert fall["haus_gesperrt"] is False


def test_geht_die_tafel_unter_einer_offenen_rueckfrage_kehrt_der_fokus_erst_mit_dieser_ins_haus_zurueck(
    bedienung,
):
    """Gegenstück zum Vorletzten: Verschwindet die Tafel hinter der offenen
    Rückfrage, hat die Rückfrage den Fokus und behält ihn - das Haus ist
    unter ihr noch gesperrt. Gäbe die Tafel ihn jetzt zurück, wäre der Merker
    verbraucht, und nach dem Schliessen der Rückfrage läge er auf ``<body>``."""
    fall = bedienung["fokus_tafel_geht_unter_frage"]
    assert fall["waehrend_offen"] == {"in_frage": True, "haus_gesperrt": True}
    assert fall["danach_im_haus"] is True


def test_tafelweg_ohne_tafel_nimmt_dem_fokus_nichts_und_zielt_nie_ins_leere(bedienung):
    """Gegenprobe zum Vorigen: Jeder Stand ruft ``tafelWeg`` auf, auch wenn
    gar keine Tafel stand - da darf der Fokus nirgends hingezogen werden. Und
    ein Element, das der neue Stand inzwischen ersetzt hat, bekommt gar keinen
    Aufruf."""
    assert bedienung["fokus_ohne_tafel"] == {"aufrufe": 0, "bei_anderem": True}
    weg = bedienung["fokus_nach_tafel_element_weg"]
    assert weg == {"aufrufe": 0, "haus_gesperrt": False}


def test_die_tafel_sperrt_das_verdeckte_haus_und_nimmt_den_fokus(bedienung):
    """Der Fall: Die Tafel («Pause», «Hub nicht erreichbar») liegt nur
    optisch über dem Haus. Mit der Tastatur kam man weiter in das verdeckte
    Haus und schaltete dort blind; ein Bildschirmleser las es vor. Jetzt ist
    das Haus mit ``inert`` gesperrt, solange die Tafel steht, und der Fokus
    liegt auf ihrem Knopf - oder, ohne Knopf, auf der Tafel selbst."""
    tafel = bedienung["tafel_ueber_haus"]
    assert tafel["sichtbar"] is True
    assert tafel["haus_gesperrt"] is True
    assert tafel["meldungen_gesperrt"] is True
    assert tafel["fokus"] == "Zurück zu HomePilot"
    assert tafel["fokus_in_tafel"] is True
    ohne = bedienung["tafel_ohne_knopf"]
    assert ohne["fokus_auf_tafel"] is True
    assert ohne["tabindex"] == "-1"
    # Ein neuer Knopf (neue Tafel) bekommt den Fokus; der alte ist weg.
    assert bedienung["tafel_neuer_knopf"] == {"fokus_auf_neuem": True, "alter_ist_weg": True}


def test_die_tafel_gibt_das_haus_mit_dem_naechsten_stand_wieder_frei(bedienung):
    """Gegenstück: Sobald wieder ein Stand da ist, verschwindet die Tafel -
    und mit ihr die Sperre. Ein Haus, das gesperrt bliebe, wäre schlimmer als
    eines ohne Sperre: Man käme nicht mehr hinein."""
    weg = bedienung["tafel_weg"]
    assert weg == {"sichtbar": False, "haus_gesperrt": False, "meldungen_gesperrt": False}


def test_im_rahmen_der_app_zieht_die_tafel_den_fokus_nicht_aus_der_app(bedienung):
    """Der Fall: Das 3D-Haus steckt als Rahmen in der App. Ein ``focus()``
    der Tafel im Rahmen reisst den Fokus aus der App heraus - mitten in der
    Eingabe, ohne dass jemand etwas gedrückt hätte. Ein Rahmen ohne Fokus
    (``document.hasFocus()`` falsch) sperrt das Haus trotzdem, ruft aber
    ``focus()`` nie. Hat der Rahmen den Fokus schon, darf die Tafel ihn
    verwalten."""
    rahmen = bedienung["tafel_im_rahmen"]
    assert rahmen["ohne_fokus"]["fokus_aufrufe"] == 0
    assert rahmen["ohne_fokus"]["haus_gesperrt"] is True
    assert rahmen["ohne_fokus"]["fokus_auf_knopf"] is False
    # Auch der Weg zurück ins Haus zieht ihn nicht aus der App heraus.
    assert rahmen["ohne_fokus"]["fokus_aufrufe_nach_weg"] == 0
    assert rahmen["mit_fokus"]["fokus_aufrufe"] == 1
    assert rahmen["mit_fokus"]["fokus_aufrufe_nach_weg"] == 2
    assert rahmen["mit_fokus"]["haus_gesperrt"] is True
    assert rahmen["mit_fokus"]["fokus_auf_knopf"] is True


def test_die_bruecke_braucht_keine_rueckschau_in_regulaeren_ausdruecken():
    """Der Fall: ``(?<!…)`` ist in Safari erst seit 16.4 gültig. Ein Ausdruck,
    den der Leser nicht versteht, ist dort kein Fehler an einer Stelle,
    sondern ein Syntaxfehler der ganzen Datei - die Brücke käme auf einem
    älteren iPad gar nicht erst an. Dieselbe Prüfung wie «keine Rückschau»
    gilt für benannte Gruppen nicht: Die sind seit Safari 11.1 da."""
    assert "(?<=" not in BRUECKE
    assert not re.search(r"\(\?<!", BRUECKE)


def test_im_paket_steht_kein_verweis():
    """Der Fall: ``setuptools`` löst einen Verweis (Symlink) beim Bau auf -
    oder lässt ihn weg, je nach Fassung. Der Test der Prüfsummen und der
    Wohlgeformtheit liest den Ordner mit ``is_file()``, und das folgt einem
    Verweis: Er sähe die Datei dahinter und meldete sie als in Ordnung, während
    das Rad etwas anderes (oder nichts) enthält. Also darf im ganzen Paket
    keiner stehen - nicht im fremden Bündel, nicht daneben."""
    verweise = sorted(str(p.relative_to(PAKET)) for p in PAKET.rglob("*") if p.is_symlink())
    assert verweise == [], (
        f"Im Paket {PAKET} liegen Verweise: {verweise} - der Bau löst sie auf (oder lässt sie weg), "
        "und die Prüfsummen sähen die Datei dahinter."
    )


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
