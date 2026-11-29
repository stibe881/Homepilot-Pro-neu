/**
 * Kleine Rechenhilfen der Zeichenmaschine (Punkt 749) - alle rein.
 *
 * Der Zufall hier ist **gesät**: Dieselbe Szene sieht bei jedem Start
 * gleich aus (dieselben Tannen, dieselben Steine). Ein Kamin, dessen
 * Mauerwerk bei jedem Szenenwechsel neu gewürfelt wird, wirkt wie ein
 * Bildschirmschoner und nicht wie ein Kamin.
 */

export type Zufall = () => number;

/** Ein kleiner, schneller Zufallsgenerator mit festem Anfang (mulberry32). */
export function zufall(saat: number): Zufall {
  let a = saat >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const grenze = (wert: number, tief = 0, hoch = 1) => Math.max(tief, Math.min(hoch, wert));
export const misch = (a: number, b: number, t: number) => a + (b - a) * t;
export const weich = (t: number) => t * t * (3 - 2 * t);

function streu(n: number): number {
  const s = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return s - Math.floor(s);
}

/** Weiches Rauschen in einer Richtung, 0…1 - für alles, was «lebt»:
 *  Flackern, Böen, das Wogen der Polarlichter. */
export function rauschen(x: number): number {
  const i = Math.floor(x);
  const f = x - i;
  return misch(streu(i), streu(i + 1), weich(f));
}

/** Dasselbe in zwei Richtungen. */
export function rauschen2(x: number, y: number): number {
  const ix = Math.floor(x);
  const iy = Math.floor(y);
  const fx = weich(x - ix);
  const fy = weich(y - iy);
  const a = streu(ix + iy * 57);
  const b = streu(ix + 1 + iy * 57);
  const c = streu(ix + (iy + 1) * 57);
  const d = streu(ix + 1 + (iy + 1) * 57);
  return misch(misch(a, b, fx), misch(c, d, fx), fy);
}

/** Mehrere Lagen Rauschen übereinander - Wolken, Gelände. */
export function wolkig(x: number, y: number, lagen = 4): number {
  let summe = 0;
  let staerke = 0.5;
  let frequenz = 1;
  let gesamt = 0;
  for (let i = 0; i < lagen; i += 1) {
    summe += rauschen2(x * frequenz, y * frequenz) * staerke;
    gesamt += staerke;
    staerke *= 0.5;
    frequenz *= 2;
  }
  return summe / gesamt;
}

export function hsl(h: number, s: number, l: number, a = 1): string {
  return `hsla(${((h % 360) + 360) % 360},${s}%,${l}%,${a})`;
}

/** Eine eigene Zeichenfläche - für alles, was nur einmal gemalt wird. */
export function flaeche(w: number, h: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const canvas = document.createElement('canvas');
  canvas.width = Math.max(1, Math.round(w));
  canvas.height = Math.max(1, Math.round(h));
  const g = canvas.getContext('2d');
  if (!g) throw new Error('Dieser Browser zeichnet nicht (kein Canvas).');
  return [canvas, g];
}

/** Ein weicher Lichtpunkt als Stempel: einmal gemalt, tausendmal gesetzt.
 *  Ein Verlauf pro Funke und Bild wäre der teuerste Weg, einen Punkt zu malen. */
export function lichtpunkt(groesse: number, farbe: [number, number, number]): HTMLCanvasElement {
  const [canvas, g] = flaeche(groesse, groesse);
  const r = groesse / 2;
  const verlauf = g.createRadialGradient(r, r, 0, r, r, r);
  const [rot, gruen, blau] = farbe;
  verlauf.addColorStop(0, `rgba(${rot},${gruen},${blau},1)`);
  verlauf.addColorStop(0.35, `rgba(${rot},${gruen},${blau},0.45)`);
  verlauf.addColorStop(1, `rgba(${rot},${gruen},${blau},0)`);
  g.fillStyle = verlauf;
  g.fillRect(0, 0, groesse, groesse);
  return canvas;
}

/** Ein Rechteck mit runden Ecken als Pfad.
 *
 *  `roundRect` kennt erst Chrome 99 - der Browser eines Beamers ist gern
 *  älter, und dort bräche die ganze Szene an einem fehlenden Befehl ab. */
export function rundesRechteck(
  g: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number
): void {
  const radius = Math.max(0, Math.min(r, w / 2, h / 2));
  g.moveTo(x + radius, y);
  g.arcTo(x + w, y, x + w, y + h, radius);
  g.arcTo(x + w, y + h, x, y + h, radius);
  g.arcTo(x, y + h, x, y, radius);
  g.arcTo(x, y, x + w, y, radius);
  g.closePath();
}

/** Was eine Szene pro Bild in die Hand bekommt. */
export interface Bild {
  g: CanvasRenderingContext2D;
  w: number;
  h: number;
  /** Sekunden seit dem Start der Szene. */
  t: number;
  /** Sekunden seit dem letzten Bild (gedeckelt - ein Tab im Hintergrund
   *  soll beim Zurückkommen nicht eine Minute auf einmal nachholen). */
  dt: number;
  /** Ein Regler der Szene, 0…1. */
  p: (name: string, standard?: number) => number;
  /** Die Masseinheit: 1 bei 720 Zeilen. Alles Gezeichnete skaliert damit,
   *  damit eine Schneeflocke auf 1080 Zeilen nicht kleiner wirkt. */
  u: number;
}
