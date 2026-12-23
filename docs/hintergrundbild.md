# Hintergrundbild der Startseite (Punkt 800)

Ein Foto hinter den Kacheln der Startseite, für alle im Haus dasselbe. Gewählt wird es in der App
unter Einstellungen → Konto → «Erscheinungsbild» → «Hintergrundbild».

## Wo es liegt

- **Beim Hub**, als Datei: `hintergrund/startseite.(jpg|png|webp)` neben der Datendatei - wie die
  Zimmerfotos (`raumbilder/`), aber in einem **eigenen** Ordner: `raumbilder.aufraeumen` wirft alles
  weg, was zu keinem Zimmer gehört. Nie in der `homepilot-data.json` (Base64 darin machte das
  Schreiben und Lesen bei jedem Start zäh) und **nie im Repository** - es ist öffentlich, und das Foto
  gehört dem, der es wählt.
- Hub: `core/hintergrundbild.py` (Ablage, rein lesend: `ordner`, `pfad`, `stand`, `medientyp`),
  `api/routes/hintergrund.py` (`GET /api/hintergrund` → `{stand}`, `GET /api/hintergrund/image`,
  `PUT` mit `{image: data-URI}`, `DELETE`). Setzen und Entfernen verlangt `edit_devices` (wie das
  Foto eines Zimmers), ansehen darf jeder Angemeldete. Formate, Grösse (2 MB) und Fehlertexte
  stammen aus `core/raumbilder.py` (`entpacke`) - ein zweites Regelwerk wäre eine zweite Fehlerquelle.

## Wie es auf die Startseite kommt

- `components/HintergrundBild.tsx`: das Foto füllt den Grund, darüber liegt der Farbverlauf des
  Designs **halb durchsichtig**. Nur hinter dem Reiter «Start» (`zeigtHintergrund` in
  `lib/hintergrundbild.ts`); die anderen Reiter tragen Listen und Formulare, deren Schrift ohne
  Kacheldämpfung direkt auf dem Grund steht. Die Schicht fängt keinen Tipp ab (`pointerEvents`).
- **Wie stark abgedunkelt wird, ist gerechnet, nicht geraten** (`schleierDeckkraft`): die kleinste
  Deckkraft, bei der Schrift auf den Kacheln vor einem ganz weissen **und** einem ganz schwarzen
  Foto lesbar bleibt (4.5 für Fliesstext, 3 für Nebentext), über alle Stufen des Verlaufs. Heute:
  hell, sand, graphit, neon 0.5 · pink 0.75 · mitternacht 0.85 · dunkel 0.9. Ein neues Design braucht
  keinen Eintrag - `lib/hintergrundbild.test.ts` rechnet es mit.
- Auswahl: `components/Hintergrundwahl.tsx` (Galerie, verkleinert auf 1600 Punkte Breite per
  `expo-image-manipulator` zur Laufzeit; ohne das Modul geht das Original hinaus). Kein Zuschnitt:
  `cover` schneidet je Gerät passend zu. Die Karte erscheint nur für wen `edit_devices` hat
  (`darfAnpassen`), und nicht in der Ersteinrichtung.
- Die Adresse trägt den Zeitstempel des Bildes (`?v=`): Der Hub lässt es ein Jahr zwischenspeichern,
  ein neues Foto ist eine neue Adresse. Der Token steht in der Adresse, weil ein Bild-Element keinen
  Kopf mitschickt (wie bei den Zimmerfotos).

## Grenzen

- **Am Gerät nichts geprüft.** Gemessen ist der Kontrast der Palette, nicht der Eindruck: ob eine
  Wolke hinter einer Kachel gut aussieht, sagt nur das iPad.
- Ein Bild für alle - kein eigenes je Person oder Gerät.
- Im Kindermodus und auf dem Wandpanel gilt es nur, wo die normale Startseite steht.
- Natives Modul kam nicht dazu (`expo-image-picker`, `expo-image-manipulator` waren da): die
  `runtimeVersion` bleibt bei "8", das Bild kommt per OTA.
