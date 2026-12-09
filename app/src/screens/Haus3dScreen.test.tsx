/**
 * Das 3D-Haus auf iPhone und iPad (Punkt 782) - die Karte, die den
 * Browser öffnet.
 *
 * Geprüft wird, was jemand am Telefon erlebt: Der Knopf geht erst, wenn
 * der Hub die Seite wirklich hergibt, und wenn nicht, steht da warum.
 * Ein Knopf, der Safari mit «Not Found» öffnet, wäre der Fehler, gegen
 * den diese Karte gebaut ist.
 */
import React from 'react';
import { Linking, Text } from 'react-native';
import { ReactTestRenderer, act, create } from 'react-test-renderer';

import { HubSettings } from '../api/types';
import { hausAdresse } from '../lib/haus3d';
import { Haus3dScreen } from './Haus3dScreen';

// Die Symbolschrift zieht das halbe Expo-Font-Paket nach; hier zählt
// der Weg durch die Karte, nicht der Würfel davor.
jest.mock('@expo/vector-icons', () => ({ Ionicons: () => null }));

const settings = { url: 'http://hub.local:8123', token: 't-stefan' } as HubSettings;

const texte = (baum: ReactTestRenderer): string =>
  baum.root
    .findAllByType(Text)
    .map((knoten) => [knoten.props.children].flat().join(''))
    .join(' | ');

const knopf = (baum: ReactTestRenderer, label: string) =>
  baum.root.findAll(
    (k) => k.props.accessibilityLabel === label && typeof k.props.onPress === 'function'
  )[0]?.props as { onPress: () => void; disabled?: boolean } | undefined;

const OEFFNEN = '3D-Haus im Browser öffnen';

const holen = jest.fn();
const echtesFetch = global.fetch;
let openURL: jest.SpyInstance;

const antwort = (status: number, koerper: unknown = {}) => ({
  status,
  json: async () => koerper,
});

beforeEach(() => {
  holen.mockReset();
  global.fetch = holen as unknown as typeof fetch;
  openURL = jest.spyOn(Linking, 'openURL').mockResolvedValue(true);
});

afterEach(() => {
  global.fetch = echtesFetch;
  openURL.mockRestore();
});

async function zeigen(): Promise<ReactTestRenderer> {
  let baum!: ReactTestRenderer;
  await act(async () => {
    baum = create(<Haus3dScreen settings={settings} />);
  });
  return baum;
}

describe('Haus3dScreen (nativ)', () => {
  it('hält den Knopf zu, bis der Hub geantwortet hat - und öffnet dann den Browser', async () => {
    let antworte!: (wert: unknown) => void;
    holen.mockReturnValue(
      new Promise((gut) => {
        antworte = gut;
      })
    );
    const baum = await zeigen();

    // Die Frage läuft noch: Der Knopf ist da, aber er tut nichts.
    expect(holen).toHaveBeenCalledTimes(1);
    expect(holen.mock.calls[0][0]).toBe('http://hub.local:8123/api/haus3d/stand');
    expect(knopf(baum, OEFFNEN)?.disabled).toBe(true);
    await act(async () => knopf(baum, OEFFNEN)?.onPress());
    expect(openURL).not.toHaveBeenCalled();

    await act(async () => antworte(antwort(200)));

    expect(knopf(baum, OEFFNEN)?.disabled).toBe(false);
    await act(async () => knopf(baum, OEFFNEN)?.onPress());
    expect(openURL).toHaveBeenCalledTimes(1);
    // Der Zugang im Fragment, nie in der Abfrage.
    const adresse = String(openURL.mock.calls[0][0]);
    expect(adresse).toBe(hausAdresse(settings));
    expect(adresse.split('#')[0]).toBe('http://hub.local:8123/haus3d/');
  });

  it('sagt ehrlich, dass das Haus im Browser öffnet und was es ist', async () => {
    holen.mockResolvedValue(antwort(200));
    const baum = await zeigen();
    const text = texte(baum);
    expect(text).toContain('im Browser, nicht in der App');
    // Dieselben Sätze wie im Hilfeblatt (lib/seitenhilfe.ts).
    expect(text).toContain('NeonPlan 3D');
    expect(text).toContain('«Home Assistant»');
    expect(text).toContain('PC oder Tablet');
  });

  it('bleibt zu, wenn der Hub die Seite noch nicht kennt, und sagt es', async () => {
    holen.mockResolvedValue(antwort(404, { detail: 'Not Found' }));
    const baum = await zeigen();
    expect(texte(baum)).toContain('Der Hub muss zuerst aktualisiert werden.');
    expect(knopf(baum, OEFFNEN)?.disabled).toBe(true);
    await act(async () => knopf(baum, OEFFNEN)?.onPress());
    expect(openURL).not.toHaveBeenCalled();
  });

  it('zeigt den Satz des Hubs, wenn er ablehnt', async () => {
    holen.mockResolvedValue(antwort(403, { detail: 'Gäste sehen das 3D-Haus nicht.' }));
    const baum = await zeigen();
    expect(texte(baum)).toContain('Gäste sehen das 3D-Haus nicht.');
    expect(knopf(baum, OEFFNEN)?.disabled).toBe(true);
  });

  it('meldet einen Hub, der nicht antwortet, und fragt auf Wunsch noch einmal', async () => {
    holen.mockRejectedValueOnce(new TypeError('Network request failed'));
    const baum = await zeigen();
    expect(texte(baum)).toContain('Hub nicht erreichbar.');
    expect(knopf(baum, OEFFNEN)?.disabled).toBe(true);

    // Inzwischen ist das WLAN wieder da.
    holen.mockResolvedValue(antwort(200));
    const nochmal = baum.root.findAll(
      (k) => k.props.accessibilityRole === 'button' && typeof k.props.onPress === 'function'
    )[0].props as { onPress: () => void };
    await act(async () => nochmal.onPress());
    expect(holen).toHaveBeenCalledTimes(2);
    expect(texte(baum)).not.toContain('Hub nicht erreichbar.');
    expect(knopf(baum, OEFFNEN)?.disabled).toBe(false);
  });

  it('sagt es, wenn sich der Browser nicht öffnen lässt', async () => {
    holen.mockResolvedValue(antwort(200));
    openURL.mockRejectedValue(new Error('kein Browser'));
    const baum = await zeigen();
    await act(async () => knopf(baum, OEFFNEN)?.onPress());
    expect(texte(baum)).toContain('Der Browser liess sich nicht öffnen.');
  });
});
