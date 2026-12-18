/**
 * Die Szenenzeile in der Ablaufliste – was daraufsteht und was ein
 * Tippen tut.
 *
 * Die Zeile war eine Sackgasse: Name, «19 Aktion(en)» und ein Stift.
 * Die Klammerform stand da, weil niemand die Mehrzahl bilden wollte,
 * und die Karte selbst tat nichts – wer eine Szene schalten wollte,
 * musste auf die Startseite zurück. Eine Liste von Szenen, auf der man
 * keine Szene starten kann, ist eine Liste zum Anschauen.
 *
 * Hier steht, was stattdessen dasteht: der Raum, die Anzahl in
 * richtigem Deutsch, und ob die Szene gerade steht.
 */
import { Scene } from '../api/types';

/** Das, was die Anzeige einer Szene braucht - auch ein Knopf, der nur Teile der Szene kennt. */
export type SzenenStand = Pick<Scene, 'name' | 'active' | 'toggles' | 'exit_mode'>;

/** Läuft die Szene gerade – und lässt sie sich zurücknehmen? (rein) */
export function laeuft(scene: SzenenStand): boolean {
  return !!scene?.active && scene?.toggles !== false;
}

/** «19 Aktionen», «1 Aktion» (rein, testbar). */
export function aktionenText(scene: Scene): string {
  const anzahl = scene?.actions?.length ?? scene?.entity_ids?.length ?? 0;
  return anzahl === 1 ? '1 Aktion' : `${anzahl} Aktionen`;
}

/**
 * Die kleine Zeile unter dem Namen (rein, testbar).
 *
 * Der Raum zuerst: Bei «Kino» und «Schlafen» nebeneinander ist er das,
 * was die beiden unterscheidet – die Anzahl der Aktionen sagt darüber
 * nichts.
 */
export function unterzeile(scene: Scene): string {
  const teile: string[] = [];
  const raum = String(scene?.room ?? '').trim();
  if (raum) teile.push(raum);
  teile.push(aktionenText(scene));
  return teile.join(' · ');
}

/** Beendet ein zweiter Druck die Szene, statt den Zustand von vorher herzustellen? (rein, testbar) */
export function beendetMitAus(scene: SzenenStand): boolean {
  return scene?.exit_mode === 'off';
}

/**
 * Was ein Tippen auf die Zeile tut (rein, testbar).
 *
 * Bei «Alles ausschalten» heisst der zweite Druck «beenden»: Es wird
 * nichts zurückgenommen, die Szene geht aus – das sagt auch ein
 * Vorlesegerät so.
 */
export function tippAktion(scene: SzenenStand): 'starten' | 'zuruecknehmen' | 'beenden' {
  if (!laeuft(scene)) return 'starten';
  return beendetMitAus(scene) ? 'beenden' : 'zuruecknehmen';
}

/** Die Beschriftung für Vorlesegeräte – ein Symbol allein sagt nichts. */
export function tippLabel(scene: SzenenStand): string {
  const name = String(scene?.name ?? 'Szene');
  const aktion = tippAktion(scene);
  if (aktion === 'beenden') return `${name} beenden`;
  return aktion === 'zuruecknehmen' ? `${name} zurücknehmen` : `${name} starten`;
}

/**
 * Die Beschriftung eines Szenenknopfs (rein, testbar): «Szene Kino»,
 * wenn sie nicht läuft; läuft sie, sagt der Knopf, was der nächste
 * Druck tut. `ort` ergänzt den Raum («… in Büro») für die Raumkarte.
 */
export function knopfLabel(scene: SzenenStand, ort?: string): string {
  const name = String(scene?.name ?? 'Szene');
  const zusatz = ort ? ` in ${ort}` : '';
  if (!laeuft(scene)) return `Szene ${name}${zusatz}`;
  return beendetMitAus(scene)
    ? `Szene ${name}${zusatz} beenden`
    : `Szene ${name}${zusatz} zurücknehmen`;
}

/** Das Wort hinter dem Namen, wenn die Szene aktiv ist: «läuft» oder «steht». (rein, testbar) */
export function aktivWort(scene: SzenenStand): string {
  return beendetMitAus(scene) ? 'läuft' : 'steht';
}
