/**
 * Die Paletten, ein Kontext.
 *
 * Tagsüber helle Glaskacheln auf kühlem Verlauf, nachts dieselbe Form in
 * dunkel – eine App, die man morgens und abends im Bett öffnet, darf um
 * 23 Uhr keine Taschenlampe sein. Dazu die gewählten Bilder (Neonpink,
 * Mitternacht, Sand) und die Designs mit eigener Form (Graphit, Neon -
 * siehe `formFuer`).
 *
 * Die Farben kommen über `useColors()` in die Komponenten, damit ein
 * Wechsel sofort greift; feste Werte (Abstände, Rundungen) bleiben
 * ausserhalb, weil sie sich nicht ändern.
 */

import React, { createContext, useContext, useMemo, useState } from 'react';
import { useColorScheme } from 'react-native';
import { useTakt } from './hooks/useTakt';
import { stundeVon, tagesverlauf } from './lib/tagesverlauf';

export const lightColors = {
  gradient: ['#8B9AB0', '#6C7C94', '#556579'] as [string, string, ...string[]],

  surface: 'rgba(255, 255, 255, 0.78)',
  surfaceStrong: 'rgba(255, 255, 255, 0.94)',
  surfaceSoft: 'rgba(255, 255, 255, 0.26)',
  surfaceBorder: 'rgba(255, 255, 255, 0.6)',
  // Deckender Grund für Vollbild-Blätter (Editoren): anders als die Glas-
  // Flächen darf hier nichts durchscheinen, sonst kippt der Kontrast.
  panel: '#EDF0F5',

  // Die drei Tinten für Flächen (Karten, Felder, Chips).
  //
  // Gemessen auf einer Karte über dem Verlauf: `inkSoft` kam auf 3.8:1,
  // `inkFaint` auf 2.0:1 - Letzteres reicht für nichts, und in `inkFaint`
  // standen ganze Absätze. Jetzt trägt `inkSoft` 4.5:1 (die Schwelle für
  // Fliesstext) und `inkFaint` 3.6:1: leise, aber lesbar. Wer noch leiser
  // will, nimmt eine kleinere Schrift, keine blassere Farbe.
  ink: '#232833',
  inkSoft: '#5D6572',
  inkFaint: '#6D747F',

  onGradient: '#FFFFFF',
  onGradientSoft: 'rgba(255, 255, 255, 0.78)',

  on: '#34C759',
  onSoft: 'rgba(52, 199, 89, 0.16)',
  // Dasselbe Grün als *Schrift* (Punkt 609 der Werkbank) - das
  // Gegenstück zu `warnInk` weiter unten, aus demselben Grund: `on` ist
  // die Farbe des Zustandspunkts und des Ein-Symbols, und die tragen
  // ihre Form. Als Text trug das Grün nichts: «An» in 26 Punkt fett auf
  // der Schalterkachel kam im Hellen auf 1,7:1, «Scharf · Zuhause» und
  // die Erfolgszeilen unter Login und Einstellungen ebenso - unter jeder
  // Schwelle, auch der 3:1 für grosse Schrift. In den dunklen Bildern ist
  // `on` lesbar und `onInk` dieselbe Farbe. Der Test in
  // lib/kontrast.test.ts hält 4,5:1 fest.
  onInk: '#146A2E',
  off: 'rgba(35, 40, 51, 0.14)',
  // Der Akzent als *Fläche* - ein Hauch davon, nicht die Farbe selbst.
  //
  // Wie `onSoft` und `dangerSoft` daneben: Eine ganze Karte in
  // Akzentfarbe schreit, ein Hauch zeigt hin. Gebraucht dort, wo etwas
  // «gehört zusammen und ist deine Wahl» sagen soll, ohne zum Knopf zu
  // werden - im Ablauf-Editor trägt jedes gewählte Gerät seine
  // Einstellungen auf so einer Fläche. Sie ist so blass, dass darauf
  // weiter `ink` steht und nicht der Akzent: zwei Akzenttöne
  // übereinander wären weder lesbar noch gemeint.
  accent: '#2F6BF6',
  accentSoft: 'rgba(47, 107, 246, 0.10)',
  // Schrift auf einer *gefüllten* Fläche (Punkt 609 der Werkbank).
  //
  // Bisher stand dort fest `'#FFFFFF'`, quer durch die App - und Weiss
  // ist nur im Hellen und im Sand die richtige Antwort. Der dunkle
  // Akzent ist ein helles Blau, damit er auf dem dunklen Grund leuchtet;
  // weisse Schrift darauf kam auf 2,7:1. Ein Wort auf einem Knopf muss
  // aber genauso lesbar sein wie eines auf einer Karte, deshalb je
  // Palette die Gegenfarbe: Weiss auf dunklem Akzent, Dunkel auf hellem.
  //
  // `onAccent` gilt für den Akzent *und* für Rot: Beide sind in jeder
  // Palette gleich tief, und Weiss ist dort, wo es passt, die bessere
  // der zwei möglichen Antworten. `onSignal` gilt für Grün und Orange,
  // die überall hell sind - darauf steht Weiss nirgends (1,5 bis 2,7),
  // Tinte immer. Der Test in lib/kontrast.test.ts rechnet beides nach.
  onAccent: '#FFFFFF',
  onSignal: '#232833',
  warn: '#F5A524',
  // Dieselbe Warnung als *Schrift* (Punkt 442/444 der Werkbank).
  //
  // `warn` oben ist eine Signalfarbe an einem Symbol - es hat eine
  // eigene Form, und die trägt die Bedeutung. Als Text trug sie nichts:
  // Im hellen Bild kam Orange auf einer Karte auf 1,6:1, im Sand-Bild
  // auf 2,1 - unter jeder Lesbarkeitsschwelle, und in genau dieser Farbe
  // standen ganze Hinweiszeilen. In den dunklen Bildern ist `warn`
  // ohnehin lesbar; dort ist es dieselbe Farbe, und das soll so sein -
  // zwei Orangetöne nebeneinander wären ein Fehler, kein Feinschliff.
  //
  // Die Regel, die daraus folgt: Symbole nehmen `warn`, Text nimmt
  // `warnInk`. Der Test in lib/kontrast.test.ts hält beides fest.
  warnInk: '#8A5200',
  danger: '#E5484D',
  // Wie onSoft, nur zum Warnen: eine ganze Kachel in kräftigem Rot
  // schreit, ein Hauch davon zeigt hin. Für die aufgeschlossene Türe.
  dangerSoft: 'rgba(229, 72, 77, 0.16)',

  track: 'rgba(35, 40, 51, 0.10)',
  warmCool: ['#F5A524', '#FFFFFF', '#8CC5FF'] as [string, string, ...string[]],
};

export type Colors = typeof lightColors;

export const darkColors: Colors = {
  // Tiefes Blaugrau statt Schwarz: Der Verlauf bleibt erkennbar, und die
  // Glaskacheln haben etwas, wovor sie stehen können.
  gradient: ['#2B3341', '#212832', '#171C24'],

  surface: 'rgba(255, 255, 255, 0.10)',
  surfaceStrong: 'rgba(255, 255, 255, 0.18)',
  surfaceSoft: 'rgba(255, 255, 255, 0.07)',
  surfaceBorder: 'rgba(255, 255, 255, 0.14)',
  panel: '#20262F',

  ink: '#EDF1F7',
  inkSoft: '#A2ACBB',
  inkFaint: '#8D96A3',

  onGradient: '#FFFFFF',
  onGradientSoft: 'rgba(255, 255, 255, 0.68)',

  // Auf dunklem Grund brauchen die Signalfarben mehr Helligkeit, sonst
  // verschwinden sie.
  on: '#3DDC84',
  onSoft: 'rgba(61, 220, 132, 0.18)',
  // Siehe onInk im hellen Erscheinungsbild - dort steht, warum.
  onInk: '#3DDC84',
  off: 'rgba(255, 255, 255, 0.16)',
  accent: '#6E9BFF',
  accentSoft: 'rgba(110, 155, 255, 0.14)',
  // Der Akzent ist hier ein helles Blau - Weiss darauf kam auf 2,7:1.
  // Deshalb die Tinte des Panels (siehe onAccent im hellen Bild).
  onAccent: '#20262F',
  onSignal: '#20262F',
  warn: '#FFC061',
  // Siehe warnInk im hellen Erscheinungsbild - dort steht, warum.
  warnInk: '#FFC061',
  danger: '#FF7B7B',
  dangerSoft: 'rgba(255, 123, 123, 0.18)',

  track: 'rgba(255, 255, 255, 0.13)',
  warmCool: ['#E09A3E', '#F2EDE4', '#7FB2F0'],
};

/**
 * Schwarz und Neonpink.
 *
 * Zweimal hat dieses Erscheinungsbild danebengelegen, und beide Male aus
 * demselben Grund: **Die Fläche entscheidet, nicht der Knopf.** Sie füllt
 * den Bildschirm, er ist ein Punkt darauf.
 *
 * - Zuerst war der Grund Aubergine (Farbton 313–321 Grad). Das ist
 *   Violett, und das Erscheinungsbild las sich violett.
 * - Dann war er ein sattes Weinrot (Farbton 337 Grad, aber dunkel und
 *   bunt). Das ist Kastanie, und das Erscheinungsbild las sich braun.
 *
 * Jetzt ist der Grund schwarz. Nicht «sehr dunkles Rosa», sondern
 * schwarz, mit einem Hauch Pink ganz oben, damit der Verlauf noch eine
 * Richtung hat und die Glaskacheln etwas haben, wovor sie stehen. Das
 * Pink kommt nicht mehr aus der Fläche, sondern aus dem, was darauf
 * liegt: der Akzent leuchtet (Farbton 328 Grad, Sattheit 96 %), und die
 * Kacheln bekommen eine feine pinke Kante. Neon heisst genau das – eine
 * schmale, sehr helle Linie im Dunkeln, nicht eine grosse bunte Fläche.
 *
 * Zwei Farben bleiben bewusst aus der Familie heraus: «an» ist weiter
 * grün und «Gefahr» rot. Ein pinkes «an» neben einem pinken Knopf liesse
 * sich im Vorbeigehen nicht unterscheiden – und beim Warnen darf es keine
 * Verwechslung geben. Auf Schwarz dürfen beide heller sein als sonst.
 *
 * Die Zahlen dahinter hält `lib/kontrast.test.ts` fest: Auf Schwarz ist
 * jeder Wert deutlich besser als in den übrigen Paletten, und das soll so
 * bleiben, wenn hier jemand nachjustiert.
 */
export const pinkColors: Colors = {
  // Schwarz mit einem Hauch Pink im ersten Schritt – bei einer einzigen
  // durchgehend schwarzen Fläche verlöre der Verlauf seine Richtung, und
  // die Kacheln hätten keinen Grund, vor dem sie stehen.
  gradient: ['#1B0410', '#0C0207', '#000000'],

  // Die Glasflächen mit einem Hauch Warm: reines Weiss wirkt neben dem
  // Pink kalt und wie ein Fremdkörper. Etwas kräftiger als im dunklen
  // Erscheinungsbild – auf Schwarz verschwindet eine 10-Prozent-Kachel.
  surface: 'rgba(255, 235, 246, 0.11)',
  surfaceStrong: 'rgba(255, 235, 246, 0.19)',
  surfaceSoft: 'rgba(255, 235, 246, 0.07)',
  // Hier sitzt das Neon: eine schmale pinke Kante um jede Kachel. Sie ist
  // der eigentliche Träger des Erscheinungsbilds, nicht der Grund.
  surfaceBorder: 'rgba(255, 45, 149, 0.32)',
  panel: '#0A0307',

  ink: '#FFF0F7',
  inkSoft: '#C9A6BC',
  inkFaint: '#8E7080',

  onGradient: '#FFFFFF',
  onGradientSoft: 'rgba(255, 255, 255, 0.72)',

  on: '#3BEFA6',
  onSoft: 'rgba(59, 239, 166, 0.18)',
  // Siehe onInk im hellen Erscheinungsbild - dort steht, warum.
  onInk: '#3BEFA6',
  off: 'rgba(255, 235, 246, 0.16)',
  // Neonpink: Farbton 328 Grad, Sattheit 96 Prozent, volle Helligkeit.
  // Nicht 300 Grad – das wäre Magenta und damit wieder Violett.
  accent: '#FF0A8C',
  accentSoft: 'rgba(255, 10, 140, 0.13)',
  // Auf Neon steht Schwarz, nicht Weiss: 3,7:1 gegen 5,5:1 (siehe
  // onAccent im hellen Bild).
  onAccent: '#0A0307',
  onSignal: '#0A0307',
  warn: '#FFC061',
  // Siehe warnInk im hellen Erscheinungsbild - dort steht, warum.
  warnInk: '#FFC061',
  danger: '#FF5252',
  dangerSoft: 'rgba(255, 82, 82, 0.18)',

  track: 'rgba(255, 235, 246, 0.14)',
  warmCool: ['#E09A3E', '#F2EDE4', '#7FB2F0'],
};

/**
 * Mitternacht: Dunkel in Indigo.
 *
 * Für alle, denen das Blaugrau zu nüchtern ist und das Pink zu laut. Der
 * Grund liegt tief im Indigo (Farbton um 235 Grad), der Akzent ist ein
 * helles Perlblau aus derselben Familie – die Lehre aus dem
 * Pink-Erscheinungsbild: Die Fläche entscheidet, nicht der Knopf, und
 * Grund und Akzent müssen in dieselbe Familie gehören, sonst kippt der
 * Eindruck ins Unbestimmte.
 *
 * «An» bleibt grün, «Gefahr» bleibt rot – wie überall: Signale tragen
 * keine Mode.
 */
export const mitternachtColors: Colors = {
  gradient: ['#262848', '#1B1D38', '#121327'],

  // Die Glasflächen mit einem Hauch Indigo statt reinem Weiss – so
  // liegen sie im Grund, statt darauf zu schwimmen.
  surface: 'rgba(226, 229, 255, 0.10)',
  surfaceStrong: 'rgba(226, 229, 255, 0.18)',
  surfaceSoft: 'rgba(226, 229, 255, 0.07)',
  surfaceBorder: 'rgba(226, 229, 255, 0.15)',
  panel: '#1F2138',

  ink: '#EDEFFC',
  inkSoft: '#A8ACD2',
  inkFaint: '#8387AC',

  onGradient: '#FFFFFF',
  onGradientSoft: 'rgba(255, 255, 255, 0.70)',

  on: '#3DDC84',
  onSoft: 'rgba(61, 220, 132, 0.18)',
  // Siehe onInk im hellen Erscheinungsbild - dort steht, warum.
  onInk: '#3DDC84',
  off: 'rgba(226, 229, 255, 0.16)',
  accent: '#8F92FF',
  accentSoft: 'rgba(143, 146, 255, 0.14)',
  // Perlblau ist hell - Weiss darauf 2,7:1, die Panel-Tinte 5,8 (siehe
  // onAccent im hellen Bild).
  onAccent: '#1F2138',
  onSignal: '#1F2138',
  warn: '#FFC061',
  // Siehe warnInk im hellen Erscheinungsbild - dort steht, warum.
  warnInk: '#FFC061',
  danger: '#FF7B7B',
  dangerSoft: 'rgba(255, 123, 123, 0.18)',

  track: 'rgba(226, 229, 255, 0.13)',
  warmCool: ['#E09A3E', '#F2EDE4', '#7FB2F0'],
};

/**
 * Sand: Hell in Warm.
 *
 * Das helle Erscheinungsbild ist kühl – Blaugrau, Glas, Morgenlicht.
 * Sand ist dieselbe Form in warm: ein Grund wie Packpapier, Tinte statt
 * Anthrazit, und als Akzent Terracotta statt Blau. Gedacht für Räume
 * mit Holz und warmem Licht, wo das kühle Blau wie ein Fremdkörper
 * wirkt.
 *
 * Die Signale bleiben auch hier bei Grün und Rot; nur das Warn-Orange
 * ist eine Spur tiefer, damit es sich vom Terracotta des Akzents
 * unterscheidet und nicht im warmen Grund verschwimmt.
 */
export const sandColors: Colors = {
  gradient: ['#A98F6D', '#897254', '#69583F'],

  // Warmweiss statt Reinweiss: Auf Packpapier wirkt ein kaltes Weiss
  // wie aufgeklebt.
  surface: 'rgba(255, 251, 242, 0.80)',
  surfaceStrong: 'rgba(255, 252, 246, 0.95)',
  surfaceSoft: 'rgba(255, 251, 242, 0.28)',
  surfaceBorder: 'rgba(255, 255, 255, 0.6)',
  panel: '#F3ECDF',

  ink: '#33291C',
  inkSoft: '#6F6153',
  inkFaint: '#7D715F',

  onGradient: '#FFFFFF',
  onGradientSoft: 'rgba(255, 255, 255, 0.80)',

  on: '#34C759',
  onSoft: 'rgba(52, 199, 89, 0.16)',
  // Siehe onInk im hellen Erscheinungsbild - dort steht, warum.
  onInk: '#146A2E',
  off: 'rgba(51, 41, 28, 0.14)',
  accent: '#A94E26',
  accentSoft: 'rgba(169, 78, 38, 0.11)',
  // Terracotta ist tief genug für Weiss (5,5:1); auf Grün und Orange
  // steht wie im Hellen die Tinte (siehe onAccent im hellen Bild).
  onAccent: '#FFFFFF',
  onSignal: '#33291C',
  warn: '#DF8A00',
  // Siehe warnInk im hellen Erscheinungsbild - dort steht, warum.
  warnInk: '#6B3E00',
  // Eine Stufe tiefer als im kühlen Hell: Das Warmweiss der Flächen ist
  // etwas heller, und das Standard-Rot fiel dort unter die Lesbarkeit.
  danger: '#D63438',
  dangerSoft: 'rgba(214, 52, 56, 0.16)',

  track: 'rgba(51, 41, 28, 0.10)',
  warmCool: ['#F5A524', '#FFFFFF', '#8CC5FF'],
};

/**
 * Graphit - ein eigenes Design, nicht nur eine weitere Farbe (Punkt 763).
 *
 * Gewünscht: «ein komplett neues Design … modern, und nicht nur
 * verschiedene Farben». Die fünf Bilder davor sind dieselbe App in
 * anderem Licht: Glaskacheln mit grosser Rundung und weichem Schatten
 * über einem Verlauf. Graphit ändert die Form (siehe `formFuer`):
 *
 * - **Deckende Flächen statt Glas.** Der Grund ist fast schwarz und so
 *   gut wie ohne Verlauf; die Kacheln sind eine Stufe heller und ganz
 *   deckend. Nichts scheint durch, nichts wirft Schatten - Tiefe kommt
 *   aus der Helligkeitsstufe und einer feinen Kante.
 * - **Kantig.** Kacheln mit 14 statt 26 Punkt Rundung, Knöpfe und
 *   Pillen mit 10 - aus der Pille wird ein Rechteck mit weicher Ecke.
 * - **Ein lauter Akzent auf ruhigem Grau.** Limette, mit dunkler Schrift
 *   darauf. «An» bleibt grün und «Gefahr» rot, aus demselben Grund wie
 *   im Neonpink: Was warnt, darf nicht aussehen wie ein Knopf.
 *
 * Die Flächen sind deckende Farben und keine Weiss-Anteile: Ein
 * durchscheinendes Weiss über Schwarz ergäbe dasselbe Grau, aber jede
 * Stelle, an der zwei Flächen übereinanderliegen, würde heller - genau
 * der Glas-Effekt, den dieses Design nicht will.
 */
export const graphitColors: Colors = {
  gradient: ['#111214', '#0D0E10', '#0A0A0C'],

  surface: '#18191D',
  surfaceStrong: '#24262B',
  surfaceSoft: '#1E2024',
  surfaceBorder: '#2C2F36',
  panel: '#141518',

  ink: '#F4F5F7',
  inkSoft: '#A3A8B2',
  inkFaint: '#8E939D',

  onGradient: '#FFFFFF',
  onGradientSoft: 'rgba(255, 255, 255, 0.68)',

  on: '#5BE38A',
  onSoft: 'rgba(91, 227, 138, 0.16)',
  onInk: '#5BE38A',
  off: 'rgba(255, 255, 255, 0.14)',
  accent: '#C8F03C',
  accentSoft: 'rgba(200, 240, 60, 0.13)',
  // Limette ist hell - Weiss darauf wäre unlesbar.
  onAccent: '#15180A',
  onSignal: '#15180A',
  warn: '#FFB547',
  warnInk: '#FFB547',
  danger: '#FF6B6B',
  dangerSoft: 'rgba(255, 107, 107, 0.18)',

  track: 'rgba(255, 255, 255, 0.12)',
  warmCool: ['#E09A3E', '#F2EDE4', '#7FB2F0'],
};

/**
 * Neon - Nachtblau, ein Cyan und ein Schein um jede Kachel (Punkt 781).
 *
 * Gewünscht mit einem Verweis auf NeonPlan 3D: «Kannst du dies so
 * umsetzen als zusätzliches Design zum Auswählen?» Die Werte sind dort
 * an der laufenden Oberfläche gemessen, nicht geschätzt:
 *
 * - **Nachtblau, nie Schwarz.** Der Grund ist `#070B14`, die Flächen
 *   liegen eine Stufe darüber und sind deckend. Graphit ist grau und
 *   neutral; hier trägt jede Fläche einen Blauton, und erst dadurch
 *   wirkt das Cyan wie Licht und nicht wie Farbe auf Grau.
 * - **Ein einziger greller Akzent.** Cyan, flächig gefüllt und mit fast
 *   schwarzer Schrift darauf, für alles Gewählte.
 * - **Die Kante leuchtet.** Rahmen in der Akzentfamilie, und die Kachel
 *   wirft einen Schein in derselben Farbe (siehe `schein` in `Form`) -
 *   das ist, was eine Neonröhre von einer farbigen Linie unterscheidet.
 *   Neonpink hat nur die Linie.
 *
 * In der Vorlage heisst Bernstein «brennt» und Cyan «gewählt». «An»
 * bleibt hier trotzdem grün, wie in jedem anderen Bild: Bernstein ist
 * in dieser App die Farbe der Warnung, und ein Schalter, der aussieht
 * wie eine Warnung, wäre der teurere Fehler. Das Grün ist dafür das der
 * Vorlage - und eine brennende Lampe zeigt ohnehin ihr eigenes Licht
 * (`lichtschein`).
 */
export const neonColors: Colors = {
  gradient: ['#101C33', '#0A111F', '#070B14'],

  surface: '#0F1729',
  surfaceStrong: '#18243F',
  surfaceSoft: '#0D1424',
  // Cyan mit wenig Deckkraft statt des bläulichen Graus der Vorlage
  // (rgba(120,170,255,0.16)): Dort stehen wenige grosse Tafeln, hier
  // Dutzende Kacheln - und an ihnen soll man das Design erkennen.
  surfaceBorder: 'rgba(55, 224, 255, 0.30)',
  panel: '#0F1729',

  ink: '#E6EEFC',
  inkSoft: '#8A9BB8',
  inkFaint: '#7385A3',

  onGradient: '#F2F7FF',
  onGradientSoft: 'rgba(230, 238, 252, 0.68)',

  on: '#59FF8C',
  onSoft: 'rgba(89, 255, 140, 0.16)',
  onInk: '#59FF8C',
  off: 'rgba(120, 170, 255, 0.18)',
  accent: '#37E0FF',
  accentSoft: 'rgba(55, 224, 255, 0.14)',
  // Cyan ist hell - Weiss darauf wäre unlesbar.
  onAccent: '#041018',
  onSignal: '#041018',
  warn: '#FFB547',
  warnInk: '#FFB547',
  danger: '#FF6B8B',
  dangerSoft: 'rgba(255, 107, 139, 0.18)',

  track: 'rgba(120, 170, 255, 0.16)',
  warmCool: ['#E09A3E', '#F2EDE4', '#7FB2F0'],
};

/**
 * Die Rundungen - für alle Designs dieselben Namen, je Design eigene
 * Werte.
 *
 * Das Objekt ist mit Absicht veränderlich (Punkt 763): Hunderte Stellen
 * lesen `radius.card` beim Bauen ihrer Stile, und `ThemeProvider` trägt
 * vor dem Zeichnen ein, was das gewählte Design vorgibt. Weil mit dem
 * Design auch die Farben wechseln, bauen alle `makeStyles(colors)` ihre
 * Stile danach neu und lesen dabei die neuen Werte. Die Alternative -
 * die Rundung durch jeden der 140 `makeStyles` zu reichen - hätte für
 * dieselbe Wirkung jede Datei der App angefasst.
 */
export const radius = { card: 26, control: 18, pill: 999 };

/** Ein farbiger Schein um die Kachel - das Leuchten einer Neonröhre. */
export interface Schein {
  farbe: string;
  /** Deckkraft des Scheins, 0 bis 1. */
  staerke: number;
  /** Wie weit er reicht, in Punkt. */
  weite: number;
}

/** Was ein Design ausser Farben festlegt. */
export interface Form {
  rundung: { card: number; control: number; pill: number };
  /** Keine Schatten: Tiefe kommt aus Fläche und Kante. */
  flach: boolean;
  /** Statt des grauen Schlagschattens ein Schein in der Farbe des
   *  Designs (Punkt 781) - oder `null`, wenn es keinen hat. */
  schein: Schein | null;
}

const FORM_GLAS: Form = { rundung: { card: 26, control: 18, pill: 999 }, flach: false, schein: null };
const FORM_GRAPHIT: Form = {
  rundung: { card: 14, control: 10, pill: 10 },
  flach: true,
  schein: null,
};
// Die Rundungen der Vorlage: Tafeln 16 bis 18, Knöpfe 10 bis 13, und
// alles, was man wählt, als Pille. Der Schein ist leiser als dort an
// der einzelnen Tafel (0,25 auf 18 Punkt): Hier liegen viele Kacheln
// 14 Punkt nebeneinander, und ihre Scheine addieren sich im Spalt.
const FORM_NEON: Form = {
  rundung: { card: 18, control: 12, pill: 999 },
  flach: false,
  schein: { farbe: '#37E0FF', staerke: 0.22, weite: 12 },
};

/** Die Form zum Erscheinungsbild (rein, testbar). */
export function formFuer(mode: ThemeMode): Form {
  if (mode === 'graphit') return FORM_GRAPHIT;
  if (mode === 'neon') return FORM_NEON;
  return FORM_GLAS;
}
export const space = { gap: 14, page: 22 };
export const type = {
  greeting: 34,
  greetingSmall: 25,
  cardTitle: 16,
  cardSub: 13,
  value: 26,
  label: 14,
  // Die vier kleinen Stufen (Punkt 610 der Werkbank): Sie standen als
  // feste Zahlen in den Kacheln - `detail` 12, die Pille 13, der
  // Szenenname 20, der Raumname 21 - und blieben deshalb am Wandpanel
  // in Telefonschrift, während der Lichtname daneben wuchs.
  detail: 12,
  chip: 13,
  sceneName: 20,
  roomTitle: 21,
};

export type Typmass = typeof type;

/**
 * Um wie viel grösser das Wandpanel schreibt (Punkt 445 der Werkbank).
 *
 * Das Panel im Flur bekam bisher das Telefonlayout mit mehr Spalten:
 * dieselben Schriftgrössen, nur breiter verteilt. Ein Bildschirm, der
 * immer an ist und aus zwei Metern gelesen wird, braucht aber andere -
 * eine 13-Punkt-Zeile, die man in der Hand liest, ist an der Wand ein
 * grauer Strich.
 *
 * Ein Fünftel und nicht die Hälfte: Grösser heisst auch weniger auf dem
 * Bildschirm, und ein Panel, das drei Kacheln zeigt statt zwölf, ist
 * kein Panel mehr, sondern ein grosses Telefon. Gemessen an der Wand im
 * Flur: Bei 1,2 liest sich die Zustandszeile aus zwei Metern, ohne dass
 * eine Reihe verlorengeht.
 */
export const PANEL_MASS = 1.2;

/**
 * Die Schriftgrössen für diese Art Bildschirm (rein, testbar).
 *
 * Gerundet, weil halbe Punkte auf keinem Bildschirm etwas ändern und
 * zwei fast gleiche Grössen nebeneinander unruhig aussehen.
 */
export function typFuer(panel: boolean): Typmass {
  if (!panel) return type;
  return Object.fromEntries(
    Object.entries(type).map(([name, groesse]) => [
      name,
      Math.round(groesse * PANEL_MASS),
    ])
  ) as Typmass;
}

/**
 * Drei Stufen für Symbole (Punkt 526). Über die Dateien hinweg standen
 * 12, 13, 14, 15, 16, 18, 20, 22 und 24 - jede Stelle hatte sich ihre
 * Zahl ausgesucht, und zwei Zeichen nebeneinander waren selten gleich
 * gross. Klein neben Fliesstext und in Chips, mittel neben einer
 * Kartenzeile, gross als Kachel- und Leistenzeichen.
 */
export const icon = { klein: 16, mittel: 18, gross: 22 };

/**
 * Die kleinste Trefffläche (Punkt 613 der Werkbank).
 *
 * Apple verlangt 44 × 44 Punkte, WCAG 2.5.8 mindestens 24. Der
 * Ein/Aus-Knopf war 34 gross, der Stift 32, die Zeitraum-Chips im
 * Verlauf 19 - und `hitSlop` stand 143-mal im Code, jede Stelle nach
 * Gefühl. Der Ein/Aus-Knopf ist die meistgedrückte Fläche im Haus: Wer
 * daneben tippt, tippt auf die Kachel, und die öffnet je nach
 * Bildschirm den Verlauf.
 *
 * Wichtig für das Wandpanel: Im Browser wirkt `hitSlop` nicht -
 * react-native-web kennt es an Pressable schlicht nicht. Dort zählt
 * allein der Kasten, deshalb wächst der Ein/Aus-Knopf als Kasten
 * (Card.tsx, PowerButton) und nicht nur um einen unsichtbaren Rand.
 * Die Browser-Probe (scripts/probe.mjs) misst genau das.
 */
export const treffer = { mindest: 44 };

/**
 * Um wie viel eine Fläche je Seite wachsen muss, damit sie die kleinste
 * Trefffläche erreicht (rein, testbar) - als `hitSlop` oder als
 * negativer Rand um einen grösseren Kasten.
 */
export function trefferRand(groesse: number): number {
  return Math.max(0, Math.ceil((treffer.mindest - groesse) / 2));
}

/**
 * Die Kachelhöhen-Regel (Punkt 528): Jede Kachel ist mindestens so hoch,
 * und in einer Zeile des Rasters sind alle gleich hoch - die höchste
 * gibt vor (`alignItems: 'stretch'` am Raster). Vorher stand die 138
 * nur in der Karte, und eine Zeile mit einer Lichtkachel neben einem
 * Sensor wirkte wie eine Treppe.
 */
export const kachel = { mindesthoehe: 138 };

/**
 * Ab dieser Breite ist Platz für Seitenleiste und rechte Spalte.
 *
 * Die Zahlen stammen aus dieser Wohnung und nicht aus der Browser-Welt.
 * Was hier tatsächlich vorkommt, in Punkten:
 *
 * | Gerät | hoch | quer |
 * | --- | --- | --- |
 * | iPhone | 375–430 | 812–932 |
 * | iPad mini | **744** | 1133 |
 * | iPad 10.9" | 820 | 1180 |
 * | iPad Pro 11" | 834 | 1194 |
 * | iPad Pro 12.9" | 1024 | 1366 |
 * | iPad geteilt (Split View) | 320–507 | – |
 *
 * `rail` bei 700 und nicht bei 760: Dazwischen liegt genau der iPad mini
 * im Hochformat mit 744. Mit 760 sah er aus wie ein sehr grosses Telefon
 * – ohne Seitenleiste, obwohl der Platz dafür längst da ist. Unter 700
 * kommt nur noch die geteilte Ansicht, und dort ist die Telefon-
 * Darstellung richtig.
 *
 * `sidePanel` bleibt bei 1000: Ein iPad im Querformat misst je nach
 * Modell 1024 bis 1180. Bei 1100 fielen die kleineren durch das Raster
 * und zeigten Wetter und Player untereinander statt rechts. Im Hochformat
 * bekommt nur das 12,9-Zoll-iPad (1024) die rechte Spalte – bei ihm
 * bleiben daneben immer noch über 600 Punkte für die Kacheln.
 */
export const breakpoints = { rail: 700, sidePanel: 1000 };

export type ThemeMode =
  | 'system'
  | 'auto'
  | 'light'
  | 'dark'
  | 'pink'
  | 'mitternacht'
  | 'sand'
  | 'graphit'
  | 'neon';

// Standardstandort (Zell LU) – wie beim Hub. Nur für die Sonnenstand-Automatik.
const DEFAULT_LAT = 47.13844;
const DEFAULT_LON = 7.92059;

/** Sonnenauf-/-untergang als lokale Stunden (Näherung, rein/testbar).
 *  Reicht fürs Umschalten des Erscheinungsbilds – auf die Minute genau
 *  muss es nicht sein. Gibt bei Polartag/-nacht null zurück. */
export function sunHours(
  now: Date,
  lat = DEFAULT_LAT,
  lon = DEFAULT_LON
): { sunrise: number; sunset: number } | null {
  const rad = Math.PI / 180;
  const start = new Date(now.getFullYear(), 0, 0);
  const dayOfYear = Math.floor((now.getTime() - start.getTime()) / 86_400_000);
  const declination = -23.44 * rad * Math.cos((rad * 360 * (dayOfYear + 10)) / 365);
  const cosH = -Math.tan(lat * rad) * Math.tan(declination);
  if (cosH >= 1 || cosH <= -1) return null; // Polarnacht bzw. -tag
  const halfDay = Math.acos(cosH) / rad / 15; // Stunden zwischen Mittag und Untergang
  const tzOffset = -now.getTimezoneOffset() / 60; // lokale Abweichung zu UTC
  const solarNoon = 12 - lon / 15 + tzOffset;
  return { sunrise: solarNoon - halfDay, sunset: solarNoon + halfDay };
}

/** Ist es gerade dunkel? Nach echtem Sonnenstand, sonst 20–7 Uhr als Notnagel. */
function darkBySun(now: Date): boolean {
  const times = sunHours(now);
  if (!times) {
    const hour = now.getHours();
    return hour >= 20 || hour < 7;
  }
  const hour = now.getHours() + now.getMinutes() / 60;
  return hour < times.sunrise || hour >= times.sunset;
}

interface ThemeValue {
  colors: Colors;
  dark: boolean;
  mode: ThemeMode;
  /** Die Schriftgrössen dieses Bildschirms (Punkt 445 der Werkbank) -
   *  am Wandpanel grösser als in der Hand. */
  typ: Typmass;
  /** Zeichnet dieses Design ohne Schatten? (siehe `formFuer`) */
  flach: boolean;
  /** Der Schein um die Kacheln - oder `null` (siehe `Form`). */
  schein: Schein | null;
}

const ThemeContext = createContext<ThemeValue>({
  colors: lightColors,
  dark: false,
  mode: 'system',
  typ: type,
  flach: false,
  schein: null,
});

export function ThemeProvider({
  mode = 'system',
  panel = false,
  children,
}: {
  mode?: ThemeMode;
  /** Läuft die App als Wandpanel? Dann schreibt sie grösser - ein
   *  Bildschirm, der immer an ist und aus zwei Metern gelesen wird,
   *  braucht andere Schriftgrössen als eine Hand voll iPhone
   *  (Punkt 445 der Werkbank). */
  panel?: boolean;
  children: React.ReactNode;
}) {
  const scheme = useColorScheme();
  const [now, setNow] = useState(() => new Date());

  // Zwei Gründe, die Uhr zu beobachten - mit verschiedenen Takten.
  //
  // Im Zeitmodus entscheidet sie über hell und dunkel; das muss auf die
  // Minute stimmen, sonst steht die App nach dem Entsperren im falschen
  // Bild. Sonst wandert nur der Verlauf mit dem Tag (lib/tagesverlauf),
  // und der bewegt sich über Stunden - alle zehn Minuten genügt dafür
  // reichlich. Der Unterschied ist nicht kosmetisch: Jeder Tick erneuert
  // die Farben und damit den ganzen Baum.
  //
  // Der Takt schweigt im Hintergrund und holt beim Aufwachen sofort
  // nach.
  const wandernderVerlauf = mode === 'system' || mode === 'auto' || mode === 'light' || mode === 'dark';
  useTakt(
    () => setNow(new Date()),
    mode === 'auto' ? 60000 : wandernderVerlauf ? 600000 : null
  );

  const value = useMemo<ThemeValue>(() => {
    // Pink und Mitternacht sind dunkle Erscheinungsbilder, Sand ein
    // helles – alles, was sich nach `dark` richtet (Statusleiste,
    // Bilder, Kontraste), soll das auch wissen.
    const dark =
      mode === 'dark' ||
      mode === 'pink' ||
      mode === 'mitternacht' ||
      mode === 'graphit' ||
      mode === 'neon'
        ? true
        : mode === 'light' || mode === 'sand'
          ? false
          : mode === 'auto'
            ? darkBySun(now)
            : scheme === 'dark';
    const colors =
      mode === 'pink'
        ? pinkColors
        : mode === 'mitternacht'
          ? mitternachtColors
          : mode === 'sand'
            ? sandColors
            : mode === 'graphit'
              ? graphitColors
              : mode === 'neon'
                ? neonColors
                : dark
                  ? darkColors
                  : lightColors;
    // Der Verlauf folgt dem Tag: warm um Sonnenauf- und -untergang,
    // kühler tief in der Nacht. Nur für die beiden Grundpaletten - Pink,
    // Mitternacht und Sand sind bewusst gewählte Bilder, an denen die
    // Uhrzeit nichts zu suchen hat.
    const getoent = wandernderVerlauf
      ? { ...colors, gradient: tagesverlauf(colors.gradient, stundeVon(now), sunHours(now)) }
      : colors;
    // Die Form gilt, bevor ein Kind seine Stile baut - siehe `radius`.
    const form = formFuer(mode);
    Object.assign(radius, form.rundung);
    return {
      colors: getoent,
      dark,
      mode,
      typ: typFuer(panel),
      flach: form.flach,
      schein: form.schein,
    };
  }, [mode, scheme, now, wandernderVerlauf, panel]);

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useColors(): Colors {
  return useContext(ThemeContext).colors;
}

/** Die Schriftgrössen dieses Bildschirms (Punkt 445 der Werkbank).
 *
 *  Wer sie nicht abfragt, bekommt die feste Skala aus `type` - das ist
 *  der Normalfall und bleibt es: Umgestellt wird dort, wo aus zwei
 *  Metern gelesen wird, nicht in jedem Formularfeld. */
export function useTyp(): Typmass {
  return useContext(ThemeContext).typ;
}

export function useTheme(): ThemeValue {
  return useContext(ThemeContext);
}
