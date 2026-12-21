# Szenen mit Ausgang (Punkt 791)

«PS zocken», «Switch zocken», «Kino Büro» und «Arbeiten» sollen **aktiv
bleiben**, und man soll das sehen: Der Knopf ist gefüllt, solange die Szene
läuft. Der **zweite Druck** beendet sie - alles, was sie eingeschaltet hat,
geht aus (Beamer und Konsole in den Standby), und danach geht das Deckenlicht
im Büro an.

Das ist kein neuer Szenentyp, sondern zwei Einstellungen an der gewöhnlichen
Szene:

| Feld | Werte | Bedeutung |
| --- | --- | --- |
| `exit_mode` | `restore` (Standard), `off` | Was der zweite Druck tut: den Zustand von vorher herstellen (heutiges Verhalten, `core/szenenrueckweg.py`) oder **alles ausschalten** |
| `exit_actions` | Liste von Aktionen, in der App «Danach» | Läuft **zuletzt**, in beiden Modi, in der angegebenen Reihenfolge, jeder Schritt einzeln abgesichert |

Beide gelten nur bei **«Bleibt aktiv»** (`toggles: true`). Bei «Löst nur aus»
gibt es keinen zweiten Druck: Der Hub verwirft die Felder bei der Eingabe still
(die App schickt sie dort ohnehin leer) und ignoriert sie beim Laden. Eine
Szene **ohne** die neuen Felder verhält sich byte-genau wie vorher, auch beim
Doppeltipp (keine Sperre, keine Ruhe).

Wo was liegt: rein in `hub/homepilot/core/szenenausgang.py`, der Dienst in
`core/scenes.py` (`SceneManager`), die Abläufe fürs Büro in
`core/spielszenen.py`, die Routen in `api/routes/automations.py`; App:
`app/src/lib/szenenausgang.ts`, `lib/szenenzeile.ts`, der Editor in
`screens/automations/szenen-editor.tsx`.

## Der Ausgang «Alles ausschalten»

`szenenausgang.ausgang_befehle(actions, geraete)` (rein) rechnet die Aus-Befehle:

- **Ziele** sind die Geräte, die die Szene am Ende **eingeschaltet oder
  gesetzt** hinterlässt: `turn_on`, `set_color`, `set_color_temp`,
  `launch_app`, `play`, `play_playlist`, `play_url`, `key_sequence`,
  `set_brightness` über null, und `activate` einer Bridge-Szene (dann die
  Lampen aus `state.lights` der Szenen-Entität). Je Gerät zählt, was die Szene
  **zuletzt** mit ihm tut: Wer eine Lampe erst an- und dann ausschaltet, hat sie
  nicht eingeschaltet. Was die Szene ausschaltet oder pausiert, bleibt
  unangetastet - sonst käme das Deckenlicht, das die Szene ausgeschaltet hat,
  im Ausgang wieder dran, obwohl es erst «Danach» angehen soll.
- **Nur Arten, bei denen «aus» eine klare Sache ist:** Licht, Schalter,
  Mediaplayer (Fernseher, Beamer, Konsole, Sync Box). Nie Schloss, Store,
  Alarmanlage, Kamera, Sauger, Szene. Eine eigene Art «Ventilator» gibt es im
  Hub nicht (`EntityKind`); ein Ventilator hängt an einer Steckdose.
- **Befehl je Gerät:** `turn_off`; kennt das Gerät nur `pause` (ein Mediaplayer),
  dann `pause`; **nie `stop`**. Ohne passenden Befehl bleibt das Gerät, wie es
  ist, und die Antwort nennt es unter `untouched`.
- **Reihenfolge umgekehrt** zur Szene (was zuletzt kam, geht zuerst: Sync Box vor
  Beamer), jedes Gerät einmal.
- Läuft über `dispatch_command` mit der Quelle «\<Name\> beendet» im Protokoll.
  Ein Gerät, das nicht antwortet, hält den Rest nicht auf: Der Fehler steht in
  `failed`, der Ausgang geht weiter.

### Was `turn_off` an den echten Geräten tut

Aus dem Code gelesen, **nicht** am Gerät geprüft:

| Gerät | `turn_off` |
| --- | --- |
| Beamer / Android TV (`integrations/androidtv.py`) | `KEYCODE_POWER`, aber nur wenn `remote.is_on`; das ist beim Android TV der Standby. Ist das gekoppelte Gerät nicht erreichbar, gilt der Befehl als erledigt (steht im Log), damit ein Gerät, das schon aus ist, den Rest nicht aufhält. **Beim Beamer ein zweiter Weg (Punkt 795):** Fehlt die Fernbedienungsleitung oder scheitert die Taste, schickt der Beamerdienst `input keyevent KEYCODE_SLEEP` über ADB (`standby_fuer` in `core/beamerdienst.py`, höchstens 10 s); erreicht auch ADB ihn nicht, ist er vom Netz und damit aus. Ein gewöhnlicher Fernseher behält seine Absage |
| PlayStation (`integrations/playstation.py`) | `_standby` - Ruhemodus; ist die Konsole schon aus, geschieht nichts |
| Hue Sync Box (`integrations/hue_sync.py`) | `standby` (Punkt 797) - `mode: powersave`, der Ruhezustand der Box selbst, wie der Ein/Aus-Knopf der Hue-App. Das frühere `turn_off` (`syncActive: false`) beendet nur das **Lichtspiel**: Die Box blieb in der Durchleitung an und leuchtete weiter. Das bleibt der Befehl der Kachel («Lichtspiel aus», der Fernseher läuft weiter); der Ausgang nimmt `standby`, wo ein Gerät ihn kennt (`aus_befehl`). Wieder an: `turn_on` schickt aus dem Ruhezustand den zuletzt gespielten Modus mit. Die Bridge setzt die Lampen nach dem Ende des Lichtspiels **selbst** zurück - darum das «Warten» im «Danach» der Büro-Abläufe |
| Nintendo Switch | **Der Hub kann sie weder ein- noch ausschalten** (`docs/nintendo.md`). «Switch zocken» schaltet darum Beamer und Sync Box aus, die Switch geht von allein in den Ruhemodus oder von Hand |

## Wann gilt eine Szene als aktiv?

Bei `restore` wie bisher: allein am Zustand aller prüfbaren Felder
(`szenenrueckweg.szene_gilt_noch`). Das trägt bei den Büro-Abläufen schlecht:
Der Hub beendet das Lichtspiel selbst, wenn kein Bild kommt, der Beamer meldet
sich kurz als aus, eine Cast-Box wechselt den Zustand. Darum bei `off` ein
**Merker**:

1. **Beim Auslösen**, sobald mindestens eine Aktion gelungen ist (Warte-Schritte
   zählen nicht), schreibt der Hub `{scene, at}` nach `hub.data["scene_active"]`.
   Er überlebt einen Neustart und wird beim Laden und beim Löschen, Umbenennen
   (neue Kennung) oder Umstellen der Szene aufgeräumt.
2. **Aktiv** heisst: Merker gesetzt **und** die Szene ist nicht verlassen
   (`szene_laeuft_noch`, rein).
3. **Verlassen** heisst: keines der Geräte, die die Szene eingeschaltet hat, läuft
   (Zustand `on`, `playing`, `active`, `buffering`; **nicht erreichbar zählt als
   aus**), **und** zwei Fristen sind vorbei:
   - **Anlauf 180 s** nach dem Auslösen: Der Beamer braucht vom Wecksignal bis zum
     Bild eine gute halbe Minute, und bis dahin steht er in der Registry auf
     «aus».
   - **Leerdauer 60 s** nach der letzten Änderung eines der Geräte: Ein kurzes
     «aus» des Beamers beim Umschalten des Eingangs ist kein Ende. Als Änderung
     zählt auch der **Wechsel der Erreichbarkeit** (`last_availability_change` an
     der Entität, von der Registry gestempelt): Die Sync Box und eine Lampe
     melden bei einem Ausfall nur `available: false` und lassen ihren Zustand
     stehen - ohne diesen Zeitpunkt wäre die Leerdauer für sie sofort um, und eine
     Szene, deren Gerät eine Sekunde später zurückkommt, wäre schon beendet. Ein
     Gerät, das nicht antwortet, zählt also erst **60 s nach dem Ausfall** als aus.
   Ist gar nichts prüfbar, entscheidet der Merker allein.
4. **Ein Neustart des Hubs zählt wie ein neues Auslösen** (`seit = max(Merker,
   Start)`): Nach dem Start haben die Geräte sich noch nicht gemeldet.
5. Wer ein Gerät von Hand einschaltet, ohne dass die Szene lief, setzt **keinen**
   Merker - die Szene wird dadurch nicht aktiv.
6. **Der Wächter** (`SceneManager._waechter_blick`): Der Hub sieht **von selbst**
   nach, ob eine laufende Szene verlassen wurde - nicht nur, wenn jemand fragt.
   Ohne ihn stünde der Merker bis zur nächsten Frage da: Wer abends alles von Hand
   ausschaltet und am nächsten Tag den Beamer von Hand einschaltet, sähe eine
   leuchtende Szene, die niemand ausgelöst hat, und ein Druck darauf führte den
   Ausgang aus statt sie zu starten. Je laufende Szene gibt es **einen**
   Zeitgeber der Ereignisschleife (`call_later`, keine Aufgabe): Er wird beim
   Auslösen und beim Laden der Szenen gestellt (Neustart, Änderung an den
   Szenen) und hält an, sobald der Merker fällt oder der Hub endet
   (`SceneManager.stop`). Sein Blick ist derselbe wie bei jeder Frage
   (`_merker_gilt`); läuft die Szene noch, stellt er sich neu, auf **30 s**
   (`WAECHTER_TAKT`, halb so lang wie die Leerdauer, damit kein Aus von einer
   Minute zwischen zwei Blicken durchschlüpft) oder, wo eine Frist läuft, genau
   auf deren Ende plus eine halbe Sekunde (`naechstes_nachsehen`, rein). Ein
   Fehler beim Nachsehen lässt den Takt nicht sterben. **Ohne laufende Szene gibt
   es keinen Zeitgeber.**

Wer **alle** Geräte der Szene von Hand ausschaltet, hat sie also frühestens nach
180 s (nach dem Auslösen) oder 60 s (danach) verlassen; dann geht der Knopf
von selbst aus und der Merker wird vom Wächter aufgeräumt. Damit der Knopf in der
App dabei nicht stehen bleibt, nennt `GET /api/scenes` je aktiver Szene `recheck_in` - die
Sekunden bis zum frühesten Zeitpunkt, an dem sich das Urteil von allein ändern
kann (`SceneManager.nachsehen_in`, `null` heisst: nie von allein). Die App sieht
**einmal** zu diesem Zeitpunkt nach (`naechstesNachsehen` in `lib/szenenausgang.ts`,
höchstens 600 s + 1 s Zugabe, ein einziger Zeitgeber, der bei jedem Laden neu
gestellt wird; **kein** Takt im Leerlauf).

## Der zweite Druck

`POST /api/scenes/{id}/toggle`:

| Lage | Wirkung | Antwort |
| --- | --- | --- |
| nicht aktiv | auslösen | `{scene, failed}` |
| aktiv, `off` | Ausgang: automatisches Aus, dann «Danach» | `{scene, failed, reverted: true, ended: true, untouched: [...]}` |
| aktiv, `restore`, mit gespeichertem Rückweg | Rückweg, dann «Danach» | `{scene, failed, reverted: true}` |
| läuft noch etwas (Auslösen, Ausgang) oder Druck vor weniger als **2 s** | **nichts** | `{scene, failed: [], busy: true}`, Status 200 |

- **Pro Szene eine Sperre**, nur für Szenen mit einer der neuen Einstellungen.
  Der zweite Druck während des Auslösens oder des Ausgangs tut nichts und meldet
  `busy` - kein 4xx, die App läuft nicht in einen Fehler. Dazu 2 s «Ruhe» nach
  einem Druck (`RUHE_NACH_DRUCK`): Ein Doppeltipp (200 bis 400 ms) soll die Szene
  weder sofort beenden noch eine eben beendete sofort wieder auslösen.
- Merker, alter Rückweg und Selbst-Aus-Uhr fallen **zuerst**: Der Knopf geht aus,
  solange der Ausgang noch läuft (die Warte-Pause im «Danach» soll ihn nicht
  sekundenlang leuchten lassen).
- **Mitbeendet** (`szenenausgang.mitbeendet`, rein): Szenen, die Geräte teilen
  («PS zocken» und «Kino Büro»: Beamer, Konsole, Sync Box), liefen sonst nach dem
  Beenden der einen noch bis zu 180 s als aktiv weiter - ein Druck auf «Kino
  Büro» hätte sie dann beendet statt gestartet. Beendet der Ausgang einer Szene
  Geräte, räumt er darum den Merker jeder anderen laufenden Szene mit auf, wenn
  **alles**, was diese eingeschaltet hat und der Hub prüfen kann, eben
  ausgeschaltet wurde. Eine Szene mit einem Gerät, das die andere nicht anfasst
  (eine Lampe nur für sie), läuft weiter.
- `POST .../revert` auf einer `off`-Szene führt den Ausgang aus (es gibt nichts
  anderes). `auto_off` führt bei `off` **denselben Ausgang**, nicht nur das Aus;
  die Uhr prüft dabei, dass der Merker noch der von damals ist.
- `GET /api/scenes`: `active` wie oben; `revertable` ist bei `off` gleich `active`.

## Rechte

Alles, was der Ausgang schaltet, geht durch dieselben Prüfungen wie die Aktionen
der Szene. `exit_entity_ids` (die Geräte des «Danach») kommen zu `entity_ids` hinzu:

- **Gast:** `GET /api/scenes` zeigt eine Szene nur, wenn der Gast **alle** Geräte der
  Aktionen **und** des «Danach» sehen darf; `_szene_erlaubt` prüft dasselbe beim
  Auslösen, Umschalten, Zurücknehmen und Beenden. (`/activate` benutzte die
  Prüfung bisher nicht - jetzt schon.)
- **Das «Danach» schaltet immer sofort**, auch wenn die Szene einen Übergang hat: Es
  geht auf allen drei Wegen (zweiter Druck bei `off`, «Zurück wie vorher», Selbst-
  Ausschalt-Uhr) durch dieselbe Funktion (`Scenes._danach`, `mit_uebergang=False`) -
  eine Rampe über zwanzig Sekunden im «Danach» liesse das Deckenlicht warten.
- Das automatische Aus trifft nur Geräte, die schon in den **Aktionen** der Szene
  stehen, also schon geprüft sind.
- **Nie** Schlösser, Storen, Alarmanlagen, Kameras, Sauger, Szenen im
  automatischen Aus. Ausdrücklich eingetragene «Danach»-Schritte sind die
  Entscheidung des Besitzers und laufen wie die Aktionen der Szene.
- **`data` einer Aktion ist ein Wörterbuch.** Ein Text darin liess sich früher
  speichern, und danach warf jede Abfrage der Szenen einen Fehler: `GET
  /api/scenes` antwortete für **alle** Clients mit 500, bis die Szene gelöscht war.
  Die Routen lehnen es jetzt mit 400 ab (Aktionen und «Danach»), und alle Leser
  (`szenenausgang.daten_von`, rein) behandeln Gespeichertes, das keins ist, als
  leer - auch bei Szenen aus der config.yaml oder alten Fassungen.
- Anwendungsfehler der Routen sind 400 (ungültiger Schritt unter «Danach»),
  404 (unbekannte Szene) und 422 (`exit_mode` ausserhalb von `restore`/`off`,
  mehr als **40** «Danach»-Schritte) - nie 401/403/429 für Anwendungsfehler;
  403 bleibt dem echten Rechtefall des Gastes vorbehalten.

## Die Abläufe fürs Büro

`core/spielszenen.py` legt «PS zocken», «Switch zocken» und «Kino Büro» beim
Start **einmal** an (Punkt 769). Ab Punkt 791 tragen sie `exit_mode: "off"` und
dieses «Danach»:

1. **Warten 5 s** (`WARTE_NACH_LICHTSPIEL`) - die Bridge setzt die Lampen nach dem
   Ende des Lichtspiels selbst zurück, erst danach darf «aus» gelten.
2. `turn_off` für jede Lampe des Entertainment-Bereichs der Sync Box
   (`sync_lampen`; ist er unbekannt, fallen Warten und Aus weg).
3. `turn_on` für jede der `uebrige_lichter` - die Deckenleuchten, die die Szene beim
   Auslösen ausgeschaltet hat.

Das automatische Aus erledigt Sync Box, Konsole und Beamer.

**Nachrüsten** (`spielszenen.nachruesten(hub)`, Marker `spielszenen-buero-ausgang`
in `hub.data["einmalig"]`): In Häusern, in denen die Abläufe schon stehen,
ergänzt der Hub beim nächsten Start **nur** `exit_mode` und `exit_actions` (Szene
gefunden an Kennung **oder** Name und Zimmer). Er rührt nie eine Szene an, die
`exit_mode` schon trägt, ändert nie Name, Symbol oder Aktionen, überspringt
«Löst nur aus» und setzt den Marker erst, wenn Beamer **und** Sync Box da sind
(sonst beim nächsten Start wieder). **Dasselbe, wenn die Hue Bridge angebunden
ist, den Entertainment-Bereich aber nicht herausgibt** (antwortet nicht, oder
kennt den Bereich unter diesem Namen nicht): Dann ändert `nachruesten` nichts, setzt
den Marker nicht und schreibt eine Warnung - sonst bekämen die Abläufe ein «Danach»
ohne das Aus des Lichtspiels, und kein späterer Start holte es nach. Ohne
Hue-Anbindung im Hub kommt die Antwort nie; dann gilt, was es gibt (die Lampen
ohne Farbe), mit Warnung. Zweimal ausgeführt ist einmal.

**«Arbeiten»** (Name gleich «Arbeiten» ohne Gross-/Kleinschreibung, Zimmer Büro
oder keines) ist eine Szene des Nutzers mit unbekanntem Inhalt. Sie bekommt
`exit_mode: "off"` und als «Danach»:

1. `turn_on` für die Lampen (Art Licht, keine Gruppen), die **sie selbst** in ihren
   Aktionen mit `turn_off` ausschaltet;
2. sonst `turn_on` für die Lampen des Zimmers Büro, deren Name «decke» enthält;
3. sonst bleibt `exit_actions` leer, und der Hub schreibt eine Logzeile
   «Kein «Danach» gefunden …».

Alles wird protokolliert.

## Die App

- **Editor** (Szene bearbeiten, nur bei «Bleibt aktiv»): «Beim zweiten Druck» -
  «Zurück wie vorher» / «Alles ausschalten» mit einem erklärenden Satz - und
  «Danach» (dieselbe Aktionsauswahl wie die Geräte der Szene, mit «Warten
  einfügen»; Hinweis «Läuft zuletzt, zum Beispiel das Deckenlicht einschalten»).
  «Danach» steht **unter** «Diese Geräte schalten», nicht davor. Ein dort neu
  gewähltes Licht, Schalter oder Gerät bekommt **«ein»** als Vorgabe
  (`danachAktion`), nicht den jetzigen Zustand: Eine dunkle Lampe stünde sonst auf
  «aus», und die Szene schaltete am Ende das Licht aus statt an. Schaltet die Szene
  bei «Alles ausschalten» **nichts ein** (nur `turn_off`), steht ein Satz da: Sie
  leuchtet dann, bis man sie erneut drückt (`nichtsEinHinweis`; der Hub hat nichts
  zu prüfen, der Merker entscheidet allein).
  Speichern, Laden und «Fassungen» tragen beide Felder mit.
  Nach «Ausprobieren» einer `off`-Szene steht «Doch nicht – Szene beenden»
  (der Hub führt den Ausgang; die App rechnet keinen Rückweg).
- **Anzeige:** der Knopf einer aktiven Szene ist gefüllt, wo Szenenknöpfe stehen:
  die Szenenreihe im Raum (`SceneRow`), der Chip auf der Raumkarte (`RoomCard`), die
  **Schnellaktionen auf der Startseite** (der Kreis füllt sich; das war vorher
  nirgends zu sehen), die Szenenknöpfe an der Fernbedienung (`TvRemote`) und die
  Liste unter «Abläufe» («· läuft» bei `off`, «· steht» sonst) und die **Kinderansicht**
  (`KidsView`, gefüllt wie die Lichter dort). Suchtreffer und Push-Knöpfe zeigen
  keinen Zustand: Sie sind einmalige Griffe, rufen denselben `activateScene`, und
  der Hub entscheidet - wer sie drückt, sieht die Wirkung an der Szenenreihe. Die Beschriftung
  für Vorlesegeräte sagt bei `off` «beenden» statt «zurücknehmen»
  (`knopfLabel`, `tippLabel`, rein, mit jest-Tests).
  **Nicht** angezeigt ist der Zustand an der «Abend»-Szene in der Tageszeile
  (`TagesZeile`): Dort steht ein Griff, der nur Kennung, Namen und Symbol kennt.
- **Nachsehen:** `activateScene` (`hooks/useHub.ts`) holt die Szenen nach dem Druck
  neu (1,2 s), bei einer Szene mit Ausgang noch einmal nach 6 s (Beamer und
  Konsole melden sich verzögert), und nutzt `recheck_in` (s. o.). Bei `busy`
  schaltet die App nichts optimistisch um und sagt nichts; das gilt auch für
  «Doch nicht – Szene beenden» (`beendenMeldung`, `druckMeldung`). Die drei Zweige
  (busy, 6 s, Frist) hält `hooks/useHubSzenen.test.tsx` mit Fake-Timern fest.
  Der Weg vom Druck zur Meldung steht in `szeneDruecken` und `szeneBeenden`
  (`lib/szenenausgang.ts`, mit jest-Test von Pfad, `still` und `busy`) - nicht inline
  im Bildschirm, wo ihn nur ein Bildschirm-Test hätte halten können.
- **Helligkeit lesen wie der Hub:** `helligkeitZahl` (rein) liest eine Zahl oder einen
  Zahlentext, sonst `null` - wie `float(...)` im Hub, nicht wie `Number(...)`:
  `Number(null)` und `Number('')` ergeben 0, und eine fehlende Helligkeit hiesse im
  Editor «aus», im Hub aber «ein». Nur 0 oder weniger gilt als «aus».

## Grenzen und was am Gerät zu prüfen ist

- **Nicht im Haus gemessen.** Die Zahlen **180 s**, **60 s**, **2 s**, **5 s** sind
  geschätzt, mit der Begründung oben; sie stehen als benannte Konstanten in
  `szenenausgang.py` bzw. `spielszenen.py` und gehören im Haus abgestimmt.
- **Beamer:** Ob `KEYCODE_POWER` den XGIMI Halo+ in den Standby schickt (und nicht
  nur den Bildschirm dunkel macht), ist offen. Prüfen: «PS zocken» starten, zweiter
  Druck, nach einer Minute am Beamer schauen und `xgimicheck` fragen.
- **Konsole:** Ob die PlayStation während einer Remote-Play-Sitzung in den
  Ruhemodus geht, ist offen (`docs/playstation.md`).
- **Sync Box:** `syncActive: false` beendet das Lichtspiel; ob die Lampen danach
  innerhalb der 5 s Wartezeit zurückgesetzt sind, hängt von der Bridge ab - sonst
  kommt das «aus» zu früh und die Bridge überschreibt es. Dann die Wartezeit im
  «Danach» der Szene verlängern.
- **Nach dem Verlassen von Hand** bleibt der Knopf bis zu 180 s gefüllt (Anlauf) -
  absichtlich, sonst wäre der Beamer «verlassen», bevor er angekommen ist. Teilen
  zwei Szenen ihre Geräte, gilt das nicht mehr nach dem **Beenden** der einen
  (s. «Mitbeendet»), wohl aber, wenn man die Geräte von Hand ausschaltet.
- **Eine Szene, die nichts einschaltet** und «Alles ausschalten» trägt, bleibt bis
  zum nächsten Druck aktiv (der Hub hat nichts zu prüfen). Das ist so gewollt; der
  Editor sagt es.
- Ein Neustart des Hubs während einer laufenden Szene verlängert den Anlauf auf
  180 s ab Start.
- Die iOS-Widgets und die Android-Auto-Knöpfe hat dieser Punkt **nicht** angeschaut;
  ob sie den Zustand einer Szene zeigen, steht dort nicht fest.

## Eine vierte Szene: «Spotify Büro» (Punkt 793)

Der Hub legt neben den drei Büro-Abläufen einmal «Spotify Büro» an - eine
Kopie von «Kino Büro» mit der Sync Box im Modus «Musik» und demselben
Ausgang; die Tastenfolge, die an der PS5 Spotify öffnet, trägt der Nutzer
selbst ein. Übersicht und Grenzen: `docs/spotify-buero.md`.

