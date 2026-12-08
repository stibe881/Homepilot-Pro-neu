import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import React, { useMemo } from 'react';
import {
  ActivityIndicator,
  Pressable,
  StyleSheet,
  Text,
  View,
  ViewStyle,
} from 'react-native';

import { dauer, hinweis } from '../lib/langdruck';

import {
  Colors,
  Typmass,
  kachel,
  radius,
  trefferRand,
  treffer,
  type,
  useColors,
  useTheme,
  useTyp,
} from '../theme';

/** Gemeinsame Glaskachel: Fläche, Rundung, Schatten. */
export function Card({
  children,
  style,
  tint,
  verlauf,
  label,
  dimmed,
  onPress,
  onLongPress,
}: {
  children: React.ReactNode;
  style?: ViewStyle;
  tint?: string;
  /** Zwei Töne, und die ganze Kachel trägt sie. Für die Kacheln, die
   *  selbst der Knopf sind - die Szene trägt so ihre Farbe, statt sie
   *  in einem Feld darin zu zeigen (lib/szenenfarbe.ts). Ein flacher
   *  `tint` täte es nicht: Der Verlauf ist es, der die Fläche als Knopf
   *  lesbar macht statt als eingefärbte Karte. */
  verlauf?: [string, string, ...string[]];
  /** Vorlesetext, wenn die ganze Kachel ein Knopf ist. Ohne ihn läse
   *  VoiceOver den ganzen Inhalt vor, statt zu sagen, was passiert. */
  label?: string;
  dimmed?: boolean;
  onPress?: () => void;
  onLongPress?: () => void;
}) {
  const colors = useColors();
  const { flach, schein } = useTheme();
  const styles = useMemo(() => makeStyles(colors), [colors]);
  // Der Schein eines Designs (Neon, Punkt 781) tritt an die Stelle des
  // grauen Schlagschattens: gleichmässig rundum statt nach unten, und in
  // der Farbe der Kante. Hier und nicht in jedem Bauteil, weil fast
  // jede Fläche der App eine `Card` ist.
  const leuchten = useMemo(
    () =>
      schein
        ? {
            shadowColor: schein.farbe,
            shadowOpacity: schein.staerke,
            shadowRadius: schein.weite,
            shadowOffset: { width: 0, height: 0 },
          }
        : null,
    [schein]
  );
  const content = [
    styles.card,
    // Ein flaches Design (Graphit) kennt keinen Schatten: Die Kachel
    // hebt sich durch ihre Fläche und eine feine Kante ab.
    flach ? styles.flach : null,
    leuchten,
    tint ? { backgroundColor: tint } : null,
    // Der Verlauf liegt als eigene Fläche darin und braucht die
    // Beschneidung - sonst stünde er über die Rundung hinaus.
    verlauf ? { overflow: 'hidden' as const } : null,
    dimmed ? styles.dimmed : null,
    style,
  ];
  const inhalt = (
    <>
      {verlauf ? (
        <LinearGradient
          colors={verlauf}
          start={{ x: 0, y: 0 }}
          end={{ x: 1, y: 1 }}
          style={StyleSheet.absoluteFill}
          pointerEvents="none"
        />
      ) : null}
      {children}
    </>
  );
  if (onPress || onLongPress) {
    return (
      <Pressable
        onPress={onPress}
        onLongPress={onLongPress}
        // Eine Dauer fürs ganze Haus statt der Vorgabe von React Native:
        // Was eine Kachel per Langdruck öffnet, ist ein Blatt oder ein
        // Menü - nichts, was kaputtgeht, und dafür ist die Vorgabe von
        // einer halben Sekunde zu lang (lib/langdruck.ts).
        delayLongPress={dauer('schnell')}
        accessibilityRole="button"
        accessibilityLabel={label}
        // Ohne das ist der Langdruck für jemanden, der die App vorlesen
        // lässt, schlicht nicht da: VoiceOver liest onLongPress nicht
        // von selbst vor.
        accessibilityHint={onLongPress ? hinweis('Zeigt mehr zu dieser Kachel', 'schnell') : undefined}
        style={({ pressed }) => [...content, pressed && { opacity: 0.85 }]}
      >
        {inhalt}
      </Pressable>
    );
  }
  return <View style={content}>{inhalt}</View>;
}

/**
 * Kopfzeile jeder Gerätekachel (Punkt 761 der Werkbank).
 *
 * Gemeldet: «Die Raumkarten sehen nicht modern aus.» Der Name stand
 * zuunterst, klein, unter einem grossen «An» - man las zuerst den
 * Zustand und suchte dann, wovon. Jetzt steht oben, *was* die Kachel
 * ist: ein Symbol in einem runden Feld, daneben Name und Art, rechts der
 * Schalter. Darunter folgt, was sie gerade tut. Dieselbe Zeile auf jeder
 * Kachel, damit eine Wand davon als Reihe gelesen wird statt als
 * Sammlung. Auf einer halbbreiten Telefonkachel steht der Name unter
 * Feld und Schalter - sonst bräche «Licht Schlafzimmer» mitten im Wort.
 *
 * Das Feld trägt die Farbe des Zustands: grau für aus, die Lichtfarbe
 * für eine brennende Lampe. Es ersetzt die vollflächig eingefärbte
 * Kachel - ein Punkt Farbe sagt dasselbe, ohne dass die Schrift darauf
 * um ihre Lesbarkeit kämpft.
 */
export function CardHead({
  icon,
  title,
  subtitle,
  aktiv,
  feldFarbe,
  symbolFarbe,
  on,
  onToggle,
  toggleLabel,
  pending,
  onLongPress,
  rechts,
  schmal,
}: {
  icon: keyof typeof Ionicons.glyphMap;
  title: string;
  subtitle?: string | null;
  /** Das Gerät tut gerade etwas - das Feld leuchtet. */
  aktiv?: boolean;
  /** Eigene Farbe fürs Feld (die Lichtfarbe); sonst der Akzent für «an». */
  feldFarbe?: string;
  symbolFarbe?: string;
  on?: boolean;
  onToggle?: () => void;
  toggleLabel?: string;
  pending?: boolean;
  onLongPress?: () => void;
  /** Statt des Schalters: etwa der Zustandspunkt der Lichtkachel. */
  rechts?: React.ReactNode;
  /** Halbbreite Telefonkachel: Neben Feld und Schalter bleiben dort
   *  vierzig Punkte für den Namen - «Kaff…» in drei Zeilen. Dann stehen
   *  Feld und Schalter oben, der Name darunter über die ganze Breite. */
  schmal?: boolean;
}) {
  const colors = useColors();
  const typ = useTyp();
  const styles = useMemo(() => makeStyles(colors, typ), [colors, typ]);
  const feld = (
    <View style={[styles.headFeld, aktiv && { backgroundColor: feldFarbe ?? colors.onSoft }]}>
      <Ionicons
        name={icon}
        size={20}
        color={aktiv ? symbolFarbe ?? colors.on : colors.inkSoft}
      />
    </View>
  );
  const text = (
    <View style={styles.headText}>
      <Text numberOfLines={2} onLongPress={onLongPress} style={styles.title}>
        {title}
      </Text>
      {subtitle ? (
        <Text numberOfLines={1} style={styles.subtitle}>
          {subtitle}
        </Text>
      ) : null}
    </View>
  );
  const schalter =
    rechts ??
    (onToggle ? (
      <PowerButton on={!!on} onPress={onToggle} pending={pending} label={toggleLabel} />
    ) : null);
  if (schmal) {
    return (
      <View style={styles.headSchmal}>
        <View style={styles.headOben}>
          {feld}
          {schalter}
        </View>
        {text}
      </View>
    );
  }
  return (
    <View style={styles.head}>
      {feld}
      {text}
      {schalter}
    </View>
  );
}

export function PowerButton({
  on,
  onPress,
  pending,
  label,
}: {
  on: boolean;
  onPress: () => void;
  pending?: boolean;
  label?: string;
}) {
  const colors = useColors();
  const styles = useMemo(() => makeStyles(colors), [colors]);
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="switch"
      accessibilityState={{ checked: on, busy: !!pending }}
      accessibilityLabel={label ?? (on ? 'Ausschalten' : 'Einschalten')}
      style={({ pressed }) => [styles.power, (pressed || pending) && { opacity: 0.55 }]}
    >
      {/* Der Ring ist das, was man sieht; der Knopf darum das, was man
          trifft (Punkt 613): 44 Punkte, wie Apple es verlangt, bei
          gleichem Platz in der Zeile - der Kasten ragt mit negativem
          Rand über den Ring hinaus. Kein hitSlop, weil das im Browser
          nichts tut, und am Wandpanel läuft der Browser. */}
      <View
        style={[
          styles.powerRing,
          { borderColor: on ? colors.on : colors.off },
          on && { backgroundColor: colors.onSoft },
        ]}
      >
        {pending ? (
          <ActivityIndicator size="small" color={on ? colors.on : colors.inkFaint} />
        ) : (
          <Ionicons name="power" size={17} color={on ? colors.on : colors.inkFaint} />
        )}
      </View>
    </Pressable>
  );
}

/** Der sichtbare Ring des Ein/Aus-Knopfs. */
const POWER_RING = 34;

const makeStyles = (colors: Colors, typ: Typmass = type) =>
  StyleSheet.create({
  card: {
    backgroundColor: colors.surface,
    borderRadius: radius.card,
    borderWidth: 1,
    borderColor: colors.surfaceBorder,
    padding: 16,
    justifyContent: 'space-between',
    gap: 12,
    minHeight: kachel.mindesthoehe,
    shadowColor: '#2A3444',
    shadowOpacity: 0.12,
    shadowRadius: 18,
    shadowOffset: { width: 0, height: 8 },
  },
  dimmed: { opacity: 0.55 },
  flach: { shadowOpacity: 0, shadowRadius: 0, elevation: 0 },
  head: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  headFeld: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: 'center',
    justifyContent: 'center',
    // `off`, nicht `surfaceSoft`: Im hellen Bild ist das weiche Weiss
    // auf der weissen Kachel nicht zu sehen.
    backgroundColor: colors.off,
  },
  headText: { flex: 1, minWidth: 0, gap: 1 },
  headSchmal: { gap: 10 },
  headOben: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  title: {
    color: colors.ink,
    fontSize: typ.cardTitle,
    fontWeight: '600',
  },
  subtitle: {
    color: colors.inkSoft,
    fontSize: typ.cardSub,
    flexShrink: 1,
  },
  power: {
    width: treffer.mindest,
    height: treffer.mindest,
    // Der negative Rand nimmt dem Kasten wieder, was er über den Ring
    // hinaus misst: In der Zeile belegt der Knopf weiter 34 Punkte.
    margin: -trefferRand(POWER_RING),
    alignItems: 'center',
    justifyContent: 'center',
  },
  powerRing: {
    width: POWER_RING,
    height: POWER_RING,
    borderRadius: POWER_RING / 2,
    borderWidth: 1.5,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
