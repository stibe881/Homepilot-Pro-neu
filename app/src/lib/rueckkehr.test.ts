import { RUECKKEHR_NACH, darfZurueck, rueckkehrWechsel } from './rueckkehr';

describe('darfZurueck', () => {
  it('kehrt nach drei Minuten ohne Berührung zurück', () => {
    expect(darfZurueck(RUECKKEHR_NACH + 1, 0, false)).toBe(true);
    expect(darfZurueck(RUECKKEHR_NACH, 0, false)).toBe(false);
  });

  it('zählt eine Berührung im Blatt wie eine auf der Seite', () => {
    // Der Fall aus Punkt 582: Der Tipp kam aus dem Kochmodus, einem
    // Modal - er muss die Uhr genauso zurückstellen.
    const beruehrtImBlatt = 100_000;
    expect(darfZurueck(beruehrtImBlatt + RUECKKEHR_NACH, beruehrtImBlatt, false)).toBe(false);
  });

  it('bleibt aus, solange ein Blatt wach hält', () => {
    // Beim Kochen, beim Klingeln und am Grill springt das Panel nicht
    // mittendrin auf die Startseite - egal wie lange niemand tippt.
    expect(darfZurueck(RUECKKEHR_NACH * 10, 0, true)).toBe(false);
  });
});

describe('rueckkehrWechsel', () => {
  it('wechselt dorthin, wo das Gerät daheim ist', () => {
    expect(rueckkehrWechsel('settings', 'start')).toBe('start');
    // Im Kindermodus ist das die Familie, mit «Mit dem 3D-Haus öffnen»
    // das 3D-Haus (Punkt 782).
    expect(rueckkehrWechsel('settings', 'family')).toBe('family');
    expect(rueckkehrWechsel('light', 'haus3d')).toBe('haus3d');
  });

  it('fasst den Abschnitt nicht an, wenn das Panel schon daheim steht', () => {
    // Die Rückkehr schlägt alle dreissig Sekunden wieder, solange
    // niemand tippt - im 3D-Haus lüde jeder Wechsel den Rahmen neu.
    expect(rueckkehrWechsel('haus3d', 'haus3d')).toBeNull();
    expect(rueckkehrWechsel('start', 'start')).toBeNull();
  });
});
