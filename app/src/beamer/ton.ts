/**
 * Der Ton des Beamer-Ambientes: fünf Spuren, alle aus Rauschen gebaut
 * (Punkt 749).
 *
 * Wie die Bilder ist auch der Ton erzeugt und nicht geladen: Wind, Feuer,
 * Regen, Unterwasser und Brandung sind gefiltertes Rauschen mit langsamen
 * Schwankungen darüber. Das klingt nach weniger, als es ist - Wind *ist*
 * Rauschen, das atmet -, und es braucht keine Tondateien, kein Internet
 * und keine Naht, an der eine Schleife von vorn beginnt.
 *
 * **Browser spielen keinen Ton, bevor jemand etwas gedrückt hat.** Auf dem
 * Beamer heisst das: einmal eine Taste der Fernbedienung, oder im
 * Kiosk-Browser «Autoplay» erlauben (docs/beamer.md). Bis dahin bleibt es
 * still, das Bild läuft trotzdem.
 */
import type { Tonspur } from '../lib/beamer';

type Lautstaerken = Record<Tonspur | 'laut', number>;

export class Tonmischer {
  private ctx: AudioContext | null = null;
  private gesamt: GainNode | null = null;
  private spuren: Partial<Record<Tonspur, GainNode>> = {};
  private weiss: AudioBuffer | null = null;
  private braun: AudioBuffer | null = null;
  private takt: ReturnType<typeof setInterval> | null = null;
  private pegel: Lautstaerken = { laut: 0, wind: 0, feuer: 0, regen: 0, wasser: 0, meer: 0 };
  private analyse: AnalyserNode | null = null;
  private mikrofon: MediaStream | null = null;
  private mikrofonGefragt = false;
  private baender: Uint8Array | null = null;
  private werte: Float32Array | null = null;

  /** Den Ton aufbauen. Scheitert still, wo es keinen gibt. */
  starten(): void {
    if (this.ctx) return;
    const Klasse =
      window.AudioContext ??
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!Klasse) return;
    try {
      this.ctx = new Klasse();
    } catch {
      return;
    }
    const ctx = this.ctx;
    this.gesamt = ctx.createGain();
    this.gesamt.gain.value = 0;
    this.gesamt.connect(ctx.destination);
    this.weiss = this.rauschen(false);
    this.braun = this.rauschen(true);

    // Wind: tiefes Rauschen durch ein Band, dessen Mitte langsam wandert.
    const wind = this.quelle(this.braun);
    const windBand = ctx.createBiquadFilter();
    windBand.type = 'bandpass';
    windBand.frequency.value = 420;
    windBand.Q.value = 0.7;
    this.schwanken(windBand.frequency, 0.07, 260);
    wind.connect(windBand);
    this.spur('wind', windBand, 2.4, 0.11, 0.5);

    // Feuer: ein dunkles Brausen; das Knistern kommt im Takt dazu.
    const feuer = this.quelle(this.braun);
    const feuerTief = ctx.createBiquadFilter();
    feuerTief.type = 'lowpass';
    feuerTief.frequency.value = 700;
    feuer.connect(feuerTief);
    this.spur('feuer', feuerTief, 1.6, 0.9, 0.2);

    // Regen: helles Rauschen, oben und unten beschnitten.
    const regen = this.quelle(this.weiss);
    const regenHoch = ctx.createBiquadFilter();
    regenHoch.type = 'highpass';
    regenHoch.frequency.value = 1400;
    const regenTief = ctx.createBiquadFilter();
    regenTief.type = 'lowpass';
    regenTief.frequency.value = 8500;
    regen.connect(regenHoch);
    regenHoch.connect(regenTief);
    this.spur('regen', regenTief, 0.5, 0.25, 0.12);

    // Unterwasser: fast nur Tiefe, dumpf und nah.
    const wasser = this.quelle(this.braun);
    const wasserTief = ctx.createBiquadFilter();
    wasserTief.type = 'lowpass';
    wasserTief.frequency.value = 240;
    wasser.connect(wasserTief);
    this.spur('wasser', wasserTief, 3.2, 0.13, 0.3);

    // Brandung: Rauschen, das alle paar Sekunden an- und abschwillt.
    const meer = this.quelle(this.weiss);
    const meerTief = ctx.createBiquadFilter();
    meerTief.type = 'lowpass';
    meerTief.frequency.value = 900;
    this.schwanken(meerTief.frequency, 0.09, 500);
    meer.connect(meerTief);
    this.spur('meer', meerTief, 0.9, 0.09, 0.75);

    this.takt = setInterval(() => this.kleinigkeiten(), 70);
  }

  private rauschen(braun: boolean): AudioBuffer {
    const ctx = this.ctx as AudioContext;
    const puffer = ctx.createBuffer(1, ctx.sampleRate * 4, ctx.sampleRate);
    const daten = puffer.getChannelData(0);
    let letzter = 0;
    for (let i = 0; i < daten.length; i += 1) {
      const zufall = Math.random() * 2 - 1;
      if (braun) {
        // Braunes Rauschen: jeder Wert hängt am vorigen - das nimmt die Schärfe.
        letzter = (letzter + 0.02 * zufall) / 1.02;
        daten[i] = letzter * 3.5;
      } else {
        daten[i] = zufall;
      }
    }
    return puffer;
  }

  private quelle(puffer: AudioBuffer): AudioBufferSourceNode {
    const ctx = this.ctx as AudioContext;
    const quelle = ctx.createBufferSource();
    quelle.buffer = puffer;
    quelle.loop = true;
    quelle.start();
    return quelle;
  }

  /** Einen Wert langsam schwanken lassen (Böen, Wellen). */
  private schwanken(ziel: AudioParam, hertz: number, hub: number): void {
    const ctx = this.ctx as AudioContext;
    const welle = ctx.createOscillator();
    welle.frequency.value = hertz;
    const tiefe = ctx.createGain();
    tiefe.gain.value = hub;
    welle.connect(tiefe);
    tiefe.connect(ziel);
    welle.start();
  }

  /** Eine Spur anschliessen: Grundpegel, und wie stark sie atmet. */
  private spur(name: Tonspur, quelle: AudioNode, pegel: number, hertz: number, atmen: number): void {
    const ctx = this.ctx as AudioContext;
    const grund = ctx.createGain();
    grund.gain.value = pegel;
    this.schwanken(grund.gain, hertz, pegel * atmen);
    const regler = ctx.createGain();
    regler.gain.value = 0;
    quelle.connect(grund);
    grund.connect(regler);
    regler.connect(this.gesamt as GainNode);
    this.spuren[name] = regler;
  }

  /** Was nicht rauscht: das Knistern im Feuer, die Blasen unter Wasser. */
  private kleinigkeiten(): void {
    const ctx = this.ctx;
    if (!ctx || ctx.state !== 'running') return;
    const laut = this.pegel.laut;
    if (this.pegel.feuer * laut > 0.02 && Math.random() < 0.35) {
      const knack = ctx.createBufferSource();
      knack.buffer = this.weiss;
      const hoch = ctx.createBiquadFilter();
      hoch.type = 'highpass';
      hoch.frequency.value = 1200 + Math.random() * 2500;
      const huelle = ctx.createGain();
      const jetzt = ctx.currentTime;
      const staerke = (0.15 + Math.random() * 0.6) * this.pegel.feuer;
      huelle.gain.setValueAtTime(staerke, jetzt);
      huelle.gain.exponentialRampToValueAtTime(0.001, jetzt + 0.02 + Math.random() * 0.05);
      knack.connect(hoch);
      hoch.connect(huelle);
      huelle.connect(this.gesamt as GainNode);
      knack.start(jetzt, Math.random() * 3, 0.1);
    }
    if (this.pegel.wasser * laut > 0.02 && Math.random() < 0.06) {
      const blase = ctx.createOscillator();
      const huelle = ctx.createGain();
      const jetzt = ctx.currentTime;
      const tief = 240 + Math.random() * 300;
      blase.frequency.setValueAtTime(tief, jetzt);
      blase.frequency.exponentialRampToValueAtTime(tief * 2.6, jetzt + 0.09);
      huelle.gain.setValueAtTime(0.12 * this.pegel.wasser, jetzt);
      huelle.gain.exponentialRampToValueAtTime(0.001, jetzt + 0.11);
      blase.connect(huelle);
      huelle.connect(this.gesamt as GainNode);
      blase.start(jetzt);
      blase.stop(jetzt + 0.12);
    }
  }

  /** Die Lautstärken setzen. `faktor` ist das Ausblenden (1…0). */
  setze(ton: Lautstaerken, faktor: number): void {
    this.pegel = ton;
    const ctx = this.ctx;
    if (!ctx || !this.gesamt) return;
    const jetzt = ctx.currentTime;
    this.gesamt.gain.setTargetAtTime(Math.max(0, ton.laut * faktor), jetzt, 0.25);
    (Object.keys(this.spuren) as Tonspur[]).forEach((name) => {
      this.spuren[name]?.gain.setTargetAtTime(Math.max(0, ton[name] ?? 0), jetzt, 0.4);
    });
  }

  /** Nach dem ersten Tastendruck: den Ton freigeben. */
  wecken(): void {
    if (this.ctx && this.ctx.state === 'suspended') this.ctx.resume().catch(() => {});
  }

  /** Ferner Donner: ein tiefes Grollen, das eine Weile nachrollt. */
  donner(staerke: number): void {
    const ctx = this.ctx;
    if (!ctx || ctx.state !== 'running' || !this.braun) return;
    const quelle = ctx.createBufferSource();
    quelle.buffer = this.braun;
    const tief = ctx.createBiquadFilter();
    tief.type = 'lowpass';
    tief.frequency.value = 140;
    const huelle = ctx.createGain();
    // Das Gewitter ist weit weg: Der Schall braucht ein, zwei Sekunden.
    const start = ctx.currentTime + 0.8 + Math.random() * 1.6;
    huelle.gain.setValueAtTime(0.0001, start);
    huelle.gain.exponentialRampToValueAtTime(5 * staerke, start + 0.25);
    huelle.gain.exponentialRampToValueAtTime(0.001, start + 4.5);
    quelle.connect(tief);
    tief.connect(huelle);
    huelle.connect(this.gesamt as GainNode);
    quelle.start(start, Math.random() * 2, 5);
  }

  /** Das Spektrum des Mikrofons (0…1 je Band) - null, solange es keines gibt.
   *
   *  Ein Mikrofon gibt der Browser nur einer sicheren Seite (https oder
   *  localhost). Der Hub im Heimnetz ist das meist nicht; dann tanzt der
   *  Visualizer zu seinem eigenen Takt. */
  spektrum(): Float32Array | null {
    if (!this.mikrofonGefragt) {
      this.mikrofonGefragt = true;
      const medien = navigator.mediaDevices;
      if (this.ctx && medien?.getUserMedia) {
        medien
          .getUserMedia({ audio: true })
          .then((strom) => {
            if (!this.ctx) return;
            this.mikrofon = strom;
            this.analyse = this.ctx.createAnalyser();
            this.analyse.fftSize = 256;
            this.analyse.smoothingTimeConstant = 0.6;
            this.ctx.createMediaStreamSource(strom).connect(this.analyse);
            this.baender = new Uint8Array(this.analyse.frequencyBinCount);
            this.werte = new Float32Array(this.analyse.frequencyBinCount);
          })
          .catch(() => {});
      }
    }
    if (!this.analyse || !this.baender || !this.werte) return null;
    this.analyse.getByteFrequencyData(this.baender as Uint8Array<ArrayBuffer>);
    for (let i = 0; i < this.baender.length; i += 1) this.werte[i] = this.baender[i] / 255;
    return this.werte;
  }

  stoppen(): void {
    if (this.takt) clearInterval(this.takt);
    this.takt = null;
    this.mikrofon?.getTracks().forEach((spur) => spur.stop());
    this.mikrofon = null;
    this.analyse = null;
    this.ctx?.close().catch(() => {});
    this.ctx = null;
    this.gesamt = null;
    this.spuren = {};
  }
}
