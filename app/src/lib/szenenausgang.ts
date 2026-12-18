/**
 * Szenen mit Ausgang (Punkt 791): bis zum zweiten Druck aktiv, dann alles
 * aus - und danach zum Beispiel das Deckenlicht an.
 *
 * Hier steht, was die App dazu entscheidet, ohne etwas zu zeichnen: wie
 * der Entwurf die zwei neuen Felder trägt, was beim Speichern zum Hub
 * geht, wie die Wahl im Editor heisst und wann ein einziges Nachsehen
 * sich lohnt. Was wirklich aus ist und was an, weiss allein der Hub.
 */
import { Scene } from '../api/types';
import { SceneActionDraft, entwurfZuAktionen, sceneActionsToDraft, SzenenAktion } from './szenen';

export type AusgangsWahl = 'restore' | 'off';

/** Die beiden Wahlen unter «Beim zweiten Druck» - Reihenfolge wie im Editor. */
export const AUSGANG_WAHLEN: { key: AusgangsWahl; label: string }[] = [
  { key: 'restore', label: 'Zurück wie vorher' },
  { key: 'off', label: 'Alles ausschalten' },
];

/** Der eine Satz unter der Wahl (rein, testbar). */
export function ausgangErklaerung(wahl: AusgangsWahl | undefined): string {
  return wahl === 'off'
    ? 'Der zweite Druck schaltet alles aus, was die Szene eingeschaltet hat - Beamer und Konsole gehen in den Standby. Danach läuft, was unter «Danach» steht.'
    : 'Der zweite Druck stellt her, wie es vorher war - aber nur bei Geräten, die die Szene wirklich verändert hat. Ein Fernseher, der schon aus war, bleibt aus.';
}

/** Den Ausgang aus einer gespeicherten Szene lesen (rein, testbar). Unbekanntes heisst «restore». */
export function ausgangVon(scene: Pick<Scene, 'exit_mode'> | null | undefined): AusgangsWahl {
  return scene?.exit_mode === 'off' ? 'off' : 'restore';
}

/** Die zwei Felder des Entwurfs aus einer gespeicherten Szene (rein, testbar). */
export function ausgangEntwurf(scene: Pick<Scene, 'exit_mode' | 'exit_actions'>): {
  exitMode: AusgangsWahl;
  exitActions: SceneActionDraft[];
} {
  return {
    exitMode: ausgangVon(scene),
    exitActions: sceneActionsToDraft(scene.exit_actions ?? []),
  };
}

/**
 * Die zwei Felder fürs Speichern (rein, testbar).
 *
 * Immer beide, auch bei «restore» und leer: Ein Hub, der die Felder
 * kennt, soll einen früheren Ausgang überschreiben können. «Löst nur
 * aus» schickt sie leer - dort gibt es keinen zweiten Druck, und der Hub
 * verwirft sie ohnehin.
 */
export function ausgangFelder(entwurf: {
  toggles?: boolean;
  exitMode?: AusgangsWahl;
  exitActions?: SceneActionDraft[];
}): { exit_mode: AusgangsWahl; exit_actions: SzenenAktion[] } {
  if (entwurf.toggles === false) return { exit_mode: 'restore', exit_actions: [] };
  return {
    exit_mode: entwurf.exitMode === 'off' ? 'off' : 'restore',
    exit_actions: entwurfZuAktionen(entwurf.exitActions ?? []),
  };
}

/** Die längste Zeit, die ein Nachsehen warten darf (Sekunden). */
const NACHSEHEN_MAX = 600;

/**
 * In wie vielen Millisekunden die Szenen noch einmal beim Hub nachsehen
 * sollen - oder null (rein, testbar).
 *
 * Der Hub nennt je aktiver Szene mit Ausgang, wann sich sein Urteil von
 * allein ändern kann (`recheck_in`). Die App fragt ohnehin bei jeder
 * Meldung eines Geräts nach; was sie nicht merkt, ist die verstreichende
 * Leerdauer, wenn die Geräte schweigen. Ein einziges Nachsehen, kein
 * Takt im Leerlauf. Eine Sekunde Zugabe, damit die Frist wirklich um ist.
 */
export function naechstesNachsehen(scenes: Pick<Scene, 'active' | 'recheck_in'>[]): number | null {
  let kleinste: number | null = null;
  for (const scene of scenes) {
    const frist = scene.active ? scene.recheck_in : null;
    if (typeof frist !== 'number' || !Number.isFinite(frist)) continue;
    if (kleinste === null || frist < kleinste) kleinste = frist;
  }
  if (kleinste === null) return null;
  return Math.round((Math.min(Math.max(kleinste, 0), NACHSEHEN_MAX) + 1) * 1000);
}
