import React, { useEffect, useRef, useState } from 'react';

import { Maschine } from '../beamer/maschine';
import {
  BeamerZustand,
  ECKEN_STANDARD,
  anzeigeSchluessel,
  matrix3d,
  medienAdresse,
  reglerWerte,
  szeneVon,
  tonFuer,
  unverzerrt,
} from '../lib/beamer';

/**
 * Die Vollbild-Ansicht für den Beamer (Punkt 749 der Werkbank).
 *
 * Sie läuft im Browser des Beamers unter `/beamer-display` und zeigt, was
 * im Reiter «Beamer» gewählt ist - sonst nichts: kein Knopf, kein Rand,
 * kein Mauszeiger. Ohne laufende Szene ist sie **reines Schwarz**; ein
 * Beamer, der eine leere Seite mit einem «Warte auf Szene …» an die Wand
 * wirft, ist heller als das Zimmer.
 *
 * Der Zustand kommt über einen eigenen WebSocket vom Hub
 * (`/api/beamer/anzeige/ws`), mit dem Schlüssel aus der Adresse. Bricht
 * die Verbindung ab, zeichnet die Szene weiter und versucht es alle zwei
 * Sekunden wieder - ein WLAN-Schluckauf soll das Kaminfeuer nicht löschen.
 *
 * Zum Ausprobieren ohne Hub: `#/beamer-display?szene=kamin` zeigt eine
 * Szene mit ihren Vorgaben (so entstehen auch die Prüfbilder).
 */

function ausAdresse(): {
  hub: string;
  schluessel: string | null;
  probe: string | null;
  rahmen: string | null;
} {
  const fragment = window.location.hash;
  const wert = (name: string) => new RegExp(`[#?&]${name}=([^&]+)`).exec(fragment)?.[1] ?? null;
  const hub = wert('hub');
  return {
    hub: hub ? decodeURIComponent(hub) : window.location.origin,
    schluessel: anzeigeSchluessel(fragment),
    probe: wert('szene'),
    rahmen: wert('rahmen'),
  };
}

function probeZustand(id: string, rahmen: string | null): BeamerZustand | null {
  const szene = szeneVon(id);
  if (!szene) return null;
  return {
    aktiv: true,
    szene: szene.id,
    typ: szene.typ,
    parameter: reglerWerte(szene, null),
    helligkeit: 1,
    schwarzwert: 0,
    ton: tonFuer(szene, 0.6),
    // Ohne Angabe wie in der App; `rahmen=1` und `rahmen=0` erzwingen es.
    rahmen: szene.rahmen !== 'kein' && (rahmen === null ? szene.rahmenAn : rahmen !== '0'),
    bild: szene.bild,
    licht: szene.licht,
    eigene: null,
    kalibrieren: false,
    gestartet: Date.now() / 1000,
    schlaf: null,
    ausblenden: null,
    ecken: ECKEN_STANDARD,
    version: 0,
    jetzt: Date.now() / 1000,
  };
}

export function BeamerDisplay() {
  const leinwand = useRef<HTMLCanvasElement | null>(null);
  const buehne = useRef<HTMLDivElement | null>(null);
  const [zustand, setZustand] = useState<BeamerZustand | null>(null);
  const [groesse, setGroesse] = useState({ w: window.innerWidth, h: window.innerHeight });
  const maschine = useRef<Maschine | null>(null);

  useEffect(() => {
    const canvas = leinwand.current;
    if (!canvas) return;
    const { hub, schluessel, probe, rahmen } = ausAdresse();
    let socket: WebSocket | null = null;
    // Was die Anzeige dem Hub über ihr Video sagt: leer heisst «läuft».
    // Gemerkt, weil die Meldung auch kommen kann, während die Verbindung
    // gerade neu aufgebaut wird - dann geht sie beim Öffnen hinaus.
    let filmMeldung: string | null = null;
    const filmSenden = () => {
      if (filmMeldung !== null && socket?.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ film: filmMeldung }));
      }
    };
    const m = new Maschine(canvas, {
      ton: true,
      maxZeilen: 1080,
      medium: (wert) => medienAdresse(wert, hub, schluessel ?? ''),
      buehne: buehne.current,
      filmMeldung: (fehler) => {
        filmMeldung = fehler;
        filmSenden();
      },
    });
    maschine.current = m;
    m.start();

    // Die Seite selbst ist schwarz, ohne Rollbalken und ohne Mauszeiger.
    document.title = 'HomePilot Beamer';
    const vorher = document.body.style.cssText;
    document.body.style.cssText += ';background:#000;overflow:hidden;cursor:none;margin:0;';

    const wecken = () => m.wecken();
    window.addEventListener('keydown', wecken);
    window.addEventListener('pointerdown', wecken);
    const anpassen = () => setGroesse({ w: window.innerWidth, h: window.innerHeight });
    window.addEventListener('resize', anpassen);
    // Den Bildschirm wach halten, wo der Browser das kann.
    const wach = (navigator as Navigator & { wakeLock?: { request: (art: string) => Promise<unknown> } }).wakeLock;
    wach?.request('screen').catch(() => {});

    let zu = false;
    let neu: ReturnType<typeof setTimeout> | null = null;
    let puls: ReturnType<typeof setInterval> | null = null;

    if (probe) {
      setZustand(probeZustand(probe, rahmen));
    } else if (schluessel) {
      const verbinden = () => {
        if (zu) return;
        socket = new WebSocket(
          `${hub.replace(/^http/, 'ws')}/api/beamer/anzeige/ws?key=${encodeURIComponent(schluessel)}`
        );
        socket.onopen = filmSenden;
        socket.onmessage = (nachricht) => {
          try {
            setZustand(JSON.parse(String(nachricht.data)) as BeamerZustand);
          } catch {
            // Eine kaputte Nachricht ist kein Grund, das Bild anzuhalten.
          }
        };
        socket.onclose = () => {
          if (!zu) neu = setTimeout(verbinden, 2000);
        };
        socket.onerror = () => socket?.close();
      };
      verbinden();
      // Ein Lebenszeichen, damit ein stiller Abbruch auf beiden Seiten
      // auffällt - und mit ihm die Auskunft, was die Anzeige gerade
      // leistet (Bildgrösse, echte Auflösung des Videos, Stocken). Ohne
      // sie liess sich «schlechte Qualität» nur raten.
      puls = setInterval(() => {
        if (socket?.readyState !== WebSocket.OPEN) return;
        socket.send(
          JSON.stringify({
            stand: {
              breit: window.innerWidth,
              hoch: window.innerHeight,
              dichte: window.devicePixelRatio || 1,
              herkunft: window.location.host,
              ...m.stand(),
            },
          })
        );
      }, 5000);
    }

    return () => {
      zu = true;
      if (neu) clearTimeout(neu);
      if (puls) clearInterval(puls);
      socket?.close();
      window.removeEventListener('keydown', wecken);
      window.removeEventListener('pointerdown', wecken);
      window.removeEventListener('resize', anpassen);
      document.body.style.cssText = vorher;
      m.stop();
      maschine.current = null;
    };
  }, []);

  useEffect(() => {
    maschine.current?.setze(zustand);
  }, [zustand]);

  // Die Trapezkorrektur: Die ganze Leinwand wird auf die vier Eckpunkte
  // gezogen. Beim Kalibrieren gilt sie schon - man richtet ja das aus,
  // was man sieht.
  const ecken = zustand?.ecken ?? ECKEN_STANDARD;
  const matrix = unverzerrt(ecken) ? null : matrix3d(ecken, groesse.w, groesse.h);

  return (
    <div
      style={{
        position: 'fixed',
        left: 0,
        top: 0,
        width: '100vw',
        height: '100vh',
        background: '#000000',
        overflow: 'hidden',
      }}
    >
      {/* Die Bühne: unten die echte Aufnahme (zwei Videos, von der Maschine
          eingehängt), darüber die Leinwand. Verzogen wird beides zusammen. */}
      <div
        ref={buehne}
        style={{
          position: 'relative',
          width: groesse.w,
          height: groesse.h,
          overflow: 'hidden',
          transformOrigin: '0 0',
          transform: matrix ?? 'none',
        }}
      >
        <canvas
          ref={leinwand}
          style={{ position: 'absolute', left: 0, top: 0, width: '100%', height: '100%', zIndex: 3, display: 'block' }}
        />
      </div>
    </div>
  );
}
