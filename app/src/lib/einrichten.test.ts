import type { Entity } from '../api/types';

import { holbareGeraete, namensVorschlag, nachVerpackung, neuerRaumName, offeneGeraete, offenSatz } from './einrichten';

const RAEUME = ['Küche', 'Bad', 'Wohnzimmer'];

function geraet(teile: Partial<Entity>): Entity {
  return {
    id: 'x.y',
    name: 'Gerät',
    kind: 'light',
    integration: 'demo',
    available: true,
    commands: [],
    state: {},
    room: 'Küche',
    ...teile,
  } as Entity;
}

describe('nachVerpackung', () => {
  it('erkennt einen Herstellernamen', () => {
    expect(nachVerpackung('Aqara Door and Window Sensor P2', RAEUME)).toBe(true);
  });

  it('lässt einen selbst vergebenen Namen in Ruhe', () => {
    // Kurz genug, oder er nennt ein Zimmer - beides spricht dafür, dass
    // ihn ein Mensch vergeben hat.
    expect(nachVerpackung('Fenster Bad', RAEUME)).toBe(false);
    expect(nachVerpackung('Küche Deckenlicht hinten links', RAEUME)).toBe(false);
  });
});

describe('offeneGeraete', () => {
  it('stellt die ohne Raum voran', () => {
    // Eine Kachel ohne Zimmer taucht in keiner Raumansicht auf, und
    // genau dort sucht man sie.
    const offen = offeneGeraete(
      [
        geraet({ id: 'a', name: 'Aqara Door and Window Sensor P2', room: 'Bad' }),
        geraet({ id: 'b', name: 'Neue Lampe', room: null }),
      ],
      RAEUME,
    );
    expect(offen.map((e) => e.entity.id)).toEqual(['b', 'a']);
    expect(offen[0].grund).toBe('raum');
    expect(offen[1].grund).toBe('name');
  });

  it('lässt Wetter und Alarm weg', () => {
    // Sie haben keinen Raum und brauchen keinen.
    const offen = offeneGeraete(
      [geraet({ kind: 'weather', room: null }), geraet({ kind: 'alarm', room: null })],
      RAEUME,
    );
    expect(offen).toEqual([]);
  });

  it('bleibt still, wenn alles eingerichtet ist', () => {
    expect(offeneGeraete([geraet({ name: 'Küche Licht' })], RAEUME)).toEqual([]);
  });
});

describe('offenSatz', () => {
  it('zählt beide Sorten getrennt', () => {
    const offen = offeneGeraete(
      [
        geraet({ id: 'a', room: null }),
        geraet({ id: 'b', room: null }),
        geraet({ id: 'c', name: 'Aqara Door and Window Sensor P2' }),
      ],
      RAEUME,
    );
    expect(offenSatz(offen)).toBe('2 ohne Raum, 1 mit dem Namen aus der Verpackung');
  });

  it('sagt nichts, wo nichts ist', () => {
    expect(offenSatz([])).toBe('');
  });
});

describe('namensVorschlag', () => {
  it('setzt Raum und Art zusammen', () => {
    expect(namensVorschlag('Küche', 'light')).toBe('Küche Licht');
    expect(namensVorschlag('Bad', 'cover')).toBe('Bad Store');
  });

  it('kommt ohne Raum und ohne bekannte Art zurecht', () => {
    expect(namensVorschlag(null, 'light')).toBe('Licht');
    expect(namensVorschlag('Büro', 'etwas_neues')).toBe('Büro');
  });
});

describe('neuerRaumName', () => {
  it('nimmt ein eingetipptes Zimmer, das es noch nicht gibt', () => {
    // Gefragt war: «Wie kann ich die Sync Box nun im Büro anzeigen?» -
    // im Büro stand noch kein Gerät, und zur Wahl stehen nur Zimmer mit Geräten.
    expect(neuerRaumName('  Büro ', ['Wohnzimmer', 'Küche'])).toBe('Büro');
    expect(neuerRaumName('Zimmer   oben', [])).toBe('Zimmer oben');
  });

  it('bleibt bei der Schreibweise, die es schon gibt, statt ein zweites Zimmer anzulegen', () => {
    expect(neuerRaumName('büro', ['Wohnzimmer', 'Büro'])).toBe('Büro');
  });

  it('macht aus nichts kein Zimmer', () => {
    expect(neuerRaumName('   ', ['Büro'])).toBe('');
  });
});

describe('holbareGeraete', () => {
  const alle = [
    geraet({ id: 'a', name: 'Stehlampe', room: 'Bad' }),
    geraet({ id: 'b', name: 'Neue Steckdose', room: null }),
    geraet({ id: 'c', name: 'Deckenlicht', room: 'Küche' }),
    geraet({ id: 'd', name: 'Wetter', kind: 'weather', room: null }),
    geraet({ id: 'e', name: 'Box', room: 'Bad', rooms: ['Bad', 'Küche'] }),
  ];

  it('stellt zuoberst, was noch keinen Raum hat, und lässt weg, was schon im Zimmer ist', () => {
    const liste = holbareGeraete(alle, 'Küche');
    // Deckenlicht steht in der Küche, die Box zählt dort mit, und das
    // Wetter braucht keinen Raum.
    expect(liste.map((e) => e.entity.id)).toEqual(['b', 'a']);
    expect(liste[0].von).toBeNull();
    expect(liste[1].von).toBe('Bad');
  });

  it('sucht nach Gerät und nach dem Raum, aus dem es käme', () => {
    expect(holbareGeraete(alle, 'Wohnzimmer', 'steck').map((e) => e.entity.id)).toEqual(['b']);
    expect(holbareGeraete(alle, 'Wohnzimmer', 'bad').map((e) => e.entity.id)).toEqual(['e', 'a']);
  });
});
