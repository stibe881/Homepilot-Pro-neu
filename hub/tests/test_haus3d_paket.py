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
