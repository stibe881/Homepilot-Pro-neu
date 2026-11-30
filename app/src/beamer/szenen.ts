/**
 * Die Szenen des Beamer-Ambientes (Punkt 749): was auf der Wand zu sehen ist.
 *
 * Jede Szene ist ein «Maler» mit bis zu vier Griffen, und die Reihenfolge
 * ist die der Ebenen auf der Wand:
 *
 *   statisch  →  einmal gemalt (Himmel, Berge, Mauerwerk der Feuerstelle)
 *   bewegt    →  jedes Bild darüber (Mond, Flammen, Fische, Polarlicht)
 *   felder    →  die Partikel (Schnee, Regen, Funken, Blasen)
 *   davor     →  jedes Bild über den Partikeln (Blitz, Dunst)
 *   — Rahmen —   (rahmen.ts, von der Maschine aufgelegt)
 *   schein    →  über dem Rahmen (der Feuerschein auf dem Kaminstein)
 *
 * Alles ist gezeichnet, nichts geladen: kein Bild, kein Video, keine
 * Schrift. Die Anzeige läuft damit ohne Internet und ohne einen Ordner
 * voller Dateien, die jemand pflegen müsste - und eine Szene belegt im
 * Repository ein paar hundert Zeilen statt ein paar hundert Megabyte.
 *
 * Was das Statische vom Bewegten trennt, ist die Rechnung: Tausend
 * Tannennadeln einmal zu malen ist gratis, sie sechzigmal in der Sekunde
 * zu malen kostet das ganze Bild.
 */
import { EigeneSzene, fuellen } from '../lib/beamer';
import {
  Bild,
  Zufall,
  flaeche,
  grenze,
  hsl,
  lichtpunkt,
  misch,
  rauschen,
  rundesRechteck,
  wolkig,
  zufall,
} from './hilfen';
import type { FeldWahl } from './partikel';

type G = CanvasRenderingContext2D;

export interface Maler {
  statisch?: (b: Bild) => void;
  bewegt?: (b: Bild) => void;
  felder?: (b: Bild) => FeldWahl[];
  davor?: (b: Bild) => void;
  schein?: (b: Bild) => void;
  /** Aufräumen, wenn die Szene geht (Video anhalten). */
  ende?: () => void;
}

export interface Umwelt {
  /** Etwas ist geschehen, das man hören soll (Donner). */
  melden: (art: 'donner', staerke: number) => void;
  /** Das Spektrum des Mikrofons, 0…1 je Band - oder null ohne Mikrofon. */
  spektrum: () => Float32Array | null;
  /** Aus «medien:datei» wird eine Adresse beim Hub. */
  medium: (wert: string) => string;
  /** Ein Video spielt als eigene Ebene unter der Leinwand (`film.ts`). */
  film?: boolean;
}

// ── Gemeinsames ────────────────────────────────────────────────────────

interface Stern {
  x: number;
  y: number;
  r: number;
  phase: number;
}

function sterneWuerfeln(r: Zufall, anzahl: number, bisY: number): Stern[] {
  const raus: Stern[] = [];
  for (let i = 0; i < anzahl; i += 1) {
    raus.push({ x: r(), y: r() * bisY, r: 0.4 + r() * r() * 1.6, phase: r() * 6.283 });
  }
  return raus;
}

function sterneMalen(b: Bild, sterne: Stern[], staerke: number, funkeln: boolean): void {
  const { g, w, h, u, t } = b;
  const anzahl = Math.round(sterne.length * grenze(staerke * 1.2));
  for (let i = 0; i < anzahl; i += 1) {
    const stern = sterne[i];
    const hell = funkeln ? 0.45 + 0.55 * Math.sin(stern.phase + t * (0.6 + (i % 7) * 0.25)) : 0.8;
    g.fillStyle = `rgba(235,240,255,${grenze(hell) * grenze(0.3 + staerke)})`;
    const r = stern.r * u;
    g.fillRect(stern.x * w - r, stern.y * h - r, r * 2, r * 2);
  }
}

/** Ein Bergkamm als gefüllte Silhouette. `rauh` bestimmt die Zacken. */
function kamm(
  g: G,
  w: number,
  h: number,
  r: Zufall,
  hoehe: number,
  schwung: number,
  rauh: number,
  farbe: string | CanvasGradient
): number[] {
  const saat = r() * 100;
  const punkte: number[] = [];
  g.fillStyle = farbe;
  g.beginPath();
  g.moveTo(0, h);
  for (let x = 0; x <= w; x += Math.max(4, w / 200)) {
    const y = hoehe - wolkig(saat + (x / w) * rauh, saat * 0.3, 5) * schwung;
    punkte.push(y);
    g.lineTo(x, y);
  }
  g.lineTo(w, h);
  g.closePath();
  g.fill();
  return punkte;
}

function tanne(g: G, x: number, fuss: number, hoch: number, farbe: string): void {
  g.fillStyle = farbe;
  const breit = hoch * 0.36;
  g.beginPath();
  for (let stufe = 0; stufe < 5; stufe += 1) {
    const oben = fuss - hoch + (stufe * hoch) / 6.2;
    const unten = oben + hoch / 2.9;
    const halb = (breit * (stufe + 1.3)) / 6;
    g.moveTo(x, oben);
    g.lineTo(x + halb, unten);
    g.lineTo(x - halb, unten);
    g.closePath();
  }
  g.rect(x - breit * 0.05, fuss - hoch * 0.12, breit * 0.1, hoch * 0.12);
  g.fill();
}

function weicherFleck(g: G, x: number, y: number, rx: number, ry: number, farbe: string, alpha: number): void {
  g.save();
  g.translate(x, y);
  g.scale(1, ry / rx);
  const verlauf = g.createRadialGradient(0, 0, 0, 0, 0, rx);
  verlauf.addColorStop(0, farbe.replace('A', String(alpha)));
  verlauf.addColorStop(1, farbe.replace('A', '0'));
  g.fillStyle = verlauf;
  g.fillRect(-rx, -rx, rx * 2, rx * 2);
  g.restore();
}

// ── 1. Gotisches Schlossfenster ────────────────────────────────────────

function schlossfenster(): Maler {
  const r = zufall(101);
  const sterne = sterneWuerfeln(r, 90, 0.5);
  return {
    statisch({ g, w, h }) {
      const himmel = g.createLinearGradient(0, 0, 0, h * 0.75);
      himmel.addColorStop(0, '#070b18');
      himmel.addColorStop(0.6, '#152238');
      himmel.addColorStop(1, '#2a3a58');
      g.fillStyle = himmel;
      g.fillRect(0, 0, w, h);
      kamm(g, w, h, r, h * 0.6, h * 0.2, 2.2, '#17233a');
      kamm(g, w, h, r, h * 0.66, h * 0.12, 3.4, '#101a2c');
      // Der verschneite Hang.
      const schnee = g.createLinearGradient(0, h * 0.66, 0, h);
      schnee.addColorStop(0, '#4d6088');
      schnee.addColorStop(1, '#8496b8');
      kamm(g, w, h, r, h * 0.74, h * 0.07, 1.6, schnee);
      // Tannen: hinten klein und blau, vorn gross und fast schwarz.
      for (let reihe = 0; reihe < 3; reihe += 1) {
        const fuss = h * (0.72 + reihe * 0.075);
        const anzahl = 22 - reihe * 7;
        const ton = ['#111d30', '#0a1422', '#050a12'][reihe];
        for (let i = 0; i < anzahl; i += 1) {
          const x = (i / anzahl + (r() - 0.5) * 0.04) * w;
          tanne(g, x, fuss + r() * h * 0.04, h * (0.1 + reihe * 0.07) * (0.7 + r() * 0.6), ton);
        }
      }
    },
    bewegt(b) {
      const { g, w, h, t, p, u } = b;
      const mond = p('mond', 0.6);
      sterneMalen(b, sterne, 0.5 * (1 - p('schnee', 0.7) * 0.6), true);
      // Der Mond mit Hof - je dichter das Treiben, desto mehr Hof.
      // Im rechten Flügel, wo man ihn durch den Rahmen auch sieht.
      const mx = w * 0.625;
      const my = h * 0.4;
      weicherFleck(g, mx, my, h * (0.22 + mond * 0.2), h * (0.22 + mond * 0.2), 'rgba(190,210,255,A)', 0.1 + mond * 0.22);
      g.fillStyle = `rgba(238,243,255,${0.35 + mond * 0.65})`;
      g.beginPath();
      g.arc(mx, my, h * 0.055, 0, 6.283);
      g.fill();
      g.fillStyle = 'rgba(150,165,200,0.25)';
      for (const [dx, dy, rr] of [[-0.3, -0.2, 0.25], [0.25, 0.3, 0.2], [0.1, -0.4, 0.14]]) {
        g.beginPath();
        g.arc(mx + dx * h * 0.055, my + dy * h * 0.055, rr * h * 0.055, 0, 6.283);
        g.fill();
      }
      // Wolkenfetzen, die der Wind vor dem Mond vorbeitreibt.
      const wind = p('wind', 0.5);
      for (let i = 0; i < 5; i += 1) {
        const lauf = (t * (0.008 + wind * 0.05) * (0.6 + i * 0.2) + i * 0.27) % 1.4;
        weicherFleck(g, (lauf - 0.2) * w, h * (0.14 + i * 0.07), w * 0.22, h * 0.07, 'rgba(60,75,105,A)', 0.5);
      }
      void u;
    },
    felder({ p }) {
      const wind = p('wind', 0.5);
      return [{ art: 'schnee', dichte: p('schnee', 0.7), wind: 0.15 + wind * 1.4, tempo: 0.25 + wind * 0.6 }];
    },
    davor({ g, w, h, t, p }) {
      // Schneetreiben: Bei Sturm verschwindet die Ferne im Weiss.
      const sturm = p('schnee', 0.7) * p('wind', 0.5);
      if (sturm < 0.05) return;
      const boe = 0.5 + 0.5 * rauschen(t * 0.5);
      const schleier = g.createLinearGradient(0, h * 0.3, 0, h);
      schleier.addColorStop(0, 'rgba(210,222,240,0)');
      schleier.addColorStop(1, `rgba(210,222,240,${sturm * 0.38 * boe})`);
      g.fillStyle = schleier;
      g.fillRect(0, 0, w, h);
    },
  };
}

// ── 2. Alpenhütte bei Nacht ────────────────────────────────────────────

function alpenhuette(): Maler {
  const r = zufall(202);
  const sterne = sterneWuerfeln(r, 220, 0.62);
  return {
    statisch({ g, w, h }) {
      const himmel = g.createLinearGradient(0, 0, 0, h * 0.7);
      himmel.addColorStop(0, '#03061a');
      himmel.addColorStop(1, '#10224a');
      g.fillStyle = himmel;
      g.fillRect(0, 0, w, h);
      // Die Milchstrasse: ein schräges, blasses Band aus Staub.
      g.save();
      g.translate(w * 0.5, h * 0.25);
      g.rotate(-0.5);
      for (let i = 0; i < 900; i += 1) {
        const quer = (r() + r() + r() - 1.5) * h * 0.14;
        g.fillStyle = `rgba(200,210,255,${0.05 + r() * 0.22})`;
        g.fillRect((r() - 0.5) * w * 1.3, quer, 1.4, 1.4);
      }
      g.restore();
      // Gipfel: jede Flanke zwei Dreiecke - links im Mondlicht, rechts im Schatten.
      const gipfel: [number, number, number][] = [];
      for (let i = 0; i < 9; i += 1) gipfel.push([r() * 1.1 - 0.05, 0.3 + r() * 0.2, 0.16 + r() * 0.16]);
      gipfel.sort((a, c) => a[1] - c[1]);
      for (const [gx, gy, breit] of gipfel) {
        const x = gx * w;
        const y = gy * h;
        const halb = breit * w;
        const fuss = h * 0.8;
        const hell = g.createLinearGradient(0, y, 0, fuss);
        hell.addColorStop(0, '#e6eefc');
        hell.addColorStop(0.35, '#8ea2c8');
        hell.addColorStop(1, '#22304e');
        g.fillStyle = hell;
        g.beginPath();
        g.moveTo(x, y);
        g.lineTo(x - halb, fuss);
        g.lineTo(x + halb * 0.12, fuss);
        g.closePath();
        g.fill();
        const dunkel = g.createLinearGradient(0, y, 0, fuss);
        dunkel.addColorStop(0, '#9fb0d0');
        dunkel.addColorStop(0.3, '#3e4f76');
        dunkel.addColorStop(1, '#141d33');
        g.fillStyle = dunkel;
        g.beginPath();
        g.moveTo(x, y);
        g.lineTo(x + halb * 0.12, fuss);
        g.lineTo(x + halb, fuss);
        g.closePath();
        g.fill();
      }
      // Das Tal: Wald, Schneefeld, ein paar erleuchtete Fenster.
      kamm(g, w, h, r, h * 0.76, h * 0.05, 5, '#0a1324');
      for (let i = 0; i < 40; i += 1) tanne(g, r() * w, h * (0.78 + r() * 0.05), h * (0.05 + r() * 0.05), '#060c18');
      const feld = g.createLinearGradient(0, h * 0.8, 0, h);
      feld.addColorStop(0, '#5f74a0');
      feld.addColorStop(1, '#b9c8e4');
      kamm(g, w, h, r, h * 0.86, h * 0.05, 1.4, feld);
      for (let i = 0; i < 7; i += 1) {
        const x = (0.12 + r() * 0.76) * w;
        const y = h * (0.79 + r() * 0.03);
        weicherFleck(g, x, y, h * 0.02, h * 0.02, 'rgba(255,190,90,A)', 0.7);
        g.fillStyle = '#ffd98a';
        g.fillRect(x - 1.5, y - 1.5, 3, 3);
      }
      for (let i = 0; i < 9; i += 1) tanne(g, r() * w, h * (0.93 + r() * 0.08), h * (0.16 + r() * 0.12), '#03060d');
    },
    bewegt(b) {
      sterneMalen(b, sterne, b.p('sterne', 0.7), true);
    },
    felder({ p }) {
      const wind = p('wind', 0.2);
      return [
        { art: 'schnee', dichte: p('schnee', 0.3) * 0.7, wind: wind * 1.2, tempo: 0.15 + wind * 0.5 },
        { art: 'schnuppen', dichte: p('sterne', 0.7) * 0.35, wind: 0 },
      ];
    },
    schein({ g, w, h, t }) {
      // In der Hütte brennt ein Feuer: Sein Schein spielt auf dem Fensterholz.
      const flackern = 0.6 + 0.4 * rauschen(t * 3.1);
      g.globalCompositeOperation = 'lighter';
      const schein = g.createRadialGradient(w * 0.5, h * 1.05, 0, w * 0.5, h * 1.05, h * 0.7);
      schein.addColorStop(0, `rgba(255,140,50,${0.13 * flackern})`);
      schein.addColorStop(1, 'rgba(255,140,50,0)');
      g.fillStyle = schein;
      g.fillRect(0, 0, w, h);
      g.globalCompositeOperation = 'source-over';
    },
  };
}

// ── 3. Kaminfeuer ──────────────────────────────────────────────────────

interface Flamme {
  x: number;
  y: number;
  alter: number;
  leben: number;
  gross: number;
  zug: number;
  phase: number;
}

function kamin(): Maler {
  const r = zufall(303);
  const flammen: Flamme[] = [];
  let stempel: HTMLCanvasElement[] = [];
  const neueFlamme = (f: Flamme, frisch: boolean) => {
    // Die Flammen sitzen in drei Nestern - ein Feuer brennt nicht als Balken.
    const nest = [0.42, 0.5, 0.58][Math.floor(r() * 3)];
    f.x = nest + (r() + r() - 1) * 0.075;
    f.y = 0.795 - r() * 0.02;
    f.leben = 0.45 + r() * 0.75;
    f.alter = frisch ? r() * f.leben : 0;
    f.gross = 0.5 + r() * 0.7;
    f.zug = 0.7 + r() * 0.6;
    f.phase = r() * 6.283;
  };
  for (let i = 0; i < 300; i += 1) {
    const f = { x: 0, y: 0, alter: 0, leben: 1, gross: 1, zug: 1, phase: 0 };
    neueFlamme(f, true);
    flammen.push(f);
  }
  return {
    statisch({ g, w, h }) {
      // Die Feuerstelle: russige Ziegel, hinten dunkler.
      g.fillStyle = '#0b0605';
      g.fillRect(0, 0, w, h);
      const zh = h * 0.045;
      for (let reihe = 0, y = h * 0.2; y < h * 0.86; reihe += 1, y += zh) {
        for (let x = (reihe % 2 ? -0.5 : 0) * zh * 2.4 + w * 0.2; x < w * 0.8; x += zh * 2.4) {
          const ton = 26 + r() * 20;
          g.fillStyle = `rgb(${ton * 1.5},${ton * 0.75},${ton * 0.55})`;
          g.fillRect(x + 2, y + 2, zh * 2.4 - 4, zh - 4);
        }
      }
      const russ = g.createRadialGradient(w / 2, h * 0.8, h * 0.05, w / 2, h * 0.6, h * 0.6);
      russ.addColorStop(0, 'rgba(0,0,0,0.15)');
      russ.addColorStop(1, 'rgba(0,0,0,0.92)');
      g.fillStyle = russ;
      g.fillRect(0, 0, w, h);
      // Asche und Boden.
      const boden = g.createLinearGradient(0, h * 0.82, 0, h * 0.9);
      boden.addColorStop(0, '#2a2523');
      boden.addColorStop(1, '#0d0b0a');
      g.fillStyle = boden;
      g.fillRect(0, h * 0.83, w, h * 0.17);
      // Die Scheite: zwei unten, einer quer darüber.
      const scheit = (cx: number, cy: number, lang: number, dick: number, winkel: number) => {
        g.save();
        g.translate(cx * w, cy * h);
        g.rotate(winkel);
        const rinde = g.createLinearGradient(0, -dick * h, 0, dick * h);
        rinde.addColorStop(0, '#5a3a22');
        rinde.addColorStop(0.5, '#2e1c10');
        rinde.addColorStop(1, '#120a06');
        g.fillStyle = rinde;
        g.beginPath();
        rundesRechteck(g, (-lang * w) / 2, -dick * h, lang * w, dick * h * 2, dick * h * 0.8);
        g.fill();
        g.strokeStyle = 'rgba(0,0,0,0.5)';
        g.lineWidth = 1.5;
        g.beginPath();
        for (let i = 0; i < 6; i += 1) {
          const yy = (r() - 0.5) * dick * h * 1.6;
          g.moveTo((-lang * w) / 2 + 6, yy);
          g.lineTo((lang * w) / 2 - 6, yy + (r() - 0.5) * 6);
        }
        g.stroke();
        // Die Schnittfläche mit Jahresringen.
        g.fillStyle = '#b98a55';
        g.beginPath();
        g.ellipse((lang * w) / 2 - dick * h * 0.3, 0, dick * h * 0.45, dick * h * 0.95, 0, 0, 6.283);
        g.fill();
        g.strokeStyle = 'rgba(90,55,25,0.7)';
        for (let ring = 1; ring < 4; ring += 1) {
          g.beginPath();
          g.ellipse((lang * w) / 2 - dick * h * 0.3, 0, (dick * h * 0.45 * ring) / 4, (dick * h * 0.95 * ring) / 4, 0, 0, 6.283);
          g.stroke();
        }
        g.restore();
      };
      scheit(0.44, 0.83, 0.26, 0.028, 0.08);
      scheit(0.57, 0.835, 0.25, 0.026, -0.1);
      scheit(0.5, 0.79, 0.24, 0.024, -0.02);
      // Der Feuerbock: zwei Eisenstäbe.
      g.fillStyle = '#0a0a0c';
      for (const x of [0.35, 0.65]) {
        g.fillRect(x * w - 4, h * 0.72, 8, h * 0.14);
        g.beginPath();
        g.arc(x * w, h * 0.72, 9, 0, 6.283);
        g.fill();
      }
    },
    bewegt(b) {
      const { g, w, h, t, dt, p, u } = b;
      if (!stempel.length) {
        stempel = [
          lichtpunkt(64, [255, 244, 200]),
          lichtpunkt(64, [255, 190, 70]),
          lichtpunkt(64, [255, 110, 25]),
          lichtpunkt(64, [170, 35, 10]),
        ];
      }
      const staerke = p('flammen', 0.7);
      // Die Glut unter den Scheiten atmet.
      const glut = 0.55 + 0.45 * rauschen(t * 1.7);
      g.globalCompositeOperation = 'lighter';
      const bett = g.createRadialGradient(w / 2, h * 0.84, 0, w / 2, h * 0.84, w * 0.2);
      bett.addColorStop(0, `rgba(255,120,30,${0.3 * glut * (0.4 + staerke)})`);
      bett.addColorStop(1, 'rgba(255,60,10,0)');
      g.fillStyle = bett;
      g.fillRect(w * 0.25, h * 0.7, w * 0.5, h * 0.2);
      const anzahl = Math.round(flammen.length * (0.25 + staerke * 0.75));
      for (let i = 0; i < anzahl; i += 1) {
        const f = flammen[i];
        f.alter += dt;
        if (f.alter >= f.leben) neueFlamme(f, false);
        const stand = f.alter / f.leben;
        // Hitze steigt: schnell los, oben langsamer; die Flamme züngelt.
        f.y -= (0.24 + staerke * 0.42) * f.zug * (1 - stand * 0.45) * dt;
        f.x += (rauschen(f.phase + t * 2.2) - 0.5) * 0.09 * dt + (0.5 - f.x) * 0.25 * stand * dt;
        const gross = (20 + 48 * f.gross * (0.5 + staerke * 0.7)) * u * (1 - stand * 0.7);
        const stufe = stand < 0.16 ? 0 : stand < 0.42 ? 1 : stand < 0.74 ? 2 : 3;
        // Wenig Deckkraft je Zunge: Dreihundert davon addieren sich, und
        // mit der Hälfte war das Feuer ein weisser Fleck ohne Form.
        g.globalAlpha = grenze((1 - stand) * [0.24, 0.22, 0.18, 0.12][stufe]);
        g.drawImage(stempel[stufe], f.x * w - gross, f.y * h - gross * 1.9, gross * 2, gross * 3.6);
      }
      g.globalAlpha = 1;
      g.globalCompositeOperation = 'source-over';
    },
    felder({ p, t }) {
      return [{
        art: 'funken',
        dichte: p('funken', 0.5) * (0.4 + p('flammen', 0.7) * 0.6),
        wind: (rauschen(t * 0.4) - 0.5) * 0.8,
        tempo: 0.5,
        quelle: { x0: 0.4, x1: 0.6, y: 0.77 },
      }];
    },
    schein({ g, w, h, t, p }) {
      // Der Schein auf Stein und Sims - über dem Rahmen, sonst bliebe der
      // Kamin kalt, während darin ein Feuer brennt.
      const flackern = 0.55 + 0.45 * rauschen(t * 4.3) * rauschen(t * 1.3 + 9);
      const staerke = p('glut', 0.6) * (0.5 + p('flammen', 0.7) * 0.5);
      g.globalCompositeOperation = 'lighter';
      const schein = g.createRadialGradient(w / 2, h * 0.72, h * 0.05, w / 2, h * 0.72, h * 0.95);
      schein.addColorStop(0, `rgba(255,130,40,${0.34 * staerke * flackern})`);
      schein.addColorStop(0.5, `rgba(255,90,20,${0.12 * staerke * flackern})`);
      schein.addColorStop(1, 'rgba(255,60,10,0)');
      g.fillStyle = schein;
      g.fillRect(0, 0, w, h);
      g.globalCompositeOperation = 'source-over';
    },
  };
}

// ── 4. Tiefsee-Aquarium ────────────────────────────────────────────────

interface Fisch {
  x: number;
  y: number;
  z: number;
  tempo: number;
  richtung: 1 | -1;
  farbe: number;
  phase: number;
  art: number;
}

interface Qualle {
  x: number;
  y: number;
  gross: number;
  phase: number;
  farbe: number;
}

function aquarium(): Maler {
  const r = zufall(404);
  const fische: Fisch[] = [];
  for (let i = 0; i < 34; i += 1) {
    fische.push({
      x: r(),
      y: 0.12 + r() * 0.62,
      z: 0.2 + r() * 0.8,
      tempo: 0.02 + r() * 0.05,
      richtung: r() < 0.5 ? 1 : -1,
      farbe: [28, 45, 200, 320, 12, 175][Math.floor(r() * 6)],
      phase: r() * 6.283,
      art: Math.floor(r() * 3),
    });
  }
  fische.sort((a, c) => a.z - c.z);
  const quallen: Qualle[] = [];
  for (let i = 0; i < 4; i += 1) {
    quallen.push({ x: 0.15 + r() * 0.7, y: 0.2 + r() * 0.4, gross: 0.04 + r() * 0.04, phase: r() * 6.283, farbe: [300, 200, 330, 260][i] });
  }
  const halme: { x: number; hoch: number; phase: number; ton: number }[] = [];
  for (let i = 0; i < 16; i += 1) {
    halme.push({ x: r(), hoch: 0.12 + r() * 0.2, phase: r() * 6.283, ton: 100 + r() * 60 });
  }
  const fischMalen = (b: Bild, f: Fisch, stroemung: number) => {
    const { g, w, h, t, u } = b;
    const lang = (16 + f.z * 44) * u;
    const x = f.x * w;
    const y = (f.y + Math.sin(f.phase + t * 0.7) * 0.012) * h;
    const schlag = Math.sin(f.phase + t * (6 + f.tempo * 60 + stroemung * 4)) * 0.45;
    // Ferne Fische verblassen ins Blau - so entsteht Tiefe ohne Rechnen.
    const hell = 30 + f.z * 32;
    g.save();
    g.translate(x, y);
    g.scale(f.richtung, 1);
    g.fillStyle = hsl(f.farbe, 55 + f.z * 35, hell, 0.45 + f.z * 0.55);
    g.beginPath();
    g.ellipse(0, 0, lang * 0.5, lang * (f.art === 1 ? 0.3 : 0.18), 0, 0, 6.283);
    g.fill();
    g.beginPath();
    g.moveTo(-lang * 0.42, 0);
    g.lineTo(-lang * 0.82, -lang * 0.2 + schlag * lang * 0.2);
    g.lineTo(-lang * 0.82, lang * 0.2 + schlag * lang * 0.2);
    g.closePath();
    g.fill();
    g.beginPath();
    g.moveTo(-lang * 0.05, -lang * 0.14);
    g.lineTo(lang * 0.12, -lang * (f.art === 2 ? 0.38 : 0.26));
    g.lineTo(lang * 0.2, -lang * 0.12);
    g.closePath();
    g.fill();
    if (f.art === 0) {
      g.fillStyle = `rgba(255,255,255,${0.25 + f.z * 0.35})`;
      g.fillRect(-lang * 0.1, -lang * 0.17, lang * 0.07, lang * 0.34);
      g.fillRect(lang * 0.14, -lang * 0.14, lang * 0.06, lang * 0.28);
    }
    g.fillStyle = 'rgba(10,15,25,0.85)';
    g.beginPath();
    g.arc(lang * 0.32, -lang * 0.03, Math.max(1, lang * 0.035), 0, 6.283);
    g.fill();
    g.restore();
  };
  return {
    statisch({ g, w, h }) {
      const wasser = g.createLinearGradient(0, 0, 0, h);
      wasser.addColorStop(0, '#1c7fa0');
      wasser.addColorStop(0.45, '#0a4468');
      wasser.addColorStop(1, '#021528');
      g.fillStyle = wasser;
      g.fillRect(0, 0, w, h);
      // Das ferne Riff: Schatten im Blau.
      kamm(g, w, h, r, h * 0.78, h * 0.22, 3, 'rgba(6,40,64,0.75)');
      kamm(g, w, h, r, h * 0.86, h * 0.16, 4.5, 'rgba(4,28,48,0.9)');
      // Der Sand.
      const sand = g.createLinearGradient(0, h * 0.86, 0, h);
      sand.addColorStop(0, '#3d6f78');
      sand.addColorStop(1, '#173844');
      kamm(g, w, h, r, h * 0.92, h * 0.05, 2, sand);
      // Korallen: verzweigte Äste, Fächer, Kugeln.
      const ast = (x: number, y: number, lang: number, winkel: number, dick: number, tiefe: number) => {
        const x2 = x + Math.cos(winkel) * lang;
        const y2 = y + Math.sin(winkel) * lang;
        g.lineWidth = dick;
        g.beginPath();
        g.moveTo(x, y);
        g.lineTo(x2, y2);
        g.stroke();
        if (tiefe <= 0) {
          g.beginPath();
          g.arc(x2, y2, dick * 0.9, 0, 6.283);
          g.fill();
          return;
        }
        const zweige = 2 + (r() < 0.4 ? 1 : 0);
        for (let i = 0; i < zweige; i += 1) {
          ast(x2, y2, lang * (0.62 + r() * 0.2), winkel + (i - (zweige - 1) / 2) * 0.55 + (r() - 0.5) * 0.3, dick * 0.72, tiefe - 1);
        }
      };
      g.lineCap = 'round';
      for (let i = 0; i < 11; i += 1) {
        const x = (0.04 + (i / 11) * 0.94 + (r() - 0.5) * 0.05) * w;
        const y = h * (0.9 + r() * 0.07);
        const ton = [335, 18, 285, 48, 350, 195][i % 6];
        const farbe = hsl(ton, 62, 42 + r() * 14, 0.92);
        g.strokeStyle = farbe;
        g.fillStyle = farbe;
        if (i % 3 === 2) {
          // Eine Hirnkoralle.
          g.beginPath();
          g.ellipse(x, y, h * 0.06, h * 0.045, 0, Math.PI, 0);
          g.fill();
          g.strokeStyle = 'rgba(0,0,0,0.22)';
          g.lineWidth = 2;
          for (let k = 0; k < 7; k += 1) {
            g.beginPath();
            g.arc(x + (k - 3) * h * 0.016, y, h * 0.03, Math.PI * 1.1, Math.PI * 1.9);
            g.stroke();
          }
        } else {
          ast(x, y, h * (0.05 + r() * 0.035), -Math.PI / 2 + (r() - 0.5) * 0.3, h * 0.011, 3);
        }
      }
      // Felsen im Vordergrund.
      for (let i = 0; i < 6; i += 1) {
        g.fillStyle = `rgba(${8 + r() * 14},${24 + r() * 16},${36 + r() * 16},1)`;
        g.beginPath();
        g.ellipse(r() * w, h * (0.97 + r() * 0.04), w * (0.05 + r() * 0.07), h * (0.04 + r() * 0.05), 0, 0, 6.283);
        g.fill();
      }
    },
    bewegt(b) {
      const { g, w, h, t, dt, p, u } = b;
      const stroemung = p('stroemung', 0.4);
      const sichtbar = Math.round(fische.length * p('fische', 0.6));
      const schwimmen = (f: Fisch) => {
        f.x += f.richtung * f.tempo * (0.6 + f.z * 0.9) * (0.7 + stroemung * 0.9) * dt;
        if (f.x > 1.12) f.x = -0.12;
        else if (f.x < -0.12) f.x = 1.12;
      };
      for (let i = 0; i < sichtbar; i += 1) {
        const f = fische[i];
        schwimmen(f);
        if (f.z < 0.55) fischMalen(b, f, stroemung);
      }
      // Lichtstrahlen von oben: breite, schräge Bahnen, die langsam wandern.
      const strahlen = p('strahlen', 0.6);
      if (strahlen > 0.02) {
        g.globalCompositeOperation = 'lighter';
        for (let i = 0; i < 7; i += 1) {
          const hell = strahlen * 0.16 * (0.35 + 0.65 * rauschen(t * 0.25 + i * 3.7));
          const oben = (0.05 + i * 0.14 + Math.sin(t * 0.07 + i) * 0.03) * w;
          const breit = (0.03 + (i % 3) * 0.02) * w;
          const schraeg = w * 0.16;
          const verlauf = g.createLinearGradient(0, 0, 0, h * 0.85);
          verlauf.addColorStop(0, `rgba(170,235,255,${hell})`);
          verlauf.addColorStop(1, 'rgba(170,235,255,0)');
          g.fillStyle = verlauf;
          g.beginPath();
          g.moveTo(oben, 0);
          g.lineTo(oben + breit, 0);
          g.lineTo(oben + breit * 3 - schraeg, h * 0.85);
          g.lineTo(oben - breit - schraeg, h * 0.85);
          g.closePath();
          g.fill();
        }
        g.globalCompositeOperation = 'source-over';
      }
      // Quallen: Die Glocke pulst, die Fäden wehen nach.
      for (const q of quallen) {
        const puls = Math.sin(q.phase + t * 1.4);
        q.y += (-0.006 * (0.6 + puls * 0.6) + 0.002) * dt * 6;
        q.x += (stroemung * 0.01 + Math.sin(q.phase + t * 0.2) * 0.004) * dt;
        if (q.y < -0.1) q.y = 0.75;
        if (q.x > 1.1) q.x = -0.1;
        const x = q.x * w;
        const y = q.y * h;
        const breit = q.gross * h * (1 + puls * 0.12);
        const hoch = q.gross * h * (0.75 - puls * 0.1);
        g.strokeStyle = hsl(q.farbe, 70, 78, 0.35);
        g.lineWidth = Math.max(1, 1.4 * u);
        g.beginPath();
        for (let f = 0; f < 7; f += 1) {
          const fx = x + ((f - 3) / 3) * breit * 0.8;
          g.moveTo(fx, y);
          for (let s = 1; s <= 6; s += 1) {
            g.lineTo(fx + Math.sin(q.phase + t * 1.6 - s * 0.6 + f) * breit * 0.14 - stroemung * s * 3 * u, y + s * hoch * 0.42);
          }
        }
        g.stroke();
        const glocke = g.createRadialGradient(x, y - hoch * 0.3, 0, x, y - hoch * 0.2, breit * 1.1);
        glocke.addColorStop(0, hsl(q.farbe, 80, 85, 0.75));
        glocke.addColorStop(1, hsl(q.farbe, 70, 60, 0.12));
        g.fillStyle = glocke;
        g.beginPath();
        g.ellipse(x, y, breit, hoch, 0, Math.PI, 0);
        g.fill();
      }
      // Seegras wiegt sich in der Strömung.
      g.lineCap = 'round';
      for (const halm of halme) {
        const fuss = halm.x * w;
        g.strokeStyle = hsl(halm.ton, 55, 24, 0.9);
        g.lineWidth = 5 * u;
        g.beginPath();
        g.moveTo(fuss, h);
        for (let s = 1; s <= 8; s += 1) {
          const hoch = (s / 8) * halm.hoch * h;
          const schwung = Math.sin(halm.phase + t * (0.8 + stroemung) - s * 0.45) * (4 + stroemung * 26) * u * (s / 8) + stroemung * s * 5 * u;
          g.lineTo(fuss + schwung, h - hoch);
        }
        g.stroke();
      }
      for (let i = 0; i < sichtbar; i += 1) {
        if (fische[i].z >= 0.55) fischMalen(b, fische[i], stroemung);
      }
    },
    felder({ p }) {
      return [{ art: 'blasen', dichte: p('blasen', 0.5), wind: p('stroemung', 0.4) * 1.2, tempo: 0.5 }];
    },
  };
}

// ── 5. Regenwald-Wasserfall im Gewitter ────────────────────────────────

function regenwald(umwelt: Umwelt): Maler {
  const r = zufall(505);
  const strahlen: { x: number; phase: number; tempo: number; lang: number; hell: number }[] = [];
  for (let i = 0; i < 90; i += 1) {
    strahlen.push({ x: r(), phase: r(), tempo: 0.5 + r() * 0.7, lang: 0.05 + r() * 0.14, hell: 0.12 + r() * 0.4 });
  }
  let naechsterBlitz = 4 + r() * 6;
  let blitzSeit = 99;
  let blitzStark = 0;
  let blitzSeite = 0.5;
  const FALL = { x0: 0.44, x1: 0.56, y0: 0.1, y1: 0.74 };
  const blatt = (g: G, x: number, y: number, lang: number, winkel: number, farbe: string) => {
    g.save();
    g.translate(x, y);
    g.rotate(winkel);
    g.fillStyle = farbe;
    g.beginPath();
    g.moveTo(0, 0);
    g.bezierCurveTo(lang * 0.3, -lang * 0.28, lang * 0.8, -lang * 0.2, lang, 0);
    g.bezierCurveTo(lang * 0.8, lang * 0.2, lang * 0.3, lang * 0.28, 0, 0);
    g.fill();
    g.strokeStyle = 'rgba(120,190,130,0.18)';
    g.lineWidth = 1.5;
    g.beginPath();
    g.moveTo(0, 0);
    g.lineTo(lang, 0);
    for (let i = 1; i < 6; i += 1) {
      g.moveTo(lang * i * 0.16, 0);
      g.lineTo(lang * (i * 0.16 + 0.1), -lang * 0.13);
      g.moveTo(lang * i * 0.16, 0);
      g.lineTo(lang * (i * 0.16 + 0.1), lang * 0.13);
    }
    g.stroke();
    g.restore();
  };
  return {
    statisch({ g, w, h }) {
      const himmel = g.createLinearGradient(0, 0, 0, h);
      himmel.addColorStop(0, '#16232b');
      himmel.addColorStop(0.5, '#0d231d');
      himmel.addColorStop(1, '#041009');
      g.fillStyle = himmel;
      g.fillRect(0, 0, w, h);
      // Ferner Wald im Dunst: drei Kronendächer, nach vorn dunkler.
      kamm(g, w, h, r, h * 0.3, h * 0.16, 7, 'rgba(46,78,70,0.75)');
      kamm(g, w, h, r, h * 0.42, h * 0.18, 9, 'rgba(26,58,48,0.9)');
      // Die Felswand mit der Rinne des Wasserfalls.
      const fels = g.createLinearGradient(0, h * 0.1, 0, h * 0.8);
      fels.addColorStop(0, '#2c3a36');
      fels.addColorStop(1, '#0c1614');
      g.fillStyle = fels;
      g.beginPath();
      g.moveTo(w * 0.22, h);
      g.lineTo(w * 0.27, h * 0.3);
      g.lineTo(w * 0.36, h * 0.12);
      g.lineTo(w * 0.5, h * 0.08);
      g.lineTo(w * 0.64, h * 0.13);
      g.lineTo(w * 0.74, h * 0.32);
      g.lineTo(w * 0.8, h);
      g.closePath();
      g.fill();
      g.strokeStyle = 'rgba(0,0,0,0.3)';
      g.lineWidth = 2;
      for (let i = 0; i < 60; i += 1) {
        const x = (0.25 + r() * 0.52) * w;
        const y = (0.14 + r() * 0.6) * h;
        g.beginPath();
        g.moveTo(x, y);
        g.lineTo(x + (r() - 0.5) * w * 0.04, y + h * (0.02 + r() * 0.06));
        g.stroke();
      }
      // Der Körper des Falls - die Streifen darüber bewegen sich.
      const fall = g.createLinearGradient(0, h * FALL.y0, 0, h * FALL.y1);
      fall.addColorStop(0, 'rgba(190,220,225,0.5)');
      fall.addColorStop(1, 'rgba(160,200,210,0.28)');
      g.fillStyle = fall;
      g.beginPath();
      g.moveTo(w * (FALL.x0 + 0.015), h * FALL.y0);
      g.lineTo(w * (FALL.x1 - 0.015), h * FALL.y0);
      g.lineTo(w * FALL.x1, h * FALL.y1);
      g.lineTo(w * FALL.x0, h * FALL.y1);
      g.closePath();
      g.fill();
      // Das Becken.
      const becken = g.createLinearGradient(0, h * 0.72, 0, h * 0.9);
      becken.addColorStop(0, '#27504e');
      becken.addColorStop(1, '#0a1f1e');
      g.fillStyle = becken;
      g.beginPath();
      g.ellipse(w * 0.5, h * 0.82, w * 0.3, h * 0.1, 0, 0, 6.283);
      g.fill();
      // Dickicht links und rechts, Lianen von oben.
      for (let i = 0; i < 70; i += 1) {
        const links = i % 2 === 0;
        const x = (links ? r() * 0.3 : 0.7 + r() * 0.3) * w;
        const y = (0.3 + r() * 0.7) * h;
        const ton = 14 + r() * 26;
        blatt(g, x, y, h * (0.08 + r() * 0.16), (links ? 0 : Math.PI) + (r() - 0.5) * 1.8, `rgb(${ton * 0.4},${ton * 1.5},${ton * 0.7})`);
      }
      g.strokeStyle = '#06130c';
      g.lineWidth = 3;
      for (let i = 0; i < 12; i += 1) {
        const x = r() * w;
        g.beginPath();
        g.moveTo(x, 0);
        g.quadraticCurveTo(x + (r() - 0.5) * w * 0.08, h * 0.15, x + (r() - 0.5) * w * 0.05, h * (0.15 + r() * 0.25));
        g.stroke();
      }
      // Grosse Blätter ganz vorn, fast schwarz - sie rahmen den Blick.
      for (let i = 0; i < 12; i += 1) {
        const unten = i < 8;
        const x = (i % 2 ? r() * 0.25 : 0.75 + r() * 0.25) * w;
        blatt(g, x, unten ? h * (0.9 + r() * 0.15) : h * r() * 0.08, h * (0.25 + r() * 0.2), (i % 2 ? -0.5 : Math.PI + 0.5) + (r() - 0.5) * 0.9 + (unten ? 0 : i % 2 ? 1 : -1), '#020a05');
      }
    },
    bewegt(b) {
      const { g, w, h, t, p, u } = b;
      const nebel = p('nebel', 0.5);
      // Das Wasser stürzt: helle Streifen, die nach unten laufen.
      g.lineCap = 'round';
      g.lineWidth = 2.5 * u;
      for (const s of strahlen) {
        const lauf = (s.phase + t * s.tempo * 0.9) % 1;
        const breite = misch(FALL.x1 - FALL.x0 - 0.03, FALL.x1 - FALL.x0, lauf);
        const x = (0.5 + (s.x - 0.5) * breite) * w;
        const y = misch(FALL.y0, FALL.y1, lauf) * h;
        g.strokeStyle = `rgba(235,248,250,${s.hell * (0.4 + lauf * 0.6)})`;
        g.beginPath();
        g.moveTo(x, y);
        g.lineTo(x, Math.min(h * FALL.y1, y + s.lang * h));
        g.stroke();
      }
      // Gischt am Fuss, Dunst über dem Becken.
      for (let i = 0; i < 6; i += 1) {
        const puls = 0.5 + 0.5 * rauschen(t * 0.8 + i * 2.1);
        weicherFleck(g, w * (0.44 + i * 0.024), h * (0.73 + Math.sin(i) * 0.01), w * (0.05 + puls * 0.03), h * (0.05 + puls * 0.04), 'rgba(225,240,240,A)', (0.12 + nebel * 0.3) * puls);
      }
      for (let i = 0; i < 4; i += 1) {
        const lauf = (t * 0.006 * (1 + i * 0.3) + i * 0.31) % 1.5;
        weicherFleck(g, (lauf - 0.25) * w, h * (0.42 + i * 0.1), w * 0.3, h * 0.07, 'rgba(170,200,190,A)', nebel * 0.16);
      }
      // Ringe auf dem Becken, wo der Regen einschlägt.
      g.strokeStyle = 'rgba(200,230,225,0.22)';
      g.lineWidth = Math.max(1, u);
      for (let i = 0; i < 7; i += 1) {
        const stand = (t * 0.6 + i * 0.37) % 1;
        g.globalAlpha = 1 - stand;
        g.beginPath();
        g.ellipse(w * (0.3 + ((i * 0.618) % 1) * 0.4), h * (0.8 + ((i * 0.37) % 1) * 0.06), w * 0.03 * stand, h * 0.01 * stand, 0, 0, 6.283);
        g.stroke();
      }
      g.globalAlpha = 1;
    },
    felder({ p }) {
      return [{ art: 'regen', dichte: p('regen', 0.7), wind: 0.35, tempo: 0.55 }];
    },
    davor({ g, w, h, dt, p }) {
      // Ferne Blitze: Der Himmel hinter dem Wald wird für einen Moment hell,
      // der Donner kommt später - das Gewitter ist weit weg.
      const lust = p('blitze', 0.4);
      blitzSeit += dt;
      if (lust > 0.03) {
        naechsterBlitz -= dt * (0.25 + lust * 1.7);
        if (naechsterBlitz <= 0) {
          naechsterBlitz = 5 + r() * 12;
          blitzSeit = 0;
          blitzStark = 0.5 + r() * 0.5;
          blitzSeite = 0.15 + r() * 0.7;
          umwelt.melden('donner', blitzStark);
        }
      }
      if (blitzSeit < 0.9) {
        // Zwei Zuckungen kurz nacheinander - so sieht ein Blitz aus.
        const hell = Math.max(Math.exp(-blitzSeit * 9), blitzSeit > 0.13 ? 0.7 * Math.exp(-(blitzSeit - 0.13) * 11) : 0) * blitzStark;
        g.globalCompositeOperation = 'lighter';
        const himmel = g.createRadialGradient(w * blitzSeite, h * 0.05, 0, w * blitzSeite, h * 0.05, h * 0.9);
        himmel.addColorStop(0, `rgba(200,215,255,${hell * 0.75})`);
        himmel.addColorStop(1, 'rgba(200,215,255,0)');
        g.fillStyle = himmel;
        g.fillRect(0, 0, w, h);
        g.fillStyle = `rgba(190,205,240,${hell * 0.1})`;
        g.fillRect(0, 0, w, h);
        g.globalCompositeOperation = 'source-over';
      }
    },
  };
}

// ── 6. Polarlichter am Fjord ───────────────────────────────────────────

function polarlicht(): Maler {
  const r = zufall(606);
  const sterne = sterneWuerfeln(r, 260, 0.68);
  let vorhang: HTMLCanvasElement[] = [];
  const baender = [
    { hoch: 0.34, ton: 0, saat: 3.1 },
    { hoch: 0.44, ton: 1, saat: 11.7 },
    { hoch: 0.26, ton: 2, saat: 23.4 },
  ];
  const vorhangMalen = (unten: string, mitte: string, oben: string): HTMLCanvasElement => {
    const [canvas, g] = flaeche(4, 256);
    const verlauf = g.createLinearGradient(0, 0, 0, 256);
    verlauf.addColorStop(0, 'rgba(0,0,0,0)');
    verlauf.addColorStop(0.25, oben);
    verlauf.addColorStop(0.7, mitte);
    verlauf.addColorStop(0.93, unten);
    verlauf.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = verlauf;
    g.fillRect(0, 0, 4, 256);
    return canvas;
  };
  return {
    statisch({ g, w, h }) {
      const himmel = g.createLinearGradient(0, 0, 0, h * 0.72);
      himmel.addColorStop(0, '#01050e');
      himmel.addColorStop(1, '#05202b');
      g.fillStyle = himmel;
      g.fillRect(0, 0, w, h);
      // Der Fjord: Berge links und rechts, dazwischen Wasser bis zum Horizont.
      const berg = g.createLinearGradient(0, h * 0.35, 0, h * 0.72);
      berg.addColorStop(0, '#16283a');
      berg.addColorStop(1, '#060d16');
      const ufer = h * 0.72;
      g.fillStyle = berg;
      for (const seite of [0, 1]) {
        g.beginPath();
        g.moveTo(seite ? w : 0, ufer);
        const saat = r() * 50;
        for (let i = 0; i <= 60; i += 1) {
          const anteil = i / 60;
          const x = seite ? w - anteil * w * 0.62 : anteil * w * 0.62;
          const y = ufer - (1 - anteil) ** 1.3 * h * (0.2 + wolkig(saat + anteil * 4, saat, 5) * 0.34);
          g.lineTo(x, y);
        }
        g.lineTo(seite ? w * 0.38 : w * 0.62, ufer);
        g.closePath();
        g.fill();
      }
      // Wasser: dunkel, mit einem Hauch Himmel.
      const wasser = g.createLinearGradient(0, ufer, 0, h);
      wasser.addColorStop(0, '#062630');
      wasser.addColorStop(1, '#01070c');
      g.fillStyle = wasser;
      g.fillRect(0, ufer, w, h - ufer);
      // Das verschneite Ufer vorn.
      const schnee = g.createLinearGradient(0, h * 0.9, 0, h);
      schnee.addColorStop(0, '#162a34');
      schnee.addColorStop(1, '#3f5c66');
      kamm(g, w, h, r, h * 0.95, h * 0.06, 2.4, schnee);
      for (let i = 0; i < 7; i += 1) tanne(g, (i < 4 ? r() * 0.2 : 0.8 + r() * 0.2) * w, h * (0.96 + r() * 0.06), h * (0.16 + r() * 0.14), '#01060a');
    },
    bewegt(b) {
      const { g, w, h, t, p, u } = b;
      if (!vorhang.length) {
        vorhang = [
          vorhangMalen('rgba(90,255,170,1)', 'rgba(40,220,150,0.7)', 'rgba(120,90,255,0.35)'),
          vorhangMalen('rgba(130,255,210,1)', 'rgba(50,200,190,0.6)', 'rgba(210,80,220,0.4)'),
          vorhangMalen('rgba(170,255,120,0.9)', 'rgba(60,230,120,0.6)', 'rgba(60,140,255,0.3)'),
        ];
      }
      sterneMalen(b, sterne, p('sterne', 0.7), true);
      const kraft = p('aurora', 0.7);
      const tempo = 0.25 + p('tempo', 0.4) * 1.6;
      const ufer = h * 0.72;
      const streifen = Math.max(4, Math.round(6 * u));
      g.globalCompositeOperation = 'lighter';
      for (const band of baender) {
        const stempel = vorhang[band.ton];
        for (let x = 0; x < w; x += streifen) {
          const ort = x / w;
          // Drei Wellen in drei Massstäben: die Lage des Bandes, die Höhe
          // des Vorhangs, das Flimmern der einzelnen Strahlen.
          const lage = rauschen(band.saat + ort * 2.6 + t * 0.03 * tempo);
          const hoehe = h * (0.14 + 0.3 * rauschen(band.saat * 2 + ort * 9 + t * 0.11 * tempo));
          const hell = kraft * (0.12 + 0.88 * rauschen(band.saat * 3 + ort * 17 - t * 0.22 * tempo) ** 2) * 0.62;
          const fuss = h * band.hoch + (lage - 0.5) * h * 0.3 + Math.sin(ort * 5 + t * 0.07 * tempo + band.saat) * h * 0.035;
          g.globalAlpha = hell;
          g.drawImage(stempel, x, fuss - hoehe, streifen, hoehe);
          // Die Spiegelung im Fjord: gröber und blasser, das Wasser ist nicht glatt.
          if (x % (streifen * 3) === 0) {
            g.globalAlpha = hell * 0.3;
            g.drawImage(stempel, x, ufer + (ufer - fuss) * 0.35, streifen * 3, hoehe * 0.5);
          }
        }
      }
      g.globalAlpha = 1;
      // Der grüne Schimmer auf Schnee und Wasser.
      const schimmer = g.createLinearGradient(0, ufer, 0, h);
      schimmer.addColorStop(0, `rgba(60,255,170,${0.06 * kraft})`);
      schimmer.addColorStop(1, `rgba(60,255,170,${0.14 * kraft})`);
      g.fillStyle = schimmer;
      g.fillRect(0, ufer, w, h - ufer);
      g.globalCompositeOperation = 'source-over';
    },
    felder({ p }) {
      return [{ art: 'schnuppen', dichte: p('schnuppen', 0.3), wind: 0 }];
    },
  };
}

// ── 7. ISS-Blick auf die Erde ──────────────────────────────────────────

function iss(): Maler {
  const r = zufall(707);
  const sterne = sterneWuerfeln(r, 320, 0.7);
  let oberflaeche: HTMLCanvasElement | null = null;
  const BREIT = 1024;
  const HOCH = 256;
  const erdeMalen = (): HTMLCanvasElement => {
    const [canvas, g] = flaeche(BREIT, HOCH);
    const daten = g.createImageData(BREIT, HOCH);
    for (let y = 0; y < HOCH; y += 1) {
      for (let x = 0; x < BREIT; x += 1) {
        // In x gefaltet, damit die Textur nahtlos umläuft.
        const winkel = (x / BREIT) * 6.283;
        const land = wolkig(Math.cos(winkel) * 2.2 + 5, Math.sin(winkel) * 2.2 + y * 0.012 + 3, 5);
        const wolke = wolkig(Math.cos(winkel) * 3.5 + 20, Math.sin(winkel) * 3.5 + y * 0.02 + 9, 4);
        const i = (y * BREIT + x) * 4;
        const fest = land > 0.52;
        // Nachtseite: Meer fast schwarz, Land eine Spur heller.
        let rot = fest ? 10 : 3;
        let gruen = fest ? 16 : 9;
        let blau = fest ? 22 : 24;
        const decke = Math.max(0, wolke - 0.55) * 2.2;
        rot += decke * 60;
        gruen += decke * 70;
        blau += decke * 90;
        daten.data[i] = rot;
        daten.data[i + 1] = gruen;
        daten.data[i + 2] = blau;
        daten.data[i + 3] = 255;
      }
    }
    g.putImageData(daten, 0, 0);
    // Städte: Lichter in Haufen, entlang der Küsten dichter.
    for (let i = 0; i < 520; i += 1) {
      const x = r() * BREIT;
      const y = r() * HOCH;
      const winkel = (x / BREIT) * 6.283;
      const land = wolkig(Math.cos(winkel) * 2.2 + 5, Math.sin(winkel) * 2.2 + y * 0.012 + 3, 5);
      if (land < 0.52 || land > 0.6) continue;
      const haufen = 3 + Math.floor(r() * 14);
      for (let k = 0; k < haufen; k += 1) {
        g.fillStyle = `rgba(255,${190 + r() * 50},${110 + r() * 60},${0.5 + r() * 0.5})`;
        g.fillRect(x + (r() - 0.5) * 14, y + (r() - 0.5) * 8, 1.2, 1.2);
      }
    }
    return canvas;
  };
  return {
    statisch({ g, w, h }) {
      g.fillStyle = '#000207';
      g.fillRect(0, 0, w, h);
    },
    bewegt(b) {
      const { g, w, h, t, p, u } = b;
      if (!oberflaeche) oberflaeche = erdeMalen();
      sterneMalen(b, sterne, p('sterne', 0.8), false);
      const tempo = 0.2 + p('tempo', 0.4) * 1.5;
      const radius = w * 1.7;
      const cx = w * 0.5;
      const cy = h * 0.6 + radius;
      // Die Erde: Die Textur zieht unter dem Fenster durch.
      g.save();
      g.beginPath();
      g.arc(cx, cy, radius, 0, 6.283);
      g.clip();
      // Zwei Kacheln nebeneinander, damit der Umlauf keine Naht hat.
      const kachel = w * 2.4;
      const x = -(((t * tempo * 0.004) % 1) * kachel);
      const zielHoch = h * 0.5;
      g.drawImage(oberflaeche, x, h * 0.56, kachel, zielHoch);
      g.drawImage(oberflaeche, x + kachel - 1, h * 0.56, kachel, zielHoch);
      // Zum Rand hin dunkler: eine Kugel, keine Scheibe.
      const rand = g.createRadialGradient(cx, cy, radius * 0.9, cx, cy, radius);
      rand.addColorStop(0, 'rgba(0,0,0,0)');
      rand.addColorStop(1, 'rgba(0,4,16,0.75)');
      g.fillStyle = rand;
      g.fillRect(0, h * 0.5, w, h * 0.5);
      g.restore();
      // Die Lufthülle: ein dünner blauer Saum.
      g.globalCompositeOperation = 'lighter';
      for (const [breit, hell] of [[22, 0.05], [10, 0.12], [3.5, 0.5]] as [number, number][]) {
        g.strokeStyle = `rgba(90,170,255,${hell})`;
        g.lineWidth = breit * u;
        g.beginPath();
        g.arc(cx, cy, radius + (breit * u) / 2, Math.PI * 1.2, Math.PI * 1.8);
        g.stroke();
      }
      // Polarlicht am Horizont: ein grüner Kranz, der flackert und wandert.
      const kraft = p('aurora', 0.6);
      if (kraft > 0.02) {
        const mitte = Math.PI * 1.5 + Math.sin(t * 0.03 * tempo) * 0.09;
        for (let i = 0; i < 90; i += 1) {
          const winkel = mitte + (i / 90 - 0.5) * 0.26;
          const hell = kraft * rauschen(i * 0.23 + t * 0.6) * (1 - Math.abs(i / 90 - 0.5) * 2) ** 0.6;
          const lang = (16 + 46 * rauschen(i * 0.4 - t * 0.35)) * u;
          const x0 = cx + Math.cos(winkel) * (radius + 4 * u);
          const y0 = cy + Math.sin(winkel) * (radius + 4 * u);
          const x1 = cx + Math.cos(winkel) * (radius + 4 * u + lang);
          const y1 = cy + Math.sin(winkel) * (radius + 4 * u + lang);
          const strahl = g.createLinearGradient(x0, y0, x1, y1);
          strahl.addColorStop(0, `rgba(80,255,160,${hell * 0.8})`);
          strahl.addColorStop(0.6, `rgba(120,160,255,${hell * 0.25})`);
          strahl.addColorStop(1, 'rgba(160,90,255,0)');
          g.strokeStyle = strahl;
          g.lineWidth = 7 * u;
          g.beginPath();
          g.moveTo(x0, y0);
          g.lineTo(x1, y1);
          g.stroke();
        }
      }
      // Der Sonnenaufgang wandert langsam um den Rand - und kommt wieder.
      const sonne = Math.max(0, Math.sin(t * 0.012 * tempo + 1));
      if (sonne > 0.02) {
        const winkel = Math.PI * 1.74;
        const sx = cx + Math.cos(winkel) * radius;
        const sy = cy + Math.sin(winkel) * radius;
        const glanz = g.createRadialGradient(sx, sy, 0, sx, sy, h * 0.5);
        glanz.addColorStop(0, `rgba(255,240,210,${0.85 * sonne})`);
        glanz.addColorStop(0.12, `rgba(120,180,255,${0.4 * sonne})`);
        glanz.addColorStop(1, 'rgba(60,120,255,0)');
        g.fillStyle = glanz;
        g.fillRect(0, 0, w, h);
      }
      g.globalCompositeOperation = 'source-over';
    },
  };
}

// ── 8. Retro-Synthwave mit Visualizer ──────────────────────────────────

function synthwave(umwelt: Umwelt): Maler {
  const r = zufall(808);
  const sterne = sterneWuerfeln(r, 110, 0.5);
  const zacken: number[] = [];
  for (let i = 0; i <= 40; i += 1) zacken.push(r());
  const baender = new Float32Array(48);
  return {
    bewegt(b) {
      const { g, w, h, t, p, u } = b;
      const ton = p('farbton', 0.85) * 360;
      const tempo = 0.3 + p('tempo', 0.5) * 1.7;
      const puls = p('puls', 0.6);
      const raster = p('raster', 0.7);
      const horizont = h * 0.6;
      // Der Takt: aus dem Mikrofon, wenn es eines gibt - sonst ein
      // gleichmässiger Schlag, zu dem die Balken tanzen.
      const echt = umwelt.spektrum();
      const schlag = Math.max(0, Math.sin(t * tempo * 3.6)) ** 4;
      let pegel = 0;
      for (let i = 0; i < baender.length; i += 1) {
        const ziel = echt
          ? grenze(echt[Math.floor((i / baender.length) * echt.length * 0.7)] * 1.6)
          : (0.25 + 0.75 * rauschen(i * 0.37 + t * tempo * 2.4)) * (0.45 + 0.55 * schlag) * (1 - (i / baender.length) * 0.45);
        // Schnell hoch, langsam runter - wie ein Pegelmesser.
        baender[i] = ziel > baender[i] ? ziel : baender[i] * 0.9 + ziel * 0.1;
        pegel += baender[i];
      }
      pegel /= baender.length;

      const himmel = g.createLinearGradient(0, 0, 0, horizont);
      himmel.addColorStop(0, hsl(ton - 50, 75, 6));
      himmel.addColorStop(0.65, hsl(ton - 10, 80, 20));
      himmel.addColorStop(1, hsl(ton + 35, 90, 45 + pegel * 12 * puls));
      g.fillStyle = himmel;
      g.fillRect(0, 0, w, horizont);
      sterneMalen(b, sterne, 0.6, true);

      // Die Sonne: ein Verlauf mit den Streifen, die nach unten wandern.
      const sr = h * (0.2 + pegel * 0.035 * puls);
      const sx = w / 2;
      const sy = horizont - h * 0.08;
      g.save();
      g.beginPath();
      g.arc(sx, sy, sr, 0, 6.283);
      g.clip();
      const sonne = g.createLinearGradient(0, sy - sr, 0, sy + sr);
      sonne.addColorStop(0, hsl(ton + 110, 100, 62));
      sonne.addColorStop(0.55, hsl(ton + 60, 100, 58));
      sonne.addColorStop(1, hsl(ton + 10, 100, 55));
      g.fillStyle = sonne;
      g.fillRect(sx - sr, sy - sr, sr * 2, sr * 2);
      g.fillStyle = hsl(ton - 10, 80, 20);
      for (let i = 0; i < 9; i += 1) {
        const lauf = ((i + (t * tempo * 0.12) % 1) / 9) ** 1.5;
        const y = sy - sr * 0.1 + lauf * sr * 1.1;
        g.fillRect(sx - sr, y, sr * 2, sr * 0.03 + lauf * sr * 0.09);
      }
      g.restore();
      g.globalCompositeOperation = 'lighter';
      weicherFleck(g, sx, sy, sr * 2.2, sr * 2.2, 'rgba(255,90,170,A)', 0.14 + pegel * 0.2 * puls);
      g.globalCompositeOperation = 'source-over';

      // Berge als Drahtgitter-Silhouette.
      g.fillStyle = hsl(ton - 30, 60, 6);
      g.strokeStyle = hsl(ton + 150, 100, 60, 0.85);
      g.lineWidth = 2 * u;
      g.beginPath();
      g.moveTo(0, horizont);
      zacken.forEach((z, i) => {
        const anteil = i / (zacken.length - 1);
        const mitte = 1 - Math.exp(-((anteil - 0.5) ** 2) * 28);
        g.lineTo(anteil * w, horizont - z * h * 0.2 * mitte - h * 0.01);
      });
      g.lineTo(w, horizont);
      g.closePath();
      g.fill();
      g.stroke();

      // Der Boden: das Raster, das auf einen zuläuft.
      const boden = g.createLinearGradient(0, horizont, 0, h);
      boden.addColorStop(0, hsl(ton - 20, 85, 12));
      boden.addColorStop(1, hsl(ton - 45, 85, 3));
      g.fillStyle = boden;
      g.fillRect(0, horizont, w, h - horizont);
      const linien = () => {
        g.beginPath();
        for (let i = -16; i <= 16; i += 1) {
          g.moveTo(w / 2 + i * w * 0.018, horizont);
          g.lineTo(w / 2 + i * w * 0.16, h);
        }
        const lauf = (t * tempo * 0.55) % 1;
        for (let k = 0; k < 14; k += 1) {
          const tief = ((k + lauf) / 14) ** 2.4;
          const y = horizont + (h - horizont) * tief;
          g.moveTo(0, y);
          g.lineTo(w, y);
        }
        g.stroke();
      };
      g.globalCompositeOperation = 'lighter';
      g.strokeStyle = hsl(ton, 100, 60, 0.12 * raster);
      g.lineWidth = 7 * u;
      linien();
      g.strokeStyle = hsl(ton, 100, 68, 0.75 * raster);
      g.lineWidth = 1.6 * u;
      linien();

      // Die Balken: am Horizont, nach oben und gespiegelt nach unten.
      const breit = (w * 0.72) / baender.length;
      for (let i = 0; i < baender.length; i += 1) {
        const hoch = baender[i] * h * 0.26 * (0.35 + puls);
        const x = w * 0.14 + i * breit;
        g.fillStyle = hsl(ton + 160 - i * 3.2, 100, 60, 0.8);
        g.fillRect(x + breit * 0.14, horizont - hoch, breit * 0.72, hoch);
        g.fillStyle = hsl(ton + 160 - i * 3.2, 100, 60, 0.2);
        g.fillRect(x + breit * 0.14, horizont, breit * 0.72, hoch * 0.6);
      }
      g.globalCompositeOperation = 'source-over';
    },
    felder({ p }) {
      return [{ art: 'schnuppen', dichte: 0.15 + p('tempo', 0.5) * 0.3, wind: 0 }];
    },
  };
}

// ── Eigene Szenen ──────────────────────────────────────────────────────

function eigen(eigene: EigeneSzene, umwelt: Umwelt): Maler {
  const { art, wert } = eigene.hintergrund;
  const vorlage = art === 'szene' ? gebaut(wert, umwelt) : null;
  let bild: HTMLImageElement | null = null;
  let video: HTMLVideoElement | null = null;
  if (art === 'bild') {
    bild = new Image();
    bild.src = umwelt.medium(wert);
  } else if (art === 'video' && !umwelt.film) {
    // Nur ohne Filmschicht: Sonst spielt das Video unter der Leinwand
    // (`film.ts`), und hier gäbe es ein zweites, das niemand sieht.
    video = document.createElement('video');
    video.src = umwelt.medium(wert);
    video.loop = true;
    // Stumm: Der Ton kommt aus den Ambiente-Spuren - und ein Video mit
    // Ton startet in keinem Browser von selbst.
    video.muted = true;
    video.playsInline = true;
    video.play().catch(() => {});
  }
  return {
    statisch: vorlage?.statisch ?? (({ g, w, h }) => {
      g.fillStyle = '#000';
      g.fillRect(0, 0, w, h);
    }),
    bewegt(b) {
      const { g, w, h, t, p } = b;
      if (vorlage) {
        vorlage.bewegt?.(b);
        return;
      }
      const tempo = p('tempo', 0.4);
      if (bild && bild.complete && bild.naturalWidth > 0) {
        // Ein stehendes Bild wandert langsam - sonst sähe die Wand aus wie
        // ein Dia, über das Schnee fällt.
        const [sx, sy, sw, sh] = fuellen(
          bild.naturalWidth,
          bild.naturalHeight,
          w,
          h,
          1.06 + 0.05 * Math.sin(t * 0.02 * (0.3 + tempo)),
          Math.sin(t * 0.013 * (0.3 + tempo)),
          Math.cos(t * 0.017 * (0.3 + tempo))
        );
        g.drawImage(bild, sx, sy, sw, sh, 0, 0, w, h);
      } else if (video && video.readyState >= 2 && video.videoWidth > 0) {
        const [sx, sy, sw, sh] = fuellen(video.videoWidth, video.videoHeight, w, h);
        g.drawImage(video, sx, sy, sw, sh, 0, 0, w, h);
      }
    },
    felder({ p }) {
      if (eigene.partikel === 'kein') return [];
      return [{
        art: eigene.partikel,
        dichte: p('dichte', 0.5),
        wind: (p('wind', 0.3) - 0.15) * 2,
        tempo: p('tempo', 0.4),
        quelle: eigene.partikel === 'funken' ? { x0: 0.38, x1: 0.62, y: 0.8 } : undefined,
      }];
    },
    davor: vorlage?.davor,
    schein: vorlage?.schein,
    ende() {
      vorlage?.ende?.();
      if (video) {
        video.pause();
        video.removeAttribute('src');
        video.load();
      }
    },
  };
}

function gebaut(id: string, umwelt: Umwelt): Maler | null {
  switch (id) {
    case 'schlossfenster':
      return schlossfenster();
    case 'alpenhuette':
      return alpenhuette();
    case 'kamin':
      return kamin();
    case 'aquarium':
      return aquarium();
    case 'regenwald':
      return regenwald(umwelt);
    case 'polarlicht':
      return polarlicht();
    case 'iss':
      return iss();
    case 'synthwave':
      return synthwave(umwelt);
    default:
      return null;
  }
}

/** Den Maler einer Szene bauen - null, wenn es sie nicht gibt (eine
 *  Kennung aus einer neueren App, die diese Anzeige noch nicht kennt). */
export function malerBauen(id: string, eigene: EigeneSzene | null, umwelt: Umwelt): Maler | null {
  return eigene ? eigen(eigene, umwelt) : gebaut(id, umwelt);
}
