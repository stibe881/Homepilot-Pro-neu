# Spotify Büro (Punkt 793)

Der Wunsch aus dem Haus: dasselbe wie «Kino Büro» - die PS5 als
Bildquelle über die Hue Sync Box zum Beamer - aber mit Spotify. Die Musik
läuft **auf der PS5** (Spotify-App an der Konsole, Ton über HDMI). Der
zweite Druck beendet alles: Beamer und Konsole in den Standby, das
Lichtspiel aus, danach die Deckenleuchten an (der Ausgang aus Punkt 791,
`docs/szenen-ausgang.md`).

## Was der Hub anlegt

Beim Start, **einmal** (`spielszenen.spotify_einrichten`, Marker
`spielszenen-spotify-buero` in `hub.data["einmalig"]`), nach `einrichten`
und `nachruesten`: eine **Kopie** der Szene «Kino Büro» im selben Zimmer.
Die reine Funktion dahinter ist `spotify_szene(kino, zimmer)`.

| Feld | Wert |
| --- | --- |
| Name, Symbol | «Spotify Büro», `mdi:spotify` (Material Community Icons; die Glyphe gibt es in der mitgelieferten Schrift, ein Test hält das fest) |
| Aktionen | wie «Kino Büro» (die Kopie ist tief), mit zwei Änderungen: |
| - Sync Box | im Modus `music` statt `video`; der Eingang bleibt |
| - Konsole | `turn_on`; eine Tastenfolge (`key_sequence`) der Kino-Szene wird **nicht** übernommen |
| `exit_mode`, `exit_actions` | `off` und das «Danach» des Kinos (tief kopiert) |
| übrige Felder | wie das Kino (`toggles`, `auto_off`, `transition`, auch `on_start` und `category`) - hat der Nutzer sein Kino auf die Startseite gelegt oder kategorisiert, steht «Spotify Büro» dort ebenfalls; im Szeneneditor lässt es sich ändern |

**Die Tastenfolge für Spotify legt der Hub nicht an.** Sie hängt daran,
wo die Spotify-App auf dem Startbildschirm der PS5 steht, und das weiss nur
das Haus. Sie wird im Szeneneditor eingetragen: Szene «Spotify Büro» →
an der PlayStation statt «ein» → «Tastenfolge», etwa
`ps warten:2 r1 rechts rechts kreuz` (blind gedrückt; Wörter und
Grenzen: `docs/playstation.md`). Kein `warten:` ans Ende: Der Hub trennt die
Sitzung gleich nach dem letzten Druck, und genau das soll möglichst früh
geschehen - ein Warten am Ende hielte sie länger offen. Das Protokoll sagt es beim Anlegen
(`docker logs homepilot-hub | grep "Spotify Büro"`). Die Tastenfolge weckt
die Konsole selbst, «ein» daneben braucht es nicht.

Hatte das Kino mehrere Tastenfolgen an der Konsole (und kein eigenes
«ein»), wird daraus **ein** `turn_on`, nicht eines je Folge.

**Das Symbol:** Die Zimmerkarten und Szenenknöpfe zeichnen `mdi:spotify`
über `SzenenSymbol`. Die Schnellaktionen der Startseite (Einstellung «Auf
Startseite», Standard aus) können nur Ionicons und wählen das Zeichen nach
dem Namen (`symbolNachName`, `app/src/lib/szenensymbol.ts`): «Spotify»
und «Musik» bekommen dort die Noten, nicht das allgemeine Funkeln.

Wie bei den drei anderen: Danach gehört die Szene dem Benutzer. Löscht er
sie, kommt sie nicht wieder. Der Dienst ändert nie eine Szene des Nutzers;
«Kino Büro» wird nur gelesen.

### Wann nichts geschieht

Jeder dieser Fälle heisst «noch nicht»: nichts anlegen, **nichts
vermerken**, der nächste Start versucht es wieder (eine Logzeile nennt den
Grund):

- «Kino Büro» fehlt (Beamer oder Sync Box sind noch nicht da);
- «Kino Büro» hat noch keinen Ausgang (`nachruesten` aus Punkt 791 ist
  noch nicht gelaufen, etwa weil die Hue Bridge nicht antwortet) - die
  Kopie erbte sonst ein Kino ohne zweiten Druck. Eine Kino-Szene, die nur
  auslöst (`toggles` aus), braucht keinen;
- «Kino Büro» schaltet keine PlayStation - eine Spotify-Szene für die PS5
  ohne PS5 wäre keine.

Gibt es «Spotify Büro» schon (an der Kennung `buero_spotify` **oder** an
Name und Zimmer, auch von Hand gebaut), legt der Hub nichts an und
vermerkt es - dann ist es erledigt.

Die Sichtbarkeit für Gäste folgt aus den Geräten der Szene: Ein Gast sieht
und löst sie nur, wenn er alle Geräte der Aktionen **und** des «Danach»
sehen darf (wie bei jeder Szene mit Ausgang).

## Grenzen - ehrlich

- **Nichts am Gerät gemessen.** Weder die Szene noch die Sitzungs-
  änderung (Punkt 792) lief an einer echten PS5. Gemessen ist nur, dass die
  Bibliothek das Disconnect-Paket dank des Hubs tatsächlich aussendet
  (echte Klassen, UDP-Empfänger statt Konsole).
- **Offen: Spotify trotz Sitzung.** Der Hub kann die App nur mit Tasten
  starten, Tasten gibt es nur in einer Remote-Play-Sitzung - und die PS5
  lehnt Spotify bei bestehender Sitzung ab. Es ist nicht bekannt, ob sie
  den Start auch dann ablehnt, wenn der Druck **innerhalb** der Sitzung des
  Hubs geschieht, die danach sofort zugeht. Der Hub tut, was in seiner Hand
  liegt: Die Sitzung endet sofort und mit Abschied, und mit `warten:N` am
  Ende der Tastenfolge lässt sich der Konsole Zeit geben, bevor die Sitzung
  zugeht. Ob das reicht, zeigt nur der Versuch am Gerät.
- **Der Rückfall** wäre Spotify Connect auf einer Cast-Box
  (`play_playlist`, wie die Musikzentrale es schon kann) statt der App an der
  Konsole. Er ist hier **nicht** gebaut.
- Die Switch und der Beamer-Einschalter bleiben, wie in
  `docs/szenen-ausgang.md` beschrieben.

Code: `hub/homepilot/core/spielszenen.py` (`spotify_szene`,
`spotify_einrichten`), Aufruf in `core/hub.py` direkt nach `nachruesten`,
Tests `hub/tests/test_spielszenen_spotify.py`; Symbol:
`app/src/lib/szenensymbol.ts`.
