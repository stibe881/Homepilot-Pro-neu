/**
 * Wie dicht die laufende Hintergrund-Ortung meldet (rein, testbar).
 *
 * Eigene Datei, damit die Zahl und ihre Begründung an einer Stelle stehen
 * und ein Test sie festhalten kann, ohne `expo-location` zu laden.
 */

/**
 * Nach wie vielen Metern Bewegung das Betriebssystem melden soll.
 *
 * Der Regler zwischen «weiss es sofort» und «Akku am Nachmittag leer».
 * Jede Meldung weckt die App, startet ihr Programm und schickt eine
 * Anfrage an den Hub. Bei 50 m waren das auf einer Fahrt alle paar
 * Sekunden; an Tagen mit viel Bewegung zeigte iOS für HomePilot über vier
 * Stunden Hintergrund und rund ein Drittel der Batterie, an ruhigen Tagen
 * ein paar Prozent (Punkt 794). Dazu kommt: `Balanced` misst auf etwa
 * 100 m genau, ein Filter von 50 m liegt also unter dem Rauschen der
 * Messung selbst und kann auch im Stillstand wecken.
 *
 * 200 m ist so gewählt, dass der Heimweg dicht genug bleibt: Der Hub
 * rechnet aus der Position, in welchem Ort jemand steckt (Haus: Radius
 * 150 m, also 300 m Durchmesser), und ein Schritt von 200 m lässt auf der
 * Durchfahrt mindestens einen Punkt im Kreis. Die Ankunft selbst hängt
 * ohnehin an der Zonenüberwachung, die beim Überschreiten der Grenze
 * meldet; die laufende Ortung ist das zweite Netz, nicht das erste.
 */
export const SCHRITT_METER = 200;

/** Ein Schritt, der den Durchmesser des Hauskreises übersteigt, übersähe die Durchfahrt. */
export const HAUS_DURCHMESSER_METER = 300;
