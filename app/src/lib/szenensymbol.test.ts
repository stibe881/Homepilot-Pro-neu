import { szenensymbolLesen } from './szenensymbol';

describe('szenensymbolLesen', () => {
  it('holt das Nintendo-Zeichen aus dem zweiten Satz', () => {
    // Die Ionicons haben keines - «Switch zocken» stünde sonst mit einem
    // Fragezeichen da.
    expect(szenensymbolLesen('mdi:nintendo-switch')).toEqual({ satz: 'mdi', name: 'nintendo-switch' });
  });

  it('lässt alle bisherigen Symbole, wie sie sind', () => {
    expect(szenensymbolLesen('logo-playstation')).toEqual({ satz: 'ion', name: 'logo-playstation' });
    expect(szenensymbolLesen('film-outline')).toEqual({ satz: 'ion', name: 'film-outline' });
  });

  it('nimmt ohne Angabe den Ersatz', () => {
    expect(szenensymbolLesen(undefined)).toEqual({ satz: 'ion', name: 'sparkles-outline' });
    expect(szenensymbolLesen('', 'sparkles')).toEqual({ satz: 'ion', name: 'sparkles' });
    expect(szenensymbolLesen('mdi:')).toEqual({ satz: 'ion', name: 'mdi:' });
  });
});
