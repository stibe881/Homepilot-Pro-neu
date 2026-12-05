/**
 * Das Kachelraster auf echten Gerätebreiten.
 *
 * Die Zahlen sind keine Erfindung: Es sind die Innenbreiten, die in
 * dieser Wohnung vorkommen – Fensterbreite minus 2 × 22 Punkte Rand.
 */
import {
  FAVORIT_LUECKE,
  FAVORIT_MINDEST,
  KACHEL_MINDEST,
  KAMERA_MINDEST,
  breiteFuer,
  hoechstSpalten,
  raumSpalten,
  doppeltBreit,
  kachelBreite,
  spalten,
} from './raster';
import { space } from '../theme';

// Gerät → Innenbreite des Kachelbereichs (hochkant).
const GERAETE = {
  'iPhone SE (320)': 276,
  'iPhone SE / 13 mini (375)': 331,
  'iPhone 15 (390)': 346,
  'iPhone 15 Pro (393)': 349,
  'iPhone 15 Pro Max (430)': 386,
  'iPad mini quer (1133)': 1089,
};

describe('spalten', () => {
  it('gibt kleinen iPhones zwei Spalten – genau daran brach es', () => {
    // Vorher fielen 375 und 390 durch: die Startseite an 48 % plus
    // Lücke, die Geräteseite an der Schwelle 380.
    expect(spalten(GERAETE['iPhone SE / 13 mini (375)'])).toBe(2);
    expect(spalten(GERAETE['iPhone 15 (390)'])).toBe(2);
    expect(spalten(GERAETE['iPhone 15 Pro Max (430)'])).toBe(2);
  });

  it('lässt dem alten 320er eine Spalte', () => {
    // Zwei Kacheln à 131 Punkte wären schmaler als lesbar.
    expect(spalten(GERAETE['iPhone SE (320)'])).toBe(1);
  });

  it('deckelt breite Schirme bei drei', () => {
    expect(spalten(GERAETE['iPad mini quer (1133)'])).toBe(3);
    expect(spalten(4000)).toBe(3);
  });

  it('gibt Kameras mehr Fläche und dafür weniger Spalten', () => {
    const kamera = { mindest: KAMERA_MINDEST, hoechstens: 2 };
    expect(spalten(GERAETE['iPhone 15 Pro Max (430)'], kamera)).toBe(1);
    expect(spalten(GERAETE['iPad mini quer (1133)'], kamera)).toBe(2);
  });

  it('nimmt vor der Messung eine Spalte an', () => {
    // Zwei zu raten und dann umzubrechen sähe schlechter aus.
    expect(spalten(0)).toBe(1);
    expect(spalten(-10)).toBe(1);
    expect(spalten(Number.NaN)).toBe(1);
  });
});

describe('kachelBreite', () => {
  it('rechnet die Lücken heraus', () => {
    // 331 = 2 × 158 + 14 (eine Lücke), Rest fällt der Rundung zum Opfer.
    expect(kachelBreite(331, 2)).toBe(158);
    expect(kachelBreite(331, 1)).toBe(331);
  });

  it('verträgt Unfug', () => {
    expect(kachelBreite(0, 2)).toBe(0);
    expect(kachelBreite(300, 0)).toBe(0);
  });
});

describe('Die Kacheln passen wirklich nebeneinander', () => {
  // Das ist der Kern: Vorher ergaben zwei Kacheln à 48 % plus 14 Punkte
  // Lücke mehr als die Behälterbreite – und Flexbox brach um. Diese
  // Prüfung schlägt an, sobald das wieder passiert.
  it.each(Object.entries(GERAETE))('%s', (_name, breite) => {
    for (const mindest of [KACHEL_MINDEST, KAMERA_MINDEST]) {
      const anzahl = spalten(breite, { mindest });
      const kachel = kachelBreite(breite, anzahl);
      const gebraucht = kachel * anzahl + space.gap * (anzahl - 1);
      expect(gebraucht).toBeLessThanOrEqual(breite);
      // Und nicht unnötig schmal: Was übrig bleibt, reicht für keine
      // weitere Kachel.
      expect(breite - gebraucht).toBeLessThan(mindest);
    }
  });
});

describe('Favoritenkacheln stehen zu dritt nebeneinander', () => {
  // Der Fall: Auf kleineren iPhones rutschte die dritte Kachel in die
  // zweite Zeile. Sie war so breit wie ihr Inhalt, und drei Zimmernamen
  // ergeben zusammen mehr, als ein iPhone hergibt.
  const favSpalten = (breite: number) =>
    spalten(breite, { mindest: FAVORIT_MINDEST, hoechstens: 3, luecke: FAVORIT_LUECKE });

  it('gibt jedem iPhone ab 375 Punkten drei Spalten', () => {
    expect(favSpalten(GERAETE['iPhone SE / 13 mini (375)'])).toBe(3);
    expect(favSpalten(GERAETE['iPhone 15 (390)'])).toBe(3);
    expect(favSpalten(GERAETE['iPhone 15 Pro Max (430)'])).toBe(3);
  });

  it('lässt dem alten 320er zwei – drei wären Kürzel statt Namen', () => {
    expect(favSpalten(GERAETE['iPhone SE (320)'])).toBe(2);
  });

  it('rechnet die Breite so, dass sie wirklich nebeneinander passen', () => {
    for (const breite of Object.values(GERAETE)) {
      const anzahl = favSpalten(breite);
      const kachel = kachelBreite(breite, anzahl, FAVORIT_LUECKE);
      const gebraucht = kachel * anzahl + FAVORIT_LUECKE * (anzahl - 1);
      expect(gebraucht).toBeLessThanOrEqual(breite);
    }
  });

  it('lässt dem Namen auf dem kleinsten Dreier-Gerät genug Platz', () => {
    // Gemessen im Browser: «Wohnzimmer» braucht bei 13 Punkt Schrift 82
    // Punkte. Die Kachel hat 2 × 10 Punkte Polsterung und 2 Punkte Rand.
    const kachel = kachelBreite(
      GERAETE['iPhone SE / 13 mini (375)'],
      3,
      FAVORIT_LUECKE
    );
    expect(kachel - 22).toBeGreaterThanOrEqual(82);
  });
});


describe('doppeltBreit', () => {
  it('gibt der Kamera die Fläche', () => {
    // Ein Vorschaubild unter 260 Punkten zeigt nichts, was man erkennen
    // würde.
    expect(doppeltBreit('camera')).toBe(true);
  });

  it('erkennt das Thermostat an seinem Befehl, nicht an einer Art', () => {
    // Eine Geräteart «climate» gibt es im Hub gar nicht - was heizt, ist
    // ein Gerät wie jedes andere, das `set_temperature` kann.
    expect(doppeltBreit('switch', ['turn_on', 'set_temperature'])).toBe(true);
    expect(doppeltBreit('appliance', ['set_temperature'])).toBe(true);
  });

  it('lässt den Rest, wie er ist', () => {
    // Der Fernseher ausdrücklich auch: Sein Steuerkreuz ist rund und
    // mittig, in der Breite entstünde daneben nur Leere.
    for (const art of ['light', 'switch', 'cover', 'media_player', 'sensor']) {
      expect(doppeltBreit(art, ['turn_on', 'turn_off'])).toBe(false);
    }
  });
});

describe('breiteFuer', () => {
  it('nimmt zwei Spalten plus die Lücke', () => {
    // Nicht die doppelte Breite: Sonst stünde die Kachel um eine Lücke
    // über den Rand hinaus.
    expect(breiteFuer(100, true, 3, 14)).toBe(214);
  });

  it('lässt schmale Kacheln schmal', () => {
    expect(breiteFuer(100, false, 3, 14)).toBe(100);
  });

  it('verdoppelt nichts, wo es nur eine Spalte gibt', () => {
    expect(breiteFuer(300, true, 1, 14)).toBe(300);
  });
});

describe('hoechstSpalten', () => {
  it('bleibt auf Telefon und iPad bei drei', () => {
    expect(hoechstSpalten(346)).toBe(3);
    expect(hoechstSpalten(1050)).toBe(3);
    expect(hoechstSpalten(1200)).toBe(3);
  });

  it('gibt einem breiten Bildschirm mehr Spalten statt breiterer Kacheln', () => {
    expect(hoechstSpalten(1300)).toBe(4);
    const spalten = hoechstSpalten(1880);
    expect(spalten).toBe(5);
    expect(kachelBreite(1880, spalten)).toBeLessThanOrEqual(400);
  });

  it('lässt sich von einer fehlenden Messung nicht beirren', () => {
    expect(hoechstSpalten(0)).toBe(3);
    expect(hoechstSpalten(Number.NaN)).toBe(3);
  });
});

describe('raumSpalten', () => {
  it('bleibt auf dem Telefon bei einer und auf dem iPad bei zwei', () => {
    expect(raumSpalten(346, false)).toBe(1);
    expect(raumSpalten(700, true)).toBe(2);
    expect(raumSpalten(1050, true)).toBe(2);
  });

  it('gibt einem breiten Bildschirm mehr Spalten statt Briefschlitz-Fotos', () => {
    expect(raumSpalten(1300, true)).toBe(3);
    const spalten = raumSpalten(1880, true);
    expect(spalten).toBe(4);
    expect(kachelBreite(1880, spalten)).toBeLessThanOrEqual(460);
  });

  it('ohne Seitenleiste bleibt es bei einer, egal wie breit', () => {
    expect(raumSpalten(1900, false)).toBe(1);
  });
});

