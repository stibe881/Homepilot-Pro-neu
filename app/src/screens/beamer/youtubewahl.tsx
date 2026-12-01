import React from 'react';
import { Pressable, Text, View } from 'react-native';

import { Stile } from './stil';

/** Wie ein YouTube-Video an die Wand kommt. */
export type YoutubeArt = 'laden' | 'strom';

const MINUTEN = [5, 10, 20, 30];

/**
 * Die Wahl bei einer YouTube-Adresse (Punkt 749): herunterladen oder über
 * YouTube abspielen.
 *
 * Der Anlass: Über den eingebetteten Player sah ein Stimmungsvideo am
 * Beamer schlecht aus und lud immer wieder nach - YouTube bestimmt dort
 * die Güte nach Leitung und Gerät. Als Datei beim Hub spielt dasselbe
 * Video in voller Güte. Darum ist «Herunterladen» die Vorgabe; der Player
 * bleibt für den Fall, dass YouTube den Hub gerade nicht hereinlässt.
 *
 * Geholt wird nur ein Stück vom Anfang: Diese Videos dauern oft zehn
 * Stunden, und für eine Schleife reichen Minuten.
 */
export function YoutubeWahl({
  art,
  minuten,
  onArt,
  onMinuten,
  styles,
}: {
  art: YoutubeArt;
  minuten: number;
  onArt: (art: YoutubeArt) => void;
  onMinuten: (minuten: number) => void;
  styles: Stile;
}) {
  return (
    <View style={{ gap: 6 }}>
      <View style={styles.chips} accessibilityRole="radiogroup" accessibilityLabel="YouTube-Video">
        {(
          [
            { key: 'laden', label: 'Herunterladen' },
            { key: 'strom', label: 'Über YouTube abspielen' },
          ] as { key: YoutubeArt; label: string }[]
        ).map((wahl) => (
          <Pressable
            key={wahl.key}
            onPress={() => onArt(wahl.key)}
            accessibilityRole="radio"
            accessibilityState={{ selected: art === wahl.key }}
            style={[styles.chip, art === wahl.key && styles.chipAn]}
          >
            <Text style={[styles.chipText, art === wahl.key && styles.chipTextAn]}>{wahl.label}</Text>
          </Pressable>
        ))}
      </View>
      {art === 'laden' ? (
        <>
          <View style={styles.chips} accessibilityRole="radiogroup" accessibilityLabel="Länge des Stücks">
            {MINUTEN.map((wert) => (
              <Pressable
                key={wert}
                onPress={() => onMinuten(wert)}
                accessibilityRole="radio"
                accessibilityState={{ selected: minuten === wert }}
                accessibilityLabel={`Die ersten ${wert} Minuten`}
                style={[styles.chip, minuten === wert && styles.chipAn]}
              >
                <Text style={[styles.chipText, minuten === wert && styles.chipTextAn]}>{wert} min</Text>
              </Pressable>
            ))}
          </View>
          <Text style={styles.klein}>
            Der Hub holt die ersten {minuten} Minuten in 1080p und legt sie als Datei ab. Danach läuft das Video
            ohne Internet, ohne Werbung und in nahtloser Schleife. Das Holen dauert je nach Leitung ein paar
            Minuten.
          </Text>
        </>
      ) : (
        <Text style={styles.klein}>
          Der Beamer spielt das Video direkt über YouTube. Dafür braucht er Internet, YouTube bestimmt die Güte
          und kann Werbung davorsetzen, und manche Videos erlauben das nicht.
        </Text>
      )}
    </View>
  );
}
