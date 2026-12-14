import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import { Modal, Pressable, Text, TextInput, View } from 'react-native';

import { Entity } from '../../api/types';
import { Section } from '../../components/Rail';
import {
  GeraeteFilter,
  GeraeteSortierung,
  SORTIERUNGEN,
  passtFilter,
  sortierungsWort,
} from '../../lib/geraetefilter';
import { useColors } from '../../theme';
import { DashboardStile } from './stile';

/**
 * Kopf der Geräteseite: Suchfeld, die vier Filter und die Reihenfolge.
 *
 * Stand bis Punkt 268 der Werkbank mitten in `content()` des Bildschirms.
 * Die Zustände (Suchwort, Filter, Sortierung) bleiben dort, weil die
 * Liste darunter dieselben Werte liest - hier wird nur gezeichnet.
 */
export interface GeraetesucheProps {
  deviceFilter: GeraeteFilter;
  deviceSort: GeraeteSortierung;
  hidden: string[];
  query: string;
  section: Section;
  setDeviceFilter: React.Dispatch<React.SetStateAction<GeraeteFilter>>;
  setDeviceSort: React.Dispatch<React.SetStateAction<GeraeteSortierung>>;
  setQuery: React.Dispatch<React.SetStateAction<string>>;
  setSortOffen: React.Dispatch<React.SetStateAction<boolean>>;
  shown: Entity[];
  sortOffen: boolean;
  styles: DashboardStile;
}

export function Geraetesuche({
  deviceFilter,
  deviceSort,
  hidden,
  query,
  section,
  setDeviceFilter,
  setDeviceSort,
  setQuery,
  setSortOffen,
  shown,
  sortOffen,
  styles,
}: GeraetesucheProps) {
  const colors = useColors();
  return (
    <>
      {section === 'devices' ? (
        <View style={styles.searchRow}>
          <Ionicons name="search" size={16} color={colors.inkFaint} />
          <TextInput
            style={styles.searchInput}
            value={query}
            onChangeText={setQuery}
            placeholder="Gerät, Raum oder Gruppe suchen …"
            placeholderTextColor={colors.inkFaint}
            autoCorrect={false}
            autoCapitalize="none"
            returnKeyType="search"
            clearButtonMode="never"
          />
          {query ? (
            <Pressable
              onPress={() => setQuery('')}
              hitSlop={10}
              accessibilityRole="button"
              accessibilityLabel="Suche löschen"
            >
              <Ionicons name="close-circle" size={18} color={colors.inkFaint} />
            </Pressable>
          ) : null}
        </View>
      ) : null}
      {section === 'devices' ? (
        <>
          {/* Die vier Fragen, mit denen man diese Seite öffnet – als
              Knöpfe statt als Scrollarbeit. Die Zahl sagt gleich, ob
              sich das Antippen lohnt. */}
          <View style={styles.filterRow}>
            {(
              [
                ['offline', 'Nicht erreichbar'],
                ['batterie', 'Batterie'],
                ['ohne-raum', 'Ohne Raum'],
                ['ausgeblendet', 'Ausgeblendet'],
              ] as const
            ).map(([key, label]) => {
              const anzahl = shown.filter((entity) =>
                passtFilter(entity, key, hidden)
              ).length;
              const an = deviceFilter === key;
              if (anzahl === 0 && !an) return null;
              return (
                <Pressable
                  key={key}
                  onPress={() => setDeviceFilter(an ? '' : key)}
                  accessibilityRole="switch"
                  accessibilityState={{ checked: an }}
                  style={[styles.filterChip, an && styles.filterChipOn]}
                >
                  <Text style={[styles.filterChipText, an && styles.filterChipTextOn]}>
                    {label} · {anzahl}
                  </Text>
                </Pressable>
              );
            })}
          </View>
          {/* Die Sortierung in eigener Zeile. Sie stand bisher in
              derselben Reihe, nach hinten geschoben von einem
              `flex: 1`-Abstandhalter - und die Reihe bricht um: Bei
              vier Filtern lagen «Ausgeblendet · 7» und «eigene
              Reihenfolge» in der zweiten Zeile an den beiden Enden,
              mit einer Handbreit Leere dazwischen. Das sah nach
              Fehler aus. Rechts und für sich ist sie ausserdem
              ehrlicher: Sie filtert nichts, sie ordnet.

              Und sie zählt nicht mehr durch: Der Knopf sprang zur
              nächsten von vier Reihenfolgen, und was es überhaupt zu
              holen gibt, sah man nie - man tippte, bis das Richtige
              dastand, und wer eins zu weit kam, tippte dreimal
              weiter. Jetzt geht eine Liste auf, in der die vier mit
              einem Satz dabeistehen. */}
          <Pressable
            onPress={() => setSortOffen(true)}
            accessibilityRole="button"
            accessibilityLabel={`Sortierung: ${sortierungsWort(deviceSort)}. Ändern`}
            style={[styles.filterChip, { alignSelf: 'flex-end' }]}
          >
            <Ionicons name="swap-vertical" size={12} color={colors.ink} />
            <Text style={styles.filterChipText}>{sortierungsWort(deviceSort)}</Text>
          </Pressable>
          <Modal
            visible={sortOffen}
            transparent
            animationType="fade"
            onRequestClose={() => setSortOffen(false)}
          >
            <Pressable style={styles.sortHintergrund} onPress={() => setSortOffen(false)}>
              <Pressable style={styles.sortBlatt} onPress={() => {}}>
                <Text style={styles.sortTitel}>Reihenfolge</Text>
                {SORTIERUNGEN.map((eintrag) => {
                  const an = deviceSort === eintrag.key;
                  return (
                    <Pressable
                      key={eintrag.key}
                      onPress={() => {
                        setDeviceSort(eintrag.key);
                        setSortOffen(false);
                      }}
                      accessibilityRole="radio"
                      accessibilityState={{ selected: an }}
                      style={({ pressed }) => [
                        styles.sortZeile,
                        pressed && { opacity: 0.7 },
                      ]}
                    >
                      <Ionicons
                        name={an ? 'radio-button-on' : 'radio-button-off'}
                        size={18}
                        color={an ? colors.accent : colors.inkFaint}
                      />
                      <View style={{ flex: 1, minWidth: 0 }}>
                        <Text style={[styles.sortWort, an && { color: colors.accent }]}>
                          {eintrag.label}
                        </Text>
                        <Text style={styles.sortHinweis}>{eintrag.hinweis}</Text>
                      </View>
                    </Pressable>
                  );
                })}
              </Pressable>
            </Pressable>
          </Modal>
        </>
      ) : null}
    </>
  );
}
