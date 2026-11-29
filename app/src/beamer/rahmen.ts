/**
 * Die Rahmen vor der Szene: Schlossfenster, Holzfenster, Kamin, Bullauge
 * (Punkt 749).
 *
 * Ein Rahmen wird **einmal** in eine eigene Fläche gemalt und danach nur
 * noch aufgelegt. Er hat ein Loch, durch das man die Szene sieht - das
 * ist der ganze Trick der Tiefe: Die Flocken fallen *hinter* dem
 * Fensterkreuz.
 *
 * Zum Rand hin wird jeder Rahmen schwarz. Schwarz ist beim Beamer «kein
 * Licht»: Das Fenster steht dann frei an der Wand, statt in einem
 * leuchtenden Rechteck zu sitzen.
 */
import type { RahmenArt } from '../lib/beamer';
import { Zufall, flaeche, rundesRechteck, zufall } from './hilfen';

type G = CanvasRenderingContext2D;

/** Wo das Loch eines Rahmens liegt (Anteile des Bildes) - Szenen richten
 *  ihren Inhalt danach aus (die Flammen gehören in die Feuerstelle). */
export const OEFFNUNG: Record<RahmenArt, { x0: number; x1: number; y0: number; y1: number }> = {
  kein: { x0: 0, x1: 1, y0: 0, y1: 1 },
  gotik: { x0: 0.24, x1: 0.76, y0: 0.07, y1: 0.86 },
  holz: { x0: 0.2, x1: 0.8, y0: 0.12, y1: 0.82 },
  kamin: { x0: 0.27, x1: 0.73, y0: 0.3, y1: 0.86 },
  bullauge: { x0: 0.2, x1: 0.8, y0: 0.08, y1: 0.92 },
};

function mauerwerk(g: G, w: number, h: number, r: Zufall, hell: number, gross: boolean): void {
  const hoehe = (gross ? 74 : 46) * (h / 720);
  g.fillStyle = `rgb(${hell * 0.55},${hell * 0.55},${hell * 0.6})`;
  g.fillRect(0, 0, w, h);
  for (let reihe = 0, y = 0; y < h; reihe += 1, y += hoehe) {
    let x = reihe % 2 ? -hoehe * 0.8 : 0;
    while (x < w) {
      const breit = hoehe * (1.2 + r() * (gross ? 1.6 : 1.1));
      const ton = hell * (0.75 + r() * 0.4);
      g.fillStyle = `rgb(${ton},${ton * 0.98},${ton * 1.04})`;
      const fuge = 3 * (h / 720);
      const radius = gross ? hoehe * 0.22 : 2;
      g.beginPath();
      rundesRechteck(g, x + fuge, y + fuge, breit - fuge * 2, hoehe - fuge * 2, radius);
      g.fill();
      // Ein Lichtrand oben, ein Schatten unten: Stein hat Kanten.
      g.fillStyle = 'rgba(255,255,255,0.05)';
      g.fillRect(x + fuge, y + fuge, breit - fuge * 2, fuge);
      g.fillStyle = 'rgba(0,0,0,0.22)';
      g.fillRect(x + fuge, y + hoehe - fuge * 2, breit - fuge * 2, fuge);
      x += breit;
    }
  }
  // Körnung.
  for (let i = 0; i < (w * h) / 900; i += 1) {
    g.fillStyle = `rgba(${r() < 0.5 ? 0 : 255},${r() < 0.5 ? 0 : 255},255,${0.03 + r() * 0.05})`;
    g.fillRect(r() * w, r() * h, 2, 2);
  }
}

/** Ein Spitzbogen von (x0…x1) mit Kämpfer bei `kaempfer` und Scheitel `oben`. */
function spitzbogen(g: G, x0: number, x1: number, unten: number, kaempfer: number, oben: number): void {
  const mitte = (x0 + x1) / 2;
  g.moveTo(x0, unten);
  g.lineTo(x0, kaempfer);
  g.bezierCurveTo(x0, kaempfer - (kaempfer - oben) * 0.62, mitte - (x1 - x0) * 0.2, oben + (kaempfer - oben) * 0.12, mitte, oben);
  g.bezierCurveTo(mitte + (x1 - x0) * 0.2, oben + (kaempfer - oben) * 0.12, x1, kaempfer - (kaempfer - oben) * 0.62, x1, kaempfer);
  g.lineTo(x1, unten);
  g.closePath();
}

function randDunkel(g: G, w: number, h: number, cx: number, cy: number, innen: number, aussen: number): void {
  const verlauf = g.createRadialGradient(cx, cy, innen, cx, cy, aussen);
  verlauf.addColorStop(0, 'rgba(0,0,0,0)');
  verlauf.addColorStop(0.6, 'rgba(0,0,0,0.75)');
  verlauf.addColorStop(1, 'rgba(0,0,0,1)');
  g.fillStyle = verlauf;
  g.fillRect(0, 0, w, h);
}

function gotik(g: G, w: number, h: number): void {
  const r = zufall(11);
  const o = OEFFNUNG.gotik;
  const x0 = o.x0 * w;
  const x1 = o.x1 * w;
  const unten = o.y1 * h;
  const oben = o.y0 * h;
  const kaempfer = 0.44 * h;
  mauerwerk(g, w, h, r, 74, false);
  randDunkel(g, w, h, w / 2, h * 0.48, Math.min(w, h) * 0.5, Math.max(w, h) * 0.74);
  // Die Nische: ein grosser Spitzbogen, etwas dunkler, mit Schattenkante.
  g.save();
  g.beginPath();
  spitzbogen(g, x0, x1, unten, kaempfer, oben);
  g.fillStyle = 'rgba(18,20,28,0.55)';
  g.fill();
  g.lineWidth = 10 * (h / 720);
  g.strokeStyle = 'rgba(0,0,0,0.55)';
  g.stroke();
  g.restore();

  // Zwei Lanzetten und ein Rund darüber - das Masswerk.
  const steg = 0.022 * w;
  const rand = 0.02 * w;
  const mitte = (x0 + x1) / 2;
  const loecher = (pfad: () => void) => {
    g.beginPath();
    pfad();
  };
  const lanzetten = () => {
    spitzbogen(g, x0 + rand, mitte - steg / 2, unten - rand * 0.6, kaempfer + 0.05 * h, oben + 0.2 * h);
    spitzbogen(g, mitte + steg / 2, x1 - rand, unten - rand * 0.6, kaempfer + 0.05 * h, oben + 0.2 * h);
  };
  const rund = () => {
    g.moveTo(mitte + 0.052 * h, oben + 0.155 * h);
    g.arc(mitte, oben + 0.155 * h, 0.052 * h, 0, 6.283);
  };
  g.globalCompositeOperation = 'destination-out';
  // Mit voller Deckkraft stanzen: «destination-out» nimmt so viel weg, wie
  // die Füllfarbe deckt - mit einer halb durchsichtigen bliebe ein Schleier.
  g.fillStyle = '#000';
  loecher(lanzetten);
  g.fill();
  loecher(rund);
  g.fill();
  g.globalCompositeOperation = 'source-over';

  // Bleiruten: ein feines Rautengitter in den Öffnungen.
  g.save();
  loecher(() => {
    lanzetten();
    rund();
  });
  g.clip();
  g.strokeStyle = 'rgba(8,10,14,0.5)';
  g.lineWidth = Math.max(1, 1.6 * (h / 720));
  const schritt = 0.055 * h;
  g.beginPath();
  for (let d = -h; d < w + h; d += schritt) {
    g.moveTo(d, 0);
    g.lineTo(d + h * 0.6, h);
    g.moveTo(d, 0);
    g.lineTo(d - h * 0.6, h);
  }
  g.stroke();
  // Raureif in den unteren Ecken der Scheiben.
  for (const cx of [x0 + rand, mitte - steg / 2, mitte + steg / 2, x1 - rand]) {
    const reif = g.createRadialGradient(cx, unten, 0, cx, unten, 0.16 * h);
    reif.addColorStop(0, 'rgba(235,245,255,0.28)');
    reif.addColorStop(1, 'rgba(235,245,255,0)');
    g.fillStyle = reif;
    g.fillRect(x0, unten - 0.2 * h, x1 - x0, 0.2 * h);
  }
  g.restore();

  // Die Kanten des Masswerks: aussen dunkel, innen ein Hauch Mondlicht.
  g.lineWidth = 7 * (h / 720);
  g.strokeStyle = 'rgba(0,0,0,0.7)';
  loecher(lanzetten);
  g.stroke();
  loecher(rund);
  g.stroke();
  g.lineWidth = 2 * (h / 720);
  g.strokeStyle = 'rgba(170,190,225,0.35)';
  loecher(lanzetten);
  g.stroke();
  loecher(rund);
  g.stroke();

  // Die Fensterbank, mit Schnee darauf.
  const bank = g.createLinearGradient(0, unten, 0, unten + 0.06 * h);
  bank.addColorStop(0, '#6f7480');
  bank.addColorStop(1, '#2b2d34');
  g.fillStyle = bank;
  g.fillRect(x0 - 0.03 * w, unten - 0.012 * h, x1 - x0 + 0.06 * w, 0.055 * h);
  g.fillStyle = 'rgba(240,246,255,0.92)';
  g.beginPath();
  g.moveTo(x0 - 0.03 * w, unten - 0.008 * h);
  for (let x = x0 - 0.03 * w; x <= x1 + 0.03 * w; x += 0.02 * w) {
    g.quadraticCurveTo(x + 0.01 * w, unten - (0.02 + r() * 0.022) * h, x + 0.02 * w, unten - 0.01 * h);
  }
  g.lineTo(x1 + 0.03 * w, unten + 0.004 * h);
  g.lineTo(x0 - 0.03 * w, unten + 0.004 * h);
  g.closePath();
  g.fill();

}

function holz(g: G, w: number, h: number): void {
  const r = zufall(23);
  const o = OEFFNUNG.holz;
  // Blockwand: liegende Balken mit Maserung.
  const balken = 0.085 * h;
  for (let y = 0; y < h; y += balken) {
    const ton = 62 + r() * 26;
    const verlauf = g.createLinearGradient(0, y, 0, y + balken);
    verlauf.addColorStop(0, `rgb(${ton + 26},${ton * 0.62 + 12},${ton * 0.34})`);
    verlauf.addColorStop(0.5, `rgb(${ton},${ton * 0.6},${ton * 0.32})`);
    verlauf.addColorStop(1, `rgb(${ton * 0.45},${ton * 0.26},${ton * 0.14})`);
    g.fillStyle = verlauf;
    g.fillRect(0, y, w, balken);
    g.strokeStyle = 'rgba(30,16,6,0.35)';
    g.lineWidth = 1;
    g.beginPath();
    for (let i = 0; i < 5; i += 1) {
      const yy = y + balken * (0.15 + r() * 0.7);
      g.moveTo(0, yy);
      for (let x = 0; x <= w; x += w / 12) g.lineTo(x, yy + (r() - 0.5) * balken * 0.12);
    }
    g.stroke();
  }
  randDunkel(g, w, h, w / 2, h * 0.47, Math.min(w, h) * 0.55, Math.max(w, h) * 0.78);
  const x0 = o.x0 * w;
  const x1 = o.x1 * w;
  const y0 = o.y0 * h;
  const y1 = o.y1 * h;
  const leiste = 0.03 * h;
  // Der Fensterrahmen: dunkleres Holz, davor das Loch mit Kreuz.
  g.fillStyle = '#3a2413';
  g.fillRect(x0 - leiste, y0 - leiste, x1 - x0 + leiste * 2, y1 - y0 + leiste * 2);
  g.globalCompositeOperation = 'destination-out';
  // Mit voller Deckkraft stanzen: «destination-out» nimmt so viel weg, wie
  // die Füllfarbe deckt - mit einer halb durchsichtigen bliebe ein Schleier.
  g.fillStyle = '#000';
  const sprosse = 0.018 * h;
  const mx = (x0 + x1) / 2;
  const my = y0 + (y1 - y0) * 0.45;
  const scheiben: [number, number, number, number][] = [
    [x0, y0, mx - sprosse - x0, my - sprosse - y0],
    [mx + sprosse, y0, x1 - mx - sprosse, my - sprosse - y0],
    [x0, my + sprosse, mx - sprosse - x0, y1 - my - sprosse],
    [mx + sprosse, my + sprosse, x1 - mx - sprosse, y1 - my - sprosse],
  ];
  for (const [x, y, breit, hoch] of scheiben) g.fillRect(x, y, breit, hoch);
  g.globalCompositeOperation = 'source-over';
  // Raureif in den Scheibenecken, Schattenkante am Rahmen.
  for (const [x, y, breit, hoch] of scheiben) {
    for (const [cx, cy] of [[x, y + hoch], [x + breit, y + hoch]] as [number, number][]) {
      const reif = g.createRadialGradient(cx, cy, 0, cx, cy, 0.11 * h);
      reif.addColorStop(0, 'rgba(240,248,255,0.55)');
      reif.addColorStop(1, 'rgba(240,248,255,0)');
      g.save();
      g.beginPath();
      g.rect(x, y, breit, hoch);
      g.clip();
      g.fillStyle = reif;
      g.fillRect(x, y, breit, hoch);
      g.restore();
    }
    g.strokeStyle = 'rgba(0,0,0,0.6)';
    g.lineWidth = 4 * (h / 720);
    g.strokeRect(x, y, breit, hoch);
    g.strokeStyle = 'rgba(255,190,120,0.18)';
    g.lineWidth = 1.5 * (h / 720);
    g.strokeRect(x - 2, y - 2, breit + 4, hoch + 4);
  }
  // Das Fensterbrett.
  const brett = g.createLinearGradient(0, y1 + leiste, 0, y1 + leiste + 0.04 * h);
  brett.addColorStop(0, '#8a5a30');
  brett.addColorStop(1, '#3a2110');
  g.fillStyle = brett;
  g.fillRect(x0 - 0.05 * w, y1 + leiste, x1 - x0 + 0.1 * w, 0.04 * h);
}

function kamin(g: G, w: number, h: number): void {
  const r = zufall(37);
  const o = OEFFNUNG.kamin;
  mauerwerk(g, w, h, r, 84, true);
  // Ein warmer Stich im Stein - er steht am Feuer.
  g.fillStyle = 'rgba(120,60,20,0.18)';
  g.fillRect(0, 0, w, h);
  randDunkel(g, w, h, w / 2, h * 0.56, Math.min(w, h) * 0.52, Math.max(w, h) * 0.76);
  const x0 = o.x0 * w;
  const x1 = o.x1 * w;
  const y0 = o.y0 * h;
  const y1 = o.y1 * h;
  const bogen = 0.07 * h;
  const feuerstelle = () => {
    g.beginPath();
    g.moveTo(x0, y1);
    g.lineTo(x0, y0 + bogen);
    g.quadraticCurveTo((x0 + x1) / 2, y0 - bogen * 0.6, x1, y0 + bogen);
    g.lineTo(x1, y1);
    g.closePath();
  };
  // Russ rund um die Öffnung.
  g.save();
  feuerstelle();
  g.shadowColor = 'rgba(0,0,0,0.95)';
  g.shadowBlur = 50 * (h / 720);
  g.fillStyle = '#000';
  g.fill();
  g.restore();
  g.globalCompositeOperation = 'destination-out';
  // Mit voller Deckkraft stanzen: «destination-out» nimmt so viel weg, wie
  // die Füllfarbe deckt - mit einer halb durchsichtigen bliebe ein Schleier.
  g.fillStyle = '#000';
  feuerstelle();
  g.fill();
  g.globalCompositeOperation = 'source-over';
  g.lineWidth = 9 * (h / 720);
  g.strokeStyle = 'rgba(0,0,0,0.75)';
  feuerstelle();
  g.stroke();

  // Der Sims: ein Balken aus dunklem Holz.
  const simsY = y0 - 0.115 * h;
  const sims = g.createLinearGradient(0, simsY, 0, simsY + 0.07 * h);
  sims.addColorStop(0, '#7a4a25');
  sims.addColorStop(0.5, '#4d2b13');
  sims.addColorStop(1, '#2a1608');
  g.fillStyle = sims;
  g.beginPath();
  rundesRechteck(g, x0 - 0.07 * w, simsY, x1 - x0 + 0.14 * w, 0.07 * h, 6);
  g.fill();
  g.fillStyle = 'rgba(0,0,0,0.45)';
  g.fillRect(x0 - 0.06 * w, simsY + 0.07 * h, x1 - x0 + 0.12 * w, 0.014 * h);
  // Die Herdplatte.
  const platte = g.createLinearGradient(0, y1, 0, y1 + 0.08 * h);
  platte.addColorStop(0, '#5c5550');
  platte.addColorStop(1, '#1e1a18');
  g.fillStyle = platte;
  g.fillRect(x0 - 0.06 * w, y1, x1 - x0 + 0.12 * w, 0.08 * h);
}

function bullauge(g: G, w: number, h: number): void {
  const r = zufall(51);
  const cx = w / 2;
  const cy = h / 2;
  const radius = Math.min(w, h) * 0.42;
  // Die Bordwand: genietetes, dunkles Blech.
  const wand = g.createLinearGradient(0, 0, w, h);
  wand.addColorStop(0, '#1d2630');
  wand.addColorStop(1, '#0b1016');
  g.fillStyle = wand;
  g.fillRect(0, 0, w, h);
  for (let i = 0; i < 260; i += 1) {
    g.fillStyle = `rgba(255,255,255,${r() * 0.035})`;
    g.fillRect(r() * w, r() * h, 3, 3);
  }
  randDunkel(g, w, h, cx, cy, radius * 1.25, Math.max(w, h) * 0.7);
  g.globalCompositeOperation = 'destination-out';
  // Mit voller Deckkraft stanzen: «destination-out» nimmt so viel weg, wie
  // die Füllfarbe deckt - mit einer halb durchsichtigen bliebe ein Schleier.
  g.fillStyle = '#000';
  g.beginPath();
  g.arc(cx, cy, radius, 0, 6.283);
  g.fill();
  g.globalCompositeOperation = 'source-over';
  // Der Messingring.
  const ring = g.createRadialGradient(cx, cy, radius, cx, cy, radius * 1.16);
  ring.addColorStop(0, '#2a1d08');
  ring.addColorStop(0.25, '#c79a3f');
  ring.addColorStop(0.55, '#f3d98a');
  ring.addColorStop(0.8, '#8a6420');
  ring.addColorStop(1, '#2a1d08');
  g.strokeStyle = ring;
  g.lineWidth = radius * 0.16;
  g.beginPath();
  g.arc(cx, cy, radius * 1.08, 0, 6.283);
  g.stroke();
  // Die Nieten.
  for (let i = 0; i < 12; i += 1) {
    const winkel = (i / 12) * 6.283 + 0.26;
    const nx = cx + Math.cos(winkel) * radius * 1.08;
    const ny = cy + Math.sin(winkel) * radius * 1.08;
    const niete = g.createRadialGradient(nx - 2, ny - 2, 0, nx, ny, radius * 0.03);
    niete.addColorStop(0, '#fff3c0');
    niete.addColorStop(1, '#6b4a12');
    g.fillStyle = niete;
    g.beginPath();
    g.arc(nx, ny, radius * 0.026, 0, 6.283);
    g.fill();
  }
  // Ein Lichtreflex auf dem Glas.
  g.strokeStyle = 'rgba(255,255,255,0.12)';
  g.lineWidth = radius * 0.035;
  g.lineCap = 'round';
  g.beginPath();
  g.arc(cx, cy, radius * 0.86, Math.PI * 1.08, Math.PI * 1.42);
  g.stroke();
}

/** Den Rahmen einmal malen - null für «kein Rahmen». */
export function rahmenMalen(art: RahmenArt, w: number, h: number): HTMLCanvasElement | null {
  if (art === 'kein') return null;
  const [canvas, g] = flaeche(w, h);
  if (art === 'gotik') gotik(g, w, h);
  else if (art === 'holz') holz(g, w, h);
  else if (art === 'kamin') kamin(g, w, h);
  else bullauge(g, w, h);
  return canvas;
}
