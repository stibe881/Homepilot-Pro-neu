"""Die drei Abläufe eines Zimmers mit Beamer und Sync Box (Punkt 769).

Der Wunsch aus dem Haus, fürs Büro: «PS zocken», «Switch zocken» und
«Kino Büro» - je ein Knopf, der den Beamer und die Konsole einschaltet,
das Lichtspiel der Hue Sync Box auf dem richtigen Eingang und im
richtigen Modus startet, alles übrige Licht ausmacht und die Google-Box
zum Schweigen bringt.

Solche Szenen legt man sonst in der App an. Hier legt sie der Hub
einmal selbst an, weil er es genauer kann als ein Mensch mit einer
Geräteliste: Welche Lampen «über die Sync laufen», steht im
Entertainment-Bereich der Hue Bridge und nirgends in der App.

Danach gehören sie dem Benutzer - es sind gewöhnliche Szenen, in der
App zu ändern und zu löschen. Deshalb nur einmal (``MERKER``): Wer
«Switch zocken» löscht, soll sie nach dem nächsten Update nicht wieder
vorfinden.

**Der zweite Druck (Punkt 791).** Die Abläufe bleiben aktiv, und der
Knopf leuchtet, solange man zockt. Der zweite Druck stellt nicht «wie
vorher» her, sondern führt einen festen Ausgang (``exit_mode`` «off»,
core/szenenausgang.py): Beamer und Konsole in den Standby, das Lichtspiel
aus, und danach - das «Danach» dieser Szenen - die Deckenleuchten wieder
an, die die Szene beim Auslösen ausgeschaltet hat.

**Die vierte Szene (Punkt 793).** «Spotify Büro» ist eine Kopie von «Kino
Büro» - Beamer, Konsole und Sync Box wie dort, nur im Modus «Musik» und
ohne die Tastenfolge der Kino-Szene (sie startet dort etwas anderes). Die
Musik soll auf der PS5 laufen, über die Spotify-App an der Konsole; die
Tastenfolge dorthin kennt nur das Haus und trägt man im Szeneneditor ein
(Konsole → Tastenfolge). Mehr in docs/spotify-buero.md.

Was der Hub dabei **nicht** kann: die Nintendo Switch einschalten. Sie
hat kein Netz, das man anklopfen könnte, und Nintendos Schnittstelle
(integrations/nintendo.py) ist die Kindersicherung, kein Schalter.
«Switch zocken» stellt alles um sie herum - die Konsole weckt, wer den
Controller in die Hand nimmt.
"""

from __future__ import annotations

import copy
import logging
from typing import TYPE_CHECKING, Any

from .szenenausgang import EXIT_OFF, danach_licht

if TYPE_CHECKING:
    from .hub import Hub

log = logging.getLogger(__name__)

#: Das Zimmer, für das der Hub die Abläufe anlegt.
ZIMMER = "Büro"
#: Unter diesem Eintrag steht in der Ablage, dass es geschehen ist.
MERKER = "spielszenen-buero"

#: Unter diesem Eintrag steht in der Ablage, dass der Ausgang (Punkt 791)
#: an die schon bestehenden Abläufe gekommen ist. Ein eigener Marker:
#: ``MERKER`` sagt nur, dass es sie gibt.
MERKER_AUSGANG = "spielszenen-buero-ausgang"

#: Und hier, dass «Spotify Büro» angelegt wurde (Punkt 793) - ein eigener
#: Marker, weil die Szene erst entsteht, wenn «Kino Büro» samt Ausgang da
#: ist; wer sie danach löscht, bekommt sie nicht wieder.
MERKER_SPOTIFY = "spielszenen-spotify-buero"
SYMBOL_SPOTIFY = "mdi:spotify"
#: Der Modus der Sync Box, in dem die Lampen der Musik folgen statt dem Bild.
MODUS_MUSIK = "music"

#: Wie lange das «Danach» wartet, bevor es die Lampen des Lichtspiels
#: ausschaltet (Sekunden). Beendet die Sync Box ihr Lichtspiel, setzt die
#: Hue Bridge die Lampen nach einem Augenblick selbst auf ihren früheren
#: Zustand zurück - ein «aus» davor würde sie danach wieder anschalten.
WARTE_NACH_LICHTSPIEL = 5

#: Das Nintendo-Zeichen gibt es in den Ionicons nicht; «mdi:» holt es aus
#: den MaterialCommunityIcons (app/src/lib/szenensymbol.ts).
SYMBOL_PS = "logo-playstation"
SYMBOL_SWITCH = "mdi:nintendo-switch"
SYMBOL_KINO = "film-outline"


def kurzname(zimmer: str) -> str:
    """Das Zimmer als Teil einer Szenenkennung: «Büro» → «buero» (rein, testbar)."""
    return zimmer.casefold().replace("ü", "ue").replace("ä", "ae").replace("ö", "oe").replace(" ", "_")


def eingang(box: dict[str, Any], woerter: tuple[str, ...], ersatz: str) -> str:
    """Der Eingang der Sync Box, dessen Name eines der Wörter trägt (rein, testbar).

    Die Eingänge heissen, wie man sie in der Hue-Sync-App getauft hat
    («Playstation», «Nintendo-Switch») - gesucht wird deshalb am Namen,
    und nur wenn keiner passt, gilt der übliche Platz (``ersatz``).
    """
    for eintrag in (box.get("state") or {}).get("inputs") or []:
        name = str((eintrag or {}).get("name") or "").casefold()
        if any(wort in name for wort in woerter) and eintrag.get("key"):
            return str(eintrag["key"])
    return ersatz


def _im_zimmer(geraet: dict[str, Any], zimmer: str) -> bool:
    return geraet.get("room") == zimmer or zimmer in (geraet.get("rooms") or [])


def uebrige_lichter(
    zimmer: str, geraete: list[dict[str, Any]], sync_lampen: list[str] | None
) -> list[str]:
    """Die Lampen des Zimmers, die nicht im Lichtspiel mitlaufen (rein, testbar).

    Einzelne Lampen, keine Gruppen: Eine Gruppe «Büro» enthält beide
    Sorten, und sie auszuschalten nähme dem Lichtspiel die Leisten weg.

    Ist der Entertainment-Bereich unbekannt (``None`` - die Bridge
    antwortete nicht), gelten die Lampen ohne Farbe als «übrig»: Eine
    Lampe, die keine Farbe kann, nimmt die Bridge in keinen
    Entertainment-Bereich auf. Die farbigen bleiben dann stehen - lieber
    eine Lampe zu viel an als das Lichtspiel im Dunkeln.
    """
    raus: list[str] = []
    for geraet in geraete:
        if geraet.get("kind") != "light" or geraet.get("integration") == "group":
            continue
        if not _im_zimmer(geraet, zimmer) or "turn_off" not in (geraet.get("commands") or []):
            continue
        if sync_lampen is None:
            if "set_color" in (geraet.get("commands") or []):
                continue
        elif geraet.get("id") in sync_lampen:
            continue
        raus.append(str(geraet["id"]))
    return raus


def danach(
    zimmer: str, geraete: list[dict[str, Any]], sync_lampen: list[str] | None
) -> list[dict[str, Any]]:
    """Das «Danach» der drei Abläufe (rein, testbar).

    Das Lichtspiel der Sync Box endet mit dem automatischen Aus des
    Ausgangs (core/szenenausgang.py: Sync Box, Konsole, Beamer, in dieser
    Reihenfolge). Danach ist es an dieser Liste:

    1. kurz warten - die Bridge stellt die Lampen nach dem Lichtspiel
       selbst zurück, und erst danach darf «aus» gelten;
    2. jede Lampe des Entertainment-Bereichs aus (ist der Bereich
       unbekannt, fällt dieser Teil weg - ohne Liste gäbe es zu raten);
    3. die Deckenleuchten an, also die Lampen, die die Szene beim
       Auslösen ausgeschaltet hat (``uebrige_lichter``).

    Nur Lampen, die der Hub kennt und ein- und ausschalten kann.
    """
    schaltbar = {
        str(g["id"]): g
        for g in geraete
        if g.get("kind") == "light" and g.get("integration") != "group"
    }
    schritte: list[dict[str, Any]] = []
    sync = [k for k in (sync_lampen or []) if "turn_off" in (schaltbar.get(k) or {}).get("commands", [])]
    if sync:
        schritte.append({"command": "wait", "data": {"seconds": WARTE_NACH_LICHTSPIEL}})
        schritte += [{"entity_id": k, "command": "turn_off"} for k in sync]
    for lampe in uebrige_lichter(zimmer, geraete, sync_lampen):
        if "turn_on" in (schaltbar.get(lampe) or {}).get("commands", []):
            schritte.append({"entity_id": lampe, "command": "turn_on"})
    return schritte


def spielszenen(
    zimmer: str, geraete: list[dict[str, Any]], sync_lampen: list[str] | None
) -> list[dict[str, Any]]:
    """Die drei Szenen für ein Zimmer (rein, testbar) - leer, wenn Beamer oder Sync Box fehlen.

    Die Reihenfolge der Schritte ist die, in der man es von Hand täte:
    erst dunkel und still, dann Beamer und Konsole, zuletzt das
    Lichtspiel - es findet sein Bild erst, wenn die Konsole eines
    liefert. Fehlt ein Gerät (keine PlayStation im Haus, keine
    Google-Box im Zimmer), fehlt sein Schritt; der Rest bleibt.
    """
    def erstes(integration: str, ueberall: bool = False) -> dict[str, Any] | None:
        passend = [g for g in geraete if g.get("integration") == integration and g.get("kind") != "timer"]
        hier = [g for g in passend if _im_zimmer(g, zimmer)]
        if hier:
            return hier[0]
        # Eine einzige Konsole im Haus ist die gemeinte, auch wenn ihr
        # noch niemand ein Zimmer gegeben hat.
        return passend[0] if ueberall and len(passend) == 1 else None

    beamer = erstes("androidtv")
    box = erstes("hue_sync")
    if beamer is None or box is None:
        return []
    konsole = erstes("playstation", ueberall=True)

    ruhe: list[dict[str, Any]] = [
        {"entity_id": lampe, "command": "turn_off"}
        for lampe in uebrige_lichter(zimmer, geraete, sync_lampen)
    ]
    for geraet in geraete:
        if geraet.get("integration") != "google_cast" or not _im_zimmer(geraet, zimmer):
            continue
        befehle = geraet.get("commands") or []
        befehl = "turn_off" if "turn_off" in befehle else "pause" if "pause" in befehle else None
        if befehl:
            ruhe.append({"entity_id": str(geraet["id"]), "command": befehl})

    def szene(kennung: str, name: str, symbol: str, mit_ps: bool, eingang_key: str, modus: str) -> dict[str, Any]:
        schritte = [*ruhe, {"entity_id": str(beamer["id"]), "command": "turn_on"}]
        if mit_ps and konsole is not None:
            schritte.append({"entity_id": str(konsole["id"]), "command": "turn_on"})
        schritte.append({
            "entity_id": str(box["id"]),
            "command": "turn_on",
            "data": {"input": eingang_key, "mode": modus},
        })
        return {
            "id": kennung,
            "name": name,
            "icon": symbol,
            "room": zimmer,
            "actions": schritte,
            "toggles": True,
            # Der zweite Druck beendet (Punkt 791) und schaltet danach das
            # Deckenlicht an - jede Szene bekommt ihre eigene Liste.
            "exit_mode": EXIT_OFF,
            "exit_actions": copy.deepcopy(nach),
        }

    nach = danach(zimmer, geraete, sync_lampen)
    ps = eingang(box, ("playstation", "ps5", "ps4"), "input1")
    switch = eingang(box, ("switch", "nintendo"), "input2")
    kurz = kurzname(zimmer)
    return [
        szene(f"{kurz}_ps_zocken", "PS zocken", SYMBOL_PS, True, ps, "game"),
        szene(f"{kurz}_switch_zocken", "Switch zocken", SYMBOL_SWITCH, False, switch, "game"),
        szene(f"{kurz}_kino", f"Kino {zimmer}", SYMBOL_KINO, True, ps, "video"),
    ]


def fehlende(neu: list[dict[str, Any]], vorhanden: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Was davon noch nicht da ist (rein, testbar).

    Am Namen im selben Zimmer und an der Kennung: Wer «Kino Büro» schon
    von Hand gebaut hat, bekommt keine zweite daneben.
    """
    kennungen = {str(s.get("id")) for s in vorhanden}
    namen = {(str(s.get("name") or "").casefold(), s.get("room")) for s in vorhanden}
    return [
        s for s in neu
        if s["id"] not in kennungen and (s["name"].casefold(), s.get("room")) not in namen
    ]


async def _sync_lampen(hub: Hub, geraete: list[dict[str, Any]]) -> tuple[list[str] | None, str]:
    """Die Lampen des Entertainment-Bereichs der Sync Box im Büro und sein Name.

    ``None`` heisst unbekannt: keine Box im Zimmer, keine Bridge oder eine,
    die gerade nicht antwortet.
    """
    box = next(
        (g for g in geraete if g.get("integration") == "hue_sync" and _im_zimmer(g, ZIMMER)), None
    )
    sync_lampen: list[str] | None = None
    bereich = str(((box or {}).get("state") or {}).get("area") or ZIMMER)
    hue = hub.integrations.get("hue")
    fragen = getattr(hue, "bereich_lampen", None)
    if box is not None and callable(fragen):
        sync_lampen = await fragen(bereich)
    return sync_lampen, bereich


async def einrichten(hub: Hub) -> list[dict[str, Any]]:
    """Die Abläufe einmal anlegen - Antwort: was dazukam.

    Fehlt der Beamer oder die Sync Box (noch), geschieht nichts und es
    wird nichts vermerkt: Der nächste Start versucht es wieder.
    """
    if any(e.get("id") == MERKER for e in hub.data.get("einmalig")):
        return []
    geraete = [entity.as_dict() for entity in hub.registry.all()]
    sync_lampen, bereich = await _sync_lampen(hub, geraete)
    szenen = spielszenen(ZIMMER, geraete, sync_lampen)
    if not szenen:
        log.info("Abläufe fürs %s: Beamer oder Sync Box fehlen noch - beim nächsten Start wieder", ZIMMER)
        return []
    if sync_lampen is None:
        log.warning(
            "Abläufe fürs %s: Entertainment-Bereich «%s» nicht lesbar - "
            "ausgeschaltet werden nur die Lampen ohne Farbe",
            ZIMMER, bereich,
        )
    vorhanden = hub.data.get("scenes")
    dazu = fehlende(szenen, [*vorhanden, *hub.config.scenes])
    if dazu:
        hub.data.set("scenes", [*vorhanden, *dazu])
    hub.data.set("einmalig", [*hub.data.get("einmalig"), {"id": MERKER}])
    log.info("Abläufe fürs %s angelegt: %s", ZIMMER, ", ".join(s["name"] for s in dazu) or "keine neuen")
    return dazu


def _gefunden(definition: dict[str, Any], eintraege: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Die gespeicherten Szenen, die zu dieser Definition gehören (rein, testbar).

    Wie in ``fehlende``: an der Kennung **oder** an Name und Zimmer. Wer
    «Kino Büro» von Hand gebaut hat, hat dieselbe Szene, auch wenn sie
    eine andere Kennung trägt.
    """
    name = str(definition.get("name") or "").casefold()
    return [
        e for e in eintraege
        if e.get("id") == definition["id"]
        or (str(e.get("name") or "").casefold() == name and e.get("room") == definition.get("room"))
    ]


def arbeiten_danach(
    szene: dict[str, Any], geraete: list[dict[str, Any]], zimmer: str
) -> list[dict[str, Any]]:
    """Das «Danach» für die Szene «Arbeiten» (rein, testbar).

    Von der Szene selbst weiss der Hub nichts ausser dem, was in ihr
    steht - sie gehört dem Nutzer. Drei Fälle, in dieser Reihenfolge:

    1. Sie schaltet selbst Lampen aus (``turn_off`` an einer Lampe, keine
       Gruppe): Genau die kommen danach wieder an.
    2. Sonst die Deckenleuchten des Zimmers - Lampen, deren Name «decke»
       enthält.
    3. Auch das findet sich nicht: leer. Der Aufrufer schreibt das ins Log.
    """
    lampen = {
        str(g["id"]): g
        for g in geraete
        if g.get("kind") == "light" and g.get("integration") != "group"
    }
    aus: list[str] = []
    for aktion in szene.get("actions") or []:
        kennung = str(aktion.get("entity_id") or "")
        if aktion.get("command") == "turn_off" and kennung in lampen and kennung not in aus:
            aus.append(kennung)
    ziele = [k for k in aus if "turn_on" in lampen[k].get("commands", [])]
    if not ziele:
        ziele = danach_licht(zimmer, geraete)
    return [{"entity_id": k, "command": "turn_on"} for k in ziele]


async def nachruesten(hub: Hub) -> list[str]:
    """Den Ausgang an die schon bestehenden Abläufe bringen (Punkt 791).

    ``einrichten`` legt die drei Abläufe nur **einmal** an; in Häusern, in
    denen sie schon stehen, kämen ihre neuen Felder sonst nie an. Diese
    Funktion ergänzt an den gespeicherten Szenen **nur** ``exit_mode`` und
    ``exit_actions`` - nie Name, Symbol oder Aktionen, und nie an einer
    Szene, die ``exit_mode`` schon trägt (was jemand dort eingestellt hat,
    gilt). Dazu die Szene «Arbeiten», falls es sie gibt: ein Ablauf des
    Nutzers mit unbekanntem Inhalt (``arbeiten_danach``).

    Vermerkt wird erst, wenn Beamer und Sync Box da sind - wie bei
    ``einrichten``: Vorher wüsste der Hub nicht, welche Lampen das «Danach»
    anschalten soll, und der nächste Start versucht es wieder. Dasselbe,
    wenn die Hue Bridge angebunden ist, den Entertainment-Bereich aber nicht
    herausgibt: Sonst bekämen die Abläufe ein «Danach» ohne das Aus des
    Lichtspiels, und kein späterer Start holte es nach. Antwort: die Namen
    der Szenen, die ergänzt wurden.
    """
    if any(e.get("id") == MERKER_AUSGANG for e in hub.data.get("einmalig")):
        return []
    geraete = [entity.as_dict() for entity in hub.registry.all()]
    sync_lampen, bereich = await _sync_lampen(hub, geraete)
    definitionen = spielszenen(ZIMMER, geraete, sync_lampen)
    if not definitionen:
        log.info("Ausgang der Abläufe fürs %s: Beamer oder Sync Box fehlen noch - beim nächsten Start wieder", ZIMMER)
        return []
    if sync_lampen is None and hub.integrations.get("hue") is not None:
        # Die Bridge ist da, hat aber nicht geantwortet (oder kennt den
        # Bereich nicht): Ein «Danach» ohne Aus der Sync-Lampen und mit nur
        # den Lampen ohne Farbe wäre ein halber Ausgang - und der Vermerk
        # darunter hiesse, dass der nächste Start es nicht mehr versucht.
        # Lieber nichts ändern und nächstes Mal fragen. Ohne Hue-Anbindung
        # kommt die Antwort nie; dann gilt, was es gibt (wie ``einrichten``).
        log.warning(
            "Ausgang der Abläufe fürs %s: Entertainment-Bereich «%s» nicht lesbar - "
            "beim nächsten Start wieder, bis die Bridge antwortet",
            ZIMMER, bereich,
        )
        return []
    if sync_lampen is None:
        log.warning(
            "Ausgang der Abläufe fürs %s: Entertainment-Bereich «%s» nicht lesbar - "
            "das «Danach» schaltet nur die Lampen ohne Farbe wieder an",
            ZIMMER, bereich,
        )
    gespeichert = hub.data.get("scenes")
    ergaenzt: list[str] = []

    def ausgang_setzen(eintrag: dict[str, Any], danach_schritte: list[dict[str, Any]]) -> None:
        # Nicht an «löst nur aus»: Dort gibt es keinen zweiten Druck.
        if "exit_mode" in eintrag or eintrag.get("toggles") is False:
            return
        eintrag["exit_mode"] = EXIT_OFF
        eintrag["exit_actions"] = copy.deepcopy(danach_schritte)
        ergaenzt.append(str(eintrag.get("name") or eintrag.get("id")))

    for definition in definitionen:
        for eintrag in _gefunden(definition, gespeichert):
            ausgang_setzen(eintrag, definition["exit_actions"])
    for eintrag in gespeichert:
        name = str(eintrag.get("name") or "").strip().casefold()
        if name != "arbeiten" or eintrag.get("room") not in (ZIMMER, None, ""):
            continue
        schritte = arbeiten_danach(eintrag, geraete, ZIMMER)
        if not schritte and "exit_mode" not in eintrag and eintrag.get("toggles") is not False:
            log.warning(
                "Szene «%s»: Kein «Danach» gefunden - sie schaltet keine Lampe aus, und im %s "
                "heisst keine Lampe «Decke». Der zweite Druck schaltet nur aus; ein «Danach» "
                "lässt sich im Szenen-Editor eintragen.",
                eintrag.get("name"), ZIMMER,
            )
        ausgang_setzen(eintrag, schritte)
    if ergaenzt:
        hub.data.set("scenes", gespeichert)
    hub.data.set("einmalig", [*hub.data.get("einmalig"), {"id": MERKER_AUSGANG}])
    log.info("Ausgang der Abläufe fürs %s nachgerüstet: %s", ZIMMER, ", ".join(ergaenzt) or "nichts zu tun")
    return ergaenzt


# ── Spotify Büro (Punkt 793) ───────────────────────────────────────────────


def _kennzeichen(zimmer: str, kennung: str, name: str) -> dict[str, Any]:
    """Was ``_gefunden`` zum Suchen einer Szene braucht."""
    return {"id": f"{kurzname(zimmer)}_{kennung}", "name": f"{name} {zimmer}", "room": zimmer}


def spotify_szene(kino: dict[str, Any], zimmer: str) -> dict[str, Any] | None:
    """«Spotify Büro» aus einer Kopie von «Kino Büro» (rein, testbar) - oder None.

    Der Wunsch aus dem Haus: dasselbe wie «Kino Büro» (die PS5 als Bildquelle
    über die Sync Box zum Beamer), aber mit Spotify, und die Musik läuft
    **auf der PS5**. Die Kopie ist tief - nichts, was an ihr geändert wird,
    berührt das Kino - und trägt:

    - eine neue Kennung, den Namen «Spotify <Zimmer>» und das Symbol
      ``mdi:spotify``; Zimmer und alle übrigen Felder (``toggles``,
      ``auto_off``, ``transition`` …) wie das Kino;
    - an der Sync Box den Modus «music» (der Eingang bleibt);
    - an der Konsole ``turn_on`` statt einer Tastenfolge: Die des Kinos
      öffnet dort eine andere App, und die für Spotify erfindet der Hub
      nicht - sie hängt an der Kachel der Spotify-App im Haus und wird im
      Szeneneditor eingetragen;
    - den Ausgang des Kinos (zweiter Druck: alles aus, danach die Decke an).

    None, wenn es nichts zu kopieren gibt: keine Aktionen oder keine Konsole
    darin - eine Spotify-Szene für die PS5 ohne PS5 wäre keine.
    """
    aktionen = kino.get("actions")
    if not isinstance(aktionen, list) or not aktionen:
        return None
    kopie = copy.deepcopy(kino)
    kopie.update(_kennzeichen(zimmer, "spotify", "Spotify"))
    kopie["icon"] = SYMBOL_SPOTIFY
    schritte: list[dict[str, Any]] = []
    mit_konsole = False
    for schritt in kopie["actions"]:
        kennung = str(schritt.get("entity_id") or "")
        befehl = schritt.get("command")
        if kennung.startswith("playstation."):
            mit_konsole = True
            if befehl == "key_sequence":
                # Wie eine frische Kino-Szene: nur einschalten. Hatte das Kino
                # das schon als eigenen Schritt, braucht es keinen zweiten.
                # Auch ein «ein», das diese Schleife selbst gerade aus einer
                # früheren Tastenfolge gemacht hat, zählt (zwei Tastenfolgen
                # an derselben Konsole gäben sonst zwei «ein» hintereinander).
                if any(
                    a.get("entity_id") == kennung and a.get("command") == "turn_on"
                    for a in (*kopie["actions"], *schritte)
                ):
                    continue
                schritt = {"entity_id": kennung, "command": "turn_on"}
        elif kennung.startswith("hue_sync.") and befehl in ("turn_on", "set_mode"):
            daten = schritt.get("data")
            schritt["data"] = {**(daten if isinstance(daten, dict) else {}), "mode": MODUS_MUSIK}
        schritte.append(schritt)
    if not mit_konsole:
        return None
    kopie["actions"] = schritte
    if kopie.get("toggles") is not False:
        # Der zweite Druck beendet alles - das ist der Sinn der Szene.
        kopie["exit_mode"] = EXIT_OFF
        kopie.setdefault("exit_actions", [])
    return kopie


async def spotify_einrichten(hub: Hub) -> list[dict[str, Any]]:
    """«Spotify Büro» einmal anlegen - Antwort: was dazukam (leer oder eine Szene).

    Der Reihe nach, und jeder Schritt «noch nicht» heisst: nichts anlegen,
    nichts vermerken, der nächste Start versucht es wieder -

    1. ``MERKER_SPOTIFY`` steht schon: nichts (auch nicht, wenn die Szene
       gelöscht wurde);
    2. es gibt «Spotify Büro» schon (Kennung **oder** Name und Zimmer, auch
       von Hand gebaut): nichts anlegen, aber vermerken - es ist erledigt;
    3. es gibt «Kino Büro» (noch) nicht, weil Beamer oder Sync Box fehlen;
    4. «Kino Büro» hat noch keinen Ausgang - ``nachruesten`` (Punkt 791) muss
       zuerst gelaufen sein, sonst erbte die Kopie ein Kino ohne zweiten
       Druck. Eine Szene, die nur auslöst (``toggles`` aus), braucht keinen.

    Eine Szene des Nutzers ändert dieser Dienst nie; er liest «Kino Büro»
    nur und legt daneben eine neue an.
    """
    if any(e.get("id") == MERKER_SPOTIFY for e in hub.data.get("einmalig")):
        return []
    gespeichert = hub.data.get("scenes")
    gesucht = _kennzeichen(ZIMMER, "spotify", "Spotify")
    if _gefunden(gesucht, [*gespeichert, *hub.config.scenes]):
        hub.data.set("einmalig", [*hub.data.get("einmalig"), {"id": MERKER_SPOTIFY}])
        log.info("«%s» gibt es schon - es wird nichts angelegt", gesucht["name"])
        return []
    kino_gesucht = _kennzeichen(ZIMMER, "kino", "Kino")
    treffer = _gefunden(kino_gesucht, gespeichert)
    # Die mit der erwarteten Kennung zuerst: Sie ist die vom Hub angelegte.
    treffer.sort(key=lambda e: e.get("id") != kino_gesucht["id"])
    if not treffer:
        log.info("«%s» fehlt noch - «%s» beim nächsten Start wieder", kino_gesucht["name"], gesucht["name"])
        return []
    kino = treffer[0]
    if "exit_mode" not in kino and kino.get("toggles") is not False:
        log.info(
            "«%s» hat noch keinen Ausgang (Punkt 791) - «%s» beim nächsten Start wieder",
            kino_gesucht["name"], gesucht["name"],
        )
        return []
    szene = spotify_szene(kino, ZIMMER)
    if szene is None:
        log.info(
            "«%s» schaltet keine PlayStation - «%s» wird nicht angelegt (beim nächsten Start wieder)",
            kino_gesucht["name"], gesucht["name"],
        )
        return []
    hub.data.set("scenes", [*gespeichert, szene])
    hub.data.set("einmalig", [*hub.data.get("einmalig"), {"id": MERKER_SPOTIFY}])
    log.info(
        "«%s» angelegt (Kopie von «%s», Sync Box im Modus Musik). Die Tastenfolge, die an der "
        "PlayStation Spotify öffnet, fehlt noch: im Szeneneditor an der Konsole eintragen "
        "(Tastenfolge) - Übersicht in docs/spotify-buero.md",
        szene["name"], kino.get("name"),
    )
    return [szene]
