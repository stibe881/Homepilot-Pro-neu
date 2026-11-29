import React, { useEffect, useRef } from 'react';

import { Maschine } from '../beamer/maschine';
import { BeamerZustand } from '../lib/beamer';

/**
 * Die lebende Vorschau einer Szene im Reiter «Beamer» (nur im Browser).
 *
 * Dieselbe Maschine wie auf dem Beamer, klein und stumm: Was man hier
 * sieht, ist das, was an der Wand erscheint - auch die Regler wirken
 * sofort, bevor überhaupt etwas gestartet ist.
 */
export function BeamerVorschau({
  zustand,
  medium,
}: {
  zustand: BeamerZustand;
  medium: (wert: string) => string;
  farben?: [string, string];
  icon?: string;
}) {
  const leinwand = useRef<HTMLCanvasElement | null>(null);
  const maschine = useRef<Maschine | null>(null);
  const holen = useRef(medium);
  holen.current = medium;

  useEffect(() => {
    if (!leinwand.current) return;
    const m = new Maschine(leinwand.current, {
      ton: false,
      maxZeilen: 360,
      medium: (wert) => holen.current(wert),
    });
    maschine.current = m;
    m.start();
    return () => {
      m.stop();
      maschine.current = null;
    };
  }, []);

  useEffect(() => {
    maschine.current?.setze(zustand);
  }, [zustand]);

  return (
    <div
      style={{
        width: '100%',
        aspectRatio: '16 / 9',
        borderRadius: 18,
        overflow: 'hidden',
        background: '#000',
      }}
    >
      <canvas ref={leinwand} style={{ width: '100%', height: '100%', display: 'block' }} />
    </div>
  );
}
