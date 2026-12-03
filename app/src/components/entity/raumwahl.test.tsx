/**
 * Die Raumwahl einer Kachel - mit einem Zimmer, das es noch nicht gibt.
 *
 * Der Anlass: Die zweite Hue Sync Box war gekoppelt, und die Frage war
 * «wie kann ich sie nun im Büro anzeigen?». Im Büro stand noch kein
 * Gerät, und die Liste entsteht aus den Geräten - «Büro» fehlte also
 * genau so lange, bis das erste Gerät darin stand, und das liess sich
 * nicht hineinstellen.
 */
import React from 'react';
import { ReactTestRenderer, act, create } from 'react-test-renderer';

import { RoomPicker } from './anpassen';

jest.mock('@expo/vector-icons', () => ({ Ionicons: () => null }));

const mit = (baum: ReactTestRenderer, marke: string) =>
  baum.root.findAll((knoten) => knoten.props.accessibilityLabel === marke)[0].props as {
    onPress: () => void;
    onChangeText: (text: string) => void;
    disabled?: boolean;
  };

const fertig = (baum: ReactTestRenderer) =>
  baum.root
    .findAll((knoten) => knoten.props.accessibilityRole === 'button' && typeof knoten.props.onPress === 'function')
    .filter((knopf) => knopf.findAll((kind) => kind.props.children === 'Fertig').length > 0)[0].props as {
    onPress: () => void;
  };

function oeffnen(current: string[], rooms: string[]) {
  const onSelect = jest.fn();
  let baum!: ReactTestRenderer;
  act(() => {
    baum = create(<RoomPicker visible current={current} rooms={rooms} onClose={jest.fn()} onSelect={onSelect} />);
  });
  return { baum, onSelect };
}

describe('Die Raumwahl einer Kachel', () => {
  it('legt ein Zimmer an, das noch kein Gerät hat, und stellt die Kachel hinein', () => {
    const { baum, onSelect } = oeffnen([], ['Wohnzimmer', 'Küche']);
    // Ohne Text tut der Knopf nichts - ein leeres Zimmer gibt es nicht.
    expect(mit(baum, 'Zimmer anlegen').disabled).toBe(true);
    act(() => mit(baum, 'Neues Zimmer').onChangeText(' Büro '));
    act(() => mit(baum, 'Zimmer anlegen').onPress());
    // Es steht jetzt in der Liste, angewählt und als Standort.
    expect(baum.root.findAll((knoten) => knoten.props.accessibilityLabel === 'Büro, Standort').length).toBeGreaterThan(0);
    act(() => fertig(baum).onPress());
    expect(onSelect).toHaveBeenCalledWith(['Büro']);
  });

  it('wählt das bestehende Zimmer an, wenn jemand es anders geschrieben eintippt', () => {
    const { baum, onSelect } = oeffnen(['Wohnzimmer'], ['Wohnzimmer', 'Büro']);
    act(() => mit(baum, 'Neues Zimmer').onChangeText('büro'));
    act(() => mit(baum, 'Zimmer anlegen').onPress());
    act(() => fertig(baum).onPress());
    // Kein zweites «büro» - und der Standort bleibt, wo er war.
    expect(onSelect).toHaveBeenCalledWith(['Wohnzimmer', 'Büro']);
  });
});
