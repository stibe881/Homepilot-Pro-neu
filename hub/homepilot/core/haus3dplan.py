"""3D-Haus: der gezeichnete Plan und was für ihn gilt (Punkt 782 der Werkbank).

Den Grundriss zeichnet man im Editor der 3D-Oberfläche (NeonPlan 3D); der
Hub legt ihn ab und gibt ihn wieder heraus. Hier steht, was dabei gilt -
ohne Hub, ohne Platte, ohne Uhr: was ein Plan ist, wie gross er und seine
Bilder sein dürfen, welche Bilder er nennt, wie eine Kennung in ihm
umzieht, und was der Hub auf die Befehle antwortet, die er nicht ausführt.

Drei Dinge, die man der Datei nicht ansieht:

- **Geprüft wird die Form, nicht der Inhalt.** Das Original prüft jeden
  Raum und jedes Möbel gegen ein Schema; die Oberfläche füllt aber selbst
  nach, was fehlt, und unbekannte Felder müssen ohnehin erhalten bleiben.
  Hier steht deshalb nur, woran sie beim Laden **bricht** (eine Liste, die
  keine ist), und die Grenzen, die ein Schema nebenbei zog.
- **Kein Fehlertext sagt «extra keys not allowed».** Die Oberfläche liest
  genau diesen Wortlaut als «das Backend ist älter als ich» und schickt
  dann dieselbe Speicherung ohne ``base_revision`` noch einmal - also
  ohne den Schutz davor, einen neueren Plan zu überschreiben.
- **Bezahltes bleibt gesperrt.** Die Liste der Packs ist leer und die
  Lizenzauskunft sagt, was wahr ist: keine. Die Vorschau im fremden
  Repository schaltet mit einem erfundenen Pack alles frei - das hier ist
  das Gegenteil davon, und ein Test hält es fest.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterator, Mapping
from typing import Any, TypeGuard

#: Der eine Plan, den es in dieser Fassung gibt (Entscheid 6).
HAUPTPLAN = "main"

# ── Grenzen ─────────────────────────────────────────────────────────────

#: So gross darf ein Plan als JSON sein. Ein Haus mit drei Stockwerken
#: braucht ein paar hundert Kilobyte; vier Megabyte sind die Decke gegen
#: einen Plan, der keiner ist - er läge sonst zwanzigmal im Verlauf und
#: in jeder täglichen Sicherung.
MAX_PLAN_ZEICHEN = 4_000_000
#: Beim **Laden** von der Platte gilt das Vielfache davon (``pruefen_von_platte``).
#: Ein Umzug der Kennungen schreibt den Plan ohne Prüfung und kann ihn über
#: die Grenze heben; die eigene Datei danach nicht mehr zu lesen, wäre das
#: ganze Haus.
LADE_FAKTOR = 2
#: Wie im Original (``MAX_FLOORS``).
MAX_STOCKWERKE = 20
#: Tiefer verschachtelt ist kein Plan. Ein echter kommt auf ein gutes
#: Dutzend Ebenen; die Grenze schützt die Leser hier (``umziehen``), die
#: sich Ebene für Ebene hinunterhangeln.
MAX_TIEFE = 64

#: Wiederherstellungspunkte: höchstens so viele (``HISTORY_MAX``) …
MAX_VERLAUF = 20
#: … und von selbst höchstens alle zehn Minuten einer (``HISTORY_INTERVAL``),
#: sonst hinterliesse eine Stunde Zeichnen sechzig Kopien des Hauses.
VERLAUF_ABSTAND = 600.0

#: Ein Bild kommt als Data-URL. Beide Muster gelten **ganz** (fullmatch):
#: Mit ``$`` und ``match`` rutschte ein Zeilenumbruch am Ende durch, und
#: die Kennung wird zum Dateinamen.
BILD_MUSTER = re.compile(r"data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+")
BILD_ID = re.compile(r"[A-Za-z0-9_\-.]{1,64}")
#: Wie im Original (``MAX_IMAGE_CHARS``): Die Oberfläche verkleinert vorher
#: auf 2048 Punkte, das sind wenige hundert Kilobyte.
MAX_BILD_ZEICHEN = 8 * 1024 * 1024
MAX_BILDER = 200
#: Alle Bilder zusammen. Zweihundert mal acht Megabyte wären 1,6 GB in
#: jeder täglichen Sicherung - und die läuft in der Ereignisschleife und
#: geht ganz durch den Speicher, bevor sie ausgelagert wird.
MAX_BILDER_GESAMT_ZEICHEN = 64 * 1024 * 1024

#: Die vier Listen, auf denen die Oberfläche beim Laden ``.map`` ruft.
STOCKWERK_LISTEN = ("rooms", "placements", "furniture", "openings")

_VERBOTEN = "extra keys not allowed"


class PlanFehler(Exception):
    """Eine Absage an die Oberfläche: ``code`` wertet sie aus, ``message`` zeigt sie.

    Die Codes, die sie kennt: ``stale_plan`` (jemand anderes hat inzwischen
    gespeichert), ``unknown_command`` (gibt es hier nicht - sie fragt dann
    nicht wieder), ``not_found``, ``unauthorized``, ``no_key``,
    ``not_unlocked``. Alles andere zeigt sie mit dem Satz an.
    """

    def __init__(self, code: str, message: str = "") -> None:
        text = message or code
        # Der eine Wortlaut, den die Oberfläche als «Backend zu alt» liest
        # (siehe oben). Er kann nur über fremden Text hereinkommen - der
        # Name eines unbekannten Befehls wird zur Meldung -, und genau
        # dort darf er nicht wieder hinaus.
        if _VERBOTEN in text.lower():
            text = re.sub(re.escape(_VERBOTEN), "…", text, flags=re.IGNORECASE)
        super().__init__(text)
        self.code = code
        self.message = text


# ── Der Plan ────────────────────────────────────────────────────────────


def leerer_plan() -> dict[str, Any]:
    """Ein Haus ohne Stockwerke - der Anfang (rein, testbar).

    Jedes Mal ein neues Wörterbuch: Der Aufrufer legt es ab und gibt es
    heraus, und zwei Stellen dürfen sich nicht dasselbe teilen.
    """
    return {
        "version": 1,
        "floors": [],
        "settings": {"wall_exterior": 0.24, "wall_interior": 0.12, "grid": 0.05},
    }


def _zu_tief(wurzel: Any) -> bool:
    """Ist etwas tiefer als ``MAX_TIEFE`` verschachtelt? Ohne Rekursion,
    denn genau die soll hier nicht überlaufen."""
    stapel: list[tuple[Any, int]] = [(wurzel, 0)]
    while stapel:
        wert, tiefe = stapel.pop()
        if isinstance(wert, dict):
            kinder: Any = wert.values()
        elif isinstance(wert, list):
            kinder = wert
        else:
            continue
        if tiefe >= MAX_TIEFE:
            return True
        stapel.extend((kind, tiefe + 1) for kind in kinder)
    return False


def _ist_zahl(wert: Any) -> bool:
    """Eine Zahl im Sinne von JSON - ``True`` ist in Python eine, in JSON nicht."""
    return isinstance(wert, (int, float)) and not isinstance(wert, bool)


def _ist_paar(punkt: Any) -> bool:
    """Ein Punkt ``[x, z]`` (rein, testbar): zwei Zahlen, ein dritter Wert stört nicht."""
    return isinstance(punkt, list) and len(punkt) >= 2 and _ist_zahl(punkt[0]) and _ist_zahl(punkt[1])


def _sind_punkte(punkte: Any) -> bool:
    """Eine Liste von Zahlenpaaren - die Eckpunkte eines Raums (rein, testbar).

    Gelesen werden die ersten beiden Zahlen jedes Punkts (``[x, z]``); ein
    dritter Eintrag stört die Oberfläche nicht. Eine Mindestzahl von Punkten
    verlangt das nicht: Was der Editor selbst ablegen kann, geht durch. Ob die
    Zahlen endlich sind, prüft ``json.dumps(allow_nan=False)`` weiter unten.
    """
    return isinstance(punkte, list) and all(_ist_paar(punkt) for punkt in punkte)


def _gestalt(nummer: int, floor: dict[str, Any]) -> None:
    """Woran die Oberfläche beim Laden noch bricht, auch wenn die vier Listen stimmen.

    Beschädigt, aber formal gültig - ein Raum ohne ``points``, ``points`` als
    Text, ``walls`` als Text: Das Haus wirft dann ``….map is not a function``,
    und auch der Editor lädt den Plan nicht mehr. Der Hinweis unter dem
    leeren Haus ist dann weg (der Plan ist nicht leer), und zurück geht es nur
    über einen Wiederherstellungspunkt. Darum wird das **vor** dem Ablegen
    gesagt. ``walls`` und ``outdoor`` setzt die Oberfläche selbst auf ``[]``,
    wenn sie fehlen (``?? []``): Fehlen ist erlaubt, falsch sein nicht.

    Verlangt wird nur, was der Editor bei jedem Eintrag selbst schreibt UND woran
    Haus oder Editor ohne es nachweislich brechen (am laufenden Bild gemessen,
    Punkt 782, Runde 4): die Eckpunkte jeder Aussenfläche (``points``, auch dort
    - ohne sie bricht der Editor mit ``….map``), die Enden jeder freien Wand
    (``a`` und ``b``), der Name jedes Raums und die Art jedes Möbels (beide
    rufen ``.trim()`` bzw. ``.startsWith()``). Nicht verlangt wird, was ein
    Eingabefeld des Editors selbst leer hinterlassen könnte - Höhe und Höhenlage
    eines Stockwerks: Ein Hub, der dort strenger wäre als die Oberfläche, wiese
    ein Speichern ab, das sie für gültig hält. Ebenso, was nur fehlt, ohne dass
    etwas bricht (die Kennung oder der Name eines Stockwerks).
    """
    for feld in ("walls", "outdoor"):
        liste = floor.get(feld)
        if liste is None:
            continue
        if not isinstance(liste, list) or not all(isinstance(eintrag, dict) for eintrag in liste):
            raise PlanFehler(
                "invalid_format",
                f"Stockwerk {nummer}: «{feld}» muss eine Liste von Objekten sein.",
            )
    for platz, raum in enumerate(floor["rooms"], start=1):
        if not _sind_punkte(raum.get("points")):
            raise PlanFehler(
                "invalid_format",
                f"Stockwerk {nummer}, Raum {platz}: «points» muss eine Liste von Zahlenpaaren sein.",
            )
        if not isinstance(raum.get("name"), str):
            raise PlanFehler(
                "invalid_format", f"Stockwerk {nummer}, Raum {platz}: «name» muss ein Text sein."
            )
    for platz, wand in enumerate(_liste(floor.get("walls")), start=1):
        if not (_ist_paar(wand.get("a")) and _ist_paar(wand.get("b"))):
            raise PlanFehler(
                "invalid_format",
                f"Stockwerk {nummer}, Wand {platz}: «a» und «b» müssen Zahlenpaare sein.",
            )
    for platz, flaeche in enumerate(_liste(floor.get("outdoor")), start=1):
        if not _sind_punkte(flaeche.get("points")):
            raise PlanFehler(
                "invalid_format",
                f"Stockwerk {nummer}, Aussenfläche {platz}: «points» muss eine Liste von "
                "Zahlenpaaren sein.",
            )
    for platz, moebel in enumerate(floor["furniture"], start=1):
        if not isinstance(moebel.get("type"), str):
            raise PlanFehler(
                "invalid_format", f"Stockwerk {nummer}, Möbel {platz}: «type» muss ein Text sein."
            )


def pruefen(
    building: Any, *, max_zeichen: int | None = None, streng: bool = True
) -> dict[str, Any]:
    """Darf das als Plan abgelegt werden? Wirft sonst ``PlanFehler`` (rein, testbar).

    Zurück kommt derselbe Plan, unverändert - nur weiss der Aufrufer
    danach, dass es einer ist.

    Verlangt wird, woran die Oberfläche beim Laden bricht: ``floors`` ist
    eine Liste, jedes Stockwerk ein Objekt mit seinen vier Listen, deren
    Einträge Objekte sind, und ein platziertes Gerät nennt seine Kennung
    (``normalizeBuilding`` ruft darauf ``.startsWith``). Mehr nicht - die
    Oberfläche füllt selbst nach, und was sie an Feldern dazuerfindet,
    bleibt erhalten.

    Dasselbe gilt beim Laden von der Platte (``pruefen_von_platte``):
    Nach «Sicherung zurückspielen» liegt dort eine Datei, die nie hier
    durchging. ``max_zeichen`` ist die Grössengrenze; ohne Angabe gilt
    ``MAX_PLAN_ZEICHEN`` - zur Laufzeit gelesen, damit ein Test sie
    verstellen kann.

    ``streng`` (ab Punkt 782, Runde 3) schaut zusätzlich in jeden Eintrag:
    ``points`` jedes Raums und jeder Aussenfläche sind Zahlenpaare, ``walls``
    und ``outdoor`` - wenn sie da sind - Listen von Objekten, jede Wand trägt
    ``a`` und ``b``, Räume einen Namen, Möbel eine Art (``_gestalt``; Runde 4
    ergänzte, was Haus oder Editor gemessen zum Absturz brachte).
    Das gilt nur für das, was **neu hereinkommt** (Speichern, Einspielen):
    Ein Plan, der schon auf der Platte liegt, soll nach einem Update nicht
    «unbrauchbar» werden, weil wir inzwischen strenger lesen - der Hub
    führte das Haus sonst leer (``pruefen_von_platte``, ``plan_brauchbar``).
    """
    grenze = MAX_PLAN_ZEICHEN if max_zeichen is None else max_zeichen
    if not isinstance(building, dict):
        raise PlanFehler("invalid_format", "Der Plan muss ein Objekt sein.")
    floors = building.get("floors")
    if not isinstance(floors, list):
        raise PlanFehler("invalid_format", "Dem Plan fehlt die Liste der Stockwerke.")
    if len(floors) > MAX_STOCKWERKE:
        raise PlanFehler(
            "too_large", f"Ein Plan hat höchstens {MAX_STOCKWERKE} Stockwerke."
        )
    for nummer, floor in enumerate(floors, start=1):
        if not isinstance(floor, dict):
            raise PlanFehler("invalid_format", f"Stockwerk {nummer} ist kein Objekt.")
        for feld in STOCKWERK_LISTEN:
            liste = floor.get(feld)
            if not isinstance(liste, list):
                raise PlanFehler(
                    "invalid_format", f"Stockwerk {nummer}: Die Liste «{feld}» fehlt."
                )
            if not all(isinstance(eintrag, dict) for eintrag in liste):
                raise PlanFehler(
                    "invalid_format",
                    f"Stockwerk {nummer}: In «{feld}» steht etwas, das kein Objekt ist.",
                )
        if not all(isinstance(p.get("entity_id"), str) for p in floor["placements"]):
            raise PlanFehler(
                "invalid_format",
                f"Stockwerk {nummer}: Ein platziertes Gerät nennt keine Kennung.",
            )
        if streng:
            _gestalt(nummer, floor)
    if _zu_tief(building):
        raise PlanFehler("invalid_format", "Der Plan ist zu tief verschachtelt.")
    try:
        # allow_nan=False: «NaN» ist kein JSON. Python schriebe es trotzdem
        # hin, und kein Browser könnte den Plan danach wieder lesen.
        text = json.dumps(building, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    except (TypeError, ValueError, RecursionError) as err:
        raise PlanFehler(
            "invalid_format",
            "Im Plan steht etwas, das sich nicht ablegen lässt - etwa eine Zahl, die keine ist.",
        ) from err
    if len(text) > grenze:
        raise PlanFehler(
            "too_large",
            f"Der Plan ist zu gross ({len(text) // 1000} kB - erlaubt sind {grenze // 1000} kB).",
        )
    try:
        # Als Text lässt sich ein einzelnes Surrogat noch ablegen, als
        # UTF-8 nicht. Die Oberfläche kürzt Namen mit ``slice(0, 60)`` und
        # kappt dabei ein Emoji mittendrin; ``JSON.stringify`` schreibt die
        # Hälfte als ``\ud83d``. Liesse die Prüfung das durch, scheiterte
        # erst das Schreiben - mit einer rohen Ausnahme, bei jeder
        # weiteren Speicherung wieder, und ohne dass jemand sagt, woran.
        text.encode("utf-8")
    except UnicodeEncodeError as err:
        raise PlanFehler(
            "invalid_format",
            "Im Plan steht ein unvollständiges Zeichen - meist ein abgeschnittenes "
            "Emoji in einem Namen.",
        ) from err
    return building


def pruefen_von_platte(building: Any) -> dict[str, Any]:
    """``pruefen`` für das, was der Hub selbst geschrieben hat (rein, testbar).

    Gleich streng in allem ausser der Grösse: Dort gilt das Doppelte. Die
    Grenze von ``MAX_PLAN_ZEICHEN`` schützt vor dem, was von aussen kommt;
    der Hub selbst legt aber auch ab, was ein Umzug der Kennungen aus einem
    angenommenen Plan gemacht hat (``light.x`` → ``switch.x``, ein Zeichen
    je Stelle; ein umbenannter Raum, beliebig viele). Läge so ein Plan
    über der Annahmegrenze, wäre er beim nächsten Start unlesbar - leeres
    Haus. Eine Decke bleibt, denn nach «Sicherung zurückspielen» kann
    auch eine hochgeladene Datei dort liegen; die nächste Speicherung aus
    der Oberfläche läuft weiter durch ``pruefen`` und sagt ehrlich, dass
    der Plan zu gross ist.
    """
    return pruefen(building, max_zeichen=LADE_FAKTOR * MAX_PLAN_ZEICHEN, streng=False)


def plan_brauchbar(building: Any) -> bool:
    """``pruefen`` als Frage, für die Stellen, die nur wissen wollen ob (rein, testbar).

    So nachsichtig wie beim Laden von der Platte (``streng=False``): Wer fragt,
    ob etwas Vorhandenes noch zu gebrauchen ist, soll nicht dort Nein hören,
    wo nur das Neue strenger geworden ist.
    """
    try:
        pruefen(building, streng=False)
    except PlanFehler:
        return False
    return True


def _liste(wert: Any) -> list[Any]:
    return wert if isinstance(wert, list) else []


def kennzahlen(building: Any) -> tuple[int, int, int]:
    """Stockwerke, Räume und Möbel eines Plans (rein, testbar).

    Für die Liste der Wiederherstellungspunkte: Dort steht «3 Stockwerke,
    11 Räume», damit man den richtigen Stand wiedererkennt. Zählt auch an
    einem Plan, der nicht ganz stimmt - eine Liste von Punkten, die an
    einem davon scheitert, hilft niemandem.
    """
    floors = _liste(building.get("floors") if isinstance(building, dict) else None)
    rooms = sum(len(_liste(f.get("rooms"))) for f in floors if isinstance(f, dict))
    furniture = sum(len(_liste(f.get("furniture"))) for f in floors if isinstance(f, dict))
    return len(floors), rooms, furniture


def hat_stockwerke(building: Any) -> bool:
    """Ist schon etwas gezeichnet? (rein, testbar)"""
    return kennzahlen(building)[0] > 0


def ist_leer(building: Any) -> bool:
    """Noch kein Raum gezeichnet? (rein, testbar)

    Nach derselben Regel, nach der die Oberfläche «Noch kein Grundriss
    vorhanden» zeigt und die Brücke den Hinweis unter dem leeren Haus
    (``planIstLeer``): keine Etage mit einem Raum. Eine Etage ohne Räume ist
    also noch leer - ``hat_stockwerke`` sagt dazu ja.
    """
    floors = _liste(building.get("floors") if isinstance(building, dict) else None)
    return not any(_liste(f.get("rooms")) for f in floors if isinstance(f, dict))


# ── Bilder ──────────────────────────────────────────────────────────────

# Die Kennungen vergibt die Oberfläche: ``img_`` für den Hintergrund eines
# Stockwerks, ``pic_`` für Bilder an Möbeln und Rahmen, dahinter acht
# Zeichen. Das Muster des Originals für die zweite Sorte ist dasselbe.
_BILDNAME = re.compile(r"(?:img|pic)_[A-Za-z0-9]{4,40}")
_KEIN_BILD = ("http://", "https://", "camera:")


def _zeichenketten(wurzel: Any) -> Iterator[str]:
    """Jede Zeichenkette irgendwo in ``wurzel`` - ohne Rekursion."""
    stapel = [wurzel]
    while stapel:
        wert = stapel.pop()
        if isinstance(wert, str):
            yield wert
        elif isinstance(wert, dict):
            stapel.extend(wert.values())
        elif isinstance(wert, list):
            stapel.extend(wert)


def bild_ids(building: Any) -> set[str]:
    """Welche abgelegten Bilder ein Plan nennt - fürs Aufräumen (rein, testbar).

    Die Stellen des Originals (``schema.image_ids``): der Hintergrund
    eines Stockwerks, die Bilder an einem Möbel (ausser Adressen und
    ``camera:…``), die Fotos eines Bilderrahmens in ``frame_source``.

    Dazu **jede** Zeichenkette im Plan, die wie eine Bildkennung der
    Oberfläche aussieht (auch als Teil einer Komma-Liste). Das Original
    sucht so nur in ``mods`` - und hat zweimal Bilder weggeräumt, die
    noch gebraucht wurden, weil eine Stelle in seiner Aufzählung fehlte
    (die Kommentare dort nennen #1327 und 4.0.3). Ein Bild zu viel
    behalten kostet ein paar Kilobyte; eines zu wenig ist ein grauer
    Rahmen, und das Foto ist weg.
    """
    gefunden: set[str] = set()
    if not isinstance(building, dict):
        return gefunden
    for floor in _liste(building.get("floors")):
        if not isinstance(floor, dict):
            continue
        hintergrund = floor.get("background")
        if isinstance(hintergrund, dict) and isinstance(hintergrund.get("image_id"), str):
            gefunden.add(hintergrund["image_id"])
        for item in _liste(floor.get("furniture")):
            if not isinstance(item, dict):
                continue
            for regel in _liste(item.get("pictures")):
                bild = regel.get("image") if isinstance(regel, dict) else None
                if isinstance(bild, str) and not bild.startswith(_KEIN_BILD):
                    gefunden.add(bild)
            quellen = item.get("frame_source")
            if isinstance(quellen, str):
                gefunden.update(
                    teil.strip() for teil in quellen.split(",") if teil.strip().startswith("pic_")
                )
    for text in _zeichenketten(building):
        if "_" not in text:
            continue
        gefunden.update(
            teil.strip() for teil in text.split(",") if _BILDNAME.fullmatch(teil.strip())
        )
    # Was keine gültige Kennung ist, liegt auch nicht als Datei da.
    return {name for name in gefunden if BILD_ID.fullmatch(name)}


def bild_ids_im_text(text: str) -> set[str]:
    """Jede Bildkennung der Oberfläche, die irgendwo in einem Rohtext steht (rein, testbar).

    Für den Plan, der zur Seite gelegt wurde, weil ihn niemand lesen
    konnte: Halb geschrieben ist er kein JSON mehr, ``bild_ids`` fände in
    ihm nichts - die Kennungen stehen aber lesbar da. Gefunden wird nur,
    was die Oberfläche selbst vergibt (``img_…``, ``pic_…``); das genügt,
    denn von dort kommen die Bilder.
    """
    return set(_BILDNAME.findall(text))


def bild_id_gueltig(image_id: Any) -> TypeGuard[str]:
    """Taugt das als Kennung eines Bildes - und damit als Dateiname? (rein, testbar)"""
    return isinstance(image_id, str) and BILD_ID.fullmatch(image_id) is not None


def bild_gueltig(data: Any) -> bool:
    """Ist das ein Bild, wie die Oberfläche es schickt? (rein, testbar)

    Gefragt beim Ablegen **und** beim Herausgeben: Die Data-URL geht
    unverändert in ein ``<img>`` - was nach «Sicherung zurückspielen» im
    Ordner liegt, ging nie durch die erste Prüfung.
    """
    return (
        isinstance(data, str)
        and len(data) <= MAX_BILD_ZEICHEN
        and BILD_MUSTER.fullmatch(data) is not None
    )


def bild_pruefen(image_id: Any, data: Any) -> None:
    """Darf dieses Bild abgelegt werden? Wirft sonst ``PlanFehler`` (rein, testbar)."""
    if not bild_id_gueltig(image_id):
        raise PlanFehler("invalid_format", "Die Kennung des Bildes ist ungültig.")
    if not isinstance(data, str):
        raise PlanFehler("invalid_format", "Das Bild fehlt.")
    if len(data) > MAX_BILD_ZEICHEN:
        raise PlanFehler(
            "too_large",
            f"Das Bild ist zu gross (höchstens {MAX_BILD_ZEICHEN // (1024 * 1024)} MB).",
        )
    if BILD_MUSTER.fullmatch(data) is None:
        raise PlanFehler("invalid_format", "Möglich sind Bilder als PNG, JPEG oder WebP.")


def platz_pruefen(bestand: Mapping[str, int], image_id: str, zeichen: int) -> None:
    """Hat der Bilderspeicher noch Platz für dieses Bild? (rein, testbar)

    ``bestand`` nennt je abgelegtem Bild seine Grösse. Ein Bild, das ein
    vorhandenes ersetzt, zählt nur mit dem Unterschied.
    """
    if image_id not in bestand and len(bestand) >= MAX_BILDER:
        raise PlanFehler(
            "too_large",
            f"Im 3D-Haus liegen schon {MAX_BILDER} Bilder - mehr nimmt der Hub nicht an.",
        )
    belegt = sum(groesse for name, groesse in bestand.items() if name != image_id)
    if belegt + zeichen > MAX_BILDER_GESAMT_ZEICHEN:
        raise PlanFehler(
            "too_large",
            "Die Bilder des 3D-Hauses brauchen zusammen zu viel Platz (höchstens "
            f"{MAX_BILDER_GESAMT_ZEICHEN // (1024 * 1024)} MB) - sie liegen in jeder Sicherung.",
        )


# ── Kennungen im Plan nachziehen ────────────────────────────────────────


def umziehen(
    building: Any, geraete: Mapping[str, str], bereiche: Mapping[str, str]
) -> tuple[Any, int]:
    """Alte Kennungen im Plan durch neue ersetzen (rein, testbar).

    Die Kennung eines Geräts steht im gespeicherten Plan und trägt vorn
    seine Art. Macht jemand aus der Steckdose ein Licht, heisst es
    ``light.…`` statt ``switch.…`` - und der Plan zeigte ohne diesen Umzug
    auf ein Gerät, das es nicht mehr gibt.

    Ersetzt wird, in ``geraete`` (alt → neu):
      a) jede Zeichenkette, die **genau** eine alte Kennung ist - auch in
         Listen;
      b) jede Bildquelle ``camera:<alte Kennung>``;
      c) jeder **Schlüssel** eines Objekts, der eine alte Kennung ist (die
         Oberfläche führt an mehreren Stellen Einstellungen je Gerät so);
    und in ``bereiche`` (alt → neu):
      d) jeder Wert unter ``area_id``. Nur dort: ``raum_kueche`` könnte
         auch der Name eines Möbels sein, eine Gerätekennung mit ihrem
         Punkt nicht.

    Die Eingabe bleibt, wie sie ist; unveränderte Äste werden geteilt,
    nicht kopiert. Zurück kommen der Plan und die Zahl der Ersetzungen -
    bei null ist es derselbe Plan.
    """
    wechsel = {alt: neu for alt, neu in geraete.items() if alt and neu and alt != neu}
    raeume = {alt: neu for alt, neu in bereiche.items() if alt and neu and alt != neu}
    if not wechsel and not raeume:
        return building, 0
    kameras = {f"camera:{alt}": f"camera:{neu}" for alt, neu in wechsel.items()}
    anzahl = 0

    def text_neu(text: str, schluessel: str | None) -> str:
        if schluessel == "area_id":
            return raeume.get(text, text)
        neu = wechsel.get(text)
        if neu is None:
            neu = kameras.get(text)
        return text if neu is None else neu

    def wert_neu(wert: Any, schluessel: str | None, tiefe: int) -> Any:
        nonlocal anzahl
        if isinstance(wert, str):
            neu = text_neu(wert, schluessel)
            if neu != wert:
                anzahl += 1
            return neu
        # Tiefer steigt nichts hinunter, was ``pruefen`` bestanden hat.
        if tiefe >= MAX_TIEFE:
            return wert
        if isinstance(wert, list):
            # Eine Liste unter ``area_id`` gibt es nicht - ihre Einträge
            # gelten als gewöhnliche Werte.
            liste = [wert_neu(eintrag, None, tiefe + 1) for eintrag in wert]
            geaendert = any(a is not b for a, b in zip(liste, wert, strict=True))
            return liste if geaendert else wert
        if isinstance(wert, dict):
            objekt: dict[Any, Any] = {}
            geaendert = False
            for name, inhalt in wert.items():
                neuer_inhalt = wert_neu(inhalt, name if isinstance(name, str) else None, tiefe + 1)
                neuer_name = wechsel.get(name, name) if isinstance(name, str) else name
                # Steht unter dem neuen Namen schon etwas, bleibt der alte
                # Eintrag stehen: lieber ein Rest, den niemand mehr liest,
                # als eine Einstellung überschrieben.
                if neuer_name != name and neuer_name in wert:
                    neuer_name = name
                if neuer_name != name:
                    anzahl += 1
                if neuer_name != name or neuer_inhalt is not inhalt:
                    geaendert = True
                objekt[neuer_name] = neuer_inhalt
            return objekt if geaendert else wert
        return wert

    ergebnis = wert_neu(building, None, 0)
    return ergebnis, anzahl


# ── Was der Hub antwortet, ohne etwas zu tun ────────────────────────────


def _installation() -> str:
    """Der «Installationscode» der Lizenzauskunft: sechzehn Hex-Zeichen.

    Das Original bildet ihn aus der Kennung der Home-Assistant-Instanz,
    und der Shop bindet gekaufte Packs daran. Hier nimmt der Hub keine
    Packs an - der Code ist deshalb fest und für jedes HomePilot gleich,
    statt eine Bindung vorzutäuschen, die es nicht gibt.
    """
    return hashlib.sha256(b"neonplan3d:homepilot").hexdigest()[:16]


#: Die ehrliche Auskunft: keine Lizenz. Feld für Feld das, was das
#: Original ohne eingetragenen Schlüssel antwortet. ``active`` ist nie
#: wahr und ``packs`` nie gefüllt - an ``packs[].features`` hängt in der
#: Oberfläche alles Bezahlte.
LIZENZ_OHNE: dict[str, Any] = {
    "instance": _installation(),
    "active": False,
    "key_hint": None,
    "licensee": None,
    "checked_at": None,
    "error": None,
    "shop_url": "https://mastershort.de/neonplan3d/",
    "packs": [],
    "offers": [],
    "loyalty": None,
    "supporter": None,
    "newsletter": None,
    "updates": [],
    "trial": None,
}

_N = "neonplan3d/"

#: Befehle mit einer festen, harmlosen Antwort. Ein Fehler wäre hier das
#: Schlechtere: Auf eine Absage bei ``packs/list`` fragt die Oberfläche
#: viermal nach, bei ``license/get`` bei jedem Zeichnen neu, und bei
#: ``voice/subscribe`` zweimal je Zustandsänderung im Haus.
#:
#: Die drei Abos antworten mit nichts: Ihre Ereignisse verteilt die Route
#: über den WebSocket, und ``voice/subscribe`` bekommt nie eines.
FESTE_ANTWORTEN: dict[str, Any] = {
    _N + "packs/list": {"packs": []},
    _N + "license/get": LIZENZ_OHNE,
    _N + "previews/get": {"base": None, "packs": [], "items": [], "bundle": None},
    _N + "diagnostics/client": {"enabled": False},
    _N + "voice/settings": {"sentences": "off"},
    _N + "locate/ask": None,
    _N + "screens/list": {"screens": []},
    _N + "building/subscribe": None,
    _N + "plans/subscribe": None,
    _N + "voice/subscribe": None,
    # Zwei Befehle von Home Assistant selbst, die die 3D-Ansicht für
    # Verlaufskurven ruft. Leer heisst dort «keine Daten», und sie zeichnet
    # dann einfach keine.
    "recorder/statistics_during_period": {},
    "history/history_during_period": {},
}

SATZ_EIN_PLAN = "Mehrere Pläne gibt es in dieser Fassung nicht."
SATZ_SHOP = "Erweiterungen aus dem Shop gibt es in HomePilot nicht."
SATZ_KEIN_SCHLUESSEL = "In HomePilot ist kein Lizenzschlüssel eingetragen - und es lässt sich keiner eintragen."
SATZ_ZEITREISE = "Die Zeitreise ist eine Erweiterung aus dem Shop - die gibt es in HomePilot nicht."
# Beide Bedingungen stehen im Satz: ``darf_zeichnen`` verlangt «Geräte
# einrichten» UND kein Probierkonto. Wer im Testmodus den Satz «ändert nur, wer
# Geräte einrichten darf» las, obwohl er genau das darf, erfuhr den wahren
# Grund nicht. Dasselbe sagt die Brücke unter dem leeren Haus (bruecke.js).
SATZ_KEIN_RECHT = "Den Plan des 3D-Hauses ändert nur, wer Geräte einrichten darf (im Testmodus nicht)."
#: Der Code und der Satz, wenn ein Einspielen «nur wenn leer» (``nur_wenn_leer``)
#: auf einen Plan trifft, in dem inzwischen etwas steht. Den Code kennt nur die
#: Brücke; die mitgelieferte Oberfläche sendet das Feld nie.
CODE_BELEGT = "belegt"
SATZ_BELEGT = (
    "Im Haus ist inzwischen etwas gezeichnet - es wurde nichts eingespielt "
    "und nichts überschrieben."
)
# Das Fenster «Ortung einrichten» setzt die Antwort ungeprüft als Meldung in
# jeden seiner vier Reiter: Mit dem blossen Befehlsnamen (so antwortet der Hub
# auf alles Unbekannte) stand dort «neonplan3d/locate/config» und sonst nichts.
SATZ_ORTUNG = "Die Ortung von Personen gibt es in HomePilot nicht."

#: Befehle, die der Hub ehrlich ablehnt: Befehl → (Code, Satz). Die Codes
#: ``no_key`` und ``not_unlocked`` kennt die Oberfläche und sagt dazu
#: selbst etwas Passendes; beides ist hier schlicht wahr.
ABSAGEN: dict[str, tuple[str, str]] = {
    **{
        _N + f"plans/{was}": ("not_supported", SATZ_EIN_PLAN)
        for was in ("create", "update", "order", "delete", "restore", "locate")
    },
    **{
        _N + was: ("not_supported", SATZ_SHOP)
        for was in (
            "license/activate",
            "license/remove",
            "license/trial_start",
            "packs/import",
            "packs/remove",
        )
    },
    # Alle ausser ``locate/ask`` (das beantwortet FESTE_ANTWORTEN mit nichts,
    # weil die Oberfläche es schon beim Start fragt): Die rufen nur die
    # Einstellungen der Ortung - und die zeigen die Absage als Satz.
    **{
        _N + f"locate/{was}": ("not_supported", SATZ_ORTUNG)
        for was in ("config", "configure", "nearby", "calibrate", "quality", "subscribe", "rec")
    },
    _N + "license/refresh": ("no_key", SATZ_KEIN_SCHLUESSEL),
    _N + "packs/install": ("no_key", SATZ_KEIN_SCHLUESSEL),
    _N + "timetravel/history": ("not_unlocked", SATZ_ZEITREISE),
}

#: Was am Plan oder an den Bildern etwas ändert oder das ganze Haus auf
#: einmal herausgibt - nur für den, der zeichnen darf.
NUR_ADMIN = frozenset(
    _N + was
    for was in (
        "building/save",
        "image/set",
        "image/delete",
        "history/list",
        "history/snapshot",
        "history/restore",
        "backup/export",
        "backup/import",
    )
)


def planliste(revision: int, building: Any) -> dict[str, Any]:
    """Die Antwort auf ``plans/list``: der eine Hauptplan (rein, testbar).

    Ohne Namen - die Oberfläche setzt dann ihr eigenes Wort dafür
    («Zuhause»). Der Papierkorb ist leer, weil nie etwas hineinkommt.
    """
    floors, rooms, furniture = kennzahlen(building)
    return {
        "plans": [
            {
                "id": HAUPTPLAN,
                "name": None,
                "icon": None,
                "site": None,
                "created": None,
                "revision": revision,
                "floors": floors,
                "rooms": rooms,
                "furniture": furniture,
            }
        ],
        "trash": [],
        "locate_plan": HAUPTPLAN,
    }


def sicherung(building: Any) -> dict[str, Any]:
    """Die Antwort auf ``backup/export`` (rein, testbar).

    Die Form des Originals in Fassung 2, damit sich die Datei auch in
    einem echten NeonPlan einspielen lässt: der Hauptplan, keine weiteren
    Pläne, keine Packs. Die Bilder holt die Oberfläche danach einzeln.
    """
    return {
        "format": "neonplan3d-backup",
        "version": 2,
        "building": building,
        "main": {"name": None, "icon": None, "site": None},
        "plans": [],
        "packs": [],
    }


def uebergangen(msg: Mapping[str, Any]) -> list[dict[str, str]]:
    """Was aus einer eingespielten Sicherung **nicht** übernommen wird (rein, testbar).

    Packs nimmt der Hub nie an: Das Original prüft ihre Unterschrift und
    ihre Bindung an die Installation, und beides kann er nicht - ein
    ungeprüft angenommenes Pack schaltete Bezahltes frei. Weitere Pläne
    gibt es in dieser Fassung nicht. Beides steht in der Antwort, damit
    die Oberfläche es sagen kann, statt dass es still fehlt.

    Die Oberfläche zeigt von jedem Eintrag nur ``id``, in einem Satz über
    «übersprungene Packs» - ein übergangener Plan nennt sich dort deshalb
    selbst «Plan …», sonst läse man seinen Namen als den eines Packs.
    """
    liste: list[dict[str, str]] = []
    for pack in _liste(msg.get("packs")):
        name = str(pack.get("id") or "?") if isinstance(pack, dict) else "?"
        liste.append({"id": name[:64], "reason": "not_supported"})
    for plan in _liste(msg.get("plans")):
        name = str(plan.get("name") or plan.get("id") or "?") if isinstance(plan, dict) else "?"
        liste.append({"id": f"Plan «{name[:60]}»", "reason": "single_plan"})
    return liste
