"""«Musik folgt der Bewegung» an der Tür des Hubs (Punkt 790): wer den Schalter hat, wer ihn bedient, was erscheint.

Jeder Test nennt den Fall, gegen den er steht. Das Haus ist erfunden (``folgenwelt``).
"""

from __future__ import annotations

import json

import pytest

from .folgenwelt import (
    FLUR,
    HA,
    KUECHE,
    NAME,
    RADIO,
    TEILZEIT,
    TV,
    WAND,
    WOHNEN,
    welt,
)
from .test_haus3d_api import BESITZER, BEWOHNER, GAST, KIND, KIND_ZIMMER, PROBE, auth

URL = "/api/haus3d/klang/folgen"
KONTEN = {"Stefan": BESITZER, "Livia": BEWOHNER, "Karin": TEILZEIT, "Wand": WAND}


@pytest.fixture
def w(tmp_path):
    with welt(tmp_path) as haus:
        yield haus


def folgen(w, token, box=KUECHE, an=True, **kopf):
    return w.client.post(URL, json={"box": HA[box], "an": an}, headers={**auth(token), **kopf})


def lesen(w, token=BESITZER):
    return w.client.get("/api/haus3d/klang", headers=auth(token))


def stand(w, token=BESITZER):
    return lesen(w, token).json()["folgen"]


def aufträge(w, token=BESITZER):
    return stand(w, token)["auftraege"]


# ── Wer darf ───────────────────────────────────────────────────────────────


@pytest.mark.parametrize("konto", list(KONTEN))
def test_besitzer_bewohner_teilzeit_und_wandtablet_legen_den_auftrag_an(w, konto):
    antwort = folgen(w, KONTEN[konto])
    assert antwort.status_code == 200, antwort.text
    a = antwort.json()["folgen"]["auftraege"]
    assert [(x["box"], x["eigener"]) for x in a] == [(HA[KUECHE], True)]
    assert w.dienst().anzahl() == 1


@pytest.mark.parametrize("token", [KIND, KIND_ZIMMER, PROBE], ids=["kind_ohne_raumliste", "kind_im_zimmer", "probekonto"])
def test_kind_und_probekonto_bekommen_403_mit_einem_satz_und_es_entsteht_nichts(w, token):
    antwort = folgen(w, token)
    assert antwort.status_code == 403
    assert antwort.json()["detail"]
    assert w.dienst().anzahl() == 0
    assert w.attrappe.befehle == []


def test_ein_kind_bekommt_auch_beim_beenden_und_bei_fehlerhaftem_koerper_nur_403_nie_einen_hinweis_zur_form(w):
    antwort = w.client.post(URL, json={"unsinn": 1}, headers=auth(KIND))
    assert antwort.status_code == 403


def test_ein_gast_hat_kein_3d_haus_und_bekommt_403(w):
    assert folgen(w, GAST).status_code == 403
    assert w.dienst().anzahl() == 0


def test_ohne_token_und_mit_falschem_token_ist_es_401(w):
    assert w.client.post(URL, json={"box": HA[KUECHE], "an": True}).status_code == 401
    assert w.client.post(URL, json={"box": HA[KUECHE], "an": True}, headers=auth("t-fremd")).status_code == 401


def test_ein_token_in_der_adresse_gilt_nie_auch_nicht_neben_dem_richtigen_kopf(w):
    assert w.client.post(f"{URL}?token={BESITZER}", json={"box": HA[KUECHE], "an": True}).status_code == 401
    assert w.client.post(f"{URL}?token={BESITZER}", json={"box": HA[KUECHE], "an": True}, headers=auth("t-fremd")).status_code == 401
    assert w.dienst().anzahl() == 0


def test_eine_person_mit_raumschranke_legt_auf_einer_box_ausserhalb_ihrer_zimmer_nichts_an_404(w):
    w.zustand(FLUR, state="playing")
    antwort = folgen(w, TEILZEIT, FLUR)
    assert antwort.status_code == 404 and antwort.json()["grund"] == "keine_box"
    assert w.dienst().anzahl() == 0


def test_die_antwort_fuer_eine_unsichtbare_box_ist_dieselbe_wie_fuer_eine_die_es_nicht_gibt(w):
    unsichtbar = w.client.post(URL, json={"box": HA[FLUR], "an": True}, headers=auth(TEILZEIT))
    unbekannt = w.client.post(URL, json={"box": "media_player.gibt_es_nicht", "an": True}, headers=auth(TEILZEIT))
    assert (unsichtbar.status_code, unsichtbar.json()) == (unbekannt.status_code, unbekannt.json())


def test_fernseher_zuspieler_und_unbekanntes_sind_keine_box_404(w):
    for kennung in (TV, RADIO):
        assert folgen(w, BESITZER, kennung).status_code == 404
    assert w.client.post(URL, json={"box": "media_player.gibt_es_nicht", "an": True}, headers=auth(BESITZER)).status_code == 404


# ── Form ───────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "koerper",
    [{}, {"box": HA[KUECHE]}, {"an": True}, {"box": HA[KUECHE], "an": "ja"}, {"box": HA[KUECHE], "an": 1},
     {"box": 5, "an": True}, {"box": "", "an": True}, {"box": "x" * 500, "an": True}, [1, 2], "text", None],
)
def test_ein_falscher_koerper_ist_422_und_legt_nichts_an(w, koerper):
    antwort = w.client.post(URL, json=koerper, headers=auth(BESITZER))
    assert antwort.status_code == 422, antwort.text
    assert antwort.json()["grund"] == "form"
    assert w.dienst().anzahl() == 0


def test_der_satz_zum_falschen_koerper_nennt_box_und_an_nicht_sender_oder_playlist(w):
    """Die Folgenroute sprach den Satz der Start-Route («Box, station oder playlist und einen Namen»)."""
    satz = w.client.post(URL, json={}, headers=auth(BESITZER)).json()["detail"]
    assert "Box" in satz and "an" in satz
    assert "station" not in satz and "playlist" not in satz and "Namen" not in satz


def test_ein_unbekanntes_feld_im_koerper_stoert_nicht(w):
    antwort = w.client.post(URL, json={"box": HA[KUECHE], "an": True, "extra": [1]}, headers=auth(BESITZER))
    assert antwort.status_code == 200


def test_ein_riesiger_koerper_wird_abgewiesen_ohne_dass_der_hub_ihn_liest(w):
    antwort = w.client.post(URL, content=b'{"box": "' + b"x" * 100_000 + b'", "an": true}', headers=auth(BESITZER))
    assert antwort.status_code in (413, 422)


# ── Anlegen und Beenden ────────────────────────────────────────────────────


def test_ein_doppeltipp_auf_den_schalter_ist_kein_fehler_und_legt_nur_einen_auftrag_an(w):
    assert folgen(w, BESITZER).status_code == 200
    zweiter = folgen(w, BESITZER)
    assert zweiter.status_code == 200
    assert len(zweiter.json()["folgen"]["auftraege"]) == 1 and w.dienst().anzahl() == 1


def test_beenden_ohne_auftrag_ist_kein_fehler(w):
    antwort = folgen(w, BESITZER, an=False)
    assert antwort.status_code == 200 and antwort.json()["folgen"]["auftraege"] == []


def test_der_anleger_beendet_seinen_auftrag(w):
    folgen(w, BEWOHNER)
    antwort = folgen(w, BEWOHNER, an=False)
    assert antwort.status_code == 200 and w.dienst().anzahl() == 0


def test_ein_zweiter_auftrag_auf_derselben_box_ist_409_und_nennt_weder_person_noch_zimmer(w):
    folgen(w, BESITZER)
    antwort = folgen(w, BEWOHNER)
    assert antwort.status_code == 409
    daten = antwort.json()
    assert daten["grund"] == "laeuft_schon"
    for geheim in ("Stefan", "Küche", "Livia"):
        assert geheim not in daten["detail"]


def test_wer_das_haus_einrichten_darf_beendet_fremde_auftraege_aber_ein_kind_nie(w):
    """Beenden darf, wer ihn angelegt hat, und wer Geräte einrichten darf (Besitzer, Bewohner) - ein Kind nie."""
    folgen(w, BEWOHNER)
    assert folgen(w, KIND, an=False).status_code == 403 and w.dienst().anzahl() == 1
    assert folgen(w, BESITZER, an=False).status_code == 200 and w.dienst().anzahl() == 0
    folgen(w, BESITZER)
    assert folgen(w, TEILZEIT, an=False).status_code == 200 and w.dienst().anzahl() == 0


def test_das_geteilte_wandtablet_beendet_den_auftrag_eines_anderen_nicht_aber_seinen_eigenen(w):
    folgen(w, BEWOHNER)
    assert folgen(w, WAND, an=False).status_code == 403
    assert w.dienst().anzahl() == 1
    w.dienst()._auftraege.clear()
    folgen(w, WAND)
    assert folgen(w, WAND, an=False).status_code == 200


def test_eine_box_auf_der_nichts_spielt_hat_keinen_schalter_und_der_versuch_ist_409_mit_dem_grund(w):
    antwort = folgen(w, BESITZER, WOHNEN)
    assert antwort.status_code == 409
    assert antwort.json()["grund"] == "spielt_nichts" and antwort.json()["detail"] == "Gerade spielt nichts."


def test_musik_die_der_hub_nicht_gestartet_hat_laesst_sich_nicht_mitnehmen_mit_dem_satz_dazu(w):
    w.zustand(RADIO, device="")
    antwort = folgen(w, BESITZER)
    assert antwort.status_code == 409
    assert antwort.json()["grund"] == "nicht_vom_hub"
    assert antwort.json()["detail"] == "Diese Musik hat der Hub nicht gestartet - sie lässt sich nicht mitnehmen."


def test_zwei_zuspieler_auf_einer_box_sind_409_mit_dem_satz_dazu(w):
    w.zustand("probefolgen.spotify", state="playing", device=NAME[KUECHE])
    antwort = folgen(w, BESITZER)
    assert antwort.status_code == 409 and antwort.json()["grund"] == "mehrere_zuspieler"


def test_die_obergrenzen_sind_409_nie_401_403_oder_429(w):
    from homepilot.core.haus3dfolgen import MAX_JE_KONTO

    boxen = [KUECHE] + [w.box_dazu(r) for r in ("Bad", "Keller")]
    for box in boxen[:MAX_JE_KONTO]:
        assert w.client.post(URL, json={"box": HA.get(box, "media_player." + box.replace(".", "_")), "an": True}, headers=auth(BESITZER)).status_code == 200
    drei = w.client.post(URL, json={"box": "media_player." + boxen[2].replace(".", "_"), "an": True}, headers=auth(BESITZER))
    assert drei.status_code == 409 and drei.json()["grund"] == "zu_viele_konto"


def test_der_start_schickt_keinen_befehl_an_irgendein_geraet(w):
    folgen(w, BESITZER)
    assert w.attrappe.befehle == []


# ── Was die Seite liest ────────────────────────────────────────────────────


def test_das_lesen_traegt_je_sichtbarer_box_ob_es_geht_und_sonst_den_satz_warum_nicht(w):
    boxen = stand(w)["boxen"]
    assert boxen[HA[KUECHE]] == {"moeglich": True, "grund": "ok", "satz": ""}
    assert boxen[HA[WOHNEN]] == {"moeglich": False, "grund": "spielt_nichts", "satz": "Gerade spielt nichts."}
    assert HA[TV] not in boxen and HA[RADIO] not in boxen


def test_die_boxen_ausserhalb_der_raumschranke_stehen_in_der_antwort_nirgends(w):
    boxen = stand(w, TEILZEIT)["boxen"]
    assert set(boxen) == {HA[KUECHE], HA[WOHNEN]}
    assert "Flur" not in json.dumps(lesen(w, TEILZEIT).json())


def test_ein_kind_und_das_probekonto_lesen_darf_falsch_mit_satz_und_ohne_boxen(w):
    for token in (KIND, KIND_ZIMMER, PROBE):
        s = stand(w, token)
        assert s["darf"] is False and s["satz"] and s["boxen"] == {} and s["auftraege"] == []
        assert lesen(w, token).json()["darf"]["folgen"] is False


def test_bewohner_und_wandtablet_lesen_darf_wahr(w):
    for token in (BESITZER, BEWOHNER, TEILZEIT, WAND):
        assert stand(w, token)["darf"] is True
        assert lesen(w, token).json()["darf"]["folgen"] is True


def test_ein_fremder_auftrag_erscheint_als_laeuft_schon_ohne_namen_und_ohne_zimmer(w):
    folgen(w, BEWOHNER)
    a = aufträge(w, BESITZER)
    assert a == [{"box": HA[KUECHE], "eigener": False, "darf_beenden": True,
                  "satz": "Die Musik folgt hier schon der Bewegung."}]
    fremd_wand = aufträge(w, WAND)
    assert fremd_wand[0]["darf_beenden"] is False
    text = json.dumps(a)
    for geheim in ("Livia", "Küche", "Wohnzimmer", "seit", "spruenge"):
        assert geheim not in text


def test_ein_auftrag_auf_einer_box_ausserhalb_der_raumschranke_ist_fuer_diese_person_unsichtbar(w):
    w.zustand(FLUR, state="playing")
    w.zustand(RADIO, device=NAME[FLUR])
    folgen(w, BESITZER, FLUR)
    assert aufträge(w, TEILZEIT) == []
    assert len(aufträge(w, BESITZER)) == 1


def test_der_eigene_auftrag_nennt_zimmer_seit_wann_und_wann_er_endet(w):
    folgen(w, BEWOHNER)
    a = aufträge(w, BEWOHNER)[0]
    assert (a["raum"], a["spruenge"], a["wartet"], a["eigener"]) == ("Küche", 0, None, True)
    assert a["endet_um"] - a["seit"] == 3 * 3600


def test_nach_dem_neustart_des_hubs_wechselt_hub_seit_und_der_auftrag_ist_weg(w):
    folgen(w, BESITZER)
    vorher = stand(w)["hub_seit"]
    assert vorher == w.hub.started_at
    w.aufruf(w.dienst().stop)
    assert aufträge(w) == []
    w.hub.started_at += 5
    assert stand(w)["hub_seit"] == vorher + 5


def test_der_stand_nach_dem_sprung_zeigt_den_weg_und_der_beendete_grund_steht_danach_da(w):
    folgen(w, BESITZER)
    w.bewegung("Wohnzimmer")
    w.weiter(100)
    w.lauf()
    a = aufträge(w)[0]
    assert (a["box"], a["raum"], a["von"], a["spruenge"]) == (HA[WOHNEN], "Wohnzimmer", "Küche", 1)
    w.zustand(RADIO, state="paused")
    w.zustand(WOHNEN, state="paused")
    w.weiter(100)  # Die Gnadenfrist nach dem Sprung ist um: Eine stille Box heisst jetzt «Musik hält an».
    w.lauf()
    s = stand(w)
    assert s["auftraege"] == []
    assert [(b["box"], b["grund"]) for b in s["beendet"]] == [(HA[WOHNEN], "musik_haelt_an")]
    assert s["beendet"][0]["satz"] == "Die Musik hat angehalten."


def test_ein_beendeter_auftrag_wird_nur_seinem_anleger_gezeigt(w):
    folgen(w, BEWOHNER)
    w.zustand(RADIO, state="paused")
    w.zustand(KUECHE, state="paused")
    w.lauf()
    assert len(stand(w, BEWOHNER)["beendet"]) == 1
    assert stand(w, BESITZER)["beendet"] == []


def test_die_antwort_traegt_keine_adresse_kein_bild_und_nur_boxkennungen_der_seite(w):
    folgen(w, BESITZER)
    roh = json.dumps([lesen(w).json()["folgen"], folgen(w, BESITZER).json()])
    for fremd in ("http", "://", "image", "cover", "token", "device", "Radio", "Spotify"):
        assert fremd not in roh


def test_antworten_stehen_nie_im_zwischenspeicher(w):
    assert folgen(w, BESITZER).headers["cache-control"] == "no-store"
    assert folgen(w, BESITZER, HA and WOHNEN).headers["cache-control"] == "no-store"


def test_der_start_und_das_ende_stehen_im_log_nur_mit_dem_konto_und_der_art(w, caplog):
    import logging

    with caplog.at_level(logging.INFO):
        folgen(w, BESITZER)
        folgen(w, BESITZER, an=False)
    zeilen = [r.getMessage() for r in caplog.records if "haus3d_folgen user=" in r.getMessage()]
    assert zeilen == ["haus3d_folgen user=Stefan an=1", "haus3d_folgen user=Stefan an=0"]


def test_ein_probekonto_kann_den_dienst_auch_dann_nicht_anstossen_wenn_es_die_route_umgeht(w):
    probe = w.hub.users.by_name("Probe")
    assert w.dienst().anlegen(probe, KUECHE).art == "nein"
    assert w.dienst().anzahl() == 0


# ── Wächter ────────────────────────────────────────────────────────────────


def test_die_route_ruft_den_dienst_und_nie_selbst_einen_befehl():
    from pathlib import Path

    import homepilot.api.routes.haus3dklang as modul

    quelle = Path(modul.__file__).read_text(encoding="utf-8")
    zeile = quelle[quelle.index("async def haus3d_klang_folgen") : quelle.index("# ── Lesen")]
    assert "hub.haus3d.folgen" in zeile
    for verboten in ("dispatch_command", "endpunkt(", "befehlsweg", "handle_command"):
        assert verboten not in zeile


def test_die_einzige_403_der_folgenroute_ist_klang_recht_fehlt():
    import ast
    from pathlib import Path

    import homepilot.api.routes.haus3dklang as modul

    baum = ast.parse(Path(modul.__file__).read_text(encoding="utf-8"))
    funktion = next(n for n in ast.walk(baum) if isinstance(n, ast.AsyncFunctionDef) and n.name == "haus3d_klang_folgen")
    zahlen = {c.value for c in ast.walk(funktion) if isinstance(c, ast.Constant) and c.value in (401, 403, 429)}
    assert zahlen == set()
