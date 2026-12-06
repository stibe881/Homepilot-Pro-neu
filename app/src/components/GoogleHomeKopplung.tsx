import { Ionicons } from '@expo/vector-icons';
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { hubClient } from '../api/client';
import { HubSettings } from '../api/types';
import { GoogleHomeStand, codeGruppiert, restzeit, verknuepfungsZeile } from '../lib/googlehome';
import { Colors, Typmass, radius, treffer, useColors, useTyp } from '../theme';

import { Abschnitt } from './Abschnitt';
import { Card } from './Card';

/**
 * «Google Home» unter Einstellungen → Verbindungen (Punkt 767).
 *
 * Der Hub hängt sich bei Google Home ein wie ein Hersteller; danach
 * versteht der Lautsprecher freie Sätze und schaltet über HomePilot.
 * Verknüpft wird in der Google-Home-App - die fragt dabei nach einem
 * Code, und den gibt es hier.
 *
 * Ein Code statt Benutzername und Passwort, weil Googles Zustimmungsseite
 * die einzige Seite des Hubs ist, die offen im Internet steht: Was man
 * dort eintippt, soll zehn Minuten später nichts mehr wert sein.
 */
export function GoogleHomeKopplung({ settings }: { settings: HubSettings }) {
  const colors = useColors();
  const typ = useTyp();
  const styles = useMemo(() => makeStyles(colors, typ), [colors, typ]);
  const hub = useMemo(() => hubClient(settings.url, settings.token), [settings.url, settings.token]);
  const [stand, setStand] = useState<GoogleHomeStand | null>(null);
  const [code, setCode] = useState<{ wert: string; bis: number } | null>(null);
  const [jetzt, setJetzt] = useState(() => Date.now());
  const [trennen, setTrennen] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);

  const laden = useCallback(() => {
    if (!settings.url || !settings.token) return;
    hub
      .get<GoogleHomeStand>('/api/googlehome', { still: true })
      .then(setStand)
      // Ein alter Hub kennt die Route nicht - dann fehlt der Abschnitt.
      .catch(() => setStand(null));
  }, [hub, settings.url, settings.token]);

  useEffect(laden, [laden]);

  // Solange ein Code dasteht, läuft die Uhr mit - und nach dem Ablauf
  // wird nachgesehen, ob die Verknüpfung inzwischen steht.
  useEffect(() => {
    if (!code) return undefined;
    const takt = setInterval(() => {
      setJetzt(Date.now());
      laden();
    }, 5000);
    return () => clearInterval(takt);
  }, [code, laden]);

  const holen = async () => {
    setFehler(null);
    try {
      const antwort = await hub.post<{ code: string; gueltig_sekunden: number }>(
        '/api/googlehome/code',
        {},
        { still: true }
      );
      setJetzt(Date.now());
      setCode({ wert: antwort.code, bis: Date.now() + antwort.gueltig_sekunden * 1000 });
    } catch (err) {
      setFehler(err instanceof Error ? err.message : 'Der Code liess sich nicht holen.');
    }
  };

  const loesen = async () => {
    // Zweimal tippen: Danach kennt Google das Haus nicht mehr, und die
    // Zimmer in der Google-Home-App sind neu einzurichten.
    if (!trennen) {
      setTrennen(true);
      return;
    }
    setTrennen(false);
    try {
      const antwort = await hub.del<{ verknuepfungen: GoogleHomeStand['verknuepfungen'] }>('/api/googlehome', {
        still: true,
      });
      setStand((alt) => (alt ? { ...alt, verknuepfungen: antwort.verknuepfungen } : alt));
    } catch (err) {
      setFehler(err instanceof Error ? err.message : 'Das Trennen hat nicht geklappt.');
    }
  };

  if (!stand) return null;
  const gueltig = code ? restzeit(code.bis, jetzt) : null;
  const verknuepft = stand.verknuepfungen.length > 0;

  return (
    <Abschnitt
      titel="Sprachsteuerung über Google"
      hinweis="Damit die Google-Lautsprecher Lichter, Storen und Szenen von HomePilot schalten. Schlösser und die Alarmanlage bleiben aussen vor."
    >
      <Card style={styles.karte}>
        <View style={styles.zeile}>
          <Ionicons name="logo-google" size={20} color={verknuepft ? colors.accent : colors.inkSoft} />
          <Text style={[styles.name, { flex: 1 }]}>{verknuepfungsZeile(stand)}</Text>
          {verknuepft ? (
            <Pressable
              onPress={() => void loesen()}
              accessibilityRole="button"
              accessibilityLabel={trennen ? 'Wirklich trennen' : 'Google Home trennen'}
              hitSlop={10}
              style={styles.muell}
            >
              {trennen ? (
                <Text style={styles.fehler}>Wirklich?</Text>
              ) : (
                <Ionicons name="trash-outline" size={20} color={colors.danger} />
              )}
            </Pressable>
          ) : null}
        </View>

        {!stand.eingerichtet ? (
          <Text style={styles.leise}>
            Im Hub fehlen noch die drei Angaben für Google (GOOGLE_HOME_CLIENT_ID, GOOGLE_HOME_CLIENT_SECRET,
            GOOGLE_HOME_PROJECT_ID in der secrets.env). Wie man sie bekommt, steht in docs/google-home.md.
          </Text>
        ) : (
          <>
            {code && gueltig ? (
              <View style={styles.codeFeld} accessibilityLiveRegion="polite">
                <Text style={styles.code} selectable accessibilityLabel={`Kopplungscode ${code.wert.split('').join(' ')}`}>
                  {codeGruppiert(code.wert)}
                </Text>
                <Text style={styles.leise}>Einmal verwendbar, {gueltig}.</Text>
              </View>
            ) : null}
            <Pressable
              onPress={() => void holen()}
              accessibilityRole="button"
              accessibilityLabel="Kopplungscode holen"
              style={({ pressed }) => [styles.knopf, pressed && { opacity: 0.6 }]}
            >
              <Text style={styles.knopfText}>{code && gueltig ? 'Neuen Code holen' : 'Kopplungscode holen'}</Text>
            </Pressable>
            <Text style={styles.leise}>
              In der Google-Home-App: Geräte → Hinzufügen → «Funktioniert mit Google Home» → den Eintrag
              «[test] HomePilot» wählen und dort diesen Code eintippen. Neue Geräte übernimmt Google mit «Hey
              Google, synchronisiere meine Geräte».
            </Text>
          </>
        )}
        {fehler ? (
          <Text style={styles.fehler} accessibilityLiveRegion="polite">
            {fehler}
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
    leise: { color: colors.inkSoft, fontSize: typ.detail, lineHeight: 17 },
    fehler: { color: colors.danger, fontSize: typ.cardSub, fontWeight: '600' },
    muell: { minWidth: treffer.mindest, minHeight: treffer.mindest, alignItems: 'center', justifyContent: 'center' },
    codeFeld: {
      alignItems: 'center',
      gap: 4,
      paddingVertical: 14,
      borderRadius: radius.control,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
      backgroundColor: colors.surfaceSoft,
    },
    code: { color: colors.ink, fontSize: typ.value, fontWeight: '700', letterSpacing: 4, fontVariant: ['tabular-nums'] },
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
