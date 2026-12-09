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

Im Browser steht das Haus in einem Rahmen. Er erscheint erst, wenn die
App mit dem Hub verbunden ist und der Hub gesagt hat, wer da ist; bei
einem Wackler der Verbindung bleibt er stehen, beim Abmelden geht er weg
(`rahmenFrei`). Beim Verlassen des Reiters hängt die App ihn aus - das
Haus lädt beim nächsten Besuch neu. Der Editor speichert von selbst,
oben rechts steht dann «Gespeichert».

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

## Wer was darf

Der Hub entscheidet, nicht die Oberfläche:

- **Gäste** bekommen das 3D-Haus nicht (403, und der Reiter fehlt).
- **Alle anderen** sehen genau die Geräte, die sie auch in der App sehen.
  Ein Kind mit Raumschranke sieht seine Zimmer.
- **Zeichnen** darf, wer Geräte bearbeiten darf und kein Probierkonto ist.
  Alle anderen sehen den Editor gar nicht, und speichern kann für sie
  auch die Schnittstelle nicht.
- **Schalten** geht über denselben Weg wie ein Tipp auf die Kachel - mit
  Kindersperre, Raumschranke, Probierkonto und Eintrag im Protokoll.
- **Schlösser und die Alarmanlage** sind zu sehen, aber das 3D-Haus
  schaltet sie nie: «Schlösser und die Alarmanlage schaltet das 3D-Haus
  nicht - das geht in der App.» Eine Szene des Hubs, in der ein Schloss
  steckt, steht deshalb auch nicht zur Wahl.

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
- **Er kommt nirgends hin als zum Hub.** Die Seite trägt eine
  Content-Security-Policy, die Skripte und Verbindungen nur zur eigenen
  Adresse erlaubt. Der Hub nennt der Oberfläche keine Koordinaten - die
  Funktion «Umgebung aus der Karte», die den Standort an einen fremden
  Kartendienst schickte, bleibt damit aus. Den Sonnenstand rechnet der
  Hub selbst. Verweise nach aussen (Shop, Handbuch, GitHub) öffnen erst
  nach einer Rückfrage, am Wandpanel gar nicht.

Das Token steht nie in einer Adresse: Die Seite schickt es im Kopf der
Anfrage und am WebSocket in der ersten Nachricht. Die App übergibt den
Zugang hinter dem `#` - dieser Teil einer Adresse geht nicht an den
Server und steht in keinem Protokoll.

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

## Grenzen

- **iPhone und iPad:** In der App steht eine Karte, die das Haus im
  Browser öffnet. Für eine Ansicht *in* der App bräuchte es ein natives
  Modul (WebView) - das hiesse `runtimeVersion` hoch und ein
  TestFlight-Build. Bewusst nicht in dieser Runde.
- **Ein Plan.** Mehrere Gebäude («Grundrisse») nimmt der Hub nicht an.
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
| App | `app/src/screens/Haus3dScreen.tsx` / `.web.tsx`, `app/src/lib/haus3d.ts` |

Die Daten liegen im Ordner `haus3d` neben der Datendatei des Hubs:
`plan-main.json`, `verlauf/` (höchstens 20 Wiederherstellungspunkte),
`bilder/` und `kennungen.json`. Der Ordner reist in der Sicherung des
Hubs mit. Grenzen: ein Bild höchstens 8 MiB, 200 Bilder, zusammen 64 MiB.

### Kennungen

NeonPlan erwartet Kennungen in der Form von Home Assistant
(`light.wohnzimmer`). Der Hub rechnet sie aus seiner eigenen Kennung und
der Art des Geräts: `<art>.<integration>_<name>`. Wer einem Gerät unter
«Was ist das?» eine andere Art gibt, ändert damit den Teil vor dem
Punkt - der Dienst merkt das und zieht den Plan und seine
Wiederherstellungspunkte nach. Ein umbenanntes Zimmer zieht beim nächsten
Start des Hubs mit.

## Im Browser geprüft

Mit einem Demo-Hub und Chromium, gemessen statt angesehen: zeichnen im
Editor, ein Tipp auf die Lampe schaltet sie beim Hub, dimmen, Store
fahren, Szene, Bild hochladen, Sicherung ausgeben und einspielen,
Wiederherstellungspunkt, zweites Fenster sieht die Änderung des ersten,
Neustart des Hubs bei offener Seite, Gast, Kind, Probierkonto,
Benutzerwechsel, Wandpanel in Echtzeit (ein Tipp im Rahmen hält es wach),
iPad quer, niedriges Fenster, Telefonbreite. Dabei kein Abruf an eine
fremde Adresse, kein Verstoss gegen die Content-Security-Policy und kein
Token in einer Adresse.

## Am Gerät zu prüfen

- Safari auf iPhone und iPad: ob das Haus flüssig zeichnet, ob der Weg
  aus der App in den Browser und zurück (`homepilot://`) trägt.
- Ein echtes Wandpanel: Berührung im Rahmen, Nachtschleier.
- Echte Geräte statt der Demo: Hue-Lampen mit Farbe, Storen mit Lamellen,
  Zigbee-Kontakte, die Sonos-Boxen. Die Übersetzung ist an den Befehlen
  der Integrationen ausgerichtet, aber nur an der Demo am Bild geprüft.
- Hinter dem Proxy mit HTTPS (`wss://`).
