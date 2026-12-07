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
