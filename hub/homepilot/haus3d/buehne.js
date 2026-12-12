/**
 * 3D-Haus: die gemeinsame Grundlage der eigenen Erweiterungen (Punkt 784).
 *
 * NeonPlan 3D verkauft Erweiterungen, und HomePilot schaltet keine davon
 * frei (Regel 4 in bruecke.js). Was das Haus darüber hinaus können soll -
 * Kamerabilder, Wetter, Durchsagen, Klang, Bildschirme -, schreibt
 * HomePilot selbst, als eigene Dateien NEBEN bruecke.js und NIE im Ordner
 * neonplan/. Diese Datei ist das, was alle gemeinsam brauchen, damit nicht
 * fünf Schleifen, fünf Beobachter und fünf Knopfreihen nebeneinander auf
 * derselben Bühne laufen:
 *
 *  - EINE Schleife, die den Ebenen den Zustand der Ansicht gibt
 *    (`anmelden`), und die schläft, wenn nichts zu tun ist.
 *  - EINE «Sichtbar?»-Prüfung (`sichtbar`) und EIN Taktgeber (`takt`): Was
 *    abfragt oder zeichnet, fragt hier zuerst. Ein verborgener Rahmen - die
 *    Web-Fassung der App hält das Haus nach dem ersten Besuch mit
 *    display:none am Leben - verursacht damit null Anfragen und null
 *    Zeichnungen.
 *  - EINE Gruppe «HomePilot» im Dock von NeonPlan (`dockKnopf`).
 *  - EIN Aufräumen beim Abmelden (`ruhen`, `ende`): blob:-Adressen frei,
 *    Bilder und Verläufe im Seitenspeicher verworfen, Ebenen weg.
 *
 * Geladen wird die Datei von bruecke.js über die feste Liste ERWEITERUNGEN
 * (nie aus Daten oder Adressen zusammengesetzt); der Hub liefert sie als
 * Einzelroute aus (`EIGENE_SKRIPTE` in api/routes/haus3d.py). Beim Laden
 * geschieht nichts ausser Deklarationen - erst `start` (von der Brücke
 * gerufen) und `anmelden` setzen etwas in Gang. Wer keine Ebene, keinen
 * Takt und keinen Knopf anmeldet, bekommt weder Schleife noch Zeitgeber:
 * Dieses Gerüst ändert am Haus nichts, solange niemand darauf baut.
 *
 * Was NeonPlan zeigt, lesen wir nur - nie schreiben, nie aufrufen. Nicht
 * benutzt werden die Haken der gesperrten Erweiterungen am `viewer`
 * (hub/tests/test_haus3d_waechter.py führt die Namen auf und prüft jede
 * eigene Datei). Eigene Ebenen liegen IN der Bühne (`div.fp3d-stage` im
 * offenen Shadow-Root), eigene Knöpfe im Dock - sonst nirgends.
 *
 * ── Die Schnittstelle für die späteren Stufen ──────────────────────────
 *
 *   start(werkzeug)            Brücke: einmal. Sonst ruft das niemand.
 *   ruhen(grund) / weiter()    Brücke: Zugang pausiert (Zeitfenster, Bremse,
 *                              Seite wird verlassen) / wieder da.
 *   ende(grund)                Brücke: Zugang weg (abgemeldet, kein Zutritt).
 *   anmelden(name, ebene)      Eine Ebene in der Bühne. `ebene`:
 *                                zeichnen(z)       bei jeder Änderung der Ansicht
 *                                aufraeumen(grund) DOM und Speicher frei machen
 *                                gehaengt(wurzel)  die Wurzel hängt an einer (neuen) Bühne.
 *                                                  Es ist dieselbe Wurzel mit denselben Kindern:
 *                                                  zum Neuzeichnen und Aufräumen eigener
 *                                                  Verweise, NICHT zum Neuanlegen von Knoten
 *                                                  (wer dort seine Tabelle leert, zeichnet doppelt)
 *                                schicht           'hinter' (unter dem Haus) | 'vor' (Standard: über
 *                                                  dem Haus, unter Etagenkarten, Knöpfen und Pins)
 *                                                  | 'oben' (über allem, mit z-index)
 *                                braucht           weitere viewer-Felder, die sie liest
 *                              Gibt einen Griff: { wurzel, neu(), abmelden() }.
 *   takt(name, ms, fn)         Ein Abfrage-Takt; läuft nur, wenn das Haus
 *                              sichtbar ist. `ms` darf eine Funktion sein.
 *   sichtbar()                 Steht das Haus vor jemandem?
 *   dockKnopf(id, wahl)        Ein Knopf in der Gruppe «HomePilot».
 *   anfrage(pfad, wahl)        Eine Anfrage an /api/haus3d/ - der Weg der Brücke.
 *   melden(text, art)          Die Meldezeile der Brücke.
 *   blobMerken / blobFreigeben, ablage(name)   Alles, was beim Abmelden weg muss.
 *   lesen / speichern          Der Browser-Speicher, nur Schlüssel aus SPEICHER_SCHLUESSEL.
 *   diagnose()                 Zähler und Zustand, für Messungen und Tests.
 *
 * Der Zustand `z`, den eine Ebene bekommt (alles in Pixeln der Bühne):
 *   buehne, breite, hoehe, dpr
 *   etage        die gewählte Etage - `null`, wenn keine gewählt ist
 *                («Alle Etagen» im Haus mit mehreren Etagen: dort zeigt
 *                NeonPlan keinen Pin, und eine Ebene soll es auch nicht)
 *   raum         die gewählte Raumkennung oder `null`
 *   ruhig        false, solange eine Etage noch gleitet (rund eine Sekunde)
 *   basis(id)    die Höhe der Etage IST (aus group.position.y). `floorBase`
 *                ist das ZIEL, nicht der Ist-Wert: Es springt beim Wechsel in
 *                einem Bild, während die Etage gleitet - wer damit rechnet,
 *                schwebt eine Sekunde lang daneben (gemessen, Punkt 784).
 *   etageSichtbar(id)  Etage da und fast deckend?
 *   projiziere(x, y, z)  Weltpunkt (y absolut, also basis + Höhe im Stockwerk)
 *                      → { x, y, vor } in Pixeln der Bühne
 *   geraete      viewer.devices (nur lesen)
 *   viewer       das Engine-Objekt (nur lesen; die Felder stehen in PROBE_FELDER)
 */

// ── Feste Grössen ─────────────────────────────────────────────────────────

/** Wie oft die Schleife wach ist, wenn die Ansicht ruht (ms). */
const RUHE_TAKT = 300;
/** Wie oft sie nachsieht, solange das Haus nicht zu sehen ist (ms). */
const VERBORGEN_TAKT = 1000;
/** So viele unveränderte Bilder lang bleibt die Schleife im Bildtakt, bevor sie ruht. */
const RUHE_NACH_BILDERN = 12;
/** Ab so viel Abstand zum Ziel gleitet eine Etage noch (Meter). */
const ETAGE_RUHIG = 0.01;
/** Eine Etage, die weniger deckt, zählt nicht als sichtbar (NeonPlan blendet die anderen auf 0,22). */
const ETAGE_DECKT = 0.5;
/** Eine Ebene, deren `zeichnen` so oft in Folge wirft, wird abgeschaltet. */
const FEHLER_HOECHSTENS = 3;
/**
 * Kürzer als eine Sekunde tickt kein Takt. Der Taktgeber soll die Last auf dem
 * Hub begrenzen; ohne Untergrenze liess `takt('x', 0, …)` die Abfrage so oft
 * laufen, wie die Schleife dreht (gemessen: 22 Anfragen in 3 s von einer Seite).
 */
const TAKT_KUERZESTER = 1000;

/**
 * Die Felder des Engine-Objekts `viewer`, auf die sich diese Hilfe stützt
 * (NeonPlan 4.1.2). Die Namen sind nicht verkürzt, aber nicht zugesagt: Bei
 * einer aufgefrischten Fassung kann eines fehlen. `probe` prüft sie bei
 * jeder Auffrischung des Zustands, und fehlt eines, schalten sich die Ebenen
 * still ab, statt falsch zu zeichnen.
 */
export const PROBE_FELDER = Object.freeze([
  'camera', 'devices', 'devicePins', 'viewKey', 'roomId', 'floorId', 'floorBase', 'floors',
]);

/**
 * Welche Schlüssel diese Dateien im Browser ablegen dürfen. Wer einen braucht,
 * trägt ihn hier ein (und in docs/haus3d.md und docs/einstellungen.md), statt
 * `localStorage` selbst anzufassen - der Wächter in
 * hub/tests/test_haus3d_waechter.py lässt den Zugriff nur in dieser Datei zu.
 *
 *   homepilot.haus3d.wetter   Stufe und Blitze der Wetterlage, je Gerät (Punkt 785)
 *   homepilot.haus3d.kamera   Marker, Sichtfeld, Zuletzt bewegt und Bilder des Kamerablicks, je Gerät (Punkt 786)
 *   homepilot.haus3d.bildschirme   Ob das Bildschirmbild im Haus gezeigt wird, je Gerät (Punkt 787)
 *   homepilot.haus3d.durchsage   Lautstärke und «Blatt bleibt offen» der Durchsage, je Gerät (Punkt 788)
 *   homepilot.haus3d.klang   Klang im Haus: aus, ruhig oder bewegt (Karten, Ringe, Linien), je Gerät (Punkt 789)
 */
export const SPEICHER_SCHLUESSEL = Object.freeze(['homepilot.haus3d.wetter', 'homepilot.haus3d.kamera', 'homepilot.haus3d.bildschirme', 'homepilot.haus3d.durchsage', 'homepilot.haus3d.klang']);

// ── Zustand der Hilfe ────────────────────────────────────────────────────

let werkzeug = null;
let ruht = false;
let beendet = false;
let abgeschaltet = null; // null oder der Name des fehlenden viewer-Felds

const ebenen = new Map(); // name → Eintrag
const takte = new Map(); // name → Auftrag
const knoepfe = new Map(); // id → Eintrag
const blobs = new Set();
const ablagen = new Map();
const zaehler = { schritte: 0, zeichnungen: 0, takte: 0, anfragen: 0, anhaengen: 0, fehler: 0 };

let laufend = false;
let rafId = 0;
let uhrId = 0;
let still = 0;
let wecker = null; // { beobachter, io }
let buehneNeu = null; // die Bühne, an der die Ebenen zuletzt hingen
let ansichtKnoten = null; // fp3d-view3d dazu
let ueberlagerung = null; // .fp3d-overlay (das Dock von NeonPlan)
let ioSicht = null; // null: unbekannt (noch keine Meldung oder kein IntersectionObserver)
let letzterStempel = null;
let version = 0;
let beobachtetesPanel = null;
let dockGruppe = null;
let dockOrt = 'keiner';

// ═════════════════════════════════════════════════════════════════════════
// 1. Reine Hilfen (rein, testbar)
// ═════════════════════════════════════════════════════════════════════════

function istMatrix(matrix) {
  const feld = matrix && matrix.elements;
  if (!feld || feld.length !== 16) return false;
  for (let i = 0; i < 16; i += 1) if (!Number.isFinite(feld[i])) return false;
  return true;
}

function istEtage(eintrag) {
  return Boolean(
    eintrag &&
      eintrag.floor &&
      (typeof eintrag.floor.id === 'string' || typeof eintrag.floor.id === 'number') &&
      eintrag.group &&
      eintrag.group.position &&
      Number.isFinite(eintrag.group.position.y),
  );
}

/**
 * Hat das Engine-Objekt die Felder, auf die sich diese Hilfe stützt? (rein,
 * testbar) `null`: alles da. Sonst der Name des ersten Felds, das fehlt oder
 * eine andere Gestalt hat. `braucht` nennt weitere Felder, die eine Ebene liest.
 */
export function probe(viewer, braucht = []) {
  if (!viewer || typeof viewer !== 'object') return 'viewer';
  const kamera = viewer.camera;
  if (!kamera || !istMatrix(kamera.projectionMatrix) || !istMatrix(kamera.matrixWorldInverse)) return 'camera';
  if (!Array.isArray(viewer.devices)) return 'devices';
  const erstes = viewer.devices[0];
  if (erstes !== undefined && (!erstes || !Number.isFinite(erstes.x) || !Number.isFinite(erstes.y) || !Number.isFinite(erstes.z))) {
    return 'devices';
  }
  if (!viewer.devicePins || typeof viewer.devicePins.get !== 'function') return 'devicePins';
  if (!viewer.viewKey || !(viewer.viewKey.length >= 1)) return 'viewKey';
  if (!('roomId' in viewer)) return 'roomId';
  if (!('floorId' in viewer)) return 'floorId';
  if (typeof viewer.floorBase !== 'function') return 'floorBase';
  if (!Array.isArray(viewer.floors) || !viewer.floors.every(istEtage)) return 'floors';
  for (const feld of braucht) if (viewer[feld] === undefined || viewer[feld] === null) return String(feld);
  return null;
}

/**
 * Die gewählte Etage (rein, testbar). Mit mehreren Etagen heisst `floorId ===
 * null` «Alle Etagen»: Dort steht keine Etage im Vordergrund und NeonPlan
 * zeigt keinen Pin (gemessen) - `null` sagt das den Ebenen. Mit nur einer
 * Etage ist es immer diese.
 */
export function gewaehlteEtage(viewer) {
  const kennung = viewer.floorId;
  if (kennung !== null && kennung !== undefined) return kennung;
  return viewer.floors.length === 1 ? viewer.floors[0].floor.id : null;
}

/** Die Höhe einer Etage, wie sie JETZT gezeichnet wird (rein, testbar) - `null`, wenn es sie nicht gibt. */
export function istBasis(viewer, kennung) {
  for (const eintrag of viewer.floors) if (eintrag.floor.id === kennung) return eintrag.group.position.y;
  return null;
}

/** Sind alle Etagen am Ziel? (rein, testbar) Beim Wechsel gleitet die Etage rund eine Sekunde. */
export function etagenRuhig(viewer) {
  for (const eintrag of viewer.floors) {
    if (Math.abs(eintrag.group.position.y - viewer.floorBase(eintrag.floor.id)) > ETAGE_RUHIG) return false;
  }
  return true;
}

/** Ist diese Etage da und deckt sie fast? (rein, testbar) */
export function etageDeckt(viewer, kennung) {
  for (const eintrag of viewer.floors) {
    if (eintrag.floor.id !== kennung) continue;
    if (eintrag.group.visible === false) return false;
    return typeof eintrag.o !== 'number' || eintrag.o > ETAGE_DECKT;
  }
  return false;
}

/**
 * Ein Weltpunkt als Punkt der Bühne (rein, testbar), mit den Matrizen, die
 * NeonPlan beim letzten Zeichnen berechnet hat - also genau das, was auf dem
 * Bildschirm steht. `vor` ist falsch, wenn der Punkt hinter der Kamera liegt.
 */
export function projizieren(kamera, x, y, z, breite, hoehe) {
  const p = kamera.projectionMatrix.elements;
  const m = kamera.matrixWorldInverse.elements;
  const vx = m[0] * x + m[4] * y + m[8] * z + m[12];
  const vy = m[1] * x + m[5] * y + m[9] * z + m[13];
  const vz = m[2] * x + m[6] * y + m[10] * z + m[14];
  const vw = m[3] * x + m[7] * y + m[11] * z + m[15];
  const cx = p[0] * vx + p[4] * vy + p[8] * vz + p[12] * vw;
  const cy = p[1] * vx + p[5] * vy + p[9] * vz + p[13] * vw;
  const cw = p[3] * vx + p[7] * vy + p[11] * vz + p[15] * vw;
  return { x: ((cx / cw + 1) / 2) * breite, y: ((1 - cy / cw) / 2) * hoehe, vor: cw > 0 };
}

/**
 * Steht das Haus vor jemandem? (rein, testbar) Drei Dinge müssen stimmen: Das
 * Dokument ist sichtbar, die Bühne hat eine Fläche, und der
 * IntersectionObserver sieht sie. Nur `visibilityState` reicht nicht: Ein
 * Rahmen mit display:none lässt es auf «visible» und `requestAnimationFrame`
 * weiterlaufen (gemessen) - dort hilft nur die Fläche. `schnitt` ist `null`,
 * solange der Beobachter noch nichts gemeldet hat oder es ihn nicht gibt.
 */
export function istSichtbar({ stand, breite, hoehe, schnitt }) {
  return stand === 'visible' && breite > 0 && hoehe > 0 && schnitt !== false;
}

/** Ist ein Auftrag des Taktgebers dran? (rein, testbar) */
export function faellig(zuletzt, ms, jetzt) {
  return jetzt - zuletzt >= ms;
}

/** Ob zwei Stempel der Ansicht dasselbe Bild bedeuten (rein, testbar). */
export function stempelGleich(a, b) {
  if (!a || !b || a.etage !== b.etage || a.raum !== b.raum || a.geraete !== b.geraete) return false;
  if (a.zahlen.length !== b.zahlen.length) return false;
  for (let i = 0; i < a.zahlen.length; i += 1) if (a.zahlen[i] !== b.zahlen[i]) return false;
  return true;
}

function stempelNehmen(viewer, breite, hoehe, dpr) {
  const zahlen = [];
  const schluessel = viewer.viewKey;
  for (let i = 0; i < schluessel.length; i += 1) zahlen.push(schluessel[i]);
  for (const eintrag of viewer.floors) {
    zahlen.push(eintrag.group.position.y, typeof eintrag.o === 'number' ? eintrag.o : 0, eintrag.group.visible === false ? 0 : 1);
  }
  zahlen.push(breite, hoehe, dpr, version);
  return { zahlen, etage: viewer.floorId ?? null, raum: viewer.roomId ?? null, geraete: viewer.devices };
}

// ═════════════════════════════════════════════════════════════════════════
// 2. Anmelden bei der Brücke
// ═════════════════════════════════════════════════════════════════════════

/**
 * Von bruecke.js einmal gerufen, mit dem Werkzeug: `anfrage` (der Weg an den
 * Hub, mit Frist und Absageprüfung), `melden` (die Meldezeile) und `panel`
 * (das Element der Oberfläche oder null). Mehr gibt die Brücke nicht her.
 */
export function start(mitWerkzeug) {
  if (werkzeug || beendet) return;
  werkzeug = mitWerkzeug;
  // Eine Ebene, ein Takt oder ein Knopf, die sich vor dem Start gemeldet haben,
  // warten darauf (die Reihenfolge der Dateien in der Liste ist nicht zugesagt).
  anlaufen();
}

function brauchtWerkzeug() {
  if (!werkzeug) throw new Error('Die Bühnenhilfe ist noch nicht gestartet.');
  return werkzeug;
}

/** Eine Anfrage an /api/haus3d/ - nie ein eigenes `fetch`, die Brücke ist der einzige Weg. */
export async function anfrage(pfad, wahl) {
  zaehler.anfragen += 1;
  return brauchtWerkzeug().anfrage(pfad, wahl);
}

export function melden(text, art) {
  brauchtWerkzeug().melden(text, art);
}

// ═════════════════════════════════════════════════════════════════════════
// 3. Speicher, der beim Abmelden weg muss
// ═════════════════════════════════════════════════════════════════════════

/** Eine blob:-Adresse vormerken, damit das Abmelden sie freigibt. Gibt die Adresse zurück. */
export function blobMerken(adresse) {
  blobs.add(adresse);
  return adresse;
}

export function blobFreigeben(adresse) {
  if (!blobs.delete(adresse)) return;
  try {
    URL.revokeObjectURL(adresse);
  } catch {
    // Schon weg.
  }
}

/**
 * Ein Platz im Seitenspeicher für Bilder, Verläufe, Aufträge - eine Karte je
 * Name. Alles darin ist beim Abmelden weg; wer etwas Längerlebiges hält,
 * legt es hier ab und nirgends sonst.
 */
export function ablage(name) {
  if (!ablagen.has(name)) ablagen.set(name, new Map());
  return ablagen.get(name);
}

/** Aus dem Browser-Speicher lesen - nur Schlüssel aus SPEICHER_SCHLUESSEL. */
export function lesen(schluessel) {
  schluesselPruefen(schluessel);
  try {
    return localStorage.getItem(schluessel);
  } catch {
    return null;
  }
}

export function speichern(schluessel, wert) {
  schluesselPruefen(schluessel);
  try {
    localStorage.setItem(schluessel, String(wert));
  } catch {
    // Ohne Speicher gilt die Einstellung bis zum Neuladen.
  }
}

function schluesselPruefen(schluessel) {
  if (!SPEICHER_SCHLUESSEL.includes(schluessel)) {
    throw new Error(`Der Schlüssel «${schluessel}» steht nicht in SPEICHER_SCHLUESSEL.`);
  }
}

// ═════════════════════════════════════════════════════════════════════════
// 4. Die Bühne finden und Ebenen daran hängen
// ═════════════════════════════════════════════════════════════════════════

function el(tag, css, text) {
  const knoten = document.createElement(tag);
  if (css) knoten.style.cssText = css;
  if (text !== undefined && text !== null) knoten.textContent = text;
  return knoten;
}

function panelNehmen() {
  try {
    return werkzeug && werkzeug.panel ? werkzeug.panel() : null;
  } catch {
    return null;
  }
}

/**
 * Wo steht das Haus gerade? Die Bühne (`div.fp3d-stage`) liegt in der
 * verschachtelten Wurzel von `fp3d-view3d`; das Dock (`.fp3d-overlay`) in der
 * Wurzel des Panels. Beim Wechsel Editor → 3D baut NeonPlan beides neu
 * (gemessen) - darum wird bei jedem Schritt nachgesehen, ob die gemerkten
 * Knoten noch im Dokument stehen, statt ihnen zu vertrauen.
 */
function ansichtFinden() {
  const panel = panelNehmen();
  const leer = { panel, ansicht: null, buehne: null, ueberlagerung: null, viewer: null };
  if (!panel || !panel.shadowRoot) return leer;
  const wurzel = panel.shadowRoot;
  const ansicht = ansichtKnoten && ansichtKnoten.isConnected ? ansichtKnoten : wurzel.querySelector('fp3d-view3d');
  if (!ansicht || !ansicht.shadowRoot) return { ...leer, ueberlagerung: dockNehmen(wurzel) };
  const buehne =
    buehneNeu && buehneNeu.isConnected && ansicht === ansichtKnoten
      ? buehneNeu
      : ansicht.shadowRoot.querySelector('.fp3d-stage');
  return { panel, ansicht, buehne, ueberlagerung: dockNehmen(wurzel), viewer: ansicht.viewer };
}

function dockNehmen(wurzel) {
  return ueberlagerung && ueberlagerung.isConnected ? ueberlagerung : wurzel.querySelector('.fp3d-overlay');
}

function wurzelAnhaengen(eintrag, buehne) {
  const { wurzel, schicht } = eintrag;
  if (wurzel.parentNode === buehne) return;
  if (schicht === 'hinter') {
    // Vor dem WebGL-Bild (es hat Alpha): Die Ebene liegt hinter dem Haus.
    buehne.insertBefore(wurzel, buehne.querySelector('canvas.fp3d-canvas') || buehne.querySelector('.fp3d-labels'));
  } else if (schicht === 'oben') {
    buehne.append(wurzel);
  } else {
    // Über dem Haus, aber unter den Etagenkarten (`nav.fp3d-thumbs`), den Knöpfen
    // der Bühne und den Pins (`.fp3d-labels`): Die Stapelfolge ist die der
    // Knoten, und gemessen (390 pt) lag ein Ring, direkt vor die Pins gehängt,
    // über den Etagenkarten. `querySelector` mit zwei Mustern findet das
    // erste in Dokumentreihenfolge - die Karten kommen vor den Pins.
    buehne.insertBefore(wurzel, buehne.querySelector('nav.fp3d-thumbs, .fp3d-labels'));
  }
  zaehler.anhaengen += 1;
  eintrag.schmutzig = true;
  if (typeof eintrag.ebene.gehaengt === 'function') {
    try {
      eintrag.ebene.gehaengt(wurzel);
    } catch {
      // Eine Ebene, die sich nicht hängen lässt, darf die übrigen nicht aufhalten.
    }
  }
}

function dockAnhaengen(ueber, buehne) {
  if (!dockGruppe) return;
  // Bevorzugt in das Dock von NeonPlan (ein Flex-Feld, das umbricht). Fehlt es
  // - eine aufgefrischte Fassung hat es verschoben -, eine eigene kleine Leiste
  // in der Bühne: Die Knöpfe sollen nie davon abhängen.
  if (ueber) {
    if (dockGruppe.parentNode === ueber) return;
    ueber.append(dockGruppe);
    dockGruppe.style.cssText = `${GRUPPE_STIL};display:${knoepfe.size ? 'flex' : 'none'}`;
    dockOrt = 'dock';
  } else if (buehne) {
    if (dockGruppe.parentNode === buehne) return;
    buehne.append(dockGruppe);
    dockGruppe.style.cssText = `${GRUPPE_STIL};display:${knoepfe.size ? 'flex' : 'none'};position:absolute;right:12px;bottom:12px;z-index:5;max-width:calc(100% - 24px)`;
    dockOrt = 'leiste';
  }
}

function neueBuehne(ansicht, buehne, ueber) {
  buehneNeu = buehne;
  ansichtKnoten = ansicht;
  ueberlagerung = ueber;
  letzterStempel = null;
  if (wecker && wecker.io) {
    wecker.io.disconnect();
    ioSicht = null;
    if (buehne) wecker.io.observe(buehne);
  }
}

// ═════════════════════════════════════════════════════════════════════════
// 5. Ebenen
// ═════════════════════════════════════════════════════════════════════════

const NAME = /^[a-z][a-z0-9-]{1,30}$/;

/**
 * Eine Ebene in der Bühne anmelden. Sie bekommt eine eigene Wurzel
 * (`div[data-hp-ebene]`, pointer-events:none - Ziehen, Rad und Tippen gehen
 * durch zum Haus; was Eingaben fangen soll, setzt `pointer-events:auto` an
 * sich selbst), die die Hilfe an jede neue Bühne hängt. Die Ebene zeichnet
 * nur, wenn das Haus sichtbar ist und sich etwas geändert hat.
 */
export function anmelden(name, ebene) {
  if (typeof name !== 'string' || !NAME.test(name)) throw new Error(`Ungültiger Name für eine Ebene: ${String(name)}`);
  if (!ebene || typeof ebene.zeichnen !== 'function') throw new Error('Eine Ebene braucht zeichnen(z).');
  if (beendet) return { wurzel: null, neu() {}, abmelden() {} };
  if (ebenen.has(name)) abmelden(name);
  const schicht = ebene.schicht === 'hinter' || ebene.schicht === 'oben' ? ebene.schicht : 'vor';
  const wurzel = el(
    'div',
    `position:absolute;inset:0;pointer-events:none${schicht === 'oben' ? ';z-index:5' : ''}`,
  );
  wurzel.setAttribute('data-hp-ebene', name);
  const eintrag = {
    name,
    ebene,
    schicht,
    wurzel,
    braucht: Array.isArray(ebene.braucht) ? ebene.braucht.slice() : [],
    schmutzig: true,
    fehler: 0,
    tot: false,
    gesperrt: null,
  };
  ebenen.set(name, eintrag);
  anlaufen();
  return {
    wurzel,
    neu() {
      eintrag.schmutzig = true;
      wachen();
    },
    abmelden() {
      abmelden(name);
    },
  };
}

// ── Fenster, die sich einen Platz teilen ─────────────────────────────────

const fensterNamen = new Map(); // name → schliessen

/**
 * Ein Fenster, das über dem Dock sitzt, trägt sich hier ein (Wetterlage und
 * Kamerawand liegen am selben Platz). Geht eines auf, ruft es `geoeffnet()`, und
 * jedes **andere** eingetragene Fenster schliesst sich: Sonst lag eines unter dem
 * anderen, und der Text des unteren schimmerte durch (gemessen). Die Hilfe kennt
 * die Fenster nicht - sie ruft nur, was ihr jedes Fenster zum Schliessen gibt.
 * Gibt `{ geoeffnet, abmelden }` zurück.
 */
export function fensterGruppe(name, schliessen) {
  if (typeof name !== 'string' || !NAME.test(name)) throw new Error(`Ungültiger Name für ein Fenster: ${String(name)}`);
  if (typeof schliessen !== 'function') throw new Error('Ein Fenster braucht eine Funktion zum Schliessen.');
  fensterNamen.set(name, schliessen);
  return {
    geoeffnet() {
      for (const [anderes, zu] of fensterNamen) {
        if (anderes === name) continue;
        try {
          zu();
        } catch {
          // Ein Fenster, das sich nicht schliessen lässt, hält die anderen nicht auf.
        }
      }
    },
    abmelden() {
      if (fensterNamen.get(name) === schliessen) fensterNamen.delete(name);
    },
  };
}

export function abmelden(name) {
  const eintrag = ebenen.get(name);
  if (!eintrag) return;
  ebenen.delete(name);
  ebeneAufraeumen(eintrag, 'abgemeldet');
  eintrag.wurzel.remove();
  eintrag.tot = true;
  stoppenWennLeer();
}

function ebeneAufraeumen(eintrag, grund) {
  if (typeof eintrag.ebene.aufraeumen === 'function') {
    try {
      eintrag.ebene.aufraeumen(grund);
    } catch {
      // Beim Aufräumen darf nichts mehr schiefgehen können, was die übrigen aufhält.
    }
  }
  eintrag.wurzel.replaceChildren();
}

function ebenenZeichnen(viewer, buehne, geaendert) {
  const rechteck = buehne.getBoundingClientRect();
  const breite = rechteck.width;
  const hoehe = rechteck.height;
  const etage = gewaehlteEtage(viewer);
  let zustand = null;
  const zustandBauen = () => {
    if (zustand) return zustand;
    const kamera = viewer.camera;
    zustand = {
      buehne,
      breite,
      hoehe,
      dpr: window.devicePixelRatio || 1,
      etage,
      raum: viewer.roomId ?? null,
      ruhig: etagenRuhig(viewer),
      basis: (kennung) => istBasis(viewer, kennung),
      etageSichtbar: (kennung) => etageDeckt(viewer, kennung),
      projiziere: (x, y, z) => projizieren(kamera, x, y, z, breite, hoehe),
      geraete: viewer.devices,
      viewer,
    };
    return zustand;
  };
  for (const eintrag of [...ebenen.values()]) {
    if (eintrag.tot) continue;
    try {
      wurzelAnhaengen(eintrag, buehne);
    } catch {
      // `insertBefore` wirft, wenn eine aufgefrischte Fassung von NeonPlan die
      // Knoten verschachtelt hat: Das trifft nur diese Ebene, nicht die Schleife.
      ebeneFehlgeschlagen(eintrag);
      continue;
    }
    const fehlt = eintrag.braucht.find((feld) => viewer[feld] === undefined || viewer[feld] === null);
    if (fehlt !== undefined) {
      // Ein Feld, das diese Ebene zusätzlich liest, fehlt: nur sie schaltet sich ab.
      if (eintrag.gesperrt === null) {
        eintrag.gesperrt = String(fehlt);
        ebeneAufraeumen(eintrag, 'probe');
      }
      continue;
    }
    if (eintrag.gesperrt !== null) {
      eintrag.gesperrt = null;
      eintrag.schmutzig = true;
    }
    if (!geaendert && !eintrag.schmutzig) continue;
    eintrag.schmutzig = false;
    try {
      eintrag.ebene.zeichnen(zustandBauen());
      eintrag.fehler = 0;
      zaehler.zeichnungen += 1;
    } catch {
      ebeneFehlgeschlagen(eintrag);
    }
  }
}

/**
 * Eine Ebene ist gescheitert (Anhängen oder Zeichnen): beim nächsten Bild noch
 * einmal, nach `FEHLER_HOECHSTENS` Fehlern in Folge abgemeldet. Eine Ebene,
 * die immer wieder wirft, soll das Haus nicht bei jedem Bild mit Fehlern
 * fluten; die übrigen laufen weiter.
 */
function ebeneFehlgeschlagen(eintrag) {
  eintrag.fehler += 1;
  zaehler.fehler += 1;
  if (eintrag.fehler >= FEHLER_HOECHSTENS) abmelden(eintrag.name);
  else eintrag.schmutzig = true;
}

// ═════════════════════════════════════════════════════════════════════════
// 6. Taktgeber
// ═════════════════════════════════════════════════════════════════════════

/**
 * Ein Abfrage-Takt. `ms` ist eine Zahl oder eine Funktion, die sie liefert
 * (Klang fragt bei offener Karte alle 5 s, sonst alle 30 s). Der Takt läuft
 * NUR, wenn das Haus sichtbar ist (`sichtbar`) und der Zugang gilt; was in der
 * Zwischenzeit fällig wurde, läuft danach einmal und nicht nachgeholt. Ein
 * Auftrag, der noch läuft, wird nicht zum zweiten Mal gestartet. `fn` darf
 * ein Versprechen geben; ein Fehler darin bleibt ohne Folgen für die übrigen.
 */
export function takt(name, ms, fn, wahl = {}) {
  if (typeof name !== 'string' || !NAME.test(name)) throw new Error(`Ungültiger Name für einen Takt: ${String(name)}`);
  if (typeof fn !== 'function') throw new Error('Ein Takt braucht eine Funktion.');
  if (beendet) return { aendern() {}, abmelden() {} };
  const auftrag = { name, ms, fn, zuletzt: wahl.sofort === false ? Date.now() : 0, laeuft: false };
  takte.set(name, auftrag);
  anlaufen();
  return {
    aendern(neu) {
      auftrag.ms = neu;
    },
    abmelden() {
      takte.delete(name);
      stoppenWennLeer();
    },
  };
}

function takteAbarbeiten() {
  if (!takte.size) return;
  const jetzt = Date.now();
  for (const auftrag of [...takte.values()]) {
    if (auftrag.laeuft) continue;
    // `ms` ist Code der Erweiterung (Klang gibt eine Funktion): Wirft sie, trifft
    // es nur diesen Takt - nicht die Schleife, die auch alle Ebenen zeichnet.
    let ms;
    try {
      ms = Math.max(TAKT_KUERZESTER, typeof auftrag.ms === 'function' ? Number(auftrag.ms()) : Number(auftrag.ms));
    } catch {
      zaehler.fehler += 1;
      continue;
    }
    if (!Number.isFinite(ms) || !faellig(auftrag.zuletzt, ms, jetzt)) continue;
    auftrag.zuletzt = jetzt;
    auftrag.laeuft = true;
    zaehler.takte += 1;
    let ergebnis;
    try {
      ergebnis = auftrag.fn();
    } catch {
      auftrag.laeuft = false;
      continue;
    }
    Promise.resolve(ergebnis)
      .catch(() => {})
      .finally(() => {
        auftrag.laeuft = false;
      });
  }
}

// ═════════════════════════════════════════════════════════════════════════
// 7. Sichtbar?
// ═════════════════════════════════════════════════════════════════════════

/**
 * Steht das Haus jetzt vor jemandem? Die eine Frage, die jede Ebene und jede
 * Abfrage stellt. Ohne Bühne (Editor, noch nicht geladen) ist die Antwort nein.
 */
export function sichtbar() {
  if (!laeuftWirklich()) return false;
  const { buehne } = ansichtFinden();
  return buehneSichtbar(buehne);
}

function buehneSichtbar(buehne) {
  if (!buehne) return false;
  const rechteck = buehne.getBoundingClientRect();
  return istSichtbar({
    stand: document.visibilityState,
    breite: rechteck.width,
    hoehe: rechteck.height,
    schnitt: ioSicht,
  });
}

function laeuftWirklich() {
  return Boolean(werkzeug) && !ruht && !beendet;
}

// ═════════════════════════════════════════════════════════════════════════
// 8. Die Schleife
// ═════════════════════════════════════════════════════════════════════════

function gibtArbeit() {
  return ebenen.size > 0 || takte.size > 0 || knoepfe.size > 0;
}

function anlaufen() {
  if (laufend || !laeuftWirklich() || !gibtArbeit()) return;
  laufend = true;
  still = 0;
  ueberwachungAnlegen();
  wachen();
}

function stoppenWennLeer() {
  if (!laufend || gibtArbeit()) return;
  anhalten();
}

function anhalten() {
  laufend = false;
  clearTimeout(uhrId);
  uhrId = 0;
  if (rafId) cancelAnimationFrame(rafId);
  rafId = 0;
  ueberwachungAbbauen();
}

/**
 * Eine Berührung, ein Hinweis von NeonPlans Panel oder ein Wechsel der
 * Sichtbarkeit weckt die Schleife sofort - sonst hinge der erste Zug des
 * Fingers bis zu einer Ruhe-Pause hinterher. Sie trägt sich NACH dem Bild
 * ein (Zeitgeber, dann `requestAnimationFrame`): Dann steht NeonPlans eigener
 * Bildabruf davor, und wir lesen die Matrizen des Bildes, das eben gezeichnet
 * wurde, nicht des vorigen.
 */
function wachen() {
  still = 0;
  if (!laufend || rafId) return;
  clearTimeout(uhrId);
  uhrId = setTimeout(() => {
    uhrId = 0;
    if (!laufend || rafId) return;
    rafId = requestAnimationFrame(schritt);
  }, 0);
}

function ueberwachungAnlegen() {
  if (wecker) return;
  wecker = { io: null, mo: null, ereignisse: [] };
  for (const art of ['pointerdown', 'pointermove', 'pointerup', 'wheel', 'touchstart', 'keydown']) {
    window.addEventListener(art, wachen, { capture: true, passive: true });
    wecker.ereignisse.push(art);
  }
  document.addEventListener('visibilitychange', wachen);
  if (typeof IntersectionObserver === 'function') {
    wecker.io = new IntersectionObserver((meldungen) => {
      const letzte = meldungen[meldungen.length - 1];
      if (letzte) ioSicht = letzte.isIntersecting;
      wachen();
    });
    if (buehneNeu) wecker.io.observe(buehneNeu);
  }
}

function ueberwachungAbbauen() {
  if (!wecker) return;
  for (const art of wecker.ereignisse) window.removeEventListener(art, wachen, { capture: true });
  document.removeEventListener('visibilitychange', wachen);
  if (wecker.io) wecker.io.disconnect();
  if (wecker.mo) wecker.mo.disconnect();
  wecker = null;
  beobachtetesPanel = null;
  ioSicht = null;
}

/** Hört am Panel von NeonPlan mit, ob Ansicht oder Dock neu gebaut werden (Editor → 3D). */
function panelBeobachten(panel) {
  if (!wecker || typeof MutationObserver !== 'function') return;
  if (panel === beobachtetesPanel) return;
  if (wecker.mo) wecker.mo.disconnect();
  beobachtetesPanel = panel;
  if (!panel || !panel.shadowRoot) return;
  // Nur ein Flag und ein Wecken - die Arbeit macht der nächste Schritt.
  wecker.mo = new MutationObserver(() => wachen());
  wecker.mo.observe(panel.shadowRoot, { childList: true, subtree: true });
}

/**
 * Ein Schritt der Schleife: finden, was da ist; wenn niemand hinsieht,
 * schlafen; sonst Probe, Vergleich mit dem letzten Bild, Zeichnen, Takte.
 *
 * Der Schritt trägt den nächsten IMMER ein, auch wenn etwas in ihm wirft
 * (eine Funktion einer Erweiterung, ein Knoten, den NeonPlan anders gehängt
 * hat): Es ist EINE Schleife für alle Ebenen, und eine unbehandelte
 * Ausnahme hätte ohne den nächsten Eintrag alle zugleich stillgelegt
 * (gemessen: ein werfendes `ms` eines Takts hielt das Zeichnen an). Nach
 * einem Fehler geht es im ruhigen Takt weiter, damit ein dauernder Fehler
 * nicht im Bildtakt läuft.
 */
function schritt() {
  rafId = 0;
  uhrId = 0;
  if (!laufend || !laeuftWirklich()) return;
  zaehler.schritte += 1;
  let wie = 'ruhe';
  try {
    wie = schrittMachen();
  } catch {
    zaehler.fehler += 1;
    // Was in diesem Schritt an der Ansicht geändert war, ist nicht gezeichnet:
    // Der nächste Schritt soll es als Änderung sehen, nicht als «unverändert».
    letzterStempel = null;
  }
  naechsterSchritt(wie);
}

/**
 * Trägt den nächsten Schritt ein: `bild` (nach dem nächsten Bild), `ruhe`
 * oder `verborgen` (langsamer). Hat ein Wecker (`wachen`) im Schritt schon
 * einen eingetragen, bleibt es dabei - sonst liefen zwei.
 */
function naechsterSchritt(wie) {
  if (!laufend || uhrId || rafId) return;
  if (wie === 'bild') {
    // Wieder NACH dem Bild eintragen (siehe `wachen`).
    uhrId = setTimeout(() => {
      uhrId = 0;
      if (laufend && !rafId) rafId = requestAnimationFrame(schritt);
    }, 0);
  } else {
    uhrId = setTimeout(schritt, wie === 'verborgen' ? VERBORGEN_TAKT : RUHE_TAKT);
  }
}

/** Der Inhalt eines Schritts (ohne das Eintragen des nächsten): `bild`, `ruhe` oder `verborgen`. */
function schrittMachen() {
  const lage = ansichtFinden();
  panelBeobachten(lage.panel);
  if (lage.buehne !== buehneNeu || lage.ueberlagerung !== ueberlagerung) {
    neueBuehne(lage.ansicht, lage.buehne, lage.ueberlagerung);
  }
  // Das Dock hängt auch dann, wenn das Haus gerade nicht zu sehen ist - sonst
  // fehlt es, wenn es wieder auftaucht.
  dockAnhaengen(lage.ueberlagerung, lage.buehne);
  if (!lage.buehne || !buehneSichtbar(lage.buehne)) return 'verborgen';
  takteAbarbeiten();
  const viewer = lage.viewer;
  // Die Ansicht steht, ihr Engine-Objekt noch nicht: noch nicht da ist kein Fehler.
  if (!viewer) return 'ruhe';
  const fehlt = probe(viewer);
  if (fehlt !== null) {
    if (abgeschaltet === null) {
      abgeschaltet = fehlt;
      for (const eintrag of ebenen.values()) ebeneAufraeumen(eintrag, 'probe');
      try {
        console.warn(`3D-Haus: Das Feld «${fehlt}» der Oberfläche fehlt - die eigenen Ebenen ruhen.`);
      } catch {
        // Keine Konsole.
      }
    }
    return 'ruhe';
  }
  if (abgeschaltet !== null) {
    abgeschaltet = null;
    for (const eintrag of ebenen.values()) eintrag.schmutzig = true;
  }
  const rechteck = lage.buehne.getBoundingClientRect();
  const stempel = stempelNehmen(viewer, rechteck.width, rechteck.height, window.devicePixelRatio || 1);
  let geaendert = false;
  if (!stempelGleich(stempel, letzterStempel)) {
    letzterStempel = stempel;
    geaendert = true;
    still = 0;
  } else {
    still += 1;
  }
  ebenenZeichnen(viewer, lage.buehne, geaendert);
  // Im Bildtakt, solange sich etwas bewegt hat.
  return still < RUHE_NACH_BILDERN ? 'bild' : 'ruhe';
}

// ═════════════════════════════════════════════════════════════════════════
// 9. Das Dock: die Gruppe «HomePilot»
// ═════════════════════════════════════════════════════════════════════════

// Die Gruppe bricht um, statt aus dem Fenster zu laufen: Mit vier Knöpfen
// (Kamerablick, Durchsage, Klang, Wetterlage) ist sie rund 430 px breit (mit fünf
// Knöpfen rund 550 px) und
// ragte auf dem Telefon (390 px) und im schmalen Fenster (320 px) beidseitig
// hinaus (gemessen). `max-width:100%` bezieht sich auf das Dock von NeonPlan
// beziehungsweise - in der Ausweichleiste - auf die Bühne.
const GRUPPE_STIL =
  'display:flex;flex-wrap:wrap;align-items:center;gap:4px 6px;pointer-events:auto;min-height:34px;' +
  'box-sizing:border-box;max-width:100%;padding:4px 5px 4px 12px;border-radius:17px;' +
  'border:1px solid rgba(255,196,120,.45);' +
  'background:rgba(14,21,38,.86);box-shadow:0 8px 30px rgba(0,0,0,.5);color:#e6eefc;' +
  'font:500 13px Figtree,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif';
const NAME_STIL = 'font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:rgba(255,196,120,.9)';
const KNOPF_STIL =
  'font:inherit;color:inherit;border:0;border-radius:999px;padding:5px 11px;cursor:pointer;' +
  'background:rgba(255,255,255,.08);min-height:26px';
const KNOPF_AKTIV_STIL = 'background:rgba(255,196,120,.9);color:#1a1206';

function dockBauen() {
  if (dockGruppe) return;
  dockGruppe = el('div', GRUPPE_STIL);
  dockGruppe.setAttribute('data-hp-dock', '1');
  dockGruppe.setAttribute('role', 'group');
  dockGruppe.setAttribute('aria-label', 'HomePilot');
  dockGruppe.append(el('span', NAME_STIL, 'HomePilot'));
  dockGruppe.style.display = 'none';
}

/**
 * Ein Knopf in der Gruppe «HomePilot» im Dock von NeonPlan. `wahl`: `name`
 * (was draufsteht - eigene Wörter, nie die Namen der gesperrten Menüpunkte
 * von NeonPlan oder der Erweiterungen, die es verkauft), `titel` (Hinweis beim
 * Verweilen), `beiTipp`. Die Gruppe zeigt sich erst mit dem ersten Knopf. Gibt
 * einen Griff: { element, aktiv(wahr/falsch), entfernen() }.
 */
export function dockKnopf(id, wahl) {
  if (typeof id !== 'string' || !NAME.test(id)) throw new Error(`Ungültige Kennung für einen Knopf: ${String(id)}`);
  if (!wahl || typeof wahl.name !== 'string' || !wahl.name.trim()) throw new Error('Ein Knopf braucht einen Namen.');
  if (beendet) return { element: null, aktiv() {}, entfernen() {} };
  dockBauen();
  if (knoepfe.has(id)) entfernenKnopf(id);
  const knopf = el('button', KNOPF_STIL, wahl.name.trim());
  knopf.type = 'button';
  knopf.setAttribute('data-hp-dock-knopf', id);
  if (wahl.titel) knopf.title = wahl.titel;
  knopf.addEventListener('click', (ereignis) => {
    ereignis.stopPropagation();
    if (typeof wahl.beiTipp === 'function') wahl.beiTipp(ereignis);
  });
  dockGruppe.append(knopf);
  dockGruppe.style.display = 'flex';
  knoepfe.set(id, { id, knopf });
  anlaufen();
  wachen();
  return {
    element: knopf,
    aktiv(an) {
      knopf.style.cssText = an ? `${KNOPF_STIL};${KNOPF_AKTIV_STIL}` : KNOPF_STIL;
      knopf.setAttribute('aria-pressed', an ? 'true' : 'false');
    },
    entfernen() {
      entfernenKnopf(id);
    },
  };
}

function entfernenKnopf(id) {
  const eintrag = knoepfe.get(id);
  if (!eintrag) return;
  eintrag.knopf.remove();
  knoepfe.delete(id);
  if (dockGruppe && !knoepfe.size) dockGruppe.style.display = 'none';
  stoppenWennLeer();
}

// ═════════════════════════════════════════════════════════════════════════
// 10. Aufräumen
// ═════════════════════════════════════════════════════════════════════════

function allesAufraeumen(grund) {
  for (const eintrag of ebenen.values()) {
    ebeneAufraeumen(eintrag, grund);
    eintrag.wurzel.remove();
    eintrag.schmutzig = true;
  }
  for (const adresse of [...blobs]) blobFreigeben(adresse);
  // Die Karten bleiben, ihr Inhalt nicht: Wer eine in der Hand hält, schreibt
  // sonst nach dem Wiederaufnehmen in eine, die niemand mehr leert.
  for (const karte of ablagen.values()) karte.clear();
  for (const auftrag of takte.values()) auftrag.laeuft = false;
  if (dockGruppe) dockGruppe.remove();
  letzterStempel = null;
}

/**
 * Der Zugang pausiert (Zeitfenster zu, Bremse, die Seite wird verlassen):
 * Schleife und Takte halten an, Bilder und Speicher sind frei, die Ebenen
 * räumen auf und hängen nicht mehr an der Bühne. Bleiben angemeldet - kommt
 * der Zugang wieder (`weiter`), hängen sie sich von selbst neu.
 */
export function ruhen(grund = 'ruhen') {
  if (beendet || ruht) return;
  ruht = true;
  anhalten();
  allesAufraeumen(grund);
}

/** Der Hub gibt wieder heraus: Was `ruhen` angehalten hat, läuft wieder an. */
export function weiter() {
  if (beendet || !ruht) return;
  ruht = false;
  anlaufen();
}

/**
 * Der Zugang ist endgültig weg (abgemeldet, kein Zutritt): Alles wie bei
 * `ruhen`, dazu werden Ebenen, Takte und Knöpfe abgemeldet. Danach tut jede
 * Anmeldung nichts mehr - die Seite verlangt ein neues Öffnen aus HomePilot.
 */
export function ende(grund = 'ende') {
  if (beendet) return;
  anhalten();
  allesAufraeumen(grund);
  ebenen.clear();
  takte.clear();
  knoepfe.clear();
  fensterNamen.clear();
  dockGruppe = null;
  beendet = true;
  ruht = true;
}

// ═════════════════════════════════════════════════════════════════════════
// 11. Für Messungen und Tests
// ═════════════════════════════════════════════════════════════════════════

export function diagnose() {
  return {
    gestartet: Boolean(werkzeug),
    ruht,
    beendet,
    laeuft: laufend,
    abgeschaltet,
    ebenen: [...ebenen.keys()],
    ebenenGesperrt: [...ebenen.values()].filter((e) => e.gesperrt !== null).map((e) => [e.name, e.gesperrt]),
    takte: [...takte.keys()],
    knoepfe: [...knoepfe.keys()],
    blobs: blobs.size,
    dockOrt,
    buehneDa: Boolean(buehneNeu && buehneNeu.isConnected),
    zaehler: { ...zaehler },
  };
}
