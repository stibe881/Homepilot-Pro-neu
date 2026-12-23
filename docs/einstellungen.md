# Was bleibt, wenn etwas neu startet

Die Frage dahinter ist einfach: *Muss ich nach einem Neustart oder einem
Update irgendetwas noch einmal einstellen?* Die kurze Antwort: nein –
ausser den drei Dingen weiter unten, die absichtlich am Gerät hängen.

Es gibt drei Orte, an denen etwas liegen kann, und nur einer davon ist
vergänglich.

| Ort | Was dort liegt | Überlebt Hub-Neustart | Überlebt App-Neustart | Überlebt Neuinstallation der App |
|---|---|---|---|---|
| **`homepilot-data.json`** neben der `config.yaml` | fast alles | ja | ja | ja |
| **`config.yaml`** | Integrationen, Zugangsdaten, Räume | ja | ja | ja |
| **Speicher der App** | drei Dinge, siehe unten | – | ja | **nein** |

Die Datendatei liegt auf dem Docker-Host in `./hub` und ist als
`/config` in den Container gereicht. Sie wird also weder vom
Neu-Ausrollen des Stacks noch von `rebuild-hub.sh` angefasst – beide
bauen ein neues Abbild, nicht einen neuen Ordner. Geschrieben wird über
eine temporäre Datei und `os.replace`: Ein Stromausfall mitten im
Speichern hinterlässt die alte Fassung, nie eine halbe.

## Auf dem Hub, für alle (`/api/houseprefs`)

Was das Haus prägt und darum überall gleich aussehen soll – auf dem
Wandpanel wie auf dem Telefon, bei Stefan wie bei Livia:

Kachel-Reihenfolge je Ansicht · ausgeblendete Geräte · ausgeblendete
Familien-Kacheln · gesperrte Geräte · in der Kopfzeile ungezählte Geräte ·
Face-ID-Hürde · Rückfrage vor dem Türöffnen · Widget-Knöpfe, die eigenen
Widget-Karten und ob das Widget Daten bekommt.

## Auf dem Hub, je Person (`/api/prefs`)

Was Gewohnheit ist und darum jedem selbst gehört:

eigene Favoriten und ihre Reihenfolge · die Reihenfolge der
Schnellaktionen ganz oben (Szenen und die zwei Storen-Knöpfe) · Kameras
nach Betrieb sortieren ·
Ansichten nach Tageszeit und meistbenutzte Räume zuerst (beide Schalter
stehen unter Einstellungen → Konto → «Kacheln»; sie standen bis Punkt 507
auf der Räume-Seite selbst) · Live-Karten auf dem Sperrbildschirm und welche
Arten davon · Durchsage-Box und die eigenen Sätze (`durchsage`) · **die eigenen
Sätze je Zimmer für die Durchsage im 3D-Haus** (`durchsageRaeume`, Punkt 788: höchstens
acht je Zimmer, je 200 Zeichen, persönlich - ein Kind hat keine) · **der gewählte
Anblick** (hell, dunkel, Pink, Mitternacht, Sand, Graphit, Neon …) · **Reihenfolge und
Ausgeblendetes der Playlists je Musikkarte** · **welche Box ein Rezept
vorliest** · **für wie viele Portionen ein Rezept gekocht wird** ·
Lesemarke der «Was ist neu»-Karte · **das 3D-Haus** (`haus3dAus`: ob die
Person den Reiter sehen will, Einstellungen → Konto → «Kacheln»; ab Werk
sichtbar) und die **Reihenfolge der Reiter** (`reiterOrder`) - beides gilt
auf allen ihren Geräten. Das Blatt «Reiter ordnen» zeigt nur, was am Gerät
zu sehen ist; die übrigen behalten beim Speichern ihre Stelle
(`lib/reiterordnung.ts`).

Die vier fett gedruckten lagen bis zuletzt im Speicher des Telefons und
waren nach jedem neuen Build weg. Sie werden beim ersten Öffnen einmalig
übernommen – wer sie eingestellt hat, findet sie wieder vor und merkt vom
Umzug nichts.

## Auf dem Hub, als eigene Datei

Das **Hintergrundbild der Startseite** (Punkt 800) und die **Zimmerfotos** liegen als Dateien neben
der Datendatei (`hintergrund/`, `raumbilder/`) - ein Foto in der Datendatei machte Schreiben und
Lesen bei jedem Start zäh. Sie überleben Neustart und Update wie die Datendatei selbst. Übersicht:
`docs/hintergrundbild.md`.

## Auf dem Hub, in eigenen Listen

Benutzer und ihre Rechte · Abläufe samt Lauf-Verlauf · Szenen ·
Ablauf-Vorlagen · Papierkorb und frühere Fassungen · Raumzuordnung, Namen,
Gruppen und zusammengefasste Leuchten · Alarmanlage samt PIN und
Sensor-Zuordnung · Wächter-Regeln und abbestellte Nachrichten je Person ·
die Türe der Waschküche (an ihr liest der Wächter ab, ob jemand die
volle Maschine gesehen hat) ·
angemeldete Telefone für Push · Gute-Nacht-Knopf · Nachtruhe, Dämpfen,
Musik-Favoriten, Wecker und Schlummer · Radiosender · Ortungszonen und
Läden · Meldungen je Person · Wartung · alle Familienlisten (Einkauf,
Aufgaben, Ämtli, Rezepte, Kontakte, Medikamente, Notfallblatt,
Wochenplan) samt eigenem Papierkorb · Zugriffsprotokoll ·
Einrichtungsprotokoll (wer hat was eingerichtet) · Geräte-Verlauf
(eigene Datei daneben).

## Absichtlich am Gerät

Sechs Dinge bleiben, wo sie sind – sie gehören zur Installation, nicht zur
Person:

- **App-Symbol.** Wer sich am Wandpanel anmeldet, soll damit nicht das
  Telefon umfärben.
- **Wandpanel-Modus** (Bildschirm an, Rückkehr zur Startseite) und die
  Anrede darauf.
- **Kindermodus.** Das Tablet im Kinderzimmer zeigt nur die Kinderseite
  des gewählten Kindes – welches, ist eine Eigenschaft genau dieses
  Geräts (`kindPanel`, unter dem Wandpanel-Schalter).
- **Grundriss-Ansicht.** Das Panel im Flur will den Wohnungsplan, das
  Telefon in der Tasche die Kacheln – und beide gehören derselben
  Person. Bild und Punkte selbst liegen auf dem Hub, für alle.
- **Mit dem 3D-Haus öffnen** (`hausStart`, Einstellungen → Konto →
  «Fest montiert», unter «Grundriss-Ansicht»). Das Wandtablet im Flur soll
  im Haus aufmachen und dorthin zurückkehren, das Telefon in der Tasche
  auf der Startseite. Es gibt den Schalter nur, wo das Haus in der App
  selbst steht (Browser-Fassung, vom Hub ausgeliefert); hat die Person das
  Haus ausgeblendet, bleibt das Panel auf der Startseite. Der Wandpanel-
  Modus speichert wie dieser Schalter sofort.
- **Wetterlage im 3D-Haus** (Punkt 785): Stufe (aus / sparsam / voll)
  und der Schalter «Blitze» stehen im Browser-Speicher der 3D-Seite unter
  `homepilot.haus3d.wetter` - je Gerät und **nicht** in `usePrefs`: Die
  Seite des Hauses ist NeonPlan plus unsere Brücke, nicht die App, und
  ein Wandtablet im Flur soll anderes zeigen als das Telefon (auf einem
  Wandgerät und auf einem geteilten Tablet ist der Regen von sich aus
  aus). Der Schlüssel steht in `SPEICHER_SCHLUESSEL` in
  `hub/homepilot/haus3d/buehne.js` - die Ausnahme von der Regel «nie in
  den Speicher der App», und die einzige Stelle, an der diese Dateien
  überhaupt in den Speicher schreiben dürfen.
- **Kamerablick im 3D-Haus** (Punkt 786): vier Schalter (Marker, Sichtfeld,
  «Zuletzt bewegt», Bilder) stehen im Browser-Speicher der 3D-Seite unter
  `homepilot.haus3d.kamera` - aus demselben Grund je Gerät wie bei der
  Wetterlage, und mit derselben Ausnahme in `SPEICHER_SCHLUESSEL`. Was nicht
  gewählt ist, bestimmt der Standard: überall an, auf einem **geteilten**
  Tablet (`user.shared`) alles aus, und die Wand ist dort **gesperrt**, bis
  jemand an diesem Gerät «Auf diesem Gerät einschalten» drückt (das setzt alle
  vier Schalter und bleibt gespeichert). Welche Kameras ein Konto sieht und ob
  es Bilder bekommt, entscheidet der Hub, nie dieser Schlüssel.
- **Bildschirmbild im 3D-Haus** (Punkt 787): ein einziger Schalter («Im Haus
  zeigen», `an: true/false`) steht im Browser-Speicher der 3D-Seite unter
  `homepilot.haus3d.bildschirme` - je Gerät, aus demselben Grund wie bei
  Wetterlage und Kamerablick, und mit derselben Ausnahme in
  `SPEICHER_SCHLUESSEL`. Ohne Wahl gilt der Standard: überall an, auf einem
  **geteilten** Tablet (`user.shared`) aus, bis jemand dort den Schalter
  drückt. Was ein Bildschirm zeigt (App, Kamera, Fühler-Regeln, aus), ist
  dagegen **keine** Einstellung des Geräts: Es liegt je Möbel im Haus beim Hub
  (`haus3d/bildschirme.json` neben der Datendatei, reist mit der Sicherung)
  und gilt für alle Geräte; ändern darf es nur, wer den Plan ändern darf.
- **Klang im 3D-Haus** (Punkt 789): ob Karten und Ringe im 3D-Bild erscheinen
  und wie die Ringe laufen (`aus`, `ruhig`, `bewegt`; ab Werk `ruhig`) steht im
  Browser-Speicher der 3D-Seite unter `homepilot.haus3d.klang` - je Gerät, aus
  demselben Grund wie bei den Nachbarn, und mit derselben Ausnahme in
  `SPEICHER_SCHLUESSEL`. «Bewegt» läuft nur, solange die Bühne in den letzten
  zehn Sekunden berührt wurde, und nie bei «Bewegung reduzieren». **Nie** im
  Speicher: ein Titel, ein Boxname. Der Hub speichert dazu nichts.
- **Durchsage im 3D-Haus** (Punkt 788): die Lautstärke (30, 50, 70 oder 90, ab
  Werk 70) und «Das Blatt bleibt nach dem Senden offen» stehen im
  Browser-Speicher der 3D-Seite unter `homepilot.haus3d.durchsage` - je Gerät,
  aus demselben Grund wie bei den Nachbarn, und mit derselben Ausnahme in
  `SPEICHER_SCHLUESSEL`. Auf einem Wandgerät gilt «bleibt offen» nicht: Das
  Blatt schliesst fünf Sekunden nach dem Senden. **Nie** im Speicher: ein Text
  (nicht einmal der, den man gerade tippt, wenn das Blatt zugeht). Was dagegen
  beim Hub liegt: die **Ruhezeit je Zimmer** und der **Schalter «Kinder dürfen
  Durchsagen machen»** (beides in `homepilot-data.json`, gelten für alle
  Geräte), der **Verlauf** (nur wohin und wann, nie der Text, sieben Tage,
  höchstens zehn Zeilen je Person) und die **eigenen Sätze je Zimmer**. Die
  eigenen Sätze gelten als Freitext: Ohne lokale Stimme (Piper) sagt der Hub sie
  nicht (nur die sechs festen Sätze gehen ohne), und ein Satz mit einem
  Zeichen, das sich nicht schreiben lässt, wird abgewiesen.
- **Ortung.** Die Erlaubnis dafür gibt das Betriebssystem je
  Installation; nach einer Neuinstallation muss man sie ohnehin neu
  erteilen.

Dazu die Lesemarken der Familien-Kacheln («was ist hier neu?»): Ein
zweites Telefon derselben Person darf ruhig eine eigene Antwort haben.
Verliert man sie, sieht einmal alles neu aus – mehr nicht.

## Was einen Hub-Neustart bewusst nicht überlebt

Ausgestellte Einmal-Links für die Türe: Nach einem Neustart gilt kein
einziger mehr, und das ist die sichere Richtung. Die Küchen-Timer
standen früher auch hier – bis auffiel, wann dieser Hub neu startet:
beim Update-Knopf, abends, wenn etwas im Ofen ist. Sie überleben den
Neustart jetzt (`core/timers.py`); ein währenddessen abgelaufener
meldet sich verspätet nach.

## Warum das jetzt zusammenpasst

Bis vor Kurzem ersetzte jedes Speichern den ganzen Bestand: Was die App
schickte, war danach der Stand. Das ging so lange gut, wie genau eine
Stelle schrieb. Inzwischen setzt der Anblick das Profil, die
Playlist-Reihenfolge die Musikkarte und die Vorlese-Box das Kochbuch –
und keine dieser Stellen kennt die Einstellungen der anderen.

Darum führt der Hub jetzt zusammen, statt zu ersetzen
(`core/einstellungen.py`): Genannt wird nur, was sich ändert; was nicht im
Zug steht, bleibt liegen. Das ist auch die Antwort auf zwei offene
Telefone – wer am einen den Anblick wechselt, löscht am anderen nicht die
Favoriten.

## Sicherung

`homepilot-data.json` wandert in die täglichen Sicherungen neben der Datei
(`backups/`) und, wenn eingerichtet, nach Supabase. Einmal im Monat legt
der Hub zusätzlich ein «Familienbuch» als HTML daneben – lesbar mit einem
Browser, für den Tag, an dem es den Hub nicht mehr gibt und trotzdem
jemand die Nummer der Kinderärztin sucht.
