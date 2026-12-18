import ionGlyphen from '@expo/vector-icons/build/vendor/react-native-vector-icons/glyphmaps/Ionicons.json';
import glyphen from '@expo/vector-icons/build/vendor/react-native-vector-icons/glyphmaps/MaterialCommunityIcons.json';

import { symbolNachName, szenensymbolLesen } from './szenensymbol';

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

describe('symbolNachName', () => {
  it('gibt «Spotify Büro» die Noten statt des allgemeinen Funkelns', () => {
    expect(symbolNachName('Spotify Büro')).toBe('musical-notes-outline');
    expect(symbolNachName('Musik im Flur')).toBe('musical-notes-outline');
  });

  it('lässt die bisherigen Namen bei ihrem Zeichen', () => {
    expect(symbolNachName('Switch zocken')).toBe('game-controller-outline');
    expect(symbolNachName('PS zocken')).toBe('game-controller-outline');
    expect(symbolNachName('Kino Büro')).toBe('film-outline');
    expect(symbolNachName('Gute Nacht')).toBe('moon-outline');
    expect(symbolNachName('Irgendwas')).toBe('sparkles-outline');
  });

  it('nennt nur Zeichen, die es in den Ionicons gibt', () => {
    for (const name of ['Spotify', 'zocken', 'Kino', 'Nacht', 'Morgen', 'Essen', 'x']) {
      expect(ionGlyphen).toHaveProperty(symbolNachName(name));
    }
  });
});
