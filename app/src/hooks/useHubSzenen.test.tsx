/**
 * Szenen mit Ausgang in useHub (Punkt 791): der Druck, den der Hub
 * übergeht (`busy`), die Nachfragen nach einem Beenden und das eine
 * Nachsehen, das der Hub für eine laufende Szene nennt (`recheck_in`).
 *
 * Mit Fake-Timern: Ein Test, der echte Sekunden abwartet, bliebe nicht
 * lange im Lauf. Geprüft wird, wann die App den Hub **fragt** - ein
 * Zeitgeber, der dreimal zu oft oder gar nicht klingelt, sähe man am Bild
 * erst, wenn der Knopf stehen bleibt.
 */
import React from 'react';
import { AppState, Platform } from 'react-native';
import renderer, { act } from 'react-test-renderer';

import { useHub } from './useHub';

jest.mock('@react-native-async-storage/async-storage', () => ({
  __esModule: true,
  default: {
    getItem: jest.fn(async () => null),
    setItem: jest.fn(async () => undefined),
    removeItem: jest.fn(async () => undefined),
  },
}));
jest.mock('../lib/haptics', () => ({ failed: jest.fn(), tapped: jest.fn(), triggered: jest.fn() }));

class Pappsocket {
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSING = 2;
  static CLOSED = 3;
  readyState = Pappsocket.OPEN;
  onopen: (() => void) | null = null;
  onmessage: ((ereignis: { data: string }) => void) | null = null;
  onclose: ((ereignis: { code: number; reason: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  send() {}
  close() {
    this.readyState = Pappsocket.CLOSED;
  }
}

let stand: ReturnType<typeof useHub> | null = null;
function Probe() {
  stand = useHub('http://hub.test', 't');
  return null;
}

type Szenenstand = Record<string, unknown>;

describe('useHub: Szenen mit Ausgang', () => {
  const echterSocket = globalThis.WebSocket;
  const echtesFetch = globalThis.fetch;
  const echtePlattform = Platform.OS;
  let aufrufe: string[] = [];
  let liste: Szenenstand[] = [];
  let toggleAntwort: Record<string, unknown> = {};

  const szenenAbrufe = () => aufrufe.filter((a) => a === 'GET /api/scenes').length;

  beforeEach(() => {
    jest.useFakeTimers();
    aufrufe = [];
    liste = [{ id: 'zocken', name: 'Zocken', active: false, toggles: true, exit_mode: 'off' }];
    toggleAntwort = {};
    (globalThis as unknown as { WebSocket: unknown }).WebSocket = Pappsocket;
    Platform.OS = 'ios';
    AppState.currentState = 'active';
    jest.spyOn(AppState, 'addEventListener').mockImplementation((() => ({
      remove: jest.fn(),
    })) as unknown as typeof AppState.addEventListener);
    (globalThis as unknown as { fetch: unknown }).fetch = jest.fn(
      async (adresse: string, opt?: { method?: string }) => {
        const pfad = adresse.replace('http://hub.test', '');
        aufrufe.push(`${opt?.method ?? 'GET'} ${pfad}`);
        if (pfad === '/api/scenes') return { ok: true, json: async () => liste };
        if (pfad.endsWith('/toggle')) return { ok: true, json: async () => toggleAntwort };
        return { ok: false, json: async () => null };
      }
    );
  });

  afterEach(() => {
    jest.useRealTimers();
    jest.restoreAllMocks();
    (globalThis as unknown as { WebSocket: unknown }).WebSocket = echterSocket;
    (globalThis as unknown as { fetch: unknown }).fetch = echtesFetch;
    Platform.OS = echtePlattform;
  });

  async function oeffne() {
    await act(async () => {
      renderer.create(<Probe />);
    });
    await act(async () => {
      await stand!.reloadScenes();
    });
    aufrufe = [];
  }

  it('ein_uebergangener_druck_schaltet_nichts_um_und_fragt_nur_nach', async () => {
    await oeffne();
    toggleAntwort = { busy: true, failed: [] };

    await act(async () => {
      await stand!.activateScene('zocken');
    });
    // Der Knopf sagt nichts, was nicht geschehen ist.
    expect(stand!.scenes[0].active).toBe(false);
    expect(szenenAbrufe()).toBe(0);

    await act(async () => {
      jest.advanceTimersByTime(1300);
    });
    expect(szenenAbrufe()).toBe(1);
    // Und kein zweites, spätes Nachsehen für einen Druck, der nichts tat.
    await act(async () => {
      jest.advanceTimersByTime(7000);
    });
    expect(szenenAbrufe()).toBe(1);
  });

  it('nach_dem_beenden_fragt_die_app_nach_gut_einer_sekunde_und_nach_sechs_noch_einmal', async () => {
    await oeffne();
    liste = [{ id: 'zocken', name: 'Zocken', active: true, toggles: true, exit_mode: 'off' }];
    toggleAntwort = { reverted: true, ended: true, failed: [], scene: { exit_mode: 'off' } };

    await act(async () => {
      await stand!.activateScene('zocken');
    });
    // Sofort umgeschaltet: der Knopf lügt keine Sekunde lang.
    expect(stand!.scenes[0].active).toBe(false);

    await act(async () => {
      jest.advanceTimersByTime(1300);
    });
    expect(szenenAbrufe()).toBe(1);
    await act(async () => {
      jest.advanceTimersByTime(5000);
    });
    expect(szenenAbrufe()).toBe(2);
    await act(async () => {
      jest.advanceTimersByTime(30000);
    });
    expect(szenenAbrufe()).toBe(2);
  });

  it('eine_szene_ohne_ausgang_fragt_nur_einmal_nach', async () => {
    await oeffne();
    liste = [{ id: 'zocken', name: 'Zocken', active: false, toggles: true, exit_mode: 'restore' }];
    toggleAntwort = { failed: [], scene: { exit_mode: 'restore' } };

    await act(async () => {
      await stand!.activateScene('zocken');
    });
    await act(async () => {
      jest.advanceTimersByTime(10000);
    });
    expect(szenenAbrufe()).toBe(1);
  });

  it('der_hub_nennt_eine_frist_und_die_app_sieht_genau_einmal_dann_nach', async () => {
    liste = [
      { id: 'zocken', name: 'Zocken', active: true, toggles: true, exit_mode: 'off', recheck_in: 20 },
    ];
    await oeffne();

    // Zwanzig Sekunden Frist, eine Sekunde Zugabe: davor kein Abruf ...
    await act(async () => {
      jest.advanceTimersByTime(20500);
    });
    expect(szenenAbrufe()).toBe(0);
    // ... danach genau einer, und wo der Hub keine Frist mehr nennt, keiner mehr.
    liste = [{ id: 'zocken', name: 'Zocken', active: false, toggles: true, exit_mode: 'off', recheck_in: null }];
    await act(async () => {
      jest.advanceTimersByTime(1000);
    });
    expect(szenenAbrufe()).toBe(1);
    await act(async () => {
      jest.advanceTimersByTime(600000);
    });
    expect(szenenAbrufe()).toBe(1);
  });

  it('ohne_laufende_szene_gibt_es_keinen_zeitgeber_im_leerlauf', async () => {
    await oeffne();
    await act(async () => {
      jest.advanceTimersByTime(3600000);
    });
    expect(szenenAbrufe()).toBe(0);
  });
});
