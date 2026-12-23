"""Wohin ein Tipp auf eine Nachricht führt.

Die App wusste das lange für vier Fälle: Kamera, Batterie, Klingel,
Alarm. Alle anderen fünfundzwanzig Meldungen öffneten sie auf der
Startseite - «Milch steht auf der Einkaufsliste» genauso wie «Wasser im
Keller». Man tippt, weil man etwas tun will, und landet dort, wo man
ohnehin gelandet wäre.

Die Regel dafür gehört hierher und nicht in die App: Hier weiss man, was
für eine Meldung das ist. Die App muss nur wissen, wie man zu einem Raum
kommt (lib/pushziel.ts).

Die Schreibweise ist absichtlich schlicht - ``art`` oder ``art:wert``,
eine Zeichenkette, die durch JSON und durch die Push-Dienste geht, ohne
unterwegs etwas zu verlieren.
"""

from __future__ import annotations

## Je Kategorie der Ort, an dem man etwas tun kann.
#
# Nicht «wo steht davon etwas», sondern «wo tut man etwas»: Der
# Wasseralarm gehört nicht in eine Liste vergangener Meldungen, sondern
# in den Raum, in dem der Melder hängt.
ZIELE: dict[str, str] = {
    # Sicherheit: die Anlage selbst, dort steht auch der Verlauf.
    "alarm": "bereich:alarm",
    "alarm_arming": "bereich:alarm",
    # Betrieb: Integrationen und Platte stehen im System-Bereich.
    "outage": "bereich:system",
    # Dieselbe Seite wie beim Ausfall: Dort steht, welche Anbindung wie
    # läuft - und eine flatternde ist der Ausfall von morgen.
    "flattern": "bereich:system",
    "disk": "bereich:system",
    # Unter System stehen die Sicherungen - dort spielt man eine andere
    # zurück, wenn die geladene nicht die richtige war (Punkt 589).
    "data_rescue": "bereich:system",
    # Was mit einem Gerät nicht stimmt, steht auf einem Blatt zusammen -
    # samt Quittieren.
    "device_down": "sorgen",
    "maintenance": "sorgen",
    "battery": "batterien",
    # Wetter und Haushalt: die Startseite trägt die Karten dazu.
    "frost": "start",
    "rain": "start",
    # Die Storen wohnen auf der Startseite - dort sieht man, was der
    # Wächter gefahren hat bzw. was man senken soll.
    "storm_covers": "start",
    "heat_covers": "start",
    "plants": "start",
    "appliance": "start",
    # Ofen parat: Es gibt nichts zu tippen, also dorthin, wo man ohnehin
    # hinwill. Der Losfahr-Wecker dagegen öffnet den Termin.
    "oven": "start",
    # Fällt die Gerätekennung einmal weg, landet man wenigstens dort,
    # wo die Grillkachel steht - mit ihr führt der Tipp direkt hin
    # (AM_GERAET).
    "grill": "start",
    "departure": "familie:kalender",
    "vacuum": "start",
    "morning": "start",
    # Derselbe Bereich wie Ausfall und Speicherplatz: Der Wochenbericht
    # ist eine Zahl über den Hub selbst, kein Anlass irgendwo im Haus.
    "weekly_report": "bereich:system",
    "test": "start",
    "open": "offen",
    "leak": "sorgen",
    # Rauch: die Brandmeldeanlage selbst - dort steht Quittieren und
    # Stummschalten, und die Liste der Melder mit dem, der anschlägt.
    "smoke": "bereich:brand",
    # Wer aufgeschlossen hat (Punkt 616): zur Türe selbst - dort steht
    # es an der Kachel, und dort kann man wieder abschliessen.
    "door": "start",
    "doorbell": "klingel",
    # Ohne Kamera bleibt nur die Startseite - der Normalfall steht in
    # AN_DER_KAMERA: Man will sehen und hören, was im Zimmer los ist.
    "baby_cry": "start",
    # Das Paket sieht man auf der Kamera, die es erkannt hat (AN_DER_KAMERA);
    # ohne Kamera bleibt die Startseite.
    "package": "start",
    "timer": "timer",
    # Familie: je Meldung ihre Kachel.
    "tasks": "familie:tasks",
    "shopping": "familie:shopping",
    "calendar": "familie:kalender",
    "medication": "familie:medications",
    "birthday": "familie:kalender",
    "weekahead": "familie:woche",
    # Die Packliste steht auf der Kinderseite - erreichbar über das
    # Mitglieder-Raster, in dem die Kinder wohnen.
    "packlist": "familie:members",
    # Ein Gutschein, der verfällt, wird in seiner Kachel eingelöst oder
    # verlängert - dort steht die Nummer, die man dafür braucht.
    "vouchers": "familie:vouchers",
    # Ein ablaufendes Dokument (Punkt 623) wird in seiner Kachel
    # erneuert - dort steht «Erneuert» und der Verlauf.
    "documents": "familie:documents",
    # Konsolenzeit (Punkt 748): die Kinderseite, wo Rest, Plan und die
    # Knöpfe «Geben» und «Sperren» stehen.
    "konsolenzeit": "familie:members",
    # Die selbst gestellte Erinnerung (Punkt 603): dorthin, wo man sie
    # bestätigt oder weiterstellt.
    "reminder": "familie:reminders",
    # Wer wo ist, steht unter «Familie und Freunde».
    "presence": "bereich:personen",
    # Eine neue Anmeldung (Punkt 626): Dort, wo die eigenen Geräte
    # stehen und sich das fremde beenden lässt - auf der Konto-Seite.
    # Die Meldung an die Besitzer über ein Gast- oder Kinderkonto trägt
    # ihr Ziel selbst (bereich:users), dort steht die Geräteliste der
    # anderen (Punkt 625).
    "login": "bereich:account",
    # Bewegung sieht man auf der Kamera - welche, sagt die Nachricht
    # selbst (data.camera).
    "camera_motion": "start",
}

## Meldungen, bei denen das Gerät selbst der beste Ort ist.
#
# Ein offenes Fenster ist im Raum zu schliessen, nicht in einer Liste;
# ein Wassermelder schickt einen dorthin, wo man den Hahn zudreht. Bei
# den anderen (Batterie, ausgefallenes Gerät) ist der Sammelplatz
# besser: Dort steht der Knopf zum Quittieren.
AM_GERAET = frozenset({"open", "leak", "appliance", "vacuum", "grill", "door"})

## Meldungen, bei denen das Kamerabild der beste Ort ist.
#
# «Ein Baby weint» beantwortet man mit einem Blick ins Zimmer, nicht mit
# einem Sprung in einen Raum voller Kacheln: Der Tipp öffnet die Kamera
# im Vollbild, mit Ton und Live-Bild.
AN_DER_KAMERA = frozenset({"baby_cry", "package"})


def route(ort: str | None) -> str | None:
    """Das Ziel «Route dorthin» (rein, testbar) - Punkt 586 der Werkbank.

    Der Losfahr-Wecker kennt die Adresse; sein Tipp führte trotzdem nur
    in den Kalender. Mit ``route:<Adresse>`` öffnet die App die
    Karten-App mit dem Ziel (lib/pushziel.ts). Die Adresse reist in
    derselben Zeichenkette mit - ein zweites Feld ginge bei einer App,
    die es nicht kennt, still verloren; ein unbekanntes Ziel fällt dort
    sauber auf «App öffnen» zurück. Ohne Ort gibt es kein Routenziel.
    """
    sauber = str(ort or "").strip()
    return f"route:{sauber}" if sauber else None


def ziel_fuer(category: str | None, entity_id: str | None = None) -> str | None:
    """Das Ziel zu einer Kategorie (rein, testbar).

    ``None`` heisst: kein besonderer Ort - dann öffnet die App sich
    einfach, wie bisher. Das gilt auch für Meldungen aus Abläufen: Dort
    entscheidet der Ablauf selbst, wohin es geht.
    """
    if not category:
        return None
    if entity_id and category in AM_GERAET:
        return f"geraet:{entity_id}"
    if entity_id and category in AN_DER_KAMERA:
        return f"kamera:{entity_id}"
    return ZIELE.get(category)


## Höchstens so viele Knöpfe unter einer Nachricht.
#
# Mehr liest dort niemand - und was schalten kann, soll nicht zu einer
# Fernbedienung in der Mitteilung anwachsen.
HOECHSTENS_KNOEPFE = 3


def knoepfe_pruefen(roh: object) -> list[dict[str, str]]:
    """Die Knöpfe eines Ablaufs sauber machen (rein, testbar).

    Ein Ablauf darf seiner Nachricht Handgriffe mitgeben: «Waschmaschine
    fertig» und der Trockner soll laufen. Was hier ankommt, hat jemand in
    der App eingetragen oder von Hand in die config.yaml geschrieben -
    also wird geprüft, was durchgeht: ein Etikett, und entweder eine
    Szene oder ein Gerät samt Befehl.

    Ausgeführt wird nichts davon hier: Die Knöpfe reisen zur App und
    werden erst dort gedrückt, hinter der Anmeldung. Ein Knopf am
    Sperrbildschirm, der schaltet, wäre etwas anderes.
    """
    if not isinstance(roh, list):
        return []
    knoepfe: list[dict[str, str]] = []
    for eintrag in roh:
        if not isinstance(eintrag, dict):
            continue
        label = str(eintrag.get("label") or "").strip()
        if not label:
            continue
        scene = str(eintrag.get("scene") or "").strip()
        entity = str(eintrag.get("entity") or "").strip()
        command = str(eintrag.get("command") or "").strip()
        if scene:
            knoepfe.append({"label": label, "scene": scene})
        elif entity and command:
            knoepfe.append({"label": label, "entity": entity, "command": command})
        if len(knoepfe) >= HOECHSTENS_KNOEPFE:
            break
    return knoepfe
