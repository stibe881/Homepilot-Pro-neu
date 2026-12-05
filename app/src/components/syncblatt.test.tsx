/**
 * Das Blatt der Hue Sync Box, wenn die Hue Bridge belegt ist (Punkt 751).
 *
 * Der Anlass, gemeldet aus dem Haus: «Die Sync Box hat den Befehl
 * abgelehnt (400: 16 Invalid State). Die Hue Bridge ist belegt.» Eine
 * Bridge führt nur ein Lichtspiel aufs Mal. Das Blatt sagt es jetzt,
 * bevor jemand drückt - und bietet den Ausweg an.
 */
import React from 'react';
import { ReactTestRenderer, act, create } from 'react-test-renderer';

import { Entity } from '../api/types';
import { Syncblatt } from './Syncblatt';

jest.mock('@expo/vector-icons', () => ({ Ionicons: () => null }));

const box = (state: Record<string, unknown>) =>
  ({
    id: 'hue_sync.buero',
    kind: 'switch',
    name: 'Hue Sync Büro',
    integration: 'hue_sync',
    room: 'Büro',
    available: true,
    state: { state: 'off', inputs: [], ...state },
    commands: ['turn_on', 'turn_off', 'toggle', 'select_input', 'set_mode', 'set_auto_off', 'take_over'],
  }) as unknown as Entity;

function zeichnen(entity: Entity, onCommand = jest.fn()) {
  let baum!: ReactTestRenderer;
  act(() => {
    baum = create(<Syncblatt entity={entity} visible onClose={() => undefined} onCommand={onCommand} />);
  });
  return { baum, onCommand };
}

const knopf = (baum: ReactTestRenderer) =>
  baum.root.findAll((knoten) => knoten.props.accessibilityLabel === 'Dort beenden, hier spielen');

describe('Syncblatt: die Hue Bridge ist belegt', () => {
  it('nennt die Box, die spielt, und beendet sie auf einen Tipp', () => {
    const { baum, onCommand } = zeichnen(box({ bridge: 'busy', busy_by: ['Hue Sync Wohnzimmer'] }));
    expect(JSON.stringify(baum.toJSON())).toContain('«Hue Sync Wohnzimmer» spielt gerade');
    const treffer = knopf(baum);
    expect(treffer.length).toBeGreaterThan(0);
    act(() => (treffer[0].props as { onPress: () => void }).onPress());
    expect(onCommand).toHaveBeenCalledWith('take_over');
  });

  it('zeigt keinen Knopf, wenn etwas ausserhalb des Hubs die Bridge hält', () => {
    const { baum } = zeichnen(box({ bridge: 'busy', busy_by: [] }));
    expect(JSON.stringify(baum.toJSON())).toContain('Hue-App');
    expect(knopf(baum)).toHaveLength(0);
  });

  it('sagt nichts, solange die Bridge frei ist', () => {
    const { baum } = zeichnen(box({ bridge: 'connected' }));
    expect(JSON.stringify(baum.toJSON())).not.toContain('belegt');
    expect(knopf(baum)).toHaveLength(0);
  });
});
