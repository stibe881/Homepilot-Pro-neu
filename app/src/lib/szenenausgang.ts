/**
 * Szenen mit Ausgang (Punkt 791): bis zum zweiten Druck aktiv, dann alles
 * aus - und danach zum Beispiel das Deckenlicht an.
 *
 * Hier steht, was die App dazu entscheidet, ohne etwas zu zeichnen: wie
 * der Entwurf die zwei neuen Felder trägt, was beim Speichern zum Hub
 * geht, wie die Wahl im Editor heisst und wann ein einziges Nachsehen
 * sich lohnt. Was wirklich aus ist und was an, weiss allein der Hub.
 */
import type { HubClient } from '../api/client';
import { Entity, Scene } from '../api/types';
import {
  SceneActionDraft,
  entwurfZuAktionen,
  sceneActionsToDraft,
  snapshotAction,
  SzenenAktion,
} from './szenen';

export type AusgangsWahl = 'restore' | 'off';

/** Die beiden Wahlen unter «Beim zweiten Druck» - Reihenfolge wie im Editor. */
export const AUSGANG_WAHLEN: { key: AusgangsWahl; label: string }[] = [
  { key: 'restore', label: 'Zurück wie vorher' },
  { key: 'off', label: 'Alles ausschalten' },
];

/** Der eine Satz unter der Wahl (rein, testbar). */
export function ausgangErklaerung(wahl: AusgangsWahl | undefined): string {
  return wahl === 'off'
    ? 'Der zweite Druck schaltet alles aus, was die Szene eingeschaltet hat – Beamer und Konsole gehen in den Standby. Danach läuft, was unter «Danach» steht.'
    : 'Der zweite Druck stellt her, wie es vorher war – aber nur bei Geräten, die die Szene wirklich verändert hat. Ein Fernseher, der schon aus war, bleibt aus.';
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

/** Die Antwort des Hubs auf einen Druck (`/toggle`, `/revert`) - nur, was die Meldung braucht. */
export type DruckAntwort = { reverted?: boolean; ended?: boolean; busy?: boolean } | null | undefined;

/**
 * Die Meldung nach dem Tippen auf eine Szene - oder null (rein, testbar).
 *
 * «busy»: Der Hub war noch bei der Szene und hat diesen Druck übergangen.
 * Dann steht keine Meldung da, die etwas behauptet, das nicht geschehen ist.
 */
export function druckMeldung(name: string, antwort: DruckAntwort): string | null {
  if (antwort?.busy) return null;
  if (antwort?.ended) return `«${name}» beendet`;
  return antwort?.reverted ? `«${name}» zurückgenommen` : `«${name}» gestellt`;
}

/** Die Meldung nach «Doch nicht - Szene beenden» - oder null, wenn der Hub den Druck übergangen hat (rein, testbar). */
export function beendenMeldung(antwort: DruckAntwort): string | null {
  return antwort?.busy ? null : 'Szene beendet';
}

/**
 * Auf die Szene drücken: auslösen oder beenden, der Hub entscheidet - und die Meldung dazu (null: keine).
 *
 * Ohne `fallback`: Der soll hier gerade nicht greifen. Er machte aus einem
 * Fehlschlag ein stilles `null` - und die Meldung darunter sagte «gestellt»,
 * obwohl nichts geschaltet hat. Ein Fehler wirft also weiter, die Aufrufstelle
 * zeigt ihn. Hier und nicht im Bildschirm, damit der Weg vom Druck zur Meldung
 * (`busy` meldet nichts) ein Test hält und nicht nur die reine Funktion.
 */
export async function szeneDruecken(
  hub: Pick<HubClient, 'post'>,
  scene: Pick<Scene, 'id' | 'name'>
): Promise<string | null> {
  const antwort = await hub.post<DruckAntwort>(
    `/api/scenes/${encodeURIComponent(scene.id)}/toggle`,
    undefined,
    { still: true }
  );
  return druckMeldung(scene.name, antwort);
}

/** «Doch nicht»: die Szene beenden - der Hub führt den Ausgang. Die Meldung dazu, oder null bei `busy`. */
export async function szeneBeenden(hub: Pick<HubClient, 'post'>, id: string): Promise<string | null> {
  const antwort = await hub.post<DruckAntwort>(
    `/api/scenes/${encodeURIComponent(id)}/revert`,
    undefined,
    { still: true }
  );
  return beendenMeldung(antwort);
}

/** Befehle, mit denen eine Szene ein Gerät einschaltet - dieselbe Liste wie `EIN_BEFEHLE` im Hub. */
const EIN_BEFEHLE = new Set([
  'turn_on',
  'set_color',
  'set_color_temp',
  'launch_app',
  'play',
  'play_playlist',
  'play_url',
  'key_sequence',
  'activate',
]);

/**
 * Die Zahl hinter einer Helligkeit - oder null, wenn sie sich nicht lesen lässt (rein, testbar).
 *
 * Wie `float(...)` im Hub (`szenenausgang._zahl`), nicht wie `Number(...)`:
 * `Number(null)`, `Number('')` und `Number([])` ergeben 0 - eine fehlende
 * Helligkeit hiesse dann «aus», während der Hub sie als «ein» zählt, und
 * der Editor warnte vor einer Szene, die der Hub für aktiv hält.
 */
export function helligkeitZahl(roh: unknown): number | null {
  if (typeof roh === 'number') return Number.isFinite(roh) ? roh : null;
  if (typeof roh === 'boolean') return Number(roh);
  if (typeof roh === 'string' && /^\s*[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?\s*$/.test(roh)) {
    return Number(roh);
  }
  return null;
}

/**
 * Schaltet die Szene überhaupt etwas ein? (rein, testbar)
 *
 * Dieselbe Rechnung wie im Hub (`szenenausgang._wirkung`): «Alles
 * ausschalten» merkt sich, **was die Szene eingeschaltet hat**. Schaltet
 * sie nichts ein (nur `turn_off`, Helligkeit null), gibt es nichts zu
 * prüfen - der Hub hält sie dann bis zum nächsten Druck für aktiv, und der
 * Editor sagt es, statt dass es jemand am leuchtenden Knopf bemerkt.
 */
export function schaltetEtwasEin(aktionen: SzenenAktion[]): boolean {
  return aktionen.some((aktion) => {
    if (EIN_BEFEHLE.has(aktion.command)) return true;
    if (aktion.command !== 'set_brightness') return false;
    const hell = helligkeitZahl(aktion.data?.brightness);
    // Wie im Hub: eine unleserliche Zahl gilt als «ein».
    return !(hell !== null && hell <= 0);
  });
}

/** Der Satz unter «Alles ausschalten», wenn die Szene nichts einschaltet - sonst null (rein, testbar). */
export function nichtsEinHinweis(wahl: AusgangsWahl | undefined, aktionen: SzenenAktion[]): string | null {
  if (wahl !== 'off' || aktionen.length === 0 || schaltetEtwasEin(aktionen)) return null;
  return 'Diese Szene schaltet nichts ein. Sie leuchtet deshalb, bis du sie erneut drückst.';
}

/**
 * Die Aktion für ein Gerät, das neu unter «Danach» gewählt wird (rein, testbar).
 *
 * Eine Szene übernimmt den jetzigen Zustand als Vorgabe - das ist dort
 * richtig. Unter «Danach» steht aber, was am Ende geschehen soll, und das
 * ist meist «ein»: Das Deckenlicht, das gerade dunkel ist, stünde sonst auf
 * «aus», und wer nicht aufs Wort achtet, schaltet am Ende der Szene das
 * Licht aus statt an.
 */
export function danachAktion(entity: Entity): ReturnType<typeof snapshotAction> {
  const vorgabe = snapshotAction(entity);
  const einschaltbar = ['light', 'switch', 'media_player'].includes(entity.kind);
  if (
    einschaltbar &&
    (vorgabe.command === 'turn_off' || vorgabe.command === 'pause') &&
    entity.commands.includes('turn_on')
  ) {
    return { ...vorgabe, command: 'turn_on' };
  }
  return vorgabe;
}
