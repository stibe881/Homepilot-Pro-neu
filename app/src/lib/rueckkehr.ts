/**
 * Wann das Wandpanel zur Startseite zurückkehrt (Punkt 582 der Werkbank).
 *
 * Drei Minuten ohne Berührung, dann steht wieder die Startseite - damit
 * im Flur keine offene Einkaufsliste hängen bleibt. Die Regel stand als
 * ein Vergleich im Takt der Startseite; sie steht jetzt hier, weil sie
 * eine Ausnahme bekommen hat: Ein Blatt, das «wach hält» (Kochmodus,
 * laufende Klingel, Grillblatt), setzt die Rückkehr aus. Wer mit Teig
 * an den Händen im Rezept blättert, tippt drei Minuten nichts - und
 * fand dann die Startseite vor, das Rezept weg.
 *
 * «Startseite» heisst dabei: dort, wo dieses Gerät daheim ist. Im
 * Kindermodus ist das die Familie, und mit «Mit dem 3D-Haus öffnen» das
 * 3D-Haus (Punkt 782, `hausHeimat` in lib/haus3d.ts).
 */
import type { Section } from './bereiche';

/** So lange ohne Berührung, dann zurück (Millisekunden). */
export const RUECKKEHR_NACH = 180_000;

/** Ist es Zeit für die Rückkehr? (rein, testbar) */
export function darfZurueck(jetzt: number, letzteBeruehrung: number, haeltWach: boolean): boolean {
  if (haeltWach) return false;
  return jetzt - letzteBeruehrung > RUECKKEHR_NACH;
}

/**
 * Wohin die Rückkehr den Abschnitt wechselt (rein, testbar). `null`
 * heisst: Man steht schon daheim, der Abschnitt bleibt stehen.
 *
 * Eigens gesagt und nicht dem Zufall überlassen, dass ein Wechsel auf
 * denselben Abschnitt nichts tut: Die Rückkehr schlägt alle dreissig
 * Sekunden von neuem, solange niemand tippt. Ist das 3D-Haus die Heimat,
 * steht dort ein Rahmen mit einer ganzen Seite darin - und jeder Wechsel,
 * der den Abschnitt aushängt, lüde sie neu: das Haus neu aufgebaut, der
 * Blickwinkel weg, zweimal in der Minute. Aufgeräumt wird trotzdem (was
 * offen liegt, geht zu); nur der Abschnitt selbst wird nicht angefasst.
 */
export function rueckkehrWechsel(section: Section, heimat: Section): Section | null {
  return section === heimat ? null : heimat;
}
