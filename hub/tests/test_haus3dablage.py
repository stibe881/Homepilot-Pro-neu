"""3D-Haus: die Dateien neben der Datendatei (Punkt 782).

Geprüft an einem echten Ordner (``tmp_path``): was wo liegt, dass beim
Laden dasselbe gilt wie beim Schreiben, und dass das Aufräumen nichts
Junges anfasst.
"""

import json
import logging
import os
import shutil
import stat
import time
from pathlib import Path

import pytest

from homepilot.core import haus3dablage as a
from homepilot.core import haus3dplan as p
from homepilot.core.persistence import BEILAGEN_ORDNER, archivname_erlaubt

BILD = "data:image/png;base64,iVBORw0KGgo="
TAG = 24 * 3600.0


def haus(*bilder, raeume=1):
    """Ein Plan mit einem Stockwerk; ``bilder`` hängen an einem Möbel."""
    return {
        **p.leerer_plan(),
        "floors": [
            {
                "id": "eg", "name": "Erdgeschoss",
                "rooms": [{"id": f"r{n}", "area_id": None} for n in range(raeume)],
                "placements": [], "openings": [],
                "furniture": [{"id": "tv", "pictures": [{"image": b} for b in bilder]}],
            }
        ],
    }


@pytest.fixture
def ordner(tmp_path):
    return tmp_path / "haus3d"


@pytest.fixture
def ablage(ordner):
    return a.Ablage(ordner)


def altern(datei, tage):
    """Eine Datei so alt machen, als läge sie seit Tagen da."""
    damals = time.time() - tage * TAG
    os.utime(datei, (damals, damals))


def sperren(monkeypatch, *dateien):
    """Diese Dateien sind da, lassen sich aber nicht lesen (EACCES).

    Über ``Path.read_text`` statt über die Rechte: Die Tests laufen auch
    als root, und root liest an jedem Modus vorbei.
    """
    echt = Path.read_text
    gesperrt = {Path(datei) for datei in dateien}

    def read_text(self, *args, **kwargs):
        if self in gesperrt:
            raise PermissionError(13, "Permission denied", str(self))
        return echt(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read_text)


def nicht_auflistbar(monkeypatch, *ordner_):
    """Diese Ordner sind da, lassen sich aber nicht auflisten (EACCES).

    Wie ``sperren``: über ``Path`` statt über die Rechte, weil root an
    jedem Modus vorbeiliest. ``iterdir`` wirft, ``glob`` findet - wie das
    echte - einfach nichts, ohne Fehler.
    """
    echt_iterdir, echt_glob = Path.iterdir, Path.glob
    gesperrt = {Path(ordner_) for ordner_ in ordner_}

    def iterdir(self):
        if self in gesperrt:
            raise PermissionError(13, "Permission denied", str(self))
        return echt_iterdir(self)

    def glob(self, *args, **kwargs):
        if self in gesperrt:
            return iter(())
        return echt_glob(self, *args, **kwargs)

    monkeypatch.setattr(Path, "iterdir", iterdir)
    monkeypatch.setattr(Path, "glob", glob)


def nicht_durchsuchbar(monkeypatch, *ordner_):
    """Diese Ordner lassen sich auflisten, aber nicht durchsuchen (Modus 0444, EACCES).

    ``iterdir`` zeigt die Namen, jedes ``stat`` auf einen Eintrag scheitert -
    und mit ihm ``is_file()``: Es wirft dann ``PermissionError`` (gemessen
    unter Python 3.12.3, dem Abbild, und unter 3.13.18). Das wird nachgeahmt
    (``is_file`` wirft, ``stat`` wirft, ``unlink`` wirft), damit der Test
    unter jeder Fassung dasselbe prüft - und weil root an jedem Modus
    vorbeiliest, wie bei ``nicht_auflistbar``.
    """
    echt = {name: getattr(Path, name) for name in ("is_file", "stat", "unlink")}
    gesperrt = {Path(ordner_) for ordner_ in ordner_}

    def nachgeahmt(name):
        def ersatz(self, *args, **kwargs):
            if self.parent in gesperrt:
                raise PermissionError(13, "Permission denied", str(self))
            return echt[name](self, *args, **kwargs)

        monkeypatch.setattr(Path, name, ersatz)

    for name in echt:
        nachgeahmt(name)


# ── Der Ort ─────────────────────────────────────────────────────────────


def test_das_haus_liegt_im_ordner_haus3d_neben_der_datendatei(tmp_path):
    assert a.ordner(str(tmp_path / "homepilot-data.json")) == tmp_path / "haus3d"


def test_ohne_datendatei_gibt_es_keinen_ort():
    assert a.ordner(None) is None
    assert a.ordner("") is None


def test_der_ordner_steht_in_der_sicherung(tmp_path):
    """Sonst fehlt das gezeichnete Haus nach dem Plattenschaden."""
    name = a.ordner(str(tmp_path / "homepilot-data.json")).name
    assert name == a.ORDNER == "haus3d"
    assert name in BEILAGEN_ORDNER
    for datei in ("plan-main.json", "kennungen.json", "bilder/img_a.json", "verlauf/abc.json"):
        assert archivname_erlaubt(f"{name}/{datei}")


# ── Plan ────────────────────────────────────────────────────────────────


def test_ein_neuer_ordner_ist_ein_leeres_haus(ablage, ordner):
    geladen = ablage.laden()
    assert (geladen.revision, geladen.building) == (0, p.leerer_plan())
    assert geladen.verlauf == [] and geladen.kennbuch == {} and geladen.raeume_offen == {}
    assert geladen.vollstaendig is True
    # Lesen legt nichts an.
    assert not ordner.exists()


def test_der_plan_liegt_als_plan_main_json_mit_seiner_revision(ablage, ordner):
    ablage.plan_schreiben(3, haus())
    assert json.loads((ordner / "plan-main.json").read_text("utf-8")) == {
        "revision": 3,
        "building": haus(),
    }
    geladen = a.Ablage(ordner).laden()
    assert (geladen.revision, geladen.building) == (3, haus())


def test_der_plan_ist_nur_fuer_den_besitzer_lesbar_und_hinterlaesst_keinen_rest(ablage, ordner):
    ablage.plan_schreiben(1, haus())
    ablage.plan_schreiben(2, haus(raeume=2))
    assert stat.S_IMODE((ordner / "plan-main.json").stat().st_mode) == 0o600
    assert [d.name for d in ordner.iterdir()] == ["plan-main.json"]


def test_umlaute_stehen_lesbar_in_der_datei(ablage, ordner):
    plan = haus()
    plan["floors"][0]["name"] = "Küche & Büro"
    ablage.plan_schreiben(1, plan)
    assert "Küche & Büro" in (ordner / "plan-main.json").read_text("utf-8")


def test_ein_schreiben_das_scheitert_laesst_den_alten_plan_und_keinen_rest(ablage, ordner):
    """Über eine Temporärdatei: Ein halber Plan ist keiner."""
    ablage.plan_schreiben(1, haus())
    with pytest.raises(ValueError):
        ablage.plan_schreiben(2, {"floors": [], "hoehe": float("nan")})
    assert [d.name for d in ordner.iterdir()] == ["plan-main.json"]
    assert a.Ablage(ordner).laden().revision == 1


@pytest.mark.parametrize(
    "inhalt",
    [
        '{"revision": 4, "building": {"floors": "keine Liste"}}',
        '{"revision": 4, "building": {"floors": [{"rooms": []}]}}',
        '{"revision": 4, "building": {"floors": [{"rooms": [null], "placements": [], '
        '"furniture": [], "openings": []}]}}',
        '{"revision": 4}',
        '{"revision": 4, "building": ',
        "[]",
        "",
    ],
)
def test_ein_plan_auf_der_platte_der_die_pruefung_nicht_besteht_gilt_als_leeres_haus(
    ordner, inhalt, caplog
):
    """Nach «Sicherung zurückspielen» liegt hier eine Datei, die nie
    geprüft wurde - das Archiv kann hochgeladen sein."""
    ordner.mkdir()
    (ordner / "plan-main.json").write_text(inhalt, "utf-8")
    with caplog.at_level(logging.WARNING):
        geladen = a.Ablage(ordner).laden()
    assert geladen.building == p.leerer_plan()
    assert geladen.vollstaendig is False
    # Die Datei bleibt liegen - für den, der sie von Hand richten will.
    assert (ordner / "plan-main.json").read_text("utf-8") == inhalt
    assert any("haus3d ereignis=plan_unlesbar" in zeile.getMessage() for zeile in caplog.records)


def test_ein_plan_der_kein_text_ist_gilt_als_leeres_haus_nicht_als_lesefehler(ordner):
    """Kaputter **Inhalt** bleibt beim alten Weg: leer geführt, die Datei
    bleibt liegen. Nur was sich gar nicht erst lesen lässt, ist etwas
    anderes."""
    ordner.mkdir()
    (ordner / "plan-main.json").write_bytes(b"\xff\xfe\x00kein utf-8\x80")
    geladen = a.Ablage(ordner).laden()
    assert (geladen.building, geladen.vollstaendig) == (p.leerer_plan(), False)


def test_ein_lesefehler_an_der_plan_datei_ist_kein_leerer_plan(ablage, ordner, monkeypatch):
    """Die Datei ist da und heil, nur gerade nicht zu lesen - mit root
    hineinkopiert, während der Hub als uid 1000 läuft, oder eine müde
    SD-Karte. Gälte das als leeres Haus, legte die erste Speicherung den
    heilen Plan zur Seite und schriebe ein leeres an seine Stelle."""
    ablage.plan_schreiben(3, haus(raeume=2))
    vorher = (ordner / "plan-main.json").read_bytes()
    with monkeypatch.context() as gesperrt:
        sperren(gesperrt, ordner / "plan-main.json")
        with pytest.raises(PermissionError):
            a.Ablage(ordner).laden()
    assert (ordner / "plan-main.json").read_bytes() == vorher
    assert sorted(d.name for d in ordner.iterdir()) == ["plan-main.json"]
    # Sobald sie sich lesen lässt, ist der Plan da, wie er war.
    geladen = a.Ablage(ordner).laden()
    assert (geladen.revision, geladen.building, geladen.vollstaendig) == (3, haus(raeume=2), True)


def test_ein_lesefehler_am_kennbuch_ist_kein_leeres_kennbuch(ablage, ordner, monkeypatch):
    """Ein leeres Kennbuch baut der Dienst beim Start aus der Registry neu
    und schreibt es hin - die vorgemerkten Räume wären weg."""
    ablage.kennungen_schreiben({"demo.x": "light.demo_x"}, {"Büro": "Studio"})
    with monkeypatch.context() as gesperrt:
        sperren(gesperrt, ordner / "kennungen.json")
        with pytest.raises(PermissionError):
            a.Ablage(ordner).laden()
    geladen = a.Ablage(ordner).laden()
    assert geladen.kennbuch == {"demo.x": "light.demo_x"}
    assert geladen.raeume_offen == {"Büro": "Studio"}


def test_ein_punkt_oder_bild_das_sich_nicht_lesen_laesst_haelt_das_haus_nicht_auf(
    ablage, ordner, monkeypatch
):
    """Nur Plan und Kennbuch sind das Haus. Ein Punkt, der sich nicht lesen
    lässt, fehlt in der Liste (und es wird nicht aufgeräumt); ein Bild gilt
    als nicht vorhanden."""
    ablage.plan_schreiben(1, haus())
    ablage.punkt_schreiben(punkt("aaaaaaaaaaaa", 100.0))
    ablage.bild_schreiben("img_a", BILD)
    sperren(monkeypatch, ordner / "verlauf" / "aaaaaaaaaaaa.json", ordner / "bilder" / "img_a.json")
    neu = a.Ablage(ordner)
    geladen = neu.laden()
    assert (geladen.revision, geladen.verlauf, geladen.vollstaendig) == (1, [], False)
    assert neu.punkt_lesen("aaaaaaaaaaaa") is None
    assert neu.bild_lesen("img_a") is None


def test_ein_plan_und_ein_punkt_die_ueber_der_annahmegrenze_liegen_lassen_sich_laden(
    ordner, monkeypatch
):
    """Der Umzug einer Kennung schreibt Plan und Punkte ohne Prüfung; ein
    Plan an der Grenze wächst dabei darüber. Beim Laden gälte sonst die
    Grenze für das, was von aussen kommt: leeres Haus, und die Punkte
    fehlten in der Liste."""
    monkeypatch.setattr(p, "MAX_PLAN_ZEICHEN", 800)
    gewachsen = haus()
    gewachsen["floors"][0]["notiz"] = "x" * 1000
    assert p.plan_brauchbar(gewachsen) is False
    ablage = a.Ablage(ordner)
    ablage.plan_schreiben(2, gewachsen)
    ablage.punkt_schreiben(punkt("aaaaaaaaaaaa", 100.0, gewachsen))
    neu = a.Ablage(ordner)
    geladen = neu.laden()
    assert (geladen.revision, geladen.building, geladen.vollstaendig) == (2, gewachsen, True)
    assert [q.id for q in geladen.verlauf] == ["aaaaaaaaaaaa"]
    assert neu.punkt_lesen("aaaaaaaaaaaa") == gewachsen
    # Doppelt so gross ist die Decke - was darüber liegt, gilt als unlesbar.
    zu_gross = haus()
    zu_gross["floors"][0]["notiz"] = "x" * 2000
    ablage.plan_schreiben(3, zu_gross)
    geladen = a.Ablage(ordner).laden()
    assert (geladen.building, geladen.vollstaendig) == (p.leerer_plan(), False)


def stand_marken(ordner):
    return sorted(d.name for d in ordner.iterdir() if d.name.startswith("hoechststand-"))


def zurueckspielen(sicherung, ordner):
    """Wie ``restore_backup``: Die Dateien des Archivs kommen zurück, und
    was das Archiv nicht kennt, bleibt liegen - es löscht nichts."""
    shutil.copytree(sicherung, ordner, dirs_exist_ok=True)


def test_nach_dem_zurueckspielen_der_dateien_laeuft_die_revision_nicht_rueckwaerts(
    ablage, ordner, tmp_path
):
    """Die Revision stand nur in ``plan-main.json``. Nach «Sicherung
    zurückspielen» war sie dort wieder klein und zählte durch Nummern, die
    schon für anderen Inhalt vergeben waren - und eine Seite, die ihren
    Stand unter derselben Nummer hielt, sah «nichts geändert»."""
    ablage.plan_ablegen(1, haus(raeume=1))
    shutil.copytree(ordner, tmp_path / "sicherung")
    ablage.plan_ablegen(2, haus(raeume=2))
    zurueckspielen(tmp_path / "sicherung", ordner)
    assert json.loads((ordner / "plan-main.json").read_text("utf-8"))["revision"] == 1
    geladen = a.Ablage(ordner).laden()
    # Der Plan ist der von damals, die Nummer eine, die es noch nicht gab.
    assert (geladen.building, geladen.revision) == (haus(raeume=1), 3)
    # Und sie bleibt es, solange niemand speichert.
    assert a.Ablage(ordner).laden().revision == 3


def test_der_hoechststand_liegt_im_ordner_des_hauses_und_nur_der_hoechste_bleibt(ablage, ordner):
    """Nur im Ordner ``haus3d``: Er geht mit in die Sicherung und kommt mit
    zurück - und das Zurückspielen ersetzt Dateien, die das Archiv kennt,
    löscht aber keine. Deshalb steht der Stand im **Namen** einer leeren
    Datei: Eine ältere Sicherung bringt eine Marke mit kleinerer Zahl
    zurück, die höhere bleibt daneben liegen."""
    for revision in (1, 2, 3, 7):
        ablage.plan_ablegen(revision, haus(raeume=revision))
    assert stand_marken(ordner) == ["hoechststand-7"]
    assert (ordner / "hoechststand-7").read_bytes() == b""
    assert stat.S_IMODE((ordner / "hoechststand-7").stat().st_mode) == 0o600
    # Eine alte Marke aus einem Archiv stört nicht; die nächste Speicherung räumt sie weg.
    (ordner / "hoechststand-2").write_bytes(b"")
    assert a.Ablage(ordner).laden().revision == 7
    ablage.plan_ablegen(8, haus())
    assert stand_marken(ordner) == ["hoechststand-8"]


def test_ein_plan_der_sich_nicht_lesen_laesst_faengt_nicht_wieder_bei_null_an(ordner):
    """Die Revision gilt auch über einer Datei, die kein Plan ist - aber nur,
    wenn sie eine nennt. Ohne sie zählte der Hub von vorn."""
    ordner.mkdir()
    (ordner / "plan-main.json").write_text('{"revision": 4, "building": ', "utf-8")
    (ordner / "hoechststand-6").write_bytes(b"")
    geladen = a.Ablage(ordner).laden()
    assert (geladen.building, geladen.revision, geladen.vollstaendig) == (p.leerer_plan(), 7, False)
    (ordner / "plan-main.json").write_text("[]", "utf-8")
    assert a.Ablage(ordner).laden().revision == 7


def test_ohne_marke_und_mit_marke_auf_gleicher_hoehe_bleibt_die_revision_wie_sie_ist(ablage, ordner):
    assert a.Ablage(ordner).laden().revision == 0
    ablage.plan_ablegen(5, haus())
    assert a.Ablage(ordner).laden().revision == 5
    # Ein Plan von früher, ohne dass es je eine Marke gab.
    (ordner / "hoechststand-5").unlink()
    assert a.Ablage(ordner).laden().revision == 5
    # Und ein Plan, der höher zählt als jede Marke (etwa von Hand gesetzt).
    ablage.plan_schreiben(9, haus())
    assert a.Ablage(ordner).laden().revision == 9


def test_der_hoechststand_wird_vor_dem_plan_geschrieben_und_scheitert_er_bleibt_der_plan_wie_er_war(
    ablage, ordner, monkeypatch
):
    """Stürbe der Hub dazwischen, läge die Marke vor dem Plan - das kostet
    eine übersprungene Nummer. Läge der Plan vor der Marke, könnte eine
    zurückgespielte Sicherung die Nummer ein zweites Mal vergeben."""
    ablage.plan_ablegen(1, haus(raeume=1))

    def voll(*_args):
        raise OSError(28, "No space left on device")

    with monkeypatch.context() as kaputt:
        kaputt.setattr(ablage, "stand_merken", voll)
        with pytest.raises(OSError):
            ablage.plan_ablegen(2, haus(raeume=2))
    geladen = a.Ablage(ordner).laden()
    assert (geladen.revision, geladen.building) == (1, haus(raeume=1))

    with monkeypatch.context() as kaputt:
        kaputt.setattr(ablage, "plan_schreiben", voll)
        with pytest.raises(OSError):
            ablage.plan_ablegen(2, haus(raeume=2))
    geladen = a.Ablage(ordner).laden()
    assert (geladen.revision, geladen.building) == (3, haus(raeume=1))


def test_ein_lesefehler_am_ordner_ist_kein_hoechststand_null(ablage, ordner, monkeypatch):
    ablage.plan_ablegen(4, haus())

    echt = Path.iterdir

    def iterdir(self):
        if self == ordner:
            raise PermissionError(13, "Permission denied", str(self))
        return echt(self)

    monkeypatch.setattr(Path, "iterdir", iterdir)
    with pytest.raises(PermissionError):
        a.Ablage(ordner).laden()


def test_ohne_ordner_merkt_sich_die_ablage_den_hoechststand_im_speicher():
    ablage = a.Ablage(None)
    ablage.plan_ablegen(3, haus())
    ablage.plan_schreiben(1, haus(raeume=2))
    assert ablage.laden().revision == 4


def test_die_revision_gilt_auch_ueber_einem_plan_der_nicht_stimmt(ordner):
    """Ein Tablet mit dem alten Stand soll merken, dass sich etwas geändert hat."""
    ordner.mkdir()
    (ordner / "plan-main.json").write_text('{"revision": 9, "building": {"floors": 1}}', "utf-8")
    assert a.Ablage(ordner).laden().revision == 9


@pytest.mark.parametrize("revision", ['"7"', "-1", "true", "1.5", "null"])
def test_eine_revision_die_keine_ist_zaehlt_als_null(ordner, revision):
    ordner.mkdir()
    (ordner / "plan-main.json").write_text(
        f'{{"revision": {revision}, "building": {json.dumps(haus())}}}', "utf-8"
    )
    geladen = a.Ablage(ordner).laden()
    assert (geladen.revision, geladen.building) == (0, haus())


def test_der_unlesbare_plan_wird_vor_dem_ersten_ueberschreiben_zur_seite_gelegt(ordner):
    ordner.mkdir()
    (ordner / "plan-main.json").write_text('{"revision": 4, "building": {"floors": 1}}', "utf-8")
    ablage = a.Ablage(ordner)
    ablage.laden()
    ablage.plan_schreiben(5, haus())
    assert json.loads((ordner / "plan-main.unlesbar.json").read_text("utf-8")) == {
        "revision": 4,
        "building": {"floors": 1},
    }
    # Nur dieses eine Mal: Der nächste Plan ist ein guter, den legt niemand weg.
    ablage.plan_schreiben(6, haus(raeume=2))
    assert json.loads((ordner / "plan-main.unlesbar.json").read_text("utf-8"))["revision"] == 4
    assert a.Ablage(ordner).laden().revision == 6


# ── Wiederherstellungspunkte ────────────────────────────────────────────


def punkt(kennung, zeit, plan=None, revision=1):
    return {"id": kennung, "revision": revision, "saved_at": zeit, "building": plan or haus()}


def test_je_wiederherstellungspunkt_liegt_eine_eigene_datei(ablage, ordner):
    """Lägen alle in einer Datei, schriebe jeder neue Punkt zwanzig Pläne neu."""
    ablage.punkt_schreiben(punkt("aaaaaaaaaaaa", 100.0))
    erste = (ordner / "verlauf" / "aaaaaaaaaaaa.json").stat().st_mtime_ns
    ablage.punkt_schreiben(punkt("bbbbbbbbbbbb", 200.0))
    assert sorted(d.name for d in (ordner / "verlauf").iterdir()) == [
        "aaaaaaaaaaaa.json", "bbbbbbbbbbbb.json",
    ]
    assert (ordner / "verlauf" / "aaaaaaaaaaaa.json").stat().st_mtime_ns == erste
    assert stat.S_IMODE((ordner / "verlauf" / "bbbbbbbbbbbb.json").stat().st_mode) == 0o600


def test_die_punkte_kommen_nach_ihrer_zeit_geordnet_zurueck_ohne_ihre_plaene(ablage, ordner):
    ablage.punkt_schreiben(punkt("cccccccccccc", 300.0, haus(raeume=3), revision=7))
    ablage.punkt_schreiben(punkt("aaaaaaaaaaaa", 100.0, haus("pic_abcd1234"), revision=2))
    ablage.punkt_schreiben(punkt("bbbbbbbbbbbb", 200.0))
    verlauf = a.Ablage(ordner).laden().verlauf
    assert [q.id for q in verlauf] == ["aaaaaaaaaaaa", "bbbbbbbbbbbb", "cccccccccccc"]
    assert verlauf[2].as_dict() == {
        "id": "cccccccccccc", "revision": 7, "saved_at": 300.0,
        "floors": 1, "rooms": 3, "furniture": 1,
    }
    # Welche Bilder ein Punkt braucht, weiss er - fürs Aufräumen.
    assert verlauf[0].bilder == {"pic_abcd1234"}


def test_der_plan_eines_punkts_wird_erst_gelesen_wenn_ihn_jemand_zurueckholt(ablage):
    ablage.punkt_schreiben(punkt("aaaaaaaaaaaa", 100.0, haus(raeume=4)))
    assert ablage.punkt_lesen("aaaaaaaaaaaa") == haus(raeume=4)
    assert ablage.punkt_lesen("gibtesnicht0") is None
    assert ablage.punkt_lesen("../plan-main") is None


@pytest.mark.parametrize(
    "inhalt",
    [
        '{"id": "anders", "revision": 1, "saved_at": 1, "building": {"floors": []}}',
        '{"id": "kaputt", "revision": 1, "saved_at": 1, "building": {"floors": 5}}',
        '{"id": "kaputt", "revision": "1", "saved_at": 1, "building": {"floors": []}}',
        '{"id": "kaputt", "revision": 1, "saved_at": "gestern", "building": {"floors": []}}',
        '{"id": "kaputt"',
    ],
)
def test_ein_punkt_auf_der_platte_der_nicht_stimmt_gilt_als_nicht_vorhanden(ordner, inhalt):
    (ordner / "verlauf").mkdir(parents=True)
    (ordner / "verlauf" / "kaputt.json").write_text(inhalt, "utf-8")
    ablage = a.Ablage(ordner)
    ablage.punkt_schreiben(punkt("aaaaaaaaaaaa", 100.0))
    geladen = ablage.laden()
    assert [q.id for q in geladen.verlauf] == ["aaaaaaaaaaaa"]
    assert ablage.punkt_lesen("kaputt") is None
    # Und aufgeräumt wird dann nicht: Welche Bilder er brauchte, weiss niemand.
    assert geladen.vollstaendig is False


def test_ein_punkt_laesst_sich_loeschen(ablage, ordner):
    ablage.punkt_schreiben(punkt("aaaaaaaaaaaa", 100.0))
    ablage.punkt_loeschen("aaaaaaaaaaaa")
    ablage.punkt_loeschen("aaaaaaaaaaaa")
    ablage.punkt_loeschen("../plan-main")
    assert list((ordner / "verlauf").iterdir()) == []


# ── Bilder ──────────────────────────────────────────────────────────────


def test_ein_bild_liegt_als_eigene_datei_unter_seiner_kennung(ablage, ordner):
    ablage.bild_schreiben("img_ab12cd34", BILD)
    datei = ordner / "bilder" / "img_ab12cd34.json"
    assert json.loads(datei.read_text("utf-8")) == {"data": BILD}
    assert stat.S_IMODE(datei.stat().st_mode) == 0o600
    assert ablage.bild_lesen("img_ab12cd34") == BILD
    assert ablage.bild_lesen("img_gibtsnicht") is None


def test_ein_bild_laesst_sich_ersetzen_und_loeschen(ablage, ordner):
    ablage.bild_schreiben("img_a", BILD)
    ablage.bild_schreiben("img_a", BILD + "AAAA")
    assert ablage.bild_lesen("img_a") == BILD + "AAAA"
    assert ablage.bild_loeschen("img_a") is True
    assert ablage.bild_loeschen("img_a") is False
    assert ablage.bild_lesen("img_a") is None
    assert ablage.bilder() == {}


@pytest.mark.parametrize("kennung", ["img_a\n", "../plan-main", "a/b", "", "x" * 65])
def test_eine_kennung_die_keine_ist_liest_und_loescht_nichts(ablage, ordner, kennung):
    ablage.plan_schreiben(1, haus())
    assert ablage.bild_lesen(kennung) is None
    assert ablage.bild_loeschen(kennung) is False
    assert (ordner / "plan-main.json").is_file()


@pytest.mark.parametrize(
    "inhalt",
    [
        '{"data": "data:image/svg+xml;base64,PHN2Zz4="}',
        '{"data": "data:text/html;base64,PGh0bWw+"}',
        '{"data": "javascript:alert(1)"}',
        '{"data": "data:image/png;base64,AAAA\\n"}',
        '{"data": 5}',
        '{"bild": "data:image/png;base64,AAAA"}',
        '["data:image/png;base64,AAAA"]',
        "kein json",
    ],
)
def test_ein_bild_auf_der_platte_dessen_inhalt_nicht_stimmt_gilt_als_nicht_vorhanden(
    ordner, inhalt
):
    """Was hier herausgeht, setzt die Oberfläche in ein ``<img>``."""
    (ordner / "bilder").mkdir(parents=True)
    (ordner / "bilder" / "img_fremd.json").write_text(inhalt, "utf-8")
    assert a.Ablage(ordner).bild_lesen("img_fremd") is None


def test_ein_bild_auf_der_platte_dessen_name_nicht_stimmt_gilt_als_nicht_vorhanden(ordner):
    (ordner / "bilder").mkdir(parents=True)
    gut = json.dumps({"data": BILD})
    (ordner / "bilder" / "img gut.json").write_text(gut, "utf-8")
    (ordner / "bilder" / "bild\n.json").write_text(gut, "utf-8")
    (ordner / "bilder" / ("x" * 65 + ".json")).write_text(gut, "utf-8")
    (ordner / "bilder" / "img_gut.json").write_text(gut, "utf-8")
    ablage = a.Ablage(ordner)
    ablage.laden()
    assert set(ablage.bilder()) == {"img_gut"}
    assert ablage.bild_lesen("img gut") is None
    assert ablage.bild_lesen("bild\n") is None
    assert ablage.bild_lesen("img_gut") == BILD


def test_die_groesse_jedes_bildes_steht_nach_dem_laden_wieder_da(ablage, ordner):
    ablage.bild_schreiben("img_a", BILD)
    ablage.bild_schreiben("img_b", BILD + "A" * 1000)
    assert ablage.bilder() == {"img_a": len(BILD), "img_b": len(BILD) + 1000}
    neu = a.Ablage(ordner)
    neu.laden()
    assert neu.bilder() == {"img_a": len(BILD), "img_b": len(BILD) + 1000}


def test_ein_bild_ueber_der_gesamtgrenze_passt_nicht_mehr_in_die_ablage(ablage, monkeypatch):
    """Die Grenze zählt über alle Bilder: Sie liegen in jeder Sicherung."""
    monkeypatch.setattr(p, "MAX_BILDER_GESAMT_ZEICHEN", 3 * len(BILD))
    for kennung in ("img_a", "img_b"):
        p.platz_pruefen(ablage.bilder(), kennung, len(BILD))
        ablage.bild_schreiben(kennung, BILD)
    p.platz_pruefen(ablage.bilder(), "img_c", len(BILD))
    with pytest.raises(p.PlanFehler) as fehler:
        p.platz_pruefen(ablage.bilder(), "img_c", len(BILD) + 1)
    assert fehler.value.code == "too_large"
    # Ein Bild ersetzen geht weiter - es zählt nur mit dem Unterschied.
    p.platz_pruefen(ablage.bilder(), "img_a", 2 * len(BILD))
    # Und ein gelöschtes macht Platz.
    ablage.bild_loeschen("img_b")
    p.platz_pruefen(ablage.bilder(), "img_c", 2 * len(BILD))


# ── Aufräumen ───────────────────────────────────────────────────────────


def test_ein_bild_das_noch_kein_plan_nennt_uebersteht_das_aufraeumen(ablage, ordner):
    """Die Oberfläche lädt ein Bild hoch, **bevor** sie den Plan speichert,
    der es nennt."""
    ablage.bild_schreiben("img_eben", BILD)
    assert ablage.aufraeumen(set()) == 0
    assert ablage.bild_lesen("img_eben") == BILD
    altern(ordner / "bilder" / "img_eben.json", 0.9)
    assert ablage.aufraeumen(set()) == 0
    assert ablage.bild_lesen("img_eben") == BILD


def test_ein_altes_bild_das_niemand_nennt_geht_weg(ablage, ordner):
    ablage.bild_schreiben("img_alt", BILD)
    ablage.bild_schreiben("img_gebraucht", BILD)
    altern(ordner / "bilder" / "img_alt.json", 2)
    altern(ordner / "bilder" / "img_gebraucht.json", 2)
    assert ablage.aufraeumen({"img_gebraucht"}) == 1
    assert ablage.bild_lesen("img_alt") is None
    assert ablage.bild_lesen("img_gebraucht") == BILD
    assert ablage.bilder() == {"img_gebraucht": len(BILD)}


def test_der_rest_eines_abgebrochenen_schreibens_geht_nach_einem_tag_mit(ablage, ordner):
    ablage.bild_schreiben("img_a", BILD)
    rest = ordner / "bilder" / "img_b.jsonx7k2.tmp"
    rest.write_text('{"data": "data:ima', "utf-8")
    assert ablage.aufraeumen({"img_a"}) == 0
    assert rest.exists()
    altern(rest, 2)
    assert ablage.aufraeumen({"img_a"}) == 1
    assert not rest.exists()
    assert ablage.bild_lesen("img_a") == BILD


def test_aufraeumen_fasst_nur_den_ordner_der_bilder_an(ablage, ordner):
    ablage.plan_schreiben(1, haus())
    ablage.punkt_schreiben(punkt("aaaaaaaaaaaa", 1.0))
    ablage.kennungen_schreiben({"demo.x": "light.demo_x"}, {})
    for datei in (ordner / "plan-main.json", ordner / "kennungen.json"):
        altern(datei, 30)
    altern(ordner / "verlauf" / "aaaaaaaaaaaa.json", 30)
    assert ablage.aufraeumen(set()) == 0
    assert (ordner / "plan-main.json").is_file()
    assert (ordner / "verlauf" / "aaaaaaaaaaaa.json").is_file()
    assert (ordner / "kennungen.json").is_file()


def test_die_bilder_des_zur_seite_gelegten_plans_nennt_das_laden_mit(ordner):
    """Der Plan liegt daneben, «für den, der ihn von Hand richten will» -
    räumte der nächste Start seine Bilder weg, käme er gerichtet mit
    grauen Rahmen und ohne Hintergrund zurück."""
    ordner.mkdir()
    # Eine Liste, die keine ist - sonst heiles JSON.
    (ordner / "plan-main.json").write_text(
        '{"revision": 4, "building": {"floors": [{"rooms": "keine Liste", '
        '"background": {"image_id": "img_hintergr1"}, '
        '"furniture": [{"pictures": [{"image": "pic_rahmen01"}]}]}]}}',
        "utf-8",
    )
    ablage = a.Ablage(ordner)
    assert ablage.laden().bilder_beiseite == set()
    ablage.plan_schreiben(5, haus())
    geladen = a.Ablage(ordner).laden()
    assert geladen.bilder_beiseite == {"img_hintergr1", "pic_rahmen01"}
    assert geladen.vollstaendig is True


@pytest.mark.parametrize(
    "inhalt",
    [
        # Der blosse Plan, wie ihn jemand von Hand ablegt: ohne die Hülle
        # {revision, building}.
        {
            "version": 1,
            "floors": [{"id": "eg", "rooms": [], "background": {"image_id": "img_hintergr1"}}],
        },
        # Die Hülle da, der Plan aber unter einem Namen, den der Hub nicht liest.
        {
            "revision": 4,
            "plan": {"floors": [{"id": "eg", "background": {"image_id": "img_hintergr1"}}]},
        },
    ],
    ids=["ohne_huelle", "unter_anderem_namen"],
)
def test_die_bilder_eines_plans_ohne_die_huelle_findet_das_laden_im_rohtext(ordner, inhalt):
    """Lesbares JSON, in dem ``building`` nichts hergibt: Hier kennt nur der
    Rohtext die Bilder. Ohne die Suche darin räumte der übernächste Start sie
    weg, und der Plan käme, wenn ihn jemand richtet, mit grauem Hintergrund
    zurück."""
    ordner.mkdir()
    (ordner / "plan-main.json").write_text(json.dumps(inhalt), "utf-8")
    ablage = a.Ablage(ordner)
    assert ablage.laden().vollstaendig is False
    ablage.plan_schreiben(5, haus())
    assert (ordner / "plan-main.unlesbar.json").is_file()
    geladen = a.Ablage(ordner).laden()
    assert geladen.bilder_beiseite == {"img_hintergr1"}
    assert geladen.vollstaendig is True


@pytest.mark.parametrize(
    "inhalt",
    [
        # Halb geschrieben, die Kennungen stehen noch da - die dahinter nicht.
        '{"revision": 4, "building": {"floors": [{"background": {"image_id": "img_hintergr1"}, '
        '"furniture": [{"frame_source": "pic_rahmen01"}], "rooms": [',
        # Abgeschnitten, bevor die erste Kennung kam.
        '{"revision": 4, "building": {"floors": [{"id": "eg", "rooms": [{"id": "r0"',
        # Gar kein JSON.
        "\x00\x01 irgendwas",
    ],
)
def test_ein_zur_seite_gelegter_plan_der_kein_json_mehr_ist_haelt_das_aufraeumen_an(
    ordner, caplog, inhalt
):
    """Aus einem Text, der nicht zu Ende geht, liest niemand, welche Bilder
    der Plan nannte: Was hinter der Bruchstelle stand, fehlt - und mit der
    Kennung im Rest wäre sein Bild zwei Starts später weg. Dieselbe Regel
    wie für den Plan selbst, solange er nicht zu lesen war."""
    ordner.mkdir()
    (ordner / "plan-main.json").write_text(inhalt, "utf-8")
    ablage = a.Ablage(ordner)
    ablage.laden()
    ablage.plan_schreiben(5, haus())
    assert (ordner / "plan-main.unlesbar.json").read_text("utf-8") == inhalt
    with caplog.at_level(logging.WARNING):
        geladen = a.Ablage(ordner).laden()
    assert geladen.vollstaendig is False
    assert any("haus3d ereignis=beiseite_kein_json" in z.getMessage() for z in caplog.records)
    # Das Haus selbst läuft weiter: Es ist nur die Fassung daneben.
    assert (geladen.revision, geladen.building) == (5, haus())
    # Und sie hält das Aufräumen weiter an, solange sie so daliegt.
    assert a.Ablage(ordner).laden().vollstaendig is False


def test_ein_zur_seite_gelegter_plan_der_nur_kein_plan_ist_haelt_das_aufraeumen_nicht_an(ordner):
    """Vollständig gelesen, nur eben nichts, das Bilder nennt: Dahinter
    steckt nichts Verlorenes."""
    ordner.mkdir()
    for inhalt in ("[]", '"x"', "{}", '{"building": null}'):
        (ordner / "plan-main.unlesbar.json").write_text(inhalt, "utf-8")
        geladen = a.Ablage(ordner).laden()
        assert geladen.vollstaendig is True, inhalt
        assert geladen.bilder_beiseite == set()


def test_eine_bildkennung_die_nicht_wie_eine_der_oberflaeche_aussieht_findet_das_laden_im_json(ordner):
    """Am Hintergrund darf jede gültige Kennung stehen - die findet nur,
    wer die Datei als Plan liest."""
    ordner.mkdir()
    (ordner / "plan-main.unlesbar.json").write_text(
        '{"revision": 4, "building": {"floors": [{"rooms": 5, '
        '"background": {"image_id": "eigenes.bild"}}]}}',
        "utf-8",
    )
    assert a.Ablage(ordner).laden().bilder_beiseite == {"eigenes.bild"}


def test_laesst_sich_der_zur_seite_gelegte_plan_nicht_lesen_wird_nicht_aufgeraeumt(
    ablage, ordner, monkeypatch, caplog
):
    """Welche Bilder er braucht, weiss dann niemand - das Haus selbst läuft
    aber weiter, es ist ja nur die Fassung daneben."""
    ablage.plan_schreiben(5, haus())
    (ordner / "plan-main.unlesbar.json").write_text('{"building": "img_hintergr1"}', "utf-8")
    sperren(monkeypatch, ordner / "plan-main.unlesbar.json")
    with caplog.at_level(logging.WARNING):
        geladen = a.Ablage(ordner).laden()
    assert (geladen.revision, geladen.building) == (5, haus())
    assert geladen.vollstaendig is False
    assert any("haus3d ereignis=beiseite_unlesbar" in z.getMessage() for z in caplog.records)


def test_der_rest_eines_abgebrochenen_schreibens_neben_plan_und_punkten_ist_nach_dem_start_weg(
    ablage, ordner
):
    """Stirbt der Hub zwischen Zwischendatei und Umbenennen (Stromausfall,
    kill -9), erlebt das Schreiben seine eigene Ausnahme nicht mehr, und
    «plan-main.json<zufall>.tmp» bleibt liegen. Im Ordner der Bilder geht
    so etwas nach einem Tag mit - hier nähme es nie jemand weg, und es läge
    in jeder Sicherung."""
    ablage.plan_schreiben(1, haus())
    ablage.punkt_schreiben(punkt("aaaaaaaaaaaa", 100.0))
    ablage.kennungen_schreiben({"demo.x": "light.demo_x"}, {})
    (ordner / "plan-main.unlesbar.json").write_text('{"revision": 0}', "utf-8")
    reste = [
        ordner / "plan-main.jsonabc.tmp",
        ordner / "kennungen.json_q1.tmp",
        ordner / "verlauf" / "aaaaaaaaaaaa.jsonxyz.tmp",
        # So nennt das Zurückspielen einer Sicherung seine Zwischendatei.
        ordner / "plan-main.json.tmp",
    ]
    for rest in reste:
        rest.write_text('{"revision": 2, "building": {"floo', "utf-8")
    neu = a.Ablage(ordner)
    geladen = neu.laden()
    assert neu.reste_wegraeumen() == len(reste)
    assert not any(rest.exists() for rest in reste)
    assert sorted(str(d.relative_to(ordner)) for d in ordner.rglob("*") if d.is_file()) == [
        "kennungen.json", "plan-main.json", "plan-main.unlesbar.json", "verlauf/aaaaaaaaaaaa.json",
    ]
    assert (geladen.revision, [q.id for q in geladen.verlauf]) == (1, ["aaaaaaaaaaaa"])
    # Ein zweites Mal ist nichts mehr da.
    assert neu.reste_wegraeumen() == 0


def test_was_keine_zwischendatei_ist_bleibt_beim_wegraeumen_der_reste_liegen(ablage, ordner):
    ablage.plan_schreiben(1, haus())
    ablage.bild_schreiben("img_a", BILD)
    bleibt = [
        ordner / "notiz.tmp",
        ordner / "plan-main.json.alt",
        ordner / "verlauf" / "liesmich.txt",
        # Im Ordner der Bilder gilt weiter die Frist von einem Tag.
        ordner / "bilder" / "img_b.jsonx7k2.tmp",
    ]
    (ordner / "verlauf").mkdir()
    for datei in bleibt:
        datei.write_text("x", "utf-8")
    (ordner / "ordner.json.tmp").mkdir()
    assert ablage.reste_wegraeumen() == 0
    assert all(datei.exists() for datei in bleibt)
    assert (ordner / "ordner.json.tmp").is_dir()


def test_reste_wegraeumen_ohne_ordner_ist_nichts(tmp_path):
    assert a.Ablage(tmp_path / "gibtesnicht").reste_wegraeumen() == 0
    assert a.Ablage(None).reste_wegraeumen() == 0


def test_aufraeumen_ohne_ordner_ist_nichts(ablage):
    assert ablage.aufraeumen({"img_a"}) == 0


def test_ein_ordner_der_sich_nicht_auflisten_laesst_haelt_das_wegraeumen_der_reste_nicht_an(
    ablage, ordner, monkeypatch, caplog
):
    """Ein Ordner, den jemand mit root angelegt hat (``verlauf/`` mit 0700,
    der Hub läuft als uid 1000), wirft beim Auflisten ``PermissionError``.
    Die Reste sind die Zugabe - der Start darf daran nicht scheitern, sonst
    bleibt eine vorgemerkte Umbenennung liegen und wird bei jedem Start
    wieder nicht vollzogen."""
    ablage.plan_schreiben(1, haus())
    ablage.punkt_schreiben(punkt("aaaaaaaaaaaa", 100.0))
    rest_oben = ordner / "plan-main.jsonabc.tmp"
    rest_unten = ordner / "verlauf" / "aaaaaaaaaaaa.jsonxyz.tmp"
    for rest in (rest_oben, rest_unten):
        rest.write_text('{"revision": 2, "building": {"floo', "utf-8")
    nicht_auflistbar(monkeypatch, ordner / "verlauf")
    with caplog.at_level(logging.WARNING):
        assert ablage.reste_wegraeumen() == 1
    # Was sich auflisten liess, wurde weggeräumt - der Rest erst, wenn es geht.
    assert not rest_oben.exists() and rest_unten.exists()
    assert any("haus3d ereignis=ordner_unlesbar" in z.getMessage() for z in caplog.records)
    monkeypatch.undo()
    assert ablage.reste_wegraeumen() == 1
    assert not rest_unten.exists()


def test_ein_rest_in_einem_ordner_der_sich_nicht_durchsuchen_laesst_haelt_das_wegraeumen_nicht_an(
    ablage, ordner, monkeypatch, caplog
):
    """Derselbe Ordner von root, nur auflistbar (0444): Die Namen sind da, aber
    ``is_file()`` darauf wirft unter Python 3.12 ``PermissionError`` - und der
    Dienst ruft das Wegräumen ohne Schutz, der Start bräche vor der
    Raumumbenennung ab, bei jedem Start von neuem."""
    ablage.plan_schreiben(1, haus())
    ablage.punkt_schreiben(punkt("aaaaaaaaaaaa", 100.0))
    rest_oben = ordner / "plan-main.jsonabc.tmp"
    rest_unten = ordner / "verlauf" / "aaaaaaaaaaaa.jsonxyz.tmp"
    for rest in (rest_oben, rest_unten):
        rest.write_text('{"revision": 2, "building": {"floo', "utf-8")
    nicht_durchsuchbar(monkeypatch, ordner / "verlauf")
    with caplog.at_level(logging.WARNING):
        assert ablage.reste_wegraeumen() == 1
    assert any("haus3d ereignis=ordner_unlesbar" in z.getMessage() for z in caplog.records)
    # Erst hinterher nachsehen: Im gesperrten Ordner wirft schon ``exists()``.
    monkeypatch.undo()
    # Was sich prüfen liess, wurde weggeräumt - der Rest erst, wenn es geht.
    assert not rest_oben.exists() and rest_unten.exists()
    assert ablage.reste_wegraeumen() == 1
    assert not rest_unten.exists()


def test_ein_ordner_der_bilder_der_sich_nicht_durchsuchen_laesst_haelt_das_aufraeumen_nicht_an(
    ablage, ordner, monkeypatch, caplog
):
    """Wie oben, für ``aufraeumen``. Gemeldet wird einmal je Ordner, nicht je
    Bild: Mit hundert Bildern stünde sonst bei jedem Start ein Hundert-Zeilen-Block
    im Log."""
    for kennung in ("img_alt", "img_alt2", "img_neu"):
        ablage.bild_schreiben(kennung, BILD)
    altern(ordner / "bilder" / "img_alt.json", 2)
    altern(ordner / "bilder" / "img_alt2.json", 2)
    nicht_durchsuchbar(monkeypatch, ordner / "bilder")
    with caplog.at_level(logging.WARNING):
        assert ablage.aufraeumen(set()) == 0
    meldungen = [z for z in caplog.records if "haus3d ereignis=ordner_unlesbar" in z.getMessage()]
    assert len(meldungen) == 1
    # Nichts ging weg - und sobald es sich durchsuchen lässt, wie gewohnt.
    monkeypatch.undo()
    assert ablage.bild_lesen("img_alt") == BILD
    assert ablage.aufraeumen(set()) == 2
    assert ablage.bild_lesen("img_neu") == BILD


def test_ein_verlauf_der_sich_nicht_auflisten_laesst_ist_kein_leerer_verlauf(
    ablage, ordner, monkeypatch, caplog
):
    """Die Punkte nennen Bilder, die der Plan längst nicht mehr nennt. Ein
    Verlauf, den man nicht lesen konnte, als leer zu führen hiesse, dass der
    Start sie als herrenlos wegräumt."""
    ablage.plan_schreiben(1, haus())
    ablage.punkt_schreiben(punkt("aaaaaaaaaaaa", 100.0, haus("pic_abcd1234")))
    nicht_auflistbar(monkeypatch, ordner / "verlauf")
    with caplog.at_level(logging.WARNING):
        geladen = a.Ablage(ordner).laden()
    assert geladen.vollstaendig is False
    assert geladen.verlauf == []
    assert any("haus3d ereignis=verlauf_unlesbar" in z.getMessage() for z in caplog.records)
    # Das Haus selbst läuft: Punkte sind die Zugabe.
    assert (geladen.revision, geladen.building) == (1, haus())
    monkeypatch.undo()
    geladen = a.Ablage(ordner).laden()
    assert geladen.vollstaendig is True
    assert [q.id for q in geladen.verlauf] == ["aaaaaaaaaaaa"]


def test_ein_ordner_der_bilder_der_sich_nicht_auflisten_laesst_haelt_das_aufraeumen_nicht_an(
    ablage, ordner, monkeypatch, caplog
):
    ablage.bild_schreiben("img_alt", BILD)
    altern(ordner / "bilder" / "img_alt.json", 2)
    nicht_auflistbar(monkeypatch, ordner / "bilder")
    with caplog.at_level(logging.WARNING):
        assert ablage.aufraeumen(set()) == 0
    assert any("haus3d ereignis=ordner_unlesbar" in z.getMessage() for z in caplog.records)
    # Nichts ging weg - und sobald es sich auflisten lässt, wie gewohnt.
    monkeypatch.undo()
    assert ablage.bild_lesen("img_alt") == BILD
    assert ablage.aufraeumen(set()) == 1


# ── Kennbuch ────────────────────────────────────────────────────────────


def test_kennbuch_und_vorgemerkte_raeume_liegen_in_kennungen_json(ablage, ordner):
    ablage.kennungen_schreiben(
        {"demo.switch_coffee": "switch.demo_switch_coffee"}, {"Büro": "Arbeitszimmer"}
    )
    assert json.loads((ordner / "kennungen.json").read_text("utf-8")) == {
        "geraete": {"demo.switch_coffee": "switch.demo_switch_coffee"},
        "raeume_offen": {"Büro": "Arbeitszimmer"},
    }
    geladen = a.Ablage(ordner).laden()
    assert geladen.kennbuch == {"demo.switch_coffee": "switch.demo_switch_coffee"}
    assert geladen.raeume_offen == {"Büro": "Arbeitszimmer"}


@pytest.mark.parametrize(
    "inhalt",
    ["kaputt", "[]", '{"geraete": [], "raeume_offen": 5}', '{"geraete": {"a": 1, "": "x", "b": ""}}'],
)
def test_ein_kennbuch_das_nicht_stimmt_ist_ein_leeres(ordner, inhalt):
    ordner.mkdir()
    (ordner / "kennungen.json").write_text(inhalt, "utf-8")
    geladen = a.Ablage(ordner).laden()
    assert geladen.kennbuch == {} and geladen.raeume_offen == {}
    # Am Plan ändert das nichts - aufgeräumt werden darf trotzdem.
    assert geladen.vollstaendig is True


# ── Ohne Datendatei ─────────────────────────────────────────────────────


def test_ohne_ordner_lebt_alles_im_speicher(tmp_path, monkeypatch):
    """So legt kein Test, der seine Konfiguration von Hand baut, Dateien
    neben sich ab."""
    monkeypatch.chdir(tmp_path)
    ablage = a.Ablage(None)
    assert ablage.im_speicher is True
    assert ablage.laden().building == p.leerer_plan()
    ablage.plan_schreiben(2, haus("pic_abcd1234"))
    ablage.punkt_schreiben(punkt("aaaaaaaaaaaa", 100.0, haus(raeume=2)))
    ablage.bild_schreiben("pic_abcd1234", BILD)
    ablage.bild_schreiben("img_verwaist", BILD)
    ablage.kennungen_schreiben({"demo.x": "light.demo_x"}, {"A": "B"})
    geladen = ablage.laden()
    assert (geladen.revision, geladen.building) == (2, haus("pic_abcd1234"))
    assert [q.id for q in geladen.verlauf] == ["aaaaaaaaaaaa"]
    assert geladen.kennbuch == {"demo.x": "light.demo_x"}
    assert geladen.raeume_offen == {"A": "B"}
    assert ablage.punkt_lesen("aaaaaaaaaaaa") == haus(raeume=2)
    assert ablage.bild_lesen("pic_abcd1234") == BILD
    assert ablage.bilder() == {"pic_abcd1234": len(BILD), "img_verwaist": len(BILD)}
    # Aufräumen: nichts Junges, und nach zwei Tagen nur das Verwaiste.
    assert ablage.aufraeumen({"pic_abcd1234"}) == 0
    assert ablage.aufraeumen({"pic_abcd1234"}, jetzt=time.time() + 2 * TAG) == 1
    assert ablage.bilder() == {"pic_abcd1234": len(BILD)}
    ablage.punkt_loeschen("aaaaaaaaaaaa")
    assert ablage.laden().verlauf == []
    assert ablage.bild_loeschen("pic_abcd1234") is True
    assert list(tmp_path.iterdir()) == []


def test_ein_ordner_auf_der_platte_ist_kein_speicherbetrieb(ablage):
    assert ablage.im_speicher is False


# ── Bildschirme (Punkt 787) ─────────────────────────────────────────────


EINSTELLUNG = {"bildschirme": {"tv1": {"quelle": {"art": "aus"}, "regeln": []}}}


def test_die_einstellung_der_bildschirme_liegt_in_einer_eigenen_datei_mit_0600_und_kommt_zurueck(ablage, ordner):
    assert ablage.bildschirme_lesen() is None
    ablage.bildschirme_schreiben(EINSTELLUNG)
    datei = ordner / "bildschirme.json"
    assert stat.S_IMODE(datei.stat().st_mode) == 0o600
    assert a.Ablage(ordner).bildschirme_lesen() == EINSTELLUNG


def test_die_bildschirme_ruehren_den_plan_nicht_an_und_der_plan_nicht_die_bildschirme(ablage, ordner):
    ablage.plan_schreiben(3, haus())
    vorher = (ordner / "plan-main.json").read_bytes()
    ablage.bildschirme_schreiben(EINSTELLUNG)
    assert (ordner / "plan-main.json").read_bytes() == vorher
    ablage.plan_schreiben(4, haus())
    assert a.Ablage(ordner).bildschirme_lesen() == EINSTELLUNG


def test_die_datei_der_bildschirme_reist_mit_der_sicherung_und_wird_beim_wegraeumen_nicht_angefasst(ablage, ordner):
    ablage.bildschirme_schreiben(EINSTELLUNG)
    assert archivname_erlaubt("haus3d/bildschirme.json")
    (ordner / "bildschirme.json_q1.tmp").write_text("{", "utf-8")
    assert ablage.reste_wegraeumen() == 1
    assert (ordner / "bildschirme.json").exists()


def test_eine_unlesbare_datei_der_bildschirme_gilt_als_nicht_eingestellt(ablage, ordner):
    ordner.mkdir(parents=True)
    (ordner / "bildschirme.json").write_text("{kaputt", "utf-8")
    assert ablage.bildschirme_lesen() is None


def test_ohne_ordner_haelt_die_ablage_die_einstellung_im_speicher():
    ablage = a.Ablage(None)
    assert ablage.bildschirme_lesen() is None
    ablage.bildschirme_schreiben(EINSTELLUNG)
    assert ablage.bildschirme_lesen() == EINSTELLUNG
