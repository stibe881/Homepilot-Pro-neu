import { Ionicons } from '@expo/vector-icons';
import { SzenenSymbol } from './SzenenSymbol';
import { LinearGradient } from 'expo-linear-gradient';
import React, { useMemo, useState } from 'react';
import { Image, Pressable, StyleSheet, Text, View } from 'react-native';

import { Entity, Scene } from '../api/types';
import { raumDunkel, raumSymbol, raumZeile } from '../lib/raum';
import { bewegungImRaum, bewegungsSignal } from '../lib/bewegung';
import { Raumaktion, kachelKlima, kachelKnoepfe, raumFarben, raumStand } from '../lib/raumkarte';
import { useJetzt } from '../hooks/useRestzeit';
import { Colors, Typmass, radius, useColors, useTyp } from '../theme';
import { Card } from './Card';

/**
 * Raumkachel mit Kopfbild – Vorschlag 5 aus dem Musterbogen.
 *
 * Oben ein Foto des Zimmers mit Name und Zustand darauf, darunter
 * höchstens drei Knöpfe: Licht, Storen, Musik. Man erkennt den Raum am
 * Bild, bevor man den Namen liest.
 *
 * **Seit Punkt 762** steht der Zustand auf dem Bild unter dem Namen
 * statt als graue Zeile darunter, das Bild ist höher und trägt einen
 * Verlauf nur dort, wo Schrift steht (vorher lag ein grauer Schleier
 * über dem ganzen Foto), und die Knöpfe sind flache Pillen mit Symbol
 * und Wort nebeneinander statt hoher Kästen.
 *
 * **Warum das die alte Liste ablöst.** Die zeigte jedes Gerät in einer
 * eigenen Zeile: Neun Geräte ergaben eine Kachel, die höher war als ihre
 * Nachbarn, und alle Zeilen wogen gleich viel – das brennende Deckenlicht
 * sah aus wie der Fernseher, der seit gestern still ist. Jetzt sind alle
 * Kacheln gleich hoch, und was man im Vorbeigehen tut, steht als Knopf da.
 * Alles Einzelne ist einen Tipp entfernt, in der vollen Raumansicht.
 *
 * **Ohne Foto ist die Kachel nicht kaputt.** Der Kopf bekommt dann eine
 * Farbe aus dem Namen des Zimmers und sein Symbol – dasselbe Zimmer immer
 * dieselbe Farbe. Ein graues Feld mit «kein Bild» wäre der Fehler, den
 * dieser Vorschlag gerade vermeiden will.
 *
 * **Was dabei verloren geht,** und das mit offenen Augen: Aus der
 * Übersicht lässt sich kein einzelnes Gerät mehr schalten – nur noch
 * «Licht», «Storen», «Musik» für den ganzen Raum. Wer die eine Lampe
 * meint, öffnet den Raum. Genau dieser Tausch war der Vorschlag.
 */
export function RoomCard({
  name,
  items,
  width,
  imageUri,
  onOpen,
  onLongPress,
  onAction,
  knoepfeAuswahl,
  scenes = [],
  onScene,
  klimaGeraete,
}: {
  name: string;
  items: Entity[];
  width: number;
  /** Adresse des Fotos samt Token und Zeitstempel – fehlt es, trägt der
   *  Kopf die Farbe des Zimmers. */
  imageUri?: string | null;
  onOpen: () => void;
  /** Langer Druck: Bild wählen oder entfernen. Fehlt der Griff, darf
   *  dieser Mensch es nicht (Gäste) – dann passiert beim Halten nichts. */
  onLongPress?: () => void;
  onAction: (aktion: Raumaktion) => void;
  /** Welche Knöpfe die Kachel zeigt («licht», «storen», «musik») -
   *  undefined heisst alle, die leere Liste heisst bewusst keine.
   *  Gewählt im Blatt hinter dem langen Druck, gilt für alle im Haus. */
  knoepfeAuswahl?: string[];
  /** Die Szenen dieses Raums – höchstens zwei, vorausgewählt. */
  scenes?: Scene[];
  onScene?: (sceneId: string) => void;
  /** Woraus Temperatur und Feuchte kommen. Getrennt von `items`, weil
   *  dort nur steht, was die Startseite zeigt: Ein ausgeblendeter Fühler
   *  ist deswegen nicht aus dem Zimmer (lib/raumkarte.ts,
   *  `klimaGeraeteImRaum`). Fehlt der Griff, gilt `items`. */
  klimaGeraete?: Entity[];
}) {
  const colors = useColors();
  // Am Wandpanel grösser (Punkt 610): Raumname und Zustandszeile standen
  // fest in 21 und 13 Punkt, während die Gerätekacheln daneben wuchsen.
  const typ = useTyp();
  const styles = useMemo(() => makeStyles(colors, typ), [colors, typ]);
  // Ein Bild, das sich nicht laden lässt (Hub gerade weg, Datei kaputt),
  // darf keinen schwarzen Balken hinterlassen: Dann gilt die Farbe.
  const [bildKaputt, setBildKaputt] = useState(false);
  // Sammel- und Geräteknöpfe zusammen: Wer im Blatt hinter dem langen
  // Druck ein einzelnes Gerät gewählt hat, sieht es hier als Knopf.
  const aktionen = useMemo(
    () => kachelKnoepfe(items, knoepfeAuswahl),
    [items, knoepfeAuswahl]
  );
  // Die Restzeit tickt nur, wenn im Raum wirklich eine läuft.
  const jetzt = useJetzt(items.some((entity) => typeof entity.state.off_at === 'number'));
  const stand = useMemo(
    () => raumStand(items, raumZeile(items), jetzt),
    [items, jetzt]
  );
  const [oben, unten] = useMemo(() => raumFarben(name), [name]);
  const zeigtBild = !!imageUri && !bildKaputt;
  // Alles Licht aus: Der Kopf wird dunkel, wie das Zimmer selbst. So
  // liest sich die Übersicht wie ein Blick durch die Wohnung - hell ist,
  // wo Licht brennt. Räume ohne Lampen bleiben, wie sie sind
  // (lib/raum.ts: raumDunkel).
  const dunkel = useMemo(() => raumDunkel(items), [items]);
  // Bewegt sich etwas im Zimmer, steht ein Männchen hinter «alles
  // ruhig» - die Auskunft, für die der Melder früher eine eigene Kachel
  // im Raum hatte (lib/bewegung.ts). Auf der Übersicht ist sie am
  // meisten wert: Man sieht von aussen hin, ohne das Zimmer zu öffnen.
  const bewegung = useMemo(() => bewegungImRaum(items), [items]);
  // Temperatur und Feuchte des Zimmers - nur, wenn ihm wirklich ein
  // Fühler zugewiesen ist. Welcher gilt, rechnet lib/raumkarte.ts mit
  // derselben Regel wie der Raumkopf.
  const klima = useMemo(
    () => kachelKlima(klimaGeraete ?? items),
    [klimaGeraete, items]
  );

  return (
    <Card style={{ ...styles.karte, width }} onPress={onOpen} onLongPress={onLongPress}>
      <View style={[styles.kopf, { backgroundColor: unten }]}>
        {zeigtBild ? (
          <Image
            source={{ uri: imageUri! }}
            style={StyleSheet.absoluteFill}
            resizeMode="cover"
            onError={() => setBildKaputt(true)}
          />
        ) : (
          // Kein Foto: die Farbe des Zimmers und sein Symbol, gross und
          // halbdurchsichtig. Das sieht nach Absicht aus statt nach Lücke.
          <View style={[StyleSheet.absoluteFill, { backgroundColor: oben }]}>
            <Ionicons
              name={raumSymbol(name)}
              size={78}
              color="rgba(255, 255, 255, 0.22)"
              style={styles.wasserzeichen}
            />
          </View>
        )}
        {dunkel ? (
          // Über Bild und Farbe, unter Name und Szenen: Das Foto bleibt
          // erkennbar, wirkt aber wie bei gelöschtem Licht.
          <View style={styles.nacht} pointerEvents="none" />
        ) : null}
        {/* Der Verlauf trägt den Namen: Auf einem hellen Foto (Fenster,
            weisse Wand) verschwände weisse Schrift sonst. */}
        <LinearGradient
          colors={['rgba(8, 11, 18, 0)', 'rgba(8, 11, 18, 0.78)']}
          style={styles.verlauf}
          pointerEvents="none"
        />
        <Text style={styles.name} numberOfLines={1}>
          {name}
        </Text>
        <View style={styles.standZeile}>
          <Text style={[styles.stand, { flexShrink: 1 }]} numberOfLines={1}>
            {/* Ein Zimmer, über das es sonst nichts zu sagen gibt, in
                dem sich aber etwas rührt: Das Männchen allein stand
                dann ohne Wort unter dem Namen. */}
            {stand || (bewegung ? 'Bewegung' : '')}
          </Text>
          {bewegung ? (
            <View
              accessibilityRole="image"
              accessibilityLabel={`Bewegung in ${name}`}
              style={styles.bewegung}
            >
              <Ionicons name="walk" size={13} color={bewegungsSignal(colors).farbe} />
            </View>
          ) : null}
        </View>
        {/* Die obere Zeile des Bildes: links die Szenen, rechts das Klima.
            Beide standen sonst in derselben Ecke - und die Ecke gehört
            dem Klima, weil es *immer* dort steht, wenn es da ist. Die
            Szenen weichen nach links aus, statt sich zu überlagern. */}
        {(onScene && scenes.length > 0) || klima ? (
          <View style={styles.kopfZeile} pointerEvents="box-none">
            <View style={styles.szenen}>
              {onScene && scenes.length > 0
                ? scenes.map((scene) => szenenChip(scene))
                : null}
            </View>
            {klima ? (
              <View
                accessibilityRole="text"
                accessibilityLabel={`${name}: ${klima.label}`}
                style={styles.klima}
              >
                {klima.temp ? (
                  <>
                    <Ionicons name="thermometer-outline" size={12} color="#FFFFFF" />
                    <Text style={styles.klimaWert}>{klima.temp}</Text>
                  </>
                ) : null}
                {klima.temp && klima.feuchte ? <View style={styles.klimaStrich} /> : null}
                {klima.feuchte ? (
                  <>
                    <Ionicons name="water-outline" size={12} color="#FFFFFF" />
                    <Text style={styles.klimaWert}>{klima.feuchte}</Text>
                  </>
                ) : null}
              </View>
            ) : null}
          </View>
        ) : null}
      </View>

      <View style={styles.unten}>
        {aktionen.length > 0 ? (
          <View style={styles.knoepfe}>
            {aktionen.map((aktion) => (
              <Pressable
                key={aktion.id ?? aktion.art}
                onPress={() => onAction(aktion)}
                accessibilityRole="button"
                accessibilityLabel={`${aktion.label} in ${name}`}
                style={({ pressed }) => [
                  styles.knopf,
                  aktion.an && styles.knopfAn,
                  pressed && { opacity: 0.7 },
                ]}
              >
                <Ionicons
                  name={aktion.icon as keyof typeof Ionicons.glyphMap}
                  size={17}
                  color={aktion.an ? colors.onAccent : colors.inkSoft}
                />
                {/* Gerätenamen können lang sein («Sternenhimmel») - eine
                    Zeile, notfalls gekürzt, statt eines wachsenden Knopfs. */}
                <Text
                  style={[styles.knopfText, aktion.an && { color: colors.onAccent }]}
                  numberOfLines={1}
                >
                  {aktion.label}
                </Text>
              </Pressable>
            ))}
          </View>
        ) : (
          // Ein Zimmer, in dem es nichts zu schalten gibt (nur Fühler,
          // nur eine Kamera): kein leeres Knopfband, sondern ein Satz.
          <Text style={styles.leer}>Nichts zu schalten – antippen zeigt alles.</Text>
        )}
      </View>
    </Card>
  );

  /** Ein Szenenknopf oben auf dem Bild. Nach dem return, damit oben
   *  zuerst steht, was die Kachel zeigt. */
  function szenenChip(scene: { id: string; name: string; icon?: string; active?: boolean }) {
    const aktiv = !!scene.active;
    return (
      <Pressable
        key={scene.id}
        onPress={() => onScene?.(scene.id)}
        hitSlop={6}
        accessibilityRole="switch"
        accessibilityState={{ checked: aktiv }}
        accessibilityLabel={
          aktiv ? `Szene ${scene.name} in ${name} zurücknehmen` : `Szene ${scene.name} in ${name}`
        }
        style={({ pressed }) => [styles.szene, aktiv && styles.szeneAn, pressed && { opacity: 0.6 }]}
      >
        <SzenenSymbol
          icon={scene.icon}
          ersatz="sparkles"
          size={12}
          color="#FFFFFF"
        />
        <Text style={styles.szeneText} numberOfLines={1}>
          {scene.name}
        </Text>
      </Pressable>
    );
  }
}

const makeStyles = (colors: Colors, typ: Typmass) =>
  StyleSheet.create({
    // Kein Innenrand und nichts, was übersteht: Das Bild geht bis an die
    // Kante der Karte.
    karte: { minHeight: 0, padding: 0, overflow: 'hidden', gap: 0 },
    kopf: {
      height: 150,
      // Nicht mitwachsen und nicht schrumpfen: In einer Reihe ist eine
      // Kachel so hoch wie die höchste, und der Kopf soll überall gleich
      // tief sitzen - sonst stehen die Raumnamen auf verschiedener Höhe.
      flexGrow: 0,
      flexShrink: 0,
      justifyContent: 'flex-end',
      paddingHorizontal: 16,
      paddingBottom: 12,
    },
    wasserzeichen: { position: 'absolute', right: 10, bottom: -12 },
    // Nur die untere Hälfte, und nach oben auslaufend: Das Foto bleibt
    // oben, wie es ist, und wird nur dort dunkel, wo Schrift darauf
    // steht. Der flache Schleier vorher machte jedes Bild grau.
    verlauf: { position: 'absolute', left: 0, right: 0, bottom: 0, height: 104 },
    // Zusammen mit dem Verlauf darüber wird das Bild deutlich dunkler,
    // bleibt aber lesbar - ein schwarzes Feld wäre keine Auskunft mehr,
    // sondern ein Loch in der Seite.
    nacht: {
      ...StyleSheet.absoluteFillObject,
      backgroundColor: 'rgba(6, 9, 15, 0.5)',
    },
    name: {
      color: '#FFFFFF',
      fontSize: typ.roomTitle,
      fontWeight: '700',
      letterSpacing: -0.3,
      textShadowColor: 'rgba(0, 0, 0, 0.45)',
      textShadowRadius: 12,
    },
    /** Die obere Zeile über dem Bild: Szenen links, Klima rechts.
     *
     *  Beide sassen in derselben Ecke oben rechts. Ohne Szenen fiel das
     *  nicht auf; mit zweien lag die Temperatur unter einem Szenennamen.
     *  `box-none` lässt Tipps durch die Zeile hindurch auf die Kachel -
     *  sonst wäre der halbe Bildkopf tot. */
    kopfZeile: {
      position: 'absolute',
      top: 12,
      left: 14,
      right: 14,
      flexDirection: 'row',
      alignItems: 'flex-start',
      gap: 8,
    },
    szenen: {
      flexDirection: 'row',
      flexShrink: 1,
      flexWrap: 'wrap',
      gap: 6,
    },
    /** Temperatur und Feuchte in der Ecke - eine Pille, keine zwei.
     *
     *  Zwei Pillen nebeneinander läsen sich als zwei Dinge, die man
     *  antippen kann (daneben stehen die Szenen, und die kann man). Das
     *  hier ist eine Auskunft: ein Feld, zwei Zahlen, ein Strich
     *  dazwischen. Nicht schrumpfend, damit die Zahl nicht auf «21…»
     *  abgeschnitten wird - die Szenen weichen zuerst. */
    klima: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 4,
      flexShrink: 0,
      marginLeft: 'auto',
      paddingHorizontal: 9,
      paddingVertical: 5,
      borderRadius: radius.pill,
      backgroundColor: 'rgba(12, 16, 24, 0.38)',
    },
    /** Der Strich zwischen Grad und Prozent. Ein Punkt wäre zu wenig,
     *  ein Abstand allein liesse «21,5° 48 %» als eine Zahl lesen. */
    klimaStrich: {
      width: 1,
      height: 11,
      marginHorizontal: 2,
      backgroundColor: 'rgba(255, 255, 255, 0.35)',
    },
    klimaWert: {
      color: '#FFFFFF',
      fontSize: typ.detail,
      fontWeight: '600',
      textShadowColor: 'rgba(0, 0, 0, 0.45)',
      textShadowRadius: 8,
    },
    szene: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 5,
      maxWidth: 120,
      paddingHorizontal: 9,
      paddingVertical: 5,
      borderRadius: radius.pill,
      backgroundColor: 'rgba(255, 255, 255, 0.24)',
    },
    szeneAn: { backgroundColor: colors.accent },
    szeneText: { color: '#FFFFFF', fontSize: typ.detail, fontWeight: '600', flexShrink: 1 },
    // Nimmt den Rest der Kachel ein. Ohne das sammelte sich die
    // überzählige Höhe zwischen Kopf und Knöpfen: In einer Reihe mit
    // einer höheren Kachel klaffte dort ein Loch.
    unten: { flex: 1, padding: 12, gap: 10 },
    // Weiss auf dem Verlauf, wie der Name darüber - mit Schatten, falls
    // ein helles Foto durch den Verlauf scheint.
    stand: {
      color: 'rgba(255, 255, 255, 0.86)',
      fontSize: typ.cardSub,
      fontWeight: '500',
      textShadowColor: 'rgba(0, 0, 0, 0.5)',
      textShadowRadius: 8,
    },
    standZeile: { flexDirection: 'row', alignItems: 'center', gap: 6, marginTop: 2, minHeight: 20 },
    /** Das Männchen in der Farbe, die auf dieser Kachel «hier ist
     *  etwas» heisst - dieselbe wie ein eingeschalteter Knopf. Ein
     *  grauer Strich neben grauem Text läse sich als Verzierung. */
    bewegung: {
      width: 20,
      height: 20,
      borderRadius: radius.pill,
      alignItems: 'center',
      justifyContent: 'center',
      // Derselbe grüne Hauch wie ein eingeschalteter Zustand: Er heisst
      // auf jeder Kachel «hier ist gerade etwas». Seit Punkt 612 gilt
      // diese Regel überall, wo das Männchen steht (lib/bewegung.ts).
      // Auf dem Foto statt auf der Kachelfläche (Punkt 762): Der grüne
      // Hauch allein ginge über einem hellen Bild unter - darunter
      // liegt deshalb ein dunkler Grund.
      backgroundColor: 'rgba(8, 11, 18, 0.55)',
      borderWidth: 1,
      borderColor: bewegungsSignal(colors).farbe,
    },
    // Ans untere Ende: So stehen die Knöpfe zweier Kacheln nebeneinander
    // auf derselben Linie, auch wenn die eine mehr zu sagen hat.
    knoepfe: { flexDirection: 'row', gap: 8, marginTop: 'auto' },
    // Symbol und Wort nebeneinander in einer Pille (Punkt 762): Die
    // hohen Kästen mit dem Wort unter dem Symbol waren auf breiten
    // Kacheln fast leer und lasen sich wie Eingabefelder.
    knopf: {
      flex: 1,
      flexDirection: 'row',
      alignItems: 'center',
      gap: 7,
      paddingVertical: 10,
      paddingHorizontal: 10,
      borderRadius: radius.pill,
      backgroundColor: colors.surfaceSoft,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
      // Damit die Knöpfe einer Reihe gleich hoch bleiben, auch wenn einer
      // fehlt: Höhe aus Inhalt, aber mindestens Daumenmass.
      minHeight: 44,
      justifyContent: 'center',
    },
    knopfAn: { backgroundColor: colors.accent, borderColor: colors.accent },
    knopfText: { fontSize: typ.cardSub, fontWeight: '600', color: colors.inkSoft, flexShrink: 1 },
    leer: { color: colors.inkFaint, fontSize: typ.detail },
  });
