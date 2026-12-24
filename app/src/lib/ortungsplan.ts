/**
 * Was von der Ortung gerade laufen soll (rein, testbar) - und wie die
 * laufende Aktualisierung eingestellt ist (Punkt 801).
 *
 * Eigene Datei, damit die Regel und ihre Begründung an einer Stelle stehen
 * und ein Test sie festhalten kann, ohne `expo-location` zu laden.
 *
 * Es gibt zwei Dinge, die laufen können:
 *
 *  - **Die Zonenüberwachung.** Das Betriebssystem weckt die App beim
 *    Überschreiten einer Grenze; dazwischen misst niemand. Sie kostet
 *    kaum etwas und ist das erste Netz: Ankunft und Weggehen hängen an ihr.
 *  - **Die laufende Aktualisierung.** Sie meldet auf Bewegung hin die
 *    Position, damit der Hub weiss, wie weit jemand weg ist («Wann ist er
 *    da?», Familienseite). Sie ist der Posten, der die Batterie kostet,
 *    und deshalb der einzige, den man abschalten kann.
 */
import { SCHRITT_METER } from './ortungsschritt';

export interface Ortungsplan {
  /** Läuft die Zonenüberwachung? */
  zonen: boolean;
  /** Läuft die laufende Aktualisierung? */
  laufend: boolean;
}

/**
 * Aus Schalter, Pause und Wahl wird, was gestartet sein muss.
 *
 * `laufend` setzt voraus, dass die Ortung überhaupt läuft: Wer sie
 * ausschaltet oder pausiert, schaltet beides aus - «Pausieren ist
 * Pausieren». Umgekehrt lässt «Laufende Ortung: aus» die Zonen stehen,
 * denn sonst verlöre man die Ankunft gleich mit.
 */
export function ortungsplan(
  aktiv: boolean,
  pausiertBis: number,
  laufend: boolean,
  jetzt: Date
): Ortungsplan {
  const zonen = aktiv && !(pausiertBis > jetzt.getTime());
  return { zonen, laufend: zonen && laufend };
}

/**
 * Die Einstellungen der laufenden Aktualisierung, soweit sie keine
 * Typen von `expo-location` brauchen (Genauigkeit, Aktivitätsart und die
 * Mitteilung auf Android setzt der Aufrufer dazu).
 *
 * **`pausesUpdatesAutomatically: true`.** Mit `false` darf iOS die Sitzung
 * im Stillstand nicht anhalten: Sie bleibt den ganzen Tag offen, auch
 * wenn kein Punkt anfällt, und genau das zeigte die Batterieanzeige - rund
 * zwei Stunden «Hintergrund» für HomePilot bei vier Minuten auf dem
 * Bildschirm. Der Erlaubnistext der App verspricht «im Stillstand misst
 * die App nichts»; mit `true` hält der Code, was der Text sagt. Der Preis:
 * Nach einer Pause setzt iOS die laufende Ortung nicht in jedem Fall
 * sofort fort. Das ist hinnehmbar, weil die Zonenüberwachung daneben
 * weiterläuft und Ankunft und Weggehen unabhängig davon meldet.
 */
export const STANDORT_ABLAUF = {
  distanceInterval: SCHRITT_METER,
  deferredUpdatesInterval: 60000,
  deferredUpdatesDistance: SCHRITT_METER,
  // Der laufende blaue Balken wäre hier eine Warnung ohne Anlass: Die App
  // meldet an den eigenen Hub, nicht an eine Wolke.
  showsBackgroundLocationIndicator: false,
  pausesUpdatesAutomatically: true,
} as const;

/**
 * Der Satz unter dem Schalter «Laufende Ortung» (rein, testbar).
 *
 * Er sagt, was der Schalter bewirkt **und was er kostet** - ein Schalter,
 * der nur «an» und «aus» zeigt, wird nach einer Woche abgeschaltet, weil
 * man nicht weiss, wofür er gut ist, oder gar nie, weil man nicht weiss,
 * was er kostet.
 */
export function laufendHinweis(laufend: boolean): string {
  return laufend
    ? 'Die App meldet deine Position, sobald du dich ein Stück bewegt hast – so kennt der Hub deine Entfernung zuhause. Im Stillstand darf iOS das anhalten. Das kostet Batterie.'
    : 'Gemeldet wird nur noch, wenn du einen Ort betrittst oder verlässt. Das schont die Batterie. Die Entfernung zuhause («Wann ist er da?») fehlt dann zwischen zwei Orten.';
}
