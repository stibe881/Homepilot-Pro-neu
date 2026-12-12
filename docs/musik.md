# Musik im Haus

Was der Hub mit Lautsprechern kann – und wo es steht.

## Die Kachel

Jeder Lautsprecher und jeder Fernseher ist eine Kachel mit Play, Pause,
Weiter, Zurück und einem Lautstärkeregler. Dazu, wo das Gerät es
hergibt:

- **Fortschritt und Restzeit.** Der Balken läuft in der App weiter,
  denn der Hub meldet sich nur bei Änderungen. Er ist griffig, wo sich
  springen lässt, und schmal, wo nicht.
- **Zufall und Wiederholung.** Bei Spotify und bei Cast, mit denselben
  Wörtern: aus, alles, ein Titel.
- **Was als Nächstes kommt** – eine Zeile auf der Karte, die ganze
  Liste beim Antippen.
- **Gruppe.** Eine Kachel, die in Wahrheit mehrere Boxen ist, sagt das.
  Dahinter steht die Lautstärke jeder einzelnen Box: Google stellt in
  einer Gruppe alle gleich laut, im Kinderzimmer darf es leiser sein.
- **Schlummer-Timer.** 15 bis 90 Minuten. Die letzten dreissig Sekunden
  blendet der Hub aus – Musik, die mitten im Takt abbricht, weckt eher,
  als dass sie einschlafen lässt.
- **Woanders weiterhören.** Umziehen kann nicht die Box, sondern der
  Player, der auf sie spielt (Spotify, Radio). Den sucht der Hub. Bei
  einer Box, auf die jemand direkt vom Handy castet, geht es nicht – und
  dann steht das da, statt dass nichts passiert.

## Boxen umbenennen

Auf der Lautsprecher-Seite (*Einstellungen → Lautsprecher*), der Stift
neben einer eingebundenen Box. Der Name gilt überall in der App –
Musikkarte, Boxenwahl, Durchsagen; leer speichern stellt den Netz-Namen
wieder her.

Umbenannt wird der **Anzeigename** der Entität, nicht die Box selbst:
Ihren Netz-Namen bekommt sie aus der Google-Home-App, und unter genau
dem kennt Spotify sie. Der Hub übersetzt deshalb an der Spotify-Grenze
in beide Richtungen (`integrations/spotify.py`, `uebersetzte_namen`) –
sonst fände «Musik dorthin» eine umbenannte Box nicht mehr. Radio
braucht keine Übersetzung: Es spricht die Boxen über ihre Kennung an.

## Die Karte «Musik im Haus»

Unter **Lautsprecher**. Sie beantwortet, was eine einzelne Kachel nicht
kann:

- Läuft irgendwo noch etwas? («Es läuft nichts» ist eine Antwort.)
- **Zuletzt gehört** – die letzten zwanzig Titel.
- **Favoriten.** Gemerkt wird die Quelle, nicht der Titel: der Sender
  oder die Playlist. Antippen spielt, lange drücken entfernt.
- **Nachtruhe.** Ein Lautstärke-Deckel zwischen zwei Uhrzeiten. Aus, bis
  du ihn einschaltest. Er greift überall – App, Ablauf, Szene – und nur
  dort, wo eine Zahl mitkommt: «Lauter» bleibt «lauter».
- **Beim Klingeln leiser.** An. Die Musik geht auf ein Viertel zurück,
  nie unter 5 %, und steht danach wieder, wo sie war.
- **Musikwecker.** Weckt mit einem Sender statt mit Piepsen und blendet
  ein.

## Lautstärke nach Tageszeit

Unter *Einstellungen → Lautsprecher* steht eine Liste: ab wann, wie
laut. Vier Stufen decken den Tag ab – morgens leise, tagsüber laut,
abends wieder leise, nachts fast aus. Die Stufe, die gerade gilt, ist
hervorgehoben.

**Für welche Boxen.** Die Kopfzeile eines Plans sagt es («Alle Boxen»,
«Nest Badezimmer und 2 weitere») und ist zugleich der Weg zur Auswahl:
antippen, Boxen anklicken. Wer die erste Box antippt, während «alle»
gilt, meint «nur diese» – nicht «alle ausser dieser».

Und wenn im Kinderzimmer andere Zahlen gelten sollen als in der Küche,
legt man einen **zweiten Plan** an; er startet mit den Boxen, die noch
keiner abdeckt. Zwei Pläne für dieselbe Box wären ein Widerspruch, den
der Hub nach der Reihenfolge auflöst – deshalb lässt die App ihn gar
nicht erst entstehen: Der Knopf erscheint nur, solange Boxen frei sind,
und bei mehreren Plänen lässt sich keiner mehr auf «alle» zurückstellen.

In der Auswahl steht **alles, was der Plan überhaupt stellen kann** –
Boxen, Lautsprechergruppen und Fernseher, jeweils beschriftet. Das ist
kein Zufall, sondern der Punkt: Hier lagen zwei Listen auseinander. Der
Hub stellte Gruppen mit, die App bot sie nicht zur Wahl an; wer «Haus
Musik» aus dem Plan nehmen wollte, fand sie nirgends.

Vorgewählt sind Boxen und Gruppen, **nicht** die Fernseher: Ihre
Lautstärke gehört zum Bild und nicht zur Tageszeit. Wer sie trotzdem
nach der Uhr stellen will, tippt sie an – dann gilt es.

Ein Android TV steht gar nicht in der Liste. Er kennt nur «lauter» und
«leiser» und keinen festen Wert; was er nicht kann, wird auch nicht
angeboten.

Der Plan gilt für den **Ruhezustand** einer Box. Das ist der springende
Punkt: Wie laut es ist, während jemand zuhört, entscheidet der Mensch
mit dem Regler – nicht die Uhr. Der Plan sagt nur, wie laut die Box
sein soll, wenn sie das nächste Mal etwas von sich gibt.

Daraus folgen drei Dinge:

- **Beim Stufenwechsel wird gestellt** – aber nur bei Boxen, auf denen
  nichts läuft. In eine laufende Wiedergabe hineinzustellen, ist ein
  Eingriff, kein Grundwert.
- **Endet die Wiedergabe, gilt der Sollwert der jetzigen Zeit.** Nicht
  der Wert vom letzten Stufenwechsel: Läuft das Radio von sieben bis
  elf, gilt beim Ausschalten der Tag-Wert und nicht der Morgen-Wert,
  den die Box vor vier Stunden verpasst hat.
- **Nach einem Neustart ebenso.** Eine stille Box auf einem Wert, den
  niemand mehr kennt, ist genau der Zustand, den der Plan abschafft.

Zwischen zwei Stufenwechseln lässt der Plan die Boxen in Ruhe – wer um
elf von Hand lauter dreht, hat bis zwanzig Uhr seine Ruhe. Sonst zöge
der Plan jeden Handgriff innerhalb einer Minute wieder zurück.

Um Mitternacht wird nicht gerechnet, sondern umgeschlagen: Steht die
letzte Stufe auf 23:45, gilt sie bis zur ersten des nächsten Tages.

Fernseher stehen aussen vor: Ihre Lautstärke gehört zum Bild, nicht zur
Tageszeit.

**Braucht es dafür Abläufe?** Nein – der Plan ersetzt sie. Vier Abläufe,
die alle dasselbe tun und sich nur in einer Zahl unterscheiden, sind
genau die Arbeit, die der Hub selbst erledigen kann. Wer trotzdem einen
Ablauf schreibt, der die Lautstärke stellt, bekommt dieselbe
Rücksicht: Läuft auf der Box gerade etwas, wird der Wunsch gemerkt und
nachgereicht, sobald die Wiedergabe endet (Schalter «Abläufe stellen
eine spielende Box erst um …»). Deckt ein Tagesplan dieselbe Box ab,
gewinnt er – er kennt den Sollwert der jetzigen Zeit, der gemerkte
Wunsch nur den von damals.

## Der Ein/Aus-Knopf auf der Boxenkachel

Unten rechts auf jeder Kachel, wie überall sonst. Bei einer Box heisst
er wirklich «aus»: Die Sitzung wird beendet, nicht nur angehalten –
danach steht die Box frei da. Pause allein hält den Empfänger besetzt,
und vom Telefon aus weckt ihn jeder Handgriff wieder auf.

Ist die Box pausiert, spielt derselbe Knopf weiter. Läuft gar nichts,
steht dort kein Knopf: Auf einer leeren Box gibt es nichts zu starten.

## Durchsage und Sprachnotiz

Die Durchsage-Kachel auf der Startseite schickt einen Satz auf die
Boxen: antippen, Satz wählen, fertig. Der Hub spricht ihn vor (gTTS oder
Piper, siehe `docs/integrationen.md`).

Daneben steht ein **Mikrofonknopf**: statt zu tippen, spricht man den
Satz selbst. Antippen startet, antippen beendet und schickt – die
laufende Sekundenzahl steht im Knopf, damit man sieht, dass das Mikrofon
wirklich läuft. Nach einer Minute stoppt die Aufnahme von selbst.

Das ist oft der schnellere Weg («Levin, in fünf Minuten gehen wir» ist
schneller gesagt als getippt) und der persönlichere: Aus der Box kommt
eine Stimme, die im Haus jemandem gehört.

**Den Knopf gibt es überall** – im Browser, auf dem Wandpanel und in der
App auf Telefon und iPad. Beim ersten Druck fragt das Telefon einmal
nach dem Mikrofon.

Lange gab es ihn nur im Browser, und das aus einem guten Grund:
Aufnehmen braucht in der App ein natives Modul, und ein neues Modul
heisst eine neue `runtimeVersion` – die kappt den OTA-Kanal für alle
Telefone, bis jemand einen TestFlight-Build installiert (siehe
CLAUDE.md, «Ausliefern»). Ein hoher Preis für eine Kleinigkeit. Bezahlt
wurde er dann für etwas anderes (`expo-quick-actions` kam als natives
Modul dazu und machte den Build ohnehin fällig); in derselben Runde
kostete das Mikrofon nichts mehr extra. Seither steht die
`runtimeVersion` auf `"3"`.

Der Hub wandelt die Aufnahme nicht um, er reicht sie durch und nennt der
Box den richtigen Typ. Aus dem Browser kommt WebM/Opus, vom Telefon AAC
in einem MP4-Rumpf – Google-Cast-Geräte spielen beides. Ältere Boxen
wollen MP3 oder WAV; was eine Box nicht spielt, steht als Fehler in der
Rückmeldung.

## Was der Hub selbst tut

- Nach einer **Durchsage** stellt er die Lautstärke zurück und nimmt die
  Musik wieder auf. Vorher blieb die Box auf der Lautstärke der Ansage
  stehen.
- Beim **Klingeln** dämpft er (siehe oben) – ausgelöst an derselben
  Stelle, an der auch die Push entsteht, also nach der Sperrfrist.
  Zweimal klingeln heisst nicht zweimal leiser.

## In einem Ablauf

Der Schritt heisst **Musik** und kann fünf Dinge:

| `do` | Was passiert | Braucht |
| --- | --- | --- |
| `pause_all` | Pause auf jeder Box, auf der etwas läuft | – |
| `favorite` | Einen Favoriten abspielen | `favorite` (Name), optional `device` |
| `sleep` | Schlummer-Timer stellen | `entity_id`, `minutes` |
| `fade` | Leise starten und hochziehen | `entity_id`, `volume` |
| `night` | Nachtruhe ein- oder ausschalten | `on` |

```yaml
- alias: Alle weg – Ruhe im Haus
  trigger: {platform: state, entity_id: person.alle, to: away}
  action:
    - {type: music, do: pause_all}
```

Ein Favorit, den es nicht mehr gibt, hält den Ablauf nicht an – er
hinterlässt eine Zeile im Protokoll. Ein umbenannter Sender soll nicht
dazu führen, dass danach das Licht nicht mehr ausgeht.

## Im 3D-Haus

Wer das 3D-Haus im Browser offen hat, sieht über jeder spielenden Box eine Karte
mit Zurück, Pause, Weiter und Lautstärke und kann im Blatt «Klang» Sender und
Playlists starten (Besitzer und Bewohner; Kinder und Konten mit Raumschranke
nur die Tasten - auch wenn ein Zuspieler in einem ihrer Zimmer steht). Ohne Cover - statt dessen der Anfangsbuchstabe; die Tasten gehen
über dieselbe Befehlsroute wie die Kachel, Sender und Playlists über die
Zuspieler Radio und Spotify. Übersicht und Grenzen: `docs/haus3d.md`, Abschnitt
«Klang im 3D-Haus».

**Die Musik folgt der Bewegung** (Punkt 790): Ein Schalter an der aufgeklappten
Karte lässt den Hub eine Playlist oder einen Sender, die **der Hub selbst
gestartet hat**, auf die Box im Nachbarzimmer umziehen, wenn sich dort etwas
bewegt und es im Zimmer davor still wurde (Bewegung, nicht Personen; geschätzte
Zahlen, im Haus abzustimmen; nur im Speicher). Der Umzug stellt den Zuspieler mit
`play_on` um, über dieselbe Schrittfolge wie die Befehlsroute (Protokoll
«play_on (folgt der Bewegung)»), und achtet die Ruhezeit. Seither wählt auch
`ton.traeger_fuer` den Träger nach der Regel von `haus3dklang.traeger_waehlen`
(nur spielende Zuspieler; zwei oder keiner = keiner): **Eine pausierte Wiedergabe
lässt sich darum nicht von Hand auf eine andere Box umziehen**, und bei zwei
spielenden Zuspielern merkt sich die Durchsage keinen Träger. Regel, Rechte und Grenzen:
`docs/haus3d.md`, Abschnitt «Musik folgt der Bewegung im 3D-Haus».

## Wo es im Code steht

| Was | Wo |
| --- | --- |
| Einblenden, dämpfen, deckeln, umziehen | `hub/homepilot/core/ton.py` |
| Favoriten, Verlauf, Schlummer, Wecker | `hub/homepilot/core/musik.py` |
| Die Routen dazu | `hub/homepilot/api/routes/medien.py` |
| Fortschritt rechnen | `app/src/lib/fortschritt.ts` |
| Was läuft im Haus | `app/src/lib/hausmusik.ts` |
| Die Karte | `app/src/components/Musikzentrale.tsx` |
| Die Kachel-Zugaben | `app/src/components/entity/medienextras.tsx` |
| Der Musik-Schritt im Ablauf | `hub/homepilot/core/automation.py` (`_musik`) + `app/src/screens/automations/` |
