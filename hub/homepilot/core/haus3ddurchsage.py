"""Durchsage im 3D-Haus: wer bekommt sie, wann ist Ruhe, was steht im Verlauf (Punkt 788).

Alles hier ist rein und testbar: keine Ein- und Ausgabe, keine Uhr (``jetzt``
und ``minute`` kommen von aussen), kein Hub. Die Route
(``api/routes/haus3ddurchsage.py``) reicht Geräte, Konto und Einstellungen
herein und bekommt Entscheidungen heraus; der Ton selbst entsteht in
``core/say.py``, gespielt wird über die Befehlsroute der Kacheln.

Geräte sind die Wörterbücher, die ``ctx.visible`` liefert (``Entity.as_dict``).

Sechs Dinge, die man der Datei nicht ansieht:

- **Aufgelöst wird nur die sichtbare Liste.** ``aufloesen`` bekommt, was die
  Person sieht - und nichts sonst. Ein Zimmer, das sie nicht sehen darf,
  gleicht einem Zimmer ohne Box: Es ist weder Ziel noch «übersprungen» noch
  in einer Etage genannt. Sonst verriete «Kinderzimmer (Ruhezeit)», dass dort
  eine Box steht und gerade Nachtruhe gilt.
- **Gruppen und Geräte mit Bild sind nie Ziel**, auch nicht von Hand
  gewählt: Eine Cast-Gruppe spielt auf ihren Mitgliedern mit, die ohnehin
  einzeln dastehen (doppelt gesprochen), und ein Fernseher mit Bild wird für
  die Durchsage vom Film auf den Cast-Empfänger geholt.
- **«Wo sich etwas bewegt» ist keine Personenortung.** Der Hub weiss nur,
  wo ein Melder zuletzt «an» war. Ein Melder fällt nach ein bis fünf Minuten
  auf «aus», auch wenn jemand still am Tisch sitzt - darum der Nachlauf von
  zehn Minuten. Zimmer ohne Melder zählen nie. Wird niemand gefunden, geht
  **nichts** hinaus, kein stiller Rückfall auf «alle».
- **Etagen kommen über die ``area_id``**, nicht über den Namen im Plan: Den
  kann man im Editor umbenennen, ohne dass der Hub etwas davon erfährt.
- **Die Ruhezeit ist je Zimmer** und gilt, sobald eine der Zimmer einer Box
  gerade ruht. Ein Fenster darf über Mitternacht gehen.
- **Der Verlauf kennt keinen Text.** Er sagt «gesendet an Küche um 12:03» -
  Durchsagen tragen Namen und Gespräche, und was nicht gespeichert wird,
  kann nicht herauskommen.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime
from typing import Any

from . import brandmelder, ton
from .haus3d import bereich_id
from .users import Role

#: Wie lange nach dem letzten «an» ein Zimmer noch als belegt gilt.
NACHLAUF_S = 600.0
#: Wie lange eine Kamerabewegung zählt - dieselbe Frist wie die App
#: (``KAMERA_BEWEGUNG_MS`` in ``app/src/lib/bewegung.ts``); ein Test liest sie dort.
KAMERA_S = 180.0

MELDER_KLASSEN = ("motion", "occupancy", "presence")
MELDER_WOERTER = ("bewegung", "präsenz", "praesenz", "motion", "presence")

#: Die vier Arten, ein Ziel zu nennen.
ZIEL_ARTEN = ("raeume", "alle", "etage", "belegt")

#: Länge eines Satzes - dieselbe Zahl wie ``say.MAX_TEXT`` (ein Test hält sie gleich).
MAX_TEXT = 200
MAX_RAEUME = 40
MAX_NAME = 80

#: Die Lautstärken, wie in der App (``LAUTSTAERKEN`` in ``app/src/lib/durchsage.ts``):
#: vier Stufen statt einer freien Zahl. Der Server zählt sie auf - eine andere Zahl
#: ist ein Fehler, kein Wunsch.
LAUTSTAERKEN = (30, 50, 70, 90)
STANDARD_LAUTSTAERKE = 70
#: Ein Kind spricht nie lauter als das.
KIND_LAUTSTAERKE_MAX = 70

#: Der Startbestand der App (``STANDARDTEXTE``, ein Test hält beide gleich). Für ein Kind
#: sind das **alle** Sätze: Seine eigene Liste kann es selbst schreiben, und «nur Sätze aus
#: der Liste» wäre dann kein Schutz.
STANDARDSAETZE = (
    "Essen ist fertig!",
    "Bitte zum Essen kommen.",
    "Wir gehen los.",
    "Besuch ist da.",
    "Bitte einmal ans Telefon.",
    "Gute Nacht!",
)
#: So viele eigene Sätze je Zimmer (der Speicher der Einstellungen ist 32 KB gross).
MAX_SAETZE_JE_RAUM = 8
#: So viele Sätze trägt die persönliche Liste der App (``HOECHSTENS_EIGENE``).
MAX_SAETZE_PERSOENLICH = 12

#: Der Verlauf: so viele Zeilen je Person, so lange.
VERLAUF_ZEILEN = 10
VERLAUF_TAGE = 7

#: Derselbe Satz an dasselbe Ziel: so lange gilt ein zweiter Tipp als Doppeltipp.
DOPPELT_S = 3.0
#: Und so viele Durchsagen darf ein Konto je Minute machen, ob gleicher Text oder nicht.
JE_MINUTE = 8

SATZ_ZIEL_UNKLAR = "Wohin die Durchsage gehen soll, ist unklar."
SATZ_KEIN_ZIMMER = "Es fehlt mindestens ein Zimmer."
SATZ_KEINE_ETAGE = "Es fehlt die Etage."
SATZ_KEIN_TEXT = "Ohne Text keine Durchsage."
SATZ_UNLESBAR = "Der Satz enthält Zeichen, die der Hub nicht lesen kann."
SATZ_ZU_LANG = f"Bitte kurz halten - höchstens {MAX_TEXT} Zeichen."
SATZ_LAUTSTAERKE = "Die Lautstärke ist 30, 50, 70 oder 90."
SATZ_NIEMAND = "Gerade hat sich nirgends etwas bewegt."
SATZ_KEINE_BOX = "Dort steht kein Lautsprecher, der Durchsagen kann."
SATZ_KEINE_STIMME = (
    "Für eigene Sätze braucht der Hub eine lokale Stimme - sonst ginge der Text an Google. "
    "Die fertigen Sätze gehen auch ohne."
)
SATZ_NUR_LISTE = "Kinder sagen nur die fertigen Sätze aus der Liste."
SATZ_RUHE = "In den Zimmern ist gerade Ruhezeit."
SATZ_DOPPELT = "Eben schon gesendet."
SATZ_ZU_OFT = "Zu viele Durchsagen kurz hintereinander - gleich wieder."


# ── Zeichen ─────────────────────────────────────────────────────────────────


def kodierbar(text: str) -> bool:
    """Lässt sich dieser Text als UTF-8 schreiben? (rein, testbar)

    Gültiges JSON darf ein einzelnes Surrogat tragen (``"a\\ud83d"``), Python liest es
    anstandslos - nur schreiben lässt es sich nicht. Ein solcher Satz in der Ablage
    liess jeden späteren Schreibvorgang des Hubs scheitern und jede Antwort, die ihn
    enthielt, zur 500 werden. Darum kommt er gar nicht erst hinein."""
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


# ── Geräte ──────────────────────────────────────────────────────────────────


def art_von(geraet: Mapping[str, Any]) -> str:
    """Die Geräteart als Text, ob Aufzählung oder schon Text (rein, testbar)."""
    art = geraet.get("kind")
    return str(getattr(art, "value", art))


def raeume_von(geraet: Mapping[str, Any]) -> list[str]:
    """Alle Zimmer eines Geräts (rein, testbar): ``rooms`` zuerst, sonst ``room``."""
    zimmer = [str(r) for r in (geraet.get("rooms") or []) if r]
    if not zimmer and geraet.get("room"):
        zimmer = [str(geraet["room"])]
    return zimmer


def ist_ziel(geraet: Mapping[str, Any]) -> bool:
    """Taugt dieses Gerät als Ziel einer Durchsage? (rein, testbar)

    Ein Lautsprecher, der ``play_url`` kann und erreichbar ist - und weder
    Gruppe noch Gerät mit Bild (siehe Kopf der Datei). Auch von Hand wählbar
    wird beides nicht."""
    zustand = geraet.get("state") or {}
    return (
        art_von(geraet) == "media_player"
        and "play_url" in (geraet.get("commands") or [])
        and geraet.get("available", True) is not False
        and not zustand.get("is_group")
        and not zustand.get("has_screen")
    )


def boxen_je_raum(geraete: Iterable[Mapping[str, Any]]) -> dict[str, list[Mapping[str, Any]]]:
    """Zimmer → seine Lautsprecher (rein, testbar). Ohne Zimmer unter dem Schlüssel ``""``."""
    ergebnis: dict[str, list[Mapping[str, Any]]] = {}
    for geraet in geraete:
        if not ist_ziel(geraet):
            continue
        for raum in raeume_von(geraet) or [""]:
            ergebnis.setdefault(raum, []).append(geraet)
    return ergebnis


def ist_melder(geraet: Mapping[str, Any]) -> bool:
    """Meldet dieses Gerät Bewegung? (rein, testbar) - wie ``alarm_rules.ist_bewegung`` und die App."""
    art = art_von(geraet)
    if art == "camera":
        return True
    if art != "binary_sensor":
        return False
    klasse = str((geraet.get("state") or {}).get("device_class") or "").lower()
    if klasse:
        return klasse in MELDER_KLASSEN
    name = str(geraet.get("name") or "").lower()
    return any(wort in name for wort in MELDER_WOERTER)


def _epoche(wert: Any) -> float | None:
    """Ein Zeitpunkt (Protect meldet ``last_motion`` als ISO-Text) in Sekunden seit 1970 (rein, testbar)."""
    if isinstance(wert, bool):
        return None
    if isinstance(wert, (int, float)):
        return float(wert)
    try:
        return datetime.fromisoformat(str(wert)).timestamp()
    except ValueError:
        return None


def belegung(geraete: Iterable[Mapping[str, Any]], jetzt: float) -> dict[str, str]:
    """Zimmer → ``"jetzt"`` oder ``"kuerzlich"`` (rein, testbar).

    «Belegt» heisst: dort hat sich etwas bewegt - nicht, dass jemand dort sitzt. Ein Melder
    auf «an» zählt «jetzt»; einer, der vor höchstens ``NACHLAUF_S`` auf «aus» fiel,
    «kürzlich». Eine Kamera zählt mit einer erkannten Sache oder Bewegung, höchstens
    ``KAMERA_S`` alt (dieselbe Frist wie die App). Zimmer ohne Melder stehen nicht in der
    Antwort. Es werden nur Bewegungsfelder gelesen, nie ein Bild."""
    ergebnis: dict[str, str] = {}
    for geraet in geraete:
        if not ist_melder(geraet) or geraet.get("available", True) is False:
            continue
        zustand = geraet.get("state") or {}
        wert = ""
        if art_von(geraet) == "camera":
            zuletzt = _epoche(zustand.get("last_motion"))
            if zuletzt is not None and jetzt - zuletzt > KAMERA_S:
                continue
            aktiv = str(zustand.get("motion")) == "on" or any(
                str(feld).startswith("detected_") and str(v) == "on" for feld, v in zustand.items()
            )
            wert = "jetzt" if aktiv else ""
        elif str(zustand.get("state")) == "on":
            wert = "jetzt"
        else:
            wechsel = geraet.get("last_change")
            if (
                isinstance(wechsel, (int, float))
                and not isinstance(wechsel, bool)
                and 0 <= jetzt - float(wechsel) <= NACHLAUF_S
            ):
                wert = "kuerzlich"
        if not wert:
            continue
        for raum in raeume_von(geraet):
            if ergebnis.get(raum) != "jetzt":
                ergebnis[raum] = wert
    return ergebnis


def melder_raeume(geraete: Iterable[Mapping[str, Any]]) -> set[str]:
    """In welchen Zimmern gibt es überhaupt einen Melder? (rein, testbar)"""
    return {raum for geraet in geraete if ist_melder(geraet) for raum in raeume_von(geraet)}


# ── Plan ────────────────────────────────────────────────────────────────────


def etagen(plan: Mapping[str, Any] | None, raumnamen: Iterable[str]) -> list[dict[str, Any]]:
    """Die Etagen des 3D-Plans mit den Zimmern des Hubs darin (rein, testbar).

    Der Plan nennt je Raum eine ``area_id``; sie ist aus dem Zimmernamen des Hubs
    gerechnet (``bereich_id``). Räume ohne ``area_id`` oder mit einem Bereich, den
    ``raumnamen`` nicht kennt, fehlen - sie lassen sich nur über «Alle» erreichen.
    ``raumnamen`` sind die Zimmer, die die Person sehen darf: Was sie nicht sieht,
    steht in keiner Etage. ``raeume`` der Antwort tragen die Kennung des Raums im
    Plan (``id``), damit die Seite das gewählte Zimmer von NeonPlan (``roomId``)
    dem Zimmer des Hubs zuordnen kann - ohne je den Namen im Plan zu lesen."""
    nach_bereich = {bereich_id(name): name for name in raumnamen}
    ergebnis: list[dict[str, Any]] = []
    for etage in (plan or {}).get("floors") or []:
        if not isinstance(etage, Mapping):
            continue
        namen: list[str] = []
        im_plan: list[dict[str, str]] = []
        for raum in etage.get("rooms") or []:
            if not isinstance(raum, Mapping):
                continue
            name = nach_bereich.get(str(raum.get("area_id") or ""))
            if not name:
                continue
            if name not in namen:
                namen.append(name)
            if isinstance(raum.get("id"), str):
                im_plan.append({"id": raum["id"], "raum": name})
        ergebnis.append(
            {
                "id": str(etage.get("id")),
                "name": str(etage.get("name") or "")[:MAX_NAME],
                "raeume": namen,
                "plan": im_plan,
            }
        )
    return ergebnis


# ── Ruhezeit ────────────────────────────────────────────────────────────────


def minute_von(jetzt: float) -> int:
    """Minuten seit Mitternacht, Ortszeit des Hubs (rein, testbar)."""
    stand = time.localtime(jetzt)
    return stand.tm_hour * 60 + stand.tm_min


def ruhe_gilt(eintrag: Mapping[str, Any] | None, minute: int) -> bool:
    """Gilt für dieses Zimmer gerade Ruhezeit? (rein, testbar)

    ``minute`` sind Minuten seit Mitternacht. Ein Fenster darf über Mitternacht gehen
    (22:00 bis 07:00); ein Eintrag mit unlesbarer Zeit gilt nie - eine Ruhezeit, die
    man nicht lesen kann, soll nicht stillschweigend alles verstummen lassen."""
    if not eintrag or not eintrag.get("an"):
        return False
    von, bis = ton.minuten(eintrag.get("von")), ton.minuten(eintrag.get("bis"))
    if von is None or bis is None:
        return False
    return ton.im_fenster(minute, von, bis)


def ruhe_aus_zeilen(zeilen: Iterable[Any]) -> dict[str, dict[str, Any]]:
    """Die gespeicherten Zeilen als Zimmer → Eintrag (rein, testbar). Unlesbares fällt weg."""
    ergebnis: dict[str, dict[str, Any]] = {}
    for zeile in zeilen:
        if not isinstance(zeile, Mapping) or not isinstance(zeile.get("raum"), str):
            continue
        von, bis = ton.minuten(zeile.get("von")), ton.minuten(zeile.get("bis"))
        if von is None or bis is None:
            continue
        ergebnis[zeile["raum"]] = {
            "an": bool(zeile.get("an")),
            "von": f"{von // 60:02d}:{von % 60:02d}",
            "bis": f"{bis // 60:02d}:{bis % 60:02d}",
        }
    return ergebnis


def ruhe_zu_zeilen(ruhen: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Die Zimmer → Eintrag wieder als Zeilen zum Speichern (rein, testbar)."""
    return [{"raum": raum, **dict(eintrag)} for raum, eintrag in sorted(ruhen.items())]


def ruhe_pruefen(roh: Any) -> dict[str, Any]:
    """Eine Ruhezeit aus der Anfrage prüfen und normen (rein, testbar).

    Wirft ``ValueError`` mit einem Satz. ``an`` muss ein Wahrheitswert sein; ``von``
    und ``bis`` ``HH:MM``, und ein Fenster ohne Breite (22:00 bis 22:00) ist keines."""
    if not isinstance(roh, Mapping) or not isinstance(roh.get("an"), bool):
        raise ValueError("Die Ruhezeit braucht «an» (ja oder nein), «von» und «bis».")
    von, bis = ton.minuten(roh.get("von")), ton.minuten(roh.get("bis"))
    if von is None or bis is None:
        raise ValueError("«von» und «bis» sind Uhrzeiten wie 22:00.")
    if von == bis:
        raise ValueError("Von und bis dürfen nicht dieselbe Uhrzeit sein.")
    return {"an": roh["an"], "von": f"{von // 60:02d}:{von % 60:02d}", "bis": f"{bis // 60:02d}:{bis % 60:02d}"}


def irgendwo_ruhe(ruhen: Mapping[str, Mapping[str, Any]], minute: int) -> bool:
    """Ruht gerade irgendein Zimmer? (rein, testbar)

    Die Frage hinter den Lautsprechern, die zu keinem Zimmer gehören: Eine Gruppe
    spielt auf ihren Mitgliedern mit, eine Box ohne Zimmer kann überall stehen - der
    Hub weiss nicht wo, und wo er es nicht weiss, kann er nicht ausschliessen, dass es
    das ruhende Zimmer ist."""
    return any(ruhe_gilt(eintrag, minute) for eintrag in ruhen.values())


def ist_gruppe(geraet: Mapping[str, Any]) -> bool:
    """Ist dieses Gerät eine Lautsprechergruppe? (rein, testbar)"""
    return bool((geraet.get("state") or {}).get("is_group"))


def ruhende_boxen(
    geraete: Iterable[Mapping[str, Any]], ruhen: Mapping[str, Mapping[str, Any]], minute: int
) -> set[str]:
    """Die Kennungen der Lautsprecher, die gerade nicht sprechen sollen (rein, testbar).

    Für die alten Wege (Durchsage-Kachel der App, Aktion «Durchsage» der Abläufe), die
    keine Zimmer kennen, nur Boxen. Es ruht, wessen Zimmer ruht - und **sobald irgendwo
    Ruhezeit gilt**, auch jede Gruppe und jede Box ohne Zimmer (siehe ``irgendwo_ruhe``):
    Sonst wäre «alle Boxen» der Weg um die Nachtruhe des Kinderzimmers herum. Ohne eine
    Ruhezeit, die gerade gilt, ruht niemand."""
    ruht_irgendwo = irgendwo_ruhe(ruhen, minute)
    ergebnis: set[str] = set()
    for geraet in geraete:
        zimmer = raeume_von(geraet)
        if any(ruhe_gilt(ruhen.get(raum), minute) for raum in zimmer) or (
            ruht_irgendwo and (ist_gruppe(geraet) or not zimmer)
        ):
            ergebnis.add(str(geraet["id"]))
    return ergebnis


def darf_durchsagen(
    kann_steuern: bool, ist_kind: bool, kinder_erlaubt: bool, kind_hat_zimmer: bool
) -> bool:
    """Darf diese Person Durchsagen senden? (rein, testbar)

    Wer steuern darf - und ein Kind nur, wenn der Besitzer es erlaubt hat **und** das Kind eigene
    Zimmer hat («nur in die eigenen» heisst sonst nirgends). Die eine Antwort für das Durchsage-Blatt
    (``darf.senden``) und für den Knopf «Durchsage hierher» auf der Karte des Klangs
    (``darf.durchsage``): Zwei Rechnungen derselben Frage gingen früher oder später auseinander, und
    die Seite böte dann an, was das Blatt gleich darauf verneint."""
    return kann_steuern and (not ist_kind or (kinder_erlaubt and kind_hat_zimmer))


def darf_ruhe_uebergehen(user: Any) -> bool:
    """Darf diese Person «Trotzdem senden» sagen? (rein, testbar)

    Besitzer und Bewohner. Nicht: Kinder (die Ruhezeit ist auch für sie da), das
    Probierkonto (macht ohnehin keinen Ton) und geteilte Wandtablets (das Gerät an
    der Wand gehört niemandem im Besonderen - wer davorsteht, soll nicht nachts
    das Kinderzimmer wecken können)."""
    if getattr(user, "shared", False) or getattr(user, "sandbox", False):
        return False
    return getattr(user, "role", "") in (Role.OWNER, Role.RESIDENT)


#: Zustände der Alarmanlage, in denen sie wirklich Alarm schlägt (``alarm_rules.TRIGGERED``
#: und ``BRAND``; ein Test hält beide gleich) - nicht «scharf», «unscharf» oder «eintritt».
ALARM_ZUSTAENDE = ("ausgeloest", "brand")


def ist_dringend(ausloeser: Any) -> bool:
    """Löst dieses Gerät gerade etwas aus, das die Ruhezeit übergeht? (rein, testbar)

    Brand (ein Rauch- oder Gasmelder, der **an** ist) und die Alarmanlage **im Alarm**:
    Wer nachts bei Rauch schweigt, weil im Kinderzimmer Ruhezeit ist, hat die Ruhezeit
    mit dem Brand verwechselt. Es zählt der Zustand, nicht die Art: Ein Ablauf, der um
    22:30 auf «Anlage wird scharf» eine Durchsage macht, ist kein Notfall - und einer, der
    auf «Rauchmelder wieder aus» antwortet, auch nicht. Ein Wort «dringend» für Durchsagen
    gab es bisher nicht - Brand und Alarm rufen ``say.speak`` selbst und kennen die
    Ruhezeit nicht; Abläufe dagegen laufen auf *irgendein* Gerät und brauchen die
    Unterscheidung.

    Was als Rauch- oder Gasmelder zählt, bestimmt die Brandmeldeanlage (``brandmelder``) -
    **dieselbe** Frage, nicht eine zweite Liste: Auch eine Kamera, die einen piependen Melder
    *hört* (``detected_smoke_alarm``, ``detected_co_alarm`` auf «an»), ist dort ein Melder, und
    ein Ablauf, den sie auslöst, schwiege sonst in der Ruhezeit. Eine Kamera mit blosser
    Bewegung ist keiner (ohne diese Felder ist sie kein Melder, und mit ihnen auf «aus» auch
    nicht)."""
    kind = str(getattr(getattr(ausloeser, "kind", ""), "value", getattr(ausloeser, "kind", "")))
    zustand = getattr(ausloeser, "state", None) or {}
    if kind == "alarm":
        return str(zustand.get("state") or "") in ALARM_ZUSTAENDE
    return brandmelder.ist_melder(ausloeser) and brandmelder.meldet(ausloeser)


# ── Ziel ────────────────────────────────────────────────────────────────────


def ziel_pruefen(roh: Any) -> dict[str, Any]:
    """Das Ziel aus der Anfrage (rein, testbar). Wirft ``ValueError`` mit einem Satz."""
    if not isinstance(roh, Mapping) or roh.get("art") not in ZIEL_ARTEN:
        raise ValueError(SATZ_ZIEL_UNKLAR)
    art = str(roh["art"])
    if art == "raeume":
        raeume = roh.get("raeume")
        if not isinstance(raeume, list) or not raeume or len(raeume) > MAX_RAEUME:
            raise ValueError(SATZ_KEIN_ZIMMER)
        namen = [r[:MAX_NAME] for r in raeume if isinstance(r, str) and r.strip()]
        if not namen:
            raise ValueError(SATZ_KEIN_ZIMMER)
        return {"art": art, "raeume": list(dict.fromkeys(namen))}
    if art == "etage":
        etage = roh.get("etage")
        if not isinstance(etage, str) or not etage:
            raise ValueError(SATZ_KEINE_ETAGE)
        return {"art": art, "etage": etage[:MAX_NAME]}
    return {"art": art}


def aufloesen(
    ziel: Mapping[str, Any],
    geraete: Iterable[Mapping[str, Any]],
    plan_etagen: Iterable[Mapping[str, Any]],
    raumnamen: Iterable[str],
    ruhen: Mapping[str, Mapping[str, Any]],
    jetzt: float,
    minute: int,
    ruhe_uebergehen: bool = False,
) -> dict[str, Any]:
    """Welche Lautsprecher bekommen die Durchsage? (rein, testbar)

    ``geraete`` und ``raumnamen`` sind die **sichtbare** Liste der Person (siehe Kopf der
    Datei); ``plan_etagen`` kommt aus ``etagen`` und ist schon auf sie beschränkt.
    Zurück kommen die Kennungen der Boxen, die Zimmer, ``uebersprungen`` mit dem Grund
    je Zimmer (``keine_box``, ``ruhe``, ``niemand``) und ein Text für den Verlauf."""
    sichtbar = set(raumnamen)
    liste = list(geraete)
    je_raum = boxen_je_raum(liste)
    art = ziel["art"]
    if art == "raeume":
        gewuenscht = [r for r in ziel["raeume"] if r in sichtbar]
        text = ", ".join(gewuenscht)
    elif art == "etage":
        etage = next((e for e in plan_etagen if e["id"] == ziel["etage"]), None)
        gewuenscht = [r for r in etage["raeume"] if r in sichtbar] if etage else []
        text = str(etage["name"]) if etage else "Etage"
    elif art == "belegt":
        da = belegung(liste, jetzt)
        gewuenscht = [r for r in je_raum if r and r in da]
        text = "Wo sich etwas bewegt"
    else:
        gewuenscht = [r for r in je_raum if r]
        text = "Alle Zimmer"
    boxen: list[str] = []
    raeume: list[str] = []
    uebersprungen: list[dict[str, str]] = []
    for raum in gewuenscht:
        if raum not in je_raum:
            uebersprungen.append({"raum": raum, "grund": "keine_box"})
            continue
        # Eine Box ruht, sobald eines ihrer Zimmer ruht: Sie spräche sonst in das andere hinein.
        wach = [
            g
            for g in je_raum[raum]
            if ruhe_uebergehen or not any(ruhe_gilt(ruhen.get(r), minute) for r in raeume_von(g))
        ]
        if not wach:
            uebersprungen.append({"raum": raum, "grund": "ruhe"})
            continue
        raeume.append(raum)
        for geraet in wach:
            if geraet["id"] not in boxen:
                boxen.append(str(geraet["id"]))
    if art == "alle" and "" in je_raum:
        # Lautsprecher ohne Zimmer gehören zu «Alle», aber zu keinem Zimmer - und ruht irgendwo
        # ein Zimmer, bleiben sie still: Der Hub weiss nicht, wo sie stehen (siehe ``irgendwo_ruhe``).
        # Der Eintrag nennt kein Zimmer: Wo Ruhezeit gilt, geht diese Person nichts an.
        if not ruhe_uebergehen and irgendwo_ruhe(ruhen, minute):
            uebersprungen.append({"raum": "", "grund": "ruhe"})
        else:
            for geraet in je_raum[""]:
                if geraet["id"] not in boxen:
                    boxen.append(str(geraet["id"]))
    if art == "belegt" and not gewuenscht:
        uebersprungen.append({"raum": "", "grund": "niemand"})
    # Der Verlauf nennt, wer wirklich dran war: «Alle Zimmer», wenn alle dran waren - sonst
    # die Zimmer, die es waren. «Wo sich etwas bewegt» sagt für sich nichts, wenn man es
    # später liest.
    if art == "belegt" and raeume:
        text = f"{text} ({', '.join(raeume)})"
    elif art in ("alle", "etage") and any(e["grund"] == "ruhe" for e in uebersprungen) and raeume:
        text = ", ".join(raeume)
    return {"boxen": boxen, "raeume": raeume, "uebersprungen": uebersprungen, "ziel_text": text}


# ── Text und Lautstärke ─────────────────────────────────────────────────────


def text_pruefen(roh: Any) -> str:
    """Den Satz aus der Anfrage prüfen (rein, testbar). Wirft ``ValueError`` mit einem Satz."""
    if not isinstance(roh, str):
        raise ValueError(SATZ_KEIN_TEXT)
    if not kodierbar(roh):
        raise ValueError(SATZ_UNLESBAR)
    text = " ".join(roh.split())
    if not text:
        raise ValueError(SATZ_KEIN_TEXT)
    if len(text) > MAX_TEXT:
        raise ValueError(SATZ_ZU_LANG)
    return text


def lautstaerke_pruefen(roh: Any, kind: bool = False) -> int:
    """Die Lautstärke aus der Anfrage (rein, testbar): nur die vier Stufen der App.

    Ohne Angabe 70. Ein Kind bekommt höchstens ``KIND_LAUTSTAERKE_MAX``. Wirft
    ``ValueError`` für alles, was keine der Stufen ist - auch ``True`` und ``70.5``."""
    if roh is None:
        wert = STANDARD_LAUTSTAERKE
    elif isinstance(roh, int) and not isinstance(roh, bool) and roh in LAUTSTAERKEN:
        wert = roh
    else:
        raise ValueError(SATZ_LAUTSTAERKE)
    return min(wert, KIND_LAUTSTAERKE_MAX) if kind else wert


def kind_lautstaerke(wert: int | None) -> int | None:
    """Die Lautstärke, die ein Kind höchstens bekommt (rein, testbar).

    Ohne Angabe bleibt es ohne Angabe (die Box nimmt ihre eigene Stufe, nicht lauter als
    ``STANDARD_LAUTSTAERKE``); sonst gilt der kleinere Wert. Für die alten Wege, die eine freie
    Zahl nehmen - im 3D-Weg deckelt ``lautstaerke_pruefen`` ohnehin."""
    if wert is None:
        return None
    return min(wert, KIND_LAUTSTAERKE_MAX)


def _schluessel(text: str) -> str:
    return " ".join(text.split()).casefold()


def saetze_bereinigen(roh: Any, hoechstens: int) -> list[str]:
    """Eine Liste von Sätzen: sauber, ohne Doppelte, gekürzt (rein, testbar)."""
    if not isinstance(roh, list):
        return []
    aus: list[str] = []
    gesehen: set[str] = set()
    for eintrag in roh:
        # Ein Satz, der sich nicht schreiben lässt, fällt weg - auch aus dem, was schon
        # in der Ablage steht (siehe ``kodierbar``).
        if not isinstance(eintrag, str) or not kodierbar(eintrag):
            continue
        satz = " ".join(eintrag.split())[:MAX_TEXT]
        if satz and _schluessel(satz) not in gesehen:
            gesehen.add(_schluessel(satz))
            aus.append(satz)
        if len(aus) >= hoechstens:
            break
    return aus


def saetze_fuer(prefs: Mapping[str, Any] | None, kind: bool) -> dict[str, Any]:
    """Die Sätze, die diese Person im Blatt sieht (rein, testbar).

    ``standard`` (der Startbestand), ``meine`` (die Liste der App, ``durchsage.texte`` -
    ohne Eintrag gilt der Startbestand) und ``raeume`` (Zimmer → eigene Sätze,
    ``durchsageRaeume``). Ein **Kind** bekommt nur ``standard``: Seine eigenen Listen
    kann es selbst schreiben - mit ihnen wäre «nur Sätze aus der Liste» kein Schutz."""
    if kind:
        return {"standard": list(STANDARDSAETZE), "meine": [], "raeume": {}}
    prefs = prefs or {}
    durchsage = prefs.get("durchsage")
    texte = durchsage.get("texte") if isinstance(durchsage, Mapping) else None
    meine = (
        saetze_bereinigen(texte, MAX_SAETZE_PERSOENLICH)
        if isinstance(texte, list)
        else list(STANDARDSAETZE)
    )
    raeume: dict[str, list[str]] = {}
    roh = prefs.get("durchsageRaeume")
    if isinstance(roh, Mapping):
        for raum, liste in roh.items():
            if isinstance(raum, str) and raum:
                bereinigt = saetze_bereinigen(liste, MAX_SAETZE_JE_RAUM)
                if bereinigt:
                    raeume[raum[:MAX_NAME]] = bereinigt
    return {"standard": list(STANDARDSAETZE), "meine": meine, "raeume": raeume}


def ist_fester_satz(text: str) -> bool:
    """Ist das einer der festen Sätze? (rein, testbar) Alles andere braucht die lokale Stimme.

    Nur der Startbestand zählt (``STANDARDSAETZE``), **nicht** die Sätze, die jemand selbst
    in die Liste schrieb: Wer ohne lokale Stimme keinen Freitext sagen kann, soll ihn nicht
    über «Eigene Sätze je Zimmer» doch an Google schicken können - der Text wäre derselbe,
    nur der Weg ein Umweg. Ein Satz, der schon einmal gesprochen wurde, liegt im Vorrat und
    braucht auch ohne Stimme nichts (das prüft die Route)."""
    gesucht = _schluessel(text)
    return any(_schluessel(satz) == gesucht for satz in STANDARDSAETZE)


def gesperrte_saetze(
    saetze: Mapping[str, Any], hat_stimme: bool, im_vorrat: Callable[[str], bool]
) -> list[str]:
    """Welche Sätze des Blatts der Hub gerade ablehnen würde (rein, testbar).

    Ohne lokale Stimme gehen nur die festen Sätze und, was schon einmal gesprochen wurde (der
    Vorrat); Zimmersätze und persönliche Sätze sind Freitext. Das Blatt graut sie aus und nennt
    den Grund, statt sie als gewöhnliche Knöpfe zu zeigen, die mit «keine Stimme» scheitern. Mit
    Stimme ist nichts gesperrt. Jeder Satz höchstens einmal."""
    if hat_stimme:
        return []
    gesperrt: list[str] = []
    gesehen: set[str] = set()
    listen: list[Any] = [saetze.get("meine")]
    raeume = saetze.get("raeume")
    if isinstance(raeume, Mapping):
        listen.extend(raeume.values())
    for liste in listen:
        for satz in liste if isinstance(liste, list) else []:
            schluessel = _schluessel(satz)
            if not schluessel or schluessel in gesehen:
                continue
            gesehen.add(schluessel)
            if not ist_fester_satz(satz) and not im_vorrat(satz):
                gesperrt.append(satz)
    return gesperrt


# ── Verlauf ─────────────────────────────────────────────────────────────────


def verlauf_aufraeumen(zeilen: Iterable[Any], jetzt: float) -> list[dict[str, Any]]:
    """Was vom Verlauf bleibt: nur lesbare Zeilen, nicht älter als sieben Tage (rein, testbar)."""
    grenze = jetzt - VERLAUF_TAGE * 86400.0
    gut: list[dict[str, Any]] = []
    for zeile in zeilen:
        if not isinstance(zeile, Mapping):
            continue
        wann = zeile.get("at")
        if not isinstance(zeile.get("user"), str) or isinstance(wann, bool) or not isinstance(wann, (int, float)):
            continue
        if wann < grenze or wann > jetzt + 86400.0:
            continue
        gut.append(
            {
                "user": zeile["user"],
                "ziel_text": str(zeile.get("ziel_text") or "")[:MAX_NAME * 3],
                "at": float(wann),
            }
        )
    return gut


def verlauf_anfuegen(
    zeilen: Iterable[Any], user: str, ziel_text: str, jetzt: float
) -> list[dict[str, Any]]:
    """Eine Zeile «gesendet an X um …» dazu (rein, testbar).

    **Ohne Text**: Die Zeile trägt nur Person, Ziel und Zeit. Je Person bleiben die
    letzten ``VERLAUF_ZEILEN``; die der anderen bleiben unberührt."""
    bestand = verlauf_aufraeumen(zeilen, jetzt)
    bestand.append({"user": user, "ziel_text": ziel_text[: MAX_NAME * 3], "at": float(jetzt)})
    eigene = [z for z in bestand if z["user"] == user]
    ueberzaehlig = len(eigene) - VERLAUF_ZEILEN
    if ueberzaehlig <= 0:
        return bestand
    weg = {id(z) for z in sorted(eigene, key=lambda z: z["at"])[:ueberzaehlig]}
    return [z for z in bestand if id(z) not in weg]


def verlauf_von(zeilen: Iterable[Any], user: str, jetzt: float) -> list[dict[str, Any]]:
    """Die eigenen Zeilen, neueste zuerst (rein, testbar). Die der anderen sieht niemand."""
    eigene = [z for z in verlauf_aufraeumen(zeilen, jetzt) if z["user"] == user]
    return [
        {"ziel_text": z["ziel_text"], "at": z["at"]}
        for z in sorted(eigene, key=lambda z: z["at"], reverse=True)
    ]


def verlauf_ohne(zeilen: Iterable[Any], user: str) -> list[Any]:
    """Der Verlauf ohne die Zeilen dieser Person (rein, testbar) - die der anderen bleiben."""
    return [z for z in zeilen if not (isinstance(z, Mapping) and z.get("user") == user)]


# ── Doppeltipp und Rate ─────────────────────────────────────────────────────


class Tippschutz:
    """Schützt vor dem Doppeltipp und vor einer Flut von Durchsagen (rein, mit ``jetzt`` von aussen).

    Zwei Regeln, beide je Konto: **derselbe Satz an dasselbe Ziel** innerhalb von
    ``DOPPELT_S`` ist ein Doppeltipp - und höchstens ``JE_MINUTE`` Durchsagen in der
    Minute, gleich welcher: Eine Regel nur gegen den gleichen Text liesse sich mit einem
    zweiten Wort umgehen. Beide Absagen sind Anwendungsfehler (409), nie 429: Die Brücke
    liest 429 hausweit als «gebremst»."""

    def __init__(self) -> None:
        self._zuletzt: dict[tuple[str, str], float] = {}
        self._zeiten: dict[str, list[float]] = {}

    def pruefen(self, user: str, schluessel: str, jetzt: float) -> str | None:
        """``None``, wenn die Durchsage durch darf - sonst der Satz, warum nicht. Merkt sie sich, wenn sie durch darf."""
        for geloescht in [k for k, t in self._zuletzt.items() if jetzt - t > DOPPELT_S or t > jetzt]:
            del self._zuletzt[geloescht]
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
        """Eine Durchsage zurücknehmen, die doch nicht hinausging (Ton oder Adresse scheiterten,
        keine Box erreicht).

        ``pruefen`` belegt den Platz, bevor der Ton entsteht - sonst liefen zwei Tipps kurz
        hintereinander beide in die Tonerzeugung. Ging danach nichts hinaus, darf derselbe Satz
        gleich noch einmal: Weder die drei Sekunden «Eben schon gesendet» noch einer der acht
        Plätze je Minute gehören einer Durchsage, die es nie gab."""
        if self._zuletzt.pop((user, schluessel), None) is not None:
            zeiten = self._zeiten.get(user)
            if zeiten:
                zeiten.pop()
