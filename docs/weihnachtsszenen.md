# Weihnachten und Bescherung

Zwei Knöpfe auf der Startseite (Punkt 798). Der Hub legt sie beim Start
**einmal** an, sobald es das Gerät «Weihnachtsbaum» gibt - danach sind es
gewöhnliche Szenen, die man im Szeneneditor ändern oder löschen kann. Wer sie
löscht, bekommt sie nicht wieder.

| Szene | Was sie tut |
| --- | --- |
| **Weihnachten** | Weihnachtsbaum an · Ablauf «Licht Eingang» aus · das Licht im Eingang aus · die Playlist in der Lautsprechergruppe «Wohnung», gemischt, in Wiederholung, auf 20 % |
| **Bescherung** | alle Lichter aus, auch Eingang und Gang (nur nicht der Baum) · Weihnachtsbaum an · Abläufe «Licht Gang» und «Licht Eingang» aus |

## Woran es hängt

- **Der Baum** ist die Twinkly-Anbindung, in der `config.yaml`
  `- integration: twinkly` mit `name: Weihnachtsbaum` (Vorlage in
  `config.example.yaml`). Ohne ihn legt der Hub nichts an und versucht es beim
  nächsten Start wieder. Zwei Geräte mit diesem Namen zählen als keines.
- **Die Abläufe** werden am Namen gesucht («Licht Eingang», «Licht Gang»,
  Gross-/Kleinschreibung egal). In die Szene kommt ihre **Kennung** - eine
  Umbenennung entwertet sie nicht. Fehlt einer, entsteht die Szene ohne den
  Schritt, und das Hub-Protokoll sagt es («Weihnachts-Szenen ohne: …»).
- **Die Lichter** sind alle Lichter, die sich ausschalten lassen, **samt
  Gruppen** (Eingang und Gang sind meist Gruppen). Das Licht im Eingang ist, was
  im Zimmer «Eingang» steht oder «Eingang» im Namen trägt; findet der Hub keines,
  steht es im Protokoll.
- **Die Musik** braucht die Spotify-Anbindung und eine Box oder Gruppe, die
  Spotify als Gerät kennt (Google-Home-Gruppe «Wohnung»). Die Playlist steht
  als Kennung in `core/weihnachtsszenen.py` (`PLAYLIST_URI`).

## Der neue Szenenschritt «Ablauf ein/aus»

Eine Szene kann einen **Ablauf** schalten, nicht nur Geräte
(`automation_enable`, `automation_disable`; in `entity_id` steht Name oder
Kennung des Ablaufs, Ausführung in `AutomationEngine.ablauf_stellen`). Wie
beim Schritt «Ablauf» in einem Ablauf wird der Zustand gespeichert; Abläufe aus
der `config.yaml` gehören der Datei und sind nur zur Laufzeit aus.

- **Der Ausgang und der «Alles ausschalten»-Weg** schalten einen Ablauf nicht
  zurück - die Weihnachts-Szenen brauchen sie nicht: Sie nehmen den **Stand von
  vorhin** zurück (nächster Abschnitt).
- **Im Szeneneditor** gibt es für den Schritt noch keine Eingabe. Die
  Weihnachts-Szenen lassen sich dort öffnen und speichern, ohne dass er
  verloren geht (`durchgereicht` in `app/src/lib/szenen.ts`), aber nicht
  bearbeiten.
- **Playlist:** `play_playlist` nimmt zusätzlich `uri`, `repeat` (`off`, `all`,
  `one`) und `volume` (0-100, nach dem Start, über Cast bei Gruppen). Alles
  Ungesetzte bleibt, wie es ist.

## Aktiv bleiben und zurücknehmen (Punkt 799)

Beide Szenen leuchten, solange das Haus so steht, wie sie es hinterlassen
haben (Baum an, die Abläufe aus, die Lichter aus, die Musik läuft). Ein
zweiter Druck stellt zurück, **was sie geändert haben** - und nur das:

- **Lichter und Baum:** wie vorher. Was schon aus war, geht nicht an; war der
  Baum schon an, bleibt er an.
- **Abläufe:** war «Licht Gang» vorher an, geht er wieder an. War er schon aus,
  bleibt er aus - sonst ginge etwas an, das vor der Szene schon ruhte.
- **Musik:** lief vorher nichts (oder nur ein einzelner Titel), hält der Hub die
  Weihnachtsmusik an. Lief eine andere Playlist, startet er **sie** wieder -
  von vorn, mitten im Titel kann er es nicht. Mischen und Wiederholen stellt er
  dabei auf den alten Wert; hielt er nur an, bleiben Mischen und Wiederholen,
  wie die Szene sie setzte.
- **Lautstärke:** die Box «Wohnung» kommt auf den Wert von vorhin zurück. Das
  klappt, wenn die Box im Hub **genauso heisst** wie in der Szene; Spotify und
  Cast nennen Geräte manchmal verschieden - dann bleibt sie auf 20 %.
- **Von Hand eingegriffen** (jemand schaltet einen Ablauf oder ein Licht um,
  pausiert die Musik): Die Szene gilt als verlassen, der Knopf leuchtet nicht
  mehr, und der nächste Druck löst sie neu aus.
- **Gemerkt wird auf der Platte** und überlebt einen Neustart. Abläufe aus der
  `config.yaml` kommen nach einem Neustart aber ein - dann gilt die Szene als
  verlassen.
- **Szenen, die der Hub vor Punkt 799 angelegt hat,** standen auf «löst nur
  aus». Beim ersten Start danach holt er das einmal nach (`nachruesten`, Vermerk
  `weihnachtsszenen-rueckweg`): Er nimmt nur dieses eine Feld weg. Wer die Szene
  danach wieder auf «löst nur aus» stellt, behält das.

## Noch nicht am Gerät geprüft

Ob die Playlist in der Gruppe «Wohnung» sofort und in der richtigen Lautstärke
anläuft - die Box schläft evtl. beim ersten Mal, deshalb wartet der Hub vor
dem Regler drei Sekunden (`LAUTSTAERKE_PAUSE`). Ob Twinkly den Baum auf
«ein» wirklich einschaltet, steht in `integrations/twinkly.py`.

## Wann ein zweiter Druck zurücknimmt (Punkt 802)

Der zweite Druck nimmt zurück, solange die Szene «gilt»: Baum, Lichter und Abläufe stehen noch so,
wie sie sie hinterlassen hat. **Musik und Lautstärke zählen dabei nicht** - wer in der Bescherung die
Musik anhält oder lauter dreht, hat die Szene nicht verlassen (`massgebend` in
`core/szenenrueckweg.py`). Löst ein Druck trotz gespeichertem Rückweg neu aus, nennt das Protokoll den
Schritt, der nicht mehr stimmt:

```bash
docker logs --since 5m homepilot-hub 2>&1 | grep "löst neu aus"
```

## Aktiv, aber nichts zum Zurücknehmen (Punkt 803)

«Vorhin» ist der Stand vor dem **ersten** Druck: Löst eine laufende Szene noch einmal aus, bleibt ihr
Rückweg stehen. Ging er trotzdem verloren, nimmt der zweite Druck zurück, was sich eindeutig
zurücknehmen lässt (Baum aus, Abläufe wieder ein, Musik an), statt die Szene neu zu starten
(`ausgang_ohne_rueckweg`). Die Lichter bleiben dann, wie sie sind.

## Ruhende Abläufe (Punkt 806)

«Weihnachten» und «Bescherung» schalten die Abläufe «Licht Eingang» und «Licht Gang» aus, damit das Haus
dunkel bleibt. Der Hub hält sie nur, solange die Szene gilt: Steht der Raum **zehn Minuten am Stück** nicht
mehr so (jemand hat ein Licht angemacht), springen die Abläufe auf ihren Stand von vorhin zurück. Die Lichter
fasst er dabei nicht an. Ein Ablauf, der schon vor der Szene aus war, bleibt aus.

Wer den Verdacht hat, ein Ablauf sei hängen geblieben: `docker exec homepilot-hub python -m homepilot.szenencheck`
nennt ihn in einem eigenen Abschnitt.
