import { offlineSatz } from './funkstille';

describe('offlineSatz', () => {
  it('macht bei einer Store Mut statt sie abzuschreiben', () => {
    // Der gemeldete Fall: «geht nicht, da diese in der App als nicht
    // verfügbar angezeigt wird» - dabei ging es die ganze Zeit.
    const satz = offlineSatz(
      { integration: 'overkiz', commands: ['open', 'close', 'stop'] },
      'vor 5 Min.',
    );
    expect(satz).toContain('steuern geht trotzdem');
    expect(satz).toContain('vor 5 Min.');
  });

  it('bleibt ehrlich, wo Drücken wirklich nichts bringt', () => {
    // Eine Lampe am Netz, die nicht antwortet, ist nicht zu erreichen -
    // da wäre «geht trotzdem» eine Lüge.
    expect(offlineSatz({ integration: 'hue', commands: ['turn_on'] }, null)).toBe(
      'nicht erreichbar',
    );
  });

  it('verspricht nichts, wo es nichts zu drücken gibt', () => {
    // Ein Fühler ohne Kommandos: Da hilft auch Funk-Nachsicht nicht.
    expect(offlineSatz({ integration: 'overkiz', commands: [] }, null)).toBe(
      'nicht erreichbar',
    );
  });

  it('nennt einen Fernseher, der die Anmeldung ablehnt, nicht «nicht erreichbar»', () => {
    // Gemeldet: «Der Beamer ist hier nicht erreichbar, obwohl er läuft.»
    const tv = { integration: 'androidtv', commands: ['turn_on'] };
    expect(offlineSatz({ ...tv, state: { state: 'off', paired: false } }, 'vor 2 Std.')).toBe(
      'nicht gekoppelt · Einstellungen → Verbindungen',
    );
    // Gekoppelt und trotzdem weg: Dann ist er aus (Punkt 768).
    expect(offlineSatz({ ...tv, state: { state: 'off', paired: true } }, null)).toBe('aus oder im Ruhezustand');
  });

  it('kommt ohne Zeitangabe aus', () => {
    expect(offlineSatz({ integration: 'overkiz', commands: ['open'] }, null)).toBe(
      'meldet sich nicht · steuern geht trotzdem',
    );
  });

  it('nennt einen schweigenden Beamer «aus» statt «nicht erreichbar»', () => {
    // Gemeldet: «nicht erreichbar, obwohl beide nur im Standby sind» -
    // ein ausgeschalteter Beamer ist nicht im Netz, und Einschalten geht.
    expect(
      offlineSatz({ integration: 'androidtv', commands: ['turn_on'], state: { paired: true } }, 'vor 5 Std.'),
    ).toBe('aus oder im Ruhezustand · zuletzt vor 5 Std.');
    expect(offlineSatz({ integration: 'playstation', commands: ['turn_on'] }, null)).toBe(
      'aus oder im Ruhezustand',
    );
    // Die fehlende Kopplung geht vor - dort hilft kein Einschalten.
    expect(
      offlineSatz({ integration: 'androidtv', commands: ['turn_on'], state: { paired: false } }, null),
    ).toContain('nicht gekoppelt');
  });
});
