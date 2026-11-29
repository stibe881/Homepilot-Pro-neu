/**
 * Die Partikel der Zeichenmaschine: Schnee, Regen, Funken, Luftblasen,
 * Sternschnuppen, Glühwürmchen (Punkt 749).
 *
 * Jede Art ist ein Feld mit fester Höchstzahl; die Dichte bestimmt, wie
 * viele davon gerade leben. Gezeichnet wird **gebündelt** - alle Flocken
 * einer Tiefe in einem Zug -, sonst kostete jede Flocke einen eigenen
 * Füllbefehl, und ein Schneesturm frässe das halbe Bild.
 */
import type { PartikelArt } from '../lib/beamer';
import { Bild, Zufall, grenze, lichtpunkt, rauschen } from './hilfen';

interface Teil {
  x: number;
  y: number;
  /** Tiefe 0…1: fern (klein, langsam, blass) bis nah. */
  z: number;
  vx: number;
  vy: number;
  leben: number;
  alter: number;
  phase: number;
}

const HOECHST: Record<PartikelArt, number> = {
  kein: 0,
  schnee: 520,
  regen: 420,
  funken: 140,
  blasen: 160,
  schnuppen: 4,
  gluehwuermchen: 60,
};

export interface FeldWahl {
  art: PartikelArt;
  /** 0…1: wie viele der Höchstzahl leben. */
  dichte: number;
  /** -1…1: Zug nach links oder rechts. */
  wind: number;
  /** 0…1: wie schnell. */
  tempo?: number;
  /** Wo Funken und Blasen entstehen (Anteile des Bildes). */
  quelle?: { x0: number; x1: number; y: number };
}

export class Partikelfeld {
  private teile: Teil[] = [];
  private stempel: HTMLCanvasElement | null = null;
  private naechste = 0;

  constructor(
    readonly art: PartikelArt,
    private rng: Zufall
  ) {
    for (let i = 0; i < HOECHST[art]; i += 1) this.teile.push(this.neu(true));
  }

  private neu(ueberall: boolean, quelle?: FeldWahl['quelle']): Teil {
    const r = this.rng;
    const teil: Teil = {
      x: r(),
      y: ueberall ? r() : -0.05,
      z: 0.15 + r() * 0.85,
      vx: 0,
      vy: 0,
      leben: 1,
      alter: 0,
      phase: r() * 6.283,
    };
    if (this.art === 'funken') {
      const q = quelle ?? { x0: 0.4, x1: 0.6, y: 0.8 };
      teil.x = q.x0 + r() * (q.x1 - q.x0);
      teil.y = q.y - r() * 0.04;
      teil.vx = (r() - 0.5) * 0.12;
      teil.vy = -(0.12 + r() * 0.3);
      teil.leben = 0.8 + r() * 2.2;
      teil.alter = ueberall ? r() * teil.leben : 0;
    } else if (this.art === 'blasen') {
      teil.y = ueberall ? r() : 1.05;
      teil.vy = -(0.03 + r() * 0.09);
    } else if (this.art === 'gluehwuermchen') {
      teil.y = 0.35 + r() * 0.6;
    } else if (this.art === 'schnuppen') {
      teil.leben = 0;
    }
    return teil;
  }

  schritt(b: Bild, wahl: FeldWahl): void {
    const { dt, t } = b;
    const tempo = 0.4 + (wahl.tempo ?? 0.5) * 1.4;
    const anzahl = Math.round(this.teile.length * grenze(wahl.dichte));
    // Böen: Der Wind steht nie still, er atmet.
    const boe = wahl.wind * (0.6 + 0.8 * rauschen(t * 0.35));
    if (this.art === 'schnuppen') {
      this.naechste -= dt;
      if (this.naechste <= 0 && wahl.dichte > 0.02) {
        // Selten genug, dass man hinsieht: bei voller Dichte etwa alle 4 s.
        this.naechste = (2.5 + this.rng() * 5) / (0.25 + wahl.dichte);
        const frei = this.teile.find((teil) => teil.alter >= teil.leben);
        if (frei) {
          frei.x = 0.1 + this.rng() * 0.8;
          frei.y = this.rng() * 0.35;
          const richtung = this.rng() < 0.5 ? -1 : 1;
          frei.vx = richtung * (0.35 + this.rng() * 0.3);
          frei.vy = 0.12 + this.rng() * 0.18;
          frei.leben = 0.7 + this.rng() * 0.6;
          frei.alter = 0;
        }
      }
      for (const teil of this.teile) {
        if (teil.alter >= teil.leben) continue;
        teil.alter += dt;
        teil.x += teil.vx * dt;
        teil.y += teil.vy * dt;
      }
      return;
    }
    for (let i = 0; i < anzahl; i += 1) {
      const teil = this.teile[i];
      switch (this.art) {
        case 'schnee':
          teil.y += (0.04 + 0.2 * teil.z) * tempo * dt;
          teil.x += (boe * 0.55 * teil.z + Math.sin(teil.phase + t * 1.3) * 0.012) * dt;
          break;
        case 'regen':
          teil.y += (0.9 + 0.9 * teil.z) * tempo * dt;
          teil.x += boe * 0.35 * dt;
          break;
        case 'funken':
          teil.alter += dt;
          teil.vy += 0.05 * dt; // die Hitze trägt, aber nicht ewig
          teil.x += (teil.vx + boe * 0.08 + Math.sin(teil.phase + t * 5) * 0.02) * dt;
          teil.y += teil.vy * tempo * dt;
          if (teil.alter >= teil.leben) Object.assign(teil, this.neu(false, wahl.quelle));
          break;
        case 'blasen':
          teil.y += teil.vy * tempo * dt;
          teil.x += (boe * 0.06 + Math.sin(teil.phase + t * 2.2) * 0.012) * dt;
          if (teil.y < -0.05) {
            Object.assign(teil, this.neu(false));
            if (wahl.quelle) teil.x = wahl.quelle.x0 + this.rng() * (wahl.quelle.x1 - wahl.quelle.x0);
          }
          break;
        case 'gluehwuermchen':
          teil.x += (Math.sin(teil.phase + t * 0.4) * 0.02 + boe * 0.02) * dt;
          teil.y += Math.cos(teil.phase * 1.7 + t * 0.3) * 0.015 * dt;
          break;
        default:
          break;
      }
      if (this.art === 'schnee' || this.art === 'regen') {
        if (teil.y > 1.05) {
          teil.y = -0.05;
          teil.x = this.rng();
        }
        if (teil.x > 1.05) teil.x -= 1.1;
        else if (teil.x < -0.05) teil.x += 1.1;
      }
    }
  }

  male(b: Bild, wahl: FeldWahl): void {
    const { g, w, h, u, t } = b;
    const anzahl = Math.round(this.teile.length * grenze(wahl.dichte));
    if (this.art === 'schnee') {
      // Drei Tiefen, je ein Zug: fern klein und blass, nah gross und weich.
      for (let lage = 0; lage < 3; lage += 1) {
        g.fillStyle = `rgba(255,255,255,${0.35 + lage * 0.25})`;
        g.beginPath();
        for (let i = 0; i < anzahl; i += 1) {
          const teil = this.teile[i];
          if (Math.min(2, Math.floor(((teil.z - 0.15) / 0.85) * 3)) !== lage) continue;
          const r = (0.7 + teil.z * 2.6) * u;
          const x = teil.x * w;
          const y = teil.y * h;
          g.moveTo(x + r, y);
          g.arc(x, y, r, 0, 6.283);
        }
        g.fill();
      }
      return;
    }
    if (this.art === 'regen') {
      const boe = wahl.wind * (0.6 + 0.8 * rauschen(t * 0.35));
      g.strokeStyle = 'rgba(190,215,240,0.32)';
      g.lineWidth = Math.max(1, u);
      g.beginPath();
      for (let i = 0; i < anzahl; i += 1) {
        const teil = this.teile[i];
        const lang = (14 + teil.z * 26) * u;
        const x = teil.x * w;
        const y = teil.y * h;
        g.moveTo(x, y);
        g.lineTo(x - boe * lang * 0.35, y - lang);
      }
      g.stroke();
      return;
    }
    if (this.art === 'blasen') {
      g.strokeStyle = 'rgba(200,240,255,0.5)';
      g.lineWidth = Math.max(1, u);
      g.beginPath();
      for (let i = 0; i < anzahl; i += 1) {
        const teil = this.teile[i];
        const r = (1.5 + teil.z * 6) * u;
        const x = teil.x * w;
        const y = teil.y * h;
        g.moveTo(x + r, y);
        g.arc(x, y, r, 0, 6.283);
      }
      g.stroke();
      // Der Glanzpunkt macht aus einem Kreis eine Blase.
      g.fillStyle = 'rgba(255,255,255,0.55)';
      g.beginPath();
      for (let i = 0; i < anzahl; i += 1) {
        const teil = this.teile[i];
        const r = (1.5 + teil.z * 6) * u;
        g.rect(teil.x * w - r * 0.45, teil.y * h - r * 0.5, r * 0.3, r * 0.3);
      }
      g.fill();
      return;
    }
    if (this.art === 'schnuppen') {
      g.lineCap = 'round';
      for (const teil of this.teile) {
        if (teil.alter >= teil.leben) continue;
        const stand = teil.alter / teil.leben;
        const x = teil.x * w;
        const y = teil.y * h;
        const lang = 0.12;
        const verlauf = g.createLinearGradient(x, y, x - teil.vx * lang * w, y - teil.vy * lang * h);
        verlauf.addColorStop(0, `rgba(255,255,255,${0.95 * (1 - stand)})`);
        verlauf.addColorStop(1, 'rgba(255,255,255,0)');
        g.strokeStyle = verlauf;
        g.lineWidth = 2 * u;
        g.beginPath();
        g.moveTo(x, y);
        g.lineTo(x - teil.vx * lang * w, y - teil.vy * lang * h);
        g.stroke();
      }
      return;
    }
    if (this.art === 'funken' || this.art === 'gluehwuermchen') {
      if (!this.stempel) {
        this.stempel = lichtpunkt(32, this.art === 'funken' ? [255, 190, 90] : [210, 255, 120]);
      }
      g.globalCompositeOperation = 'lighter';
      for (let i = 0; i < anzahl; i += 1) {
        const teil = this.teile[i];
        let hell: number;
        let r: number;
        if (this.art === 'funken') {
          const stand = teil.alter / teil.leben;
          hell = (1 - stand) * (0.6 + 0.4 * Math.sin(teil.phase + t * 20));
          r = (2 + teil.z * 3.5) * u * (1 - stand * 0.5);
        } else {
          hell = 0.25 + 0.75 * Math.max(0, Math.sin(teil.phase + t * (0.8 + teil.z)));
          r = (3 + teil.z * 5) * u;
        }
        if (hell <= 0.02) continue;
        g.globalAlpha = grenze(hell);
        g.drawImage(this.stempel, teil.x * w - r, teil.y * h - r, r * 2, r * 2);
      }
      g.globalAlpha = 1;
      g.globalCompositeOperation = 'source-over';
    }
  }
}
