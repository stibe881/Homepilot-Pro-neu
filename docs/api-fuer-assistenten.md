# HomePilot-Schnittstelle für einen KI-Assistenten

Diese Beschreibung ist für einen Assistenten (zum Beispiel Muse), der das Haus **lesen** und
**schalten** soll. Sie beschreibt die Schnittstelle des Hubs, wie sie im Code steht. Beispiel-Kennungen
und -Werte sind erfunden und nur zur Form da.

**Der Hub ist standardmässig nur im Heimnetz erreichbar.** Damit ein Dienst aus dem Internet ihn
erreicht, braucht es einen abgesicherten Zugang (zum Beispiel einen Tunnel mit Zugangsregel). Die
Adresse unten (`<adresse-des-hubs>`) trägt der Besitzer ein, sobald es ihn gibt.

## Anmelden

Jede Anfrage trägt den Token im Kopf:

```
Authorization: Bearer <token>
```

- **Kein Token in der Adresse.** Der Hub nähme `?token=…` zwar an, aber Adressen landen in Protokollen.
- Ein falscher Token gibt `401`. Zu viele Fehlversuche von derselben Adresse gibt `429` mit dem Kopf
  `Retry-After` (Sekunden). Wer einen gültigen Token hat, wird nie gebremst.
- Der Token gehört zu einem **Benutzer** des Hubs. Was dieser sieht und schalten darf, gilt auch hier.

## Rechte

Es gibt vier Rollen: Besitzer, Bewohner, Kind, Gast. Für einen Assistenten ist **«Gast»** richtig:

- Ein Gast sieht und schaltet nur, was ausdrücklich freigegeben ist. Ohne Freigabe sind das Licht,
  Schalter und Szenen; Kameras, Sensoren, Schlösser und Alarmanlage nicht.
- Ein Gast bekommt in `GET /api/scenes` nur Szenen, die ausschliesslich freigegebene Geräte anfassen.
- Ein Zugang kann ein Ablaufdatum haben. Löscht der Besitzer den Benutzer, ist der Token sofort tot.
- Schlösser und Alarmanlage nur freigeben, wenn das wirklich gewollt ist.

## Lesen

| Anfrage | Antwort |
| --- | --- |
| `GET /api/health` (ohne Anmeldung) | `{"ok": true, "entities": 123}` - der Hub läuft, so viele Geräte kennt er |
| `GET /api/me` | wer der Benutzer ist, seine Rolle und `capabilities` |
| `GET /api/entities` | Liste aller **sichtbaren** Geräte |
| `GET /api/entities/{id}` | ein Gerät, sonst `404` (auch wenn es existiert, aber nicht sichtbar ist) |
| `GET /api/scenes` | Liste der Szenen |

### Ein Gerät

```json
{
  "id": "hue.flur_decke",
  "kind": "light",
  "name": "Flur Decke",
  "integration": "hue",
  "state": {"state": "on", "brightness": 80},
  "commands": ["turn_on", "turn_off", "set_brightness"],
  "available": true,
  "room": "Flur",
  "last_change": 1767000000.0
}
```

- `kind` ist die Art (`light`, `switch`, `media_player`, `cover`, `lock`, `climate` …).
- `state` hängt von der Art ab. `state.state` ist meist `on`/`off` (bei Wiedergabe `playing`/`paused`,
  bei Storen `open`/`closed`). Helligkeit und Stellung sind Zahlen von 0 bis 100.
- **`commands` nennt, was dieses Gerät kann.** Andere Befehle lehnt der Hub ab.
- `available: false` heisst: das Gerät antwortet gerade nicht. Dann nicht schalten.
- Es stehen weitere Felder in der Antwort (`rooms`, `group`, `battery_type` …); sie sind für
  Steuerung unwichtig.

### Eine Szene

```json
{
  "id": "app_kino", "name": "Kino", "active": true, "revertable": true,
  "entity_ids": ["hue.decke", "androidtv.beamer"]
}
```

- `active`: Die Szene gilt gerade. `revertable`: Ein zweiter Druck nimmt sie zurück.

## Schalten

### Ein Gerät

```
POST /api/entities/{id}/command
Content-Type: application/json

{"command": "set_brightness", "data": {"brightness": 40}}
```

Antwort bei Erfolg: `{"ok": true, "entity": { …das Gerät mit neuem Zustand… }}`.

Gebräuchliche Befehle (gelten nur, wenn sie in `commands` des Geräts stehen):

| Befehl | `data` |
| --- | --- |
| `turn_on`, `turn_off` | - |
| `set_brightness` | `{"brightness": 0-100}` |
| `set_position` | `{"position": 0-100}` (Storen) |
| `open`, `close` | - |
| `play`, `pause` | - |
| `set_volume` | `{"volume": 0-100}` |

Alle anderen (Schloss, Alarmanlage, Heizung …) stehen jeweils in `commands`. Der Hub kann zusätzlich
eine **PIN der Alarmanlage** verlangen; ohne sie lehnt er ab.

### Eine Szene

- `POST /api/scenes/{id}/toggle` - **empfohlen:** Der Hub entscheidet, ob er auslöst oder zurücknimmt.
- `POST /api/scenes/{id}/activate` - löst immer aus.
- `POST /api/scenes/{id}/revert` - nimmt nur zurück.

Die Antwort hat die Form `{"scene": { …die Szene… }, "failed": [ … ]}`. `failed` nennt die Schritte,
die nicht geklappt haben; ist die Liste leer, hat alles geklappt. Nahm der Druck die Szene zurück,
steht zusätzlich `"reverted": true` da; läuft sie gerade schon, steht `"busy": true` da (dann ist
nichts passiert, kurz warten). Eine Szene, die nicht freigegeben ist, gibt `403`.

## Fehler

| Status | Bedeutung |
| --- | --- |
| `400` | falsche Anfrage oder unbekannter Befehl; `detail` nennt den Grund |
| `401` | Token ungültig |
| `403` | verboten (Rolle, nicht freigegeben, Zugang gerade nicht gültig); `detail` nennt den Grund |
| `404` | Gerät oder Szene unbekannt **oder nicht sichtbar** |
| `429` | zu viele Fehlversuche, `Retry-After` abwarten |

`detail` ist ein deutscher Satz oder ein kleines Objekt; dem Benutzer zeigen, nicht raten.

## Regeln für den Assistenten

1. **Erst lesen.** Zuerst `GET /api/entities`, das Gerät finden und seine `commands` und seinen
   `state` ansehen. Nie eine Kennung erraten.
2. **Eine Anfrage, ein Befehl.** Keine Schleifen, kein Dauerabfragen. Für den Zustand reicht ein
   `GET` nach dem Befehl (die Antwort des Befehls enthält ihn schon).
3. **Bei Zweifel fragen**, besonders bei Schlössern, Alarmanlage, Heizung und «alles aus».
4. **`available` prüfen** und dem Benutzer sagen, wenn ein Gerät nicht antwortet.
5. **Den Token nie ausgeben**, weder im Chat noch in Antworten oder Protokollen.
6. Der Hub schreibt jeden Befehl mit dem Namen des Benutzers ins Zugriffsprotokoll.

## Live-Zustand (nicht nötig zum Anfang)

Der Hub meldet Änderungen auch über einen WebSocket unter `/ws` (Token im Kopf `Authorization`). Für
einen Assistenten, der nur auf Zuruf handelt, genügt `GET`.
