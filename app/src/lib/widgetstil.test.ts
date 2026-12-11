import { readFileSync } from 'fs';
import { join } from 'path';

import { WidgetButton } from './widgetButtons';
import {
  SYMBOLWAHL,
  ionicon,
  iosHauptfassung,
  mitStil,
  stilAnwenden,
  stilLoeschen,
  stilSetzen,
  symbolwahlFuer,
} from './widgetstil';

const knopf: WidgetButton = {
  key: 'entity:nuki.wohnung',
  title: 'Smart Lock Pro',
  symbol: 'key.fill',
  url: 'homepilot://entity/nuki.wohnung',
};

describe('stilAnwenden', () => {
  it('nimmt den eigenen Namen und das eigene Symbol', () => {
    // Der gemeldete Fall: «Smart Lock Pro» neben «Haustüre», beide mit
    // demselben Schlüssel - und keine Auskunft, welches die Wohnungstüre
    // ist.
    const eigen = stilAnwenden(knopf, { name: 'Wohnung', symbol: 'house.fill' });
    expect(eigen.title).toBe('Wohnung');
    expect(eigen.symbol).toBe('house.fill');
  });

  it('lässt ungesetztes beim Gerät', () => {
    expect(stilAnwenden(knopf, { name: 'Wohnung' }).symbol).toBe('key.fill');
    expect(stilAnwenden(knopf, { symbol: 'house.fill' }).title).toBe('Smart Lock Pro');
    expect(stilAnwenden(knopf, undefined)).toBe(knopf);
    expect(stilAnwenden(knopf, {})).toBe(knopf);
  });

  it('kürzt den eigenen Namen wie jeden anderen', () => {
    // Im Widget ist die Zeile schmal - ein Name, der dort abgeschnitten
    // wird, hilft niemandem mehr als einer, der von Anfang an passt.
    expect(stilAnwenden(knopf, { name: 'Wohnungstüre unten links' }).title).toBe(
      'Wohnungstüre…'
    );
  });

  it('behandelt Leerzeichen wie nichts', () => {
    expect(stilAnwenden(knopf, { name: '   ' }).title).toBe('Smart Lock Pro');
  });
});

describe('mitStil', () => {
  it('legt die Stile über die ganze Liste', () => {
    const zweiter: WidgetButton = { ...knopf, key: 'scene:kino', title: 'Kino' };
    const liste = mitStil([knopf, zweiter], {
      'scene:kino': { symbol: 'film.fill' },
    });
    expect(liste[0]).toBe(knopf);
    expect(liste[1].symbol).toBe('film.fill');
  });

  it('kommt ohne Stile aus', () => {
    const liste = [knopf];
    expect(mitStil(liste, undefined)).toBe(liste);
  });
});

describe('stilSetzen', () => {
  it('merkt sich, was gesetzt wurde', () => {
    expect(stilSetzen({}, 'scene:kino', { name: 'Film' })).toEqual({
      'scene:kino': { name: 'Film' },
    });
  });

  it('ergänzt, statt das andere zu verlieren', () => {
    const stile = stilSetzen({ 'scene:kino': { name: 'Film' } }, 'scene:kino', {
      symbol: 'film.fill',
    });
    expect(stile['scene:kino']).toEqual({ name: 'Film', symbol: 'film.fill' });
  });

  it('räumt den Eintrag weg, wenn nichts Eigenes bleibt', () => {
    // Sonst sammelte die Einstellung leere Hüllen von Geräten, die es
    // längst nicht mehr gibt.
    const stile = stilSetzen({ 'scene:kino': { name: 'Film' } }, 'scene:kino', {
      name: '',
    });
    expect(stile).toEqual({});
  });

  it('lässt die anderen Knöpfe in Ruhe', () => {
    const stile = stilSetzen({ 'scene:kino': { name: 'Film' } }, 'door', {
      name: 'Wohnung',
    });
    expect(stile['scene:kino']).toEqual({ name: 'Film' });
  });
});

describe('stilLoeschen', () => {
  it('nimmt alles Eigene zurück', () => {
    expect(stilLoeschen({ door: { name: 'Wohnung' } }, 'door')).toEqual({});
    expect(stilLoeschen(undefined, 'door')).toEqual({});
  });
});

describe('ionicon', () => {
  it('kennt jedes Symbol aus der Wahl', () => {
    for (const eintrag of SYMBOLWAHL) {
      expect(ionicon(eintrag.sf)).toBe(eintrag.ionicon);
    }
  });

  it('findet auch für die Symbole der Gerätearten eines', () => {
    // resolveButton vergibt mehr Symbole, als zur Wahl stehen - ein
    // Knopf ohne Bild sähe in der Liste aus wie ein Fehler.
    expect(ionicon('lightbulb.fill')).toBe('bulb');
    expect(ionicon('lock.shield.fill')).toBe('key');
    expect(ionicon('square.grid.2x2.fill')).toBe('ellipse-outline');
  });
});

describe('die Symbolwahl', () => {
  // Gewünscht: «Füge hier noch Icons für PlayStation und Nintendo
  // Switch hinzu und zusätzlich noch weitere.»
  it('führt PlayStation, Nintendo Switch und den Beamer', () => {
    const woerter = SYMBOLWAHL.map((eintrag) => eintrag.wort);
    expect(woerter).toEqual(expect.arrayContaining(['PlayStation', 'Nintendo Switch', 'Spielen', 'Beamer']));
    expect(SYMBOLWAHL.find((e) => e.wort === 'PlayStation')?.sf).toBe('playstation.logo');
  });

  it('nennt kein Symbol und kein Wort zweimal', () => {
    const einmal = (werte: string[]) => new Set(werte).size === werte.length;
    expect(einmal(SYMBOLWAHL.map((e) => e.sf))).toBe(true);
    expect(einmal(SYMBOLWAHL.map((e) => e.wort))).toBe(true);
  });

  it('zeichnet jedes mit einem Zeichen, das die App wirklich hat', () => {
    // Die Namen sind Zeichenketten - ein Tippfehler fiele erst als
    // Fragezeichen auf dem Bildschirm auf.
    // Die Zeichentafeln selbst, nicht das Paket: Das lädt Schriften nach,
    // und die gibt es im Prüfstand nicht.
    const tafel = (name: string): Record<string, number> =>
      JSON.parse(
        readFileSync(
          join(
            __dirname,
            '../../node_modules/@expo/vector-icons/build/vendor/react-native-vector-icons/glyphmaps',
            `${name}.json`
          ),
          'utf8'
        )
      );
    const ion = tafel('Ionicons');
    const material = tafel('MaterialCommunityIcons');
    for (const eintrag of SYMBOLWAHL) {
      const mdi = eintrag.ionicon.startsWith('mdi:');
      const satz = mdi ? material : ion;
      const name = mdi ? eintrag.ionicon.slice(4) : eintrag.ionicon;
      expect(`${eintrag.ionicon}: ${name in satz}`).toBe(`${eintrag.ionicon}: true`);
    }
  });

  it('nennt nur Zeichen, die es bei Apple gibt - und weiss, ab welchem iOS', () => {
    // Apples Liste, wie sie dem Projekt beiliegt: je Fassung der SF
    // Symbols ein Abschnitt mit «iOS vX+» und den Namen darunter. Ein
    // falscher Name oder eine zu frühe Fassung wäre im Widget ein
    // leerer Knopf - und das sähe man erst auf dem Homescreen.
    const zeilen = readFileSync(
      join(__dirname, '../../node_modules/sf-symbols-typescript/dist/index.d.ts'),
      'utf8'
    ).split('\n');
    const seit = new Map<string, number>();
    let ios: number | null = null;
    let neuerAbschnitt = false;
    for (const zeile of zeilen) {
      if (/@name SF Symbols [\d.]+/.test(zeile)) neuerAbschnitt = true;
      const fassung = zeile.match(/iOS v([\d.]+)\+/);
      if (fassung && neuerAbschnitt) {
        ios = parseFloat(fassung[1]);
        neuerAbschnitt = false;
      }
      const name = zeile.match(/^\s*\| '([^']+)'/);
      if (name && ios !== null && !seit.has(name[1])) seit.set(name[1], ios);
    }
    expect(seit.size).toBeGreaterThan(3000);
    // Das Widget verlangt iOS 16.1; alles bis 16.1 ist also immer da.
    const IMMER_DA = 16.1;
    for (const eintrag of SYMBOLWAHL) {
      const gibtEsSeit = seit.get(eintrag.sf);
      expect(`${eintrag.sf}: ${gibtEsSeit === undefined ? 'fehlt' : 'bekannt'}`).toBe(`${eintrag.sf}: bekannt`);
      const zugesagt = eintrag.ab ?? IMMER_DA;
      expect(`${eintrag.sf}: ${(gibtEsSeit as number) <= zugesagt}`).toBe(`${eintrag.sf}: true`);
    }
  });

  it('bietet auf einem älteren iPhone nicht an, was dessen iOS nicht zeichnen kann', () => {
    const switchDabei = (liste: typeof SYMBOLWAHL) => liste.some((e) => e.wort === 'Nintendo Switch');
    expect(switchDabei(symbolwahlFuer(16))).toBe(false);
    expect(switchDabei(symbolwahlFuer(17))).toBe(false);
    expect(switchDabei(symbolwahlFuer(18))).toBe(true);
    expect(switchDabei(symbolwahlFuer(26))).toBe(true);
    // Die PlayStation gibt es seit iOS 16 - dem Ältesten, was das Widget verlangt.
    expect(symbolwahlFuer(16).some((e) => e.wort === 'PlayStation')).toBe(true);
    // Im Browser und auf Android zeichnet die App selbst: alle.
    expect(symbolwahlFuer(null)).toHaveLength(SYMBOLWAHL.length);
  });

  it('liest die iOS-Fassung, wie das Telefon sie nennt', () => {
    expect(iosHauptfassung('ios', '26.1')).toBe(26);
    expect(iosHauptfassung('ios', '17.6.1')).toBe(17);
    expect(iosHauptfassung('android', 35)).toBeNull();
    expect(iosHauptfassung('web', undefined)).toBeNull();
    expect(iosHauptfassung('ios', undefined)).toBeNull();
  });
});
