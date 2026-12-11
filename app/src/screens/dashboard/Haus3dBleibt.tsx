import React, { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';

import { HubSettings } from '../../api/types';
import { Auffangnetz } from '../../components/Auffangnetz';
import type { ConnectionStatus } from '../../hooks/useHub';
import { HausOrt, hausBesucht, rahmenBleibt } from '../../lib/haus3d';
import { Haus3dScreen } from '../Haus3dScreen';

/**
 * Das 3D-Haus im Rahmen, das nach dem ersten Besuch stehen bleibt
 * (Punkt 782).
 *
 * Der Fall, um den es geht: Die Oberfläche im Rahmen speichert nicht,
 * was man tut, sondern erst 700 ms danach, und einen Namen erst, wenn man
 * das Feld verlässt. Wer mitten darin den Reiter wechselte, hängte ihr
 * den Rahmen unter den Händen aus - die Änderung ging weg, ohne Hinweis
 * und ohne Entwurf im Browser (lib/haus3d.ts, `rahmenBleibt`). Der Rahmen
 * gehört deshalb **nicht** in den Abschnitt, der mit dem Reiter
 * wechselt, sondern steht unter ihm und liegt verborgen, solange man
 * woanders ist.
 *
 * Eine eigene Komponente und nicht ein Stück Startseite, weil das, was
 * hier hängt, mit Tests festgehalten sein soll: Die Startseite zu
 * zeichnen verlangt den halben Hub, und als dieser Block noch in ihr
 * stand, bemerkte keine Prüfung, wenn jemand ihn herausnahm - die
 * Änderungen gingen dann wieder verloren (siehe Haus3dBleibt.test.tsx).
 *
 * Gemerkt wird, mit welchem Zugang der Reiter zuletzt offen war: Wechselt
 * der Zugang (Abmelden, anderer Benutzer am Wandtablet), gilt der Besuch
 * der Person davor nicht, und der Rahmen ist im selben Bild weg.
 *
 * Ein eigenes Auffangnetz, weil das des Abschnitts mit dem Reiter
 * wechselt und den Rahmen mitnähme.
 */
export function Haus3dBleibt({
  imRahmen,
  ort,
  aktiv,
  settings,
  verbindung,
  bekannt,
  onBeruehrt,
  onFehler,
}: {
  /** Steht das Haus an diesem Gerät als Rahmen in der App (`hausImRahmen`)? */
  imRahmen: boolean;
  /** Wo das Haus für diese Person steht (`hausOrt`) - `null`: gar nicht. */
  ort: HausOrt;
  /** Ist der Reiter «3D-Haus» gerade offen? */
  aktiv: boolean;
  settings: HubSettings;
  /** Wie die Leitung der App zum Hub steht (siehe `Haus3dScreen`). */
  verbindung: ConnectionStatus;
  /** Sind die persönlichen Einstellungen schon vom Hub da? */
  bekannt: boolean;
  /** Dem Wandpanel sagen, dass jemand im Rahmen tippt. */
  onBeruehrt?: () => void;
  /** Ein Absturz im Haus gehört ins Buch des Geräts (hooks/useAbstuerze.ts). */
  onFehler?: (bereich: string, meldung: string) => void;
}) {
  const [besuchtMit, setBesuchtMit] = useState<string | null>(null);
  const lage = { imRahmen, ort, aktiv, token: settings.token };
  // Entschieden wird beim Zeichnen, gemerkt in der Wirkung danach: So
  // steht der Rahmen im selben Bild, in dem der Reiter aufgeht, und ist
  // im selben Bild weg, in dem der Zugang wechselt - nicht erst eine
  // Wirkung später.
  const halten = rahmenBleibt(besuchtMit, lage);
  const besuchtNun = hausBesucht(besuchtMit, lage);
  useEffect(() => {
    setBesuchtMit(besuchtNun);
  }, [besuchtNun]);

  if (!halten) return null;
  return (
    // Verborgen statt ausgehängt: Das Dokument im Rahmen lebt weiter und
    // macht fertig, was es angefangen hat. Ohne Platz und ohne Lücke im
    // Abstand zwischen den Abschnitten.
    <View style={aktiv ? undefined : stile.verborgen}>
      <Auffangnetz bereich="3D-Haus" onFehler={onFehler}>
        <Haus3dScreen
          settings={settings}
          onBeruehrt={onBeruehrt}
          verbindung={verbindung}
          bekannt={bekannt}
          aktiv={aktiv}
        />
      </Auffangnetz>
    </View>
  );
}

const stile = StyleSheet.create({
  verborgen: { display: 'none' },
});
