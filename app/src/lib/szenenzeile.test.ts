import { Scene } from '../api/types';
import {
  aktionenText,
  aktivWort,
  beendetMitAus,
  knopfLabel,
  laeuft,
  tippAktion,
  tippLabel,
  unterzeile,
} from './szenenzeile';

const szene = (patch: Partial<Scene> = {}): Scene => ({
  id: 'kino',
  name: 'Kino',
  icon: 'film',
  entity_ids: [],
  ...patch,
});

describe('aktionenText', () => {
  it('bildet die Mehrzahl statt «Aktion(en)»', () => {
    expect(aktionenText(szene({ entity_ids: ['a', 'b', 'c'] }))).toBe('3 Aktionen');
  });

  it('sagt im Einzelfall «1 Aktion»', () => {
    expect(aktionenText(szene({ entity_ids: ['a'] }))).toBe('1 Aktion');
  });

  it('zählt die Aktionen, wo es welche gibt – nicht die Geräte', () => {
    const scene = szene({
      entity_ids: ['a'],
      actions: [
        { entity_id: 'a', command: 'turn_on' },
        { entity_id: 'a', command: 'dim' },
      ],
    });
    expect(aktionenText(scene)).toBe('2 Aktionen');
  });

  it('verträgt eine Szene ganz ohne Aktionen', () => {
    expect(aktionenText(szene())).toBe('0 Aktionen');
  });
});

describe('unterzeile', () => {
  it('nennt den Raum zuerst', () => {
    expect(unterzeile(szene({ room: 'Wohnzimmer', entity_ids: ['a', 'b'] }))).toBe(
      'Wohnzimmer · 2 Aktionen'
    );
  });

  it('lässt den Raum weg, wo keiner steht', () => {
    expect(unterzeile(szene({ entity_ids: ['a'] }))).toBe('1 Aktion');
  });

  it('behandelt einen leeren Raum wie keinen', () => {
    expect(unterzeile(szene({ room: '  ', entity_ids: ['a'] }))).toBe('1 Aktion');
  });
});

describe('tippAktion', () => {
  it('startet eine Szene, die nicht läuft', () => {
    expect(tippAktion(szene())).toBe('starten');
  });

  it('nimmt eine laufende zurück', () => {
    expect(tippAktion(szene({ active: true }))).toBe('zuruecknehmen');
  });

  it('startet auch dann, wenn die Szene keinen Zustand hält', () => {
    // «Alles aus» steht nie «an» - ein zweiter Druck soll es wieder tun,
    // nicht rückgängig machen.
    expect(tippAktion(szene({ active: true, toggles: false }))).toBe('starten');
  });
});

describe('laeuft', () => {
  it('gilt nur für Szenen, die einen Zustand halten', () => {
    expect(laeuft(szene({ active: true }))).toBe(true);
    expect(laeuft(szene({ active: true, toggles: false }))).toBe(false);
    expect(laeuft(szene())).toBe(false);
  });
});

describe('tippLabel', () => {
  it('sagt Vorlesegeräten, was passiert', () => {
    expect(tippLabel(szene())).toBe('Kino starten');
    expect(tippLabel(szene({ active: true }))).toBe('Kino zurücknehmen');
  });
});

describe('Szenen mit Ausgang (Punkt 791)', () => {
  const buero = (patch: Partial<Scene> = {}) =>
    szene({ name: 'PS zocken', exit_mode: 'off', active: true, ...patch });

  it('der zweite Druck auf «Alles ausschalten» heisst beenden, nicht zurücknehmen', () => {
    expect(tippAktion(buero())).toBe('beenden');
    expect(tippLabel(buero())).toBe('PS zocken beenden');
  });

  it('eine Szene mit «Zurück wie vorher» wird weiter zurückgenommen', () => {
    expect(tippAktion(szene({ active: true, exit_mode: 'restore' }))).toBe('zuruecknehmen');
    expect(tippAktion(szene({ active: true }))).toBe('zuruecknehmen');
  });

  it('eine Szene, die nicht aktiv ist, wird gestartet – auch mit Ausgang', () => {
    expect(tippAktion(buero({ active: false }))).toBe('starten');
    expect(tippLabel(buero({ active: false }))).toBe('PS zocken starten');
  });

  it('«Löst nur aus» kennt kein Beenden, auch wenn ein altes Feld daliegt', () => {
    expect(tippAktion(buero({ toggles: false }))).toBe('starten');
  });

  it('beendetMitAus erkennt nur «off»', () => {
    expect(beendetMitAus(buero())).toBe(true);
    expect(beendetMitAus(szene())).toBe(false);
    expect(beendetMitAus(szene({ exit_mode: 'restore' }))).toBe(false);
  });

  it('knopfLabel sagt dem Vorlesegerät, was der nächste Druck tut', () => {
    expect(knopfLabel(szene())).toBe('Szene Kino');
    expect(knopfLabel(szene({ active: true }))).toBe('Szene Kino zurücknehmen');
    expect(knopfLabel(buero())).toBe('Szene PS zocken beenden');
  });

  it('knopfLabel nennt auf der Raumkarte den Raum', () => {
    expect(knopfLabel(szene(), 'Büro')).toBe('Szene Kino in Büro');
    expect(knopfLabel(buero(), 'Büro')).toBe('Szene PS zocken in Büro beenden');
  });

  it('die Liste sagt «läuft» bei Ausgang und «steht» sonst', () => {
    expect(aktivWort(buero())).toBe('läuft');
    expect(aktivWort(szene({ active: true }))).toBe('steht');
  });
});
