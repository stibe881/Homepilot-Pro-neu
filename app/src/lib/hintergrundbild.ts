/**
 * Das Hintergrundbild der Startseite (Punkt 800) - die Rechnungen dazu
 * (rein, testbar).
 *
 * **Warum das Bild nie unverdeckt steht.** Die Schrift der Kacheln ist auf
 * den Farbverlauf der Palette ausgelegt (lib/kontrast.test.ts hält das
 * fest). Ein Foto hat helle und dunkle Stellen, und eine weisse Wolke
 * hinter einer weissen Kachelschrift wäre unlesbar. Deshalb liegt über
 * dem Bild derselbe Verlauf wie sonst im Hintergrund, nur halb
 * durchsichtig: Das Bild scheint hindurch, und der Grund hinter den
 * Kacheln bleibt nah genug an dem, wofür die Palette gerechnet ist.
 * ``schleierDeckkraft`` rechnet die Stärke je Design aus, und
 * ``hintergrundbild.test.ts`` hält für jede Palette fest, dass Schrift selbst
 * vor einem **ganz weissen** und einem **ganz schwarzen** Foto lesbar bleibt.
 *
 * **Warum nur die Startseite.** Dort liegen die Kacheln auf dem Grund; die
 * anderen Reiter tragen Listen und Formulare, deren Schrift ohne
 * Kacheldämpfung direkt auf dem Grund steht.
 */
import { composite, parseColor, textContrast } from './kontrast';

/** Die schwächste Deckkraft, die ein Design je bekommt: Ein Rest Bild soll bleiben. */
export const SCHLEIER_MIN = 0.5;
/** Die stärkste: Darüber wäre es ein Farbverlauf mit einem Hauch Foto. */
export const SCHLEIER_MAX = 0.95;

/** Was auf den Kacheln lesbar bleiben muss (WCAG AA für Fliesstext, 3 für Nebentext). */
const KONTRAST_TEXT = 4.5;
const KONTRAST_NEBEN = 3;

/** Die Farben eines Designs, soweit der Schleier sie braucht (`Colors` aus theme.tsx). */
export interface Schleierfarben {
  gradient: readonly string[];
  ink: string;
  inkSoft: string;
  surface: string;
}

/**
 * Wie deckend der Verlauf über dem Foto liegen muss (rein, testbar).
 *
 * Gesucht ist die **kleinste** Deckkraft, bei der Schrift auf den Kacheln
 * lesbar bleibt - vor einem ganz weissen und vor einem ganz schwarzen Foto,
 * über alle Stufen des Verlaufs. Weiss und Schwarz sind die Grenzen, jedes
 * echte Foto liegt dazwischen. Ein helles Design braucht dafür weniger
 * Schleier als ein dunkles (weisse Schrift auf einer weissen Wolke!), und
 * eine feste Zahl für alle liesse das Foto im hellen Design ohne Not
 * verschwinden. Gerechnet statt aufgezählt, damit ein neues Design keinen
 * Eintrag braucht, den man vergessen kann.
 */
export function schleierDeckkraft(farben: Schleierfarben): number {
  for (let d = SCHLEIER_MIN; d < SCHLEIER_MAX; d += 0.05) {
    const deckkraft = Math.round(d * 100) / 100;
    if (lesbar(farben, deckkraft)) return deckkraft;
  }
  return SCHLEIER_MAX;
}

function lesbar(farben: Schleierfarben, deckkraft: number): boolean {
  for (const foto of ['#FFFFFF', '#000000']) {
    for (const stopp of farben.gradient) {
      const grund = composite(parseColor(mitDeckkraft(stopp, deckkraft)), parseColor(foto));
      const deckend = `rgb(${Math.round(grund.r)}, ${Math.round(grund.g)}, ${Math.round(grund.b)})`;
      if (textContrast(farben.ink, farben.surface, deckend) < KONTRAST_TEXT) return false;
      if (textContrast(farben.inkSoft, farben.surface, deckend) < KONTRAST_NEBEN)
        return false;
    }
  }
  return true;
}

/** Länge der Bildkante, auf die die App vor dem Senden verkleinert (Punkte). */
export const BILDBREITE = 1600;

/** Der Reiter, hinter dem das Bild steht. */
export const BILD_BEREICH = 'start';

/** Eine Farbe mit eigener Deckkraft: «#RRGGBB» oder «rgba(…)» → «rgba(r, g, b, a)». */
export function mitDeckkraft(farbe: string, deckkraft: number): string {
  const { r, g, b } = parseColor(farbe);
  const a = Math.min(1, Math.max(0, deckkraft));
  return `rgba(${r}, ${g}, ${b}, ${Math.round(a * 1000) / 1000})`;
}

/** Der Verlauf der Palette, halb durchsichtig - Stopp für Stopp (rein, testbar). */
export function schleier(verlauf: readonly string[], deckkraft: number): string[] {
  return verlauf.map((stopp) => mitDeckkraft(stopp, deckkraft));
}

/** Was der Hub zum Stand sagt: der Zeitstempel, oder nichts. */
export function standAusAntwort(antwort: unknown): number | null {
  if (!antwort || typeof antwort !== 'object') return null;
  const stand = (antwort as { stand?: unknown }).stand;
  return typeof stand === 'number' && Number.isFinite(stand) && stand > 0 ? stand : null;
}

/**
 * Die Adresse des Bildes - oder nichts, wenn es keines gibt.
 *
 * Der Zeitstempel hängt mit dran: Der Hub lässt das Bild ein Jahr
 * zwischenspeichern, und ein neues Foto ist damit eine neue Adresse statt
 * eines alten Bildes im Speicher. Der Token steht in der Adresse, weil ein
 * Bild-Element keinen Kopf mitschickt (wie bei den Zimmerfotos).
 */
export function hintergrundUrl(
  settings: { url: string; token?: string },
  stand: number | null
): string | null {
  if (!stand) return null;
  const token = settings.token ? `token=${encodeURIComponent(settings.token)}&` : '';
  return `${settings.url}/api/hintergrund/image?${token}v=${stand}`;
}

/** Steht das Bild hinter diesem Bereich? Nur auf der Startseite, und nur mit Bild. */
export function zeigtHintergrund(bereich: string, stand: number | null): boolean {
  return bereich === BILD_BEREICH && !!stand;
}
