"""Das Bildschirmbild im 3D-Haus: was ein Fernseher oder Monitor zeigt (Punkt 787).

HomePilots eigene Fassung - nicht NeonPlans gesperrte Bildschirm-Erweiterung.
Die Seite legt über die Bildfläche jedes Fernsehers und Monitors im Modell
ein Bild (``haus3d/bildschirm.js``); was darauf steht, entscheidet allein
dieses Modul, und zwar **nur aus dem, was das fragende Konto sehen darf**:

* **Automatisch** - die Farbe der laufenden App, ihr Name und die Titelzeile.
  Kein Cover und nichts aus dem Netz (Entscheid des Nutzers): Wo es ein Bild
  gäbe, steht der Anfangsbuchstabe des Titels auf der Farbfläche.
* **Kamera** - ein Standbild, das die Seite über die vorhandene Bildroute
  (``kamerabild``) holt; hier steht nur, *welche* Kamera.
* **Fühler-Regeln** - «Wenn Fühler X den Zustand Y hat, zeige diese Tafel»:
  gezeichnet (Farbe aus fester Palette, Symbol aus kleiner Auswahl, Text bis
  24 Zeichen), nie ein Foto. Schlösser, Alarmanlage und Kameras sind keine
  Fühler und kommen nirgends vor.
* **Aus** - nichts gezeichnet.

Alles hier ist rein (``(rein, testbar)``): Die Route reicht die Geräte herein,
das Modul weiss vom Hub nichts. Der Fernseher selbst wird nie geschaltet; es gibt
keinen Weg von hier zu einem Befehl.
"""

from __future__ import annotations

import colorsys
import hashlib
import json
import math
import re
from collections.abc import Callable, Iterable, Mapping
from types import SimpleNamespace
from typing import Any

from . import haus3d, livekarten

# ── Feste Grössen ───────────────────────────────────────────────────────

#: Möbel mit einer Bildfläche in NeonPlan 4.1.2 (die Fläche selbst rechnet die
#: Seite, sie steht in ``bildschirm.js``). Eine neue Art in einer aufgefrischten
#: Fassung wird nicht erkannt - das hält ``docs/haus3d.md`` fest.
BILDSCHIRM_ARTEN = ("tv_wall", "tv_board", "desk")
#: So viele Bildschirme führt die Einstellung höchstens.
MAX_BILDSCHIRME = 40
#: So viele Regeln hat ein Bildschirm höchstens.
MAX_REGELN = 6
#: Texte der Tafeln und Vergleichswerte.
MAX_TEXT = 24
#: Die ganze Einstellung (als JSON) bleibt unter dieser Grösse.
MAX_BYTES = 16 * 1024
#: So viele Kameras und Fühler nennt die Auswahl im Blatt höchstens (die Seite kappt gleich);
#: was darüber liegt, meldet die Antwort als Zahl, damit das Blatt es sagen kann.
MAX_AUSWAHL = 200
#: Titelzeilen vom Zuspieler werden so lang höchstens weitergegeben.
MAX_TITEL = 60
#: Kontrast, den die Schrift auf der Farbfläche mindestens erreicht (WCAG AA, normaler Text).
MIN_KONTRAST = 4.5

QUELLEN = ("auto", "kamera", "fuehler", "aus")
VERGLEICHE = ("gleich", "ueber", "unter")
#: Die Symbole der Tafeln (die Seite zeichnet sie als Linienzug, kein Schriftzeichen).
SYMBOLE = ("ausruf", "haken", "kreuz", "tuer", "tropfen", "person")
#: Die Farben der Tafeln. Gespeichert wird der **Name**; nie eine freie Farbe.
PALETTE: dict[str, str] = {
    "rot": "#c62828",
    "orange": "#e65100",
    "gelb": "#f9a825",
    "gruen": "#2e7d32",
    "blau": "#1565c0",
    "violett": "#6a1b9a",
    "grau": "#455a64",
    "dunkel": "#212121",
}

SATZ_FORM = "Die Einstellung hat nicht die erwartete Form."

# Markenfarben der Apps, die ``integrations/androidtv.py:APP_NAMES`` kennt. Der
# Schlüssel ist der Anzeigename in Kleinbuchstaben. Nur Farbe und Name als Text -
# keine Logos.
APP_FARBEN: dict[str, str] = {
    "netflix": "#e50914",
    "youtube": "#ff0000",
    "youtube music": "#ff0033",
    "spotify": "#1db954",
    "disney+": "#113ccf",
    "prime video": "#00a8e1",
    "plex": "#e5a00d",
    "zattoo": "#ffc800",
    "joyn": "#ff3d00",
}

# Einzelne Surrogate (``\ud800``) sind kein Text: JSON lässt sie zu, aber sie lassen
# sich nicht als UTF-8 schreiben - die Antwort des Hubs wäre sonst eine 500 oder eine
# englische Meldung von Python («surrogates not allowed»), die die Seite dem
# Einrichtenden hinhält. Darum zählen sie hier als Steuerzeichen.
_STEUER = re.compile(r"[\x00-\x1f\x7f-\x9f\ud800-\udfff  ]")
# Eine Zahl, wie die Seite sie liest (``Number(...)``): ohne Unterstriche, ohne «nan» und «inf».
# Pythons ``float`` nähme «1_000», «nan», «inf» und «1e999» an; die Seite lehnt sie ab, und der
# Hub soll dasselbe meinen wie die Seite (Punkt 787, Nachbesserung).
_ZAHL = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?")
_MOEBEL_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
_FUEHLER_ID = re.compile(r"(?:sensor|binary_sensor)\.[a-z0-9_]{1,100}")
_KAMERA_ID = re.compile(r"camera\.[a-z0-9_]{1,100}")
# Woran ein Bildschirm hängen darf: Was ein Fernseher, Monitor oder Schalter sein kann.
# Schloss, Alarmanlage und Kamera nie - ein Möbel, das (aus Versehen oder Absicht) daran
# gebunden ist, zeigt weder deren Zustand noch deren Namen.
_GEBUNDEN = re.compile(r"(?:media_player|switch|light|sensor|binary_sensor|vacuum)\.[a-z0-9_]{1,100}")


# ── Farbe und Lesbarkeit ────────────────────────────────────────────────


def _linear(c: float) -> float:
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def leuchtdichte(hexfarbe: str) -> float:
    """Die relative Leuchtdichte nach WCAG, aus ``#rrggbb`` (rein, testbar)."""
    r, g, b = (int(hexfarbe[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * _linear(r) + 0.7152 * _linear(g) + 0.0722 * _linear(b)


def kontrast(a: str, b: str) -> float:
    """Das Kontrastverhältnis zweier Farben, 1 bis 21 (rein, testbar)."""
    hell, dunkel = sorted((leuchtdichte(a), leuchtdichte(b)), reverse=True)
    return (hell + 0.05) / (dunkel + 0.05)


def schriftfarbe(hintergrund: str) -> str:
    """Weiss oder fast Schwarz - was auf dem Grund besser lesbar ist (rein, testbar)."""
    return "#ffffff" if kontrast(hintergrund, "#ffffff") >= kontrast(hintergrund, "#111111") else "#111111"


def app_farbe(app_id: str | None, app_name: str | None) -> str | None:
    """Die Farbe einer laufenden App (rein, testbar): Tabelle, sonst stabil aus der Kennung.

    Eine unbekannte App bekommt jedes Mal dieselbe Farbe (SHA-1 der Kennung,
    nie ein Zufall). Sie wird so lange abgedunkelt, bis weisse Schrift darauf
    4,5 : 1 erreicht: Mit fester Helligkeit fielen von 2000 Kennungen gut 30
    durch die Grenze - Gelb und Grün brauchen mehr Abdunkelung als Blau.
    ``None``, wenn es weder Kennung noch Namen gibt."""
    name = " ".join(str(app_name or "").lower().split())
    if name in APP_FARBEN:
        return APP_FARBEN[name]
    schluessel = str(app_id or app_name or "").strip().lower()
    if not schluessel:
        return None
    zahl = int.from_bytes(hashlib.sha1(schluessel.encode()).digest()[:2], "big")
    hell = 0.42
    while True:
        r, g, b = colorsys.hls_to_rgb((zahl % 360) / 360, hell, 0.62)
        farbe = f"#{round(r * 255):02x}{round(g * 255):02x}{round(b * 255):02x}"
        if kontrast(farbe, "#ffffff") >= MIN_KONTRAST or hell <= 0.1:
            return farbe
        hell -= 0.02


def kuerzen(text: Any, hoechstens: int = MAX_TITEL) -> str:
    """Ein Text aus fremder Hand, ohne Steuerzeichen und höchstens so lang (rein, testbar).

    Titel und App-Namen kommen vom Zuspieler - und damit von jedem Sender im
    Heimnetz. Die Seite zeichnet sie als Text, nie als Markup; trotzdem geht
    nichts weiter, was eine Zeile sprengt."""
    sauber = " ".join(_STEUER.sub(" ", str(text or "")).split())
    return sauber if len(sauber) <= hoechstens else sauber[: hoechstens - 1].rstrip() + "…"


def anfangsbuchstabe(text: Any) -> str | None:
    """Das erste Zeichen eines Titels, gross - oder ``None`` (rein, testbar).

    Statt eines Covers (Entscheid des Nutzers: nichts aus dem Netz holen)."""
    for zeichen in str(text or ""):
        if zeichen.isalnum():
            return zeichen.upper()
    return None


# ── Was ein Bildschirm zeigt ────────────────────────────────────────────


def _als_objekt(d: Mapping[str, Any]) -> SimpleNamespace:
    return SimpleNamespace(
        id=d.get("id"),
        kind=d.get("kind"),
        label=d.get("name"),
        room=d.get("room"),
        integration=d.get("integration"),
        state=d.get("state") or {},
        commands=d.get("commands") or [],
        available=d.get("available", True),
    )


def _leer(an: bool) -> dict[str, Any]:
    return {"an": an, "app": None, "farbe": None, "schrift": None, "titel": None, "zeichen": None}


def inhalt(entity: Mapping[str, Any] | None, sichtbare: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Was das Gerät hinter einem Bildschirm zeigt (rein, testbar).

    ``entity`` ist das Gerät, an das das Möbel gebunden ist (``None``: keines).
    ``sichtbare`` sind **alle Geräte, die das fragende Konto sieht** - nur aus
    ihnen werden Zwillinge gebildet: Ein Zwilling, den es nicht sieht, spendet
    weder App noch Titel, die Zusammenlegung verriete sonst, was im Haus läuft.

    Ein Fernseher ist «an», wenn sein Zustand in ``livekarten.TV_AN`` steht und
    es kein Geisterbild ist (Cast hält die letzte Sitzung fest, während der
    Android-TV-Zwilling verlässlich «aus» meldet); Zwillinge (Cast plus
    Android TV im selben Raum oder mit demselben Namen) legt ``tv_auswahl``
    zusammen, eine Konsole bleibt ein eigener Bildschirm - dieselben Regeln wie
    bei der Live-Karte auf dem Sperrbildschirm. Ein Schalter oder Licht ist «an»,
    wenn es brennt; er weiss nicht, was läuft. Ohne Gerät gilt der Bildschirm als
    an (wer eine Quelle wählt, will sie sehen).

    Rückgabe: ``an``, ``app`` (Name), ``farbe`` und ``schrift`` (``#rrggbb``),
    ``titel`` (Zeile) und ``zeichen`` (Anfangsbuchstabe des Titels), alles
    ausser ``an`` auch ``None``."""
    if entity is None:
        return _leer(True)
    if entity.get("available", True) is False:
        return _leer(False)
    if entity.get("kind") != "media_player":
        gemeldet = haus3d.zustand(dict(entity))
        return _leer(gemeldet is not None and gemeldet["state"] == "on")

    ich = _als_objekt(entity)
    lage = str(ich.state.get("state") or "").lower()
    andere = [_als_objekt(d) for d in sichtbare if d.get("id") != entity.get("id") and d.get("kind") == "media_player"]
    if lage not in livekarten.TV_AN or livekarten.geisterbild(ich, [*andere, ich]):
        return _leer(False)
    if not ich.state.get("has_screen"):
        # Ein Lautsprecher ist kein Bildschirm: Er ist an, zeigt aber nichts.
        return _leer(True)
    gruppe = (
        [ich]
        if livekarten.eigenstaendig(ich)
        else [ich, *(o for o in andere if not livekarten.eigenstaendig(o) and livekarten.sind_zwillinge(ich, o))]
    )
    laufend = [m for m in gruppe if str(m.state.get("state") or "").lower() in livekarten.TV_AN]
    _gewinner, app = livekarten.tv_auswahl(laufend)[0]
    app_kennung = next((m.state.get("app_id") for m in gruppe if m.state.get("app_id")), None)
    name = kuerzen(app, MAX_TEXT) or None
    farbe = app_farbe(app_kennung, name)
    # Der Titel: was ein Mitglied der Gruppe als Titel meldet und nicht bloss
    # den Namen der App wiederholt (beim Android TV ist ``track`` der App-Name).
    titel = None
    for mitglied in gruppe:
        spur = kuerzen(mitglied.state.get("track"))
        if spur and spur.casefold() != (name or "").casefold():
            interpret = kuerzen(mitglied.state.get("artist"), MAX_TEXT)
            titel = kuerzen(f"{spur} · {interpret}" if interpret else spur)
            break
    return {
        "an": True,
        "app": name,
        "farbe": farbe,
        "schrift": schriftfarbe(farbe) if farbe else None,
        "titel": titel,
        "zeichen": anfangsbuchstabe(titel),
    }


# ── Fühler-Regeln ───────────────────────────────────────────────────────


def tafel_aus(regel: Mapping[str, Any]) -> dict[str, Any]:
    """Die Tafel einer Regel mit aufgelöster Farbe (rein, testbar): Farbe, Schrift, Symbol, Text."""
    tafel = regel["tafel"]
    farbe = PALETTE[tafel["farbe"]]
    return {
        "farbe": farbe,
        "schrift": schriftfarbe(farbe),
        "symbol": tafel.get("symbol"),
        "text": tafel.get("text") or "",
    }


def zahl_aus(text: Any) -> float | None:
    """Ein Text als endliche Zahl - oder ``None`` (rein, testbar).

    Nur, was die Seite auch als Zahl liest: «21.5», «-3», «1e3». «nan», «inf», «1e999»
    (läuft über) und «1_000» sind keine - sonst nähme der Hub Regeln an, die die Seite
    ablehnt, und ein Fühler, der «inf» meldet, träfe jede «über»-Regel."""
    if not isinstance(text, str):
        return None
    sauber = text.strip()
    if not _ZAHL.fullmatch(sauber):
        return None
    try:
        zahl = float(sauber)
    except ValueError:
        return None
    return zahl if math.isfinite(zahl) else None


def regel_trifft(regel: Mapping[str, Any], zustand: str | None) -> bool:
    """Trifft diese Regel auf den Zustand eines Fühlers zu? (rein, testbar)

    ``gleich`` vergleicht Text ohne Beachtung der Gross-/Kleinschreibung
    (``on``, ``off``, ``unavailable``, auch ``21.5``); ``ueber`` und ``unter``
    brauchen eine Zahl auf beiden Seiten - ein Zustand wie «unavailable» trifft
    nie. Ohne Zustand (Fühler unbekannt) trifft nichts zu."""
    if zustand is None:
        return False
    wert = str(regel.get("wert", ""))
    art = regel.get("vergleich", "gleich")
    if art == "gleich":
        return zustand.strip().casefold() == wert.strip().casefold()
    links, rechts = zahl_aus(zustand), zahl_aus(wert)
    if links is None or rechts is None:
        return False
    return links > rechts if art == "ueber" else links < rechts


def tafel_waehlen(regeln: Iterable[Mapping[str, Any]], zustaende: Mapping[str, str]) -> dict[str, Any] | None:
    """Die Tafel der **ersten** Regel, die zutrifft - oder ``None`` (rein, testbar)."""
    for regel in regeln:
        if regel_trifft(regel, zustaende.get(str(regel.get("fuehler")))):
            return tafel_aus(regel)
    return None


# ── Was ein Konto von einer Einstellung sieht ───────────────────────────


def quelle_fuer(
    quelle: Mapping[str, Any] | None,
    sieht_kamera: Callable[[str], bool],
) -> dict[str, Any]:
    """Die Quelle eines Bildschirms, wie sie für dieses Konto gilt (rein, testbar).

    Eine Kamera, die das Konto nicht sehen darf, fällt auf «Automatisch»
    zurück - **ohne Hinweis**: Dass es sie gibt, wäre schon ein Leck."""
    if not isinstance(quelle, Mapping):
        return {"art": "auto"}
    art = quelle.get("art")
    if art == "kamera":
        kennung = str(quelle.get("id") or "")
        return {"art": "kamera", "id": kennung} if kennung and sieht_kamera(kennung) else {"art": "auto"}
    if art in ("fuehler", "aus"):
        return {"art": str(art)}
    return {"art": "auto"}


def regeln_fuer(
    regeln: Iterable[Mapping[str, Any]] | None, sieht_fuehler: Callable[[str], bool]
) -> list[dict[str, Any]]:
    """Die Regeln ohne die, deren Fühler das Konto nicht sehen darf (rein, testbar).

    Auch dem, der einrichtet: Eine Regel nennt die Kennung des Fühlers, und
    wer ein Gerät nicht sieht, erfährt auch nicht, dass es eines gibt."""
    return [dict(r) for r in regeln or [] if sieht_fuehler(str(r.get("fuehler")))]


# ── Die Form der Einstellung ────────────────────────────────────────────


def _text(roh: Any, was: str, *, leer_ok: bool = False) -> str:
    if not isinstance(roh, str):
        raise ValueError(f"{was}: erwartet ist ein Text.")
    if _STEUER.search(roh):
        raise ValueError(f"{was}: enthält ein Steuerzeichen oder ein ungültiges Zeichen.")
    text = " ".join(roh.split())
    if len(text) > MAX_TEXT:
        raise ValueError(f"{was}: höchstens {MAX_TEXT} Zeichen.")
    if not text and not leer_ok:
        raise ValueError(f"{was}: darf nicht leer sein.")
    return text


def _nur_schluessel(roh: Any, erlaubt: set[str], was: str) -> dict[str, Any]:
    if not isinstance(roh, dict):
        raise ValueError(f"{was}: {SATZ_FORM}")
    # Der Name des fremden Feldes steht bewusst **nicht** im Satz: Er kommt vom Aufrufer, kann ein
    # einzelnes Surrogat tragen (dann liesse sich die Antwort nicht als UTF-8 schreiben - eine 500)
    # oder 15 KB lang sein. Wo ein Satz Eingabe wiederholte, steckte dieselbe Fehlerklasse
    # (Befund recht1-B6 und recht2-N1); darum wiederholt kein Satz dieses Moduls mehr, was kam.
    if set(roh) - erlaubt:
        raise ValueError(f"{was}: unbekanntes Feld.")
    return roh


def quelle_pruefen(roh: Any, kamera_ok: Callable[[str], bool] | None = None) -> dict[str, Any]:
    """Die Quelle eines Bildschirms prüfen (rein, testbar). Wirft ``ValueError`` mit einem deutschen Satz.

    ``kamera_ok`` fragt, ob es diese Kamera für den Einrichtenden gibt: ohne die Frage
    (beim Lesen vom Datenträger) zählt nur die Form. Dass eine Kamera nicht da ist und
    dass der Einrichtende sie nicht sehen darf, klingt gleich - dasselbe Verschweigen
    wie beim Lesen (``quelle_fuer``)."""
    quelle = _nur_schluessel(roh, {"art", "id"}, "Quelle")
    art = quelle.get("art")
    if art not in QUELLEN:
        raise ValueError("Quelle: unbekannte Art.")
    if art == "kamera":
        kennung = quelle.get("id")
        if not isinstance(kennung, str) or not _KAMERA_ID.fullmatch(kennung):
            raise ValueError("Quelle: eine Kamera braucht ihre Kennung.")
        if kamera_ok is not None and not kamera_ok(kennung):
            raise ValueError("Quelle: diese Kamera gibt es nicht.")
        return {"art": "kamera", "id": kennung}
    if "id" in quelle:
        raise ValueError("Quelle: nur eine Kamera hat eine Kennung.")
    return {"art": str(art)}


def regel_pruefen(roh: Any, fuehler_ok: Callable[[str], bool] | None = None) -> dict[str, Any]:
    """Eine Fühler-Regel prüfen und in feste Form bringen (rein, testbar).

    Der Fühler ist ein ``sensor`` oder ``binary_sensor`` - nie ein Schloss, die
    Alarmanlage oder eine Kamera (Entscheid des Nutzers: nicht einmal der
    Zustand eines Schlosses steht als Bild auf einem Fernseher). Die Farbe
    kommt aus der Palette, das Symbol aus der kleinen Auswahl. ``fuehler_ok`` wie
    ``kamera_ok`` bei der Quelle: ein Fühler, den es für den Einrichtenden nicht gibt, ist ein
    Fehler und keine Regel, die nie trifft."""
    regel = _nur_schluessel(roh, {"fuehler", "vergleich", "wert", "tafel"}, "Regel")
    fuehler = regel.get("fuehler")
    if not isinstance(fuehler, str) or not _FUEHLER_ID.fullmatch(fuehler):
        raise ValueError("Regel: ein Fühler ist ein Sensor oder Melder - kein Schloss, keine Alarmanlage, keine Kamera.")
    if fuehler_ok is not None and not fuehler_ok(fuehler):
        raise ValueError("Regel: diesen Fühler gibt es nicht.")
    vergleich = regel.get("vergleich", "gleich")
    if vergleich not in VERGLEICHE:
        raise ValueError("Regel: unbekannter Vergleich.")
    wert = _text(regel.get("wert"), "Regel: Wert")
    if vergleich != "gleich" and zahl_aus(wert) is None:
        raise ValueError("Regel: «über» und «unter» brauchen eine Zahl.")
    tafel = _nur_schluessel(regel.get("tafel"), {"farbe", "symbol", "text"}, "Tafel")
    farbe = tafel.get("farbe")
    # PALETTE ist ein dict: Ein Listen- oder Objektwert wäre «unhashable» und gäbe einen
    # TypeError statt des deutschen Satzes - per PUT eine 500, und aus einer
    # handgeschriebenen bildschirme.json hätte er jeden Lesezugriff gestürzt.
    if not isinstance(farbe, str) or farbe not in PALETTE:
        raise ValueError("Tafel: die Farbe muss aus der Palette sein.")
    symbol = tafel.get("symbol")
    if symbol is not None and symbol not in SYMBOLE:
        raise ValueError("Tafel: unbekanntes Symbol.")
    text = _text(tafel.get("text", ""), "Tafel: Text", leer_ok=True)
    if symbol is None and not text:
        raise ValueError("Tafel: braucht ein Symbol oder einen Text.")
    return {
        "fuehler": fuehler,
        "vergleich": str(vergleich),
        "wert": wert,
        "tafel": {"farbe": str(farbe), "symbol": symbol, "text": text},
    }


def bildschirm_pruefen(
    roh: Any,
    kamera_ok: Callable[[str], bool] | None = None,
    fuehler_ok: Callable[[str], bool] | None = None,
) -> dict[str, Any]:
    """Die Einstellung **eines** Bildschirms prüfen (rein, testbar)."""
    einstellung = _nur_schluessel(roh, {"quelle", "regeln"}, "Bildschirm")
    regeln = einstellung.get("regeln", [])
    if not isinstance(regeln, list):
        raise ValueError("Regeln: erwartet ist eine Liste.")
    if len(regeln) > MAX_REGELN:
        raise ValueError(f"Regeln: höchstens {MAX_REGELN} je Bildschirm.")
    return {
        "quelle": quelle_pruefen(einstellung.get("quelle", {"art": "auto"}), kamera_ok),
        "regeln": [regel_pruefen(r, fuehler_ok) for r in regeln],
    }


def einstellung_pruefen(
    roh: Any,
    moebel: Mapping[str, str],
    bisher: Mapping[str, Any] | None = None,
    *,
    kamera_ok: Callable[[str], bool] | None = None,
    fuehler_ok: Callable[[str], bool] | None = None,
) -> dict[str, dict[str, Any]]:
    """Eine Einstellung prüfen und mit der bisherigen zusammenführen (rein, testbar).

    ``roh`` ist ``{"bildschirme": {Möbelkennung: Einstellung | None}}``: Genannte
    Bildschirme ersetzen ihre bisherige Einstellung, ``None`` setzt auf den
    Standard zurück, nicht Genannte bleiben. ``moebel`` ordnet die Kennungen der
    Möbel im Plan ihrer Art zu - ein Möbel, das es nicht gibt oder das keine
    Bildfläche hat, ist ein Fehler. ``kamera_ok`` und ``fuehler_ok`` (Punkt 787, Nachbesserung)
    prüfen, was **neu** gesetzt wird, gegen das, was der Einrichtende sieht - die bisherige
    Einstellung wird nicht noch einmal befragt (ein Gerät kann kurz fehlen). Eingeräumt wird beim Zusammenführen: Was im
    Plan nicht mehr steht, fällt aus der Einstellung. Wirft ``ValueError`` mit
    einem deutschen Satz; Grenzen: 40 Bildschirme, 6 Regeln, 16 KB."""
    koerper = _nur_schluessel(roh, {"bildschirme"}, "Einstellung")
    neu = koerper.get("bildschirme")
    if not isinstance(neu, dict):
        raise ValueError(f"Einstellung: {SATZ_FORM}")
    aus: dict[str, dict[str, Any]] = {
        k: dict(v) for k, v in (bisher or {}).items() if k in moebel and moebel[k] in BILDSCHIRM_ARTEN
    }
    for kennung, einstellung in neu.items():
        if not isinstance(kennung, str) or not _MOEBEL_ID.fullmatch(kennung):
            raise ValueError("Einstellung: eine Möbelkennung hat nicht die erwartete Form.")
        if moebel.get(kennung) not in BILDSCHIRM_ARTEN:
            raise ValueError("Einstellung: dieses Möbel hat keine Bildfläche oder steht nicht im Plan.")
        if einstellung is None:
            aus.pop(kennung, None)
        else:
            aus[kennung] = bildschirm_pruefen(einstellung, kamera_ok, fuehler_ok)
    if len(aus) > MAX_BILDSCHIRME:
        raise ValueError(f"Einstellung: höchstens {MAX_BILDSCHIRME} Bildschirme.")
    if len(_json(aus)) > MAX_BYTES:
        raise ValueError("Einstellung: zu gross (höchstens 16 KB).")
    return aus


def _json(wert: Any) -> bytes:
    return json.dumps(wert, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def gespeichert_lesen(roh: Any, moebel: Mapping[str, str]) -> dict[str, dict[str, Any]]:
    """Die gespeicherte Einstellung vom Datenträger lesen (rein, testbar).

    Wie beim Speichern geprüft: Die Datei kann aus einer Sicherung stammen, die
    nie eine Prüfung sah. Ein Bildschirm, dessen Eintrag nicht besteht, gilt als
    nicht eingestellt; was im Plan nicht (mehr) steht, bleibt ausser Betracht."""
    if not isinstance(roh, dict):
        return {}
    gelesen = roh.get("bildschirme")
    if not isinstance(gelesen, dict):
        return {}
    aus: dict[str, dict[str, Any]] = {}
    for kennung, einstellung in gelesen.items():
        if not isinstance(kennung, str) or not _MOEBEL_ID.fullmatch(kennung):
            continue
        if moebel.get(kennung) not in BILDSCHIRM_ARTEN:
            continue
        try:
            aus[kennung] = bildschirm_pruefen(einstellung)
        except ValueError:
            continue
        if len(aus) >= MAX_BILDSCHIRME:
            break
    return aus


# ── Die Möbel des Plans ─────────────────────────────────────────────────


def bildschirm_moebel(plan: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Die Möbel des Plans mit einer Bildfläche, mit Etage und gebundenem Gerät (rein, testbar).

    Gelesen wird nur ``furniture[].id``, ``type`` und ``entity``. Was die Bezahl-Erweiterung
    der Oberfläche im selben Möbel ablegt (Bilder, Bildquelle), liest und
    schreibt dieses Modul nie."""
    aus: list[dict[str, Any]] = []
    for etage in plan.get("floors") or []:
        if not isinstance(etage, dict):
            continue
        for moebel in etage.get("furniture") or []:
            if not isinstance(moebel, dict):
                continue
            kennung = moebel.get("id")
            if not isinstance(kennung, str) or not _MOEBEL_ID.fullmatch(kennung):
                continue
            if moebel.get("type") not in BILDSCHIRM_ARTEN:
                continue
            gebunden = moebel.get("entity")
            if not (isinstance(gebunden, str) and _GEBUNDEN.fullmatch(gebunden)):
                gebunden = None
            aus.append(
                {
                    "id": kennung,
                    "art": str(moebel.get("type")),
                    "etage": str(etage.get("id")),
                    "entity": gebunden,
                }
            )
    return aus
