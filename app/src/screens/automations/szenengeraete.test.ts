/**
 * Welche Geräte in eine Szene dürfen – und was sich mit ihnen anstellen
 * lässt.
 *
 * Der Fall: In den Abläufen stand jedes Gerät zur Auswahl, in den Szenen
 * nur ein Teil. Die Ablauf-Auswahl filtert nämlich gar nicht, die
 * Szenen-Auswahl prüfte gegen eine von Hand gepflegte Liste von
 * Gerätearten. Wer eine vergass – Kameras –, dessen Gerät verschwand.
 */
import { Entity } from '../../api/types';
import { PRIVATSPHAERE_AUS, PRIVATSPHAERE_EIN, STUMM_AUS, STUMM_EIN } from '../../lib/szenen';
import {
  appsVon,
  baseCommandOptions,
  boxenVon,
  commandOptions,
  imSchnappschuss,
  isSceneDevice,
  mischenMoeglich,
  playlistWahl,
  playlistsVon,
  radioWahl,
  sendersVon,
  zieltemperaturStandard,
  zieltemperaturen,
} from './szenengeraete';

const geraet = (kind: string, commands: string[], state = {}): Entity =>
  ({
    id: `x.${kind}`,
    name: kind,
    kind,
    integration: 'x',
    commands,
    state,
  }) as unknown as Entity;

const schluessel = (entity: Entity) => baseCommandOptions(entity).map((o) => o.key);

describe('isSceneDevice', () => {
  it('nimmt eine Kamera mit Privatsphäre-Schalter auf', () => {
    // Der Anlass: «eine Szene, bei der die Kamera die Privatsphäre
    // aktiviert und Musik läuft.»
    expect(isSceneDevice(geraet('camera', ['set_privacy']))).toBe(true);
  });

  it('lässt eine Kamera ohne diesen Schalter draussen', () => {
    expect(isSceneDevice(geraet('camera', []))).toBe(false);
  });

  it('nimmt einen Melder auf, der selbst Lärm machen kann', () => {
    // Punkt 544, gemeldet im Haus: «Ich kann in den Abläufen nicht
    // machen, dass wenn etwas passiert, der Rauchwarnmelder ein Signal
    // gibt.» Er stand dort nicht zur Wahl, weil ein Melder für den Hub
    // nur meldete - Befehle hatte er keine.
    const melder = geraet('binary_sensor', ['sound_alarm', 'silence_alarm'], {
      device_class: 'smoke',
    });
    expect(isSceneDevice(melder)).toBe(true);
    expect(schluessel(melder)).toEqual(['sound_alarm', 'silence_alarm']);
  });

  it('lässt den Melder ohne Sirene weiterhin draussen', () => {
    // Und das ist die halbe Sache: Ob er Lärm machen kann, hängt am
    // Modell. Ein Knopf «Signal geben» an einem Melder, der keine
    // Sirene hat, wäre eine Attrappe.
    expect(isSceneDevice(geraet('binary_sensor', [], { device_class: 'smoke' }))).toBe(false);
  });

  it('nimmt weiterhin Licht, Schalter, Storen, Schloss, Boxen, Sauger und Alarm', () => {
    expect(isSceneDevice(geraet('light', ['turn_on', 'turn_off']))).toBe(true);
    expect(isSceneDevice(geraet('switch', ['turn_on', 'turn_off']))).toBe(true);
    expect(isSceneDevice(geraet('cover', ['open', 'close']))).toBe(true);
    expect(isSceneDevice(geraet('lock', ['lock', 'unlock']))).toBe(true);
    expect(isSceneDevice(geraet('media_player', ['play', 'pause']))).toBe(true);
    expect(isSceneDevice(geraet('vacuum', ['start', 'dock']))).toBe(true);
    expect(isSceneDevice(geraet('alarm', ['arm_night', 'disarm']))).toBe(true);
  });

  it('nimmt auch die Gegensprechanlage auf, die nur öffnen kann', () => {
    // Der Fall aus dem Haus: «Die Haustüre kann man nicht in einen
    // Ablauf integrieren.» Sie hat keinen Riegel - weder abschliessen
    // noch aufschliessen -, und damit fiel sie ganz aus der Liste.
    expect(isSceneDevice(geraet('lock', ['open_door']))).toBe(true);
  });

  it('nimmt eine Hue-Szene auf – sonst liesse sie sich in keine Szene legen', () => {
    expect(isSceneDevice(geraet('scene', ['activate']))).toBe(true);
  });

  it('nimmt auch eine Geräteart auf, die hier niemand eingetragen hat', () => {
    // Genau das war die Ursache: eine Liste, die veraltet. Was schalten
    // kann, gehört hinein – ohne dass jemand sie pflegen muss.
    expect(isSceneDevice(geraet('waermepumpe', ['turn_on', 'turn_off']))).toBe(true);
  });

  it('lässt draussen, was gar nichts kann', () => {
    expect(isSceneDevice(geraet('sensor', []))).toBe(false);
    expect(isSceneDevice(geraet('weather', []))).toBe(false);
    expect(isSceneDevice(geraet('appliance', []))).toBe(false);
  });
});

describe('baseCommandOptions', () => {
  it('bietet der Kamera beide Richtungen an', () => {
    expect(schluessel(geraet('camera', ['set_privacy']))).toEqual([
      PRIVATSPHAERE_EIN,
      PRIVATSPHAERE_AUS,
    ]);
  });

  it('bietet beim Schloss alles an, was es kann', () => {
    // Aufschliessen ist das eine, die Türe aufziehen das andere - und
    // die Gegensprechanlage kann nur das Letzte.
    expect(schluessel(geraet('lock', ['lock', 'unlock', 'unlatch']))).toEqual([
      'lock',
      'unlock',
      'unlatch',
    ]);
    expect(schluessel(geraet('lock', ['open_door']))).toEqual(['open_door']);
  });

  it('bietet nichts an, was das Gerät nicht kann', () => {
    // Der Hub weist einen unbekannten Befehl ab – ein Chip dafür wäre
    // ein Knopf, der nichts tut.
    expect(schluessel(geraet('cover', ['open']))).toEqual(['open']);
    expect(schluessel(geraet('lock', ['lock']))).toEqual(['lock']);
    expect(schluessel(geraet('alarm', ['arm_night', 'disarm']))).toEqual([
      'arm_night',
      'disarm',
    ]);
  });

  it('bietet «gedimmt» nur an, wo wirklich gedimmt werden kann', () => {
    expect(schluessel(geraet('light', ['turn_on', 'turn_off']))).toEqual([
      'turn_on',
      'turn_off',
    ]);
    expect(schluessel(geraet('light', ['turn_on', 'set_brightness', 'turn_off']))).toEqual([
      'turn_on',
      'set_brightness',
      'turn_off',
    ]);
  });

  it('bietet «Räume saugen» nur mit bekannten Räumen an', () => {
    const ohne = geraet('vacuum', ['start', 'dock', 'clean_rooms']);
    expect(schluessel(ohne)).toEqual(['start', 'dock']);
    const mit = geraet('vacuum', ['start', 'dock', 'clean_rooms'], {
      rooms: [{ id: 1, name: 'Küche' }],
    });
    expect(schluessel(mit)).toContain('clean_rooms');
  });

  it('gibt für einen Fühler eine leere Liste statt eines wirkungslosen Ein/Aus', () => {
    expect(schluessel(geraet('sensor', []))).toEqual([]);
  });
});

// ── Lautsprecher ─────────────────────────────────────────────────────────
// «Musik an / Musik aus» war alles. Für eine Szene «Kino» fehlten
// Lautstärke und was gespielt wird – beides kann der Hub längst.

const box = (commands: string[], state: Record<string, unknown> = {}) =>
  geraet('media_player', commands, state);

describe('Lautsprecher in einer Szene', () => {
  it('bietet Lautstärke und stumm an, wo das Gerät es kann', () => {
    expect(schluessel(box(['play', 'pause', 'set_volume', 'mute']))).toEqual([
      'play',
      'pause',
      'set_volume',
      STUMM_EIN,
      STUMM_AUS,
    ]);
  });

  it('bietet «ein» und «aus» nur beim Fernseher an', () => {
    // Eine Cast-Box hat keinen Netzschalter.
    expect(schluessel(box(['play', 'pause']))).toEqual(['play', 'pause']);
    expect(schluessel(box(['turn_on', 'turn_off', 'play', 'pause']))).toEqual([
      'turn_on',
      'turn_off',
      'play',
      'pause',
    ]);
  });

  it('macht aus der Playlist keinen zweiten Chip neben «Musik an»', () => {
    // Zwei Chips waren zwei Antworten auf dieselbe Frage: Wer «Musik an»
    // wählte, sah keine Playlist und suchte sie dort, wo sie nicht war.
    // Sie hängt jetzt an «Musik an» – `playlistWahl` sagt, ob es sie gibt.
    expect(schluessel(box(['play', 'play_playlist']))).toEqual(['play']);
    expect(
      schluessel(box(['play', 'play_playlist'], { playlists: ['Sonntagmorgen'] }))
    ).toEqual(['play']);
  });

  it('bietet die Playlist-Wahl nur an, wenn das Gerät welche meldet', () => {
    expect(playlistWahl(box(['play', 'play_playlist']))).toBe(false);
    expect(
      playlistWahl(box(['play', 'play_playlist'], { playlists: ['Sonntagmorgen'] }))
    ).toBe(true);
    // Eine Google-Home-Box kann keine Playlist starten – sie ist Ziel,
    // nicht Quelle.
    expect(playlistWahl(box(['play', 'pause'], { playlists: ['Sonntagmorgen'] }))).toBe(
      false
    );
  });

  it('fragt nach der Reihenfolge nur, wo sich mischen lässt', () => {
    expect(mischenMoeglich(box(['play', 'play_playlist', 'shuffle']))).toBe(true);
    expect(mischenMoeglich(box(['play', 'play_playlist']))).toBe(false);
  });

  it('bietet die App nur an, wenn der Fernseher welche kennt', () => {
    expect(schluessel(box(['play', 'launch_app']))).toEqual(['play']);
    expect(
      schluessel(
        box(['play', 'launch_app'], { apps: [{ name: 'Netflix', app: 'com.netflix.ninja' }] })
      )
    ).toContain('launch_app');
  });

  it('bietet eine Durchsage nur an, wo eine Tonadresse ankommt', () => {
    // Gewünscht im Haus: «Bei den Szenen soll man eine Durchsage machen
    // können, wenn man einen Speaker auswählt.» (Punkt 657)
    expect(schluessel(box(['play', 'pause', 'play_url']))).toContain('announce');
    // Ohne play_url (z.B. ein Fernseher ohne Cast) gibt es den Chip nicht.
    expect(schluessel(box(['turn_on', 'turn_off', 'play', 'pause']))).not.toContain('announce');
  });

  it('bietet die Tastenfolge nur an, wo der Hub sie kennt', () => {
    // Punkt 776: Die PlayStation startet keine App auf Zuruf - der Weg
    // zu Plex ist eine Folge von Tasten. Ein Fernseher ohne den Befehl
    // bekäme sonst ein Textfeld, das nichts tut.
    expect(schluessel(box(['turn_on', 'turn_off', 'key_sequence']))).toContain('key_sequence');
    expect(schluessel(box(['turn_on', 'turn_off']))).not.toContain('key_sequence');
  });
});

describe('playlistsVon und appsVon', () => {
  it('liest die Namen der Playlists', () => {
    expect(playlistsVon(box([], { playlists: ['A', 'B'] }))).toEqual(['A', 'B']);
  });

  it('verträgt fehlende oder unsinnige Angaben', () => {
    expect(playlistsVon(box([]))).toEqual([]);
    expect(playlistsVon(box([], { playlists: 'keine Liste' }))).toEqual([]);
    expect(appsVon(box([]))).toEqual([]);
  });

  it('wirft Apps ohne Paket-ID weg – auf ihnen liesse sich nichts starten', () => {
    const apps = appsVon(
      box([], {
        apps: [
          { name: 'Netflix', app: 'com.netflix.ninja' },
          { name: 'Kaputt' },
        ],
      })
    );
    expect(apps).toEqual([{ name: 'Netflix', app: 'com.netflix.ninja' }]);
  });
});

describe('boxenVon', () => {
  it('liest die Boxen, auf denen gespielt werden kann', () => {
    // Google-Home-Boxen tauchen genau hier auf: Sie starten selbst keine
    // Playlist, empfangen aber eine.
    expect(boxenVon(box([], { devices: ['Küche', 'Wohnzimmer'] }))).toEqual([
      'Küche',
      'Wohnzimmer',
    ]);
  });

  it('verträgt fehlende Angaben', () => {
    expect(boxenVon(box([]))).toEqual([]);
    expect(boxenVon(box([], { devices: 'keine Liste' }))).toEqual([]);
  });
});

describe('Lichtszenen der Bridge', () => {
  it('bieten genau eine Handlung an: aufrufen', () => {
    const szene = geraet('scene', ['activate']);
    expect(baseCommandOptions(szene)).toEqual([{ key: 'activate', label: 'aufrufen' }]);
  });

  it('bekommen kein «umschalten» – die Bridge kann eine Szene nicht zurücknehmen', () => {
    expect(commandOptions(geraet('scene', ['activate']), true)).toEqual([
      { key: 'activate', label: 'aufrufen' },
    ]);
  });
});

describe('imSchnappschuss', () => {
  it('sammelt Alarmanlage, Kamera und Lichtszene nicht von selbst ein', () => {
    // Jede aus demselben Grund: Was sie ungefragt in die Szene brächten,
    // hat niemand gewollt – «unscharf», «Privatsphäre aus», und eine
    // Hue-Szene, die gerade gar nicht gilt.
    expect(imSchnappschuss(geraet('alarm', ['disarm']))).toBe(false);
    expect(imSchnappschuss(geraet('camera', ['set_privacy']))).toBe(false);
    expect(imSchnappschuss(geraet('scene', ['activate']))).toBe(false);
  });

  it('lässt alles andere mit', () => {
    expect(imSchnappschuss(geraet('light', ['turn_on']))).toBe(true);
    expect(imSchnappschuss(geraet('cover', ['open']))).toBe(true);
  });
});

describe('Radio in Szenen und Abläufen', () => {
  const radio = (stations: string[]) =>
    geraet('media_player', ['play', 'pause', 'play_radio'], { stations });

  it('bietet «Radio» als eigenen Chip an', () => {
    // Ein Sender ist keine Playlist, die weiterläuft – er wird
    // eingeschaltet. Als Beilage zu «Musik an» wäre er am falschen Ort.
    expect(schluessel(radio(['SRF 3']))).toContain('play_radio');
  });

  it('lässt den Chip weg, wo kein Sender eingerichtet ist', () => {
    // Ein Chip, unter dem nichts steht, ist eine Attrappe.
    expect(schluessel(radio([]))).not.toContain('play_radio');
    expect(radioWahl(radio([]))).toBe(false);
    expect(radioWahl(radio(['SRF 3']))).toBe(true);
  });

  it('liest die Senderliste vom Gerät', () => {
    expect(sendersVon(radio(['SRF 3', 'Radio Pilatus']))).toEqual(['SRF 3', 'Radio Pilatus']);
    expect(sendersVon(geraet('media_player', ['play']))).toEqual([]);
  });

  it('nimmt den Radio-Player in die Geräteliste einer Szene', () => {
    expect(isSceneDevice(radio(['SRF 3']))).toBe(true);
  });
});


describe('Zieltemperatur', () => {
  const grill = (unit = '°C') =>
    geraet('appliance', ['turn_off', 'set_temperature'], { unit, state: 'running' });

  it('bietet die Zieltemperatur an, wo das Gerät sie kann', () => {
    // Der Anlass: Auf der Kachel liess sich das Ziel stellen, im Ablauf
    // nicht – «abends um 18:00 auf 110 °C vorheizen» ging nur von Hand
    // in der config.yaml.
    expect(schluessel(grill())).toContain('set_temperature');
  });

  it('lässt sie weg, wo das Gerät sie nicht kann', () => {
    // Ein Chip, den der Hub mit UnsupportedCommandError abweist, wäre
    // ein Knopf, der nichts tut.
    expect(schluessel(geraet('switch', ['turn_on', 'turn_off']))).not.toContain(
      'set_temperature'
    );
  });

  it('rechnet die Stufen in der Einheit des Geräts', () => {
    // 110 °C auf einem Fahrenheit-Grill wäre kalt.
    expect(zieltemperaturen(grill()).map((o) => o.label)).toContain('110 °C');
    expect(zieltemperaturen(grill('°F')).map((o) => o.label)).toContain('225 °F');
    expect(zieltemperaturen(grill('°F')).map((o) => o.label)).not.toContain('110 °F');
  });

  it('schlägt eine Grilltemperatur vor, keine zum Räuchern', () => {
    // Wer den Chip antippt und nicht weiterwählt, will meist grillen.
    expect(zieltemperaturStandard(grill())).toBe(150);
    expect(zieltemperaturStandard(grill('°F'))).toBe(300);
  });
});

describe('Pause auf dem Fernseher', () => {
  it('nennt pause auf dem Fernseher «Pause», auf der Box «Musik aus»', () => {
    // Wer den Film anhalten will, sucht keinen Musik-Chip. Erkannt wird
    // der Fernseher wie überall sonst: am gemeldeten Bildschirm.
    const tv = geraet('media_player', ['play', 'pause']);
    tv.state = { ...tv.state, has_screen: true };
    const box = geraet('media_player', ['play', 'pause']);
    const namen = (entity: typeof tv) =>
      commandOptions(entity, true).map((option) => option.label);
    expect(namen(tv)).toEqual(expect.arrayContaining(['Pause', 'Weiter']));
    expect(namen(box)).toEqual(expect.arrayContaining(['Musik aus', 'Musik an']));
  });
});

describe('die Hue Sync Box im Editor (Punkt 751)', () => {
  const syncBox = geraet('switch', ['turn_on', 'turn_off', 'toggle', 'select_input', 'set_mode', 'set_brightness']);

  it('bietet neben ein und aus auch nur den Eingang und nur den Modus an', () => {
    expect(schluessel(syncBox)).toEqual(['turn_on', 'turn_off', 'select_input', 'set_mode']);
    // Die Helligkeit des Lichtspiels ist kein «ein, gedimmt» wie bei einer Lampe.
    expect(schluessel(syncBox)).not.toContain('set_brightness');
  });

  it('lässt einen gewöhnlichen Schalter, wie er war', () => {
    expect(schluessel(geraet('switch', ['turn_on', 'turn_off', 'toggle']))).toEqual(['turn_on', 'turn_off']);
  });
});

