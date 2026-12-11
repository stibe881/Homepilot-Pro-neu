"""Die Typprüfung wird nie «sauber», wenn mypy gar nicht geprüft hat.

``tools/mypy_sauber.py`` sucht in der Ausgabe von mypy nur Fehler in den
Modulen aus ``mypy-sauber.txt``. Bricht mypy ab, bevor es das Paket
geprüft hat - ein Paket der Umgebung ist für ein neueres Python geschrieben
als ``python_version`` (numpy 2.5 und die «type»-Anweisung unter 3.11), oder
mypy fehlt -, steht dort kein gelistetes Modul, und das Werkzeug meldete
«Typen sauber» mit Rückgabewert 0. In derselben Lage nähme ``--ergaenzen``
Module in die bindende Liste auf, die Fehler haben.

Die Tests ersetzen ``mypy_lauf`` durch eine feste Ausgabe: Es geht um die
Entscheidung des Werkzeugs, nicht um mypy selbst. Dazu ein Lauf mit einem
echten (falschen) Programm namens ``mypy``, der den Weg über den Prozess
mitprüft.
"""

from __future__ import annotations

import importlib.util
import os
import stat
from pathlib import Path

import pytest

HUB = Path(__file__).resolve().parents[1]

#: Was mypy hier wirklich ausgibt, wenn es an numpy abbricht (Rückgabewert 2).
ABBRUCH = (
    "/usr/local/lib/python3.13/site-packages/numpy/__init__.pyi:737: error: "
    "Type statement is only supported in Python 3.12 and greater  [syntax]\n"
    "Found 1 error in 1 file (errors prevented further checking)\n"
)
FEHLENDES_MYPY = "/usr/bin/python3: No module named mypy\n"


def _werkzeug():
    pfad = HUB / "tools" / "mypy_sauber.py"
    spec = importlib.util.spec_from_file_location("mypy_sauber_fuer_test", pfad)
    assert spec is not None and spec.loader is not None
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


sauber = _werkzeug()


@pytest.fixture
def paket(tmp_path, monkeypatch):
    """Ein Paket im Kleinen: ``a.py`` ist gelistet, ``b.py`` und ``c.py`` nicht."""
    (tmp_path / "homepilot").mkdir()
    for name in ("a", "b", "c"):
        (tmp_path / "homepilot" / f"{name}.py").write_text("x = 1\n", encoding="utf-8")
    liste = tmp_path / "mypy-sauber.txt"
    liste.write_text("# Kopf\n\nhomepilot/a.py\n", encoding="utf-8")
    monkeypatch.setattr(sauber, "WURZEL", tmp_path)
    monkeypatch.setattr(sauber, "LISTE", liste)
    return liste


def mypy_sagt(monkeypatch, rueckgabe: int, ausgabe: str) -> None:
    monkeypatch.setattr(sauber, "mypy_lauf", lambda ziele: (rueckgabe, ausgabe))


# ── lauf_abgebrochen ────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("rueckgabe", "ausgabe"),
    [
        (2, ABBRUCH),
        (1, ABBRUCH),  # die Zeile allein genügt, auch bei Rückgabewert 1
        (2, ""),  # mypy stirbt, ohne etwas zu sagen
        (1, FEHLENDES_MYPY),  # kein Programm: Rückgabewert 1, keine Schlusszeile
        (0, "irgendetwas ohne Schlusszeile\n"),
        (-9, "Success: no issues found in 3 source files\n"),  # vom Betriebssystem beendet
    ],
)
def test_ein_lauf_ohne_urteil_gilt_als_abgebrochen(rueckgabe, ausgabe):
    assert sauber.lauf_abgebrochen(rueckgabe, ausgabe)


@pytest.mark.parametrize(
    ("rueckgabe", "ausgabe"),
    [
        (0, "Success: no issues found in 257 source files\n"),
        (1, "a.py:3: error: x  [misc]\nFound 1 error in 1 file (checked 257 source files)\n"),
        (1, "Found 225 errors in 51 files (checked 257 source files)\n"),
        (1, "a.py:3: error: x  [misc]\nFound 2 errors in 1 file (checked 1 source file)\n"),
    ],
)
def test_ein_lauf_mit_urteil_gilt_nicht_als_abgebrochen(rueckgabe, ausgabe):
    """Auch Rückgabewert 1 mit Fehlern in ungelisteten Modulen: So endet der
    Prüflauf heute (225 Fehler in 51 Dateien) und soll grün bleiben."""
    assert not sauber.lauf_abgebrochen(rueckgabe, ausgabe)


# ── pruefen ─────────────────────────────────────────────────────────────────


def test_ein_abgebrochener_mypy_lauf_gilt_nicht_als_sauber(paket, monkeypatch, capsys):
    mypy_sagt(monkeypatch, 2, ABBRUCH)

    assert sauber.pruefen() == 2

    aus = capsys.readouterr().out
    assert "errors prevented further checking" in aus  # die Ausgabe von mypy steht da
    assert "nicht beurteilt" in aus
    assert "Typen sauber" not in aus


def test_ein_fehlendes_mypy_gilt_nicht_als_sauber(paket, monkeypatch, capsys):
    mypy_sagt(monkeypatch, 1, FEHLENDES_MYPY)

    assert sauber.pruefen() == 2

    aus = capsys.readouterr().out
    assert "No module named mypy" in aus
    assert "Typen sauber" not in aus


def test_fehler_in_ungelisteten_modulen_lassen_den_lauf_gruen(paket, monkeypatch, capsys):
    mypy_sagt(
        monkeypatch,
        1,
        "homepilot/b.py:3: error: x  [misc]\n"
        "homepilot/c.py:4: error: y  [misc]\n"
        "homepilot/c.py:9: error: z  [misc]\n"
        "Found 3 errors in 2 files (checked 3 source files)\n",
    )

    assert sauber.pruefen() == 0

    assert "Typen sauber: 1 Module." in capsys.readouterr().out


def test_ein_fehler_in_einem_gelisteten_modul_bleibt_rueckgabewert_1(paket, monkeypatch, capsys):
    """Die 1 gehört dem Fall «gelistetes Modul meldet Fehler»; die 2 dem
    «kann nicht urteilen». Wer den Prüflauf liest, soll das unterscheiden."""
    mypy_sagt(
        monkeypatch,
        1,
        "homepilot/a.py:3: error: x  [misc]\nFound 1 error in 1 file (checked 3 source files)\n",
    )

    assert sauber.pruefen() == 1

    aus = capsys.readouterr().out
    assert "homepilot/a.py:3: error: x" in aus
    assert "1 Modul(e) aus mypy-sauber.txt melden Fehler" in aus


def test_ein_sauberer_lauf_ist_sauber(paket, monkeypatch, capsys):
    mypy_sagt(monkeypatch, 0, "Success: no issues found in 3 source files\n")

    assert sauber.pruefen() == 0

    assert "Typen sauber: 1 Module." in capsys.readouterr().out


def test_ein_eintrag_ohne_datei_bleibt_rueckgabewert_2_und_fragt_mypy_nicht(
    paket, monkeypatch, capsys
):
    paket.write_text("homepilot/gibt_es_nicht.py\n", encoding="utf-8")

    def nie(ziele):
        raise AssertionError("mypy sollte gar nicht erst laufen")

    monkeypatch.setattr(sauber, "mypy_lauf", nie)

    assert sauber.pruefen() == 2
    assert "Diese Einträge gibt es nicht mehr" in capsys.readouterr().out


# ── ergaenzen ───────────────────────────────────────────────────────────────


def test_ergaenzen_schreibt_die_liste_nicht_nach_einem_abbruch(paket, monkeypatch, capsys):
    """Ohne Antwort von mypy gälte jedes Modul als sauber - die Liste, die nur
    wachsen kann, bekäme auch die mit Fehlern."""
    vorher = paket.read_text(encoding="utf-8")
    mypy_sagt(monkeypatch, 2, ABBRUCH)

    assert sauber.ergaenzen() == 2

    assert paket.read_text(encoding="utf-8") == vorher
    assert "errors prevented further checking" in capsys.readouterr().out


def test_ergaenzen_nimmt_auf_was_sauber_ist_und_nur_das(paket, monkeypatch, capsys):
    mypy_sagt(
        monkeypatch,
        1,
        "homepilot/b.py:3: error: x  [misc]\nFound 1 error in 1 file (checked 3 source files)\n",
    )

    assert sauber.ergaenzen() == 0

    zeilen = paket.read_text(encoding="utf-8").splitlines()
    assert zeilen == ["# Kopf", "", "homepilot/a.py", "homepilot/c.py"]
    assert "1 Modul(e) aufgenommen" in capsys.readouterr().out


# ── der Weg über den Prozess ────────────────────────────────────────────────


@pytest.mark.skipif(os.name == "nt", reason="das falsche mypy ist ein Shell-Skript")
def test_ein_mypy_das_mit_2_endet_macht_den_ganzen_lauf_rot(paket, monkeypatch, tmp_path, capsys):
    """Ohne Ersatz von ``mypy_lauf``: ein Programm namens ``mypy`` im Pfad,
    das wie das echte an numpy abbricht."""
    bin_ordner = tmp_path / "bin"
    bin_ordner.mkdir()
    falsch = bin_ordner / "mypy"
    falsch.write_text(
        "#!/bin/sh\ncat <<'AUS'\n" + ABBRUCH + "AUS\nexit 2\n",
        encoding="utf-8",
    )
    falsch.chmod(falsch.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{bin_ordner}{os.pathsep}{os.environ.get('PATH', '')}")

    assert sauber.pruefen() == 2

    assert "errors prevented further checking" in capsys.readouterr().out


# ── Farbe ───────────────────────────────────────────────────────────────────


def test_mypy_wird_ohne_farbe_gestartet(monkeypatch):
    """Mit FORCE_COLOR färbt mypy auch ohne Terminal, und die Schlusszeile
    trägt dann Farbcodes - der Lauf gälte als «nicht beurteilt»."""
    gesehen: list[list[str]] = []

    def lauf(befehl, **kwargs):
        gesehen.append(list(befehl))
        return type("Lauf", (), {"returncode": 0, "stdout": "Success: no issues found\n", "stderr": ""})()

    sauber = _werkzeug()
    monkeypatch.setattr(sauber.subprocess, "run", lauf)

    sauber.mypy_lauf(["homepilot"])

    assert "--no-color-output" in gesehen[0]


def test_ein_gefaerbter_mypy_lauf_bleibt_lesbar(tmp_path, monkeypatch):
    """Am echten mypy: FORCE_COLOR gesetzt, ein Fehler in einer Probedatei -
    die Ausgabe trägt keine Farbcodes, und der Lauf gilt nicht als abgebrochen."""
    import shutil

    if shutil.which("mypy") is None:
        pytest.importorskip("mypy")
    probe = tmp_path / "probe_ohne_farbe.py"
    probe.write_text("x: int = 'kein int'\n", encoding="utf-8")
    monkeypatch.setenv("FORCE_COLOR", "1")
    monkeypatch.setenv("MYPY_FORCE_COLOR", "1")
    monkeypatch.chdir(tmp_path)
    sauber = _werkzeug()
    monkeypatch.setattr(sauber, "WURZEL", tmp_path)

    rueckgabe, ausgabe = sauber.mypy_lauf([str(probe)])

    assert "\x1b[" not in ausgabe
    assert ": error:" in ausgabe
    assert not sauber.lauf_abgebrochen(rueckgabe, ausgabe)
