/**
 * Die Hue Sync Box in der App (Punkt 751 der Werkbank) - was zur Wahl
 * steht und wie man es nennt. Reine Daten und Funktionen, kein React.
 *
 * Der Anlass: Eine zweite Box kam ins Büro, und die Frage war nicht nur
 * «wie füge ich sie hinzu», sondern auch «ich möchte sie starten und die
 * HDMI-Kanäle wechseln». Bis dahin konnte die Kachel genau eines: das
 * Lichtspiel an und aus.
 *
 * Der Hub nennt Modi und Stärken beim englischen Namen der Box (`video`,
 * `intense`) - so nimmt er sie auch entgegen. Hier steht, was der Mensch
 * liest.
 */
import type { Entity } from '../api/types';

export interface SyncEingang {
  key: string;
  name: string;
  /** Steckt dort ein Gerät? */
  verbunden: boolean;
  /** Der Eingang, der gerade durchgeleitet wird. */
  aktiv: boolean;
}

export const SYNC_MODI: { key: string; label: string; icon: string }[] = [
  { key: 'video', label: 'Video', icon: 'film-outline' },
  { key: 'music', label: 'Musik', icon: 'musical-notes-outline' },
  { key: 'game', label: 'Spiel', icon: 'game-controller-outline' },
];

export const SYNC_STAERKEN: { key: string; label: string }[] = [
  { key: 'subtle', label: 'Dezent' },
  { key: 'moderate', label: 'Mittel' },
  { key: 'high', label: 'Stark' },
  { key: 'intense', label: 'Extrem' },
];

/** Ist diese Kachel eine Sync Box, die mehr kann als an und aus? (rein, testbar) */
export function istSyncBox(entity: Pick<Entity, 'commands'>): boolean {
  return entity.commands.includes('select_input');
}

/** Die vier Eingänge der Box, wie der Hub sie meldet (rein, testbar). */
export function syncEingaenge(entity: Pick<Entity, 'state'>): SyncEingang[] {
  const roh = entity.state.inputs;
  if (!Array.isArray(roh)) return [];
  const aktiv = String(entity.state.input_key ?? '');
  return roh
    .filter((e): e is { key: string; name?: string; connected?: boolean } => !!e && typeof e.key === 'string')
    .map((e) => ({
      key: e.key,
      name: String(e.name || `HDMI ${e.key.slice(-1)}`),
      verbunden: Boolean(e.connected),
      aktiv: e.key === aktiv,
    }));
}

/** Der Modus, in dem die Box synchronisiert - oder zuletzt tat (rein, testbar). */
export function syncModus(entity: Pick<Entity, 'state'>): string | null {
  const modus = entity.state.sync_mode ?? entity.state.mode;
  return typeof modus === 'string' && SYNC_MODI.some((m) => m.key === modus) ? modus : null;
}

/**
 * Die Zeile unter dem Namen (rein, testbar): was läuft und von wo.
 *
 * «Aus» heisst bei der Box Durchleitung - der Fernseher zeigt sein Bild
 * weiter, nur das Lichtspiel steht. Darum steht der Eingang auch dann da.
 */
export function syncZeile(entity: Pick<Entity, 'state' | 'available'>): string {
  if (!entity.available) return 'Nicht erreichbar';
  const an = entity.state.state === 'on';
  const modus = SYNC_MODI.find((m) => m.key === syncModus(entity))?.label;
  const eingang = typeof entity.state.input === 'string' && entity.state.input ? entity.state.input : null;
  const vorn = an ? (modus ?? 'An') : 'Aus';
  return eingang ? `${vorn} · ${eingang}` : vorn;
}

/** Die Helligkeit als Anteil 0…1 für den Schieber (rein, testbar). */
export function syncHelligkeit(entity: Pick<Entity, 'state'>): number {
  const wert = Number(entity.state.brightness);
  return Number.isFinite(wert) ? Math.max(0, Math.min(1, wert / 100)) : 0.5;
}

/**
 * Die Zeile unter dem Namen auf der Kachel (rein, testbar) - Punkt 754.
 *
 * Vorher stand gross «Aus» und klein darunter «Playstation»: Das las
 * sich, als sei die PlayStation aus. Aus ist aber das Lichtspiel, und
 * der Eingang ist bloss, woher das Bild kommt. Darum steht das Wort
 * «Lichtspiel» dabei, sobald es aus ist; läuft es, sagt der Modus
 * («Video», «Spiel») schon, was gemeint ist.
 */
export function syncKachelZeile(entity: Pick<Entity, 'state'>): string {
  const an = entity.state.state === 'on';
  const modus = SYNC_MODI.find((m) => m.key === syncModus(entity))?.label;
  const eingang = typeof entity.state.input === 'string' && entity.state.input ? entity.state.input : null;
  // Ist die Hue Bridge belegt, würde «Ein» abgelehnt - das steht da,
  // bevor jemand drückt (siehe `syncBelegt`).
  const aus = entity.state.bridge === 'busy' ? 'Bridge belegt' : 'Lichtspiel aus';
  const vorn = an ? (modus ?? 'Lichtspiel läuft') : aus;
  return eingang ? `${vorn} · ${eingang}` : vorn;
}

/**
 * Die vier Eingänge für die Auswahl in Abläufen und Szenen (rein, testbar).
 *
 * Immer alle vier, auch wenn die Box gerade nichts meldet: Einen Ablauf
 * baut man auch, während sie vom Strom ist, und eine leere Auswahl wäre
 * dann ein Chip ohne Antwort. Die Namen kommen von der Box, sobald sie
 * da ist; sonst steht «HDMI 1» bis «HDMI 4».
 */
export function syncEingangWahl(entity: Pick<Entity, 'state'>): { key: string; label: string }[] {
  const gemeldet = new Map(syncEingaenge(entity).map((e) => [e.key, e.name]));
  return [1, 2, 3, 4].map((nr) => ({
    key: `input${nr}`,
    label: gemeldet.get(`input${nr}`) ?? `HDMI ${nr}`,
  }));
}

/** Was der Editor zu einer Sync-Box-Aktion festhält. */
export interface SyncWahl {
  /** Der Eingang (`input1` … `input4`); leer heisst «wie er ist». */
  syncInput?: string;
  /** Der Modus (`video`, `music`, `game`); leer heisst «wie er ist». */
  syncMode?: string;
}

/**
 * Die Zusatzdaten einer Sync-Box-Aktion für den Hub (rein, testbar).
 *
 * «Ein» nimmt Eingang und Modus mit, wenn welche gewählt sind - eine
 * Szene hat je Gerät genau eine Aktion, und «Kino» will alle drei. Ohne
 * Wahl kommt `undefined` zurück: Dann bleibt es beim blossen Befehl, und
 * eine gewöhnliche Lampe mit «ein» läuft hier unberührt durch.
 *
 * «Eingang» und «Modus» allein brauchen einen Wert; wer den Chip wählt
 * und nicht weiterwählt, bekommt den ersten - den, der im Editor auch
 * leuchtet.
 */
export function syncDaten(command: string, wahl: SyncWahl): Record<string, string> | undefined {
  if (command === 'select_input') return { input: wahl.syncInput || 'input1' };
  if (command === 'set_mode') return { mode: wahl.syncMode || 'video' };
  if (command !== 'turn_on') return undefined;
  const daten: Record<string, string> = {};
  if (wahl.syncInput) daten.input = wahl.syncInput;
  if (wahl.syncMode) daten.mode = wahl.syncMode;
  return Object.keys(daten).length ? daten : undefined;
}

/**
 * Eingang und Modus hinter dem Befehl, für den Satz eines Ablaufs (rein,
 * testbar): «Sync Box Büro ein (Apple TV, Video)».
 */
export function syncZusatz(data: Record<string, unknown>, entity?: Pick<Entity, 'state'> | null): string {
  const teile: string[] = [];
  if (typeof data.input === 'string' && data.input) {
    const wahl = entity ? syncEingangWahl(entity) : [];
    teile.push(wahl.find((e) => e.key === data.input)?.label ?? `HDMI ${data.input.slice(-1)}`);
  }
  if (typeof data.mode === 'string' && data.mode) {
    teile.push(SYNC_MODI.find((m) => m.key === data.mode)?.label ?? data.mode);
  }
  return teile.length ? ` (${teile.join(', ')})` : '';
}

/** Eine gekoppelte Box, wie der Hub sie für die Verbindungen-Seite meldet. */
export interface SyncBoxEintrag {
  host: string;
  erreichbar: boolean;
  quelle: 'config' | 'app';
  /** Wie die Box zur Hue Bridge steht - das Wort der Box. */
  bridge?: string | null;
  /** Der Entertainment-Bereich, in dem sie spielt. */
  bereich?: string | null;
  /** Woran es liegen dürfte, wenn sie nicht will (vom Hub). */
  hinweis?: string;
}

const BRIDGE_WORT: Record<string, string> = {
  connected: 'Bridge verbunden',
  streaming: 'Lichtspiel läuft',
  busy: 'Bridge belegt',
};

/**
 * Die Zeile unter dem Namen einer gekoppelten Box (rein, testbar).
 *
 * Der Anlass: Die Box im Büro wies einen Befehl mit «400 Bad Request»
 * ab. Ob sie überhaupt an der Hue Bridge hängt und in welchem
 * Entertainment-Bereich sie spielt, stand in der App nirgends - beides
 * richtet man in der Hue-Sync-App ein, und ohne beides läuft kein
 * Lichtspiel an.
 */
export function syncBoxZeile(box: SyncBoxEintrag): string {
  const teile = [box.host, box.erreichbar ? 'verbunden' : 'nicht erreichbar'];
  if (box.erreichbar && box.bridge) teile.push(BRIDGE_WORT[box.bridge] ?? `Bridge: ${box.bridge}`);
  if (box.erreichbar && box.bereich) teile.push(`Bereich «${box.bereich}»`);
  if (box.quelle === 'config') teile.push('aus der config.yaml');
  return teile.join(' · ');
}

/**
 * Was geschieht, wenn kein Bild mehr kommt - die PlayStation im Standby,
 * der Beamer aus. Gemeldet: «Dann schalten sich die Hue-Lichter nicht
 * aus.» Der Hub sieht an der Box, dass das Bild fehlt, und beendet das
 * Lichtspiel von selbst; ob auch die Lampen ausgehen, wählt man je Box -
 * im Wohnzimmer will das nicht jeder.
 */
export const SYNC_AUTO_AUS: { key: string; label: string }[] = [
  { key: 'nichts', label: 'Nichts tun' },
  { key: 'beenden', label: 'Lichtspiel beenden' },
  { key: 'licht', label: 'Beenden und Lampen aus' },
];

/** Kann diese Box von selbst Feierabend machen? Ein älterer Hub kann es nicht. (rein, testbar) */
export function kannAutoAus(entity: Pick<Entity, 'commands'>): boolean {
  return entity.commands.includes('set_auto_off');
}

/** Die Wahl für diese Box - die Vorgabe des Hubs ist «beenden» (rein, testbar). */
export function syncAutoAus(entity: Pick<Entity, 'state'>): string {
  const wahl = entity.state.auto_off;
  return typeof wahl === 'string' && SYNC_AUTO_AUS.some((eintrag) => eintrag.key === wahl) ? wahl : 'beenden';
}

/**
 * Die Hue Bridge ist belegt: was dasteht, und ob sich das hier lösen lässt (rein, testbar).
 *
 * Gemeldet: «Die Sync Box hat den Befehl abgelehnt (400: 16 Invalid
 * State). Die Hue Bridge ist belegt.» Eine Bridge führt nur ein
 * Lichtspiel aufs Mal. Die Box weiss das schon, bevor jemand drückt, und
 * der Hub weiss, welche seiner Boxen es ist (`busy_by`) - also steht es
 * im Blatt, samt dem Knopf, der es löst. Ist es keine seiner Boxen (die
 * Hue-App, ein Fernseher), gibt es nichts zu drücken.
 */
export function syncBelegt(
  entity: Pick<Entity, 'state' | 'available'> & Partial<Pick<Entity, 'commands'>>
): { text: string; uebernehmen: boolean } | null {
  if (!entity.available || entity.state.state === 'on' || entity.state.bridge !== 'busy') return null;
  const halter = Array.isArray(entity.state.busy_by)
    ? entity.state.busy_by.filter((name): name is string => typeof name === 'string' && name.length > 0)
    : [];
  if (halter.length === 0) {
    return {
      text:
        'Die Hue Bridge ist belegt, aber keine der Sync Boxen hier spielt gerade. Etwas anderes hält sie ' +
        'besetzt - am ehesten eine zweite Sync Box, die hier noch nicht gekoppelt ist (Einstellungen → ' +
        'Verbindungen → «Hue Sync Box»), sonst ein Entertainment-Bereich in der Hue-App, ein Fernseher ' +
        'oder Hue Sync am Computer.',
      uebernehmen: false,
    };
  }
  return {
    text: `Die Hue Bridge ist belegt: ${halter.map((name) => `«${name}»`).join(' und ')} spielt gerade. Eine Bridge führt nur ein Lichtspiel aufs Mal.`,
    uebernehmen: Boolean(entity.commands?.includes('take_over')),
  };
}
