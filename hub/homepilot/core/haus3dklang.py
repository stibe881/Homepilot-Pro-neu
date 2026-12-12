"""Klang im 3D-Haus (Punkt 789): was die Karten über den Lautsprechern zeigen, rein.

Hinein kommen Geräte in der Form von ``Entity.as_dict()``, die Uhr und die Listen der
Zuspieler; heraus Zahlen, Listen und Entscheidungen. Kein Hub, kein Netz, keine Uhr im
Hintergrund - ``api/routes/haus3dklang.py`` verbindet das mit Anfragen und Rechten.

Fünf Dinge, die man der Datei nicht ansieht:

* **Kein Cover aus dem Netz.** Die Adresse eines Titelbilds stammt vom Zuspieler - bei
  Cast also von jedem, der auf die Box castet. Der Hub holt sie nicht, die Seite
  bekommt sie nicht, und ein Hash davon verriete der Seite nur, *dass* es eines gibt.
  Statt des Covers steht eine Kachel mit dem Anfangsbuchstaben in einer Farbe aus einer
  festen Palette (``farbindex``): Dieselbe Box, derselbe Titel, dieselbe Farbe.
* **Zuspieler sind keine Lautsprecher.** Radio und Spotify sind ``media_player`` ohne
  Bild und ohne Gruppe; ohne diese Ausnahme erschienen sie als Lautsprecher mit Karte
  (am Messstand der Fall). Erkannt werden sie an ihren Befehlen (``ist_traeger``).
  Ebenso wenig sind es die ``media_player`` der Nintendo Switch und von Plex: Eine Box ist,
  was Ton ausgeben kann (``LAUTSPRECHER_BEFEHLE``), sonst stünde die Switch unter «Wo soll es
  spielen?», und ein Start dorthin fiele beim Zuspieler still auf eine andere Box zurück.
* **Bilder gehören dem Bildschirmbild.** Fernseher und Beamer (Geräte mit Bild) bekommen
  keine Karte.
* **Wer etwas starten darf**, steht hier als Frage mit Antwort (``darf_quellen``): Nur
  Erwachsene ohne Raumschranke, die den Zuspieler **sehen**. Kinder nie. Die Raumschranke
  zählt für sich und nicht erst, weil Radio und Spotify meist in keinem Zimmer stehen: Stünde
  einer in einem Zimmer der Teilzeit, dürfte sie sonst starten, was ihr der Entscheid verbietet.
* **Titel, Interpret und Zimmer stehen nie im Log.** Das Log nennt Zahlen
  (``haus3d_klang user=… art=… ok=…``); der Doppeltipp-Schutz hält Schlüssel aus Konto,
  Box und Name nur im Speicher und nur Sekunden.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

#: Erkennung «spielt»: dieselben Wörter wie ``core/haus3d._SPIELT``.
SPIELT = frozenset({"playing", "buffering"})

#: So viele Karten sendet der Hub höchstens (die Seite zeigt auf der Bühne noch weniger).
MAX_KARTEN = 40

#: So viele Sender und Playlists stehen höchstens im Blatt - eine Liste, die man nicht mehr
#: überblickt, ist keine Auswahl.
MAX_LISTE = 60

#: Ein Name, der länger ist, kann kein Sender und keine Playlist sein, die der Hub kennt.
MAX_NAME = 120

#: Wie viele Farben die feste Palette hat (die Seite führt dieselbe Liste: ein Test hält beide gleich).
PALETTE_GROESSE = 8

#: Befehle, an denen man einen Zuspieler erkennt (Radio, Spotify): Er spielt auf anderen Boxen
#: und steht selbst in keinem Zimmer.
TRAEGER_BEFEHLE = frozenset({"play_radio", "play_playlist", "play_on"})

#: Was eine Box können muss, damit sie ein Lautsprecher ist: Lautstärke stellen oder eine Adresse
#: abspielen - dieselben Befehle wie ``core/ton.LAUT_BEFEHLE`` (ein Test hält beide gleich). Die
#: Switch (``set_limit``) und der Plex-Server sind ``media_player`` ohne beides.
LAUTSPRECHER_BEFEHLE = frozenset({"set_volume", "volume_up", "play_url"})

#: Art → (Befehl des Zuspielers, Feld mit dem Namen), wie ``core/musik.FAVORIT_ARTEN``.
ARTEN: Mapping[str, tuple[str, str]] = {
    "station": ("play_radio", "station"),
    "playlist": ("play_playlist", "name"),
}

#: Zwei gleiche Tipps innerhalb dieser Zeit sind ein Doppeltipp (Sekunden).
DOPPELT_S = 2.0
#: Und so viele Starts je Minute und Konto.
JE_MINUTE = 10

SATZ_DOPPELT = "Eben schon gestartet."
SATZ_ZU_OFT = "Zu viele Starts hintereinander - einen Moment."
SATZ_KEIN_RECHT = "Sender und Playlists starten die Erwachsenen im Haus."
SATZ_RAUMSCHRANKE = "Sender und Playlists starten die Erwachsenen, die das ganze Haus sehen - dieses Konto sieht nur einzelne Zimmer."
SATZ_KEIN_ZUSPIELER = "Dieses Konto sieht das Radio und Spotify nicht - Sender und Playlists starten die Erwachsenen im ganzen Haus."
#: Anderer Fall, anderer Satz: Es gibt im Haus gar keinen Zuspieler. Der Satz oben wäre für einen Besitzer, der alles
#: sieht, falsch - er sagte ihm, ihm fehle ein Recht, das er hat.
SATZ_KEIN_ZUSPIELER_IM_HAUS = "Im Haus ist kein Radio und kein Spotify eingerichtet."
SATZ_KEINE_BOX = "Diese Box gibt es nicht."
SATZ_NICHT_ERREICHBAR = "Die Box ist gerade nicht erreichbar."
SATZ_UNBEKANNT = "Das kennt der Hub nicht - vielleicht wurde die Liste geändert."
SATZ_FORM = "Die Anfrage passt nicht - sie braucht eine Box, «station» oder «playlist» und einen Namen."
SATZ_BEFEHL_UNMOEGLICH = "Der Zuspieler kann das nicht."
SATZ_BEFEHL_VERBOTEN = "Das darf dieses Konto nicht."
SATZ_BEFEHL_WEG = "Der Zuspieler ist nicht mehr da."
SATZ_BEFEHL_GESCHEITERT = "Der Zuspieler hat den Start nicht angenommen - Näheres steht im Log des Hubs."


# ── Wer ist ein Lautsprecher? ────────────────────────────────────────────


def _roh(g: Mapping[str, Any]) -> Mapping[str, Any]:
    zustand = g.get("state")
    return zustand if isinstance(zustand, Mapping) else {}


def art_von(g: Mapping[str, Any]) -> str:
    """Die Geräteart als Text, ob Aufzählung oder schon Text (rein, testbar)."""
    art = g.get("kind")
    return str(getattr(art, "value", art))


def ist_abspieler(g: Mapping[str, Any]) -> bool:
    return art_von(g) == "media_player"


def ist_traeger(g: Mapping[str, Any]) -> bool:
    """Ein Zuspieler (Radio, Spotify): er spielt auf Boxen, er ist keine (rein, testbar)."""
    return ist_abspieler(g) and bool(TRAEGER_BEFEHLE & set(g.get("commands") or ()))


def kann_ton(g: Mapping[str, Any]) -> bool:
    """Kann dieses Gerät Ton ausgeben - Lautstärke stellen oder eine Adresse abspielen? (rein, testbar)"""
    return bool(LAUTSPRECHER_BEFEHLE & set(g.get("commands") or ()))


def ist_lautsprecher(g: Mapping[str, Any]) -> bool:
    """Eine einzelne Box: kein Bild, keine Gruppe, kein Zuspieler, und sie kann Ton (rein, testbar)."""
    roh = _roh(g)
    return (
        ist_abspieler(g)
        and kann_ton(g)
        and not roh.get("has_screen")
        and not roh.get("is_group")
        and not ist_traeger(g)
    )


def ist_gruppe(g: Mapping[str, Any]) -> bool:
    """Eine Multiroom-Gruppe von Google Cast ohne Bild (rein, testbar)."""
    roh = _roh(g)
    return (
        ist_abspieler(g)
        and kann_ton(g)
        and bool(roh.get("is_group"))
        and not roh.get("has_screen")
        and not ist_traeger(g)
    )


def ist_ziel(g: Mapping[str, Any]) -> bool:
    """Worauf ein Sender oder eine Playlist gestartet werden darf: Box oder Gruppe (rein, testbar)."""
    return ist_lautsprecher(g) or ist_gruppe(g)


def spielt(g: Mapping[str, Any]) -> bool:
    """Läuft gerade etwas auf dieser Box? Eine nicht erreichbare Box spielt nicht (rein, testbar)."""
    return g.get("available") is not False and str(_roh(g).get("state") or "").lower() in SPIELT


def pausiert(g: Mapping[str, Any]) -> bool:
    return g.get("available") is not False and str(_roh(g).get("state") or "").lower() == "paused"


# ── Die Kachel statt des Covers ──────────────────────────────────────────


def anfangsbuchstabe(*texte: Any) -> str:
    """Der Buchstabe auf der Kachel: der erste Buchstabe oder die erste Ziffer des ersten Textes, der einen hat (rein, testbar).

    Titel zuerst, dann der Name der Box. Ein Text ohne Buchstaben und Ziffern («…», «-») zählt nicht;
    gibt es gar keinen, steht eine Note."""
    for text in texte:
        for zeichen in str(text or ""):
            if zeichen.isalnum():
                return zeichen.upper()[:1]
    return "♪"


#: Was beim Zählen der Wörter als Leerraum gilt - **ausdrücklich** aufgezählt und mit derselben Menge auf der Seite
#: (``LEERRAUM`` in ``klang.js``). ``str.split()`` und JavaScripts ``\s`` trennen je andere Zeichen (Python U+001C bis
#: U+001F und U+0085, JavaScript U+FEFF); verliesse man sich auf beide, wichen Farbe und Kachel bei einem solchen Zeichen
#: im Titel voneinander ab. Die Menge ist der Schnitt: Leerzeichen, Tabulator, Zeilenumbrüche, geschütztes Leerzeichen,
#: die Breitenleerzeichen U+2000 bis U+200A, U+1680, U+2028, U+2029, U+202F, U+205F, U+3000.
LEERRAUM = re.compile("[\t\n\v\f\r \u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+")


def farbindex(*texte: Any) -> int:
    """Eine Zahl von 0 bis ``PALETTE_GROESSE`` - 1, stabil für denselben Text (rein, testbar).

    Nicht ``hash()``: Der ändert sich mit jedem Start des Hubs, und dieselbe Box wechselte mit
    jedem Neustart die Farbe. Gerechnet wird über den ersten Text, der etwas sagt (Titel vor Box),
    mit FNV-1a über die UTF-8-Bytes - und **genau so** auf der Seite (``farbindexFuer`` in ``klang.js``):
    Die Seite rechnet Buchstabe und Farbe aus dem Titel, den sie live hat, damit die Kachel beim
    Titelwechsel nicht bis zur nächsten Abfrage den alten Buchstaben trägt. Ein Test hält beide
    Rechnungen gegeneinander. Kleingeschrieben statt ``casefold``: Das kann JavaScript auch."""
    for text in texte:
        wort = " ".join(t for t in LEERRAUM.split(str(text or "")) if t).lower()
        if wort:
            stand = 0x811C9DC5
            for byte in wort.encode("utf-8"):
                stand = ((stand ^ byte) * 0x01000193) & 0xFFFFFFFF
            return stand % PALETTE_GROESSE
    return 0


# ── Die Karten ───────────────────────────────────────────────────────────


def _zahl(wert: Any) -> float | None:
    if isinstance(wert, bool) or not isinstance(wert, (int, float)):
        return None
    if wert != wert or wert in (float("inf"), float("-inf")):
        return None
    return float(wert)


def faehigkeiten(befehle: Iterable[str]) -> dict[str, bool]:
    """Welche Knöpfe eine Karte zeigt: nur, was die Box wirklich kann (rein, testbar).

    Eine Box ohne ``set_volume`` (Android TV: nur Schritte) bekommt keinen Regler - wie im Raumblatt
    von NeonPlan (``volume_level`` nur mit ``set_volume``, ``core/haus3d._abspieler``)."""
    b = set(befehle)
    return {
        "zurueck": "previous" in b,
        "pause": bool({"pause", "toggle"} & b),
        "weiter": "next" in b,
        "lautstaerke": "set_volume" in b,
        "stumm": "mute" in b,
        # «Durchsage hierher» führt in die Durchsage, und die spricht nur über ``play_url``.
        "durchsage": "play_url" in b,
    }


def karte(g: Mapping[str, Any], ha_id: str, jetzt: float) -> dict[str, Any]:
    """Was eine Karte über einem Lautsprecher zeigt - ohne Adresse, ohne Bild (rein, testbar).

    Die Stelle rechnet weiter (``position`` plus die Zeit seit ``position_at``), nie über die Dauer, und
    steht bei Pause still. ``stand`` ist der Zeitpunkt dieser Rechnung: Die Seite rechnet von dort weiter,
    statt jede Sekunde zu fragen."""
    roh = _roh(g)
    laenge = _zahl(roh.get("duration"))
    stelle = _zahl(roh.get("position"))
    gemeldet = _zahl(roh.get("position_at"))
    laeuft = str(roh.get("state") or "").lower() in SPIELT
    if stelle is not None and laeuft and gemeldet is not None:
        stelle += max(0.0, jetzt - gemeldet)
    if stelle is not None:
        stelle = max(0.0, stelle)
        if laenge is not None and laenge > 0:
            stelle = min(stelle, laenge)
    titel = str(roh.get("track") or "").strip() or None
    name = str(g.get("name") or "")
    lautstaerke = _zahl(roh.get("volume"))
    return {
        "id": ha_id,
        "name": name,
        "raum": g.get("room") or None,
        "spielt": spielt(g),
        "pausiert": pausiert(g),
        "titel": titel,
        "interpret": str(roh.get("artist") or "").strip() or None,
        "app": str(roh.get("app") or "").strip() or None,
        "buchstabe": anfangsbuchstabe(titel, name),
        "farbe": farbindex(titel, name),
        "lautstaerke": round(max(0.0, min(100.0, lautstaerke))) if lautstaerke is not None else None,
        "stumm": roh["muted"] if isinstance(roh.get("muted"), bool) else None,
        "dauer": laenge if laenge is not None and laenge > 0 else None,
        "stelle": round(stelle, 1) if stelle is not None else None,
        "stand": jetzt,
        "kann": faehigkeiten(g.get("commands") or ()),
    }


def zusammenfassen(karten: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Boxen, die im selben Zimmer dasselbe spielen, teilen sich **eine** Karte (rein, testbar).

    Am Messstand standen zwei Karten für zwei Boxen mit demselben Sender übereinander; die obere rutschte
    142 Punkt von ihrer Box weg und über den Rand der Bühne. Zwei Boxen, die dasselbe spielen, sind in
    einem Zimmer fast immer ein Paar oder ein Verbund: eine Karte genügt. Sie gehört der ersten Box (nach
    Namen); die übrigen stehen unter ``mit``. Ohne Zimmer oder Titel wird nichts zusammengelegt."""
    ergebnis: list[dict[str, Any]] = []
    vorhanden: dict[tuple[Any, ...], dict[str, Any]] = {}
    for k in sorted(karten, key=lambda x: (not x["spielt"], str(x["name"]))):
        if not k.get("raum") or not k.get("titel"):
            ergebnis.append({**k, "mit": []})
            continue
        schluessel = (k["raum"], k["titel"], k.get("interpret"), k["spielt"])
        if schluessel in vorhanden:
            vorhanden[schluessel]["mit"].append(k["id"])
        else:
            neu = {**k, "mit": []}
            vorhanden[schluessel] = neu
            ergebnis.append(neu)
    return ergebnis


def sichtbare_karten(
    geraete: Iterable[Mapping[str, Any]], ha_ids: Mapping[str, str | None], jetzt: float
) -> list[dict[str, Any]]:
    """Karten aller **sichtbaren** Lautsprecher, die spielen oder pausiert sind (rein, testbar).

    ``geraete`` ist schon die Liste, die diese Person sehen darf; wer darin fehlt, kommt nirgends vor.
    ``ha_ids``: Hub-Kennung → Kennung der Oberfläche."""
    zeilen: list[dict[str, Any]] = []
    for g in geraete:
        ha_id = ha_ids.get(str(g.get("id")))
        if ha_id is None or not ist_lautsprecher(g):
            continue
        k = karte(g, ha_id, jetzt)
        if k["spielt"] or k["pausiert"]:
            zeilen.append(k)
    zeilen.sort(key=lambda k: (not k["spielt"], k["name"]))
    return zeilen[:MAX_KARTEN]


def boxen_liste(geraete: Iterable[Mapping[str, Any]], ha_ids: Mapping[str, str | None]) -> list[dict[str, Any]]:
    """Die Ziele, die das Blatt zur Wahl stellt: jede sichtbare Box und Gruppe (rein, testbar).

    Auch stille - dorthin soll man etwas starten können. ``erreichbar`` sagt, ob die Box gerade
    antwortet; eine, die es nicht tut, bleibt in der Liste (sie ist da), ist aber nicht wählbar."""
    ziele: list[dict[str, Any]] = []
    for g in geraete:
        ha_id = ha_ids.get(str(g.get("id")))
        if ha_id is None or not ist_ziel(g):
            continue
        ziele.append(
            {
                "id": ha_id,
                "name": str(g.get("name") or ""),
                "raum": g.get("room") or None,
                "gruppe": ist_gruppe(g),
                "erreichbar": g.get("available") is not False,
            }
        )
    ziele.sort(key=lambda z: (z["gruppe"], str(z["raum"] or "~"), z["name"]))
    return ziele[:MAX_LISTE]


# ── Gruppen ──────────────────────────────────────────────────────────────


def mitglieder_filtern(mitglieder: Iterable[str], sichtbar: Iterable[str]) -> list[str]:
    """Nur Mitglieder, die der Betrachter sehen darf, ohne Doppelte (rein, testbar).

    Die Gruppe selbst kann er sehen, ein Mitglied im Kinderzimmer nicht: Es steht dann weder in der Liste
    noch als Linie. (Die Linien rechnet die Seite: Nur sie kennt die Plätze im Bild.)"""
    erlaubt = set(sichtbar)
    gesehen: set[str] = set()
    heraus: list[str] = []
    for m in mitglieder:
        if m in erlaubt and m not in gesehen:
            gesehen.add(m)
            heraus.append(m)
    return heraus


def gruppen_zeilen(
    geraete: Iterable[Mapping[str, Any]],
    ha_ids: Mapping[str, str | None],
    mitglieder: Mapping[str, tuple[list[str], str]],
) -> list[dict[str, Any]]:
    """Die Gruppen, die diese Person sieht, mit den Mitgliedern, die sie sieht (rein, testbar).

    ``mitglieder``: Hub-Kennung der Gruppe → (Hub-Kennungen der Mitglieder, ``gelesen`` oder ``unbekannt``) -
    der Zwischenspeicher des Dienstes. Die Mitglieder werden **hier** auf die sichtbaren Boxen zurückgenommen
    und erst dann in Kennungen der Oberfläche übersetzt: Eine Box, die diese Person nicht sieht, steht nicht
    einmal als Zahl in der Antwort. Eine Gruppe, die nicht spielt, bringt keine Mitglieder mit - die Linien
    zeichnet die Seite nur für spielende Gruppen."""
    sichtbar_hub = {str(g.get("id")) for g in geraete if ist_lautsprecher(g) and ha_ids.get(str(g.get("id")))}
    zeilen: list[dict[str, Any]] = []
    for g in geraete:
        ha_id = ha_ids.get(str(g.get("id")))
        if ha_id is None or not ist_gruppe(g):
            continue
        roh, stand = mitglieder.get(str(g.get("id")), ([], "unbekannt"))
        sichtbare = mitglieder_filtern(roh, sichtbar_hub) if spielt(g) else []
        zeilen.append(
            {
                "id": ha_id,
                "name": str(g.get("name") or ""),
                "spielt": spielt(g),
                "mitglieder": [str(ha_ids[m]) for m in sichtbare if ha_ids.get(m)],
                "stand": stand if stand == "gelesen" else "unbekannt",
            }
        )
    zeilen.sort(key=lambda z: z["name"])
    return zeilen


# ── Sender, Playlists, Favoriten ─────────────────────────────────────────


def _namen(liste: Any) -> list[str]:
    if not isinstance(liste, (list, tuple)):
        return []
    sauber: list[str] = []
    for n in liste:
        if isinstance(n, str) and n.strip() and len(n.strip()) <= MAX_NAME and n.strip() not in sauber:
            sauber.append(n.strip())
    return sauber


def quellen(
    traeger: Iterable[tuple[str, Mapping[str, Any]]],
    favoriten: Iterable[Mapping[str, Any]],
    sichtbar: Iterable[str],
) -> dict[str, Any]:
    """Was das Blatt anbietet: Sender, Playlists, Favoriten (rein, testbar).

    ``traeger``: (Kennung der Oberfläche, Gerät) der Zuspieler. Nur die, die diese Person **sieht**
    (``sichtbar``), bieten etwas an: Wer sie nicht bedienen kann, soll auch nichts zur Wahl haben. Ein
    Favorit zählt nur, wenn ein sichtbarer Zuspieler seinen Namen führt - sonst stünde er da und liesse
    sich nicht starten. Die Boxen, auf die er zeigt, spielen hier keine Rolle: Gestartet wird dort, wo
    man es im Blatt wählt."""
    erlaubt = set(sichtbar)
    sender: list[str] = []
    listen: list[str] = []
    for ha_id, g in sorted(traeger, key=lambda t: t[0]):
        if ha_id not in erlaubt:
            continue
        roh = _roh(g)
        befehle = set(g.get("commands") or ())
        if "play_radio" in befehle:
            sender += [n for n in _namen(roh.get("stations")) if n not in sender]
        if "play_playlist" in befehle:
            listen += [n for n in _namen(roh.get("playlists")) if n not in listen]
    meine: list[dict[str, str]] = []
    for f in favoriten:
        art = str(f.get("kind") or "")
        name = str(f.get("name") or "").strip()
        if art not in ARTEN or not name:
            continue
        bekannt = sender if art == "station" else listen
        eintrag = {"art": art, "name": name}
        if name in bekannt and eintrag not in meine:
            meine.append(eintrag)
    return {
        "favoriten": meine[:MAX_LISTE],
        "sender": sender[:MAX_LISTE],
        "playlists": listen[:MAX_LISTE],
    }


def quelle_finden(
    art: str, name: str, traeger: Iterable[tuple[str, Mapping[str, Any]]], sichtbar: Iterable[str]
) -> tuple[str, str, str] | None:
    """Welcher Zuspieler startet diesen Sender oder diese Playlist? (rein, testbar)

    Ergibt ``(Hub-Kennung des Zuspielers, Befehl, Feldname)`` oder ``None``. Gesucht wird nur unter den
    **sichtbaren** Zuspielern und nur unter denen, die den Namen **wirklich in ihrer Liste** führen - ein
    erfundener Name erreicht nie einen Zuspieler, und ein Zuspieler, den diese Person nicht sieht, nie sie.
    Führen zwei denselben Namen, gewinnt der mit der kleineren Kennung: Es soll nicht vom Zufall der
    Reihenfolge abhängen, wo die Musik herkommt."""
    if art not in ARTEN or not isinstance(name, str):
        return None
    befehl, feld = ARTEN[art]
    erlaubt = set(sichtbar)
    treffer: list[str] = []
    for ha_id, g in traeger:
        if ha_id not in erlaubt or befehl not in (g.get("commands") or ()):
            continue
        roh = _roh(g)
        liste = _namen(roh.get("stations" if art == "station" else "playlists"))
        if name in liste:
            treffer.append(str(g.get("id")))
    if not treffer:
        return None
    return sorted(treffer)[0], befehl, feld


def darf_quellen(
    ist_kind: bool,
    darf_steuern: bool,
    zuspieler_sichtbar: bool,
    hat_raumschranke: bool = False,
    zuspieler_im_haus: bool = True,
) -> tuple[bool, str]:
    """Darf diese Person Sender, Playlists und Favoriten starten? (rein, testbar)

    Ergibt ``(ja, Satz)``. Nur Erwachsene, die steuern dürfen, **keine Raumschranke** haben und das Radio
    oder Spotify sehen. Kinder nie (Entscheid des Nutzers). Eine Person mit Raumschranke (Teilzeit)
    ebenso nicht - und zwar aus eigenem Grund, nicht erst, weil die Zuspieler in keinem Zimmer stehen:
    Stünde einer in einem ihrer Zimmer, sähe sie ihn, und die Antwort wäre sonst ein Ja. Das Probierkonto
    sieht alles und darf alles - dass dabei nichts startet, entscheidet die Befehlsroute (Testmodus),
    nicht diese Frage.

    Fehlt der Zuspieler, unterscheidet der Satz zwei Gründe: ``zuspieler_im_haus`` (gibt es im Haus überhaupt
    einen, auch einen, den diese Person nicht sieht?) verneint, ist niemandem ein Recht abgegangen - es gibt
    schlicht nichts zu starten; bejaht, aber ``zuspieler_sichtbar`` verneint, liegt es an der Sicht des Kontos."""
    if ist_kind or not darf_steuern:
        return False, SATZ_KEIN_RECHT
    if hat_raumschranke:
        return False, SATZ_RAUMSCHRANKE
    if not zuspieler_sichtbar:
        return False, (SATZ_KEIN_ZUSPIELER if zuspieler_im_haus else SATZ_KEIN_ZUSPIELER_IM_HAUS)
    return True, ""


def satz_zum_status(status: int) -> str:
    """Der feste Satz zu einer Absage der Befehlsroute (rein, testbar).

    Die Befehlsroute antwortet mit dem Text der Integration (``HomePilotError``) und der Kennung des
    Geräts - darin stehen Adressen und Boxnamen. Ins Blatt und ins Log gehört das nicht: Das Blatt
    bekommt je Statuscode einen Satz, der nichts verrät."""
    return {
        400: SATZ_BEFEHL_UNMOEGLICH,
        403: SATZ_BEFEHL_VERBOTEN,
        404: SATZ_BEFEHL_WEG,
    }.get(status, SATZ_BEFEHL_GESCHEITERT)


def traeger_waehlen(
    box_name: str | Iterable[str], kandidaten: Iterable[Mapping[str, Any]]
) -> tuple[str | None, str]:
    """Welcher Zuspieler trägt die Musik, die gerade auf dieser Box läuft? (rein, testbar)

    **Die eine Regel** für «wer zieht um?»: Der Tonmeister (``ton.traeger_fuer``, für das Verschieben von
    Hand und die Durchsage) und die Musik, die der Bewegung folgt (Punkt 790), fragen beide hier. Früher
    nahm ``ton._umzugsfaehig`` den **ersten** Zuspieler, dessen Ziel so heisst wie die Box - auch einen, der
    längst etwas anderes tut. Am Messstand zog deshalb das Radio um, das noch auf die Box eingetragen war,
    während die Playlist stehen blieb. Hier zählen nur Zuspieler, die **spielen**; gibt es keinen, bleibt es
    (nichts zum Mitnehmen), gibt es zwei, bleibt es auch (wer trägt?).

    ``box_name``: der Name, unter dem der Zuspieler die Box führt - oder mehrere (Spotify meldet eine in der
    App umbenannte Box unter ihrem Anzeigenamen, siehe ``uebersetzte_namen`` in ``integrations/spotify.py``).
    ``kandidaten``: Geräte mit dem Befehl ``play_on``."""
    namen = {box_name} if isinstance(box_name, str) else {str(n) for n in box_name}
    namen.discard("")
    spielend = [
        c
        for c in kandidaten
        if "play_on" in (c.get("commands") or ())
        and str(_roh(c).get("device") or "") in namen
        and str(_roh(c).get("state") or "").lower() in SPIELT
    ]
    if not spielend:
        return None, "keiner"
    if len(spielend) > 1:
        return None, "mehrdeutig"
    return str(spielend[0].get("id")), "ok"


# ── Doppeltipp und Rate ─────────────────────────────────────────────────────


class Tippschutz:
    """Schützt vor dem Doppeltipp und vor einer Flut von Starts (rein, mit ``jetzt`` von aussen).

    Zwei Regeln, beide je Konto: **derselbe Start auf dieselbe Box** innerhalb von ``DOPPELT_S`` ist ein
    Doppeltipp - und höchstens ``JE_MINUTE`` Starts in der Minute, gleich welche. Beide Absagen sind
    Anwendungsfehler (409), nie 429: Die Brücke liest 429 hausweit als «gebremst». Gleiche Form wie
    ``haus3ddurchsage.Tippschutz``; die Sätze handeln von Musik."""

    def __init__(self) -> None:
        self._zuletzt: dict[tuple[str, str], float] = {}
        self._zeiten: dict[str, list[float]] = {}

    def pruefen(self, user: str, schluessel: str, jetzt: float) -> str | None:
        """``None``, wenn der Start durch darf - sonst der Satz, warum nicht. Merkt ihn sich, wenn er durch darf."""
        for alt in [k for k, t in self._zuletzt.items() if jetzt - t > DOPPELT_S or t > jetzt]:
            del self._zuletzt[alt]
        zeiten = [t for t in self._zeiten.get(user, []) if 0 <= jetzt - t < 60.0]
        if (user, schluessel) in self._zuletzt:
            self._zeiten[user] = zeiten
            return SATZ_DOPPELT
        if len(zeiten) >= JE_MINUTE:
            self._zeiten[user] = zeiten
            return SATZ_ZU_OFT
        self._zuletzt[(user, schluessel)] = jetzt
        zeiten.append(jetzt)
        self._zeiten[user] = zeiten
        return None

    def freigeben(self, user: str, schluessel: str) -> None:
        """Einen Start zurücknehmen, der doch nicht hinausging: Derselbe darf gleich noch einmal."""
        if self._zuletzt.pop((user, schluessel), None) is not None:
            zeiten = self._zeiten.get(user)
            if zeiten:
                zeiten.pop()
