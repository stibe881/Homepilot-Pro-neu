import { Entity } from '../api/types';
import { istPerson } from './batterien';

/**
 * Filter und Sortierung der Geräteliste.
 *
 * Man kommt mit einer von vier Fragen auf diese Seite: Was ist nicht
 * erreichbar? Wo ist die Batterie leer? Was hat keinen Raum? Was habe
 * ich ausgeblendet? Der Hub beantwortete alle vier längst – es gab nur
 * keinen Knopf dafür, und hundert Geräte blieben eine Bleiwüste zum
 * Durchscrollen.
 */

export type GeraeteFilter = '' | 'offline' | 'batterie' | 'ohne-raum' | 'ausgeblendet';
export type GeraeteSortierung = 'selbst' | 'raum' | 'art' | 'gesehen';

/**
 * Die Sortierungen mit ihren Wörtern - eine Liste, kein Ringschluss.
 *
 * Der Knopf auf der Geräteseite zählte durch: antippen, und die
 * Reihenfolge sprang zur nächsten von vier. Was es zu holen gibt, sah
 * man nie - man tippte, bis das Richtige dastand, und wer eins zu weit
 * kam, musste dreimal weiter. Die Namen standen dabei dreimal im
 * Bildschirm als verschachtelte Fragezeichen-Ketten (Knopf, Beschriftung
 * für die Sprachausgabe, Weiterschalten); hier stehen sie einmal.
 */
export const SORTIERUNGEN: {
  key: GeraeteSortierung;
  label: string;
  hinweis: string;
}[] = [
  // «Eigene Reihenfolge» steht nicht mehr zur Wahl (Punkt 759): Die
  // Geräteseite ist ein Verzeichnis, keine Kachelwand - gezogen wird
  // dort, wo man die Reihenfolge sieht, im Raum.
  { key: 'raum', label: 'Nach Raum', hinweis: 'Küche, Wohnzimmer, Flur …' },
  { key: 'art', label: 'Nach Art', hinweis: 'Alle Lichter, alle Storen, alle Melder.' },
  {
    key: 'gesehen',
    label: 'Lange nicht gesehen',
    hinweis: 'Das stummste Gerät zuoberst - die Liste zum Nachsehen.',
  },
];

/** Wie die aktuelle Sortierung heisst (rein, testbar). */
export function sortierungsWort(sortierung: GeraeteSortierung): string {
  return SORTIERUNGEN.find((eintrag) => eintrag.key === sortierung)?.label ?? '';
}

/** Ab hier gilt eine Batterie als «demnächst dran» – derselbe Wert wie in
 *  der Geräte-Gesundheit. */
const BATTERY_SOON = 25;

/** Trifft der Filter auf dieses Gerät zu? (rein, testbar) */
export function passtFilter(
  entity: Entity,
  filter: GeraeteFilter,
  hidden: string[]
): boolean {
  switch (filter) {
    case 'offline':
      return !entity.available;
    case 'batterie':
      // Telefone nicht: Der Filter beantwortet «wo muss ich eine
      // Batterie wechseln?», und ein Telefon wird geladen. Sonst steht
      // es mit 14 Prozent zuoberst und verdeckt den Türkontakt, der
      // wirklich dran wäre.
      if (istPerson(entity)) return false;
      return (
        entity.state.low_battery === true ||
        (typeof entity.state.battery === 'number' &&
          entity.state.battery <= BATTERY_SOON)
      );
    case 'ohne-raum':
      return !entity.room;
    case 'ausgeblendet':
      return hidden.includes(entity.id);
    default:
      return true;
  }
}

/**
 * Die Liste sortieren (rein, testbar).
 *
 * `kindLabel` kommt herein statt importiert zu werden, damit die Funktion
 * ohne React prüfbar bleibt. «selbst» heisst: die Reihenfolge der
 * Aufruferin gilt – gezogen oder alphabetisch.
 */
export function sortiereGeraete(
  entities: Entity[],
  sortierung: GeraeteSortierung,
  kindLabel: (entity: Entity) => string
): Entity[] {
  if (sortierung === 'selbst') return entities;
  const list = [...entities];
  if (sortierung === 'raum') {
    return list.sort(
      (a, b) =>
        (a.room ?? '￿').localeCompare(b.room ?? '￿') ||
        a.name.localeCompare(b.name)
    );
  }
  if (sortierung === 'art') {
    return list.sort(
      (a, b) => kindLabel(a).localeCompare(kindLabel(b)) || a.name.localeCompare(b.name)
    );
  }
  // «gesehen»: Das am längsten stumme Gerät zuerst – die Liste, die man
  // vor den Ferien durchgeht. Wer nie gesehen wurde, steht ganz oben.
  return list.sort(
    (a, b) => (a.last_seen ?? 0) - (b.last_seen ?? 0) || a.name.localeCompare(b.name)
  );
}

/** Ein Abschnitt der Geräteliste: Überschrift und die Geräte darunter. */
export interface GeraeteAbschnitt {
  key: string;
  /** Leer heisst: keine Überschrift (eine flache Liste). */
  titel: string;
  geraete: Entity[];
}

/**
 * Die Geräteliste in Abschnitten (rein, testbar) - Punkt 759.
 *
 * Die Geräteseite war ein Kachelraster wie ein Raum, nur mit allem
 * darin: hundert Kacheln, jede mit ihren Bedienelementen. Bedient wird
 * aber in den Räumen; hierher kommt man, um ein Gerät zu **finden**.
 * Dafür ist eine Liste mit Überschriften das bessere Mittel - nach Raum
 * oder nach Art, je nach Sortierung; «lange nicht gesehen» bleibt eine
 * Liste am Stück, denn dort ist die Reihenfolge die Auskunft.
 *
 * Erwartet die Geräte schon sortiert (`sortiereGeraete`) und fasst nur
 * zusammen, was nebeneinandersteht.
 */
export function geraeteAbschnitte(
  entities: Entity[],
  sortierung: GeraeteSortierung,
  kindLabel: (entity: Entity) => string
): GeraeteAbschnitt[] {
  if (sortierung === 'gesehen') {
    return entities.length ? [{ key: 'alle', titel: '', geraete: entities }] : [];
  }
  const titelVon = (entity: Entity) =>
    sortierung === 'art' ? kindLabel(entity) : (entity.room ?? 'Ohne Raum');
  const abschnitte: GeraeteAbschnitt[] = [];
  for (const entity of entities) {
    const titel = titelVon(entity);
    const letzter = abschnitte[abschnitte.length - 1];
    if (letzter && letzter.titel === titel) letzter.geraete.push(entity);
    else abschnitte.push({ key: `${sortierung}:${titel}`, titel, geraete: [entity] });
  }
  return abschnitte;
}

/**
 * Der Zustand eines Geräts in einem Wort, für die Zeile (rein, testbar).
 *
 * Bewusst knapp: Die Zeile soll sagen, ob das Gerät lebt und was es
 * gerade tut - alles Weitere steht auf seinem Blatt.
 */
export function zustandKurz(entity: Entity): string {
  if (!entity.available) return 'Nicht erreichbar';
  const state = entity.state ?? {};
  const wert = state.state;
  switch (entity.kind) {
    case 'light':
      if (wert !== 'on') return 'Aus';
      return typeof state.brightness === 'number' ? `${Math.round(state.brightness)} %` : 'An';
    case 'switch':
      return wert === 'on' ? 'An' : 'Aus';
    case 'sensor': {
      const zahl = state.value ?? wert;
      if (zahl === undefined || zahl === null || zahl === '') return '';
      return state.unit ? `${zahl} ${state.unit}` : String(zahl);
    }
    case 'binary_sensor':
      return wert === 'on' ? 'Meldet' : 'Ruhig';
    case 'cover':
      if (typeof state.position === 'number') {
        return state.position <= 0 ? 'Zu' : state.position >= 100 ? 'Offen' : `${Math.round(state.position)} %`;
      }
      return wert === 'open' ? 'Offen' : wert === 'closed' ? 'Zu' : '';
    case 'lock':
      return wert === 'locked' ? 'Zu' : wert === 'unlocked' ? 'Offen' : '';
    case 'media_player':
      return wert === 'playing' ? 'Spielt' : wert === 'paused' ? 'Pause' : 'Aus';
    default:
      return '';
  }
}
