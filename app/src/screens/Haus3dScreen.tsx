import { Ionicons } from '@expo/vector-icons';
import React, { useEffect, useMemo, useState } from 'react';
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, View } from 'react-native';

import { HubSettings } from '../api/types';
import { Card } from '../components/Card';
import type { ConnectionStatus } from '../hooks/useHub';
import {
  HausVorbereitung,
  hausAdresse,
  hausCodeErneuernNach,
  hausCodeHolen,
  hausCodeTaugt,
  hausVorbereiten,
} from '../lib/haus3d';
import { hilfeFuer } from '../lib/seitenhilfe';
import { Colors, Typmass, icon, radius, treffer, useColors, useTyp } from '../theme';

/**
 * Das 3D-Haus auf iPhone und iPad (Punkt 782 der Werkbank).
 *
 * Hier steht **nicht** das Haus, sondern der Weg dorthin: Die Oberfläche
 * ist eine Webseite des Hubs, und die App hat nichts, worin sie eine
 * Webseite zeigen könnte. Ein WebView wäre ein natives Modul - also eine
 * neue Laufzeit und ein TestFlight-Build, bevor irgendein Telefon im Haus
 * wieder eine nachgeladene Fassung bekommt (CLAUDE.md, «Ausliefern»). Das
 * ist ein eigener Schritt; bis dahin öffnet die Karte den Browser.
 *
 * Sie sagt das auch so. Ein Knopf «3D-Haus», der kommentarlos Safari
 * aufmacht, sieht aus wie ein Absturz der App.
 *
 * Im Browser gibt es diese Datei nicht - dort steht das Haus im Rahmen
 * (Haus3dScreen.web.tsx).
 */
export function Haus3dScreen({
  settings,
}: {
  settings: HubSettings;
  /** Nur im Browser gebraucht: Dort schluckt der Rahmen die Tipps, die
   *  das Wandpanel wach halten. Hier kommt jede Berührung ohnehin an der
   *  Wurzel der App an. */
  onBeruehrt?: () => void;
  /** Nur im Browser gebraucht: Dort steht der Rahmen erst, wenn die
   *  Leitung der App steht (Haus3dScreen.web.tsx, `Eingerahmt`). Die
   *  Karte hier fragt den Hub selbst und sagt, was er antwortet. */
  verbindung?: ConnectionStatus;
  /** Nur im Browser gebraucht: Dort wartet der Rahmen auch auf die
   *  persönlichen Einstellungen. Die Karte hier lädt nichts, bevor
   *  jemand den Knopf drückt. */
  bekannt?: boolean;
  /** Nur im Browser gebraucht: Dort bleibt der Rahmen verborgen stehen,
   *  wenn man den Reiter verlässt (lib/haus3d.ts, `rahmenBleibt`). Die
   *  Karte hier gibt es nur, solange der Reiter offen ist. */
  aktiv?: boolean;
}) {
  const colors = useColors();
  const typ = useTyp();
  const styles = useMemo(() => makeStyles(colors, typ), [colors, typ]);
  // `null` heisst: Die Frage an den Hub läuft noch.
  const [stand, setStand] = useState<HausVorbereitung | null>(null);
  const [versuch, setVersuch] = useState(0);
  const [fehler, setFehler] = useState<string | null>(null);
  const hilfe = hilfeFuer('haus3d');

  // Erst fragen, dann öffnen lassen: Ein Hub, der die Seite noch nicht
  // kennt, antwortete im Browser mit «Not Found» - in einer fremden App,
  // auf Englisch, und ohne Hinweis, wie man zurückkommt.
  //
  // Mit der Frage zusammen holt die Karte den Einmal-Code für die
  // Übergabe (lib/haus3d.ts, `hausCodeHolen`) - **vor** dem Tipp: Das
  // Öffnen muss im Tipp selbst und ohne `await` davor laufen, sonst hält
  // der Browser das neue Fenster für Werbung.
  useEffect(() => {
    let gilt = true;
    setStand(null);
    void hausVorbereiten({ url: settings.url, token: settings.token }).then((antwort) => {
      // Wer inzwischen weitergeblättert oder den Hub gewechselt hat,
      // bekommt die alte Antwort nicht mehr untergeschoben.
      if (gilt) setStand(antwort);
    });
    return () => {
      gilt = false;
    };
  }, [settings.url, settings.token, versuch]);

  // Ein Code gilt zwei Minuten. Wer die Karte länger offen lässt, soll beim
  // Tipp trotzdem einen frischen vorfinden: Die Karte ersetzt ihn von
  // sich aus, lange bevor er verfällt. Gelingt das nicht (Hub weg), fragt
  // sie von vorn und sagt, woran es liegt - statt einen toten Code
  // zu verschenken.
  const code = stand?.code ?? null;
  useEffect(() => {
    if (!code) return undefined;
    let gilt = true;
    const wartezeit = hausCodeErneuernNach(code, Date.now());
    const uhr = setTimeout(() => {
      void hausCodeHolen({ url: settings.url, token: settings.token }).then((antwort) => {
        if (!gilt) return;
        if (antwort.bereit && antwort.code) setStand(antwort);
        else setVersuch((n) => n + 1);
      });
    }, wartezeit);
    return () => {
      gilt = false;
      clearTimeout(uhr);
    };
  }, [code, settings.url, settings.token]);

  const bereit = stand?.bereit === true;

  const oeffnen = () => {
    if (!bereit) return;
    // Zu alt geworden (die App lag im Hintergrund, Timer ruhen dort): nicht
    // öffnen, sondern neu holen. Die Karte zeigt solange das Rad, und der
    // nächste Tipp öffnet mit einem Code, der noch gilt.
    if (!hausCodeTaugt(code, Date.now())) {
      setVersuch((n) => n + 1);
      return;
    }
    setFehler(null);
    // Synchron und ohne `await` davor: Der Code liegt schon bereit.
    Linking.openURL(hausAdresse(settings, code?.code ?? null)).catch(() =>
      setFehler('Der Browser liess sich nicht öffnen.')
    );
    // Der Code ist ab hier gebraucht (er gilt nur einmal): einen neuen
    // holen. Das Rad dazwischen verhindert auch den zweiten Tipp mit dem
    // alten.
    if (code) setVersuch((n) => n + 1);
  };

  return (
    <View style={styles.seite}>
      <Card style={styles.karte}>
        <View style={styles.kopf}>
          <View style={styles.zeichen}>
            <Ionicons name="cube-outline" size={icon.gross} color={colors.accent} />
          </View>
          <View style={styles.kopfText}>
            <Text style={styles.titel}>3D-Haus</Text>
            {hilfe ? <Text style={styles.leise}>{hilfe.wofuer}</Text> : null}
          </View>
        </View>

        {/* Dieselben drei Sätze wie im Hilfeblatt (lib/seitenhilfe.ts) -
            dort liest sie, wer das Fragezeichen antippt, hier alle. */}
        {(hilfe?.punkte ?? []).map((punkt) => (
          <Text key={punkt.text} style={styles.text}>
            {punkt.text}
          </Text>
        ))}

        <View style={styles.hinweis}>
          <Ionicons name="open-outline" size={icon.klein} color={colors.inkSoft} />
          <Text style={[styles.leise, styles.hinweisText]}>
            Auf diesem Gerät öffnet das 3D-Haus im Browser, nicht in der App. Zurück kommst du,
            indem du HomePilot wieder öffnest.
          </Text>
        </View>

        <Pressable
          onPress={oeffnen}
          disabled={!bereit}
          accessibilityRole="link"
          accessibilityLabel="3D-Haus im Browser öffnen"
          accessibilityState={{ disabled: !bereit, busy: stand === null }}
          style={({ pressed }) => [
            styles.knopf,
            !bereit && styles.knopfAus,
            pressed && { opacity: 0.7 },
          ]}
        >
          {stand === null ? (
            <ActivityIndicator size="small" color={colors.onAccent} />
          ) : (
            <Ionicons name="open-outline" size={icon.mittel} color={colors.onAccent} />
          )}
          <Text style={styles.knopfText}>Im Browser öffnen</Text>
        </Pressable>

        {stand && !stand.bereit ? (
          <View style={styles.absage} accessibilityLiveRegion="polite">
            <Text style={styles.warnung}>{stand.satz}</Text>
            <Pressable
              onPress={() => setVersuch((n) => n + 1)}
              accessibilityRole="button"
              style={({ pressed }) => [styles.nochmal, pressed && { opacity: 0.7 }]}
            >
              <Text style={styles.nochmalText}>Erneut prüfen</Text>
            </Pressable>
          </View>
        ) : null}
        {fehler ? (
          <Text style={styles.warnung} accessibilityLiveRegion="polite">
            {fehler}
          </Text>
        ) : null}
      </Card>
    </View>
  );
}

// Über `makeStyles` und nicht auf Modulebene: `radius` trägt die Werte
// des gewählten Erscheinungsbilds und wird erst beim Zeichnen richtig
// gelesen (theme.tsx, Punkt 763).
const makeStyles = (colors: Colors, typ: Typmass) =>
  StyleSheet.create({
    seite: { gap: 16 },
    // Auf dem iPad steht die Karte im breiten Reiter - ohne Grenze liefen
    // die Sätze über die ganze Breite und wären schwer zu lesen.
    karte: { minHeight: 0, gap: 12, maxWidth: 560, width: '100%' },
    kopf: { flexDirection: 'row', alignItems: 'center', gap: 12 },
    zeichen: {
      width: treffer.mindest,
      height: treffer.mindest,
      borderRadius: radius.control,
      alignItems: 'center',
      justifyContent: 'center',
      backgroundColor: colors.surfaceSoft,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
    },
    kopfText: { flex: 1, gap: 2 },
    titel: { color: colors.ink, fontSize: typ.cardTitle, fontWeight: '700' },
    text: { color: colors.ink, fontSize: typ.label, lineHeight: 20 },
    leise: { color: colors.inkSoft, fontSize: typ.cardSub, lineHeight: 18 },
    hinweis: {
      flexDirection: 'row',
      alignItems: 'flex-start',
      gap: 8,
      padding: 12,
      borderRadius: radius.control,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
      backgroundColor: colors.surfaceSoft,
    },
    hinweisText: { flex: 1 },
    knopf: {
      minHeight: treffer.mindest,
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'center',
      gap: 8,
      paddingVertical: 12,
      paddingHorizontal: 16,
      borderRadius: radius.control,
      backgroundColor: colors.accent,
    },
    // Sichtbar aus, nicht nur taub: Ein Knopf, der voll leuchtet und
    // nichts tut, sieht kaputt aus.
    knopfAus: { opacity: 0.45 },
    knopfText: { color: colors.onAccent, fontSize: typ.label, fontWeight: '700' },
    absage: { gap: 4 },
    warnung: { color: colors.warn, fontSize: typ.cardSub, fontWeight: '600', lineHeight: 18 },
    nochmal: { minHeight: treffer.mindest, justifyContent: 'center', alignSelf: 'flex-start' },
    nochmalText: { color: colors.accent, fontSize: typ.label, fontWeight: '700' },
  });
