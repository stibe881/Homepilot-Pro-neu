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
| Beamer / Android TV (`integrations/androidtv.py`) | `KEYCODE_POWER`, aber nur wenn `remote.is_on`; das ist beim Android TV der Standby. Ist das gekoppelte Gerät nicht erreichbar, gilt der Befehl als erledigt (steht im Log), damit ein Gerät, das schon aus ist, den Rest nicht aufhält |
| PlayStation (`integrations/playstation.py`) | `_standby` - Ruhemodus; ist die Konsole schon aus, geschieht nichts |
| Hue Sync Box (`integrations/hue_sync.py`) | `syncActive: false` - beendet das **Lichtspiel**. Die Box selbst bleibt an; sie geht in ihren Ruhezustand, wenn kein Bild mehr kommt. Die Bridge setzt die Lampen nach dem Ende des Lichtspiels **selbst** zurück - darum das «Warten» im «Danach» der Büro-Abläufe |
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
   - **Leerdauer 60 s** nach der letzten Zustandsänderung eines der Geräte: Ein
     kurzes «aus» des Beamers beim Umschalten des Eingangs ist kein Ende.
   Ist gar nichts prüfbar, entscheidet der Merker allein.
4. **Ein Neustart des Hubs zählt wie ein neues Auslösen** (`seit = max(Merker,
   Start)`): Nach dem Start haben die Geräte sich noch nicht gemeldet.
5. Wer ein Gerät von Hand einschaltet, ohne dass die Szene lief, setzt **keinen**
   Merker - die Szene wird dadurch nicht aktiv.

Wer **alle** Geräte der Szene von Hand ausschaltet, hat sie also frühestens nach
180 s (nach dem Auslösen) oder 60 s (danach) verlassen; dann geht der Knopf
von selbst aus und der Merker wird aufgeräumt. Damit der Knopf dabei nicht
stehen bleibt, nennt `GET /api/scenes` je aktiver Szene `recheck_in` - die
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
- Das automatische Aus trifft nur Geräte, die schon in den **Aktionen** der Szene
  stehen, also schon geprüft sind.
- **Nie** Schlösser, Storen, Alarmanlagen, Kameras, Sauger, Szenen im
  automatischen Aus. Ausdrücklich eingetragene «Danach»-Schritte sind die
  Entscheidung des Besitzers und laufen wie die Aktionen der Szene.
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
(sonst beim nächsten Start wieder). Zweimal ausgeführt ist einmal.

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
  Speichern, Laden und «Fassungen» tragen beide Felder mit.
  Nach «Ausprobieren» einer `off`-Szene steht «Doch nicht – Szene beenden»
  (der Hub führt den Ausgang; die App rechnet keinen Rückweg).
- **Anzeige:** der Knopf einer aktiven Szene ist gefüllt, wo Szenenknöpfe stehen:
  die Szenenreihe im Raum (`SceneRow`), der Chip auf der Raumkarte (`RoomCard`), die
  **Schnellaktionen auf der Startseite** (der Kreis füllt sich; das war vorher
  nirgends zu sehen), die Szenenknöpfe an der Fernbedienung (`TvRemote`) und die
  Liste unter «Abläufe» («· läuft» bei `off`, «· steht» sonst). Die Beschriftung
  für Vorlesegeräte sagt bei `off` «beenden» statt «zurücknehmen»
  (`knopfLabel`, `tippLabel`, rein, mit jest-Tests).
  **Nicht** angezeigt ist der Zustand an der «Abend»-Szene in der Tageszeile
  (`TagesZeile`): Dort steht ein Griff, der nur Kennung, Namen und Symbol kennt.
- **Nachsehen:** `activateScene` (`hooks/useHub.ts`) holt die Szenen nach dem Druck
  neu (1,2 s), bei einer Szene mit Ausgang noch einmal nach 6 s (Beamer und
  Konsole melden sich verzögert), und nutzt `recheck_in` (s. o.). Bei `busy`
  schaltet die App nichts optimistisch um und sagt nichts.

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
  absichtlich, sonst wäre der Beamer «verlassen», bevor er angekommen ist.
- Ein Neustart des Hubs während einer laufenden Szene verlängert den Anlauf auf
  180 s ab Start.
- Die iOS-Widgets und die Android-Auto-Knöpfe hat dieser Punkt **nicht** angeschaut;
  ob sie den Zustand einer Szene zeigen, steht dort nicht fest.
