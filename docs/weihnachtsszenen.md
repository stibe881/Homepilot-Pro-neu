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

- **Nichts davon wird zurückgenommen.** Weder der Ausgang noch der Rückweg einer
  Szene schalten den Ablauf wieder ein - darum lösen die Weihnachts-Szenen nur
  aus (`toggles: false`). Wieder ein: im Editor eine Szene mit
  `automation_enable` anlegen, oder den Ablauf in der App einschalten.
- **Im Szeneneditor** gibt es für den Schritt noch keine Eingabe. Die
  Weihnachts-Szenen lassen sich dort öffnen und speichern, ohne dass er
  verloren geht (`durchgereicht` in `app/src/lib/szenen.ts`), aber nicht
  bearbeiten.
- **Playlist:** `play_playlist` nimmt zusätzlich `uri`, `repeat` (`off`, `all`,
  `one`) und `volume` (0-100, nach dem Start, über Cast bei Gruppen). Alles
  Ungesetzte bleibt, wie es ist.

## Noch nicht am Gerät geprüft

Ob die Playlist in der Gruppe «Wohnung» sofort und in der richtigen Lautstärke
anläuft - die Box schläft evtl. beim ersten Mal, deshalb wartet der Hub vor
dem Regler drei Sekunden (`LAUTSTAERKE_PAUSE`). Ob Twinkly den Baum auf
«ein» wirklich einschaltet, steht in `integrations/twinkly.py`.
