import {
  istSyncBox,
  kannAutoAus,
  syncAutoAus,
  syncBoxZeile,
  syncDaten,
  syncEingaenge,
  syncEingangWahl,
  syncHelligkeit,
  syncModus,
  syncBelegt,
  syncKachelZeile,
  syncZeile,
  syncZusatz,
} from './syncbox';

const box = (state: Record<string, unknown>, available = true) => ({
  available,
  commands: ['turn_on', 'turn_off', 'toggle', 'select_input', 'set_mode', 'set_brightness', 'set_intensity'],
  state: {
    state: 'off',
    inputs: [
      { key: 'input1', name: 'Apple TV', connected: true },
      { key: 'input2', name: 'PlayStation', connected: true },
      { key: 'input3', name: '', connected: false },
      { key: 'input4', name: 'HDMI 4', connected: false },
    ],
    ...state,
  },
});

describe('die Hue Sync Box', () => {
  it('erkennt die Box am Befehl, den nur sie hat', () => {
    expect(istSyncBox(box({}))).toBe(true);
    // Eine Box mit altem Hub - oder ein gewöhnlicher Schalter - kann nur an und aus.
    expect(istSyncBox({ commands: ['turn_on', 'turn_off', 'toggle'] })).toBe(false);
  });

  it('listet die vier Eingänge mit Namen und zeigt, welcher läuft', () => {
    const eingaenge = syncEingaenge(box({ input_key: 'input2' }));
    expect(eingaenge.map((e) => e.name)).toEqual(['Apple TV', 'PlayStation', 'HDMI 3', 'HDMI 4']);
    expect(eingaenge.map((e) => e.aktiv)).toEqual([false, true, false, false]);
    expect(eingaenge.map((e) => e.verbunden)).toEqual([true, true, false, false]);
  });

  it('kommt ohne Liste vom Hub ohne Eingänge aus statt zu stolpern', () => {
    expect(syncEingaenge({ state: {} })).toEqual([]);
    expect(syncEingaenge({ state: { inputs: 'kaputt' } })).toEqual([]);
    expect(syncEingaenge({ state: { inputs: [null, { name: 'ohne Schlüssel' }] } })).toEqual([]);
  });

  it('sagt, was läuft und von wo - auch wenn nur durchgeleitet wird', () => {
    expect(syncZeile(box({ state: 'on', mode: 'video', sync_mode: 'video', input: 'Apple TV' }))).toBe('Video · Apple TV');
    expect(syncZeile(box({ state: 'on', mode: 'game', sync_mode: 'game', input: 'PlayStation' }))).toBe(
      'Spiel · PlayStation'
    );
    expect(syncZeile(box({ state: 'off', mode: 'passthrough', sync_mode: 'video', input: 'Apple TV' }))).toBe(
      'Aus · Apple TV'
    );
    expect(syncZeile(box({ state: 'on' }))).toBe('An');
    expect(syncZeile(box({}, false))).toBe('Nicht erreichbar');
  });

  it('nennt den Modus, der zuletzt lief, wenn gerade keiner läuft', () => {
    expect(syncModus(box({ mode: 'passthrough', sync_mode: 'music' }))).toBe('music');
    expect(syncModus(box({ mode: 'video' }))).toBe('video');
    expect(syncModus(box({ mode: 'powersave' }))).toBeNull();
  });

  it('gibt die Helligkeit als Anteil für den Schieber', () => {
    expect(syncHelligkeit(box({ brightness: 30 }))).toBeCloseTo(0.3);
    expect(syncHelligkeit(box({ brightness: 400 }))).toBe(1);
    expect(syncHelligkeit(box({}))).toBe(0.5);
  });

  it('sagt auf der Kachel, dass das Lichtspiel aus ist - nicht die PlayStation', () => {
    expect(syncKachelZeile(box({ state: 'on', sync_mode: 'game', input: 'PlayStation' }))).toBe('Spiel · PlayStation');
    // «Aus · PlayStation» las sich, als sei die Konsole aus.
    expect(syncKachelZeile(box({ state: 'off', sync_mode: 'game', input: 'PlayStation' }))).toBe(
      'Lichtspiel aus · PlayStation'
    );
    expect(syncKachelZeile(box({ state: 'on' }))).toBe('Lichtspiel läuft');
    expect(syncKachelZeile(box({ state: 'off' }))).toBe('Lichtspiel aus');
  });

  it('bietet im Editor immer vier Eingänge an, auch wenn die Box gerade nichts meldet', () => {
    expect(syncEingangWahl(box({})).map((e) => e.label)).toEqual(['Apple TV', 'PlayStation', 'HDMI 3', 'HDMI 4']);
    // Vom Strom: Einen Ablauf baut man trotzdem.
    expect(syncEingangWahl({ state: {} })).toEqual([
      { key: 'input1', label: 'HDMI 1' },
      { key: 'input2', label: 'HDMI 2' },
      { key: 'input3', label: 'HDMI 3' },
      { key: 'input4', label: 'HDMI 4' },
    ]);
  });

  it('gibt «ein» Eingang und Modus nur mit, wenn welche gewählt sind', () => {
    expect(syncDaten('turn_on', { syncInput: 'input2', syncMode: 'game' })).toEqual({ input: 'input2', mode: 'game' });
    expect(syncDaten('turn_on', { syncMode: 'video' })).toEqual({ mode: 'video' });
    // «wie er ist» ist der leere Schlüssel - er darf nicht als Eingang beim Hub landen.
    expect(syncDaten('turn_on', { syncInput: '', syncMode: '' })).toBeUndefined();
    // Eine gewöhnliche Lampe mit «ein» läuft hier unberührt durch.
    expect(syncDaten('turn_on', {})).toBeUndefined();
    expect(syncDaten('turn_off', { syncInput: 'input2' })).toBeUndefined();
  });

  it('gibt «nur Eingang» und «nur Modus» den Wert mit, der im Editor leuchtet', () => {
    expect(syncDaten('select_input', { syncInput: 'input3' })).toEqual({ input: 'input3' });
    expect(syncDaten('select_input', {})).toEqual({ input: 'input1' });
    expect(syncDaten('set_mode', { syncMode: 'music' })).toEqual({ mode: 'music' });
    expect(syncDaten('set_mode', {})).toEqual({ mode: 'video' });
  });

  it('nennt im Satz eines Ablaufs den Eingang beim Namen', () => {
    expect(syncZusatz({ input: 'input2', mode: 'game' }, box({}))).toBe(' (PlayStation, Spiel)');
    expect(syncZusatz({ input: 'input4' }, null)).toBe(' (HDMI 4)');
    expect(syncZusatz({}, box({}))).toBe('');
  });

  it('sagt bei einer gekoppelten Box, wie sie zur Bridge steht und wo sie spielt', () => {
    expect(
      syncBoxZeile({ host: '10.0.0.5', erreichbar: true, quelle: 'app', bridge: 'connected', bereich: 'Büro TV' })
    ).toBe('10.0.0.5 · verbunden · Bridge verbunden · Bereich «Büro TV»');
    expect(syncBoxZeile({ host: '10.0.0.5', erreichbar: true, quelle: 'config', bridge: 'busy' })).toBe(
      '10.0.0.5 · verbunden · Bridge belegt · aus der config.yaml'
    );
    // Ein Wort, das die App nicht kennt, steht da, wie die Box es sagt.
    expect(syncBoxZeile({ host: 'x', erreichbar: true, quelle: 'app', bridge: 'unauthorized' })).toContain(
      'Bridge: unauthorized'
    );
    // Vom Strom: kein alter Bridge-Stand, der beruhigt.
    expect(syncBoxZeile({ host: 'x', erreichbar: false, quelle: 'app', bridge: 'connected' })).toBe(
      'x · nicht erreichbar'
    );
  });

  it('zeigt die Wahl «wenn kein Bild mehr kommt» und fällt auf die Vorgabe des Hubs zurück', () => {
    expect(syncAutoAus(box({ auto_off: 'licht' }))).toBe('licht');
    expect(syncAutoAus(box({}))).toBe('beenden');
    expect(syncAutoAus(box({ auto_off: 'unsinn' }))).toBe('beenden');
    // Ein Hub von gestern kennt den Befehl nicht - dann steht die Wahl gar nicht da.
    expect(kannAutoAus(box({}))).toBe(false);
    expect(kannAutoAus({ commands: ['turn_on', 'select_input', 'set_auto_off'] })).toBe(true);
  });
});

describe('zwei Boxen an einer Bridge', () => {
  const belegt = (mehr: Record<string, unknown>, commands?: string[]) => ({
    ...box({ state: 'off', bridge: 'busy', ...mehr }),
    ...(commands ? { commands } : {}),
  });

  it('nennt die Box, die die Bridge hält, und bietet an, dort zu beenden', () => {
    const stand = syncBelegt(belegt({ busy_by: ['Sync Box Wohnzimmer'] }, ['turn_on', 'take_over']));
    expect(stand?.text).toContain('«Sync Box Wohnzimmer» spielt gerade');
    expect(stand?.uebernehmen).toBe(true);
    // Ein älterer Hub kennt den Befehl noch nicht: der Satz ja, der Knopf nein.
    expect(syncBelegt(belegt({ busy_by: ['Sync Box Wohnzimmer'] }))?.uebernehmen).toBe(false);
  });

  it('sagt, wenn es keine der eigenen Boxen ist - dann gibt es nichts zu drücken', () => {
    const stand = syncBelegt(belegt({ busy_by: [] }, ['turn_on', 'take_over']));
    expect(stand?.text).toContain('Hue-App');
    expect(stand?.uebernehmen).toBe(false);
  });

  it('schweigt, solange die Box selbst spielt oder die Bridge frei ist', () => {
    expect(syncBelegt(box({ state: 'on', bridge: 'streaming' }))).toBeNull();
    expect(syncBelegt(box({ state: 'off', bridge: 'connected' }))).toBeNull();
    expect(syncBelegt(box({ state: 'off', bridge: 'busy' }, false))).toBeNull();
  });

  it('schreibt es auf die Kachel, bevor jemand drückt', () => {
    expect(syncKachelZeile(belegt({ input: 'PlayStation', busy_by: ['Sync Box Wohnzimmer'] }))).toBe(
      'Bridge belegt · PlayStation'
    );
    // Läuft das eigene Lichtspiel, ist die Bridge nicht «belegt», sondern in Gebrauch.
    expect(syncKachelZeile(box({ state: 'on', sync_mode: 'game', bridge: 'streaming' }))).toBe('Spiel');
  });
});
