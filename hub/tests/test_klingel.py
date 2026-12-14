"""Die eingebaute Klingel-Benachrichtigung.

Der Fall dahinter: «Wenn jemand an der Haustüre klingelt, kommt gar keine
Push mehr.» Der Ereigniskanal stand, der Hub hörte das Klingeln - und
trotzdem kam nichts an. Der Grund war, dass es die Nachricht gar nicht
gab: Sie hing an einem selbst gebauten Ablauf, und ein Ablauf ist eine
Verdrahtung, die man versehentlich falsch setzt.

Die wichtigste Nachricht im Haus soll daran nicht hängen. Und sie darf
nicht in der Minuten-Runde des Wächters mitlaufen: Bis die das Feld
sähe, steht der Besucher wieder auf der Strasse.
"""

import asyncio

from homepilot.core import watchdog as watchdog_modul
from homepilot.core.config import ApiConfig, HubConfig
from homepilot.core.entity import Entity, EntityKind
from homepilot.core.hub import Hub
from homepilot.core.streams import Target
from homepilot.core.watchdog import Watchdog


async def _hub_mit_klingel() -> tuple[Hub, Watchdog, list]:
    hub = Hub(HubConfig(api=ApiConfig(), integrations=[], automations=[]))
    await hub.start()
    await hub.registry.add(
        Entity(
            id="ring.haustuere",
            kind=EntityKind.LOCK,
            name="Haustüre",
            integration="ring",
            state={"state": "online", "ring": "off"},
            commands=["open_door"],
        )
    )
    wache = Watchdog(hub)
    gemeldet: list = []

    async def merken(title, body, category="outage", to=None, data=None, entity_id=None, image=None):
        gemeldet.append({"title": title, "category": category, "data": data, "image": image})

    wache._notify = merken  # type: ignore[method-assign]
    wache.start()
    return hub, wache, gemeldet


async def test_a_ring_reaches_the_phone_without_an_automation():
    hub, wache, gemeldet = await _hub_mit_klingel()
    try:
        await hub.registry.update_state("ring.haustuere", {"ring": "on"})
        # Der Bus ruft synchron, die Nachricht geht als eigene Aufgabe
        # hinaus - ihr einmal Zeit lassen.
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert len(gemeldet) == 1
        assert gemeldet[0]["title"] == "Es klingelt: Haustüre"
        assert gemeldet[0]["category"] == "doorbell"
        # Der Tipp auf die Nachricht soll zur Türe führen.
        assert gemeldet[0]["data"] == {
            "type": "doorbell",
            "entity_id": "ring.haustuere",
            # Ein Tipp darauf führt ins Klingel-Vollbild mit den
            # Türknöpfen, nicht bloss in die App.
            "ziel": "klingel",
        }
    finally:
        await wache.stop()
        await hub.stop()


async def test_the_same_ring_is_reported_once():
    """Ring lässt das Feld eine Weile auf «on» stehen, und jede weitere
    Meldung desselben Klingelns läuft durch denselben Weg. Ohne
    Gedächtnis käme eine Nachricht je Meldung."""
    hub, wache, gemeldet = await _hub_mit_klingel()
    try:
        await hub.registry.update_state("ring.haustuere", {"ring": "on"})
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        await hub.registry.update_state("ring.haustuere", {"ring": "on", "battery": 80})
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert len(gemeldet) == 1
    finally:
        await wache.stop()
        await hub.stop()


async def test_the_next_visitor_rings_again():
    """Nach der Sperrfrist ist die Nachricht wieder scharf.

    Die Frist ist bewusst eine Minute - wer davorsteht und nochmals
    drückt, weil niemand kommt, will dieselbe Sache. Hier wird sie
    zurückgedreht, statt im Test eine Minute zu warten.
    """
    from homepilot.core.watchrules import KLINGEL_SPERRE

    hub, wache, gemeldet = await _hub_mit_klingel()
    try:
        await hub.registry.update_state("ring.haustuere", {"ring": "on"})
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert len(gemeldet) == 1

        await hub.registry.update_state("ring.haustuere", {"ring": "off"})
        await asyncio.sleep(0)
        # Die Uhr zurückdrehen: ein Besucher später am Tag.
        wache._klingel_gemeldet["ring.haustuere"] -= KLINGEL_SPERRE + 1

        await hub.registry.update_state("ring.haustuere", {"ring": "on"})
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert len(gemeldet) == 2
    finally:
        await wache.stop()
        await hub.stop()


async def test_other_devices_stay_quiet():
    """Ein Gerät ohne Klingel-Feld darf hier nie auftauchen - und eine
    Bewegung ist kein Klingeln."""
    hub, wache, gemeldet = await _hub_mit_klingel()
    try:
        await hub.registry.add(
            Entity(
                id="hue.stube",
                kind=EntityKind.LIGHT,
                name="Stube",
                integration="hue",
                state={"state": "off"},
                commands=["turn_on"],
            )
        )
        await hub.registry.update_state("hue.stube", {"state": "on"})
        await hub.registry.update_state("ring.haustuere", {"motion": "on"})
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert gemeldet == []
    finally:
        await wache.stop()
        await hub.stop()


def test_the_rule_can_be_switched_off_like_the_others():
    from homepilot.core import notifyrules, push

    schluessel = [regel["key"] for regel in notifyrules.describe(None)]
    assert "doorbell" in schluessel
    assert "doorbell" in push.CATEGORIES
    # Unter «Sicherheit», nicht im Sammeltopf: Sie ist die Nachricht, auf
    # die man sofort reagiert.
    regel = next(r for r in notifyrules.describe(None) if r["key"] == "doorbell")
    assert regel["group"] == "Sicherheit"


# ── Der Riegel an der letzten Stelle ────────────────────────────────────
#
# Gemessen: Ring liefert das Klingeln, der Hub hört es - und verschickt
# vier Nachrichten. Ein Klingeln kommt auf mehreren Wegen an, und jeder
# Weg kann den Zustand für sich auf «an» setzen; liegt dazwischen ein
# «aus», zählt es als neues Klingeln. Was auch immer davor schiefgeht:
# Hier geht je Türe und Minute eine Nachricht hinaus.

from homepilot.core.watchrules import KLINGEL_SPERRE, klingel_gesperrt


def test_a_second_message_within_the_minute_is_blocked():
    jetzt = 1_700_000_000.0
    assert klingel_gesperrt(jetzt, jetzt + 0.2) is True
    assert klingel_gesperrt(jetzt, jetzt + 10) is True
    assert klingel_gesperrt(jetzt, jetzt + KLINGEL_SPERRE - 0.1) is True


def test_the_next_visitor_gets_through():
    jetzt = 1_700_000_000.0
    assert klingel_gesperrt(jetzt, jetzt + KLINGEL_SPERRE) is False
    assert klingel_gesperrt(jetzt, jetzt + 300) is False


def test_the_first_ring_is_never_blocked():
    assert klingel_gesperrt(None, 1_700_000_000.0) is False


def test_a_clock_that_jumped_does_not_block_forever():
    jetzt = 1_700_000_000.0
    assert klingel_gesperrt(jetzt + 600, jetzt) is False


async def test_the_state_flapping_does_not_multiply_the_message():
    """Der gemeldete Fall in einem Test: an, aus, an, aus, an - und
    trotzdem eine Nachricht."""
    hub, wache, gemeldet = await _hub_mit_klingel()
    try:
        for _ in range(4):
            await hub.registry.update_state("ring.haustuere", {"ring": "on"})
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            await hub.registry.update_state("ring.haustuere", {"ring": "off"})
            await asyncio.sleep(0)
        assert len(gemeldet) == 1
    finally:
        await wache.stop()
        await hub.stop()


async def test_a_broken_sibling_check_never_swallows_the_ring():
    """Die Klingel darf an keiner anderen Prüfung hängen.

    Der Fall dahinter: Weinen- und Klingel-Prüfung liefen als eine Kette
    im selben Ereignis-Handler. Ein Fehler in der einen hätte die andere
    still verschluckt - der Bus fängt die Ausnahme, das Vollbild am
    Panel (es hängt am Zustand, nicht am Wächter) käme weiter, nur die
    Nachricht bliebe aus. Jetzt läuft jede Prüfung hinter ihrem eigenen
    Netz, die Klingel zuerst.
    """
    hub, wache, gemeldet = await _hub_mit_klingel()

    def kaputt(_entity_id, _data):
        raise RuntimeError("die Nachbarprüfung stolpert")

    wache._pruefe_weinen = kaputt  # type: ignore[method-assign]
    try:
        await hub.registry.update_state("ring.haustuere", {"ring": "on"})
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert len(gemeldet) == 1
        assert gemeldet[0]["title"] == "Es klingelt: Haustüre"
    finally:
        await wache.stop()
        await hub.stop()


async def test_das_livebild_wird_beim_klingeln_schon_angeworfen():
    """Gemeldet: «bis der Livestrom kommt, dauert es lange».

    Der Strom läuft nur auf Abruf, und bis eine Protect-Kamera ein
    vollständiges Bild schickt, vergehen 4-8 Sekunden. Die wartete
    bisher der Mensch ab, der die Push aufmacht - dabei weiss der Hub im
    Moment des Klingelns schon, dass gleich jemand hinsieht.

    Geprüft wird der ganze Weg: von der Klingel zur Kamera desselben
    Raums, von dort zur RTSP-Adresse der Integration und mit der zum
    Strom-Manager.
    """
    hub, wache, gemeldet = await _hub_mit_klingel()
    try:
        await hub.registry.update_state("ring.haustuere", {"room": "Eingang"})
        hub.registry.get("ring.haustuere").room = "Eingang"
        await hub.registry.add(
            Entity(
                id="protect.tuerkamera",
                kind=EntityKind.CAMERA,
                name="Türkamera",
                integration="protect",
                room="Eingang",
                state={"state": "online", "stream": True},
                commands=[],
            )
        )

        class FalscheIntegration:
            name = "protect"

            async def stream_url(self, entity):
                return f"rtsp://10.10.1.10:7447/{entity.id}"

            async def teardown(self):
                return None

        hub.integrations._integrations["protect"] = FalscheIntegration()
        angeworfen: list[tuple[str, str]] = []
        geholt: list[str] = []

        async def merken(entity_id, source):
            angeworfen.append((entity_id, source))
            return Target(url=f"http://127.0.0.1:8888/{entity_id}/index.m3u8")

        async def holen(ziel, query=""):
            geholt.append(str(ziel.url))
            return b"#EXTM3U", "application/vnd.apple.mpegurl"

        hub.streams.playlist = merken  # type: ignore[method-assign]
        hub.streams.fetch = holen  # type: ignore[method-assign]

        await hub.registry.update_state("ring.haustuere", {"ring": "on"})
        for _ in range(4):
            await asyncio.sleep(0)

        # Als Menge: Im Prüfstand hören zwei Wächter mit (der des Hubs
        # und der des Tests), und beide wärmen dieselbe Kamera vor. Im
        # Haus gibt es nur einen - und mediamtx würde ein zweites
        # Anwerfen ohnehin an denselben laufenden Strom hängen.
        assert set(angeworfen) == {
            ("protect.tuerkamera", "rtsp://10.10.1.10:7447/protect.tuerkamera")
        }
        # Und die Liste wird auch wirklich geholt: Über mediamtx legt
        # `playlist` nur den Pfad an - angezapft wird die Kamera erst,
        # wenn jemand die Wiedergabeliste abruft. Ohne diesen Schritt
        # wäre das Vorwärmen eine Konfiguration ohne Wirkung, und genau
        # das war der erste Anlauf.
        assert set(geholt) == {"http://127.0.0.1:8888/protect.tuerkamera/index.m3u8"}
        # Und die Nachricht geht trotzdem hinaus - sie ist das Wichtigere.
        assert len(gemeldet) == 1
    finally:
        await wache.stop()
        await hub.stop()


async def test_ohne_kamera_klingelt_es_trotzdem():
    """Eine Gegensprechanlage hat kein Bild - und muss trotzdem melden.

    Der Fall, der das Vorwärmen gefährlich machen würde: Wenn das
    Anwerfen scheitert oder gar nichts zum Anwerfen da ist, darf die
    Nachricht nicht daran hängen.
    """
    hub, wache, gemeldet = await _hub_mit_klingel()
    try:
        await hub.registry.update_state("ring.haustuere", {"ring": "on"})
        for _ in range(4):
            await asyncio.sleep(0)
        assert len(gemeldet) == 1
    finally:
        await wache.stop()
        await hub.stop()


async def _mit_tuerkamera(hub: Hub, snapshot) -> None:
    """Eine Kamera im selben Raum wie die Klingel, und eine öffentliche
    Adresse - ohne die entsteht gar keine Bildadresse (core/snapshots.py)."""
    hub.config.push = {"public_url": "https://haus.example"}
    hub.registry.get("ring.haustuere").room = "Eingang"
    await hub.registry.add(
        Entity(
            id="protect.tuerkamera",
            kind=EntityKind.CAMERA,
            name="Türkamera",
            integration="protect",
            room="Eingang",
            state={"state": "online", "stream": True},
            commands=[],
        )
    )

    class FalscheIntegration:
        name = "protect"

        async def stream_url(self, entity):
            return None

        async def teardown(self):
            return None

    integration = FalscheIntegration()
    integration.snapshot = snapshot  # type: ignore[attr-defined]
    hub.integrations._integrations["protect"] = integration


async def _bis_gemeldet(gemeldet: list, runden: int = 50) -> None:
    for _ in range(runden):
        if gemeldet:
            return
        await asyncio.sleep(0.01)


def _token(adresse: str) -> str:
    return adresse.rstrip("/").rsplit("/", 1)[-1].split(".")[0]


async def test_die_klingel_push_traegt_das_bild_der_tuerkamera():
    """Punkt 618: Die Paket-Push kam mit Bild, die Klingel-Push ohne -
    obwohl der Hub die Kamera dazu im selben Moment schon anwarf. Wer
    unterwegs liest, sah erst nach dem Tipp und 4-8 s Vorlauf, wer da
    steht."""
    hub, wache, gemeldet = await _hub_mit_klingel()
    try:
        gefragt: list[str] = []

        async def liefert(entity):
            gefragt.append(entity.id)
            return b"\xff\xd8jpeg"

        await _mit_tuerkamera(hub, liefert)
        await hub.registry.update_state("ring.haustuere", {"ring": "on"})
        await _bis_gemeldet(gemeldet)

        assert len(gemeldet) == 1
        bild = gemeldet[0]["image"]
        assert bild and bild.startswith("https://haus.example/")
        # Was das Telefon unter der Adresse abholt, ist das Bild der Türkamera.
        assert await hub.snapshots.warten(_token(bild), geduld=1.0) == b"\xff\xd8jpeg"
        assert "protect.tuerkamera" in gefragt
    finally:
        await wache.stop()
        await hub.stop()


async def test_die_klingel_push_wartet_nicht_auf_die_kamera():
    """Gewünscht nach dem ersten Wurf: Die Push sofort, das Bild hinterher.

    Der erste Wurf wartete bis zu vier Sekunden auf das Standbild - eine
    Ring-Klingel muss für ein Bild erst geweckt werden. Jetzt trägt die
    Nachricht nur die Adresse, und das Bild wird nachgereicht.
    """
    hub, wache, gemeldet = await _hub_mit_klingel()
    try:
        kamera_darf = asyncio.Event()

        async def langsam(_entity):
            await kamera_darf.wait()
            return b"\xff\xd8spaet"

        await _mit_tuerkamera(hub, langsam)
        await hub.registry.update_state("ring.haustuere", {"ring": "on"})
        await _bis_gemeldet(gemeldet)

        # Die Push ist draussen, obwohl die Kamera noch kein Bild hat.
        assert len(gemeldet) == 1
        bild = gemeldet[0]["image"]
        assert bild
        kamera_darf.set()
        assert await hub.snapshots.warten(_token(bild), geduld=1.0) == b"\xff\xd8spaet"
    finally:
        await wache.stop()
        await hub.stop()


async def test_eine_schweigende_kamera_laesst_die_adresse_nicht_haengen(monkeypatch):
    """Kommt bis zur Frist kein Bild, wird der Platz leer gefüllt - das
    Telefon soll nicht bis zur vollen Geduld auf ein Bild warten, das nie
    kommt."""
    monkeypatch.setattr(watchdog_modul, "KLINGEL_BILD_WARTEZEIT", 0.05)
    hub, wache, gemeldet = await _hub_mit_klingel()
    try:
        async def schweigt(_entity):
            await asyncio.sleep(10)
            return b"zu spaet"

        await _mit_tuerkamera(hub, schweigt)
        await hub.registry.update_state("ring.haustuere", {"ring": "on"})
        await _bis_gemeldet(gemeldet)

        assert len(gemeldet) == 1
        bild = gemeldet[0]["image"]
        assert await hub.snapshots.warten(_token(bild), geduld=2.0) is None
    finally:
        await wache.stop()
        await hub.stop()


async def test_eine_kaputte_kamera_verschluckt_die_klingel_nicht():
    hub, wache, gemeldet = await _hub_mit_klingel()
    try:
        async def kaputt(_entity):
            raise RuntimeError("Kamera antwortet mit Unsinn")

        await _mit_tuerkamera(hub, kaputt)
        await hub.registry.update_state("ring.haustuere", {"ring": "on"})
        await _bis_gemeldet(gemeldet)

        assert len(gemeldet) == 1
        bild = gemeldet[0]["image"]
        assert await hub.snapshots.warten(_token(bild), geduld=1.0) is None
    finally:
        await wache.stop()
        await hub.stop()


async def test_das_bild_bleibt_auch_im_sammeleimer_der_runde_dabei():
    """Klingelt es mitten in einer Runde des Wächters, sammelt `_notify`
    erst - und das Bild darf dabei nicht abfallen."""
    hub = Hub(HubConfig(api=ApiConfig(), integrations=[], automations=[]))
    await hub.start()
    wache = Watchdog(hub)
    gesendet: list = []

    async def senden(title, body, category="outage", to=None, data=None, entity_id=None, image=None):
        gesendet.append(image)

    wache._senden = senden  # type: ignore[method-assign]
    try:
        wache._eimer = []
        await wache._notify("Es klingelt: Haustüre", "Jemand steht vor der Türe.", "doorbell",
                            image="https://haus.example/bild")
        eimer, wache._eimer = wache._eimer, None
        await wache._eimer_leeren(eimer)
        assert gesendet == ["https://haus.example/bild"]
    finally:
        await hub.stop()
