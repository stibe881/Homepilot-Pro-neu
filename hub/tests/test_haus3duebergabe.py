"""Der Einmal-Code für die Übergabe an das 3D-Haus (Punkt 782) - die reine Rechnung.

Die Route (``api/routes/haus3d.py``) und ihre Tests stehen in
``test_haus3d_api.py``. Hier wird nur gerechnet, mit einer Uhr, die der
Test in der Hand hält: wann ein Code gilt, dass er nur einmal gilt, wie
viele es gibt und was im Speicher steht.
"""

import threading

from homepilot.core import haus3duebergabe as uebergabe
from homepilot.core.haus3duebergabe import Einloesung, Uebergaben


def test_ein_code_gilt_genau_einmal_und_nennt_das_token_dahinter():
    """Der Fall: Der Verlaufseintrag des Browsers trägt den Code noch, wenn
    jemand ihn später wieder öffnet. Das zweite Einlösen darf nichts mehr
    herausgeben - sonst wäre er doch wieder ein Anmelde-Link."""
    u = Uebergaben()
    code, _ = u.ausstellen("t-livia", jetzt=100.0)
    assert u.einloesen(code, jetzt=101.0) == Einloesung("t-livia")
    assert u.einloesen(code, jetzt=102.0) == Einloesung(None, uebergabe.GRUND_UNBEKANNT)


def test_ein_code_gilt_bis_zur_frist_und_keinen_augenblick_laenger():
    u = Uebergaben(gilt=120.0)
    code, gilt = u.ausstellen("t", jetzt=1000.0)
    assert gilt == 120.0
    assert u.einloesen(code, jetzt=1119.999).token == "t"
    spaet, _ = u.ausstellen("t", jetzt=1000.0)
    assert u.einloesen(spaet, jetzt=1120.0) == Einloesung(None, uebergabe.GRUND_ABGELAUFEN)


def test_ein_abgelaufener_code_ist_nach_dem_versuch_weg_und_kein_zweiter_gelingt():
    """Auch der Versuch mit einem toten Code nimmt ihn heraus: Er bleibt
    nicht im Speicher liegen, und zählt nie wieder."""
    u = Uebergaben(gilt=10.0)
    code, _ = u.ausstellen("t", jetzt=0.0)
    assert u.einloesen(code, jetzt=11.0).grund == uebergabe.GRUND_ABGELAUFEN
    assert len(u) == 0
    # Selbst wenn die Uhr zurückspränge: weg ist weg.
    assert u.einloesen(code, jetzt=1.0) == Einloesung(None, uebergabe.GRUND_UNBEKANNT)


def test_was_kein_code_ist_wird_gar_nicht_gerechnet():
    u = Uebergaben()
    u.ausstellen("t", jetzt=0.0)
    for unsinn in (None, "", 0, 12, b"abc", ["x"], {"code": "x"}, "x" * 129):
        assert u.einloesen(unsinn, jetzt=1.0) == Einloesung(None, uebergabe.GRUND_UNBEKANNT)
    # Der echte Eintrag liegt unberührt da.
    assert len(u) == 1


def test_der_speicher_haelt_nur_den_fingerabdruck_des_codes():
    """Ein Speicherauszug (Absturzbericht, Fehlersuche) soll keinen gültigen
    Code hergeben. Das Token dahinter muss der Hub halten, bis es eingelöst
    ist - der Code selbst nicht."""
    u = Uebergaben()
    code, _ = u.ausstellen("t-geheim", jetzt=0.0)
    schluessel = list(u._offen)
    assert schluessel == [uebergabe.fingerabdruck(code)]
    assert code not in schluessel[0]
    assert len(schluessel[0]) == 64


def test_jeder_code_ist_neu_und_hat_256_bit():
    u = Uebergaben(hoechstens=500, je_token=500)
    codes = {u.ausstellen("t", jetzt=0.0)[0] for _ in range(200)}
    assert len(codes) == 200
    # token_urlsafe(32): 32 Bytes = 256 Bit, 43 Zeichen ohne Auffüllung.
    assert {len(code) for code in codes} == {43}
    assert all(set(code) <= set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_") for code in codes)


def test_die_obergrenze_verdraengt_die_aeltesten_und_der_neueste_gilt_immer():
    """Der Speicher wächst nicht mit den Anfragen: Wer in einer Schleife
    Codes holt, füllt ihn nicht."""
    u = Uebergaben(hoechstens=3, je_token=3)
    codes = [u.ausstellen(f"t{n}", jetzt=float(n))[0] for n in range(5)]
    assert len(u) == 3
    # Die zwei ältesten sind verdrängt, die drei jüngsten gelten.
    assert [u.einloesen(c, jetzt=5.0).token for c in codes] == [None, None, "t2", "t3", "t4"]


def test_wer_viele_holt_verdraengt_nur_seine_eigenen_codes_nicht_die_der_anderen():
    """Der Fall: Ein Bewohner (oder ein Skript mit seinem Token) holt in
    einer Schleife Codes. Die der anderen im Haus müssen das überstehen."""
    u = Uebergaben(hoechstens=64, je_token=3)
    fremd, _ = u.ausstellen("t-livia", jetzt=0.0)
    eigene = [u.ausstellen("t-noah", jetzt=float(n))[0] for n in range(1, 11)]
    assert len(u) == 1 + 3
    assert u.einloesen(fremd, jetzt=20.0).token == "t-livia"
    gelten = [c for c in eigene if u.einloesen(c, jetzt=20.0).token == "t-noah"]
    assert gelten == eigene[-3:]


def test_beim_ausstellen_fliegen_die_abgelaufenen_aus_dem_speicher():
    """Ein Code, den nie jemand einlöst (Reiter früh zu), bleibt nicht für
    immer im Hub: Der nächste, der ausstellt, räumt ihn mit weg."""
    u = Uebergaben(gilt=10.0)
    for n in range(5):
        u.ausstellen("t", jetzt=float(n))
    assert len(u) == 5
    u.ausstellen("t", jetzt=100.0)
    assert len(u) == 1


def test_zwei_gleichzeitige_einloesungen_desselben_codes_gewinnt_genau_eine():
    """Der Fall: Der Reiter lädt zweimal (Doppelklick, ein Neuladen im
    falschen Augenblick) und die zwei Anfragen kommen zugleich an. Zwei
    Tokens für einen Code gäbe es nur, wenn zwischen «gibt es ihn?» und
    «nimm ihn heraus» ein anderer dazwischenkäme."""
    for _ in range(40):
        u = Uebergaben()
        code, _ = u.ausstellen("t-livia", jetzt=0.0)
        start = threading.Barrier(8)
        ergebnisse: list[Einloesung] = []

        def lauf(start=start, u=u, code=code, ergebnisse=ergebnisse) -> None:
            start.wait()
            ergebnisse.append(u.einloesen(code, jetzt=1.0))

        faeden = [threading.Thread(target=lauf) for _ in range(8)]
        for faden in faeden:
            faden.start()
        for faden in faeden:
            faden.join()
        assert [e.token for e in ergebnisse].count("t-livia") == 1
        assert [e.token for e in ergebnisse].count(None) == 7
