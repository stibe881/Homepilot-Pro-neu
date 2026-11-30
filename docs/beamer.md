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
- **Alles gezeichnet, nichts geladen.** Die Szenen entstehen auf einem
  Canvas aus Code (keine Bild- oder Videodateien im Repo, keine Lizenzen),
  der Ton aus gefiltertem Rauschen. Eigene Bilder und Videos kommen über
  den Baukasten dazu.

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

## Im Alltag

- **«Auf XGIMI starten»**: Der Hub weckt den Beamer (Wake-on-LAN, dann
  `KEYCODE_WAKEUP`, bis zu 45 Sekunden lang), öffnet die Anzeige, setzt
  die Film-Befehle und danach die des Profils der Szene.
- **«Film-Modus (Reset)»**: Film-Befehle, Anzeige schwarz, zurück auf den
  Startbildschirm. Raumlicht zurück auf den Stand von vorher.
- **Sleep-Timer** (30/60/90 Minuten): Die letzten 20 Sekunden blendet das
  Bild aus, dann derselbe Reset - auf Wunsch geht der Beamer danach in
  den Standby.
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

## Am Gerät zu prüfen

- **Bildrate.** Im Browser am Rechner laufen alle acht Szenen mit 52 bis
  61 Bildern pro Sekunde. Der Halo+ hat einen schwächeren Chip; ob er 60
  hält oder die Auflösung zurücknimmt, zeigt erst das Gerät.
- **ADB im Standby.** Ob der Halo+ im Standby auf ADB antwortet oder
  Wake-on-LAN braucht (und ob er WoL über WLAN überhaupt hört).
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
