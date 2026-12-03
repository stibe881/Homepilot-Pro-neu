/**
 * Die Kachel der Hue Sync Box (Punkt 751): der sichtbare Weg zum Umschalten.
 *
 * Der Anlass: Die Box war gekoppelt, stand im Büro, die Kachel zeigte
 * «An · Spiel · Playstation» - und die Rückmeldung war «ich habe es nun
 * so, aber kann nichts umschalten». Das Blatt mit Eingang und Modus lag
 * nur hinter dem langen Druck, und den sucht am Bildschirm niemand.
 */
import React from 'react';
import { ReactTestRenderer, act, create } from 'react-test-renderer';

import { Entity } from '../api/types';
import { EntityCard } from './EntityCard';

jest.mock('@expo/vector-icons', () => ({ Ionicons: () => null }));
// Die Kachel zieht über den Medienteil den Gerätespeicher nach - hier
// zählt nur, was dasteht und was ein Tipp bewirkt.
jest.mock('@react-native-async-storage/async-storage', () => ({
  __esModule: true,
  default: {
    getItem: jest.fn(async () => null),
    setItem: jest.fn(async () => undefined),
    removeItem: jest.fn(async () => undefined),
  },
}));

const syncBox = (available = true) =>
  ({
    id: 'hue_sync.buero',
    kind: 'switch',
    name: 'Hue Sync Büro',
    integration: 'hue_sync',
    room: 'Büro',
    available,
    state: {
      state: 'on',
      mode: 'game',
      sync_mode: 'game',
      input: 'Playstation',
      input_key: 'input2',
      inputs: [
        { key: 'input1', name: 'Apple TV', connected: true },
        { key: 'input2', name: 'Playstation', connected: true },
      ],
    },
    commands: ['turn_on', 'turn_off', 'toggle', 'select_input', 'set_mode', 'set_brightness', 'set_intensity'],
  }) as unknown as Entity;

const steckdose = {
  id: 'demo.steckdose',
  kind: 'switch',
  name: 'Steckdose',
  integration: 'demo',
  room: 'Büro',
  available: true,
  state: { state: 'on' },
  commands: ['turn_on', 'turn_off', 'toggle'],
} as unknown as Entity;

function zeichnen(entity: Entity, onCommand = jest.fn()) {
  let baum!: ReactTestRenderer;
  act(() => {
    baum = create(<EntityCard entity={entity} onCommand={onCommand} width={180} />);
  });
  return { baum, onCommand };
}

const mitMarke = (baum: ReactTestRenderer, marke: string) =>
  baum.root.findAll((knoten) => knoten.props.accessibilityLabel === marke && typeof knoten.props.onPress === 'function');

const blattOffen = (baum: ReactTestRenderer) =>
  baum.root.findAll((knoten) => knoten.props.accessibilityLabel === 'HDMI-Eingang: Apple TV').length > 0;

describe('Die Kachel der Sync Box', () => {
  it('trägt einen sichtbaren Knopf «Eingang und Modus», der das Blatt öffnet', () => {
    const { baum } = zeichnen(syncBox());
    expect(blattOffen(baum)).toBe(false);
    const griff = mitMarke(baum, 'Eingang und Modus');
    expect(griff.length).toBeGreaterThan(0);
    act(() => (griff[0].props as { onPress: () => void }).onPress());
    expect(blattOffen(baum)).toBe(true);
  });

  it('gibt einer gewöhnlichen Steckdose diesen Knopf nicht', () => {
    const { baum } = zeichnen(steckdose);
    expect(mitMarke(baum, 'Eingang und Modus')).toHaveLength(0);
  });
});
