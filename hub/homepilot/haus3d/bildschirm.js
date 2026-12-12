/**
 * 3D-Haus: das Bildschirmbild (Punkt 787) - HomePilots eigene Fassung.
 *
 * Auf den Fernsehern und Monitoren im Haus steht, was dort läuft: die Farbe der
 * App, ihr Name und die Titelzeile («YouTube», «Wetterbericht»). Ein Monitor
 * oder Fernseher kann stattdessen eine gezeichnete Tafel zeigen, wenn ein Fühler
 * etwas meldet («Fenster offen», rot, Ausrufezeichen), oder das Standbild einer
 * Kamera. Tippt man einen Bildschirm im Haus an, öffnet das Blatt: grössere
 * Vorschau, was läuft, und - für den, der den Plan ändern darf - woher das Bild
 * kommt.
 *
 * Was das **nicht** ist: kein Bild IM Modell. NeonPlan zeichnet die Möbel selbst
 * und lässt dafür keine Stelle; wir legen darum **über** das Haus eine eigene
 * Ebene, die auf jede Bildfläche ein schräg gestelltes Viereck spannt (CSS
 * ``matrix3d``, gerechnet aus Art, Lage, Drehung und Grösse des Möbels). Es ist
 * ein Aufkleber über der Szene: ohne Tiefe und ohne Licht, nur auf der gewählten
 * Etage, nur von vorn und nur dort, wo nichts davor steht. Verdeckt etwas mehr
 * als 15 Prozent der Fläche (Strahlenprobe in Ruhe), gibt es **kein** Bild und
 * nicht ein angeschnittenes - nur das Leuchten, das NeonPlan selbst malt. Beim
 * Ziehen und Zoomen hinkt die Ebene ein Bild hinterher; springt sie um mehr als
 * 8 Pixel, wird sie ausgeblendet und kommt 150 ms nach dem Stillstand zurück.
 * Kein Video: Kamerabilder sind Standbilder im Takt, über dieselbe Bildablage
 * und dieselbe Route wie der Kamerablick (``kamerabild``). Kein Cover aus dem
 * Netz: Statt eines Bildes stehen Farbe, App-Name, Titel und der Anfangsbuchstabe.
 * Und nichts wird geschaltet - weder von der Ebene noch vom Blatt.
 *
 * Was auf einem Bildschirm steht, entscheidet allein der Hub
 * (api/routes/haus3d.py, ``bildschirme``): Ein Gerät, das dieses Konto nicht
 * sieht, kommt nicht vor; eine Kamera, die es nicht sehen darf, fällt ohne
 * Hinweis auf «Automatisch» zurück; das Probierkonto sieht kein Kamerabild
 * (``bild: false`` - die Seite fragt dann gar nicht erst). Die Seite zeichnet,
 * was kommt. Auf einem geteilten Wandtablet ist die Ebene von sich aus aus, und
 * ein Wandgerät lässt Ebene, Fenster und Blatt nach drei Minuten ohne Berührung
 * ruhen.
 *
 * Die Schleife, die Sichtbarkeitsprüfung, den Taktgeber und das Dock gibt es
 * schon (buehne.js): Hier läuft keine eigene. Eine verborgene Seite macht
 * deshalb null Anfragen und null Zeichnungen. Alles, was sich entscheiden lässt,
 * steht als reine Funktion oben (``export``, in node mit der echten Datei
 * geprüft: hub/tests/test_haus3d_bildschirm.py).
 *
 * Gekoppelt ist die Rechnung der Bildfläche an NeonPlan 4.1.2: Die Masse in
 * ``flaecheLokal`` sind aus dessen Möbeln gemessen. Bei jeder Auffrischung von
 * NeonPlan braucht es die Pixelprobe (docs/haus3d.md, «Bildschirmbild»).
 */

import { anmelden, anfrage, dockKnopf, fensterGruppe, lesen, sichtbar, speichern, takt } from './buehne.js';

// ═════════════════════════════════════════════════════════════════════════
// 0. Feste Grössen
// ═════════════════════════════════════════════════════════════════════════

/** Der Schlüssel im Speicher dieser Seite (je Gerät). Steht auch in SPEICHER_SCHLUESSEL der Bühnenhilfe. */
export const SPEICHER_KEY = 'homepilot.haus3d.bildschirme';
/** Wie oft die Lage beim Hub nachgefragt wird (ms) - nur, solange etwas davon gezeigt wird. */
export const ABFRAGE_MS = 5000;
/** Standbild-Takt auf den Bildschirmen und im Blatt (ms). */
export const BILD_MS = 5000;
export const BILD_BLATT_MS = 3000;
/**
 * Ein Kamerabild, das älter ist, wird nicht mehr gezeigt (ms): Hängt der Controller und antwortet nur noch
 * mit Fehlern, bliebe das letzte Bild sonst stehen und sähe auf dem Fernseher aus wie das jetzige. Dann
 * lieber die ruhige Fläche. Sechs Takte lang darf eine Kamera schweigen; der Kamerablick (Stufe 3) zeigt
 * das Alter, hier gibt es dafür keine Stelle.
 */
export const BILD_ALTER_MAX_MS = 30000;
/** Ein Takt darf so viel früher kommen, als er nach seinem Abstand dürfte (ms): Takte schwanken um einige Zehntel. */
export const BILD_SPIELRAUM_MS = 250;
/**
 * Breite der Bilder (px): auf dem Bildschirm und im Blatt. Der Hub rastet sie auf 320/640/960/1280 -
 * 240 bekäme dasselbe Bild wie 320 und wäre nur eine Zahl, die etwas anderes verspricht. Mit 320
 * teilt die Ebene ausserdem die Stufe (und damit den Zwischenspeicher) mit der Kamerawand.
 */
export const BREITE_BILD = 320;
export const BREITE_BLATT = 640;
/** Am Wandgerät und am geteilten Tablet ruhen Ebene, Fenster und Blatt nach so langer Ruhe (ms). */
export const LEERLAUF_MS = 3 * 60 * 1000;
/** So viele Bilder holt ein Takt höchstens zugleich. */
export const MAX_GLEICHZEITIG = 4;
/** Höchstens so viele Bildschirme zeichnet die Ebene: Der Hub schickt weniger. */
export const MAX_BILDSCHIRME = 40;
/** Höchstens so viele Kameras und Fühler nennt die Auswahl im Blatt - wie im Hub (``MAX_AUSWAHL``). */
export const MAX_AUSWAHL = 200;
/** Springt eine Ecke um mehr als so viele Pixel, wird ausgeblendet (px). */
export const SPRUNG_PX = 8;
/** So lange nach dem letzten Zeichnen gilt die Ansicht als ruhig (ms): dann Strahlenprobe und Wiedereinblenden. */
export const RUHE_MS = 150;
/** Frühestens so oft holt eine Zustandsänderung die Lage vorzeitig (ms). */
export const FRUEH_ABSTAND_MS = 1500;
/** Die Fläche, die der Inhalt als Element hat: Breite in CSS-Pixeln, im Speicher doppelt so fein. */
export const FLAECHE_B = 320;
export const FLAECHE_FEIN = 2;
/** Strahlenprobe: Raster, Toleranz in Metern und der Anteil, über dem das Bild wegbleibt. */
export const PROBE_SPALTEN = 7;
export const PROBE_ZEILEN = 5;
export const PROBE_TOLERANZ_M = 0.15;
export const VERDECKT_ANTEIL = 0.15;
/** Zeichen, die ein Text auf einer Tafel und in einer Regel höchstens hat - wie im Hub. */
export const MAX_TEXT = 24;
export const MAX_REGELN = 6;

export const ARTEN = Object.freeze(['tv_wall', 'tv_board', 'desk']);
const QUELLEN = Object.freeze(['auto', 'kamera', 'fuehler', 'aus']);
const QUELLE_TEXT = Object.freeze({ auto: 'Automatisch', kamera: 'Kamera', fuehler: 'Fühler-Regeln', aus: 'Aus' });
const VERGLEICH_TEXT = Object.freeze({ gleich: 'ist', ueber: 'über', unter: 'unter' });
const GRUND_TEXT = Object.freeze({
  etage: 'Dieses Stockwerk ist nicht gewählt.',
  bewegung: 'Die Ansicht bewegt sich noch.',
  rueckseite: 'Du siehst den Bildschirm von hinten.',
  ausserhalb: 'Er liegt ausserhalb des Bildes.',
  verdeckt: 'Etwas steht davor.',
  pruefung: 'Die Ansicht muss kurz stillstehen.',
  plan: 'Er steht nicht im gezeichneten Haus.',
});
export const SYMBOLE = Object.freeze(['ausruf', 'haken', 'kreuz', 'tuer', 'tropfen', 'person']);
const SYMBOL_TEXT = Object.freeze({ ausruf: 'Ausrufezeichen', haken: 'Haken', kreuz: 'Kreuz', tuer: 'Tür', tropfen: 'Tropfen', person: 'Person' });
const SCHRIFT = 'system-ui,-apple-system,"Segoe UI",Roboto,sans-serif';

// ═════════════════════════════════════════════════════════════════════════
// 1. Reine Hilfen (rein, testbar)
// ═════════════════════════════════════════════════════════════════════════

export const klemme = (x, a, b) => Math.min(b, Math.max(a, x));

const hat = (objekt, schluessel) => Object.prototype.hasOwnProperty.call(objekt, schluessel);

function zahl(wert) {
  return typeof wert === 'number' && Number.isFinite(wert) ? wert : null;
}

function text(wert, hoechstens = 80) {
  return typeof wert === 'string' ? wert.slice(0, hoechstens) : '';
}

/** Eine Farbe als ``#rrggbb`` - oder `null`. Nichts anderes kommt je in einen Zeichenstil. */
export function farbe(wert) {
  return typeof wert === 'string' && /^#[0-9a-f]{6}$/i.test(wert) ? wert.toLowerCase() : null;
}

// ── Einstellung, Standard ───────────────────────────────────────────────

/**
 * Die gespeicherte Einstellung dieses Geräts lesen (rein, testbar): ein Schalter,
 * `true`, `false` oder `null` («nicht gewählt - es gilt der Standard»). Was nicht
 * lesbar oder ungültig ist, bleibt `null` - nie ein Wurf.
 */
export function einstellungLesen(roh) {
  let wert = null;
  try {
    wert = JSON.parse(roh);
  } catch {
    wert = null;
  }
  const o = wert && typeof wert === 'object' && !Array.isArray(wert) ? wert : {};
  return { an: typeof o.an === 'boolean' ? o.an : null };
}

/**
 * Was gilt, wenn nichts gewählt ist (rein, testbar). Auf einem **geteilten**
 * Wandtablet ist die Ebene aus (Entscheid des Hausherrn): Dort steht, was im Haus
 * läuft, und das gehört nicht dorthin, wo niemand sich angemeldet hat. Auf jedem
 * anderen Gerät ist sie an.
 */
export function standardAn({ geteilt = false } = {}) {
  return !geteilt;
}

/** Gewählt oder Standard (rein, testbar). */
export function wirksamAn(gewaehlt, standard) {
  return gewaehlt && typeof gewaehlt.an === 'boolean' ? gewaehlt.an : standard;
}

// ── Die Bildfläche je Möbelart ──────────────────────────────────────────

/**
 * Die Bildfläche eines Möbels im Möbelsystem (rein, testbar), in Metern: `x0`
 * bis `x1` (links nach rechts), `y0` bis `y1` (unten nach oben, ab Boden der
 * Etage), `z` (Tiefe vor der Mitte). Die Masse sind aus NeonPlan 4.1.2 gemessen
 * (die Pixelprobe in docs/haus3d.md hält sie fest); `null` für alles, was keine
 * Bildfläche hat oder dessen Zahlen nicht stimmen.
 *
 *  - ``tv_wall``: ein Fernseher an der Wand, Mitte auf 1,30 m, 2 cm Rand;
 *  - ``tv_board``: ein Fernseher auf einem Möbel, Breite höchstens 1,45 m, 16:9-nah;
 *  - ``desk``: ein Monitor auf dem Schreibtisch, fest 56 x 30 cm.
 */
export function flaecheLokal(moebel) {
  if (!moebel || typeof moebel !== 'object') return null;
  const w = zahl(moebel.w);
  const d = zahl(moebel.d);
  const h = zahl(moebel.h);
  if (!(w > 0) || !(d > 0) || !(h > 0)) return null;
  if (moebel.type === 'tv_wall') {
    return { x0: -w / 2 + 0.02, x1: w / 2 - 0.02, y0: 1.3 - h / 2 + 0.02, y1: 1.3 + h / 2 - 0.02, z: d / 2 + 0.003 };
  }
  if (moebel.type === 'tv_board') {
    const rr = Math.min(0.8 * w, 1.45);
    const ss = 0.56 * rr;
    return { x0: -rr / 2 + 0.02, x1: rr / 2 - 0.02, y0: h + 0.12, y1: h + 0.08 + ss, z: -d / 2 + 0.165 };
  }
  if (moebel.type === 'desk') {
    return { x0: -0.28, x1: 0.28, y0: h + 0.1, y1: h + 0.4, z: -d / 2 + 0.115 };
  }
  return null;
}

/** Breite und Höhe der Bildfläche in Metern (rein, testbar) - oder `null`. */
export function flaecheMasse(moebel) {
  const f = flaecheLokal(moebel);
  return f ? { breite: f.x1 - f.x0, hoehe: f.y1 - f.y0 } : null;
}

/** Die Höhe des Elements bei fester Breite, im Seitenverhältnis der Fläche (rein, testbar). */
export function elementHoehe(masse, breite = FLAECHE_B) {
  if (!masse || !(masse.breite > 0) || !(masse.hoehe > 0)) return Math.round((breite * 9) / 16);
  return Math.round(klemme((breite * masse.hoehe) / masse.breite, 40, 640));
}

/**
 * Die vier Ecken der Bildfläche in der Welt (rein, testbar), in der Reihenfolge
 * oben links, oben rechts, unten rechts, unten links - von vorn gesehen.
 * `basis` ist die Höhe der Etage, wie sie JETZT gezeichnet wird (`z.basis`).
 * Das Möbel dreht um seine Mitte: ``x = X + lx·cos r − lz·sin r``,
 * ``z = Z + lx·sin r + lz·cos r``.
 */
export function flaecheEcken(moebel, basis) {
  const f = flaecheLokal(moebel);
  const x = zahl(moebel && moebel.x);
  const z = zahl(moebel && moebel.z);
  const winkel = zahl(moebel && moebel.rotation) ?? 0;
  if (!f || x === null || z === null || !Number.isFinite(basis)) return null;
  const r = (winkel * Math.PI) / 180;
  const c = Math.cos(r);
  const s = Math.sin(r);
  return [
    [f.x0, f.y1],
    [f.x1, f.y1],
    [f.x1, f.y0],
    [f.x0, f.y0],
  ].map(([lx, ly]) => ({ x: x + lx * c - f.z * s, y: basis + ly, z: z + lx * s + f.z * c }));
}

/** Ein Punkt auf der Fläche, `u` und `v` von 0 bis 1 von oben links (rein, testbar). */
export function flaechenPunkt(ecken, u, v) {
  const mix = (a, b, t) => ({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t, z: a.z + (b.z - a.z) * t });
  return mix(mix(ecken[0], ecken[1], u), mix(ecken[3], ecken[2], u), v);
}

// ── Abbildung auf die Bühne ─────────────────────────────────────────────

/**
 * Die Abbildung eines Elements von `breite` x `hoehe` auf ein beliebiges Viereck
 * (rein, testbar): eine Homographie als die 16 Zahlen von CSS ``matrix3d``
 * (spaltenweise). `p` sind die vier Ecken in Pixeln, oben links, oben rechts,
 * unten rechts, unten links. `null`, wenn das Viereck nicht abbildbar ist
 * (entartet oder nicht konvex).
 */
export function homographie(p, breite, hoehe) {
  if (!Array.isArray(p) || p.length !== 4 || !(breite > 0) || !(hoehe > 0)) return null;
  for (const q of p) if (!q || !Number.isFinite(q[0]) || !Number.isFinite(q[1])) return null;
  // Vier gleiche Punkte (die Fläche ist auf einen Punkt zusammengefallen) bilden nichts ab.
  if (p.every((q) => q[0] === p[0][0] && q[1] === p[0][1])) return null;
  const [[x0, y0], [x1, y1], [x2, y2], [x3, y3]] = p;
  const dx1 = x1 - x2;
  const dx2 = x3 - x2;
  const dx3 = x0 - x1 + x2 - x3;
  const dy1 = y1 - y2;
  const dy2 = y3 - y2;
  const dy3 = y0 - y1 + y2 - y3;
  let g = 0;
  let h = 0;
  if (Math.abs(dx3) > 1e-9 || Math.abs(dy3) > 1e-9) {
    const nenner = dx1 * dy2 - dy1 * dx2;
    if (!(Math.abs(nenner) > 1e-12)) return null;
    g = (dx3 * dy2 - dy3 * dx2) / nenner;
    h = (dx1 * dy3 - dy1 * dx3) / nenner;
  }
  const a = x1 - x0 + g * x1;
  const b = y1 - y0 + g * y1;
  const d = x3 - x0 + h * x3;
  const e = y3 - y0 + h * y3;
  const m = [a / breite, b / breite, 0, g / breite, d / hoehe, e / hoehe, 0, h / hoehe, 0, 0, 1, 0, x0, y0, 0, 1];
  return m.every(Number.isFinite) ? m : null;
}

/** Die Abbildung als Stil (rein, testbar) - oder `null`. */
export function matrixText(p, breite, hoehe) {
  const m = homographie(p, breite, hoehe);
  return m ? `matrix3d(${m.join(',')})` : null;
}

/** Wohin ein Punkt des Elements abgebildet wird (rein, testbar) - wie der Browser ``matrix3d`` anwendet. */
export function abbilden(m, x, y) {
  const w = m[3] * x + m[7] * y + m[15];
  return [(m[0] * x + m[4] * y + m[12]) / w, (m[1] * x + m[5] * y + m[13]) / w];
}

/**
 * Sieht man die Vorderseite? (rein, testbar) Die Ecken oben links, oben rechts,
 * unten rechts, unten links laufen von vorn gesehen im Uhrzeigersinn: Die
 * vorzeichenbehaftete Fläche (Bildschirmkoordinaten, y nach unten) ist dann positiv.
 */
export function vorderseite(p) {
  let s = 0;
  for (let i = 0; i < 4; i += 1) {
    const a = p[i];
    const b = p[(i + 1) % 4];
    s += a[0] * b[1] - b[0] * a[1];
  }
  return s / 2 > 1;
}

/** Liegt die Fläche zumindest zum Teil im Bild? (rein, testbar) */
export function imBild(p, breite, hoehe) {
  const xs = p.map((q) => q[0]);
  const ys = p.map((q) => q[1]);
  return !(Math.max(...xs) < 0 || Math.min(...xs) > breite || Math.max(...ys) < 0 || Math.min(...ys) > hoehe);
}

/** Ist eine Ecke um mehr als `grenze` Pixel gesprungen? (rein, testbar) Ohne frühere Lage nie. */
export function sprung(alt, neu, grenze = SPRUNG_PX) {
  if (!Array.isArray(alt) || !Array.isArray(neu) || alt.length !== 4 || neu.length !== 4) return false;
  for (let i = 0; i < 4; i += 1) {
    if (Math.hypot(alt[i][0] - neu[i][0], alt[i][1] - neu[i][1]) > grenze) return true;
  }
  return false;
}

/**
 * Verdeckt etwas zu viel von der Fläche? (rein, testbar) `frei` von `gesamt`
 * Punkten der Strahlenprobe liegen frei: Fehlen mehr als 15 Prozent, bleibt das
 * Bild weg - ganz, nicht angeschnitten (Entscheid des Hausherrn).
 */
export function verdecktUrteil({ frei, gesamt }) {
  if (!(gesamt > 0) || !Number.isFinite(frei)) return true;
  return (gesamt - frei) / gesamt > VERDECKT_ANTEIL;
}

/**
 * Darf der Inhalt eines Bildschirms jetzt gezeichnet werden? (rein, testbar)
 * Antwort `{ zeigen, grund }`; `grund` sagt, woran es liegt, und steht im Blatt
 * («Etwas steht davor»), weil das Blatt ersetzt, was die Ebene nicht zeichnen darf.
 * `verdeckt` ist `true`, `false` oder `undefined` (noch nicht geprüft: nichts zeigen).
 */
export function sichtUrteil({ etageOk, ruhig, vor, vorn, imBild: drin, bewegt, verdeckt }) {
  if (!etageOk) return { zeigen: false, grund: 'etage' };
  if (!ruhig) return { zeigen: false, grund: 'bewegung' };
  if (!vor) return { zeigen: false, grund: 'ausserhalb' };
  if (!vorn) return { zeigen: false, grund: 'rueckseite' };
  if (!drin) return { zeigen: false, grund: 'ausserhalb' };
  if (bewegt) return { zeigen: false, grund: 'bewegung' };
  if (verdeckt === true) return { zeigen: false, grund: 'verdeckt' };
  if (verdeckt !== false) return { zeigen: false, grund: 'pruefung' };
  return { zeigen: true, grund: null };
}

/** Der Satz zu einem Grund (rein, testbar) - leer, wenn es keinen gibt. */
export function grundText(grund) {
  return typeof grund === 'string' && hat(GRUND_TEXT, grund) ? GRUND_TEXT[grund] : '';
}

// ── Möbel aus dem Haus lesen ────────────────────────────────────────────

/**
 * Die Bildschirme im Plan der Oberfläche (rein, testbar): aus
 * ``viewer.floors[i].floor.furniture``, nur Möbel mit Bildfläche und
 * brauchbaren Zahlen. `fehlt` nennt das Feld, das fehlt - dann schaltet sich die
 * Ebene still ab, statt falsch zu zeichnen. Gelesen werden nur ``id``, ``type``,
 * die Lage und die Masse; was die Oberfläche sonst an Möbeln führt, bleibt unberührt.
 */
export function moebelLesen(viewer) {
  const aus = new Map();
  const etagen = viewer && Array.isArray(viewer.floors) ? viewer.floors : null;
  if (!etagen) return { fehlt: 'floors', moebel: aus };
  for (const eintrag of etagen) {
    const etage = eintrag && eintrag.floor;
    if (!etage || !Array.isArray(etage.furniture)) return { fehlt: 'furniture', moebel: aus };
    for (const m of etage.furniture) {
      if (!m || typeof m.id !== 'string' || !ARTEN.includes(m.type)) continue;
      if (!flaecheLokal(m) || zahl(m.x) === null || zahl(m.z) === null) continue;
      aus.set(m.id, { id: m.id, type: m.type, etage: etage.id, x: m.x, z: m.z, rotation: zahl(m.rotation) ?? 0, w: m.w, d: m.d, h: m.h });
    }
  }
  return { fehlt: null, moebel: aus };
}

// ── Die Antwort des Hubs ────────────────────────────────────────────────

function tafelLesen(t) {
  if (!t || typeof t !== 'object') return null;
  const f = farbe(t.farbe);
  if (!f) return null;
  const symbol = SYMBOLE.includes(t.symbol) ? t.symbol : null;
  const wort = text(t.text, MAX_TEXT);
  if (!symbol && !wort) return null;
  return { farbe: f, schrift: farbe(t.schrift) || '#ffffff', symbol, text: wort };
}

function quelleLesen(q) {
  const art = q && typeof q === 'object' && QUELLEN.includes(q.art) ? q.art : 'auto';
  if (art === 'kamera') {
    const id = q && typeof q.id === 'string' && /^camera\.[a-z0-9_]{1,100}$/.test(q.id) ? q.id : '';
    return id ? { art, id } : { art: 'auto' };
  }
  return { art };
}

function regelLesen(r) {
  if (!r || typeof r !== 'object') return null;
  const tafel = r.tafel && typeof r.tafel === 'object' ? r.tafel : null;
  if (typeof r.fuehler !== 'string' || !tafel) return null;
  return {
    fuehler: text(r.fuehler, 120),
    vergleich: hat(VERGLEICH_TEXT, r.vergleich) ? r.vergleich : 'gleich',
    wert: text(r.wert, MAX_TEXT),
    tafel: { farbe: typeof tafel.farbe === 'string' ? tafel.farbe : 'rot', symbol: SYMBOLE.includes(tafel.symbol) ? tafel.symbol : null, text: text(tafel.text, MAX_TEXT) },
  };
}

function bildschirmLesen(b) {
  if (!b || typeof b !== 'object' || typeof b.moebel !== 'string' || !ARTEN.includes(b.art)) return null;
  return {
    moebel: text(b.moebel, 64),
    art: b.art,
    etage: typeof b.etage === 'string' ? text(b.etage, 80) : null,
    entity: typeof b.entity === 'string' ? text(b.entity, 120) : null,
    name: typeof b.name === 'string' ? text(b.name, 80) : null,
    an: b.an === true,
    app: typeof b.app === 'string' ? text(b.app, MAX_TEXT) : null,
    farbe: farbe(b.farbe),
    schrift: farbe(b.schrift),
    titel: typeof b.titel === 'string' ? text(b.titel, 60) : null,
    zeichen: typeof b.zeichen === 'string' ? Array.from(b.zeichen).slice(0, 1).join('') : null,
    quelle: quelleLesen(b.quelle),
    bild: b.bild === true,
    tafel: tafelLesen(b.tafel),
    beobachten: Array.isArray(b.beobachten) ? b.beobachten.filter((x) => typeof x === 'string').slice(0, 8).map((x) => text(x, 120)) : [],
    regeln: Array.isArray(b.regeln) ? b.regeln.slice(0, MAX_REGELN).map(regelLesen).filter(Boolean) : null,
  };
}

function auswahlLesen(a) {
  if (!a || typeof a !== 'object') return null;
  const liste = (l) => (Array.isArray(l) ? l.slice(0, MAX_AUSWAHL).filter((x) => x && typeof x.id === 'string').map((x) => ({ id: text(x.id, 120), name: text(x.name, 80) || text(x.id, 120) })) : []);
  const aus = a.ausgelassen && typeof a.ausgelassen === 'object' ? a.ausgelassen : {};
  const mehr = (n) => (Number.isInteger(n) && n > 0 ? Math.min(n, 1e6) : 0);
  return {
    kameras: liste(a.kameras),
    fuehler: liste(a.fuehler),
    ausgelassen: { kameras: mehr(aus.kameras), fuehler: mehr(aus.fuehler) },
    palette: Array.isArray(a.palette)
      ? a.palette.slice(0, 16).filter((p) => p && typeof p.name === 'string' && farbe(p.farbe)).map((p) => ({ name: text(p.name, 20), farbe: farbe(p.farbe), schrift: farbe(p.schrift) || '#ffffff' }))
      : [],
  };
}

/**
 * Die Antwort von ``bildschirme`` prüfen und in feste Form bringen (rein,
 * testbar): nur bekannte Felder, Farben nur als ``#rrggbb``, Texte gekürzt, nie
 * ein Wurf. `null`, wenn es keine Antwort dieser Art ist.
 */
export function antwortAuswerten(roh) {
  if (!roh || typeof roh !== 'object' || !Array.isArray(roh.bildschirme)) return null;
  return {
    revision: zahl(roh.revision) ?? 0,
    geteilt: roh.geteilt === true,
    darfEinrichten: roh.darf_einrichten === true,
    bilder: roh.bilder === true,
    bildschirme: roh.bildschirme.slice(0, MAX_BILDSCHIRME).map(bildschirmLesen).filter(Boolean),
    ausgelassen: Number.isInteger(roh.ausgelassen) && roh.ausgelassen > 0 ? Math.min(roh.ausgelassen, 1e6) : 0,
    auswahl: roh.darf_einrichten === true ? auswahlLesen(roh.auswahl) : null,
  };
}

// ── Was gezeichnet wird ─────────────────────────────────────────────────

/**
 * Was ein Bildschirm zeigt (rein, testbar): `kamera` (ein Standbild), `warten`
 * (eine Kamera ist gewählt, ihr Bild ist noch nicht da: eine ruhige Fläche),
 * `tafel` (eine Regel trifft zu), `app` (Farbe, Name, Titel), `nichts` (aus,
 * kein Inhalt: Es bleibt das Leuchten, das NeonPlan selbst malt).
 *
 * Ein Kamera-Bild gibt es nur, wenn der Hub ``bild`` sagt (nicht für das
 * Probierkonto); sonst gilt «Automatisch» - dieselbe Farbfläche wie bei jedem,
 * ohne Spur und ohne Satz, der etwas verriete.
 */
export function inhaltsArt(e, { bitmapDa = false } = {}) {
  if (!e) return 'nichts';
  const art = e.quelle ? e.quelle.art : 'auto';
  if (art === 'aus') return 'nichts';
  if (art === 'kamera' && e.bild === true) return bitmapDa ? 'kamera' : 'warten';
  if (art === 'fuehler' && e.tafel) return 'tafel';
  if (!e.an) return 'nichts';
  return e.app && e.farbe ? 'app' : 'nichts';
}

/** Ein Schlüssel, der sich ändert, wenn der Inhalt neu gezeichnet werden muss (rein, testbar). */
export function inhaltsSchluessel(e, art, bitmapZeit = 0) {
  if (art === 'kamera') return `kamera|${bitmapZeit}`;
  if (art === 'tafel') return `tafel|${JSON.stringify(e.tafel)}`;
  if (art === 'app') return `app|${e.farbe}|${e.schrift}|${e.app}|${e.titel}|${e.zeichen}`;
  return art;
}

/**
 * Welche Kameras die Seite jetzt holt (rein, testbar): je Kamera **eine**,
 * auch wenn mehrere Bildschirme sie zeigen - nur für Bildschirme, die gerade
 * gezeigt werden oder deren Blatt offen ist, und nur, wenn der Hub ``bild``
 * sagt. Das Blatt holt grösser.
 */
export function kameraZiele({ bildschirme, gezeigt, blattId }) {
  const ziele = new Map();
  for (const e of bildschirme || []) {
    if (!e || e.bild !== true || !e.quelle || e.quelle.art !== 'kamera' || !e.quelle.id) continue;
    const imBlatt = e.moebel === blattId;
    if (!imBlatt && !(gezeigt && gezeigt.has(e.moebel))) continue;
    const breite = imBlatt ? BREITE_BLATT : BREITE_BILD;
    const bisher = ziele.get(e.quelle.id);
    if (!bisher) ziele.set(e.quelle.id, { id: e.quelle.id, breite, blatt: imBlatt });
    else ziele.set(e.quelle.id, { id: e.quelle.id, breite: Math.max(breite, bisher.breite), blatt: imBlatt || bisher.blatt });
  }
  return [...ziele.values()];
}

/**
 * Ist es Zeit, dieses Bild zu holen? (rein, testbar) Der Takt läuft mit dem kürzesten Abstand, den ein
 * Ziel braucht: Solange ein Blatt offen ist, alle drei Sekunden - aber nur das Bild **des Blatts** holt
 * so oft, die übrigen bleiben bei ihren fünf. `geholt` ist der Beginn des letzten Abrufs (0: noch nie),
 * `geholtBreite` seine Breite: Verlangt das Blatt ein grösseres Bild als das zuletzt geholte, kommt es
 * sofort - sonst sähe man beim Öffnen bis zu fünf Sekunden lang das kleine.
 */
export function bildFaellig({ blatt, geholt, jetzt, breite = 0, geholtBreite = 0 }) {
  if (!(geholt > 0)) return true;
  if (breite > geholtBreite) return true;
  const abstand = blatt === true ? BILD_BLATT_MS : BILD_MS;
  return jetzt - geholt >= abstand - BILD_SPIELRAUM_MS;
}

/** Ist das Bild frisch genug, um es zu zeigen? (rein, testbar) `zeit` ist, wann es ankam (0: noch keines). */
export function bildFrisch(zeit, jetzt) {
  return zeit > 0 && jetzt - zeit <= BILD_ALTER_MAX_MS;
}

/**
 * Das Urteil der Strahlenprobe (rein, testbar): `true`, wenn zu viel verdeckt ist **oder die Probe nicht
 * ging** (kein Ergebnis: eine aufgefrischte NeonPlan-Fassung ohne `rayAt`, ein Wurf in der Szene).
 * Eine Probe, die nicht geht, heisst: kein Bild - lieber nichts als ein Bild auf einem Schrank.
 */
export function verdecktAus(ergebnis) {
  return ergebnis ? verdecktUrteil(ergebnis) : true;
}

/** Das Zeichen, an dem sich der Zustand eines Geräts und seiner Fühler erkennen lässt (rein, testbar). */
export function zustandsStempel(states, ids) {
  if (!states || typeof states !== 'object') return '';
  return (ids || []).map((id) => (states[id] && typeof states[id].state === 'string' ? states[id].state : '')).join('|');
}

/** Alle Kennungen, deren Zustand die Bildschirme beeinflusst (rein, testbar). */
export function beobachtete(bildschirme) {
  const aus = new Set();
  for (const e of bildschirme || []) for (const id of (e && e.beobachten) || []) aus.add(id);
  return [...aus].sort();
}

/** Soll die Seite jetzt nach der Lage fragen? (rein, testbar) Beim ersten Mal immer; danach nur, wenn etwas gezeigt wird. */
export function abfrageNoetig({ hatDaten, ebeneAn, fensterOffen }) {
  return !hatDaten || ebeneAn === true || fensterOffen === true;
}

/** Ist die Ruhe lang genug? (rein, testbar) Nur an Geräten, an denen es gilt. */
export function leerlaufVorbei({ gilt, letzteBeruehrung, jetzt }) {
  return gilt === true && jetzt - letzteBeruehrung >= LEERLAUF_MS;
}

/** Darf eine vorzeitige Abfrage nach einer Zustandsänderung los? (rein, testbar) */
export function fruehFaellig(letzteAbfrageMs, jetzt) {
  return !(letzteAbfrageMs > 0) || jetzt - letzteAbfrageMs >= FRUEH_ABSTAND_MS;
}

// ── Text und Zeichnen ───────────────────────────────────────────────────

/**
 * Einen Text auf Zeilen verteilen (rein, testbar): `messen(text)` gibt die Breite.
 * Wörter bleiben ganz, ein zu langes Wort wird zerteilt, was nicht in
 * `maxZeilen` passt, endet auf «…».
 */
export function umbrechen(wort, maxBreite, messen, maxZeilen = 2) {
  const woerter = String(wort || '').split(/\s+/).filter(Boolean);
  const zeilen = [];
  let zeile = '';
  const abschluss = (t) => {
    let s = t;
    while (s.length > 1 && messen(`${s}…`) > maxBreite) s = s.slice(0, -1);
    return `${s}…`;
  };
  for (const w of woerter) {
    let rest = w;
    while (messen(rest) > maxBreite && rest.length > 1) {
      let n = rest.length - 1;
      while (n > 1 && messen(rest.slice(0, n)) > maxBreite) n -= 1;
      if (zeile) {
        zeilen.push(zeile);
        zeile = '';
      }
      zeilen.push(rest.slice(0, n));
      rest = rest.slice(n);
    }
    const versuch = zeile ? `${zeile} ${rest}` : rest;
    if (!zeile || messen(versuch) <= maxBreite) zeile = versuch;
    else {
      zeilen.push(zeile);
      zeile = rest;
    }
  }
  if (zeile) zeilen.push(zeile);
  if (zeilen.length <= maxZeilen) return zeilen;
  const kurz = zeilen.slice(0, maxZeilen);
  kurz[maxZeilen - 1] = abschluss(`${kurz[maxZeilen - 1]} ${zeilen.slice(maxZeilen).join(' ')}`.trim());
  return kurz;
}

/** Ein Symbol der kleinen Auswahl zeichnen (nur Linien, keine Schrift, kein Bild von aussen). */
export function symbolZeichnen(g, name, cx, cy, r, linie) {
  g.save();
  g.strokeStyle = linie;
  g.fillStyle = linie;
  g.lineWidth = Math.max(2, r * 0.2);
  g.lineCap = 'round';
  g.lineJoin = 'round';
  g.beginPath();
  if (name === 'ausruf') {
    g.moveTo(cx, cy - r * 0.8);
    g.lineTo(cx, cy + r * 0.15);
    g.stroke();
    g.beginPath();
    g.arc(cx, cy + r * 0.62, r * 0.12, 0, Math.PI * 2);
    g.fill();
  } else if (name === 'haken') {
    g.moveTo(cx - r * 0.6, cy);
    g.lineTo(cx - r * 0.15, cy + r * 0.45);
    g.lineTo(cx + r * 0.65, cy - r * 0.5);
    g.stroke();
  } else if (name === 'kreuz') {
    g.moveTo(cx - r * 0.5, cy - r * 0.5);
    g.lineTo(cx + r * 0.5, cy + r * 0.5);
    g.moveTo(cx + r * 0.5, cy - r * 0.5);
    g.lineTo(cx - r * 0.5, cy + r * 0.5);
    g.stroke();
  } else if (name === 'tuer') {
    g.rect(cx - r * 0.45, cy - r * 0.8, r * 0.9, r * 1.6);
    g.stroke();
    g.beginPath();
    g.arc(cx + r * 0.22, cy + r * 0.05, r * 0.07, 0, Math.PI * 2);
    g.fill();
  } else if (name === 'tropfen') {
    g.moveTo(cx, cy - r * 0.8);
    g.bezierCurveTo(cx + r * 0.2, cy - r * 0.4, cx + r * 0.6, cy - r * 0.05, cx + r * 0.6, cy + r * 0.25);
    g.arc(cx, cy + r * 0.25, r * 0.6, 0, Math.PI, false);
    g.bezierCurveTo(cx - r * 0.6, cy - r * 0.05, cx - r * 0.2, cy - r * 0.4, cx, cy - r * 0.8);
    g.stroke();
  } else if (name === 'person') {
    g.arc(cx, cy - r * 0.4, r * 0.28, 0, Math.PI * 2);
    g.stroke();
    g.beginPath();
    g.arc(cx, cy + r * 0.85, r * 0.7, Math.PI, 0, false);
    g.stroke();
  }
  g.restore();
}

/** Das Bild einer Kamera füllend einpassen (Mitte, ohne Verzerrung). */
export function bildEinpassen(g, bitmap, breite, hoehe) {
  const bw = bitmap.width || 1;
  const bh = bitmap.height || 1;
  const faktor = Math.max(breite / bw, hoehe / bh);
  const w = bw * faktor;
  const h = bh * faktor;
  g.drawImage(bitmap, (breite - w) / 2, (hoehe - h) / 2, w, h);
}

function appZeichnen(g, B, H, e) {
  g.fillStyle = e.farbe;
  g.fillRect(0, 0, B, H);
  const schrift = e.schrift || '#ffffff';
  if (e.zeichen) {
    g.save();
    g.globalAlpha = 0.16;
    g.fillStyle = schrift;
    g.font = `700 ${Math.round(H * 0.95)}px ${SCHRIFT}`;
    g.textAlign = 'right';
    g.textBaseline = 'alphabetic';
    g.fillText(e.zeichen, B - H * 0.06, H * 0.88);
    g.restore();
  }
  g.fillStyle = schrift;
  g.textAlign = 'left';
  g.textBaseline = 'top';
  const rand = Math.round(H * 0.09);
  g.font = `700 ${Math.round(H * 0.15)}px ${SCHRIFT}`;
  g.fillText(e.app || '', rand, rand);
  if (e.titel) {
    const gross = Math.round(H * 0.17);
    g.font = `600 ${gross}px ${SCHRIFT}`;
    const zeilen = umbrechen(e.titel, B - rand * 2, (t) => g.measureText(t).width, 3);
    let y = H - rand - zeilen.length * gross * 1.18;
    for (const zeile of zeilen) {
      g.fillText(zeile, rand, y);
      y += gross * 1.18;
    }
  }
}

function tafelZeichnen(g, B, H, t) {
  g.fillStyle = t.farbe;
  g.fillRect(0, 0, B, H);
  const schrift = t.schrift || '#ffffff';
  const rand = Math.round(H * 0.08);
  const hat = Boolean(t.text);
  let linksRand = rand;
  if (t.symbol) {
    const r = hat ? H * 0.26 : H * 0.34;
    const cx = hat ? rand + r : B / 2;
    symbolZeichnen(g, t.symbol, cx, H / 2, r, schrift);
    linksRand = hat ? rand * 2 + r * 2 : rand;
  }
  if (hat) {
    g.fillStyle = schrift;
    g.textBaseline = 'middle';
    const gross = Math.round(H * (t.symbol ? 0.15 : 0.2));
    g.font = `700 ${gross}px ${SCHRIFT}`;
    g.textAlign = t.symbol ? 'left' : 'center';
    const maxB = B - linksRand - rand;
    const zeilen = umbrechen(t.text, maxB, (s) => g.measureText(s).width, 3);
    const x = t.symbol ? linksRand : B / 2;
    let y = H / 2 - ((zeilen.length - 1) * gross * 1.2) / 2;
    for (const zeile of zeilen) {
      g.fillText(zeile, x, y);
      y += gross * 1.2;
    }
  }
}

/** Den Inhalt eines Bildschirms in eine Zeichenfläche malen (die Fläche ist `B` x `H` Einheiten gross). */
export function inhaltZeichnen(g, B, H, art, e, bitmap) {
  g.clearRect(0, 0, B, H);
  if (art === 'kamera' && bitmap) bildEinpassen(g, bitmap, B, H);
  else if (art === 'warten') {
    g.fillStyle = '#10151f';
    g.fillRect(0, 0, B, H);
  } else if (art === 'tafel' && e && e.tafel) tafelZeichnen(g, B, H, e.tafel);
  else if (art === 'app' && e && e.farbe) appZeichnen(g, B, H, e);
}

// ── Die Regeln im Blatt ─────────────────────────────────────────────────

/** Der Entwurf, an dem das Blatt arbeitet, aus dem, was der Hub schickt (rein, testbar). */
export function entwurfAus(e) {
  return {
    art: e && e.quelle ? e.quelle.art : 'auto',
    kamera: e && e.quelle && e.quelle.id ? e.quelle.id : '',
    regeln: ((e && e.regeln) || []).map((r) => ({ ...r, tafel: { ...r.tafel } })),
  };
}

/** Eine neue, leere Regel (rein, testbar): der erste Fühler der Auswahl, rot mit Ausrufezeichen. */
export function regelNeu(auswahl) {
  const erster = auswahl && auswahl.fuehler && auswahl.fuehler[0];
  return { fuehler: erster ? erster.id : '', vergleich: 'gleich', wert: 'on', tafel: { farbe: 'rot', symbol: 'ausruf', text: '' } };
}

/** Ist eine Regel vollständig und innerhalb der Grenzen? (rein, testbar) Gibt den Satz, was fehlt - oder `null`. */
export function regelFehler(r) {
  if (!r || typeof r.fuehler !== 'string' || !/^(sensor|binary_sensor)\.[a-z0-9_]{1,100}$/.test(r.fuehler)) return 'Wähle für jede Regel einen Fühler.';
  const wert = String(r.wert ?? '').trim();
  if (!wert) return 'Jede Regel braucht einen Wert, zum Beispiel «on» oder eine Zahl.';
  if (wert.length > MAX_TEXT) return `Der Wert darf höchstens ${MAX_TEXT} Zeichen haben.`;
  if (r.vergleich !== 'gleich' && r.vergleich !== 'ueber' && r.vergleich !== 'unter') return 'Der Vergleich ist unbekannt.';
  if (r.vergleich !== 'gleich' && !Number.isFinite(Number(wert))) return '«Über» und «unter» brauchen eine Zahl.';
  const t = r.tafel || {};
  const wort = String(t.text ?? '').trim();
  if (wort.length > MAX_TEXT) return `Der Text darf höchstens ${MAX_TEXT} Zeichen haben.`;
  if (!t.symbol && !wort) return 'Eine Tafel braucht ein Symbol oder einen Text.';
  return null;
}

/**
 * Was gespeichert werden soll (rein, testbar): `{ koerper }` für den Hub oder
 * `{ fehler }` mit einem Satz. Mit «Fühler-Regeln» müssen alle Regeln stimmen;
 * mit jeder anderen Quelle bleiben die vollständigen erhalten, damit ein
 * Umschalten sie nicht kostet.
 */
export function speicherKoerper(moebelId, entwurf, auswahl) {
  if (!entwurf || !QUELLEN.includes(entwurf.art)) return { fehler: 'Wähle eine Quelle.' };
  if (entwurf.art === 'kamera' && !(auswahl && auswahl.kameras.some((k) => k.id === entwurf.kamera))) {
    return { fehler: 'Wähle eine Kamera.' };
  }
  const regeln = (entwurf.regeln || []).slice(0, MAX_REGELN);
  if (entwurf.art === 'fuehler') {
    if (!regeln.length) return { fehler: 'Lege mindestens eine Regel an.' };
    for (const r of regeln) {
      const f = regelFehler(r);
      if (f) return { fehler: f };
    }
  }
  const gut = regeln.filter((r) => regelFehler(r) === null);
  const quelle = entwurf.art === 'kamera' ? { art: 'kamera', id: entwurf.kamera } : { art: entwurf.art };
  return {
    koerper: {
      bildschirme: {
        [moebelId]: {
          quelle,
          regeln: gut.map((r) => ({ fuehler: r.fuehler, vergleich: r.vergleich, wert: String(r.wert).trim(), tafel: { farbe: r.tafel.farbe, symbol: r.tafel.symbol || null, text: String(r.tafel.text || '').trim() } })),
        },
      },
    },
  };
}

// ── Das Fenster ─────────────────────────────────────────────────────────

/** Solange schmaler als das, geht das Fenster über die ganze Breite. */
export const SCHMAL_PX = 520;
export const FENSTER_UNTEN = 112;
export const FENSTER_KOMPAKT_UNTER = 300;

/**
 * Wo steht das Fenster über dem Dock, und wie hoch darf es werden? (rein,
 * testbar) Das Dock von NeonPlan liegt über der Bühne und damit über dem
 * Fenster - es sitzt darum über seiner Oberkante.
 */
export function fensterRaum({ buehneOben, buehneUnten, dockOben }) {
  const hoehe = buehneUnten - buehneOben;
  if (!Number.isFinite(hoehe) || !(hoehe > 0)) return { unten: FENSTER_UNTEN, maxHoehe: 0, kompakt: true };
  const dockDa = Number.isFinite(dockOben) && dockOben > buehneOben && dockOben <= buehneUnten;
  const unten = dockDa ? Math.max(12, Math.round(buehneUnten - dockOben + 8)) : FENSTER_UNTEN;
  const maxHoehe = Math.max(0, Math.round(hoehe - unten - 12));
  return { unten, maxHoehe, kompakt: maxHoehe < FENSTER_KOMPAKT_UNTER };
}

/**
 * Die Quelle, wie sie **für diesen Betrachter** gilt (rein, testbar): Eine Kamera, deren Bild er nicht
 * bekommt (`bild` ist nicht wahr - das Probierkonto), zeichnet die Ebene als Farbfläche «Automatisch»,
 * und das Blatt sagt dasselbe: kein Satz über eine Quelle, die er nicht sieht.
 */
export function wirksameQuelle(e) {
  const art = e && e.quelle ? e.quelle.art : 'auto';
  return art === 'kamera' && !(e && e.bild === true) ? 'auto' : art;
}

/** Der Satz zur Quelle eines Bildschirms (rein, testbar). */
export function quelleText(e, auswahl) {
  if (!e || !e.quelle) return QUELLE_TEXT.auto;
  if (wirksameQuelle(e) === 'auto') return QUELLE_TEXT.auto;
  if (e.quelle.art === 'kamera') {
    const k = auswahl && auswahl.kameras ? auswahl.kameras.find((x) => x.id === e.quelle.id) : null;
    return k ? `Kamera «${k.name}»` : QUELLE_TEXT.kamera;
  }
  return QUELLE_TEXT[e.quelle.art] || QUELLE_TEXT.auto;
}

/** Der Satz, wenn der Hub mehr Bildschirme meldet, als die Liste fasst (rein, testbar) - leer, wenn nichts fehlt. */
export function ausgelassenText(n) {
  return Number.isInteger(n) && n > 0 ? `Es gibt ${n} Bildschirm${n === 1 ? '' : 'e'} mehr, als die Liste führt (höchstens ${MAX_BILDSCHIRME}).` : '';
}

/** Der Satz, wenn die Auswahl im Editor gekappt ist (rein, testbar) - leer, wenn nichts fehlt. */
export function auswahlAusgelassenText(art, n) {
  if (!(Number.isInteger(n) && n > 0)) return '';
  // «Kameras» als ganzes Wort in Anführungszeichen wäre die Aufschrift eines gesperrten Menüpunkts von NeonPlan
  // (der Wächter sucht sie): hier ist es ein Satzteil mit Zahl.
  const was = art === 'kameras' ? `Kamera${n === 1 ? '' : 's'}` : 'Fühler';
  return `Es gibt ${n} ${was} mehr, als die Liste zeigt (die ersten ${MAX_AUSWAHL}, nach Kennung geordnet).`;
}

/** Der Satz zum Zustand (rein, testbar): was läuft. */
export function laeuftText(e) {
  if (!e) return '';
  if (e.quelle && e.quelle.art === 'aus') return 'Das Bild ist abgeschaltet.';
  if (!e.entity) return e.tafel ? e.tafel.text || 'Eine Tafel steht.' : 'Kein Gerät an diesem Bildschirm.';
  if (!e.an) return 'Aus.';
  const teile = [e.app, e.titel].filter(Boolean);
  return teile.length ? `An: ${teile.join(' · ')}` : 'An.';
}

// ═════════════════════════════════════════════════════════════════════════
// 2. Zustand
// ═════════════════════════════════════════════════════════════════════════

let werkzeug = null;
let eingerichtet = false;
let ebeneBild = null; // Griffe von anmelden()
let ebeneFenster = null;
let knopf = null;
let lageTakt = null;
let bildTakt = null;
let zustandTakt = null;
let abmeldenMehrInfo = null;
let fenstergruppe = null;

let gewaehlt = { an: null };
let daten = null; // Ergebnis von antwortAuswerten
let datenZeit = 0;
let geteilt = false;
let pausiert = false;
let schlaeft = false; // ein Wandgerät in Ruhe: Ebene aus, bis jemand es berührt
let letzteAbfrage = 0;
let abfrageLaeuft = false;
let fensterOffen = false;
let blattId = null;
let entwurf = null; // woran das Blatt gerade arbeitet
let letzteBeruehrung = Date.now();
let hoererAn = false;
let generation = 0;
let nachlaufUhr = 0;
let zustandsMerke = '';
let letzteZ = null;
let bewegtMarke = false; // etwas ist gesprungen: ausgeblendet, bis Ruhe ist
let ansichtDavor = '';
let meldungText = '';
let blattGemeldet = { id: null, blatt: false, kamera: false, versuche: 0 };

const kameraBilder = new Map(); // kamerakennung → { bitmap, zeit, fehler, laeuft }
const flaechen = new Map(); // möbelkennung → { canvas, schluessel, ecken, zeigt, grund, B, H }
const urteile = new Map(); // möbelkennung → { verdeckt, ansicht }
const zaehl = { abfragen: 0, abfragenFehler: 0, bildAbrufe: 0, bildFehler: 0, zeichnungen: 0, inhalte: 0, spruenge: 0, proben: 0, probenFehler: 0, protokoll: 0, speichern: 0, leerlauf: 0 };

let huelle = null; // der Behälter der Flächen in der Ebene
let fenster = null; // { wurzel, kopf, ... }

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
  return standardAn({ geteilt });
}

/** Will dieser Mensch auf diesem Gerät die Ebene? (Schalter oder Standard) */
function ebeneGewollt() {
  return wirksamAn(gewaehlt, standard());
}

/** Ist die Ebene jetzt in Betrieb? */
function ebeneAn() {
  return Boolean(daten) && !pausiert && !schlaeft && ebeneGewollt();
}

function eintragVon(moebelId) {
  return daten ? daten.bildschirme.find((e) => e.moebel === moebelId) || null : null;
}

function neuZeichnen() {
  if (ebeneBild) ebeneBild.neu();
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
    const antwort = await anfrage('bildschirme', { frist: 10000 });
    if (antwort.status !== 200) throw new Error(String(antwort.status));
    const auswertung = antwortAuswerten(await antwort.json());
    if (!auswertung) throw new Error('keine Lage');
    if (lauf !== generation) return;
    daten = auswertung;
    datenZeit = Date.now();
    geteilt = auswertung.geteilt;
    zustandsMerke = zustandsStempel(zustaende(), beobachtete(daten.bildschirme));
  } catch {
    // Keine Antwort: Die letzte Lage bleibt stehen.
    zaehl.abfragenFehler += 1;
  } finally {
    abfrageLaeuft = false;
  }
  if (lauf !== generation) return;
  if (blattId && !eintragVon(blattId)) blattZu();
  hoererAbgleichen();
  knopfZeigen();
  neuZeichnen();
  fensterAktualisieren();
  blattProtokollieren();
}

function zustaende() {
  try {
    const p = werkzeug && typeof werkzeug.panel === 'function' ? werkzeug.panel() : null;
    return p && p.hass ? p.hass.states : null;
  } catch {
    return null;
  }
}

function knopfZeigen() {
  // Ohne Bildschirm im Plan und ohne Recht, einen einzurichten, gibt es nichts zu zeigen.
  if (knopf && knopf.element) knopf.element.hidden = Boolean(daten) && daten.bildschirme.length === 0 && !daten.darfEinrichten;
}

// ── Kamerabilder ────────────────────────────────────────────────────────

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
  for (const eintrag of kameraBilder.values()) bitmapFreigeben(eintrag);
  kameraBilder.clear();
}

/** Das Kamerabild dieses Bildschirms, wenn es eines geben darf und es frisch genug ist - sonst `null`. */
function frischesBild(e) {
  if (!(e.quelle.art === 'kamera' && e.bild)) return null;
  const kamera = kameraBilder.get(e.quelle.id);
  return kamera && kamera.bitmap && bildFrisch(kamera.zeit, Date.now()) ? kamera : null;
}

/** Ein Standbild holen. Ein Fehler lässt das letzte stehen und merkt sich den Satz. */
async function bildHolen(ziel) {
  const eintrag = kameraBilder.get(ziel.id) || { bitmap: null, zeit: 0, geholt: 0, geholtBreite: 0, laeuft: false };
  kameraBilder.set(ziel.id, eintrag);
  if (eintrag.laeuft) return;
  eintrag.laeuft = true;
  eintrag.geholt = Date.now();
  eintrag.geholtBreite = ziel.breite;
  zaehl.bildAbrufe += 1;
  const lauf = generation;
  try {
    const antwort = await anfrage(`kamerabild/${ziel.id}?breite=${ziel.breite}`, { alsBlob: true, frist: 8000 });
    if (lauf !== generation) return;
    if (antwort.status === 200) {
      const blob = await antwort.blob();
      const bitmap = await createImageBitmap(blob);
      if (lauf !== generation || !kameraBilder.has(ziel.id)) {
        bitmapFreigeben({ bitmap });
        return;
      }
      bitmapFreigeben(eintrag);
      eintrag.bitmap = bitmap;
      eintrag.zeit = Date.now();
    } else {
      zaehl.bildFehler += 1;
      // Eine Absage mit Grund (nicht freigegeben, Privatmodus, Kamera weg) ist kein Netzfehler:
      // Was die Kamera eben noch zeigte, soll sie jetzt nicht mehr zeigen.
      if (antwort.status === 403 || antwort.status === 404 || antwort.status === 409) {
        bitmapFreigeben(eintrag);
        eintrag.bitmap = null;
      }
    }
  } catch {
    zaehl.bildFehler += 1;
  } finally {
    eintrag.laeuft = false;
  }
  // Ein Netzfehler, ein 502 oder eine Zeitüberschreitung lässt das letzte Bild kurz stehen - aber nicht
  // länger als ``BILD_ALTER_MAX_MS``: Ein eingefrorenes Bild gälte sonst als das jetzige.
  if (eintrag.bitmap && !bildFrisch(eintrag.zeit, Date.now())) {
    bitmapFreigeben(eintrag);
    eintrag.bitmap = null;
  }
  if (lauf === generation) {
    neuZeichnen();
    fensterAktualisieren();
  }
}

/** Der Takt für die Standbilder: nur, wenn das Haus zu sehen ist und ein gezeigter Bildschirm eine Kamera als Quelle hat. */
async function bilderHolen() {
  if (!sichtbar() || !daten || pausiert || schlaeft) return;
  const gezeigt = new Set([...flaechen].filter(([, f]) => f.zeigt).map(([id]) => id));
  const jetzt = Date.now();
  const ziele = kameraZiele({ bildschirme: daten.bildschirme, gezeigt: ebeneGewollt() ? gezeigt : new Set(), blattId }).filter((ziel) => {
    const eintrag = kameraBilder.get(ziel.id);
    return bildFaellig({ blatt: ziel.blatt, geholt: eintrag ? eintrag.geholt : 0, jetzt, breite: ziel.breite, geholtBreite: eintrag ? eintrag.geholtBreite : 0 });
  });
  for (let i = 0; i < ziele.length; i += MAX_GLEICHZEITIG) {
    await Promise.all(ziele.slice(i, i + MAX_GLEICHZEITIG).map(bildHolen));
  }
}

/**
 * Das Öffnen eines Blatts ins Protokoll des Hubs: einmal je Öffnen, nie je Bild.
 * ``bildschirmblatt`` schreibt die Zeile «Blatt geöffnet, von wem»; zeigt das Blatt
 * ein Kamerabild, geht dazu die Meldung ins Zugriffsprotokoll der Kameras
 * (``kamerazugriff``) - wie beim Kamerablick. Eine verlorene Meldung wird ein paar
 * Mal wiederholt (im Takt der Lage).
 */
function blattProtokollieren() {
  if (!blattId || !daten) return;
  const e = eintragVon(blattId);
  if (!e) return;
  if (blattGemeldet.id !== blattId) blattGemeldet = { id: blattId, blatt: false, kamera: false, versuche: 0 };
  if (blattGemeldet.versuche >= 3) return;
  const lauf = generation;
  const id = blattId;
  if (!blattGemeldet.blatt) {
    blattGemeldet.blatt = true;
    zaehl.protokoll += 1;
    anfrage('bildschirmblatt', { inhalt: { moebel: id }, frist: 5000 })
      .then((antwort) => {
        if (lauf !== generation || blattGemeldet.id !== id) return;
        if (antwort.status !== 200 && antwort.status !== 404) {
          blattGemeldet.blatt = false;
          blattGemeldet.versuche += 1;
        }
      })
      .catch(() => {
        if (lauf !== generation || blattGemeldet.id !== id) return;
        blattGemeldet.blatt = false;
        blattGemeldet.versuche += 1;
      });
  }
  if (!blattGemeldet.kamera && e.bild && e.quelle.art === 'kamera' && e.quelle.id) {
    blattGemeldet.kamera = true;
    zaehl.protokoll += 1;
    anfrage('kamerazugriff', { inhalt: { kameras: [e.quelle.id], wie: 'blatt' }, frist: 5000 })
      .then((antwort) => {
        if (lauf !== generation || blattGemeldet.id !== id) return;
        if (antwort.status >= 500) {
          blattGemeldet.kamera = false;
          blattGemeldet.versuche += 1;
        }
      })
      .catch(() => {
        if (lauf !== generation || blattGemeldet.id !== id) return;
        blattGemeldet.kamera = false;
        blattGemeldet.versuche += 1;
      });
  }
}

// ═════════════════════════════════════════════════════════════════════════
// 4. Zeichnen: die Ebene über dem Haus
// ═════════════════════════════════════════════════════════════════════════

const HUELLE_STIL = 'position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none;overflow:hidden';

function huelleSicherstellen() {
  if (!ebeneBild || !ebeneBild.wurzel) return null;
  if (huelle && huelle.parentNode === ebeneBild.wurzel) return huelle;
  huelle = el('div', HUELLE_STIL);
  huelle.setAttribute('data-hp-bildschirm', 'huelle');
  ebeneBild.wurzel.append(huelle);
  // Die Flächen hingen an der alten Hülle: Ihre Zeichenflächen entstehen neu, sobald eine gezeigt wird.
  for (const f of flaechen.values()) {
    f.canvas = null;
    f.schluessel = '';
    f.zeigt = false;
  }
  return huelle;
}

/** Die Merkzettel je Bildschirm: die Zeichenfläche entsteht erst, wenn er zum ersten Mal gezeigt wird (bis zu 40 Flächen im Speicher wären zu viel). */
function flaecheFuer(e) {
  let f = flaechen.get(e.moebel);
  if (!f) {
    f = { canvas: null, schluessel: '', ecken: null, zeigt: false, grund: 'pruefung', B: FLAECHE_B, H: 0 };
    flaechen.set(e.moebel, f);
  }
  return f;
}

function zeichenflaecheFuer(f, id, B, H) {
  if (f.canvas && f.canvas.parentNode === huelle && f.H === H) return f.canvas;
  if (f.canvas) f.canvas.remove();
  const canvas = el(
    'canvas',
    `position:absolute;left:0;top:0;width:${B}px;height:${H}px;transform-origin:0 0;display:none;pointer-events:none`,
  );
  canvas.width = B * FLAECHE_FEIN;
  canvas.height = H * FLAECHE_FEIN;
  canvas.setAttribute('data-hp-bildschirm', id);
  huelle.append(canvas);
  f.canvas = canvas;
  f.B = B;
  f.H = H;
  f.schluessel = '';
  return canvas;
}

function verbergen(f, grund) {
  if (f.zeigt && f.canvas) f.canvas.style.display = 'none';
  f.zeigt = false;
  f.grund = grund;
}

function alleVerbergen(grund) {
  for (const f of flaechen.values()) verbergen(f, grund);
}

function ansichtSchluessel(z) {
  const v = z.viewer;
  const teile = [];
  if (v && v.viewKey) for (let i = 0; i < v.viewKey.length; i += 1) teile.push(v.viewKey[i]);
  return `${teile.join(',')}|${z.etage}|${z.raum}|${z.breite}x${z.hoehe}`;
}

/** Wo steht die Bildfläche dieses Möbels gerade auf der Bühne? `null`, wenn eine Zahl nicht stimmt. */
function lageAufBuehne(z, m) {
  const basis = z.basis(m.etage);
  const welt = basis === null || basis === undefined ? null : flaecheEcken(m, basis);
  const proj = welt ? welt.map((c) => z.projiziere(c.x, c.y, c.z)) : null;
  if (!proj || !proj.every((p) => Number.isFinite(p.x) && Number.isFinite(p.y))) return null;
  return { welt, punkte: proj.map((p) => [p.x, p.y]), vor: proj.every((p) => p.vor) };
}

/** Die Ebene zeichnen: bei jeder Änderung der Ansicht (die Bühnenhilfe ruft das nur, wenn das Haus zu sehen ist). */
function flaechenZeichnen(z) {
  letzteZ = z;
  if (!huelleSicherstellen()) return;
  if (!ebeneAn() || z.etage === null || z.etage === undefined) {
    // «Alle Etagen»: Dort zeigt NeonPlan keinen Pin, und wir keinen Bildschirm.
    alleVerbergen('etage');
    return;
  }
  const plan = moebelLesen(z.viewer);
  if (plan.fehlt) {
    // Ein Feld der Oberfläche fehlt (eine aufgefrischte Fassung): still abschalten, das Blatt bleibt.
    alleVerbergen('plan');
    return;
  }
  zaehl.zeichnungen += 1;
  const gerechnet = [];
  let gesprungen = false;
  for (const e of daten.bildschirme) {
    const f = flaecheFuer(e);
    const m = plan.moebel.get(e.moebel);
    const lage = m ? lageAufBuehne(z, m) : null;
    if (!m || !lage) {
      verbergen(f, m ? 'ausserhalb' : 'plan');
      continue;
    }
    if (sprung(f.ecken, lage.punkte)) gesprungen = true;
    f.ecken = lage.punkte;
    gerechnet.push({ e, m, f, lage });
  }
  if (gesprungen) {
    // Beim Zoomen und Fliegen hängt die Ebene um mehr als ein Bild hinterher: lieber kurz weg als daneben.
    zaehl.spruenge += 1;
    bewegtMarke = true;
  }
  for (const { e, m, f, lage } of gerechnet) {
    const urteil = urteile.get(e.moebel);
    const sicht = sichtUrteil({
      etageOk: m.etage === z.etage && Boolean(z.etageSichtbar(m.etage)),
      ruhig: z.ruhig !== false,
      vor: lage.vor,
      vorn: vorderseite(lage.punkte),
      imBild: imBild(lage.punkte, z.breite, z.hoehe),
      bewegt: bewegtMarke,
      verdeckt: urteil ? urteil.verdeckt : undefined,
    });
    const H = elementHoehe(flaecheMasse(m), FLAECHE_B);
    const matrix = sicht.zeigen ? matrixText(lage.punkte, FLAECHE_B, H) : null;
    if (!matrix) {
      verbergen(f, sicht.zeigen ? 'ausserhalb' : sicht.grund);
      continue;
    }
    const canvas = zeichenflaecheFuer(f, e.moebel, FLAECHE_B, H);
    inhaltMalen(f, e);
    canvas.style.transform = matrix;
    if (!f.zeigt) canvas.style.display = 'block';
    f.zeigt = true;
    f.grund = null;
  }
  for (const [id, f] of flaechen) {
    if (!daten.bildschirme.some((e) => e.moebel === id)) {
      if (f.canvas) f.canvas.remove();
      flaechen.delete(id);
      urteile.delete(id);
    }
  }
  ansichtDavor = ansichtSchluessel(z);
  // Nach jeder Zeichnung: kurz warten. Ist es still geblieben, kommen Strahlenprobe und, wenn nötig, die Einblendung.
  clearTimeout(nachlaufUhr);
  nachlaufUhr = setTimeout(ruheArbeit, RUHE_MS);
  fensterAktualisieren();
}

/** Den Inhalt eines Bildschirms neu malen - nur, wenn er sich geändert hat. */
function inhaltMalen(f, e) {
  const kamera = frischesBild(e);
  const art = inhaltsArt(e, { bitmapDa: Boolean(kamera && kamera.bitmap) });
  const schluessel = inhaltsSchluessel(e, art, kamera ? kamera.zeit : 0);
  if (schluessel === f.schluessel) return;
  f.schluessel = schluessel;
  zaehl.inhalte += 1;
  try {
    const g = f.canvas.getContext('2d');
    g.setTransform(FLAECHE_FEIN, 0, 0, FLAECHE_FEIN, 0, 0);
    inhaltZeichnen(g, f.B, f.H, art, e, kamera ? kamera.bitmap : null);
  } catch {
    f.schluessel = '';
  }
}

// ── Die Strahlenprobe: nur in Ruhe ──────────────────────────────────────

/** Die undurchsichtigen Netze der Szene: Schnittwände und Leuchtflächen sind durchsichtig und würden sonst fälschlich verdecken. */
function undurchsichtigeNetze(szene) {
  const aus = [];
  if (typeof szene.updateMatrixWorld === 'function') szene.updateMatrixWorld(true);
  szene.traverse((o) => {
    if (!o.isMesh) return;
    for (let a = o; a; a = a.parent) if (a.visible === false) return;
    const mat = Array.isArray(o.material) ? o.material[0] : o.material;
    if (!(mat && mat.transparent)) aus.push(o);
  });
  return aus;
}

/** Wie viele Punkte der Fläche liegen frei? `null`, wenn die Probe nicht geht. */
function strahlenProbe(z, welt) {
  const v = z.viewer;
  if (!v || typeof v.rayAt !== 'function' || !v.scene || typeof v.scene.traverse !== 'function' || !v.renderer || !v.renderer.domElement || !v.camera) return null;
  const rc = v.renderer.domElement.getBoundingClientRect();
  const bc = z.buehne.getBoundingClientRect();
  const ox = rc.left - bc.left;
  const oy = rc.top - bc.top;
  const netze = undurchsichtigeNetze(v.scene);
  const kp = v.camera.position;
  let frei = 0;
  let gesamt = 0;
  for (let j = 0; j < PROBE_ZEILEN; j += 1) {
    for (let i = 0; i < PROBE_SPALTEN; i += 1) {
      const q = flaechenPunkt(welt, (i + 0.5) / PROBE_SPALTEN, (j + 0.5) / PROBE_ZEILEN);
      const p = z.projiziere(q.x, q.y, q.z);
      gesamt += 1;
      if (!p.vor) continue;
      const treffer = v.rayAt(p.x - ox, p.y - oy).intersectObjects(netze, false);
      const ziel = Math.hypot(kp.x - q.x, kp.y - q.y, kp.z - q.z);
      if (!treffer.some((t) => t.distance < ziel - PROBE_TOLERANZ_M)) frei += 1;
    }
  }
  return { frei, gesamt };
}

/** 150 ms nach der letzten Zeichnung: Strahlenprobe für die Bildschirme, die zu sehen wären, und Wiedereinblenden. */
function ruheArbeit() {
  nachlaufUhr = 0;
  if (!sichtbar() || !letzteZ || !daten || !ebeneAn()) return;
  const z = letzteZ;
  if (!z.buehne || !z.buehne.isConnected || z.etage === null || z.etage === undefined) return;
  const ansicht = ansichtSchluessel(z);
  const plan = moebelLesen(z.viewer);
  if (plan.fehlt) return;
  let geaendert = bewegtMarke;
  bewegtMarke = false;
  for (const e of daten.bildschirme) {
    const m = plan.moebel.get(e.moebel);
    if (!m || m.etage !== z.etage) continue;
    const alt = urteile.get(e.moebel);
    if (alt && alt.ansicht === ansicht) continue;
    const lage = lageAufBuehne(z, m);
    // Nur, was zu sehen wäre: von hinten oder ausserhalb braucht es keinen Strahl.
    if (!lage || !lage.vor || !vorderseite(lage.punkte) || !imBild(lage.punkte, z.breite, z.hoehe)) continue;
    let ergebnis = null;
    try {
      ergebnis = strahlenProbe(z, lage.welt);
      zaehl.proben += 1;
    } catch {
      zaehl.probenFehler += 1;
    }
    // Eine Probe, die nicht geht, heisst: kein Bild (``verdecktAus``).
    const verdeckt = verdecktAus(ergebnis);
    urteile.set(e.moebel, { verdeckt, ansicht });
    if (!alt || alt.verdeckt !== verdeckt) geaendert = true;
  }
  if (geaendert) neuZeichnen();
}

// ═════════════════════════════════════════════════════════════════════════
// 5. Das Fenster: Liste und Blatt
// ═════════════════════════════════════════════════════════════════════════

const FENSTER_STIL =
  'position:absolute;box-sizing:border-box;padding:12px 14px;border-radius:16px;pointer-events:auto;overflow:auto;' +
  'border:1px solid rgba(255,196,120,.45);background:rgba(14,21,38,.95);box-shadow:0 8px 30px rgba(0,0,0,.5);' +
  'color:#e6eefc;font:500 13px Figtree,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif';
const CHIP = 'font:inherit;color:inherit;border:0;border-radius:999px;padding:5px 11px;cursor:pointer;background:rgba(255,255,255,.08);min-height:28px';
const CHIP_AN = 'background:rgba(255,196,120,.9);color:#1a1206';
const KLEIN = 'font-size:11px;line-height:1.35;color:rgba(230,238,252,.7)';
const UEBERSCHRIFT = 'font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:rgba(255,196,120,.9);margin:10px 0 5px';
const FELD = 'font:inherit;color:#e6eefc;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.18);border-radius:8px;padding:5px 8px;min-height:28px;max-width:100%;box-sizing:border-box';

function stoppen(knoten) {
  for (const art of ['pointerdown', 'wheel', 'touchstart', 'mousedown']) {
    knoten.addEventListener(art, (ereignis) => ereignis.stopPropagation(), { passive: true });
  }
}

function chip(beschriftung, beiKlick, an = false) {
  const b = el('button', an ? `${CHIP};${CHIP_AN}` : CHIP, beschriftung);
  b.type = 'button';
  b.setAttribute('aria-pressed', an ? 'true' : 'false');
  b.addEventListener('click', beiKlick);
  return b;
}

function fensterBauen() {
  const wurzel = el('div', `${FENSTER_STIL};right:12px;bottom:${FENSTER_UNTEN}px;width:min(460px,calc(100% - 24px));max-height:calc(100% - 140px)`);
  wurzel.setAttribute('role', 'dialog');
  wurzel.setAttribute('aria-label', 'Bildschirmbild');
  wurzel.setAttribute('data-hp-bildschirm-fenster', '1');
  wurzel.tabIndex = -1;
  const kopf = el('div', 'display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px');
  const titel = el('strong', 'font-size:15px;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap', 'Bildschirmbild');
  const zu = el('button', `${CHIP};padding:2px 10px;font-size:16px`, '×');
  zu.type = 'button';
  zu.setAttribute('aria-label', 'Schliessen');
  zu.addEventListener('click', fensterZu);
  kopf.append(titel, zu);
  const inhalt = el('div', '');
  wurzel.append(kopf, inhalt);
  stoppen(wurzel);
  wurzel.addEventListener('keydown', (ereignis) => {
    if (ereignis.key === 'Escape') {
      ereignis.stopPropagation();
      if (blattId) listeAuf();
      else fensterZu();
    }
  });
  return { wurzel, titel, inhalt, vorschau: null, vorschauSchluessel: '', blattSchluessel: '' };
}

function fensterLegen() {
  if (!ebeneFenster || !ebeneFenster.wurzel || !fenster || !fenster.wurzel.isConnected) return;
  const r = ebeneFenster.wurzel.getBoundingClientRect();
  if (!(r.height > 0)) return;
  let dockOben = null;
  try {
    const gruppe = knopf && knopf.element && knopf.element.parentNode;
    const dock = gruppe && gruppe.parentNode;
    const dr = dock && typeof dock.getBoundingClientRect === 'function' ? dock.getBoundingClientRect() : null;
    const gr = gruppe && typeof gruppe.getBoundingClientRect === 'function' ? gruppe.getBoundingClientRect() : null;
    if (gr && gr.height > 0) dockOben = dr && dr.height > 0 && dr.height < r.height * 0.6 ? dr.top : gr.top;
  } catch {
    dockOben = null;
  }
  const raum = fensterRaum({ buehneOben: r.top, buehneUnten: r.bottom, dockOben });
  fenster.wurzel.style.bottom = `${raum.unten}px`;
  fenster.wurzel.style.maxHeight = `${raum.maxHoehe}px`;
}

function fensterAuf() {
  if (!ebeneFenster || !ebeneFenster.wurzel) return;
  if (!fenster) fenster = fensterBauen();
  if (!fenster.wurzel.isConnected) ebeneFenster.wurzel.append(fenster.wurzel);
  const war = fensterOffen;
  fensterOffen = true;
  // Am selben Platz liegen sonst andere Fenster darunter: Sie treten zurück.
  if (fenstergruppe) fenstergruppe.geoeffnet();
  if (knopf) knopf.aktiv(true);
  beruehrt();
  hoererAbgleichen();
  fensterAktualisieren();
  fensterLegen();
  if (!war && Date.now() - datenZeit > 4000) abfragen();
  try {
    fenster.wurzel.focus({ preventScroll: true });
  } catch {
    // Kein Fokus - dann eben nicht.
  }
}

function fensterZu() {
  blattZu();
  if (fenster && fenster.wurzel.isConnected) fenster.wurzel.remove();
  fensterOffen = false;
  if (knopf) knopf.aktiv(false);
  hoererAbgleichen();
}

function fensterUmschalten() {
  if (fensterOffen) fensterZu();
  else {
    blattId = null;
    fensterAuf();
  }
}

function listeAuf() {
  blattId = null;
  entwurf = null;
  meldungText = '';
  if (fenster) fenster.blattSchluessel = '';
  fensterAktualisieren();
}

/** Das Blatt eines Bildschirms öffnen. Es schaltet nichts. */
function blattAuf(id) {
  const e = eintragVon(id);
  if (!e || !ebeneFenster) return false;
  if (!fensterOffen) fensterAuf();
  if (blattId !== id) {
    blattId = id;
    entwurf = daten.darfEinrichten ? entwurfAus(e) : null;
    meldungText = '';
    if (fenster) fenster.blattSchluessel = '';
    blattGemeldet = { id: null, blatt: false, kamera: false, versuche: 0 };
  }
  beruehrt();
  fensterAktualisieren();
  fensterLegen();
  blattProtokollieren();
  neuZeichnen();
  if (sichtbar()) bilderHolen();
  return true;
}

function blattZu() {
  const war = blattId;
  blattId = null;
  entwurf = null;
  meldungText = '';
  if (fenster) fenster.blattSchluessel = '';
  if (war) {
    // Das grosse Bild gehört dem Blatt: Die nächste Runde holt das kleine.
    for (const eintrag of kameraBilder.values()) bitmapFreigeben(eintrag);
    kameraBilder.clear();
    neuZeichnen();
  }
}

/** Eine Zeile mit Namen links und Zustand rechts, ein Tipp öffnet das Blatt. */
function zeileBauen(e) {
  const huellen = el('button', 'display:flex;align-items:center;gap:10px;width:100%;text-align:left;font:inherit;color:inherit;border:0;padding:6px 4px;background:transparent;cursor:pointer;border-radius:8px');
  huellen.type = 'button';
  huellen.setAttribute('data-hp-bildschirm-zeile', e.moebel);
  huellen.addEventListener('click', () => blattAuf(e.moebel));
  const fleck = el('span', `flex:none;width:14px;height:14px;border-radius:4px;background:${e.an && e.farbe ? e.farbe : 'rgba(255,255,255,.18)'}`);
  const namen = el('span', 'flex:1;min-width:0');
  namen.append(el('div', 'font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis', e.name || 'Bildschirm ohne Gerät'));
  namen.append(el('div', `${KLEIN};white-space:nowrap;overflow:hidden;text-overflow:ellipsis`, laeuftText(e)));
  huellen.append(fleck, namen);
  return huellen;
}

function listeBauen() {
  const box = el('div', '');
  const schalter = el('div', 'display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin-bottom:8px');
  const an = ebeneGewollt();
  schalter.append(chip(an ? 'Im Haus zeigen: ein' : 'Im Haus zeigen: aus', ebeneUmlegen, an));
  box.append(schalter);
  if (geteilt && gewaehlt.an === null) {
    box.append(el('div', `${KLEIN};margin-bottom:8px`, 'Dieses Gerät ist geteilt: Das Bildschirmbild ist hier aus, bis du es einschaltest.'));
  }
  if (!daten || !daten.bildschirme.length) {
    box.append(el('div', 'font-size:13px;line-height:1.4;padding:6px 0', daten ? 'Im Haus ist noch kein Fernseher oder Monitor eingezeichnet.' : 'Einen Moment …'));
  } else {
    const liste = el('div', 'display:grid;gap:2px');
    for (const e of daten.bildschirme) liste.append(zeileBauen(e));
    box.append(liste);
    const satz = ausgelassenText(daten.ausgelassen);
    if (satz) box.append(el('div', `${KLEIN};margin-top:8px`, satz));
  }
  return box;
}

// ── Das Blatt ───────────────────────────────────────────────────────────

function vorschauMalen(flaeche, e) {
  const kamera = frischesBild(e);
  const art = inhaltsArt(e, { bitmapDa: Boolean(kamera && kamera.bitmap) });
  try {
    const g = flaeche.getContext('2d');
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, flaeche.width, flaeche.height);
    if (art === 'nichts') {
      g.fillStyle = '#10151f';
      g.fillRect(0, 0, flaeche.width, flaeche.height);
      return;
    }
    inhaltZeichnen(g, flaeche.width, flaeche.height, art, e, kamera ? kamera.bitmap : null);
  } catch {
    // Keine Fläche mehr.
  }
}

function auswahlFeld(optionen, aktuell, beiAenderung, leer) {
  const s = el('select', FELD);
  if (leer) {
    const o = el('option', '', leer);
    o.value = '';
    s.append(o);
  }
  for (const [wert, beschriftung] of optionen) {
    const o = el('option', '', beschriftung);
    o.value = wert;
    s.append(o);
  }
  s.value = aktuell;
  s.addEventListener('change', () => beiAenderung(s.value));
  return s;
}

function textFeld(wert, beiAenderung, hoechstens, platz) {
  const i = el('input', `${FELD};width:100%`);
  i.type = 'text';
  i.maxLength = hoechstens;
  i.value = wert;
  if (platz) i.placeholder = platz;
  i.addEventListener('input', () => beiAenderung(i.value));
  return i;
}

function regelBauen(r, nr, auswahl, neuBauen) {
  const box = el('div', 'border:1px solid rgba(255,255,255,.14);border-radius:10px;padding:8px;margin-bottom:8px;display:grid;gap:6px');
  const fuehler = (auswahl.fuehler || []).map((f) => [f.id, f.name]);
  if (r.fuehler && !fuehler.some(([id]) => id === r.fuehler)) fuehler.push([r.fuehler, r.fuehler]);
  box.append(auswahlFeld(fuehler, r.fuehler, (w) => { r.fuehler = w; }, 'Fühler wählen'));
  const zeile = el('div', 'display:flex;gap:6px;flex-wrap:wrap');
  zeile.append(auswahlFeld(Object.entries(VERGLEICH_TEXT), r.vergleich, (w) => { r.vergleich = w; }));
  const wert = textFeld(r.wert, (w) => { r.wert = w; }, MAX_TEXT, 'Wert, zum Beispiel on');
  wert.style.width = '9em';
  zeile.append(wert);
  box.append(zeile);
  const farben = (auswahl.palette || []).map((p) => [p.name, p.name]);
  const gestaltung = el('div', 'display:flex;gap:6px;flex-wrap:wrap');
  gestaltung.append(auswahlFeld(farben, r.tafel.farbe, (w) => { r.tafel.farbe = w; }));
  gestaltung.append(auswahlFeld(SYMBOLE.map((s) => [s, SYMBOL_TEXT[s]]), r.tafel.symbol || '', (w) => { r.tafel.symbol = w || null; }, 'Kein Symbol'));
  box.append(gestaltung);
  box.append(textFeld(r.tafel.text, (w) => { r.tafel.text = w; }, MAX_TEXT, 'Text auf der Tafel'));
  const weg = chip('Regel entfernen', () => {
    entwurf.regeln.splice(nr, 1);
    neuBauen();
  });
  box.append(weg);
  return box;
}

/** Der Teil des Blatts, in dem der Berechtigte die Quelle wählt. */
function editorBauen(e) {
  const box = el('div', '');
  const auswahl = daten.auswahl || { kameras: [], fuehler: [], palette: [] };
  const neuBauen = () => {
    box.replaceChildren();
    inhaltBauen();
  };
  const inhaltBauen = () => {
    box.append(el('div', UEBERSCHRIFT, 'Quelle'));
    const zeile = el('div', 'display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px');
    for (const art of QUELLEN) {
      zeile.append(chip(QUELLE_TEXT[art], () => {
        entwurf.art = art;
        neuBauen();
      }, entwurf.art === art));
    }
    box.append(zeile);
    if (entwurf.art === 'kamera') {
      const k = auswahlFeld(auswahl.kameras.map((x) => [x.id, x.name]), entwurf.kamera, (w) => { entwurf.kamera = w; }, 'Kamera wählen');
      box.append(k);
      if (!auswahl.kameras.length) box.append(el('div', KLEIN, 'Es gibt keine Kamera, die du sehen darfst.'));
      const mehrKameras = auswahlAusgelassenText('kameras', auswahl.ausgelassen && auswahl.ausgelassen.kameras);
      if (mehrKameras) box.append(el('div', KLEIN, mehrKameras));
    }
    if (entwurf.art === 'fuehler') {
      box.append(el('div', KLEIN, `Die erste Regel, die zutrifft, bestimmt die Tafel (höchstens ${MAX_REGELN}). Ohne Treffer läuft das Automatische.`));
      const mehrFuehler = auswahlAusgelassenText('fuehler', auswahl.ausgelassen && auswahl.ausgelassen.fuehler);
      if (mehrFuehler) box.append(el('div', KLEIN, mehrFuehler));
      entwurf.regeln.forEach((r, nr) => box.append(regelBauen(r, nr, auswahl, neuBauen)));
      if (entwurf.regeln.length < MAX_REGELN) {
        box.append(chip('Regel hinzufügen', () => {
          entwurf.regeln.push(regelNeu(auswahl));
          neuBauen();
        }));
      }
    }
    const status = el('div', `${KLEIN};margin-top:8px`, meldungText);
    status.setAttribute('aria-live', 'polite');
    status.setAttribute('data-hp-bildschirm-status', '1');
    const leiste = el('div', 'display:flex;gap:6px;flex-wrap:wrap;margin-top:8px');
    leiste.append(
      chip('Speichern', () => speichernKlick(e.moebel, status), true),
      chip('Zurücksetzen', () => zuruecksetzenKlick(e.moebel, status)),
    );
    box.append(leiste, status);
  };
  inhaltBauen();
  return box;
}

async function speichernAnfrage(koerper) {
  zaehl.speichern += 1;
  const antwort = await anfrage('bildschirme', { inhalt: koerper, frist: 10000 });
  if (antwort.status === 200) return { ok: true };
  let satz = '';
  try {
    const roh = await antwort.json();
    satz = roh && typeof roh.detail === 'string' ? roh.detail.slice(0, 200) : '';
  } catch {
    satz = '';
  }
  return { ok: false, satz: satz || 'Das Speichern hat nicht geklappt.' };
}

async function speichernKlick(id, status) {
  const ergebnis = speicherKoerper(id, entwurf, daten && daten.auswahl);
  if (ergebnis.fehler) {
    status.textContent = ergebnis.fehler;
    return;
  }
  status.textContent = 'Wird gespeichert …';
  try {
    const r = await speichernAnfrage(ergebnis.koerper);
    meldungText = r.ok ? 'Gespeichert.' : r.satz;
    status.textContent = meldungText;
    if (r.ok) abfragen();
  } catch {
    status.textContent = 'Der Hub antwortet gerade nicht.';
  }
}

async function zuruecksetzenKlick(id, status) {
  status.textContent = 'Wird zurückgesetzt …';
  try {
    const r = await speichernAnfrage({ bildschirme: { [id]: null } });
    meldungText = r.ok ? 'Zurückgesetzt.' : r.satz;
    if (r.ok) {
      const e = eintragVon(id);
      entwurf = { art: 'auto', kamera: '', regeln: [] };
      if (e) e.regeln = [];
      if (fenster) fenster.blattSchluessel = '';
      abfragen();
    }
    status.textContent = meldungText;
  } catch {
    status.textContent = 'Der Hub antwortet gerade nicht.';
  }
}

function blattBauen(e) {
  const box = el('div', '');
  const kopf = el('div', 'display:flex;align-items:center;gap:8px;margin-bottom:8px');
  kopf.append(chip('‹ Liste', listeAuf));
  box.append(kopf);
  const vorschau = el('canvas', 'display:block;width:100%;height:auto;border-radius:8px;background:rgba(255,255,255,.06);aspect-ratio:16/9');
  vorschau.width = 640;
  vorschau.height = 360;
  vorschau.setAttribute('data-hp-bildschirm-vorschau', '1');
  box.append(vorschau);
  const laeuft = el('div', 'font-size:14px;line-height:1.35;margin-top:8px');
  laeuft.setAttribute('aria-live', 'polite');
  const quelle = el('div', KLEIN);
  const grund = el('div', `${KLEIN};margin-top:4px`);
  box.append(laeuft, quelle, grund);
  if (daten.darfEinrichten && entwurf) box.append(editorBauen(e));
  else if (wirksameQuelle(e) !== 'auto') box.append(el('div', `${KLEIN};margin-top:8px`, 'Die Quelle richtet ein, wer den Plan ändern darf.'));
  else box.append(el('div', `${KLEIN};margin-top:8px`, 'Das Blatt zeigt nur an - geschaltet wird an der Kachel im Raum.'));
  return { box, vorschau, laeuft, quelle, grund };
}

function fensterAktualisieren() {
  if (!fenster || !fenster.wurzel.isConnected) return;
  if (!daten) {
    fenster.inhalt.replaceChildren(el('div', 'padding:6px 0', 'Einen Moment …'));
    return;
  }
  const e = blattId ? eintragVon(blattId) : null;
  if (!e) {
    fenster.titel.textContent = 'Bildschirmbild';
    // Die Liste ändert sich mit jeder Lage: neu bauen, wenn sie anders aussieht.
    const schluessel = `liste|${ebeneGewollt()}|${geteilt}|${daten.ausgelassen}|${daten.bildschirme.map((b) => `${b.moebel}:${b.an}:${b.app}:${b.titel}:${b.quelle.art}`).join(';')}`;
    if (fenster.blattSchluessel !== schluessel) {
      fenster.blattSchluessel = schluessel;
      fenster.vorschau = null;
      fenster.inhalt.replaceChildren(listeBauen());
    }
    return;
  }
  fenster.titel.textContent = e.name || 'Bildschirm ohne Gerät';
  const schluessel = `blatt|${e.moebel}|${daten.darfEinrichten}|${Boolean(daten.auswahl)}`;
  if (fenster.blattSchluessel !== schluessel) {
    fenster.blattSchluessel = schluessel;
    fenster.vorschau = blattBauen(e);
    fenster.inhalt.replaceChildren(fenster.vorschau.box);
  }
  const v = fenster.vorschau;
  v.laeuft.textContent = laeuftText(e);
  v.quelle.textContent = `Quelle: ${quelleText(e, daten.auswahl)}`;
  const f = flaechen.get(e.moebel);
  const satz = f && !f.zeigt ? grundText(f.grund) : '';
  v.grund.textContent = ebeneGewollt() ? (satz ? `Im Haus gerade nicht zu sehen: ${satz}` : '') : 'Die Ebene im Haus ist auf diesem Gerät aus.';
  vorschauMalen(v.vorschau, e);
}

// ═════════════════════════════════════════════════════════════════════════
// 6. Schalter, Berührung, Aufräumen
// ═════════════════════════════════════════════════════════════════════════

/** Die Ebene auf diesem Gerät ein- oder ausschalten und merken. */
function ebeneUmlegen() {
  gewaehlt = { an: !ebeneGewollt() };
  speichern(SPEICHER_KEY, JSON.stringify(gewaehlt));
  schlaeft = false;
  beruehrt();
  hoererAbgleichen();
  if (!gewaehlt.an) {
    alleVerbergen('etage');
    bilderLeeren();
  } else if (!daten || Date.now() - datenZeit > 4000) abfragen();
  neuZeichnen();
  if (fenster) fenster.blattSchluessel = '';
  fensterAktualisieren();
}

function leerlaufGilt() {
  return wandgeraet() || geteilt;
}

function beruehrt() {
  letzteBeruehrung = Date.now();
  if (schlaeft) {
    schlaeft = false;
    neuZeichnen();
    abfragen();
  }
}

/** Ruhen alle drei Minuten ohne Berührung: Fenster zu, Ebene aus, keine Anfragen mehr, bis jemand das Gerät anfasst. */
function leerlaufPruefen() {
  // Wer schon ruht, ruht: Sonst räumte jeder Takt von neuem auf und der Zähler stimmte nicht.
  if (schlaeft) return;
  if (!(fensterOffen || ebeneGewollt())) return;
  if (!leerlaufVorbei({ gilt: leerlaufGilt(), letzteBeruehrung, jetzt: Date.now() })) return;
  zaehl.leerlauf += 1;
  fensterZu();
  schlaeft = true;
  alleVerbergen('etage');
  bilderLeeren();
}

function hoererAnlegen() {
  if (hoererAn) return;
  hoererAn = true;
  for (const art of ['pointerdown', 'pointermove', 'wheel', 'touchstart', 'keydown']) {
    window.addEventListener(art, beruehrt, { capture: true, passive: true });
  }
}

function hoererAbbauen() {
  if (!hoererAn) return;
  hoererAn = false;
  for (const art of ['pointerdown', 'pointermove', 'wheel', 'touchstart', 'keydown']) {
    window.removeEventListener(art, beruehrt, { capture: true });
  }
}

/**
 * Die Berührungs-Hörer hängen nur dort und nur dann am Fenster, wo sie gebraucht
 * werden: an einem Wandgerät oder geteilten Tablet, solange die Ebene gewollt ist
 * oder das Fenster offen steht. Sonst hängt nichts am Fenster.
 */
function hoererAbgleichen() {
  if (leerlaufGilt() && (fensterOffen || ebeneGewollt())) hoererAnlegen();
  else hoererAbbauen();
}

function aufraeumenAlles() {
  generation += 1;
  clearTimeout(nachlaufUhr);
  nachlaufUhr = 0;
  bilderLeeren();
  huelle = null;
  flaechen.clear();
  urteile.clear();
  fenster = null;
  fensterOffen = false;
  blattId = null;
  entwurf = null;
  letzteZ = null;
  hoererAbbauen();
  if (knopf) knopf.aktiv(false);
}

function lageNoetig() {
  return abfrageNoetig({ hatDaten: Boolean(daten), ebeneAn: ebeneAn(), fensterOffen });
}

function takten() {
  leerlaufPruefen();
  if (lageNoetig() && !schlaeft) abfragen();
}

/** Alle Sekunde: Hat sich ein verknüpftes Gerät oder ein Fühler geändert, kommt die Lage vorzeitig. */
function zustandPruefen() {
  if (!daten || !ebeneAn() || abfrageLaeuft) return;
  const stempel = zustandsStempel(zustaende(), beobachtete(daten.bildschirme));
  if (stempel === zustandsMerke) return;
  zustandsMerke = stempel;
  if (fruehFaellig(letzteAbfrage, Date.now())) abfragen();
}

function einrichtenAlles() {
  if (eingerichtet) return;
  eingerichtet = true;
  gewaehlt = einstellungLesen(lesen(SPEICHER_KEY));
  letzteBeruehrung = Date.now();

  // Die Ebene liegt über dem Haus und unter den Pins; das Fenster ganz oben.
  ebeneBild = anmelden('bildschirm-ebene', {
    schicht: 'vor',
    zeichnen: flaechenZeichnen,
    braucht: ['scene', 'rayAt', 'renderer'],
    aufraeumen: () => {
      huelle = null;
      flaechen.clear();
      urteile.clear();
    },
  });
  ebeneFenster = anmelden('bildschirm-fenster', {
    schicht: 'oben',
    zeichnen: fensterLegen,
    aufraeumen: aufraeumenAlles,
  });
  knopf = dockKnopf('bildschirmbild', {
    name: 'Bildschirmbild',
    titel: 'Was auf den Fernsehern und Monitoren im Haus läuft',
    beiTipp: fensterUmschalten,
  });
  fenstergruppe = fensterGruppe('bildschirm', () => {
    if (fensterOffen) fensterZu();
  });
  lageTakt = takt('bildschirm-lage', ABFRAGE_MS, takten);
  bildTakt = takt('bildschirm-bilder', () => (blattId ? BILD_BLATT_MS : BILD_MS), bilderHolen);
  zustandTakt = takt('bildschirm-zustand', 1000, zustandPruefen);
  // Ein Tipp auf einen Bildschirm im Haus meldet «mehr Info»: Dann öffnet das Blatt - und die
  // Meldezeile der Brücke, die sonst nur «Name: Zustand» schriebe, bleibt still. Nur
  // Bildschirme dieses Hauses; eine Kamera oder ein Lautsprecher bleibt anderen überlassen.
  if (werkzeug && typeof werkzeug.beiMehrInfo === 'function') {
    abmeldenMehrInfo = werkzeug.beiMehrInfo((id) => {
      if (typeof id !== 'string' || !daten) return false;
      // Auf einem geteilten Tablet, das die Ebene nicht eingeschaltet hat, öffnet auch kein Blatt.
      if (geteilt && gewaehlt.an === null) return false;
      const e = daten.bildschirme.find((b) => b.entity === id);
      return e ? blattAuf(e.moebel) : false;
    });
  }
}

// ═════════════════════════════════════════════════════════════════════════
// 7. Was die Brücke ruft
// ═════════════════════════════════════════════════════════════════════════

/** Von bruecke.js gerufen, mit dem Werkzeug (Anfrage, Meldezeile, Panel, Wandgerät). */
export function start(mitWerkzeug) {
  if (werkzeug) return;
  werkzeug = mitWerkzeug;
  einrichtenAlles();
}

/** Der Zugang pausiert: Fenster und Blatt zu, Bilder und Lage vergessen. Die Bühnenhilfe räumt die Ebenen selbst ab. */
export function ruhen() {
  pausiert = true;
  blattId = null;
  fensterOffen = false;
  bilderLeeren();
  daten = null;
  datenZeit = 0;
  generation += 1;
  clearTimeout(nachlaufUhr);
  nachlaufUhr = 0;
  hoererAbbauen();
}

/** Der Zugang ist wieder da. */
export function weiter() {
  if (!werkzeug) return;
  if (pausiert) letzteBeruehrung = Date.now();
  if (sichtbar() && Date.now() - letzteAbfrage >= ABFRAGE_MS) abfragen();
}

/** Der Zugang ist endgültig weg. */
export function ende() {
  ruhen();
  for (const t of [lageTakt, bildTakt, zustandTakt]) if (t) t.abmelden();
  lageTakt = bildTakt = zustandTakt = null;
  if (fenstergruppe) fenstergruppe.abmelden();
  fenstergruppe = null;
  if (abmeldenMehrInfo) abmeldenMehrInfo();
  abmeldenMehrInfo = null;
}

/** Zähler und Zustand für Messungen und Tests (nichts davon geht an den Hub). */
export function diagnose() {
  return {
    gewaehlt: { ...gewaehlt },
    geteilt,
    ebeneAn: ebeneAn(),
    schlaeft,
    fensterOffen,
    blattId,
    hatDaten: Boolean(daten),
    bildschirme: daten ? daten.bildschirme.length : 0,
    flaechen: [...flaechen].map(([id, f]) => ({ id, zeigt: f.zeigt, grund: f.grund, ecken: f.ecken, schluessel: f.schluessel })),
    urteile: [...urteile].map(([id, u]) => ({ id, verdeckt: u.verdeckt })),
    kameraBilder: [...kameraBilder].map(([id, b]) => ({ id, mitBild: Boolean(b.bitmap), zeit: b.zeit })),
    ansicht: ansichtDavor,
    letzteBeruehrung,
    leerlaufGilt: leerlaufGilt(),
    zaehler: { ...zaehl },
  };
}
