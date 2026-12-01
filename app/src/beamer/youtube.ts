/**
 * YouTube als unterste Ebene des Beamer-Ambientes (Punkt 749).
 *
 * Die langen Stimmungsvideos liegen fast alle bei YouTube, und von dort
 * lässt sich nichts herunterladen - es gibt keine Datei, und YouTube
 * erlaubt es nicht. Der erste Versuch, eine YouTube-Adresse einzutragen,
 * endete mit einem Speichern-Knopf, der scheinbar nichts tat. Erlaubt und
 * möglich ist der eingebettete Player: Er liegt hier wie ein Video unter
 * der Leinwand, Rahmen und Partikel bleiben darüber.
 *
 * Was das kostet, verglichen mit einer geladenen Datei: Der Beamer braucht
 * Internet, YouTube kann Werbung davorsetzen und blendet am Anfang kurz
 * den Titel ein, und manche Videos erlauben das Einbetten nicht - das
 * meldet der Player, und die Anzeige gibt es an den Hub weiter.
 *
 * Gesprochen wird mit dem Player über `postMessage` - das Protokoll, das
 * auch YouTubes eigenes Skript benutzt. So muss die Anzeige kein fremdes
 * Skript laden, nur den Rahmen selbst.
 */
import { youtubeEinbettung, youtubeFehlerText, youtubeKennung } from '../lib/beamer';

const HERKUNFT = /^https:\/\/www\.youtube(-nocookie)?\.com$/;
/** Der Player meldet seinen Zustand als Zahl: 1 läuft, 2 hält an, 3 lädt nach. */
const LAEUFT = 1;
const PAUSE = 2;
const PUFFERT = 3;

export class Youtubeschicht {
  private rahmen: HTMLIFrameElement | null = null;
  private kennung = '';
  private ton = false;
  private laut = -1;
  /** Der Browser hielt das Video an, als der Ton kam - bis zum Tastendruck stumm. */
  private gesperrt = false;
  private tonSeit = 0;
  /** Die Güte, die YouTube gerade liefert («hd1080», «large» …). */
  private guete = '';
  private moeglich: string[] = [];
  /** Wie oft der Player nachladen musste, nachdem er einmal lief. */
  private stockt = 0;
  private lief = false;
  kaputt = false;

  constructor(
    private buehne: HTMLElement,
    private vor: HTMLElement,
    private melden: (fehler: string) => void = () => {}
  ) {
    window.addEventListener('message', this.hoeren);
  }

  /** Spielt dieses Video (true) - oder ist die Adresse gar keine von YouTube (false)? */
  lade(adresse: string, ton: boolean): boolean {
    const kennung = youtubeKennung(adresse);
    if (!kennung) {
      this.ende();
      return false;
    }
    this.ton = ton;
    if (kennung === this.kennung) return true;
    this.ende();
    this.kennung = kennung;
    this.kaputt = false;
    this.gesperrt = false;
    this.laut = -1;
    this.guete = '';
    this.moeglich = [];
    this.stockt = 0;
    this.lief = false;
    const rahmen = document.createElement('iframe');
    rahmen.src = youtubeEinbettung(kennung, window.location.origin);
    rahmen.allow = 'autoplay; encrypted-media';
    // Ohne Herkunft im Referer verweigert YouTube den Player («Fehler 153»).
    rahmen.referrerPolicy = 'strict-origin-when-cross-origin';
    rahmen.title = 'YouTube';
    // Etwas über den Rand hinaus: So liegen Titelzeile und Logo, die
    // YouTube am Anfang einblendet, grösstenteils ausserhalb des Bildes.
    rahmen.style.cssText =
      'position:absolute;left:-4%;top:-8%;width:108%;height:116%;border:0;' +
      'background:#000;pointer-events:none;z-index:1;';
    rahmen.addEventListener('load', () => this.sagen({ event: 'listening', id: 1, channel: 'widget' }));
    this.buehne.insertBefore(rahmen, this.vor);
    this.rahmen = rahmen;
    return true;
  }

  ende(): void {
    this.kennung = '';
    this.rahmen?.remove();
    this.rahmen = null;
  }

  entfernen(): void {
    this.ende();
    window.removeEventListener('message', this.hoeren);
  }

  /** Was YouTube gerade liefert - für die Auskunft in der App. */
  stand(): Record<string, unknown> | null {
    if (!this.rahmen) return null;
    return { art: 'youtube', guete: this.guete, moeglich: this.moeglich.slice(0, 8), stockt: this.stockt };
  }

  /** Nach einem Tastendruck darf der Ton, den der Browser verweigert hatte. */
  wecken(): void {
    if (!this.gesperrt) return;
    this.gesperrt = false;
    this.laut = -1;
  }

  /** Ein Bild weiter: Lautstärke und Stummschaltung nachführen. */
  takt(laut: number): void {
    if (!this.rahmen || this.kaputt) return;
    const ziel = this.ton && !this.gesperrt ? Math.round(Math.max(0, Math.min(1, laut)) * 100) : 0;
    if (ziel === this.laut) return;
    const vorher = this.laut;
    this.laut = ziel;
    if (ziel > 0) {
      if (vorher <= 0) {
        this.befehl('unMute');
        this.tonSeit = performance.now();
      }
      this.befehl('setVolume', [ziel]);
    } else {
      this.befehl('mute');
    }
  }

  private befehl(func: string, args: unknown[] = []): void {
    this.sagen({ event: 'command', func, args });
  }

  private sagen(nachricht: Record<string, unknown>): void {
    this.rahmen?.contentWindow?.postMessage(JSON.stringify(nachricht), '*');
  }

  private hoeren = (ereignis: MessageEvent): void => {
    if (!this.rahmen || ereignis.source !== this.rahmen.contentWindow || !HERKUNFT.test(ereignis.origin)) return;
    let daten: { event?: string; info?: unknown };
    try {
      daten = typeof ereignis.data === 'string' ? JSON.parse(ereignis.data) : ereignis.data;
    } catch {
      return;
    }
    if (daten?.event === 'onReady') {
      // Zustand und Fehler meldet der Player nur, wenn man sie bestellt -
      // ohne das blieb ein Video, das sich nicht einbetten lässt, stumm
      // schwarz, und der Hub erfuhr nichts.
      this.befehl('addEventListener', ['onStateChange']);
      this.befehl('addEventListener', ['onError']);
      // Ein Beamer mit 1080 Zeilen braucht nicht mehr - und an 4K
      // verschluckt sich sein Rechner. Ob YouTube den Wunsch beachtet,
      // ist nicht zugesagt; die gelieferte Güte steht in der Auskunft.
      this.befehl('setPlaybackQualityRange', ['hd1080', 'hd1080']);
      // Für den Fall, dass der Browser nicht von selbst losspielt.
      this.befehl('playVideo');
    } else if (daten?.event === 'onError') {
      this.kaputt = true;
      this.melden(youtubeFehlerText(typeof daten.info === 'number' ? daten.info : null));
    } else if (daten?.event === 'infoDelivery' && daten.info && typeof daten.info === 'object') {
      // Der Player erzählt laufend von sich; hier interessiert, was er liefert.
      const info = daten.info as { playbackQuality?: unknown; availableQualityLevels?: unknown };
      if (typeof info.playbackQuality === 'string') this.guete = info.playbackQuality;
      if (Array.isArray(info.availableQualityLevels)) {
        this.moeglich = info.availableQualityLevels.filter((g): g is string => typeof g === 'string');
      }
    } else if (daten?.event === 'onStateChange') {
      if (daten.info === LAEUFT) {
        this.lief = true;
        this.melden('');
      } else if (daten.info === PUFFERT && this.lief) {
        this.stockt += 1;
      } else if (daten.info === PAUSE && this.laut > 0 && performance.now() - this.tonSeit < 3000) {
        // Der Browser hat das Video angehalten, weil es ohne Erlaubnis
        // Ton machen wollte. Lieber stumm weiter als stehen bleiben - der
        // Ton kommt mit dem ersten Tastendruck der Fernbedienung.
        this.gesperrt = true;
        this.laut = 0;
        this.befehl('mute');
        this.befehl('playVideo');
      }
    }
  };
}
