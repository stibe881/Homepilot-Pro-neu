import fs from 'fs';
import path from 'path';

import { SECTION_LABEL, type Section } from './bereiche';
import {
  SEITENHILFE,
  alsGezeigtVermerken,
  hilfeFuer,
  hilfeGehtVonSelbstAuf,
  knopfWort,
  nochNieGezeigt,
} from './seitenhilfe';

describe('seitenhilfe', () => {
  it('kennt jede Seite, die einen eigenen Menüpunkt hat', () => {
    // Wer auf einer Seite steht und das Fragezeichen sucht, soll es
    // finden. Die Liste hier ist die Zusage: Kommt ein Bereich dazu,
    // fällt dieser Test um, bis er seine zwei Sätze hat.
    const erwartet: Section[] = [
      'start',
      'home',
      'settings',
      'devices',
      'alarm',
      'automations',
      'besuch',
      'personen',
      'users',
      'account',
      'connection',
      'system',
      'energy',
      'speakers',
      'activity',
      'widgets',
      'family',
      'haus3d',
    ];
    for (const bereich of erwartet) {
      expect(hilfeFuer(bereich)).not.toBeNull();
    }
  });

  it('führt nur zu Bereichen, die es gibt', () => {
    // Ein Ziel, das keinen Bereich trifft, ist ein Knopf, der nichts
    // tut - und zwar in dem Moment, in dem jemand nicht weiterweiss.
    for (const hilfe of Object.values(SEITENHILFE)) {
      for (const punkt of hilfe!.punkte) {
        if (!punkt.ziel) continue;
        expect(SECTION_LABEL[punkt.ziel]).toBeTruthy();
      }
    }
  });

  it('sagt in einem Satz, wofür die Seite da ist', () => {
    for (const [bereich, hilfe] of Object.entries(SEITENHILFE)) {
      expect(hilfe!.wofuer.length).toBeGreaterThan(20);
      // Ein Blatt ohne Punkte wäre eine Überschrift, keine Hilfe.
      expect(hilfe!.punkte.length).toBeGreaterThan(0);
      expect(bereich).toBeTruthy();
    }
  });

  it('sagt beim 3D-Haus, dass die Oberfläche fremd ist und wie sie die Dinge nennt (Punkt 782)', () => {
    // Die Oberfläche spricht von «Home Assistant» und «Bereichen» und
    // lässt sich nicht umschreiben. Wer das nicht vorher gelesen hat,
    // hält es für einen Fehler - oder für eine fremde App.
    const hilfe = hilfeFuer('haus3d');
    const text = (hilfe?.punkte ?? []).map((punkt) => punkt.text).join(' ');
    expect(hilfe?.punkte).toHaveLength(3);
    expect(text).toContain('NeonPlan 3D');
    expect(text).toContain('«Home Assistant»');
    expect(text).toContain('«Bereich»');
    expect(text).toContain('PC oder Tablet');
    // Schweizer Schreibweise, wie überall in der App.
    expect(`${hilfe?.wofuer} ${text}`).not.toContain('ß');
  });

  it('behauptet nicht, mit «Home Assistant» sei immer HomePilot gemeint (Punkt 782)', () => {
    // Die Oberfläche verweist an einigen Stellen auf Einstellungen von Home
    // Assistant (Standort, Energie-Dashboard, Sprachassistent), die es in
    // HomePilot nicht gibt. «Immer» schickte jemanden dorthin suchen.
    const text = (hilfeFuer('haus3d')?.punkte ?? []).map((punkt) => punkt.text).join(' ');
    expect(text).not.toMatch(/\bimmer\b/i);
    expect(text).toContain('Gemeint ist dein HomePilot');
    expect(text).toMatch(/Einstellungen von Home Assistant .* gibt es hier nicht/);
  });

  it('beschriftet den Knopf mit dem Namen des Ziels', () => {
    expect(knopfWort({ text: 'x', ziel: 'devices' })).toBe('Zu Geräte');
    expect(knopfWort({ text: 'x', ziel: 'users', knopf: 'Zu den Benutzern' })).toBe(
      'Zu den Benutzern'
    );
    // Ohne Ziel gibt es keinen Knopf - und also auch keine Beschriftung.
    expect(knopfWort({ text: 'x' })).toBe('');
  });

  describe('automatisches Zeigen (Punkt 672)', () => {
    it('ist beim allerersten Besuch noch nie gezeigt worden', () => {
      expect(nochNieGezeigt(undefined, 'devices')).toBe(true);
      expect(nochNieGezeigt([], 'devices')).toBe(true);
      expect(nochNieGezeigt(['home'], 'devices')).toBe(true);
    });

    it('gilt nach dem Vermerken als gezeigt', () => {
      expect(nochNieGezeigt(['devices'], 'devices')).toBe(false);
    });

    it('vermerkt einen Bereich, ohne die anderen zu verlieren', () => {
      expect(alsGezeigtVermerken(['home'], 'devices')).toEqual(['home', 'devices']);
      expect(alsGezeigtVermerken(undefined, 'devices')).toEqual(['devices']);
    });

    it('trägt einen Bereich nicht doppelt ein', () => {
      expect(alsGezeigtVermerken(['devices'], 'devices')).toEqual(['devices']);
    });
  });

  describe('geht von selbst auf - aber nicht für einen Bereich, den man gleich verlässt (Punkt 782)', () => {
    it('geht beim ersten Besuch eines Bereichs mit Hilfe auf', () => {
      expect(hilfeGehtVonSelbstAuf('devices', ['home'], false)).toBe(true);
      expect(hilfeGehtVonSelbstAuf('haus3d', undefined, false)).toBe(true);
    });

    it('geht nicht noch einmal auf, wenn sie schon gezeigt wurde', () => {
      expect(hilfeGehtVonSelbstAuf('devices', ['devices'], false)).toBe(false);
    });

    it('geht für einen Bereich ohne Hilfe nie auf', () => {
      expect(hilfeFuer('light')).toBeNull();
      expect(hilfeGehtVonSelbstAuf('light', [], false)).toBe(false);
    });

    it('bleibt zu, wenn die App den Bereich im selben Augenblick verlässt', () => {
      // Der Fall: Livia hat das 3D-Haus ausgeblendet, ihr Gerät macht mit
      // «Mit dem 3D-Haus öffnen» im Haus auf, und die persönlichen
      // Einstellungen treffen ein. Die Hilfe zum Haus ist für sie nie
      // gezeigt worden - sie darf trotzdem nicht aufgehen und nicht als
      // gesehen vermerkt werden, denn im nächsten Schritt steht sie auf
      // der Startseite, und das Blatt zeigte dort die falsche Hilfe.
      expect(hilfeGehtVonSelbstAuf('haus3d', ['start'], true)).toBe(false);
      // Wer sie nie gesehen hat, soll sie auch später noch bekommen,
      // wenn er das Haus wieder einblendet.
      expect(nochNieGezeigt(['start'], 'haus3d')).toBe(true);
    });

    it('fragt auf der Startseite der App erst, nachdem sie weiss, ob die App ausweicht', () => {
      // Die Wirkung in DashboardScreen.tsx kennt `hausAus` erst weiter
      // unten - stünde sie darüber, könnte sie die Antwort nicht
      // abwarten (und der Übersetzer lehnte die Abhängigkeit ab). Das
      // hier hält fest, dass sie sich nicht wieder nach oben verirrt und
      // dass sie die Frage überhaupt stellt.
      const quelle = fs.readFileSync(
        path.join(__dirname, '..', 'screens', 'DashboardScreen.tsx'),
        'utf-8'
      );
      const ausweichen = quelle.indexOf('const hausAus = hausAusweg(');
      const frage = quelle.indexOf('hilfeGehtVonSelbstAuf(section');
      expect(ausweichen).toBeGreaterThan(0);
      expect(frage).toBeGreaterThan(ausweichen);
      expect(quelle.slice(frage, frage + 120)).toContain('hausAus !== null');
    });
  });
});
