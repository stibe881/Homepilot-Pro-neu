/**
 * Die Wahl des Hintergrundbilds (Punkt 800): Was der Hub sagt, steht da,
 * und die Bildschicht fängt keinen Tipp ab.
 */
import React from 'react';
import { ReactTestRenderer, act, create } from 'react-test-renderer';

import { HintergrundBild } from './HintergrundBild';
import { Hintergrundwahl } from './Hintergrundwahl';

jest.mock('@expo/vector-icons', () => ({ Ionicons: () => null }));
jest.mock('expo-image-picker', () => ({
  MediaTypeOptions: { Images: 'Images' },
  requestMediaLibraryPermissionsAsync: jest.fn(),
  launchImageLibraryAsync: jest.fn(),
}));
jest.mock('expo-linear-gradient', () => ({ LinearGradient: 'LinearGradient' }));

// eslint-disable-next-line @typescript-eslint/no-require-imports
const ImagePicker = require('expo-image-picker');

const einstellungen = { url: 'http://hub', token: 'tok' };

function knopf(baum: ReactTestRenderer, label: string) {
  return baum.root.findAll(
    (k) => k.props.accessibilityLabel === label && !!k.props.onPress
  )[0];
}

/** Ein Knoten des Testbaums - nur das, was die Tests von ihm brauchen. */
type Knoten = { props: unknown };

/** Die Eigenschaften eines Knotens mit dem Typ, den der Test gerade braucht. */
function eigen<T>(knoten: Knoten): T {
  return knoten.props as T;
}

/** Einen Knopf antippen und warten, bis sein Rückruf durch ist. */
async function druecken(knoten: Knoten): Promise<void> {
  await eigen<{ onPress: () => Promise<void> }>(knoten).onPress();
}

async function zeichne(stand: number | null, onChanged = jest.fn()) {
  let baum!: ReactTestRenderer;
  await act(async () => {
    baum = create(
      <Hintergrundwahl settings={einstellungen} stand={stand} onChanged={onChanged} />
    );
  });
  return { baum, onChanged };
}

const fetchMock = jest.fn();
beforeEach(() => {
  fetchMock.mockReset();
  // Die Zähler der Picker-Attrappe laufen sonst von Test zu Test weiter.
  ImagePicker.launchImageLibraryAsync.mockReset();
  (global as unknown as { fetch: unknown }).fetch = fetchMock;
  ImagePicker.requestMediaLibraryPermissionsAsync.mockResolvedValue({ granted: true });
});

describe('Hintergrundwahl', () => {
  it('zeigt_ohne_bild_nur_den_wahlknopf', async () => {
    const { baum } = await zeichne(null);
    expect(knopf(baum, 'Bild wählen')).toBeTruthy();
    expect(knopf(baum, 'Hintergrundbild entfernen')).toBeUndefined();
  });

  it('bietet_mit_bild_vorschau_anderes_bild_und_entfernen_an', async () => {
    const { baum } = await zeichne(1700000000);
    expect(knopf(baum, 'Anderes Bild wählen')).toBeTruthy();
    expect(knopf(baum, 'Hintergrundbild entfernen')).toBeTruthy();
    const vorschau = baum.root.findAll(
      (k) => k.props.accessibilityLabel === 'Vorschau des Hintergrundbilds'
    )[0];
    expect(eigen<{ source: { uri: string } }>(vorschau).source.uri).toBe(
      'http://hub/api/hintergrund/image?token=tok&v=1700000000'
    );
  });

  it('entfernen_schickt_delete_mit_token_und_meldet_den_neuen_stand', async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      json: async () => ({ ok: true, stand: null }),
    });
    const { baum, onChanged } = await zeichne(5);
    await act(async () => {
      await druecken(knopf(baum, 'Hintergrundbild entfernen'));
    });
    expect(fetchMock).toHaveBeenCalledWith(
      'http://hub/api/hintergrund',
      expect.objectContaining({
        method: 'DELETE',
        headers: expect.objectContaining({ Authorization: 'Bearer tok' }),
      })
    );
    expect(onChanged).toHaveBeenCalledWith(null);
  });

  it('ein_gewaehltes_foto_geht_als_data_uri_an_den_hub', async () => {
    ImagePicker.launchImageLibraryAsync.mockResolvedValue({
      canceled: false,
      assets: [{ uri: 'file:///x.jpg', base64: 'QUJD', width: 800 }],
    });
    fetchMock.mockResolvedValue({ ok: true, json: async () => ({ ok: true, stand: 99 }) });
    const { baum, onChanged } = await zeichne(null);
    await act(async () => {
      await druecken(knopf(baum, 'Bild wählen'));
    });
    const [adresse, optionen] = fetchMock.mock.calls[0];
    expect(adresse).toBe('http://hub/api/hintergrund');
    expect(optionen.method).toBe('PUT');
    expect(JSON.parse(optionen.body)).toEqual({ image: 'data:image/jpeg;base64,QUJD' });
    expect(onChanged).toHaveBeenCalledWith(99);
  });

  it('ein_abgebrochenes_waehlen_schickt_nichts', async () => {
    ImagePicker.launchImageLibraryAsync.mockResolvedValue({ canceled: true, assets: [] });
    const { baum, onChanged } = await zeichne(null);
    await act(async () => {
      await druecken(knopf(baum, 'Bild wählen'));
    });
    expect(fetchMock).not.toHaveBeenCalled();
    expect(onChanged).not.toHaveBeenCalled();
  });

  it('ohne_zugriff_auf_die_fotos_sagt_sie_warum', async () => {
    ImagePicker.requestMediaLibraryPermissionsAsync.mockResolvedValue({ granted: false });
    const { baum } = await zeichne(null);
    await act(async () => {
      await druecken(knopf(baum, 'Bild wählen'));
    });
    expect(JSON.stringify(baum.toJSON())).toContain('Zugriff auf die Fotos');
    expect(ImagePicker.launchImageLibraryAsync).not.toHaveBeenCalled();
  });

  it('die_absage_des_hubs_steht_im_klartext_da_und_aendert_nichts', async () => {
    ImagePicker.launchImageLibraryAsync.mockResolvedValue({
      canceled: false,
      assets: [{ uri: 'file:///x.jpg', base64: 'QUJD', width: 800 }],
    });
    fetchMock.mockResolvedValue({
      ok: false,
      status: 400,
      json: async () => ({ detail: 'Das Bild ist zu gross (3000 KB).' }),
    });
    const { baum, onChanged } = await zeichne(null);
    await act(async () => {
      await druecken(knopf(baum, 'Bild wählen'));
    });
    expect(JSON.stringify(baum.toJSON())).toContain('Das Bild ist zu gross (3000 KB).');
    expect(onChanged).not.toHaveBeenCalled();
  });
});

describe('HintergrundBild', () => {
  it('liegt_hinter_allem_und_faengt_keinen_tipp_ab', async () => {
    let baum!: ReactTestRenderer;
    await act(async () => {
      baum = create(<HintergrundBild url="http://hub/api/hintergrund/image?v=1" />);
    });
    const wurzel = baum.root.findAll((k) => k.props.pointerEvents === 'none')[0];
    expect(wurzel).toBeTruthy();
    const bild = baum.root.findAll(
      (k) => eigen<{ source?: { uri?: string } }>(k).source?.uri !== undefined
    )[0];
    expect(eigen<{ source: { uri: string } }>(bild).source.uri).toBe(
      'http://hub/api/hintergrund/image?v=1'
    );
    expect(eigen<{ resizeMode: string }>(bild).resizeMode).toBe('cover');
  });

  it('legt_den_verlauf_des_designs_halbdurchsichtig_ueber_das_foto', async () => {
    let baum!: ReactTestRenderer;
    await act(async () => {
      baum = create(<HintergrundBild url="http://hub/x" />);
    });
    const verlauf = baum.root.findAll((k) => Array.isArray(k.props.colors))[0];
    const farben = eigen<{ colors: string[] }>(verlauf).colors;
    expect(farben.length).toBeGreaterThanOrEqual(2);
    for (const farbe of farben) {
      expect(farbe).toMatch(/^rgba\(\d+, \d+, \d+, 0\.\d+\)$/);
    }
  });
});
