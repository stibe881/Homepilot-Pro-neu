import { LinearGradient } from 'expo-linear-gradient';
import React, { useMemo } from 'react';
import { Image, StyleSheet, View } from 'react-native';

import { schleier, schleierDeckkraft } from '../lib/hintergrundbild';
import { useColors } from '../theme';

/**
 * Das Foto hinter der Startseite (Punkt 800).
 *
 * Ein Bild füllt den Grund, darüber liegt derselbe Farbverlauf wie sonst
 * im Hintergrund, halb durchsichtig: Das Foto scheint hindurch, und die
 * Kacheln davor haben einen Grund, für den ihre Schrift gerechnet ist.
 * Wie durchsichtig, steht je Design in `schleierDeckkraft`
 * (lib/hintergrundbild.ts) - nicht hier, weil es entscheidbar ist und
 * einen Test hat.
 *
 * **Berührungslos**: Die Schicht liegt hinter allem und fängt keinen
 * Tipp ab; ohne `pointerEvents="none"` schluckte sie auf dem Web jeden
 * Klick, der ins Leere fällt.
 */
export function HintergrundBild({ url }: { url: string }) {
  const colors = useColors();
  const verlauf = useMemo(
    () => schleier(colors.gradient, schleierDeckkraft(colors)),
    [colors]
  );
  return (
    <View style={StyleSheet.absoluteFill} pointerEvents="none">
      <Image
        source={{ uri: url }}
        style={StyleSheet.absoluteFill}
        resizeMode="cover"
        // Ein Bild ist Zierde: Eine Vorlesehilfe soll nicht «Bild» sagen.
        accessible={false}
      />
      <LinearGradient
        colors={verlauf as [string, string, ...string[]]}
        start={{ x: 0, y: 0 }}
        end={{ x: 1, y: 1 }}
        style={StyleSheet.absoluteFill}
      />
    </View>
  );
}
