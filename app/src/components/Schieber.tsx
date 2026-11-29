import React, { useMemo, useRef, useState } from 'react';
import { PanResponder, StyleSheet, View } from 'react-native';

import { Colors, useColors } from '../theme';

/**
 * Ein waagrechter Schieberegler von 0 bis 1 (Punkt 749 der Werkbank).
 *
 * Für die Regler des Beamers: Schneedichte, Flammen, Helligkeit. Er
 * meldet **während** des Ziehens (`onAendern`) und noch einmal beim
 * Loslassen (`onFertig`) - die Wand soll dem Finger folgen, nicht erst
 * reagieren, wenn er weg ist.
 *
 * Solange der Finger zieht, gilt sein Wert und nicht der von aussen:
 * Sonst spränge der Knopf zurück, sobald der Hub den vorletzten Wert
 * bestätigt.
 */
export function Schieber({
  wert,
  onAendern,
  onFertig,
  label,
  farbe,
}: {
  wert: number;
  onAendern: (wert: number) => void;
  onFertig?: (wert: number) => void;
  /** Was er stellt - für die Sprachausgabe. */
  label: string;
  farbe?: string;
}) {
  const colors = useColors();
  const styles = useMemo(() => makeStyles(colors), [colors]);
  const breite = useRef(1);
  const start = useRef(0);
  const letzter = useRef(wert);
  const [gezogen, setGezogen] = useState<number | null>(null);
  const melden = useRef({ onAendern, onFertig });
  melden.current = { onAendern, onFertig };

  const griff = useMemo(() => {
    const ausX = (x: number) => Math.max(0, Math.min(1, x / Math.max(1, breite.current)));
    return PanResponder.create({
      onStartShouldSetPanResponder: () => true,
      onMoveShouldSetPanResponder: () => true,
      onPanResponderTerminationRequest: () => false,
      onPanResponderGrant: (event) => {
        start.current = event.nativeEvent.locationX;
        letzter.current = ausX(start.current);
        setGezogen(letzter.current);
        melden.current.onAendern(letzter.current);
      },
      onPanResponderMove: (_event, geste) => {
        letzter.current = ausX(start.current + geste.dx);
        setGezogen(letzter.current);
        melden.current.onAendern(letzter.current);
      },
      onPanResponderRelease: () => {
        setGezogen(null);
        melden.current.onFertig?.(letzter.current);
      },
      onPanResponderTerminate: () => setGezogen(null),
    });
  }, []);

  const zeigt = Math.max(0, Math.min(1, gezogen ?? wert));
  const schritt = (richtung: number) => {
    const neu = Math.max(0, Math.min(1, Math.round((zeigt + richtung * 0.1) * 10) / 10));
    onAendern(neu);
    onFertig?.(neu);
  };

  return (
    <View
      {...griff.panHandlers}
      onLayout={(event) => {
        breite.current = event.nativeEvent.layout.width;
      }}
      accessible
      accessibilityRole="adjustable"
      accessibilityLabel={label}
      accessibilityValue={{ min: 0, max: 100, now: Math.round(zeigt * 100) }}
      accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]}
      onAccessibilityAction={(event) => schritt(event.nativeEvent.actionName === 'increment' ? 1 : -1)}
      style={styles.flaeche}
    >
      <View pointerEvents="none" style={styles.bahn}>
        <View
          style={[styles.fuellung, { width: `${zeigt * 100}%`, backgroundColor: farbe ?? colors.accent }]}
        />
      </View>
      <View
        pointerEvents="none"
        style={[styles.knopf, { left: `${zeigt * 100}%`, borderColor: farbe ?? colors.accent }]}
      />
    </View>
  );
}

const KNOPF = 22;

const makeStyles = (colors: Colors) =>
  StyleSheet.create({
    // Die Fläche ist höher als die Bahn: Ein Finger trifft keine sechs Punkte.
    flaeche: { height: 36, justifyContent: 'center', marginHorizontal: KNOPF / 2 },
    bahn: { height: 6, borderRadius: 3, backgroundColor: colors.off, overflow: 'hidden' },
    fuellung: { height: 6 },
    knopf: {
      position: 'absolute',
      width: KNOPF,
      height: KNOPF,
      borderRadius: KNOPF / 2,
      marginLeft: -KNOPF / 2,
      backgroundColor: colors.surfaceStrong,
      borderWidth: 3,
    },
  });
