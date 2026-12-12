# 3D-Haus

Das Haus als Modell zum Drehen: Zimmer, Wände, Fenster und Möbel, und
darin die Geräte an ihrem Platz. Ein Tipp auf die Lampe schaltet sie,
senkrecht wischen dimmt oder fährt die Store.

Die Oberfläche ist **NeonPlan 3D** von Mastershort
(<https://github.com/mastershort/neonplan3d>, MIT-Lizenz), Fassung 4.1.2 -
unverändert, vom Hub selbst ausgeliefert. Im Bündel stecken three.js (MIT)
und Lit (BSD-3-Clause); ihre Lizenztexte liegen in
`hub/homepilot/haus3d/DRITTE-LIZENZEN.txt`. Gebaut wurde sie für Home
Assistant; der Hub gibt sich ihr gegenüber als einer aus. Deshalb steht
auf ihren Knöpfen «Home Assistant» und «Bereich»: gemeint sind **dein Hub**
und **deine Zimmer**. Geschrieben ist dort mit «ß».

## Wo es steht

| Wo | Was man sieht |
| --- | --- |
| Browser und Wandpanel, ab 700 Punkten Breite | der Reiter **3D-Haus** (Würfel) in der Leiste, zwischen Familie und Beamer; das Haus steht im Reiter |
| schmaler Bildschirm | Einstellungen → «Haus bedienen» → **3D-Haus** |
| iPhone und iPad (die App) | dieselbe Stelle; das Haus öffnet **im Browser** - siehe «Grenzen» |
| direkt | `http://<hub>/haus3d/` |

Gäste und Geräte im Kindermodus haben den Reiter nicht. Wer vorher als
Besitzer dort war und sich als Gast anmeldet, landet auf der Startseite,
nicht im Haus («Da weitermachen, wo man war» merkt sich den Abschnitt am
Gerät, nicht an der Person - `hausAusweg` in `app/src/lib/haus3d.ts`).

## Anzeigen und Öffnen: zwei Schalter

Das 3D-Haus ersetzt nichts: Start, Räume, Licht und die übrigen Ansichten
sind unverändert da, das Haus ist ein Reiter daneben. Zwei Schalter legen
fest, wie sehr man es sieht. Ab Werk ist «anzeigen» **an** und «damit
öffnen» **aus**: Das Haus ist ein Reiter, aber nichts öffnet darin. Mit
«anzeigen» aus und «damit öffnen» aus ist die App wieder genau so, wie sie
vor dem Haus war.

| Schalter | Gilt für | Wo | Was er tut |
| --- | --- | --- | --- |
| **3D-Haus anzeigen** | die Person, auf allen ihren Geräten | Einstellungen → Konto → Karte «Kacheln», bei der Reihenfolge der Reiter | Ausgeschaltet verschwindet der Reiter (und der Punkt auf dem Telefon) für diese Person; das Haus und sein Plan bleiben, den anderen ändert sich nichts. Der Schalter steht immer da, wo man ihn wieder findet, auch bei ausgeblendetem Haus. Er liegt beim Hub (`/api/prefs`, `haus3dAus`) |
| **Mit dem 3D-Haus öffnen** | dieses Gerät | Einstellungen → Konto → Karte «Fest montiert», unter «Grundriss-Ansicht» | Das Gerät macht im 3D-Haus statt auf der Startseite auf, und das Wandpanel kehrt nach drei Minuten Ruhe dorthin zurück. Der Reiter «Start» bleibt. Er liegt am Gerät (`HubSettings.hausStart`) und wirkt sofort |

«Mit dem 3D-Haus öffnen» gibt es nur, wo das Haus in der App selbst steht
- im **Browser**, wenn die App vom Hub ausgeliefert wird. Auf iPhone und
iPad, wo das Haus erst im Browser aufgeht, wird er gar nicht angeboten:
Dort in einer Karte zu starten, die einen anderen Browser aufmacht, hätte
keinen Sinn. Hat die Person das Haus ausgeblendet, steht der Schalter
ausgegraut da und das Panel bleibt auf der Startseite; im Kindermodus
gilt immer die Kinderseite (`hausHeimat` in `app/src/lib/haus3d.ts`).

Einen Haken gibt es: Wer das Haus ausgeblendet hat, sieht den Reiter beim
Kaltstart für eine bis anderthalb Sekunden, bis der Hub die Einstellung
liefert. Ein Zwischenspeicher am Gerät würde das verdecken - und damit
etwas, das der Person gehört, doch nur im Telefon ablegen
(`docs/einstellungen.md`). Das bleibt so.

Die Reihenfolge der Reiter gehört ebenfalls der Person. Das Blatt «Reiter
ordnen» zeigt nur, was am Gerät zu sehen ist; beim Speichern behalten die
nicht sichtbaren Reiter ihre Stelle (`reiterOrdnungMerken` in
`app/src/lib/reiterordnung.ts`). Wer am Telefon umordnet, wirft das
3D-Haus nicht aus der Reihenfolge, die er am iPad hat.

Im Browser steht das Haus in einem Rahmen. Er erscheint erst, wenn die
App mit dem Hub verbunden ist und der Hub gesagt hat, wer da ist; bei
einem Wackler der Verbindung bleibt er stehen, beim Abmelden geht er weg
(`rahmenFrei`). Der Editor speichert von selbst, oben rechts steht dann
«Gespeichert» - und zwar nach 700 Millisekunden Ruhe. Damit ein Wechsel
des Reiters in dieser Zeit nichts verschluckt, bleibt der Rahmen nach dem
**ersten** Besuch verborgen geladen (`screens/dashboard/Haus3dBleibt.tsx`,
`rahmenBleibt` in `lib/haus3d.ts`) und das Haus steht beim Zurückkehren
unverändert da; beim Verlassen gibt die App ein eben getipptes Feld ab,
damit auch dessen Eingabe zählt. Er verschwindet, sobald sich der Zugang
ändert (Abmelden, Benutzerwechsel), die Person das Haus ausblendet oder
es sie gar nicht gibt (Gast, Kindermodus); bis zum ersten Besuch lädt
nichts. Der verborgene Rahmen kostet Speicher und eine Leitung zum Hub,
aber keine Rechenzeit: gemessen null bis 0,3 Bilder je Sekunde.

Liegt der Hub hinter einem Proxy unter einem Pfad (`https://…/hub`), lädt
der Rahmen `<pfad>/haus3d/` (`hausRahmenAdresse`), nicht die Wurzel.

## Einrichten

Zeichnen muss man das Haus einmal selbst - den Grundriss kennt niemand
sonst. Dafür braucht es einen Zugang, der Geräte bearbeiten darf, und
einen PC oder das iPad; auf dem Telefon kann man ansehen und schalten.

1. 3D-Haus öffnen, oben **Editor** wählen.
2. **Etage hinzufügen** → **Leere Etage**, Namen geben.
3. Grundriss unterlegen: **Etagen-Einstellungen** → **Vorlage
   (Grundriss-Bild)** → **Bild wählen …** (PNG, JPEG oder WebP). Wer in
   HomePilot schon einen 2D-Grundriss hat, bekommt unter dem leeren Plan
   den Knopf «2D-Grundriss als Vorlage herunterladen».
4. Zuerst **Gerade ausrichten**, dann **Massstab mit Lineal**: zwei Punkte
   einer bekannten Strecke antippen, Länge in Metern eintragen. Erst
   danach zeichnen.
5. **Räume aus HA-Bereichen anlegen** legt je Zimmer des Hubs einen Raum
   an. Oder **Bauen → Raum** und das Bild nachfahren.
6. Raum antippen, **Bereich** wählen - das ist das Zimmer in HomePilot.
   Erst damit erscheinen seine Geräte.
7. **Bauen → Tür & Fenster**, auf die Wand tippen. Storen und Kontakte des
   Zimmers ordnet das Haus den Fenstern selbst zu; von Hand geht immer.
8. Weitere Etagen: **Etage hinzufügen**, **Höhe über Boden** einstellen
   (Keller: negativ).
9. Raum antippen → **Geräte** → **Platzieren**. Lampen werden zu
   Deckenleuchten; Geräte ohne Zimmer stehen unter **Ohne Bereich**.
10. Oben **3D**: Antippen schaltet, senkrecht wischen dimmt oder fährt die
    Store, lange drücken öffnet das Schnellmenü.
11. Stil: das Zahnrad neben der Versionsnummer. Qualität unter
    **Anzeige**: Auto, Tablet, Hoch.

Der Plan liegt beim Hub und speichert sich selbst; Stil, Qualität und
Blickwinkel merkt sich jedes Gerät für sich. Das Handbuch von NeonPlan
(<https://neonplan.app/de/anleitung/>) beschreibt den Editor im Einzelnen -
was dort von Home Assistant handelt, gilt sinngemäss für den Hub.

### Einen fertigen Plan einspielen

Wer den Grundriss schon als Datei hat - eine **Sicherung**
(`….neonplan.json` aus Einstellungen → Sicherung, auch mit Vorlage) oder eine
einfache **Plandatei** -, braucht den Editor nicht. Unter dem leeren Haus
steht der Knopf **Grundriss aus Datei einspielen …**; ihn sieht, wer
zeichnen darf, und nur, solange noch nichts gezeichnet ist. Er geht denselben
Weg wie «Komplett-Backup wiederherstellen» im Editor, nur ohne die drei
Schritte dorthin (Brücke: `dateiKnopfGetippt`, `dateiEinspielen` in
`bruecke.js`).

- **Die Datei bleibt auf dem Gerät.** Sie wird dort gelesen und geht nur an
  den eigenen Hub. Packs nimmt der Knopf nie mit. Dateien über 72 MB liest
  er gar nicht erst.
- **Eine Sicherung bringt ihre Vorlage mit** (Bilder bis 8 MiB je Bild, 200
  Bilder, 64 MiB zusammen), eine Plandatei hat keine: Dort steht die Vorlage
  auf «keine».
- **Er überschreibt nie einen Plan, in dem schon etwas steht.** Der Hub prüft
  das unter seiner Sperre selbst (Feld `nur_wenn_leer` bei
  `neonplan3d/backup/import`): Hat inzwischen ein anderes Gerät gezeichnet,
  steht «Inzwischen ist im Haus etwas gezeichnet - es wurde nichts
  eingespielt und nichts überschrieben», und nichts ist geändert. Die
  mitgelieferte Oberfläche von NeonPlan sendet das Feld nie; das Einspielen
  im Editor ersetzt weiter auch einen vollen Plan. «Eine Etage ohne Raum»
  zählt als leer.
- **Der Hub legt vor dem Einspielen immer einen Wiederherstellungspunkt
  an.** Wurde zwischen dem letzten Nachsehen und dem Einspielen doch noch
  etwas gespeichert (etwa eine Etage ohne Raum), sagt es die Bestätigung:
  «Zwischendurch wurde im Haus noch etwas gespeichert - dieser Stand ist
  jetzt ersetzt und liegt unter Einstellungen → Sicherung als
  Wiederherstellungspunkt.»
- **Was die Oberfläche nicht laden könnte, geht gar nicht erst hinaus.** Die
  Brücke prüft vor dem Senden dieselbe Form wie der Hub (siehe Grenzen) und
  sagt, wo es hakt: «Die Plandatei ist beschädigt - Etage 1, Raum 3: …». Ein
  Plan ohne Raum, eine zu grosse oder eine leere Datei gibt es als kurzen
  Satz, und am Plan ändert sich nichts. Im Editor gezeichnete Pläne gehen
  immer durch.
- **Bei einer Absage räumt er auf, bei Unklarem nicht.** Sagt der Hub klar
  nein, nimmt die Brücke die Bilder wieder weg, die sie eben abgelegt hat -
  ausser denen, die der jetzige Plan nennt (sie liest ihn vorher). Bleibt
  offen, ob der Hub angewendet hat (Netz weg, 5xx, unlesbare Antwort), steht
  «Der Hub hat nicht eindeutig geantwortet - ob der Grundriss angekommen
  ist, zeigt das Haus» und es wird nichts gelöscht: Ein Bild zu viel kostet
  nichts, eines zu wenig die Vorlage. Der Hub räumt Unbenutztes beim Start
  nach einem Tag selbst weg.
- **Fällt nur die Vorlage aus,** wird der Plan trotzdem eingespielt, und die
  Bestätigung sagt, dass sich die Vorlage über das Einspielen derselben
  Datei im Editor nachholen lässt (Einstellungen → Sicherung).
- **Zurück** geht es über Einstellungen → Sicherung → Wiederherstellungspunkt.
  Einen «Rückgängig»-Knopf gibt es nicht.

## Wer was darf

Der Hub entscheidet, nicht die Oberfläche:

- **Gäste** bekommen das 3D-Haus nicht (403, und der Reiter fehlt).
- **Alle anderen** haben das Haus. Der **Plan** gehört dem ganzen Haus:
  Was darin platziert und benannt ist - Zimmer, Möbel, der Platz der
  Geräte -, sehen alle, die das 3D-Haus haben, auch wenn jemand ein Gerät
  in der App nicht bedienen darf. **Bedient** wird nur, was der Person
  gehört: Der Hub schaltet auch hier nichts, was ihr die Kindersperre oder
  die Raumschranke verwehrt.
- **Zeichnen** darf, wer Geräte bearbeiten darf und kein Probierkonto ist.
  Alle anderen sehen den Editor gar nicht, und speichern kann für sie
  auch die Schnittstelle nicht.
- **Schalten** geht über denselben Weg wie ein Tipp auf die Kachel - mit
  Kindersperre, Raumschranke, Probierkonto und Eintrag im Protokoll.
- **Schlösser und die Alarmanlage** sind zu sehen, aber das 3D-Haus
  schaltet sie nie: «Schlösser und die Alarmanlage schaltet das 3D-Haus
  nicht - das geht in der App.» Eine Szene des Hubs, in der ein Schloss
  steckt, steht deshalb auch nicht zur Wahl.
- **Leuchten-Gruppen schalten Schloss und Alarmanlage nie mit.** Eine
  Gruppe, in der eines davon steckt, gab den Befehl vorher an alle
  Mitglieder weiter - und mit ihr hätte sich die Anlage aus dem 3D-Haus
  scharf stellen lassen. Das gilt hubweit, nicht nur hier
  (`never_switched` in `integrations/group.py`): Die Gruppe lässt Schloss
  und Anlage aus und schreibt eine Warnzeile ins Log; neu angelegte
  Gruppen lehnen sie als Mitglied ab (`api/routes/lightgroups.py`).

### Die Wege neben der Befehlsroute (Punkt 783)

Die Regeln oben galten lange nur für die Befehlsroute der Kacheln. Wer sie
umgehen wollte, nahm eine andere Route - gemessen: ein Gast stellte die
Lautstärke einer Box, die er nicht sah, über `/api/media/{id}/fade` von 35
auf 100; ein Kind sprach über `/api/broadcast` in fremde Zimmer; das
Probierkonto änderte wirklich und sah die Kameras; und ein Gast vergiftete
mit einem fremden Host-Kopf die Adresse, unter der die Boxen später den Ton
laden. Seit Punkt 783 fragen alle diese Wege dieselbe Stelle,
`hub/homepilot/core/zugriff.py` (rein, getestet; die Befehlsroute selbst
benutzt sie auch, ein Test hält die Gleichheit fest):

- **Einblenden, Umzug einer Wiedergabe, Schlummer-Timer, Wecker, Favorit
  starten:** Die Box muss sichtbar sein (Raumschranke, Gast-Freigabe) -
  sonst dieselbe 404 wie bei der Befehlsroute; ein Umzugsziel und das
  Ziel eines Favoriten ebenso. Das Probierkonto wird angenommen, steht im
  Zugriffsprotokoll («… (Testmodus)») und erreicht keine Box. Die
  Gruppenmitglieder (`/members`) sieht nur, wer die Box sieht. Radio und
  Spotify haben keinen Raum: Wer eine Raumschranke hat, startet damit
  keinen Sender und keine Playlist. Beim Favoriten-Start kommt zuerst die
  Frage «sieht diese Person den Favoriten?»: Ein unsichtbarer und ein
  unbekannter Favorit sind beide dasselbe 404 (sonst verriete der
  Unterschied, dass es die Kennung gibt). Auch das Probierkonto bekommt am
  Wecker bei einer falschen Uhrzeit dasselbe 400 wie ein echtes Konto.
  **Wecker stellen und löschen gehen den Weg der Box**, nicht den der
  Einstellungen: Ein Gast mit Freigabe für eine Box darf dort einen Wecker
  stellen und löschen, genau wie die Befehlsroute ihn die Box bedienen lässt.
- **Die Einstellungen der Musik fürs ganze Haus** (Nachtruhe, Lautstärkeplan,
  Favoriten anlegen und löschen, **Senderliste von TuneIn**): Sie gehören
  keiner Box, also gilt eine eigene Frage
  (`zugriff.urteil_haus_einstellung`). **Ein Gast ändert nichts daran**
  (403, «Die Einstellungen der Musik ändern die Hausbewohner.»; an der
  Senderliste «Gäste können die Senderliste nicht ändern»); das
  **Probierkonto** wird angenommen und ändert nichts (`sandbox: true`, ein
  falscher Favorit oder ein Sender ohne Namen scheitert trotzdem mit 400).
  Kinder dürfen wie bisher. Listen und Löschen folgen der Sichtbarkeit:
  Favoriten, Wecker, der Verlauf und die wartenden Lautstärkewünsche
  (`pending` in `/api/media/settings`) nennen nur Boxen, die diese Person
  sieht; ein Wecker oder Favorit einer unsichtbaren Box lässt sich weder
  löschen noch per `id` überschreiben (404). **Der Lautstärkeplan**
  nennt in seinen Plänen (`entities`) Boxen und wird als Ganzes ersetzt:
  Lesen zeigt einem Konto mit Raumschranke nur die sichtbaren Boxen (ein
  Plan, dessen Boxen es alle nicht sieht, fehlt; ein Plan ohne Nennung
  gilt allen Boxen und bleibt), und **Stellen** dürfen nur Konten, die das
  ganze Haus haben (403 sonst, auch für das Probierkonto mit Raumschranke).
  Ein gefilterter Plan, den ein solches Konto zurückschriebe, löschte sonst
  die ausgeblendeten Boxen aus dem Plan des ganzen Hauses - und über einen
  fremden Eintrag liesse sich die Lautstärke fremder Boxen einstellen. Ein
  Kind ohne Raumliste hat das ganze Haus und stellt ihn wie bisher.
- **Die Klingelton-Probe** (`POST /api/push/doorbell-sound/test`) fragt die
  Durchsage-Stelle: Gast und Kind 403, eine fremde oder unbekannte Box 404,
  das Probierkonto wird angenommen und spielt nichts. Ohne Angabe gilt die
  gespeicherte Wahl - auch die wird geprüft. Sie spielte bis dahin Ton und,
  bei eingeschalteter Ansage, den gespeicherten Satz auf jeder Box des
  Hauses, für jedes angemeldete Konto.
- **Der Probealarm der Brandmeldeanlage** (`POST /api/brand/probealarm`) ist
  eine Taste, keine Rauchmeldung: Er weckt das ganze Haus (Push an alle,
  Durchsage auf allen Boxen, die eingestellten Schaltbefehle ohne
  Kindersperre) und verlangt deshalb ein Hausbewohner-Recht
  (`edit_devices`); Gast und Kind bekommen 403, das Probierkonto wird
  angenommen und löst nichts aus. **Bewusst offen bleibt** der echte Fall:
  Quittieren, Stummschalten und die Melder selbst hängen an keiner Rolle.
- **Durchsagen** (getippt, gesprochen, aufs Band, **Küchen-Timer, Jarvis**):
  **kein Gast, kein Kind** (403, «Durchsagen machen die Hausbewohner.»);
  wer eine Raumschranke hat, erreicht nur die sichtbaren Boxen - eine
  fremde Box ist ein 404, «alle Boxen» heisst dann «alle sichtbaren» und
  nie eine leere Liste (die die Sprachausgabe als «alle» läse). Das
  **Probierkonto** macht keinen Ton und ruft keine Box an: «Testmodus: Die
  Durchsage wurde nicht gemacht.» (`sandbox: true`, `sent: []`); die Boxen
  werden **vor** dem Testmodus geprüft, eine fremde Box ist für das
  Probierkonto dasselbe 404 wie für ein echtes Konto mit derselben
  Schranke. Ins Zugriffsprotokoll kommt, wer welche Box angesprochen hat -
  **nie der Text**, und nur nach dem Erfolg (oder im Testmodus), nur die
  genannten Boxen. Der **Küchen-Timer** hat einen frei wählbaren Text, der
  beim Ablauf auf den Boxen klingt: Er spricht nur, wenn der Starter
  durchsagen darf (`sprechen` im Eintrag; auf den Boxen, die er erreicht),
  sonst bleibt es bei der Push an alle; das Probierkonto startet gar keinen
  Timer (angenommen, nicht gestellt). `sprechen` und `ziele` (Kennungen der
  Boxen) bleiben im Hub und in der Datendatei: Die Antworten der Routen
  (`/api/timers`) geben sie nicht heraus, ein Gast sähe sonst Boxen, die für
  ihn unsichtbar sind (`timers.oeffentlich`). Timer aus der Zeit vor der Regel
  laufen weiter wie bisher. **Jarvis** fragt für sein Werkzeug «durchsage»
  und für die Box, auf der die Antwort klingen soll (`lautsprecher`),
  dieselbe Stelle: Kind und Gast bekommen die Antwort in der App
  (`sprechfehler`), nicht aus der Box. Brand und Alarm rufen die
  Sprachausgabe weiter selbst und laufen an alledem vorbei: Eine
  Rauchmeldung hängt an keiner Rolle. Der Schalter «Kinder dürfen
  Durchsagen machen» (Standard aus, dann nur eigene Zimmer und nur feste
  Sätze) gibt es seit Punkt 788 im Blatt des 3D-Hauses (siehe «Durchsage im
  3D-Haus»); er gilt in `durchsage_urteil` (`routes/haus.py`) für den
  3D-Weg und die Durchsage-Kachel gleich. **Noch offen** an den anderen zwei
  Stellen: der Timer-Start dort und die zwei Aufrufe in `routes/jarvis.py`
  fragen weiter «Kinder nicht» und kennen den Schalter nicht.
- **Die Adresse der Boxen** (`hub_base`) stammte aus dem Host-Kopf jeder
  Anfrage - den schreibt der Absender. Jetzt merkt sich der Hub eine
  Adresse nur noch **vom Besitzer** (kein Probierkonto) und nur, wenn sie
  eine **Heimnetz-Adresse** ist (private und VPN-Adressen, `.local` und
  Verwandte, die festen Einzelnamen `homepilot`, `homepilot-hub`, `hub`,
  `raspberrypi` und der Rechnername des Hubs) oder die in `push.public_url`
  eingestellte (`say.adresse_lernbar`). **Nicht** gelernt werden beliebige
  Einzelwörter (Wurzelnamen wie `ai` lösen im Netz auf; `134744072` und
  `0x08080808` liest ein Browser als 8.8.8.8), `localhost` und andere
  Schleifenadressen (keine Box erreicht den Hub dort, und sie überschrieben
  eine gute Adresse, sobald der Besitzer die App über `localhost` öffnet)
  und Link-Local (169.254.x.x, fe80::). Auch die Adresse *einer* Durchsage
  kommt nur aus der Anfrage, wenn sie so taugt, sonst aus der gemerkten.
  Eine schon eingeschleuste oder nicht mehr taugliche Adresse in der
  Datendatei gilt beim Lesen nicht (Warnzeile im Log, **einmal je
  Adresse**); nur eine gemerkte Schleifenadresse bleibt lesbar, damit
  Aufbauten, in denen die Boxen auf demselben Rechner laufen, weiter
  rechnen. **Gelernt wird** beim Öffnen der App (`/api/me`), bei einer
  Durchsage, einer Aufnahme fürs Band, einem Timer und im Beamer-Reiter -
  immer nur vom Besitzer. Wer den Hub nur über einen **öffentlichen Namen**
  (DynDNS, MagicDNS) bedient oder unter einem Einzelnamen erreicht, der nicht
  in der Liste steht, **setzt `push.public_url`**: Sonst bleibt der Hub ohne
  Adresse, und Alarm-Countdown, Klingelton, Heimgruss und Timer-Durchsage
  melden «Adresse unbekannt». Auch mit `push.public_url` kennt der Hub die
  Adresse erst, wenn der Besitzer die App einmal darunter geöffnet hat: Die
  Einstellung macht eine Adresse nur *lernbar*, sie ersetzt das Lernen nicht.
  **Gelernt wird nichts Schlechteres, als schon gemerkt ist**
  (`say.adresse_rang`: Heimnetz vor `push.public_url` vor VPN): Öffnet der
  Besitzer die App unterwegs über Tailscale (`100.x`), bleibt die
  Heimnetz-Adresse stehen - die Boxen zuhause erreichen die VPN-Adresse nicht,
  und Klingelton, Heimgruss und Alarm-Countdown blieben still, bis wieder
  jemand im Heimnetz öffnet (gemessen: LAN, VPN, LAN, VPN schrieb viermal
  `hub_base`). Nach dem Einspielen dieser Änderung im Haus
  einmal prüfen, ob die gemerkte Adresse noch gilt (Log: «Gemerkte
  Hub-Adresse … gilt nicht»); die App im Heimnetz zu öffnen genügt.
- **Kamerabilder** (Standbild, Aufnahme, Livebild samt Häppchen, Clip-Archiv,
  **archivierte Standbilder** des Alarms und der Abläufe): **das Probierkonto
  sieht keine** (404, «Im Testmodus zeigt der Hub keine Kamerabilder.» an den
  Livebild-Wegen), auf allen Wegen, über eine Funktion
  (`zugriff.bild_sichtbar`: Probierkonto-Sperre plus die Sichtbarkeit der
  Kamera aus den Metadaten des Archivstücks, denn es überlebt seine Kamera).
  Das Ereignisblatt des Alarms listet Bilder und Clips nur, soweit die
  Kamera sichtbar ist; `/api/alarm/bild/…` und `/api/automations/bild/…`
  geben ein Bild nur heraus, wenn es das auch am Livebild gäbe - sonst 404,
  nicht vom «gibt es nicht» zu unterscheiden. Ein Bild ohne Metadaten gibt
  der Hub nicht heraus.
  Im **3D-Haus** gilt der Entscheid «Kind ohne Raumliste sieht keine Kamera»
  seit Punkt 786 (siehe «Kamerablick im 3D-Haus»). Auf den alten Wegen der
  App sieht ein Kind ohne Raumliste weiter alle Kameras - das verändert die
  Kacheln der Kinder und ist noch **nicht** geändert.
- **Die App** zeigt bei einem 404 mit Satz des Hubs («Diese Box kennt der Hub
  nicht», «Dieses Bild gibt es nicht mehr») diesen Satz; nur FastAPIs eigenes
  «Not Found» (eine Route, die es nicht gibt) bleibt bei «Ist er auf dem
  neusten Stand?» (`fehlerMeldung` in `app/src/api/client.ts`). Eine
  gespeicherte Boxenauswahl der App wird nicht an die sichtbaren Boxen
  gebunden - sie zeigt nun wenigstens den richtigen Grund.

## Was gesperrt bleibt

NeonPlan verkauft Erweiterungen (Kamera-Cockpit, Zeitreise, Energie Pro,
Möbel-Packs …). Der Reiter **Erweiterungen** und Schalter mit Schloss sind
Kaufangebote seines Autors. **HomePilot schaltet nichts davon frei**: Der
Hub meldet der Oberfläche keine Pakete und keine Lizenz, und er nimmt
auch keine an - ein Test hält das fest
(`hub/tests/test_haus3d_api.py`, `test_haus3d_paket.py`). Gekaufte
Pakete sind an eine Home-Assistant-Installation gebunden und laufen hier
nicht.

## Nichts verlässt das Haus

In `neonplan/` laufen drei Megabyte fremder Code mit den Rechten des
angemeldeten Benutzers. Zwei Dinge machen das verantwortbar:

- **Er ist, was er vorgibt.** Jede Datei trägt eine Prüfsumme
  (`hub/homepilot/haus3d/pruefsummen.json`), und ein Test vergleicht.
- **Seine Verbindungen gehen nirgends hin als zum Hub.** Die Seite trägt
  eine Content-Security-Policy, die Skripte und Verbindungen nur zur
  eigenen Adresse erlaubt (`fetch`, `sendBeacon`, `WebSocket`, Bilder und
  Vorabruf sind gesperrt - gemessen). Der Hub nennt der Oberfläche keine
  Koordinaten - die Funktion «Umgebung aus der Karte», die den Standort an
  einen fremden Kartendienst schickte, bleibt damit aus. Den Sonnenstand
  rechnet der Hub selbst. Verweise nach aussen (Shop, Handbuch, GitHub)
  öffnen erst nach einer Rückfrage, am Wandpanel gar nicht.

**Die Grenze dieser Zusage:** Die Policy hält Verbindungen auf, **nicht
das Wegnavigieren der Seite**. Gemessen (Chromium, Punkt 783): Ein
`location.href = 'http://fremd/…'` erreichte den fremden Server, mit den
Daten in der Adresse; eine Direktive `navigate-to` gibt es in keinem
Browser. Gegen Navigation hilft nur, dass der Code sie nicht tut. Darum
gilt: Keine Datei, die HomePilot selbst neben `neonplan/` schreibt, weist
der Seite eine Adresse zu (`location = …`, `location.href = …`,
`location.assign/replace(…)`); die einzigen zwei Ausnahmen sind die
Rückwege in die App in `zurueck()` von `bruecke.js`, beide auf feste
Ziele. Ein Wächter prüft das für jede eigene Datei unter `haus3d/` (rekursiv,
ohne `neonplan/`, mit jeder Endung ausser Stilen, Daten, Text, Schriften,
Bildern und Python - also auch `.cjs`, `.jsx`, `.ts`, `.htm`, `.svg` und Dateien
ohne Endung; `hub/tests/test_haus3d_waechter.py`). Er liest den Text
ohne Kommentare als Ganzes (mehrzeilige Zuweisungen und Code hinter einem
`/* … */` fallen auf) und meldet auch jedes Weiterreichen von `location`
(Alias, `Object.assign(location, …)`, Zerlegung, `location.assign` als Wert);
gelesen werden dürfen `href`, `pathname`, `search`, `hash`, `host`, `hostname`,
`origin`, `protocol`, `port` und `reload()`. **Ehrlich:** Das ist ein
lexikalischer Schutz vor Versehen, kein Beweis gegen Absicht - Regex-Literale,
dynamisch gebaute Namen (`window['loc'+'ation']`) und andere Wege der
Navigation (`window.open`, ein Formular, ein Anker mit `click()`) erkennt er
nicht; für NeonPlan selbst halten nur die
Prüfsummen und das Auffrischen von Hand die Linie - dort läuft fremder
Code, und ein künftiger Stand könnte navigieren. Die Anfangsadresse der
Seite fängt die Brücke ab (Verweise, `window.open`), Zuweisungen an
`location` lassen sich nicht abfangen. Was im Skriptraum der Seite liegt,
ist deshalb nicht «sicher vor Hinausreichen», sondern «ohne Verbindung
nach aussen und ohne Navigation in unserem Code» - das gilt für alles,
was später dazukommt (Kamerabilder, Belegung, was jemand hört).

Die **Rückfrage** vor einem Verweis nach aussen ist ein benannter Dialog
(die Frage als Name, die Adresse als Beschreibung): Er sperrt das Haus
dahinter, hält die Tab-Taste im Dialog und gibt den Fokus beim Schliessen
zurück. Führt der Verweis auf eine **Kaufseite** von mastershort.de (Shop,
Supporter-Pass, Konto), steht zusätzlich: «Achtung: Was man dort kauft
oder gratis holt, lässt sich in HomePilot nicht einspielen.» Die Pfade
stehen in `SHOP_PFAD` in `bruecke.js`; Datenschutzerklärung, Handbuch und
die Unterdomänen (`print.`, `neonplan3d.`) bekommen den Satz nicht. Wer
NeonPlan auffrischt und einen neuen Kauf-Verweis findet, trägt seinen
Pfad dort ein - sonst bleibt die Warnung aus.

Eine **Tafel** über dem Haus («Pause», «Hub nicht erreichbar», «Anmeldung
abgelaufen») sperrt das Haus darunter und nimmt den Fokus auf ihren Knopf;
im Rahmen der App sperrt sie nur und zieht nie Fokus aus der App. Tafel
und Rückfrage teilen sich einen Merker (`fokusMerken`, `fokusZurueck`):
Die Brücke gibt den Fokus zurück, sobald das Letzte über dem Haus weg ist.
Neue Schichten über dem Haus gehören in dieselbe Rechnung
(`sperrenSetzen`). Mit Tastatur und Chromium gemessen, nicht mit einem
Bildschirmleser auf iPhone oder iPad.

Das Token steht nie in einer Adresse: Die Seite schickt es im Kopf der
Anfrage und am WebSocket in der ersten Nachricht. Die App übergibt hinter
dem `#` auch kein Token, sondern einen **Einmal-Code**: Der Browser
schreibt eine Adresse samt Fragment in seinen Verlauf, und `replaceState`
säubert nur die Adresszeile - ein Token dort wäre ein fertiger
Anmelde-Link für die ganze API, der in der Adresszeile wieder vorgeschlagen
wird. Den Code holt die App vor dem Tipp (`POST /api/haus3d/uebergabe`,
nur für Bewohner); die Seite tauscht ihn beim Start gegen das Token
(`POST /api/haus3d/einloesen`, ohne Anmeldung, nur der Code im Körper). Er
ist 256 Bit lang, gilt genau einmal und zwei Minuten, liegt nur im
Arbeitsspeicher des Hubs (ein Neustart vergisst alle) und ein toter Code ist
kein Fehlversuch der Bremse - sonst sperrte ein aus dem Verlauf geöffneter
Reiter das Gerät aus. Im Verlauf steht danach eine Adresse mit einem
wertlosen Code (am laufenden Bild im Profil des Browsers nachgesehen:
Verlauf, Sitzungen, Nutzungsstatistik).

## Wenn etwas nicht geht

| Was dasteht | Was es heisst |
| --- | --- |
| «Der Hub muss zuerst aktualisiert werden.» | Die App ist neuer als der Hub - unter System ein Update anstossen. |
| «Kein Zutritt» / «Das 3D-Haus ist für Gäste nicht freigegeben.» | Ein Gast-Zugang. So gewollt. |
| «Öffne das 3D-Haus aus HomePilot.» | Die Seite wurde ohne Anmeldung geöffnet - über den Reiter oder die Karte in der App hineingehen. |
| «Verbindung zum Hub unterbrochen - neuer Versuch läuft …» | Der Hub startet gerade neu oder das WLAN ist weg. Das Haus bleibt stehen und verbindet sich von selbst. |
| «Schlösser und die Alarmanlage schaltet das 3D-Haus nicht - das geht in der App.» | So gewollt, siehe oben. |
| Das Bild bleibt leer, ein Hinweis nennt WebGL | Der Browser zeichnet kein 3D (sehr altes Gerät oder abgeschaltete Grafikbeschleunigung). |
| Ein Knopf fragt «… führt zu neonplan.app, ausserhalb des Hauses. Öffnen?» | Ein Verweis zum Handbuch oder Shop von NeonPlan. Nichts wird geladen, bevor man zustimmt. |
| «Das lässt sich von hier nicht schalten - es ist für dich nicht freigegeben, oder es ist nicht mehr da.» | Das Gerät gehört nicht zu den Zimmern der Person oder gibt es nicht mehr. Der Satz nennt es absichtlich nicht. |
| «Antwortet noch nicht - der Hub versucht es weiter.» | Das Gerät schweigt. Der Befehl bleibt unterwegs, die übrigen Geräte im selben Aufruf laufen. |
| «Die Ortung von Personen gibt es in HomePilot nicht.» | «Ortung einrichten» im Editor: Das braucht Home Assistant. |
| Unter dem leeren Haus: «Noch nichts gezeichnet - das kann, wer Geräte einrichten darf (im Testmodus nicht).» | Wer kein Gerät bearbeiten darf oder im Probierkonto ist, sieht den Editor nicht. |
| «Die Plandatei ist beschädigt - Etage 1, Raum 3: …» (mit «Am Plan hat sich nichts geändert.») | Die Datei ist von Hand verändert oder abgeschnitten: Ein Raum ohne Eckpunkte, eine Wand ohne Anfang, ein Möbel ohne Art. Der Knopf schickt sie nicht an den Hub, weil das Haus und der Editor daran abstürzten. |
| «Inzwischen ist im Haus etwas gezeichnet - es wurde nichts eingespielt und nichts überschrieben.» | Ein anderes Gerät war schneller. Die Datei lässt sich im Editor unter Einstellungen → Sicherung einspielen - das ersetzt den Plan, mit Wiederherstellungspunkt. |
| «Der Hub hat nicht eindeutig geantwortet - ob der Grundriss angekommen ist, zeigt das Haus.» | Ein Proxy oder das Netz hat die Antwort verschluckt. Das Haus zeigt, ob der Plan liegt; steht der Hinweis noch, noch einmal einspielen. |
| «Ein Bild wurde nicht abgelegt: …» | Die Vorlage fehlt, der Plan steht. Bei einem Netzfehler gilt der Satz zum Nachholen, bei einer Ablehnung des Hubs (zu gross, kein Bild) nicht. |

## Grenzen

- **iPhone und iPad:** In der App steht eine Karte, die das Haus im
  Browser öffnet. Für eine Ansicht *in* der App bräuchte es ein natives
  Modul (WebView) - das hiesse `runtimeVersion` hoch und ein
  TestFlight-Build. Bewusst nicht in dieser Runde.
- **Ein Plan.** Mehrere Gebäude («Grundrisse») nimmt der Hub nicht an.
- **Fenster schliessen oder neu laden.** Die Oberfläche speichert 700
  Millisekunden nach der letzten Änderung. Wer in dieser Zeit das Fenster
  schliesst oder neu lädt, verliert sie nicht mehr: Die Brücke nimmt das
  Haus beim Verlassen der Seite aus dem Dokument (nur dann sichert
  NeonPlan von selbst) und sendet das Speichern mit `keepalive`
  (gemessen: vorher kam die Änderung in 0 von 15 Fällen an, jetzt in 15
  von 15; im Rahmen der App 9 von 9). **Grenzen:**
  - Der Browser lässt allen laufenden `keepalive`-Anfragen zusammen 64 KiB.
    Ein Plan über 60000 Byte (etwa 440 Möbel) geht deshalb beim Schliessen
    nicht hinaus: Die Brücke sagt sofort ab, und NeonPlan legt seinen
    Entwurf im Browser an und bietet ihn beim nächsten Öffnen an
    («Übernehmen und speichern»). Gemessen mit 520 Möbeln. Kein Senden
    «nebenher»: Käme die Anfrage doch an, bliebe der Entwurf veraltet.
  - Lag schon ein Entwurf von einem früheren, gescheiterten Speichern im
    Browser und klappt das Speichern beim Schliessen, bleibt dieser
    Entwurf stehen und wird beim nächsten Öffnen angeboten - mit dem
    Zeitpunkt. «Verwerfen» ist dann richtig; «Übernehmen und speichern»
    überschriebe den neueren Stand.
  - Läuft gerade ein Speichern, wartet NeonPlan auf dessen Ende, das die
    Seite nicht mehr erlebt. Ein Browser, der die Seite ohne `pagehide`
    abräumt (auf Telefonen möglich), löst nichts aus. Nur in Chromium
    gemessen, nicht in Firefox und WebKit.
  - Reiterwechsel, Benutzerwechsel, Abmelden und ein Neustart des Hubs
    verlieren nichts. Ist der Hub beim Speichern nicht erreichbar, meldet
    die Oberfläche «Speichern fehlgeschlagen» und legt einen Entwurf im
    Browser an.
- **Der Zugang liegt im Reiter.** Das Token, das die Seite gegen den
  Einmal-Code getauscht hat, steht im `sessionStorage` des Reiters - so
  übersteht es das Neuladen. Chromium schreibt den `sessionStorage` für
  die Sitzungswiederherstellung in sein Profil (Ordner `Session Storage`,
  UTF-16, bis zur nächsten Verdichtung lesbar): Aus dem Verlauf ist das
  Token verschwunden, von der Platte nicht ganz. Wer nachmessen will,
  sucht dort auch als UTF-16 - ein `grep` nach der Zeichenkette findet es
  nie. Ganz wegbekommt man es nur, wenn man das Neuladen im selben Reiter
  aufgibt.
- **Der Einmal-Code kann auf dem Weg verloren gehen.** Antwortet der Hub
  auf das Einlösen, die Antwort kommt aber nie an (Netz weg im falschen
  Augenblick), ist der Code verbraucht, und die Tafel «Öffne das 3D-Haus
  aus HomePilot.» steht: ein neuer Tipp in der App holt einen neuen Code.
  Lösbar wäre es mit einem Wiederholungsschlüssel im Speicher der Seite,
  aber das hiesse mehr Zustand auf einem Pfad ohne Anmeldung für einen
  seltenen Fall.
- **Gerichtete Kennung erst nach dem Neuladen.** Richtet der Hub beim
  Speichern eine Kennung (etwa «Entwurf übernehmen» mit einem Gerät, das
  inzwischen eine andere Art hat), stimmt der Plan beim Hub und auf der
  Platte - das Fenster, das gespeichert hat, behält aber bis zum Neuladen
  seine eigene Fassung: Die Brücke nimmt beim Speichern den eigenen Plan
  als gelesen und sagt die eigene Revision nicht weiter. Beheben liesse
  es sich nur mit einem Zusatzfeld in der Antwort des Hubs **und** einem
  Abnehmer in der Brücke - ohne den zweiten wäre das Feld toter Code.
- **Zeichen am Rand der Ablage.** Ein unlesbarer Wiederherstellungspunkt
  oder Ordner steht als `punkt_unlesbar`, `verlauf_unlesbar` oder
  `ordner_unlesbar` im Log; das Haus selbst läuft weiter.
- **Form der Pläne, die neu hereinkommen** (Einspielen, Speichern). Der Hub
  (`haus3dplan._gestalt`, streng) und die Brücke (`planGestaltSatz`)
  verlangen je Raum `points` als Liste von Zahlenpaaren und `name` als Text,
  je freier Wand `a` und `b` als Zahlenpaare, je Aussenfläche `points` als
  Liste von Zahlenpaaren (die Liste darf leer sein), je Möbel `type` als
  Text; `walls` und `outdoor` müssen - wenn vorhanden - Listen von Objekten
  sein. Jede dieser Angaben schreibt der Editor bei jedem Eintrag selbst;
  fehlte eine, brachen Haus oder Editor ab (am laufenden Bild gemessen).
  Eine Mindestzahl von Punkten gibt es nicht.
  - **Nicht geprüft** werden Höhe, Höhenlage und Kennung eines Stockwerks:
    Ein Hub, der strenger ist als die Oberfläche, wiese ein Speichern ab,
    das sie für gültig hält, und eine fehlende Kennung verursacht keinen
    Fehler. Fehlt `height` oder `elevation`, stürzt das 3D-Haus mit
    «createRadialGradient» ab, der Editor lädt den Plan aber; der Weg zurück
    führt über Einstellungen → Sicherung.
  - **Was schon auf der Platte liegt** (`pruefen_von_platte`,
    `plan_brauchbar`, Wiederherstellungspunkte), liest der Hub weiter
    nachsichtig (`streng=False`): Ein gespeicherter Plan soll nach einem
    Update nicht «unbrauchbar» sein, und ein Wiederherstellungspunkt mit
    einem solchen Plan lässt sich zurückholen. Ein anschliessendes
    Speichern desselben Plans lehnt der Hub dagegen ab. Der Editor kann ihn
    ohnehin nicht öffnen.
  - **Wer die Prüfung an einer Stelle ändert, zieht sie an der anderen
    nach:** Ein Test füttert dieselben Pläne (`KAPUTTE_GESTALT`,
    `KAPUTTE_LISTEN`, `GUTE_GESTALT` in `tests/test_haus3dplan.py`) durch Hub
    und Brücke und verlangt dasselbe Urteil.
- **Die Hinweiszeile unter dem leeren Haus.** Kommt der 2D-Grundriss spät,
  wird die stehende Zeile um den zweiten Knopf erweitert (`zeileErweitern`),
  nicht neu gebaut: Der Dateiknopf behält Fokus und Tastatur. Wo die
  Knöpfe untereinander stehen (Telefon, schmale Fenster), rückt er dabei um
  eine Knopfhöhe; ein Tipp, der genau mit dem Eintreffen zusammenfällt,
  trifft dann den anderen Knopf oder gar keinen - einmal neu tippen genügt.
  Auf dem iPad quer springt nichts.
- **Niedrige und schmale Fenster.** Unter 520 Punkten Höhe bleibt die Zeile
  ein Stapel mit kleinerem Satz; Satz und Knöpfe in einer Reihe gibt es erst
  ab 640 Punkten Breite (eine Reihe ohne Umbruch machte den Satz in schmalen
  niedrigen Fenstern zu einer Säule von bis zu 2873 Punkten, das Kreuz
  ausserhalb des Bildes; ein Test hält die Mindestbreite fest). Gemessen:
  70 Punkte hoch ohne und 89 mit 2D-Grundriss auf dem Telefon quer und dem
  7-Zoll-Wandpanel, 137 auf dem iPad quer. **Grenzen:** Das iPhone SE
  hochkant (320 × 568), Fenster unter etwa 400 Punkten Höhe und der
  Editor-Reiter auf dem Telefon: Dort deckt die Zeile «Editor öffnen» und
  Teile von NeonPlan ganz oder teilweise zu. Das Kreuz liegt immer im Bild,
  der Dateiknopf bleibt antippbar, und nach dem Einspielen ist die Zeile
  weg. Von mehreren Bildern, die ein Plan nennt, nennt die Zeile höchstens
  zwei.
- **Zwei Geräte, dieselbe Datei.** Zwischen dem Lesen des Plans und dem
  Löschen eines Bildes nach einer Absage bleibt ein Fenster von
  Millisekunden, in dem ein anderes Gerät dieselbe Datei einspielen
  könnte; dann fehlt dort die Vorlage, der Plan bleibt, und sie lässt sich
  über das Einspielen im Editor nachholen. Schliessen liesse es nur der Hub
  (`image/delete` schützt heute nur Bilder von Wiederherstellungspunkten).
- **Last.** Ein Plan mit 1 MB und 3000 Räumen lässt den Reiter etwa 50
  Sekunden einfrieren (gemessen mit Software-Rendering, übertrieben; die
  Last liegt im Aufbau von NeonPlan), und die Grenze des Hubs
  (`HUB_PLAN_ZEICHEN`, 4 000 000 Zeichen) lässt rund 13 000 Räume zu. Eine
  endliche, riesige Zahl wie `1e308` ist für Hub und Brücke kein Fehler,
  friert aber den fremden Editor-Tab ein. Wer einen unverdaulichen Plan
  eingespielt hat, kommt über Einstellungen → Sicherung (Wiederherstellungspunkt)
  oder `history/restore` am Hub zurück.
- **Nur in Chromium gemessen.** Safari und die Dateien-App auf dem iPad
  (zeigt sie `.json`?) sind Handarbeit am Gerät; im Browser ist belegt,
  dass die Dateiauswahl synchron im Tipp aufgeht (`accept` =
  `.json,application/json`).
- **Braucht Home Assistant und fehlt deshalb:** Sprachsteuerung,
  Zeitreise und Verläufe, Ortung von Personen, Übernahme aus dem
  Energie-Dashboard, Dashboard-Karten.
- **Navigation ist nicht sperrbar.** Keine Richtlinie hält ein Wegnavigieren
  der obersten Ebene auf (`navigate-to` gibt es in keinem Browser); die
  Wächter (`test_haus3d_waechter.py`) halten es im Code fest, nicht im
  Browser. Das gilt für jede eigene Datei, auch für die künftigen.
- **Das Gerüst zeigt selbst nichts.** Es lädt, hängt, hält an und räumt auf;
  von den fünf Funktionen (Kamerablick, Bildschirme, Wetterlage, Durchsage,
  Klang) sind seit Punkt 785 die **Wetterlage**, seit Punkt 786 der
  **Kamerablick**, seit Punkt 787 das **Bildschirmbild**, seit Punkt 788 die
  **Durchsage** und seit Punkt 789 der **Klang** gebaut (siehe dort).
- **Noch nicht gebaut:** Livevideo im Haus (Kamerablick und Bildschirmbild zeigen
  Standbilder, das Livebild bleibt in der App), ein Bild in der Kamerakachel von
  NeonPlan, Personen, Etagen aus dem Hub, der Grill, ein Cover aus dem Netz auf
  den Bildschirmen und auf den Klang-Karten (entschieden: nein). Alle fünf
  Funktionen sind gebaut, und seit Punkt 790 folgt die Musik der Bewegung (siehe
  «Musik folgt der Bewegung»). Personen und Etagen aus dem Hub
  gehören nicht zu den fünf Funktionen und haben kein Gerüst. Das Wetter
  ist seit Punkt 785 als **eigene Wetterlage** da, nicht als NeonPlans
  gesperrtes Wetter (siehe «Wetterlage»).

## Wo es liegt

| Was | Wo |
| --- | --- |
| Übersetzung Hub ↔ Home-Assistant-Form (rein) | `hub/homepilot/core/haus3d.py` |
| Plan: Prüfung, Grenzen, feste Antworten (rein) | `hub/homepilot/core/haus3dplan.py` |
| Dateien neben der Datendatei | `hub/homepilot/core/haus3dablage.py` |
| Dienst (`hub.haus3d`) | `hub/homepilot/core/haus3ddienst.py` |
| Routen und WebSocket | `hub/homepilot/api/routes/haus3d.py` |
| Seite und Brücke (von uns) | `hub/homepilot/haus3d/seite.html`, `bruecke.js`, `bruecke.css` |
| Gemeinsame Grundlage der eigenen Erweiterungen (Punkt 784) | `hub/homepilot/haus3d/buehne.js` (und was später neben ihr dazukommt), Liste `ERWEITERUNGEN` in `bruecke.js`, `EIGENE_SKRIPTE` in `api/routes/haus3d.py`; Tests `hub/tests/test_haus3d_buehne.py` (mit `tests/js/buehne_harness.mjs`), `test_haus3d_erweiterungen.py`, `test_haus3d_waechter.py` |
| Wetterlage (Punkt 785) | Hub: `hub/homepilot/core/haus3dwetter.py` (rein), `integrations/weather.py` (die Quelle), Route `GET /api/haus3d/wetter` in `api/routes/haus3d.py`; Seite: `hub/homepilot/haus3d/wetter.js`; Tests `hub/tests/test_haus3dwetter.py`, `hub/tests/test_haus3d_wetter.py` (mit `tests/js/wetter_harness.mjs`) |
| Kamerablick (Punkt 786) | Hub: `hub/homepilot/core/haus3dkamera.py` (rein: Ansicht, Spur, Fächer, Rechte), `core/haus3dbild.py` (Bildablage), Routen `GET /api/haus3d/kameras`, `GET /api/haus3d/kamerabild/{kennung}`, `POST /api/haus3d/kamerazugriff` und `sichtbar()` in `api/routes/haus3d.py`, `plan_lesen` in `core/haus3ddienst.py`; Seite: `hub/homepilot/haus3d/kamera.js`, der Haken `WERKZEUG.beiMehrInfo` in `bruecke.js`; Tests `hub/tests/test_haus3dkamera.py`, `test_haus3d_kamerarouten.py`, `test_haus3d_kamera.py` (mit `tests/js/kamera_harness.mjs`) |
| Bildschirmbild (Punkt 787) | Hub: `hub/homepilot/core/haus3dbildschirm.py` (rein: Inhalt je Bildschirm, Fühler-Regeln, Prüfung der Einstellung), Ablage `bildschirme.json` in `core/haus3dablage.py`, Dienst `bildschirme_lesen`/`bildschirme_setzen` in `core/haus3ddienst.py`, Routen `GET`/`PUT`/`POST /api/haus3d/bildschirme` und `POST /api/haus3d/bildschirmblatt` in `api/routes/haus3d.py`; Seite: `hub/homepilot/haus3d/bildschirm.js`; Tests `hub/tests/test_haus3dbildschirm.py`, `test_haus3d_bildschirmrouten.py`, `test_haus3d_bildschirm.py` (mit `tests/js/bildschirm_harness.mjs`) |
| Klang (Punkt 789) | Hub: `hub/homepilot/core/haus3dklang.py` (rein: Karten, Fähigkeiten, Quellen, Gruppen, Träger), `core/haus3dklangdienst.py` (Mitglieder der Gruppen im Hintergrund, `hub.haus3d.klang`), Routen `GET /api/haus3d/klang` und `POST /api/haus3d/klang/spielen` in `api/routes/haus3dklang.py`; Seite: `hub/homepilot/haus3d/klang.js`; Tests `hub/tests/test_haus3dklang.py`, `test_haus3dklangdienst.py`, `test_haus3d_klangrouten.py`, `test_haus3d_klang.py` (mit `tests/js/klang_harness.mjs`) |
| Musik folgt der Bewegung (Punkt 790) | Hub: `hub/homepilot/core/haus3dfolgen.py` (rein: die Regel `folgen`, `box_moeglich`, `folgen_recht`, `konto_grund`), `core/haus3dfolgendienst.py` (Aufträge im Speicher, Takt, `hub.haus3d.folgen`), `core/raumbelegung.py` (Belegung und Stille der Zimmer, gemeinsam mit der Durchsage), `core/befehlsweg.py` (die eine Schrittfolge für Befehle, von der Befehlsroute **und** dem Dienst gerufen), `ton.traeger_fuer`; Route `POST /api/haus3d/klang/folgen` und das Feld `folgen` im `GET` in `api/routes/haus3dklang.py`; Seite: Schalter in `haus3d/klang.js`; Tests `hub/tests/test_haus3dfolgen.py`, `test_haus3dfolgendienst.py`, `test_haus3dfolgenrouten.py`, `test_befehlsweg.py`, `test_raumbelegung.py`, `test_ton.py`, `test_haus3d_klang.py` (mit `tests/js/klang_harness.mjs`), das erfundene Haus in `tests/folgenwelt.py` |
| NeonPlan 3D (fremd, unverändert) | `hub/homepilot/haus3d/neonplan/` - Herkunft und Auffrischen in `HERKUNFT.md` daneben |
| App | `app/src/screens/Haus3dScreen.tsx` / `.web.tsx`, `app/src/screens/dashboard/Haus3dBleibt.tsx` (der Rahmen, der nach dem ersten Besuch bleibt), `app/src/lib/haus3d.ts`, `app/src/lib/reiterordnung.ts` |

Die Daten liegen im Ordner `haus3d` neben der Datendatei des Hubs:
`plan-main.json`, `verlauf/` (höchstens 20 Wiederherstellungspunkte),
`bilder/` und `kennungen.json`. Der Ordner reist in der Sicherung des
Hubs mit. Grenzen: ein Bild höchstens 8 MiB, 200 Bilder, zusammen 64 MiB.

Zwei Regeln schützen den Plan vor sich selbst:

- **Lesefehler sind nicht «leer».** Eine Plandatei, die da ist und sich
  nicht lesen lässt (Rechte, Platte), gilt nicht als «kein Plan»: Der
  Dienst meldet «nicht geladen», und das Haus wird nicht überschrieben.
  Früher hätte die nächste Speicherung den Plan ersetzt. Ist der *Inhalt*
  kaputt (er besteht die Prüfung nicht), führt der Hub das Haus leer, die
  Datei bleibt liegen (`plan_unlesbar` im Log), und erst ein neuer Plan
  legt die alte beiseite: `plan-main.unlesbar.json`. Solange diese
  Beiseite-Datei kein gültiges JSON ist, räumt der Hub keine Bilder weg
  und schreibt bei jedem Start `beiseite_kein_json` - ansehen, richten
  oder entfernen.
- **Revisionen laufen nie zurück.** Neben dem Plan liegt eine leere Datei
  `hoechststand-<n>` mit der höchsten Nummer, die je vergeben wurde. Wer
  eine ältere Sicherung zurückspielt, bekommt trotzdem eine Nummer, die
  jedes offene Tablet als neuer erkennt (`revision_nach_hoechststand`).
  Der Plan selbst ist danach der zurückgespielte.

### Kennungen

NeonPlan erwartet Kennungen in der Form von Home Assistant
(`light.wohnzimmer`). Der Hub rechnet sie aus seiner eigenen Kennung und
der Art des Geräts: `<art>.<integration>_<name>`. Wer einem Gerät unter
«Was ist das?» eine andere Art gibt, ändert damit den Teil vor dem
Punkt - der Dienst merkt das und zieht den Plan und seine
Wiederherstellungspunkte nach. Ein umbenanntes Zimmer zieht beim nächsten
Start des Hubs mit.

### Wie der Hub Geräte übersetzt - und wo er abweicht

Die Übersetzung (`core/haus3d.py`) ist an den Befehlen der Integrationen
ausgerichtet. Einige Eigenheiten, die sonst überraschen:

- **Storen von Overkiz** bleiben fahrbar, auch wenn das Gateway sie als
  abwesend meldet; Stellung und Zustand kommen aus `_store`.
- **Der Weisston reist mit dem Einschalten**: «Ein» mit Farbtemperatur geht
  als ein Befehl (`turn_on` mit `color_temp`). Helligkeit und Weisston in
  einem Aufruf an eine ausgeschaltete Hue-Lampe gehen weiterhin als zwei
  Befehle.
- **Personen** (Klasse `presence`) stehen auf «an», wenn sie «home» sind.
- **Szenen:** Tragen zwei Szenen dieselbe Kennung, zählt die erste. Eine
  Szene mit einem Schloss darin steht nicht zur Wahl.
- **Hängt ein Gerät,** halten die übrigen nicht an: Auf ein schweigendes
  Gerät warten die anderen im selben Aufruf nur zwei Sekunden, der ganze
  Aufruf endet nach zwanzig. Die Antwort lautet «Antwortet noch nicht -
  der Hub versucht es weiter.»; der Befehl bleibt unterwegs. Die Zahl der
  Ziele je Aufruf ist begrenzt.

### Wer an der Brücke oder an NeonPlan arbeitet

- **Anfragen der Brücke an den Hub** laufen über `anfrage()`: Die Frist gilt
  bis zum letzten Byte des Körpers. Nie `fetch()` auf eigene Faust - eine
  stockende Antwort hinge sonst ewig.
- **Ein zweiter Link mit `#zugang=`** in einem schon offenen Reiter wird wie
  beim Start behandelt: Fragment sofort tilgen, den Code einlösen, das
  Token nur im Reiter merken, Seite neu laden (`fragmentNehmen`,
  `nachHashwechsel`). Ein Fragment mit einem Token gilt nicht mehr als
  Zugang, wird aber weiter getilgt. Zwei Einlösungen zugleich teilen sich
  einen Anruf, damit die ältere nicht das Token der jüngeren verwirft. Ein
  kaputter Link ändert nichts; im Rahmen der App gilt nie ein Link.
- **`/api/haus3d/einloesen` ist ein offener Pfad** (ohne Anmeldung am
  Hub) und gehört trotzdem **nicht ins Internet**: Nach draussen gehört
  nur das Push-Bild (`docs/oeffentliche-adresse.md`, dort lässt der
  nginx-Block `/api/haus3d/` zu 404 werden). Körper höchstens 1 KiB,
  gedrosselt, jeder Code, der nicht gilt, bekommt dieselbe Absage.
- **Das Speichern beim Schliessen** hängt an `beimVerlassen`
  (`pagehide`, nicht bei `persisted`) und an `passtZumUeberleben`.
  NeonPlan hört auf `pagehide` nur mit seiner Diagnose, die der Hub
  abstellt; ein Test hält fest, dass es dabei bleibt - kommt ein zweiter
  Hörer dazu, sichert NeonPlan selbst, und die Brücke sendete dasselbe
  doppelt.
- **In der Meldezeile** steht vor dem Satz des Hubs nur der Name eines
  Geräts, das die Brücke kennt, und nur wenn der Satz ihn nicht schon als
  ganzes Wort nennt (`nenntName`): nie die Kennung - der Hub lässt sie bei
  einem Gerät, das ein Kind nicht sehen darf, bewusst aus dem Satz.
- **Beim Speichern** entfernt die Brücke den Schlusspunkt des Fehlersatzes,
  weil die Oberfläche ihn in ihren eigenen Satz setzt («Speichern
  fehlgeschlagen: … Deine Änderungen …»). In der Brücke stehen keine
  regulären Ausdrücke mit Rückschau - ältere Safari-Fassungen verwerfen
  sonst die ganze Datei; ein Test hält das fest.
- **Im Paket steht kein Verweis (Symlink):** `setuptools` folgt ihm beim
  Packen, der Prüfsummen-Test nicht (`test_im_paket_steht_kein_verweis`).
- **Neue Ortungsbefehle** in einer aufgefrischten NeonPlan-Fassung macht ein
  Test sofort rot: Er liest die mitgelieferte Oberfläche und verlangt für
  jeden gerufenen `neonplan3d/locate/…` eine feste Antwort oder Absage.
- **Der Hinweis unter dem leeren Haus** nennt die Stelle im Editor so,
  wie sie heisst («Vorlage (Grundriss-Bild)» im Fenster einer Etage, die
  man vorher anlegt); ein Test hält die Beschriftung gegen das Bündel.

## Die gemeinsame Grundlage der eigenen Erweiterungen

Punkt 784. NeonPlan 3D verkauft Erweiterungen, und HomePilot schaltet keine
davon frei (siehe «Was gesperrt bleibt»). Was das Haus darüber hinaus
können soll - Kamerablick, Durchsagen, Klang, Wetter, Bildschirme -,
schreibt HomePilot selbst, **neben** NeonPlan: als eigene Dateien neben
`bruecke.js`, als eigene Ebenen in der Bühne, mit eigenen Routen unter
`/api/haus3d/`. Diese Stufe ist das tragende Gerüst dafür; **keine der
Funktionen selbst war damals gebaut** (seither sind es Wetterlage,
Kamerablick, Bildschirmbild und Durchsage), und solange keine Stufe darauf
baut, ändert das Gerüst am Haus nichts (ein Test hält das fest: Laden der Datei
setzt keinen Zeitgeber, keinen Bildabruf und keinen Hörer in Gang).

### Wie eine eigene Datei zum Browser kommt

- **Eine feste Liste, in zwei Händen.** `ERWEITERUNGEN` in `bruecke.js`
  (je Eintrag ein Name mit seinem eigenen, ausgeschriebenen
  `import('./name.js')`, nie aus Daten, Adressen oder dem Plan
  zusammengesetzt) und `EIGENE_SKRIPTE` in `api/routes/haus3d.py` (je Name
  eine **Einzelroute** `/haus3d/<name>`, ohne Pfadparameter, ohne
  Anmeldung wie `bruecke.js`). Ein Test hält beide Listen und die
  `.js`-Dateien im Ordner gleich; wer eine Datei zufügt, trägt sie an
  beiden Stellen ein und sonst nirgends. `seite.html`, `pruefsummen.json`,
  `HERKUNFT.md`, die Lizenzdateien und jeder andere Name sind darüber
  **nicht** erreichbar (Test mit zwanzig Pfaden, darunter `Buehne.js`,
  `buehne.js/x`, `..%2f`, `%00`). Ein ganzer Ordner als Mount kommt nicht
  in Frage: `seite.html` darf nie ohne ihre Richtlinie hinaus.
- **Neben `bruecke.js`, nie in `neonplan/`.** Neue Dateien stehen in
  `HERKUNFT.md` als eigen. Die Paketdaten (`haus3d/**/*` in
  `pyproject.toml`) nehmen sie von selbst mit.
- **Geladen wird nach dem Bündel**, nicht davor und ohne dass der Start des
  Hauses auf sie wartet (`erweiterungenLaden`, nicht awaited, nacheinander).
  Eine Datei, die nicht lädt oder beim Start wirft, wird verworfen; das
  Haus läuft ohne sie.
- **Die Brücke ruft sie bei jedem Weg aus dem Zugang** (`erweiterungenRufen`):
  `ruhen` bei Pause (Zeitfenster), Bremse (429), Verlassen der Seite und
  neuem Zugang; `ende` bei Abmelden und Kein Zutritt; `weiter`, sobald der
  Hub wieder einen Stand gibt. Eine Datei, die erst nach einem Abriss
  fertig lädt, bekommt den Abriss nachgeholt.
- **Was eine Erweiterung von der Brücke bekommt**, und nichts darüber
  hinaus (`WERKZEUG`): `anfrage(pfad, wahl)`, `melden(text, art)`,
  `panel()` und seit Punkt 785 `wandgeraet()` (nur ein Ja oder Nein: ob die
  App diese Seite als Wandgerät eingestellt hat - der Zugang selbst bleibt
  bei der Brücke). `anfrage` ist der EINZIGE Weg zum Hub: nur Pfade relativ zu
  `/api/haus3d/` (Buchstaben, Ziffern, `_.-/`, kein Schema, kein `..`, kein
  `//`; ein Abfrageteil ohne Schlüssel `token`, `…token` oder `zugang` -
  mit und ohne `=` und **nach dem Dekodieren**, auch mehrfach: `?%74oken=x`
  und `?token` gelten nicht; roh muss jedes `%` ein Ziffernpaar einleiten
  (`%zz` und ein nacktes `100%` gelten nicht - Freitext kommt kodiert in die
  Adresse, `50%25` geht, ebenso `Radio%20(Z%C3%BCrich)` und `It's`: `! ' ( ) * ~`
  lässt `encodeURIComponent` stehen, der Riegel auch), und was nach vier
  Dekodierrunden noch Paare enthält, auch nicht; `erweiterungPfadGueltig`,
  rein, mit der echten Funktion getestet), Zugang im Kopf, Frist bis zum letzten Byte, und 401/403/429
  deutet die Brücke hausweit aus (nachsehen,
  ob der Zugang noch gilt; Bremse). **Darum ist ein Anwendungsfehler der
  Erweiterungs-Routen nie 401, 403 oder 429, sondern 404, 409 oder 422**
  (ein Test liest den Quelltext aller `api/routes/haus3d*.py` und
  `core/haus3d*dienst.py` als Syntaxbaum und lässt nur die Anmeldung selbst
  und die Bremse von `einloesen` zu). Er erkennt `status_code=`/`status=`,
  die Statusstelle in `HTTPException(401, …)` und `JSONResponse(x, 429)`,
  `status.HTTP_429_…`, `HTTPStatus.FORBIDDEN`, Konstanten des Moduls,
  Zuweisungen an `….status_code` und eine der drei Zahlen als Argument
  jedes beliebigen Aufrufs (eine Hilfsfunktion wie `_absage(429)`); ein Wert, den er nicht lesen kann (eine
  Variable) in einem Status-Aufruf, zählt als Fund und zwingt zum Hinsehen
  (als Argument einer Hilfsfunktion nicht: Jeder Aufruf hat Variablen).
  **Grenze:** Ein Status, der erst zur Laufzeit zusammengesetzt wird
  (`int(…)`, ein Wörterbuch, eine Variable an einer Hilfsfunktion),
  fällt dem Quelltextwächter nicht auf - dafür steht das Laufzeitnetz: Jede
  Route bekommt feste Unsinn-Körper und darf nie mit den drei Zahlen
  antworten.

### Die Bühnenhilfe `buehne.js`

Die Schnittstelle für die späteren Stufen (`import` aus `./buehne.js`
innerhalb einer Erweiterungsdatei; der Wächter erlaubt nur Importe aus der
festen Liste):

| Name | Was |
| --- | --- |
| `anmelden(name, ebene)` | Eine **Ebene** in der Bühne (`div.fp3d-stage` im offenen Shadow-Root von `fp3d-view3d`). `ebene`: `zeichnen(z)` (bei jeder Änderung der Ansicht), `aufraeumen(grund)`, `gehaengt(wurzel)` (bei jeder neuen Bühne), `schicht` (`'hinter'` unter dem Haus, `'vor'` Standard: über dem Haus, unter Etagenkarten, Knöpfen und Pins, `'oben'`), `braucht` (weitere `viewer`-Felder). Gibt `{ wurzel, neu(), abmelden() }`. Die Wurzel hat `pointer-events:none`: Ziehen, Rad und Tippen gehen zum Haus durch. |
| `takt(name, ms, fn)` | EIN Taktgeber für alle Abfragen. Läuft nur, wenn `sichtbar()`; `ms` darf eine Funktion sein (Klang 5 s bei offener Karte, sonst 30 s); ein Auftrag, der noch läuft, wird nicht zum zweiten Mal gestartet; was verborgen fällig wurde, wird nicht nachgeholt. Gibt `{ aendern(ms), abmelden() }`. **Kürzer als 1000 ms tickt kein Takt** (`ms` wird dort geklemmt, auch als Funktionswert und bei `aendern`): Ohne Untergrenze liess `takt('x', 0, …)` die Abfrage so oft laufen, wie die Schleife dreht. Wirft `ms()` oder `fn`, trifft das nur diesen Takt. Vorgesehen und gebaut: Kamerablick 5 s, Bildschirmbild 5 s (Lage), 3 s und 5 s (Bilder), 1 s (Zustand), Wetterlage 120 s, Klang 5/30 s. Genauigkeit: Die ruhende Schleife schläft in Schritten von 300 ms, ein Takt kommt höchstens so viel später, nie früher. |
| `sichtbar()` | Die eine Frage, die jede Ebene und jede Abfrage stellt: Dokument sichtbar **und** Bühne mit Fläche > 0 **und** `IntersectionObserver` sieht sie. |
| `dockKnopf(id, {name, titel, beiTipp})` | Ein Knopf in der Gruppe **«HomePilot»** im Dock von NeonPlan. Gibt `{ element, aktiv(an), entfernen() }`. Die Gruppe zeigt sich erst mit dem ersten Knopf. |
| `anfrage(pfad, wahl)`, `melden(text, art)` | Der Weg der Brücke zum Hub und zur Meldezeile. |
| `blobMerken(url)` / `blobFreigeben(url)`, `ablage(name)` | Alles, was beim Abmelden weg muss: `blob:`-Adressen, Bilder, Verläufe, Aufträge (eine Karte je Name). |
| `lesen(schluessel)` / `speichern(schluessel, wert)` | Der Browser-Speicher, nur für Schlüssel aus `SPEICHER_SCHLUESSEL` (heute leer; wer einen braucht, trägt ihn dort **und hier** ein). Ausser in `bruecke.js` und diesen zwei Helfern greift keine eigene Datei an den Speicher. |
| `probe(viewer, braucht)`, `gewaehlteEtage`, `istBasis`, `etagenRuhig`, `etageDeckt`, `projizieren`, `istSichtbar`, `faellig`, `stempelGleich` | Die reinen Hilfen (rein, testbar). |
| `start`, `ruhen`, `weiter`, `ende`, `diagnose()` | Für die Brücke und für Messungen. |

Der Zustand `z`, den `zeichnen` bekommt (Pixel der Bühne): `buehne`,
`breite`, `hoehe`, `dpr`, `etage` (die gewählte Etage oder **`null`**),
`raum`, `ruhig`, `basis(etageId)`, `etageSichtbar(etageId)`,
`projiziere(x, y, z)` → `{x, y, vor}` (y absolut: `basis` plus Höhe im
Stockwerk), `geraete`, `viewer`.

Vier Eigenheiten von NeonPlan, die die Hilfe abfängt und die man in einer
Ebene nie selbst nachbilden soll:

1. **`floorBase` ist das Ziel, nicht der Ist-Wert.** Beim Etagenwechsel
   springt es in einem Bild auf die neue Höhe, die Etage gleitet rund eine
   Sekunde dorthin (`floors[i].group.position.y`). `z.basis(id)` liefert
   den Ist-Wert: Gemessen folgt eine Ebene dem Bild darüber in jedem Bild
   des Gleitens (bis auf das allererste), mit `floorBase` stünde sie eine
   Sekunde lang bis zu sechs Meter daneben. `z.ruhig` ist falsch, solange
   eine Etage gleitet.
2. **«Alle Etagen» im Haus mit mehreren Etagen** setzt `floorId` auf
   `null` und blendet alle Pins aus. Die Hilfe gibt dann `z.etage ===
   null`: Eine Ebene zeichnet nichts an Geräte. Mit nur einer Etage ist es
   immer diese.
3. **Editor → 3D baut Ansicht, Bühne und Dock neu.** Die Hilfe sieht in
   jedem Schritt nach, ob ihre Knoten noch im Dokument stehen, hängt die
   Wurzeln der Ebenen und die Gruppe «HomePilot» an die neuen (und ruft
   `gehaengt` erneut). Ein `MutationObserver` am Panel weckt sie dafür.
   **Fallstrick für die Ebenen:** Die Wurzel bleibt dieselbe und behält ihre
   Kinder - nur sie wird umgehängt, nicht neu angelegt. `gehaengt(wurzel)`
   dient dem Neuzeichnen und dem Aufräumen eigener Verweise, **nicht** dem
   Neuanlegen von Knoten: Eine Ebene, die dort ihre Knoten-Tabelle leert und
   neu baut, zeichnet doppelt (gemessen: sechs Ringe statt drei, die alten
   Kinder blieben in der Wurzel).
4. **Das Dock von NeonPlan** ist `.fp3d-overlay` in der Wurzel des Panels
   (ein Flex-Feld unten in der Mitte, das umbricht; Kinder «Anzeige ▾»,
   «Zurück», das gesperrte «Zeitreise»). Eigene Knöpfe hängen **in einer
   eigenen Gruppe** dort hinein, getrennt von NeonPlans Einträgen (Rand in
   Bernstein, Aufschrift «HomePilot»). Fehlt das Overlay in einer
   aufgefrischten Fassung, hängt eine eigene Leiste in der Bühne
   (`diagnose().dockOrt` sagt `dock`, `leiste` oder `keiner`). **Grenze:
   Im leeren Haus (noch kein Plan) gibt es weder Overlay noch Bühne -
   `dockOrt` ist dort `keiner`, `buehneDa` falsch, und der Dock-Knopf
   erscheint nie.** Eine Funktion, die nur dort erreichbar sein soll
   (Durchsage, Klang), hat im leeren Haus keinen Einstieg (die Durchsage
   ist seit Punkt 788 so gebaut: ohne Plan kein Knopf); eine Stufe, die
   das braucht, legt einen eigenen an. Die Gruppe **bricht um** (`flex-wrap`,
   `max-width:100%`): Mit vier Knöpfen ist sie rund 430 px breit, mit
   fünf rund 550 px, und beides ragte sonst auf dem Telefon aus dem Fenster.

**Die Probe.** Die Hilfe stützt sich auf `camera`, `devices`,
`devicePins`, `viewKey`, `roomId`, `floorId`, `floorBase` und `floors` des
Engine-Objekts `viewer` (NeonPlan 4.1.2). Bei **jedem** Schritt prüft
`probe` sie auf Dasein und Gestalt. Fehlt eines - eine aufgefrischte
Fassung hat es umbenannt -, räumen alle Ebenen auf und ruhen still, mit
einer einzigen Zeile in der Konsole; kommt es zurück, zeichnen sie wieder.
Ein Feld, das nur eine Ebene braucht, gibt sie als `braucht` an und sperrt
nur sich.

**Fehlergrenze der Schleife.** Es ist EINE Schleife für alle Ebenen. Jeder
Schritt trägt darum den nächsten **immer** ein (äusserstes `try`, danach im
ruhigen Takt), und was Code einer Erweiterung berührt, hat sein eigenes
`try`: `ms()` und `fn` eines Takts, das Anhängen und das Zeichnen einer
Ebene (drei Fehler in Folge melden sie ab; auch ein Wurf beim Anhängen
zählt in `zaehler.fehler`), `gehaengt`, `aufraeumen`. Ein Schritt trägt den
nächsten Wecker nur ein, wenn nicht schon einer steht (eine Ebene, die sich
im `zeichnen` mit `neu()` anstösst, legt sonst einen herrenlosen daneben).
Ein Schritt, der trotzdem wirft, lässt die Ansicht als «geändert» gelten, damit
der nächste nachholt, was nicht gezeichnet wurde. `diagnose().zaehler.fehler`
zählt es.

**Sichtbar, Takt und Leerlauf.** Eine Schleife (`setTimeout` 0 →
`requestAnimationFrame`, damit sie NACH NeonPlans Bild läuft und dessen
Matrizen liest), die schläft, wenn nichts zu tun ist: im Bildtakt, solange
sich das Bild ändert; nach zwölf unveränderten Bildern alle 300 ms; ohne
Fläche, ohne sichtbares Dokument oder ohne Schnitt alle 1000 ms (nur ein
Blick, keine Zeichnung, keine Anfrage). Ein Fingerzug, ein Rad, eine Taste,
ein Wechsel der Sichtbarkeit oder eine Änderung am Panel weckt sie sofort.
Ohne Ebene, Takt und Knopf läuft gar keine. `display:none` lässt
`visibilityState` auf «visible» und `requestAnimationFrame` weiterlaufen
(gemessen) - nur die Fläche verrät es. `visibility:hidden` verrät es
**nicht** (die Fläche bleibt): Die App hält den Rahmen mit `display:none`
verborgen (`Haus3dBleibt`).

**Aufräumen.** `ruhen` (Zugang pausiert, reversibel) und `ende` (abgemeldet,
kein Zutritt, endgültig) geben alle `blob:`-Adressen frei, leeren die
Ablagen, rufen `aufraeumen` der Ebenen, nehmen Wurzeln und Dock aus dem
Dokument, halten Schleife und Takte an und entfernen alle Hörer. Nach `ende`
liefert jede spätere Anmeldung eine tote Hülle (eine Antwort, die zu spät
kommt, kann nichts mehr hängen).

### Was die Wächter festhalten

`hub/tests/test_haus3d_waechter.py` liest **jede** Datei im Ordner ausser
`neonplan/` (Glob, keine Liste: eine später dazukommende Datei fällt von
selbst darunter, auch mit ungewohnter Endung) und verlangt: kein
`innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`,
`new Function`, kein Zeichenketten-`setTimeout`, kein
`createContextualFragment`, `DOMParser`, `parseFromString`, `setHTML`; kein `fetch`,
`XMLHttpRequest`, `WebSocket`, `EventSource`, `sendBeacon`, `Worker`,
`importScripts`, `serviceWorker`; kein `window.open`/`.open(`/`postMessage`;
kein Anker, `iframe`, `script`, `link`, `form` und kein `src`/`href`-Setzen;
kein `?token=`, `access_token`, `zugang=`, `searchParams`; Speicher nur in
`bruecke.js` und den zwei Helfern von `buehne.js`; keine Rückschau-Regex;
kein `packs/` und `license/` (ausser der einen leeren Antwort in
`bruecke.js`); Importe nur aus der festen Liste; die Namen der gesperrten
Verträge (`setWeather`, `setScreens`, `setSound`, `lookThrough`,
`setAnchors`, `camera-look`, `camera-wall`, `frame_source`, `pictures`,
`viewer.weather/screens/sound/anchors`) **nirgends**, auch nicht in einem
Kommentar; keine Beschriftung mit den Namen der Bezahl-Erweiterungen (auch ohne
Bindestrich oder Und-Zeichen, mit «und», zusammengeschrieben) und
keine mit den gesperrten Menüpunkten von NeonPlan als ganzer Aufschrift.
Die Ausnahmen von `bruecke.js` stehen mit **genauer Zahl** in `AUSNAHMEN`:
Eine Zeile mehr ist ein Verstoss, eine weniger auch. Ein Test mit einer
Wegwerf-Datei belegt, dass eine neue Datei mit Verstoss rot wird.

`hub/tests/test_haus3d_erweiterungen.py` geht über **alle**
`app.routes` unter `/api/haus3d/`: ohne Token 401, falsches Token 401,
`?token=` 401 (auch neben richtigem Kopf), Gast 403 - ausser den zwei
namentlich aufgezählten offenen Routen (`einloesen`, `ws`; eine neue
WebSocket-Route fällt durch, bis sie dort steht). Der Quelltextwächter gegen
`dispatch_command`, `by_token`, `sessions.identity`, `scenes.activate` gilt
für alle `api/routes/haus3d*.py` und `core/haus3d*dienst.py`.

## Wetterlage im 3D-Haus

Punkt 785. Das Haus zeigt, wie es draussen ist: getönten Himmel und Wolken,
Nebel, Niesel, Regen, Starkregen, Schnee, Eisregen und bei Gewitter Blitze.
Das ist **HomePilots eigene Fassung** (`wetter.js` neben `bruecke.js`), nicht
NeonPlans gesperrte Wetteranzeige: Deren Felder und Funktionen fasst die
Datei nicht an (ein Wächter hält es fest, und am laufenden Bild bleibt
`viewer.weather` leer und ihr Regen unsichtbar). Beschriftet ist alles mit
eigenen Namen: im Dock, in der Gruppe «HomePilot», der Knopf **Wetterlage**.

**Was es tut.**

- Der Hub kennt die Lage schon (`integrations/weather.py`, Open-Meteo, alle
  30 Minuten) und fragt seit Punkt 785 zusätzlich Wolken, Wind, Böen und
  Windrichtung ab. Daraus macht `core/haus3dwetter.py` (rein) ein **fertiges
  Bild**: was fällt, wie stark, Nebel, Blitz, Hagel, Bewölkung, Wind (Stärke,
  Böen, Richtung), dazu einen Satz fürs Fenster («Leichter Regen, 6 °C, Wind
  aus Südwest»; Wind in Worten, keine Kilometer) und die Sonnenhöhe in Grad
  (für Tag und Nacht - der Hub rechnet die Sonne selbst, die Koordinaten
  verlassen ihn nie). `GET /api/haus3d/wetter`, lesend, mit
  `Cache-Control: no-store`; die Seite fragt beim Start und dann alle 120
  Sekunden, **nur wenn das Haus vor jemandem steht** (der gemeinsame Taktgeber).
  Ausserdem fragt sie nach einer Pause (Abmeldung, verborgene Seite, Bremse)
  beim nächsten Stand sofort neu, weil die Lage dabei vergessen wurde - sonst
  höchstens alle 60 Sekunden (`weiterFaellig`): Die Brücke ruft `weiter` bei
  **jedem** Stand, und ohne WebSocket (ein Proxy, der ihn nicht durchlässt)
  kommt der Stand im Sekundentakt per HTTP; gemessen holte das 8 Wetterabrufe
  in 100 s, wo der Takt einen gäbe.
- Gezeichnet wird auf zwei Leinwänden: **hinter** dem Haus (Himmelstönung,
  Wolkenbank, Nebel, Blitzschein) und **davor** (Tropfen, Flocken, dünner
  Schleier, Aufprallringe auf den Dächern). Beide lassen jede Berührung
  durch (`pointer-events:none`): Drehen, Zoomen und der Tipp auf ein Gerät
  gehen ans Haus.
- Die Teilchen leben in **Weltkoordinaten** (höchstens 600) und fallen durch
  ein Volumen um den Blickpunkt. Sie kennen den Boden und die **Dächer**: Ein
  Gitter über dem Grundriss sagt je Zelle, welche sichtbare, fast deckende
  Etage dort das höchste Dach trägt (Ist-Höhe der Etage, nicht das Ziel -
  beim Etagenwechsel gleitet sie eine Sekunde). Auf dem Dach löst sich der
  Tropfen in einem Ring auf; eine ausgeblendete oder als Geist abgeblendete
  Etage fängt nichts. Der Wind kommt aus der gemeldeten Richtung, gedreht um
  `settings.north` des Plans.
- **Im Rundgang** (die Kamera steht unter einem Dach) und bei «Bewegung
  reduzieren» fällt nichts - es bleibt die Tönung. Blitze gibt es **nur im
  Gewitter** (Code 95, 96, 99; 82 «heftige Schauer» regnet stark ohne
  Blitz), nie bei «Bewegung reduzieren»: höchstens zwei Spitzen in einer
  Sekunde, zwischen zwei Blitzen mindestens 6 Sekunden, die Aufhellung ist
  gedeckelt (hinten 0,16, vorn 0,05).

**Stufen und Fenster.** Ein Tipp auf «Wetterlage» öffnet ein kleines Fenster:
die Zeile (mit «Stand: vor 2 Min.» und der Quelle «Wetterdienst, Zell»), die
Stufe **aus / sparsam / voll**, der Schalter «Blitze bei Gewitter» und eine
**Vorschau** (Klar, Wolken, Nebel, Niesel, Regen, Starkregen, Schnee,
Gewitter, «Live»): nur das Bild dieses Geräts, der Hub und das Wetter
bleiben, wie sie sind; beim Schliessen des Fensters ist die Vorschau weg.

- «sparsam»: Tönung, Wolken und Nebel hinter dem Haus - nie ein Teilchen,
  nie ein Blitz. «voll»: dazu der Niederschlag und bei Gewitter die Blitze.
- Stufe und Blitze stehen **je Gerät** im Speicher der Seite
  (`homepilot.haus3d.wetter`, siehe `docs/einstellungen.md`). Ohne
  Einstellung gilt «voll» auf einem gewöhnlichen Gerät, **«sparsam» auf einem
  Wandgerät** (die App hat die Seite als Wandgerät eingestellt) **und auf
  einem geteilten Wandtablet** (`user.shared`): Dort ist der Regen von sich
  aus aus, wer vorbeikommt, soll nicht von Regen begrüsst werden. Wer «voll»
  wählt, bekommt es.
- **Leerlauf:** Auf einem Wandgerät hört der Niederschlag nach rund drei
  Minuten ohne Berührung auf (nur die Tönung bleibt), eine Berührung bringt
  ihn zurück - ein Tablet, das Tag und Nacht im Haus steht, zeichnet sonst
  bei Regen dauernd. Ein Stand vom Hub zählt **nicht** als Berührung (ohne
  WebSocket kommt er alle paar Sekunden per HTTP); zurückgestellt wird die
  Uhr nur durch eine echte Berührung oder die Rückkehr aus einer Pause.

**Wer es sieht.** Jeder, der das 3D-Haus hat - **auch ein Kind mit
Raumschranke**. Das ist ein **Entscheid des Nutzers**; er stützt sich darauf,
dass das Wetter keinen Raum hat, nicht sensibel ist und nie geschaltet wird.
Er stützt sich **nicht** auf die App: Dort liefert die Geräteliste einem Kind
mit Raumliste das Wetter gar nicht aus (`User.may_see` verlangt einen
erlaubten Raum, `darf_raum(None)` ist dafür falsch) - das 3D-Haus zeigt dem
Kind also etwas, das die Wetterkarte der App ihm vorenthält (ein Test hält
beides fest, damit es nicht wieder anders gelesen wird). Ein Kind ohne
Raumliste sieht es auch in der App. Die
Ausnahme gilt für **diese eine Art** (`darf_wetter_sehen`; die Route sucht
nur Wetter-Entitäten, und kein anderes Gerät kommt an der Schranke
vorbei - ein Test mit einem Kind mit Raumliste hält es fest). Gäste kommen
wie überall ins 3D-Haus nicht hinein (403), ohne Anmeldung gibt es 401, und
ein Token in der Adresse wird abgewiesen. Das Probierkonto sieht es wie
alle (es ist nur lesend). Die Antwort trägt **nie** Koordinaten, den Namen
des Ortes oder die Kennung der Entität; «gibt es nicht» und «darf man nicht
sehen» sehen gleich aus. Das Wetter bleibt aus `stand`: Es gibt keinen Weg,
es als Gerät zu bedienen.

**Es wird nie ein Wetter erfunden.** Ist die Quelle nicht erreichbar
(`nicht_erreichbar`), der Wert älter als zwei Stunden (`zu_alt`; auch ein Alter,
das sich nicht belegen lässt) oder der Code unbekannt (`kein_code`), gibt es
keine Lage, und die Seite zeichnet **nichts**; das Fenster nennt den Grund
in einem Satz. Auch unterwegs gilt die Grenze: Ein Bild, dessen Antwort
inzwischen zwei Stunden alt wäre, wird nicht weiter gezeichnet.

**Grenzen.**

- **Ein Modellwert für Zell, nicht am Haus gemessen.** Open-Meteo rechnet
  für den Ort; ob es vor der Tür regnet, weiss es nicht. Ein Messwert der
  Station am Haus, ein Regenmelder oder Blitzdaten kommen nicht vor.
  **Kein Blitzmesswert:** Die Blitze sind Kulisse für den Code «Gewitter»,
  kein Zeichen, dass es gerade blitzt.
- **Keine Teilchen im 3D-Raum.** Tropfen und Flocken sind Streifen über dem
  Bild, die Welt kennen sie nur als Ort, Boden und Dach (nicht die Wände).
  Es gibt keine Pfützen, keinen Schnee auf den Dächern, keine nassen Flächen,
  und in einem Fenster des Hauses sieht man den Regen nicht anders als auf
  dem Dach.
- **Der Himmel ist nur getönt**, nicht ersetzt: Sonne, Mond und Wolken von
  NeonPlan bleiben, wie sie sind; die Wolkenbank ist gemalt.
- **Die Feldnamen der neuen Wetterwerte sind ungeprüft.** `cloud_cover`,
  `wind_speed_10m`, `wind_gusts_10m` und `wind_direction_10m` stammen aus dem
  Wissen über Open-Meteo, nicht aus einem Abruf (dieser Stand wurde ohne
  Netz gebaut). Lehnt der Dienst einen Namen mit 400 ab, fragt der Hub
  gleich noch einmal mit `temperature_2m,weather_code` allein - Wetterkarte,
  Regenvorwarnung, Giessen und Winterlage laufen weiter, das Haus
  zeichnet dann ohne Wolken- und Windwerte (der Code allein trägt Regen,
  Schnee, Nebel und Gewitter), und der Hub schreibt **eine Warnzeile**
  («Open-Meteo lehnt die Felder … ab») ins Log - mit dem Satz aus der Antwort
  des Dienstes, der den abgelehnten Namen nennt (`ablehnungsgrund`: erst
  «reason», auf 200 Zeichen gekürzt; der Reason-Satz von aiohttp allein,
  «Bad Request», sagt es nicht). **Am ersten Lauf im Haus
  im Hub-Log nachsehen**; steht die Zeile dort, den Namen in
  `CURRENT_ERWEITERT` (`integrations/weather.py`) richtigstellen.
- **Ein Zug, der auf dem Fenster beginnt und ausserhalb weitergeht, dreht
  das Haus** ab dem Verlassen des Fensters mit (gemessen). Den Zeiger am
  Fenster festzuhalten machte es schlimmer; ein Zug, der ganz im Fenster
  bleibt, lässt das Haus stehen.
- **Kosten.** Gemessen auf dem Hauptfaden (Chromium, Software-GL, 1180 × 820,
  **nach zwölf Sekunden Einschwingzeit**, dreimal drei Sekunden;
  Aufgabenzeit des Hauptfadens in Prozent einer CPU): Stufe «aus» und
  **klarer Himmel** 0,1 bis 0,2 % (null Zeichnungen, null Stilberechnungen);
  **Wolken, Nebel** und «sparsam» bei Wolken oder Regen rund 1 % (7
  Stilberechnungen in der Sekunde); mit «voll» Niesel, Regen und Starkregen
  9 bis 12 %, Gewitter 9 bis 11 %, Schnee 14 bis 16 % (60 Stilberechnungen,
  20 Zeichnungen in der Sekunde). Die Zeichenzeit je Bild liegt im Mittel bei
  rund 0,1 ms (grösster Wert 3 ms; Starkregen 408 Teilchen). Darin steckt
  die Schleife der Bühnenhilfe (60 Schritte in der Sekunde, 20 davon
  zeichnen) und das Zusammensetzen der Leinwände. Die früheren Zahlen
  (5 bis 12 % bei Klar und Wolken) waren vor dem Einschwingen gemessen
  und enthielten die Wanderung der Wolkenbank bei klarem Himmel: Eine
  Animation an einem Element mit `display:none` kann Chromium nicht auf
  den Kompositor legen und tickt sie auf dem Hauptfaden (60
  Stilberechnungen in der Sekunde, 6 bis 8 % einer CPU, ohne dass etwas zu
  sehen wäre). Seither gilt für Anzeige **und** Wanderung dieselbe Frage
  (`wolkenbankSichtbar`), ein Test hält es fest. Ein Wächter senkt die
  Menge der Teilchen, wenn die Zeichenzeit steigt (in der Messung nie nötig:
  Güte 1). Auf echten Geräten ist das **nicht gemessen**.
- **Das Fenster liegt über dem Dock, nicht darauf.** NeonPlans Dock liegt
  über der Bühne und damit über dem Fenster; ragte das Fenster hinein, malte
  «Anzeige» über die Stufenzeile (gemessen auf 320 × 568). Das Fenster setzt
  sich deshalb **über die Oberkante des Docks** (`fensterRaum`, neu gelegt bei
  jeder Änderung der Bühnengrösse). Bleibt dabei weniger als 300 Pixel
  Höhe (320 × 568: 137), scrollt es und lässt Quelle, Erklärung der Stufe
  und Hinweise weg - die Bedienung bleibt. **Es überdeckt offen weiter**,
  was in der Bühne darunter liegt: auf Telefonen die Etagenkarten (390 × 844:
  die rechte Hälfte der Karten), auf 360 × 640, 375 × 667, 320 × 568 und
  querformatig 844 × 390 den Knopf «Rundgang» (gemessen: nur ihn, nicht die Raumkarte); das Fenster ist zum Schliessen da (×, Esc, der Knopf
  «Wetterlage»). Auf dem iPad (1180 × 820) liegt es frei.

## Kamerablick im 3D-Haus

Punkt 786. Das Haus zeigt, wo die Kameras hängen, was sie zuletzt gemeldet
haben und - auf Wunsch - ein Standbild. Das ist **HomePilots eigene Fassung**
(`kamera.js` neben `bruecke.js`), nicht NeonPlans gesperrtes Kamera-Cockpit:
Dessen Felder, Menüpunkte und Befehle fasst die Datei nicht an (ein Wächter
hält es fest). Beschriftet ist mit eigenen Namen: im Dock, in der Gruppe
«HomePilot», der Knopf **Kamerablick**; im Fenster «Zuletzt bewegt» und «Im
Blickfeld». «Kameras», «Spur», «Durch die Kamera schauen» und die Namen der
Bezahl-Erweiterungen kommen nirgends als Aufschrift vor (ein Test hält es fest).

**Was es tut.**

- **Marker.** An jeder Kamera, die im Plan steht, sitzt auf der gewählten
  Etage ein kleiner Knopf mit einer Kamera. Ist etwas erkannt, trägt er ein
  **Abzeichen** («Person», «Tier», «Fahrzeug», «Paket») - nur solange die
  Erkennung läuft oder höchstens fünf Minuten her ist (`FRISCHE_S`; das
  Alter rechnet die Seite mit, damit ein Abzeichen auch dann verschwindet,
  wenn keine neue Antwort kommt). Ein Tipp auf den Marker öffnet das Blatt.
  Die Marker sitzen in «Alle Etagen» **nicht** (dort zeigt NeonPlan auch
  keinen Pin). Ihre Ebene lässt jede Berührung durch (`pointer-events:none`);
  nur der Marker selbst nimmt den Tipp - Drehen, Zoomen und der Tipp auf ein
  Gerät gehen daneben ans Haus. Der Knopf misst **44 × 44 Punkte** (das übliche
  Ziel für einen Finger; NeonPlans Pins sind 34), gezeichnet ist darin ein
  Kreis von 30 (`MARKER_ZIEL`, `MARKER_KREIS`) - der Rand um den Kreis bleibt
  unsichtbar und fängt nur den Tipp.
- **Sichtfeld.** Ein Fächer auf dem Boden: 90 Grad und 4,5 m, bei einer
  Deckenkamera 360 Grad und 3 m (was NeonPlan selbst zeichnet, wenn der Plan
  nichts sagt); `fov` und `reach` des Plans gelten, wenn sie da sind. Der Hub
  rechnet den Fächer (`core/haus3dkamera.py`, rein) und **kappt ihn an den
  Wänden** der Etage - die Seite bekommt fertige Punkte. Null Grad zeigt nach
  +z, 90 Grad nach -x (`dx = -sin(r)`, `dz = cos(r)`); ein Test hält die
  Richtung fest, weil NeonPlan sie nirgends erklärt.
- **Im Blickfeld.** Im Blatt steht, welche Geräte im Fächer liegen («Licht
  Wohnzimmer, Bewegung Flur»), höchstens zwölf, mit **Namen nur von Geräten,
  die dieses Konto sieht** - ein Gerät, das der Stand verschweigt, nennt auch
  die Liste nicht.
- **Zuletzt bewegt.** Eine gestrichelte Linie mit Pfeil von Kamera zu Kamera
  und im Blatt als Satz («Garten → Flur → Eingang»). Das ist die
  **Reihenfolge, in der die Kameras zuletzt Bewegung gemeldet haben** - kein
  gemessener Weg einer Person; das steht auch so im Blatt. Die Kette bricht
  bei einer Pause von mehr als zwei Minuten zwischen zwei Meldungen, und was
  länger als fünf Minuten her ist, steht gar nicht darin. Zwei Personen
  unterscheidet sie nicht, und von dem, was zwischen den Kameras liegt, weiss
  sie nichts.
- **Wand.** Ein Tipp auf «Kamerablick» öffnet eine Wand: eine Kachel je
  Kamera (höchstens 16) mit Standbild, Name und Zustand, dazu vier
  Schalter - Marker, Sichtfeld, «Zuletzt bewegt», Bilder. Ein Tipp auf eine
  Kachel öffnet das **Blatt**: ein grosses Standbild, der Zustand, die
  Erkennungen mit Alter, «Im Blickfeld» und die Spur. Die Wand liegt über der
  Oberkante von NeonPlans Dock; auf dem Telefon rückt auch das Blatt über
  das Dock (gemessen: sonst verdeckten die drei Knöpfe und die Gruppe
  «HomePilot» die Mitte des Bildes). Ist auf dem Telefon ein Blatt offen,
  **tritt die Wand zurück** (sie wird verborgen, ihre Bilder pausieren) - sonst
  schaute ihr Kopf mit den Schaltern über dem Blatt hervor. Schliesst das
  Blatt, ist sie **sofort** wieder da (`blattZu` legt das Fenster selbst neu;
  die Bühne tut es nur bei einer Änderung - früher blieb die Wand unsichtbar,
  obwohl der Knopf leuchtete und die Bilder weiterliefen). Wer auf dem Telefon
  bei offenem Blatt «Kamerablick» tippt, will die Wand sehen: Das Blatt geht zu
  (`wandTritZurueck`). Auf kleinen
  Fenstern (niedriger als breit oder unter 400 Punkten) stehen die vier
  Schalter in **einer** Zeile; ist die Bühne niedriger als 300 Punkte, liegen
  die Kacheln in **einer** Reihe zum seitlichen Wischen (`wandGitterStil`) und
  das Bild im Blatt hat eine Obergrenze und steht eingepasst (`blattBildHoehe`). Das Blatt beachtet den Schalter «Zuletzt
  bewegt» wie die Bühne: ist er aus, steht die Spur auch im Blatt nicht.
- **Wand und Wetterfenster teilen sich den Platz.** Beide liegen unten rechts
  (Tablet) und sind sonst übereinander gelegen, der Text des einen schimmerte
  durch das andere. Seither schliesst das Öffnen des einen das andere
  (`fensterGruppe` in `buehne.js`: wer aufgeht, meldet es, die übrigen der
  Gruppe schliessen; jede künftige Stufe mit einem Fenster am selben Platz
  hängt sich mit einer Zeile ein).
- **«Livebild öffnen»** an der Kamerakachel im Raumblatt von NeonPlan öffnet
  das eigene Blatt (die Brücke gibt die Meldung `hass-more-info` für eine
  bekannte Kamera an die Seite weiter, `WERKZEUG.beiMehrInfo`, und sagt dann
  nicht noch «Name: Zustand»). Weil NeonPlans Raumblatt dann rechts steht,
  rückt das Blatt nach links; auf dem **Telefon** steht das Raumblatt unten
  und das Blatt rückt **an den oberen Rand** und ist höchstens 42 Prozent der
  Fensterhöhe hoch (`blattLage`, rein; gemessen bei 390 × 844: Blatt 12 bis
  454, Raumblatt ab 466 - vorher lagen nur Titel und 25 Punkte des Bildes
  frei). Eine unbekannte Kamera und jedes andere Gerät gehen den alten Weg.
  Auf einem **geteilten** Gerät ohne eigene Freigabe öffnet der Haken nichts
  (er gibt `false` zurück, der alte Weg läuft).

**Standbilder statt Video.** Die Seite holt ein Bild alle ~3 Sekunden je Kachel
der Wand (320 Pixel breit), im Blatt alle ~1,5 Sekunden (960 breit); gemessen
kamen im Blatt rund 2 Sekunden je Bild heraus, an der Wand rund 3,3
(der gemeinsame Taktgeber tickt in Schritten). Ein Bild geht als **Blob mit
`Authorization`-Kopf** her und wird mit `createImageBitmap` auf eine
Zeichenfläche gemalt - **kein** `<img>`, keine `blob:`-Adresse (der Wächter
verbietet beides), keine Adresse mit Zugang. Die **Content-Security-Policy
bleibt unverändert**: kein JPEG-Strom, kein `media-src`, kein HLS. Ein Bild
holt die Seite nur, solange Wand oder Blatt **offen** sind und das Haus
**sichtbar** ist; ist ein Blatt offen, holt nur dessen Kamera (die Wand
pausiert). Beim Schliessen werden die Bilder freigegeben (`close()` am
Bitmap; auch eines, das erst nach dem Aufräumen oder von einem früheren Lauf
fertig wird, schliesst sich selbst, ohne ein neueres zu überschreiben).
**Ein Bild, das nicht mehr kommt, sieht nicht aus wie ein Livebild:** fällt der
Abruf aus (Hub weg, 502, Controller hängt), bleibt das letzte Bild stehen,
bekommt aber nach 8 Sekunden die Zeile «Bild vor N s» (Wand: an der Kachel;
Blatt: eine Warnzeile, `data-hp-kamera-bildalter`) und wird nach 15 Sekunden
auf gut ein Drittel abgeblendet (`BILD_ALTER_ZEIGEN_MS`, `BILD_ABBLENDEN_MS`,
`bildAlter`, `bildAlterText`, rein). Sagt der Hub 403, 404 oder 409 (nicht
mehr freigegeben, Kamera weg oder im Privatmodus), wirft die Seite das Bild
sofort weg und nennt den Grund. Die Lage (`GET /api/haus3d/kameras`) fragt die Seite alle 5 Sekunden,
**nur wenn Marker, Wand oder Blatt etwas zeigen** - bei allem aus und
zugeklappter Wand gar nicht, und im verborgenen Rahmen nie.

**Der Hub.**

- `GET /api/haus3d/kameras`, lesend, `no-store`: die Kameras, die dieses Konto
  sieht, mit Zustand, Bewegung, Erkennungen (Art, läuft, Alter), Ort im Plan
  (Etage, Lage, Richtung, Öffnung, Reichweite, fertiger Fächer), «Im
  Blickfeld», die Spur und die Plan-Revision. Dazu `bilder` (darf dieses Konto
  Bilder bekommen?) und `geteilt` (ist es ein geteiltes Wandtablet?). **Nie**
  eine Adresse, ein Zugang, eine Koordinate oder die Kennung der Kamera im
  Hub - nur die Form, die NeonPlan ohnehin bekommt (`camera.<name>`).
- `GET /api/haus3d/kamerabild/{kennung}?breite=`: ein Standbild. **Eine**
  404 für «gibt es nicht» und «für dich nicht freigegeben» (die Antwort
  verrät nicht, dass es die Kamera gibt). Die Breite rastet auf feste Stufen
  **320 / 640 / 960 / 1280** (`stufe`, rein); ohne Wunsch 640. Ein Zugang in
  der Adresse (`?token=`) ist 401. Die Kette: Gast 403, nicht sichtbar 404,
  **Probierkonto 403** («Im Testmodus zeigt der Hub keine Kamerabilder.»),
  Kamera nicht erreichbar oder im Privatmodus 409 (mit Satz), kein Bild 409,
  Fehler der Kamera 502; beim Privatmodus wirft der Hub das letzte Bild der
  Kamera aus der Ablage.
- **Das Zugriffsprotokoll hat zwei Quellen, und beide stehen in `hub.audit`:**
  die Meldung der Seite (unten) **und die Bildroute selbst**. Wer den Zugang
  hat und `kamerabild` ohne die Seite aufruft, steht seit der zweiten Runde
  ebenfalls darin («Kamerabild angesehen (3D-Haus)», Benutzer, Adresse) - **ein**
  Eintrag je Betrachtung: Eine Zeile gibt es nur bei einem **neuen Aufruf** (60 Sekunden lang ging
  kein Bild an dasselbe Konto und dieselbe Kamera, `BILD_LUECKE_S`; ein Takt
  alle 1,5 Sekunden hält die Betrachtung am Leben und bleibt eine), nur wenn
  die Seite dieses Konto und diese Kamera nicht schon in der Pause (30 s)
  gemeldet hat (`bild_ausgeliefert`), und erst nachdem das Bild wirklich
  herausgeht - eine Absage (403, 404, 409) hinterlässt nichts. Ein offenes Blatt oder eine offene Wand holt alle 1,5
  bis 3 Sekunden ein Bild; der Takt schreibt darum **nicht** Zeile um Zeile,
  sondern bleibt hinter der Meldung der Seite verborgen.
- `POST /api/haus3d/kamerazugriff` (`{kameras: [...], wie: "blatt"|"wand"}`):
  die Meldung der Seite. Sie meldet **einmal je Öffnen** (Wand: alle
  Kameras mit Bild; Blatt: seine Kamera) und nie je Bild; der Hub schreibt
  dafür je Kamera eine Zeile in `hub.audit` («Kamerabild angesehen (3D-Haus,
  Blatt)» / «(3D-Haus, Wand)», mit Benutzer und Adresse, genau wie die
  anderen Zugriffe) - kein Bild, kein Text. Wer dieselbe Kamera auf
  dieselbe Weise innerhalb von 30 Sekunden noch einmal öffnet, steht nicht
  noch einmal darin (`Protokollpause`), sonst füllte ein Tipp-Spiel das
  Protokoll (1000 Zeilen Höchstmenge). Das Probierkonto hinterlässt keine
  Spur (`protokolliert: false`). **Eine unbekannte oder nicht sichtbare
  Kamera wird weggelassen**, die übrigen werden protokolliert (vorher
  verwarf eine einzige alte Kennung die ganze Anfrage); 404 gibt es nur, wenn
  **keine** bekannt ist, ein falscher Aufbau ist 422.
  Die Seite meldet erst, wenn es etwas zu melden gibt: ein Blatt, das vor der
  ersten Antwort aufgeht, oder Bilder, die erst später eingeschaltet werden,
  stehen trotzdem einmal darin. Sie merkt sich **je Kamera**, was gemeldet ist
  (Wand und Blatt getrennt): Eine Kamera, die erst nach dem Öffnen online
  kommt, wird nachgemeldet, ein Schliessen und Wiederöffnen der Wand meldet
  neu (sonst stünde das zweite Betrachten nie im Protokoll). Ein **verlorener
  POST** wird bis zu dreimal versucht (`PROTOKOLL_VERSUCHE`; nur bei Netzfehler
  und 5xx, nicht bei 404, 409, 413, 422 - `protokollAusgang`, rein) und gilt
  erst als gemeldet, wenn er durch ist. **Der Verbrauch am gemeinsamen
  Puffer:** `hub.audit` fasst 1000 Zeilen für alle Konten. Neben der Pause je
  Kamera und Art (30 s) hat jedes Konto ein **Stundenbudget von 120 Zeilen**
  für diese Kamerazeilen (`ZEILEN_JE_STUNDE`); ist es verbraucht, schweigt das
  Protokoll für dieses Konto bis zur nächsten Stunde, die Bilder gehen
  weiter - die Lücke ist lieber ein ehrliches Schweigen als ein Puffer, den ein
  Tippspiel in einer Stunde überschreibt. **Ganz still ist es nicht:** Der Hub
  schreibt dann einmal je Stunde und Konto eine Warnzeile ins Log
  (`haus3d ereignis=protokollbudget_leer wer=…`, ohne Kamera;
  `Protokollpause.budget_hinweis`). Die Zusage «wer hat die Haustürkamera
  angesehen» gilt nur im Rahmen dieses Budgets - eine Wand mit 16 Kameras
  braucht es nach acht Öffnungen auf; ob 120 im Alltag reichen, ist nicht
  gemessen. Die Zeile im Log des Hubs
  (`kamerazugriff wer=… wie=… anzahl=…`) nennt keine Kennungen.
- **Bildablage** (`core/haus3dbild.py`): je Kamera **ein** Abruf beim
  Controller in 1,5 Sekunden, gleichzeitige Abrufe werden zusammengelegt (ein
  Abruf, viele Antworten), ein neues Rohbild verwirft die alten Verkleinerungen,
  die Ablage fasst höchstens 48 Kameras, ein Rohbild, das 60 Sekunden niemand
  abholt, wandert hinaus, nur JPEG und PNG bis 12 MB werden behalten. Verkleinert
  wird mit **Pillow, wenn es da ist** - fehlt es, geht das **Original** hinaus
  (zu gross, aber ein Bild; ein Test hält es fest) und der Hub **warnt einmal
  je Prozess** im Log (`bild_ohne_pillow`). Pillow steht im Extra `bild`
  (`hub/pyproject.toml`; die Zeile im `Dockerfile` nennt es neben `ocr`, ein
  Test hält beides fest) - vorher kam es nur zufällig über `ocr` ins Abbild, und
  ein Wegfall von `ocr` hätte unbemerkt Originale ausgeliefert. Dasselbe gilt
  für die Tests: Die Pixelbreiten-Tests setzen Pillow voraus, und die CI
  installiert `.[dev]` - dort steht es darum ausdrücklich (vorher kam es nur
  über python-roborock herein, und ein Test hält die Zeile fest). Fehler werden nicht
  zwischengespeichert. Kein Anwendungsfehler ist 401, 403 oder 429 (die Brücke
  liest diese Zahlen hausweit als «Zutritt verloren» und «gebremst»); die einzigen 403 sind
  die **Rechte** (Gast, Probierkonto), und der Wächter von Punkt 784 kennt genau
  diese Ausnahme (`ERLAUBTE_STELLEN`).
- Die Kameras bleiben **gewöhnliche Geräte** im Stand: kein neuer Weg zu
  `dispatch_command`, keine Änderung an `_kamera`, `ARTEN`, `DIENSTE`; das
  Cockpit hat keinen Schaltweg.

**Wer es sieht** (alles am Hub entschieden, die Seite fragt nur):

| Konto | Marker, Zustand, Spur | Bild |
| --- | --- | --- |
| Besitzer, Bewohner | alle Kameras | ja |
| Kind **mit** Raumliste | nur die Kameras seiner Räume | nur die seiner Räume |
| Kind **ohne** Raumliste | **keine** - weder Marker noch Bild noch Spur noch ein Name unter «Im Blickfeld» | nein (404) |
| Probierkonto | ja (es ist nur lesend) | **nein**: 403 mit Satz, der Controller wird nicht gefragt |
| Gast | nein (403, schon am Eingang) | nein |
| Geteiltes Wandtablet | von sich aus **aus**, einschaltbar mit «Auf diesem Gerät einschalten» (siehe unten) | von sich aus aus, einschaltbar |

Dieselbe Menge nennt der Stand (`sichtbar()` in `api/routes/haus3d.py`:
Geräteliste plus die Kind-Regel); ein Test vergleicht die Kamera-Mengen von
`stand` und `kameras` für jedes dieser Konten. Auf dem **geteilten
Wandtablet** (`user.shared`; die Antwort trägt `geteilt`) sind Marker, Sichtfeld,
Spur und Bilder ohne eigene Wahl aus, **und die Wand ist gesperrt**: Der Knopf
«Kamerablick» zeigt dort nur den Satz «Die Kameras sind auf diesem geteilten
Gerät aus» und einen Knopf «Auf diesem Gerät einschalten»; solange er nicht
gedrückt ist, stehen weder Kameranamen noch Zustände noch Kacheln da, das
Blatt öffnet nicht (auch nicht über «Livebild öffnen»), und die Seite fragt den
Hub nach Kameras **nur ein einziges Mal** - gleich nach dem Start; diese erste
Frage klärt, dass das Gerät geteilt ist (gemessen: 390 × 844, Konto «Wand»:
insgesamt 1 Anfrage - auch 8 Sekunden nach dem Start, nach einem Tipp auf
«Kamerablick» und nach weiteren Tipps ist keine dazugekommen; 0
Bildanfragen). Die Antwort bleibt im Speicher der
Seite, ohne etwas zu zeigen; nach einer Pause (Seite verborgen) ist sie
vergessen, und die eine erste Frage kommt neu. Der Knopf
schaltet alle vier Schalter ein, speichert das und protokolliert wie jedes
Öffnen (`kameraFreigegeben`, rein). Vorher zeigte die Wand dort schon alle
Namen und «Person erkannt» - der Entscheid des Nutzers («Kamerawand
standardmässig aus») war nur für Bilder, Marker und Kegel erfüllt. Ein **Wandgerät** schliesst eine
offene Wand und ein offenes Blatt nach **drei Minuten ohne Berührung**
(Hörer nur dort und nur, solange etwas offen ist; die Uhr stellt nur eine
echte Berührung zurück, nicht ein Stand vom Hub). Einstellungen je Gerät:
`homepilot.haus3d.kamera` (siehe `docs/einstellungen.md`).

**Grenzen.**

- **Standbilder, kein Video.** Alle 1,5 bis 3 Sekunden, nicht flüssig. Wer
  Livebild braucht, nimmt die App. Ein Strom bräuchte `media-src`, das die
  Seite nicht erlaubt (Entscheid des Nutzers: unverändert).
- **Kein Weg einer Person.** Die Spur ist die Reihenfolge der Meldungen
  (siehe oben). Das Blatt sagt es.
- **Der Fächer kennt Wände, nicht Möbel, Türen und Fenster.** Er endet an der
  ersten Wand der Etage und geht durch jede Öffnung hindurch; eine Kamera hinter
  dem Sofa «sieht» das Sofa nicht. Er ist ein Anhalt, keine Sichtlinie.
  Auch nicht berücksichtigt: Kamerahöhe und Neigung, ein Zoom.
- **Mehr als 16 Kameras.** Die Wand zeichnet die ersten 16 (`wandKameras`);
  Bild- und Protokollziele werden aus **derselben** Liste gebildet, mit
  Bild und den ersten 16 davon - eine Kamera ohne Kachel wird weder geholt
  noch protokolliert (vorher zogen Ausfälle unter den ersten 16 Bilder für
  Kameras nach, die man nie sah). Wer mehr als 16 Kameras hat, sieht die
  übrigen über Marker und Blatt.
- **Es wird nichts erfunden.** Eine Kamera, die sich nicht meldet oder im
  Privatmodus ist, hat keine laufende Bewegung und keine laufende Erkennung
  (ihr letztes Alter bleibt höchstens als Alter stehen); der Marker ist
  abgeblendet, das Blatt nennt den Grund.
- **Ein Zug auf der Ansicht** lässt Kegel und Spur der Bühne ein Bild
  hinterherhinken (gemessen 13 bis 16 Pixel beim Gleiten der Etage auf dem
  iPad); darum ruhen Kegel und Spur, solange gezogen wird, und kommen ~180 ms
  nach dem Loslassen zurück. Die Marker bleiben stehen.
- **NeonPlans Raumblatt liegt über dem Kamerablick.** Das Blatt weicht ihm
  aus (Tablet: nach links; Telefon: nach oben, siehe «Livebild öffnen»). Nur
  dann: Wird das Blatt auf dem Tablet **aus der Wand** geöffnet (Tipp auf eine
  Kachel) und liegt NeonPlans Raumblatt nicht offen, steht es mittig oben und
  deckt die halbe Wand (gemessen 1180 × 820: rund 360 × 266 Punkte darüber);
  nichts wird unleserlich, aber die angetippte Kachel liegt darunter. Auf
  **sehr kleinen Fenstern** bleibt es knapp: bei 320 × 568 ist die Wand rund 107
  Punkte hoch (die Schalter in einer Zeile und ein Streifen Bild; NeonPlans
  Willkommensfenster und Dock nehmen den Rest; die Bühne selbst ist nur 301
  Punkte hoch, das Dock steht in einer Spalte darin), bei 844 × 390 (Telefon
  quer) sind Wand und Blatt rund 190 Punkte hoch. Dort liegen die Kacheln seit
  der dritten Runde in einer Reihe und das Bild im Blatt passt hinein (gemessen:
  die Kacheln ganz zu sehen, der Zustand darunter scrollt); bei 320 × 568
  bleibt es ein Streifen, den man scrollt. Mehr gibt die Bühne nicht her, ohne
  über das Dock von NeonPlan zu malen - **nicht weiter gelöst**.
- **NeonPlans Willkommensfenster** («Neu fürs Handy …») liegt am Telefon über
  der Kopfzeile des Blatts, wenn es oben steht (über «Livebild öffnen»), und
  verdeckt Titel und ×; das Bild bleibt sichtbar. Es steht nur bis zum ersten
  Wegklicken («Nein danke» oder «Ausprobieren») da und gehört NeonPlan - wir
  lesen und verschieben es nicht.
- **Das Zugriffsprotokoll ist kein Schloss.** Wer den Token hat und ohne die
  Seite am Hub fragt, steht darin (Bildroute, siehe oben) - aber **nur einmal je
  Betrachtung** und nur, wenn das Bild herausgeht; wer **nur** die Lage
  (`GET /kameras`) liest, hinterlässt nichts (sie enthält keine Bilder).
  Dass ein Betrachter unbeobachtet bleibt, schliesst das nicht aus: Die Zeile
  sagt «dieses Konto hat in dieser Minute ein Bild dieser Kamera bekommen»,
  nicht «hat es angesehen».
- **Der Plan nennt die Kameraplätze jedem Konto.** `building/get` (der Plan,
  den NeonPlan lädt) geht **ungefiltert** an jedes Konto und enthält die
  Kameraplätze (Kennung mit Namensteil, Lage, Öffnung, Reichweite) - auch für
  ein Kind ohne Raumliste und das Probierkonto. NeonPlan zeichnet davon
  nichts, und dieselbe Form gilt für alle Geräte; **Marker, Bild, Spur und
  Namen** kommen dagegen nur über `/kameras` und `/kamerabild`, und die sind
  gefiltert. Ein Filter im Plan-Lesen wäre falsch: Speichert ein Konto ohne
  Kamerarecht den Plan wieder, fielen die Kameras aus dem Plan (der Editor
  schreibt, was er bekam). Als Grenze festgehalten, nicht gebaut.
- **Kein Bild in der Kachel von NeonPlan - bewusst.** Die Kamerakachel im
  Raumblatt zeigt «Bereit» statt eines Bildes. Ein Bild dort ginge **nur**
  über `entity_picture` im Zustand, den die Brücke NeonPlan gibt (gegengeprobt
  am Wegwerf-Hub: Mit einer `data:`-URL dort zeigt die Kachel das Bild, ohne
  Verstoss gegen die Content-Security-Policy). Das hiesse aber ein Bild in
  `kern.states`, in einem Zustand, den jeder Stand vom Hub überschreibt, jede
  Neuzeichnung der Kachel mitschleppt und den die Brücke nach dem Schliessen
  des Raumblatts wieder bereinigen müsste - samt einer Frage an NeonPlans
  inneres Dach, ob das Raumblatt offen ist. Ohne ein Bild in `kern.states`
  geht es schon: «Livebild öffnen» an der Kachel öffnet das eigene Blatt mit
  dem Bild (siehe oben), und das ist der Weg. **Nicht gebaut.** Wer das Bild
  in der Kachel doch will, baut es mit derselben Rechteprüfung davor, nur als
  `data:`-URL und nur, solange das Raumblatt offen ist.
- **Ein Kind ohne Raumliste sieht auf den alten Wegen weiter alle Kameras** (die
  Kacheln der App und die Bildrouten der App): Der Entscheid gilt für das
  3D-Haus, ändert aber die Kacheln der Kinder nicht. Das ist offen (siehe
  «Wer was darf» - Kamerabilder).
- **Kosten.** Eine Wand mit vier Kameras holt 4 Bilder je 3,3 Sekunden. Am Hub
  gemessen (12 Betrachter, 20 Sekunden, 2160 Anfragen, rund 105 je Sekunde, vier
  Kameras): **12 Abrufe beim Controller je Kamera** (höchstens 14 erlaubt),
  Latenz im Mittel 4 ms, grösster Wert 213 ms; 42 MB übertragen. Auf echten
  Kameras (Protect) ist das **nicht** gemessen.
- **Ohne Pillow** gehen Originale hinaus (bei einer Kamera mit 1920 × 1080
  rund 200 bis 400 KB je Bild, wo ein Kachelbild 15 KB wäre); der Hub
  sagt es einmal im Log. Das Extra `bild` stellt Pillow sicher.
- **Safari/WebKit ist nicht gemessen** (nur Chromium): die Lage der Marker, die
  Wand über dem Dock, der Rückzug der Wand hinter das Blatt, `createImageBitmap`
  aus einem JPEG-Blob und die Abblendung alter Bilder sind dort ungeprüft.
- **Protect.** Die Grössenparameter von Protect (ob die Kamera selbst ein
  kleineres Bild liefert) sind **nicht** gemessen; der Hub verkleinert selbst.
  Eine echte Kamera mit Smart Codec antwortet nicht in 120 ms wie die
  Probe-Kamera.

## Bildschirmbild im 3D-Haus

Punkt 787. Ein Fernseher oder Monitor im gezeichneten Haus zeigt, was auf dem
echten läuft: die Farbe der App, ihren Namen und die Titelzeile; ein Bildschirm
kann stattdessen eine **gezeichnete Tafel** zeigen, wenn ein Fühler es verlangt
(«Fenster zu» auf blauem Grund), oder ein **Kamera-Standbild**. Das ist
**HomePilots eigene Fassung** (`bildschirm.js` neben `bruecke.js`), nicht
NeonPlans gesperrte Bildschirm-Erweiterung: Deren Felder, Befehle und Menüpunkte
fasst die Datei nicht an und beantwortet sie nicht (ein Wächter hält es fest).
Beschriftet ist mit eigenen Namen: im Dock, in der Gruppe «HomePilot», der Knopf
**Bildschirmbild**; im Fenster «Quelle», «Automatisch», «Kamera»,
«Fühler-Regeln», «Aus». «Live», «Screens» und die Namen der Bezahl-Erweiterungen
stehen nirgends als Aufschrift (ein Test hält es fest).

**Was es tut.**

- **Eine Ebene über dem Haus, kein Bild im Modell.** Für jeden Bildschirm legt
  die Seite eine Zeichenfläche (320 Punkte breit, im Speicher doppelt so fein)
  in die Bühne, **vor** `.fp3d-labels`, und stellt sie mit einer
  `matrix3d`-Abbildung (einer Homographie) genau auf die Bildfläche des Möbels.
  Die Ebene lässt jede Berührung durch (`pointer-events:none`): Drehen, Zoomen
  und der Tipp gehen ans Haus. Gezeichnet wird nur, was NeonPlan **nicht** schon
  hat - NeonPlans eigene Leuchtfläche bleibt darunter.
- **Welche Fläche.** Die Seite liest die Möbel aus `viewer.floors[i].floor.furniture`
  (mit einer Probe, ob die Felder da sind: fehlt eines, schaltet sich die Ebene
  still ab, das Blatt bleibt) und rechnet die Bildfläche je Art mit den Massen von
  NeonPlan 4.1.2, **gemessen** an dessen Möbeln: `tv_wall` (Breite und Höhe des
  Möbels abzüglich 2 cm Rand, 3 mm vor der Vorderseite), `tv_board` (Breite
  höchstens 1,45 m, Seitenverhältnis 1 : 0,56), `desk` (56 × 30 cm). Die vier Ecken
  gehen mit der Ist-Höhe der Etage (nicht dem Ziel der Gleitfahrt) und der Drehung
  des Möbels durch die Kamera von NeonPlan.
- **Wann gezeichnet wird, je Bild.** Nur auf der gewählten Etage («Alle Etagen»
  und andere Etagen zeigen nichts), nur von **vorn** (positive Fläche in
  Bildschirmkoordinaten), nur wenn die Fläche im Bild liegt, nur in Ruhe und nur,
  wenn nicht zu viel davor steht: Eine **Strahlenprobe** (7 × 5 Punkte,
  `viewer.rayAt`) misst, wie viel verdeckt ist; **mehr als 15 Prozent
  verdeckt = gar kein Bild** - ganz oder nicht, nie angeschnitten. Wo die Ebene
  nichts zeichnen darf (Rückseite, verdeckt, ausserhalb), sagt es das Blatt.
- **Nachführung.** Die Ebene folgt dem Haus bei jedem Bild der Bühne. Springt eine
  Ecke um mehr als 8 Pixel, wird ausgeblendet und kommt 150 ms nach dem
  Stillstand zurück (vorher kein Bild: ein Bild Rückstand beim Ziehen wäre
  sichtbar). Nach «Editor → 3D» findet die Seite das neue Haus selbst wieder
  (Auflösung von `viewer` und Bühne bei jedem Takt).
- **Inhalt.**
  - *Automatisch* (Standard): ein Fernseher, der läuft, zeigt die Farbe seiner App
    (aus einer Tabelle der bekannten Apps, sonst stabil aus der Kennung gerechnet
    und so weit abgedunkelt, dass weisse Schrift 4,5 : 1 erreicht), den **Namen**
    der App und eine **Titelzeile**; steht ein Titel da, trägt die Fläche dazu seinen
    **Anfangsbuchstaben** gross (so ist es bei Cast, Spotify und TuneIn). **Nie ein Bild von
    aussen** (kein Cover, kein Proxy: Entscheid des Nutzers). Zwillinge (Cast plus
    Android TV im selben Raum oder mit demselben Namen), Geisterbild und Konsolen
    behandelt der Hub wie die Live-Karte auf dem Sperrbildschirm
    (`core/livekarten.py`), nicht neu erfunden. Ein Schalter oder Licht ist an oder
    aus; ein Lautsprecher ist an und zeigt nichts.
  - *Kamera*: ein Standbild alle 5 Sekunden (320 Punkte), im offenen Blatt alle 3
    Sekunden (640). Es kommt über die **vorhandene Bildablage** und die Route
    `kamerabild` des Kamerablicks - dieselben Rechte, **keine zweite Ablage, keine
    neue Bildroute**. Zeigen mehrere Bildschirme dieselbe Kamera, holt der Takt
    **ein** Bild. Im Blatt-Takt (3 s) kommt nur das Bild **des Blatts** so oft; die
    übrigen Kameras bleiben bei ihren 5 Sekunden, und das grosse Bild beim Öffnen
    kommt sofort. **Ein Bild, das älter als 30 Sekunden ist, wird nicht mehr
    gezeigt** (die ruhige Fläche steht dann an seiner Stelle): Hängt der Controller
    und antwortet nur noch mit Fehlern, bliebe sonst das letzte Bild unbegrenzt
    stehen und sähe auf dem Fernseher aus wie das jetzige. Kürzere Aussetzer
    lassen das letzte Bild stehen.
  - *Fühler-Regeln*: bis zu 6 Regeln je Bildschirm («Fühler ist / über / unter
    Wert → Tafel»), die **erste zutreffende** gilt. Die Tafel ist **gezeichnet**:
    Farbe aus einer festen Palette, Symbol aus sechs (Ausrufezeichen, Haken,
    Kreuz, Tür, Tropfen, Person), Text bis 24 Zeichen. Der Fühler ist ein
    `sensor` oder `binary_sensor` - **nie ein Schloss, die Alarmanlage oder eine
    Kamera** (Hub und Seite prüfen es beide).
  - *Aus*: nichts.
- **Das Blatt.** Ein Tipp auf einen Bildschirm im Haus meldet NeonPlan als
  «mehr Info»; die Brücke reicht es an den **gemeinsamen Verteiler**
  (`WERKZEUG.beiMehrInfo`, seit Punkt 786; jede Erweiterung meldet an, welche
  Geräte sie beansprucht - der Kamerablick Kameras, das Bildschirmbild
  Bildschirme, Lautsprecher können später folgen). Das Blatt zeigt eine grössere
  Vorschau, was läuft, den Zustand und - für Berechtigte - den Abschnitt
  «Quelle». Wer das Bild einer gewählten Kamera nicht bekommt (das Probierkonto),
  liest dort «Quelle: Automatisch» und nicht «Kamera» - die Ebene zeichnet für ihn die
  Farbfläche, und das Blatt sagt dasselbe (`wirksameQuelle`). **Das Blatt schaltet nichts.** Ein Bildschirm, an den im Plan kein
  Gerät gebunden ist, erreicht das Blatt nur über die Liste im Fenster; ein Tipp
  auf einen **nicht verknüpften** Fernseher geht an NeonPlans eigenes Gerät dort
  (bestehendes Verhalten, nicht geändert).
- **Fenster.** Ein Tipp auf «Bildschirmbild» im Dock öffnet eine Liste der
  Bildschirme mit Zustand, dazu den Schalter für die Ebene. Das Fenster teilt den
  Platz mit Wand und Wetterfenster (`fensterGruppe`).

**Der Hub.**

- `core/haus3dbildschirm.py` (rein, testbar, in `mypy-sauber.txt`): Farben und
  Kontrast, `inhalt` (Zwillinge nur aus den Geräten, die das Konto sieht),
  Fühler-Regeln, die Prüfung der Einstellung (höchstens **40 Bildschirme**, **6
  Regeln** je Bildschirm, Texte bis **24 Zeichen**, Farbe nur aus der Palette,
  Möbel muss im Plan stehen und `tv_wall`, `tv_board` oder `desk` sein, Gesamtgrösse
  höchstens **16 KB**) und `bildschirm_moebel` (liest aus dem Plan nur `id`, `type`
  und `entity`; was NeonPlans Erweiterung im selben Möbel ablegt, liest und
  schreibt es nie; ein Möbel, das an ein Schloss, die Alarmanlage oder eine Kamera
  gebunden ist, gilt als nicht gebunden). **Kein Fehlersatz wiederholt Eingabe**:
  Der Name eines unbekannten Feldes steht nicht im Satz («Regel: unbekanntes
  Feld.»), denn ein einzelnes Surrogat darin (`"\ud800"`, gültiges JSON) liesse die
  Antwort nicht als UTF-8 schreiben - eine 500 statt der 422 -, und ein 15 KB langer
  Name stünde ganz im Satz. Texte, Werte und Zahlen prüft `_text`/`zahl_aus` auf
  Surrogate und nicht endliche Zahlen mit einem deutschen Satz; ein Test je
  Verschachtelungsstufe (Einstellung, Bildschirm, Quelle, Regel, Tafel) hält es fest.
- **Ablage:** `bildschirme.json` im Ordner `haus3d` neben der Datendatei
  (`core/haus3dablage.py`; Schlüssel ist die Möbelkennung, nicht die des Geräts;
  0600, reist mit der Sicherung, `reste_wegraeumen` lässt sie stehen). Plan und
  Möbel werden dafür nicht verändert. Fällt ein Möbel aus dem Plan, fällt seine
  Einstellung beim nächsten Speichern heraus; beim Lesen wird sie wie beim
  Speichern geprüft (die Datei kann aus einer Sicherung stammen).
- `GET /api/haus3d/bildschirme` (`no-store`): je Bildschirm des Plans, den dieses
  Konto sehen darf, `moebel`, `art`, `etage`, `entity` (Home-Assistant-Form), `an`,
  `app`, `farbe`, `schrift`, `titel`, `zeichen`, `quelle`, `bild` (soll die Seite
  ein Kamerabild holen?), die geltende `tafel` und `beobachten` (welche Geräte die
  Seite im Auge behalten soll, damit sie bei einer Änderung vorzeitig fragt). Dazu
  `geteilt`, `darf_einrichten`, `bilder` und `ausgelassen` (wie viele Bildschirme
  über den 40 der Liste hinaus fehlen; das Blatt nennt die Zahl). **Ein Gerät, das das Konto nicht sieht,
  kommt nicht vor** - kein leerer Eintrag. `regeln` und `auswahl` (Kameras,
  Fühler, Palette, Symbole) nur für den, der einrichten darf, und auch dort ohne
  Kameras und Fühler, die er nicht sieht; die Auswahl führt höchstens **200**
  Kameras und **200** Fühler (nach Kennung geordnet) und nennt in `auswahl.ausgelassen`,
  wie viele darüber hinaus fehlen - das Blatt sagt es in einem Satz, statt dass die
  Seite still kappt.
- `PUT` (und `POST`, weil die Brücke nur GET und POST kennt)
  `/api/haus3d/bildschirme`: setzt die Einstellung, höchstens 16 KB, **nur wer den
  Plan ändern darf** (`darf_zeichnen`: wer Geräte einrichten darf - Besitzer und Bewohner -
  und kein Probierkonto; kein Kind, kein Gast). Genannte Bildschirme ersetzen ihre
  Einstellung, `null` setzt zurück, die übrigen bleiben. Was **neu** gesetzt wird,
  prüft der Hub gegen das, was der Einrichtende selbst sieht: Eine Kamera oder ein
  Fühler, den es für ihn nicht gibt, ist eine 422 («diese Kamera gibt es nicht»,
  «diesen Fühler gibt es nicht»; beides klingt gleich - dasselbe Verschweigen wie
  beim Lesen) und keine Einstellung, die später still auf «Automatisch» zurückfällt;
  die bisherige Einstellung wird nicht noch einmal befragt (eine Kamera kann kurz
  fehlen). «Über» und «unter» nehmen nur endliche Zahlen wie die Seite («nan»,
  «inf», «1e999», «1_000» nicht); ein einzelnes Surrogat im Text ist ein deutscher
  Satz und nicht Pythons UTF-8-Meldung. Ein Körper, der nicht
  passt, ist 422 mit einem Satz; ein Fehler beim Schreiben 503; **die einzige 403
  ist die fehlende Berechtigung**.
- `POST /api/haus3d/bildschirmblatt`: schreibt **einmal je geöffnetem Blatt** eine
  Zeile ins Log (`haus3d ereignis=bildschirm_blatt wer=…`), nie je Bild, ohne
  Kameranamen und Titel; ein Bildschirm, den das Konto nicht sieht, ist 404. Das
  Speichern schreibt `haus3d ereignis=bildschirme_gesetzt wer=… anzahl=…`. Ein
  Kamerabild im Blatt steht im Zugriffsprotokoll wie jedes andere
  (`kamerazugriff` mit `wie: blatt`).
- Die Bildschirme bleiben **gewöhnliche Geräte** im Stand: kein neuer Weg zu
  `dispatch_command`, kein Eintrag in `DIENSTE` oder `ARTEN`, keine Änderung an
  `packs/list` und `license/get`. **Auf den echten Fernseher kommt nie ein
  Kamerabild:** Es gibt keinen Schaltweg und keinen Cast-Befehl dafür.

**Wer es sieht** (alles am Hub entschieden):

| Konto | Bildschirme | Kamera als Quelle | Einrichten |
| --- | --- | --- | --- |
| Besitzer, Bewohner | alle im Plan (Geräte, die er sieht) | ja | ja |
| Kind **mit** Raumliste | nur Bildschirme an Geräten seiner Räume | nur Kameras seiner Räume | nein |
| Kind **ohne** Raumliste | die, die es als Kachel sehen darf - **keine Kamera** | nein | nein |
| Probierkonto | wie ein Bewohner, aber lesend | **kein Bild**: `kamerabild` 403, die Ebene zeichnet die Farbfläche, ohne Satz, der etwas verriete | **nein** (PUT 403) |
| Gast | 403 (am Eingang) | nein | nein |
| Geteiltes Wandtablet | von sich aus **aus**, einschaltbar | wie ein Bewohner | wie ein Bewohner |

Eine Quelle, die der Betrachter nicht sehen darf, fällt **ohne Spur** auf
«Automatisch» zurück - ein Hinweis wäre schon ein Leck. Dieselbe Menge nennt der
Stand; ein Test vergleicht die Bildschirm-Mengen von `stand` und `bildschirme`
für jedes dieser Konten. Auf dem **geteilten Wandtablet** (`geteilt`) ist die
Ebene ohne eigene Wahl aus und nur über den Knopf einzuschalten; ein Wandgerät
schliesst eine offene Ebene und ein offenes Blatt nach **drei Minuten ohne
Berührung**; im verborgenen Rahmen gibt es **null Anfragen und null
Zeichnungen**. Der Schalter liegt in der Seite (Dock-Knopf), die Einstellung je
Gerät unter `homepilot.haus3d.bildschirme` (siehe `docs/einstellungen.md`); der
Inhalt je Bildschirm (Quelle, Regeln) liegt beim Hub, nicht im Gerät.

**Grenzen.**

- **Kein Bild im Modell, sondern eine Ebene darüber.** NeonPlans Möbel bleiben
  unverändert (Prüfsummen); die Fläche ist eine Rechnung, keine Auskunft von
  NeonPlan. **Die Kopplung an NeonPlan 4.1.2** (Masse der Bildflächen, die
  Felder `floors`, `camera`, `rayAt`, `floorBase`) hält ein Test gegen das
  mitgelieferte Bündel fest; **bei jeder Auffrischung von NeonPlan braucht es die
  Pixelprobe** (Fläche der Ebene gegen das gezeichnete Leuchten, am laufenden Bild: Ecken,
  Fläche und gemalte Pixel gegeneinander legen). Ändert NeonPlan eine Masszahl, wird
  der Test rot, nicht das Bild falsch.
- **Teilverdeckung: alles oder nichts.** Mehr als 15 Prozent verdeckt ergibt kein
  Bild; weniger zeigt es **ganz**, auch wenn ein Möbelstück ein Eck verdeckt. Die
  Probe misst 35 Punkte, nicht Pixel.
- **Standbilder statt Video.** Alle 5 Sekunden, im Blatt alle 3. Ein Strom bräuchte
  `media-src`, das die Seite nicht erlaubt (die Content-Security-Policy bleibt
  unverändert).
- **Kein Cover.** Die Seite zeigt nie ein Bild von aussen; was auf einem Bildschirm
  steht, sind Farbe, Name und Anfangsbuchstabe.
- **Ein Bild Rückstand beim Ziehen.** Die Ebene folgt im Takt der Bühne; beim
  schnellen Ziehen springt sie und wird ausgeblendet.
- **Listen sind gekappt.** Mehr als 40 Bildschirme führt die Liste nicht, mehr als
  200 Kameras oder Fühler die Auswahl im Blatt (Hub und Seite meinen dieselben
  Zahlen, ein Test hält es fest); was darüber liegt, ist im Blatt nicht wählbar, und
  das Blatt sagt, wie viele es sind. Die Auswahl ist nach Kennung geordnet, nicht
  nach Raum.
- **Ein Bild ist höchstens 30 Sekunden alt.** Danach zeigt die Ebene wieder die
  ruhige Fläche; eine Altersangabe gibt es nicht (der Kamerablick zeigt sie).
- **Bis zu 5 Sekunden Verzug im Zustand.** Die Lage kommt alle 5 Sekunden, eine
  Änderung eines verknüpften Geräts holt sie vorzeitig (frühestens alle 1,5 s).
- **Nicht verknüpfte Bildschirme** erreichen das Blatt nur über die Liste im
  Fenster; ihr Tipp im Haus geht an NeonPlans eigenes Gerät.
- **Ein Geteiltes Tablet gilt als Bewohner:** `darf_einrichten` ist dort wahr.
  Wer einrichtet und einen Fühler **nicht sehen darf**, verliert diese Regel beim
  Speichern (er bekommt sie nie zu Gesicht).
- **Schlösser und Alarmanlage kommen nirgends vor** - weder als Fühler noch als
  verknüpftes Gerät eines Bildschirms.
- **`variant` der Möbel** (Bauformen) ist nicht gemessen; Masse gelten für die
  Grundform.
- **Safari/WebKit** (Matrix3d, Reihenfolge der Bilder), **echte Fernseher und
  echte Kameras**, **grosse Pläne** und die **Last im Leerlauf eines Wandtablets**
  sind **nicht gemessen** (nur Chromium mit Software-GL).

## Durchsage im 3D-Haus

Punkt 788. Ein Tipp aufs Zimmer, ein Tipp auf einen Satz: Der Lautsprecher im
Zimmer spricht. Der Knopf heisst **«Durchsage»** und steht in der Dock-Gruppe
«HomePilot» (kein eigener Knopf in der Bühne). Er öffnet ein **Blatt**
(`durchsage.js`; auf dem iPad links neben dem Dock, 340 pt breit, auf dem
Telefon als Bodenblatt, immer deckend und unter den Meldungen und der Rückfrage
der Brücke). Es ist die **eigene Fassung** - nichts daran stammt aus einem
Bezahl-Pack, und die Beschriftungen nennen weder deren Namen noch einen
gesperrten Menüpunkt von NeonPlan.

**Was das Blatt kann.** Ziele: «Dieser Raum» (der in NeonPlan gewählte; die
Zuordnung Plan-Raum → Zimmer kommt vom Hub, `etagen[].plan` mit der
`area_id`, **nie** über den Namen im Plan), «Alle Zimmer», je Etage, und «Wo
sich etwas bewegt». **Gewählt ist nie von selbst «Alle Zimmer»:** Ohne
eindeutiges Zimmer (Zimmer ohne Lautsprecher, Plan-Raum ohne Zuordnung, Blatt
vor der Raumwahl) ist **kein Ziel** gewählt, die Sätze sind gesperrt, und die
Zeile sagt, was fehlt - sonst ginge «Zimmer antippen, Satz antippen» ins ganze
Haus. Auch ein früher gewähltes «Alle Zimmer» gilt beim nächsten Öffnen nicht
mehr. Eine Zeile «Geht an: …» nennt vor dem Senden, welche Boxen
sprechen und welche Zimmer ausfallen, mit Grund (kein Lautsprecher, Ruhezeit,
niemand). Darunter die Sätze (Zimmersätze, **meine Sätze** je Zimmer, die sechs
Standardsätze), bei lokaler Stimme ein Feld für einen eigenen Satz, vier
Lautstärken (30, 50, 70, 90; 70 vorgewählt), unten die Rückmeldung («Gesendet
an Küche.», mit der Uhrzeit im Verlauf). Das Zahnrad ⚙ gibt es nur für
Berechtigte: Ruhezeit je Zimmer, Sätze je Zimmer, und nur beim Besitzer der
Schalter «Kinder dürfen Durchsagen machen». Das Blatt schliesst 5 s nach einem
gelungenen Senden, solange nicht getippt wird; auf einem **Wandgerät** (die
Einstellung «Wandpanel» der App, nicht das Konto) hält es sich nie von selbst offen
(60 s Leerlauf). Die Brücke kennt das Konto nicht - sie sieht nur, ob die App das
Gerät als Wandpanel führt; ein geteiltes Konto im gewöhnlichen Browser (gemessen:
nach 70 s noch offen) schliesst deshalb nicht von selbst. Die **Rechte** des
geteilten Kontos (`user.shared`) dagegen entscheidet der Hub, siehe die Tabelle. Das Ereignis
`homepilot:durchsage-oeffnen` mit `{ raum }` öffnet das Blatt von aussen - der
Vertrag für die Lautsprecher-Karte; seit Punkt 789 löst es der Knopf «Durchsage
hierher» an der Klang-Karte und im Klang-Blatt aus (siehe «Klang im 3D-Haus»).

**Wer was darf** (am laufenden Hub je Konto gemessen, siehe unten):

| Konto | Blatt | Senden | Freitext | Ruhezeit einrichten | Ruhezeit übergehen |
| --- | --- | --- | --- | --- | --- |
| Besitzer, Bewohner | ja | ja, alle Zimmer | mit Piper | ja | ja |
| Bewohner mit Raumschranke | ja | nur die eigenen Zimmer | mit Piper | ja | ja |
| Kind, Schalter **aus** (Standard) | Hinweis «Durchsagen machen die Erwachsenen im Haus.» | 403 | 403 | 403 | 403 |
| Kind, Schalter an | ja (ohne eigene Zimmer: nur der Satz «Dir ist noch kein Zimmer zugeteilt …», keine Zimmerliste) | nur eigene Zimmer, **nur feste Sätze** (genau gleich, nie mit Anhang), höchstens 70 - im 3D-Weg **und** auf dem alten `/api/broadcast` | **nie** | 403 | **nie** |
| Gast | 403 (kein 3D-Haus) | 403 | 403 | 403 | 403 |
| Probierkonto | ja | angenommen, **kein Ton, keine Box** («(Testmodus)») | mit Piper, ebenso ohne Ton | 403 | nein |
| Geteiltes Wandtablet | ja | wie ein Bewohner, mit Ruhezeit | mit Piper | **nein** (403: Wer sie einfach ausschalten könnte, hätte sie nur umständlicher übergangen) | **nein** |
| ohne Token / `?token=` | 401 | 401 | 401 | 401 | 401 |

Ein **Kind ohne eigene Zimmer** (keine Raumliste, keine Kinder-Ansicht) darf auch bei
eingeschaltetem Schalter nirgends hin: «nur in die eigenen» heisst bei ihm nirgends,
nicht «überall». Das Blatt rechnet dasselbe wie das Senden (`kind_ohne_zimmer`): `darf.senden`
ist falsch, keine Zimmer, keine Etagen, `hinweis` «Dir ist noch kein Zimmer zugeteilt - die
Erwachsenen im Haus können das einstellen.» (Gemessen vorher: alle Zimmer, «Geht an: Küche
Lautsprecher», und jeder Satz scheiterte mit «Kein Lautsprecher erreichbar».)

Der Kinderschalter steht in `hub.data` (Haushaltsschalter, Standard **aus**),
den stellt nur der Besitzer (`manage_users`), und er gilt für den 3D-Weg **und**
den alten `/api/broadcast` gleich (`durchsage_urteil` in `routes/haus.py`).
Kinder bekommen nur die **festen Standardsätze**, nicht die Zimmer- und
persönlichen Listen: Eine Liste, die das Kind selbst schreiben könnte, wäre
sonst ein Weg für Freitext. Der Schalter sitzt **nur im Blatt** (⚙, Besitzer),
nicht in den Einstellungen der App: Das hält die App unberührt, und eine Zeile
dort wäre keine Notwendigkeit, nur Bequemlichkeit.

**Ruhezeit je Zimmer** (von-bis, über Mitternacht möglich, je Zimmer an/aus):
Sie gilt auf **drei** Wegen - 3D-Blatt, Durchsage-Kachel der App, Abläufe - und
auf diesen bei Brand und Alarm nicht. Auf neun weitere Stellen, die selbst sprechen,
gilt sie **nicht** (siehe «Nicht erfasst»); die Doku sagt es nicht grösser, als der
Code ist, und ein Wächter-Test hält die Liste fest.
- *3D-Blatt:* Ruhende Zimmer fallen aus der Zeile «Geht an» aus und werden mit
  Grund genannt; sind alle ruhend, ist es ein 409 mit dem Satz, nichts geht.
  «Trotzdem senden» gibt es nur für Besitzer und Bewohner.
- *Durchsage-Kachel der App* (`/api/broadcast`, `/api/broadcast/voice`): Ruhende
  Boxen werden ausgelassen (Antwort `geruht`); sind es alle, 409 `SATZ_RUHE`. Wer
  übergehen darf, schickt `ruhe_uebergehen: true` - **es gibt dafür keinen Knopf
  in der App**, nur das Feld der Schnittstelle.
- *Abläufe* (Aktion `broadcast`, `core/automation.py`): dieselbe Regel, ausser der
  Auslöser ist **dringend** (`ist_dringend`): ein Rauch- oder Gasmelder, der **an**
  ist, oder die Alarmanlage **im Alarm** (`ausgeloest`, `brand`). Es zählt der
  Zustand, nicht die Art: Ein Ablauf auf «Anlage wird scharf» um 22:30 oder auf
  «Rauchmelder wieder aus» ist kein Notfall, eine Kamera mit blosser Bewegung auch
  nicht. Was als Melder zählt, fragt `ist_dringend` bei der Brandmeldeanlage
  (`brandmelder.ist_melder`/`meldet`) - **dieselbe** Frage, keine zweite Liste: Auch
  eine Kamera, die einen piependen Melder *hört* (`detected_smoke_alarm`,
  `detected_co_alarm` auf «an»), ist ein Rauchmelder, und ein Ablauf auf sie spricht
  in der Ruhezeit (vorher schwieg er, während die Anlage selbst Alarm gab).
  Das Wort gab es vorher nicht; Brand und Alarm selbst rufen die Sprachausgabe
  weiter direkt und kennen die Ruhezeit nicht.
- **Gruppen und Boxen ohne Zimmer:** Sobald **irgendwo** eine Ruhezeit gilt, sind
  auch sie still (`irgendwo_ruhe`, `ruhende_boxen`) - eine Cast-Gruppe spielt auf
  ihren Mitgliedern mit, und eine Box ohne Zimmer kann im Kinderzimmer stehen;
  sonst wäre «an alle» der Weg um die Nachtruhe herum. Im 3D-Weg nimmt «Alle
  Zimmer» zimmerlose Boxen dann nicht mit (der Eintrag «Ruhezeit» in
  `uebersprungen` nennt **kein** Zimmer: wo Ruhezeit gilt, geht die Person nichts
  an, die es nicht sehen darf). «Trotzdem senden» nimmt sie mit. Gilt gerade
  nirgends eine Ruhezeit (Fenster zu, ausgeschaltet, keine eingerichtet), ändert
  sich nichts.
- **Nicht erfasst** (Grenze, kein Versehen): die übrigen Stellen, die selbst
  sprechen - die Durchsage-Schritte von **Szenen** (`scenes._announce`), Timer-
  Ansagen, Heimgruss, die Klingelton-Ansage (`ton.py`), Jarvis, Konsolenwache, der
  Ofen-Wächter (`watchdog.py`), und natürlich Alarmanlage und Brandmeldeanlage
  selbst. Bei Szenen ist das Absicht: Eine Szene kann aus einem Alarm-Ablauf
  kommen, und die Ausnahme für Brand und Alarm ginge auf dem Weg dorthin verloren.
  Die Ruhezeit gilt also auf **drei** Wegen: 3D-Blatt, Durchsage-Kachel, Abläufe.
  **Wächter:** `test_jede_stelle_die_spricht_ist_entweder_in_der_ruhezeit_oder_mit_grund_ausgenommen`
  (`test_haus3ddurchsage.py`) sucht jeden Aufruf von `say.speak` und `say.play_audio`
  im Quelltext und verlangt für jede Datei eine Einordnung mit Grund; wer eine neue
  sprechende Datei anlegt - oder eine der neun die Ruhezeit fragen lässt -, fällt
  dort durch und führt diesen Absatz nach.
- Die Ruhezeit richtet nur ein, wer Geräte bearbeiten darf (`edit_devices`), nie
  das Probierkonto und **nie ein geteiltes Wandtablet** (403).

**Freitext und die Stimme.** Alles, was nicht einer der **sechs festen Sätze**
ist (`ist_fester_satz`), geht **nur** über die lokale Stimme (Piper) - ein
getippter Satz, aber auch ein Satz aus «Eigene Sätze je Zimmer» oder aus der
persönlichen Liste: Die schreibt jeder Erwachsene frei, und sie wären sonst ein
Umweg, denselben Text doch an Google zu schicken (so war es in der ersten
Fassung; die Prüfung hat es gefunden). Ist Piper nicht eingerichtet, lehnt der
Hub mit einem Satz ab («Für eigene Sätze braucht der Hub eine lokale Stimme -
sonst ginge der Text an Google. Die fertigen Sätze gehen auch ohne.»), und
**nichts** geht nach aussen; das Blatt blendet das Feld dann mit diesem Hinweis
aus (`freitext_moeglich` in der Antwort). Die festen Sätze laufen wie in der App
heute (Vorrat, dann Piper, dann gTTS - nichts daran geändert); liegt ein Satz
schon im Vorrat (einmal gesprochen), geht er ohne Piper durch. **Freitext kommt nie in
den Vorrat** (`say.audio_fuer(…, merken=False)`): Der Vorrat liegt bis zu 40 Sätze lang
auf der Platte (`say-cache`), überdauert den Neustart und wird von «Verlauf löschen»
nicht berührt - ein «Verlauf ohne Text», dessen Ton daneben im Vorrat läge, wäre keiner.
Die festen Sätze bleiben drin, wie die App es seit je tut; Piper ist lokal, das erneute
Sprechen kostet nichts. Das Blatt **graut** Zimmer- und persönliche Sätze aus, die der
Hub ohne lokale Stimme ablehnen würde (`saetze_gesperrt` der Antwort, vom Hub gerechnet:
Freitext, nicht im Vorrat), und nennt den Grund unter der Gruppe; ein Satz aus dem Vorrat
bleibt anklickbar. **Grenze:** Auf
dem alten Weg (`/api/broadcast`, die Durchsage-Kachel) gilt diese Regel nicht -
dort geht jeder Text über gTTS, wie schon vor Punkt 788; die Kachel gehört
nicht zu diesem Blatt. `say.audio_fuer(hub, text, nur_lokal)` ist die herausgelöste
Stimme, `speak()` benutzt sie unverändert.

**Der Verlauf hat keinen Text.** Je Person «gesendet an <Ziel> um <Zeit>»,
höchstens 10 Zeilen, 7 Tage, löschbar, nur die eigenen - es gibt deshalb kein
«erneut senden» für einen getippten Satz (die Sätze der Liste tippt man neu an).
Das Log schreibt eine Zeile `haus3d_durchsage user=… ziel=… boxen=n ok=n`, **nie**
den Text, nie Zimmer- oder Kameranamen; im Testmodus kommt kein Verlauf dazu.

**Zeichen, die sich nicht schreiben lassen.** Gültiges JSON darf ein einzelnes
Surrogat tragen (`"a\ud83d"`); Python liest es, schreiben lässt es sich nicht.
In der ersten Fassung kam so ein Satz in die Ablage, und danach scheiterte jeder
Schreibvorgang des Hubs und der Takt, der ihn ruft, bis zum Neustart (jede
Antwort mit dem Satz war eine 500). Dieselbe Falle stand an jeder Route, die einen
Namen oder Text annimmt: `PUT /api/entities/{id}/meta` (der Name eines Geräts) und
die Umbenennung eines Zimmers kannten sie nicht (gemessen: 500 auf jede Liste der
Geräte, und der Wert stand danach in der Datendatei). Darum steht die Prüfung **einmal
vor allen Routen**: Eine Zwischenschicht (`api/unschreibbar.py`, `UnschreibbarWaechter`)
liest jeden schreibenden Körper bis 4 MiB - ohne Rücksicht auf den Inhaltstyp, denn die
Durchsage-Routen lesen jeden Körper als JSON, und eine fremde Seite kann `text/plain`
senden - und antwortet auf ein einzelnes Surrogat mit **422** und einem deutschen Satz;
sie liegt innerhalb der CORS-Schicht, damit die Web-Fassung den Satz lesen darf. Der
Normalfall kostet eine Suche nach `\u` + `d8`…`df` und sonst nichts. Dahinter bleiben die
Prüfungen der Routen die zweite Linie (für Körper über 4 MiB): `kodierbar` in
`core/haus3ddurchsage.py` (auch an `/api/broadcast`), `schreibbar` in
`core/einstellungen.py` (`PUT /api/prefs`, `/api/houseprefs`). Das Blatt liest solche
Zeilen nie. Die letzte Sicherung ist `DataStore._write`: Es **ersetzt** das Zeichen durch
U+FFFD, im Speicher und auf der Platte. (Die erste Fassung schrieb es als `\uXXXX`-Escape,
gültiges JSON, das beim Laden unverändert zurückkam: Der Giftwert blieb auf der Platte,
und nach jedem Neustart scheiterte dieselbe Antwort wieder.) **Grenze:** Nachrichten am
WebSocket gehen nicht durch die Schicht; was sie speichern, tun sie nicht mit Namen oder
Texten aus der Nachricht.

**Wohin es geht.** Nur Boxen, die `media_player` sind, `play_url` können,
erreichbar sind, **keine Gruppe** und **kein Bildschirm** (`has_screen`: ein
Cast-Fernseher ist nie Ziel, auch nicht von Hand wählbar). «Wo sich etwas
bewegt» zählt ein Zimmer mit Melder, der jetzt anzeigt oder höchstens 600 s her
ist (Kamera mit Bewegung: 180 s); ein Zimmer **ohne Melder** ist nie «belegt».
Wird niemand gefunden, geht **nichts** hinaus: «Gerade hat sich nirgends etwas
bewegt.» und ein ausdrücklicher Knopf «An alle senden?» - kein stiller Rückfall.
Der Hub bekommt nur die Liste, die die Person sehen darf; was sie nicht sieht,
kommt weder als Ziel noch als «übersprungen» noch in einer Etage vor.

**Wie gesendet wird.** Je Box **gleichzeitig** (höchstens 8, Frist 15 s je Box)
über die **Befehlsroute der Kachel** (`play_url`, Lautstärke): Kindersperre,
Raumschranke, Probierkonto, Zugriffsprotokoll und der Nachtruhe-Deckel des
Tonmeisters greifen dort - ein eigener Weg zu `dispatch_command` ist nicht da
(ein Wächter-Test sucht ihn). Vor jeder Lautstärkeänderung merkt der Hub den
Zustand der Box (`ton.zustand_merken`), danach stellt er ihn als eigene Aufgabe
wieder her (`ton.durchsage_zurueck`); je Box hält eine **Sperre** die zweite
Durchsage zurück (höchstens 15 s, dann «Es läuft gerade eine Durchsage.»). Ein
Doppeltipp innerhalb von 3 s ist ein 409 («Eben schon gesendet.»), mehr als 8
Durchsagen je Minute auch (409). Der Platz wird vor der Tonerzeugung belegt (sonst
liefen zwei schnelle Tipps beide in die Stimme), aber **freigegeben**, wenn nichts
hinausging (Ton oder Adresse scheitern, keine Box erreicht): Derselbe Satz darf
dann gleich noch einmal. Der Verlauf nennt, wer wirklich dran war: «Alle Zimmer»
nur, wenn alle dran waren, sonst die Zimmer («Wohnzimmer, Küche»), bei «Wo sich
etwas bewegt» mit den Zimmern in Klammern. Für eine Person mit Raumschranke
heisst «Alle Zimmer» alle **ihre** Zimmer. Anwendungsfehler sind nie 401, 403 oder 429:
Die Brücke deutet diese hausweit als «Zutritt verloren» und «gebremst». Die
einzige 403 ist die der fehlenden Rechte (`durchsage_recht_fehlt`).

**Routen** (alle nur mit Token im Kopf; Gast 403, `?token=` 401):
`GET /api/haus3d/durchsage` (Zimmer, Boxen, Etagen, Belegung, Ruhezeiten, Sätze,
Verlauf, `darf`, `freitext_moeglich`), `POST /api/haus3d/durchsage` (senden),
`POST …/ruhe`, `POST …/saetze`, `POST …/verlauf` (löschen), `POST …/einstellung`
(Kinderschalter). Hub: `core/haus3ddurchsage.py` (rein), `core/haus3ddienst.py`
(Ablage in `hub.data`), `api/routes/haus3ddurchsage.py`.

**Einstellungen** je Gerät liegen in der Seite (`homepilot.haus3d.durchsage`:
Lautstärke, Ziel-Vorwahl); eigene Sätze je Zimmer sind **persönlich**
(`durchsageRaeume`, höchstens 8 je Zimmer, 200 Zeichen). Übersicht in
`docs/einstellungen.md`.

**Grenzen.**
- **Nur Google Cast** (`play_url`) ist ein Weg. Boxen ohne `play_url`
  (andere Hersteller, AirPlay) erscheinen nicht als Ziel.
- **Keine Personenortung.** «Wo sich etwas bewegt» sagt, wo ein Melder
  anschlug - nicht, wer dort ist.
- **Musik wird unterbrochen und danach wiederhergestellt**, nicht leiser
  gestellt («leiser statt unterbrochen» ist nicht gebaut: Cast gibt es nicht her,
  ohne Zustand zu verlieren).
- **Fenstergrössen** (Chromium, gemessen, mit und ohne die eigene
  Einstellungsleiste von NeonPlan, die die Chips um 85 pt nach unten schiebt): Das
  Blatt beginnt **unter dem Chip-Streifen** (die Oberkante der Bühne, nicht ein fester
  Zuschlag - der deckte bei offener Leiste «Obergeschoss», «Erdgeschoss» und «Küche»)
  und hört **über dem Dock** auf. Frei von Überdeckung: 1180 × 820, 1024 × 600,
  820 × 1180 und 844 × 390 (ohne Leiste), mit und ohne Leiste. **Grenze:** Bleiben
  zwischen Chips und Dock weniger als 200 pt (700 × 350; 844 × 390 **mit** geöffneter
  Leiste), rückt das Blatt nach oben und deckt die Chips - lieber sie als den Dock;
  dort schliesst das ×. Unter 700 pt Breite ist es ein **Bodenblatt** und deckt den
  Dock samt Gruppe (390 × 844, 320 × 568, 600 × 400) - auch hier schliesst das ×.
  Die Zeitfelder der Ruhezeit stehen in einer eigenen Zeile (Haken, Name und
  «Speichern» oben, von und bis darunter) und sind mit **AM/PM** (`10:00 PM`) und mit
  der **24-Stunden**-Anzeige (`22:00`, Chromium mit `--lang=de-DE`) bei 1180 × 820 und
  320 × 568 nicht abgeschnitten.
- **Telefon:** NeonPlan blendet sein Dock (`.fp3d-overlay`) aus, sobald ein Raum
  offen ist; der Knopf «Durchsage» ist dort nur **vor** der Raumwahl
  erreichbar, danach folgt das offene Blatt der Raumwahl. Gelöst durch den Klang
  (Punkt 789): Dessen Leiste bleibt auf dem Telefon bei offenem Zimmer sichtbar,
  und das Klang-Blatt hat je spielender Box den Knopf «Durchsage hierher»
  (gemessen, siehe «Klang im 3D-Haus»). Ein Zimmer **ohne spielende Box** hat
  diesen Weg nicht - dort bleibt es bei der Grenze.
- **Kinder auf dem alten Weg:** Der Kinderschalter gilt auch dort; ein Kind
  bekommt auch auf `/api/broadcast` höchstens Lautstärke 70 (ohne Angabe bleibt
  die Voreinstellung der Box), sagt dort aber wie im 3D-Weg nur feste Sätze.
- **Kein Mikrofon**, kein «Sprechen ins Haus» aus dem 3D-Bild.
- **Im leeren Haus** (noch kein Plan) gibt es keinen Einstieg (siehe oben).
- **Aus Punkt 783 noch offen** und hier nur benannt: Die Jarvis-Durchsage
  kennt keine Raumschranke, und der Küchen-Timer von Gast oder Kind sendet eine
  Push mit freiem Text.
- Nicht gemessen: **Safari/WebKit**, **echte Cast-Boxen**, **echte Stimmen**
  (Piper, gTTS), die **Tastatur** auf dem Telefon (`visualViewport` beim
  Tippen eines eigenen Satzes). Die Zeiten der Cast-Boxen (Haltezeit von
  `play_url`, Rückstellen) sind eine **Annahme**, keine Messung.

**Am laufenden Bild gemessen** (Wegwerf-Hub mit Demo und sechs nachgebauten
Cast-Lautsprechern, Plan mit zwei Etagen, Chromium mit Software-GL):
iPad quer 1180 × 820 (Blatt 340 × 508 bei 174/175, im Fenster, nichts
überdeckt: Dock, Etagenkarten, Raumblatt), Telefon 390 × 844 (Bodenblatt),
1024 × 600 (die Höhe des Blatts endet 10 pt über dem Dock; vorher überdeckte es
«Anzeige», «Zeitreise» und «Zurück», dafür `dockOben`), 844 × 390 (Unterkante
328 gegen Dock 338; vorher 387, das deckte drei Dock-Knöpfe) und 700 × 350
(Unterkante 244): kein Dock-Knopf überdeckt. Senden: genau **ein**
`play_url` je Box (Küche eine, «Alle Zimmer» fünf Boxen je einmal), Lautstärke
70; mit eingeschalteter Nachtruhe (Deckel 40) kommt aus einem Wunsch von 90 ein
`40`. Das Blatt blieb nach 4,2 s offen und war nach 6 s zu. Ziehen und Zoomen im
freien Bereich gehen bei offenem Blatt durch (die Kamera der Ansicht ändert
sich, das Blatt bleibt). Editor → 3D dreimal: Dock-Knopf und Blatt hängen sich
jedes Mal wieder an. Verborgener Rahmen (`display:none`, 60 s): **null Anfragen,
null Zeichnungen**, auch mit offenem Blatt. Rollenmatrix am Hub und im Browser mit
allen acht Konten wie in der Tabelle. Dabei **0** Verstösse gegen die
Content-Security-Policy, **0** Seitenfehler, **0** Anfragen nach aussen, **0**
Anfragen mit `token=` in der Adresse; die einzigen Anfragen sind
`GET /haus3d/durchsage.js`, `GET/POST /api/haus3d/durchsage`.

## Klang im 3D-Haus

Punkt 789. Wer im 3D-Bild eine Box spielen sieht, will sie dort auch anhalten:
Eine **Karte** über jedem Lautsprecher, der spielt, mit Titel, Zurück, Pause,
Weiter und der Lautstärke; ein **Ring** am Boden; **Linien** zwischen den Boxen
einer Gruppe; ein **Blatt**, in dem man Sender und Playlists auf eine Box
startet. Der Knopf heisst **«Klang»** und steht in der Dock-Gruppe «HomePilot»
(`klang.js`, neben `bruecke.js`, über `ERWEITERUNGEN` und `EIGENE_SKRIPTE`
geladen). Es ist die **eigene Fassung**: nichts daran stammt aus einem
Bezahl-Pack, und die Beschriftungen nennen weder dessen Namen noch einen
gesperrten Menüpunkt von NeonPlan (der Wächter sperrt auch «Kino»).

**Kein Cover aus dem Netz - und warum.** Der Hub holt **kein Bild** einer Quelle,
es gibt keine Route `klang/cover` und keinen Zwischenspeicher dafür, und keine
Adresse einer Quelle erreicht die Seite (ein Test sucht «http» in der Antwort
und in `klang.js`). Ein Cover ist eine Adresse bei Spotify, TuneIn oder einem
Cast-Gerät im Haus: Sie zu laden hiesse, dass der Hub fremde Server für das Bild
anfragt oder die Seite es täte - beides bräche «nichts verlässt das Haus». Statt
des Covers zeigt die Karte eine **Kachel mit dem Anfangsbuchstaben** des Titels
(sonst der Box) in einer von acht Farben. Die Seite rechnet Buchstabe und Farbe
**aus dem Titel, den sie live hat** (`buchstabeFuer`, `farbindexFuer`: FNV-1a
über die UTF-8-Bytes des kleingeschriebenen Titels), damit die Kachel nach
einem Titelwechsel nicht bis zur nächsten Abfrage (bis 30 s) den Buchstaben des
alten Titels trägt. Der Hub rechnet dieselbe Zahl (`farbindex`), und ein Test
hält beide Rechnungen gegeneinander, samt Umlauten, «ß», geschütztem
Leerzeichen und griechischen Buchstaben. Was als Leerraum zwischen Wörtern gilt,
steht **ausdrücklich** in beiden (`LEERRAUM` im Hub und in `klang.js`, dieselbe
Menge): `str.split()` trennt auch U+001C bis U+001F und U+0085, JavaScripts `\s`
dafür U+FEFF, und bei einem solchen Zeichen im Titel hätte die Kachel eine
andere Farbe gerechnet als der Hub; ein Buchstabe ist immer **ein**
Zeichen (aus «ß» wird «S», nicht «SS»). Die Palette steht in `klang.js`, ein
Test hält die Grösse gleich. Die Content-Security-Policy der Seite bleibt, wie
sie war.

**Was die Karte zeigt und kann.** Titel, Interpret und Lautstärke liest die Seite
**live aus `hass.states`**; die Route liefert nur, was NeonPlan nicht bekommt:
Dauer und Stelle, die Gruppen, die Quellen. Die **Stelle** rechnet die Seite
weiter (`stelle` + Zeit seit dem Abruf), nie über die Dauer hinaus, und sie steht
bei Pause still; einen **Balken** gibt es nur, wenn die Box Stelle und Dauer
meldet. Ein Tipp klappt die Karte auf (so auch der Haken `beiMehrInfo` bei Tipp
oder langem Druck auf den Pin): dann steht der ganze Titel (zwei Zeilen), eine
Tastenreihe, Stumm und der Regler (gesendet wird beim Loslassen, nie bei jedem
Pixel) und «Durchsage hierher». Zwei Boxen im selben Zimmer mit derselben Musik
teilen **eine** Karte («+ 1»); höchstens **sechs** Karten stehen im Bild, der
Rest hinter «+ n weitere». Die **aufgeklappte** Karte hat Vorrang vor allen
anderen (`vorrang` in `kartenSetzen`): Aufgeklappt ist sie die grösste und fand
sonst am schwersten Platz - gemessen fiel die angetippte Karte hinter «+ n
weitere», `offeneKarte` blieb gesetzt, und es gab keine Rückmeldung. Findet sie
auch so nirgends Platz (sehr niedrige Bühne, offenes Raumblatt, viele Pins), bleibt
sie nicht «offen und unsichtbar»: Das Klang-Blatt öffnet sich mit dieser Box
zuoberst. Eine Karte steht mittig über dem Pin (8 pt Luft);
stösst sie an eine andere Karte **oder an den Pin eines anderen Geräts** (NeonPlans
Pins liegen über der Ebene und machten eine Taste unbedienbar **oder an
NeonPlans eigene Flächen** - die Etagenleiste links und das offene Raumblatt
rechts, gelesen aus dem Dokument von NeonPlan, lesend und fehlertolerant -),
rückt sie **zuerst seitwärts**, dann nach oben, zuletzt unter den Pin - immer
mit einer Führungslinie. Gemessen stand vorher «Zurück» unter der Etagenleiste
und die Karte einer Box ganz unter dem Raumblatt: Ein Tipp traf NeonPlans
Fläche statt der Taste. Der Knopf «+ n weitere» steht **links von NeonPlans
«Rundgang»** (er lag vorher darunter und öffnete bei einem Tipp den Rundgang),
und es gibt **einen** davon, an Ort und Stelle fortgeschrieben - früher hängte
jede Zeichnung einen neuen an (19 übereinander nach einer Minute). Eine Box,
deren Pin im Bild nicht zu sehen ist (etwa hinter dem Raumblatt), bekommt keine
Karte, sondern zählt unter «+ n weitere». Fernseher und Beamer (Geräte mit Bild) bekommen **keine**
Klang-Karte; sie gehören dem Bildschirmbild. Auch ein `media_player` ohne Ton ist
keine Box: Als Lautsprecher gilt, wer Lautstärke stellen oder eine Adresse
abspielen kann (`set_volume`, `volume_up`, `play_url`, dieselben Befehle wie
`core/ton.LAUT_BEFEHLE`, ein Test hält sie gleich). Die Nintendo Switch
(`set_limit`) und der Plex-Server standen sonst unter «Wo soll es spielen?», und
ein Start dorthin fiel beim Zuspieler still auf eine andere Box zurück, während
die Seite «wird gestartet» meldete. Eine Gruppe (Cast-Multiroom) hat
keine Karte, sondern Linien und einen Eintrag im Blatt.

**Schmale Bühne (unter 700 pt).** Keine Karten im Bild, sondern eine **Leiste**
oben links (ein Chip «Küche · Titel», ab 472 pt Breite zwei, dahinter «+ n»;
rechts bleibt Platz für NeonPlans «Rundgang»; ist ein Zimmer offen, stehen
dessen Boxen vorn). Ein Tipp öffnet das Klang-Blatt, **mit der angetippten Box
zuoberst** (bei einem Tipp auf «+ n» oder den Dock-Knopf: die des offenen
Zimmers, dann der Rest). Das Blatt ist die ganze Bedienung: Jetzt läuft (je Box
Tasten, Regler, Balken, «Durchsage hierher»),
Wo soll es spielen? (vorgewählt die Box des Zimmers in NeonPlan), Favoriten,
Sender, Playlists, Gruppen, und die Einstellung «Karten und Ringe im Haus».

**Sender, Playlists, Favoriten starten** (`POST /api/haus3d/klang/spielen`
`{box, art: station|playlist, name}`): Der Hub sucht den Zuspieler **selbst** (nur
unter den Zuspielern, die diese Person sieht, und nur einen, der den Namen
wirklich in seiner Liste hat) und schickt `play_radio` oder `play_playlist` durch
die **Befehlsroute der Kachel** an die gewählte, **sichtbare** Box. Die Zuspieler
selbst (Radio, Spotify) bekommen keine Karte. Ein Doppeltipp (2 s) und mehr als
zehn Starts je Minute sind ein 409. `media_player.play_media` bleibt für NeonPlan
abgelehnt; `/api/media/{id}/move`, `/members` und `/favorites/{id}/play` benutzt
der Klang **nicht** (ein Test sucht sie im Quelltext, ebenso `ton.verschieben`).

**Wer was darf.**

| Konto | Karten und Leiste | Zurück, Pause, Weiter, Lautstärke, Stumm | Sender, Playlists, Favoriten |
| --- | --- | --- | --- |
| Besitzer, Bewohner | alle spielenden sichtbaren Boxen | ja, sichtbare Boxen | ja |
| Bewohner mit Raumschranke («Teilzeit») | nur Boxen der eigenen Zimmer | ja, nur dort | **403** mit Satz, im Blatt nicht angeboten - **auch wenn ein Zuspieler in einem ihrer Zimmer steht** (die Raumschranke zählt für sich, `darf_quellen`; vorher hing das nur daran, dass Radio und Spotify in keinem Zimmer stehen) |
| Geteiltes Wandtablet | wie ein Bewohner | ja | ja (wie ein Bewohner) |
| Kind | nur die eigenen Zimmer | ja, nur dort | **403** mit Satz, im Blatt nicht angeboten |
| Kind ohne Raumliste | wie die Kacheln: alles Sichtbare | ja | **403** |
| Probierkonto | sieht alles | Befehl wird nicht ausgeführt (Testmodus) | Antwort `sandbox: true`, kein Befehl |
| Gast | **403** am ganzen 3D-Haus | - | - |
| ohne Token / `?token=` | 401 | - | - |

**Warum das Blatt keine Sender anbietet**, sagt es mit je eigenem Satz: Wer nicht
darf (Kind, kein Steuerrecht), liest «Sender und Playlists starten die Erwachsenen
im Haus.»; mit Raumschranke «… die das ganze Haus sehen»; sieht ein Konto das Radio
und Spotify nicht, «Dieses Konto sieht das Radio und Spotify nicht …»; und gibt es im
ganzen Haus keinen Zuspieler, «Im Haus ist kein Radio und kein Spotify eingerichtet.»
(`SATZ_KEIN_ZUSPIELER_IM_HAUS`). Der alte Satz stand auch dort und sagte einem
Besitzer, der alles sieht, ihm fehle etwas. Der **Doppeltipp-Schlüssel trägt den
Namen** (Konto, Box, Art, Sender): Wer sich binnen zwei Sekunden für einen anderen
Sender auf derselben Box entscheidet, will den anderen und bekommt keinen 409 -
nur derselbe Sender auf derselben Box ist ein Doppeltipp.

**«Durchsage hierher»** erscheint nur, wo das Durchsage-Blatt gleich darauf
senden liesse: `darf.durchsage` ist dieselbe Rechnung wie `darf.senden` der
Durchsage (`haus3ddurchsage.darf_durchsagen`, von beiden Routen benutzt: ein
Kind erst, wenn der Besitzer es erlaubt hat und das Kind eigene Zimmer hat), und
die Box muss `play_url` können (`kann.durchsage`). Vorher sah jedes Konto ausser
dem Gast den Knopf, und ein Kind bekam danach «Durchsagen machen die
Erwachsenen im Haus». `darf.steuern` (jede Rolle ausser Gast) bleibt für die
Tasten; `darf.testmodus` sagt dem Probierkonto, dass seine Tasten nichts
schalten («Testmodus: Es wurde nichts geschaltet.») - sonst sähen sie tot aus.

Die Tasten gehen **nur** über `POST /api/haus3d/dienst` - die Befehlsroute der
Kachel mit Kindersperre, Raumschranke, Probierkonto und Protokoll; kein eigener
Weg zu `dispatch_command`, und der Quelltext-Wächter für `haus3d*` hält das fest.
Ein 403 gibt es hier nur, wo einem Konto ein Recht fehlt (`klang_recht_fehlt`, im
Status-Wächter namentlich erlaubt): Kind und fehlendes Steuerrecht («Sender und
Playlists starten die Erwachsenen im Haus.»), Raumschranke, oder ein Radio und
Spotify, die dieses Konto nicht sieht. Gibt es im ganzen Haus keinen Zuspieler,
fehlt niemandem etwas: Der Start ist dann ein 409 mit dem Grund `kein_zuspieler`.
Jeder Anwendungsfehler ist ein 404, 409 oder 422, nie ein
401 oder 429, weil die Brücke diese hausweit deutet (kommt 401 oder 429 aus der
Befehlsroute, geht der Code unverändert durch - er gilt für die Anmeldung, nicht
für diese Box). Eine Absage der Befehlsroute erreicht das Blatt als **fester
Satz je Statuscode** (`satz_zum_status`): Der Text der Befehlsroute trägt die
Kennung der Box oder die Adresse der Integration. Ein Körper mit einem `art`, das
keine Zeichenkette ist (Liste, Objekt, Zahl), ist ein 422 und kein 500. Das
**Log** nennt nur Zahlen, nie einen Titel, ein Zimmer oder einen Boxnamen - auch
im Fehlerfall: `ok=0 status=409` oder `ok=0 fehler=ValueError`, ohne den Text
der Ausnahme und ohne Traceback (der Text einer `ValueError` des Zuspielers nennt
alle Boxen). Dasselbe Muster steht in der Durchsage (`log.exception` in
`an_eine_box`) und beim Ablauf-Weg der Brücke (`schritt_gescheitert`); beide
sind unverändert geblieben.

**Ringe.** Ein Ring am Boden um jede spielende Box. Die Einstellung «Klang im
3D-Haus» (**aus / ruhig / bewegt**, ab Werk **ruhig**) liegt je Gerät im
Browser-Speicher unter `homepilot.haus3d.klang`. «Ruhig» sind zwei **stehende**
Kreise. «Bewegt» wachsen sie (Web Animations, keine eigene Schleife) - **nur**
solange in den letzten zehn Sekunden die Bühne berührt wurde, nie bei «Bewegung
reduzieren» des Systems. Ein Wandgerät bekommt dieselbe Voreinstellung (ruhig);
wer dort «bewegt» wählt, bekommt es mit derselben Berührungsregel.

**Gruppen: gezeigt, nicht gebaut.** Eine Multiroom-Gruppe zeichnet **Linien**
(ein aufspannender Baum, nicht jede mit jeder) zwischen ihren **sichtbaren**
Mitgliedern, aber nur wenn sie spielt und die Mitglieder bekannt sind. Die
Mitglieder holt ein **Hintergrunddienst** (`haus3dklangdienst.py`), nie die
Anfrage: höchstens eine Abfrage je Gruppe zugleich, erneuert nach 10 Minuten
(gemessen: Abfragen bei 5, 634 und 1243 s), nur solange die Gruppe spielt; eine
leere Antwort gilt als ungelesen und wird nach zwei Minuten wiederholt. Die
Route meldet `stand: unbekannt | gelesen`. Die erste Antwort nach einem Start des
Hubs sagt für eine spielende Gruppe «unbekannt» (die Mitglieder werden erst jetzt
gelesen): Die Seite fragt dann nach **4 s** noch einmal, höchstens **dreimal**
(`gruppenNachfragen`); gemessen standen die Linien nach 6 s statt nach 33 s. Eine
Box, die nie antwortet, wird vom Hub erst nach zwei Minuten wieder gefragt - bis
dahin gilt der Ruhetakt. Gibt es keine Gruppe im Haus,
entfallen Linien und Gruppeneintrag ohne Meldung. Gruppen bauen, ändern oder
Mitglieder verschieben kann der Klang **nicht**.

**Takt und Verborgenes.** Der Hub wird alle 30 s gefragt, bei offener Karte oder
offenem Blatt alle 5 s; im Modus **«aus» gar nicht**, solange kein Blatt offen ist
(vorher lief die Abfrage ohne etwas zu zeigen weiter; bei «ruhig» holt die Seite
sofort nach); ein Vergleich im Speicher alle 2 s (ohne Anfrage) bemerkt
eine Box, die neu spielt, und holt dann höchstens alle 5 s nach. Ein **verborgener
Rahmen** macht null Anfragen und null Zeichnungen.

**Grenzen.**

- **Wege:** Google Cast, Spotify und TuneIn (so, wie der Hub sie kennt). **Keine
  Sonos, keine Alexa.**
- **Multiroom nur gezeigt**, nicht gebaut (siehe oben).
- **Kein Cover**, keine Albumbilder (entschieden).
- **«Musik folgt der Bewegung»** ist seit Punkt 790 gebaut (eigener Abschnitt
  unten): Schalter an der Karte und im Blatt, `POST klang/folgen`, ein
  Auftragsdienst. `traeger_waehlen` (welcher Zuspieler eine Box trägt) ist seither
  an den Tonmeister (`ton.traeger_fuer`) und an diesen Dienst gehängt - nicht mehr
  «an keine Route».
- **Kein Mikrofon**, kein Suchen: Sender und Playlists sind die, die der
  Zuspieler in seiner Liste führt.
- Die Karte folgt nur **NeonPlan 4.1.2**: Sie liest `viewer.devicePins` (nur
  lesend, fehlertolerant; ein Test je Auffrischung hält die benutzten Felder
  fest). Fehlt das Feld, steht die Karte nach der Projektion aus der Lage des
  Geräts, nicht am Pin. Dazu liest sie **zwei Flächen aus dem Dokument von
  NeonPlan**, um ihnen auszuweichen: `nav.fp3d-thumbs` (Etagenleiste) und
  `fp3d-room-panel` (Raumblatt, der sichtbare Inhalt in seinem Schatten). Heisst
  eines in einer aufgefrischten Fassung anders, gilt die Anordnung ohne diese
  Fläche - die Karten liegen dann wieder darunter, wie vor dieser Nachbesserung;
  die Wächtertests für `buehne.js` prüfen diese beiden Namen nicht.
- **Ziehen, das auf einer Karte beginnt,** dreht die Ansicht wie eines, das auf
  einem Pin beginnt (gemessen: -28,2 Grad bei 120 pt, mit NeonPlans eigenem Pin
  derselbe Wert); ein Zug ausserhalb: ±82 Grad bei 150 pt. Das ist NeonPlans
  Schwelle, nicht unsere.
- **Eine Gruppe als Ziel** eines Senders steht im Blatt (der Hub nimmt Boxen und
  Gruppen an), ist aber nicht an einer echten Gruppe gemessen.
- **Sehr niedrige Bühne** (gemessen bei 760 × 400): Zugeklappte Karten können
  NeonPlans untere Leiste («Anzeige», «Zeitreise») teilweise überdecken - ihr
  weichen die Karten nicht aus, nur der Etagenleiste und dem Raumblatt. Bei
  1180 × 820, 1024 × 600, 1024 × 768 und 900 × 450 trat es nicht auf.
- **Ein offenes Blatt in einem verborgenen Rahmen** bleibt offen: Der Beobachter
  sieht nur das Panel von NeonPlan (Wechsel in den Editor), nicht den Rahmen. Es
  macht dabei keine Anfrage und keine Zeichnung, und niemand sieht es.

**Am laufenden Bild gemessen** (Wegwerf-Hub mit nachgebauten Cast-Lautsprechern,
einem Radio- und einem Spotify-Zuspieler, einer Gruppe und einem Plan mit zwei
Etagen; Chromium, Software-GL; 1180 × 820, 390 × 844, 1024 × 600):

- **Karte über dem Pin:** 8 pt Luft, Mitte 0 pt Abstand, wo nichts im Weg ist; wo
  Pins anderer Geräte stehen, weicht sie aus (bis 160 pt seitwärts, mit
  Führungslinie), keine Karte überdeckt eine andere oder einen fremden Pin.
- **Ziehen/Zoomen/Rad gehen durch:** ±82,1° bei ±150 pt auf freier Stelle mit
  Ebene, Rad über der Karte 16,8 → 9,5 (Abstand), auf freier Stelle 9,5 → 6,3.
  Der Regler dreht die Ansicht **nicht** (0,00°), auch nicht beim Ziehen über den
  Rand der Karte hinaus.
- **Tasten:** je ein `pause`, `play`, `next`, `previous` an der Box, alle über
  `POST /api/haus3d/dienst`; Regler: ein `set_volume`.
- **Sender und Playlist:** genau **ein** `play_radio`/`play_playlist` an der
  gewählten Box je Tipp (auch beim Doppeltipp), je ein `POST …/klang/spielen`.
- **Rollen** am Hub und am Bild mit allen Konten (Besitzer, Bewohner, Teilzeit, zwei Kinder, Gast, Probierkonto, Wandtablet, ohne Token) wie in der Tabelle;
  Gast 403, ohne Token 401, `?token=` 401; als Probierkonto kein Befehl bei der Box.
- **Editor → 3D** dreimal: Karte, Ring, Linien und der Dock-Knopf hängen sich
  jedes Mal wieder an, nichts doppelt. **Etagenwechsel:** Obergeschoss zeigt
  deren Boxen, «Alle Etagen» nichts, Erdgeschoss wieder die eigenen.
- **Verborgener Rahmen** (`display:none`, 60 s, mit offener Karte **und** offenem
  Blatt): **null Anfragen, null Zeichnungen**. Leerlauf sichtbar: 2 Abfragen und
  2 Zeichnungen in 60 s.
- **Ringe**, Zeichnungen je 5 s: ruhig 0; bewegt ohne Berührung 0 (die
  Animation läuft im Browser, nicht in unserem Code); bewegt mit Berührung 29-31
  (die der Ansicht, nicht die der Ringe), 11 s später wieder still; mit
  «Bewegung reduzieren» immer still; «aus»: keine Ringe. **Die Animation kostet
  keine unserer Zeichnungen** - was sie kostet, kostet der Browser, und das ist
  am Wandtablet nicht gemessen.
- **Lange Titel** (110 Zeichen, ein Wort von 67 Buchstaben): Karte, Blatt, Leiste
  ragen nirgends hinaus; die offene Karte schnitt zuerst 15 pt ab (drei Zeilen im
  Kopf), jetzt ist der Untertitel einzeilig.
- **Telefon:** NeonPlans Dock ist bei offenem Zimmer ausgeblendet (die drei
  HomePilot-Knöpfe messen 0 × 0); die Klang-Leiste bleibt sichtbar, ein Tipp
  öffnet das Blatt, «Durchsage hierher» schliesst es und öffnet das Blatt der
  Durchsage (das Dock-Problem der Durchsage ist damit für Zimmer mit spielender
  Box gelöst). Zuerst lag die zweite Leistenhälfte unter NeonPlans «Rundgang» -
  seither bleibt rechts Platz.
- **0** Verstösse gegen die Content-Security-Policy, **0** Seitenfehler, **0**
  Anfragen nach aussen (kein Cover!), **0** Anfragen mit `token=` in der Adresse.

**Nach der ersten Prüfung nachgemessen** (Chromium, Wegwerf-Hub, 1180 × 820,
1024 × 600, 820 × 1180): Mit Hit-Test (`elementFromPoint` durch alle Schatten) ist
jede Taste jeder Karte erreichbar, auch bei offenem Zimmer, und der Knopf «+ n
weitere» trifft an drei Punkten sich selbst und nicht den «Rundgang». Es steht
genau **ein** solcher Knopf im Dokument (vorher bis 19). Die Linien der Gruppe
erscheinen nach einem Neustart des Hubs bei 6 s (vorher 33 s). Als Kind (Raumliste)
steht «Durchsage hierher» nicht an der Karte; als Besitzer, Teilzeit und
Probierkonto steht er (die Boxen des Messhubs können `play_url`); das Probierkonto
bekommt beim Tipp auf «Pause» den Satz «Testmodus: Es wurde nichts geschaltet.».
Auf dem Telefon öffnet der Chip das Blatt mit seiner Box zuoberst.

**Nicht gemessen:** Safari/WebKit (nur Chromium), **echte Cast-Boxen und -Gruppen**
(`gruppen_mitglieder` an einer echten Gruppe, die Zeiten), **echtes Spotify und
TuneIn**, ein **Wandtablet** im Leerlauf mit bewegten Ringen, die Leiste neben
NeonPlans Hinweisfenster «Neu fürs Handy» (es überdeckt sie, bis man es weggetippt
hat), und ob der Leistenplatz oben links auf einem iPhone Pro Max dasselbe sagt.

## Musik folgt der Bewegung im 3D-Haus

Punkt 790, der letzte Teil des Klangs. Wer eine Playlist oder einen Sender über
den Hub gestartet hat und danach von der Küche in den Flur geht, will die Musik
nicht von Hand hinterhertragen. Am Schalter **«Musik folgt der Bewegung»**
(aufgeklappte Klang-Karte und Klang-Blatt, `klang.js`) legt man einen
**Auftrag** für diese Box an; der Hub zieht die Musik dann auf die Box im
Nachbarzimmer um, sobald sich dort etwas bewegt und es im Quellzimmer still
geworden ist. Es ist die **eigene Fassung**: kein Name und keine Schnittstelle
eines Bezahl-Packs.

**Es heisst «Bewegung», nicht «folgt dir» - und das ist Absicht.** Der Hub weiss
nicht, **wer** sich bewegt: Er kennt Bewegungsmelder und Kameras je Zimmer. Ein
Kind oder ein Haustier im Nachbarzimmer kann die Musik mitnehmen; im Blatt steht
dieser Satz (`FOLGEN_HINWEIS`), ein Test hält fest, dass keine Beschriftung «folgt
mir» oder «folgt dir» verspricht.

**Nur Musik, die der Hub selbst gestartet hat.** Mitnehmen lässt sich, was ein
Zuspieler (Radio/TuneIn, Spotify) auf die Box spielt: Der Hub stellt den
Zuspieler mit `play_on` auf die neue Box um. Musik, die jemand **direkt auf die
Box gecastet** hat (vom Telefon, aus einer fremden App), hat keinen Zuspieler, der
sich umstellen liesse: Dort fehlt der Schalter, und eine Zeile sagt warum («Diese
Musik hat der Hub nicht gestartet - sie lässt sich nicht mitnehmen.»). Dasselbe
gilt, wenn gerade nichts spielt, wenn **zwei** Zuspieler auf dieser Box spielen
(«Mehrere Zuspieler spielen auf dieser Box.»: lieber nichts als die falsche
Musik) und wenn das Quellzimmer **keinen Melder** hat (sonst wüsste der Hub nie,
dass man gegangen ist).

### Die Regel (rein, `core/haus3dfolgen.py`)

`folgen(auftrag, belegung, boxen, jetzt)` entscheidet nach dem Muster **bleibt /
zieht um / endet**, mit einem Schlüsselwort als Grund (kein Klartext aus
Zimmernamen). Reihenfolge: erst die Enden, dann das Quellzimmer, dann die Sperre,
dann das Ziel.

| Regel | Zahl | Grund beim Bleiben/Enden |
| --- | --- | --- |
| Das **Quellzimmer** muss einen Melder haben | - | `kein_melder` |
| ... und seit mindestens so lange **still** sein | 45 s (`LEERLAUF_S`; 44 genügen nicht) | `noch_da` |
| Wann es still wurde, muss der Hub wissen | - | `still_unbekannt` |
| Es darf **genau ein anderes Zimmer mit Box** belegt sein | - | `niemand`, `mehrdeutig` (zwei) |
| Im Zielzimmer steht **genau eine** Lautsprecher-Box, die die Person sehen darf | - | `mehrdeutig_box` |
| Gruppen, Fernseher, Beamer, Zuspieler sind **nie Ziel** | - | (zählen nicht) |
| Auf der Zielbox spielt nicht schon etwas | - | `ziel_besetzt` |
| Zwischen zwei Sprüngen mindestens | 120 s (`SPERRE_S`; 119 genügen nicht) | `sperre` |
| Nach einem Sprung die Gnadenfrist «unterwegs» | 60 s (`ANLAUF_S`) | (kein Ende) |
| Nach so vielen Sprüngen endet der Auftrag | 8 (`MAX_SPRUENGE`) | `zu_viele` |
| ... oder nach | 3 Stunden (`MAX_DAUER_S`) | `zeit` |
| Die Musik hält an (Pause, Ende) | - | `musik_haelt_an` |
| Kein Zuspieler trägt sie mehr / zwei tragen | - | `kein_traeger_keiner`, `kein_traeger_mehrdeutig` |
| Takt des Dienstes | 15 s (`TAKT_S`) | - |
| Aufträge im ganzen Haus / je Konto | 4 / 2 | 409 |

**Diese Zahlen sind geschätzt und im Haus abzustimmen.** Sie stehen als benannte
Konstanten oben in der Datei, mit dem Grund je Zahl: Melder halten ihr «an»
unterschiedlich lange (die Nachlaufzeit eines Funkmelders kann selbst eine Minute
sein), und wie schnell man durch den Flur geht, weiss nur das Haus. Die Grenzen
gelten **genau**: 45 s Stille genügen, 44 nicht; 120 s Sperre genügen, 119 nicht;
der achte Sprung ist der letzte; drei Stunden sind das Ende (Tests an jedem
Grenzwert). Der Weg Küche → Wohnzimmer → Flur geht ohne Rückprall; Küche →
Wohnzimmer → Küche scheitert an der Sperre.

**Ein Melder ohne je einen Wechsel hat keine Stille.** Aus `last_change` weiss der
Hub, seit wann ein Melder auf «aus» steht; ein Melder, der seit dem Start des Hubs
nie etwas gemeldet hat (und dessen Verlauf nicht geladen ist), hat keine Zeit.
Dann bleibt die Musik mit dem Grund `still_unbekannt` («Der Hub weiss nicht, seit
wann es im Zimmer still ist.») - ehrlicher als zu raten. Am Messstand fiel das auf,
und es heilt sich, sobald der Melder das erste Mal wechselt.

### Der Dienst (`core/haus3dfolgendienst.py`, `hub.haus3d.folgen`)

- **Aufträge nur im Speicher.** Ein **Neustart des Hubs beendet jeden Auftrag**
  (nichts wird gespeichert, auch nicht über `hub.data`); die Seite erkennt es an
  `hub_seit` und schreibt «Der Hub wurde neu gestartet - die Musik folgt der
  Bewegung nicht mehr.». `hub.haus3d.stop()` wartet auf den Takt und beendet ihn
  sauber. **Auch nach einer langen Pause des Hubs:** Ein echter Neustart (Docker,
  Bau) dauert länger als drei Abfragen (15 s), und nach drei Fehlschlägen wirft die
  Seite ihre Karten weg. Dass ein eigener Auftrag da war, steht deshalb in einer
  eigenen Merkzahl (`hatteAuftrag` in `klang.js`, bei jeder gelungenen Antwort
  nach dem Vergleich nachgeführt, in `ruhen()` vergessen) und nicht in den
  Karten; sonst schwieg die Seite gerade nach den echten Neustarts. Gemessen vorher
  mit 6 s Pause (Satz da) und 30 s (kein Satz, Schalter aus); der JS-Prüfstand
  hält die lange Pause fest, dazu die drei Gegenfälle (Hub lief durch, kein
  Auftrag davor, Auftrag schon vor der Pause beendet: kein Wort).
- **Das Quellzimmer gilt, wie es jetzt ist.** Der Dienst liest das Zimmer der
  Quellbox bei **jedem** Takt neu (nicht nur beim Anlegen und nach einem Sprung):
  Wer die Box in ein anderes Zimmer verlegt, hat der Musik ein anderes
  Quellzimmer gegeben - mit dem alten rechnete die Regel sonst bis zur
  Drei-Stunden-Grenze weiter («noch da» oder «kein Melder» im falschen Zimmer).
  Steht die Box in gar keinem Zimmer mehr, endet der Auftrag («Diese Box steht
  in keinem Zimmer.», Grund `kein_zimmer`).
- **Ein Auftrag je Box.** Der zweite auf derselben Box ist ein 409 («Die Musik
  folgt hier schon der Bewegung.», ohne Namen von Personen). Höchstens **4** im
  ganzen Haus, **2** je Konto (409 mit deutschem Satz).
- **Takt alle 15 s, nur solange es einen Auftrag gibt**, dann hält er an: kein
  Zeitgeber im Leerlauf (gemessen: 0 Durchläufe, `takt_laeuft: false`). **Jeder
  Auftrag läuft in seinem eigenen `try`:** Fehlte das, gab ein `HomePilotError` im
  zweiten Auftrag einen Fehler für alle (Fund der Messung mit dem Prototyp). Jetzt
  endet nur dieser eine mit dem Grund `fehlgeschlagen`; im Log steht nur die Art
  der Ausnahme, nie ein Text (der nennt Boxen).
- **Jeder Sprung ist eine Handlung des Anlegers, und der muss JETZT genau dessen
  Rechte haben.** Je Takt wird der Anleger **neu geprüft**: besteht das Konto noch
  (ein gleichnamig **neu angelegtes** Konto erbt nichts: verglichen wird sein
  Token-Fingerabdruck, `schluessel`), ist es weder Kind noch Gast noch Probierkonto
  und darf es steuern (`konto_grund`), sieht es Quell- **und** Zielbox noch
  (`urteil_steuern`)? Sonst endet der Auftrag («Das Konto darf das nicht mehr.»).
  Eine nachträglich gesetzte Raumschranke, eine geänderte Rolle, ein gelöschtes
  Konto beenden den Auftrag beim nächsten Takt.
- **Ruhezeit.** Ruht das Zielzimmer (die Ruhezeit der Durchsage, `ruhe_gilt`) oder
  deckelt die Nachtruhe des Tonmeisters die Box (`ton.deckel_jetzt`: sie steht
  lauter als der Deckel oder meldet keine Lautstärke), **springt der Dienst nicht**:
  Der Auftrag bleibt und wartet; der Stand sagt «wartet auf die Ruhezeit». Ein
  Umzug stellt keine Lautstärke ein, die Box spielte mit dem Pegel los, den sie
  zuletzt hatte - das wäre das Umgehen der Nachtruhe. Gemessen: Ruhezeit im Flur:
  kein `play_on`; nach dem Entfernen zieht die Musik innerhalb eines Taktes um.
- **Zwei Sprünge zugleich, ein Rennen:** Wird der Auftrag während des Befehls
  beendet, wird er nicht neu angelegt; hat inzwischen ein anderes Konto einen
  Auftrag auf der Zielbox angelegt, endet der ältere (`ziel_besetzt`), er
  überschreibt keinen fremden.

### Weg A: eine Schrittfolge für Befehle (`core/befehlsweg.py`)

Ein Dienst, der aus eigener Kraft Befehle an Geräte schickt, ist der gefährlichste
Teil der Erweiterungen: Er darf **keinen zweiten Weg** an der Kindersperre, dem
Probierkonto, der Raumschranke und dem Zugriffsprotokoll vorbei bekommen. Darum
steht die Schrittfolge, die die Befehlsroute `POST /api/entities/{id}/command`
nach dem Urteil macht, **in einer Funktion**: `befehlsweg.befehl_ausfuehren`
(Urteil, Protokoll mit Zusatz, Testmodus, Quelle, `dispatch_command`, Übersetzung
der Fehler in Statuscodes). Die Route ruft sie, **und der Dienst ruft dieselbe**
mit dem Zusatz «folgt der Bewegung» (im Protokoll: `play_on (folgt der Bewegung)`)
und mit `gegen=[Quellbox, Zielbox]`: Der Zuspieler steht in keinem Zimmer und ist
für ein Konto mit Raumschranke unsichtbar; geprüft wird darum, was die Person
bewegt, die Box, von der, und die Box, auf die (wie bei `/api/media/{id}/move`).
Die Route verhält sich dabei **byte-identisch**: `test_befehlsweg.py` trägt eine
Abschrift der alten Route und vergleicht Antwort, Protokoll und Statuscode für
Besitzer, Kind, Gast, Probierkonto, unsichtbares Gerät, Schloss und Alarmanlage am
Wandtablet mit PIN. Ein **Quelltext-Wächter** hält fest, dass der Dienst nie
`dispatch_command` selbst ruft - nur diese Funktion - und die Bestandswege
`/api/media/{id}/move`, `/members`, `/favorites/{id}/play` und `ton.verschieben`
nie benutzt. Schlösser und Alarmanlage gehen nie durch den Dienst: `play_on` trifft
nur Zuspieler.

### Ein behobener Fehler: `ton._umzugsfaehig`

`ton._umzugsfaehig` nahm den **ersten** Zuspieler, dessen Ziel so hiess wie die
Box - auch einen, der längst etwas anderes tat. Am Messstand zog das **Radio** um,
das noch auf die Box eingetragen war, während die **Playlist** stehen blieb. Jetzt
entscheidet für das Verschieben von Hand, die Durchsage (`zustand_merken`,
`durchsage_zurueck`) und die Musik der Bewegung **dieselbe reine Regel**,
`haus3dklang.traeger_waehlen` (über `ton.traeger_fuer`): Es zählen nur Zuspieler,
die **spielen**; keiner oder zwei = kein Träger. Beim Verschieben von Hand
(`/api/media/{id}/move`) kommt dann ein deutscher Satz statt dem falschen
Zuspieler; die Durchsage macht ohne Träger wie zuvor einfach nichts mit der Musik.
Der Fall «Radio steht noch auf der Box, die Playlist spielt» steht als Test in
`test_ton.py` und wird an der Mutation rot.

### Rechte

| Wer | Schalter | `POST klang/folgen` |
| --- | --- | --- |
| Besitzer, Bewohner | ja | 200 |
| Geteiltes Wandtablet | ja (wie ein Bewohner, mit Ruhezeit); beendet nur den **eigenen** Auftrag | 200 |
| Bewohner mit Raumschranke (Teilzeit) | ja, nur auf **sichtbaren Boxen**; die Musik zieht **nie** in ein Zimmer, das die Person nicht sieht | 404 `keine_box` auf unsichtbarer Box |
| Kind (mit oder ohne Raumliste) | **nein** | 403 `klang_recht_fehlt` mit Satz |
| Probierkonto | **nein** (sonst bewegte ein Testkonto die Musik echter Boxen) | 403 `klang_recht_fehlt` mit Satz |
| Gast | **nein**, am ganzen 3D-Haus | 403 |
| ohne Token / `?token=` | - | 401 |

Beenden darf, wer den Auftrag angelegt hat, und wer das Haus einrichten darf
(`darf_zeichnen`, **nicht** das geteilte Wandtablet); ein Kind nie. Ein fremder
Auftrag erscheint für andere Konten nur als «läuft schon» **ohne** Namen, Zimmer
und Sprünge: Die Wege der Musik durch das Haus sind ein Anwesenheitsprofil. Zimmer
nennt die Antwort nur dort, wo die Person sie ohnehin sieht. Anwendungsfehler sind
404, 409 oder 422, **nie** 401 oder 429; die einzige 403 ist `klang_recht_fehlt`
(der Wächter erlaubt sie namentlich). Doppeltipp ist kein Fehler: «an» bei
laufendem eigenem Auftrag und «aus» ohne Auftrag geben den Stand zurück. Das Log
nennt nur Zahlen (`haus3d_folgen user=… an=1`, `ereignis=sprung spruenge=2`), nie
ein Zimmer oder einen Boxnamen. `GET /api/haus3d/klang` trägt dafür unter
`folgen` je sichtbarer Box, ob es geht (`moeglich`, `grund`, `satz`), und die
Aufträge dieses Kontos (`auftraege`, `beendet`); `darf.folgen` sagt, ob die Seite
überhaupt etwas anbietet.

### Was die Seite zeigt

Der Schalter steht dort, wo er gilt; ohne Recht gibt es **gar nichts** (auch
keinen Satz), wo es nicht geht eine Zeile mit dem Satz statt des Schalters. Läuft
der Auftrag: «folgt der Bewegung: Küche → Wohnzimmer» (nur Zimmer, die die Person
sieht), wenn zutreffend «wartet auf die Ruhezeit» und «endet in 2 h 10 min»
(gerechnet mit der Uhr des Hubs plus der Zeit seit der Antwort); nach dem Ende eine
Zeile mit dem Grund in Worten (3 Stunden um, 8 Sprünge, Musik hält an, nichts mehr
zu tragen, Konto darf nicht mehr). Der Schalter ruft `POST klang/folgen`, dann
liest die Seite den Stand nach: **ein Weg, kein Raten.** Es gibt **keinen neuen
Zeitgeber**: Der Stand kommt mit dem bestehenden Nachlesen der Klang-Stufe (alle
5 s nur bei offener Karte oder offenem Blatt und sichtbarer Seite); ein verborgener
Rahmen macht null Anfragen und null Zeichnungen. Alle Texte kommen als
`textContent`.

Die aufgeklappte Karte hat eine feste Höhe (die Platzierung rechnet vor dem
Zeichnen). Der Bereich «Musik folgt der Bewegung» wird darum mitgerechnet
(`folgenHoehe`): **Am Messstand schnitt die Karte «endet in 2 h 59 min» und den
Knopf «Zu» unten ab**, bis die Höhe mitgerechnet wurde (Schätzung: 38 Zeichen je
Zeile, 15 pt je Zeile).

### Grenzen

- **Nur Musik, die der Hub gestartet hat** (Spotify- und TuneIn-Zuspieler). Direkt
  gecastete Musik: kein Schalter, ein Satz warum.
- **Bewegung statt Personen:** Der Hub sieht Melder und Kameras, nicht wer sich
  bewegt. Zwei Personen in zwei Zimmern ergeben «mehrdeutig», die Musik bleibt.
- **Melder haben eigene Nachlaufzeiten** (Hue, Zigbee, Homematic melden «an» noch
  eine Weile nach der Bewegung); die 45 s zählen ab dem Wechsel auf «aus». Eine
  Kamera zählt nur mit einer Bewegungsangabe, höchstens 180 s alt.
- **Nur im Speicher.** Ein Neustart des Hubs beendet jeden Auftrag, die Seite sagt
  es einmal.
- **Eine Pause beendet den Auftrag - auch die einer Durchsage.** Spielt die Musik
  beim nächsten Takt (15 s) nicht mehr, endet der Auftrag mit «Die Musik hat
  angehalten.» und wird nicht wieder aufgenommen, auch wenn die Musik danach
  weiterläuft (die Durchsage nimmt sie auf der Quellbox wieder auf). Geschützt sind
  nur die 60 s nach einem Sprung. Wer weiter folgen lassen will, schaltet neu ein;
  gemessen am Wegwerf-Hub (Zuspieler und Box pausiert, Auftrag nach 2 s beendet,
  Grund `musik_haelt_an`); die Durchsage selbst am Gerät nicht.
- **Eine Kamera zählt als Melder - auch im Kinder- und im Schlafzimmer.** Das
  Zielzimmer muss nur «genau ein anderes belegtes Zimmer mit genau einer Box» sein.
  Geht jemand in ein Zimmer ohne Box (Bad) und bewegt sich nur das Kind vor der
  Kamera im Kinderzimmer, zieht die Musik dorthin. Geschützt ist nur, wer die
  **Ruhezeit der Durchsage** für dieses Zimmer eingestellt hat (der Standard ist
  keine Ruhezeit); der Satz im Blatt sagt es. Gemessen ist das nicht am Gerät,
  aber es folgt zwingend aus dem Code (`raumbelegung.ist_melder`).
- **Von Hand lässt sich nur umziehen, was gerade spielt.** `ton.traeger_fuer`
  zählt nur spielende Zuspieler (die Folge des behobenen Fehlers oben): Eine
  **pausierte** Spotify-Playlist lässt sich über `/api/media/{id}/move` nicht mehr
  auf eine andere Box umstellen (ein deutscher Satz sagt es), und bei **zwei**
  spielenden Zuspielern merkt sich die Durchsage keinen Träger (sie spielt dann
  an der Box selbst weiter). Spotify wird alle 30 s abgeglichen: In diesem Fenster
  nach einem Start gibt es kurz keinen Träger.
- **Das Zielzimmer braucht genau eine Box**, die die Person sieht; zwei Boxen im
  Zimmer (Stereopaar ohne Gruppe) heissen «mehrdeutig» - der Dienst rät nicht.
- **Die Zahlen sind geschätzt** (siehe oben) und im Haus abzustimmen.
- **Nicht am Gerät gemessen:** echte Bewegungsmelder (Nachlaufzeiten, Funkausfälle),
  echtes Spotify und TuneIn (wie schnell `play_on` die Wiedergabe umstellt, was
  Spotify bei einer in der App umbenannten Box meldet), eine echte Cast-Box nach
  dem Umzug (die Messung stellt den Zuspieler und die Zustände der Attrappen um),
  und **Safari/WebKit** (nur Chromium).

**Am laufenden Bild gemessen** (Wegwerf-Hub mit drei nachgebauten Cast-Lautsprechern
in Küche, Wohnzimmer, Flur, einem Radio- und einem Spotify-Zuspieler, deren
`play_on` den Zuspieler wirklich umstellt, Bewegungsmeldern, die per Zustand
geschaltet werden, und einem Plan mit zwei Etagen; Chromium, Software-GL; die
Zeiten waren **nur in der Messung** über eine Startdatei ausserhalb des Repos auf
Leerlauf 6 s, Sperre 20 s, Gnadenfrist 8 s und Takt 2 s verkürzt):

- **Rollen** am Hub mit allen Konten: Besitzer, Bewohner, Teilzeit, Wandtablet 200;
  beide Kinder 403 mit Satz; Probierkonto 403 mit Satz; Gast 403; ohne Token 401;
  `?token=` 401; Teilzeit auf der unsichtbaren Flur-Box 404; Zuspieler als Box 404;
  fehlendes `an` 422. Am Bild: Schalter an der Küchen- und der Wohnzimmerbox für
  Besitzer, Teilzeit und Wandtablet; keiner für das Kind (es sieht in diesem
  Stockwerk keine Box); für das Probierkonto **keiner** (es sieht die Karten, aber
  keinen Bereich).
- **Auftrag anlegen** (ein `POST klang/folgen`, danach das Nachlesen): Schalter an,
  die Zeilen «folgt der Bewegung: Küche» und «endet in 2 h 59 min»; Doppeltipp
  idempotent; ein zweiter Auftrag eines anderen Kontos auf derselben Box 409.
- **Umzug:** Ohne Bewegung 0 × `play_on`. Bewegung im Flur: Spotify steht nach 1 s
  auf der Flur-Box (ein einziges `play_on`, im Protokoll «play_on (folgt der
  Bewegung)»); die Küchenkarte verschwindet, die Flurkarte erscheint mit «Küche →
  Flur», der Auftrag ist umgezogen. Teilzeit sieht den Auftrag im Flur nicht (leere
  Liste), das Kind nichts, der Bewohner «läuft schon» ohne Namen.
- **Zwei belegte Zimmer** (Flur und Kinderzimmer): kein `play_on`, Grund
  `mehrdeutig`; sobald das Kinderzimmer still ist, zieht die Musik nach 2 s um.
  **Zielzimmer mit zwei Boxen** (Wohnzimmer): kein `play_on`, `mehrdeutig_box`.
- **Spotify und Radio gleichzeitig auf einer Box:** Der Schalter zeigt die Zeile
  «Mehrere Zuspieler spielen auf dieser Box.»; ein laufender Auftrag **endet** mit
  `kein_traeger_mehrdeutig`, kein `play_on`, kein Anlegen mehr (409). Vorher zog
  das Falsche um.
- **Ruhezeit:** Flur ruht (00:00 bis 23:59): Auftrag bleibt, `wartet: ruhezeit`,
  kein `play_on`; Ruhezeit entfernt: umgezogen nach 2 s.
- **Teilzeit:** Bewegung in einem Zimmer, das sie nicht sieht, bewegt die Musik nie
  (0 × `play_on`, Grund `niemand`).
- **Fehler im Zuspieler:** Spotify wirft bei `play_on`; zwei Aufträge (Küche mit
  Spotify, Wohnzimmer mit Radio): der Spotify-Auftrag endet mit `fehlgeschlagen`,
  der Radio-Auftrag zieht trotzdem um, der Takt läuft weiter.
- **Takt nur mit Auftrag:** ohne Auftrag `takt_laeuft: false`; mit Auftrag 2
  Durchläufe in 5 s; nach dem Beenden hält er an und die Zahl der Durchläufe
  bleibt gleich.
- **Neustart des Hubs** bei offenem Blatt mit laufendem Auftrag: nach 6 s steht
  «Der Hub wurde neu gestartet - die Musik folgt der Bewegung nicht mehr.» und der
  Auftrag nicht mehr; der Hub hat 0 Aufträge und keinen Takt.
- **Telefon (390 × 844):** der Chip öffnet das Blatt, der Schalter (161 × 30 pt)
  und der Satz zur Bewegung stehen darin, kein seitlicher Überlauf; ein Tipp legt
  den Auftrag an, ein zweiter beendet ihn.
- **Verborgener Rahmen** (`display:none`, 60 s, mit offener Karte und offenem
  Blatt, Auftrag läuft): **null Anfragen, null Zeichnungen** (und null HTTP-Anfragen des Rahmens); sichtbar im Vergleich 4 Abfragen und 4 Zeichnungen je 20 s (das Nachlesen alle 5 s bei offener Karte), nach dem Wiederzeigen wieder 4 und 4.
- **0** Verstösse gegen die Content-Security-Policy, **0** Seitenfehler, **0**
  Anfragen nach aussen, **0** Anfragen mit `token=` in der Adresse.

## Im Browser geprüft

Mit einem Demo-Hub und Chromium, gemessen statt angesehen: zeichnen im
Editor, ein Tipp auf die Lampe schaltet sie beim Hub, dimmen, Store
fahren, Szene, Bild hochladen, Sicherung ausgeben und einspielen,
Wiederherstellungspunkt, zweites Fenster sieht die Änderung des ersten,
Neustart des Hubs bei offener Seite, Gast, Kind, Probierkonto,
Benutzerwechsel, Wandpanel in Echtzeit (ein Tipp im Rahmen hält es wach),
iPad quer, niedriges Fenster, Telefonbreite. Der Dateiknopf dazu: Sicherung
mit und ohne Vorlage und einfache Plandatei (Berührung, iPad quer), zwei
Geräte mit derselben Datei, ein Hub, der nach dem Schreiben mit 502
antwortet, beschädigte Dateien, Pläne, die vom Editor gespeichert werden
und danach wieder einspielbar sind. Dabei kein Abruf an eine
fremde Adresse, kein Verstoss gegen die Content-Security-Policy und kein
Token in einer Adresse.

**Die gemeinsame Grundlage (Punkt 784)** ist am laufenden Bild gemessen,
mit einem Demo-Hub, einem Haus mit zwei Etagen und einer Probe-Ebene, die
Ringe an die Geräte der gewählten Etage zeichnet (1180 × 820, 820 × 1180,
390 × 844, Chromium, Software-GL):

- Die Ebene hängt in der Bühne zwischen dem 3D-Bild und den Etagenkarten;
  ihre Ringe liegen **auf den Pins** von NeonPlan: beim Gleiten Abstand
  0 px (120 Bilder), im Ruhezustand unter einem Pixel (gemessen 0,4 bis
  0,6 px, grösster Wert 0,63 px nach dem Drehen), im EG wie im OG.
- Beim Etagenwechsel EG → OG folgt sie dem Ist-Wert: in 17 von 18 Bildern
  des Gleitens genau der gezeichneten Höhe, im ersten (dem Bild, in dem
  die Bedienung das Ziel setzt) ein Bild dahinter; in **keinem** Bild mit
  dem Zielwert von `floorBase`, der um bis zu 6 m danebenläge.
- «Alle Etagen»: `z.etage` ist `null`, kein Ring, kein Pin.
- Editor → 3D: Ebene und Dock hängen danach an der neuen Bühne und am
  neuen Overlay, `gehaengt` wurde ein zweites Mal gerufen; im Editor selbst
  hängt nichts und nichts zeichnet.
- Die Gruppe «HomePilot» steht im Dock neben «Anzeige ▾», «Zeitreise» und
  «Zurück», ohne eines zu überdecken (Rechtecke gemessen), und bleibt in
  allen Fenstergrössen im Fenster (auf dem Telefon in einer eigenen
  Zeile des umbrechenden Docks). Erst mit **zwei** Knöpfen gemessen; die
  späteren Stufen bringen vier bis fünf. Mit fünf Knöpfen (Kamerablick,
  Durchsage, Klang, Wetterlage, «Zuletzt bewegt») gemessen, nachdem die
  Gruppe umbrechen kann: 1180 × 820, 820 × 1180, 390 × 844 und 320 × 568
  liegen alle Knöpfe im Fenster, ohne seitlichen Überlauf der Seite; vorher
  ragte sie bei 390 und 320 px beidseitig hinaus. Ein Tipp auf den Knopf
  ruft `beiTipp`.
- Ein verborgener Rahmen (`display:none`, derselbe Ursprung, 60 s): **null
  Zeichnungen, null Takte, null Anfragen**; die Schleife sieht einmal in
  der Sekunde nach (60 Schritte). Danach wieder sichtbar: der Takt läuft
  (4 Läufe in 20 s bei 5 s), mit Höhe 0 wieder 0 Anfragen.
- Abmelden (der Hub antwortet 401): Ebene, Dock und Wurzel weg, die
  `blob:`-Adresse ungültig (mit einem `Image` geprüft), die Ablage leer,
  kein Takt mehr, die Tafel «Anmeldung abgelaufen».
- Probe: Ein am echten `viewer` entferntes Feld schaltet die Ebene ab
  (`aufraeumen('probe')`, eine Zeile in der Konsole), das Feld zurück
  schaltet sie wieder ein.
- Dabei keine Verletzung der Content-Security-Policy, kein Seitenfehler
  (ausser den eigenen von NeonPlan nach dem absichtlich entfernten Feld),
  kein Abruf an eine fremde Adresse, kein Token in einer Adresse. Die
  Konsole zeigt vier `THREE.BufferGeometry … NaN`-Meldungen von NeonPlan
  selbst; sie stehen genauso ohne `buehne.js`.

**Die Wetterlage (Punkt 785)** ist am laufenden Bild gemessen, mit einem
Demo-Hub mit nachgebauter Wetter-Entität (Zustand aus der echten
`parse_forecast`, kein Netz), einem Haus mit zwei Etagen (EG als L-Form,
OG kleiner; erfunden), Chromium, Software-GL:

- **Alle Zustände** der Vorschau (Klar, Wolken, Nebel, Niesel, Regen,
  Starkregen, Schnee, Gewitter, Live) zeichnen, was sie sollen: bei Klar,
  Wolken und Nebel kein Teilchen, bei Starkregen 408, bei Schnee 164, nur im
  Gewitter Blitze. Die Gründe (nicht erreichbar, zu alt, kein Code) zeichnen
  **nichts** und sagen es im Fenster in einem Satz.
- **Durchgriff:** Die Leinwände tragen `pointer-events:none`; Drehen mit
  Maus und Finger, das Mausrad und der Tipp auf einen Pin (`hass-more-info`
  für den Fernseher) gehen unter laufendem Starkregen ans Haus. Ein Zug,
  der ganz im Fenster bleibt, lässt das Haus stehen; einer, der im Fenster
  beginnt und draussen weitergeht, dreht es ab dem Verlassen mit (Grenze,
  siehe oben).
- **Etagen:** EG, OG und «Alle Etagen» zeichnen mit eigenem Gitter (1020,
  308 und 1020 Zellen); im **Rundgang** (unter dem Dach) fällt nichts, nur
  die Tönung; im **Editor** stehen die Zeichnungen (Zuwachs 0 in 3 s), nach
  Editor → 3D hängen die drei Ebenen wieder an und zeichnen weiter.
- **Verborgener Rahmen** (`display:none`, 150 s): null Zeichnungen, null
  Anfragen (auch keine an `/wetter`); sichtbar 20 Zeichnungen in der Sekunde.
  Der Takt: ein Abruf beim Start und je einer nach 120 und 240 s (am Hub
  gezählt: 3 in 256 s).
- **Rollen:** Besitzer, Kind mit Raumschranke, Probierkonto und geteiltes
  Wandtablet bekommen 200 mit Lage und `no-store`, der Gast 403, ohne Token
  401; im Browser zeigt das Kind mit Raumschranke das Wetter. Das geteilte
  Tablet und ein Wandgerät (`panel: true`) starten auf «sparsam» (kein
  Niederschlag), ein gewöhnliches Gerät auf «voll».
- **Tag und Nacht** (Sonnenhöhe +45 und -30 Grad aus der Antwort): grauer
  Himmel am Tag gegenüber dunkler Nacht. **«Bewegung reduzieren»** (Chromium
  `reducedMotion`): im Live-Gewitter nach 12 s null Teilchen, null Blitze,
  keine Animation an den Leinwänden.
- **Blitze:** 13 in 150 s bei Stärke 3; der erste nach einigen Sekunden Anlauf (nicht beim ersten Bild), der
  kleinste Abstand 7,1 s (Grenze 6 s), nie mehr als zwei Spitzen je Sekunde
  (die Kurve, in node geprüft).
- **Leerlauf** auf einem Wandgerät mit «voll»: nach 150 s noch Regen (210
  Teilchen), nach 195 s keiner (Tönung bleibt), zwei Sekunden nach einer
  Berührung wieder Regen.
- **Kosten:** siehe «Grenzen». **NeonPlans eigene Wetterfelder** blieben
  bei Starkregen und Gewitter unberührt: `viewer.weather` leer, Regen,
  Schnee, Nebel unsichtbar, `frame` 0.
- **Dock:** Die Gruppe «HomePilot» mit «Wetterlage» überdeckt auf 390 × 844,
  320 × 568, 820 × 1180 und 1180 × 820 keinen Knopf von NeonPlan (Rechtecke
  gemessen). Das offene Fenster berührt auf 390 × 844, 360 × 640, 375 × 667,
  320 × 568 und 844 × 390 keinen Knopf des Docks («Anzeige», «Zeitreise»,
  «HomePilot»); es überdeckt dort aber Etagenkarten und teils «Rundgang»
  (siehe «Grenzen»).
- Dabei keine Verletzung der Content-Security-Policy, kein Seitenfehler,
  kein Abruf an eine fremde Adresse, kein Token in einer Adresse.

**Der Kamerablick (Punkt 786)** ist am laufenden Bild gemessen, mit einem
Demo-Hub, vier erfundenen Probe-Kameras (Standbild 1920 × 1080, 120 ms
Antwortzeit), einem Haus mit zwei Etagen (erfunden), Chromium, Software-GL:

- **Pin-Genauigkeit.** Der Marker einer Kamera gegen den Pin eines Geräts, das
  im Plan auf demselben Punkt (x, 2,0 m, z) steht: in Ruhe, nach dem Zoomen
  (hinein und hinaus) und nach dem Drehen **0 bis 1 Pixel** (iPad quer und
  Telefon). Beim Gleiten der Etage (OG → EG) liegen die Marker 13 bis 16
  Pixel (iPad) und 5 bis 6 Pixel (Telefon) hinter dem Pin, 600 ms danach
  wieder bei 0 - der bekannte Rückstand der Bühne (siehe «Grenzen»).
- **Durchgriff.** Mit den Markern auf dem Bild gehen Drehen, Zoomen und der Tipp
  auf ein Gerät ans Haus (die Messungen oben liefen mit sichtbaren Markern).
  «Alle Etagen»: kein Marker, kein Fächer. Editor → 3D: im Editor hängt nichts,
  danach sind Marker und Fächer wieder da und folgen der Etagenwahl.
- **Wand und Blatt** (1180 × 820 und 390 × 844): die Wand mit vier Kacheln und
  Standbild, das Blatt mit grossem Bild; beide ohne seitlichen Überlauf und
  ohne ein Dock-Knopf zu überdecken (Rechtecke gemessen; auf dem Telefon sass
  das Blatt zuerst **auf** dem Dock - seither darüber). Die Wand holt in 7
  Sekunden 8 Bilder (4 Kameras, ~3,3 s), das Blatt rund 1 in 2 Sekunden und nur
  seine Kamera; mit allem zu: **null** Bildanfragen in 7 Sekunden. Bilder als
  Blob mit Kopf, keine `blob:`-Adresse (die Zählung der Bühnenhilfe zeigt 0),
  **kein** `?token=` in einer Adresse.
- **Zugriffsprotokoll:** Wand öffnen und ein Blatt öffnen ergeben zwei POSTs, nie
  je Bild.
- **Verborgener Rahmen** (`display:none`, 60 s, Wand offen): **null** Zeichnungen,
  null Anfragen (auch keine nach Kameras oder Bildern); sichtbar 4 Lagen und
  24 Bilder in 20 Sekunden, nach dem Wiedereinblenden dasselbe.
- **Rollen** (API und Browser): Besitzer und Bewohner 4 Kameras und Bilder; Kind
  mit Raumliste 1 Kamera (Flur), das Bild der Haustürkamera 404; Kind ohne Raumliste
  0 Kameras, der Knopf «Kamerablick» ist verborgen; Probierkonto 4 Marker, die
  Bilder 403, der Hub fragt den Controller nicht; Gast 403; Token in der Adresse
  401; geteiltes Wandtablet: alles aus, die Wand zeigt nur den Satz «Die Kameras
  sind auf diesem geteilten Gerät aus» und den Knopf «Auf diesem Gerät
  einschalten» (der schaltet alle vier Schalter an); nach **195 Sekunden** ohne Berührung sind Wand und Blatt zu
  und keine Bildanfrage mehr.
- **«Livebild öffnen»** an der Kamerakachel im Raumblatt öffnet das eigene Blatt
  mit dem Bild und schreibt einen Protokolleintrag; die Meldezeile bleibt still.
- **Erkennungen:** Person, Fahrzeug und Tier als Abzeichen an den Markern, die
  Spur «Garten → Flur → Eingang» mit gestrichelter Linie, «Im Blickfeld» mit
  Namen.
- **Last am Hub:** 12 Betrachter, 20 Sekunden, 2160 Anfragen: 12 Abrufe beim
  Controller je Kamera (höchstens 14).
- Dabei keine Verletzung der Content-Security-Policy, kein Seitenfehler, kein
  Abruf an eine fremde Adresse, kein Token in einer Adresse.

**Zweite Runde (Nachbesserung nach der unabhängigen Prüfung)**, am selben
Wegwerf-Hub:

- Drei `GET kamerabild` als Bewohnerin ohne die Seite: **genau ein**
  Protokolleintrag («Kamerabild angesehen (3D-Haus)»); vorher keiner.
- Marker bei 1180 × 820: Knopf 44 × 44, Kreis darin 30 × 30.
- Wand und Wetterfenster: Öffnen des einen schliesst das andere, in beiden
  Richtungen; Bild ohne durchscheinenden Text.
- Telefon 390 × 844, «Livebild öffnen»: Blatt von 12 bis 454, Raumblatt ab 466
  (kein Überlapp), Wand verborgen, das Bild 189 Punkte hoch gezeichnet, zwei
  POSTs, keine Seitenfehler, keine Verstösse gegen die Content-Security-Policy.
- Compact-Fenster 844 × 390: die vier Schalter in einer Zeile (28 Punkte hoch);
  320 × 568: Wand rund 107 Punkte hoch (siehe «Grenzen»).
- Geteiltes Wandtablet (Konto mit `shared`, 390 × 844): Sperrtext statt Namen
  und Kacheln, keine Marker, **0** Kamera-Anfragen in 6 Sekunden; nach «Auf
  diesem Gerät einschalten» Kameras, Bilder und ein POST, keine Seitenfehler.
- Hub weg bei offenem Blatt: nach 8 Sekunden die Zeile «Bild vor N s», nach
  15 abgeblendet (zuvor stand das letzte Bild unverändert und sah aus wie
  live).

Safari/WebKit: **nicht gemessen** (hier gibt es nur Chromium).

Ohne Browser (`hub/tests/test_haus3d_buehne.py`, gefälschtes Dokument und
Uhr): jeder Zweig der Schleife, die Probe für jedes der acht Felder, die
drei Gründe für «nicht sichtbar», der Taktgeber über 60 Sekunden, Aufräumen
und Wiederaufnehmen.

## Am Gerät zu prüfen

- Safari auf iPhone und iPad: ob das Haus flüssig zeichnet, ob der Weg
  aus der App in den Browser und zurück (`homepilot://`) trägt.
- Safari und die Dateien-App auf dem iPad: ob unter «Grundriss aus Datei
  einspielen …» die `.json`-Datei zur Auswahl steht und das Feld im Tipp
  aufgeht (im Browser gemessen, nicht dort).
- Ein echtes Wandpanel: Berührung im Rahmen, Nachtschleier.
- Echte Geräte statt der Demo: Hue-Lampen mit Farbe, Storen mit Lamellen,
  Zigbee-Kontakte, die Sonos-Boxen. Die Übersetzung ist an den Befehlen
  der Integrationen ausgerichtet, aber nur an der Demo am Bild geprüft.
- Hinter dem Proxy mit HTTPS (`wss://`).
- Punkt 783 an echten Boxen: Eine Durchsage als Besitzer im Heimnetz
  (lernt der Hub seine Adresse?), als Bewohner mit Raumschranke (nur die
  eigenen Boxen?), das Probierkonto (bleibt es still?). Gemessen ist das
  an der Demo mit abgefangener Sprachausgabe; echte Cast-Boxen und Piper
  sind es nicht.
- Punkt 784 in Safari/WebKit **und auf dem Gerät**: ob die Ebene dem Haus
  in jedem Bild folgt (die Reihenfolge «NeonPlans Bild, dann unsere»
  beruht auf `setTimeout` 0 → `requestAnimationFrame` und ist nur in
  Chromium gemessen), ob die Gruppe «HomePilot» im Dock auf iPhone und iPad
  nichts verdeckt, ob der Rahmen mit `display:none` in WebKit wirklich
  null Anfragen macht (`IntersectionObserver` und `getBoundingClientRect`
  im verborgenen Rahmen), ob ein Wandtablet die Schleife im Leerlauf (rund
  drei Schritte in der Sekunde) verträgt. Ungemessen auch: der verdeckte
  Reiter (`visibilityState = 'hidden'`) am echten Browser - dort sorgt der
  Test mit gefälschtem Dokument dafür, nicht eine Messung.
- Punkt 788 (Durchsage): **Echte Cast-Boxen**: ob `play_url` mit der Lautstärke
  in der Zeit ankommt, die der Hub annimmt, ob die Musik danach wirklich an
  derselben Stelle weiterläuft (`durchsage_zurueck`), ob eine zweite Durchsage auf
  derselben Box die Sperre zu lange hält. **Echte Stimmen**: Piper (ohne Piper
  lehnt der Hub eigene Sätze ab, mit Piper geht der Text nie nach aussen) und
  gTTS für die Sätze der Liste. Dazu: ob die Zuordnung Plan-Raum → Zimmer im
  echten Grundriss stimmt (gemessen nur an einem kleinen erfundenen Plan), ob
  «Wo sich etwas bewegt» mit den echten Meldern sinnvolle Zimmer findet, ob die
  Ruhezeit für **Gruppen und Boxen ohne Zimmer** im Haus nicht zu streng ist
  (sie schweigen, sobald irgendwo Ruhezeit gilt), ob das
  Blatt auf **iPhone** neben der Tastatur lesbar bleibt (Eingabe eines eigenen
  Satzes) und ob **Safari/WebKit** den verborgenen Rahmen wirklich still hält.
- Safari/WebKit: Alles Obige ist nur in Chromium (und im Hub-Test)
  gemessen. Ob Safari die Navigation der obersten Ebene anders behandelt,
  ist ungeprüft.
- Punkt 785 (Wetterlage): **Die Feldnamen von Open-Meteo** (`cloud_cover`,
  `wind_speed_10m`, `wind_gusts_10m`, `wind_direction_10m`) am ersten Lauf
  im Haus: Steht im Hub-Log die Zeile «Open-Meteo lehnt die Felder … ab»,
  stimmt einer nicht. Dann ob der Satz im Fenster zum Wetter vor der Tür
  passt (ein Modellwert für Zell, nicht am Haus gemessen), ob Regen und
  Blitze in **Safari/WebKit** und auf iPhone, iPad und einem **Wandtablet**
  flüssig laufen (gemessen nur Chromium mit Software-GL, nach dem Einschwingen
  9 bis 16 % einer CPU im Niederschlag, rund 1 % bei Wolken, 0,1 % bei Klar), ob «Bewegung reduzieren» in iOS wirklich Teilchen und
  Blitze abstellt (in Chromium mit `reducedMotion` gemessen) und ob der
  Leerlauf des Wandtablets (drei Minuten) in der Praxis gefällt.
- Punkt 786 (Kamerablick): **Echte Kameras**: ob Protect das Standbild in
  dieser Zeit liefert (die Probe-Kamera antwortet in 120 ms; eine Kamera im Smart
  Codec sendet nur alle 4 bis 8 Sekunden ein vollständiges Bild), ob die
  Grössenparameter von Protect nützen (der Hub verkleinert selbst), ob die Last
  mit mehreren Wandtablets und Telefonen am echten Controller trägt. Ob die
  Marker in **Safari/WebKit** den Pins folgen (die Reihenfolge «NeonPlans Bild,
  dann unsere» ist nur in Chromium gemessen), ob `createImageBitmap` aus einem
  JPEG-Blob dort ebenso gut geht, ob die Wand auf dem Telefon in Safari über
  dem Dock steht, ob ein **Wandtablet** den Leerlauf von drei Minuten
  verträgt und ob die Marker mit Abzeichen dort zu viel sind. Ob die
  Spur und die Fächer im echten Grundriss etwas Brauchbares sagen (gemessen nur
  an einem kleinen erfundenen Plan). Ob Pillow im Abbild des Hubs
  vorhanden ist (sonst gehen Originale hinaus; `docker exec homepilot-hub python3
  -c "import PIL"`; seit der zweiten Runde hängt es am Extra `bild` und der Hub
  warnt einmal im Log). Ob die **44 Punkte der Marker** auf dem iPad bei vier
  Kameras in einem Flur einander zu nahe kommen; ob das **Zurücktreten der Wand**
  hinter das Blatt und das **Blatt oben** auf dem iPhone mit dem
  Raumblatt in Safari so stehen wie in Chromium; ob das **Stundenbudget** von
  120 Protokollzeilen im Alltag reicht (Wandtablet mit Kamerawand: 16 Kameras je
  Öffnen).
- Punkt 789 (Klang): **Echte Cast-Boxen und Gruppen** (`gruppen_mitglieder`, die
  Linien an einer echten Gruppe, ein Sender auf eine Gruppe), **echtes Spotify und
  TuneIn** (ob der Hub den Zuspieler mit dem Namen findet, ob `play_radio` auf der
  gewählten Box ankommt), **Safari/WebKit** (Web Animations an SVG-Flächen,
  `transform-box: fill-box`, die Leiste oben links gegen «Rundgang» und das
  Hinweisfenster), ob die Karten auf dem **iPad** neben vielen Pins brauchbar
  stehen, ein **Wandtablet** mit bewegten Ringen im Leerlauf.
- Punkt 790 (Musik folgt der Bewegung): **Echte Bewegungsmelder** (Nachlaufzeiten
  von Hue, Zigbee und Homematic gegen die 45 s Stille; ob 120 s Sperre und 60 s
  Gnadenfrist zum Gehtempo im Haus passen; ob ein Melder, der seit dem Start nie
  gewechselt hat, im Alltag zu oft «still_unbekannt» ergibt - dann gehört sein
  Verlauf geladen), **echte Spotify- und TuneIn-Zuspieler** (wie schnell `play_on`
  die Wiedergabe umstellt, ob die Box im Zielzimmer nach dem Umzug als «spielt»
  gemeldet wird, bevor die Gnadenfrist von 60 s ausläuft, was Spotify bei einer
  in der App umbenannten Box meldet), **eine echte Cast-Box** nach dem Umzug (die
  Messung stellt den Zuspieler und die Zustände von Attrappen um), ob zwei Boxen
  im Zielzimmer im Haus häufig sind (dann bleibt die Musik oft stehen), ob die
  Karte mit Schalter und drei Zeilen auf dem **iPad** neben vielen Pins noch Platz
  findet (die Höhe ist geschätzt, 38 Zeichen je Zeile), und **Safari/WebKit**.
- Punkt 787 (Bildschirmbild): **Echte Fernseher und Konsolen**: ob die Farbe und
  die Titelzeile zu dem passen, was läuft (gemessen nur an der Demo und an
  erfundenen Zuständen), ob die Zwillinge aus Cast und Android TV am echten Gerät
  richtig zusammenfallen. **Safari/WebKit** auf iPhone und iPad: ob `matrix3d`
  auf einer Zeichenfläche die Ecken ebenso genau trifft (gemessen in Chromium:
  0,015 Pixel bei 1180 × 820, 0,011 bei 390 × 844), ob die Strahlenprobe dort
  gleich viel Zeit braucht, ob die Reihenfolge «NeonPlans Bild, dann unsere» trägt.
  **Die Pixelprobe bei jeder Auffrischung von NeonPlan** (Fläche der Ebene gegen
  das Leuchten). **Grosse Pläne** (viele Bildschirme auf mehreren Etagen), ein
  **Wandtablet im Leerlauf** (Ebene aus nach drei Minuten, im Leerlauf mit
  Bildern: Last nicht gemessen), und ob 15 Prozent Verdeckung im echten Haus die
  richtige Grenze ist (gemessen: 57 Prozent weg, 8,6 Prozent da, an einem Schrank
  vor einem Fernseher). Ob die Bildfläche für **Möbel mit `variant`** stimmt.
