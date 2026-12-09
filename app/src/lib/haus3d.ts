/**
 * Das 3D-Haus (Punkt 782 der Werkbank) - die entscheidbare Hälfte.
 *
 * Der Hub liefert unter `/haus3d/` eine fremde Oberfläche aus (NeonPlan
 * 3D) und beantwortet ihre Fragen. Die App zeichnet davon nichts selbst;
 * sie entscheidet nur, **wie man hinkommt**:
 *
 * - Im Browser liegt die Web-Fassung meist beim Hub selbst. Dann steht
 *   das Haus als Rahmen im Reiter - die Seite liest die Anmeldung der
 *   App aus demselben Speicher, übergeben wird nichts.
 * - Auf iPhone und iPad gibt es keinen Rahmen (ein WebView wäre ein
 *   natives Modul und kostete einen neuen Build). Dort öffnet die App
 *   die Seite im Browser und gibt den Zugang im Fragment mit.
 *
 * Alles hier ist ohne React und rein, damit ein Test es nachhalten kann:
 * wer das Haus wo sieht, welche Adresse hinausgeht, wie hoch der Rahmen
 * wird, was aus der Antwort des Hubs folgt. Die eine Ausnahme ist die
 * Frage an den Hub selbst (`hausFragen`) - ihre Leitung kommt von aussen,
 * und so ist auch sie ohne Netz prüfbar.
 */
import type { HubSettings } from '../api/types';
import type { ConnectionStatus } from '../hooks/useHub';

import type { Section } from './bereiche';
import { zugangFragment } from './zugangslink';

/** Unter diesem Pfad liefert der Hub die Seite aus (api/routes/haus3d.py).
 *  Mit dem Schrägstrich am Ende: Die Seite lädt ihre Teile relativ dazu. */
export const HAUS_PFAD = '/haus3d/';

/** Daran sieht die App, ob der Hub das 3D-Haus schon kennt - und ob
 *  diese Person hineindarf. */
export const HAUS_STAND = '/api/haus3d/stand';

/** Wo das 3D-Haus steht: als Reiter in der Leiste, als Punkt in den
 *  Einstellungen - oder gar nicht. */
export type HausOrt = 'reiter' | 'punkt' | null;

/**
 * Gibt es das 3D-Haus für diese Person an diesem Gerät überhaupt - ob sie
 * es nun sehen will oder nicht? (rein, testbar)
 *
 * Zwei Absagen, und beide kommen nicht von der Person selbst:
 *
 * - **Gäste: nein.** Der Hub lehnt sie ohnehin ab (403); ein Reiter,
 *   hinter dem nur die Absage steht, wäre ein Knopf für nichts.
 * - **Kindermodus: nein.** Das Tablet im Kinderzimmer zeigt die
 *   Kinderseite und sonst nichts vom Haus - auch nicht als Modell.
 *
 * Eigens gefragt, weil die Schalter in den Einstellungen daran hängen
 * und nicht an `hausOrt`: «3D-Haus anzeigen» muss gerade dann dastehen,
 * wenn das Haus ausgeblendet ist - sonst bekäme man es nie zurück. Wem
 * es das Haus aber gar nicht gibt, dem wird auch kein Schalter dafür
 * angeboten.
 */
export function hausGibtEs(lage: { gast: boolean; kindPanel: boolean }): boolean {
  return !lage.gast && !lage.kindPanel;
}

/**
 * Wo steht das 3D-Haus für diese Person an diesem Gerät? (rein, testbar)
 *
 * Drei Antworten, und die Reihenfolge der Fragen zählt:
 *
 * - **Wem es das Haus nicht gibt: nirgends** - Gäste und der Kindermodus,
 *   siehe `hausGibtEs`.
 * - **Wer es ausgeblendet hat: nirgends.** «3D-Haus anzeigen» in den
 *   Einstellungen, je Person beim Hub (`haus3dAus` in hooks/usePrefs.ts):
 *   Nicht jeder im Haus will den Würfel in der Leiste. Das ist eine Frage
 *   der Anzeige und kein Recht - der Hub sperrt dabei nichts, und wer die
 *   Adresse kennt, kommt weiter hinein.
 * - **Reiter nur, wo die senkrechte Leiste steht.** Die untere Leiste des
 *   iPhones hat mit acht Einträgen schon keinen Platz mehr: Ein neunter
 *   liesse je Eintrag 41 Punkte, und sie kürzt still, statt überzulaufen -
 *   aufgefallen wäre es erst am Gerät. Dort ist das Haus ein Punkt in den
 *   Einstellungen, der denselben Bildschirm öffnet.
 */
export function hausOrt(lage: {
  /** Ist die Person ein Gast? */
  gast: boolean;
  /** Läuft das Gerät im Kindermodus? */
  kindPanel: boolean;
  /** Steht die senkrechte Leiste (Breite ab `breakpoints.rail`)? */
  leiste: boolean;
  /** Hat die Person das 3D-Haus für sich ausgeblendet? Ohne Angabe
   *  nein - die Vorgabe ist sichtbar. */
  ausgeblendet?: boolean;
}): HausOrt {
  if (!hausGibtEs(lage) || lage.ausgeblendet) return null;
  return lage.leiste ? 'reiter' : 'punkt';
}

/**
 * Steht das 3D-Haus an diesem Gerät in der App selbst? (rein, testbar)
 *
 * Nur im Browser, und nur wenn die Web-Fassung vom Hub selbst kommt: Dann
 * steht das Haus als Rahmen im Reiter (screens/Haus3dScreen.web.tsx).
 * Überall sonst - iPhone und iPad, oder eine Web-Fassung von fremder
 * Herkunft - steht dort eine Karte mit einem Knopf, der das Haus anderswo
 * öffnet.
 *
 * Die Plattform kommt als Eingabe und wird nicht hier gelesen: So steht
 * die Regel einmal, und ein Test kann beide Seiten fragen. Davon hängt
 * ab, ob «Mit dem 3D-Haus öffnen» angeboten wird und ob ein gespeicherter
 * Wert wirkt - ein Tablet, das beim Öffnen eine Karte «im Browser öffnen»
 * zeigte statt des Hauses, hätte nichts gewonnen.
 */
export function hausImRahmen(
  plattform: string,
  url: string | null | undefined,
  herkunft: string | null | undefined
): boolean {
  return plattform === 'web' && gleicheHerkunft(url, herkunft);
}

/**
 * Wohin dieses Gerät heimkehrt (rein, testbar).
 *
 * «Daheim» ist der Abschnitt, in dem die App aufmacht, zu dem das
 * Wandpanel nach drei Minuten ohne Berührung zurückkehrt
 * (lib/rueckkehr.ts) und auf den ausweicht, wer im 3D-Haus steht, das es
 * für ihn nicht gibt (`hausAusweg`). Dreimal dieselbe Frage - stünde sie
 * an drei Stellen, liefen die Antworten auseinander.
 *
 * - **Kindermodus: die Familie.** Die Startseite gibt es auf dem Tablet
 *   im Kinderzimmer gar nicht.
 * - **«Mit dem 3D-Haus öffnen»: das 3D-Haus** (`hausStart` in den
 *   Einstellungen dieses Geräts, api/types.ts). Gedacht fürs Wandtablet
 *   im Flur, das das Haus zeigen soll statt der Kacheln. Aber nur, wo das
 *   Haus in der App selbst steht (`hausImRahmen`) und wo es die Person
 *   auch hat (`hausOrt`): Der Schalter gehört dem Gerät, das Haus der
 *   Person - meldet sich am Tablet ein Gast an oder hat jemand das Haus
 *   für sich ausgeblendet, gilt für ihn die Startseite.
 * - **Sonst: die Startseite**, wie immer schon.
 */
export function hausHeimat(lage: {
  /** «Mit dem 3D-Haus öffnen» ist an diesem Gerät eingeschaltet. */
  hausStart: boolean;
  /** Steht das Haus hier in der App selbst (`hausImRahmen`)? */
  imRahmen: boolean;
  /** Wo das Haus für diese Person steht (`hausOrt`) - `null`: gar nicht. */
  ort: HausOrt;
  /** Läuft das Gerät im Kindermodus? */
  kindPanel: boolean;
}): Section {
  if (lage.kindPanel) return 'family';
  if (lage.hausStart && lage.imRahmen && lage.ort !== null) return 'haus3d';
  return 'start';
}

/** Ob «Mit dem 3D-Haus öffnen» zur Wahl steht: frei, ausgegraut (das
 *  Haus ist ausgeblendet) - oder gar nicht. */
export type HausStartAngebot = 'frei' | 'ausgeblendet' | null;

/** Der Satz unter dem ausgegrauten Schalter - er nennt den anderen
 *  Schalter beim Namen, damit man weiss, wo es wieder aufgeht. */
export const HAUS_START_AUSGEBLENDET =
  'Das 3D-Haus ist für dich ausgeblendet - dieses Gerät öffnet deshalb auf der Startseite. ' +
  'Unter «Kacheln» lässt es sich mit «3D-Haus anzeigen» wieder einblenden.';

/**
 * Wird «Mit dem 3D-Haus öffnen» an diesem Gerät angeboten? (rein, testbar)
 *
 * - **Gar nicht**, wo das Haus nicht in der App selbst steht (iPhone und
 *   iPad zeigen nur die Karte, die den Browser öffnet), und für wen es
 *   das Haus nicht gibt (Gast, Kindermodus). Ein Schalter, der dort
 *   nichts bewirkt, wäre eine Frage ohne Antwort.
 * - **Ausgegraut**, wenn die Person das Haus für sich ausgeblendet hat:
 *   Der Schalter gehört dem Gerät und bleibt, wie er ist - aber er wirkt
 *   für sie nicht (`hausHeimat`), und das soll dastehen, statt dass er
 *   kommentarlos verschwindet oder scheinbar nichts tut.
 */
export function hausStartAngebot(lage: {
  imRahmen: boolean;
  gast: boolean;
  kindPanel: boolean;
  ausgeblendet: boolean;
}): HausStartAngebot {
  if (!lage.imRahmen || !hausGibtEs(lage)) return null;
  return lage.ausgeblendet ? 'ausgeblendet' : 'frei';
}

/**
 * Wohin das Wandpanel nach drei Minuten ohne Berührung zurückkehrt - als
 * Wort für den Hinweis am Schalter «Wandpanel-Modus» (rein, testbar).
 *
 * Der Hinweis sagte «kehrt zur Startseite zurück», ohne Ausnahme - und
 * stand auf derselben Karte wie «Mit dem 3D-Haus öffnen», das genau das
 * ändert. Zwei Sätze untereinander, die sich widersprachen. Es gilt
 * dieselbe Bedingung wie in `hausHeimat`: eingeschaltet, und das Haus
 * steht hier zur Wahl (`'frei'`) - ausgegraut heisst, dass die Person es
 * ausgeblendet hat und das Panel auf der Startseite bleibt.
 */
export function panelHeimkehrWort(hausStart: boolean, angebot: HausStartAngebot): string {
  return hausStart && angebot === 'frei' ? 'zum 3D-Haus' : 'zur Startseite';
}

/**
 * Wohin die App ausweicht, wenn sie im 3D-Haus steht, das es für diese
 * Person an diesem Gerät gar nicht gibt (rein, testbar). `null` heisst:
 * bleiben.
 *
 * Kein Reiter und kein Punkt heisst nicht, dass niemand hineinkommt:
 * «Da weitermachen, wo man war» (lib/wiederaufnahme.ts) merkt sich den
 * Abschnitt am Gerät, nicht an der Person. Meldet sich nach dem Besitzer
 * ein Gast an, öffnete die App wieder im 3D-Haus - mit dem Rahmen, in dem
 * nur die Absage des Hubs steht, und einer Leiste, in der nichts gewählt
 * ist. An der Probe im Browser aufgefallen. Dazu kommt, dass die App
 * beim Start die Person von gestern aus dem Zwischenspeicher zeigt, bis
 * der Hub die heutige nennt: Entscheiden lässt sich das erst, wenn die
 * Antwort da ist, also nicht beim Wiederaufnehmen selbst. Dasselbe gilt
 * für «Mit dem 3D-Haus öffnen»: Das Gerät macht im Haus auf, bevor es
 * weiss, ob die Person es ausgeblendet hat.
 *
 * Dorthin, wo dieses Gerät daheim ist (`hausHeimat`) - im Kindermodus
 * also zur Familie, sonst auf die Startseite. Ins Haus zurück schickt
 * das nie: Gefragt wird hier nur, wenn es das Haus nicht gibt, und dann
 * ist es auch nicht die Heimat.
 */
export function hausAusweg(
  section: Section,
  ort: HausOrt,
  kindPanel: boolean
): Section | null {
  if (section !== 'haus3d' || ort !== null) return null;
  // Ohne Haus zählt der Schalter am Gerät nicht - deshalb muss er hier
  // gar nicht erst gefragt werden.
  return hausHeimat({ hausStart: false, imRahmen: false, ort, kindPanel });
}

/**
 * Darf der Rahmen um das 3D-Haus stehen? (rein, testbar)
 *
 * Eine Sperrklinke: `bisher` ist die Antwort von eben, `verbindung` das,
 * was die App gerade über ihre eigene Leitung zum Hub weiss
 * (hooks/useHub.ts).
 *
 * - **Erst wenn die Leitung steht.** Bis dahin zeigt die App die Person
 *   aus dem Zwischenspeicher - also die von vorhin. Meldet sich nach dem
 *   Besitzer ein Gast oder ein Kind mit eigener Ansicht an, hing der
 *   Rahmen sonst für den Augenblick bis zur Antwort des Hubs im Fenster
 *   und rief dort schon die Seite ab: an der Probe im Browser gezählt,
 *   eine Anfrage an `/haus3d/` für jemanden, der das Haus gar nicht
 *   hat. Wer da ist, sagt erst der Hub - und der Rahmen ist anders als
 *   eine Kachel aus dem Zwischenspeicher kein Bild von gestern, sondern
 *   eine Seite, die sofort anklopft.
 * - **Und erst wenn die persönlichen Einstellungen da sind** (`bekannt`).
 *   Ob jemand das Haus für sich ausgeblendet hat, steht beim Hub
 *   (`haus3dAus`) und kommt einen Abruf nach der Leitung. Ein Gerät mit
 *   «Mit dem 3D-Haus öffnen» macht im Haus auf, bevor es das weiss - für
 *   den, der es ausgeblendet hat, lüde der Rahmen sonst in diesem
 *   Augenblick die ganze Seite, nur um gleich wieder zu verschwinden.
 *   Ohne Angabe gilt «bekannt»: Wo niemand fragt, wartet auch nichts.
 * - **Steht er, bleibt er - auch wenn die Leitung abreisst.** Die Seite
 *   im Rahmen hat ihre eigene Leitung und sagt selbst, wenn der Hub weg
 *   ist. Hinge der Rahmen an der Leitung der App, lüde er bei jedem
 *   Wackler im WLAN neu, und weg wäre, was jemand gerade gezeichnet und
 *   noch nicht gespeichert hat. Das gilt auch für die Pause (Punkt 624):
 *   Die zeigt die Seite selbst.
 * - **Abgemeldet: weg.** Der Hub hat das Token abgewiesen (Punkt 579).
 *   Im Rahmen stünde dann nur noch die Absage der Seite, unter dem
 *   Balken «Dieses Gerät wurde abgemeldet», der dasselbe schon sagt -
 *   und jeder Besuch des Reiters klopfte mit dem toten Token neu an.
 * - **Ohne Leitung kommt er gar nicht erst.** Ist der Hub nicht zu
 *   erreichen, lädt auch seine Seite nicht, und im Rahmen stünde die
 *   Fehlerseite des Browsers.
 */
export function rahmenFrei(
  bisher: boolean,
  verbindung: ConnectionStatus,
  bekannt: boolean = true
): boolean {
  if (verbindung === 'signed_out') return false;
  if (verbindung === 'connected' && bekannt) return true;
  return bisher;
}

/**
 * Was im Reiter steht, solange der Rahmen nicht stehen darf (rein,
 * testbar) - siehe `rahmenFrei`.
 *
 * Ein leerer Abschnitt sähe nach einem Fehler der App aus. Der Satz
 * sagt, worauf gewartet wird; was zu tun ist, steht schon im Balken
 * darüber («Neu anmelden», «Keine Verbindung»).
 */
export function rahmenWarteSatz(verbindung: ConnectionStatus): string {
  if (verbindung === 'signed_out') {
    return 'Dieses Gerät ist abgemeldet. Nach der Anmeldung steht das 3D-Haus wieder hier.';
  }
  if (verbindung === 'paused') {
    return 'Dein Zugang ist gerade geschlossen. Das 3D-Haus steht wieder hier, sobald er aufgeht.';
  }
  if (verbindung === 'disconnected') {
    return 'Keine Verbindung zum Hub. Das 3D-Haus kommt von dort - es erscheint, sobald sie wieder steht.';
  }
  return 'Verbinde mit dem Hub …';
}

/** Wer da war und wo: die Lage, nach der das Haus im Rahmen stehen
 *  bleibt oder nicht (`hausBesucht`, `rahmenBleibt`). */
export interface RahmenLage {
  /** Steht das Haus an diesem Gerät als Rahmen in der App (`hausImRahmen`)? */
  imRahmen: boolean;
  /** Wo das Haus für diese Person steht (`hausOrt`) - `null`: gar nicht. */
  ort: HausOrt;
  /** Ist der Reiter «3D-Haus» gerade offen? */
  aktiv: boolean;
  /** Mit welchem Zugang ist das Gerät angemeldet? */
  token: string;
}

/**
 * Wer hat das 3D-Haus in diesem Rahmen schon besucht? (rein, testbar)
 *
 * `bisher` ist der Zugang, mit dem der Reiter zuletzt offen war (`null`:
 * noch nie, oder seither nicht mehr gültig). Zurück kommt der Stand
 * danach - die App merkt ihn sich als Zustand.
 *
 * - **Offen: dieser Zugang hat es besucht.**
 * - **Der Zugang wechselt: niemand hat es besucht.** Ein Benutzerwechsel
 *   am Wandtablet oder eine neue Anmeldung fängt von vorn an - auf den
 *   Besuch der Person davor darf sich die nächste nicht berufen, sonst
 *   lüde der Rahmen für sie im Hintergrund, ohne dass sie je im Haus war.
 * - **Das Haus gibt es hier nicht mehr: vergessen.** Ausgeblendet, Gast,
 *   Kindermodus - dann bleibt auch kein Rahmen stehen.
 */
export function hausBesucht(
  bisher: string | null,
  lage: RahmenLage
): string | null {
  if (!lage.imRahmen || lage.ort === null) return null;
  if (lage.aktiv) return lage.token;
  return bisher === lage.token ? bisher : null;
}

/**
 * Bleibt der Rahmen um das 3D-Haus stehen, auch wenn man den Reiter
 * verlässt? (rein, testbar) Ja - nach dem ersten Besuch, solange es das
 * Haus für diese Person gibt.
 *
 * Der Fall (Punkt 782, Gegenprüfung): Die Oberfläche im Rahmen speichert
 * nicht, was man tut, sondern erst 700 ms danach, und einen Namen erst,
 * wenn man das Feld verlässt. Wer mitten darin den Reiter wechselte, hängte
 * ihr den Rahmen unter den Händen aus - die Änderung ging weg, ohne Hinweis
 * und ohne Entwurf im Browser. Ausgehängt wird er erst, wenn sich der
 * Zugang ändert, das Haus für diese Person wegfällt oder das Gerät
 * abgemeldet wird (`rahmenFrei`). Bis dahin liegt er verborgen unter dem
 * Reiter und macht fertig, was er angefangen hat.
 *
 * Gewonnen ist dabei nebenbei, dass das Haus beim Zurückkommen steht, wie
 * man es verlassen hat, statt neu zu laden.
 *
 * Erst nach dem ersten Besuch, nicht schon beim Öffnen der App: Wer das
 * Haus nie ansieht, soll nicht eine ganze 3D-Seite im Hintergrund tragen.
 * Und nie auf der Karte (iPhone, iPad, fremde Herkunft): Sie lädt nichts.
 */
export function rahmenBleibt(bisher: string | null, lage: RahmenLage): boolean {
  if (!lage.imRahmen || lage.ort === null) return false;
  return lage.aktiv || bisher === lage.token;
}

/** Das Wenige, was am Fokus gebraucht wird - ein Dokument oder ein
 *  Schattenbaum (`document`, `shadowRoot`). */
export interface FokusWurzel {
  activeElement: FokusKnoten | null;
}

/** Ein Element, auf dem der Fokus liegen kann. */
export interface FokusKnoten {
  shadowRoot?: FokusWurzel | null;
  blur?: () => void;
}

/**
 * Wo liegt der Fokus tatsächlich - durch alle Schattenbäume hindurch?
 * (rein, testbar)
 *
 * `document.activeElement` nennt bei einer Oberfläche aus Webkomponenten
 * nur die äusserste Hülle (das Panel), nie das Feld darin: Es hat jeder
 * Schattenbaum seinen eigenen. Wer ein Feld verlassen will, muss bis zu
 * dem gehen, das den Fokus wirklich hält.
 */
export function innersterFokus(wurzel: FokusWurzel | null | undefined): FokusKnoten | null {
  let knoten = wurzel?.activeElement ?? null;
  // Die Grenze ist nur ein Gürtel: Schattenbäume sind nicht beliebig tief
  // geschachtelt, und eine Schleife wäre hier ein eingefrorener Reiter.
  for (let tiefe = 0; knoten && tiefe < 32; tiefe += 1) {
    const innen: FokusKnoten | null = knoten.shadowRoot?.activeElement ?? null;
    if (!innen) return knoten;
    knoten = innen;
  }
  return knoten;
}

/** Die Hub-Adresse ohne Schrägstriche am Ende - die Einstellungen führen
 *  sie zwar so, aber wer sie von Hand eintippt, hängt gern einen an. */
function ohneSchraegstrich(url: string | null | undefined): string {
  return String(url ?? '').trim().replace(/\/+$/, '');
}

/** Die Adresse der Seite des Hubs, ohne Fragment: die Hub-Adresse **samt
 *  ihrem Pfad** plus `HAUS_PFAD`. Eine Stelle für beides, den Knopf und den
 *  Rahmen - die zwei dürfen nicht auseinanderlaufen. */
function hausSeite(url: string | null | undefined): string {
  return `${ohneSchraegstrich(url)}${HAUS_PFAD}`;
}

/**
 * Die Adresse, unter der der Browser das 3D-Haus öffnet (rein, testbar).
 *
 * Der Zugang reist im Fragment (`#zugang=…`, lib/zugangslink.ts) und nie
 * als `?token=`: Eine Abfrage steht in der Anfrage an den Hub und damit
 * in seinem Protokoll, das Fragment verlässt den Browser nicht. Die Seite
 * nimmt es und tilgt es sofort aus der Adresszeile.
 *
 * Der Name bleibt daheim: Die Seite liest nur das Token, und was sie
 * nicht braucht, gehört nicht in eine Adresse.
 *
 * Ohne Token kein Fragment - der Leser verwürfe es ohnehin, und die
 * Seite versucht es dann von sich aus ohne (ein Hub ohne Benutzer lässt
 * jeden herein).
 */
export function hausAdresse(settings: Pick<HubSettings, 'url' | 'token'>): string {
  const url = ohneSchraegstrich(settings.url);
  const token = String(settings.token ?? '').trim();
  const seite = hausSeite(settings.url);
  return token ? seite + zugangFragment({ url, token }) : seite;
}

/**
 * Die Adresse, die der Rahmen lädt - als Pfad auf der eigenen Herkunft
 * (rein, testbar).
 *
 * Nicht fest `HAUS_PFAD`: Steht der Hub hinter einem Umlenker unter einem
 * Unterpfad derselben Herkunft (`http://host:8123/hub`), liegt das Haus
 * unter `/hub/haus3d/` - der Rahmen lud die Wurzel, hinter der der Hub gar
 * nicht steht, und im Rahmen gibt es keinen Ausweg in ein eigenes Fenster.
 * `gleicheHerkunft` bleibt dabei blind für den Pfad (die Herkunft ist, was
 * der Browser darunter versteht); gelesen wird er erst hier.
 *
 * Ein Pfad und keine volle Adresse, damit der Rahmen auf der Herkunft der
 * Seite bleibt, wie der Browser sie schreibt - und ohne Pfad in der
 * Hub-Adresse ist es genau `HAUS_PFAD`, wie bisher. Ohne Fragment und ohne
 * Token: Bei gleicher Herkunft braucht die Seite keine Übergabe.
 */
export function hausRahmenAdresse(url: string | null | undefined): string {
  try {
    // Nur der Pfad der Hub-Adresse: eine Abfrage oder ein Fragment darin
    // gehört nicht in die Adresse der Seite.
    const pfad = new URL(ohneSchraegstrich(url)).pathname.replace(/\/+$/, '');
    return `${pfad}${HAUS_PFAD}`;
  } catch {
    // Unlesbar kommt der Rahmen ohnehin nicht zum Zug (`gleicheHerkunft`).
    return HAUS_PFAD;
  }
}

/**
 * Zeigt diese Adresse auf die Herkunft der Seite? (rein, testbar)
 *
 * Davon hängt ab, ob die Web-Fassung das Haus einrahmen darf: Der Hub
 * erlaubt das nur der eigenen Herkunft (`frame-ancestors 'self'`), und
 * nur dort findet die Seite die Anmeldung der App im Speicher. Verglichen
 * wird, was der Browser unter «Herkunft» versteht - Schema, Rechner und
 * Port; ein Schrägstrich am Ende oder ein gross geschriebener Rechnername
 * machen keine andere daraus. Dieselbe Regel steht in der Brücke
 * (hub/homepilot/haus3d/bruecke.js) - sie liest die Anmeldung nur, wenn
 * sie genauso urteilt.
 *
 * Unlesbares ist nie dieselbe Herkunft: Im Zweifel gibt es die Karte mit
 * dem Knopf statt eines Rahmens, der leer bleibt.
 */
export function gleicheHerkunft(
  url: string | null | undefined,
  origin: string | null | undefined
): boolean {
  if (!url || !origin) return false;
  try {
    // Klein geschrieben verglichen: Der Browser schreibt Schema und
    // Rechner von sich aus klein, das `URL` von React Native und das der
    // Tests tun es nicht - die Antwort soll nicht davon abhängen, wer
    // gerade rechnet. Eine Herkunft hat keinen Pfad, an dem die
    // Schreibung etwas bedeutete.
    return new URL(String(url)).origin.toLowerCase() === String(origin).toLowerCase();
  } catch {
    return false;
  }
}

/** So niedrig wird der Rahmen nie: Darunter bleibt von der Oberfläche
 *  nur ihre eigene Kopfleiste, und das Haus ist ein Streifen. Lieber
 *  rollt dann die Seite. */
export const RAHMEN_MINDESTENS = 420;

/** Der untere Rand des Seiteninhalts (screens/dashboard/stile.ts,
 *  `content.paddingBottom`) - der Rahmen endet davor. */
export const RAHMEN_RAND_UNTEN = 28;

/**
 * Wie hoch der Rahmen um das 3D-Haus wird (rein, testbar).
 *
 * Gerechnet statt mit `height: 100%`: Der Abschnitt liegt in einer
 * Rollfläche ohne eigene Höhe, und ein Rahmen fällt dort auf die 150
 * Pixel zurück, die er von sich aus hat. Die fremde Oberfläche nimmt als
 * eigene Höhe genau die ihres Dokuments - sie wäre ein Streifen.
 *
 * Also: was sichtbar ist, minus die eigene Oberkante darin, minus der
 * Rand darunter. `sichtHoehe` ist die Höhe der Fläche, in der der Rahmen
 * steht (das Fenster, oder die Rollfläche über der unteren Leiste),
 * `oberkante` der Abstand des Rahmens von deren oberem Rand.
 *
 * Unsinn (noch nicht gemessen, NaN) ergibt die Mindesthöhe statt eines
 * Rahmens mit Höhe null.
 *
 * Auf Hundertstel gerundet, bevor abgeschnitten wird: Die Oberkante ist
 * selbst eine Differenz zweier Messwerte, und während des Auftritts
 * (components/Auftritt.tsx) sind beide krumm - der Browser misst mit
 * einfacher Genauigkeit, und 114.4 minus 9.4 ist dann 105.0000019.
 * Abgeschnitten machte dieser Rest den Rahmen einen Pixel niedriger, und
 * zwar bleibend: Nach dem Auftritt misst niemand nach. An der Probe im
 * Browser aufgefallen - einmal 567, einmal 566, am selben Fenster.
 */
export function rahmenHoehe(
  sichtHoehe: number,
  oberkante: number,
  unten: number = RAHMEN_RAND_UNTEN
): number {
  const frei = Math.floor(Math.round((sichtHoehe - oberkante - unten) * 100) / 100);
  return Number.isFinite(frei) ? Math.max(RAHMEN_MINDESTENS, frei) : RAHMEN_MINDESTENS;
}

/**
 * Höchstens ein Aufruf je Zeitspanne (rein, testbar - die Uhr kommt von
 * aussen).
 *
 * Für das Wandpanel: Als Berührung gilt der App nur, was an ihrer Wurzel
 * ankommt, und ein Tipp in einem Rahmen kommt dort nie an. Der Bildschirm
 * hängt deshalb Fänger ins Fenster des Rahmens und meldet weiter - aber
 * ein Mausrad oder ein ziehender Finger feuert hundertmal in der Sekunde,
 * und jede Meldung zeichnete die ganze Startseite neu. Die Rückkehr zur
 * Startseite rechnet in Minuten; eine Meldung je Sekunde genügt ihr.
 *
 * Der erste Aufruf geht sofort durch - der Nachtschleier soll beim ersten
 * Tipp weichen, nicht eine Sekunde später.
 */
export function drossel(
  melden: () => void,
  abstandMs = 1000,
  uhr: () => number = Date.now
): () => void {
  let zuletzt: number | null = null;
  return () => {
    const jetzt = uhr();
    // Auch wenn die Uhr zurückspringt (Zeitumstellung am Gerät): dann
    // lieber einmal zu viel melden als eine Stunde lang gar nicht.
    if (zuletzt !== null && jetzt >= zuletzt && jetzt - zuletzt < abstandMs) return;
    zuletzt = jetzt;
    melden();
  };
}

/** Ob der Knopf «öffnen» etwas öffnen darf - und wenn nicht, warum. */
export interface HausBereitschaft {
  bereit: boolean;
  /** Der Satz für den Benutzer. `null`, solange alles in Ordnung ist. */
  satz: string | null;
}

/** Der Satz des Hubs aus einer Absage - als Text oder, beim Zeitfenster
 *  (Punkt 624), als Objekt mit `message`. Alles andere ist keiner. */
function hubSatz(koerper: unknown): string | null {
  if (typeof koerper !== 'object' || koerper === null) return null;
  const detail = (koerper as { detail?: unknown }).detail;
  if (typeof detail === 'string') return detail.trim() || null;
  if (typeof detail === 'object' && detail !== null) {
    const message = (detail as { message?: unknown }).message;
    if (typeof message === 'string') return message.trim() || null;
  }
  return null;
}

/**
 * Was aus der Antwort auf `GET /api/haus3d/stand` folgt (rein, testbar).
 *
 * Gefragt wird, **bevor** der Browser aufgeht: Ein Knopf, der Safari
 * öffnet und dort «Not Found» zeigt, lässt einen mit einer fremden App
 * und einer englischen Fehlermeldung allein - und der Weg zurück ist
 * nicht offensichtlich.
 *
 * - 200: bereit.
 * - 404: Der Hub kennt die Seite nicht - er ist älter als die App. Das
 *   kommt vor, weil die App nachgeladen wird und der Hub gebaut.
 * - 403: Der Hub sagt selbst, warum («Gäste sehen das 3D-Haus nicht»,
 *   oder beim Zeitfenster «Dein Zugang gilt ab 07:00 wieder») - sein
 *   Satz ist genauer als jeder, der hier stünde.
 * - 401: Die Anmeldung gilt nicht mehr. «Nicht erreichbar» wäre hier
 *   falsch - der Hub hat ja geantwortet -, und wer das liest, sucht den
 *   Fehler im WLAN statt bei der Anmeldung.
 * - alles andere, auch gar keine Antwort (`null`): nicht erreichbar.
 */
export function hausBereit(status: number | null, koerper?: unknown): HausBereitschaft {
  if (status === 200) return { bereit: true, satz: null };
  if (status === 404) return { bereit: false, satz: 'Der Hub muss zuerst aktualisiert werden.' };
  if (status === 403) {
    return { bereit: false, satz: hubSatz(koerper) ?? 'Für diesen Zugang ist das 3D-Haus gesperrt.' };
  }
  if (status === 401) return { bereit: false, satz: 'Die Anmeldung gilt nicht mehr.' };
  return { bereit: false, satz: 'Hub nicht erreichbar.' };
}

/** Von `fetch` nur, was hier gebraucht wird - damit ein Test die Leitung
 *  stellen kann, ohne ein Netz nachzubauen. */
export type HausLeitung = (
  adresse: string,
  init: { headers: Record<string, string>; signal?: AbortSignal }
) => Promise<{ status: number; json: () => Promise<unknown> }>;

/** Nach so langer Zeit gilt die Frage als unbeantwortet - dieselbe Frist
 *  wie im Hub-Client (api/client.ts). */
const FRIST_MS = 15000;

/**
 * Den Hub fragen, ob das 3D-Haus bereitsteht (testbar - die Leitung
 * kommt von aussen).
 *
 * Nicht über `hubClient`: Der ersetzt den Satz eines 403 durch seinen
 * eigenen («Dafür fehlt die Berechtigung …»), und gerade den des Hubs
 * will die Karte zeigen. Er blendet ausserdem jeden Fehlschlag als
 * Meldung ein - hier ist die Absage aber die Auskunft selbst und steht
 * schon auf der Karte.
 *
 * Wirft nie: Jede Lage endet in einer Bereitschaft mit ihrem Satz.
 * Das Token geht nur im Kopf mit, nie in der Adresse; ist es leer (ein
 * Hub ohne Benutzer), bleibt der Kopf ganz weg.
 */
export async function hausFragen(
  settings: Pick<HubSettings, 'url' | 'token'>,
  leitung: HausLeitung = (adresse, init) => fetch(adresse, init),
  fristMs: number = FRIST_MS
): Promise<HausBereitschaft> {
  const url = ohneSchraegstrich(settings.url);
  if (!url) return hausBereit(null);
  const token = String(settings.token ?? '').trim();
  const steuerung = typeof AbortController === 'undefined' ? null : new AbortController();
  const frist = setTimeout(() => steuerung?.abort(), fristMs);
  try {
    const antwort = await leitung(`${url}${HAUS_STAND}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      signal: steuerung?.signal,
    });
    let koerper: unknown = null;
    // Nur die Absage lesen: Bei 200 steht dort der ganze Stand des
    // Hauses, und den braucht hier niemand.
    if (antwort.status === 403) {
      try {
        koerper = await antwort.json();
      } catch {
        // Kein JSON - dann eben der eigene Satz.
      }
    }
    return hausBereit(antwort.status, koerper);
  } catch {
    return hausBereit(null);
  } finally {
    clearTimeout(frist);
  }
}
