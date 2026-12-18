/**
 * Die Kinderansicht zeigt, welche Szene läuft (Punkt 791).
 *
 * Eine Szene, die aktiv bleibt, beendet der zweite Druck. In der
 * Kinderansicht stand der Knopf früher immer gleich da - das Kind sah
 * nicht, dass es gerade etwas beendet.
 */
import React from 'react';
import { ReactTestRenderer, act, create } from 'react-test-renderer';

import { Scene } from '../api/types';
import { KidsView } from './KidsView';

jest.mock('@expo/vector-icons', () => ({
  Ionicons: () => null,
  MaterialCommunityIcons: () => null,
}));
jest.mock('../api/client', () => ({ hubClient: () => ({ get: jest.fn() }) }));

function szene(aktiv: boolean, extra: Partial<Scene> = {}): Scene {
  return {
    id: 'buero_test',
    name: 'Büro Test',
    icon: 'sparkles-outline',
    room: 'Büro',
    active: aktiv,
    toggles: true,
    exit_mode: 'off',
    ...extra,
  } as Scene;
}

async function zeichne(scene: Scene): Promise<ReactTestRenderer> {
  let baum!: ReactTestRenderer;
  await act(async () => {
    baum = create(
      <KidsView
        name="Levin"
        rooms={['Büro']}
        entities={[]}
        scenes={[scene]}
        onCommand={() => {}}
        onActivateScene={() => {}}
      />
    );
  });
  return baum;
}

function knopf(baum: ReactTestRenderer) {
  return baum.root.findAll(
    (knoten) =>
      typeof knoten.props.accessibilityLabel === 'string' &&
      knoten.props.accessibilityLabel.includes('Büro Test')
  )[0];
}

describe('KidsView: Szenenknopf', () => {
  it('steht_gefuellt_da_und_sagt_beenden_wenn_die_szene_laeuft', async () => {
    const baum = await zeichne(szene(true));
    const k = knopf(baum);
    expect(k.props.accessibilityState).toEqual({ checked: true });
    expect(k.props.accessibilityLabel).toBe('Szene Büro Test beenden');
  });

  it('steht_ungefuellt_da_wenn_die_szene_nicht_laeuft', async () => {
    const baum = await zeichne(szene(false));
    const k = knopf(baum);
    expect(k.props.accessibilityState).toEqual({ checked: false });
    expect(k.props.accessibilityLabel).toBe('Szene Büro Test');
  });

  it('eine_szene_die_nur_ausloest_leuchtet_nie', async () => {
    const baum = await zeichne(szene(true, { toggles: false }));
    expect(knopf(baum).props.accessibilityState).toEqual({ checked: false });
  });
});
