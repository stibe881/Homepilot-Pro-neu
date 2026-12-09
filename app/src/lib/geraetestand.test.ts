import fs from 'fs';
import path from 'path';

import type { HubSettings } from '../api/types';
import { type Geraetestand, einstellungenMit } from './geraetestand';

const bisher: HubSettings = {
  url: 'http://hub.local:8123',
  token: 't-stefan',
  name: 'Stefan',
  theme: 'dark',
  appSymbol: 'Pink',
  panel: true,
  grundriss: true,
  dichte: 'luftig',
  kindPanel: null,
  hausStart: true,
  locked: ['lock.haustuer'],
};

/** Was der Bildschirm hält, wenn niemand etwas umgestellt hat. */
const stand: Geraetestand = {
  theme: 'dark',
  panel: true,
  appSymbol: 'Pink',
  grundriss: true,
  hausStart: true,
};

describe('einstellungenMit', () => {
  it('trägt «Mit dem 3D-Haus öffnen» durch das Speichern von Name und Adresse (Punkt 782)', () => {
    // Der Fall: Am Wandtablet ändert jemand die Hub-Adresse - und danach
    // macht es wieder auf der Startseite auf.
    const neu = einstellungenMit(
      bisher,
      { url: 'http://192.168.1.20:8123', token: 't-stefan', name: 'Flur' },
      stand
    );
    expect(neu.hausStart).toBe(true);
    expect(neu.url).toBe('http://192.168.1.20:8123');
    expect(neu.name).toBe('Flur');
  });

  it('behält beim Speichern, was sonst am Gerät steht - auch die Kachelgrösse', () => {
    // Die Aufzählung von Hand hatte `dichte` vergessen: Wer seinen Namen
    // änderte, hatte danach wieder Kacheln in Normalgrösse.
    const neu = einstellungenMit(bisher, { url: bisher.url, token: bisher.token, name: 'Stefano' }, stand);
    expect(neu.dichte).toBe('luftig');
    expect(neu.locked).toEqual(['lock.haustuer']);
    expect(neu).toEqual({ ...bisher, name: 'Stefano' });
  });

  it('trägt «Mit dem 3D-Haus öffnen» durch das Abmelden - der Schalter gehört dem Gerät', () => {
    // Abgemeldet wird die Person, nicht das Tablet: Wer sich danach
    // anmeldet, findet es so vor, wie es eingerichtet war.
    const neu = einstellungenMit(null, { url: bisher.url, token: '', name: 'Stefan' }, stand);
    expect(neu.token).toBe('');
    expect(neu.hausStart).toBe(true);
    expect(neu.grundriss).toBe(true);
    expect(neu.panel).toBe(true);
  });

  it('trägt «Mit dem 3D-Haus öffnen» durch den Scan eines neuen QR-Codes', () => {
    const gescannt = { ...bisher, url: 'http://neu.local:8123', token: 't-neu' };
    const neu = einstellungenMit(
      gescannt,
      { url: gescannt.url, token: gescannt.token, name: gescannt.name },
      stand
    );
    expect(neu.hausStart).toBe(true);
    expect(neu.token).toBe('t-neu');
  });

  it('nimmt den Stand des Bildschirms vor dem, was abgelegt war', () => {
    // Der Bildschirm hält den neueren Wert - wer den Schalter eben
    // ausgeschaltet hat, bekommt ihn durch ein Speichern nicht zurück.
    const neu = einstellungenMit(
      bisher,
      { url: bisher.url, token: bisher.token, name: bisher.name },
      { ...stand, hausStart: false, grundriss: false }
    );
    expect(neu.hausStart).toBe(false);
    expect(neu.grundriss).toBe(false);
  });
});

describe('SettingsScreen', () => {
  it('baut die Einstellungen nirgends von Hand zusammen - kein Speichern verliert ein Feld', () => {
    // Jedes `onSave(` schreibt die ganzen Einstellungen dieses Geräts.
    // Erlaubt sind zwei Formen: das Bisherige mit einem geänderten Wert
    // (`{ ...initial, … }`) oder `einstellungenMit(…)`. Ein Objekt, das
    // seine Felder selbst aufzählt, vergisst früher oder später eines -
    // zuletzt die Kachelgrösse, und beinahe «Mit dem 3D-Haus öffnen».
    const quelle = fs.readFileSync(
      path.join(__dirname, '..', 'screens', 'SettingsScreen.tsx'),
      'utf-8'
    );
    const aufrufe = [...quelle.matchAll(/onSave\(\s*([^\n]*)/g)].map((treffer) => treffer[1]);
    // Sonst prüfte der Test bei einem umbenannten Rückruf still nichts.
    expect(aufrufe.length).toBeGreaterThanOrEqual(9);
    const vonHand = aufrufe.filter(
      (anfang) => !anfang.startsWith('{ ...initial,') && !anfang.startsWith('einstellungenMit(')
    );
    expect(vonHand).toEqual([]);
  });
});
