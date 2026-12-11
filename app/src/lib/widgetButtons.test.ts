import { Entity } from '../api/types';
import {
  addableButtons,
  darfDirekt,
  direktMoeglich,
  knopfSuche,
  mitDirekt,
  resolveButtons,
  standardDirekt,
  knoepfeVollstaendig,
} from './widgetButtons';


describe('Warum ein Widget-Knopf nicht schaltet', () => {
  /**
   * Der gemeldete Fall: «Mit den Widgets steuert man nichts, es öffnet
   * sich nur die App.» Beides konnte zutreffen – der Knopf durfte nicht,
   * oder der Hausstand war aus. Unterschieden hat die App es nicht, und
   * gesagt hat sie gar nichts.
   */
  const lampe: Entity = {
    id: 'hue.wohnzimmer',
    kind: 'light',
    name: 'Licht Wohnzimmer',
    integration: 'hue',
    state: { state: 'off' },
    commands: ['toggle'],
  } as Entity;

  const tuer: Entity = {
    id: 'nuki.haustuer',
    kind: 'lock',
    name: 'Haustüre',
    integration: 'nuki',
    state: { state: 'locked' },
    commands: ['unlock', 'open_door'],
  } as Entity;

  it('geht bei einem Licht, sobald der Hausstand an ist', () => {
    expect(direktMoeglich('entity:hue.wohnzimmer', [lampe], true)).toBe('geht');
  });

  it('nennt den fehlenden Hausstand beim Namen', () => {
    expect(direktMoeglich('entity:hue.wohnzimmer', [lampe], false)).toBe('kein-hausstand');
  });

  it('nennt beim Schloss die Rückfrage als Grund – nicht «geht nicht»', () => {
    // Der gemeldete Fall die zweite: zwei Schlösser auf dem Widget,
    // jeder Tipp öffnete nur die App. Der Grund war die Tür-Rückfrage,
    // und die App soll ihn beim Namen nennen können.
    expect(direktMoeglich('entity:nuki.haustuer', [tuer], true)).toBe('rueckfrage');
    expect(direktMoeglich('entity:nuki.haustuer', [tuer], true, true)).toBe('geht');
    // «Alles aus» bleibt endgültig verboten, das ist keine Rückfrage-Sache.
    expect(direktMoeglich('alloff', [tuer], true, true)).toBe('nicht-erlaubt');
  });

  it('nimmt ohne eigene Wahl alles, was darf', () => {
    expect(
      standardDirekt(['entity:hue.wohnzimmer', 'entity:nuki.haustuer'], [lampe, tuer])
    ).toEqual(['entity:hue.wohnzimmer']);
    // Ohne Rückfrage rutscht das Schloss in die Vorgabe mit hinein.
    expect(
      standardDirekt(['entity:hue.wohnzimmer', 'entity:nuki.haustuer'], [lampe, tuer], true)
    ).toEqual(['entity:hue.wohnzimmer', 'entity:nuki.haustuer']);
    // Szenen dürfen immer.
    expect(standardDirekt(['scene:kino'], [])).toEqual(['scene:kino']);
  });
});

// ── Die Anlage am Widget und im Auto (Punkt 486) ───────────────────────────

describe('Scharf schalten geht direkt, unscharf nie', () => {
  it('lässt «Scharf» selbst schalten und «Alarm» den Umweg gehen', () => {
    expect(darfDirekt('alarm_arm', [])).toBe(true);
    // Unscharf am Widget hiesse: Wer das Telefon vom Tisch nimmt, hebt
    // die Anlage auf, ohne es zu entsperren.
    expect(darfDirekt('alarm', [])).toBe(false);
  });

  it('schaltet in den Modus, in dem man gerade weggeht', () => {
    const [knopf] = mitDirekt(
      resolveButtons(['alarm_arm'], [], []),
      ['alarm_arm'],
      [],
      true
    );
    expect(knopf.direct).toBe(true);
    expect(knopf.actionPath).toBe('/api/alarm/arm');
    expect(JSON.parse(knopf.actionBody as string)).toEqual({ mode: 'ausser_haus' });
  });

  it('steht als eigener Knopf zur Auswahl', () => {
    const angebot = addableButtons([], [], []).map((knopf) => knopf.key);
    expect(angebot).toContain('alarm_arm');
    expect(angebot).toContain('alarm');
  });
});

describe('Die Suche in der Knopf-Auswahl', () => {
  const szene = {
    id: 's1',
    name: 'Ich arbeite im Homeoffice',
    icon: 'sparkles',
    entity_ids: [],
  };
  const lampe: Entity = {
    id: 'hue.buero',
    kind: 'light',
    name: 'Deckenlicht Büro',
    integration: 'hue',
    state: { state: 'off' },
    commands: ['toggle'],
    room: 'Büro',
  } as Entity;
  const angebot = addableButtons([], [szene], [lampe]);

  it('finds_a_scene_by_a_word_that_lies_behind_the_shortened_title', () => {
    // Im Widget steht «Ich arbeite i…»; gesucht wird im vollen Namen.
    expect(knopfSuche(angebot, 'homeoffice').map((k) => k.key)).toEqual(['scene:s1']);
  });

  it('finds_arbeiten_although_the_scene_says_arbeite', () => {
    expect(knopfSuche(angebot, 'arbeiten').map((k) => k.key)).toEqual(['scene:s1']);
  });

  it('finds_a_device_by_room_without_umlaut_and_in_any_order', () => {
    expect(knopfSuche(angebot, 'buro licht').map((k) => k.key)).toEqual(['entity:hue.buero']);
  });

  it('shows_everything_for_an_empty_search', () => {
    expect(knopfSuche(angebot, '  ')).toEqual(angebot);
  });
});

describe('die Knopfliste vor den Szenen', () => {
  // Gemeldet mit Bild: Im Widget standen nur noch Haustüre, Alles aus
  // und Alarm - «Weshalb fehlt hier plötzlich die Szene Kino?»
  const gewaehlt = ['door', 'alloff', 'alarm', 'scene:kino'];

  it('wartet mit dem Schreiben, bis der Hub die Szenen genannt hat', () => {
    expect(knoepfeVollstaendig(gewaehlt, false)).toBe(false);
    expect(knoepfeVollstaendig(gewaehlt, true)).toBe(true);
  });

  it('schreibt sofort, wenn kein Knopf an einer Szene hängt', () => {
    expect(knoepfeVollstaendig(['door', 'entity:hue.decke'], false)).toBe(true);
    // Ohne eigene Wahl gilt die Vorgabe - die kennt keine Szene.
    expect(knoepfeVollstaendig(undefined, false)).toBe(true);
  });

  it('lässt eine wirklich gelöschte Szene weiterhin herausfallen', () => {
    // Geladen, und «kino» ist nicht dabei: Dann gibt es sie nicht mehr.
    expect(knoepfeVollstaendig(gewaehlt, true)).toBe(true);
    expect(resolveButtons(gewaehlt, [], []).map((k) => k.key)).toEqual(['door', 'alloff', 'alarm']);
  });
});
