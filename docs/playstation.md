# PlayStation 5 anbinden

Punkt 643 der Werkbank. Die Konsole steht im Hub wie der Android TV:
eine Kachel mit Zustand und laufendem Spiel, die Fernbedienung in der
App, die Karte auf dem Sperrbildschirm, solange sie läuft. Gekoppelt
wird einmal, in der App unter Einstellungen → Verbindungen.

Code: `hub/homepilot/integrations/playstation.py` (Hub),
`hub/homepilot/api/routes/playstation.py` (Routen), die Karte in
`core/livekarten.py` (`karten_tv`).

## Was ohne Zusatzpaket geht - und was nicht

Die Konsole spricht zwei Sprachen. Die eine ist das Discovery-Protokoll
(DDP): ein UDP-Paket hin, eines zurück, lokal, ohne Anmeldung. Darüber
weiss der Hub, ob sie läuft oder ruht und welches Spiel offen ist - und
darüber weckt er sie. Das ist eigener Code und braucht keine Bibliothek.

Die andere ist Remote Play: verschlüsselt, an ein PSN-Konto gebunden.
Nur darüber lässt sich die Konsole in den Ruhemodus schicken oder eine
Taste drücken. Dafür braucht der Hub `pyremoteplay`:

```bash
pip install "homepilot[playstation]"
```

Im Abbild ist es dabei (`hub/Dockerfile`). Fehlt es, bleiben Zustand
und Wecken; Ruhemodus und Tasten antworten mit dem Satz oben, und die
Systemseite nennt das Extra unter «Was fehlt».

## Einrichtung, Schritt für Schritt

**1. Die Konsole eintragen** - in der `config.yaml`:

```yaml
  - integration: playstation
    devices:
      - host: 192.168.1.60
        name: PlayStation 5
```

Der Konsole in der Fritzbox (oder wo auch immer) eine feste Adresse
geben; der Hub spricht sie über die IP an. Nach dem Hub-Start steht die
Kachel da - «aus oder im Ruhezustand», falls die Konsole nicht
antwortet, sonst mit Zustand.

Damit sie sich aus dem Ruhemodus wecken lässt, müssen an der Konsole
unter Einstellungen → System → Energie sparen → «Im Ruhemodus verfügbare
Funktionen» beide Schalter an sein: «Mit dem Internet verbunden bleiben»
und «Einschalten der PS5 aus dem Netzwerk aktivieren». Der Hub klopft
auch an eine Konsole, die schweigt (gezielt und als Rundruf, Punkt 768)
- eine PS5 im Ruhemodus antwortet nach ein paar Stunden oft nicht mehr
auf die Statusfrage. Rührt sie sich danach nicht, sagt die Absage genau
das.

**2. Die PSN-Anmeldung** - in der App unter Einstellungen → Verbindungen,
Abschnitt «PlayStation», «Mit PSN anmelden». Es öffnet sich die
Anmeldeseite von Sony. Nach dem Anmelden landet man auf einer Seite,
die nur «redirect» zeigt und deren Adresse mit
`https://remoteplay.dl.playstation.net/remoteplay/redirect` beginnt.
**Diese Adresse** kopieren und in der App einfügen. Der Hub holt sich
daraus die Kontokennung und legt sie in `playstation-token.json` neben
die Datendatei - kein Passwort, kein Token, nur die Kennungen.

Der häufigste Fehler: Man kopiert die Anmeldeseite statt der Seite
danach. Die App sagt es dann so.

Ab hier kann der Hub die Konsole aus dem Ruhemodus wecken.

**3. Der Code von der Konsole** - die Konsole muss dabei an sein. Auf
der PS5: Einstellungen → System → Remote Play → «Gerät verbinden». Dort
steht ein achtstelliger Code; in der App eintippen (Leerzeichen sind
egal). Der Hub registriert sich damit als Remote-Play-Gerät; die
Registrierung liegt in `playstation-profile.json` neben der Datendatei.

Ab hier gehen Ruhemodus und Tasten. Die Kachel zeigt «gekoppelt».

Beide Dateien stehen in der `.gitignore` und gehören ins Backup, nie ins
Repository. «Neu koppeln» in der App legt sie als `.alt` beiseite und
beginnt von vorn - nötig, wenn die Konsole zurückgesetzt wurde oder ein
anderes Konto her soll.

## Was die Kachel kann

- Ein/Aus: Einschalten weckt aus dem Ruhemodus (DDP) und meldet danach
  im Hintergrund das gekoppelte Konto an - sonst bliebe die Konsole auf
  der Profilauswahl stehen, und bis man dort von Hand ein Profil wählt,
  wirkt keine Taste. Dafür öffnet der Hub, sobald die Konsole oben ist,
  eine Remote-Play-Sitzung (wie die Remote-Play-App): Sie landet direkt
  im Konto. Das braucht die abgeschlossene Kopplung; ohne sie weckt der
  Hub nur, und das Profil wählt man selbst. Ausschalten schickt in den
  Ruhemodus (Remote Play). Eine ruhende Konsole auszuschalten gilt als
  erledigt, damit «niemand mehr zuhause» nicht an ihr hängen bleibt.
- Tasten: Steuerkreuz, Kreuz, Kreis, Dreieck, Quadrat, Options, Share,
  PS. Die bestehende Fernbedienung der App funktioniert ohne Änderung:
  `ok` ist Kreuz, `back` Kreis, `home` die PS-Taste.
- Tastenfolge (Punkt 776): Die Konsole kennt keinen Befehl «öffne
  Plex» - weder DDP noch Remote Play starten eine App. Was bleibt, ist
  der Weg der Hand: In einer Szene oder einem Ablauf steht an der
  PlayStation der Schritt «Tastenfolge», mit den Tasten als Wörter,
  etwa `ps warten:2 r1 rechts rechts kreuz`. Der Hub weckt die Konsole, falls sie ruht («ein» braucht es
  daneben nicht), wartet, bis sie
  läuft (höchstens 90 Sekunden, danach noch 8 für den
  Startbildschirm), und drückt sie dann der Reihe nach, 0,6 Sekunden
  auseinander. Wörter: `hoch`, `runter`, `links`, `rechts`, `kreuz`,
  `kreis`, `dreieck`, `quadrat`, `ps`, `options`, `share`, `l1`, `r1`,
  und `warten:3` für eine Pause in Sekunden. Ein Tippfehler wird beim
  Auslösen abgelehnt und beim Namen genannt, nicht still übersprungen.
  **Nach der letzten Taste trennt der Hub die Sitzung sofort** (Punkt
  792) - auch bei `session_idle: 0`. Ein `warten:N` am Ende hielte die
  Sitzung N Sekunden länger offen (Pausen zählen zur Folge, getrennt wird
  erst danach) - nur sinnvoll, wenn die App vor dem Trennen etwas braucht,
  bei Spotify eher das Gegenteil (siehe «Die Remote-Play-Sitzung»). Zwei Folgen laufen nie zugleich: Die zweite
  wartet auf die erste. Der Ruhemodus (zweiter Druck auf eine Szene)
  bricht eine laufende oder wartende Folge ab, bevor er sendet.
  **Die Folge ist blind:** Der Hub sieht nicht, was auf dem Bildschirm
  steht. Die PS5 reiht ihre Medien-Apps nach der letzten Benutzung -
  wer zwischendurch Netflix öffnet, verschiebt Plex um einen Platz.
  Verlässlich ist die Folge darum nur, wenn die gewünschte App die
  zuletzt benutzte Medien-App ist oder fest an ihrem Platz steht.
- Zustand: `state` on/off, `standby`, `app` (Spielname), `title_id`,
  `konsole` (PS5/PS4), `paired`, `remote_play`.

## Bekannte Grenzen

- **Kein App-Start.** Das Protokoll kann nichts starten, nur sehen, was
  läuft. `apps` bleibt leer, `launch_app` gibt es nicht.
- **Die Sitzung ist sichtbar** und gehört zu den Grenzen: Wann sie
  offen ist, wann sie zugeht und was die PS5 währenddessen verweigert,
  steht im Abschnitt «Die Remote-Play-Sitzung» weiter unten.
- **Ganz aus ist ganz aus.** Nur der Ruhemodus antwortet auf DDP und
  lässt sich wecken. Wer die Konsole ausschaltet statt in den Ruhemodus
  zu schicken, sieht «nicht erreichbar».
- **Eine Remote-Play-Sitzung auf einmal.** Spielt jemand über die
  Remote-Play-App am Telefon, kommt die Sitzung des Hubs nicht zustande;
  die Absage sagt es.
- **Quellport 9303.** Die PS5 antwortet nur auf Anfragen von diesem
  Port. Läuft auf dem Hub-Rechner ein zweites Programm, das ihn belegt
  (etwa ein zweiter Hub), schweigt die PS5; eine PS4 antwortet weiterhin.

## Die Remote-Play-Sitzung (Punkt 792)

Für Standby und Tasten baut der Hub eine Remote-Play-Sitzung auf, ohne
Video. Solange sie steht, sendet er den Pad-Zustand im Takt weiter - das
hält sie am Leben; ohne diesen Strom legt die Konsole sie nach ein paar
Sekunden selbst ab. Beim Auf- und Abbau meldet die Konsole «Remote Play
verbunden»/«getrennt», und wer am Controller spielt, sieht das im
Bildschirm-Eck.

**Warum das wichtig ist.** Eine bestehende Remote-Play-Sitzung lässt die
PS5 manche Apps nicht öffnen - gemeldet: **Spotify**. Im Haus stand
zwölf Minuten nach der letzten Szene im Protokoll der Konsole noch ein
«PC» als verbunden. Zwei Ursachen, beide behoben:

1. **Die Sitzung blieb offen.** Eine Tastenfolge trennte nie selbst,
   sondern verliess sich auf den Leerlauf (`session_idle`, Standard 120 s)
   - und bei `session_idle: 0` («nie trennen») gab es keinen Leerlauf.
   Die Protokollzeilen verrieten es: zwei Tastenfolgen im Abstand von
   zwölf Minuten, dazwischen weder «… offen» noch «… getrennt (keine
   Taste mehr)» - es war dieselbe Sitzung.
2. **Die Bibliothek trennt ohne Abschied.** `pyremoteplay` 0.7.6
   (`Session.stop()`) setzt das Stop-Ereignis, **bevor** es
   `RPStream.stop()` aufruft; das schickt das Disconnect-Paket nur, wenn
   dasselbe Ereignis noch nicht gesetzt ist - es ist aber dasselbe.
   Ergebnis: Die Sitzung ist beim Hub zu, die Konsole hält sie bis zu
   ihrer eigenen Zeitüberwachung für verbunden. Der Hub schickt das Paket
   jetzt selbst, vorher (`sauber_trennen` in `playstation.py`): erst den
   Controller-Worker anhalten, dann `RPStream._disconnect()`, dann
   `device.disconnect()`. Gemessen mit den echten Klassen der Bibliothek
   gegen einen UDP-Empfänger statt der Konsole: ohne den Schritt kommt
   **0** Pakete an, mit ihm **1**. Der Griff ist privat; fehlt er in einer
   anderen Bibliotheksversion, bleibt es beim alten Verhalten und das
   Protokoll warnt **einmal** («… bietet das Disconnect-Paket nicht an»).

**Wann sie öffnet und wann sie zugeht:**

| Anlass | Öffnet | Trennt |
| --- | --- | --- |
| Tastenfolge (`key_sequence`) | bei der ersten Taste | **sofort** nach der letzten (Erfolg, Fehler, verworfen, Abbruch), auch bei `session_idle: 0` |
| Einzeltaste der Fernbedienung | bei der ersten Taste | nach `session_idle` Sekunden ohne Taste (Standard 120; `0` = nie von selbst) |
| Standby (`turn_off`) | wenn keine offen ist | sofort danach - auch wenn er an der Prüfung scheitert oder die Kachel schon «aus» zeigt: Eine von ihm abgebrochene Folge hinterlässt keine offene Sitzung |
| Anmeldung nach dem Wecken | sobald die Konsole oben ist - **es sei denn**, eine Folge oder Taste war schneller | nach 20 s ohne Folge oder Taste (`ANMELDEN_HALTEN`), auch bei `session_idle: 0`; eine Taste stellt den gewöhnlichen Leerlauf wieder ein, eine Folge trennt selbst. Öffnet eine Folge oder Taste die Sitzung zuerst, ist die Anmeldung überflüssig (jede Sitzung meldet das Konto an) und wird abgebrochen (`_anmeldung_erledigt`) - sonst öffnete sie nach einer kurzen Folge noch einmal 20 s lang eine zweite Sitzung |
| Konsole geht in den Ruhemodus oder antwortet nicht | - | sofort (Geräteschleife) |
| Hub-Neustart | - | sofort (`teardown`) |

Wird ein **Aufbau abgebrochen** (Standby oder Neustart, während die
Anmeldung nach dem Wecken noch verbindet), trennt der Hub das halb
aufgebaute Gerät mit Abschied: Die Bibliothek führt die Sitzung nach dem
Verbinden schon als «läuft», und niemand ausser dem Hub kennt sie. Dasselbe
gilt für einen Aufbau, der nicht «bereit» wird. Eine Sitzung, die noch in der
Anmeldung steckt (Zustand «INIT», die Konsole legt das Remote-Play-Gerät
schon an), stoppt `RPDevice.disconnect()` nicht - es beendet nur laufende; der
Hub ruft darum danach `session.stop()` (öffentlich, `sauber_trennen`). Und weil
`RPStream.stop()` wegen des schon gesetzten Ereignisses auch den UDP-Anschluss
des Datenstroms nicht schliesst, tut der Hub es nach dem Paket selbst
(`datenstrom_schliessen`; das Schliessen leert die Sendeschlange, das Paket
geht trotzdem hinaus - mit den echten Klassen gemessen: 1 Paket, und 20
Sitzungen hinterlassen keinen offenen Dateibeschreiber mehr, vorher 20). Beide
Griffe sind abgesichert: Fehlt `is_stopped` oder `_protocol` in einer anderen
Bibliotheksversion, bleibt es beim alten Verhalten; das Protokoll warnt einmal
(«… Datenstrom-Anschluss …»). Ein Standby **während** das
Wecken noch läuft (bis zu 8 s, noch kein Folge-Task) verwirft die Folge,
bevor sie tastet (`_standby_zaehler`).

Eine Folge, die länger dauert als `session_idle`, wird nicht mitten drin
getrennt: Der Leerlauf-Wecker gilt Einzeltasten und lässt eine Sitzung in
Ruhe, solange eine Folge zählt (zwei Stellen, `_wecker_stellen` und
`_sitzung_verfaellt`; sie decken sich gegenseitig, ein Test hält beide
zusammen fest).

Einzeltasten behalten den Leerlauf mit Absicht: Wer durch Menüs tippt,
soll nicht bei jeder Taste neu verbinden.

**`session_idle: 0` meiden.** Es bleibt möglich, aber beim Start steht
dazu eine Warnung im Protokoll (einmal): Einzeltasten trennen dann nie von
selbst, und die PS5 führt Remote Play bis zum Neustart des Hubs als
verbunden. Den Eintrag aus der `config.yaml` zu nehmen genügt - dann
gelten 120 s. Tastenfolgen und Standby trennen auch bei `0` sofort.

**Was im Protokoll steht** (`docker logs homepilot-hub | grep Remote-Play`):

```
Remote-Play-Sitzung mit <Adresse> offen
Remote-Play-Sitzung mit <Adresse> getrennt (<Grund>)
```

Gründe: `Tastenfolge fertig`, `Tastenfolge verworfen` (die Konsole kam nicht
hoch), `Tastenfolge abgebrochen`, `keine Taste mehr`, `Ruhemodus`,
`Neustart`, `Fehler`, `Konsole antwortet nicht`, `Kopplung zurückgesetzt`,
`Sitzung nicht mehr bereit`. Steht dahinter «, ohne Disconnect-Paket», ist
es das alte Verhalten (andere Bibliotheksversion, oder die Sitzung war schon
tot, oder sie hatte noch gar keinen Datenstrom - nur die Bibliotheksversion
löst die Warnung «… bietet das Disconnect-Paket nicht an» aus). Eine Sitzung, die geöffnet wurde und nie eine «getrennt»-Zeile
bekommt, ist die Spur der Ursache 1.

Ob der **Hub** eine Sitzung offen hält, sagt `health()` der Anbindung
(`sitzung_offen` je Konsole und `session_idle`; es steht im JSON der
Systemdaten, die App zeigt auf der Systemseite nur den Satz «detail») -
bewusst nicht die Kachel: Jeder Wechsel eines Feldes dort liefe als Meldung durch
Abläufe und App. Steht dort `false` und die PS5 führt trotzdem ein
verbundenes Gerät, ist es **nicht** der Hub (etwa die Remote-Play-App am
Telefon, oder eine Sitzung, die die Konsole noch nicht abgeräumt hat).

**Offen, am Gerät zu prüfen:** Der Hub kann eine App nur über Tasten
öffnen, Tasten gibt es nur in einer Sitzung. Ob die PS5 Spotify auch dann
ablehnt, wenn der Druck, der die App startet, **innerhalb** der Sitzung
des Hubs geschieht, ist nicht gemessen. Hilft es, nach dem letzten Druck
etwas zu warten (`warten:N` am Ende der Folge) oder die Sitzung früher zu
beenden, liegt das an der Konsole, nicht am Hub. Szene und Rückfall:
`docs/spotify-buero.md`.

## Wenn es nicht geht

```bash
docker exec homepilot-hub python -m homepilot.integrations.playstation 192.168.1.60
```

zeigt roh, was die Konsole auf eine Statusanfrage antwortet - oder dass
sie schweigt. Antwortet sie, steht in der ersten Zeile `200 Ok` (läuft)
oder `620 Server Standby` (ruht); `running-app-name` ist das Spiel.

**Nach dem Einschalten dauert es ein paar Sekunden, bis die App wirkt.**
Die Konsole muss erst hochfahren, und dann meldet der Hub sich über eine
Remote-Play-Sitzung im Konto an - das ist es, was die Profilauswahl
auslässt. Erst wenn im Protokoll «im Konto angemeldet nach dem Wecken»
steht, gehorcht die Konsole der App. Bis dahin (bis zu anderthalb
Minuten, bei jedem Versuch neu) tut sich nichts - das ist das Hochfahren,
kein Fehler. Kommt stattdessen «Anmelden nach dem Wecken kam nicht
zustande», hat die Sitzung nicht gegriffen; dann bleibt die
Profilauswahl am Controller. Das ist die eine Stelle, an der die PS5
einen physischen Tastendruck verlangen kann, den Remote Play nicht
ersetzt - meist hilft es, in den PS5-Einstellungen unter System →
Remote Play sicherzugehen, dass Remote Play aktiviert und das Konto als
Gerät verbunden ist.

Auf der Sperrbildschirm-Karte trägt die Konsole einen Controller statt
des Fernsehers und «Spielt: …» statt des nackten Namens. Sie ist dort
ein eigenes Gerät: Steht im selben Zimmer ein Android TV, gibt es zwei
Karten mit zwei Fernbedienungen - und die Zusammenlegung von Cast und
Android TV bleibt, wie sie war (`core/livekarten.py`, `eigenstaendig`).
