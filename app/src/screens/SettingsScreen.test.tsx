/**
 * Die zwei Schalter zum 3D-Haus auf der Konto-Seite (Punkt 782) - und
 * dass kein Speichern auf dieser Seite den zweiten wieder verliert.
 *
 * Geprüft wird am gezeichneten Bildschirm, nicht nur an den Regeln
 * dahinter (lib/haus3d.test.ts): Ob ein Schalter dasteht, hängt hier an
 * einer Eigenschaft, die jemand weglassen kann, und ob er nach dem
 * Abmelden noch gilt, an einem Objekt, das drei Stellen zusammenbauen.
 */
import React from 'react';
import { Text } from 'react-native';
import { ReactTestRenderer, act, create } from 'react-test-renderer';

import { HubSettings } from '../api/types';
import { HAUS_START_AUSGEBLENDET } from '../lib/haus3d';
import { SettingsScreen } from './SettingsScreen';

// Die Symbolschrift zieht das halbe Expo-Font-Paket nach; hier zählen
// die Schalter, nicht die Würfel davor.
jest.mock('@expo/vector-icons', () => ({ Ionicons: () => null }));

// Die Ortung fragt das Betriebssystem - für diese Seite genügt «gibt es
// hier nicht».
jest.mock('../hooks/useOrtung', () => ({
  useOrtung: () => ({ moeglich: false, stand: { aktiv: false } }),
}));

jest.mock('../lib/symbolwechsel', () => ({
  kannWechseln: () => Promise.resolve(true),
  symbolWechseln: () => Promise.resolve(true),
}));

// Der Scanner selbst braucht eine Kamera. Was er dem Bildschirm meldet,
// wird hier von Hand ausgelöst; das Übernehmen der gescannten Werte
// (`applySetup`) ist nachgebaut, wie es in components/QrScanner.tsx steht.
let mockGescannt: ((setup: { url: string; token: string; name?: string }) => void) | null = null;
jest.mock('../components/QrScanner', () => ({
  QrScanner: (props: { onScanned: typeof mockGescannt }) => {
    mockGescannt = props.onScanned;
    return null;
  },
  applySetup: (
    current: Record<string, unknown> | null,
    setup: { url: string; token: string; name?: string }
  ) => ({
    ...(current ?? { url: '', token: '' }),
    url: setup.url.replace(/\/+$/, ''),
    token: setup.token,
    name: setup.name || current?.name,
  }),
}));

jest.mock('../components/StandortOffenlegung', () => ({ StandortOffenlegung: () => null }));

const HUB = 'http://hub.local:8123';

/** Ein Wandtablet, wie es eingerichtet im Flur hängt. */
const tablet: HubSettings = {
  url: HUB,
  token: 't-stefan',
  name: 'Flur',
  theme: 'dark',
  panel: true,
  grundriss: true,
  dichte: 'luftig',
  hausStart: true,
};

const stefan = { name: 'Stefan', role: 'besitzer' };

const holen = jest.fn();
const echtesFetch = global.fetch;

beforeEach(() => {
  mockGescannt = null;
  holen.mockReset();
  holen.mockResolvedValue({ ok: true, status: 200, json: async () => [] });
  global.fetch = holen as unknown as typeof fetch;
});

afterEach(() => {
  global.fetch = echtesFetch;
});

type Eigenschaften = Partial<React.ComponentProps<typeof SettingsScreen>>;

async function zeigen(eigenschaften: Eigenschaften = {}) {
  const onSave = jest.fn();
  let baum!: ReactTestRenderer;
  await act(async () => {
    baum = create(
      <SettingsScreen
        initial={tablet}
        onSave={onSave}
        user={stefan}
        embedded
        nur="konto"
        {...eigenschaften}
      />
    );
  });
  return { baum, onSave };
}

const texte = (baum: ReactTestRenderer): string =>
  baum.root
    .findAllByType(Text)
    .map((knoten) => [knoten.props.children].flat().join(''))
    .join(' | ');

/** Über die Beschriftung, wie ein Mensch den Schalter findet. */
const schalter = (baum: ReactTestRenderer, titel: string) =>
  baum.root.findAll(
    (k) =>
      k.props.accessibilityRole === 'switch' &&
      k.props.accessibilityLabel === titel &&
      typeof k.props.onPress === 'function'
  )[0]?.props as
    | {
        onPress: () => void;
        disabled?: boolean;
        accessibilityState: { checked: boolean; disabled?: boolean };
        accessibilityHint?: string;
      }
    | undefined;

const knopf = (baum: ReactTestRenderer, beschriftung: string) =>
  baum.root.findAll(
    (k) =>
      typeof k.props.onPress === 'function' &&
      k.props.accessibilityRole === 'button' &&
      k
        .findAllByType(Text)
        .some((text) => [text.props.children].flat().join('') === beschriftung)
  )[0]?.props as { onPress: () => void | Promise<void> } | undefined;

describe('«3D-Haus anzeigen» (Punkt 782)', () => {
  it('steht bei den Reitern und meldet das Ausschalten', async () => {
    const onHaus3dZeigen = jest.fn();
    const { baum } = await zeigen({ haus3dZeigen: true, onHaus3dZeigen });
    const zeile = schalter(baum, '3D-Haus anzeigen');
    expect(zeile?.accessibilityState.checked).toBe(true);
    expect(zeile?.accessibilityHint).toContain('für dich auf allen Geräten');
    act(() => zeile?.onPress());
    expect(onHaus3dZeigen).toHaveBeenCalledWith(false);
  });

  it('steht auch da, wenn das Haus ausgeblendet ist - sonst bekäme man es nie zurück', async () => {
    const onHaus3dZeigen = jest.fn();
    const { baum } = await zeigen({ haus3dZeigen: false, onHaus3dZeigen });
    const zeile = schalter(baum, '3D-Haus anzeigen');
    expect(zeile?.accessibilityState.checked).toBe(false);
    expect(zeile?.accessibilityHint).toContain('Ausgeblendet');
    act(() => zeile?.onPress());
    expect(onHaus3dZeigen).toHaveBeenCalledWith(true);
  });

  it('fehlt, wo es das Haus ohnehin nicht gibt (Gast, Kindermodus: kein Rückruf)', async () => {
    const { baum } = await zeigen();
    expect(schalter(baum, '3D-Haus anzeigen')).toBeUndefined();
  });

  it('schreibt, was der Benutzer liest, ohne «ß»', async () => {
    const { baum } = await zeigen({
      onHaus3dZeigen: jest.fn(),
      hausStartWahl: 'frei',
    });
    expect(texte(baum)).not.toContain('ß');
  });
});

describe('«Mit dem 3D-Haus öffnen» (Punkt 782)', () => {
  it('speichert sofort - und behält dabei alles andere, was am Gerät steht', async () => {
    const { baum, onSave } = await zeigen({
      initial: { ...tablet, hausStart: false },
      hausStartWahl: 'frei',
    });
    const zeile = schalter(baum, 'Mit dem 3D-Haus öffnen');
    expect(zeile?.accessibilityState.checked).toBe(false);
    act(() => zeile?.onPress());
    expect(onSave).toHaveBeenCalledWith({ ...tablet, hausStart: true });
  });

  it('wird nicht angeboten, wo das Haus nicht in der App steht (iPhone, iPad) oder es der Person fehlt', async () => {
    // Draussen entschieden (lib/haus3d.ts, `hausStartAngebot`) - ohne
    // Angabe steht hier kein Schalter, auch wenn der Wert gespeichert ist.
    const { baum } = await zeigen({ hausStartWahl: null });
    expect(schalter(baum, 'Mit dem 3D-Haus öffnen')).toBeUndefined();
    const ohneAngabe = await zeigen();
    expect(schalter(ohneAngabe.baum, 'Mit dem 3D-Haus öffnen')).toBeUndefined();
  });

  it('steht ausgegraut da und sagt, warum, wenn das Haus ausgeblendet ist', async () => {
    const { baum } = await zeigen({ hausStartWahl: 'ausgeblendet' });
    const zeile = schalter(baum, 'Mit dem 3D-Haus öffnen');
    // Die Stellung bleibt lesbar: Sie gilt wieder, sobald das Haus
    // eingeblendet ist.
    expect(zeile?.accessibilityState.checked).toBe(true);
    expect(zeile?.accessibilityState.disabled).toBe(true);
    expect(zeile?.disabled).toBe(true);
    expect(texte(baum)).toContain(HAUS_START_AUSGEBLENDET);
  });

  it('überlebt das Abmelden - abgemeldet wird die Person, nicht das Tablet', async () => {
    const { baum, onSave } = await zeigen({ hausStartWahl: 'frei' });
    await act(async () => {
      await knopf(baum, 'Abmelden')?.onPress();
    });
    expect(onSave).toHaveBeenCalledTimes(1);
    const gespeichert = onSave.mock.calls[0][0] as HubSettings;
    expect(gespeichert.token).toBe('');
    expect(gespeichert.hausStart).toBe(true);
    expect(gespeichert.grundriss).toBe(true);
  });

  it('überlebt den Scan eines neuen QR-Codes', async () => {
    const { onSave } = await zeigen({ hausStartWahl: 'frei', nur: 'verbindung' });
    expect(mockGescannt).not.toBeNull();
    act(() => mockGescannt?.({ url: 'http://neu.local:8123/', token: 't-neu' }));
    const gespeichert = onSave.mock.calls[0][0] as HubSettings;
    expect(gespeichert.url).toBe('http://neu.local:8123');
    expect(gespeichert.token).toBe('t-neu');
    expect(gespeichert.hausStart).toBe(true);
  });

  it('überlebt «Speichern & verbinden» - samt der Kachelgrösse, die dabei früher verloren ging', async () => {
    // Ohne angemeldeten Benutzer stehen die Felder offen (Einrichtung) -
    // derselbe Weg, den «Adresse von Hand ändern» nimmt.
    const { baum, onSave } = await zeigen({ user: null, nur: undefined });
    const speichern = baum.root.findAll(
      (k) =>
        typeof k.props.onPress === 'function' &&
        k
          .findAllByType(Text)
          .some((text) => [text.props.children].flat().join('') === 'Speichern & verbinden')
    )[0];
    await act(async () => {
      await (speichern.props as { onPress: () => void | Promise<void> }).onPress();
    });
    // `appSymbol` und `kindPanel` schreibt die Seite immer aus (leer heisst
    // «keins»); alles Übrige muss genau so wieder herauskommen.
    expect(onSave).toHaveBeenCalledWith({ ...tablet, kindPanel: null, appSymbol: null });
  });
});
