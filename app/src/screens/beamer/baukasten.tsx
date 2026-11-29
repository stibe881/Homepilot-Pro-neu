import { Ionicons } from '@expo/vector-icons';
import * as ImagePicker from 'expo-image-picker';
import React, { useState } from 'react';
import { Platform, Pressable, Text, TextInput, View } from 'react-native';

import { HubClient } from '../../api/client';
import { Card } from '../../components/Card';
import {
  BILDPROFILE,
  BeamerSicht,
  BeamerTyp,
  Bildprofil,
  EigeneSzene,
  PARTIKEL,
  PartikelArt,
  RAHMEN,
  RahmenArt,
  SZENEN,
} from '../../lib/beamer';
import { Colors } from '../../theme';
import { Stile } from './stil';

/**
 * Der Szenen-Baukasten (Punkt 749): eine eigene Szene aus drei Ebenen.
 *
 * Hintergrund (eine der eingebauten Landschaften, ein eigenes Bild oder
 * ein Video in Schleife), ein Rahmen davor und ein Partikeleffekt
 * dazwischen - dieselben drei Ebenen, aus denen die eingebauten Szenen
 * bestehen. Ein Foto vom letzten Urlaub hinter dem Holzfenster, mit
 * Schnee davor, ist damit drei Tipps.
 *
 * Bilder und Videos liegen beim Hub (neben der Datendatei); eine Adresse
 * aus dem Netz geht auch, braucht dann aber Internet am Beamer.
 */
const LICHTFARBEN: { farbe: string; name: string }[] = [
  { farbe: '#ff8a3d', name: 'Warm' },
  { farbe: '#ffd27a', name: 'Kerze' },
  { farbe: '#2a6cff', name: 'Blau' },
  { farbe: '#2fd69a', name: 'Grün' },
  { farbe: '#c13bff', name: 'Violett' },
  { farbe: '#ff3d6e', name: 'Rot' },
];

const LEER: EigeneSzene = {
  id: '',
  name: '',
  kategorie: 'eigene',
  hintergrund: { art: 'szene', wert: 'polarlicht' },
  rahmen: 'kein',
  partikel: 'kein',
  typ: 'panorama',
  licht: null,
  bild: '',
};

async function dateiWaehlen(): Promise<{ blob: Blob; name: string } | null> {
  if (Platform.OS === 'web') {
    // Im Browser fragt ein Dateifeld - es muss nicht im Baum hängen.
    return new Promise((fertig) => {
      const feld = document.createElement('input');
      feld.type = 'file';
      feld.accept = 'image/jpeg,image/png,image/webp,video/mp4,video/webm';
      feld.onchange = () => {
        const datei = feld.files?.[0];
        fertig(datei ? { blob: datei, name: datei.name } : null);
      };
      feld.click();
    });
  }
  const erlaubnis = await ImagePicker.requestMediaLibraryPermissionsAsync();
  if (!erlaubnis.granted) {
    throw new Error('Ohne Zugriff auf die Fotos geht das nicht – in den Einstellungen des Telefons freigeben.');
  }
  const ergebnis = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images', 'videos'], quality: 0.9 });
  if (ergebnis.canceled || !ergebnis.assets?.length) return null;
  const bild = ergebnis.assets[0];
  const antwort = await fetch(bild.uri);
  return { blob: await antwort.blob(), name: bild.fileName ?? (bild.type === 'video' ? 'video.mp4' : 'bild.jpg') };
}

export function BeamerBaukasten({
  sicht,
  client,
  onGeaendert,
  onFertig,
  styles,
  colors,
}: {
  sicht: BeamerSicht;
  client: HubClient;
  onGeaendert: () => void;
  onFertig: () => void;
  styles: Stile;
  colors: Colors;
}) {
  const [szene, setSzene] = useState<EigeneSzene>(LEER);
  const [fehler, setFehler] = useState<string | null>(null);
  const [laeuft, setLaeuft] = useState(false);
  const meldung = (err: unknown) => (err instanceof Error ? err.message : 'Das hat nicht geklappt.');

  const speichern = async () => {
    if (!szene.name.trim()) {
      setFehler('Die Szene braucht einen Namen.');
      return;
    }
    setLaeuft(true);
    try {
      await client.post('/api/beamer/szenen', szene, { still: true });
      onGeaendert();
      setSzene(LEER);
      setFehler(null);
      onFertig();
    } catch (err) {
      setFehler(meldung(err));
    } finally {
      setLaeuft(false);
    }
  };

  const hochladen = async () => {
    setLaeuft(true);
    try {
      const datei = await dateiWaehlen();
      if (!datei) return;
      const abgelegt = await client.roh<{ datei: string; video: boolean }>(
        `/api/beamer/medien?name=${encodeURIComponent(datei.name)}`,
        datei.blob,
        { still: true, timeout: 300_000 }
      );
      setSzene((alt) => ({
        ...alt,
        hintergrund: { art: abgelegt.video ? 'video' : 'bild', wert: `medien:${abgelegt.datei}` },
      }));
      onGeaendert();
      setFehler(null);
    } catch (err) {
      setFehler(meldung(err));
    } finally {
      setLaeuft(false);
    }
  };

  const entfernen = async (id: string) => {
    try {
      await client.del(`/api/beamer/szenen/${encodeURIComponent(id)}`, { still: true });
      onGeaendert();
    } catch (err) {
      setFehler(meldung(err));
    }
  };

  const wahl = <T extends string>(
    liste: { key: T; label: string }[],
    aktiv: T,
    setzen: (wert: T) => void,
    was: string
  ) => (
    <View style={styles.chips} accessibilityRole="radiogroup" accessibilityLabel={was}>
      {liste.map((eintrag) => (
        <Pressable
          key={eintrag.key}
          onPress={() => setzen(eintrag.key)}
          accessibilityRole="radio"
          accessibilityState={{ selected: aktiv === eintrag.key }}
          style={[styles.chip, aktiv === eintrag.key && styles.chipAn]}
        >
          <Text style={[styles.chipText, aktiv === eintrag.key && styles.chipTextAn]}>{eintrag.label}</Text>
        </Pressable>
      ))}
    </View>
  );
  const art = szene.hintergrund.art;

  return (
    <View style={styles.stapel}>
      <View style={styles.kopf}>
        <Pressable onPress={onFertig} accessibilityRole="button" accessibilityLabel="Zurück zum Beamer" style={styles.zurueck}>
          <Ionicons name="chevron-back" size={18} color={colors.onGradient} />
          <Text style={styles.zurueckText}>Beamer</Text>
        </Pressable>
      </View>
      <Text style={styles.titel}>{szene.id ? 'Szene ändern' : 'Eigene Szene'}</Text>
      {fehler ? <Text style={styles.fehler}>{fehler}</Text> : null}

      <Card style={styles.karte}>
        <Text style={styles.text}>Name</Text>
        <TextInput
          value={szene.name}
          onChangeText={(name) => setSzene({ ...szene, name })}
          placeholder="z. B. Strand am Abend"
          placeholderTextColor={colors.inkFaint}
          maxLength={60}
          accessibilityLabel="Name der Szene"
          style={styles.feld}
        />
      </Card>

      <Text style={styles.gruppe}>1 · Hintergrund</Text>
      <Card style={styles.karte}>
        {wahl(
          [
            { key: 'szene', label: 'Eingebaute Landschaft' },
            { key: 'bild', label: 'Eigenes Bild' },
            { key: 'video', label: 'Video in Schleife' },
          ],
          art,
          (neu) =>
            setSzene({
              ...szene,
              hintergrund: { art: neu, wert: neu === 'szene' ? 'polarlicht' : '' },
            }),
          'Art des Hintergrunds'
        )}
        {art === 'szene' ? (
          wahl(
            SZENEN.map((s) => ({ key: s.id, label: s.name })),
            szene.hintergrund.wert,
            (wert) => setSzene({ ...szene, hintergrund: { art: 'szene', wert } }),
            'Landschaft'
          )
        ) : (
          <>
            <Pressable
              onPress={hochladen}
              disabled={laeuft}
              accessibilityRole="button"
              style={({ pressed }) => [styles.knopf, (pressed || laeuft) && { opacity: 0.6 }]}
            >
              <Ionicons name="cloud-upload-outline" size={18} color={colors.ink} />
              <Text style={styles.knopfText}>{laeuft ? 'Lädt hoch …' : 'Bild oder Video hochladen'}</Text>
            </Pressable>
            {sicht.medien.filter((m) => m.video === (art === 'video')).length > 0
              ? wahl(
                  sicht.medien
                    .filter((m) => m.video === (art === 'video'))
                    .map((m) => ({ key: `medien:${m.datei}`, label: m.datei })),
                  szene.hintergrund.wert,
                  (wert) => setSzene({ ...szene, hintergrund: { art, wert } }),
                  'Hochgeladene Datei'
                )
              : null}
            <Text style={styles.klein}>Oder eine Adresse aus dem Netz:</Text>
            <TextInput
              value={szene.hintergrund.wert.startsWith('medien:') ? '' : szene.hintergrund.wert}
              onChangeText={(wert) => setSzene({ ...szene, hintergrund: { art, wert: wert.trim() } })}
              placeholder="https://…"
              placeholderTextColor={colors.inkFaint}
              autoCapitalize="none"
              autoCorrect={false}
              keyboardType="url"
              accessibilityLabel="Adresse des Bildes oder Videos"
              style={styles.feld}
            />
            <Text style={styles.klein}>
              {art === 'video'
                ? 'MP4 oder WebM, läuft stumm in Schleife - der Ton kommt aus den Ambiente-Spuren.'
                : 'Ein stehendes Bild wandert langsam, damit die Wand nicht wie ein Dia wirkt.'}
            </Text>
          </>
        )}
      </Card>

      <Text style={styles.gruppe}>2 · Partikel</Text>
      <Card style={styles.karte}>
        {wahl(PARTIKEL, szene.partikel, (partikel: PartikelArt) => setSzene({ ...szene, partikel }), 'Partikel')}
      </Card>

      <Text style={styles.gruppe}>3 · Rahmen im Vordergrund</Text>
      <Card style={styles.karte}>
        {wahl(
          RAHMEN,
          szene.rahmen,
          (rahmen: RahmenArt) =>
            setSzene({ ...szene, rahmen, typ: rahmen === 'kein' ? szene.typ : 'fenster' }),
          'Rahmen'
        )}
      </Card>

      <Text style={styles.gruppe}>Format und Stimmung</Text>
      <Card style={styles.karte}>
        <Text style={styles.text}>Format</Text>
        {wahl(
          [
            { key: 'fenster', label: 'Fenster' },
            { key: 'panorama', label: 'Ganze Wand' },
          ],
          szene.typ,
          (typ: BeamerTyp) => setSzene({ ...szene, typ }),
          'Format'
        )}
        <Text style={styles.klein}>Bestimmt, welche Eckpunkte der Ausrichtung gelten.</Text>
        <Text style={styles.text}>Bild am Beamer</Text>
        {wahl(
          [{ key: '', label: 'Wie Film' }, ...BILDPROFILE.map((p) => ({ key: p.key as string, label: p.label }))],
          szene.bild as string,
          (bild) => setSzene({ ...szene, bild: bild as Bildprofil | '' }),
          'Bildprofil'
        )}
        <Text style={styles.text}>Raumlicht</Text>
        <View style={styles.chips}>
          <Pressable
            onPress={() => setSzene({ ...szene, licht: null })}
            accessibilityRole="radio"
            accessibilityState={{ selected: !szene.licht }}
            style={[styles.chip, !szene.licht && styles.chipAn]}
          >
            <Text style={[styles.chipText, !szene.licht && styles.chipTextAn]}>Nicht ändern</Text>
          </Pressable>
          {LICHTFARBEN.map((wahlFarbe) => {
            const an = szene.licht?.farbe === wahlFarbe.farbe;
            return (
              <Pressable
                key={wahlFarbe.farbe}
                onPress={() => setSzene({ ...szene, licht: { farbe: wahlFarbe.farbe, helligkeit: 25 } })}
                accessibilityRole="radio"
                accessibilityState={{ selected: an }}
                accessibilityLabel={`Raumlicht ${wahlFarbe.name}`}
                style={[styles.chip, styles.zeile, { gap: 6 }, an && styles.chipAn]}
              >
                <View style={[styles.punkt, { width: 12, height: 12, borderRadius: 6, backgroundColor: wahlFarbe.farbe }]} />
                <Text style={[styles.chipText, an && styles.chipTextAn]}>{wahlFarbe.name}</Text>
              </Pressable>
            );
          })}
        </View>
      </Card>

      <Pressable
        onPress={speichern}
        disabled={laeuft}
        accessibilityRole="button"
        style={({ pressed }) => [styles.knopf, styles.knopfHaupt, (pressed || laeuft) && { opacity: 0.7 }]}
      >
        <Text style={[styles.knopfText, styles.knopfTextHaupt]}>Szene speichern</Text>
      </Pressable>

      {sicht.eigene.length > 0 ? (
        <>
          <Text style={styles.gruppe}>Gespeicherte Szenen</Text>
          <Card style={styles.karte}>
            {sicht.eigene.map((eigene) => (
              <View key={eigene.id} style={styles.zwischen}>
                <Pressable
                  onPress={() => setSzene(eigene)}
                  accessibilityRole="button"
                  accessibilityLabel={`${eigene.name} ändern`}
                  style={{ flex: 1 }}
                >
                  <Text style={styles.text}>{eigene.name}</Text>
                  <Text style={styles.klein}>
                    {eigene.hintergrund.art === 'szene' ? 'Landschaft' : eigene.hintergrund.art === 'bild' ? 'Bild' : 'Video'}
                    {eigene.partikel !== 'kein' ? ` · ${PARTIKEL.find((p) => p.key === eigene.partikel)?.label}` : ''}
                    {eigene.rahmen !== 'kein' ? ` · ${RAHMEN.find((r) => r.key === eigene.rahmen)?.label}` : ''}
                  </Text>
                </Pressable>
                <Pressable
                  onPress={() => entfernen(eigene.id)}
                  accessibilityRole="button"
                  accessibilityLabel={`${eigene.name} löschen`}
                  hitSlop={12}
                >
                  <Ionicons name="trash-outline" size={20} color={colors.danger} />
                </Pressable>
              </View>
            ))}
          </Card>
        </>
      ) : null}
    </View>
  );
}
