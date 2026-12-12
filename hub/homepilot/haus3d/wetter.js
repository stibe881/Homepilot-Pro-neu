/**
 * 3D-Haus: die Wetterlage draussen (Punkt 785) - HomePilots eigene Fassung.
 *
 * Das Haus zeigt, wie es in Zell gerade aussieht: Wolken, Niesel, Regen,
 * Starkregen, Schnee, Eisregen, Nebel, bei Gewitter auch Blitze, dazu der Wind
 * (die Streifen neigen sich, gedreht um die Nordrichtung des Plans). Gezeichnet
 * wird auf zwei eigene Ebenen in der Bühne, eine HINTER dem Haus (Tönung des
 * Himmels, Wolkenbank, was hinter dem Haus fällt, Nebel, Blitz) und eine DAVOR
 * (was vor dem Haus fällt, Aufprallringe auf den Dächern, dünner Schleier) -
 * `pointer-events:none`, Ziehen, Rad und Tippen gehen zum Haus durch.
 *
 * Was das **nicht** ist: Es ersetzt den Himmel von NeonPlan nicht (es tönt
 * ihn), und die Tropfen fallen nicht IM 3D-Raum, sondern als Streifen in
 * Weltkoordinaten über dem Bild: keine Pfützen, kein Schnee auf den Dächern,
 * keine nassen Flächen. Die Streifen kennen den Boden und die Dächer
 * (`dachGitter`), nicht die Wände. Alles Nähere und die Grenzen:
 * docs/haus3d.md, Abschnitt «Wetterlage».
 *
 * Die Quelle ist ein Modellwert des Wetterdienstes für Zell, nicht am Haus
 * gemessen. Weiss der Hub nichts Gültiges (Dienst nicht erreichbar, Wert älter
 * als zwei Stunden, unbekannter Code), wird NICHTS gezeichnet - es wird nie ein
 * Wetter erfunden.
 *
 * Gelesen wird nur: `camera` (Matrizen), `floors` (Etagen, ihre Räume und
 * Höhen), die gewählte Etage und die Ist-Höhe der Etagen aus der Bühnenhilfe
 * und `building.settings.north`. Geschrieben wird am Haus nichts, von der
 * Oberfläche wird keine ihrer Wetterfunktionen berührt (Regel 4 in
 * bruecke.js; der Wächter in hub/tests/test_haus3d_waechter.py hält es fest).
 *
 * Die Schleife, die Sichtbarkeitsprüfung, den Taktgeber und das Dock gibt es
 * schon (buehne.js): Hier läuft keine eigene. Eine verborgene Seite macht
 * deshalb null Anfragen und null Zeichnungen.
 *
 * Alles, was sich entscheiden lässt, steht als reine Funktion oben
 * (`export`, in node mit der echten Datei geprüft: hub/tests/test_haus3d_wetter.py).
 */

import { anmelden, anfrage, dockKnopf, fensterGruppe, lesen, sichtbar, speichern, takt } from './buehne.js';

// ═════════════════════════════════════════════════════════════════════════
// 0. Feste Grössen
// ═════════════════════════════════════════════════════════════════════════

/** Der Schlüssel im Speicher dieser Seite (je Gerät). Steht auch in SPEICHER_SCHLUESSEL der Bühnenhilfe. */
export const SPEICHER_KEY = 'homepilot.haus3d.wetter';
/** Wie oft die Lage beim Hub nachgefragt wird (ms) - nur, solange das Haus zu sehen ist. */
export const ABFRAGE_MS = 120000;
/** So alt darf ein Wert höchstens sein, um noch gezeichnet zu werden (s) - wie im Hub. */
export const ZU_ALT_S = 2 * 3600;
/** Bilder je Sekunde, solange etwas fällt. */
export const BILDER_JE_SEKUNDE = 20;
/** Höchstens so viele Teilchen, egal was kommt. */
export const MAX_TEILCHEN = 600;
/** So viele Aufprallringe zugleich. */
export const MAX_RINGE = 40;
/** Am Wandgerät hört der Niederschlag nach so langer Ruhe auf (ms). */
export const LEERLAUF_MS = 3 * 60 * 1000;
/** Auflösung der Ebenen im Verhältnis zur Bühne. */
export const SKALA_VOLL = 0.75;
export const SKALA_SPARSAM = 0.6;
/** Aufhellung durch einen Blitz, hinter dem Haus und davor (höchstens). */
export const BLITZ_HINTEN = 0.16;
export const BLITZ_VORN = 0.05;
/** Zwischen zwei Blitzen mindestens so lange (s). */
export const BLITZ_ABSTAND_MIN = 6;
/** Der Wächter: Läuft der Mittelwert der Zeichenzeit darüber (ms), sinkt die Güte. */
export const WAECHTER_GRENZE_MS = 6;
/** Die ersten Bilder zählen für den Wächter nicht (der Aufbau kostet einmalig). */
export const WAECHTER_ANLAUF = 20;
/** Auflösung des Dach-Gitters (m); bei sehr grossen Plänen gröber (siehe MAX_ZELLEN). */
export const GITTER_ZELLE = 0.25;
export const MAX_ZELLEN = 90000;

export const STUFEN = Object.freeze(['aus', 'sparsam', 'voll']);
export const ARTEN = Object.freeze(['kein', 'niesel', 'regen', 'eisregen', 'schnee']);

/** Fallgeschwindigkeit in m/s je Art. */
export const FALL = Object.freeze({ regen: 9, niesel: 3.2, eisregen: 6, schnee: 1.1 });

/** Wie viele Teilchen eine Stärke (0 bis 3) braucht, bei Bühnenfläche 1280 x 687. */
const TEILCHEN_BASIS = Object.freeze({
  regen: [0, 90, 230, 430],
  niesel: [0, 60, 140, 240],
  eisregen: [0, 80, 190, 330],
  schnee: [0, 70, 160, 300],
});

/**
 * Was die Vorschau zeigt, in derselben Form wie `lage` aus dem Hub. Eigenes Bild
 * dieses Geräts - nichts davon geht an den Hub.
 */
export const VORSCHAU = Object.freeze({
  Klar: { niederschlag: 'kein', staerke: 0, nebel: 0, blitz: false, hagel: false, wolken: 0.05, wind: { staerke: 0, boeen: 0, woher: null } },
  Wolken: { niederschlag: 'kein', staerke: 0, nebel: 0, blitz: false, hagel: false, wolken: 0.7, wind: { staerke: 0.15, boeen: 0.1, woher: null } },
  Nebel: { niederschlag: 'kein', staerke: 0, nebel: 0.8, blitz: false, hagel: false, wolken: 0.9, wind: { staerke: 0, boeen: 0, woher: null } },
  Niesel: { niederschlag: 'niesel', staerke: 2, nebel: 0.1, blitz: false, hagel: false, wolken: 0.9, wind: { staerke: 0.1, boeen: 0.1, woher: null } },
  Regen: { niederschlag: 'regen', staerke: 2, nebel: 0, blitz: false, hagel: false, wolken: 0.95, wind: { staerke: 0.2, boeen: 0.2, woher: null } },
  Starkregen: { niederschlag: 'regen', staerke: 3, nebel: 0.05, blitz: false, hagel: false, wolken: 1, wind: { staerke: 0.5, boeen: 0.5, woher: null } },
  Schnee: { niederschlag: 'schnee', staerke: 2, nebel: 0.05, blitz: false, hagel: false, wolken: 0.9, wind: { staerke: 0.1, boeen: 0.1, woher: null } },
  Gewitter: { niederschlag: 'regen', staerke: 3, nebel: 0, blitz: true, hagel: false, wolken: 1, wind: { staerke: 0.4, boeen: 0.6, woher: null } },
});

// ═════════════════════════════════════════════════════════════════════════
// 1. Reine Hilfen (rein, testbar)
// ═════════════════════════════════════════════════════════════════════════

export const klemme = (x, a, b) => Math.min(b, Math.max(a, x));

/** Eine endliche Zahl - oder `null`. */
function zahl(wert) {
  return typeof wert === 'number' && Number.isFinite(wert) ? wert : null;
}

/** Sanft auf ein Ziel zulaufen (rein, testbar): `tau` Sekunden bis rund 63 %. */
export const glaetten = (ist, ziel, dt, tau) => ist + (ziel - ist) * (1 - Math.exp(-dt / Math.max(0.001, tau)));

/** Wie hell der Himmel gerade ist (0 Nacht, 1 Tag) aus der Sonnenhöhe in Grad (rein, testbar). Unbekannt: mittel. */
export const tagesHelle = (hoehe) => (zahl(hoehe) !== null ? klemme((hoehe + 8) / 22, 0, 1) : 0.6);

/** Deckkraft der Tönung des Himmels aus Wolkenmenge und Tageshelle (rein, testbar). Höchstens 0,62, nachts weniger. */
export const toenung = (wolken, helle) =>
  klemme(0.62 * Math.pow(klemme(zahl(wolken) ?? 0, 0, 1), 1.6) * (0.35 + 0.65 * klemme(zahl(helle) ?? 0.6, 0, 1)), 0, 0.62);

/**
 * Wie viele Teilchen eine Stärke braucht (rein, testbar). `staerke` 0 bis 3 (darf
 * dazwischen liegen), `flaeche` die Bühne im Verhältnis zu 1280 x 687, `guete` der
 * Faktor des Wächters. Nie mehr als MAX_TEILCHEN.
 */
export function teilchenAnzahl(art, staerke, flaeche, guete) {
  const reihe = TEILCHEN_BASIS[art];
  if (!reihe) return 0;
  const s = klemme(zahl(staerke) ?? 0, 0, 3);
  const i = Math.floor(s);
  const t = s - i;
  const n = reihe[i] + (reihe[Math.min(3, i + 1)] - reihe[i]) * t;
  const mit = Math.round(n * klemme(zahl(flaeche) ?? 1, 0.5, 1.6) * klemme(zahl(guete) ?? 1, 0, 1));
  return Math.min(MAX_TEILCHEN, Math.max(0, mit));
}

/**
 * Wohin der Wind weht, als Einheitsvektor [x, z] der Planwelt (rein, testbar).
 * `woher` ist die gemeldete Richtung (0 = Norden, im Uhrzeigersinn), `north`
 * `settings.north` des Plans. Norden liegt bei north = 0 auf -z. Dieselbe
 * Rechnung wie `richtung_nach_welt` im Hub (core/haus3dwetter.py); ein Test hält
 * beide gegeneinander. Ohne Richtung `null`.
 */
export function richtungNachWelt(woher, north = 0) {
  const w = zahl(woher);
  if (w === null) return null;
  const nach = ((w + 180 + (zahl(north) ?? 0)) * Math.PI) / 180;
  return [Math.round(Math.sin(nach) * 1e4) / 1e4 + 0, Math.round(-Math.cos(nach) * 1e4) / 1e4 + 0];
}

/**
 * Der seitliche Wind in m/s als [x, z] (rein, testbar). Böen lassen ihn kurz
 * stärker werden, aber nie über 1,45 mal. Ohne bekannte Richtung weht er immer
 * in eine feste Richtung (sonst pendelte das Bild).
 */
export function windVektor(wind, boen, richtung, art, t) {
  const voll = art === 'schnee' ? 6 : 9;
  const stoss = 1 + klemme(boen, 0, 1) * 0.45 * Math.sin(t * 0.9) * Math.sin(t * 0.37 + 1);
  const betrag = klemme(wind, 0, 1) * voll * stoss;
  if (!richtung) return [betrag * 0.7, betrag * 0.3];
  return [richtung[0] * betrag, richtung[1] * betrag];
}

// ── Dach-Gitter ─────────────────────────────────────────────────────────

function imPolygon(punkte, px, pz) {
  let drin = false;
  for (let i = 0, j = punkte.length - 1; i < punkte.length; j = i, i += 1) {
    const [xi, zi] = punkte[i];
    const [xj, zj] = punkte[j];
    if (zi > pz !== zj > pz && px < ((xj - xi) * (pz - zi)) / (zj - zi) + xi) drin = !drin;
  }
  return drin;
}

/**
 * Ein Raster über dem Haus: je Zelle, welche Etage (Index in `etagen`) dort das
 * höchste Dach trägt, oder -1 (rein, testbar). `etagen` ist von unten nach oben
 * geordnet; jede: `{ raeume: [[[x, z], ...], ...], deckt }`. Eine Etage, die
 * nicht deckt (ausgeblendet oder als Geist abgeblendet), fängt nichts. Eine Zelle
 * zählt, wenn sie oder eine ihrer vier Nachbarpunkte im Abstand `rand` im Raum
 * liegt (die Wand ragt eine halbe Dicke über den Raum hinaus). Das Raster hält
 * MAX_ZELLEN ein: Ein sehr grosser Plan bekommt eine gröbere Zelle.
 */
export function dachGitter(etagen, zelle = GITTER_ZELLE, rand = 0.25) {
  let x0 = Infinity;
  let z0 = Infinity;
  let x1 = -Infinity;
  let z1 = -Infinity;
  for (const etage of etagen) {
    if (!etage.deckt) continue;
    for (const punkte of etage.raeume) {
      for (const [x, z] of punkte) {
        x0 = Math.min(x0, x);
        x1 = Math.max(x1, x);
        z0 = Math.min(z0, z);
        z1 = Math.max(z1, z);
      }
    }
  }
  if (!Number.isFinite(x0)) return { leer: true };
  x0 -= rand;
  z0 -= rand;
  x1 += rand;
  z1 += rand;
  let kante = zelle;
  if (((x1 - x0) / kante) * ((z1 - z0) / kante) > MAX_ZELLEN) kante = Math.sqrt(((x1 - x0) * (z1 - z0)) / MAX_ZELLEN);
  const nx = Math.max(1, Math.ceil((x1 - x0) / kante));
  const nz = Math.max(1, Math.ceil((z1 - z0) / kante));
  const etage = new Int16Array(nx * nz).fill(-1);
  etagen.forEach((e, index) => {
    if (!e.deckt) return;
    for (const punkte of e.raeume) {
      let a0 = Infinity;
      let a1 = -Infinity;
      let b0 = Infinity;
      let b1 = -Infinity;
      for (const [x, z] of punkte) {
        a0 = Math.min(a0, x);
        a1 = Math.max(a1, x);
        b0 = Math.min(b0, z);
        b1 = Math.max(b1, z);
      }
      const i0 = Math.max(0, Math.floor((a0 - rand - x0) / kante));
      const i1 = Math.min(nx - 1, Math.ceil((a1 + rand - x0) / kante));
      const j0 = Math.max(0, Math.floor((b0 - rand - z0) / kante));
      const j1 = Math.min(nz - 1, Math.ceil((b1 + rand - z0) / kante));
      for (let j = j0; j <= j1; j += 1) {
        for (let i = i0; i <= i1; i += 1) {
          if (etage[j * nx + i] >= index) continue;
          const px = x0 + (i + 0.5) * kante;
          const pz = z0 + (j + 0.5) * kante;
          if (
            imPolygon(punkte, px, pz) ||
            imPolygon(punkte, px - rand, pz) ||
            imPolygon(punkte, px + rand, pz) ||
            imPolygon(punkte, px, pz - rand) ||
            imPolygon(punkte, px, pz + rand)
          ) {
            etage[j * nx + i] = index;
          }
        }
      }
    }
  });
  return { x0, z0, x1, z1, zelle: kante, nx, nz, etage };
}

/**
 * Die Höhe, auf der ein Teilchen an dieser Stelle aufprallt (rein, testbar):
 * die Oberkante der obersten deckenden Etage, sonst der Boden. `oberkanten[i]`
 * ist die Oberkante der Etage `i` JETZT (Ist-Höhe, nicht das Ziel - beim
 * Etagenwechsel gleitet die Etage rund eine Sekunde).
 */
export function dachHoehe(gitter, oberkanten, x, z, boden) {
  if (!gitter || gitter.leer || x < gitter.x0 || z < gitter.z0 || x >= gitter.x1 || z >= gitter.z1) return boden;
  const index = gitter.etage[Math.floor((z - gitter.z0) / gitter.zelle) * gitter.nx + Math.floor((x - gitter.x0) / gitter.zelle)];
  return index < 0 ? boden : Math.max(boden, oberkanten[index]);
}

/** Steht ein Punkt (die Kamera im Rundgang) unter einem Dach? (rein, testbar) Dann gibt es von innen keinen Niederschlag im Bild. */
export function unterDach(gitter, oberkanten, boden, x, y, z) {
  if (!gitter || gitter.leer) return false;
  return dachHoehe(gitter, oberkanten, x, z, boden) > y + 0.05;
}

// ── Blickpunkt ──────────────────────────────────────────────────────────

/**
 * Wohin die Kamera schaut: der Schnittpunkt ihrer Blickachse mit der Ebene
 * y = ebeneY (rein, testbar). `pos`, `vor` als [x, y, z]; `null`, wenn die Achse
 * die Ebene nicht von oben trifft. Stimmt mit dem Ziel aus `viewKey` auf wenige
 * Zentimeter überein (gemessen).
 */
export function fokus(pos, vor, ebeneY) {
  if (![...pos, ...vor, ebeneY].every((n) => Number.isFinite(n))) return null;
  if (!(vor[1] < -0.05)) return null;
  const t = (pos[1] - ebeneY) / -vor[1];
  if (!(t > 0.5)) return null;
  return { x: pos[0] + vor[0] * t, z: pos[2] + vor[2] * t, d: t };
}

/** Die halbe Kantenlänge des Volumens um den Blickpunkt: so gross wie das, was die Kamera dort sieht (rein, testbar). */
export const halbweite = (d, fovGrad, aspekt) =>
  klemme(1.15 * d * Math.tan((fovGrad * Math.PI) / 360) * Math.max(1, aspekt), 4, 70);

// ── Projektion ──────────────────────────────────────────────────────────

/**
 * Ein Weltpunkt als Punkt der Bühne, ohne etwas anzulegen (rein, testbar): `P`
 * die Projektions-, `M` die Welt-zu-Kamera-Matrix (`.elements`), `aus` bekommt
 * `x`, `y` (Pixel der Bühne), `tiefe` (Abstand in Blickrichtung, negativ vor der
 * Kamera) und `vor` (liegt vor der Kamera). Dieselbe Rechnung wie `projizieren`
 * in buehne.js - ein Test hält beide gegeneinander; nur ohne ein neues Objekt je
 * Teilchen und Bild.
 */
export function projiziereNach(P, M, x, y, z, breite, hoehe, aus) {
  const vx = M[0] * x + M[4] * y + M[8] * z + M[12];
  const vy = M[1] * x + M[5] * y + M[9] * z + M[13];
  const vz = M[2] * x + M[6] * y + M[10] * z + M[14];
  const vw = M[3] * x + M[7] * y + M[11] * z + M[15];
  const cx = P[0] * vx + P[4] * vy + P[8] * vz + P[12] * vw;
  const cy = P[1] * vx + P[5] * vy + P[9] * vz + P[13] * vw;
  const cw = P[3] * vx + P[7] * vy + P[11] * vz + P[15] * vw;
  aus.x = ((cx / cw + 1) / 2) * breite;
  aus.y = ((1 - cy / cw) / 2) * hoehe;
  aus.tiefe = vz;
  aus.vor = cw > 0;
  return aus;
}

// ── Blitz ───────────────────────────────────────────────────────────────

/**
 * Die Helligkeit eines Blitzes (0 bis 1) zur Zeit `t` Sekunden nach dem Einsatz
 * (rein, testbar): ein Schlag, kurz darauf ein schwächerer. Nie mehr als zwei
 * Spitzen in einer Sekunde - das liegt weit unter den drei Blitzen, ab denen
 * Lichtreize für empfindliche Menschen zum Risiko werden (WCAG 2.3.1).
 */
export function blitzKurve(t) {
  const hell = (x, a) => (x < 0 ? 0 : x < 0.04 ? (x / 0.04) * a : a * Math.exp(-(x - 0.04) * 7));
  return Math.min(1, hell(t, 1) + hell(t - 0.22, 0.6));
}

/** Wann der nächste Blitz kommt (s) bei Stärke 1 bis 3 und Zufallszahl `r` in [0, 1): nie unter BLITZ_ABSTAND_MIN (rein, testbar). */
export const blitzAbstand = (staerke, r) =>
  BLITZ_ABSTAND_MIN + (1 - klemme(zahl(r) ?? 0, 0, 1)) * (34 - 8 * klemme(zahl(staerke) ?? 1, 1, 3));

// ── Wächter ─────────────────────────────────────────────────────────────

/**
 * Der Wächter über die Zeichenzeit (rein, testbar): Läuft der gleitende
 * Mittelwert über WAECHTER_GRENZE_MS, sinkt die Güte (mal 0,8, nicht unter 0,25);
 * bleibt er lange darunter, steigt sie langsam wieder. Die ersten Bilder zählen
 * nicht. Gibt einen neuen Zustand zurück, ändert den alten nicht.
 */
export function waechterSchritt(zustand, ms) {
  const bilder = zustand.bilder + 1;
  if (bilder <= WAECHTER_ANLAUF) return { ...zustand, bilder };
  const mittel = zustand.mittel ? zustand.mittel * 0.92 + ms * 0.08 : ms;
  let { guete, ruhig } = zustand;
  if (mittel > WAECHTER_GRENZE_MS && guete > 0.25) {
    guete = Math.max(0.25, guete * 0.8);
    ruhig = 0;
  } else if (mittel < 2.5) {
    ruhig += 1;
    if (ruhig > 300 && guete < 1) {
      guete = Math.min(1, guete * 1.15);
      ruhig = 0;
    }
  } else {
    ruhig = 0;
  }
  return { bilder, mittel, guete, ruhig };
}

// ── Stufe, Standard, Speicher ───────────────────────────────────────────

/**
 * Die Standardstufe eines Geräts (rein, testbar): «voll» auf einem gewöhnlichen
 * Gerät; «sparsam» (Himmel und Wolken, kein Niederschlag, keine Blitze) auf einem
 * Wandgerät und auf einem geteilten Wandtablet - ein Gerät, das Tag und Nacht im
 * 3D-Haus steht, würde sonst bei Regen dauernd zeichnen, und vor einem geteilten
 * Tablet steht, wer gerade vorbeikommt: Dort ist der Regen von sich aus aus.
 */
export function standardStufe({ wandgeraet = false, geteilt = false } = {}) {
  return wandgeraet || geteilt ? 'sparsam' : 'voll';
}

/**
 * Die gespeicherten Einstellungen dieses Geräts lesen (rein, testbar): Stufe und
 * Blitze. Was nicht lesbar oder ungültig ist, bleibt `null` bzw. gilt der
 * Standard (Blitze an) - nie ein Wurf.
 */
export function einstellungLesen(roh) {
  let wert = null;
  try {
    wert = JSON.parse(roh);
  } catch {
    wert = null;
  }
  const o = wert && typeof wert === 'object' && !Array.isArray(wert) ? wert : {};
  return {
    stufe: STUFEN.includes(o.stufe) ? o.stufe : null,
    blitz: typeof o.blitz === 'boolean' ? o.blitz : true,
  };
}

/**
 * Was der Hub antwortet, als Lage für das Bild (rein, testbar). Jeder Wert wird
 * geklemmt - was nicht stimmt, gilt als «nichts Gültiges». `alterS` rechnet das
 * Alter beim Empfang mit ein; ist es über ZU_ALT_S, gilt die Lage nicht mehr.
 * Gibt `{ lage, satz, grund, sonnenhoehe, geteilt }`; `lage` ist `null`, wenn
 * nichts zu zeichnen ist.
 */
export function antwortAuswerten(antwort, vergangeneS = 0) {
  const leer = { lage: null, satz: '', grund: 'unbekannt', sonnenhoehe: null, geteilt: false };
  if (!antwort || typeof antwort !== 'object') return leer;
  const geteilt = antwort.geteilt === true;
  if (antwort.vorhanden !== true) return { ...leer, grund: 'kein_wetter', geteilt };
  const o = antwort.lage;
  const grund = typeof antwort.grund === 'string' ? antwort.grund : 'unbekannt';
  if (!o || typeof o !== 'object') return { ...leer, grund, geteilt };
  const alter = (zahl(antwort.alter_s) ?? Infinity) + Math.max(0, vergangeneS);
  if (alter > ZU_ALT_S) return { ...leer, grund: 'zu_alt', geteilt };
  if (!ARTEN.includes(o.niederschlag)) return { ...leer, grund: 'kein_code', geteilt };
  const w = o.wind && typeof o.wind === 'object' ? o.wind : {};
  const lage = {
    niederschlag: o.niederschlag,
    staerke: klemme(zahl(o.staerke) ?? 0, 0, 3),
    nebel: klemme(zahl(o.nebel) ?? 0, 0, 1),
    blitz: o.blitz === true,
    hagel: o.hagel === true,
    wolken: klemme(zahl(o.wolken) ?? 0, 0, 1),
    wind: {
      staerke: klemme(zahl(w.staerke) ?? 0, 0, 1),
      boeen: klemme(zahl(w.boeen) ?? 0, 0, 1),
      woher: zahl(w.woher),
    },
  };
  // Ohne Niederschlag fällt nichts - auch wenn jemand eine Stärke mitschickt.
  if (lage.niederschlag === 'kein') {
    lage.staerke = 0;
    lage.blitz = false;
    lage.hagel = false;
  }
  const satz = typeof antwort.satz === 'string' ? antwort.satz.slice(0, 160) : '';
  return { lage, satz, grund: null, sonnenhoehe: zahl(antwort.sonnenhoehe), geteilt };
}

/**
 * Was gezeichnet wird, entschieden aus Stufe, Lage und den Umständen (rein,
 * testbar). Eingabe: `stufe`, `lage` (oder `null`), `blitzAn` (der Schalter),
 * `wenigBewegung` (prefers-reduced-motion), `leerlauf` (Wandgerät ohne
 * Berührung), `innen` (die Kamera steht unter einem Dach: Rundgang).
 *
 * - «aus» oder keine Lage: nichts.
 * - «sparsam»: Tönung, Wolkenbank und der Nebel hinter dem Haus - nie ein
 *   Teilchen, nie ein Blitz.
 * - «voll»: dazu der Niederschlag und der dünne Schleier vor dem Haus, und bei
 *   Gewitter die Blitze - aber nie bei «Bewegung reduzieren», im Leerlauf eines
 *   Wandgeräts und im Rundgang (dort nur die Tönung).
 */
export function zeichenplan({ stufe, lage, blitzAn = true, wenigBewegung = false, leerlauf = false, innen = false }) {
  const nichts = {
    an: false, toenung: false, wolkenbank: false, wolkenWandern: false,
    nebelHinten: 0, nebelVorn: 0, art: 'kein', staerke: 0, blitz: false, hagel: false,
  };
  if (stufe === 'aus' || !lage) return nichts;
  const voll = stufe === 'voll';
  const faellt = voll && !wenigBewegung && !leerlauf && !innen && lage.niederschlag !== 'kein' && lage.staerke > 0;
  return {
    an: true,
    toenung: true,
    wolkenbank: true,
    // Die Wolkenbank wandert nur, wenn jemand Bewegung will.
    wolkenWandern: !wenigBewegung,
    nebelHinten: lage.nebel,
    nebelVorn: voll && !innen ? lage.nebel : 0,
    art: faellt ? lage.niederschlag : 'kein',
    staerke: faellt ? lage.staerke : 0,
    blitz: voll && !wenigBewegung && !leerlauf && !innen && lage.blitz === true && blitzAn === true,
    hagel: faellt && lage.hagel === true,
  };
}

/**
 * Liegt die Wolkenbank im Bild? (rein, testbar) Dieselbe Frage entscheidet,
 * ob sie angezeigt wird **und** ob ihre Wanderung läuft: Eine Animation an
 * einem Element mit ``display:none`` kann Chromium nicht auf den Kompositor
 * legen, es tickt sie auf dem Hauptfaden weiter - gemessen 60 Stilberechnungen
 * je Sekunde und 6 bis 8 % einer CPU bei klarem Himmel, ohne dass etwas zu
 * sehen wäre. Wer die Bank verbirgt, muss darum auch ihre Animation anhalten.
 */
export const wolkenbankSichtbar = (plan, wolken) => Boolean(plan && plan.wolkenbank === true) && Number(wolken) > 0.05;

/** Steht das Wandgerät so lange still, dass der Niederschlag aufhört? (rein, testbar) */
export const imLeerlauf = (wandgeraet, jetztMs, letzteBeruehrungMs) =>
  wandgeraet === true && jetztMs - letzteBeruehrungMs > LEERLAUF_MS;

/**
 * Die Etagen für das Dach-Gitter aus dem Engine-Objekt (rein, testbar): von unten
 * nach oben geordnet nach der Ist-Höhe. `basisVon(id)` ist die Ist-Höhe der Etage
 * (aus der Bühnenhilfe, nicht `floorBase` - das ist das Ziel), `decktVon(id)`
 * sagt, ob sie sichtbar und fast deckend ist. Eine Etage ohne Räume trägt kein
 * Dach, bestimmt aber den Boden mit, solange sie sichtbar ist.
 */
export function etagenLesen(viewer, basisVon, decktVon) {
  const etagen = [];
  const liste = viewer && Array.isArray(viewer.floors) ? viewer.floors : [];
  for (const eintrag of liste) {
    const id = eintrag.floor.id;
    const basis = basisVon(id);
    if (!Number.isFinite(basis)) continue;
    const hoehe = zahl(eintrag.floor.height) ?? 2.5;
    const raeume = [];
    for (const raum of Array.isArray(eintrag.floor.rooms) ? eintrag.floor.rooms : []) {
      const p = raum && raum.points;
      if (!Array.isArray(p) || p.length < 3) continue;
      if (!p.every((q) => Array.isArray(q) && Number.isFinite(q[0]) && Number.isFinite(q[1]))) continue;
      raeume.push(p);
    }
    etagen.push({
      id,
      basis,
      oben: basis + hoehe,
      hoehe,
      raeume,
      sichtbar: eintrag.group.visible !== false,
      deckt: eintrag.group.visible !== false && decktVon(id) === true,
    });
  }
  etagen.sort((a, b) => a.basis - b.basis);
  return etagen;
}

/** Ein Schlüssel für alles, was am Raster hängt - ändert er sich, wird es neu gerechnet (rein, testbar). Die Höhen gehören nicht dazu: Sie gleiten. */
export function gitterSchluessel(etagen) {
  return etagen
    .map((e) => `${e.id}:${e.deckt ? 1 : 0}:${e.raeume.length}:${e.raeume.reduce((n, r) => n + r.length, 0)}`)
    .join('|');
}

// ═════════════════════════════════════════════════════════════════════════
// 2. Zustand dieser Datei
// ═════════════════════════════════════════════════════════════════════════

let werkzeug = null;
let eingerichtet = false;
let ebeneHinten = null; // Griff von anmelden()
let ebeneVorn = null;
let ebeneFenster = null;
let knopf = null;
let fenstergruppe = null; // Griff von fensterGruppe(): öffnet das Fenster, schliesst, was am selben Platz liegt
let abfrageTakt = null;

let stufe = 'voll';
let stufeGespeichert = false;
let blitzAn = true;
let vorschau = null; // Name aus VORSCHAU oder null: Live
let daten = null; // Ergebnis von antwortAuswerten (letzte gültige Antwort)
let datenZeit = 0; // wann sie ankam (ms)
let geteilt = false;
let pausiert = false; // ruhen() lief, weiter() noch nicht: die Lage ist vergessen und muss neu geholt werden
let letzteAbfrage = 0; // wann zuletzt gefragt wurde (ms), auch wenn es scheiterte
let letzteBeruehrung = Date.now();
let hoererAn = false;

const zaehl = {
  bilder: 0, ausgelassen: 0, abfragen: 0, abfragenFehler: 0, msSumme: 0, msMax: 0,
  teilchen: 0, hinten: 0, vorn: 0, ringe: 0, blitze: 0, gitterNeu: 0, gitterMs: 0,
  guete: 1, innen: false, leerlauf: false, art: 'kein', staerke: 0,
};

// Die Bilder und was darin lebt - alles wird beim Aufräumen verworfen.
let knoten = null; // { wolken, hinten, vorn, hg, vg, animation }
let welt = null; // { schluessel, gitter, etagen, boden, oben, mitte, radius, norden }
let letzterStempel = '';
let schmutz = true;
let letztesZ = null;
let letzteZeichnung = 0;
let ist = { staerke: 0, wolken: 0, nebel: 0, wind: 0, boen: 0 };
let wolkenSchluessel = '';
let planSchluessel = '';
let waechter = { bilder: 0, mittel: 0, guete: 1, ruhig: 0 };
let uhrZeit = 0; // Sekunden seit dem ersten Bild (für Wind und Blitz)
let blitzBeginn = -1;
let blitzNaechster = 0;
let letzterBlitz = -1000;
let blitzBahn = null;
const ringe = [];
const T = {
  x: new Float32Array(MAX_TEILCHEN),
  y: new Float32Array(MAX_TEILCHEN),
  z: new Float32Array(MAX_TEILCHEN),
  s: new Float32Array(MAX_TEILCHEN),
  n: 0,
  art: 'kein',
};
const VOL = { x: 0, z: 0, r: 8 };

// ═════════════════════════════════════════════════════════════════════════
// 3. Hilfen für Knoten
// ═════════════════════════════════════════════════════════════════════════

function el(tag, css, text) {
  const k = document.createElement(tag);
  if (css) k.style.cssText = css;
  if (text !== undefined && text !== null) k.textContent = text;
  return k;
}

let bewegungAbfrage = null;
/** Hat dieses Gerät «Bewegung reduzieren» eingestellt? Die Abfrage wird einmal angelegt und danach nur gelesen. */
function wenigBewegung() {
  try {
    if (!bewegungAbfrage && typeof matchMedia === 'function') bewegungAbfrage = matchMedia('(prefers-reduced-motion: reduce)');
    return Boolean(bewegungAbfrage && bewegungAbfrage.matches);
  } catch {
    return false;
  }
}

function jetztMs() {
  return typeof performance !== 'undefined' && performance.now ? performance.now() : Date.now();
}

function wandgeraet() {
  try {
    return Boolean(werkzeug && typeof werkzeug.wandgeraet === 'function' && werkzeug.wandgeraet());
  } catch {
    return false;
  }
}

function neuZeichnen() {
  schmutz = true;
  if (ebeneHinten) ebeneHinten.neu();
}

// ═════════════════════════════════════════════════════════════════════════
// 4. Die Ebenen: Knoten anlegen, Welt rechnen
// ═════════════════════════════════════════════════════════════════════════

const FLAECHE = 'position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none';

/** Die Canvas der beiden Ebenen und die Wolkenbank - angelegt, wenn sie fehlen (das Aufräumen leert die Wurzeln). */
function knotenSicherstellen() {
  if (!ebeneHinten || !ebeneVorn || !ebeneHinten.wurzel || !ebeneVorn.wurzel) return null;
  if (knoten && knoten.hinten.parentNode === ebeneHinten.wurzel && knoten.vorn.parentNode === ebeneVorn.wurzel) return knoten;
  const hinten = el('canvas', FLAECHE);
  const vorn = el('canvas', FLAECHE);
  const wolken = el(
    'canvas',
    'position:absolute;left:0;top:0;width:200%;height:46%;pointer-events:none;will-change:transform',
  );
  hinten.setAttribute('data-hp-wetter', 'hinten');
  vorn.setAttribute('data-hp-wetter', 'vorn');
  wolken.setAttribute('data-hp-wetter', 'wolken');
  ebeneHinten.wurzel.style.overflow = 'hidden';
  ebeneVorn.wurzel.style.overflow = 'hidden';
  ebeneHinten.wurzel.replaceChildren(wolken, hinten);
  ebeneVorn.wurzel.replaceChildren(vorn);
  knoten = { wolken, hinten, vorn, hg: hinten.getContext('2d'), vg: vorn.getContext('2d'), animation: null, skala: 0 };
  wolkenSchluessel = '';
  return knoten;
}

function wolkenWandern(an) {
  if (!knoten) return;
  const k = knoten;
  if (an && !k.animation && typeof k.wolken.animate === 'function') {
    try {
      k.animation = k.wolken.animate([{ transform: 'translateX(0)' }, { transform: 'translateX(-50%)' }], {
        duration: 240000,
        iterations: Infinity,
        direction: 'alternate',
        easing: 'linear',
      });
    } catch {
      k.animation = null;
    }
  } else if (!an && k.animation) {
    k.animation.cancel();
    k.animation = null;
  }
}

function aufraeumenEbenen() {
  if (knoten && knoten.animation) {
    try {
      knoten.animation.cancel();
    } catch {
      // Schon weg.
    }
  }
  knoten = null;
  welt = null;
  letzterStempel = '';
  letztesZ = null;
  schmutz = true;
  wolkenSchluessel = '';
  planSchluessel = '';
  T.n = 0;
  ringe.length = 0;
  blitzBeginn = -1;
  blitzBahn = null;
}

/**
 * Boden und Oberkante der Welt: die tiefste und die höchste Kante der **sichtbaren**
 * Etagen (rein, testbar). Eine ausgeblendete Etage zählt nicht - sonst reichte der
 * Regen durch das ausgeblendete Untergeschoss bis unter das Haus.
 */
export function weltGrenzen(etagen) {
  let boden = Infinity;
  let oben = -Infinity;
  for (const e of etagen) {
    if (!e.sichtbar) continue;
    boden = Math.min(boden, e.basis);
    oben = Math.max(oben, e.oben);
  }
  return { boden, oben };
}

/**
 * Die Welt des Hauses für das Dach-Gitter: die Etagen mit ihrer Ist-Höhe, der
 * Boden (die tiefste sichtbare Etage), die Oberkante, die Mitte. Das Raster wird
 * nur neu gerechnet, wenn sich etwas an den Räumen oder am Deckungszustand der
 * Etagen ändert - die Höhen gleiten, gehören aber nicht ins Raster.
 */
function weltRechnen(z) {
  const etagen = etagenLesen(z.viewer, (id) => z.basis(id), (id) => z.etageSichtbar(id));
  const sichtbare = etagen.filter((e) => e.sichtbar);
  if (!sichtbare.length) return (welt = { leer: true });
  const schluessel = gitterSchluessel(etagen);
  const { boden, oben } = weltGrenzen(etagen);
  if (!welt || welt.leer || welt.schluessel !== schluessel) {
    const t0 = jetztMs();
    const gitter = dachGitter(etagen);
    zaehl.gitterNeu += 1;
    zaehl.gitterMs = jetztMs() - t0;
    welt = { schluessel, gitter };
  }
  welt.etagen = etagen;
  welt.oberkanten = etagen.map((e) => e.oben);
  welt.boden = boden;
  welt.oben = oben;
  if (welt.gitter.leer) {
    welt.mitte = [0, (boden + oben) / 2, 0];
    welt.radius = 8;
  } else {
    const g = welt.gitter;
    welt.mitte = [(g.x0 + g.x1) / 2, (boden + oben) / 2, (g.z0 + g.z1) / 2];
    welt.radius = Math.max(g.x1 - g.x0, g.z1 - g.z0) / 2 + 3;
  }
  const b = z.viewer && z.viewer.building;
  welt.norden = zahl(b && b.settings && b.settings.north) ?? 0;
  return welt;
}

// ═════════════════════════════════════════════════════════════════════════
// 5. Zeichnen
// ═════════════════════════════════════════════════════════════════════════

const FARBE = { regen: '200,215,235', niesel: '200,215,235', eisregen: '215,230,250', schnee: '255,255,255' };

function lageJetzt() {
  if (vorschau && VORSCHAU[vorschau]) return VORSCHAU[vorschau];
  if (!daten || !daten.lage) return null;
  // Alt wird eine Lage auch ohne neue Antwort: Nach zwei Stunden ohne Meldung wird nichts mehr gezeichnet.
  return daten.alterS + (Date.now() - datenZeit) / 1000 > ZU_ALT_S ? null : daten.lage;
}

function wolkenBemalen(canvas, helle, dichte) {
  const g = canvas.getContext('2d');
  const w = (canvas.width = 1600);
  const h = (canvas.height = 300);
  g.clearRect(0, 0, w, h);
  const grau = Math.round(120 + 100 * helle - 50 * dichte);
  let samen = 7;
  const zufall = () => (samen = (samen * 16807) % 2147483647) / 2147483647;
  const n = Math.round(4 + 16 * dichte);
  for (let i = 0; i < n; i += 1) {
    const x = zufall() * w;
    const y = 30 + zufall() * 180;
    const r = 70 + zufall() * 110;
    const verlauf = g.createRadialGradient(x, y, 0, x, y, r);
    verlauf.addColorStop(0, `rgba(${grau},${grau + 6},${grau + 16},${0.5 * Math.min(1, dichte + 0.2)})`);
    verlauf.addColorStop(1, `rgba(${grau},${grau + 6},${grau + 16},0)`);
    g.fillStyle = verlauf;
    g.fillRect(x - r, y - r, 2 * r, 2 * r);
  }
}

function aussaeen(i, oben, hoch, boden) {
  const zuf = (a, b) => a + Math.random() * (b - a);
  T.x[i] = zuf(VOL.x - VOL.r, VOL.x + VOL.r);
  T.z[i] = zuf(VOL.z - VOL.r, VOL.z + VOL.r);
  const top = oben + 0.25 * VOL.r;
  T.y[i] = hoch ? top + zuf(0, 2) : zuf(boden, top);
  T.s[i] = zuf(0.6, 1.4);
}

function blitzBahnNeu(b, h) {
  const punkte = [];
  let x = b * (0.15 + Math.random() * 0.7);
  let y = 0;
  const ziel = h * (0.35 + Math.random() * 0.2);
  while (y < ziel) {
    punkte.push([x, y]);
    y += 14 + Math.random() * 20;
    x += (Math.random() - 0.5) * 36;
  }
  return punkte;
}

function viewStempel(z) {
  const k = z.viewer.viewKey;
  let s = `${z.breite}x${z.hoehe}|${z.etage}|${z.ruhig}`;
  for (let i = 0; i < k.length; i += 1) s += `,${k[i]}`;
  return s;
}

/**
 * Ein Bild zeichnen. Beide Ebenen rufen es mit demselben Zustand `z` - das
 * zweite Mal ist es sofort zu Ende.
 *
 * Zeichnet wird nur, wenn sich etwas geändert hat (neue Lage, Stufe, Grösse) oder
 * etwas in Bewegung ist (es fällt, es blitzt, ein Wert gleitet zum Ziel). Dann
 * trägt sich die Ebene für das nächste Bild der Schleife ein (`neu()`), und diese
 * läuft im Bildtakt - gezeichnet wird aber höchstens BILDER_JE_SEKUNDE-mal je
 * Sekunde, ausser die Ansicht bewegt sich: Dann folgen die Streifen dem Haus in
 * jedem Bild. Ohne Bewegung ruht die Schleife, und diese Datei kostet nichts.
 */
function bild(z) {
  if (z === letztesZ) return;
  letztesZ = z;
  const jetzt = jetztMs();

  const lage = lageJetzt();
  const stempel = viewStempel(z);
  const ansichtGeaendert = stempel !== letzterStempel;
  const k = knotenSicherstellen();
  if (!k) return;

  const skala = stufe !== 'voll' || waechter.guete < 0.5 ? SKALA_SPARSAM : SKALA_VOLL;
  const pw = Math.max(1, Math.round(z.breite * skala));
  const ph = Math.max(1, Math.round(z.hoehe * skala));
  const groesseNeu = k.hinten.width !== pw || k.hinten.height !== ph;

  // Der Rundgang: Steht die Kamera unter einem Dach, fällt von innen nichts ins Bild.
  let innen = false;
  const w = stufe === 'aus' || !lage ? null : weltRechnen(z);
  const kamera = z.viewer.camera;
  const e = kamera && kamera.matrixWorld && kamera.matrixWorld.elements;
  if (w && !w.leer && e && Number.isFinite(e[12]) && Number.isFinite(e[13]) && Number.isFinite(e[14])) {
    innen = unterDach(w.gitter, w.oberkanten, w.boden, e[12], e[13], e[14]);
  }
  zaehl.innen = innen;

  const leerlauf = imLeerlauf(wandgeraet(), Date.now(), letzteBeruehrung);
  zaehl.leerlauf = leerlauf;
  const plan = zeichenplan({ stufe, lage, blitzAn, wenigBewegung: wenigBewegung(), leerlauf, innen });
  // Ohne Haus (keine sichtbare Etage) gibt es nichts, worauf es fallen könnte.
  const faellt = plan.art !== 'kein' && Boolean(w) && !w.leer;

  // Wohin die gleitenden Werte laufen - sonst springt das Bild, wenn ein neuer Wert kommt.
  const ziel =
    lage && plan.an
      ? {
          staerke: faellt ? plan.staerke : 0,
          wolken: lage.wolken,
          nebel: Math.max(plan.nebelHinten, plan.nebelVorn),
          wind: lage.wind.staerke,
          boen: lage.wind.boeen,
        }
      : { staerke: 0, wolken: 0, nebel: 0, wind: 0, boen: 0 };
  const unterwegs = Object.keys(ist).some((feld) => Math.abs(ist[feld] - ziel[feld]) >= 0.01);
  const bewegt = faellt || plan.blitz || blitzBeginn >= 0 || T.n > 0 || unterwegs;
  const schluessel = [plan.an, plan.art, plan.blitz, plan.nebelHinten, plan.nebelVorn, lage && lage.wolken, daten && daten.sonnenhoehe].join('|');
  const planNeu = schluessel !== planSchluessel;

  if (!bewegt && !schmutz && !planNeu && !groesseNeu) {
    letzterStempel = stempel;
    return;
  }
  if (bewegt && !schmutz && !planNeu && !groesseNeu && !ansichtGeaendert && jetzt - letzteZeichnung < 1000 / BILDER_JE_SEKUNDE - 2) {
    zaehl.ausgelassen += 1;
    if (ebeneHinten) ebeneHinten.neu();
    return;
  }

  planSchluessel = schluessel;
  letzterStempel = stempel;
  schmutz = false;
  const dt = Math.min(0.1, Math.max(0.001, (jetzt - (letzteZeichnung || jetzt - 50)) / 1000));
  letzteZeichnung = jetzt;
  uhrZeit += dt;
  for (const feld of Object.keys(ist)) {
    ist[feld] = glaetten(ist[feld], ziel[feld], dt, 1.5);
    if (Math.abs(ist[feld] - ziel[feld]) < 0.01) ist[feld] = ziel[feld];
  }

  if (groesseNeu) {
    k.hinten.width = pw;
    k.hinten.height = ph;
    k.vorn.width = pw;
    k.vorn.height = ph;
  }
  const hg = k.hg;
  const vg = k.vg;
  hg.setTransform(skala, 0, 0, skala, 0, 0);
  vg.setTransform(skala, 0, 0, skala, 0, 0);
  hg.clearRect(0, 0, z.breite, z.hoehe);
  vg.clearRect(0, 0, z.breite, z.hoehe);

  if (!plan.an || !lage) {
    k.wolken.style.display = 'none';
    wolkenWandern(false);
    T.n = 0;
    zaehl.teilchen = 0;
    zaehl.hinten = 0;
    zaehl.vorn = 0;
    zaehl.art = 'kein';
    zaehl.staerke = 0;
    ringe.length = 0;
    return;
  }

  const t0 = jetztMs();
  // Himmel: Tönung hinter dem Haus und die Wolkenbank.
  const helle = tagesHelle(daten ? daten.sonnenhoehe : null);
  const ton = toenung(ist.wolken, helle);
  if (ton > 0.01) {
    hg.fillStyle = `rgba(${Math.round(70 + 40 * helle)},${Math.round(82 + 40 * helle)},${Math.round(100 + 30 * helle)},${ton.toFixed(3)})`;
    hg.fillRect(0, 0, z.breite, z.hoehe);
  }
  const bank = wolkenbankSichtbar(plan, ist.wolken);
  k.wolken.style.display = bank ? '' : 'none';
  const wf = `${Math.round(helle * 10)}:${Math.round(ist.wolken * 10)}`;
  if (wf !== wolkenSchluessel) {
    wolkenSchluessel = wf;
    wolkenBemalen(k.wolken, helle, ist.wolken);
  }
  wolkenWandern(plan.wolkenWandern && bank);

  // Teilchen: in Weltkoordinaten, ein Volumen um den Blickpunkt.
  if (faellt) {
    teilchenZeichnen(z, w, plan, lage, dt, innen, hg, vg);
  } else {
    T.n = 0;
    zaehl.teilchen = 0;
    zaehl.hinten = 0;
    zaehl.vorn = 0;
    ringe.length = 0;
  }
  zaehl.art = plan.art;
  zaehl.staerke = plan.staerke;

  // Nebel: ein Schleier hinter dem Haus, ein dünnerer davor (draussen).
  if (ist.nebel > 0.02) {
    const c = helle > 0.4 ? '205,214,224' : '60,70,86';
    if (plan.nebelVorn > 0.02) {
      const verlauf = vg.createLinearGradient(0, 0, 0, z.hoehe);
      const n = Math.min(ist.nebel, plan.nebelVorn);
      verlauf.addColorStop(0, `rgba(${c},${(0.2 * n).toFixed(3)})`);
      verlauf.addColorStop(1, `rgba(${c},${(0.34 * n).toFixed(3)})`);
      vg.fillStyle = verlauf;
      vg.fillRect(0, 0, z.breite, z.hoehe);
    }
    if (plan.nebelHinten > 0.02) {
      hg.fillStyle = `rgba(${c},${(0.35 * Math.min(ist.nebel, plan.nebelHinten)).toFixed(3)})`;
      hg.fillRect(0, 0, z.breite, z.hoehe);
    }
  }

  blitzZeichnen(z, plan, lage, hg, vg);

  const ms = jetztMs() - t0;
  zaehl.bilder += 1;
  zaehl.msSumme += ms;
  zaehl.msMax = Math.max(zaehl.msMax, ms);
  waechter = waechterSchritt(waechter, ms);
  zaehl.guete = Math.round(waechter.guete * 100) / 100;

  // Solange etwas fällt oder blitzt, läuft die Schleife im Bildtakt weiter; sonst ruht sie.
  if (faellt || plan.blitz || blitzBeginn >= 0 || Object.keys(ist).some((feld) => Math.abs(ist[feld] - ziel[feld]) >= 0.01)) {
    if (ebeneHinten) ebeneHinten.neu();
  }
}

function teilchenZeichnen(z, w, plan, lage, dt, innen, hg, vg) {
  const kamera = z.viewer.camera;
  const art = plan.art;
  const boden = w.boden;
  const oben = w.oben + 6;
  // Der Blickpunkt: Dort liegt das Volumen, das mit dem Zoom mitwächst.
  const m = kamera.matrixWorld && kamera.matrixWorld.elements;
  let fk = null;
  if (m) fk = fokus([m[12], m[13], m[14]], [-m[8], -m[9], -m[10]], w.mitte[1]);
  if (fk && Number.isFinite(kamera.fov) && Number.isFinite(kamera.aspect)) {
    VOL.x = fk.x;
    VOL.z = fk.z;
    VOL.r = halbweite(fk.d, kamera.fov, kamera.aspect);
  } else {
    VOL.x = w.mitte[0];
    VOL.z = w.mitte[2];
    VOL.r = Math.max(8, w.radius * 1.5);
  }
  if (T.art !== art) {
    T.art = art;
    T.n = 0;
  }
  const gewuenscht = teilchenAnzahl(art, ist.staerke, (z.breite * z.hoehe) / (1280 * 687), waechter.guete);
  while (T.n < Math.min(MAX_TEILCHEN, gewuenscht)) {
    aussaeen(T.n, oben, false, boden);
    T.n += 1;
  }
  if (T.n > gewuenscht) T.n = Math.max(0, gewuenscht);

  const richtung = richtungNachWelt(lage.wind.woher, w.norden);
  const wv = windVektor(ist.wind, ist.boen, richtung, art === 'schnee' ? 'schnee' : 'regen', uhrZeit);
  const fall = (FALL[art] || 9) * (plan.hagel ? 1.25 : 1);

  // Bewegen: fallen, vom Wind treiben, auf einem Dach oder dem Boden aufprallen.
  for (let i = 0; i < T.n; i += 1) {
    const vorher = T.y[i];
    let vx = wv[0];
    let vz = wv[1];
    if (art === 'schnee') {
      vx += Math.sin(uhrZeit * 0.9 + i) * 0.35;
      vz += Math.cos(uhrZeit * 0.7 + i * 1.7) * 0.35;
    }
    T.x[i] += vx * dt;
    T.z[i] += vz * dt;
    T.y[i] -= fall * T.s[i] * dt;
    const dach = dachHoehe(w.gitter, w.oberkanten, T.x[i], T.z[i], boden);
    if (T.y[i] <= dach && vorher > dach - 0.01) {
      if (art !== 'schnee' && ringe.length < MAX_RINGE) ringe.push({ x: T.x[i], y: dach, z: T.z[i], t: 0 });
      aussaeen(i, oben, true, boden);
    } else if (T.y[i] < boden - 0.5 || Math.abs(T.x[i] - VOL.x) > VOL.r * 1.4 || Math.abs(T.z[i] - VOL.z) > VOL.r * 1.4) {
      aussaeen(i, oben, true, boden);
    }
  }
  if (innen) return;

  // Zeichnen: hinter oder vor dem Haus, je nach Tiefe der Hausmitte.
  const P = kamera.projectionMatrix.elements;
  const M = kamera.matrixWorldInverse.elements;
  const mit = projiziereNach(P, M, w.mitte[0], w.mitte[1], w.mitte[2], z.breite, z.hoehe, { x: 0, y: 0, tiefe: 0, vor: false });
  const p0 = { x: 0, y: 0, tiefe: 0, vor: false };
  const p1 = { x: 0, y: 0, tiefe: 0, vor: false };
  let nh = 0;
  let nv = 0;
  const farbe = FARBE[art] || FARBE.regen;
  const gruppen = [[hg, 0.4], [vg, 0.62]];
  for (const [g, alpha] of gruppen) {
    g.lineCap = 'round';
    g.beginPath();
    g.strokeStyle = `rgba(${farbe},${alpha})`;
    g.fillStyle = `rgba(${farbe},${alpha + 0.1})`;
  }
  const hoehe = z.hoehe;
  const breite = z.breite;
  const brennweite = P[5] * (hoehe / 2);
  for (let i = 0; i < T.n; i += 1) {
    projiziereNach(P, M, T.x[i], T.y[i], T.z[i], breite, hoehe, p0);
    if (!p0.vor) continue;
    if (p0.x < -20 || p0.x > breite + 20 || p0.y < -20 || p0.y > hoehe + 20) continue;
    const hinten = p0.tiefe < mit.tiefe;
    const g = hinten ? hg : vg;
    if (hinten) nh += 1;
    else nv += 1;
    if (art === 'schnee') {
      const s = Math.max(1.2, Math.min(5, (0.05 * brennweite) / Math.max(0.5, -p0.tiefe)));
      g.rect(p0.x - s / 2, p0.y - s / 2, s, s);
    } else {
      const lang = 0.05;
      projiziereNach(P, M, T.x[i] - wv[0] * lang, T.y[i] + fall * T.s[i] * lang, T.z[i] - wv[1] * lang, breite, hoehe, p1);
      if (!p1.vor) continue;
      g.moveTo(p0.x, p0.y);
      g.lineTo(p1.x, p1.y);
    }
  }
  for (const [g] of gruppen) {
    if (art === 'schnee') g.fill();
    else {
      g.lineWidth = (art === 'niesel' ? 0.8 : 1.1) + (plan.hagel ? 0.5 : 0);
      g.stroke();
    }
  }
  zaehl.teilchen = T.n;
  zaehl.hinten = nh;
  zaehl.vorn = nv;

  // Aufprallringe auf den Dächern und am Boden.
  for (let i = ringe.length - 1; i >= 0; i -= 1) {
    const ring = ringe[i];
    ring.t += dt;
    if (ring.t > 0.35) {
      ringe.splice(i, 1);
      continue;
    }
    projiziereNach(P, M, ring.x, ring.y, ring.z, breite, hoehe, p0);
    if (!p0.vor) continue;
    vg.beginPath();
    vg.strokeStyle = `rgba(210,225,245,${(0.5 * (1 - ring.t / 0.35)).toFixed(2)})`;
    vg.lineWidth = 1;
    vg.ellipse(p0.x, p0.y, 2 + ring.t * 9, 1 + ring.t * 4, 0, 0, 6.3);
    vg.stroke();
  }
  zaehl.ringe = ringe.length;
}

/** Wo der Blitz gerade steht (nur zum Prüfen): `beginn` -1 ohne Blitz, `naechster` 0 ohne Plan. */
export const blitzZustand = () => ({ beginn: blitzBeginn, naechster: blitzNaechster });

/** `zeit`: Sekunden seit dem ersten Bild - nur die Prüfung setzt sie selbst. */
export function blitzZeichnen(z, plan, lage, hg, vg, zeit = uhrZeit) {
  if (!plan.blitz) {
    // Ein Blitz, der gerade lief, wird nicht zu Ende gezeichnet: Der Schalter, «Bewegung
    // reduzieren», der Leerlauf und der Rundgang gelten sofort. Der nächste kommt
    // dann nicht gleich, sondern erst nach einer Weile.
    blitzBeginn = -1;
    blitzBahn = null;
    blitzNaechster = 0;
    return;
  }
  // Der erste Blitz eines Gewitters kommt nicht beim ersten Bild, sondern nach ein paar Sekunden.
  if (blitzNaechster === 0) blitzNaechster = zeit + 1.5 + Math.random() * 4;
  if (blitzBeginn < 0 && zeit >= blitzNaechster && zeit - letzterBlitz >= BLITZ_ABSTAND_MIN) {
    blitzBeginn = zeit;
    letzterBlitz = zeit;
    blitzBahn = blitzBahnNeu(z.breite, z.hoehe);
    zaehl.blitze += 1;
  }
  if (blitzBeginn < 0) return;
  const t = zeit - blitzBeginn;
  const hell = blitzKurve(t);
  if (hell < 0.01 && t > 0.6) {
    blitzBeginn = -1;
    blitzBahn = null;
    blitzNaechster = zeit + blitzAbstand(lage.staerke, Math.random());
    return;
  }
  hg.fillStyle = `rgba(215,228,255,${(BLITZ_HINTEN * hell).toFixed(3)})`;
  hg.fillRect(0, 0, z.breite, z.hoehe);
  vg.fillStyle = `rgba(215,228,255,${(BLITZ_VORN * hell).toFixed(3)})`;
  vg.fillRect(0, 0, z.breite, z.hoehe);
  if (blitzBahn && t < 0.3) {
    hg.strokeStyle = `rgba(235,240,255,${(0.9 * hell).toFixed(2)})`;
    hg.lineWidth = 2;
    hg.beginPath();
    blitzBahn.forEach(([x, y], i) => (i ? hg.lineTo(x, y) : hg.moveTo(x, y)));
    hg.stroke();
  }
}

// ═════════════════════════════════════════════════════════════════════════
// 6. Daten holen
// ═════════════════════════════════════════════════════════════════════════

/** Die Lage beim Hub nachfragen. Ein Fehler lässt die letzte Lage stehen - sie altert von selbst aus. */
let abfrageLaeuft = false;

async function abfragen() {
  if (!werkzeug || abfrageLaeuft) return;
  abfrageLaeuft = true;
  pausiert = false;
  letzteAbfrage = Date.now();
  zaehl.abfragen += 1;
  try {
    const antwort = await anfrage('wetter', { frist: 10000 });
    if (antwort.status !== 200) throw new Error(String(antwort.status));
    const roh = await antwort.json();
    const auswertung = antwortAuswerten(roh, 0);
    datenZeit = Date.now();
    daten = { ...auswertung, roh, alterS: zahl(roh && roh.alter_s) ?? Infinity };
    geteilt = auswertung.geteilt;
    if (!stufeGespeichert) stufe = standardStufe({ wandgeraet: wandgeraet(), geteilt });
  } catch {
    // Keine Antwort: Das Alter der letzten Lage läuft weiter.
    zaehl.abfragenFehler += 1;
  } finally {
    abfrageLaeuft = false;
  }
  neuZeichnen();
  fensterAktualisieren();
}

/** Ohne Mass vom Dock: so weit steht das Fenster über dem unteren Rand der Bühne (px). */
export const FENSTER_UNTEN = 112;
/** Unter dieser Höhe (px) lässt das Fenster die Nebensätze weg. */
export const FENSTER_KOMPAKT_UNTER = 300;

/**
 * Wo steht das Fenster über dem Dock, und wie hoch darf es werden? (rein,
 * testbar) Das Dock von NeonPlan liegt über der Bühne - und damit über dem
 * Fenster, das in der Bühne wohnt: Ragt es hinein, malt NeonPlans Knopf
 * «Anzeige» über unsere Stufenzeile (gemessen auf 320 × 568). Darum sitzt das
 * Fenster **über** der Oberkante des Docks. Auf niedrigen Telefonen bleibt dann
 * wenig Höhe übrig (`kompakt`): Das Fenster scrollt, und die Nebensätze fallen
 * weg. Kennt man das Dock nicht (`dockOben` fehlt oder liegt ausserhalb der
 * Bühne), gilt der feste Abstand.
 */
export function fensterRaum({ buehneOben, buehneUnten, dockOben }) {
  const hoehe = buehneUnten - buehneOben;
  if (!Number.isFinite(hoehe) || !(hoehe > 0)) return { unten: FENSTER_UNTEN, maxHoehe: 0, kompakt: true };
  const dockDa = Number.isFinite(dockOben) && dockOben > buehneOben && dockOben <= buehneUnten;
  const unten = dockDa ? Math.max(12, Math.round(buehneUnten - dockOben + 8)) : FENSTER_UNTEN;
  const maxHoehe = Math.max(0, Math.round(hoehe - unten - 12));
  return { unten, maxHoehe, kompakt: maxHoehe < FENSTER_KOMPAKT_UNTER };
}

/** Soll der Takt fragen? Mit der Stufe «aus» und geschlossenem Fenster wird nichts geholt (rein, testbar). */
export const abfrageNoetig = (stufeWahl, fensterIstOffen) => stufeWahl !== 'aus' || fensterIstOffen === true;

/** Nach einer Pause frühestens so schnell wieder fragen, wenn nichts vergessen wurde (ms). */
export const WEITER_ABSTAND_MS = ABFRAGE_MS / 2;

/**
 * Soll `weiter()` nachfragen? (rein, testbar) Die Brücke ruft `weiter` bei jedem
 * Stand (`stand`), den sie vom Hub bekommt - über den WebSocket nur einmal je
 * Verbindung, ohne WebSocket (ein Proxy, der ihn nicht durchlässt) aber bei
 * jeder HTTP-Abfrage des Standes. Gefragt wird deshalb nur, wenn nach einer Pause die Lage fehlt
 * (`pausiert`), noch nie gefragt wurde oder die letzte Frage länger als
 * `WEITER_ABSTAND_MS` her ist; sonst bliebe «alle 120 Sekunden» ein Versprechen,
 * das nur bei stehendem WebSocket gilt.
 */
export function weiterFaellig(istPausiert, letzteAbfrageMs, jetzt) {
  if (istPausiert === true) return true;
  if (!(letzteAbfrageMs > 0)) return true;
  return jetzt - letzteAbfrageMs >= WEITER_ABSTAND_MS;
}

function abfragenSinnvoll() {
  return abfrageNoetig(stufe, fensterOffen());
}

// ═════════════════════════════════════════════════════════════════════════
// 7. Das Fenster «Wetterlage»
// ═════════════════════════════════════════════════════════════════════════

const FENSTER_STIL =
  `position:absolute;right:12px;bottom:${FENSTER_UNTEN}px;width:min(320px,calc(100% - 24px));max-height:calc(100% - 140px);overflow:auto;` +
  'box-sizing:border-box;padding:12px 14px;border-radius:16px;pointer-events:auto;' +
  'border:1px solid rgba(255,196,120,.45);background:rgba(14,21,38,.94);box-shadow:0 8px 30px rgba(0,0,0,.5);' +
  'color:#e6eefc;font:500 13px Figtree,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif';
const CHIP = 'font:inherit;color:inherit;border:0;border-radius:999px;padding:5px 11px;cursor:pointer;background:rgba(255,255,255,.08);min-height:28px';
const CHIP_AN = 'background:rgba(255,196,120,.9);color:#1a1206';
const KLEIN = 'font-size:11px;line-height:1.35;color:rgba(230,238,252,.7)';
const UEBERSCHRIFT = 'font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:rgba(255,196,120,.9);margin:10px 0 5px';

const GRUENDE = {
  nicht_erreichbar: 'Der Wetterdienst antwortet gerade nicht.',
  zu_alt: 'Die letzte Meldung ist zu alt, um sie zu zeichnen.',
  kein_code: 'Der Wetterdienst hat keine Lage gemeldet.',
  kein_wetter: 'Für dieses Haus ist kein Wetterdienst eingerichtet.',
  unbekannt: 'Das Wetter ist gerade nicht bekannt.',
};

const STUFEN_TEXT = {
  aus: 'Nichts wird gezeichnet.',
  sparsam: 'Nur Wolken und Nebel hinter dem Haus - schont das Gerät, kein Niederschlag, keine Blitze.',
  voll: 'Dazu Regen, Schnee und bei Gewitter Blitze.',
};

let fenster = null; // { wurzel, zeile, alter, stufen: Map, stufeText, blitz, hinweis, vorschau: Map }

function fensterOffen() {
  return Boolean(fenster && fenster.wurzel.isConnected);
}

function alterText(sekunden) {
  if (!Number.isFinite(sekunden) || sekunden < 0) return '';
  if (sekunden < 90) return 'Stand: eben';
  if (sekunden < 5400) return `Stand: vor ${Math.round(sekunden / 60)} Min.`;
  return `Stand: vor ${Math.round(sekunden / 3600)} Std.`;
}

function fensterBauen() {
  const wurzel = el('div', FENSTER_STIL);
  wurzel.setAttribute('role', 'dialog');
  wurzel.setAttribute('aria-label', 'Wetterlage');
  wurzel.tabIndex = -1;
  const kopf = el('div', 'display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:6px');
  kopf.append(el('strong', 'font-size:15px', 'Wetterlage'));
  const zu = el('button', `${CHIP};padding:2px 10px;font-size:16px`, '×');
  zu.type = 'button';
  zu.setAttribute('aria-label', 'Schliessen');
  zu.addEventListener('click', fensterZu);
  kopf.append(zu);
  const zeile = el('div', 'font-size:14px;line-height:1.35');
  zeile.setAttribute('aria-live', 'polite');
  const alter = el('div', KLEIN);
  const quelle = el('div', `${KLEIN};margin-top:2px`, 'Quelle: Wetterdienst, Zell. Ein Modellwert für den Ort, nicht am Haus gemessen.');

  const stufenKopf = el('div', UEBERSCHRIFT, 'Anzeige');
  const stufenReihe = el('div', 'display:flex;gap:6px;flex-wrap:wrap');
  const stufen = new Map();
  for (const name of STUFEN) {
    const b = el('button', CHIP, name);
    b.type = 'button';
    b.setAttribute('data-hp-stufe', name);
    b.addEventListener('click', () => stufeSetzen(name));
    stufen.set(name, b);
    stufenReihe.append(b);
  }
  const stufeText = el('div', `${KLEIN};margin-top:4px`);

  const blitz = el('button', `${CHIP};margin-top:8px`);
  blitz.type = 'button';
  blitz.setAttribute('data-hp-blitze', '1');
  blitz.addEventListener('click', () => blitzSetzen(!blitzAn));
  const hinweis = el('div', `${KLEIN};margin-top:4px`);

  const vorKopf = el('div', UEBERSCHRIFT, 'Vorschau (nur auf diesem Gerät)');
  const vorReihe = el('div', 'display:flex;gap:5px;flex-wrap:wrap');
  const vor = new Map();
  for (const name of [...Object.keys(VORSCHAU), 'Live']) {
    const b = el('button', CHIP, name);
    b.type = 'button';
    b.setAttribute('data-hp-vorschau', name);
    b.addEventListener('click', () => vorschauSetzen(name === 'Live' ? null : name));
    vor.set(name, b);
    vorReihe.append(b);
  }
  wurzel.append(kopf, zeile, alter, quelle, stufenKopf, stufenReihe, stufeText, blitz, hinweis, vorKopf, vorReihe);
  // Ein Zug auf dem Fenster soll nicht das Haus drehen, das Rad nicht zoomen.
  for (const art of ['pointerdown', 'wheel', 'touchstart', 'mousedown']) {
    wurzel.addEventListener(art, (ereignis) => ereignis.stopPropagation(), { passive: true });
  }
  // Grenze (gemessen): Ein Zug, der auf dem Fenster beginnt und ausserhalb weitergeht,
  // dreht das Haus ab dem Verlassen des Fensters mit. Den Zeiger am Fenster festzuhalten
  // (setPointerCapture) machte es schlimmer: Dann drehte auch ein Zug innerhalb.
  wurzel.addEventListener('keydown', (ereignis) => {
    if (ereignis.key === 'Escape') {
      ereignis.stopPropagation();
      fensterZu();
    }
  });
  return { wurzel, zeile, alter, stufen, stufeText, blitz, hinweis, vor, nebenher: [quelle, stufeText, hinweis] };
}

/**
 * Die Oberkante des Docks von NeonPlan (px, Fenster), das Fenster darüber zu
 * setzen: die Leiste, in der unsere Gruppe steht - nicht nur die Gruppe, denn
 * «Anzeige» und «Zeitreise» liegen daneben und können darüber umbrechen. Ist
 * unsere Gruppe stattdessen in der Bühne gelandet (kein Dock gefunden), ist
 * der Elternknoten die Bühne selbst: dann zählt nur die Gruppe.
 */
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

/** Das offene Fenster über das Dock setzen und bei wenig Höhe die Nebensätze weglassen. */
function fensterLegen() {
  if (!fensterOffen() || !ebeneFenster || !ebeneFenster.wurzel) return;
  const r = ebeneFenster.wurzel.getBoundingClientRect();
  if (!(r.height > 0)) return;
  const raum = fensterRaum({ buehneOben: r.top, buehneUnten: r.bottom, dockOben: dockOberkante(r.height) });
  fenster.wurzel.style.bottom = `${raum.unten}px`;
  fenster.wurzel.style.maxHeight = `${raum.maxHoehe}px`;
  for (const k of fenster.nebenher) k.style.display = raum.kompakt ? 'none' : '';
}

function fensterAuf() {
  if (!ebeneFenster || !ebeneFenster.wurzel) return;
  if (!fenster) fenster = fensterBauen();
  if (!fenster.wurzel.isConnected) ebeneFenster.wurzel.append(fenster.wurzel);
  // Die Kamerawand liegt am selben Platz: Sie tritt zurück, statt unter dem Fenster durchzuschimmern.
  if (fenstergruppe) fenstergruppe.geoeffnet();
  if (knopf) knopf.aktiv(true);
  fensterAktualisieren();
  fensterLegen();
  // Frisch nachfragen, wenn die letzte Antwort nicht von eben ist.
  if (Date.now() - datenZeit > 60000) abfragen();
  try {
    fenster.wurzel.focus({ preventScroll: true });
  } catch {
    // Kein Fokus - dann eben nicht.
  }
}

function fensterZu() {
  if (fenster && fenster.wurzel.isConnected) fenster.wurzel.remove();
  if (knopf) knopf.aktiv(false);
  // Die Vorschau gilt, solange das Fenster offen ist: Ein vergessener Probelauf
  // liesse sonst stundenlang ein Wetter sehen, das niemand gemeldet hat.
  if (vorschau !== null) {
    vorschau = null;
    neuZeichnen();
  }
}

function fensterUmschalten() {
  if (fensterOffen()) fensterZu();
  else fensterAuf();
}

function fensterAktualisieren() {
  if (!fensterOffen()) return;
  const f = fenster;
  const auswertung = daten;
  if (vorschau !== null) {
    f.zeile.textContent = `Vorschau: ${vorschau}`;
    f.alter.textContent = 'Nur das Bild auf diesem Gerät - das Wetter und der Hub bleiben, wie sie sind.';
  } else if (auswertung && auswertung.lage && auswertung.satz) {
    f.zeile.textContent = `${auswertung.satz}.`;
    const roh = auswertung.roh || {};
    f.alter.textContent = alterText((zahl(roh.alter_s) ?? NaN) + (Date.now() - datenZeit) / 1000);
  } else {
    const grund = auswertung ? auswertung.grund : 'unbekannt';
    f.zeile.textContent = GRUENDE[grund] || GRUENDE.unbekannt;
    f.alter.textContent = 'Es wird nichts gezeichnet.';
  }
  for (const [name, b] of f.stufen) {
    b.style.cssText = name === stufe ? `${CHIP};${CHIP_AN}` : CHIP;
    b.setAttribute('aria-pressed', name === stufe ? 'true' : 'false');
  }
  f.stufeText.textContent = STUFEN_TEXT[stufe];
  f.blitz.textContent = blitzAn ? 'Blitze bei Gewitter: an' : 'Blitze bei Gewitter: aus';
  f.blitz.style.cssText = `${CHIP};margin-top:8px;${blitzAn ? CHIP_AN : ''}`;
  f.blitz.setAttribute('aria-pressed', blitzAn ? 'true' : 'false');
  const hinweise = [];
  if (wenigBewegung()) hinweise.push('«Bewegung reduzieren» ist an: keine fallenden Teilchen, keine Blitze.');
  if (wandgeraet()) hinweise.push('Am Wandgerät hört der Regen nach drei Minuten ohne Berührung auf.');
  f.hinweis.textContent = hinweise.join(' ');
  for (const [name, b] of f.vor) {
    const an = (name === 'Live' && vorschau === null) || name === vorschau;
    b.style.cssText = an ? `${CHIP};${CHIP_AN}` : CHIP;
    b.setAttribute('aria-pressed', an ? 'true' : 'false');
  }
}

function stufeSetzen(neu) {
  if (!STUFEN.includes(neu)) return;
  stufe = neu;
  stufeGespeichert = true;
  einstellungSpeichern();
  fensterAktualisieren();
  // Wer von «aus» wegschaltet, will die Lage jetzt sehen.
  if (neu !== 'aus' && (!daten || Date.now() - datenZeit > 60000)) abfragen();
  neuZeichnen();
}

function blitzSetzen(an) {
  blitzAn = an === true;
  einstellungSpeichern();
  fensterAktualisieren();
  neuZeichnen();
}

function vorschauSetzen(name) {
  vorschau = name;
  fensterAktualisieren();
  neuZeichnen();
}

function einstellungSpeichern() {
  speichern(SPEICHER_KEY, JSON.stringify({ stufe, blitz: blitzAn }));
}

// ═════════════════════════════════════════════════════════════════════════
// 8. Einrichten, Berührung, Aufräumen
// ═════════════════════════════════════════════════════════════════════════

function beruehrt() {
  const lagIm = zaehl.leerlauf;
  letzteBeruehrung = Date.now();
  // Der Regen kommt bei der ersten Berührung zurück - sofort, nicht erst beim nächsten Takt.
  if (lagIm) neuZeichnen();
}

function hoererAnlegen() {
  if (hoererAn || !wandgeraet()) return;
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

function einrichten() {
  if (eingerichtet) return;
  eingerichtet = true;
  const gespeichert = einstellungLesen(lesen(SPEICHER_KEY));
  blitzAn = gespeichert.blitz;
  stufeGespeichert = gespeichert.stufe !== null;
  stufe = gespeichert.stufe ?? standardStufe({ wandgeraet: wandgeraet(), geteilt: false });
  letzteBeruehrung = Date.now();
  hoererAnlegen();

  // Hinter dem Haus (unter dem 3D-Bild) und davor (direkt über ihm, unter Etagenkarten, Knöpfen und Pins).
  ebeneHinten = anmelden('wetter-hinten', {
    schicht: 'hinter',
    zeichnen: bild,
    aufraeumen: aufraeumenEbenen,
  });
  ebeneVorn = anmelden('wetter-vorn', { schicht: 'vor', zeichnen: bild });
  // Das Fenster liegt ganz oben, mit Eingaben - nur es selbst, nicht die Fläche.
  ebeneFenster = anmelden('wetter-fenster', {
    schicht: 'oben',
    // Die Bühnenhilfe ruft das bei jeder Änderung der Grösse: Das Fenster rückt mit.
    zeichnen: fensterLegen,
    aufraeumen: () => {
      fenster = null;
      if (knopf) knopf.aktiv(false);
    },
  });
  fenstergruppe = fensterGruppe('wetter', fensterZu);
  knopf = dockKnopf('wetterlage', {
    name: 'Wetterlage',
    titel: 'Wie es draussen aussieht: Anzeige und Vorschau',
    beiTipp: fensterUmschalten,
  });
  abfrageTakt = takt('wetter-lage', ABFRAGE_MS, () => (abfragenSinnvoll() ? abfragen() : undefined));
}

// ═════════════════════════════════════════════════════════════════════════
// 9. Was die Brücke ruft
// ═════════════════════════════════════════════════════════════════════════

/** Von bruecke.js gerufen, mit dem Werkzeug (Anfrage, Meldezeile, Panel, Wandgerät). */
export function start(mitWerkzeug) {
  if (werkzeug) return;
  werkzeug = mitWerkzeug;
  einrichten();
}

/** Der Zugang pausiert: Fenster zu, Vorschau weg, Lage vergessen. Die Bühnenhilfe räumt die Ebenen selbst ab. */
export function ruhen() {
  pausiert = true;
  fensterZu();
  vorschau = null;
  daten = null;
  datenZeit = 0;
  hoererAbbauen();
}

/** Der Zugang ist wieder da. */
export function weiter() {
  if (!werkzeug) return;
  hoererAnlegen();
  // Die Berührungsuhr stellt nur eine Rückkehr aus der Pause zurück, nicht jeder Stand:
  // Ohne WebSocket kommt der Stand alle paar Sekunden per HTTP, und das wäre sonst
  // «Berührung» genug, damit der Leerlauf des Wandgeräts (Regen aus nach 3 Minuten) nie greift.
  if (pausiert) letzteBeruehrung = Date.now();
  // `pausiert` löscht erst die Abfrage selbst: Ein Stand, der bei verborgenem Haus oder
  // abgeschalteter Anzeige eintrifft, soll die Lage nicht als «geholt» abhaken.
  if (sichtbar() && abfragenSinnvoll() && weiterFaellig(pausiert, letzteAbfrage, Date.now())) abfragen();
}

/** Der Zugang ist endgültig weg. */
export function ende() {
  ruhen();
  if (abfrageTakt) abfrageTakt.abmelden();
  abfrageTakt = null;
  if (fenstergruppe) fenstergruppe.abmelden();
  fenstergruppe = null;
}

/** Zähler und Zustand für Messungen und Tests (nichts davon geht an den Hub). */
export function diagnose() {
  return {
    stufe,
    stufeGespeichert,
    blitzAn,
    vorschau,
    geteilt,
    letzteBeruehrung,
    fensterOffen: fensterOffen(),
    hatDaten: Boolean(daten && daten.lage),
    grund: daten ? daten.grund : null,
    teilchen: T.n,
    welt: welt && !welt.leer ? { boden: welt.boden, oben: welt.oben, zellen: welt.gitter && !welt.gitter.leer ? welt.gitter.nx * welt.gitter.nz : 0 } : null,
    volumen: { ...VOL },
    zaehler: { ...zaehl },
    waechter: { ...waechter },
  };
}
