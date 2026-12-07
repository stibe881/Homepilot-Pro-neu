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

Was der Hub dabei **nicht** kann: die Nintendo Switch einschalten. Sie
hat kein Netz, das man anklopfen könnte, und Nintendos Schnittstelle
(integrations/nintendo.py) ist die Kindersicherung, kein Schalter.
«Switch zocken» stellt alles um sie herum - die Konsole weckt, wer den
Controller in die Hand nimmt.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .hub import Hub

log = logging.getLogger(__name__)

#: Das Zimmer, für das der Hub die Abläufe anlegt.
ZIMMER = "Büro"
#: Unter diesem Eintrag steht in der Ablage, dass es geschehen ist.
MERKER = "spielszenen-buero"

#: Das Nintendo-Zeichen gibt es in den Ionicons nicht; «mdi:» holt es aus
#: den MaterialCommunityIcons (app/src/lib/szenensymbol.ts).
SYMBOL_PS = "logo-playstation"
SYMBOL_SWITCH = "mdi:nintendo-switch"
SYMBOL_KINO = "film-outline"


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
        }

    ps = eingang(box, ("playstation", "ps5", "ps4"), "input1")
    switch = eingang(box, ("switch", "nintendo"), "input2")
    kurz = zimmer.casefold().replace("ü", "ue").replace("ä", "ae").replace("ö", "oe").replace(" ", "_")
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


async def einrichten(hub: Hub) -> list[dict[str, Any]]:
    """Die Abläufe einmal anlegen - Antwort: was dazukam.

    Fehlt der Beamer oder die Sync Box (noch), geschieht nichts und es
    wird nichts vermerkt: Der nächste Start versucht es wieder.
    """
    if any(e.get("id") == MERKER for e in hub.data.get("einmalig")):
        return []
    geraete = [entity.as_dict() for entity in hub.registry.all()]
    box = next(
        (g for g in geraete if g.get("integration") == "hue_sync" and _im_zimmer(g, ZIMMER)), None
    )
    sync_lampen: list[str] | None = None
    bereich = str(((box or {}).get("state") or {}).get("area") or ZIMMER)
    hue = hub.integrations.get("hue")
    fragen = getattr(hue, "bereich_lampen", None)
    if box is not None and callable(fragen):
        sync_lampen = await fragen(bereich)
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
