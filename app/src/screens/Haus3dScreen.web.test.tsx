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
