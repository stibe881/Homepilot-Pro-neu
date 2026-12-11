# Beamer-Ambiente (XGIMI Halo+)

Punkt 749. Der Beamer zeigt statt eines Films eine Szene an die Wand: ein
gotisches Fenster im Schneesturm, ein Kaminfeuer, ein Aquarium. Gesteuert
wird im Reiter **Beamer**; der Hub weckt den Beamer, öffnet dort eine
Vollbild-Seite und stellt ihn am Ende wieder auf «Film» zurück.

**Stand der Prüfung, ehrlich:** Alles ist gegen Attrappen und im Browser
geprüft, **nichts an einem echten XGIMI**. Was am Gerät noch zu klären
ist, steht unten unter «Am Gerät zu prüfen».

## Die drei Teile

| Teil | Wo | Was |
| --- | --- | --- |
| Reiter «Beamer» | `app/src/screens/BeamerScreen.tsx`, `screens/beamer/` | Szene wählen, Regler, Ton, Sleep-Timer, Ausrichten, Baukasten, Einrichten |
| Anzeige | `app/src/screens/BeamerDisplay.web.tsx`, `app/src/beamer/` | Die Seite `/beamer-display`, die der Browser am Beamer zeigt |
| Dienst im Hub | `hub/homepilot/core/beamerdienst.py`, `core/beamer.py` (rein), `integrations/xgimi_adb.py`, `api/routes/beamer.py` | Zustand, ADB, Wachhund, Sleep-Timer, Raumlicht |

Der Zustand liegt beim Hub. Die App ändert ihn über HTTP, der Hub meldet
`beamer_changed` über den WebSocket, den es schon gab, und die Anzeige
hängt an einem eigenen (`/api/beamer/anzeige/ws`) - sie bekommt bei jeder
Änderung den ganzen Zustand, ein Regler kommt also in Bruchteilen einer
Sekunde an der Wand an.

### Was anders ist als im Auftrag, und warum

- **Kein Node-Dienst, sondern der Python-Hub.** Der Hub spricht schon mit
  jedem Gerät im Haus und läuft durchgehend; ein zweiter Dienst wäre ein
  zweiter Container, ein zweites Log und eine zweite Stelle, an der der
  Zustand liegt. ADB spricht `adb-shell` (reines Python, Extra `xgimi`,
  im Abbild dabei) - es braucht kein `adb`-Programm im Container.
- **Raumlicht über die Lampen des Hubs**, nicht über Home Assistant: Das
  Haus hat keinen, die Lampen (Hue, Zigbee, Homematic) hängen am Hub.
- **Bildwerte als Befehlslisten statt fester Schlüssel.** Wie ein XGIMI
  Helligkeit oder Bildmodus über ADB entgegennimmt, ist nirgends
  dokumentiert und je Firmware anders. Statt geratener Schlüssel, die
  still nichts tun, trägt man die Befehle ein, die der eigene Beamer
  wirklich versteht - und «Schlüssel finden» zeigt, welche das sind.
- **Acht Szenen statt sieben:** Polarlicht und ISS-Blick sind zwei.
- **Gezeichnet als Ersatz, gefilmt für echt.** Die eingebauten Szenen
  entstehen auf einem Canvas aus Code (keine Bild- oder Videodateien im
  Repo, keine Lizenzen), der Ton aus gefiltertem Rauschen. Das sieht aus
  wie gezeichnet - am ersten Abend am Beamer hiess es: «Es soll echt
  aussehen.» Echt sieht nur aus, was gefilmt ist; darum kann jede Szene
  eine **echte Aufnahme** tragen (siehe unten).

## Einrichten

### 1. ADB am Beamer einschalten

Am XGIMI: *Einstellungen → Geräteeinstellungen → Info*, siebenmal auf
«Build» tippen. Danach unter *Entwickleroptionen*, Abschnitt «Debugging»,
**«USB-Debugging»** einschalten. Dem Beamer im Router eine **feste
Adresse** geben.

Der Schalter heisst wirklich so, auch wenn kein Kabel im Spiel ist: Einen
eigenen Schalter für das Netzwerk hat der Halo+ nicht, und «USB-Debugging»
öffnet dort auch den Zugang über das WLAN (Port 5555) - am Gerät im Haus
nachgemessen. Die erste Fassung dieser Anleitung nannte einen Schalter
«ADB-Debugging (über Netzwerk)», den es nicht gibt.

Ob der Zugang offen ist, sagt ein Rechner im selben Netz, bevor man
irgendetwas anderes einrichtet (Windows, PowerShell):

```powershell
Test-NetConnection <Adresse des Beamers> -Port 5555   # TcpTestSucceeded : True
```

### 2. Einen Browser für den Vollbildbetrieb

Die Anzeige braucht einen Browser, der **ohne Leisten** zeigt und **Ton
ohne Tastendruck** spielt. Der Standardbrowser eines Android TV tut
beides meist nicht. Empfohlen: *Fully Kiosk Browser* (`de.ozerov.fully`) -
in dessen Einstellungen «Autoplay Videos/Audio» einschalten und die
Adressleiste ausblenden. Den Paketnamen eines anderen Browsers zeigt
«Verbindung testen», während er am Beamer vorn ist.

### 3. In der App

Reiter **Beamer** → oben rechts die Regler → «Beamer einrichten»:

- **Adresse des XGIMI** und Port (`5555`).
- **MAC-Adresse**, falls der Beamer im Standby über ADB nicht mehr
  antwortet - dann weckt ihn der Hub per Wake-on-LAN. Das geht nur, wenn
  der Hub im selben Netz sitzt (im Docker-Betrieb: `network_mode: host`,
  wie in `docker-compose.portainer.yml`).
- **Browser** (Paketname).
- **Adresse des Hubs, wie der Beamer ihn erreicht** - nur nötig, wenn die
  App den Hub über eine Adresse erreicht, die der Beamer nicht kennt
  (VPN, öffentliche Adresse).
- «Verbindung testen». Beim ersten Mal fragt der Beamer **«USB-Debugging
  zulassen?»** - mit «Immer von diesem Computer» bestätigen. Den
  Schlüssel dazu legt der Hub in `xgimi-token.json` neben die Datendatei
  (gehört nicht ins Repository; `*-token.json` steht in der `.gitignore`).

Nichts davon steht in der `config.yaml`, und es braucht keinen Neustart.

### 4. Bildwerte finden (einmalig)

1. Beamer auf den Zustand stellen, in dem man Filme schaut.
2. «Stand merken».
3. Am Beamer **eine** Sache ändern - etwa Bildmodus «Spiel» oder
   Helligkeit 30.
4. «Vergleichen»: Darunter steht, welche Einstellung sich geändert hat,
   samt Befehl für den alten und den neuen Wert.
5. Den Befehl für den **alten** Wert unter «Film» eintragen, den für den
   neuen unter dem passenden Profil (Nacht, Warm, Kühl, Party).

Dasselbe am Rechner: `docker exec homepilot-hub python -m
homepilot.xgimicheck [--merken|--vergleich]`.

Ändert sich nichts, hält der Beamer die Einstellung nicht in den
Android-Einstellungen - dann lässt sie sich über ADB nicht setzen, und
das Profil bleibt leer. Die Szenen laufen trotzdem: Helligkeit und
Schwarzwert im Reiter wirken auf das **Bild der Seite**, nicht auf den
Beamer, und brauchen kein ADB.

### 5. Ausrichten

Reiter Beamer → «Bild ausrichten». An der Wand steht ein Testbild mit vier
farbigen Ecken; in der App zieht man die Ecken oder schiebt sie mit den
Pfeilen (fein = ein Tausendstel der Bildbreite). Es gibt **zwei Sätze**:
«Fenster-Format» für Szenen, die als Fenster auf einem Teil der Wand
stehen, und «Ganze Wand». Jede Szene sagt selbst, welchen sie braucht.

Gerechnet wird eine Homographie (`matrix3d` in `app/src/lib/beamer.ts`),
die das Bild als CSS-Transformation verzieht - die Trapezkorrektur des
Beamers selbst bleibt unberührt.

## Echte Aufnahmen

Jede eingebaute Szene kann statt der gezeichneten Fassung ein gefilmtes
Video zeigen: Szene wählen → «Echte Aufnahme» → die **Adresse der
Videodatei** einfügen → «Video laden». Der Hub lädt die Datei einmal in
den Ordner `beamer/` neben der Datendatei, die Szene bekommt sie
zugewiesen, und auf der Karte steht «gefilmt». «Gezeichnet» stellt
zurück; die Datei bleibt unter «Schon geladen» und lässt sich auch einer
anderen Szene geben.

**Woher die Videos kommen.** Im Repository liegen keine - gute Aufnahmen
sind gross und haben Lizenzen. Freie Videos gibt es etwa bei Pexels,
Pixabay oder Mixkit (dort «Download» wählen und die Adresse des
Downloads kopieren) oder bei Wikimedia Commons. Eine Startauswahl
mitzuliefern ist an den Quellen gescheitert, nicht am Willen: Aus der
Umgebung, in der das hier gebaut wurde, war keine davon verlässlich zu
erreichen, und ungesehene Videos zu empfehlen wäre geraten gewesen.

**Was eine gute Aufnahme ausmacht.** Quer, 1080p oder 4K, eine Minute
oder länger, **feste Kamera** (ein Schwenk an der Wand macht seekrank),
kein Schnitt. MP4 (H.264) spielt jeder Beamer; WebM geht ebenso.

**Was gilt:**

- Zum Laden muss es die Adresse der **Datei** sein. Eine Seite, die ein
  Video zeigt (Vimeo), ist keine - der Hub sagt das beim Namen, statt
  eine HTML-Seite zu speichern. YouTube-Adressen spielt der Beamer
  direkt (siehe «YouTube»).
- Höchstens zwei Gigabyte. Der Fortschritt steht unter dem Knopf; es
  lädt weiter, wenn man die App schliesst.
- **Die Schleife hat keinen Sprung.** Die letzten anderthalb Sekunden
  blenden in den Anfang über (`schleifenBlende` in `lib/beamer.ts`,
  zwei Videos in `app/src/beamer/film.ts`). Schafft der Beamer keine
  zwei Videos zugleich, springt die Schleife - sie bleibt nie stehen.
  Videos unter sechs Sekunden springen immer.
- **«Ton der Aufnahme»** spielt den Ton des Videos; die gemachten
  Tonspuren stehen dann beim Start auf null und lassen sich dazuregeln.
- Der Rahmen (Fenster, Kamin) ist über einem Video erst einmal aus - er
  ist gezeichnet, und das fällt neben echtem Bild auf.
- Das Video läuft als eigene Ebene **unter** der Leinwand, vom Beamer
  selbst dekodiert und in voller Auflösung. Die erste Fassung malte jedes
  Bild auf die Leinwand; das kostet bei 4K mehr, als der Rechner im
  Beamer hat.
- Gilt auch für Adressen im eigenen Netz (ein Video auf dem NAS): Der
  Hub lädt, was man ihm nennt, speichert aber nur, was sich als Video
  oder Bild ausweist.

Ein hochgeladenes Video («Vom Gerät hochladen», bis 400 MB) steht in
derselben Liste - das ist der Weg, wenn eine Seite ihre Dateien nur an
den Browser herausgibt, in dem man angemeldet ist: dort herunterladen,
hier hochladen.

**Wenn ein Video nicht erscheint.** Zwei Stellen sagen warum, statt die
Wand schwarz zu lassen:

- **Beim Laden** der Hub: «Unter der Adresse liegt keine Video- oder
  Bilddatei» (es war die Adresse einer Seite), «Die Seite gibt die Datei
  nicht an den Hub heraus (403)» oder «Unter dieser Adresse liegt nichts
  (404)».
- **Beim Abspielen** die Anzeige am Beamer: Kann ihr Browser das Video
  nicht spielen (ein Format wie HEVC vom iPhone, eine kaputte Datei),
  meldet sie das dem Hub, und es steht rot in der Karte oben im Reiter.
  Eine eingebaute Szene zeigt dann ihre gezeichnete Fassung. MP4 mit
  H.264 geht überall.

## Wenn das Bild schlecht ist oder das Video stockt

Gemeldet am zweiten Abend: «Die Qualität ist sehr schlecht, obwohl es
4K-Videos sind, und es lädt immer wieder.» Von aussen sieht man nicht, ob
das am Video liegt, an der Leitung oder am Rechner im Beamer - darum
**misst die Anzeige** und meldet es alle fünf Sekunden dem Hub. In der
Karte oben im Reiter steht dann zum Beispiel:

> Anzeige 1920 × 1080 · Video 3840 × 2160 · 18 % der Bilder ausgelassen ·
> 5-mal gestockt

und darunter nur die Hinweise, die zu den Zahlen passen
(`anzeigeAuskunft` in `app/src/lib/beamer.ts`). Was die Zahlen heissen:

- **Anzeige**: wie viele Bildpunkte der Browser am Beamer wirklich
  zeichnet. Der Halo+ hat 1920 × 1080; steht hier weniger, bremst die
  Einstellung des Browsers (Zoom, Skalierung), nicht das Video.
- **Video**: die echte Auflösung der Datei. **4K nützt am Halo+ nichts**:
  Er zeigt davon ein Viertel der Bildpunkte, muss aber alle
  entschlüsseln. 1080p sieht an der Wand gleich aus, lädt viermal
  schneller und läuft flüssiger.
- **Bilder ausgelassen**: Der Rechner im Beamer kommt nicht nach.
- **gestockt**: Der Puffer lief leer - die Leitung ist zu langsam. Holt
  der Beamer die Datei über die Adresse von aussen (die App läuft über
  einen Proxy), nennt der Hinweis den Ausweg: unter «Beamer einrichten»
  die Adresse des Hubs im Heimnetz eintragen.
- **YouTube liefert …p**: was YouTube gerade schickt. Das entscheidet
  YouTube nach Leitung und Gerät; die Anzeige wünscht sich 1080p, zugesagt
  ist das nicht.

Dazu zwei Dinge, die die Anzeige seither selbst besser macht:

- Das **zweite Exemplar** für die Überblendung lädt erst zwölf Sekunden
  vor dem Ende, nicht mehr von Anfang an mit - zwei 4K-Videos teilten sich
  sonst die Leitung und zwei Dekoder.
- Ist eine Szene **nur Video** (kein Rahmen, keine Partikel, Schwarzwert
  null), verschwindet die Leinwand darüber ganz, statt als durchsichtige
  Fläche bei jedem Bild mit dem Video verrechnet zu werden. Ob das am
  Beamer spürbar hilft, ist nicht gemessen.
- Die **Vorschau** im Reiter spielt das Video nicht mit, solange es an
  der Wand läuft.

## YouTube

Die langen Stimmungsvideos liegen fast alle bei YouTube. Eine
**YouTube-Adresse** (`youtu.be/…`, `youtube.com/watch?v=…`) geht überall,
wo eine Video-Adresse hingehört - auf zwei Wegen, zwischen denen die App
wählen lässt:

### Herunterladen (die Vorgabe)

Der Hub holt **die ersten Minuten** (5, 10, 20 oder 30; höchstens 60) in
1080p und legt sie als Datei ab. Danach läuft das Video wie jede andere
Aufnahme: ohne Internet, ohne Werbung, in voller Güte und in nahtloser
Schleife. Nur ein Stück, weil diese Videos oft zehn Stunden dauern - zehn
Stunden in 1080p sind fünfzehn Gigabyte, und für eine Schleife reichen
Minuten.

Code: `hub/homepilot/integrations/youtube.py` (mit `yt-dlp`, Extra
`youtube`, im Abbild dabei; das Zuschneiden macht ffmpeg), die Regeln in
`core/beamer.py` (`YOUTUBE_FORMAT`, `youtube_absage`).

- **Welche Fassung:** höchstens 1080 Zeilen - mehr zeigt der Halo+ nicht,
  müsste es aber entschlüsseln - und zuerst H.264, das sein Rechner von
  sich aus kann.
- **Das widerspricht den Nutzungsbedingungen von YouTube.** Das ist eine
  Entscheidung des Haushalts, nicht des Codes; sie ist am 1. Dezember
  gefallen, nachdem der eingebettete Player am Beamer schlecht aussah und
  immer wieder nachlud.
- **Es kann von heute auf morgen aufhören.** YouTube sperrt `yt-dlp`
  regelmässig aus, und `yt-dlp` zieht nach. Darum hat das Paket keine
  obere Grenze: Jeder Bau des Abbilds («Update») holt die neuste Fassung.
  Geht ein Download plötzlich nicht mehr, ist ein Update der erste
  Versuch.
- **«YouTube verlangt eine Anmeldung («kein Roboter»)»**: YouTube traut
  dem Anschluss gerade nicht. Später noch einmal versuchen - oder das
  Video über den Player abspielen.
- `yt-dlp` braucht für YouTube eine JavaScript-Laufzeit (Deno, als Paket
  `deno` mit installiert). Gibt es für die Bauart des Hub-Rechners kein
  fertiges Rad, fehlt sie: Dann liefert YouTube weniger Fassungen oder
  keine. `docker exec homepilot-hub deno --version` zeigt, ob sie da ist.

**Geprüft:** das Zuschneiden, Ablegen, Abbrechen und Aufräumen gegen ein
Testvideo, die Installation der Pakete in einer frischen Umgebung, und
dass `yt-dlp` die Fassungen des Videos sieht. **Nicht geprüft:** ein
ganzer Download von YouTube - aus der Umgebung, in der das gebaut wurde,
verlangt YouTube die Anmeldung. Vom Anschluss im Haus aus ist das der
Normalfall, der funktioniert; gesehen hat es noch niemand.

### Über YouTube abspielen

Der Beamer spielt die Adresse im eingebetteten YouTube-Player, der wie
ein Video unter der Leinwand liegt (`app/src/beamer/youtube.ts`). Rahmen
und Partikel bleiben darüber. Nichts wird gespeichert.

Was das kostet, verglichen mit einer geladenen Datei:

- Der Beamer braucht **Internet**, bei jedem Start.
- YouTube kann **Werbung** davorsetzen und blendet am Anfang kurz den
  Titel ein. Der Player liegt darum leicht über den Rand hinaus.
- Manche Videos **erlauben das Einbetten nicht**. Das meldet der Player,
  und es steht rot in der Karte oben im Reiter.
- Keine nahtlose Überblendung am Ende - bei Videos von mehreren Stunden
  spielt das keine Rolle.

**Im Browser geprüft:** dass die Adresse erkannt und gespeichert wird, der
Player geladen wird und seine Fehler bis in die App kommen. **Nicht
geprüft:** dass ein Video wirklich spielt - aus der Umgebung, in der das
gebaut wurde, verweigert YouTube jedes Video, auch ein Referenzvideo.

Der Anlass: Die erste Fassung lehnte eine YouTube-Adresse ab, zeigte die
Ablehnung aber nur auf der Hauptseite. Im Baukasten schien der Knopf
«Änderungen speichern» einfach nichts zu tun. Die Meldung des Hubs steht
jetzt direkt über dem Knopf.

## Eigene Szenen ändern und löschen

An der Karte einer eigenen Szene stehen **«Bearbeiten»** und
**«Löschen»** (zweimal tippen). «Bearbeiten» öffnet den Baukasten mit
allem, was die Szene hat - Name, Bild oder Video, Rahmen, Partikel. Eine
neue Adresse lädt der Hub beim Speichern und sagt dabei, ob darunter
wirklich ein Bild oder Video liegt; läuft die Szene gerade, bekommt die
Wand sofort die neue Fassung.

## Einschalten

Gemeldet am 5. Dezember: «Wenn ich ein Video abspiele, schaltet sich der
Beamer nicht ein. Auch wenn ich die PlayStation einschalte, nicht.»

**Ein ausgeschalteter XGIMI ist nicht im Netz.** Wake-on-LAN und ADB -
die beiden Wege, mit denen der Hub bisher weckte - erreichen ihn dann
nicht. Er hört nur noch auf eines: das Bluetooth-Signal, das seine
Fernbedienung beim Druck auf «Ein» sendet (ein Rundruf mit der
Herstellerkennung `0x0046` und einem Kennwert von 16 Bytes, der zu
genau diesem Beamer gehört). Das ist nicht am Halo+ im Haus gemessen,
sondern der Stand der Leute, die XGIMI-Beamer in Home Assistant
einbinden ([Xgimi-4-Home-Assistant](https://github.com/manymuch/Xgimi-4-Home-Assistant));
es deckt sich mit dem, was im Haus zu sehen war.

Der Rechner des Hubs hat kein Bluetooth (`docker01` ist eine VM, siehe
`docker-compose.portainer.yml`). Es bleiben drei Wege:

1. **Die Fernbedienung.** Szene starten, den Beamer einschalten - die
   Szene beginnt dann von selbst. Das geht heute, ohne alles.
2. **Ein Bluetooth-Wecker.** Ein ESP32 an einem USB-Netzteil in
   Reichweite des Beamers sendet das Signal der Fernbedienung; der Hub
   stösst ihn über eine Adresse an. Im Haus ist es ein M5Stack ATOM U.
   Aufbau und Einrichtung: «Der Bluetooth-Wecker» weiter unten.
   Auch der Ein-Knopf an der Kachel «Beamer Büro» und der Schritt
   «Beamer ein» in einer Szene gehen seit Punkt 768 über ihn - vorher
   antwortete die Kachel «Fernseher nicht erreichbar», weil sie nur die
   Power-Taste über das Netz kannte.
3. **HDMI-CEC** - am Halo+ **weckt es nicht** (am 5. Dezember im Haus
   ausprobiert, siehe unten). Gedacht war es für «PlayStation an →
   Beamer an». Verkabelt ist es im Haus so: PlayStation und Switch an der Hue Sync Box im Büro, die Box
   am Beamer. Schaltet die PlayStation ein, sagt sie es über das Kabel
   weiter («One Touch Play»), und ein Beamer, der darauf hört, geht mit
   an - ganz ohne Hub. Drei Stellen müssen stimmen:
   - **Der Beamer hört darauf.** Zwei Android-Einstellungen
     (`hdmi_control_enabled`, `hdmi_control_auto_wakeup_enabled`); der
     Hub liest und setzt sie über ADB, solange der Beamer läuft: «Beamer
     einrichten» → «Mit der PlayStation einschalten» → «Am Beamer
     prüfen» / «Am Beamer einschalten» (`cec_stand`, `cec_befehle` in
     `core/beamer.py`, `GET`/`POST /api/beamer/cec`). «Gerät automatisch
     ausschalten» fasst er nicht an.
   - **Die PS5 sagt es weiter:** Einstellungen → System → HDMI →
     «HDMI-Geräteverbindung aktivieren» und «One-Touch-Wiedergabe».
   - **Die Sync Box reicht es durch** - mit aktueller Firmware; ältere
     gaben das Einschalten nicht verlässlich weiter.

   Am Halo+ gelesen (5. Dezember): `hdmi_control_enabled` = 1,
   «ausschalten» = 0, «mit angehen» **nie gestellt** (`null`) - dann
   gilt die Vorgabe des Systems, bei Android «ja». Die erste Fassung
   der Karte las `null` als «kennt der Beamer nicht» und schrieb
   darunter «geht nicht mit an»; beides war falsch. Die Karte zeigt
   seither auch, welche Geräte sich über das Kabel beim Beamer gemeldet
   haben (`dumpsys hdmi_control`, `cec_auskunft`): Steht die PlayStation
   nicht darin, endet CEC an der Sync Box. Am Halo+ gesehen (5. Dezember, nach
   «Am Beamer einschalten»): beide Schalter an, über das Kabel gemeldet
   «PlayStation 5» - die Sync Box reicht CEC also durch. **Und dann der
   Versuch:** Beamer aus, PlayStation ein - **der Beamer blieb aus.**
   Ausgeschaltet hört der Halo+ nicht aufs Kabel; an den Einstellungen
   liegt es nicht. CEC bleibt für den laufenden Beamer nützlich (er
   erfährt darüber, dass die PlayStation da ist), zum Einschalten
   braucht es den Wecker.

### Mit einem Gerät einschalten

Weil das Kabel den Beamer nicht weckt, sieht der Hub selbst zu:
«Beamer einrichten» → «Mit der PlayStation einschalten» führt eine Liste
von Geräten (`weck_geraete`). Geht eines davon an, prüft der Hub, ob der
Beamer schon läuft - wenn nicht, stösst er den Wecker an und wiederholt
das alle zwanzig Sekunden, bis der Beamer antwortet oder zwei Minuten
um sind (`_auf_zustand`, `_aufwecken` in `core/beamerdienst.py`; die
Regeln `geht_an`, `weck_geraet_satz` in `core/beamer.py`). Was zuletzt
geschah, steht unter der Liste («Zuletzt: PlayStation ging an - der
Beamer ist geweckt.»).

- Es zählt nur der **Wechsel** auf «an». Eine laufende PlayStation, die
  ihr Spiel wechselt, weckt nicht noch einmal - sonst ginge ein Beamer
  wieder an, den jemand mit Absicht ausgeschaltet hat.
- In den ersten neunzig Sekunden nach dem Start des Hubs weckt nichts:
  Dann melden sich alle Geräte neu, auch die, die seit Stunden laufen.
- Eine Szene startet dabei **nicht** - wer spielen will, will kein
  Kaminfeuer.
- Die **Nintendo Switch** steht nicht in der Liste: Nintendo sagt dem
  Hub nicht, wann sie läuft. Für sie bleibt der Taster am Wecker.

### Der Bluetooth-Wecker

Die Vorlage liegt in `deploy/esphome/xgimi-wecker.yaml` (ESPHome,
geprüft mit 2026.6). Gebaut für den **M5Stack ATOM U**; auf einem
anderen ESP32 streicht man die Abschnitte für Taster und Lämpchen. Es
steht nichts Persönliches darin - weder das WLAN noch der Kennwert des
Beamers. Beides bekommt das Teil nach dem Aufspielen:

1. **Aufspielen.** Bauen mit `esphome compile xgimi-wecker.yaml`; die
   Datei `firmware.factory.bin` liegt danach unter
   `.esphome/build/xgimi-wecker/.pioenvs/xgimi-wecker/`. Den ATOM U in
   einen Rechner stecken, in Chrome oder Edge `https://web.esphome.io`
   öffnen → «Connect» → den Anschluss wählen → «Install» → die Datei.
2. **WLAN.** Gleich danach auf derselben Seite «Configure Wi-Fi» - oder
   mit dem Telefon ins Netz «XGIMI-Wecker» gehen, das das Teil aufspannt,
   solange es keines kennt. Nur 2,4 GHz. Die Adresse, die es bekommt, im
   Router festhalten.
3. **Hinstellen.** In ein USB-Netzteil in der Nähe des Beamers - nicht
   in den Beamer selbst, dessen Buchse ist ohne Strom, wenn er aus ist.
4. **Fernbedienung anlernen.** Beamer aus. Den Taster am ATOM U zwei
   Sekunden halten (oder auf seiner Seite `http://<adresse>/` den Knopf
   «anlernen») - er leuchtet orange und lauscht eine Minute. Jetzt die
   Ein-Taste der Fernbedienung drücken: Grün heisst gelernt, der
   Kennwert (32 Zeichen) steht danach auf der Seite. Rot nach einer
   Minute: nichts gehört.
5. **Probieren.** Beamer wieder aus, eine halbe Minute warten, den
   Taster kurz drücken: Blau heisst «sendet», und der Beamer sollte
   angehen. Rot: kein Kennwert.
6. **Im Hub eintragen.** «Beamer einrichten» → «Adresse eines
   Bluetooth-Weckers»: `http://<adresse>/button/wecken/press`, dann
   «Wecker testen» (`POST /api/beamer/wecker`). Darunter, bei «Mit der
   PlayStation einschalten», die PlayStation ankreuzen.

Der Hub ruft die Adresse beim Start einer Szene und wenn ein gewähltes
Gerät angeht, und er wiederholt es, solange der Beamer schweigt.

**Im Haus geprüft (5. Dezember, ATOM U und Halo+):** Der ATOM U lernt
den Kennwert von der Fernbedienung, und der ausgeschaltete Beamer geht
auf seinen Ruf an. Der Ruf selbst (die 31 Bytes, die Reihenfolge der
Aufrufe) ist aus dem Projekt oben übernommen. Dort ist auch von Beamern
die Rede, deren Kennwert einen Zähler enthält, der sich mit jedem Druck
ändert - ginge der Halo+ eines Tages nicht mehr an, wäre neu anlernen
der erste Versuch. Auch der Weg über den Hub geht («Wecker testen»,
PlayStation an → Beamer an).

Die Regeln fürs Wecken beim Start einer Szene stehen in `core/beamer.py`
(`weck_hinweis`, `weck_absage`, `weck_adresse_lesen`), der Ablauf in
`core/beamerdienst.py` (`_hochfahren`, `_wecksignal`).

Weckt der Hub den Beamer über die Kachel oder weil ein Gerät anging
(Punkt 772), schickt er danach die Befehle aus «Nach dem Einschalten»
(`nach_wecken`) - als Vorgabe das Wort `hdmi`: Der Hub fragt den Beamer
nach seinem HDMI-Eingang (`dumpsys tv_input`) und schaltet dorthin
(`hdmi_eingaenge`, `hdmi_befehle`); nennt er keinen, bleibt die Taste
«HDMI 1». Wie es ausging, steht hinter dem Satz vom letzten Wecken.
Eine leere Liste stellt es ab.

## Im Alltag

Der Reiter ist seit Punkt 758 eine Fernbedienung: **Ein Tipp auf eine
Szene startet sie.** Oben steht, was läuft, mit Lautstärke, Sleep-Timer
und «Film-Modus». Was man an einer Szene einstellt (Regler, Rahmen,
echte Aufnahme, bei eigenen Szenen Bearbeiten und Löschen), öffnet das
Regler-Symbol auf der Kachel, ein langer Druck oder «Szene anpassen».
Schwarzwert und Tonspuren stehen hinter «Feineinstellung»; «Bild
ausrichten», die Lampenwahl fürs Raumlicht und die Adresse der Anzeige
stehen zuunterst unter «Einrichten».

- **Starten** (Tipp auf die Szene, oder «Auf XGIMI starten» im
  Anpassen-Teil): Der Hub weckt den Beamer, so gut er kann
  (siehe «Einschalten»), öffnet die Anzeige, setzt die Film-Befehle und
  danach die des Profils der Szene. Ist der Beamer aus, steht das nach
  zehn Sekunden in der App - und sobald er läuft, beginnt die Szene von
  selbst (der Hub wartet bis zu fünf Minuten).
- **«Film-Modus (Reset)»**: Film-Befehle, Anzeige schwarz, zurück auf den
  Startbildschirm. Raumlicht zurück auf den Stand von vorher.
- **Sleep-Timer** (30/60/90 Minuten): Die letzten 20 Sekunden blendet das
  Bild aus, dann derselbe Reset - auf Wunsch geht der Beamer danach in
  den Standby.
- **Raumlicht** («Licht an die Szene anpassen»): Die gewählten Lampen
  bekommen Farbe und Helligkeit der Szene und danach ihren Stand von
  vorher. Gemeldet am 5. Dezember: «Ich habe dies aktiviert, aber die
  Leuchten gehen nicht an - auch nach Reset und neuem Start nicht.»
  Seither gilt: Schalter und Lampenwahl wirken **sofort**, auch während
  eine Szene läuft (`licht_nachziehen`); was nicht klappt, steht in der
  App unter dem Schalter (`licht_meldung`), nicht nur im Log; und läuft
  im Zimmer der Lampen eine Hue Sync Box, beendet der Hub ihr Lichtspiel
  zuerst (`_lichtspiel_beenden`) - sonst gehören die Lampen ihr, und
  weil der Beamer dann die Szene zeigt statt des HDMI-Bilds, färbt sie
  nach Schwarz. Nach dem Reset startet der Hub das Lichtspiel nicht von
  selbst wieder. Ob das im Haus die Ursache war, ist nicht bestätigt.
- **Wachhund**: Alle fünf Sekunden fragt der Hub mit `dumpsys window`,
  welche App vorn ist. Ist es zweimal hintereinander nicht mehr der
  Browser (jemand hat Netflix geöffnet oder die Home-Taste gedrückt),
  stellt er von selbst auf «Film» zurück. Die ersten 25 Sekunden nach
  dem Start sind ausgenommen, und er braucht den Paketnamen des Browsers.
- **Reset, der nicht ankam**: Ist der Beamer beim Zurückstellen nicht
  erreichbar, merkt sich der Hub das (auch über einen Neustart) und
  versucht es alle 15 Sekunden wieder. Der Film-Zustand geht nicht
  verloren, weil das WLAN einen Moment weg war.
- **Raumlicht**: Der Schalter im Reiter lässt gewählte Lampen der Szene
  folgen (Kamin warm, Aquarium blau). Was vorher brannte, kommt zurück.
- **Eigene Szene**: Hintergrund (eine eingebaute Landschaft, ein eigenes
  Bild oder ein Video in Schleife), Partikel und Rahmen frei kombiniert.
  Bilder bis 20 MB, Videos bis 400 MB; sie liegen neben der Datendatei
  im Ordner `beamer/`.

## Die Anzeige

`http://<hub>/beamer-display#key=<Schlüssel>` - die Adresse steht unten im
Reiter und lässt sich auch von Hand in jedem Browser öffnen (ein Laptop
am Fernseher tut es ebenso). Der Schlüssel ist **kein** Zugang zum Haus:
Er liest nur den Zustand der Anzeige und die Medien der eigenen Szenen.

Drei Schichten, von hinten nach vorn: der Hintergrund (einmal gezeichnet),
die bewegte Schicht (Partikel, Flammen, Nordlicht - jedes Bild neu), der
Rahmen (Fenster, Kamin, Bullauge). Ohne Szene ist die Seite **schwarz und
leer** (`#000000`, kein Text, kein Mauszeiger).

Schafft der Beamer die Bildrate nicht, rechnet die Anzeige von selbst mit
weniger Bildpunkten (100 → 80 → 66 → 50 %), statt zu ruckeln.

Zum Ansehen ohne Hub-Zustand: `#/beamer-display?szene=kamin` (auch
`&rahmen=0`).

## Am Gerät geprüft

- Der Zugang über «USB-Debugging», Wecken, Öffnen der Anzeige und die
  gezeichneten Szenen laufen am Halo+ im Haus (30. November).

## Am Gerät zu prüfen

- **Echte Aufnahmen.** Im Browser am Rechner geprüft (Laden, Schleife mit
  Überblendung, Ton, Reset), am Beamer noch nicht: ob er 4K flüssig
  spielt und ob er für die Überblendung zwei Videos zugleich schafft.

- **Bildrate.** Im Browser am Rechner laufen alle acht Szenen mit 52 bis
  61 Bildern pro Sekunde. Der Halo+ hat einen schwächeren Chip; ob er 60
  hält oder die Auflösung zurücknimmt, zeigt erst das Gerät.
- **«WLAN nicht verbunden» nach dem Einschalten.** Gemeldet am
  5. Dezember: Die Meldung kommt meist, wenn der Beamer eine Weile im
  Standby war, obwohl das WLAN danach steht. Sie stammt vom Beamer, nicht
  von HomePilot (hier gibt es den Satz nicht) - und sie passt zum Bild:
  Im Standby trennt er sein WLAN, nach dem Wecken braucht es Sekunden,
  und was sofort nachsieht, findet keines. Welche App sie zeigt und ob
  sich das am Beamer abstellen lässt, ist offen.
- **Wechselt er nach dem Wecken auf die PlayStation?** Offen. Mit CEC
  sollte er beim Hochfahren fragen, wer gerade sendet; tut er es nicht,
  bekommt das Wecken durch ein Gerät einen Befehl «danach auf HDMI».
- **Bildwerte.** Ob sich Bildmodus und Helligkeit über `settings put`
  setzen lassen - siehe «Bildwerte finden».
- **Ton.** Browser spielen Ton erst nach einem Tastendruck, wenn der
  Kiosk-Browser es nicht anders erlaubt. Bleibt es stumm: eine Taste der
  Fernbedienung drücken.
- **Mikrofon für den Visualizer.** Braucht eine sichere Adresse (HTTPS
  oder `localhost`). Über `http://192.168…` gibt der Browser kein
  Mikrofon frei; der Visualizer läuft dann mit einem eigenen Takt.
- **Wachhund.** Dass `dumpsys window` auf dem Halo+ die vordere App in
  der Form meldet, die `vordergrund()` in `core/beamer.py` liest (zwei
  bekannte Formen sind abgedeckt und getestet).

## Bewusst nicht gebaut

- Bild- und Videodateien für die Szenen im Repository.
- Ein Taktabgleich mit der Hausmusik (`core/musik.py`) - der Visualizer
  hört über das Mikrofon oder läuft frei.
- Der Reiter für Gäste und auf der Kinderseite.
