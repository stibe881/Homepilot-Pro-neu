/**
 * Das 3D-Haus im Rahmen bleibt stehen (Punkt 782) - und hängt wirklich
 * an der Startseite.
 *
 * Der Fall: Die Oberfläche im Rahmen speichert eine Änderung erst 700 ms
 * später und einen Namen erst, wenn man das Feld verlässt. Wer den Reiter
 * wechselte, hängte ihr den Rahmen aus, und die Änderung war weg. Die
 * reinen Regeln dazu (`rahmenBleibt`, `hausBesucht`) sind in
 * lib/haus3d.test.ts gedeckt - was dort nicht stand, war die
 * **Verdrahtung**: dass der Rahmen ausserhalb des Abschnitts hängt, dass
 * er verborgen liegt statt aus dem Baum zu fallen, dass `aktiv` ihn
 * erreicht, dass der Zugang den Besuch begrenzt. Bei fünf Eingriffen
 * daran in einer Kopie blieb die ganze Prüfung grün.
 *
 * Zwei Teile:
 *
 * 1. Der Baustein selbst (`Haus3dBleibt`), mit einem Haus, das nur zählt,
 *    wie oft es eingehängt wird. Dass es **nicht** ausgehängt wird, ist
 *    die ganze Aussage.
 * 2. Die Stelle in DashboardScreen.tsx, an der er hängt - als
 *    Quelltext-Prüfung (wie bei TvRemote.test.tsx): Die Startseite zu
 *    zeichnen verlangt den halben Hub.
 */
import fs from 'fs';
import path from 'path';
import React from 'react';
import { View } from 'react-native';
import { ReactTestRenderer, act, create } from 'react-test-renderer';

import { HubSettings } from '../../api/types';
import type { ConnectionStatus } from '../../hooks/useHub';
import type { HausOrt } from '../../lib/haus3d';
import { Haus3dBleibt } from './Haus3dBleibt';

jest.mock('@expo/vector-icons', () => ({ Ionicons: () => null }));

// Das Haus: zählt nur Einhängen und Aushängen und reicht weiter, was es
// bekommen hat. Ob es im Browser einen Rahmen oder eine Karte zeichnet,
// ist hier nicht die Frage (Haus3dScreen.web.test.tsx).
const mockEingehaengt = jest.fn();
const mockAusgehaengt = jest.fn();
const mockAngekommen = jest.fn();
let mockReisst = false;
jest.mock('../Haus3dScreen', () => {
  const R = jest.requireActual('react');
  return {
    Haus3dScreen: (props: Record<string, unknown>) => {
      mockAngekommen(props);
      R.useEffect(() => {
        mockEingehaengt();
        return () => mockAusgehaengt();
      }, []);
      if (mockReisst) throw new Error('Das Haus reisst');
      return R.createElement('haus-stand', props);
    },
  };
});

const zugang = (token: string) => ({ url: 'http://hub.local:8123', token }) as HubSettings;

interface Lage {
  imRahmen?: boolean;
  ort?: HausOrt;
  aktiv?: boolean;
  token?: string;
  verbindung?: ConnectionStatus;
  bekannt?: boolean;
}

const onBeruehrt = jest.fn();
const onFehler = jest.fn();

function haus(lage: Lage = {}) {
  return (
    <Haus3dBleibt
      imRahmen={lage.imRahmen ?? true}
      ort={lage.ort === undefined ? 'reiter' : lage.ort}
      aktiv={lage.aktiv ?? false}
      settings={zugang(lage.token ?? 't-stefan')}
      verbindung={lage.verbindung ?? 'connected'}
      bekannt={lage.bekannt ?? true}
      onBeruehrt={onBeruehrt}
      onFehler={onFehler}
    />
  );
}

async function zeigen(lage: Lage = {}): Promise<ReactTestRenderer> {
  let baum!: ReactTestRenderer;
  await act(async () => {
    baum = create(haus(lage));
  });
  return baum;
}

async function weiter(baum: ReactTestRenderer, lage: Lage = {}) {
  await act(async () => {
    baum.update(haus(lage));
  });
}

const staende = (baum: ReactTestRenderer) => baum.root.findAllByType('haus-stand' as never);

/** Liegt der Rahmen verborgen (`display: none`) oder steht er? */
function verborgen(baum: ReactTestRenderer): boolean {
  // Die erste View im Baum ist die Hülle, die der Baustein selbst setzt.
  const [huelle] = baum.root.findAllByType(View);
  return JSON.stringify(huelle.props.style ?? null).includes('"display":"none"');
}

beforeEach(() => {
  mockEingehaengt.mockClear();
  mockAusgehaengt.mockClear();
  mockAngekommen.mockClear();
  onBeruehrt.mockClear();
  onFehler.mockClear();
  mockReisst = false;
});

describe('Haus3dBleibt: der Rahmen um das 3D-Haus bleibt stehen', () => {
  it('steht vor dem ersten Besuch nicht - wer das Haus nie ansieht, trägt keine 3D-Seite im Hintergrund', async () => {
    const baum = await zeigen({ aktiv: false });
    expect(staende(baum)).toHaveLength(0);
    expect(mockEingehaengt).not.toHaveBeenCalled();
  });

  it('steht, sobald der Reiter aufgeht, und bekommt alles mit, was er braucht', async () => {
    const baum = await zeigen({ aktiv: true, verbindung: 'connecting', bekannt: false });
    expect(staende(baum)).toHaveLength(1);
    const [angaben] = mockAngekommen.mock.calls.at(-1)!;
    expect(angaben.aktiv).toBe(true);
    expect(angaben.settings.token).toBe('t-stefan');
    expect(angaben.verbindung).toBe('connecting');
    expect(angaben.bekannt).toBe(false);
    expect(angaben.onBeruehrt).toBe(onBeruehrt);
    expect(verborgen(baum)).toBe(false);
  });

  it('fällt beim Verlassen des Reiters nicht aus dem Baum - es liegt verborgen da und weiss, dass es verlassen ist', async () => {
    const baum = await zeigen({ aktiv: true });
    await weiter(baum, { aktiv: false });
    // Derselbe Rahmen, kein Aushängen: Sonst ginge verloren, was die
    // Oberfläche noch nicht gesendet hat.
    expect(staende(baum)).toHaveLength(1);
    expect(mockAusgehaengt).not.toHaveBeenCalled();
    expect(mockAngekommen.mock.calls.at(-1)![0].aktiv).toBe(false);
    expect(verborgen(baum)).toBe(true);
  });

  it('steht beim Zurückkommen wie verlassen - derselbe Rahmen, ohne neu einzuhängen', async () => {
    const baum = await zeigen({ aktiv: true });
    await weiter(baum, { aktiv: false });
    await weiter(baum, { aktiv: true });
    expect(mockEingehaengt).toHaveBeenCalledTimes(1);
    expect(mockAusgehaengt).not.toHaveBeenCalled();
    expect(mockAngekommen.mock.calls.at(-1)![0].aktiv).toBe(true);
    expect(verborgen(baum)).toBe(false);
  });

  it('bleibt auch über mehrere Wechsel hin und her derselbe', async () => {
    const baum = await zeigen({ aktiv: true });
    for (let i = 0; i < 4; i++) {
      await weiter(baum, { aktiv: false });
      await weiter(baum, { aktiv: true });
    }
    expect(mockEingehaengt).toHaveBeenCalledTimes(1);
    expect(mockAusgehaengt).not.toHaveBeenCalled();
  });

  it('geht weg, wenn der Zugang wechselt - der Besuch der Person davor gilt der nächsten nicht', async () => {
    // Ein Benutzerwechsel am Wandtablet: Der Rahmen lüde sonst für die
    // Neue im Hintergrund, ohne dass sie je im Haus war.
    const baum = await zeigen({ aktiv: true, token: 't-stefan' });
    await weiter(baum, { aktiv: false, token: 't-stefan' });
    expect(staende(baum)).toHaveLength(1);
    mockAngekommen.mockClear();
    await weiter(baum, { aktiv: false, token: 't-lina' });
    expect(staende(baum)).toHaveLength(0);
    expect(mockAusgehaengt).toHaveBeenCalledTimes(1);
    // Und zwar im selben Bild: Hätte das Haus auch nur einmal mit dem
    // neuen Zugang gezeichnet, klopfte der Rahmen schon beim Hub an.
    expect(mockAngekommen).not.toHaveBeenCalled();
  });

  it('kommt nicht von selbst zurück, wenn der alte Zugang wiederkehrt', async () => {
    const baum = await zeigen({ aktiv: true, token: 't-stefan' });
    await weiter(baum, { aktiv: false, token: 't-stefan' });
    await weiter(baum, { aktiv: false, token: 't-lina' });
    await weiter(baum, { aktiv: false, token: 't-stefan' });
    // Besucht hat es Stefan vor dem Wechsel - der ist vergessen.
    expect(staende(baum)).toHaveLength(0);
  });

  it('gehört der neuen Person erst nach ihrem eigenen Besuch', async () => {
    const baum = await zeigen({ aktiv: true, token: 't-stefan' });
    await weiter(baum, { aktiv: false, token: 't-lina' });
    expect(staende(baum)).toHaveLength(0);
    await weiter(baum, { aktiv: true, token: 't-lina' });
    expect(staende(baum)).toHaveLength(1);
    await weiter(baum, { aktiv: false, token: 't-lina' });
    expect(staende(baum)).toHaveLength(1);
    expect(verborgen(baum)).toBe(true);
  });

  it('geht weg, wenn die Person das Haus ausblendet (ort ist null) - auch aus dem Verborgenen', async () => {
    const baum = await zeigen({ aktiv: true });
    await weiter(baum, { aktiv: false });
    expect(staende(baum)).toHaveLength(1);
    mockAngekommen.mockClear();
    await weiter(baum, { aktiv: false, ort: null });
    expect(staende(baum)).toHaveLength(0);
    // Im selben Bild weg, nicht erst eine Wirkung später.
    expect(mockAngekommen).not.toHaveBeenCalled();
    // Und kommt mit dem Wiedereinblenden nicht von selbst zurück: Erst
    // der nächste Besuch lädt es.
    await weiter(baum, { aktiv: false, ort: 'reiter' });
    expect(staende(baum)).toHaveLength(0);
  });

  it('steht dort nie, wo das Haus eine Karte ist (iPhone, iPad, fremde Herkunft)', async () => {
    const baum = await zeigen({ imRahmen: false, aktiv: true });
    expect(staende(baum)).toHaveLength(0);
    await weiter(baum, { imRahmen: false, aktiv: false });
    expect(staende(baum)).toHaveLength(0);
    expect(mockEingehaengt).not.toHaveBeenCalled();
  });

  it('hat sein eigenes Netz: Reisst das Haus, steht es im Buch des Geräts unter «3D-Haus»', async () => {
    const stumm = jest.spyOn(console, 'error').mockImplementation(() => {});
    try {
      mockReisst = true;
      const baum = await zeigen({ aktiv: true });
      expect(onFehler).toHaveBeenCalledWith('3D-Haus', 'Das Haus reisst');
      // Die Startseite ist damit nicht mitgerissen: Der Baustein zeichnet
      // weiter, nur an Stelle des Hauses steht die Meldung.
      expect(baum.toJSON()).not.toBeNull();
    } finally {
      stumm.mockRestore();
    }
  });
});

describe('Haus3dBleibt: wie DashboardScreen.tsx ihn einhängt (Quelltext-Prüfung)', () => {
  const quelle = fs.readFileSync(
    path.join(__dirname, '..', 'DashboardScreen.tsx'),
    'utf8'
  );

  /** Der Aufruf `<Haus3dBleibt … />` samt seinen Angaben. */
  const aufruf = (() => {
    const anfang = quelle.indexOf('<Haus3dBleibt');
    return anfang < 0 ? '' : quelle.slice(anfang, quelle.indexOf('/>', anfang));
  })();

  it('hängt den Baustein genau einmal ein, und zwar ohne Bedingung davor', () => {
    expect(quelle.match(/<Haus3dBleibt\b/g)).toHaveLength(1);
    // Was ihn hineinhängt, ist die Wahl des Bausteins selbst
    // (`rahmenBleibt`). Ein `&&` oder `?` davor liesse ihn zwar im Text
    // stehen und zeichnete ihn nie.
    expect(quelle).toMatch(/[}>]\s*<Haus3dBleibt\b/);
  });

  it.each([
    ['imRahmen', 'hausRahmen'],
    ['ort', 'hausPlatz'],
    ['settings', 'settings'],
    ['verbindung', 'status'],
    ['bekannt', 'eigenGeladen'],
    ['onBeruehrt', 'beruehrt'],
    ['onFehler', 'merkeAbsturz'],
  ])('gibt «%s» aus «%s» weiter', (angabe, wert) => {
    expect(aufruf).toMatch(new RegExp(`\\b${angabe}=\\{${wert}\\}`));
  });

  it('sagt dem Haus, ob sein Reiter offen ist - sonst hielte es sich immer für besucht', () => {
    expect(aufruf).toMatch(/\baktiv=\{section === 'haus3d'\}/);
  });

  it('steht hinter dem Netz des Abschnitts, nicht darin - sonst wechselte er mit dem Reiter', () => {
    // Das Netz des Abschnitts trägt `key={section}`: Was darin steht,
    // wird beim Wechsel des Reiters ausgehängt - und mit ihm der Rahmen,
    // dessen Oberfläche noch nicht fertig gespeichert hat.
    const netz = quelle.search(/<Auffangnetz\s+key=\{section\}/);
    expect(netz).toBeGreaterThan(-1);
    const netzEnde = quelle.indexOf('</Auffangnetz>', netz);
    const baustein = quelle.indexOf('<Haus3dBleibt');
    expect(baustein).toBeGreaterThan(netzEnde);
    // Und noch in der Rollfläche der Startseite.
    expect(quelle.indexOf('</ScrollView>', baustein)).toBeGreaterThan(baustein);
  });

  it('lässt den Abschnitt im Rahmen leer - das Haus steht dort schon unter ihm', () => {
    const anfang = quelle.indexOf("if (section === 'haus3d') {");
    expect(anfang).toBeGreaterThan(-1);
    const ende = quelle.indexOf('<Haus3dScreen', anfang);
    expect(ende).toBeGreaterThan(anfang);
    // Zwei Rahmen auf derselben Seite luden das Haus doppelt und stritten
    // um denselben Plan.
    expect(quelle.slice(anfang, ende)).toMatch(/if \(hausRahmen\) return null;/);
  });
});
