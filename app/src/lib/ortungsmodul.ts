/**
 * Die nativen Module der Ortung laden - oder sagen, dass es sie nicht gibt.
 *
 * Eigene Datei aus einem Grund, der mit der Ortung nichts zu tun hat: Ein
 * `import()` mitten im Hook lässt sich im Testlauf nicht ersetzen (Jest
 * kennt es nur mit `--experimental-vm-modules`, und das stellte den ganzen
 * Aufbau um). So ist die Stelle, an der das Betriebssystem ins Spiel
 * kommt, **eine** Funktion, die ein Test durch eine Attrappe ersetzt -
 * und der Hook, an dem die Entscheidungen hängen, bleibt prüfbar
 * (Punkt 801).
 *
 * Auf Web und im Expo-Go-Client fehlt das Modul; dann kommt `null`, und der
 * Hook meldet «fehlt in diesem Build», statt zu scheitern.
 */
export type Standortmodul = typeof import('expo-location');

export async function ortungsmodul(): Promise<Standortmodul | null> {
  try {
    const Location = await import('expo-location');
    // Die Aufgaben müssen registriert sein, bevor sie starten.
    await import('./ortungstask');
    return Location;
  } catch {
    return null;
  }
}
