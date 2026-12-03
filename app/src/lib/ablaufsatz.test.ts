/**
 * Der mitlaufende Satz im Ablauf-Editor.
 *
 * Er ist die billigste Fehlerprüfung: Wer «und» meinte und «oder» gebaut
 * hat, liest es hier – deshalb prüft der Test genau diese Wörter.
 */
import { Entity, Scene } from '../api/types';
import { ablaufSatz, befehlWort, kuerze, monatstagAusText, monatstagText } from './ablaufsatz';

const entities = [
  { id: 'hm.bewegung', name: 'Bewegung Flur' },
  { id: 'hue.flur', name: 'Licht Flur' },
  { id: 'hm.fenster', name: 'Fenster Küche' },
] as Entity[];
const scenes = [{ id: 'kino', name: 'Kino' }] as Scene[];

describe('ablaufSatz', () => {
  it('baut den Satz mit Gerätenamen, nicht Kennungen', () => {
    const satz = ablaufSatz(
      {
        triggers: [{ type: 'state', entity_id: 'hm.bewegung', to: 'on' }],
        conditions: [{ type: 'sun', state: 'down' }],
        actions: [
          { type: 'command', entity_id: 'hue.flur', command: 'turn_on' },
          { type: 'delay', seconds: 240 },
          { type: 'command', entity_id: 'hue.flur', command: 'turn_off' },
        ],
        otherwise: [],
        match: 'all',
      },
      entities,
      scenes
    );
    expect(satz).toBe(
      'Wenn Bewegung Flur → on, dann Licht Flur ein, 4 Min warten, Licht Flur aus – nur wenn dunkel.'
    );
  });

  it('unterscheidet «und» und «oder» – der Grund für die Zeile', () => {
    const basis = {
      triggers: [{ type: 'state', entity_id: 'hm.bewegung', to: 'on' }],
      conditions: [
        { type: 'sun', state: 'down' },
        { type: 'state', entity_id: 'hm.fenster', equals: 'off' },
      ],
      actions: [{ type: 'command', entity_id: 'hue.flur', command: 'turn_on' }],
      otherwise: [],
    };
    expect(ablaufSatz({ ...basis, match: 'all' }, entities, scenes)).toContain(' und ');
    expect(ablaufSatz({ ...basis, match: 'any' }, entities, scenes)).toContain(' oder ');
  });

  it('sagt «seit mindestens», wenn die Bedingung eine Dauer verlangt (Punkt 595)', () => {
    const satz = ablaufSatz(
      {
        triggers: [{ type: 'time', at: '10:00' }],
        conditions: [{ type: 'state', entity_id: 'hm.bewegung', equals: 'off', min_age: 30 }],
        actions: [{ type: 'command', entity_id: 'hue.flur', command: 'turn_on' }],
        otherwise: [],
        match: 'all',
      },
      entities,
      scenes
    );
    expect(satz).toContain('Bewegung Flur ist off seit mindestens 30 Min');
  });

  it('nennt Szenen beim Namen und den Sonst-Zweig beim Wort', () => {
    const satz = ablaufSatz(
      {
        triggers: [{ type: 'sun', event: 'sunset', offset: -30 }],
        conditions: [],
        actions: [{ type: 'scene', scene: 'kino' }],
        otherwise: [{ type: 'command', entity_id: 'hue.flur', command: 'turn_off' }],
        match: 'all',
      },
      entities,
      scenes
    );
    expect(satz).toBe(
      'Wenn 30 Min vor Sonnenuntergang, dann Szene «Kino»; sonst Licht Flur aus.'
    );
  });

  it('sagt beim Verstummen, wer verstummt', () => {
    const satz = ablaufSatz(
      {
        triggers: [
          { type: 'availability', entity_id: 'hm.bewegung', to: false, for: 3600 },
        ],
        conditions: [],
        actions: [{ type: 'broadcast', text: 'x' }],
        otherwise: [],
        match: 'all',
      },
      entities,
      scenes
    );
    expect(satz).toBe('Wenn Bewegung Flur verstummt seit 60 Min, dann Durchsage.');
  });

  it('setzt Bedingungsgruppen in Klammern – die Verknüpfung muss lesbar sein', () => {
    const satz = ablaufSatz(
      {
        triggers: [{ type: 'state', entity_id: 'hm.bewegung', to: 'on' }],
        conditions: [
          {
            type: 'group',
            match: 'any',
            conditions: [
              { entity_id: 'hue.flur', equals: 'on' },
              { entity_id: 'hm.fenster', equals: 'open' },
            ],
          },
          { type: 'sun', state: 'down' },
        ],
        actions: [{ type: 'command', entity_id: 'hue.flur', command: 'turn_on' }],
        otherwise: [],
        match: 'all',
      },
      entities,
      scenes
    );
    expect(satz).toContain(
      'nur wenn (Licht Flur ist on oder Fenster Küche ist open) und dunkel'
    );
  });

  it('schweigt, solange der Entwurf leer ist', () => {
    expect(
      ablaufSatz(
        { triggers: [], conditions: [], actions: [], otherwise: [], match: 'all' },
        entities,
        scenes
      )
    ).toBe('');
  });
});

describe('Der Wert gehört in den Satz', () => {
  const box = {
    id: 'cast.bad',
    kind: 'media_player',
    name: 'Nest Badezimmer',
    integration: 'google_cast',
    state: {},
    commands: ['play', 'pause', 'set_volume'],
  } as unknown as Entity;

  it('sagt, wie laut – nicht bloss «Lautstärke»', () => {
    const satz = ablaufSatz(
      {
        triggers: [{ type: 'time', at: '09:30' }],
        conditions: [],
        actions: [
          { type: 'command', entity_id: 'cast.bad', command: 'set_volume', data: { volume: 20 } },
        ],
        otherwise: [],
        match: 'all',
      },
      [box],
      []
    );
    expect(satz).toContain('Nest Badezimmer Lautstärke 20 %');
  });

  it('nennt die Zieltemperatur in der Einheit des Grills', () => {
    const grill = (unit: string) =>
      ({
        id: 'pitboss.smoker',
        kind: 'appliance',
        name: 'Smoker',
        integration: 'pitboss',
        state: { unit },
        commands: ['turn_off', 'set_temperature'],
      }) as unknown as Entity;
    const satz = (unit: string) =>
      ablaufSatz(
        {
          triggers: [{ type: 'time', at: '18:00' }],
          conditions: [],
          actions: [
            {
              type: 'command',
              entity_id: 'pitboss.smoker',
              command: 'set_temperature',
              data: { temperature: 110 },
            },
          ],
          otherwise: [],
          match: 'all',
        },
        [grill(unit)],
        []
      );
    expect(satz('°C')).toContain('Smoker auf 110 °C');
    // Ein Fahrenheit-Grill meldet 225 – «225 °C» wäre eine ganz andere
    // Aussage, deshalb kommt die Einheit vom Gerät und nicht aus einer
    // Annahme.
    expect(satz('°F')).toContain('Smoker auf 110 °F');
  });

  it('nennt bei der Sync Box Eingang und Modus, sonst sähen zwei Abläufe gleich aus', () => {
    const syncBox = {
      id: 'hue_sync.buero',
      kind: 'switch',
      name: 'Sync Box Büro',
      integration: 'hue_sync',
      state: { inputs: [{ key: 'input2', name: 'PlayStation 5', connected: true }] },
      commands: ['turn_on', 'turn_off', 'select_input', 'set_mode'],
    } as unknown as Entity;
    const satz = (command: string, data: Record<string, unknown>) =>
      ablaufSatz(
        {
          triggers: [{ type: 'time', at: '20:00' }],
          conditions: [],
          actions: [{ type: 'command', entity_id: 'hue_sync.buero', command, data }],
          otherwise: [],
          match: 'all',
        },
        [syncBox],
        []
      );
    expect(satz('turn_on', { input: 'input2', mode: 'game' })).toContain('Sync Box Büro ein (PlayStation 5, Spiel)');
    expect(satz('select_input', { input: 'input3' })).toContain('Sync Box Büro Eingang (HDMI 3)');
    expect(satz('set_mode', { mode: 'music' })).toContain('Sync Box Büro Modus (Musik)');
  });

  it('nennt die Playlist beim Namen', () => {
    const satz = ablaufSatz(
      {
        triggers: [{ type: 'time', at: '07:00' }],
        conditions: [],
        actions: [
          {
            type: 'command',
            entity_id: 'cast.bad',
            command: 'play_playlist',
            data: { name: 'Frühstück' },
          },
        ],
        otherwise: [],
        match: 'all',
      },
      [box],
      []
    );
    expect(satz).toContain('Playlist «Frühstück»');
  });
});

describe('Radio im Ablauf-Satz', () => {
  it('schreibt den Sender dazu – «Radio» allein sagt nicht, welcher', () => {
    const satz = ablaufSatz(
      {
        triggers: [{ type: 'time', at: '07:00' }],
        conditions: [],
        actions: [
          {
            type: 'command',
            entity_id: 'tunein.radio',
            command: 'play_radio',
            data: { station: 'SRF 3' },
          },
        ],
        otherwise: [],
        match: 'all',
      },
      [...entities, { id: 'tunein.radio', name: 'Radio' } as Entity],
      scenes
    );
    expect(satz).toContain('Radio Sender «SRF 3»');
  });
});


describe('Die Sammelanwesenheit im Satz', () => {
  const jemand = {
    id: 'geofence.anyone_home',
    kind: 'binary_sensor',
    name: 'Jemand zuhause',
    integration: 'geofence',
    state: { state: 'on', away: [] },
    commands: [],
  } as unknown as Entity;

  it('liest den Ablauf «Niemand mehr zuhause», wie er gemeint ist', () => {
    // Vorher stand hier: «Wenn Jemand zuhause kommt bei Off an seit 10
    // Min» - der Ablauf tat das Richtige, der Satz sagte Unsinn.
    const satz = ablaufSatz(
      {
        triggers: [{ type: 'state', entity_id: 'geofence.anyone_home', to: 'off', for: 600 }],
        conditions: [],
        actions: [{ type: 'command', entity_id: 'light.buero', command: 'turn_off' }],
        otherwise: [],
        match: 'all',
      },
      [jemand],
      []
    );
    expect(satz).toContain('Wenn niemand mehr zuhause ist seit 10 Min');
    expect(satz).not.toContain('kommt bei');
  });

  it('und in der anderen Richtung ebenso', () => {
    const satz = ablaufSatz(
      {
        triggers: [{ type: 'state', entity_id: 'geofence.anyone_home', to: 'on' }],
        conditions: [],
        actions: [{ type: 'command', entity_id: 'light.buero', command: 'turn_on' }],
        otherwise: [],
        match: 'all',
      },
      [jemand],
      []
    );
    expect(satz).toContain('Wenn jemand zuhause ist');
  });
});

describe('Ein Ablauf mit vielen Geräten', () => {
  const licht = (id: string, name: string) =>
    ({ id, name, kind: 'light', integration: 'demo', state: {}, commands: [] }) as
      unknown as Entity;
  const viele = ['a', 'b', 'c', 'd', 'e'];
  const roh = {
    triggers: [{ type: 'time', at: '22:00' }],
    conditions: [],
    actions: viele.map((k) => ({
      type: 'command',
      entity_id: `light.${k}`,
      command: 'turn_off',
    })),
    otherwise: [],
    match: 'all' as const,
  };
  const geraete = viele.map((k) => licht(`light.${k}`, `Licht ${k.toUpperCase()}`));

  it('zählt, statt alle aufzuzählen', () => {
    // «Alle weg» schaltet im Haus sechzig Geräte. Einzeln aufgezählt
    // füllt das den halben Bildschirm und sagt trotzdem nicht mehr.
    const satz = ablaufSatz(roh, geraete, []);
    expect(satz).toContain('Licht A aus, Licht B aus, Licht C aus und 2 weitere');
    expect(satz).not.toContain('Licht D');
  });

  it('nennt auf Wunsch doch alle', () => {
    const satz = ablaufSatz(roh, geraete, [], true);
    expect(satz).toContain('Licht E aus');
    expect(satz).not.toContain('weitere');
  });

  it('lässt kurze Abläufe in Ruhe', () => {
    // Drei Geräte sind noch eine Aufzählung, keine Liste.
    expect(kuerze(['a', 'b', 'c'])).toBe('a, b, c');
    expect(kuerze(['a', 'b', 'c', 'd'])).toBe('a, b, c und 1 weitere');
  });
});

describe('Kontrollfluss und die neuen Auslöser (Punkte 251/252)', () => {
  it('liest einen wenn-Schritt mit beiden Zweigen vor', () => {
    const satz = ablaufSatz(
      {
        triggers: [{ type: 'state', entity_id: 'hm.bewegung', to: 'on' }],
        conditions: [],
        actions: [
          {
            type: 'if',
            conditions: [{ type: 'sun', state: 'down' }],
            match: 'all',
            then: [{ type: 'command', entity_id: 'hue.flur', command: 'turn_on' }],
            else: [{ type: 'notify', title: 'Hell genug' }],
          },
        ],
        otherwise: [],
        match: 'all',
      },
      entities,
      scenes
    );
    // Die Zweige müssen lesbar sein - sonst weiss man erst im Betrieb,
    // was «sonst» tut.
    expect(satz).toContain('wenn dunkel: Licht Flur ein; sonst Nachricht');
  });

  it('liest einen Licht-Schritt samt Vorgaben', () => {
    // Ohne eigenen Fall stand hier «Licht Flur undefined»: Der
    // Licht-Schritt trägt keinen Befehl, sondern Vorgaben.
    const satz = ablaufSatz(
      {
        triggers: [{ type: 'state', entity_id: 'hm.taster', to: 'on' }],
        conditions: [],
        actions: [
          {
            type: 'light',
            entity_id: 'hue.flur',
            toggle: true,
            brightness: 20,
            color_temp: 370,
          },
        ],
        otherwise: [],
        match: 'all',
      },
      entities,
      scenes
    );
    expect(satz).toContain('umschalten, beim Einschalten 20 %, warmweiss');
  });

  it('sagt, wenn eine Nachricht absichtlich wartet', () => {
    // Sonst sieht ein Ablauf, der fünf Sekunden auf das Bild wartet,
    // genauso aus wie einer, der sofort meldet.
    const satz = ablaufSatz(
      {
        triggers: [{ type: 'state', entity_id: 'hm.fenster', to: 'on' }],
        conditions: [],
        actions: [{ type: 'notify', title: 'Türe', camera: 'unifi.keller', delay: 5 }],
        otherwise: [],
        match: 'all',
      },
      entities,
      scenes
    );
    expect(satz).toContain('Nachricht, 5 s später');
  });

  it('liest einen wiederholen-Schritt samt Obergrenze vor', () => {
    const satz = ablaufSatz(
      {
        triggers: [{ type: 'state', entity_id: 'hm.fenster', to: 'on' }],
        conditions: [],
        actions: [
          {
            type: 'repeat',
            while: [{ type: 'state', entity_id: 'hm.fenster', equals: 'on' }],
            actions: [{ type: 'broadcast', text: 'Fenster offen' }],
            max: 10,
          },
        ],
        otherwise: [],
        match: 'all',
      },
      entities,
      scenes
    );
    expect(satz).toContain(
      'solange Fenster Küche ist on: Durchsage (höchstens 10×)'
    );
  });

  it('liest die neuen Auslöser als Sätze, nicht als Kennungen', () => {
    const satz = ablaufSatz(
      {
        triggers: [
          { type: 'presence', person: 'livia', event: 'arrives', zone: 'schule' },
          { type: 'weather_warning', min_severity: 'Severe' },
        ],
        conditions: [],
        actions: [{ type: 'notify', title: 'x' }],
        otherwise: [],
        match: 'all',
      },
      entities,
      scenes
    );
    expect(satz).toContain('Livia kommt bei Schule an');
    expect(satz).toContain('eine neue Wetterwarnung eintrifft (ab «schwer»)');
  });
});

test('der Stromausfall-Auslöser liest sich als Satz', () => {
  // «power_restore» stünde sonst roh in der Liste - und die Karte soll
  // sich lesen lassen wie ein Satz, nicht wie eine Konfiguration.
  const satz = ablaufSatz(
    {
      triggers: [{ type: 'power_restore' }],
      conditions: [],
      actions: [{ type: 'command', entity_id: 'hue.flur', command: 'turn_off' }],
      otherwise: [],
      match: 'all',
    },
    entities,
    scenes
  );
  expect(satz).toContain('der Strom zurückkommt');
});

describe('befehlWort', () => {
  it('sagt «stumm» an der Box und «Signal aus» am Melder', () => {
    // Derselbe Befehl, zwei Bedeutungen: An einer Box ist `mute` der
    // Ton weg, während die Musik weiterläuft. An einem Rauchmelder ist
    // es der Knopf, der den heulenden Summer beruhigt (Punkt 543) - und
    // «Rauchmelder Flur stumm» liest sich dort wie eine Lautstärke.
    const box = { id: 'b', kind: 'media_player' } as Entity;
    const melder = { id: 'm', kind: 'binary_sensor' } as Entity;
    expect(befehlWort('mute', box)).toBe('stumm');
    expect(befehlWort('mute', melder)).toBe('Signal aus');
  });

  it('kommt ohne Gerät aus', () => {
    // Die Listenzeile hat nicht immer eines zur Hand.
    expect(befehlWort('turn_off')).toBe('aus');
    expect(befehlWort('sound_alarm')).toBe('Signal geben');
  });
});

describe('Jahreszeit an der Zeitbedingung (Punkt 598)', () => {
  it('liest «MM-DD» als Tag.Monat und tippt es zurück', () => {
    expect(monatstagText('12-01')).toBe('1.12.');
    expect(monatstagText('01-06')).toBe('6.1.');
    expect(monatstagText('')).toBe('');
    expect(monatstagAusText('1.12.')).toBe('12-01');
    expect(monatstagAusText('01.12')).toBe('12-01');
    expect(monatstagAusText('6. 1.')).toBe('01-06');
    expect(monatstagAusText('12-01')).toBe('12-01');
    expect(monatstagAusText('')).toBe('');
    // Unsinn bleibt sichtbar stehen statt still zu verschwinden.
    expect(monatstagAusText('Dezember')).toBe('Dezember');
    expect(monatstagAusText('32.1.')).toBe('32.1.');
  });

  it('steht im Satz', () => {
    const satz = ablaufSatz(
      {
        triggers: [{ type: 'time', at: '17:00' }],
        conditions: [{ type: 'time', from: '12-01', to: '01-06' }],
        actions: [{ type: 'command', entity_id: 'hue.flur', command: 'turn_on' }],
        otherwise: [],
        match: 'all',
      },
      entities,
      scenes
    );
    expect(satz).toContain('vom 1.12. bis 6.1.');
  });
});

describe('Schritt «Ablauf» (Punkt 597)', () => {
  const satz = (action: Record<string, unknown>) =>
    ablaufSatz(
      {
        triggers: [{ type: 'time', at: '20:00' }],
        conditions: [],
        actions: [action],
        otherwise: [],
        match: 'all',
      },
      entities,
      scenes
    );
  it('sagt, ob der andere startet, ruht oder umgeschaltet wird', () => {
    expect(satz({ type: 'automation', automation_id: 'flur' })).toContain('Ablauf «flur» starten');
    expect(satz({ type: 'automation', automation_id: 'flur', do: 'snooze', until: '06:00' })).toContain(
      'Ablauf «flur» ruhen lassen bis 06:00'
    );
    expect(satz({ type: 'automation', automation_id: 'flur', do: 'snooze', minutes: 180 })).toContain(
      'ruhen lassen 180 Min'
    );
    expect(satz({ type: 'automation', automation_id: 'flur', do: 'enable' })).toContain('einschalten');
    expect(satz({ type: 'automation', automation_id: 'flur', do: 'disable' })).toContain('ausschalten');
  });
});
