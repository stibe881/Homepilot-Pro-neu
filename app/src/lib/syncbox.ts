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
