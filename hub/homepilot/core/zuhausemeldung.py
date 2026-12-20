"""Nachrichten aus Abläufen, die nur zuhause gelten (Punkt 796).

Der Fall aus dem Haus: «Waschmaschine ist fertig – die Wäsche ist parat
für den Tumbler» und «Geschirrspüler ist fertig – du kannst ihn nun
ausräumen» kamen auch auf das Telefon dessen, der gerade unterwegs war.
Dort sind sie nur ein Brummen im Weg: ausräumen kann man erst, wenn man
da ist.

Also je Nachricht ein Schalter «nur wenn zuhause» (``home_only`` an der
Aktion, im Editor «Nur zuhause»), mit zwei Hälften, die zusammengehören:

1. **Wer ausdrücklich weg ist, bekommt die Nachricht nicht jetzt**, sie
   wird für ihn vorgemerkt.
2. **Kommt er heim und gilt sie noch, bekommt er sie dann.** Eine fertige
   Maschine ist ja nicht erledigt, nur weil man nicht dabei war – und eine,
   die inzwischen ausgeräumt und neu gestartet wurde, soll nicht mehr
   melden, dass sie fertig ist.

Hier steht, was entscheidbar ist (rein, testbar): wer wartet, ob eine
vorgemerkte Meldung noch gilt, was beim Heimkommen rausgeht. Die Uhr, die
Ablage und der Versand sind in ``core/zuhausewache.py``.

Dieselbe Vorsicht wie bei den Zielen «anwesend» und «unterwegs»
(``push.anwesende``) und den Live-Karten (``livekarten.nicht_zuhause``):
Zurückgehalten wird nur, wer *nachweislich* anderswo steht. Wessen Telefon
schweigt oder wer gar keine Ortung hat, bekommt die Nachricht sofort -
eine Meldung darf nicht an der Ortung scheitern.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

#: Ablage in ``hub.data``.
STORE_KEY = "zuhause_meldungen"

#: So lange gilt eine vorgemerkte Meldung höchstens. Wer nach einem
#: Wochenende heimkommt, soll nicht von einer Waschmaschine hören, die
#: seit Freitag fertig ist - die ist längst ausgeräumt, ohne dass der Hub
#: es gemerkt hätte (er sieht nur ihren Zustand, nicht ihren Inhalt).
GUELTIG_SEKUNDEN = 12 * 3600.0

#: Mehr als so viele vorgemerkte Meldungen zugleich gibt es nie - die
#: ältesten fallen heraus. Ein kaputter Ablauf, der im Sekundentakt
#: auslöst, soll die Ablage nicht füllen.
HOECHSTENS = 100

#: Was als «zuhause» zählt - dieselben Schreibweisen wie in
#: ``push._ZUHAUSE``.
_ZUHAUSE = ("home", "on", "true")
#: Was weder zuhause noch weg ist: kein Telefon, keine Meldung.
_UNBEKANNT = ("", "unknown")


def ist_weg(zustand: Any) -> bool:
    """Steht diese Person ausdrücklich anderswo? (rein, testbar)

    ``away`` oder ein benannter Ort («schule») - alles, was weder
    zuhause noch unbekannt ist.
    """
    wert = str(zustand or "").strip().lower()
    return wert not in _ZUHAUSE and wert not in _UNBEKANNT


def ist_da(zustand: Any) -> bool:
    """Steht diese Person ausdrücklich zuhause? (rein, testbar)"""
    return str(zustand or "").strip().lower() in _ZUHAUSE


def trennen(
    tokens: list[str],
    token_nutzer: dict[str, str],
    zustaende: dict[str, str] | None,
) -> tuple[list[str], list[str]]:
    """Wer bekommt die Nachricht jetzt, wer wartet? (rein, testbar)

    ``tokens`` sind die Empfänger, wie ``PushService.recipients`` sie
    aufgelöst hat, ``token_nutzer`` sagt, wem welches Telefon gehört,
    ``zustaende`` ist Name → Ortungszustand. Zurück kommen die Telefone,
    die sofort bekommen, und die Namen, für die vorgemerkt wird.

    Eine Person mit zwei Telefonen wartet mit beiden: Dass das iPad im
    Haus liegt, heisst nicht, dass sie da ist.
    """
    if not zustaende:
        return list(tokens), []
    sofort: list[str] = []
    wartende: list[str] = []
    for token in tokens:
        name = token_nutzer.get(token, "")
        if name and name in zustaende and ist_weg(zustaende[name]):
            if name not in wartende:
                wartende.append(name)
        else:
            sofort.append(token)
    return sofort, sorted(wartende)


def stand_von(entity: Any) -> str | None:
    """Der Zustand des Auslösers, an dem sich «noch aktuell» misst (rein, testbar).

    Der Zustandswert des Geräts, das den Ablauf ausgelöst hat: Die
    Waschmaschine steht auf «idle», solange nichts Neues beginnt - und
    in dem Augenblick, in dem sie wieder läuft, ist «fertig» überholt.
    Ohne Gerät (Zeitauslöser) gibt es nichts zu vergleichen: ``None``.
    """
    if entity is None:
        return None
    wert = (getattr(entity, "state", None) or {}).get("state")
    return None if wert is None else str(wert)


def vormerken(
    rows: Any, eintrag: dict[str, Any], jetzt: float
) -> list[dict[str, Any]]:
    """Eine Meldung für jemanden vormerken (rein, testbar).

    Dieselbe Meldung (derselbe Ablauf, dieselbe Person, derselbe
    Auslöser) steht nur einmal da: Lief die Maschine am Nachmittag
    zweimal durch, wartet die zweite Meldung, nicht beide - beim
    Heimkommen genügt eine Nachricht «Waschmaschine ist fertig».
    Abgelaufenes wird gleich mit weggeräumt.
    """
    schluessel = (eintrag.get("user"), eintrag.get("automation"), eintrag.get("ausloeser"))
    neue = [
        row
        for row in (rows or [])
        if isinstance(row, dict)
        and (row.get("user"), row.get("automation"), row.get("ausloeser")) != schluessel
        and not abgelaufen(row, jetzt)
    ]
    neue.append({**eintrag, "seit": jetzt})
    return neue[-HOECHSTENS:]


def abgelaufen(row: dict[str, Any], jetzt: float) -> bool:
    """Ist die Meldung so alt, dass sie nicht mehr zählt? (rein, testbar)

    Eine Zeile ohne lesbaren Zeitpunkt gilt als abgelaufen: Sie nach
    Jahren noch auszuliefern wäre schlimmer, als sie zu verlieren.
    """
    seit = row.get("seit")
    if seit is None:
        return True
    try:
        return jetzt - float(seit) >= GUELTIG_SEKUNDEN
    except (TypeError, ValueError):
        return True


def noch_aktuell(
    row: dict[str, Any],
    jetzt: float,
    *,
    ablauf_aktiv: bool,
    stand_jetzt: str | None,
) -> bool:
    """Gilt eine vorgemerkte Meldung noch? (rein, testbar)

    Drei Gründe, sie fallen zu lassen:

    - **Zu alt** (``GUELTIG_SEKUNDEN``).
    - **Der Ablauf gibt es nicht mehr oder er ist abgeschaltet.** Wer ihn
      ausgeschaltet hat, will die Meldung nicht mehr.
    - **Der Auslöser steht anders da als beim Auslösen.** Beim Vormerken
      wurde sein Zustand mitgeschrieben; hat er sich geändert (die
      Maschine läuft wieder, die Türe ist zu), ist das Ereignis
      überholt. Fehlte der Zustand schon damals (Zeitauslöser), zählt
      nur das Alter.
    """
    if abgelaufen(row, jetzt) or not ablauf_aktiv:
        return False
    damals = row.get("stand")
    if damals is None:
        return True
    return stand_jetzt == damals


def abfertigen(
    rows: Any,
    zustaende: dict[str, str] | None,
    jetzt: float,
    aktuell: Callable[[dict[str, Any]], bool],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Was geht jetzt raus, was bleibt vorgemerkt? (rein, testbar)

    Raus geht, was einer Person gehört, die ausdrücklich zuhause steht
    **und** noch gilt. Wer heimkommt und dessen Meldung überholt ist,
    verliert sie still. Alles andere bleibt, bis es abläuft - auch für
    jemanden, dessen Telefon gerade schweigt: Dass er wieder auftaucht,
    ist möglich, und die Meldung gilt ja noch.

    ``aktuell`` entscheidet über «noch aktuell» (``noch_aktuell`` mit
    dem, was nur der Hub sieht: der Ablauf und der Auslöser).
    Zurück: (senden, behalten).
    """
    senden: list[dict[str, Any]] = []
    behalten: list[dict[str, Any]] = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        if abgelaufen(row, jetzt):
            continue
        if ist_da((zustaende or {}).get(str(row.get("user") or ""))):
            if aktuell(row):
                senden.append(row)
            continue
        behalten.append(row)
    return senden, behalten
