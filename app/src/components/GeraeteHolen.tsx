/**
 * Geräte in ein Zimmer holen – vom Zimmer aus (Punkt 756 der Werkbank).
 *
 * Gemeldet: «Gerät zu einem Raum hinzufügen ist zu kompliziert
 * geworden.» Es gab vier Wege dafür, jeder mit eigener Bedienung, und
 * keiner begann dort, wo man steht, wenn einem ein Gerät fehlt: im
 * Zimmer. Dort sah man nur, was schon darin war.
 *
 * Dieses Blatt ist der eine Weg: eine Liste mit Suche, antippen setzt
 * den Haken, ein Knopf holt alle Markierten auf einmal. Zuoberst, was
 * noch keinen Raum hat – fast immer das Gesuchte.
 */
import { Ionicons } from '@expo/vector-icons';
import React, { useMemo, useState } from 'react';
import { Modal, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';

import { Entity } from '../api/types';
import { holbareGeraete } from '../lib/einrichten';
import { deviceKindIcon, deviceKindLabel } from '../lib/geraeteart';
import { Colors, radius, type, useColors } from '../theme';

import { Tastaturplatz } from './Tastaturplatz';

export function GeraeteHolen({
  visible,
  raum,
  entities,
  onHolen,
  onClose,
}: {
  visible: boolean;
  raum: string;
  entities: Entity[];
  /** Die Markierten ziehen in dieses Zimmer. */
  onHolen: (ids: string[]) => void;
  onClose: () => void;
}) {
  const colors = useColors();
  const styles = useMemo(() => makeStyles(colors), [colors]);
  const [suche, setSuche] = useState('');
  const [gewaehlt, setGewaehlt] = useState<string[]>([]);

  const liste = useMemo(() => holbareGeraete(entities, raum, suche), [entities, raum, suche]);
  const ersteMitRaum = liste.findIndex((eintrag) => eintrag.von !== null);

  const schliessen = () => {
    setSuche('');
    setGewaehlt([]);
    onClose();
  };

  return (
    <Modal visible={visible} animationType="slide" onRequestClose={schliessen}>
      <Tastaturplatz>
      <View style={styles.sheet}>
        <View style={styles.inhalt}>
          <View style={styles.kopf}>
            <Text style={styles.titel} numberOfLines={1}>
              Geräte in «{raum}» holen
            </Text>
            <Pressable onPress={schliessen} accessibilityRole="button" accessibilityLabel="Schliessen" hitSlop={8}>
              <Ionicons name="close" size={26} color={colors.ink} />
            </Pressable>
          </View>
          <View style={styles.suchfeld}>
            <Ionicons name="search" size={16} color={colors.inkSoft} />
            <TextInput
              value={suche}
              onChangeText={setSuche}
              placeholder="Gerät oder Raum suchen …"
              placeholderTextColor={colors.inkFaint}
              autoCorrect={false}
              accessibilityLabel="Gerät suchen"
              style={styles.eingabe}
            />
          </View>
          <ScrollView style={{ flex: 1 }} keyboardShouldPersistTaps="handled">
            {liste.length === 0 ? (
              <Text style={styles.leer}>
                {suche.trim()
                  ? 'Nichts gefunden.'
                  : 'Alle Geräte des Hauses stehen schon in diesem Raum.'}
              </Text>
            ) : null}
            {liste.map((eintrag, index) => {
              const { entity, von } = eintrag;
              const aktiv = gewaehlt.includes(entity.id);
              return (
                <View key={entity.id}>
                  {index === 0 && von === null ? (
                    <Text style={styles.abschnitt}>Noch ohne Raum</Text>
                  ) : null}
                  {index === ersteMitRaum ? (
                    <Text style={styles.abschnitt}>Aus einem anderen Raum zügeln</Text>
                  ) : null}
                  <Pressable
                    onPress={() =>
                      setGewaehlt((prev) =>
                        prev.includes(entity.id)
                          ? prev.filter((id) => id !== entity.id)
                          : [...prev, entity.id]
                      )
                    }
                    accessibilityRole="checkbox"
                    accessibilityState={{ checked: aktiv }}
                    accessibilityLabel={`${entity.name}, ${von ? `aus ${von}` : 'ohne Raum'}`}
                    style={({ pressed }) => [styles.zeile, pressed && { opacity: 0.6 }]}
                  >
                    <Ionicons name={deviceKindIcon(entity)} size={18} color={colors.inkSoft} />
                    <View style={{ flex: 1, minWidth: 0 }}>
                      <Text style={styles.name} numberOfLines={1}>
                        {entity.name}
                      </Text>
                      <Text style={styles.unter} numberOfLines={1}>
                        {deviceKindLabel(entity)}
                        {von ? ` · aus ${von}` : ''}
                      </Text>
                    </View>
                    <Ionicons
                      name={aktiv ? 'checkmark-circle' : 'ellipse-outline'}
                      size={22}
                      color={aktiv ? colors.accent : colors.inkFaint}
                    />
                  </Pressable>
                </View>
              );
            })}
          </ScrollView>
          <Pressable
            onPress={() => {
              onHolen(gewaehlt);
              schliessen();
            }}
            disabled={gewaehlt.length === 0}
            accessibilityRole="button"
            style={({ pressed }) => [
              styles.knopf,
              (pressed || gewaehlt.length === 0) && { opacity: 0.5 },
            ]}
          >
            <Text style={styles.knopfText}>
              {gewaehlt.length === 0
                ? 'Geräte antippen'
                : gewaehlt.length === 1
                  ? '1 Gerät holen'
                  : `${gewaehlt.length} Geräte holen`}
            </Text>
          </Pressable>
        </View>
      </View>
      </Tastaturplatz>
    </Modal>
  );
}

const makeStyles = (colors: Colors) =>
  StyleSheet.create({
    sheet: { flex: 1, backgroundColor: colors.panel, alignItems: 'center' },
    // Auf dem iPad nicht über die ganze Breite: Eine Liste mit dem Haken
    // achthundert Punkte neben dem Namen liest niemand mehr als Zeile.
    inhalt: { flex: 1, width: '100%', maxWidth: 640, padding: 20, paddingTop: 60, gap: 12 },
    kopf: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 12 },
    titel: { color: colors.ink, fontSize: type.cardTitle, fontWeight: '700', flexShrink: 1 },
    suchfeld: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 8,
      paddingHorizontal: 12,
      borderRadius: radius.control,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
    },
    eingabe: { flex: 1, color: colors.ink, fontSize: type.label, paddingVertical: 10 },
    abschnitt: {
      color: colors.inkSoft,
      fontSize: type.detail,
      fontWeight: '700',
      marginTop: 14,
      marginBottom: 2,
    },
    zeile: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 12,
      paddingVertical: 10,
      borderBottomWidth: StyleSheet.hairlineWidth,
      borderBottomColor: colors.surfaceBorder,
    },
    name: { color: colors.ink, fontSize: type.label, fontWeight: '600' },
    unter: { color: colors.inkSoft, fontSize: type.detail, marginTop: 1 },
    leer: { color: colors.inkSoft, fontSize: type.label, paddingVertical: 24, textAlign: 'center' },
    knopf: {
      alignItems: 'center',
      paddingVertical: 13,
      borderRadius: radius.control,
      backgroundColor: colors.accent,
    },
    knopfText: { color: colors.onAccent, fontSize: type.label, fontWeight: '700' },
  });
