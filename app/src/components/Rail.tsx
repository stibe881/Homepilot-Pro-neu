import { Ionicons } from '@expo/vector-icons';
import React, { useMemo } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { Colors, icon, radius, useColors } from '../theme';
import { favoritenOrdnen } from '../lib/favoritenordnung';
import { MAX_SCHRIFT } from '../lib/schrift';

// Die Liste der Bereiche und ihre Namen wohnen in lib/bereiche.ts -
// sie werden auch ohne Leiste gebraucht (Auffangnetz, Riegel,
// Seitenhilfe). Hier durchgereicht, damit die bisherigen Importe
// «aus der Leiste» weiter gelten.
import { bereichTint, bereichTon, type Section } from '../lib/bereiche';

export type { Section } from '../lib/bereiche';
export { SECTION_LABEL } from '../lib/bereiche';

/** `needs` nennt die Berechtigung, ohne die der Punkt gar nicht erscheint. */
const ITEMS: {
  key: Section;
  icon: keyof typeof Ionicons.glyphMap;
  label: string;
  needs?: string;
}[] = [
  { key: 'start', icon: 'home-outline', label: 'Start' },
  { key: 'home', icon: 'grid-outline', label: 'Räume' },
  { key: 'light', icon: 'bulb-outline', label: 'Licht' },
  { key: 'covers', icon: 'reorder-four-outline', label: 'Storen' },
  { key: 'cameras', icon: 'videocam-outline', label: 'Kameras' },
  { key: 'family', icon: 'people-outline', label: 'Familie' },
  // Eine Staffelei: die Wand als Leinwand (Punkt 749).
  { key: 'beamer', icon: 'easel-outline', label: 'Beamer' },
  { key: 'settings', icon: 'settings-outline', label: 'Einstellungen' },
];

/** Welche Bereiche die Leiste für diese Person zeigt, in ihrer
 *  Reihenfolge (rein, testbar) - dieselbe Liste, aus der die Leiste
 *  ihre Knöpfe baut, und der die Wischgeste folgt (Punkt 522).
 *
 *  `reihenfolge` ist die selbst gezogene Reiter-Ordnung dieser Person
 *  (Punkt 670 der Werkbank, hooks/usePrefs.ts: `reiterOrder`) - ohne sie
 *  gilt die feste Reihenfolge aus `ITEMS`. Dieselbe Funktion wie bei den
 *  Favoriten (lib/favoritenordnung.ts): Was in der Reihenfolge fehlt,
 *  hängt sich hinten an, statt zu verschwinden. */
export function sichtbareBereiche(
  capabilities: string[] = [],
  hidden: Section[] = [],
  reihenfolge?: readonly string[] | null
): Section[] {
  const sichtbar = ITEMS.filter(
    (item) =>
      (!item.needs || capabilities.includes(item.needs)) && !hidden.includes(item.key)
  ).map((item) => ({ id: item.key as string }));
  return favoritenOrdnen(sichtbar, reihenfolge).map((eintrag) => eintrag.id as Section);
}

interface Props {
  active: Section;
  onSelect: (section: Section) => void;
  /** Senkrecht als Seitenleiste (Tablet) oder waagrecht unten (Telefon). */
  vertical: boolean;
  bottomInset?: number;
  /** Berechtigungen des angemeldeten Benutzers. */
  capabilities?: string[];
  /** Für Gäste ausgeblendete Bereiche (nicht freigegebene Features). */
  hidden?: Section[];
  /** Der Farbwinkel des Orts (Punkt 525): im Zimmer der des Raums,
   *  sonst der des Bereichs. Ohne Angabe färbt die Leiste nach Bereich. */
  ton?: number | null;
  /** Die selbst gezogene Reihenfolge der Reiter (Punkt 670,
   *  `eigenePrefs.reiterOrder`). Ohne Angabe die feste Reihenfolge aus
   *  `ITEMS`. */
  reihenfolge?: readonly string[] | null;
}

export function Rail({
  active,
  onSelect,
  vertical,
  bottomInset = 0,
  capabilities = [],
  hidden = [],
  ton,
  reihenfolge,
}: Props) {
  const colors = useColors();
  const styles = useMemo(() => makeStyles(colors), [colors]);
  const byKey = new Map(ITEMS.map((item) => [item.key, item]));
  const items = sichtbareBereiche(capabilities, hidden, reihenfolge)
    .map((key) => byKey.get(key))
    .filter((item): item is (typeof ITEMS)[number] => !!item);
  return (
    <View
      style={[
        vertical ? styles.rail : styles.bar,
        !vertical && { paddingBottom: Math.max(bottomInset, 10) },
      ]}
    >
      {items.map((item) => {
        const selected = item.key === active;
        return (
          <Pressable
            key={item.key}
            onPress={() => onSelect(item.key)}
            accessibilityRole="tab"
            accessibilityState={{ selected }}
            accessibilityLabel={item.label}
            style={({ pressed }) => [
              vertical ? styles.railItem : styles.barItem,
              selected && styles.selected,
              // Die Farbe des Orts auf dem gewählten Punkt (Punkt 525).
              selected && {
                backgroundColor:
                  bereichTint(ton === undefined ? bereichTon(item.key) : ton) ??
                  colors.surfaceStrong,
              },
              pressed && { opacity: 0.7 },
            ]}
          >
            <Ionicons
              name={item.icon}
              size={vertical ? icon.gross + 2 : icon.gross}
              color={selected ? colors.ink : colors.onGradientSoft}
            />
            {!vertical && (
              // Eine Zeile, notfalls abgeschnitten: In der geteilten
              // Ansicht auf dem iPad ist die App 320 Punkte breit, und
              // «Einstellungen» ist dort breiter als sein Feld. Vorher
              // ragte es über den rechten Rand hinaus und schob die ganze
              // Seite drei Punkte nach links.
              <Text
                numberOfLines={1}
                // Bis 160 % mitwachsen, dann halten - sonst schiebt die
                // Leiste den Inhalt weg (Punkt 66, lib/schrift.ts).
                maxFontSizeMultiplier={MAX_SCHRIFT}
                style={[styles.barLabel, selected && { color: colors.ink }]}
              >
                {item.label}
              </Text>
            )}
          </Pressable>
        );
      })}
    </View>
  );
}

const makeStyles = (colors: Colors) =>
  StyleSheet.create({
  rail: {
    width: 78,
    paddingVertical: 20,
    alignItems: 'center',
    gap: 18,
  },
  railItem: {
    width: 52,
    height: 52,
    borderRadius: radius.control,
    alignItems: 'center',
    justifyContent: 'center',
  },
  bar: {
    flexDirection: 'row',
    justifyContent: 'space-around',
    alignItems: 'center',
    paddingTop: 10,
    paddingHorizontal: 8,
    backgroundColor: colors.surfaceSoft,
    borderTopWidth: 1,
    borderTopColor: colors.surfaceBorder,
  },
  barItem: {
    flex: 1,
    // Ohne minWidth: 0 darf ein Flex-Kind breiter werden als sein
    // Anteil, sobald sein Inhalt es verlangt – dann schiebt die längste
    // Beschriftung die Leiste über den Rand.
    minWidth: 0,
    alignItems: 'center',
    gap: 3,
    paddingVertical: 6,
    borderRadius: radius.control,
  },
  barLabel: {
    fontSize: 11,
    fontWeight: '600',
    color: colors.onGradientSoft,
    maxWidth: '100%',
  },
  selected: {
    backgroundColor: colors.surfaceStrong,
  },
});
