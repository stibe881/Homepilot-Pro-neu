# Google Home: freie Sätze an die Google-Lautsprecher

«Hey Google, mach das Arbeitslicht im Büro an», «Hey Google, aktiviere
Homeoffice», «Hey Google, wie warm ist es im Büro?» - ohne für jeden Satz
eine Routine anzulegen.

## Was dahinter steckt - und was nicht

Den gesprochenen Satz gibt Google niemandem heraus; ein eigener Assistent
hinter dem Mikrofon der Lautsprecher ist nicht möglich. Aber der
Lautsprecher selbst (Gemini für Google Home) versteht freie Sätze und
steuert alles, was in Google Home eingebunden ist. Also hängt sich der Hub
dort ein wie ein Hersteller («Cloud-to-cloud»):

| Google fragt | der Hub antwortet |
|---|---|
| `SYNC` - was gibt es? | Lichter, Steckdosen, Storen, Temperaturfühler und die Szenen des Hubs, mit Zimmer |
| `QUERY` - wie steht es? | an/aus, Helligkeit, Farbe, Stellung, Temperatur |
| `EXECUTE` - tu das | schaltet über denselben Weg wie ein Tipp auf die Kachel |
| `DISCONNECT` | löst die Verknüpfung |

**Nicht** an Google gehen Türschlösser und die Alarmanlage - ein Satz, den
ein Lautsprecher von irgendwem hört, öffnet keine Haustür. Ebenso alles,
was sich in Googles Schema nicht ehrlich abbilden lässt (Sauger, Grill,
Kameras, Fernseher).

Was Google daraus macht, bestimmt Google: Ob «ich bin heute im Homeoffice»
ohne weiteres die Szene «Homeoffice» trifft, hängt am Lautsprecher. Eine
Szene mit genau diesem Namen hilft; «aktiviere Homeoffice» geht immer.
Eine Szene hat bei Google keinen abfragbaren Zustand - «ist Homeoffice
an?» beantwortet Google über die Geräte, nicht über die Szene.

## Einrichten

### 1. Drei Angaben in die `hub/secrets.env`

```bash
GOOGLE_HOME_CLIENT_ID=homepilot-google
GOOGLE_HOME_CLIENT_SECRET=<openssl rand -hex 32>
GOOGLE_HOME_PROJECT_ID=<Projekt-Kennung aus Schritt 3>
```

Client-ID und Secret denkt man sich selbst aus und trägt dieselben Werte
in Googles Konsole ein. Danach den Hub neu starten. Solange eine der drei
fehlt, gibt es die Türen unten gar nicht (404).

### 2. Drei Pfade nach aussen freigeben

Google erreicht den Hub aus dem Internet, per HTTPS. Im Nginx Proxy
Manager auf dem Proxy-Host des Hubs (siehe `oeffentliche-adresse.md`)
**genau diese drei Pfade** durchlassen, sonst nichts Neues:

| Pfad | Wozu |
|---|---|
| `/oauth/authorize` | die Zustimmungsseite - fragt nach dem Kopplungscode aus der App |
| `/oauth/token` | Google tauscht Code gegen Tokens |
| `/smarthome` | SYNC, QUERY, EXECUTE, DISCONNECT |

### 3. Projekt in der Google Home Developer Console

Unter <https://console.home.google.com> mit dem Google-Konto anmelden, dem
die Lautsprecher gehören:

1. Projekt anlegen; die **Projekt-Kennung** in die `secrets.env` (Schritt 1).
2. «Cloud-to-cloud» → Integration hinzufügen, Name «HomePilot», Gerätetypen
   Licht, Steckdose, Jalousie, Sensor, Szene.
3. Kontoverknüpfung (OAuth, «Authorization code»):
   - Client-ID und Client-Secret wie in der `secrets.env`
   - Authorization URL: `https://homepilot.deinedomain.ch/oauth/authorize`
   - Token URL: `https://homepilot.deinedomain.ch/oauth/token`
4. Cloud fulfillment URL: `https://homepilot.deinedomain.ch/smarthome`
5. Speichern. Veröffentlichen muss man nichts: Ein Projekt im Test gilt für
   das eigene Konto und den eigenen Haushalt.

### 4. Verknüpfen

1. HomePilot-App → Einstellungen → Verbindungen → «Sprachsteuerung über Google» →
   **Kopplungscode holen** (zehn Minuten gültig, einmal verwendbar).
2. Google-Home-App → Geräte → Hinzufügen → «Funktioniert mit Google Home»
   → «[test] HomePilot» → den Code eintippen → «Erlauben».
3. Google holt die Geräte und fragt nach den Zimmern; die Zimmer des Hubs
   schlägt es vor.

Google handelt danach **als der Benutzer, der den Code geholt hat** - mit
dessen Freigaben, und jeder Befehl steht im Zugriffsprotokoll.

Neue Geräte oder Szenen übernimmt Google mit «Hey Google, synchronisiere
meine Geräte».

## Prüfen und Fehler suchen

Jede Anfrage schreibt eine Zeile ins Log des Hubs:

```bash
docker logs --since 10m homepilot-hub 2>&1 | grep google_home
```

```
google_home ereignis=anfrage absicht=EXECUTE request_id=… benutzer=Stefan geraete=1 fehler=- dauer_ms=84
```

| Was man sieht | Was es heisst |
|---|---|
| keine Zeile | Google erreicht den Hub nicht - Proxy, DNS, Zertifikat; in der Konsole unter «Test» steht Googles Sicht |
| `ereignis=zustimmung_abgelehnt` | Client-ID oder Projekt-Kennung stimmen nicht mit der Konsole überein |
| `ereignis=token_abgelehnt fehler=invalid_client` | das Client-Secret stimmt nicht überein |
| `ereignis=abgewiesen grund=token` | Verknüpfung gelöst oder Benutzer gesperrt - in der Google-Home-App neu verknüpfen |
| `fehler=…:hardError` | der Hub konnte das Gerät nicht schalten - derselbe Grund wie an der Kachel |

Von Hand, ohne Google (mit einem Zugriffstoken aus dem Tausch):

```bash
curl -s https://homepilot.deinedomain.ch/smarthome \
  -H "Authorization: Bearer $ZUGRIFF" -H "Content-Type: application/json" \
  -d '{"requestId":"1","inputs":[{"intent":"action.devices.SYNC"}]}'
```

## Trennen

In der HomePilot-App am Abschnitt «Sprachsteuerung über Google» (Papierkorb) oder in der
Google-Home-App. Beides entwertet die Tokens sofort.

## Wo es im Code steht

- `hub/homepilot/core/googlehome.py` - die Übersetzung in Googles Schema,
  ohne Netz; die Schnittstelle `Haus` trennt sie von der Steuerung.
- `hub/homepilot/core/googlehomedienst.py` - Codes und Tokens.
- `hub/homepilot/api/routes/googlehome.py` - die drei Türen und die Routen
  für die App; `api/googleseite.py` - die Zustimmungsseite.
- `app/src/components/GoogleHomeKopplung.tsx` + `lib/googlehome.ts`.

## Was am echten Haus noch ungeprüft ist

Gebaut und gegen Googles dokumentiertes Schema getestet, aber noch nie von
Google selbst aufgerufen: die Verknüpfung in der Google-Home-App, ob die
Konsole die Felder so nennt wie oben, und was Gemini aus freien Sätzen
macht.
