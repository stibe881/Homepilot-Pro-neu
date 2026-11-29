import {
  ECKEN_STANDARD,
  EIGEN_PREFIX,
  Ecken,
  EigeneSzene,
  KATEGORIEN,
  SZENEN,
  anzeigeSchluessel,
  ausEigener,
  ausblendAnteil,
  eckeVerschieben,
  fuellen,
  istAnzeige,
  matrix3d,
  medienAdresse,
  projiziert,
  reglerWerte,
  schlafText,
  startAuftrag,
  szeneVon,
  szenenIn,
  tonFuer,
  unverzerrt,
} from './beamer';

const eigene: EigeneSzene = {
  id: 'ab12',
  name: 'Strand',
  kategorie: 'eigene',
  hintergrund: { art: 'video', wert: 'medien:strand-ab12cd.mp4' },
  rahmen: 'bullauge',
  partikel: 'blasen',
  typ: 'fenster',
  licht: null,
  bild: '',
};

describe('Katalog', () => {
  it('hat jede verlangte Art von Szene', () => {
    for (const id of [
      'schlossfenster',
      'alpenhuette',
      'kamin',
      'aquarium',
      'regenwald',
      'polarlicht',
      'synthwave',
    ]) {
      expect(szeneVon(id)).not.toBeNull();
    }
  });

  it('vergibt jede Kennung nur einmal, in der Form, die der Hub annimmt', () => {
    const kennungen = SZENEN.map((szene) => szene.id);
    expect(new Set(kennungen).size).toBe(kennungen.length);
    for (const kennung of kennungen) expect(kennung).toMatch(/^[a-z0-9][a-z0-9_:-]{0,63}$/);
  });

  it('gibt jeder Szene Regler mit Vorgaben zwischen 0 und 1 und Namen, die der Hub durchlässt', () => {
    for (const szene of SZENEN) {
      expect(szene.regler.length).toBeGreaterThan(0);
      for (const regler of szene.regler) {
        expect(regler.key).toMatch(/^[a-z][a-z0-9_]{0,31}$/);
        expect(regler.standard).toBeGreaterThanOrEqual(0);
        expect(regler.standard).toBeLessThanOrEqual(1);
      }
    }
  });

  it('füllt jede Kategorie der Leiste (ausser den eigenen)', () => {
    for (const kategorie of KATEGORIEN) {
      if (kategorie.key === 'eigene') continue;
      expect(szenenIn(kategorie.key).length).toBeGreaterThan(0);
    }
  });

  it('schreibt Schweizer Deutsch', () => {
    const texte = SZENEN.flatMap((s) => [s.name, s.kurz, ...s.regler.map((r) => r.label)]);
    expect(texte.join(' ')).not.toContain('ß');
  });

  it('nennt nur Raumfarben, die der Hub als Farbe annimmt', () => {
    for (const szene of SZENEN) {
      if (szene.licht) expect(szene.licht.farbe).toMatch(/^#[0-9a-f]{6}$/);
    }
  });
});

describe('Eigene Szenen', () => {
  it('stehen hinten bei «Alle» und unter «Eigene»', () => {
    const alle = szenenIn('alle', [eigene]);
    expect(alle[alle.length - 1].id).toBe(`${EIGEN_PREFIX}ab12`);
    expect(szenenIn('eigene', [eigene]).map((s) => s.name)).toEqual(['Strand']);
    expect(szenenIn('kamin', [eigene]).every((s) => s.kategorie === 'kamin')).toBe(true);
  });

  it('bekommen die drei gemeinsamen Regler und ihren Rahmen', () => {
    const szene = ausEigener(eigene);
    expect(szene.regler.map((r) => r.key)).toEqual(['dichte', 'wind', 'tempo']);
    expect(szene.rahmenAn).toBe(true);
    expect(szene.kurz).toBe('Eigenes Video in Schleife');
  });
});

describe('Regler und Start', () => {
  const kamin = szeneVon('kamin')!;

  it('nimmt gesetzte Werte, sonst die Vorgabe, und lässt Fremdes fallen', () => {
    expect(reglerWerte(kamin, { flammen: 0.2, fremd: 0.9 })).toEqual({
      flammen: 0.2,
      funken: 0.5,
      glut: 0.6,
    });
    expect(reglerWerte(kamin, { flammen: 7 }).flammen).toBe(1);
    expect(reglerWerte(kamin, { flammen: Number.NaN }).flammen).toBe(0.7);
    expect(reglerWerte(kamin, null)).toEqual({ flammen: 0.7, funken: 0.5, glut: 0.6 });
  });

  it('schickt dem Hub Szene, Format, Bildprofil und Raumfarbe mit', () => {
    const auftrag = startAuftrag(kamin, { flammen: 0.9 }, null);
    expect(auftrag).toMatchObject({
      szene: 'kamin',
      typ: 'fenster',
      bild: 'warm',
      rahmen: true,
      licht: { farbe: '#ff8a3d', helligkeit: 35 },
    });
    expect((auftrag.parameter as Record<string, number>).flammen).toBe(0.9);
    expect('ton' in auftrag).toBe(false);
  });

  it('bringt die Tonspuren der Szene mit und stellt die anderen stumm', () => {
    expect(tonFuer(kamin, 0.4)).toEqual({ laut: 0.4, wind: 0, feuer: 0.8, regen: 0, wasser: 0, meer: 0 });
  });
});

describe('Trapezkorrektur', () => {
  const schief: Ecken = [
    [0.08, 0.03],
    [0.96, 0.0],
    [1.0, 0.97],
    [0.02, 1.0],
  ];

  it('lässt ein unverzerrtes Bild, wie es ist', () => {
    expect(matrix3d(ECKEN_STANDARD, 1920, 1080)).toBe('matrix3d(1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1)');
    expect(unverzerrt(ECKEN_STANDARD)).toBe(true);
    expect(unverzerrt(schief)).toBe(false);
  });

  it('legt jede Bildecke genau auf ihren Eckpunkt', () => {
    const w = 1920;
    const h = 1080;
    const bild: [number, number][] = [
      [0, 0],
      [w, 0],
      [w, h],
      [0, h],
    ];
    bild.forEach(([x, y], i) => {
      const [px, py] = projiziert(schief, w, h, x, y)!;
      expect(px).toBeCloseTo(schief[i][0] * w, 3);
      expect(py).toBeCloseTo(schief[i][1] * h, 3);
    });
  });

  it('hält Geraden gerade: Die Bildmitte liegt auf beiden Diagonalen', () => {
    const [mx, my] = projiziert(schief, 100, 100, 50, 50)!;
    const [ax, ay] = [schief[0][0] * 100, schief[0][1] * 100];
    const [cx, cy] = [schief[2][0] * 100, schief[2][1] * 100];
    // Der Punkt liegt auf der Geraden zwischen gegenüberliegenden Ecken.
    expect((mx - ax) * (cy - ay) - (my - ay) * (cx - ax)).toBeCloseTo(0, 3);
  });

  it('gibt für ein zusammengefallenes Viereck keine Matrix', () => {
    const linie: Ecken = [
      [0, 0],
      [1, 0],
      [1, 0],
      [0, 0],
    ];
    expect(matrix3d(linie, 100, 100)).toBeNull();
    expect(matrix3d(ECKEN_STANDARD, 0, 100)).toBeNull();
  });

  it('verschiebt eine Ecke in Grenzen und lässt die anderen stehen', () => {
    const neu = eckeVerschieben(ECKEN_STANDARD, 1, -0.01, 0.02);
    expect(neu[1]).toEqual([0.99, 0.02]);
    expect(neu[0]).toEqual([0, 0]);
    expect(ECKEN_STANDARD[1]).toEqual([1, 0]);
    expect(eckeVerschieben(ECKEN_STANDARD, 0, -9, 0)[0][0]).toBe(-0.5);
  });
});

describe('Ausblenden und Sleep-Timer', () => {
  it('blendet von voll auf nichts', () => {
    const fenster = { von: 100, bis: 120 };
    expect(ausblendAnteil(90, fenster)).toBe(1);
    expect(ausblendAnteil(110, fenster)).toBe(0.5);
    expect(ausblendAnteil(125, fenster)).toBe(0);
    expect(ausblendAnteil(110, null)).toBe(1);
  });

  it('sagt die Restzeit, wie man sie liest', () => {
    expect(schlafText(1000 + 40, 1000)).toBe('noch 40 s');
    expect(schlafText(1000 + 27 * 60, 1000)).toBe('noch 27 min');
    expect(schlafText(1000 + 90 * 60, 1000)).toBe('noch 1 h 30 min');
    expect(schlafText(900, 1000)).toBe('noch 0 s');
  });
});

describe('Anzeige', () => {
  it('erkennt ihre Adresse am Pfad oder am Fragment', () => {
    expect(istAnzeige('/beamer-display', '#key=abc')).toBe(true);
    expect(istAnzeige('/beamer-display/', '')).toBe(true);
    expect(istAnzeige('/', '#/beamer-display?key=abc')).toBe(true);
    expect(istAnzeige('/', '')).toBe(false);
    expect(istAnzeige('/', '#u=http://hub&t=abc')).toBe(false);
  });

  it('liest ihren Schlüssel aus dem Fragment', () => {
    expect(anzeigeSchluessel('#key=Ab_c-12')).toBe('Ab_c-12');
    expect(anzeigeSchluessel('#/beamer-display?key=xyz')).toBe('xyz');
    expect(anzeigeSchluessel('')).toBeNull();
  });

  it('holt hochgeladene Medien beim Hub und lässt Adressen in Ruhe', () => {
    expect(medienAdresse('medien:strand-ab12cd.mp4', 'http://hub:8123/', 'k')).toBe(
      'http://hub:8123/api/beamer/medien/strand-ab12cd.mp4?key=k'
    );
    expect(medienAdresse('https://example.com/a.jpg', 'http://hub', 'k')).toBe(
      'https://example.com/a.jpg'
    );
  });

  it('füllt die Fläche mit einem Bild, ohne es zu verzerren', () => {
    // Breites Bild auf 16:9: links und rechts fällt etwas weg, mittig.
    const breit = fuellen(4000, 1000, 1600, 900);
    expect(breit[2]).toBeCloseTo((1000 * 16) / 9);
    expect(breit[0]).toBeCloseTo((4000 - (1000 * 16) / 9) / 2);
    expect([breit[1], breit[3]]).toEqual([0, 1000]);
    // Hohes Bild: oben und unten fällt etwas weg.
    const [sx, sy, sw, sh] = fuellen(1000, 4000, 1600, 900);
    expect([sx, sw]).toEqual([0, 1000]);
    expect(sh).toBeCloseTo(562.5);
    expect(sy).toBeCloseTo((4000 - 562.5) / 2);
    expect(fuellen(0, 0, 100, 100)).toEqual([0, 0, 0, 0]);
  });

  it('wandert mit Zoom und Versatz, ohne den Rand zu verlassen', () => {
    const [sx, sy, sw, sh] = fuellen(1600, 900, 1600, 900, 1.25, 1, -1);
    expect(sw).toBe(1280);
    expect(sh).toBe(720);
    expect(sx + sw).toBeCloseTo(1600);
    expect(sy).toBe(0);
  });
});
