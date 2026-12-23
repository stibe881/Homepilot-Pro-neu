"""Die beiden Weihnachts-Szenen «Weihnachten» und «Bescherung» (Punkt 798).

Der Wunsch aus dem Haus: Zwei Knöpfe auf der Startseite.

* **Weihnachten** - Weihnachtsbaum an, der Ablauf «Licht Eingang» aus (sonst
  geht das Licht im Eingang an, sobald jemand vorbeiläuft) und das Licht im
  Eingang selbst aus, die
  Weihnachts-Playlist in der Lautsprechergruppe «Wohnung», gemischt, in
  Wiederholung, auf 20 Prozent.
* **Bescherung** - alle Lichter aus (auch Eingang und Gang, nur nicht der
  Baum), der Weihnachtsbaum an, und die Abläufe «Licht Gang» und «Licht
  Eingang» ruhen, damit das Haus dunkel bleibt.

Der Hub legt sie beim Start **einmal** an, wie die Büro-Abläufe
(``spielszenen.py``): Danach sind es gewöhnliche Szenen in ``hub.data``, die
man im Szeneneditor ändern oder löschen kann - wer sie löscht, bekommt sie
nicht wieder (``einmalig``). Hier steht nur das Rechnen (Geräte und Abläufe
rein, Szenen raus); das Anlegen macht ``einrichten``.

Zwei Dinge hängen am Haus und werden **gesucht, nicht geraten**: der Baum
(ein Twinkly-Gerät namens «Weihnachtsbaum») und die Abläufe (am Namen). Ohne
Baum legt der Hub nichts an und vermerkt nichts - der nächste Start versucht
es wieder, denn die Twinkly-Anbindung kann noch fehlen. Fehlt nur ein Ablauf
oder Spotify, entsteht die Szene ohne diesen Schritt, und das Log sagt, was
fehlt: Ein halber Knopf, den man im Editor ergänzt, ist besser als keiner.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from .spielszenen import fehlende

if TYPE_CHECKING:
    from .hub import Hub

log = logging.getLogger(__name__)

MERKER = "weihnachtsszenen"
#: Zweiter Vermerk (Punkt 799): Die beiden Szenen halten seitdem den Zustand
#: und nehmen ihn zurück. Häuser, die sie vorher bekamen, tragen sie noch als
#: «löst nur aus» (``toggles: false``) - ``nachruesten`` holt das einmal nach.
MERKER_RUECKWEG = "weihnachtsszenen-rueckweg"
ID_WEIHNACHTEN = "weihnachten"
ID_BESCHERUNG = "bescherung"

#: Wie die Dinge im Haus heissen.
BAUM_NAME = "Weihnachtsbaum"
ABLAUF_EINGANG = "Licht Eingang"
ABLAUF_GANG = "Licht Gang"
#: Die Lautsprechergruppe, in der die Musik laufen soll (eine Cast-Gruppe,
#: die Spotify als Gerät kennt).
MUSIK_GRUPPE = "Wohnung"
#: Die Playlist, als Spotify-Kennung. Aus dem Link
#: ``open.spotify.com/playlist/<Kennung>`` - eine Kennung, kein Geheimnis.
PLAYLIST_URI = "spotify:playlist:3kP8EhF3mMqOcUX2jlAzM3"
LAUTSTAERKE = 20

SYMBOL_WEIHNACHTEN = "mdi:pine-tree"
SYMBOL_BESCHERUNG = "mdi:gift-outline"


def baum_finden(geraete: list[dict[str, Any]]) -> str | None:
    """Die Kennung des Weihnachtsbaums (rein, testbar).

    Ein Twinkly-Gerät mit diesem Namen; steht er an einer anderen
    Integration (eine Steckdose), gilt dasselbe, solange der Name stimmt und
    es sich einschalten lässt. Zwei Treffer sind keiner: Welcher der Baum
    ist, weiss der Hub dann nicht.
    """
    treffer = [
        str(g["id"])
        for g in geraete
        if str(g.get("name") or "").strip().casefold() == BAUM_NAME.casefold()
        and "turn_on" in (g.get("commands") or [])
    ]
    return treffer[0] if len(treffer) == 1 else None


def ablauf_finden(ablaeufe: list[dict[str, Any]], name: str) -> str | None:
    """Die Kennung des Ablaufs mit diesem Namen (rein, testbar) - None, wenn unklar.

    ``ablaeufe``: die gespeicherten und die der config.yaml, je mit ``id``
    und ``alias``. Die Kennung statt des Namens kommt in die Szene, damit
    eine Umbenennung sie nicht entwertet.
    """
    treffer = [
        str(a["id"])
        for a in ablaeufe
        if a.get("id") and str(a.get("alias") or "").strip().casefold() == name.casefold()
    ]
    return treffer[0] if len(treffer) == 1 else None


def spotify_finden(geraete: list[dict[str, Any]]) -> str | None:
    """Die Spotify-Kachel, die Playlisten starten kann (rein, testbar)."""
    for g in geraete:
        if g.get("integration") == "spotify" and "play_playlist" in (g.get("commands") or []):
            return str(g["id"])
    return None


def alle_lichter(geraete: list[dict[str, Any]], ausser: set[str]) -> list[str]:
    """Jedes Licht, das sich ausschalten lässt (rein, testbar).

    **Mit** den Gruppen: Im Haus sind «Eingang» und «Gang» Gruppen, und eine
    Liste nur der Einzellampen hätte beide stehen lassen. Eine Gruppe und ihre
    Lampen doppelt auszuschalten kostet nur zwei Zeilen im Verlauf.
    ``ausser``: was nicht ausgehen darf - der Weihnachtsbaum, der selbst als
    Licht gilt.
    """
    return [
        str(g["id"])
        for g in geraete
        if g.get("kind") == "light"
        and "turn_off" in (g.get("commands") or [])
        and str(g["id"]) not in ausser
    ]


def eingang_lichter(geraete: list[dict[str, Any]], ausser: set[str]) -> list[str]:
    """Die Lichter im Eingang (rein, testbar): im Zimmer «Eingang» oder mit «Eingang» im Namen.

    Gesucht, nicht geraten: Was weder im Zimmer steht noch so heisst, bleibt
    an - und die Szene sagt im Log, dass sie nichts fand.
    """
    treffer = []
    for g in alle_lichter(geraete, ausser):
        info = next(x for x in geraete if str(x["id"]) == g)
        zimmer = {str(z).casefold() for z in [info.get("room"), *(info.get("rooms") or [])] if z}
        if "eingang" in zimmer or "eingang" in str(info.get("name") or "").casefold():
            treffer.append(g)
    return treffer


def weihnachtsszenen(
    geraete: list[dict[str, Any]], ablaeufe: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[str]]:
    """Die beiden Szenen und was fehlte (rein, testbar).

    Leer, wenn es den Baum nicht gibt. Die zweite Liste nennt, was nicht
    gefunden wurde und darum fehlt - für das Log.
    """
    baum = baum_finden(geraete)
    if baum is None:
        return [], [BAUM_NAME]
    fehlt: list[str] = []

    def ablauf(name: str) -> list[dict[str, Any]]:
        kennung = ablauf_finden(ablaeufe, name)
        if kennung is None:
            fehlt.append(f"Ablauf «{name}»")
            return []
        return [{"entity_id": kennung, "command": "automation_disable"}]

    baum_an = {"entity_id": baum, "command": "turn_on"}
    eingang = eingang_lichter(geraete, {baum})
    if not eingang:
        fehlt.append("Lichter im Eingang")

    musik: list[dict[str, Any]] = []
    spotify = spotify_finden(geraete)
    if spotify is None:
        fehlt.append("Spotify")
    else:
        # Ein einziger Schritt: Wiederholung und Lautstärke setzt der Hub
        # nach dem Start selbst (``play_playlist`` in spotify.py). Mehrere
        # Schritte an dieselbe Kachel kennt der Szeneneditor nicht - er
        # zeigte sie dreimal und verstümmelte sie beim Speichern.
        musik = [
            {
                "entity_id": spotify,
                "command": "play_playlist",
                # Gemischt, und zwar gleich beim Start: Sonst beginnt die
                # Playlist jedes Jahr mit demselben Titel.
                "data": {
                    "uri": PLAYLIST_URI,
                    "device": MUSIK_GRUPPE,
                    "shuffle": True,
                    # «all» heisst bei Spotify: die Playlist von vorn, nicht
                    # ein Titel.
                    "repeat": "all",
                    "volume": LAUTSTAERKE,
                },
            },
        ]

    weihnachten = {
        "id": ID_WEIHNACHTEN,
        "name": "Weihnachten",
        "icon": SYMBOL_WEIHNACHTEN,
        "room": None,
        "on_start": True,
        # Kein «toggles: False»: Die Szene bleibt aktiv, und der zweite Druck
        # stellt den Stand von vorhin her - Licht, Ablauf, Musik und
        # Lautstärke (Punkt 799, core/szenenrueckweg.py).
        # Der Ablauf zuerst: Schaltete man erst das Licht aus, könnte er es
        # in dem Augenblick wieder einschalten.
        "actions": [
            baum_an,
            *ablauf(ABLAUF_EINGANG),
            *({"entity_id": k, "command": "turn_off"} for k in eingang),
            *musik,
        ],
    }
    # Erst alles aus, dann der Baum an: Er zählt selbst als Licht.
    bescherung = {
        "id": ID_BESCHERUNG,
        "name": "Bescherung",
        "icon": SYMBOL_BESCHERUNG,
        "room": None,
        "on_start": True,
        "actions": [
            *({"entity_id": k, "command": "turn_off"} for k in alle_lichter(geraete, {baum})),
            baum_an,
            *ablauf(ABLAUF_GANG),
            *ablauf(ABLAUF_EINGANG),
        ],
    }
    return [weihnachten, bescherung], sorted(set(fehlt))


async def einrichten(hub: Hub) -> list[dict[str, Any]]:
    """Die beiden Szenen einmal anlegen - Antwort: was dazukam.

    Ohne Weihnachtsbaum geschieht nichts, und es wird nichts vermerkt.
    """
    if any(e.get("id") == MERKER for e in hub.data.get("einmalig")):
        return []
    geraete = [entity.as_dict() for entity in hub.registry.all()]
    # Die Abläufe laufen noch nicht (der Motor startet nach den Szenen):
    # gelesen werden die Einträge, aus denen er sie baut.
    ablaeufe = [*(hub.config.automations or []), *hub.data.get("automations")]
    szenen, fehlt = weihnachtsszenen(geraete, ablaeufe)
    if not szenen:
        log.info(
            "Weihnachts-Szenen: «%s» gibt es noch nicht - beim nächsten Start wieder", BAUM_NAME
        )
        return []
    if fehlt:
        log.warning(
            "Weihnachts-Szenen ohne: %s - im Szeneneditor ergänzen", ", ".join(fehlt)
        )
    vorhanden = hub.data.get("scenes")
    dazu = fehlende(szenen, [*vorhanden, *hub.config.scenes])
    if dazu:
        hub.data.set("scenes", [*vorhanden, *dazu])
    # Beide Vermerke: Eine frisch angelegte Szene trägt den Rückweg schon, und
    # was jemand später im Editor auf «löst nur aus» stellt, gilt.
    hub.data.set(
        "einmalig", [*hub.data.get("einmalig"), {"id": MERKER}, {"id": MERKER_RUECKWEG}]
    )
    log.info("Weihnachts-Szenen angelegt: %s", ", ".join(s["name"] for s in dazu) or "keine neuen")
    return dazu


async def nachruesten(hub: Hub) -> list[str]:
    """Aus «löst nur aus» wird «bleibt aktiv, nimmt zurück» (Punkt 799).

    Gedacht für Häuser, die die Szenen vor Punkt 799 bekamen: Dort steht
    ``toggles: false`` in der Ablage, und ``einrichten`` legt nichts mehr an.
    Entfernt wird **nur dieses eine Feld** an den beiden Szenen - Name,
    Symbol und Schritte bleiben, wie sie jemand eingestellt hat. Einmal: Wer
    sie danach im Editor wieder auf «löst nur aus» stellt, behält das.

    Ohne den Vermerk von ``einrichten`` geschieht nichts - dann legt es die
    Szenen gleich mit Rückweg an. Antwort: die Namen der geänderten Szenen.
    """
    einmalig = hub.data.get("einmalig")
    if any(e.get("id") == MERKER_RUECKWEG for e in einmalig):
        return []
    if not any(e.get("id") == MERKER for e in einmalig):
        return []
    geaendert: list[str] = []
    neu: list[Any] = []
    for szene in hub.data.get("scenes"):
        if (
            isinstance(szene, dict)
            and szene.get("id") in (ID_WEIHNACHTEN, ID_BESCHERUNG)
            and szene.get("toggles") is False
        ):
            geaendert.append(str(szene.get("name") or szene.get("id")))
            szene = {k: v for k, v in szene.items() if k != "toggles"}
        neu.append(szene)
    if geaendert:
        hub.data.set("scenes", neu)
    hub.data.set("einmalig", [*einmalig, {"id": MERKER_RUECKWEG}])
    if geaendert:
        log.info("Weihnachts-Szenen nehmen jetzt zurück: %s", ", ".join(geaendert))
    return geaendert
