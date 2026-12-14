import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import { Modal, Pressable, ScrollView, Text, View } from 'react-native';

import { DraggableList } from '../../components/DraggableList';
import { Section } from '../../components/Rail';
import { RoomTabs } from '../../components/RoomTabs';
import { alphabetisch } from '../../lib/raum';
import { useColors } from '../../theme';
import { ALL_ROOMS } from './raumnamen';
import { DashboardStile } from './stile';

/**
 * Im Anpassen-Zustand der Raumübersicht: die Raumreiter und «Räume
 * ordnen» samt dem Blatt dazu.
 *
 * Aus dem Bildschirm herausgelöst mit Punkt 268 der Werkbank.
 */
export interface RaeumeOrdnenProps {
  editing: boolean;
  ordnenZieht: boolean;
  room: string;
  rooms: string[];
  roomsReorderOpen: boolean;
  section: Section;
  setOrder: (scope: string, ids: string[]) => void;
  setOrdnenZieht: React.Dispatch<React.SetStateAction<boolean>>;
  setRoom: React.Dispatch<React.SetStateAction<string>>;
  setRoomsReorderOpen: React.Dispatch<React.SetStateAction<boolean>>;
  styles: DashboardStile;
}

export function RaeumeOrdnen({
  editing,
  ordnenZieht,
  room,
  rooms,
  roomsReorderOpen,
  section,
  setOrder,
  setOrdnenZieht,
  setRoom,
  setRoomsReorderOpen,
  styles,
}: RaeumeOrdnenProps) {
  const colors = useColors();
  return (
    <>
      {section === 'home' && editing && rooms.length > 0 ? (
        <>
          <RoomTabs rooms={rooms} active={room} onSelect={setRoom} />
          <Pressable
            onPress={() => setRoomsReorderOpen(true)}
            accessibilityRole="button"
            style={({ pressed }) => [styles.reorderButton, pressed && { opacity: 0.8 }]}
          >
            <Ionicons name="swap-vertical" size={16} color={colors.onGradient} />
            <Text style={styles.reorderText}>Räume ordnen</Text>
          </Pressable>
          <Modal
            visible={roomsReorderOpen}
            animationType="slide"
            onRequestClose={() => setRoomsReorderOpen(false)}
          >
            <View style={styles.reorderSheet}>
              <View style={styles.reorderHead}>
                <Text style={styles.reorderTitle}>Räume ordnen</Text>
                <Pressable
                  onPress={() => setRoomsReorderOpen(false)}
                  accessibilityLabel="Fertig"
                >
                  <Ionicons name="checkmark" size={26} color={colors.ink} />
                </Pressable>
              </View>
              <Text style={styles.reorderHint}>
                Am Griff ☰ ziehen – am besten in der Reihenfolge, in der man durch die
                Wohnung geht. Gilt für alle im Haus; ohne eigene Reihenfolge zählt die aus
                der config.yaml.
              </Text>
              {/* Wer siebzehn Räume von Hand sortiert hat und einen
                  sucht, will einmal Ordnung nach dem Alphabet - statt
                  siebzehnmal zu ziehen. Danach lässt sich weiter von
                  Hand schieben; es ist ein Anfang, kein Modus. */}
              <Pressable
                onPress={() =>
                  setOrder(
                    'raeume',
                    alphabetisch(rooms.filter((name) => name !== ALL_ROOMS))
                  )
                }
                accessibilityRole="button"
                style={({ pressed }) => [
                  styles.alphabetKnopf,
                  pressed && { opacity: 0.75 },
                ]}
              >
                <Ionicons name="text-outline" size={15} color={colors.ink} />
                <Text style={styles.alphabetText}>Nach Alphabet</Text>
              </Pressable>
              <ScrollView
                contentContainerStyle={{ paddingBottom: 40 }}
                scrollEnabled={!ordnenZieht}
              >
                <DraggableList
                  onDragging={setOrdnenZieht}
                  items={rooms
                    .filter((name) => name !== ALL_ROOMS)
                    .map((name) => ({ id: name, name }))}
                  onReorder={(names) => setOrder('raeume', names)}
                />
              </ScrollView>
            </View>
          </Modal>
        </>
      ) : null}
    </>
  );
}
