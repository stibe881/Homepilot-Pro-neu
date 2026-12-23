"""Das Hintergrundbild der Startseite (Punkt 800): Ablage und Schnittstelle."""

import base64
from pathlib import Path

from fastapi.testclient import TestClient

from homepilot.api import create_app
from homepilot.core import hintergrundbild
from homepilot.core.hub import Hub

from .conftest import make_config

JPEG = b"\xff\xd8\xff\xe0 Landschaft"
PNG = b"\x89PNG\r\n\x1a\n Landschaft"


def uri(inhalt: bytes, typ: str = "image/jpeg") -> str:
    return f"data:{typ};base64," + base64.b64encode(inhalt).decode()


def haus(tmp_path):
    return Hub(
        make_config(
            token="geheim",
            data_file=str(tmp_path / "homepilot-data.json"),
            users=[
                {"name": "Stefan", "role": "besitzer", "token": "t-stefan"},
                {"name": "Livia", "role": "bewohner", "token": "t-livia"},
                {"name": "Besuch", "role": "gast", "token": "t-gast"},
            ],
        )
    )


# ── Die Ablage ─────────────────────────────────────────────────────────────


def test_ohne_datendatei_gibt_es_keinen_ort_und_kein_bild():
    assert hintergrundbild.ordner(None) is None
    assert hintergrundbild.pfad(None) is None
    assert hintergrundbild.stand(None) is None
    assert hintergrundbild.loeschen(None) is False


def test_das_bild_liegt_neben_der_datendatei_in_einem_eigenen_ordner(tmp_path):
    ort = hintergrundbild.ordner(str(tmp_path / "homepilot-data.json"))
    assert ort == tmp_path / "hintergrund"
    # Nicht bei den Zimmerfotos: Dort räumt `aufraeumen` alles weg, was zu
    # keinem Zimmer gehört - ein Hintergrundbild dort wäre beim nächsten Start weg.
    assert ort != tmp_path / "raumbilder"


def test_ein_neues_bild_nimmt_das_alte_in_anderem_format_mit(tmp_path):
    ort = tmp_path / "hintergrund"
    hintergrundbild.schreiben(ort, PNG, ".png")
    hintergrundbild.schreiben(ort, JPEG, ".jpg")
    assert sorted(p.name for p in ort.iterdir()) == ["startseite.jpg"]
    assert hintergrundbild.pfad(ort).read_bytes() == JPEG
    assert hintergrundbild.medientyp(hintergrundbild.pfad(ort)) == "image/jpeg"


def test_stand_ist_der_zeitstempel_der_datei_und_loeschen_meldet_ob_es_eines_gab(tmp_path):
    ort = tmp_path / "hintergrund"
    assert hintergrundbild.stand(ort) is None
    hintergrundbild.schreiben(ort, JPEG, ".jpg")
    assert isinstance(hintergrundbild.stand(ort), int)
    assert hintergrundbild.loeschen(ort) is True
    assert hintergrundbild.loeschen(ort) is False
    assert hintergrundbild.stand(ort) is None


# ── Die Schnittstelle ──────────────────────────────────────────────────────


def test_setzen_holen_und_entfernen(tmp_path):
    with TestClient(create_app(haus(tmp_path))) as client:
        stefan = {"Authorization": "Bearer t-stefan"}
        assert client.get("/api/hintergrund", headers=stefan).json() == {"stand": None}
        assert client.get("/api/hintergrund/image", headers=stefan).status_code == 404

        antwort = client.put("/api/hintergrund", json={"image": uri(JPEG)}, headers=stefan)
        assert antwort.status_code == 200
        # Der neue Stand reist mit: Die App muss nicht gleich noch einmal fragen.
        assert isinstance(antwort.json()["stand"], int)
        assert client.get("/api/hintergrund", headers=stefan).json()["stand"] == antwort.json()["stand"]

        bild = client.get("/api/hintergrund/image", headers=stefan)
        assert bild.status_code == 200
        assert bild.headers["content-type"] == "image/jpeg"
        assert bild.content == JPEG
        assert "immutable" in bild.headers["cache-control"]

        weg = client.delete("/api/hintergrund", headers=stefan).json()
        assert weg["removed"] is True and weg["stand"] is None
        assert client.get("/api/hintergrund/image", headers=stefan).status_code == 404


def test_ein_png_kommt_als_png_zurueck(tmp_path):
    with TestClient(create_app(haus(tmp_path))) as client:
        stefan = {"Authorization": "Bearer t-stefan"}
        client.put("/api/hintergrund", json={"image": uri(PNG, "image/png")}, headers=stefan)
        assert client.get("/api/hintergrund/image", headers=stefan).headers["content-type"] == "image/png"


def test_das_bild_ist_auch_mit_dem_token_in_der_adresse_zu_holen(tmp_path):
    """So fragt die App: Ein Bild-Element kann keinen Kopf mitschicken."""
    with TestClient(create_app(haus(tmp_path))) as client:
        client.put(
            "/api/hintergrund", json={"image": uri(JPEG)}, headers={"Authorization": "Bearer t-stefan"}
        )
        assert client.get("/api/hintergrund/image?token=t-livia").status_code == 200
        assert client.get("/api/hintergrund/image?token=falsch").status_code == 401


def test_wer_hier_wohnt_darf_es_setzen_ein_gast_nur_ansehen(tmp_path):
    with TestClient(create_app(haus(tmp_path))) as client:
        livia = {"Authorization": "Bearer t-livia"}
        gast = {"Authorization": "Bearer t-gast"}
        assert client.put("/api/hintergrund", json={"image": uri(JPEG)}, headers=livia).status_code == 200
        assert client.put("/api/hintergrund", json={"image": uri(JPEG)}, headers=gast).status_code == 403
        assert client.delete("/api/hintergrund", headers=gast).status_code == 403
        # Ansehen darf er: Die Startseite zeigt es allen.
        assert client.get("/api/hintergrund/image", headers=gast).status_code == 200
        assert client.get("/api/hintergrund").status_code == 401


def test_ein_kaputtes_oder_zu_grosses_bild_sagt_was_fehlt(tmp_path):
    with TestClient(create_app(haus(tmp_path))) as client:
        stefan = {"Authorization": "Bearer t-stefan"}
        falsch = client.put("/api/hintergrund", json={"image": "https://example.com/a.jpg"}, headers=stefan)
        assert falsch.status_code == 400 and "data-URI" in falsch.json()["detail"]
        gross = client.put(
            "/api/hintergrund", json={"image": uri(b"\xff\xd8" + b"0" * 2_100_000)}, headers=stefan
        )
        assert gross.status_code == 400 and "KB" in gross.json()["detail"]
        # Nichts davon hat ein Bild hinterlassen.
        assert client.get("/api/hintergrund", headers=stefan).json() == {"stand": None}


def test_ohne_datendatei_sagt_der_hub_warum_er_kein_bild_ablegt():
    hub = Hub(make_config(token="geheim", users=[{"name": "S", "role": "besitzer", "token": "t"}]))
    with TestClient(create_app(hub)) as client:
        antwort = client.put(
            "/api/hintergrund", json={"image": uri(JPEG)}, headers={"Authorization": "Bearer t"}
        )
        assert antwort.status_code == 503 and "Datendatei" in antwort.json()["detail"]


def test_das_hintergrundbild_wird_nicht_von_den_zimmerfotos_weggeraeumt(tmp_path):
    """`raumbilder.aufraeumen` wirft jede Datei weg, die zu keinem Zimmer gehört."""
    from homepilot.core import raumbilder

    with TestClient(create_app(haus(tmp_path))) as client:
        stefan = {"Authorization": "Bearer t-stefan"}
        client.put("/api/hintergrund", json={"image": uri(JPEG)}, headers=stefan)
    ordner = hintergrundbild.ordner(str(tmp_path / "homepilot-data.json"))
    raumbilder.aufraeumen(raumbilder.ordner(str(tmp_path / "homepilot-data.json")), [])
    assert isinstance(Path(hintergrundbild.pfad(ordner)), Path)
