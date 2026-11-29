"""Beamer-Ambiente: was auf der Wand läuft und was am Beamer dafür verstellt wird.

Punkt 749 der Werkbank. Ein Beamer (XGIMI Halo+, Android TV) zeigt
Szenen - Kaminfeuer, Schlossfenster im Schneesturm, Aquarium -, die eine
Webseite zeichnet (app: ``screens/BeamerDisplay.web.tsx``). Der Hub hält
den Zustand, schiebt ihn der Anzeige zu und stellt den Beamer dafür ein.

Hier steht nur, was sich ohne Beamer und ohne Uhr entscheiden lässt: was
ein gültiger Zustand ist, wie die Eckpunkte der Trapezkorrektur aussehen
dürfen, wie man aus ``dumpsys`` liest, welche App vorn ist. Was dabei
geschieht, steht in ``core/beamerdienst.py``.

**Der Katalog der Szenen liegt in der App, nicht hier.** Die Szenen werden
dort gezeichnet (``app/src/beamer``); stünde ihre Liste ein zweites Mal im
Hub, liefen die beiden auseinander, und eine neue Szene bräuchte zwei
Lieferungen. Der Hub kennt eine Szene darum nur als Kennung mit Reglern
zwischen 0 und 1 - und prüft die Form, nicht die Bedeutung.

**Die Bildeinstellungen sind Befehlslisten, keine festen Schlüssel.** Wie
ein XGIMI Helligkeit und Bildmodus über ADB entgegennimmt, ist nirgends
dokumentiert und unterscheidet sich je Firmware. Darum stehen «Film»
(der Normalzustand) und die Szenenprofile als Listen von ADB-Befehlen in
den Einstellungen; ``python -m homepilot.xgimicheck`` hilft, die Schlüssel
am eigenen Gerät zu finden. Eine feste Liste hier wäre geraten gewesen -
und ein geratener Befehl an einem fremden Gerät ist schlimmer als keiner.
"""

from __future__ import annotations

import re
import shlex
from typing import Any

from .verbindungen import gueltiger_host

#: Wo die Dinge in der Datendatei liegen.
STORE_EINSTELLUNGEN = "beamer_einstellungen"
STORE_ZUSTAND = "beamer_zustand"
STORE_SZENEN = "beamer_szenen"
STORE_SCHLUESSEL = "beamer_schluessel"

#: Das Format der Projektion: ein Fenster an der Wand oder die ganze Wand.
#: Jedes hat seine eigenen Eckpunkte - ein Fenster sitzt anders als ein
#: Panorama, und wer das eine ausgerichtet hat, will das andere nicht
#: verlieren.
TYPEN = ("fenster", "panorama")

#: Die Tonspuren des Ambientes. Die Anzeige erzeugt sie selbst (Web Audio);
#: der Hub reicht nur die Lautstärken durch.
TONSPUREN = ("wind", "feuer", "regen", "wasser", "meer")

#: Die Namen der Bildprofile, die eine Szene verlangen kann. «film» ist
#: der Normalzustand und kein Szenenprofil.
PROFILE = ("nacht", "warm", "kuehl", "party")

MAX_BEFEHLE = 20
MAX_BEFEHL_LAENGE = 300
MAX_PARAMETER = 16
MAX_EIGENE = 40
SCHLAF_WAHL = (15, 30, 45, 60, 90, 120)
#: Wie lange Bild und Ton am Ende des Sleep-Timers ausblenden (Sekunden).
AUSBLENDEN_SEKUNDEN = 20.0

#: Wie weit ein Eckpunkt über den Bildrand hinaus darf (Anteil der Breite
#: bzw. Höhe). Etwas Spiel braucht es - wer schräg projiziert, zieht eine
#: Ecke nach aussen -, aber ein Punkt weit draussen ist ein Tippfehler und
#: ergäbe ein Bild, das niemand mehr findet.
ECKEN_SPIEL = 0.5

ECKEN_STANDARD: list[list[float]] = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]

_KENNUNG = re.compile(r"[a-z0-9][a-z0-9_:\-]{0,63}")
_FARBE = re.compile(r"#[0-9a-fA-F]{6}")
_MAC = re.compile(r"(?:[0-9a-fA-F]{2}[:\-]){5}[0-9a-fA-F]{2}")
_PAKET = re.compile(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+")
_AKTIVITAET = re.compile(r"[A-Za-z0-9_.$/]{1,200}")
# «mCurrentFocus=Window{1a2b u0 com.plexapp.android/com.plexapp.MainActivity}»
_FOKUS = re.compile(
    r"m(?:CurrentFocus|FocusedApp)=.*?\s([A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+)/"
)


class BeamerFehler(ValueError):
    """Eine Eingabe, die nicht stimmt - mit einem Satz, den die App zeigen kann."""


def _anteil(wert: Any, ersatz: float, tief: float = 0.0, hoch: float = 1.0) -> float:
    """Eine Zahl zwischen zwei Grenzen - Unsinn wird zum Ersatz (rein, testbar)."""
    try:
        zahl = float(wert)
    except (TypeError, ValueError):
        return ersatz
    if zahl != zahl:  # NaN
        return ersatz
    return max(tief, min(hoch, zahl))


# ── Einstellungen ──────────────────────────────────────────────────────


def befehle_lesen(roh: Any) -> list[str]:
    """Eine Liste von ADB-Befehlen, bereinigt (rein, testbar).

    Leere Zeilen und Kommentare («# …») fallen heraus. Mehr als zwanzig
    sind keine Bildeinstellung mehr, sondern ein Skript - das gehört nicht
    in ein Einstellungsfeld.
    """
    if isinstance(roh, str):
        roh = roh.splitlines()
    if not isinstance(roh, list):
        return []
    raus: list[str] = []
    for zeile in roh:
        text = str(zeile or "").strip()
        if not text or text.startswith("#"):
            continue
        raus.append(text[:MAX_BEFEHL_LAENGE])
        if len(raus) >= MAX_BEFEHLE:
            break
    return raus


def einstellungen_lesen(roh: Any) -> dict[str, Any]:
    """Die Einstellungen des Beamers, vollständig und bereinigt (rein, testbar).

    Ohne Adresse gilt der Beamer als nicht eingerichtet: Die Anzeige und
    die Szenen gehen trotzdem (in jedem Browser), nur der Hub fasst kein
    Gerät an.
    """
    roh = roh if isinstance(roh, dict) else {}
    host = str(roh.get("host") or "").strip()
    mac = str(roh.get("mac") or "").strip()
    paket = str(roh.get("browser") or "").strip()
    aktivitaet = str(roh.get("aktivitaet") or "").strip()
    profile_roh = roh.get("profile")
    profile_roh = profile_roh if isinstance(profile_roh, dict) else {}
    lichter = roh.get("lichter")
    ecken_roh = roh.get("ecken") if isinstance(roh.get("ecken"), dict) else {}
    return {
        "host": host if gueltiger_host(host) else "",
        "port": int(_anteil(roh.get("port"), 5555, 1, 65535)),
        "mac": mac.lower().replace("-", ":") if _MAC.fullmatch(mac) else "",
        # Welche App die Anzeige zeigt. Leer heisst: der Standardbrowser des
        # Beamers - dann kann der Wachhund aber nicht wissen, welche App
        # «die Anzeige» ist, und bleibt aus.
        "browser": paket if _PAKET.fullmatch(paket) else "",
        "aktivitaet": aktivitaet if _AKTIVITAET.fullmatch(aktivitaet) else "",
        # Die Adresse, unter der der Beamer den Hub erreicht. Leer: die
        # zuletzt von einer App gesehene Hub-Adresse.
        "adresse": str(roh.get("adresse") or "").strip().rstrip("/")[:200],
        "film": befehle_lesen(roh.get("film")),
        "profile": {name: befehle_lesen(profile_roh.get(name)) for name in PROFILE},
        "licht_sync": bool(roh.get("licht_sync")),
        "lichter": [str(e) for e in lichter if str(e or "").strip()][:20]
        if isinstance(lichter, list)
        else [],
        "wachhund": roh.get("wachhund", True) is not False,
        "schlaf_standby": bool(roh.get("schlaf_standby")),
        "ecken": {typ: ecken_lesen(ecken_roh.get(typ)) for typ in TYPEN},
    }


def eingerichtet(einstellungen: dict[str, Any]) -> bool:
    return bool(einstellungen.get("host"))


# ── Eckpunkte ──────────────────────────────────────────────────────────


def ecken_lesen(roh: Any) -> list[list[float]]:
    """Vier Eckpunkte der Projektion, als Anteile des Bildes (rein, testbar).

    Reihenfolge: oben links, oben rechts, unten rechts, unten links.
    (0,0) ist die linke obere Bildecke, (1,1) die rechte untere. Alles
    Unbrauchbare ergibt das unverzerrte Bild - eine halbe Kalibrierung
    wäre schlimmer als keine.
    """
    if not isinstance(roh, list) or len(roh) != 4:
        return [list(p) for p in ECKEN_STANDARD]
    raus: list[list[float]] = []
    for punkt, standard in zip(roh, ECKEN_STANDARD, strict=True):
        if not isinstance(punkt, (list, tuple)) or len(punkt) != 2:
            return [list(p) for p in ECKEN_STANDARD]
        raus.append([
            round(_anteil(punkt[0], standard[0], -ECKEN_SPIEL, 1 + ECKEN_SPIEL), 5),
            round(_anteil(punkt[1], standard[1], -ECKEN_SPIEL, 1 + ECKEN_SPIEL), 5),
        ])
    # Ein Viereck, das sich selbst kreuzt oder zu einer Linie zusammenfällt,
    # lässt sich nicht projizieren (die Matrix dazu gibt es nicht).
    if not _konvex(raus):
        return [list(p) for p in ECKEN_STANDARD]
    return raus


def _konvex(punkte: list[list[float]]) -> bool:
    """Liegen die vier Punkte als gewölbtes Viereck im Uhrzeigersinn? (rein, testbar)"""
    for i in range(4):
        ax, ay = punkte[i]
        bx, by = punkte[(i + 1) % 4]
        cx, cy = punkte[(i + 2) % 4]
        kreuz = (bx - ax) * (cy - by) - (by - ay) * (cx - bx)
        if kreuz <= 1e-6:
            return False
    return True


# ── Zustand ────────────────────────────────────────────────────────────


def kennung_lesen(roh: Any) -> str:
    text = str(roh or "").strip().lower()
    if not _KENNUNG.fullmatch(text):
        raise BeamerFehler("Diese Szene kennt der Beamer nicht.")
    return text


def parameter_lesen(roh: Any) -> dict[str, float]:
    """Die Regler einer Szene: Namen mit Werten zwischen 0 und 1 (rein, testbar)."""
    if not isinstance(roh, dict):
        return {}
    raus: dict[str, float] = {}
    for name, wert in roh.items():
        schluessel = str(name or "").strip().lower()
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,31}", schluessel):
            continue
        raus[schluessel] = round(_anteil(wert, 0.5), 4)
        if len(raus) >= MAX_PARAMETER:
            break
    return raus


def ton_lesen(roh: Any, bisher: dict[str, float] | None = None) -> dict[str, float]:
    """Die Lautstärken: gesamt («laut») und je Spur (rein, testbar)."""
    basis = dict(bisher or {})
    roh = roh if isinstance(roh, dict) else {}
    raus = {"laut": round(_anteil(roh.get("laut", basis.get("laut")), 0.6), 3)}
    for spur in TONSPUREN:
        raus[spur] = round(_anteil(roh.get(spur, basis.get(spur)), 0.0), 3)
    return raus


def licht_lesen(roh: Any) -> dict[str, Any] | None:
    """Die Raumfarbe einer Szene: Farbe und Helligkeit - oder nichts (rein, testbar)."""
    if not isinstance(roh, dict):
        return None
    farbe = str(roh.get("farbe") or "").strip()
    if not _FARBE.fullmatch(farbe):
        return None
    return {"farbe": farbe.lower(), "helligkeit": int(_anteil(roh.get("helligkeit"), 30, 1, 100))}


def eigene_lesen(roh: Any) -> dict[str, Any]:
    """Eine selbst gebaute Szene, bereinigt (rein, testbar).

    Drei Ebenen wie bei den eingebauten: Hintergrund (ein gezeichneter,
    ein Bild oder ein Video in Schleife), ein Rahmen davor und ein
    Partikeleffekt dazwischen. Die Namen der Bausteine prüft die App -
    sie zeichnet sie auch; hier wird nur die Form festgehalten.
    """
    if not isinstance(roh, dict):
        raise BeamerFehler("Eine Szene braucht einen Namen.")
    name = str(roh.get("name") or "").strip()[:60]
    if not name:
        raise BeamerFehler("Eine Szene braucht einen Namen.")
    hintergrund_roh = roh.get("hintergrund")
    hintergrund: dict[str, Any] = hintergrund_roh if isinstance(hintergrund_roh, dict) else {}
    art = str(hintergrund.get("art") or "szene")
    if art not in ("szene", "bild", "video"):
        raise BeamerFehler("Der Hintergrund ist eine Szene, ein Bild oder ein Video.")
    wert = str(hintergrund.get("wert") or "").strip()[:500]
    if art in ("bild", "video"):
        if not re.match(r"https?://", wert) and not wert.startswith("medien:"):
            raise BeamerFehler("Bild und Video brauchen eine Adresse (http… oder hochgeladen).")
    elif not re.fullmatch(r"[a-z0-9_]{1,40}", wert or "nacht"):
        raise BeamerFehler("Diesen Hintergrund gibt es nicht.")

    def baustein(schluessel: str) -> str:
        text = str(roh.get(schluessel) or "kein").strip().lower()
        return text if re.fullmatch(r"[a-z0-9_]{1,40}", text) else "kein"

    typ = str(roh.get("typ") or "panorama")
    kategorie = str(roh.get("kategorie") or "eigene").strip().lower()
    return {
        "id": str(roh.get("id") or "").strip()[:40],
        "name": name,
        "kategorie": kategorie if re.fullmatch(r"[a-z]{1,20}", kategorie) else "eigene",
        "hintergrund": {"art": art, "wert": wert or "nacht"},
        "rahmen": baustein("rahmen"),
        "partikel": baustein("partikel"),
        "typ": typ if typ in TYPEN else "panorama",
        "licht": licht_lesen(roh.get("licht")),
        "bild": str(roh.get("bild") or "") if roh.get("bild") in PROFILE else "",
    }


def ruhezustand() -> dict[str, Any]:
    """Nichts läuft: Die Anzeige ist schwarz (rein, testbar)."""
    return {
        "aktiv": False,
        "szene": "",
        "typ": "panorama",
        "parameter": {},
        "helligkeit": 1.0,
        "schwarzwert": 0.0,
        "ton": ton_lesen({}),
        "rahmen": True,
        "bild": "",
        "licht": None,
        "eigene": None,
        "kalibrieren": False,
        "gestartet": 0.0,
        "schlaf": None,
        "ausblenden": None,
    }


def start_lesen(roh: Any, bisher: dict[str, Any] | None = None) -> dict[str, Any]:
    """Der Zustand nach «Auf XGIMI starten» (rein, testbar).

    Helligkeit, Schwarzwert und Ton bleiben vom letzten Mal, wenn der
    Aufruf sie nicht nennt: Wer die Wand einmal eingestellt hat, will das
    nicht bei jedem Szenenwechsel wiederholen.
    """
    if not isinstance(roh, dict):
        raise BeamerFehler("Welche Szene?")
    alt = bisher or ruhezustand()
    typ = str(roh.get("typ") or "panorama")
    bild = str(roh.get("bild") or "")
    eigene = eigene_lesen(roh["eigene"]) if roh.get("eigene") else None
    return {
        **ruhezustand(),
        "aktiv": True,
        "szene": kennung_lesen(roh.get("szene")),
        "typ": typ if typ in TYPEN else "panorama",
        "parameter": parameter_lesen(roh.get("parameter")),
        "helligkeit": _anteil(roh.get("helligkeit", alt.get("helligkeit")), 1.0, 0.05, 1.0),
        "schwarzwert": _anteil(roh.get("schwarzwert", alt.get("schwarzwert")), 0.0, 0.0, 0.5),
        "ton": ton_lesen(roh.get("ton"), alt.get("ton")),
        "rahmen": roh.get("rahmen", True) is not False,
        "bild": bild if bild in PROFILE else "",
        "licht": licht_lesen(roh.get("licht")),
        "eigene": eigene,
    }


def aenderung_lesen(roh: Any, zustand: dict[str, Any]) -> dict[str, Any]:
    """Was ein Schieberegler am laufenden Zustand ändert (rein, testbar).

    Nur die Felder, die genannt sind; die Regler einer Szene werden
    **ergänzt**, nicht ersetzt - zwei Finger an zwei Reglern überschreiben
    sich sonst gegenseitig.
    """
    if not isinstance(roh, dict):
        return {}
    neu: dict[str, Any] = {}
    if "parameter" in roh:
        neu["parameter"] = {**zustand.get("parameter", {}), **parameter_lesen(roh["parameter"])}
    if "helligkeit" in roh:
        neu["helligkeit"] = _anteil(roh["helligkeit"], 1.0, 0.05, 1.0)
    if "schwarzwert" in roh:
        neu["schwarzwert"] = _anteil(roh["schwarzwert"], 0.0, 0.0, 0.5)
    if "ton" in roh:
        neu["ton"] = ton_lesen(roh["ton"], zustand.get("ton"))
    if "rahmen" in roh:
        neu["rahmen"] = bool(roh["rahmen"])
    if "kalibrieren" in roh:
        neu["kalibrieren"] = bool(roh["kalibrieren"])
    # Das Format wechselt nur fürs Ausrichten: Wer die Eckpunkte des
    # Fensters stellt, während ein Panorama (oder nichts) läuft, muss das
    # Testbild mit den Eckpunkten des Fensters sehen.
    if roh.get("typ") in TYPEN:
        neu["typ"] = roh["typ"]
    return neu


def ausblend_anteil(jetzt: float, fenster: dict[str, float] | None) -> float:
    """Wie hell Bild und Ton im Ausblenden noch sind: 1 bis 0 (rein, testbar)."""
    if not fenster:
        return 1.0
    von, bis = float(fenster.get("von", 0)), float(fenster.get("bis", 0))
    if bis <= von or jetzt <= von:
        return 1.0
    if jetzt >= bis:
        return 0.0
    return 1.0 - (jetzt - von) / (bis - von)


# ── Der Beamer selbst ──────────────────────────────────────────────────


def anzeige_adresse(basis: str, schluessel: str) -> str:
    """Die Adresse der Vollbild-Ansicht (rein, testbar).

    Der Schlüssel steht im Fragment (hinter «#»): Das schickt kein Browser
    an einen Server und es landet in keinem Zugriffsprotokoll.
    """
    return f"{basis.rstrip('/')}/beamer-display#key={schluessel}"


def oeffnen_befehl(adresse: str, paket: str = "", aktivitaet: str = "") -> str:
    """Der ADB-Befehl, der die Anzeige auf dem Beamer öffnet (rein, testbar).

    Mit Paket geht die Adresse an genau diesen Browser, mit Aktivität an
    genau diesen Bildschirm darin; ohne beides entscheidet Android.
    """
    befehl = f"am start -a android.intent.action.VIEW -d {shlex.quote(adresse)}"
    if paket and aktivitaet:
        ziel = aktivitaet if "/" in aktivitaet else f"{paket}/{aktivitaet}"
        return f"{befehl} -n {shlex.quote(ziel)}"
    if paket:
        return f"{befehl} -p {shlex.quote(paket)}"
    return befehl


def vordergrund(dumpsys: str) -> str | None:
    """Welche App gerade vorn ist, aus ``dumpsys window`` (rein, testbar).

    Gesucht wird ``mCurrentFocus`` (sonst ``mFocusedApp``). None heisst:
    nicht zu erkennen - etwa im Standby, wo nichts den Fokus hat.
    """
    for marke in ("mCurrentFocus", "mFocusedApp"):
        for zeile in (dumpsys or "").splitlines():
            if marke not in zeile:
                continue
            treffer = _FOKUS.search(zeile)
            if treffer:
                return treffer.group(1)
    return None


def fremde_app(paket: str | None, browser: str) -> bool:
    """Hat jemand die Anzeige verlassen? (rein, testbar)

    Nur ein **erkanntes fremdes** Paket zählt. «Nicht zu erkennen» ist kein
    Grund, die Bildeinstellungen umzuwerfen - und ohne festgelegten
    Browser weiss niemand, welches Paket die Anzeige ist.
    """
    return bool(browser) and bool(paket) and paket != browser


def wol_paket(mac: str) -> bytes:
    """Das Weckpaket für eine Netzwerkadresse (rein, testbar): sechsmal FF,
    dann sechzehnmal die Adresse."""
    if not _MAC.fullmatch(mac or ""):
        raise BeamerFehler("Die MAC-Adresse hat die Form aa:bb:cc:dd:ee:ff.")
    roh = bytes.fromhex(re.sub(r"[:\-]", "", mac))
    return b"\xff" * 6 + roh * 16


def einstellungen_unterschied(vorher: str, nachher: str) -> list[tuple[str, str, str]]:
    """Was sich zwischen zwei ``settings list`` geändert hat (rein, testbar).

    Für das Prüfwerkzeug: einmal ablesen, am Beamer eine Bildeinstellung
    ändern, nochmals ablesen - die Zeilen hier sind die Schlüssel dazu.
    Ergibt (Schlüssel, alt, neu), sortiert.
    """

    def als_dict(text: str) -> dict[str, str]:
        raus: dict[str, str] = {}
        for zeile in (text or "").splitlines():
            if "=" in zeile:
                name, _, wert = zeile.partition("=")
                raus[name.strip()] = wert.strip()
        return raus

    alt, neu = als_dict(vorher), als_dict(nachher)
    return sorted(
        (name, alt.get(name, "(fehlte)"), neu.get(name, "(entfernt)"))
        for name in set(alt) | set(neu)
        if alt.get(name) != neu.get(name)
    )
