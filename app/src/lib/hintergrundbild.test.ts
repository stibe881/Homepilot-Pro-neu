/**
 * Das Hintergrundbild der Startseite (Punkt 800): Adresse, Schleier und
 * - vor allem - ob die Schrift darauf lesbar bleibt.
 */
import {
  darkColors,
  graphitColors,
  lightColors,
  mitternachtColors,
  neonColors,
  pinkColors,
  sandColors,
} from '../theme';
import {
  BILD_BEREICH,
  SCHLEIER_MAX,
  SCHLEIER_MIN,
  hintergrundUrl,
  mitDeckkraft,
  schleier,
  schleierDeckkraft,
  standAusAntwort,
  zeigtHintergrund,
} from './hintergrundbild';
import { composite, parseColor, textContrast } from './kontrast';

describe('Adresse und Stand', () => {
  it('baut die Adresse mit Token und Zeitstempel', () => {
    expect(hintergrundUrl({ url: 'http://hub:8099', token: 'a b' }, 1700000000)).toBe(
      'http://hub:8099/api/hintergrund/image?token=a%20b&v=1700000000'
    );
  });

  it('lässt den Token weg, wo es keinen gibt', () => {
    expect(hintergrundUrl({ url: 'http://hub:8099' }, 5)).toBe(
      'http://hub:8099/api/hintergrund/image?v=5'
    );
  });

  it('gibt ohne Stand keine Adresse zurück', () => {
    expect(hintergrundUrl({ url: 'http://hub:8099', token: 't' }, null)).toBeNull();
    expect(hintergrundUrl({ url: 'http://hub:8099', token: 't' }, 0)).toBeNull();
  });

  it('liest den Stand nur aus einer echten Zahl', () => {
    expect(standAusAntwort({ stand: 1700000000 })).toBe(1700000000);
    expect(standAusAntwort({ stand: null })).toBeNull();
    expect(standAusAntwort({ stand: '5' })).toBeNull();
    expect(standAusAntwort({})).toBeNull();
    expect(standAusAntwort(null)).toBeNull();
  });

  it('zeigt das Bild nur auf der Startseite und nur, wenn es eines gibt', () => {
    expect(zeigtHintergrund(BILD_BEREICH, 5)).toBe(true);
    expect(zeigtHintergrund(BILD_BEREICH, null)).toBe(false);
    expect(zeigtHintergrund('rooms', 5)).toBe(false);
    expect(zeigtHintergrund('light', 5)).toBe(false);
  });
});

describe('Schleier', () => {
  it('macht aus jeder Farbe der Palette dieselbe Farbe mit eigener Deckkraft', () => {
    expect(mitDeckkraft('#2B3341', 0.7)).toBe('rgba(43, 51, 65, 0.7)');
    expect(mitDeckkraft('rgba(255, 255, 255, 0.5)', 0.25)).toBe(
      'rgba(255, 255, 255, 0.25)'
    );
  });

  it('hält die Deckkraft zwischen 0 und 1', () => {
    expect(mitDeckkraft('#000000', 3)).toBe('rgba(0, 0, 0, 1)');
    expect(mitDeckkraft('#000000', -1)).toBe('rgba(0, 0, 0, 0)');
  });

  it('behält alle Stufen des Verlaufs', () => {
    expect(schleier(['#111111', '#222222', '#333333'], 0.8)).toEqual([
      'rgba(17, 17, 17, 0.8)',
      'rgba(34, 34, 34, 0.8)',
      'rgba(51, 51, 51, 0.8)',
    ]);
  });
});

// Die Frage, auf die es ankommt: Bleibt Schrift auf den Kacheln lesbar, wenn
// das Foto hinter dem Schleier ganz hell oder ganz dunkel ist? Weiss und
// Schwarz sind die Grenzen - jedes echte Foto liegt dazwischen.
const paletten = [
  { name: 'hell', colors: lightColors },
  { name: 'dunkel', colors: darkColors },
  { name: 'pink', colors: pinkColors },
  { name: 'mitternacht', colors: mitternachtColors },
  { name: 'sand', colors: sandColors },
  { name: 'graphit', colors: graphitColors },
  { name: 'neon', colors: neonColors },
];
const extreme = [
  { name: 'ganz weisses Foto', foto: '#FFFFFF' },
  { name: 'ganz schwarzes Foto', foto: '#000000' },
];

describe.each(paletten)('Palette $name mit Hintergrundbild', ({ colors }) => {
  const deckkraft = schleierDeckkraft(colors);

  it('bekommt eine Deckkraft innerhalb der Grenzen', () => {
    expect(deckkraft).toBeGreaterThanOrEqual(SCHLEIER_MIN);
    expect(deckkraft).toBeLessThanOrEqual(SCHLEIER_MAX);
  });

  it.each(extreme)('hält die Schrift auf den Kacheln lesbar bei $name', ({ foto }) => {
    for (const stopp of colors.gradient) {
      const hinter = composite(
        parseColor(mitDeckkraft(stopp, deckkraft)),
        parseColor(foto)
      );
      const grund = `rgb(${Math.round(hinter.r)}, ${Math.round(hinter.g)}, ${Math.round(hinter.b)})`;
      expect(textContrast(colors.ink, colors.surface, grund)).toBeGreaterThanOrEqual(4.5);
      expect(textContrast(colors.inkSoft, colors.surface, grund)).toBeGreaterThanOrEqual(3);
    }
  });

  it('ist die kleinste Stufe, die das schafft (sonst verschwände das Foto ohne Not)', () => {
    if (deckkraft <= SCHLEIER_MIN) return;
    const eine = Math.round((deckkraft - 0.05) * 100) / 100;
    expect(schleierDeckkraft({ ...colors, gradient: colors.gradient })).toBe(deckkraft);
    // Eine Stufe weniger darf für mindestens ein Extrem nicht mehr reichen.
    const reicht = extreme.every(({ foto }) =>
      colors.gradient.every((stopp) => {
        const hinter = composite(parseColor(mitDeckkraft(stopp, eine)), parseColor(foto));
        const grund = `rgb(${Math.round(hinter.r)}, ${Math.round(hinter.g)}, ${Math.round(hinter.b)})`;
        return (
          textContrast(colors.ink, colors.surface, grund) >= 4.5 &&
          textContrast(colors.inkSoft, colors.surface, grund) >= 3
        );
      })
    );
    expect(reicht).toBe(false);
  });
});

it('legt dunkle Designs stärker über das Foto als helle', () => {
  // Weisse Schrift auf einer weissen Wolke ist das Problem; eine dunkle
  // Schrift auf hellem Grund hat es kaum.
  expect(schleierDeckkraft(darkColors)).toBeGreaterThan(schleierDeckkraft(lightColors));
});
