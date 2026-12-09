/**
 * Das 3D-Haus im Browser (Punkt 782) - wann der Rahmen steht.
 *
 * Die Datei für den Browser hatte keinen Test: Jest löst hier wie das
 * iPhone auf und sähe von sich aus nur die Karte. Sie wird deshalb beim
 * Namen eingebunden. Geprüft wird nicht das Haus (das zeichnet die Seite
 * des Hubs), sondern die eine Frage, die an der Probe im Browser zweimal
 * falsch beantwortet war: **Wem** stellt die App den Rahmen hin, und
 * **wann**? Ein Rahmen ist kein Bild aus dem Zwischenspeicher - er ruft
 * sofort beim Hub an.
 */
import React from 'react';
import { Text } from 'react-native';
import { ReactTestRenderer, act, create } from 'react-test-renderer';

import { HubSettings } from '../api/types';
import type { ConnectionStatus } from '../hooks/useHub';
import { Haus3dScreen } from './Haus3dScreen.web';

// Die Symbolschrift zieht das halbe Expo-Font-Paket nach; hier zählt,
// ob der Rahmen steht, nicht der Würfel daneben.
jest.mock('@expo/vector-icons', () => ({ Ionicons: () => null }));

const HUB = 'http://hub.local:8123';
const settings = { url: HUB, token: 't-stefan' } as HubSettings;

// Jest hat hier kein Fenster eines Browsers. Die Datei fragt nur nach
// der Herkunft der Seite - die bekommt sie.
const fenster = globalThis as unknown as { window?: { location?: unknown } };
const fensterVorher = fenster.window;
const ortVorher = fenster.window?.location;

const holen = jest.fn();
const echtesFetch = global.fetch;

beforeEach(() => {
  fenster.window = fenster.window ?? {};
  fenster.window.location = { origin: HUB };
  holen.mockReset();
  holen.mockResolvedValue({ status: 200, json: async () => ({}) });
  global.fetch = holen as unknown as typeof fetch;
});

afterEach(() => {
  global.fetch = echtesFetch;
  if (fensterVorher === undefined) delete fenster.window;
  else fensterVorher.location = ortVorher;
});

const rahmen = (baum: ReactTestRenderer) => baum.root.findAllByType('iframe' as never);

const texte = (baum: ReactTestRenderer): string =>
  baum.root
    .findAllByType(Text)
    .map((knoten) => [knoten.props.children].flat().join(''))
    .join(' | ');

async function zeigen(
  verbindung: ConnectionStatus,
  zugang: HubSettings = settings
): Promise<ReactTestRenderer> {
  let baum!: ReactTestRenderer;
  await act(async () => {
    baum = create(<Haus3dScreen settings={zugang} verbindung={verbindung} />);
  });
  return baum;
}

async function weiter(
  baum: ReactTestRenderer,
  verbindung: ConnectionStatus,
  zugang: HubSettings = settings
) {
  await act(async () => {
    baum.update(<Haus3dScreen settings={zugang} verbindung={verbindung} />);
  });
}

describe('der Rahmen um das 3D-Haus (Punkt 782)', () => {
  it('steht nicht, solange die App noch verbindet - wer da ist, sagt erst der Hub', async () => {
    const baum = await zeigen('connecting');
    expect(rahmen(baum)).toHaveLength(0);
    expect(texte(baum)).toContain('Verbinde mit dem Hub');
  });

  it('steht, sobald die Leitung steht - die Seite des Hubs, ohne Zugang in der Adresse', async () => {
    const baum = await zeigen('connecting');
    await weiter(baum, 'connected');
    const [einer, ...mehr] = rahmen(baum);
    expect(mehr).toHaveLength(0);
    expect(einer.props.src).toBe('/haus3d/');
    expect(String(einer.props.src)).not.toContain('t-stefan');
    expect(einer.props.title).toBe('3D-Haus');
  });

  it('lädt nicht neu, wenn die Leitung der App wackelt - es bleibt derselbe Rahmen', async () => {
    const baum = await zeigen('connected');
    const vorher = rahmen(baum)[0];
    for (const verbindung of ['disconnected', 'connecting', 'connected', 'paused'] as const) {
      await weiter(baum, verbindung);
      const jetzt = rahmen(baum);
      expect(jetzt).toHaveLength(1);
      // Derselbe Knoten: Wäre er ausgehängt und neu eingehängt worden,
      // hätte die Seite darin neu geladen.
      expect(jetzt[0]).toBe(vorher);
    }
    // Die Gegenprobe, damit der Vergleich oben etwas misst: Nach dem
    // Abmelden und Wiederkommen ist es ein anderer Knoten.
    await weiter(baum, 'signed_out');
    await weiter(baum, 'connected');
    expect(rahmen(baum)).toHaveLength(1);
    expect(rahmen(baum)[0]).not.toBe(vorher);
  });

  it('geht weg, wenn das Gerät abgemeldet wird, und sagt warum', async () => {
    const baum = await zeigen('connected');
    expect(rahmen(baum)).toHaveLength(1);
    await weiter(baum, 'signed_out');
    expect(rahmen(baum)).toHaveLength(0);
    expect(texte(baum)).toContain('abgemeldet');
  });

  it('kommt ohne Verbindung gar nicht erst und nennt den Grund', async () => {
    const baum = await zeigen('disconnected');
    expect(rahmen(baum)).toHaveLength(0);
    expect(texte(baum)).toContain('Keine Verbindung zum Hub');
  });

  it('nimmt das «stand schon» der vorigen Person nicht mit - nach einer neuen Anmeldung wartet er wieder auf den Hub', async () => {
    // Ohne das bliebe der Rahmen beim Wechsel einfach stehen («steht er,
    // bleibt er») und lüde mit dem neuen Token, bevor der Hub gesagt
    // hat, wer das ist.
    const baum = await zeigen('connected');
    expect(rahmen(baum)).toHaveLength(1);
    const neu = { url: HUB, token: 't-lina' } as HubSettings;
    await weiter(baum, 'connecting', neu);
    expect(rahmen(baum)).toHaveLength(0);
    await weiter(baum, 'connected', neu);
    expect(rahmen(baum)).toHaveLength(1);
  });

  it('wartet auch bei stehender Leitung, bis die persönlichen Einstellungen da sind - wer das Haus ausgeblendet hat, lädt es nicht erst', async () => {
    // Ein Gerät mit «Mit dem 3D-Haus öffnen» beginnt in diesem Reiter.
    // Ob die Person das Haus ausgeblendet hat, weiss erst der Hub - bis
    // dahin ruft der Rahmen dort nicht an.
    let baum!: ReactTestRenderer;
    await act(async () => {
      baum = create(<Haus3dScreen settings={settings} verbindung="connected" bekannt={false} />);
    });
    expect(rahmen(baum)).toHaveLength(0);
    await act(async () => {
      baum.update(<Haus3dScreen settings={settings} verbindung="connected" bekannt />);
    });
    expect(rahmen(baum)).toHaveLength(1);
  });

  it('rahmt nichts ein, wenn die Seite nicht vom Hub selbst kommt - dort steht die Karte', async () => {
    fenster.window!.location = { origin: 'http://localhost:8081' };
    const baum = await zeigen('connected');
    expect(rahmen(baum)).toHaveLength(0);
    expect(texte(baum)).toContain('3D-Haus öffnen');
  });
});

describe('die Adresse des Rahmens (Punkt 782)', () => {
  it('lädt das Haus unter dem Pfad der Hub-Adresse, nicht an der Wurzel', async () => {
    // Der Hub hinter einem Umlenker unter /hub, dieselbe Herkunft wie die
    // Web-Fassung: Die Karte hätte /hub/haus3d/ geöffnet, der Rahmen lud
    // /haus3d/ - und dort steht der Hub nicht.
    const baum = await zeigen('connected', { url: `${HUB}/hub`, token: 't-stefan' } as HubSettings);
    const [einer] = rahmen(baum);
    expect(einer.props.src).toBe('/hub/haus3d/');
    expect(String(einer.props.src)).not.toContain('t-stefan');
  });

  it('lädt ohne Pfad in der Hub-Adresse wie bisher die Wurzel', async () => {
    const baum = await zeigen('connected', { url: `${HUB}/`, token: 't-stefan' } as HubSettings);
    expect(rahmen(baum)[0].props.src).toBe('/haus3d/');
  });
});

describe('der Rahmen beim Verlassen des Reiters (Punkt 782)', () => {
  // Ein Rahmen, dessen Dokument man belauschen kann: Die Oberfläche darin
  // hält den Fokus ein paar Schattenbäume tief in einem Feld.
  function rahmenMitFeld(fokus: 'feld' | 'rumpf' | 'nichts') {
    const feld = { blur: jest.fn() };
    const rumpf = { blur: jest.fn() };
    const dokument = {
      body: rumpf,
      documentElement: {},
      activeElement:
        fokus === 'feld'
          ? { shadowRoot: { activeElement: { shadowRoot: { activeElement: feld } } } }
          : fokus === 'rumpf'
            ? rumpf
            : null,
    };
    return { feld, rumpf, attrappe: { contentDocument: dokument, contentWindow: null } };
  }

  async function mitRahmen(attrappe: object, aktiv: boolean) {
    let baum!: ReactTestRenderer;
    await act(async () => {
      baum = create(<Haus3dScreen settings={settings} verbindung="connected" aktiv={aktiv} />, {
        createNodeMock: (element) => (element.type === 'iframe' ? attrappe : null),
      });
    });
    return baum;
  }

  async function aktivSetzen(baum: ReactTestRenderer, aktiv: boolean) {
    await act(async () => {
      baum.update(<Haus3dScreen settings={settings} verbindung="connected" aktiv={aktiv} />);
    });
  }

  it('bleibt derselbe Rahmen: Wer den Reiter verlässt und zurückkommt, lädt nichts neu', async () => {
    // Die Oberfläche speichert eine Änderung erst 700 ms später. Hinge die
    // App den Rahmen beim Verlassen aus, wäre das Dokument samt der
    // letzten Änderung weg.
    const { attrappe } = rahmenMitFeld('nichts');
    const baum = await mitRahmen(attrappe, true);
    const vorher = rahmen(baum)[0];
    await aktivSetzen(baum, false);
    expect(rahmen(baum)).toHaveLength(1);
    expect(rahmen(baum)[0]).toBe(vorher);
    await aktivSetzen(baum, true);
    expect(rahmen(baum)[0]).toBe(vorher);
  });

  it('gibt beim Verlassen das Feld frei, in dem noch der Cursor steht - durch die Schattenbäume hindurch', async () => {
    const { feld, attrappe } = rahmenMitFeld('feld');
    const baum = await mitRahmen(attrappe, true);
    expect(feld.blur).not.toHaveBeenCalled();
    await aktivSetzen(baum, false);
    expect(feld.blur).toHaveBeenCalledTimes(1);
  });

  it('tut beim Zurückkommen nichts mit dem Feld - und beim Verlassen nur einmal', async () => {
    const { feld, attrappe } = rahmenMitFeld('feld');
    const baum = await mitRahmen(attrappe, true);
    await aktivSetzen(baum, false);
    await aktivSetzen(baum, false);
    await aktivSetzen(baum, true);
    expect(feld.blur).toHaveBeenCalledTimes(1);
    await aktivSetzen(baum, false);
    expect(feld.blur).toHaveBeenCalledTimes(2);
  });

  it('lässt den Rumpf in Ruhe, wenn dort der Fokus liegt - es gibt nichts zu verlassen', async () => {
    const { rumpf, attrappe } = rahmenMitFeld('rumpf');
    const baum = await mitRahmen(attrappe, true);
    await aktivSetzen(baum, false);
    expect(rumpf.blur).not.toHaveBeenCalled();
  });

  it('übersteht einen Rahmen, in dessen Dokument man nicht hineinsieht', async () => {
    // Fremde Herkunft: Schon das Lesen des Dokuments wirft.
    const fremd = {
      get contentDocument(): never {
        throw new Error('SecurityError');
      },
    };
    const baum = await mitRahmen(fremd, true);
    await expect(aktivSetzen(baum, false)).resolves.toBeUndefined();
    expect(rahmen(baum)).toHaveLength(1);
  });

  it('kommt auch verborgen nicht zurück, wenn das Gerät abgemeldet wird', async () => {
    // Der Rahmen bleibt stehen - aber nicht über das Abmelden hinaus.
    const { attrappe } = rahmenMitFeld('nichts');
    const baum = await mitRahmen(attrappe, true);
    await aktivSetzen(baum, false);
    await act(async () => {
      baum.update(<Haus3dScreen settings={settings} verbindung="signed_out" aktiv={false} />);
    });
    expect(rahmen(baum)).toHaveLength(0);
  });

  it('wechselt mit dem Zugang, auch verborgen: Ein neuer Benutzer bekommt einen neuen Rahmen', async () => {
    const { attrappe } = rahmenMitFeld('nichts');
    const baum = await mitRahmen(attrappe, true);
    await aktivSetzen(baum, false);
    const vorher = rahmen(baum)[0];
    const lina = { url: HUB, token: 't-lina' } as HubSettings;
    await act(async () => {
      baum.update(<Haus3dScreen settings={lina} verbindung="connected" aktiv={false} />);
    });
    // Ein anderer Knoten: Das alte Dokument mit dem Zugang der Person davor
    // ist weg (und dass der neue erst nach der Antwort des Hubs steht, hält
    // der Test weiter oben fest).
    expect(rahmen(baum)).toHaveLength(1);
    expect(rahmen(baum)[0]).not.toBe(vorher);
  });
});
