/**
 * Die Geräteseite als Verzeichnis (Punkt 759 der Werkbank).
 *
 * Gemeldet: «Die ganze Seite Einstellungen → Geräte» sei zu kompliziert
 * geworden. Sie war ein Kachelraster wie ein Raum, nur mit allem darin -
 * hundert Kacheln, jede mit Schiebern und Knöpfen, darüber ein
 * Anpassen-Modus, zwei Reihenfolge-Knöpfe und die Gruppensteuerung.
 * Bedient wird aber in den Räumen. Hierher kommt man, um ein Gerät zu
 * finden und einzurichten.
 *
 * Darum eine Liste: je Gerät eine Zeile mit Name, Art, Raum und dem
 * Zustand in einem Wort. Ein Tipp öffnet das Gerät - dort lässt es sich
 * bedienen und anpassen.
 */
import { Ionicons } from '@expo/vector-icons';
import React, { useMemo } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { Entity } from '../api/types';
import { deviceKindIcon, deviceKindLabel } from '../lib/geraeteart';
import { GeraeteSortierung, geraeteAbschnitte, zustandKurz } from '../lib/geraetefilter';
import { Colors, radius, type, useColors } from '../theme';

export function Geraeteliste({
  entities,
  sortierung,
  hidden,
  onOeffnen,
}: {
  /** Schon gefiltert und sortiert. */
  entities: Entity[];
  sortierung: GeraeteSortierung;
  hidden: string[];
  onOeffnen: (entity: Entity) => void;
}) {
  const colors = useColors();
  const styles = useMemo(() => makeStyles(colors), [colors]);
  const abschnitte = useMemo(
    () => geraeteAbschnitte(entities, sortierung, deviceKindLabel),
    [entities, sortierung]
  );
  return (
    <View style={styles.liste}>
      {abschnitte.map((abschnitt) => (
        <View key={abschnitt.key} style={styles.abschnitt}>
          {abschnitt.titel ? (
            <Text style={styles.titel}>
              {abschnitt.titel}
              <Text style={styles.anzahl}>{`  ${abschnitt.geraete.length}`}</Text>
            </Text>
          ) : null}
          <View style={styles.karte}>
            {abschnitt.geraete.map((entity, index) => {
              const zustand = zustandKurz(entity);
              // Was die Überschrift schon sagt, steht nicht noch einmal
              // in der Zeile.
              const unter =
                sortierung === 'art'
                  ? (entity.room ?? 'Ohne Raum')
                  : sortierung === 'gesehen'
                    ? `${deviceKindLabel(entity)} · ${entity.room ?? 'Ohne Raum'}`
                    : deviceKindLabel(entity);
              const versteckt = hidden.includes(entity.id);
              return (
                <Pressable
                  key={entity.id}
                  onPress={() => onOeffnen(entity)}
                  accessibilityRole="button"
                  accessibilityLabel={`${entity.name}, ${unter}${zustand ? `, ${zustand}` : ''}`}
                  style={({ pressed }) => [
                    styles.zeile,
                    index > 0 && styles.trenner,
                    pressed && { opacity: 0.6 },
                  ]}
                >
                  <Ionicons name={deviceKindIcon(entity)} size={18} color={colors.inkSoft} />
                  <View style={styles.mitte}>
                    <Text style={styles.name} numberOfLines={1}>
                      {entity.name}
                    </Text>
                    <Text style={styles.unter} numberOfLines={1}>
                      {unter}
                      {versteckt ? ' · ausgeblendet' : ''}
                    </Text>
                  </View>
                  {zustand ? (
                    <Text
                      style={[styles.zustand, !entity.available && { color: colors.danger }]}
                      numberOfLines={1}
                    >
                      {zustand}
                    </Text>
                  ) : null}
                  <Ionicons name="chevron-forward" size={16} color={colors.inkFaint} />
                </Pressable>
              );
            })}
          </View>
        </View>
      ))}
    </View>
  );
}

const makeStyles = (colors: Colors) =>
  StyleSheet.create({
    liste: { gap: 16, width: '100%', maxWidth: 760 },
    abschnitt: { gap: 6 },
    titel: { color: colors.onGradient, fontSize: type.label, fontWeight: '700', paddingHorizontal: 4 },
    anzahl: { color: colors.onGradientSoft, fontWeight: '400' },
    karte: {
      borderRadius: radius.card,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
      backgroundColor: colors.surface,
      paddingHorizontal: 14,
    },
    zeile: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 11 },
    trenner: { borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: colors.surfaceBorder },
    mitte: { flex: 1, minWidth: 0 },
    name: { color: colors.ink, fontSize: type.label, fontWeight: '600' },
    unter: { color: colors.inkSoft, fontSize: type.detail, marginTop: 1 },
    zustand: { color: colors.inkSoft, fontSize: type.chip, maxWidth: '35%' },
  });
