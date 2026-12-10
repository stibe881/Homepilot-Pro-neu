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

const UEBERGABE = 'http://hub.local:8123/api/haus3d/uebergabe';
const STAND = 'http://hub.local:8123/api/haus3d/stand';

/** Ein Hub, der den Stand bejaht und bei jeder Anfrage nach der Übergabe
 *  einen neuen Code ausstellt («code-1», «code-2» …). */
const hubMitCodes = () => {
  let nr = 0;
  holen.mockImplementation(async (adresse: string) =>
    adresse === UEBERGABE ? antwort(200, { code: `code-${++nr}`, gilt: 120 }) : antwort(200)
  );
};

/** Wie oft der Hub nach einem Code gefragt wurde. */
const codeAnfragen = () => holen.mock.calls.filter(([adresse]) => adresse === UEBERGABE).length;

/** Was im Fragment der geöffneten Adresse steht. */
const fragment = (adresse: string): unknown =>
  JSON.parse(decodeURIComponent(adresse.slice(adresse.indexOf('#zugang=') + '#zugang='.length)));

beforeEach(() => {
  holen.mockReset();
  hubMitCodes();
  global.fetch = holen as unknown as typeof fetch;
  openURL = jest.spyOn(Linking, 'openURL').mockResolvedValue(true);
});

// Die Karte ersetzt ihren Code nach über einer Minute: Bliebe sie nach dem
// Test stehen, hielte ihr Timer den Prozess fest, und ein Zugriff nach dem
// Ende des Tests liefe ausserhalb von `act`.
const offene: ReactTestRenderer[] = [];

afterEach(() => {
  act(() => {
    for (const baum of offene.splice(0)) baum.unmount();
  });
  global.fetch = echtesFetch;
  openURL.mockRestore();
  jest.useRealTimers();
});

async function zeigen(zugang: HubSettings = settings): Promise<ReactTestRenderer> {
  let baum!: ReactTestRenderer;
  await act(async () => {
    baum = create(<Haus3dScreen settings={zugang} />);
  });
  offene.push(baum);
  return baum;
}

describe('Haus3dScreen (nativ)', () => {
  it('hält den Knopf zu, bis der Hub geantwortet hat - und öffnet dann den Browser', async () => {
    let antworte!: (wert: unknown) => void;
    holen.mockReset();
    holen.mockReturnValueOnce(
      new Promise((gut) => {
        antworte = gut;
      })
    );
    hubMitCodes();
    const baum = await zeigen();

    // Die Frage läuft noch: Der Knopf ist da, aber er tut nichts.
    expect(holen).toHaveBeenCalledTimes(1);
    expect(holen.mock.calls[0][0]).toBe(STAND);
    expect(knopf(baum, OEFFNEN)?.disabled).toBe(true);
    await act(async () => knopf(baum, OEFFNEN)?.onPress());
    expect(openURL).not.toHaveBeenCalled();

    await act(async () => antworte(antwort(200)));

    expect(knopf(baum, OEFFNEN)?.disabled).toBe(false);
    await act(async () => knopf(baum, OEFFNEN)?.onPress());
    expect(openURL).toHaveBeenCalledTimes(1);
    // Der Einmal-Code im Fragment, nie in der Abfrage - und nie das Token.
    const adresse = String(openURL.mock.calls[0][0]);
    expect(adresse).toBe(hausAdresse(settings, 'code-1'));
    expect(adresse.split('#')[0]).toBe('http://hub.local:8123/haus3d/');
  });

  it('gibt dem Browser einen Einmal-Code mit und nie das Token', async () => {
    const baum = await zeigen();
    await act(async () => knopf(baum, OEFFNEN)?.onPress());
    const adresse = String(openURL.mock.calls[0][0]);
    expect(fragment(adresse)).toEqual({ url: 'http://hub.local:8123', code: 'code-1' });
    expect(adresse).not.toContain('t-stefan');
    expect(decodeURIComponent(adresse)).not.toContain('t-stefan');
    // Das Token ging nur im Kopf der Anfrage nach dem Code mit.
    const frage = holen.mock.calls.find(([a]) => a === UEBERGABE);
    expect(frage?.[1]).toMatchObject({ method: 'POST', headers: { Authorization: 'Bearer t-stefan' } });
  });

  it('öffnet im Tipp selbst, ohne etwas abzuwarten - sonst sperrt Safari das Fenster', async () => {
    const baum = await zeigen();
    let sofort = false;
    // Ein synchroner `act`: Hinge vor dem Öffnen ein `await`, wäre es hier
    // noch nicht geschehen.
    act(() => {
      knopf(baum, OEFFNEN)?.onPress();
      sofort = openURL.mock.calls.length === 1;
    });
    expect(sofort).toBe(true);
    // Der neue Code, den der Tipp anfordert, kommt erst danach an.
    await act(async () => {});
  });

  it('holt nach dem Öffnen einen neuen Code - der alte gilt nur einmal', async () => {
    const baum = await zeigen();
    await act(async () => knopf(baum, OEFFNEN)?.onPress());
    expect(codeAnfragen()).toBe(2);
    await act(async () => knopf(baum, OEFFNEN)?.onPress());
    expect(openURL).toHaveBeenCalledTimes(2);
    expect(fragment(String(openURL.mock.calls[0][0]))).toMatchObject({ code: 'code-1' });
    expect(fragment(String(openURL.mock.calls[1][0]))).toMatchObject({ code: 'code-2' });
  });

  it('ersetzt den Code von selbst, lange bevor er verfällt', async () => {
    jest.useFakeTimers();
    const baum = await zeigen();
    expect(codeAnfragen()).toBe(1);
    // Zwei Minuten gilt er; nach sechzig Prozent holt die Karte einen neuen.
    await act(async () => {
      jest.advanceTimersByTime(71000);
    });
    expect(codeAnfragen()).toBe(1);
    await act(async () => {
      jest.advanceTimersByTime(2000);
    });
    expect(codeAnfragen()).toBe(2);
    await act(async () => knopf(baum, OEFFNEN)?.onPress());
    expect(fragment(String(openURL.mock.calls[0][0]))).toMatchObject({ code: 'code-2' });
  });

  it('öffnet nicht mit einem Code, der unterwegs verfiele, sondern holt einen neuen', async () => {
    jest.useFakeTimers();
    const baum = await zeigen();
    // Die App lag im Hintergrund: Die Uhr lief weiter, die Timer nicht.
    jest.setSystemTime(Date.now() + 110000);
    await act(async () => knopf(baum, OEFFNEN)?.onPress());
    expect(openURL).not.toHaveBeenCalled();
    // Der Tipp holte einen neuen; mit dem geht der nächste durch.
    await act(async () => knopf(baum, OEFFNEN)?.onPress());
    expect(openURL).toHaveBeenCalledTimes(1);
    expect(fragment(String(openURL.mock.calls[0][0]))).toMatchObject({ code: 'code-2' });
  });

  it('sagt es, wenn das Erneuern scheitert, statt einen toten Code zu verschenken', async () => {
    jest.useFakeTimers();
    const baum = await zeigen();
    holen.mockReset();
    holen.mockRejectedValue(new TypeError('Network request failed'));
    await act(async () => {
      jest.advanceTimersByTime(73000);
    });
    expect(texte(baum)).toContain('Hub nicht erreichbar.');
    expect(knopf(baum, OEFFNEN)?.disabled).toBe(true);
  });

  it('öffnet ohne Fragment und ohne Code zu holen, wenn es kein Token gibt', async () => {
    // Ein Hub ohne Benutzer lässt jeden herein.
    const baum = await zeigen({ url: 'http://hub.local:8123', token: '' } as HubSettings);
    await act(async () => knopf(baum, OEFFNEN)?.onPress());
    expect(String(openURL.mock.calls[0][0])).toBe('http://hub.local:8123/haus3d/');
    expect(codeAnfragen()).toBe(0);
  });

  it('bleibt zu, wenn der Hub die Übergabe noch nicht kennt - mit dem Satz für zu alte Hubs', async () => {
    holen.mockImplementation(async (adresse: string) =>
      adresse === UEBERGABE ? antwort(404, { detail: 'Not Found' }) : antwort(200)
    );
    const baum = await zeigen();
    expect(texte(baum)).toContain('Der Hub muss zuerst aktualisiert werden.');
    expect(knopf(baum, OEFFNEN)?.disabled).toBe(true);
    await act(async () => knopf(baum, OEFFNEN)?.onPress());
    expect(openURL).not.toHaveBeenCalled();
  });

  it('sagt ehrlich, dass das Haus im Browser öffnet und was es ist', async () => {
    const baum = await zeigen();
    const text = texte(baum);
    expect(text).toContain('im Browser, nicht in der App');
    // Dieselben Sätze wie im Hilfeblatt (lib/seitenhilfe.ts).
    expect(text).toContain('NeonPlan 3D');
    expect(text).toContain('«Home Assistant»');
    expect(text).toContain('PC oder Tablet');
  });

  it('bleibt zu, wenn der Hub die Seite noch nicht kennt, und sagt es', async () => {
    holen.mockReset();
    holen.mockResolvedValue(antwort(404, { detail: 'Not Found' }));
    const baum = await zeigen();
    expect(texte(baum)).toContain('Der Hub muss zuerst aktualisiert werden.');
    expect(knopf(baum, OEFFNEN)?.disabled).toBe(true);
    await act(async () => knopf(baum, OEFFNEN)?.onPress());
    expect(openURL).not.toHaveBeenCalled();
    // Wer das Haus nicht sehen darf, bekommt auch keinen Code ausgestellt.
    expect(codeAnfragen()).toBe(0);
  });

  it('zeigt den Satz des Hubs, wenn er ablehnt', async () => {
    holen.mockReset();
    holen.mockResolvedValue(antwort(403, { detail: 'Gäste sehen das 3D-Haus nicht.' }));
    const baum = await zeigen();
    expect(texte(baum)).toContain('Gäste sehen das 3D-Haus nicht.');
    expect(knopf(baum, OEFFNEN)?.disabled).toBe(true);
    expect(codeAnfragen()).toBe(0);
  });

  it('meldet einen Hub, der nicht antwortet, und fragt auf Wunsch noch einmal', async () => {
    holen.mockReset();
    holen.mockRejectedValueOnce(new TypeError('Network request failed'));
    const baum = await zeigen();
    expect(texte(baum)).toContain('Hub nicht erreichbar.');
    expect(knopf(baum, OEFFNEN)?.disabled).toBe(true);

    // Inzwischen ist das WLAN wieder da.
    hubMitCodes();
    const nochmal = baum.root.findAll(
      (k) => k.props.accessibilityRole === 'button' && typeof k.props.onPress === 'function'
    )[0].props as { onPress: () => void };
    await act(async () => nochmal.onPress());
    expect(texte(baum)).not.toContain('Hub nicht erreichbar.');
    expect(knopf(baum, OEFFNEN)?.disabled).toBe(false);
  });

  it('sagt es, wenn sich der Browser nicht öffnen lässt', async () => {
    openURL.mockRejectedValue(new Error('kein Browser'));
    const baum = await zeigen();
    await act(async () => knopf(baum, OEFFNEN)?.onPress());
    expect(texte(baum)).toContain('Der Browser liess sich nicht öffnen.');
  });
});
