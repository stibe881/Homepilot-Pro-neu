import fs from 'fs';
import path from 'path';

import { reiterOrdnungMerken } from './reiterordnung';
import { sichtbareBereiche } from '../components/Rail';

jest.mock('@expo/vector-icons', () => ({ Ionicons: () => null }));

describe('die Reihenfolge der Reiter beim Speichern (Punkt 782)', () => {
  it('Wer am Telefon die Reiter ordnet, behält die Stelle des 3D-Hauses aus der am iPad gezogenen Reihenfolge', () => {
    // Am iPad hat die Person das 3D-Haus an die zweite Stelle gezogen.
    const amIpad = ['start', 'haus3d', 'home', 'light', 'covers', 'family', 'beamer', 'settings'];
    // Am Telefon ist es ein Punkt in den Einstellungen und kein Reiter:
    // Das Blatt zeigt es nicht, und die Person legt «Licht» vor «Räume».
    const amTelefon = ['start', 'light', 'home', 'covers', 'family', 'beamer', 'settings'];
    expect(reiterOrdnungMerken(amIpad, amTelefon)).toEqual([
      'start',
      'haus3d',
      'light',
      'home',
      'covers',
      'family',
      'beamer',
      'settings',
    ]);
  });

  it('Ohne gespeicherte Reihenfolge gilt die gezogene so, wie sie ist', () => {
    const gezogen = ['light', 'start', 'home', 'settings'];
    expect(reiterOrdnungMerken(undefined, gezogen)).toEqual(gezogen);
    expect(reiterOrdnungMerken(null, gezogen)).toEqual(gezogen);
    expect(reiterOrdnungMerken([], gezogen)).toEqual(gezogen);
  });

  it('Eine Kennung, die auf diesem Gerät fehlt, bleibt hinter ihrem bisherigen Vorgänger stehen, auch wenn der Vorgänger verschoben wurde', () => {
    // «haus3d» stand hinter «home». Wer «home» ganz nach vorn zieht, nimmt
    // das Haus mit - es hängt an seinem Vorgänger, nicht an der Zahl.
    const gespeichert = ['start', 'home', 'haus3d', 'light', 'settings'];
    expect(reiterOrdnungMerken(gespeichert, ['home', 'start', 'light', 'settings'])).toEqual([
      'home',
      'haus3d',
      'start',
      'light',
      'settings',
    ]);
  });

  it('Eine Kennung ganz vorn bleibt ganz vorn', () => {
    expect(reiterOrdnungMerken(['haus3d', 'start', 'home'], ['home', 'start'])).toEqual([
      'haus3d',
      'home',
      'start',
    ]);
  });

  it('Mehrere unsichtbare hintereinander behalten ihre Reihenfolge', () => {
    // Kameras und 3D-Haus fehlen beide, und beide standen hinter «family».
    const gespeichert = ['start', 'family', 'cameras', 'haus3d', 'beamer', 'settings'];
    expect(reiterOrdnungMerken(gespeichert, ['family', 'start', 'beamer', 'settings'])).toEqual([
      'family',
      'cameras',
      'haus3d',
      'start',
      'beamer',
      'settings',
    ]);
  });

  it('Wer das Haus für sich ausgeblendet hat und ordnet, verliert seine Stelle nicht', () => {
    // «3D-Haus anzeigen» aus: Das Blatt zeigt den Reiter nicht, wie am Telefon.
    const gespeichert = ['start', 'haus3d', 'home', 'settings'];
    expect(reiterOrdnungMerken(gespeichert, ['home', 'start', 'settings'])).toEqual([
      'home',
      'start',
      'haus3d',
      'settings',
    ]);
  });

  it('Ändert nichts, wenn alles sichtbar ist - die gezogene Liste ist dann die ganze', () => {
    const gespeichert = ['start', 'home', 'settings'];
    expect(reiterOrdnungMerken(gespeichert, ['home', 'settings', 'start'])).toEqual([
      'home',
      'settings',
      'start',
    ]);
  });

  it('Nimmt einen Reiter auf, den die gespeicherte Reihenfolge noch nicht kennt', () => {
    // Die erste Kamera kommt nach dem Ordnen dazu: Wer wieder ordnet, sieht
    // sie und legt sie ab - das gilt.
    expect(reiterOrdnungMerken(['start', 'settings'], ['start', 'cameras', 'settings'])).toEqual([
      'start',
      'cameras',
      'settings',
    ]);
  });

  it('Lässt die Eingaben unberührt und zählt doppelte Kennungen nur einmal', () => {
    const gespeichert = ['start', 'haus3d', 'haus3d', 'home'];
    const gezogen = ['home', 'start'];
    expect(reiterOrdnungMerken(gespeichert, gezogen)).toEqual(['home', 'start', 'haus3d']);
    expect(gespeichert).toEqual(['start', 'haus3d', 'haus3d', 'home']);
    expect(gezogen).toEqual(['home', 'start']);
  });

  it('Gespeichert und wieder gelesen ergibt am iPad dieselbe Stelle (zusammen mit der Leiste)', () => {
    // Das ganze Stück: Telefon ordnet, iPad liest. Das 3D-Haus steht dort
    // weiter an zweiter Stelle und nicht vor den Einstellungen.
    const amIpad = ['start', 'haus3d', 'home', 'light', 'covers', 'family', 'beamer', 'settings'];
    const amTelefon = sichtbareBereiche([], ['cameras', 'haus3d'], amIpad);
    const gezogen = [amTelefon[0], amTelefon[2], amTelefon[1], ...amTelefon.slice(3)];
    const gespeichert = reiterOrdnungMerken(amIpad, gezogen);
    expect(sichtbareBereiche([], ['cameras'], gespeichert)).toEqual([
      'start',
      'haus3d',
      'light',
      'home',
      'covers',
      'family',
      'beamer',
      'settings',
    ]);
  });
});

describe('wo die Startseite die gezogene Reihenfolge speichert (Quelltext-Prüfung)', () => {
  it('führt sie mit dem zusammen, was auf diesem Gerät nicht zu sehen ist, statt sie einfach abzulegen', () => {
    // Die reine Funktion oben hilft nur, wenn die Startseite sie auch
    // aufruft: Ohne sie speicherte das Blatt «Reiter ordnen» am Telefon
    // wieder nur, was es zeigte, und das 3D-Haus am iPad verlöre seine
    // Stelle. Die Startseite zu zeichnen verlangt den halben Hub, deshalb
    // wird die Stelle im Quelltext gelesen (wie bei TvRemote.test.tsx).
    // Seit Punkt 268 steht sie im Bereich «Konto», nicht mehr im
    // Bildschirm selbst.
    const quelle = fs.readFileSync(
      path.join(__dirname, '..', 'screens', 'dashboard', 'Kontobereich.tsx'),
      'utf8'
    );
    expect(quelle).toMatch(
      /onReiterOrder=\{\(keys\) =>\s*setReiterOrder\(reiterOrdnungMerken\(eigenePrefs\.reiterOrder, keys\)\)\s*\}/
    );
  });
});
