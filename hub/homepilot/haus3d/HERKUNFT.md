# 3D-Haus: was hier liegt und woher es kommt

Punkt 782 der Werkbank. Dieser Ordner reist als Paketdaten mit dem Hub
(`hub/pyproject.toml`, `haus3d/**/*`) und wird unter `/haus3d/`
ausgeliefert. Er enthält zweierlei, und der Unterschied ist der Grund für
diese Datei:

| Was | Von wem | Darf man es ändern? |
| --- | --- | --- |
| `seite.html`, `bruecke.css`, `bruecke.js` | von uns | ja – das ist die Brücke zwischen der fremden Oberfläche und dem Hub |
| `buehne.js`, `wetter.js` (Punkt 785), `kamera.js` (Punkt 786), `bildschirm.js` (Punkt 787), `durchsage.js` (Punkt 788) und jede weitere `.js`-Datei neben `bruecke.js` (Punkt 784) | von uns | ja – die eigenen Erweiterungen des Hauses; `bruecke.js` lädt sie über die feste Liste `ERWEITERUNGEN`, der Hub liefert jede als Einzelroute aus (`EIGENE_SKRIPTE` in `api/routes/haus3d.py`). Nie in `neonplan/` |
| `neonplan/` | fremd: NeonPlan 3D, gebaut | **nein**, keine einzige Stelle – nur als Ganzes auffrischen (unten) |
| `pruefsummen.json` | schreibt `scripts/neonplan_holen.py` | nicht von Hand |
| `SYMBOLE-LIZENZ.txt` | fremd: Lizenztext zu den Symbolen in `bruecke.js` | nein |
| `DRITTE-LIZENZEN.txt` | fremd: Lizenztexte von three.js (MIT) und Lit (BSD-3-Clause), die im Bündel stecken | nein |

In `neonplan/` laufen drei Megabyte fremder Code auf der Herkunft der
Web-App, mit den Rechten des angemeldeten Benutzers. Dass man das
verantworten kann, hängt an zwei Dingen: Der Code ist der, der er zu sein
vorgibt (dafür die Prüfsummen), und er kommt nirgends hin als zum Hub
(dafür die Content-Security-Policy der Seite und die Brücke). Wer in
`neonplan/` «nur schnell» etwas anpasst, nimmt die erste Sicherung weg –
`hub/tests/test_haus3d_paket.py` wird dann rot, und das ist richtig so.
Was an der Oberfläche stört, wird in der Brücke gelöst, nicht im Bündel.

<!-- neonplan_holen: Anfang - diesen Abschnitt schreibt scripts/neonplan_holen.py -->

## NeonPlan 3D

- Quelle: https://github.com/mastershort/neonplan3d
- Commit: `7db20a0de9f544ca2373e4384919d3f1bbcd74af`
- Fassung: 4.1.2
- Lizenz: MIT - der Text liegt als `neonplan/LICENSE` bei und reist mit
- Zustand: **unverändert**. Byte für Byte die gebauten Dateien aus
  `custom_components/neonplan3d/frontend/` des Commits oben, ohne den Ordner `lang/`
- Umfang: 15 Dateien, 3327899 Bytes; die SHA-256 jeder Datei steht in
  `pruefsummen.json`, und `hub/tests/test_haus3d_paket.py` vergleicht damit

<!-- neonplan_holen: Ende -->

Die beiden Schriften in `neonplan/fonts/` (Bricolage Grotesque und Figtree)
gehören zur Oberfläche und stehen unter der SIL Open Font License; ihre
Lizenztexte liegen im selben Ordner daneben und reisen mit.

In den Bündeln stecken ausserdem zwei Bibliotheken, die NeonPlan beim Bauen
hineinpackt: three.js (r186, MIT) und Lit (3.3.3, BSD-3-Clause). Sein Bau
lässt deren Urheberrechtsvermerke weg (`legalComments: "none"`), beide
Lizenzen verlangen sie aber bei jeder Weitergabe. Die Texte liegen deshalb
als `DRITTE-LIZENZEN.txt` neben `neonplan/` - nicht darin, damit dort nichts
dazukommt und die Prüfsummen stimmen. Wörtlich aus der Datei `LICENSE` der npm-Pakete
(`npm pack three@0.186.1`, `npm pack lit@3.3.3`); `hub/tests/test_dritte_lizenzen.py`
sieht nach, dass die Fassungen im Text die im Bündel sind. Steckt nach einem
Auffrischen eine andere Fassung darin, die Texte aus den Paketen der neuen
Fassung holen.

## Auffrischen

```bash
# 1. Frisch klonen, in einen leeren Ordner ausserhalb dieses Repos. Ein
#    frischer Klon ist sauber und trägt keine fremde Git-Konfiguration.
git clone https://github.com/mastershort/neonplan3d /pfad/zum/klon

# 2. Holen. «-I» mit Absicht: Der Klon ist fremd, und Python lädt sonst Code
#    aus dem aktuellen Ordner. Das Skript führt nichts aus dem Klon aus und
#    ruft dort auch kein git auf.
python3 -I scripts/neonplan_holen.py /pfad/zum/klon

# 3. Prüfen.
cd hub && pytest tests/test_haus3d_paket.py -q
```

Das Skript räumt `neonplan/` leer, kopiert neu, schreibt
`pruefsummen.json` und den Abschnitt «NeonPlan 3D» oben; alles andere in
dieser Datei lässt es stehen. Ein zweiter Lauf mit demselben Klon ändert
nichts. Aus dem fremden Repository kommt **nur** der Ordner
`custom_components/neonplan3d/frontend/` (ohne `lang/`) und die `LICENSE`.
Insbesondere nie `preview/index.html`: Die Vorschau dort schaltet mit einem
erfundenen Pack alles Bezahlte frei – hier bleibt Bezahltes zu.

Ein Auffrischen ist eine Änderung an Code, der mit den Rechten des
Benutzers läuft. Der Diff der Bündel ist nicht lesbar (verkleinert); lesbar
ist der Quelltext im fremden Repository zwischen den beiden Commits – dort
nachsehen, was dazugekommen ist, bevor die neue Fassung ins Haus geht.

## Was mit einer neuen Fassung brechen kann

**Die drei Schlüssel im `localStorage`.** Die Oberfläche öffnet von sich
aus drei Fenster, die hier ins Leere führen. Die Brücke stellt sie ab, bevor
das Bündel lädt – über die Schlüssel, die die Oberfläche dafür selbst führt
(`STILLE_FENSTER` in `bruecke.js`), und nur wo noch nichts steht:

| Schlüssel | Wert | Fenster |
| --- | --- | --- |
| `neonplan3d.news.fun_gifts_winter_2026` | `never` | Geschenk-Fenster mit «Kostenloses Konto anlegen» – ohne Verbindung zum Shop ein totes Ende, und es fängt Tipps ab |
| `neonplan3d.mapStart` | `0` | «Mit der Karte starten» – endet ohne Koordinaten bei einem Hinweis auf Einstellungen von Home Assistant, die es hier nicht gibt |
| `neonplan3d.starAsk` | `0` | die Bitte um einen Stern auf GitHub |

Der erste trägt ein Datum und wechselt mit der nächsten Aktion des
Herstellers. Steht im neuen Bündel eine andere Kennung, geht das Fenster
wieder auf – der Test `test_die_drei_stillen_fenster_…` in
`hub/tests/test_haus3d_paket.py` sucht die Schlüssel deshalb im Bündel und
wird rot, bevor es jemand im Haus sieht. Dann: im fremden Quelltext
`frontend/src/panel.ts` (Geschenk), `components/editor.ts` (Karte) und
`star-ask.ts` nachlesen, wie die Schlüssel jetzt heissen, und
`STILLE_FENSTER` nachziehen.

**Die Form von `hass`.** Die Brücke gibt der Oberfläche, was sie in Fassung
4.1.2 liest (`states`, `entities`, `devices`, `areas`, `floors`, `config`,
`language`, `locale`, `user`, `connection.subscribeMessage`, `callWS`,
`callService`, `callApi`). Liest eine neue Fassung mehr, fällt das nicht im
Test auf, sondern erst am laufenden Bild – nach dem Auffrischen also einmal
öffnen, in den Editor gehen, speichern.

**Die eigenen Elemente.** `ha-menu-button` und `ha-icon` stellt in Home
Assistant das Frontend; hier stellt sie die Brücke. Benutzt eine neue
Fassung weitere `ha-…`-Elemente, bleiben die leer.

**Neues im `frontend/`-Ordner.** Das Original liefert den ganzen Ordner aus;
das Skript kopiert nur die Bündel (`neonplan3d*.js`), `fonts/` und `images/`,
und `lang/` lässt es mit Absicht draussen (`AUSGENOMMEN` im Skript). Bringt
eine neue Fassung etwas anderes mit - einen Ordner wie `models/`, eine
`.css`-Datei, einen Worker -, bricht der Lauf mit 1 ab und nennt die Namen,
bevor er das Paket anfasst. Sonst bliebe es still draussen, die Tests wären
grün, und im Haus gäbe es erst dort ein 404, wo die Oberfläche es lädt.
Dann nachlesen, wofür es dient: Gehört es zur Oberfläche, nimmt man es in
`ORDNER` auf (oder erweitert das Muster) - sonst trägt man es mit
Begründung in `AUSGENOMMEN` ein. Dasselbe gilt für einen Verweis (Symlink)
im Klon: Das Skript folgt keinem und bricht ab, statt Dateien von ausserhalb
des Klons ins Paket zu holen.

## Symbole in `bruecke.js` (Material Design Icons)

`<ha-icon icon="mdi:…">` zeichnet in Home Assistant das Frontend aus dem
ganzen Symbolsatz (über siebentausend). Hier gibt es eine feste Auswahl,
direkt in `bruecke.js` eingetragen (`SYMBOLE`, dazu `PFEIL_ZURUECK` und
`ERSATZ_SYMBOL`) – zur Laufzeit wird nichts nachgeladen, und von aussen
schon gar nicht. Was nicht in der Auswahl steht, bekommt einen schlichten
Ring; eine Markierung bleibt so nie leer.

- Quelle: Paket `@mdi/js`, Fassung 7.4.47
  (https://github.com/Templarian/MaterialDesign-JS), die Pfade unverändert
- Lizenz: Apache-2.0 («Pictogrammers Free License»); der Text aus dem Paket
  und der Text der Apache-Lizenz liegen als `SYMBOLE-LIZENZ.txt` bei
- Übernommen sind 73 Pfade, keine Markenzeichen: die 71 unten, dazu
  `arrow-left` (der Zurück-Pfeil) und `checkbox-blank-circle-outline` (der
  Ring)

```
lightbulb lightbulb-outline lightbulb-group lamp floor-lamp ceiling-light
led-strip-variant power-socket-eu power-socket-ch power-plug light-switch
flash window-shutter window-shutter-open blinds blinds-open roller-shade
curtains awning-outline garage garage-open gate door door-open
window-closed-variant window-open-variant thermometer water-percent
motion-sensor smoke-detector fire water television speaker music projector
gamepad-variant robot-vacuum fridge washing-machine dishwasher tumble-dryer
stove coffee-maker printer-3d lock lock-open cctv camera doorbell
shield-home sofa bed home shower toilet desk stairs fan radiator thermostat
air-conditioner weather-sunny solar-power car ev-station pool grill tree
star heart
```

Ein Symbol ergänzen: das Paket in einen Wegwerf-Ordner **ausserhalb** des
Repos holen (`npm install @mdi/js@7.4.47`), den Pfad aus `mdi.js` ablesen
(`mdiSofa` für `sofa`) und in `SYMBOLE` und in die Liste hier eintragen.
Das Paket selbst kommt nicht ins Repo – die Brücke hat keinen Bauschritt.
