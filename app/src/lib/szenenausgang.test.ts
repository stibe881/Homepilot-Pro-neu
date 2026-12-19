import { Entity, Scene } from '../api/types';
import { snapshotAction } from './szenen';
import {
  AUSGANG_WAHLEN,
  ausgangEntwurf,
  ausgangErklaerung,
  beendenMeldung,
  danachAktion,
  druckMeldung,
  nichtsEinHinweis,
  schaltetEtwasEin,
  helligkeitZahl,
  szeneBeenden,
  szeneDruecken,
  ausgangFelder,
  ausgangVon,
  naechstesNachsehen,
} from './szenenausgang';

const licht = { entity_id: 'light.decke', command: 'turn_on' as const };

describe('ausgangVon', () => {
  it('liest «off» und behandelt alles andere als «restore»', () => {
    expect(ausgangVon({ exit_mode: 'off' })).toBe('off');
    expect(ausgangVon({ exit_mode: 'restore' })).toBe('restore');
    expect(ausgangVon({})).toBe('restore');
    expect(ausgangVon(undefined)).toBe('restore');
    expect(ausgangVon({ exit_mode: 'unsinn' as never })).toBe('restore');
  });
});

describe('ausgangEntwurf', () => {
  it('trägt den Ausgang und das «Danach» aus der gespeicherten Szene in den Entwurf', () => {
    const entwurf = ausgangEntwurf({ exit_mode: 'off', exit_actions: [licht] });
    expect(entwurf.exitMode).toBe('off');
    expect(entwurf.exitActions).toHaveLength(1);
    expect(entwurf.exitActions[0].entity_id).toBe('light.decke');
  });

  it('eine ältere Szene ohne die Felder wird «restore» und leer', () => {
    expect(ausgangEntwurf({})).toEqual({ exitMode: 'restore', exitActions: [] });
  });

  it('ein Warte-Schritt im «Danach» bleibt ein Warte-Schritt', () => {
    const entwurf = ausgangEntwurf({
      exit_mode: 'off',
      exit_actions: [{ command: 'wait', data: { seconds: 5 } }, licht],
    });
    expect(entwurf.exitActions).toHaveLength(2);
    expect(entwurf.exitActions[0].command).toBe('wait');
    expect(entwurf.exitActions[0].seconds).toBe(5);
  });
});

describe('ausgangFelder', () => {
  it('schickt beide Felder immer mit, auch bei «restore» und leer', () => {
    expect(ausgangFelder({ toggles: true })).toEqual({ exit_mode: 'restore', exit_actions: [] });
  });

  it('«Löst nur aus» schickt restore und nichts – das «Danach» bleibt nicht hängen', () => {
    const felder = ausgangFelder({
      toggles: false,
      exitMode: 'off',
      exitActions: [{ entity_id: 'light.decke', command: 'turn_on' }],
    });
    expect(felder).toEqual({ exit_mode: 'restore', exit_actions: [] });
  });

  it('«Alles ausschalten» geht als off zum Hub, das «Danach» als Aktionsliste', () => {
    const felder = ausgangFelder({
      exitMode: 'off',
      exitActions: [{ entity_id: 'light.decke', command: 'turn_on' }],
    });
    expect(felder.exit_mode).toBe('off');
    expect(felder.exit_actions.map((aktion) => aktion.entity_id)).toEqual(['light.decke']);
    expect(felder.exit_actions[0].command).toBe('turn_on');
  });

  it('ein Warte-Schritt im «Danach» geht ohne Entität zum Hub', () => {
    const felder = ausgangFelder({
      exitMode: 'off',
      exitActions: [{ entity_id: 'wait-1', command: 'wait', seconds: 5 }],
    });
    expect(felder.exit_actions).toHaveLength(1);
    expect(felder.exit_actions[0].command).toBe('wait');
    expect(felder.exit_actions[0].data?.seconds).toBe(5);
  });

  it('ein unbekannter Wert wird «restore»', () => {
    expect(ausgangFelder({ exitMode: 'x' as never }).exit_mode).toBe('restore');
  });
});

describe('Wahl im Editor', () => {
  it('bietet genau die zwei Wahlen in dieser Reihenfolge', () => {
    expect(AUSGANG_WAHLEN.map((w) => w.key)).toEqual(['restore', 'off']);
    expect(AUSGANG_WAHLEN.map((w) => w.label)).toEqual(['Zurück wie vorher', 'Alles ausschalten']);
  });

  it('erklärt «Alles ausschalten» mit dem Standby und «restore» mit dem Zustand von vorher', () => {
    expect(ausgangErklaerung('off')).toContain('Standby');
    expect(ausgangErklaerung('restore')).toContain('vorher');
    expect(ausgangErklaerung(undefined)).toBe(ausgangErklaerung('restore'));
  });
});

describe('naechstesNachsehen', () => {
  const szene = (patch: Partial<Scene>) =>
    ({ id: 'a', name: 'A', icon: 'x', entity_ids: [], ...patch }) as Scene;

  it('nimmt die kleinste Frist einer aktiven Szene und gibt eine Sekunde zu', () => {
    expect(
      naechstesNachsehen([
        szene({ active: true, recheck_in: 90 }),
        szene({ id: 'b', active: true, recheck_in: 30 }),
      ])
    ).toBe(31_000);
  });

  it('ignoriert Szenen, die nicht aktiv sind – ihre Frist sagt nichts', () => {
    expect(naechstesNachsehen([szene({ active: false, recheck_in: 5 })])).toBeNull();
  });

  it('ohne Frist kein Zeitgeber – kein Takt im Leerlauf', () => {
    expect(naechstesNachsehen([])).toBeNull();
    expect(naechstesNachsehen([szene({ active: true })])).toBeNull();
    expect(naechstesNachsehen([szene({ active: true, recheck_in: null })])).toBeNull();
    expect(naechstesNachsehen([szene({ active: true, recheck_in: Number.NaN })])).toBeNull();
  });

  it('deckelt eine lange Frist und verträgt eine abgelaufene', () => {
    expect(naechstesNachsehen([szene({ active: true, recheck_in: 99_999 })])).toBe(601_000);
    expect(naechstesNachsehen([szene({ active: true, recheck_in: -3 })])).toBe(1_000);
  });
});

describe('Meldungen nach einem Druck', () => {
  it('ein_uebergangener_druck_meldet_nichts_was_nicht_geschehen_ist', () => {
    expect(druckMeldung('Zocken', { busy: true })).toBeNull();
    expect(beendenMeldung({ busy: true })).toBeNull();
  });

  it('sagt_beendet_zurueckgenommen_oder_gestellt_je_nach_antwort', () => {
    expect(druckMeldung('Zocken', { reverted: true, ended: true })).toBe('«Zocken» beendet');
    expect(druckMeldung('Kino', { reverted: true })).toBe('«Kino» zurückgenommen');
    expect(druckMeldung('Kino', { reverted: false })).toBe('«Kino» gestellt');
    expect(druckMeldung('Kino', null)).toBe('«Kino» gestellt');
    expect(beendenMeldung({ ended: true })).toBe('Szene beendet');
    expect(beendenMeldung(null)).toBe('Szene beendet');
  });
});

describe('Alles ausschalten an einer Szene, die nichts einschaltet', () => {
  it('eine_szene_nur_aus_schaltet_nichts_ein', () => {
    expect(schaltetEtwasEin([{ entity_id: 'a', command: 'turn_off' }])).toBe(false);
    expect(
      schaltetEtwasEin([{ entity_id: 'a', command: 'set_brightness', data: { brightness: 0 } }])
    ).toBe(false);
    expect(schaltetEtwasEin([])).toBe(false);
  });

  it('an_helligkeit_farbe_und_abspielen_schalten_etwas_ein', () => {
    expect(schaltetEtwasEin([{ entity_id: 'a', command: 'turn_on' }])).toBe(true);
    expect(
      schaltetEtwasEin([{ entity_id: 'a', command: 'set_brightness', data: { brightness: 40 } }])
    ).toBe(true);
    expect(schaltetEtwasEin([{ entity_id: 'a', command: 'set_color', data: {} }])).toBe(true);
    expect(schaltetEtwasEin([{ entity_id: 'a', command: 'play_url' }])).toBe(true);
    expect(schaltetEtwasEin([{ entity_id: 'a', command: 'activate' }])).toBe(true);
  });

  it('eine_kleine_helligkeit_ist_noch_ein_und_nur_null_oder_weniger_ist_aus', () => {
    const hell = (brightness: unknown) =>
      schaltetEtwasEin([{ entity_id: 'a', command: 'set_brightness', data: { brightness } }]);
    expect(hell(1)).toBe(true);
    expect(hell(3)).toBe(true);
    expect(hell('3')).toBe(true);
    expect(hell(0)).toBe(false);
    expect(hell('0')).toBe(false);
    expect(hell(-5)).toBe(false);
  });

  it('eine_unleserliche_helligkeit_gilt_wie_im_hub_als_ein', () => {
    const hell = (data: Record<string, unknown> | undefined) =>
      schaltetEtwasEin([{ entity_id: 'a', command: 'set_brightness', data }]);
    expect(hell({ brightness: 'hell' })).toBe(true);
    // Number(...) machte aus diesen dreien eine Null - und damit «aus».
    expect(hell({ brightness: null })).toBe(true);
    expect(hell({ brightness: '' })).toBe(true);
    expect(hell({ brightness: [] })).toBe(true);
    expect(hell({})).toBe(true);
    expect(hell(undefined)).toBe(true);
  });

  it('helligkeitZahl_liest_zahlen_und_zahlentexte_sonst_null', () => {
    expect(helligkeitZahl(40)).toBe(40);
    expect(helligkeitZahl(' 40 ')).toBe(40);
    expect(helligkeitZahl('1e2')).toBe(100);
    expect(helligkeitZahl(NaN)).toBeNull();
    expect(helligkeitZahl(Infinity)).toBeNull();
    expect(helligkeitZahl('0x10')).toBeNull();
    expect(helligkeitZahl(undefined)).toBeNull();
    expect(helligkeitZahl({})).toBeNull();
  });

  it('der_hinweis_steht_nur_bei_alles_ausschalten_mit_aktionen_ohne_einschalten', () => {
    const nurAus = [{ entity_id: 'a', command: 'turn_off' }];
    expect(nichtsEinHinweis('off', nurAus)).toContain('schaltet nichts ein');
    expect(nichtsEinHinweis('restore', nurAus)).toBeNull();
    expect(nichtsEinHinweis('off', [])).toBeNull();
    expect(nichtsEinHinweis('off', [{ entity_id: 'a', command: 'turn_on' }])).toBeNull();
  });
});

describe('danachAktion', () => {
  const lampe = (state: string, extra: Partial<Entity> = {}) =>
    ({
      id: 'l',
      kind: 'light',
      name: 'Decke',
      integration: 'demo',
      state: { state },
      commands: ['turn_on', 'turn_off'],
      available: true,
      ...extra,
    }) as unknown as Entity;

  it('eine_dunkle_lampe_unter_danach_wird_eingeschaltet_nicht_ausgeschaltet', () => {
    expect(danachAktion(lampe('off')).command).toBe('turn_on');
    // In der Szene selbst bleibt es beim jetzigen Zustand.
    expect(snapshotAction(lampe('off')).command).toBe('turn_off');
  });

  it('eine_brennende_lampe_behaelt_ihre_vorgabe', () => {
    expect(danachAktion(lampe('on')).command).toBe('turn_on');
  });

  it('ein_dunkler_beamer_wird_unter_danach_eingeschaltet_statt_pausiert', () => {
    const beamer = lampe('off', { kind: 'media_player' as Entity['kind'] });
    expect(snapshotAction(beamer).command).toBe('pause');
    expect(danachAktion(beamer).command).toBe('turn_on');
  });

  it('geraete_die_sich_nicht_einschalten_lassen_behalten_die_vorgabe', () => {
    const store = lampe('closed', { kind: 'cover' as Entity['kind'], commands: ['open', 'close'] });
    expect(danachAktion(store).command).toBe(snapshotAction(store).command);
  });
});

describe('Vom Druck zur Meldung', () => {
  const hubMit = (antwort: unknown) => {
    const post = jest.fn().mockResolvedValue(antwort);
    return { hub: { post } as unknown as Parameters<typeof szeneDruecken>[0], post };
  };

  it('beenden_ruft_revert_ohne_fallback_und_meldet_beendet', async () => {
    const { hub, post } = hubMit({ ended: true });
    expect(await szeneBeenden(hub, 'app 1/x')).toBe('Szene beendet');
    // Der Pfad ist maskiert, und `still` heisst: keine eigene Fehlermeldung des Clients.
    expect(post).toHaveBeenCalledWith('/api/scenes/app%201%2Fx/revert', undefined, { still: true });
  });

  it('beenden_meldet_nichts_wenn_der_hub_den_druck_uebergangen_hat', async () => {
    expect(await szeneBeenden(hubMit({ busy: true }).hub, 'a')).toBeNull();
  });

  it('druecken_ruft_toggle_und_meldet_nach_der_antwort_des_hubs', async () => {
    const { hub, post } = hubMit({ ended: true });
    expect(await szeneDruecken(hub, { id: 'a b', name: 'Kino' })).toBe('«Kino» beendet');
    expect(post).toHaveBeenCalledWith('/api/scenes/a%20b/toggle', undefined, { still: true });
    expect(await szeneDruecken(hubMit({}).hub, { id: 'a', name: 'Kino' })).toBe('«Kino» gestellt');
    expect(await szeneDruecken(hubMit({ reverted: true }).hub, { id: 'a', name: 'Kino' })).toBe(
      '«Kino» zurückgenommen'
    );
  });

  it('druecken_meldet_nichts_bei_busy_und_gibt_einen_fehler_weiter', async () => {
    expect(await szeneDruecken(hubMit({ busy: true }).hub, { id: 'a', name: 'Kino' })).toBeNull();
    const kaputt = { post: jest.fn().mockRejectedValue(new Error('Hub nicht erreichbar')) };
    await expect(
      szeneDruecken(kaputt as unknown as Parameters<typeof szeneDruecken>[0], { id: 'a', name: 'K' })
    ).rejects.toThrow('Hub nicht erreichbar');
  });
});
