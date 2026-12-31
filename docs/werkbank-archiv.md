# Die Werkbank – Archiv

Was erledigt ist, mit der Begründung, aus der es entstand. Die Liste
dessen, was **offen** ist, steht nebenan in `werkbank.md`; diese Datei
ist ihr Gedächtnis.

Getrennt wurden die beiden, weil eine Datei nicht beides kann (Punkt
505): Auf viertausend Zeilen, in denen neunzig Prozent erledigt sind,
lässt sich «was ist offen?» nicht in dreissig Sekunden beantworten.
Zwanzig Minuten hat es gedauert, und danach war man sich immer noch
nicht sicher.

**Die Nummern bleiben, wo sie sind.** Kommentare im Code verweisen mit
«Punkt NNN der Werkbank» auf genau diese Nummern - deshalb wird **nie
umnummeriert**, auch nicht bei erledigten, gestrichenen oder nie
gebauten Punkten. Wer einen Punkt sucht, sucht ihn in beiden Dateien:

    grep -n "^### 155\.\|^\*\*155\." docs/werkbank*.md

Die Begründungen («warum») bleiben absichtlich stehen. Sie beschreiben
den Fehlerfall, gegen den der Code heute geschützt ist, und sind damit
die Vorgeschichte zu den «warum»-Kommentaren im Code. Genau deshalb
werden sie archiviert und nicht gelöscht.

| Punkte | Entstanden als | Blick |
| --- | --- | --- |
| 1–100 | Werkbank (erste Durchsicht des ganzen Repos) | Technik, Betrieb, Auslieferung |
| 101–135 | Durchsicht (Abläufe, Szenen, Räume, Widgets, Rezepte) | Funktionslücken |
| 136–164 | Küche & Abläufe | Rezeptbuch und Ablauf-Editor |
| 165–221 | Familie & Haushalt | Familienlisten, Kontakte, Ortung |
| 224–243 | Zweite Durchsicht | Wärme, Strom, Betrieb, und die Fehler einer Woche |
| 244–267 | Auf Zuruf (September 2026) | Benutzer und Zugang, Bedienung, Abläufe, Sicherheit |
| 268–420 | Achtundachtzig Vorschläge (September 2026) | App, Bedienung, Gestaltung, Gutscheine, Abläufe, Push, Alarm, Haus |
| 421–505 | Fünfundachtzig Vorschläge (September 2026) | dieselben acht Bereiche, eine Runde später |
| 506–509 | Auf einem anderen Zweig, derselbe Abend | Klingeltöne, Räume-Seite, Kontoeinstellungen |
| 510–533 | Zweite Vorschlagsrunde des anderen Zweigs | Abläufe, Push, Alarm, Gutscheine, Gestaltung |
| 659–739 | Einundachtzig Vorschläge (September 2026) | App allgemein, User Experience, Gestaltung, Gutscheine, Abläufe, Push, Alarm, Selbst gewählt |

Die Häkchen tragen die Commit-Kürzel von den Werkbank-Seiten; ganz alte
können hinter der flachen Klon-Grenze liegen.

# Teil I: Werkbank (1–100)

## Damit sich der heutige Abend nicht wiederholt (1–3)

### 1. Eine CLAUDE.md, die die Spielregeln festhält ✓ erledigt (6d3e4fb)

*tut weh · Aufwand: klein · Repo*

Heute haben zwei Sitzungen unabhängig dieselben drei Dinge gebaut — Nachlauf, Fernseher-Filter, Bewegungslicht-Vorlage — und das Zusammenführen kostete mehr als jede einzelne Änderung. Eine Datei im Wurzelverzeichnis mit Branch-Regel, Testbefehlen und Sprachkonventionen hätte das verhindert. Es gibt sie nicht.

Stellen: `CLAUDE.md`, `fehlt`

### 2. Der Deploy-Branch ist im Skript festgenagelt ✓ erledigt (6d3e4fb)

*tut weh · Aufwand: klein · Auslieferung*

Der Update-Knopf holt einen Branchnamen, der im Skript steht. Läuft die Arbeit anderswo, baut er beharrlich den falschen Stand — und von aussen sieht das aus, als käme die Änderung nicht an. Genau das ist heute vier Commits lang passiert. Besser auf einen festen Zweig zeigen und Ausnahmen über `HOMEPILOT_BRANCH` setzen.

Stellen: `deploy/rebuild-hub.sh:65`

### 3. Kein Bauknecht, der bei jedem Push nachschaut ✓ erledigt (6d3e4fb)

*tut weh · Aufwand: mittel · Repo*

Es gibt kein `.github/workflows`. `pytest`, `tsc --noEmit` und ein `expo export` bei jedem Push würden Fehler finden, solange sie noch billig sind. Heute merkt man einen erst, wenn abends das Licht nicht angeht.

Stellen: `.github/workflows/`, `fehlt`


## Was behauptet wird, aber niemand prüft (4–7)

### 4. 47 Funktionen versprechen „rein, testbar" — keine wird getestet ✓ erledigt (9fa310c)

*tut weh · Aufwand: mittel · App*

Quer durch die App tragen exportierte Funktionen diesen Kommentar: die Gang-Sortierung, die Vorschlagsliste, die Player-Auswahl, die Batterie-Übersicht. Sie sind eigens dafür herausgelöst worden. Nur gibt es in `app/` gar keinen Test-Runner, also läuft keine einzige. Das ist die grösste Lücke im ganzen Vorhaben — und die am billigsten zu schliessende, weil die Arbeit schon getan ist.

Stellen: `app/package.json`, `kein jest/vitest`, `47× „rein, testbar"`

### 5. `presence_sim` ist die einzige Integration ohne Test ✓ erledigt (5444ed1)

*Feinschliff · Aufwand: klein · Hub*

30 von 31 Integrationen werden in `hub/tests/` erwähnt. Diese eine nicht — und sie tut ausgerechnet so, als wäre jemand zuhause. Ein Fehler darin fällt niemandem auf, weil das ihr Zweck ist.

Stellen: `hub/homepilot/integrations/presence_sim.py`

### 6. Die Sicherung wird geschrieben, aber nie zurückgeholt ✓ erledigt (5999ab3)

*lohnt sich · Aufwand: klein · Betrieb*

Die Tagessicherung wandert zu Supabase. Ob sich daraus wirklich ein Haushalt wiederherstellen lässt — Benutzer, Abläufe, Szenen, Zähler —, hat noch nie jemand ausprobiert. Eine Sicherung, die nie zurückgespielt wurde, ist eine Vermutung. Einmal im Jahr auf einem leeren Hub durchspielen.

Stellen: `hub/homepilot/core/offsite.py`

### 7. Kein `HEALTHCHECK` im Abbild ✓ erledigt (6d3e4fb)

*lohnt sich · Aufwand: klein · Betrieb*

Docker weiss nicht, ob der Hub noch antwortet — nur, ob der Prozess noch läuft. Ein hängender Hub sieht für den Neustart-Mechanismus gesund aus. Drei Zeilen im Dockerfile gegen `/api/system`.

Stellen: `hub/Dockerfile`


## Das iPad (8–11)

### 8. Der rechte Rand schneidet ab ✓ erledigt (bc4b476)

*tut weh · Aufwand: mittel · App*

Auf deinem Screenshot laufen die Szenen-Zeile, „Alarmanlage" und „Geschirrspüler" aus dem Bild. Kein Sprungmarken-Effekt, sondern echtes Überlaufen: Der Inhalt ist breiter als das Fenster. Untersucht ist es noch nicht — ich habe auf deinen Wunsch die Finger davon gelassen.

Stellen: `DashboardScreen.tsx`, `styles.frame / .split / .main`

### 9. Die Sprungmarken kennen kein iPad ✓ erledigt (bc4b476)

*lohnt sich · Aufwand: klein · App*

760 und 1000 Punkte. Ein iPad im Hochformat misst 768–834 und bekommt damit die Navigationsleiste, aber nie die rechte Spalte; ein iPad mini mit 744 bekommt beides nicht und sieht aus wie ein grosses Telefon. Die Zahlen stammen aus der Browser-Welt, nicht aus deiner Wohnung.

Stellen: `app/src/theme.tsx:98`

### 10. Geteilte Ansicht ist nie geprüft worden ✓ erledigt (bc4b476)

*Feinschliff · Aufwand: klein · App*

Ein iPad in Split View oder Slide Over ist 320–500 Punkte breit. Dort greift die Handy-Darstellung — was richtig ist, aber niemand hat je nachgesehen, ob sie dort auch wirklich hält.

Stellen: `manuelle Prüfung`

### 11. Kein `KeyboardAvoidingView` in der ganzen App ✓ erledigt (2cddf53) · nachgebessert in 265

*lohnt sich · Aufwand: klein · App*

Kein einziges Vorkommen. Auf dem Telefon schiebt sich die Tastatur über Eingabefelder in Fenstern — auch über das Feld der Einkaufsliste, das ich gerade eingebaut habe. Auf dem iPad fällt es kaum auf, auf dem iPhone sofort.

Erledigt wurde damals genau ein Fenster: das der Einkaufsliste, an dem
es auffiel. «In der ganzen App» stand im Titel und blieb offen — zwölf
weitere Fenster kamen seither dazu, jedes mit demselben Fehler. Siehe
Punkt 265; dort steht auch der Test, der das Zählen künftig übernimmt.

Stellen: `app/src/**`, `0 Treffer`


## Auslieferung (12–15)

### 12. Die App-Version steht seit jeher auf 0.1.0 ✓ erledigt (5999ab3)

*tut weh · Aufwand: klein · Auslieferung*

Weil `runtimeVersion` an der Version hängt, passt formal jede je veröffentlichte Fassung auf jeden neuen Build. Eine alte nachgeladene Version kann damit einen frischen TestFlight-Build überschreiben — und das sieht aus, als wäre der Bau schuld. Die Version bei jeder Auslieferung hochzählen.

Stellen: `app/app.json`, `version · runtimeVersion.policy`

### 13. Den OTA-Kanal einmal ausmisten ✓ erledigt (5999ab3)

*lohnt sich · Aufwand: klein · Auslieferung*

Was auf `production` älter ist als der laufende Build, kann nur noch Schaden anrichten. `eas update:list --branch production` zeigt, was dort liegt. Die neue Zeile unter System sagt dir, ob deine App gerade eine solche Fassung ausführt.

Stellen: `eas update:list`

### 14. 731 Zeilen Shell tragen die ganze Auslieferung ✓ erledigt (5999ab3)

*lohnt sich · Aufwand: gross · Auslieferung*

Docker-Bau, Web-Fassung, EAS, Portainer, Selbst-Auffrischung des eigenen Skripts — alles in einer Datei, die niemand testen kann und bei der ein Tippfehler die Auslieferung stilllegt. In Schritte zerlegen, die sich einzeln aufrufen und einzeln prüfen lassen.

Stellen: `deploy/rebuild-hub.sh`, `731 Zeilen`

### 15. Zwei Compose-Dateien, die zueinander passen müssen ✓ erledigt (5999ab3)

*Feinschliff · Aufwand: klein · Betrieb*

176 und 206 Zeilen, dieselben Dienste, dieselben Variablen. Wer eine ändert und die andere vergisst, merkt es erst bei der nächsten Einrichtung. Ein gemeinsamer Kern plus eine kleine Portainer-Ergänzung wäre eine Datei weniger zum Vergessen.

Stellen: `docker-compose.yml`, `docker-compose.portainer.yml`


## Der Hub innen (16–20)

### 16. `server.py` ist auf 3533 Zeilen gewachsen ✓ erledigt (08f74ad)

*lohnt sich · Aufwand: gross · Hub*

Geräte, Familie, Abläufe, Benutzer, System, Kameras, Energie — alles in einer Funktion `create_app`. Jede neue Route macht sie länger, und beim Zusammenführen von zwei Zweigen trifft man sich zwangsläufig darin. Ein `APIRouter` je Bereich wäre dieselbe Anwendung in acht lesbaren Dateien.

Stellen: `hub/homepilot/api/server.py`

### 17. 131 mal `except Exception` ✓ erledigt (9421c2d)

*lohnt sich · Aufwand: mittel · Hub*

Viele davon sind richtig — eine Integration darf den Hub nicht mitreissen. Andere verschlucken vermutlich echte Fehler, und niemand erfährt davon. Einmal durchgehen und dort, wo eine konkrete Ausnahme gemeint ist, sie auch hinschreiben.

Stellen: `hub/homepilot/**`, `131 Treffer`

### 18. Familienlisten über den WebSocket statt im Minutentakt ✓ erledigt (5b44cd9)

*lohnt sich · Aufwand: mittel · Hub + App*

Der WebSocket trägt nur Geräte-Ereignisse. Einkaufsliste, Aufgaben und Läden werden jede Minute neu abgefragt. Trägt Livia etwas ein, steht es bis zu sechzig Sekunden später bei dir — und dazwischen läuft die Abfrage auch dann, wenn sich nichts ändert.

Stellen: `api/server.py`, `DashboardScreen.tsx:257`

### 19. Jede Änderung schreibt die ganze Haushaltsdatei neu ✓ erledigt (5b44cd9)

*Feinschliff · Aufwand: mittel · Hub*

Ein einzelner Einkaufsartikel löst ein vollständiges `json.dump` samt `fsync` aus — sauber gegen Stromausfall, aber es wächst mit allem, was der Haushalt je gesammelt hat. Auf einem Raspberry Pi mit SD-Karte ist das irgendwann spürbar, und die Karte dankt es auch nicht.

Stellen: `hub/homepilot/core/persistence.py:116`

### 20. Ein Totmannschalter für den Hub selbst ✓ erledigt (5999ab3)

*lohnt sich · Aufwand: mittel · Betrieb*

Der Wächter überwacht die Integrationen — aber wenn der Hub steht, meldet das niemand, denn der Melder ist mit weg. Ein Dienst ausserhalb des Hauses, der ein regelmässiges Lebenszeichen erwartet und dich anschreibt, wenn es ausbleibt.

Stellen: `hub/homepilot/core/watchdog.py`


## Die App innen (21–24)

### 21. Zwei Bildschirme mit je über 3500 Zeilen ✓ erledigt (a74a798)

*lohnt sich · Aufwand: gross · App*

`AutomationsScreen` hat 3970, `FamilyScreen` 3513. In beiden stecken mehrere eigenständige Ansichten samt Editoren und Vorlagen. Beim Merge heute hat Git in genau dieser Datei stillschweigend jede `mode`-Zeile verdoppelt — in einer kleineren Datei wäre es aufgefallen.

Stellen: `AutomationsScreen.tsx`, `FamilyScreen.tsx`

### 22. 46 leere `catch`-Blöcke ✓ erledigt (0d9dbbe)

*tut weh · Aufwand: mittel · App*

Schlägt ein Aufruf fehl, passiert nichts — die App zeigt weiter den alten Stand, und man hält ihn für den aktuellen. Genau diese Sorte Fehler hat heute die Einkaufsliste leer aussehen lassen, obwohl der Server „Methode nicht erlaubt" sagte. Ein stiller Fehlschlag sieht aus wie ein leerer Einkaufszettel.

Stellen: `app/src/**`, `46 Treffer`

### 23. 90 handgebaute `fetch`-Aufrufe ✓ erledigt (0d9dbbe)

*lohnt sich · Aufwand: mittel · App*

Jeder setzt seinen Authorization-Header selbst zusammen, jeder behandelt Fehler anders, keiner hat ein Zeitlimit. Ein Client an einer Stelle — mit Zeitlimit, einheitlicher Fehlerbehandlung und einer Wiederholung — nimmt 89 Gelegenheiten weg, es unterschiedlich zu machen. Das ist auch die Voraussetzung für Nummer 22.

Stellen: `app/src/**`, `90× fetch(`${settings.url}…`)`

### 24. Zwölf Zeitgeber laufen neben dem WebSocket ✓ erledigt (0d9dbbe)

*Feinschliff · Aufwand: mittel · App*

Uhrzeit, Einkaufsliste, Türpässe, Alarm, Kacheln — jeder mit eigenem `setInterval`. Auf einem Wandpanel läuft das rund um die Uhr und hält den Bildschirm beschäftigt. Ein gemeinsamer Takt und Pausieren im Hintergrund wären genug.

Stellen: `12× setInterval`


## Bedienung im Alltag (25–30)

### 25. Über zwölf Komponenten ohne ein einziges Vorlesezeichen ✓ erledigt (75b997f)

*lohnt sich · Aufwand: mittel · App*

Kameraansicht, Türliste, Klimaübersicht, Storenbild und weitere haben kein `accessibilityLabel`. VoiceOver liest dort Symbolnamen vor. Für ein Wandpanel egal, für jemanden, der die App mit Sprachausgabe bedient, unbrauchbar.

Stellen: `components/CameraLive.tsx`, `OpenDoors`, `ClimateOverview`, `u. a.`

### 26. Schweizerdeutsch ist 36 mal fest verdrahtet ✓ erledigt (0d9dbbe)

*Feinschliff · Aufwand: gross · App*

`de-CH` steht als Zeichenkette im Code, alle Texte ebenso. Ein Gast, dessen Telefon auf Französisch steht, bekommt trotzdem Deutsch — und ein Datum im Schweizer Format. Lohnt sich erst, wenn wirklich jemand anderes die App benutzt; dann aber als Ganzes.

Stellen: `36× "de-CH"`

### 27. Einkaufsliste: Mengen und Wegnehmen fehlen ✓ erledigt (db6d53f)

*lohnt sich · Aufwand: klein · App*

Eintragen und abhaken geht seit heute. „2× Milch" muss man ausschreiben, und ein versehentlich Eingetragenes bekommt man im Fenster nicht mehr weg — dafür muss man weiterhin unter Familie. Ein Wisch nach links wäre die naheliegende Antwort.

Stellen: `components/TopStrip.tsx`

### 28. Rückgängig nach dem Abhaken ✓ erledigt (db6d53f)

*lohnt sich · Aufwand: klein · App*

Im Laden tippt man daneben, und der Posten ist weg. Rückgängig zu machen ist er nur unter Familie — also genau dann nicht, wenn man vor dem Regal steht. Eine kurze Meldung mit „doch nicht" nach dem Abhaken kostet wenig und rettet den Einkauf.

Stellen: `components/Toast.tsx`, `DashboardScreen.tsx`

### 29. Befehle puffern, solange der Hub weg ist ✓ erledigt (37f95dc)

*lohnt sich · Aufwand: mittel · App*

Die App zeigt bei Verbindungsverlust den letzten bekannten Stand — richtig so. Tippt man dann aber auf einen Schalter, läuft der Befehl ins Leere, und nichts sagt es. Eine kleine Warteschlange mit sichtbarem „wird gesendet, sobald wieder da" wäre ehrlicher als ein Knopf, der nichts tut.

Stellen: `hooks/useHub.ts`, `DashboardScreen.tsx`

### 30. Homematic: den Sendespeicher sichtbar machen ✓ erledigt (c1055c0)

*Feinschliff · Aufwand: klein · Hub*

Der Duty Cycle taucht heute nur in einer Fehlermeldung auf — also erst, wenn schon nichts mehr schaltet. Die CCU meldet ihn laufend; als Messwert neben den anderen sähe man das Volllaufen kommen, statt vor einer stummen Funkstrecke zu stehen.

Stellen: `integrations/homematic.py:262`


## Geheimnisse und Zugriff (31–35)

### 31. `homepilot-data.json` liegt im Repository ✓ erledigt (6d3e4fb)

*tut weh · Aufwand: klein · Sicherheit*

Und es ist genau der Pfad, den der Hub standardmässig beschreibt (`core/config.py:282`). Im Betrieb stehen dort `users` samt Tokens, `sessions`, `push_devices`, `audit` und `emails`. Im Repository ist die Datei heute leer — ein `git add -A` auf dem Hub-Rechner schiebt den echten Inhalt hinein. In die `.gitignore` damit, und die leere Fassung als `homepilot-data.example.json` danebenlegen.

Stellen: `hub/homepilot-data.json`, `ist eingecheckt`

### 32. Die Token-Dateien der Integrationen sind ebenfalls nicht ausgenommen ✓ erledigt (6d3e4fb)

*tut weh · Aufwand: klein · Sicherheit*

Ring, der Google-Kalender, Overkiz und Roborock legen ihre Anmeldung je als eigene Datei neben die Haushaltsdatei. Die `.gitignore` kennt nur `config.yaml`, `secrets.env` und `matter/` — die Token-Dateien nicht.

Stellen: `ring-token.json`, `google-token.json`, `.gitignore`

### 33. Zwei Regeln für dieselbe Art Geheimnis ✓ erledigt (9421c2d)

*lohnt sich · Aufwand: mittel · Sicherheit*

Sitzungsschlüssel werden gehasht abgelegt (`sessions.py:35`), Benutzer-Tokens im Klartext gehalten und verglichen (`users.py:253`). Der Vergleich ist immerhin zeitkonstant — aber wer die Datei liest, hat alle Tokens.

Stellen: `core/sessions.py:35`, `core/users.py:253`

### 34. CORS lässt Methoden und Kopfzeilen offen ✓ erledigt (6d3e4fb)

*lohnt sich · Aufwand: klein · Sicherheit*

Die erlaubte Herkunft steht in der Konfiguration, `allow_methods` und `allow_headers` stehen auf `*`. Solange der Hub nur im WLAN steht, ist das egal; sobald er von aussen erreichbar ist, ist es unnötig weit.

Stellen: `api/server.py:449`

### 35. Kein beschriebener Weg, ein Token zu wechseln ✓ erledigt (6d3e4fb)

*Feinschliff · Aufwand: klein · Sicherheit*

Geht ein Telefon verloren, will man dessen Zugang sperren, ohne die Familie auszusperren. Benutzer haben ein `expires`-Feld — wie man es benutzt, steht nirgends.

Stellen: `core/users.py:152`, `docs/`


## Werkzeuge, die fehlen (36–41)

### 36. Kein Linter im Hub ✓ erledigt (6d3e4fb)

*lohnt sich · Aufwand: klein · Repo*

`pyproject.toml` kennt nur pytest. Ruff findet unbenutzte Importe, tote Zweige und Stilbrüche in Sekunden — bei 20 000 Zeilen Python lohnt sich das ab dem ersten Lauf.

Stellen: `hub/pyproject.toml`

### 37. Keine Typprüfung im Hub ✓ erledigt (6d3e4fb)

*lohnt sich · Aufwand: mittel · Repo*

Kein mypy. Die Zustandswörterbücher der Entitäten sind `dict[str, Any]` — genau dort, wo ein Tippfehler im Schlüsselnamen still danebengreift, schaut niemand hin.

Stellen: `hub/pyproject.toml`

### 38. Kein ESLint in der App ✓ erledigt (6d3e4fb)

*lohnt sich · Aufwand: klein · Repo*

`tsc` prüft Typen, aber nicht fehlende Hook-Abhängigkeiten. In einer App mit dutzenden `useEffect` und `useCallback` ist genau das die häufigste Fehlerquelle — und `eslint-plugin-react-hooks` findet sie automatisch.

Stellen: `app/package.json`

### 39. Kein Prettier ✓ erledigt (6d3e4fb)

*Feinschliff · Aufwand: klein · Repo*

Die Formatierung ist heute erstaunlich einheitlich — weil eine Person sie hält. Sobald zwei Sitzungen parallel schreiben, wie heute Abend, wird daraus Diff-Rauschen.

Stellen: `app/package.json`

### 40. Niemand misst, was die Tests berühren ✓ erledigt (6d3e4fb)

*lohnt sich · Aufwand: klein · Repo*

619 Tests klingen nach viel. Welche Zeilen sie nie ausführen, weiss keiner — `pytest-cov` beantwortet das in einem Lauf und zeigt, wo die 619 in Wahrheit dünn sind.

Stellen: `hub/pyproject.toml`

### 41. 190 mal `: any` ✓ erledigt (296acdc)

*lohnt sich · Aufwand: gross · App*

Der Zustand jeder Entität ist `Record<string, any>`, und von dort breitet sich das aus. Typen je Geräteart — was hat ein Licht, was ein Melder — würden die Hälfte der Zugriffe prüfbar machen.

Stellen: `app/src/**`, `190 Treffer`


## Im Hub zu gross geworden (42–47)

### 42. `alarm.py`: 820 Zeilen, und die einzige sicherheitsrelevante ✓ erledigt (9421c2d)

*lohnt sich · Aufwand: gross · Hub*

Die zweitgrösste Integration nach Homematic — und die eine, bei der ein Fehler nicht bloss ärgert. Scharfschalten, Verzögerungen, Ausnahmen, Melder: das sind vier Themen in einer Datei.

Stellen: `integrations/alarm.py`

### 43. `tuya.py` ist mit 858 Zeilen frisch dazugekommen ✓ erledigt (9421c2d)

*lohnt sich · Aufwand: mittel · Hub*

Der grösste Neuzugang im Repository, und noch kaum eingelaufen. Jetzt hineinzuschauen kostet weniger als in einem halben Jahr, wenn drei Geräte daran hängen.

Stellen: `integrations/tuya.py`, `hub/tests/test_tuya.py`

### 44. Fünf Integrationen über 500 Zeilen machen dasselbe dreifach ✓ erledigt (9421c2d)

*lohnt sich · Aufwand: gross · Hub*

Roborock, Matter, Spotify, Ring und Google Cast bauen jede für sich Verbinden, Wiederverbinden, Zustand-Abbilden und Fehlerbehandlung. Ein gemeinsamer Unterbau nähme in allen fünf denselben Teil weg.

Stellen: `integrations/roborock.py`, `matter.py`, `spotify.py`, `ring.py`, `google_cast.py`

### 45. Der Wächter ist selbst das komplexeste Stück im Kern ✓ erledigt (9421c2d)

*Feinschliff · Aufwand: mittel · Hub*

640 Zeilen für die Überwachung. Fällt er aus, fällt die Ausfallmeldung mit aus — und niemand merkt es. Ein knapper Kern plus Regeln daneben wäre nachvollziehbarer.

Stellen: `core/watchdog.py`

### 46. Die Startreihenfolge steht nirgends ✓ erledigt (37f95dc)

*Feinschliff · Aufwand: klein · Hub*

`hub.py` lädt, verdrahtet und startet alles in einer bestimmten Reihenfolge — welche und warum, muss man aus 465 Zeilen erschliessen. Zwanzig Zeilen Kommentar oben sparen jedem Späteren eine Stunde.

Stellen: `core/hub.py`

### 47. Kein Zeitlimit für den Start einer Integration ✓ erledigt (2cddf53)

*lohnt sich · Aufwand: klein · Hub*

HTTP-Aufrufe haben eines (20 Sekunden, `integration.py:82`), `setup()` selbst nicht. Hängt eine Integration beim Verbinden, wartet der ganze Hub auf sie.

Stellen: `core/integration.py:82`


## Integrationen (48–57)

### 48. Acht verschiedene Abfrage-Intervalle, jedes einzeln im Code ✓ erledigt (37f95dc)

*Feinschliff · Aufwand: klein · Hub*

300, 300, 300, 30, 900, 60, 300, 60 Sekunden — je Integration hart hineingeschrieben. Eine gemeinsame Vorgabe und eine Stelle, an der man sie alle sieht, macht aus acht Entscheidungen eine.

Stellen: `integrations/*.py`, `scan_interval`

### 49. MQTT ohne erkennbare Verschlüsselung ✓ erledigt (c1055c0)

*lohnt sich · Aufwand: klein · Hub*

Benutzername und Passwort werden gesetzt, eine TLS-Option ist nicht zu sehen. Im eigenen WLAN vertretbar — aber dann sollte es dort auch so stehen.

Stellen: `integrations/mqtt.py:126`

### 50. Homematic: 1027 Zeilen, davon ein gutes Drittel Kanal-Logik ✓ erledigt (9421c2d)

*lohnt sich · Aufwand: mittel · Hub*

Schaltkanal finden, Messkanal zuordnen, Wartungskanal lesen, Kanalliste gruppieren — das ist ein eigenes Thema neben der XML-RPC-Anbindung und liesse sich als reines, testbares Modul herauslösen.

Stellen: `integrations/homematic.py`

### 51. Jede Integration entscheidet selbst, wann ein Gerät „weg" ist ✓ erledigt (37f95dc)

*Feinschliff · Aufwand: mittel · Hub*

`available` wird an dreissig Stellen unterschiedlich gesetzt. Was die App als „nicht erreichbar" zeigt, heisst je nach Gerät etwas anderes.

Stellen: `core/entity.py`, `integrations/*.py`

### 52. Vier eigene Token-Dateien für dieselbe Aufgabe ✓ erledigt (9421c2d)

*Feinschliff · Aufwand: mittel · Hub*

Ring, Google-Kalender, Overkiz und Roborock legen jede ihr eigenes Format neben die Haushaltsdatei. Ein gemeinsamer kleiner Tresor wäre eine Datei, ein Format und eine Stelle fürs Backup.

Stellen: `integrations/ring.py:18`, `google_calendar.py:295`, `overkiz.py:396`

### 53. Ist die Matter-Fabrik in der Sicherung? ✓ erledigt (5999ab3)

*lohnt sich · Aufwand: klein · Betrieb*

`hub/matter/` trägt Schlüssel und Zertifikate aller gekoppelten Geräte und steht zu Recht in der `.gitignore`. Geht sie verloren, muss jedes Matter-Gerät neu gekoppelt werden — nachsehen, ob die Off-Site-Sicherung sie mitnimmt.

Stellen: `.gitignore`, `core/offsite.py`

### 54. Eine Integration einzeln neu laden ✓ erledigt (5b44cd9)

*Feinschliff · Aufwand: mittel · Hub*

Nach einer Änderung an der `config.yaml` gibt es den Weg über die App — ob eine einzelne Integration ohne Neustart des ganzen Hubs neu anlaufen kann, wäre zu prüfen. Beim Einrichten eines neuen Geräts ist das der Unterschied zwischen zwei Sekunden und zwei Minuten.

Stellen: `core/hub.py`, `api/server.py`

### 55. Sieben Integrationen ohne eigene Seite ✓ erledigt (10227b9)

*Feinschliff · Aufwand: klein · Doku*

`demo`, `google_calendar`, `hue_sync`, `shading`, `spotify_webplayer`, `twinkly` und `vzug` stehen nur in der `config.example.yaml`. Bei `shading` mit 307 Zeilen Beschattungslogik ist das zu wenig.

Stellen: `docs/`, `hub/docs/`

### 56. Durchsagen brauchen Internet ✓ erledigt (5b44cd9)

*Feinschliff · Aufwand: mittel · Hub*

Die Sprachausgabe läuft über gTTS. Fällt die Leitung aus, fällt genau dann auch die Durchsage aus, wenn man sie am ehesten bräuchte. Ein lokaler Rückfall (vorgefertigte Ansagen, piper) wäre ein kleines Netz.

Stellen: `core/say.py`, `pyproject.toml: speech`

### 57. Ein störrisches Testgerät neben der Demo-Integration ✓ erledigt (5b44cd9)

*Feinschliff · Aufwand: mittel · Tests*

Fast alle Tests laufen gegen `demo` — ein Gerät, das immer sofort und richtig antwortet. Ein zweites, das langsam ist, zwischendurch ausfällt und Unsinn zurückgibt, fände eine ganz andere Klasse von Fehlern.

Stellen: `integrations/demo.py`, `hub/tests/conftest.py`


## Die App: Struktur und Typen (58–64)

### 58. Kein Auffangnetz für Fehler in der Oberfläche ✓ erledigt (2cddf53)

*tut weh · Aufwand: klein · App*

Keine einzige Error Boundary in der ganzen App. Wirft eine Kachel beim Zeichnen, geht der ganze Bildschirm weiss — auf einem Wandpanel bleibt das so, bis jemand die App neu startet. Eine Grenze je Bereich fängt das auf einen Platzhalter.

Stellen: `app/src/**`, `0 Treffer`

### 59. `EntityCard.tsx`: 2345 Zeilen für jede Geräteart ✓ erledigt (a74a798)

*lohnt sich · Aufwand: gross · App*

Licht, Store, Schloss, Sauger, Fernseher, Melder, Grill — jede Kachel in derselben Datei. Eine Datei je Art mit gemeinsamem Rahmen wäre dieselbe Anzeige, aber änderbar, ohne die anderen zu berühren.

Stellen: `components/EntityCard.tsx`

### 60. Typen je Geräteart statt `Record<string, any>` ✓ erledigt (296acdc)

*lohnt sich · Aufwand: gross · App*

Ein Licht hat `brightness`, ein Melder `illumination`, eine Store `position`. Heute ist all das derselbe untypisierte Sack, und ein Tippfehler im Schlüsselnamen fällt erst im Haus auf.

Stellen: `app/src/api/types.ts`

### 61. Einstellungen und Entitäten werden durch jede Ebene gereicht ✓ erledigt (0d9dbbe)

*Feinschliff · Aufwand: mittel · App*

Kein gemeinsamer Zustand — `settings` und `entities` wandern als Eigenschaften durch alle Bildschirme. Das ist überschaubar geblieben, aber es ist auch der Grund, warum die Bildschirme so gross sind.

Stellen: `App.tsx`, `screens/*.tsx`

### 62. Kein einheitlicher Ladezustand ✓ erledigt (75b997f)

*Feinschliff · Aufwand: klein · App*

Jeder Bildschirm löst „noch nichts da" anders — mal leer, mal ein Text, mal gar nichts. Ein Muster dafür macht die App an zwanzig Stellen ruhiger.

Stellen: `screens/*.tsx`

### 63. Kein Ort, der die Plattformunterschiede festhält ✓ erledigt (75b997f)

*Feinschliff · Aufwand: klein · App*

Nur `CameraLive` hat eine eigene Web-Fassung; alles andere teilt sich den Code. Welche Stellen sich auf iOS anders verhalten (Widgets, Face ID, Push), steht verstreut in siebzehn `Platform.OS`-Abfragen.

Stellen: `17× Platform.OS`

### 64. Die reine Logik steckt in den Bildschirmen, nicht in `lib/` ✓ erledigt (9fa310c)

*lohnt sich · Aufwand: mittel · App*

47 Funktionen sind als „rein, testbar" markiert, aber die meisten wohnen mitten in einer 3000-Zeilen-Datei. Nach `lib/` gezogen wären sie auffindbar — und Nummer 4 wäre in einem Nachmittag erledigt.

Stellen: `app/src/lib/`, `screens/*.tsx`


## Oberfläche und Barrierefreiheit (65–74)

### 65. Im Browser schliesst kein Fenster mit Escape ✓ erledigt (2cddf53)

*lohnt sich · Aufwand: klein · App*

Null Tastatur-Behandlung in der ganzen App. Am Rechner ist die Web-Fassung damit nur mit der Maus bedienbar — Escape, Tab-Reihenfolge und Enter im Formular fehlen alle.

Stellen: `app/src/**`, `0× keydown`

### 66. Sehr grosse Systemschrift bricht das Layout ✓ erledigt (fcac401)

*Feinschliff · Aufwand: klein · App*

Berichtigt: Dieser Punkt stand hier zuerst falsch. `allowFontScaling` ist in React Native standardmässig an – die App folgt der Systemschrift also längst, und «0 Treffer» hiess das Gegenteil von dem, was ich daraus gelesen hatte. Was bleibt: Niemand hat je nachgesehen, ob das Layout bei 200 % noch hält, und nirgends steht ein `maxFontSizeMultiplier` für die engen Stellen.

Stellen: `manuelle Prüfung bei 200 %`

### 67. Haptik nur an zwei Stellen ✓ erledigt (75b997f)

*Feinschliff · Aufwand: klein · App*

`lib/haptics.ts` ist da und wird in zwei Dateien benutzt. Beim Schalten eines Lichts, beim Abhaken, beim Öffnen der Tür wäre die kurze Rückmeldung genau das, was das Gefühl von „hat funktioniert" ausmacht.

Stellen: `lib/haptics.ts`, `2 Dateien`

### 68. Kacheln zeigen nicht, dass ein Befehl unterwegs ist ✓ erledigt (75b997f)

*lohnt sich · Aufwand: klein · App*

Man tippt, und bis die Antwort kommt, sieht alles aus wie vorher. Auf einer langsamen Funkstrecke tippt man deshalb zweimal.

Stellen: `components/EntityCard.tsx`

### 69. Nachts blendet das Wandpanel ✓ erledigt (bc4b476)

*Feinschliff · Aufwand: klein · App*

Der Panel-Modus hält den Bildschirm an und kehrt zur Startseite zurück — eine Absenkung der Helligkeit nach Sonnenuntergang fehlt. Der Hub kennt den Sonnenstand ohnehin schon.

Stellen: `DashboardScreen.tsx`, `core/astro.py`

### 70. Kontraste sind nie geprüft worden ✓ erledigt (0d9dbbe)

*Feinschliff · Aufwand: mittel · App*

Das dunkle Thema arbeitet viel mit `inkFaint` auf dunklem Grund. Ob das die 4,5:1 erreicht, hat nie jemand gemessen — auf einem Tablet an der Wand, aus zwei Metern, zählt das mehr als am Telefon.

Stellen: `app/src/theme.tsx`

### 71. Die Symbole tragen die Bedeutung allein ✓ erledigt (75b997f)

*Feinschliff · Aufwand: klein · App*

Zustände werden vielfach nur über Farbe und Symbol gezeigt. Wer Rot und Grün nicht unterscheidet, sieht bei „Tür offen" dasselbe wie bei „Tür zu".

Stellen: `components/EntityCard.tsx`, `OpenDoors.tsx`

### 72. Keine Rückmeldung nach dem Speichern ✓ erledigt (75b997f)

*Feinschliff · Aufwand: klein · App*

`Toast.tsx` gibt es. Nach dem Speichern eines Ablaufs oder einer Szene schliesst sich das Fenster still — richtig wäre eine kurze Bestätigung, die auch sagt, was passiert ist.

Stellen: `components/Toast.tsx`

### 73. Kein Weg zurück nach einem Fehlgriff ✓ erledigt (5b44cd9)

*Feinschliff · Aufwand: mittel · App*

Gelöschte Szenen landen im Papierkorb (`core/trash.py`) — geänderte Abläufe nicht. Wer einen Ablauf überschreibt, hat die alte Fassung verloren.

Stellen: `core/trash.py`, `core/confighistory.py`

### 74. Die Startseite lässt sich nicht drucken oder teilen ✓ erledigt (bc4b476)

*Feinschliff · Aufwand: klein · App*

Für die Ferienvertretung wäre „so bedient man das Haus" auf einem Blatt Gold wert. Heute gibt es nur die App selbst.

Stellen: `screens/DashboardScreen.tsx`


## Abläufe und Automation (75–81)

### 75. Abläufe kennen nur an und aus, nicht „bis morgen" ✓ erledigt (a8139c0)

*lohnt sich · Aufwand: klein · Hub*

`enabled` ist ein Ja/Nein. Wer über die Festtage das Bewegungslicht ruhen lassen will, schaltet es ab — und schaltet es im Januar nicht wieder ein. Ein Ablaufdatum wie beim Pausieren wäre dieselbe Mechanik.

Stellen: `core/automation.py:108`

### 76. Der Verlauf zeigt Läufe, nicht ausgebliebene Auslöser ✓ erledigt (cd41186)

*lohnt sich · Aufwand: mittel · Hub*

Wenn ein Ablauf schweigt, sind zwei Dinge möglich: Die Bedingung war falsch — das steht im Protokoll — oder der Auslöser kam nie an. Genau der zweite Fall ist unsichtbar, und es ist der häufigere.

Stellen: `core/automation.py`, `runs`

### 77. `mode` fehlt die dritte Möglichkeit ✓ erledigt (a8139c0)

*Feinschliff · Aufwand: mittel · Hub*

`single` verwirft, `restart` beginnt von vorn. Was fehlt, ist „der Reihe nach": Zweimal klingeln soll zwei Nachrichten geben, nicht eine verworfene.

Stellen: `core/automation.py:127`

### 78. Ein Ablauf kann keinen anderen starten ✓ erledigt (a8139c0)

*lohnt sich · Aufwand: mittel · Hub*

Die Aktionen kennen Befehl, Warten, Szene, Nachricht und Durchsage — aber nicht „führe Ablauf X aus". Wiederkehrende Teile muss man deshalb kopieren, und beim Ändern beide anfassen.

Stellen: `core/automation.py`, `_execute_action`

### 79. Bedingungen kennen „und" oder „oder", nie beides ✓ erledigt (5b44cd9)

*Feinschliff · Aufwand: mittel · Hub*

`match` gilt für den ganzen Satz. „Wenn es dunkel ist UND (jemand da ist ODER die Alarmanlage aus ist)" lässt sich damit nicht ausdrücken.

Stellen: `core/automation.py:113`

### 80. Der Trockenlauf kennt keine Zeit ✓ erledigt (5b44cd9)

*Feinschliff · Aufwand: klein · App*

Er zeigt, was jetzt geschähe. Bei einem Ablauf mit Wartezeit ist die interessante Frage aber, was in fünf Minuten geschieht — und ob das Licht dann wirklich ausgeht.

Stellen: `AutomationsScreen.tsx`, `api/automations/dry-run`

### 81. Abläufe aus der Datei lassen sich nicht übernehmen ✓ erledigt (c1055c0)

*Feinschliff · Aufwand: klein · App*

Was in der `config.yaml` steht, ist in der App bewusst nur lesbar. Ein Knopf „als Kopie in die App übernehmen" wäre der fehlende Weg von der Datei zur Bedienbarkeit.

Stellen: `api/server.py`, `update_automation`


## Daten und Zahlen (82–87)

### 82. Energie nur als Tagespaare ✓ erledigt (5b44cd9)

*Feinschliff · Aufwand: mittel · Hub*

Ein Zahlenpaar je Tag reicht für „mehr als letzten Monat?", nicht für „was zieht nachts Strom?". Eine Stundenauflösung kostet in derselben Datei kaum mehr und beantwortet die interessantere Frage.

Stellen: `core/energy.py`

### 83. Verwaiste Gerätedaten sammeln sich an ✓ erledigt (fcac401)

*Feinschliff · Aufwand: klein · Hub*

Berichtigt: Grenzen gibt es fast überall – `audit` 1000, `automation_runs` 100, `appliance_cycles` ein eigenes Limit, `trash` eine purge-Funktion. Was bleibt: `entity_meta` behält Einträge zu Geräten, die es längst nicht mehr gibt. Das wächst nur mit der Zahl der Geräte, ist also kein Leck – aber sauber ist es nicht.

Stellen: `core/hub.py:346`

### 84. Kein Export der eigenen Daten ✓ erledigt (db6d53f)

*Feinschliff · Aufwand: klein · Hub*

Abläufe, Szenen, Energieverlauf und Familienlisten liegen in einer JSON-Datei, an die man nur über den Rechner kommt. Ein Knopf „alles als Datei" wäre auch die einfachste Sicherung, die jeder versteht.

Stellen: `api/server.py`

### 85. Was hängt an Supabase und was nicht? ✓ erledigt (10227b9)

*Feinschliff · Aufwand: klein · Doku*

Der Hub läuft absichtlich auch ohne Datenbank — welche Fähigkeiten dann fehlen (Anmeldung per E-Mail, Off-Site-Sicherung, Verlauf), steht an keiner Stelle zusammengefasst.

Stellen: `core/supabase.py`, `core/offsite.py`, `README.md`

### 86. Der Verlauf je Gerät sagt nicht, wie weit er reicht ✓ erledigt (db6d53f)

*Feinschliff · Aufwand: klein · App*

`EntityHistory` zeichnet eine Kurve. Ob die zwei Stunden oder zwei Wochen umfasst und was davor war, sieht man ihr nicht an.

Stellen: `components/EntityHistory.tsx`

### 87. Zeitumstellung ist nirgends festgehalten ✓ erledigt (5444ed1)

*lohnt sich · Aufwand: klein · Hub*

Zeit-Auslöser rechnen mit lokaler Zeit. Was in der Nacht der Umstellung passiert — ein Ablauf um 02:30 im März, zweimal 02:30 im Oktober — ist weder beschrieben noch getestet.

Stellen: `core/automation.py`, `_time_loop`


## Betrieb und Beobachtbarkeit (88–94)

### 88. Laufende Wartezeiten überleben keinen Neustart ✓ erledigt (2cddf53)

*lohnt sich · Aufwand: klein · Betrieb*

Ein Ablauf mitten im `delay` ist nach einem Hub-Neustart weg — das Licht, das in vier Minuten ausgehen sollte, bleibt an. Nach einem Update passiert genau das, und niemand sagt es.

Stellen: `core/automation.py`, `_run`

### 89. Das Protokoll überlebt den Neustart auch nicht ✓ erledigt (5999ab3)

*Feinschliff · Aufwand: klein · Betrieb*

`logbuffer.py` hält die Zeilen im Arbeitsspeicher. Wenn man nach einem Absturz nachsehen will, warum er passiert ist, ist genau das weg. Rückfrage: Im Kopf von `logbuffer.py` steht ausdrücklich, warum das Protokoll nur im Speicher liegt – der Container schreibt es ohnehin, und der Ring soll keinen vollen Datenträger mitverursachen. Das ist eine begründete Entscheidung, die ich nicht ohne dich umdrehe.

Stellen: `core/logbuffer.py`

### 90. Keine strukturierten Protokollzeilen ✓ erledigt (5999ab3)

*Feinschliff · Aufwand: mittel · Betrieb*

Alles ist Fliesstext. „Zeig mir alle Fehler der Homematic-Integration der letzten Stunde" heisst heute grep. Als JSON-Zeilen wäre es eine Abfrage.

Stellen: `hub/homepilot/**`, `logging`

### 91. Keine Messwerte über den Hub selbst ✓ erledigt (5444ed1)

*Feinschliff · Aufwand: mittel · Betrieb*

Wie viele Befehle je Stunde, wie lange braucht die CCU, wie oft fällt eine Integration aus — der Hub weiss das alles und behält es für sich. Ein schlichter Zähler-Endpunkt genügte.

Stellen: `api/server.py`, `/api/system`

### 92. Speicher- und Prozessorverbrauch werden nicht mitgeschrieben ✓ erledigt (5444ed1)

*Feinschliff · Aufwand: klein · Betrieb*

Der Plattenplatz wird überwacht (`disk` in `/api/system`), der Rest nicht. Ein langsam wachsender Speicherverbrauch fällt so erst auf, wenn der Pi steht.

Stellen: `api/server.py`, `SystemStatus`

### 93. „Was ist neu" gibt es nur direkt nach dem Update ✓ erledigt (10227b9)

*Feinschliff · Aufwand: klein · Betrieb*

`changes.txt` wird beim Bau geschrieben und einmal angezeigt. Wer zwei Wochen später wissen will, was sich geändert hat, hat keinen Weg dorthin.

Stellen: `deploy/rebuild-hub.sh:263`, `components/WhatsNew.tsx`

### 94. Ein zweiter Hub zum Ausprobieren — gestrichen

*lohnt sich · Aufwand: klein · Betrieb*

Jede Änderung geht direkt aufs Haus. Ein zweiter Hub mit der Demo-Integration auf demselben Rechner, unter anderem Port, wäre der Ort, an dem man einen Ablauf testet, ohne nachts das Licht anzumachen.

Gestrichen, weil der Probe-Hub aus der CLAUDE.md («Die App im Browser
ansehen, ohne das Haus anzufassen») genau das ist: Demo-Integration,
eigener Port, bei Bedarf gestartet statt dauerhaft mitlaufend.

Stellen: `docker-compose.yml`, `integrations/demo.py`


## Dokumentation (95–100)

### 95. Kein Bild vom Ganzen ✓ erledigt (10227b9)

*lohnt sich · Aufwand: klein · Doku*

Sechzehn Doku-Seiten erklären je ein Thema. Wie Hub, App, Integrationen, Supabase und die Auslieferung zusammenhängen, muss man sich aus allen zusammensuchen. Ein Diagramm auf einer Seite.

Stellen: `README.md`, `docs/`

### 96. `config.example.yaml` ist 695 Zeilen lang ✓ erledigt (10227b9)

*lohnt sich · Aufwand: klein · Doku*

Sie ist Referenz und Anleitung in einem und darin sehr gut. Was fehlt, ist die kurze Fassung: zwanzig Zeilen, mit denen ein neuer Hub das erste Licht schaltet.

Stellen: `hub/config.example.yaml`

### 97. Kein CHANGELOG ✓ erledigt (6d3e4fb)

*Feinschliff · Aufwand: klein · Doku*

Die Commit-Betreffzeilen sind ausführlich und gut — aber sie beantworten nicht „was kann die Anlage heute, was sie im Frühling nicht konnte".

Stellen: `CHANGELOG.md`, `fehlt`

### 98. Ein Leitfaden für die App-Seite fehlt ✓ erledigt (10227b9)

*Feinschliff · Aufwand: klein · Doku*

`hub/docs/neue-integration.md` erklärt vorbildlich, wie eine Integration entsteht. Das Gegenstück — wie ein neues Gerät in der App eine Kachel bekommt — gibt es nicht.

Stellen: `hub/docs/neue-integration.md`

### 99. Die erste Stunde ist nicht beschrieben ✓ erledigt (10227b9)

*Feinschliff · Aufwand: klein · Doku*

Das README erklärt den Betrieb, `deploy/` die Installation. Der Weg vom leeren Raspberry Pi bis zum ersten geschalteten Licht — in Schritten, mit dem, was dabei schiefgeht — steht nirgends.

Stellen: `README.md`, `deploy/README.md`

### 100. Wo die Entscheidungen begründet stehen ✓ erledigt (10227b9)

*Feinschliff · Aufwand: klein · Doku*

Der Code ist voll ausgezeichneter Begründungen — sie stehen aber je in der Datei, um die es geht. Warum kein Home Assistant, warum eine JSON-Datei statt einer Datenbank, warum Expo: das sind die Fragen, die ein Späterer zuerst stellt.

Stellen: `docs/`, `ADR`



# Teil II: Durchsicht (101–135)

## Abläufe (101–106)

### 101. Die Alarmanlage lässt sich in keinem Ablauf schalten ✓ erledigt (794117a)

*belegt · Aufwand: klein · App*

Sie ist eine Entität mit den Befehlen `arm_night`, `arm_away`, `arm_vacation`, `disarm` – der Hub könnte das sofort. In der App fällt sie durch zwei Siebe: isSceneDevice verlangt `turn_on`, eine Store, ein Schloss, einen Player oder `start`, und baseCommandOptions hat keinen Zweig für `kind: 'alarm'`. Sie erscheint deshalb in keiner Geräteauswahl – weder in einer Szene noch in einem Ablauf. «Beim Weggehen scharf» und «Gute Nacht → Nachtmodus» sind genau die zwei Automatisierungen, die man will, und beide gehen nur über die config.yaml. Der Gute-Nacht-Knopf kann es, weil er einen eigenen Weg hat – das macht es eher schlimmer: Es sieht aus, als ginge es.

Stellen: `AutomationsScreen.tsx:1769`, `AutomationsScreen.tsx:1800`, `integrations/alarm.py:301`

### 102. Kein Auslöser «das Gerät meldet sich nicht mehr» ✓ erledigt (04884c3)

*Vorschlag · Aufwand: mittel · Hub + App*

Der Wächter schickt eine Push-Nachricht, wenn ein Melder verstummt – aber ein Ablauf kann darauf nicht reagieren. Der Grund liegt tiefer als in der App: `available` ist ein Feld der Entität, nicht Teil von `new_state`, und _state_trigger_matches sieht nur den Zustand. Ein Auslöser `{type: availability, to: false}` wäre die Grundlage für das, was man dann wirklich will: «Wenn der Rauchmelder im Keller drei Tage stumm ist, sag es mir laut» – statt einer Push-Nachricht, die man nachts wegwischt.

Stellen: `core/automation.py:788`, `core/registry.py:124`

### 103. Kein Mindestabstand zwischen zwei Läufen ✓ erledigt (04884c3)

*Vorschlag · Aufwand: klein · Hub + App*

Es gibt `mode: single` (zweiten Auslöser verwerfen) und `restart` (von vorn) – beide wirken nur, solange der Ablauf noch läuft. Ein Ablauf ohne Wartezeit hat keinen Schutz: Ein zuckender Bewegungsmelder im Wind macht aus einer Durchsage zwanzig. Ein Feld «frühestens wieder nach …» wäre drei Zeilen im Motor und würde die Sorte Ärger verhindern, bei der man am Ende den ganzen Ablauf abschaltet.

Stellen: `core/automation.py`, `mode / quiet_until`

### 104. Vom Gerät führt kein Weg zu seinen Abläufen ✓ erledigt (44e0e53)

*Vorschlag · Aufwand: klein · App*

Man steht vor einer Lampe, die abends von selbst angeht, und muss alle Abläufe durchlesen, um herauszufinden welcher es ist. Die Kreuzverweise gibt es längst: Gerät ersetzen hängt Szenen, Abläufe, Favoriten und Gruppen in einem Zug um – der Hub weiss also genau, wer auf wen zeigt. Auf der Gerätekachel fehlt nur die Zeile «kommt in 3 Abläufen und 2 Szenen vor», antippbar.

Stellen: `components/DeviceTools.tsx`, `components/EntityCard.tsx`

### 105. Der Editor sagt nie, was zusammen dabei herauskommt ✓ erledigt (04884c3)

*Vorschlag · Aufwand: klein · App*

Oben steht «Ein Ablauf ist ein Satz: Wenn … passiert, dann … tun» – und dann folgen sieben Felder über zwei Bildschirmhöhen, die diesen Satz nie zeigen. In der Liste steht er (describe), im Editor nicht. Eine mitlaufende Zeile unter dem Namen – «Wenn Bewegung Flur, dann Licht Flur an, 4 Min warten, aus» – ist die billigste Fehlerprüfung, die es gibt: Wer «und» meinte und «oder» gebaut hat, sieht es sofort.

Stellen: `AutomationsScreen.tsx:2281`, `describe()`

### 106. Ein Schritt lässt sich verschieben und löschen, aber nicht kopieren ✓ erledigt (04884c3)

*Vorschlag · Aufwand: klein · App*

Wer «Licht an, 4 Min warten, Licht aus» für den zweiten Flur nochmal braucht, tippt alles neu. Ein Ablauf lässt sich duplizieren, ein einzelner Schritt nicht – dabei ist es dieselbe Zeile Code wie move direkt daneben. Nebenan dasselbe: Die Schrittliste im Sonst-Zweig kann nichts aus dem Dann-Zweig übernehmen.

Stellen: `AutomationsScreen.tsx:3005`


## Szenen (107–110)

### 107. «Aktuellen Zustand übernehmen» verliert Helligkeit und Farbe ✓ erledigt (794117a)

*belegt · Aufwand: klein · App*

Der Hub kann Szenen mit Werten – im Kopf von `core/scenes.py` steht das Beispiel wörtlich: `{command: set_brightness, data: {brightness: 15}}`. Die App schickt so etwas nie. snapshotCommand macht aus jedem Licht `turn_on` oder `turn_off`, und saveScene reicht nur `rooms` und `position` als Daten weiter. Die Szene «Kino» – gedimmt auf 15 %, warm – lässt sich in der App gar nicht bauen, obwohl sie das Beispiel im Quelltext ist. Was man baut, sieht aus wie die Szene und macht dann volle Deckenbeleuchtung.

Stellen: `AutomationsScreen.tsx:1842`, `AutomationsScreen.tsx:1085`, `core/scenes.py:7`

### 108. Eine Szene lässt sich nicht ausprobieren ✓ erledigt (04884c3)

*Vorschlag · Aufwand: mittel · App*

Abläufe haben «Jetzt testen» und einen Trockenlauf. Szenen haben nichts davon: Man speichert, geht ins Zimmer, schaut, kommt zurück, ändert. Dabei wäre gerade hier der Rückweg leicht – der Zustand vor dem Auslösen ist bekannt, es gibt ihn als `undoCommand` längst für einzelne Geräte. «Ausprobieren» plus sechs Sekunden «Doch nicht» würde das Bauen einer Szene von fünf Gängen auf einen bringen.

Stellen: `lib/rueckgaengig.ts`, `AutomationsScreen.tsx:2075`

### 109. Eine Szene gehört zu genau einem Raum ✓ erledigt (04884c3)

*Vorschlag · Aufwand: klein · App + Hub*

`room` ist ein einzelnes Feld, und es entscheidet, in welchem Zimmer die Szene auftaucht. «Feierabend» betrifft Wohnzimmer, Küche und Storen – sie erscheint in höchstens einem davon, meist in keinem. Eine Szene könnte ihre Räume einfach aus den Geräten ableiten, die sie schaltet: Dann steht sie in jedem Zimmer, das sie anfasst, und niemand muss etwas wählen.

Stellen: `core/scenes.py:39`, `DashboardScreen.tsx:832`

### 110. Der Übergang gilt für die ganze Szene ✓ erledigt (04884c3)

*Vorschlag · Aufwand: mittel · Hub + App*

Beim Lichtwecker will man, dass das Licht über zwanzig Minuten kommt – aber die Store jetzt aufgeht, nicht in Millimeterschritten. Heute ist `transition` eine Zahl für alles; der Motor fährt zwar nur Helligkeiten an, aber die Wahl «5 / 15 / 30 Minuten» gilt trotzdem pauschal für jede Lampe der Szene. Je Gerät wäre ehrlicher – und wäre dieselbe Rampe, nur an einem anderen Ort.

Stellen: `core/scenes.py:70 ramp()`, `AutomationsScreen.tsx:2185`


## Alarmanlage (111–113)

### 111. Kein Probealarm ✓ erledigt (e58baef)

*Vorschlag · Aufwand: klein · Hub + App*

Ob die Sirene angeht, ob die Push-Nachricht kommt, ob die Kamera aufzeichnet – das erfährt man beim ersten echten Einbruch. Die Aktionslisten (`trigger`, `clear`, `arm`) sind da und einzeln auslösbar; ein Knopf «Ablauf einmal durchspielen» mit Sirene für zwei Sekunden und einer Nachricht «Test» wäre ein Nachmittag Arbeit und die einzige Möglichkeit nachzusehen, ob die Anlage überhaupt etwas tut.

Stellen: `integrations/alarm.py:113`, `AlarmScreen.tsx:808`

### 112. Die offenen Fenster in der Warnung sind nur Text ✓ erledigt (e58baef)

*Vorschlag · Aufwand: klein · App*

Beim Scharfschalten sagt die Anlage «Fenster Küche, Fenster Bad» und bietet «Trotzdem scharf schalten». Beides ist richtig – aber die Namen sind tote Buchstaben. Man steht mit dem Telefon in der Hand und weiss nicht, ob das Fenster im Bad das gekippte ist oder das offene, und ob es eine Store hat, die man von hier schliessen könnte. Die Namen antippbar zu machen (Kachel öffnen, bei Storen direkt schliessen) ist ein Handgriff und spart den Gang.

Stellen: `AlarmScreen.tsx:444`, `integrations/alarm.py:400`

### 113. Der Verlauf ist eine Sackgasse ✓ erledigt (e58baef)

*Vorschlag · Aufwand: klein · App*

Der Hub hebt fünfzig Einträge auf, die App zeigt zwölf – ohne «mehr anzeigen», ohne Filter, ohne Weg nach draussen. Für die Frage «wann war die Anlage im letzten Monat unscharf, während niemand da war?» ist das zu wenig, und genau diese Frage stellt man nach einem Einbruch. Alles zeigen, nach Art filtern, und den Verlauf ins Hausblatt oder in den Export mitnehmen.

Stellen: `AlarmScreen.tsx:605`, `integrations/alarm.py:744`


## Geräte-Seite (114–117)

### 114. Die Suche kennt die Geräteart nicht – die in den Abläufen schon ✓ erledigt (794117a)

*belegt · Aufwand: klein · App*

Unter Geräte sucht das Feld über Name, Raum, Gruppe und Integration. In der Geräteauswahl der Abläufe sucht dasselbe Feld zusätzlich über die Art – dort steht sogar der Grund als Kommentar: «Saugroboter findet ihn, ohne dass man wissen muss, dass er Rosa heisst.» Zwei Suchfelder, die gleich aussehen und verschieden können, sind schlimmer als eines, das wenig kann. Es fehlt ein Aufruf von `deviceKindLabel`.

Stellen: `DashboardScreen.tsx:767`, `AutomationsScreen.tsx:3548`, `lib/geraeteart.ts`

### 115. Keine Filter für die Fragen, die man wirklich hat ✓ erledigt (44e0e53)

*Vorschlag · Aufwand: klein · App*

Man kommt auf diese Seite mit einer von vier Fragen: Was ist gerade nicht erreichbar? Wo ist die Batterie leer? Was hat keinen Raum? Was habe ich ausgeblendet? Alle vier beantwortet der Hub schon – `available`, `low_battery`, `room`, die Ausblendliste –, und für keine gibt es einen Knopf. Vier Chips über der Liste, und die Geräteseite hört auf, eine Bleiwüste zu sein.

Stellen: `DashboardScreen.tsx:1295`, `components/DeviceHealth.tsx`

### 116. Die Geräte-Gesundheit liegt woanders ✓ erledigt (44e0e53)

*Vorschlag · Aufwand: klein · App*

DeviceHealth beantwortet «welche Batterien sind schwach, was ist offline» – und steht unter System, zwischen Speicherplatz und Integrationen. Das ist der Bildschirm für den Hub, nicht für die Geräte. Wer nach einem Gerät sucht, ist auf der Geräteseite; dort gehört die Zusammenfassung hin, und unter System bliebe ein Verweis.

Stellen: `SystemScreen.tsx`, `components/DeviceHealth.tsx`

### 117. Keine Sortierung – nur die selbst gezogene Reihenfolge ✓ erledigt (44e0e53)

*Vorschlag · Aufwand: klein · App*

Ziehen ist richtig für zwölf Kacheln auf der Startseite. Für hundert Geräte unter Geräte ist es das falsche Werkzeug: Dort will man «nach Raum», «nach Art» oder «zuletzt gesehen» und nicht hundertmal ziehen. Die Vergleichsfunktionen stehen alle schon in der Datei, sie sind nur nicht wählbar.

Stellen: `DashboardScreen.tsx:755`


## Räume-Seite (118–121)

### 118. «Alles aus» gibt es als Bauteil, aber nirgends als Knopf ✓ erledigt (794117a)

*belegt · Aufwand: klein · App*

`components/AllOff.tsx` ist fertig: Es sammelt, was an ist, fragt nach, und lässt beim Nachfragen die Waschmaschine ausgeklammert, damit man sie nicht mitten im Programm abschaltet. Es wird an keiner Stelle der App gerendert. Der Widget-Knopf «Alles aus» führt derweil auf die Raumübersicht und schaltet nichts – man tippt ihn, es passiert nichts, und man tippt nochmal.

Stellen: `components/AllOff.tsx:42`, `DashboardScreen.tsx:596`, `lib/widgetButtons.ts:50`

### 119. Der Raumkachel fehlt der Zustand des Raums ✓ erledigt (f645e04)

*Vorschlag · Aufwand: klein · App*

Sie zählt «2 an · 7 Geräte» – die Zahl, die am wenigsten aussagt. Was man beim Blick auf ein Zimmer wissen will, ist: wie warm ist es, steht ein Fenster offen, läuft Musik. Alle drei liegen im selben `items`-Feld, das die Kachel ohnehin bekommt; es braucht keine neue Abfrage, nur eine zweite Zeile.

Stellen: `components/RoomTile.tsx:101`, `components/ClimateOverview.tsx`

### 120. Bei sechs Geräten bricht die Kachel ab – ohne zu sagen, welche fehlen ✓ erledigt (f645e04)

*Vorschlag · Aufwand: klein · App*

`MAX_ROWS = 6`, dann «+ 4 weitere …». Welche vier, entscheidet die Reihenfolge, in der die Integration sie gemeldet hat – nicht, wie wichtig sie sind. Im Schlafzimmer kann so der Nachttisch wegfallen und der Fensterkontakt bleiben. Favoriten und was gerade an ist zuerst, dann der Rest: dieselben sechs Zeilen, aber die richtigen.

Stellen: `components/RoomTile.tsx:82`

### 121. Räume haben kein Gesicht ✓ erledigt (f645e04)

*Vorschlag · Aufwand: mittel · App + Hub*

Kein Symbol, keine Reihenfolge, die man in der App ändern kann – die Reihenfolge kommt aus der config.yaml, und wer sie ändern will, braucht den Rechner. Ein Raum ist der Begriff, an dem in dieser App alles hängt: Er verdient ein Symbol (Küche, Bad, Schlafzimmer sind auf einen Blick unterscheidbar) und eine Reihenfolge, die dem Weg durch die Wohnung folgt statt dem Alphabet.

Stellen: `components/RoomTabs.tsx`, `core/hub.py:306 known_rooms`


## Der einzelne Raum (122–125)

### 122. Drei Kategorien sind fest verdrahtet, der Rest heisst «Weitere» ✓ erledigt (f645e04)

*Vorschlag · Aufwand: klein · App*

Beleuchtung, Store, Medien – und dann fallen Thermostat, Schloss, Saugroboter, Kamera, Waschmaschine und jeder Fühler in einen Topf namens «Weitere». In einem Bad mit Heizkörperthermostat, Feuchtefühler und Handtuchtrockner ist «Weitere» die einzige Überschrift, die man sieht. Die Namen gibt es längst und an einer Stelle: `deviceKindLabel` – die Liste könnte sich daraus selbst bauen.

Stellen: `DashboardScreen.tsx:837`, `lib/geraeteart.ts`

### 123. Kein Raumkopf ✓ erledigt (f645e04)

*Vorschlag · Aufwand: klein · App*

Man öffnet «Bad» und sieht sofort Kacheln. Kein Satz darüber, wie warm es ist, ob das Fenster offen steht, wann zuletzt jemand drin war. Dieselben drei Angaben wie bei der Raumkachel (119), hier nur grösser – und hier wären sie sogar nützlicher, weil man schon im Zimmer denkt.

Stellen: `DashboardScreen.tsx:829`

### 124. Keine Aktionen für den ganzen Raum ✓ erledigt (f645e04)

*Vorschlag · Aufwand: klein · App*

«Hier alles aus», «alle Storen runter», «alle Lichter auf 30 %» – die drei Handgriffe, die man in einem Zimmer wirklich macht, gibt es nicht. Man tippt stattdessen fünf Kacheln einzeln an. Mit 118 (dem vorhandenen «Alles aus») ist der erste davon fast geschenkt: dieselbe Komponente, nur auf die Geräte des Raums eingegrenzt.

Stellen: `components/AllOff.tsx`, `DashboardScreen.tsx:1467`

### 125. Messwerte stehen als volle Kacheln zwischen dem Bedienbaren ✓ erledigt (f645e04)

*Vorschlag · Aufwand: klein · App*

Eine Temperatur ist nichts, was man antippt – sie belegt trotzdem genauso viel Fläche wie ein Licht. In einem Zimmer mit vier Fühlern schiebt das alles Bedienbare unter den Bildschirmrand. Eine Zeile mit Werten oben (wie in der Klima-Übersicht, die es schon gibt) statt vier Kacheln unten.

Stellen: `components/ClimateOverview.tsx`, `DashboardScreen.tsx:835`


## Widgets (126–129)

### 126. «Alles zu» ist eine Behauptung – gezählt werden nur Schlösser ✓ erledigt (794117a)

*belegt · Aufwand: klein · Hub*

`/api/glance` füllt `doors_open` ausschliesslich aus Entitäten der Art `lock`. Die App hat für dieselbe Frage eine ganz andere, sorgfältig gebaute Antwort: openContacts zählt Kontaktsensoren und den Türsensor im Schloss, mit Geräteklassen und einem Namensmuster als Rückfall – und im Kopf steht ausdrücklich, warum es nur eine Fassung geben darf. Das Widget sagt «Alles zu, kein Licht», während das Küchenfenster offen steht. Bei einer Anzeige, die man im Vorbeigehen liest und nicht nachprüft, ist das die schlimmste Sorte Fehler.

Stellen: `api/server.py:3259`, `components/OpenDoors.tsx:40`, `widget/index.swift:121`

### 127. Der Alarmzustand kommt im Widget an und wird weggeworfen ✓ erledigt (794117a)

*belegt · Aufwand: klein · iOS-Widget*

`/api/glance` liefert `alarm` mit – das Widget liest die drei anderen Felder und dieses nicht. Dabei ist es die Angabe, für die man ein Sperrbildschirm-Widget überhaupt anlegt: Habe ich scharf geschaltet? Genau das fragt man sich im Auto, und genau dafür will man nicht die App öffnen.

Stellen: `api/server.py:3287`, `widget/index.swift:121`

### 128. Eine Viertelstunde ist lang, wenn etwas passiert ✓ erledigt (794117a)

*Vorschlag · Aufwand: klein · iOS-Widget*

Das Widget frischt sich alle 15 Minuten auf – für «steht die Türe offen» beim Blick im Vorbeigehen ist das richtig, und der Kommentar sagt das auch. Es gibt aber schon einen Kanal, der sofort ankommt: Push. Die Benachrichtigungs-Erweiterung liegt neben dem Widget im selben Ordner; ein `WidgetCenter.reloadAllTimelines()` dort macht aus «in den nächsten fünfzehn Minuten» ein «jetzt» – ohne einen einzigen zusätzlichen Abruf.

Stellen: `widget/index.swift:144`, `notification-image/NotificationService.swift`

### 129. Vier Knöpfe, und alle vier tun dasselbe: die App öffnen ✓ erledigt (8c1bb6b)

*Vorschlag · Aufwand: mittel · iOS-Widget*

Beim Türöffner ist das die richtige Entscheidung und steht auch so begründet da. Bei «Alles aus» und «Licht Küche» ist es keine Sicherheitsfrage mehr, sondern nur noch ein Umweg: App öffnet, springt irgendwohin, man tippt nochmal. Seit iOS 17 kann ein Widget-Knopf selbst schalten. Je Knopf entscheiden statt für alle – Schlösser und Alarm behalten den Umweg, Licht und Szene schalten direkt.

Stellen: `lib/widgetButtons.ts:16`, `widget/index.swift:223`


## Rezepte (130–135)

### 130. Beim Kochen schläft der Bildschirm ein ✓ erledigt (794117a)

*belegt · Aufwand: klein · App*

Man hat Teig an den Händen, das Telefon liegt neben dem Brett, und nach dreissig Sekunden ist es schwarz. `expo-keep-awake` ist installiert und wird im Wandpanel-Modus schon benutzt – im Kochmodus, dem einen Ort, an dem man den Bildschirm nachweislich nicht anfassen kann, steht kein einziger Aufruf. Zwei Zeilen.

Stellen: `RecipeBook.tsx:488 CookMode`, `DashboardScreen.tsx:1890`

### 131. Die Einkaufsliste bekommt die Menge für die falsche Portionenzahl ✓ erledigt (794117a)

*belegt · Aufwand: klein · App*

Man stellt im Rezept «8 statt 4 Portionen» ein, die Zutatenliste rechnet sauber mit, und dann tippt man «Auf die Einkaufsliste» – und bekommt die Mengen für vier. Der Faktor steht als `factor` in derselben Komponente, zwei Bildschirme weiter oben; der Aufruf gibt ihn nur nicht weiter. Man merkt es im Laden nicht, sondern beim Kochen.

Stellen: `RecipeBook.tsx:852`, `RecipeBook.tsx:624`, `lib/einkauf.ts`

### 132. Der Essensplaner findet das Rezept über seinen Namen ✓ erledigt (794117a)

*belegt · Aufwand: klein · App*

Beim Eintragen sucht der Planer das Rezept per `String(item.text) === text` – über die Beschriftung also, obwohl die Kennung am Aufrufort direkt danebenliegt. Zwei Rezepte «Lasagne», oder eines, das später umbenannt wird, und der Wocheneinkauf findet die Zutaten nicht mehr. Der Kommentar daneben erklärt sogar, warum die Kennung mitgeschrieben wird – sie wird nur falsch beschafft.

Stellen: `FamilyScreen.tsx:2944`, `RecipeBook.tsx:886`

### 133. «20 Minuten backen» und die Küchenuhr wissen nichts voneinander ✓ erledigt (8c1bb6b)

*Vorschlag · Aufwand: klein · App*

Der Hub hat Küchenuhren mit Durchsage über die Lautsprecher (`core/timers.py`). Der Kochmodus zeigt derweil einen Schritt an, in dem «20 Minuten» steht, und tut so, als ginge ihn das nichts an. Eine Zahl mit «Minuten» dahinter zu erkennen ist ein Einzeiler; daraus einen Knopf «Uhr stellen» zu machen verbindet zwei Teile des Hauses, die zufällig beide schon da sind – und ruft einen dann im Wohnzimmer.

Stellen: `core/timers.py`, `components/KitchenTimer.tsx`, `RecipeBook.tsx:567`

### 134. Die Zutaten verschwinden, sobald man loskocht ✓ erledigt (8c1bb6b)

*Vorschlag · Aufwand: klein · App*

Mise en Place zeigt alles, dann tippt man «Loskochen» – und sieht bis zum Ende nur noch Schritte. «Wieviel Rahm war das nochmal?» beantwortet man mit teigigen Fingern über zwei Rückwärtsschritte. Eine ausklappbare Zeile am unteren Rand mit den Zutaten des aktuellen Schrittes (oder ersatzweise allen) löst das, ohne den grossen Schritttext anzutasten.

Stellen: `RecipeBook.tsx:534`

### 135. Ein Rezept hat keine Herkunft und keine Notiz danach ✓ erledigt (8c1bb6b)

*Vorschlag · Aufwand: klein · App*

Woher es stammt (Buch, Seite, Link, «von Mama»), wann man es zuletzt gekocht hat, und was beim letzten Mal war – «zu salzig», «bei 180° statt 200°» – nichts davon hat ein Feld. Gerade das ist der Unterschied zwischen einer Rezeptsammlung und einem Familienkochbuch: Ein Rezept, das dreimal gekocht und zweimal korrigiert wurde, ist mehr wert als eines aus dem Netz. Drei Felder, kein neues Konzept.

Stellen: `RecipeBook.tsx:287 RecipeForm`



# Teil III: Küche & Abläufe (136–164)

## Rezepte erfassen, ohne zu tippen (136–138)

### 136. Rezept aus einem Link übernehmen ✓ erledigt (11afa9a)

*tut weh · Aufwand: mittel · Hub + App*

Die grösste Hürde des Rezeptbuchs ist das Abtippen: Zutaten Zeile für Zeile, Schritte Zeile für Zeile. Dabei tragen praktisch alle Rezeptseiten (Betty Bossi, Fooby, Chefkoch …) ihr Rezept maschinenlesbar als `schema.org/Recipe` im Seitenkopf. Ein Feld «Link einfügen» im Formular, der Hub holt die Seite, ein reiner Parser (testbar mit gespeicherten Beispielseiten) macht daraus Titel, Zutaten, Schritte, Zeiten, Portionen und Bild – und das Formular öffnet sich vorbefüllt zum Nachbessern. Die Quelle steht dann gleich im Feld «Woher?».

Stellen: `hub: neue Route /api/recipes/import`, `app/src/screens/RecipeBook.tsx (RecipeForm)`

### 137. Kategorie aus den vorhandenen wählen statt frei tippen ✓ erledigt (449ee7d)

*lohnt sich · Aufwand: klein · App*

Die Kategorie ist heute ein Freitextfeld. Einmal «Dessert», einmal «Desserts», einmal «dessert» – und die Filterleiste zeigt drei Chips für dieselbe Sache. Im Formular die bestehenden Kategorien als antippbare Chips anbieten (plus «Neue…» für echte neue), so wie es der Ablauf-Editor bei den Zuständen vormacht.

Stellen: `RecipeBook.tsx:447 (RecipeForm, Feld Kategorie)`

### 138. Fotos verkleinern – und die Kamera zulassen ✓ erledigt (449ee7d)

*lohnt sich · Aufwand: klein · App*

Rezeptfotos werden als Base64 im Familien-Speicher abgelegt – in Originalauflösung eines iPhone-Fotos sind das schnell mehrere MB, und `/api/family` liefert bei jedem Öffnen alle Fotos mit. Vor dem Speichern auf ~1200 px verkleinern (expo-image-manipulator liegt dem SDK bei), das genügt für Kachel und Detail. Und neben der Galerie auch `launchCameraAsync` anbieten: Das fertige Gericht fotografiert man in dem Moment, in dem es auf dem Tisch steht.

Stellen: `RecipeBook.tsx:347 (pickImage)`


## Kochen (139–144)

### 139. «Was koche ich heute?» – ein Vorschlagsknopf ✓ erledigt (11afa9a)

*lohnt sich · Aufwand: mittel · App*

Das Rezeptbuch weiss, was Favorit ist und wann jedes Gericht zuletzt gekocht wurde (`last_cooked`) – aber die Antwort auf die tägliche Frage muss man sich selbst zusammensuchen. Ein Knopf im Rezeptbuch und im Essensplaner: Eine reine, testbare Gewichtung (lange nicht gekocht + Favorit + passt zur Kategorie des Wochentags) zieht drei Vorschläge; «nochmal würfeln» tauscht sie aus, Antippen öffnet das Rezept.

Stellen: `RecipeBook.tsx`, `neu: src/lib/vorschlag.ts (rein, testbar)`

### 140. Gekocht-Zähler und «lange nicht gekocht» ✓ erledigt (449ee7d)

*Feinschliff · Aufwand: klein · App*

Der Kochmodus setzt beim «Fertig ✓» schon das Datum – ein Zähler daneben (`cooked_count`) kostet eine Zeile. Damit gibt es zwei neue Sortierungen in der Filterleiste: «Klassiker» (am häufigsten gekocht) und «Lange nicht gekocht» – genau die zwei Listen, aus denen man abends wirklich auswählt.

Stellen: `RecipeBook.tsx:1174 (onCooked)`, `RecipeBook.tsx:1196 (filters)`

### 141. Zutaten im Mise en Place abhaken ✓ erledigt (449ee7d)

*lohnt sich · Aufwand: klein · App*

Die Bereitleg-Seite des Kochmodus ist eine blosse Liste. Mit einem Haken je Zutat sieht man, was schon auf der Arbeitsfläche steht – und merkt vor dem «Loskochen», dass der Rahm fehlt, nicht mitten in Schritt vier. Der Haken lebt nur im Kochmodus, gespeichert wird nichts.

Stellen: `RecipeBook.tsx:599 (CookMode, Mise en Place)`

### 142. Die Zutaten des aktuellen Schritts zeigen, nicht alle ✓ erledigt (11afa9a)

*Feinschliff · Aufwand: mittel · App*

Das Aufklapp-Panel «Zutaten» im Kochmodus zeigt immer die ganze Liste. Meist will man aber nur wissen, wieviel von dem, was dieser Schritt verlangt. Eine reine Funktion, die Zutatennamen im Schrittext wiederfindet (Wortstamm-Vergleich reicht), blendet die Treffer direkt unter dem Schritt ein – das Panel mit allen bleibt als Rückfall.

Stellen: `RecipeBook.tsx:677 (Zutaten-Panel)`, `neu in src/lib/ (rein, testbar)`

### 143. Mehrere Zeiten im Schritt → mehrere Uhr-Knöpfe ✓ erledigt (449ee7d)

*Feinschliff · Aufwand: klein · App*

«10 Minuten köcheln, dann 20 Minuten ziehen lassen» – der Uhr-Knopf erkennt heute eine Zeit pro Schritt. `minutenImText` auf «alle Funde» erweitern und je Fund einen Knopf zeigen, beschriftet mit dem Textstück davor. Die Küchenuhren des Hubs können längst mehrere gleichzeitig.

Stellen: `app/src/lib/kochzeit.ts`, `RecipeBook.tsx:658 (Uhr-Knopf)`

### 144. Schritt auf die Küchenbox durchsagen ✓ erledigt (11afa9a)

*Feinschliff · Aufwand: klein · Hub + App*

Mit Teig an den Händen liest man schlecht. Der Hub kann bereits offline sprechen (`core/say.py`, mit Vorratsspeicher) – ein Lautsprecher-Knopf neben dem Schritt sagt ihn auf einer wählbaren Box an, dieselbe Mechanik wie die Durchsage-Aktion der Abläufe. Die Boxenwahl merkt sich die App.

Stellen: `hub/homepilot/core/say.py`, `RecipeBook.tsx:653 (cookBody)`


## Planen und einkaufen (145–147)

### 145. Portionen wandern mit in den Essensplan ✓ erledigt (11afa9a)

*lohnt sich · Aufwand: mittel · App*

«Planen» merkt sich Tag und Rezept, aber nicht die eingestellten Portionen. Kommt am Samstag Besuch, rechnet der Wocheneinkauf trotzdem mit den Portionen aus dem Rezept. Die gewählte Portionenzahl beim Planen mitspeichern (`servings` am Essensplan-Eintrag) und beim Sammel-Einkauf als Faktor verwenden – die Detailansicht kann es pro Rezept ja schon.

Stellen: `RecipeBook.tsx:1047 (planSheet)`, `FamilyScreen.tsx:531 (Essensplaner)`

### 146. Der Essensplaner zeigt das Gericht, nicht nur den Namen ✓ erledigt (11afa9a)

*lohnt sich · Aufwand: mittel · App · Darstellung*

Der Planer ist heute sieben Textzeilen. Für Einträge mit `recipe_id` liegt alles bereit: Foto, Gesamtzeit, «zuletzt gekocht». Eine kleine Rezeptkachel je Tag (Bild, Titel, Zeit), Antippen öffnet das Rezept, der heutige Tag ist hervorgehoben – dann beantwortet ein Blick aufs iPad am Kühlschrank die Frage «was gibts heute, und wie lange brauche ich?».

Stellen: `FamilyScreen.tsx:575 (Essensplaner-Ansicht)`

### 147. Brüche und Küchenrundung bei skalierten Mengen ✓ erledigt (449ee7d)

*Feinschliff · Aufwand: klein · App*

Wer von 4 auf 3 Portionen stellt, liest heute «0,75 TL» und «187,5 g». In der Küche heisst das «¾ TL» und «190 g». `scaledAmount` um gängige Brüche (½, ⅓, ¼, ¾) und eine grössenabhängige Rundung erweitern – eine reine Funktion, die sich in fünf Zeilen Test beschreiben lässt.

Stellen: `RecipeBook.tsx:113 (scaledAmount)`


## Rezepte: Darstellung und Weitergabe (148–151)

### 148. Rezept als Variante duplizieren ✓ erledigt (449ee7d)

*Feinschliff · Aufwand: klein · App*

«Lasagne, aber vegetarisch» beginnt heute mit dem Neu-Erfassen des ganzen Rezepts. Ein «Als Variante kopieren» in der Detailansicht legt eine Kopie mit Zusatz im Titel an und öffnet sie im Formular – dieselbe Überlegung, aus der bei den Abläufen der Kopie-Knopf entstanden ist («sechs fast gleiche Taster-Abläufe tippt niemand»).

Stellen: `RecipeBook.tsx:828 (Detail-Kopfknöpfe)`

### 149. Rezept teilen – als sauber formatierter Text ✓ erledigt (449ee7d)

*Feinschliff · Aufwand: klein · App*

«Schickst du mir das Rezept?» endet heute in Screenshots. Ein Teilen-Knopf, der Titel, Zutaten (in den aktuell eingestellten Portionen!) und Schritte als Text ins Teilen-Blatt des Systems gibt – WhatsApp, Mail, Notizen. Die Textform ist eine reine Funktion und damit testbar.

Stellen: `RecipeBook.tsx (RecipeDetail)`, `React Native Share API`

### 150. Kachel-Raster: Spaltenzahl nach Breite statt fix zwei ✓ erledigt (449ee7d)

*lohnt sich · Aufwand: klein · App · Darstellung*

Das Raster steht fest auf zwei Spalten – auf dem iPad quer werden die Kacheln damit handtellergross und acht Rezepte füllen den Schirm. Die Spaltenzahl aus der gemessenen Breite ableiten (~240 Punkte je Kachel: iPhone 2, iPad hoch 3, iPad quer 4). Die Breitenmessung existiert schon, es ändert sich eine Zeile Arithmetik.

Stellen: `RecipeBook.tsx:1194 (columns = 2)`

### 151. Kochmodus im Querformat: Zutaten links, Schritt rechts ✓ erledigt (11afa9a)

*Feinschliff · Aufwand: mittel · App · Darstellung*

Auf dem iPad in der Küche – dem wahrscheinlichsten Kochgerät – nutzt der Kochmodus quer nur die Mitte des Bildschirms. Zweispaltig wird er besser: links die Zutatenliste dauerhaft sichtbar (mit den Haken aus Punkt 141), rechts der grosse Schritt mit Uhr-Knopf. Hochkant bleibt alles wie es ist.

Stellen: `RecipeBook.tsx:534 (CookMode)`


## Abläufe: was der Editor noch nicht kann (152–159)

### 152. Und/Oder-Gruppen im Editor bauen können ✓ erledigt (0ef613f)

*lohnt sich · Aufwand: gross · App*

Der Hub versteht geschachtelte Bedingungsgruppen, und der Editor bewahrt sie beim Öffnen brav auf (`extraConditions`) – bauen kann er sie aber nicht. «Nur wenn dunkel und (jemand zuhause oder Gast-Modus)» erfordert heute die config.yaml. Eine Schachtelungsebene im Editor genügt für praktisch alle Fälle: eine Gruppe mit eigenem alle/eine-Schalter unter den normalen Bedingungen.

Stellen: `automations/entwurf.ts:445 (extraConditions)`, `hub: core/automation.py (group)`

### 153. Kalender-Auslöser: «wenn ein Termin ‹…› beginnt» ✓ erledigt (0ef613f)

*lohnt sich · Aufwand: mittel · Hub + App*

Der Kalender ist angebunden, aber Abläufe können ihn nicht hören. Ein Auslöser «Termin beginnt/endet, dessen Titel ein Wort enthält» macht daraus: Grünabfuhr-Erinnerung am Vorabend, «Ferien»-Termin schaltet die Anwesenheitssimulation scharf, «Besuch» heizt das Gästezimmer. Der Hub pollt den Kalender ohnehin schon.

Stellen: `hub/homepilot/integrations/google_calendar.py`, `core/automation.py (Trigger)`

### 154. Bedingung «kein Feiertag» ✓ erledigt (643b74f)

*Feinschliff · Aufwand: klein · Hub + App*

Die Wochentags-Bedingung kennt Montag bis Sonntag, aber nicht Auffahrt. «Morgens saugen, werktags» läuft darum auch am 1. August. Die Luzerner Feiertage sind offline berechenbar (Ostern-Formel plus feste Tage) – eine reine, testbare Funktion und ein Häkchen «ausser an Feiertagen» neben den Wochentagen.

Stellen: `core/automation.py (Zeit-Bedingung, weekdays)`, `neu: core/feiertage.py (rein)`

### 155. Zufalls-Versatz für Zeit- und Sonnen-Auslöser ✓ erledigt (643b74f)

*lohnt sich · Aufwand: klein · Hub + App*

Storen, die 365 Tage im Jahr sekundengleich fahren, erzählen jedem Beobachter: Hier wohnt eine Zeitschaltuhr. Ein Feld «± Minuten zufällig» am Zeit- und Sonnen-Auslöser würfelt den Zeitpunkt jeden Tag neu innerhalb des Fensters. Zugleich die halbe Miete für Punkt 156.

Stellen: `core/automation.py:565 (Zeit-Auslöser)`, `automations/entwurf.ts (TriggerDraft)`

### 156. Vorlage «Ferienmodus»: Anwesenheit simulieren ✓ erledigt (0ef613f)

*lohnt sich · Aufwand: mittel · App*

Der Klassiker, der noch fehlt: Wenn tagelang niemand zuhause ist, abends ein, zwei Lichter mit Zufalls-Versatz an und später wieder aus – Wohnzimmer und ein Zimmer, nicht die ganze Etage. Als Vorlage aus dem Gerätebestand gebaut (Anwesenheit + Lichter sind ja bekannt), mit Punkt 155 als Zutat. Dazu passt der «Ferien»-Termin aus Punkt 153 als Alternativ-Auslöser.

Stellen: `automations/vorlagen.ts (buildTemplates)`

### 157. Schritt «über n Minuten dimmen» – auch als Aufwachlicht ✓ erledigt (0ef613f)

*Feinschliff · Aufwand: mittel · Hub + App*

Es gibt «schalten» und «warten», aber kein «weich». Ein Schritt, der eine Lampe über eine Spanne von Helligkeit A nach B fährt (der Hub rechnet die Zwischenschritte, Hue kann Helligkeit setzen), macht zwei Dinge möglich: Licht, das abends im Kinderzimmer über zehn Minuten ausglimmt statt zu knipsen – und das Aufwachlicht eine halbe Stunde vor dem Wecker.

Stellen: `core/automation.py:1464 (Schritt-Arten)`, `integrations/hue.py:196 (brightness)`

### 158. Nachricht an eine bestimmte Person schicken ✓ erledigt (643b74f)

*lohnt sich · Aufwand: klein · App*

Der Hub kann es längst: Die Nachricht-Aktion kennt ein `to` (alle, eine Rolle, ein Name). Der Editor bietet es bloss nicht an – jede Ablauf-Push geht an alle. Eine Empfänger-Auswahl im Nachricht-Schritt, und «Waschmaschine fertig» piepst nur noch bei dem, der sie ausräumt.

Stellen: `core/automation.py:21 (notify, to?)`, `automations/felder.tsx (Nachricht-Schritt)`

### 159. «Aus bis morgen» statt nur aus ✓ erledigt (643b74f)

*lohnt sich · Aufwand: klein · Hub + App*

Heute Abend soll das Bewegungslicht im Flur schweigen (Gäste schlafen dort) – also schaltet man den Ablauf aus. Und vergisst ihn wieder einzuschalten; drei Wochen später wundert man sich im Dunkeln. Neben dem Aus-Schalter ein «aus bis morgen früh» (`disabled_until`), das sich selbst wieder scharf macht. In der Liste steht solange «aus bis 06:00».

Stellen: `core/automation.py (enabled)`, `AutomationsScreen.tsx:479`


## Abläufe: sehen, was passiert (160–164)

### 160. Der Lauf-Verlauf zeigt die Schritte, nicht nur das Ergebnis ✓ erledigt (0ef613f)

*tut weh · Aufwand: mittel · Hub + App*

Der Verlauf sagt heute «gelaufen» oder «Bedingung nicht erfüllt» – aber wenn ein Lauf mittendrin scheitert, steht da nur eine Fehlerzeile. Welcher Schritt hing? Ist das «warte bis» abgelaufen, oder hat das Gerät den Befehl abgelehnt? Je Lauf die Schritte mit Ausgang aufzeichnen (ausgeführt / gewartet n s / Zeitüberschreitung / Fehler) und im aufgeklappten Verlauf als kleine Zeitleiste zeigen. Das ist die Antwort auf die häufigste Ablauf-Frage überhaupt: «Warum hat es nicht…?»

Stellen: `core/automation.py:1322 (_note)`, `AutomationsScreen.tsx:494 (Lauf-Verlauf)`

### 161. «Nächste Ausführung: heute 21:12» in der Zeile ✓ erledigt (643b74f)

*lohnt sich · Aufwand: klein · Hub + App*

Bei Zeit-, Sonnen- und Intervall-Auslösern weiss der Hub auf die Minute, wann es das nächste Mal so weit ist – er rechnet es für die eigene Warteliste ja aus. Diese Zahl in die Ablauf-Liste stellen («heute 21:12», «Mo 09:00») macht auf einen Blick sichtbar, ob der Sonnenuntergangs-Versatz das tut, was man meinte.

Stellen: `core/automation.py:565 (Fälligkeit)`, `AutomationsScreen.tsx (Listenzeile)`

### 162. Die Ablauf-Liste suchen und gruppieren ✓ erledigt (0ef613f)

*lohnt sich · Aufwand: mittel · App · Darstellung*

Beim Umsetzen zeigte sich: Suchfeld und Gruppierung (nach Kategorie) gab es bereits – dieser Punkt war halb erfüllt, bevor er geschrieben war. Geliefert ist die fehlende Hälfte: ein Symbol je Auslöserart (Uhr, Sonne, Bewegung, Termin, Messwert …) am Zeilenanfang, damit die Liste auf einen Blick sagt, worauf jeder Ablauf hört.

Stellen: `AutomationsScreen.tsx (Liste)`

### 163. Tagesband: was das Haus heute vorhat ✓ erledigt (0ef613f)

*Feinschliff · Aufwand: mittel · App · Darstellung*

Alle zeitgesteuerten Abläufe des heutigen Tages auf einer Leiste – 07:10 Storen auf, 09:00 saugen, 21:38 Storen zu (Sonnenuntergang + Versatz), dazu die schon gelaufenen als Häkchen. Eine Ansicht über der Ablauf-Liste, gebaut aus denselben Fälligkeits-Daten wie Punkt 161. Beantwortet «was macht das Haus heute noch?» ohne jeden Ablauf einzeln zu öffnen.

Stellen: `AutomationsScreen.tsx`, `core/automation.py (Fälligkeiten)`

### 164. Einen einzelnen Schritt ausführen – nicht den ganzen Ablauf ✓ erledigt (643b74f)

*Feinschliff · Aufwand: klein · Hub + App*

Der Probelauf zählt auf, was passieren würde; der Testlauf führt alles aus. Dazwischen fehlt etwas: Beim Einrichten will man oft nur wissen, ob Schritt drei – die Durchsage, das Kamerabild in der Nachricht – so ankommt wie gedacht. Ein «▶» je Schritt im Editor, der genau diesen einen ausführt, erspart es, für jede Formulierungsprobe die Storen mitfahren zu lassen.

Stellen: `automations/editor.tsx (Schrittliste)`, `hub: Route je Schritt`



# Teil IV: Familie & Haushalt (165–221)

## Familienseite (165–171 · 204–206)

### 165. Die Familienseite muss ohne Netz lesbar sein ✓ erledigt

*tut weh · Aufwand: mittel · App*

Der Geräte-Bildschirm legt seinen Stand im Gerät ab (`useHub` schreibt die Entitäten in den AsyncStorage) – die Familienseite nicht. Wer im Ladenkeller, im Zug oder bei schwachem WLAN die Einkaufsliste öffnet, sieht nichts. Dieselbe Mechanik hier: beim Laden zwischenspeichern, beim Öffnen zuerst den gespeicherten Stand zeigen und dann still auffrischen. Mit einer ehrlichen Zeile «Stand von 14:12, keine Verbindung».

Stellen: `app/src/screens/FamilyScreen.tsx`, `Vorbild: hooks/useHub.ts:114`

### 166. Eine Suche über alle Listen ✓ erledigt

*lohnt sich · Aufwand: mittel · App*

Die Seite hat siebzehn Module. «Wo stand nochmal die Nummer vom Kaminfeger?» heisst heute: Kontakte öffnen, suchen, zurück, Dokumentsafe öffnen, suchen. Ein Suchfeld über der Kachel-Übersicht, das quer durch Aufgaben, Einkauf, Kontakte, Rezepte, Dokumente und Notizen sucht und die Treffer nach Modul gruppiert – Antippen springt an die Stelle.

Stellen: `FamilyScreen.tsx (Kachel-Übersicht)`

### 167. Ein Papierkorb für die Familienlisten ✓ erledigt

*lohnt sich · Aufwand: mittel · Hub + App*

Abläufe und Szenen haben einen (30 Tage, `core/trash.py`), die Familienlisten nicht: Ein Fehlgriff neben dem Häkchen löscht die Aufgabe, das Rezept, den Kontakt – endgültig. Dieselbe Ablage auch für `/api/family/{liste}`, mit «Rückgängig» direkt nach dem Löschen.

Stellen: `hub/homepilot/core/trash.py`, `api/routes/family.py (family_delete)`

### 168. Was ist neu, seit ich zuletzt hingeschaut habe? ✓ erledigt

*Feinschliff · Aufwand: klein · App*

Jeder Eintrag trägt `author` und `created` – genutzt wird das kaum. Ein kleiner Punkt auf der Modul-Kachel, wenn dort seit dem letzten Besuch etwas dazugekommen ist (je Person im Gerät gemerkt), und in der Liste eine leise Zeile «von Sandra, vorhin». Dann sieht man auf der Übersicht, wo sich etwas getan hat.

Stellen: `FamilyScreen.tsx (Kacheln)`

### 169. Sicherung, die auch die Rezepte mitnimmt ✓ erledigt

*lohnt sich · Aufwand: klein · Hub*

Kontakte, Rezepte samt Fotos, das Notfallblatt, der Dokumentsafe – das alles liegt in `hub.data` und damit in genau einer Datei auf genau einem Rechner. Es gibt eine Sicherung im System-Bildschirm; was fehlt, ist ein Ausdruck, den man auch ohne HomePilot noch lesen kann: die Familiendaten als JSON und als lesbare HTML-Seite, einmal im Monat automatisch abgelegt.

Stellen: `hub/homepilot/core/persistence.py`, `api/routes/system.py (Sicherung)`

### 170. Erledigtes verschwindet von selbst ✓ erledigt

*Feinschliff · Aufwand: klein · Hub*

Abgehakte Aufgaben, erledigte Einkäufe und abgelaufene Countdowns bleiben stehen, bis jemand aufräumt – und niemand räumt auf. Eine stille Regel im Hub: Was länger als eine Woche erledigt ist, wandert in den Papierkorb (Punkt 167). Die Liste bleibt dadurch das, was sie sein soll: kurz.

Stellen: `api/routes/family.py`, `core/watchdog.py (täglicher Lauf)`

### 171. Die Familienseite am Wandpanel ✓ erledigt

*Feinschliff · Aufwand: mittel · App · Darstellung*

Am Kühlschrank hängt ein iPad, und es zeigt die Geräte. Für den Alltag interessanter wäre dort die Familie: heutige Termine, die Ämtli von heute, was es zu essen gibt, die Einkaufsliste. Eine ruhige Ansicht ohne Bedienelemente, gross genug für zwei Meter Abstand – und ohne Zugriff auf Türen und Alarm, weil am Kühlschrank jeder vorbeikommt.

Stellen: `FamilyScreen.tsx`, `Vorbild: Wandpanel-Modus`

### 204. Der Sonntagabend-Ausblick ✓ erledigt

*lohnt sich · Aufwand: klein · Hub*

Der Hub kennt die Termine der Woche, die fälligen Ämtli und die anstehenden Geburtstage – aber jeder sammelt sich das selbst zusammen. Eine Push am Sonntagabend («Diese Woche: 3 Termine, Grüngut am Dienstag, Livia hat am Freitag Geburtstag») kommt genau dann, wenn man die Woche ohnehin im Kopf durchgeht. Der Wächter hat den täglichen Lauf, die Push-Kategorien gibt es – es fehlt nur das Zusammensetzen.

Stellen: `core/watchdog.py`, `core/notifyrules.py (abschaltbar wie alle)`

### 205. Kacheln ausblenden, die niemand braucht ✓ erledigt

*lohnt sich · Aufwand: klein · App*

Siebzehn Module, und die Reihenfolge lässt sich schon ziehen – aber wer keine Medikamente verwaltet und keine Packlisten führt, scrollt trotzdem jeden Tag daran vorbei. Ein «Ausblenden» im selben Ordnen-Modus (pro Person, wie die Reihenfolge), mit einer Zeile «3 ausgeblendete anzeigen» am Ende – nichts ist weg, es steht nur nicht mehr im Weg.

Stellen: `FamilyScreen.tsx (moduleOrder)`

### 206. Die Pinnwand kann keine Bilder ✓ erledigt

*Feinschliff · Aufwand: klein · App*

Was wirklich an einer Pinnwand hängt, sind selten Sätze: der Elternbrief, der Stundenplan, die Zeichnung. Die Pinnwand hier kann nur Text. Ein Foto je Pin (dieselbe Mechanik wie beim Rezeptfoto: Kamera oder Galerie, verkleinert, als Bild in der Karte) macht sie zu dem, was der Name verspricht.

Stellen: `FamilyScreen.tsx (Pinnwand)`, `Vorbild: RecipeBook pickImage`


## Einkaufsliste (172–177 · 207–209)

### 172. Abhaken ohne Empfang – und es geht trotzdem nicht verloren ✓ erledigt

*tut weh · Aufwand: mittel · App*

Die Fortsetzung von 165 und der eigentliche Fall im Laden: Jedes Häkchen ist heute ein sofortiger Aufruf an den Hub. Ohne Netz passiert nichts – oder schlimmer, es sieht aus, als wäre es passiert. Änderungen im Gerät sammeln und nachsenden, sobald der Hub wieder da ist, mit einer Zeile «3 Änderungen warten». Ohne das ist die Liste im Laden Zierde.

Stellen: `FamilyScreen.tsx (update/add/remove)`

### 173. Einkaufs-Modus: grosse Zeilen, wacher Bildschirm ✓ erledigt

*lohnt sich · Aufwand: klein · App · Darstellung*

Im Laden hält man das Telefon in einer Hand, in der anderen den Wagen. Ein Knopf «Ich bin im Laden» schaltet auf grosse Zeilen mit grosser Trefferfläche, hält den Bildschirm wach (wie der Kochmodus), blendet Erledigtes aus und zeigt oben, wie viel noch fehlt. Ein zweites Tippen beendet ihn.

Stellen: `FamilyScreen.tsx (Einkaufsliste)`, `Vorbild: RecipeBook CookMode`

### 174. Derselbe Posten zweimal – einmal zählen ✓ erledigt

*lohnt sich · Aufwand: klein · App*

Zwei Menschen tragen unabhängig «Milch» ein, und im Laden steht sie zweimal auf der Liste. `mengeUndName` und `mitMenge` gibt es schon; was fehlt, ist der Griff beim Eintragen: Steht der Posten bereits drauf, wird die Menge erhöht («2 Milch») statt eine zweite Zeile angelegt – mit einem Hinweis, der sich rückgängig machen lässt.

Stellen: `src/lib/einkauf.ts:166 (mengeUndName)`, `findeArtikel`

### 175. Posten einem Laden zuordnen ✓ erledigt

*lohnt sich · Aufwand: mittel · App*

Die Läden kennen ihre Gangfolge, aber jeder Posten steht in einer einzigen Liste. Der Käse vom Hofladen und die Schrauben aus dem Baumarkt stehen zwischen der Migros-Ware. Ein Laden-Feld je Posten (leer = überall), dazu ein Filter oben: «Migros (12)», «Baumarkt (2)». Wer im Baumarkt steht, sieht dann zwei Zeilen statt vierzehn.

Stellen: `src/lib/einkauf.ts (Shop, groupForShop)`

### 176. Was jede Woche fehlt, schlägt sich selbst vor ✓ erledigt

*Feinschliff · Aufwand: mittel · Hub + App*

Die Standardartikel muss man von Hand pflegen. Der Hub weiss es besser: Er sieht seit Monaten, was wie oft auf der Liste landete. «Milch stand zuletzt vor 9 Tagen drauf, sonst alle 7» ist ein brauchbarer Vorschlag beim Öffnen der leeren Liste – als Chip zum Antippen, nicht als automatischer Eintrag.

Stellen: `hub: shopping_known`, `lib/einkauf.ts (artikelVorschlaege)`

### 177. Die Liste teilen, ohne die App zu verlangen ✓ erledigt

*Feinschliff · Aufwand: klein · App*

Wer schnell jemanden bittet, unterwegs etwas mitzubringen, schickt heute ein Foto vom Bildschirm. Ein Teilen-Knopf, der die offenen Posten als Text ins Teilen-Blatt gibt (nach Gang sortiert) – dieselbe Mechanik wie beim Rezept-Teilen aus Punkt 149.

Stellen: `Vorbild: lib/rezepttext.ts`

### 207. Menge am Posten, ohne zu tippen ✓ erledigt

*lohnt sich · Aufwand: klein · App*

«2 Milch» wird heute erfasst, indem man den Text bearbeitet. Ein langer Druck auf den Posten könnte ein kleines +/– einblenden: einmal drücken, aus «Milch» wird «2 Milch», nochmal «3 Milch». Die reinen Helfer dafür (`mengeUndName`, `mitMenge`) liegen längst bereit – es fehlt nur der Griff.

Stellen: `src/lib/einkauf.ts:166`, `FamilyScreen.tsx (CheckRow)`

### 208. Woher kommt dieser Posten? ✓ erledigt

*lohnt sich · Aufwand: klein · App*

Der Wocheneinkauf schreibt «250 g Kapern» auf die Liste, und im Laden fragt man sich: wofür nochmal? Die Herkunft geht beim Übertragen verloren. Ein kleines «aus Lasagne» unter dem Posten (beim Sammel-Einkauf mitgespeichert), Antippen öffnet das Rezept – dann entscheidet man im Laden auch, ob es die teuren Kapern sein müssen.

Stellen: `lib/einkauf.ts (ingredientsToShopping)`, `ShoppingDraft`

### 209. Mehrere Posten in einem Zug erfassen ✓ erledigt

*Feinschliff · Aufwand: klein · App*

Nach dem Kühlschrank-Blick hat man fünf Dinge im Kopf und tippt fünfmal Feld–Plus–Feld. Das Eingabefeld sollte Kommas und Zeilenumbrüche verstehen: «Milch, Butter, 2 Zwiebeln» wird zu drei Posten, jeder mit seinem Gang. Eine reine Funktion mit fünf Zeilen Test – und das Diktieren übers Mikrofon funktioniert damit nebenbei auch.

Stellen: `family/bausteine.tsx (ShoppingAddRow)`


## Kontakte (178–182 · 210–212)

### 178. Mehr als Nummern: Mail, Adresse, Notiz ✓ erledigt

*lohnt sich · Aufwand: klein · App*

Ein Kontakt trägt heute Nummern, Foto, Rolle und Geburtstag. Was im Alltag fehlt: die Adresse (mit einem Knopf «Route», die Karten-Anbindung gibt es schon), die Mail-Adresse (der Antrag an die Gemeinde geht nicht per Telefon) und ein Notizfeld («Praxis Mi geschlossen», «klingelt es zweimal»).

Stellen: `lib/familie.ts (nummernVon)`, `Vorbild: appleMapsRoute in TopStrip`

### 179. Aus dem Telefonbuch übernehmen statt abtippen ✓ erledigt

*lohnt sich · Aufwand: mittel · App*

Jeder Kontakt wird hier von Hand erfasst, obwohl er im Telefon längst steht – der häufigste Grund, warum die Liste dünn bleibt. Mit `expo-contacts` öffnet ein Knopf die Auswahl des Systems, und Name, Nummer und Foto kommen mit. Die Rolle vergibt man danach in zwei Tipps.

Stellen: `ContactForm in family/bausteine.tsx`, `neu: expo-contacts`

### 180. Geburtstage, an die rechtzeitig erinnert wird ✓ erledigt

*Feinschliff · Aufwand: klein · Hub*

Das Geburtstagsdatum steht am Kontakt und erscheint auf der Startseite («in 12 Tagen»). Was fehlt, ist der Anstoss, der etwas auslöst: eine Push drei Tage vorher – Zeit genug für ein Geschenk – und, wer mag, ein Eintrag im Kalender. Der Wächter macht ohnehin einen täglichen Lauf.

Stellen: `hub/homepilot/core/watchdog.py`, `daysUntilBirthday in bausteine.tsx`

### 181. Einen Kontakt weitergeben ✓ erledigt

*Feinschliff · Aufwand: klein · App*

«Schick mir die Nummer der Kinderärztin» endet in einem abgetippten Zettel. Ein Teilen-Knopf, der den Kontakt als vCard ins Teilen-Blatt gibt – dann landet er beim Empfänger direkt im Telefonbuch, statt in einem Chat zu versanden.

Stellen: `FamilyScreen.tsx (Kontakt-Karte)`

### 182. Nummern altern – und niemand merkt es ✓ erledigt

*Feinschliff · Aufwand: klein · App*

Das Notfallblatt hat eine jährliche Prüfung (`notfallUeberfaellig`), die Kontakte nicht. Dieselbe leise Frage auch dort: Wer seit zwei Jahren unangetastet ist, bekommt ein «stimmt das noch?» – ein Tipp bestätigt, ein zweiter öffnet zum Ändern. Eine falsche Nummer merkt man sonst genau dann, wenn man sie braucht.

Stellen: `lib/familie.ts:161 (geprueftVor)`

### 210. «Jetzt geöffnet» neben der Nummer ✓ erledigt

*Feinschliff · Aufwand: klein · App*

Bei der Praxis, der Apotheke und dem Coiffeur ruft man an – und landet mittwochs auf dem Band. Ein Öffnungszeiten-Feld am Kontakt und eine reine, testbare Funktion, die daraus «jetzt geöffnet · bis 18:30» oder «öffnet Mo 08:00» macht. Keine Anbindung an irgendein Verzeichnis: Was man einmal einträgt, stimmt für die fünf Nummern, die zählen.

Stellen: `lib/familie.ts (neu, rein)`, `FamilyScreen.tsx (Kontakt-Karte)`

### 211. «Zuletzt kontaktiert» schreibt sich selbst ✓ erledigt

*Feinschliff · Aufwand: klein · App*

Punkt 182 fragt «stimmt die Nummer noch?» – die Antwort kennt die App zur Hälfte selbst: Wer auf Anrufen tippt, hat den Kontakt benutzt. Den Zeitpunkt still am Kontakt vermerken; was oft gebraucht wird, gilt als gepflegt, und die Alters-Frage stellt sich nur bei dem, was wirklich brachliegt.

Stellen: `FamilyScreen.tsx (tel:-Links)`, `ergänzt Punkt 182`

### 212. Die drei wichtigsten zuoberst ✓ erledigt

*Feinschliff · Aufwand: klein · App*

Die Liste sortiert nach Rollen – aber angerufen werden immer dieselben drei. Ein Stern am Kontakt (wie im Rezeptbuch) hebt ihn in eine Schnellwahl-Reihe über der Liste: grosse runde Foto-Knöpfe, ein Tipp wählt. Zusammen mit 211 könnte die Reihe sich sogar selbst füllen.

Stellen: `FamilyScreen.tsx (Kontakte)`, `Vorbild: favorite im Rezeptbuch`


## Babysitter (183–187 · 213–215)

### 183. Der grosse Knopf: «Eltern anrufen» ✓ erledigt

*tut weh · Aufwand: klein · App + Hub*

Die Babysitter-Ansicht zeigt Notrufnummern und die freigegebenen Kontakte – aber die eine Nummer, die zuerst gewählt wird, steht zwischen den anderen. Ganz oben ein grosser Knopf, der beide Eltern nacheinander versucht (und bei Nichterreichen die hinterlegte Zweitperson), plus ein zweiter «Kurz melden», der eine Push aufs Eltern-Telefon schickt, ohne dass jemand mitten im Kino klingelt.

Stellen: `FamilyScreen.tsx (Babysitter-Ansicht)`, `lib/familie.ts (fuerBabysitter)`

### 184. Sehen, was der Babysitter sieht ✓ erledigt

*lohnt sich · Aufwand: klein · App*

Der Zugang gibt Licht und Familie frei – ob das Blatt am Abend wirklich vollständig ist, merkt man erst, wenn angerufen wird. Ein Knopf «Vorschau: so sieht es der Babysitter», der die Ansicht mit dessen Rechten zeigt, macht die Lücken vorher sichtbar («keine Nummer hinterlegt», «WLAN fehlt»).

Stellen: `lib/familie.ts (BABYSITTER_FEATURES)`

### 185. Der Zugang meldet sich ab ✓ erledigt

*lohnt sich · Aufwand: klein · Hub + App*

Der Zugang läuft zur eingestellten Stunde ab – still. Zwei Nachrichten machen daraus etwas Verlässliches: an die Eltern «Babysitter-Zugang ist abgelaufen» und an den Babysitter kurz vorher «dein Zugang endet um 23:00». Und wenn es später wird: ein Knopf «noch eine Stunde», statt den Zugang neu anzulegen.

Stellen: `lib/familie.ts:248 (babysitterZugang)`, `hub: Gast-Ablauf`

### 186. Ein Abendprotokoll in drei Tippern ✓ erledigt

*Feinschliff · Aufwand: klein · App*

«Wann ist sie eingeschlafen? Hat er gegessen?» wird am Türrahmen gefragt und halb vergessen. Ein paar vorgefertigte Zeilen in der Babysitter-Ansicht (Znacht ✓, eingeschlafen 20:15, einmal aufgewacht), die als kurze Notiz stehen bleiben – für die Eltern beim Heimkommen und fürs nächste Mal.

Stellen: `FamilyScreen.tsx (Babysitter-Ansicht)`

### 187. Mehrere Babysitter, jeder mit eigenem Zugang ✓ erledigt

*Feinschliff · Aufwand: mittel · Hub + App*

Es gibt genau einen Benutzer «Babysitter» (`BABYSITTER_USER`), den sich alle teilen. Solange es eine Person ist, geht das; bei Nachbarin, Göttikind und Grosseltern steht im Zugriffsprotokoll dieselbe Zeile für drei Menschen. Je Person ein Zugang, dieselbe Freigabe – dann sieht man auch, wer wann da war.

Stellen: `lib/familie.ts:229 (BABYSITTER_USER)`, `hub/homepilot/core/users.py`

### 213. Die Hausadresse gehört aufs Blatt ✓ erledigt

*tut weh · Aufwand: klein · Hub + App*

Wer 144 wählt, muss als Erstes sagen, WO er ist – und genau das weiss ein Babysitter in einem fremden Haus oft nicht auswendig. Die Adresse steht heute nirgends: nicht im Abend-Formular, nicht auf dem Blatt. Ein Feld in der Hub-Konfiguration (einmal erfasst), gross über den Notrufnummern – auch für das eigene Notfallblatt richtig.

Stellen: `lib/familie.ts (ABEND_FELDER, notfallText)`, `hub: config location`

### 214. Die Abendroutine der Kinder steht schon im System ✓ erledigt

*lohnt sich · Aufwand: klein · App*

Im Routinen-Modul ist der Abendablauf der Kinder erfasst – und im Abend-Formular für den Babysitter tippt man ihn unter «Ins Bett um» noch einmal ab. Die passende Routine auf dem Babysitter-Blatt einblenden (Zähne, Geschichte, Licht aus um 19:30), dann ist das Blatt so genau wie das, was die Familie selbst lebt.

Stellen: `FamilyScreen.tsx (Babysitter + routines)`

### 215. Wenn es klingelt, sieht der Babysitter nichts ✓ erledigt

*lohnt sich · Aufwand: mittel · App + Hub*

Das Klingel-Vollbild mit Kamerabild wohnt auf der Startseite – die der Babysitter-Zugang bewusst nicht umfasst. Ergebnis: Es klingelt, und die fremde Person im Haus kann nur raten. Das Vollbild (Bild und Wegwischen, ohne Türöffner!) auch im Babysitter-Umfang zeigen: sehen, wer da ist, ist Sicherheit – öffnen bleibt Sache der Familie.

Stellen: `DashboardScreen.tsx (Türklingel-Vollbild)`, `lib/familie.ts (BABYSITTER_FEATURES)`


## Rezeptbuch (188–193 · 216–218)

### 188. Grossmutters Rezept abfotografieren ✓ erledigt

*lohnt sich · Aufwand: klein · App*

Der Link-Import (136) deckt das Netz ab. Was er nicht deckt: die handgeschriebene Karte im Holzkasten. Ein zweites Foto am Rezept – nicht als Titelbild, sondern als «Original» – bewahrt die Handschrift, und die Zutaten tippt man in Ruhe daneben ab. Zum Kochen ist es dann egal, welcher Teil zuerst da war.

Stellen: `RecipeBook.tsx (RecipeForm)`

### 189. Weiterblättern, ohne den Bildschirm zu treffen ✓ erledigt

*lohnt sich · Aufwand: klein · App · Darstellung*

Im Kochmodus hat man Teig an den Händen – und muss trotzdem einen Knopf am unteren Rand treffen. Die ganze rechte Bildschirmhälfte als «Weiter» und die linke als «Zurück» (Wischen zusätzlich), mit den bestehenden Knöpfen als sichtbarem Hinweis. Ein Knöchel genügt dann.

Stellen: `RecipeBook.tsx (CookMode)`

### 190. Wie war es beim letzten Mal? ✓ erledigt

*Feinschliff · Aufwand: mittel · App*

Das Notizfeld ist eines für alle und wird überschrieben. Aus einem gekochten Rezept wird aber über Jahre ein besseres: «zu salzig» (Mai), «180° statt 200°» (Juli), «Kinder mochten die Kapern nicht». Nach dem «Fertig ✓» im Kochmodus eine kurze Frage, die eine datierte Zeile anlegt – und in der Detailansicht stehen sie untereinander wie ein Kochtagebuch.

Stellen: `RecipeBook.tsx (onCooked, notes)`

### 191. Ein Rezept auf Papier ✓ erledigt

*Feinschliff · Aufwand: klein · App*

Manchmal will man das Blatt neben den Herd legen, statt das iPad in die Küche zu tragen – und beim Verschenken eines Familienrezepts erst recht. Eine druckbare Seite (Titel, Portionen, Zutaten, Schritte, ohne App-Beiwerk) über `expo-print`: als PDF teilen oder direkt drucken.

Stellen: `lib/rezepttext.ts (Textform steht schon)`

### 192. Was koche ich aus dem, was da ist? ✓ erledigt

*Feinschliff · Aufwand: mittel · App*

Der Vorschlag aus Punkt 139 fragt nach dem Kalender, nicht nach dem Kühlschrank. Ein Gegenstück: zwei, drei Zutaten antippen («Hackfleisch, Rahm») und sehen, welche Rezepte damit auskommen – samt der ehrlichen Angabe, was noch fehlt («ohne Tomatenpüree»). Die Zutatensuche gibt es bereits, ihr fehlt nur die Umkehrung.

Stellen: `RecipeBook.tsx (matchesSearch)`, `neu in src/lib/`

### 193. Rezepte mit Fotos brauchen einen eigenen Weg ✓ erledigt

*Feinschliff · Aufwand: klein · Hub + App*

Elf Rezepte mit Bildern sind gut ein Megabyte, und alle liegen in `hub.data` – bei jedem Öffnen der Familienseite geht das komplett über die Leitung. Bei fünfzig Rezepten wird das spürbar. Die Bilder gehören neben die Daten (eine Datei je Rezept, ausgeliefert unter `/api/recipes/{id}/bild`), damit der Browser sie zwischenspeichern kann.

Stellen: `api/routes/family.py`, `Vorbild: api/routes/passes.py`

### 216. Kategorien einmal aufräumen ✓ erledigt

*lohnt sich · Aufwand: klein · App*

Der Import aus der alten App brachte «dinner», «drink» und «dessert» mit, von Hand entstand daneben Deutsches – die Filterleiste zeigt beide Welten. Die Chips aus Punkt 137 verhindern Neues, heilen aber den Bestand nicht. Ein «Kategorie umbenennen» (dinner → Znacht), das alle betroffenen Rezepte in einem Zug umschreibt – dieselbe Überlegung wie beim Geräte-Ersetzen.

Stellen: `RecipeBook.tsx (categories)`, `Vorbild: core/replace.py`

### 217. Das Rezept merkt sich deine Portionen ✓ erledigt

*Feinschliff · Aufwand: klein · App*

Das Rezept steht auf 4, gekocht wird immer für 6 – und bei jedem Öffnen stellt man wieder um. Die zuletzt gewählte Portionenzahl je Rezept im Gerät merken und beim nächsten Öffnen vorwählen. Drei Zeilen AsyncStorage, jeden Tag einen Handgriff weniger.

Stellen: `RecipeBook.tsx (RecipeDetail, servings)`

### 218. Der Wochenplan füttert «zuletzt gekocht» ✓ erledigt

*lohnt sich · Aufwand: klein · Hub*

«Zuletzt gekocht» entsteht heute nur, wer den Kochmodus bis zum Fertig-Haken durchläuft – die Lasagne, die man auswendig kann, zählt nie. Dabei weiss es der Plan: Stand ein Gericht am Dienstag im Wochenplan und der Dienstag ist vorbei, war es dran. Den Stempel (samt Zähler) daraus ableiten – dann stimmen auch die Vorschläge aus Punkt 139 und die «Klassiker»-Sortierung.

Stellen: `core/watchdog.py (täglicher Lauf)`, `family_meals → recipes`


## Ortung und Anwesenheit (194–203 · 219–221)

### 194. Die App soll selbst merken, wann jemand kommt ✓ erledigt

*tut weh · Aufwand: gross · App*

Heute meldet nicht die App den Ortswechsel, sondern ein iOS-Kurzbefehl, den jede Person einmal von Hand baut – und der still stirbt, wenn jemand ein neues Telefon einrichtet. Die App weiss vom Standort gar nichts (`expo-location` ist nicht einmal installiert). Eingebautes Zonen-Überwachen nimmt die Bastelei weg: einmal einrichten, danach meldet jedes Telefon von selbst. Ehrlich zu den Kosten: Das braucht einen eigenen App-Build, die Berechtigung «Standort immer» und eine gute Begründung im Dialog. Und es muss Region Monitoring sein, kein laufendes GPS – sonst ist der Akku am Nachmittag leer, und die Ortung wird abgeschaltet statt genutzt.

Stellen: `neu: expo-location (Region Monitoring)`, `hub: /api/presence/geofence steht schon`

### 195. Eine Zone ist heute nur ein Name ✓ erledigt

*lohnt sich · Aufwand: klein · Hub*

In der Konfiguration steht je Person eine Zone mit `id` und `name` – wo dieser Ort liegt, weiss der Hub nicht. Das genügt, solange jedes Telefon seine Zone selbst kennt, und ist genau der Grund, warum jede Person alles neu einrichten muss. Zonen mit Koordinaten und Radius im Hub («Zuhause», «Schule», 150 m) sind die Voraussetzung für Punkt 194: Dann holt sich jedes Gerät dieselben Zonen, und eine geänderte Adresse ändert man einmal.

Stellen: `hub/homepilot/integrations/geofence.py (parse_zones)`

### 196. «Wer ist da?» gehört auf die Familienseite ✓ erledigt

*tut weh · Aufwand: klein · App*

Die Anwesenheit steht heute als Gerätekachel zwischen Lampen und Storen – dabei ist sie die meistgestellte Frage im Haushalt. Eine ruhige Zeile zuoberst auf der Familienseite: wer zuhause ist, wer unterwegs, und seit wann. Ohne Karte, ohne Meterangaben: «Sandra zuhause · Stefan unterwegs seit 14:20» beantwortet, was man wissen will.

Stellen: `FamilyScreen.tsx`, `geofence.* und unifi.anyone_home`

### 197. Geortet zu werden muss man sehen – und aussetzen können ✓ erledigt

*tut weh · Aufwand: klein · App + Hub*

Sobald die App selbst ortet (194), ändert sich die Frage: Nicht «geht das technisch», sondern «weiss jeder, dass es läuft». Drei Dinge gehören zusammen: eine Zeile im eigenen Profil, die zeigt, dass die eigene Ortung aktiv ist und wer sie sieht; ein Schalter «Ortung pausieren» (2 Stunden / bis morgen), der auch wirklich pausiert statt nur zu verstecken; und Gäste, die grundsätzlich nie geortet werden. Ein Familiensystem, dem man beim Orten nicht zusehen kann, wird abgeschaltet – zu Recht.

Stellen: `UsersScreen (Profil)`, `hub: users.py (Rollen, Gäste)`

### 198. Mehr Orte als «zuhause» und «weg» ✓ erledigt

*lohnt sich · Aufwand: mittel · Hub + App*

Eine Zone je Person kennt nur zwei Zustände. Der Alltag hat mehr: Schule, Arbeit, Turnhalle, bei den Grosseltern. Mit mehreren Zonen (Punkt 195) wird aus dem Zustand ein Ortsname – «Livia: Schule» – und Abläufe können darauf hören («wenn Livia die Schule verlässt, Nachricht an Sandra»). Die Ablauf-Auslöser gibt es bereits, sie kennen nur noch keine zweite Zone.

Stellen: `integrations/geofence.py`, `automations/entwurf.ts (kind: geofence)`

### 199. «Livia ist angekommen» ✓ erledigt

*lohnt sich · Aufwand: klein · App (Vorlage)*

Der Fall, für den Familien so etwas überhaupt einrichten: Das Kind ist von der Schule heimgekommen – oder eben noch nicht. Eine Nachricht an die Eltern beim Betreten einer Zone, wahlweise nur zu bestimmten Zeiten (werktags 15–18 Uhr), damit nicht jede Heimkehr piepst. Und die stille Umkehrung, die man erst schätzt, wenn sie fehlt: «um 17:30 immer noch nicht zuhause».

Stellen: `automations/vorlagen.ts`, `Auslöser «Ort» gibt es schon`

### 200. WLAN und Standort widersprechen sich ✓ erledigt

*lohnt sich · Aufwand: mittel · Hub*

Es gibt zwei Quellen für dieselbe Frage: die WLAN-Anmeldung über UniFi und den Geofence. Sie sind unterschiedlich schnell und unterschiedlich verlässlich – das Telefon bucht sich aus, wenn es im Garten liegt; der Geofence meldet «weg», während das Telefon längst wieder im Netz ist. Wer beides ungeprüft nebeneinander stellt, bekommt eine Alarmanlage, die scharf schaltet, während jemand im Haus ist. Eine zusammengeführte Anwesenheit je Person mit klarer Regel («WLAN schlägt Geofence, solange es frisch ist») und einer Anzeige, woher der Wert kommt.

Stellen: `integrations/unifi.py (anyone_home)`, `integrations/geofence.py`

### 201. Zehn Minuten Vorsprung statt zwei ✓ erledigt

*lohnt sich · Aufwand: mittel · Hub + App*

Der Geofence meldet den Übertritt einer Grenze – ab dann bleiben ein paar Minuten. Für die Heizung ist das knapp. Eine zweite, weite Zone («Quartier», 3 km) gibt den Vorlauf, den die Kommentare in `geofence.py` selbst als Grund nennen: Bei Betreten der weiten Zone Richtung Haus die Heizung hochfahren, bei der engen erst das Licht. Zwei Zonen genügen; eine echte Ankunftszeit aus Fahrtrichtung und Verkehr wäre viel Aufwand für wenige Minuten.

Stellen: `integrations/geofence.py (Kopfkommentar)`

### 202. Ein leerer Akku ist kein «niemand zuhause» ✓ erledigt

*tut weh · Aufwand: klein · Hub*

Meldet ein Telefon nichts mehr – Akku leer, Flugmodus, Kurzbefehl gelöscht –, bleibt der letzte Zustand für immer stehen. Steht dort «away», schaltet «Alles aus, wenn niemand da» irgendwann das Haus ab, während jemand darin sitzt. Genau dieselbe Falle wie beim Geschirrspüler, nur mit grösseren Folgen. Deshalb: Wer sich zwölf Stunden nicht gemeldet hat, gilt als «unbekannt», nicht als «weg» – und Abläufe, die auf Abwesenheit hören, laufen dann nicht.

Stellen: `integrations/geofence.py (report)`, `vgl. vzug: unfrozen_status`

### 203. Kommen und Gehen vergisst der Hub wieder ✓ erledigt

*Feinschliff · Aufwand: klein · Hub*

Sobald Zeitpunkte mitgeschrieben werden (196, 199), entsteht nebenbei ein Bewegungsprofil der Familie in `hub.data` – dieselbe Datei, die in die Sicherung wandert. Nützlich ist davon nur das Jüngste: «seit wann weg», «wann angekommen». Also von vornherein begrenzen: Ortswechsel höchstens sieben Tage behalten, danach löschen. Kein Verzicht, sondern eine Entscheidung, die man einmal trifft statt nie.

Stellen: `core/persistence.py`, `vgl. core/energy.py (HOUR_LIMIT)`

### 219. Warum steht da «weg»? Die Ortungs-Diagnose ✓ erledigt

*lohnt sich · Aufwand: klein · Hub + App*

Bei den Abläufen beantwortet /diagnose die Frage «warum schweigt der?» – für die Anwesenheit fehlt das Gegenstück. Je Person eine Zeile: wann die letzte Meldung kam, über welchen Weg (Kurzbefehl, WLAN), und ob das nach Funkstille aussieht. Der halbe Support-Fall «die Ortung spinnt» ist damit selbst zu beantworten.

Stellen: `Vorbild: automations diagnose`, `integrations/geofence.py`

### 220. Das Telefon meldet seinen Akku mit ✓ erledigt

*Feinschliff · Aufwand: klein · Hub*

Die häufigste Ursache für eine tote Ortung ist ein leeres Telefon – und das kündigt sich an. Die Meldung an /api/presence/geofence kann den Akkustand mitschicken (ein Feld mehr, der Kurzbefehl kennt ihn); unter 15 % warnt der Wächter: «Livias Telefon 12 % – die Ortung fällt gleich aus.» Passt zu 202, das den Ausfall danach ehrlich macht.

Stellen: `api/models.py (GeofenceRequest)`, `core/watchdog.py`

### 221. «Ihr seid weg – Ferienmodus?» ✓ erledigt

*Feinschliff · Aufwand: klein · Hub*

Die Anwesenheitssimulation (presence_sim, Vorlage 156) muss jemand scharf schalten – und genau das vergisst man beim Kofferpacken. Sind alle seit 24 Stunden weg und die Simulation ist aus, fragt eine einzelne Push nach: «Ferienmodus einschalten?» Eine Frage, keine Automatik – wer nur ein Wochenende weg ist, wischt sie weg.

Stellen: `integrations/presence_sim.py`, `core/watchdog.py`



# Teil V: Weiteres (ab 222)

## Nach dem Einchecken der Liste (222–)

### 222. Grundriss-Ansicht fürs Wandpanel ✓ erledigt

*Aufwand: gross · Hub + App*

Wer im Flur aufs iPad schaut, denkt nicht in einer Kachelliste, sondern
in «das Licht da hinten links». Ein Foto des Wohnungsplans mit den
Geräten als antippbaren Punkten beantwortet das direkt: antippen
schaltet, der Zustand färbt den Punkt. Einschaltbar je Gerät in den
Einstellungen beim App-Symbol; Bild und Punkte liegen auf dem Hub und
gelten für alle. Punkte werden durch Antippen gesetzt und versetzt,
bewusst ohne Ziehen – die Ziehen-Geste hat auf iOS zweimal getäuscht,
zwei Tipps kann jede Plattform.

Stellen: `hub/homepilot/core/grundriss.py`, `hub/homepilot/api/routes/grundriss.py`, `app/src/components/Grundriss.tsx`, `app/src/lib/grundriss.ts`

# Teil V: Zweite Durchsicht (224–243)

Zwanzig Punkte, wieder aus dem Code gelesen und gegen die 223
bestehenden geprüft – einiges Naheliegende fiel dabei weg, weil es
längst gebaut war (Sturmschutz für die Storen, das Nachhaken bei der
Wäsche, der Papierkorb, die Watch-App, der Monats- und
Vorjahresvergleich beim Strom).

Die letzten sieben stünden hier nicht, wenn die Abende davor glatt
gelaufen wären. Sie benennen nicht den einzelnen Fehler, sondern das
Loch, durch das er gekommen ist.

## Wärme (224–226)

Der grösste weisse Fleck: Es gibt keine Entitätsart `climate`. Der Hub
kennt Licht, Schalter, Storen, Schlösser, Sauger, Wetter – und
Temperatur nur als Messwert.

### 224. Die Heizung kann der Hub nur lesen, nicht stellen — gestrichen

*tut weh · Aufwand: gross · Hub + App*

Gestrichen im September 2026 auf Entscheid: Die Heizung bleibt aussen
vor, samt 225 und 226, die darauf aufbauen.

Die Klima-Übersicht zeigt jeden Raum mit Temperatur und Feuchte und ist
eine reine Anzeige. Einen Sollwert setzen kann im ganzen System nur der
Grill – der einzige `set_temperature`-Aufruf der App steht in der
Grillkachel. Es fehlt die Entitätsart selbst und alles, was darauf
aufbaut: Soll-Temperatur je Raum, Betriebsart, Boost, ein Schritt im
Ablauf-Editor. Solange sie fehlt, ist die teuerste Energie im Haus die
einzige, die HomePilot nicht anfasst.

Stellen: `hub/homepilot/core/entity.py`, `app/src/components/ClimateOverview.tsx`, `hub/homepilot/integrations/zigbee2mqtt.py`

### 225. Fenster auf, Heizung läuft weiter — gestrichen

*Aufwand: klein · Hub · braucht 224*

Gestrichen mit 224.

Die Kontaktsensoren sind da, und der Wächter liest sie längst – er zählt
die offenen Fenster für die Alarmanlage und meldet, wenn eines zu lange
offen steht. Was er nicht kann: die Heizung in diesem Raum
zurücknehmen und danach wieder freigeben. Der Sensor weiss es, der
Heizkörper erfährt es nie.

Stellen: `hub/homepilot/core/watchrules.py` (`open_contacts`)

### 226. Heizen nach Plan und Anwesenheit statt nach Dauerwert — gestrichen

*Aufwand: mittel · Hub · braucht 224*

Gestrichen mit 224.

Der Hub weiss, wer zuhause ist, wann Schulferien sind, wann jemand ins
Bett geht und wie weit weg jemand gerade ist – alles gebaut, alles
getestet. Für die Heizung wäre genau das die Antwort auf «warum ist es
kalt, wenn ich heimkomme»: absenken, sobald alle weg sind, vorheizen,
sobald die Entfernung schrumpft.

Stellen: `hub/homepilot/core/presence.py`, `core/goodnight.py`, `core/schulferien.py`

## Luft und Strom (227–229)

### 227. Feuchte ohne Rat: wann lüften sich lohnt — gestrichen

*Aufwand: klein · Hub + App*

Gestrichen im September 2026 auf Entscheid.

Die Klima-Übersicht färbt die Feuchte, wenn sie aus dem Band läuft, und
lässt den Bewohner damit allein. Ob Lüften hilft, hängt aber vom
Vergleich mit draussen ab: Kalte Winterluft trocknet, schwüle Sommerluft
macht es schlimmer. Beide Werte hat der Hub – der eine vom Sensor, der
andere von Open-Meteo.

Stellen: `app/src/lib/komfort.ts`, `hub/homepilot/integrations/weather.py`

### 228. Der Hub kennt genau einen Strompreis — gestrichen

*Aufwand: mittel · Hub + App*

Gestrichen im September 2026 auf Entscheid: Der eine Preis bleibt,
samt 229, das darauf aufbaut.

Die Energieseite rechnet alles gegen einen einzigen `price_per_kwh`:
Tageskosten, Jahreshochrechnung, Standby-Kosten, die Rangliste der
grössten Verbraucher. In der Schweiz stimmt das an keinem Tag. Die
Stundenwerte werden bereits mitgeschrieben; ohne Tarifzeiten sind die
Franken systematisch daneben.

Stellen: `hub/homepilot/core/energy.py`

### 229. Die Waschküche weiss nichts vom günstigen Tarif — gestrichen

*Aufwand: klein · Hub · braucht 228*

Gestrichen mit 228.

Der Hub hakt nach, bis die Wäsche aus der Trommel ist. Es fehlt die
andere Hälfte: der Hinweis vorher. Wer um zwanzig vor neun eine Maschine
startet, zahlt zwanzig Minuten Hochtarif für nichts.

Stellen: `hub/homepilot/core/waschkueche.py`, `hub/homepilot/integrations/vzug.py`

## Betrieb (230–234)

### 230. Zigbee meldet seine Funkqualität, niemand liest sie ✓ erledigt (d3dff34)

*Aufwand: klein · Hub + App*

Jede Zigbee-Meldung trägt eine `linkquality` mit, und die Integration
übernimmt sie in den Zustand. Ausgewertet wird sie nie. Dabei ist sie
die Frühwarnung schlechthin: Ein Gerät, dessen Wert seit Wochen fällt,
meldet sich irgendwann gar nicht mehr – und dann sucht man den Fehler
bei der Batterie. Für Batterien gibt es diese Vorsorge längst, samt
Prognose.

Stellen: `hub/homepilot/integrations/zigbee2mqtt.py`, `hub/homepilot/core/batterieprognose.py`

### 231. Der Hub kann zurück auf den vorigen Stand, die App nicht ✓ erledigt (5a1bdb7)

*tut weh · Aufwand: mittel · Repo*

Das Bau-Skript hebt das alte Abbild als `:prev` auf und fällt bei einem
misslungenen Start von selbst darauf zurück. Für die nachgeladene
App-Fassung gibt es nichts dergleichen: Wer eine kaputte Fassung
veröffentlicht, kann sie nur durch eine neue ersetzen – zweimal
komplett beenden, und in der Zwischenzeit ist die App unbrauchbar.

Stellen: `deploy/rebuild-hub.sh`, `deploy/ota-aufraeumen.sh`

### 232. Eine Anbindung, die dauernd neu verbindet, fällt niemandem auf ✓ erledigt

*Aufwand: klein · Hub*

Der Wächter kannte zwei Zustände: erreichbar oder nicht. Die
Zwischenstufe fehlte, und sie ist die häufigste – der Fernseher, der
alle paar Minuten die Verbindung verliert und wieder aufbaut. Nach
aussen sieht das aus wie Betrieb: Der Ausfallmelder hat eine Karenz von
Minuten und greift nie. Kosten tut es trotzdem, und Befehle
verschwinden in einer gerade zumachenden Leitung – genau so gingen
monatelang die Tastendrücke an den Fernseher verloren.

Umgesetzt: Flanken statt Pegel, am Ereignis gezählt (eine Unterbrechung
von zwanzig Sekunden fällt zwischen zwei Minutenrunden sonst heraus).
Ab sechs Rückkehrern je Stunde eine Meldung, und erst nach einer ganzen
ruhigen Stunde wieder eine.

Stellen: `hub/homepilot/core/flattern.py`, `hub/homepilot/core/watchdog.py`

### 233. Nichts prüft, ob Hub und App noch dieselbe Sprache sprechen ✓ erledigt (5a1bdb7)

*Aufwand: mittel · Repo*

Die App beschreibt in `types.ts`, wie die Antworten des Hubs aussehen –
und der Hub weiss davon nichts. Wer im Hub ein Feld umbenennt, bekommt
weder vom Typprüfer noch von den Tests ein Wort zu hören: Beide Seiten
sind für sich sauber. Auffallen tut es erst auf dem Telefon, als leere
Kachel.

Stellen: `app/src/api/types.ts`, `hub/homepilot/api/routes/`

### 234. Antwortet Supabase nicht, kommt niemand mit Passwort ins Haus ✓ erledigt (5ed560e)

*tut weh · Aufwand: mittel · Hub*

Die Anmeldung mit E-Mail und Passwort schaltet sich selbst ab, sobald
der Dienst fehlt. Das ist ehrlich, heisst aber: Ein Ausfall irgendwo im
Internet sperrt die Familie aus ihrem eigenen Haus aus, obwohl Hub,
Telefon und WLAN im selben Raum stehen. Der Hub kennt seine Benutzer
selbst.

Umgesetzt: Nach jeder erfolgreichen Online-Anmeldung führt der Hub
einen gesalzenen Hash lokal nach (in den `emails`-Zeilen, die als
SECRETS nie in einen Export wandern) und fällt bei Netz- und
Serverfehlern darauf zurück. Ein von Supabase abgelehntes Passwort
fällt bewusst nicht zurück – sonst bliebe ein zurückgesetztes Passwort
lokal ewig gültig.

Stellen: `hub/homepilot/api/routes/auth.py`, `hub/homepilot/core/supabase_auth.py`

## Haushalt und Griff (235–236)

### 235. Der Abfuhrkalender fehlt — gestrichen

*Aufwand: klein · Hub + App*

Gestrichen im September 2026 auf Entscheid.

Kehricht, Grünabfuhr, Karton, Metall: feste Termine, die jede Gemeinde
veröffentlicht, und die einzige Hausaufgabe, die man am Vorabend
erledigen muss oder zwei Wochen liegen lässt. Der Hub führt Feiertage
und Schulferien bereits als eigene Kalender mit – dieselbe Bauart.

Stellen: `hub/homepilot/core/schulferien.py`, `core/feiertage.py`, `core/erinnerungen.py`

### 236. Siri kann die vorhandenen Knöpfe nicht drücken — gestrichen

*Aufwand: klein · App*

Gestrichen im September 2026 auf Entscheid.

Im Widget stecken fertige App-Intents – `SchaltIntent` schaltet ein
Gerät, `TuerOeffnenIntent` öffnet die Tür, beide mit Rückfrage und
Rechteprüfung. Es fehlt nur ein `AppShortcutsProvider` mit den Sätzen
dazu. Ohne ihn bleibt die Arbeit auf den Sperrbildschirm beschränkt.

Stellen: `app/targets/widget/index.swift`

## Aus den Fehlern dieser Woche (237–243)

### 238. Kein Prüfstand für die Häufigkeit einer Meldung ✓ erledigt

*Aufwand: mittel · Repo*

Es gab Tests dafür, ob eine Push kommt und wie sie heisst – keinen
einzigen dafür, wie oft. Genau daran ist die Akku-Warnung
durchgerutscht: Jeder einzelne Durchgang war für sich richtig, erst die
Reihe ergab den Fehler.

Umgesetzt: `tests/pushstand.py` lässt den Wächter Runden laufen, lässt
die Welt sich dazwischen ändern und zählt. Nachgewiesen an der alten
Fassung – mit `elif not text` im Wächter fällt die Zusage um.

Stellen: `hub/tests/pushstand.py`, `hub/tests/test_pushhaeufigkeit.py`

### 239. Blätter leben in Kacheln statt am Bildschirm ✓ erledigt

*tut weh · Aufwand: mittel · App*

Musikliste und Fernbedienung standen mitten im Kachelkörper, zwischen
Knöpfen, deren Bedingungen sich im Betrieb ändern. Ein Blatt
verschwindet aber, sobald die Bedingung darüber falsch wird: Die
Fernbedienung hing an «der Fernseher meldet an», und ein Android TV
meldet nach jedem Tastendruck kurz «aus».

Umgesetzt: beide an den Kachelfuss, zu den übrigen Blättern, und nur
noch an Geräteart und Befehlsliste gehängt. Die Regel samt Begründung
steht in `lib/blattgrund.ts`.

Stellen: `app/src/lib/blattgrund.ts`, `app/src/components/EntityCard.tsx`

### 240. Die Browser-Probe ist Handarbeit und liegt nicht im Repo ✓ erledigt

*Aufwand: klein · Repo*

Sie stand eine Seite lang in der CLAUDE.md, und jede Sitzung baute sie
von Hand nach – samt einer Wegwerf-Integration, die danach wieder
gelöscht wurde. Ein Werkzeug, das man vor jedem Gebrauch zusammensetzt,
benutzt man zu selten.

Umgesetzt: `scripts/probe.sh` mit drei Messungen, jede aus einem echten
Fehler. Dass sie misst, ist nachgewiesen: Mit dem alten Fehler meldet
sie «12-mal aus dem Dokument geflogen». Dafür hat der Gremlin einen
zappeligen Fernseher bekommen.

Stellen: `scripts/probe.sh`, `scripts/probe.mjs`, `hub/homepilot/integrations/gremlin.py`

### 241. Drei Zweige von Hand gleich halten ✓ erledigt

*Aufwand: klein · Repo*

Der teure Fall ist nicht der abgelehnte Push, den sieht man. Teuer ist
der Zweig, der still zurückfällt: eingecheckt, geprüft, grün – nur
nicht dort, wo gebaut wird.

Umgesetzt: `deploy/zweige.py pruefen` beantwortet die Frage und ändert
nichts; `stossen` führt zusammen und stösst auf alle. Mit Gewalt nie.

Stellen: `deploy/zweige.py`, `hub/tests/test_zweige.py`

### 242. Die App sagt nicht, dass sie eine Fassung gar nicht bekommen kann — gestrichen

*tut weh · Aufwand: klein · App*

Gestrichen im September 2026 auf Entscheid.

Unter System steht, welche Fassung läuft und ob sie mitgeliefert oder
nachgeladen ist. Was dort nicht steht, ist das Entscheidende: ob die App
die nächste überhaupt annehmen *kann*. Ändert sich die Laufzeit, ist der
Kanal zu, und jede weitere Auslieferung geht am Telefon vorbei – diese
Woche zweimal passiert, beide Male sah alles richtig aus.

Stellen: `app/src/screens/SystemScreen.tsx`, `app/app.json`

### 243. Der Hub weiss nicht, welche Fassung auf welchem Telefon läuft — gestrichen

*Aufwand: klein · Hub + App*

Gestrichen im September 2026 auf Entscheid, zusammen mit 242.

Die App meldet dem Hub Standort, Push-Token und Gerätenamen – ihre
eigene Version nie. Deshalb kann niemand die Frage beantworten, die nach
jeder Auslieferung als Erstes kommt: «Ist es angekommen?»

Stellen: `hub/homepilot/core/sessions.py`, `app/src/api/client.ts`


# Teil VI: Auf Zuruf (244–267)

Punkte aus Durchsichten im September 2026, auf Zuruf ausgewählt und
umgesetzt. Gleichzeitig wurden 224–227, 228–229, 235–236 und 242–243
bewusst gestrichen – die Begründungen stehen dort.

## Benutzer und Zugang (244–246)

### 244. Selbstverwaltung fürs eigene Konto ✓ erledigt (5ed560e, 916d22f)

*lohnt sich · Aufwand: mittel · Hub + App*

Ein Bewohner konnte sein Passwort nur beim erzwungenen Erst-Wechsel
ändern, und niemand sah, welche Geräte unter seinem Namen angemeldet
waren – dabei hielt der Hub die Sitzungsliste längst. Neu: Ein Blatt
«Konto» mit Passwortwechsel (beendet alle anderen Sitzungen) und
«Meine Geräte» (aktuelle Sitzung markiert, einzelne beendbar, das
Wandtablet erkennbar).

Stellen: `hub/homepilot/api/routes/auth.py`, `hub/homepilot/core/sessions.py`, `app/src/lib/konto.ts`

### 245. Eine echte Rolle «Kind» ✓ erledigt (683e450, 916d22f)

*lohnt sich · Aufwand: mittel · Hub + App*

Ein Kind war ein Bewohner mit fünf verstreuten Einschränkungsfeldern
(`simple_rooms`, `rooms`, `hours`, `features`, Familienlisten-Rolle) –
fünf Stellen, an denen man eine vergessen konnte. Die neue Rolle
bringt konservative Rechte mit (schalten und Verlauf sehen), und bei
ihr springen Ansicht und Schranke füreinander ein: Die Zimmerwahl ist
eine Wahl.

Stellen: `hub/homepilot/core/users.py`, `app/src/screens/UsersScreen.tsx`, `app/src/lib/rollenwahl.ts`

### 246. Gast-Zugang an einem Ort zu Ende denken ✓ erledigt (916d22f)

*Feinschliff · Aufwand: klein · App*

Die Personenseite konnte Gäste anlegen, verwies fürs Verlängern und
Widerrufen aber nur textlich in die Benutzerverwaltung. Und der
Bereichs-Riegel griff nur im Babysitter-Modus – Besuch, der tagsüber
am Wandtablet vorbeiging, sah Einkaufsliste und Kalender. Neu:
Verlängern, Sperren und Löschen direkt vor Ort, und der Riegel greift
am geteilten Gerät auch im Besuch-Modus.

Stellen: `app/src/screens/PersonenScreen.tsx`, `app/src/lib/bereichsriegel.ts`

## Bedienung (247–250)

### 247. Die Anmeldemaske läuft am Hub-Client vorbei ✓ erledigt (8b5e8bb)

*tut weh · Aufwand: klein · App*

Der Login-Bildschirm umging den zentralen Client mit drei nackten
`fetch`-Aufrufen: kein Zeitlimit, keine lesbaren Fehlersätze – ein
hängender Hub blockierte ausgerechnet die erste Maske ohne jede
Rückmeldung. Dazu hatten Login-, Energie- und Besuchsbildschirm als
einzige kein einziges Vorlesezeichen.

Stellen: `app/src/screens/LoginScreen.tsx`, `app/src/lib/anmeldefehler.ts`

### 248. Geführter Erst-Start und Hilfe in der App ✓ erledigt (5758c14)

*lohnt sich · Aufwand: mittel · App*

Es gab Leerzustände, Einrichtungshilfe und WhatsNew – aber keine
Einführung nach dem ersten Login und keinen Hilfe-Bereich; die
Doku-Seiten unter `docs/` sind von der App aus unerreichbar. Neu: ein
blätterbares Einführungsblatt (einmal pro Person, wie WhatsNew über
die Hub-Prefs), für Gäste und Babysitter als kurze «So funktioniert
das hier»-Fassung, dazu ein Hilfeblatt in den Einstellungen.

Stellen: `app/src/lib/einfuehrung.ts`, `app/src/components/Einfuehrung.tsx`, `app/src/components/Hilfeblatt.tsx`

### 249. Der Favoriten-Kommentar behauptete das Gegenteil des Codes ✓ erledigt (feaea28)

*Feinschliff · Aufwand: klein · App*

`lib/favoriten.ts` erzählte noch «der Stern gehört allen» – die
Favoriten sind seit dem Umzug in `/api/prefs` persönlich. Wer dem
Kommentar glaubte, baute am falschen Modell weiter; genau so entstehen
die Doppelbauten, gegen die dieses Repo sonst so gut gerüstet ist.

Stellen: `app/src/lib/favoriten.ts`

### 250. Rezepte überstehen keinen Hub-Ausfall ✓ erledigt (4f91494)

*tut weh · Aufwand: mittel · App*

Familienlisten und Schaltbefehle überlebten einen Ausfall vorbildlich,
die Rezepte nicht: Wer in der Küche stand und das WLAN zickte, verlor
das Rezept mitten im Kochen. Neu hält ein eigenes Lager die zuletzt
geladenen Rezepte ohne die eingebetteten Fotos; der Kochmodus läuft
vollständig daraus. Schreiben bleibt online-only – Konflikte in
Rezepttexten sind teurer als die seltene Unannehmlichkeit.

Stellen: `app/src/lib/rezeptcache.ts`, `app/src/screens/RecipeBook.tsx`

## Abläufe (251–254)

### 251. Kontrollfluss in Aktionslisten ✓ erledigt (eb03e5b, 12e599e)

*lohnt sich · Aufwand: gross · Hub + App*

Innerhalb einer Aktionsliste gab es kein Wenn/Dann und kein
Wiederholen – nur das eine globale «sonst» –, und Nachrichtentexte
waren starre Literale. Neu: `if` mit dann/sonst über die bestehende
Bedingungsauswertung, `repeat` mit Anzahl oder solange-Bedingung
(Tiefe 3, hart bei 50 Durchgängen gedeckelt), und Platzhalter
`{entity_id}`, `{entity_id.attribut}`, `{time}` in Nachricht und
Durchsage – Unbekanntes bleibt wörtlich stehen, eine Push mit
«{tippfehler}» ist besser lesbar als ein abgestürzter Ablauf.

Stellen: `hub/homepilot/core/automation.py`, `hub/homepilot/core/platzhalter.py`

### 252. Anwesenheit und Wetter als Auslöser ✓ erledigt (eb03e5b, 12e599e)

*lohnt sich · Aufwand: mittel · Hub + App*

Anwesenheit war im Editor nur Aktion, nie Auslöser, und die
Meteoalarm-Warnungen holte der Hub, ohne dass ein Ablauf darauf
reagieren konnte. Neu: «Person kommt an / geht» (je Zone, an derselben
Quelle wie die Ankunfts-Pushs – die Neustart-Welle feuert nicht) und
«Wetterwarnung» ab wählbarer Stufe, nur für neu hinzugekommene
Warnungen.

Stellen: `hub/homepilot/core/automation.py`

### 253. Der Monats- und Jahresrückblick ✓ erledigt (f5fb0e0, cef343b)

*lohnt sich · Aufwand: mittel · Hub + App*

Supabase schrieb eine `state_history`, die nie jemand las. Der neue
Rückblick macht daraus Kernaussagen: wärmster und kältester Raum,
meistgeschaltete Lichter, Stromtrend gegen Vormonat und Vorjahr – fair
bis zum selben Stichtag gerechnet. Strom und Licht kommen aus lokalen
Quellen, denn der Rückblick muss auch offline etwas zeigen; fehlt
Supabase, fällt nur die Temperatur weg, und die Antwort sagt es.

Stellen: `hub/homepilot/core/langzeit.py`, `hub/homepilot/api/routes/rueckblick.py`, `app/src/screens/HausRueckblick.tsx`

### 254. Die Zeitraum-Simulation für Abläufe ✓ erledigt (eb03e5b, 12e599e)

*lohnt sich · Aufwand: mittel · Hub + App*

Der Trockenlauf kannte nur das Jetzt. Die Simulation beantwortet «wie
oft hätte dieser Ablauf letzte Woche gefeuert?»: Zeit, Sonne und
Kalender exakt, Zustands-Auslöser aus dem Ereignisprotokoll – und was
sich nicht simulieren lässt, steht ehrlich als «nicht simulierbar»
dabei, denn eine geschätzte Zahl wäre eine Lüge mit Nachkommastellen.

Stellen: `hub/homepilot/core/ablaufsimulation.py`, `hub/homepilot/api/routes/automations.py`

## Sicherheit (255–256)

### 255. Die Alarmanlage kann jetzt mehr als Push ✓ erledigt (db5947d, cef343b)

*lohnt sich · Aufwand: mittel · Hub + App*

Im Zustand «ausgelöst» blieb es bei einer Push-Nachricht. Neu
eskaliert die Anlage nach einer einstellbaren Frist (Vorgabe 30 s,
damit ein Fehlalarm noch entschärfbar ist): Sirenen ein, wahlweise
alle Lichter, wahlweise eine Durchsage. Entschärfen bricht ab und
schaltet die Sirene aus – die Lichter bleiben bewusst an. Ohne
Konfiguration ändert sich nichts.

Stellen: `hub/homepilot/integrations/alarm_rules.py`, `hub/homepilot/integrations/alarm.py`

### 256. Ein Clip-Archiv mit Aufbewahrungsfrist ✓ erledigt (db5947d, cef343b)

*lohnt sich · Aufwand: mittel · Hub + App*

Kamera-Clips gab es nur als kurzlebige Snapshots für die Push. Neu
legt der Alarm beim Auslösen einen Clip der zugeordneten Kamera ins
Archiv (Dateien neben der Datendatei, Bauart wie die Raumbilder), der
Wächter-Minutentakt räumt Abgelaufenes weg (Vorgabe 14 Tage), und die
App zeigt die Aufnahmen mit denselben Rechten wie das Livebild –
löschen darf nur, wer Geräte bearbeiten darf: Gäste löschen keine
Beweise.

Stellen: `hub/homepilot/core/cliparchiv.py`, `hub/homepilot/api/routes/entities.py`

## Alltag (257)

### 257. Der Handgriff zur Tageszeit auf der Startseite ✓ erledigt (5cb3862)

*lohnt sich · Aufwand: klein · App*

Die Startseite ordnete ihre Blöcke morgens schon um (morningFirst),
aber der Griff, den die Stunde nahelegt, fehlte: Morgens will man die
Storen hochlassen, abends das vergessene Licht löschen und die Storen
schliessen. Neu bietet eine Schnellzeile genau diese Sammelgriffe an –
«3 Storen auf», «Licht aus», «Store zu» – und nur, wenn es wirklich
etwas zu tun gibt: Eine Zeile «0 Storen auf» wäre keine Auskunft,
sondern Möblierung. Bewusst kein Umsortieren der Kacheln: Wer seine
Startseite kennt, soll sie zu jeder Stunde am selben Ort wiederfinden.

Stellen: `app/src/lib/tageszeile.ts`, `app/src/components/TagesZeile.tsx`, `app/src/screens/OverviewScreen.tsx`

### 258. Die Batteriewarnung erinnert täglich - Stunde und Schwelle einstellbar ✓ erledigt (c49d5bc)

*tut weh · Aufwand: mittel · Hub + App*

«Ich bekomme keine Push mehr, wenn ein Gerät fast keinen Akku hat» -
und das stimmte: Die Warnung kam bewusst genau einmal und geriet dann
in Vergessenheit, bis der Melder still war. Neu meldet der Hub sofort
und erinnert danach täglich zur Erinnerungsstunde, bis die Batterie
gewechselt ist. Neben dem low_battery-Flag zählt neu der Prozentwert
gegen eine Schwelle (ein Sensor auf 4 %, dessen Integration das Flag
nicht kennt, blieb sonst unerwähnt); die Telefone bleiben draussen,
ihre Warnung wohnt bei der Ortung. Stunde und Schwelle stellt man in
den Push-Einstellungen ein - für den ganzen Haushalt, denn sie
bestimmen, ob der Hub überhaupt meldet.

Stellen: `hub/homepilot/core/batterie.py`, `hub/homepilot/core/watchrules.py`, `app/src/components/PushPrefs.tsx`

## Das Haus wird persönlicher (259–262)

### 259. Der Anrufbeantworter des Hauses ✓ erledigt (d4773f7)

*lohnt sich · Aufwand: mittel · Hub + App*

Sprachnotiz aufnehmen und Boxen bespielen konnte das Haus längst - was
fehlte, war die Brücke zum Ankommen: eine Nachricht «fürs nächste
Heimkommen» hinterlegen, die spielt, wenn jemand die Tür aufmacht
(«Lasagne im Ofen, bin um sechs zurück»). Einmalig, mit Verfall nach
48 Stunden, die hinterlegende Person verbraucht sie nicht selbst, die
Nachtruhe lässt sie liegen, und der Hinterleger erfährt per Push, dass
sie gespielt hat.

Stellen: `hub/homepilot/core/heimgruss.py`, `hub/homepilot/integrations/geofence.py`, `app/src/screens/OverviewScreen.tsx`

### 260. Ämtli-Sterne ✓ erledigt (3851409)

*lohnt sich · Aufwand: mittel · App*

Die Ämtli-Listen gab es, die Kinderseite gab es - was fehlte, war der
Spass: Abgehakte Ämtli geben Sterne, mit Wochenziel (Montag bis
Sonntag, wie überall) und einer von den Eltern gesetzten Belohnung.
Ohne gesetztes Ziel erscheint nichts - ein «0 von 0» wäre kein
Ansporn.

Stellen: `app/src/lib/aemtlisterne.ts`, `app/src/screens/family/kindseite.tsx`, `app/src/screens/FamilyScreen.tsx`

### 261. «Ruf Mami / Ruf Papi» in der Kinder-Ansicht ✓ erledigt (3851409)

*Feinschliff · Aufwand: klein · App*

Der Babysitter hatte den grossen Anruf-Knopf (Punkt 183), die Kinder
in ihrer eigenen Ansicht nicht. Jetzt: dieselben Notfall-Kontakte,
grosse Knöpfe mit dem Namen darauf - und wo tel: nichts wählt (Web,
Wandpanel), steht die Nummer gross zum Ablesen statt eines toten
Knopfs.

Stellen: `app/src/lib/elternruf.ts`, `app/src/components/KidsView.tsx`

### 262. Verwaiste Abläufe fallen nie auf ✓ erledigt (c32edc0)

*lohnt sich · Aufwand: mittel · Hub + App*

Stille sieht wie Erfolg aus: Ein Ablauf, der seit Monaten nicht
gefeuert hat (umbenanntes Gerät, nie erfüllte Bedingung), ist meist
tot, und niemand merkte es. Der Motor führt jetzt ein dauerhaftes
«zuletzt gefeuert» je Ablauf, die Liste zeigt bei Verwaisten «Zuletzt
gefeuert: vor 4 Monaten», der Editor verweist auf «Hätte gefeuert»
(Punkt 254), und höchstens einmal im Monat fasst eine Push die
stillen zusammen. Die 90-Tage-Grenze rechnet nur der Hub - App und
Hub sollen nie zwei Meinungen haben.

Stellen: `hub/homepilot/core/verwaist.py`, `hub/homepilot/core/automation.py`, `app/src/lib/verwaist.ts`

## Aus dem Betrieb (263)

### 263. Sauger-Meldungen kamen nie an - ein Feldname, den es nie gab ✓ erledigt

*tut weh · Aufwand: mittel · Hub*

«Schmutzwassertank voll/nicht eingesetzt» stand in der Roborock-App;
in HomePilot kam nichts. Die Ursache lag drei Schichten tiefer, als
sie aussah: `roborock.py` fragte die Station über
`dock_error_status_name` ab - ein Feld, das die Bibliothek nie hatte,
sie heisst `dock_error_status` ohne den Zusatz. `getattr` lieferte
still `None`, `dock["error"]` wurde nie gesetzt, und die Regel im
Wächter fand nichts zu melden. Nichts scheiterte, es fehlte einfach.

Der Test daneben war grün, weil er einen selbst gebauten Doppelgänger
mit denselben erfundenen Namen prüfte - er bestätigte nur, dass der
Code mit sich selbst einig ist. Deshalb liegt python-roborock jetzt im
dev-Extra, und ein Test hält die abgefragten Feldnamen gegen die echte
Klasse.

Dazu kam heraus, dass der volle Schmutzwassertank beim Saros gar nicht
im Fehler der Station steht, sondern in deren eigenem Tankstand
(`dirty_water_box_status` aus dem Sammelwert `dss`) - der wurde bisher
überhaupt nicht gelesen. Und der Merker der gemeldeten Probleme lag im
Arbeitsspeicher: Ein Tank, der voll bleibt, wurde einmal gemeldet und
dann nie wieder. Jetzt erinnert der Hub täglich zur selben Stunde wie
bei den Batterien (Punkt 258).

Stellen: `hub/homepilot/integrations/roborock.py`, `hub/homepilot/core/watchrules.py`, `hub/homepilot/core/watchdog.py`, `hub/homepilot/saugercheck.py`

## Familie (264)

### 264. Gutscheine als Familien-Modul ✓ erledigt (6944257, c040417)

*lohnt sich · Aufwand: gross · Hub + App*

Geschenk- und Einkaufsgutscheine lagen bisher in einer fremden App
oder in der Schublade - und verfielen dort. Neu verwaltet die
Familienseite sie selbst: Laden, Wert in Franken oder Stück, Nummer
und PIN (maskiert), Ablaufdatum oder «unbegrenzt», Kategorie, Foto der
Karte, Link zum Laden. «Abziehen» bucht eine Einlösung mit Datum und
Person in den Transaktionsverlauf, der Rest wandert als Balken mit;
aufgebrauchte klappen sich weg. «Privat» heisst privat - auch vor dem
Verwalter, sonst wäre das Wort eine Lüge; der Hub filtert, nicht die
App. Die Fotos liegen als Dateien neben den Daten (Bauart der
Rezeptbilder, verallgemeinert), und das Familienbuch nimmt die
geteilten Gutscheine ohne PIN mit - ein Gutschein ist Geld, und die
Druckseite ist für den Tag, an dem der Hub tot ist.

Dazu die Ablauf-Erinnerung: zwei Stufen vor dem Verfall (Vorgabe 30
und 7 Tage, einstellbar unter Benachrichtigungen) und am Ablauftag
selbst, je Gutschein und Stufe genau einmal; private gehen nur an den
Besitzer.

Stellen: `hub/homepilot/core/gutscheine.py`, `hub/homepilot/api/routes/family.py`, `app/src/screens/family/gutscheine.tsx`, `app/src/lib/gutscheine.ts`

## Aus dem Betrieb (265)

### 265. Die Tastatur legt sich über die Eingabefelder ✓ erledigt (7195fda, 3b6823b)

*tut weh · Aufwand: mittel · App*

Gemeldet beim Erfassen eines Gutscheins: Notiz und Link stehen unten im
Formular, und die Tastatur deckte sie zu. Der Fehler war aber weder neu
noch auf die Gutscheine beschränkt - er stand an vierzehn Stellen, und
Punkt 11 hatte ihn schon einmal behoben. Nur eben an einer einzigen:
dem Fenster der Einkaufsliste, an dem er damals auffiel.

Zwei Ursachen, zwei Antworten. Die eingebetteten Formulare (Gutschein,
Rezept, Ablauf-Editor) hängen alle im einen Rollbereich der Startseite;
der schiebt seinen Inhalt jetzt selbst hoch
(`automaticallyAdjustKeyboardInsets`, eine Zeile für alle). Die Fenster
liegen darüber und rollen nicht mit - sie bekommen `<Tastaturplatz>`,
eine Komponente statt einer Zeile, die man an jeder Stelle neu erfindet.

Und weil «in der ganzen App» ein Anspruch ist, den kein Mensch
nachzählt, zählt jetzt ein Test: Er liest die Quellen und wird rot,
sobald ein Fenster mit Eingabefeld ohne Tastaturplatz dasteht. Von
Auge ist das nie zu finden - es fällt nur auf dem iPhone auf, nur weit
unten im Fenster, und nur wenn dort wirklich jemand tippt.

Stellen: `app/src/components/Tastaturplatz.tsx`, `app/src/lib/tastaturplatz.test.ts`, `app/src/screens/DashboardScreen.tsx`

### 266. Ein Gutschein trägt seinen Beleg bei sich ✓ erledigt (f2d10ec, ed2dec6)

*lohnt sich · Aufwand: gross · Hub + App*

Das Modul nahm ein Foto der Gutscheinkarte - nur kommen die meisten
Gutscheine gar nicht als Karte, sondern als PDF per E-Mail. Wer den
abfotografierte, hatte ein unlesbares Bild eines Bildschirms. Neu hängt
neben dem Foto eine Datei am Gutschein (PDF, Bilder, Word, Excel, Text,
ZIP), die der Hub wie die Bilder neben die Daten legt und unter einer
eigenen Adresse ausliefert - mit derselben Sichtbarkeitsprüfung, denn
ein privater Gutschein ist auch als Datei privat.

Zwei Dinge, die dabei zu lernen waren. Geprüft wird **vor** dem Lesen:
Grösse und Format stehen schon im Auswähler fest, und eine zu grosse
Datei wird abgelehnt, bevor sie durch den Speicher wandert - ein Korb
im Dialog ist freundlicher als ein 415 nach dem Warten. Und die
Laufzeit: Der Auswähler ist ein natives Modul, `runtimeVersion` musste
also steigen. Der Sprung stand versehentlich schon eine Stunde früher
im Repo, während ein Bau lief - was beinahe eine OTA-Fassung
veröffentlicht hätte, die kein Telefon im Haus je bekommen hätte. Die
Regel dazu steht seither in der CLAUDE.md: Die Laufzeit steigt im
selben Commit wie das Modul, das sie braucht, und erst wenn der
TestFlight-Build unmittelbar folgt.

Stellen: `hub/homepilot/core/dateien.py`, `hub/homepilot/api/routes/family.py`, `app/src/screens/family/gutscheine.tsx`, `app/src/lib/gutscheine.ts`

### 267. Der Gutschein, der nur mit der Karte gilt ✓ erledigt

*lohnt sich · Aufwand: klein · Hub + App*

Nummer und PIN stehen in der App, und genau das führt in die Irre: Ein
Teil der Gutscheine wird im Laden nur gegen das Original eingelöst -
die Plastikkarte, den Bon, den Ausdruck. Wer mit dem Telefon an der
Kasse steht und die Nummer vorliest, fährt wieder heim.

Neu steht beim Erfassen und Bearbeiten, wie eingelöst wird: «Nummer
genügt» oder «Karte mitbringen». Beide Seiten sind benannt, nicht ein
einzelner Schalter - bei «Karte mitbringen: aus» müsste man raten, was
das Gegenteil ist.

Wo der Hinweis auftaucht, folgt daraus, wann er gebraucht wird:
**vor** dem Losfahren. Deshalb steht er als Chip schon auf der Karte in
der Liste und nicht erst im Detail - da öffnet niemand jeden Gutschein
einzeln. Und im Teilen-Text steht er auch: Wer den Gutschein
weitergibt, gibt sonst nur die Nummer weiter, und der andere steht mit
ihr im Laden, während die Karte hier liegt.

Der Hub setzt das Feld bei jedem Speichern, auch als `false`. Sonst
hinge an derselben Liste zweierlei Bedeutung von «nicht da». Im
Familienbuch wird daraus ein Satz statt eines Wahrheitswerts, und nur
in der einen Richtung: «physical False» auf einer gedruckten Seite
liest sich wie ein Fehler.

Stellen: `app/src/lib/gutscheine.ts`, `app/src/screens/family/gutscheine.tsx`, `hub/homepilot/core/gutscheine.py`

# Teil VII: Achtundachtzig Vorschläge (268–352)

Eine Runde Vorschläge vom September 2026, auf Zuruf in acht Bereichen
gesammelt: die App allgemein, Bedienung, Gestaltung, Gutscheine,
Abläufe, Push-Nachrichten, Alarmanlage und freie Wahl. Daraus wurden
sechsundsechzig ausgewählt und in neun Blöcken umgesetzt.

**Zu den Lücken in der Nummerierung**: 273, 274, 277, 286, 289, 293,
308, 323, 328, 333, 338, 339, 343, 344, 346–348, 350 und 351 stammen aus
derselben Runde, wurden aber nicht ausgewählt. Ihre Beschreibungen sind
nicht ins Repo gekommen. Die Nummern bleiben trotzdem vergeben und
werden nicht neu benutzt – die Regel oben gilt auch für das, was nie
gebaut wurde, sonst zeigte ein späterer «Punkt 273» im Code auf etwas
anderes als gemeint.

**Ein Drittel war schon da.** Beim Umsetzen zeigte sich Block für Block,
dass ein guter Teil der Vorschläge längst gebaut ist – teils besser, als
sie vorgeschlagen waren. Das ist unten jeweils vermerkt, samt der
Stelle, an der es steht. Es ist der Grund, aus dem die CLAUDE.md mit
«Schau nach, ob es das schon gibt» anfängt: Beim Bauen von Punkt 312
(Konflikte zwischen Abläufen) entstand die Prüfung ein zweites Mal in
der App, obwohl `core/automation.py:find_conflicts` sie längst im Hub
rechnet. Sie wurde wieder herausgenommen.

## Fundament (268–277)

### 269. Typprüfung, die bindend ist ✓ erledigt (7eb5805)

`mypy homepilot` meldete 213 Fehler in 48 Dateien, und die Prüfung stand
deshalb auf «darf rot sein» – eine Zahl, die immer rot ist, liest
niemand. Jetzt andersherum: Was heute sauber ist, steht in
`mypy-sauber.txt` und wird geprüft; der Rest bleibt aussen vor, bis ihn
jemand aufräumt. Die Liste kann nur wachsen.

Die Lektion beim Bauen: immer über das **ganze** Paket prüfen und
danach filtern. Ein Prüflauf über die Teilmenge allein meldet die Fehler
der Nachbarn – beim ersten Versuch 95 Stück, die es gar nicht gab.

Stellen: `hub/mypy-sauber.txt`, `hub/tools/mypy_sauber.py`, `.github/workflows/pruefung.yml`

### 270. Die Abhängigkeiten der Haken bindend prüfen ✓ erledigt (7eb5805)

`react-hooks/exhaustive-deps` stand auf «Warnung» und meldete drei echte
Fehler, die niemand mehr las. Jetzt bindend, die drei sind behoben.

Stellen: `app/eslint.config.js`, `app/src/screens/DashboardScreen.tsx`

### 271. Alte Werte kenntlich machen ✓ erledigt (7eb5805)

Ein Fühler, der seit Stunden schweigt, zeigt weiter seine letzte
Temperatur – und die sieht aus wie die aktuelle. Neu blasst die Kachel
ab und trägt «Stand HH:MM». Die Regel darin: erst prüfen, ob die
Verbindung steht. Ein Fensterkontakt, der stundenlang nichts meldet,
ist der Normalfall, solange er verbunden ist.

Stellen: `app/src/lib/altwert.ts`, `app/src/components/EntityCard.tsx`

### 272. Ein Absturzbuch ✓ erledigt (7eb5805)

Ein Absturz war bisher nur ein weisser Bildschirm. Jetzt merkt sich die
App die letzten, mit Bereich und Meldung, und der System-Bildschirm
zeigt sie.

Stellen: `app/src/lib/absturzbuch.ts`, `app/src/hooks/useAbstuerze.ts`, `app/src/components/Auffangnetz.tsx`

### 275. Sichern und Zurückholen in der App ✓ war schon da

`/api/system/backups` listet, `/api/system/backup` legt an, dazu
Herunterladen, Zurückholen und die Kopie ausserhalb des Hubs – alles
unter System bedienbar.

Stellen: `hub/homepilot/api/routes/system.py`, `app/src/screens/SystemScreen.tsx`

### 276. Ein Ort für «nicht in Ordnung» ✓ war schon da

`lib/sorgen.ts` und `SorgenBlatt.tsx` tragen Batterien,
Nichterreichbares, Wartungen und die Funkstille zusammen. Vorher musste
man an vier Stellen nachsehen und die vierte kennen.

Stellen: `app/src/lib/sorgen.ts`, `app/src/components/SorgenBlatt.tsx`

## Bedienung (278–287)

### 278. Rückgängig ✓ war schon da

An beiden Stellen, an denen es wehtut: Schaltbefehle
(`lib/rueckgaengig.ts`, `useHub`) und gelöschte Familieneinträge
(`lib/rueckband.ts`, das Band mit acht Sekunden Frist).

### 279. Die Einstellungen mitsuchen ✓ erledigt (91e474c)

Die Suche fand Geräte, Räume, Szenen und Abläufe – nur die App selbst
nicht. Wer die Ruhezeit suchte, musste wissen, dass sie unter «Konto» in
der Karte «Benachrichtigungen» steht; das weiss, wer sie eingebaut hat,
und sonst niemand. Jetzt haben die Seiten Stichwörter, und der Treffer
sagt, weswegen er einer ist: «Konto · nachtruhe» statt bloss «Konto».
Nur Seiten, die man auch sehen darf – ein Treffer, den der Hub danach
abweist, ist schlimmer als keiner.

Stellen: `app/src/lib/seitensuche.ts`, `app/src/components/GlobalSearch.tsx`

### 280. Da weitermachen, wo man war ✓ erledigt (91e474c)

Man steht in den Abläufen, das Telefon sperrt sich, man entsperrt es –
und ist auf der Startseite. Zehn Minuten Frist, nur die Seite und nicht
der Zustand darin (ein Bearbeitungsblatt, das von selbst wieder aufgeht,
ist erschreckend). Nicht zur Alarmanlage oder zur Benutzerverwaltung
zurück, und am Wandtablet gar nicht: Dort ist die Startseite kein
Standardwert, sondern der Zweck.

Im Speicher des Telefons, nicht beim Hub – die Ausnahme von der Regel in
der CLAUDE.md, und mit Grund: «Wo war ich vor zehn Minuten» ist keine
Einstellung, sondern eine Beobachtung über *dieses* Gerät. Zuerst lag es
beim Hub, und der eine zusätzliche Abruf legte die wandernde
Terminzeile still (siehe 353).

Stellen: `app/src/lib/wiederaufnahme.ts`, `app/src/screens/DashboardScreen.tsx`

### 281. Bestätigungen, die etwas sagen ✓ war schon da

«Alles aus» zeigt vorher, was es ausschaltet und wie viele
(`components/AllOff.tsx`); die Türe fragt nach (`TuerRueckfrage`), das
Scharfschalten nennt die offenen Fenster beim Namen.

### 282. Einheitliches Langdrücken ✓ erledigt (91e474c)

Die Dauer stand nirgends: React Native nimmt ohne Angabe 500 ms, eine
Stelle setzte 350, eine andere 2000. Jede Zahl für sich begründbar,
zusammen ein Haus, in dem man nie lernt, wie lange man halten muss. Drei
benannte Absichten, und die Regel darunter: Was per Langdruck erreichbar
ist, muss auch anders erreichbar sein. Dazu der Satz für die
Vorlesehilfe – VoiceOver liest ein `onLongPress` nicht von selbst vor,
und damit ist ein Langdruck-Menü für jemanden, der die App vorlesen
lässt, schlicht nicht da.

Stellen: `app/src/lib/langdruck.ts`, `app/src/components/Card.tsx`

### 283. «Woher kommt diese Zahl» ✓ war schon da

`lib/ursache.ts` am Gerät, die Herkunft am Klima-Chip.

### 284. Umrisse statt Spinner ✓ erledigt (91e474c)

Ein Spinner sagt «warte», ein Umriss sagt «hier kommen drei Kacheln
hin» – und beantwortet damit die Frage, die man beim Öffnen einer Seite
hat. Ausserdem springt nichts mehr: Der Spinner nahm eine Zeile ein, der
Inhalt nimmt fünfhundert Punkte. Bewusst ohne Animation.

Stellen: `app/src/components/Zustand.tsx`

### 285. Systemschriftgrösse ✓ war schon da

`allowFontScaling` ist überall an, `MAX_SCHRIFT` begrenzt nur die engen
Stellen (`lib/schrift.ts`, Punkt 66).

### 287. Fehlermeldungen mit einem Ausweg ✓ war schon da

`fehlerText()` macht aus «403» einen Satz, `Fehlschlag` hat den Knopf
«Nochmal versuchen».

## Gestaltung (288–297)

### 288. Das Musterblatt ✓ erledigt (2358301)

Eine Gestaltung, die nur in den Köpfen steht, driftet: Man braucht ein
Grau, nimmt eines, das passt, und ein halbes Jahr später gibt es sieben,
von denen drei fast gleich aussehen. Von Auge merkt man das nie, weil
man immer nur einen Bildschirm auf einmal sieht. Das Blatt zeigt
Flächen, Schriftfarben, Schriftgrössen, Zahlen, Rundungen, Abstände und
die Symbolsprache – **aus dem Code erzeugt**, nicht abgemalt: Ein
abgemaltes Musterblatt wäre nach der ersten Änderung eine Lüge, und
eine, der man glaubt, weil sie so ordentlich aussieht.

Es heisst bewusst nicht «Stiltafel» – so heisst hier schon die
StyleSheet-Datei `screens/dashboard/stile.ts`.

Stellen: `app/src/components/Musterblatt.tsx`, `app/src/screens/SystemScreen.tsx`

### 290. Den Hellmodus messen ✓ war schon da

`lib/kontrast.test.ts` rechnet alle fünf Erscheinungsbilder nach – hell,
dunkel, pink, mitternacht, sand –, je für Fliesstext, Nebentext,
Beiläufiges, Signalfarben und weisse Schrift auf dem Verlauf.

### 291. Eine zweite Kachelgrösse ✓ war schon da

`doppeltBreit` in `lib/raster.ts` gibt Kamera, Thermostat und Grill die
doppelte Breite; die kurze Liste ist dort auch begründet.

### 292. Zustandsübergänge ✓ erledigt mit Punkt 443

Für den Ortswechsel gibt es sie (`components/Auftritt.tsx`, mit
Rücksicht auf «Bewegung reduzieren»). Weiter zu gehen wäre gegen die
Regel, die sich das Haus dort selbst gegeben hat: «Eine Oberfläche, in
der sich ständig etwas bewegt, ist unruhig, und Unruhe ist teurer als
der Gewinn.» Jede Kachel beim Schalten überblenden zu lassen ist damit
eine Entscheidung und keine Umsetzung.

Eingelöst mit Punkt 443: Nicht jede Kachel blendet über, sondern der
Zustandspunkt bewegt sich - und nur er. Wie lange, hängt davon ab, wer
geschaltet hat (`lib/uebergang.ts`): der eigene Tipp kurz, die Meldung
von aussen länger. Die Regel von damals bleibt damit gewahrt.

### 294. Eine Symbolsprache ✓ erledigt (2358301)

Ionicons hat für jeden Begriff mehrere Zeichen, und über fünfundvierzig
Dateien hinweg hat sich jede Stelle ihres ausgesucht: «Bearbeiten» mal
`create-outline`, mal `pencil-outline`, mal `pencil`. Jetzt steht je
Begriff ein Zeichen fest, und ein Test liest die Quelldateien und wird
rot, sobald daneben ein gleichbedeutendes im Umlauf ist. Er hat beim
ersten Lauf **28 Stellen in 20 Dateien** gefunden. Dazu die Umrissregel:
gefüllt heisst «das gilt jetzt», Umriss heisst «das kannst du tun».

Stellen: `app/src/lib/symbole.ts`, `app/src/lib/symbole.test.ts`

### 295. Dichte ✓ erledigt (2358301)

Die 150 Punkte Mindestbreite sind gemessen und begründet – aber sie
beantworten «was ist das Minimum», nicht die Frage, die im Haus gestellt
wird: Am Wandtablet liest man aus zwei Metern, auf dem Sofa will man die
Wohnung auf einen Blick. Drei Stufen, am **Gerät** gespeichert wie der
Grundriss und das App-Symbol. Was sich nicht ändert: Schrift und Namen –
eine Dichte, die auch die Schrift schrumpfen lässt, wäre ein zweiter
Schriftgrössen-Einsteller, und den gibt es im Betriebssystem schon.

Stellen: `app/src/lib/dichte.ts`, `app/src/screens/SettingsScreen.tsx`

### 296. Die Zahl führt ✓ erledigt (2358301)

Messwerte standen als ein Stück Text da – «21.5 °C» in einer Grösse,
einer Farbe. Damit ist die Zahl, die man sucht, gleich wichtig wie das
Zeichen dahinter, das man längst kennt. Jetzt: Zahl gross, Einheit klein
auf der Grundlinie daneben, Beschriftung darunter. Und Ziffern mit
fester Breite – ohne sie ist die «1» schmaler als die «8», und eine
Temperatur, die von 19.8 auf 21.1 geht, ruckt seitwärts. Der
Zwischenraum folgt dem Duden: «21 °C», aber «63%».

Stellen: `app/src/lib/kennzahl.ts`, `app/src/components/Kennzahl.tsx`

### 297. Druck- und Teilen-Ansichten ✓ war schon da

An den Stellen, wo man sie braucht: Gutschein teilen, Familienbuch,
WLAN-Aufkleber, Türzugang, Rezept.

## Gutscheine (298–307)

### 298–307 ✓ erledigt (41c2156, 861646d)

Beleg lesen (Betrag, Nummer, Ablauf aus einem Foto oder PDF),
Strichcode auf dem Gutschein (immer schwarz auf weiss, egal welches
Erscheinungsbild – die Kasse liest kein Dunkelgrau), Rücknahme eines
Abzugs, Übergabe an jemanden im Haushalt, Läden als Chips, die Bilanz
unter dem Kopf.

Drei Regeln aus dem Beleglesen, jede aus einem Fehlversuch: Der Betrag
ist der grösste Wert **mit Währung**; Nummer und PIN werden nur
**nach** dem Stichwort gesucht und müssen eine Ziffer enthalten; ein
Datum zählt nur mit «gültig bis» davor. Ohne die erste las der Leser
«CHF 2027.00» aus einer Jahreszahl vor «Freundliche Grüsse», ohne die
zweite das Wort «GUTSCHEINCODE» als Code.

**304** (Ladenadresse und «in der Nähe») kam später, mit Block I:
Der Weg zum Laden steht auf dem Gutschein, und wer davorsteht, wird an
ihn erinnert.

Stellen: `app/src/lib/gutscheinlesen.ts`, `app/src/lib/strichcode.ts`, `app/src/lib/ladenkarte.ts`, `hub/homepilot/core/beleglesen.py`, `hub/homepilot/core/gutscheinort.py`

## Abläufe (309–317)

### 309–317 ✓ erledigt (0f0a077)

Kopieren, Ruhenlassen mit Frist, eingerückte Schritte, «warum lief der
nicht», Vorlagen beim leeren Bildschirm, Schnell-Bedingungen,
Taster-Drücke im Entwurf, ein Ablauf aus einer Aktivität heraus.

**312 (Konflikte) wurde wieder herausgenommen – es gab sie schon.**
`core/automation.py:find_conflicts` rechnet sie im Hub,
`/api/automations/conflicts` liefert sie, und der Bildschirm zeigt sie
samt Quittieren. Beim Bauen entstand die Prüfung ein zweites Mal in der
App: genau der Fehler, wegen dem es die CLAUDE.md gibt. In
`lib/ablaufhilfen.ts` steht seither ein Absatz, der auf die richtige
Stelle zeigt.

Stellen: `app/src/lib/ablaufhilfen.ts`, `app/src/screens/AutomationsScreen.tsx`, `app/src/screens/automations/editor.tsx`

## Push-Nachrichten (318–327)

### 318–327 ✓ erledigt (283e0c2)

Die Kette zwischen «der Hub will melden» und «das Telefon brummt» hatte
genau einen Schalter: abbestellt oder nicht, ganz oder gar nicht, für
immer.

Neu: **Ruhezeit je Person** (320) mit einer namentlich aufgezählten
Liste dessen, was sie nie aufhält – Alarm, Wasser, Klingel, ein
weinendes Kind, der Timer. Eine Ruhezeit, die den Wasseralarm
verschluckt, ist ein Fehler, kein Komfort. **Stillstellen auf Zeit**
(325), das von selbst abläuft: Wer im September den Trockner abbestellt,
merkt es im März nicht mehr. **Tagesdeckel** (326), dessen Zählerstand
den Neustart übersteht – sonst wäre ein Update das Rezept, ihn zu
umgehen. **Bündeln** (319): Der Wächter prüft einmal je Minute alles auf
einmal, und drei offene Fenster waren drei Vibrationen; die Klingel wird
bewusst nie gebündelt. **Vorschau und Testversand je Kategorie** (318),
erkennbar am «Probe:» vorn im Titel – ohne das läuft jemand los, weil
«Wasser gemeldet» auf dem Telefon steht. **Dringlichkeit sichtbar**
(321). **Alle Knöpfe durchgegangen** (322): zehn Kategorien haben einen
dazubekommen, drei Gruppen bleiben bewusst leer.

**Nichts geht dabei verloren** (324) – das war der gefährliche Teil:
Die Ruhezeit sortiert die Empfänger aus, `send` findet keine Tokens und
kehrt um, und die Meldung wäre nirgends gewesen, auch nicht im
Nachlesen.

Dabei ein echter Fehler gefunden: Unter «Wartung fällig» stand
«Erledigt», die Meldung schickt aber keine Gerätekennung mit – die App
fand nichts zu quittieren und tat schlicht nichts.

**327** ist die Runde über alle Meldungstexte: jede Kategorie hat ein
Beispiel, eine Gruppe, keinen zu langen Titel, kein «ß», jeder Knopf
gehört zu einer echten Kategorie, und was keine Ruhezeit aufhält, ist
auch dringend zugestellt.

Stellen: `hub/homepilot/core/pushruhe.py`, `pushbuendel.py`, `pushbeispiel.py`, `hub/tests/test_pushtexte.py`, `app/src/components/PushPrefs.tsx`

## Alarmanlage (329–337)

### 329, 330, 332, 336 ✓ war schon da

Eingangs- und Ausgangsverzögerung samt Countdown-Ring, der Verlauf, der
Probealarm und das Kamerabild in der Alarm-Nachricht.

### 331. Sabotage und Funkstille als eigener Zustand ✓ erledigt (9f36ab4)

Der Fall tarnt sich als Ruhe: Ein Funkkontakt am Kellerfenster meldet
sich nicht mehr, die Anlage steht weiter auf «scharf», die App zeigt ein
grünes Schild, und niemand erfährt, dass dort seit vier Stunden nichts
überwacht wird. Aus Sicht der Anlage ist das kein Ereignis – es kommt
bloss nichts mehr.

Geprüft wurde das bisher nur *vor* dem Scharfschalten. Jetzt läuft es im
Minutentakt weiter, und die blinden Flecken stehen im *Zustand*, nicht
nur in einer Nachricht: Eine weggewischte Meldung ist weg, ein grünes
Schild über einem stillen Sensor bleibt.

**Die Sirene bleibt dabei still**, und das weicht bewusst von dem ab,
was echte Anlagen tun: Um drei Uhr nachts wegen einer leeren Knopfzelle
geweckt zu werden, ist der schnellste Weg zu einer Anlage, die niemand
mehr scharf schaltet.

Stellen: `hub/homepilot/core/alarmwache.py`, `app/src/lib/alarmblind.ts`

### 334. Panikknopf ✓ erledigt (9f36ab4)

Ohne PIN – wer den Knopf drückt, ist in Bedrängnis, und eine Tastatur
zwischen Bedrängnis und Sirene ist ein Fehler. Aus jedem Zustand, auch
aus «unscharf»: Eine Anlage, die erst scharf geschaltet werden muss,
bevor man um Hilfe rufen kann, hilft nicht. In der App zwei Sekunden
Halten statt eines Tipps.

### 335. An die Anwesenheit gekoppelt ✓ erledigt (9f36ab4)

Der häufigste Fehler an einer Alarmanlage ist nicht ein Fehlalarm,
sondern eine Anlage, die niemand scharf geschaltet hat. Zwei Richtungen,
getrennt eingestellt, weil sie verschieden gefährlich sind – die Vorgabe
ist beidseits «vorschlagen». Zehn Minuten Nachlauf vor dem
Scharfschalten, keiner beim Heimkommen.

Stellen: `hub/homepilot/core/alarmanwesenheit.py`

### 337. Nachbericht ✓ erledigt (9f36ab4)

Zehn Minuten nach einem Alarm steht man in der Küche und weiss nicht
mehr, was passiert ist. Steht im Bericht «von selbst, ohne dass jemand
hinsah», ist das die wichtigste Zeile darin.

Stellen: `hub/homepilot/core/alarmbericht.py`

## Haus (340–352)

### 340. Sturm-Vorwarnung ✓ erledigt (861646d)

Der Sturmwächter fährt die Storen hoch und meldet danach, dass er es
getan hat. Was er nicht hochfahren kann, muss ein Mensch hereinholen:
der Sonnenschirm, die Kissen, das Trampolin. Der Zeitpunkt dafür stand
seit je in den Daten und wurde nie benutzt – `onset`. Jetzt kommt die
Vorwarnung vierzig Minuten vorher, mit den offenen Fenstern und der
Frage nach dem, was draussen steht.

Stellen: `hub/homepilot/core/sturmvorwarnung.py`

### 341, 342, 345, 349, 352 ✓ war schon da

Musikwecker (`core/musik.py`), Anwesenheitssimulation
(`integrations/presence_sim.py`), Gästemodus mit Besuch und Babysitter
zusammengeführt (`core/babysitter.py`), Ämtli-Sterne auf der Kinderseite
(`lib/aemtlisterne.ts`, Punkt 260) und der Monats- und Jahresrückblick
(`api/routes/rueckblick.py`, Punkt 253).

## Was dabei aufgefallen ist (353)

## Gutscheine, Abläufe, Push (369, 371-372, 375-379, 397)

Aus einer Liste von neunundvierzig Vorschlägen (App, User Experience,
Design, Gutscheine, Abläufe, Push, Alarm, selbst gewählt), die zuerst
selbst zu erstellen war. Zwei Durchsichten vorweg ersparten drei
Punkte: **368** (Gutschein-Adresse und Erinnerung in der Nähe) war
zwischen Vorschlag und Umsetzung schon über den Hauptzweig eingegangen;
**381** (Toast nach dem Speichern eines Ablaufs) und **385**
(Massen-Bearbeitung bei Gerätetausch) gab es bereits – `save()` ruft
schon `onNote(...)`, und «Gerät ersetzen» in den Geräte-Werkzeugen
aktualisiert längst Szenen, Abläufe, Raumzuordnung und Leuchtengruppen.

### 371. Sichere Buchungen ✓ erledigt (dc6fbc1)

Zwei Telefone, die im selben Moment abziehen, sahen beide denselben
alten Rest – wessen PUT zuletzt ankam, überschrieb die Buchung des
anderen wortlos. Jetzt führt die Route die Verläufe zusammen (an `at`
erkannt, `transaktionen_zusammenfuehren`) statt sie zu ersetzen, und
`left` folgt immer aus dem Verlauf, nie aus dem, was die App schickt.

### 372. Archiv ✓ erledigt (dc6fbc1)

Ein aufgebrauchter Gutschein wandert jetzt automatisch aus der Liste,
sobald eine frische Buchung ihn auf null bringt – und wieder heraus per
Knopf im Detail. Einen Tag nach dem Ablauf kommt eine letzte Meldung mit
dem Betrag, der weg ist, und der Gutschein wird archiviert; die Summe
verfallener Gutscheine steht jetzt auch im Monats- und Jahresrückblick.

### 375. Vorlagen je Laden ✓ erledigt (dc6fbc1)

Kategorie, Einheit und Einlöseart füllen sich beim zweiten Gutschein
desselben Ladens – nur beim Anlegen und nur, solange noch nichts anderes
eingestellt ist.

### 376. Stückgutscheine ✓ erledigt (dc6fbc1)

«1 einlösen» als eigener Knopf statt erst eine Eins eintippen und
bestätigen – der Normalfall bei Kinoeintritten.

### 377. Übergabe mit Annahme ✓ erledigt (dc6fbc1)

Der Besitzer wechselte bisher sofort, sobald jemand «Übergeben»
antippte – ein vertippter Name verschenkte den Gutschein an die falsche
Person. Jetzt ist es ein Vorschlag; erst die Annahme über eine eigene
Route ändert den Besitzer, mit Push-Nachricht an die eingeladene Person
und einem schmalen Auszug `/api/family/vouchers/eingehend` – der volle,
private Gutschein bleibt bis dahin unsichtbar für sie.

### 369. Nummer scannen ✓ erledigt (dc6fbc1)

`QrScanner` ist jetzt allgemein: `onText` lässt jeden gelesenen Code
durch statt nur das Einrichtungs-JSON. Ein Knopf beim Nummer-Feld
scannt die Karte statt sie abzutippen.

Dabei zwei echte Fehler gefunden: `alsGutschein()` liess `art` und
`storniert` jeder Buchung beim Einlesen vom Hub unter den Tisch fallen
– nach jedem Neuladen sah eine Rücknahme wie ein gewöhnlicher Abzug aus.
Und `QrScanner` liess seine Sperre gegen doppeltes Auslösen über einen
Neuöffnen-Zyklus hinweg stehen – ein zweiter Scan hätte still nichts
mehr gemeldet.

### 378. Unbekannte Bausteine ablehnen ✓ erledigt (50e7ed7)

Ein Tippfehler im Aktions- oder Bedingungstyp liess sich bisher
speichern – der Ablauf lief dann und tat nichts, nur ein `log.warning`
beim Ausführen verriet es. Jetzt prüft `core/ablaufpruefung.py` beim
Speichern rekursiv gegen die bekannten Wörter und weist mit 400 ab.
Auslöser bleiben aussen vor – ihre Formen sind über zu viele Stellen
verteilt, um sie vollständig und ohne falsche Abweisungen aufzuzählen.

### 379. Eigene Nachtruhe-Stunden je Ablauf ✓ erledigt (50e7ed7)

`quiet_from`/`quiet_to` (0-23) statt der festen 22-8 Uhr – ohne Angabe
gilt weiter die Vorgabe, und die Nachtruhe des ganzen Hauses bleibt für
alle anderen Stellen unverändert.

### 397. «Heute nicht mehr» aus der Mitteilung ✓ erledigt (50e7ed7)

Ein dritter Knopf neben «Später»/«Erledigt», stellt die ganze Kategorie
für den Rest des Tages still – ohne den Umweg über Konto →
Benachrichtigungen.

### 398-400, 403, 407. Alarmzonen, eigene PIN je Person, Zwangs-PIN, Sensor-Testlauf, Fehlalarm-Statistik ✓ erledigt (e80e296)

Fünf Punkte auf einmal, weil sie an denselben Stellen sitzen
(`integrations/alarm.py`, `alarm_rules.py`):

- **398 Zonen** – jeder Sensor trägt jetzt ein `zone`-Feld (frei
  eingebbar, kein fester Katalog), `arm()` nimmt eine Zone entgegen und
  wertet nur deren Sensoren aus. Ohne Zone verhält sich alles wie
  bisher - die Übersichtsroute meldet die bereits vergebenen Zonen zum
  Anwählen, damit niemand neue Schreibweisen erfindet.
- **399 eigene PIN je Person** – `set_pin` war bisher eine einzelne,
  geteilte PIN. Jetzt legt jede Person ihre eigene an
  (Selbstbedienung); eine fremde zu setzen bleibt
  `MANAGE_USERS` vorbehalten. `check_pin` prüft alle hinterlegten PINs
  und meldet zurück, wer entschärft hat - auf einem geteilten Gerät
  überschreibt das die sonst passende Vermutung, auf dem eigenen
  Telefon bleibt die eigene Identität massgebend.
- **400 Zwangs-PIN** – eine zweite, unauffällige PIN, die genauso
  entschärft, aber im Hintergrund eine eigene Meldung nur an die
  *anderen* Bewohner auslöst (nie ans eigene Telefon - eine Nachricht
  dort wäre der Zwang selbst). Setzbar erst, wenn die eigene normale
  PIN schon existiert, und nicht identisch mit ihr.
- **403 Sensor-Testlauf** – nur bei unscharfer Anlage startbar: jeden
  gewählten Sensor einmal auslösen, der Hub hakt beim Eintreffen ab.
  Verhindert das «scharf gestellt, aber der Fenstersensor hängt seit
  Wochen» - ohne dafür die Anlage scharf zu stellen.
- **407 Fehlalarm-Statistik** – `alarmbericht.fehlalarm_kandidaten()`
  geht den Verlauf chronologisch durch und zählt, welcher Sensor
  auffällig oft schnell (< 60 s) und ohne dass die Eskalation je lief
  entschärft wurde. Die neue Route löst die Gerätekennung zum Namen
  auf; in der App ein «Auf verzögert stellen»-Knopf direkt bei der
  Kandidatenzeile.

Dazu, weil unmittelbar zusammenhängend: `pin_users` in der Übersicht
(wer hat überhaupt eine PIN gesetzt), und eine reale Alterung behoben -
`set_pin`/`set_duress_pin` schrieben bisher nur in `hub.data`, ohne den
gecachten Anlagenzustand zu erneuern; eine frisch gesetzte PIN fehlte
in der Übersicht bis zur nächsten Zustandsänderung.

**401 (Zeitfenster für automatisches Scharfstellen)** stand schon vor
dieser Runde im Code - keine eigene Arbeit nötig.

### 391. Eskalation bei einem Wassermelder, der nass bleibt ✓ erledigt, verengt

Ursprünglich als allgemeine Quittungs-Verfolgung gedacht - dafür hätte
`push.py`, `pushverlauf.py` und eine neue, hausweite Route eine
Quittierung je Meldung mitschreiben müssen, ein Umbau für sich. Verengt
auf den einen Fall, in dem das Fehlen am teuersten ist: Wasser. Der
Melder selbst sagt, ob noch jemand nachgesehen hat - bleibt er nach der
ersten Meldung `LECK_ESKALATION_MINUTEN` (15) am Stück nass, kommt eine
zweite, eindringlichere («Immer noch nass») statt stillem Weiterlaufen.
Trocknet er zwischendurch, zählt ein erneutes Nasswerden als neuer
Fall. Keine Quittung nötig, kein neues Datenmodell - nur ein Merker im
Wächter (`_leak_since`, `_leak_escalated`), analog zum bestehenden
Muster bei offenen Fenstern.

### Eine Nummer, zweimal vergeben (341, 345)

Die 49-Punkte-Liste dieses Auftrags zählte ab 338 weiter, weil die
Werkbank zu dem Zeitpunkt bei 267 endete. Während der Umsetzung liefen
aber weitere Commits ein, die 268–353 unabhängig davon nachtrugen -
darunter «341, 342, 345, 349, 352» (Zeile oben) mit ganz anderem
Inhalt. Die Kollision fiel erst auf, als die Punkte unten schon
gebaut, getestet und mit «Punkt 341»/«Punkt 345» im Code kommentiert
waren. Umzunummerieren hätte geheissen, bereits gepushte Commits samt
ihren Codekommentaren nachträglich zu ändern - mehr Risiko als der
Nutzen einer sauberen Zahl. Die Einträge unten bleiben darum bei 341
und 345, mit diesem Verweis als Auflösung. Künftige Funde aus dieser
Liste zählen ab 423 weiter, nicht mittendrin.

### 341 (App-Liste). Gleichzeitiges Bearbeiten an Familienlisten absichern ✓ erledigt

Familienlisten wurden per PUT ganz überschrieben - speichern zwei
Telefone denselben Eintrag kurz nacheinander, gewann bisher schlicht,
wer zuletzt sendet, und trug dabei still den Stand von vor der ersten
Änderung zurück. Jeder Eintrag trägt jetzt `updated` (vom Hub gesetzt);
`family_update` vergleicht den mitgeschickten Stempel mit dem
gespeicherten (`core/gleichzeitig.py`, `stempel_passt`) und weist mit
409 ab, wenn sie auseinanderlaufen - weich für ältere Apps und nie
zuvor gespeicherte Einträge, die den Stempel nicht kennen.
`useFamilienablage.update()` (`screens/family/ablage.ts`) trägt ihn
automatisch in jede Änderung ein (`lib/familiecache.ts`, `mitStempel`)
und lädt bei 409 neu. Bewusst aussen vor: die schnellen Häkchen und
Mengenänderungen auf der Startseite (`hooks/useFamilienlisten.ts`) -
einzelne, meist additive Felder, bei denen «wer zuletzt» kein echter
Verlust ist, anders als ein frei getippter Text.

### 344. Die Prüfwerkzeuge aus der App aufrufbar ✓ erledigt

`storencheck`, `livecheck`, `tvcheck`, `saugercheck`, `pushcheck`
brauchten `docker exec`. Die neue Route `/api/diagnose/{werkzeug}` baut
sie nicht um - sie lesen schon heute Token und Host aus derselben
Konfiguration wie der Hub selbst und sprechen ihn über HTTP an wie
jeder Client. Die Route startet dasselbe Programm als Unterprozess im
selben Container und reicht die Textausgabe unverändert weiter; die
zwei dokumentierten Sonderläufe (`--funk`, `--kalt`) über eine
Flag-Allowlist je Werkzeug. Besitzer-Ebene, weil die Ausgabe
Token-Stände und rohe Gerätezustände nennt. Ein neuer Bildschirm
(`DiagnoseScreen.tsx`) unter Einstellungen → Prüfwerkzeuge zeigt sie.

### 345 (App-Liste). Ein gemeinsamer Takt statt eigener setInterval ✓ erledigt

`useTakt` (Werkbank 241) hält im Hintergrund an und lädt beim
Zurückkommen sofort einmal neu - sieben Stellen bauten sich trotzdem
weiter ihren eigenen `setInterval`: Kamerawand, BesuchKarte,
Fortschritt, medienextras, `useSensorlinien`, der Aufnahme-Ticker in
OverviewScreen und der Bandtakt in FamilyScreen. Am Wandtablet, das
durchgehend läuft, macht das den Unterschied. Bewusst nicht angefasst:
Der Update-Poll in SystemScreen.tsx - der Kommentar dort begründet,
warum er gerade im Hintergrund nicht schweigen darf.

### 357. Einführungskapitel «Was das Haus von selbst tut» ✓ erledigt

Ein vierter Schritt in der Einführung - Nachtruhe, Abläufe,
Alarm-Kopplung -, genau das überrascht neue Mitbewohner am meisten,
wenn ein Licht ohne Tipp angeht. `EINFUEHRUNG_STAND` auf 3, damit es
auch sieht, wer die Einführung längst weggeklickt hat.

### 362. Feste Ziffernbreite auch in Listen ✓ erledigt

Punkt 296 gab der grossen Kennzahl feste Ziffernbreite; Listen mit
Beträgen (Gutscheine, Energie) blieben aussen vor - eine Liste ruckte
seitwärts, sobald sich eine Ziffer änderte. `betragGross`,
`betragEinheit`, `detailZahl`, `verlaufBetrag` (Gutscheine) sowie
`factValue`, `rowValue` (Energie) bekommen dieselbe Auszeichnung; ein
Test liest die Stildefinitionen und hält es fest.

### 365. Ein Umriss statt der Leere beim allerersten Öffnen ✓ erledigt

Abläufe hatte den Umriss (Punkt 284) schon - Familie fiel beim ersten
Öffnen (weder Zwischenspeicher noch Hub haben geantwortet) auf die
Leer-Ansicht jedes einzelnen Moduls zurück und sah aus, als gäbe es
siebzehn leere Listen. `stand` ist für genau diesen Fall `null`
(`screens/family/ablage.ts`) - jetzt steht dort ein Umriss.

### 366. Kontrast der Signalfarben auf dem Verlauf ✓ erledigt

Der Kontrasttest rechnete bisher nur weisse Schrift direkt auf dem
Verlauf (`onGradient`). Nachgerechnet zeigt sich, warum nie Rot oder
Orange: Ein fester Farbton kann nicht zugleich gegen das helle und das
dunkle Ende eines Verlaufs abstechen - im Hellen und im Sand-Bild sinkt
roh aufgelegtes Rot/Orange auf rund 1. Genau das traf auf die
Unwetterwarnung der Startkarte zu (`TopStrip.karteWarn`); sie bekommt
jetzt einen deckenden Grund (`karteWarnPille`) - im Hellen steigt der
Kontrast von 1.1 auf 3.4. Ein neuer Test hält je Palette fest, wie
schwach das rohe Rot/Orange bleibt, damit es nicht unbemerkt schwächer
wird.

### 367. Druckansicht für einen Ablauf ✓ erledigt

Ein Druck-Knopf neben Kopieren/Bearbeiten in den Abläufen, für den
Ordner oder den Babysitter. `ablaufseite.ts` zieht dieselben Sätze, die
schon im Editor mitlaufen (`ablaufsatz.ts`), in eine Liste auseinander
- Wenn, Nur wenn, Dann, Sonst - neben das Rezeptblatt aus Punkt 191/149.

### 415. Personenbilder für die Anwesenheit ✓ erledigt

Ein Gesicht statt des Symbols in «Wer ist da». `core/personenbilder.py`
ist ein dünner Wrapper um `core/raumbilder.py` - Hashen, Entpacken,
Schreiben, Aufräumen sind für ein Zimmer und eine Person dasselbe
Rechnen, nur der Ordner ist ein anderer. Neue Routen unter
`/api/persons/{name}/image`: lesen darf jeder Angemeldete, setzen und
entfernen jeder für sich selbst, für eine fremde Person nur mit
`MANAGE_USERS`. App-seitig ein Bild-Knopf im Benutzer-Detail
(`components/Personenbild.tsx`), und TopStrip zeigt das Foto in der
Anwesenheitsliste, wo eines gesetzt ist.

### 419. Musik folgt der Person ✓ erledigt, verengt

Neuer Musik-Schritt `follow`: übernimmt den laufenden Radiosender einer
Box auf eine andere und pausiert die erste. Bewusst nur der Sender,
nicht «was auch immer gerade läuft» - eine Playlist oder ein
Streaming-Dienst liesse sich über keine der angebundenen Integrationen
hinweg ehrlich fortsetzen, ein Radiosender ist dieselbe Auskunft, die
auch ein Favorit schon nutzt (`play_radio`/`station`). Der Editor
bekommt zwei Boxenwähler (woher/wohin); eine Vorlage («Musik folgt:
Raum → Raum») schlägt den wahrscheinlichsten Weg vor - die erste Box in
den Raum mit einem eigenen Bewegungsmelder -, ausgeschaltet geliefert:
Welche zwei Räume gemeint sind, weiss nur der Haushalt.

### Nicht umgesetzt, mit Begründung

- **370** (Beleg-Erkennung aus einem Foto) – keine OCR-Anbindung; eine
  hinzuzufügen wäre eine grössere, eigene Entscheidung.
- **373** (eigenes Gutschein-Widget) – natives Modul, hier ohne
  Xcode/Gradle nicht verifizierbar zu bauen.
- **383** (Variablen im Ablauf) – ein eigener Schritt-Typ quer durch
  Hub-Logik und Editor-Oberfläche, vom Umfang vergleichbar mit dem
  ganzen Gutschein-Block dieser Runde.
- **389** (Posteingang für Push) – teilweise schon da: «Zuletzt
  gemeldet» in den Push-Einstellungen zeigt die letzten Meldungen,
  ohne Bilder und ohne eigenen Bildschirm.
- **392** (kritische Meldungen als «critical alert») – braucht eine
  gesonderte Berechtigung von Apple. Vorbereitet ist es (Punkt 512):
  Eine Kategorie lässt sich auf «kritisch» stellen, die App fragt die
  Erlaubnis dafür beim Anmelden mit, und der Hub schickt den kritischen
  Ton, sobald `push.critical_alerts: true` in der config.yaml steht.
  Fehlt nur noch der Antrag bei Apple und das Entitlement in der Hülle.
- **405** (Watch-App) – ohne Xcode/watchOS-Werkzeuge hier nicht
  verifizierbar zu bauen.
- **353/340** (Lauftext misst sich falsch) – zwei frühere Versuche
  stehen oben als gescheitert; ohne eine mit Messung belegte dritte
  Fassung kein Versuch auf Verdacht.
- **363** (Abstandsraster als Test) – 913 Stellen im Code tragen heute
  eine nackte `padding`-Zahl statt eines `space`-Werts; sie alle auf
  das heutige, sehr kleine `space`-Raster (`gap`, `page`) umzustellen
  wäre ein Umbau quer durch die ganze Oberfläche, nicht ein Test dazu.
- **339** (DashboardScreen.tsx aufteilen) – bleibt bei «begonnen»
  (Punkt 268): mit 4417 Zeilen kaum gewachsen; ein sauberer Schnitt
  jetzt, obendrauf auf alles, was diese Runde sonst noch an dieser
  Datei geändert hat, wäre der riskanteste Einzelschritt der ganzen
  Liste gewesen.
- **354** (Widget-Rückmeldung) – natives WidgetKit/SwiftUI
  (`targets/widget/index.swift`), hier ohne Xcode nicht verifizierbar.
- **356, 359, 360, 361, 364** (Wisch-Übergänge am Rail,
  Kachelhöhen-Regel, Farbcodierung des Rails, Paletten-Bilddiff,
  iPhone-Quer) – alle fünf sind Layout- oder Design-Entscheidungen, die
  erst über mehrere Erscheinungsbilder und Bildschirmgrössen hinweg
  sichtbar richtig oder falsch sind; ohne eine Sitzung an der
  Browser-Probe mit echtem Hin- und Herschauen wäre das Raten statt
  Prüfen.
- **417** (Familienbuch als Jahresband) – ein eigenes Druck-Layout über
  Rezepte, Ämtli-Sterne und Kontakte eines ganzen Jahres hinweg; vom
  Umfang her ein eigener Auftrag, nicht mehr an die Reihe gekommen.

Stellen: `hub/homepilot/core/gutscheine.py`, `hub/homepilot/core/ablaufpruefung.py`, `hub/homepilot/core/automation.py`, `hub/homepilot/core/watchdog.py`, `hub/homepilot/core/watchrules.py`, `hub/homepilot/core/alarmbericht.py`, `hub/homepilot/core/gleichzeitig.py`, `hub/homepilot/core/personenbilder.py`, `hub/homepilot/api/routes/diagnose.py`, `hub/homepilot/integrations/alarm.py`, `hub/homepilot/integrations/alarm_rules.py`, `hub/homepilot/api/routes/family.py`, `hub/homepilot/api/routes/automations.py`, `hub/homepilot/api/routes/alarm.py`, `hub/homepilot/api/routes/users.py`, `app/src/lib/gutscheine.ts`, `app/src/screens/family/gutscheine.tsx`, `app/src/components/QrScanner.tsx`, `app/src/screens/automations/entwurf.ts`, `app/src/screens/automations/vorlagen.ts`, `app/src/lib/ablaufseite.ts`, `app/src/lib/mitteilungsknoepfe.ts`, `app/src/screens/AlarmScreen.tsx`, `app/src/screens/family/ablage.ts`, `app/src/lib/familiecache.ts`, `app/src/components/Personenbild.tsx`, `app/src/screens/DiagnoseScreen.tsx`

### 420. An der Kasse das Bild, das auf der Karte steht ✓ erledigt

*lohnt sich · Aufwand: klein · Hub + App*

«An der Kasse» (Punkt 299/300) zeichnete immer einen Strichcode - auch
für die Gutscheine, die auf der Karte einen QR-Code tragen. Aus einem
QR-Inhalt einen Code 128 zu machen ist keine Übersetzung: Die Kasse
erwartet das eine Bild und bekommt das andere. Gemerkt hat man es dort,
wo die Schlange steht.

Am Gutschein steht neu, womit die Kasse liest. Die App erfährt es aus
zwei Quellen, und die verlässlichere ist die stille: Beim Scannen
meldet `expo-camera` die gelesene Schrift ohnehin mit - sie wandert
jetzt durch `onText` bis ans Formular, das sich selbst umstellt. Von
Hand geht es darunter, gleich bei der Nummer.

Zwei Entscheidungen, die dahinter stecken:

**Ohne Angabe entscheidet die Nummer.** Sonst hätten alle Gutscheine
von vor dieser Frage weiter den falschen Code gezeigt. Was aussieht wie
eine Adresse oder länger als vierundzwanzig Zeichen ist, wird als
QR-Code gezeigt - als Code 128 wären das über dreihundert Module, auf
sieben Zentimetern Bildschirm dünner als ein Fünftelmillimeter je
Modul. Gezeichnet würde er trotzdem; gelesen von keiner Kasse.

**Nur ein gelesener QR-Code wird zu einem QR-Code.** Datamatrix und
Aztec kann die App nicht zeichnen, und sie als QR auszugeben hiesse, an
der Kasse ein Bild zu zeigen, das dort nie stand. Was daraus kein
Strichcode werden kann, fängt die Regel oben am Inhalt wieder ab.

Der QR-Code selbst kostete nichts: `react-native-qrcode-svg` steckt
seit dem Gäste-WLAN im Paket, ist reines JavaScript über
react-native-svg und rührt die `runtimeVersion` nicht an.

Nachgewiesen rot: Mit dem alten Verhalten (immer Strichcode) fallen
zwei der vier Messungen in `Kassencode.test.tsx` um. Ein Prüfstand, der
nie rot wird, ist keiner.

Stellen: `app/src/lib/strichcode.ts`, `app/src/components/Kassencode.tsx`, `app/src/components/QrScanner.tsx`, `app/src/screens/family/gutscheine.tsx`, `hub/homepilot/core/gutscheine.py`

# Teil IX: Fünfundachtzig Vorschläge (421–505), umgesetzt

Die achtundvierzig Punkte dieser Runde, die gebaut wurden. Was davon
offen blieb, steht in `werkbank.md` - dieselben Bereiche, dieselben
Nummern.

Ein Punkt ohne Häkchen-Kürzel heisst nicht «vielleicht»: In dieser Datei
steht nur, was fertig ist. Wo sich beim Bauen zeigte, dass etwas schon
da war, steht es beim Punkt selbst - das ist mehrfach vorgekommen und
ist der Grund, aus dem die CLAUDE.md mit «Schau nach, ob es das schon
gibt» anfängt.

## App allgemein (421-430)

**421. Die Browser-Probe sieht zwei Seiten von zwölf.** Gemessen werden
Startseite, Räume und der Fernseher-Fall. Familienseite, Alarm, Abläufe
und Gutscheine - die vier Bildschirme mit den meisten Formularen und
den längsten Listen - kommen nie vor. Ein seitlicher Überlauf in der
Gutschein-Liste auf dem iPhone fällt heute erst auf, wenn jemand mit
einem iPhone davorsteht. Stellen: `scripts/probe.mjs`

**423. `FamilyScreen.tsx` ist mit 4851 Zeilen die grösste Datei im
Baum** - grösser als die Startseite, für die Punkt 268/339 den Schnitt
schon beschreibt. Die Startseite hat immerhin `screens/dashboard/`; die
Familienseite hat `screens/family/` und benutzt es nur zur Hälfte. Wer
dort etwas ändert, liest eine Datei, die auf keinen Bildschirm passt.
Stellen: `app/src/screens/FamilyScreen.tsx`, `app/src/screens/family/`

**426. `hub.data` wächst, und niemand sieht zu.** Abläufe, Verlauf,
Familienlisten, Clip-Verweise und das Zugriffsprotokoll liegen in einer
Datei, die bei jedem Schreiben ganz gelesen und ganz geschrieben wird.
Die Platten-Warnung meldet, wenn es zu spät ist; was fehlt, ist die
Zahl davor - welche Sammlung wie viele Zeilen hat und welche in diesem
Monat am stärksten gewachsen ist. Stellen:
`hub/homepilot/core/persistence.py`, `hub/homepilot/api/routes/diagnose.py`

**430. Der Update-Knopf baut `main`, und die App sagt es nicht.** Das
steht in CLAUDE.md, aber wer auf einem Zweig arbeitet und auf Update
drückt, sieht einen erfolgreichen Bau ohne seine Änderung - genau der
Fehler, für den es diese Datei gibt. Unter *System*, direkt beim Knopf,
gehört hin, welcher Zweig gebaut wird und wann er zuletzt etwas
bekommen hat. Stellen: `app/src/screens/SystemScreen.tsx`,
`deploy/rebuild-hub.sh`

## Gestaltung (441-450)

**442. Fünf Erscheinungsbilder, ein Kontrastnachweis.** Hell, dunkel,
Pink, Mitternacht, Sand - geprüft wird der Hellmodus. Pink und Sand
sind die beiden, bei denen ein grauer Text auf hellem Grund durchfällt,
und niemand misst es. Stellen: `app/src/theme.tsx`,
`docs/wcag-audit-sonnenberg-baar.md`

**443. Zustandsübergänge sind weiterhin offen (Punkt 292).** Eine
Kachel springt von aus auf an. Was dazwischen fehlt, ist nicht Zierrat:
Der Sprung ist der Grund, warum man zweimal tippt - man hat nicht
gesehen, dass beim ersten Mal schon etwas geschah. Stellen:
`app/src/components/EntityCard.tsx`

**444. Die Signalfarben tragen zu viel.** Rot heisst Alarm, Fehler,
abgelaufen, offen und zu warm. Wer Rot sieht, weiss nicht, ob er
aufstehen muss. Eine Stufe dazwischen - «schau mal» gegen «jetzt» -
trennt das teuerste Signal vom häufigsten. Stellen:
`app/src/theme.tsx`, `app/src/components/Zustand.tsx`

**445. Das Wandpanel bekommt das Telefonlayout mit mehr Spalten.**
Ein Bildschirm, der immer an ist und aus zwei Metern gelesen wird,
braucht andere Schriftgrössen als eine Hand voll iPhone - nicht dieselben,
breiter verteilt. Stellen: `app/src/theme.tsx`,
`app/src/screens/DashboardScreen.tsx`

**448. Die Kachelhöhe hängt am Inhalt.** Eine Reihe mit einem
zweizeiligen Namen steht anders als die daneben. Punkt 359 nennt das
und verschiebt es auf eine Sitzung an der Probe; die Messung dafür wäre
eine Zeile und ginge heute. Stellen: `scripts/probe.mjs`,
`app/src/components/RoomCard.tsx`

## Gutscheine (451-460)

**451. Ein Gutschein kennt nur Franken und Stück.** Wer in Konstanz
einkauft oder online in Euro bestellt, trägt den Betrag als Zahl ohne
Währung ein - und die Summe oben zählt Euro zu Franken. `UNITS` um
eine Währung zu erweitern ist wenig Arbeit; die Summe dann ehrlich zu
trennen ist die eigentliche Entscheidung. Stellen:
`hub/homepilot/core/gutscheine.py`, `app/src/lib/gutscheine.ts`

**452. Ein Gutschein hat genau einen Code.** Manche Karten tragen
Nummer *und* PIN, manche einen Code je Teilbetrag, Kinokarten oft eine
Nummer je Eintritt. Heute steht alles zusammen in einem Feld, und an
der Kasse liest man vor, was die App zeichnet. Stellen:
`hub/homepilot/core/gutscheine.py`, `app/src/components/Kassencode.tsx`

**454. Es gibt keine Jahresbilanz.** `verfallen_zeitraum` rechnet, was
in einem Zeitraum verfallen ist - gezeigt wird es nirgends
zusammengefasst. «2026: 340 Franken eingelöst, 80 verfallen» ist die
eine Zahl, die das ganze Modul rechtfertigt oder widerlegt. Stellen:
`hub/homepilot/core/gutscheine.py`, `app/src/screens/HausRueckblick.tsx`

**455. Ein aufgebrauchter Gutschein verschwindet nicht von selbst.**
Rest null, seit vier Monaten - er steht weiter in der Liste, bis
jemand archiviert. Bei den Familienlisten räumt Punkt 170 das Erledigte
von selbst weg; hier nicht. Stellen: `app/src/lib/gutscheine.ts`,
`hub/homepilot/core/gutscheine.py`

**456. Doppelt erfasste Gutscheine fallen niemandem auf.** Zwei
Personen tragen dieselbe Karte ein - einmal privat, einmal für die
Familie -, und ab dann stimmt keine Summe mehr. Gleiche Nummer plus
gleicher Laden ist ein sicherer Hinweis, und die Rückfrage beim
Speichern kostet nichts. Stellen: `app/src/lib/gutscheine.ts`

**457. «Fast leer» ist kein Zustand.** Zwölf Franken Rest bei Interdiscount
sind praktisch verfallen: Man löst sie nie ein, weil man nie etwas für
zwölf Franken braucht. Eine eigene Stufe neben «bald» - mit dem
Vorschlag, den Rest beim nächsten Einkauf mitzunehmen - holt genau das
Geld zurück, das sonst still liegen bleibt. Stellen:
`app/src/lib/gutscheine.ts`

**459. Der Beleg ist eine Sackgasse.** Seit Punkt 266 hängt eine Datei
am Gutschein, und mehr passiert damit nicht. Wer die Karte verliert und
beim Laden nachfragt, braucht Beleg, Nummer und Kaufdatum zusammen als
Mail oder PDF - drei Tipper, die heute abtippen heissen. Stellen:
`app/src/screens/family/gutscheine.tsx`, `hub/homepilot/core/dateien.py`

**460. Privat heisst privat - auch beim Sichern nicht.** Die Sicherung
nimmt `hub.data` mit, und darin stehen die privaten Gutscheine im
Klartext. Das widerspricht nicht dem Versprechen des Moduls, aber
niemand hat es je ausgesprochen. Entweder steht es in der Sicherung
oder es steht in der Dokumentation - beides nicht ist die schlechteste
Variante. Stellen: `hub/homepilot/core/snapshots.py`,
`hub/homepilot/core/gutscheine.py`

## Abläufe (461-470)

**461. Ein laufender Ablauf lässt sich nicht anhalten.** «Gute Nacht»
mit drei Wartezeiten läuft zwölf Minuten. Wer nach der ersten Minute
merkt, dass noch jemand im Wohnzimmer sitzt, hat keinen Knopf - der
Ablauf fährt die Storen trotzdem. Die drei Wiederanlauf-Arten (`single`,
`restart`, `queued`) regeln den zweiten Auslöser, nicht den Abbruch.
Stellen: `hub/homepilot/core/automation.py`,
`hub/homepilot/api/routes/automations.py`

**462. Ein Widerspruch fällt erst in der Liste auf, nicht beim
Speichern.** `core/konflikte.py` sammelt gegensätzlich geschaltete
Geräte, und man quittiert sie dort. Im Editor selbst - in dem Moment,
in dem der Widerspruch entsteht - steht nichts. «Dieses Gerät schaltet
um 22:00 auch Ablauf ‹Gute Nacht›» wäre dieselbe Auskunft, eine Woche
früher. Stellen: `hub/homepilot/core/konflikte.py`,
`app/src/screens/automations/editor.tsx`

**463. Es gibt keine Variablen (Punkt 383) - und einen kleinen Ersatz
dafür.** Der ganze Schritt-Typ ist ein eigener Auftrag. Vorziehen liesse
sich das Stück, das die Hälfte der Wünsche deckt: dass eine Nachricht
den Wert eines anderen Geräts als Platzhalter tragen darf, nicht nur
den des Auslösers. Stellen: `app/src/screens/automations/entwurf.ts`,
`hub/homepilot/core/automation.py`

**464. Ein Ablauf lässt sich nicht befristen.** «Bis Ende der Ferien»,
«nur diese Woche» - heute schaltet man ihn ein und vergisst ihn. Der
Ferienmodus (Punkt 156) löst das für einen einzigen Fall; ein
Ablaufdatum gehört an jeden Ablauf, und der Hub schaltet ihn dann selbst
wieder ab. Stellen: `hub/homepilot/core/automation.py`

**465. Ein Schritt, der scheitert, meldet sich nicht.** Ist die Store
nicht erreichbar, steht das im Lauf-Verlauf - und sonst nirgends. Ein
«Gute Nacht», das zur Hälfte lief, ist schlechter als eines, das gar
nicht lief: Man glaubt, das Haus sei zu. Stellen:
`hub/homepilot/core/automation.py`, `hub/homepilot/core/push.py`

**466. Abläufe kennen keine Reihenfolge untereinander.** Zwei, die um
07:00 starten, laufen in der Reihenfolge, in der sie zufällig in der
Liste stehen. Solange das nirgends steht, ist es kein Verhalten,
sondern ein Zufall, auf den sich irgendwann jemand verlässt. Stellen:
`hub/homepilot/core/automation.py`

**467. Der Editor hat kein Zurück innerhalb einer Sitzung.**
Zurückholen gibt es - aber nur für gespeicherte Fassungen. Wer drei
Schritte umstellt, die Bedingung ändert und es dann doch anders will,
muss abbrechen und von vorn beginnen. Bei einem Ablauf mit zwölf
Schritten ist das der Grund, warum man ihn lieber nicht anfasst.
Stellen: `app/src/screens/automations/editor.tsx`

**470. Die Zeitbedingung kennt Feiertage, aber keine Schulferien.**
`except_holidays` gibt es seit Punkt 154, und die Luzerner Schulferien
liegen im Hub (`core/schulferien.py`) - benutzt werden sie nur von der
Simulation. «Wecklicht um 06:30» ist im Juli falsch, und heute stellt
das jemand von Hand ab. Stellen: `hub/homepilot/core/automation.py`,
`hub/homepilot/core/schulferien.py`

## Push-Benachrichtigungen (471-480)

**471. Einstellungen gelten je Benutzer, nicht je Gerät.** Wer sich mit
Telefon und iPad anmeldet, bekommt auf beiden dasselbe - auch die
Ruhezeit gilt für beide gleich. Das iPad liegt nachts im Wohnzimmer und
darf klingeln; das Telefon liegt neben dem Bett. `PushDevice` trägt
bereits `label`, die Einstellungen hängen aber am Namen. Stellen:
`hub/homepilot/core/push.py`, `hub/homepilot/core/pushruhe.py`

**472. Es gibt keinen Posteingang (Punkt 389 zu Ende gedacht).**
«Zuletzt gemeldet» steht in den Push-Einstellungen, ohne Bild, ohne
Knöpfe, ohne Ort. Eine weggewischte Klingel ist damit endgültig weg,
obwohl das Standbild im Hub liegt. Stellen:
`hub/homepilot/core/pushverlauf.py`, `app/src/components/PushBlatt.tsx`

**475. Eine Meldung weiss nicht, ob sie angekommen ist.** Expo liefert
Quittungen, `parse_receipts` liest sie - für tote Token. Dass eine
wichtige Meldung bei niemandem ankam, führt zu keinem zweiten Weg und
zu keinem Hinweis. Beim Alarm ist das der teuerste stille Fehler, den
das System hat. Stellen: `hub/homepilot/core/push.py`

**477. Die Kategorienliste wächst schneller als ihre Gruppen.** Über
vierzig Kategorien in acht Gruppen, und die Einstellungen zeigen sie
als lange Liste mit Schaltern. Wer etwas abstellen will, sucht - und
schaltet im Zweifel die Gruppe ab, in der auch das Wichtige steckt.
Stellen: `app/src/components/PushPrefs.tsx`,
`hub/homepilot/core/push.py`

**478. Ein Knopf unter der Meldung wirkt für alle.** «Ich mach's» ist
genau richtig so. «Später» und «Passt so» sind es nicht: Wer nachts die
Batteriewarnung wegdrückt, drückt sie auch dem anderen weg - der sie am
Morgen gebraucht hätte. Stellen: `hub/homepilot/core/push.py`,
`app/src/lib/mitteilungsknoepfe.ts`

**479. Die Ruhezeit kennt Stunden, nicht Tage.** Eine Zahl von-bis für
die ganze Woche. Samstagmorgen ist nicht Dienstagmorgen, und die
Ferienwoche ist keine Arbeitswoche. Stellen:
`hub/homepilot/core/pushruhe.py`

**480. Kritische Meldungen sind bewusst nicht möglich (Punkt 392) - und
niemandem gesagt.** Ohne Apples Berechtigung hält ein aktiver Fokus den
Alarm auf. Wer die Anlage scharf schaltet, sollte einmal lesen, dass
ein «Nicht stören» sie stumm stellt - das ist keine Technikfrage,
sondern eine Sicherheitsauskunft. Stellen:
`app/src/components/PushPrefs.tsx`, `app/src/screens/AlarmScreen.tsx`

## Alarmanlage (481-490)

**481. Die Sirene wird nie geprüft.** Es gibt einen Sensortest (Punkt
403) und einen drei Sekunden langen Ton beim Prüfen der Aktionen. Was
fehlt, ist der regelmässige Selbsttest: eine Sirene, die seit dem
Einbau nicht mehr geheult hat, heult vielleicht auch beim Einbruch
nicht. Einmal im Quartal, mittags, drei Sekunden - und ein Eintrag, der
es festhält. Stellen: `hub/homepilot/integrations/alarm.py`

**482. Es gibt kein Vorlauf-Bild.** Beim Auslösen beginnt die Aufnahme
(`_start_clip`) - also erst, wenn schon jemand drin ist. Die
interessanten fünf Sekunden liegen davor, und Protect hält sie
ohnehin vor. Stellen: `hub/homepilot/core/cliparchiv.py`,
`hub/homepilot/core/streams.py`

**484. Der Nachbericht bleibt im Haus.** Punkt 337 schreibt zusammen,
was bei einem Alarm geschah. Für die Polizei oder die Versicherung
braucht es dasselbe als Blatt mit Zeiten, Bildern und Sensoren - und
zwar in der Stunde danach, nicht drei Tage später aus der Erinnerung.
Stellen: `hub/homepilot/core/alarmbericht.py`

**485. Fehlalarme werden gezählt, nicht ausgewertet.** Die Statistik
(Punkt 407) sagt, wie viele es waren. Welcher Sensor sie verursacht hat
und ob er in einem Modus besser schweigen sollte, muss man sich selbst
zusammenreimen. Stellen: `hub/homepilot/integrations/alarm.py`,
`hub/homepilot/core/alarmbericht.py`

**486. Die Anlage ist nur in der App zu bedienen.** Widget und Knopfwand
tragen Licht und Szenen; das Scharfschalten fehlt - vermutlich aus
gutem Grund, aber nirgends aufgeschrieben. Unscharf am Widget wäre
gefährlich, scharf zu schalten nicht. Stellen:
`app/targets/widget/index.swift`, `app/src/lib/auto.ts`

**487. Die Eingangsverzögerung sagt nicht, wie viel Zeit bleibt.** Sie
läuft im Hub und ist dort korrekt. Wer zur Tür hereinkommt, sieht sie
erst, wenn er die App öffnet - dann sind zehn der dreissig Sekunden
weg. Ein Ton, der schneller wird, tut dasselbe ohne Bildschirm.
Stellen: `hub/homepilot/integrations/alarm.py`,
`hub/homepilot/core/klingelton.py`

**488. Es gibt keinen Haustier-Modus.** Für den Saugroboter gibt es
einen (`_sauger_deckt`, `DURCHBRUCH`) - und die Überlegung dahinter
passt eins zu eins auf eine Katze: Kameras, die Tiere erkennen,
schweigen; Melder, die es nicht können, sind ehrlich ausgenommen.
Stellen: `hub/homepilot/integrations/alarm_rules.py`

**489. Es gibt keinen Wartungsmodus.** Fensterputzen, ein Handwerker im
Haus, ein Umzugstag: Alles steht offen, und die einzige Antwort darauf
ist «ganz unscharf». Ein befristeter Modus, der sich am Abend von selbst
wieder scharf schaltet, ist der Unterschied zwischen einer Ausnahme und
einer Anlage, die seit dem Küchenumbau aus ist. Stellen:
`hub/homepilot/integrations/alarm.py`,
`hub/homepilot/integrations/alarm_rules.py`

**490. Ein Alarm wird nie von Hand eingeordnet.** Die
Fehlalarm-Statistik rät ihn sich aus: unter sechzig Sekunden entschärft,
mindestens dreimal - dann gilt der Sensor als Kandidat. Ein echter
Einbruch, den jemand schnell entschärft, zählt damit als Fehlalarm, und
ein Fehlalarm, den zehn Minuten lang niemand bemerkt, zählt als echt.
Die eine Frage beim Entschärfen - «war das echt?» - ersetzt die ganze
Schätzung. Stellen: `hub/homepilot/core/alarmbericht.py`,
`app/src/screens/AlarmScreen.tsx`

## Selbst gewählt (491-505)

**491. Die drei Prüfwerkzeuge des Hubs sind fünf.** `storencheck`,
`livecheck`, `tvcheck`, `saugercheck`, `pushcheck` - jedes einzeln über
`docker exec` aufzurufen, jedes mit eigener Ausgabe. Wer im Haus steht
und nicht weiss, woran es liegt, braucht eines: «prüf alles und sag
mir, was auffällt». Stellen: `hub/homepilot/`,
`app/src/screens/DiagnoseScreen.tsx`

**495. Ein Gerätename ist an fünf Stellen derselbe und nirgends
gemeinsam.** Wer ein Licht umbenennt, ändert die Kachel - Szenen,
Abläufe, Sprachbefehle und Widgets tragen den alten Namen weiter, bis
jemand sie einzeln anfasst. «Gerät ersetzen» kann das bereits; das
Umbenennen kann es nicht. Stellen:
`hub/homepilot/core/replace.py`, `hub/homepilot/core/registry.py`

**497. Die Kinderseite hat keine Grenze.** Es gibt die Rolle «Kind»
(Punkt 245) und eine eigene Seite. Was ein Kind darf - Licht im eigenen
Zimmer ja, Haustür nein, Alarm nie - steht heute in der Seite und nicht
in einer Regel, die der Hub durchsetzt. Stellen:
`hub/homepilot/core/users.py`, `app/src/lib/kindseite.ts`

**498. Der Gast-Zugang endet, das Aufgeräumte nicht.** Ein Gastpass
läuft ab (Punkt 246) - was er hinterlässt (Sitzungen, Protokolleinträge,
WLAN-Schein), bleibt. Nach einem Jahr Gästen ist das die längste Liste
im Haus. Stellen: `hub/homepilot/core/guestpass.py`,
`hub/homepilot/core/sessions.py`

**503. Eine neue Integration kostet mehr Papier als Code.**
`docs/neue-integration.md` beschreibt es gut - trotzdem sind es jedes
Mal dieselben acht Stellen: Modul, Registrierung, Entitätstypen, Test,
Demo-Fall, Dokumentation, Kachel, Symbol. Ein Gerüst-Skript, das die
acht anlegt, ist eine halbe Stunde Arbeit und spart sie bei jeder
weiteren Anbindung. Stellen: `hub/docs/neue-integration.md`,
`hub/homepilot/integrations/`

**504. Der Gremlin ist einer.** Der zappelige Fernseher hat gezeigt,
wozu ein bösartiges Demo-Gerät taugt. Es fehlen seine Geschwister: die
Store, die eine alte Stellung meldet; der Sensor, der Unsinn schickt;
die Anbindung, die zehn Sekunden braucht. Jeder von ihnen entspricht
einem Fehler, der hier wirklich passiert ist. Stellen:
`hub/homepilot/integrations/gremlin.py`

**505. Diese Datei steht an zwei Orten.** `CLAUDE.md` erklärt, wie hier
gearbeitet wird; `docs/werkbank.md` ist die Liste dessen,
was ansteht - und enthält längst mehr Begründung als Aufgabe. Was
erledigt und begründet ist, gehört in ein Archiv daneben; die Werkbank
selbst soll die Frage «was ist offen?» in dreissig Sekunden beantworten.
Heute beantwortet sie sie in zwanzig Minuten. Stellen:
`docs/werkbank.md`, `CLAUDE.md`

# Teil X: Aus derselben Woche, auf einem anderen Zweig (506–509)

Vier Punkte, die eine zweite Sitzung am selben Abend gebaut hat. Sie
stehen hier und nicht in einem der Teile darüber, weil sie erst beim
Zusammenführen der Zweige dazugekommen sind - und weil der erste von
ihnen die Geschichte erzählt, warum man vor dem Vergeben einer Nummer
nachsieht, was anderswo liegt.

*Diese Arbeit stand zuerst als Punkt 421 da. Zwei Sitzungen haben am
selben Abend dieselbe Nummer vergeben: hier für etwas Gebautes, dort für
den Anfang der fünfundachtzig Vorschläge darüber. Verschoben wurde
diese, weil sie allein steht - der andere Block hängt an 43 Dateien mit
«Punkt NNN der Werkbank» im Kommentar. Umnummeriert wird hier sonst
nie; wer «Punkt 421» sucht, findet ihn oben, und zwar als Vorschlag.*

### 506. Mehr Klingeltöne, und anhören darf man sie dort, wo man sitzt ✓ erledigt

*lohnt sich · Aufwand: klein · Hub + App*

Sechs Töne standen zur Wahl, und die Testtaste spielte sie auf den
**Boxen** im Haus. Beides zusammen macht das Aussuchen unmöglich: Zu
wenig Auswahl, um einen zu finden, den man mag - und wer ihn hören
will, muss neben der Küchenbox stehen, während das Telefon mit der
Auswahl im Wohnzimmer liegt. In der Praxis hat darum niemand
durchprobiert; es blieb beim ersten.

**Achtzehn statt sechs.** Dazugekommen sind Kuckuck-Nachbarn für den
klassischen Geschmack (Bim-Bam, Westminster, Glocke, Gong, Harfe,
Spieluhr), zwei nüchterne Signale (Piepser, Schiffshorn, Sirene) und
drei zum Schmunzeln (Fanfare, Roboter, «Alle meine Entchen»). Alle
weiterhin aus Zahlen gerechnet - kein Ton liegt als Datei im Abbild,
keiner braucht eine Lizenz.

**Eine Hüllkurve macht aus Zahlen einen Klang.** Ein Sinus mit flachem
Pegel klingt immer gleich; «Glocke» und «Hupe» wären dasselbe mit
anderen Frequenzen gewesen. Ein Klang trägt darum neu `abklingen`:
laut angeschlagen, dann ausschwingend. Glocken, Harfe und Gong haben
es, Hupe und Sirene bewusst nicht - eine Hupe, die ausschwingt, ist
keine Hupe mehr. Es kostet eine Multiplikation je Wert.

**Antippen spielt hier ab.** Ein Tipp auf einen Chip wählt den Ton
*und* spielt ihn auf dem Gerät in der Hand. Die alte Testtaste bleibt
daneben, heisst jetzt aber «Auf den Boxen» - sie beantwortet die andere
Frage, nämlich wie laut das im Flur ist. Wer nur zuhören darf (kein
Bearbeitungsrecht), hört trotzdem: Der Chip spielt, wählt aber nicht.

Zwei Dinge, die das billig gemacht haben:

- **Kein neues natives Modul.** `expo-video` steckt seit den Aufnahmen
  in der Hülle und spielt eine WAV-Datei wie ein Video. Damit bleibt
  `runtimeVersion` bei `"7"` - eine Erhöhung hätte einen
  TestFlight-Build nach sich gezogen, nur um sich Töne anzuhören.
  `expo-audio` kam nicht in Frage (Punkt 223: drei Tage schwarzer
  Start).
- **Das Token steht in der Adresse.** Audio-Player schicken keine
  eigenen Kopfzeilen mit - derselbe Weg wie bei den Aufnahmen
  (`lib/aufnahmeurl.ts`), und `token_from` in `api/server.py` liest
  ihn dort bereits.

Beim Erweitern der Liste ist «Kuckuck» einmal herausgefallen - ein
entfernter Schlüssel fällt still auf die Vorgabe zurück, die Wahl wäre
also weg gewesen, ohne dass es jemand merkt. Ein Test hält die sechs
ursprünglichen Schlüssel jetzt fest.

Stellen: `hub/homepilot/core/klingelton.py`, `hub/homepilot/api/routes/push.py`, `app/src/lib/klingeltonprobe.ts`, `app/src/components/Klingelprobe.tsx`, `app/src/components/Klingelprobe.web.tsx`, `app/src/components/PushRules.tsx`

### 507. Die Räume-Seite gehört den Räumen ✓ erledigt

*lohnt sich · Aufwand: klein · App*

(Geschrieben als 422/423 und sofort weitergerückt: Die Nummern gehören
den fünfundachtzig Vorschlägen oben, die eine andere Sitzung am selben
Abend vergeben hat. Dasselbe war schon der 421 passiert - wer hier eine
Nummer vergibt, sieht zuerst nach, was auf den anderen Zweigen liegt:
`python3 deploy/zweige.py pruefen`.)

Rechts neben den Raumkacheln stand die Spalte mit Wetter und
Hausmusik, und darüber zwei breite Schaltzeilen («Feste Reihenfolge»,
«Feste Raum-Reihenfolge»). Beides beantwortet keine Frage, die man auf
dieser Seite stellt: Wer «Räume» öffnet, sucht ein Zimmer.

**Die Spalte fällt weg** - aus demselben Grund, aus dem sie im offenen
Zimmer schon weg war (Punkt 275, `lib/seitenspalte.ts`). Neu heisst
der Grund nicht nur «beantwortet nichts», sondern auch: Die
Raumkacheln tragen Fotos, und 340 Punkte daneben kosteten auf dem iPad
eine ganze Kachelspalte. Die Startseite behält sie - sie ist die
Seite, auf der man stehen bleibt.

**Die zwei Schalter ziehen um** in die Kontoeinstellungen, unter
«Kacheln» (Punkt 508). Eine Reihenfolge stellt man einmal ein; bis
dahin nahmen sie den Platz von zwei Raumkacheln weg, und zwar auf
jedem Gerät bei jedem Öffnen.

Nachgewiesen rot: Die Browser-Probe misst neu beides - dass die
Startseite die Spalte behält und dass die Raumliste sie nicht hat. Mit
dem alten Verhalten fällt die zweite Messung um, mit einem kaputten
Messpunkt die erste. Gemessen wird am Lautsprecher-Wähler der
Musikkarte und nicht am Wetter: Der Demo-Hub hat kein Wetter, und eine
Messung, die schon am Prüfstand nichts findet, misst die Regel nicht.

Stellen: `app/src/lib/seitenspalte.ts`, `app/src/components/SidePanel.tsx`, `app/src/screens/DashboardScreen.tsx`, `scripts/probe.mjs`

### 508. Kontoeinstellungen: drei Karten statt einer Wand ✓ erledigt

*lohnt sich · Aufwand: mittel · App*

Unter «Erscheinungsbild» standen sechs Dinge untereinander, die
miteinander nichts zu tun haben: Farbe, Kachelgrösse, App-Symbol,
Grundriss, Wandpanel-Modus, Kindermodus. Die Überschrift passte auf
das erste. Wer den Wandpanel-Modus suchte, scrollte an drei
Chipreihen vorbei und fand ihn dort, wo er ihn nicht vermutete.

**Jede Karte beantwortet jetzt eine Frage.** «Erscheinungsbild» (Farbe
und App-Symbol), «Kacheln» (Grösse und Reihenfolge), «Fest montiert»
(Grundriss, Wandpanel, Kindermodus) - Letztere zuletzt im Block, weil
sie auf den meisten Geräten im Haus die Antwort auf eine Frage ist,
die niemand stellt.

**Ein Schalter sieht überall gleich aus.** Dieselbe Sache sah bisher je
nach Ort anders aus: in den Einstellungen ein Schieber mit Knopf, auf
der Startseite ein `toggle`-Symbol in Akzentfarbe. Neu gibt es eine
Zeile für alle (`components/Schalterzeile.tsx`), und die ganze Zeile
ist der Schalter, nicht nur der Schieber rechts - ein Ziel von 48
Punkten neben einer dreizeiligen Erklärung trifft man am Wandpanel im
Vorbeigehen nicht.

**Die Farbwahl zeigt Farbe.** Sieben gleich aussehende Wortpillen:
«Neonpink», «Mitternacht», «Sand». Was davon hell ist und was dunkel,
erfuhr man nur durchs Ausprobieren - und wer eines antippte, musste
sich durch die anderen zurücktippen. Neben jedem Wort steht jetzt ein
Fleck aus beiden Enden des Verlaufs (`lib/themenprobe.ts`). «System»
und «Nach Sonnenstand» zeigen hell über dunkel, weil sie beides sind.

Dazu zwei Doppelungen weg: «Kacheln» stand als Kartentitel *und* als
Feldbeschriftung darunter (jetzt «Grösse»), «Benachrichtigungen» als
Abschnitts-Überschrift *und* zwei Zeilen darunter als Kartentitel
(jetzt nur noch als Karte).

Stellen: `app/src/screens/SettingsScreen.tsx`, `app/src/components/Schalterzeile.tsx`, `app/src/lib/themenprobe.ts`, `app/src/screens/DashboardScreen.tsx`, `app/src/lib/einstellungsgruppen.ts`, `docs/einstellungen.md`

### 509. Der Medienplayer steht auch auf der Raumliste im Kopf ✓ erledigt

*lohnt sich · Aufwand: klein · App*

Punkt 507 hat die Spalte rechts von der Raumliste genommen - mit ihr
ging die Musik des Hauses weg, und die war das Einzige daran, das man
dort wirklich bediente. Sie kommt zurück, aber nicht als Spalte: oben
im Kopf, neben der Begrüssung, als dieselbe Karte, die im Zimmer im
Raumkopf steht (`imKopf` - ohne Rand, ohne eigene Überschrift).

Das kostet keine Kachelspalte: Neben «Guten Morgen, Stefan» lag ohnehin
nichts als Luft. Damit die linke Hälfte auch etwas trägt, ist die
Klimazeile mitgewandert - sie stand als eigene Zeile zwischen Kopf und
Kacheln, und dort war sie eine Zeile Höhe für eine Zahl. Jetzt ist der
Kopf gebaut wie der Raumkopf: links Begrüssung und Klima, rechts die
Musik.

**Ab Tablet-Breite, nicht auf dem Telefon.** Dort schöbe der Player die
Raumkacheln unter den Rand - genau der Grund, aus dem die Spalte auf
dem Telefon nie stand.

Vorgewählt ist die Lautsprechergruppe fürs ganze Haus, wie auf der
Startseite: Ohne offenes Zimmer gibt es keine naheliegende Box, und der
Wähler stünde sonst leer auf «Box wählen», bis jemand selbst tippt.

Nachgewiesen rot, und zwar erst im zweiten Anlauf: Die erste Messung
zählte, ob ein Player dasteht - das tut er in beiden Fassungen, also
war sie auch für die alte grün. Ein Prüfstand, der nie rot wird, ist
keiner. Gemessen wird jetzt, was die zwei wirklich unterscheidet: was
den Raumkacheln an Breite bleibt.

Stellen: `app/src/screens/DashboardScreen.tsx`, `app/src/screens/dashboard/stile.ts`, `scripts/probe.mjs`

# Teil XI: Zweite Vorschlagsrunde des anderen Zweigs (510–533)

Vierundzwanzig Punkte, die eine zweite Sitzung derselben Woche gebaut
hat - aus derselben Liste von fünfundachtzig Vorschlägen wie Teil IX,
nur anders ausgewählt.

**Warum sie nicht 421–444 heissen.** Genau so standen sie auf ihrem
Zweig, und genau so heissen in Teil IX die Vorschläge selbst. Zum
dritten Mal an einem Abend hatten zwei Sitzungen dieselben Nummern
vergeben; 506–509 sind schon einmal aus demselben Grund gewandert.
Verschoben wurde wieder der Block, der für sich steht - die
fünfundachtzig Vorschläge hängen an Dutzenden Dateien mit «Punkt NNN
der Werkbank» im Kommentar und an der Gliederung dieses Archivs. Die
Verweise im Code dieses Blocks sind mitgewandert (111 Zeilen in 52
Dateien).

Daraus die Regel, die in der CLAUDE.md steht und hier zum dritten Mal
ihren Beleg bekommt: **vor dem Vergeben einer Nummer nachsehen, was auf
den anderen Zweigen liegt** - `python3 deploy/zweige.py pruefen`.

### 510. Standbild im Lauf-Verlauf ✓ erledigt

*lohnt sich · Aufwand: klein · Hub + App*

«Bewegung an der Kamera Garten → Licht an» stand im Verlauf nur als
Satz; was die Kamera dabei sah, war nach zehn Minuten weg
(core/snapshots.py). Löst eine Kamera aus, holt der Lauf jetzt beim
Start ein Standbild – vor den Schritten, nicht danach, sonst ist die
Person längst aus dem Bild – und legt es ins Bildarchiv des Alarms
(core/bildarchiv.py, dieselbe Frist). Der Lauf trägt die Kennung, die
App zeigt die Vorschau unter dem Lauf; Route
`/api/automations/bild/{kennung}` unter dem Verlaufs-Recht.

### 511. Ablauf-Editor aufgeteilt ✓ erledigt

*Aufwand: mittel · App*

`editor.tsx` war auf 2900 Zeilen angewachsen. Jetzt drei Dateien:
`editor.tsx` (Editor, Fassungen, Simulation), `ausloeser.tsx`
(TriggerRow) und `schritte.tsx` (StepList, Bedingungen, Wiederholung).
Die alten Exporte bleiben unter `editor.tsx` erreichbar. Im selben
Zug nennt jede eingebaute Vorlage ihre Gruppe als Feld statt über
einen Regex auf den Titel (`vorlagen.ts`).

### 512. Dringlichkeit je Kategorie ✓ erledigt

*lohnt sich · Aufwand: klein · Hub + App*

Was warten darf, stand fest im Code (`LEISE`). Jetzt hat jede
Kategorie eine Stufe fürs Haus – leise, dringend, kritisch –, die
unter Konto → Benachrichtigungen im Detail der Kategorie steht, für
die, die Einstellungen ändern dürfen. Fürs Haus und nicht je Person,
weil die Stufe beschreibt, was die Meldung *ist*; wer sie für sich
nicht will, bestellt sie ab. Ablage `push_stufen`, Route
`PUT /api/push/stufe`. «Kritisch» ist die Vorbereitung auf 392.

### 513. Empfängergruppen ✓ erledigt

*lohnt sich · Aufwand: klein · Hub + App*

«Eltern» statt «Stefan» und «Livia» in jedem Ablauf. Eine Gruppe ist
im Ablauf-Editor ein Ziel (`to: "gruppe:Eltern"`), bei den
Erinnerungen ebenso, und wird unter Konto → Benachrichtigungen
gepflegt. Mitglieder, die es als Benutzer nicht gibt, fallen still
weg; eine Gruppe ohne Mitglieder erreicht niemanden und wird gar nicht
erst geführt. Ablage `push_gruppen`, Routen `/api/push/gruppen`.

### 514. «Später» mit eigener Dauer ✓ erledigt

*Aufwand: klein · Hub + App*

Der Knopf in der Mitteilung hiess fest «In 30 Min nochmal». Am Herd
meint man eine Viertelstunde, im Bett den Morgen. Der Knopf heisst
jetzt «Später nochmal», die Zahl (15 min, 30 min, 1 h, 2 h) steht je
Person unter Konto → Benachrichtigungen, und der Hub nimmt sie, wenn
die App keine mitschickt. Nebenbei behoben: Das Abbestellen einer
Kategorie ersetzte die ganze Push-Zeile der Person und warf Ruhezeit
und Stillgestelltes mit weg.

### 515. Eigene Alarm-Modi ✓ erledigt

*lohnt sich · Aufwand: mittel · Hub + App*

«Nacht», «Ausser Haus», «Urlaub» decken das Übliche - nicht «Nur
Erdgeschoss» oder «Gäste da». Ein eigener Modus ist ein Name, ein
Symbol und ein Schlüssel daraus (`alarm_rules.modus_schluessel`);
welche Sensoren darin wachen, steht wie bei den eingebauten an den
Sensoren, die dafür einen eigenen Reiter bekommen. Die Modi kommen
als Liste vom Hub (`config_dict()["modes"]`), die App zeichnet ihre
Knöpfe daraus statt drei feste zu kennen (`lib/alarmmodi.ts`).
Abläufe erreichen einen eigenen Modus über den Befehl `arm` mit
`mode` als Wert. Wird ein Modus gestrichen, verschwindet er auch aus
den Sensoren und dem Nachverhalten - sonst wachte er als Geist weiter.

### 516. Voralarm «Verdacht» ✓ erledigt

*lohnt sich · Aufwand: klein · Hub + App*

Der erste sofortige Melder allein machte die Anlage laut. Mit
`suspect_delay` (Sekunden, 0 = aus) wird sie erst misstrauisch:
Zustand `verdacht`, Nachricht mit Bild, die Vorwarn-Befehle - aber
keine Sirene. Meldet sich ein *zweiter* Melder, ist es keine
Vermutung mehr und der Alarm kommt sofort; derselbe Melder noch einmal
zählt nicht. Wer in der Frist entschärft, hat einen Fehlalarm, von dem
die Nachbarn nichts gehört haben. Die Eingangsverzögerung bleibt, was
sie war: Sie gilt den verzögerten Sensoren, der Voralarm den
sofortigen.

### 517. Face ID vor dem Entschärfen ✓ erledigt

*Aufwand: klein · App*

Die Face-ID-Sperre (Konto) galt für Türe und Kacheln, nicht für den
grossen Knopf «Unscharf schalten» auf dem Alarm-Bildschirm. Jetzt
fragt er zuerst das Gesicht, dann die PIN - und nur beim ersten
Anlauf: Wer die PIN schon tippt, hat das Gesicht eben gezeigt. Ohne
Biometrie am Gerät lässt die Sperre durch; die PIN des Hubs bleibt die
eigentliche Hürde.

### 518. Klingelton nachts leiser oder still ✓ erledigt

*Aufwand: klein · Hub + App*

Ein Gong um Mitternacht weckt das ganze Haus - dabei ist der Pöstler um
diese Zeit ohnehin nicht da. Die Klingelton-Karte (Abläufe → Push →
«Es klingelt») hat jetzt eine Nachtregel: wie am Tag, leiser (30 %)
oder still, mit Stunden «ab» und «bis». Die Push-Nachricht kommt in
jedem Fall; die Testtaste hört auch nachts etwas
(`klingelton.lautstaerke_jetzt`, rechnet wie `nachtruhe.still`).

### 519. «Es klingelt» als Ansage - auch auf dem Fernseher ✓ erledigt, verengt

*Aufwand: klein · Hub + App*

Gewünscht war eine Meldung auf dem Fernseher, wenn es klingelt (die
Klingel hat keine Kamera, also nur der Satz). Ein Bild einblenden kann
der Hub auf einem Android TV nicht: Die Fernbedienungs-Schnittstelle
kennt nur Tasten und App-Starts, keine Einblendung. Was geht: der Satz
als Ansage. Nach dem Gong spricht der Hub «Es klingelt.» (Text
einstellbar) auf denselben Boxen - und ein Fernseher mit Google Cast
ist eine solche Box; er steht in der Boxen-Auswahl der Klingelton-Karte.
Auf einem Fernseher ohne Cast bleibt es bei der Push-Nachricht.

### 520. Mehrere Belege je Gutschein ✓ erledigt

*lohnt sich · Aufwand: mittel · Hub + App*

Bestellbestätigung und Gutschein-PDF gehören beide an den Eintrag,
und bisher passte nur eines. Jetzt führt der Gutschein `files`, eine
Liste von Datei-Blöcken; jede weitere Datei trägt eine Kennung und
liegt als `<eintrag>_f_<kennung>.<endung>` neben der ersten, die ihren
alten Namen behält. `file` bleibt der erste Block, damit ältere
App-Fassungen weiter einen Beleg sehen; wer eine Datei aus der Liste
nimmt, nimmt sie von der Platte (`dateien.aufraeumen`). «Aus Beleg
übernehmen» liest alle Belege hintereinander - der Betrag steht im
einen, die Nummer im anderen. Höchstens sechs je Gutschein.

### 521. Stern und Raum im Langdruck-Menü ✓ erledigt

*Aufwand: klein · App*

Das Langdruck-Menü der Kachel gab es schon (Verlauf, Erinnern,
Umbenennen, Sperren, Zählung, Doppeltipp). Dazu kommen die zwei
Handgriffe, für die man sonst das Blatt öffnete: «Als Favorit» (oder
«Kein Favorit mehr») und «In anderen Raum». Der Stern steht vor dem
Umbenennen - er ist der Griff, den man täglich macht
(`lib/kachelmenue.ts`).

### 522. Wischen zwischen den Bereichen ✓ erledigt

*lohnt sich · Aufwand: klein · App*

Auf dem Telefon wechselt ein waagrechtes Wischen über die Seite zum
Nachbarn in der Leiste - nach links «weiter», nach rechts «zurück», am
Rand endet es. Nur ohne Seitenleiste, nicht im Zimmer (dort heisst
Wischen «zurück», lib/zurueckwischen.ts) und nicht beim Anpassen. Die
Geste wird erst während der Bewegung beansprucht, damit Wischdimmer,
Kachel am Finger und Storen-Leiste Vorrang behalten
(`lib/bereichwischen.ts`, `hooks/useBereichWischen.ts`).

### 523. iPhone im Querformat ✓ erledigt, verengt

*Aufwand: klein · App*

Die Ausrichtung war nie gesperrt (`orientation: default`), und ab
700 Punkten Breite kommt die Seitenleiste - im Querformat also auch
auf dem Telefon. Was fehlte, waren die seitlichen Sicherheitsabstände:
Die Aussparung des iPhones liegt quer an der Seite, und die Leiste
sass darunter. Der Rahmen nimmt jetzt auch `insets.left/right`.
Ob das auf dem Gerät so aussieht wie gedacht, sagt nur das Gerät
(CLAUDE.md: was der Browser nicht beantwortet).

### 524. Posteingang hinter der Glocke ✓ erledigt

*lohnt sich · Aufwand: klein · App*

Werkbank 389, fertig gemacht: Eine Glocke in der Kopfzeile der
Startseite öffnet den Posteingang (`components/Posteingang.tsx`).
Zuoberst, was das Haus für mich zurückgehalten hat (Ruhezeit,
stillgestellt, Tagesdeckel - `/api/push/verpasst`), darunter zum
Nachschlagen die letzten Tage. Die Zahl an der Glocke ist, was seit
dem letzten Öffnen dazukam; der Zeitpunkt liegt beim Hub
(`posteingang.gesehen` in lib/persoenlich.ts), damit das iPad nicht
zeigt, was das Telefon längst gelesen hat.

### 525. Die Leiste in der Farbe des Orts ✓ erledigt

*Aufwand: klein · App*

Werkbank 360, gebaut: Der gewählte Punkt der Leiste trägt eine
durchscheinende Tönung im Farbwinkel des Bereichs (`lib/bereiche.ts`:
bereichTon - Licht warm, Kameras kühl, sieben feste Winkel) und im
Zimmer im Winkel des Raums (`raumTon`, dieselbe Farbe wie die
Raumkachel und der Raumkopf). So weiss man beim Hinsehen, wo man ist,
bevor man den Namen liest. Durchscheinend, damit sie auf jedem
Erscheinungsbild neben der Leistenfläche besteht.

### 526. Drei Stufen für Symbole ✓ erledigt, verengt

*Aufwand: klein · App*

`theme.icon = { klein: 16, mittel: 18, gross: 22 }`. Über die Dateien
hinweg standen 12 bis 24, jede Stelle hatte sich ihre Zahl ausgesucht.
Umgestellt sind Kopfzeile, Leiste und Posteingang; der Rest folgt
Stelle für Stelle, wenn man ohnehin dort ist - ein Massensuchlauf über
fünfzig Dateien tauschte auch Zahlen, die absichtlich abweichen.

### 527. Der Übergang beim Schalten ✓ erledigt, beim Zusammenführen in Punkt 443 aufgegangen

*Aufwand: klein · App*

Werkbank 292 hatte entschieden, Kacheln nicht überblenden zu lassen:
«Unruhe ist teurer als der Gewinn». Auf Wunsch des Hauses jetzt doch,
aber so klein wie möglich: Der Punkt der Lichtkachel blendet in 150 ms
von aus nach an, statt umzuspringen - kurz genug, dass nichts wackelt,
lang genug, dass das Auge den Wechsel als Antwort liest. Wer «Bewegung
reduzieren» eingestellt hat, bekommt den Sprung
(`hooks/useBewegungReduziert.ts`, auch von `Auftritt` benutzt).

### 528. Die Kachelhöhen-Regel ✓ erledigt

*Aufwand: klein · App*

Werkbank 359: Jede Kachel ist mindestens `theme.kachel.mindesthoehe`
hoch (138, vorher eine nackte Zahl in `Card.tsx`), und in einer Zeile
des Rasters gibt die höchste die Höhe vor - `alignItems: 'stretch'`
ausdrücklich am Raster, nicht als Zufall der Vorgabe.

### 529. Deckel fürs Mitwachsen auf der Lichtkachel ✓ erledigt

*Aufwand: klein · App*

Werkbank 66, eine Stelle weiter: Wert, Name und Unterzeile der
Lichtkachel und der grosse Wert der übrigen Kacheln wachsen bis 160 %
mit der Systemschrift mit und halten dann (`lib/schrift.ts`:
MAX_SCHRIFT) - bei 200 % schob der Wert sonst den Namen aus der Kachel.
Fliesstext wächst weiter unbegrenzt mit; das soll so bleiben.

### 530. Lauftext: Messung und Anzeige getrennt ✓ umgebaut, Nachweis offen

*Aufwand: klein · App*

Werkbank 353, so gebaut wie dort beschrieben: Der Messkasten bleibt
immer 4000 Punkte breit und unsichtbar (`position: absolute`, im
Fenster abgeschnitten), der Text darin meldet bei jedem Durchgang
seine eigene Breite; der animierte Kasten daneben hat die gemessene
Breite und misst nichts. Die Browser-Probe hat dazu eine Messung
bekommen: Ein Gerät schaltet beim Start und noch einmal nach der
ersten Wanderung (die Startseite baut sich über den WebSocket neu
auf), danach muss die Zeile weiter wandern.

Ehrlich dazu: Diese Messung war auch mit der alten Fassung grün - der
Fall aus 353 («ein zusätzlicher Abruf beim Start») liess sich in der
Probe nicht nachstellen, weder über einen Zustandswechsel noch über
eine Fenstergrösse. Der Umbau ist damit die vorgeschlagene, sauberere
Bauart, aber kein bewiesener Fehlerfix. Wer den alten Fehler wieder
sieht, hat mit der neuen Messung wenigstens einen Platz, an dem er
ihn festhalten kann.

### 531. mypy-sauber ohne rote Module ✓ erledigt

*Aufwand: klein · Hub*

`tools/mypy_sauber.py` meldete fünf Module aus `mypy-sauber.txt` rot
(vorlagen, geofence, mqtt, weather, zigbee2mqtt) - je ein Typfehler:
eine unannotierte Liste, eine Sitzung, die als `None` getippt war, der
Broker als `Any | None` statt `str`, und die Wetter-Parameter als
`dict[str, object]`. Alle fünf behoben, ohne einen Eintrag zu
streichen; die Prüfung ist wieder bindend: «Typen sauber: 160 Module».

### 532. Kassenansicht hell und wach ✓ erledigt (nativ, runtimeVersion 8)

*lohnt sich · Aufwand: klein · App*

«An der Kasse» blieb an, konnte aber die Helligkeit nicht hochdrehen -
das ging ohne natives Modul nicht. Jetzt tut es `expo-brightness`:
Solange die Ansicht offen ist, steht der Bildschirm auf voll und
schläft nicht ein (`hooks/useKassenlicht.ts`); beim Schliessen kommt
der alte Wert zurück, sofern er dunkler war (`lib/kassenlicht.ts`).
Im Browser gibt es keine Helligkeit, dort bleibt es beim Wachhalten.
Weil das Modul nativ ist, ging die `runtimeVersion` auf 8 - **der
TestFlight-Build muss unmittelbar folgen**, sonst erreicht keine
Nachladung mehr ein Telefon (CLAUDE.md, «Ausliefern»).

### 533. Fotografierte Belege lesen ✓ erledigt

*lohnt sich · Aufwand: klein · Hub + Abbild*

«Aus Beleg übernehmen» las nur PDF und Text. Ein Foto oder Scan des
Belegs geht jetzt auf dem Hub durch Tesseract (`beleglesen.aus_bild`,
Deutsch und Englisch): neues Extra `ocr` (pytesseract, Pillow) in
der pyproject.toml, `tesseract-ocr` samt `deu` per apt im Abbild, in
der pip-Zeile des Dockerfiles, und auf der Systemseite als «Belege
fotografiert lesen». Auf dem Hub und nicht auf dem Telefon: Ein
natives OCR-Modul hätte eine weitere neue Hülle gebraucht; ein
apt-Paket im Abbild braucht keine. Ohne das Extra sagt die App beim
Foto, was fehlt, statt still nichts zu finden.

### 534. Die Leuchte lernt dazu, wenn ihre Spots später kommen ✓ erledigt

*lohnt sich · Aufwand: klein · Hub*

Aus dem Haus: «Hier kann ich immer noch nicht die Helligkeit, Farbe und
wie weiss das Licht sein soll einstellen» - im Ablauf-Editor, an zwei
Leuchten aus mehreren Lampen. Es sah nach einem fehlenden Bedienelement
aus und war eine falsche Auskunft des Hubs.

Was die Leuchte kann, rechnet `merged_commands` beim **Anlegen** aus
ihren Mitgliedern aus - aus denen, die in dem Moment schon registriert
sind. Eine Hue-Bridge meldet sich langsamer, als der Hub startet: Dann
ist keines da, und die Leuchte bleibt bei «ein, aus, umschalten».
Kommen die Spots später, zog `_recompute` bisher nur den **Zustand**
nach, nie die Befehlsliste. Sie blieb falsch, bis zufällig ein Neustart
die andere Reihenfolge brachte.

In der App hängen genau drei Dinge an dieser Liste: Helligkeit
(`set_brightness`), Farbe (`set_color`) und Weissanteil
(`set_color_temp`). Sie fehlten deshalb im Ablauf-Schritt - und in der
Szene, und auf der Kachel. Dass es mal ging und mal nicht, machte es
schwer zu fassen: «immer noch nicht» ist die Beschreibung eines
Fehlers, der zwischendurch weg war.

`_recompute` zieht die Befehle jetzt mit nach, über ein neues
`registry.set_commands` - dieselbe Art zu melden wie `set_combined`, mit
`state_changed` und der ganzen Entität, sodass die App die neue Liste
sieht. Sie heilt sich damit von selbst: Beim ersten Zustandswechsel
eines Mitglieds steht sie richtig, spätestens Sekunden nach dem Start.

Nachgewiesen rot: Ohne die drei Zeilen in `_recompute` fällt
`test_die_leuchte_lernt_dazu_wenn_ihre_spots_spaeter_kommen` um - die
Leuchte bleibt bei den drei Schaltbefehlen, obwohl ihr Spot Farbe kann.

Stellen: `hub/homepilot/integrations/group.py`, `hub/homepilot/core/registry.py`

### 535. In der Kopfzeile steht nur noch der Punkt ✓ erledigt

*lohnt sich · Aufwand: klein · App*

«verbunden» stand neunundneunzig Prozent der Zeit neben einem grünen
Punkt und sagte dasselbe wie er - zwei Zeichen für eine Auskunft, und
ausgerechnet die langweiligste nahm den meisten Platz in der Ecke der
Begrüssungskarte. Die Ampel trägt es allein: grün, gelb, rot.

**Die Wartezahl bleibt**, und zwar aus dem Grund, aus dem sie hinzukam:
Ohne sie ist ein Tipp im Funkloch nicht von einem verschluckten Befehl
zu unterscheiden - beides sieht nach «nichts passiert» aus. Sie ist
keine Zustandsbeschreibung, sondern eine Zahl, die man sonst nirgends
bekommt. Steht also «2 wartet» da, ist etwas los; steht nichts da, ist
nichts los.

**Das Wort wandert in die Vorlesefunktion.** Ein farbiger Kreis ohne
Beschriftung ist für VoiceOver eine leere Fläche - und für wen Farben
schwer zu unterscheiden sind, die einzige Auskunft, die er nicht
bekommt. `verbindungsAnsage` sagt weiterhin «getrennt · 2 wartet».

Auf der Verbindungen-Seite bleibt das Wort sichtbar: Dort ist es der
Inhalt und nicht die Verzierung eines Punktes.

Stellen: `app/src/lib/verbindungsstand.ts`, `app/src/components/TopStrip.tsx`

### 536. Zigbee über den Dongle am Netzwerkkabel ✓ erledigt

*lohnt sich · Aufwand: mittel · Hub-Stack + Doku*

Die Zigbee-Integration gibt es seit Langem, aber im Haus lief nichts
damit: Es fehlten die zwei Dienste davor. Der Hub liest MQTT-Themen -
wer sie hineinschreibt, war nirgends eingerichtet. Im Stack standen
Hub, mediamtx und Matter; ein Broker kam darin nicht vor, und
`MQTT_USER` war eine Variable ohne Gegenstück.

Neu im Stack: **Mosquitto** und **Zigbee2MQTT**, beide im host-Netz, wie
alles andere. Die Kette ist damit vollständig:

    Zigbee-Gerät  ~funk~  Dongle  ~LAN~  Zigbee2MQTT  →  Mosquitto  →  Hub

**Der Dongle hängt am Netzwerkkabel, nicht am USB-Anschluss** - ein
SONOFF Dongle Max (Dongle-M) mit PoE. Deshalb steht in der
docker-compose.yml kein `devices:`-Eintrag, wie ihn jede Anleitung
zeigt: Der Koordinator ist kein Gerät dieses Rechners, sondern eine
Adresse im Netz (`tcp://…:6638`). Das ist nicht bloss bequem - Zigbee
ist ein Funknetz, und im Serverschrank neben zwei Netzteilen und einem
WLAN-Router steht ein Koordinator schlecht.

Drei Dinge, an denen es sonst scheitert, stehen in
`deploy/zigbee2mqtt.example.yaml` und in `docs/zigbee.md`:

- **`adapter: ember`, nicht `zstack`.** Im Dongle Max sitzt ein
  EFR32MG24 von Silicon Labs. `zstack` ist der TI-Stick aus den meisten
  Anleitungen im Netz; damit verbindet sich hier nichts, und die
  Fehlermeldung sagt es nicht deutlich.
- **Eine feste Adresse im Router.** `Dongle-M.local` steht in der
  Anleitung von SONOFF und geht über mDNS - aber eben nur, solange mDNS
  geht. Fällt es aus, sieht das aus wie ein defekter Dongle.
- **Erst benennen, dann den Hub lesen lassen.** Die Kennung einer
  Kachel leitet sich vom Namen in Zigbee2MQTT ab; wer später umbenennt,
  bekommt eine neue Kachel, und Raum, Favorit und Abläufe zeigen auf die
  alte.

**Der Broker horcht nur auf 127.0.0.1**, und darum steht auch kein
Passwort darin. Wer ihn aus dem WLAN erreichte, hörte jeden
Fensterkontakt mit und dürfte jedes Licht schalten - MQTT kennt keine
Rechte je Thema. Ein Passwort in einer Datei, das niemanden abhält,
wäre schlechter als keines: Es sähe nach Sicherheit aus. Sollen später
Tasmota-Geräte aus dem WLAN dazukommen, ändern sich Listener und
Passwort zusammen; die drei Zeilen dafür stehen in der Datei.

Der Datenordner liegt als Ordner neben der config.yaml und nicht in
einem Docker-Volume - wie bei Matter, aus demselben Grund: Er wandert
mit ins Backup, ein Volume übersieht man. Und ohne ihn muss jedes
Zigbee-Gerät neu angelernt werden.

**Nachtrag - der Stack startete zuerst gar nicht.** Portainer meldete:
«Are you trying to mount a directory onto a file (or vice-versa)?» für
`/data/compose/61/deploy/mosquitto.conf`. In der Portainer-Fassung stand
für die Broker-Konfiguration ein Repo-Pfad (`./deploy/mosquitto.conf`),
obwohl im Kopf genau dieser Datei steht, dass dort alles aus
`/opt/homepilot` kommt. Von Hand stimmt der Pfad - man ruft Compose ja
im Klon auf; ein Repository-Stack klont sich aber dorthin, wo Portainer
ihn hinlegt. Was Docker dort nicht findet, legt es wortlos als leeres
*Verzeichnis* an, und darüber lässt sich die Datei aus dem Abbild nicht
legen. Nicht nur der Broker fiel damit aus, sondern der ganze Stack.

Der Fehler war von Auge nicht zu sehen: `compose_abgleich.py` vergleicht
bewusst nur die Volume-*Ziele*, weil sich die Quellen je Aufstellung
unterscheiden dürfen. Was es nicht prüfte, war die Regel darüber - in
der Portainer-Fassung darf die Quelle eben *nicht* aus dem Klon kommen.
Das hält jetzt `hub/tests/test_compose_pfade.py` fest (und wird rot mit
dem alten Pfad).

Dazu die zweite Überraschung: Der Broker läuft im Abbild als Benutzer
`mosquitto`, **1883** und nicht 1000 wie der Hub. Gehört ihm sein
Datenordner nicht, startet er nicht - in `deploy/portainer.md` steht
beides jetzt getrennt.

**Zweiter Nachtrag - der Dienst schwieg.** Nach dem Ausrollen stand der
Container zwölf Minuten auf `Up` und hatte seit den Migrationsnotizen
nichts mehr gesagt. Gesucht wurde am Dongle, an der Firmware und am
Broker; kaputt war nichts. In der Vorlage stand `log_level: warning`,
und die Zeilen des ersten Starts - «Starting Zigbee2MQTT version …»,
«Connecting to MQTT server», «Adapter ready» - sind alle `info`. Ein
Dienst, der schweigt, sieht aus wie einer, der hängt; das kostet mehr
als die paar Zeilen im Protokoll, zumal dort der Deckel aus der
docker-compose.yml greift. Jetzt `info`, mit einer Prüfung dagegen und
einem Abschnitt in `docs/zigbee.md`, der genau dieses Bild zeigt.

Beim Nachsehen im laufenden Betrieb (`zigbee2mqtt/bridge/info`) fiel
dann noch `enable_external_js: true` auf - die Vorgabe von Zigbee2MQTT.
Dessen eigenes Schema warnt davor: «can execute arbitrary user-provided
code». Die Weboberfläche auf 8099 hat keine Anmeldung und hängt am
host-Netz, ist also aus dem ganzen WLAN erreichbar; wer sie öffnet,
dürfte damit beliebigen Code im Container ausführen. Das hebt auf,
wofür der Broker nebenan eigens auf 127.0.0.1 eingesperrt ist.
Gebraucht wird es hier nicht - der Hub liest die Themen selbst. Jetzt
aus, mit einer Prüfung dagegen.

**Dritter Nachtrag - alles blass.** Nach dem ersten Anlernen stand in
der App kein einziges Zigbee-Gerät als erreichbar da, obwohl
Zigbee2MQTT lief. Zwei Hälften, jede für sich richtig: Die Integration
abonniert `<name>/availability` und legt jedes Gerät zunächst als nicht
erreichbar an - ein Zigbee-Sensor meldet sich ja erst, wenn sich etwas
ändert. In der Vorlage fehlte dagegen der Abschnitt `availability`, und
Zigbee2MQTT hat ihn von Haus aus aus. Die Meldung, auf die der Hub
wartet, kam also nie, und ein Erschütterungssensor wäre bis zum
nächsten Rütteln grau geblieben. Jetzt `availability: enabled: true`,
mit einer Prüfung, die beide Hälften zusammenbindet.

Stellen: `docker-compose.yml`, `docker-compose.portainer.yml`, `deploy/mosquitto.conf`, `deploy/zigbee2mqtt.example.yaml`, `deploy/portainer.md`, `docs/zigbee.md`, `docs/integrationen.md`, `hub/config.example.yaml`, `hub/tests/test_compose_pfade.py`, `hub/tests/test_zigbee_stack.py`, `.gitignore`

# Teil XII: Auf Zuruf (537)

### 537. Die Geräteauswahl im Ablauf-Editor ✓ erledigt

*tut weh · Aufwand: mittel · App*

Gemeldet mit einem Bild und drei Worten: «neu, schöner, moderner und
intuitiver». Was darauf zu sehen war, liess sich benennen:

**Fünf Chip-Reihen, eine davon beschriftet.** Unter einem gewählten
Licht standen «ein · ein, gedimmt · aus · umschalten», darunter
«Helligkeit lassen · 10 % · … · 100 %», darunter allein «nach
Tageszeit», dann «Wie lange an?» und zuletzt die Weisstöne. Nur die
vierte Reihe sagte, welche Frage sie beantwortet. Jede trägt jetzt ihre
Frage (`Unterfrage` in `felder.tsx`), ausgeschrieben und nicht als
Stichwort.

**«nach Tageszeit» sah aus wie ein sechster Prozentwert.** Es stand in
derselben Reihe wie die Zahlen - sieben Chips, die auf kein Telefon in
eine Zeile passen, also fiel es in die zweite und stand dort allein.
Die Reihe ist geteilt: «Helligkeit» führt Zahlen, «Oder rechnen lassen»
die beiden Quellen (`helligkeitsStufen`, `helligkeitsQuellen`). Ein Test
hält fest, dass die Teilung nichts verliert.

**Zwei gewählte Geräte liefen ineinander.** Getrennt waren sie durch
eine Haarlinie; die Chip-Reihen des ersten und der Name des zweiten
hatten denselben linken Rand. Jetzt ist jedes Gerät eine Karte auf
`accentSoft` mit Symbol, Name und Art im Kopf - man sieht, wo eines
aufhört, bevor man liest.

**Der Name war der Ausknopf.** Wer ein Gerät eingestellt hatte und dann
seinen Namen antippte, um nachzusehen, verlor alles daran. Wegnehmen
geht jetzt über ein eigenes Kreuz.

**Jeder Chip war eine gefüllte Fläche**, ungewählt grau, gewählt blau -
auf fünf Reihen dreissig Kacheln, von denen fünf die Antwort waren.
Ungewählt ist jetzt eine Haarlinie; gefüllt ist nur noch, was gilt.

**Und ein echter Fehler, der dabei herausfiel:** «eigene Zeit» stand
*neben* dem Blatt, ausserhalb des sichtbaren Rands. `MinutenWahl` und
`NachlaufWahl` legten ihre Chip-Reihe in einen Kasten mit
`flexDirection: row` und ohne `flexWrap` - `Choice` bringt sein
umbrechendes Band selbst mit, der Kasten darum zwang es in eine Zeile.
Acht Chips passen in keine Karte. Der Kasten ist weg.

Nachgewiesen rot: Die Browser-Probe misst neu, ob im offenen
Ablauf-Editor etwas ausserhalb seines Kastens steht - mit dem alten
Wrapper meldet sie auf iPad und iPhone je drei Stellen, ohne ihn
nichts. Gemessen wird dabei nur *im Blatt*: Die Leiste der
Einstellungen scrollt von sich aus waagrecht und ist dabei zu Recht
breiter als ihr Kasten.

Dazu Kleinigkeiten, die beim Hinsehen auffielen: Das Feld für die
eigene Zeit zeigte eine nackte «4» - jetzt steht «Min.» darin. Die
Abschnitte heissen «Ausgewählt» und «Weitere hinzufügen» statt gar
nichts. Die Räume im Angebot stehen als Versalien über ihrer Gruppe,
und eine Zeile darin ist ein Ziel, das man am Wandpanel im Vorbeigehen
trifft.

Stellen: `app/src/screens/automations/szenen-editor.tsx`, `app/src/screens/automations/felder.tsx`, `app/src/screens/automations/stil.ts`, `app/src/lib/helligkeitsvorgabe.ts`, `app/src/theme.tsx`, `scripts/probe.mjs`

### 538. Temperatur und Feuchte auf der Raumkachel ✓ erledigt

*lohnt sich · Aufwand: klein · App*

Gewünscht mit einem Bild und einem rot eingekringelten Fleck oben rechts
auf dem Kopfbild: «hier soll die Temperatur und Luftfeuchtigkeit
angezeigt werden, wenn im entsprechenden Raum ein Sensor zugewiesen
ist.»

Das «wenn» ist der ganze Punkt. Eine Kachel, die «–°» zeigt, behauptet,
es gäbe einen Fühler und er schweige; ohne Fühler bleibt die Ecke leer
(`kachelKlima`, lib/raumkarte.ts).

**Welcher Fühler gilt, entscheidet nicht die Kachel.** Sie fragt
`raumKlima` (lib/raum.ts) - dieselbe Rechnung wie der Raumkopf. Sonst
stünde auf der Kachel eine andere Zahl als in dem Zimmer, das sie
öffnet, und beide wären für sich richtig. Damit gelten auch dieselben
Ausschlüsse: Akkustand und Sendespeicher zählen ebenfalls in Prozent
und sind keine Luftfeuchtigkeit (lib/klimachip.ts), und ein Fühler mit
«gilt nur für diesen Raum» bleibt draussen - die 30 Grad neben dem Rack
in der Waschküche stünden sonst zwischen lauter Wohntemperaturen.

**Die Werte standen schon da - eine Zeile tiefer.** `raumZeile` führte
sie als ersten Teil des Zustandssatzes («21,5° · 45 % · Fenster offen»).
Stehen zu lassen hiesse dieselbe Auskunft zweimal auf einer Kachel,
zwei Zeilen auseinander. Sie sind aus der Zeile heraus und in die Ecke
gewandert; unten bleibt, was man am Bild nicht sieht.

**Die Ecke gehörte schon jemandem.** Die Szenenknöpfe sassen oben
rechts. Ohne Szenen fiel das nicht auf, mit zweien läge die Temperatur
unter einem Szenennamen. Jetzt teilen sie sich eine Kopfzeile: Szenen
links und schrumpfend, das Klima rechts und fest - die Zahl soll nicht
auf «21…» abgeschnitten werden.

Der Demo-Fühler meldet neu auch Feuchte: Ohne ein Gerät, das beides
liefert, liesse sich der Fall im Browser gar nicht ansehen.

Stellen: `app/src/lib/raumkarte.ts`, `app/src/lib/raum.ts`, `app/src/components/RoomCard.tsx`, `hub/homepilot/integrations/demo.py`, `scripts/probe.sh`

### 539. Ein Sensor für mehrere Zimmer ✓ erledigt

*lohnt sich · Aufwand: mittel · Hub + App*

Gewünscht im Haus, gleich nach der Klimaecke auf der Raumkachel: «man
soll einen Sensor auch mehreren Räumen zuweisen können». Der Fall ist
der offene Wohnbereich - *ein* Klimafühler, und Wohnzimmer wie
Esszimmer sollen ihn zeigen.

**Bisher gewann wortlos das zuletzt genannte Zimmer.** Die Zuordnung
war ein Dict mit einem Schlüssel je Gerät (`_rooms_by_entity`). Wer den
Fühler in der config.yaml unter beiden Räumen aufführte, bekam keinen
Fehler und kein zweites Zimmer - nur das spätere. Genau die Sorte
Fehler, gegen die diese Datei geschrieben ist: Von aussen sah es aus
wie gemacht.

**`room` bleibt, `rooms` kommt dazu.** Die Entität führt beides: `room`
beantwortet «wo *steht* das Gerät» - dort liegt seine Kachel, daher
kommt sein Namensvorschlag, und daran hängt zu viel, um es zu einer
Liste zu machen. `rooms` beantwortet die andere Frage: «für welche
Zimmer zählt es mit». Das erste der Liste ist der Standort.

**In der App fragt das eine Stelle**, nicht sechsundzwanzig: `imRaum`
(lib/raum.ts). Ein blosses `entity.room === name` übersieht das zweite
Zimmer, und es stand an sechsundzwanzig Stellen. Umgestellt sind die
acht, die wirklich «gehört das hierhin?» fragen - Raumkacheln,
Raumgruppen, Kinderseite, Klimaübersicht. Wo es um «wo steht es» geht
(Namensvorschlag, Anzeige des Standorts), bleibt `room` richtig.

**Die Raumliste kommt aus den Mitgliedschaften.** Ohne das fehlte das
Esszimmer als Kachel, dessen einziges Gerät der Fühler von nebenan ist:
Die Klimaübersicht zählte es, eine Kachel dafür gab es nicht.

**Der Wähler schliesst nicht mehr beim ersten Tipp.** Wer zwei Zimmer
wählen will, käme sonst nie zum zweiten. Das erste gewählte trägt
«Standort» - ohne den Hinweis sähe die Liste aus wie eine beliebige
Mehrfachauswahl, und dass die Reihenfolge etwas bedeutet, merkte man
erst, wenn die Kachel woanders auftaucht.

Eine ältere App schickt weiterhin nur `room` und meint dann genau
dieses eine Zimmer; eine ältere Fassung des Hubs liest `room` aus der
Datendatei und bekommt den Standort. Beides ist geprüft.

Stellen: `hub/homepilot/core/entity.py`, `hub/homepilot/core/registry.py`, `hub/homepilot/core/hub.py`, `hub/homepilot/api/routes/entities.py`, `app/src/lib/raum.ts`, `app/src/components/entity/anpassen.tsx`, `app/src/hooks/useHub.ts`, `docs/erste-stunde.md`

### 540. Welche Fühler der Hitze-Hinweis berücksichtigt ✓ erledigt

*tut weh · Aufwand: mittel · Hub + App*

Gemeldet als Bild einer Push: «Drinnen wird es warm - Im Haus sind es
28.8 °C und die Sonne steht hoch.» Dazu der Satz: «Es sollen nicht alle
Sensoren berücksichtigt werden.»

**Gemittelt wurde über jeden Fühler mit einem Raum.** Draussen und
«zählt nur für seinen Raum» waren schon ausgenommen - aber darunter
bleiben welche, die nichts über die Wohnstube sagen: der im
Serverschrank, der an der Fussbodenheizung, der im Estrich unterm
Ziegeldach. Einer davon hebt das Mittel um Grade, und dann kommt der
Hinweis an einem Tag, an dem es drinnen angenehm ist. Wer ihn abstellen
wollte, konnte nur die ganze Regel abschalten.

Neu steht die Wahl in derselben Karte wie die Storen-Wahl derselben
Regel (`/api/coverguard`, App: Abläufe → Push → «Sommerhitze»). Zwei
Listen: Temperatur und Feuchte.

**Die Liste kommt vom Hub, nicht aus allen Geräten.** Er bietet genau
an, was der Mittelwert auch nähme - drinnen, plausibel messend, nicht
«nur für seinen Raum», und bei der Feuchte ohne die Prozente, die
keine sind (Akkustand, Sendespeicher, Filterlaufzeit - dieselbe Liste
wie in `lib/klimachip.ts`). Etwas anhaken zu können, das danach doch
nicht zählt, wäre eine Einstellung, die scheinbar nichts tut.

**Bei der Temperatur heisst leer «alle», bei der Feuchte «keine».** Das
ist kein Versehen: Ohne Einstellung soll der Hinweis wie bisher kommen -
also alle Temperaturfühler im Mittel. Die Feuchte stand dagegen nie in
der Nachricht, und eine Zahl, die niemand ausgesucht hat, soll nach
einem Update nicht einfach auftauchen. Wer einen Feuchtefühler anhakt,
liest neu «bei 61 % Luftfeuchtigkeit» mit - bei 28 Grad ist gerade das
der Unterschied zwischen warm und schwül. Ein Test hält beide
Vorgaben fest.

**Ein Absturz kam beim Ansehen im Browser heraus.** Der laufende
Demo-Hub war älter als die App und schickte die neuen Listen gar nicht;
statt der Regelliste stand «Cannot read properties of undefined
(reading 'length')». Die Felder sind jetzt optional, der Abschnitt
bleibt an einem älteren Hub einfach weg - mit einem Test dafür.

Die Beschattung (`integrations/shading.py`) blieb unberührt: Sie hört
ohnehin auf *einen* ausdrücklich genannten Aussenfühler, nicht auf ein
Mittel.

Stellen: `hub/homepilot/core/storenwaechter.py`, `hub/homepilot/core/watchdog.py`, `hub/homepilot/api/routes/push.py`, `hub/homepilot/api/models.py`, `app/src/lib/storenwahl.ts`, `app/src/components/PushRules.tsx`


### 541. Die Raumkachel zeigte gerade dort kein Klima, wo man es braucht ✓ erledigt

Gemeldet mit demselben Bild wie Punkt 538, und dem Satz: «weshalb wurde
dann dies nicht gemacht?» - getestet mit dem neuen Stand, nicht mit dem
alten. Die Ecke der Bad-Kachel blieb leer, obwohl dem Zimmer ein Fühler
zugewiesen war. Zwei Fehler, beide aus Punkt 538, beide für sich allein
schon ausreichend.

**«Gilt für: nur diesen Raum» schloss den Fühler von seiner eigenen
Kachel aus.** Genau falsch herum. Der Schalter (Geräte → Anpassen) hält
einen Fühler aus der Kopfzeile des Hauses und aus dem Hitze-Hinweis
heraus - dort spräche der Fühler neben dem Rack in der Waschküche mit
seinen 30 Grad für die ganze Wohnung. `core/entity.py` sagt es beim
Schalter selbst: «Im Raum selbst ist die Zahl richtig - dort bleibt sie
auch stehen.» Die Raumkachel *ist* der Raum, und Punkt 538 filterte sie
trotzdem weg. Im Bad fällt das zuerst auf: Dort ist es wärmer und
feuchter als im Rest der Wohnung, also ist es der Normalfall, den
Schalter umzustellen - und ausgerechnet dann blieb die Ecke leer.

**Ein ausgeblendeter Fühler galt als nicht zugewiesen.** Die Kachel las
dieselbe Liste wie die Startseite, und die lässt weg, was jemand
ausgeblendet hat. Bei Temperaturfühlern ist das der Regelfall - man will
keine Kachel voller Zahlen, sondern die Zahl. Gewünscht war aber «wenn
im entsprechenden Raum ein Sensor zugewiesen ist», und ausblenden heisst
nicht abmelden. Temperatur und Feuchte kommen jetzt aus allen Geräten
des Zimmers (`klimaGeraeteImRaum`), alles Übrige an der Kachel weiter
aus den gezeigten.

**Die Probe hätte beides sehen müssen und sah es nicht.** Sie stellte
einen Fühler auf, den niemand ausgeblendet und niemand umgestellt hatte
- den einzigen Fall, der schon vorher ging. `probe.sh` setzt jetzt
`room_only` über dieselbe Route wie die App; mit dem alten Filter meldet
die Probe prompt zwei rote Messungen.

Stellen: `app/src/lib/raumkarte.ts`, `app/src/components/RoomCard.tsx`, `app/src/screens/DashboardScreen.tsx`, `scripts/probe.sh`, `scripts/probe.mjs`

### 542. Rauchwarnmelder: keine Kachel im Zimmer, dafür eine Liste unter System ✓ erledigt

Gewünscht im Haus: «Die Rauchwarnmelder-Kachel soll es in den Räumen
nicht anzeigen. Es soll aber in Einstellungen → System die
Rauchwarnmelder anzeigen mit Status, Batterie, Smoke density, Smoke
density dbm usw.»

**Die Kachel fällt weg - solange der Melder ruhig ist.** Dieselbe Lehre
wie bei den Fenster- und Türkontakten (Punkt 47) und den
Bewegungsmeldern: Was man nicht bedienen kann, ist ein Zeichen wert,
keine Kachel. Die Melder hängen an der Decke, und ihre Kachel sagte
jeden Tag dasselbe. Die halbe Regel ist aber das «solange»: Meldet einer
Rauch, steht er wieder im Zimmer. Eine ausgeblendete Brandmeldung wäre
kein aufgeräumter Bildschirm, sondern ein Fehler. Ein Melder, den der
Hub gar nicht erreicht, gilt dabei nicht als meldend - «on» von einem
Gerät, das seit Tagen still ist, ist der letzte bekannte Wert und keine
Meldung; er steht dafür zuoberst in der Liste unter System.

**Und deshalb braucht es die Liste.** Ein Rauchmelder ist genau das
Gerät, bei dem niemand merkt, dass es still geworden ist - man fasst ihn
nie an. Unter Einstellungen → System steht er jetzt mit Status, Raum,
Batterie, Rauchdichte, Rauchdichte in dB/m, Sabotage, Testmodus und
Funkgüte. Zugeklappt zeigt die Karte nur, was meldet oder nicht
erreichbar ist; eine Brandmeldung hinter einem Pfeil wäre der Fehler,
den die Karte gerade vermeiden soll.

**Die Werte kommen aus dem Gerät, nicht aus einer festen Liste.** Das
«usw.» in der Bitte ist der Punkt: Welche Werte ein Melder führt, hängt
am Modell. Bekanntes bekommt eine deutsche Beschriftung, alles Übrige
steht trotzdem da, mit seinem Feldnamen. Eine Liste, die nur zeigt, was
jemand vorher aufgezählt hat, lässt genau das weg, wonach man sucht.

**Im Hub kamen die Rauchdichten gar nie an.** `MESSWERTE` in
`integrations/zigbee2mqtt.py` ist eine Auswahl und kein Durchlass - was
nicht darin steht, fällt weg. `smoke_density` und `smoke_density_dbm`
standen nicht darin, die Liste hätte also Status und sonst nichts
gezeigt. Dabei kam ein zweiter Fehler heraus: Meldet ein Gerät selbst
«Batterie schwach», rechnete der Hub die Warnung aus dem Prozentwert
nach und überschrieb sie. Melder melden ihren Stand oft in drei Stufen
(100/50/0) - «50 % und schwach» heisst leer, nicht halbvoll.

**Zwei Spalten hiessen beide «Rauchdichte».** Bei Zigbee2MQTT heissen
beide Zahlen «smoke density», und nebeneinander standen zwei gleich
benannte Spalten mit verschiedener Zahl. Im Browser gesehen, nicht
gelesen; die Einheit steht jetzt in der Beschriftung, weil sie hier das
ist, was die zwei unterscheidet.

Die Probe misst beide Hälften. Nur die erste zu messen wäre die
gefährlichere Variante: Eine Kachel wegzunehmen ist leicht, und wenn die
Liste dann fehlt, ist der Melder nirgends mehr zu sehen - schlimmer als
vorher.

Stellen: `app/src/lib/rauchmelder.ts`, `app/src/lib/raum.ts`, `app/src/screens/SystemScreen.tsx`, `hub/homepilot/integrations/zigbee2mqtt.py`, `hub/homepilot/integrations/demo.py`, `scripts/probe.sh`, `scripts/probe.mjs`

### 543. Brandmeldeanlage ✓ erledigt

*lohnt sich sehr · Aufwand: mittel · Hub + App*

Der Anlass: Aqara-Rauchmelder im Haus, und die Doku versprach «warnt
sofort, unabhängig von der Alarmanlage» - getan hat das nur der
Wassermelder. Ein Rauchalarm um drei Uhr blieb ohne Ablauf still, die
Alarmanlage hätte ihn nur scharf gehört. Feuer hält sich nicht an
Betriebsarten.

Jetzt eine eigene Anlage neben der Alarmanlage, unter Einstellungen →
Brandmeldeanlage, für jeden sichtbar, der schalten darf (nachts
quittiert, wer als Erster wach ist):

- **Melder von selbst:** alle `binary_sensor` mit `device_class`
  `smoke` oder `gas`, dazu Kameras, die einen Melder hören
  (`detected_smoke_alarm`, `detected_co_alarm`). Jeder einzeln
  abschaltbar (der in der Werkstatt beim Schweissen).
- **Beim Auslösen, in dieser Reihenfolge:** Push «Rauch gemeldet» mit
  Raum und Bild der nächsten Kamera (Kategorie `smoke`, nie
  zurückgehalten, Ziel: diese Seite), Durchsage auf allen Boxen
  («Achtung, Rauch in Küche…», Text einstellbar), alle Lichter voll,
  Storen hoch, auf Wunsch Türen entriegelt, die übrigen Aqara-Melder
  heulen mit (`buzzer: alarm`). Dazu das Bus-Ereignis `fire`.
- **Wiederholung** alle N Minuten, bis jemand quittiert; **Entwarnung**
  als Nachricht, sobald alle Melder ruhig sind.
- **Quittieren, Stumm (Aqara `buzzer: mute`), Probealarm** (anderthalb
  Sekunden halten).
- **Prüfung:** je Melder «Geprüft» mit Datum, Erinnerung als
  Wartungsmeldung alle 3/6/12 Monate, höchstens einmal im Monat.
- **Verlauf** mit Auslösen, Quittieren, Entwarnung, Prüfungen.
- Zigbee2MQTT gibt Rauch- und Gasmeldern die Befehle `mute`,
  `buzzer_alarm` und `self_test`, sofern die Exposes sie nennen.

Die Alarmanlage bleibt unberührt; wer einen Melder zusätzlich dort
einträgt, bekommt beides. Passt zu 542 (Liste der Melder unter System,
Kachel nur im Alarm): Dort steht, was der Melder misst; hier, was das
Haus tut, wenn er anschlägt. Was die Anlage nicht tut, tut ein Ablauf:
Auslöser «Brandmeldeanlage wird ausgelöst» (die Entität `brand.anlage`)
oder der einzelne Melder.

Stellen: `hub/homepilot/core/brandmelder.py`, `hub/homepilot/integrations/brand.py`, `hub/homepilot/api/routes/brand.py`, `hub/homepilot/integrations/zigbee2mqtt.py`, `hub/homepilot/core/push.py`, `app/src/screens/BrandScreen.tsx`, `app/src/lib/brand.ts`

### 544. Ein Melder, der selbst Lärm macht – als Schritt im Ablauf ✓ erledigt

Gemeldet im Haus: «Ich kann in den Abläufen nicht machen, dass wenn
etwas passiert, der Rauchwarnmelder ein Signal gibt.»

**Er stand dort gar nicht zur Wahl, und das war folgerichtig.** Die
Geräteliste im Ablauf- und Szenen-Editor zeigt nur, was ein Gerät
wirklich kann (`szenengeraete.ts`, `baseCommandOptions`) - der Hub weist
jeden Befehl ab, der nicht in `commands` steht, und ein Chip dafür wäre
ein Knopf, der nichts tut. Ein Melder hatte bis hierher nie Befehle: Er
meldete, mehr nicht. Damit fehlte er in der Liste, ohne dass ein Fehler
im Spiel war.

**Ob er es kann, hängt am Modell und nicht am Wunsch.** Die meisten
Rauchmelder haben zwar eine Sirene, aber nur ihre eigene - auslösen kann
sie niemand sonst. Zigbee2MQTT sagt es am Gerät selbst: Jede
Eigenschaft trägt ein `access`-Bitfeld, und erst das Schreibbit macht
aus einer Meldung einen Befehl. Genau daran hängt es jetzt
(`sirene_art`), und nicht an einer Liste von Modellnamen, die nach dem
ersten neuen Melder falsch wäre.

Der Unterschied ist dabei nicht akademisch: Etliche Melder führen eine
Eigenschaft `alarm`, und bei den meisten ist sie der *Zustand* («ich
schlage gerade an») und kein Befehl. Ohne die Trennung bekäme jeder
davon einen Knopf, der nichts tut.

**Zwei Sprachen für dieselbe Sache.** `warning` ist der Zigbee-Standard
(IAS WD): Tonart, Lautstärke, Blitzlicht und Dauer in einem Rutsch.
`alarm` ist das Ja/Nein vieler Tuya-Melder. Bei `warning` steht «Feuer»
und nicht die Einbruchs-Tonfolge - ein Rauchmelder, der wie eine
Einbruchsirene klingt, sagt dem Haus das Falsche.

**Das Signal hört von selbst auf.** Dreissig Sekunden, im Ablauf
überschreibbar, nach oben auf eine Viertelstunde begrenzt. Eine Sirene,
die nur ein zweiter Befehl stoppt, läuft nach einem Stromausfall im Hub
weiter - und eine vertippte Null mehr wäre eine Viertelnacht. Beim
Abstellen steht `mode: stop` und nicht `duration: 0`: Manche Geräte
lesen die Null als «unbegrenzt».

**Die Befehle heissen `sound_alarm`/`silence_alarm` und nicht
`turn_on`/`turn_off`.** Ein Rauchmelder, den man «einschaltet», klingt
nach «scharf stellen»; gemeint ist «mach jetzt Lärm». Der Name steht
später in jedem Ablauf und wird nicht mehr geändert.

**Und die Karte unter System sagt, wer es nicht kann.** Sonst sucht man
im Editor weiter nach einem Melder, der dort nie erscheinen wird. Wo es
geht, steht daneben ein Knopf «Signal testen» - für den Melder an der
Decke ist das die einzige Art, den Ton je zu hören, ohne Rauch zu
machen. Gäste sehen ihn nicht: dieselbe Hürde wie beim Antippen einer
Kachel.

**Zwei Sitzungen, ein Abend, dieselbe Nummer - und diesmal auch
dieselbe Sache.** Punkt 543 (Brandmeldeanlage) hat parallel den Summer
der Aqara-Melder angebunden (`buzzer: alarm` / `buzzer: mute`,
`self_test`); hier kam der Zigbee-Standard und Tuya dazu. Die Nummer
wanderte nach der Regel: zehn Anker gegen fünfzehn, also wanderte
dieser Block auf 544.

Beim Zusammenführen fiel auf, dass die beiden Hälften einander
brauchten. Die Aqara-Befehle standen im Hub, aber in keinem Chip des
Ablauf-Editors - auf einem Aqara-Melder wäre die Bitte also weiterhin
unerfüllt geblieben. Und die Prüfung «kann das Gerät das?» lief dort
über alle Merkmale statt nur über die stellbaren: Ein Melder, der
`test` bloss *meldet* (Punkt 542 führt es als Wert), hätte einen Knopf
«Selbsttest» bekommen, der ein Feld schickt, das das Gerät nicht kennt.

Am Gerät gilt jetzt **eine** Sprache: Wo ein Summer steht, sticht er,
sonst gilt `warning`/`alarm`. Zwei Chips «Signal geben» nebeneinander
wären zweimal dieselbe Frage. Im Satz des Editors heisst `mute` an
einer Box weiterhin «stumm» und an einem Melder «Signal aus» -
«Rauchmelder Flur stumm» liest sich sonst wie eine Lautstärke.

Stellen: `hub/homepilot/integrations/zigbee2mqtt.py`, `hub/homepilot/integrations/demo.py`, `app/src/screens/automations/szenengeraete.ts`, `app/src/lib/ablaufsatz.ts`, `app/src/screens/automations/entwurf.ts`, `app/src/lib/rauchmelder.ts`, `app/src/screens/SystemScreen.tsx`, `app/src/screens/DashboardScreen.tsx`, `scripts/probe.mjs`

### 545. Welchen Stand die App wirklich ausführt ✓ erledigt

Gezeigt wurde der Hinweis, der seit je unter *System* steht: «Diese App
führt nicht ihren eigenen Stand aus, sondern eine über die Luft
nachgeladene Fassung – die kann älter sein als das, was TestFlight
gerade gebracht hat. Fehlt eine Änderung, die im Build drin sein müsste,
ist das der wahrscheinliche Grund.»

**Der Satz stimmt und hilft trotzdem nicht.** Er nennt eine
Möglichkeit, und wer ihn liest, weiss danach genau so wenig wie vorher:
*Ist* sie es? Die einzige Art, das herauszufinden, war die App zweimal
wegzuwischen und nachzusehen, ob die Änderung nun da ist. Das ist keine
Auskunft, das ist eine Aufgabe.

**Dabei hatte die Seite die Antwort schon halb in der Hand.** Der Hub
nennt seinen Commit seit je («HomePilot 0.2.0 · Stand a1b2c3d»), die
Web-Fassung schreibt ihn in ihre `version.json` - nur die App wusste von
sich selbst bloss, *wann* sie gebaut wurde, nicht *woraus*. Sie war die
Lücke zwischen zwei Angaben, die es längst gab.

**Der Stand kommt jetzt aus der `app.json`.** `rebuild-hub.sh` schreibt
ihn dort hinein, mit demselben `sed`, das schon die Build-Nummer setzt -
und damit an genau der Stelle, die in beides wandert: in den iOS-Build
(das Abbild nimmt die Datei mit hinein) und in die OTA-Fassung, weil
`eas update` die Konfiguration in sein Manifest legt. Jede Fassung trägt
so den Stand, aus dem sie wirklich entstand, nachgeladen oder nicht.

**Geraten wird nichts.** Aus zwei Commit-Kennungen lässt sich die
Reihenfolge nicht ablesen; «älter» oder «neuer» stünde da auf Verdacht.
Der Satz nennt darum beide Stände und was daraus folgt - «eine Änderung,
die nur auf einer der beiden Seiten liegt, fehlt darum auf der anderen»
- und der alte Hinweis erscheint nur noch, wenn wirklich etwas
auseinandergeht. Stimmen beide überein, steht dort die Bestätigung, die
man nach einem Update sucht.

**Eine App von vor diesem Punkt schweigt.** In der `app.json` steht
`"unbekannt"`, bis der Bau den echten Stand hineinschreibt; «unbekannt ≠
a1b2c3d» wäre eine Warnung über nichts.

Nebenbei hiess dieselbe Karte zweimal «Stand» und meinte einmal einen
Commit und einmal ein Datum. Das Datum heisst jetzt «gebaut».

Nur mit Tests belegt und nicht in der Browser-Probe: Der ganze Abschnitt
erscheint auf dem Web gar nicht (dort gibt es keine nachgeladenen
Fassungen, dafür `WebVersionNote`). Was nur nativ passiert, beantwortet
der Browser nicht.

Stellen: `app/src/lib/appstand.ts`, `app/src/screens/SystemScreen.tsx`, `app/app.json`, `deploy/rebuild-hub.sh`, `CLAUDE.md`

### 546. «unknown» in grossen Buchstaben auf frischen Kacheln ✓ erledigt

*lohnt sich · Aufwand: klein · App*

Vier frisch angelernte Zigbee-Klimafühler standen auf der Geräteseite
mit **unknown** als Messwert - in der grössten Schrift, die die Kachel
hat. Das sieht aus wie ein Defekt und ist keiner: Der Hub setzt genau
diesen Platzhalter, bis ein Gerät sich zum ersten Mal meldet
(`integrations/zigbee2mqtt.py`), und ein Zigbee-Sensor meldet sich erst,
wenn sich etwas ändert. Nach der ersten Messung steht dort «21.5 °C».

`format()` in `components/entity/teile.tsx` reichte unbekannte Werte
unverändert durch. Das ist für einen echten Fehlerwert richtig - «error»
auf der Kachel ist hässlich, aber wahr und man kann danach suchen. Für
den eigenen Platzhalter ist es nur ein englisches Wort aus dem Inneren,
das nach aussen dringt. Jetzt wird das knappe Häufchen Werte, die
ausdrücklich «noch keine Messung» heissen (`unknown`, `unavailable`,
`none`, `null`, leer), zum Strich; alles andere bleibt, wie es kommt.

Stellen: `app/src/components/entity/teile.tsx`, `app/src/components/entity/teile.test.ts`

### 547. Der Nachlauf zählt ab der letzten Bewegung ✓ erledigt

Gemeldet im Haus: «Wenn ich bei Abläufen eine Zeit angebe, wie lange es
an sein soll, schaltet es nach dieser Zeit aus. Auch wenn in der
Zwischenzeit wieder eine Bewegung erkannt wurde.»

**Der Hub verlängerte den Nachlauf durchaus - nur kam die Verlängerung
nie an.** `_plan_off` führt je Lampe genau einen Zeitgeber und
überschreibt ihn bei jedem neuen Auslöser; ein Test hält das seit je
fest (`test_motion_light_stays_on_while_there_is_movement`). Die
Verlängerung hängt aber daran, dass der Melder *erneut auslöst* - und
genau das tut ein echter Melder nicht, solange jemand im Raum steht. Er
meldet einmal «on» und bleibt darauf, bis es ruhig wird. Ein zweites
«on» ist für den Hub «nichts geändert» und löst nichts aus.

Das Licht ging deshalb mitten im Betrieb aus - und der Melder konnte es
nicht einmal wieder anschalten, weil er ja nie auf «off» gewesen war.
Man stand im dunklen Flur und musste erst hinaus und wieder hinein.

**Also wird am Ende der Frist nachgesehen statt ausgeschaltet.** Sagt
der Melder immer noch «Bewegung», ist die letzte Bewegung *jetzt*, und
die Frist zählt von vorn (`core/light.py`, `bewegung_haelt_an`). Nicht
auf den nächsten Auslöser warten, sondern den Zustand lesen: Der steht
ohnehin da.

**Nur Melder, und im Zweifel nein.** Ein Fensterkontakt, den der Hub für
einen Bewegungsmelder hielte, hielte das Licht an, solange das Fenster
offen steht. Und ein Ablauf ohne Melder - «um 18:00 das Licht an» - hat
gar keinen Auslöser mit Zustand; dort gilt die Zeit wie bisher.

**Der Preis, mit offenen Augen:** Ein Melder, der auf «on» hängen
bleibt - ein verlorenes «off» kommt bei Funkmeldern vor -, hält das
Licht an, bis ihn jemand richtet oder das Licht von Hand ausschaltet.
Das ist die richtige Lesart der Auskunft, die der Hub hat: Solange das
Gerät Bewegung meldet, ist Ausschalten falsch. Der umgekehrte Fehler
traf jeden Abend, dieser trifft ein defektes Gerät - und er ist
sichtbar.

**Zwei alte Tests hielten genau den Fehler fest.** Sie schalteten den
Melder an und liessen ihn an, während sie erwarteten, dass das Licht
ausgeht. Sie lassen jetzt erst Ruhe einkehren - so, wie es im Flur
zugeht.

Und die Zahl sagt jetzt selbst, was sie heisst: «Zählt ab der letzten
Bewegung.» Sie sah aus wie ein harter Zeitgeber und wurde auch so
gelesen.

Stellen: `hub/homepilot/core/light.py`, `hub/homepilot/core/automation.py`, `app/src/screens/automations/szenen-editor.tsx`

### 548. Ein Zigbee-Fühler ohne Einheit ist nur eine Zahl ✓ erledigt

*lohnt sich · Aufwand: klein · Hub*

Im Haus aufgefallen: In der Waschküche steht die Temperatur im Raumkopf
(Homematic, «Temperatur Rack»), im Wohnzimmer nicht - dort hängt ein
Aqara-Fühler über Zigbee. Und beim Aqara fehlte im Anpassen-Blatt die
Zeile «Gilt für: nur diesen Raum / das ganze Haus», beim Homematic war
sie da. Zwei Symptome, eine Ursache.

Die App erkennt einen Klimafühler an der **Einheit**, nicht am Namen
(`lib/klimachip.ts`, Punkt 467). Das ist mit Bedacht so: Ein
Prozentwert kann Feuchte, Batteriestand oder die Auslastung eines
Funkmoduls sein, und «°C» kann vom Grill kommen. `istKlimaFuehler()`
prüft deshalb `state.unit` - und die Zigbee-Integration setzte nie
eine. Für Melder vergab sie eine `device_class` (Rauch, Bewegung,
Kontakt), für Messfühler gar nichts: Der Aqara lieferte eine nackte
Zahl.

Daran hängt mehr, als man beim Lesen der einen Zeile vermutet:
`klimaKandidaten()` für Raumkopf und Kopfzeile, der Hitze-Hinweis, und
eben die Zeile «Gilt für» in `EntityCard.tsx`. Ohne sie liess sich der
Fühler nicht einmal *bitten*, in die Kopfzeile zu kommen - die
Einstellung, mit der man es sagen würde, stand gar nicht da.

Jetzt bringt jede Sensorkachel Einheit und Art ihres Hauptwerts mit
(`messwert_merkmale`), und zwar schon beim Anlegen und nicht erst mit
der ersten Meldung: Ein Fühler, der sich tagelang nicht rührt, wäre
sonst so lange eine Zahl ohne Bedeutung. Bei Meldern sticht weiterhin
die Klasse des Melders - ein Bewegungsmelder, der nebenbei Helligkeit
misst, ist ein Bewegungsmelder, und die Alarmanlage entscheidet daran,
ob er nachts mitwacht.

Stellen: `hub/homepilot/integrations/zigbee2mqtt.py`, `hub/tests/test_zigbee2mqtt.py`


### 549. Wetter und Musik gehören nicht unter die Geräteliste ✓ erledigt

Gemeldet im Haus, mit Bild: «Bei Einstellungen → Geräte sollen diese
Karten entfernt werden» - die Wetterkarte mit Wochenvorhersage und der
Musikplayer der Wohnung, beide unter der Geräteliste.

**Dieselbe Überlegung wie im Zimmer und auf der Raumliste, nur
schärfer.** Die Spalte rechts trägt, was man sehen will, wo man stehen
bleibt: Wetter und Hausmusik auf der Startseite. Geräte ist das
Gegenteil davon - dort sucht man ein *bestimmtes* Gerät, mit Suchfeld,
Filterknöpfen und Sortierung darüber. Das Wetter von Zell beantwortet
keine Frage, die man dabei stellt. Auf dem Telefon standen die beiden
Karten unter der Liste und schoben sie unter den Rand; auf dem iPad
kosteten sie eine Kachelspalte.

Die Entscheidung lag schon an der richtigen Stelle
(`lib/seitenspalte.ts`) - der Geräteliste fehlte bloss ihr Fall.

**Die Probe misst es mit Gegenprobe.** Auf der Startseite *muss* die
Musikkarte stehen: Ohne diese Zeile wäre die Messung auch für eine App
grün, in der die Spalte überall fehlt. Dieselbe Falle gab es hier schon
einmal (Punkt 509).

**Die Wetterkarte bleibt dort ungemessen, und das steht auch so da.**
Der Prüfstand führt eine Wetter*warnung*, aber kein Gerät der Art
«weather» - eine Zeile «keine Wetterkarte» wäre immer grün gewesen,
ohne etwas zu prüfen. Der Versuch, dem Demo-Hub ein Wettergerät zu
geben, riss prompt sechs fremde Tests mit: Wer in seinem Test ein
eigenes Wetter anlegt, bekam plötzlich das der Demo. Beide Hälften der
Spalte hängen ohnehin an derselben Entscheidung, und die ist im Test
der reinen Funktion geprüft - für beide.

Licht, Storen und Kameras behalten die Spalte vorerst: Dort bedient man
Geräte, statt eines zu suchen. Gebeten wurde um die Geräteliste.

Stellen: `app/src/lib/seitenspalte.ts`, `app/src/components/SidePanel.tsx`, `app/src/screens/DashboardScreen.tsx`, `scripts/probe.mjs`

### 550. Einrichten und Werkzeug gehören ans Ende der Geräteliste ✓ erledigt

Gemeldet im Haus, mit Bild: «Die Karte ‹Noch einzurichten› und
‹Werkzeuge› sollen ganz unten angezeigt werden und sollen ausserdem
eingeklappt sein.»

**Beide standen über der Liste - also vor dem, weswegen man die Seite
öffnet.** Auf dem Bild: 78 Geräte ohne Raum, aufgeklappt, eine
Bildschirmlänge lang. Wer ein bestimmtes Gerät suchte, scrollte jedes
Mal daran vorbei. Einrichten tut man einmal je Gerät, aufräumen ein
paarmal im Jahr; gesucht wird täglich - und was am seltensten gebraucht
wird, gehört nach unten.

**Zugeklappt, aber nicht verschwunden.** «Noch einzurichten» behält
seine Zeile «78 ohne Raum, 2 mit dem Namen aus der Verpackung»: Das ist
die Auskunft, an der man entscheidet, ob sich das Aufmachen lohnt. Eine
Karte, die zugeklappt gar nichts mehr sagt, hätte man ebenso gut
löschen können.

Die Meldung der Werkzeuge («Umgehängt: …», «Nichts umzuhängen») steht
ausserhalb des Zugeklappten: Was ein Knopf gemeldet hat, darf nicht
verschwinden, weil man die Karte danach zumacht.

**Die Probe misst beides, und zwar gegen etwas.** «Unten» ohne Bezug
wäre keine Messung - die beiden Karten lagen vorher schon
untereinander, nur eben über der Liste. Gemessen wird darum gegen eine
Gerätekachel: Mit dem alten Stand meldet die Probe «Karte bei 449,
Kachel bei 2352». Dass zugeklappt wirklich zugeklappt ist, hat seine
eigene Gegenprobe: Nach einem Tipp auf «Werkzeuge» muss der Knopf da
sein, sonst wäre die Messung auch für eine App grün, in der es die
Karte gar nicht mehr gibt.

Stellen: `app/src/screens/DashboardScreen.tsx`, `app/src/components/Einrichtungshilfe.tsx`, `app/src/components/DeviceTools.tsx`, `scripts/probe.mjs`

### 551. Heimkommen muss sofort zählen, nicht beim nächsten Takt ✓ erledigt

Gemeldet im Haus: «Als wir heute nachhause gekommen sind, hat die
Alarmanlage ausgelöst. Diese hätte sich doch automatisch deaktivieren
sollen, wenn wir nachhause kommen.»

**Sie hätte - nur kam sie zu spät.** Die Kopplung an die Anwesenheit gab
es längst (Punkt 421, `core/alarmanwesenheit.py`), und ihr Docstring
sagt das Richtige: «Wer heimkommt, steht in der Eingangsverzögerung, und
die läuft. Zehn Minuten zu warten hiesse, die Sirene abzuwarten.»
Geprüft wurde sie aber nur im **Takt** - und der läuft einmal je Minute
(`core/watchdog.py`, `INTERVAL = 60`), während die Eingangsverzögerung
dreissig Sekunden dauert (`entry_delay`). Wer heimkam, verlor dieses
Rennen öfter, als er es gewann: erst die Sirene, dann die Nachricht, man
könne sie abschalten.

Dazu kam, dass `_on_state_changed` gleich am Anfang alles wegwarf, was
nicht in `scharf`, `ausgang` oder `verdacht` geschah - die
Eingangsverzögerung selbst war also gar nicht dabei. Die Heimmeldung
wird jetzt **vor** dieser Abfrage ausgewertet, ausdrücklich auch aus
`eintritt` und `ausgeloest` heraus: Genau dann braucht man es.

**Die Gegenprobe gehört dazu.** Nur Geräte mit der Geräteklasse
`presence` zählen (`ist_person`). Ohne diese Schranke wäre der neue Weg
eine offene Tür: Jeder Melder, der sich meldet, schaltete die Anlage ab
- und der erste, der sich beim Heimkommen meldet, ist der Türkontakt.
Ein Test hält das fest.

**Was das nicht behebt:** Die Vorgabe der Einstellung ist
«vorschlagen», nicht «automatisch» - mit Absicht (ein Telefon in einer
fremden Hand hebt sonst die Anlage auf, siehe den Kopf von
`alarmanwesenheit.py`). Wer will, dass es von selbst geschieht, legt
den Schalter unter Alarmanlage → Anwesenheit um. Ohne ihn kommt
weiterhin nur eine Nachricht - jetzt allerdings sofort statt bis zu
einer Minute später.

Stellen: `hub/homepilot/integrations/alarm.py`, `hub/homepilot/core/alarmanwesenheit.py`

### 552. Warum der Grill ausgefallen ist – und warum keine Live-Karte kam ✓ erledigt

Gemeldet im Haus, mit zwei Bildern: «Die Pit-Boss-Integration
funktioniert nicht. Der Smoker ist eingeschaltet und läuft. Ich möchte
auch so eine Live-Aktivität.» Das eine Bild zeigte unter *Ausfälle*
«pitboss · 12. Sept., 07:35 – noch ausgefallen», das andere die
Live-Aktivität der Hersteller-App.

**Zwei Symptome, eine Ursache.** Die Live-Karte für den Grill gibt es
längst (`core/livekarten.py`, `karten_grill`: Ist- gegen Zieltemperatur,
Flammensymbol, Fortschrittsbalken). Sie verlangt drei Dinge: Der Grill
läuft, er ist **erreichbar**, und ein Temperaturziel ist gesetzt. Genau
die mittlere Bedingung fiel weg - also blieb auch die Karte aus. Wer
beides getrennt meldet, sucht zwei Fehler, wo einer ist.

**Warum der Ausfall nicht zu deuten war.** Die Abfrageschleife fing
jeden Fehler ab, meldete `{}` und loggte auf `debug`. Unter *Ausfälle*
stand damit «noch ausgefallen» und sonst nichts, und im Log stand gar
nichts. Der Grund war weggeworfen, bevor ihn jemand lesen konnte - und
wer danebensteht und sieht, dass der Smoker läuft, kann daraus nicht
schliessen, woran es liegt.

Jetzt steht der Grund an der Kachel (`problem`, dieselbe Stelle, die
Homematic und V-Zug längst füllen) und der **Wechsel** im Log: einmal
als Warnung, wenn er ausfällt, einmal als Notiz, wenn er wiederkommt.
Nicht bei jeder Runde - zwischen zwei Grillabenden ist das Gerät
wochenlang aus, und das ist kein Fehler, nur «nicht da».

**Und ein Werkzeug, das die Frage ganz beantwortet.** `grillcheck` geht
die Kette Schritt für Schritt durch: die Konfiguration, wie der Hub sie
liest; den versuchten Weg (lokal oder über die Wolke); ob das Modell
aufgelöst werden konnte (scheitert `start()` *vor* der Verbindung, ist
es die config.yaml, sonst das Gerät); den rohen Zustand von der Platine
neben dem, was der Hub daraus macht. Zum Schluss die drei Bedingungen
der Live-Karte als Satz - und die drei, die nichts mit dem Grill zu tun
haben: apns-Block in der config.yaml, ein Telefon mit Start-Token, und
ob jemand die Live-Aktivitäten im Profil abgeschaltet hat. Ohne diese
Zeilen sucht man den Fehler beim Grill, während er im Telefon sitzt.

`fehlergrund` ist dabei die reine Hälfte: `TimeoutError()` trägt gar
keinen Text, und ohne Übersetzung stünde auf der Kachel ein Doppelpunkt
mit nichts dahinter.

**Was das nicht behebt:** Warum der Grill nicht antwortet, weiss erst
der Lauf im Haus. Das Werkzeug sagt es dann in einer Zeile.

Stellen: `hub/homepilot/integrations/pitboss.py`, `hub/homepilot/grillcheck.py`, `CLAUDE.md`

### 553. Die Grillkarte in der Form, die man vom Sofa aus liest ✓ erledigt

Gewünscht im Haus, mit einem Bild der Hersteller-App: «Die Live-Aktivität
soll so aussehen (auch inkl. den Kerntemperatursensoren, 4 Stk.)»

**Die Karte gab es (Punkt 552), sie war nur die falsche Form.** Die
generische Live-Karte ist eine schmale Zeile: Symbol, Titel, Text,
Balken. Für den Küchen-Timer und die Waschmaschine ist das genau
richtig; beim Grill nicht. Dort sieht man zweimal hin - erst «ist der
Ofen so weit», dann «ist das Fleisch so weit» -, und beides soll man
vom Sofa aus lesen können, ohne das Telefon in die Hand zu nehmen.

Jetzt steht die Gartemperatur **gross** links, darunter «Heizt auf 110°C»
und der Balken, und rechts je ein Kreis für die eingesteckten
Fleischfühler. Die grosse Zahl ersetzt dabei das Flammensymbol: Ein
Symbol daneben wäre der Platz, den die Zahl braucht.

**Eine Form bleibt es trotzdem.** `gross` und `werte` sind optional -
setzt sie niemand, ist die Karte die schmale Zeile wie bisher. Der
Grundsatz der Datei («eine Form, viele Inhalte»; was daraufsteht,
entscheidet der Hub) gilt weiter.

**Warum die Farben beim Hub liegen.** Fühler 2 ist am Montag derselbe
wie am Sonntag, und wer «der gelbe ist das Nackenstück» denkt, soll das
auch beim zweiten Stück Fleisch noch dürfen. Fest je Nummer, nicht der
Reihe nach vergeben (`FUEHLERFARBEN`).

**«Heizt auf» statt «104° → 110°».** Die Ist-Temperatur steht jetzt
gross daneben; zweimal dieselbe Zahl auf einer Karte liest niemand
zweimal. Und ist der Grill auf Temperatur, sagt die Zeile «Hält 110°C» -
mit zwei Grad Spielraum, weil ein Pelletgrill um seinen Sollwert pendelt
und der Satz sonst im Sekundentakt umspränge.

**Die Einheit kommt vom Gerät.** Ein Grill in Fahrenheit meldet 350, und
«350 °C» wäre eine Behauptung über glühendes Blech.

**Ein Test hält die beiden Swift-Fassungen zusammen.**
`HausAktivitaetAttributes` steht zweimal - in der App und in der
Widget-Erweiterung. Gehen sie auseinander, merkt es niemand: Codable
überliest unbekannte Schlüssel stillschweigend, und ein Feld, das nur
in der App steht, kommt auf der Karte nie an - man sucht den Fehler
dann im Hub. Für Swift gibt es in diesem Repo keinen Übersetzer, also
prüft ein Jest-Test die Feldnamen beider Dateien gegeneinander. Seine
Gegenprobe («findet überhaupt Felder») hat sich sofort bezahlt gemacht:
Der erste Anlauf griff in `index.swift` die `ContentState` der
**Haustür**-Karte und verglich zwei falsche Listen.

**Was das braucht:** einen TestFlight-Build. Die Karte lebt in der
Widget-Erweiterung, und die ist nativ - eine nachgeladene Fassung
erreicht sie nicht. Die `runtimeVersion` bleibt trotzdem, wo sie ist:
Es kommt kein natives Modul dazu, und ein Sprung schnitte das Haus
ohne Not von Nachladungen ab (siehe CLAUDE.md).

Stellen: `hub/homepilot/core/livekarten.py`, `app/modules/live-aktivitaet/ios/HausAktivitaetAttributes.swift`, `app/targets/widget/index.swift`, `app/src/lib/livekarte-struktur.test.ts`

### 554. Der Grill meldet sich: auf Temperatur, und das Fleisch ist so weit ✓ erledigt

Gewünscht im Haus, mit einem Bild der Hersteller-App: «Diese Pushs will
ich auch. Wenn der Grill die Zieltemperatur erreicht hat, aber auch,
wenn ein Kerntemperaturmesser das Ziel erreicht hat.»

**Zwei Momente, und sie meinen Verschiedenes.** «Der Grill ist auf
Temperatur» heisst: jetzt legt man auf. «Fühler 2 ist so weit» heisst:
jetzt nimmt man herunter - und das ist die Meldung, für die man beim
Grillen aufs Telefon sieht.

**Gemeldet wird die Flanke, nicht der Zustand.** «Ist über dem Ziel»
bleibt zwanzig Minuten lang wahr, und zwanzig Minuten lang jede Runde zu
melden wäre kein Hinweis, sondern ein Wecker. Zurückgesetzt wird, wenn
der Wert wieder deutlich unter das Ziel fällt - wer den Sollwert
hochdreht, bekommt die Meldung also erneut, wer bloss ums Ziel pendelt,
nicht. Beim Grill mit zwei Grad Spielraum (ein Pelletgrill regelt über
die Förderschnecke), beim Fühler ohne: «63 statt 61» ist beim Fleisch
der Unterschied, um den es geht.

**Das Fühlerziel liegt beim Hub.** Die Steuerplatine meldet je Fühler
nur die Temperatur; ob sie auch ein Ziel führt, weiss erst ein Blick auf
ihren rohen Zustand (`grillcheck` druckt ihn, Punkt 552). Gesetzt wird
es auf der Grillkachel, mit festen Garstufen statt eines Zahlenfelds -
beim Grillen hat man fettige Finger und sucht keine Tastatur. Und die
Stufen tragen den Garpunkt im Namen: «63°» beantwortet die Frage nicht,
«Schwein 63°» schon.

**Der Fehler, den erst der laufende Hub zeigte.** `hub.data` führt
Listen von Zeilen (`core/persistence.py`): `get` macht aus allem anderen
`list(...)`. Das Ziel lag als verschachteltes Wörterbuch darin -
geschrieben wurde es, gelesen kam eine Liste seiner *Schlüssel* zurück,
und die Meldung wäre nie gekommen. Der erste Test war grün, weil er
dasselbe Wörterbuch angenommen hatte wie der Code. Gefunden hat es ein
`curl` gegen den Prüfstand.

**Die Grillkachel hing am Namen der Anbindung.** `integration ===
'pitboss'` - dasselbe Gerät, aber die falsche Frage: Ein Grill einer
anderen Anbindung bekam die Spülmaschinen-Kachel, und der Prüfstand
konnte die Kachel überhaupt nie zeigen. Jetzt entscheidet das
Temperaturziel, wie im Hub schon überall (`istGrill`).

**Zwei Messungen der Probe waren wertlos, und das war der lehrreichste
Teil.** Ein Hub aus einem früheren Lauf hing noch am Port; der eigene
kam nicht hoch, und die Gesundheitsprüfung war trotzdem zufrieden - sie
fragt den Port, nicht den eigenen Prozess. Gemessen wurde gegen fremden
Code: Ein absichtlich eingebauter Fehler blieb grün, und nach dem
Beheben blieb es rot. Beides behoben: `probe.sh` bricht jetzt ab, wenn
auf dem Port schon jemand antwortet, und räumt seinen Hub am Ende
wirklich weg (`$HUB_PID` ist die Subshell, nicht das Python darin).

**Und ein Test, den der Demo-Grill umwarf.**
`test_die_auslieferung_haelt_die_anfrage_bis_das_bild_da_ist` hing an
einem Personen-Fenster von einer halben Sekunde: Dauert der Aufbau unter
Last länger, hat der Hub längst mit dem Bild vom leeren Flur
abgeschlossen. Eine Entität mehr in der Demo genügte, und der Test fiel
zuverlässig - ohne dass sich an der Route etwas geändert hätte. Das
Fenster ist dort jetzt weit; wie kurz es sein darf, prüfen die Tests
daneben.

Stellen: `hub/homepilot/core/grillmeldung.py`, `hub/homepilot/core/watchdog.py`, `hub/homepilot/core/push.py`, `hub/homepilot/core/pushziel.py`, `hub/homepilot/core/pushbeispiel.py`, `hub/homepilot/core/livekarten.py`, `hub/homepilot/api/routes/push.py`, `hub/homepilot/api/models.py`, `hub/homepilot/integrations/demo.py`, `app/src/lib/grillziel.ts`, `app/src/components/entity/koerper.tsx`, `app/src/components/EntityCard.tsx`, `scripts/probe.sh`, `scripts/probe.mjs`

### 555. Der Grill gross - ein Blatt, drei Wege dorthin ✓ erledigt

Gewünscht im Haus, wieder mit einem Bild der Hersteller-App: «So eine
Popup-Karte will ich auch im Raum Grill. Wenn man auf die
Live-Aktivität klickt, oder auf eine Push vom Grill, soll man auf die
Seite Grill kommen und das Popup soll sich öffnen.»

**Warum ein eigenes Blatt und nicht die Kachel.** Beim Grillen steht man
daneben und sieht alle paar Minuten hin - meist von weiter weg, oft mit
einer Zange in der Hand. Die Kachel liegt zwischen anderen und trägt
kleine Schrift. Auf dem Blatt steht die Gartemperatur so gross, dass man
sie vom Sofa aus liest, darunter der Balken und wohin es geht, und
darunter die vier Fühler als Kreise - genau die Reihenfolge, in der man
hinsieht: erst «ist der Ofen so weit», dann «ist das Fleisch so weit».

**Vier Kreise, immer - auch die leeren.** Am Demo-Grill stecken zwei
Fühler, und eine Fassung, die nur die steckenden zeigt, sieht für sich
richtig aus. Sie ist es nicht: Man sieht dann nicht, welcher Platz noch
frei ist, und steht am Gerät und rät, ob man den richtigen Anschluss
erwischt hat. Der leere Kreis sagt «—» und nicht eine Zahl: Eine geerbte
Temperatur vom Nachbarplatz nähme man als Antwort, und dann liegt rohes
Fleisch auf dem Teller.

**Drei Wege, ein Ziel.** Die Live-Aktivität trägt jetzt
`homepilot://grill/<id>` statt der Raumadresse; die Push des Grills
(Punkt 554) landet über `geraet:<id>` im selben Blatt, weil die App den
Grill am Temperaturziel erkennt; und auf der Kachel steht ein Knopf
dafür. Der Weg über den Raum liesse einen auf der Raumseite stehen, mit
der Kachel irgendwo dazwischen - genau der Zwischenschritt, den man mit
heissen Händen nicht macht.

**Was bewusst fehlt**, weil im Bild rot durchgestrichen: der Umschalter
zwischen °C und °F und das Licht. Die Einheit kommt vom Gerät, und sie
hier umzustellen hiesse, dem Grill etwas anderes zu sagen als der
Kachel. Anzünden fehlt ebenfalls und aus dem alten Grund: Es entfacht
ein Feuer in einem Gerät, neben dem gerade niemand stehen muss, und
diese Entscheidung bleibt bei der Kachel mit ihrer Rückfrage.
Ausschalten bleibt - das ist die sichere Richtung.

**Kein Tipp auf die ganze Kachel, sondern ein Knopf.** Der erste Entwurf
öffnete das Blatt beim Tipp irgendwo auf die Grillkachel, wie bei der
Kamera. Diese Kachel ist aber voller Griffe: zwei Schritte für die
Gartemperatur, je eine Zeile pro Fühler, Anzünden, Aus. Im Web läuft der
Tipp durch die inneren Griffe hindurch weiter (`react-native-web` kennt
kein Aufhören von selbst - deshalb ruft die Privatsphäre-Taste der
Kamerakachel `stopPropagation`), und dann öffnet sich bei jedem dieser
Griffe noch das Blatt obendrauf. Ein eigener Knopf kostet einen halben
Quadratzentimeter und keine Überraschung.

**Die Messung, die wirklich misst.** Beide neuen Prüfungen wurden gegen
den alten Stand rot gesehen: ohne den Knopf meldet die Probe «Die
Grillkachel hat einen Knopf zum Blatt» rot, und mit einer Fassung, die
nur die steckenden Fühler zeigt, meldet sie «sichtbar: 1, 2». Eine
Messung, die bloss «es stehen Kreise da» prüft, wäre grün geblieben,
während das Blatt zwei Plätze verschluckt.

Stellen: `app/src/screens/dashboard/Grillvollbild.tsx`, `app/src/screens/DashboardScreen.tsx`, `app/src/components/EntityCard.tsx`, `app/src/components/entity/koerper.tsx`, `app/src/lib/grillziel.ts`, `hub/homepilot/core/livekarten.py`, `scripts/probe.mjs`

### 556. Die Grillkarte in der Form der Hersteller-App ✓ erledigt

Gewünscht im Haus, mit dem Bild der Pit-Boss-Karte: «Die
Live-Aktivitätskarte soll so aussehen.» Links die Gartemperatur riesig
mit der Einheit klein daneben, darunter «Heating to 110°C» und ein
Balken mit Knopf; in der Mitte oben der Name, unten «SET TIMER»; rechts
die Fühler als Kreise übereinander, die Ziffer in ihrer Farbe.

**Was sich gegenüber Punkt 553 ändert.** Dort stand die Zahl zwar schon
gross, aber in der alten Zeile - Symbol links, Text daneben, Kreise in
einer Reihe rechts. Das war die Form der Waschmaschinenkarte mit einer
grösseren Schrift. Jetzt hat der Grill seine eigene Anordnung
(`GrillKarte` im Widget), und die schmale Zeile bleibt, was sie war,
für Timer, Waschmaschine und Sauger.

**Zahl und Einheit trennt das Widget, nicht der Hub.** Der Hub schickt
weiter «104°C» als einen Text, und eine ältere Hülle zeigt ihn genau so.
Das Widget zerlegt ihn für die Typografie - die Ziffern gross, den Rest
klein. Ein zweites Feld dafür hätte jede Hülle vor der Wahl gestellt,
welches sie glaubt.

**Der Griff unten kommt vom Hub.** «Timer stellen» führt in die Küche,
wo der Küchen-Timer wohnt (`homepilot://timer`, dieselbe Adresse wie
auf seiner eigenen Karte). Als Inhalt (`link`) und nicht fest im
Widget: Die Karte ist eine Form für alles, und was auf ihr steht,
entscheidet allein der Hub. Der Sync-Test der beiden Swift-Fassungen
kennt die neue Struktur - ohne sie im Widget käme der Griff nie an.

**Bis zwei Fühler übereinander, ab drei in zwei Spalten.** Vier
übereinander wären 220 Punkte; mehr als 160 lässt der Sperrbildschirm
einer Karte nicht. Die Höhe der Karte ist nach oben begrenzt, nicht
fest: In der Dynamic Island bekommt sie weniger Platz.

**Die Ziffer trägt die Farbe, der Ring bleibt grau.** So steht es im
Bild, und die gelbe 2 auf dunklem Grund ist von weiter weg besser zu
lesen als ein gelber Ring um eine weisse 2.

Ein TestFlight-Build gehört dazu - das Widget ist nativ. Die
`runtimeVersion` bleibt: kein neues Modul.

Stellen: `app/targets/widget/index.swift`, `app/modules/live-aktivitaet/ios/HausAktivitaetAttributes.swift`, `app/src/lib/livekarte-struktur.test.ts`, `hub/homepilot/core/livekarten.py`

### 557. Der Tipp auf die Grillkachel öffnet das Blatt - und schaltet nichts ✓ erledigt

Aus dem Haus, kurz nach Punkt 555: «Wenn ich auf die Grillkarte
drücke, schaltet sich der Grill aus.» Und: «Soll der Grill beim
Antippen als Popup öffnen und so aussehen» - mit dem Bild der
Grillseite aus der Hersteller-App, °C/°F-Umschalter und Licht rot
durchgestrichen.

**Der Fehlgriff.** Die Kachel trug einen Aus-Knopf in ihrer
Knopfreihe - und auf dem Grill im Haus war es der einzige dort:
Anzünden ist aus gutem Grund nicht freigegeben, ein Licht hat der
Grill nicht. Ein runder Knopf allein unten links, 38 Punkte, ohne
Rückfrage, auf einer Kachel, die man beim Grillen alle paar Minuten
antippt. Wer die Kachel traf, traf ihn. Punkt 555 hatte das Blatt
bewusst über einen eigenen Knopf geöffnet statt über die Kachel, weil
die Kachel «voller Griffe» war - das war der Fehler von der anderen
Seite her: Nicht der Weg zum Blatt war zu ändern, sondern die Griffe
gehörten von der Kachel weg.

**Jetzt: Die Kachel zeigt, das Blatt bedient.** Auf der Kachel stehen
Temperatur, Ziel, die Fühlerzeilen mit ihren Zielen und eine Störung -
nichts davon ist ein Griff. Der Tipp irgendwo darauf öffnet das Blatt.
Dort steht alles Bedienen, wo Platz dafür ist: die Gartemperatur (ein
Tipp auf die grosse Zahl bietet die festen Stufen an, wie im
Ablauf-Editor), je Fühler sein Ziel, «Timer stellen», und unten der
Schalter. **Aus und Anzünden fragen nach** - erster Tipp fragt, zweiter
tut. Ein Feuer löscht oder entfacht man nicht mit einem Fehlgriff.

**Die Ziele hält die Startseite, nicht die Kachel.** Vorher holte die
Kachel die Fühlerziele selbst vom Hub und das Blatt noch einmal - zwei
Abfragen desselben Stands, die auseinanderliefen, sobald man im Blatt
ein Ziel setzte. Jetzt holt `DashboardScreen` sie einmal, sobald ein
Grill da ist, und reicht sie an beide.

**Die Farben stimmen jetzt mit dem Gerät überein.** Aus dem Bild
abgelesen: 1 grün, 2 gelb, 3 rot, 4 violett. Vorher stand «1 blau,
4 grün» - geraten. Wer die gelbe 2 am Grill sucht, soll auf Karte und
Blatt dieselbe finden. Die leeren Plätze sagen «- - -°», wie am Gerät.

**Gemessen.** Die Probe tippt auf die Fühlerzeile der Kachel - die
Zeile, die vorher selbst ein Griff war -, sieht das Blatt aufgehen und
fragt den Hub, ob der Grill noch läuft. Dann setzt sie im Blatt ein
Ziel, liest es am Hub zurück und danach auf der Kachel. Auf dem Telefon
prüft sie zusätzlich, dass die vier Kreise nicht seitlich hinausragen.
Gegen den alten Stand rot gesehen: ohne den Tipp auf die Kachel bleibt
das Blatt zu.

Stellen: `app/src/components/entity/koerper.tsx`, `app/src/components/EntityCard.tsx`, `app/src/screens/DashboardScreen.tsx`, `app/src/screens/dashboard/Grillvollbild.tsx`, `app/src/lib/grillziel.ts`, `hub/homepilot/core/livekarten.py`, `app/targets/widget/index.swift`, `scripts/probe.mjs`

### 558. Die Grillkarte folgt jedem Messwert - und warum die Push ausblieb ✓ erledigt

Aus dem Haus, mit zwei Bildern: «In der Live-Aktivität steht 108, der
Grill hat aber schon 110 Grad erreicht. Ausserdem habe ich keine Push
bekommen, dass es die Zieltemperatur erreicht hat.»

**Die Karte hing hinterher - mit Absicht, nur zu lange.** Der Grill
misst alle dreissig Sekunden, und die Kachel in der App zeigt jeden
Messwert sofort über den WebSocket. Die Karte auf dem Sperrbildschirm
dagegen durfte sich frühestens alle 45 Sekunden aktualisieren
(`UPDATE_ABSTAND`, gegen einen Sekundentakt gedacht), und das nur im
20-Sekunden-Takt der Live-Karten - macht bis zu anderthalb Minuten
Rückstand, also genau «108 statt 110» und «58/73 statt 57/74». Jede
Karte darf jetzt einen eigenen Abstand mitbringen, und die Grillkarte
bringt einen kurzen: Jeder Takt, in dem sich etwas geändert hat,
sendet. Öfter als der Grill misst, wird es dadurch nicht. Apples Budget
trägt das - die App meldet häufige Updates an
(`NSSupportsLiveActivitiesFrequentUpdates`).

**Die Push gibt es erst seit Punkt 554.** «Hält 110°C» auf der Karte
beweist nur Punkt 553 - den Text gab es dort schon, den Wächter für die
Meldung noch nicht. Wer die Karte sieht und die Push vermisst, sieht
darum zuerst unter *System* nach, welchen Stand der Hub ausführt.
`grillcheck` sagt seither auch, ob die Meldung jetzt käme (dieselbe
Rechnung wie im Wächter) und wer die Kategorie abbestellt hat - und
fehlt diese Zeile in seiner Ausgabe, ist der Hub älter als Punkt 554.

Stellen: `hub/homepilot/core/livekarten.py`, `hub/homepilot/grillcheck.py`, `hub/tests/test_livekarten.py`

### 559. Ein Bild je Grill auf der Kachel, die Zahlen daneben ✓ erledigt

Aus dem Haus, mit dem Bild des Raums «Grill»: «Hier soll ein Bild von
je dem Grill angezeigt werden. Das Popup soll sich öffnen, wenn man auf
den Grill tippt. Neben dem Bild vom Grill sollen kurz die wichtigsten
Infos stehen wie die aktuelle Temperatur und die Zieltemperatur. Der
Smoker ist ein Pit Boss PB1150PS2 und der Räucherschrank ein PBV4PS2.»

**Gezeichnet, nicht fotografiert.** Wie das Fenster der Storenkachel
(`CoverVisual`): der liegende Pelletgrill mit Trichter und Kamin, der
stehende Räucherschrank mit Glastüre. Ein Hersteller-Foto gehört nicht
ins Repo - und die Zeichnung kann zeigen, was das Foto nicht kann: Läuft
der Grill, glüht der Feuerraum.

**Die Bauart kommt vom Modell.** Pit Boss nennt seine stehenden
Schränke «PBV…» (vertical); alles andere ist ein liegender Grill. Das
Modell steht in der config.yaml und reist seit diesem Punkt mit dem
Zustand des Geräts mit (`grill_state(…, model)`) - von Anfang an, damit
auch ein kalter, nicht erreichbarer Grill sein Bild hat. Der Demo-Grill
trägt dasselbe Modell wie der Smoker im Haus.

**Daneben nur die zwei Zahlen**, die man beim Grillen wissen will:
die Temperatur gross, das Ziel darunter, dann die Fühler. Ein kalter
Grill sagt nur «Aus» - ein Ziel ohne Feuer ist keine Auskunft. Das
Popup kommt aus Punkt 557 und öffnet weiter beim Tipp auf die Kachel.

Stellen: `app/src/lib/grillbild.ts`, `app/src/components/GrillVisual.tsx`, `app/src/components/entity/koerper.tsx`, `app/src/components/entity/stil.ts`, `hub/homepilot/integrations/pitboss.py`, `hub/homepilot/integrations/demo.py`, `scripts/probe.mjs`

### 560. Der Grill meldet auch, wenn er ausgeht ✓ erledigt

Aus dem Haus: «Es soll auch eine Push geben, wenn er sich ausschaltet.»

Ein Pelletgrill geht auch von selbst aus - Pellets leer, Flamme weg,
die Zeitschaltung am Gerät -, und wer drinnen sitzt, merkt es erst am
kalten Fleisch. Deshalb dieselbe Kategorie wie «auf Temperatur» und
«Fühler ist so weit»: Es ist die dritte Nachricht desselben Abends.

**Nur die Flanke.** Gemerkt wird «er lief»; gemeldet wird, wenn aus
«lief» ein «aus» wird. Ein Hub, der zwischen zwei Grillabenden mit
kaltem Grill startet, hat nichts zu sagen - «ist aus» wäre dann kein
Hinweis, sondern Lärm. Und nur ein gemeldetes «off» zählt: Ein
unerreichbarer Grill behält seinen letzten Zustand, bis er wieder
antwortet, und löst nichts aus.

**Die letzte Temperatur steht mit im Satz.** «aus - zuletzt 110°C»
heisst abgestellt; «aus - zuletzt 60°C» heisst, das Feuer war schon
länger weg. Das Ausgehen darf nicht daran scheitern, dass eine Platine
ohne Feuer keinen Sollwert mehr meldet - die Prüfung «ist das ein
Grill?» kommt für das Ausgehen darum erst nach der Meldung.

Stellen: `hub/homepilot/core/grillmeldung.py`, `hub/homepilot/core/watchdog.py`, `hub/tests/test_grillmeldung.py`

### 561. Der Timer im Grillblatt - gestellt und abgelesen, wo man hinsieht ✓ erledigt

Aus dem Haus, mit dem Bild des Blatts: «Wenn man hier den Timer
stellt, soll man ihn direkt hier erstellen können inkl. wie lange der
Timer noch geht, und nicht auf die Küchen-Timer.»

**Derselbe Timer, ein anderer Ort.** Es bleibt der Küchen-Timer des
Hubs (`core/timers.py`): Er klingelt als Push und über die Boxen, liegt
als Karte auf dem Sperrbildschirm und überlebt einen Neustart. Nur
gestellt und abgelesen wird er im Grillblatt - mit festen Stufen (5 bis
90 Minuten, fettige Finger, keine Tastatur) und der Restzeit an der
Stelle des Knopfs, solange er läuft. Ein zweiter Timer wird nicht
angeboten, solange einer läuft: Beim Grillen läuft einer nach dem
andern.

**Erkannt am Text.** Der Hub führt Timer ohne Herkunft, und die einzige
Spur, die Speichern und Neustart übersteht, ist der Text. Er heisst
«Smoker – nachsehen» - zugleich das, was die Push beim Klingeln sagt,
also ein Satz, der auch ohne das Blatt verständlich ist. Der Timer des
Räucherschranks ist damit nicht der des Smokers.

**Der Griff auf der Live-Karte führt jetzt ins Blatt**, nicht mehr in
die Küche - dort wird der Timer gestellt.

Gemessen: Die Probe stellt im Blatt 15 Minuten, liest «NOCH 14:59»,
fragt den Hub nach dem Timer und bricht ihn wieder ab.

Stellen: `app/src/lib/grilltimer.ts`, `app/src/screens/dashboard/Grillvollbild.tsx`, `app/src/screens/DashboardScreen.tsx`, `hub/homepilot/core/livekarten.py`, `scripts/probe.mjs`

### 562. Die Flamme neben «Smoker läuft» ✓ erledigt

Aus dem Haus, mit dem Bild der Startseite: «Hier soll dasselbe
Flammen-Icon angezeigt werden, wie es auch in der Live-Aktivität
anzeigt.» Neben «Smoker läuft» stand ein grauer Punkt - und darunter
noch einmal «läuft».

**Der Punkt kam aus einer Namensliste.** `applianceIcon` kannte Tumbler,
Waschmaschine und Geschirrspüler am Namen; alles andere wurde zum
Punkt. Jetzt bekommt das Gerät die Flamme, das ein Temperaturziel hat -
dieselbe Regel wie auf der Kachel, im Wächter und auf der Live-Karte,
und dasselbe Symbol wie dort (`flame`). Der Räucherschrank ist damit
gleich mit dabei, ohne dass sein Name irgendwo stehen müsste.

**Und die Zeile darunter sagt etwas.** Ein Grill hat keine Restzeit und
kein Programm, also fiel `workingAppliances` auf «läuft» zurück -
zweimal dasselbe Wort untereinander. Jetzt steht dort, was auch neben
dem Bild auf der Kachel steht (Punkt 559): «115 °C · Ziel 121 °C».

Stellen: `app/src/lib/haushalt.ts`, `app/src/components/RunningAppliances.tsx`

### 563. Ein Tipp auf «Smoker läuft» öffnet das Grillblatt ✓ erledigt

Aus dem Haus: «Wenn man hier auf Smoker läuft klickt, soll sich das
Popup vom jeweiligen Smoker öffnen.»

Die Zeile neben der Begrüssung war bisher bewusst nichts zum Tippen -
«eine laufende Waschmaschine ist eine Randnotiz, kein Alarm». Für die
Waschmaschine bleibt das so; es gibt dort auch nichts zu öffnen. Läuft
aber ein Grill, ist die Zeile der vierte Weg zum Blatt (nach Kachel,
Live-Karte und Push), und zwar der kürzeste: Man ist auf der
Startseite, sieht «Smoker läuft · 115 °C · Ziel 121 °C» und will die
Fühler sehen. Laufen zwei Grills zugleich, gewinnt der vordere.

Stellen: `app/src/lib/haushalt.ts`, `app/src/components/RunningAppliances.tsx`, `app/src/screens/DashboardScreen.tsx`

### 564. Das Foto des Smokers auf seiner Kachel ✓ erledigt

Aus dem Haus, mit dem Foto des Pit Boss PB1150PS2 daneben: «Hier soll
dieses Foto vom Grill angezeigt werden.»

Punkt 559 hatte gezeichnet statt fotografiert. Das Foto kam dann aus
dem Haus, und es ist das bessere Bild: Man erkennt den eigenen Grill,
nicht eine Bauart. Es liegt freigestellt unter `assets/grills/` (das
Weiss vom Rand her weggenommen, damit es auf der grauen Kachel nicht
als Kasten steht) und wird mit der App ausgeliefert - kein Umweg über
den Hub, kein Hochladen.

**Foto, wo es eines gibt; sonst die Zeichnung.** `grillFoto(model)`
kennt die Modelle mit Foto; die Zeichnung bleibt für alle andern -
der Räucherschrank bekommt seines, sobald eines da ist. Das Foto kann
nicht glühen; dass der Grill läuft, sagt die Pille daneben.

Stellen: `app/assets/grills/pb1150ps2.png`, `app/src/lib/grillbild.ts`, `app/src/components/GrillVisual.tsx`, `app/src/components/entity/koerper.tsx`, `scripts/probe.mjs`

### 565. Die Zieltemperatur im Grillblatt - sichtbar, von Raste zu Raste ✓ erledigt

Aus dem Haus, mit dem Bild des Blatts: «Man soll hier auch die
Zieltemperatur angeben können.»

**Der Griff war da, nur fand ihn niemand.** Seit Punkt 557 öffnete ein
Tipp auf die grosse Zahl feste Stufen - unsichtbar, und die Stufen
waren die groben des Ablauf-Editors (80, 110, 120 …). Jetzt steht unter
«HÄLT 121°» eine Zeile mit − und + und der Zahl dazwischen; die Zahl
öffnet alle Rasten.

**Rasten statt Grad.** Ein Pit Boss denkt in Fahrenheit und rundet jeden
Wunsch auf seine Raste (225, 250, 275 °F …), in Celsius also 107, 121,
135 … Wer «120» wählte, sah am Gerät «121» und suchte den Fehler; wer
um fünf Grad schritt, landete zwischen zwei Rasten und wurde
stillschweigend zurückgerundet. − und + springen darum zur nächsten
Raste, und die Liste zeigt genau die Rasten - in beiden Einheiten, die
unterste ist die Räucherstufe.

**Der Wunsch steht sofort da.** Zwischen Tipp und nächster Meldung des
Grills liegen bis zu dreissig Sekunden; so lange zeigt die Zeile den
gewünschten Wert, bis der Grill ihn bestätigt. Ein Knopf, der so lange
nichts zeigt, wird dreimal gedrückt.

Der Demo-Grill nimmt den Sollwert jetzt an - vorher liess sich das im
Browser nicht messen. Die Probe tippt «+», liest «ZIEL 121°» und fragt
den Hub.

Stellen: `app/src/lib/grillziel.ts`, `app/src/screens/dashboard/Grillvollbild.tsx`, `hub/homepilot/integrations/demo.py`, `scripts/probe.mjs`

### 566. Die Ringe der Fühler und das Diagramm des Grillabends ✓ erledigt

Aus dem Haus, mit dem Bild der Hersteller-App: «Man soll hier auch die
Zieltemperatur sehen von den Fühlern und visuell im Kreis dargestellt.
Genau so wie hier. Ausserdem soll man auch bei den Fühlern und bei der
Grilltemperatur eine Statistik sehen mit Diagramm.»

**Der Ring wächst aufs Ziel zu.** Unter dem Wert steht das Ziel («90°»,
darunter «95°»), und der Ring um den Kreis ist zu 90/95 gefüllt - in
der Farbe des Fühlers, von unten weg im Uhrzeigersinn, wie am Gerät.
Ist das Fleisch so weit, ist der Ring voll; über dem Ziel bleibt er
voll, ein Ring über 100 % wüchse in den zweiten Umlauf. Ohne Ziel ist
er voll - es gibt nichts, wozu er wachsen könnte, und ein leerer Ring
sähe aus wie ein leerer Platz. Ein leerer Platz hat nur die graue Spur.

**Ein Diagramm, nicht fünf.** «VERLAUF ›» am Fuss des Blatts - die
«Cooking Analytics» der Hersteller-App - klappt den Grillabend auf:
Garraum, Sollwert (gestrichelt) und je Fühler seine Kurve in seiner
Farbe, alle in demselben Massstab. Genau dieser Abstand ist die
Auskunft: wie das Fleisch dem Garraum folgt. Die Zeiträume sind die
eines Grillabends - 3, 6, 12, 24 Stunden -, nicht die eines Sensors.

**Die Daten kommen aus dem Zustandsverlauf des Hubs** (Supabase, wie
beim Sensor-Verlauf): Jede Zeile trägt den ganzen Zustand des Grills zu
ihrer Zeit. Ein ausgesteckter Fühler reisst seine Kurve nicht auf null,
sondern lässt eine Lücke. Ohne Datenbank steht der Satz da, den auch
der Sensor-Verlauf sagt - und genau den misst die Probe am Demo-Hub.

Stellen: `app/src/lib/grillziel.ts`, `app/src/lib/grillverlauf.ts`, `app/src/components/Grillverlauf.tsx`, `app/src/screens/dashboard/Grillvollbild.tsx`, `scripts/probe.mjs`

### 567. Nach dem Umstellen des Sollwerts stand 0 °C im Blatt ✓ erledigt

Aus dem Haus, mit Bild: «Wenn ich die Zieltemperatur umstelle, macht es
das» - 0 °C gross, «HÄLT 0°», alle vier Fühler leer, während der Grill
bei 121 lief.

**Das Bruchstück nach dem Befehl.** Nach `set_temperature` liest der Hub
den Zustand sofort nach, damit man sieht, dass es angekommen ist - und
das Gerät antwortet direkt nach einem Befehl gern mit einem Bruchstück:
der neue Sollwert, die Temperaturen als None. `grill_state` machte
daraus einen vollständigen Zustand mit lauter Lücken, und die Lücken
überschrieben im Hub die guten Werte von der letzten Abfrage. Dasselbe
konnte jede Cloud-Meldung tun.

**Jetzt legt der Hub Bruchstücke auf den letzten vollen Stand.** Was
die Meldung nicht kennt oder als None schickt, bleibt, wie es war. Nur
die regelmässige Abfrage ersetzt den Zustand ganz - sie ist
vollständig, und nur bei ihr darf ein ausgesteckter Fühler auch
verschwinden.

**Und die App rundet null nicht mehr zu 0.** `Math.round(null)` ist 0 -
so wurde aus einer Lücke ein kalter Grill. Nur Zahlen sind Messwerte;
alles andere zeigt «- - -».

Stellen: `hub/homepilot/integrations/pitboss.py`, `hub/tests/test_pitboss.py`, `app/src/screens/dashboard/Grillvollbild.tsx`

### 568. Den Timer selber stellen, keine Vorauswahl ✓ erledigt

Aus dem Haus, mit Bild der Chip-Reihe: «Ich will den Timer selber
stellen und nicht eine Vorauswahl angeben.»

Punkt 561 hatte feste Stufen gewählt - mit derselben Begründung wie bei
den Garstufen: fettige Finger, keine Tastatur. Beim Timer stimmt sie
nicht: Ein Rezept sagt «75 Minuten», und 75 stand in keiner Reihe. Also
ein Feld, und es nimmt, was man tippt - «45», «1:30», «1h30», «1.5h» -,
darunter steht, was daraus wird («1 h 15 min»), und «Starten» erst,
wenn daraus ein Timer werden kann. − und + daneben bleiben für den
schnellen Griff, in Fünfern. Die Obergrenze ist die des Küchen-Timers
selbst (drei Stunden, `core/timers.py`).

Die Probe tippt «1:15», liest «1 h 15 min» und «NOCH 74:59».

Stellen: `app/src/lib/grilltimer.ts`, `app/src/screens/dashboard/Grillvollbild.tsx`, `scripts/probe.mjs`

### 569. Die Ringe waren da - nur ausserhalb des Bildes ✓ erledigt

Aus dem Haus, mit Bild: «Es werden keine Ringe angezeigt.» Die vier
Kreise trugen nur die graue Spur, kein farbiger Bogen.

**Gedreht um die Ecke statt um die Mitte.** Der Bogen sollte unten
beginnen, und dafür war der Kreis um 90° gedreht - mit `rotation` und
einem `origin` in der Mitte. Im Web kam die Drehung ohne den Ursprung
an (`transform="rotate(90)"`, sonst nichts): gedreht um die linke obere
Ecke, und der ganze Ring lag ausserhalb des Bildes. Sichtbar wurde das
nicht in der Probe - sie fragte, ob die Kreise dastehen, nicht ob der
Bogen zu sehen ist - sondern im Browser, an den Attributen der
`<circle>`-Elemente: Spur ohne Drehung, Bogen mit `rotate(90)` ohne
Mittelpunkt.

**Der Anfang unten über den Versatz des Strichs.** Ein SVG-Kreis
beginnt rechts und läuft im Uhrzeigersinn; ein Viertel weiter ist
unten. `strokeDashoffset` um ein Viertel des Umfangs setzt den Anfang
dorthin - ohne Drehung, ohne Ursprung, und damit ohne die Stelle, an
der Web und Gerät verschieden lesen. Die Rechnung steht bei
`ringStrich` und ist getestet.

Stellen: `app/src/lib/grillziel.ts`, `app/src/screens/dashboard/Grillvollbild.tsx`

### 570. Die Ringe auch auf der Live-Karte - und der Name daneben ✓ erledigt

Aus dem Haus, mit Bild der neuen Karte: «Auch hier werden keine Ringe
angezeigt.» Dazu stand der Name in der Mitte als «S…», und vom Griff
«Timer stellen» war nur das Symbol übrig.

**Der Ring wächst aufs Ziel zu.** Der Hub schickt je Fühler seinen
Anteil mit (`anteil`, aus den Fühlerzielen der Ablage - dieselbe
Rechnung wie im Grillblatt), und das Widget zeichnet ihn als Bogen in
der Farbe des Fühlers über der grauen Spur, von unten weg im
Uhrzeigersinn. Ohne Ziel fehlt das Feld, und der Ring ist voll. Der
Schlüssel der Ablage wohnt darum jetzt in `core/grillmeldung.py`, wo
Wächter und Karte ihn beide finden.

**«S…» kam vom Balken.** Der Fortschrittsbalken misst sich mit einem
GeometryReader, und der ist gierig: Er nahm der linken Spalte die
ganze Breite, und Name und Griff in der Mitte bekamen nichts. Die
linke Spalte ist jetzt so breit wie die Zahl braucht und keinen Punkt
mehr.

Ein TestFlight-Build gehört dazu - das Widget ist nativ.

Stellen: `hub/homepilot/core/grillmeldung.py`, `hub/homepilot/core/livekarten.py`, `hub/homepilot/core/watchdog.py`, `app/targets/widget/index.swift`, `app/modules/live-aktivitaet/ios/HausAktivitaetAttributes.swift`

### 571. Ein Grill ohne Strom ist aus, nicht «nicht erreichbar» ✓ erledigt

Aus dem Haus: «Wenn ein Smoker ausgeschaltet ist, soll es anzeigen,
dass er ausgeschaltet ist, und nicht ‹nicht erreichbar›.»

Ein Pit Boss ohne Strom antwortet nicht - und zwischen zwei
Grillabenden ist das der Normalfall, kein Ausfall. Bisher stand der
Räucherschrank darum wochenlang mit «nicht erreichbar» und einem
Verbindungsfehler auf der Kachel und in der Liste der Ausfälle. Jetzt
heisst er «Aus», gilt als erreichbar (er steht ja da), trägt keine
Störung und keine Temperaturen von vorhin.

**Die Ausnahme ist der Grill, der mitten im Lauf verstummt.** Der Strom
fiel, das WLAN riss ab, jemand zog den Stecker mit Fleisch darauf - das
ist die Störung, die man wissen will, samt Grund an der Kachel und im
Log als Warnung. Sie gilt zehn Minuten; wer den Grill nach dem Essen
vom Strom nimmt, hat danach wieder einen ausgeschalteten Grill und
keinen Ausfall. Ob er lief, weiss der Hub aus der letzten Antwort.

Stellen: `hub/homepilot/integrations/pitboss.py`, `hub/tests/test_pitboss.py`

### 572. Auch der kalte Grill ist ein Grill ✓ erledigt

Aus dem Haus, mit Bild: Der Räucherschrank stand als «Unbekannt» ohne
Bild da, während der Smoker daneben Foto, Temperatur und Fühler hatte.

Die Kachel erkannte den Grill am Temperaturziel - «das eine
Waschmaschine nicht hat». Ein kalter Grill hat aber auch keines: Der
Räucherschrank hatte seit dem Hub-Start nie geantwortet, sein Zustand
war «unknown» und sonst nichts, und die Kachel fiel auf die
Spülmaschinen-Form zurück. Jetzt sagt der Hub ausdrücklich `grill:
true`, von der ersten Sekunde an, und die App hört auf beides: das
Kennzeichen oder das Ziel.

Stellen: `hub/homepilot/integrations/pitboss.py`, `app/src/lib/grillziel.ts`

### 573. Im Verlauf die einzelnen Sensoren an- und abwählen ✓ erledigt

Aus dem Haus: «Man soll im Verlauf die einzelnen Sensoren an-/abwählen
können.»

Die Legende ist der Schalter: Ein Tipp auf «P2» nimmt die Kurve weg,
der nächste bringt sie zurück; abgewählt steht der Eintrag blass und
durchgestrichen da, damit man sieht, dass er da wäre. Der Massstab
folgt dem Sichtbaren - wer den Garraum wegnimmt, will die Fühler gross
sehen, nicht in der unteren Hälfte eines leeren Bilds. Gemerkt wird,
was **aus** ist: So bleibt ein Fühler, der eben eingesteckt wurde, von
selbst sichtbar.

Stellen: `app/src/lib/grillverlauf.ts`, `app/src/components/Grillverlauf.tsx`

### 574. Die Kurve fiel auf 0 °C - Lücken sind keine Nullen ✓ erledigt

Aus dem Haus, mit dem Bild des Verlaufs: Der Garraum stand als Kurve
mit senkrechten Strichen bis zum Boden da, das Ziel ebenso, und der
Massstab reichte darum von 0 bis 130.

Die Bruchstücke nach einem Befehl (Punkt 567) hatten `temperature:
null` in den Verlauf geschrieben, und `Number(null)` ist 0 - aus jeder
Lücke wurde eine Messung von 0 °C. Jetzt sind `null`, leer und 0 keine
Messwerte: Ein Pit Boss meldet für einen steckenden Fühler oder einen
laufenden Garraum nie 0, in keiner Einheit - wo eine steht, hat die
Platine geschwiegen. Die Kurve überspringt die Stelle, und der Massstab
bleibt bei dem, was gemessen wurde.

Stellen: `app/src/lib/grillverlauf.ts`

### 575. Ein Erschütterungsmelder ist für Zigbee ein Taster ✓ erledigt

*lohnt sich · Aufwand: klein · App*

Aus dem Haus: «Wie soll ich mit dem Erschütterungssensor von Aqara
einen Ablauf machen? Was muss ich bei "wenn ... passiert" angeben?» -
und dann: «Gerät wechselt steht nicht zur Auswahl.»

Beides stimmte. Der Aqara DJT11LM meldet **kein** `vibration: true`,
sondern ein Ereignis-Wort in `action` (`vibration`, `tilt`, `drop`).
Damit fällt er im Hub in den Zweig `if "action" in merkmale` und wird
ein **Taster** - was technisch richtig ist: Ein Taster hat keinen
Zustand, den man ablesen könnte, sondern meldet ein Ereignis. Die
Auslöser-Kachel heisst deshalb «Taster gedrückt» statt «Gerät
wechselt», und das ist dieselbe Kachel.

Nur stand darunter der Wortschatz der **Wandtaster** - einmal drücken,
obere Wippe, heller halten. Die drei Wörter, die dieses Gerät wirklich
sendet, fehlten. Ein Ablauf «wenn jemand am Briefkasten rüttelt» liess
sich also nicht bauen, obwohl der Sensor angelernt war und die Kachel
im Zimmer stand. Jetzt stehen sie in der Liste, auf Deutsch:
«erschüttert», «gekippt», «fallen gelassen».

Dazu fiel auf, dass **«unknown» als erster Chip zur Wahl stand** - der
Platzhalter, den der Hub setzt, bis ein Gerät sich zum ersten Mal
meldet (Punkt 546). Die Liste holt den zuletzt gemeldeten Wert nach
vorn, wenn sie ihn nicht kennt; das ist für einen Taster mit eigenem
Wortschatz richtig, für den Platzhalter nicht. Ein Auslöser auf
«unknown» feuert nie, und das einzige englische Wort in der Reihe war
es obendrein.

Diese Seite trug erst die 549 - dieselbe Nummer hatte am gleichen
Abend eine andere Sitzung vergeben («Wetter und Musik gehören nicht
unter die Geräteliste»). Gewandert ist die mit den wenigeren Ankern,
und das war diese: Im Code stand die Zahl nirgends.

Stellen: `app/src/screens/automations/entwurf.ts`, `app/src/screens/automations/entwurf.test.ts`

### 576. Der ganz offene Store war im Bild nur zu drei Vierteln offen ✓ erledigt

Aus dem Haus, mit Bildern der Storenseite: «Bei den Storen, die
komplett offen sind, sind auf den Bildern nur 3/4 offen.» Oben im
Fenster stand ein grauer Streifen, obwohl der Store ganz oben war.

Das Storenbild zeichnet den Store als Vorhang in Fensterhöhe, der beim
Öffnen um genau diese Höhe nach oben aus dem Bild fährt. Der Vorhang
bestand aber aus «einer Latte mehr als nötig» plus der Schiene - er war
höher als das Fenster, und der Überstand hing unten heraus. Solange der
Store unten war, lag der Überstand ausserhalb des Bilds; fuhr er hoch,
blieb genau dieser Überstand als Streifen im oberen Viertel stehen.

Jetzt passen nur ganze Latten ins Fenster (`lattenZahl`), der Vorhang
schneidet ab, was darüber hinausgeht, und die Schiene sitzt an seinem
unteren Rand statt unter der letzten Latte.

Stellen: `app/src/lib/storenkachel.ts`, `app/src/components/CoverVisual.tsx`

### 577. Keine Wetter- und Musikkarte auf Licht, Storen und Kameras ✓ erledigt

Aus dem Haus: «Auf der Seite Storen, Licht, Kameras soll die
Wetterkachel und die Medienkachel nicht vorhanden sein.» Im Bild der
Storenseite stand unter den Storenkacheln die Wetterkarte mit 17° und
«Meist klar · Zell LU».

Die Spalte war schon vom Zimmer, von der Raumliste und von der
Geräteliste weg (Punkte 549 und davor), aus immer demselben Grund: Man
steht dort nicht, um das Wetter zu lesen oder Musik zu wählen. Für die
Geräteseiten gilt dasselbe - man will die Storen fahren -, und damit
bleibt die Spalte nur noch auf der Startseite, der einen Seite, auf
der man stehen bleibt. Die Probe misst es an der Storenseite.

Stellen: `app/src/lib/seitenspalte.ts`, `app/src/components/SidePanel.tsx`, `app/src/screens/DashboardScreen.tsx`, `scripts/probe.mjs`

### 578. Das Männchen stand noch eine Stunde nach der Bewegung ✓ erledigt

Aus dem Haus, mit Bild der Raumkachel «Linas Zimmer»: «Hier wird
angezeigt, dass eine Bewegung im Zimmer ist. Diese Bewegung war aber
vor fast einer Stunde.»

**Eine Erkennung ohne Ende.** Die Kamera meldet «Person erkannt» über
den Ereignisstrom von Protect, und der Hub setzt `detected_person` auf
«on» - zurück auf «off» erst mit der Ende-Meldung desselben
Ereignisses. Geht die verloren (Neustart, abgelaufene Sitzung, ein
Rahmen, den der Hub nicht lesen kann), blieb das Feld für immer auf
«on»: Jede Abfrage schrieb es aus Rücksicht auf «läuft noch» wieder
hinein, und das Männchen stand den ganzen Abend. Jetzt verjährt eine
Erkennung nach fünf Minuten ohne Ende - eine Person, die Protect so
lange am Stück sieht, ist ein Bewohner, keine Erkennung -, und die
nächste Abfrage räumt sie ab.

**Und die App glaubt der Zeit.** Die Kamera trägt die Zeit ihrer
letzten Bewegung (`last_motion`). Ein «on», dessen letzte Bewegung mehr
als drei Minuten zurückliegt, ist kein Zeichen wert - auch dann nicht,
wenn der Hub es einmal doch nicht aufräumt.

Stellen: `hub/homepilot/integrations/unifi_protect.py`, `hub/tests/test_kameraerkennung.py`, `app/src/lib/bewegung.ts`

# Teil XIII: Runde 579 (579–633)

Fünfundfünfzig Vorschläge auf Zuruf, fünf je Bereich, aus dem Code gelesen
und gegen alle früheren Punkte geprüft. Umgesetzt wurden davon zweiundfünfzig
in einer Sitzung, in zehn parallel arbeitenden Arbeitskopien, die am Ende
zusammengeführt wurden. Was hier steht, ist je Punkt der ursprüngliche
Befund und darunter, was gebaut wurde.

### 579. Ein hinausgeworfenes Gerät hält sich für «ohne Netz» ✓ erledigt

*Befund:* Der Hub
schliesst den WebSocket bei ungültigem Token mit Code 4401
(`api/server.py:347`), die App liest den Code nie (`useHub.ts:297`,
`onclose` ohne Ereignis) und verbindet in Endlosschleife neu. Kopfzeile
und Balken sagen «Keine Verbindung - gezeigt wird der letzte bekannte
Stand», obwohl der Hub erreichbar ist; der einzige Weg zurück ist Konto
→ Abmelden. Genau das passiert, wenn jemand unter «Meine Geräte»
(Punkt 244) das vergessene iPad beendet oder das Passwort wechselt.
Vorschlag: `onclose` liest `event.code`; bei 4401 ein vierter Zustand
`abgemeldet` ohne Wiederverbinden, der Balken sagt «Dieses Gerät wurde
abgemeldet» mit dem Knopf «Neu anmelden»; ein 401 des HTTP-Clients löst
denselben Zustand aus. Nähe: 244 ist die Hub-Seite des Beendens, 439 setzt
einen echten Ausfall voraus. Stellen: `app/src/hooks/useHub.ts`,
`app/src/lib/verbindungsstand.ts`, `app/src/api/client.ts`. Aufwand:
klein · App.

`onclose` liest jetzt den Code; 4401 führt in den Zustand `signed_out`
ohne Wiederverbinden (auch nicht beim Aufwachen), der Balken sagt «Dieses
Gerät wurde abgemeldet» mit dem Knopf «Neu anmelden» (vergisst das tote
Token und springt auf die Konto-Seite, deren Verbindungsfelder sich ohne
Benutzer von selbst öffnen); ein 401 des HTTP-Clients löst denselben
Zustand aus. Die Entscheidung ist rein (`nachSchliessen`), damit 624 und
591 denselben Weg nehmen. Hub-seitig wird der Socket erst angenommen und
dann geschlossen - ein `close()` vor `accept()` beantwortet der Server als
HTTP 403, der Browser sieht 1006 statt 4401; der Code kam nie an.

Stellen: `app/src/hooks/useHub.ts`, `app/src/lib/verbindungsstand.ts`, `app/src/screens/DashboardScreen.tsx`, `app/src/screens/dashboard/stile.ts`, `hub/homepilot/api/server.py`

### 580. Nach «Das Gerät antwortet nicht» behauptet die Kachel weiter den Wunschzustand ✓ erledigt

*Befund:* Beim Tippen setzt `send()` sofort `expectedState`
(`useHub.ts:377`); läuft das Zeitlimit ab oder meldet der Hub `ok:false`,
wird nur `pending` gelöscht - der optimistische Zustand bleibt stehen,
bis zufällig ein `state_changed` kommt, und der Hub schickt bei einem
gescheiterten Befehl keinen Zustand nach (`server.py:436`). Eine
Homematic-Lampe mit Funk-Timeout steht damit als «an» am Wandpanel,
obwohl sie aus ist; die Meldung nennt dazu kein Gerät. Vorschlag: den
Zustand von vorher je pendentem Befehl mitführen, bei Absage
zurückschreiben und die Kachel bis zum nächsten echten Zustand als
«unbestätigt» kennzeichnen (Fragezeichen statt Punkt, wie «Stand HH:MM»
aus 271); der Toast nennt das Gerät. Nähe: 68 ist die Phase davor, 438
die Verbindungsphase. Stellen: `app/src/hooks/useHub.ts`,
`app/src/lib/kachelstand.ts`, `app/src/components/EntityCard.tsx`.
Aufwand: klein · App.

`useHub` hält je pendentem Befehl den zuletzt gemeldeten Zustand fest
(den ersten, nicht den jüngsten - beim Reglerziehen ist der zweite
«vorher» schon der Wunsch des ersten Tippens), schreibt ihn bei Absage
zurück und setzt die Marke `unbestaetigt` auf die Entität - nur in der
App; der nächste echte Zustand ersetzt das Objekt und nimmt sie mit. Die
Kachel zeigt den Wert blass mit «An · unbestätigt» (die Kachel hat keinen
Statuspunkt, an den ein Fragezeichen käme), die Einblendung nennt das
Gerät («Licht Küche antwortet nicht»). Nebenbei: Ein zweiter Tipp räumt
das Zeitlimit des ersten.

Stellen: `app/src/hooks/useHub.ts`, `app/src/lib/kachelstand.ts`, `app/src/api/types.ts`, `app/src/components/EntityCard.tsx`

### 581. Eine Absage hinter einem offenen Blatt sieht niemand - auch nicht an der Haustür ✓ erledigt

*Befund:* Fehler- und Bestätigungs-Toasts liegen im Wurzel-View
(`DashboardScreen.tsx:4615`); native Modals decken sie zu. Deshalb
bekommt die Fernbedienung als Einzige `fehler={error}` (`:2181`, der
Kommentar sagt es). Alle übrigen Vollbilder nicht: `Klingelvollbild.tsx`
schickt «aufschliessen» über `onCommand` und hat kein einziges
Fehler-Element - ein abgelehnter Türöffner bei laufender Klingel ist
unsichtbar; Grillvollbild, Musikblatt, Kameravollbild ebenso. Vorschlag:
ein `MeldungsProvider` im `HubContext` mit `useMeldung()` und einem
`<Meldungsband/>`, das im obersten offenen Blatt gerendert wird, sonst
im Wurzel-View; Klingel und Grill zuerst, weil man dort vor dem Gerät
steht. Nähe: 287 betrifft den Text, nicht den Ort. Stellen:
`app/src/components/Toast.tsx`, `app/src/hooks/HubContext.tsx`,
`app/src/screens/dashboard/Klingelvollbild.tsx`. Aufwand: mittel · App.

Die drei Einblendungen (Fehler, Bestätigung, Rückgängig) liegen jetzt
einmal im Context (`MeldungsProvider` + `useMeldung()` in
`hooks/HubContext.tsx`), und ein `<Blatt>` direkt unter jedem `<Modal>`
meldet sich beim Öffnen in einem Stapel an (`lib/blattstapel.ts`, rein).
Das oberste Blatt zeichnet das `<Meldungsband/>`, sonst der Wurzel-View -
nie beides, im Web stünde die Absage sonst durch den durchscheinenden
Hintergrund doppelt da. Kein Raten aus dem Baum, sondern Anmelden in
Einhäng-Reihenfolge - die entspricht der Präsentationsreihenfolge nativer
Modals. Die Fernbedienung nimmt denselben Weg; ihre `fehler`-Props und die
Durchreiche in `EntityCard` sind weg. Ein Test prüft, *wo* die Absage
steht: genau einmal, im zuletzt geöffneten Blatt.

Stellen: `app/src/hooks/HubContext.tsx`, `app/src/components/Blatt.tsx`, `app/src/components/Toast.tsx`, `app/src/lib/blattstapel.ts`, `app/src/components/TvRemote.tsx`, `app/src/screens/DashboardScreen.tsx`, `app/src/screens/dashboard/Klingelvollbild.tsx`, `Grillvollbild.tsx`, `Kameravollbild.tsx`, `Rueckfragen.tsx`

### 582. Die Drei-Minuten-Rückkehr am Wandpanel zählt Tipps in Blättern nicht - und beendet den Kochmodus mittendrin ✓ erledigt

*Befund:* `lastTouch` wird nur
über `onTouchStart` des Wurzel-Views gesetzt (`DashboardScreen.tsx:4005`);
Tipps in nativen Modals kommen dort nicht an. Der Kochmodus ist ein
Modal (`RecipeBook.tsx:969`): Am Panel springt `useTakt` nach 180 s auf
die Startseite, und das Rezept ist weg, während man darin blättert.
Dieselbe Rückkehr ruft `allesZu()` nicht, und `allesZu` kennt
Grillblatt, Fernbedienung, Musikblatt, Posteingang und Push-Blatt gar
nicht (`blaetter.ts:92-107` gegen `DashboardScreen.tsx:552-612`) - sie
bleiben über der Startseite liegen. Vorschlag: `beruehrt()` im
HubContext, ein Hook in jedem Modal; ein Flag «hält wach» (Kochmodus,
laufende Klingel, Grillblatt) setzt die Rückkehr aus; die fünf
fehlenden Blätter ziehen nach `blaetter.ts`, damit `blaetter.test.tsx`
sie zählt. Nähe: 130 ist nur Keep-awake, 280/434 die Wiederaufnahme.
Stellen: `app/src/screens/DashboardScreen.tsx`,
`app/src/screens/dashboard/blaetter.ts`, `app/src/screens/RecipeBook.tsx`.
Aufwand: mittel · App.

Jedes `<Blatt>` meldet seine Berührungen als `beruehrt()` an die
Startseite (derselbe Setzer wie der `onTouchStart` des Wurzel-Views).
Kochmodus, laufende Klingel und Grillblatt tragen `haeltWach`; solange
eines offen ist, bleibt die Rückkehr aus - die Regel steht rein in
`lib/rueckkehr.ts` (`darfZurueck`). Feuert sie, ruft sie `allesZu()`. Die
fünf fehlenden Blätter (Fernbedienung, Grillblatt, Musikblatt,
Posteingang, Push-Blatt) sind nach `blaetter.ts` gezogen;
`blaetter.test.tsx` zählt sie mit (19 statt 14). Erinnerungs-, Wechsel-,
Sorgen-, Verlaufs- und Bildwahl-Blätter sind noch nicht angemeldet.

Stellen: `app/src/screens/DashboardScreen.tsx`, `app/src/screens/dashboard/blaetter.ts`, `app/src/lib/rueckkehr.ts`, `app/src/components/Posteingang.tsx`, `app/src/components/PushBlatt.tsx`, `app/src/screens/RecipeBook.tsx`

### 583. Vom Zimmer ins Nachbarzimmer führt nur der Umweg über die Raumliste ✓ erledigt

*Befund:* Im offenen Zimmer heisst Wischen von der Kante «zurück»
(`DashboardScreen.tsx:2047`), das Bereichswischen ist dort ausdrücklich
aus (`:2055`); ein waagrechtes Wischen mitten auf der Seite ist im
Zimmer unbelegt, `RoomTabs` gibt es nur im Anpassen-Modus. Wer abends
Wohnzimmer → Küche → Flur abklappert, geht dreimal zurück zur Liste,
obwohl die Räume eine Reihenfolge haben. Vorschlag: `useBereichWischen`
im Zimmer mit der Raumliste als Nachbarschaft (`nachbarBereich` aus
`lib/bereiche.ts` verallgemeinern); Wischdimmer und Storen-Leiste
behalten Vorrang wie in 522; im Raumkopf kleine «‹ ›»-Pfeile mit dem
Namen des Nachbarn als sichtbarer Weg. Nähe: 522 nennt das Zimmer als
Ausnahme, 507 ordnet die Räume-Seite. Stellen: `app/src/lib/bereiche.ts`,
`app/src/hooks/useBereichWischen.ts`, `app/src/screens/DashboardScreen.tsx`.
Aufwand: klein · App.

`nachbarBereich` ist zu `nachbar<T>(liste, aktiv, richtung)`
verallgemeinert (rein, getestet). `useBereichWischen` läuft im Zimmer ein
zweites Mal - Raumliste ohne «Alle» als Nachbarschaft, auch mit
Seitenleiste, denn die Zimmer stehen dort nicht. Die linke Kante bleibt
«zurück»: `zimmerRichtung(startX, dx, dy)` lässt eine Geste liegen, die an
der Kante begonnen hat. Der Aufsetzpunkt wird in der *Capture*-Fassung
gemerkt - die Bubble-Fassung endet bei der ersten Kachel, die den Start
für sich will. Wischdimmer und Storen-Leiste behalten ihren Vorrang, weil
sie als Kinder zuerst gefragt werden (wie bei 522). Sichtbar: «‹ Küche»
und «Flur ›» mit Namen in der Kopfzeile des Raums. Die Probe kann keine
Wischgeste mit Aufsetzpunkt simulieren; die Logik ist rein getestet.

Stellen: `app/src/lib/bereiche.ts`, `app/src/lib/bereichwischen.ts`, `app/src/hooks/useBereichWischen.ts`, `app/src/screens/DashboardScreen.tsx`, `app/src/screens/dashboard/stile.ts`

### 584. Der Morgengruss warnt vor UV, aber nicht vor Regen - die Regenjacke fehlt im Thek ✓ erledigt

*Befund:* `morgen.zeilen()` (`core/morgen.py:56`) hat
genau einen Wetter-Posten, den UV-Index. Dabei liegt in derselben
Wetter-Entität `days[0].rain`, `hours[].rain` und `rain.hours`
(`integrations/weather.py:218`, `core/regen.py:70`). Die Regen-Vorwarnung
schaut nur zwei Stunden voraus und ist für die Wäsche gedacht, nicht für
den Schulweg um 7:20 und den Heimweg um 15:40. Vorschlag: reine Funktion
`schulweg_hinweis(hours, jetzt)` in `core/regen.py` - trocken jetzt, Regen
zwischen 11 und 17 Uhr → «Regen ab etwa 13 Uhr - Regenjacke mitgeben»;
nach derselben Regel wie UV nur, wenn etwas zu tun ist, als letzte Zeile
im Morgengruss und als Chip auf der Wetterkarte. Stellen:
`hub/homepilot/core/regen.py`, `hub/homepilot/core/morgen.py`,
`hub/homepilot/core/watchdog.py`, `app/src/components/SidePanel.tsx`.
Aufwand: klein · Hub (+ App für den Chip).

`regen.schulweg_hinweis(hours, jetzt)` rechnet über den Stundenzeilen der
Wetter-Entität: trocken jetzt, Regen zwischen 7 und 17 Uhr → «Regen ab
etwa 13 Uhr - Regenjacke mitgeben»; regnet es schon oder ist der Schultag
vorbei, nichts. Die Stundenzeilen tragen dafür neu die Menge `mm` neben
der Wahrscheinlichkeit (alte Zustände fallen auf ≥ 60 % zurück). Im
Morgengruss die letzte Zeile, nach derselben Regel wie UV; die Wetterkarte
zeigt dieselbe Zeile. Der Wächter rechnet sie zur Meldestunde frisch.

Stellen: `hub/homepilot/core/regen.py`, `hub/homepilot/core/morgen.py`, `hub/homepilot/core/watchdog.py`, `hub/homepilot/integrations/weather.py`, `app/src/components/SidePanel.tsx`

### 585. Bei Schnee rechnet der Losfahr-Wecker wie im Juli - und der Morgen sagt nicht, dass man kratzen muss ✓ erledigt

*Befund:* `losfahren.fahrminuten()`
(`core/losfahren.py:118`) kennt nur Kilometer und zwei Tempi; `weather.py`
übersetzt Schnee-Codes zwar in Text, holt aber weder `snowfall_sum` noch
`snowfall` stündlich, und der Morgengruss hat keine Winterzeile. In Zell
heisst «5 cm über Nacht»: Auto freikratzen, Kinder mit Stiefeln, zehn
Minuten früher los - der Hub weiss es um 6 Uhr und sagt es nicht.
Vorschlag: `snowfall_sum`/`snowfall` mit abrufen, im Zustand
`snow_tonight_cm` und `winter_code`; `fahrminuten(km, winter=False)` mit
Faktor 1.4 und zehn festen Minuten fürs Kratzen («Fahrzeit etwa 35
Minuten (Schnee)»); Morgenzeile «Über Nacht 6 cm Schnee - Auto
freikratzen, früher los» ab 2 cm oder bei gefrierendem Regen. Nähe: 340
ist MeteoAlarm, der Frost-Hinweis gilt den Pflanzen. Stellen:
`hub/homepilot/integrations/weather.py`, `hub/homepilot/core/losfahren.py`,
`hub/homepilot/core/morgen.py`. Aufwand: klein · Hub.

Die Wetter-Integration holt `snowfall` (stündlich) und `snowfall_sum` mit;
im Zustand stehen `snow_tonight_cm` (Summe der letzten zwölf Stunden) und
`winter_code` (aktueller Code, wenn Schnee oder gefrierend).
`losfahren.fahrminuten(km, winter)` rechnet mal 1.4 plus zehn feste
Minuten fürs Kratzen, `winterlage(state)` entscheidet ab 2 cm oder
Wintercode, der Satz sagt «(Schnee)». `morgen.winter_hinweis` liefert
«Über Nacht 6 cm Schnee - Auto freikratzen, früher los» bzw. «Gefrierender
Regen - Glatteis, früher los» - vor UV und Regen, weil die Zeile den
Morgen umstellt.

Stellen: `hub/homepilot/integrations/weather.py`, `hub/homepilot/core/losfahren.py`, `hub/homepilot/core/morgen.py`, `hub/homepilot/core/watchdog.py`

### 586. Der Losfahr-Wecker kennt Adresse und Kalender, gibt aber weder Route noch Empfänger weiter ✓ erledigt

*Befund:* `_check_losfahren` schickt ohne `to` und
ohne `data` (`watchdog.py:2166`); der Tipp führt nur in den Kalender
(`pushziel.py:56`), obwohl die App Routen längst öffnen kann
(`TopStrip.tsx:69`, `appleMapsRoute`). Und `calendar_ids`
(`google_calendar.py:298`) ist eine Liste ohne Person - der Wecker geht
an alle, auch an den, der im Büro sitzt. Vorschlag: Push mit
`data={"ziel": "route", "location": ort}`, `lib/pushziel.ts` öffnet die
Karten-App mit dem Ziel; je Kalender optional `person:` in der
Konfiguration, dann geht der Wecker mit `to=` nur an diese Person -
die Termin-Erinnerung `_remind_soon` nimmt dieselbe Zuordnung. Nähe: 158
ist der Ablauf-Schritt, 458 die Gutscheine vor der Fahrt. Stellen:
`hub/homepilot/core/watchdog.py`, `hub/homepilot/core/pushziel.py`,
`hub/homepilot/integrations/google_calendar.py`, `app/src/lib/pushziel.ts`.
Aufwand: mittel · Hub + App.

`pushziel.route(ort)` baut `route:<Adresse>`; die App versteht das Ziel
(neue Art `route` in `lib/pushziel.ts`) und öffnet die Karten-App. Die
Adresse reist in der Ziel-Zeichenkette selbst, damit eine ältere App
sauber auf «App öffnen» zurückfällt; `location` steht zusätzlich in
`data`. In der Konfiguration darf ein Eintrag von `calendar_ids` ein
Mapping `{id, person}` sein (`kalender_konfig`, rein); jeder Termin trägt
dann `person`, der Wecker geht mit `to=` nur an sie, und `_remind_soon`
nimmt dieselbe Zuordnung (Empfänger je Termin statt einmal für alle).

Stellen: `hub/homepilot/core/pushziel.py`, `hub/homepilot/integrations/google_calendar.py`, `hub/homepilot/core/losfahren.py`, `hub/homepilot/core/watchdog.py`, `hub/config.example.yaml`, `app/src/lib/pushziel.ts`, `app/src/screens/DashboardScreen.tsx`

### 587. Das Abendessen steht im Wochenplan - und nirgends sonst ✓ erledigt

*Befund:* `family_meals` liest in der App nur `FamilyScreen.tsx`; im Hub schaut der
Wächter nur nachts für den Koch-Stempel hinein (`watchdog.py:1787`), und
der Sonntagabend-Ausblick (`familie.week_ahead`, `familie.py:378`) listet
Termine, Ämtli, Geburtstage - nicht die geplanten Gerichte. Wer um 17 Uhr
am Wandpanel steht, geht vier Tipps tief, um zu sehen, was heute kochen
heisst. Vorschlag: im `TopStrip`/`SidePanel` ab 15 Uhr eine Zeile «Heute:
Lasagne» (Tipp öffnet das Rezept im Kochmodus); in `week_ahead` ein Block
«Essen: Mo Lasagne · Di Reis …» und am Sonntag die Zeile «Für Mittwoch
fehlt noch ein Plan». Nähe: 139/146 spielen innerhalb der Familienseite,
204 kennt kein Essen. Stellen: `app/src/components/TopStrip.tsx`, neu
`app/src/lib/tagesgericht.ts`, `hub/homepilot/core/familie.py`. Aufwand:
klein · Hub + App.

Neu `app/src/lib/tagesgericht.ts`: `tagesgerichtZeile(meals, jetzt)` gibt
ab 15 Uhr «Heute: Lasagne» (eine Zeile, die immer da ist, liest bald
niemand). Sie steht in der Kopfkarte neben Termin und Geburtstag und als
Chip in der schmalen Fassung; der Dashboard lädt den Essensplan im
Countdown-Takt, weil TopStrip keinen Hub-Client hat. Der Tipp öffnet den
Essensplan, nicht direkt den Kochmodus - dort ist das Rezept einen Tipp
entfernt. Im Hub bekommt `week_ahead` per `meals_lines` den Block «Essen:
Mo Lasagne · Di Reis …» und «Für Mittwoch fehlt noch ein Plan» - nur
Mo–Fr und nur, wenn überhaupt geplant wird.

Stellen: `app/src/lib/tagesgericht.ts`, `app/src/components/TopStrip.tsx`, `app/src/screens/DashboardScreen.tsx`, `hub/homepilot/core/familie.py`, `hub/homepilot/core/watchdog.py`

### 589. Eine unlesbare Datendatei wird beim ersten Schreiben durch eine leere ersetzt - und dann gesichert ✓ erledigt

*Befund:* `DataStore.load()` gibt bei
kaputtem JSON nur eine Warnung aus und liefert `EMPTY`
(`persistence.py:214`). Direkt danach schreibt der Start `data.set("lauf",
…)` (`hub.py:184`), und `_write()` ersetzt die kaputte Datei per
`os.replace` - Benutzer, Abläufe, Gutscheine, Familienlisten sind weg,
obwohl 14 Tagessicherungen daneben liegen; die nächste Tagessicherung
kopiert den leeren Stand, nach 14 Tagen ist die letzte gute Sicherung
ausgerottet. Dazu setzt `_write()` `_dirty = False` *vor* dem Schreiben
(`:261`): Schlägt es fehl (volle Platte), ist die Änderung bis zum
nächsten `set()` still weg. Vorschlag: die unlesbare Datei nach
`homepilot-data.json.kaputt-<Stempel>` verschieben, die jüngste lesbare
Sicherung laden, im Status und als Push melden, im Notlauf keine neue
Sicherung schreiben und nichts nach Supabase laden; das Dirty-Flag erst
nach Erfolg zurücksetzen, den letzten Schreibfehler im Status ausweisen.
Nähe: 6, 275, 492, 493 betreffen das Anlegen und Prüfen von Sicherungen,
nicht den Moment des Überschreibens. Stellen:
`hub/homepilot/core/persistence.py`, `hub/homepilot/core/hub.py`,
`hub/tests/test_persistence.py`. Aufwand: mittel · Hub.

Gebaut: `DataStore.load()` erkennt kaputtes JSON, kaputtes UTF-8 und eine
Datei, die kein Objekt ist, und ruft `_retten`: Die Datei wandert nach
`homepilot-data.json.kaputt-<Stempel>`, geladen wird die jüngste Sicherung,
die sich lesen lässt (rückwärts, bis eine taugt - die jüngste kann auf
derselben Platte mitbeschädigt sein), und der gerettete Stand steht gleich
wieder auf der Platte, damit der zweite `load()` beim Start ihn liest.
`rettung` hält den Notlauf fest: `backup()` schreibt dann nichts, also
geht auch nichts nach Supabase. Er endet mit dem bewussten Zurückspielen
einer Sicherung oder dem nächsten Neustart. Lässt sich die Datei nicht
beiseitelegen, sperrt der Store das Schreiben ganz, statt über sie zu
schreiben. Die Besitzer bekommen eine Push in der neuen Kategorie
`data_rescue` (Ziel System, dringend; `rettungsmeldung` sagt, welche
Sicherung geladen ist und dass Neueres fehlt). `_write()` setzt das
Dirty-Flag erst nach Erfolg zurück, der letzte Schreibfehler steht unter
`data_store` im Status und unter `datei` bei `/api/system/backups`,
zusammen mit den beiseitegelegten Dateien. Tests in
`hub/tests/test_persistence.py`. Noch nicht in der App angezeigt - die
Felder liegen bereit.

### 590. Der Neustart-Knopf sieht für den Hub aus wie ein Stromausfall ✓ erledigt

*Befund:* `/api/system/restart` und das Zurückspielen einer Sicherung beenden den
Prozess über `threading.Timer(0.8, _exit_for_restart)`
(`routes/system.py:333, 948`), und das ist `os._exit(0)`
(`server.py:132`). `hub.stop()` läuft nie: kein Vermerk «beendet», kein
Weglegen des Log-Rings, kein `data.flush()`. Beim nächsten Start gilt
der liegengebliebene Vermerk «läuft» als Kaltstart
(`stromrueckkehr.py:56`), und der Ablauf «Nach Stromausfall» räumt das
Haus ab - nach einem Tipp auf «Neustart» am Nachmittag. Beim
Zurückspielen kommt dazu: `restore_backup()` ruft `save()`, das innerhalb
der Sammelsekunde nur vormerkt - ob der Flush vor dem `os._exit` nach
0,8 s noch feuert, ist Zufall. Vorschlag: geordnetes Ende (SIGTERM an den
eigenen Prozess oder `await hub.stop()` vor dem Exit), in
`restore_backup()` direkt `_write()`; als zweites Signal in
`stromrueckkehr` die Betriebszeit des Rechners (`/proc/uptime`) - lief
der Host schon Stunden, war es kein Stromausfall. Nähe: 501 will den
Ablauf *auslösen* können, hier wird er fälschlich ausgelöst; 88/89
setzen ein geordnetes Ende voraus, das der Knopf nicht auslöst. Stellen:
`hub/homepilot/api/server.py`, `hub/homepilot/api/routes/system.py`,
`hub/homepilot/core/stromrueckkehr.py`. Aufwand: klein · Hub.

`_exit_for_restart` war `os._exit(0)`. Jetzt geht SIGTERM an den eigenen
Prozess - uvicorn fährt über den lifespan durch `hub.stop()` herunter, wie
bei `docker stop`; ein Daemon-Faden beendet nach 20 s hart, falls der
Abbau hängt. Die Tests ersetzen weiter `_exit_for_restart`. Zweites
Signal in `stromrueckkehr.kaltstart(vermerk, betriebszeit)`: die
Betriebszeit des Rechners aus `/proc/uptime` (im Container die des
Hosts) - lief er länger als 15 Minuten, war es kein Stromausfall, sondern
ein abgeschossener oder hart neu gestarteter Prozess. `restore_backup()`
schreibt direkt statt über `save()`.

Stellen: `hub/homepilot/api/server.py`, `hub/homepilot/api/routes/system.py`, `hub/homepilot/core/stromrueckkehr.py`, `hub/homepilot/core/hub.py`, `hub/homepilot/core/persistence.py`, `hub/tests/test_stromrueckkehr.py`

### 591. Die Bremse gegen Fehlversuche gilt nicht für den WebSocket - und traut jedem `X-Forwarded-For` ✓ erledigt

*Befund:* Der WebSocket-Handschlag prüft das Token
ohne die Bremse (`server.py:342`): Wer über `/ws` rät, wird nie gesperrt,
während `/api/*` nach zehn Versuchen dichtmacht. Und `client_address()`
nimmt den Kopf `X-Forwarded-For` bedingungslos (`throttle.py:155`) - die
Doku setzt einen Proxy voraus, nichts prüft, ob die Anfrage von ihm
kommt. Wer den Kopf selbst setzt, umgeht die Sperre mit einer neuen
Adresse je Versuch, sperrt fremde Adressen aus, und dieselbe Adresse
landet im Zugriffsprotokoll von Türe und Alarm. Vorschlag: Liste
`api.trusted_proxies` in der Konfiguration, der Kopf zählt nur von dort;
den Handschlag durch dieselbe Bremse führen wie `current_user` (gesperrt
→ 4429). Dazu gehört: Türe und Alarm über den WebSocket hinterlassen
heute gar keine Adresse im Protokoll (`server.py:426` ruft
`audit.record` ohne sie, nur der REST-Weg reicht sie mit) - beim
Annehmen einmal bestimmen und jedem Eintrag mitgeben. Nähe: 34, 33, 35,
244 - die Bremse selbst hat keinen Punkt. Stellen:
`hub/homepilot/core/throttle.py`, `hub/homepilot/api/server.py`,
`hub/homepilot/core/audit.py`, `docs/app-ohne-vpn.md`. Aufwand: klein ·
Hub.

`api.trusted_proxies` (Vorgabe leer; Adressen oder Netze wie
`172.18.0.0/16`): Nur von dort zählt `X-Forwarded-For`;
`adresse()`/`vertrauenswuerdig()` sind rein. Wird ein Kopf ignoriert,
warnt das Log einmal je Adresse - sonst sperrt ein vergessener Proxy
still das ganze Haus. Der WebSocket-Handschlag läuft durch dieselbe
Bremse wie `current_user()`: gesperrt heisst 4429 mit Sekunden im Grund,
Fehlversuche zählen mit Fingerabdruck, die einmal bestimmte Adresse geht
mit jedem Befehl an `audit.record` (Türe und Alarm über den Socket hatten
vorher keine). Zwölf Routen rufen `client_address(request)` ohne
Konfiguration; statt alle anzufassen, setzt `create_app` die Liste einmal
per `vertraute_proxys_setzen()` ins Modul. **Betrieb:** Ein Haus hinter
dem Nginx Proxy Manager muss `trusted_proxies` eintragen, sonst sperrt
die Bremse den Proxy nach zehn fremden Fehlversuchen.

Stellen: `hub/homepilot/core/throttle.py`, `hub/homepilot/core/config.py`, `hub/homepilot/api/server.py`, `hub/config.example.yaml`, `docs/app-ohne-vpn.md`, `app/src/lib/verbindungsstand.ts`

### 592. Das Wandpanel merkt nicht, dass seine Verbindung tot ist ✓ erledigt

*Befund:* Die
App verbindet nur neu, wenn `onclose` feuert oder sie aus dem Hintergrund
zurückkommt (`useHub.ts:297-332`). Einen Ping schickt sie nie - der Hub
kennt `{"type":"ping"}` (`server.py:361`), die App kennt nur den Typ
`pong`, sendet aber nichts. Das iPad im Flur geht nie in den Hintergrund:
Nach einem Neustart des Accesspoints oder einem NAT-Timeout bleibt der
Socket halboffen, der Punkt bleibt grün, der Stand bleibt stehen, und ein
Tipp endet nach 6 s in «Das Gerät antwortet nicht» - ohne dass daraufhin
neu verbunden würde. Vorschlag: solange «verbunden», alle 30 s ein Ping
über `useTakt`; bleibt der Pong 10 s aus, `ws.close()` - der bestehende
`onclose`-Zweig verbindet neu; ebenso nach einem Befehl im
`PENDING_TIMEOUT`. «Verbunden» erst nach dem ersten Pong. Nähe: 438 ist
die Sekunde nach dem Aufwachen, 232 misst im Hub. Stellen:
`app/src/hooks/useHub.ts`, `app/src/hooks/useTakt.ts`,
`app/src/lib/verbindungsstand.ts`. Aufwand: klein · App.

Alle 30 s ein Ping über `useTakt` (schweigt im Hintergrund), zusätzlich
nach einem Befehl im Zeitlimit; bleibt der Pong 10 s aus, wird der Socket
stumm geschaltet, geschlossen und sofort neu verbunden - nicht erst nach
dem `onclose`, das bei einem halboffenen Socket Minuten später käme.
«Verbunden» erst nach dem ersten Pong; `pongAusgeblieben` ist rein. Der
Ping wird beim Öffnen sofort geschickt, der Schnappschuss unabhängig vom
Status angewendet.

Stellen: `app/src/hooks/useHub.ts`, `app/src/lib/verbindungsstand.ts`

### 593. Die Sicherung sichert eine Datei - der Hub besteht aus einem Dutzend ✓ erledigt

*Befund:* Täglich und offsite gesichert wird nur `homepilot-data.json`
(plus Matter-Tar, Punkt 53): `persistence.backup()` (`:386`),
`_offsite_backup` (`hub.py:382`). Daneben liegen und fehlen:
`geraete-verlauf.json`, `gutscheindateien/` (die PDFs aus 266), Rezept-,
Personen- und Raumbilder, der Grundriss, der Anrufbeantworter-Ton, die
Token-Dateien von Google, Spotify, Ring, Roborock, `config.yaml`,
`secrets.env`, `config-history/`. Nach einem Plattenschaden zeigen
Gutscheine ins Leere, Rezepte haben kein Foto, vier Dienste wollen neu
angemeldet werden. Und der Rückweg: Herunterladen gibt es
(`system.py:803`), Hochladen einer Sicherung aus der App und «aus dem
Bucket zurückholen» nicht - nach dem Totalausfall führt der Weg über SSH
und das Supabase-Dashboard. Vorschlag: Sicherung als Tar mit denselben
Fristen, `restore_backup()` entpackt entsprechend; zwei Routen
`backups/upload` und `backups/offsite/{name}/fetch` unter System →
Sicherung. Nähe: 53 hat eine dieser Lücken geschlossen, 275 zählt auf,
was die App kann - Hochladen ist nicht darunter. Stellen:
`hub/homepilot/core/persistence.py`, `hub/homepilot/core/offsite.py`,
`hub/homepilot/api/routes/system.py`, `app/src/screens/SystemScreen.tsx`.
Aufwand: mittel · Hub + App.

Die Sicherung ist ein Tar-Archiv (`homepilot-data-<stempel>.tar.gz`): die
Datendatei plus die Beilagen - `gutscheindateien/`, `gutscheinbilder/`,
`rezeptbilder/`, `personenbilder/`, `raumbilder/`, `grundriss/`,
`config-history/`, `geraete-verlauf.json`, `heimgruss.ton`,
`*-token.json`, `config.yaml`, `secrets.env`. Bewusst eine Erlaubnisliste:
In der Entwicklung liegt die Datendatei neben dem ganzen Quellbaum. Nicht
dabei: `backups/`, `cliparchiv/`, `bildarchiv/`, `say-cache/`, `matter/`
(eigenes Tar, Punkt 53). Alte Einzeldateien bleiben zurückspielbar.
`restore_backup()` entpackt nur an Orte, die `archivname_erlaubt` zulässt -
das Archiv kann hochgeladen sein. Ein Abgleich-Test hält die Liste gegen
die Module, die Ordner anlegen. Rückweg: `POST
/api/system/backups/upload`, `GET …/offsite`, `POST …/offsite/{name}/fetch`;
in der App «Sicherung hochladen» und «Aus dem Bucket holen».

Stellen: `hub/homepilot/core/persistence.py`, `hub/homepilot/core/offsite.py`, `hub/homepilot/api/routes/system.py`, `hub/tests/test_sicherung_tar.py`, `app/src/lib/sicherung.ts`, `app/src/screens/SystemScreen.tsx`, `deploy/README.md`

### 594. Der Hub versteht «nur wenn Livia daheim ist» - und weist es beim Speichern ab ✓ erledigt

*Befund:* Der Editor baut seit Commit `40cdc50` Kontext-Bedingungen
`presence`/`availability`/`weather_warning`/`calendar`
(`entwurf.ts:1001-1050`), der Motor prüft sie (`automation.py:3342ff`).
Die Speicherprüfung aus Punkt 378 kennt aber nur `CONDITION_TYPES =
{group, state, time, sun}` (`ablaufpruefung.py:53`) - die vier Typen kamen
einen Tag *nach* der Liste dazu. `pruefen({'condition': [{'type':
'presence', …}]})` ergibt «Unbekannter Bedingungstyp», die Route antwortet
400: Jeder Ablauf mit Person-, Termin-, Warnungs- oder
Erreichbarkeits-Bedingung lässt sich in der App nicht speichern. Nebenbei:
`ablaufpruefung.py:69` prüft bei `if`-Schritten den Schlüssel `condition`,
der Motor liest `conditions` (`automation.py:4185`) - Bedingungen in
Verzweigungen werden gar nicht geprüft. Vorschlag: `CONDITION_TYPES` auf
die acht Zweige von `_check_condition` erweitern, `condition` →
`conditions` bei `if`, ein Routen-Test, der einen Ablauf mit
Anwesenheits-Bedingung wirklich per POST anlegt, und ein Test, der die
Liste gegen den Motor hält. Stellen: `hub/homepilot/core/ablaufpruefung.py`,
`hub/tests/test_ablaufpruefung.py`, `hub/tests/test_automations.py`.
Aufwand: klein · Hub.

`CONDITION_TYPES` in `ablaufpruefung.py` kannte nur group/state/time/sun;
die vier Kontext-Bedingungen kamen einen Tag nach der Liste in den Motor,
und jeder Ablauf mit Person-, Termin-, Warnungs- oder
Erreichbarkeits-Bedingung bekam beim Speichern 400. Dazu las die Prüfung
am «wenn»-Schritt `condition`, der Motor liest `conditions` - Bedingungen
in Verzweigungen (und in «solange») blieben ungeprüft. Die Liste bleibt
bewusst von Hand gepflegt, aber ein Test hält sie seither per `inspect`
gegen die `if ctype == …`-Zweige von `_check_condition`; ein Routen-Test
legt einen Ablauf mit Anwesenheits-, Kalender- und
Wetterwarnungs-Bedingung wirklich per POST an.

Stellen: `hub/homepilot/core/ablaufpruefung.py`, `hub/tests/test_ablaufpruefung.py`, `hub/tests/test_automations.py`

### 595. Eine Bedingung kann nicht fragen, *seit wann* ein Zustand gilt - obwohl der Hub es weiss ✓ erledigt

*Befund:* `_check_condition` für `state` kennt nur
`equals/above/below` (`automation.py:3287`); «bleibt so für» gibt es nur
am Auslöser. Dabei führt jede Entität `last_change` (`entity.py:166`,
nach einem Neustart aus dem Ereignisprotokoll zurückgeholt), benutzt nur
für Anzeigen. Fälle: «Sauger starten, nur wenn seit 30 Min keine Bewegung
im Wohnzimmer», «Willkommenslicht nur, wenn seit über 1 h niemand da war»
(sonst meldet der Gang zum Briefkasten ein zweites Willkommen),
«Fernseher läuft seit über 2 h → Hinweis». Vorschlag: `min_age` (Minuten)
an der Zustandsbedingung; unbekanntes `last_change` heisst nicht erfüllt;
`describe_condition` sagt «Flur ist erst seit 4 Min aus, verlangt sind
30»; `wait_until` und `if` bekommen es geschenkt; im Editor ein Feld
«seit mindestens … Minuten». Nähe: 547 ist nur der Nachlauf, 578 nur die
Anzeige. Stellen: `hub/homepilot/core/automation.py`,
`app/src/screens/automations/entwurf.ts`,
`app/src/screens/automations/schritte.tsx`. Aufwand: klein · Hub + App.

`min_age` (Minuten) an der Zustandsbedingung; `zustand_alt_genug` und
`wert_passt` sind rein. Unbekanntes `last_change` heisst nicht erfüllt -
wer «seit 30 Minuten» verlangt, will keinen Lauf nach dem Neustart, weil
niemand weiss, seit wann. `describe_condition` sagt «Flur ist erst seit 4
Min «off», verlangt sind 30» bzw. «…aber seit wann, weiss der Hub nicht».
`wait_until` und der «wenn»-Schritt laufen durch dieselbe Prüfung. Im
Editor das Feld `SeitMindestens` an jeder Gerätebedingung; der Ablaufsatz
nennt «seit mindestens 30 Min». Am `wait_until`-Schritt gibt es das Feld
im Editor noch nicht, der Hub nimmt es dort trotzdem an.

Stellen: `hub/homepilot/core/automation.py`, `hub/tests/test_automation.py`, `app/src/screens/automations/entwurf.ts`, `editor.tsx`, `schritte.tsx`, `felder.tsx`, `app/src/lib/ablaufsatz.ts`

### 596. Der Hub sieht, dass ein Lauf wirkungslos war - und tut nichts damit ✓ erledigt

*Befund:* `_wirkung_planen` (`automation.py:2937`) sieht sechs Sekunden
nach dem Lauf nach (`core/wirkung.py`) und schreibt `effect:
wirkungslos/teilweise` in den Verlauf - mehr nicht. Die Fehlschlag-Push
aus 465 kommt nur bei Ausnahmen; ein verlorener Funkbefehl wirft keine.
«Gute Nacht» lässt die Stehlampe an, der Hub *weiss* es, und die Auskunft
liegt im aufgeklappten Verlauf, den niemand nachts liest. Vorschlag: bei
`fehlt` einmal nachfassen - für genau diese Geräte den Befehl noch einmal
schicken, erneut prüfen, `effect.nachgefasst = true`; bleibt es
wirkungslos, geht die Meldung über den 465-Weg («Ablauf ohne Wirkung:
Stehlampe blieb an», einmal täglich je Ablauf). Nähe: 465 (nur
Ausnahmen), 30 (Homematic-Sendespeicher). Stellen:
`hub/homepilot/core/automation.py`, `hub/homepilot/core/wirkung.py`,
`app/src/screens/automations/entwurf.ts` (`wirkungText`). Aufwand:
mittel · Hub.

Fehlt nach `WIRKUNG_NACH` etwas, geht für genau diese Geräte der *letzte*
Schritt mit Zielzustand noch einmal hinaus (`wirkung.nachfass_aktionen`,
rein - «an, dann aus» soll beim Nachfassen ausschalten), dem Ablauf
zugeschrieben wie der erste Versuch, dann wird erneut nachgesehen;
`effect.nachgefasst` sagt, dass es zwei Anläufe brauchte. Bleibt es
wirkungslos, geht «Ablauf ohne Wirkung: Stehlampe blieb an» über den
465-Weg: Kategorie `maintenance`, einmal täglich je Ablauf, Tipp in den
Verlauf; Testläufe melden nicht. Nachgefasst wird nur mit Schritten, die
`zielzustand` kennt. Die App zeigt «wirkte nicht - auch nachgefasst».

Stellen: `hub/homepilot/core/automation.py`, `hub/homepilot/core/wirkung.py`, `hub/tests/test_wirkung.py`, `app/src/screens/automations/entwurf.ts`

### 597. Ein Ablauf kann einen anderen starten, aber nicht ruhen lassen ✓ erledigt

*Befund:* Der Schritt `automation` führt nur die Aktionen des anderen aus
(`_run_other`, `automation.py:4113`). Ruhen lassen (`quiet_until`) gibt
es als Route und Hand-Knopf (159), ein/aus nur per Bearbeiten, der
Babysitter-Modus ist global. Fälle: «Termin ‹Gäste› beginnt →
Bewegungslicht Flur ruht, bis der Termin endet», «Szene Kino →
Bewegungslicht Wohnzimmer ruht 3 h», «Alarm auf ‹weg› →
Anwesenheitssimulation ein, beim Entschärfen aus». Vorschlag: den Schritt
um `do: run | snooze | enable | disable` und `minutes`/`until: "06:00"`
erweitern (`run` bleibt Vorgabe); `snooze`/`enable`/`disable` schreiben
wie die Route in `hub.data`, config.yaml-Abläufe nur zur Laufzeit;
Verlaufsnotiz «‹Flurlicht› ruht bis 06:00»; Editor-Chips im Schritt
«Ablauf starten». Nähe: 78 (starten), 75/159 (ruhen von Hand), 156
(Ferienmodus als Vorlage). Stellen: `hub/homepilot/core/automation.py`,
`app/src/screens/automations/entwurf.ts`,
`app/src/screens/automations/schritte.tsx`. Aufwand: klein · Hub + App.

`do: run|snooze|enable|disable` am Schritt `automation`, `run` bleibt
Vorgabe; `snooze` mit `minutes` oder `until: "HH:MM"` (`ruhe_bis`, rein).
Gestellt wird das lebende Objekt, geschrieben wie die Route in `hub.data` -
**ohne** `reload_automations`, das den Motor und damit den gerade
laufenden Schritt abwürgen würde; config.yaml-Abläufe nur zur Laufzeit.
Dabei fiel auf, dass `_schedule` `enabled` nicht prüfte (nur
Zustands-Auslöser taten es) - jetzt gilt «aus» an einer Stelle für alle
Auslöser; `trigger_now` bleibt unberührt. Verlaufsnotiz «‹Flurlicht› ruht
bis 06:00», `describe_action` kennt den Schritt endlich. Editor: vier
Chips, bei «ruhen lassen» Minuten und «oder bis HH:MM».

Stellen: `hub/homepilot/core/automation.py`, `hub/tests/test_automation.py`, `app/src/screens/automations/entwurf.ts`, `schritte.tsx`, `app/src/lib/ablaufsatz.ts`

### 598. Die Zeitbedingung kennt Wochentage, Feiertage und Ferien - aber keine Jahreszeit ✓ erledigt

*Befund:* Der `time`-Zweig (`automation.py:3299`) prüft
`weekdays`, `except_holidays`, `except_school_holidays`, `after/before`;
einen Datums- oder Monatsbereich gibt es nicht, `valid_until` (464) ist
ein einmaliges Ende. Weihnachtsbeleuchtung 1.12.–6.1.,
Hitzeschutz-Abläufe Mai–September, Wecklicht nur Oktober–März: heute
jedes Jahr von Hand ein- und ausschalten. Vorschlag: `from: "MM-DD"`,
`to: "MM-DD"` an der Zeitbedingung, über den Jahreswechsel wie
`time_in_window` (rein: `datum_im_fenster(heute, von, bis)`);
`describe_condition` sagt «Heute ist der 14.3., verlangt ist
1.12.–6.1.»; die Simulation rechnet es mit; im Editor unter den
Wochentagen eine Zeile «Nur vom … bis …». Nähe: 154, 470, 464. Stellen:
`hub/homepilot/core/automation.py`, `hub/homepilot/core/ablaufsimulation.py`,
`app/src/screens/automations/entwurf.ts`, `editor.tsx`. Aufwand: klein ·
Hub + App.

`from`/`to` als «MM-DD»; `datum_im_fenster` (rein) geht wie
`time_in_window` über den Jahreswechsel, beide Ränder zählen dazu, eine
unlesbare Angabe gilt als nicht erfüllt (aus «nur im Winter» darf kein
«immer» werden), der 29.2. ist erlaubt. `describe_condition` sagt «Heute
ist der 14.3., verlangt ist 1.12.–6.1.», die Simulation rechnet es mit.
Im Editor unter den Wochentagen «Nur vom … bis …», getippt als Tag.Monat,
gespeichert als MM-DD; der Ablaufsatz sagt «vom 1.12. bis 6.1.», die
zugeklappte Bedingung «Jahreszeit».

Stellen: `hub/homepilot/core/automation.py`, `hub/homepilot/core/ablaufsimulation.py`, `hub/tests/test_automation.py`, `hub/tests/test_ablaufsimulation.py`, `app/src/screens/automations/entwurf.ts`, `editor.tsx`, `app/src/lib/ablaufsatz.ts`

### 599. Der Hub weiss, wer zuhause ist - aber kein Empfänger heisst «wer zuhause ist» ✓ erledigt

*Befund:* `recipients()` kennt nur `all`, Rolle, Name und
`gruppe:<Name>` (`push.py:869-912`). Die Anwesenheit je Person liegt
daneben fertig (`presence.py:645`, `livekarten.nicht_zuhause`) und wird
für keine einzige Meldung als Empfängerfilter benutzt: «Fenster Bad steht
offen» geht um 22 Uhr auch an den, der in Zürich sitzt; «Es klingelt»
geht an alle, obwohl die Person im Flur die Klingel hört und nur die
Unterwegs-Person das Bild braucht. Vorschlag: zwei dynamische Ziele nach
dem Muster von `GRUPPE_PREFIX`: `anwesend` und `unterwegs`, im
Ablauf-Editor als Ziel, und für die Wächter-Regeln `open` und
`appliance` ein Schalter «nur an Anwesende». Fällt niemand in die Menge,
geht sie an alle - eine Meldung darf nicht an der Ortung scheitern.
Nähe: 158 (eine Person), 513 (statische Gruppen). Stellen:
`hub/homepilot/core/push.py`, `hub/homepilot/core/watchdog.py`,
`hub/homepilot/api/routes/push.py`,
`app/src/screens/automations/schritte.tsx`. Aufwand: mittel · Hub + App.

`recipients()` kennt `anwesend` und `unterwegs` (`push.anwesende`, rein):
«anwesend» ist, wer ausdrücklich `home` steht, «unterwegs», wer
ausdrücklich anderswo steht; Unbekannt zählt zu keinem. Fällt niemand
hinein, geht die Meldung an alle. Aufgelöst über den Rückruf
`push.zustaende`, den die Geofence-Integration in `setup()` setzt (über
`merged()`, damit Funkstille und Pause schon «unbekannt» sind). Die Regeln
`open` und `appliance` bekommen den Schalter «Nur an Anwesende» als
0/1-Parameter (die Regeln kennen nur Zahlen); `PushRules.tsx` zeigt ihn
als Häkchen. `/api/push/targets` liefert `presence`, der Ablauf-Editor
bietet «Wer zuhause ist»/«Wer unterwegs ist» an.

Stellen: `hub/homepilot/core/push.py`, `hub/homepilot/integrations/geofence.py`, `hub/homepilot/core/notifyrules.py`, `hub/homepilot/core/watchdog.py`, `hub/homepilot/api/routes/push.py`, `app/src/screens/AutomationsScreen.tsx`, `app/src/components/PushRules.tsx`

### 600. Eine Klingel-Meldung, die eine Stunde später ankommt, ist schlimmer als keine - und der Hub setzt kein Verfallsdatum ✓ erledigt

*Befund:* Jede
Nachricht geht ohne `ttl` an Expo (`push.py:1004-1020`); Apple und Google
halten sie dann bis zu einem Monat zurück, wenn das Telefon ohne Netz
ist. Genau dieser Fall steht als Anlass in `pushcheck.py:6` - das
Werkzeug misst ihn, verhindert ihn aber nicht. Vorschlag: eine
namentliche Tabelle `VERFALL` in Sekunden: `doorbell` 90, `timer` 300,
`oven`/`grill` 600, `baby_cry` 300, `departure` bis Terminbeginn,
`camera_motion` 600; alles andere ohne Verfall (Alarm, Wasser, Rauch
sollen auch verspätet kommen). Test: Was in `IMMER_DURCH` steht, hat
keinen Verfall unter einer Stunde, ausser den namentlich als flüchtig
erklärten. Nähe: 512 ist *wie schnell*, nicht *wie lange gültig*.
Stellen: `hub/homepilot/core/push.py`, `hub/tests/test_pushtexte.py`.
Aufwand: klein · Hub.

Tabelle `VERFALL` in Sekunden (`doorbell` 90, `timer` 300, `oven`/`grill`
600, `baby_cry` 300, `camera_motion` 600, `departure` 1800, `package`
3600); `send()` gibt sie als `ttl` in der Expo-Nachricht mit (Expo reicht
es an `apns-expiration`/FCM-`ttl` weiter). Alles andere ohne Verfall.
`departure` «bis Terminbeginn» hätte einen Verfall je Meldung gebraucht;
der feste Wert reicht, weil der Wecker Fahrzeit plus Puffer vorher
losgeht. Tests: nichts aus `IMMER_DURCH` verfällt unter einer Stunde
ausser den namentlich flüchtigen, die Klingel trägt `ttl` im Payload, der
Wasseralarm nicht.

Stellen: `hub/homepilot/core/push.py`, `hub/tests/test_pushtexte.py`

### 601. Die Fenster-Erinnerung sagt «im Winter» - auch im Juli, auch wenn die ganze Familie am Lüften ist ✓ erledigt

*Befund:* `_check_open` schickt nach n Stunden
fest «… im Winter geht so die Heizung zum Fenster hinaus»
(`watchdog.py:2429`), unabhängig von Aussentemperatur und Anwesenheit;
die Aussentemperatur liegt an der Wetter-Entität, und die Vorschau in
`pushbeispiel.py` verspricht sogar «draussen sind es 4 °C», was der
Ernstfall nicht liefert. Mit Deckel 6/Tag ist das im Sommer die häufigste
Lärmquelle. Vorschlag: reine Funktion `offen_lohnt(aussen_temp,
jemand_zuhause, regen_in_min)` in `watchrules.py` - über `warm_ab`
(Vorgabe 18 °C) und jemand zuhause: schweigen; niemand zuhause: immer
melden, aber mit dem passenden Satz («Niemand zuhause und das Fenster im
Bad offen»), und die Zahl aus dem Wetter im Text. Nähe: 112, 340 nennen
offene Fenster in anderen Warnungen. Stellen:
`hub/homepilot/core/watchrules.py`, `hub/homepilot/core/watchdog.py`,
`hub/homepilot/core/notifyrules.py`. Aufwand: klein · Hub.

`offen_lohnt(aussen_temp, jemand_zuhause, warm_ab)` in `watchrules`
(rein): draussen über `warm_ab` (Regel `open`, Vorgabe 18 °C) und jemand
zuhause → schweigen, und die Öffnung bleibt *unvermerkt*, damit die
nächste Runde nachholt, sobald es abkühlt oder alle gehen; niemand
zuhause → immer melden, mit «Niemand zuhause und {Fenster} offen».
`offen_text` trägt die Zahl aus dem Wetter mit («draussen sind es 4 °C»).
Ohne Wetter gilt kalt, ohne Ortung «jemand da». Regen ist weggelassen:
`regen.py` liefert keine einfache «Minuten bis Regen»-Zahl, und Regen ist
bei `rain` schon eine eigene Meldung.

Stellen: `hub/homepilot/core/watchrules.py`, `hub/homepilot/core/notifyrules.py`, `hub/homepilot/core/watchdog.py`, `hub/tests/test_watchdog.py`

### 602. Wasser wird gemeldet und eskaliert - aber niemand erfährt, dass es wieder trocken ist ✓ erledigt

*Befund:* `_check_leaks` meldet «Wasser: …» und nach 15
Minuten «Immer noch nass» (391); wird der Melder trocken, wird nur der
Merker gelöscht (`watchdog.py:2486`), keine Meldung. Für Anbindung, Gerät
und Brandmeldeanlage gibt es das «wieder da» längst. Wer die Meldung
unterwegs bekam, ruft an oder fährt heim, obwohl längst aufgewischt ist.
Vorschlag: beim Übergang nass → trocken «Wieder trocken: {Melder}» mit
Dauer («war 23 Minuten nass») unter derselben Kategorie, nur wenn die
erste Meldung wirklich hinausging; Test gegen Flattern nass/trocken/nass.
Stellen: `hub/homepilot/core/watchdog.py`, `hub/homepilot/core/watchrules.py`,
`hub/tests/test_watchdog.py`. Aufwand: klein · Hub.

Beim Übergang nass → trocken «Wieder trocken: {Melder}» mit Dauer
(`trocken_satz`, rein: «War 23 Minuten nass - der Melder meldet kein
Wasser mehr.»), unter derselben Kategorie `leak` - wer Wasser abbestellt
hat, will auch die Entwarnung nicht. Nur wo die erste Meldung hinausging:
Dafür steht der Merker `_leak_since`, der erst mit ihr entsteht. Test
gegen Flattern nass/trocken/nass: je Fall eine Meldung und eine
Entwarnung.

Stellen: `hub/homepilot/core/watchrules.py`, `hub/homepilot/core/watchdog.py`, `hub/tests/test_watchdog.py`

### 603. Die selbst gestellten Erinnerungen laufen an allem vorbei, was Push seit Punkt 318 kann ✓ erledigt

*Befund:* `core/erinnerungen.py:195` schickt
`hub.push.send(tokens, "⏰ Erinnerung", text)` - ohne `category`, ohne
`data`. Folge: kein Ziel (Tipp öffnet nur die App), kein «Später»-Knopf,
keine Zeile in den Push-Einstellungen, kein Beispiel, keine Probe, und
auf dem Nachlese-Zettel steht `category: None`. Ausgerechnet die
Meldung, die jemand bewusst für sich gesetzt hat, kann man am
Sperrbildschirm nicht verschieben - die Wäsche-Mahnung schon.
Vorschlag: Kategorie `reminder` in `CATEGORIES`, Gruppe Familie, in
`IMMER_DURCH`, Knöpfe `KNOEPFE_SPAETER`, Ziel `familie:reminders`,
Beispiel in `pushbeispiel.py`; die bestehenden Tests (jede Kategorie hat
ein Ziel, ein Beispiel, eine Gruppe) ziehen sie von selbst mit. Nähe:
322/327 gingen über alle Kategorien - die Erinnerungen fehlten dort, weil
sie keine sind. Stellen: `hub/homepilot/core/erinnerungen.py`,
`hub/homepilot/core/push.py`, `hub/homepilot/core/pushziel.py`,
`hub/homepilot/core/pushbeispiel.py`. Aufwand: klein · Hub.

Kategorie `reminder` («Erinnerung (selbst gestellt)», Gruppe Familie, in
`IMMER_DURCH` - wer 23 Uhr stellt, meint 23 Uhr -, Knöpfe
`KNOEPFE_SPAETER`, Ziel `familie:reminders`, Beispiel). Der Versand löst
die Empfänger *mit* Kategorie auf (Abbestellen greift) und gibt `ziel` und
`reminder_id` mit. Die Listen-Tests (Ziel/Beispiel/Gruppe je Kategorie)
trugen die Kategorie von selbst mit.

Stellen: `hub/homepilot/core/erinnerungen.py`, `hub/homepilot/core/push.py`, `hub/homepilot/core/pushruhe.py`, `hub/homepilot/core/pushziel.py`, `hub/homepilot/core/pushbeispiel.py`, `hub/tests/test_erinnerungen.py`

### 604. Brennt es, sagt die Sperrbildschirm-Karte «Alarmanlage» und führt zur Einbruchanlage ✓ erledigt

*Befund:* Die Brandmeldeanlage ist eine Entität der Art
`alarm` (`brand.py:59`) mit Zustand `ausgeloest`. `karten_alarm` prüft
nur `entity.kind != "alarm"` (`livekarten.py:891`) und baut für *jede*
solche Entität die Karte «Alarmanlage · Alarm ausgelöst!» mit
`homepilot://alarm`. Bei Rauch liegt also eine Karte, die die
Einbruchanlage nennt und in deren Bereich springt; die App trennt beides
längst über `integration === 'brand'`, der Adress-Handler kennt kein
`brand` (`DashboardScreen.tsx:1445`). Vorschlag: eigene Kartenart
`brand:<id>` mit Titel «Rauch»/«Gas», den auslösenden Meldern samt Raum,
rot, Griff `homepilot://brand`, Knopf «Stumm» (`POST /api/brand/stumm` -
harmlos; Quittieren bewusst nicht); `karten_alarm` schliesst die
Brand-Entität aus; App bekommt die Route und den `liveAus`-Eintrag. Nähe:
543 baut Push und Schaltbefehle, keine Karte. Stellen:
`hub/homepilot/core/livekarten.py`, `hub/tests/test_livekarten.py`,
`app/src/screens/DashboardScreen.tsx`,
`app/src/components/LiveTuerSchalter.tsx`. Aufwand: klein · Hub + App.

`karten_alarm` schliesst die Brand-Entität aus (`ist_brandanlage`: Art
`alarm` und Integration `brand`), `karten_brand` legt bei `ausgeloest` und
`quittiert` eine rote Karte `brand:<id>`: Titel «Rauch»/«Gas»/«Rauch und
Gas» nach `device_class` der auslösenden Melder, Text die Räume, bei
`quittiert` mit «· quittiert von X», Symbol `flame.fill`,
`homepilot://brand`, ein Knopf «Stumm» auf `POST /api/brand/stumm`.
Quittieren bewusst nicht auf der Karte. Die Karte bleibt auch nach dem
Quittieren, solange ein Melder anschlägt - Quittieren heisst «ich weiss
Bescheid», nicht «der Rauch ist weg». App: Adress-Handler `brand`,
`liveAus`-Eintrag «Rauch- und Gasmelder».

Stellen: `hub/homepilot/core/livekarten.py`, `hub/tests/test_livekarten.py`, `app/src/screens/DashboardScreen.tsx`, `app/src/components/LiveTuerSchalter.tsx`

### 605. Der Küchen-Timer verschwindet vom Sperrbildschirm in der Sekunde, in der er klingelt - und hat keinen Knopf ✓ erledigt

*Befund:* `_run` entfernt den Timer
*vor* der Meldung aus der Liste (`timers.py:138`), damit fällt die Karte
aus `karten_timer` heraus; sie hat kein `ende` (`livekarten.py:198`),
also `dismissal-date = jetzt`. Die Waschmaschine darf dagegen 15 Minuten
«Fertig» sagen. Und anders als Sauger und Fernseher trägt die Timer-Karte
keine `knoepfe` - Stoppen geht nur über App oder Uhr. Vorschlag: `ende`
«Abgelaufen - <Text>», orange, 600 s sichtbar; zwei Griffe «Stopp» und
«+5 min» - da `KartenBefehlIntent` nur POST kann, braucht es
`POST /api/timers/{id}/verlaengern` und `…/abbrechen` neben dem
bestehenden DELETE; `KitchenTimers.extend()` plant den Task neu. Nähe:
133/143 (Rezept-Uhr), 561/568 (Grill-Timer). Stellen:
`hub/homepilot/core/timers.py`, `hub/homepilot/api/routes/haus.py`,
`hub/homepilot/core/livekarten.py`. Aufwand: klein · Hub.

`karten_timer` trägt jetzt `ende` («Abgelaufen - <Text>», orange, 600 s)
und die Knöpfe Stopp und +5 min über `POST /api/timers/{id}/abbrechen`
und `…/verlaengern` (Body `{minutes: 5}`). `KitchenTimers.extend()`
rechnet ab dem alten Ende, hält die 180-Minuten-Grenze und plant neu.
Dabei aufgefallen und behoben: `abgleich` suchte das Schluss-Bild beim
Beenden unter den *gewünschten* Karten - dort steht eine endende Karte
per Definition nicht mehr; das «Fertig - ausräumen» der Waschmaschine
stand deshalb nie auf einem Sperrbildschirm. Das `ende` wandert jetzt
beim Start/Update in die `live_cards`-Zeile und wird von dort gelesen.

Stellen: `hub/homepilot/core/timers.py`, `hub/homepilot/core/livekarten.py`, `hub/homepilot/api/routes/haus.py`, `hub/tests/test_livekarten.py`, `hub/tests/test_timers_wifi.py`

### 606. Die Erinnerungs-Karte liegt, bis man die App öffnet - «Erledigt» gibt es nur dort ✓ erledigt

*Befund:* `karten_erinnerungen` liefert Titel, Text, Symbol,
aber weder `url` noch `knoepfe` (`livekarten.py:840`); der Tipp öffnet
die App-Wurzel. Quittieren läuft heute über ein PUT mit der ganzen
`quittiert`-Liste (`useFamilienlisten.ts:203`) - vom Widget-Prozess aus
nicht machbar. Die Push-Mitteilung derselben Kategorie trägt längst
«Erledigt» und «Später». Vorschlag: `POST /api/family/reminders/{id}/
quittieren` (Name aus dem Token, idempotent) und `…/spaeter`; die Karte
bekommt beide als Knöpfe und `url: homepilot://erinnerung/<id>`, die das
bestehende `Erinnerungsvollbild` öffnet. Nähe: 397, 514, 322 betreffen
Push-Mitteilungen, nicht die Karte. Stellen:
`hub/homepilot/api/routes/family.py`, `hub/homepilot/core/livekarten.py`,
`app/src/screens/DashboardScreen.tsx`. Aufwand: klein · Hub + App.

`POST /api/family/reminders/{id}/quittieren` (Name aus dem Token,
idempotent) und `…/spaeter`; die reinen Teile `quittieren(rows, id, name)`
und `verschieben(rows, id, jetzt_ms, minuten)` in `core/erinnerungen.py`.
«Später» nimmt die Minuten der Person aus ihrer Push-Zeile (Vorgabe 30).
Die Erinnerung ist geteilt, also ist es auch das Später - `at` rückt nach
hinten, `quittiert` leer; ein Später je Person bräuchte ein Feld, das die
Bildschirme nicht kennen. Die Karte trägt `url: homepilot://erinnerung/<id>`
und die Knöpfe `checkmark`/`clock.arrow.circlepath`. Der Adress-Handler
holt die Startseite; das `ErinnerungOverlay` legt sich für Fälliges
ohnehin selbst darüber.

Stellen: `hub/homepilot/api/routes/family.py`, `hub/homepilot/core/erinnerungen.py`, `hub/homepilot/core/livekarten.py`, `app/src/screens/DashboardScreen.tsx`, `hub/tests/test_family.py`, `hub/tests/test_erinnerungen.py`

### 607. Die Heimweg-Karte weiss nichts vom Haus - ihr Textfeld ist immer leer ✓ erledigt

*Befund:* `start_payload` schickt `content-state: {"text": ""}`
(`liveaktivitaet.py:668`), und das Widget zeichnet ohnehin nur den festen
Satz («… im Schnellzugriff», `index.swift:720`) - `ContentState.text`
wird auf keiner Seite je gefüllt oder gelesen. Dabei entsteht die Karte
300 m vor dem Haus, und der Hub weiss in diesem Moment, was man vor der
Türe wissen will: ob die Anlage scharf ist (Eingangsverzögerung!), ob
jemand zuhause ist, ob Licht brennt. Vorschlag: beim Start den Text aus
dem Hauszustand füllen - rein: `heimweg_text(alarm_state, anwesende,
lichter)` → «Alarm scharf · Livia ist zuhause» oder «Niemand zuhause · 2
Lichter an» (Quellen wie `/api/glance`); im Widget die Zeile aus
`context.state.text` mit Rückfall auf den heutigen Satz. Nähe: 127
(Alarm im Widget), 487 (Eingangsverzögerung als Ton). Stellen:
`hub/homepilot/core/liveaktivitaet.py`, `hub/tests/test_liveaktivitaet.py`,
`app/targets/widget/index.swift`. Aufwand: klein · Hub + App
(TestFlight-Build).

`heimweg_text(alarm_state, anwesende, lichter)` (rein): «Alarm scharf ·
Livia ist zuhause», «Niemand zuhause · 2 Lichter an»; Alarm nur bei
scharf/scharfschaltend/ausgelöst, Licht nur bei > 0, Anwesenheit immer.
`_haus_text(hub)` holt Alarmanlage (nicht Brand), Personen-Zonen auf
`home` und Lichter - dieselben Quellen wie `/api/glance`; `start_payload`
bekommt `text=`, einmal je Runde gerechnet. Widget: `TuerAktivitaet` zeigt
`context.state.text`, bei leerem Feld den alten Satz. Der Alert-Text des
Start-Pushes bleibt der alte. Braucht einen TestFlight-Build.

Stellen: `hub/homepilot/core/liveaktivitaet.py`, `hub/tests/test_liveaktivitaet.py`, `app/targets/widget/index.swift`

### 608. Die Uhr sieht, dass die Anlage unscharf ist, kann sie aber nicht scharf schalten ✓ erledigt

*Befund:* `BlickView` zeigt «Alarm unscharf»
(`targets/watch/App.swift:82`) - und das war's. Die Uhr hat Türe (mit
Rückfrage) und Timer, aber keinen Griff für die Anlage; Widget und
Android Auto haben seit 486 den Knopf «Scharf» (`POST /api/alarm/arm
{mode: 'ausser_haus'}`). Beim Rausgehen mit vollen Händen - genau die
Situation, für die die Uhr laut ihrem Kopfkommentar da ist - bleibt nur
das Telefon. Vorschlag: unter der Alarm-Zeile ein Knopf «Scharf
schalten», nur bei `unscharf`, mit derselben Bestätigung wie die Türe
und derselben Regel wie 486 (nur die harmlose Richtung, nie unscharf);
die Antwort «offene Fenster» (400) als Zeile anzeigen statt verschlucken.
Nähe: 486 nennt Widget und Knopfwand, nicht die Uhr; 405 gilt als
«nicht umgesetzt», die App existiert inzwischen. Stellen:
`app/targets/watch/App.swift`, `app/targets/watch/HubClient.swift`.
Aufwand: klein · App (Swift, TestFlight).

`HubClient.alarmScharf` → `POST /api/alarm/arm {mode: 'ausser_haus'}` ohne
`force`; die Antwort (`ok`, `open`, `offline`, `battery`) ergibt die Zeile
«Offen: Küche, Bad» bzw. «Stumm: Flur» - der Hub antwortet bei offenen
Fenstern mit 200 und `ok: false`, nicht mit 400, wie der Punkt vermutete.
`BlickView` zeigt bei `unscharf` den Knopf «Scharf schalten» mit
`confirmationDialog` wie die Türe, danach den Hinweis in Orange und lädt
den Blick neu. Nur diese Richtung, nie unscharf (Regel aus 486). Braucht
einen TestFlight-Build.

Stellen: `app/targets/watch/App.swift`, `app/targets/watch/HubClient.swift`

### 609. Grün ist als Schrift unlesbar - «An», «Scharf», «Online» stehen in der Symbolfarbe ✓ erledigt

*Befund:* Punkt 442/444 hat für Orange die Regel «Symbole nehmen
`warn`, Text nimmt `warnInk`» eingeführt. Für Grün gibt es kein
Gegenstück: `on` steht an 31 Stellen als Schriftfarbe - der grosse Wert
der Schalterkachel (`entity/teile.tsx:39`, 26 pt fett), «Scharf · …»
(`AlarmScreen.tsx:178`), Erfolgszeilen in Login, Einstellungen, Gute
Nacht, Kontoblatt. Nachgerechnet mit `lib/kontrast.ts`: 1,71:1 im Hellen,
1,69:1 in Sand - unter jeder Schwelle, auch der 3:1 für grosse Schrift;
der Kontrasttest prüft `accent` und `danger` als Text, `on` nie. Dasselbe
Muster bei Weiss auf gefüllten Knöpfen: fest `'#FFFFFF'` auf `accent`
ergibt 2,69 (dunkel) und 2,72 (Mitternacht), auf `on`/`warn` («Geöffnet»,
«Bewegung», «Offen») 1,5–2,7 überall - und kein Test misst es.
Vorschlag: `onInk` in alle fünf Paletten plus Tokens `onAccent`/
`onSignal` für Schrift auf Flächen, je Palette so gewählt, dass 4,5:1
steht; zwei Testfälle in `kontrast.test.ts`; die 31 und die neun Stellen
umstellen, Zustandspunkt und Symbole bleiben bei `on`. Nähe: 442/444
lösten es für Orange, 366 für Weiss auf dem Verlauf. Stellen:
`app/src/theme.tsx`, `app/src/lib/kontrast.test.ts`,
`app/src/components/entity/teile.tsx`, `app/src/components/entity/stil.ts`.
Aufwand: klein · App.

Nachgerechnet mit `lib/kontrast.ts`: `on` als Text 1,71:1 im Hellen, 1,69
in Sand; fest `'#FFFFFF'` auf dem hellen Akzent der dunklen Bilder
2,69/2,72, auf Grün und Orange 1,5–2,7 in jeder Palette. Alle fünf
Paletten haben jetzt `onInk` (das Gegenstück zu `warnInk`), `onAccent`
(Schrift auf Akzent **und** Rot - Weiss im Hellen/Sand, Panel-Tinte in
Dunkel/Pink/Mitternacht) und `onSignal` (Schrift auf Grün und Orange,
überall Tinte). Rot bekommt `onAccent`, nicht `onSignal` - im Hellen
erreicht auf Rot weder Weiss (3,9) noch Tinte (3,4) die 4,5; Weiss ist die
bessere Antwort, der Test hält dort 3:1 (grosse, fette Schrift) fest. Die
Pille entscheidet zentral (`pillSchrift`, rein). 217 Farbzeilen in 67
Dateien getauscht; Zustandspunkt, Ein-Symbole und Weiss auf Bildern
bleiben. `kontrast.test.ts` prüft alle drei Tokens über alle fünf
Erscheinungsbilder; das Musterblatt zeigt eine Reihe «Schrift auf
Flächen». Nicht angefasst: `RecipeBook.actionButtonText` (derselbe Stil
auf drei Flächen) und `RoomCard.szeneText` (auf Bild und Akzent zugleich).

Stellen: `app/src/theme.tsx`, `app/src/lib/kontrast.test.ts`, `app/src/components/entity/teile.tsx`, `app/src/components/entity/stil.ts`, `app/src/components/Musterblatt.tsx`, dazu je eine Farbzeile in 62 weiteren Dateien

### 610. Am Wandpanel wächst nur die Lichtkachel - alle anderen Kacheln bleiben in Telefonschrift ✓ erledigt

*Befund:* Punkt 445 hat `typFuer(panel)`/`useTyp()`
gebaut; benutzt wird es genau einmal (`EntityCard.tsx:277`). `CardFooter`
- die Fusszeile jeder Schalter-, Sensor-, Storen-, Schloss- und
Boxenkachel - nimmt das statische `type.cardTitle` (`Card.tsx:219`),
`RoomCard` schreibt fest 21/13 (`:293, 369`), die Begrüssung fest 34/24
(`TopStrip.tsx:1599`), und selbst in der Kachel, der `typ` übergeben
wird, bleiben `detail` (12), `szeneName` (20), `pillText` (13) fest
(`entity/stil.ts:481ff`). Ergebnis an der Wand: Lichtname 19 pt neben
Schaltername 16 pt. Die Probe misst nur `theme: 'dark'` ohne Panel
(`probe.mjs:46, 89`). Vorschlag: `useTyp()` in `Card`, `RoomCard`,
`Kennzahl`, `TopStrip` durchziehen, die festen Zahlen in `stil.ts` an
`typ` hängen, `Typmass` um `detail` und `chip` erweitern; in `probe.mjs`
eine dritte Grösse «Wandpanel» mit `panel: true`, die misst, dass
Kachelname und Fusszeile dort dieselbe Höhe haben wie die Lichtkachel.
Nähe: 445 erledigte eine Kachelart und hinterliess die Ungleichheit.
Stellen: `app/src/components/Card.tsx`, `app/src/components/entity/stil.ts`,
`app/src/components/RoomCard.tsx`, `scripts/probe.mjs`. Aufwand:
mittel · App.

`useTyp()` zieht durch `CardFooter`, `Kennzahl`, `RoomCard`, `TopStrip`
(Begrüssungskarte), die Gerätekörper und Pillen und die Begrüssung der
Startseite. `Typmass` kennt `detail` 12, `chip` 13, `sceneName` 20,
`roomTitle` 21; die festen Zahlen in `entity/stil.ts` und `RoomCard`
hängen daran. Die Browser-Probe hat die dritte Grösse «Wandpanel» (`panel:
true` in `homepilot.settings`) und misst: Lichtname 19 > 16, Storenname =
Lichtname, Fusszeile der Store = Fusszeile des Lichts (Lauf bestanden).
`medien.tsx` und `anpassen.tsx` rufen `makeStyles(colors)` weiterhin ohne
`typ` - ihre Chips bleiben am Panel in Telefonschrift.

Stellen: `app/src/theme.tsx`, `app/src/components/Card.tsx`, `Kennzahl.tsx`, `RoomCard.tsx`, `TopStrip.tsx`, `entity/stil.ts`, `entity/teile.tsx`, `entity/koerper.tsx`, `app/src/screens/dashboard/stile.ts`, `scripts/probe.mjs`

### 611. Zwei Symbolwörterbücher für dieselbe Geräteart - im Grundriss ist der Bewegungsmelder ein Radioknopf und der Feuchtefühler ein Thermometer ✓ erledigt

*Befund:* `lib/symbole.ts` (294) regelt Handlungen, nicht
Gerätearten. Dafür gibt es zwei Tabellen, die einander widersprechen:
`KIND_ICONS` in `RoomTile.tsx:21` (`sensor` → Thermometer, `binary_sensor`
→ `radio-button-on-outline`) und `deviceKindIcon` in `geraeteart.ts:172`
(`sensor` → Tachometer, `binary_sensor` nach `device_class`: Flamme,
Wasser, Türe, Fenster, Männchen), dessen Docstring «dasselbe Vokabular
wie die Kacheln» verspricht. Grundriss und Übersicht nehmen die erste,
Ablauf- und Szeneneditor die zweite; keine kennt die Einheit eines
`sensor` - Feuchte, Leistung, CO₂, Helligkeit sehen überall gleich aus,
ausgerechnet am Wandpanel-Grundriss. Vorschlag: `KIND_ICONS` löschen,
`deviceKindIcon` zur einzigen Quelle machen und um `sensor` nach
`device_class`/`unit` erweitern (`%` → Wasser, `W`/`kWh` → Blitz, `lx` →
Sonne, `ppm` → Blatt, `°C` → Thermometer); der Symboltest liest sie mit,
das Musterblatt bekommt eine Reihe «Gerätearten». Nähe: 294, 526, 446.
Stellen: `app/src/lib/geraeteart.ts`, `app/src/components/RoomTile.tsx`,
`app/src/components/Grundriss.tsx`, `app/src/lib/symbole.test.ts`.
Aufwand: klein · App.

`KIND_ICONS` in `RoomTile.tsx` ist gelöscht; `deviceKindIcon` ist die
einzige Quelle, liefert `Symbolname` statt `string` und kennt für
`sensor` Geräteklasse und Einheit mit demselben Schlüssel wie das Wort
(Thermometer, Wasser, Blitz, Sonne, Blatt, Batterie; `co2`/`ppm`
bekommen das Wort «CO₂-Fühler»). Grundriss und Übersicht nehmen sie.
`geraeteartMuster()` (rein) zählt je Art ein Muster auf - daraus die
Reihe «Gerätearten» im Musterblatt, und `symbole.test.ts` prüft diese
Sinnbilder gegen `GLEICHBEDEUTEND` wie jeden Knopf.

Stellen: `app/src/lib/geraeteart.ts`, `app/src/lib/symbole.test.ts`, `app/src/components/RoomTile.tsx`, `Grundriss.tsx`, `Musterblatt.tsx`, `app/src/screens/OverviewScreen.tsx`

### 612. «Bewegung» trägt vier Farben - rot auf der Kamerawand, orange auf der Kamerakachel, grün auf der Raumkachel, weiss im Raumkopf ✓ erledigt

*Befund:* Dieselbe
Auskunft, vier Signale: `Kamerawand.tsx:157` füllt das Männchen fest mit
`#E5484D` (Rot = Alarm), die Kamerakachel zeigt `Pill «Bewegung»
tone={colors.warn} solid` (`EntityCard.tsx:913`), die Raumkachel ein
grünes Männchen auf `onSoft` (`RoomCard.tsx:191`), der Raumkopf ein
weisses auf `surfaceSoft` (`dashboard/stile.ts:536`). 444 hat
argumentiert, Rot müsse für «jetzt aufstehen» reserviert bleiben - die
Kamerawand verwendet es für jede Katze im Garten. Vorschlag: eine
Funktion `bewegungsSignal(colors)` in `lib/bewegung.ts` (rein) für Farbe
und Grundfläche des Männchens, überall dieselbe, nach der Regel der
Raumkachel; Kamerawand und Kamerakachel darauf umstellen, die Pille wird
zum Männchen mit Wort; ein Quellen-Test wie `symbole.test.ts`. Nähe: 444,
578, 71. Stellen: `app/src/lib/bewegung.ts`,
`app/src/components/Kamerawand.tsx`, `app/src/components/EntityCard.tsx`,
`app/src/screens/dashboard/stile.ts`. Aufwand: klein · App.

`bewegungsSignal(colors)` in `lib/bewegung.ts` (rein) liefert Farbe (`on`)
und Grund (`onSoft`) nach der Regel der Raumkachel - «hier ist gerade
etwas», nicht «Gefahr». Kamerawand (vorher fest `#E5484D`), Raumkopf
(vorher weiss auf `surfaceSoft`) und Raumkachel holen sie dort; die
orange Pille auf der Kamerakachel ist zur `Bewegungsmarke` geworden
(Männchen mit Wort). Ein Quellen-Test liest alle `.tsx` und verlangt, dass
jede Datei mit einem `walk`-Zeichen `bewegungsSignal(` aufruft und kein
fester Farbwert am Männchen steht.

Stellen: `app/src/lib/bewegung.ts`, `app/src/components/Kamerawand.tsx`, `RoomCard.tsx`, `entity/teile.tsx`, `entity/stil.ts`, `EntityCard.tsx`, `app/src/screens/dashboard/stile.ts`

### 613. Der Ein/Aus-Knopf ist 34 Punkte gross, der Stift 32, die Garstufe 30 - und niemand misst die Trefffläche ✓ erledigt

*Befund:* `PowerButton` 34×34 ohne
`hitSlop` (`Card.tsx:227`), `editButton` 32, `kameraRund` 32, `grillStep`
30 (`entity/stil.ts`), die Zeitraum-Chips im Verlauf nackte `Text` mit
`onPress`, rund 19 Punkte hoch, ohne Rolle (`HistoryChart.tsx:234`).
Apple verlangt 44×44, WCAG 2.5.8 mindestens 24. Der Ein/Aus-Knopf ist die
meistgedrückte Fläche im Haus - wer daneben tippt, tippt auf die Kachel,
und die öffnet je nach Bildschirm den Verlauf. `hitSlop` steht 143-mal im
Code, jede Stelle nach Gefühl; die Probe misst Überlauf, Blattstand,
Lauftext, Kachelhöhen - keine Trefffläche. Vorschlag: `theme.treffer =
{mindest: 44}`, in `Card.tsx` ein `hitSlop` aus `(44 − 34)/2`, dasselbe
für die drei anderen; die Verlaufs-Chips zu `Pressable` mit Rolle; in
`probe.mjs` eine Messung «keine Trefffläche unter 44 Punkten» über alle
`[role=button|switch|tab]`, Ausnahmen benannt - dieselbe Bauart wie
`messeUeberlauf`. Nähe: 189 (Kochmodus-Blättern), 282 (Langdrücken), 440
(Modus für draussen). Stellen: `app/src/theme.tsx`,
`app/src/components/Card.tsx`, `app/src/components/entity/stil.ts`,
`app/src/components/HistoryChart.tsx`, `scripts/probe.mjs`. Aufwand:
klein · App.

`theme.treffer = {mindest: 44}` und `trefferRand(groesse)` (rein).
Wichtigster Befund beim Bauen: **`hitSlop` wirkt im Browser nicht** -
react-native-web kennt es an `Pressable` nicht, und am Wandpanel läuft
der Browser. Deshalb wächst der Ein/Aus-Knopf als Kasten auf 44
(negativer Rand um den 34er-Ring, gleicher Platz in der Zeile) statt per
`hitSlop`. Die Zeitraum-Chips im Verlauf sind `Pressable` mit Rolle,
Zustand und 28 Punkt Höhe; `grillStep` war toter Stil. `probe.mjs` misst
alle `button/switch/tab`-Flächen auf Startseite und im Zimmer: kein neuer
Knopf unter 24 (WCAG), keiner unter 44 ohne benannte Ausnahme
(`TREFFER_AUSNAHMEN`: Chips, Steuerkreuz, Farbpunkte), und jeder
Ein/Aus-Knopf misst 44. Was beim ersten Lauf schon unter 24 lag, steht als
Schuld mit Namen in `TREFFER_SCHULD` (Kopfzeilen-Symbole 16×17, Kalender-,
Warn- und Klimazeilen 14–19) - nicht in Ordnung, aber ausserhalb dieser
Runde; jede neue kleine Fläche wird rot.

Stellen: `app/src/theme.tsx`, `app/src/lib/trefferrand.test.ts`, `app/src/components/Card.tsx`, `HistoryChart.tsx`, `entity/koerper.tsx`, `entity/stil.ts`, `scripts/probe.mjs`

### 614. Die Anlage schaltet scharf, obwohl die Haustür nicht abgeschlossen ist ✓ erledigt

*Befund:* Die Bereitschaftsprüfung beim Scharfschalten kennt
nur «offen» und «blind» (`alarm.py:389-412`); beim Schloss zählt
ausdrücklich nur der Türsensor, nicht der Riegel (`alarm_rules.py:594`,
`sensor_open`). Eine zugezogene, aber unverschlossene Nuki-Tür geht ohne
Wort durch - bei «Abwesend» ist das Haus dann geschützt wie ohne Schloss.
`goodnight.py:38` kennt `unlocked_locks()` schon, nur der Gute-Nacht-Knopf
nutzt es. Vorschlag: `arm()` prüft zusätzlich `unlocked_locks()` (nach
`alarm_rules.py` ziehen) und gibt bei Abwesend/Ferien eine dritte Antwort
`reason: "unverschlossen"` mit den Türen zurück; in der App neben
«Trotzdem scharf» ein Knopf «Abschliessen und scharf», der erst `lock`
schickt, auf `locked` wartet und dann nochmals `arm()` ruft. Beim
Nachtmodus nur ein Hinweis - nachts geht man nochmals raus. Nähe: 112
(Kontakte, nicht Riegel), 483 (anderer Zeitpunkt), 126 (Anzeige).
Stellen: `hub/homepilot/integrations/alarm.py`,
`hub/homepilot/integrations/alarm_rules.py`, `hub/homepilot/core/goodnight.py`,
`app/src/screens/AlarmScreen.tsx`. Aufwand: klein · Hub + App.

`arm()` prüft jetzt zusätzlich die unverschlossenen Türen
(`unverschlossen()` in `alarm_rules.py`, das `unlocked_locks` aus
`core/goodnight.py` weiterreicht - die Funktion bleibt im Kern, weil der
Kern nichts aus den Integrationen importiert). Bei Abwesend/Ferien die
dritte Antwort `reason: "unverschlossen"` mit `unlocked: [{entity_id,
label}]`; ein offenes Fenster geht weiterhin vor. Nachts kein Veto, nur
ein Hinweis in Antwort und Verlauf («Nacht scharf geschaltet - nicht
abgeschlossen: Haustüre») - nachts geht man nochmals raus. Bei einer Zone
keine Prüfung: Ein Schloss hat keine Zone. In der App steht über
«Trotzdem scharf» der Knopf «Abschliessen und scharf»: `lock` an jede
Türe, bis zu 30 s nachsehen, bis jede wirklich «locked» meldet, dann
nochmals `arm()` ohne `force`.

Stellen: `hub/homepilot/integrations/alarm.py`, `hub/homepilot/integrations/alarm_rules.py`, `hub/tests/test_alarm_riegel.py`, `app/src/lib/alarmriegel.ts`, `app/src/screens/AlarmScreen.tsx`

### 615. Bei Feuer nachts löst die Flucht die Einbruchmeldeanlage aus ✓ erledigt

*Befund:* Brandmeldeanlage und Alarmanlage kennen einander nicht: `brand.py`
erwähnt die Alarmanlage nirgends, `alarm.py:727-790` kennt als Ausnahmen
nur Sauger und Haustier. Schlägt um drei Uhr ein Rauchmelder an, während
«Nacht» scharf ist, weckt die Brandanlage alle mit Durchsage und Licht
(`brandmelder.py:44`) - und die erste Person im Flur löst über den
Bewegungsmelder den Einbruchalarm samt Sirene und Eskalation aus
(`alarm.py:951`). Mit `unlock_doors: true` öffnet die Brandanlage sogar
Türen, deren Türsensor Alarmsensor ist. Vorschlag: ein Brand-Alarm setzt
die Alarmanlage in einen Zustand «Brand» (analog `VERDACHT`): keine
Auslösung, laufende Eskalation abbrechen, Sirene aus, Verlaufseintrag
«wegen Brandalarm ausgesetzt»; bei Entwarnung zurück in den vorigen
Modus ohne Bereitschaftsprüfung (wie `_rearm`). Bei «Abwesend» bleibt der
Einbruchweg offen - nur Nacht und Zuhause werden ausgesetzt. Nähe: 543
schaltet Licht, Storen, Türen; 488/489 sind andere Ausnahmen. Stellen:
`hub/homepilot/integrations/alarm.py`, `hub/homepilot/integrations/brand.py`,
`hub/homepilot/integrations/alarm_rules.py`. Aufwand: mittel · Hub.

Die Alarmanlage hört jetzt auf `fire` und das neue Gegenstück
`fire_cleared`, das `brand.py` bei der Entwarnung sendet. Ein Brandalarm
setzt sie in den Zustand `brand` (analog `VERDACHT`): keine Auslösung,
laufende Fristen und die Eskalation abgebrochen, Piepser und Sirenen aus -
Letzteres nebenher als Task, damit eine hängende Sirene die Brand-Push
nicht aufhält. Verlaufseintrag «Wegen Brandalarm ausgesetzt (Rauchmelder
Flur)». Bei der Entwarnung zurück in den gemerkten Modus ohne
Bereitschaftsprüfung, wie `_rearm`; wer derweil entschärft hat, bleibt
unscharf. Nur, wenn jemand da ist (`brand_setzt_aus`: Nacht und eigene
Modi); bei Abwesend/Ferien bleibt der Einbruchweg offen. In `brand.py`
geht `fire` jetzt *vor* der Nachricht hinaus, weil die bis zu vier
Sekunden aufs Kamerabild wartet und die Durchsage bis dahin schon
jemanden in den Flur schickt.

Stellen: `hub/homepilot/integrations/alarm.py`, `hub/homepilot/integrations/alarm_rules.py`, `hub/homepilot/integrations/brand.py`, `hub/tests/test_alarm_brand.py`, `app/src/screens/AlarmScreen.tsx`

### 616. Der Hub weiss, dass die Tür aufging - nicht, wer sie aufgeschlossen hat ✓ erledigt

*Befund:* `nuki.py:170-195` liest nur `/smartlock` (Zustand, Batterie,
Türsensor). Die Nuki-Web-API führt daneben `/smartlock/{id}/log` mit
`trigger` (Keypad, Fingerprint, App, Auto-Unlock, Knopf) und `name` des
Berechtigten; nichts davon kommt an. Das Zugriffsprotokoll hält nur
App-Befehle fest, die Kachel sagt «Aufgeschlossen» ohne Wer und
Seit-wann (`entity/koerper.tsx:70`). Ein Kind mit Keypad-Code kommt heim,
und das Haus erfährt es nur über das Telefon, das es nicht hat.
Vorschlag: beim Poll das Log ab dem letzten gesehenen Eintrag holen
(rein: `log_eintraege(payload, seit)`), als `last_unlock: {by, via, at}`
in den Zustand und als Bus-Ereignis `door_unlocked` - damit «wenn Livia
per Code aufschliesst» ein Auslöser wird und der Heimgruss (259) auch
ohne Telefon spielt; die Kachel zeigt «Aufgeschlossen · Livia (Code) ·
15:42»; Kategorie `door`, je Person abschaltbar. Nähe: 199 und 194–203
gehen übers Telefon, 499 zählt App-Befehle. Stellen:
`hub/homepilot/integrations/nuki.py`, `hub/homepilot/core/pushziel.py`,
`hub/homepilot/core/automation.py`, `app/src/components/entity/koerper.tsx`.
Aufwand: mittel · Hub + App.

`nuki.py` liest beim Poll zusätzlich `/smartlock/{id}/log?limit=20` ab dem
zuletzt gesehenen Eintrag (rein: `log_eintraege(payload, seit)`,
`unlock_satz`). Beim ersten Lesen wird nur der Anfang gesetzt - nach einem
Neustart kommt nicht die Türe von gestern. Nur geglückte
Aufschliess-Aktionen zählen. Jeder neue Eintrag landet als `last_unlock:
{by, via, at}` im Zustand, als Bus-Ereignis `door_unlocked` und als Push
der neuen Kategorie `door` (Gruppe Sicherheit, leise, je Person
abschaltbar). Der Heimgruss spielt, wenn per Code, Fingerabdruck oder
Auto-Unlock aufgeschlossen wurde - mit `zonenkennung(by)` wie beim
Geofence; Knopf und App-Öffnen von innen sind kein Heimkommen. Die Kachel
zeigt unter «Aufgeschlossen» die Zeile «Livia (Code) · 15:42». Was noch
fehlt: ein Editor-Auslöser, der auf `door_unlocked` hört (Felder
`entity_id`, `by`, `via`); der Zustands-Auslöser kann `last_unlock` nur
grob sehen. Die Codes `source`/`autoUnlock` folgen der Nuki-Web-API-
Beschreibung und wären am echten Keypad einmal gegenzuprüfen.

Stellen: `hub/homepilot/integrations/nuki.py`, `hub/homepilot/core/push.py`, `hub/homepilot/core/pushbeispiel.py`, `hub/homepilot/core/pushziel.py`, `hub/tests/test_nuki_protokoll.py`, `app/src/lib/schlossprotokoll.ts`, `app/src/components/entity/koerper.tsx`

### 617. Die Kamera erkennt das Paket, das Haus sagt es niemandem ✓ erledigt

*Befund:* Protect meldet `package` als eigene Erkennung; der Hub führt
`detected_package`/`last_package` (`unifi_protect.py:245`). Genutzt wird
das nur als möglicher Ablauf-Auslöser; eine Push gibt es nicht, der
Wächter hört nur Klingeln und Baby-Schreien, die Kamera-Push der
Alarmanlage kommt nur bei scharfer Anlage und nur bei Bewegung, die
Vorlagen bieten nur «Person erkannt» (`vorlagen.ts:1073`). Vorschlag: wie
`_pruefe_weinen` ein `_pruefe_paket`: Wechsel off → on → Push «Paket vor
der Haustür» mit Bild, Kategorie `package`, Sperrfrist 10 min je Kamera;
dazu der Alltagsteil: Merker «Paket seit 14:12 draussen», und wenn es bis
20 Uhr weder von einer Person-Erkennung abgelöst wurde noch jemand
heimgekommen ist, «Das Paket liegt noch draussen». Nähe: 329–336
(Kamerabild in der Alarm-Nachricht), 578 (Erkennung bleibt hängen),
Einmal-Türlink für den Boten. Stellen: `hub/homepilot/core/watchdog.py`,
`hub/homepilot/core/watchrules.py`, `hub/homepilot/core/pushziel.py`,
`hub/homepilot/core/notifyrules.py`. Aufwand: klein · Hub.

`_pruefe_paket` neben `_pruefe_weinen`: Flanke `detected_package` off → on
meldet «Paket vor der Haustüre» (Kategorie `package`, Gruppe Haus, Ziel
Kamera im Vollbild, Verfall 1 h) mit dem Bild der Kamera - ohne auf eine
Person zu warten, das Paket ist das Motiv; Sperrfrist 10 min je Kamera.
Alltagsteil in `hub.data` (`paket_draussen`): vermerkt, bis an derselben
Kamera eine Person erkannt wird oder «Jemand zuhause» off → on geht; liegt
es zur Stunde der Regel (Vorgabe 20 Uhr) noch da, einmal «Das Paket liegt
noch draussen - seit 14:12» (nur Pakete von heute).

Stellen: `hub/homepilot/core/watchdog.py`, `hub/homepilot/core/watchrules.py`, `hub/homepilot/core/push.py`, `hub/homepilot/core/pushziel.py`, `hub/homepilot/core/notifyrules.py`, `hub/tests/test_paket.py`

### 618. Die Klingel-Push kommt ohne Bild, obwohl der Hub die Kamera dazu schon anwirft ✓ erledigt

*Befund:* `_melde_klingeln` (`watchdog.py:354`) schickt «Jemand
steht vor der Türe.» ohne `image`; `_notify` hat den Parameter gar nicht
(`:2797`). Drei Zeilen weiter startet `_waerme_livebild` über
`kamera.camera_for()` den Strom genau dieser Kamera. Die Alarmanlage
(`alarm.py:948`, `_snapshot_url`) und der Ablauf-Schritt hängen längst
ein Bild an. Wer unterwegs die Push liest, sieht erst nach dem Tipp und
4–8 s Vorlauf, wer da steht. Vorschlag: `_snapshot_url` aus `alarm.py`
nach `core/kamera.py` verschieben, `_notify` bekommt `image`,
`_melde_klingeln` hängt den Schnappschuss der Klingel-Kamera an - mit
derselben Frist wie beim Alarm (4 s; kommt nichts, geht die Push ohne
Bild, aber nicht später); dasselbe Bild in den Posteingang, damit «wer
hat um 14:02 geklingelt» am Abend beantwortbar ist. Nähe: 215, 506, 518,
519 - das Bild in der Klingel-Push selbst fehlt überall. Stellen:
`hub/homepilot/core/watchdog.py`, `hub/homepilot/core/kamera.py`,
`hub/homepilot/integrations/alarm.py`, `hub/homepilot/core/pushverlauf.py`.
Aufwand: klein · Hub.

`_melde_klingeln` hängt jetzt das Bild der Kamera an, die zur Klingel
gehört (`_klingel_kamera`, dieselbe Wahl wie beim Vorwärmen des
Live-Bilds - die Push und das Vollbild nach dem Tipp zeigen dieselbe
Kamera). Geholt wird über `personenbild.bild_adresse`, den gemeinsamen
Weg von Alarm, Ablauf und Paket - das Verschieben von `_snapshot_url`
aus `alarm.py` war damit nicht mehr nötig. Die Push wartet **nicht** auf
die Kamera: Der erste Wurf hielt sie bis zu 4 s auf, gewünscht war
«Push sofort, Bild hinterher». `bild_adresse(..., sofort=True)`
reserviert die Adresse auch bei einer Kamera ohne Personenerkennung und
reicht das Standbild nach (`_einmal_nachreichen`, höchstens
`KLINGEL_BILD_WARTEZEIT` = 10 s, unter `snapshots.GEDULD`); kommt
keines, wird der Platz leer gefüllt und das Telefon zeigt die Nachricht
ohne Bild. Der Bus erfährt vom
Klingeln weiter vor dem Bild. `_notify` nimmt `image` mit, auch durch
den Sammeleimer einer laufenden Runde. **Nicht gemacht:** das Bild im
Posteingang - die Adresse lebt nur so lange wie ein Live-Schnappschuss,
das ist Punkt 714.

Stellen: `hub/homepilot/core/watchdog.py`, `hub/homepilot/core/personenbild.py`, `hub/tests/test_klingel.py`

### 619. Wochenplan, Sonntagabend-Ausblick, Wandpanel und Babysitter kennen die Kinderwoche nicht ✓ erledigt

*Befund:* Die Listen `lessons`, `activities` und `gear`
werden ausser auf der Kinderseite und im Packlisten-Push nirgends
gelesen. Der Wochenplan baut seine Tage aus Terminen, Essen, Ämtli,
Aufgaben und Geburtstagen (`FamilyScreen.tsx:2575`), `week_ahead`
bekommt nur events/tasks/chores/contacts (`familie.py:378`), das
Wandpanel-«HEUTE» nur Kalendertermine (`:4005`), und die Babysitter-Seite
weiss nicht, dass Levin um 17:30 Fussball hat (`:1991`). Wer im
Wochenplan «Levin» filtert, sieht weder Fussball noch «Nachmittag frei».
Vorschlag: `wochenliste()`/`heute()` aus `lib/kindseite.ts` in den
Wochenplan einziehen - je Tag die Wöchentlichen jedes Kindes und der
Schulschluss als Zeile «Levin: Schule bis 15:05 · Fussball 17:30»; im Hub
`week_ahead` um `activities` erweitern (nur mit Ort/Zeit, höchstens vier
Zeilen); auf Wandpanel und Babysitter-Seite je Kind den `heuteSatz`.
Nähe: 204, 171, 214 kennen nur Kalender, Ämtli, Routinen. Stellen:
`app/src/screens/FamilyScreen.tsx`, `hub/homepilot/core/familie.py`,
`hub/homepilot/core/watchdog.py`, `app/src/lib/kindseite.ts`. Aufwand:
mittel · Hub + App.

Der Wochenplan zeigt je Tag und Kind «Levin: Schule bis 15:05» bzw.
«Schule bis 11:30 · Nachmittag frei» aus dem Stundenplan (`schulzeileAm`,
mit Zweiwochen-Fächern, ohne Ferien- und Krankheitstage); die
Wöchentlichen je Tag standen seit 621 schon dort, deshalb als eigene
Zeile. Damit die App für jeden Tag der Woche weiss, ob Ferien sind, trägt
`schulferien.lage()` neu `until` und `next_until` - aus «heute Ferien» und
«in 19 Tagen die nächsten» liess sich nicht lesen, ob der Dienstag noch
Ferien ist. Im Hub liefert `familie.kinderwoche()` dem
Sonntagabend-Ausblick «Di: Levin - Fussball 17:30, Sursee · Stefan fährt»
- nur Einträge mit Ort oder Zeit, höchstens vier, Ferienpause (620) und
krank (622) berücksichtigt; eine unbesetzte Fahrt steht als «niemand
fährt» gleich am Termin. Das Wandpanel-«HEUTE» zeigt je Kind den
Heute-Satz, die Babysitter-Seite samt «Als Nachricht weitergeben» die
ausführliche Fassung «Schule bis 15:05 · Fussball 17:30 in Sursee, Stefan
holt».

Stellen: `app/src/lib/kindseite.ts`, `app/src/screens/FamilyScreen.tsx`, `hub/homepilot/core/familie.py`, `hub/homepilot/core/schulferien.py`, `hub/homepilot/core/watchdog.py`, `hub/tests/test_familienlisten.py`, `hub/tests/test_schulferien.py`

### 620. Stundenplan, Packliste und «Heute»-Satz wissen nichts von den Schulferien ✓ erledigt

*Befund:* Der Hub kennt die Luzerner Schulferien
(`core/schulferien.py`, `schulferien.lage()`), und die Kinderseite zeigt
sie. `_check_packliste` (`watchdog.py:1618`) fragt ihn aber nicht:
`packliste.morgen_zeilen` (`packliste.py:38`) rechnet nur Wochentag und
A/B-Woche, also kommt in den Herbstferien und am Auffahrtsabend um 19 Uhr
«Levin braucht morgen: Turnsack». `heuteSatz` (`kindseite.ts:298`) sagt
«Schule 08:20–15:05», und darunter steht «Gerade sind Herbstferien -
keine Schule!» - zwei Sätze, die sich widersprechen. Auch der
Sonntagabend-Ausblick sagt nicht «Montag beginnen die Ferien».
Vorschlag: `morgen_zeilen` bekommt den Ferienstand und lässt Schulsachen
weg; je `gear`/`activities`-Eintrag ein Schalter «auch in den Ferien»
(Fussballtraining läuft oft weiter, Flöte nicht); in der App `heuteSatz`
mit `ferien`-Zustand aufrufen, Wöchentliche ohne den Schalter ausgegraut
«(Ferienpause)»; `week_ahead` mit einer Zeile am Ferienrand. Nähe: 470
(Abläufe), 154 (Feiertag), 453 (Gutscheine). Stellen:
`hub/homepilot/core/packliste.py`, `hub/homepilot/core/watchdog.py`,
`hub/homepilot/core/familie.py`, `app/src/lib/kindseite.ts`. Aufwand:
klein · Hub + App.

`packliste.morgen_zeilen(gear, morgen, ferien)` lässt in den Ferien die
Schulsachen weg; je `gear`-/`activities`-Eintrag gibt es den Schalter
«auch in den Ferien» (Feld `holidays`). In der App nimmt `heuteSatz` eine
`Tageslage` (`{ferien}`): keine Schule, Wöchentliche ohne Schalter fallen
weg («Ferien - heute steht nichts an.»), in der Liste stehen sie blass mit
«Ferienpause»; `morgenPackSatz` ebenso. `familie.ferienrand` setzt «Mo:
Herbstferien beginnen» bzw. «Mo: Schule beginnt wieder» als erste Zeile
des Sonntagabend-Ausblicks. Die App kennt nur den heutigen Ferienstand;
der Hub rechnet am Vorabend genau.

Stellen: `hub/homepilot/core/packliste.py`, `hub/homepilot/core/familie.py`, `hub/homepilot/core/watchdog.py`, `app/src/lib/kindseite.ts`, `app/src/screens/family/kindseite.tsx`

### 621. Ein Termin des Kindes weiss nicht, wer fährt ✓ erledigt

*Befund:* Ein Wöchentliches
trägt Tag, von/bis und einen Ort (`kindseite.tsx:242`), aber keine
Person, die bringt oder holt - die tägliche Familienfrage «wer fährt
Levin nach Sursee?» hat keinen Platz. Der Losfahr-Wecker
(`core/losfahren.py`) liest nur Kalendertermine, obwohl die Aktivitäten
den Ort schon haben. Vorschlag: Chips «bringt»/«holt» (Mitglieder) am
Aktivitäten-Formular; Kinderseite und Wochenplan zeigen «Fussball 17:30 ·
Stefan fährt»; unbesetzte Fahrten stehen im Sonntagabend-Ausblick («Do
Jugi: niemand fährt»); `losfahren.kandidaten` nimmt die heutigen
Aktivitäten mit Ort dazu und schickt «Zeit loszufahren» an die
eingetragene Person, nicht an alle. Nähe: 258 (Losfahr-Wecker nur
Google-Kalender), 158. Stellen: `app/src/screens/family/kindseite.tsx`,
`app/src/lib/kindseite.ts`, `hub/homepilot/core/losfahren.py`,
`hub/homepilot/core/watchdog.py`. Aufwand: mittel · Hub + App.

`activities`-Einträge tragen `bringt` und `holt` (Chips mit der
Personenreihe ohne das Kind). `fahrtSatz` sagt «Stefan fährt» bzw. «Stefan
bringt · Anna holt»; mit Ort, aber ohne Person steht «niemand fährt» dran.
Der Wochenplan zeigt je Tag die Wöchentlichen («Levin: Fussball 17:30 ·
Stefan fährt»), der Personen-Filter kennt Kind und Fahrer.
`familie.unbesetzte_fahrten` bringt «Do Jugi: niemand fährt» in den
Ausblick. `losfahren.aktivitaeten_heute` macht aus den heutigen
Aktivitäten mit Ort bis zu zwei Fahrten - Hinbringen zum Anfang, Abholen
zum Ende -, je mit ihrer Person; der Wecker geht an sie, nicht an alle.

Stellen: `app/src/lib/kindseite.ts`, `app/src/screens/family/kindseite.tsx`, `app/src/screens/FamilyScreen.tsx`, `hub/homepilot/core/losfahren.py`, `hub/homepilot/core/familie.py`, `hub/homepilot/core/watchdog.py`

### 622. Ein krankes Kind kennt der Hub nicht ✓ erledigt

*Befund:* Es gibt keinen Zustand
«krank». Ist Levin mit Fieber im Bett, sagt der «Heute»-Satz «Schule
08:20–15:05», um 19 Uhr kommt «Levin braucht morgen: Turnsack», sein
Ämtli wird rot überfällig und steht am Wandpanel unter «ÄMTLI HEUTE»
(`FamilyScreen.tsx:4025`), und die Nummer der Schule für die
Absenzmeldung sucht man in den Kontakten - obwohl die Rolle «Schule/Hort»
existiert (`familie.ts:19`). Vorschlag: ein Knopf «Heute krank» auf der
Kinderseite (Feld `sick_until` am Mitglied). Solange er gilt: Kontakte
mit Rolle Schule/Hort ganz oben mit Anruf-Knopf «abmelden», kein
Schul-Satz, kein Packlisten-Push und kein Losfahr-Wecker für dieses Kind,
fällige Ämtli mit `rotate()` (`chores.py:94`) an den Nächsten
weitergegeben, und im Medikamente-Modul «Kur anlegen» mit dem Kind
vorbelegt. Um Mitternacht des Enddatums ist alles wieder normal. Nähe:
245/497 (Rechte), 214 (Abendroutine), 489 (Wartungsmodus - Alarm).
Stellen: `app/src/screens/family/kindseite.tsx`, `app/src/lib/kindseite.ts`,
`hub/homepilot/core/watchdog.py`, `hub/homepilot/core/packliste.py`.
Aufwand: mittel · Hub + App.

Feld `sick_until` («JJJJ-MM-TT», letzter Krankheitstag) am Eintrag in
`members`. Solange es gilt: Kontakte mit Rolle Schule/Hort oben mit
Anruf-Knopf «abmelden», Heute-Satz «Heute krank - gute Besserung!», keine
Packliste, Chips «Auch morgen», «Wieder gesund», «Kur anlegen» (springt
ins Medikamente-Modul, ohne das Kind vorzubelegen). Fällige Ämtli gehen
beim Krankmelden an den Nächsten der Reihe (`aemtliAbgeben`, dieselbe
Regel wie beim Abhaken; damit steht am Wandpanel der Nächste). Im Hub
liest `familie.krank_heute` dasselbe Feld: Packlisten-Push und
Losfahr-Wecker schweigen für das Kind. Um Mitternacht des Enddatums ist
alles normal.

Stellen: `app/src/lib/kindseite.ts`, `app/src/screens/family/kindseite.tsx`, `app/src/screens/FamilyScreen.tsx`, `hub/homepilot/core/familie.py`, `hub/homepilot/core/packliste.py`, `hub/homepilot/core/losfahren.py`, `hub/homepilot/core/watchdog.py`

### 623. Der Dokumentsafe kennt kein Ablaufdatum ✓ erledigt

*Befund:* Ein Dokument ist Titel
plus Freitext (`family/module.tsx:755`); kein `expires`, keine Person,
keine Erinnerung. Kinderpässe gelten fünf Jahre, ID, Halbtax, Vignette
und Impfungen laufen ab - Gutscheine bekommen zwei Stufen Vorwarnung,
Filter eine Wartungsfrist, Dokumente nichts. Vorschlag: optionales Datum
«gültig bis» und Person je Dokument; der Wächter meldet 60 und 14 Tage
vorher (Kategorie `documents`, Ziel `familie:documents`, abbestellbar), die
Kachel zeigt «1 läuft bald ab», die Kinderseite «Pass gültig bis
03.2027»; Erneuert setzt das Datum neu und hält den Verlauf (Bauart
`maintenance.quittieren`). Nähe: 264/455/457 (nur Gutscheine), Wartung
(nur Geräte). Stellen: `app/src/screens/family/module.tsx`, neu
`hub/homepilot/core/dokumente.py` (rein, testbar),
`hub/homepilot/core/watchdog.py`, `hub/homepilot/core/pushziel.py`.
Aufwand: klein · Hub + App.

Je Dokument optional `expires` (TT.MM.JJJJ, MM.JJJJ = Monatsende, oder
ISO) und `member`. Neu `core/dokumente.py` (rein): `ablauf`, `stufe` (60,
14, Ablauftag), `faellig` mit Marke je Stufe *und* Datum (ein erneuerter
Pass bekommt alle Stufen wieder), `satz`, `erneuern` mit Verlauf (Bauart
`maintenance.quittieren`), `bald`. Der Wächter meldet zur Meldestunde
(Regel `documents`, Ziel `familie:documents`, abbestellbar, Gruppe
Familie, mit Beispieltext). In der App: Kachel «1 läuft bald ab»,
Ablaufendes oben im Safe mit Warnfarbe ab 14 Tagen, Knopf «Erneuert» mit
neuem Datum und Verlauf, Formular mit «gültig bis» und Personen-Chips; die
Kinderseite zeigt «Pass gültig bis 03.2027».

Stellen: `hub/homepilot/core/dokumente.py`, `hub/homepilot/core/watchdog.py`, `hub/homepilot/core/pushziel.py`, `hub/homepilot/core/notifyrules.py`, `app/src/lib/dokumente.ts`, `app/src/screens/family/module.tsx`, `app/src/screens/family/kindseite.tsx`, `app/src/screens/FamilyScreen.tsx`

### 624. Ausserhalb des Zeitfensters heisst es «Ungültiges Token» ✓ erledigt

*Befund:* Das
Zeitfenster `hours` ist «für Kinder gedacht: Licht im eigenen Zimmer ja,
um Mitternacht nicht» (`users.py:346`). Läuft es ab, liefert
`user_for_token` `None` (`server.py:213`), HTTP antwortet 401 «Ungültiges
Token», der WebSocket schliesst mit 4401 - und die App unterscheidet das
nicht von einem widerrufenen Token: Wiederverbindungsschleife, «nicht
verbunden». Das Kind um 20:01 sieht ein kaputtes Haus, nicht
«Feierabend». Vorschlag: `active()` um einen Grund erweitern
(`zugangsgrund()` - rein: `gesperrt`, `abgelaufen`, `fenster_zu bis
07:00`); für Fenster-zu antwortet der Hub 403 mit «Dein Zugang gilt ab
07:00 wieder» und Feld `gilt_ab`, der WebSocket mit 4403; die App zeigt
ein ruhiges Blatt («Gute Nacht - ab 07:00 geht's weiter») und verbindet
erst zum genannten Zeitpunkt neu. Gehört zu 579 (derselbe `onclose`, ein
weiterer Code). Nähe: 245/244 bauten Fenster und Kontoblatt, keiner sagt,
was die App *ausserhalb* zeigt. Stellen: `hub/homepilot/core/users.py`,
`hub/homepilot/api/server.py`, `app/src/hooks/useHub.ts`. Aufwand:
mittel · Hub + App.

`active()` ist jetzt `zugangsgrund() is None`; der Grund kennt `gesperrt`,
`abgelaufen`, `fenster_zu` samt Zeitpunkt aus `naechster_beginn()` (rein:
Wochentage, Fenster über Mitternacht, Ablaufdatum). Nur das Fenster kommt
von selbst zurück, deshalb bekommt nur es eine eigene Antwort: HTTP 403
mit `message`/`grund`/`gilt_ab`, Socket 4403 mit ISO-Zeit im Grund -
beides ohne die Bremse zu füttern. Gesperrt und abgelaufen bleiben 401.
`user_for_token` wurde durch `resolve_token` und `fenster_zu()` ersetzt.
App: fünfter Zustand `paused`, Balken «Gute Nacht - ab 07:00 geht's
weiter», Wiederverbinden erst zur genannten Zeit, gelber statt roter
Punkt; Datum im Satz nur, wenn der Beginn mehr als 24 h entfernt ist.

Stellen: `hub/homepilot/core/users.py`, `hub/homepilot/api/server.py`, `app/src/hooks/useHub.ts`, `app/src/lib/verbindungsstand.ts`, `app/src/api/client.ts`, `app/src/screens/DashboardScreen.tsx`

### 625. Der Verwalter sieht die Geräte der anderen nicht ✓ erledigt

*Befund:* `GET/DELETE
/api/auth/sessions` gelten nur für den eigenen Namen (`routes/auth.py:403`);
`SessionStore.list_for` und `revoke_user` sind aber allgemein
(`sessions.py:174`). In der Benutzerverwaltung gibt es «Token erneuern»
(`UsersScreen.tsx:1358`), aber keine Geräteliste. Verliert Levin sein
Telefon, kann die Besitzerin nur den ganzen Benutzer sperren oder alle
seine Geräte abschiessen - und «hat sich das iPad des Babysitters je
abgemeldet?» beantwortet niemand. Vorschlag: `GET /api/users/{name}/
sessions` und `DELETE …/{sid}` hinter `MANAGE_USERS`; im Benutzer-Detail
eine Klappe «Angemeldete Geräte» («2 Geräte · zuletzt vor 3 Std.»), je
Zeile «Beenden» mit Rückfrage; `lib/konto.ts` (`geraeteZeile`,
`sortiereSitzungen`) wiederverwenden. Nähe: 244 ist ausdrücklich
Selbstverwaltung, 498 räumt Gäste. Stellen:
`hub/homepilot/api/routes/users.py`, `hub/homepilot/core/sessions.py`,
`app/src/screens/UsersScreen.tsx`, `app/src/lib/konto.ts`. Aufwand:
klein · Hub + App.

`GET /api/users/{name}/sessions` und `DELETE /api/users/{name}/sessions/{sid}`
hinter `MANAGE_USERS`; die Kennung muss zur Person gehören. In der
Benutzerverwaltung eine zugeklappte Klappe «Angemeldete Geräte» mit Kopf
«2 Geräte · zuletzt vor 3 Std.» (`konto.geraeteKopf`), je Zeile
«Beenden» mit Rückfrage - dieselben Zeilen wie in «Meine Geräte».

Stellen: `hub/homepilot/api/routes/users.py`, `hub/tests/test_geraete_der_anderen.py`, `app/src/screens/UsersScreen.tsx`, `app/src/lib/konto.ts`

### 626. Eine neue Anmeldung erfährt nur das Log ✓ erledigt

*Befund:* Jede
Passwort-Anmeldung endet in `log.warning(…)` (`routes/auth.py:185, 271`),
abgelehnte Versuche ebenso; eine Sitzung merkt sich Label und Zeit, aber
keine Adresse (`sessions.py:110`); `pushziel.py` kennt keine Kategorie
dafür. Wer sich mit Stefans Passwort auf einem fremden Gerät anmeldet,
wird von niemandem bemerkt - und der Besitzer sieht nicht, dass der
Babysitter-Zugang gerade von einem dritten Gerät kommt. Vorschlag: nach
`sessions.create` eine Push an die Person selbst: «Neues Gerät angemeldet:
iPhone von Anna - warst du das?» mit Knopf «Nicht ich → Gerät abmelden»
(Knopf-Mechanik aus 478); bei Gast- und Kinderkonten zusätzlich an die
Besitzer; wird eine Adresse von der Bremse gesperrt, eine einzige Push «5
falsche Passwörter von 192.168.1.44»; Adresse in die Sitzungszeile;
Kategorie `login` → Ziel `bereich:personen`. Nähe: 499 (offen) will eine
Monatszeile aus dem Zugriffsprotokoll - das zählt Befehle, keine
Anmeldungen. Stellen: `hub/homepilot/api/routes/auth.py`,
`hub/homepilot/core/sessions.py`, `hub/homepilot/core/pushziel.py`,
`app/src/components/KontoBlatt.tsx`. Aufwand: mittel · Hub + App.

Nach jedem `sessions.create` geht im Hintergrund (die Anmeldung wartet
nicht auf Expo) eine Push an die anderen Geräte der Person: «Neues Gerät
angemeldet - ‹iPhone von Anna› hat sich mit deinem Konto angemeldet
(192.168.1.44). Warst du das?» mit Knopf «Nicht ich → Gerät abmelden».
Der Knopf ist eine dritte Knopfart neben Szene und Gerät (`{label,
sitzung, user}`); die App beendet die eigene Sitzung über
`/api/auth/sessions/{sid}`, eine fremde über die Route aus 625. Bei Gast-
und Kinderkonten zusätzlich an die Besitzer mit Ziel `bereich:users`.
Schnappt die Bremse zu: eine einzige Push «10 falsche Passwörter von …» an
die Besitzer. Die Adresse steht in der Sitzung und in der Sitzungszeile.
Kategorie `login` in der Gruppe Sicherheit, Ziel `bereich:account`; sie
steht nicht in `IMMER_DURCH` - in der Ruhezeit landet sie auf dem Zettel.

Stellen: `hub/homepilot/api/routes/auth.py`, `hub/homepilot/core/sessions.py`, `hub/homepilot/core/push.py`, `hub/homepilot/core/pushziel.py`, `hub/homepilot/core/pushbeispiel.py`, `hub/tests/test_anmeldung_meldung.py`, `app/src/lib/pushziel.ts`, `app/src/screens/UsersScreen.tsx`

### 627. Die Ortungspause kennt nur das eigene Telefon ✓ erledigt

*Befund:* «Pausieren ist
Pausieren» steht im Hook, aber `pausiertBis` liegt nur im AsyncStorage
des Geräts (`useOrtung.ts:69, 148`); im Hub gibt es keinen Pausenbegriff.
Folge: Nach zwölf Stunden Stille schickt der Wächter «Meldet sich nicht
mehr - Akku, Flugmodus oder Ortung aus?» an die ganze Familie
(`watchdog.py:1536`, Schalter `silence` standardmässig an), die
Familienseite zeigt «meldet sich nicht», und das zweite eigene Gerät
weiss von der Pause nichts. Vorschlag: `POST /api/presence/{zone}/pause
{bis}` (nur die eigene Zone), Ablage `presence_pause` in `hub.data`;
`merged()` liefert `state: unknown, reason: paused, until`, der Wächter
überspringt Funkstille- und Akku-Meldung für pausierte Zonen,
`personen.aufenthalt` sagt «Ortung pausiert bis 06:00», die Profilzeile
aus 197 liest den Stand vom Hub. Nähe: 197 baute den Schalter nur in der
App; 202/219/220 schlagen bei einer Pause falsch an. Stellen:
`hub/homepilot/integrations/geofence.py`, `hub/homepilot/core/presence.py`,
`hub/homepilot/core/watchdog.py`, `app/src/hooks/useOrtung.ts`. Aufwand:
mittel · Hub + App.

`POST /api/personen/{zone}/pause {until}` (Epoch-Sekunden; `null` hebt
auf; nur die eigene Zone, sonst 403), Ablage `presence_pause`
(`presence.pausen_lesen`/`pause_setzen`, rein). `geofence.merged()`
liefert für eine pausierte Zone `state: unknown, reason: paused, until` -
nicht «weg», sonst hörte «alles aus» darauf. Der Wächter überspringt Akku-
und Funkstille-Meldung (Merker bleiben, damit es nach der Pause kommt),
`personen.aufenthalt` sagt «Ortung pausiert bis 06:00». App: `useOrtung`
meldet Pause, Weiter und Ein/Aus an den Hub und gleicht beim Öffnen den
eigenen Stand mit dem des Hubs ab (`pauseAbgleich`, rein) - so zieht das
zweite Gerät nach. `_update_anyone` liest weiter den rohen Zustand; eine
pausierte Person zählt für «Jemand zuhause» wie zuvor.

Stellen: `hub/homepilot/core/presence.py`, `hub/homepilot/core/personen.py`, `hub/homepilot/integrations/geofence.py`, `hub/homepilot/api/routes/personen.py`, `hub/homepilot/core/watchdog.py`, `app/src/hooks/useOrtung.ts`, `app/src/lib/ortung.ts`, `hub/tests/test_ortungspause.py`

### 628. Wer den Haushalt verlässt, hinterlässt alles ✓ erledigt

*Befund:* `DELETE
/api/users/{name}` ruft nur `hub.users.remove` und schreibt einen
Änderungseintrag (`routes/users.py:426`). Was nach Namen abgelegt ist,
bleibt: `umzug.py:35-49` zählt es selbst auf (`sessions`, `push_devices`,
`push_prefs`, `user_prefs`, `emails`, `person_prefs`, `presence_last`,
`presence_history`), dazu Personenbild und Ämtli-Reihen. Der
Gastspur-Aufräumer (498) nimmt nur abgelaufene Gäste. Zieht die Au-pair
aus, steht sie im Ämtli-Plan weiter «dran» (`chores.py:94 rotate`).
Vorschlag: `core/abschied.py` (rein): aus dem Datenbestand berechnen, was
ein Name berührt, die Listen aus `umzug.py` wiederverwenden; die
Löschroute bekommt `?aemtli_an=<Name>`; die App zeigt vor dem Löschen
«Anna entfernen? 2 Geräte, Bild, 3 Ämtli, 1 Erinnerung» und lässt die
Ämtli übergeben; «Zugang nur einfrieren» als sichtbarer Gegenpol. Nähe:
498 (Gäste), 495 (Gerätenamen), `umzug.py` (Umbenennen per CLI).
Stellen: `hub/homepilot/api/routes/users.py`, `hub/homepilot/core/umzug.py`,
`hub/homepilot/core/personenbilder.py`, `app/src/screens/UsersScreen.tsx`.
Aufwand: mittel · Hub + App.

`core/abschied.py` (rein): `bilanz()` zählt, was ein Name berührt, `satz()`
macht daraus «Anna entfernen? 2 Geräte, Bild, 3 Ämtli, 1 Erinnerung»,
`abschied()` nimmt es aus dem Bestand - Sitzungen, Push-Telefone, Prefs,
E-Mail, Ortungslisten (Listen aus `umzug.py` wiederverwendet), Namen aus
Reihen und Abstimmungen. Ämtli werden übergeben, nicht gelöscht: an
`?aemtli_an=<Name>` oder an den Nächsten in der Reihe. Rezepte und Verlauf
mit `author`/`by` bleiben; Punktekonten fallen weg. `GET
/api/users/{name}/abschied` liefert Bilanz, Satz und mögliche Übernehmer;
das Löschen entfernt zuerst den Benutzer, erst dann den Rest, dazu
Telefone im Push-Dienst und das Personenbild. Die App fragt beim ersten
Tipp auf «Löschen» nach, zeigt den Satz, lässt per Chip übergeben und
nennt «Deaktivieren» als sanfteren Weg.

Stellen: `hub/homepilot/core/abschied.py`, `hub/homepilot/api/routes/users.py`, `hub/tests/test_abschied.py`, `app/src/lib/abschied.ts`, `app/src/screens/UsersScreen.tsx`

### 629. Der Taster weiss, was er auslöst, und die Kachel sagt es nicht ✓ erledigt

*Befund:* Die Tasterkachel zeigt nur «Kurz gedrückt · vor 3 Std.»
(`EntityCard.tsx:1141`). Welcher Druck was tut, steht in den Abläufen als
`trigger.to` (`single`, `double`, `hold` - Wortschatz in
`entwurf.ts:323`), und die Geräteseite zählt sie nur: «in 2 Abläufen»
(`lib/verweise.ts:58`). Wer vor dem Wandtaster im Flur steht, muss die
Abläufe aufmachen, um zu wissen, ob «doppelt» überhaupt belegt ist.
Vorschlag: `verweise.ts` um `tasterBelegung(entityId, automations)`
erweitern (rein, testbar): je Ablauf die Auslöser dieses Tasters lesen,
`to` ins deutsche Wort übersetzen, dazu den Ablaufnamen; die Kachel zeigt
darunter «einmal → Flur an · halten → Alles aus», eine unbelegte Taste
bleibt weg, Tipp öffnet den Ablauf; dieselbe Zeile im Langdruck-Menü.
Nähe: 104 (nur Zählung), 314 (Drücke im Editor), 575. Stellen:
`app/src/lib/verweise.ts`, `app/src/components/EntityCard.tsx`,
`app/src/screens/automations/entwurf.ts`. Aufwand: klein · App.

`tasterBelegung(entityId, automations)` (rein) liest je Ablauf die
`state`-Auslöser des Tasters, übersetzt `to` ins kurze Wort («einmal»,
«doppelt», «halten»; Homematic «kurz»/«lang») und nennt den Ablauf - in
der Reihenfolge von `TASTERDRUECKE`. Ruhende Abläufe zählen nicht, ein
Auslöser ohne `to` steht als «jeder Druck». Die Kachel zeigt darunter
«einmal → Flur an · halten → Alles aus», eine unbelegte Taste bleibt weg;
dieselbe Zeile steht im Langdruck-Menü. Der Tipp führt zu den Abläufen,
nicht direkt in den einen Ablauf - `AutomationsScreen` kennt kein Öffnen
nach Kennung.

Stellen: `app/src/lib/verweise.ts`, `app/src/components/EntityCard.tsx`, `app/src/screens/DashboardScreen.tsx`, `app/src/screens/automations/entwurf.ts`

### 630. Das Einschaltverhalten nach Stromausfall stellt man am Gerät ein - der Hub kennt den Schalter nicht ✓ erledigt

*Befund:* `stromrueckkehr.py:9` sagt selbst:
«Wer den Blitz loswerden will, stellt es am Gerät ein (Hue: Verhalten
bei Stromrückkehr, Homematic: Einschaltwert)». Genau das kann der Hub
nicht: Zigbee2MQTT exponiert `power_on_behavior` (`schreibbare_merkmale`
in `zigbee2mqtt.py:180` sammelt es, `art_und_befehle:260` wirft es weg),
Hue v2 führt `powerup` an jeder Leuchte (`hue.py:219` liest nur
`on`/`dimming`), Homematic hat `POWERUP_…`-Parameter je Kanal.
Vorschlag: ein Befehl `set_power_on` (`previous`, `off`, `on`) in Zigbee,
Hue und Homematic, im Zustand als `power_on`; in der App eine Zeile im
Anpassen-Blatt («Nach Stromausfall: wie vorher / aus / an») und unter
System → Stromausfall ein Knopf «Alle Lampen auf ‹wie vorher› stellen»
mit der Liste derer, die es nicht können. Nähe: 501 und der Auslöser
«Nach Stromausfall» räumen *nachher* auf; das hier verhindert den Blitz
*vorher*. Stellen: `hub/homepilot/integrations/zigbee2mqtt.py`,
`hub/homepilot/integrations/hue.py`, `hub/homepilot/integrations/homematic.py`,
`app/src/components/entity/anpassen.tsx`. Aufwand: mittel · Hub + App.

Ein Befehl `set_power_on {mode: previous|off|on}` in drei Anbindungen, der
Stand als `power_on` im Zustand. Zigbee: `power_on_behavior`, einmal beim
Anlegen per `/get` abgefragt, weil Zigbee2MQTT den Wert sonst nie nennt.
Hue: `powerup` gelesen und geschrieben; «aus» gibt es nur als `custom`.
Homematic: der erste POWERUP-Parameter mit Aufzählung im MASTER-Paramset
(`powerup_parameter`, rein - keine Gerätetyp-Liste), im Hintergrund nach
dem Start gelesen, über `putParamset MASTER` gestellt; ein Wunsch
ausserhalb seiner Aufzählung wird mit ihren Wörtern abgewiesen. App: Zeile
«Nach Stromausfall: Wie vorher / Aus / An» im Anpassen-Blatt; unter
System → Betrieb die Karte `StromausfallCard` mit «Alle Lampen auf ‹wie
vorher› stellen» und der Liste der Lampen, die der Hub nicht einstellen
kann. Die HmIP-Aufzählungsnamen sind beschreibungsgetrieben zugeordnet und
am echten Aktor einmal gegenzuprüfen.

Stellen: `hub/homepilot/integrations/zigbee2mqtt.py`, `hue.py`, `homematic.py`, `homematic_channels.py`, `hub/tests/test_einschaltverhalten.py`, `app/src/lib/einschaltverhalten.ts`, `app/src/components/entity/anpassen.tsx`, `app/src/components/StromausfallCard.tsx`, `app/src/screens/SystemScreen.tsx`

### 631. Empfindlichkeit, Nachlaufzeit und Temperatur-Abgleich eines Zigbee-Geräts gibt es nur in Zigbee2MQTT ✓ erledigt

*Befund:* `schreibbare_merkmale`
(`zigbee2mqtt.py:180`) kennt alle stellbaren Eigenschaften eines Geräts -
`occupancy_timeout`, `motion_sensitivity`, `temperature_calibration`,
`humidity_calibration`, `led_indication`; `art_und_befehle:260` macht
daraus nur Schaltbefehle und Sirene, `set_nutzlast:505` kennt keinen Weg
für Optionen. Wer den Melder im Flur unempfindlicher will oder den
Aqara-Fühler 0.8 Grad nach unten abgleichen, braucht die Z2M-Oberfläche
auf Port 8099 (`docs/zigbee.md:69`). Vorschlag: je Gerät eine kleine
Liste `options` im Zustand (Name, Typ, Bereich, Wert - aus den Exposes,
gefiltert auf eine Allowlist gängiger Namen mit deutscher Beschriftung)
und `set_option {name, value}` als Befehl; in der App ein Abschnitt
«Gerät einstellen» im Anpassen-Blatt: Schieber, Schalter, Chips. Der
Temperatur-Abgleich ist die wichtigste Zeile: Der Raumkopf (538) zeigt
sonst den Fehler des Fühlers als Zimmertemperatur. Nähe: 547 (Nachlauf
der Lampe), 548 (Einheit), 544 (Sirene - die erste Stellgrösse, aber nur
die eine). Stellen: `hub/homepilot/integrations/zigbee2mqtt.py`,
`hub/homepilot/api/models.py`, `app/src/components/entity/anpassen.tsx`.
Aufwand: mittel · Hub + App.

`OPTIONEN` in `zigbee2mqtt.py` ist eine Allowlist gängiger Namen mit
deutscher Beschriftung (Nachlaufzeit, Empfindlichkeit, Messabstand,
Temperatur-/Feuchte-/Helligkeits-Abgleich, LED, Kindersicherung …);
`optionen_aus_exposes` liest daraus je Gerät Name, Art, Bereich, Schritt,
Einheit, und `set_option {name, value}` wird gegen die Liste *dieses*
Geräts geprüft. Die Liste liegt als `options` im Zustand. App:
`lib/geraeteoptionen.ts` (Schritt nach Bereich, Rundung, Deckel), Abschnitt
«Gerät einstellen» im Anpassen-Blatt mit −/Feld/+, Ja/Nein- und
Auswahl-Chips - immer der zuletzt gemeldete Wert. Ein Melder mit nur
`set_option` hat jetzt einen Befehl, aber keinen Schaltbefehl -
`raumszene.ts` prüft deshalb `schaltbar` statt `commands.length`.

Stellen: `hub/homepilot/integrations/zigbee2mqtt.py`, `hub/tests/test_zigbee2mqtt.py`, `app/src/lib/geraeteoptionen.ts`, `app/src/lib/raumszene.ts`, `app/src/components/entity/anpassen.tsx`, `docs/zigbee.md`

### 632. Ein neues Gerät anlernen geht nur an der Zigbee2MQTT-Oberfläche oder an der Kommandozeile ✓ erledigt

*Befund:* Zigbee: «Permit join» in der Z2M-Weboberfläche
(`docs/zigbee.md:69`); der Hub sendet nie `bridge/request/permit_join`.
Matter: `pair(code)` existiert (`matter.py:860`), erreichbar nur über
`python -m homepilot.integrations.matter --pair`; keine Route ruft es.
Die `Einrichtungshilfe` setzt erst *nach* dem Anlernen an, und der
`QrScanner` ist seit 369 generisch, liest also einen Matter-Code schon
heute. Vorschlag: `POST /api/verbindungen/zigbee/anlernen {minuten}`
(publiziert `permit_join`, meldet die Restzeit, liest die
`device_interview`-Meldungen und antwortet «Aqara Türkontakt gefunden»)
und `POST /api/verbindungen/matter/koppeln {code}`; in der App unter
Einstellungen → Verbindungen je ein Abschnitt «Gerät hinzufügen» - neben
dem Fernseher-Koppeln, wo Einrichten zuhause ist; das gefundene Gerät
landet direkt in der Einrichtungshilfe. Nähe: 536 (Dongle), 54 (neu
laden), 248 (Erst-Start). Stellen:
`hub/homepilot/api/routes/verbindungen.py`,
`hub/homepilot/integrations/zigbee2mqtt.py`,
`hub/homepilot/integrations/matter.py`,
`app/src/screens/VerbindungenScreen.tsx`. Aufwand: mittel · Hub + App.

Zigbee: `anlernen_starten(minuten)` publiziert `bridge/request/permit_join`
(1.x und 2.x), `bridge/info` korrigiert den eigenen Zähler, `bridge/event`
sammelt je Gerät den jüngsten Stand: «klopft an», «gefunden»,
«Zigbee2MQTT kennt es nicht», «gescheitert». Matter: `pair()` nennt die
Namen der aufgenommenen Geräte. Routen `GET /api/verbindungen/anlernen`,
`POST /api/verbindungen/zigbee/anlernen {minuten}` (0 schliesst) und
`POST /api/verbindungen/matter/koppeln {code}` - der Code wird geprüft
und steht in keiner Meldung; alles `EDIT_CONFIG`. App: Abschnitt «Gerät
hinzufügen» unter Einstellungen → Verbindungen neben der
Fernseher-Kopplung, Zigbee-Karte mit Restzeit (alle drei Sekunden
nachgefragt - ein anklopfendes Gerät ist keine Entität und käme über den
WebSocket nie vorbei) und Fundliste, Matter-Karte mit Feld, `QrScanner`
und Koppeln. Das neue Gerät hat keinen Raum und landet von selbst in der
Einrichtungshilfe.

Stellen: `hub/homepilot/integrations/zigbee2mqtt.py`, `matter.py`, `hub/homepilot/api/routes/verbindungen.py`, `hub/tests/test_anlernen.py`, `app/src/lib/anlernen.ts`, `app/src/components/GeraetAnlernen.tsx`, `app/src/screens/VerbindungenScreen.tsx`, `docs/zigbee.md`

### 633. Die Batteriewarnung sagt, *dass* eine leer ist, nicht *welche* man kaufen muss ✓ erledigt

*Befund:* Die Push lautet «Batterie schwach: Türkontakt Küche. Noch
12 %» (`watchdog.py:2621`). Ob da eine CR2032, CR2450, AAA oder ein Akku
drin steckt, weiss weder Hub noch App - kein Feld in `set_entity_meta`
(`hub.py:570`), nichts in `lib/batterien.ts`. Die Prognose (258) sagt
«reicht noch ~3 Wochen», der Einkauf dazu bleibt Kopfarbeit - im Haus mit
einem Dutzend Zigbee-Meldern jedes Mal dieselbe Frage. Vorschlag: ein
Meta-Feld `battery_type` (Vorschlagsliste CR2032/CR2450/CR2477/AA/AAA/
Akku), setzbar im Anpassen-Blatt und in der Geräte-Gesundheit; Push und
Zeile tragen es mit («… CR2032 wechseln»), unter der Meldung ein Knopf
«Auf die Einkaufsliste» (`mitteilungsknoepfe.ts`, dedupliziert nach 174);
die Gesundheitsliste bekommt «Für die nächsten 3 Monate: 2× CR2032, 1×
AAA» aus der Prognose. Nähe: 258, 478, 176, 174. Stellen:
`hub/homepilot/core/hub.py`, `hub/homepilot/core/watchdog.py`,
`app/src/components/DeviceHealth.tsx`, `app/src/lib/mitteilungsknoepfe.ts`.
Aufwand: klein · Hub + App.

Meta-Feld `battery_type` (`set_entity_meta`, Vorschlagsliste
`watchrules.BATTERIETYPEN`; alles andere wird «unbekannt», ein Tippfehler
soll nicht auf der Einkaufsliste landen). Setzbar im Anpassen-Blatt und in
der Batterienliste. Die Warnung sagt «CR2032 wechseln»; die Batterie
bekommt die eigene Knopf-Kategorie `batterie` (Erledigt, «Auf die
Einkaufsliste», Später, Heute nicht mehr) - der Posten «CR2032 (Türkontakt
Küche)» geht über `eintragen()` aus `lib/einkauf.ts` denselben Weg wie ein
Eintrag von Hand, dedupliziert nach 174. Die Gesundheitsliste rechnet «Für
die nächsten 3 Monate: 2× CR2032, 1× AAA» (`batterieBedarf`, rein).
Nebenbei: `/api/batteries` liefert jetzt `forecast` und `resttage` - das
Wort aus Punkt 258 stand in der App bereit, der Hub schickte es nie.

Stellen: `hub/homepilot/core/hub.py`, `hub/homepilot/core/entity.py`, `hub/homepilot/core/watchdog.py`, `hub/homepilot/core/watchrules.py`, `hub/homepilot/core/push.py`, `app/src/lib/batterien.ts`, `app/src/lib/mitteilungsknoepfe.ts`, `app/src/components/DeviceHealth.tsx`, `app/src/components/entity/anpassen.tsx`

### Nebenbei gefundene Fehler, in derselben Sitzung behoben

Zehn Stellen, an denen der Code etwas anderes tat, als Archiv oder
Kommentar sagten - ohne eigene Nummer, damit die Zahl der Vorschläge
nicht mit Reparaturen aufgefüllt wird.

- **Ein Ende-Push für eine Live-Karte verfiel nach zehn Minuten.**
  `apns_frist(payload, jetzt_s)` (rein) entscheidet am `aps.event`: Ende
  4 h, Update 60 s, Start weiterhin 600 s; ohne erkennbares Ereignis gilt
  die kurze Start-Frist. Stellen: `hub/homepilot/core/liveaktivitaet.py`,
  `hub/tests/test_liveaktivitaet.py`.
- **`/api/glance?ids=` hatte keinen Abnehmer.** `ladeGlance(ids:)` hängt
  die Kennungen der Geräte-Knöpfe an, `Hausstand.da` trägt `an`, und
  `KnopfSymbol` färbt das Symbol gelb - auf dem kleinen Widget, im Raster
  und auf der `AutoKnopfwand`. Stellen: `app/targets/widget/index.swift`,
  `hub/homepilot/api/routes/dashboard.py`.
- **Der Modus «der Reihe nach» ging im Editor verloren.** Dritter Chip
  mit Erklärung zu `QUEUE_LIMIT`, `ablaufModus()` hält die drei Wörter des
  Hubs an einer Stelle, `toDraft` behält `queued` auch dann, wenn die
  Chips (nur bei Wartezeit sichtbar) nicht gezeigt werden. Stellen:
  `app/src/screens/automations/entwurf.ts`, `editor.tsx`.
- **`next_run` und das Tagesband kannten nur `time` und `sun`; `RUN_LIMIT`
  galt fürs Haus.** `window` steht nun in «Nächste Ausführung» und im
  Band, `calendar` rechnet über das reine `kalender_zeitpunkte` (die
  Simulation ruft es seither statt eine Kopie zu halten). Dazu
  `RUNS_PER_AUTOMATION = 20` neben `RUN_LIMIT = 100`: `verlauf_kuerzen`
  beschneidet erst je Ablauf, dann das Ganze. Stellen:
  `hub/homepilot/core/automation.py`, `ablaufsimulation.py`,
  `app/src/lib/tagesband.ts`.
- **Ein abgelehnter Datensatz blockierte den Supabase-Verlauf für
  immer.** Drei Tabellen, drei Versuche statt ein `try`. `SupabaseError`
  trägt den Status; `store.dauerhaft_abgelehnt()` (400/404/409/422)
  verwirft die Zeilen, warnt einmal und zählt danach nur. Netz/5xx/401/429
  werden weiter versucht - eine Warnung beim Beginn der Störung, eine Info
  am Ende. `_pending_runs` auf 500 gedeckelt. Stellen:
  `hub/homepilot/core/store.py`, `hub/homepilot/core/supabase.py`.
- **Geprüft wurde Python 3.11, gebaut 3.12.** Matrix 3.11 + 3.12 im
  Hub-Job statt Festnageln auf 3.11: `pytboss` (Pit-Boss-Grill) verlangt
  3.12 - ein Abbild auf 3.11 hätte den Grill still verloren.
  `tests/test_python_abbild.py` hält Dockerfile, Matrix und
  `requires-python` gegeneinander. Stellen: `.github/workflows/pruefung.yml`,
  `hub/tests/test_python_abbild.py`, `CLAUDE.md`.
- **«Türklingel (nur sehen)» fehlte in der Benutzerverwaltung.** `klingel`
  in `FEATURE_LABELS`; `tests/test_gastbereiche_abgleich.py` hält beide
  Listen in beide Richtungen gegeneinander. Stellen:
  `app/src/screens/UsersScreen.tsx`, `hub/tests/test_gastbereiche_abgleich.py`.
- **Der Zustandspunkt ignorierte «Bewegung reduzieren».**
  `bewegtSich(vorher, nachher, ruhig)` sagt nein, wenn die Einstellung
  steht; `Zustandspunkt` fragt `useBewegungReduziert`, `Lauftext` auch
  (der eigene `AccessibilityInfo`-Weg ist weg). Der Hook hört zusätzlich
  auf `reduceMotionChanged`. Stellen: `app/src/lib/uebergang.ts`,
  `app/src/components/Zustandspunkt.tsx`, `Lauftext.tsx`,
  `app/src/hooks/useBewegungReduziert.ts`.
- **Der Nachlese-Zettel rechnete an Punkt 471 vorbei.** Wer auf
  irgendeinem Gerät erreicht wurde, hat nichts verpasst; für alle anderen
  zählt die Regel des Geräts (`geraete_muted`, `geraete_ruhe`) - dieselbe
  Rechnung wie in `recipients()`. Drei Tests halten die beiden Löcher und
  den Normalfall fest. Stellen: `hub/homepilot/core/push.py`,
  `hub/tests/test_push_zurueckgehalten.py`.
- **Der Tagesdeckel zählte Meldungen, die niemand bekam - und jede
  Probe.** `bremse` liest nur noch; gezählt wird über den Rückruf
  `push.zaehlen` → `hub._push_deckel_zaehlen`, erst wenn `messages` nicht
  leer ist, und nicht bei einem Titel mit «Probe: ». Stellen:
  `hub/homepilot/core/push.py`, `hub/homepilot/core/hub.py`,
  `hub/homepilot/core/pushbeispiel.py`.

### 634. Eine ausgeschaltete Waschmaschine ist kein Ausfall ✓ erledigt

Aus dem Haus, mit Bild der Ausfallliste: «Diese Meldung ist falsch.
Die Waschmaschine ist einfach momentan ausgeschaltet.» Dort stand:
«10.10.1.209 meldet seit 952 Minuten ‹503 – bedient nicht›. Sonst
dauert das Minuten, nicht Stunden: Gerät einmal stromlos machen.»

Der 503 ist bei V-ZUG der Standby-Takt des eingebauten Webservers -
Minuten, dann antwortet er wieder. Was länger als eine halbe Stunde nur
503 sagt, galt darum als Ausfall. Der Fall aus der Waschküche ist ein
anderer: Maschine am Hauptschalter aus, das Funkmodul antwortet weiter
mit 503, stundenlang. Das ist kein Ausfall, das ist **aus**.

Jetzt heisst das Gerät nach der halben Stunde «Aus», bleibt erreichbar
(das Modul antwortet ja), trägt keine Störung und kein Programm von
vorhin - und steht nicht in der Liste der Ausfälle. Ins Log kommt eine
Zeile, keine Warnung. Antwortet es wieder, ist es «wieder
eingeschaltet». Dieselbe Regel wie beim Grill (Punkt 571): Ein Gerät,
das zwischen zwei Einsätzen nicht antwortet, ist ausgeschaltet.

Stellen: `hub/homepilot/integrations/vzug.py`, `hub/tests/test_vzug_verbindung.py`, `app/src/lib/haushalt.ts`

### 635. Der Chip «saugt» öffnet das Reinigungsblatt ✓ erledigt

Aus dem Haus, mit zwei Bildern - der Kopfzeile mit «saugt» und dem
Blatt «Olga» mit Karte, Zimmern und Zonen: «Wenn man hier auf saugt
klickt, soll man hierher kommen.»

Der Chip führte bisher in die Geräteliste, nach dem Namen des Saugers
gefiltert - die Kachel mit allen Bedienelementen. Wer auf «saugt»
tippt, will aber sehen, wo er fährt, und ihn womöglich woandershin
schicken; das steht auf dem Reinigungsblatt der Startseite, nicht auf
der Kachel. Jetzt wechselt der Tipp auf die Startseite und öffnet dort
das Blatt - über einen Zähler wie beim «Alles aus», damit derselbe
Wunsch zweimal hintereinander zweimal öffnet und ein Rückweg auf die
Startseite das Blatt nicht wieder aufreisst.

Stellen: `app/src/components/VacuumHome.tsx`, `app/src/screens/OverviewScreen.tsx`, `app/src/screens/DashboardScreen.tsx`

### 636. Pausieren, Finden und Zur Station auf dem Reinigungsblatt ✓ erledigt

Aus dem Haus, mit dem Bild des Blatts «Olga»: «Auf dieser Karte soll
man auch die Möglichkeit haben, den Sauger zu pausieren, Sauger finden
und Sauger auf die Station zurückzufahren.»

Das Blatt bot bisher nur an, eine Reinigung zu starten - komplett,
Zimmer oder Zone. Wer aber über den Chip «saugt» hierherkommt (Punkt
635), hat meist etwas anderes vor: anhalten, weil das Kind schläft,
suchen, weil sie unter dem Bett steht, oder heimschicken. Das gab es
nur im Stations-Fenster hinter dem Batteriesymbol. Jetzt steht eine
Knopfreihe über «Abbrechen» und «Starten», und sie zeigt nur, was
gerade Sinn hat (`saugerknoepfe`, rein): «Pausieren» während sie fährt,
«Weiter» wenn sie pausiert (Roborock nimmt dafür dasselbe `start`),
«Finden» immer, «Zur Station» nicht, wenn sie schon dort steht oder
gerade hinfährt. Ein Tipp schickt den Befehl und schliesst das Blatt.

Keine Browser-Probe: Der Demo-Hub hat keinen Sauger. Die Regel ist in
Jest festgehalten.

Stellen: `app/src/lib/saugerkarte.ts`, `app/src/components/VacuumHome.tsx`

### 637. Der Fehler von Sauger oder Station steht auf dem Reinigungsblatt ✓ erledigt

Aus dem Haus, mit dem Bild des Blatts «Olga»: «Auf dieser Karte soll
man auch den Fehler von der Station oder vom Sauger sehen, sofern
einer vorhanden ist.»

Der Fehler kam bisher nur als Push-Nachricht und stand sonst nirgends -
auf dem Blatt prangte «Komplette Reinigung starten» über einem
Roboter, der unter dem Bett feststeckte. Jetzt steht über dem Hinweis
ein roter Kasten mit dem, was Sauger oder Station melden. Übersetzt
wird einmal, im Hub: `vacuum_state` legt die fertigen Sätze als
`problems` an den Zustand (`watchrules.sauger_saetze`, herausgelöst
aus `sauger_probleme`), dieselben wie in der Nachricht - sonst hiesse
derselbe volle Tank an zwei Orten verschieden. Eine leere Liste, wenn
nichts ansteht, kein fehlendes Feld: Beim Verschmelzen bliebe der
behobene Fehler sonst kleben (derselbe Fall wie beim `error` selbst).
Ein Hub ohne das Feld bekommt in der App die rohen Namen lesbar
gemacht.

Keine Browser-Probe: Der Demo-Hub hat keinen Sauger. Beide Hälften sind
in Tests festgehalten.

Stellen: `hub/homepilot/core/watchrules.py`, `hub/homepilot/integrations/roborock.py`, `app/src/lib/saugerkarte.ts`, `app/src/components/VacuumHome.tsx`
### 638. «Niemand mehr zuhause» kam dreieinhalb Stunden zu spät ✓ erledigt

Aus dem Haus, mit Bild des Sperrbildschirms: «Diese Meldungen sind um
16:51 Uhr gekommen. Es ist aber seit ca. 13:00 Uhr niemand mehr
zuhause.»

Beides stimmt, und darin liegt der Fall. Die Kopplung rechnet nicht,
wann jemand gegangen **ist**, sondern wann sein Telefon es gemeldet
hat - und sie wartet auf den Letzten (`core/alarmanwesenheit.py`). Ein
Kurzbefehl, der beim Verlassen nicht auslöst oder dessen POST am
Zonenrand ohne Netz verfällt, hält damit das ganze Haus auf «jemand
da», bis dieses eine Telefon sich das nächste Mal überhaupt meldet.
Zehn Minuten Nachlauf kommen obendrauf - die sind Absicht und erklären
die 16:51 nicht, die 16:41 davor schon.

Von aussen ist das nicht zu unterscheiden: Die Anlage meldet «niemand
mehr zuhause», ohne zu sagen, seit wann sie das denkt und an wem es
hing. Neu sagt sie es: `docker exec homepilot-hub python -m
homepilot.anwesenheitscheck` stellt je Person Zustand, Quelle, letzte
Meldung und Akku hin, darunter das Kommen und Gehen der letzten 24
Stunden, die Rechnung «alle weg seit … (zuletzt ging: …) → frühestens
scharf um …» und was die Anlage im selben Zeitraum tat, samt «durch
Anwesenheit». Damit steht in einer Ausgabe, ob die Kopplung zu spät
war oder die Meldung.

Wie die anderen sechs Werkzeuge läuft es auch aus der App (System →
Prüfwerkzeuge) - gerade dieses: Die Frage stellt man, während man
unterwegs ist, nicht am Terminal des Hubs.

Stellen: `hub/homepilot/anwesenheitscheck.py`, `hub/homepilot/core/alarmanwesenheit.py` (`letzter_weggang`), `hub/homepilot/api/routes/diagnose.py`, `hub/tests/test_anwesenheitscheck.py`, `hub/tests/test_alarmanwesenheit.py`, `docs/geofence.md`

### 639. Das Stations-Fenster spricht Deutsch ✓ erledigt

Aus dem Haus, mit dem Bild des Fensters «Ladestation»: «Hier stehen
Texte noch auf Englisch und mit Underline.» Zu sehen war
`waste_water_tank_full` in Rot, `shell_3s_dock`, eine Zeile
`dirty_water: full_not_installed`, dazu Waschgang, Trocknung und
Entleerung als nackte 0 und 1 - und unten ein leerer Knopf.

Die Zeilen kommen jetzt aus einer reinen Funktion
(`stationszeilen`): Störungen stehen als die Sätze des Hubs (Punkt
637, dieselben wie in der Push-Nachricht), rot, und die Störfelder
erscheinen nicht nochmals roh darunter - der volle Schmutzwassertank
stand vorher zweimal da, einmal als Störung der Station und einmal als
Tankstand. Die Betriebswerte sind übersetzt: Waschgang «Keiner» oder
«Phase n», Trocknung und Staubentleerung «Aus» oder «Läuft», die
automatische Entleerung «Aus» oder «Ein». Der Stationstyp wird aus dem
Bezeichner der Bibliothek zum Modellnamen («Shell 3S»); die Bauarten
mit deutschem Namen behalten ihn.

Der leere Knopf unten war «Schliessen» mit `flex: 1` - in der Zeile
neben «Starten» richtig, allein in der Spalte des Fensters schrumpfte
er auf einen leeren Rahmen, sobald das Fenster höher war als der
Bildschirm. Das Wartungs-Fenster hatte denselben Knopf.

Stellen: `app/src/lib/saugerkarte.ts`, `app/src/components/VacuumHome.tsx`

### 640. Ein Rauchmelder, der schweigt, wird gemeldet ✓ erledigt

Aus dem Haus, mit dem Bild der Geräteliste - «Rauchwarnmelder Levin ·
nicht erreichbar»: «Wenn ein Rauchmelder nicht erreichbar ist, soll es
eine Push geben und auch bei Einstellungen → Brandmeldeanlage
anzeigen.»

«Nicht erreichbar» stand nur an der Kachel in der Geräteliste. Die
Brandmeldeanlage meldete derweil «Bereit – 3 Melder wachen» in Grün -
und ein Rauchmelder, der schweigt, ist genau der, der im Brandfall
fehlt. Jetzt prüft die Anlage in ihrem Minutentakt, wer schweigt
(`unerreichbar`, rein: echte Melder, nicht abgeschaltet, keine
Kamera - die hört nur mit, und ihren Ausfall meldet der Wächter der
Anbindung). Nach zehn Minuten Karenz geht eine Wartungs-Meldung
(«Rauchmelder meldet sich nicht», mit Raum und Dauer, Tipp führt in die
Brandmeldeanlage), genau eine je Ausfall, und eine zweite, wenn er
wieder da ist (`ausfall_lage`, rein). Beides steht im Verlauf der
Anlage. Die Karenz gilt nur der Nachricht: Im Zustand steht
`unavailable` sofort, und die Kopfzeile der Seite sagt in Orange «2 von
3 Meldern wachen – 1 meldet sich nicht» statt «Bereit» in Grün. Die
Melderzeile darunter sagte schon vorher «meldet sich nicht».

Nach einem Neustart des Hubs kommt die Meldung nach der Karenz noch
einmal - Absicht: Ein Rauchmelder, der immer noch fehlt, darf sich in
Erinnerung rufen.

Stellen: `hub/homepilot/core/brandmelder.py`, `hub/homepilot/integrations/brand.py`, `app/src/lib/brand.ts`

### 641. Die Heimkehr scheiterte still an der PIN ✓ erledigt

Aus dem Haus: «Ich bin nachhause gekommen und es hat die Alarmanlage
ausgelöst.» Die Datenablage des Hubs vom 13. September sagt, was war:
Kopplung «Wenn jemand heimkommt» auf «automatisch», Eingangsverzögerung
0 s. Um 18:04:28 meldete das erste Telefon «zuhause», um 18:04:32 das
zweite. Um 18:06:30 ging die Wohnungstüre auf (Verdacht), um 18:06:34
löste der Eingang aus, um 18:07:05 heulte die Sirene, und um 18:14:06
tippte jemand die PIN. Zehn Minuten lang stand «zuhause» im Zustand,
und die Anlage schaltete nicht - nicht sofort (Punkt 551), nicht im
Takt, nicht aus der Sirene heraus.

Der Grund: Seit eine PIN gesetzt ist, weist `check_pin` jedes
Entschärfen ohne Code ab - ausser die Quelle ist ein Ablauf
(`ohne_pin_erlaubt`, dort steht die ganze Begründung, und dort steht
auch, dass genau dieser Fehler für Abläufe schon einmal passiert ist).
Die Kopplung rief `disarm` ohne Quelle auf, kam als «Gerät» an und
scheiterte bei jeder Heimkehr mit «Zum Entschärfen braucht es die
PIN.» - im Log, nirgends sonst. Die Tests zur Heimkehr liefen ohne PIN
und waren grün.

Jetzt hat die Kopplung eine eigene Quelle (`source.presence_source`),
und `ohne_pin_erlaubt` lässt sie durch: Ihr Schalter ist die Stufe
«automatisch» selbst; auf «vorschlagen» ruft sie das Entschärfen gar
nicht auf. Der strenge Schalter für Abläufe gilt für sie nicht - ein
zweiter Schalter daneben wäre einer, den man vergisst. Und scheitert
es je wieder, ist es nicht mehr still: Verlaufszeile und Nachricht
«Konnte nicht unscharf schalten» mit dem Grund. Der Test stellt den
Tag nach: PIN gesetzt, scharf, Telefon meldet «zuhause» - unscharf,
und im Verlauf steht «Anwesenheit».

Zwei Dinge aus derselben Ablage, hier nur festgehalten: Die Anlage
kennt ihren Zustand nach einem Neustart nicht mehr - um 16:50:54
schaltete die Anwesenheit «scharf», ohne dass je jemand «unscharf»
geschaltet hätte, also war der Hub um 16:40 neu gestartet und das Haus
zehn Minuten unbewacht. Und die Zone «quartier» umschliesst «home»:
Ein Telefon springt beim Ankommen zwischen beiden hin und her, und
«quartier» zählt als weg.

Stellen: `hub/homepilot/core/source.py`, `hub/homepilot/integrations/alarm_rules.py`, `hub/homepilot/integrations/alarm.py`, `hub/tests/test_alarm.py`, `hub/tests/test_alarm_pin.py`
### 642. Ein Neustart entschärfte die Alarmanlage ✓ erledigt

Gefunden beim Nachgehen von Punkt 638, im Verlauf der Anlage: 13:08:48
«Ausser Haus scharf geschaltet, durch Anwesenheit» - und um 16:50:54
dasselbe noch einmal. Dazwischen kein einziges Entschärfen. Der Grund
stand in `alarm.py`: `setup()` setzte `self._state = DISARMED`, und der
Zustand lag nur im Speicher. Jeder Neustart des Behälters - also jedes
Update - schaltete die Anlage still aus.

Aufgefallen ist es nur, weil die Kopplung auf «automatisch» steht: Sie
schaltete zehn Minuten später wieder scharf, mit einer Meldung, die
klang, als hätte der Hub eben erst gemerkt, dass niemand da ist. Wer
sie auf «vorschlagen» stehen hat oder wer zuhause ist, dem bliebe die
Anlage nach einem Update einfach aus - unbemerkt, denn eine Anlage, die
nicht scharf ist, macht kein Geräusch.

Jetzt überlebt der Zustand den Neustart (`alarm_state` in der
`hub.data`, geschrieben in `_publish` und nur, wenn sich Zustand, Modus
oder Zone wirklich geändert haben - der laufende Countdown
veröffentlicht im Sekundentakt). Drei Entscheidungen dabei:

- **Ein laufender Alarm kommt als «scharf» zurück, nicht als
  «ausgelöst».** Eine Sirene, die Minuten nach dem Ereignis von selbst
  losgeht, ist für alle im Haus unerklärlich; der Vorfall steht im
  Verlauf, und geschützt ist das Haus wieder.
- **Den Modus muss es noch geben.** Ein eigener Modus, den jemand
  inzwischen gestrichen hat, hat keine Sensorzuordnung mehr - scharf in
  einem Modus, den niemand kennt, wäre eine Anlage, die nichts bewacht
  und trotzdem scharf aussieht. Dann lieber unscharf, aber mit einem
  Grund im Verlauf.
- **Kein Verfallsdatum.** Was scharf war, ist es auch nach zwei Tagen
  Stromausfall.

Und man sieht es: «Nach dem Neustart wieder scharf (Ausser Haus)» steht
im Verlauf, statt dass eine Anlage stumm hochkommt. Ein Test spielt den
Neustart wirklich nach - zwei Hubs nacheinander auf derselben
Datendatei -, und er fällt nachweislich, wenn man die Wiederherstellung
herausnimmt.

Stellen: `hub/homepilot/integrations/alarm.py`, `hub/homepilot/integrations/alarm_rules.py`, `hub/tests/test_alarm_neustart.py`

# Teil XIV: Auf Zuruf (643)

### 643. Die PlayStation 5 im Haus - wie der Android TV, mit Fernbedienung und Karte ✓ erledigt

*Aufwand: gross · Hub + App*

Gewünscht war die Konsole «so wie der Android TV»: Kachel mit Zustand
und laufendem Spiel, Fernbedienung in der App, Karte auf dem
Sperrbildschirm, Kopplung unter Einstellungen → Verbindungen. Für den Hub
ist die Konsole deshalb ein Fernseher mit Steuerkreuz (`media_player`,
`has_screen`) - und genau das war die Falle: Kachel, Fernbedienung und
Live-Karte griffen von selbst, aber mit OK statt Kreuz, «App» statt
Spiel, Ton-Tasten ohne Ton und einer Kopplung, die den Code vom
Bildschirm erwartete.

**Hub.** `integrations/playstation.py`: Zustand und laufendes Spiel über
das Discovery-Protokoll (UDP 9302/987, `ddp_antwort`, `konsolenzustand`,
rein), Wecken per WAKEUP-Paket mit dem RegistKey der Registrierung oder
der Konto-Kennung (`weck_kennung`) - beides ohne Bibliothek. Ruhemodus
und Tasten über `pyremoteplay` in einer kurzlebigen Remote-Play-Sitzung
ohne Video, die nach 30 s ohne Taste wieder getrennt wird; ohne die
Bibliothek sagt die Absage den pip-Befehl. Ein UDP-Kanal für alle
Konsolen (`DdpKanal`, Quellport 9303 - nur darauf antwortet die PS5),
Antworten nach Absender verteilt. Kopplung in zwei Schritten aus der App
(`api/routes/playstation.py`: PSN-Anmeldung und Rückkehr-Adresse, dann
der achtstellige Code von der Konsole); Konto in `playstation-token.json`,
Registrierung in `playstation-profile.json` - `Profiles.save()` der
Bibliothek ignoriert den Standardpfad und schriebe ins
Home-Verzeichnis des Containers. Auf der Karte Controller-Symbol und
«Spielt: …»; die Konsole gilt als `eigenstaendig` und stört die
Zwillingsregel von Cast und Android TV nicht. Das Extra `playstation`
braucht im Abbild eine gcc-Schicht, weil `netifaces` kein Rad für Python
3.12 hat; gcc wird in derselben Schicht wieder entfernt.

**App.** `istPlaystation` erkennt die Konsole; die Fernbedienung zeigt
△□○✕ und Share · PS · Options (Kreuz bestätigt, deshalb kein OK in der
Kreuzmitte), die Kachel «Spielt: …» und trennt Standby von Aus (nur aus
dem Standby lässt sie sich wecken). `PsKopplung` unter Verbindungen im
Abschnitt «Spielkonsole», der Hub sagt, welcher Schritt dran ist. Zwei
Beifänge: Ton-Tasten am Steuerkreuz ohne `volume_up`, und die Konsole
war ein falscher Fernseher-Zwilling in `raumkarte.ts`.

**Am echten Gerät noch zu prüfen:** ob die PS5 im Haus auf die
SRCH-Anfrage antwortet und das Wecken mit dem RegistKey greift; ob die
Sitzung ohne Video innert 15 s «bereit» meldet und die Tasten ankommen;
`async_standby()` der Bibliothek liefert praktisch immer `False` (kaputte
Warteschleife), der Ruhemodus zeigt sich erst in der nächsten DDP-Runde.
Die Nummer war zuerst 634 und wanderte auf 643, weil 634–642 in der
Zwischenzeit auf anderen Zweigen vergeben wurden.

**Erster Kontakt mit der echten Konsole:** Schritt 1 (PSN-Konto) ging
durch, Schritt 2 endete mit «Im Hub ist etwas schiefgegangen». Der Hub
hielt den Quellport 9303 für seine eigenen Statusanfragen offen, und die
Bibliothek band für `async_get_status` und die Registrierung denselben
Port ein zweites Mal - «Address already in use», weder Wert- noch
Verbindungsfehler, also ein 500. Seither gibt `_port_frei()` der
Bibliothek den Port für die Dauer ihres Aufrufs ganz (die Geräteschleife
wartet am Schloss) und öffnet den Kanal danach neu; was die Bibliothek
sonst wirft, kommt als Satz in der Antwort an, nicht als 500.

**Und die Sitzung fiel nach ein paar Sekunden ab:** Der Hub schickte die
einzelnen Tasten, liess aber den Controller-Worker der Bibliothek
(`controller.start()`) aus - und erst dessen steter Pad-Zustand im Takt
von 100-200 ms hält die Remote-Play-Sitzung am Leben. Ohne ihn legte die
Konsole sie von selbst ab. Der Worker läuft jetzt, solange die Sitzung
steht, und hält still, sobald sie getrennt wird.

**Und nach dem Wecken ging nichts:** Das blosse Weckpaket bringt die
Konsole auf die Profilauswahl und meldet niemanden an - bis man dort von
Hand ein Profil wählt, wirkt keine Taste. Eine Remote-Play-Sitzung
dagegen meldet das gekoppelte Konto an und landet in dessen
Startbildschirm. Der Hub öffnet sie seit `_anmelden_nach_wecken` selbst:
nach dem Weckpaket im Hintergrund warten, bis eine DDP-Antwort «an»
meldet, dann die Sitzung öffnen und offen halten. Bester Versuch - ohne
Registrierung oder Bibliothek bleibt es beim Weckpaket und der
Profilauswahl von Hand.

Stellen: `hub/homepilot/integrations/playstation.py`, `hub/homepilot/api/routes/playstation.py`, `hub/homepilot/core/livekarten.py`, `hub/homepilot/core/extras.py`, `hub/pyproject.toml`, `hub/Dockerfile`, `docs/playstation.md`, `hub/tests/test_playstation*.py`, `app/src/lib/playstation.ts`, `app/src/components/TvRemote.tsx`, `app/src/components/PsKopplung.tsx`, `app/src/screens/VerbindungenScreen.tsx`, `app/src/lib/fernsehkachel.ts`, `app/src/lib/fernsehkopplung.ts`, `app/src/lib/geraeteart.ts`, `app/src/lib/raumkarte.ts`

### 644. «Zocken» blieb nie aktiv - der zweite Druck löste bloss erneut aus ✓ erledigt

Aus dem Haus: «Ich habe die Szene Zocken / Kino aktiviert. In der Szene
habe ich hinterlegt bei ‹Nach dem Auslösen› = ‹Bleibt aktiv›. Es bleibt
aber nicht aktiv. Wenn ich nochmals darauf klicke, löst es einfach die
Szene erneut aus.»

Der Fernseher wechselt beim Zocken über `launch_app` auf die
PlayStation. Ob eine Szene noch gilt, prüft der Hub daran, ob die
beteiligten Geräte noch so stehen, wie die Szene sie hinterlassen hat
(`szene_gilt_noch`) - dazu muss sich das Ziel einer Aktion mit dem
Zustand vergleichen lassen. Für `launch_app` ging das nie: Die Aktion
trägt die Paket-ID (`data.app`, z. B. `com.sony.ps5`), der Zustand
aber nur den übersetzten Anzeigenamen (`app`, androidtv.tv_state) -
zwei Vokabulare, die nie zusammenpassten. Bestand die Szene nur aus
solchen App-Wechseln, blieb `ist_aktiv` immer `False`, und `toggle()`
rief statt `revert()` immer wieder `activate()` auf - genau das
gemeldete Verhalten.

Der Zustand führt die Paket-ID jetzt zusätzlich roh mit (`app_id`),
und `launch_app` ist seither eine vorhersagbare Aktion wie `turn_on`
oder `set_volume` auch: Die Szene gilt als aktiv, sobald die richtige
App läuft, und ein zweiter Druck nimmt sie zurück - nicht bloss zu
«Fernseher an», was das Spiel weiterlaufen liesse, sondern zurück zur
App, die vorher lief. Zwei Nachbarpunkte auf anderen Zweigen (642, 643)
berühren dieselbe Ecke - der Neustart-Fehler der Alarmanlage und die
PlayStation als eigenes Gerät - ohne diesen Fall zu treffen.

Stellen: `hub/homepilot/integrations/androidtv.py`, `hub/homepilot/core/szenenrueckweg.py`, `hub/tests/test_new_integrations.py`, `hub/tests/test_szenenrueckweg.py`

### 645. Eine Hue-Lampe schaltete immer auf warmweiss ✓ erledigt

Aus dem Haus, mit dem Bild des Ablauf-Editors: «Wenn ich dies mache,
schaltet es auf warmweiss und nicht auf neutralweiss.» Auf Nachfrage:
Philips-Hue-Anbindung, und «bei beiden dasselbe» - warmweiss und
neutralweiss direkt ausprobiert, dasselbe Ergebnis.

Die Rechnung von der Wahl bis zum Mired-Wert stimmte auf jeder Station
- App, Ablauf-Entwurf, Hub: 286 kam als 286 an. Der Fehler lag im
Vorgehen, nicht im Wert. Ein Licht-Schritt mit Helligkeit *und*
Weisston schickte der Hub als **zwei** Anfragen nacheinander an die
Bridge: erst «an, mit dieser Helligkeit», dann «und diese
Farbtemperatur» (`core/automation.py`, `_light`). Zwei Übergänge an
der Lampe statt einem - und die zweite Anfrage kam auf der
Zigbee-Funkstrecke der Leuchte («Büro Spot 1», Teil einer
Mehrspot-Leuchte, also mehr Geräte im selben Funkbereich) manchmal zu
spät oder ging unter. Die Lampe blieb bei der Farbe, mit der sie
einschaltete - und das ist bei Hue serienmässig warmweiss.

Jetzt trägt schon die erste Anfrage die gewünschte Farbtemperatur mit,
wenn eine angegeben ist (`hue.light_body`, herausgelöst aus
`handle_command` und rein testbar) - ein einziger PUT für an,
Helligkeit und Farbe zusammen, wie Philips es selbst empfiehlt. Die
zweite, eigenständige Anfrage schickt der Hub weiterhin (für
Anbindungen, die die Abkürzung nicht kennen); bei Hue bestätigt sie
danach nur noch denselben Wert, den die Lampe schon zeigt.

Stellen: `hub/homepilot/integrations/hue.py`, `hub/homepilot/core/automation.py`, `hub/tests/test_light.py`, `hub/tests/test_new_integrations.py`

### 646. Bis zu zwei Szenen unten an der Fernbedienung ✓ erledigt

Aus dem Haus, mit dem Bild der Verbindungen-Seite (Fernseher, dann
PlayStation 5): «Man soll hier angeben können, welche Szene unten an
der Fernbedienung angezeigt werden soll. Man soll bis zu zwei
Szenen/Abläufe angeben können.»

Bisher gab es genau einen Griff, automatisch gefunden: die Szene
«Kino», wenn es im Haus genau eine mit diesem Namen gibt
(`lib/kinoszene.ts`) - ein Zufallstreffer, der ein Haus ohne eine Szene
namens «Kino», oder mit einer zweiten für «Zocken», nie bediente. Jetzt
lässt sich die Wahl treffen, unter Einstellungen → Verbindungen, direkt
bei der Kopplung von Fernseher und Spielkonsole - dort, wo man ohnehin
gerade an diesem Gerät ist, wie beim Einschlaf-Timer nebenan.

Gespeichert wird als Geräte-Metadatum (`entity.remote_scenes`, wie
`scene_toggles` oder `battery_type` schon vorher) - höchstens zwei,
geklemmt im Hub selbst (`core/entity.py`, `remote_scenes_lesen`) und
nicht nur in der App: Wer die Route von Hand aufruft, soll trotzdem
nicht mehr bekommen. Ohne eigene Wahl bleibt es bei der alten Regel
(die Szene «Kino») - ein bestehendes Haus merkt von der Umstellung
nichts, bis jemand die Auswahl trifft; wählt jemand beide Knöpfe ab,
bleibt die Reihe wirklich leer, statt überraschend doch auf «Kino»
zurückzufallen (`app/src/lib/fernbedienungsszenen.ts`,
`fernbedienungsSzenen`). Das Fernbedienungs-Blatt selbst kannte bisher
nur die eine Szene (`kino`/`onKino`); es zeigt jetzt eine Reihe aus bis
zu zwei Pillen (`szenen`/`onSzene`) - dieselbe Stelle, die auch die
PlayStation bedient (Punkt 643), also gilt die Wahl für beide Geräte.

Stellen: `hub/homepilot/core/entity.py`, `hub/homepilot/core/registry.py`, `hub/homepilot/core/hub.py`, `hub/homepilot/api/models.py`, `app/src/lib/fernbedienungsszenen.ts`, `app/src/components/TvRemote.tsx`, `app/src/components/EntityCard.tsx`, `app/src/components/FernbedienungsSzenen.tsx`, `app/src/screens/VerbindungenScreen.tsx`, `app/src/screens/DashboardScreen.tsx`, `app/src/hooks/useHub.ts`

### 647. Eigener Name und eigenes Symbol je Widget-Knopf ✓ erledigt

Aus dem Haus, mit Bild der Widget-Einstellungen: «Hier soll man für die
einzelnen Widgets Icons geben können und man soll sie umbenennen
können.»

Ein Knopf hiess, wie das Gerät oder die Szene heisst, und trug das
Symbol seiner Art: jedes Licht eine Glühbirne, jede Szene Funken. Auf
dem Homescreen stehen sie klein nebeneinander, ohne weiteren
Zusammenhang - und «Smart Lock Pro» neben «Haustüre», beide mit
demselben Schlüssel, beantwortet nicht, welches die Wohnungstüre ist.
Ein Widget-Knopf ist keine Geräteliste; er ist die Abkürzung, die man
sich selbst legt.

Jetzt öffnet ein Tipp auf Symbol und Namen ein Blatt unter der Zeile:
ein Feld für den Namen, vierundzwanzig Symbole zur Wahl und
«Zurücksetzen». Beides freiwillig - was nicht gesetzt ist, bleibt wie
bisher, und ein umbenanntes Gerät zieht seinen Knopf weiter mit. Die
Liste in den Einstellungen zeigt dabei schon das Ergebnis, samt Symbol;
sonst richtet man hier etwas ein und prüft es auf dem Homescreen.

Die Symbolwahl ist bewusst kurz und handverlesen statt einer Suche über
alle SF-Symbole: Eines, das die iOS-Fassung auf dem Telefon nicht kennt,
zeichnet im Widget **nichts** - der Knopf wäre leer, und man sähe es
erst dort. Zu jedem steht in derselben Zeile das Ionicon, mit dem die
App denselben Knopf zeigt; zwei Listen wären zwei Stellen zum Vergessen.

Der Stil greift an der einen Stelle, an der die Knöpfe aufgelöst werden.
Widget, Kurzbefehle am App-Symbol und die Kachelwand im Auto lesen
dieselbe Liste - ein Knopf, der nur an einer der drei Stellen «Wohnung»
heisst, wäre der Anfang von dreien. Nativ ist nichts zu tun: Das Widget
liest Titel und Symbol längst aus der App-Gruppe, die Laufzeit bleibt
bei 8.

Stellen: `app/src/lib/widgetstil.ts`, `app/src/lib/widgetstil.test.ts`, `app/src/components/Widgets.tsx`, `app/src/screens/DashboardScreen.tsx`, `app/src/hooks/usePrefs.ts`

### 648. Farbe und Weisston liessen sich auf der Kachel nicht einstellen ✓ erledigt

Aus dem Haus, mit Bild der Büro-Kacheln: «Man kann bei den Lichtern die
Farbe und die Weissheit nicht einstellen in den Kacheln. Es soll aber
auch nur da gehen, wo die Lampen dies unterstützen.»

Drei Gründe lagen übereinander, und jeder allein hätte gereicht:

**Die Hue-Anbindung konnte gar keine Farbe.** Sie las `color_temperature`
aus der Bridge und sonst nichts - kein `set_color` in den Befehlen,
keine Farbe im Zustand. Die Bridge nimmt auch kein Hex entgegen, sondern
einen Farbort in CIE xy; die Umrechnung fehlte. Sie steht jetzt in
`core/farbraum.py` (und dort, nicht in `hue.py`, weil xy nicht Hue
gehört - es ist der Farbraum jeder Zigbee-Lampe darunter). Was die
Bridge über das Gamut der einzelnen Lampe weiss, bleibt ihre Sache: Sie
rechnet einen Punkt ausserhalb selbst auf den nächsten erreichbaren, und
das ein zweites Mal zu tun hiesse, mit einer Tabelle zu rechnen, die
veraltet, sobald eine neue Lampe dazukommt.

**Die Kachel kannte keine Weisstöne.** Die Farbreihe erschien nur bei
`set_color`; `set_color_temp` kam darin gar nicht vor. Jetzt stehen die
drei Weisstöne in derselben Reihe, vor den Farben und durch einen Strich
getrennt: Es ist dieselbe Frage - in welchem Licht soll es leuchten -,
und die häufigste Antwort ist warmweiss. Was die Lampe nicht kann, steht
nicht da, und kann sie weder das eine noch das andere, fehlt die Reihe
ganz.

**Eine Leuchte aus mehreren Lampen gab beides nicht weiter.**
`combined_state` reichte Zustand und Helligkeit durch, Farbe und
Weisston nicht - an der Leuchte «Büro» wäre also nie ein Punkt markiert
gewesen, auch nach dem Umstellen. Jetzt zeigt sie beides, aber nur, wenn
sich die eingeschalteten Mitglieder einig sind: Fünf Spots in fünf Farben
haben keine gemeinsame Farbe, und dann bleibt der Punkt aus.

Dazu die Frage, welcher der beiden Werte gerade gilt: Eine Lampe führt
Farbe *und* letzten Weisston im Zustand, leuchtet aber nur in einem von
beiden. Die Bridge sagt es (`mirek_valid`), der Hub gibt es als
`color_mode` weiter, und die App markiert danach - sonst stünde in der
Farbreihe und bei den Weisstönen je ein Punkt, obwohl nur einer brennt.

Stellen: `hub/homepilot/core/farbraum.py`, `hub/homepilot/integrations/hue.py`, `hub/homepilot/integrations/group.py`, `hub/tests/test_hue_farbe.py`, `hub/tests/test_lightgroups.py`, `app/src/lib/lichtwahl.ts`, `app/src/lib/lichtwahl.test.ts`, `app/src/components/ColorRow.tsx`, `app/src/components/EntityCard.tsx`

### 649. Farbe und Weisston als Punkte - auf der Kachel, im Ablauf, in der Szene ✓ erledigt

Aus dem Haus, mit Bild der Lichtseite einer fremden App: «Es soll es in
dieser Art anzeigen. Ausserdem soll es bei Abläufen und Szenarien auch
in dieser Art anzeigen und nicht als Text.»

Zwei Dinge, und das zweite ist das wichtigere.

**Im Ablauf und in der Szene** stand der Weisston als Liste von Wörtern
(«warmweiss», «neutralweiss», «tageslichtweiss») und die Farbe daneben
als Reihe von Punkten - zwei Darstellungen für dieselbe Frage, und die
mit den Wörtern ist die schlechtere: Man wählt ein Licht nicht nach
seinem Namen, sondern danach, wie es aussieht. Jetzt steht beides unter
einer Überschrift als ein Raster (`components/Farbraster.tsx`), Weiss
zuerst, mit einem Punkt «unverändert lassen» davor. Dasselbe Raster
zeigt die Kachel und das Blatt - eine Frage, eine Darstellung, an drei
Orten.

**Auf der Kachel** kam ein Blatt dazu, das sich öffnet wie eine eigene
Geräteseite: ein senkrechter Balken über 260 Punkte, darunter der
Ein-/Aus-Knopf und das Raster. Senkrecht und nicht waagrecht wie auf
der Kachel, und das ist kein Geschmack: Eine Lampe wird «heller» und
«dunkler», oben und unten liest sich das von selbst. Auf der Kachel
bleibt der Regler waagrecht, weil dort die Kachel breiter als hoch ist -
und weil vier Geräte nebeneinander keinen Balken über die halbe Seite
vertragen. Der Weg dorthin ist der lange Druck, wo auch Verlauf und
Umbenennen stehen; angeboten wird der Eintrag nur, wo es etwas
einzustellen gibt.

Die Umkehrung im senkrechten Regler hat einen eigenen Test (`ausY`):
Der Balken zählt von unten, die Bildschirmkoordinate von oben - zieht
man das falsch herum, wird es beim Hochziehen dunkler, und das merkt
man erst an der Lampe.

Stellen: `app/src/components/Farbraster.tsx`, `app/src/components/Lichtblatt.tsx`, `app/src/lib/lichtwahl.ts`, `app/src/lib/lichtwahl.test.ts`, `app/src/lib/kachelmenue.ts`, `app/src/components/EntityCard.tsx`, `app/src/screens/automations/szenen-editor.tsx`, `app/src/screens/automations/szenen-editor.test.tsx`

### 650. «Bleibt aktiv» blieb bei zwei weiteren Szenen nie aktiv ✓ erledigt

Aus dem Haus: «Wenn ich eine Szene anklicke, bei der ich gesagt habe
‹Nach dem Auslösen› auf ‹Bleibt aktiv›, bleibt die Szene nicht aktiv.»
Nachgesehen mit den echten Szenen des Hauses (`/api/scenes`) fanden
sich zwei neue Fälle derselben Familie wie Punkt 644 - eine Aktion, die
`zielzustand` nicht kannte oder falsch übersetzte, liess die ganze
Szene nie als aktiv gelten:

- **«Zocken / Kino»** bestand nur aus `google_cast: turn_off` und
  `hue: activate` (eine Hue-Bridge-Szene aufrufen). `activate` fehlte
  in `zielzustand` ganz - genau wie `launch_app` vor Punkt 644. Die
  Bridge-Szene selbst meldet sich nach dem Aufruf mit `state: "active"`
  (`hue.py`, `demo.py`); das reicht, um zu wissen, dass sie noch gilt,
  auch wenn sich nicht zurücknehmen lässt, was sie an den Lampen
  geändert hat - dafür bleibt `undo_fuer` für diese Aktion weiterhin
  leer, unverändert seit dem ursprünglichen Entwurf.
- **«Kino»** pausiert unter anderem mehrere Google-Cast-Boxen. Lief auf
  einer nichts, ist Pausieren ein Leerlauf, und die Box bleibt bei
  `idle` oder `standby` stehen - nie bei `paused`
  (`integrations/google_cast.py`, `handle_command`: eine leere Box hat
  nichts anzuhalten). `zielzustand("pause")` verlangte aber immer genau
  `state == "paused"`, und schon eine einzige ruhende Box liess die
  ganze Szene als verlassen gelten.

Beide Fälle brauchten dieselbe Reparatur wie eine echte Prüfung, nicht
nur eine Zusage: `zielzustand` kennt jetzt `activate`, und eine neue
Gruppe `PAUSIERT_GLEICHWERTIG` (`paused`, `idle`, `standby`) gilt für
den Vergleich als gleichwertig - sowohl beim Prüfen (`szene_gilt_noch`)
als auch beim Zurücknehmen (`hat_sich_geaendert`, `rueckbefehl`): Eine
Box, die schon ruhte, bleibt beim zweiten Druck unangetastet, statt
fälschlich «angehalten» zu werden.

Ein bestehender Test hielt das alte Verhalten für eine Hue-Bridge-Szene
ausdrücklich für richtig («die Szene steht nie auf gilt gerade») - das
war eine bewusste Entscheidung, bevor `activate` überhaupt lesbar war.
Er ist auf das neue, genauere Verhalten nachgezogen.

Stellen: `hub/homepilot/core/szenenrueckweg.py`, `hub/tests/test_szenenrueckweg.py`, `hub/tests/test_hue_szenen.py`

### 651. Die Lichtkachel trug nicht die Farbe, in der die Lampe leuchtet ✓ erledigt

Aus dem Haus, mit Bild der Büro-Kachel: «Diese Karten sollen die Farbe
des Lichts haben. Wenn es kaltweiss ist, sollen sie kaltweiss sein, wenn
das Licht warmweiss eingestellt ist, sollen die Karten auch warmweiss
sein, wenn das Licht z. B. grün ist, soll die Karte auch dasselbe Grün
haben.»

Genau das tat `lib/lichtfarbe.ts` schon - die Kachel war trotzdem immer
orange. Zwei Gründe, beide erst jetzt sichtbar:

**Die Leuchte gab nichts weiter.** «Büro» ist eine Leuchte aus mehreren
Lampen, und `combined_state` reichte Farbe und Weisston nicht durch
(behoben in Punkt 648). Ohne beides greift der letzte Zweig: warmes
Weiss - das Orange auf dem Bild.

**Und die Reihenfolge stimmte nicht mehr.** Seit Hue Farben kann
(ebenfalls 648), meldet eine Hue-Lampe *immer* beides: den Farbort ihres
Weisspunktes und den Weisston. Die alte Reihenfolge nahm zuerst die
Farbe - eine warmweiss brennende Lampe hätte damit eine fast weisse
Kachel getragen, auf der kalt und warm nicht zu unterscheiden sind.
Jetzt entscheidet `color_mode`, was die Lampe *gerade* tut: «weiss»
heisst Weisston, «farbe» heisst Farbe. Ohne den Modus (Anbindungen, die
ihn nicht melden) gilt weiter die alte Reihenfolge.

Meldet die Lampe «weiss», aber keinen Weisston, wird es warmes Weiss und
nicht die gespeicherte Farbe von gestern: Die Lampe sagt ja, dass sie
jetzt weiss leuchtet.

Stellen: `app/src/lib/lichtfarbe.ts`, `app/src/lib/lichtfarbe.test.ts`

### 652. Die Tageszeiten der Vorlage liessen sich nicht eintippen ✓ erledigt

Aus dem Haus, einen Tag nach Punkt 650: «ich kann die tageszeite range
nicht eingeben.»

Die Vorlage «Licht bei Bewegung, je nach Tageszeit» legt vier
Wenn-Schritte an, jeder mit einem Zeitfenster: 06:00–09:00, 09:00–20:00,
20:00–00:00, 00:00–06:00. Versprochen war, dass man die Zeiten vor dem
Speichern an das eigene Haus anpasst - der Gang wird hier nicht um
sechs, sondern um halb sieben gebraucht.

Anpassen liess sich nichts. Das Fenster ging als `ifExtra` hinaus, und
`ifExtra` ist die Schublade für Bedingungen, die der Editor nicht bauen
kann (Punkt 251): Sie überleben das Öffnen und Speichern unverändert,
sichtbar ist davon nur die Zeile «zu viel für den Editor, sie bleiben
beim Speichern erhalten». Für eine Bedingung aus einer von Hand
geschriebenen `config.yaml` ist das richtig. Für vier Fenster, die eine
Vorlage gerade selbst angelegt hat und zum Anpassen anbietet, ist es
das Gegenteil von dem, was draufsteht.

Das schlichte Fenster «von … bis …» ist jetzt ein Feldpaar am
Wenn-Schritt (`ifVon`/`ifBis`), wie schon beim Zeitfenster des ganzen
Ablaufs. Beim Öffnen eines gespeicherten Ablaufs wird das erste solche
Fenster in die Felder gezogen, alles Übrige bleibt in `ifExtra`: Eine
Zeitbedingung mit Wochentagen, Datumsspanne oder Feiertagsausnahme
trägt mehr, als zwei Felder fassen - sie in die Felder zu zwingen
hiesse, sie beim nächsten Speichern zu verlieren.

Unsinn im Feld («abends») ergibt kein Fenster statt eines um Mitternacht:
Eine Bedingung, die der Hub nie erfüllt sieht, liesse den Ablauf
schweigend nie laufen. Nur eine Seite auszufüllen ist dagegen erlaubt
und gemeint - «ab 22:00» ohne Ende heisst «bis Mitternacht durch», und
über Mitternacht rechnet der Hub selbst richtig (`time_in_window`); der
Hinweis darunter sagt das.

Die Browser-Probe misst es jetzt mit (`tageszeitenEintippbar`), und
beim Einbauen fiel eine zweite Sache auf: Die Messung «Der Rauchmelder
steht im Ablauf-Editor zur Wahl» (Punkt 542) meldete seit der
Aufräumaktion (Punkt 511) **gar nichts mehr**. Die Vorlagenliste steht
seither zugeklappt, die Knöpfe darin gibt es ohne Tipp nicht im Baum -
die Messung fand keinen, kehrte still um und war damit weder grün noch
rot, sondern gar nicht da. Beide klappen die Liste jetzt auf, und eine
fehlende Vorlage ist eine rote Messung statt einer stillen Umkehr: Ein
Prüfstand, der nie rot wird, ist keiner.

Stellen: `app/src/screens/automations/entwurf.ts`,
`app/src/screens/automations/schritte.tsx`,
`app/src/screens/automations/vorlagen.ts`, `scripts/probe.mjs`, dazu die
Tests in `entwurf.test.ts` und `vorlagen.test.ts`

### 653. «Zocken / Kino» blieb trotz Punkt 650 immer noch nie aktiv ✓ erledigt

Punkt 650 war nach dem Deployen nachweislich im Haus angekommen
(`HOMEPILOT_COMMIT` geprüft), und trotzdem zeigte «Zocken / Kino»
weiterhin nie «aktiv». Der Grund lag einen Schritt tiefer, in derselben
Szene, aber am anderen der beiden Schritte: Punkt 650 reparierte
`hue: activate` - der zweite Schritt, `google_cast: turn_off`, hatte
denselben Fehler wie `pause` in Punkt 650, nur bei `turn_off` gegen ein
Gerät, das kein «aus» kennt.

`zielzustand("turn_off")` verlangt `state == "off"`. Eine Cast-Box
meldet nach dem Ausschalten aber nie `"off"`. Der bestehende Test für
diesen Fall (`test_eine_bridge_szene_gilt_nach_dem_aufruf_als_aktiv`,
Punkt 650) liess die Cast-Box testweise `state: "off"` melden - ein
Zustand, den eine echte Box nie erreicht, und der die Lücke deshalb
verdeckte, statt sie zu zeigen.

Ein erster Versuch prüfte gegen `"standby"` (`cast_state_name`) - im
Haus nachgemessen (`/api/entities`, direkt nach dem Auslösen) meldete
die Box aber `state: "idle"`. Grund: `handle_command`s `turn_off`
(`google_cast.py`) setzt den Zustand optimistisch direkt auf `"idle"`,
ohne den Umweg über `cast_state_name` - und ein Lautsprecher ohne
Bildschirm (`has_screen: false`) führt die HDMI-CEC-Felder gar nicht,
aus denen `cast_state_name` später einen Standby ablesen würde. Für
so ein Gerät bleibt `"idle"` der einzige je gemeldete Ruhezustand.

Reparatur wie bei Punkt 650: eine neue Gruppe `AUS_GLEICHWERTIG`
(`off`, `standby`, `idle`) gilt in `_stimmt_ueberein` als gleichwertig
- sowohl beim Prüfen (`szene_gilt_noch`) als auch beim Zurücknehmen
(`hat_sich_geaendert`). Eine Box, die schon ruhte, bleibt beim Rückweg
weiterhin unangetastet.

Stellen: `hub/homepilot/core/szenenrueckweg.py`, `hub/tests/test_szenenrueckweg.py`

### 654. Der Szenen-Knopf fragte nur einmal nach, ob die Szene noch gilt ✓ erledigt

Nach Punkt 653 war der Hub nachweislich richtig (`/api/scenes` zeigte
`active: true`, direkt nachgefragt) - und trotzdem blieb der Knopf in
der App dunkel: «wenn ich den szenen button klicke in dem raum wo die
szene ist, schaltet sich die szene ein, bleibt aber immer noch nicht
aktiv.» Die Frage «suchst du den Fehler am richtigen Ort?» aus dem Haus
war berechtigt - er lag diesmal nicht im Hub, sondern in der App.

`activateScene` (`useHub.ts`) stellt den Knopf sofort optimistisch um
und fragt genau **einmal**, 1,2 Sekunden später, beim Hub nach -
danach nie wieder, ausser jemand öffnet den Szenen-Editor («Szenen und
Strompreis kommen über REST – sie ändern sich nicht laufend»). Braucht
ein beteiligtes Gerät länger als diese 1,2 Sekunden, um seinen
endgültigen Zustand zu melden - ein Fernseher beim Aufwachen, eine
Hue-Bridge, deren Ereignis erst später eintrifft -, zeigt die einmalige
Nachfrage «nicht aktiv», und dabei bleibt es für immer: Niemand fragt
danach je wieder nach.

Die App bekommt den Zustand jedes einzelnen Geräts längst laufend über
den WebSocket (`meldungsPuffer`/`flush`). Genau daran hängt der neue
Anstoss: Betrifft eine ankommende Zustandsmeldung eine Entität, die zu
irgendeiner Szene gehört, fragt die App 800 ms später erneut beim Hub
nach, ob sich die Lage geändert hat - so oft, wie es neue, relevante
Meldungen gibt, nicht nur einmal. Ein Fernseher, der erst zehn Sekunden
nach dem Auslösen «an» meldet, lässt den Knopf zehn Sekunden später
aufleuchten, statt für immer dunkel zu bleiben.

Welche Entitäten zu einer Szene gehören, ist eine reine Funktion
(`szenenEntitaetenMenge`, `beruehrtSzene` in `lib/szenenabgleich.ts`) -
herausgelöst, damit sie sich ohne Hub und WebSocket testen lässt.

Stellen: `app/src/hooks/useHub.ts`, `app/src/lib/szenenabgleich.ts`, `app/src/lib/szenenabgleich.test.ts`

### 655. «Tageslicht» war nicht das kälteste Weiss, das die Lampe kann ✓ erledigt

Aus dem Haus: «Wenn man auf Tageslicht stellt, ist es nicht das Maximum
an Kaltweiss.» Stimmt - und zwar um 1500 Kelvin.

Die drei Stufen standen auf 370, 286 und 200 Mirek. In Kelvin sind das
2700, 3500 und 5000 - eine Hue-Lampe kann aber bis 6500 K (153 Mirek).
Die kälteste Stufe verschenkte also fast die Hälfte der Spanne, und die
mittlere lag ebenfalls zu warm.

Jetzt folgen die Zahlen den Wörtern, die auf jeder Lampenpackung
stehen: warmweiss unter 3300 K (370 Mirek = 2700 K), neutralweiss
dazwischen (250 = 4000 K), tageslichtweiss über 5300 K (153 = 6500 K) -
und 153 ist zugleich das Kälteste, was die Bridge annimmt. Eine Lampe,
die das nicht schafft, bekommt von ihrer Bridge den kältesten Wert, den
sie kann; zu hoch zu zielen kostet nichts, zu niedrig verschenkt die
Spanne.

Zwei Dinge fielen dabei ab:

- Ein Ablauf aus der Zeit davor trägt weiter seine 200 oder 286. Die
  Punktwahl ist nachsichtig (±60 Mirek) und markiert trotzdem die
  richtige Stufe; ausgeschrieben steht dort dann «5000 K» statt
  «tageslichtweiss» - ehrlicher als ein Wort, das nicht mehr stimmt.
- Die Farbe, in der ein Weisston in der App erscheint, gab es zweimal:
  einmal für die Punkte im Raster, einmal für die Punkte auf dem
  Szenenknopf. Jetzt kommt beides aus `weisstonFarbe` - zwei Paletten
  für dieselben drei Töne wären zwei Stellen, an denen jemand eine
  ändert.

Und die Vorlage «je nach Tageszeit» zog mit: Ihre Bänder trugen die
alten 286 und 200, und ein Wert daneben stünde im Editor als Knopf da,
den man nicht wiederfindet. Ein Test hält genau das fest.

Stellen: `app/src/lib/weisston.ts`, `app/src/lib/weisston.test.ts`, `app/src/lib/lichtwahl.ts`, `app/src/lib/lichtwahl.test.ts`, `app/src/screens/automations/vorlagen.ts`

### 656. Ein zweiter Druck nahm die Lampen der Bridge-Szene nicht zurück ✓ erledigt

Nach Punkt 650/653/654 stand «Zocken / Kino» endlich richtig auf
«aktiv». Der letzte Teil des gemeldeten Falls: «Wenn ich sie nochmals
klicke, macht sie die Änderungen nicht mehr rückgängig, die die Szene
gemacht hat.»

Für eine Hue-Szenen-**Kachel**, direkt angetippt, gab es das längst:
`fremde_szene` hält vor dem Aufruf fest, wie die Lampen der Szene
standen (`entity.state["lights"]`, aus den Bridge-Aktionen), und ein
zweiter Druck stellt genau das wieder her. Für eine **Hub-Szene**, die
eine Bridge-Szene bloss als eine von mehreren Aktionen mit aufruft -
der Fall «Zocken / Kino» -, griff dieser Mechanismus nie:
`SceneManager.activate()` reicht ihre Aktionen an die reine Funktion
`plane_rueckweg` weiter, die nur die Szenen-**Entität** selbst kennt.
`rueckbefehl` liefert für die Art `scene` immer `None` - dieselbe
Lampenliste lag direkt daneben, in `entity.state`, wurde aber nie
angesehen.

Die gemeinsame Rechnung ist jetzt herausgelöst
(`_bridge_lichter_rueckweg`, von `fremde_szene` und `activate()`
geteilt): Ruft eine Aktion der Hub-Szene eine Bridge-Szene auf, werden
zusätzlich zum normalen Rückweg die Zustände ihrer Lampen
festgehalten und beim Zurücknehmen mit angewandt - wie bei einer
eigenen Aktion. Zurückgestellt wird dabei alles, was zur Bridge-Szene
gehört, nicht nur, was sie nachweislich verändert hat: Den Unterschied
kennt der Hub nicht, das galt schon für den Direkt-Tipp.

Stellen: `hub/homepilot/core/scenes.py`, `hub/tests/test_hue_szenen.py`

### 657. Durchsage als Szenen-Aktion ✓ erledigt

Gewünscht im Haus: «Bei den Szenen soll man eine Durchsage machen
können, wenn man einen Speaker auswählt.»

Die Durchsage selbst gab es längst - als Aktionsart eines Ablaufs
(`core/automation.py`, "broadcast") und als eigener Knopf im Haus
(`/api/broadcast`, `core/say.py`: Text zu Sprache, dann `play_url` auf
die Boxen). Nur die Szene kannte sie nicht: Eine Szene besteht nur aus
`entity_id`/`command`/`data`, keinen eigenen Aktionsarten - ein
"broadcast"-Schritt wie im Ablauf hätte dort nicht hineingepasst.

Die Lösung fügt sich stattdessen als Kommando `announce` an einem
einzelnen Lautsprecher ein, wie jedes andere Kommando auch: Im Editor
steht "Durchsage" jetzt bei jedem Gerät zur Wahl, das eine Tonadresse
annehmen kann (`kann('play_url')` in `szenengeraete.ts` - dieselbe
Bedingung, nach der auch `say.play_audio` seine Ziele sucht), mit einem
Textfeld darunter. Beim Auslösen fängt `SceneManager.activate()` das
Kommando ab, bevor es an eine Integration ginge (die kennt kein
"announce", nur `play_url`), und ruft stattdessen `say.speak` mit genau
diesem einen Lautsprecher als Ziel.

Zurücknehmen lässt sich eine Durchsage nicht - `zielzustand` kennt
"announce" nicht und lässt sie darum unangetastet, wie jedes andere
nicht vorhersagbare Kommando auch.

Stellen: `hub/homepilot/core/scenes.py`, `hub/tests/test_scenes.py`, `app/src/lib/szenen.ts`, `app/src/lib/szenen.test.ts`, `app/src/screens/automations/szenengeraete.ts`, `app/src/screens/automations/szenengeraete.test.ts`, `app/src/screens/automations/szenen-editor.tsx`, `app/src/screens/AutomationsScreen.tsx`

### 658. Warte-Schritt innerhalb einer Szene ✓ erledigt

Gewünscht im Haus: eine Wartezeit zwischen zwei Gruppen von Aktionen
innerhalb einer Szene - «Licht aus, warten, Store zu» statt beidem auf
einen Schlag. Das gibt es in Abläufen längst als eigener Schritt
(«Warten», `schritte.tsx`) - Szenen kennen laut eigenem Modul-Kommentar
bewusst keinen Zeitverlauf. Im Haus war der Wunsch trotzdem, es genau
dort zu haben, wo die einfachen Kachel-Knöpfe («Kino», «Zocken») her
sind, nicht im grösseren Ablauf-Editor.

Eine Szene kennt keine eigenen Aktionsarten, nur `entity_id`/`command`/
`data` - ein Warte-Schritt ist darum das Kommando `wait` ohne Entität,
die einzige Aktion einer Szene, die keine braucht. `parse_scenes` und
`validate_scene_actions` lassen genau diese eine Ausnahme zu;
`SceneManager.activate()` fängt das Kommando vor dem Dispatch ab und
wartet (`warte_dauer`, gedeckelt auf `MAX_WAIT` - dieselbe Grenze und
derselbe Grund wie bei der Übergangszeit: länger als eine Stunde ist
kein Szenen-Schritt mehr, sondern ein Ablauf).

Im Editor braucht ein Warte-Schritt trotzdem eine Kennung, um ihn
anzufassen (auswählen, löschen, Sekunden ändern) - dieselbe Maschinerie
läuft überall über `entity_id`. Er bekommt darum eine rein lokale
(`neueWarteId`, `lib/szenenwarten.ts`), die beim Speichern wieder
wegfällt. Die Reihenfolge der Aktionen ist ihre Ausführungsreihenfolge:
Ein «Warten hinzufügen» hängt sich ans Ende der bisherigen Wahl, genau
wie ein neu gewähltes Gerät - wer «erst das, dann warten, dann das»
will, wählt die Geräte in dieser Reihenfolge und tippt dazwischen auf
den Knopf.

Nur in Szenen, nicht in Abläufen: `SceneDevices` (geteilt mit
`schritte.tsx`) bekommt dafür das neue, standardmässig **aus**stehende
`allowWait` - in Abläufen gäbe es sonst zwei Antworten auf dieselbe
Frage.

Stellen: `hub/homepilot/core/scenes.py`, `hub/homepilot/api/routes/automations.py`, `hub/tests/test_scenes.py`, `app/src/lib/szenen.ts`, `app/src/lib/szenen.test.ts`, `app/src/lib/szenenwarten.ts`, `app/src/lib/szenenwarten.test.ts`, `app/src/screens/automations/szenen-editor.tsx`, `app/src/screens/automations/szenen-editor.test.tsx`, `app/src/screens/AutomationsScreen.tsx`

### 392. Kritische Meldungen als «critical alert» ✓ erledigt

Vorbereitet war es seit Punkt 512: Eine Kategorie lässt sich auf
«kritisch» stellen, die App fragt die Erlaubnis dafür schon beim
Anmelden mit (`allowCriticalAlerts` in `usePushRegistration.ts`), und
der Hub schickt den kritischen Ton, sobald `push.critical_alerts: true`
in der `config.yaml` steht (`core/push.py`, `dringlichkeit()`). Gefehlt
hat nur die Berechtigung von Apple selbst und ihr Niederschlag in der
Hülle - ohne Letzteres verweigert iOS `interruptionLevel: "critical"`
und `sound.critical`, egal was der Hub schickt.

Apple hat den Antrag jetzt bestätigt («The issue you described should
be resolved now»). Die Hülle bekommt darum das Entitlement
`com.apple.developer.usernotifications.critical-alerts` - eine native
Fähigkeit, darum steigt `runtimeVersion` im selben Commit von `8` auf
`9` (Regel im Abschnitt «Ausliefern» dieser Datei: sonst bekäme eine
nachgeladene Fassung eine Berechtigung versprochen, die in der
installierten Hülle noch gar nicht steckt). Ein TestFlight-Build gehört
unmittelbar hinterher.

In der `config.yaml` des Hauses muss danach `push.critical_alerts:
true` gesetzt werden (nicht Teil dieses Commits - sie liegt nicht im
Repo) - erst dann nutzt der Hub die neue Berechtigung wirklich, für
Rauch-/CO-Alarm, Wassermelder und die Einbruchmeldeanlage.

Stellen: `app/app.json`

*Entitlement und runtimeVersion-Erhöhung vorübergehend zurückgenommen durch Punkt 745 - blockierte jeden iOS-Build, solange die Fähigkeit an der App-ID nicht aktiv war.*

### 740. Ein Ablauf meldete «wirkungslos», wo eine Szene «gilt noch» sagte ✓ erledigt

Aus dem Haus: «Niemand mehr zuhause» pausiert die Musik im ganzen Haus
- die Push-Meldung «Ablauf ohne Wirkung» listete danach jedes einzelne
Zimmer auf: «Badezimmer spielte weiter, Büro spielte weiter, Gang
spielte weiter, …». Tatsächlich lief nirgends etwas.

`core/wirkung.py` (Punkt 596) prüft nach einem Lauf, ob am Gerät wirklich
anliegt, was der Befehl bewirken sollte - mit einem eigenen, blossen
Stringvergleich. `core/szenenrueckweg.py` stellt genau dieselbe Frage
für Szenen und kennt dafür zwei Gleichsetzungen: Eine Cast-Box, die
schon ruhte, meldet nie wörtlich `"paused"` oder `"off"`, nur `"idle"`
oder `"standby"` (`PAUSIERT_GLEICHWERTIG`, `AUS_GLEICHWERTIG`, Punkt
650/653). `wirkung.py` kannte diese Gleichsetzungen nicht - dieselbe
Aktion in einer Szene galt längst richtig als «gilt noch», derselbe
Ablauf meldete sie trotzdem als gescheitert.

`_stimmt_ueberein` in `szenenrueckweg.py` ist jetzt öffentlich
(`stimmt_ueberein`, kein führender Unterstrich mehr) und wird von
beiden Modulen geteilt - eine Frage, eine Antwort, statt zwei
Rechnungen, die sich widersprechen können.

Stellen: `hub/homepilot/core/szenenrueckweg.py`, `hub/homepilot/core/wirkung.py`, `hub/tests/test_wirkung.py`

### 741. Scharfschalten durch Anwesenheit meldete sich doppelt ✓ erledigt

Im selben Screenshot wie Punkt 740: Zwei «DRINGLICH»-Meldungen für
dasselbe Ereignis - «Alarmanlage: Niemand mehr zuhause – die Anlage ist
scharf.» und «Alarmanlage scharf: Modus Ausser Haus», beide zur
selben Minute.

Die Anwesenheits-Kopplung (`core/alarmanwesenheit.py`,
`_anwesenheit_handeln` in `integrations/alarm.py`) meldet sich nach dem
Scharfschalten selbst, mit dem eigentlichen Grund. `arm()` meldet sich
aber unabhängig davon auch noch, sobald `notify_arming` an ist - und
zwar für jeden Aufrufer gleich, ohne zu wissen, dass die Anwesenheit
gerade schon gemeldet hat. Zwei Meldungen für ein Ereignis, die zweite
ohne den Grund.

`arm()` lässt seine eigene Meldung jetzt aus, wenn `by == "Anwesenheit"`
ist - die spezifischere Meldung der Kopplung sagt ohnehin mehr.

Stellen: `hub/homepilot/integrations/alarm.py`, `hub/tests/test_alarm_wache_panik.py`

### 742. Entschärfen durch Anwesenheit meldete sich ebenfalls doppelt ✓ erledigt

Dasselbe Bild wie Punkt 741, nur gespiegelt: Beim Heimkommen kamen
zwei «DRINGLICH»-Meldungen für dieselbe Heimkehr - «Alarmanlage:
Jemand ist heimgekommen – die Anlage ist unscharf.» und «Alarmanlage
unscharf: Die Anlage ist aus.», wieder zur selben Minute. Punkt 741
hatte nur die Aufrufstelle in `arm()` behoben; `disarm()` hatte
dieselbe unbedingte Meldung, nur für die andere Richtung, und blieb
unberührt.

`disarm()` lässt seine eigene Meldung jetzt ebenso aus, wenn
`by == "Anwesenheit"` ist - dieselbe Ausnahme wie bei `arm()`, nur an
der zweiten Stelle nachgetragen.

Stellen: `hub/homepilot/integrations/alarm.py`, `hub/tests/test_alarm_wache_panik.py`

### 670. Personalisierbare Reihenfolge der Haupt-Reiter je Person ✓ erledigt (80c8eed)

Die Reiter der Haupt-Leiter (Start, Räume, Licht, Storen, …,
`components/Rail.tsx`) standen für alle in derselben festen Reihenfolge
- anders als die Favoritenkacheln, die sich seit `lib/favoritenordnung.ts`
je Person ziehen lassen. Wer die Familienseite selten öffnet, sah sie
trotzdem an derselben Stelle wie jemand, der nichts anderes benutzt.

`sichtbareBereiche()` (die reine, bereits getestete Funktion, aus der
die Leiste ihre Knöpfe baut und der auch die Wischgeste zwischen
Bereichen folgt, Punkt 522) nimmt jetzt einen dritten, optionalen
Parameter entgegen: dieselbe `favoritenOrdnen()`-Funktion wie bei den
Favoriten sortiert die sichtbaren Reiter nach einer gespeicherten
Reihenfolge, und was darin fehlt, hängt sich hinten an statt zu
verschwinden - ein neu freigeschaltetes Feature verliert seinen Reiter
also nicht, nur weil die Reihenfolge schon einmal gezogen wurde. Rail
und die Wischgeste rufen dieselbe Funktion, damit beide nie
auseinanderlaufen können.

Gespeichert wird unter `eigenePrefs.reiterOrder` (hooks/usePrefs.ts),
genau wie `favoriteOrder` und `schnellOrder` - persönlich, nicht
haushaltsweit. Ein neuer Ordnen-Knopf in der Kachel-Karte der
Einstellungen (`SettingsScreen.tsx`) öffnet denselben Griff-Ordnen-Weg
(Modal, `DraggableList`) wie schon bei Favoriten und Schnellaktionen auf
der Startseite - keine dritte Bedienung für dieselbe Geste.

Stellen: `app/src/components/Rail.tsx`, `app/src/components/Rail.test.ts`, `app/src/hooks/usePrefs.ts`, `app/src/screens/SettingsScreen.tsx`, `app/src/screens/DashboardScreen.tsx`

### 674. «Zuletzt verwendet»-Schnellzugriff auf der Startseite ✓ erledigt (661958e)

Die Favoriten (`lib/favoriten.ts`) sind eine bewusste, von Hand
gepflegte Auswahl - ein Gerät, das man diese Woche zum ersten Mal
braucht (der Heizlüfter im Gästezimmer), schafft nie den Sprung
hinein und stand bisher nirgends griffbereit.

Die Zählung dafür gab es bereits, nur anders gelesen:
`useKachelnutzung` merkt sich für «nach Tageszeit sortieren», wie oft
und wann ein Gerät in welchem Tagesabschnitt bedient wurde
(`Kachelzaehler`, ein Zeitstempel je Gerät-und-Abschnitt-Schlüssel).
Die neue reine Funktion `zuletztVerwendet()` (`lib/kachellernen.ts`)
liest denselben Zähler ohne Rücksicht auf den Abschnitt - der jüngste
Zeitstempel über alle Tageszeiten hinweg entscheidet, und ein
Ausschluss-Parameter nimmt die eigenen Favoriten heraus, damit kein
Gerät zweimal auf der Seite steht.

`OverviewScreen` zeigt die Reihe direkt unter den Favoriten, mit
denselben `FavoriteChip`-Kacheln - ohne Ziehen und ohne Umbenennen:
Die Liste ist nicht gewählt, sondern beobachtet, und würde sich unter
der Hand jedes Ziehens sofort wieder verschieben.

Stellen: `app/src/lib/kachellernen.ts`, `app/src/lib/kachellernen.test.ts`, `app/src/screens/OverviewScreen.tsx`, `app/src/screens/DashboardScreen.tsx`

*Wieder entfernt durch Punkt 743 - unerwünscht auf der Startseite.*

### 722. Wochentagsabhängige Ein-/Ausgangsverzögerung ✓ erledigt (3d71068)

`exit_delay` und `entry_delay` der Alarmanlage waren je eine feste
Zahl - dieselbe Ausgangsverzögerung für den hektischen Werktag um
Viertel vor acht wie für den gemütlichen Sonntagmorgen, an dem
niemand zu einer festen Uhrzeit aus dem Haus geht. Zu kurz eingestellt,
löste sie am Wochenende unnötig aus; grosszügig eingestellt, war sie
unter der Woche länger offen, als es sein müsste.

Die neue reine Funktion `verzoegerung()` (`integrations/alarm_rules.py`)
liest beide Einstellungen jetzt entweder wie bisher als Zahl (gilt für
jeden Tag) oder als Wörterbuch mit einem Grundwert unter `"default"`
und Ausnahmen für einzelne Wochentage - 0 für Montag, wie überall sonst
im Hub (`parse_weekdays` in `core/automation.py`, `datetime.weekday()`).
Eine kaputte oder fehlende Angabe zählt weiterhin als 0, genau wie
vorher bei `float(settings.get(...) or 0)`.

`arm()` und der Eingangs-Sensor-Pfad in `integrations/alarm.py` rufen
die Funktion mit dem heutigen Wochentag; beide Aufrufstellen sind
dieselben zwei, an denen die Verzögerung bisher direkt gelesen wurde.

Stellen: `hub/homepilot/integrations/alarm_rules.py`, `hub/homepilot/integrations/alarm.py`, `hub/tests/test_alarm_verzoegerung.py`

### 687. Gesamtwert-Kachel für Gutscheine auf der Übersicht ✓ erledigt (ccbc762)

«Noch 340 CHF in Gutscheinen offen» sah bisher nur, wer das
Familienmodul öffnete - die Rechnung dazu lag mit `summe()`, `summen()`
und `summenText()` bereits fertig und getestet in `lib/gutscheine.ts`,
nur ohne eine einzige Stelle, die sie je aufrief.

`hooks/useGutscheinSumme.ts` holt `/api/family/vouchers` jetzt schlank
für sich (Fünf-Minuten-Takt, kein Websocket-Abo) - bewusst nicht über
die grössere Ablage der Familienseite (`screens/family/ablage.ts`),
die für eine bearbeitbare Liste mit Warteschlange und Zwischenspeicher
gebaut ist und für eine einzelne Zahl zu viel wäre. `OverviewScreen`
zeigt die Karte nur, wenn `summenText` etwas liefert - keine Karte über
nichts.

Stellen: `app/src/hooks/useGutscheinSumme.ts`, `app/src/screens/OverviewScreen.tsx`, `app/src/screens/DashboardScreen.tsx`, `app/src/lib/gutscheine.ts`

*Wieder entfernt durch Punkt 743 - unerwünscht auf der Startseite.*

### 681. ESLint-Regel gegen literale Schriftgrössen ✓ erledigt (bfbd2c0)

Punkt 441 zählte 913 nackte `padding`-Zahlen und schlug eine Regel für
neue Dateien vor, ohne sie zu bauen; dieselbe Zahlen-statt-Skala-Falle
gibt es bei Schriftgrössen - 1090 literale `fontSize: NN` in 116
Dateien, statt der zehn Stufen in `theme.tsx` (`type`/`typ`, mit dem
Wandpanel-Faktor `PANEL_MASS` skaliert).

Alle 116 auf einmal aufzuräumen war ausserhalb des Rahmens dieses
Punkts - stattdessen jetzt dieselbe Lösung, die 441 skizziert und nie
gebaut hat: `no-restricted-syntax` verbietet `fontSize: <Zahl>` als
Fehler, und `schriftmass-ausnahmen.txt` listet die 116 gewachsenen
Dateien, für die die Regel ausdrücklich ausgeschaltet ist. Das
Gegenstück zu `hub/mypy-sauber.txt`: Dort wächst die Liste der sauberen
Module, hier schrumpft die Liste der schmutzigen - wer eine Datei
ohnehin anfasst, räumt die letzte Zahl auf und streicht ihren Namen,
danach greift die Regel auch dort.

Stellen: `app/eslint.config.js`, `app/schriftmass-ausnahmen.txt`

### 724. Nach Kritikalität gestaffelte Batteriewarnung ✓ erledigt (c0e5cbc)

`low_batteries()` (`core/watchrules.py`) lieferte schwache Batterien in
Registry-Reihenfolge - zufällig, aus Sicht der Anlage. Wo mehrere in
derselben Wächter-Runde anfielen, landeten sie über `core/pushbuendel.py`
in einer Sammelmeldung mit nur vier sichtbaren Zeilen; welche vier das
waren, entschied dieselbe zufällige Reihenfolge.

`low_batteries()` nimmt jetzt zusätzlich die Menge der von der
Alarmanlage bewachten Geräte entgegen - dieselbe Menge, die
`watched_entities()` für die «Gerät antwortet nicht»-Meldung schon
verwendet (`self._guarded()` in `watchdog.py`, aus den Sensoren der
Alarm-Integration) - und sortiert stabil danach: Bewachte Geräte
zuerst, innerhalb jeder der beiden Gruppen bleibt die ursprüngliche
Reihenfolge erhalten. Ein Sensor an der Eingangstür steht damit vor
einem im selten betretenen Cheller, sowohl in der einzelnen Push als
auch in einer Sammelmeldung.

Beide Aufrufstellen in `watchdog.py` geben jetzt `self._guarded()` mit
- auch die Geräteliste im Morgenbriefing, damit sie mit der
Batterie-Push übereinstimmt.

Stellen: `hub/homepilot/core/watchrules.py`, `hub/homepilot/core/watchdog.py`, `hub/tests/test_watchdog.py`

### 712. Testmodus für neue Push-Kategorien ✓ erledigt (4768954)

`core/pushbeispiel.py` beantwortet «wie sieht diese Meldung aus» und
«kommt sie bei mir durch», nicht «bekommt heute noch niemand ausser mir
sie» - eine neue Kategorie ging beim ersten Lauf gleich ans ganze Haus,
mit allem, was noch niemand ausprobiert hatte.

`PushService.recipients()` - schon die eine Stelle, an der Abbestellung,
Ruhezeit und Stillstellen geprüft werden - prüft jetzt zusätzlich
`test_kategorien` (Kategorie → einzige Empfängerin). Steht eine
Kategorie darin, gilt `to` nicht mehr: Auch eine ausdrückliche Anfrage
an «all» oder eine Gruppe erreicht nur die hinterlegte Person.

Gespeichert fürs Haus wie die Dringlichkeits-Stufen (`push_test` in
`hub.data`, `test_lesen`/`test_setzen` analog zu `stufen_lesen`/
`stufen_setzen`). Die neue Route `PUT /api/push/testmodus` (nur mit
`EDIT_CONFIG`) schaltet je Kategorie ein und aus - wer die einzige
Empfängerin wird, ist dabei immer die anfragende Person selbst, aus dem
Token statt aus dem Anfrage-Körper, damit niemand jemand anderen zur
Testperson macht. `GET /api/push/categories` zeigt `testmodus_fuer` je
Kategorie, für einen Knopf in der App.

Stellen: `hub/homepilot/core/push.py`, `hub/homepilot/core/hub.py`, `hub/homepilot/api/routes/push.py`, `hub/homepilot/api/models.py`, `hub/tests/test_push_testmodus.py`

### 720. Kamera-Vorschau beim Scharfschalten "Ausser Haus" ✓ erledigt (44b9d90)

Alle Kameras auf einmal gab es bereits (`components/Kamerawand.tsx`,
separat über die Kameraseite erreichbar) - eingebettet in den
Scharfschalten-Vorgang selbst, als letzter Blick vor dem Verlassen
(«ist wirklich niemand mehr drin, ist der Herd aus»), fehlte sie.

`Kamerawand` bekommt einen optionalen `aktion`-Knopf unten im Blatt -
abwärtskompatibel, die bestehenden Aufrufer (Dashboard) lassen ihn
einfach weg. `AlarmScreen` öffnet die Wand jetzt, statt direkt scharf
zu schalten, wenn «Ausser Haus» gewählt wird und es Kameras gibt; der
Knopf «Jetzt scharf schalten» schliesst die Wand und ruft `arm('ausser_haus')`
wie zuvor. Andere Modi (Nacht, Nur Erdgeschoss) bleiben unverändert -
dort ist man noch im Haus und sieht selbst nach. Vereinfacht gegenüber
dem ursprünglichen Vorschlag: alle Kameras (`entity.kind === 'camera'`),
nicht nur Innenkameras - eine Innen/Aussen-Unterscheidung gibt es im
Datenmodell bisher nicht, und sie eigens dafür einzuführen wäre über
den Rahmen dieses Punkts hinausgegangen.

Stellen: `app/src/components/Kamerawand.tsx`, `app/src/screens/AlarmScreen.tsx`

### 684. Feinere Zwischenfarbe für «bald abgelaufen» ✓ erledigt (9814f89)

`ablaufStufe()` kennt schon länger vier Stufen, nicht zwei - «bald»
deckte aber die ganzen dreissig Tage der Frist (`BALD_TAGE`) mit
derselben flachen Warnfarbe ab. Ein Gutschein mit 29 Tagen Rest sah
optisch genauso dringend aus wie einer mit einem einzigen.

Zwei neue reine Funktionen in `lib/gutscheine.ts`: `ablaufNaehe(tage)`
rechnet die verbleibenden Tage auf einen Anteil zwischen 0 (erster Tag
der Frist) und 1 (heute oder morgen) herunter; `farbMischung(von, nach,
anteil)` mischt zwei Farben linear (wiederverwendet `parseColor` aus
`lib/kontrast.ts`, das es für den WCAG-Kontrast schon gab). `ablaufFarbe()`
verbindet beides: «abgelaufen» und «weit weg» bleiben fest, «bald»
gleitet zwischen Warn- und einer kritischen Farbe.

`screens/family/gutscheine.tsx` nutzt die neue Funktion für Text und
Balkenfüllung statt der bisherigen lokalen, binären Fassung; die
Balken-Kachel bekommt dafür `heute` statt der vorberechneten Stufe,
weil sie das Datum für die Rechnung selbst braucht.

Stellen: `app/src/lib/gutscheine.ts`, `app/src/lib/gutscheine.test.ts`, `app/src/screens/family/gutscheine.tsx`

### 666. Familien-weite Nutzungsstatistik ✓ erledigt (75b3f59)

`core/metrics.py` (`Counters`) zählt schon Befehle im Arbeitsspeicher
und rechnet sie auf die Stunde hoch - für die App-seitige
Bildschirm-Nutzung je Gerät gibt es das Gegenstück
(`useKachelnutzung`/`useRaumnutzung`). Was fehlte, war dieselbe Zahl
haushaltsweit: Wird das Haus insgesamt lauter?

Zwei neue Zähler an genau den Stellen, an denen ohnehin schon vermerkt
wird, dass etwas passiert ist: `push_sent` in `Hub._push_vermerken`
(derselbe Aufruf, der den Nachlese-Zettel füllt) und `automation_run`
direkt neben dem `automation_run`-Bus-Ereignis in `core/automation.py`.
Beide erscheinen automatisch im bestehenden `counters`-Feld des
Hub-Status, weil `Counters` generisch ist; dazu `pushes_per_hour`/
`automations_per_hour` neben `commands_per_hour`, mit derselben
Hochrechnung.

Stellen: `hub/homepilot/core/automation.py`, `hub/homepilot/core/hub.py`, `hub/tests/test_metrics.py`

### 672. Kurzhilfe automatisch beim ersten Öffnen eines Moduls ✓ erledigt (9690c24)

Die Seitenhilfe (`lib/seitenhilfe.ts`, `components/Seitenhilfe.tsx`)
ging bisher nur auf Antippen des Fragezeichens auf - wer zum ersten
Mal einen Bereich mit eigener Hilfe besuchte, landete direkt im leeren
Formular oder der unbekannten Liste, ohne dass etwas auf das
Fragezeichen hingewiesen hätte.

`nochNieGezeigt()`/`alsGezeigtVermerken()` (rein, testbar) tragen jetzt
je Person nach, welche Bereiche schon einmal automatisch gezeigt
wurden - gespeichert unter `eigenePrefs.seitenhilfeGezeigt`, persönlich
wie die Einführung (`lib/einfuehrung.ts`), damit Livia dieselbe Hilfe
noch sieht, obwohl Stefan sie längst kennt.

`DashboardScreen` öffnet die Hilfe jetzt in einem `useEffect` von
selbst beim ersten Besuch eines Bereichs mit eigener Hilfe, sobald die
persönlichen Einstellungen wirklich geladen sind (`eigenGeladen`) -
ohne diese Wartebedingung hielte ein noch leerer Stand jeden Bereich
für nie besucht und öffnete die Hilfe bei jedem Neustart erneut.

Stellen: `app/src/lib/seitenhilfe.ts`, `app/src/lib/seitenhilfe.test.ts`, `app/src/hooks/usePrefs.ts`, `app/src/screens/DashboardScreen.tsx`

### 695. Duplikaterkennung direkt beim Scannen einer Karte ✓ erledigt (8d9f6a0)

`dublettenSatz` verlangte bisher erst einen ausgefüllten Laden, bevor
überhaupt geprüft wurde - `formularPruefen()` gibt ohne `shop` keinen
gültigen Eintrag zurück, und ohne den kam `doppelte()` gar nicht zum
Zug. Direkt nach dem Scan steht aber schon der Code da, und der ist
die sichere Spur aus `doppelte()` - Laden, Betrag und Ablaufdatum sind
nur die Vermutung für den Fall ohne Nummer.

Die neue reine Funktion `doppelterCode()` (`lib/gutscheine.ts`) prüft
darum nur den Code gegen die Codes/Nummern offener, nicht archivierter
Gutscheine, ohne sonst etwas vom Formular zu brauchen. `dublettenSatz`
prüft jetzt zuerst diesen Weg - reagiert also schon auf
`setze('number', ...)` im Scan-Moment - und fällt erst ohne Treffer auf
die bisherige Prüfung übers ganze Formular zurück.

Stellen: `app/src/lib/gutscheine.ts`, `app/src/lib/gutscheine.test.ts`, `app/src/screens/family/gutscheine.tsx`

### 676. Info-Symbol bei automatischen Vorschlägen ✓ erledigt (2c0cc29)

`hinweisGelernt()` in `lib/kachellernen.ts` lieferte den Satz «Abend:
nach deiner Gewohnheit» schon länger und war auch getestet - nur zeigte
ihn keine Stelle im Bild. Wer die Kacheln anders sortiert vorfand als
sonst (`nachGewohnheit()`, ab drei Griffen in derselben Tageszeit),
hatte keine Auskunft, ob das Absicht oder Zufall war.

Der Hinweis erscheint jetzt als kleine Zeile mit Info-Symbol über der
Kachelliste - aber nur, wenn `gelernt()` für den aktuellen
Tagesabschnitt wirklich etwas liefert, nicht schon bei der blossen
Tageszeit-Sortierung ohne gelernte Reihenfolge, und nur in der Ansicht,
die `rest` (die nach Gewohnheit sortierte Liste) tatsächlich zeigt -
in der nach Zimmer gruppierten oder nach Art kategorisierten Ansicht
bliebe der Hinweis eine falsche Auskunft, weil dort eine andere
Reihenfolge gilt.

Stellen: `app/src/screens/DashboardScreen.tsx`, `app/src/screens/dashboard/stile.ts`

### 677. Einheitliche, testbare Bestätigungsdialog-Texte ✓ erledigt (c010f6b)

Jeder Bildschirm formulierte die Rückfrage vor dem zweiten Tipp bisher
für sich: «Wirklich löschen» ohne Fragezeichen in `PersonenScreen.tsx`
und `ClipArchiv.tsx`, daneben «Wirklich löschen?» mit Fragezeichen in
`screens/family/bausteine.tsx` und `VacuumHome.tsx`; in
`OverviewScreen.tsx` sogar zwei verschiedene Wörter für dieselbe
Handlung im selben Bildschirm - «Sicher?» beim Öffnen der
Wohnungstüre, «Wirklich öffnen?» beim Öffnen der Haustüre. In
`components/entity/koerper.tsx` wich sogar die Bedienungshilfe vom
sichtbaren Knopftext ab (mal mit, mal ohne Fragezeichen für dieselbe
Türe).

Die neue reine Funktion `zweiterTipp(basis, verb, aktiv)`
(`lib/bestaetigung.ts`, getestet) liefert die normale Beschriftung,
solange nichts bestätigt werden muss, und sonst immer «Wirklich
\<Verb>?» - unabhängig davon, wie lang oder eigenwillig die normale
Beschriftung ist (`Auf + öffnen`, `Aufnahme X löschen`). Sie ersetzt
jetzt die verstreuten Ternaries an allen gefundenen Stellen, sichtbarer
Text wie Bedienungshilfe-Text gehen durch dieselbe Funktion.

Stellen: `app/src/lib/bestaetigung.ts`, `app/src/lib/bestaetigung.test.ts`, `app/src/screens/PersonenScreen.tsx`, `app/src/components/ClipArchiv.tsx`, `app/src/screens/OverviewScreen.tsx`, `app/src/screens/SettingsScreen.tsx`, `app/src/screens/family/bausteine.tsx`, `app/src/components/VacuumHome.tsx`, `app/src/components/entity/koerper.tsx`, `app/src/screens/dashboard/Grillvollbild.tsx`

### 667. Wöchentlicher Gesundheitscheck-Bericht des Hubs ✓ erledigt (e6fe45b)

`core/metrics.py` kennt Speicher, Prozessorzeit und Zähler schon
länger, aber nur auf Zuruf über `homepilot.status` - wer nicht gerade
einen Verdacht hat, sieht die Zahlen nie. Ein langsam wachsender
Speicherverbrauch fiel damit erst auf, wenn der Rechner schon stockte.

Die neue, reine Regel `core/wochenbericht.py` (getestet) liefert Titel
und Text einer Zusammenfassung, die anders als die
Morgen-Zusammenfassung (`core/morgen.py`) *immer* kommt, nicht nur bei
etwas Auffälligem: Laufzeit seit dem letzten Neustart, Speicher,
Datenträgerbelegung, Befehle und Abläufe pro Stunde, dazu ausgefallene
Integrationen, falls welche stehen.

`Watchdog._check_wochenbericht` schickt sie montags zur einstellbaren
Stunde - als Regel «weekly_report» in `core/notifyrules.py`, wie jede
andere Push-Kategorie ab- und einstellbar über die schon bestehende,
generische Oberfläche in `components/PushRules.tsx`. Dafür war keine
App-Änderung nötig: Ziel, Beispieltext und Gruppierung stehen wie bei
jeder Kategorie in `core/pushziel.py`, `core/pushbeispiel.py` und
`core/push.py`, und die bestehenden Konsistenz-Tests
(`test_pushtexte.py`, `test_pushziel.py`) halten von selbst fest, dass
keine Stelle vergessen ging.

Stellen: `hub/homepilot/core/wochenbericht.py`, `hub/tests/test_wochenbericht.py`, `hub/homepilot/core/watchdog.py`, `hub/homepilot/core/notifyrules.py`, `hub/homepilot/core/push.py`, `hub/homepilot/core/pushziel.py`, `hub/homepilot/core/pushbeispiel.py`

### 675. Wischgesten zwischen Hauptbereichen ✓ erledigt (3575381)

Das Bereichswischen aus Punkt 522 lief bisher nur auf dem Telefon
(`!hasRail`) - mit sichtbarer Seitenleiste tippt man sie ja an, so die
Annahme. Ein fest montiertes Wandpanel hat aber ebenfalls genug Breite
für die Seitenleiste und wird trotzdem oft einhändig von der Seite
bedient, an der man gerade steht - die Leiste liegt dann nicht
zwingend in Reichweite, anders als am gehaltenen iPad.

`istWandpanel` - dieselbe Bedingung, die schon `usePanelMode` steuert
(`settings.panel` oder ein Gemeinschaftskonto) - hebt die
Seitenleisten-Ausnahme jetzt für den Wandpanel-Fall auf. Wer die
Seitenleiste tatsächlich in der Hand hält (kein Wandpanel), tippt sie
weiterhin - für den ändert sich nichts. Die Geste selbst (`nachbarBereich`,
`useBereichWischen`) war schon vorhanden; es fehlte nur die
Freigabe für diesen einen Fall.

Stellen: `app/src/screens/DashboardScreen.tsx`

### 665. Sandbox-Testmodus für neue Mitglieder ✓ erledigt (edbd44f)

Ein neues Feld `User.sandbox` (wie `shared`, über dieselbe
Benutzerverwaltung setzbar - `PUT /api/users/{name}` oder `config.yaml`):
Befehle einer Person im Testmodus kommen an und werden ins
Zugriffsprotokoll geschrieben wie jeder andere Befehl (mit dem Zusatz
«(Testmodus)»), erreichen aber nie die Integration - der generische Weg
über `POST /api/entities/{id}/command` bricht vor dem eigentlichen
`dispatch_command` bzw. der Szenen-Ausführung ab.

Bewusst kein vorgetäuschter Zustand: Wer im Testmodus schaltet, sieht
an der Kachel schlicht keine Änderung - das ist ehrlicher als ein Haus,
das eine Wirkung behauptet, die nicht stattfand, und einfacher als eine
Illusion über den ganzen Zustands- und WebSocket-Weg hinweg zu pflegen.

Bewusst ausserhalb des Testmodus bleiben Alarm scharf/unscharf und die
übrigen Spezialrouten (Fernseher, PlayStation, Radio) - sie laufen
nicht über den einen generischen Befehlsweg, und gerade bei der
Alarmanlage wäre eine vorgetäuschte Schärfung eine falsche Sicherheit
statt eines Testlaufs. Der Testmodus deckt damit das eigentliche
«Schalten» ab (Licht, Storen, Steckdosen, Heizung, Schloss, Sauger).
Anders als in der ursprünglichen Notiz vermutet, hängt das nicht an
`core/babysitter.py` - der pausiert Abläufe fürs ganze Haus, unabhängig
davon, wer schaltet, und ist damit ein anderer Mechanismus für einen
verwandten Abend.

Stellen: `hub/homepilot/core/users.py`, `hub/homepilot/api/models.py`, `hub/homepilot/api/routes/users.py`, `hub/homepilot/api/routes/entities.py`, `hub/tests/test_sandbox_testmodus.py`

### 669. Rückfrage bei mehrdeutigem Gerätenamen im Suchfeld ✓ erledigt (6b7f76b)

«Sprachsteuerung» im ursprünglichen Vorschlag zielte auf eine freie
Sprachbefehl-Zuordnung, die es im Hub nirgends gibt - eine solche
Infrastruktur von Grund auf zu bauen, wäre kein «mittel», sondern ein
eigenes, grosses Vorhaben. Genau das beschriebene Muster («Bürolicht
oder Gästezimmer?» statt der ersten stillen Übereinstimmung) traf aber
schon auf `lib/suchbefehl.ts` zu: Wer im Suchfeld tippt oder mit dem
nativen Diktat-Mikrofon spricht («licht büro aus»), bekam bisher
stillschweigend das erste Gerät, dessen Name passte - zwei Bürolampen
mit ähnlichem Namen liessen sich über die Ausführen-Zeile nie einzeln
ansprechen.

`befehlAusText` gibt jetzt `null` zurück, sobald mehr als ein Gerät zum
Namen *und* zum Befehl passt, statt eines für alle zu entscheiden. Die
neue, ebenfalls reine Funktion `mehrdeutigeKandidaten()` liefert in
diesem Fall alle passenden Geräte einzeln; `GlobalSearch.tsx` zeigt sie
dann als eigene Zeilen statt der einen Ausführen-Zeile. Bestehendes
Verhalten bei eindeutigem Namen bleibt unverändert.

Stellen: `app/src/lib/suchbefehl.ts`, `app/src/lib/suchbefehl.test.ts`, `app/src/components/GlobalSearch.tsx`

### 686. Kontrastreiches Erscheinungsbild für den Kassenmodus ✓ erledigt (0620508)

Die Kassenansicht (`screens/family/gutscheine.tsx`, Punkt 299/300/532)
war schon weiss, gross und kontrastreich - schwarz auf weiss, auch im
dunklen Thema, eigens dafür ohne `useColors()` gebaut
(`components/Strichcode.tsx`, `components/Kassencode.tsx`). Was fehlte,
war nur die eine Zeile, die zählt, wenn der Scanner streikt: die
Ziffern unter dem Code, bisher mit 13px kaum über den Tresen hinweg
lesbar.

Beide Stellen stehen jetzt mit 20-22px und fett - gross genug, um sie
abzutippen, ohne sich zu vertun.

Stellen: `app/src/components/Strichcode.tsx`, `app/src/components/Kassencode.tsx`

### 743. «Zuletzt verwendet» und die Gutschein-Kachel wieder von der Startseite entfernt ✓ erledigt

Zwei Karten (Punkt 674 und Punkt 687), im Betrieb aber unerwünscht: Die
Startseite sollte diese Reihe und diese Kachel nicht zeigen - beide
zusammen mit einem Wort beantwortet, auf die Nachfrage «nur die eine
oder beide?».

Entfernt wurden beide JSX-Blöcke aus `OverviewScreen.tsx` samt den
Requisiten `recentIds` und `gutscheinSumme`, die reine Funktion
`zuletztVerwendet()` aus `lib/kachellernen.ts` (und ihr Testblock), die
Verdrahtung in `DashboardScreen.tsx` (`recentIds`-Berechnung,
Weiterreichen beider Requisiten) sowie der ganze Haken
`hooks/useGutscheinSumme.ts`, weil ihn danach nichts mehr aufrief.

Nicht angerührt: `hooks/useKachelnutzung.ts` und der übrige Inhalt von
`lib/kachellernen.ts` (`merken`, `gelernt`, `nachGewohnheit`,
`hinweisGelernt`) - derselbe Zähler trägt weiterhin «nach Tageszeit
sortieren» (Punkt 673), das mit der Startseite nichts zu tun hat und
bleiben soll. Ebenso unangetastet: `/api/family/vouchers` und die
Gutschein-Ansicht der Familienseite selbst (`summe()`, `summenText()`
in `lib/gutscheine.ts`) - die brauchte schon vor Punkt 687 niemand nur
für diese eine Kachel.

Stellen: `app/src/screens/OverviewScreen.tsx`, `app/src/screens/DashboardScreen.tsx`, `app/src/lib/kachellernen.ts`, `app/src/lib/kachellernen.test.ts`

### 744. Offenlegung vor der Standort-Erlaubnis im Hintergrund ✓ erledigt

Google Play lehnte die Einreichung ab: «Your app accesses the
BACKGROUND_LOCATION permission without a prominent disclosure.» Der
Schalter unter Einstellungen → Ortung rief bisher direkt
`requestForegroundPermissionsAsync()` und
`requestBackgroundPermissionsAsync()` auf (`hooks/useOrtung.ts`,
`anwenden()`) - ein erklärender Text stand zwar daneben, aber das reicht
Google nicht: Verlangt ist ein eigener, unübersehbarer Schritt *vor* der
Systemabfrage, mit ausdrücklicher Zustimmung statt eines blossen
Hinweises.

Die neue Komponente `StandortOffenlegung` (eigene, kleine Datei statt
Kopplung an die Dashboard-Rückfragen aus `screens/dashboard/Rueckfragen.tsx`,
die eigene Stile mitbringen) zeigt vor dem Einschalten Titel, zwei
Sätze - was gesammelt wird, wozu, dass es nur an den eigenen Hub geht -
und verlangt «Verstanden, weiter», bevor `ortung.schalten(true)` läuft.
Ausschalten bleibt ungefragt, dort fragt auch das Betriebssystem nichts.

Stellen: `app/src/components/StandortOffenlegung.tsx`, `app/src/screens/SettingsScreen.tsx`

### 745. Critical-Alerts-Entitlement vorübergehend zurückgenommen ✓ erledigt

Apple hatte die Fähigkeit selbst bestätigt (Punkt 392), aber jeder
Archiv-Versuch scheiterte trotzdem mit derselben Meldung: Das
Provisioning-Profil kannte `com.apple.developer.usernotifications.critical-alerts`
nicht, auch nach mehrfachem Neuerzeugen nicht - die Fähigkeit war an der
App-ID selbst noch nicht angehakt. Solange das so blieb, kam gar kein
iOS-Build mehr durch, auch keiner ohne jeden Bezug zu Push oder Alarm -
das Archivieren scheiterte schon vor der Signierung.

Damit andere Korrekturen (etwa Punkt 744) wieder TestFlight und den App
Store erreichen, ist das Entitlement aus `app/app.json` vorerst wieder
draussen, und `runtimeVersion` damit zurück auf `8` - kein Build mit `9`
ist je erfolgreich hinausgegangen, die Zahl kostet also niemanden etwas.

Zurückkommen soll es, sobald «Critical Alerts» in den Capabilities der
App-ID `ch.stibe.homepilot` im Apple Developer Portal wirklich angehakt
ist (nicht nur vom Support bestätigt) und ein frisches
Provisioning-Profil das auch zeigt.

Stellen: `app/app.json`

### 746. Datenschutz-Verweis auf der Anmeldemaske ✓ erledigt

Google Play lehnte HomePilot wiederholt wegen fehlender «Prominent
Disclosure» für `BACKGROUND_LOCATION` ab. Der In-App-Dialog aus Punkt
744 stand schon; was fehlte, war die zweite, davon unabhängige
Anforderung - ein in der App selbst erreichbarer Verweis auf die
Datenschutzerklärung.

`LoginScreen.tsx` zeigt jetzt unten, unabhängig vom Anmelde-Modus
(Login, Passwort vergessen, Initialpasswort-Wechsel, QR-Code-Weg),
einen dezenten Verweis «Datenschutz», der `https://gross-ict.ch/datenschutz`
im Browser des Geräts öffnet (`Linking.openURL`). Dort steht seit
Punkt 744 auch der eigene Abschnitt zu HomePilot, der die
Standorterfassung im Hintergrund konkret benennt.

Stellen: `app/src/screens/LoginScreen.tsx`

### 747. Waschmaschine und Geschirrspüler blieben auf ihrem letzten Stand stehen ✓ erledigt

Aus der Küche: Der Geschirrspüler zeigte seit Tagen «noch 55 Minuten», und
das neu gestartete Programm der Waschmaschine tauchte in der App nicht auf.
Beide Geräte hängen an derselben Abfrage - und die war in `vzug.py` als
einzige ihrer Art noch selbst gebaut, ohne Fehlerfang: `_poll_loop` rief
`_refresh_all()` auf, und jede Ausnahme, die dort herauskam, beendete die
Schleife für immer. Keine Zeile im Protokoll, keine Störung an der Kachel,
nur ein Stand, der nicht mehr weiterrückt - genau der Fehler, für den
`start_polling` (`core/integration.py`) gebaut wurde und den die übrigen
Integrationen längst nicht mehr haben.

Ein Auslöser, der sich nachstellen lässt: Der Abruf liefert gültiges JSON,
das kein Objekt ist («null», eine Liste, blosser Text). Die Auswertung
(`parse_device_status`) stand ausserhalb des Fangs um den Abruf und warf
einen AttributeError.

Drei Änderungen:

- Die Integration läuft jetzt über `start_polling`: Ein Fehlschlag wird
  protokolliert, der nächste Takt kommt trotzdem.
- `_refresh_all` fängt je Gerät. Was bei der Waschmaschine schiefgeht,
  nimmt dem Geschirrspüler seinen Abruf nicht mehr.
- Eine Antwort, die kein Objekt ist, zählt wie ein verlorener Abruf (drei
  in Folge, dann der Grund an der Kachel) statt als Absturz.

Nicht belegt ist, welche Antwort es bei diesem Hub war - das Protokoll von
damals gibt es nicht mehr. Von jetzt an steht sie darin.

Dazu: Sechs Tests (`test_notifyrules.py`, `test_watchdog.py`) scheiterten
montags ab acht Uhr, weil der Wächter dann den «Wochenbericht» (Punkt 667)
mitschickte - die Tests liefen mit der echten Uhr. `tests/conftest.py`
sagt der Frage «ist es jetzt so weit?» nun grundsätzlich Nein; feste
Zeitpunkte gehen weiter an die echte Funktion.

Stellen: `hub/homepilot/integrations/vzug.py`, `hub/tests/test_vzug_verbindung.py`, `hub/tests/conftest.py`

### 752. Ein Schaltbefehl an die CCU verpuffte, wenn er auf eine Abfrage traf ✓ erledigt

Aufgefallen an der Prüfung, nicht im Haus: `test_command_reaches_the_ccu`
war auf `main` über Wochen rot, auf beiden Python-Fassungen, mit
«ResponseNotReady: Idle» oder «Bad file descriptor». Es galt als
wackeliger Test. Es war ein Fehler im Hub.

`integrations/homematic.py` hielt je Port **einen** `ServerProxy`, und
der hält genau eine HTTP-Verbindung. Die Aufrufe laufen aber in Threads
(`asyncio.to_thread`): Schaltet jemand, während der Hub gerade liest,
schreibt der zweite Thread in die Verbindung, auf der der erste auf seine
Antwort wartet. Im Haus heisst das: Der Tipp aufs Licht verpufft, wenn er
auf eine Abfrage trifft - selten, und nie zweimal gleich.

Jetzt hat jeder Thread seinen eigenen Proxy je Port (`threading.local`).
Eine Sperre hätte es auch getan, aber dann wartete der Befehl hinter
einer Abfrage, die im schlimmsten Fall erst nach fünfzehn Sekunden
aufgibt. Der neue Test lässt sechs Aufrufe gleichzeitig auf einen
langsamen Server los; mit dem alten Stand scheitert er sofort
(«CannotSendRequest»).

Dazu zwei Dinge, die den Prüflauf je nach Tageszeit und Last rot machten:

- `test_wirkung.py` wartete eine feste Zehntelsekunde auf das Urteil
  eines Laufs. Unter Last war der Eintrag dann noch ohne `effect`. Der
  Test wartet jetzt auf das Urteil selbst.
- Die Browser-Probe meldete abends «2 Storen zu» als zu kleine
  Trefffläche (34 Punkte): Die Griffe des Abends gibt es nur abends, und
  in der Liste der benannten Ausnahmen fehlten sie. Sie stehen jetzt
  dort, und nativ tragen sie einen `hitSlop` bis 44 Punkte.

Stellen: `hub/homepilot/integrations/homematic.py`, `hub/tests/test_homematic.py`, `hub/tests/test_wirkung.py`, `app/src/components/TagesZeile.tsx`, `scripts/probe.mjs`

### 753. Der Beamer schaltet sich nicht ein ✓ erledigt

Gemeldet: «Wenn ich bei
Beamer ein Video abspiele, z. B. Aquarium, schaltet sich der Beamer nicht
ein. Auch wenn ich die PlayStation einschalte, schaltet sich der Beamer
nicht ein.» Aufwand: klein im Hub, der Rest ist Hardware · Hub+App.

- **Die Ursache:** Ein ausgeschalteter XGIMI ist nicht im Netz. Der Hub
  weckte mit Wake-on-LAN und über ADB - beides kommt nicht an. Er hört
  dann nur auf das Bluetooth-Signal seiner Fernbedienung, und der
  Rechner des Hubs hat kein Bluetooth (`docker01` ist eine VM).
- **Gebaut:** Der Hub gibt nicht mehr nach 45 Sekunden mit «antwortet
  nicht» auf. Nach zehn Sekunden steht in der App, was zu tun ist («mit
  der Fernbedienung einschalten»), und er wartet bis zu fünf Minuten -
  sobald der Beamer läuft, beginnt die Szene von selbst. Dazu ein Feld
  «Adresse eines Bluetooth-Weckers»: Der Hub ruft sie beim Start auf und
  wiederholt es, solange der Beamer schweigt (`weck_adresse`,
  `_wecksignal` in `core/beamerdienst.py`).
- **Gebaut - «PlayStation an → Beamer an» über das HDMI-Kabel:**
  Nachgefragt mit der Verkabelung (PlayStation und Switch an der Hue
  Sync Box, die Box am Beamer). Der Hub liest und setzt über ADB die
  zwei Android-Schalter, mit denen der Beamer auf HDMI-CEC hört und mit
  angeht - «Beamer einrichten» → «Mit der PlayStation einschalten». Die
  Karte nennt auch die beiden anderen Stellen (PS5 «One-Touch-
  Wiedergabe», Firmware der Sync Box).
- **Ausprobiert, geht nicht:** Alle Schalter standen richtig, die
  PlayStation war über das Kabel am Beamer zu sehen - «der Beamer bleibt
  aus». Ausgeschaltet hört der Halo+ nicht aufs HDMI-Kabel.
- **Gebaut - der Hub sieht zu:** eine Liste «geht eines dieser Geräte
  an, weckt der Hub den Beamer» (`weck_geraete`, `_aufwecken`), «Wecker
  testen», und die Vorlage für den Wecker selbst: ein M5Stack ATOM U,
  der die Fernbedienung von sich aus anlernt
  (`deploy/esphome/xgimi-wecker.yaml`, Anleitung in `docs/beamer.md`).
- **Im Haus geprüft (5. Dezember):** Der ATOM U lernt die
  Fernbedienung, der ausgeschaltete Halo+ geht auf seinen Ruf an, und
  der Weg über den Hub geht - «das funktioniert nun».
- **Nicht eigens bestätigt:** ob der Beamer nach dem Wecken von selbst
  auf die PlayStation wechselt. Bleibt er auf dem Startbildschirm,
  bekommt das Wecken durch ein Gerät einen Schritt «danach auf HDMI».

Stellen: `hub/homepilot/core/beamer.py`, `hub/homepilot/core/beamerdienst.py`, `hub/homepilot/api/routes/beamer.py`, `deploy/esphome/xgimi-wecker.yaml`, `app/src/screens/beamer/einstellungen.tsx`, `app/src/lib/beamer.ts`, `docs/beamer.md`

### 754. Die Kachel der Sync Box sagt, was sie ist – und «In anderen Raum» tut wieder etwas ✓ erledigt

Gemeldet mit Bild: «Die Karte gibt für mich keinen Sinn, wie sie
aufgebaut ist.» Von oben nach unten stand dort gross «Aus», klein
«Playstation», eine Pille «Eingang und Modus», dann der Name «Hue Sync
Büro» und zuletzt «Schalter / Steckdose» – unter einer Überschrift, die
ebenfalls «Schalter / Steckdose» hiess. Jede Zeile hatte ihren Grund
(die Box ist für den Hub ein Schalter, der Name steht im gemeinsamen
Kartenfuss, die Pille kam mit Punkt 751 dazu, weil der lange Druck
niemand fand), zusammen las es sich aber, als sei die PlayStation aus
und das Ganze eine Steckdose.

- **Name oben, eine Zeile darunter, Knopf rechts.** «Hue Sync Büro» /
  «Lichtspiel aus · Playstation» bzw. «Spiel · Playstation». Das Wort
  «Lichtspiel» steht dabei, sobald es aus ist: Aus ist das Lichtspiel,
  nicht die Konsole (`syncKachelZeile` in `lib/syncbox.ts`).
- **Die Fläche öffnet das Blatt.** Ein Chevron sagt es; die Pille
  «Eingang und Modus» entfällt. Hinter dem langen Druck liegt der Weg
  damit weiterhin nicht – er ist der Tipp auf die Kachel.
- **Sie heisst «Lichtspiel»**, nicht «Schalter / Steckdose»
  (`deviceKindLabel`, `deviceKindIcon`), und steht im Zimmer unter
  dieser Überschrift.
- **«In anderen Raum» im Menü des langen Drucks tat nichts.** Der
  Eintrag öffnete das Raumblatt, aber die Kachel bekam die Raumliste nur
  im Anpassen-Modus – und dort gibt es das Menü nicht. Die Liste kommt
  jetzt immer mit, wenn man anpassen darf.

Stellen: `app/src/components/EntityCard.tsx`, `app/src/components/entity/stil.ts`, `app/src/lib/syncbox.ts`, `app/src/lib/geraeteart.ts`, `app/src/screens/DashboardScreen.tsx`

### 755. Der Player im Raumkopf braucht im Leerlauf nur eine Zeile ✓ erledigt

Gemeldet mit Bild: «Dies sieht nicht gut aus.» Im offenen Büro stand
rechts im Kopf der ganze Player, obwohl nichts lief: Quellen-Chips,
«Nichts läuft», drei Transportknöpfe, Zufall, Wiederholen, ein
Lautstärkebalken und die Box-Auswahl. Unmittelbar links daneben «24,6°
/ 30 % Feuchte» – das Klima des Raums, am rechten Rand der linken
Hälfte, und damit optisch ein Teil der Musik.

- **Ruhig heisst eine Zeile**: Play, «Nichts läuft», die Box. Darunter
  bleiben die Quellen und der Knopf zu Playlists bzw. Sendern – das,
  womit man anfängt. Titel, Transport und Lautstärke kommen, sobald
  etwas spielt oder ein Lied angehalten ist (`spielerRuhig` in
  `lib/boxwahl.ts`).
- **Zufall und Wiederholen** stehen im Raumkopf hinter «…».
- **Das Klima steht beim Raumnamen**, sobald rechts ein Player steht.

Auf der Startseite bleibt der Player, wie er war: Dort hat er eine
eigene Spalte.

Stellen: `app/src/components/SidePanel.tsx`, `app/src/lib/boxwahl.ts`, `app/src/screens/DashboardScreen.tsx`, `app/src/screens/dashboard/stile.ts`

### 756. Ein Gerät holt man im Raum herein ✓ erledigt

Gemeldet: «Gerät zu einem Raum hinzufügen» sei zu kompliziert geworden.
Es gab vier Wege, jeder mit eigener Bedienung – das Anpassen-Blatt
(fünf bis sechs Tipps je Gerät), «In anderen Raum» im langen Druck (tat
nichts, Punkt 754), «Noch einzurichten» und «Mehrere zuweisen» ganz
unten auf der Geräteseite. Keiner begann dort, wo man steht, wenn einem
ein Gerät fehlt: im Raum. Dort sah man nur, was schon drin war, und der
leere Raum versprach «oder gleich hier», sprang aber zur Geräteseite.

- **«Gerät hinzufügen» im offenen Raum** (··· und im leeren Raum): eine
  Liste mit Suche, zuoberst was noch keinen Raum hat, dahinter der Rest
  mit dem Raum, aus dem er käme. Antippen setzt den Haken, ein Knopf
  holt alle Markierten (`components/GeraeteHolen.tsx`, `holbareGeraete`
  in `lib/einrichten.ts`).
- **Nach dem Anlernen fragt die Karte gleich nach dem Raum**, sobald
  das Zigbee-Gerät fertig ausgefragt ist (`neueKacheln` in
  `lib/anlernen.ts`). Für Matter bleibt es beim Hereinholen im Raum:
  Dort meldet der Hub nicht, welche Kachel neu ist.

Stellen: `app/src/components/GeraeteHolen.tsx`, `app/src/components/GeraetAnlernen.tsx`, `app/src/lib/einrichten.ts`, `app/src/lib/anlernen.ts`, `app/src/lib/leerzustand.ts`, `app/src/screens/DashboardScreen.tsx`, `app/src/screens/VerbindungenScreen.tsx`

### 757. «Was ist das?» – ein Drucker ist kein Licht ✓ erledigt

Gemeldet mit Bild: eine warm leuchtende Lichtkachel «K2 Plus – An –
Licht» mit Glühbirne. «Die Karte gibt für mich keinen Sinn, da es kein
Licht ist, sondern der Creality-K2-Plus-Drucker.» Eine Drucker-Anbindung
hat der Hub nicht; das Gerät kommt über eine allgemeine herein, und die
meldet, was an und aus geht, als Licht. Das ist mehr als ein falsches
Symbol: Ein «Licht» zählt bei «3 von 14 an» mit, steht unter
«Beleuchtung», und «alle Lichter aus» schaltet es mit ab – mitten im
Druck.

- **Im Anpassen-Blatt steht «Was ist das?»** für alles, was als Licht
  oder Schalter gemeldet wird: Licht, Schalter / Steckdose, Drucker,
  Ventilator, Heizung, Pumpe, Ladegerät, Gerät – oder «Wie gemeldet».
- **Der Hub führt das Gerät dann auch so** (`core/geraeteart.py`): Die
  Wahl ändert `kind` selbst, nicht nur das Wort in der App. Was die
  Integration gemeldet hat, bleibt in `native_kind` stehen.
- **Die Kachel** ist danach eine gewöhnliche Schalterkachel mit dem
  gewählten Wort und Symbol, im Raum unter eigener Überschrift.

Nicht gebaut: eine echte Drucker-Kachel mit Fortschritt, Restzeit und
Temperaturen. Dafür bräuchte es eine Anbindung an den Drucker selbst
(Moonraker, am K2 Plus nur mit Root-Zugang).

Stellen: `hub/homepilot/core/geraeteart.py`, `hub/homepilot/core/registry.py`, `hub/homepilot/core/entity.py`, `hub/homepilot/core/hub.py`, `hub/homepilot/api/models.py`, `app/src/lib/geraeteart.ts`, `app/src/components/EntityCard.tsx`, `app/src/components/entity/anpassen.tsx`, `app/src/hooks/useHub.ts`

### 758. Der Beamer-Reiter ist eine Fernbedienung ✓ erledigt

Gemeldet: «Die ganze Seite Beamer inkl. Beamer-Einstellungen» sei zu
kompliziert geworden. Gezählt: rund fünfzig Bedienelemente auf der
Hauptseite, von denen man abends zehn braucht. Ein Tipp auf eine Szene
wählte sie nur aus; gestartet wurde mit einem Knopf weiter unten, hinter
Vorschau, Reglern und der Verwaltung der Aufnahmen (YouTube-Adresse,
Hochladen, Dateiliste). Stopp stand oben, Start in der Mitte, der
Sleep-Timer erst nach «Bild» und «Ton». Die technische Einrichtung war
schon abgetrennt, aber eine Spalte von fünfundzwanzig Feldern.

- **Ein Tipp startet die Szene.** Läuft sie schon, öffnet er, was man
  an ihr einstellt (`startFuer` in `BeamerScreen.tsx`).
- **Oben steht die Fernbedienung**: was läuft, Lautstärke, Sleep-Timer,
  «Szene anpassen», «Film-Modus».
- **Anpassen ist ein eigener Teil**, zu öffnen über das Regler-Symbol
  der Kachel, einen langen Druck oder «Szene anpassen»: Vorschau,
  Regler, Rahmen, echte Aufnahme, Bearbeiten und Löschen. Die Vorschau
  zeichnet damit auch nur noch, wenn man sie sehen will.
- **«Bild und Ton»** zeigt Helligkeit (und die Lautstärke, solange
  nichts läuft); Schwarzwert und die fünf Tonspuren stehen hinter
  «Feineinstellung».
- **«Einrichten»** zuunterst, zugeklappt: Bild ausrichten, Lampen fürs
  Raumlicht, Adresse der Anzeige, Verbindung zum Beamer.
- **«Beamer einrichten»** hat fünf Abschnitte, nur «Verbindung» ist
  offen; «Bildwerte» und «Schlüssel finden» sind als «für
  Fortgeschrittene» bezeichnet.

Der Preis: Ein versehentlicher Tipp startet eine Szene sofort. Ein
zweiter Tipp auf die richtige oder «Film-Modus» korrigiert es.

Stellen: `app/src/screens/BeamerScreen.tsx`, `app/src/screens/beamer/einstellungen.tsx`, `docs/beamer.md`

### 759. Die Geräteseite ist eine Liste ✓ erledigt

Gemeldet: «Die ganze Seite Einstellungen → Geräte» sei zu kompliziert
geworden. Sie war ein Raster aus denselben Kacheln wie im Zimmer, nur
alle auf einmal, darüber Gruppenschalter, Batterien und Lichtgruppen,
darunter die Werkzeuge - und um ein Gerät umzubenennen, musste man erst
«Anpassen» einschalten, worauf jede Kachel ihre Knöpfe zeigte. Die
Seite war zum Bedienen gebaut, gebraucht wird sie zum Verwalten:
Bedient wird im Zimmer.

- **Eine Zeile je Gerät**, nach Raum gegliedert: Symbol, Name, was es
  ist und wie es steht (`components/Geraeteliste.tsx`,
  `geraeteAbschnitte` und `zustandKurz` in `lib/geraetefilter.ts`).
- **Ein Tipp öffnet das Gerät** als Blatt - dieselbe Kachel wie im
  Zimmer, gleich im Anpassen-Zustand: umbenennen, Raum, «Was ist das?»,
  ausblenden. Der Anpassen-Knopf der Seite entfällt.
- **«Noch einzurichten» steht zuoberst**, weil es das ist, weswegen man
  herkommt; Batterien und Lichtgruppen stehen unter der Liste, die
  Werkzeuge zugeklappt zuunterst.
- **Die Gruppenschalter** («Alle Lichter aus») stehen auf der Licht-
  und der Storenseite, wo man schaltet.
- **Sortiert wird nach Raum**; «selbst sortiert» gibt es hier nicht
  mehr - eine Liste von Hand zu ordnen, die man durchsucht, hat niemand
  gebraucht. Im Zimmer bleibt die eigene Reihenfolge.
- **Werkzeuge**: «Gruppe» statt «Kategorie», «Ohne Raum» als Wahl, und
  «Verwaistes aufräumen» zeigt zuerst, was es löschen würde.

Nicht gemacht: «Mehrere zuweisen» blieb, weil es als einziges ganze
Gruppen einem Raum gibt.

Stellen: `app/src/components/Geraeteliste.tsx`, `app/src/lib/geraetefilter.ts`, `app/src/screens/DashboardScreen.tsx`, `app/src/components/DeviceTools.tsx`, `scripts/probe.mjs`

### 760. Ein überholtes «Update fehlgeschlagen» verschwindet von selbst ✓ erledigt

Gemeldet: Portainer hatte den Container nach dem Bau nicht gewechselt;
von Hand ausgerollt, lief der Hub mit dem gebauten Stand - und unter dem
Update-Knopf stand weiter in Rot «fehlgeschlagen … im Container steckt
weiterhin 9eef1130, gebaut ist c4e06807», direkt unter der Zeile «Stand
c4e06807». Die Meldung ist das Protokoll des letzten Laufs und bleibt,
bis der nächste läuft.

Sie nennt den gebauten Stand selbst. Läuft der Hub genau damit, ist sie
überholt und bleibt weg (`inzwischenAngekommen` in `lib/letzterlauf.ts`).
Ein Fehler ohne diese Angabe bleibt stehen wie bisher.

Stellen: `app/src/lib/letzterlauf.ts`, `app/src/screens/SystemScreen.tsx`

### 761. Die Raumseite und ihre Kacheln sehen aus wie von heute ✓ erledigt

Gemeldet, mit Bild aus einem breiten Browserfenster: «Die Raumkarten
sehen nicht modern aus.» Was das Bild zeigte: brennende Lampen als
deckend helle Pastellflächen im dunklen Bild, der Zustand gross und der
Name klein darunter, Kacheln von 660 Punkten Breite mit einem Wort
darin, der Raumname kleiner als die Temperatur daneben, der Player als
lose Zeile oben rechts und eine leere Zeile unter dem Kopf.

- **Jede Kachel hat denselben Kopf** (`CardHead` in `components/Card.tsx`):
  Symbol im runden Feld, Name, Art, rechts der Schalter - darunter, was
  das Gerät tut. Die Fusszeile mit dem Namen zuunterst entfällt. Auf
  halbbreiten Telefonkacheln steht der Name unter Feld und Schalter.
- **Licht wirft einen Schein statt die Kachel zu füllen**
  (`lichtschein` in `lib/lichtfarbe.ts`): Das Feld und der
  Helligkeitsbalken tragen die Lichtfarbe, die Fläche einen Hauch davon.
  Die Schrift bleibt, wie sie überall ist.
- **Breite Schirme bekommen mehr Spalten** statt breiterer Kacheln
  (`hoechstSpalten` in `lib/raster.ts`): über 1200 Punkten wird keine
  Kachel breiter als 400. Telefon und iPad bleiben bei höchstens drei.
- **Raumkopf**: Der Raumname ist das Grösste, die Temperatur steht
  kleiner daneben, der Player sitzt in einem eigenen Feld. Die
  Abschnittstitel sind leise und tragen die Anzahl.
- **Die leere Zeile unter dem Kopf ist weg**: Der Kasten für weitere
  Messwerte wurde auch leer gezeichnet, sobald der Raum ein Klima hatte.

Nichts ist entfallen: Tippen schaltet, Streichen dimmt, Farbreihe,
langer Druck und Anpassen sind, wo sie waren.

Stellen: `app/src/components/Card.tsx`, `app/src/components/EntityCard.tsx`, `app/src/lib/lichtfarbe.ts`, `app/src/lib/raster.ts`, `app/src/screens/DashboardScreen.tsx`, `app/src/screens/dashboard/stile.ts`

### 762. Die Raumübersicht und ihre Kacheln sehen aus wie von heute ✓ erledigt

Gemeldet, mit Bild aus einem Browserfenster von 2000 Punkten: «Diese
Seite sieht nicht modern aus.» Zwei Spalten, jede Kachel tausend Punkte
breit; das Foto darin ein Streifen von 116 Punkten Höhe unter einem
grauen Schleier, darunter eine graue Zeile «alles ruhig» und zwei
Knöpfe von je einem halben Meter, hoch wie Eingabefelder. «Anpassen»
stand als blosses Wort darüber, mit einer doppelten Lücke bis zur
ersten Kachel.

- **Breite Schirme bekommen mehr Spalten** (`raumSpalten` in
  `lib/raster.ts`): über 1200 Punkten wird keine Raumkachel breiter als
  460. Telefon (eine) und iPad (zwei) bleiben, wie sie waren.
- **Das Bild ist höher und bleibt, wie es ist**: 150 statt 116 Punkte,
  und statt des Schleiers über dem ganzen Foto liegt ein Verlauf nur
  unten, wo Schrift steht.
- **Name und Zustand stehen auf dem Bild**, das Männchen daneben. Rührt
  sich etwas und gibt es sonst nichts zu sagen, steht dort «Bewegung».
- **Die Knöpfe sind flache Pillen**: Symbol und Wort nebeneinander.
- **«Anpassen» ist ein Knopf** mit Symbol, und die doppelte Lücke
  darunter ist weg.

Nichts ist entfallen: Tipp öffnet den Raum, langer Druck wählt Bild und
Knöpfe, Szenen und Klima stehen oben auf dem Bild.

Stellen: `app/src/components/RoomCard.tsx`, `app/src/lib/raster.ts`, `app/src/screens/DashboardScreen.tsx`, `app/src/screens/dashboard/stile.ts`

### 763. «Graphit» – ein eigenes Design, nicht nur eine weitere Farbe ✓ erledigt

Gewünscht: «ein komplett neues Design, das man bei Einstellungen →
Konto → Erscheinungsbild auswählen kann. Es soll modern aussehen und
nicht nur verschiedene Farben.» Die bisherigen Bilder (Hell, Dunkel,
Neonpink, Mitternacht, Sand) sind dieselbe App in anderem Licht:
Glaskacheln mit grosser Rundung und weichem Schatten über einem
Verlauf. Ein Erscheinungsbild konnte bisher nur Farben festlegen - die
Rundungen waren feste Zahlen für alle.

- **Ein Design legt jetzt auch die Form fest** (`formFuer` in
  `theme.tsx`): Rundungen und ob es Schatten gibt. `ThemeProvider` trägt
  die Rundungen vor dem Zeichnen in `radius` ein; weil mit dem Design
  auch die Farben wechseln, bauen alle `makeStyles(colors)` ihre Stile
  danach neu.
- **Graphit**: fast schwarzer Grund ohne Verlauf, deckende Flächen
  statt Glas, keine Schatten, Kacheln mit 14 statt 26 Punkt Rundung,
  Knöpfe und Pillen mit 10, Limette als einziger lauter Akzent.
- Der Farbfleck in der Auswahl zeigt Grund und Akzent, sonst sähe er aus
  wie «Dunkel».

Bekannte Grenze: Stellen, die ihre Rundung als feste Zahl rechnen (der
Ein/Aus-Ring, das Symbolfeld der Kachel, runde Pfeilknöpfe), bleiben
rund. Und Stile, die nicht über `makeStyles(colors)` gebaut werden
(vier Dateien), übernehmen die Form erst nach einem Neustart der App.

Stellen: `app/src/theme.tsx`, `app/src/components/Card.tsx`, `app/src/lib/themenprobe.ts`, `app/src/screens/SettingsScreen.tsx`, `app/src/api/types.ts`

### 764. Ein Blatt deckt – die Seite dahinter scheint nicht durch ✓ erledigt

(Zuerst als 762 vergeben - am selben Abend wie die Raumübersicht auf einem anderen Zweig. Gewandert ist diese Seite, weil auf sie kein Kommentar im Code zeigte.)

Gemeldet mit einem Bild vom Rechner: «Die Transparenz stimmt hier noch
nicht.» Das Blatt der Hue Sync Box lag über der Raumseite, und die
Kamera im Büro war durch Regler und Text hindurch zu sehen; dazu zog es
sich über die ganze Breite des Bildschirms.

- **Die Ursache:** Der Grund des Blatts war `colors.surface` - die Farbe
  der Kacheln, mit Absicht durchscheinend, damit der Verlauf dahinter
  mitspielt. Für ein Blatt über einer ganzen Seite gibt es `colors.panel`.
  Derselbe Fehler stand im Lichtblatt.
- **Gebaut:** beide Blätter decken, und am Rechner sind sie 560 Punkte
  breit und stehen in der Mitte. Im Browser gemessen: Grund deckend,
  Breite 560 bei 1900 Punkten Fenster, am Telefon unverändert.
- **Damit es nicht wiederkommt:** `blattdeckend.test.ts` liest die
  Quellen - ein Stil namens `blatt` oder `sheet` trägt nicht
  `colors.surface` als Grund.

Stellen: `app/src/components/Syncblatt.tsx`, `app/src/components/Lichtblatt.tsx`, `app/src/components/blattdeckend.test.ts`

### 765. Ein Beamer, der aufwacht, bleibt nicht «nicht erreichbar» ✓ erledigt

(Zuerst als 763 vergeben - siehe 764.)

Gemeldet: «Der Beamer ist hier nicht erreichbar, obwohl er läuft.» Die
Kachel «Beamer Büro» (der XGIMI als Android TV) zeigte «Aus · nicht
erreichbar», während daneben die PlayStation lief und der Beamer ihr
Bild zeigte.

- **Die Ursache, aus dem Code gelesen:** Verliert die Bibliothek
  (`androidtvremote2`) die Verbindung, verbindet sie von selbst neu -
  ausser der Fernseher lehnt die Anmeldung ab. Dann hört sie **für
  immer** auf, und als Ablehnung liest sie jeden Abbruch der
  verschlüsselten Anmeldung. Ein Gerät, das gerade einschläft oder
  aufwacht, bricht sie mittendrin ab. Ein Fernseher stellt nur das Bild
  ab; ein Beamer geht jeden Abend ganz aus und wieder an - und trifft
  es regelmässig. Der Hub schrieb in dem Fall «nicht gekoppelt» in den
  Zustand und tat sonst nichts; es blieb so bis zum nächsten Neustart.
- **Gebaut:** Gibt die Bibliothek auf, wirft der Hub die Geräteschleife
  neu an (`_neu_anlaufen` in `integrations/androidtv.py`). Sie fragt
  zuerst sechsmal im Abstand von zwanzig Sekunden - so lange bleibt
  «gekoppelt» stehen -, und erst wenn es dabei bleibt, gilt «nicht
  gekoppelt»; danach fragt sie alle zehn Minuten weiter.
- **Die Kachel unterscheidet es:** «nicht gekoppelt · Einstellungen →
  Verbindungen» statt «nicht erreichbar», wenn der Fernseher die
  Anmeldung wirklich ablehnt (`offlineSatz` in `lib/funkstille.ts`).
  Vorher sah beides gleich aus.
- **Nicht am Gerät bestätigt:** dass es am Beamer genau dieser Fall
  war. Zeigt die Kachel nach dem Update «nicht gekoppelt», fehlt die
  Kopplung (Einstellungen → Verbindungen → «Fernseher», der Beamer muss
  dabei an sein); bleibt sie bei «nicht erreichbar», obwohl er läuft,
  ist es etwas Drittes.

Stellen: `hub/homepilot/integrations/androidtv.py`, `hub/tests/test_androidtv_kopplung.py`, `app/src/lib/funkstille.ts`

### 768. «Einschalten» klopft auch an ein Gerät, das schweigt – Beamer und PlayStation ✓ erledigt

(766 und 767 sind auf einem anderen Zweig vergeben - Jarvis und Google
Home -, deshalb geht es hier mit 768 weiter.)

Gemeldet: «Der Beamer und die PlayStation sind nicht erreichbar, obwohl
beide nur im Standby sind.» Beim Einschalten: «Beamer Büro: Fernseher
nicht erreichbar – ist er am Strom und im selben Netz?» und
«PlayStation 5: PlayStation nicht erreichbar – ist sie am Strom und im
selben Netz?» Beide am Strom, im Netz, im Standby.

- **Die Ursache, beide Male dieselbe:** Der Hub versuchte das
  Einschalten gar nicht erst, weil das Gerät auf seine Statusfrage nicht
  antwortete. Einschalten ist aber genau der Befehl für ein Gerät, das
  nicht antwortet.
- **Beamer:** Seine Kachel gehört der Android-TV-Integration, und die
  kennt nur die Power-Taste über das Netz - an einem XGIMI, der
  ausgeschaltet nicht im Netz ist (Punkt 753). Der Bluetooth-Wecker,
  der ihn wirklich einschaltet, hing nur am Start einer Beamer-Szene
  und an «ein Gerät ging an». Jetzt fragt die Kachel beim Beamerdienst
  nach (`wecken_fuer` in `core/beamerdienst.py`, `_wecker` in
  `integrations/androidtv.py`): Ist das Gerät der dort eingetragene
  Beamer, stösst «Einschalten» den Wecker an. Ohne eingetragenen Wecker
  sagt die Absage, was fehlt und wo man es einträgt.
- **PlayStation:** Das Weckpaket geht jetzt auch an eine stille Konsole
  hinaus - gezielt und als Rundruf ans Hausnetz, weil eine PS5 im
  Ruhemodus nach ein paar Stunden oft nicht einmal mehr ihre Adresse
  bestätigt und ein gezieltes Paket den Hub dann gar nicht verlässt.
  Danach wartet der Hub acht Sekunden auf ein Lebenszeichen; bleibt es
  aus, nennt die Absage die zwei Schalter an der Konsole, ohne die sie
  im Ruhemodus nicht aufs Netz hört. Auch die Statusfrage geht im
  zweiten Anlauf als Rundruf hinaus, und nach einem Neustart des Hubs
  kennt er den Weckschlüssel der einzigen registrierten Konsole, bevor
  sie das erste Mal geantwortet hat.
- **Die Kachel:** «aus oder im Ruhezustand» statt «nicht erreichbar»
  bei Fernseher, Beamer und Konsole (`offlineSatz` in
  `lib/funkstille.ts`) - der alte Satz hielt davon ab, es zu versuchen.
- **Nicht am Gerät bestätigt:** dass die PS5 im Haus auf den Rundruf
  antwortet. Zeigt die Kachel nach dem Update weiter «aus oder im
  Ruhezustand» und kommt beim Einschalten «Weckpaket gesendet, aber die
  PlayStation antwortet nicht», fehlen an der Konsole die beiden
  Schalter unter Energie sparen → «Im Ruhemodus verfügbare Funktionen».

Stellen: `hub/homepilot/integrations/playstation.py`, `hub/homepilot/integrations/androidtv.py`, `hub/homepilot/core/beamerdienst.py`, `hub/homepilot/core/beamer.py`, `hub/tests/test_playstation.py`, `hub/tests/test_beamerdienst.py`, `app/src/lib/funkstille.ts`

### 769. Drei Abläufe fürs Büro: «PS zocken», «Switch zocken», «Kino Büro» ✓ erledigt

Der Wunsch: je ein Knopf im Büro, der den Beamer und die Konsole
einschaltet, das Lichtspiel der Hue Sync Box startet (Eingang
Playstation oder Nintendo-Switch, Modus Game oder Video), alle Lichter
ausschaltet, die nicht über die Sync Box laufen, und die Google-Box
ausschaltet - «PS zocken» mit dem PlayStation-Zeichen, «Switch zocken»
mit dem von Nintendo.

- **Gebaut:** Der Hub legt die drei Szenen beim Start einmal selbst an
  (`core/spielszenen.py`), weil er genauer weiss als eine Geräteliste,
  welche Lampen «über die Sync laufen»: Das steht im
  Entertainment-Bereich der Hue Bridge (`bereich_lampen` in
  `integrations/hue.py`). Danach sind es gewöhnliche Szenen - in der
  App zu ändern und zu löschen, und gelöscht bleiben sie gelöscht.
- **Die Schritte:** übriges Licht aus, Google-Box aus, Beamer ein (über
  den Wecker, Punkt 768), PlayStation ein, zuletzt die Sync Box mit
  Eingang und Modus in einem Befehl. Der Eingang wird am Namen
  gefunden, den er in der Hue-Sync-App trägt.
- **Das Nintendo-Zeichen:** Die Ionicons haben keines. Ein Szenensymbol
  mit «mdi:» davor kommt aus den MaterialCommunityIcons
  (`lib/szenensymbol.ts`, `components/SzenenSymbol.tsx`); im
  Szenen-Editor stehen Controller, PlayStation und Nintendo jetzt zur
  Wahl.
- **Was nicht geht:** die Nintendo Switch einschalten. Sie hat kein
  Netz, an das man klopfen könnte; «Switch zocken» stellt alles um sie
  herum, die Konsole weckt der Controller.
- **Nicht am Gerät bestätigt:** ob die Sync Box das Lichtspiel
  annimmt, bevor die Konsole ein Bild liefert, und ob die Bridge die
  Lampenliste des Bereichs so herausgibt wie erwartet. Antwortet sie
  nicht, schaltet der Ablauf nur die Lampen ohne Farbe aus (die Spots) -
  im Log steht dann eine Warnung, und die Szene lässt sich in der App
  nachbessern.

Stellen: `hub/homepilot/core/spielszenen.py`, `hub/homepilot/integrations/hue.py`, `hub/homepilot/core/hub.py`, `hub/tests/test_spielszenen.py`, `app/src/lib/szenensymbol.ts`, `app/src/components/SzenenSymbol.tsx`, `app/src/screens/automations/szenen-editor.tsx`

### 770. Ein Update baut nur noch neu, was sich geändert hat ✓ erledigt

Gemeldet: «Es dauert sehr lange, wenn ich auf den Update-Knopf klicke,
bis es fertig ist.»

- **Die Ursache:** Jeder Lauf installierte alles neu. Das Hub-Abbild
  entstand mit `--no-cache` (ffmpeg, tesseract, ein Compiler und
  sämtliche Python-Pakete), und in beiden Bau-Rezepten stand der Code
  vor der Installation - jede geänderte Zeile machte die teure Schicht
  ungültig. Bei der App kam dazu, dass das Skript in jedem Lauf
  Build-Nummer und Commit in die `app.json` schreibt: `npm ci` lief
  also ausnahmslos immer.
- **Gebaut:** Im `hub/Dockerfile` kommen zuerst die Pakete (gegen ein
  leeres Platzhalter-Paket aufgelöst), zuletzt der Code. Das Rezept für
  die App-Abhängigkeiten kopiert erst `package.json` und
  `package-lock.json`, installiert, und holt dann den Rest. Das
  `--no-cache` ist weg; `HOMEPILOT_NO_CACHE=1` in der Zugangsdatei
  bringt es für einen Lauf zurück.
- **Damit nichts veraltet:** Systempakete und Python-Pakete entstehen
  einmal im Monat frisch (`PAKETE_STAND`), yt-dlp einmal am Tag
  (`YTDLP_STAND`) - «ein Update holt die neuste Fassung» bleibt wahr.
- **Der Platz:** Der Bau-Zwischenspeicher wird jetzt gebraucht statt
  nur weggeräumt; sein Deckel steht bei 4 GB statt 2
  (`HOMEPILOT_BAU_CACHE`).
- **Gemessen wird ab jetzt:** Am Ende des Laufs steht «Dauer der
  Schritte» - Code holen, App-Abhängigkeiten, OTA, Web-Fassung,
  Hub-Abbild, App-Builds.
- **Geprüft, aber nicht im Haus:** Das Hub-Abbild auf einem
  Prüfrechner dreimal gebaut - frisch 84 s, unverändert 0 s, mit einer
  geänderten Codezeile 8 s, und der neue Code steckte darin. Das Rezept
  der App ist nicht probegebaut. Wie viel es auf `docker01` ausmacht,
  sagt die Liste der Zeiten nach dem zweiten Lauf (das Skript frischt
  sich erst selbst auf, und der erste Bau legt die Schichten an).
- **Offen:** Web-Fassung und OTA bündeln die App je einmal, und ein
  Update, das nur den Hub berührt, baut die App trotzdem. Ob sich das
  lohnt, zeigen die Zeiten.

Stellen: `hub/Dockerfile`, `deploy/rebuild-hub.sh`, `hub/tests/test_abbild_schichten.py`

### 771. Zwei Hue Bridges: jede Sync Box bekommt ihre eigene

- **Gemeldet:** «PS zocken» startete Beamer und PlayStation, die Sync
  Box im Büro aber lehnte ab: «400: 16 Invalid State … Die Hue Bridge
  ist belegt.» Im Wohnzimmer lief ein Lichtspiel. «Ich habe doch zwei
  Sync Boxen.»
- **Warum:** Die Grenze liegt bei der Bridge, nicht bei den Boxen -
  eine Hue Bridge führt ein Lichtspiel aufs Mal. Beide gleichzeitig
  geht nur mit einer zweiten Bridge für das Büro.
- **Was im Weg stand:** Der Hub führte genau eine Bridge. Ein zweiter
  Eintrag `- integration: hue` legte eine zweite Instanz an und
  verdrängte die erste - die Lampen der ersten Bridge hätten niemanden
  mehr gehabt, der sie schaltet.
- **Gebaut:** Eine Instanz führt alle Bridges (`bruecken_lesen`, wie
  bei den Sync Boxen). Jede Lampe und jede Szene merkt sich ihre Bridge
  (`_heimat`); Befehle gehen dorthin, jede Bridge hat ihren eigenen
  Ereignisstrom, und fällt eine aus, gelten nur ihre Geräte als nicht
  erreichbar. Der Entertainment-Bereich fürs Büro (Punkt 769) wird auf
  allen Bridges gesucht.
- **Dazu:** Scheitert ein Gerät in einer Szene, nennt die App Name und
  Grund statt nur der Kennung (`szenenAbsageSatz`); «Bridge belegt»
  ohne bekannten Halter nennt zuerst die Box, die im Hub nicht
  gekoppelt ist; eine Wecker-Adresse ohne `http://` oder ohne den
  Knopf-Pfad wird ergänzt (`weck_adresse_lesen`).
- **Nicht im Haus geprüft:** Eine zweite Bridge gab es beim Bauen noch
  nicht - geprüft ist mit nachgestellten Bridges.
- **Beim Umzug zu wissen:** Die Lampen bekommen an der neuen Bridge
  neue Kennungen. Sie stehen als neue Geräte da; die drei Büro-Abläufe
  entstehen nicht neu (`einmalig`), ihre Lampen muss man von Hand
  ersetzen. Schritte: `docs/hue-sync.md`.

Stellen: `hub/homepilot/integrations/hue.py`, `hub/tests/test_hue_bruecken.py`, `docs/hue-sync.md`

### 772. Beamer über die Kachel: sofort wecken, danach auf HDMI

- **Gemeldet:** «PS zocken» schaltet Beamer und PlayStation ein, aber
  «es dauert ca. 30 Sekunden, bis der Beamer eingeschaltet ist», und
  «ich muss noch manuell auf HDMI wechseln».
- **Die 30 Sekunden:** Vor dem Wecksignal sah der Hub nach, ob der
  Beamer schon läuft - ein Verbindungsversuch über ADB, der an einem
  ausgeschalteten Gerät bis zu einer halben Minute ins Leere läuft.
  Wer über die Kachel kommt, weiss schon, dass er aus ist: Das Signal
  geht jetzt zuerst hinaus (`gleich` in `_aufwecken`). Was bleibt, ist
  die Zeit, die der Beamer selbst zum Hochfahren braucht.
- **HDMI:** Sobald der geweckte Beamer antwortet, schickt der Hub die
  Befehle aus «Nach dem Einschalten» (`nach_wecken`, Beamer einrichten).
  Vorgabe ist die Taste «HDMI 1» (`input keyevent 243`); eine leere
  Liste stellt es ab. Nur nach dem Wecken über Kachel oder Gerät, nicht
  beim Start einer Beamer-Szene - die zeigt die eigene Anzeige.
- **Die Taste nahm der Halo+ nicht** («es wechselt immer noch nicht
  auf die PlayStation»). Seither fragt der Hub den Beamer selbst nach
  seinem HDMI-Eingang (`dumpsys tv_input`, Vorgabe `hdmi`) und lässt
  dessen Adresse öffnen; die Taste bleibt als Notbehelf. Was geschah,
  steht hinter dem Satz vom letzten Wecken.
- **Am Halo+ ausprobiert:** Den üblichen Aufruf nimmt er nicht an
  («unable to resolve Intent»). Er zeigt HDMI über seine eigene App
  (`com.xgimi.xhplayer/.InputActivity`); ohne die Adresse des Eingangs
  geht sie auf und bleibt schwarz, mit ihr kommt das Bild. Der Hub
  versucht darum beide Aufrufe der Reihe nach (`hdmi_befehle`).

Stellen: `hub/homepilot/core/beamerdienst.py` (`_aufwecken`, `_nach_wecken`), `hub/homepilot/core/beamer.py` (`nach_wecken_lesen`), `app/src/screens/beamer/einstellungen.tsx`

### 773. Der Name sagt, was es ist – «K2 Plus» ist ein Drucker, «Monitore» sind keine Lampe ✓ erledigt

Gemeldet mit Bild: zwei Kacheln mit Glühbirne, «K2 Plus – Licht» und
«Monitore – Licht». «Bei der Karte K2 Plus soll man besser erkennen,
dass der Drucker gemeint ist (Creality K2 Plus) und nicht, dass es ein
Licht ist. Bei Monitore soll man besser erkennen, dass Monitore gemeint
sind.»

Die Wahl «Was ist das?» gab es dafür schon (Punkt 757) - für genau
diesen Drucker gebaut. Nur muss sie jemand finden und für jedes Gerät
einzeln treffen, und «Bildschirm» stand nicht einmal zur Wahl.

- **Der Hub schliesst aus dem Namen**, solange niemand etwas gewählt
  hat (`art_aus_name`, `art_bestimmen` in `core/geraeteart.py`): «K2
  Plus», «Drucker», «Bambu» … wird zum Drucker, «Monitor(e)» und
  «Bildschirm» zum Bildschirm, dazu Ventilator und Ladegerät. Wie bei
  der Wahl ändert sich die Art selbst: kein Licht mehr, also weder
  Glühbirne noch Lichtschein, und bei «alle Lichter aus» geht es nicht
  mit aus. Es zählt der Name, den das Gerät in der App trägt;
  umbenennen wirkt sofort.
- **Eine kurze Liste, mit Absicht.** Lampen heissen oft wie ihr Zimmer.
  Steht im Namen «Licht», «Lampe», «Raum», «Keller» …, wird nicht
  geraten - ein falsch geratener Schalter bliebe bei «alle Lichter aus»
  an.
- **Neu zur Wahl: «Bildschirm»**, mit eigenem Symbol.
- **Eine Wahl gilt immer.** «Licht» für eine Lampe, die jemand
  «Monitore» genannt hat, und auch «Wie gemeldet»: Das ist jetzt ein
  eigener Wert (`gemeldet`), sonst käme das Geratene zurück. Im Blatt
  steht bei einer geratenen Art «Aus dem Namen geschlossen. Stimmt es
  nicht, wähl hier das Richtige.» (`device_art_guessed`).

Stellen: `hub/homepilot/core/geraeteart.py`, `hub/homepilot/core/registry.py`, `hub/homepilot/core/entity.py`, `hub/homepilot/core/hub.py`, `hub/tests/test_registry.py`, `app/src/lib/geraeteart.ts`, `app/src/components/entity/anpassen.tsx`

### 774. Im Hintergrund ruht die Live-Verbindung – das Telefon rechnet nicht mehr in der Hosentasche ✓ erledigt

Gemeldet: «Weshalb braucht HomePilot seit dem letzten oder vorletzten
Update auf iOS so viel Akku?»

- **Gefunden, im Code:** Die Takte der App schweigen im Hintergrund
  seit langem (`hooks/useTakt.ts`), die Live-Verbindung zum Hub aber
  nicht - `useHub` verband beim Zurückkommen neu, schloss beim Weggehen
  jedoch nie. Für sich wäre das harmlos, weil iOS eine App im
  Hintergrund einfriert. Diese hier meldet aber den Standort («ich bin
  zuhause»), und solange das läuft, friert iOS sie **nicht** ein. In der
  Hosentasche nahm sie also jede Meldung jedes Geräts entgegen, rechnete
  einen Bildschirm neu, den niemand sah, und klopfte nach jedem Neustart
  des Hubs alle paar Sekunden wieder an, bis er zurück war. Startete iOS
  die App nur für eine Standortmeldung, verband sie sich dabei ebenfalls.
- **Warum gerade jetzt:** nicht gemessen, aber es passt. In den Tagen
  davor kamen Geräte dazu, die viel melden (Sync Box, PlayStation,
  Beamer), die Kacheln wurden aufwendiger zu zeichnen (Punkt 761), und
  der Hub startete an einem Abend ein Dutzend Mal neu. Der Fehler
  selbst ist älter; teurer geworden ist, was er kostet.
- **Gebaut:** Liegt die App im Hintergrund, schliesst sie die
  Verbindung und öffnet sie nicht von selbst wieder (`verbindungRuht` in
  `lib/verbindungsstand.ts`, ausgeführt in `hooks/useHub.ts`). Beim
  Öffnen verbindet sie neu; die erste Antwort des Hubs ist der ganze
  Stand. Nur «background», nicht «inactive» - wer die Mitteilungen
  herunterzieht, ist gleich wieder da. Und nicht im Browser.
- **Was dadurch nicht fehlt:** Push-Nachrichten und die Karten auf dem
  Sperrbildschirm schickt der Hub über Apple, der Standort geht über
  eine eigene Anfrage. Nichts davon lief über diese Verbindung.
- **Nicht am Telefon gemessen.** Ob das der ganze Mehrverbrauch war,
  zeigt die Akku-Übersicht von iOS ein, zwei Tage nach dem Update:
  «Hintergrundaktivität» bei HomePilot sollte deutlich sinken. Bleibt
  sie hoch, ist der Standort selbst der nächste Verdächtige.

Stellen: `app/src/hooks/useHub.ts`, `app/src/lib/verbindungsstand.ts`, `app/src/hooks/useHubHintergrund.test.tsx`

### 775. In der Hue-App umbenannt, hier noch der alte Name

- **Gemeldet:** An der neuen Bridge eine Szene «Konzentrieren»
  angelegt und in «Arbeiten» umbenannt - «in HomePilot wird aber immer
  noch Konzentrieren angezeigt».
- **Warum:** Der Name einer Szene oder Lampe kam nur beim Anlegen mit.
  Danach blieb er, bis das Gerät gelöscht wurde.
- **Gebaut:** `set_name` in der Registry; die Hue-Anbindung gleicht den
  Namen bei jedem Abgleich mit der Bridge ab (Szenen und Lampen). Der
  in HomePilot selbst vergebene Name bleibt unberührt.

Stellen: `hub/homepilot/core/registry.py` (`set_name`), `hub/homepilot/integrations/hue.py`, `hub/tests/test_hue_szenen.py`

### 776. «Kino Büro» soll auf der PlayStation Plex öffnen

- **Gewünscht:** «Kann man es auch so machen, dass wenn man auf die
  Szene Kino Büro drückt, sich die PlayStation einschaltet und das Plex
  öffnet?» Plex auf dem Beamer selbst fällt weg: Dessen Bild läuft
  nicht durch die Hue Sync Box, das Licht spielte nicht mit.
- **Warum es keinen Befehl dafür gibt:** Die PlayStation startet keine
  App auf Zuruf - DDP weckt, Remote Play drückt Tasten, mehr gibt die
  Konsole nicht her.
- **Gebaut:** Der Befehl `key_sequence` an der PlayStation: eine Folge
  von Tasten und Pausen als Text (`tastenfolge`, rein). Der Hub wartet,
  bis die Konsole läuft, und drückt sie dann (`_folge`). Dazu die
  Schultertasten L1/R1 - ohne R1 kommt man vom Reiter «Spiele» nicht zu
  «Medien». In der App steht der Schritt «Tastenfolge» im Szenen- und
  Ablauf-Editor, mit einem Textfeld.
- **Nicht am Gerät geprüft:** Welche Folge im Büro wirklich bei Plex
  landet, und ob die 8 Sekunden Vorlauf nach dem Aufwachen reichen. Die
  Folge ist blind; die PS5 reiht Medien-Apps nach der letzten Benutzung.

Stellen: `hub/homepilot/integrations/playstation.py` (`tastenfolge`, `_folge`), `hub/tests/test_playstation.py`, `app/src/screens/automations/szenen-editor.tsx`, `app/src/screens/automations/szenengeraete.ts`, `docs/playstation.md`

### 777. Das Widget verliert seinen Szenenknopf nicht mehr, wenn die App im Hintergrund startet ✓ erledigt

Gemeldet mit Bild, einen Tag nach Punkt 774: Im Widget standen nur noch
Haustüre, Alles aus und Alarm. «Weshalb fehlt hier plötzlich die Szene
Kino?»

- **Die Ursache war Punkt 774.** Seit die App im Hintergrund nicht mehr
  verbindet, lädt sie dort auch keine Szenen - die kommen erst nach dem
  Verbinden vom Hub, während die Geräte beim Start aus dem
  Zwischenspeicher da sind. Startet iOS die App für eine Standortmeldung,
  hatte sie also Geräte, aber keine Szenen. `resolveButton` lässt eine
  Szene, die es nicht gibt, still aus der Knopfliste fallen (so soll ein
  gelöschter Knopf verschwinden), und die App schrieb das Widget ohne
  den Kino-Knopf neu. Die Sperre davor fragte nur «ist überhaupt etwas
  da?» - und Geräte waren da.
- **Gebaut:** `useHub` sagt jetzt, ob der Hub die Szenen in diesem Lauf
  schon genannt hat (`scenesGeladen`). Hängt die gewählte Knopfliste an
  einer Szene, schreibt die App Widget, Kurzbefehle und Auto-Ablage
  erst danach (`knoepfeVollstaendig` in `lib/widgetButtons.ts`); bis
  dahin behält das Widget, was es hat. Eine wirklich gelöschte Szene
  fällt weiterhin heraus.
- **Dazu:** Ein Abruf der Szenen ohne Netz leerte die Liste
  (`.catch(() => setScenes([]))`). Jetzt bleibt stehen, was vorher da war.
- **Für das Widget im Haus:** Der Knopf steht in den Einstellungen noch;
  einmal die App öffnen schreibt ihn zurück. Fehlt er danach weiter, gibt
  es die Szene unter dieser Kennung nicht mehr - dann im Widget-Blatt neu
  wählen.

Stellen: `app/src/hooks/useHub.ts`, `app/src/lib/widgetButtons.ts`, `app/src/screens/DashboardScreen.tsx`, `app/src/hooks/useHubHintergrund.test.tsx`

### 778. Mehr Symbole für die Widget-Knöpfe – PlayStation, Nintendo Switch, Beamer und weitere ✓ erledigt

(Im Commit noch als 777 geführt: Die Nummer ging im selben Augenblick
an den Punkt darüber, als eine zweite Sitzung ihn von 776 dorthin schob.)

Gewünscht, mit Bild der Symbolwahl unter «PS zocken»: «Füge hier noch
Icons für PlayStation und Nintendo Switch hinzu und zusätzlich noch
weitere.» Zur Wahl standen 24 Zeichen, keines davon zum Spielen.

- **Zwanzig neue**, 44 insgesamt (`SYMBOLWAHL` in `lib/widgetstil.ts`):
  PlayStation, Nintendo Switch, Spielen · Beamer, Computer, Drucker,
  Kamera, Klingel, Waschen, Laden, Kühlen · Wohnen, Kaffee, Lesen,
  Sport, Party, Gäste, Weggehen, Ferien, Herz.
- **PlayStation:** Apple führt das echte Zeichen (`playstation.logo`).
- **Nintendo Switch:** Ein Zeichen von Nintendo führt Apple nicht. Im
  Widget steht die Konsole zum In-die-Hand-Nehmen
  (`formfitting.gamecontroller.fill`), in der Wahl in der App das
  Nintendo-Zeichen, damit man es erkennt. Das echte Zeichen im Widget
  bräuchte ein eigenes Bild in der Hülle - also einen TestFlight-Build.
- **Kein leerer Knopf:** Ein Zeichen, das das iOS des Telefons nicht
  kennt, zeichnet im Widget nichts. Was jünger ist als iOS 16.1 (das
  Älteste, was das Widget verlangt), trägt seine Fassung (`ab`) und
  steht auf älteren Telefonen nicht zur Wahl (`symbolwahlFuer`). Das
  Zeichen für die Switch gibt es erst ab iOS 18.
- **Geprüft statt geraten:** Ein Test liest Apples Symbolliste
  (`sf-symbols-typescript`, liegt über `expo-quick-actions` bei) und
  prüft jeden Namen und jede Fassung; ein zweiter, dass es jedes
  Zeichen der App wirklich gibt (Ionicons oder, mit «mdi:» davor,
  MaterialCommunityIcons - gezeichnet über `SzenenSymbol`).

Stellen: `app/src/lib/widgetstil.ts`, `app/src/lib/widgetstil.test.ts`, `app/src/components/Widgets.tsx`

### 780. Nach längerem Standby geht der Beamer mit der Szene nicht mehr an

- **Gemeldet:** «Wenn der Beamer auf Standby ist eine Zeit lang,
  schaltet er sich nicht mehr ein, wenn ich die Szene drücke.»
- **Warum (aus dem Code geschlossen, nicht am Gerät gemessen):** Der
  Bluetooth-Wecker ging nur hinaus, wenn die Kachel ihre Leitung zum
  Beamer als geschlossen sah. Fällt der Beamer im Standby vom WLAN,
  schliesst niemand diese Leitung - sie sieht offen aus, die
  Power-Taste verschwindet lautlos, und der Wecker bleibt stumm. Kurz
  nach dem Ausschalten ist der Beamer noch im Netz und hört auf die
  Taste; darum ging es dann.
- **Gebaut:** Bei jedem «ein» fragt die Kachel den Beamerdienst
  (`wecken_fuer(..., sicher=False)`). Der klopft am Port des Beamers an
  (zwei Sekunden, `_im_netz`) und weckt nur, wenn keiner aufmacht - an
  einem laufenden Beamer schaltete das Wecksignal ihn aus.

Stellen: `hub/homepilot/core/beamerdienst.py` (`_im_netz`, `_wecken_falls_weg`), `hub/homepilot/integrations/androidtv.py` (`_wecker`), `hub/tests/test_beamerdienst.py`

### 779. Die Karte der PlayStation liegt nur einmal auf dem Sperrbildschirm ✓ erledigt

Gemeldet mit Bild: dreimal dieselbe Karte «PlayStation 5 -
eingeschaltet» untereinander. «Es kommt immer wieder dies. Dies sollte
doch nur einmal da sein und, wenn die PlayStation z. B. ausgeschaltet
oder im Standby ist, wieder verschwinden?»

Zwei Dinge griffen ineinander, beide im Hub:

- **Die Konsole ging für den Hub mehrmals aus und an.** Gefragt wird
  alle zehn Sekunden mit einem einzelnen UDP-Paket, und ein verlorenes
  hiess sofort «aus, nicht erreichbar» - zehn Sekunden später «an».
  Jetzt braucht es drei unbeantwortete Anfragen in Folge
  (`AUSFALL_GEDULD` in `integrations/playstation.py`). Der Ruhemodus ist
  davon nicht betroffen: Den **sagt** die Konsole, sie antwortet weiter.
  Nur eine, die vom Strom genommen wird, gilt eine halbe Minute später
  als aus.
- **Jedes neue «an» legte eine neue Karte dazu.** Konnte der Hub das
  Ende der alten nicht senden (ihm fehlt das Token der Karte, solange
  das Telefon gesperrt bleibt), lag sie noch - und er startete eine
  zweite. «Lieber eine Karte zu viel» war die Lehre aus «es kommt keine
  Karte mehr»; sie gilt weiter, wenn zwischen Aus und An Zeit liegt.
  Kommt die Art aber innert zehn Minuten wieder, ist die liegen
  gebliebene Karte sicher noch da, und dieselbe gilt weiter
  (`WIEDERKEHR_SEKUNDEN`, `ende_seit` in `core/livekarten.py`).
- **Offen - das Verschwinden.** Beenden kann der Hub eine Karte nur mit
  ihrem Token, und das meldet die App, wenn iOS sie beim Start der Karte
  kurz weckt oder wenn jemand sie öffnet. Ob das auf dem Telefon
  ankommt, zeigt `tvcheck` (in der App unter Prüfwerkzeuge): Steht dort
  bei der Karte kein Token, liegt es daran. Im Code war dafür keine
  Ursache zu finden; es braucht die Ausgabe vom Haus.

Stellen: `hub/homepilot/integrations/playstation.py`, `hub/homepilot/core/livekarten.py`, `hub/tests/test_playstation.py`, `hub/tests/test_livekarten.py`

### 781. «Neon» – das Aussehen von NeonPlan 3D als wählbares Design ✓ erledigt

Gewünscht mit einem Verweis auf die Vorschau von NeonPlan 3D (ein
3D-Grundriss für Home Assistant): «Kannst du dies so umsetzen als
zusätzliches Design zum Auswählen?»

- **Gemessen, nicht geschätzt.** Die Farben stammen aus der laufenden
  Oberfläche der Vorlage (`getComputedStyle` durch ihre Shadow-DOMs):
  Grund `#070B14`, Flächen `#0F1729`, Cyan `#37E0FF` mit fast schwarzer
  Schrift darauf, Text `#E6EEFC` und `#8A9BB8`, Gefahr `#FF6B8B`.
- **Ein Design kann jetzt leuchten** (`schein` in `Form`, gelesen in
  `Card`): statt des grauen Schlagschattens ein Schein rundum in der
  Farbe der Kante. Neonpink hat nur die farbige Linie; hier kommt das
  Licht dazu.
- **Neon**: Nachtblau statt Schwarz oder Grau, deckende Flächen, Kante
  und Schein in Cyan, Kacheln mit 18 Punkt Rundung, Knöpfe mit 12,
  alles Gewählte als Pille.
- **Wo es von der Vorlage abweicht:** Dort heisst Bernstein «brennt».
  Hier bleibt «an» grün wie in jedem Bild, weil Bernstein in dieser App
  die Warnung ist. Die Kante ist kräftiger als dort (Cyan statt
  bläuliches Grau), weil hier viele kleine Kacheln stehen statt weniger
  grosser Tafeln.
- **Bekannte Grenzen:** Die Schriften der Vorlage (Figtree, Bricolage
  Grotesque) sind nicht dabei - die App hat kein Schriftsystem je
  Design. Der Schein ist ein Schatten: Auf Android zeichnet ihn das
  System nicht, und auf iOS kann eine Kachel mit Verlauf oder Kamerabild
  (`overflow: hidden`) ihn beschneiden - am Gerät nicht nachgemessen,
  nur im Browser angesehen. Das 3D-Haus selbst ist ein eigener Punkt.

Stellen: `app/src/theme.tsx` (`neonColors`, `FORM_NEON`, `Schein`), `app/src/components/Card.tsx`, `app/src/lib/themenprobe.ts`, `app/src/screens/SettingsScreen.tsx`, `app/src/api/types.ts`, `app/src/lib/kontrast.test.ts`, `app/src/lib/themenprobe.test.ts`

### 782. Das 3D-Haus – NeonPlan 3D läuft im Hub ✓ erledigt

Gewünscht gleich nach dem Design «Neon»: «Baue das 3D-Haus. Nicht nur
das Design.» Gemeint ist NeonPlan 3D - ein Haus zum Drehen, in dem die
Geräte an ihrem Platz stehen und sich im Bild schalten lassen. Es ist
für Home Assistant gebaut; hier gibt es keinen.

- **Nicht nachgebaut, sondern mitgeliefert.** Die Oberfläche (MIT,
  Fassung 4.1.2) liegt unverändert unter
  `hub/homepilot/haus3d/neonplan/`, jede Datei mit Prüfsumme. Eine
  Brücke (`bruecke.js`) gibt sich ihr gegenüber als Home Assistant aus,
  und der Hub übersetzt: Geräte und Zimmer in dessen Form, Dienste
  zurück in Befehle (`core/haus3d.py`, rein). Der Plan, seine Bilder und
  Wiederherstellungspunkte liegen im Ordner `haus3d` neben der
  Datendatei und reisen in der Sicherung mit.
- **Der Hub entscheidet, nicht die Oberfläche.** Gäste bekommen das Haus
  nicht, jeder sieht nur seine Geräte, zeichnen darf, wer Geräte
  bearbeiten darf und kein Probierkonto ist. Geschaltet wird über
  dieselbe Route wie beim Tipp auf die Kachel - mit Kindersperre,
  Raumschranke und Protokoll. Schlösser und die Alarmanlage sind zu
  sehen, aber das 3D-Haus schaltet sie nie; eine Szene, in der ein
  Schloss steckt, steht nicht zur Wahl.
- **Bezahltes bleibt gesperrt.** NeonPlan verkauft Erweiterungen. Der
  Hub meldet keine Pakete und keine Lizenz und nimmt auch keine an -
  technisch wäre das Freischalten eine Zeile gewesen.
- **Nichts verlässt das Haus.** Die Seite trägt eine
  Content-Security-Policy, die nur die eigene Adresse erlaubt; der Hub
  nennt keine Koordinaten (die Funktion «Umgebung aus der Karte» hätte
  den Standort an einen fremden Kartendienst geschickt) und rechnet den
  Sonnenstand selbst. Verweise nach aussen fragen zuerst. Das Token
  steht in keiner Adresse.
- **Wo es steht:** als Reiter «3D-Haus», wo die senkrechte Leiste steht,
  sonst als Punkt unter «Haus bedienen». Im Browser im Rahmen; ein Tipp
  darin hält das Wandpanel wach.
- **Zwei Schalter, die alte Ansicht bleibt.** «3D-Haus anzeigen» (je
  Person, beim Hub: `haus3dAus` in `/api/prefs`; Einstellungen → Konto →
  «Kacheln») nimmt den Reiter weg, ohne den Plan anzufassen. «Mit dem
  3D-Haus öffnen» (je Gerät: `HubSettings.hausStart`; unter «Fest
  montiert») lässt das Wandtablet im Haus aufmachen und dorthin
  zurückkehren - nur wo das Haus in der App selbst steht (Browser), nie
  im Kindermodus, nie bei ausgeblendetem Haus. Die Entscheidungen sind
  rein und stehen in `app/src/lib/haus3d.ts` (`hausOrt`, `hausHeimat`,
  `hausStartAngebot`), die Reihenfolge der Reiter in
  `lib/reiterordnung.ts`. Wer am Telefon umordnet, wirft das Haus nicht
  aus der Reihenfolge des iPads.
- **Was die Gegenprüfung fand und behoben ist:** Eine Leuchten-Gruppe, in
  der eine Alarmanlage oder ein Schloss steckte, reichte «Ein/Aus» an sie
  weiter - mit dem Haus hätte sich die Anlage aus der Oberfläche scharf
  stellen lassen. Gruppen lassen beide seither aus (`never_switched`,
  `integrations/group.py`) und nehmen sie nicht mehr als Mitglied an. Eine
  Plandatei, die sich nicht lesen liess, galt als «leer» und wurde bei der
  nächsten Speicherung überschrieben; Revisionen liefen nach einer
  zurückgespielten Sicherung rückwärts. Ein schweigendes Gerät hielt alle
  anderen in einem Aufruf auf. Dazu kleinere Dinge: doppelte
  Szenenkennungen, Overkiz-Storen, die als abwesend gemeldet wurden,
  Personen ohne Zustand, ein Weisston, der erst beim zweiten Befehl kam.
  **Nicht nur das Haus betrifft:** Wer die Alarmanlage bisher über eine
  Leuchte «Gehen» scharf schaltete, bemerkt die neue Regel nur über eine
  Warnzeile im Log.
- **Zweite Runde der Brücke (Version 1.5.41):** Das Token stand in der
  Adresse, mit der die App den Browser öffnet, und damit im Verlauf des
  Browsers - ein fertiger Anmelde-Link. Die App übergibt jetzt einen
  Einmal-Code (`core/haus3duebergabe.py`, `uebergabe` und `einloesen` in
  `api/routes/haus3d.py`); `einloesen` steht ohne Anmeldung offen, gehört
  aber nicht ins Internet. Das Token liegt weiter im `sessionStorage` des
  Reiters und damit im Profil des Browsers (UTF-16). Die Änderung der
  letzten 700 Millisekunden geht beim Schliessen und Neuladen nicht mehr
  verloren (`beimVerlassen`, `keepalive`, bis 60000 Byte; darüber legt
  NeonPlan seinen Entwurf an). Die Meldezeile zeigt keine rohe Kennung
  und keinen doppelten Namen mehr; die Warnung vor dem Shop ist auch mit
  Shop-Pfad gegen Nachbar-Hosts festgehalten. Bekannte Grenzen stehen in
  `docs/haus3d.md` (veralteter Entwurf, verlorene Antwort beim Einlösen).
- **Dritte Runde: ein fertiger Plan lässt sich einspielen (Version
  1.5.42):** Ein leeres Haus bot nur den Editor an; wer den Grundriss
  schon als Datei hatte (Sicherung oder einfache Plandatei), musste
  über Editor, Einstellungen und Sicherung gehen. Unter dem leeren Haus
  steht jetzt «Grundriss aus Datei einspielen …» (nur wer zeichnen darf,
  nur solange nichts gezeichnet ist; `dateiKnopfGetippt`, `dateiEinspielen`
  in `bruecke.js`). Die Datei wird auf dem Gerät gelesen, Bilder gehen
  zuerst, dann `backup/import`, nie mit Packs. Der Hub entscheidet unter
  seiner Sperre, ob der Plan noch leer ist (Feld `nur_wenn_leer`, Code
  `belegt`); die mitgelieferte Oberfläche sendet es nie. Was die Gegenprüfung
  in zwei Runden fand: Ein offener Ausgang (5xx, unlesbare Antwort) galt als
  «nichts geändert» und nahm die Vorlage weg, obwohl der Plan lag; das
  Aufräumen nach «belegt» konnte das Bild eines fremden Plans löschen; ein
  beschädigter, formal gültiger Raum machte Haus und Editor unbenutzbar -
  der Hub (`haus3dplan._gestalt`) und die Brücke (`planGestaltSatz`) prüfen
  seither dieselbe Form, nur für Neues; Aussenflächen ohne Eckpunkte,
  Wände ohne Anfang, Räume ohne Namen und Möbel ohne Art gingen erst in
  der zweiten Runde ins Netz. Eine Kompaktregel für niedrige Fenster
  machte die Zeile in schmalen Fenstern bis 2873 Punkte hoch. Bekannte
  Grenzen stehen in `docs/haus3d.md` (Stockwerkshöhe nicht geprüft, sehr
  niedrige Fenster, zwei Geräte mit derselben Datei, Last im fremden
  Editor).
- **Offen geblieben, ausserhalb des 3D-Hauses:** Eine unmögliche Zahl von
  einem Gerät (zum Beispiel 10^401) wirft ausserhalb des Hauses einen
  `OverflowError` (Wächterrunde, Kurzverlauf, Ereignisprotokoll,
  Storenposition) - das braucht ein eigenes Paket am Eingang der Zustände.
- **Was erst die Probe im Browser zeigte:** Im Rahmen galt ein im Reiter
  gemerkter Link vor der Anmeldung der App - nach einem Benutzerwechsel
  lief das Haus als die vorige Person weiter. «Da weitermachen, wo man
  war» stellte einen Gast ins 3D-Haus, wenn vorher der Besitzer dort
  war. Und der Rahmen stand, bevor der Hub gesagt hatte, wer da ist.
- **Bekannte Grenzen:** Auf iPhone und iPad öffnet das Haus im Browser -
  in der App bräuchte es ein natives WebView-Modul, also eine neue
  Laufzeit und einen TestFlight-Build. Ein Plan, nicht mehrere. Was
  Home Assistant voraussetzt, fehlt (Sprachsteuerung, Zeitreise, Ortung,
  Energie-Übernahme). Kein Kamerabild, kein Wetter. Am Bild geprüft ist
  es mit Demo-Geräten in Chromium - nicht auf einem iPad, nicht mit
  Safari, nicht mit den Geräten im Haus. Zeichnen muss man das Haus
  selbst.

Stellen: `hub/homepilot/core/haus3d.py`, `core/haus3dplan.py`, `core/haus3dablage.py`, `core/haus3ddienst.py`, `hub/homepilot/api/routes/haus3d.py`, `hub/homepilot/haus3d/` (`bruecke.js`, `seite.html`, `neonplan/`, `HERKUNFT.md`), `scripts/neonplan_holen.py`, `app/src/screens/Haus3dScreen.tsx`, `app/src/screens/Haus3dScreen.web.tsx`, `app/src/lib/haus3d.ts`, `app/src/lib/reiterordnung.ts`, `app/src/components/Rail.tsx`, `hub/homepilot/integrations/group.py`; Übersicht in `docs/haus3d.md`

### 783. Bestand schliessen - Durchsagen-, Medien- und Kamerabild-Wege, Hub-Adresse ✓ erledigt

Vorbedingung für die Erweiterungen des 3D-Hauses (Kamerablick, Durchsage,
Klang …): Die Gegenlesung maass, dass die Regeln der Befehlsroute auf den
alten Wegen nicht galten. Wer sie umgehen wollte, nahm eine andere Route.

- **Gemessen am Wegwerf-Hub:** `POST /api/media/{id}/fade` stellte für
  einen **Gast** die Küchenbox von 35 auf 100, für ein **Kind** ausserhalb
  seiner Raumschranke und für das **Probierkonto** wirklich;
  `/api/broadcast` und `/voice` prüften nur «darf schalten» - Gast, Kind
  und Probierkonto kamen bis zur Sprachausgabe; ein Gast mit Token
  vergiftete mit `Host: evil.example` die Adresse `hub_base`, unter der
  Alarm, Klingelton, Heimgruss und Beamer-Wecker später den Ton laden; das
  Probierkonto sah Kamerabilder über `snapshot`, `clip` und `stream`.
- **Eine Funktion statt fünf Prüfungen.** `core/zugriff.py` (rein) sagt
  für jedes Konto und Gerät dasselbe wie die Befehlsroute: unsichtbar oder
  unbekannt = 404, Kind und Schloss = 403, Probierkonto = angenommen und
  nicht ausgeführt. Die Befehlsroute benutzt sie selbst (Verhalten
  unverändert, ein Test hält die Gleichheit fest), ebenso Einblenden,
  Umzug, Schlummer, Wecker, Favorit starten, Gruppenmitglieder, die Liste
  der Schlummer-Timer und die Durchsage in drei Fassungen (getippt,
  gesprochen, aufs Band).
- **Durchsagen:** kein Gast, kein Kind (Entscheid: Standard aus, der
  Schalter beim Besitzer folgt mit dem Durchsagen-Blatt), nur sichtbare
  Boxen, «alle» heisst bei Raumschranke «alle sichtbaren» und nie eine
  leere Liste; das Probierkonto macht keinen Ton («Testmodus: Die Durchsage
  wurde nicht gemacht.»). Ins Zugriffsprotokoll: wer welche Box, nie der
  Text. Brand und Alarm bleiben unabhängig.
- **Die Adresse der Boxen** kommt nicht mehr aus dem Host-Kopf eines
  beliebigen Kontos: gemerkt wird nur vom Besitzer und nur eine
  Heimnetz-Adresse oder `push.public_url`; eine früher eingeschleuste
  Adresse gilt beim Lesen nicht mehr.
- **Kamerabilder:** das Probierkonto sieht auf keinem Weg eins (Standbild,
  Aufnahme, Livebild, Clip-Archiv, archivierte Standbilder).
- **Nachbesserung (Prüfer der Stufe):** Das Ereignisblatt des Alarms listete
  Standbilder und Clips ungefiltert, `/api/alarm/bild` und
  `/api/automations/bild` gaben jedes archivierte Bild an jedes Konto mit dem
  Recht heraus - Probierkonto, Gast und Kinder ausserhalb ihrer Zimmer
  eingeschlossen. Jetzt gilt für Clips und Bilder dieselbe Funktion
  (`zugriff.bild_sichtbar`, aus den Metadaten). Dazu: Der Küchen-Timer
  spricht seinen Text nur noch, wenn der Starter durchsagen darf; Jarvis
  (Werkzeug «durchsage» und `lautsprecher`) fragt dieselbe Stelle; Nachtruhe,
  Lautstärkeplan und Favoriten sind für Gäste zu und für das Probierkonto
  nur Test, Wecker und Verlauf nennen nur sichtbare Boxen; Boxen werden vor
  dem Testmodus geprüft; das Protokoll schreibt nach dem Erfolg und nur die
  genannten Boxen. Die Adresse: keine beliebigen Einzelwörter, keine
  Schleife, kein Link-Local; der Besitzer lernt sie schon beim Öffnen der App
  (`/api/me`); die Warnung kommt einmal je Adresse. Der Wächter gegen
  Adresszuweisungen liest rekursiv, mehrzeilig und meldet Aliase. Die App
  zeigt bei einem 404 den Satz des Hubs.
- **Nachbesserung (zweite Runde):** Zwei Wege gingen noch an der Prüfung
  vorbei und weckten das Haus: die Klingelton-Probe
  (`/api/push/doorbell-sound/test`, Ton und Ansage auf jeder Box, für jedes
  Konto) und der **Probealarm** der Brandmeldeanlage (Push an alle, Ton auf
  allen Boxen, Schaltbefehle ohne Kindersperre, auch für Gast, Kind und
  Probierkonto). Die Probe fragt jetzt die Durchsage-Stelle; der Probealarm
  verlangt ein Hausbewohner-Recht, das Probierkonto wird dort nur
  angenommen - der echte Alarm bleibt an keiner Rolle. Dazu: Ein Favorit
  hinter einer unsichtbaren Box lässt sich nicht per `id` überschreiben (wie
  der Wecker); der Favoriten-Start prüft zuerst die Sichtbarkeit des
  Favoriten (kein Unterschied «unbekannt»/«fremd»); der Wecker prüft seine
  Eingabe auch im Testmodus; `pending` nennt nur sichtbare Boxen; die
  Senderliste von TuneIn nimmt das Probierkonto nur an; `/api/timers` gibt
  `sprechen`/`ziele` nicht heraus; die Hub-Adresse wird nie durch eine
  schlechtere ersetzt (Heimnetz vor `push.public_url` vor VPN) und der Satz
  «Adresse unbekannt» sagt, dass auch mit `push.public_url` einmal als
  Besitzer geöffnet werden muss; der Wächter liest jede eigene Datei ausser
  Stilen, Daten, Schriften und Bildern. Vier Mutationen, die ungemerkt
  überlebten, haben je einen Test (Jarvis ohne Nennung, Favoriten-Ziel,
  Wecker des Probierkontos mit unbekanntem Spieler, unbekannte Kennung mit
  Raumschranke). **Der Lautstärkeplan** nennt Boxen: Lesen zeigt nur
  die sichtbaren, Stellen dürfen nur Konten mit dem ganzen Haus (siehe
  `docs/haus3d.md`).
- **Ehrlich gemacht:** `docs/haus3d.md` sagte, die Seite komme «nirgends
  hin als zum Hub». Das stimmt für Verbindungen, nicht für Navigation der
  obersten Ebene (gemessen: `location.href` erreichte einen fremden
  Server; `navigate-to` gibt es in keinem Browser). Ein Wächter
  (`tests/test_haus3d_waechter.py`) hält fest, dass keine eigene
  Brückendatei der Seite eine Adresse zuweist - ausser den zwei festen
  Rückwegen in `zurueck()`. Er ist ein lexikalischer Schutz vor Versehen,
  kein Beweis gegen Absicht.
- **Bekannte Grenzen / offen:** Ein Kind ohne Raumliste sieht auf den alten
  Wegen weiter alle Kameras (der Entscheid «sieht keine» gehört zum
  Kamerablick und ändert die Kacheln der Kinder). Wer nur über eine
  öffentliche Adresse bedient, braucht `push.public_url`; im Haus nach dem
  Einspielen einmal prüfen, ob die gemerkte Adresse noch gilt. Nachtruhe
  und Favoriten dürfen weiter Kinder ändern. Die Durchsage-Kachel der App zeigt
  Gästen und Kindern, die sie noch sehen, «Dafür fehlt die Berechtigung».
  Nur an Demo-Geräten mit abgefangener Sprachausgabe gemessen - nicht an
  echten Boxen, nicht in Safari.

Stellen: `hub/homepilot/core/zugriff.py`, `core/say.py` (`adresse_lernbar`, `adresse_rang`, `adresse_lernen`, `adresse_der_anfrage`, `lautsprecher`), `core/musik.py` (`favorit_ziel`), `api/routes/haus.py`, `api/routes/medien.py`, `api/routes/entities.py`, `api/routes/beamer.py`, `api/routes/alarm.py`, `api/routes/automations.py`, `api/routes/jarvis.py`, `api/routes/push.py`, `api/routes/brand.py`, `api/routes/radio.py`, `core/timers.py`, `core/bildarchiv.py`, `app/src/api/client.ts`, `hub/tests/test_zugriff.py`, `hub/tests/test_haus3d_waechter.py`; Übersicht in `docs/haus3d.md`

### 784. Die gemeinsame Grundlage der eigenen Erweiterungen des 3D-Hauses ✓ erledigt

Das tragende Gerüst, das die fünf eigenen Funktionen des 3D-Hauses später
gemeinsam benutzen (Kamerablick, Bildschirme, Wetterlage, Durchsage,
Klang): eigene Fassungen dessen, was NeonPlan als bezahlte, signierte
Erweiterungen verkauft. NeonPlan bleibt unverändert unter `neonplan/`; was
HomePilot dazu schreibt, liegt **neben** `bruecke.js`. **Keine der Funktionen
selbst ist gebaut** - das Gerüst zeigt nichts und setzt, solange niemand
darauf baut, nichts in Gang.

- **Ein Lader.** `ERWEITERUNGEN` in `bruecke.js` ist eine feste Liste von
  Namen mit je einem ausgeschriebenen `import()`; der Hub liefert jede
  Datei als Einzelroute (`EIGENE_SKRIPTE`, ohne Pfadparameter, ohne
  Anmeldung wie `bruecke.js`). `seite.html`, `pruefsummen.json`,
  `HERKUNFT.md` und jeder andere Name bleiben darüber unerreichbar. Der
  Bestandstest «genau ein Import» ist auf die feste Liste verallgemeinert
  (jede Datei der Liste liegt neben der Brücke, hat eine Route und steht
  in beiden Listen), nicht aufgeweicht.
- **Die Bühnenhilfe `buehne.js`.** Eine Schleife (nach NeonPlans Bild, im
  Leerlauf 3 Schritte in der Sekunde), `anmelden(name, ebene)` mit Wurzel
  in der Bühne (`pointer-events:none`), Wiederanhängen nach Editor → 3D,
  Ist-Höhe der Etage statt des Ziels von `floorBase`, «keine Etage» bei
  «Alle Etagen», eine Probe auf die acht benutzten Felder des Engine-Objekts
  bei jedem Schritt (fehlt eines, ruhen die Ebenen still), EINE
  «Sichtbar?»-Prüfung (Fläche, `IntersectionObserver`, `visibilityState`)
  und EIN Taktgeber, EIN Aufräumen beim Abmelden (`blob:`, Ablagen,
  Ebenen, Dock, Hörer), die Gruppe «HomePilot» im Dock von NeonPlan
  (`.fp3d-overlay`; mit Ausweichleiste in der Bühne).
- **Wächter und Routentest über alles, was später dazukommt.** Der Wächter
  liest jede Datei im Ordner ausser `neonplan/` (Markup, zweiter Weg ins
  Netz, Navigation, Token in Adressen, Speicher, Rückschau, die Namen der
  gesperrten Verträge, Beschriftungen der Bezahl-Erweiterungen,
  Importe); Ausnahmen von `bruecke.js` mit genauer Zahl. Der Routentest geht
  über alle Routen unter `/api/haus3d/` (401 ohne und mit falschem Token und
  mit `?token=`, 403 Gast; offen nur `einloesen` und `ws`, namentlich), der
  Quelltextwächter gegen `dispatch_command`, `by_token`,
  `sessions.identity`, `scenes.activate` über alle `haus3d*`-Routen- und
  Dienstdateien. **Anwendungsfehler der Erweiterungs-Routen sind nie 401,
  403 oder 429** (die Brücke deutet diese hausweit als Zutritt verloren und
  Bremse): 404, 409 oder 422; ein Test liest den Quelltext als Syntaxbaum
  (auch `HTTPException(401, …)`, `status.HTTP_429_…`, Konstanten,
  Zuweisungen an `.status_code`; Unlesbares zählt als Fund) und fragt zur
  Laufzeit mit Unsinn.
- **Nachgebessert nach der ersten Prüfung** (Zwischenstand 2): Die Schleife
  hat eine Fehlergrenze (ein werfendes `ms()` eines Takts hielt vorher
  alle Ebenen an), ein Takt tickt nie schneller als einmal je Sekunde, die
  Gruppe «HomePilot» bricht um und bleibt auch mit fünf Knöpfen bei 390 und
  320 px im Fenster, der Pfadriegel der Brücke dekodiert den Abfrageteil
  (`?%74oken=x`; ein wörtliches `%` im Wert wie `50%25` geht durch) und weist
  `?token` ohne `=` und `//` ab (mit der echten Funktion getestet, nicht mit
  einer Abschrift), die Verdrahtung von 401/403/429
  an den Erweiterungen hat einen Test, und die Wächter erkennen mehr
  Schreibweisen (Statuscodes, Packnamen, `DOMParser`).
- **Nachgebessert nach der zweiten Prüfung** (Zwischenstand 3): Der Pfadriegel
  dekodiert Paar für Paar und lässt ein wörtliches `%` im Wert durch
  (`50%25`; vorher warf er dort, eine spätere Klang-Suche hätte bei «100 %»
  nie angefragt), roh bleibt jedes `%` ohne Paar abgewiesen; der Bühnentest
  hält den Riegel gegen einen zweiten Wecker (`neu()` im `zeichnen`) und
  den Fehlerzähler beim Anhängen; die Wächter kennen `camera_wall`/`cameraWall`
  und eine Statuszahl als Argument einer Hilfsfunktion (`_absage(429)`); die
  Doku nennt die Dock-Breite je Knopfzahl, die Ruhelage der Ringe («unter
  einem Pixel») und die Wurzel-Regel von `gehaengt`.
- **Gemessen** (Chromium, zwei Etagen, 1180 × 820 / 820 × 1180 / 390 × 844,
  Demo-Hub): Ringe auf den Pins (beim Gleiten 0 px, im Ruhezustand unter einem Pixel); beim
  Gleiten der Etage in 17 von 18 Bildern der Ist-Wert (nie das Ziel, das um
  bis zu 6 m danebenläge); «Alle Etagen» ohne Ring; Ebene und Dock
  überleben Editor → 3D; Dock ohne Überdeckung; verborgener Rahmen: in 60 s
  null Zeichnungen, Takte und Anfragen; Abmelden räumt alles auf; Probe
  schaltet ab und wieder ein. **Nicht gemessen:** Safari/WebKit, echte
  iPhones und iPads, Wandtablets, ein im Hintergrund verdeckter Reiter am
  echten Browser (nur mit gefälschtem Dokument geprüft).

Stellen: `hub/homepilot/haus3d/buehne.js`, `hub/homepilot/haus3d/bruecke.js` (Abschnitt «Eigene Erweiterungen», `ERWEITERUNGEN`, `WERKZEUG`, `erweiterungenRufen`), `hub/homepilot/api/routes/haus3d.py` (`EIGENE_SKRIPTE`), `hub/homepilot/haus3d/HERKUNFT.md`, `hub/tests/test_haus3d_buehne.py`, `hub/tests/js/buehne_harness.mjs`, `hub/tests/js/bruecke_erweiterung_harness.mjs`, `hub/tests/test_haus3d_erweiterungen.py`, `hub/tests/test_haus3d_waechter.py`, `hub/tests/test_haus3d_paket.py`, `hub/tests/test_haus3d_api.py`; Übersicht in `docs/haus3d.md` («Die gemeinsame Grundlage der eigenen Erweiterungen»)

### 785. Wetterlage im 3D-Haus (eigene Fassung) ✓ erledigt

Die zweite der fünf eigenen Funktionen des 3D-Hauses (nach dem Gerüst,
Punkt 784): das Wetter draussen als Bild im Haus - HomePilots eigene
Fassung dessen, was NeonPlan als bezahlte Erweiterung verkauft. NeonPlans
Wetter-Felder und -Funktionen bleiben unberührt (am laufenden Bild:
`viewer.weather` leer, sein Regen unsichtbar); beschriftet ist mit eigenen
Namen, im Dock der Knopf «Wetterlage» in der Gruppe «HomePilot».

- **Quelle.** `integrations/weather.py` fragt zusätzlich Bewölkung, Wind,
  Böen und Windrichtung ab und legt einen Block `now` an (`jetzt_block`,
  rein); alle bisherigen Schlüssel bleiben. Die Feldnamen stammen aus dem
  Wissen über Open-Meteo, **nicht aus einem Abruf**: Lehnt der Dienst sie
  mit 400 ab, fragt der Hub mit `temperature_2m,weather_code` allein nach
  und schreibt eine Warnzeile - Wetterkarte, Regenvorwarnung, Giessen und
  Winterlage fallen nicht aus, weil das Haus Wind zeichnen will (so schrieb
  es die Gegenlesung vor; der Entwurf hatte die Abfrage nur erweitert).
- **Übersetzung** (`core/haus3dwetter.py`, rein, in `mypy-sauber.txt`):
  `WMO_BILD` kennt genau die Codes von `weather.WMO` (ein Test hält es
  fest); es blitzt nur bei 95, 96, 99; 82 regnet stark ohne Blitz (die
  Quelle ordnet ihm das Gewittersymbol zu); Hagel nur im Gewitter; die
  Winter-Codes ergeben Schnee oder Eisregen. Dazu Windstärke, Richtung nach
  Plan-Welt (gedreht um `settings.north`), ein Satz mit Temperatur und
  Wind in Worten, und die Sonnenhöhe in Grad (die Koordinaten verlassen
  den Hub nie).
- **Route** `GET /api/haus3d/wetter`, lesend, `no-store`, Eingang wie
  `bewohner()` (Kopf Pflicht, `?token=` 401, Gast 403). Auch **ein Kind mit
  Raumschranke sieht das Wetter** (Entscheid des Nutzers; das Wetter hat
  keinen Raum und ist nicht sensibel - die Geräteliste der App zeigt es einem
  solchen Kind **nicht**, das 3D-Haus bewusst schon, ein Test hält beides
  fest): `darf_wetter_sehen` gilt nur für die Art Wetter, die Route
  sucht nur Wetter-Entitäten heraus, und ein Test hält fest, dass dasselbe
  Kind das Wohnzimmer weiterhin nicht sieht. Es wird nie ein Wetter
  erfunden: nicht erreichbar, älter als zwei Stunden oder unbekannter Code
  heisst `lage: null` mit Grund, und die Seite zeichnet nichts. Nie
  Koordinaten, Ortsname oder Kennung in der Antwort (Test); das Wetter
  bleibt aus `stand`.
- **Seite** (`wetter.js`, neben `bruecke.js`, auf der Grundlage aus Punkt
  784: keine eigene Schleife, keine eigene Sichtbarkeitsprüfung, kein
  eigenes Dock): zwei Leinwände hinter und vor dem Haus (`pointer-events:none`),
  Himmelstönung, Wolkenbank, Nebel, Niesel, Regen, Starkregen, Schnee,
  Eisregen, Blitze, Wind; höchstens 600 Teilchen in Weltkoordinaten, ein
  Dach-Gitter nach Etage (nur sichtbare, fast deckende Etagen, Ist-Höhe) mit
  Aufprallringen, im Rundgang und bei «Bewegung reduzieren» nur die
  Tönung, ein Wächter über die Zeichenzeit, 20 Bilder in der Sekunde,
  Takt alle 120 s und nur sichtbar. Die Wanderung der Wolkenbank läuft nur,
  solange die Bank angezeigt wird (sonst tickte Chromium die Animation eines
  `display:none`-Elements auf dem Hauptfaden: 6 bis 8 % einer CPU bei klarem
  Himmel); das Fenster setzt sich über die Oberkante von NeonPlans Dock.
- **Stufen und Fenster.** aus / sparsam / voll und der Schalter «Blitze»
  je Gerät im Speicher der Seite (`homepilot.haus3d.wetter`, in
  `SPEICHER_SCHLUESSEL` und `docs/einstellungen.md`); «sparsam» (Regen aus) als
  Voreinstellung auf Wandgeräten (`WERKZEUG.wandgeraet()`) und geteilten
  Wandtablets; Leerlauf auf Wandgeräten nach drei Minuten; Vorschau nur auf
  diesem Gerät; Blitze nur im Gewitter, mit Mindestabstand 6 s, höchstens
  zwei Spitzen je Sekunde, Aufhellung gedeckelt (0,16 / 0,05).
- **Tests.** 74 Hub-Tests (`test_haus3dwetter.py`: Tabelle gegen `weather.WMO`,
  Lage, Satz, `wetterbild` mit allen Gründen, Quelle mit nachgebauter
  Antwort, mit und ohne die neuen Felder, Rückfallanfrage bei 400, Route mit
  allen Rollen) und 55 Seiten-Tests (`test_haus3d_wetter.py`, `wetter.js` in
  node mit der echten Datei: Dach-Gitter, Blickpunkt, Blitzkurve und
  Abstand, Tönung, Windrichtung gegen den Hub, Zeichenplan, Antwort
  prüfen; Paket: keine gesperrten Namen, die gelesenen Felder kommen im
  NeonPlan-Bündel vor; mit einer Attrappe der Bühnenhilfe auch, was die Datei
  beim Hub anfragt, wie sich das Fenster über das Dock legt und was eine
  Berührung am Wandgerät tut). Zwanzig Mutationen im Wegwerf-Worktree wurden rot
  (u. a. Raumschranke für Kinder, 82 blitzt, Alter, Ortsname in der Antwort,
  Rückfallanfrage, Geist-Etagen im Gitter, Blitzabstand, «Bewegung
  reduzieren», Voreinstellung am Wandgerät, Teilchendeckel, Tönungsdeckel,
  Windrichtung, `setWeather` und `fetch` in der Datei, Wetter im Stand); zwei
  waren zuerst nicht rot (Geist-Etage über einem deckenden Stockwerk, Wetter
  in `ARTEN` bei einem Besitzer) und bekamen dafür einen Test. Die zweite
  Gegenprüfung fand vierzehn weitere, die grün blieben (u. a. `weiter` ohne
  Abfrage oder bei jedem Stand, geteilte Tablets, Berührung, Doppelabruf,
  Boden aus ausgeblendeter Etage, Nebensätze im kompakten Fenster); alle
  achtundzwanzig der Nachbesserung sind jetzt rot. Und `weiter` fragte bei
  jedem Stand nach (ohne WebSocket kein Takt von 120 s): nun nur nach einer
  Pause oder frühestens nach 60 s.
- **Gemessen** (Chromium, Software-GL, Wegwerf-Hub, zwei Etagen, 1180 × 820,
  390 × 844, 320 × 568, 820 × 1180): alle Zustände, Drehen, Zoomen und
  Pin-Tipp gehen durch die Leinwände, Editor → 3D hängt die Ebenen neu,
  «Alle Etagen», Rundgang (nur Tönung), verborgener Rahmen 150 s: null
  Zeichnungen, null Anfragen; Takt 120 s; Rollen (Kind mit Raumschranke ja,
  Gast 403); Tag und Nacht; «Bewegung reduzieren»; Leerlauf; Blitzabstand
  (13 Blitze in 150 s, kleinster Abstand 7 s); CSP 0 Verstösse, keine
  Seitenfehler. **Nicht gemessen:** Safari/WebKit, echte Geräte und
  Wandtablets, die echten Open-Meteo-Feldnamen (am ersten Lauf im Haus im
  Hub-Log nachsehen), ein Wetter am Haus statt für Zell.

Stellen: `hub/homepilot/core/haus3dwetter.py`, `hub/homepilot/integrations/weather.py`, `hub/homepilot/api/routes/haus3d.py` (`haus3d_wetter`, `EIGENE_SKRIPTE`), `hub/homepilot/haus3d/wetter.js`, `hub/homepilot/haus3d/buehne.js` (`SPEICHER_SCHLUESSEL`), `hub/homepilot/haus3d/bruecke.js` (`ERWEITERUNGEN`, `WERKZEUG`), `hub/tests/test_haus3dwetter.py`, `hub/tests/test_haus3d_wetter.py`, `hub/tests/js/wetter_harness.mjs`; Übersicht in `docs/haus3d.md` («Wetterlage im 3D-Haus»)

### 786. Kamerablick im 3D-Haus (eigene Fassung) ✓ erledigt

Die dritte der fünf eigenen Funktionen des 3D-Hauses (nach dem Gerüst,
Punkt 784, und der Wetterlage, Punkt 785): wo die Kameras hängen, was sie
zuletzt gemeldet haben und - auf Wunsch - ein Standbild. HomePilots eigene
Fassung dessen, was NeonPlan als bezahltes Kamera-Cockpit verkauft; dessen
Felder, Menüpunkte und Befehle (`camera-look`, `camera-wall-*`,
`lookThrough`, `frame_source`, `pictures`) fasst die Datei nicht an und
beantwortet sie nicht. Beschriftet ist mit eigenen Namen: im Dock der Knopf
«Kamerablick» in der Gruppe «HomePilot», im Fenster «Zuletzt bewegt» und «Im
Blickfeld».

- **Übersetzung** (`core/haus3dkamera.py`, rein, in `mypy-sauber.txt`):
  `ansicht` (Zustand, Bewegung, Erkennungen; eine Erkennung gilt höchstens
  300 s, eine laufende ohne Zeitpunkt ist «jetzt»), `spur` (Kamerafolge, Bruch
  bei mehr als 120 s Lücke, nichts Älteres als 300 s), `sichtfeld` (an den
  Wänden der Etage gekappt; 90°/4,5 m, bei einer Deckenkamera 360°/3 m;
  `dx = -sin(r)`, `dz = cos(r)`), `im_feld`, `bild_erlaubt` (Reihenfolge Gast,
  nicht freigegeben, Probierkonto, offline, privat - wer die Kamera nicht
  sehen darf, erfährt nichts über ihren Zustand), `kameraplaetze`,
  `geraeteplaetze`, `im_blick` (Namen nur sichtbarer Geräte),
  `kameras_sichtbar_fuer` (Gast nein, **Kind ohne Raumliste keine Kamera**),
  `Protokollpause` (30 s je Konto, Kamera und Art).
- **Bildablage** (`core/haus3dbild.py`): je Kamera ein Abruf beim Controller in
  1,5 s, gleichzeitige Abrufe zusammengelegt, Breite nur auf feste Stufen
  320/640/960/1280, ein neues Rohbild verwirft die alten Verkleinerungen,
  höchstens 48 Kameras, nur JPEG/PNG bis 12 MB, Fehler nicht gemerkt,
  Pillow nur wenn vorhanden (sonst geht das Original hinaus).
- **Routen** (`api/routes/haus3d.py`): `GET /api/haus3d/kameras` (`no-store`),
  `GET /api/haus3d/kamerabild/{kennung}?breite=` (**eine** 404 für «gibt es
  nicht» und «nicht freigegeben»; **Probierkonto 403** mit dem Satz der übrigen
  Bildwege - es sieht auf keinem Weg ein Bild; 409 offline/privat; `?token=`
  401) und `POST /api/haus3d/kamerazugriff` (das Zugriffsprotokoll: einmal je
  Öffnen, über `hub.audit`, 30 s gedämpft, kein Bild, kein Text; das
  Probierkonto hinterlässt keine Spur). Dieselbe Sichtbarkeit wie der Stand
  (`sichtbar()`, ein Test vergleicht die Mengen für Besitzer, Bewohner, Kind
  mit und ohne Raumliste, Probierkonto und geteiltes Tablet). Kein
  Anwendungsfehler ist 401/403/429; der Wächter von Punkt 784 kennt als
  einzige 403-Stelle der neuen Routen das Probierkonto-Recht an der Bildroute
  (`ERLAUBTE_STELLEN`). `plan_lesen()` am Dienst statt eines Griffs in
  `hub.haus3d._building`.
- **Seite** (`kamera.js`, neben `bruecke.js`, auf der Grundlage aus Punkt 784:
  `anmelden`, Taktgeber, `sichtbar()`, die Gruppe «HomePilot»): Marker mit
  Abzeichen (Person, Tier, Fahrzeug, Paket, nur solange frisch), Fächer und
  Spur auf einer Ebene vor den Pins, Marker und Fenster oben; die Wand (Kacheln,
  vier Schalter) und das Blatt (grosses Standbild, Zustand, Erkennungen mit Alter,
  «Im Blickfeld», Spur mit ehrlichem Satz: die Reihenfolge der Meldungen, kein
  gemessener Weg). Standbilder im Takt (Wand ~3 s, Blatt ~1,5 s) als Blob mit
  `Authorization`-Kopf, mit `createImageBitmap` auf eine Zeichenfläche (kein
  `<img>`, keine `blob:`-Adresse), die **Content-Security-Policy bleibt
  unverändert**. Lage alle 5 s, nur wenn etwas gezeigt wird und nur sichtbar;
  im verborgenen Rahmen null Anfragen und null Zeichnungen. Marker nach der
  Ist-Höhe der Etage (`z.basis`), nicht dem Ziel von `floorBase`; Kegel und
  Spur ruhen beim Ziehen. Geteiltes Wandtablet: alles aus; Wandgerät: Wand und
  Blatt schliessen nach drei Minuten ohne Berührung, Hörer nur dort und nur
  solange offen. «Livebild öffnen» an NeonPlans Kamerakachel öffnet das eigene
  Blatt (`WERKZEUG.beiMehrInfo`, neuer Haken der Brücke). Einstellungen je
  Gerät unter `homepilot.haus3d.kamera` (`SPEICHER_SCHLUESSEL`,
  `docs/einstellungen.md`).
- **Kachelbild in NeonPlans Raumblatt: nicht gebaut, bewusst.** Es ginge nur
  über `entity_picture` in `kern.states` (gegengeprobt: mit einer `data:`-URL
  zeigt die Kachel das Bild); «Livebild öffnen» führt aber ohne ein Bild im
  Zustand in das eigene Blatt - das ist der Weg. Wer es doch will: Rechteprüfung
  davor, nur `data:`, nur solange das Raumblatt offen ist.
- **Tests.** 100 Hub-Tests (`test_haus3dkamera.py`: Fächer, Wände, Spur,
  Erkennungen, Rechte, Bildablage mit und ohne Pillow, Protokollpause), 62
  Routentests (`test_haus3d_kamerarouten.py`: sieben Konten, Gleichheit von
  `stand` und `kameras`, «Im Blickfeld» ohne Namen unsichtbarer Geräte, `?token=`
  401, Gast 403, Probierkonto kein Bild und kein Controller-Abruf, eine 404,
  Zugriffsprotokoll genau einmal je Öffnen, Antwort ohne Adresse und Kennung
  im Hub, kein Weg zu `dispatch_command`) und 63 Seiten-Tests
  (`test_haus3d_kamera.py`, `kamera.js` in node mit der echten Datei und einer
  Attrappe der Bühnenhilfe: Einstellung, Antwort prüfen, Texte, Projektion,
  wann gefragt wird, Wand, Blatt, Protokoll genau einmal, Bilder aus,
  geteiltes Tablet, Leerlauf, Aufräumen, späte Antwort, verborgenes Haus;
  Paket: keine gesperrten Namen und Beschriftungen, kein `<img>`, keine
  `blob:`-Adresse, kein Zugang in einer Adresse, keine eigene Schleife).
  Von 28 Mutationen im Wegwerf-Worktree (Kind ohne Raumliste sieht Kameras,
  Bild fürs Probierkonto, Reihenfolge der Bildrechte, Protokoll ohne Dämpfung
  oder fürs Probierkonto, Breite nicht gerundet, Erkennungen ewig frisch,
  Spur ohne Bruch, Token in der Adresse, Controller-Abruf je Bild,
  gespiegelte Richtung, Hörer am Fenster, geteiltes Tablet mit Markern,
  Bitmaps nicht freigegeben, Token im Bildpfad, Haken nimmt Unbekannte,
  Marker auf der Ziel- statt der Ist-Höhe, Marker in «Alle Etagen», `blob:`-Adresse)
  wurden alle rot. Fünf waren zuerst nicht rot (Protokoll je Abfragerunde,
  verborgenes Haus mit offener Wand, zu lange Leerlaufzeit, Token-Muster,
  Knopf bei Konto ohne Kameras) und bekamen dafür je einen Test oder eine
  schärfere Szene.
- **Gemessen** (Chromium, Software-GL, Wegwerf-Hub mit vier Probe-Kameras,
  zwei Etagen, 1180 × 820 und 390 × 844): Marker gegen den Pin eines Geräts auf
  demselben Punkt in Ruhe, beim Zoomen und nach dem Drehen 0 bis 1 Pixel (beim
  Gleiten der Etage 13 bis 16 Pixel hinterher, 600 ms danach wieder 0); Drehen,
  Zoomen und Tipp gehen durch; «Alle Etagen»; Editor → 3D; Wand und Blatt auf
  beiden Grössen (auf dem Telefon sass das Blatt zuerst auf dem Dock);
  verborgener Rahmen 60 s: null Anfragen, null Zeichnungen; Rollenmatrix in API
  und Browser; geteiltes Tablet mit Leerlauf nach 195 s; «Livebild öffnen»;
  Last am Hub (12 Betrachter, 2160 Anfragen, 12 Abrufe beim Controller je
  Kamera in 21 s); CSP 0 Verstösse, keine Seitenfehler, kein `?token=`.
  **Nicht gemessen:** Safari/WebKit, echte Kameras und die Grössenparameter von
  Protect, Wandtablets, ein echter Grundriss.
- **Offen** (siehe `docs/haus3d.md`, «Grenzen»): Ein Kind ohne Raumliste sieht auf
  den alten Wegen der App (Kacheln, Bildrouten) weiter alle Kameras - der
  Entscheid gilt für das 3D-Haus.
- **Zweite Runde (Nachbesserung nach zwei unabhängigen Prüfungen).**
  - *Zugriffsprotokoll:* hing allein am POST der Seite. Jetzt schreibt auch die
    Bildroute (eine Zeile je Betrachtung, `bild_ausgeliefert`), ein Konto hat ein
    Stundenbudget von 120 Zeilen am gemeinsamen Puffer (`ZEILEN_JE_STUNDE`), die
    Seite merkt Gemeldetes je Kamera (späte Kameras und das Wiederöffnen der
    Wand melden nach), wiederholt einen verlorenen POST bis dreimal und
    lässt eine unbekannte Kennung weg statt die ganze Anfrage zu verwerfen. Der
    Docstring der Route sagt nicht mehr, als die Technik hält.
  - *Rechte:* das geteilte Wandtablet zeigt keine Namen und Zustände mehr, bis
    «Auf diesem Gerät einschalten» gedrückt ist (und fragt den Hub vorher
    nicht - bis auf die eine erste Frage, die klärt, dass das Gerät geteilt ist); das Blatt beachtet den Schalter «Zuletzt bewegt»; Bild- und
    Protokollziele kommen aus derselben Liste wie die Kacheln (`wandKameras`).
  - *Bild:* ein ausbleibendes Bild bekommt «Bild vor N s» und wird abgeblendet,
    statt wie ein Livebild stehen zu bleiben; Marker haben ein Ziel von 44
    Punkten (Kreis 30); Wand und Wetterfenster schliessen einander
    (`fensterGruppe` in `buehne.js`); auf dem Telefon rückt das Blatt aus
    «Livebild öffnen» nach oben und die Wand tritt zurück; die Schalterreihe
    ist auf kleinen Fenstern einzeilig.
  - *Pillow* steht im Extra `bild` (Dockerfile und `pyproject.toml`), der Hub
    warnt einmal, wenn es fehlt. Der 413-Satz nennt die wirkliche Grenze.
  - *Tests:* Mutationen, die in der ersten Runde grün blieben (Namen unsichtbarer
    Geräte, Kind im WebSocket, Probierkonto-Flags und -Reihenfolge, Wand
    wieder öffnen, Bitmap-Freigabe, Kennungsmuster, Logzeile), sind rot; 30
    Mutationen im Wegwerf-Worktree, alle rot.
  - *Bewusst nicht gebaut:* ein Filter im Plan (`building/get` nennt die
    Kameraplätze jedem Konto - NeonPlan zeichnet nichts davon, und ein Filter
    liesse beim Speichern durch ein Konto ohne Kamerarecht die Kameras aus dem
    Plan fallen); die sehr kleinen Fenster (320 × 568: Wand rund 107 Punkte) sind
    nutzbar, aber knapp, als Grenze festgehalten. Safari/WebKit bleibt
    ungeprüft.
- **Dritte Runde (Nachbesserung nach der zweiten Prüfung).**
  - *Wand nach dem Blatt:* Die Behebung der «Wand schaut über dem Blatt
    hervor» (die Wand wird auf dem Telefon bei offenem Blatt verborgen) hatte
    eine Regression: Nach dem Schliessen des Blatts blieb die Wand unsichtbar,
    obwohl sie als offen galt (Knopf leuchtete, Bilder liefen weiter, der
    erste Tipp schloss sie, erst der zweite öffnete sie), weil die Bühne das
    Fenster nur bei einer Änderung neu legt. `blattZu` legt es jetzt selbst
    neu; der Harness-Fall hatte die Bühne nach dem Schliessen von Hand neu
    zeichnen lassen und den Fehler damit verdeckt. Dieselbe Fehlerklasse
    an der Nachbarstelle: Tippt jemand auf dem Telefon bei offenem Blatt auf
    «Kamerablick», ging die Wand auf und blieb verborgen - jetzt schliesst das
    Blatt (`wandTritZurueck`, rein; ein Test je Richtung).
  - *Kleine Fenster:* Im niedrigen Fenster (Bühne unter 300 Punkten, Telefon
    quer: 193) liegen die Kacheln in **einer** Reihe zum seitlichen Wischen
    (`wandGitterStil`), und das Bild im Blatt bekommt eine Obergrenze und
    steht eingepasst (`blattBildHoehe`) - vorher verschwand die zweite Reihe
    unter dem Rand, und das Bild füllte mit 16:9 mehr als das Blatt hoch ist.
    Bei 320 × 568 bleibt es eng (Wand rund 107 Punkte; Grenze unverändert,
    Begründung in `docs/haus3d.md`).
  - *Lage nur, wenn etwas gezeigt wird:* Der Tipp auf «Kamerablick» und
    `weiter()` fragten auf dem gesperrten geteilten Tablet den Hub nach
    Namen, die die Wand gar nicht zeigt; eine Stelle (`lageNoetig`) gilt für
    Takt, `weiter()` und Öffnen. Gemessen: 1 Frage beim Start, danach keine.
  - *Stundenbudget:* Ist es verbraucht, schreibt der Hub einmal je Stunde und
    Konto eine Warnzeile (`protokollbudget_leer`, `Protokollpause.budget_hinweis`)
    - ohne Kennung einer Kamera. Vorher schwieg das Protokoll ohne jede Spur.
  - *Pillow* steht ausdrücklich in `dev` (die CI installiert `.[dev]`; es kam
    nur zufällig über python-roborock herein), ein Test hält es fest.
  - *Doku:* drei veraltete Aussagen richtiggestellt (das Wandtablet fragt
    «gar nicht», die erste Runde der Rollenmessung, die Zahl der Tests); das
    Willkommensfenster von NeonPlan am Telefon steht unter «Grenzen».
  - *Tests:* fünfzehn Mutationen (Wand nach dem Blatt, Rückzug immer/nie, Knopf bei
    offenem Blatt, Gitter und Bildgrenze nicht gesetzt oder nie, Lage ohne
    `lageNoetig` bei Öffnen und bei `weiter()`, Budgethinweis nie/immer/ohne
    Merken, Pillow nicht in `dev`) im Wegwerf-Worktree, eine blieb zuerst grün
    (Bildgrenze nicht auf die Fläche gesetzt) und bekam eine Prüfung.

Stellen: `hub/homepilot/core/haus3dkamera.py`, `hub/homepilot/core/haus3dbild.py`, `hub/homepilot/core/haus3ddienst.py` (`plan_lesen`), `hub/homepilot/api/routes/haus3d.py` (`sichtbar`, `haus3d_kameras`, `haus3d_kamerabild`, `haus3d_kamerazugriff`, `EIGENE_SKRIPTE`), `hub/homepilot/haus3d/kamera.js`, `hub/homepilot/haus3d/buehne.js` (`SPEICHER_SCHLUESSEL`), `hub/homepilot/haus3d/bruecke.js` (`ERWEITERUNGEN`, `WERKZEUG.beiMehrInfo`), `hub/tests/test_haus3dkamera.py`, `hub/tests/test_haus3d_kamerarouten.py`, `hub/tests/test_haus3d_kamera.py`, `hub/tests/js/kamera_harness.mjs`; Übersicht in `docs/haus3d.md` («Kamerablick im 3D-Haus»)

### 787. Bildschirmbild im 3D-Haus (eigene Fassung) ✓ erledigt

Die vierte der fünf eigenen Funktionen des 3D-Hauses (nach dem Gerüst,
Punkt 784, der Wetterlage, Punkt 785, und dem Kamerablick, Punkt 786): Ein
Fernseher oder Monitor im gezeichneten Haus zeigt, was auf dem echten läuft -
die Farbe der App, ihren Namen und die Titelzeile; stattdessen eine
**gezeichnete Tafel**, wenn ein Fühler es verlangt, oder ein
**Kamera-Standbild**. HomePilots eigene Fassung dessen, was NeonPlan als
bezahlte Bildschirm-Erweiterung verkauft; deren Felder und Befehle fasst die
Datei nicht an und beantwortet sie nicht. Beschriftet ist mit eigenen Namen:
im Dock der Knopf «Bildschirmbild» in der Gruppe «HomePilot», im Fenster
«Quelle» mit «Automatisch», «Kamera», «Fühler-Regeln», «Aus».

- **Kein Bild im Modell, eine Ebene darüber.** Je Bildschirm eine Zeichenfläche
  in der Bühne vor `.fp3d-labels`, mit `matrix3d` (Homographie) auf die
  Bildfläche gestellt, `pointer-events:none`: Drehen, Zoomen und Tippen gehen ans
  Haus. Die Bildfläche je Möbelart (`tv_wall`, `tv_board`, `desk`) rechnet die
  Seite mit den Massen von NeonPlan 4.1.2, gemessen an dessen Möbeln; ein Test
  hält die drei Formeln gegen das mitgelieferte Bündel fest, damit eine
  Auffrischung rot wird, nicht das Bild falsch. Sichtbar je Bild: gewählte Etage
  (in «Alle Etagen» nichts), Vorderseite (positive Fläche), im Bild, in Ruhe, und
  eine **Strahlenprobe** (7 × 5 Punkte, `viewer.rayAt`): **mehr als 15 Prozent
  verdeckt = kein Bild**, ganz oder nicht. Bei Sprüngen über 8 Pixel wird
  ausgeblendet, 150 ms nach dem Stillstand kommt das Bild zurück; nach
  Editor → 3D findet die Seite das Haus selbst wieder. Fehlt ein Feld von
  `viewer`, schaltet sich die Ebene still ab (das Blatt bleibt).
- **Inhalt.** Automatisch: App-Farbe (Tabelle der bekannten Apps, sonst eine
  stabile Hash-Farbe, abgedunkelt bis weisse Schrift 4,5 : 1 erreicht), App-Name,
  Titelzeile und der **Anfangsbuchstabe des Titels**; **kein Cover aus dem Netz**,
  kein Proxy (Entscheid des Nutzers). Zwillinge, Geisterbild und Konsolen wie bei
  der Live-Karte (`core/livekarten.py`, wiederverwendet). Kamera: Standbild alle
  5 s (im Blatt 3 s) über die **vorhandene Bildablage und die Route
  `kamerabild`** des Kamerablicks, mit denselben Rechten, ein Bild je Kamera auch
  bei mehreren Bildschirmen. Fühler-Regeln: bis 6 je Bildschirm, die erste
  zutreffende gilt, die Tafel **gezeichnet** (Palette, sechs Symbole, Text bis 24
  Zeichen), Fühler nur `sensor` und `binary_sensor` - nie Schloss, Alarmanlage
  oder Kamera. **Kein Kamerabild auf dem echten Fernseher** (kein Schaltweg).
- **Das Blatt** öffnet über den gemeinsamen Verteiler (`WERKZEUG.beiMehrInfo`,
  Punkt 786; Kamera und Bildschirm hängen sich ein, Lautsprecher können
  folgen): Vorschau, was läuft, Zustand, für Berechtigte der Abschnitt «Quelle».
  Es schaltet nichts. Ein Tipp auf einen nicht verknüpften Fernseher geht an
  NeonPlans eigenes Gerät (unverändert); solche Bildschirme erreichen das Blatt
  über die Liste im Fenster.
- **Hub** (`core/haus3dbildschirm.py`, rein, in `mypy-sauber.txt`; `bildschirme.json`
  im Ordner `haus3d` über `core/haus3dablage.py`; `bildschirme_lesen` und
  `bildschirme_setzen` am Dienst unter der Sperre des Plans): `GET
  /api/haus3d/bildschirme` (`no-store`; **ein Gerät, das das Konto nicht sieht,
  kommt nicht vor**; `regeln` und `auswahl` nur für Berechtigte), `PUT`/`POST`
  `/api/haus3d/bildschirme` (höchstens 16 KB, **nur `darf_zeichnen`**, Probierkonto
  403, 422 mit Satz bei falscher Form, 503 bei Plattenfehler - die einzige 403 ist
  das Recht), `POST /api/haus3d/bildschirmblatt` (eine Logzeile je geöffnetem
  Blatt, nie je Bild, ohne Namen und Titel; unsichtbarer Bildschirm 404).
  Grenzen der Einstellung: 40 Bildschirme, 6 Regeln, Texte bis 24 Zeichen,
  Farbe nur aus der Palette, das Möbel muss im Plan stehen. Plan und
  `furniture` werden dafür weder gelesen noch geschrieben. Kein Eintrag in
  `DIENSTE`/`ARTEN`, keine Änderung an `_abspieler`, `packs/list`, `license/get`.
- **Rechte.** Probierkonto: **kein Kamerabild** (`kamerabild` 403, die Ebene zeichnet
  die Farbfläche, ohne Satz), Speichern 403. Kind mit Raumliste: nur Bildschirme
  und Kameras seiner Räume; Kind ohne Raumliste: keine Kamera. Eine Quelle, die
  das Konto nicht sehen darf, fällt **ohne Spur** auf «Automatisch» zurück; ein
  Zwilling, den es nicht sieht, spendet nichts. Gast 403. Geteiltes Wandtablet:
  Ebene von sich aus **aus**, einschaltbar; ein Wandgerät schliesst Ebene und
  Blatt nach drei Minuten ohne Berührung; im verborgenen Rahmen null Anfragen und
  null Zeichnungen. Einstellung je Gerät unter `homepilot.haus3d.bildschirme`
  (`SPEICHER_SCHLUESSEL`, `docs/einstellungen.md`).
- **Tests.** Tests des reinen Moduls (`test_haus3dbildschirm.py`), Routentests (`test_haus3d_bildschirmrouten.py`: alle Konten, Gleichheit von
  `stand` und `bildschirme` je Konto, `?token=` 401, Gast 403, Probierkonto kein
  Bild, PUT nur mit Recht, ein Blatt - eine Logzeile; die Auswahl kappt Kameras und Fühler je bei 200 und sagt, wie
  viele fehlen), Seiten- und Paket-Tests
  (`test_haus3d_bildschirm.py` mit `tests/js/bildschirm_harness.mjs`: die echte
  Datei in node, Fläche je Art mit festen Zahlen, Homographie, Vorderseite,
  Urteile, Zeichnen, Blatt, Rechte, verborgenes Haus; Paket: keine gesperrten
  Namen und Beschriftungen, keine Adresse nach aussen, kein Markup, kein `<img>`,
  kein Token in einer Adresse, CSP unverändert, Prüfung des NeonPlan-Bündels
  und der gelesenen `viewer`-Felder), dazu Tests der Ablage und des Dienstes (die Zahlen
  stehen hier nicht: Sie veralten mit jeder Nachbesserung, `pytest --collect-only` zählt
  sie). Kein Satz einer Fehlermeldung wiederholt, was der Aufrufer schickte: Der Name
  eines unbekannten Feldes mit einem Surrogat machte aus der 422 eine 500 (Nachbesserung
  3), darum steht er nicht im Satz - ein Test je Stufe der Verschachtelung.
  **55 Mutationen** im Wegwerf-Worktree (15-Prozent-Grenze, Vorzeichen der
  Vorderseite, drei Flächenformeln, Sprung, Ruhe, Leerlauf, Bildtakt, Haken
  beansprucht alles, Probierkonto bekommt Bild, PUT ohne Recht, Quelle ohne
  Sichtprüfung, Regeln ohne Sichtprüfung, Schloss als Fühler und als gebundenes
  Gerät, Palette, Textlänge, Regelzahl, 16 KB, Kontrast, erste/letzte Regel,
  Geisterbild, Zwillinge, `media-src`, Token, Markup, `eval`, `<img>`, direktes
  `fetch`, Bezahlnamen, gesperrte Namen, Schaltweg, eigene Schleife, fehlende
  Listeneinträge, Blatt je Aufruf und für fremden Bildschirm): 52 waren sofort
  rot. Zwei blieben grün und bekamen einen Test (Kontrastschwelle stand nur als
  Name im Test, eine fremde Adresse im Skript war nicht verboten), die dritte
  (`bilderHolen` ohne eigene Sichtbarkeitsprüfung) ist ein gleichwertiger
  Austausch, weil der Taktgeber dieselbe Prüfung schon macht - als doppelter
  Boden gelassen.
- **Gemessen** (Chromium, Software-GL, Wegwerf-Hub mit Demo und Probe-Kameras,
  Plan mit zwei Etagen und je einem `tv_wall`, `tv_board`, `desk`; 1180 × 820 und
  390 × 844): Ecken der Abbildung gegen die gerechneten höchstens 0,015 px
  (iPad) und 0,011 px (Telefon); Fläche der Abbildung gegen die Formel 0,6 px²;
  gemalte Pixel gegen das Polygon: Hüllrechteck innerhalb 1 px; Vorderseite über
  fünf Drehungen 0 Abweichungen von 20; Etagenregel (EG, OG, «Alle Etagen»,
  Raum); Verdeckung mit einem Schrank davor in neun Ansichten, Urteil gleich
  der unabhängigen Probe (57 Prozent verdeckt: kein Bild, 8,6 und 0 Prozent:
  Bild); Durchgriff (Drehen, Zoomen, Tipp meldet `hass-more-info`, das Blatt
  öffnet, eine Protokollzeile); Editor → 3D dreimal; Bildabrufe je Kamera alle
  5,07 s, zwei Kameras für drei Bildschirme, im Blatt alle 3 s; verborgener
  Rahmen 60 s: null Anfragen, null Zeichnungen (auch mit offenem Fenster und
  Blatt); Rollenmatrix in API und Browser (alle Konten); geteiltes Tablet mit
  Ruhe nach 195 s; Nachführung: beim Ziehen keine Bilder, 1,7 s nach dem
  Loslassen wieder alle vier (die Kamera von NeonPlan gleitet nach), beim Zoomen
  nach 0,16 s; Leerlauf: 2,6 Prozent einer CPU mit Ebene und vier Bildern gegen
  0,7 Prozent ohne; CSP 0 Verstösse, keine Seitenfehler, kein `?token=`.
  **Nicht gemessen:** Safari/WebKit, echte Fernseher und Kameras, grosse
  Pläne, Möbel mit `variant`, ein Wandtablet im Leerlauf.
- **Entscheide, die vom Entwurf abweichen.** Die Bildbreite ist 320 statt 240
  (der Hub rastet auf 320/640/960/1280; 240 hätte dasselbe Bild geliefert und
  teilt sich so die Stufe mit der Kamerawand). Ein gebundenes Gerät, das nicht
  sichtbar ist, lässt den ganzen Eintrag weg. Wer einrichtet und einen Fühler
  nicht sehen darf, verliert diese Regel beim Speichern.
- **Nachbesserung** (nach der Gegenlesung, vierzehn Befunde): Ein Kamera-Standbild
  gilt höchstens 30 Sekunden (`bildFrisch`, beim Abruf **und** beim Malen - hängt der
  Controller oder bleibt der Takt aus, steht kein eingefrorenes Bild auf dem
  Fernseher); im Blatt-Takt (3 s) holt nur die Kamera des offenen Blatts, alle
  anderen bleiben bei 5 s (`bildFaellig`); die Ruhe räumt einmal auf, nicht bei jedem
  Takt; die Probe-Entscheidung «Probe geht nicht heisst kein Bild» (`verdecktAus`) und
  die Quelle ohne Bildrecht (`wirksameQuelle`: «Automatisch», kein Satz über eine
  Kamera, die der Betrachter nicht sieht) sind reine Funktionen mit Test. Der Hub
  lehnt beim Speichern eine Kamera oder einen Fühler ab, die der Einrichtende nicht
  sieht (422), dazu Surrogate und nicht endliche Zahlen mit deutschem Satz; die
  Listen sind gekappt (40 Bildschirme, 200 Kameras/Fühler) und sagen im Blatt, wie
  viele fehlen (`ausgelassen`). Der Doku-Commit hatte rund 110 fremde Zeilen von
  `docs/haus3d.md` gelöscht - zurückgeholt, ein Test hält die Abschnitte fest.
  Neue Tests: Zwilling im Zimmer, das das Konto nicht sieht (Route), Körpergrenzen,
  Blatt-Pause je Konto, Sperre bei zwei gleichzeitigen Einstellungen, 14 Szenen im
  Harness (Etage, Basis, Ruhe, Hörer, Knopf, Wiederholung des Blatt-Logs, Fristen,
  Alter beim Malen). Mutationen: 48 Änderungen an einer Kopie, 46 sofort rot; die
  grüne «Alter beim Malen» bekam einen eigenen Test und ist nun rot, die andere
  (`bilder_ok` in der Kamerafrage des Speicherns) ist gleichwertig, weil ein
  Probierkonto vorher an `darf_zeichnen` scheitert - als zweiter Riegel gelassen.
- **Offen** (siehe `docs/haus3d.md`, «Grenzen» und «Am Gerät zu prüfen»): die
  Pixelprobe bei jeder Auffrischung von NeonPlan, Safari/WebKit, echte Geräte.

Stellen: `hub/homepilot/core/haus3dbildschirm.py`, `hub/homepilot/core/haus3dablage.py` (`bildschirme_lesen`, `bildschirme_schreiben`), `hub/homepilot/core/haus3ddienst.py` (`bildschirme_lesen`, `bildschirme_setzen`), `hub/homepilot/api/routes/haus3d.py` (`bildschirm_lage`, `haus3d_bildschirme`, `haus3d_bildschirme_setzen`, `haus3d_bildschirmblatt`, `EIGENE_SKRIPTE`), `hub/homepilot/haus3d/bildschirm.js`, `hub/homepilot/haus3d/buehne.js` (`SPEICHER_SCHLUESSEL`), `hub/homepilot/haus3d/bruecke.js` (`ERWEITERUNGEN`), `hub/tests/test_haus3dbildschirm.py`, `hub/tests/test_haus3d_bildschirmrouten.py`, `hub/tests/test_haus3d_bildschirm.py`, `hub/tests/js/bildschirm_harness.mjs`; Übersicht in `docs/haus3d.md` («Bildschirmbild im 3D-Haus»)

### 788. Durchsage im 3D-Haus (eigene Fassung) ✓ erledigt

Die fünfte Funktion der eigenen Erweiterungen des 3D-Hauses, die dritte mit
Blatt (nach Kamerablick, Punkt 786, und Bildschirmbild, Punkt 787): Zimmer
antippen, Satz antippen, der Lautsprecher im Zimmer spricht. HomePilots eigene
Fassung dessen, was NeonPlan als bezahltes Durchsagen-Modul verkauft; deren
Felder und Befehle fasst die Datei nicht an. Beschriftet ist mit dem eigenen
Namen **«Durchsage»** (Dock-Gruppe «HomePilot», Blatt-Kopf); kein Name einer
Bezahl-Erweiterung, kein gesperrter Menüpunkt, «Durchsagen» im Plural nur als
Satz («Durchsagen machen die Erwachsenen im Haus.»), nie als Knopf.

- **Blatt** (`haus3d/durchsage.js`, neben `bruecke.js`, über `ERWEITERUNGEN` und
  `EIGENE_SKRIPTE` geladen; `anmelden()`, der gemeinsame Taktgeber, `sichtbar()`
  und die Dock-Gruppe aus Punkt 784): Ziele «Dieser Raum», «Alle Zimmer», je
  Etage, «Wo sich etwas bewegt»; die Zeile «Geht an: …» mit den Boxen und den
  ausfallenden Zimmern samt Grund; Sätze (Zimmer, meine, Standard), Freitext nur
  wenn der Hub `freitext_moeglich` sagt, Lautstärke 30/50/70/90 (70 vorgewählt,
  Kinder höchstens 70); ⚙ nur für Berechtigte (Ruhezeit je Zimmer, Sätze je Zimmer,
  nur Besitzer der Kinderschalter). Position fest an `body`, z-index 800,
  deckend, unter Meldungen (900) und Rückfrage (1100); auf dem iPad links neben
  dem Dock, auf dem Telefon als Bodenblatt; die Höhe endet über dem Dock
  (`dockOben`). Das Zimmer kommt aus `viewer.roomId` über die Zuordnung des Hubs
  (`etagen[].plan` mit der `area_id`), nie über den Namen im Plan. Schliesst 5 s
  nach gelungenem Senden, wenn nicht getippt wird; auf einem Wandgerät (Einstellung
  «Wandpanel» der App, nicht das Konto) nie von selbst offen (60 s). Ereignis `homepilot:durchsage-oeffnen { raum }` als
  Vertrag für die Lautsprecher-Karte (Stufe 6); es hängt noch nichts daran.
- **Hub** (`core/haus3ddurchsage.py`, rein, in `mypy-sauber.txt`; Ablage in
  `core/haus3ddienst.py`; Routen `api/routes/haus3ddurchsage.py`): `GET`, `POST`
  `/api/haus3d/durchsage` und `…/ruhe`, `…/saetze`, `…/verlauf`, `…/einstellung`.
  Gesendet wird **je Box gleichzeitig** (höchstens 8, 15 s Frist) über die
  **Befehlsroute der Kachel**; `ton.zustand_merken` **vor** jeder Lautstärke,
  `ton.durchsage_zurueck` danach als eigene Aufgabe (nicht im Testmodus), eine
  Sperre je Box, Doppeltipp 3 s, 8 je Minute. Anwendungsfehler sind 409/422/404, nie
  401/403/429 (Ausnahme: die Rechte-403 `durchsage_recht_fehlt`, im Wächter-Test
  namentlich erlaubt). Log: eine Zeile je Durchsage, nie Text, nie Namen.
  `say.audio_fuer(hub, text, nur_lokal)` ist aus `speak()` herausgelöst; die
  Regel «Freitext nur mit Piper» steht in der Route, nicht in `speak()`.
- **Rechte** (Entscheide des Nutzers): Kinder dürfen **nicht**, ausser der
  Besitzer schaltet «Kinder dürfen Durchsagen machen» ein (Haushaltsschalter,
  Standard aus, nur `manage_users`, gilt für 3D-Weg **und** `/api/broadcast`);
  dann nur eigene Zimmer, nur feste Sätze, nie Freitext, nie Ruhezeit übergehen.
  Gäste 403 überall. Das Probierkonto sieht das Blatt, macht aber keinen Ton und
  ruft keine Box (Testmodus), richtet keine Ruhezeit ein (403). Geteilte
  Wandtablets wie ein Bewohner, mit Ruhezeit, ohne Übergehen **und ohne die
  Ruhezeit einzurichten** (nach der Prüfung: sonst schaltete man sie vor dem Senden
  aus). Cast-Fernseher
  (`has_screen`) und Gruppen nie Ziel. Eigene Sätze je Zimmer persönlich
  (`durchsageRaeume`, 8 je Zimmer, 200 Zeichen). Verlauf **ohne Text**: «gesendet
  an <Ziel> um <Zeit>», 10 Zeilen, 7 Tage, löschbar, nur die eigenen.
- **Ruhezeit je Zimmer** gilt auf **drei** Wegen, ausser bei Brand und Alarm:
  Blatt, Durchsage-Kachel der App (`geruht` in der Antwort, 409 wenn alle Boxen
  ruhen, `ruhe_uebergehen` nur als Feld, **kein Knopf in der App**) und Abläufe
  (Aktion `broadcast`, ausgenommen Auslöser Rauch- oder Gasmelder **an** und
  Alarmanlage **im Alarm** - «dringend» gab es als Wort nicht, es heisst jetzt
  `ist_dringend` und prüft den Zustand, nicht die Art). Einrichten nur mit
  `edit_devices`, nie das Probierkonto, nie ein Wandtablet. Gilt auf **drei** Wegen;
  Szenen, Timer-Ansagen, Heimgruss, Klingelton-Ansage, Jarvis, Konsolenwache und
  Watchdog sprechen weiter direkt (bei Szenen Absicht: eine Szene kann aus einem
  Alarm-Ablauf kommen; ein Wächter-Test ordnet jede sprechende Datei mit Grund ein).
  Eine Kamera, die Rauch *hört* (`detected_smoke_alarm` an), ist dringend wie ein
  Rauchmelder (`ist_dringend` fragt die Brandmeldeanlage). Sobald **irgendwo** Ruhezeit gilt, schweigen auf den alten
  Wegen auch Gruppen und Boxen ohne Zimmer, und «Alle Zimmer» nimmt zimmerlose
  Boxen nicht mit (`irgendwo_ruhe`).
- **Nachbesserung nach der Prüfung** (zwei unabhängige Prüfer, Recht und Bild):
  ein einzelnes Surrogat in einem Satz (`"a\ud83d"`) legte den Hub lahm (jeder
  weitere Schreibvorgang scheiterte) - jetzt 422 (`kodierbar`, `schreibbar` auch an
  `PUT /api/prefs` und `/api/houseprefs`, `/api/broadcast`), und `DataStore._write`
  ersetzt ein einzelnes Surrogat beim Schreiben durch U+FFFD (nicht durch die `\uXXXX`-Schreibweise,
  die den Giftwert nach einem Neustart zurückgebracht hätte); eigene Sätze (Zimmer, persönlich)
  sind **Freitext** und brauchen ohne Piper den Vorrat (nur die sechs festen Sätze
  gehen ohne); kein vorgewähltes «Alle Zimmer» mehr (kein Ziel, Sätze gesperrt);
  Doppeltipp-Platz wird freigegeben, wenn nichts hinausging; ein Kind spricht auch auf
  dem alten Weg höchstens mit 70; der Verlauf nennt die erreichten Zimmer; das Blatt
  rückt auf niedrigen Fenstern (844 × 390) nach oben statt den Dock zu überdecken; die
  Zeitfelder der Ruhezeit stehen in einer eigenen Zeile (AM/PM nicht abgeschnitten).
- **Zweite Nachbesserung** (die Prüfer der zweiten Runde): Die Falle mit dem einzelnen
  Surrogat stand an jeder Route, die einen Namen annimmt (`PUT /api/entities/{id}/meta`,
  Zimmer umbenennen) - jetzt eine **Zwischenschicht vor allen Routen**
  (`api/unschreibbar.py`, 422), und `DataStore` ersetzt das Zeichen durch U+FFFD statt es
  als `\uXXXX` zu verewigen; Freitext kommt nicht mehr in den Vorrat (`say-cache`);
  Zimmer- und persönliche Sätze sind ohne lokale Stimme grau (`saetze_gesperrt`) und der
  Hinweis stimmt; ein Kind ohne eigene Zimmer bekommt keine Zimmerliste und `senden: false`;
  das Blatt beginnt unter dem Chip-Streifen statt 62 pt darunter (offene Einstellungsleiste
  von NeonPlan); die tote Vorschau-Flagge ist weg; die Doku sagt «drei Wege» und das
  Leerlauf-Schliessen hängt am Wandpanel der App, nicht am Konto.
  Ausserdem Tests für Lücken: «fester Satz plus Anhang» (Kind), die Grössenprüfung der
  Sätze, `ohne_zimmer` nur der sichtbaren Boxen, `no-store` an der Sende-Antwort,
  eine Kamera ist dringend, wenn sie Rauch hört (`detected_smoke_alarm` an), sonst nie. Die Tests sind am alten Stand rot und die Lückentests
  gegen je eine Mutation (22 Mutationen, alle rot).
- **Dritte Runde.** Die Zwischenschicht `api/unschreibbar.py` erkennt auch einen JSON-Körper
  in UTF-16/32 (NUL-Bytes im Körper heissen «genau lesen») und fängt eine zu tiefe
  Verschachtelung ab (`RecursionError`, vorher eine 500 vor der Anmeldung). Körper über
  4 MiB gehen ungeprüft durch - ein Bild oder eine Sicherung ist kein Name; wer dort
  ein Surrogat einschleust, trifft nur den Speicher bis zum Neustart, nie die Platte.
  Das Blatt legt sich neu, wenn NeonPlans Einstellungsleiste erst nach dem Öffnen aufgeht.
  Neue Tests für sechs Lücken (Grossschreibung des Escapes, PATCH/DELETE, Kreis in den
  Daten, Sicherung ohne Giftzeichen, Kind ohne Zimmer, Hinweis nur bei offenem Schalter),
  je an einer Mutation rot belegt.
- **Tests.** `test_haus3ddurchsage.py` (reines Modul), `test_haus3d_durchsagerouten.py`
  (alle Konten als Rollenmatrix, Piper-Regel mit und ohne Stimme, Verlauf ohne
  Text, Ruhezeit je Weg, parallel statt nacheinander, Zustand vor der
  Lautstärke, Sperre je Box, Doppeltipp, die Sperre nach einer gescheiterten
  Durchsage wieder frei, kein `dispatch_command` ausserhalb der Befehlsroute),
  `test_haus3d_durchsage.py` mit `tests/js/durchsage_harness.mjs` (die echte
  Datei in node: Ziele, Zimmer aus der Zuordnung, Lautstärken, Blatt, Verlauf,
  Rechte, verborgenes Haus, Ereignis, Wandtablet), dazu Tests im Paket und im
  Wächter (gesperrte Namen und Beschriftungen, keine Adresse nach aussen, kein
  Markup, kein Token in einer Adresse, CSP unverändert, gemeinsamer Lader nicht
  doppelt), im Dienst, in `say` und in `zugriff`. Die Zahlen stehen hier nicht
  (`pytest --collect-only` zählt sie). **60 Mutationen** im Wegwerf-Worktree
  (Ziel-Eigenschaften, Nachlauf, Kamerafenster, Ruhezeit, Übergehen je Rolle,
  Piper-Regel, Zustand, Parallelität, Testmodus, Kinderschalter, Sperre, Doppeltipp,
  Text im Log, Ruhezeit auf den alten Wegen, Zuordnung nach Namen, Verlauf mit
  Text, Wandtablet, Ereignis im verborgenen Haus, Token in der Adresse): 57 sofort
  rot, drei grün und danach mit je einem Test rot: «Freitext ohne Piper» (die
  Stimme wird **vor** dem Ziel geprüft), «Sperre nie gegeben» (nach einer
  gescheiterten Durchsage ist die Box wieder frei) und «Zimmer über den Namen im
  Plan» (ein Hub-Zimmername ist keine Plan-Kennung). Der erste Lauf war ungültig
  (die Doku fehlte im Worktree, alles rot) und wurde wiederholt.
- **Gemessen** (Chromium, Software-GL, Wegwerf-Hub mit Demo und sechs nachgebauten
  Cast-Lautsprechern, Plan mit zwei Etagen, 1180 × 820, 390 × 844, 1024 × 600): Blatt
  340 × 508 im Fenster und ohne Überdeckung von Dock, Etagenkarten und Raumblatt;
  bei 1024 × 600 überdeckte es zuerst «Anzeige», «Zeitreise» und «Zurück» - behoben
  mit `dockOben`, danach keine Überlappung. Senden: genau ein `play_url` je Box,
  «Alle Zimmer» fünf Boxen je einmal, Lautstärke 70; mit Nachtruhe-Deckel 40 wird
  aus 90 ein 40. Blatt nach 4,2 s offen, nach 6 s zu. Ziehen und Zoomen gehen bei
  offenem Blatt durch. Editor → 3D dreimal. Verborgener Rahmen 60 s: null
  Anfragen, null Zeichnungen. Rollenmatrix am Hub und im Browser mit allen acht
  Konten. CSP 0 Verstösse, 0 Seitenfehler, 0 Anfragen nach aussen, 0 mit `token=`.
  **Nicht gemessen:** Safari/WebKit, echte Cast-Boxen, echte Stimmen, die Tastatur
  auf dem Telefon; die Zeiten der Cast-Boxen sind eine Annahme.
- **Entscheide, die vom Entwurf abweichen.** Doppeltipp und Mengenbremse sind ein
  409 statt eines 429 (die Brücke deutet 429 hausweit als «gebremst»). Kinder
  bekommen nur die festen Standardsätze, nicht Zimmer- und persönliche Listen
  (eine Liste, die das Kind selbst schreiben könnte, wäre ein Weg für Freitext).
  Der Kinderschalter sitzt nur im Blatt, nicht in den Einstellungen der App (die
  bleibt unberührt). Ein getippter Satz, der zufällig im Vorrat liegt, geht auch
  ohne Piper. Auf den alten Wegen sind alle Boxen ruhend ein 409. Auf dem Telefon
  ist der Dock-Knopf nur vor der Raumwahl erreichbar (NeonPlan blendet sein Dock
  bei offenem Raum aus); das löst Stufe 6.
- **Offen** (siehe `docs/haus3d.md`, «Durchsage im 3D-Haus» und «Am Gerät zu
  prüfen»): Jarvis-Durchsage ohne Raumschranke und Küchen-Timer von Gast oder Kind
  mit freiem Text (beides aus Punkt 783 benannt, nicht angefasst), der Schalter «Kinder
  dürfen Durchsagen machen» an Timer und Jarvis, Safari/WebKit, echte Boxen und
  Stimmen.

Stellen: `hub/homepilot/core/haus3ddurchsage.py`, `hub/homepilot/core/haus3ddienst.py` (Durchsage-Ablage), `hub/homepilot/core/say.py` (`audio_fuer`), `hub/homepilot/core/zugriff.py` (`urteil_durchsage`), `hub/homepilot/core/automation.py` (Aktion `broadcast`), `hub/homepilot/api/routes/haus3ddurchsage.py`, `hub/homepilot/api/routes/haus.py` (`durchsage_urteil`, `ruhe_filtern`), `hub/homepilot/api/routes/haus3d.py` (`EIGENE_SKRIPTE`), `hub/homepilot/haus3d/durchsage.js`, `hub/homepilot/haus3d/buehne.js` (`SPEICHER_SCHLUESSEL`), `hub/homepilot/haus3d/bruecke.js` (`ERWEITERUNGEN`), `hub/tests/test_haus3ddurchsage.py`, `hub/tests/test_haus3d_durchsagerouten.py`, `hub/tests/test_haus3d_durchsage.py`, `hub/tests/js/durchsage_harness.mjs`; Übersicht in `docs/haus3d.md` («Durchsage im 3D-Haus»)

### 789. Klang im 3D-Haus (eigene Fassung) ✓ erledigt

Die letzte der fünf Funktionen der eigenen Erweiterungen des 3D-Hauses (nach
Wetterlage 785, Kamerablick 786, Bildschirmbild 787 und Durchsage 788):
Karten über den spielenden Lautsprechern mit Zurück, Pause, Weiter und
Lautstärke, ein Ring am Boden, Linien zwischen den Boxen einer Gruppe, und ein
Blatt, in dem man Sender und Playlists auf einer Box startet. HomePilots
eigene Fassung dessen, was NeonPlan als bezahltes Paket verkauft; deren Felder
und Befehle fasst die Datei nicht an. Beschriftet ist mit dem eigenen Namen
**«Klang»** (Dock-Gruppe «HomePilot»); kein Name einer Bezahl-Erweiterung, kein
gesperrter Menüpunkt (der Wächter sperrt jetzt auch «Kino»).

- **Kein Cover aus dem Netz** (Entscheid des Nutzers). Der Hub holt kein Bild,
  es gibt keine Route `klang/cover`, keinen Zwischenspeicher und keine Adresse
  einer Quelle in der Antwort; statt des Covers eine Kachel mit dem
  Anfangsbuchstaben in einer von acht Farben (`farbindex`, aus dem Namen
  gerechnet, nicht `hash()`). Die Content-Security-Policy ist unverändert.
- **Karten** (`haus3d/klang.js`, über `anmelden()`, den gemeinsamen Taktgeber,
  `sichtbar()` und die Dock-Gruppe aus Punkt 784; kein eigener Takt, keine
  eigene Sichtbarkeitsprüfung): mittig über dem Pin, 8 pt Luft; Ausweichen
  zuerst seitwärts, dann nach oben, zuletzt unter den Pin, immer mit
  Führungslinie; **auch vor den Pins anderer Geräte** (NeonPlans Pins liegen
  über der Ebene; die Messung zeigte einen Pin auf der Weiter-Taste); zwei
  Boxen mit derselben Musik im selben Zimmer teilen eine Karte («+ 1»);
  höchstens sechs Karten, dann «+ n weitere». Titel, Interpret, Lautstärke live
  aus `hass.states`; die Route liefert nur Dauer und Stelle, Gruppen, Quellen.
  Die Stelle rechnet weiter, nie über die Dauer, steht bei Pause still; Balken
  nur, wenn die Box Stelle und Dauer meldet. Aufgeklappt: ganzer Titel (zwei
  Zeilen), Tasten, Stumm, Regler (gesendet beim Loslassen), «Durchsage hierher».
  Fernseher und Beamer bekommen keine Karte (sie gehören dem Bildschirmbild),
  Zuspieler (Radio, Spotify) auch nicht.
- **Schmale Bühne (< 700 pt):** keine Karten, eine **Leiste** mit einem Chip
  (zwei ab 472 pt; rechts bleibt Platz für NeonPlans «Rundgang»), bei offenem
  Zimmer dessen Boxen zuerst, und das **Klang-Blatt** (Jetzt läuft, Wo soll es
  spielen?, Favoriten, Sender, Playlists, Gruppen, Einstellung).
- **Ringe:** ab Werk ruhig (stehend); «bewegt» nur auf Wunsch (aus / ruhig /
  bewegt, je Gerät in `homepilot.haus3d.klang`), nur solange die Bühne in den
  letzten zehn Sekunden berührt wurde, nie bei «Bewegung reduzieren»; Web
  Animations, keine eigene Schleife.
- **Gruppen gezeigt, nicht gebaut:** Linien (ein aufspannender Baum) nur, wenn
  die Gruppe spielt und ihre Mitglieder gelesen sind, nur zwischen sichtbaren
  Mitgliedern. Die Mitglieder holt ein Hintergrunddienst
  (`core/haus3dklangdienst.py`): nie in der Anfrage, höchstens eine Abfrage je
  Gruppe zugleich, nach 10 Minuten erneuert, nur solange sie spielt, eine leere
  Antwort gilt als ungelesen (Wiederholung nach zwei Minuten). Die Route meldet
  `stand: unbekannt | gelesen`. Ohne Gruppe im Haus entfallen Linien und Eintrag
  ohne Meldung.
- **Hub** (`core/haus3dklang.py`, rein, in `mypy-sauber.txt`; Routen
  `api/routes/haus3dklang.py`, ebenfalls): `GET /api/haus3d/klang` (Karten,
  Gruppen, Boxen, Sender, Playlists, Favoriten; nur aus der sichtbaren Liste;
  `no-store`; `?token=` ist 401) und `POST /api/haus3d/klang/spielen`
  `{box, art, name}`: der Hub sucht den Zuspieler selbst (nur unter den
  sichtbaren, nur einen, der den Namen wirklich in seiner Liste führt) und
  schickt **einen** Befehl durch die **Befehlsroute der Kachel** (Kindersperre,
  Raumschranke, Probierkonto, Protokoll). Zurück, Pause, Weiter, Lautstärke und
  Stumm laufen nur über `POST /api/haus3d/dienst`. Die Bestandswege
  `/api/media/{id}/move`, `/members` und `/favorites/{id}/play` und
  `ton.verschieben` benutzt der Klang nicht (Quelltext-Test); `media_player.play_media`
  bleibt für NeonPlan abgelehnt. Anwendungsfehler sind 404, 409 oder 422, nie 401
  oder 429; die einzige 403 ist `klang_recht_fehlt` (im Status-Wächter namentlich
  erlaubt). Doppeltipp 2 s und zehn Starts je Minute sind ein 409. Das Log nennt
  nur Zahlen, nie einen Titel, ein Zimmer oder einen Boxnamen.
- **Rechte** (Entscheide des Nutzers): Sender, Playlists und Favoriten starten nur
  Konten, die die Zuspieler sehen (Besitzer, Bewohner, geteilte Wandtablets wie
  Bewohner); Kinder und Konten mit Raumschranke bekommen 403 mit Satz, und im
  Blatt ist der Bereich nicht angeboten; das Probierkonto sieht alles, aber nichts
  startet (`sandbox: true`, Protokoll «(Testmodus)»); Gäste 403 am ganzen 3D-Haus.
  Die Tasten gehen für jedes Konto nur auf sichtbaren Boxen.
- **«Durchsage hierher»** an der aufgeklappten Karte und in jeder Zeile des
  Blatts löst nur das Ereignis `homepilot:durchsage-oeffnen { raum }` aus Punkt
  788 aus (kein eigener Sendeweg); das Klang-Blatt schliesst sich dabei. Auf dem
  Telefon löst das das Dock-Problem der Durchsage für Zimmer mit spielender Box:
  NeonPlan blendet sein Dock bei offenem Zimmer aus (die drei HomePilot-Knöpfe
  messen 0 × 0), die Klang-Leiste bleibt.
- **Nachbesserungen aus der Messung** (am Bild gesehen, dann mit Test belegt): ein
  fremder Pin sass auf der Weiter-Taste (Hindernisse in `kartenSetzen`); das
  Loslassen auf dem Regler klappte die Karte zu (der Klick stieg auf); von
  «Sonntagmorgen» blieben auf der Karte drei Buchstaben (breitere Karte, kleinere
  Tasten, aufgeklappt der ganze Titel); die offene Karte schnitt bei langen
  Titeln 15 pt ab (Untertitel einzeilig); die zweite Chip-Hälfte lag unter
  «Rundgang» (`LEISTE_RECHTS`, `leistenChips`).
- **Nachbesserung nach der ersten Prüfung** (zwei unabhängige Prüfer, Rechte und
  Bild; je Befund ein Test, der am alten Stand rot ist): ein `art` als Liste oder
  Objekt war ein 500 statt eines 422; eine Absage der Befehlsroute ging mit ihrem
  Text (Kennung, Adresse) ins Blatt, und eine Ausnahme des Zuspielers schrieb
  ihren Text samt Traceback ins Log - jetzt ein fester Satz je Statuscode und im
  Log nur die Art; Konten mit Raumschranke starten nichts, auch wenn ein
  Zuspieler in ihrem Zimmer steht (`darf_quellen`); die Nintendo Switch und der
  Plex-Server sind keine Lautsprecher mehr (`LAUTSPRECHER_BEFEHLE`); «Durchsage
  hierher» nur mit `darf.durchsage` (dieselbe Rechnung wie das Durchsage-Blatt,
  `darf_durchsagen`) und `kann.durchsage`; Buchstabe und Farbe der Kachel rechnet
  die Seite aus dem Live-Titel (FNV-1a, Hub und Seite gleich), ein Buchstabe ist
  ein Zeichen; die Karten weichen NeonPlans Etagenleiste und Raumblatt aus; der
  Knopf «+ n weitere» steht links vom «Rundgang» und ist **einer** (jede
  Zeichnung hängte einen an); Gruppenlinien nach 4 s statt 30 s (höchstens drei
  Nachfragen); im Modus «aus» keine Abfrage; das Probierkonto erfährt den
  Testmodus an den Tasten; das Blatt beginnt mit der angetippten Box. Dazu
  Testlücken, die Mutationen grün liessen (Körpergrenze, Name gestrippt,
  `allow_nan=False`, 401/429, Fehler in Folge, Wandleerlauf, Dienst-Stopp,
  `FEHLER_PAUSE_S`, Leiste mit offenem Zimmer, «+ n weitere»).
- **Nachbesserung nach der zweiten Prüfung** (wieder zwei Prüfer; je Befund ein
  Test, am alten Stand rot belegt): die angetippte, aufgeklappte Karte fiel
  hinter «+ n weitere», wenn sie aufgeklappt keinen Platz fand (`offeneKarte`
  blieb gesetzt, keine Rückmeldung) - sie hat jetzt Vorrang in `kartenSetzen`
  (`vorrang`), und findet sie auch so keinen, öffnet sich das Blatt mit ihrer
  Box; der Hinweis im Blatt für «im ganzen Haus kein Radio, kein Spotify» sagt
  das (`SATZ_KEIN_ZUSPIELER_IM_HAUS`) statt einem Besitzer, der alles sieht, ihm
  fehle ein Recht; Hub und Seite trennen Wörter an derselben, ausdrücklich
  aufgezählten Menge Leerraum (`LEERRAUM`; vorher trennten `split()` und `\s`
  bei U+001F, U+0085 und U+FEFF verschieden und die Kachelfarbe wich ab).
  Testlücken, die neun Mutationen grün liessen: Gruppe ohne Tonbefehle ist kein
  Ziel; derselbe Doppeltipp-Schlüssel **mit** Namen ist ein Entscheid (zwei
  verschiedene Sender binnen zwei Sekunden auf dieselbe Box gehen beide durch);
  die Fläche des Knopfs «+ n weitere» als Hindernis der zweiten Zeichnung;
  das Mehr-Info im Modus «aus» (der Test hatte gar keine Daten, verneinte also
  aus anderem Grund); der Beobachter schliesst das offene Blatt im verborgenen
  Rahmen; Nachlesen (2,5 s) und Gruppennachfrage (4 s) fragen nach dem
  Verbergen nichts mehr; die Meldung bei einem scheiternden Befehl. Die neunte
  (Tastenreihe der Karte ohne `darfSteuern`) ist gleichwertig: Dieselbe Prüfung
  steht schon in `wiedergabeKnoepfe`, die Reihe bliebe leer - kein Test nötig.
- **Nicht gebaut, mit Absicht:** «Musik folgt dir» (Punkt 790, Stufe 7): kein
  Schalter, keine Route, kein Auftragsdienst. `traeger_waehlen` (welcher
  Zuspieler eine Box trägt: nur spielende, keiner oder mehrere = keiner) ist
  gebaut und getestet, aber an keine Route gehängt; `ton._umzugsfaehig` bleibt
  unberührt. *(Inzwischen gebaut: Punkt 790, «Musik folgt der Bewegung».)*
- **Tests.** `test_haus3dklang.py` (rein), `test_haus3dklangdienst.py`
  (Gruppenstand), `test_haus3d_klangrouten.py` (Rollenmatrix mit allen Konten,
  kein Weg am Befehlsweg vorbei, die drei Bestandswege nicht benutzt, kein «http»
  in der Antwort, Doppeltipp, Gruppen im Hintergrund), `test_haus3d_klang.py` mit
  `tests/js/klang_harness.mjs` (die echte Datei in node: Projektion, Zusammenlegen,
  Ausweichen, Baum der Gruppe, Palette, Rechte, Ringe, verborgenes Haus) und die
  Paket-Tests (keine gesperrten Namen und Beschriftungen, keine Adresse nach
  aussen, kein `innerHTML`/`eval`, kein Token in einer Adresse, CSP unverändert,
  gemeinsamer Lader nicht doppelt, benutzte Felder von `viewer` je Auffrischung).
  Die Zahlen stehen hier nicht (`pytest --collect-only` zählt sie).
  **Mutationen:** 44 Mutationen im Wegwerf-Worktree (Hub-Kern, Route, Dienst, Seite); 41 waren auf Anhieb rot, drei nicht: die Doppeltipp-Sperre nach einer Absage der Befehlsroute, die Erneuerung nach 10 Minuten (die Tests rechneten mit der Konstante selbst) und die zweite Abfrage je Gruppe bei altem Stand. Für alle drei gibt es seither einen Test (`test_eine_absage_mit_satz_der_befehlsroute_gibt_den_platz_im_doppeltipp_schutz_frei`, `test_die_zehn_minuten_sind_wirklich_zehn_und_nicht_eine_zahl_aus_dem_modul`, `test_eine_langsame_erneuerung_wird_nicht_von_einer_zweiten_abgeloest`); nachgemessen sind alle 44 rot.
- **Gemessen** (Chromium, Software-GL, Wegwerf-Hub mit Demo-artigen Cast-Boxen,
  Radio, Spotify und einer Gruppe, Plan mit zwei Etagen; 1180 × 820, 390 × 844,
  1024 × 600): Karte 8 pt über dem Pin, Mitte 0 pt; Ziehen ±82,1° bei ±150 pt, Rad
  über der Karte und daneben, Regler dreht nicht (0,00°); Tasten je ein Befehl über
  die Dienstroute; Sender und Playlist je genau einmal auf der gewählten Box, auch
  beim Doppeltipp; Etagenwechsel; Editor → 3D dreimal ohne Doppeltes; verborgener
  Rahmen 60 s: null Anfragen, null Zeichnungen (mit offener Karte und offenem
  Blatt); Leerlauf: 2 Abfragen in 60 s; Rollenmatrix mit allen Konten; lange
  Titel; Ringe ruhig 0 Zeichnungen je 5 s, bewegt mit Berührung etwa 30 (die der
  Ansicht); Gruppenabfragen nach 5, 634 und 1243 s; CSP 0 Verstösse, 0
  Seitenfehler, 0 Anfragen nach aussen (kein Cover), 0 mit `token=`.
  **Nicht gemessen:** Safari/WebKit, echte Cast-Boxen und -Gruppen, echtes
  Spotify und TuneIn, ein Wandtablet mit bewegten Ringen im Leerlauf, die Leiste
  gegen NeonPlans Hinweisfenster «Neu fürs Handy» (es überdeckt sie, bis man es
  wegtippt).
- **Offen** (siehe `docs/haus3d.md`, «Klang im 3D-Haus» und «Am Gerät zu
  prüfen»): Punkt 790 «Musik folgt dir» *(inzwischen gebaut: Punkt 790, «Musik folgt der Bewegung»)*; das Verhalten an echten Gruppen; ein
  Zimmer ohne spielende Box hat auf dem Telefon weiter keinen Weg zur Durchsage
  bei offenem Zimmer.

Stellen: `hub/homepilot/core/haus3dklang.py`, `hub/homepilot/core/haus3dklangdienst.py`, `hub/homepilot/core/haus3ddienst.py` (`klang`), `hub/homepilot/api/routes/haus3dklang.py`, `hub/homepilot/api/routes/haus3d.py` (`EIGENE_SKRIPTE`), `hub/homepilot/haus3d/klang.js`, `hub/homepilot/haus3d/buehne.js` (`SPEICHER_SCHLUESSEL`), `hub/homepilot/haus3d/bruecke.js` (`ERWEITERUNGEN`), `hub/tests/test_haus3dklang.py`, `hub/tests/test_haus3dklangdienst.py`, `hub/tests/test_haus3d_klangrouten.py`, `hub/tests/test_haus3d_klang.py`, `hub/tests/js/klang_harness.mjs`; Übersicht in `docs/haus3d.md` («Klang im 3D-Haus»)

### 790. Musik folgt der Bewegung im 3D-Haus (eigene Fassung) ✓ erledigt

Der Rest des Klangs (Punkt 789): Wer eine Playlist oder einen Sender über den Hub
gestartet hat und das Zimmer wechselt, lässt die Musik mit einem Schalter an der
aufgeklappten Klang-Karte und im Klang-Blatt auf die Box im Nachbarzimmer
umziehen. Eigene Fassung, kein Name und keine Schnittstelle eines Bezahl-Packs.
Es heisst **«Musik folgt der Bewegung»**, nie «folgt dir»: Der Hub kennt Melder
und Kameras je Zimmer, nicht Personen; ein Satz im Blatt sagt es («Ein Kind oder
ein Haustier im Nachbarzimmer kann die Musik mitnehmen.»). Entscheid des
Nutzers: Er startet Musik über den Hub (Spotify, TuneIn), darum wird genau diese
mitgenommen; direkt gecastete Musik lässt sich nicht umziehen, dort fehlt der
Schalter, mit einem Satz warum.

- **Vorab-Fehler behoben:** `ton._umzugsfaehig` nahm den **ersten** Zuspieler,
  dessen Ziel so hiess wie die Box, auch einen, der längst etwas anderes tat. Am
  Messstand zog das Radio um, das noch auf die Box eingetragen war, während die
  Playlist stehen blieb. Jetzt wählt `ton.traeger_fuer` nach derselben reinen
  Regel wie die Musik der Bewegung (`haus3dklang.traeger_waehlen`: nur spielende
  Zuspieler, keiner oder zwei = kein Träger); beim Verschieben von Hand kommt ein
  deutscher Satz statt dem falschen Zuspieler, die Durchsage verhält sich ohne
  Träger wie zuvor. Eine Quelle der Wahrheit, nicht zwei Kopien.
- **Weg A, eine Schrittfolge für Befehle** (`core/befehlsweg.py`): Die Schritte
  der Befehlsroute nach dem Urteil (Protokoll mit Zusatz, Testmodus, PIN am
  Wandtablet, Quelle, `dispatch_command`, Statuscodes) stehen in **einer**
  Funktion, die die Route **und** der Dienst rufen; die Route verhält sich
  byte-identisch (Gleichheitstests gegen eine Abschrift der alten Route für
  Besitzer, Kind, Gast, Probierkonto, unsichtbares Gerät, Schloss und
  Alarmanlage mit PIN). Ein Quelltext-Wächter hält fest, dass der Dienst nie
  `dispatch_command` ruft, und dass die Bestandswege `/api/media/{id}/move`,
  `/members`, `/favorites/{id}/play` und `ton.verschieben` nicht benutzt werden.
- **Regel** (`core/haus3dfolgen.py`, rein, in `mypy-sauber.txt`; `core/raumbelegung.py`
  trägt die Belegung gemeinsam mit der Durchsage, die sich dabei nicht ändert):
  bleibt / zieht um / endet mit Grund als Schlüsselwort. Das Quellzimmer braucht
  einen Melder und muss 45 s still sein, genau ein anderes Zimmer mit Box darf
  belegt sein, im Zielzimmer muss genau eine Lautsprecher-Box stehen (Gruppen,
  Fernseher, Beamer, Zuspieler nie), zwischen zwei Sprüngen 120 s, nach 8 Sprüngen
  oder 3 Stunden Ende, dazu Ende bei Pause oder wenn kein Zuspieler mehr trägt.
  **Geschätzt, im Haus abzustimmen** (benannte Konstanten mit Begründung).
- **Dienst** (`core/haus3dfolgendienst.py`, in `mypy-sauber.txt`): Aufträge nur
  im Speicher (ein Neustart beendet jeden), ein Auftrag je Box (der zweite 409),
  höchstens 4 im Haus und 2 je Konto, Takt 15 s nur solange es einen Auftrag gibt,
  jeder Auftrag im eigenen `try` (ein Fehler endet nur ihn: `fehlgeschlagen`). Je
  Takt wird der **Anleger neu geprüft** (besteht das Konto, derselbe Token, nicht
  Kind, Gast, Probe, darf es steuern, sieht es Quell- und Zielbox): sonst endet
  der Auftrag. Der Sprung geht nur durch die gemeinsame Schrittfolge, mit Zusatz
  im Protokoll («play_on (folgt der Bewegung)») und `gegen=[Quelle, Ziel]` (der
  Zuspieler steht in keinem Zimmer), und die **Ruhezeit** (Zimmer und Nachtruhe
  des Tonmeisters) gilt: Der Auftrag wartet, der Stand sagt es. Gefunden und
  behoben beim Bauen: ein neu angelegtes gleichnamiges Konto erbte den Auftrag
  (jetzt Token verglichen); zwei Rennen beim Sprung (Auftrag währenddessen
  beendet; Zielbox währenddessen belegt).
- **Route** (`api/routes/haus3dklang.py`): `POST /api/haus3d/klang/folgen`
  `{box, an}` und das Feld `folgen` im `GET`. Kind und Probierkonto 403
  `klang_recht_fehlt` mit Satz, Gast 403 am ganzen Haus, Teilzeit nur auf
  sichtbaren Boxen (sonst 404), das Wandtablet wie ein Bewohner (beendet aber nur
  den eigenen Auftrag); ein fremder Auftrag erscheint als «läuft schon» ohne
  Namen, Zimmer und Sprünge; Doppeltipp idempotent; nie 401/429.
- **Seite** (`haus3d/klang.js`, kein neues Skript, kein neuer Zeitgeber): Schalter
  (`role=switch`), Zeilen («folgt der Bewegung: Küche → Flur», «wartet auf die
  Ruhezeit», «endet in 2 h 10 min»), Satz zum Ende und zum Neustart des Hubs
  (erkannt an `hub_seit`), `folgenHoehe` rechnet den Bereich in die feste Höhe der
  aufgeklappten Karte.
- **Gefunden am Bild:** Die feste Kartenhöhe schnitt die Zeile «endet in …» und
  den Knopf «Zu» unten ab (die Platzierung rechnet vor dem Zeichnen) - der
  Bereich wird jetzt mitgerechnet. Ein Melder, der seit dem Start des Hubs nie
  gewechselt hat, hat keine Stille (`still_unbekannt`): ehrlich statt geraten.
- **Tests.** `test_haus3dfolgen.py` (Regel mit allen Grenzwerten 44/45 s,
  119/120 s, 7/8 Sprünge, 2:59/3:00 h; ein/zwei belegte Zimmer; Quellzimmer ohne
  Melder; Zielzimmer mit 0/1/2 Boxen; Gruppe und Fernseher als Ziel; Hin und Her;
  Weg durch drei Zimmer), `test_haus3dfolgendienst.py`, `test_haus3dfolgenrouten.py`
  (Rollenmatrix), `test_befehlsweg.py`, `test_raumbelegung.py`, `test_ton.py`
  (der Fall «Radio steht noch auf der Box, Playlist spielt»), `test_haus3d_klang.py`
  mit dem JS-Prüfstand, `tests/folgenwelt.py` (ein erfundenes Haus). Die Zahlen
  stehen hier nicht (`pytest --collect-only` zählt sie). **Mutationen:**
  65 Mutationen im
  Wegwerf-Worktree (Regel, Dienst, gemeinsame Schrittfolge, `ton`, Route, Seite;
  darunter die Pflichten `traeger_fuer`, Anleger-Neuprüfung, Ruhezeit und «ein
  Auftrag je Box»); 54 waren auf Anhieb rot, elf nicht. Für zehn davon gibt es
  seither einen Test (Kind und Probierkonto hören je ihren Satz; der Takt hält ohne
  Auftrag an; das Zimmer des laufenden Auftrags steht nicht in der Antwort, wenn
  die Person es eben nicht mehr sieht; ein von Hand beendeter Auftrag gilt nicht als
  «fehlgeschlagen»; die Gnadenfrist nach dem Sprung; eine Box mit dem Auftrag eines
  anderen Kontos ist kein Ziel; das Konto ist als Quelle am Befehl; der Träger wird
  auch über den Anzeigennamen gefunden; der Deckel gilt genau an seiner Zahl) - die
  zehn sind nachgemessen rot. Die elfte ist gleichwertig: In der Route ist der Zweig
  «Konto → 403» ein zweiter Riegel hinter `folgen_recht`, der dieselbe Frage
  (`konto_grund`) schon vorher stellt; er ist von aussen nicht erreichbar.
- **Gemessen** (Chromium, Software-GL, Wegwerf-Hub mit drei Cast-Boxen, Radio,
  Spotify als Attrappen, die ihren Zustand wirklich umstellen; Zeiten nur in der
  Messung über eine Startdatei ausserhalb des Repos verkürzt): Rollenmatrix am Hub
  und am Bild; Umzug Küche → Flur nach einem Takt mit einem einzigen `play_on`,
  Karte folgt; zwei belegte Zimmer und Zielzimmer mit zwei Boxen: bleibt;
  Spotify und Radio auf einer Box: endet statt das Falsche zu bewegen; Ruhezeit
  wartet und zieht danach um; Teilzeit sieht das Zimmer ohne Rechte nie; Fehler
  im Zuspieler lässt den anderen Auftrag und den Takt weiterlaufen; Takt hält ohne
  Auftrag an; Neustart des Hubs beendet den Auftrag, die Seite sagt es (auch nach
  einer Pause über drei Abfragen: `hatteAuftrag` getrennt von den Karten); Telefon
  390 × 844; verborgener Rahmen 60 s null Anfragen, null Zeichnungen; CSP 0
  Verstösse, 0 Anfragen nach aussen, 0 mit `token=`.
  **Nicht gemessen:** echte Melder und ihre Nachlaufzeiten, echtes Spotify und
  TuneIn, eine echte Cast-Box nach dem Umzug, die geschätzten Zahlen im Haus,
  Safari/WebKit, ein Wandtablet im Leerlauf.
- **Nachbesserung nach der ersten Prüfung** (Befunde niedrig, alle behoben):
  der Dienst nannte jede Absage mit 404 «Konto» - jetzt trägt `Ausgang.abgewiesen`,
  ob das **Urteil** den Befehl abwies (Konto) oder erst der Zuspieler (`HomePilotError`,
  unbekannter Befehl, unbekannte Kennung: «fehlgeschlagen»); der Szenen-Sonderfall
  (`hub.scenes.fremde_szene`) steht jetzt in der Gleichheitstabelle und hat einen
  eigenen Test; die Folgenroute sagt bei falschem Körper ihren eigenen Satz
  («braucht eine Box und «an»»); beendete Aufträge werden am Token-Fingerabdruck
  zugeordnet, nicht nur am Namen; ein Test hält fest, dass der Dienst die Zielbox in
  `gegen` mitgibt; zwei Zeilen des Schutzes für den verborgenen Rahmen
  (`pausiert`-Guard, `hubSeit` in `ruhen()`) haben Tests. In Doku und Blatt gesagt:
  Eine Pause (auch eine Durchsage) beendet den Auftrag; eine Kamera im Kinder- oder
  Schlafzimmer zählt als Melder, die Ruhezeit schützt; pausierte Wiedergabe lässt
  sich nicht mehr von Hand umziehen.
- **Offen** (siehe `docs/haus3d.md`, «Musik folgt der Bewegung im 3D-Haus» und «Am
  Gerät zu prüfen»): die Zahlen im Haus abstimmen; Verhalten an echten Meldern und
  Zuspielern. Die App-Fassung auf iPhone und iPad zeigt das 3D-Haus nur als Karte,
  die den Browser öffnet - dort wirkt die Funktion im Browser.

Stellen: `hub/homepilot/core/haus3dfolgen.py`, `hub/homepilot/core/haus3dfolgendienst.py`, `hub/homepilot/core/raumbelegung.py`, `hub/homepilot/core/befehlsweg.py`, `hub/homepilot/core/ton.py` (`traeger_fuer`), `hub/homepilot/core/haus3dklang.py` (`traeger_waehlen`), `hub/homepilot/core/haus3ddienst.py` (`folgen`), `hub/homepilot/api/routes/haus3dklang.py`, `hub/homepilot/api/routes/entities.py`, `hub/homepilot/haus3d/klang.js`, `hub/tests/test_haus3dfolgen.py`, `hub/tests/test_haus3dfolgendienst.py`, `hub/tests/test_haus3dfolgenrouten.py`, `hub/tests/test_befehlsweg.py`, `hub/tests/test_raumbelegung.py`, `hub/tests/folgenwelt.py`, `hub/tests/test_ton.py`, `hub/tests/test_haus3d_klang.py`, `hub/tests/js/klang_harness.mjs`; Übersicht in `docs/haus3d.md` («Musik folgt der Bewegung im 3D-Haus»)

### 791. Szenen mit Ausgang: aktiv bleiben, zweiter Druck schaltet alles aus ✓ erledigt

Der Wunsch aus dem Haus: «PS zocken», «Switch zocken», «Kino Büro» und «Arbeiten»
sollen **aktiv bleiben** - und man soll es sehen; der zweite Druck beendet die
Szene: alle Lichter der Szene aus, beim Zocken Beamer und Konsole in den Standby,
und das Deckenlicht im Büro geht an. Der Rückweg «wie vorher» (Punkt 769) trug das
schlecht: «aktiv» hing allein am gemessenen Zustand aller Felder, und der Hub
beendet das Lichtspiel der Sync Box selbst, wenn kein Bild kommt (die Switch lässt
sich nicht einschalten), der Beamer meldet sich kurz als aus, eine Cast-Box wechselt
den Zustand. Dann leuchtete der Knopf nicht, und der nächste Druck löste neu aus.
Dazu wollte der Nutzer einen **festen** Ausgang, nicht «wie vorher».

- **Zwei Felder an der gewöhnlichen Szene** (`core/scenes.py`, rein in
  `core/szenenausgang.py`, in `mypy-sauber.txt`): `exit_mode` (`restore`, Standard,
  oder `off` «Alles ausschalten») und `exit_actions` («Danach», dieselbe Form und
  Prüfung wie `actions` samt Warte-Schritt, höchstens 40). Nur bei «Bleibt aktiv»;
  bei «Löst nur aus» verwirft der Hub sie bei der Eingabe und ignoriert sie beim
  Laden. Szenen ohne die Felder verhalten sich byte-genau wie vorher (keine Sperre,
  keine Ruhe nach dem Druck); `restore` mit «Danach» führt es nach dem Rückweg aus.
- **Das automatische Aus** (`ausgang_befehle`, rein): Ziele sind die Geräte, die die
  Szene am Ende eingeschaltet oder gesetzt hinterlässt (zuletzt zählt, auch Lampen
  einer Bridge-Szene), nie die, die sie ausschaltet. Nur Licht, Schalter,
  Mediaplayer; nie Schloss, Store, Alarm, Kamera, Sauger, Szene. `turn_off`, sonst
  `pause`, **nie `stop`**; umgekehrte Reihenfolge; Geräte ohne Befehl bleiben
  unberührt und stehen in der Antwort (`untouched`). Jeder Schritt einzeln
  abgesichert.
- **Der Aktiv-Merker** (nur `off`): `hub.data["scene_active"]` mit Zeitstempel, vom
  ersten gelungenen Schritt an, überlebt den Neustart, wird mit der Szene
  aufgeräumt. **Verlassen** ist die Szene erst, wenn kein von ihr eingeschaltetes
  Gerät mehr läuft (offline zählt als aus) **und** 180 s Anlauf (der Beamer braucht
  eine gute halbe Minute) und 60 s Leerdauer nach der letzten Änderung vorbei sind;
  ein Neustart des Hubs zählt wie ein neues Auslösen. Von Hand eingeschaltet ohne
  Szene macht nichts aktiv. Damit der Knopf nach dem Ausschalten von Hand nicht
  stehen bleibt, nennt `GET /api/scenes` `recheck_in`, und die App sieht **einmal**
  dann nach - kein Zeitgeber im Leerlauf.
- **Der zweite Druck** (`toggle`/`revert`/`auto_off`): bei `off` der Ausgang (Aus,
  dann «Danach»), Antwort wie `revert` plus `ended: true`, Quelle «\<Name\> beendet».
  Pro Szene eine Sperre und 2 s Ruhe nach einem Druck: ein Doppeltipp tut **nichts**
  und meldet `busy` (200, kein 4xx). Merker, Rückweg und Uhr fallen zuerst, damit der
  Knopf ausgeht, während das «Danach» noch wartet.
- **Rechte:** `exit_entity_ids` zählen bei Gast-Filter und `_szene_erlaubt` mit (ein
  Gast sieht, löst und beendet die Szene nur, wenn er **alle** Geräte sehen darf);
  `/activate` benutzt die Prüfung jetzt auch. Das Gerät-ersetzen schreibt auch
  `exit_actions` um; das 3D-Haus kennt die Geräte des «Danach».
- **Die Büro-Abläufe** (`core/spielszenen.py`): «Danach» = 5 s warten (die Bridge
  setzt die Lampen nach dem Lichtspiel selbst zurück) → Lampen des
  Entertainment-Bereichs aus → die Deckenleuchten an, die die Szene ausgeschaltet
  hat. `nachruesten(hub)` (Marker `spielszenen-buero-ausgang`) bringt das an die
  schon bestehenden Abläufe, ergänzt nur fehlende Felder, rührt nie eine Szene mit
  `exit_mode` an; dazu die Szene «Arbeiten» des Nutzers (drei Zweige: Lampen, die sie
  selbst ausschaltet / Büro-Lampen mit «decke» im Namen / leer mit Logzeile).
- **App** (`lib/szenenausgang.ts`, `lib/szenenzeile.ts`, Editor, `useHub.ts`): im
  Szenen-Editor «Beim zweiten Druck» und «Danach»; Beschriftung «beenden» statt
  «zurücknehmen»; die gefüllte Anzeige jetzt auch bei den **Schnellaktionen der
  Startseite** und an der Fernbedienung (dort war der Zustand nie zu sehen);
  `busy` wird nicht als Erfolg gemeldet; nach einem Druck ein zweites Nachsehen nach
  6 s.
- **Gegen die Spezifikation verbogen:** keines. Offen bleibt, was am Gerät geschieht:
  Standby des Beamers (`KEYCODE_POWER`) und Ruhemodus der Konsole sind aus dem Code
  gelesen, nicht gemessen; die Switch kann der Hub nicht ausschalten.
- **Tests.** Reine Funktionen (`test_szenenausgang.py`), Dienst mit Demo-Geräten und
  ersetzter Uhr (`test_szenen_ausgang_dienst.py`: Ablauf, Reihenfolge, Pause im
  «Danach», Fehler eines Geräts, Doppeltipp, Neustart, Hand-Aus, `auto_off`),
  Routen (`test_szenen_ausgang_routen.py`: CRUD, 422/400, Fassungen, Gast mit
  verstecktem «Danach»-Gerät), Büro (`test_spielszenen_ausgang.py`, Nachrüsten mit
  den drei «Arbeiten»-Zweigen und Idempotenz); App: `szenenausgang.test.ts`,
  `szenenzeile.test.ts`, `szenen.test.ts`, `TvRemote.test.tsx`. **Mutationen:** 37
  Hub-Mutationen im Wegwerf-Worktree (Regeln, Dienst, Sperre, Merker, Nachrüsten,
  Route, Modell) und 9 App-Mutationen; 35 + 8 waren auf Anhieb rot. Zwei überlebten
  (der Neustart zählt als neues Auslösen - der Test hatte den Merker nur
  Millisekunden vor dem Start; die Wartepause im «Danach» steht nur als Konstante
  im Test): beide haben seither einen Test und sind nachgemessen rot. Die
  App-Mutation an `TvRemote` lief erst nach dem Kopieren der noch nicht
  eingecheckten Datei in den Worktree und war dann rot.
- **Gemessen** (Chromium, Wegwerf-Hub mit Demo-Geräten, iPad- und iPhone-Breite,
  Zugriffe am Hub nachgesehen): erster Druck → Knopf «beenden», Geräte an, Doppeltipp
  → `busy`, 2. Druck nach der Ruhe → alles aus, Danach-Lampe an, Knopf leer;
  Neustart des Hubs dazwischen → Szene bleibt aktiv; alle Geräte von Hand aus → der
  Knopf ging nach 180 s von allein aus, ohne Neuladen, mit **einer** Nachfrage beim
  Hub; Szenen-Editor ohne Überlauf. Die Browser-Probe misst «Szene bleibt aktiv bis
  zum zweiten Druck» (iPad und iPhone, Szene wird angelegt und gelöscht; in drei
  vollständigen Läufen jedes Mal grün - ein vierter Lauf scheiterte nur daran, dass
  der Port des vorigen noch belegt war). Rot bleibt in der Probe «iPhone ·
  Ablauf-Editor: nichts steht ausserhalb seines Kastens»: dasselbe Ergebnis ohne
  diesen Punkt auf `main` (2158f76), also älter; ein einzelner Lauf zeigte zudem
  «Der eingesteckte Fühler lässt sich antippen» rot, in den anderen grün.
- **Nachgebessert nach der Prüfung** (zwei unabhängige Prüfer, 65 Mutationen im
  Hub): *Der Merker räumt sich von selbst auf* - ein Wächter (`call_later`, 30 s
  oder genau zum Ende der Frist, nur solange eine Szene läuft) sieht nach, auch wenn
  niemand fragt; vorher leuchtete am nächsten Morgen eine Szene, die niemand
  ausgelöst hatte. *Ausfall zählt als Änderung*: `last_availability_change` an der
  Entität, von der Registry gestempelt; ein Gerät, das nur «nicht erreichbar»
  meldet (Sync Box, Lampe), zählt erst nach 60 s als aus. *Nachrüsten wartet auf die
  Bridge*: antwortet sie nicht, bleibt der Marker aus. *`data` ist immer ein
  Wörterbuch*: Ein Text darin liess `GET /api/scenes` für alle mit 500 antworten.
  *Mitbeendet*: Szenen mit gemeinsamen Geräten beenden sich beim Ausgang der einen
  gegenseitig. App: gefüllter Knopf auch in der Kinderansicht; «Danach» unter den
  Geräten, mit «ein» als Vorgabe; Hinweis bei einer Szene, die nichts einschaltet;
  «Szene beenden» meldet bei `busy` nichts; die Zweige von `activateScene`
  (busy, 6 s, Frist) haben einen Hook-Test mit Fake-Timern. Neue Hub-Tests:
  `test_szenen_ausgang_nachbesserung.py` (jede Zeile rot, wenn man ihren Code
  herausnimmt - gemessen mit 18 Mutationen).
- **Nachgebessert, zweite Runde** (fünf Befunde zu Testlücken; im Code war jeweils
  nichts falsch, ausser einem Rest): Das «Danach» lief an zwei Stellen (`_danach` und
  inline im Ausgang) - jetzt an einer, und drei Tests halten «sofort, ohne Rampe» auf
  allen Wegen (zweiter Druck bei `off`, `restore`, Selbst-Ausschalt-Uhr). Neu im Hub:
  der Aufruf von `nachruesten` beim Start und dessen `data.set`, der gestoppte
  Zeitgeber beim Beenden, `nachsehen_in` nach einem Neustart (rechnet ab Start, nicht
  ab dem alten Auslösen), alle Zahlen des Ausgangs als Zahlen (`180/60/2/30/0.5/40`),
  das 3D-Haus mit Schloss, fremdem und fehlendem Gerät im «Danach», der Gast mit einem
  Gerät im «Danach», das es nicht mehr gibt. Die Prüf-Tests der Sperre bekamen eine
  Frist: ohne Sperre hingen sie, statt rot zu werden. App: der Editor wählt unter
  «Danach» wirklich «ein» (Render-Test des Editors), `szeneDruecken`/`szeneBeenden`
  statt Inline-Code im Bildschirm, und `helligkeitZahl` - dabei zeigte sich eine
  echte Abweichung: `Number(null)` und `Number('')` ergaben 0, der Editor warnte
  «schaltet nichts ein» vor einer Szene, die der Hub für aktiv hält. Jede dieser
  Zeilen ist am alten Stand rot (über 20 Mutationen im Wegwerf-Worktree).
- **Offen:** die Zahlen im Haus abstimmen; Standby von Beamer und Konsole prüfen.
  Übersicht: `docs/szenen-ausgang.md`.

Stellen: `hub/homepilot/core/szenenausgang.py`, `hub/homepilot/core/scenes.py`, `hub/homepilot/core/spielszenen.py`, `hub/homepilot/core/hub.py`, `hub/homepilot/core/entity.py`, `hub/homepilot/core/registry.py`, `hub/homepilot/core/szenenrueckweg.py`, `hub/tests/test_szenen_ausgang_nachbesserung.py`, `app/src/components/KidsView.tsx`, `app/src/hooks/useHubSzenen.test.tsx`, `hub/homepilot/core/haus3d.py`, `hub/homepilot/api/models.py`, `hub/homepilot/api/routes/automations.py`, `hub/homepilot/api/routes/entities.py`, `hub/tests/test_szenenausgang.py`, `hub/tests/test_szenen_ausgang_dienst.py`, `hub/tests/test_szenen_ausgang_routen.py`, `hub/tests/test_spielszenen_ausgang.py`, `app/src/lib/szenenausgang.ts`, `app/src/lib/szenenzeile.ts`, `app/src/lib/szenen.ts`, `app/src/screens/automations/szenen-editor.tsx`, `app/src/screens/AutomationsScreen.tsx`, `app/src/screens/OverviewScreen.tsx`, `app/src/components/SceneRow.tsx`, `app/src/components/RoomCard.tsx`, `app/src/components/TvRemote.tsx`, `app/src/hooks/useHub.ts`, `scripts/probe.mjs`; Übersicht in `docs/szenen-ausgang.md`

### 792. PS5: Remote-Play-Sitzung sauber und sofort trennen ✓ erledigt

Gemeldet aus dem Haus: Die PS5 verweigert Spotify, solange eine Remote-Play-Sitzung
besteht; im Protokoll der Konsole stand zwölf Minuten nach der letzten Szene noch ein
«PC» als verbunden, nach einem Hub-Neustart und kurzer Pause ging es wieder. Im Log des
Hubs: zwei Tastenfolgen zu je 14 Tasten um 15:02 und 15:15, dazwischen weder
«… offen» noch «… getrennt (keine Taste mehr)» - dieselbe Sitzung, zwölf Minuten lang.

- **Ursache 1, der Hub:** Die Tastenfolge (`_folge`) trennte am Ende nie selbst,
  sondern verliess sich auf den Leerlauf (`session_idle`, 120 s); bei `session_idle: 0`
  («nie trennen») - die wahrscheinlichste Einstellung im Haus - gab es ihn nicht. Die
  Anmeldung nach dem Wecken liess ihre Sitzung genauso offen.
- **Ursache 2, die Bibliothek:** `pyremoteplay` 0.7.6 setzt in `Session.stop()` zuerst
  das Stop-Ereignis und ruft dann `RPStream.stop()` - das das Disconnect-Paket nur
  sendet, wenn dasselbe Ereignis noch nicht gesetzt ist. Die Konsole bekommt nie einen
  Abschied und hält die Sitzung bis zu ihrer eigenen Zeitüberwachung. Am Quelltext der
  Bibliothek gelesen **und** mit ihren echten Klassen gegen einen UDP-Empfänger
  gemessen: `device.disconnect()` allein → 0 Pakete, `sauber_trennen` → 1.
- **`sauber_trennen(device)`** (`integrations/playstation.py`, mit Attrappe testbar):
  Controller-Worker anhalten → `RPStream._disconnect()` → `device.disconnect()`, jeder
  Schritt für sich abgesichert. Der private Griff über `getattr`; fehlt er, bleibt es
  beim alten Verhalten und das Protokoll warnt einmal.
- **Wann getrennt wird:** Eine Tastenfolge trennt **sofort** am Ende (Erfolg, Fehler in
  der Mitte, verworfen, Abbruch, Neustart), unabhängig von `session_idle`. Einzeltasten
  behalten den Leerlauf (man tippt durch Menüs). Der Standby trennt wie bisher, nun mit
  Abschied. Die Anmeldung nach dem Wecken hält ihre Sitzung höchstens 20 s
  (`ANMELDEN_HALTEN`), wenn weder Folge noch Taste folgen; eine Taste stellt den
  gewöhnlichen Leerlauf wieder ein. `teardown` trennt offene Sitzungen mit Abschied.
- **Sperre je Konsole:** Zwei Folgen laufen nie zugleich (die zweite wartet am
  Schloss), und eine fertige schliesst nie die Sitzung unter einer laufenden zweiten.
  Während eine Folge läuft oder wartet, lässt der Leerlauf-Wecker die Sitzung in Ruhe.
  Ein Standby (der Ausgang einer Szene) bricht laufende und wartende Folgen **und** die
  Anmeldung nach dem Wecken ab - auch an einer Konsole, die noch hochfährt -, nutzt die
  offene Sitzung weiter, sendet und trennt.
- **Sichtbar:** Jedes Trennen schreibt «Remote-Play-Sitzung mit \<Adresse\> getrennt
  (\<Grund\>)», das Öffnen weiter «… offen». `session_idle` ≤ 0 bekommt beim Start eine
  Warnung (`leerlauf_warnung`, rein). `health()` meldet `sitzung_offen` je Konsole und
  `session_idle`.
- **Gegen die Spezifikation verbogen:** Das Feld «session» an der Kachel (A7) gibt es
  nicht - jede Änderung am Zustand läuft als Meldung durch Abläufe und App, und ein
  Wechsel bei jeder Taste wäre Rauschen. Stattdessen `health()`.
- **Nachbesserung nach der unabhängigen Prüfung:** (1) Ein **abgebrochener Aufbau**
  (`CancelledError` in `_sitzung_aufbauen`, etwa weil der Standby die Anmeldung nach dem
  Wecken abbricht) trennt das halb aufgebaute Gerät jetzt mit `sauber_trennen` - die
  Bibliothek führt die Sitzung nach dem Verbinden schon als «läuft»; dasselbe für einen
  Aufbau, der nicht «bereit» wird (vorher nur `device.disconnect()`). (2) `turn_off`
  trennt in einem `finally` eine übrig gebliebene Sitzung (Kachel schon «aus», Prüfung
  lehnt ab), sofern keine neue Folge läuft. (3) Ein Standby, der kommt, **während** die
  Folge noch weckt (bis 8 s, noch kein Task), verwirft sie über `_standby_zaehler`, bevor
  sie tastet. (4) `disconnect_senden` warnt nicht mehr bei einer Sitzung ohne Datenstrom
  (die Bibliotheksversion ist dann in Ordnung). (5) Testlücken geschlossen: Folge länger
  als `session_idle` wird nicht mitten drin getrennt, der Wecker einer Einzeltaste
  schneidet eine danach beginnende Folge nicht ab, Wecker nach gescheitertem Wecken wird
  neu gestellt, Standby bricht die Anmeldung ab - je mit Mutation rot (die beiden
  Wächter gegen das Abschneiden decken sich gegenseitig: erst beide entfernt macht den
  Test rot).
- **Nachbesserung nach der zweiten Prüfung:** (1) Die Anmeldung nach dem Wecken wird
  abgebrochen, sobald eine Folge oder Taste eine Sitzung öffnet (`_anmeldung_erledigt`
  in `_sitzung`): Jede Sitzung meldet das Konto an, und die spät kommende Anmeldung
  hätte nach einer kurzen Folge noch einmal 20 s lang eine zweite Sitzung geöffnet - und
  nach einer Einzeltaste deren Leerlauf auf 20 s gekürzt. (2) `sauber_trennen` beendet
  auch eine Sitzung im Zustand INIT über `session.stop()` (`RPDevice.disconnect()` stoppt
  nur laufende). (3) `datenstrom_schliessen` schliesst den UDP-Anschluss des Datenstroms
  nach dem Paket: Die Bibliothek tut es wegen des gesetzten Ereignisses nie, je Sitzung
  blieb ein Dateibeschreiber offen (mit den echten Klassen: 20 Sitzungen → 20 mehr, jetzt 0;
  das Paket geht trotzdem hinaus). (4) Die Bedingung «eine neu begonnene Folge behält ihre
  Sitzung» im `finally` des Standby ist jetzt durch einen Test gehalten. Je Punkt eine
  Mutation rot.
- **Tests:** `hub/tests/test_playstation_sitzung.py` (46; davon 23 der ersten Fassung): eine nachgebaute Bibliothek
  mit der echten Reihenfolge (Ereignis zuerst), Paket-vor-Schliessen, Rückfall ohne den
  privaten Griff (einmal warnen), Fehler im Paket, Folge trennt bei Fehler/verworfen/
  Neustart, Einzeltaste bis zum Leerlauf (auch `0`), zwei Folgen nacheinander, Standby
  während einer Folge und an einer hochfahrenden Konsole, `teardown`, Anmeldung nach dem
  Wecken mit `0`, `health`. Sechs Mutationen (Paket weg, Reihenfolge vertauscht, Folge
  trennt nicht, kein Schloss, Standby bricht nicht ab, Anmeldung ohne Haltezeit) sind
  rot. Die bestehenden PlayStation-Tests blieben unverändert grün.
- **Offen:** am Gerät prüfen, ob die PS5 Spotify auch dann ablehnt, wenn der Druck, der
  die App startet, noch **innerhalb** der Sitzung des Hubs geschieht (siehe 793); ob
  der Abschied die Konsole sofort aus der Liste der verbundenen Geräte nimmt, ist nicht
  gemessen. Übersicht: `docs/playstation.md`, Abschnitt «Die Remote-Play-Sitzung».

Stellen: `hub/homepilot/integrations/playstation.py`, `hub/tests/test_playstation_sitzung.py`, `docs/playstation.md`, `CLAUDE.md`.

### 793. Szene «Spotify Büro»: Kino mit Spotify auf der PS5 ✓ erledigt

Der Wunsch aus dem Haus: dasselbe wie «Kino Büro» (PS5 als Bildquelle über die Hue Sync
Box zum Beamer), aber mit Spotify - die Musik läuft **auf der PS5** (Spotify-App,
Ton über HDMI). Aktiv bleiben, zweiter Druck beendet alles (Beamer und Konsole in den
Standby, Lichtspiel aus) und schaltet die Deckenleuchten an (Ausgang aus 791).

- **`spotify_szene(kino, zimmer)`** (`core/spielszenen.py`, rein): tiefe Kopie von «Kino
  Büro», Kennung `<zimmer>_spotify`, Name «Spotify \<Zimmer\>», Symbol `mdi:spotify`;
  Sync Box im Modus `music` (Eingang bleibt); Tastenfolgen der Konsole entfallen, dort
  steht `turn_on`; `exit_mode` `off` und das «Danach» des Kinos; alle übrigen Felder wie
  das Kino. `None`, wenn es nichts zu kopieren gibt (keine Aktionen, keine Konsole).
- **`spotify_einrichten(hub)`:** einmal beim Start (Marker `spielszenen-spotify-buero`),
  **nach** `einrichten` und `nachruesten` (ein Test hält die Reihenfolge im Start fest).
  «Noch nicht» ohne Marker: kein Kino, Kino noch ohne Ausgang, Kino ohne Konsole. «Schon
  da» (Kennung oder Name+Zimmer) mit Marker, ohne etwas anzulegen. Gelöscht heisst
  gelöscht. Eine Szene des Nutzers ändert er nie.
- **Die Tastenfolge für Spotify erfindet der Hub nicht:** Sie hängt an der Stelle der
  App auf dem Startbildschirm; der Nutzer trägt sie im Szeneneditor ein (Konsole →
  Tastenfolge). Das Protokoll sagt es beim Anlegen.
- **App:** `mdi:spotify` gibt es in der mitgelieferten Schrift (Glyphe 984263; ein
  Test liest die Glyphentabelle), gezeichnet über `SzenenSymbol` wie das Nintendo-Zeichen
  von 769. Die Schnellaktionen der Startseite können kein «mdi:» zeichnen und wählen nach
  dem Namen (`symbolNachName` in `lib/szenensymbol.ts`): «Spotify»/«Musik» bekommen die
  Noten statt des Funkelns.
- **Offen und ehrlich:** Nichts am Gerät gemessen. Ob die PS5 den Start der Spotify-App
  aus einer Hub-Sitzung zulässt, ist unbekannt - die Sitzung endet sofort und sauber
  (792), und `warten:N` am Ende der Tastenfolge gibt der Konsole Zeit. Rückfall wäre
  Spotify Connect auf einer Cast-Box (`play_playlist`); der ist **nicht** gebaut.
  Übersicht: `docs/spotify-buero.md`.
- **Nachbesserung nach der Prüfung:** Mehrere Tastenfolgen des Kinos an der Konsole werden
  zu **einem** `turn_on`; `on_start` und `category` des Kinos wandern mit (in der Doku
  genannt); vier Testlücken geschlossen (Ausgang erzwingen, Vorrang der Kennung
  `buero_kino`, Szenen aus der `config.yaml`, `set_mode` an der Sync Box), je mit Mutation
  rot.
- **Tests:** `hub/tests/test_spielszenen_spotify.py` (24; davon 19 der ersten Fassung: Kopie tief, Modus, Konsole,
  Ausgang, Idempotenz, Marker, kein Kino, schon da, gelöscht, Reihenfolge nach
  `nachruesten`, Gast-Geräte, Start); App: `szenensymbol.test.ts` um `mdi:spotify` und die
  Glyphe. Fünf Mutationen am Hub (flache Kopie, Modus, Tastenfolge bleibt, Ausgangsprüfung
  weg, Reihenfolge im Start vertauscht) sind rot.

Stellen: `hub/homepilot/core/spielszenen.py`, `hub/homepilot/core/hub.py`, `hub/tests/test_spielszenen_spotify.py`, `app/src/lib/szenensymbol.test.ts`, `docs/spotify-buero.md`, `docs/szenen-ausgang.md`, `CLAUDE.md`.

### 794. Hintergrund-Ortung: Schrittweite 50 → 200 m ✓ erledigt

Gemeldet aus dem Haus mit der iOS-Batterieansicht: HomePilot brauchte an Tagen mit viel
Bewegung bis zu 32 % der Batterie bei über vier Stunden Hintergrund und einer Minute auf
dem Bildschirm (Sa 19.12.: 4 h 14 min, iOS: «2 h 55 min länger als sonst»), an ruhigen
Tagen 3-8 %. Die Hintergrundzeit stammt von der laufenden Standortaufgabe
(`STANDORT_TASK`): Sie weckte die App alle `SCHRITT_METER` = 50 m, und jedes Mal lief das
Programm an und ging eine Anfrage an den Hub hinaus.

- **Geändert:** `SCHRITT_METER` 50 → 200 m, in `lib/ortungsschritt.ts` (rein, mit
  Begründung; `useOrtung.ts` führt sie weiter aus). Auf einer Fahrt rund viermal weniger
  Weckrufe. Der Schritt bleibt unter dem Durchmesser des Hauskreises (300 m), damit eine
  Durchfahrt einen Punkt darin hat; die Ankunft selbst hängt an der Zonenüberwachung.
- **Nicht geändert:** Genauigkeit (`Balanced`), `pausesUpdatesAutomatically: false` (iOS
  darf die Aufgabe dann nie von sich aus anhalten; ob ein `true` Meldungen verpassen würde,
  ist nicht gemessen, darum nicht angefasst), die Zonenüberwachung.
- **Korrektur einer Annahme:** `deferredUpdatesInterval` soll iOS bündeln lassen - Apple
  hat das mit iOS 13 abgekündigt, ob es noch wirkt, ist nicht gemessen. Der Kommentar in
  `useOrtung.ts` sagt es jetzt so; Ruhe soll der grössere Schritt bringen, nicht das
  Bündeln. Ebenso war «Stillstand kostet nichts» nie gemessen: Bei etwa 100 m Genauigkeit
  liegt ein Filter von 50 m unter dem Rauschen und kann auch im Stillstand wecken.
- **Offen und ehrlich:** Nichts am Gerät gemessen. Ob 200 m reicht, zeigt die
  Batterieansicht nach ein paar Tagen; reicht es nicht, wäre der nächste Hebel die
  Genauigkeit `Low` oder eine Mindestpause zwischen zwei Meldungen. Beides kann das
  Heimkommen verzögern. Nur App (OTA), keine native Änderung, `runtimeVersion` bleibt.
- **Tests:** `app/src/lib/ortungsschritt.test.ts` (drei: über dem Messrauschen, unter dem
  Hauskreis, deutlich grösser als die alten 50 m).

### 795. «Beamer aus» im Ausgang einer Szene: zweiter Weg über ADB ✓ erledigt

Gemeldet aus dem Haus: Beim zweiten Druck auf die aktive Szene «PS zocken» ging die
PlayStation aus, der Beamer nicht, in der App stand «Beamer Büro: Fernseher nicht
erreichbar – ist er am Strom und im selben Netz?». Der Ausgang (791) schickt dem Beamer
`turn_off` über seine Kachel, und die gehört der Android-TV-Integration: Sie kennt nur die
Power-Taste ihrer Fernbedienung. Deren Leitung lässt ein Beamer fallen, ohne sich zu
verabschieden - die Taste ging dann in `_taste` ins Leere und wurde zur Absage. Den zweiten
Weg, den der Beamerdienst längst hat (ADB, damit stellt er seinen Sleep-Timer in den
Standby), probierte niemand.

- **`BeamerDienst.standby_fuer(host, anlass)`** (`core/beamerdienst.py`): ist `host` der
  eingetragene Beamer, geht `input keyevent KEYCODE_SLEEP` über ADB hinaus - nicht die
  Power-Taste, die wechselt hin und her, `SLEEP` tut bei einem schlafenden Beamer nichts.
  `None`: nicht der Beamer (oder keine Adresse), die Kachel bleibt bei ihrer Absage.
  `True`: Befehl gesendet. `False`: auch ADB erreicht ihn nicht - er ist im Standby vom
  Netz und damit aus. Höchstens `STANDBY_FRIST` = 10 s, weil der Ablauf Schritt für Schritt
  wartet.
- **`AndroidTvIntegration._beamer_standby`**: ruft den Dienst, wenn `turn_off` an einem
  gekoppelten Gerät ohne Fernbedienung ankommt **oder** die Taste scheitert (Leitung zu,
  `ConnectionClosed`). Nur beim Ausschalten (ADB weckt keinen Beamer, und ein «ein» soll
  nie einen Standby-Befehl auslösen) und nur beim Beamer: Ein gewöhnlicher Fernseher bleibt
  im Standby im Netz, eine zu gewesene Leitung ist dort eine Störung und bleibt eine Absage.
- **Offen und ehrlich:** Am Gerät nicht gemessen. Ob `KEYCODE_SLEEP` den XGIMI Halo+ in den
  echten Standby bringt (und nicht bloss das Bild abstellt), steht nur an dem Sleep-Timer-
  Weg fest, der denselben Befehl nutzt; ob ADB freigegeben ist, sagt «Beamer einrichten».
  Bleibt er trotzdem an, steht im Hub-Protokoll eine Zeile «Beamer: … Standby über ADB
  geschickt» oder «über ADB nicht erreichbar» - daran sieht man, welcher Weg es war.
- **Tests:** `hub/tests/test_beamerdienst.py` (acht): Leitung zu, Leitung fehlt, Taste
  scheitert auf offen aussehender Leitung, gewöhnlicher Fernseher bleibt bei der Absage,
  auch ADB stumm gilt als aus, «ein» schickt nie Standby, Frist, fremdes Gerät. Vier
  Mutationen belegten sie rot (Rückfall entfernt, auch beim Einschalten, Adresse nicht
  geprüft, «nicht erreichbar» zählt nicht als aus).

### 796. Nachricht «nur zuhause»: unterwegs warten, beim Heimkommen zustellen ✓ erledigt

Gemeldet aus dem Haus, mit Bild: «Waschmaschine ist fertig» und «Geschirrspüler ist fertig»
lagen als «Dringlich» auf dem Sperrbildschirm, während der Besitzer des Telefons nicht
zuhause war - ausräumen kann man erst, wenn man da ist. Beide stammten aus selbst gebauten
Abläufen (der Wächter «Haushaltgerät noch voll» formuliert anders), und der Schritt
«Nachricht» ging an «Alle». Das Ziel «Wer zuhause ist» (599) gab es, aber es *verwirft*: Wer
beim Fertigwerden unterwegs ist, bekommt die Meldung nie - und das war nicht gemeint. Gewollt:
unterwegs nichts, beim Heimkommen die Meldung, **wenn sie dann noch gilt**.

- **Neues Feld `home_only`** an der Aktion `notify` (Editor: «Auch unterwegs» / «Nur
  zuhause» unter der Verzögerung, `notifyNurZuhause` in `screens/automations/entwurf.ts`).
  Fehlt das Feld, ändert sich nichts.
- **`core/zuhausemeldung.py` (rein):** `trennen` teilt die aufgelösten Empfänger in «sofort»
  und «wartet». Zurückgehalten wird nur, wer *nachweislich* anderswo steht (`away` oder ein
  benannter Ort) - unbekannt und keine Ortung gehen sofort raus, dieselbe Richtung wie
  `push.anwesende`: Eine Meldung darf nicht an der Ortung scheitern. `vormerken` hält dieselbe
  Meldung (Ablauf, Person, Auslöser) nur einmal vor und begrenzt die Ablage auf
  `HOECHSTENS` = 100. `noch_aktuell` fällt in drei Fällen durch: älter als
  `GUELTIG_SEKUNDEN` = 12 h, der Ablauf ist weg oder abgeschaltet, oder der Zustandswert
  des Auslösers ist ein anderer als beim Auslösen (die Maschine läuft wieder).
- **`core/zuhausewache.py`:** nimmt die Meldung beim Auslösen entgegen (`merken`, Ablage
  `zuhause_meldungen` in `hub.data`, übersteht also einen Neustart) und sieht alle 20 s nach
  (`tick`), ob jemand ausdrücklich `home` steht. Erst aus der Ablage nehmen, dann senden: Geht
  der Versand schief, fehlt eine Nachricht - sie kommt nicht bei jedem Takt wieder. Zugestellt
  wird über `push.recipients` mit der Kategorie des Ablaufs, also gelten Abbestellung und
  Ruhezeit der Person wie sonst. In `Hub` angemeldet (`zuhausewache`, Start/Stopp neben der
  Konsolenwache).
- **Grenzen, ehrlich:** «Noch aktuell» misst nur den *Zustandswert* des Auslösers. Eine
  Steckdosen-Waschmaschine, die auf «on» bleibt, gilt bis zum Ablauf der zwölf Stunden - der
  Hub sieht nicht, ob jemand ausgeräumt hat. Ein Kamerabild entfällt bei der nachgereichten
  Meldung (Standbild von vor Stunden). Wer von mehreren Personen weg ist, bekommt die Meldung
  einzeln beim eigenen Heimkommen; die anderen bekamen sie schon.
- **Tests:** `hub/tests/test_zuhausemeldung.py` (27): reine Regeln (Trennen, Vormerken,
  Gültigkeit, Abfertigen) und vier Wege durch den Ablauf-Motor - unterwegs nichts, beim
  Heimkommen genau einmal; Maschine wieder gestartet → nichts; Ablauf abgeschaltet → nichts;
  ohne Schalter oder ohne Ortung wie bisher. Die Mutation «Schalter wird ignoriert» machte vier
  davon rot. App: `entwurf.test.ts`, «Nachricht nur zuhause» (vier).

### 797. Sync Box am Ende einer Szene wirklich ausschalten (Ruhezustand) ✓ erledigt

Gemeldet aus dem Haus: Beim zweiten Druck auf «PS zocken», «Kino Büro» und die anderen
Büro-Abläufe gingen die Ambilights und die HDMI Sync Box nicht aus. Der Ausgang (791)
schickte der Box `turn_off`, und der heisst bei ihr `syncActive: false`: Das Lichtspiel
endet, die Box bleibt aber in der **Durchleitung** an und leuchtet. Das war so beabsichtigt
- für die Kachel, bei der der Fernseher weiterlaufen soll -, aber am Ende einer Szene, in
der Beamer und Konsole schon im Standby sind, ist es nicht, was «aus» meint.

- **`standby`** (`integrations/hue_sync.py`, `befehl_koerper`): `{"mode": "powersave"}`, der
  Ruhezustand der Box, wie der Ein/Aus-Knopf der Hue-App. Ein neuer Befehl neben `turn_off`,
  das unverändert bleibt.
- **`aus_befehl`** (`core/szenenausgang.py`, rein): nimmt `standby`, wo ein Gerät ihn kennt,
  sonst `turn_off`, sonst `pause`. Nur die Sync Box kennt ihn - Beamer, Lampen, Steckdosen
  bekommen weiter `turn_off`. `standby` zählt wie `turn_off` als Aus-Befehl (`AUS_BEFEHLE`).
- **Wieder einschalten:** Ein «ein» aus dem Ruhezustand schickt den zuletzt gespielten
  Modus (sonst Video) ausdrücklich mit - ein blosses `syncActive` weckt die Box nicht
  verlässlich. Aus der Durchleitung bleibt es beim blossen Start.
- **Die Ambilights selbst:** Das «Danach» der Büro-Abläufe schaltet die Lampen des
  Entertainment-Bereichs nach 5 s aus (`danach` in `core/spielszenen.py`) - **wenn** der Hub
  den Bereich beim Anlegen kannte. Ob das im Haus zutrifft, hängt am gespeicherten «Danach»
  jeder Szene und ist hier **nicht** belegt; die Ursache für sitzenbleibende Lampen ist offen
  (Hub-Protokoll der Szene und das «Danach» im Szeneneditor würden es zeigen).
- **Offen und ehrlich:** An einer echten Box nicht gemessen. Ob sie `powersave` ohne weiteres
  annimmt und aus dem Ruhezustand mit `syncActive` plus Modus aufwacht, steht noch aus; lehnt
  sie ab, steht im Hub-Protokoll «Sync Box … lehnt … ab» mit dem Körper.
- **Tests:** `hub/tests/test_szenenausgang.py` (drei: Sync Box bekommt `standby`, ein
  Schalter ohne ihn `turn_off`, der Ausgang schickt der Box `standby` und dem Beamer
  `turn_off`), `hub/tests/test_hue_sync.py` (drei: Körper, Wecken mit Modus, ein Weg durch den
  Hub mit der Attrappe der Box). Zwei Mutationen (Vorrang von `standby` entfernt, `standby`
  als `syncActive: false`) machten sie rot.

### 798. Szenen «Weihnachten» und «Bescherung» + Szenenschritt «Ablauf ein/aus» ✓ erledigt

Gewünscht aus dem Haus: Zwei Knöpfe auf der Startseite. **Weihnachten:** Weihnachtsbaum
(Twinkly) an, der Ablauf «Licht Eingang» **und das Licht im Eingang** aus, die Playlist in der
Gruppe «Wohnung», gemischt, in Wiederholung, auf 20 %. **Bescherung:** Baum an, die Abläufe
«Licht Gang» und «Licht Eingang» aus, alle Lichter aus - **Eingang und Gang eingeschlossen,
nur der Baum nicht** (beide sind Gruppen; `alle_lichter` nimmt darum die Gruppen mit,
`eingang_lichter` sucht im Zimmer «Eingang» oder am Namen). Zwei Lücken: Eine Szene konnte keinen **Ablauf**
schalten (nur ein Ablauf konnte das, über den Schritt «Ablauf»), und `play_playlist` kannte
weder Wiederholung noch Lautstärke.

- **Szenenschritt `automation_enable` / `automation_disable`** (`core/szenenausgang.py`:
  `ABLAUF_BEFEHLE`; `core/scenes.py`; `AutomationEngine.ablauf_stellen` und rein
  `ablauf_finden` in `core/automation.py`): `entity_id` ist Name oder Kennung des Ablaufs.
  Dieselbe Schreibweise wie der Ablauf-Schritt («Ablauf» → `_ablauf_stellen`, jetzt mit einem
  Absender-Text statt des aufrufenden Ablaufs). Zwei gleich heissende Abläufe sind keiner -
  der Schritt meldet sich als nicht geschaltet, die Szene läuft weiter. Ausgang und Rückweg
  einer Szene fassen ihn **nicht** an.
- **`play_playlist`** (`integrations/spotify.py`): zusätzlich `repeat` und `volume`, beides
  vor dem Start geprüft (`repeat_wunsch`, `lautstaerke_wunsch`), damit eine Vertippung nicht
  nach dem Start scheitert. Wiederholung gleich nach dem Start auf der Ziel-Box, Lautstärke
  `LAUTSTAERKE_PAUSE` = 3 s später über den vorhandenen Weg (Cast bei Gruppen, sonst Spotify).
- **`core/weihnachtsszenen.py`** (rein: `weihnachtsszenen`, `baum_finden`, `ablauf_finden`,
  `alle_lichter`; Anlegen: `einrichten`, im Hub-Start nach den Büro-Abläufen, Marker
  `weihnachtsszenen`): Baum und Abläufe werden am Namen gesucht, nicht geraten; ohne Baum
  geschieht nichts und nichts wird vermerkt. Die Szenen lösen nur aus (`toggles: false`), auf
  der Startseite (`on_start`), ohne Zimmer. In der Bescherung steht der Baum **nach** dem
  Aus aller Lampen, denn er gilt selbst als Licht.
- **App:** Der Szeneneditor hat für die neuen Schritte keine Eingabe, reicht sie aber
  unverändert durch (`durchgereicht` in `lib/szenen.ts`, Feld `daten`). Ohne das hätte Öffnen
  und Speichern aus `repeat` ein `repeat` ohne Beilage gemacht - und das schaltet Spotify nur
  um - und aus der Playlist ein blosses `play`.
- **Offen und ehrlich:** Nichts am Gerät geprüft. Ein Editor-Schritt «Ablauf ein/aus» fehlt;
  wer die Szenen ändern will, ändert die vorhandenen Schritte. Die Playlist-Kennung steht fest
  im Code (`PLAYLIST_URI`). Übersicht: `docs/weihnachtsszenen.md`.
- **Tests:** `hub/tests/test_weihnachtsszenen.py` (21): Suchen, beide Szenen, Anlegen mit und
  ohne Baum, der Szenenschritt (Name, Kennung, unbekannt, zweideutig), die Wünsche und
  `play_playlist` mit einer aufzeichnenden Attrappe; App `szenen.test.ts` (vier). Zwei
  Mutationen (Szenenschritt entfernt, Wiederholung entfernt; in der App `repeat` nicht
  durchgereicht) machten sie rot.

### 799. «Weihnachten» und «Bescherung» bleiben aktiv und stellen den Stand von vorhin her ✓ erledigt

Gewünscht aus dem Haus: «Beide Szenen sollen aktiv bleiben, und wenn man sie deaktiviert, soll es
den Zustand von vorhin übernehmen (Lichter, Musik, Abläufe usw.).» Punkt 798 hatte sie als
«löst nur aus» angelegt, weil ein Ablauf sich nicht zurückschalten liess und die Musik nicht
verstummte - genau diese beiden Lücken schliesst 799, und das Feld `toggles: false` fällt weg.

- **Abläufe im Rückweg** (`core/szenenrueckweg.py`, `core/scenes.py`): Ein Ablauf steht im Stand
  als Eintrag der Art «ablauf» (`_ablauf_eintrag`, `AutomationEngine.ablauf_stand`); `zielzustand`
  kennt `automation_enable/disable` als `{"ablauf": "an"/"aus"}`. Damit gilt dieselbe Regel wie bei
  Geräten: Nur was die Szene wirklich geändert hat, kommt zurück - ein Ablauf, der schon aus war,
  bleibt aus. Der Rückweg führt ihn über `ablauf_stellen` aus (`_rueckweg_gehen`), nicht über ein
  Gerät. Handeingriff (Ablauf wieder an) = Szene verlassen, der Knopf leuchtet nicht mehr.
- **Musik:** Lief vorher dieselbe Playlist, ist nichts zu ändern. Lief eine **andere**
  (`wechselt_playlist`: ein Wechsel des Kontexts zählt, obwohl der Zustand «playing» gleich
  bleibt), startet der Rückweg sie wieder (`play_playlist` mit Gerät, Mischen, Wiederholen;
  von vorn). Sonst - nichts, ein Titel, Pause - hält er an. Der Zweig gilt nur für
  `play_playlist`: ein gewöhnliches «pause» einer Szene wird weiter mit «play» zurückgenommen.
- **Lautstärke** (`lautstaerke_rueckweg`): `play_playlist` setzt sie in seinen Zusatzdaten, nicht
  als Schritt - der Rückweg sah sie nicht. Er liest jetzt die Box, die der Schritt beim Namen nennt
  (`_boxen`, Name ohne Rücksicht auf Gross/Klein), und stellt ihren Wert von vorhin wieder her.
- **Bestehende Häuser:** `weihnachtsszenen.nachruesten` (Vermerk `weihnachtsszenen-rueckweg`)
  nimmt den beiden alten Szenen **nur** `toggles: false` ab, einmal; neu angelegte tragen beide
  Vermerke. Nach dem ersten Start mit diesem Stand leuchten sie.
- **Offen und ehrlich:** Nichts am Gerät geprüft. Die alte Playlist startet von vorn, nicht mitten
  im Titel; hielt der Rückweg nur an, bleiben Mischen und Wiederholen, wie die Szene sie setzte.
  Heisst die Box bei Spotify anders als bei Cast, bleibt die Lautstärke auf 20 %. Abläufe aus der
  `config.yaml` kommen nach einem Neustart wieder ein - dann gilt die Szene als verlassen.
- **Tests:** `hub/tests/test_weihnachtsszenen.py` (40, 19 neu): Rückweg der Abläufe, Playlist
  (wechselt, wiederherstellen, anhalten, gleiche Playlist, gewöhnliches Pause bleibt), Lautstärke,
  zwei Wege durch den Hub (Licht + zwei Abläufe; Musik + Gruppe im Demo-Haus), Nachrüsten.
  Fünf Mutationen machten sie rot (Ablauf nicht im Stand, Ablauf-Rückbefehl nicht ausgeführt,
  Lautstärke nicht verdrahtet, Playlist-Wechsel zählt nicht, frühere Playlist nicht gestartet).

### 800. Hintergrundbild für die Startseite ✓ erledigt

Nutzerwunsch: «kannst du dieses bild als hintergrund machen?» (ein Landschaftsfoto). Auf Rückfrage:
hinter die **Startseite**, gespeichert **im Hub für alle Geräte**. Das Foto selbst liegt nicht im
Repository (öffentlich, das Bild gehört dem Nutzer); die Tests benutzen erfundene Bytes.

- **Hub** (`core/hintergrundbild.py`, `api/routes/hintergrund.py`): eine Datei neben der Datendatei in
  einem eigenen Ordner `hintergrund/` (nicht bei den Zimmerfotos, deren Aufräumer sie wegwürfe),
  `GET/PUT/DELETE /api/hintergrund` und `GET /api/hintergrund/image`. Regeln, Formate und Fehlertexte
  von `raumbilder.entpacke`. Setzen/Entfernen: `edit_devices`.
- **App** (`lib/hintergrundbild.ts`, `components/HintergrundBild.tsx`, `components/Hintergrundwahl.tsx`):
  Foto unter dem halb durchsichtigen Verlauf des Designs, nur hinter «Start». **Die Stärke des
  Schleiers wird je Design gerechnet** (`schleierDeckkraft`: kleinste Deckkraft, bei der Schrift vor
  einem ganz weissen und einem ganz schwarzen Foto lesbar bleibt). Ein fester Wert 0.7, den ich
  zuerst nahm, liess die dunklen Designs vor einem weissen Foto durchfallen (3.9 statt 4.5) - 0.85
  hielt, hätte aber die hellen Designs ohne Not zugedeckt.
- **Tests:** `hub/tests/test_hintergrundbild.py` (11), `app/src/lib/hintergrundbild.test.ts` (37, für
  alle sieben Paletten), `app/src/components/Hintergrundwahl.test.tsx` (9). Zehn Mutationen machten sie
  rot (Ordner bei den Zimmerfotos, altes Format bleibt, Gast darf setzen, kein Zwischenspeicher, Bild
  in anderen Reitern, Schleier immer am Minimum, kein Token in der Adresse, Stand nicht aus der
  Antwort, Absage des Hubs ignoriert, Bildschicht fängt Tipps ab).
- **Offen und ehrlich:** Nichts am Gerät geprüft; gemessen ist der Kontrast, nicht der Eindruck. Ein
  Bild für alle.

### 801. Ortung schonen: im Stillstand anhalten, «Laufende Ortung» abschaltbar ✓ erledigt

Anlass: Die Batterieanzeige des iPhones zeigte HomePilot mit 35 % des Verbrauchs eines Tages, davon
rund zwei Stunden «Hintergrund» bei vier Minuten auf dem Bildschirm. Gemessen ist das nicht auf die
Ortung zurückgeführt - sie ist der einzige Hintergrundmodus der App und der naheliegende Grund.

- **`pausesUpdatesAutomatically: true`** (`STANDORT_ABLAUF` in `lib/ortungsplan.ts`). Mit `false` durfte
  iOS die laufende Aktualisierung im Stillstand nicht anhalten, obwohl der Erlaubnistext «im Stillstand
  misst die App nichts» verspricht. Preis: Nach einer Pause setzt iOS nicht in jedem Fall sofort fort;
  die Zonenüberwachung läuft daneben weiter und meldet Ankunft und Weggehen unabhängig davon.
- **Schalter «Laufende Ortung»** (je Gerät, ab Werk an, nur sichtbar solange die Ortung läuft): Aus
  beendet die laufende Aktualisierung und lässt die Zonenüberwachung stehen. Was dann fehlt, ist die
  Entfernung zuhause zwischen zwei Orten («Wann ist er da?»). Die Regel ist rein
  (`ortungsplan`: Pause und Ausschalten halten beides an), der Satz unter dem Schalter nennt auch,
  was es kostet (`laufendHinweis`). Ein gespeicherter Stand aus der Zeit davor gilt als «an».
- **Der falsche Satz in den Einstellungen** («kein laufender Standort, sonst wäre der Akku am
  Nachmittag leer») ist ersetzt: Es gibt die laufende Aktualisierung seit Punkt 794.
- Das Laden der nativen Module ist eine eigene Funktion (`lib/ortungsmodul.ts`): Ein `import()` im Hook
  liess sich im Testlauf nicht ersetzen, und `--experimental-vm-modules` hätte den ganzen Aufbau
  umgestellt. Verhalten in der App unverändert.
- **Tests:** `lib/ortungsplan.test.ts` (12), `hooks/useOrtung.test.tsx` (12, die Hook-Wege: Start,
  Schalter, Pause, Ausschalten, alter Stand).
- **Offen und ehrlich:** Ob es die Batterie wirklich schont, zeigt erst die Anzeige des Telefons nach
  ein paar Tagen. Eine OTA-Fassung genügt, kein neuer TestFlight-Build.

### 802. Zweiter Druck auf «Weihnachten» startete neu: Musik zählt nicht als «verlassen» ✓ erledigt

Nutzerwunsch: «Wenn ich erneut auf die Szene Weihnachten klicke, schaltet sie sich nicht aus. Sie
startet einfach erneut.» (Punkt 799 sollte genau das beenden.)

- **Ursache, soweit sie sich belegen lässt:** `szene_gilt_noch` verlangte, dass **jeder** prüfbare
  Schritt noch so steht - auch die Wiedergabe der Playlist und die Lautstärke. Wer in der Bescherung
  die Musik anhält oder lauter dreht, hatte die Szene damit «verlassen», und der zweite Druck löste
  neu aus (und die Musik startete wieder). Ob das bei ihm der Grund war, ist **nicht** bestätigt;
  darum nennt der Hub seit dieser Änderung den Grund.
- **Regel (`massgebend` in `core/szenenrueckweg.py`):** Wiedergabe und Lautstärke (`WEICHE_BEFEHLE`)
  entscheiden nur, wenn die Szene sonst nichts Prüfbares hat («Radio an»). Licht, Baum, Abläufe und
  Schalter bleiben das Mass.
- **Protokoll:** Löst ein Druck neu aus, obwohl ein Rückweg gespeichert ist, steht eine Zeile mit den
  Schritten, die nicht mehr stimmen («Szene 'X': Druck löst neu aus … - gilt nicht mehr: …»,
  `abweichungen_text`, `Scenes._druck_begruendung`). `szene_gilt_noch` und das Protokoll rechnen
  über dieselben `pruefungen`, damit sie sich nie widersprechen.
- **Tests:** 10 neu in `test_weihnachtsszenen.py` (Musik angehalten, Lautstärke geändert, hartes Mass,
  Szene nur mit Musik, Protokollzeile, kein Lärm bei normalem Druck, ganzer Weg im Demo-Haus).
- **Offen und ehrlich:** Nichts am Haus geprüft. Löst der zweite Druck weiter neu aus, steht die
  Begründung im Protokoll: `docker logs --since 5m homepilot-hub 2>&1 | grep "löst neu aus"`. Gibt es
  keine Zeile, steht die Szene auf «Löst nur aus» (Szeneneditor → «Nach dem Auslösen») oder es ist
  kein Rückweg gespeichert.

### 803. Szene «Weihnachten» zeigt sich immer aktiv und nimmt nichts zurück ✓ erledigt

Nutzerwunsch: «Es macht die Szene immer noch nicht rückgängig. Es zeigt sie immer als aktiv an.» (nach
Punkt 802).

- **Ursache (aus dem Code belegt, am Haus nicht gesehen):** Der Hub rechnete den Rückweg bei **jedem**
  Auslösen neu aus dem jetzigen Stand. Löste eine Szene, die schon lief, noch einmal aus (zweiter
  Druck bei zeitweise «verlassen», ein `activate` vom Widget), stand als «vorhin» der Stand der Szene
  selbst da: Der Rückweg war leer, und ein leerer Rückweg wird nicht gespeichert, der alte also
  gelöscht. Danach galt die Szene weiter als aktiv (Baum, Licht und Abläufe stehen ja so), hatte aber
  nichts zum Zurücknehmen - und `toggle` löste bei «aktiv, kein Rückweg» **neu aus**, für immer.
- **Behalten:** Läuft die Szene noch und kennt ihren Rückweg, bleibt er (`_ausloesen` in
  `core/scenes.py`). «Vorhin» ist der Stand vor dem **ersten** Druck.
- **Ausgang ohne Rückweg** (`ausgang_ohne_rueckweg` in `core/szenenrueckweg.py`, rein): Eine aktive
  Szene ohne Rückweg nimmt zurück, was ein eindeutiges Gegenteil hat - Baum und Geräte aus, Abläufe
  wieder ein, Musik angehalten (`GEGENBEFEHL`) -, dann das «Danach». Was die Szene ausgeschaltet oder
  gestellt hat, bleibt: ob es vorher brannte, weiss der Hub nicht. Hat die Szene nichts mit
  eindeutigem Gegenteil, löst der Druck wie bisher neu aus. Das holt auch ein Haus heraus, in dem eine
  Szene schon festgefahren ist.
- **Ein alter Test hielt das Gegenteil fest** (`test_bei_restore_ohne_gespeicherten_rueckweg_loest_der_
  druck_wieder_aus`) und ist auf die neue Regel umgestellt; der Fall ohne eindeutiges Gegenteil hat
  einen eigenen.
- **Tests:** 7 neu (Hub: Rückweg bleibt, festgefahrene Szene lässt sich beenden, Szene ohne Gegenteil
  löst neu aus; rein: Gegenbefehle, Reihenfolge, nur was das Gerät kann). Zwei Mutationen machten sie
  rot (Rückweg wird überschrieben; Ausgang ohne Rückweg fehlt).
- **Offen und ehrlich:** Am Haus nicht geprüft. Nach dem Update lässt sich «Weihnachten» einmal
  beenden: Der Baum geht aus, die Abläufe kommen wieder, die Musik hält an. Der Stand «Lichter wie
  vorhin» ist dabei nicht mehr zu holen, wenn der Rückweg schon verloren ging; ab dem nächsten Druck
  stimmt er wieder.

### 804. Plex-Kachel nur für das eigene Konto ✓ erledigt

Nutzerwunsch: Die Kachel soll nur melden, was das eigene Konto («Fam.Gross») schaut. Auf dem Server liefen
vier Sitzungen, die gemeldete war «Dune» eines fremden Kontos, mitten im eigenen Haus als «läuft»
angezeigt - auch über Muse, den Assistenten.

- **Ursache:** `/status/sessions` liefert die Sitzungen **aller** Konten des Servers. Die Kachel nahm die
  erste spielende und zählte den Rest (`zustand`).
- **Einstellung:** `user: Fam.Gross` oder `users: [A, B]` am Plex-Block der `config.yaml`
  (`benutzer_liste`, `nur_benutzer` in `integrations/plex.py`, beide rein). Gross- und Kleinschreibung zählen
  nicht, eine Sitzung ohne Konto gehört niemandem, ohne Angabe bleibt alles wie bisher. `sessions` zählt
  danach nur noch die eigenen.
- **Nur Anzeige:** Der Server liefert die fremden Sitzungen weiter; der Hub wirft sie vor dem Zustand weg.
  Wer sie auch dem Server verbergen will, tut das bei Plex (Freigaben), nicht hier.
- **Tests:** 8 neu, darunter zwei, die die echte Abfrage (`setup`, `_refresh`) mit einer gespielten Antwort
  durchlaufen. Drei Mutationen (Filter beim Abfragen weg, Konfiguration nicht gelesen, Schreibweise zählt)
  machten je genau den dazugehörigen Test rot.
\n
### 805. Prüfwerkzeug: Warum nimmt der zweite Druck die Szene nicht zurück? ✓ erledigt

Nutzerwunsch: «Kontrolliere alle Szenen. Im Schlafzimmer lässt sich die Szene … nicht deaktivieren.» Von
aussen sieht man nur den Knopf; es gibt fünf ganz verschiedene Gründe.

- **Werkzeug:** `docker exec homepilot-hub python -m homepilot.szenencheck` (`szenencheck.py`) liest Szenen,
  Geräte und Abläufe über die API und schaltet nichts. Je Szene: bleibt sie aktiv, gilt sie gerade, was tut
  der zweite Druck; bei den auffälligen (`<-- !`) steht der Grund darunter, dazu Schritte ohne Gerät und
  Schritte, die der Hub nicht ablesen kann.
- **Regeln rein** in `core/szenenurteil.py` (`szenenurteil`, `geraete_stand`, `ablauf_eintraege`), mit
  denselben Funktionen wie der Knopf (`szenenrueckweg`): «Löst nur aus» gestellt; **kein Schritt ablesbar**
  (nur Farbe oder «umschalten» - die Szene gilt nie als aktiv, der zweite Druck löst jedes Mal neu aus); der
  Raum steht nicht mehr so; aktiv ohne Rückweg und ohne eindeutiges Gegenteil (Punkt 803); Schritt ohne Gerät.
- **Tests:** 12, darunter zwei, die das Urteil mit dem echten zweiten Druck auf einem Demo-Hub vergleichen.
  Drei Mutationen machten je die zuständigen Tests rot.
- **Offen:** Der Bericht beschreibt, was ist - er ändert keine Szene. Ob und wie man «nur Farbe» ablesbar
  machen sollte (die Farbe der Lampe vergleichen), ist eine eigene Frage.

### 806. Ein Ablauf, den eine Szene ruhen lässt, bleibt nicht mehr für immer aus ✓ erledigt

Nutzerfall: Das Bewegungslicht im Gang schaltete weder ein noch aus. `docker exec … ` zeigte «Licht Gang»
auf «eingeschaltet: False», beide Weihnachts-Szenen nicht aktiv. Der Zustand liegt auf der Platte und
überlebt Updates - niemand stellte ihn zurück.

- **Ursache 1 - der Rückweg ging beim erneuten Auslösen verloren.** Gilt eine Szene nicht mehr (jemand hat ein
  Licht angemacht) und wird erneut ausgelöst, rechnet der Hub den Rückweg neu - und sieht «Licht Gang»
  **schon aus**. Dort ändert die Szene nichts, also steht der Ablauf nicht im neuen Rückweg, und der alte
  wird überschrieben. Der zweite Druck stellte alles zurück, nur den Gang-Ablauf nicht.
  `ablauf_rueckweg_behalten` (`core/szenenrueckweg.py`) übernimmt den alten Schritt für einen Ablauf, der noch
  so steht, wie die Szene ihn gestellt hat; hat jemand ihn seither von Hand umgestellt, gilt das.
- **Ursache 2 - niemand sah nach.** Eine Szene, die einen Ablauf ruhen lässt, hält ihn nur, solange sie gilt.
  Neu: ein Zeitgeber je solche Szene (`_ruhe_stellen`/`_ruhe_blick` in `core/scenes.py`, alle 120 s, nach
  einem Neustart neu gestellt). Gilt die Szene **durchgehend zehn Minuten** nicht mehr (`ruhe_urteil`, rein),
  springen ihre Abläufe auf den Stand von vorhin zurück; die Lichter bleiben unangetastet, denn die hat
  inzwischen jemand umgestellt. Ein Ablauf, der schon vor der Szene aus war, bleibt aus. Szenen, die nur
  auslösen, und Szenen mit «Alles ausschalten» sind ausgenommen.
- **Prüfwerkzeug:** `szenencheck` nennt in einem eigenen Abschnitt Abläufe, die eine Szene ausschaltet,
  obwohl sie nicht mehr gilt (`ruhende_ablaeufe`).
- **Tests:** `tests/test_ablauf_freigabe.py` (14, davon einer, der den Fehlerweg vom Auslösen bis zum
  zweiten Druck nachfährt), dazu vier in `test_szenenurteil.py`. Sechs Mutationen machten je den
  zuständigen Test rot.
- **Offen:** Die Frist ist fest (zehn Minuten). Wer die Bescherung länger ohne Gang-Bewegungslicht feiern
  will, muss die Szene nur gelten lassen - das Licht ausgeschaltet lassen.
- **Nachtrag (Prüfung am Haus):** `szenencheck` prüft jetzt auch das «Danach» der Szenen auf Schritte ohne
  Gerät (dort schalten die Büro-Abläufe die Lampen der Sync Box aus - zeigt ein Schritt ins Leere, bleiben die
  Ambilights an) und nennt beim «verlässt ohne Rückweg» den Grund samt den Schritten, die der Druck zurücknimmt.

