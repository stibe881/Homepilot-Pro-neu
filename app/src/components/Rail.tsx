import { Ionicons } from '@expo/vector-icons';
import React, { useMemo } from 'react';
import { Pressable, StyleSheet, Text, View, useWindowDimensions } from 'react-native';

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
  // Ein Würfel: das Haus als Körper statt als Liste (Punkt 782). Vor dem
  // Beamer - der bleibt der letzte Reiter vor den Einstellungen.
  { key: 'haus3d', icon: 'cube-outline', label: '3D-Haus' },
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
 *  hängt sich hinten an, statt zu verschwinden.
 *
 *  Mit einer Ausnahme (Punkt 782): Hinten heisst **vor den
 *  Einstellungen**, sofern die in der gezogenen Reihenfolge stehen **und
 *  dort zuletzt**. Wer seine Reiter je geordnet hat, hat damit alle
 *  gespeichert, die es damals gab - auch «Einstellungen» am Schluss. Ein
 *  Reiter, der später dazukommt (das 3D-Haus, oder Kameras nach der ersten
 *  Kamera), landete sonst dahinter, als einziger unter dem Zahnrad.
 *  Hat jemand die Einstellungen aber nach vorn oder in die Mitte gezogen,
 *  war «vor den Einstellungen» für ihn nie «hinten»: Der Neue gehört dann
 *  ans Ende wie überall sonst, nicht mitten in seine eigene Ordnung. */
export function sichtbareBereiche(
  capabilities: string[] = [],
  hidden: Section[] = [],
  reihenfolge?: readonly string[] | null
): Section[] {
  const sichtbar = ITEMS.filter(
    (item) =>
      (!item.needs || capabilities.includes(item.needs)) && !hidden.includes(item.key)
  ).map((item) => ({ id: item.key as string }));
  const geordnet = favoritenOrdnen(sichtbar, reihenfolge).map(
    (eintrag) => eintrag.id as Section
  );
  const gezogen = new Set(reihenfolge ?? []);
  // Stehen die Einstellungen nicht in der Reihenfolge, hängen sie selbst
  // hinten an, und zwar zuletzt (so steht es in `ITEMS`); sind sie
  // ausgeblendet, gibt es kein Davor. Beide Male bleibt alles, wie es ist.
  if (!gezogen.has('settings') || !geordnet.includes('settings')) return geordnet;
  const neu = geordnet.filter((key) => !gezogen.has(key));
  if (neu.length === 0) return geordnet;
  const alt = geordnet.filter((key) => gezogen.has(key));
  // Nur wenn die Einstellungen am Schluss stehen: Sonst hat die Person sie
  // selbst verschoben, und `favoritenOrdnen` hat den Neuen schon hinten
  // angehängt - dort bleibt er.
  if (alt[alt.length - 1] !== 'settings') return geordnet;
  return [...alt.slice(0, -1), ...neu, 'settings'];
}

/** Die Masse der senkrechten Leiste. An einer Stelle, weil
 *  `leistenAbstand` mit denselben Zahlen rechnet, mit denen die Stile
 *  zeichnen. */
const RAIL_RAND = 20;
const RAIL_FELD = 52;
const RAIL_ABSTAND = 18;
/** Enger rücken die Reiter nicht zusammen: Darunter trifft ein Finger
 *  zwei. */
const RAIL_ABSTAND_MINDESTENS = 4;

/**
 * Der Abstand zwischen den Reitern der senkrechten Leiste (rein, testbar).
 *
 * Die Leiste rollt nicht, und ihre Masse sind fest. Mit dem 3D-Haus
 * (Punkt 782) sind es in einem Haus mit Kameras neun Reiter, und die
 * brauchen 652 Punkte. Ein Browserfenster auf einem kleinen Laptop hat
 * 620: Gemessen stand «Einstellungen» dort zwölf Punkte unter dem Rand,
 * und bei 600 liess es sich nicht mehr antippen, ohne die ganze Seite zu
 * rollen - mit acht Reitern hatte beides noch gepasst.
 *
 * Statt zu rollen, rücken die Reiter zusammen, gerade so weit, wie es
 * braucht. Wo Platz ist, ändert sich nichts.
 */
export function leistenAbstand(hoehe: number, anzahl: number): number {
  if (anzahl < 2 || !Number.isFinite(hoehe)) return RAIL_ABSTAND;
  const frei = hoehe - 2 * RAIL_RAND - anzahl * RAIL_FELD;
  const passend = Math.floor(frei / (anzahl - 1));
  return Math.max(RAIL_ABSTAND_MINDESTENS, Math.min(RAIL_ABSTAND, passend));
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
  // Die Fensterhöhe, nicht die eigene: Die Leiste ist so hoch wie ihr
  // Inhalt, sobald der nicht mehr passt - an ihr selbst liesse sich das
  // Zuwenig also gar nicht ablesen.
  const { height } = useWindowDimensions();
  const byKey = new Map(ITEMS.map((item) => [item.key, item]));
  const items = sichtbareBereiche(capabilities, hidden, reihenfolge)
    .map((key) => byKey.get(key))
    .filter((item): item is (typeof ITEMS)[number] => !!item);
  return (
    <View
      style={[
        vertical ? styles.rail : styles.bar,
        vertical && { gap: leistenAbstand(height, items.length) },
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
    paddingVertical: RAIL_RAND,
    alignItems: 'center',
    gap: RAIL_ABSTAND,
  },
  railItem: {
    width: RAIL_FELD,
    height: RAIL_FELD,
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
