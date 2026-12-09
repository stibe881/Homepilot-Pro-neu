/**
 * Die Bereiche der App und wie sie heissen.
 *
 * Standen in components/Rail.tsx, wo sie die Leiste füllen - aber die
 * Namen werden längst anderswo gebraucht: im Auffangnetz («Kameras
 * lässt sich gerade nicht anzeigen»), beim Riegel, bei den Push-Zielen
 * und in der Seitenhilfe. Aus einem Bildschirmbaustein Wörter zu
 * importieren, zieht ausserdem die ganze Symbolschrift mit hinein; ein
 * Test über die reine Liste kam damit nicht mehr zum Laufen.
 *
 * Die Leiste reicht beides weiterhin durch, damit die bestehenden
 * Importe bleiben können, wo sie sind.
 */

export type Section =
  | 'start'
  | 'home'
  | 'light'
  | 'covers'
  | 'cameras'
  | 'family'
  // Das Haus als Modell zum Drehen und Schalten (Punkt 782) - eine fremde
  // Oberfläche, die der Hub ausliefert. In der Leiste nur, wo sie
  // senkrecht steht; sonst ein Punkt in den Einstellungen (lib/haus3d.ts).
  | 'haus3d'
  // Szenen für die Wand: Kaminfeuer, Schlossfenster, Aquarium (Punkt 749).
  | 'beamer'
  | 'settings'
  // Über „Einstellungen“ erreichbar, nicht in der Leiste:
  | 'devices'
  | 'automations'
  | 'system'
  | 'energy'
  | 'alarm'
  // Die Brandmeldeanlage (Punkt 543) - neben der Alarmanlage.
  | 'brand'
  | 'besuch'
  | 'speakers'
  | 'users'
  | 'personen'
  | 'activity'
  | 'diagnose'
  | 'widgets'
  | 'account'
  // «Konto & Verbindung» war beides zugleich: Wer sein Erscheinungsbild
  // ändern wollte, scrollte an Adresse und Token vorbei. Zwei Fragen,
  // zwei Punkte.
  | 'connection';

/**
 * Wie ein Bereich heisst, wenn man ihn benennen muss – in Meldungen und
 * im Auffangnetz («Kameras lässt sich gerade nicht anzeigen»). Die Leiste
 * zeigt nur sieben davon; die übrigen erreicht man über Einstellungen und
 * brauchen trotzdem einen Namen.
 */
/** Der Farbwinkel eines Bereichs (rein, testbar) - Punkt 525.
 *
 *  Die Leiste färbt den gewählten Punkt in der Farbe des Bereichs,
 *  im Zimmer in der des Raums (lib/raumkarte.ts: raumTon) - so weiss
 *  man beim Hinsehen, wo man ist, bevor man den Namen liest. Feste
 *  Winkel statt gerechneter: Die sieben Bereiche sollen sich klar
 *  unterscheiden, und Licht darf warm sein, Kameras kühl. */
const BEREICH_TON: Partial<Record<Section, number>> = {
  start: 210,
  home: 150,
  light: 42,
  covers: 265,
  cameras: 190,
  family: 330,
  // Gelbgrün: die grösste Lücke im Kreis, zwischen Licht und Räumen.
  haus3d: 95,
  beamer: 20,
  settings: 0,
};

export function bereichTon(section: Section): number | null {
  const ton = BEREICH_TON[section];
  return typeof ton === 'number' ? ton : null;
}

/** Die Tönung eines gewählten Leistenpunkts aus dem Winkel (rein, testbar).
 *  Durchscheinend, damit sie auf jedem Erscheinungsbild neben der
 *  Fläche der Leiste besteht - ein voller Ton schlüge das Symbol tot. */
export function bereichTint(ton: number | null): string | null {
  return ton === null ? null : `hsla(${ton}, 55%, 50%, 0.28)`;
}

/** Der Nachbar in einer geordneten Liste (rein, testbar) - null am Rand
 *  und null, wenn das Aktive gar nicht in der Liste steht.
 *
 *  Am Rand endet die Geste, statt umzulaufen - ein Wischen, das vom
 *  letzten Eintrag wieder auf den ersten springt, verwirrt mehr als es
 *  hilft. Verallgemeinert aus `nachbarBereich` (Punkt 583): Dieselbe
 *  Frage stellt sich im Zimmer, mit der Raumliste als Nachbarschaft. */
export function nachbar<T>(liste: readonly T[], aktiv: T, richtung: 1 | -1): T | null {
  const index = liste.indexOf(aktiv);
  if (index < 0) return null;
  return liste[index + richtung] ?? null;
}

/** Der Nachbar in der Leiste (rein, testbar) - null am Rand.
 *
 *  Punkt 522: Auf dem Telefon wischt man zwischen den Bereichen, statt
 *  nach unten zur Leiste zu greifen. Die Reihenfolge ist die der Leiste. */
export function nachbarBereich(
  sichtbar: Section[],
  aktiv: Section,
  richtung: 1 | -1
): Section | null {
  return nachbar(sichtbar, aktiv, richtung);
}

export const SECTION_LABEL: Record<Section, string> = {
  start: 'Start',
  home: 'Räume',
  light: 'Licht',
  covers: 'Storen',
  cameras: 'Kameras',
  family: 'Familie',
  haus3d: '3D-Haus',
  beamer: 'Beamer',
  settings: 'Einstellungen',
  devices: 'Geräte',
  automations: 'Abläufe',
  system: 'System',
  energy: 'Energie',
  alarm: 'Alarmanlage',
  brand: 'Brandmeldeanlage',
  besuch: 'Besuch',
  speakers: 'Boxen',
  users: 'Benutzer',
  personen: 'Familie und Freunde',
  activity: 'Zuletzt passiert',
  diagnose: 'Prüfwerkzeuge',
  widgets: 'Widgets',
  account: 'Konto',
  connection: 'Verbindungen',
};
