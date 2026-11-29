import { Ionicons } from '@expo/vector-icons';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { PanResponder, Pressable, Text, View } from 'react-native';
import Svg, { Line, Polygon } from 'react-native-svg';

import { Card } from '../../components/Card';
import {
  BeamerSicht,
  BeamerTyp,
  ECKEN_NAMEN,
  ECKEN_STANDARD,
  Ecken,
  eckeVerschieben,
  unverzerrt,
} from '../../lib/beamer';
import { Colors } from '../../theme';
import { Stile } from './stil';

/**
 * Das Bild an der Wand ausrichten (Punkt 749): vier Eckpunkte.
 *
 * Solange diese Ansicht offen ist, zeigt der Beamer ein Testbild mit
 * nummerierten, farbigen Ecken. Man zieht einen Punkt hier und sieht ihn
 * dort wandern - oder tippt die Pfeile, für das letzte bisschen.
 *
 * **Je Format ein eigenes Viereck.** Ein Fenster projiziert man klein und
 * auf Augenhöhe, ein Panorama über die ganze Wand; wer das eine
 * ausgerichtet hat, soll das andere nicht verlieren. Der Umschalter oben
 * wechselt, welches man gerade stellt.
 */
const FARBEN = ['#ff5a5a', '#5aff7a', '#5aa0ff', '#ffd95a'];
const SCHRITTE = [
  { wert: 0.001, label: 'fein' },
  { wert: 0.005, label: 'mittel' },
  { wert: 0.02, label: 'grob' },
];
/** Wie viel Rand das Feld um das Bild lässt - Ecken dürfen nach aussen. */
const RAND = 0.14;

export function BeamerKalibrierung({
  sicht,
  aendern,
  eckenSetzen,
  start,
  onFertig,
  styles,
  colors,
}: {
  sicht: BeamerSicht;
  aendern: (aenderung: Record<string, unknown>) => void;
  eckenSetzen: (typ: BeamerTyp, ecken: Ecken) => void;
  start: BeamerTyp;
  onFertig: () => void;
  styles: Stile;
  colors: Colors;
}) {
  const [typ, setTyp] = useState<BeamerTyp>(start);
  const [gewaehlt, setGewaehlt] = useState(0);
  const [schritt, setSchritt] = useState(SCHRITTE[1].wert);
  const [feld, setFeld] = useState({ w: 1, h: 1 });
  const ecken = sicht.einstellungen.ecken[typ] ?? ECKEN_STANDARD;

  // Das Testbild an, solange die Ansicht offen ist - und im richtigen Format.
  const melden = useRef(aendern);
  melden.current = aendern;
  useEffect(() => {
    melden.current({ kalibrieren: true, typ });
  }, [typ]);
  useEffect(() => () => melden.current({ kalibrieren: false }), []);

  // Die Griffe lesen den jüngsten Stand aus einem Ref: Ein PanResponder
  // lebt länger als ein Zeichnen, und mit dem Stand von damals spränge
  // die Ecke bei jeder Bewegung an ihren Anfang zurück.
  const stand = useRef({ ecken, typ, feld });
  stand.current = { ecken, typ, feld };
  const anfang = useRef<[number, number]>([0, 0]);
  const griffe = useMemo(
    () =>
      [0, 1, 2, 3].map((index) =>
        PanResponder.create({
          onStartShouldSetPanResponder: () => true,
          onMoveShouldSetPanResponder: () => true,
          onPanResponderTerminationRequest: () => false,
          onPanResponderGrant: () => {
            setGewaehlt(index);
            anfang.current = [...stand.current.ecken[index]] as [number, number];
          },
          onPanResponderMove: (_event, geste) => {
            const { feld: f, ecken: e, typ: t } = stand.current;
            const breit = f.w * (1 - 2 * RAND);
            const hoch = f.h * (1 - 2 * RAND);
            const ziel: [number, number] = [anfang.current[0] + geste.dx / breit, anfang.current[1] + geste.dy / hoch];
            const neu = eckeVerschieben(e, index, ziel[0] - e[index][0], ziel[1] - e[index][1]);
            eckenSetzen(t, neu);
          },
        })
      ),
    [eckenSetzen]
  );

  const ort = (punkt: [number, number]) => ({
    x: feld.w * (RAND + punkt[0] * (1 - 2 * RAND)),
    y: feld.h * (RAND + punkt[1] * (1 - 2 * RAND)),
  });
  const punkte = ecken.map(ort);
  const schieben = (dx: number, dy: number) =>
    eckenSetzen(typ, eckeVerschieben(ecken, gewaehlt, dx * schritt, dy * schritt));
  const pfeil = (icon: keyof typeof Ionicons.glyphMap, dx: number, dy: number, label: string) => (
    <Pressable
      onPress={() => schieben(dx, dy)}
      accessibilityRole="button"
      accessibilityLabel={`Ecke ${ECKEN_NAMEN[gewaehlt]} ${label}`}
      style={({ pressed }) => [styles.knopf, { width: 56, paddingHorizontal: 0 }, pressed && { opacity: 0.6 }]}
    >
      <Ionicons name={icon} size={22} color={colors.ink} />
    </Pressable>
  );

  return (
    <View style={styles.stapel}>
      <View style={styles.kopf}>
        <Pressable onPress={onFertig} accessibilityRole="button" accessibilityLabel="Zurück zum Beamer" style={styles.zurueck}>
          <Ionicons name="chevron-back" size={18} color={colors.onGradient} />
          <Text style={styles.zurueckText}>Beamer</Text>
        </Pressable>
      </View>
      <Text style={styles.titel}>Bild ausrichten</Text>

      <View style={styles.chips}>
        {(['fenster', 'panorama'] as BeamerTyp[]).map((wahl) => (
          <Pressable
            key={wahl}
            onPress={() => setTyp(wahl)}
            accessibilityRole="radio"
            accessibilityState={{ selected: typ === wahl }}
            style={[styles.chip, styles.chipFrei, typ === wahl && styles.chipAn]}
          >
            <Text style={[styles.chipText, typ === wahl && styles.chipTextAn]}>
              {wahl === 'fenster' ? 'Fenster-Format' : 'Ganze Wand'}
            </Text>
          </Pressable>
        ))}
      </View>

      <Card style={styles.karte}>
        <Text style={styles.leise}>
          Auf der Wand steht jetzt ein Testbild mit vier farbigen Ecken. Eine Ecke hier ziehen -
          oder antippen und mit den Pfeilen schieben.
        </Text>
        <View
          onLayout={(event) => setFeld({ w: event.nativeEvent.layout.width, h: event.nativeEvent.layout.height })}
          style={{ width: '100%', aspectRatio: 16 / 9, backgroundColor: '#05070b', borderRadius: 12, overflow: 'hidden' }}
        >
          <Svg width={feld.w} height={feld.h} style={{ position: 'absolute' }}>
            {/* Das unverzerrte Bild als Anhalt. */}
            <Polygon
              points={ECKEN_STANDARD.map(ort).map((p) => `${p.x},${p.y}`).join(' ')}
              fill="none"
              stroke="rgba(255,255,255,0.22)"
              strokeDasharray="5 5"
            />
            <Polygon
              points={punkte.map((p) => `${p.x},${p.y}`).join(' ')}
              fill="rgba(110,155,255,0.16)"
              stroke="#ffffff"
              strokeWidth={2}
            />
            <Line x1={punkte[0].x} y1={punkte[0].y} x2={punkte[2].x} y2={punkte[2].y} stroke="rgba(255,255,255,0.3)" />
            <Line x1={punkte[1].x} y1={punkte[1].y} x2={punkte[3].x} y2={punkte[3].y} stroke="rgba(255,255,255,0.3)" />
          </Svg>
          {punkte.map((p, index) => (
            <View
              key={index}
              {...griffe[index].panHandlers}
              accessible
              accessibilityRole="button"
              accessibilityLabel={`Ecke ${index + 1}, ${ECKEN_NAMEN[index]}`}
              accessibilityState={{ selected: gewaehlt === index }}
              style={{
                position: 'absolute',
                left: p.x - 22,
                top: p.y - 22,
                width: 44,
                height: 44,
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <View
                style={{
                  width: gewaehlt === index ? 30 : 24,
                  height: gewaehlt === index ? 30 : 24,
                  borderRadius: 15,
                  backgroundColor: FARBEN[index],
                  borderWidth: gewaehlt === index ? 3 : 0,
                  borderColor: '#ffffff',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}
              >
                <Text style={[styles.markeText, { color: '#000000' }]}>{index + 1}</Text>
              </View>
            </View>
          ))}
        </View>

        <View style={styles.chips}>
          {ECKEN_NAMEN.map((name, index) => (
            <Pressable
              key={name}
              onPress={() => setGewaehlt(index)}
              accessibilityRole="radio"
              accessibilityState={{ selected: gewaehlt === index }}
              style={[styles.chip, gewaehlt === index && styles.chipAn]}
            >
              <Text style={[styles.chipText, gewaehlt === index && styles.chipTextAn]}>
                {index + 1} · {name}
              </Text>
            </Pressable>
          ))}
        </View>

        <View style={{ alignItems: 'center', gap: 8 }}>
          {pfeil('chevron-up', 0, -1, 'nach oben')}
          <View style={styles.zeile}>
            {pfeil('chevron-back', -1, 0, 'nach links')}
            <View style={{ width: 56, alignItems: 'center' }}>
              <View style={[styles.punkt, { width: 14, height: 14, borderRadius: 7, backgroundColor: FARBEN[gewaehlt] }]} />
            </View>
            {pfeil('chevron-forward', 1, 0, 'nach rechts')}
          </View>
          {pfeil('chevron-down', 0, 1, 'nach unten')}
        </View>

        <View style={styles.zwischen}>
          <Text style={styles.text}>Schrittweite</Text>
          <View style={styles.chips}>
            {SCHRITTE.map((wahl) => (
              <Pressable
                key={wahl.label}
                onPress={() => setSchritt(wahl.wert)}
                accessibilityRole="radio"
                accessibilityState={{ selected: schritt === wahl.wert }}
                style={[styles.chip, schritt === wahl.wert && styles.chipAn]}
              >
                <Text style={[styles.chipText, schritt === wahl.wert && styles.chipTextAn]}>{wahl.label}</Text>
              </Pressable>
            ))}
          </View>
        </View>
        <Text style={styles.klein}>
          «fein» ist ein Tausendstel der Bildbreite - auf einer Wand von zwei Metern zwei
          Millimeter.
        </Text>

        <Pressable
          onPress={() => eckenSetzen(typ, ECKEN_STANDARD)}
          disabled={unverzerrt(ecken)}
          accessibilityRole="button"
          style={({ pressed }) => [styles.knopf, pressed && { opacity: 0.7 }, unverzerrt(ecken) && { opacity: 0.4 }]}
        >
          <Ionicons name="refresh-outline" size={18} color={colors.ink} />
          <Text style={styles.knopfText}>Zurück auf unverzerrt</Text>
        </Pressable>
      </Card>

      <Pressable
        onPress={onFertig}
        accessibilityRole="button"
        style={({ pressed }) => [styles.knopf, styles.knopfHaupt, pressed && { opacity: 0.8 }]}
      >
        <Text style={[styles.knopfText, styles.knopfTextHaupt]}>Fertig</Text>
      </Pressable>
    </View>
  );
}
