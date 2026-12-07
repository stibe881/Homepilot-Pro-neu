/**
 * Google Home verknüpfen (Punkt 767): was der Abschnitt unter
 * Einstellungen → Verbindungen sagt.
 *
 * Die Logik ist klein, aber sie entscheidet, ob jemand mit dem Abschnitt
 * etwas anfangen kann: Solange im Hub die drei Geheimnisse fehlen, hilft
 * kein Knopf - dann muss dastehen, was fehlt.
 */

export interface GoogleHomeStand {
  eingerichtet: boolean;
  projekt: string;
  verknuepfungen: { benutzer: string; seit: number | null }[];
}

/** Der Code in zwei Vierergruppen - so tippt man ihn fehlerfrei ab (rein, testbar). */
export function codeGruppiert(code: string): string {
  const ziffern = code.replace(/\D/g, '');
  return ziffern.length > 4 ? `${ziffern.slice(0, 4)} ${ziffern.slice(4)}` : ziffern;
}

/** Wie lange der Code noch gilt, als Wort (rein, testbar). */
export function restzeit(bis: number, jetzt: number): string | null {
  const sekunden = Math.round((bis - jetzt) / 1000);
  if (sekunden <= 0) return null;
  if (sekunden < 60) return 'noch unter einer Minute gültig';
  const minuten = Math.ceil(sekunden / 60);
  return `noch ${minuten} Minuten gültig`;
}

/** Die Zeile unter dem Titel: Wer ist verknüpft? (rein, testbar) */
export function verknuepfungsZeile(stand: GoogleHomeStand): string {
  if (!stand.eingerichtet) return 'Im Hub noch nicht eingerichtet';
  if (stand.verknuepfungen.length === 0) return 'Noch nicht mit Google Home verknüpft';
  const namen = stand.verknuepfungen.map((eintrag) => eintrag.benutzer).join(', ');
  return `Verknüpft als ${namen}`;
}
