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
  Durchsagen machen» (Entscheid: Standard aus, dann nur eigene Zimmer) steht
  in der Funktion bereit (`kinder_erlaubt`), wird aber erst mit dem
  Durchsagen-Blatt angeboten; bis dahin gilt: Kinder nicht. Wer ihn
  einführt, muss ihn an **drei** Stellen mitnehmen: `durchsage_urteil` in
  `routes/haus.py`, den Timer-Start dort und die zwei Aufrufe in
  `routes/jarvis.py`.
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
  Noch **nicht** geändert: Ein Kind ohne Raumliste sieht auf den alten
  Wegen weiter alle Kameras - der Entscheid «Kind ohne Raumliste sieht
  keine» gehört zum Kamerablick und verändert die Kacheln der Kinder.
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
- **Noch nicht gebaut:** Kamerabild im Kegel (das Livebild bleibt in der
  App), Wetter, Personen, Etagen aus dem Hub, der Grill.

## Wo es liegt

| Was | Wo |
| --- | --- |
| Übersetzung Hub ↔ Home-Assistant-Form (rein) | `hub/homepilot/core/haus3d.py` |
| Plan: Prüfung, Grenzen, feste Antworten (rein) | `hub/homepilot/core/haus3dplan.py` |
| Dateien neben der Datendatei | `hub/homepilot/core/haus3dablage.py` |
| Dienst (`hub.haus3d`) | `hub/homepilot/core/haus3ddienst.py` |
| Routen und WebSocket | `hub/homepilot/api/routes/haus3d.py` |
| Seite und Brücke (von uns) | `hub/homepilot/haus3d/seite.html`, `bruecke.js`, `bruecke.css` |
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
- Safari/WebKit: Alles Obige ist nur in Chromium (und im Hub-Test)
  gemessen. Ob Safari die Navigation der obersten Ebene anders behandelt,
  ist ungeprüft.
