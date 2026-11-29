import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import React from 'react';
import { StyleSheet } from 'react-native';

import { BeamerZustand } from '../lib/beamer';
import { radius } from '../theme';

/**
 * Die Vorschau einer Szene auf dem Telefon: ein Farbverlauf mit Symbol.
 *
 * Die lebende Vorschau gibt es nur im Browser (BeamerVorschau.web.tsx) -
 * sie zeichnet auf eine Leinwand, die es hier nicht gibt. Auf dem Telefon
 * schaut man ohnehin an die Wand.
 */
export function BeamerVorschau({
  farben,
  icon,
}: {
  zustand: BeamerZustand;
  medium: (wert: string) => string;
  farben?: [string, string];
  icon?: string;
}) {
  return (
    <LinearGradient
      colors={farben ?? ['#20262f', '#4a5f86']}
      start={{ x: 0, y: 0 }}
      end={{ x: 1, y: 1 }}
      style={styles.flaeche}
    >
      <Ionicons
        name={(icon ?? 'sparkles-outline') as keyof typeof Ionicons.glyphMap}
        size={54}
        color="rgba(255,255,255,0.85)"
      />
    </LinearGradient>
  );
}

const styles = StyleSheet.create({
  flaeche: {
    width: '100%',
    aspectRatio: 16 / 9,
    borderRadius: radius.control,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
