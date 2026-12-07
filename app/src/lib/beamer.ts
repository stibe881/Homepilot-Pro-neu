/**
 * Beamer-Ambiente: der Katalog der Szenen und was sich daran rechnen lässt
 * (Punkt 749 der Werkbank).
 *
 * Der Katalog steht **hier** und nur hier: Die Szenen werden in der App
 * gezeichnet (`src/beamer`), also weiss auch nur die App, welche es gibt
 * und welche Regler sie haben. Der Hub hält den laufenden Zustand als
 * Kennung mit Werten zwischen 0 und 1 (`core/beamer.py`) - stünde die
 * Liste dort ein zweites Mal, liefen die beiden auseinander.
 *
 * Alles hier ist rein und geprüft: die Szenenwahl, die Regler mit ihren
 * Vorgaben, die Matrix der Trapezkorrektur, das Ausblenden.
 */

export type BeamerTyp = 'fenster' | 'panorama';
export type Tonspur = 'wind' | 'feuer' | 'regen' | 'wasser' | 'meer';
export type Bildprofil = 'nacht' | 'warm' | 'kuehl' | 'party';
export type Kategorie = 'fenster' | 'kamin' | 'natur' | 'weltraum' | 'party' | 'eigene';
export type RahmenArt = 'kein' | 'gotik' | 'holz' | 'kamin' | 'bullauge';
export type PartikelArt =
  | 'kein'
  | 'schnee'
  | 'regen'
  | 'funken'
  | 'blasen'
  | 'schnuppen'
  | 'gluehwuermchen';

export const TONSPUREN: { key: Tonspur; label: string; icon: string }[] = [
  { key: 'wind', label: 'Wind', icon: 'cloud-outline' },
  { key: 'feuer', label: 'Kaminfeuer', icon: 'flame-outline' },
  { key: 'regen', label: 'Regen', icon: 'rainy-outline' },
  { key: 'wasser', label: 'Unterwasser', icon: 'water-outline' },
  { key: 'meer', label: 'Meeresrauschen', icon: 'boat-outline' },
];

export const KATEGORIEN: { key: Kategorie | 'alle'; label: string }[] = [
  { key: 'alle', label: 'Alle' },
  { key: 'fenster', label: 'Fenster' },
  { key: 'kamin', label: 'Kamin & Wärme' },
  { key: 'natur', label: 'Natur & Wasser' },
  { key: 'weltraum', label: 'Weltraum' },
  { key: 'party', label: 'Party & Audio' },
  { key: 'eigene', label: 'Eigene' },
];

export const RAHMEN: { key: RahmenArt; label: string }[] = [
  { key: 'kein', label: 'Ohne' },
  { key: 'gotik', label: 'Schlossfenster' },
  { key: 'holz', label: 'Holzfenster' },
  { key: 'kamin', label: 'Kamin' },
  { key: 'bullauge', label: 'Bullauge' },
];

export const PARTIKEL: { key: PartikelArt; label: string }[] = [
  { key: 'kein', label: 'Ohne' },
  { key: 'schnee', label: 'Schnee' },
  { key: 'regen', label: 'Regen' },
  { key: 'funken', label: 'Funken' },
  { key: 'blasen', label: 'Luftblasen' },
  { key: 'schnuppen', label: 'Sternschnuppen' },
  { key: 'gluehwuermchen', label: 'Glühwürmchen' },
];

export const BILDPROFILE: { key: Bildprofil; label: string; wofuer: string }[] = [
  { key: 'nacht', label: 'Nacht', wofuer: 'dunkle Szenen: weniger Helligkeit' },
  { key: 'warm', label: 'Warm', wofuer: 'Kaminfeuer: wärmere Farben' },
  { key: 'kuehl', label: 'Kühl', wofuer: 'Eis und Wasser: kühlere Farben' },
  { key: 'party', label: 'Party', wofuer: 'Visualizer: kräftige Farben' },
];

/** Ein Schieberegler einer Szene - sein Wert liegt immer zwischen 0 und 1. */
export interface Regler {
  key: string;
  label: string;
  standard: number;
}

export interface Szene {
  id: string;
  name: string;
  /** Eine Zeile für die Karte: was man sieht. */
  kurz: string;
  kategorie: Kategorie;
  /** Fenster an der Wand oder die ganze Wand - bestimmt die Eckpunkte. */
  typ: BeamerTyp;
  regler: Regler[];
  /** Welche Tonspuren die Szene von sich aus mitbringt. */
  ton: Partial<Record<Tonspur, number>>;
  /** Die Farbe des Raums dazu - für den Lichtabgleich. */
  licht: { farbe: string; helligkeit: number } | null;
  bild: Bildprofil | '';
  rahmen: RahmenArt;
  /** Ob der Rahmen von Anfang an zu sehen ist. */
  rahmenAn: boolean;
  /** Der Verlauf der Vorschaukarte. */
  farben: [string, string];
  icon: string;
}

/** Eine selbst gebaute Szene, wie der Hub sie speichert. */
export interface EigeneSzene {
  id: string;
  name: string;
  kategorie: string;
  /** `ton`: Das Video spielt seinen eigenen Ton (nur beim Video). */
  hintergrund: { art: 'szene' | 'bild' | 'video'; wert: string; ton?: boolean };
  rahmen: RahmenArt;
  partikel: PartikelArt;
  typ: BeamerTyp;
  licht: { farbe: string; helligkeit: number } | null;
  bild: Bildprofil | '';
}

export const SZENEN: Szene[] = [
  {
    id: 'schlossfenster',
    name: 'Gotisches Schlossfenster',
    kurz: 'Steingewölbe, Mond über Tannen, Schneesturm',
    kategorie: 'fenster',
    typ: 'fenster',
    regler: [
      { key: 'schnee', label: 'Schneedichte', standard: 0.7 },
      { key: 'wind', label: 'Wind', standard: 0.5 },
      { key: 'mond', label: 'Mondlicht', standard: 0.6 },
    ],
    ton: { wind: 0.6 },
    licht: { farbe: '#5b7fb5', helligkeit: 15 },
    bild: 'nacht',
    rahmen: 'gotik',
    rahmenAn: true,
    farben: ['#1b2740', '#4a5f86'],
    icon: 'snow-outline',
  },
  {
    id: 'alpenhuette',
    name: 'Alpenhütte bei Nacht',
    kurz: 'Holzfenster, verschneite Gipfel, Sternenhimmel',
    kategorie: 'fenster',
    typ: 'fenster',
    regler: [
      { key: 'schnee', label: 'Schneefall', standard: 0.3 },
      { key: 'sterne', label: 'Sterne', standard: 0.7 },
      { key: 'wind', label: 'Wind', standard: 0.2 },
    ],
    ton: { wind: 0.3, feuer: 0.2 },
    licht: { farbe: '#ffb066', helligkeit: 20 },
    bild: 'nacht',
    rahmen: 'holz',
    rahmenAn: true,
    farben: ['#12203a', '#6b4a2e'],
    icon: 'home-outline',
  },
  {
    id: 'kamin',
    name: 'Knisterndes Kaminfeuer',
    kurz: 'Steinkamin, Flammen, Funken, warmer Schein',
    kategorie: 'kamin',
    typ: 'fenster',
    regler: [
      { key: 'flammen', label: 'Flammenintensität', standard: 0.7 },
      { key: 'funken', label: 'Funkenflug', standard: 0.5 },
      { key: 'glut', label: 'Lichtschein', standard: 0.6 },
    ],
    ton: { feuer: 0.8 },
    licht: { farbe: '#ff8a3d', helligkeit: 35 },
    bild: 'warm',
    rahmen: 'kamin',
    rahmenAn: true,
    farben: ['#3a1408', '#e8691e'],
    icon: 'flame-outline',
  },
  {
    id: 'aquarium',
    name: 'Tiefsee-Aquarium',
    kurz: 'Korallenriff, Lichtstrahlen, Fische und Quallen',
    kategorie: 'natur',
    typ: 'panorama',
    regler: [
      { key: 'blasen', label: 'Blasendichte', standard: 0.5 },
      { key: 'stroemung', label: 'Strömung', standard: 0.4 },
      { key: 'fische', label: 'Fische', standard: 0.6 },
      { key: 'strahlen', label: 'Lichtstrahlen', standard: 0.6 },
    ],
    ton: { wasser: 0.7 },
    licht: { farbe: '#2a6cff', helligkeit: 20 },
    bild: 'kuehl',
    rahmen: 'bullauge',
    rahmenAn: false,
    farben: ['#03233f', '#1f8fa6'],
    icon: 'fish-outline',
  },
  {
    id: 'regenwald',
    name: 'Regenwald-Wasserfall',
    kurz: 'Dschungel im Gewitter, Regen, ferne Blitze',
    kategorie: 'natur',
    typ: 'panorama',
    regler: [
      { key: 'regen', label: 'Regen', standard: 0.7 },
      { key: 'blitze', label: 'Blitze', standard: 0.4 },
      { key: 'nebel', label: 'Gischt & Nebel', standard: 0.5 },
    ],
    ton: { regen: 0.7, wasser: 0.3 },
    licht: { farbe: '#3f8f6a', helligkeit: 15 },
    bild: 'nacht',
    rahmen: 'kein',
    rahmenAn: false,
    farben: ['#0b2a1c', '#3d7f5a'],
    icon: 'thunderstorm-outline',
  },
  {
    id: 'polarlicht',
    name: 'Polarlichter am Fjord',
    kurz: 'Tanzende Nordlichter über Bergen und Wasser',
    kategorie: 'weltraum',
    typ: 'panorama',
    regler: [
      { key: 'aurora', label: 'Leuchtkraft', standard: 0.7 },
      { key: 'tempo', label: 'Bewegung', standard: 0.4 },
      { key: 'sterne', label: 'Sterne', standard: 0.7 },
      { key: 'schnuppen', label: 'Sternschnuppen', standard: 0.3 },
    ],
    ton: { wind: 0.25 },
    licht: { farbe: '#2fd69a', helligkeit: 12 },
    bild: 'nacht',
    rahmen: 'kein',
    rahmenAn: false,
    farben: ['#041a2a', '#2fd69a'],
    icon: 'sparkles-outline',
  },
  {
    id: 'iss',
    name: 'ISS-Blick auf die Erde',
    kurz: 'Erdkrümmung, Städte bei Nacht, Polarlicht am Horizont',
    kategorie: 'weltraum',
    typ: 'panorama',
    regler: [
      { key: 'tempo', label: 'Umlauf', standard: 0.4 },
      { key: 'aurora', label: 'Polarlicht', standard: 0.6 },
      { key: 'sterne', label: 'Sterne', standard: 0.8 },
    ],
    ton: {},
    licht: { farbe: '#2f5fd6', helligkeit: 10 },
    bild: 'nacht',
    rahmen: 'bullauge',
    rahmenAn: false,
    farben: ['#020814', '#2f5fd6'],
    icon: 'planet-outline',
  },
  {
    id: 'synthwave',
    name: 'Retro-Synthwave',
    kurz: 'Neon-Raster, Sonne, Visualizer im Takt',
    kategorie: 'party',
    typ: 'panorama',
    regler: [
      { key: 'farbton', label: 'Farbton', standard: 0.85 },
      { key: 'tempo', label: 'Geschwindigkeit', standard: 0.5 },
      { key: 'puls', label: 'Ausschlag', standard: 0.6 },
      { key: 'raster', label: 'Raster', standard: 0.7 },
    ],
    ton: {},
    licht: { farbe: '#c13bff', helligkeit: 30 },
    bild: 'party',
    rahmen: 'kein',
    rahmenAn: false,
    farben: ['#2a0845', '#ff3d9a'],
    icon: 'musical-notes-outline',
  },
];

/** Die Regler einer selbst gebauten Szene: dieselben drei für alle. */
export const EIGENE_REGLER: Regler[] = [
  { key: 'dichte', label: 'Dichte', standard: 0.5 },
  { key: 'wind', label: 'Wind & Drift', standard: 0.3 },
  { key: 'tempo', label: 'Bewegung', standard: 0.4 },
];

export const EIGEN_PREFIX = 'eigen:';

// ── Szenen finden ──────────────────────────────────────────────────────

export function szeneVon(id: string): Szene | null {
  return SZENEN.find((szene) => szene.id === id) ?? null;
}

/** Aus einer eigenen Szene eine, die sich wie die eingebauten behandeln
 *  lässt (rein, testbar) - für Karte, Regler und Start. */
export function ausEigener(eigene: EigeneSzene): Szene {
  const vorlage = eigene.hintergrund.art === 'szene' ? szeneVon(eigene.hintergrund.wert) : null;
  return {
    id: `${EIGEN_PREFIX}${eigene.id}`,
    name: eigene.name,
    kurz:
      eigene.hintergrund.art === 'bild'
        ? 'Eigenes Bild'
        : eigene.hintergrund.art === 'video'
          ? youtubeKennung(eigene.hintergrund.wert)
            ? 'YouTube-Video'
            : 'Eigenes Video in Schleife'
          : `Nach «${vorlage?.name ?? 'Nachthimmel'}»`,
    kategorie: 'eigene',
    typ: eigene.typ,
    regler: EIGENE_REGLER,
    ton: {},
    licht: eigene.licht,
    bild: eigene.bild,
    rahmen: eigene.rahmen,
    rahmenAn: eigene.rahmen !== 'kein',
    farben: vorlage?.farben ?? ['#20262f', '#4a5f86'],
    icon: 'color-wand-outline',
  };
}

/** Die Karten einer Kategorie, die eigenen hinten (rein, testbar). */
export function szenenIn(kategorie: Kategorie | 'alle', eigene: EigeneSzene[] = []): Szene[] {
  const alle = [...SZENEN, ...eigene.map(ausEigener)];
  return kategorie === 'alle' ? alle : alle.filter((szene) => szene.kategorie === kategorie);
}

/** Die Werte aller Regler einer Szene: gesetzte, sonst die Vorgabe
 *  (rein, testbar). Fremde Schlüssel fallen heraus. */
export function reglerWerte(
  szene: Pick<Szene, 'regler'>,
  gesetzt: Record<string, number> | null | undefined
): Record<string, number> {
  const raus: Record<string, number> = {};
  for (const regler of szene.regler) {
    const wert = gesetzt?.[regler.key];
    raus[regler.key] =
      typeof wert === 'number' && Number.isFinite(wert)
        ? Math.max(0, Math.min(1, wert))
        : regler.standard;
  }
  return raus;
}

/** Was «Auf XGIMI starten» an den Hub schickt (rein, testbar). */
export function startAuftrag(
  szene: Szene,
  werte: Record<string, number> | null | undefined,
  eigene: EigeneSzene | null,
  mehr: { rahmen?: boolean; ton?: Partial<Record<Tonspur | 'laut', number>> } = {}
): Record<string, unknown> {
  return {
    szene: szene.id,
    typ: szene.typ,
    parameter: reglerWerte(szene, werte),
    rahmen: mehr.rahmen ?? szene.rahmenAn,
    bild: szene.bild,
    licht: szene.licht,
    eigene: eigene,
    ...(mehr.ton ? { ton: mehr.ton } : {}),
  };
}

// ── Echte Aufnahmen ────────────────────────────────────────────────────
//
// Gezeichnete Szenen sehen gezeichnet aus; echt sieht nur aus, was gefilmt
// ist. Jede Szene kann darum eine Aufnahme tragen - ein Video, das der Hub
// einmal lädt und der Beamer in Schleife spielt. Die gezeichnete Fassung
// bleibt der Ersatz, solange keine da ist.

/** Die Aufnahme einer Szene: eine geladene Datei (`medien:…`) oder eine
 *  Adresse, und ob ihr eigener Ton spielt. */
export interface Aufnahme {
  wert: string;
  ton: boolean;
}

/** Ist das ein stehendes Bild? Sonst gilt es als Video (rein, testbar).
 *  Eine Adresse ohne Endung ist im Zweifel ein Video - dafür ist das hier da. */
export function istStandbild(wert: string): boolean {
  return /\.(jpe?g|png|webp)(\?.*)?$/i.test(wert);
}

/**
 * Die Szene, wie sie mit ihrer Aufnahme startet (rein, testbar).
 *
 * Für den Hub und die Anzeige ist das eine «eigene Szene» mit einem Video
 * als Hintergrund - derselbe Weg wie im Baukasten, es braucht keinen
 * zweiten. Partikel gibt es keine: Über echtem Schneefall sieht gemalter
 * Schnee aus wie ein Fehler. Der Rahmen bleibt wählbar, ist aber
 * gezeichnet - darum bestimmt ihn die Person, nicht die Szene.
 */
export function mitAufnahme(szene: Szene, aufnahme: Aufnahme): EigeneSzene {
  const bild = istStandbild(aufnahme.wert);
  return {
    id: '',
    name: szene.name,
    kategorie: 'eigene',
    hintergrund: {
      art: bild ? 'bild' : 'video',
      wert: aufnahme.wert,
      ton: !bild && aufnahme.ton,
    },
    rahmen: szene.rahmen,
    partikel: 'kein',
    typ: szene.typ,
    licht: szene.licht,
    bild: szene.bild,
  };
}

// ── YouTube ────────────────────────────────────────────────────────────
//
// Die langen Stimmungsvideos - «4K Castle Snowfall Window Scene», zehn
// Stunden Kaminfeuer - liegen fast alle bei YouTube. Herunterladen lässt
// sich von dort nichts (keine Datei, und YouTube erlaubt es nicht); der
// erste Versuch endete darum mit einem Knopf, der scheinbar nichts tat.
// Was geht und erlaubt ist: der eingebettete Player. Die Anzeige legt ihn
// als unterste Ebene hin, wie ein Video - Rahmen und Partikel bleiben
// darüber.

/** Die Kennung eines YouTube-Videos aus seiner Adresse - oder null (rein, testbar). */
export function youtubeKennung(adresse: string): string | null {
  const treffer =
    /^(?:https?:\/\/)?(?:www\.|m\.|music\.)?(?:youtu\.be\/|youtube(?:-nocookie)?\.com\/(?:watch\?(?:[^#]*&)?v=|embed\/|shorts\/|live\/))([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])/.exec(
      (adresse || '').trim()
    );
  return treffer ? treffer[1] : null;
}

/**
 * Die Adresse des eingebetteten Players (rein, testbar).
 *
 * Immer stumm gestartet: Mit Ton beginnt ein Browser ohne Erlaubnis gar
 * nicht erst, und eine schwarze Wand ist schlimmer als eine stille. Den
 * Ton schaltet die Anzeige danach ein. `loop` braucht bei YouTube die
 * Kennung noch einmal als `playlist`, sonst spielt es einmal und bleibt
 * mit Vorschlägen stehen. `origin` verlangt YouTube, damit der Player
 * Meldungen (läuft, Fehler) zurückgibt.
 */
export function youtubeEinbettung(kennung: string, herkunft: string): string {
  const wahl = [
    'autoplay=1',
    'mute=1',
    'loop=1',
    `playlist=${kennung}`,
    'controls=0',
    'disablekb=1',
    'fs=0',
    'rel=0',
    'iv_load_policy=3',
    'playsinline=1',
    'enablejsapi=1',
    `origin=${encodeURIComponent(herkunft)}`,
  ];
  return `https://www.youtube-nocookie.com/embed/${kennung}?${wahl.join('&')}`;
}

/** Warum YouTube ein Video nicht spielt, in Worten (rein, testbar). */
export function youtubeFehlerText(code: number | null | undefined): string {
  if (code === 101 || code === 150 || code === 153) {
    return (
      'YouTube gibt dieses Video hier nicht frei. Meist erlaubt, wer es hochgeladen hat, das Abspielen ' +
      'nur auf youtube.com - dann hilft nur ein anderes Video.'
    );
  }
  if (code === 100) return 'Dieses YouTube-Video gibt es nicht mehr, oder es ist privat.';
  if (code === 2) return 'Diese YouTube-Adresse stimmt nicht - ist sie vollständig kopiert?';
  return 'YouTube spielt dieses Video hier nicht ab.';
}

// ── Was die Anzeige leistet ────────────────────────────────────────────
//
// «Die Qualität ist sehr schlecht, obwohl es 4K-Videos sind, und es lädt
// immer wieder.» Von aussen sieht man nicht, ob das am Video liegt, an der
// Leitung oder am Rechner im Beamer. Die Anzeige misst es und meldet es
// dem Hub; hier wird daraus ein Satz - und der Hinweis, was zu tun ist.

/** Was die Anzeige am Beamer über sich meldet (siehe `anzeige_stand_lesen` im Hub). */
export interface AnzeigeStand {
  breit: number;
  hoch: number;
  dichte: number;
  herkunft: string;
  schaerfe: number;
  film: {
    art: 'datei' | 'youtube';
    breit: number;
    hoch: number;
    bilder: number;
    verloren: number;
    stockt: number;
    guete: string;
    moeglich: string[];
  } | null;
}

const YOUTUBE_ZEILEN: Record<string, number> = {
  tiny: 144,
  small: 240,
  medium: 360,
  large: 480,
  hd720: 720,
  hd1080: 1080,
  hd1440: 1440,
  hd2160: 2160,
  highres: 4320,
};

/** YouTubes Namen für die Güte als Zeilenzahl - oder null (rein, testbar). */
export function youtubeZeilen(guete: string): number | null {
  return YOUTUBE_ZEILEN[guete] ?? null;
}

/** Liegt diese Adresse im eigenen Netz? (rein, testbar) */
export function imHeimnetz(herkunft: string): boolean {
  const host = herkunft.replace(/:\d+$/, '');
  return /^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|127\.|localhost$|\[?f[cd])/i.test(host) || host.endsWith('.local');
}

/**
 * Die Auskunft für die Karte oben im Reiter (rein, testbar).
 *
 * `zeile` sagt, was ist; `hinweise` sagen, was man tun kann - nur die, die
 * zu den Zahlen passen. Ein Beamer mit 1080 Zeilen zeigt von einem
 * 4K-Video ein Viertel der Bildpunkte, muss aber alle entschlüsseln: Das
 * ist der häufigste Grund für «schlecht und ruckelig».
 */
export function anzeigeAuskunft(stand: AnzeigeStand | null | undefined): { zeile: string; hinweise: string[] } | null {
  if (!stand || !stand.breit || !stand.hoch) return null;
  const bildBreit = Math.round(stand.breit * stand.dichte);
  const bildHoch = Math.round(stand.hoch * stand.dichte);
  const teile = [`Anzeige ${bildBreit} × ${bildHoch}`];
  const hinweise: string[] = [];
  const film = stand.film;

  if (bildHoch < 1000) {
    hinweise.push(
      `Der Browser am Beamer zeichnet nur ${bildBreit} × ${bildHoch} Bildpunkte. Das liegt an seiner ` +
        'Einstellung (Zoom oder Skalierung), nicht am Video - und mehr kommt so nicht an die Wand.'
    );
  }

  if (film?.art === 'datei' && film.hoch > 0) {
    teile.push(`Video ${film.breit} × ${film.hoch}`);
    const anteil = film.bilder > 200 ? film.verloren / film.bilder : 0;
    if (anteil >= 0.01) teile.push(`${Math.round(anteil * 100)} % der Bilder ausgelassen`);
    if (film.stockt > 0) teile.push(`${film.stockt}-mal gestockt`);
    if (film.hoch > bildHoch * 1.3) {
      hinweise.push(
        `Das Video hat mehr Bildpunkte, als die Anzeige zeigen kann (${bildBreit} × ${bildHoch}). Der Beamer ` +
          'muss trotzdem alle entschlüsseln. Dasselbe Video in 1080p sieht an der Wand gleich aus, lädt ' +
          'viermal schneller und läuft flüssiger.'
      );
    }
    if (anteil >= 0.08) {
      hinweise.push(
        'Der Rechner im Beamer kommt mit diesem Video nicht nach und lässt Bilder aus. Weniger Bildpunkte ' +
          '(1080p) oder MP4 mit H.264 statt HEVC oder AV1 helfen.'
      );
    }
    if (film.stockt >= 3) {
      hinweise.push(
        imHeimnetz(stand.herkunft)
          ? 'Das Video stockt beim Laden: Das WLAN am Beamer ist für diese Datei zu langsam. Ein kleineres Video (1080p) hilft.'
          : `Das Video stockt beim Laden, und der Beamer holt es über «${stand.herkunft}» - den Umweg über die ` +
              'Adresse von aussen. Unter «Beamer einrichten» bei «Adresse des Hubs, wie der Beamer ihn ' +
              'erreicht» die Adresse im Heimnetz eintragen (http://…:8123) und die Szene neu starten.'
      );
    }
  } else if (film?.art === 'youtube') {
    const zeilen = youtubeZeilen(film.guete);
    teile.push(zeilen ? `YouTube liefert ${zeilen}p` : 'YouTube');
    if (film.stockt > 0) teile.push(`${film.stockt}-mal nachgeladen`);
    const hoechste = Math.max(0, ...film.moeglich.map((g) => youtubeZeilen(g) ?? 0));
    if (zeilen && zeilen < 1080 && hoechste >= 1080) {
      hinweise.push(
        `YouTube liefert gerade nur ${zeilen}p, obwohl das Video mehr hätte. Das entscheidet YouTube nach ` +
          'Leitung und Gerät; erzwingen lässt es sich von hier nicht.'
      );
    }
    if (film.stockt >= 3) {
      hinweise.push(
        'YouTube lädt immer wieder nach: Leitung oder Rechner des Beamers kommen mit dem Strom nicht mit, ' +
          'und YouTube senkt dann die Güte.'
      );
    }
    if (hinweise.length > 0) {
      hinweise.push(
        'Verlässlich gut wird es nur mit einer Datei beim Hub (1080p, MP4): kein Strom aus dem Netz, keine ' +
          'Werbung, nahtlose Schleife.'
      );
    }
  }
  return { zeile: teile.join(' · '), hinweise };
}

/** So lange blendet das Ende einer Schleife in ihren Anfang über. */
export const BLENDE_SEKUNDEN = 1.5;

/**
 * Wie weit die Überblendung am Ende einer Schleife ist (rein, testbar).
 *
 * `null`: Dieses Video blendet nicht, es springt einfach an den Anfang -
 * weil seine Länge unbekannt ist (ein Strom) oder es so kurz ist, dass es
 * fast nur aus Überblendung bestünde. Sonst 0 vor dem Fenster und dann
 * 0 bis 1 über die letzten `blende` Sekunden.
 *
 * Der Sprung am Ende ist das, woran man eine Schleife erkennt: Die Flamme
 * steht plötzlich woanders. Überblendet sieht man ihn nicht.
 */
export function schleifenBlende(zeit: number, dauer: number, blende = BLENDE_SEKUNDEN): number | null {
  if (!Number.isFinite(dauer) || dauer < blende * 4) return null;
  return Math.max(0, Math.min(1, (zeit - (dauer - blende)) / blende));
}

/**
 * Warum ein Video nicht läuft, in Worten (rein, testbar).
 *
 * `code` ist der Fehlercode des Browsers (`MediaError.code`). Der häufigste
 * Fall ist 4 - und er hat zwei ganz verschiedene Ursachen, die für den
 * Browser gleich aussehen: Die Adresse zeigt auf eine Seite statt auf die
 * Datei, oder das Video steckt in einem Format, das er nicht kennt.
 */
export function filmFehlerText(code: number | null | undefined): string {
  if (code === 4) {
    return (
      'Unter dieser Adresse liegt kein Video, das der Browser abspielen kann. Entweder ist es die ' +
      'Adresse einer Seite statt der Datei, oder ein Format, das er nicht kennt (etwa HEVC vom ' +
      'iPhone). MP4 mit H.264 geht überall.'
    );
  }
  if (code === 3) return 'Das Video ist beschädigt oder in einem Format, das der Browser nicht entschlüsseln kann.';
  if (code === 2) return 'Das Video liess sich nicht laden - die Verbindung brach ab.';
  return 'Das Video lässt sich nicht abspielen.';
}

/** Der Stand eines Ladevorgangs, wie der Hub ihn meldet. */
export interface Ladestand {
  laeuft: boolean;
  adresse: string;
  bytes: number;
  gesamt: number;
  fehler: string;
  datei: string;
  /** Was gerade geschieht, wenn es keine Bytes zu zählen gibt (YouTube). */
  phase?: string;
}

/** Eine Dateigrösse zum Lesen (rein, testbar): «480 MB», «1,4 GB». */
export function groesseText(bytes: number): string {
  const mb = bytes / (1024 * 1024);
  if (mb >= 1000) return `${(mb / 1024).toFixed(1).replace('.', ',')} GB`;
  return `${Math.max(mb < 1 && bytes > 0 ? 1 : 0, Math.round(mb))} MB`;
}

/** Was unter dem Ladeknopf steht (rein, testbar). Leer: nichts zu sagen. */
export function ladeText(laden: Ladestand | null | undefined): string {
  if (!laden) return '';
  if (laden.laeuft) {
    if (laden.gesamt > 0) {
      const anteil = Math.min(100, Math.round((laden.bytes / laden.gesamt) * 100));
      return `Lädt … ${groesseText(laden.bytes)} von ${groesseText(laden.gesamt)} (${anteil} %)`;
    }
    if (laden.bytes > 0) return `Lädt … ${groesseText(laden.bytes)}`;
    // Beim Zuschneiden eines YouTube-Videos gibt es nichts zu zählen -
    // «Verbinde …» wäre nach drei Minuten gelogen.
    return laden.phase || 'Verbinde …';
  }
  if (laden.fehler) return laden.fehler;
  return laden.datei ? 'Geladen.' : '';
}

/** Die Tonspuren, die eine Szene mitbringt - alle anderen stumm
 *  (rein, testbar). Die Gesamtlautstärke bleibt, wie sie war. */
export function tonFuer(szene: Pick<Szene, 'ton'>, laut: number): Record<Tonspur | 'laut', number> {
  const raus = { laut } as Record<Tonspur | 'laut', number>;
  for (const spur of TONSPUREN) raus[spur.key] = szene.ton[spur.key] ?? 0;
  return raus;
}

// ── Der Zustand, wie ihn der Hub schickt ───────────────────────────────

export type Punkt = [number, number];
export type Ecken = [Punkt, Punkt, Punkt, Punkt];

export interface BeamerZustand {
  aktiv: boolean;
  szene: string;
  typ: BeamerTyp;
  parameter: Record<string, number>;
  helligkeit: number;
  schwarzwert: number;
  ton: Record<Tonspur | 'laut', number>;
  rahmen: boolean;
  bild: string;
  licht: { farbe: string; helligkeit: number } | null;
  eigene: EigeneSzene | null;
  kalibrieren: boolean;
  gestartet: number;
  schlaf: { bis: number; minuten: number } | null;
  ausblenden: { von: number; bis: number } | null;
  ecken: Ecken;
  version: number;
  /** Die Uhr des Hubs beim Senden (Sekunden) - die des Beamers geht gern falsch. */
  jetzt: number;
}

export interface BeamerEinstellungen {
  host: string;
  port: number;
  mac: string;
  /** Die Adresse eines Bluetooth-Weckers (ESP32), der den Beamer einschaltet. */
  weck_adresse?: string;
  /** Geht eines dieser Geräte an, stösst der Hub den Wecker an. */
  weck_geraete?: string[];
  browser: string;
  aktivitaet: string;
  adresse: string;
  /** Nur für die, die sie ändern dürfen. */
  film?: string[];
  /** ADB-Befehle, die der Hub schickt, sobald der geweckte Beamer läuft (etwa: auf HDMI). */
  nach_wecken?: string[];
  profile?: Record<Bildprofil, string[]>;
  licht_sync: boolean;
  lichter: string[];
  wachhund: boolean;
  schlaf_standby: boolean;
  ecken: Record<BeamerTyp, Ecken>;
  /** Welche Szene welche echte Aufnahme trägt. */
  aufnahmen?: Record<string, Aufnahme>;
}

export interface BeamerSicht {
  zustand: BeamerZustand;
  geraet: { lage: 'ruhe' | 'verbinde' | 'bereit' | 'fehler'; text: string };
  /** Warum das Raumlicht (noch) nicht zur Szene passt - leer, wenn es passt. */
  licht_text?: string;
  /** Was geschah, als zuletzt ein Gerät den Beamer wecken sollte. */
  weck_zuletzt?: { zeit: number; text: string } | null;
  einstellungen: BeamerEinstellungen;
  eingerichtet: boolean;
  eigene: EigeneSzene[];
  medien: { datei: string; bytes: number; video: boolean }[];
  laden?: Ladestand;
  /** Warum die Anzeige am Beamer ihr Video nicht abspielt - oder leer. */
  anzeige_fehler?: string;
  /** Was die Anzeige gerade leistet - null ohne verbundene Anzeige. */
  anzeige_stand?: AnzeigeStand | null;
  adresse: string | null;
  anzeigen: number;
  reset_offen: boolean;
  schlaf_wahl: number[];
}

export const ECKEN_STANDARD: Ecken = [
  [0, 0],
  [1, 0],
  [1, 1],
  [0, 1],
];

export const ECKEN_NAMEN = ['oben links', 'oben rechts', 'unten rechts', 'unten links'] as const;

// ── Trapezkorrektur ────────────────────────────────────────────────────

/**
 * Die Matrix, die das Bild auf vier Eckpunkte zieht (rein, testbar).
 *
 * `ecken` sind Anteile des Bildes (0…1), in der Reihenfolge oben links,
 * oben rechts, unten rechts, unten links; `w` und `h` die Grösse der
 * Fläche in Punkten. Das Ergebnis ist die Zeichenkette für CSS
 * `transform: matrix3d(…)` bei `transform-origin: 0 0`.
 *
 * Gerechnet wird die Projektion, die das Rechteck (0,0)-(w,h) auf das
 * Viereck abbildet - acht Unbekannte, vier Punktepaare. Statt ein
 * Gleichungssystem zu lösen, die geschlossene Form für das
 * Einheitsquadrat (Heckbert 1989), danach auf w und h gestreckt.
 *
 * Ein Viereck, das zu einer Linie zusammenfällt, hat keine Projektion:
 * dann gibt es `null`, und die Anzeige bleibt unverzerrt.
 */
export function matrix3d(ecken: Ecken, w: number, h: number): string | null {
  const [[x0, y0], [x1, y1], [x2, y2], [x3, y3]] = ecken.map(
    ([x, y]) => [x * w, y * h] as Punkt
  ) as Ecken;
  const dx1 = x1 - x2;
  const dx2 = x3 - x2;
  const dx3 = x0 - x1 + x2 - x3;
  const dy1 = y1 - y2;
  const dy2 = y3 - y2;
  const dy3 = y0 - y1 + y2 - y3;
  const det = dx1 * dy2 - dx2 * dy1;
  if (!Number.isFinite(det) || Math.abs(det) < 1e-9 || w <= 0 || h <= 0) return null;
  const g = (dx3 * dy2 - dx2 * dy3) / det;
  const hh = (dx1 * dy3 - dx3 * dy1) / det;
  const a = x1 - x0 + g * x1;
  const b = x3 - x0 + hh * x3;
  const c = x0;
  const d = y1 - y0 + g * y1;
  const e = y3 - y0 + hh * y3;
  const f = y0;
  // Vom Einheitsquadrat auf (w, h): die Eingänge durch w bzw. h teilen.
  const werte = [
    a / w, d / w, 0, g / w,
    b / h, e / h, 0, hh / h,
    0, 0, 1, 0,
    c, f, 0, 1,
  ];
  if (werte.some((wert) => !Number.isFinite(wert))) return null;
  // Zwölf gültige Stellen: Die beiden Perspektiv-Glieder sind winzig
  // (um 1e-5), und mit festen acht Nachkommastellen lag eine Ecke bei
  // 1920 Punkten Breite schon sichtbar daneben.
  return `matrix3d(${werte.map((wert) => Number(wert.toPrecision(12))).join(',')})`;
}

/** Wohin die Matrix einen Punkt des Bildes legt (rein, testbar) - für
 *  die Prüfung und für die Vorschau der Kalibrierung. */
export function projiziert(ecken: Ecken, w: number, h: number, x: number, y: number): Punkt | null {
  const text = matrix3d(ecken, w, h);
  if (!text) return null;
  const m = text
    .slice('matrix3d('.length, -1)
    .split(',')
    .map(Number);
  const nenner = m[3] * x + m[7] * y + m[15];
  return [(m[0] * x + m[4] * y + m[12]) / nenner, (m[1] * x + m[5] * y + m[13]) / nenner];
}

/** Sind das die unverzerrten Ecken? (rein, testbar) */
export function unverzerrt(ecken: Ecken): boolean {
  return ecken.every(
    ([x, y], i) =>
      Math.abs(x - ECKEN_STANDARD[i][0]) < 1e-4 && Math.abs(y - ECKEN_STANDARD[i][1]) < 1e-4
  );
}

/** Einen Eckpunkt verschieben, in Grenzen (rein, testbar). */
export function eckeVerschieben(ecken: Ecken, index: number, dx: number, dy: number): Ecken {
  const neu = ecken.map((punkt) => [...punkt] as Punkt) as Ecken;
  const grenze = (wert: number) => Math.max(-0.5, Math.min(1.5, Math.round(wert * 10000) / 10000));
  neu[index] = [grenze(neu[index][0] + dx), grenze(neu[index][1] + dy)];
  return neu;
}

// ── Ausblenden, Sleep-Timer ────────────────────────────────────────────

/** Wie hell Bild und Ton im Ausblenden noch sind: 1 bis 0 (rein, testbar). */
export function ausblendAnteil(
  jetzt: number,
  fenster: { von: number; bis: number } | null | undefined
): number {
  if (!fenster || fenster.bis <= fenster.von || jetzt <= fenster.von) return 1;
  if (jetzt >= fenster.bis) return 0;
  return 1 - (jetzt - fenster.von) / (fenster.bis - fenster.von);
}

/** «noch 27 min», «noch 40 s» (rein, testbar). */
export function schlafText(bis: number, jetzt: number): string {
  const rest = Math.max(0, Math.round(bis - jetzt));
  if (rest < 60) return `noch ${rest} s`;
  const minuten = Math.round(rest / 60);
  if (minuten < 60) return `noch ${minuten} min`;
  const stunden = Math.floor(minuten / 60);
  const uebrig = minuten % 60;
  return uebrig === 0 ? `noch ${stunden} h` : `noch ${stunden} h ${uebrig} min`;
}

// ── Die Anzeige ────────────────────────────────────────────────────────

/** Ist das die Adresse der Vollbild-Ansicht? (rein, testbar)
 *
 *  Der Pfad `/beamer-display` (so öffnet sie der Hub) oder das Fragment
 *  `#/beamer-display` - für einen Web-Server, der den Pfad nicht kennt
 *  (die Browser-Probe, `expo start --web`). */
export function istAnzeige(pfad: string, fragment: string): boolean {
  return /^\/beamer-display\/?$/.test(pfad) || /^#\/?beamer-display(?:[?&]|$)/.test(fragment);
}

/** Der Schlüssel der Anzeige aus dem Fragment (rein, testbar): `#key=…`
 *  oder `#/beamer-display?key=…`. */
export function anzeigeSchluessel(fragment: string): string | null {
  const treffer = /[#?&]key=([A-Za-z0-9_-]+)/.exec(fragment);
  return treffer ? treffer[1] : null;
}

/** Wo eine Mediendatei einer eigenen Szene liegt (rein, testbar):
 *  hochgeladene beim Hub (mit dem Schlüssel der Anzeige), alles andere
 *  ist schon eine Adresse. */
export function medienAdresse(wert: string, hub: string, schluessel: string): string {
  if (!wert.startsWith('medien:')) return wert;
  return `${hub.replace(/\/$/, '')}/api/beamer/medien/${encodeURIComponent(
    wert.slice('medien:'.length)
  )}?key=${encodeURIComponent(schluessel)}`;
}

/** Ein Bild so legen, dass es die Fläche füllt (rein, testbar): Ausschnitt
 *  aus der Quelle `[sx, sy, sw, sh]`. `zoom` ≥ 1 und `versatz` (-1…1)
 *  bewegen den Ausschnitt - damit ein stehendes Bild langsam wandert. */
export function fuellen(
  quelleW: number,
  quelleH: number,
  zielW: number,
  zielH: number,
  zoom = 1,
  versatzX = 0,
  versatzY = 0
): [number, number, number, number] {
  if (quelleW <= 0 || quelleH <= 0 || zielW <= 0 || zielH <= 0) return [0, 0, 0, 0];
  const zielVerhaeltnis = zielW / zielH;
  let sw = quelleW;
  let sh = quelleW / zielVerhaeltnis;
  if (sh > quelleH) {
    sh = quelleH;
    sw = quelleH * zielVerhaeltnis;
  }
  sw /= Math.max(1, zoom);
  sh /= Math.max(1, zoom);
  const freiX = quelleW - sw;
  const freiY = quelleH - sh;
  const sx = (freiX / 2) * (1 + Math.max(-1, Math.min(1, versatzX)));
  const sy = (freiY / 2) * (1 + Math.max(-1, Math.min(1, versatzY)));
  return [sx, sy, sw, sh];
}

/** Wie der Beamer zu HDMI-CEC steht: an, aus - oder nie gestellt (`null`). */
export interface CecStand {
  steuerung: boolean | null;
  einschalten: boolean | null;
  ausschalten: boolean | null;
}

/**
 * Die drei CEC-Schalter des Beamers als lesbare Zeilen (rein, testbar).
 *
 * Der Anlass: «Wenn ich die PlayStation einschalte, schaltet sich der
 * Beamer nicht ein.» Übers Netz geht das nicht, über das HDMI-Kabel
 * schon - wenn der Beamer darauf hört. Ob er hört, las man bisher nur in
 * seinem Menü ab; hier steht, was er dem Hub antwortet.
 */
export function cecZeilen(stand: CecStand): { label: string; wert: string; gut: boolean | null }[] {
  // `null` heisst «nie gestellt», nicht «gibt es nicht»: Dann gilt die
  // Vorgabe des Beamers. Die erste Fassung schrieb «kennt der Beamer
  // nicht» - am Halo+ im Haus stand genau der wichtige Schalter so da.
  const wort = (wert: boolean | null) => (wert === null ? 'nicht gestellt (Vorgabe gilt)' : wert ? 'an' : 'aus');
  return [
    { label: 'HDMI-Steuerung (CEC)', wert: wort(stand.steuerung), gut: stand.steuerung },
    {
      label: 'Geht mit an, wenn eine Quelle einschaltet',
      wert: wort(stand.einschalten),
      // Nicht gestellt ist kein Mangel - nur nichts, worauf man sich verlässt.
      gut: stand.einschalten === false ? false : stand.einschalten,
    },
    // Weder gut noch schlecht: Dass der Beamer die PlayStation mit
    // ausschaltet, ist Geschmackssache - der Hub stellt es nicht um.
    { label: 'Schaltet die Quellen mit aus', wert: wort(stand.ausschalten), gut: null },
  ];
}

/** Was der Beamer selbst über sein HDMI-CEC sagt. */
export interface CecKabel {
  /** Geht er mit an? So, wie er es selbst führt - oder unbekannt. */
  auto_wecken: boolean | null;
  /** Die Geräte, die sich über das Kabel bei ihm gemeldet haben. */
  geraete: string[];
  /** Der rohe Ausschnitt, falls nichts erkannt wurde. */
  zeilen: string[];
}

/**
 * Was am HDMI-Kabel beim Beamer ankommt, in einem Satz (rein, testbar).
 *
 * Die Schalter sagen, ob der Beamer hören würde. Ob überhaupt etwas zu
 * hören ist, sagt diese Liste: PlayStation und Switch hängen an der Hue
 * Sync Box, und nur was die Box durchreicht, erreicht den Beamer.
 */
export function cecKabelSatz(kabel: CecKabel | undefined): string {
  if (!kabel || (kabel.geraete.length === 0 && kabel.zeilen.length === 0)) {
    return 'Welche Geräte er am Kabel sieht, gibt dieser Beamer nicht preis.';
  }
  if (kabel.geraete.length === 0) {
    return (
      'Über das HDMI-Kabel hat sich beim Beamer kein Gerät gemeldet. Läuft die PlayStation gerade, ' +
      'reicht die Sync Box das Signal nicht durch - dann kann sie den Beamer über dieses Kabel nicht wecken.'
    );
  }
  return `Über das HDMI-Kabel gemeldet: ${kabel.geraete.join(', ')}. Das Signal kommt also beim Beamer an.`;
}

/**
 * Welche Geräte den Beamer mit einschalten können (rein, testbar).
 *
 * Über das HDMI-Kabel weckt die PlayStation den Halo+ nicht - im Haus
 * ausprobiert. Also sieht der Hub zu, und dafür muss er das Gerät
 * überhaupt angehen sehen: Das sind die Abspieler (Konsole, Fernseher).
 * Die PlayStation steht zuoberst, um sie ging es. Die Switch fehlt mit
 * Absicht: Nintendo sagt dem Hub nicht, wann sie läuft.
 */
export function weckQuellen<T extends { id: string; name: string; kind: string; integration?: string }>(
  entities: T[]
): T[] {
  const rang = (entity: T) => (entity.integration === 'playstation' ? 0 : 1);
  return entities
    .filter((entity) => entity.kind === 'media_player')
    .sort((a, b) => rang(a) - rang(b) || a.name.localeCompare(b.name, 'de'));
}

/** Der Satz über die Liste: wie viele gewählt sind, und was noch fehlt (rein, testbar). */
export function weckQuellenSatz(gewaehlt: number, hatWecker: boolean): string {
  if (gewaehlt === 0) return 'Kein Gerät gewählt - der Beamer geht nur an, wenn du ihn einschaltest.';
  if (!hatWecker) {
    return 'Gewählt, aber es fehlt der Bluetooth-Wecker (oben, «Verbindung») - ohne ihn kann der Hub den Beamer nicht einschalten.';
  }
  return gewaehlt === 1
    ? 'Geht dieses Gerät an, weckt der Hub den Beamer.'
    : 'Geht eines dieser Geräte an, weckt der Hub den Beamer.';
}
