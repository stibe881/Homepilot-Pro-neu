import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import { Modal, Pressable, ScrollView, Text, View } from 'react-native';

import { Entity } from '../../api/types';
import { DraggableList } from '../../components/DraggableList';
import { useColors } from '../../theme';
import { DashboardStile } from './stile';

/**
 * Das Blatt zum Ordnen der Kacheln: eine Liste zum Ziehen.
 *
 * Aus dem Bildschirm herausgelöst mit Punkt 268 der Werkbank. Ob es offen
 * ist und wohin die Reihenfolge geschrieben wird, entscheidet weiter der
 * Bildschirm - `orderScope` hängt an Bereich und Zimmer.
 */
export interface ReihenfolgeblattProps {
  byOrder: (a: Entity, b: Entity) => number;
  orderScope: string | null;
  ordnenZieht: boolean;
  reorderOpen: boolean;
  setOrder: (scope: string, ids: string[]) => void;
  setOrdnenZieht: React.Dispatch<React.SetStateAction<boolean>>;
  setReorderOpen: React.Dispatch<React.SetStateAction<boolean>>;
  shown: Entity[];
  styles: DashboardStile;
}

export function Reihenfolgeblatt({
  byOrder,
  orderScope,
  ordnenZieht,
  reorderOpen,
  setOrder,
  setOrdnenZieht,
  setReorderOpen,
  shown,
  styles,
}: ReihenfolgeblattProps) {
  const colors = useColors();
  return (
    <>
      {/* Die zwei Schalter für die Reihenfolge - Kacheln nach
          Tageszeit und Räume nach Nutzung - standen hier, als zwei
          breite Zeilen über den Raumkacheln. Sie wohnen jetzt in
          den Kontoeinstellungen unter «Kacheln»: Eine Reihenfolge
          stellt man einmal ein, und bis dahin nahmen sie auf der
          Seite, auf der man ein Zimmer sucht, den Platz von zwei
          Raumkacheln weg. Was sie bewirken, steht unverändert in
          lib/tageszeit.ts und in der Sortierung der Raumliste. */}
      <Modal
        visible={reorderOpen}
        animationType="slide"
        onRequestClose={() => setReorderOpen(false)}
      >
        <View style={styles.reorderSheet}>
          <View style={styles.reorderHead}>
            <Text style={styles.reorderTitle}>Reihenfolge</Text>
            <Pressable onPress={() => setReorderOpen(false)} accessibilityLabel="Fertig">
              <Ionicons name="checkmark" size={26} color={colors.ink} />
            </Pressable>
          </View>
          <Text style={styles.reorderHint}>
            Am Griff ☰ ziehen, um die Kacheln umzusortieren. Die Reihenfolge gilt für diese
            Ansicht und wird bei deinem Benutzer gespeichert – sie erscheint so auf allen
            deinen Geräten.
          </Text>
          <ScrollView
            contentContainerStyle={{ paddingBottom: 40 }}
            scrollEnabled={!ordnenZieht}
          >
            <DraggableList
              onDragging={setOrdnenZieht}
              // Bewusst die ungefilterte Liste: sortiert wird immer über
              // alle Geräte der Ansicht, auch wenn gerade gesucht wurde.
              items={[...shown]
                .sort(byOrder)
                .map((entity) => ({ id: entity.id, name: entity.name }))}
              onReorder={(ids) => (orderScope ? setOrder(orderScope, ids) : undefined)}
            />
          </ScrollView>
        </View>
      </Modal>
    </>
  );
}
