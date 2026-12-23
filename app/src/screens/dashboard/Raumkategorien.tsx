import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import { Pressable, Text, View } from 'react-native';

import { CommandData, Entity } from '../../api/types';
import { AllOff } from '../../components/AllOff';
import { useColors } from '../../theme';
import { DashboardStile } from './stile';

/**
 * Ein offenes Zimmer, nach Kategorien gegliedert (Beleuchtung, Storen,
 * Medien …).
 *
 * Aus dem Bildschirm herausgelöst mit Punkt 268 der Werkbank. Die Kachel
 * selbst zeichnet weiter `renderCard` des Bildschirms - sie hängt an
 * Sperren, Rückfragen und Ziehen, die dort wohnen.
 */
export interface RaumkategorienProps {
  cardWidth: number | undefined;
  categories: { items: Entity[]; key: string; label: string }[];
  categorized: boolean;
  expanded: string | null;
  guardedCommand: (
    entityId: string,
    command: string,
    data?: CommandData | undefined
  ) => Promise<void>;
  inRoom: Entity[];
  klima: {
    fuehler: Entity | null;
    temp: string | null;
    feuchteFuehler: Entity | null;
    feuchte: string | null;
    grad: number | null;
    prozent: number | null;
  } | null;
  locked: string[];
  merkeGriff: (titel: string, entityIds: string[]) => Promise<void>;
  messwerte: Entity[];
  renderCard: (
    entity: Entity,
    imRaumblock?: boolean,
    blattBreite?: number | undefined
  ) => React.JSX.Element;
  setExpanded: React.Dispatch<React.SetStateAction<string | null>>;
  styles: DashboardStile;
}

export function Raumkategorien({
  cardWidth,
  categories,
  categorized,
  expanded,
  guardedCommand,
  inRoom,
  klima,
  locked,
  merkeGriff,
  messwerte,
  renderCard,
  setExpanded,
  styles,
}: RaumkategorienProps) {
  const colors = useColors();
  return (
    <>
      {/* Ein Raum: nach Kategorien (Beleuchtung, Store, Medien …). */}
      {categorized ? (
        <>
          {/* Temperatur und Faktenzeile stehen jetzt oben im
              Raumkopf (raumBuehne) - hier bleiben die übrigen
              Messwerte als Chips und die aufgeklappte Fühlerkarte. */}
          {/* Nur wenn wirklich etwas darin steht (Punkt 761): Mit
              Klima im Kopf und keinem weiteren Fühler war das ein
              leerer Kasten - null Punkte hoch, aber mit dem Abstand
              des Behälters davor und danach, also eine leere Zeile
              zwischen Raumkopf und Kacheln. */}
          {messwerte.length > 0 ||
          (klima &&
            expanded !== null &&
            (klima.fuehler?.id === expanded || klima.feuchteFuehler?.id === expanded)) ? (
            <View style={styles.raumKopf}>
              {messwerte.length > 0 ? (
                <View style={styles.filterRow}>
                  {messwerte.map((fuehler) => {
                    const auf = expanded === fuehler.id;
                    return (
                      <Pressable
                        key={fuehler.id}
                        onPress={() =>
                          setExpanded((current) =>
                            current === fuehler.id ? null : fuehler.id
                          )
                        }
                        accessibilityRole="button"
                        accessibilityState={{ expanded: auf }}
                        accessibilityLabel={`${fuehler.name}: ${fuehler.state.state}${fuehler.state.unit ?? ''}`}
                        style={[styles.filterChip, auf && styles.filterChipOn]}
                      >
                        <Text
                          style={[styles.filterChipText, auf && styles.filterChipTextOn]}
                        >
                          {fuehler.name} {String(fuehler.state.state ?? '–')}
                          {fuehler.state.unit ?? ''}
                        </Text>
                      </Pressable>
                    );
                  })}
                </View>
              ) : null}
              {(() => {
                // Auch der Klimafühler klappt hier auf - er steht
                // zwar gross im Kopf, seine Karte (Verlauf) gehört
                // aber zu den anderen Fühlern.
                const auf = [
                  ...messwerte,
                  ...(klima?.fuehler ? [klima.fuehler] : []),
                  ...(klima?.feuchteFuehler ? [klima.feuchteFuehler] : []),
                ].find((fuehler) => fuehler.id === expanded);
                return auf && cardWidth ? renderCard(auf) : null;
              })()}
            </View>
          ) : null}
          <View style={styles.filterRow}>
            <AllOff
              entities={inRoom}
              locked={locked}
              onCommand={guardedCommand}
              onRecordUndo={merkeGriff}
              compact
            />
            {inRoom.some(
              (entity) => entity.kind === 'cover' && entity.commands.includes('open')
            ) ? (
              <>
                <Pressable
                  onPress={() =>
                    inRoom
                      .filter((entity) => entity.kind === 'cover')
                      .forEach((entity) => guardedCommand(entity.id, 'open'))
                  }
                  accessibilityRole="button"
                  style={styles.filterChip}
                >
                  <Ionicons name="arrow-up" size={13} color={colors.ink} />
                  <Text style={styles.filterChipText}>Storen hoch</Text>
                </Pressable>
                <Pressable
                  onPress={() =>
                    inRoom
                      .filter((entity) => entity.kind === 'cover')
                      .forEach((entity) => guardedCommand(entity.id, 'close'))
                  }
                  accessibilityRole="button"
                  style={styles.filterChip}
                >
                  <Ionicons name="arrow-down" size={13} color={colors.ink} />
                  <Text style={styles.filterChipText}>Storen runter</Text>
                </Pressable>
              </>
            ) : null}
          </View>
          {categories.map((group) => (
            <View key={group.key} style={styles.group}>
              <Text style={styles.groupLabel}>
                {group.label}
                {group.items.length > 1 ? (
                  <Text style={styles.groupZahl}> {group.items.length}</Text>
                ) : null}
              </Text>
              <View style={styles.grid}>
                {/* `imRaumblock`: Man steht in einem Zimmer, jede
                    Kachel darin gehört dazu. Ohne das stand unter
                    jedem der sechs Bürolichter noch einmal «Büro» -
                    sechsmal dieselbe Auskunft, und die einzige Stelle
                    im Bild, die den Raum überhaupt nannte. */}
                {cardWidth ? group.items.map((entity) => renderCard(entity, true)) : null}
              </View>
            </View>
          ))}
        </>
      ) : null}
    </>
  );
}
