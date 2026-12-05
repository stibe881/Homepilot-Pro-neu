import { Ionicons } from '@expo/vector-icons';
import React, { useMemo } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { CommandData, Entity } from '../api/types';
import {
  SYNC_AUTO_AUS,
  SYNC_MODI,
  SYNC_STAERKEN,
  kannAutoAus,
  syncAutoAus,
  syncBelegt,
  syncEingaenge,
  syncHelligkeit,
  syncModus,
  syncZeile,
} from '../lib/syncbox';
import { Colors, Typmass, radius, treffer, useColors, useTyp } from '../theme';
import { Blatt } from './Blatt';
import { Schieber } from './Schieber';

/**
 * Das Blatt hinter der Kachel einer Hue Sync Box (Punkt 751 der Werkbank).
 *
 * Der Ein/Aus-Knopf der Kachel schaltet wie bisher das Lichtspiel - das
 * ist der Handgriff des Abends. Hier steht der Rest: welcher
 * HDMI-Eingang durchgeleitet wird, in welchem Modus die Box das Bild in
 * Licht übersetzt, wie hell und wie heftig.
 *
 * Die Eingänge heissen, wie sie in der Hue-Sync-App benannt wurden; ein
 * Eingang ohne Gerät ist blasser, aber wählbar - die Box weiss nicht
 * immer, dass etwas steckt, das gerade schläft.
 */
export function Syncblatt({
  entity,
  visible,
  onClose,
  onCommand,
}: {
  entity: Entity;
  visible: boolean;
  onClose: () => void;
  onCommand: (command: string, data?: CommandData) => void;
}) {
  const colors = useColors();
  const typ = useTyp();
  const styles = useMemo(() => makeStyles(colors, typ), [colors, typ]);
  const an = entity.state.state === 'on';
  const eingaenge = syncEingaenge(entity);
  const modus = syncModus(entity);
  const staerke = typeof entity.state.intensity === 'string' ? entity.state.intensity : null;
  const helligkeit = syncHelligkeit(entity);
  const belegt = syncBelegt(entity);

  const wahl = (
    was: string,
    liste: { key: string; label: string; blass?: boolean; icon?: string }[],
    aktiv: string | null,
    waehlen: (key: string) => void
  ) => (
    <View style={styles.chips} accessibilityRole="radiogroup" accessibilityLabel={was}>
      {liste.map((eintrag) => {
        const gewaehlt = eintrag.key === aktiv;
        return (
          <Pressable
            key={eintrag.key}
            onPress={() => waehlen(eintrag.key)}
            disabled={!entity.available}
            accessibilityRole="radio"
            accessibilityState={{ selected: gewaehlt }}
            accessibilityLabel={`${was}: ${eintrag.label}`}
            style={({ pressed }) => [
              styles.chip,
              gewaehlt && styles.chipAn,
              eintrag.blass && !gewaehlt && { opacity: 0.55 },
              pressed && { opacity: 0.7 },
            ]}
          >
            {eintrag.icon ? (
              <Ionicons
                name={eintrag.icon as keyof typeof Ionicons.glyphMap}
                size={16}
                color={gewaehlt ? colors.onAccent : colors.ink}
              />
            ) : null}
            <Text style={[styles.chipText, gewaehlt && { color: colors.onAccent }]}>{eintrag.label}</Text>
          </Pressable>
        );
      })}
    </View>
  );

  return (
    <Modal visible={visible} animationType="slide" transparent onRequestClose={onClose}>
      <Blatt style={styles.hinter}>
        <View style={styles.blatt}>
          <View style={styles.kopf}>
            <Pressable onPress={onClose} hitSlop={10} accessibilityRole="button" accessibilityLabel="Schliessen">
              <Ionicons name="close" size={22} color={colors.ink} />
            </Pressable>
            <View style={{ flex: 1, alignItems: 'center' }}>
              <Text style={styles.titel} numberOfLines={1}>
                {entity.name}
              </Text>
              <Text style={styles.leise}>{syncZeile(entity)}</Text>
            </View>
            {/* Platzhalter, damit der Name in der Mitte steht. */}
            <View style={{ width: 22 }} />
          </View>

          <ScrollView contentContainerStyle={styles.inhalt}>
            <Pressable
              onPress={() => onCommand(an ? 'turn_off' : 'turn_on')}
              disabled={!entity.available}
              accessibilityRole="switch"
              accessibilityState={{ checked: an }}
              accessibilityLabel={an ? 'Lichtspiel ausschalten' : 'Lichtspiel einschalten'}
              style={({ pressed }) => [styles.haupt, an && styles.hauptAn, pressed && { opacity: 0.8 }]}
            >
              <Ionicons name="power" size={20} color={an ? colors.onAccent : colors.ink} />
              <Text style={[styles.hauptText, an && { color: colors.onAccent }]}>
                {an ? 'Lichtspiel läuft' : 'Lichtspiel starten'}
              </Text>
            </Pressable>
            {/* Gemeldet: «Die Hue Bridge ist belegt.» Mit zwei Boxen an
                einer Bridge kann nur eine spielen - das steht hier, bevor
                der Knopf oben eine Absage bringt, samt dem Ausweg. */}
            {belegt ? (
              <View style={styles.hinweis} accessibilityLiveRegion="polite">
                <Text style={styles.hinweisText}>{belegt.text}</Text>
                {belegt.uebernehmen ? (
                  <Pressable
                    onPress={() => onCommand('take_over')}
                    accessibilityRole="button"
                    accessibilityLabel="Dort beenden, hier spielen"
                    style={({ pressed }) => [styles.hinweisKnopf, pressed && { opacity: 0.7 }]}
                  >
                    <Ionicons name="swap-horizontal" size={18} color={colors.ink} />
                    <Text style={styles.hinweisKnopfText}>Dort beenden, hier spielen</Text>
                  </Pressable>
                ) : null}
              </View>
            ) : null}
            <Text style={styles.klein}>
              Aus heisst Durchleitung: Der Fernseher zeigt sein Bild weiter, nur die Lampen folgen ihm nicht mehr.
            </Text>

            {eingaenge.length > 0 ? (
              <View style={styles.gruppe}>
                <Text style={styles.label}>HDMI-Eingang</Text>
                {wahl(
                  'HDMI-Eingang',
                  eingaenge.map((e) => ({ key: e.key, label: e.name, blass: !e.verbunden })),
                  eingaenge.find((e) => e.aktiv)?.key ?? null,
                  (key) => onCommand('select_input', { input: key })
                )}
              </View>
            ) : null}

            <View style={styles.gruppe}>
              <Text style={styles.label}>Modus</Text>
              {wahl('Modus', SYNC_MODI, an ? modus : null, (key) => onCommand('set_mode', { mode: key }))}
              <Text style={styles.klein}>Ein Modus startet das Lichtspiel gleich mit.</Text>
            </View>

            <View style={styles.gruppe}>
              <View style={styles.zwischen}>
                <Text style={styles.label}>Helligkeit</Text>
                <Text style={styles.leise}>{Math.round(helligkeit * 100)} %</Text>
              </View>
              <Schieber
                label="Helligkeit der Lampen"
                wert={helligkeit}
                // Erst beim Loslassen: Die Box nimmt jeden Wert einzeln
                // entgegen, und ein Finger erzeugt sechzig in der Sekunde.
                onAendern={() => undefined}
                onFertig={(wert) => onCommand('set_brightness', { brightness: Math.round(wert * 100) })}
              />
            </View>

            <View style={styles.gruppe}>
              <Text style={styles.label}>Stärke</Text>
              {wahl('Stärke', SYNC_STAERKEN, staerke, (key) => onCommand('set_intensity', { intensity: key }))}
              <Text style={styles.klein}>Wie heftig die Lampen dem Bild folgen - für den Modus, der gerade gilt.</Text>
            </View>

            {/* Gemeldet: «Wenn ich die PlayStation in Standby mache oder den
                Beamer, schalten sich die Hue-Lichter nicht aus.» */}
            {kannAutoAus(entity) ? (
              <View style={styles.gruppe}>
                <Text style={styles.label}>Wenn kein Bild mehr kommt</Text>
                {wahl('Ohne Bild', SYNC_AUTO_AUS, syncAutoAus(entity), (key) => onCommand('set_auto_off', { mode: key }))}
                <Text style={styles.klein}>
                  Geht die Konsole in den Standby oder der Bildschirm aus, merkt der Hub das nach etwa einer
                  Minute. «Lampen aus» meint die Hue-Lampen im Zimmer dieser Kachel.
                </Text>
              </View>
            ) : null}
          </ScrollView>
        </View>
      </Blatt>
    </Modal>
  );
}

const makeStyles = (colors: Colors, typ: Typmass) =>
  StyleSheet.create({
    hinter: { flex: 1, backgroundColor: 'rgba(0,0,0,0.35)', justifyContent: 'flex-end' },
    blatt: {
      // `panel`, nicht `surface`: `surface` ist durchscheinend (für
      // Kacheln auf dem Verlauf). Als Grund eines Blatts schien die
      // ganze Seite dahinter durch - gemeldet mit einem Bild, auf dem
      // die Kamera im Büro durch die Regler hindurch zu sehen war.
      backgroundColor: colors.panel,
      // Am Rechner nicht zwei Meter breit: ein Blatt, kein Band.
      width: '100%',
      maxWidth: 560,
      alignSelf: 'center',
      borderTopLeftRadius: radius.card,
      borderTopRightRadius: radius.card,
      paddingTop: 20,
      maxHeight: '88%',
    },
    kopf: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingHorizontal: 20, paddingBottom: 8 },
    // Unten Luft: Im Browser liegt die Bereichsleiste über dem Rand des
    // Blatts, und die letzte Zeile verschwand darunter.
    inhalt: { padding: 20, paddingTop: 8, paddingBottom: 84, gap: 14 },
    titel: { color: colors.ink, fontSize: typ.cardTitle, fontWeight: '700' },
    leise: { color: colors.inkSoft, fontSize: typ.cardSub },
    klein: { color: colors.inkSoft, fontSize: typ.detail, lineHeight: 17 },
    hinweis: {
      gap: 10,
      padding: 12,
      borderRadius: radius.control,
      backgroundColor: colors.surfaceSoft,
      borderWidth: StyleSheet.hairlineWidth,
      borderColor: colors.warn,
    },
    hinweisText: { color: colors.ink, fontSize: typ.cardSub, lineHeight: 19 },
    hinweisKnopf: {
      minHeight: treffer.mindest,
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'center',
      gap: 8,
      borderRadius: radius.control,
      backgroundColor: colors.surface,
      borderWidth: StyleSheet.hairlineWidth,
      borderColor: colors.surfaceBorder,
    },
    hinweisKnopfText: { color: colors.ink, fontSize: typ.cardSub, fontWeight: '600' },
    label: { color: colors.ink, fontSize: typ.label, fontWeight: '700' },
    gruppe: { gap: 8 },
    zwischen: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
    chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
    chip: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 6,
      minHeight: treffer.mindest,
      paddingVertical: 8,
      paddingHorizontal: 14,
      borderRadius: radius.pill,
      backgroundColor: colors.surfaceSoft,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
    },
    chipAn: { backgroundColor: colors.accent, borderColor: colors.accent },
    chipText: { color: colors.ink, fontSize: typ.chip, fontWeight: '600' },
    haupt: {
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'center',
      gap: 8,
      minHeight: treffer.mindest,
      paddingVertical: 14,
      borderRadius: radius.control,
      backgroundColor: colors.surfaceSoft,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
    },
    hauptAn: { backgroundColor: colors.accent, borderColor: colors.accent },
    hauptText: { color: colors.ink, fontSize: typ.label, fontWeight: '700' },
  });
