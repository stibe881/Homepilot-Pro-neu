jest.mock('@expo/vector-icons', () => ({ Ionicons: () => null }));

import { hausOrt } from '../lib/haus3d';
import type { Section } from '../lib/bereiche';
import { leistenAbstand, sichtbareBereiche } from './Rail';

describe('sichtbareBereiche', () => {
  it('behält die feste Reihenfolge ohne eigene Ordnung', () => {
    expect(sichtbareBereiche([], ['cameras', 'settings'])).toEqual([
      'start',
      'home',
      'light',
      'covers',
      'family',
      'haus3d',
      'beamer',
    ]);
  });

  it('folgt der selbst gezogenen Reihenfolge (Punkt 670)', () => {
    expect(
      sichtbareBereiche([], ['cameras', 'settings'], ['family', 'start'])
    ).toEqual(['family', 'start', 'home', 'light', 'covers', 'haus3d', 'beamer']);
  });

  it('hängt neu sichtbar gewordene Reiter hinten an, statt sie zu verstecken', () => {
    // Wer eine Kamera einrichtet, nachdem die Reihenfolge schon gezogen
    // wurde, soll den neuen Reiter nicht verlieren.
    expect(
      sichtbareBereiche([], ['settings'], ['light', 'start'])
    ).toEqual(['light', 'start', 'home', 'covers', 'cameras', 'family', 'haus3d', 'beamer']);
  });

  it('übergeht Kennungen aus der Reihenfolge, die ausgeblendet oder unbekannt sind', () => {
    expect(
      sichtbareBereiche([], ['light', 'cameras', 'settings'], ['light', 'weg', 'covers', 'start'])
    ).toEqual(['covers', 'start', 'home', 'family', 'haus3d', 'beamer']);
  });

  it('führt den Beamer als eigenen Reiter, vor den Einstellungen (Punkt 749)', () => {
    const alle = sichtbareBereiche([], []);
    expect(alle.indexOf('beamer')).toBe(alle.indexOf('settings') - 1);
    expect(sichtbareBereiche([], ['beamer'])).not.toContain('beamer');
  });

  describe('das 3D-Haus (Punkt 782)', () => {
    /** Was DashboardScreen aus `hausOrt` macht: Reiter oder ausgeblendet. */
    const verborgen = (lage: Parameters<typeof hausOrt>[0]): Section[] =>
      hausOrt(lage) === 'reiter' ? [] : ['haus3d'];

    it('steht zwischen Familie und Beamer', () => {
      const alle = sichtbareBereiche([], []);
      expect(alle.indexOf('haus3d')).toBe(alle.indexOf('family') + 1);
      expect(alle.indexOf('haus3d')).toBe(alle.indexOf('beamer') - 1);
    });

    it('Gäste sehen das 3D-Haus nicht', () => {
      // Der Hub lehnt sie ab - ein Reiter, hinter dem nur die Absage
      // steht, wäre ein Knopf für nichts. Auch nicht auf dem breiten
      // Bildschirm, wo alle anderen ihn haben.
      const gast = verborgen({ gast: true, kindPanel: false, leiste: true });
      expect(sichtbareBereiche([], gast)).not.toContain('haus3d');
      const bewohner = verborgen({ gast: false, kindPanel: false, leiste: true });
      expect(sichtbareBereiche([], bewohner)).toContain('haus3d');
    });

    it('fehlt in der unteren Leiste des Telefons - dort ist kein Platz für einen neunten', () => {
      const schmal = verborgen({ gast: false, kindPanel: false, leiste: false });
      const leiste = sichtbareBereiche([], schmal);
      expect(leiste).not.toContain('haus3d');
      expect(leiste).toHaveLength(8);
    });

    it('rückt bei selbst gezogener Reihenfolge vor die Einstellungen, nicht dahinter', () => {
      // Wer seine Reiter geordnet hat, bevor es das 3D-Haus gab, hat alle
      // damaligen gespeichert - mit den Einstellungen am Schluss. Der neue
      // Reiter hinge sonst als einziger unter dem Zahnrad.
      const vorher = ['light', 'start', 'home', 'covers', 'cameras', 'family', 'beamer', 'settings'];
      expect(sichtbareBereiche([], [], vorher)).toEqual([
        'light',
        'start',
        'home',
        'covers',
        'cameras',
        'family',
        'beamer',
        'haus3d',
        'settings',
      ]);
    });

    it('lässt die gezogene Reihenfolge sonst in Ruhe', () => {
      // Kennt die Reihenfolge schon alle Reiter, ändert die Regel nichts -
      // auch nicht, wenn jemand die Einstellungen nach vorn gezogen hat.
      const alle = ['settings', 'haus3d', 'start', 'home', 'light', 'covers', 'cameras', 'family', 'beamer'];
      expect(sichtbareBereiche([], [], alle)).toEqual(alle);
    });

    it('Wer die Einstellungen nach vorn oder in die Mitte gezogen hat, bekommt einen neuen Reiter ans Ende und nicht vor die Einstellungen', () => {
      // «Vor den Einstellungen» heisst «hinten» nur dort, wo die Einstellungen
      // hinten stehen. Wer sie nach vorn gelegt hat, bekäme das 3D-Haus
      // sonst an erster Stelle - mitten in seine eigene Ordnung.
      const vorn = ['settings', 'start', 'home', 'light', 'covers', 'cameras', 'family', 'beamer'];
      expect(sichtbareBereiche([], [], vorn)).toEqual([...vorn, 'haus3d']);
      const mitte = ['start', 'home', 'settings', 'light', 'covers', 'cameras', 'family', 'beamer'];
      expect(sichtbareBereiche([], [], mitte)).toEqual([...mitte, 'haus3d']);
    });

    it('reiht mehrere Neue ans Ende, wenn die Einstellungen nicht zuletzt stehen - in ihrer festen Abfolge', () => {
      expect(sichtbareBereiche([], [], ['settings', 'start', 'home'])).toEqual([
        'settings',
        'start',
        'home',
        'light',
        'covers',
        'cameras',
        'family',
        'haus3d',
        'beamer',
      ]);
    });

    it('lässt die Einstellungen am Schluss, wo sie stehen, auch wenn davor Neue dazukommen', () => {
      // Der gewöhnliche Fall bleibt, wie er war.
      expect(
        sichtbareBereiche([], [], ['light', 'start', 'home', 'covers', 'cameras', 'family', 'beamer', 'settings'])
      ).toEqual(['light', 'start', 'home', 'covers', 'cameras', 'family', 'beamer', 'haus3d', 'settings']);
    });

    describe('ausgeblendet («3D-Haus anzeigen» aus)', () => {
      const ausgeblendet = verborgen({
        gast: false,
        kindPanel: false,
        leiste: true,
        ausgeblendet: true,
      });
      const sichtbar = verborgen({ gast: false, kindPanel: false, leiste: true });

      it('steht nicht in der Leiste - auch nicht auf dem breiten Bildschirm', () => {
        expect(sichtbareBereiche([], ausgeblendet)).not.toContain('haus3d');
        expect(sichtbareBereiche([], sichtbar)).toContain('haus3d');
      });

      it('steht nicht in der Liste zum Ordnen der Reiter', () => {
        // DashboardScreen baut die Liste für «Reihenfolge der Reiter» aus
        // derselben Funktion - was hier fehlt, lässt sich dort auch nicht
        // ziehen.
        const eigene = ['haus3d', 'start', 'home', 'light', 'covers', 'cameras', 'family', 'beamer', 'settings'];
        expect(sichtbareBereiche([], ausgeblendet, eigene)).toEqual([
          'start',
          'home',
          'light',
          'covers',
          'cameras',
          'family',
          'beamer',
          'settings',
        ]);
      });

      it('kommt beim Wieder-Einblenden an seine alte Stelle in der eigenen Reihenfolge zurück', () => {
        // Die gespeicherte Reihenfolge behält «haus3d», solange es
        // ausgeblendet ist - sie wird dabei nur übergangen.
        const eigene = ['start', 'haus3d', 'home', 'light', 'covers', 'cameras', 'family', 'beamer', 'settings'];
        expect(sichtbareBereiche([], ausgeblendet, eigene)).not.toContain('haus3d');
        expect(sichtbareBereiche([], sichtbar, eigene)).toEqual(eigene);
      });

      it('rückt vor die Einstellungen, wenn dazwischen ohne das Haus neu geordnet wurde', () => {
        // Wer die Reiter ordnet, während das Haus ausgeblendet ist,
        // speichert eine Reihenfolge ohne «haus3d». Blendet er es wieder
        // ein, ist es ein Reiter wie jeder neue: vor dem Zahnrad, nicht
        // dahinter - und nichts anderes verrutscht.
        const ohneHaus = ['light', 'start', 'home', 'covers', 'cameras', 'family', 'beamer', 'settings'];
        expect(sichtbareBereiche([], sichtbar, ohneHaus)).toEqual([
          'light',
          'start',
          'home',
          'covers',
          'cameras',
          'family',
          'beamer',
          'haus3d',
          'settings',
        ]);
      });
    });

    it('reiht mehrere neue Reiter in ihrer festen Abfolge vor die Einstellungen', () => {
      // Die erste Kamera kommt nach dem Ordnen dazu, und das 3D-Haus auch.
      expect(sichtbareBereiche([], [], ['start', 'home', 'settings'])).toEqual([
        'start',
        'home',
        'light',
        'covers',
        'cameras',
        'family',
        'haus3d',
        'beamer',
        'settings',
      ]);
    });
  });
});

describe('der Abstand in der senkrechten Leiste (Punkt 782)', () => {
  // Wie hoch die Leiste mit diesem Abstand wird: Rand oben und unten,
  // die Felder, die Lücken dazwischen (dieselben Masse wie in Rail.tsx).
  const leistenHoehe = (anzahl: number, abstand: number) =>
    2 * 20 + anzahl * 52 + (anzahl - 1) * abstand;

  it('bleibt, wie er war, wo die Leiste Platz hat', () => {
    // iPad quer, mit Kameras und 3D-Haus: neun Reiter, 652 Punkte.
    expect(leistenAbstand(820, 9)).toBe(18);
    expect(leistenAbstand(652, 9)).toBe(18);
    expect(leistenAbstand(650, 8)).toBe(18);
  });

  it('rückt neun Reiter in einem niedrigen Fenster zusammen, bis «Einstellungen» ganz dasteht', () => {
    // Gemessen im Browser: Bei 620 und 600 Punkten Höhe stand der letzte
    // Reiter mit festem Abstand unter dem Rand.
    for (const hoehe of [651, 620, 600, 560]) {
      const abstand = leistenAbstand(hoehe, 9);
      expect(abstand).toBeLessThan(18);
      expect(leistenHoehe(9, abstand)).toBeLessThanOrEqual(hoehe);
      // Und nicht enger als nötig: Ein Punkt mehr passte nicht mehr.
      expect(leistenHoehe(9, abstand + 1)).toBeGreaterThan(hoehe);
    }
  });

  it('geht nie unter den Mindestabstand - dann rollt eben die Seite', () => {
    expect(leistenAbstand(400, 9)).toBe(4);
    expect(leistenAbstand(0, 9)).toBe(4);
  });

  it('hat für einen einzelnen Reiter und für Unsinn eine Antwort', () => {
    expect(leistenAbstand(300, 1)).toBe(18);
    expect(leistenAbstand(300, 0)).toBe(18);
    expect(leistenAbstand(Number.NaN, 9)).toBe(18);
  });
});
