/**
 * Der Meldeabstand der laufenden Hintergrund-Ortung.
 */
import { HAUS_DURCHMESSER_METER, SCHRITT_METER } from './ortungsschritt';

describe('SCHRITT_METER', () => {
  test('liegt über dem Rauschen einer Messung auf etwa 100 m, damit Stillstand nicht weckt', () => {
    expect(SCHRITT_METER).toBeGreaterThanOrEqual(150);
  });

  test('bleibt unter dem Durchmesser des Hauskreises, damit eine Durchfahrt einen Punkt darin hat', () => {
    expect(SCHRITT_METER).toBeLessThan(HAUS_DURCHMESSER_METER);
  });

  test('ist deutlich grösser als die frühere Vorgabe von 50 m, die an Fahrtagen ein Drittel der Batterie kostete', () => {
    expect(SCHRITT_METER).toBeGreaterThanOrEqual(4 * 50);
  });
});
