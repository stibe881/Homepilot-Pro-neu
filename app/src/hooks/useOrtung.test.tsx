/**
 * Die laufende Ortung im Hook (Punkt 801): Was `useOrtung` wirklich bei
 * `expo-location` anmeldet und beendet.
 *
 * Die reine Regel steht in `lib/ortungsplan.test.ts`. Hier wird gemessen,
 * dass der Hook sie auch befolgt - ein Schalter, der in der Oberfläche
 * umspringt und bei iOS nichts ändert, sähe sonst von aussen richtig aus.
 */
import AsyncStorage from '@react-native-async-storage/async-storage';
import React from 'react';
import renderer, { ReactTestRenderer, act } from 'react-test-renderer';

import { ORTUNG_KEY, STANDORT_TASK, ortungLesen, useOrtung } from './useOrtung';

jest.mock('@react-native-async-storage/async-storage', () => {
  const inhalt = new Map<string, string>();
  return {
    __esModule: true,
    default: {
      getItem: jest.fn(async (schluessel: string) => inhalt.get(schluessel) ?? null),
      setItem: jest.fn(async (schluessel: string, wert: string) => {
        inhalt.set(schluessel, wert);
      }),
      removeItem: jest.fn(async (schluessel: string) => {
        inhalt.delete(schluessel);
      }),
      clear: jest.fn(async () => {
        inhalt.clear();
      }),
    },
  };
});
// Das Laden der nativen Module ist eine eigene Funktion (`lib/ortungsmodul.ts`),
// weil sich ein `import()` im Hook hier nicht ersetzen liesse. Die Attrappe
// gibt die Standort-Attrappe unten heraus.
jest.mock('../lib/ortungsmodul', () => ({
  ortungsmodul: jest.fn(async () => jest.requireMock('expo-location')),
}));
jest.mock('../lib/ortungspuffer', () => ({
  positionMelden: jest.fn(async () => true),
}));
jest.mock('expo-location', () => ({
  Accuracy: { Balanced: 3, High: 4 },
  ActivityType: { Other: 1 },
  requestForegroundPermissionsAsync: jest.fn(async () => ({ granted: true })),
  requestBackgroundPermissionsAsync: jest.fn(async () => ({ granted: true })),
  getCurrentPositionAsync: jest.fn(async () => ({
    coords: { latitude: 47.1, longitude: 7.9, accuracy: 20 },
    timestamp: 1_700_000_000_000,
  })),
  startGeofencingAsync: jest.fn(async () => undefined),
  stopGeofencingAsync: jest.fn(async () => undefined),
  startLocationUpdatesAsync: jest.fn(async () => undefined),
  stopLocationUpdatesAsync: jest.fn(async () => undefined),
}));

const Location = jest.requireMock('expo-location') as Record<string, jest.Mock>;

const EINSTELLUNGEN = { url: 'http://hub.test', token: 't' };
const HAUS = {
  places: [{ id: 'home', name: 'Zuhause', latitude: 47.1, longitude: 7.9, radius: 150 }],
};

let hook: ReturnType<typeof useOrtung> | null = null;
function Probe({ erlaubt = true }: { erlaubt?: boolean }) {
  hook = useOrtung(EINSTELLUNGEN, 'stefan', erlaubt);
  return null;
}

async function einhaengen() {
  let baum!: ReactTestRenderer;
  await act(async () => {
    baum = renderer.create(<Probe />);
  });
  return baum;
}

beforeEach(async () => {
  hook = null;
  jest.clearAllMocks();
  await (AsyncStorage as unknown as { clear: () => Promise<void> }).clear();
  (global as unknown as { fetch: jest.Mock }).fetch = jest.fn(async (adresse: string) => {
    if (String(adresse).includes('/api/presence/zones')) {
      return { ok: true, status: 200, json: async () => HAUS };
    }
    return { ok: true, status: 200, json: async () => ({ people: [] }) };
  });
});

async function stehen(laufend?: boolean) {
  await AsyncStorage.setItem(
    ORTUNG_KEY,
    JSON.stringify({
      aktiv: true,
      pausiertBis: 0,
      ...(laufend === undefined ? {} : { laufend }),
      url: EINSTELLUNGEN.url,
      token: EINSTELLUNGEN.token,
      zone: 'stefan',
    })
  );
}

describe('gespeicherter Stand', () => {
  test('ein_stand_aus_der_zeit_vor_punkt_801_laeuft_wie_bisher_mit_laufender_ortung', async () => {
    await stehen(undefined);
    expect((await ortungLesen()).laufend).toBe(true);
  });

  test('ein_ausdruecklich_abgeschaltetes_laufend_bleibt_abgeschaltet', async () => {
    await stehen(false);
    expect((await ortungLesen()).laufend).toBe(false);
  });
});

describe('Anmelden beim Start', () => {
  test('meldet_zonen_und_laufende_aktualisierung_an_wenn_laufend_gewaehlt_ist', async () => {
    await stehen(true);
    await einhaengen();
    expect(Location.startGeofencingAsync).toHaveBeenCalledTimes(1);
    expect(Location.startLocationUpdatesAsync).toHaveBeenCalledTimes(1);
    const [name, optionen] = Location.startLocationUpdatesAsync.mock.calls[0];
    expect(name).toBe(STANDORT_TASK);
    // Das ist der Kern von Punkt 801: iOS darf im Stillstand anhalten.
    expect(optionen.pausesUpdatesAutomatically).toBe(true);
  });

  test('startet_die_laufende_aktualisierung_nicht_wenn_sie_abgeschaltet_ist', async () => {
    await stehen(false);
    await einhaengen();
    expect(Location.startGeofencingAsync).toHaveBeenCalledTimes(1);
    expect(Location.startLocationUpdatesAsync).not.toHaveBeenCalled();
  });

  test('beendet_eine_noch_laufende_aufgabe_wenn_laufend_abgeschaltet_ist', async () => {
    // Eine Aufgabe, die noch von der Zeit vor dem Schalter läuft, würde
    // sonst einfach weitermessen - «aus» wäre nur nicht neu gestartet.
    await stehen(false);
    await einhaengen();
    expect(Location.stopLocationUpdatesAsync).toHaveBeenCalledWith(STANDORT_TASK);
  });
});

describe('laufendSchalten', () => {
  test('aus_beendet_die_aufgabe_laesst_die_zonen_stehen_und_merkt_sich_die_wahl', async () => {
    await stehen(true);
    await einhaengen();
    Location.stopGeofencingAsync.mockClear();
    Location.stopLocationUpdatesAsync.mockClear();

    await act(async () => {
      await hook!.laufendSchalten(false);
    });

    expect(Location.stopLocationUpdatesAsync).toHaveBeenCalledWith(STANDORT_TASK);
    expect(Location.stopGeofencingAsync).not.toHaveBeenCalled();
    expect(hook!.stand.laufend).toBe(false);
    expect((await ortungLesen()).laufend).toBe(false);
    // Schalter und Pause bleiben, wie sie waren.
    expect((await ortungLesen()).aktiv).toBe(true);
  });

  test('wieder_an_startet_die_laufende_aktualisierung_neu', async () => {
    await stehen(false);
    await einhaengen();
    Location.startLocationUpdatesAsync.mockClear();

    await act(async () => {
      await hook!.laufendSchalten(true);
    });

    expect(Location.startLocationUpdatesAsync).toHaveBeenCalledTimes(1);
    expect(hook!.stand.laufend).toBe(true);
    expect((await ortungLesen()).laufend).toBe(true);
  });
});

describe('Pause und Ausschalten', () => {
  test('eine_pause_haelt_auch_die_laufende_aktualisierung_an', async () => {
    await stehen(true);
    await einhaengen();
    Location.stopGeofencingAsync.mockClear();
    Location.stopLocationUpdatesAsync.mockClear();

    await act(async () => {
      await hook!.pausieren(new Date(Date.now() + 3_600_000));
    });

    expect(Location.stopGeofencingAsync).toHaveBeenCalled();
    expect(Location.stopLocationUpdatesAsync).toHaveBeenCalledWith(STANDORT_TASK);
  });

  test('nach_der_pause_laeuft_laufend_wieder_wenn_es_gewaehlt_war', async () => {
    await stehen(true);
    await einhaengen();
    await act(async () => {
      await hook!.pausieren(new Date(Date.now() + 3_600_000));
    });
    Location.startLocationUpdatesAsync.mockClear();

    await act(async () => {
      await hook!.weiter();
    });

    expect(Location.startLocationUpdatesAsync).toHaveBeenCalledTimes(1);
  });

  test('nach_der_pause_bleibt_laufend_aus_wenn_es_abgeschaltet_war', async () => {
    await stehen(false);
    await einhaengen();
    await act(async () => {
      await hook!.pausieren(new Date(Date.now() + 3_600_000));
    });
    Location.startLocationUpdatesAsync.mockClear();

    await act(async () => {
      await hook!.weiter();
    });

    expect(Location.startLocationUpdatesAsync).not.toHaveBeenCalled();
  });

  test('ausschalten_beendet_zonen_und_laufende_aktualisierung', async () => {
    await stehen(true);
    await einhaengen();
    Location.stopGeofencingAsync.mockClear();
    Location.stopLocationUpdatesAsync.mockClear();

    await act(async () => {
      await hook!.schalten(false);
    });

    expect(Location.stopGeofencingAsync).toHaveBeenCalled();
    expect(Location.stopLocationUpdatesAsync).toHaveBeenCalledWith(STANDORT_TASK);
  });

  test('einschalten_nimmt_die_gespeicherte_wahl_laufend_mit', async () => {
    await stehen(false);
    await AsyncStorage.setItem(
      ORTUNG_KEY,
      JSON.stringify({
        aktiv: false,
        pausiertBis: 0,
        laufend: false,
        url: EINSTELLUNGEN.url,
        token: EINSTELLUNGEN.token,
        zone: 'stefan',
      })
    );
    await einhaengen();
    Location.startLocationUpdatesAsync.mockClear();

    await act(async () => {
      await hook!.schalten(true);
    });

    expect(Location.startGeofencingAsync).toHaveBeenCalled();
    expect(Location.startLocationUpdatesAsync).not.toHaveBeenCalled();
    expect((await ortungLesen()).laufend).toBe(false);
  });
});
