import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import { Pressable, Text, View } from 'react-native';

import { Entity } from '../../api/types';
import { Section } from '../../components/Rail';
import { UserPrefs } from '../../hooks/usePrefs';
import { useColors } from '../../theme';
import { DashboardStile } from './stile';

/**
 * Die zwei Zeilen über den Kameras: «Alle nebeneinander» und der
 * Schalter zwischen fester Reihenfolge und «Bewegung zuerst».
 *
 * Aus dem Bildschirm herausgelöst mit Punkt 268 der Werkbank; was sie
 * schalten, gehört weiter dem Bildschirm (Kamerawand, persönliche Wahl).
 */
export interface KameraschalterProps {
  editing: boolean;
  eigenePrefs: UserPrefs;
  rest: Entity[];
  section: Section;
  setKameraDynamisch: (on: boolean) => void;
  setWandOffen: React.Dispatch<React.SetStateAction<boolean>>;
  styles: DashboardStile;
}

export function Kameraschalter({
  editing,
  eigenePrefs,
  rest,
  section,
  setKameraDynamisch,
  setWandOffen,
  styles,
}: KameraschalterProps) {
  const colors = useColors();
  return (
    <>
      {/* Bei sechs Kameras ist die feste Reihenfolge die richtige,
          solange nichts los ist - man greift nach der Kamera, von
          der man weiss, wo sie steht. Sobald etwas los ist, ist sie
          die falsche. Deshalb umschaltbar, und zwar je Person: Am
          Wandpanel im Flur will man etwas anderes als auf dem
          Telefon. */}
      {section === 'cameras' && rest.length > 1 && !editing ? (
        <Pressable
          onPress={() => setWandOffen(true)}
          accessibilityRole="button"
          accessibilityLabel="Alle Kameras nebeneinander zeigen"
          style={({ pressed }) => [styles.kameraSort, pressed && { opacity: 0.8 }]}
        >
          <Ionicons name="grid-outline" size={18} color={colors.onGradientSoft} />
          <View style={{ flex: 1 }}>
            <Text style={styles.reorderText}>Alle nebeneinander</Text>
            <Text style={styles.kameraSortHint}>
              Standbilder, die sich von selbst auffrischen – antippen zeigt eine gross und
              live.
            </Text>
          </View>
          <Ionicons name="chevron-forward" size={22} color={colors.inkFaint} />
        </Pressable>
      ) : null}
      {section === 'cameras' && rest.length > 1 && !editing ? (
        <Pressable
          onPress={() => setKameraDynamisch(!eigenePrefs.kameraDynamisch)}
          accessibilityRole="switch"
          accessibilityState={{ checked: !!eigenePrefs.kameraDynamisch }}
          accessibilityLabel={
            eigenePrefs.kameraDynamisch
              ? 'Kameras wieder in fester Reihenfolge zeigen'
              : 'Kameras nach Bewegung sortieren'
          }
          style={({ pressed }) => [styles.kameraSort, pressed && { opacity: 0.8 }]}
        >
          <Ionicons
            name={eigenePrefs.kameraDynamisch ? 'walk' : 'list-outline'}
            size={18}
            color={eigenePrefs.kameraDynamisch ? colors.accent : colors.onGradientSoft}
          />
          <View style={{ flex: 1 }}>
            <Text style={styles.reorderText}>
              {eigenePrefs.kameraDynamisch ? 'Bewegung zuerst' : 'Feste Reihenfolge'}
            </Text>
            <Text style={styles.kameraSortHint}>
              {eigenePrefs.kameraDynamisch
                ? 'Was gerade meldet, steht oben – danach das eben Gewesene. Gilt nur für dich.'
                : 'Immer dieselbe Reihenfolge, egal was gerade passiert.'}
            </Text>
          </View>
          <Ionicons
            name={eigenePrefs.kameraDynamisch ? 'toggle' : 'toggle-outline'}
            size={30}
            color={eigenePrefs.kameraDynamisch ? colors.accent : colors.inkFaint}
          />
        </Pressable>
      ) : null}
    </>
  );
}
