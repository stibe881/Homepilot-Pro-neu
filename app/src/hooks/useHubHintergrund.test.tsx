/**
 * Die Live-Verbindung im Hintergrund (Punkt 774).
 *
 * Gemeldet: «Weshalb braucht HomePilot seit dem letzten oder vorletzten
 * Update auf iOS so viel Akku?» Die Verbindung zum Hub blieb im
 * Hintergrund offen - und weil die App den Standort meldet, friert iOS
 * sie dort nicht ein. Sie nahm in der Hosentasche jede Meldung entgegen
 * und klopfte nach jedem Neustart des Hubs alle paar Sekunden wieder an.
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

/** Ein Socket aus Pappe: merkt sich, wie oft geöffnet und geschlossen wurde. */
class Pappsocket {
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSING = 2;
  static CLOSED = 3;
  static alle: Pappsocket[] = [];
  readyState = Pappsocket.OPEN;
  onopen: (() => void) | null = null;
  onmessage: ((ereignis: { data: string }) => void) | null = null;
  onclose: ((ereignis: { code: number; reason: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  gesendet: string[] = [];
  constructor(public url: string) {
    Pappsocket.alle.push(this);
  }
  send(text: string) {
    this.gesendet.push(text);
  }
  close() {
    if (this.readyState === Pappsocket.CLOSED) return;
    this.readyState = Pappsocket.CLOSED;
    this.onclose?.({ code: 1000, reason: '' });
  }
}

let stand: ReturnType<typeof useHub> | null = null;

function Probe() {
  stand = useHub('http://hub.test', 't');
  return null;
}

describe('useHub im Hintergrund', () => {
  const echterSocket = globalThis.WebSocket;
  const echtePlattform = Platform.OS;
  let horcher: Array<(next: string) => void> = [];

  beforeEach(() => {
    jest.useFakeTimers();
    Pappsocket.alle = [];
    horcher = [];
    (globalThis as unknown as { WebSocket: unknown }).WebSocket = Pappsocket;
    Platform.OS = 'ios';
    jest.spyOn(AppState, 'addEventListener').mockImplementation(((
      _typ: string,
      handler: (next: string) => void
    ) => {
      horcher.push(handler);
      return { remove: jest.fn() };
    }) as unknown as typeof AppState.addEventListener);
  });

  afterEach(() => {
    jest.useRealTimers();
    jest.restoreAllMocks();
    (globalThis as unknown as { WebSocket: unknown }).WebSocket = echterSocket;
    Platform.OS = echtePlattform;
    AppState.currentState = 'active';
  });

  const melde = (zustand: string) => act(() => horcher.forEach((h) => h(zustand)));

  it('schliesst die Verbindung, klopft nicht mehr an und kommt beim Öffnen wieder', () => {
    AppState.currentState = 'active';
    act(() => {
      renderer.create(<Probe />);
    });
    expect(Pappsocket.alle).toHaveLength(1);
    const erster = Pappsocket.alle[0];

    melde('background');
    expect(erster.readyState).toBe(Pappsocket.CLOSED);
    // Eine Viertelstunde in der Hosentasche: kein neuer Versuch.
    act(() => jest.advanceTimersByTime(15 * 60 * 1000));
    expect(Pappsocket.alle).toHaveLength(1);

    melde('active');
    expect(Pappsocket.alle).toHaveLength(2);
    expect(Pappsocket.alle[1].readyState).toBe(Pappsocket.OPEN);
  });

  it('lässt die Verbindung stehen, wenn nur die Mitteilungen heruntergezogen werden', () => {
    AppState.currentState = 'active';
    act(() => {
      renderer.create(<Probe />);
    });
    melde('inactive');
    expect(Pappsocket.alle).toHaveLength(1);
    expect(Pappsocket.alle[0].readyState).toBe(Pappsocket.OPEN);
  });

  it('verbindet gar nicht erst, wenn iOS die App nur für eine Standortmeldung startet', () => {
    AppState.currentState = 'background';
    act(() => {
      renderer.create(<Probe />);
    });
    act(() => jest.advanceTimersByTime(60 * 1000));
    expect(Pappsocket.alle).toHaveLength(0);
    // Öffnet jemand die App, verbindet sie.
    melde('active');
    expect(Pappsocket.alle).toHaveLength(1);
  });

  it('hält «Szenen noch nicht geladen» und «keine Szenen» auseinander', async () => {
    // Daran verlor das Widget seinen Kino-Knopf: Im Hintergrund gestartet,
    // kannte die App die Szenen nicht - und hielt sie für gelöscht.
    const echtesFetch = globalThis.fetch;
    const antworten: Array<() => Promise<unknown>> = [];
    (globalThis as unknown as { fetch: unknown }).fetch = jest.fn((adresse: string) =>
      adresse.endsWith('/api/scenes')
        ? antworten.shift()!()
        : Promise.resolve({ ok: false, json: async () => null })
    );
    try {
      AppState.currentState = 'background';
      await act(async () => {
        renderer.create(<Probe />);
      });
      expect(stand!.scenesGeladen).toBe(false);
      expect(stand!.scenes).toEqual([]);

      // Jemand öffnet die App: verbinden, erster Pong, Szenen kommen.
      antworten.push(() => Promise.resolve({ ok: true, json: async () => [{ id: 'kino', name: 'Kino' }] }));
      await act(async () => {
        horcher.forEach((h) => h('active'));
      });
      const socket = Pappsocket.alle[0];
      await act(async () => {
        socket.onopen?.();
        socket.onmessage?.({ data: JSON.stringify({ type: 'pong' }) });
      });
      await act(async () => {});
      expect(stand!.scenesGeladen).toBe(true);
      expect(stand!.scenes.map((s) => s.id)).toEqual(['kino']);

      // Ein Abruf ohne Netz leert die Liste nicht.
      antworten.push(() => Promise.reject(new Error('kein Netz')));
      await act(async () => {
        stand!.reloadScenes();
      });
      expect(stand!.scenes.map((s) => s.id)).toEqual(['kino']);
      expect(stand!.scenesGeladen).toBe(true);
    } finally {
      (globalThis as unknown as { fetch: unknown }).fetch = echtesFetch;
    }
  });

  it('bleibt im Browser auch in einem Reiter im Hintergrund verbunden', () => {
    Platform.OS = 'web';
    AppState.currentState = 'active';
    act(() => {
      renderer.create(<Probe />);
    });
    melde('background');
    expect(Pappsocket.alle).toHaveLength(1);
    expect(Pappsocket.alle[0].readyState).toBe(Pappsocket.OPEN);
  });
});
