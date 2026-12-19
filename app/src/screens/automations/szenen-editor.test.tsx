/**
 * Die Geräteauswahl im Ablauf- und Szenen-Editor (Punkt 537 der Werkbank).
 *
 * Geprüft wird, was beim Umbau versprochen wurde: dass jede Chip-Reihe
 * ihre Frage trägt und dass ein eingestelltes Gerät nicht mehr
 * verschwindet, nur weil jemand seinen Namen antippt.
 */
import React from 'react';
import { ReactTestRenderer, act, create } from 'react-test-renderer';

import { Entity } from '../../api/types';
import { SceneDevices, SceneDraft, SceneEditor } from './szenen-editor';

// Die Symbolschrift zieht das halbe Expo-Font-Paket nach; hier zählt,
// was an Text und Knöpfen dasteht.
jest.mock('@expo/vector-icons', () => ({ Ionicons: () => null, MaterialCommunityIcons: () => null }));
// Der Rahmen des Editors liest die Sicherheitsabstände; ohne App-Wurzel gäbe es keine.
jest.mock('react-native-safe-area-context', () => ({
  useSafeAreaInsets: () => ({ top: 0, bottom: 0, left: 0, right: 0 }),
}));

const lampe = {
  id: 'demo.licht',
  kind: 'light',
  name: 'Licht Wohnzimmer',
  integration: 'demo',
  room: 'Wohnzimmer',
  state: { state: 'off' },
  commands: ['turn_on', 'turn_off', 'toggle', 'set_brightness', 'set_color_temp'],
  available: true,
} as unknown as Entity;

const texte = (baum: ReactTestRenderer): string[] =>
  baum.root
    .findAll((knoten) => typeof knoten.props.children === 'string')
    .map((knoten) => String(knoten.props.children));

const knopf = (baum: ReactTestRenderer, marke: string): { onPress: () => void } =>
  baum.root.findAll((knoten) => knoten.props.accessibilityLabel === marke)[0]
    .props as { onPress: () => void };

function bauen(actions: { entity_id: string; command: string }[], onActions = jest.fn()) {
  let baum!: ReactTestRenderer;
  act(() => {
    baum = create(
      <SceneDevices
        entities={[lampe]}
        actions={actions}
        onActions={onActions}
        showSnapshot={false}
        allowToggle
        luxSensors={[]}
      />
    );
  });
  return { baum, onActions };
}

function bauenAlsSzene(
  actions: { entity_id: string; command: string; seconds?: number }[],
  onActions = jest.fn()
) {
  let baum!: ReactTestRenderer;
  act(() => {
    baum = create(
      <SceneDevices
        entities={[lampe]}
        actions={actions}
        onActions={onActions}
        allowWait
      />
    );
  });
  return { baum, onActions };
}

describe('Ein gewähltes Gerät im Editor', () => {
  it('stellt jede Chip-Reihe als Frage', () => {
    // Der gemeldete Zustand: fünf Reihen Chips untereinander, beschriftet
    // war eine. «nach Tageszeit» stand allein in einer zweiten Zeile und
    // sah aus wie ein sechster Prozentwert.
    const { baum } = bauen([{ entity_id: lampe.id, command: 'toggle' }]);
    const gesehen = texte(baum);
    expect(gesehen).toContain('Was soll passieren?');
    expect(gesehen).toContain('Helligkeit');
    expect(gesehen).toContain('Oder rechnen lassen');
    expect(gesehen).toContain('Wie lange an?');
    // Weisston und Farbe stehen seit Punkt 649 unter einer Überschrift
    // und als ein Raster von Punkten - vorher war der Weisston eine
    // Liste von Wörtern, die Farbe eine Reihe von Punkten, und beide
    // fragten dasselbe.
    expect(gesehen).toContain('Lichtfarbe');
    expect(gesehen).not.toContain('Weisston');
  });

  it('sagt bei der Zeit, dass sie ab der letzten Bewegung zählt', () => {
    // Punkt 547, gemeldet im Haus: «Wenn ich bei Abläufen eine Zeit
    // angebe, wie lange es an sein soll, schaltet es nach dieser Zeit
    // aus. Auch wenn in der Zwischenzeit wieder eine Bewegung erkannt
    // wurde.» Der Hub verlängert jetzt - und die Zahl sagt es auch,
    // statt dass man es am dunklen Flur merkt.
    const { baum } = bauen([{ entity_id: lampe.id, command: 'toggle' }]);
    const gesehen = texte(baum);
    expect(gesehen.some((zeile) => zeile.includes('ab der letzten Bewegung'))).toBe(true);
  });

  it('trennt die feste Zahl von der gerechneten Helligkeit', () => {
    const { baum } = bauen([{ entity_id: lampe.id, command: 'toggle' }]);
    const gesehen = texte(baum);
    // Beides steht da - aber unter zwei verschiedenen Fragen, und das
    // hält der Test oben fest. Hier geht es darum, dass die Quelle nicht
    // mehr in der Reihe der Prozentwerte steckt.
    const helligkeit = gesehen.indexOf('Helligkeit');
    const quelle = gesehen.indexOf('Oder rechnen lassen');
    expect(gesehen.indexOf('100 %')).toBeGreaterThan(helligkeit);
    expect(gesehen.indexOf('100 %')).toBeLessThan(quelle);
    expect(gesehen.indexOf('nach Tageszeit')).toBeGreaterThan(quelle);
  });

  it('macht aus dem Namen keinen Knopf mehr', () => {
    // Der Grund für das eigene Kreuz: Vorher war der ganze Kopf die
    // Ankreuzfläche. Wer ein Gerät eingestellt hatte und dann auf den
    // Namen tippte, um nachzusehen, verlor alles daran.
    const { baum, onActions } = bauen([{ entity_id: lampe.id, command: 'toggle' }]);
    const treffer = baum.root.findAll(
      (knoten) =>
        knoten.props.accessibilityRole === 'checkbox' &&
        String(knoten.props.accessibilityLabel ?? '').startsWith('Licht Wohnzimmer')
    );
    expect(treffer).toHaveLength(0);
    // Und die Fläche um den Namen löst auch sonst nichts aus.
    const kopf = baum.root.findAll(
      (knoten) => knoten.props.children === 'Licht Wohnzimmer'
    )[0].props as { onPress?: () => void };
    act(() => {
      kopf.onPress?.();
    });
    expect(onActions).not.toHaveBeenCalled();
  });

  it('nimmt es weg, wenn man das Kreuz drückt', () => {
    const { baum, onActions } = bauen([{ entity_id: lampe.id, command: 'toggle' }]);
    act(() => {
      knopf(baum, 'Licht Wohnzimmer wieder entfernen').onPress();
    });
    expect(onActions).toHaveBeenCalledWith([]);
  });
});

describe('Die Liste, aus der man wählt', () => {
  it('nennt beide Abschnitte beim Namen', () => {
    // Vorher war es eine durchlaufende Reihe von Gerätenamen, in der nur
    // ein Häkchen den Unterschied machte.
    const { baum } = bauen([]);
    expect(texte(baum)).toContain('Gerät wählen');
    const { baum: mitWahl } = bauen([{ entity_id: lampe.id, command: 'turn_on' }]);
    expect(texte(mitWahl)).toContain('Ausgewählt');
    expect(texte(mitWahl)).toContain('1 Gerät');
  });

  it('nimmt ein angetipptes Gerät in die Wahl', () => {
    const { baum, onActions } = bauen([]);
    act(() => {
      knopf(baum, 'Licht Wohnzimmer, Licht').onPress();
    });
    expect(onActions).toHaveBeenCalledTimes(1);
    expect(onActions.mock.calls[0][0]).toHaveLength(1);
  });
});

describe('Farbe und Weisston als Raster (Punkt 649)', () => {
  it('bietet die Weisstöne als Punkte an, nicht als Wörter', () => {
    // Aus dem Haus: «Es soll bei Abläufen und Szenarien auch in dieser
    // Art anzeigen und nicht als Text.» Man wählt ein Licht nicht nach
    // seinem Namen, sondern danach, wie es aussieht - die Wörter leben
    // nur noch als Beschriftung für die Vorlesefunktion weiter.
    const { baum, onActions } = bauen([
      { entity_id: lampe.id, command: 'turn_on' },
    ]);
    act(() => {
      knopf(baum, 'warmweiss').onPress();
    });
    expect(onActions).toHaveBeenCalledWith([
      expect.objectContaining({ entity_id: lampe.id, colorTemp: 370 }),
    ]);
  });

  it('zeigt keine Farben an einer Lampe, die nur Weiss kann', () => {
    // Die zweite Hälfte des Auftrags: «nur da, wo die Lampen das
    // unterstützen». Die Testlampe kann set_color_temp, aber kein
    // set_color.
    const { baum } = bauen([{ entity_id: lampe.id, command: 'turn_on' }]);
    const punkte = baum.root.findAll(
      (knoten) => knoten.props.accessibilityLabel === 'Türkis'
    );
    expect(punkte).toHaveLength(0);
  });

  it('lässt «unverändert» wieder zurücknehmen', () => {
    // Der Punkt mit dem Kreuz: Ohne ihn käme man aus einer einmal
    // gewählten Farbe nicht mehr heraus, ohne den ganzen Schritt zu
    // löschen.
    const { baum, onActions } = bauen([
      { entity_id: lampe.id, command: 'turn_on', colorTemp: 370 } as never,
    ]);
    act(() => {
      knopf(baum, 'Unverändert lassen').onPress();
    });
    expect(onActions).toHaveBeenCalledWith([
      expect.objectContaining({ colorTemp: undefined, color: undefined }),
    ]);
  });
});

describe('Warten zwischen zwei Aktionen (Punkt 658)', () => {
  it('bietet «Warten einfügen» nur an, wo es erlaubt ist', () => {
    // In Abläufen gibt es dafür längst einen eigenen Schritt
    // (schritte.tsx) - der Knopf hier ist nur für Szenen gedacht.
    const { baum: ohneErlaubnis } = bauen([{ entity_id: lampe.id, command: 'turn_on' }]);
    expect(texte(ohneErlaubnis)).not.toContain('Warten einfügen');

    const { baum: mitErlaubnis } = bauenAlsSzene([{ entity_id: lampe.id, command: 'turn_on' }]);
    expect(texte(mitErlaubnis)).toContain('Warten einfügen');
  });

  it('hängt einen neuen Warte-Schritt ans Ende der bisherigen Wahl', () => {
    const { baum, onActions } = bauenAlsSzene([{ entity_id: lampe.id, command: 'turn_on' }]);
    act(() => {
      knopf(baum, 'Warten einfügen').onPress();
    });
    expect(onActions).toHaveBeenCalledTimes(1);
    const [aktionen] = onActions.mock.calls[0];
    expect(aktionen).toHaveLength(2);
    expect(aktionen[0].entity_id).toBe(lampe.id);
    expect(aktionen[1].command).toBe('wait');
    expect(aktionen[1].seconds).toBe(5);
    expect(aktionen[1].entity_id).toBeTruthy();
  });

  it('zeigt eine gewählte Wartezeit und nimmt sie wieder weg', () => {
    const { baum, onActions } = bauenAlsSzene([
      { entity_id: lampe.id, command: 'turn_on' },
      { entity_id: '__warten_x', command: 'wait', seconds: 30 },
    ]);
    expect(texte(baum)).toContain('30 Sekunden');
    act(() => {
      knopf(baum, 'Warte-Schritt wieder entfernen').onPress();
    });
    expect(onActions).toHaveBeenCalledWith([
      expect.objectContaining({ entity_id: lampe.id }),
    ]);
  });
});

describe('Die Hue Sync Box im Editor (Punkt 751)', () => {
  const syncBox = {
    id: 'hue_sync.buero',
    kind: 'switch',
    name: 'Sync Box Büro',
    integration: 'hue_sync',
    room: 'Büro',
    state: {
      state: 'off',
      inputs: [
        { key: 'input1', name: 'Apple TV', connected: true },
        { key: 'input2', name: 'PlayStation 5', connected: true },
      ],
    },
    commands: ['turn_on', 'turn_off', 'toggle', 'select_input', 'set_mode', 'set_brightness', 'set_intensity'],
    available: true,
  } as unknown as Entity;

  function bauenMitBox(
    actions: { entity_id: string; command: string; syncInput?: string; syncMode?: string }[],
    onActions = jest.fn()
  ) {
    let baum!: ReactTestRenderer;
    act(() => {
      baum = create(<SceneDevices entities={[syncBox, lampe]} actions={actions} onActions={onActions} />);
    });
    return { baum, onActions };
  }

  const chip = (baum: ReactTestRenderer, label: string): { onPress: () => void } =>
    baum.root
      .findAll((knoten) => knoten.props.accessibilityRole === 'radio')
      .filter((radio) => radio.findAll((kind) => kind.props.children === label).length > 0)[0]
      .props as { onPress: () => void };

  it('fragt bei «ein» nach Eingang und Modus und lässt beides offen', () => {
    // Gefragt war: «Ich möchte sie starten, HDMI-Kanäle wechseln usw.» -
    // in einer Szene heisst das: starten *und* umstellen, in einer Aktion.
    const { baum } = bauenMitBox([{ entity_id: syncBox.id, command: 'turn_on' }]);
    const gesehen = texte(baum);
    expect(gesehen).toContain('Von welchem Eingang?');
    expect(gesehen).toContain('In welchem Modus?');
    // «wie er ist» steht zur Wahl: Wer nur starten will, wählt nichts.
    expect(gesehen).toContain('wie er ist');
    // Die Namen kommen von der Box; was sie nicht meldet, heisst HDMI n.
    expect(gesehen).toEqual(expect.arrayContaining(['Apple TV', 'PlayStation 5', 'HDMI 3', 'HDMI 4']));
    expect(gesehen).toEqual(expect.arrayContaining(['Video', 'Musik', 'Spiel']));
  });

  it('merkt sich den angetippten Eingang an der Aktion der Box', () => {
    const { baum, onActions } = bauenMitBox([{ entity_id: syncBox.id, command: 'turn_on' }]);
    act(() => chip(baum, 'PlayStation 5').onPress());
    expect(onActions).toHaveBeenCalledWith([{ entity_id: syncBox.id, command: 'turn_on', syncInput: 'input2' }]);
  });

  it('fragt bei «nur Eingang» nur nach dem Eingang und bei «aus» nach nichts', () => {
    const nurEingang = texte(bauenMitBox([{ entity_id: syncBox.id, command: 'select_input' }]).baum);
    expect(nurEingang).toContain('Welcher Eingang?');
    expect(nurEingang).not.toContain('wie er ist');
    expect(nurEingang).not.toContain('Welcher Modus?');

    const aus = texte(bauenMitBox([{ entity_id: syncBox.id, command: 'turn_off' }]).baum);
    expect(aus).not.toContain('Von welchem Eingang?');
    expect(aus).not.toContain('In welchem Modus?');
  });

  it('stellt einer gewöhnlichen Lampe diese Fragen nicht', () => {
    const gesehen = texte(bauenMitBox([{ entity_id: lampe.id, command: 'turn_on' }]).baum);
    expect(gesehen).not.toContain('Von welchem Eingang?');
    expect(gesehen).not.toContain('In welchem Modus?');
  });
});

describe('Das «Danach» im Szenen-Editor (Punkt 791)', () => {
  // Die Vorgabe «ein» sitzt an der Verdrahtung im Editor, nicht an der
  // reinen Funktion: Fehlt dort `neueAktion`, steht das dunkle Deckenlicht
  // unter «Danach» auf «aus» - und die Szene schaltet am Ende das Licht aus,
  // das sie anschalten sollte. `danachAktion` selbst prüft szenenausgang.test.ts.
  const entwurf: SceneDraft = {
    name: 'Zocken',
    icon: 'bulb-outline',
    toggles: true,
    exitMode: 'off',
    actions: [],
    exitActions: [],
  };

  function editorBauen(draft: SceneDraft) {
    const onChange = jest.fn();
    let baum!: ReactTestRenderer;
    act(() => {
      baum = create(
        <SceneEditor
          draft={draft}
          entities={[lampe]}
          categories={[]}
          onChange={onChange}
          onSave={jest.fn()}
          onCancel={jest.fn()}
        />
      );
    });
    return { baum, onChange };
  }

  // Jede Zeile kommt als mehrere Knoten im Baum (Pressable und was darunter
  // sitzt): gezählt wird, was beim Tippen etwas tut, je Funktion einmal.
  const zeilen = (baum: ReactTestRenderer): { onPress: () => void }[] => {
    const knoepfe = baum.root
      .findAll(
        (knoten) =>
          knoten.props.accessibilityLabel === 'Licht Wohnzimmer, Licht' &&
          typeof knoten.props.onPress === 'function'
      )
      .map((knoten) => knoten.props as { onPress: () => void });
    return knoepfe.filter((k, i) => knoepfe.findIndex((andere) => andere.onPress === k.onPress) === i);
  };
  const waehlen = (baum: ReactTestRenderer, nr: number) => zeilen(baum)[nr];

  it('nimmt ein dunkles Licht unter «Danach» auf «ein», in der Szene selbst aber mit seinem Zustand', () => {
    const { baum, onChange } = editorBauen(entwurf);
    // Zwei Listen derselben Bauart: erst die Geräte der Szene, dann das «Danach».
    act(() => {
      waehlen(baum, 1).onPress();
    });
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(onChange.mock.calls[0][0].exitActions).toMatchObject([
      { entity_id: lampe.id, command: 'turn_on' },
    ]);
    expect(onChange.mock.calls[0][0].actions).toEqual([]);

    onChange.mockClear();
    act(() => {
      waehlen(baum, 0).onPress();
    });
    expect(onChange.mock.calls[0][0].actions).toMatchObject([
      { entity_id: lampe.id, command: 'turn_off' },
    ]);
    expect(onChange.mock.calls[0][0].exitActions).toEqual([]);
  });

  it('zeigt das «Danach» nicht bei einer Szene, die nur auslöst', () => {
    const { baum } = editorBauen({ ...entwurf, toggles: false });
    expect(texte(baum)).not.toContain('Danach');
    expect(zeilen(baum)).toHaveLength(1);
  });
});
