import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import { Modal, Pressable, Text, View } from 'react-native';
import { Entity, HubSettings } from '../../api/types';
import { DeviceHealth } from '../../components/DeviceHealth';
import { DeviceTools } from '../../components/DeviceTools';
import { GeraeteHolen } from '../../components/GeraeteHolen';
import { Leerzustand } from '../../components/Leerzustand';
import { LightGroups } from '../../components/LightGroups';
import { Section } from '../../components/Rail';
import { ConnectionStatus } from '../../hooks/useHub';
import { leerbild } from '../../lib/leerzustand';
import { useColors } from '../../theme';
import { ALL_ROOMS, NO_ROOM } from './raumnamen';
import { DashboardStile } from './stile';

/**
 * Was unter den Kacheln steht: das Blatt eines Geräts, der leere
 * Zustand, «Gerät hinzufügen» im Zimmer und unten auf der Geräteseite
 * Batterien, Leuchten-Gruppen und Gerätewerkzeuge.
 *
 * Aus dem Bildschirm herausgelöst mit Punkt 268 der Werkbank.
 */
export interface GeraeteseitenfussProps {
  batterienOffen: boolean;
  darfAnpassen: boolean;
  echterRaum: boolean;
  entities: Entity[];
  geraetBlatt: Entity | null;
  groupNames: string[];
  holenOffen: boolean;
  inRoom: Entity[];
  istBesitzer: boolean;
  ohneKachel: boolean;
  reloadScenes: () => void;
  renderCard: (
    entity: Entity,
    imRaumblock?: boolean,
    blattBreite?: number | undefined
  ) => React.JSX.Element;
  room: string;
  roomOrder: string[];
  searching: boolean;
  section: Section;
  setBatterienOffen: React.Dispatch<React.SetStateAction<boolean>>;
  setEntityRoom: (entityId: string, rooms: string[] | null) => Promise<void>;
  setGeraetOffen: React.Dispatch<React.SetStateAction<string | null>>;
  setHolenOffen: React.Dispatch<React.SetStateAction<boolean>>;
  setNote: React.Dispatch<React.SetStateAction<string | null>>;
  setSection: React.Dispatch<React.SetStateAction<Section>>;
  settings: HubSettings;
  shown: Entity[];
  status: ConnectionStatus;
  styles: DashboardStile;
  width: number;
}

export function Geraeteseitenfuss({
  batterienOffen,
  darfAnpassen,
  echterRaum,
  entities,
  geraetBlatt,
  groupNames,
  holenOffen,
  inRoom,
  istBesitzer,
  ohneKachel,
  reloadScenes,
  renderCard,
  room,
  roomOrder,
  searching,
  section,
  setBatterienOffen,
  setEntityRoom,
  setGeraetOffen,
  setHolenOffen,
  setNote,
  setSection,
  settings,
  shown,
  status,
  styles,
  width,
}: GeraeteseitenfussProps) {
  const colors = useColors();
  return (
    <>
      {/* Das Blatt eines Geräts: dieselbe Kachel wie im Raum, mit
          der Zeile «Anpassen» darunter. */}
      {section === 'devices' && geraetBlatt ? (
        <Modal
          visible
          transparent
          animationType="fade"
          onRequestClose={() => setGeraetOffen(null)}
        >
          <Pressable style={styles.sortHintergrund} onPress={() => setGeraetOffen(null)}>
            <Pressable style={styles.geraetBlatt} onPress={() => {}}>
              <View style={styles.geraetBlattKopf}>
                <Text style={styles.sortTitel} numberOfLines={1}>
                  {geraetBlatt.room ?? 'Ohne Raum'}
                </Text>
                <Pressable
                  onPress={() => setGeraetOffen(null)}
                  accessibilityRole="button"
                  accessibilityLabel="Schliessen"
                  hitSlop={10}
                >
                  <Ionicons name="close" size={24} color={colors.ink} />
                </Pressable>
              </View>
              {renderCard(geraetBlatt, false, Math.min(400, width - 84))}
            </Pressable>
          </Pressable>
        </Modal>
      ) : null}

      {/* Leer ist auch ein Zimmer, in dem zwar etwas hängt, aber
          nichts davon eine Kachel bekommt: Fühler und
          Bewegungsmelder stehen im Raumkopf. Ohne diesen Fall
          stünde dort eine weisse Fläche - und die sieht aus wie ein
          Fehler, nicht wie eine Auskunft. */}
      {inRoom.length === 0 || ohneKachel ? (
        <Leerzustand
          bild={leerbild(
            section,
            section === 'home' && room !== ALL_ROOMS && room !== NO_ROOM ? room : null,
            status === 'connected',
            ohneKachel
          )}
          // Im Zimmer öffnet der Knopf die Liste zum Hereinholen -
          // «oder gleich hier» stand schon lange im Text, nur gab
          // es den Weg nicht: Der Knopf sprang zur Geräteseite.
          onAktion={() =>
            darfAnpassen && echterRaum ? setHolenOffen(true) : setSection('devices')
          }
        />
      ) : null}
      {echterRaum ? (
        <GeraeteHolen
          visible={holenOffen}
          raum={room}
          entities={entities}
          onHolen={(ids) => {
            ids.forEach((id) => setEntityRoom(id, [room]));
            setNote(
              ids.length === 1
                ? `1 Gerät steht jetzt in «${room}»`
                : `${ids.length} Geräte stehen jetzt in «${room}»`
            );
          }}
          onClose={() => setHolenOffen(false)}
        />
      ) : null}

      {/* Was man selten braucht, steht unter der Liste (Punkt 759):
          Batterien und Funk, Lampen zusammenfassen, Werkzeuge. */}
      {section === 'devices' && !searching ? (
        <>
          {/* Batterien und Stumme im Detail – vorher unter System,
              also auf dem Bildschirm für den Hub statt dem für die
              Geräte. */}
          <DeviceHealth
            entities={entities}
            offen={batterienOffen}
            onOffen={setBatterienOffen}
          />
        </>
      ) : null}
      {/* Leuchten zusammenfassen prägt die Ansicht für alle im Haus
          und ist damit Einrichtung, nicht Bedienung: Die Karte
          bleibt bei der Besitzerin. Ohne diese Bedingung stand sie
          auch vor Mitbewohnern - mit Knöpfen, die der Hub mit
          «keine Berechtigung» abweist. */}
      {section === 'devices' && istBesitzer && !searching ? (
        <LightGroups
          settings={settings}
          headers={{ Authorization: `Bearer ${settings.token}` }}
          entities={entities}
          rooms={roomOrder}
        />
      ) : null}

      {/* Auch im Anpassen-Modus und beim Suchen da: genau die beiden
          Lagen, aus denen heraus man die Werkzeuge braucht. Wer eine
          Kachel anpasst, richtet ein; wer sucht, hat das Gerät
          gerade gefunden, um das es geht. */}
      {section === 'devices' && istBesitzer ? (
        <DeviceTools
          settings={settings}
          headers={{ Authorization: `Bearer ${settings.token}` }}
          entities={shown}
          // Ersetzen braucht den ganzen Bestand: Das neue Gerät heisst
          // fast nie wie das alte, und wer nach «nuki» sucht, findet
          // ein «Smart Lock Pro» nicht - hätte es dann aber auch nicht
          // zur Auswahl.
          alle={entities}
          rooms={roomOrder}
          groups={groupNames}
          onDone={reloadScenes}
        />
      ) : null}
    </>
  );
}
