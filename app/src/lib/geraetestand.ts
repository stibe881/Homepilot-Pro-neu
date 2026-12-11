/**
 * Die Einstellungen dieses Geräts neu zusammenbauen, ohne etwas zu
 * verlieren.
 *
 * Was am Gerät liegt (`HubSettings`, api/types.ts), wird als Ganzes
 * gespeichert: Was beim Schreiben nicht im Objekt steht, ist danach weg.
 * Die meisten Stellen schreiben deshalb `{ ...bisher, eines: neu }` und
 * können nichts vergessen. Drei Stellen in screens/SettingsScreen.tsx
 * können das nicht - Speichern von Name und Adresse, Abmelden, der Scan
 * eines QR-Codes -, weil sie nicht einen Wert ändern, sondern den Zugang
 * neu setzen. Sie zählten ihre Felder von Hand auf, jede für sich, und
 * jede vergass mit der Zeit etwas anderes: erst die Sperren, dann die
 * Kachelgrösse. Wer ein neues Feld anlegte, musste alle drei kennen.
 * Eine vierte Stelle liegt ausserhalb des Bildschirms: der Zugangslink
 * in App.tsx, der den Zugang ebenfalls neu setzte und das Gerät dabei
 * vergass (`zugangUebernehmen`, unten).
 *
 * Deshalb steht das Zusammenbauen hier, einmal. Was der Bildschirm über
 * dieses Gerät gerade hält, ist ein Wert (`Geraetestand`) - ein neues
 * Feld kommt dort hinein, und der Übersetzer sagt an allen drei Stellen
 * Bescheid, statt dass es an einer still fehlt. Anlass war «Mit dem
 * 3D-Haus öffnen» (Punkt 782): Ein Wandtablet, das nach dem nächsten
 * Speichern wieder auf der Startseite aufmacht, fällt erst Tage später
 * auf, und niemand bringt es dann noch mit dem Speichern zusammen.
 *
 * Reines Rechnen; wer speichert, ist der Bildschirm.
 */
import type { HubSettings } from '../api/types';

/**
 * Was der Einstellungsbildschirm über dieses Gerät hält und mit jedem
 * Schreiben mitgibt - auch über ein Abmelden hinweg: Die Eigenschaften
 * hier gehören zur Installation, nicht zur Person, die gerade angemeldet
 * ist.
 *
 * Alle Felder sind Pflicht, mit Absicht: Ein neues muss an jeder Stelle
 * genannt werden, die einen solchen Stand baut, sonst übersetzt die App
 * nicht.
 */
export interface Geraetestand {
  theme: HubSettings['theme'];
  panel: boolean;
  appSymbol: HubSettings['appSymbol'];
  grundriss: boolean;
  /** «Mit dem 3D-Haus öffnen» - siehe `hausStart` in api/types.ts. */
  hausStart: boolean;
  /** Die Kachelgrösse (lib/dichte.ts). Beim Abmelden ging sie verloren:
   *  Das Tablet im Flur hatte nach dem nächsten Anmelden wieder Kacheln
   *  in Normalgrösse. */
  dichte: HubSettings['dichte'];
  /** Der Kindermodus (Name des Kindes, oder `null`). Wer sich am
   *  Kinderzimmer-Tablet abmeldet und wieder anmeldet, bekam vorher die
   *  volle App - bei bestehendem Wandpanel-Modus, nur ohne die
   *  Beschränkung auf die Kinderseite. */
  kindPanel: HubSettings['kindPanel'];
}

/**
 * Die Felder dieses Geräts, die ein Zugangslink übernimmt - jedes
 * Feld von `Geraetestand`, ausser dem Erscheinungsbild.
 *
 * Als Verzeichnis über `keyof Geraetestand` und nicht als Liste von
 * Hand: Kommt ein Feld dazu, übersetzt die App erst, wenn es hier
 * entschieden ist - dasselbe Versprechen wie bei den Pflichtfeldern oben.
 *
 * Das Erscheinungsbild bleibt draussen, mit Absicht: Es liegt auch beim
 * Hub (`persoenlichSetzen` in App.tsx) und wird für jemanden, der ohne
 * eigenes dasteht, von dort geholt. Wer per Link als eine andere Person
 * hereinkommt, soll deren Anblick sehen und nicht den der Vorgängerin.
 */
const BEIM_LINK_BLEIBT: Record<Exclude<keyof Geraetestand, 'theme'>, true> = {
  panel: true,
  appSymbol: true,
  grundriss: true,
  hausStart: true,
  dichte: true,
  kindPanel: true,
};

/**
 * Den Zugang aus einem Einladungslink übernehmen, ohne dem Gerät etwas zu
 * nehmen (rein, testbar).
 *
 * «Wer den Link öffnet, will als diese Person hinein» (App.tsx) - die
 * Person wechselt, das Gerät nicht. Der Link galt als Anmeldung von Hand
 * und tat es doch nicht: «Speichern & verbinden» behält, was am Gerät
 * steht, der Link ersetzte alles durch Adresse, Token und Name. Ein
 * Wandtablet, auf dem jemand den Link einer neuen Person öffnet, machte
 * danach wieder auf der Startseite auf, ohne Wandpanel, ohne Kachelgrösse
 * (Punkt 782: «Mit dem 3D-Haus öffnen»).
 *
 * Was der Link selbst mitbringt, gilt vor dem, was am Gerät stand.
 */
export function zugangUebernehmen(
  bisher: Partial<HubSettings> | null | undefined,
  ausLink: HubSettings
): HubSettings {
  const geraet: Record<string, unknown> = {};
  for (const feld of Object.keys(BEIM_LINK_BLEIBT)) {
    const wert = bisher?.[feld as keyof HubSettings];
    if (wert !== undefined) geraet[feld] = wert;
  }
  return { ...geraet, ...ausLink };
}

/**
 * Die Einstellungen aus Grundstock, Zugang und Gerätestand bauen (rein,
 * testbar).
 *
 * - `grund`: worauf aufgebaut wird. Beim Speichern die bisherigen
 *   Einstellungen - was sonst noch am Gerät steht, bleibt damit
 *   erhalten, ohne dass es jemand aufzählen muss. Beim Abmelden `null`:
 *   Dort bleibt nur, was im Gerätestand steht.
 * - `zugang`: Adresse, Token und Name, wie sie gerade gelten sollen.
 * - `stand`: die Schalter dieses Geräts. Sie stechen den Grundstock -
 *   der Bildschirm hält den neueren Wert.
 */
export function einstellungenMit(
  grund: Partial<HubSettings> | null | undefined,
  zugang: Pick<HubSettings, 'url' | 'token' | 'name'>,
  stand: Geraetestand
): HubSettings {
  return { ...(grund ?? {}), ...zugang, ...stand };
}
