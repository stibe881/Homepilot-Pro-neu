/**
 * Die geteilten Styles aller Kachel-Komponenten.
 *
 * Herausgelöst aus EntityCard.tsx (Punkt 59 der Werkbank).
 */
import { StyleSheet } from 'react-native';

import { Colors, Typmass, radius, type } from '../../theme';
import { ZIFFERN, schrift } from '../../lib/schriftart';


/**
 * Die Stile der Gerätekachel.
 *
 * ``typ`` ist die Schriftgrösse dieses Bildschirms (Punkt 445 der
 * Werkbank) - am Wandpanel grösser als in der Hand. Voreingestellt auf
 * die gewohnte Grösse, damit die zweihundert Aufrufe von `makeStyles`
 * quer durch die App unverändert weiterlaufen: Wer die grössere Schrift
 * will, reicht sie durch, der Rest merkt nichts.
 */
export const makeStyles = (colors: Colors, typ: Typmass = type) =>
  StyleSheet.create({
  body: { gap: 8 },
  stack: { gap: 8 },
  nowPlayingRow: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  coverArt: {
    width: 48,
    height: 48,
    borderRadius: radius.control,
    backgroundColor: colors.surfaceSoft,
  },
  // Der Fortschritt: schmal, wenn er nur anzeigt, und griffig, wenn man
  // ihn anfassen darf - ein Balken, der aussieht wie ein Regler, aber
  // keiner ist, ist ein Versprechen, das die Kachel nicht hält.
  fortschrittBox: { gap: 2 },
  fortschrittZeile: { flexDirection: 'row', justifyContent: 'space-between' },
  fortschrittZeit: { color: colors.inkFaint, fontSize: 11, fontVariant: ['tabular-nums'] },
  // Die Gruppen-Marke: Eine Kachel, die in Wahrheit vier Boxen ist,
  // sagt das - sonst wundert man sich, warum es überall spielt.
  gruppenChip: {
    alignSelf: 'flex-start',
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    paddingVertical: 3,
    paddingHorizontal: 8,
    borderRadius: radius.pill,
    backgroundColor: colors.surfaceSoft,
  },
  gruppenChipText: { color: colors.inkSoft, fontSize: 11, fontWeight: '600' },
  boxZeile: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: 8 },
  boxName: { color: colors.ink, fontSize: 14, width: 110 },
  naechsterRow: { flexDirection: 'row', alignItems: 'center', gap: 5 },
  naechsterText: { color: colors.inkFaint, fontSize: 11, flex: 1 },
  schlummerChip: {
    paddingVertical: 3,
    paddingHorizontal: 8,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: colors.surfaceBorder,
  },
  schlummerChipText: { color: colors.inkSoft, fontSize: 11, fontWeight: '700' },
  schlummerAktiv: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  schlummerAktivText: { color: colors.accent, fontSize: 11, fontWeight: '600' },
  coverGrund: {
    ...StyleSheet.absoluteFillObject,
    // Blass genug, dass jeder Text darüber lesbar bleibt - das ist die
    // Grenze, an der ein Bild Schmuck bleibt statt Störung zu werden.
    opacity: 0.16,
    borderRadius: radius.card,
  },
  editBox: { gap: 8 },
  editChips: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 6 },
  editButtons: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    justifyContent: 'flex-end',
    gap: 6,
  },
  roomChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: radius.pill,
    // Kräftige Fläche statt der fast durchsichtigen: auf hellen wie dunklen
    // Kacheln muss der Chip lesbar bleiben.
    backgroundColor: colors.surfaceStrong,
    borderWidth: 1,
    borderColor: colors.surfaceBorder,
    flexShrink: 1,
    maxWidth: '100%',
  },
  roomChipText: { fontSize: 12, color: colors.ink, fontWeight: '600', flexShrink: 1 },
  roomBackdrop: {
    flex: 1,
    backgroundColor: 'rgba(0,0,0,0.45)',
    alignItems: 'center',
    justifyContent: 'center',
    padding: 24,
  },
  roomSheet: {
    width: 320,
    maxWidth: '100%',
    maxHeight: '80%',
    borderRadius: 24,
    padding: 18,
    gap: 6,
    backgroundColor: colors.panel,
    borderWidth: 1,
    borderColor: colors.surfaceBorder,
  },
  roomSheetTitle: { fontSize: 17, fontWeight: '700', color: colors.ink, marginBottom: 6 },
  /** Das Anpassen-Blatt: Kopf mit Name und Schliessen, darunter eine
   *  Zeile je Einstellung – über die ganze Breite, denn dafür ist es da. */
  /** Die Anpassen-Zeile auf der Kachel: was eingestellt ist, und ein
   *  Symbol, das sagt, dass sich das ändern lässt. */
  editZeile: {
    flexDirection: 'row',
    alignItems: 'center',
    // Eng gerechnet: Auf einer halbbreiten Telefonkachel bleiben nach
    // Kachelrand, Griff und Pfeil rund siebzig Punkte für den Text.
    // «Kein Raum» braucht sechzig - mit den ursprünglichen acht Punkten
    // Abstand und einem 17er Symbol brach es auf zwei Zeilen um.
    gap: 4,
    paddingVertical: 8,
    paddingRight: 8,
    // Links Platz für den Griff: Der sitzt absolut acht Punkte vom
    // Kachelrand und ist 32 breit, liegt also über allem, was oben links
    // beginnt. Vorher war das der Raum-Chip - das Symbol lag mitten im
    // Wort «Kein Raum». Statt die Zeile nach unten zu schieben, fängt
    // ihr Text rechts vom Griff an; der sitzt dann sauber in ihr drin.
    paddingLeft: 36,
    borderRadius: radius.control,
    backgroundColor: colors.surfaceSoft,
    borderWidth: 1,
    borderColor: colors.surfaceBorder,
  },
  /** Die Überschrift der Anpassen-Zeile: klein und gedeckt. Sie sagt,
   *  was der Tipp tut - der Stand darunter, was eingestellt ist. */
  editTitel: {
    fontSize: 11,
    color: colors.inkFaint,
    fontWeight: '700',
    letterSpacing: 0.3,
  },
  editStand: { fontSize: 12, color: colors.inkSoft, fontWeight: '600' },
  blattKopf: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    marginBottom: 8,
  },
  blattZeile: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    paddingVertical: 13,
    paddingHorizontal: 4,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: colors.surfaceBorder,
  },
  blattLabel: { fontSize: 15, color: colors.ink, fontWeight: '600', flexShrink: 1 },
  blattWert: {
    fontSize: 14,
    color: colors.inkSoft,
    flex: 1,
    textAlign: 'right',
  },
  // Unter dem Namen: seit wann und wodurch. Klein und ruhig - es ist
  // eine Auskunft, kein Knopf.
  menueUrsache: { fontSize: 13, color: colors.inkSoft, marginTop: -4, marginBottom: 4 },
  // Die Kette darunter, eine Spur leiser: Sie erklärt die Zeile
  // darüber und drängt sich nicht vor sie.
  menueKette: { fontSize: 12, color: colors.inkFaint, marginTop: -2, marginBottom: 6 },
  roomOption: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: 12,
    paddingHorizontal: 12,
    borderRadius: radius.control,
  },
  roomOptionActive: { backgroundColor: colors.surfaceSoft },
  roomOptionText: { fontSize: 15, color: colors.ink, flex: 1 },
  /** «Standort» neben dem ersten gewählten Zimmer - die Reihenfolge
   *  bedeutet hier etwas (dort liegt die Kachel), und das muss
   *  dastehen, sonst sieht die Liste aus wie eine beliebige
   *  Mehrfachauswahl. */
  roomStandort: { color: colors.accent, fontSize: 12, fontWeight: '700', marginRight: 6 },
  roomHinweis: { color: colors.inkFaint, fontSize: 12, lineHeight: 17, marginTop: 8 },
  roomFertig: {
    marginTop: 10,
    paddingVertical: 12,
    borderRadius: radius.control,
    backgroundColor: colors.accent,
    alignItems: 'center',
  },
  roomFertigText: { color: colors.onAccent, fontSize: 15, fontWeight: '700' },
  // Der Griff «Eingang und Modus» auf der Kachel der Sync Box - dieselbe
  // Pille wie «App wechseln» am Fernseher.
  syncGriff: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    paddingVertical: 7,
    paddingHorizontal: 12,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: colors.surfaceBorder,
  },
  syncGriffText: { color: colors.ink, fontSize: 13, fontWeight: '600', flex: 1 },
  // «Neues Zimmer» unter der Liste: Feld und Knopf in einer Zeile.
  neuesZimmer: { flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 10 },
  neuesZimmerKnopf: {
    width: 44,
    height: 44,
    borderRadius: radius.control,
    backgroundColor: colors.accent,
    alignItems: 'center',
    justifyContent: 'center',
  },
  renameInput: {
    backgroundColor: colors.surfaceSoft,
    borderRadius: radius.control,
    borderWidth: 1,
    borderColor: colors.surfaceBorder,
    color: colors.ink,
    paddingHorizontal: 14,
    paddingVertical: 12,
    fontSize: 16,
    marginBottom: 10,
  },
  renameRow: { flexDirection: 'row', alignItems: 'center', gap: 10, marginTop: 8 },
  renameGhost: { flex: 1, alignItems: 'center', paddingVertical: 12 },
  renameGhostText: { color: colors.inkSoft, fontSize: 15, fontWeight: '600' },
  renameSave: {
    backgroundColor: colors.accent,
    borderRadius: radius.control,
    paddingVertical: 12,
    paddingHorizontal: 20,
    alignItems: 'center',
  },
  renameSaveText: { color: colors.onAccent, fontSize: 15, fontWeight: '700' },
  mediaRow: { flexDirection: 'row', gap: 10 },
  /** Die vier Stellungen der Store: zwei mal zwei, damit auch «Beschattung»
   *  in eine halbbreite Telefonkachel passt. */
  vorgabenRaster: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  vorgabe: {
    flexGrow: 1,
    flexBasis: '46%',
    alignItems: 'center',
    paddingVertical: 9,
    borderRadius: radius.pill,
    backgroundColor: colors.surfaceSoft,
    borderWidth: 1,
    borderColor: colors.surfaceBorder,
  },
  vorgabeAn: { backgroundColor: colors.ink, borderColor: colors.ink },
  vorgabeText: { color: colors.ink, fontSize: 12, fontWeight: '600' },
  // `panel`, nicht `surfaceStrong`: Der Grund des gewählten Chips ist
  // `ink` - im dunklen Erscheinungsbild hell, und `surfaceStrong` ist
  // dort ein durchscheinendes Weiss. «Beschattung» stand damit als
  // weisse Schrift auf weissem Chip. Gleicher Fehler, gleiche Lösung
  // wie bei den Erscheinungsbild-Knöpfen (SettingsScreen, modeTextActive).
  vorgabeTextAn: { color: colors.panel, fontWeight: '700' },
  feinZeile: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: 4,
  },
  partOfRow: { flexDirection: 'row', alignItems: 'center', gap: 5, marginTop: 2 },
  partOfText: { color: colors.inkFaint, fontSize: 11, fontWeight: '600', flex: 1 },
  // Grill: Störung nach vorne – ein leerer Pelletbehälter lässt das
  // Fleisch kalt werden, während man drinnen sitzt.
  grillProblem: { color: colors.warnInk, fontSize: 13, fontWeight: '700' },
  /** Bild links, Zahlen rechts (Punkt 559). Oben ausgerichtet, damit die
   *  Temperatur auf der Höhe des Deckels steht und nicht irgendwo in der
   *  Mitte zwischen Rädern und Kamin. */
  grillZeile: { flexDirection: 'row', alignItems: 'flex-start', gap: 12 },
  grillInfo: { flex: 1, gap: 6, minWidth: 0 },
  /** Die Garstufen unter einer Fühlerzeile (Punkt 554) - umbrechend,
   *  weil sechs Stufen nie in eine Zeile passen. */
  garstufen: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 },
  garstufe: {
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: colors.surfaceBorder,
  },
  garstufeAktiv: { backgroundColor: colors.accentSoft, borderColor: colors.accent },
  garstufeText: { color: colors.ink, fontSize: 12, fontWeight: '600' },
  grillRow: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  mediaLabel: {
    color: colors.inkFaint,
    fontSize: 11,
    fontWeight: '700',
    textTransform: 'uppercase',
    letterSpacing: 0.6,
    marginTop: 2,
  },
  modeRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  modeButton: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: radius.pill,
    backgroundColor: colors.surfaceSoft,
    borderWidth: 1,
    borderColor: colors.surfaceBorder,
  },
  // Eingeschaltet heisst Kante und Schrift in Akzentfarbe, nicht volle
  // Füllung: Zufall und Wiederholen sind Nebenschalter - satt gefüllt
  // riefen sie lauter als die Wiedergabeknöpfe darüber.
  modeButtonOn: { borderColor: colors.accent },
  modeButtonText: { color: colors.inkSoft, fontSize: 12, fontWeight: '700' },
  playlistButton: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    paddingVertical: 11,
    paddingHorizontal: 14,
    borderRadius: radius.control,
    backgroundColor: colors.surfaceStrong,
    borderWidth: 1,
    borderColor: colors.surfaceBorder,
  },
  playlistButtonText: { color: colors.ink, fontSize: 14, fontWeight: '700' },
  playlistNow: {
    color: colors.accent,
    fontSize: 10,
    fontWeight: '700',
    letterSpacing: 0.6,
    textTransform: 'uppercase',
  },
  sheet: { flex: 1, backgroundColor: colors.panel, padding: 20, paddingTop: 60, gap: 12 },
  sheetHead: { flexDirection: 'row', alignItems: 'center', gap: 16 },
  sheetTitle: { color: colors.ink, fontSize: 22, fontWeight: '700', flex: 1 },
  sheetAction: { color: colors.accent, fontSize: 15, fontWeight: '700' },
  playlistRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingVertical: 4,
    borderBottomWidth: 1,
    borderBottomColor: colors.surfaceBorder,
  },
  playlistTap: { flexDirection: 'row', alignItems: 'center', gap: 12, flex: 1, paddingVertical: 10 },
  playlistName: { color: colors.ink, fontSize: 15, flex: 1 },
  playlistIcon: { padding: 8 },
  volumeRow: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  volumeBar: { flex: 1 },
  spotifyCount: { color: colors.inkFaint, fontSize: 12, fontWeight: '700' },
  spotifySearch: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    backgroundColor: colors.surfaceSoft,
    borderRadius: radius.control,
    paddingHorizontal: 10,
    borderWidth: 1,
    borderColor: colors.surfaceBorder,
  },
  spotifySearchInput: { flex: 1, paddingVertical: 8, color: colors.ink, fontSize: 14 },
  deviceRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  deviceChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 999,
    backgroundColor: colors.surfaceSoft,
    borderWidth: 1,
    borderColor: colors.surfaceBorder,
    maxWidth: '100%',
  },
  deviceChipActive: {
    backgroundColor: colors.accent,
    borderColor: colors.accent,
  },
  deviceChipText: { fontSize: 12, color: colors.inkSoft, flexShrink: 1 },
  deviceChipTextActive: { color: colors.onAccent },
  /** Die Kamerakachel, in der das Bild die Fläche ist. Alles Weitere
   *  liegt darüber - deshalb ist hier nur die Bühne. */
  kameraVoll: { position: 'relative' },
  kameraOben: {
    position: 'absolute',
    left: 10,
    right: 10,
    top: 10,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  kameraLive: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    paddingVertical: 4,
    paddingHorizontal: 9,
    borderRadius: radius.pill,
    // Eigener Grund statt der Kachelfarbe: Was auf einem Bild liegt,
    // muss vor jedem Bild lesbar bleiben - auch vor einer weissen Wand.
    backgroundColor: 'rgba(0,0,0,0.45)',
  },
  kameraPunkt: { width: 7, height: 7, borderRadius: 4, backgroundColor: '#FF5A5A' },
  kameraLiveText: {
    color: '#FFFFFF',
    fontSize: 10,
    fontWeight: '700',
    letterSpacing: 0.5,
  },
  kameraRund: {
    width: 32,
    height: 32,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: 'rgba(0,0,0,0.45)',
  },
  kameraUnten: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
    paddingHorizontal: 12,
    paddingTop: 24,
    paddingBottom: 12,
    // Ein Schleier statt eines Balkens: Der Name muss vor jedem Bild
    // lesbar sein, ohne dass das Bild darunter verschwindet.
    backgroundColor: 'rgba(0,0,0,0.42)',
  },
  kameraName: { color: '#FFFFFF', fontSize: typ.cardTitle, fontWeight: '700' },
  kameraZeile: { color: 'rgba(255,255,255,0.82)', fontSize: 12, marginTop: 1 },
  kameraMeldung: {
    color: '#FFD9A0',
    fontSize: 11,
    fontWeight: '700',
    marginBottom: 2,
  },
  privacyButton: {
    flexDirection: 'row',
    alignItems: 'center',
    alignSelf: 'flex-end',
    gap: 6,
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: radius.pill,
    backgroundColor: colors.surfaceSoft,
    borderWidth: 1,
    borderColor: colors.surfaceBorder,
  },
  privacyButtonActive: { backgroundColor: colors.accent, borderColor: colors.accent },
  privacyText: { fontSize: 12, fontWeight: '700', color: colors.inkSoft },
  cleanRoomsButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    paddingVertical: 9,
    borderRadius: radius.control,
    backgroundColor: colors.accent,
  },
  cleanRoomsText: { color: colors.onAccent, fontSize: 13, fontWeight: '700' },
  /** Die Szenenkachel: Sie IST der Knopf, deshalb füllt ihr Inhalt die
   *  ganze Fläche - Symbol oben, Name unten, dazwischen Luft. */
  szeneInhalt: { flex: 1, justifyContent: 'space-between', minHeight: 106, gap: 12 },
  szeneKopf: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 8,
  },
  // An `typ` gehängt (Punkt 610): Vorher stand hier fest 20, und die
  // Szenenkachel blieb am Wandpanel als Einzige in Telefonschrift.
  szeneName: { fontSize: typ.sceneName, fontWeight: '700', lineHeight: typ.sceneName + 4 },
  /** Die Lichtkachel: Die ganze Fläche ist der Schalter, deshalb sitzt
   *  der Inhalt darin und nicht daneben. */
  lichtFlaeche: { gap: 12, justifyContent: 'space-between', minHeight: 96 },
  lichtKopf: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  lichtPunkt: { width: 10, height: 10, borderRadius: 5 },
  // Der grosse Wert auf der Lichtkachel trägt die Display-Schrift -
  // eine der wenigen Stellen mit Platz dafür (lib/schriftart.ts).
  lichtWert: { fontSize: typ.value, fontWeight: '600', ...schrift(), ...ZIFFERN },
  lichtName: { fontSize: typ.cardTitle, fontWeight: '700', marginTop: 2 },
  lichtUnter: { fontSize: typ.cardSub, opacity: 0.85, marginTop: 1 },
  szeneStand: { fontSize: typ.detail, fontWeight: '600', opacity: 0.8, marginTop: 3 },
  lockButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    paddingVertical: 12,
    borderRadius: radius.control,
    backgroundColor: colors.accent,
  },
  lockButtonArmed: { backgroundColor: colors.danger },
  lockButtonText: { color: colors.onAccent, fontSize: 14, fontWeight: '700' },
  mediaButton: {
    width: 38,
    height: 38,
    borderRadius: 19,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.surfaceSoft,
    borderWidth: 1,
    borderColor: colors.surfaceBorder,
  },
  // Der ganze Knopf: Symbol oben, Wort darunter. Die Fläche zum Antippen
  // ist die Spalte, nicht nur der Kreis – das Wort trifft man sonst und es
  // passiert nichts.
  editItem: { alignItems: 'center', gap: 3, maxWidth: 76 },
  editCaption: {
    color: colors.inkSoft,
    fontSize: 10,
    fontWeight: '600',
    textAlign: 'center',
  },
  editButton: {
    width: 32,
    height: 32,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
    // Wie beim Chip: deckende Fläche, sonst verschwindet das Symbol auf
    // hellen Kachelbildern (Kamera, Sauger) fast vollständig.
    backgroundColor: colors.surfaceStrong,
    borderWidth: 1,
    borderColor: colors.surfaceBorder,
  },
  value: {
    color: colors.ink,
    fontSize: typ.value,
    fontWeight: '600',
    ...schrift(),
    ...ZIFFERN,
  },
  hint: {
    color: colors.inkSoft,
    fontSize: typ.cardSub,
  },
  // Wie hint, nur nicht zu übersehen: Er steht dort, wo sonst ein
  // Bedienelement wäre, und erklärt, warum es fehlt.
  warnHint: { color: colors.warnInk, fontSize: 12, lineHeight: 17 },
  detail: {
    color: colors.inkSoft,
    fontSize: typ.detail,
  },
  pill: {
    alignSelf: 'flex-start',
    borderRadius: radius.pill,
    paddingHorizontal: 12,
    paddingVertical: 6,
  },
  pillText: {
    fontSize: typ.chip,
    fontWeight: '600',
  },
  /** Die Pille mit Männchen davor (Punkt 612): Symbol und Wort in einer
   *  Zeile, sonst wie jede Pille. */
  bewegungsmarke: { flexDirection: 'row', alignItems: 'center', gap: 5 },
});
