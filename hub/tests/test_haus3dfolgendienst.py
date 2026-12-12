"""Der Dienst «Musik folgt der Bewegung» (Punkt 790): Takt, Aufträge, Rechte bei jedem Sprung, Ruhe.

Jeder Test nennt den Fall, gegen den er steht. Das Haus ist erfunden (``folgenwelt``): drei Zimmer mit Box und
Melder, ein Radio und Spotify als Zuspieler, deren ``play_on`` den Zuspieler wirklich auf die neue Box stellt.
Zeit läuft über eine vorstellbare Uhr; kein Test schläft.
"""

from __future__ import annotations

import asyncio
import logging
import time

import pytest

from homepilot.core import haus3dfolgendienst as dienst_modul
from homepilot.core.entity import Entity, EntityKind
from homepilot.core.errors import (
    HomePilotError,
    UnknownEntityError,
    UnsupportedCommandError,
)
from homepilot.core.haus3dfolgen import MAX_DAUER_S

from .folgenwelt import (
    FLUR,
    HA,
    KINDER,
    KUECHE,
    NAME,
    RADIO,
    SPOTIFY,
    WOHNEN,
    welt,
)


@pytest.fixture
def w(tmp_path):
    with welt(tmp_path) as haus:
        yield haus


def anlegen(w, name="Stefan", box=KUECHE):
    # Im Hub ruft die Route ``anlegen`` aus einer Anfrage, also mit laufender Schleife: Nur dort kann der Takt starten.
    return w.aufruf(lambda: w.dienst().anlegen(w.hub.users.by_name(name), box))


def lauf_bis_sprung(w, ziel="Wohnzimmer"):
    """Bewegung im Nebenzimmer, die Wartezeit vergeht, ein Durchgang des Taktes."""
    w.bewegung(ziel)
    w.weiter(100)
    w.lauf()


def auftrag(w, box):
    return w.dienst()._auftraege.get(box)


def grund(w, box):
    return auftrag(w, box).grund


# ── Der Sprung ─────────────────────────────────────────────────────────────


def test_bewegt_sich_im_nachbarzimmer_etwas_und_ist_es_in_der_kueche_still_zieht_die_musik_um(w):
    assert anlegen(w).art == "ok"
    lauf_bis_sprung(w)
    assert w.attrappe.play_on() == [(RADIO, "play_on", {"device": NAME[WOHNEN]})]
    assert w.traeger(RADIO)["device"] == NAME[WOHNEN]
    # Der Auftrag gehört jetzt der neuen Box, mit dem Weg, den er genommen hat.
    assert auftrag(w, KUECHE) is None
    neu = auftrag(w, WOHNEN)
    assert (neu.raum, neu.von, neu.spruenge) == ("Wohnzimmer", "Küche", 1)


def test_vor_ablauf_der_wartezeit_zieht_die_musik_nicht_um(w):
    anlegen(w)
    w.bewegung("Wohnzimmer")
    w.bewegung("Küche")  # Jemand ist eben noch in der Küche gewesen.
    w.bewegung("Küche", False)
    w.weiter(44)
    w.lauf()
    assert w.attrappe.play_on() == []
    assert grund(w, KUECHE) == "noch_da"
    w.weiter(2)
    w.lauf()
    assert len(w.attrappe.play_on()) == 1


def test_bewegt_sich_in_zwei_zimmern_etwas_bleibt_die_musik_wo_sie_ist(w):
    anlegen(w)
    w.bewegung("Wohnzimmer")
    w.bewegung("Flur")
    w.weiter(100)
    w.lauf()
    assert w.attrappe.play_on() == []
    assert grund(w, KUECHE) == "mehrdeutig"


def test_ein_zimmer_ohne_box_zieht_die_musik_nirgends_hin(w):
    # Im Kinderzimmer steht eine Box, aber kein Melder; im Flur ein Melder und eine Box - dort bewegt sich nichts.
    anlegen(w)
    w.weiter(100)
    w.lauf()
    assert w.attrappe.play_on() == []
    assert grund(w, KUECHE) == "niemand"


def test_zwischen_zwei_spruengen_liegen_mindestens_zwei_minuten_kein_rueckprall(w):
    anlegen(w)
    lauf_bis_sprung(w)
    # Die Küche meldet wieder etwas, das Wohnzimmer wird still - zu früh für den Rückweg.
    w.bewegung("Wohnzimmer", False)
    w.bewegung("Küche")
    w.weiter(50)
    w.lauf()
    assert len(w.attrappe.play_on()) == 1
    w.weiter(80)
    w.lauf()
    assert len(w.attrappe.play_on()) == 2
    assert w.traeger(RADIO)["device"] == NAME[KUECHE]


def test_der_weg_durch_drei_zimmer_nimmt_die_musik_einmal_je_zimmer_mit(w):
    anlegen(w)
    lauf_bis_sprung(w, "Wohnzimmer")
    w.bewegung("Wohnzimmer", False)
    w.bewegung("Flur")
    w.weiter(130)
    w.lauf()
    assert [b[2]["device"] for b in w.attrappe.play_on()] == [NAME[WOHNEN], NAME[FLUR]]
    assert auftrag(w, FLUR).spruenge == 2


def test_nach_dem_sprung_gibt_die_alte_box_den_platz_frei_und_ein_neuer_auftrag_dort_ist_moeglich(w):
    anlegen(w)
    lauf_bis_sprung(w)
    assert anlegen(w, "Livia", KUECHE).art == "nein"  # Die Küche spielt nicht mehr.
    assert anlegen(w, "Livia", WOHNEN).grund == "laeuft_schon"


def test_nach_acht_spruengen_endet_der_auftrag(w):
    anlegen(w)
    eintrag = auftrag(w, KUECHE)
    eintrag.spruenge = 8
    w.lauf()
    assert auftrag(w, KUECHE) is None
    assert w.attrappe.play_on() == []
    assert w.dienst()._beendet[-1].grund == "zu_viele"


def test_nach_drei_stunden_endet_der_auftrag_von_selbst(w):
    anlegen(w)
    w.weiter(MAX_DAUER_S + 1)
    w.lauf()
    assert auftrag(w, KUECHE) is None
    assert w.dienst()._beendet[-1].grund == "zeit"


def test_haelt_die_musik_an_endet_der_auftrag_und_die_stille_box_bleibt_unbesetzt(w):
    anlegen(w)
    w.zustand(KUECHE, state="paused")
    w.zustand(RADIO, state="paused")
    w.lauf()
    assert auftrag(w, KUECHE) is None
    assert w.dienst()._beendet[-1].grund == "musik_haelt_an"


def test_spielen_radio_und_spotify_gleichzeitig_auf_der_box_endet_der_auftrag_statt_das_falsche_zu_bewegen(w):
    anlegen(w)
    w.zustand(SPOTIFY, state="playing", device=NAME[KUECHE])
    lauf_bis_sprung(w)
    assert w.attrappe.play_on() == []
    assert w.dienst()._beendet[-1].grund == "kein_traeger_mehrdeutig"


def test_steht_das_radio_noch_auf_der_box_aber_die_playlist_spielt_zieht_die_playlist_um(w):
    """Der Fehler vom Messstand an der Wurzel: Das Radio stand noch auf die Box eingetragen, die Playlist spielte."""
    w.zustand(RADIO, state="idle")
    w.zustand(SPOTIFY, state="playing", device=NAME[KUECHE])
    anlegen(w)
    lauf_bis_sprung(w)
    assert [b[0] for b in w.attrappe.play_on()] == [SPOTIFY]
    assert w.traeger(RADIO)["device"] == NAME[KUECHE] and w.traeger(RADIO)["state"] == "idle"


def test_ohne_zuspieler_der_die_musik_traegt_gibt_es_keinen_schalter_und_kein_auftrag(w):
    w.zustand(RADIO, device="")
    a = anlegen(w)
    assert (a.art, a.grund) == ("nein", "nicht_vom_hub")
    assert w.dienst().anzahl() == 0


# ── Anlegen: ein Auftrag je Box, Obergrenzen ───────────────────────────────


def test_ein_zweiter_auftrag_auf_derselben_box_wird_abgelehnt_ohne_den_namen_des_ersten_anlegers(w):
    assert anlegen(w, "Stefan").art == "ok"
    zwei = anlegen(w, "Livia")
    assert (zwei.art, zwei.grund) == ("nein", "laeuft_schon")
    assert "Stefan" not in zwei.satz and "Küche" not in zwei.satz
    assert w.dienst().anzahl() == 1


def test_derselbe_anleger_zweimal_auf_derselben_box_ist_kein_fehler(w):
    anlegen(w)
    assert anlegen(w).art == "schon"
    assert w.dienst().anzahl() == 1


def test_ein_konto_hat_hoechstens_zwei_auftraege_und_das_haus_hoechstens_vier(w):
    boxen = [KUECHE, WOHNEN, FLUR] + [w.box_dazu(r) for r in ("Bad", "Keller")]
    w.zustand(WOHNEN, state="playing")
    w.zustand(FLUR, state="playing")
    for raum, box in (("Wohnen", WOHNEN), ("Flur", FLUR)):
        w.aufruf(w.hub.registry.add, Entity(
            id=f"probefolgen.zs_{raum.lower()}", kind=EntityKind.MEDIA_PLAYER, name=f"Zuspieler {raum}",
            integration="probefolgen", room=None, state={"state": "playing", "device": NAME[box]}, commands=["play_on"]))
    assert anlegen(w, "Stefan", boxen[0]).art == "ok"
    assert anlegen(w, "Stefan", boxen[1]).art == "ok"
    drei = anlegen(w, "Stefan", boxen[2])
    assert (drei.art, drei.grund) == ("nein", "zu_viele_konto")
    assert anlegen(w, "Livia", boxen[2]).art == "ok"
    assert anlegen(w, "Livia", boxen[3]).art == "ok"
    assert w.dienst().anzahl() == 4
    fuenf = anlegen(w, "Wand", boxen[4])
    assert (fuenf.art, fuenf.grund) == ("nein", "zu_viele_im_haus")


def test_kind_gast_und_probekonto_legen_nie_einen_auftrag_an_auch_nicht_am_dienst_vorbei(w):
    for name in ("Maja", "Noah", "Besuch", "Probe"):
        a = anlegen(w, name)
        assert a.art == "nein", name
    assert w.dienst().anzahl() == 0


def test_eine_person_mit_raumschranke_legt_auf_einer_unsichtbaren_box_nichts_an(w):
    a = anlegen(w, "Karin", FLUR)
    assert (a.art, a.grund) == ("nein", "keine_box")
    assert w.dienst().anzahl() == 0


def test_ein_quellzimmer_ohne_melder_wird_schon_beim_anlegen_abgelehnt(w):
    w.zustand(KINDER, state="playing")
    w.zustand(RADIO, device=NAME[KINDER])
    a = anlegen(w, "Stefan", KINDER)
    assert (a.art, a.grund) == ("nein", "kein_melder")


def test_ein_fernseher_und_eine_gruppe_koennen_nicht_der_bewegung_folgen(w):
    from .folgenwelt import TV

    a = anlegen(w, "Stefan", TV)
    assert a.art == "nein" and a.grund in ("keine_box", "nicht_vom_hub")


# ── Der Anleger wird bei jedem Takt neu geprüft ────────────────────────────


def _loeschen(w):
    w.hub.users.by_name("Livia").editable = True  # Aus der config.yaml stammende Konten lassen sich nicht löschen.
    assert w.hub.users.remove("Livia")


def _kind(w):
    from homepilot.core.users import Role

    w.hub.users.by_name("Livia").role = Role.KID


def _gast(w):
    from homepilot.core.users import Role

    w.hub.users.by_name("Livia").role = Role.GUEST


def _probe(w):
    w.hub.users.by_name("Livia").sandbox = True


def _schranke(w):
    w.hub.users.by_name("Livia").rooms = ["Flur"]


def _gesperrt(w):
    w.hub.users.by_name("Livia").enabled = False


def _box_weg(w):
    w.aufruf(w.hub.registry.remove, KUECHE)


@pytest.mark.parametrize(
    "aenderung,erwartet",
    [
        (_loeschen, "konto"),
        (_kind, "konto"),
        (_gast, "konto"),
        (_probe, "konto"),
        (_gesperrt, "konto"),
        (_schranke, "konto"),
        (_box_weg, "box_weg"),
    ],
    ids=["konto_geloescht", "zum_kind_gemacht", "zum_gast_gemacht", "zum_probekonto_gemacht", "gesperrt",
         "raumschranke_neu_gesetzt", "box_geloescht"],
)
def test_der_anleger_wird_bei_jedem_takt_neu_geprueft_und_ein_auftrag_ueberlebt_keine_aenderung(w, aenderung, erwartet):
    assert anlegen(w, "Livia").art == "ok"
    aenderung(w)
    lauf_bis_sprung(w)
    assert w.attrappe.play_on() == []
    assert auftrag(w, KUECHE) is None
    assert w.dienst()._beendet[-1].grund == erwartet


def test_ohne_aenderung_zieht_dieselbe_lage_um_die_kontrolle_zu_den_faellen_oben(w):
    anlegen(w, "Livia")
    lauf_bis_sprung(w)
    assert len(w.attrappe.play_on()) == 1


def test_die_raumschranke_die_das_zielzimmer_ausschliesst_haelt_die_musik_zurueck_sie_zieht_nie_in_ein_unsichtbares_zimmer(w):
    anlegen(w, "Karin")  # sieht Küche und Wohnzimmer, nicht den Flur
    lauf_bis_sprung(w, "Flur")
    assert w.attrappe.play_on() == []
    assert grund(w, KUECHE) == "niemand"


def test_eine_person_mit_raumschranke_nimmt_die_musik_zwischen_ihren_zimmern_mit_obwohl_der_zuspieler_in_keinem_zimmer_steht(w):
    anlegen(w, "Karin")
    lauf_bis_sprung(w, "Wohnzimmer")
    assert len(w.attrappe.play_on()) == 1


def test_der_sprung_steht_im_zugriffsprotokoll_mit_dem_konto_des_anlegers_und_dem_zusatz(w):
    anlegen(w, "Livia")
    lauf_bis_sprung(w)
    zeilen = [(r["user"], r["entity_id"], r["command"]) for r in w.hub.data.get("audit")]
    assert zeilen == [("Livia", RADIO, "play_on (folgt der Bewegung)")]


def test_die_aenderung_der_raumschranke_waehrend_der_auftrag_laeuft_gilt_ab_dem_naechsten_durchlauf(w):
    anlegen(w, "Karin")
    w.lauf()
    assert auftrag(w, KUECHE) is not None
    w.hub.users.by_name("Karin").rooms = ["Wohnzimmer"]  # die Küche gehört nicht mehr dazu
    w.lauf()
    assert auftrag(w, KUECHE) is None


def test_ein_gleichnamig_neu_angelegtes_konto_erbt_den_auftrag_nicht(w):
    """Gelöscht und mit demselben Namen neu angelegt ist ein anderes Konto (anderes Token): kein Erbe."""
    from homepilot.core.users import Role, User

    anlegen(w, "Livia")
    livia = w.hub.users.by_name("Livia")
    livia.editable = True
    w.hub.users.remove("Livia")
    w.hub.users.add(User(name="Livia", role=Role.RESIDENT, token="t-ganz-anders"))
    lauf_bis_sprung(w)
    assert w.attrappe.play_on() == []
    assert w.dienst()._beendet[-1].grund == "konto"


def test_ein_gleichnamig_neu_angelegtes_konto_sieht_den_beendeten_auftrag_des_alten_nicht(w):
    """Die Anzeige verglich nach Namen: Das neue Konto las bis zu zehn Minuten die Endezeile des alten."""
    from homepilot.core.users import Role, User

    anlegen(w, "Livia")
    w.zustand(RADIO, state="paused")
    w.zustand(KUECHE, state="paused")
    w.lauf()
    alt = w.hub.users.by_name("Livia")
    assert w.dienst().ansicht(alt, kennungen(w, KUECHE), False)["beendet"] != []
    alt.editable = True
    w.hub.users.remove("Livia")
    w.hub.users.add(User(name="Livia", role=Role.RESIDENT, token="t-ganz-anders"))
    neu = w.hub.users.by_name("Livia")
    assert w.dienst().ansicht(neu, kennungen(w, KUECHE), False)["beendet"] == []


def test_der_dienst_gibt_dem_befehl_auch_die_zielbox_mit_damit_eine_unsichtbare_zielbox_nie_bewegt_wird(w):
    """Heute filtert ``ziel_boxen`` auf sichtbare Boxen. Würde das je geweitet, müsste der Befehlsweg das Ziel selbst
    noch einmal prüfen: ``gegen`` nennt Quelle **und** Ziel. Hier wird dem Dienst ein Ziel untergeschoben, das das Konto
    nicht sieht (der Flur gehört Karin nicht)."""
    anlegen(w, "Karin", KUECHE)
    karin = w.hub.users.by_name("Karin")
    eintrag = auftrag(w, KUECHE)
    alle = [e.as_dict() for e in w.hub.registry.all()]
    traeger = w.hub.registry.get(RADIO)
    w.aufruf(lambda: w.dienst()._umziehen(eintrag, karin, alle, traeger, FLUR, "Flur", w.jetzt(), set()))
    assert w.attrappe.play_on() == []
    assert auftrag(w, KUECHE) is None and auftrag(w, FLUR) is None
    assert w.dienst()._beendet[-1].grund == "konto"


def test_wird_der_auftrag_waehrend_des_sprungs_beendet_bleibt_er_beendet(w):
    anlegen(w, "Stefan")
    stefan = w.hub.users.by_name("Stefan")
    w.attrappe.haken = lambda: w.dienst().beenden(stefan, KUECHE, True)
    lauf_bis_sprung(w)
    assert len(w.attrappe.play_on()) == 1
    assert w.dienst().anzahl() == 0
    # Von Hand beendet ist beendet - nicht «fehlgeschlagen»: Der Dienst fasst den Auftrag danach nicht mehr an.
    assert w.dienst()._beendet == []


def test_legt_ein_anderes_konto_waehrend_des_sprungs_einen_auftrag_auf_der_zielbox_an_endet_der_aeltere_und_ueberschreibt_nichts(w):
    anlegen(w, "Stefan")
    livia = w.hub.users.by_name("Livia")
    w.attrappe.haken = lambda: w.dienst().anlegen(livia, WOHNEN)
    lauf_bis_sprung(w)
    assert auftrag(w, WOHNEN).anleger == "Livia"
    assert w.dienst().anzahl() == 1
    assert w.dienst()._beendet[-1].anleger == "Stefan" and w.dienst()._beendet[-1].grund == "ziel_besetzt"


# ── Ruhezeit ───────────────────────────────────────────────────────────────


def _fenster(w, vor=10, nach=10):
    m = time.localtime(w.jetzt())
    jetzt = m.tm_hour * 60 + m.tm_min
    def hm(x):
        x %= 24 * 60
        return f"{x // 60:02d}:{x % 60:02d}"
    return hm(jetzt - vor), hm(jetzt + nach)


def test_ruht_das_zielzimmer_wartet_die_musik_auf_die_ruhezeit_und_der_auftrag_bleibt(w):
    von, bis = _fenster(w)
    w.hub.haus3d.durchsage_ruhe_setzen("Wohnzimmer", {"an": True, "von": von, "bis": bis})
    anlegen(w)
    lauf_bis_sprung(w)
    assert w.attrappe.play_on() == []
    assert auftrag(w, KUECHE) is not None
    assert auftrag(w, KUECHE).wartet == "ruhezeit"
    w.hub.haus3d.durchsage_ruhe_setzen("Wohnzimmer", None)
    w.lauf()
    assert len(w.attrappe.play_on()) == 1


def test_die_nachtruhe_haelt_die_musik_zurueck_wenn_die_zielbox_lauter_steht_als_der_deckel(w):
    von, bis = _fenster(w)
    w.hub.ton.nachtruhe_setzen({"on": True, "from": von, "to": bis, "max": 10})
    anlegen(w)
    lauf_bis_sprung(w)
    assert w.attrappe.play_on() == []
    assert auftrag(w, KUECHE).wartet == "nachtruhe"
    w.zustand(WOHNEN, volume=5)
    w.lauf()
    assert len(w.attrappe.play_on()) == 1


def test_das_wartenzeigt_der_stand_als_wartet_auf_die_ruhezeit(w):
    von, bis = _fenster(w)
    w.hub.haus3d.durchsage_ruhe_setzen("Wohnzimmer", {"an": True, "von": von, "bis": bis})
    anlegen(w)
    lauf_bis_sprung(w)
    stand = w.dienst().ansicht(w.hub.users.by_name("Stefan"), {KUECHE: HA[KUECHE]}, True)
    assert stand["auftraege"][0]["wartet"] == "ruhezeit"
    assert stand["auftraege"][0]["satz"] == "Wartet auf die Ruhezeit."


# ── Der Takt ───────────────────────────────────────────────────────────────


async def _bis(bedingung, sekunden=2.0):
    ende = time.monotonic() + sekunden
    while time.monotonic() < ende:
        if bedingung():
            return True
        await asyncio.sleep(0.01)
    return False


def test_der_takt_laeuft_nur_solange_es_einen_auftrag_gibt_und_haelt_danach_an(w):
    d = w.dienst()
    assert d._takt is None  # Im Leerlauf: kein Zeitgeber.

    async def schnell(_s):
        await asyncio.sleep(0.01)

    d.warte = schnell
    anlegen(w)
    assert d._takt is not None and not d._takt.done()
    assert w.aufruf(_bis, lambda: d.durchlaeufe >= 2)
    d.beenden(w.hub.users.by_name("Stefan"), KUECHE, False)
    assert w.aufruf(_bis, lambda: d._takt.done())
    gezaehlt = d.durchlaeufe
    w.aufruf(asyncio.sleep, 0.1)
    assert d.durchlaeufe == gezaehlt


def test_nach_dem_halt_startet_ein_neuer_auftrag_den_takt_wieder(w):
    # Nach dem letzten Auftrag hält der Takt an. Ein neuer Auftrag muss ihn neu anlaufen lassen: Bliebe ein fertiger
    # Takt als «läuft» stehen, würde nach dem ersten Halt nie wieder ein Auftrag bearbeitet - der Schalter stünde an
    # und die Musik zöge nie um.
    d = w.dienst()

    async def schnell(_s):
        await asyncio.sleep(0.01)

    d.warte = schnell
    anlegen(w)
    assert w.aufruf(_bis, lambda: d.durchlaeufe >= 2)
    d.beenden(w.hub.users.by_name("Stefan"), KUECHE, False)
    assert w.aufruf(_bis, lambda: d._takt.done())
    erster = d._takt
    gezaehlt = d.durchlaeufe
    assert anlegen(w).art == "ok"
    assert d._takt is not erster and not d._takt.done()
    assert w.aufruf(_bis, lambda: d.durchlaeufe >= gezaehlt + 2)
    # Und er macht auch wieder, wofür er da ist.
    w.bewegung("Wohnzimmer")
    w.weiter(100)
    assert w.aufruf(_bis, lambda: w.attrappe.play_on())


def _verlegen(w, box, raum):
    """Die Box wird in ein anderes Zimmer gestellt (oder, mit ``None``, in keines)."""
    entitaet = w.hub.registry.get(box)
    entitaet.room = raum
    entitaet.rooms = [raum] if raum else []


def test_wird_die_box_in_ein_anderes_zimmer_verlegt_rechnet_die_regel_mit_dem_neuen_quellzimmer(w):
    # Das Zimmer stand beim Anlegen im Auftrag und wurde nie nachgeführt. Hier: Im Flur bewegt sich jemand, die Küche
    # ist still - mit dem alten Quellzimmer zöge die Musik in den Flur. Steht die Box inzwischen **im** Flur, ist
    # dort, wo sie spielt, noch jemand: Sie bleibt («noch da»).
    anlegen(w)
    w.bewegung("Flur")
    _verlegen(w, KUECHE, "Flur")
    w.weiter(100)
    w.lauf()
    assert w.attrappe.play_on() == []
    assert auftrag(w, KUECHE).raum == "Flur" and grund(w, KUECHE) == "noch_da"


def test_eine_box_die_in_ein_zimmer_ohne_melder_verlegt_wird_bleibt_mit_dem_satz_kein_melder(w):
    anlegen(w)
    _verlegen(w, KUECHE, "Kinderzimmer")
    w.bewegung("Wohnzimmer")
    w.weiter(100)
    w.lauf()
    assert w.attrappe.play_on() == []
    assert auftrag(w, KUECHE).raum == "Kinderzimmer" and grund(w, KUECHE) == "kein_melder"


def test_eine_box_die_in_gar_kein_zimmer_mehr_steht_beendet_den_auftrag_mit_dem_grund_kein_zimmer(w):
    anlegen(w)
    _verlegen(w, KUECHE, None)
    w.lauf()
    assert auftrag(w, KUECHE) is None
    assert w.dienst()._beendet[-1].grund == "kein_zimmer"


def test_nach_dem_sprung_hat_die_neue_box_zeit_anzulaufen_statt_dass_der_auftrag_gleich_endet(w):
    # Eine Cast-Box meldet erst nach ein paar Sekunden, dass sie spielt: Der nächste Takt sieht sie noch still. Ohne
    # die Gnadenfrist (``ANLAUF_S``) endete der Auftrag gerade dann, wenn der Sprung gelungen ist.
    anlegen(w)
    lauf_bis_sprung(w)
    w.zustand(WOHNEN, state="idle")
    w.weiter(15)
    w.lauf()
    assert auftrag(w, WOHNEN) is not None and grund(w, WOHNEN) == "sperre"
    w.weiter(60)  # die Gnadenfrist ist um, und die Box spielt immer noch nichts
    w.lauf()
    assert auftrag(w, WOHNEN) is None and w.dienst()._beendet[-1].grund == "musik_haelt_an"


def test_eine_box_mit_dem_auftrag_eines_anderen_kontos_ist_kein_ziel_auch_wenn_sie_gerade_nicht_spielt(w):
    # Der Auftrag des anderen Kontos endet erst im nächsten Durchgang (seine Box ist still). Bis dahin darf der
    # erste nicht dorthin ziehen: Sonst bewegte der Dienst Musik, um sie gleich wieder zu beenden.
    w.zustand(WOHNEN, state="playing")
    w.zustand(SPOTIFY, state="playing", device=NAME[WOHNEN])
    anlegen(w, "Stefan")  # zuerst: Der Takt kommt an seinem Auftrag vor dem von Livia vorbei
    assert anlegen(w, "Livia", WOHNEN).art == "ok"
    w.zustand(WOHNEN, state="paused")
    lauf_bis_sprung(w, "Wohnzimmer")
    assert w.attrappe.play_on() == []
    assert auftrag(w, KUECHE) is not None and grund(w, KUECHE) == "ziel_besetzt"


def test_der_takt_macht_den_sprung_von_allein_ohne_dass_jemand_einen_durchlauf_anstoesst(w):
    d = w.dienst()

    async def schnell(_s):
        await asyncio.sleep(0.01)

    d.warte = schnell
    anlegen(w)
    w.bewegung("Wohnzimmer")
    w.weiter(100)
    assert w.aufruf(_bis, lambda: w.attrappe.play_on())
    assert w.traeger(RADIO)["device"] == NAME[WOHNEN]


def test_der_takt_ist_in_den_standardwerten_fuenfzehn_sekunden(w):
    assert dienst_modul.TAKT_S == 15.0
    from homepilot.core.haus3dfolgendienst import Folgendienst

    assert Folgendienst(w.hub).takt_s == 15.0


def test_ein_fehler_im_ersten_auftrag_laesst_den_zweiten_weiterlaufen(w):
    """Fund der Messung: Ein ``HomePilotError`` im zweiten Auftrag gab 500 für alle."""
    w.zustand(WOHNEN, state="playing")
    w.aufruf(w.hub.registry.add, Entity(
        id="probefolgen.zs_wohnen", kind=EntityKind.MEDIA_PLAYER, name="Zuspieler Wohnen", integration="probefolgen",
        room=None, state={"state": "playing", "device": NAME[WOHNEN]}, commands=["play_on"]))
    anlegen(w, "Stefan", KUECHE)
    anlegen(w, "Livia", WOHNEN)
    w.attrappe.wirft = {RADIO}  # Der Zuspieler der Küche wirft eine Ausnahme.
    w.bewegung("Flur")
    w.weiter(100)
    w.lauf()
    assert auftrag(w, KUECHE) is None
    assert w.dienst()._beendet[-1].grund == "fehlgeschlagen"
    # Der zweite Auftrag wurde trotzdem bedient: Er ist in den Flur gezogen.
    assert [b[0] for b in w.attrappe.play_on()] == [RADIO, "probefolgen.zs_wohnen"]
    assert auftrag(w, FLUR) is not None and auftrag(w, FLUR).spruenge == 1
    assert w.dienst().durchlaeufe == 1


@pytest.mark.parametrize(
    "fehler",
    [HomePilotError("Spotify sagt nein"), UnsupportedCommandError("probefolgen.radio", "play_on"), UnknownEntityError("probefolgen.radio")],
    ids=["homepilot_error", "befehl_unbekannt", "kennung_unbekannt"],
)
def test_ein_zuspieler_der_einen_homepilot_fehler_wirft_beendet_den_auftrag_als_fehlgeschlagen_nie_als_konto(w, fehler):
    """Der Normalfall echter Integrationen: ein ``HomePilotError``, nicht ein ``RuntimeError``. Er läuft über die
    Absage des Befehlsweges (500, 400, 404), nicht über den ``except`` des Durchlaufs - und der 404 des Zuspielers
    wurde als «das Konto darf das nicht mehr» gemeldet, weil die Zuordnung nur den Statuscode las."""
    w.zustand(WOHNEN, state="playing")
    w.aufruf(w.hub.registry.add, Entity(
        id="probefolgen.zs_wohnen", kind=EntityKind.MEDIA_PLAYER, name="Zuspieler Wohnen", integration="probefolgen",
        room=None, state={"state": "playing", "device": NAME[WOHNEN]}, commands=["play_on"]))
    anlegen(w, "Stefan", KUECHE)
    anlegen(w, "Livia", WOHNEN)
    w.attrappe.fehler = {RADIO: fehler}
    w.bewegung("Flur")
    w.weiter(100)
    w.lauf()
    assert auftrag(w, KUECHE) is None
    assert [(b.box, b.grund) for b in w.dienst()._beendet] == [(KUECHE, "fehlgeschlagen")]
    # Der zweite Auftrag wurde trotzdem bedient.
    assert auftrag(w, FLUR) is not None and auftrag(w, FLUR).spruenge == 1


def test_ein_fehler_des_zuspielers_beendet_nur_diesen_auftrag_und_nennt_im_log_weder_zimmer_noch_person(w, caplog):
    anlegen(w)
    w.attrappe.wirft = {RADIO}
    with caplog.at_level(logging.DEBUG):
        lauf_bis_sprung(w)
    text = "\n".join(r.getMessage() for r in caplog.records if r.name.endswith("haus3dfolgendienst"))
    assert "fehlgeschlagen" in text and "RuntimeError" in text
    for geheim in ("Küche", "Wohnzimmer", "Stefan", "Radio", "Zuspieler"):
        assert geheim not in text


def test_das_log_des_dienstes_nennt_nur_zahlen_und_schluesselwoerter(w, caplog):
    with caplog.at_level(logging.DEBUG):
        anlegen(w, "Stefan")
        lauf_bis_sprung(w)
        w.dienst().beenden(w.hub.users.by_name("Stefan"), WOHNEN, False)
    text = "\n".join(r.getMessage() for r in caplog.records if r.name.endswith("haus3dfolgendienst"))
    assert text
    for geheim in ("Küche", "Wohnzimmer", "Flur", "Stefan", "Livia", "media_player", "probefolgen"):
        assert geheim not in text


# ── Neustart, Halt ─────────────────────────────────────────────────────────


def test_ein_neustart_des_hubs_beendet_jeden_auftrag_denn_es_liegt_nichts_auf_der_platte(w):
    anlegen(w)
    d = w.dienst()
    takt = d._takt
    w.aufruf(w.hub.haus3d.stop)
    assert d.anzahl() == 0 and d._takt is None and takt.done()
    # Ein neuer Dienst (so startet der Hub) weiss nichts von früher.
    from homepilot.core.haus3dfolgendienst import Folgendienst

    assert Folgendienst(w.hub).anzahl() == 0


def test_stop_wartet_auf_den_takt_und_beendet_ihn_sauber(w):
    async def schnell(_s):
        await asyncio.sleep(0.01)

    d = w.dienst()
    d.warte = schnell
    anlegen(w)
    takt = d._takt
    w.aufruf(d.stop)
    assert takt.done() and takt.cancelled()
    w.aufruf(d.stop)  # ein zweites Mal schadet nicht


def test_stop_ohne_auftrag_ist_ein_leerer_aufruf(w):
    w.aufruf(w.dienst().stop)
    assert w.dienst().anzahl() == 0


# ── Was die Seite sieht ────────────────────────────────────────────────────


def kennungen(w, *boxen):
    return {b: HA[b] for b in boxen}


def test_der_eigene_auftrag_zeigt_zimmer_weg_und_ende_ein_fremder_nur_dass_er_laeuft(w):
    anlegen(w, "Livia")
    lauf_bis_sprung(w)
    d = w.dienst()
    eigen = d.ansicht(w.hub.users.by_name("Livia"), kennungen(w, WOHNEN, KUECHE), False)["auftraege"]
    assert len(eigen) == 1
    a = eigen[0]
    assert (a["box"], a["eigener"], a["raum"], a["von"], a["spruenge"]) == (HA[WOHNEN], True, "Wohnzimmer", "Küche", 1)
    assert a["endet_um"] - a["seit"] == MAX_DAUER_S
    fremd = d.ansicht(w.hub.users.by_name("Stefan"), kennungen(w, WOHNEN, KUECHE), False)["auftraege"]
    assert fremd == [{"box": HA[WOHNEN], "eigener": False, "darf_beenden": False, "satz": dienst_modul.SATZ_LAEUFT_SCHON}]


def test_ein_auftrag_auf_einer_box_die_die_person_nicht_sieht_steht_nirgends(w):
    anlegen(w, "Stefan")
    assert w.dienst().ansicht(w.hub.users.by_name("Karin"), {}, False) == {"auftraege": [], "beendet": []}


def test_auch_das_zimmer_der_box_selbst_nennt_die_ansicht_nicht_wenn_die_person_es_nicht_mehr_sieht(w):
    # Die Raumschranke wurde eben geändert, der nächste Takt hat den Auftrag noch nicht beendet: Bis dahin darf die
    # Antwort das Zimmer nicht verraten, in dem die Musik jetzt gerade läuft.
    anlegen(w, "Karin")
    lauf_bis_sprung(w, "Wohnzimmer")
    karin = w.hub.users.by_name("Karin")
    karin.rooms = ["Küche"]  # das Wohnzimmer (raum) gehört nicht mehr zu ihr
    a = w.dienst().ansicht(karin, kennungen(w, WOHNEN), False)["auftraege"][0]
    assert a["raum"] is None and a["von"] == "Küche"


def test_ein_zimmer_das_die_person_nicht_sieht_wird_in_der_ansicht_nie_genannt(w):
    anlegen(w, "Karin")
    lauf_bis_sprung(w, "Wohnzimmer")
    karin = w.hub.users.by_name("Karin")
    karin.rooms = ["Wohnzimmer"]  # Die Küche (von) gehört nicht mehr zu ihr
    a = w.dienst().ansicht(karin, kennungen(w, WOHNEN), False)["auftraege"][0]
    assert a["raum"] == "Wohnzimmer" and a["von"] is None


def test_wer_das_haus_einrichten_darf_darf_fremde_auftraege_beenden_aber_nicht_mehr_sehen(w):
    anlegen(w, "Livia")
    d = w.dienst()
    fremd = d.ansicht(w.hub.users.by_name("Stefan"), kennungen(w, KUECHE), True)["auftraege"][0]
    assert fremd["darf_beenden"] is True and "raum" not in fremd
    assert d.beenden(w.hub.users.by_name("Karin"), KUECHE, False) == "fremd"
    assert d.beenden(w.hub.users.by_name("Stefan"), KUECHE, True) == "ok"
    assert d.beenden(w.hub.users.by_name("Stefan"), KUECHE, True) == "keiner"


def test_ein_beendeter_auftrag_bleibt_zehn_minuten_als_grund_stehen_und_nur_fuer_den_anleger(w):
    anlegen(w, "Livia")
    w.zustand(RADIO, state="paused")
    w.zustand(KUECHE, state="paused")
    w.lauf()
    d = w.dienst()
    eigen = d.ansicht(w.hub.users.by_name("Livia"), kennungen(w, KUECHE), False)["beendet"]
    assert [(b["box"], b["grund"]) for b in eigen] == [(HA[KUECHE], "musik_haelt_an")]
    assert eigen[0]["satz"] == "Die Musik hat angehalten."
    assert d.ansicht(w.hub.users.by_name("Stefan"), kennungen(w, KUECHE), True)["beendet"] == []
    w.weiter(601)
    assert d.ansicht(w.hub.users.by_name("Livia"), kennungen(w, KUECHE), False)["beendet"] == []


def test_ein_neuer_auftrag_auf_der_box_raeumt_den_alten_grund_weg(w):
    anlegen(w, "Livia")
    w.zustand(RADIO, state="paused")
    w.zustand(KUECHE, state="paused")
    w.lauf()
    w.zustand(RADIO, state="playing")
    w.zustand(KUECHE, state="playing")
    anlegen(w, "Livia")
    assert w.dienst().ansicht(w.hub.users.by_name("Livia"), kennungen(w, KUECHE), False)["beendet"] == []
