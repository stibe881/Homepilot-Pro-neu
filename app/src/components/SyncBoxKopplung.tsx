import { Ionicons } from '@expo/vector-icons';
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import { hubClient } from '../api/client';
import { HubSettings } from '../api/types';
import { SyncBoxEintrag, syncBoxZeile } from '../lib/syncbox';
import { gueltigerHost } from '../lib/verbindungen';
import { Colors, Typmass, radius, treffer, useColors, useTyp } from '../theme';

import { Abschnitt } from './Abschnitt';
import { Card } from './Card';

/** «config»: steht in der config.yaml; «app»: hier gekoppelt. */
interface Box extends SyncBoxEintrag {
  entity_id: string;
  name: string;
}

/**
 * «Hue Sync Box» unter Einstellungen → Verbindungen (Punkt 751).
 *
 * Bisher brauchte eine Sync Box ein Terminal: mit `curl` einen Zugang
 * holen, ihn in die `secrets.env` schreiben, den Hub neu starten. Als eine
 * zweite Box ins Büro kam, war die Frage schlicht «wie füge ich diese
 * hinzu?» - und ein zweiter Eintrag in der config.yaml hätte beide Kacheln
 * dieselbe Box schalten lassen.
 *
 * Jetzt: Adresse und Name eintragen, «Koppeln», den Knopf an der Box drei
 * Sekunden halten. Der Hub fragt eine halbe Minute lang nach; die Kachel
 * ist danach sofort da, ohne Neustart. Bedient wird die Box an ihrer
 * Kachel (langer Druck → «Eingang und Modus»), nicht hier: Koppeln
 * richtet man einmal ein, den Eingang wechselt man jeden Abend.
 */
export function SyncBoxKopplung({ settings }: { settings: HubSettings }) {
  const colors = useColors();
  const typ = useTyp();
  const styles = useMemo(() => makeStyles(colors, typ), [colors, typ]);
  const hub = useMemo(() => hubClient(settings.url, settings.token), [settings.url, settings.token]);
  const [stand, setStand] = useState<{ geladen: boolean; boxen: Box[] } | null>(null);
  const [host, setHost] = useState('');
  const [name, setName] = useState('');
  const [laeuft, setLaeuft] = useState(false);
  const [meldung, setMeldung] = useState<{ text: string; gut: boolean } | null>(null);
  const [loeschen, setLoeschen] = useState<string | null>(null);

  const laden = useCallback(() => {
    if (!settings.url || !settings.token) return;
    hub
      .get<{ geladen: boolean; boxen: Box[] }>('/api/huesync', { still: true })
      .then(setStand)
      // Ein alter Hub kennt die Route nicht - dann fehlt der Abschnitt.
      .catch(() => setStand(null));
  }, [hub, settings.url, settings.token]);

  useEffect(laden, [laden]);

  const koppeln = async () => {
    if (!gueltigerHost(host)) {
      setMeldung({ text: 'Es braucht die Adresse der Box, etwa 192.168.1.26.', gut: false });
      return;
    }
    setLaeuft(true);
    setMeldung(null);
    try {
      // Länger als die halbe Minute, die der Hub auf den Knopf wartet.
      const antwort = await hub.post<{ boxen: Box[] }>(
        '/api/huesync/koppeln',
        { host: host.trim(), name: name.trim() },
        { still: true, timeout: 50_000 }
      );
      setStand({ geladen: true, boxen: antwort.boxen });
      setHost('');
      setName('');
      setMeldung({
        text: 'Gekoppelt. Die Box steht jetzt unter Geräte → «Noch einzurichten» - dort bekommt sie ihr Zimmer.',
        gut: true,
      });
    } catch (err) {
      setMeldung({ text: err instanceof Error ? err.message : 'Das Koppeln hat nicht geklappt.', gut: false });
    } finally {
      setLaeuft(false);
    }
  };

  const entfernen = async (box: Box) => {
    // Zweimal tippen: Eine Kopplung ist schnell weg, und danach braucht
    // es wieder jemanden, der zur Box geht.
    if (loeschen !== box.host) {
      setLoeschen(box.host);
      return;
    }
    setLoeschen(null);
    try {
      const antwort = await hub.del<{ boxen: Box[] }>(`/api/huesync/${encodeURIComponent(box.host)}`, {
        still: true,
      });
      setStand({ geladen: true, boxen: antwort.boxen });
    } catch (err) {
      setMeldung({ text: err instanceof Error ? err.message : 'Das Entfernen hat nicht geklappt.', gut: false });
    }
  };

  if (!stand) return null;

  return (
    <Abschnitt
      titel="Hue Sync Box"
      hinweis="Das Lichtspiel zum Fernsehbild - eine Box je Fernseher. Bedient wird sie an ihrer Kachel."
    >
      {stand.boxen.map((box) => (
        <Card key={box.host} style={styles.karte}>
          <View style={styles.zeile}>
            <Ionicons name="git-compare-outline" size={20} color={box.erreichbar ? colors.inkSoft : colors.warn} />
            <View style={{ flex: 1 }}>
              <Text style={styles.name}>{box.name}</Text>
              <Text style={[styles.leise, !box.erreichbar && { color: colors.warnInk }]}>
                {syncBoxZeile(box)}
              </Text>
              {/* Woran es liegen dürfte, wenn sie einen Befehl ablehnt -
                  Bridge und Bereich richtet man in der Hue-Sync-App ein. */}
              {box.hinweis ? <Text style={[styles.leise, { color: colors.warnInk }]}>{box.hinweis}</Text> : null}
            </View>
            {box.quelle === 'app' ? (
              <Pressable
                onPress={() => void entfernen(box)}
                accessibilityRole="button"
                accessibilityLabel={loeschen === box.host ? 'Wirklich entfernen' : `${box.name} entfernen`}
                hitSlop={10}
                style={styles.muell}
              >
                {loeschen === box.host ? (
                  <Text style={styles.fehler}>Wirklich?</Text>
                ) : (
                  <Ionicons name="trash-outline" size={20} color={colors.danger} />
                )}
              </Pressable>
            ) : null}
          </View>
        </Card>
      ))}

      <Card style={styles.karte}>
        <Text style={styles.label}>{stand.boxen.length > 0 ? 'Weitere Box koppeln' : 'Box koppeln'}</Text>
        {!stand.geladen ? (
          <Text style={styles.leise}>
            Die Hue-Sync-Integration läuft auf dem Hub noch nicht. In der config.yaml unter «integrations» die
            Zeile «- integration: hue_sync» ergänzen und den Hub neu starten - danach geht das Koppeln hier.
          </Text>
        ) : (
          <>
            <TextInput
              value={host}
              onChangeText={setHost}
              placeholder="Adresse, etwa 192.168.1.26"
              placeholderTextColor={colors.inkFaint}
              autoCapitalize="none"
              autoCorrect={false}
              keyboardType="url"
              editable={!laeuft}
              accessibilityLabel="Adresse der Sync Box"
              style={styles.feld}
            />
            <TextInput
              value={name}
              onChangeText={setName}
              placeholder="Name, etwa Sync Box Büro"
              placeholderTextColor={colors.inkFaint}
              maxLength={40}
              editable={!laeuft}
              accessibilityLabel="Name der Sync Box"
              style={styles.feld}
            />
            <Pressable
              onPress={() => void koppeln()}
              disabled={laeuft}
              accessibilityRole="button"
              accessibilityLabel="Sync Box koppeln"
              style={({ pressed }) => [styles.knopf, (pressed || laeuft) && { opacity: 0.6 }]}
            >
              <Text style={styles.knopfText}>{laeuft ? 'Warte auf den Knopf …' : 'Koppeln'}</Text>
            </Pressable>
            <Text style={[styles.leise, laeuft && { color: colors.ink, fontWeight: '600' }]}>
              {laeuft
                ? 'Jetzt den Knopf an der Box etwa drei Sekunden halten, bis die Lampe grün blinkt. Der Hub wartet eine halbe Minute.'
                : 'Die Adresse steht in der Hue-Sync-App unter den Einstellungen der Box (oder im Router). Nach «Koppeln» den Knopf an der Box drei Sekunden halten.'}
            </Text>
          </>
        )}
        {meldung ? (
          <Text style={meldung.gut ? styles.gut : styles.fehler} accessibilityLiveRegion="polite">
            {meldung.text}
          </Text>
        ) : null}
      </Card>
    </Abschnitt>
  );
}

const makeStyles = (colors: Colors, typ: Typmass) =>
  StyleSheet.create({
    karte: { minHeight: 0, gap: 10 },
    zeile: { flexDirection: 'row', alignItems: 'center', gap: 10 },
    name: { color: colors.ink, fontSize: typ.label, fontWeight: '700' },
    label: { color: colors.inkSoft, fontSize: typ.cardSub, fontWeight: '600' },
    leise: { color: colors.inkSoft, fontSize: typ.detail, lineHeight: 17 },
    gut: { color: colors.ink, fontSize: typ.cardSub, fontWeight: '600' },
    fehler: { color: colors.danger, fontSize: typ.cardSub, fontWeight: '600' },
    muell: { minWidth: treffer.mindest, minHeight: treffer.mindest, alignItems: 'center', justifyContent: 'center' },
    feld: {
      minHeight: treffer.mindest,
      paddingVertical: 10,
      paddingHorizontal: 12,
      borderRadius: 12,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
      backgroundColor: colors.surfaceSoft,
      color: colors.ink,
      fontSize: typ.label,
    },
    knopf: {
      minHeight: treffer.mindest,
      alignItems: 'center',
      justifyContent: 'center',
      paddingVertical: 12,
      borderRadius: radius.control,
      backgroundColor: colors.accent,
    },
    knopfText: { color: colors.onAccent, fontSize: typ.label, fontWeight: '700' },
  });
