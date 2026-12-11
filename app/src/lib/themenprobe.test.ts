import { themenprobe } from './themenprobe';
import { darkColors, lightColors, sandColors } from '../theme';

describe('themenprobe', () => {
  it('zeigt zwei Enden desselben Verlaufs', () => {
    expect(themenprobe('sand')).toEqual([sandColors.gradient[0], sandColors.gradient[2]]);
  });

  it('zeigt bei «System» hell über dunkel', () => {
    // Es ist beides - und genau das soll der Fleck sagen, statt eine
    // der beiden Möglichkeiten zu behaupten.
    expect(themenprobe('system')).toEqual([
      lightColors.gradient[0],
      darkColors.gradient[2],
    ]);
    expect(themenprobe('auto')).toEqual(themenprobe('system'));
  });

  it('gibt für jedes Erscheinungsbild zwei verschiedene Farben', () => {
    // Ein Fleck aus zweimal derselben Farbe wäre kein Verlauf, sondern
    // ein Fehler, den niemand sieht.
    for (const mode of [
      'system',
      'auto',
      'light',
      'dark',
      'pink',
      'mitternacht',
      'sand',
      'graphit',
      'neon',
    ] as const) {
      const [oben, unten] = themenprobe(mode);
      expect(oben).toMatch(/^#/);
      expect(unten).toMatch(/^#/);
      expect(oben).not.toBe(unten);
    }
  });
});

describe('Graphit', () => {
  // Punkt 763: ein eigenes Design, nicht nur eine weitere Farbe.
  const { formFuer, graphitColors, radius } = jest.requireActual('../theme');

  it('zeigt Grund und Akzent, damit es nicht wie «Dunkel» aussieht', () => {
    expect(themenprobe('graphit')).toEqual([graphitColors.gradient[0], graphitColors.accent]);
    expect(themenprobe('graphit')).not.toEqual(themenprobe('dark'));
  });

  it('bringt eine eigene Form mit: kantig und ohne Schatten', () => {
    const form = formFuer('graphit');
    expect(form.flach).toBe(true);
    expect(form.rundung.card).toBeLessThan(radius.card);
    expect(form.rundung.pill).toBeLessThan(100);
  });

  it('lässt allen anderen Bildern die gewohnte Form', () => {
    for (const mode of ['system', 'auto', 'light', 'dark', 'pink', 'mitternacht', 'sand']) {
      expect(formFuer(mode)).toEqual({
        rundung: { card: 26, control: 18, pill: 999 },
        flach: false,
        schein: null,
      });
    }
  });

  it('hat deckende Flächen - nichts scheint durch', () => {
    for (const key of ['surface', 'surfaceStrong', 'surfaceSoft', 'surfaceBorder', 'panel']) {
      expect(graphitColors[key]).toMatch(/^#[0-9A-F]{6}$/i);
    }
  });
});

describe('Neon', () => {
  // Punkt 781: das Aussehen von NeonPlan 3D als wählbares Design.
  const { formFuer, neonColors, graphitColors } = jest.requireActual('../theme');

  it('zeigt Grund und Cyan, damit es nicht wie ein weiteres «Dunkel» aussieht', () => {
    expect(themenprobe('neon')).toEqual([neonColors.gradient[2], neonColors.accent]);
    expect(themenprobe('neon')).not.toEqual(themenprobe('dark'));
    expect(themenprobe('neon')).not.toEqual(themenprobe('graphit'));
  });

  it('wirft einen Schein in der Farbe seines Akzents - das unterscheidet es von Neonpink', () => {
    const form = formFuer('neon');
    expect(form.flach).toBe(false);
    expect(form.schein).not.toBeNull();
    expect(form.schein.farbe.toLowerCase()).toBe(neonColors.accent.toLowerCase());
    // Leise genug, dass sich die Scheine zweier Nachbarn im Spalt von
    // 14 Punkt nicht zu einer hellen Fläche addieren.
    expect(form.schein.staerke).toBeGreaterThan(0.1);
    expect(form.schein.staerke).toBeLessThanOrEqual(0.3);
    expect(form.schein.weite).toBeLessThanOrEqual(14);
  });

  it('hält alles Gewählte als Pille und die Kacheln weicher als Graphit', () => {
    const form = formFuer('neon');
    expect(form.rundung.pill).toBe(999);
    expect(form.rundung.card).toBeGreaterThan(formFuer('graphit').rundung.card);
    expect(form.rundung.card).toBeLessThan(26);
  });

  it('ist Nachtblau und nicht Grau: jede Fläche trägt mehr Blau als Rot', () => {
    for (const key of ['surface', 'surfaceStrong', 'surfaceSoft', 'panel']) {
      const farbe = neonColors[key];
      expect(farbe).toMatch(/^#[0-9A-F]{6}$/i);
      const rot = parseInt(farbe.slice(1, 3), 16);
      const blau = parseInt(farbe.slice(5, 7), 16);
      expect(blau).toBeGreaterThan(rot + 10);
    }
    // Graphit daneben ist neutral - sonst wären es zwei Namen für eines.
    const grau = graphitColors.surface;
    expect(parseInt(grau.slice(5, 7), 16) - parseInt(grau.slice(1, 3), 16)).toBeLessThan(10);
  });

  it('gibt keinem anderen Design einen Schein', () => {
    for (const mode of ['system', 'auto', 'light', 'dark', 'pink', 'mitternacht', 'sand', 'graphit']) {
      expect(formFuer(mode).schein).toBeNull();
    }
  });
});
