import { Ionicons } from '@expo/vector-icons';
import * as ImagePicker from 'expo-image-picker';
import React, { useMemo, useState } from 'react';
import { ActivityIndicator, Image, Pressable, StyleSheet, Text, View } from 'react-native';

import { HubSettings } from '../api/types';
import { BILDBREITE, hintergrundUrl, standAusAntwort } from '../lib/hintergrundbild';
import { Colors, radius, type, useColors } from '../theme';

/**
 * Das Hintergrundbild der Startseite wählen (Punkt 800) - in den
 * Einstellungen unter «Erscheinungsbild».
 *
 * Das Bild liegt beim Hub und gilt für alle im Haus (wie das Foto eines
 * Zimmers, components/Raumbild.tsx). Gespeichert wird beim Wählen: Wer ein
 * Foto aussucht, will es sehen, nicht noch einmal «Speichern» drücken.
 *
 * **Vor dem Senden verkleinern**, aus demselben Grund wie beim Zimmerfoto:
 * Ein iPhone-Foto sind mehrere Megabyte, der Hub nimmt höchstens zwei. 1600
 * Punkte Breite füllen auch ein iPad quer. Scheitert das Verkleinern (ein
 * Build ohne das native Modul), geht das Original hinaus, und der Hub sagt
 * notfalls in einem Satz, dass es zu gross ist.
 *
 * **Kein Zuschnitt.** Die Startseite füllt Hoch- und Querformat, ein
 * fester Ausschnitt passte zu einem von beiden nicht; `cover` schneidet je
 * Gerät passend zu.
 */
export function Hintergrundwahl({
  settings,
  stand,
  onChanged,
}: {
  settings: HubSettings;
  /** Von wann das Bild ist - `null`, wenn es keines gibt. */
  stand: number | null;
  /** Nach dem Setzen oder Entfernen: der neue Stand. */
  onChanged: (stand: number | null) => void;
}) {
  const colors = useColors();
  const styles = useMemo(() => makeStyles(colors), [colors]);
  const [laeuft, setLaeuft] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);

  const adresse = `${settings.url}/api/hintergrund`;
  const kopf = {
    ...(settings.token ? { Authorization: `Bearer ${settings.token}` } : {}),
    'Content-Type': 'application/json',
  };

  /** Antwort auswerten - der Hub begründet jede Absage im Klartext. */
  const senden = async (methode: 'PUT' | 'DELETE', body?: string) => {
    setLaeuft(true);
    setFehler(null);
    try {
      const antwort = await fetch(adresse, { method: methode, headers: kopf, body });
      const inhalt = await antwort.json().catch(() => ({}));
      if (!antwort.ok) {
        throw new Error(inhalt.detail ?? `Hub antwortet mit ${antwort.status}`);
      }
      onChanged(standAusAntwort(inhalt));
    } catch (err) {
      setFehler(err instanceof Error ? err.message : String(err));
    } finally {
      setLaeuft(false);
    }
  };

  /** Verkleinern, damit aus dem Telefon kein Vielfaches des Nötigen kommt. */
  const verkleinert = async (asset: {
    uri: string;
    base64?: string | null;
    width?: number;
  }): Promise<string | null> => {
    try {
      if ((asset.width ?? 0) > BILDBREITE) {
        // Zur Laufzeit laden: Auf einem älteren Build ohne dieses native
        // Modul soll die App nicht abstürzen.
        // eslint-disable-next-line @typescript-eslint/no-require-imports
        const { manipulateAsync, SaveFormat } = require('expo-image-manipulator');
        const kleiner = await manipulateAsync(
          asset.uri,
          [{ resize: { width: BILDBREITE } }],
          {
            compress: 0.7,
            format: SaveFormat.JPEG,
            base64: true,
          }
        );
        if (kleiner.base64) return `data:image/jpeg;base64,${kleiner.base64}`;
      }
    } catch {
      // Verkleinern ist eine Zugabe - das Original tut es auch.
    }
    return asset.base64 ? `data:image/jpeg;base64,${asset.base64}` : null;
  };

  const waehlen = async () => {
    setFehler(null);
    const erlaubnis = await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (!erlaubnis.granted) {
      setFehler(
        'Ohne Zugriff auf die Fotos geht das nicht - in den Einstellungen des Telefons freigeben.'
      );
      return;
    }
    const ergebnis = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ImagePicker.MediaTypeOptions.Images,
      quality: 0.7,
      base64: true,
      allowsEditing: false,
    });
    if (ergebnis.canceled || !ergebnis.assets?.length) return;
    const bild = await verkleinert(ergebnis.assets[0]);
    if (!bild) {
      setFehler('Das Bild liess sich nicht lesen.');
      return;
    }
    await senden('PUT', JSON.stringify({ image: bild }));
  };

  const vorschau = hintergrundUrl(settings, stand);

  return (
    <View style={styles.feld}>
      <Text style={styles.label}>Hintergrundbild</Text>
      {vorschau ? (
        <Image
          source={{ uri: vorschau }}
          style={styles.vorschau}
          resizeMode="cover"
          accessible
          accessibilityLabel="Vorschau des Hintergrundbilds"
        />
      ) : null}
      <View style={styles.knoepfe}>
        <Pressable
          onPress={waehlen}
          disabled={laeuft}
          accessibilityRole="button"
          accessibilityLabel={vorschau ? 'Anderes Bild wählen' : 'Bild wählen'}
          style={({ pressed }) => [styles.knopf, pressed && !laeuft && styles.gedrueckt]}
        >
          {laeuft ? (
            <ActivityIndicator size="small" color={colors.ink} />
          ) : (
            <Ionicons name="images-outline" size={17} color={colors.ink} />
          )}
          <Text style={styles.knopfText}>{vorschau ? 'Anderes Bild' : 'Bild wählen'}</Text>
        </Pressable>
        {vorschau ? (
          <Pressable
            onPress={() => senden('DELETE')}
            disabled={laeuft}
            accessibilityRole="button"
            accessibilityLabel="Hintergrundbild entfernen"
            style={({ pressed }) => [styles.knopf, pressed && !laeuft && styles.gedrueckt]}
          >
            <Ionicons name="trash-outline" size={17} color={colors.danger} />
            <Text style={[styles.knopfText, { color: colors.danger }]}>Entfernen</Text>
          </Pressable>
        ) : null}
      </View>
      {fehler ? <Text style={styles.fehler}>{fehler}</Text> : null}
      <Text style={styles.hinweis}>
        Steht hinter der Startseite und gilt für alle im Haus. Das Bild wird abgedunkelt,
        damit die Schrift darauf lesbar bleibt - wie stark, hängt vom Design ab.
      </Text>
    </View>
  );
}

const makeStyles = (colors: Colors) =>
  StyleSheet.create({
    feld: { gap: 8 },
    label: { color: colors.inkSoft, fontSize: type.cardSub, fontWeight: '600' },
    vorschau: {
      width: '100%',
      aspectRatio: 16 / 9,
      borderRadius: radius.control,
      backgroundColor: colors.surfaceSoft,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
    },
    knoepfe: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
    knopf: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 8,
      paddingHorizontal: 14,
      paddingVertical: 9,
      borderRadius: radius.pill,
      backgroundColor: colors.surfaceSoft,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
    },
    gedrueckt: { opacity: 0.7 },
    knopfText: { color: colors.ink, fontSize: type.chip, fontWeight: '600' },
    fehler: { color: colors.danger, fontSize: type.chip, lineHeight: 18 },
    hinweis: { color: colors.inkFaint, fontSize: type.detail, lineHeight: 17 },
  });
