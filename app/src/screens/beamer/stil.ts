import { StyleSheet } from 'react-native';

import { Colors, Typmass, radius, space, treffer } from '../../theme';

/**
 * Die gemeinsamen Stile des Reiters «Beamer» (Punkt 749).
 *
 * Eine Datei für alle vier Ansichten (Steuerung, Ausrichten, Baukasten,
 * Einstellungen): Sie sehen gleich aus, weil sie dasselbe sind - Seiten
 * desselben Reiters.
 */
export const makeStyles = (colors: Colors, typ: Typmass) =>
  StyleSheet.create({
    stapel: { gap: space.gap },
    kopf: { flexDirection: 'row', alignItems: 'center', gap: 10 },
    titel: { color: colors.onGradient, fontSize: typ.roomTitle, fontWeight: '700', flex: 1 },
    zurueck: { flexDirection: 'row', alignItems: 'center', gap: 4, minHeight: treffer.mindest },
    zurueckText: { color: colors.onGradient, fontSize: typ.label, fontWeight: '600' },
    gruppe: {
      color: colors.onGradientSoft,
      fontSize: typ.detail,
      fontWeight: '700',
      textTransform: 'uppercase',
      letterSpacing: 0.6,
      marginTop: 4,
      marginLeft: 4,
    },
    karte: { minHeight: 0, gap: 10 },
    kartenTitel: { color: colors.ink, fontSize: typ.cardTitle, fontWeight: '700' },
    text: { color: colors.ink, fontSize: typ.label, fontWeight: '600' },
    leise: { color: colors.inkSoft, fontSize: typ.cardSub, lineHeight: 19 },
    klein: { color: colors.inkSoft, fontSize: typ.detail, lineHeight: 17 },
    fehler: { color: colors.danger, fontSize: typ.cardSub, fontWeight: '600' },
    zeile: { flexDirection: 'row', alignItems: 'center', gap: 10 },
    zwischen: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 10 },
    chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
    chipLeiste: { flexDirection: 'row', gap: 8, paddingRight: 8 },
    chip: {
      paddingVertical: 8,
      paddingHorizontal: 14,
      borderRadius: radius.pill,
      backgroundColor: colors.surfaceSoft,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
    },
    chipAn: { backgroundColor: colors.accent, borderColor: colors.accent },
    chipText: { color: colors.ink, fontSize: typ.chip, fontWeight: '600' },
    chipTextAn: { color: colors.onAccent },
    // Auf dem Verlauf (nicht auf einer Karte) braucht der Chip helle Schrift.
    chipFrei: { backgroundColor: colors.surface, borderColor: colors.surfaceBorder },
    knopf: {
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'center',
      gap: 8,
      minHeight: treffer.mindest,
      paddingVertical: 12,
      paddingHorizontal: 16,
      borderRadius: radius.control,
      backgroundColor: colors.surfaceSoft,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
    },
    knopfHaupt: { backgroundColor: colors.accent, borderColor: colors.accent, paddingVertical: 16 },
    knopfGefahr: { backgroundColor: colors.dangerSoft, borderColor: colors.danger },
    knopfText: { color: colors.ink, fontSize: typ.label, fontWeight: '700' },
    knopfTextHaupt: { color: colors.onAccent, fontSize: typ.cardTitle },
    knopfTextGefahr: { color: colors.danger },
    feld: {
      minHeight: treffer.mindest,
      paddingVertical: 10,
      paddingHorizontal: 12,
      borderRadius: 12,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
      backgroundColor: colors.surfaceSoft,
      color: colors.ink,
      fontSize: typ.label,
    },
    feldHoch: { minHeight: 96, textAlignVertical: 'top', fontFamily: 'monospace', fontSize: typ.detail },
    // Die Szenenkarten: zwei nebeneinander auf dem Telefon, mehr auf dem Tablet.
    raster: { flexDirection: 'row', flexWrap: 'wrap', gap: 10 },
    szene: {
      flexGrow: 1,
      flexBasis: 150,
      maxWidth: 260,
      minHeight: 128,
      borderRadius: radius.control,
      overflow: 'hidden',
      borderWidth: 2,
      borderColor: 'transparent',
    },
    szeneGewaehlt: { borderColor: colors.onGradient },
    szeneInnen: { flex: 1, padding: 12, justifyContent: 'space-between', gap: 8 },
    szeneName: { color: '#FFFFFF', fontSize: typ.label, fontWeight: '700' },
    szeneKurz: { color: 'rgba(255,255,255,0.82)', fontSize: typ.detail, lineHeight: 16 },
    marke: {
      alignSelf: 'flex-start',
      flexDirection: 'row',
      alignItems: 'center',
      gap: 5,
      paddingVertical: 3,
      paddingHorizontal: 8,
      borderRadius: radius.pill,
      backgroundColor: 'rgba(0,0,0,0.45)',
    },
    markeText: { color: '#FFFFFF', fontSize: typ.detail, fontWeight: '700' },
    punkt: { width: 8, height: 8, borderRadius: 4 },
    reglerKopf: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
    reglerWert: { color: colors.inkSoft, fontSize: typ.detail, fontVariant: ['tabular-nums'] },
    trenner: { height: StyleSheet.hairlineWidth, backgroundColor: colors.surfaceBorder, marginVertical: 2 },
  });

export type Stile = ReturnType<typeof makeStyles>;
