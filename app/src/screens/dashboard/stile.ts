/**
 * Die Stile der Startseite.
 *
 * Sie stehen hier und nicht im Bildschirm selbst, weil die Vollbilder
 * (Klingel, Kamera, Erinnerung) und die Gruppensteuerung dieselbe Tafel
 * benutzen. Sonst müsste jede dieser Dateien den Bildschirm importieren,
 * der wiederum sie importiert – ein Kreis, den kein Bündler mag.
 */
import { StyleSheet } from 'react-native';

import { Colors, Typmass, radius, space, type } from '../../theme';
import { bewegungsSignal } from '../../lib/bewegung';
import { ZIFFERN, schrift } from '../../lib/schriftart';

/** ``typ`` ist die Schriftgrösse dieses Bildschirms (Punkt 610) - am
 *  Wandpanel grösser; voreingestellt auf die gewohnte, damit die übrigen
 *  Aufrufer nichts merken. */
export const makeStyles = (colors: Colors, typ: Typmass = type) =>
  StyleSheet.create({
    root: { flex: 1 },
    timelineBox: { paddingHorizontal: 16, paddingTop: 10 },
    offlineBanner: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 8,
      paddingVertical: 9,
      paddingHorizontal: 12,
      borderRadius: radius.control,
      backgroundColor: colors.surface,
      borderWidth: 1,
      borderColor: colors.warn,
    },
    offlineText: { color: colors.onGradient, fontSize: 13, flex: 1 },
    // «Neu anmelden» im Balken eines abgemeldeten Geräts (Punkt 579).
    offlineKnopf: {
      paddingVertical: 5,
      paddingHorizontal: 10,
      borderRadius: radius.control,
      borderWidth: 1,
      borderColor: colors.warn,
    },
    offlineKnopfText: { color: colors.onGradient, fontSize: 13, fontWeight: '600' },
    allOffRow: {
      flexDirection: 'row',
      alignItems: 'flex-start',
      flexWrap: 'wrap',
      gap: 8,
      marginTop: 4,
    },
    searchButton: {
      width: 34,
      height: 34,
      borderRadius: 17,
      alignItems: 'center',
      justifyContent: 'center',
      backgroundColor: 'rgba(255,255,255,0.14)',
    },
    lockBackdrop: {
      flex: 1,
      backgroundColor: 'rgba(0,0,0,0.5)',
      alignItems: 'center',
      justifyContent: 'center',
      padding: 20,
    },
    lockSheet: {
      width: '100%',
      maxWidth: 380,
      gap: 10,
      padding: 20,
      borderRadius: radius.card,
      backgroundColor: colors.panel,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
      alignItems: 'center',
    },
    lockTitle: { color: colors.ink, fontSize: 17, fontWeight: '700', textAlign: 'center' },
    lockText: {
      color: colors.inkSoft,
      fontSize: 14,
      lineHeight: 20,
      textAlign: 'center',
    },
    lockActions: { flexDirection: 'row', gap: 10, marginTop: 6, alignSelf: 'stretch' },
    lockCancel: {
      flex: 1,
      alignItems: 'center',
      paddingVertical: 12,
      borderRadius: radius.control,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
    },
    lockCancelText: { color: colors.inkSoft, fontSize: 15, fontWeight: '700' },
    pinField: {
      alignSelf: 'stretch',
      backgroundColor: colors.surfaceSoft,
      borderRadius: radius.control,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
      color: colors.ink,
      fontSize: 18,
      letterSpacing: 4,
      paddingHorizontal: 14,
      paddingVertical: 10,
      textAlign: 'center',
    },
    lockConfirm: {
      flex: 1,
      alignItems: 'center',
      paddingVertical: 12,
      borderRadius: radius.control,
      backgroundColor: colors.accent,
    },
    lockConfirmText: { color: colors.onAccent, fontSize: 15, fontWeight: '700' },
    frame: { flex: 1, flexDirection: 'row' },
    scroll: { flex: 1, minWidth: 0 },
    // Ein Abschnitt, der geladen bleibt, ohne zu stehen (das 3D-Haus im
    // Rahmen): kein Platz, keine Lücke im Abstand, und der Browser hält
    // seine Bilder an.
    verborgen: { display: 'none' },
    content: {
      paddingHorizontal: space.page,
      paddingTop: 14,
      paddingBottom: 28,
      gap: 16,
    },
    greetingRow: {
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'space-between',
      gap: space.gap,
    },
    greeting: { gap: 2, flexShrink: 1 },
    /**
     * Begrüssung und Medienplayer nebeneinander (Raumliste, ab Tablet).
     *
     * Gebaut wie der Raumkopf (`raumKopfReihe`): eine Reihe, die
     * umbricht. Bricht sie, rutscht der Player unter die Begrüssung und
     * nimmt die volle Breite, statt den Satz zu quetschen - «Guten
     * Morgen, Stefan» auf zwei Zeilen ist schlimmer als ein Player
     * darunter.
     */
    grussReihe: {
      flexDirection: 'row',
      flexWrap: 'wrap',
      alignItems: 'flex-start',
      gap: space.gap,
    },
    grussLinks: { flexGrow: 1, flexShrink: 1, flexBasis: 320, minWidth: 0 },
    /** Wie `raumMusikkarte`: Ein Lautstärkeregler über die halbe
     *  Bildschirmbreite ist kein Regler mehr, sondern ein Balken. */
    grussMusikkarte: {
      flexGrow: 1,
      flexShrink: 1,
      flexBasis: 340,
      maxWidth: 420,
      minWidth: 0,
    },
    // Hinweise rechts der Begrüssung. Auf schmalen Geräten stapeln sie sich,
    // damit weder Türhinweis noch Haushalt abgeschnitten wird.
    greetingNotes: {
      flexDirection: 'row',
      flexWrap: 'wrap',
      justifyContent: 'flex-end',
      alignItems: 'center',
      gap: 8,
      flexShrink: 1,
    },
    greetingLine: {
      color: colors.onGradient,
      fontSize: typ.greeting,
      fontWeight: '300',
      letterSpacing: 0.2,
      // Die Display-Schrift im mageren Schnitt: Der Satz war schon
      // vorher leicht gesetzt, und die Schrift soll den Blick ändern,
      // nicht das Layout (lib/schriftart.ts).
      ...schrift('leicht'),
    },
    split: {
      flexDirection: 'row',
      gap: space.gap * 1.4,
      alignItems: 'flex-start',
    },
    stack: { gap: space.gap * 1.4 },
    /** Die rechte Spalte der Einstellungen auf dem iPad - seit dort ein
     *  Kopf mit dem Seitennamen steht, braucht sie einen Abstand
     *  darunter. */
    settingsInhalt: { flex: 1, minWidth: 0, gap: space.gap },
    /** Das Blättchen zur Reihenfolge auf der Geräteseite. Klein und
     *  mittig statt am Rand: Es hängt an einem Knopf, der auf dem iPad
     *  ganz rechts steht und auf dem Telefon fast am linken Rand - ein
     *  Menü, das sich daran ausrichtet, sitzt einmal so und einmal so. */
    sortHintergrund: {
      flex: 1,
      backgroundColor: 'rgba(0,0,0,0.5)',
      alignItems: 'center',
      justifyContent: 'center',
      padding: 24,
    },
    sortBlatt: {
      width: '100%',
      maxWidth: 380,
      gap: 4,
      padding: 18,
      borderRadius: radius.card,
      backgroundColor: colors.panel,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
    },
    sortTitel: { color: colors.ink, fontSize: 16, fontWeight: '700', marginBottom: 6 },
    /** Das Blatt eines Geräts auf der Geräteseite (Punkt 759). */
    geraetBlatt: {
      gap: 10,
      padding: 18,
      borderRadius: radius.card,
      backgroundColor: colors.panel,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
    },
    geraetBlattKopf: {
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'space-between',
      gap: 12,
    },
    sortZeile: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 9 },
    sortWort: { color: colors.ink, fontSize: 15, fontWeight: '600' },
    sortHinweis: { color: colors.inkFaint, fontSize: 12, marginTop: 1 },
    /**
     * Eine Spalte für die Einstellungsseiten - Konto, Verbindungen.
     *
     * Dort standen zwei Sorten Karten untereinander: die aus dem
     * SettingsScreen halten sich seit je an 460 Punkte und stehen
     * mittig, die von aussen dazugereichten (Passwort, «Meine Geräte»,
     * Push) nahmen die ganze Breite. Auf dem Telefon fällt das nicht
     * auf, im Browser sieht es aus, als hätte jemand zwei Seiten
     * ineinandergeschoben. Die Spalte gibt allen dieselbe Breite - und
     * eine Textseite, die über die halbe Bildschirmbreite läuft, liest
     * ohnehin niemand gern.
     */
    spalte: {
      width: '100%',
      maxWidth: 460,
      alignSelf: 'center',
      gap: space.gap * 1.4,
    },
    // minWidth: 0 ist hier kein Zierrat. Ohne das kann eine Flex-Spalte
    // nicht unter die Breite ihres Inhalts schrumpfen: Ein zu breites Kind
    // macht die Spalte breiter, und die Nachbarspalte wandert aus dem Bild.
    // Genau so sieht der abgeschnittene rechte Rand auf dem iPad aus. Im
    // Browser bei 1180 Punkten liess er sich nicht nachstellen - die Zeile
    // kostet nichts und nimmt die wahrscheinlichste Ursache weg.
    /**
     * Die Hauptspalte, wenn rechts die Seitenspalte steht.
     *
     * Sie hatte keinen Abstand zwischen ihren Blöcken - anders als
     * `stack`, das auf dem Telefon dieselben Blöcke trägt. Auf dem
     * Telefon lagen also 20 Punkte zwischen Raumkopf, Szenen-Chips,
     * Küchen-Timer und «Alles aus»; im Browser und auf dem iPad klebten
     * sie aneinander, und die Sortierzeile darüber stiess direkt an den
     * Raumkopf. Dieselben Blöcke, zwei Abstände - der Unterschied war
     * kein Entwurf, sondern ein vergessenes `gap`.
     */
    main: { flex: 1, minWidth: 0, gap: space.gap * 1.4 },
    backRow: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 2,
      alignSelf: 'flex-start',
      paddingVertical: 4,
      paddingRight: 10,
    },
    backText: { color: colors.onGradient, fontSize: 15, fontWeight: '600' },
    /** Die Zeile unter den Türknöpfen im Klingel-Vollbild. Klein und
     *  gedeckt: Sie erklärt, sie ist kein Knopf. */
    doorbellHinweis: {
      color: '#8A94A6',
      fontSize: 12,
      textAlign: 'center',
      paddingHorizontal: 8,
    },
    doorbellRoot: {
      flex: 1,
      backgroundColor: '#10141B',
      padding: 22,
      paddingTop: 64,
      gap: 18,
    },
    doorbellTitle: {
      color: '#FFFFFF',
      fontSize: 28,
      fontWeight: '700',
      textAlign: 'center',
    },
    // Das Erinnerungs-Vollbild teilt den Grund mit der Klingel - beides
    // sind die zwei Momente, in denen die App von sich aus laut wird.
    erinnerungListe: { gap: 16, paddingVertical: 12, justifyContent: 'center', flexGrow: 1 },
    erinnerungKarte: {
      backgroundColor: '#1B2230',
      borderRadius: radius.card,
      padding: 26,
      gap: 10,
      alignItems: 'center',
    },
    erinnerungText: {
      color: '#FFFFFF',
      fontSize: 34,
      fontWeight: '700',
      textAlign: 'center',
      lineHeight: 42,
    },
    erinnerungZeit: { color: '#8A94A6', fontSize: 17 },
    erinnerungKnoepfe: {
      flexDirection: 'row',
      flexWrap: 'wrap',
      justifyContent: 'center',
      gap: 12,
      marginTop: 8,
    },
    erinnerungKnopf: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 10,
      backgroundColor: colors.on,
      borderRadius: radius.control,
      paddingVertical: 14,
      paddingHorizontal: 34,
    },
    erinnerungKnopfText: { color: colors.onSignal, fontSize: 18, fontWeight: '700' },
    // Der leise Bruder von erinnerungKnopf: nur Rahmen statt Fläche -
    // «für alle» soll der Knopf sein, zu dem die Hand zuerst will.
    erinnerungKnopfLeise: {
      alignItems: 'center',
      justifyContent: 'center',
      borderWidth: 1,
      borderColor: '#3A4358',
      borderRadius: radius.control,
      paddingVertical: 14,
      paddingHorizontal: 34,
    },
    erinnerungKnopfLeiseText: { color: '#C6CDDB', fontSize: 18, fontWeight: '600' },
    erinnerungHinweis: { color: '#8A94A6', fontSize: 13, textAlign: 'center' },
    doorbellImage: {
      flex: 1,
      borderRadius: radius.card,
      backgroundColor: '#1C2430',
      width: '100%',
    },
    doorbellOhneBild: {
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'center',
      gap: 10,
      paddingVertical: 26,
      borderRadius: radius.card,
      backgroundColor: '#1C2430',
      width: '100%',
    },
    doorbellButtons: { gap: 10 },
    doorbellTalk: {
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'center',
      gap: 10,
      paddingVertical: 14,
      borderRadius: radius.control,
      backgroundColor: 'rgba(255,255,255,0.18)',
      borderWidth: 1,
      borderColor: 'rgba(255,255,255,0.35)',
    },
    // Live-Video: 16:9 einpassen statt es in die Bildschirmhöhe zu strecken –
    // gestreckt schneidet der Player links und rechts ab.
    videoBox: { flex: 1, justifyContent: 'center' },
    videoFrame: {
      width: '100%',
      aspectRatio: 16 / 9,
      borderRadius: radius.card,
      backgroundColor: '#000000',
    },
    doorbellOpen: {
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'center',
      gap: 10,
      backgroundColor: colors.on,
      borderRadius: radius.control,
      paddingVertical: 18,
    },
    doorbellOpenText: { color: colors.onSignal, fontSize: 18, fontWeight: '700' },
    doorbellClose: { alignItems: 'center', paddingVertical: 12 },
    doorbellCloseText: { color: 'rgba(255,255,255,0.7)', fontSize: 15, fontWeight: '600' },
    grid: {
      flexDirection: 'row',
      flexWrap: 'wrap',
      gap: space.gap,
      marginTop: space.gap,
      // Die Kachelhöhen-Regel (Punkt 528, theme.tsx: kachel): In einer
      // Zeile gibt die höchste Kachel die Höhe vor - ausdrücklich, nicht
      // als Zufall der Vorgabe.
      alignItems: 'stretch',
    },
    // Nur zum Messen der Breite, ohne eigenen Abstand.
    measure: { height: 0 },
    group: { marginTop: space.gap * 1.2 },
    // Leise statt laut (Punkt 761): Die Überschrift ordnet, sie ist
    // nicht der Inhalt. In 19 Punkt fett stand sie gleich schwer da wie
    // der Raumname darüber und schwerer als jede Kachel darunter.
    groupLabel: {
      color: colors.onGradientSoft,
      fontSize: 13,
      fontWeight: '700',
      letterSpacing: 0.9,
      textTransform: 'uppercase',
    },
    groupZahl: { color: colors.onGradientSoft, fontWeight: '500', opacity: 0.7 },
    // Eine Pille mit Symbol (Punkt 762): Als blosses Wort unter dem
    // Klima-Balken las sich «Anpassen» wie eine Beschriftung, nicht wie
    // etwas, das man antippt.
    editToggle: {
      alignSelf: 'flex-start',
      flexDirection: 'row',
      alignItems: 'center',
      gap: 6,
      paddingVertical: 7,
      paddingHorizontal: 12,
      borderRadius: radius.pill,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
      backgroundColor: colors.surfaceSoft,
    },
    editToggleText: {
      color: colors.onGradientSoft,
      fontSize: 13,
      fontWeight: '600',
    },
    searchRow: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 8,
      paddingHorizontal: 12,
      borderRadius: radius.control,
      backgroundColor: colors.surfaceStrong,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
    },
    searchInput: { flex: 1, paddingVertical: 11, color: colors.ink, fontSize: 15 },
    searchCount: { color: colors.onGradientSoft, fontSize: 12, fontWeight: '600' },
    filterRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, alignItems: 'center' },
    filterChip: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 4,
      paddingHorizontal: 10,
      paddingVertical: 6,
      borderRadius: radius.pill,
      backgroundColor: colors.surfaceSoft,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
    },
    filterChipOn: { backgroundColor: colors.surfaceStrong },
    // Dunkle Tinte auch im ausgeschalteten Zustand. Der Chip hat in
    // beiden Themen einen hellen, durchscheinenden Grund; `onGradientSoft`
    // darauf misst sich zu 1.86:1 - «Ohne Raum · 91» stand als heller
    // Schatten da, während der eingeschaltete Chip daneben scharf war.
    // Mit `ink` sind es 6.4:1 hell und 9.9:1 dunkel. Ein und aus
    // unterscheidet weiterhin der Grund, und der tut es deutlich
    // genug: durchscheinend gegen fast deckend.
    filterChipText: { color: colors.ink, fontSize: 12, fontWeight: '600' },
    filterChipTextOn: { color: colors.ink, fontWeight: '700' },
    /** Der Raumname über den Kacheln – so gross wie eine Seitenüberschrift,
     *  denn genau das ist er. */
    raumTitel: {
      color: colors.onGradient,
      // Der Raumname ist das Grösste im Kopf (Punkt 761). Mit 24 Punkt
      // stand er neben einer Temperatur in 30 - man las «21,5°» als
      // Titel und «Büro» als Beschriftung dazu.
      fontSize: 30,
      fontWeight: '700',
      letterSpacing: -0.4,
      marginTop: 2,
      ...schrift(),
    },
    raumKopf: { gap: 8 },
    raumKopfText: { color: colors.onGradient, fontSize: 15, fontWeight: '600' },
    /** Die Bühne des Raums: trägt Schein und Wasserzeichen, deshalb
     *  relative – absolute Kinder messen sich an ihr. */
    raumBuehne: { position: 'relative', gap: 4, marginBottom: 8 },
    /** Der warme Schein, solange Licht brennt. Über die Seitenränder
     *  hinaus (negative Ränder), damit er wie Raumlicht wirkt und nicht
     *  wie eine Karte.
     *
     *  Oben rund, unten nicht: Der Farbton läuft nach unten ohnehin aus,
     *  dort gibt es keine Kante. Oben stiess er als scharfe Ecke gegen
     *  den Bildschirmrand - als einziges Element der Seite, während
     *  darunter jede Karte rund ist (radius.card). Gemeldet aus dem
     *  Haus, und es galt für jeden Raum. */
    raumSchein: {
      position: 'absolute',
      top: -10,
      left: -space.page,
      right: -space.page,
      // Bis zum Rand des Kopfes, nicht auf eine feste Höhe: Seit der
      // Medienplayer im Kopf steht, ist der höher als früher - mit
      // 200 Punkten endete der Schein mitten im Player, und der
      // untere Teil sah aus wie eine Karte, die darunterhängt.
      bottom: 0,
      borderTopLeftRadius: radius.card,
      borderTopRightRadius: radius.card,
    },
    /** Das Raumsymbol als Wasserzeichen – blass genug, dass Temperatur
     *  und Menüknopf darüber lesbar bleiben. */
    raumWasserzeichen: {
      position: 'absolute',
      top: -4,
      right: -14,
      opacity: 0.08,
    },
    raumKopfzeile: {
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'space-between',
    },
    raumMenueKnopf: {
      width: 34,
      height: 34,
      borderRadius: radius.pill,
      backgroundColor: colors.surfaceSoft,
      alignItems: 'center',
      justifyContent: 'center',
    },
    /** Die Nachbarzimmer in der Kopfzeile (Punkt 583): leiser als
     *  «‹ Räume», denn das ist der Abzweig, nicht der Rückweg. */
    raumNachbarn: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 14,
      flexShrink: 1,
      minWidth: 0,
    },
    raumNachbar: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 2,
      // Sechs statt vier: Mit vier mass die Fläche 23 Punkte und lag
      // damit unter der harten Grenze der WCAG (24). Die Browser-Probe
      // hat es gemessen - von Auge sieht man den Unterschied nicht.
      paddingVertical: 6,
      flexShrink: 1,
      minWidth: 0,
    },
    raumNachbarText: { color: colors.onGradientSoft, fontSize: 13, flexShrink: 1 },
    raumHeld: {
      flexDirection: 'row',
      alignItems: 'flex-end',
      justifyContent: 'space-between',
      gap: 12,
    },
    /** Mit Player rechts: Klima gleich hinter dem Raumnamen. */
    raumHeldEng: { justifyContent: 'flex-start', gap: 18 },
    /** Szenen und Musik in einer Zeile - und wenn es eng wird,
     *  untereinander: `wrap` statt zweier Zeilen von Anfang an. Auf dem
     *  Telefon steht der Streifen damit unter den Szenen und nimmt die
     *  ganze Breite, auf dem Tablet daneben im Feld, das vorher leer
     *  war. */
    raumUnterzeile: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 8,
      flexWrap: 'wrap',
    },
    /** Die Szenen nehmen, was übrig bleibt. `minWidth: 0` ist nicht
     *  Zierde: Ohne das wächst die waagrechte Liste über ihren Platz
     *  hinaus, und der Kopf schiebt die Seite seitlich hinaus. */
    raumSzenen: { flexGrow: 1, flexShrink: 1, flexBasis: 220, minWidth: 0 },
    /** Die aufgeklappte Musikkarte hängt unter ihrem Streifen, statt
     *  sich über den ganzen Raum zu ziehen: Sie ist für eine Spalte
     *  gebaut, und ein Lautstärkeregler von tausend Punkten Breite ist
     *  kein Regler mehr, sondern ein Balken. Auf dem Telefon bleibt es
     *  bei der vollen Breite - dort ist sie ohnehin nur eine. */
    /** Name und Szenen links, der Medienplayer rechts - beide in einer
     *  Reihe, die wickelt: Passen beide Sockel (320 + 360) nicht
     *  nebeneinander (Telefon), steht der Player unter den Szenen und
     *  nimmt die ganze Breite. Auf dem Tablet füllt er das Feld neben
     *  dem Titel, das vorher leer war. */
    raumKopfReihe: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'flex-start', gap: 12 },
    /** `minWidth: 0` ist nicht Zierde: Ohne das wächst die Szenenreihe
     *  über ihren Platz hinaus und schiebt den Kopf seitlich hinaus. */
    raumKopfLinks: { flexGrow: 1, flexShrink: 1, flexBasis: 320, minWidth: 0, gap: 4 },
    /** Der Player ist für eine Spalte gebaut: Ein Lautstärkeregler von
     *  tausend Punkten Breite ist kein Regler mehr, sondern ein Balken -
     *  darum der Deckel. Auf dem Telefon bleibt es bei der vollen
     *  Breite, dort ist sie ohnehin kleiner. */
    // Ein eigenes Feld (Punkt 761): Ohne Rand und Grund schwebte der
    // Player als lose Zeile im Verlauf, auf breiten Schirmen weit weg
    // vom Rest und halb über dem Wasserzeichen.
    raumMusikkarte: {
      flexGrow: 1,
      flexShrink: 1,
      flexBasis: 360,
      maxWidth: 420,
      minWidth: 0,
      paddingVertical: 10,
      paddingHorizontal: 12,
      borderRadius: radius.control,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
      backgroundColor: colors.surfaceSoft,
    },
    raumKlimaBlock: { alignItems: 'flex-end' },
    raumKlimaTemp: {
      color: colors.onGradient,
      fontSize: 22,
      fontWeight: '300',
      ...schrift('leicht'),
      // Gleich breite Ziffern: Sonst rutscht die Zahl seitlich, sooft
      // aus 21,4 ein 21,5 wird.
      ...ZIFFERN,
    },
    raumKlimaSub: { color: colors.onGradientSoft, fontSize: 12 },
    raumFakten: { color: colors.onGradientSoft, fontSize: 14, marginTop: 2 },
    /** Faktenzeile und Männchen nebeneinander: «Alles aus · Türen zu»
     *  und, solange sich etwas rührt, das Zeichen dahinter. */
    raumFaktenZeile: { flexDirection: 'row', alignItems: 'center', gap: 6 },
    /** Ein Kreis um das Männchen - auf dem Verlauf des Raumkopfs geht
     *  ein blosses Strichmännchen unter, und es soll auffallen: Es steht
     *  nur da, wenn wirklich jemand da ist. */
    raumBewegung: {
      width: 24,
      height: 24,
      borderRadius: radius.pill,
      alignItems: 'center',
      justifyContent: 'center',
      // Derselbe Grund wie auf der Raumkachel (Punkt 612): Das Männchen
      // sagt an beiden Orten dasselbe und sieht darum auch gleich aus.
      backgroundColor: bewegungsSignal(colors).grund,
      marginTop: 2,
    },
    reorderButton: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 6,
      alignSelf: 'flex-start',
      paddingVertical: 6,
    },
    reorderText: { color: colors.onGradient, fontSize: 13, fontWeight: '600' },
    // Der Kamera-Schalter: Symbol, zwei Zeilen Text, Schieber - breit
    // genug, dass die Erklärung darunter passt.
    kameraSort: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 10,
      paddingVertical: 8,
    },
    kameraSortHint: { color: colors.onGradientSoft, fontSize: 12, lineHeight: 17 },
    reorderSheet: { flex: 1, backgroundColor: colors.panel, padding: 20, paddingTop: 60 },
    alphabetKnopf: {
      flexDirection: 'row',
      alignItems: 'center',
      alignSelf: 'flex-start',
      gap: 6,
      marginBottom: 12,
      paddingHorizontal: 14,
      paddingVertical: 8,
      borderRadius: radius.pill,
      backgroundColor: colors.surfaceStrong,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
    },
    alphabetText: { color: colors.ink, fontSize: 13, fontWeight: '600' },
    reorderHead: {
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'space-between',
      marginBottom: 8,
    },
    reorderTitle: { color: colors.ink, fontSize: 22, fontWeight: '700' },
    reorderHint: { color: colors.inkFaint, fontSize: 13, lineHeight: 18, marginBottom: 14 },
    // Ohne die beiden Überschreibungen bleibt die Karte auf der
    // Mindesthöhe einer Gerätekachel stehen und schiebt ihre Knöpfe mit
    // `space-between` an den unteren Rand - bei einer Gruppe mit einem
    // Namen und zwei Knöpfen war die halbe Karte leer.
    groupCard: { gap: 12, minHeight: 0, justifyContent: 'flex-start' },
    groupHead: { flexDirection: 'row', alignItems: 'center', gap: 8 },
    groupName: { color: colors.ink, fontSize: 16, fontWeight: '700', flex: 1 },
    groupCount: { color: colors.inkFaint, fontSize: 12 },
    groupButtons: { flexDirection: 'row', gap: 8 },
    groupButton: {
      flex: 1,
      paddingVertical: 11,
      borderRadius: radius.control,
      backgroundColor: colors.surfaceSoft,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
      alignItems: 'center',
    },
    groupButtonText: { color: colors.ink, fontSize: 14, fontWeight: '600' },
    sectionLabel: {
      color: colors.onGradientSoft,
      fontSize: 12,
      fontWeight: '700',
      letterSpacing: 1,
      textTransform: 'uppercase',
      marginTop: space.gap * 1.5,
    },
    // Info-Symbol bei automatischen Vorschlägen (Punkt 676): Symbol und
    // Satz in einer Zeile, statt den Satz allein stehen zu lassen.
    gewohnheitZeile: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 4,
      marginTop: space.gap * 1.5,
    },
    // Einstellungen auf dem iPad: schmales Menü links, Inhalt rechts.
    settingsSplit: { flexDirection: 'row', gap: 18, alignItems: 'flex-start' },
    settingsRail: { width: 230, gap: 2 },
    settingsRailItem: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 10,
      paddingVertical: 10,
      paddingHorizontal: 12,
      borderRadius: radius.control,
    },
    settingsRailActive: { backgroundColor: colors.surface },
    settingsRailText: { color: colors.inkSoft, fontSize: 14, fontWeight: '600', flex: 1 },
    /** Die Überschrift über der Einrichtung in der iPad-Spalte. Klein und
     *  gedeckt: Sie trennt, sie ist kein Knopf. */
    settingsRailGruppe: {
      color: colors.inkFaint,
      fontSize: 12,
      fontWeight: '700',
      letterSpacing: 0.4,
      textTransform: 'uppercase',
      paddingHorizontal: 12,
      paddingTop: 14,
      paddingBottom: 4,
    },
    empty: {
      color: colors.onGradientSoft,
      fontSize: 14,
      lineHeight: 21,
      marginTop: 24,
      maxWidth: 460,
    },
  });

/** Die fertige Stiltafel – als Typ, damit die Vollbilder sie annehmen können. */
export type DashboardStile = ReturnType<typeof makeStyles>;
