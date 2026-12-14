import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import React from 'react';
import { Pressable, Text, View } from 'react-native';

import { CommandData, Entity, Scene } from '../../api/types';
import { Section } from '../../components/Rail';
import { SceneRow } from '../../components/SceneRow';
import { MediaPanel } from '../../components/SidePanel';
import { Musikwahl } from '../../hooks/useMusikwahl';
import { bewegungsSignal } from '../../lib/bewegung';
import { raumSymbol } from '../../lib/raum';
import { raumSchleier } from '../../lib/raumkarte';
import { useColors } from '../../theme';
import { ALL_ROOMS } from './raumnamen';
import { DashboardStile } from './stile';

/**
 * Der Kopf eines offenen Zimmers: Name, Zustand, Szenenknöpfe und die
 * Box des Zimmers als Medienplayer.
 *
 * Aus dem Bildschirm herausgelöst mit Punkt 268 der Werkbank. Was der Kopf
 * zeigt (Klima, Bewegung, Schein, Nachbarzimmer), rechnet weiter der
 * Bildschirm aus, weil die Kacheln darunter dieselben Werte brauchen.
 */
export interface RaumkopfProps {
  darfAnpassen: boolean;
  editing: boolean;
  guardedCommand: (
    entityId: string,
    command: string,
    data?: CommandData | undefined
  ) => Promise<void>;
  klima: {
    fuehler: Entity | null;
    temp: string | null;
    feuchteFuehler: Entity | null;
    feuchte: string | null;
    grad: number | null;
    prozent: number | null;
  } | null;
  klimaAufklappen: (fuehler: Entity | null) => void;
  kopfSpieler: Entity | undefined;
  musik: Musikwahl;
  orderScope: string | null;
  raumBewegung: boolean;
  raumKopf: string;
  raumMenue: boolean;
  raumSchein: boolean;
  rest: Entity[];
  room: string;
  roomScenes: Scene[];
  searching: boolean;
  section: Section;
  setRaumMenue: React.Dispatch<React.SetStateAction<boolean>>;
  setRoom: React.Dispatch<React.SetStateAction<string>>;
  styles: DashboardStile;
  szeneAusloesen: (sceneId: string) => void;
  zimmerDanach: string | null;
  zimmerDavor: string | null;
}

export function Raumkopf({
  darfAnpassen,
  editing,
  guardedCommand,
  klima,
  klimaAufklappen,
  kopfSpieler,
  musik,
  orderScope,
  raumBewegung,
  raumKopf,
  raumMenue,
  raumSchein,
  rest,
  room,
  roomScenes,
  searching,
  section,
  setRaumMenue,
  setRoom,
  styles,
  szeneAusloesen,
  zimmerDanach,
  zimmerDavor,
}: RaumkopfProps) {
  const colors = useColors();
  return (
    <>
      {/* Der Raumkopf als Bühne (nach der gewählten Stiltafel):
          «‹ Räume» und ···-Menü in einer schmalen Zeile, darunter der
          Raumname gross mit dem Klima rechts daneben, darunter eine
          Faktenzeile. Dazu das Raumlicht: ein warmer Schein, solange
          im Raum Licht brennt, und das Raumsymbol als Wasserzeichen -
          beides nur Anblick, nie im Weg (pointerEvents none).
          Der Titel bleibt auch im Anpassen-Modus stehen: Gerade dort
          darf man sich nicht im Zimmer irren. */}
      {section === 'home' && room !== ALL_ROOMS ? (
        <View style={styles.raumBuehne}>
          {/* Der Farbton des Zimmers, derselbe wie auf seiner Kachel
              in der Übersicht (lib/raumkarte.ts). Er zieht sich damit
              durch: Man weiss beim Hinsehen, wo man ist, bevor man
              den Namen liest. Ganz blass, denn darüber steht weisse
              Schrift. */}
          <LinearGradient
            colors={raumSchleier(room)}
            style={styles.raumSchein}
            pointerEvents="none"
          />
          {raumSchein ? (
            <LinearGradient
              colors={['rgba(255, 192, 97, 0.20)', 'rgba(255, 192, 97, 0)']}
              style={styles.raumSchein}
              pointerEvents="none"
            />
          ) : null}
          <Ionicons
            name={raumSymbol(room)}
            size={150}
            color={colors.onGradient}
            style={styles.raumWasserzeichen}
            pointerEvents="none"
          />
          {!editing ? (
            <View style={styles.raumKopfzeile}>
              <Pressable
                onPress={() => setRoom(ALL_ROOMS)}
                accessibilityRole="button"
                accessibilityLabel="Zurück zu Räume"
                style={styles.backRow}
              >
                <Ionicons name="chevron-back" size={18} color={colors.onGradient} />
                <Text style={styles.backText}>Räume</Text>
              </Pressable>
              {/* Die Nachbarzimmer als sichtbarer Weg (Punkt 583) -
                  das Wischen dazu sieht niemand. Mit Namen, damit
                  man weiss, wohin es geht, und leiser als «Räume»:
                  Das ist der Abzweig, nicht der Rückweg. */}
              {zimmerDavor || zimmerDanach ? (
                <View style={styles.raumNachbarn}>
                  {zimmerDavor ? (
                    <Pressable
                      onPress={() => setRoom(zimmerDavor)}
                      accessibilityRole="button"
                      accessibilityLabel={`Voriges Zimmer: ${zimmerDavor}`}
                      hitSlop={6}
                      style={styles.raumNachbar}
                    >
                      <Ionicons
                        name="chevron-back"
                        size={14}
                        color={colors.onGradientSoft}
                      />
                      <Text style={styles.raumNachbarText} numberOfLines={1}>
                        {zimmerDavor}
                      </Text>
                    </Pressable>
                  ) : null}
                  {zimmerDanach ? (
                    <Pressable
                      onPress={() => setRoom(zimmerDanach)}
                      accessibilityRole="button"
                      accessibilityLabel={`Nächstes Zimmer: ${zimmerDanach}`}
                      hitSlop={6}
                      style={styles.raumNachbar}
                    >
                      <Text style={styles.raumNachbarText} numberOfLines={1}>
                        {zimmerDanach}
                      </Text>
                      <Ionicons
                        name="chevron-forward"
                        size={14}
                        color={colors.onGradientSoft}
                      />
                    </Pressable>
                  ) : null}
                </View>
              ) : null}
              {/* «Anpassen» und «Reihenfolge» braucht man einmal im
                  Jahr - sie stehen hinter dem ···, nicht vor den
                  Kacheln. */}
              {darfAnpassen || (orderScope && !searching && rest.length > 1) ? (
                <Pressable
                  onPress={() => setRaumMenue((value) => !value)}
                  accessibilityRole="button"
                  accessibilityLabel="Raum einrichten"
                  accessibilityState={{ expanded: raumMenue }}
                  style={styles.raumMenueKnopf}
                >
                  <Ionicons
                    name="ellipsis-horizontal"
                    size={18}
                    color={colors.onGradientSoft}
                  />
                </Pressable>
              ) : null}
            </View>
          ) : null}
          {/* Links Name, Klima, Fakten und Szenen - rechts der
              Medienplayer, in dem Feld, das neben dem Titel sonst
              leer blieb. Wird es eng (Telefon), wickelt die Reihe:
              Der Player rutscht unter die Szenen und nimmt die
              ganze Breite, statt den Titel zu quetschen. */}
          <View style={styles.raumKopfReihe}>
            <View style={styles.raumKopfLinks}>
              {/* Steht rechts der Player (Punkt 755), gehört das Klima
              zum Namen und nicht an den rechten Rand der linken
              Hälfte: Dort stand «24,6°» unmittelbar neben «Radio»
              und «Spotify» und las sich wie ein Teil der Musik. */}
              <View style={[styles.raumHeld, kopfSpieler && styles.raumHeldEng]}>
                <Text style={[styles.raumTitel, { flexShrink: 1 }]} numberOfLines={1}>
                  {room}
                </Text>
                {klima ? (
                  <View style={styles.raumKlimaBlock}>
                    {klima.fuehler && klima.temp ? (
                      <Pressable
                        onPress={() => klimaAufklappen(klima.fuehler)}
                        accessibilityRole="button"
                        accessibilityLabel={`Temperatur ${klima.temp}`}
                      >
                        <Text style={styles.raumKlimaTemp}>{klima.temp}</Text>
                      </Pressable>
                    ) : null}
                    {klima.feuchte ? (
                      <Pressable
                        onPress={() =>
                          klimaAufklappen(klima.feuchteFuehler ?? klima.fuehler)
                        }
                        accessibilityRole="button"
                        accessibilityLabel={`Luftfeuchtigkeit ${klima.feuchte}`}
                      >
                        <Text
                          style={klima.temp ? styles.raumKlimaSub : styles.raumKlimaTemp}
                        >
                          {klima.feuchte}
                        </Text>
                      </Pressable>
                    ) : null}
                  </View>
                ) : null}
              </View>
              {raumKopf || raumBewegung ? (
                <View style={styles.raumFaktenZeile}>
                  {raumKopf ? <Text style={styles.raumFakten}>{raumKopf}</Text> : null}
                  {raumBewegung ? (
                    <View
                      accessibilityRole="image"
                      accessibilityLabel="Bewegung im Raum"
                      style={styles.raumBewegung}
                    >
                      <Ionicons
                        name="walk"
                        size={15}
                        color={bewegungsSignal(colors).farbe}
                      />
                    </View>
                  ) : null}
                </View>
              ) : null}
              {/* Die Szenen des Zimmers gehören hierher, nicht unter die
              Kacheln: Sie sind der erste Griff beim Betreten
              («Kino», «Sternenhimmel»), und man soll ihn nicht
              suchen. Bisher lagen sie an zwei Stellen weiter unten -
              die Szenen des Hubs als Gruppe, die Lichtszenen der
              Bridge als eigene Kategorie hinter allen Geräten. */}
              {roomScenes.length > 0 ? (
                <View style={styles.raumUnterzeile}>
                  <View style={styles.raumSzenen}>
                    <SceneRow scenes={roomScenes} onActivate={szeneAusloesen} />
                  </View>
                </View>
              ) : null}
            </View>
            {/* Der komplette Medienplayer - im Kopf selbst, nicht als
              eigene Karte darunter: Wer ein Zimmer öffnet, will die
              Musik dort sehen und bedienen, wo Name und Szenen
              stehen. Dieselbe Karte, die früher rechts in der Spalte
              stand (Playlist, Sender, Box, Warteschlange,
              Lautstärke), nur ohne Kartenrand und ohne zweiten
              Raumnamen (imKopf). */}
            {kopfSpieler ? (
              <View style={styles.raumMusikkarte}>
                <MediaPanel
                  entity={kopfSpieler}
                  players={musik.players}
                  titel={room}
                  activeDevice={musik.activeDevice}
                  // Dieselbe Wahl wie auf der Startseite: Kennt die
                  // gezeigte Quelle die angetippte Box, zieht die
                  // Musik dorthin um - sonst wechselt nur die Ansicht
                  // (lib/musikwahl.ts).
                  onSelect={musik.waehlen}
                  onCommand={guardedCommand}
                  wunschBox={musik.wunschBox}
                  imKopf
                />
              </View>
            ) : null}
          </View>
        </View>
      ) : null}
    </>
  );
}
