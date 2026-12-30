# Arbeiten an HomePilot Pro

Diese Datei ist für jeden da, der hier Code ändert – Mensch oder Assistent.
Sie hält fest, was man sonst aus fünfzigtausend Zeilen erschliessen müsste.

Sie ist entstanden, nachdem zwei Sitzungen an einem Abend unabhängig
dieselben drei Dinge gebaut hatten. Das Zusammenführen kostete mehr als
jede einzelne Änderung.

## Was das hier ist

Ein selbstgebautes Zuhause-System für einen Haushalt in Zell LU. Zwei
Teile:

- **`hub/`** – Python 3.11+ (das Abbild läuft auf 3.12), FastAPI. Spricht
  mit den Geräten (Homematic, Hue, Matter, MQTT, Tuya …), führt Abläufe
  aus, hält den Zustand. Läuft durchgehend auf einem Rechner im Haus.
- **`app/`** – React Native mit Expo. iPhone, iPad und Browser aus
  derselben Quelle. Redet mit dem Hub über HTTP und einen WebSocket.

Der Hub ist die Wahrheit; die App zeigt sie an und schickt Befehle.

## Bevor du anfängst

**Auf welchem Zweig?** `main` – der ist der Stand, der im Haus läuft.
Der Update-Knopf in der App baut, was in `deploy/rebuild-hub.sh` unter
`BRANCH` steht (überschreibbar mit `HOMEPILOT_BRANCH`), und dort steht
`main`. Wer anderswo arbeitet, kann noch so oft bauen – im Haus kommt
nichts an. Das ist genau der Fehler, der zu dieser Datei geführt hat.

Arbeiten darf man trotzdem, wo man will: Der Bau nimmt alle übrigen
Zweige des Repos zusätzlich herein (nur lokal, `HOMEPILOT_MERGE_ALL`).
Das ist ein Netz, kein Ersatz – was auf `main` liegt, ist gebaut; alles
andere hängt daran, dass es sich konfliktfrei hineinnehmen lässt.

Wer auf mehreren Zweigen gleichzeitig arbeitet, fragt nicht von Auge,
sondern (`pruefen` misst alle Zweige, die der Server kennt - nicht nur
die in `deploy/zweige.py` aufgezählten):

```bash
python3 deploy/zweige.py pruefen    # nur nachsehen
python3 deploy/zweige.py stossen    # zusammenführen und pushen
```

Der teure Fehler ist nicht der abgelehnte Push – den sieht man. Teuer
ist der Zweig, der still zurückfällt: eingecheckt, geprüft, grün, nur
eben nicht dort, wo gebaut wird. Von aussen sieht das aus wie
erledigt.

**Schau nach, ob es das schon gibt.** Vor jeder neuen Funktion einmal
`git log --oneline -30` und ein `grep` nach dem Begriff. Das Repo ist
gross und gut kommentiert; die meisten Fragen sind irgendwo schon
beantwortet.

## Prüfen

Alles läuft ohne Netz und in unter einer Minute:

```bash
# Hub
cd hub && pip install -e ".[dev]"
pytest -q            # ~620 Tests
ruff check .         # muss sauber sein
python3 tools/mypy_sauber.py   # bindend: die Module in mypy-sauber.txt
mypy homepilot       # der Rest - zur Ansicht, noch nicht bindend

# App
cd app && npm ci
npx tsc --noEmit     # muss sauber sein
npx eslint .         # 0 Fehler; Warnungen dürfen nicht mehr werden
npx expo export --platform web --output-dir /tmp/webbau
```

Dieselben Schritte laufen in `.github/workflows/pruefung.yml`.

Der Web-Bau ist die einzige Prüfung, die den ganzen Baum durchzieht: Ein
kaputter Import in einer selten benutzten Datei fällt weder `tsc` noch
ESLint auf, dem Bündler aber sofort.

## Die App im Browser ansehen, ohne das Haus anzufassen

Für Layout-Fragen («sieht das auf dem iPad richtig aus?») braucht es
keinen echten Hub. Ein Demo-Hub, die Web-Fassung und ein Browser genügen –
und man kann dabei messen statt schauen.

**Der kurze Weg** – einmal einrichten, danach ein Aufruf:

```bash
npm --prefix scripts install && npm --prefix scripts run browser   # einmalig
scripts/probe.sh              # bauen, messen, aufräumen
scripts/probe.sh --ohne-bau   # den letzten Web-Bau wiederverwenden
```

Gemessen wird, was von Auge nicht verlässlich zu sehen ist, und jede
Messung stammt aus einem Fehler, der wirklich passiert ist: ob etwas
seitlich hinausragt (iPad und iPhone), ob ein offenes Blatt bei jedem
Tastendruck stehen bleibt, und ob ein Tipp den Hub überhaupt erreicht.
Dieselbe Probe läuft in `.github/workflows/pruefung.yml`.

Dass sie wirklich misst, ist nachgewiesen: Mit dem alten Fehler in
`EntityCard` meldet sie «12-mal aus dem Dokument geflogen», ohne ihn
nichts. Ein Prüfstand, der nie rot wird, ist keiner.

Der zappelige Fernseher dafür kommt vom Gremlin
(`integrations/gremlin.py`): Er meldet nach jedem Tastendruck seinen
Zustand neu und sagt dazwischen kurz «aus» – wie ein echter Android TV.
Am zahmen Demo-Fernseher wäre die Messung wertlos.

**Von Hand** – wenn man dazwischen selbst klicken will:

```bash
# 1. Hub mit der Demo-Integration, auf einem eigenen Port
cat > /tmp/probe.yaml <<'YAML'
api: { host: 127.0.0.1, port: 8199, token: probe-token }
integrations: [{ integration: demo }]
rooms: { Wohnzimmer: [demo.light_livingroom], Flur: [demo.motion_hall] }
automations: []
YAML
cd hub && python -m homepilot --config /tmp/probe.yaml &

# 2. Web-Fassung bauen und ausliefern
cd app && npx expo export --platform web --output-dir /tmp/web
cd /tmp/web && python3 -m http.server 8188 &
```

Im Browser `http://127.0.0.1:8188` öffnen, das Fenster auf iPad-Grösse
stellen (1180 × 820 für ein 11-Zoll quer) und die Zugangsdaten setzen:

```js
localStorage.setItem('homepilot.settings', JSON.stringify({
  url: 'http://127.0.0.1:8199', token: 'probe-token', theme: 'dark',
}));
```

Ob etwas seitlich hinausragt, sagt die Konsole verlässlicher als das Auge:

```js
document.documentElement.scrollWidth > window.innerWidth   // seitlicher Überlauf?
[...document.querySelectorAll('div')]
  .filter((el) => el.getBoundingClientRect().right > window.innerWidth + 1)
```

So ist die leere 340-Punkte-Spalte auf der Startseite aufgefallen: Die
rechte Spalte beanspruchte ihre Breite auch dann, wenn weder Wetter noch
Musik noch eine Warnung darin lagen.

Was der Browser **nicht** beantwortet: alles, was nur nativ passiert –
Tastatur, Haptik, Widgets, Sicherheitsabstände. Dafür führt kein Weg am
Gerät vorbei.

## Wie hier geschrieben wird

Der bestehende Code ist der Massstab – lies eine Nachbardatei, bevor du
eine neue anlegst.

**Kommentare auf Deutsch, und sie sagen *warum*.** Nicht was der Code
tut, das steht schon da. Warum er so und nicht anders aussieht, welcher
Fall dahintersteckt, was jemand vorher falsch gemacht hat. Beispiel aus
`core/automation.py`:

```python
# Wandtaster melden bei jedem Druck denselben Wert – «kurz gedrückt» bleibt
# «kurz gedrückt». Damit der zweite Druck nicht als «nichts geändert»
# durchfällt, tragen solche Entitäten den Zeitpunkt des Drucks mit.
```

**Bezeichner auf Englisch, Text auf Deutsch.** Funktionen und Variablen
heissen `switch_channel`, nicht `schaltKanal`. Was der Benutzer liest, ist
Deutsch – Schweizer Deutsch, also «ss» statt «ß».

**Reine Funktionen herauslösen und `(rein, testbar)` in den Docstring.**
Wo Logik entscheidbar ist – welcher Gang, welcher Kanal, welcher
Vorschlag – gehört sie in eine Funktion ohne Seiteneffekte. Im Hub steht
sie in `core/`, in der App möglichst in `src/lib/`.

**Jede Verhaltensänderung bekommt einen Test.** Der Test beschreibt den
Fall in seinem Namen: `test_motion_light_stays_on_while_there_is_movement`,
nicht `test_mode_2`.

## Wo was liegt

| Wenn du … | dann in |
| --- | --- |
| ein neues Gerät anbinden willst | `hub/homepilot/integrations/` – Anleitung in `hub/docs/neue-integration.md` |
| an Abläufen arbeitest | `hub/homepilot/core/automation.py` + `app/src/screens/AutomationsScreen.tsx` |
| dich fragst, warum eine Nachricht aus einem Ablauf unterwegs nicht (sofort) kommt (Punkt 796) | der Schalter «Nur zuhause» am Schritt «Nachricht» (`home_only`): Wer ausdrücklich weg ist, bekommt sie erst beim Heimkommen, und nur wenn sie noch gilt - Regeln rein in `hub/homepilot/core/zuhausemeldung.py`, Ablage und Takt in `core/zuhausewache.py` (`hub.data["zuhause_meldungen"]`), Editor in `screens/automations/schritte.tsx`. Wer **nie** unterwegs bekommen soll, nimmt das Ziel «Wer zuhause ist» - das verwirft; dieser Schalter stellt nach. Übersicht und Grenzen: Archiv der Werkbank, Punkt 796 |
| eine Route brauchst | `hub/homepilot/api/server.py` |
| etwas dauerhaft speichern willst | `hub.data` (`core/persistence.py`) – **nie** Geheimnisse ins Repo |
| eine Push-Nachricht anlegst | `hub/homepilot/core/pushziel.py` – jede Kategorie braucht ein Ziel, ein Test hält das fest |
| eine Einstellung der Oberfläche anlegst | `app/src/hooks/usePrefs.ts` (ganze Bildschirme) oder `app/src/lib/persoenlich.ts` (einzelne Schlüssel tief in einer Kachel) – **nie** in den Speicher der App: Übersicht in `docs/einstellungen.md` |
| ein Erscheinungsbild anlegst oder änderst | `app/src/theme.tsx` – eine Palette (`Colors`) und, wenn es mehr als Farbe sein soll, eine Form in `formFuer` (Rundungen, flach oder mit Schatten, ein farbiger Schein um die Kacheln; Punkt 763 «Graphit», Punkt 781 «Neon»). `radius` ist deshalb **veränderlich**: `ThemeProvider` trägt die Werte des Designs ein, und Stile lesen sie nur richtig, wenn sie über `makeStyles(colors)` gebaut werden - keine Rundung in ein `StyleSheet.create` auf Modulebene. Dazu: die Liste in `screens/SettingsScreen.tsx`, der Farbfleck in `lib/themenprobe.ts`, der Typ in `api/types.ts` und ein Eintrag in `lib/kontrast.test.ts` |
| an der Startseite arbeitest | `app/src/screens/DashboardScreen.tsx`, `components/TopStrip.tsx`, `SidePanel.tsx` – die Vollbilder (Klingel, Kamera, Erinnerung, Grill) und die Stiltafel liegen in `screens/dashboard/`. Im offenen Zimmer bleibt die Spalte rechts leer: Wetter und Hausmusik gehören dort nicht hin, und die Box des Zimmers steht als kompletter Medienplayer im Raumkopf, unter den Szenenknöpfen (`DashboardScreen.tsx`, `MediaPanel` aus `components/SidePanel.tsx`) |
| einen Punkt in den Einstellungen anlegst | die Liste in `app/src/screens/DashboardScreen.tsx` **und** eine Gruppe in `app/src/lib/einstellungsgruppen.ts` – sonst steht er auf dem Telefon unter «Weitere» |
| wissen willst, was der Hub über die Storen weiss | `docker exec homepilot-hub python -m homepilot.storencheck` – oben, was der Hub meint (Zustand, Stellung, ob nur angenommen, wie alt), darunter, was das Gateway roh meldet und was sich ändert, wenn man es nachlesen lässt; `--funk` fragt zusätzlich jede Store einzeln über Funk (`advancedRefresh`) – das ist die Antwort auf «das Gateway gibt seit Stunden dieselbe alte Stellung heraus» |
| ein Zigbee- oder Matter-Gerät anlernen willst | in der App unter Einstellungen → Verbindungen, Abschnitt «Gerät hinzufügen» (Punkt 632) – Zigbee öffnet das Netz für vier Minuten und meldet, wer anklopft (`integrations/zigbee2mqtt.py`, `anlernen_starten`), Matter nimmt den Code vom Aufkleber (`integrations/matter.py`, `pair`); Routen in `api/routes/verbindungen.py`, App in `components/GeraetAnlernen.tsx` + `lib/anlernen.ts`. Das neue Gerät hat keinen Raum und steht danach unter Geräte → «Noch einzurichten» |
| einen Android TV koppeln willst | in der App unter Einstellungen → Verbindungen, Abschnitt «Fernseher» (der Fernseher muss dabei an sein) – Code in `app/src/screens/VerbindungenScreen.tsx` + `components/TvKopplung.tsx` + `lib/fernsehkopplung.ts`, Hub in `integrations/androidtv.py` (`pair_start`/`pair_finish`) + `api/routes/androidtv.py`. **Nicht** auf die Gerätekachel zurückholen: Eine Kopplung richtet man einmal ein, und dort steht sie neben dem Einschlaf-Timer, den man jeden Abend braucht |
| eine Hue Sync Box hinzufügen oder bedienen willst (Punkt 751) | koppeln in der App unter Einstellungen → Verbindungen, Abschnitt «Hue Sync Box»: Adresse und Name eintragen, «Koppeln», den Knopf an der Box drei Sekunden halten - ohne `curl`, ohne Neustart (`components/SyncBoxKopplung.tsx`, `api/routes/huesync.py`; der Zugang liegt in `hue-sync-token.json` neben der Datendatei). Bedient wird sie an der Kachel (Punkt 754): oben der Name, darunter eine Zeile «Lichtspiel aus · Playstation», rechts der Ein/Aus-Knopf fürs Lichtspiel; ein Tipp auf die Kachel öffnet das Blatt (`components/Syncblatt.tsx`, `lib/syncbox.ts`) - **nicht** wieder hinter den langen Druck legen, dort fand es niemand. In Szenen und Abläufen nimmt «ein» Eingang und Modus als Beilage mit (`syncDaten` in `lib/syncbox.ts`, die Reihen dazu in `screens/automations/szenen-editor.tsx`). Hub: `integrations/hue_sync.py` - **eine** Instanz führt alle Boxen; stehen zwei `- integration: hue_sync`-Einträge in der config.yaml, liest sie beide zusammen (`alle_eintraege`). Fehlt das Bild (Konsole im Standby, Bildschirm aus), beendet der Hub das Lichtspiel von selbst und schaltet auf Wunsch die Hue-Lampen im Zimmer aus (`_feierabend`, im Blatt «Wenn kein Bild mehr kommt»). Eine Hue Bridge führt nur **ein** Lichtspiel aufs Mal: Ist sie belegt, nennt der Hub die Box, die spielt (`busy_by`), das Blatt bietet «Dort beenden, hier spielen» an (`take_over`), und ein Lichtspiel ohne Bild räumt er beim «Ein» von selbst weg. Übersicht: `docs/hue-sync.md` |
| wissen willst, warum eine Hue Sync Box einen Befehl ablehnt | `docker exec homepilot-hub python -m homepilot.synccheck` (oder in der App unter Prüfwerkzeuge) – je Box, wie sie zur Hue Bridge steht, in welchem Entertainment-Bereich sie spielt, Modus und Eingänge, dazu der naheliegende Grund; `--roh` hängt die ganze Antwort der Box an. Die Absage an der Kachel nennt seit Punkt 751 selbst, was die Box geantwortet hat und was gesendet wurde |
| eine PlayStation koppeln willst | in der App unter Einstellungen → Verbindungen, Abschnitt «PlayStation» (Punkt 643) – zuerst die PSN-Anmeldung (Adresse der Seite danach einfügen), dann der achtstellige Code von der Konsole (Einstellungen → System → Remote Play → «Gerät verbinden», die Konsole muss dabei an sein). Hub in `integrations/playstation.py` (DDP für Zustand und Wecken ohne Bibliothek, `pyremoteplay` für Ruhemodus und Tasten in einer kurzlebigen Sitzung) + `api/routes/playstation.py`; Konto in `playstation-token.json`, Registrierung in `playstation-profile.json`, beides neben der Datendatei. Eine App starten kann die Konsole nicht auf Zuruf: Dafür gibt es in Szenen den Schritt «Tastenfolge» (`key_sequence`, `tastenfolge` in `playstation.py`, Punkt 776) - blind gedrückt, sobald sie läuft. **Die Remote-Play-Sitzung (Punkt 792):** Eine Tastenfolge und der Standby trennen am Ende **sofort** (`sauber_trennen` schickt der Konsole das Disconnect-Paket, das `pyremoteplay` selbst nie sendet), Einzeltasten behalten `session_idle`; auch ein abgebrochener Aufbau (Standby während der Anmeldung nach dem Wecken) trennt mit Abschied, `sauber_trennen` beendet dabei auch eine Sitzung in der Anmeldung (INIT) und schliesst den UDP-Anschluss des Datenstroms; öffnet eine Folge oder Taste die Sitzung vor der Anmeldung nach dem Wecken, wird diese abgebrochen (`_anmeldung_erledigt`) - sonst öffnete sie nach der Folge eine zweite; eine bestehende Sitzung lässt die PS5 Spotify ablehnen. **Nicht** zurück zu «die Folge verlässt sich auf den Leerlauf» und **kein** Riegel vor `_sitzung_trennen`, der den Abschied überspringt; im Protokoll steht jedes Trennen mit Grund («Remote-Play-Sitzung mit … getrennt (…)»), `health()` nennt `sitzung_offen`. Übersicht und Grenzen in `docs/playstation.md`; `python -m homepilot.integrations.playstation <host>` zeigt roh, was die Konsole antwortet |
| wissen willst, warum das Live-Bild einer Kamera lange braucht | `docker exec homepilot-hub python -m homepilot.livecheck --kalt` – misst jeden Schritt der Kette mit Zeit; der grosse Posten ist die Kamera selbst (Protect sendet im Smart Codec nur alle 4–8 s ein vollständiges Bild). Der Strom läuft nur auf Abruf: `hub/homepilot/core/streams.py` |
| wissen willst, warum eine Fernseher-Karte auf dem Sperrbildschirm liegen bleibt | `docker exec homepilot-hub python -m homepilot.tvcheck` – Zustand, Zwilling, Geisterbild und ob der Hub die Karte noch will |
| wissen willst, warum der Grill in der App ausgefallen ist | `docker exec homepilot-hub python -m homepilot.grillcheck` – Konfiguration, der versuchte Weg (lokal oder Wolke), die aufgelöste Bauart und der rohe Zustand von der Platine, dazu die drei Bedingungen der Live-Karte auf dem Sperrbildschirm. Der Grund für einen Ausfall steht seit Punkt 552 auch an der Kachel selbst (`problem`), nicht nur im Log |
| dich fragst, warum ein zweiter Druck auf eine Szene sie nicht zurücknimmt (Punkt 805) | `docker exec homepilot-hub python -m homepilot.szenencheck` - je Szene: bleibt sie aktiv, gilt sie gerade, was tut der zweite Druck, und bei den auffälligen warum (Regeln rein in `hub/homepilot/core/szenenurteil.py`, dieselben Funktionen wie der Knopf in `core/szenenrueckweg.py`). Die fünf Gründe: «Löst nur aus» gestellt; kein Schritt am Gerät ablesbar (nur Farbe, «umschalten» - die Szene gilt nie als aktiv); der Raum steht nicht mehr so; aktiv, aber ohne Rückweg und ohne eindeutiges Gegenteil (Punkt 803); ein Schritt ohne Gerät |
| wissen willst, warum eine Sauger-Meldung nicht als Push ankommt | `docker exec homepilot-hub python -m homepilot.saugercheck` – Fehler, Tankstände der Station, was davon meldebar ist und wer die Kategorie abbestellt hat |
| wissen willst, ob eine Push-Meldung zu spät kam oder erst das Ereignis | `docker exec homepilot-hub python -m homepilot.pushcheck` – Uhr und Zeitzone des Hubs, dazu je Meldung Ereigniszeit, Sendezeit und der Verzug dazwischen |
| wissen willst, warum die Alarmanlage erst spät von selbst scharf wurde | `docker exec homepilot-hub python -m homepilot.anwesenheitscheck` – je Person Zustand, Quelle, letzte Meldung und Akku, das Kommen und Gehen der letzten 24 Stunden und die Rechnung dahinter: seit wann «alle weg» gilt, an wem es hing und wann die Kopplung frühestens schalten durfte. Die Anlage wartet auf den **Letzten**, und sie rechnet mit der Meldung, nicht mit dem Weggang |
| an der Kinderseite arbeitest | `app/src/lib/kindseite.ts` + `app/src/screens/family/kindseite.tsx` – Stundenplan und Wöchentliches liegen als Familienlisten `lessons` und `activities` beim Hub |
| an der Familienseite arbeitest | `app/src/screens/FamilyScreen.tsx` – Zwischenspeicher und Warteschlange in `screens/family/ablage.ts`, der Babysitter-Abend in `screens/family/babysitter.ts` |
| eine Zeile hast, die nicht auf den Bildschirm passt | `app/src/lib/lauftext.ts` + `components/Lauftext.tsx` – sie wandert einmal durch, statt bei «…» aufzuhören; die Browser-Probe misst das |
| HomePilot im Auto anfassen willst | Android Auto: `app/src/lib/auto.ts` (welche Knöpfe taugen) + `lib/autoablage.ts` + `app/modules/auto-ablage/` (Kotlin: Ablage und Autodienst). CarPlay: keine eigene App, sondern das Widget – `app/targets/widget/index.swift` (`KleineFassung` → `AutoKnopfwand`), das CarPlay seit iOS 26 auf seiner Widget-Seite zeigt. Eine Berechtigung von Apple bräuchte nur eine **CarPlay-App**, kein Widget. Übersicht und DHU-Prüfstand in `docs/auto.md` |
| eine Gerätekachel änderst | `app/src/components/EntityCard.tsx` – jede Kachel beginnt mit demselben Kopf (`CardHead` in `components/Card.tsx`, Punkt 761): Symbol im Feld, Name, Art, Schalter; darunter der Körper. Eine brennende Lampe färbt das Feld und wirft einen Schein (`lichtschein` in `lib/lichtfarbe.ts`) - **nicht** wieder die ganze Kachel füllen |
| an der Geräteseite arbeitest (Punkt 759) | `app/src/components/Geraeteliste.tsx` + `lib/geraetefilter.ts` – eine Zeile je Gerät, ein Tipp öffnet die Kachel als Blatt im Anpassen-Zustand; bedient wird im Zimmer, hier wird verwaltet. **Kein** Kachelraster zurückholen |
| ein Gerät in ein Zimmer holen willst (Punkt 756) | im Zimmer über ··· → «Gerät hinzufügen»: `app/src/components/GeraeteHolen.tsx` + `holbareGeraete` in `lib/einrichten.ts` |
| einem Gerät sagen willst, was es ist (Punkt 757) | am Gerät unter «Was ist das?» – ohne Wahl schliesst der Hub aus dem Namen («K2 Plus» ist ein Drucker, «Monitore» ein Bildschirm; `art_aus_name`, Punkt 773), und eine Wahl gilt immer, auch «Wie gemeldet». Eine Steckdose, an der ein Drucker hängt, ist kein Licht: `hub/homepilot/core/geraeteart.py` (die Liste gilt, ein Test hält die der App gleich) + `app/src/lib/geraeteart.ts` |
| an den Raumkacheln arbeitest | `app/src/components/RoomCard.tsx` + `lib/raumkarte.ts`; Name und Zustand stehen auf dem Bild, darunter nur die Knöpfe, und wie viele Kacheln nebeneinander stehen, rechnet `raumSpalten` in `lib/raster.ts` (Punkt 762); die Fotos liegen im Hub unter `core/raumbilder.py` und `api/routes/raeume.py`. Bewegt sich etwas im Zimmer, steht ein Männchen hinter der Zustandszeile – Melder und Kameras zusammen in `lib/bewegung.ts`; eine Kachel bekommt ein Bewegungsmelder im Raum **nicht** mehr |
| Zigbee-Geräte anbindest | `hub/homepilot/integrations/zigbee2mqtt.py` – Übersicht in `docs/zigbee.md` |
| am Gäste-WLAN arbeitest | `hub/homepilot/core/wlanschein.py` + `api/routes/haus.py` + `app/src/lib/wlanaufkleber.ts` – Übersicht in `docs/gaeste-wlan.md` |
| dich fragst, warum nach einem Stromausfall alles Licht brennt | `hub/homepilot/core/stromrueckkehr.py` (erkennt den Kaltstart) + der Auslöser «Nach Stromausfall» in `core/automation.py` – was dann gilt, steht in einem Ablauf; den Blitz selbst verhindert die Einstellung am Gerät, und die stellt der Hub seit Punkt 630 (`set_power_on` in `zigbee2mqtt.py`, `hue.py`, `homematic.py`; App: Anpassen-Blatt und unter System der Knopf «Alle Lampen auf ‹wie vorher›», `components/StromausfallCard.tsx`) |
| an der Brandmeldeanlage arbeitest | `hub/homepilot/core/brandmelder.py` (was gilt) + `integrations/brand.py` (was geschieht) + `api/routes/brand.py`, App in `app/src/screens/BrandScreen.tsx` + `lib/brand.ts`. Rauch- und Gasmelder landen von selbst darin; sie löst **immer** aus, scharf oder nicht – die Alarmanlage kennt Betriebsarten, Feuer nicht |
| an der Konsolenzeit der Kinder arbeitest (Punkt 748) | Regeln rein in `hub/homepilot/core/konsolenzeit.py`, Uhr und PS5-Abschalten in `core/konsolenwache.py`, Routen in `api/routes/konsolenzeit.py`; App in `app/src/screens/family/konsolenzeit.tsx` + `lib/konsolenzeit.ts`, eingehängt in `screens/family/kindseite.tsx`. Das Kind meldet sich mit «Ich spiele jetzt» an - der Hub weiss nicht, wer am Controller sitzt; gezählt wird gemeinsam über alle Konsolen. Die Switch läuft über Nintendos Kindersicherung (`integrations/nintendo.py`, `docs/nintendo.md`) - der Hub kann sie nicht ausschalten, er stellt die Höchstzeit. Übersicht und Grenzen: `docs/konsolenzeit.md` |
| am Beamer-Ambiente arbeitest (Punkt 749) | Regeln rein in `hub/homepilot/core/beamer.py`, Dienst (Start, Sleep-Timer, Wachhund, Reset) in `core/beamerdienst.py`, ADB in `integrations/xgimi_adb.py`, Routen in `api/routes/beamer.py`; App: Reiter in `app/src/screens/BeamerScreen.tsx` + `screens/beamer/`, Szenenkatalog und Perspektive rein in `lib/beamer.ts`, die Zeichenmaschine in `app/src/beamer/` (echte Aufnahmen als Video unter der Leinwand: `film.ts`, YouTube-Adressen im eingebetteten Player: `youtube.ts`; der Abschnitt dazu im Reiter: `screens/beamer/aufnahme.tsx`), die Vollbild-Seite `/beamer-display` in `screens/BeamerDisplay.web.tsx` (in `App.tsx` an der Adresse entschieden). Die Szenen kennt **nur die App** - der Hub prüft die Form, nicht den Inhalt. Gezeichnet sind sie nur als Ersatz: «Echt» sieht eine Szene erst mit einem gefilmten Video aus, das der Hub von einer Adresse lädt (`medium_laden`) - im Repo liegen keine Videos. Von YouTube holt er die ersten Minuten mit `yt-dlp` (`integrations/youtube.py`); geht das plötzlich nicht mehr, hat YouTube `yt-dlp` ausgesperrt, und ein «Update» holt die neuste Fassung. Die Bildwerte des XGIMI sind Befehlslisten, die man in der App einträgt, keine festen Schlüssel: `docker exec homepilot-hub python -m homepilot.xgimicheck --merken` / `--vergleich` findet sie. **Einschalten kann der Hub den Beamer nicht** (Punkt 753): Ausgeschaltet ist ein XGIMI nicht im Netz, er hört nur auf das Bluetooth-Signal seiner Fernbedienung - der Hub sagt das, wartet und startet die Szene, sobald der Beamer läuft; ein ESP32 als Wecker (Vorlage: `deploy/esphome/xgimi-wecker.yaml`, für den M5Stack ATOM U) lässt sich über `weck_adresse` anstossen. Über das HDMI-Kabel (CEC) weckt die PlayStation den Halo+ **nicht** - im Haus ausprobiert; stattdessen sieht der Hub zu: «Beamer einrichten» → «Mit der PlayStation einschalten» führt die Geräte, bei deren Einschalten er den Wecker anstösst (`weck_geraete`, `_aufwecken`). Die CEC-Schalter (`cec_stand`/`cec_befehle`) stehen daneben, für den laufenden Beamer. Übersicht, Einrichtung und was am Gerät noch ungeprüft ist: `docs/beamer.md` |
| an den Weihnachts-Szenen «Weihnachten» und «Bescherung» arbeitest (Punkt 798) | der Hub legt sie beim Start **einmal** an, sobald es das Gerät «Weihnachtsbaum» gibt: `hub/homepilot/core/weihnachtsszenen.py` (rein: `weihnachtsszenen`, `baum_finden`, `ablauf_finden`; Marker `weihnachtsszenen`). Baum und Abläufe werden am Namen **gesucht, nicht geraten**. Eine Szene kann seitdem einen **Ablauf** schalten: Schritt `automation_enable`/`automation_disable` mit Name oder Kennung in `entity_id` (`ABLAUF_BEFEHLE` in `core/szenenausgang.py`, `AutomationEngine.ablauf_stellen`); Der Ausgang («Alles ausschalten») nimmt ihn **nicht** zurück, der Rückweg (Stand von vorhin) schon - ein Ablauf steht dort als Eintrag der Art «ablauf» (`_ablauf_eintrag` in `core/scenes.py`, Punkt 799). Die Weihnachts-Szenen bleiben aktiv und stellen beim zweiten Druck Licht, Abläufe, Musik und die Lautstärke der Box wieder her (`wechselt_playlist`, `lautstaerke_rueckweg` in `core/szenenrueckweg.py`; bestehende Häuser: `weihnachtsszenen.nachruesten`). `play_playlist` nimmt zusätzlich `uri`, `repeat`, `volume`. Der Szeneneditor reicht Schritte ohne eigene Eingabe unverändert durch (`durchgereicht` in `app/src/lib/szenen.ts`) - **nicht** wieder fallen lassen, sonst verliert jedes Speichern die Wiederholung. **Ruhende Abläufe (Punkt 806):** Eine Szene hält einen Ablauf nur, solange sie gilt - `_ruhe_blick` in `core/scenes.py` stellt ihn nach zehn Minuten ohne Geltung auf den Stand von vorhin zurück (nur Abläufe, nicht die Lichter); der alte Rückweg bleibt beim erneuten Auslösen erhalten (`ablauf_rueckweg_behalten`). **Nicht** wieder einen Ablauf ausschalten, ohne dass etwas ihn zurückholt. Übersicht: `docs/weihnachtsszenen.md` |
| an den vier Abläufen fürs Büro arbeitest (Punkt 769, 793) | «PS zocken», «Switch zocken», «Kino Büro» legt der Hub beim Start **einmal** selbst an: `hub/homepilot/core/spielszenen.py` (rein: `spielszenen`, `uebrige_lichter`); welche Lampen über die Sync Box laufen, liest er aus dem Entertainment-Bereich der Bridge (`bereich_lampen` in `integrations/hue.py`). Danach sind es gewöhnliche Szenen in `hub.data` - wer sie löscht, bekommt sie nicht wieder (`einmalig` in der Ablage). Die Switch kann der Hub nicht einschalten. Ein Szenensymbol mit «mdi:» davor kommt aus den MaterialCommunityIcons (`app/src/lib/szenensymbol.ts`, `components/SzenenSymbol.tsx`) - Szenensymbole **nur** über diese Komponente zeichnen. **Aktiv bleiben und beenden (Punkt 791):** Die Abläufe tragen `exit_mode: "off"` und ein «Danach» (5 s warten, Lampen der Sync Box aus, die Deckenleuchten an; `danach` in `spielszenen.py`); bestehende Häuser bekommen es einmal von `spielszenen.nachruesten` (Marker `spielszenen-buero-ausgang`), dazu die Szene «Arbeiten» des Nutzers. Der zweite Druck schaltet alles aus, was die Szene eingeschaltet hat (rein: `core/szenenausgang.py`, Dienst in `core/scenes.py`; Beamer und Konsole in den Standby, die Switch kann der Hub nicht ausschalten), und merkt sich mit einem Merker in `hub.data["scene_active"]`, dass die Szene läuft - verlassen ist sie erst, wenn kein Gerät mehr läuft und 180 s Anlauf und 60 s Leerdauer um sind; ein Wächter (`_waechter_blick` in `core/scenes.py`, nur solange eine Szene läuft) räumt den Merker auch ohne Frage auf. Ein Doppeltipp tut nichts (`busy`, 2 s Ruhe). Die gefüllte Anzeige steht an **jedem dauerhaften** Szenenknopf (`knopfLabel` in `lib/szenenzeile.ts`, auch in der Kinderansicht): wer einen neuen Szenenknopf baut, nimmt sie mit; Suchtreffer und Push-Knöpfe sind einmalige Griffe ohne Zustand. **Die vierte, «Spotify Büro» (Punkt 793):** `spotify_einrichten` legt sie einmal als Kopie von «Kino Büro» an (Marker `spielszenen-spotify-buero`, erst **nach** `nachruesten`, denn sie erbt den Ausgang; rein: `spotify_szene`) - Sync Box im Modus `music`, die Konsole nur `turn_on`; die Tastenfolge, die an der PS5 Spotify öffnet, erfindet der Hub **nicht**, der Nutzer trägt sie im Szeneneditor ein. Ob die PS5 den Start aus einer Hub-Sitzung zulässt, ist am Gerät noch ungeprüft: `docs/spotify-buero.md`. Übersicht, Zahlen und Grenzen: `docs/szenen-ausgang.md` |
| dich fragst, warum «Einschalten» an Beamer oder PlayStation nichts tut (Punkt 768) | der Hub klopft auch an ein Gerät, das schweigt: die Beamer-Kachel (Android TV) geht über den Bluetooth-Wecker des Beamerdienstes (`wecken_fuer` in `core/beamerdienst.py`, `_wecker` in `integrations/androidtv.py`), die PlayStation bekommt ihr Weckpaket gezielt und als Rundruf (`_wecken`, `RUNDRUF` in `integrations/playstation.py`). **Kein** Riegel «nicht erreichbar → gar nicht erst senden» vor einen Einschaltbefehl |
| an der Anbindung an Google Home arbeitest (Punkt 767) | `hub/homepilot/core/googlehome.py` (Übersetzung in Googles Schema, rein; die Schnittstelle `Haus` trennt sie von der Steuerung) + `core/googlehomedienst.py` (Kopplungscode, Tokens als Fingerabdruck in `google-home-token.json`) + `api/routes/googlehome.py` (`/oauth/authorize`, `/oauth/token`, `/smarthome` - die einzigen Pfade neben dem Push-Bild, die offen im Internet stehen) + `api/googleseite.py`; App: `components/GoogleHomeKopplung.tsx`. Google handelt als der Benutzer, der verknüpft hat (`handelt_als` in `api/server.py`). Schlösser und Alarmanlage gehen **nie** an Google. Die drei Geheimnisse stehen in der `secrets.env`; ohne sie gibt es die Pfade nicht. Jede Anfrage schreibt eine Zeile `google_home …` ins Log. Übersicht und Einrichtung: `docs/google-home.md` |
| an Jarvis arbeitest (Punkt 766) | `hub/homepilot/core/jarvis.py` + `core/jarvisdienst.py` + `api/routes/jarvis.py` - ein Sprachmodell mit dem Haus als Werkzeug; noch ohne Eingang ausser der Route, weil die Google-Lautsprecher ihr Mikrofon nicht herausgeben |
| am 3D-Haus arbeitest (Punkt 782) | NeonPlan 3D (fremd, MIT) liegt **unverändert** unter `hub/homepilot/haus3d/neonplan/` - keine Stelle darin ändern, nur als Ganzes auffrischen (`scripts/neonplan_holen.py`, Prüfsummen in `pruefsummen.json`, `HERKUNFT.md` daneben); was an der Oberfläche stört, löst die Brücke (`hub/homepilot/haus3d/bruecke.js`, `seite.html`), die sich ihr gegenüber als Home Assistant ausgibt. Hub: `core/haus3d.py` (Geräte und Dienste ↔ Home-Assistant-Form, rein), `core/haus3dplan.py` (Plan prüfen, feste Antworten, rein), `core/haus3dablage.py` (Ordner `haus3d` neben der Datendatei), `core/haus3ddienst.py` (`hub.haus3d`), `api/routes/haus3d.py` (`/haus3d/`, `/api/haus3d/stand`, `ruf`, `dienst`, `ws`). App: `screens/Haus3dScreen.tsx` und `.web.tsx` + `lib/haus3d.ts`. Vier Dinge gelten, je mit Tests festgehalten: **Bezahltes bleibt gesperrt** (`packs/list` leer, ehrliche Lizenzauskunft - nie ein Pack annehmen oder melden); **nichts verlässt das Haus** (Content-Security-Policy der Seite, keine Koordinaten in `hass.config`, Verweise nach aussen fragen zuerst); **geschaltet wird nur über die Befehlsroute der Kacheln** (Kindersperre, Raumschranke, Probierkonto, Protokoll - kein eigener Weg zu `dispatch_command`), Schlösser und Alarmanlage **nie**; **kein Token in einer Adresse** (Kopf der Anfrage, am WebSocket die erste Nachricht; die App übergibt im Fragment nur einen Einmal-Code - `core/haus3duebergabe.py`, `uebergabe`/`einloesen` in `api/routes/haus3d.py`; `einloesen` steht ohne Anmeldung offen, gehört aber **nicht** ins Internet). Ein fertiger Plan geht über den Knopf «Grundriss aus Datei einspielen …» unter dem leeren Haus (`dateiEinspielen` in `bruecke.js`; der Hub prüft «noch leer» selbst, Feld `nur_wenn_leer` - die mitgelieferte Oberfläche sendet es nie; die Form eines neuen Plans prüfen Hub `haus3dplan._gestalt` und Brücke `planGestaltSatz` **gleich**, ein Test hält sie gegeneinander). Der Grundriss einer Wohnung gehört **nie** ins Repo - es ist öffentlich. Auf iPhone und iPad öffnet das Haus im Browser - eine Ansicht in der App bräuchte ein natives WebView-Modul, also `runtimeVersion` und TestFlight. Zwei Schalter lassen die alte Ansicht unangetastet: «3D-Haus anzeigen» (je Person, `haus3dAus` beim Hub) und «Mit dem 3D-Haus öffnen» (je Gerät, `hausStart`, nur im Browser) - die Entscheidungen sind rein und stehen in `app/src/lib/haus3d.ts`, die Reihenfolge der Reiter in `lib/reiterordnung.ts`, der Rahmen, der nach dem ersten Besuch verborgen bleibt (sonst ginge das Speichern beim Reiterwechsel verloren), in `screens/dashboard/Haus3dBleibt.tsx`. Leuchten-Gruppen schalten Schloss und Alarmanlage nie mit (`never_switched` in `integrations/group.py`). **Eigene Erweiterungen** (Punkte 783-790, eigene Fassungen - die Bezahl-Erweiterungen von NeonPlan bleiben gesperrt und werden nie geladen, und ihre Namen stehen nirgends in einer Beschriftung): Wetterlage (`core/haus3dwetter.py`, `haus3d/wetter.js`), Kamerablick und «Zuletzt bewegt» (`core/haus3dkamera.py`, `kamera.js`), Bildschirmbild (`core/haus3dbildschirm.py`, `bildschirm.js`), Durchsage (`core/haus3ddurchsage.py`, `durchsage.js`), Klang (`core/haus3dklang.py` + `haus3dklangdienst.py`, `klang.js`) und «Musik folgt der Bewegung» (`core/haus3dfolgen.py` rein, `haus3dfolgendienst.py` mit Takt, `core/befehlsweg.py` als gemeinsame Schrittfolge der Befehlsroute). Alle hängen an der Bühnenhilfe `haus3d/buehne.js` (eine Schleife, Dock-Gruppe «HomePilot») und werden in `ERWEITERUNGEN` in `bruecke.js` und `EIGENE_SKRIPTE` in `api/routes/haus3d.py` angemeldet. Wer etwas sehen oder steuern darf, entscheidet **allein** `core/zugriff.py` (`urteil_steuern`, `urteil_sehen`, `kamerabild_erlaubt`, `urteil_durchsage`): Das Probierkonto sieht keine Kamerabilder, ein Kind nur die Kameras seiner Räume und keine Durchsagen, Gast und Kind starten keine Sender. Der Takt-Dienst der Musik schickt Befehle **nur** über `befehlsweg.befehl_ausfuehren` und prüft den Anleger bei jedem Sprung neu - ein Quelltext-Wächter hält fest, dass er nie `dispatch_command` ruft. Übersicht, Einrichten und Grenzen: `docs/haus3d.md` |
| an der Ortung (Akku, laufende Aktualisierung) arbeitest (Punkt 801) | App: `app/src/hooks/useOrtung.ts` (Hook, Schalter, Pause), die reine Regel und die Einstellungen der laufenden Aktualisierung in `lib/ortungsplan.ts` (`ortungsplan`, `STANDORT_ABLAUF`), der Meldeabstand in `lib/ortungsschritt.ts` (Punkt 794), das Laden der nativen Module in `lib/ortungsmodul.ts` (ersetzbar im Test), die Aufgaben im Hintergrund in `lib/ortungstask.ts`. Zwei Dinge laufen: die **Zonenüberwachung** (kostet kaum etwas, trägt Ankunft und Weggehen) und die **laufende Aktualisierung** (kostet Batterie, nur für die Entfernung zuhause; im Profil abschaltbar, iOS darf sie im Stillstand anhalten). **Nicht** `pausesUpdatesAutomatically` wieder auf `false` - der Erlaubnistext verspricht «im Stillstand misst die App nichts» |
| an dem Foto hinter der Startseite arbeitest (Punkt 800) | Hub: `hub/homepilot/core/hintergrundbild.py` (Datei im Ordner `hintergrund` neben der Datendatei - **nicht** in den Ordner der Zimmerfotos, deren Aufräumer sie wegwürfe, und **nie** ins Repo) + `api/routes/hintergrund.py`; App: `app/src/lib/hintergrundbild.ts` (rein), `components/HintergrundBild.tsx` (Schicht hinter «Start»), `components/Hintergrundwahl.tsx` (Wahl unter Erscheinungsbild). **Wie stark der Verlauf das Foto abdunkelt, wird je Design gerechnet** (`schleierDeckkraft`, Test vor einem weissen und einem schwarzen Foto für jede Palette) - keine feste Zahl und kein Eintrag je Design. Übersicht: `docs/hintergrundbild.md` |
| an der Musik arbeitest | `hub/homepilot/core/ton.py` + `core/musik.py` + `app/src/components/Musikzentrale.tsx` – Übersicht in `docs/musik.md` |

## Was nie ins Repository gehört

`hub/homepilot-data.json` enthält im Betrieb Benutzer **samt Tokens**,
Sitzungen und das Zugriffsprotokoll. Ebenso die Token-Dateien der
Integrationen (`*-token.json`), `hub/config.yaml`, `hub/secrets.env` und
`hub/matter/`. Alles steht in der `.gitignore` – prüf vor einem
`git add -A` trotzdem mit `git status`, was du wirklich mitnimmst.

## Ausliefern

Über den Update-Knopf in der App (System → Update). Er ruft
`deploy/rebuild-hub.sh` auf, das frisch klont, den Hub baut, die
Web-Fassung erzeugt und auf Wunsch den iOS-Build bei EAS anstösst.

Der Bau verwendet Schichten wieder (Punkt 770): Im `hub/Dockerfile`
und im Rezept für die App-Abhängigkeiten (`app_abbild` in
`rebuild-hub.sh`) stehen die Pakete **vor** dem Code. Wer dort eine
COPY-Zeile nach oben schiebt, macht jedes Update wieder minutenlang -
`hub/tests/test_abbild_schichten.py` hält die Reihenfolge fest. Am Ende
jedes Laufs steht «Dauer der Schritte»; wer etwas beschleunigen will,
liest zuerst dort. `HOMEPILOT_NO_CACHE=1` in der Zugangsdatei baut
einmal alles von Grund auf.

Zwei Dinge, die dabei überraschen:

- Das Skript **frischt sich selbst auf** – Änderungen daran greifen erst
  beim übernächsten Lauf.
- **`version` und `runtimeVersion` sind entkoppelt – und das ist der
  wichtigste Punkt hier.** Früher stand in `app/app.json`
  `runtimeVersion: {policy: appVersion}`: Die Laufzeit war die
  App-Version. Zusammen mit der Regel «bei jeder Auslieferung die
  Version hochzählen» hiess das, dass **jede** Auslieferung den
  OTA-Kanal kappte – eine nachgeladene Fassung erreicht nur Builds mit
  *derselben* `runtimeVersion`. Die Telefone blieben also nach jeder
  Lieferung stehen, bis jemand einen TestFlight-Build installierte, und
  die hochgezählte Versionsnummer täuschte dabei Aktualität vor. So
  gingen mehrere Lieferungen am Haus vorbei, ohne dass es auffiel: Der
  Hub war neu, die App nicht.
- Deshalb steht dort jetzt eine feste `runtimeVersion` (zurzeit `"8"`).
  Sie gehört zur **nativen** Hülle, nicht zur Auslieferung:
  - **`version` bei jeder Auslieferung hochzählen** – wie bisher. Sie
    ist die Nummer, die im App Store und in TestFlight steht, und sie
    beeinflusst OTA nicht mehr.
  - **`runtimeVersion` nur hochzählen, wenn sich nativ etwas ändert** –
    ein neues Expo-Modul, eine neue Berechtigung, ein neues
    Zweitsymbol. Und dann gehört ein TestFlight-Build dazu, sonst
    erreicht die neue OTA-Fassung niemanden.
  - Von `"2"` auf `"3"` ging es, als `expo-quick-actions` und
    `expo-audio` (Mikrofon für gesprochene Durchsagen) dazukamen. Wer
    ein natives Modul hinzufügt, ohne die Nummer zu erhöhen, liefert
    OTA eine Fassung aus, deren Modul in der Hülle auf dem Telefon gar
    nicht steckt – das fällt erst auf, wenn jemand die Stelle antippt.
    Von `"4"` auf `"5"` ging es genau wegen dieses Fehlers: Die
    Widget-Ablage (`ExtensionStorage` aus `@bacons/apple-targets`) kam
    ohne Erhöhung dazu; die Telefone bekamen OTA eine App, deren
    Widget-Sync still ins Leere schrieb, und «den neusten
    TestFlight-Build installieren» half nicht, weil es noch gar keinen
    Build mit dem Modul gab.
    Zwei native Module in einer Runde kosten dagegen nur *einen*
    TestFlight-Build; wer ohnehin einen braucht, nimmt anderes gleich
    mit.
    Von `"6"` auf `"7"` ging es für den Datei-Anhang der Gutscheine
    (`expo-document-picker`, Punkt 266) - und zwar erst, als beide
    Hälften fertig waren, **keinen Tag früher**. Der Sprung stand schon einmal eine Stunde lang im Repo,
    während das Modul noch gar nicht benutzt wurde; ein Bau lief
    gerade, nahm ihn über `HOMEPILOT_MERGE_ALL` mit herein und hätte
    eine OTA-Fassung veröffentlicht, die kein Telefon im Haus je
    bekommen hätte - für ein Feature, das es noch nicht gab. Daraus die
    Regel unter der Regel: Die Laufzeit steigt im selben Commit wie das
    Modul, das sie braucht, und erst wenn der TestFlight-Build
    unmittelbar folgt. Zwischen Erhöhung und Build ist das Haus von
    Nachladungen abgeschnitten, und diese Lücke gehört so kurz wie
    möglich.
    Von `"7"` auf `"8"` ging es für die Kassenansicht (`expo-brightness`,
    Punkt 532): Sie dreht die Helligkeit auf voll und hält den Bildschirm
    wach, solange der Code an der Kasse steht. Auch hier: im selben
    Commit wie das Modul, und der TestFlight-Build gehört direkt dahinter.
    Von `"5"` auf `"6"` ging es, als die Widget-Ablage zum **lokalen**
    Modul wurde (`modules/widget-ablage`): Das `ExtensionStorage`-Modul
    des Pakets kam in keinem EAS-Build je an – die Innenansicht der
    Widget-Einstellungen zählte 41 native Module, keines davon so
    genannt, während die lokalen Module in jedem Build stecken. Warum
    der Bau-Server genau dieses eine Fremdpaket auslässt, ist ungeklärt;
    die Ablage hängt seither nicht mehr daran.
- Damit das auch ankommt, steht in `app/eas.json` `appVersionSource` auf
  `local`. Vorher stand dort `remote`: Dann führt EAS die Version auf
  seinem Server und ignoriert die `app.json` – die dortige `0.7.0` ging
  ins Leere, gebaut wurde weiter `0.1.0`. TestFlight bot das nie an, weil
  eine kleinere Version kein Update ist, und meldete auch nichts: Der
  Build lag einfach unbeachtet da. `local` heisst: Es gilt, was im Repo
  steht.
- `autoIncrement` ist **aus**, und das mit Absicht. Es zählte die
  `buildNumber` in der `app.json` hoch – also in einer Datei, die hier
  aus einem frischen Klon stammt und nach dem Lauf weggeworfen wird. Die
  Erhöhung überlebte den Lauf nie: Jeder Build war wieder Nummer 2, und
  Apple wies ihn ab («The bundle version must be higher than the
  previously uploaded version: 2»).
- Stattdessen setzt `rebuild-hub.sh` die Nummer selbst, aus den
  **Minuten seit 1970**. Zuerst war es die Anzahl Commits – aber aus dem
  flachen Klon des Skripts (`--depth 50`) ist die keine feste Grösse:
  Wie viele Commits die 50 Schritte erreichen, hängt von der
  Verzweigungs-Topologie ab, und so folgte auf Build 928 ein Build 168,
  den TestFlight nie anbot, weil eine kleinere Nummer kein Update ist.
  Die Uhr kann nur vorwärts und bleibt noch Jahrzehnte unter Apples
  Obergrenze (2^31). Von Hand geht dasselbe mit
  `node scripts/set-build-number.mjs [zahl]` im Ordner `app/`;
  `npm run release:ios` ruft es von sich aus auf.
- Die `buildNumber` in der `app.json` ist damit nur noch ein Startwert.
  Sie mit einzuchecken ist nicht mehr nötig.
- Dasselbe gilt für `extra.commit` (Punkt 545): Im Repo steht dort
  `"unbekannt"`, und `rebuild-hub.sh` schreibt vor dem Bau den echten
  Stand hinein. Von dort wandert er in **beides** - in den iOS-Build und
  in die OTA-Fassung, weil `eas update` die Konfiguration in sein
  Manifest legt. Unter *System* steht er dann neben dem Stand des Hubs,
  und erst dieser Vergleich beantwortet die Frage, die der Hinweis
  «eine nachgeladene Fassung kann älter sein» jahrelang offen liess:
  *ist* sie es? Von Hand nichts daran ändern - ein eingecheckter Commit
  wäre nach dem nächsten Push eine Lüge.

Unter *System* zeigt die App, welchen Stand sie ausführt und ob er
mitgeliefert oder nachgeladen ist.

## Was als Nächstes ansteht

Die durchnummerierte Werkbank-Liste steht in **zwei** Dateien:

- `docs/werkbank.md` – was offen ist. Kurz genug, dass die Frage «was
  ist offen?» in dreissig Sekunden beantwortet ist.
- `docs/werkbank-archiv.md` – was erledigt ist, samt der Begründung,
  aus der es entstand. Dort wird nichts gelöscht: Die Begründung
  beschreibt den Fehlerfall, gegen den der Code heute geschützt ist.

Getrennt sind sie, seit die eine Datei viertausend Zeilen hatte, zu
neunzig Prozent erledigt (Punkt 505). Wer einen Punkt sucht, sucht in
beiden: `grep -n "^### 155\.\|^\*\*155\." docs/werkbank*.md`.

Ein Kommentar «Punkt NNN der Werkbank» im Code meint genau diese Nummer
– deshalb wird nie umnummeriert; Neues bekommt die nächste freie Nummer
(`python3 scripts/werkbank.py --zahlen` sagt, welche). Das gilt auch für
Nummern, die vergeben, aber nie gebaut wurden: Ein späterer «Punkt 273»
zeigte sonst auf etwas anderes als gemeint.

**Vor dem Vergeben einer Nummer nachsehen, was auf den anderen Zweigen
liegt** - `python3 deploy/zweige.py pruefen`. Die höchste Nummer in den
Dateien auf `main` ist nicht die höchste vergebene: Dreimal an einem
Abend haben Sitzungen unabhängig dieselbe nächste Nummer genommen -
erst die 421, dann 422/423, zuletzt der ganze Block 421-444. Jedes Mal
musste eine Seite nachträglich wandern, beim dritten Mal
vierundzwanzig Punkte samt 111 Kommentarzeilen in 52 Dateien.

Wenn es doch passiert: **Es wandert die Seite mit den wenigeren
Ankern**, und ihre Kommentare wandern mit - Zeile für Zeile aus dem
Diff des Zweigs gelesen, nicht über den ganzen Baum gesucht, sonst
trifft es, was zufällig dieselbe Zahl trägt.

**Ist ein Punkt gebaut, wandert er ins Archiv** – verschieben, nicht
kopieren. Sonst steht er in der einen Datei als offen und in der
anderen als erledigt, und beide sehen für sich richtig aus.
`scripts/werkbank.py` prüft das im Prüflauf mit.
