import { istSyncBox, syncEingaenge, syncHelligkeit, syncModus, syncZeile } from './syncbox';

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
});
