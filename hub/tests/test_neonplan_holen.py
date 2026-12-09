"""Das Holen von NeonPlan 3D nimmt nur, was es kennt, und nichts von draussen.

``scripts/neonplan_holen.py`` kopiert fremden Code ins Paket und schreibt
die Prüfsummen, gegen die ``test_haus3d_paket.py`` später vergleicht. Genau
deshalb darf es sich nicht still irren - der Pakettest bestätigt hinterher
nur, dass die Dateien die sind, die das Skript geholt hat, nicht dass es
die richtigen geholt hat:

  - **Kein Weg aus dem Klon hinaus.** Ein Verweis (Symlink) auf einen
    Ordner ausserhalb führte dazu, dass Dateien von dort ins Paket kamen,
    mit Prüfsumme, und der Hub sie ohne Anmeldung auslieferte.
  - **Nichts Neues still weglassen.** Eine neue Fassung mit ``models/``,
    einer ``.css``-Datei oder einem Worker bliebe draussen, bei grünen
    Tests, bis eine Stelle der Oberfläche sie lädt und der Hub 404 sagt.

Jeder Test baut sich einen Klon-Nachbau in ``tmp_path``; das Paket im Repo
und der echte Klon werden nie angefasst.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[2]


def _holen():
    pfad = WURZEL / "scripts" / "neonplan_holen.py"
    spec = importlib.util.spec_from_file_location("neonplan_holen_fuer_test", pfad)
    assert spec is not None and spec.loader is not None
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


holen = _holen()

FASSUNG = "9.9.9"


def klon_nachbauen(wo: Path) -> Path:
    """Ein Klon im Kleinen: genug, damit ``main`` durchläuft (``tmp_path`` voran)."""
    klon = wo / "klon"
    frontend = klon / holen.FRONTEND
    (klon / ".git").mkdir(parents=True)
    (klon / ".git" / "HEAD").write_text("a" * 40 + "\n", encoding="utf-8")
    (klon / "LICENSE").write_text("MIT License\nPermission is hereby granted\n", encoding="utf-8")
    (klon / holen.MANIFEST).parent.mkdir(parents=True, exist_ok=True)
    (klon / holen.MANIFEST).write_text(json.dumps({"version": FASSUNG}), encoding="utf-8")
    (frontend / "fonts").mkdir(parents=True)
    (frontend / "images").mkdir()
    (frontend / "lang").mkdir()
    (frontend / "neonplan3d.js").write_text(f'/* {FASSUNG} */ const a = 1;\n', encoding="utf-8")
    (frontend / "neonplan3d-3d.js").write_text("const b = 2;\n", encoding="utf-8")
    (frontend / "fonts" / "schrift.woff2").write_bytes(b"woff2-nachbau")
    (frontend / "fonts" / "schrift-LICENSE.txt").write_text("SIL Open Font License\n")
    (frontend / "images" / "bild.jpg").write_bytes(b"jpg-nachbau")
    (frontend / "lang" / "fr.json").write_text("{}\n", encoding="utf-8")
    return klon


def verweis_anlegen(ziel: Path, verweis: Path) -> None:
    """``verweis`` zeigt auf ``ziel``; wo das Dateisystem das nicht kann, entfällt der Test."""
    try:
        verweis.symlink_to(ziel, target_is_directory=ziel.is_dir())
    except (OSError, NotImplementedError):
        pytest.skip("hier lassen sich keine Verweise anlegen")


@pytest.fixture
def ziele(tmp_path, monkeypatch):
    """Zeigt Ziel, Prüfsummen und Herkunft des Skripts in ``tmp_path`` - sonst
    schriebe der Lauf ins echte Paket."""
    paket = tmp_path / "paket"
    paket.mkdir()
    monkeypatch.setattr(holen, "WURZEL", tmp_path)
    monkeypatch.setattr(holen, "ZIEL", paket / "neonplan")
    monkeypatch.setattr(holen, "SUMMEN", paket / "pruefsummen.json")
    monkeypatch.setattr(holen, "HERKUNFT", paket / "HERKUNFT.md")
    return paket


def lauf(monkeypatch, klon: Path | str) -> int:
    monkeypatch.setattr(sys, "argv", ["neonplan_holen.py", str(klon)])
    return holen.main()


def paket_stand(paket: Path) -> dict[str, str]:
    """Jede Datei unter ``paket`` mit ihrer Prüfsumme - zum Vergleich vorher/nachher."""
    return {
        p.relative_to(paket).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(paket.rglob("*"))
        if p.is_file()
    }


# ── verweis_im_weg ──────────────────────────────────────────────────────────


def test_ein_ordner_verweis_im_klon_wird_nicht_hinaus_gefolgt(tmp_path, monkeypatch, ziele, capsys):
    """Der Fall: ``images/`` ist ein Verweis auf einen Ordner ausserhalb des
    Klons. Die Dateien dahinter sind gewöhnliche Dateien - ``is_symlink()``
    sagt für sie nein -, kamen ins Paket und trugen eine Prüfsumme."""
    klon = klon_nachbauen(tmp_path)
    draussen = tmp_path / "draussen"
    draussen.mkdir()
    (draussen / "geheim.txt").write_text("nicht fürs Paket\n", encoding="utf-8")
    (draussen / "id_rsa").write_text("-----BEGIN FAKE-----\n", encoding="utf-8")
    frontend = klon / holen.FRONTEND
    (frontend / "images" / "bild.jpg").unlink()
    (frontend / "images").rmdir()
    verweis_anlegen(draussen, frontend / "images")

    # Eine Datei hinter dem Verweis ist selbst keine - der Weg dahin ist es.
    assert not (frontend / "images" / "geheim.txt").is_symlink()
    assert holen.verweis_im_weg(klon, frontend / "images" / "geheim.txt") == frontend / "images"

    vorher = paket_stand(ziele)
    assert lauf(monkeypatch, klon) == 1
    assert "images ist ein Verweis" in capsys.readouterr().out
    # Nichts angefasst: weder Ziel noch Prüfsummen noch Herkunft.
    assert paket_stand(ziele) == vorher == {}


def test_ein_klon_ohne_verweis_wird_geholt(tmp_path, monkeypatch, ziele):
    """Der Gegenfall zum vorigen: derselbe Nachbau ohne Verweis läuft durch."""
    klon = klon_nachbauen(tmp_path)

    assert lauf(monkeypatch, klon) == 0

    summen = json.loads((ziele / "pruefsummen.json").read_text(encoding="utf-8"))
    assert sorted(summen["dateien"]) == [
        "LICENSE",
        "fonts/schrift-LICENSE.txt",
        "fonts/schrift.woff2",
        "images/bild.jpg",
        "neonplan3d-3d.js",
        "neonplan3d.js",
    ]
    assert (ziele / "neonplan" / "images" / "bild.jpg").read_bytes() == b"jpg-nachbau"


def test_ein_zweiter_lauf_mit_demselben_klon_aendert_nichts(tmp_path, monkeypatch, ziele):
    klon = klon_nachbauen(tmp_path)
    assert lauf(monkeypatch, klon) == 0
    erster = paket_stand(ziele)

    assert lauf(monkeypatch, klon) == 0

    assert paket_stand(ziele) == erster


def test_ein_klon_der_selbst_ueber_einen_verweis_angegeben_wird_geht_durch(
    tmp_path, monkeypatch, ziele
):
    """``/tmp`` ist unter macOS ein Verweis; wer den Klon dort ablegt, gibt
    ihn über einen an. Es zählt nur, was unterhalb des Klons liegt."""
    klon = klon_nachbauen(tmp_path)
    kurz = tmp_path / "klon-kurz"
    verweis_anlegen(klon, kurz)

    assert lauf(monkeypatch, kurz) == 0


def test_ein_verweis_auf_eine_einzelne_datei_wird_weiter_abgelehnt(
    tmp_path, monkeypatch, ziele, capsys
):
    """Die Sperre, die es vorher schon gab, bleibt: Bündel und LICENSE."""
    klon = klon_nachbauen(tmp_path)
    frontend = klon / holen.FRONTEND
    fremd = tmp_path / "fremd.js"
    fremd.write_text("const x = 3;\n", encoding="utf-8")
    (frontend / "neonplan3d-3d.js").unlink()
    verweis_anlegen(fremd, frontend / "neonplan3d-3d.js")

    assert lauf(monkeypatch, klon) == 1
    assert "neonplan3d-3d.js ist ein Verweis" in capsys.readouterr().out

    (frontend / "neonplan3d-3d.js").unlink()
    (frontend / "neonplan3d-3d.js").write_text("const b = 2;\n", encoding="utf-8")
    fremde_lizenz = tmp_path / "fremde-lizenz"
    fremde_lizenz.write_text("MIT License\n", encoding="utf-8")
    (klon / "LICENSE").unlink()
    verweis_anlegen(fremde_lizenz, klon / "LICENSE")

    assert lauf(monkeypatch, klon) == 1
    assert "LICENSE ist ein Verweis" in capsys.readouterr().out
    assert paket_stand(ziele) == {}


def test_ein_verweis_auf_einen_ordner_eine_ebene_tiefer_wird_nicht_still_uebergangen(
    tmp_path, monkeypatch, ziele, capsys
):
    """``rglob`` folgt einem Verweis auf einen Ordner nicht, und ein Ordner
    ist keine Datei: Der Eintrag fiele sonst ohne ein Wort heraus."""
    klon = klon_nachbauen(tmp_path)
    draussen = tmp_path / "draussen"
    draussen.mkdir()
    (draussen / "geheim.txt").write_text("nicht fürs Paket\n", encoding="utf-8")
    verweis_anlegen(draussen, klon / holen.FRONTEND / "images" / "mehr")

    assert lauf(monkeypatch, klon) == 1
    assert "images/mehr ist ein Verweis" in capsys.readouterr().out
    assert paket_stand(ziele) == {}


def test_ein_verweis_auf_einen_leeren_ordner_statt_fonts_wird_abgelehnt(
    tmp_path, monkeypatch, ziele, capsys
):
    """Sonst kämen alle Dateien des Ordners nicht mit - und die Schriften
    der Oberfläche fehlten im Paket, ohne dass etwas rot würde."""
    klon = klon_nachbauen(tmp_path)
    frontend = klon / holen.FRONTEND
    leer = tmp_path / "leer"
    leer.mkdir()
    for datei in (frontend / "fonts").iterdir():
        datei.unlink()
    (frontend / "fonts").rmdir()
    verweis_anlegen(leer, frontend / "fonts")

    assert lauf(monkeypatch, klon) == 1
    assert "fonts ist ein Verweis" in capsys.readouterr().out
    assert paket_stand(ziele) == {}


def test_ein_verweis_als_ganzer_frontend_ordner_wird_abgelehnt(tmp_path, monkeypatch, ziele):
    klon = klon_nachbauen(tmp_path)
    frontend = klon / holen.FRONTEND
    anderswo = tmp_path / "frontend-anderswo"
    frontend.rename(anderswo)
    verweis_anlegen(anderswo, frontend)

    assert lauf(monkeypatch, klon) == 1
    assert paket_stand(ziele) == {}


def test_verweis_im_weg_sagt_nichts_ueber_gewoehnliche_dateien(tmp_path):
    klon = klon_nachbauen(tmp_path).resolve()
    frontend = klon / holen.FRONTEND

    assert holen.verweis_im_weg(klon, frontend / "neonplan3d.js") is None
    assert holen.verweis_im_weg(klon, frontend / "images" / "bild.jpg") is None
    assert holen.verweis_im_weg(klon, klon / "LICENSE") is None


def test_verweis_im_weg_lehnt_einen_nicht_aufgeloesten_klon_ab(tmp_path):
    """Wer den Klon über einen Verweis angibt und ihn nicht auflöst, kann
    nicht mehr sagen, was drinnen und was draussen liegt - dann lieber
    ablehnen als hinausfolgen."""
    klon = klon_nachbauen(tmp_path)
    kurz = tmp_path / "klon-kurz"
    verweis_anlegen(klon, kurz)

    assert holen.verweis_im_weg(kurz, kurz / "LICENSE") == kurz / "LICENSE"
    assert holen.verweis_im_weg(klon.resolve(), kurz / "LICENSE") == kurz / "LICENSE"


# ── uebersehen ──────────────────────────────────────────────────────────────


def test_ein_neuer_eintrag_im_fremden_frontend_stoppt_das_auffrischen(
    tmp_path, monkeypatch, ziele, capsys
):
    """Der Fall: Die neue Fassung bringt ``models/``, eine ``.css``-Datei und
    einen Worker mit. Bisher kamen sie nicht mit und das Skript schwieg."""
    klon = klon_nachbauen(tmp_path)
    frontend = klon / holen.FRONTEND
    (frontend / "models").mkdir()
    (frontend / "models" / "sofa.glb").write_bytes(b"glTF-nachbau")
    (frontend / "neonplan3d.css").write_text("body {}\n", encoding="utf-8")
    (frontend / "worker.js").write_text("self.onmessage = () => {};\n", encoding="utf-8")

    assert lauf(monkeypatch, klon) == 1

    aus = capsys.readouterr().out
    for name in ("models", "neonplan3d.css", "worker.js"):
        assert f"  {name}\n" in aus
    assert "AUSGENOMMEN" in aus
    assert paket_stand(ziele) == {}


def test_uebersehen_kennt_buendel_fonts_images_und_lang(tmp_path):
    frontend = tmp_path / "frontend"
    for ordner in ("fonts", "images", "lang"):
        (frontend / ordner).mkdir(parents=True)
    (frontend / "neonplan3d.js").write_text("a\n", encoding="utf-8")
    (frontend / "neonplan3d-neu.js").write_text("b\n", encoding="utf-8")

    assert holen.uebersehen(frontend) == []


def test_uebersehen_nennt_jeden_unbekannten_eintrag_der_obersten_ebene(tmp_path):
    frontend = tmp_path / "frontend"
    for ordner in ("fonts", "images", "lang", "models"):
        (frontend / ordner).mkdir(parents=True)
    (frontend / "neonplan3d.js").write_text("a\n", encoding="utf-8")
    (frontend / "neonplan3d.css").write_text("b\n", encoding="utf-8")
    (frontend / "worker.js").write_text("c\n", encoding="utf-8")

    assert holen.uebersehen(frontend) == ["models", "neonplan3d.css", "worker.js"]


def test_uebersehen_laesst_lang_allein_nie_in_die_liste(tmp_path):
    frontend = tmp_path / "frontend"
    (frontend / "lang").mkdir(parents=True)
    (frontend / "lang" / "fr.json").write_text("{}\n", encoding="utf-8")

    assert holen.uebersehen(frontend) == []


def test_ein_buendelname_der_keine_datei_ist_steht_in_der_liste(tmp_path):
    """Ein Ordner, der wie ein Bündel heisst, würde vom Muster getroffen und
    vom Kopieren übergangen - er soll nicht unbemerkt bleiben."""
    frontend = tmp_path / "frontend"
    (frontend / "neonplan3d-x.js").mkdir(parents=True)

    assert holen.uebersehen(frontend) == ["neonplan3d-x.js"]


def test_ein_ordner_name_als_gewoehnliche_datei_steht_in_der_liste(tmp_path):
    """``images`` als Datei ist kein Ordner, den das Skript durchsucht."""
    frontend = tmp_path / "frontend"
    frontend.mkdir()
    (frontend / "images").write_text("kein Ordner\n", encoding="utf-8")

    assert holen.uebersehen(frontend) == ["images"]


def test_der_echte_klon_nachbau_hat_nichts_uebersehenes_und_keinen_verweis(tmp_path):
    """Die Probe auf den Alltag: Was ein gewöhnlicher Klon mitbringt, hält das
    Skript nicht auf."""
    klon = klon_nachbauen(tmp_path).resolve()
    frontend = klon / holen.FRONTEND

    assert holen.uebersehen(frontend) == []
    for rel in holen.auswahl(frontend):
        assert holen.verweis_im_weg(klon, frontend / rel) is None


def test_die_namen_der_ausnahmen_stehen_nicht_zugleich_unter_den_mitgenommenen():
    """Was mitkommt und zugleich ausgenommen ist, widerspräche sich."""
    assert not set(holen.AUSGENOMMEN) & set(holen.ORDNER)
    assert holen.AUSGENOMMEN == ("lang",)
