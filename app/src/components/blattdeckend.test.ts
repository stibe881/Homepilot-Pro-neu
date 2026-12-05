/**
 * Ein Blatt deckt - es scheint nicht durch.
 *
 * Gemeldet mit einem Bild vom Rechner: Das Blatt der Hue Sync Box lag
 * über der Raumseite, und die Kamera im Büro war durch die Regler
 * hindurch zu sehen. Sein Grund war `colors.surface` - die Farbe der
 * Kacheln, mit Absicht durchscheinend, damit der Verlauf dahinter
 * mitspielt. Für ein Blatt über einer ganzen Seite ist das falsch;
 * dafür gibt es `colors.panel`. Dasselbe stand im Lichtblatt.
 *
 * Geprüft wird die Quelle: Ein Stil namens `blatt` oder `sheet` trägt
 * nicht `colors.surface` als Grund.
 */
import fs from 'fs';
import path from 'path';

const WURZEL = path.join(__dirname, '..');

function dateien(ordner: string): string[] {
  return fs.readdirSync(ordner, { withFileTypes: true }).flatMap((eintrag) => {
    const voll = path.join(ordner, eintrag.name);
    if (eintrag.isDirectory()) return dateien(voll);
    return /\.tsx?$/.test(eintrag.name) && !/\.test\./.test(eintrag.name) ? [voll] : [];
  });
}

/** Die Stile `blatt`/`sheet` einer Datei, die durchscheinend grundiert sind. */
export function durchscheinendeBlaetter(quelle: string): string[] {
  const treffer: string[] = [];
  const muster = /\b(blatt|sheet)\s*:\s*\{([^}]*)\}/g;
  for (let fund = muster.exec(quelle); fund; fund = muster.exec(quelle)) {
    if (/backgroundColor:\s*colors\.surface\s*,/.test(fund[2])) treffer.push(fund[1]);
  }
  return treffer;
}

describe('Blätter decken', () => {
  it('erkennt einen durchscheinenden Grund, und nur den', () => {
    expect(durchscheinendeBlaetter('blatt: { backgroundColor: colors.surface, padding: 2 }')).toEqual(['blatt']);
    expect(durchscheinendeBlaetter('sheet: {\n  backgroundColor: colors.panel,\n}')).toEqual([]);
    // Ein Knopf darf durchscheinen - er liegt ja auf dem Blatt.
    expect(durchscheinendeBlaetter('knopf: { backgroundColor: colors.surface, }')).toEqual([]);
  });

  it('kein Blatt der App ist mit der Kachelfarbe grundiert', () => {
    const faelle = dateien(WURZEL).flatMap((datei) =>
      durchscheinendeBlaetter(fs.readFileSync(datei, 'utf8')).map(
        (stil) => `${path.relative(WURZEL, datei)}: ${stil}`
      )
    );
    expect(faelle).toEqual([]);
  });
});
