# Hue Sync Box

Das Lichtspiel zum Fernsehbild: Die Box hängt zwischen den HDMI-Geräten
und dem Fernseher (oder Beamer) und färbt die Hue-Lampen nach dem Bild.
HomePilot führt beliebig viele davon - seit Punkt 751 der Werkbank, als
eine zweite ins Büro kam.

## Hinzufügen

In der config.yaml genügt eine Zeile, `- integration: hue_sync`. Danach
in der App: Einstellungen → Verbindungen → «Hue Sync Box» - Adresse und
Name eintragen, «Koppeln», den Knopf an der Box drei Sekunden halten.
Der Zugang liegt in `hue-sync-token.json` neben der Datendatei, die
Kachel ist ohne Neustart da. Ihr Zimmer bekommt sie unter Geräte →
«Noch einzurichten» oder mit langem Druck → «In anderen Raum»; beide
Stellen nehmen auch ein Zimmer, das es noch nicht gibt.

Was die Box selbst braucht, richtet man in der **Hue-Sync-App** ein,
nicht hier: die Verbindung zur Hue Bridge und den Entertainment-Bereich,
in dem sie spielt.

## Bedienen

- **Ein/Aus-Knopf der Kachel:** das Lichtspiel.
- **«Eingang und Modus»** (Knopf auf der Kachel, oder ein Tipp darauf):
  die vier HDMI-Eingänge mit den Namen aus der Hue-Sync-App, Modus
  (Video, Musik, Spiel), Helligkeit, Stärke.
- **Szenen und Abläufe:** «ein» nimmt Eingang und Modus als Beilage mit;
  daneben «nur Eingang» und «nur Modus».
- **Ruhezustand (Punkt 797):** Der Befehl `standby` legt die Box selbst
  schlafen (`mode: powersave`), `turn_off` beendet nur das Lichtspiel -
  die Box bleibt dann in der Durchleitung an und leuchtet. Das Ende einer
  Szene (`docs/szenen-ausgang.md`) nimmt `standby`; die Kachel behält ihr
  «Lichtspiel aus», denn dabei soll der Fernseher weiterlaufen. Aus dem
  Ruhezustand schickt «ein» den zuletzt gespielten Modus ausdrücklich mit.
  An einer echten Box nicht geprüft: ob sie `powersave` und das Aufwecken
  so annimmt - sie meldet sonst «400», und das Protokoll nennt den Körper.

## Feierabend: wenn kein Bild mehr kommt

Gemeldet am 5. Dezember: «Wenn ich die PlayStation in Standby mache oder
den Beamer, schalten sich die Hue-Lichter nicht aus.»

Die Box meldet je Eingang und für den Ausgang, ob ein Bild fliesst
(`hdmi.<eingang>.status`, `hdmi.output.status`: `linked` oder nicht). Der
Hub liest das bei jeder Abfrage (alle 30 Sekunden) und führt es im
Zustand als `signal` und `display`. Lief das Lichtspiel **mit** Bild und
fehlt das Bild danach zwei Abfragen lang, macht er Feierabend - je Box
wählbar im Blatt der Kachel, «Wenn kein Bild mehr kommt»:

- **Nichts tun.**
- **Lichtspiel beenden** (die Vorgabe).
- **Beenden und Lampen aus:** zusätzlich gehen die Hue-Lampen im Zimmer
  der Kachel aus, die gerade an sind. Nur Hue, nur dieses Zimmer.

Nur ein beobachteter Wechsel zählt: Eine Box, die nie `linked` meldet,
löst nie etwas aus, und wer das Lichtspiel startet, bevor die Konsole an
ist, wird nicht gleich wieder abgeschaltet. Regeln: `ohne_bild`,
`auto_aus_lesen`, `_feierabend` in `integrations/hue_sync.py`; die Wahl
liegt in `hub.data` unter `hue_sync_auto_aus`.

**Nicht an einer echten Box geprüft:** ob sie `linked`/`plugged` so
meldet, wie die Schnittstellenbeschreibung es sagt. Was sie wirklich
meldet, zeigt `synccheck --roh`.

## Wenn sie einen Befehl ablehnt

Die Meldung nennt, was die Box geantwortet hat und was gesendet wurde.
Den Zustand dahinter zeigt `docker exec homepilot-hub python -m
homepilot.synccheck` (oder die App unter Prüfwerkzeuge): wie die Box zur
Bridge steht, in welchem Bereich sie spielt, Modus und Eingänge.

## Zwei Boxen, eine Bridge

Eine Hue Bridge führt nur ein Lichtspiel aufs Mal. Gemeldet am
5. Dezember, von der echten Box im Büro: «Die Sync Box hat den Befehl
abgelehnt (400: 16 Invalid State). Die Hue Bridge ist belegt.» Die Box
meldet das als `connectionState: busy` - schon bevor jemand drückt. Der
Hub führt beide Boxen und sieht nach, welche es ist (`belegt_von`,
`_halter` in `integrations/hue_sync.py`; im Zustand `busy_by`):

- **Die Kachel** sagt «Bridge belegt», das **Blatt** nennt die Box, die
  gerade spielt, und bietet «Dort beenden, hier spielen» an (Befehl
  `take_over`; `syncBelegt` in `lib/syncbox.ts`).
- **Läuft das andere Lichtspiel ohne Bild** (Fernseher aus, Konsole im
  Standby), räumt der Hub es beim «Ein» von selbst weg und startet hier.
  Bekommt die andere Box ein Bild, bleibt sie - dort schaut jemand, und
  das entscheidet ein Mensch.
- **Spielt keine Box des Hubs**, hält etwas anderes die Bridge besetzt:
  ein Entertainment-Bereich in der Hue-App, ein Fernseher, Hue Sync am
  Computer. Das sagt der Satz dann, und einen Knopf gibt es nicht.

Zwei Lichtspiele gleichzeitig gehen nur mit zwei Bridges - je Box
eine. Der Hub führt beide (Punkt 771): in der config.yaml zwei Einträge
`- integration: hue` untereinander, jeder mit `host` und `app_key`. So
zieht ein Zimmer um:

1. Die neue Bridge ans Netz, in der Hue-App hinzufügen.
2. Die Lampen des Zimmers aus der alten Bridge entfernen und an der
   neuen anlernen; dort den Entertainment-Bereich anlegen.
3. Die Sync Box des Zimmers in der Hue-Sync-App mit der neuen Bridge
   verbinden.
4. Für die neue Bridge einen Schlüssel holen (`config.example.yaml`),
   den zweiten Eintrag schreiben, Hub neu starten.
5. Die Lampen stehen danach als **neue** Geräte da (die Bridge vergibt
   neue Kennungen): unter Geräte → «Noch einzurichten» ins Zimmer
   holen, in Szenen und Abläufen die alten ersetzen, die alten löschen.

Ob beide Boxen an derselben Bridge hängen, liest der Hub aus
`bridgeUniqueId`; fehlt die Angabe, nimmt er dieselbe an.

## Was gebaut ist, und woraus es entstand

- **Gebaut - Hub:** `integrations/hue_sync.py` führt in einer Instanz
  beliebig viele Boxen. Ein zweiter Eintrag in der config.yaml hätte
  zwar eine zweite Kachel angelegt, aber die Befehle beider an dieselbe
  Box geschickt (der Hub führt je Integration eine Instanz). Neue
  Befehle: `select_input`, `set_mode`, `set_brightness`,
  `set_intensity`; der Zustand nennt die vier Eingänge mit Namen.
  Koppeln per Knopf an der Box über `api/routes/huesync.py` - der Zugang
  liegt in `hue-sync-token.json`, die Kachel ist ohne Neustart da.
- **Gebaut - App:** Abschnitt «Hue Sync Box» unter Verbindungen
  (`components/SyncBoxKopplung.tsx`), das Bedienblatt an der Kachel
  (`components/Syncblatt.tsx` - zuerst nur hinter dem langen Druck, siehe unten).
- **Gebaut - Abläufe und Szenen:** «ein» nimmt Eingang und Modus als
  Beilage mit, in einer einzigen Anfrage an die Box (`befehl_koerper` im
  Hub, `syncDaten` in `app/src/lib/syncbox.ts`) - eine Szene hat je
  Gerät eine Aktion, und «Kino» will starten, umstellen und den Modus
  setzen. Daneben «nur Eingang» und «nur Modus», für das Umstecken ohne
  Lichtspiel. Der Editor fragt in zwei Reihen (`szenen-editor.tsx`), der
  Satz eines Ablaufs nennt den Eingang beim Namen (`ablaufsatz.ts`), und
  die Kachel schreibt unter «An» Modus und Eingang (`syncNotiz`).
- **Gebaut - nach dem ersten Koppeln im Haus:** Die Frage danach war
  «wie kann ich sie nun im Büro anzeigen?». Die Raumauswahl bot nur
  Zimmer an, in denen schon ein Gerät steht; das erste Gerät in einem
  neuen Zimmer fand seines darum nie. Beide Stellen haben jetzt ein Feld
  «Neues Zimmer» (`components/Einrichtungshilfe.tsx`, `RoomPicker` in
  `components/entity/anpassen.tsx`, Regel in `lib/einrichten.ts`). Und
  zwei `- integration: hue_sync`-Einträge in der config.yaml - je Box
  einer, wie man es von selbst schreibt - verwaisen keine Kachel mehr:
  Jede Instanz liest alle Einträge, die zuletzt geladene führt alle
  Boxen (`alle_eintraege` in `integrations/hue_sync.py`).
- **Die erste echte Box sagte Nein:** «Die Sync Box hat den Befehl nicht
  angenommen: 400, Bad Request» - mehr stand nicht da, weder was die Box
  selbst dazu meldet noch was ihr geschickt wurde. Gebaut: Die Absage
  nennt jetzt die Antwort der Box (Nummer und Wort) und die Anfrage; nach
  einem 400 versucht der Hub die anderen Schreibweisen der Schnittstelle
  (Werte einzeln, ausdrücklicher Modus statt blossem Starten, Stärke als
  eigener Wert - `ersatz_koerper`); der Zustand trägt, wie die Box zur
  Hue Bridge steht und in welchem Entertainment-Bereich sie spielt, und
  daraus kommt ein Rat (`hinweis`: eine Bridge führt nur ein Lichtspiel
  aufs Mal - mit zwei Boxen der naheliegende Grund). Dasselbe steht unter
  Verbindungen bei der Box und im neuen Prüfwerkzeug `homepilot.synccheck`
  (auch in der App unter Prüfwerkzeuge).
- **«Ich habe es nun so, aber kann nichts umschalten»:** Die Box lief
  («An · Spiel · Playstation»), aber Eingang und Modus lagen nur hinter
  dem langen Druck - am Bildschirm mit der Maus findet den niemand. Die
  Kachel trägt jetzt einen sichtbaren Knopf «Eingang und Modus», und ein
  Tipp auf die Kachel öffnet dasselbe Blatt (`EntityCard.tsx`,
  `synckachel.test.tsx`).

## Noch nicht an einer echten Box geprüft

Siehe Punkt 751 in `docs/werkbank.md`.
