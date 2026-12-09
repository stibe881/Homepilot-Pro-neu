/**
 * Die Reihenfolge der Reiter beim Speichern (Punkt 782, rein, testbar).
 *
 * Die Reihenfolge gehört der Person und gilt auf allen ihren Geräten
 * (hooks/usePrefs.ts, `reiterOrder`). Das Blatt «Reiter ordnen» zeigt aber
 * nur, was auf **diesem** Gerät zu sehen ist - und gab bisher genau diese
 * Liste als die ganze Reihenfolge zurück. Wer am Telefon zwei Reiter
 * umlegte, schrieb damit eine Reihenfolge ohne das 3D-Haus (am Telefon ist
 * es ein Punkt in den Einstellungen, kein Reiter) und löschte die Stelle,
 * die er ihm am iPad gegeben hatte: Dort stand es danach nicht mehr an
 * zweiter Stelle, sondern vor den Einstellungen. Dasselbe gilt für alles,
 * was ein Gerät ausblendet - Kameras ohne Kamera, ein Reiter, den die
 * Person abgeschaltet hat, die Reiter, die Gästen und dem Kindermodus
 * fehlen.
 */

/**
 * Die neu gezogene Reihenfolge, ohne die Stelle der Reiter zu verlieren,
 * die hier nicht zu sehen sind.
 *
 * `gespeichert` ist, was die Person bisher hat (`undefined`: noch nie
 * geordnet), `sichtbarNeu` die Liste, die sie eben gezogen hat. Zurück
 * kommt `sichtbarNeu`, und jede Kennung aus `gespeichert`, die dort fehlt,
 * steht dahinter, wo sie war: **hinter dem Reiter, der ihr in der
 * gespeicherten Reihenfolge am nächsten voranging und hier zu sehen ist** -
 * auch wenn der inzwischen woanders steht. Hatte sie keinen, steht sie
 * vorn. Mehrere unsichtbare hintereinander bleiben in ihrer Reihenfolge.
 *
 * Ohne gespeicherte Reihenfolge gilt die gezogene, wie sie ist - es gibt
 * nichts zu bewahren.
 *
 * Kennungen, die es gar nicht mehr gibt, bleiben in der Liste: Sie
 * schaden nicht (`favoritenOrdnen` übergeht, was es nicht gibt), und dieses
 * Wissen gehört nicht hierher.
 */
export function reiterOrdnungMerken(
  gespeichert: readonly string[] | null | undefined,
  sichtbarNeu: readonly string[]
): string[] {
  const ergebnis = [...sichtbarNeu];
  if (!gespeichert || gespeichert.length === 0) return ergebnis;
  const sichtbar = new Set(sichtbarNeu);
  const gesehen = new Set<string>();
  // Wo wir in der gespeicherten Reihenfolge zuletzt standen: ein Reiter,
  // der hier zu sehen ist, oder der unsichtbare, den wir eben eingesetzt
  // haben. `null`: noch keiner - dann geht es nach vorn.
  let davor: string | null = null;
  for (const kennung of gespeichert) {
    if (gesehen.has(kennung)) continue;
    gesehen.add(kennung);
    if (sichtbar.has(kennung)) {
      davor = kennung;
      continue;
    }
    const stelle = davor === null ? 0 : ergebnis.indexOf(davor) + 1;
    ergebnis.splice(stelle, 0, kennung);
    davor = kennung;
  }
  return ergebnis;
}
