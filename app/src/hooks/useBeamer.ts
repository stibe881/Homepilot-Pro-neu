import { useCallback, useEffect, useRef, useState } from 'react';

import { HubClient } from '../api/client';
import { BeamerSicht, BeamerTyp, Ecken } from '../lib/beamer';
import { useTakt } from './useTakt';

/**
 * Der Zustand des Beamers für den Reiter (Punkt 749 der Werkbank).
 *
 * Geholt wird beim Öffnen, bei jeder Meldung des Hubs (`version` ändert
 * sich, wenn jemand anderes am Regler war) und alle zwanzig Sekunden zur
 * Sicherheit. Regler schicken ihre Werte **gedrosselt**: Ein Finger auf
 * dem Schieber erzeugt sechzig Werte in der Sekunde, der Hub bekommt
 * davon rund zwölf - genug, dass die Wand folgt, wenig genug, dass sich
 * die Aufrufe nicht stauen.
 */
const DROSSEL_MS = 80;

export function useBeamer(client: HubClient, version: number) {
  const [sicht, setSicht] = useState<BeamerSicht | null>(null);
  const [fehler, setFehler] = useState<string | null>(null);
  const [beschaeftigt, setBeschaeftigt] = useState(false);
  // Die höchste Version, die dieses Gerät selbst erzeugt hat: Deren
  // Meldung braucht kein Neuladen - das spränge mitten im Ziehen.
  const eigene = useRef(0);
  const wartend = useRef<Record<string, unknown> | null>(null);
  const zeit = useRef<ReturnType<typeof setTimeout> | null>(null);
  const zuletzt = useRef(0);

  const meldung = (err: unknown) => (err instanceof Error ? err.message : 'Das hat nicht geklappt.');

  const laden = useCallback(async () => {
    try {
      const neu = await client.get<BeamerSicht>('/api/beamer', { still: true });
      setSicht(neu);
      eigene.current = Math.max(eigene.current, neu.zustand.version);
      setFehler(null);
    } catch (err) {
      setFehler(meldung(err));
    }
  }, [client]);

  useEffect(() => {
    laden();
  }, [laden]);
  useEffect(() => {
    if (version > eigene.current) laden();
  }, [version, laden]);
  useTakt(laden, 20_000);
  // Lädt der Hub gerade eine Aufnahme, zählt der Fortschritt - dafür ist
  // die Meldung über den WebSocket zu grob (sie käme nur am Ende).
  useTakt(laden, sicht?.laden?.laeuft ? 1500 : null);

  /** Ein Aufruf, dessen Antwort die ganze Sicht ist. */
  const tun = useCallback(
    async (weg: 'post' | 'put' | 'del', pfad: string, koerper?: unknown): Promise<boolean> => {
      setBeschaeftigt(true);
      try {
        const neu =
          weg === 'del'
            ? await client.del<BeamerSicht>(pfad, { still: true })
            : await client[weg]<BeamerSicht>(pfad, koerper ?? {}, { still: true });
        if (neu && 'zustand' in neu) {
          setSicht(neu);
          eigene.current = Math.max(eigene.current, neu.zustand.version + 2);
        }
        setFehler(null);
        return true;
      } catch (err) {
        setFehler(meldung(err));
        return false;
      } finally {
        setBeschaeftigt(false);
      }
    },
    [client]
  );

  const senden = useCallback(async () => {
    const paket = wartend.current;
    wartend.current = null;
    zeit.current = null;
    if (!paket) return;
    zuletzt.current = Date.now();
    try {
      const antwort = await client.patch<{ version: number }>('/api/beamer', paket, { still: true });
      eigene.current = Math.max(eigene.current, antwort.version);
    } catch (err) {
      setFehler(meldung(err));
    }
  }, [client]);

  /** Einen Regler bewegen: sofort hier, gedrosselt beim Hub. */
  const aendern = useCallback(
    (aenderung: Record<string, unknown>) => {
      setSicht((alt) => {
        if (!alt) return alt;
        const zustand = { ...alt.zustand } as Record<string, unknown>;
        for (const [name, wert] of Object.entries(aenderung)) {
          zustand[name] =
            name === 'parameter' || name === 'ton'
              ? { ...(zustand[name] as object), ...(wert as object) }
              : wert;
        }
        return { ...alt, zustand: zustand as unknown as BeamerSicht['zustand'] };
      });
      const bisher = wartend.current ?? {};
      const neu: Record<string, unknown> = { ...bisher, ...aenderung };
      for (const name of ['parameter', 'ton']) {
        if (aenderung[name] && bisher[name]) {
          neu[name] = { ...(bisher[name] as object), ...(aenderung[name] as object) };
        }
      }
      wartend.current = neu;
      if (zeit.current) return;
      const warten = Math.max(0, DROSSEL_MS - (Date.now() - zuletzt.current));
      zeit.current = setTimeout(senden, warten);
    },
    [senden]
  );

  const eckenSetzen = useCallback(
    async (typ: BeamerTyp, ecken: Ecken) => {
      setSicht((alt) =>
        alt
          ? {
              ...alt,
              einstellungen: { ...alt.einstellungen, ecken: { ...alt.einstellungen.ecken, [typ]: ecken } },
              zustand: alt.zustand.typ === typ ? { ...alt.zustand, ecken } : alt.zustand,
            }
          : alt
      );
      try {
        await client.put(`/api/beamer/ecken/${typ}`, { ecken }, { still: true });
        eigene.current += 2;
      } catch (err) {
        setFehler(meldung(err));
      }
    },
    [client]
  );

  useEffect(
    () => () => {
      if (zeit.current) clearTimeout(zeit.current);
    },
    []
  );

  return { sicht, fehler, setFehler, beschaeftigt, laden, tun, aendern, eckenSetzen };
}
