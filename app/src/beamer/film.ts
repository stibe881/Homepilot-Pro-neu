/**
 * Die Filmschicht des Beamer-Ambientes (Punkt 749): eine echte Aufnahme
 * als unterste Ebene, in nahtloser Schleife.
 *
 * Der Anlass: Am ersten Abend am echten Beamer hiess es, die gezeichneten
 * Szenen sähen nicht echt aus. Echt sieht nur aus, was gefilmt ist - also
 * spielt hier ein Video, und die Leinwand darüber trägt nur noch, was
 * dazukommt (Rahmen, Schwarzwert).
 *
 * **Warum eine eigene Ebene und nicht auf die Leinwand gemalt.** Die erste
 * Fassung zeichnete jedes Bild des Videos mit `drawImage` auf die Leinwand.
 * Das kostet den schwachen Rechner im Beamer bei 4K mehr, als er hat, und
 * die Leinwand rechnet zudem kleiner, sobald die Bildrate fällt - das Video
 * wäre unscharf geworden, gerade weil es so gross ist. Als `<video>` unter
 * der Leinwand dekodiert es der Beamer selbst, in voller Auflösung.
 *
 * **Warum zwei Videos.** Eine Schleife erkennt man am Sprung: Die Flamme
 * steht von einem Bild aufs nächste woanders. Darum läuft kurz vor dem Ende
 * ein zweites Exemplar von vorn los und blendet über das erste
 * (`schleifenBlende` in `lib/beamer.ts`). Schafft der Beamer keine zwei
 * Videos zugleich, springt die Schleife wie bisher - sie bleibt nie stehen.
 */
import { filmFehlerText, schleifenBlende } from '../lib/beamer';
import { Youtubeschicht } from './youtube';

/** So viele Sekunden vor dem Ende beginnt das zweite Exemplar zu laden. */
const VORLAUF = 12;

function neuesVideo(): HTMLVideoElement {
  const video = document.createElement('video');
  video.playsInline = true;
  video.preload = 'auto';
  video.muted = true;
  // Bewusst ohne `crossOrigin`: Mit ihm verlangte der Browser vom fremden
  // Server eine CORS-Freigabe, und eine Aufnahme direkt von einer Adresse
  // bliebe schwarz. Gebraucht würde es nur, um Bildpunkte auszulesen.
  video.style.cssText =
    'position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover;' +
    'background:#000;pointer-events:none;opacity:0;';
  return video;
}

export class Filmschicht {
  private vorn = neuesVideo();
  private hinten = neuesVideo();
  private adresse = '';
  private ton = false;
  private blendet = false;
  /** Der Browser liess den Ton nicht von selbst zu - bis zum Tastendruck. */
  private gesperrt = false;
  /** Wie oft das laufende Video auf Daten warten musste. */
  private stockt = 0;
  private lief = false;

  /** Eine YouTube-Adresse spielt nicht als Datei, sondern im eingebetteten Player. */
  private youtube: Youtubeschicht;
  private aufYoutube = false;
  private dateiKaputt = false;

  /**
   * Dieses Video spielt der Browser nicht. Dann zeichnet die Maschine
   * wieder selbst, statt eine schwarze Wand zu zeigen.
   */
  get kaputt(): boolean {
    return this.aufYoutube ? this.youtube.kaputt : this.dateiKaputt;
  }

  /**
   * Die beiden Videos kommen unter `vor` (die Leinwand) in die Bühne.
   * `melden` erfährt, warum ein Video nicht läuft - und mit leerem Text,
   * dass es läuft.
   */
  constructor(
    buehne: HTMLElement,
    vor: HTMLElement,
    private melden: (fehler: string) => void = () => {}
  ) {
    buehne.insertBefore(this.vorn, vor);
    buehne.insertBefore(this.hinten, vor);
    this.youtube = new Youtubeschicht(buehne, vor, melden);
    for (const video of [this.vorn, this.hinten]) {
      video.addEventListener('error', () => this.gescheitert(video));
      video.addEventListener('playing', () => {
        if (video === this.vorn && this.adresse) {
          this.lief = true;
          this.melden('');
        }
      });
      // «waiting»: Der Puffer ist leer, das Bild steht. Gezählt erst, wenn
      // es einmal lief - das Anlaufen selbst ist kein Stocken.
      video.addEventListener('waiting', () => {
        if (video === this.vorn && this.adresse && this.lief) this.stockt += 1;
      });
    }
  }

  /**
   * Der Browser gibt auf. Vorher blieb die Wand schwarz, und niemand
   * erfuhr warum: Eine Adresse, die auf eine Seite zeigt statt auf die
   * Datei, scheitert erst hier - und sieht für den Browser genauso aus
   * wie ein Format, das er nicht kennt.
   */
  private gescheitert(video: HTMLVideoElement): void {
    // Beim Aufräumen (`ende`) wird die Quelle entfernt; das ist kein Fehler.
    if (!this.adresse || !video.getAttribute('src')) return;
    // Scheitert nur das zweite Exemplar, fehlt bloss die Überblendung.
    if (video !== this.vorn) return;
    this.dateiKaputt = true;
    this.melden(filmFehlerText(video.error?.code));
  }

  /** Eine Aufnahme spielen. Dieselbe noch einmal zu setzen ändert nichts. */
  lade(adresse: string, ton: boolean): void {
    this.ton = ton;
    if (this.youtube.lade(adresse, ton)) {
      // YouTube spielt selbst; die beiden Videos hier bleiben leer.
      if (!this.aufYoutube) this.dateiEnde();
      this.aufYoutube = true;
      return;
    }
    this.aufYoutube = false;
    if (adresse === this.adresse) return;
    this.dateiEnde();
    this.adresse = adresse;
    this.dateiKaputt = false;
    this.stockt = 0;
    this.lief = false;
    // Nur das vordere Video lädt. Die erste Fassung gab beiden sofort die
    // Adresse: Zwei Exemplare eines 4K-Videos luden gleichzeitig, teilten
    // sich die Leitung und hielten zwei Dekoder besetzt - für eine
    // Überblendung, die erst am Ende gebraucht wird. Das zweite bekommt
    // seine Adresse jetzt kurz vorher (`VORLAUF`).
    this.vorn.src = adresse;
    this.vorn.loop = false;
    this.vorn.style.opacity = '1';
    this.vorn.style.zIndex = '1';
    this.hinten.style.zIndex = '2';
    this.spielen(this.vorn);
  }

  /** Nichts mehr zeigen und den Dekoder freigeben. */
  ende(): void {
    this.youtube.ende();
    this.aufYoutube = false;
    this.dateiEnde();
  }

  private dateiEnde(): void {
    this.adresse = '';
    this.blendet = false;
    for (const video of [this.vorn, this.hinten]) {
      video.pause();
      video.style.opacity = '0';
      if (video.getAttribute('src')) {
        video.removeAttribute('src');
        video.load();
      }
    }
  }

  /**
   * Was gerade wirklich spielt - für die Auskunft in der App.
   *
   * Der Anlass: «Die Qualität ist sehr schlecht, obwohl es 4K-Videos sind,
   * und es lädt immer wieder.» Ob das am Video, an der Leitung oder am
   * Rechner im Beamer liegt, sieht man von aussen nicht - hier wird es
   * gemessen: die echte Auflösung, ausgelassene Bilder, wie oft es stockte.
   */
  stand(): Record<string, unknown> | null {
    if (this.aufYoutube) return this.youtube.stand();
    if (!this.adresse) return null;
    const video = this.vorn;
    const guete = video.getVideoPlaybackQuality?.();
    return {
      art: 'datei',
      breit: video.videoWidth,
      hoch: video.videoHeight,
      bilder: guete?.totalVideoFrames ?? 0,
      verloren: guete?.droppedVideoFrames ?? 0,
      stockt: this.stockt,
    };
  }

  /** Ganz weg: beim Abbau der Anzeige. */
  entfernen(): void {
    this.ende();
    this.youtube.entfernen();
    this.vorn.remove();
    this.hinten.remove();
  }

  /** Nach einem Tastendruck darf der Ton, den der Browser gesperrt hatte. */
  wecken(): void {
    this.youtube.wecken();
    if (!this.gesperrt) return;
    this.gesperrt = false;
    this.vorn.muted = !this.ton;
    this.vorn.play().catch(() => {});
  }

  /** Ein Bild weiter: die Schleife führen und die Lautstärke stellen. */
  takt(laut: number): void {
    if (this.aufYoutube) {
      this.youtube.takt(laut);
      return;
    }
    if (!this.adresse || this.dateiKaputt) return;
    const vorn = this.vorn;
    const hinten = this.hinten;
    const stark = Math.max(0, Math.min(1, laut));
    const hoerbar = this.ton && !this.gesperrt;
    vorn.muted = !hoerbar;

    const anteil = schleifenBlende(vorn.currentTime, vorn.duration);
    if (anteil === null) {
      // Zu kurz oder ohne bekannte Länge: einfach von vorn.
      vorn.loop = true;
      vorn.volume = stark;
      return;
    }
    vorn.loop = false;

    if (!this.blendet) {
      vorn.volume = stark;
      if (!hinten.getAttribute('src') && vorn.duration - vorn.currentTime < VORLAUF) {
        hinten.src = this.adresse;
        hinten.loop = false;
        hinten.load();
      }
      if (anteil > 0 && hinten.readyState >= 2) {
        // Das zweite Exemplar läuft von vorn los, unsichtbar über dem ersten.
        this.blendet = true;
        hinten.currentTime = 0;
        hinten.muted = !hoerbar;
        hinten.volume = 0;
        hinten.style.opacity = '0';
        hinten.play().catch(() => {
          this.blendet = false;
        });
      } else if (vorn.ended || anteil >= 1) {
        // Kein zweites Video bereit (der Beamer schafft nur eines): der
        // alte Sprung. Hauptsache, das Bild bleibt nicht stehen.
        vorn.currentTime = 0;
        vorn.play().catch(() => {});
      }
      return;
    }

    hinten.style.opacity = String(anteil);
    hinten.volume = stark * anteil;
    vorn.volume = stark * (1 - anteil);
    if (anteil >= 1 || vorn.ended) {
      // Rollentausch: Das neue ist jetzt das vordere, das alte wartet.
      vorn.pause();
      vorn.style.opacity = '0';
      vorn.style.zIndex = '2';
      hinten.style.opacity = '1';
      hinten.style.zIndex = '1';
      hinten.volume = stark;
      this.vorn = hinten;
      this.hinten = vorn;
      this.blendet = false;
      // Das alte gibt seinen Dekoder frei, bis es wieder gebraucht wird.
      vorn.removeAttribute('src');
      vorn.load();
    }
  }

  private spielen(video: HTMLVideoElement): void {
    video.muted = !this.ton;
    video.play().catch(() => {
      // Mit Ton startet kein Browser von selbst, wenn es ihm niemand
      // erlaubt hat. Dann lieber stumm als gar nicht - der Ton kommt mit
      // dem ersten Tastendruck der Fernbedienung nach.
      if (!video.muted) {
        this.gesperrt = true;
        video.muted = true;
        video.play().catch(() => {});
      }
    });
  }
}
