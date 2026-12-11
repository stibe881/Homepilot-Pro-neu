/**
 * 3D-Haus: der Kamerablick (Punkt 786) - HomePilots eigene Fassung.
 *
 * Wo im Haus eine Kamera hängt, wohin sie sieht und was sie zuletzt gemeldet
 * hat - dazu ein Standbild im Takt, wenn jemand es sehen will:
 *
 *  - **Marker** an jeder Kamera, mit einem Abzeichen (Person, Tier, Fahrzeug,
 *    Paket), solange die Erkennung frisch ist;
 *  - der **Sichtkegel**, an den Wänden des Plans gekappt;
 *  - **Zuletzt bewegt**: die Reihenfolge, in der Kameras zuletzt Bewegung
 *    meldeten - ausdrücklich kein gemessener Weg einer Person;
 *  - die **Wand**: Kacheln mit Standbild und Zustand je Kamera;
 *  - das **Blatt**: ein grosses Standbild, Zustand, Erkennungen mit Alter und
 *    was im Blickfeld liegt.
 *
 * Was das **nicht** ist: kein Video. Die Richtlinie der Seite erlaubt keinen
 * Strom, und sie bleibt, wie sie ist - ein Standbild alle paar Sekunden (an der
 * Wand rund 3, im Blatt rund 1,5), vom Hub verkleinert und für alle Zuschauer
 * nur einmal beim Controller geholt (core/haus3dbild.py). Der Sichtkegel kennt
 * Wände, keine Möbel und keine Türen. Die Kamera erscheint nicht als Pin von
 * NeonPlan (dort sind Kamerapins ausgeblendet), sondern als eigener Marker.
 * Die Ansicht fliegt nie an den Standort einer Kamera, und nichts am Haus
 * wird geschaltet: Dieser Teil kennt keinen Schaltweg.
 *
 * Wer was sieht, entscheidet allein der Hub (api/routes/haus3d.py, ``kameras``):
 * Das Probierkonto sieht Marker und Zustand, aber kein Bild (``bilder: false``,
 * die Seite fragt dann gar nicht erst), ein Kind nur die Kameras seiner Räume,
 * ein Kind ohne Raumliste keine. Auf einem geteilten Wandtablet sind Marker,
 * Kegel und Bilder von sich aus aus, und ein Wandgerät schliesst Wand und Blatt
 * nach drei Minuten ohne Berührung.
 *
 * Das Bild kommt mit dem Zugang im Kopf der Anfrage (``anfrage``), nie mit
 * einem Zugang in der Adresse, und wird in einer Zeichenfläche gezeigt statt in
 * einem Bildelement: Es gibt keine ``blob:``-Adresse, die jemand freigeben
 * müsste, und das Bild liegt nur so lange im Speicher, wie das Blatt es zeigt.
 *
 * Die Schleife, die Sichtbarkeitsprüfung, den Taktgeber und das Dock gibt es
 * schon (buehne.js): Hier läuft keine eigene. Eine verborgene Seite macht
 * deshalb null Anfragen und null Zeichnungen. Alles, was sich entscheiden
 * lässt, steht als reine Funktion oben (``export``, in node mit der echten
 * Datei geprüft: hub/tests/test_haus3d_kamera.py).
 */

import { anmelden, anfrage, dockKnopf, lesen, sichtbar, speichern, takt } from './buehne.js';

// ═════════════════════════════════════════════════════════════════════════
// 0. Feste Grössen
// ═════════════════════════════════════════════════════════════════════════

/** Der Schlüssel im Speicher dieser Seite (je Gerät). Steht auch in SPEICHER_SCHLUESSEL der Bühnenhilfe. */
export const SPEICHER_KEY = 'homepilot.haus3d.kamera';
/** Wie oft die Kameralage beim Hub nachgefragt wird (ms) - nur, solange das Haus zu sehen ist. */
export const ABFRAGE_MS = 5000;
/** Standbild-Takt an der Wand und im Blatt (ms). */
export const BILD_WAND_MS = 3000;
export const BILD_BLATT_MS = 1500;
/** Breite der Bilder (px): Kachel der Wand und Blatt. Der Hub rastet sie auf 320/640/960/1280. */
export const BREITE_WAND = 320;
export const BREITE_BLATT = 960;
/** Am Wandgerät und am geteilten Tablet schliessen Wand und Blatt nach so langer Ruhe (ms). */
export const LEERLAUF_MS = 3 * 60 * 1000;
/** So lange gilt eine Erkennung als frisch (s) - wie im Hub. */
export const FRISCHE_S = 300;
/** So viele Kacheln zeigt die Wand höchstens, so viele Bilder holt ein Takt höchstens zugleich. */
export const MAX_KACHELN = 16;
export const MAX_GLEICHZEITIG = 4;
/** Höchstens so viele Punkte je Fächer, Namen im Blickfeld, Schritte der Spur: Der Hub schickt weniger. */
const MAX_FACHPUNKTE = 80;
const MAX_NAMEN = 12;
const MAX_SPUR = 24;
const MAX_KAMERAS = 64;
/** Während sich die Ansicht ohne Pause ändert, ruhen Kegel und Spur (ms zwischen zwei Zeichnungen). */
export const ZIEHEN_ABSTAND_MS = 100;
export const ZIEHEN_NACHLAUF_MS = 180;
/** Solange schmaler als das, rückt das Blatt an den Rand statt in die Mitte. */
const SCHMAL_PX = 520;

export const ARTEN = Object.freeze(['person', 'vehicle', 'animal', 'package']);
const ART_TEXT = Object.freeze({ person: 'Person', vehicle: 'Fahrzeug', animal: 'Tier', package: 'Paket' });
const LAGEN = Object.freeze(['online', 'privat', 'offline']);

// ═════════════════════════════════════════════════════════════════════════
// 1. Reine Hilfen (rein, testbar)
// ═════════════════════════════════════════════════════════════════════════

export const klemme = (x, a, b) => Math.min(b, Math.max(a, x));

/** Eine endliche Zahl - oder `null`. */
function zahl(wert) {
  return typeof wert === 'number' && Number.isFinite(wert) ? wert : null;
}

function text(wert, hoechstens = 80) {
  return typeof wert === 'string' ? wert.slice(0, hoechstens) : '';
}

// ── Einstellung, Standard ───────────────────────────────────────────────

/**
 * Die gespeicherten Einstellungen dieses Geräts lesen (rein, testbar): vier
 * Schalter, je `true`, `false` oder `null` («nicht gewählt - es gilt der
 * Standard»). Was nicht lesbar oder ungültig ist, bleibt `null` - nie ein Wurf.
 */
export function einstellungLesen(roh) {
  let wert = null;
  try {
    wert = JSON.parse(roh);
  } catch {
    wert = null;
  }
  const o = wert && typeof wert === 'object' && !Array.isArray(wert) ? wert : {};
  const schalter = (name) => (typeof o[name] === 'boolean' ? o[name] : null);
  return { marker: schalter('marker'), kegel: schalter('kegel'), spur: schalter('spur'), bilder: schalter('bilder') };
}

/**
 * Was gilt, wenn nichts gewählt ist (rein, testbar). Auf einem **geteilten**
 * Wandtablet ist alles aus (Entscheid des Hausherrn): Dort steht, wer gerade
 * vorbeikommt, und Marker mit «Person erkannt» und Bilder gehören nicht
 * dorthin, wo niemand sich angemeldet hat. Auf jedem anderen Gerät sind Marker,
 * Kegel, Spur und Bilder an; ein Wandgerät schliesst nur Wand und Blatt nach
 * Ruhe (`LEERLAUF_MS`).
 */
export function standardEinstellung({ geteilt = false } = {}) {
  return { marker: !geteilt, kegel: !geteilt, spur: !geteilt, bilder: !geteilt };
}

/** Gewählt oder Standard, Schalter für Schalter (rein, testbar). */
export function wirksam(gewaehlt, standard) {
  const aus = {};
  for (const name of ['marker', 'kegel', 'spur', 'bilder']) {
    aus[name] = typeof gewaehlt[name] === 'boolean' ? gewaehlt[name] : standard[name];
  }
  return aus;
}

// ── Die Antwort des Hubs ────────────────────────────────────────────────

function fachLesen(fach) {
  if (!Array.isArray(fach)) return [];
  const aus = [];
  for (const p of fach.slice(0, MAX_FACHPUNKTE)) {
    if (Array.isArray(p) && zahl(p[0]) !== null && zahl(p[1]) !== null) aus.push([p[0], p[1]]);
  }
  return aus.length >= 3 ? aus : [];
}

function ortLesen(o) {
  if (!o || typeof o !== 'object') return null;
  const x = zahl(o.x);
  const y = zahl(o.y);
  const z = zahl(o.z);
  if (typeof o.etage !== 'string' || !o.etage || x === null || y === null || z === null) return null;
  return {
    etage: o.etage,
    etageName: text(o.etage_name),
    x,
    y,
    z,
    richtung: zahl(o.richtung) ?? 0,
    oeffnung: klemme(zahl(o.oeffnung) ?? 90, 1, 360),
    reichweite: klemme(zahl(o.reichweite) ?? 4.5, 0.1, 50),
    decke: o.decke === true,
    fach: fachLesen(o.fach),
  };
}

function kameraLesen(k) {
  if (!k || typeof k !== 'object' || typeof k.id !== 'string' || !/^camera\.[a-z0-9_]{1,80}$/.test(k.id)) return null;
  const b = k.bewegung && typeof k.bewegung === 'object' ? k.bewegung : {};
  const erkannt = [];
  for (const e of Array.isArray(k.erkannt) ? k.erkannt.slice(0, 8) : []) {
    if (e && ARTEN.includes(e.art)) erkannt.push({ art: e.art, aktiv: e.aktiv === true, vorS: zahl(e.vor_s) });
  }
  return {
    id: k.id,
    name: text(k.name) || k.id,
    lage: LAGEN.includes(k.lage) ? k.lage : 'offline',
    bild: k.bild === true,
    hinweis: typeof k.hinweis === 'string' ? text(k.hinweis, 160) : null,
    bewegung: { aktiv: b.aktiv === true, vorS: zahl(b.vor_s) },
    erkannt,
    zuletztS: zahl(k.zuletzt_s),
    ort: ortLesen(k.ort),
    imBlick: (Array.isArray(k.im_blick) ? k.im_blick : []).filter((n) => typeof n === 'string').slice(0, MAX_NAMEN).map((n) => text(n)),
  };
}

/**
 * Was der Hub antwortet, als Lage für die Zeichnung (rein, testbar). Jeder Wert
 * wird geprüft und geklemmt - was nicht stimmt, fällt weg, und eine Antwort, die
 * keine ist, gibt `null` (die letzte Lage bleibt dann stehen und altert aus).
 */
export function antwortAuswerten(antwort) {
  if (!antwort || typeof antwort !== 'object' || !Array.isArray(antwort.kameras)) return null;
  const kameras = [];
  const gesehen = new Set();
  for (const roh of antwort.kameras.slice(0, MAX_KAMERAS)) {
    const k = kameraLesen(roh);
    if (k && !gesehen.has(k.id)) {
      gesehen.add(k.id);
      kameras.push(k);
    }
  }
  const spur = [];
  for (const s of Array.isArray(antwort.spur) ? antwort.spur.slice(0, MAX_SPUR) : []) {
    if (s && gesehen.has(s.von) && gesehen.has(s.nach)) {
      spur.push({ von: s.von, nach: s.nach, pauseS: zahl(s.pause_s) ?? 0, alterS: zahl(s.alter_s) ?? 0, etagenwechsel: s.etagenwechsel === true });
    }
  }
  return {
    revision: zahl(antwort.revision) ?? 0,
    bilder: antwort.bilder === true,
    geteilt: antwort.geteilt === true,
    kameras,
    spur,
  };
}

// ── Texte ───────────────────────────────────────────────────────────────

/** «vor 12 s», «vor 3 Min.» (rein, testbar). */
export function alterText(sekunden) {
  if (!Number.isFinite(sekunden) || sekunden < 0) return '';
  if (sekunden < 5) return 'eben';
  if (sekunden < 90) return `vor ${Math.round(sekunden)} s`;
  if (sekunden < 5400) return `vor ${Math.round(sekunden / 60)} Min.`;
  return `vor ${Math.round(sekunden / 3600)} Std.`;
}

/**
 * Die frischen Erkennungen einer Kamera (rein, testbar). Eine läuft oder ist
 * höchstens `FRISCHE_S` her - das Alter rechnet die Zeit seit dem Empfang
 * mit (`vergangeneS`), damit ein Abzeichen auch dann verschwindet, wenn die
 * nächste Antwort ausbleibt. Gibt `[{art, text, aktiv, alterS}]`, die laufenden zuerst.
 */
export function abzeichen(kamera, vergangeneS = 0) {
  const aus = [];
  for (const e of kamera.erkannt) {
    const alter = (e.vorS ?? 0) + Math.max(0, vergangeneS);
    if (!e.aktiv && alter > FRISCHE_S) continue;
    aus.push({ art: e.art, text: ART_TEXT[e.art], aktiv: e.aktiv, alterS: alter });
  }
  return aus.sort((a, b) => Number(b.aktiv) - Number(a.aktiv) || a.alterS - b.alterS);
}

/** Eine Zeile zum Zustand einer Kamera (rein, testbar). */
export function zustandText(kamera, vergangeneS = 0) {
  if (kamera.lage === 'offline') return 'Meldet sich gerade nicht';
  if (kamera.lage === 'privat') return 'Privatmodus - kein Bild';
  const a = abzeichen(kamera, vergangeneS);
  if (a.length) {
    const e = a[0];
    return e.aktiv ? `${e.text} erkannt` : `${e.text} ${alterText(e.alterS)}`;
  }
  const b = kamera.bewegung;
  if (b.aktiv) return 'Bewegung';
  if (b.vorS !== null && b.vorS + Math.max(0, vergangeneS) <= FRISCHE_S) return `Bewegung ${alterText(b.vorS + Math.max(0, vergangeneS))}`;
  return 'Ruhig';
}

/**
 * Die Kamerafolge als Satz (rein, testbar): älteste Kamera zuerst. Der Zusatz
 * sagt ehrlich, was es ist: die Reihenfolge der Meldungen - nicht der Weg einer
 * Person, nicht der zweier Personen, und nichts von dem, was zwischen den
 * Kameras liegt.
 */
export function spurText(spur, namen) {
  if (!spur.length) return '';
  const reihe = [spur[0].von];
  for (const s of spur) {
    if (reihe[reihe.length - 1] !== s.von) reihe.push(s.von);
    reihe.push(s.nach);
  }
  const wer = reihe.map((id) => namen.get(id) || 'Kamera');
  return wer.join(' → ');
}

export const SPUR_HINWEIS =
  'Das ist die Reihenfolge, in der die Kameras zuletzt Bewegung gemeldet haben - kein gemessener Weg einer Person.';

// ── Wann gefragt, wann geschlossen ──────────────────────────────────────

/**
 * Soll der Takt fragen? (rein, testbar) Beim allerersten Mal immer (die Antwort
 * sagt, ob dies ein geteiltes Tablet ist und ob es Kameras gibt); danach nur,
 * wenn etwas davon gezeigt wird: Marker, Wand oder Blatt. Mit allem aus und
 * zugeklappt gibt es keine Anfrage.
 */
export function abfrageNoetig({ hatDaten, marker, wand, blatt }) {
  return !hatDaten || marker === true || wand === true || blatt === true;
}

/** Nach einer Pause frühestens so schnell wieder fragen, wenn nichts vergessen wurde (ms). */
export const WEITER_ABSTAND_MS = ABFRAGE_MS;

/** Soll `weiter()` nachfragen? (rein, testbar) Nach einer Pause sofort, sonst nur nach `WEITER_ABSTAND_MS`. */
export function weiterFaellig(istPausiert, letzteAbfrageMs, jetzt) {
  if (istPausiert === true) return true;
  if (!(letzteAbfrageMs > 0)) return true;
  return jetzt - letzteAbfrageMs >= WEITER_ABSTAND_MS;
}

/** Ist die Ruhe lang genug, um Wand und Blatt zu schliessen? (rein, testbar) Nur an Geräten, an denen es gilt. */
export function leerlaufVorbei({ gilt, letzteBeruehrung, jetzt }) {
  return gilt === true && jetzt - letzteBeruehrung >= LEERLAUF_MS;
}

/** Zeigt die Ansicht gerade «Ziehen»? (rein, testbar) Zeichnungen dicht hintereinander heissen: Etwas bewegt sich. */
export function bewegtSich(letzteZeichnung, jetzt) {
  return letzteZeichnung > 0 && jetzt - letzteZeichnung < ZIEHEN_ABSTAND_MS;
}

/**
 * Welche Kameras holen im Takt ein Bild? (rein, testbar) Nur wenn Bilder an und
 * erlaubt sind. Ist ein Blatt offen, nur dessen Kamera (die Wand pausiert - das
 * spart dem Hub und dem Gerät die Arbeit, die niemand sieht); sonst die Kameras
 * der offenen Wand, die ein Bild haben, höchstens `MAX_KACHELN`.
 */
export function bildZiele({ daten, bilderAn, wand, blattId }) {
  if (!daten || !daten.bilder || !bilderAn) return [];
  if (blattId) {
    const k = daten.kameras.find((c) => c.id === blattId);
    return k && k.bild ? [{ id: k.id, breite: BREITE_BLATT }] : [];
  }
  if (!wand) return [];
  return daten.kameras
    .filter((k) => k.bild)
    .slice(0, MAX_KACHELN)
    .map((k) => ({ id: k.id, breite: BREITE_WAND }));
}

/**
 * Welche Kameras gehören ins Zugriffsprotokoll, wenn dieses Blatt oder diese
 * Wand aufgeht? (rein, testbar) Genau die, von denen ein Bild gezeigt wird.
 */
export function protokollZiele({ daten, bilderAn, wie, blattId }) {
  if (!daten || !daten.bilder || !bilderAn) return [];
  if (wie === 'blatt') {
    const k = daten.kameras.find((c) => c.id === blattId);
    return k && k.bild ? [k.id] : [];
  }
  return daten.kameras
    .filter((k) => k.bild)
    .slice(0, MAX_KACHELN)
    .map((k) => k.id);
}

// ── Projektion ──────────────────────────────────────────────────────────

/**
 * Wo steht der Marker einer Kamera auf der Bühne? (rein, testbar) `null`, wenn er
 * nicht gezeichnet werden soll: «Alle Etagen» (dort zeigt NeonPlan keinen Pin und
 * wir auch keinen), eine andere Etage, eine Etage, die nicht deckt, ein Punkt
 * hinter der Kamera oder weit ausserhalb. Gerechnet wird mit der Ist-Höhe der
 * Etage aus der Bühnenhilfe (`z.basis`) - `floorBase` ist das Ziel, nicht der Stand
 * des Gleitens.
 */
export function markerPunkt(z, ort) {
  if (!ort || z.etage === null || z.etage === undefined || ort.etage !== z.etage) return null;
  if (!z.etageSichtbar(ort.etage)) return null;
  const basis = z.basis(ort.etage);
  if (basis === null || basis === undefined) return null;
  const p = z.projiziere(ort.x, basis + ort.y, ort.z);
  if (!p.vor || !Number.isFinite(p.x) || !Number.isFinite(p.y)) return null;
  if (p.x < -40 || p.y < -40 || p.x > z.breite + 40 || p.y > z.hoehe + 40) return null;
  return p;
}

/** Der Fächer einer Kamera als Punkte der Bühne, auf dem Boden der Etage (rein, testbar) - `null`, wenn einer hinter der Kamera liegt. */
export function kegelPunkte(z, ort) {
  if (!ort || z.etage === null || z.etage === undefined || ort.etage !== z.etage || ort.fach.length < 3) return null;
  if (!z.etageSichtbar(ort.etage)) return null;
  const basis = z.basis(ort.etage);
  if (basis === null || basis === undefined) return null;
  const aus = [];
  for (const [x, zz] of ort.fach) {
    const p = z.projiziere(x, basis + 0.03, zz);
    if (!p.vor || !Number.isFinite(p.x) || !Number.isFinite(p.y)) return null;
    aus.push(p);
  }
  return aus;
}

/**
 * Wo steht das Fenster über dem Dock, und wie hoch darf es werden? (rein,
 * testbar) Dieselbe Rechnung wie bei der Wetterlage: Das Dock von NeonPlan liegt
 * über der Bühne und damit über dem Fenster - es sitzt darum über seiner
 * Oberkante, und auf niedrigen Telefonen scrollt es.
 */
export const FENSTER_UNTEN = 112;
export const FENSTER_KOMPAKT_UNTER = 300;
export function fensterRaum({ buehneOben, buehneUnten, dockOben }) {
  const hoehe = buehneUnten - buehneOben;
  if (!Number.isFinite(hoehe) || !(hoehe > 0)) return { unten: FENSTER_UNTEN, maxHoehe: 0, kompakt: true };
  const dockDa = Number.isFinite(dockOben) && dockOben > buehneOben && dockOben <= buehneUnten;
  const unten = dockDa ? Math.max(12, Math.round(buehneUnten - dockOben + 8)) : FENSTER_UNTEN;
  const maxHoehe = Math.max(0, Math.round(hoehe - unten - 12));
  return { unten, maxHoehe, kompakt: maxHoehe < FENSTER_KOMPAKT_UNTER };
}

/** Was eine Absage auf ein Bild für die Anzeige heisst (rein, testbar). */
export function bildFehlerText(status, satz) {
  if (typeof satz === 'string' && satz.trim() && (status === 409 || status === 403)) return satz.trim().slice(0, 160);
  if (status === 404) return 'Diese Kamera ist nicht mehr da.';
  if (status === 409) return 'Von dieser Kamera gibt es gerade kein Bild.';
  if (status === 403) return 'Dieses Konto sieht keine Kamerabilder.';
  return 'Das Bild kommt gerade nicht.';
}

// ═════════════════════════════════════════════════════════════════════════
// 2. Zustand
// ═════════════════════════════════════════════════════════════════════════

let werkzeug = null;
let eingerichtet = false;
let ebeneFaecher = null; // Griffe von anmelden()
let ebeneMarker = null;
let ebeneFenster = null;
let knopf = null;
let lageTakt = null;
let bildTakt = null;
let abmeldenMehrInfo = null;

let gewaehlt = { marker: null, kegel: null, spur: null, bilder: null };
let daten = null; // Ergebnis von antwortAuswerten
let datenZeit = 0; // wann sie ankam (ms)
let geteilt = false;
let pausiert = false; // ruhen() lief, weiter() noch nicht
let letzteAbfrage = 0;
let abfrageLaeuft = false;
let wandOffen = false;
let blattId = null;
let blattLinks = false; // über «Livebild öffnen» geöffnet: das Raumblatt von NeonPlan steht dann rechts, das Blatt rückt nach links
let wandGemeldet = false; // steht das Öffnen der Wand schon im Zugriffsprotokoll?
let blattGemeldet = null; // und das des Blatts (die Kamera, für die es gemeldet wurde)
let letzteBeruehrung = Date.now();
let hoererAn = false;
let generation = 0; // zählt Aufräumläufe: Eine späte Antwort schreibt nicht in ein geleertes Fenster

const bilder = new Map(); // id → { bitmap, zeit, fehler, laeuft }
const zaehl = { abfragen: 0, abfragenFehler: 0, bildAbrufe: 0, bildFehler: 0, protokoll: 0, zeichnungenFaecher: 0, zeichnungenMarker: 0, leerlauf: 0 };

let leinwand = null; // { canvas, g } der Sichtkegel-Ebene
let markerKnoten = new Map(); // id → { knopf, abzeichen }
let fenster = null; // { wand, wandKacheln: Map, blatt, ... }
let letzteZeichnungMs = 0;
let nachlaufUhr = 0;

function el(tag, css, inhalt) {
  const k = document.createElement(tag);
  if (css) k.style.cssText = css;
  if (inhalt !== undefined && inhalt !== null) k.textContent = inhalt;
  return k;
}

function wandgeraet() {
  try {
    return Boolean(werkzeug && typeof werkzeug.wandgeraet === 'function' && werkzeug.wandgeraet());
  } catch {
    return false;
  }
}

function jetztMs() {
  return typeof performance !== 'undefined' && performance.now ? performance.now() : Date.now();
}

function standard() {
  return standardEinstellung({ geteilt });
}

function einst() {
  return wirksam(gewaehlt, standard());
}

function vergangeneS() {
  return datenZeit ? Math.max(0, (Date.now() - datenZeit) / 1000) : 0;
}

function kameraVon(id) {
  return daten ? daten.kameras.find((k) => k.id === id) || null : null;
}

function neuZeichnen() {
  if (ebeneFaecher) ebeneFaecher.neu();
  if (ebeneMarker) ebeneMarker.neu();
}

// ═════════════════════════════════════════════════════════════════════════
// 3. Daten holen
// ═════════════════════════════════════════════════════════════════════════

async function abfragen() {
  if (!werkzeug || abfrageLaeuft) return;
  abfrageLaeuft = true;
  pausiert = false;
  letzteAbfrage = Date.now();
  zaehl.abfragen += 1;
  const lauf = generation;
  try {
    const antwort = await anfrage('kameras', { frist: 10000 });
    if (antwort.status !== 200) throw new Error(String(antwort.status));
    const roh = await antwort.json();
    const auswertung = antwortAuswerten(roh);
    if (!auswertung) throw new Error('keine Lage');
    if (lauf !== generation) return;
    daten = auswertung;
    datenZeit = Date.now();
    geteilt = auswertung.geteilt;
  } catch {
    // Keine Antwort: Die letzte Lage bleibt stehen; ihre Erkennungen altern von selbst aus.
    zaehl.abfragenFehler += 1;
  } finally {
    abfrageLaeuft = false;
  }
  if (lauf !== generation) return;
  if (blattId && !kameraVon(blattId)) blattZu();
  hoererAbgleichen();
  knopfZeigen();
  neuZeichnen();
  fensterAktualisieren();
  protokollNachholen();
}

function knopfZeigen() {
  // Wer keine Kamera sieht (ein Kind ohne Raumliste), bekommt auch keinen Knopf.
  if (knopf && knopf.element) knopf.element.hidden = Boolean(daten) && daten.kameras.length === 0;
}

// ── Bilder ──────────────────────────────────────────────────────────────

function bitmapFreigeben(eintrag) {
  if (eintrag && eintrag.bitmap && typeof eintrag.bitmap.close === 'function') {
    try {
      eintrag.bitmap.close();
    } catch {
      // Schon zu.
    }
  }
}

function bilderLeeren() {
  for (const eintrag of bilder.values()) bitmapFreigeben(eintrag);
  bilder.clear();
}

async function satzAusAntwort(antwort) {
  try {
    const blob = await antwort.blob();
    const roh = JSON.parse(await blob.text());
    const d = roh && roh.detail;
    return typeof d === 'string' ? d : '';
  } catch {
    return '';
  }
}

/** Ein Standbild holen und zeigen. Ein Fehler lässt das letzte Bild stehen und merkt sich den Satz. */
async function bildHolen(ziel) {
  const eintrag = bilder.get(ziel.id) || { bitmap: null, zeit: 0, fehler: '', laeuft: false };
  bilder.set(ziel.id, eintrag);
  if (eintrag.laeuft) return;
  eintrag.laeuft = true;
  zaehl.bildAbrufe += 1;
  const lauf = generation;
  try {
    const antwort = await anfrage(`kamerabild/${ziel.id}?breite=${ziel.breite}`, { alsBlob: true, frist: 8000 });
    if (lauf !== generation) return;
    if (antwort.status === 200) {
      const blob = await antwort.blob();
      const bitmap = await createImageBitmap(blob);
      if (lauf !== generation || !bilder.has(ziel.id)) {
        bitmapFreigeben({ bitmap });
        return;
      }
      bitmapFreigeben(eintrag);
      eintrag.bitmap = bitmap;
      eintrag.zeit = Date.now();
      eintrag.fehler = '';
    } else {
      zaehl.bildFehler += 1;
      eintrag.fehler = bildFehlerText(antwort.status, await satzAusAntwort(antwort));
    }
  } catch {
    zaehl.bildFehler += 1;
    if (lauf === generation) eintrag.fehler = bildFehlerText(0, '');
  } finally {
    eintrag.laeuft = false;
  }
  if (lauf === generation) fensterAktualisieren();
}

/** Der Takt für die Standbilder: nur bei offener Wand oder offenem Blatt, und nur, wenn das Haus zu sehen ist (die Bühnenhilfe ruft ihn nur dann). */
async function bilderHolen() {
  if (!sichtbar()) return;
  const ziele = bildZiele({ daten, bilderAn: einst().bilder, wand: wandOffen, blattId });
  if (!ziele.length) return;
  // Wer gerade nicht zeigt, was er holt, bekommt es nicht (zugeklappt: nichts).
  for (let i = 0; i < ziele.length; i += MAX_GLEICHZEITIG) {
    await Promise.all(ziele.slice(i, i + MAX_GLEICHZEITIG).map(bildHolen));
  }
}

/**
 * Das Öffnen ins Zugriffsprotokoll des Hubs: einmal je Öffnen, nie je Bild. Es
 * wird gemeldet, sobald es etwas zu melden gibt - ein Blatt, das vor der ersten
 * Antwort aufgeht, oder Bilder, die erst danach eingeschaltet werden, stehen
 * trotzdem darin, aber nur einmal (`wandGemeldet`, `blattGemeldet`).
 */
function protokollNachholen() {
  const e = einst();
  const lage = { daten, bilderAn: e.bilder, blattId };
  if (wandOffen && !wandGemeldet) {
    const kameras = protokollZiele({ ...lage, wie: 'wand' });
    if (kameras.length) {
      wandGemeldet = true;
      protokollSenden(kameras, 'wand');
    }
  }
  if (blattId && blattGemeldet !== blattId) {
    const kameras = protokollZiele({ ...lage, wie: 'blatt' });
    if (kameras.length) {
      blattGemeldet = blattId;
      protokollSenden(kameras, 'blatt');
    }
  }
}

function protokollSenden(kameras, wie) {
  zaehl.protokoll += 1;
  Promise.resolve(anfrage('kamerazugriff', { inhalt: { kameras, wie }, frist: 5000 })).catch(() => {});
}

// ═════════════════════════════════════════════════════════════════════════
// 4. Zeichnen: Sichtkegel und Zuletzt bewegt
// ═════════════════════════════════════════════════════════════════════════

const FLAECHE = 'position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none';

function leinwandSicherstellen() {
  if (!ebeneFaecher || !ebeneFaecher.wurzel) return null;
  if (leinwand && leinwand.canvas.parentNode === ebeneFaecher.wurzel) return leinwand;
  const canvas = el('canvas', FLAECHE);
  canvas.setAttribute('data-hp-kamera', 'faecher');
  ebeneFaecher.wurzel.append(canvas);
  leinwand = { canvas, g: canvas.getContext('2d'), breite: 0, hoehe: 0 };
  return leinwand;
}

function leinwandAnpassen(l, z) {
  const dpr = Math.min(2, z.dpr || 1);
  const w = Math.max(1, Math.round(z.breite * dpr));
  const h = Math.max(1, Math.round(z.hoehe * dpr));
  if (l.canvas.width !== w || l.canvas.height !== h) {
    l.canvas.width = w;
    l.canvas.height = h;
  }
  l.g.setTransform(dpr, 0, 0, dpr, 0, 0);
  l.g.clearRect(0, 0, z.breite, z.hoehe);
}

function faecherZeichnen(z) {
  const l = leinwandSicherstellen();
  if (!l || !l.g) return;
  leinwandAnpassen(l, z);
  const e = einst();
  if (!daten || (!e.kegel && !e.spur) || z.etage === null) return;
  // Während die Ansicht gezogen wird, hängen Kegel und Spur der Bühne ein Bild
  // nach (gemessen: rund 10 bis 20 px) - die Marker bleiben, Kegel und Spur
  // ruhen und kommen kurz nach dem Loslassen zurück.
  const jetzt = jetztMs();
  const bewegt = bewegtSich(letzteZeichnungMs, jetzt);
  letzteZeichnungMs = jetzt;
  if (bewegt) {
    clearTimeout(nachlaufUhr);
    nachlaufUhr = setTimeout(() => {
      nachlaufUhr = 0;
      if (ebeneFaecher) ebeneFaecher.neu();
    }, ZIEHEN_NACHLAUF_MS);
    return;
  }
  zaehl.zeichnungenFaecher += 1;
  const g = l.g;
  if (e.kegel) {
    for (const k of daten.kameras) {
      const punkte = kegelPunkte(z, k.ort);
      if (!punkte) continue;
      const gewaehltBlatt = k.id === blattId;
      g.beginPath();
      punkte.forEach((p, i) => (i === 0 ? g.moveTo(p.x, p.y) : g.lineTo(p.x, p.y)));
      g.closePath();
      g.fillStyle = gewaehltBlatt ? 'rgba(255,196,120,0.30)' : 'rgba(255,196,120,0.14)';
      g.fill();
      g.lineWidth = gewaehltBlatt ? 1.6 : 1;
      g.strokeStyle = 'rgba(255,196,120,0.55)';
      g.stroke();
    }
  }
  if (e.spur) spurZeichnen(g, z);
}

function spurZeichnen(g, z) {
  const ort = new Map(daten.kameras.map((k) => [k.id, k.ort]));
  g.save();
  g.setLineDash([6, 5]);
  g.lineWidth = 2;
  g.strokeStyle = 'rgba(255,196,120,0.9)';
  g.fillStyle = 'rgba(255,196,120,0.9)';
  for (const s of daten.spur) {
    if (s.etagenwechsel) continue;
    const a = markerPunkt(z, ort.get(s.von));
    const b = markerPunkt(z, ort.get(s.nach));
    if (!a || !b) continue;
    g.beginPath();
    g.moveTo(a.x, a.y);
    g.lineTo(b.x, b.y);
    g.stroke();
    // Die Pfeilspitze: Die Richtung ist die Reihenfolge der Meldungen.
    const w = Math.atan2(b.y - a.y, b.x - a.x);
    g.save();
    g.setLineDash([]);
    g.beginPath();
    g.moveTo(b.x - Math.cos(w) * 18, b.y - Math.sin(w) * 18);
    g.lineTo(b.x - Math.cos(w - 0.45) * 28, b.y - Math.sin(w - 0.45) * 28);
    g.lineTo(b.x - Math.cos(w + 0.45) * 28, b.y - Math.sin(w + 0.45) * 28);
    g.closePath();
    g.fill();
    g.restore();
  }
  g.restore();
}

// ═════════════════════════════════════════════════════════════════════════
// 5. Zeichnen: die Marker
// ═════════════════════════════════════════════════════════════════════════

const MARKER_STIL =
  'position:absolute;left:0;top:0;width:30px;height:30px;margin:0;padding:0;border-radius:50%;' +
  'border:2px solid rgba(255,196,120,.9);background:rgba(14,21,38,.88);color:#e6eefc;cursor:pointer;' +
  'pointer-events:auto;box-shadow:0 2px 10px rgba(0,0,0,.5);display:none;will-change:transform';
const ABZEICHEN_STIL =
  'position:absolute;left:50%;top:100%;transform:translateX(-50%);margin-top:3px;padding:1px 7px;border-radius:9px;' +
  'font:600 11px Figtree,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;white-space:nowrap;' +
  'background:rgba(255,196,120,.95);color:#1a1206;pointer-events:none';

function markerBauen(k) {
  const b = el('button', MARKER_STIL);
  b.type = 'button';
  b.setAttribute('data-hp-kamera-marker', k.id);
  // Das Bild einer Kamera in CSS: ein Gehäuse und eine Linse - ohne Bilddatei, ohne Schrift.
  const gehaeuse = el('span', 'position:absolute;left:6px;top:9px;width:14px;height:10px;border-radius:2px;background:currentColor;pointer-events:none');
  const linse = el('span', 'position:absolute;left:18px;top:11px;width:0;height:0;border-style:solid;border-width:3px 0 3px 6px;border-color:transparent transparent transparent currentColor;pointer-events:none');
  const plakette = el('span', ABZEICHEN_STIL);
  plakette.style.display = 'none';
  b.append(gehaeuse, linse, plakette);
  b.addEventListener('click', (ereignis) => {
    ereignis.stopPropagation();
    blattAuf(k.id);
  });
  // Ein Zug, der auf dem Marker beginnt, soll nicht das Haus drehen - und umgekehrt
  // geht jeder Zug daneben ungehindert durch (die Ebene hat keine Eingaben).
  for (const art of ['pointerdown', 'touchstart', 'mousedown']) {
    b.addEventListener(art, (ereignis) => ereignis.stopPropagation(), { passive: true });
  }
  return { knopf: b, plakette };
}

function markerZeichnen(z) {
  if (!ebeneMarker || !ebeneMarker.wurzel) return;
  const e = einst();
  const sollen = daten && e.marker ? daten.kameras.filter((k) => k.ort) : [];
  const ids = new Set(sollen.map((k) => k.id));
  for (const [id, m] of markerKnoten) {
    if (!ids.has(id) || !m.knopf.isConnected) {
      m.knopf.remove();
      markerKnoten.delete(id);
    }
  }
  zaehl.zeichnungenMarker += 1;
  const alter = vergangeneS();
  for (const k of sollen) {
    let m = markerKnoten.get(k.id);
    if (!m) {
      m = markerBauen(k);
      markerKnoten.set(k.id, m);
      ebeneMarker.wurzel.append(m.knopf);
    }
    const p = markerPunkt(z, k.ort);
    if (!p) {
      m.knopf.style.display = 'none';
      continue;
    }
    m.knopf.style.display = 'block';
    m.knopf.style.transform = `translate(${(p.x - 15).toFixed(1)}px,${(p.y - 15).toFixed(1)}px)`;
    const a = abzeichen(k, alter);
    m.plakette.style.display = a.length ? 'block' : 'none';
    m.plakette.textContent = a.length ? a[0].text : '';
    const gedaempft = k.lage !== 'online';
    m.knopf.style.opacity = gedaempft ? '0.55' : '1';
    m.knopf.style.borderColor = a.length ? 'rgba(255,120,90,1)' : 'rgba(255,196,120,.9)';
    m.knopf.setAttribute('aria-label', `${k.name}: ${zustandText(k, alter)}`);
    m.knopf.title = `${k.name} - ${zustandText(k, alter)}`;
  }
}

// ═════════════════════════════════════════════════════════════════════════
// 6. Die Fenster: Wand und Blatt
// ═════════════════════════════════════════════════════════════════════════

const FENSTER_STIL =
  'position:absolute;box-sizing:border-box;padding:12px 14px;border-radius:16px;pointer-events:auto;overflow:auto;' +
  'border:1px solid rgba(255,196,120,.45);background:rgba(14,21,38,.95);box-shadow:0 8px 30px rgba(0,0,0,.5);' +
  'color:#e6eefc;font:500 13px Figtree,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif';
const CHIP = 'font:inherit;color:inherit;border:0;border-radius:999px;padding:5px 11px;cursor:pointer;background:rgba(255,255,255,.08);min-height:28px';
const CHIP_AN = 'background:rgba(255,196,120,.9);color:#1a1206';
const KLEIN = 'font-size:11px;line-height:1.35;color:rgba(230,238,252,.7)';
const UEBERSCHRIFT = 'font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:rgba(255,196,120,.9);margin:10px 0 5px';
const BILD_FLAECHE = 'display:block;width:100%;height:auto;border-radius:8px;background:rgba(255,255,255,.06);aspect-ratio:16/9';

function stoppen(knoten) {
  for (const art of ['pointerdown', 'wheel', 'touchstart', 'mousedown']) {
    knoten.addEventListener(art, (ereignis) => ereignis.stopPropagation(), { passive: true });
  }
}

function schliesserBauen(beiKlick, beschriftung) {
  const zu = el('button', `${CHIP};padding:2px 10px;font-size:16px`, '×');
  zu.type = 'button';
  zu.setAttribute('aria-label', beschriftung);
  zu.addEventListener('click', beiKlick);
  return zu;
}

function chipBauen(name, beschriftung, beiKlick) {
  const b = el('button', CHIP, beschriftung);
  b.type = 'button';
  b.setAttribute('data-hp-kamera-chip', name);
  b.addEventListener('click', beiKlick);
  return b;
}

function wandBauen() {
  const wurzel = el('div', `${FENSTER_STIL};right:12px;bottom:${FENSTER_UNTEN}px;width:min(560px,calc(100% - 24px));max-height:calc(100% - 140px)`);
  wurzel.setAttribute('role', 'dialog');
  wurzel.setAttribute('aria-label', 'Kamerablick');
  wurzel.setAttribute('data-hp-kamera-wand', '1');
  wurzel.tabIndex = -1;
  const kopf = el('div', 'display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:6px');
  kopf.append(el('strong', 'font-size:15px', 'Kamerablick'), schliesserBauen(wandZu, 'Schliessen'));
  const chips = el('div', 'display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px');
  const knoepfe = new Map();
  for (const [name, beschriftung] of [['marker', 'Marker'], ['kegel', 'Sichtfeld'], ['spur', 'Zuletzt bewegt'], ['bilder', 'Bilder']]) {
    const c = chipBauen(name, beschriftung, () => schalterUmlegen(name));
    knoepfe.set(name, c);
    chips.append(c);
  }
  const gitter = el('div', 'display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px');
  const spur = el('div', 'font-size:13px;line-height:1.35;margin-top:8px');
  const hinweis = el('div', `${KLEIN};margin-top:6px`);
  wurzel.append(kopf, chips, gitter, spur, hinweis);
  stoppen(wurzel);
  wurzel.addEventListener('keydown', (ereignis) => {
    if (ereignis.key === 'Escape') {
      ereignis.stopPropagation();
      wandZu();
    }
  });
  return { wurzel, gitter, spur, hinweis, chips: knoepfe, kacheln: new Map() };
}

function kachelBauen(k) {
  const huelle = el('button', 'display:block;text-align:left;font:inherit;color:inherit;border:0;padding:0;background:transparent;cursor:pointer');
  huelle.type = 'button';
  huelle.setAttribute('data-hp-kamera-kachel', k.id);
  huelle.addEventListener('click', () => blattAuf(k.id));
  const flaeche = el('canvas', BILD_FLAECHE);
  const name = el('div', 'font-weight:600;margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis');
  const zeile = el('div', KLEIN);
  huelle.append(flaeche, name, zeile);
  return { huelle, flaeche, name, zeile };
}

function blattBauen() {
  const wurzel = el('div', `${FENSTER_STIL};left:50%;top:12px;transform:translateX(-50%);width:min(760px,calc(100% - 24px));max-height:calc(100% - 24px);z-index:2`);
  wurzel.setAttribute('role', 'dialog');
  wurzel.setAttribute('data-hp-kamera-blatt', '1');
  wurzel.tabIndex = -1;
  const kopf = el('div', 'display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px');
  const titel = el('strong', 'font-size:15px');
  kopf.append(titel, schliesserBauen(blattZu, 'Blatt schliessen'));
  const flaeche = el('canvas', BILD_FLAECHE);
  const platzhalter = el('div', 'display:none;padding:26px 12px;text-align:center;border-radius:8px;background:rgba(255,255,255,.06);font-size:14px;line-height:1.4');
  const zustand = el('div', 'font-size:14px;line-height:1.35;margin-top:8px');
  zustand.setAttribute('aria-live', 'polite');
  const stand = el('div', KLEIN);
  const erkennungen = el('div', 'margin-top:4px');
  const blickKopf = el('div', UEBERSCHRIFT, 'Im Blickfeld');
  const blick = el('div', 'font-size:13px;line-height:1.4');
  const spurKopf = el('div', UEBERSCHRIFT, 'Zuletzt bewegt');
  const spur = el('div', 'font-size:13px;line-height:1.4');
  const spurHinweis = el('div', `${KLEIN};margin-top:2px`, SPUR_HINWEIS);
  wurzel.append(kopf, flaeche, platzhalter, zustand, stand, erkennungen, blickKopf, blick, spurKopf, spur, spurHinweis);
  stoppen(wurzel);
  wurzel.addEventListener('keydown', (ereignis) => {
    if (ereignis.key === 'Escape') {
      ereignis.stopPropagation();
      blattZu();
    }
  });
  return { wurzel, titel, flaeche, platzhalter, zustand, stand, erkennungen, blickKopf, blick, spurKopf, spur, spurHinweis };
}

function fensterSicherstellen() {
  if (!ebeneFenster || !ebeneFenster.wurzel) return null;
  if (!fenster) fenster = { wand: null, blatt: null };
  return fenster;
}

/** Das Bild einer Kamera in eine Zeichenfläche malen (die Fläche nimmt die Grösse des Bildes an). */
function bildMalen(flaeche, bitmap) {
  if (!bitmap) return false;
  try {
    if (flaeche.width !== bitmap.width || flaeche.height !== bitmap.height) {
      flaeche.width = bitmap.width;
      flaeche.height = bitmap.height;
    }
    const g = flaeche.getContext('2d');
    g.drawImage(bitmap, 0, 0);
    return true;
  } catch {
    return false;
  }
}

function leerMalen(flaeche) {
  try {
    flaeche.getContext('2d').clearRect(0, 0, flaeche.width, flaeche.height);
  } catch {
    // Keine Fläche mehr.
  }
}

function wandAktualisieren() {
  const f = fenster && fenster.wand;
  if (!f || !f.wurzel.isConnected) return;
  const e = einst();
  for (const [name, c] of f.chips) {
    c.style.cssText = e[name] ? `${CHIP};${CHIP_AN}` : CHIP;
    c.setAttribute('aria-pressed', e[name] ? 'true' : 'false');
  }
  const kameras = daten ? daten.kameras.slice(0, MAX_KACHELN) : [];
  const ids = new Set(kameras.map((k) => k.id));
  for (const [id, kachel] of f.kacheln) {
    if (!ids.has(id)) {
      kachel.huelle.remove();
      f.kacheln.delete(id);
    }
  }
  const alter = vergangeneS();
  const bilderErlaubt = Boolean(daten && daten.bilder);
  for (const k of kameras) {
    let kachel = f.kacheln.get(k.id);
    if (!kachel) {
      kachel = kachelBauen(k);
      f.kacheln.set(k.id, kachel);
    }
    if (kachel.huelle.parentNode !== f.gitter) f.gitter.append(kachel.huelle);
    kachel.name.textContent = k.name;
    kachel.zeile.textContent = zustandText(k, alter);
    const eintrag = bilder.get(k.id);
    const zeigt = e.bilder && bilderErlaubt && k.bild && eintrag && eintrag.bitmap ? bildMalen(kachel.flaeche, eintrag.bitmap) : false;
    if (!zeigt) leerMalen(kachel.flaeche);
    kachel.flaeche.style.opacity = zeigt ? '1' : '0.5';
  }
  if (!kameras.length) {
    f.hinweis.textContent = daten ? 'Es ist keine Kamera zu sehen.' : 'Die Kameras werden geholt.';
  } else if (daten && !daten.bilder) {
    f.hinweis.textContent = (kameras.find((k) => k.hinweis) || {}).hinweis || 'Dieses Konto sieht keine Kamerabilder.';
  } else if (!e.bilder) {
    f.hinweis.textContent = 'Die Bilder sind auf diesem Gerät aus. Ein Tipp auf «Bilder» schaltet sie ein.';
  } else {
    f.hinweis.textContent = `Standbilder, alle paar Sekunden neu - kein Video.${wandgeraet() || geteilt ? ' Nach drei Minuten ohne Berührung schliesst die Wand.' : ''}`;
  }
  const namen = new Map((daten ? daten.kameras : []).map((k) => [k.id, k.name]));
  const reihe = daten && e.spur ? spurText(daten.spur, namen) : '';
  f.spur.textContent = reihe ? `Zuletzt bewegt: ${reihe}` : '';
}

function blattAktualisieren() {
  const f = fenster && fenster.blatt;
  if (!f || !f.wurzel.isConnected) return;
  const k = kameraVon(blattId);
  if (!k) return;
  const alter = vergangeneS();
  const e = einst();
  f.titel.textContent = k.name;
  f.zustand.textContent = zustandText(k, alter);
  f.stand.textContent = k.ort && k.ort.etageName ? `Etage: ${k.ort.etageName}` : '';
  const eintrag = bilder.get(k.id);
  const bildDa = Boolean(e.bilder && daten && daten.bilder && k.bild && eintrag && eintrag.bitmap && bildMalen(f.flaeche, eintrag.bitmap));
  let platz = '';
  if (!daten || !daten.bilder) platz = k.hinweis || 'Dieses Konto sieht keine Kamerabilder.';
  else if (!k.bild) platz = k.hinweis || 'Von dieser Kamera gibt es gerade kein Bild.';
  else if (!e.bilder) platz = 'Die Bilder sind auf diesem Gerät aus.';
  else if (!bildDa) platz = eintrag && eintrag.fehler ? eintrag.fehler : 'Das Bild wird geholt.';
  f.flaeche.style.display = bildDa || !platz ? 'block' : 'none';
  f.platzhalter.style.display = platz && !bildDa ? 'block' : 'none';
  f.platzhalter.textContent = platz;
  // Erkennungen mit Alter.
  f.erkennungen.replaceChildren();
  for (const a of abzeichen(k, alter)) {
    f.erkennungen.append(el('div', 'font-size:13px', `${a.text} - ${a.aktiv ? 'läuft gerade' : alterText(a.alterS)}`));
  }
  const imBlick = k.imBlick;
  f.blickKopf.style.display = imBlick.length ? 'block' : 'none';
  f.blick.textContent = imBlick.join(', ');
  const namen = new Map((daten ? daten.kameras : []).map((c) => [c.id, c.name]));
  const reihe = daten ? spurText(daten.spur, namen) : '';
  f.spurKopf.style.display = reihe ? 'block' : 'none';
  f.spurHinweis.style.display = reihe ? 'block' : 'none';
  f.spur.textContent = reihe;
}

function fensterAktualisieren() {
  if (!fenster) return;
  wandAktualisieren();
  blattAktualisieren();
}

function dockOberkante(buehneHoehe) {
  try {
    const gruppe = knopf && knopf.element && knopf.element.parentNode;
    if (!gruppe || typeof gruppe.getBoundingClientRect !== 'function') return null;
    const dock = gruppe.parentNode;
    const dr = dock && typeof dock.getBoundingClientRect === 'function' ? dock.getBoundingClientRect() : null;
    const gr = gruppe.getBoundingClientRect();
    if (!(gr.height > 0)) return null;
    return dr && dr.height > 0 && dr.height < buehneHoehe * 0.6 ? dr.top : gr.top;
  } catch {
    return null;
  }
}

/** Die offene Wand über das Dock setzen und das offene Blatt in die Bühne einpassen. */
function fensterLegen() {
  if (!ebeneFenster || !ebeneFenster.wurzel) return;
  const r = ebeneFenster.wurzel.getBoundingClientRect();
  if (!(r.height > 0)) return;
  const f = fenster;
  const wandDa = Boolean(f && f.wand && f.wand.wurzel.isConnected);
  const blattDa = Boolean(f && f.blatt && f.blatt.wurzel.isConnected);
  if (!wandDa && !blattDa) return;
  const raum = fensterRaum({ buehneOben: r.top, buehneUnten: r.bottom, dockOben: dockOberkante(r.height) });
  if (wandDa) {
    f.wand.wurzel.style.bottom = `${raum.unten}px`;
    f.wand.wurzel.style.maxHeight = `${raum.maxHoehe}px`;
  }
  if (blattDa) {
    // Auf dem Telefon rückt das Blatt an den unteren Rand - über das Dock von NeonPlan, das
    // sonst die Mitte des Bildes verdeckt (gemessen: drei Knöpfe und die Gruppe «HomePilot»
    // liegen dort in der Bühne). Auf dem Tablet hängt es oben; in beiden Fällen endet es über dem Dock.
    const schmal = r.width < SCHMAL_PX;
    const hoch = Math.min(raum.maxHoehe, r.height - 24);
    f.blatt.wurzel.style.maxHeight = `${Math.max(120, Math.round(hoch))}px`;
    f.blatt.wurzel.style.top = schmal ? 'auto' : '12px';
    f.blatt.wurzel.style.left = blattLinks && !schmal ? '12px' : '50%';
    f.blatt.wurzel.style.transform = blattLinks && !schmal ? 'none' : 'translateX(-50%)';
    f.blatt.wurzel.style.bottom = schmal ? `${raum.unten}px` : 'auto';
  }
}

function wandAuf() {
  const f = fensterSicherstellen();
  if (!f) return;
  if (!f.wand) f.wand = wandBauen();
  if (!f.wand.wurzel.isConnected) ebeneFenster.wurzel.append(f.wand.wurzel);
  const war = wandOffen;
  wandOffen = true;
  if (knopf) knopf.aktiv(true);
  beruehrt();
  hoererAbgleichen();
  fensterAktualisieren();
  fensterLegen();
  protokollNachholen();
  // Frisch nachfragen, wenn die Lage nicht von eben ist.
  if (!war && Date.now() - datenZeit > 4000) abfragen();
  try {
    f.wand.wurzel.focus({ preventScroll: true });
  } catch {
    // Kein Fokus - dann eben nicht.
  }
}

function wandZu() {
  const f = fenster && fenster.wand;
  if (f && f.wurzel.isConnected) f.wurzel.remove();
  wandOffen = false;
  wandGemeldet = false;
  if (knopf) knopf.aktiv(false);
  hoererAbgleichen();
  // Bilder, die nur die Wand zeigte, braucht niemand mehr.
  if (!blattId) bilderLeeren();
}

function wandUmschalten() {
  if (wandOffen) wandZu();
  else wandAuf();
}

function blattAuf(id, links = false) {
  const f = fensterSicherstellen();
  if (!f || !kameraVon(id)) return;
  if (!f.blatt) f.blatt = blattBauen();
  if (!f.blatt.wurzel.isConnected) ebeneFenster.wurzel.append(f.blatt.wurzel);
  const neu = blattId !== id;
  blattId = id;
  blattLinks = links === true;
  beruehrt();
  hoererAbgleichen();
  // Der Kegel dieser Kamera hebt sich ab.
  if (ebeneFaecher) ebeneFaecher.neu();
  blattAktualisieren();
  fensterLegen();
  protokollNachholen();
  // Das Bild sofort, nicht erst im nächsten Takt.
  if (neu && sichtbar()) bilderHolen();
  try {
    f.blatt.wurzel.focus({ preventScroll: true });
  } catch {
    // Kein Fokus.
  }
}

function blattZu() {
  const f = fenster && fenster.blatt;
  if (f && f.wurzel.isConnected) f.wurzel.remove();
  const war = blattId;
  blattId = null;
  blattLinks = false;
  blattGemeldet = null;
  hoererAbgleichen();
  if (war) {
    // Das grosse Bild gehört dem Blatt: freigeben.
    const eintrag = bilder.get(war);
    if (eintrag) bitmapFreigeben(eintrag);
    bilder.delete(war);
    if (ebeneFaecher) ebeneFaecher.neu();
  }
  if (!wandOffen) bilderLeeren();
}

function schalterUmlegen(name) {
  const jetzt = einst();
  if (!(name in jetzt)) return;
  gewaehlt = { ...gewaehlt, [name]: !jetzt[name] };
  einstellungSpeichern();
  neuZeichnen();
  fensterAktualisieren();
  // Wer die Bilder einschaltet, will sie jetzt sehen - und das Öffnen steht dann im Protokoll.
  if (name === 'bilder' && !jetzt.bilder) {
    protokollNachholen();
    if (sichtbar()) bilderHolen();
  }
}

function einstellungSpeichern() {
  speichern(SPEICHER_KEY, JSON.stringify(gewaehlt));
}

// ═════════════════════════════════════════════════════════════════════════
// 7. Einrichten, Berührung, Aufräumen
// ═════════════════════════════════════════════════════════════════════════

/** Am Wandgerät und am geteilten Tablet gilt der Leerlauf. */
function leerlaufGilt() {
  return wandgeraet() || geteilt;
}

function beruehrt() {
  letzteBeruehrung = Date.now();
}

function leerlaufPruefen() {
  if (!(wandOffen || blattId)) return;
  if (!leerlaufVorbei({ gilt: leerlaufGilt(), letzteBeruehrung, jetzt: Date.now() })) return;
  zaehl.leerlauf += 1;
  blattZu();
  wandZu();
}

function hoererAnlegen() {
  if (hoererAn) return;
  hoererAn = true;
  for (const art of ['pointerdown', 'pointermove', 'wheel', 'touchstart', 'keydown']) {
    window.addEventListener(art, beruehrt, { capture: true, passive: true });
  }
}

/**
 * Die Berührungs-Hörer hängen nur dort und nur dann am Fenster, wo sie gebraucht
 * werden: an einem Wandgerät oder geteilten Tablet, solange Wand oder Blatt
 * offen sind (sie stellen die Uhr des Leerlaufs zurück). Auf jedem anderen Gerät
 * und bei zugeklappter Wand hängt nichts am Fenster.
 */
function hoererAbgleichen() {
  if (leerlaufGilt() && (wandOffen || blattId)) hoererAnlegen();
  else hoererAbbauen();
}

function hoererAbbauen() {
  if (!hoererAn) return;
  hoererAn = false;
  for (const art of ['pointerdown', 'pointermove', 'wheel', 'touchstart', 'keydown']) {
    window.removeEventListener(art, beruehrt, { capture: true });
  }
}

function aufraeumenAlles() {
  generation += 1;
  clearTimeout(nachlaufUhr);
  nachlaufUhr = 0;
  bilderLeeren();
  leinwand = null;
  markerKnoten = new Map();
  fenster = null;
  wandOffen = false;
  blattId = null;
  wandGemeldet = false;
  blattGemeldet = null;
  hoererAbbauen();
  if (knopf) knopf.aktiv(false);
}

function takten() {
  leerlaufPruefen();
  const e = einst();
  if (abfrageNoetig({ hatDaten: Boolean(daten), marker: e.marker, wand: wandOffen, blatt: Boolean(blattId) })) abfragen();
}

function einrichten() {
  if (eingerichtet) return;
  eingerichtet = true;
  gewaehlt = einstellungLesen(lesen(SPEICHER_KEY));
  letzteBeruehrung = Date.now();

  // Der Kegel und die Spur liegen über dem Haus und unter den Pins, die Marker und die Fenster ganz oben.
  ebeneFaecher = anmelden('kamera-faecher', {
    schicht: 'vor',
    zeichnen: faecherZeichnen,
    aufraeumen: () => {
      leinwand = null;
    },
  });
  ebeneMarker = anmelden('kamera-marker', {
    schicht: 'oben',
    zeichnen: markerZeichnen,
    aufraeumen: () => {
      markerKnoten = new Map();
    },
  });
  ebeneFenster = anmelden('kamera-fenster', {
    schicht: 'oben',
    zeichnen: fensterLegen,
    aufraeumen: aufraeumenAlles,
  });
  knopf = dockKnopf('kamerablick', {
    name: 'Kamerablick',
    titel: 'Wo die Kameras hängen, was sie zuletzt gemeldet haben und ihr Standbild',
    beiTipp: wandUmschalten,
  });
  lageTakt = takt('kamera-lage', ABFRAGE_MS, takten);
  bildTakt = takt('kamera-bilder', () => (blattId ? BILD_BLATT_MS : BILD_WAND_MS), bilderHolen);
  // «Livebild öffnen» an der Kamerakachel von NeonPlan öffnet das eigene Blatt - und
  // die Meldezeile der Brücke, die sonst nur «Name: Zustand» schriebe, bleibt still.
  if (werkzeug && typeof werkzeug.beiMehrInfo === 'function') {
    abmeldenMehrInfo = werkzeug.beiMehrInfo((id) => {
      if (typeof id !== 'string' || !id.startsWith('camera.') || !kameraVon(id)) return false;
      blattAuf(id, true);
      return true;
    });
  }
}

// ═════════════════════════════════════════════════════════════════════════
// 8. Was die Brücke ruft
// ═════════════════════════════════════════════════════════════════════════

/** Von bruecke.js gerufen, mit dem Werkzeug (Anfrage, Meldezeile, Panel, Wandgerät). */
export function start(mitWerkzeug) {
  if (werkzeug) return;
  werkzeug = mitWerkzeug;
  einrichten();
}

/** Der Zugang pausiert: Wand und Blatt zu, Bilder und Lage vergessen. Die Bühnenhilfe räumt die Ebenen selbst ab. */
export function ruhen() {
  pausiert = true;
  blattId = null;
  wandOffen = false;
  wandGemeldet = false;
  blattGemeldet = null;
  bilderLeeren();
  daten = null;
  datenZeit = 0;
  generation += 1;
  hoererAbbauen();
}

/** Der Zugang ist wieder da. */
export function weiter() {
  if (!werkzeug) return;
  if (pausiert) letzteBeruehrung = Date.now();
  if (sichtbar() && weiterFaellig(pausiert, letzteAbfrage, Date.now())) abfragen();
}

/** Der Zugang ist endgültig weg. */
export function ende() {
  ruhen();
  if (lageTakt) lageTakt.abmelden();
  if (bildTakt) bildTakt.abmelden();
  lageTakt = null;
  bildTakt = null;
  if (abmeldenMehrInfo) abmeldenMehrInfo();
  abmeldenMehrInfo = null;
}

/** Zähler und Zustand für Messungen und Tests (nichts davon geht an den Hub). */
export function diagnose() {
  return {
    einstellung: einst(),
    gewaehlt: { ...gewaehlt },
    geteilt,
    wandOffen,
    blattId,
    hatDaten: Boolean(daten),
    kameras: daten ? daten.kameras.length : 0,
    marker: markerKnoten.size,
    markerSichtbar: [...markerKnoten.values()].filter((m) => m.knopf.style.display !== 'none').length,
    bilder: bilder.size,
    bilderMitBild: [...bilder.values()].filter((b) => b.bitmap).length,
    letzteBeruehrung,
    leerlaufGilt: leerlaufGilt(),
    zaehler: { ...zaehl },
  };
}
