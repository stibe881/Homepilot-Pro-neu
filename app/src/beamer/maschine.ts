/**
 * Die Zeichenmaschine des Beamer-Ambientes (Punkt 749): eine Leinwand,
 * ein Zustand, sechzig Bilder in der Sekunde.
 *
 * Sie bekommt den Zustand, wie der Hub ihn schickt, und setzt die Ebenen
 * zusammen: Statisches (einmal gemalt), Bewegtes, Partikel, Rahmen, Schein.
 * Was sie nicht kennt, ist das Netz - woher der Zustand kommt, ist Sache
 * der Anzeige (`screens/BeamerDisplay.web.tsx`); dieselbe Maschine zeichnet
 * auch die Vorschau im Reiter.
 *
 * **Sie regelt ihre Schärfe selbst.** Der Rechner im Beamer ist schwach,
 * und ein Bild, das ruckelt, ist schlechter als eines, das etwas weicher
 * ist. Fallen die Bilder unter rund 45 in der Sekunde, zeichnet sie
 * kleiner und lässt den Browser strecken - auf einer Wand aus drei
 * Metern sieht man den Unterschied nicht, das Ruckeln schon.
 */
import { BeamerZustand, RahmenArt, ausblendAnteil, szeneVon } from '../lib/beamer';
import { Filmschicht } from './film';
import { Bild, flaeche, zufall } from './hilfen';
import { FeldWahl, Partikelfeld } from './partikel';
import { rahmenMalen } from './rahmen';
import { Maler, Umwelt, malerBauen } from './szenen';
import { Tonmischer } from './ton';

export interface MaschinenWahl {
  /** Mit Ton? Die Vorschau im Reiter bleibt stumm. */
  ton: boolean;
  /** Höchstens so viele Zeilen - die Vorschau braucht keine 1080. */
  maxZeilen: number;
  /** Für Medien eigener Szenen: wo der Hub ist, und der Schlüssel der Anzeige. */
  medium: (wert: string) => string;
  /**
   * Das Element, in dem die Leinwand liegt. Ist es da, spielen echte
   * Aufnahmen als eigene Ebene **unter** der Leinwand (`film.ts`), und
   * Helligkeit wie Ausblenden gelten für beides zusammen. Ohne Bühne malt
   * die Leinwand ein Video selbst - der alte, teurere Weg.
   */
  buehne?: HTMLElement | null;
  /** Erfährt, warum das Video einer Szene nicht läuft (leer: es läuft). */
  filmMeldung?: (fehler: string) => void;
}

const STUFEN = [1, 0.8, 0.66, 0.5];

export class Maschine {
  private g: CanvasRenderingContext2D;
  private zustand: BeamerZustand | null = null;
  private maler: Maler | null = null;
  private kennung = '';
  private statisch: HTMLCanvasElement | null = null;
  private rahmen: HTMLCanvasElement | null = null;
  private rahmenArt: RahmenArt = 'kein';
  private felder = new Map<string, Partikelfeld>();
  private anfang = 0;
  private letztes = 0;
  private lauf: number | null = null;
  private schwarz = false;
  private stufe = 0;
  private gemessen = 0;
  private bilder = 0;
  private breite = 0;
  private hoehe = 0;
  /** Um wie viel die Uhr des Hubs von der eigenen abweicht (Sekunden). */
  private uhr = 0;
  private ton: Tonmischer | null;
  private umwelt: Umwelt;
  private film: Filmschicht | null;
  /** Worauf Helligkeit und Ausblenden wirken: Bühne oder Leinwand. */
  private flaeche: HTMLElement;
  /** Das Video lief nicht, und die gezeichnete Fassung ist eingesprungen. */
  private ersatz = false;

  constructor(
    private canvas: HTMLCanvasElement,
    private wahl: MaschinenWahl
  ) {
    // Durchsichtig nur mit Bühne: Dann liegt das Video darunter und muss
    // durch die Leinwand scheinen. Sonst bleibt sie deckend - das spart dem
    // Browser das Mischen.
    const g = canvas.getContext('2d', { alpha: !!wahl.buehne });
    if (!g) throw new Error('Dieser Browser zeichnet nicht (kein Canvas).');
    this.g = g;
    this.ton = wahl.ton ? new Tonmischer() : null;
    this.film = wahl.buehne ? new Filmschicht(wahl.buehne, canvas, wahl.filmMeldung) : null;
    this.flaeche = wahl.buehne ?? canvas;
    this.umwelt = {
      melden: (art, staerke) => {
        if (art === 'donner') this.ton?.donner(staerke);
      },
      spektrum: () => this.ton?.spektrum() ?? null,
      medium: wahl.medium,
      film: !!this.film,
    };
  }

  /** Den neuen Zustand übernehmen. `null` oder «nicht aktiv» heisst Schwarz. */
  setze(zustand: BeamerZustand | null): void {
    if (zustand) this.uhr = zustand.jetzt - Date.now() / 1000;
    this.zustand = zustand;
    const aktiv = !!zustand?.aktiv;
    const kennung = aktiv ? `${zustand.szene}|${JSON.stringify(zustand.eigene ?? null)}` : '';
    if (kennung !== this.kennung) {
      this.maler?.ende?.();
      this.kennung = kennung;
      this.maler = aktiv ? malerBauen(zustand.szene, zustand.eigene, this.umwelt) : null;
      this.statisch = null;
      this.rahmen = null;
      this.ersatz = false;
      this.felder.clear();
      this.anfang = performance.now();
      this.stufe = 0;
      this.bilder = 0;
      this.gemessen = 0;
      if (aktiv && this.ton) this.ton.starten();
    }
    // Die Aufnahme: bei jedem Zustand neu gesetzt, weil der Schalter für
    // ihren Ton sich ändern kann, ohne dass die Szene wechselt.
    const video = aktiv ? this.gemeint(zustand) : null;
    if (video) this.film?.lade(this.wahl.medium(video.wert), this.wahl.ton && !!video.ton);
    else this.film?.ende();
    this.schwarz = false;
  }

  /** Die Leinwand zeigen oder ganz wegnehmen (nur bei Änderung angefasst). */
  private sichtbar(an: boolean): void {
    const wert = an ? 'visible' : 'hidden';
    if (this.canvas.style.visibility !== wert) this.canvas.style.visibility = wert;
  }

  /**
   * Das Video, das die Szene meint - ob es läuft oder nicht. Danach wird
   * geladen: Fragte das Laden stattdessen «läuft es?», würfe ein Video,
   * das nicht spielt, sich bei jedem neuen Zustand selbst hinaus und
   * gleich wieder herein.
   */
  private gemeint(z: BeamerZustand | null): { wert: string; ton?: boolean } | null {
    const hintergrund = z?.eigene?.hintergrund;
    return this.film && hintergrund?.art === 'video' ? hintergrund : null;
  }

  /** Das Video, das unter der Leinwand wirklich spielt - oder null. */
  private aufnahme(z: BeamerZustand | null): { wert: string; ton?: boolean } | null {
    return this.film?.kaputt ? null : this.gemeint(z);
  }

  /** Was die Anzeige gerade leistet: Schärfe der Leinwand und das Video darunter. */
  stand(): { schaerfe: number; film: Record<string, unknown> | null } {
    return { schaerfe: STUFEN[this.stufe], film: this.film?.stand() ?? null };
  }

  /** Nach einem Tastendruck: Ton freigeben (Browser verlangen das). */
  wecken(): void {
    this.ton?.wecken();
    this.film?.wecken();
  }

  start(): void {
    if (this.lauf !== null) return;
    this.letztes = performance.now();
    const bild = (jetzt: number) => {
      this.lauf = requestAnimationFrame(bild);
      this.zeichne(jetzt);
    };
    this.lauf = requestAnimationFrame(bild);
  }

  stop(): void {
    if (this.lauf !== null) cancelAnimationFrame(this.lauf);
    this.lauf = null;
    this.maler?.ende?.();
    this.maler = null;
    this.kennung = '';
    this.ton?.stoppen();
    this.film?.entfernen();
  }

  private masse(): boolean {
    const kiste = this.canvas.getBoundingClientRect();
    if (kiste.width < 2 || kiste.height < 2) return false;
    const zeilen = Math.min(this.wahl.maxZeilen, kiste.height * (window.devicePixelRatio || 1));
    const hoehe = Math.max(90, Math.round(zeilen * STUFEN[this.stufe]));
    const breite = Math.round((hoehe * kiste.width) / kiste.height);
    if (breite !== this.breite || hoehe !== this.hoehe) {
      this.breite = breite;
      this.hoehe = hoehe;
      this.canvas.width = breite;
      this.canvas.height = hoehe;
      this.statisch = null;
      this.rahmen = null;
    }
    return true;
  }

  private zeichne(jetzt: number): void {
    const z = this.zustand;
    const g = this.g;
    if (!this.masse()) return;
    const w = this.breite;
    const h = this.hoehe;
    // Ein Tab im Hintergrund holt nichts nach: höchstens ein Zehntel pro Bild.
    const dt = Math.min(0.1, (jetzt - this.letztes) / 1000);
    this.letztes = jetzt;

    if (z?.kalibrieren) {
      this.sichtbar(true);
      this.flaeche.style.opacity = '1';
      this.testbild(w, h);
      this.schwarz = false;
      return;
    }
    if (!z?.aktiv || !this.maler) {
      // Nichts läuft: reines Schwarz, einmal gemalt - und dann Ruhe.
      if (!this.schwarz) {
        this.sichtbar(true);
        g.globalCompositeOperation = 'source-over';
        g.globalAlpha = 1;
        g.fillStyle = '#000000';
        g.fillRect(0, 0, w, h);
        this.flaeche.style.opacity = '1';
        this.ton?.setze({ laut: 0, wind: 0, feuer: 0, regen: 0, wasser: 0, meer: 0 }, 0);
        this.schwarz = true;
      }
      return;
    }

    // Spielt der Browser das Video nicht, springt die gezeichnete Fassung
    // ein - wo es eine gibt. Eine schwarze Wand mit «Läuft» in der App war
    // das, was vorher geschah.
    if (this.film?.kaputt && !this.ersatz) {
      this.ersatz = true;
      if (szeneVon(z.szene)) {
        this.maler.ende?.();
        this.maler = malerBauen(z.szene, null, this.umwelt);
        this.statisch = null;
        this.felder.clear();
      }
    }
    const maler = this.maler;
    if (!maler) return;
    const bild: Bild = {
      g,
      w,
      h,
      // Nie negativ: Der Zeitstempel des ersten Bildes liegt vor dem
      // Augenblick, in dem die Szene gesetzt wurde. Mit t < 0 rechnete der
      // Regenwald einen Wellenring mit negativem Radius, und der Browser
      // warf das Bild weg.
      t: Math.max(0, jetzt - this.anfang) / 1000,
      dt,
      p: (name, standard = 0.5) => {
        const wert = z.parameter[name];
        return typeof wert === 'number' ? wert : standard;
      },
      u: h / 720,
    };

    // Läuft eine echte Aufnahme, liegt sie unter der Leinwand: Dann wird
    // hier nichts gemalt, sondern freigeräumt, damit sie durchscheint.
    const filmt = this.aufnahme(z) !== null;
    const wahlen: FeldWahl[] = maler.felder?.(bild) ?? [];
    const art: RahmenArt = z.rahmen ? (z.eigene?.rahmen ?? szeneVon(z.szene)?.rahmen ?? 'kein') : 'kein';
    // Ein Video ohne Rahmen, Partikel und Schwarzwert braucht die Leinwand
    // gar nicht. Dann verschwindet sie ganz: Eine durchsichtige Fläche über
    // dem Video zwingt den Beamer, beides sechzigmal in der Sekunde
    // miteinander zu verrechnen, statt das Video auf dem kurzen Weg zu
    // zeigen. Auf seinem schwachen Rechner kann das Bilder kosten - der
    // Anlass war «die Qualität ist sehr schlecht, obwohl es 4K-Videos
    // sind». Gemessen ist der Gewinn am Beamer nicht; geschadet hat das
    // Weglassen im Browser nichts, und die Auskunft der Anzeige zeigt es.
    const nurFilm =
      filmt &&
      art === 'kein' &&
      wahlen.every((wahl) => wahl.art === 'kein') &&
      !maler.davor &&
      !maler.schein &&
      z.schwarzwert <= 0.004;
    this.sichtbar(!nurFilm);
    if (!nurFilm) {
      g.globalCompositeOperation = 'source-over';
      g.globalAlpha = 1;
      if (filmt) {
        g.clearRect(0, 0, w, h);
      } else {
        if (!this.statisch) {
          const [flaecheStatisch, gs] = flaeche(w, h);
          gs.fillStyle = '#000';
          gs.fillRect(0, 0, w, h);
          maler.statisch?.({ ...bild, g: gs });
          this.statisch = flaecheStatisch;
        }
        g.drawImage(this.statisch, 0, 0);
        g.save();
        maler.bewegt?.(bild);
        g.restore();
      }

      wahlen.forEach((wahl, i) => {
        if (wahl.art === 'kein') return;
        const schluessel = `${wahl.art}:${i}`;
        let feld = this.felder.get(schluessel);
        if (!feld) {
          feld = new Partikelfeld(wahl.art, zufall(900 + i * 31));
          this.felder.set(schluessel, feld);
        }
        feld.schritt(bild, wahl);
        g.save();
        feld.male(bild, wahl);
        g.restore();
      });

      if (maler.davor) {
        g.save();
        maler.davor(bild);
        g.restore();
      }

      if (art !== this.rahmenArt || (art !== 'kein' && !this.rahmen)) {
        this.rahmenArt = art;
        this.rahmen = rahmenMalen(art, w, h);
      }
      if (this.rahmen) g.drawImage(this.rahmen, 0, 0);
      if (maler.schein) {
        g.save();
        maler.schein(bild);
        g.restore();
      }

      // Der Schwarzwert: ein Hauch Grau über allem. Ein Beamer macht aus
      // tiefem Schwarz gern ein Flimmern; leicht angehoben steht es ruhig.
      if (z.schwarzwert > 0.004) {
        if (filmt) {
          // Über dem Video kann die Leinwand nichts dazuzählen - «lighter»
          // auf durchsichtigem Grund ergäbe eine deckende graue Fläche.
          // Ein Schleier aus Weiss hebt das Schwarz um denselben Betrag.
          g.fillStyle = `rgba(255,255,255,${(z.schwarzwert * 90) / 255})`;
          g.fillRect(0, 0, w, h);
        } else {
          g.globalCompositeOperation = 'lighter';
          const grau = Math.round(z.schwarzwert * 90);
          g.fillStyle = `rgb(${grau},${grau},${grau})`;
          g.fillRect(0, 0, w, h);
          g.globalCompositeOperation = 'source-over';
        }
      }

    }

    // Helligkeit und Ausblenden über die Deckkraft der Leinwand - das
    // rechnet die Grafikkarte, nicht jedes Bild von Hand.
    const ausblenden = ausblendAnteil(Date.now() / 1000 + this.uhr, z.ausblenden);
    this.flaeche.style.opacity = String(Math.max(0, Math.min(1, z.helligkeit * ausblenden)));
    if (this.bilder % 8 === 0) this.ton?.setze(z.ton, ausblenden);
    if (filmt) this.film?.takt(z.ton.laut * ausblenden);

    // Die Schärfe nachregeln: zwei Sekunden messen, dann entscheiden.
    this.bilder += 1;
    this.gemessen += dt;
    if (this.bilder >= 120) {
      const schnitt = this.gemessen / this.bilder;
      // Ohne Leinwand gibt es nichts kleiner zu rechnen - ein langsames
      // Video würde sonst dem Rahmen angelastet, der später dazukommt.
      if (!nurFilm && schnitt > 1 / 45 && this.stufe < STUFEN.length - 1) this.stufe += 1;
      this.bilder = 0;
      this.gemessen = 0;
    }
  }

  /** Das Testbild der Kalibrierung: Rand, Gitter, Kreis, nummerierte Ecken. */
  private testbild(w: number, h: number): void {
    const g = this.g;
    g.globalCompositeOperation = 'source-over';
    g.globalAlpha = 1;
    g.fillStyle = '#000';
    g.fillRect(0, 0, w, h);
    g.strokeStyle = 'rgba(255,255,255,0.35)';
    g.lineWidth = Math.max(1, h / 720);
    g.beginPath();
    for (let i = 1; i < 10; i += 1) {
      g.moveTo((w * i) / 10, 0);
      g.lineTo((w * i) / 10, h);
      g.moveTo(0, (h * i) / 10);
      g.lineTo(w, (h * i) / 10);
    }
    g.stroke();
    g.strokeStyle = '#ffffff';
    g.lineWidth = Math.max(2, h / 240);
    g.strokeRect(g.lineWidth / 2, g.lineWidth / 2, w - g.lineWidth, h - g.lineWidth);
    g.beginPath();
    g.moveTo(0, 0);
    g.lineTo(w, h);
    g.moveTo(w, 0);
    g.lineTo(0, h);
    g.moveTo(w / 2 + h * 0.3, h / 2);
    g.arc(w / 2, h / 2, h * 0.3, 0, 6.283);
    g.stroke();
    const ecke = h * 0.09;
    const farben = ['#ff5a5a', '#5aff7a', '#5aa0ff', '#ffd95a'];
    const orte: [number, number][] = [[0, 0], [w - ecke, 0], [w - ecke, h - ecke], [0, h - ecke]];
    g.font = `bold ${Math.round(ecke * 0.6)}px sans-serif`;
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    orte.forEach(([x, y], i) => {
      g.fillStyle = farben[i];
      g.fillRect(x, y, ecke, ecke);
      g.fillStyle = '#000';
      g.fillText(String(i + 1), x + ecke / 2, y + ecke / 2);
    });
  }
}
