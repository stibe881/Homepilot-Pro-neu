import { codeGruppiert, restzeit, verknuepfungsZeile } from './googlehome';

describe('Google Home verknüpfen', () => {
  it('zeigt den Code in zwei Gruppen, damit man ihn abtippen kann', () => {
    expect(codeGruppiert('01234567')).toBe('0123 4567');
    expect(codeGruppiert('123')).toBe('123');
  });

  it('sagt, wie lange der Code noch gilt, und nichts mehr, wenn er abgelaufen ist', () => {
    expect(restzeit(600_000, 0)).toBe('noch 10 Minuten gültig');
    expect(restzeit(600_000, 560_000)).toBe('noch unter einer Minute gültig');
    expect(restzeit(600_000, 600_000)).toBeNull();
  });

  it('nennt zuerst, was fehlt: die Einrichtung im Hub, dann die Verknüpfung', () => {
    expect(verknuepfungsZeile({ eingerichtet: false, projekt: '', verknuepfungen: [] })).toBe(
      'Im Hub noch nicht eingerichtet'
    );
    expect(verknuepfungsZeile({ eingerichtet: true, projekt: 'p', verknuepfungen: [] })).toBe(
      'Noch nicht mit Google Home verknüpft'
    );
    expect(
      verknuepfungsZeile({ eingerichtet: true, projekt: 'p', verknuepfungen: [{ benutzer: 'Stefan', seit: 1 }] })
    ).toBe('Verknüpft als Stefan');
  });
});
