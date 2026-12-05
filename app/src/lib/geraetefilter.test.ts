/**
 * Die vier Fragen der Geräteseite: nicht erreichbar, Batterie, ohne
 * Raum, ausgeblendet – und die Reihenfolgen dazu.
 */
import { Entity } from '../api/types';
import {
  SORTIERUNGEN,
  geraeteAbschnitte,
  passtFilter,
  sortiereGeraete,
  sortierungsWort,
  zustandKurz,
} from './geraetefilter';

const geraet = (patch: Partial<Entity>): Entity =>
  ({
    id: 'x',
    kind: 'light',
    name: 'X',
    integration: 'demo',
    state: {},
    commands: [],
    available: true,
    ...patch,
  }) as Entity;

describe('passtFilter', () => {
  it('findet, was nicht mehr antwortet', () => {
    expect(passtFilter(geraet({ available: false }), 'offline', [])).toBe(true);
    expect(passtFilter(geraet({}), 'offline', [])).toBe(false);
  });

  it('zählt schwache und fast leere Batterien', () => {
    expect(passtFilter(geraet({ state: { low_battery: true } }), 'batterie', [])).toBe(true);
    expect(passtFilter(geraet({ state: { battery: 20 } }), 'batterie', [])).toBe(true);
    expect(passtFilter(geraet({ state: { battery: 80 } }), 'batterie', [])).toBe(false);
  });

  it('findet Heimatlose und Ausgeblendete', () => {
    expect(passtFilter(geraet({ room: undefined }), 'ohne-raum', [])).toBe(true);
    expect(passtFilter(geraet({ room: 'Küche' }), 'ohne-raum', [])).toBe(false);
    expect(passtFilter(geraet({ id: 'weg' }), 'ausgeblendet', ['weg'])).toBe(true);
  });
});

describe('sortiereGeraete', () => {
  const art = (entity: Entity) => (entity.kind === 'light' ? 'Licht' : 'Sensor');
  const liste = [
    geraet({ id: 'a', name: 'Zeta', room: 'Bad', last_seen: 300 }),
    geraet({ id: 'b', name: 'Alpha', room: 'Küche', kind: 'sensor', last_seen: 100 }),
    geraet({ id: 'c', name: 'Mitte', room: 'Bad', last_seen: undefined }),
  ];

  it('lässt «selbst» unangetastet – die gezogene Reihenfolge gilt', () => {
    expect(sortiereGeraete(liste, 'selbst', art).map((e) => e.id)).toEqual(['a', 'b', 'c']);
  });

  it('sortiert nach Raum, dann Name', () => {
    expect(sortiereGeraete(liste, 'raum', art).map((e) => e.id)).toEqual(['c', 'a', 'b']);
  });

  it('stellt beim Stumm-Sortieren die nie Gesehenen ganz nach oben', () => {
    // Vor den Ferien will man die Liste «wer meldet sich am längsten
    // nicht» – wer *nie* gesehen wurde, ist der dringendste Fall.
    expect(sortiereGeraete(liste, 'gesehen', art).map((e) => e.id)).toEqual(['c', 'b', 'a']);
  });
});


// ── «Batterie» meint Batterien, nicht Akkus ─────────────────────────────


describe('Batterie-Filter und Telefone', () => {
  it('zeigt keine Personen, auch nicht mit leerem Telefon', () => {
    // Der Filter beantwortet «wo muss ich eine Batterie wechseln?».
    // Ein Telefon wird geladen - und stünde mit 9 Prozent zuoberst.
    const person = {
      id: 'geofence.oma',
      kind: 'binary_sensor',
      name: 'Oma',
      integration: 'geofence',
      state: { state: 'away', place: null, source: 'life360', battery: 9 },
      commands: [],
      available: true,
    } as unknown as Entity;
    expect(passtFilter(person, 'batterie', [])).toBe(false);
    // Unter «offline» oder ohne Filter taucht sie weiterhin auf - dort
    // ist sie ein Gerät wie jedes andere.
    expect(passtFilter(person, '', [])).toBe(true);
  });

  it('lässt echte Batteriegeräte durch', () => {
    const melder = {
      id: 'hm.rauchmelder',
      kind: 'binary_sensor',
      name: 'Rauchmelder',
      integration: 'hm',
      state: { low_battery: true },
      commands: [],
      available: true,
    } as unknown as Entity;
    expect(passtFilter(melder, 'batterie', [])).toBe(true);
  });
});

describe('sortierungsWort', () => {
  it('nennt jede Sortierung beim Namen', () => {
    // Der Knopf zeigt dieses Wort, das Blatt darunter dieselbe Liste -
    // zwei Fassungen davon hiessen, dass der Knopf «nach Art» sagt und
    // die Liste «Nach Gerätetyp» anhakt.
    // «Eigene Reihenfolge» steht nicht mehr zur Wahl (Punkt 759).
    expect(sortierungsWort('selbst')).toBe('');
    expect(sortierungsWort('raum')).toBe('Nach Raum');
    expect(SORTIERUNGEN.map((eintrag) => eintrag.key)).toEqual([
      'raum',
      'art',
      'gesehen',
    ]);
  });
});

describe('geraeteAbschnitte', () => {
  const art = (e: Entity) => (e.kind === 'light' ? 'Licht' : 'Store');
  const liste = [
    geraet({ id: 'a', name: 'A', room: 'Bad' }),
    geraet({ id: 'b', name: 'B', room: 'Bad', kind: 'cover' }),
    geraet({ id: 'c', name: 'C', room: 'Küche' }),
    geraet({ id: 'd', name: 'D', room: null }),
  ];

  it('gliedert nach Raum und stellt, was keinen hat, unter «Ohne Raum»', () => {
    const abschnitte = geraeteAbschnitte(sortiereGeraete(liste, 'raum', art), 'raum', art);
    expect(abschnitte.map((a) => [a.titel, a.geraete.map((g) => g.id)])).toEqual([
      ['Bad', ['a', 'b']],
      ['Küche', ['c']],
      ['Ohne Raum', ['d']],
    ]);
  });

  it('gliedert nach Art, wenn so sortiert ist', () => {
    const abschnitte = geraeteAbschnitte(sortiereGeraete(liste, 'art', art), 'art', art);
    expect(abschnitte.map((a) => a.titel)).toEqual(['Licht', 'Store']);
  });

  it('lässt «lange nicht gesehen» am Stück - dort ist die Reihenfolge die Auskunft', () => {
    const abschnitte = geraeteAbschnitte(liste, 'gesehen', art);
    expect(abschnitte).toHaveLength(1);
    expect(abschnitte[0].titel).toBe('');
    expect(geraeteAbschnitte([], 'gesehen', art)).toEqual([]);
  });
});

describe('zustandKurz', () => {
  it('sagt in einem Wort, was das Gerät gerade tut', () => {
    expect(zustandKurz(geraet({ available: true, state: { state: 'on', brightness: 40 } }))).toBe('40 %');
    expect(zustandKurz(geraet({ available: true, state: { state: 'off' } }))).toBe('Aus');
    expect(zustandKurz(geraet({ available: true, kind: 'sensor', state: { value: 21.5, unit: '°C' } }))).toBe('21.5 °C');
    expect(zustandKurz(geraet({ available: true, kind: 'cover', state: { position: 0 } }))).toBe('Zu');
  });

  it('nennt ein stummes Gerät zuerst stumm', () => {
    expect(zustandKurz(geraet({ available: false, state: { state: 'on' } }))).toBe('Nicht erreichbar');
  });
});
