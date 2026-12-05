/**
 * Was noch eingerichtet werden will.
 *
 * Der Hub findet Geräte von selbst – Cast-Boxen im Netz, alles, was über
 * Zigbee2MQTT oder Matter dazukommt. Danach stehen sie als Kacheln da:
 * mit dem Namen, den der Hersteller vergeben hat, und ohne Raum. Wer
 * sie einrichten wollte, musste jede Kachel einzeln suchen, in den
 * Anpassen-Modus wechseln und dort zweimal tippen.
 *
 * Reines Rechnen: hinein die Geräte, heraus die Liste dessen, was noch
 * fehlt – und in welcher Reihenfolge man es abarbeitet.
 */
import type { Entity } from '../api/types';

export interface Offen {
  entity: Entity;
  /** Warum es hier steht – das steht auch in der Zeile. */
  grund: 'raum' | 'name';
}

/** Sieht der Name nach Verpackung aus? (rein, testbar)
 *
 *  «Aqara Door and Window Sensor P2» sagt nicht, welches Fenster. Zwei
 *  Anhaltspunkte: Er ist lang, und er enthält keinen der Räume des
 *  Hauses. Beides zusammen ist ein guter Verdacht – und mehr soll es
 *  nicht sein: Vorgeschlagen wird, nicht umbenannt. */
export function nachVerpackung(name: string, raeume: string[]): boolean {
  const text = String(name ?? '').trim();
  if (text.length < 22) return false;
  const klein = text.toLowerCase();
  return !raeume.some((raum) => raum && klein.includes(raum.toLowerCase()));
}

/** Gerätearten, die keinen Raum brauchen. */
const OHNE_RAUM = new Set(['weather', 'alarm', 'calendar', 'scene', 'hue_scene']);

/**
 * Was noch einzurichten ist (rein, testbar).
 *
 * Zuerst die ohne Raum: Eine Kachel ohne Zimmer taucht in keiner
 * Raumansicht auf, und genau dort sucht man sie. Der Name ist die
 * kleinere Not – man findet das Gerät auch mit dem Namen aus der
 * Verpackung, es liest sich nur schlecht.
 */
export function offeneGeraete(entities: Entity[], raeume: string[]): Offen[] {
  const ohneRaum: Offen[] = [];
  const mitVerpackung: Offen[] = [];
  for (const entity of entities) {
    if (OHNE_RAUM.has(entity.kind)) continue;
    if (!entity.room) {
      ohneRaum.push({ entity, grund: 'raum' });
      continue;
    }
    if (nachVerpackung(entity.name, raeume)) {
      mitVerpackung.push({ entity, grund: 'name' });
    }
  }
  const nachName = (a: Offen, b: Offen) =>
    a.entity.name.localeCompare(b.entity.name, 'de-CH');
  return [...ohneRaum.sort(nachName), ...mitVerpackung.sort(nachName)];
}

/** Der Satz, der sagt, was noch aussteht (rein, testbar). */
export function offenSatz(offen: Offen[]): string {
  const ohneRaum = offen.filter((eintrag) => eintrag.grund === 'raum').length;
  const namen = offen.length - ohneRaum;
  const teile: string[] = [];
  if (ohneRaum > 0) {
    teile.push(`${ohneRaum} ohne Raum`);
  }
  if (namen > 0) {
    teile.push(`${namen} mit dem Namen aus der Verpackung`);
  }
  return teile.join(', ');
}

/**
 * Ein Vorschlag für den Namen (rein, testbar).
 *
 * Aus Raum und Geräteart – «Küche Licht» statt «TRADFRI bulb E27 CWS
 * 806lm». Vorgeschlagen, nicht gesetzt: Wer sein Licht «Esstisch»
 * nennen will, tippt das, und der Vorschlag steht ihm nicht im Weg.
 */
const ART_WORT: Record<string, string> = {
  light: 'Licht',
  switch: 'Steckdose',
  cover: 'Store',
  lock: 'Schloss',
  media_player: 'Box',
  camera: 'Kamera',
  binary_sensor: 'Melder',
  sensor: 'Fühler',
  climate: 'Heizung',
  vacuum: 'Sauger',
  button: 'Taster',
};

export function namensVorschlag(raum: string | null | undefined, kind: string): string {
  const wort = ART_WORT[kind] ?? '';
  const zimmer = String(raum ?? '').trim();
  if (!zimmer) return wort;
  return wort ? `${zimmer} ${wort}` : zimmer;
}

/**
 * Der Name für ein Zimmer, das jemand eintippt (rein, testbar).
 *
 * Die Raumauswahl bot nur Zimmer an, in denen schon ein Gerät steht -
 * die Liste entsteht aus den Geräten. Das erste Gerät in einem neuen
 * Zimmer liess sich damit gar nicht einräumen: Gefragt war «wie kann ich
 * die Sync Box nun im Büro anzeigen?», und «Büro» stand nicht zur Wahl.
 *
 * Gibt es das Zimmer schon, gilt dessen Schreibweise: «büro» neben
 * «Büro» wären zwei Raumkacheln für dasselbe Zimmer.
 */
export function neuerRaumName(text: string, raeume: string[]): string {
  const sauber = text.replace(/\s+/g, ' ').trim();
  if (!sauber) return '';
  const klein = sauber.toLocaleLowerCase('de-CH');
  return raeume.find((raum) => raum.toLocaleLowerCase('de-CH') === klein) ?? sauber;
}

/** Eine Zeile im Blatt «Geräte in den Raum holen». */
export interface Holbar {
  entity: Entity;
  /** Wo das Gerät heute steht - `null` heisst: noch nirgends. */
  von: string | null;
}

/**
 * Was sich in ein Zimmer holen lässt (rein, testbar) - Punkt 756.
 *
 * Der fehlende Weg: Im offenen Zimmer sah man nur, was schon darin war.
 * Ein Gerät hereinholen hiess, das Zimmer zu verlassen, das Gerät unter
 * hundert anderen zu suchen und dort fünfmal zu tippen. Hier steht die
 * Liste vom Zimmer aus gesehen.
 *
 * Zuerst, was noch keinen Raum hat - das ist fast immer das Gesuchte.
 * Dahinter alles andere, mit dem Zimmer, aus dem es käme: Wer dort
 * tippt, **zügelt** das Gerät, und das soll man vorher lesen. Was schon
 * im Zimmer ist, fehlt.
 */
export function holbareGeraete(entities: Entity[], raum: string, suche = ''): Holbar[] {
  const begriff = suche.trim().toLowerCase();
  const ohne: Holbar[] = [];
  const andere: Holbar[] = [];
  for (const entity of entities) {
    if (OHNE_RAUM.has(entity.kind)) continue;
    const raeume =
      Array.isArray(entity.rooms) && entity.rooms.length > 0
        ? entity.rooms
        : entity.room
          ? [entity.room]
          : [];
    if (raeume.includes(raum)) continue;
    const von = raeume[0] ?? null;
    if (
      begriff &&
      !entity.name.toLowerCase().includes(begriff) &&
      !(von ?? '').toLowerCase().includes(begriff)
    ) {
      continue;
    }
    (von ? andere : ohne).push({ entity, von });
  }
  const nachName = (a: Holbar, b: Holbar) => a.entity.name.localeCompare(b.entity.name, 'de-CH');
  const nachRaum = (a: Holbar, b: Holbar) =>
    (a.von ?? '').localeCompare(b.von ?? '', 'de-CH') || nachName(a, b);
  return [...ohne.sort(nachName), ...andere.sort(nachRaum)];
}
