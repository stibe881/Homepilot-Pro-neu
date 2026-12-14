import React from 'react';
import { View } from 'react-native';

import { CommandData, Entity, HubSettings, Scene } from '../../api/types';
import { Grundriss } from '../../components/Grundriss';
import { RoomCard } from '../../components/RoomCard';
import { kachelBreite, raumSpalten } from '../../lib/raster';
import { HousePrefs } from '../../hooks/usePrefs';
import { imRaum } from '../../lib/raum';
import { klimaGeraeteImRaum } from '../../lib/raumkarte';
import { szenenFuerKachel } from '../../lib/szenen';
import { space } from '../../theme';
import { ALL_ROOMS, NO_ROOM } from './raumnamen';
import { DashboardStile } from './stile';

/**
 * «Räume»: der Grundriss (wenn eingeschaltet) und eine Kachel je Zimmer.
 *
 * Aus dem Bildschirm herausgelöst mit Punkt 268 der Werkbank. Wie viele
 * Kacheln nebeneinander stehen, rechnet `raumSpalten` in `lib/raster.ts`.
 */
export interface RaumuebersichtProps {
  activateScene: (sceneId: string) => Promise<void>;
  darfAnpassen: boolean;
  entities: Entity[];
  gridWidth: number;
  guardedCommand: (
    entityId: string,
    command: string,
    data?: CommandData | undefined
  ) => Promise<void>;
  hasRail: boolean;
  prefs: HousePrefs;
  raumbildUrl: (name: string) => string | null;
  rooms: string[];
  roomTiles: boolean;
  scenes: Scene[];
  setBildFuer: React.Dispatch<React.SetStateAction<string | null>>;
  setMusikBlattRaum: React.Dispatch<React.SetStateAction<string | null>>;
  setRemoteFuer: React.Dispatch<React.SetStateAction<string | null>>;
  setRoom: React.Dispatch<React.SetStateAction<string>>;
  settings: HubSettings;
  shown: Entity[];
  styles: DashboardStile;
}

export function Raumuebersicht({
  activateScene,
  darfAnpassen,
  entities,
  gridWidth,
  guardedCommand,
  hasRail,
  prefs,
  raumbildUrl,
  rooms,
  roomTiles,
  scenes,
  setBildFuer,
  setMusikBlattRaum,
  setRemoteFuer,
  setRoom,
  settings,
  shown,
  styles,
}: RaumuebersichtProps) {
  return (
    <>
      {/* Der Grundriss über den Raumkacheln - nur wenn dieses Gerät
          ihn eingeschaltet hat (Einstellungen, beim App-Symbol).
          Zusätzlich statt anstelle der Kacheln: Der Plan beantwortet
          «was brennt da hinten?», die Kacheln bleiben der Weg in
          die volle Raumansicht. */}
      {roomTiles && gridWidth > 0 && settings.grundriss ? (
        <Grundriss
          settings={settings}
          entities={shown}
          darfAnpassen={darfAnpassen}
          onCommand={(entityId, command) => guardedCommand(entityId, command)}
          width={gridWidth}
        />
      ) : null}

      {/* «Räume»: eine Kachel je Raum mit den Geräten darin. */}
      {roomTiles && gridWidth > 0 ? (
        <View style={[styles.grid, { marginTop: 8 }]}>
          {rooms
            .filter((name) => name !== ALL_ROOMS)
            .map((name) => ({
              name,
              items: shown.filter((entity) => imRaum(entity, name)),
              // Temperatur und Feuchte aus allen Geräten des
              // Zimmers, nicht nur den gezeigten: Wer den Fühler
              // ausblendet, hat ihn nicht aus dem Raum genommen.
              klima: klimaGeraeteImRaum(entities, name),
            }))
            .concat(
              shown.some((entity) => !entity.room)
                ? [
                    {
                      name: NO_ROOM,
                      items: shown.filter((entity) => !entity.room),
                      klima: klimaGeraeteImRaum(entities, null),
                    },
                  ]
                : []
            )
            .filter((tile) => tile.items.length > 0)
            .map((tile) => (
              <RoomCard
                key={tile.name}
                name={tile.name}
                items={tile.items}
                klimaGeraete={tile.klima}
                width={kachelBreite(gridWidth, raumSpalten(gridWidth, hasRail), space.gap)}
                imageUri={raumbildUrl(tile.name)}
                onOpen={() => setRoom(tile.name)}
                // Wer hier wohnt, darf das Bild setzen - dieselbe
                // Fähigkeit wie beim Namen eines Geräts. «Weitere»
                // ist kein Zimmer und bekommt darum keines.
                onLongPress={
                  darfAnpassen && tile.name !== NO_ROOM
                    ? () => setBildFuer(tile.name)
                    : undefined
                }
                onAction={(aktion) => {
                  // Musik schaltet nicht mehr blind Play/Pause: Der
                  // Knopf öffnet den Player der Startseite, mit der
                  // Box dieses Raums vorgewählt (MusikBlatt.tsx).
                  if (aktion.art === 'musik') {
                    setMusikBlattRaum(tile.name);
                    return;
                  }
                  // Und der Fernseher öffnet die Fernbedienung -
                  // aus demselben Grund: Wer ihn antippt, will
                  // umschalten, nicht bloss einschalten. Beim
                  // Cast-Zwilling ist es die Fernbedienung des
                  // Android-TV-Geräts daneben (lib/raumkarte.ts:
                  // fernbedienungFuer).
                  const fernbedienung = aktion.fernbedienungId ?? aktion.id;
                  if (aktion.oeffnet === 'fernbedienung' && fernbedienung) {
                    setRemoteFuer(fernbedienung);
                    return;
                  }
                  aktion.befehle.forEach((befehl) =>
                    guardedCommand(befehl.entityId, befehl.command)
                  );
                }}
                scenes={szenenFuerKachel(scenes, entities, tile.name)}
                onScene={activateScene}
                knoepfeAuswahl={prefs.raumKnoepfe?.[tile.name]}
              />
            ))}
        </View>
      ) : null}
    </>
  );
}
