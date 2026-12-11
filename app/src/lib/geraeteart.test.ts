/**
 * Wofür ein Gerät steht – die Zuordnung, an der die Abläufe hängen.
 *
 * Der Fall, den diese Tests festhalten: Eine zusammengefasste Leuchte
 * sieht in der Liste aus wie ein weiteres Licht, ist aber die
 * Fernbedienung für fünf. Wer das nicht sieht, schaltet im Ablauf einen
 * einzelnen Spot statt der Deckenlampe.
 */
import { readFileSync } from 'fs';
import { join } from 'path';

import type { Entity } from '../api/types';
import {
  ART_GEMELDET,
  GERAETEARTEN,
  artGewaehlt,
  artNachWahl,
  artWaehlbar,
  deviceKindIcon,
  deviceKindLabel,
  geraeteartMuster,
  isTelevision,
  kachelHerkunft,
  melderArt,
  stoppZiel,
  zeigtStopp,
} from './geraeteart';

function geraet(teile: Partial<Entity>): Entity {
  return {
    id: 'x.y',
    kind: 'light',
    name: 'Gerät',
    integration: 'demo',
    state: {},
    commands: [],
    available: true,
    ...teile,
  } as Entity;
}

describe('isTelevision', () => {
  it('erkennt den Fernseher an den Knöpfen, nicht am Hersteller', () => {
    expect(isTelevision(geraet({ kind: 'media_player', commands: ['play', 'launch_app'] }))).toBe(true);
    expect(isTelevision(geraet({ kind: 'media_player', commands: ['play', 'dpad_up'] }))).toBe(true);
  });

  it('lässt den Chromecast eine Box sein', () => {
    // Er kann nur Ton abspielen – und genau dafür braucht ihn die Durchsage.
    const cast = geraet({
      kind: 'media_player',
      integration: 'google_cast',
      commands: ['play', 'pause', 'play_url'],
    });
    expect(isTelevision(cast)).toBe(false);
  });

  it('behauptet bei fehlender Befehlsliste nichts', () => {
    // Diese Prüfung läuft über jedes Medien-Gerät. Ein einziger
    // Ausrutscher darüber nähme den ganzen Player von der Startseite.
    const kaputt = geraet({ kind: 'media_player', commands: undefined as never });
    expect(isTelevision(kaputt)).toBe(false);
  });

  it('gilt nur für Medien-Geräte', () => {
    expect(isTelevision(geraet({ kind: 'light', commands: ['launch_app'] }))).toBe(false);
  });
});

describe('deviceKindLabel', () => {
  it('unterscheidet Leuchte, Licht und Teil einer Leuchte', () => {
    expect(deviceKindLabel(geraet({ kind: 'light', integration: 'group' })))
      .toBe('Leuchte (mehrere Lampen)');
    expect(deviceKindLabel(geraet({ kind: 'light', combined_into: 'group.decke' })))
      .toBe('Licht (Teil einer Leuchte)');
    expect(deviceKindLabel(geraet({ kind: 'light' }))).toBe('Licht');
  });

  it('nennt die Melderart, wenn der Hub sie mitschickt', () => {
    const melder = (klasse: string) =>
      deviceKindLabel(geraet({ kind: 'binary_sensor', state: { device_class: klasse } }));
    expect(melder('motion')).toBe('Bewegungsmelder');
    expect(melder('contact')).toBe('Fenster-/Türkontakt');
    expect(melder('smoke')).toBe('Rauchmelder');
    expect(melder('moisture')).toBe('Wassermelder');
  });

  it('sagt Türe und Fenster, wo die Integration es weiss', () => {
    // «Fenster-/Türkontakt» bleibt für Homematic, das den Unterschied
    // nicht kennt. Zigbee und Matter kennen ihn - und an der
    // Alarmanlage entscheidet genau er, was nachts mitwacht.
    const melder = (klasse: string) =>
      deviceKindLabel(geraet({ kind: 'binary_sensor', state: { device_class: klasse } }));
    expect(melder('door')).toBe('Türkontakt');
    expect(melder('window')).toBe('Fensterkontakt');
    expect(melder('vibration')).toBe('Erschütterungsmelder');
    expect(melder('occupancy')).toBe('Präsenzmelder');
  });

  it('sagt bei unklarer Melderart lieber das Allgemeine', () => {
    expect(deviceKindLabel(geraet({ kind: 'binary_sensor' }))).toBe('Melder');
  });

  it('trennt Anwesenheit von Bewegung – und vom WLAN', () => {
    // Anwesenheit sagt, ob jemand zuhause ist – nicht, ob sich etwas
    // bewegt. Und ein Gerät im WLAN ist beides nicht: Das iPad hängt
    // auch dann im Netz, wenn alle weg sind.
    expect(deviceKindLabel(geraet({ kind: 'binary_sensor', integration: 'geofence' })))
      .toBe('Anwesenheit');
    expect(deviceKindLabel(geraet({ kind: 'binary_sensor', integration: 'unifi' })))
      .toBe('Gerät im WLAN');
  });

  it('erkennt den Messwert notfalls an der Einheit', () => {
    expect(deviceKindLabel(geraet({ kind: 'sensor', state: { unit: '°C' } })))
      .toBe('Temperaturfühler');
    expect(deviceKindLabel(geraet({ kind: 'sensor', state: { device_class: 'power' } })))
      .toBe('Verbrauchsmessung');
    expect(deviceKindLabel(geraet({ kind: 'sensor' }))).toBe('Messwert');
  });

  it('spricht die Sprache der Wohnung, nicht die des Hubs', () => {
    expect(deviceKindLabel(geraet({ kind: 'vacuum' }))).toBe('Saugroboter');
    expect(deviceKindLabel(geraet({ kind: 'cover' }))).toBe('Store / Rollladen');
    expect(deviceKindLabel(geraet({ kind: 'switch', integration: 'helpers' }))).toBe('Merker');
  });

  it('lässt sich von einer unbekannten Art nicht aus der Ruhe bringen', () => {
    expect(deviceKindLabel(geraet({ kind: 'irgendwas' }))).toBe('Gerät');
  });
});

describe('deviceKindIcon', () => {
  it('gibt Fernseher und Box verschiedene Symbole', () => {
    expect(deviceKindIcon(geraet({ kind: 'media_player', commands: ['launch_app'] })))
      .toBe('tv-outline');
    expect(deviceKindIcon(geraet({ kind: 'media_player', commands: ['play'] })))
      .toBe('musical-notes-outline');
  });

  it('gibt der PlayStation den Controller, nicht den Fernseher (Punkt 643)', () => {
    // Für den Hub ein Bildschirm mit Steuerkreuz, im Haushalt eine
    // Spielkonsole - so heisst sie im Wähler und so sieht sie aus.
    const ps = geraet({
      kind: 'media_player',
      integration: 'playstation',
      state: { has_screen: true },
      commands: ['dpad_up', 'cross'],
    });
    expect(deviceKindIcon(ps)).toBe('game-controller-outline');
    expect(deviceKindLabel(ps)).toBe('Spielkonsole');
    expect(geraeteartMuster()).toContainEqual({
      label: 'Spielkonsole',
      icon: 'game-controller-outline',
    });
  });

  it('nennt die Hue Sync Box ein Lichtspiel, keine Steckdose', () => {
    // Punkt 754: Für den Hub ist sie ein Schalter - im Zimmer stand sie
    // darum unter «Schalter / Steckdose».
    const box = geraet({ kind: 'switch', commands: ['turn_on', 'turn_off', 'select_input'] });
    expect(deviceKindLabel(box)).toBe('Lichtspiel');
    expect(deviceKindIcon(box)).toBe('color-filter-outline');
    expect(deviceKindLabel(geraet({ kind: 'switch', commands: ['turn_on'] }))).toBe('Schalter / Steckdose');
  });

  it('nennt einen als Licht gemeldeten Drucker beim gewählten Namen', () => {
    // Punkt 757: Der Hub führt ihn nach der Wahl als Schalter.
    const drucker = geraet({ kind: 'switch', native_kind: 'light', device_art: 'drucker', commands: ['turn_on'] });
    expect(deviceKindLabel(drucker)).toBe('Drucker');
    expect(deviceKindIcon(drucker)).toBe('print-outline');
    expect(artWaehlbar(drucker)).toBe(true);
    expect(artNachWahl(drucker, null)).toBe('light');
    expect(artNachWahl(drucker, 'ventilator')).toBe('switch');
  });

  it('bietet die Wahl nur an, wo eine Integration raten musste', () => {
    expect(artWaehlbar(geraet({ kind: 'cover' }))).toBe(false);
    expect(artWaehlbar(geraet({ kind: 'light', integration: 'group' }))).toBe(false);
    expect(artWaehlbar(geraet({ kind: 'switch', commands: ['select_input'] }))).toBe(false);
  });

  it('kennt den Bildschirm - «Monitore» sind kein Licht', () => {
    // Gemeldet mit Bild: «Monitore – Licht», mit Glühbirne.
    const monitore = geraet({ kind: 'switch', native_kind: 'light', device_art: 'bildschirm', name: 'Monitore' });
    expect(deviceKindLabel(monitore)).toBe('Bildschirm');
    expect(deviceKindIcon(monitore)).toBe('desktop-outline');
  });

  it('hakt im Blatt an, was gilt - auch wenn der Hub es aus dem Namen geschlossen hat', () => {
    expect(artGewaehlt('drucker', 'drucker')).toBe(true);
    expect(artGewaehlt('licht', 'drucker')).toBe(false);
    // «Wie gemeldet» gilt, wenn nichts gewählt und nichts geraten ist - oder wenn es ausdrücklich gewählt wurde.
    expect(artGewaehlt(ART_GEMELDET, null)).toBe(true);
    expect(artGewaehlt(ART_GEMELDET, undefined)).toBe(true);
    expect(artGewaehlt(ART_GEMELDET, ART_GEMELDET)).toBe(true);
    expect(artGewaehlt(ART_GEMELDET, 'bildschirm')).toBe(false);
  });

  it('nennt «wie gemeldet» mit demselben Wort wie der Hub', () => {
    const quelle = readFileSync(join(__dirname, '../../../hub/homepilot/core/geraeteart.py'), 'utf8');
    expect(quelle).toContain(`GEMELDET = "${ART_GEMELDET}"`);
  });

  it('führt dieselben Arten wie der Hub', () => {
    // Die Wahl geht an den Hub, und der kennt nur seine eigene Liste
    // (core/geraeteart.py) - eine Art, die nur hier stünde, fiele dort
    // wortlos auf «wie gemeldet» zurück.
    const quelle = readFileSync(join(__dirname, '../../../hub/homepilot/core/geraeteart.py'), 'utf8');
    const block = quelle.slice(quelle.indexOf('ARTEN: dict'), quelle.indexOf('WAEHLBAR'));
    const imHub = [...block.matchAll(/^\s+"([a-z]+)": EntityKind\.(LIGHT|SWITCH)/gm)].map((m) => `${m[1]}:${m[2].toLowerCase()}`);
    expect(imHub).toEqual(GERAETEARTEN.map((art) => `${art.key}:${art.kind}`));
  });

  it('hat für jede Art ein Symbol', () => {
    const arten = ['light', 'switch', 'binary_sensor', 'sensor', 'cover', 'lock',
                   'vacuum', 'camera', 'button', 'alarm', 'alert', 'appliance',
                   'weather', 'calendar', 'media_player', 'unbekannt'];
    for (const kind of arten) {
      expect(deviceKindIcon(geraet({ kind }))).toBeTruthy();
    }
  });

  it('zeigt bei einem Messwert, was er misst', () => {
    // Punkt 611: Feuchte, Leistung, CO₂ und Helligkeit sahen überall
    // gleich aus - ausgerechnet am Wandpanel-Grundriss, wo das Symbol
    // das Einzige ist, was man sieht. Erst die Geräteklasse, sonst die
    // Einheit - mit demselben Schlüssel wie das Wort dazu.
    expect(deviceKindIcon(geraet({ kind: 'sensor', state: { device_class: 'humidity' } })))
      .toBe('water-outline');
    expect(deviceKindIcon(geraet({ kind: 'sensor', state: { unit: '°C' } })))
      .toBe('thermometer-outline');
    expect(deviceKindIcon(geraet({ kind: 'sensor', state: { unit: 'W' } })))
      .toBe('flash-outline');
    expect(deviceKindIcon(geraet({ kind: 'sensor', state: { unit: 'lx' } })))
      .toBe('sunny-outline');
    expect(deviceKindIcon(geraet({ kind: 'sensor', state: { unit: 'ppm' } })))
      .toBe('leaf-outline');
    // Ein Batteriestand in Prozent ist kein Wasser: Die Klasse geht vor.
    expect(deviceKindIcon(geraet({ kind: 'sensor', state: { device_class: 'battery', unit: '%' } })))
      .toBe('battery-half-outline');
    expect(deviceKindIcon(geraet({ kind: 'sensor' }))).toBe('speedometer-outline');
  });

  it('liefert je Art ein Muster für Musterblatt und Symboltest', () => {
    const muster = geraeteartMuster();
    expect(muster.length).toBeGreaterThan(20);
    expect(muster).toContainEqual({ label: 'Bewegungsmelder', icon: 'walk-outline' });
    expect(muster).toContainEqual({ label: 'Feuchtefühler', icon: 'water-outline' });
  });
});

describe('Lichtszenen der Bridge', () => {
  it('heissen «Lichtszene» und nicht «Szene»', () => {
    // Die Szenen des Hubs stehen in der App an anderer Stelle. Zwei
    // Dinge desselben Namens nebeneinander sind eines zu viel.
    const szene = geraet({ kind: 'scene', integration: 'hue', commands: ['activate'] });
    expect(deviceKindLabel(szene)).toBe('Lichtszene');
    expect(deviceKindIcon(szene)).toBe('color-palette-outline');
  });
});

describe('zeigtStopp', () => {
  const box = (state: string, commands: string[] = ['play', 'pause', 'turn_off']) =>
    geraet({ kind: 'media_player', commands, state: { state } });

  it('steht auf Boxen mit laufender oder pausierter Sitzung', () => {
    expect(zeigtStopp(box('playing'))).toBe(true);
    // Gerade die pausierte Sitzung besetzt die Box, ohne dass man es
    // hört - dort ist Stopp am wertvollsten.
    expect(zeigtStopp(box('paused'))).toBe(true);
    expect(zeigtStopp(box('buffering'))).toBe(true);
  });

  it('fehlt im Leerlauf - da gibt es nichts zu beenden', () => {
    expect(zeigtStopp(box('idle'))).toBe(false);
    expect(zeigtStopp(box('off'))).toBe(false);
  });

  it('fehlt, wo Pause schon das Ende ist (Spotify, Radio)', () => {
    // Beide kennen kein turn_off: Ihre Pause beendet die Wiedergabe.
    expect(zeigtStopp(box('playing', ['play', 'pause', 'play_on']))).toBe(false);
  });
});

describe('melderArt', () => {
  const kontakt = geraet({
    id: 'z2m.balkontuere',
    kind: 'binary_sensor',
    state: { device_class: 'door' },
  });

  it('nennt Wort und Symbol zu einem Sensor der Alarmanlage', () => {
    const art = melderArt(
      { entity_id: 'z2m.balkontuere', kind: 'binary_sensor', device_class: 'door' },
      [kontakt]
    );
    expect(art.label).toBe('Türkontakt');
    expect(art.icon).toBe('log-in-outline');
  });

  it('zieht die volle Entität der knappen Liste vor', () => {
    // Der Geofence ist ein binärer Melder wie jeder andere - dass er
    // Anwesenheit meldet und keine Bewegung, weiss nur die Entität.
    const geofence = geraet({
      id: 'geofence.zuhause',
      kind: 'binary_sensor',
      integration: 'geofence',
    });
    const art = melderArt(
      { entity_id: 'geofence.zuhause', kind: 'binary_sensor', device_class: null },
      [geofence]
    );
    expect(art.label).toBe('Anwesenheit');
  });

  it('kommt auch ohne die Entität zu einer Antwort', () => {
    // Die Liste der Alarmanlage kommt vom Hub und kann Geräte nennen,
    // die in der Entitätenliste dieses Bildschirms fehlen. Dann lieber
    // die Art aus den mitgelieferten Feldern als gar keine.
    const art = melderArt(
      { entity_id: 'fehlt.im.haus', kind: 'binary_sensor', device_class: 'motion' },
      []
    );
    expect(art.label).toBe('Bewegungsmelder');
  });
});

describe('kachelHerkunft', () => {
  const store = (patch: Partial<Entity>): Entity =>
    ({
      id: 'overkiz.x',
      kind: 'cover',
      name: 'Sofa',
      integration: 'overkiz',
      state: {},
      commands: [],
      available: true,
      ...patch,
    }) as Entity;

  it('nennt den Raum, wenn es einen gibt', () => {
    expect(kachelHerkunft(store({ room: 'Wohnzimmer' }))).toBe('Wohnzimmer');
  });

  it('sagt bei fehlendem Raum genau das - nicht «overkiz»', () => {
    // Gefragt aus dem Haus: «Weshalb steht bei manchen Storen das Zimmer
    // und bei manchen die Integration?» Der Name eines Programmteils ist
    // keine Auskunft über ein Gerät.
    expect(kachelHerkunft(store({ room: null }))).toBe('ohne Raum');
    expect(kachelHerkunft(store({}))).toBe('ohne Raum');
  });

  it('nennt Art und Raum, wo Gerät und Raum gleich heissen', () => {
    // Zuerst stand hier nur die Art: «Essbereich» über «Essbereich» ist
    // dieselbe Auskunft zweimal. Aus dem Haus kam dazu, dass die Zeile
    // damit als Einzige die Frage «wo steht das?» nicht mehr
    // beantwortet - und die Kachel aussieht, als hätte sie keinen Raum.
    expect(kachelHerkunft(store({ name: 'Essbereich', room: 'Essbereich' }))).toBe(
      'Store / Rollladen · Essbereich'
    );
    // Gross- und Kleinschreibung zählt dabei nicht; hingeschrieben wird
    // der Raum so, wie er im Haus heisst.
    expect(kachelHerkunft(store({ name: 'Terrasse', room: 'terrasse' }))).toBe(
      'Store / Rollladen · terrasse'
    );
  });
});

describe('stoppZiel', () => {
  const box = (name: string, state: string) =>
    geraet({
      id: `cast.${name}`,
      name,
      kind: 'media_player',
      integration: 'google_cast',
      commands: ['play', 'pause', 'turn_off', 'play_url'],
      state: { state },
    });
  const spotify = (state: string, device: string | null) =>
    geraet({
      id: 'spotify.player',
      name: 'Spotify',
      kind: 'media_player',
      integration: 'spotify',
      commands: ['play', 'pause', 'play_playlist', 'play_on'],
      state: { state, device },
    });

  it('beendet die Box, auf der die gezeigte Quelle spielt', () => {
    // Der Fall von der Startseite: Dort steht meist Spotify in der
    // Karte, nicht die Box - und Spotify kennt kein Aus. Vorher fehlte
    // der Knopf deshalb genau dort, wo im Zimmer einer steht.
    const kueche = box('Nest Küche', 'idle');
    const ziel = stoppZiel(spotify('playing', 'Nest Küche'), [kueche], 'Nest Küche');
    expect(ziel?.id).toBe('cast.Nest Küche');
  });

  it('nimmt die gezeigte Box selbst, wenn eine dasteht', () => {
    const wohnzimmer = box('Wohnzimmer', 'playing');
    expect(stoppZiel(wohnzimmer, [wohnzimmer], null)?.id).toBe('cast.Wohnzimmer');
  });

  it('bleibt weg, solange die Quelle nichts spielt', () => {
    const kueche = box('Nest Küche', 'idle');
    expect(stoppZiel(spotify('idle', 'Nest Küche'), [kueche], 'Nest Küche')).toBeNull();
  });

  it('bleibt weg, wenn die Quelle keine Box nennt', () => {
    // Spotify auf dem Handy eines Gastes: Der Hub kennt die Box nicht,
    // und ein Knopf, der nichts erreicht, ist schlimmer als keiner.
    expect(stoppZiel(spotify('playing', null), [box('Nest Küche', 'idle')], null)).toBeNull();
  });

  it('bleibt weg, wenn die genannte Box kein Aus kennt', () => {
    const ohneAus = geraet({
      id: 'sonos.bad',
      name: 'Bad',
      kind: 'media_player',
      commands: ['play', 'pause'],
      state: { state: 'playing' },
    });
    expect(stoppZiel(spotify('playing', 'Bad'), [ohneAus], 'Bad')).toBeNull();
  });

  it('beendet auch eine pausierte Sitzung - die besetzt die Box lautlos', () => {
    const kueche = box('Nest Küche', 'paused');
    expect(stoppZiel(spotify('paused', 'Nest Küche'), [kueche], 'Nest Küche')?.id).toBe(
      'cast.Nest Küche'
    );
  });
});
