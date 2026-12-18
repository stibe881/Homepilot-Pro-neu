import glyphen from '@expo/vector-icons/build/vendor/react-native-vector-icons/glyphmaps/MaterialCommunityIcons.json';

import { szenensymbolLesen } from './szenensymbol';

describe('szenensymbolLesen', () => {
  it('holt das Nintendo-Zeichen aus dem zweiten Satz', () => {
    // Die Ionicons haben keines - «Switch zocken» stünde sonst mit einem
    // Fragezeichen da.
    expect(szenensymbolLesen('mdi:nintendo-switch')).toEqual({ satz: 'mdi', name: 'nintendo-switch' });
  });

  it('holt das Spotify-Zeichen aus dem zweiten Satz, und die Glyphe gibt es in der Schrift', () => {
    // «Spotify Büro» (Punkt 793): Ohne die Glyphe in der mitgelieferten
    // Schrift stünde die Szene mit einem Fragezeichen da.
    const symbol = szenensymbolLesen('mdi:spotify');
    expect(symbol).toEqual({ satz: 'mdi', name: 'spotify' });
    expect(glyphen).toHaveProperty(symbol.name);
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
