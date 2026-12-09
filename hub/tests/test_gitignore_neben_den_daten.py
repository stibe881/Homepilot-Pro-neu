"""Was der Hub neben seine Datendatei legt, gehört nicht ins Repository.

Der Fall: Der Hub läuft aus dem Checkout (``docker-compose.yml`` mountet
``./hub:/config``), und die Datendatei steht in der ``.gitignore`` - die
Sicherung daneben aber nicht. Jedes Archiv in ``backups/`` trägt dieselbe
Datendatei samt Tokens, die ``config.yaml``, die ``secrets.env`` und alle
``*-token.json``; ``config-history/`` trägt die alten Fassungen der
``config.yaml``. Ein ``git add -A`` nahm sie mit, und «ignoriert» war nur
das Original.

Die Namen stehen nicht von Hand hier, sondern kommen aus dem Code, der die
Ordner anlegt: Wer dort einen Ordner umbenennt oder neu dazulegt, sieht
diesen Test rot werden, bevor die Sicherung im Commit landet.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from homepilot.core import bildarchiv, cliparchiv, confighistory, say
from homepilot.core.beamerdienst import Beamerdienst
from homepilot.core.persistence import BEILAGEN_DATEIEN, BEILAGEN_ORDNER, DataStore
from homepilot.integrations import androidtv

WURZEL = Path(__file__).resolve().parents[2]


def _muster() -> set[str]:
    """Die Zeilen der ``.gitignore`` ohne Kommentare und Leeres (rein)."""
    zeilen = (WURZEL / ".gitignore").read_text(encoding="utf-8").splitlines()
    return {z.strip() for z in zeilen if z.strip() and not z.lstrip().startswith("#")}


def test_die_sicherungen_und_die_alten_konfigurationen_neben_den_daten_stehen_in_der_gitignore(
    tmp_path,
):
    muster = _muster()
    sicherungen = DataStore(tmp_path / "homepilot-data.json")._backup_dir()
    assert sicherungen is not None
    alte_fassungen = confighistory.folder(tmp_path / "config.yaml")

    # Mit «hub/» davor und dem Schrägstrich dahinter: Der Anker hält
    # hub/homepilot/ und alles Verfolgte aus dem Spiel, der Schrägstrich
    # trifft nur Ordner.
    assert f"hub/{sicherungen.name}/" in muster
    assert f"hub/{alte_fassungen.name}/" in muster


def test_die_persoenlichen_beilagen_neben_den_daten_stehen_in_der_gitignore():
    """Dieselben Ordner und Dateien, die die Sicherung einpackt (Gutscheine,
    Bilder, Grundriss, Verlauf): Sie liegen neben den Daten und gehören
    ebenso wenig in einen Commit."""
    muster = _muster()
    # Die zwei Dateien der Beilagen, die ohnehin einzeln ignoriert sind.
    schon_woanders = {"config.yaml", "secrets.env"}
    fehlen = [f"hub/{name}/" for name in BEILAGEN_ORDNER if f"hub/{name}/" not in muster]
    fehlen += [
        f"hub/{name}"
        for name in BEILAGEN_DATEIEN
        if name not in schon_woanders and f"hub/{name}" not in muster
    ]
    assert not fehlen, f"Nicht in der .gitignore: {fehlen}"


def test_was_die_sicherung_nicht_einpackt_steht_trotzdem_in_der_gitignore(tmp_path):
    """Mitschnitte, Standbilder, Durchsagen, Beamer-Medien und die Schlüssel
    der Fernseher liegen ebenfalls neben der Datendatei - die Sicherung packt
    sie bewusst nicht ein (zu gross, Zwischenspeicher), ein ``git add -A``
    nähme sie aber mit. Die Namen kommen aus dem Code, der die Ordner anlegt,
    nicht von Hand: Wer dort umbenennt, sieht diesen Test rot werden."""
    muster = _muster()
    daten = tmp_path / "homepilot-data.json"
    fakehub = SimpleNamespace(config=SimpleNamespace(data_file=str(daten)))
    ordner = {
        cliparchiv.ordner(str(daten)),
        bildarchiv.ordner(str(daten)),
        say.cache_dir(fakehub),
        Beamerdienst.medien_ordner(SimpleNamespace(hub=fakehub)),
    }
    fehlen = [f"hub/{o.name}/" for o in ordner if o is not None and f"hub/{o.name}/" not in muster]
    # Die Schlüsselpaare eines Fernsehers: <Datenordner>/androidtv-<Adresse>.pem/.key
    zertifikat, schluessel = androidtv.cert_paths(tmp_path, "192.168.1.5")
    for datei in (zertifikat, schluessel):
        endung = Path(datei).suffix
        if f"hub/androidtv-*{endung}" not in muster:
            fehlen.append(f"hub/androidtv-*{endung}")
    assert not fehlen, f"Nicht in der .gitignore: {fehlen}"


def test_die_gitignore_verdeckt_keine_verfolgte_datei():
    """Der Anker ``hub/`` ist der Grund, warum ein Ordner ``backups`` oder
    ``config-history`` unter ``hub/homepilot/`` nicht verschwindet. Dieser
    Test fragt git selbst: Was im Repository verfolgt wird und zugleich auf
    einem Muster der ``.gitignore`` liegt, wäre eine Datei, die künftige
    Änderungen still nicht mehr mitnimmt."""
    if shutil.which("git") is None or not (WURZEL / ".git").exists():
        pytest.skip("kein git oder kein Checkout (Wurzel ohne .git)")
    lauf = subprocess.run(
        ["git", "ls-files", "--cached", "--ignored", "--exclude-standard"],
        cwd=WURZEL,
        capture_output=True,
        text=True,
        check=False,
    )
    if lauf.returncode != 0:
        pytest.skip(f"git lässt sich hier nicht befragen: {lauf.stderr.strip()}")
    assert lauf.stdout.split() == [], "Verfolgt und zugleich ignoriert"
