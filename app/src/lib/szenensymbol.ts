/**
 * Welches Zeichen eine Szene trägt - und aus welchem Satz es kommt.
 *
 * Die Szenensymbole sind Namen aus den Ionicons. Für «Switch zocken»
 * (Punkt 769) reicht das nicht: Die Ionicons kennen ein
 * PlayStation-Zeichen, aber keines von Nintendo. Die
 * MaterialCommunityIcons haben es, und sie liegen der App ohnehin bei
 * (lib/tvlogo.ts). Ein Symbol, das mit «mdi:» beginnt, kommt von dort;
 * alles andere bleibt, was es war.
 */

export const MDI_VORSATZ = 'mdi:';

export interface Szenensymbol {
  satz: 'ion' | 'mdi';
  name: string;
}

/** Symbolname → Satz und Glyphe (rein, testbar). */
export function szenensymbolLesen(icon: string | null | undefined, ersatz = 'sparkles-outline'): Szenensymbol {
  const roh = (icon ?? '').trim();
  if (roh.startsWith(MDI_VORSATZ) && roh.length > MDI_VORSATZ.length) {
    return { satz: 'mdi', name: roh.slice(MDI_VORSATZ.length) };
  }
  return { satz: 'ion', name: roh || ersatz };
}

/**
 * Das Ionicons-Zeichen für eine Szene, die kein eigenes trägt - nach dem Namen
 * (rein, testbar).
 *
 * Für die Schnellaktionen der Startseite, die kein «mdi:»-Zeichen malen
 * können (dort steht nur der Ionicons-Satz). «Spotify Büro» (Punkt 793) bekam
 * dort das allgemeine Funkeln, weil sein Name zu keinem Muster passte; die
 * Notenschlüssel stehen vor dem Kino, damit «Kino-Musik» ein Ton bleibt, und
 * hinter dem Controller («Switch zocken» bleibt der Controller).
 */
export function symbolNachName(name: string): string {
  if (/zocken|spiel|switch|playstation/i.test(name)) return 'game-controller-outline';
  if (/spotify|musik/i.test(name)) return 'musical-notes-outline';
  if (/kino|film|tv/i.test(name)) return 'film-outline';
  if (/schlaf|nacht|bett/i.test(name)) return 'moon-outline';
  if (/morgen|aufstehen/i.test(name)) return 'sunny-outline';
  if (/essen|dinner/i.test(name)) return 'restaurant-outline';
  return 'sparkles-outline';
}
