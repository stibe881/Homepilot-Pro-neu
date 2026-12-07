import { Ionicons } from '@expo/vector-icons';
import React, { useMemo, useRef, useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';

import { MAX_SCHRIFT } from '../lib/schrift';

import Svg, { Polyline } from 'react-native-svg';

import { CommandData, Entity, KalenderEintrag } from '../api/types';
import { Doppelaktion, FENSTER_MS, merkbar } from '../lib/doppeltipp';
import { Reihe, linienPunkte } from '../lib/funkenlinie';
import { istGrill } from '../lib/grillziel';
import { istKlimaFuehler } from '../lib/klimachip';
import { istKontakt, kontaktArt } from '../lib/offen';
import { abschaltSatz } from '../lib/abschaltung';
import { altZusatz, deckkraft, frische } from '../lib/altwert';
import { offlineSatz } from '../lib/funkstille';
import { uebernahmeZeile, zustandsText } from '../lib/haushalt';
import { KachelEintrag, kachelAktionen } from '../lib/kachelmenue';
import { istSyncBox, syncKachelZeile } from '../lib/syncbox';
import { zustandName } from '../lib/hausmusik';
import { hatWarteschlange } from '../lib/musikliste';
import { lichtkachel, lichtschein } from '../lib/lichtfarbe';
import { szenenfarbe } from '../lib/szenenfarbe';
import { ketteSatz, ursacheSatz } from '../lib/ursache';
import { belegungZeile, TasterBelegung } from '../lib/verweise';
import { zaehlbar } from '../lib/zaehlung';
import { useJetzt } from '../hooks/useRestzeit';
import { useColors, useTyp } from '../theme';
import { warnZahl, warnZahlSatz } from '../lib/warnzeile';
import { Bar } from './Bar';
import { Card, CardHead, PowerButton } from './Card';
import { faelltAuf, standZeile, unbestaetigtZeile } from '../lib/kachelstand';
import { Musikliste } from './Musikliste';
import { ColorRow } from './ColorRow';
import { Lichtblatt } from './Lichtblatt';
import { Syncblatt } from './Syncblatt';
import { Sky } from './CoverVisual';
import {
  deviceKindLabel,
  isTelevision,
  kachelHerkunft,
  zeigtStopp,
  artWaehlbar,
  deviceKindIcon,
} from '../lib/geraeteart';
import { medienSchalter } from '../lib/medienschalter';
import { musiklisteMoeglich } from '../lib/blattgrund';
import { fernbedienungMoeglich, tvKopf, tvTeile } from '../lib/fernsehkachel';
import { TvApps, appsOf } from './TvApps';
import { TvVolume } from './TvVolume';
import { TvSleep } from './TvSleep';
import { TvRemote } from './TvRemote';
import { TvSteuerkreuz } from './TvSteuerkreuz';
import {
  AnpassenBlatt,
  BatterietypWahl,
  GeraeteartWahl,
  GroupPicker,
  KachelMenue,
  RenameDialog,
  RoomPicker,
  batterietypZeile,
} from './entity/anpassen';
import { hatBatterie } from '../lib/batterien';
import {
  CameraSnapshot,
  CoverBody,
  KameraKachel,
  GrillBody,
  LockBody,
  VacuumBody,
} from './entity/koerper';
import { Fortschritt } from './entity/Fortschritt';
import { KachelDruck } from './entity/kacheldruck';
import { Wischdimmer } from './entity/wischdimmer';
import { MediaButton, RadioPanel, ShuffleRepeat, SpotifyPanel } from './entity/medien';
import { MedienExtras } from './entity/medienextras';
import { makeStyles } from './entity/stil';
import { Zustandspunkt } from './Zustandspunkt';
import { raeumeVon } from '../lib/raum';

/** Was in der Anpassen-Zeile neben «Raum» steht (rein, testbar).
 *
 * Ein Gerät kann für mehrere Zimmer zählen (Punkt 539). Alle
 * hinzuschreiben sprengt die Zeile - «Bad +1» sagt, dass es mehr als
 * eines ist, und welche, sieht man beim Öffnen. */
export function raumWert(entity: Entity): string {
  const zimmer = raeumeVon(entity);
  if (zimmer.length === 0) return 'Kein Raum';
  if (zimmer.length === 1) return zimmer[0];
  return `${zimmer[0]} +${zimmer.length - 1}`;
}
import {
  Bewegungsmarke,
  BigValue,
  Pill,
  clock,
  eventTime,
  format,
  severityColor,
  sinceLabel,
} from './entity/teile';

/** Die kleine Linie unter dem Messwert – Richtung, keine Achsen. */
function Funkenlinie({ reihe, breite }: { reihe: Reihe | undefined; breite: number }) {
  const colors = useColors();
  const punkte = linienPunkte(reihe, Math.max(40, breite), 18);
  if (!punkte) return null;
  return (
    <Svg
      width={Math.max(40, breite)}
      height={18}
      style={{ marginTop: 4 }}
      accessibilityLabel="Verlauf der letzten Stunden"
    >
      <Polyline
        points={punkte}
        fill="none"
        stroke={colors.accent}
        strokeWidth={2}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </Svg>
  );
}

interface Props {
  entity: Entity;
  /** Antwortet der Hub gerade? Ohne Verbindung zeigt die Kachel den
   *  letzten bekannten Stand - und sagt es auch (Punkt 271 der
   *  Werkbank, lib/altwert.ts). Vorher stand die Auskunft nur als
   *  Banner ganz oben, und wer die Kachel ansieht - dafür ist sie da -
   *  las eine Behauptung über jetzt. */
  verbunden?: boolean;
  /** Die letzten Stunden des Messwerts – [Unix-Sekunden, Wert]. */
  trend?: Reihe;
  /** Die gemerkte Doppeltipp-Aktion dieses Geräts (lib/doppeltipp.ts). */
  doppelAktion?: Doppelaktion | null;
  /** Beschriftung fürs Kachelmenü («Doppeltipp merken: 40 %»). */
  doppelLabel?: string | null;
  /** Merken bzw. vergessen - null heisst vergessen. */
  onDoppeltipp?: (aktion: Doppelaktion | null) => void;
  /** «Sag mir später Bescheid» – ohne diesen Griff gibt es den Eintrag
   *  im Kachelmenü nicht. */
  onErinnern?: () => void;
  width: number;
  onCommand: (command: string, data?: CommandData) => void;
  /** Kommando unterwegs – die Kachel zeigt das, statt still zu wirken. */
  pending?: boolean;
  /** Strompreis für die Kostenanzeige, z.B. 0.32 */
  pricePerKwh?: number;
  currency?: string;
  /** Anpassen-Modus: zeigt Knöpfe für Favorit und Ausblenden. */
  editing?: boolean;
  favorite?: boolean;
  hidden?: boolean;
  onToggleFavorite?: () => void;
  onToggleHidden?: () => void;
  /** Anpassen-Modus: Gerät sperren – schaltet nur nach Rückfrage. */
  locked?: boolean;
  onToggleLocked?: () => void;
  /** Zählt dieses Gerät in der «3 an» der Kopfzeile nicht mit? Umlegen
   *  geht über den langen Druck (siehe lib/zaehlung.ts). */
  ungezaehlt?: boolean;
  onToggleUngezaehlt?: () => void;
  /** Steht die Kachel schon unter der Überschrift ihres Zimmers, ist der
   *  Raumname auf ihr eine Wiederholung. Dann tritt die Integration an
   *  seine Stelle – die sagt wenigstens etwas Neues. */
  imRaumblock?: boolean;
  /** Anpassen-Modus: Raum dieser Kachel setzen. */
  rooms?: string[];
  /** Alle Zimmer, für die das Gerät zählen soll - das erste ist
   *  sein Standort (Punkt 539). Leer nimmt es aus allen. */
  onSetRoom?: (rooms: string[] | null) => void;
  /** Gerät umbenennen – im Anpassen-Modus über den Stift, sonst über
   *  einen langen Druck auf die Kachel.
   *
   *  Gesetzt nur, wo es auch erlaubt ist: Der Name gilt fürs ganze Haus,
   *  der Hub verlangt dafür `edit_config`. Wer die Fähigkeit nicht hat,
   *  bekommt hier nichts – besser als ein Knopf, der ein «nicht erlaubt»
   *  einträgt. */
  onRename?: (name: string) => void;
  /** Nur für Szenen einer Integration (Hue): «Bleibt aktiv» umlegen.
   *  Fehlt er, steht die Zeile nicht im Anpassen-Blatt. */
  onSceneToggles?: (value: boolean) => void;
  /** Nur für Temperatur- und Feuchtefühler: «Gilt für - nur diesen Raum»
   *  umlegen. Fehlt er, steht die Zeile nicht im Anpassen-Blatt. */
  onRoomOnly?: (value: boolean) => void;
  /** Nur für Fenster- und Türkontakte: «Kontakt an - Fenster/Türe»
   *  umlegen. Fehlt er, steht die Zeile nicht im Anpassen-Blatt. */
  onContactKind?: (value: 'window' | 'door') => void;
  /** Batterietyp setzen (Punkt 633) - null heisst «unbekannt». */
  onBatteryType?: (value: string | null) => void;
  /** Die Art eines Lichts oder Schalters setzen (Punkt 757) - null
   *  heisst «wie gemeldet». */
  onDeviceArt?: (value: string | null) => void;
  /** Anpassen-Modus: Gerät einer Gruppe zuordnen (oder lösen). */
  groups?: string[];
  onSetGroup?: (group: string | null) => void;
  /** Fragt die Türe vor dem Öffnen nach? Haushaltsweite Einstellung;
   *  fehlt sie, wird gefragt (siehe lib/tuerbestaetigung.ts). */
  doorConfirm?: boolean;
  /** Bis zu zwei Szenen fürs Fernbedienungs-Blatt (Punkt 646,
   *  lib/fernbedienungsszenen.ts) - der Film beginnt, das Licht ist
   *  noch hell, der Griff gehört neben die Tasten. */
  szenen?: { id: string; name: string }[];
  onSzene?: (sceneId: string) => void;
  /** Sensorkacheln lassen sich antippen und zeigen dann ihren Verlauf. */
  onPress?: () => void;
  /** Grillkacheln: die Kerntemperatur-Ziele je Fühlernummer (Punkt 554).
   *  Gehalten in DashboardScreen, damit Kachel und Grillblatt dasselbe
   *  sagen. */
  grillziele?: Record<string, number>;
  /** Langes Drücken: Vorschau mit Verlauf – überall, nicht nur unter
   *  Geräte. «Warum ging das um drei Uhr an?» stellt sich dort, wo man
   *  die Kachel sieht. */
  onLongPress?: () => void;
  chart?: React.ReactNode;
  /** Kamerakacheln: URL des Schnappschuss-Endpunkts (inkl. Token). */
  snapshotUri?: string;
  /** Storen-Kacheln: aktuelle Wetterlage für den Himmel hinter dem Fenster. */
  sky?: Sky;
  /** Name der zusammengefassten Leuchte, in der dieses Licht aufgeht.
   *
   *  Unter Geräte ist ein solcher Spot sonst nicht von einer einzelnen
   *  Lampe zu unterscheiden – und man wundert sich, warum er im Raum
   *  fehlt und beim Schalten der Leuchte mitgeht. */
  partOf?: string | null;
  /** «in 2 Abläufen und 1 Szene» – antippbar, führt zu den Abläufen.
   *  Nur auf der Geräteseite gesetzt: Wer vor einer Lampe steht, die von
   *  selbst angeht, soll den Urheber finden, ohne alles durchzulesen. */
  usedIn?: string;
  onUsedIn?: () => void;
  /** Nur Taster: was welcher Druck auslöst (Punkt 629, lib/verweise.ts,
   *  tasterBelegung). Ein Tipp darauf führt zu den Abläufen. */
  belegung?: TasterBelegung[];
  onBelegung?: () => void;
}

/** Warnstufen brauchen je nach Palette andere Farben. */
/** Unter dieser Kachelbreite steht der Name unter Feld und Schalter
 *  statt dazwischen (Punkt 761) - zwei Spalten auf dem Telefon sind
 *  rund 160 Punkte, drei auf dem iPad rund 340. */
const KOPF_SCHMAL = 230;

export function EntityCard({
  entity,
  verbunden = true,
  trend,
  doppelAktion,
  doppelLabel,
  onDoppeltipp,
  width,
  onCommand,
  pending,
  pricePerKwh,
  currency = 'CHF',
  editing,
  favorite,
  hidden,
  onToggleFavorite,
  onToggleHidden,
  locked,
  onToggleLocked,
  ungezaehlt,
  onToggleUngezaehlt,
  imRaumblock,
  rooms,
  onSetRoom,
  onRename,
  onSceneToggles,
  onRoomOnly,
  onContactKind,
  onBatteryType,
  onDeviceArt,
  groups,
  onSetGroup,
  doorConfirm,
  szenen,
  onSzene,
  onPress,
  grillziele,
  onLongPress,
  chart,
  snapshotUri,
  sky,
  partOf,
  usedIn,
  onUsedIn,
  belegung,
  onBelegung,
  onErinnern,
}: Props) {
  const colors = useColors();
  // Am Wandpanel grösser (Punkt 445 der Werkbank): Die Kachel ist das,
  // was man dort aus zwei Metern liest - eine 13-Punkt-Zeile ist an der
  // Wand ein grauer Strich.
  const typ = useTyp();
  const styles = useMemo(() => makeStyles(colors, typ), [colors, typ]);
  const [remoteOpen, setRemoteOpen] = useState(false);
  // Helligkeit unter dem Finger, solange über die Kachel gestrichen wird
  // (components/entity/wischdimmer.tsx). null heisst: der Hub führt.
  const [wischWert, setWischWert] = useState<number | null>(null);
  // Nach einem Streichen kommt trotzdem noch ein Druck an: Die Geste
  // wurde dem Schalter darunter zwar weggenommen, aber er meldet beim
  // Loslassen dennoch einen Tipp - im Browser gemessen, die Lampe ging
  // nach dem Dimmen sofort wieder aus. Diese Fahne verschluckt genau
  // diesen einen Druck.
  const gewischt = useRef(false);
  // Was als Nächstes läuft – hinter Cover und Titel der Musikkachel.
  const [listeOffen, setListeOffen] = useState(false);
  const [roomPickerOpen, setRoomPickerOpen] = useState(false);
  const [blattOffen, setBlattOffen] = useState(false);
  const [renameOpen, setRenameOpen] = useState(false);
  // Punkt 633: die Wahl des Batterietyps aus dem Anpassen-Blatt.
  const [batterieWahl, setBatterieWahl] = useState(false);
  // Punkt 757: «Was ist das?» - Drucker statt Licht.
  const [artWahl, setArtWahl] = useState(false);
  const [menueOffen, setMenueOffen] = useState(false);
  // Das Lichtblatt (Punkt 649) - grosser Regler, Farbe, Weisston.
  const [lichtOffen, setLichtOffen] = useState(false);
  // Das Blatt der Hue Sync Box (Punkt 751) - Eingang, Modus, Helligkeit.
  const [syncOffen, setSyncOffen] = useState(false);
  const [groupPickerOpen, setGroupPickerOpen] = useState(false);
  const isOn = entity.state.state === 'on';

  // Was ein langer Druck anbietet. Im Anpassen-Modus nichts: Dort hält
  // dieselbe Geste die Kachel zum Verschieben fest, und die Knöpfe für
  // Name, Raum und Gruppe stehen ohnehin offen auf der Kachel.
  const aktionen = editing
    ? []
    : kachelAktionen({
        // Nur wo es etwas einzustellen gibt: Ein Licht, das bloss an und
        // aus kann, braucht kein Blatt mit einem Regler ohne Weg.
        licht:
          entity.kind === 'light' &&
          (entity.commands.includes('set_brightness') ||
            entity.commands.includes('set_color') ||
            entity.commands.includes('set_color_temp')),
        sync: istSyncBox(entity),
        umbenennen: Boolean(onRename),
        // Dieselbe Berechtigung wie beim Umbenennen: Die Sperre gilt fürs
        // ganze Haus, und der Hub führt sie in den Haus-Einstellungen.
        sperren: Boolean(onRename && onToggleLocked),
        gesperrt: Boolean(locked),
        // Nur Licht und Schalter: Etwas anderes zählt die Kopfzeile nicht.
        zaehlung: Boolean(onToggleUngezaehlt) && zaehlbar(entity),
        ungezaehlt: Boolean(ungezaehlt),
        verlauf: Boolean(onLongPress),
        erinnern: Boolean(onErinnern),
        // Stern und Raum direkt im Menü (Punkt 521) - das Blatt bleibt
        // für alles, was seltener ist.
        favorit: Boolean(onToggleFavorite),
        istFavorit: Boolean(favorite),
        // Nur wo das Raumblatt auch gezeichnet wird - siehe unten.
        raum: Boolean(onSetRoom && rooms),
        // Nur wo es etwas zu merken gibt und wer schalten darf.
        doppeltipp: onDoppeltipp ? doppelLabel : null,
      });
  const fuehreAus = (eintrag: KachelEintrag) => {
    setMenueOffen(false);
    if (eintrag.id === 'licht') setLichtOffen(true);
    if (eintrag.id === 'sync') setSyncOffen(true);
    if (eintrag.id === 'umbenennen') setRenameOpen(true);
    if (eintrag.id === 'sperren') onToggleLocked?.();
    if (eintrag.id === 'zaehlung') onToggleUngezaehlt?.();
    if (eintrag.id === 'verlauf') onLongPress?.();
    if (eintrag.id === 'erinnern') onErinnern?.();
    if (eintrag.id === 'favorit') onToggleFavorite?.();
    if (eintrag.id === 'raum') setRoomPickerOpen(true);
    if (eintrag.id === 'doppeltipp') {
      // Steht schon dasselbe gemerkt, ist der Eintrag das Vergessen -
      // die Beschriftung sagt es, und lib/doppeltipp entscheidet es.
      onDoppeltipp?.(
        doppelLabel?.startsWith('Doppeltipp (') ? null : merkbar(entity)
      );
    }
  };

  // Ein Eintrag braucht keine Auswahl - eine Liste mit einer Zeile wäre
  // ein Klick mehr für nichts. Für alle, die nicht umbenennen dürfen,
  // bleibt der lange Druck damit genau das, was er war.
  const langerDruck =
    aktionen.length === 0
      ? undefined
      : aktionen.length === 1
        ? () => fuehreAus(aktionen[0])
        : () => setMenueOffen(true);

  // Was auf der Kachel steht und was das Blatt anbietet, kommt aus
  // derselben Quelle - sonst sagt die Zeile «Favorit» und im Blatt ist
  // der Stern leer.
  const stand = {
    room: entity.room,
    group: entity.group,
    favorite,
    hidden,
    locked,
    ungezaehlt,
  };

  // Woher das Gerät kommt - Raum, Art oder «ohne Raum»; die Regel und
  // ihr Grund stehen in lib/geraeteart.ts (kachelHerkunft). Früher stand
  // hier ersatzweise die Anbindung, und «overkiz» unter zwei von sechs
  // Storen sah aus wie eine willkürliche Ausnahme.
  // Läuft eine Frist, ist sie die Auskunft - «geht in 12 Min aus» sagt
  // mehr als «tuya» oder der Raumname, den die Kachel ohnehin trägt.
  // Getickt wird nur, solange wirklich eine läuft (hooks/useRestzeit.ts).
  const jetzt = useJetzt(typeof entity.state.off_at === 'number');
  const restzeit = abschaltSatz(entity.state, jetzt);
  // Im Raumblock steht der Raum schon über den Kacheln - dort sagt die
  // Art mehr. Ausserhalb ist die Herkunft die Auskunft.
  const subtitle =
    restzeit || (imRaumblock ? deviceKindLabel(entity) : kachelHerkunft(entity));
  // Offline-Geräte: mit «zuletzt vor …», damit man sieht, ob das Gerät
  // gerade eben oder seit Tagen weg ist. Bei einer Store am Funk steht
  // dort zusätzlich, dass Drücken trotzdem etwas bewirkt - siehe
  // lib/funkstille.ts.
  const offlineText = offlineSatz(
    entity,
    entity.last_seen ? sinceLabel(entity.last_seen) : null
  );
  // Ohne Verbindung zeigt die Kachel den letzten bekannten Stand. Dass
  // er alt ist, gehört an den Wert und nicht nur in ein Banner oben
  // (Punkt 271 der Werkbank): Gedämpft, mit der Uhrzeit dahinter.
  const alter = frische(entity.last_seen, Date.now(), verbunden);
  const altText = altZusatz(alter, entity.last_seen, (zeit) =>
    zeit.toLocaleTimeString('de-CH', { hour: '2-digit', minute: '2-digit' })
  );
  /**
   * Kacheln, die selbst der Knopf sind und ihren Namen selbst tragen.
   *
   * Bei ihnen ist die Fläche die Bedienung, und eine Fusszeile mit
   * demselben Namen darunter wäre ein zweiter Ort für dieselbe Auskunft.
   * Im Anpassen-Modus gilt das nicht: Dort geht es nicht ums Bedienen,
   * und der Name muss neben den Einstellungen stehen bleiben.
   */
  const szeneKachel =
    entity.kind === 'scene' && !editing ? szenenfarbe(entity.name) : null;
  const lichtKachel =
    entity.kind === 'light' && !editing
      ? lichtkachel(entity.state as Record<string, unknown>)
      : null;
  // Die Kamera trägt Namen und Zeit im Bild - aber nur, solange sie
  // eines liefert. Ohne Bild (offline, Privatsphäre) bleibt der alte
  // Aufbau samt Fusszeile.
  const kameraVoll =
    entity.kind === 'camera' &&
    !editing &&
    !!snapshotUri &&
    entity.state.state === 'online' &&
    entity.state.privacy !== 'on';
  // Die Sync Box trägt Namen und Knopf in einer Reihe (Punkt 754).
  const syncKachel = entity.kind === 'switch' && !editing && istSyncBox(entity);
  const eigenerName =
    !!szeneKachel || (entity.kind === 'light' && !editing) || kameraVoll || syncKachel;
  /**
   * Der Knopf unten rechts bedeutet auf jeder Kachel «ein/aus» - nur
   * auf der Musikbox tat er bisher etwas anderes.
   *
   * Bei einer Box ist `toggle` nämlich Play/Pause. Der Knopf stand
   * damit immer auf «aus» (eine Box meldet nie `state: on`) und hielt
   * beim Drücken die Sitzung bloss an: Der Empfänger blieb besetzt, und
   * vom Telefon aus weckte ihn jeder Handgriff wieder auf. Also bekommt
   * die Box hier ihren eigenen Schalter (lib/medienschalter.ts).
   *
   * Der Fernseher behält `toggle` - bei ihm ist das wirklich der
   * Netzschalter (siehe lib/fernsehkachel.ts).
   */
  const istBox = entity.kind === 'media_player' && !isTelevision(entity);
  const boxSchalter = istBox
    ? medienSchalter(entity.state.state, entity.commands)
    : null;
  const toggle = istBox
    ? boxSchalter
      ? () => onCommand(boxSchalter.command)
      : undefined
    : entity.commands.includes('toggle')
      ? () => onCommand('toggle')
      : undefined;

  /**
   * Der zweite Tipp auf den Ein/Aus-Knopf legt die gemerkte
   * Einstellung darüber (lib/doppeltipp.ts).
   *
   * Der erste Tipp schaltet dabei sofort - er wartet nicht darauf, ob
   * noch ein zweiter kommt. Eine Kachel, die 350 ms zögert, fühlt sich
   * im ganzen Haus träge an, und das wäre ein hoher Preis für eine
   * Abkürzung.
   */
  const letzterTipp = useRef(0);
  const toggleMitDoppeltipp = toggle
    ? () => {
        const jetzt = Date.now();
        const doppelt = jetzt - letzterTipp.current < FENSTER_MS;
        letzterTipp.current = jetzt;
        if (doppelt && doppelAktion) {
          onCommand(doppelAktion.command, doppelAktion.data);
          return;
        }
        toggle();
      }
    : undefined;

  /** Leistung und, wenn ein Preis hinterlegt ist, die Tageskosten. */
  const powerNote = (): string | undefined => {
    const parts: string[] = [];
    if (entity.state.power != null) {
      parts.push(`${entity.state.power} W`);
    }
    if (entity.state.energy_today != null && pricePerKwh) {
      const cost = Number(entity.state.energy_today) * pricePerKwh;
      parts.push(`heute ${cost.toFixed(2)} ${currency}`);
    }
    return parts.length ? parts.join(' · ') : undefined;
  };

  const body = () => {
    switch (entity.kind) {
      case 'light': {
        // Die Kachel IST der Schalter: ein Tipp irgendwo darauf schaltet,
        // und solange Licht brennt, trägt sie dessen Farbe
        // (lib/lichtfarbe.ts). Vorher stand hier eine Vorschaufläche, die
        // ausgerechnet dann leer war, wenn das Licht aus ist - 78 Punkte
        // Höhe für nichts -, und der Schaltknopf saas 34 Punkte gross in
        // der Ecke, obwohl er die Hauptsache ist.
        //
        // Die Farbreihe steht auch bei ausgeschaltetem Licht da: Ein Tipp
        // darauf schaltet ein und stellt die Farbe in einem Zug – so
        // gedacht ist es beim Sternenprojektor am Abend.
        // Farbe *und* Weisston (Punkt 648): Eine Hue-Lampe kann oft nur
        // den Weisston, eine Zigbee-Lampe beides. Was die Lampe nicht
        // kann, steht nicht da - die Reihe entscheidet das selbst
        // (lib/lichtwahl.ts) und fehlt ganz, wenn nichts davon geht.
        const farben =
          entity.commands.includes('set_color') ||
          entity.commands.includes('set_color_temp') ? (
            <ColorRow entity={entity} onCommand={onCommand} />
          ) : null;
        const dimmbar = entity.commands.includes('set_brightness');
        // Während des Streichens gilt der Wert unter dem Finger: Sonst
        // zieht man ins Blinde, bis der Hub geantwortet hat.
        const helligkeit =
          wischWert ?? Math.round(Number(entity.state.brightness ?? 100));
        return (
          <View style={styles.stack}>
            {/* Quer über die Kachel streichen dimmt - auch von «aus»
                aus. Der Regler darunter erscheint erst, wenn Licht
                brennt; eine ausgeschaltete Lampe auf 30 % zu bringen
                kostete vorher drei Griffe, und der erste blendet. */}
            <Wischdimmer
              aktiv={dimmbar && entity.available}
              // Aus heisst: bei null anfangen. Sonst hätte eine
              // ausgeschaltete Lampe, die sich 100 % gemerkt hat, nach
              // oben keinen Weg mehr - und genau «aus auf 30 %» ist der
              // Griff, für den es die Geste gibt.
              wert={isOn ? Math.round(Number(entity.state.brightness ?? 100)) : 0}
              onDimmen={(ziel) => {
                gewischt.current = true;
                setWischWert(ziel);
              }}
              onFertig={(ziel) => {
                setWischWert(null);
                onCommand('set_brightness', { brightness: ziel });
                // Sicherheitsnetz: Bleibt der Druck aus (so verhält es
                // sich nativ), soll die Fahne nicht den nächsten
                // echten Tipp verschlucken.
                setTimeout(() => {
                  gewischt.current = false;
                }, 350);
              }}
            >
            <Pressable
              onPress={() => {
                if (gewischt.current) {
                  gewischt.current = false;
                  return;
                }
                toggleMitDoppeltipp?.();
              }}
              accessibilityRole="switch"
              accessibilityState={{ checked: isOn, busy: !!pending }}
              accessibilityLabel={`${entity.name} ${isOn ? 'ausschalten' : 'einschalten'}`}
              style={({ pressed }) => [styles.lichtFlaeche, pressed && { opacity: 0.7 }]}
            >
              {/* Derselbe Kopf wie auf jeder Kachel (Punkt 761): Symbol
                  im runden Feld, Name, Art. Das Feld trägt die
                  Lichtfarbe - der Rest der Kachel nur noch ihren Schein. */}
              <CardHead
                schmal={width < KOPF_SCHMAL}
                icon={isOn ? 'bulb' : 'bulb-outline'}
                title={entity.name}
                subtitle={
                  pending
                    ? 'wird geschaltet …'
                    : !entity.available
                      ? offlineText
                      : entity.unbestaetigt
                        ? // Nach einer Absage steht der Stand von vorher
                          // da, und die Zeile sagt es (Punkt 580).
                          unbestaetigtZeile(subtitle)
                        : subtitle
                }
                aktiv={isOn}
                feldFarbe={lichtKachel?.bis}
                symbolFarbe={lichtKachel?.tinte}
                rechts={
                  /* Mit Übergang statt Sprung (Punkt 292/443 der
                     Werkbank): Wer tippt und nichts sieht, tippt ein
                     zweites Mal - und dann geht das Licht an und gleich
                     wieder aus. Die Dauer hängt daran, wer geschaltet
                     hat - siehe lib/uebergang.ts. */
                  <Zustandspunkt
                    an={isOn}
                    anFarbe={colors.on}
                    ausFarbe={colors.off}
                    getipptAt={pending ? Date.now() : null}
                    style={styles.lichtPunkt}
                  />
                }
              />
              <Text
                maxFontSizeMultiplier={MAX_SCHRIFT}
                style={[styles.lichtWert, { color: isOn ? colors.ink : colors.inkSoft }]}
              >
                {!entity.available
                  ? '–'
                  : // Während des Streichens steht dort, wohin es geht -
                    // auch wenn die Lampe noch aus ist.
                    wischWert !== null
                    ? `${wischWert} %`
                    : isOn
                      ? dimmbar
                        ? `${helligkeit} %`
                        : 'An'
                      : 'Aus'}
              </Text>
            </Pressable>
            </Wischdimmer>
            {/* Dimmen bleibt auf der Kachel, solange Licht brennt: Es ist
                der zweithäufigste Griff am Licht, und ihn in die
                Detailansicht zu schieben wäre ein schlechter Tausch. Aus
                braucht es den Balken nicht - dann ist die Kachel kurz. */}
            {dimmbar && isOn ? (
              <Bar
                value={helligkeit}
                height={26}
                // Der Balken trägt die Lichtfarbe selbst, seit die Kachel
                // nur noch ihren Schein trägt (Punkt 761) - vorher musste
                // er weiss sein, um sich von der Fläche abzuheben.
                gradient={lichtKachel ? [lichtKachel.von, lichtKachel.bis] : undefined}
                onChange={(value) => onCommand('set_brightness', { brightness: value })}
              />
            ) : null}
            {farben}
          </View>
        );
      }

      case 'switch':
        // Die Sync Box (Punkt 754): Name oben, darunter eine Zeile, was
        // läuft und von welchem Eingang, rechts der Ein/Aus-Knopf. Die
        // ganze Fläche links öffnet das Blatt mit Eingang und Modus.
        //
        // Vorher war sie eine Schalterkachel mit eingeschobenem Knopf:
        // gross «Aus», klein «Playstation», eine Pille «Eingang und
        // Modus», dann erst der Name und «Schalter / Steckdose». Vier
        // Zeilen, und keine sagte, was die Kachel ist.
        if (syncKachel) {
          return (
            <View style={styles.syncReihe}>
              <Pressable
                onPress={() => setSyncOffen(true)}
                onLongPress={langerDruck}
                disabled={!entity.available}
                accessibilityRole="button"
                accessibilityLabel={`${entity.name}: Eingang und Modus`}
                style={({ pressed }) => [styles.syncFlaeche, pressed && { opacity: 0.6 }]}
              >
                <Ionicons
                  name={isOn ? 'color-filter' : 'color-filter-outline'}
                  size={22}
                  color={isOn ? colors.accent : colors.inkSoft}
                />
                <View style={{ flex: 1, minWidth: 0 }}>
                  <Text numberOfLines={2} maxFontSizeMultiplier={MAX_SCHRIFT} style={styles.syncName}>
                    {entity.name}
                  </Text>
                  <Text numberOfLines={1} maxFontSizeMultiplier={MAX_SCHRIFT} style={styles.syncZeile}>
                    {pending
                      ? 'wird geschaltet …'
                      : !entity.available
                        ? offlineText
                        : entity.unbestaetigt
                          ? unbestaetigtZeile(syncKachelZeile(entity))
                          : syncKachelZeile(entity)}
                  </Text>
                </View>
                {/* Der Hinweis, dass hinter der Fläche mehr steckt - der
                    Knopf «Eingang und Modus» sagte dasselbe mit einer
                    ganzen Zeile. */}
                <Ionicons name="chevron-forward" size={16} color={colors.inkFaint} />
              </Pressable>
              {toggleMitDoppeltipp ? (
                <PowerButton
                  on={isOn}
                  onPress={toggleMitDoppeltipp}
                  pending={pending}
                  label={isOn ? 'Lichtspiel ausschalten' : 'Lichtspiel einschalten'}
                />
              ) : null}
            </View>
          );
        }
        return <BigValue value={isOn ? 'An' : 'Aus'} on={isOn} note={powerNote()} />;

      // Der Einschlaf-Timer des Fernsehers als eigene Kachel: dieselbe
      // Bedienung wie in der Fernsehkachel, nur ohne den Fernseher drum
      // herum. Der Hub spiegelt den Timer auf beide.
      case 'timer':
        return <TvSleep entity={entity} onCommand={onCommand} />;

      case 'binary_sensor': {
        // Tür-/Fensterkontakte sagen offen/geschlossen, Bewegungsmelder
        // aktiv/ruhig – „aktiv" an einer Tür würde niemand verstehen.
        const contact = entity.state.device_class === 'contact';
        const battery = entity.state.battery;
        return (
          <View style={styles.stack}>
            <Pill
              label={contact ? (isOn ? 'Offen' : 'Geschlossen') : isOn ? 'Aktiv' : 'Ruhig'}
              tone={isOn ? (contact ? colors.warn : colors.on) : undefined}
              solid={contact && isOn}
            />
            {typeof battery === 'number' ? (
              <Text style={styles.detail}>
                Batterie {Math.round(battery)} %{battery <= 15 ? ' – schwach!' : ''}
              </Text>
            ) : null}
          </View>
        );
      }

      case 'sensor':
        return (
          <View>
            <BigValue
              value={`${format(entity.state.state)}${
                entity.state.unit ? ' ' + entity.state.unit : ''
              }`}
            />
            {/* Die letzten Stunden als Linie: Die Zahl sagt «21.5», die
                Linie sagt, wohin es geht (lib/funkenlinie.ts). Ohne
                Reihe fehlt sie einfach - nach einem Neustart des Hubs
                füllt sie sich wieder. */}
            <Funkenlinie reihe={trend} breite={width - 36} />
          </View>
        );

      case 'media_player': {
        const playing = entity.state.state === 'playing';
        const fernseher = isTelevision(entity);
        // Beim Fernseher entscheidet der gemeldete Zustand, was überhaupt
        // dasteht - siehe lib/fernsehkachel.ts. Für eine Musikbox bleibt
        // alles, wie es war.
        const teile = tvTeile(entity);
        const kopf = fernseher ? tvKopf(entity) : null;
        const hasRemote = fernseher ? teile.fernbedienung : entity.commands.includes('dpad_up');
        const cover = entity.state.image ? String(entity.state.image) : null;
        return (
          <View style={styles.stack}>
            {/* Das Cover als Grund der Kachel - blass, damit der Text
                lesbar bleibt. Eine Musikkachel, die aussieht wie das
                Album, findet man mit einem Blick; eine, die aussieht wie
                jede andere, muss man lesen. */}
            {cover && playing ? (
              <Image
                source={{ uri: cover }}
                style={styles.coverGrund}
                blurRadius={18}
                accessibilityIgnoresInvertColors
              />
            ) : null}
            {/* Cover und Titel öffnen, was als Nächstes kommt – wie in
                der grossen Karte in der Seitenspalte. */}
            <Pressable
              onPress={
                hatWarteschlange(entity.state) ? () => setListeOffen(true) : undefined
              }
              accessibilityRole={hatWarteschlange(entity.state) ? 'button' : undefined}
              accessibilityLabel={
                hatWarteschlange(entity.state) ? 'Was als Nächstes läuft' : undefined
              }
              style={({ pressed }) => [styles.nowPlayingRow, pressed && { opacity: 0.75 }]}
            >
              {entity.state.image ? (
                <Image
                  source={{ uri: String(entity.state.image) }}
                  style={styles.coverArt}
                  accessibilityIgnoresInvertColors
                />
              ) : null}
              <View style={{ flex: 1 }}>
                <Text style={styles.value} numberOfLines={2} maxFontSizeMultiplier={MAX_SCHRIFT}>
                  {/* Ohne Titel den Zustand nennen: «Pausiert» und
                      «Nichts an» sind zwei verschiedene Auskünfte, und
                      «Nichts läuft» war für beide dieselbe. */}
                  {kopf
                    ? kopf.text
                    : (entity.state.track ??
                      zustandName(String(entity.state.state ?? '')))}
                </Text>
                {kopf?.unter ? (
                  <Text style={styles.hint} numberOfLines={1}>
                    {kopf.unter}
                  </Text>
                ) : null}
                {!kopf && entity.state.artist ? (
                  <Text style={styles.hint} numberOfLines={1}>
                    {entity.state.artist}
                    {entity.state.device ? ` · ${entity.state.device}` : ''}
                  </Text>
                ) : null}
              </View>
              {hatWarteschlange(entity.state) ? (
                <Ionicons name="list-outline" size={16} color={colors.inkFaint} />
              ) : null}
            </Pressable>
            <Fortschritt entity={entity} onCommand={onCommand} />
            <MedienExtras entity={entity} onCommand={onCommand} />
            {fernseher ? teile.lautstaerke && <TvVolume entity={entity} onCommand={onCommand} /> : null}
            {/* Beim Fernseher steht statt der drei Transportknöpfe das
                Steuerkreuz: «weiter» springt je nach App irgendwohin, und
                ob etwas läuft, meldet ein Android TV ohnehin nie -
                navigieren ist, was man tut. Bei einer Musikbox bleibt
                alles, wie es war: Dort heisst «weiter» nächster Titel,
                und das ist genau richtig. */}
            {fernseher && teile.fernbedienung ? (
              <TvSteuerkreuz
                onCommand={onCommand}
                onMehr={hasRemote ? () => setRemoteOpen(true) : undefined}
                // Wo schon ein Schieber steht, wären zwei Tasten daneben
                // ein zweiter Weg zum selben Ziel. Und wo es gar keine
                // Lautstärke gibt (PlayStation, Punkt 643), wären sie
                // zwei Knöpfe, die nichts tun.
                lautstaerke={
                  !teile.lautstaerke &&
                  !entity.commands.includes('set_volume') &&
                  entity.commands.includes('volume_up')
                }
              />
            ) : (fernseher ? teile.transport : entity.commands.includes('next')) ? (
              <View style={styles.mediaRow}>
                <MediaButton
                  icon="play-skip-back"
                  label="Zurück"
                  onPress={() => onCommand('previous')}
                />
                <MediaButton
                  icon={playing ? 'pause' : 'play'}
                  // Der Fernseher meldet nie, ob gerade etwas läuft - die
                  // Taste schickt in beiden Fällen dasselbe an ihn
                  // (KEYCODE_MEDIA_PLAY_PAUSE). Also heisst sie auch so,
                  // statt «Abspielen» zu behaupten.
                  label={fernseher ? 'Wiedergabe/Pause' : playing ? 'Pause' : 'Abspielen'}
                  onPress={() => onCommand(playing ? 'pause' : 'play')}
                />
                {/* Stopp, wo eine Sitzung auf der Box steht: Pause hält
                    nur an und lässt die Box besetzt (lib/geraeteart,
                    zeigtStopp). Der Fernseher hat dafür schon seinen
                    An/Aus-Knopf auf der Kachel. */}
                {!fernseher && zeigtStopp(entity) ? (
                  <MediaButton
                    icon="stop"
                    label="Stopp – Wiedergabe beenden"
                    onPress={() => onCommand('turn_off')}
                  />
                ) : null}
                <MediaButton
                  icon="play-skip-forward"
                  label="Weiter"
                  onPress={() => onCommand('next')}
                />
                {hasRemote ? (
                  <MediaButton
                    icon="game-controller-outline"
                    label="Fernbedienung"
                    onPress={() => setRemoteOpen(true)}
                  />
                ) : null}
              </View>
            ) : null}
            <ShuffleRepeat entity={entity} onCommand={onCommand} />
            {/* Vor der Fernbedienung: «Zattoo oder Plex» ist die Frage,
                die man einer Fernsehkachel stellt - das Steuerkreuz
                braucht man erst danach. */}
            {entity.commands.includes('launch_app') ? (
              <TvApps entity={entity} onCommand={onCommand} />
            ) : null}
            {(fernseher ? teile.timer : entity.commands.includes('sleep_timer')) ? (
              <TvSleep entity={entity} onCommand={onCommand} />
            ) : null}
            {entity.commands.includes('set_volume') ? (
              <View style={styles.volumeRow}>
                <Pressable
                  onPress={() => onCommand('mute')}
                  hitSlop={8}
                  accessibilityLabel="Stumm schalten"
                >
                  <Ionicons
                    name={
                      entity.state.muted || entity.state.volume === 0
                        ? 'volume-mute'
                        : 'volume-low'
                    }
                    size={20}
                    color={entity.state.muted ? colors.accent : colors.inkSoft}
                  />
                </Pressable>
                <View style={styles.volumeBar}>
                  <Bar
                    height={28}
                    value={
                      typeof entity.state.volume === 'number' ? entity.state.volume : 0
                    }
                    onChange={(value) => onCommand('set_volume', { volume: value })}
                  />
                </View>
                <Ionicons name="volume-high" size={20} color={colors.inkSoft} />
              </View>
            ) : null}
            {entity.commands.includes('play_playlist') ? (
              <SpotifyPanel entity={entity} onCommand={onCommand} />
            ) : null}
            {entity.commands.includes('play_radio') ? (
              <RadioPanel entity={entity} onCommand={onCommand} />
            ) : null}
            {/* Die schlichte Boxenzeile nur, wo keines der beiden Panels
                steht – die bringen ihre eigene mit, und zwei Reihen
                derselben Boxen untereinander sind eine zu viel. */}
            {!entity.commands.includes('play_playlist') &&
            !entity.commands.includes('play_radio') &&
            entity.commands.includes('play_on') &&
            Array.isArray(entity.state.devices) &&
            entity.state.devices.length > 0 ? (
              <View style={styles.deviceRow}>
                {entity.state.devices.map((name: string) => {
                  const active = name === entity.state.device;
                  return (
                    <Pressable
                      key={name}
                      onPress={() =>
                        active ? undefined : onCommand('play_on', { device: name })
                      }
                      style={[styles.deviceChip, active && styles.deviceChipActive]}
                    >
                      <Ionicons
                        name={active ? 'volume-high' : 'volume-medium-outline'}
                        size={12}
                        color={active ? colors.onAccent : colors.inkSoft}
                      />
                      <Text
                        style={[
                          styles.deviceChipText,
                          active && styles.deviceChipTextActive,
                        ]}
                        numberOfLines={1}
                      >
                        {name}
                      </Text>
                    </Pressable>
                  );
                })}
              </View>
            ) : null}
          </View>
        );
      }

      case 'camera': {
        const online = entity.state.state === 'online';
        const privacyOn = entity.state.privacy === 'on';
        // Mit Bild füllt es die Kachel und trägt Namen und letzte
        // Bewegung darauf; ohne Bild bleibt der bisherige Aufbau
        // (entity/koerper.tsx, KameraKachel).
        const klassisch = (
          <View style={styles.stack}>
            {snapshotUri && online ? (
              <CameraSnapshot
                uri={snapshotUri}
                // Neue Bewegung oder Klingeln holt sofort ein frisches Bild.
                refreshKey={`${entity.state.last_motion ?? ''}|${entity.state.last_ring ?? ''}`}
                // Kacheln zeigen Standbilder: ein Livestrom je Kamera
                // gleichzeitig wäre für den Hub zu viel. Dafür öfter als
                // sonst – Bewegtbild gibt es beim Antippen.
                refreshMs={15_000}
              />
            ) : null}
            <Pill
              label={online ? 'Online' : 'Offline'}
              tone={online ? colors.on : colors.danger}
            />
            {privacyOn ? (
              <Pill label="Privatsphäre aktiv" tone={colors.accent} solid />
            ) : null}
            {entity.state.ring === 'on' ? (
              <Pill label="Klingelt" tone={colors.danger} solid />
            ) : null}
            {entity.state.motion === 'on' ? (
              <Bewegungsmarke />
            ) : null}
            {entity.state.last_motion ? (
              <Text style={styles.detail}>
                Letzte Bewegung {clock(entity.state.last_motion)}
              </Text>
            ) : null}
            {entity.state.last_ring ? (
              <Text style={styles.detail}>
                Zuletzt geklingelt {clock(entity.state.last_ring)}
              </Text>
            ) : null}
            {entity.state.stream && online ? (
              <Text style={styles.detail}>Tippen für Live-Bild</Text>
            ) : null}
            {entity.commands.includes('set_privacy') ? (
              // Bild schwarz, Mikrofon stumm, Aufnahme aus – und alles
              // zurück, wie es war, beim zweiten Tipp.
              <Pressable
                // Web kennt stopPropagation, nativ nicht - deshalb offen
                // getippt und optional aufgerufen.
                // eslint-disable-next-line @typescript-eslint/no-explicit-any
                onPress={(event: any) => {
                  // Nicht die Kachel «Live-Bild öffnen» auslösen.
                  event?.stopPropagation?.();
                  onCommand('set_privacy', { enabled: !privacyOn });
                }}
                accessibilityRole="switch"
                accessibilityState={{ checked: privacyOn }}
                accessibilityLabel="Privatsphäre"
                style={({ pressed }) => [
                  styles.privacyButton,
                  privacyOn && styles.privacyButtonActive,
                  pressed && { opacity: 0.7 },
                ]}
              >
                <Ionicons
                  name={privacyOn ? 'eye-off' : 'eye-off-outline'}
                  size={15}
                  color={privacyOn ? colors.onAccent : colors.inkSoft}
                />
                <Text style={[styles.privacyText, privacyOn && { color: colors.onAccent }]}>
                  {privacyOn ? 'Privatsphäre beenden' : 'Privatsphäre'}
                </Text>
              </Pressable>
            ) : null}
          </View>
        );
        return (
          <KameraKachel
            entity={entity}
            snapshotUri={snapshotUri}
            unterzeile={
              !entity.available
                ? offlineText
                : entity.state.last_motion
                  ? `Bewegung ${clock(entity.state.last_motion)}`
                  : subtitle
            }
            onCommand={onCommand}
            klassisch={klassisch}
          />
        );
      }

      case 'vacuum': {
        const cleaning = entity.state.state === 'cleaning';
        const rooms: { id: number; name: string; box?: number[] }[] = Array.isArray(
          entity.state.rooms
        )
          ? entity.state.rooms
          : [];
        const canCleanRooms = entity.commands.includes('clean_rooms') && rooms.length > 0;
        // Räume mit Kartenkoordinaten → direkt auf der Karte antippbar.
        const mappable = canCleanRooms && rooms.some((room) => Array.isArray(room.box));
        return (
          <VacuumBody
            entity={entity}
            snapshotUri={snapshotUri}
            rooms={rooms}
            mappable={mappable}
            canCleanRooms={canCleanRooms}
            cleaning={cleaning}
            onCommand={onCommand}
          />
        );
      }

      case 'lock':
        return (
          <LockBody
            entity={entity}
            onCommand={onCommand}
            pending={pending}
            doorConfirm={doorConfirm}
          />
        );

      case 'cover':
        return <CoverBody entity={entity} sky={sky} onCommand={onCommand} />;

      case 'calendar': {
        const events: KalenderEintrag[] = entity.state.events ?? [];
        return (
          <View style={styles.stack}>
            <Text style={styles.value} numberOfLines={1} maxFontSizeMultiplier={MAX_SCHRIFT}>
              {entity.state.state === 'frei' ? 'Keine Termine' : entity.state.state}
            </Text>
            {entity.state.next_start ? (
              <Text style={styles.hint}>
                {entity.state.next_all_day
                  ? 'ganztägig'
                  : eventTime(entity.state.next_start)}
              </Text>
            ) : null}
            {events.slice(1, 3).map((event, index) => (
              <Text key={index} numberOfLines={1} style={styles.detail}>
                {event.all_day ? '· ' : `${eventTime(event.start)} `}
                {event.summary}
              </Text>
            ))}
          </View>
        );
      }

      case 'appliance':
        // Der Grill ist zwar auch ein Gerät, aber beim Grillen zählt etwas
        // anderes als bei der Spülmaschine: Temperatur, Fühler, Pellets.
        // Erkannt am Temperaturziel und nicht am Namen der Anbindung -
        // dieselbe Regel wie im Hub (lib/grillziel.ts, istGrill).
        if (istGrill(entity)) {
          return <GrillBody entity={entity} ziele={grillziele} />;
        }
        {
          const laeuft = entity.state.state === 'running';
          return (
            <View style={styles.stack}>
              <Pill
                label={zustandsText(entity.state.state)}
                tone={laeuft ? colors.accent : undefined}
              />
              {/* Programm und Restzeit gehören zu einer laufenden
                  Maschine. Eine stillstehende meldet je nach Firmware
                  weiter irgendetwas, und das stand dann unter «Bereit»
                  wie ein Programm, das keines ist. Dieselbe Regel gilt
                  auf der Startseite (lib/haushalt). */}
              {laeuft && entity.state.program ? (
                <Text style={styles.detail}>
                  {entity.state.program}
                  {entity.state.program_end ? ` · noch ${entity.state.program_end}` : ''}
                </Text>
              ) : null}
              {/* «Bine räumt aus» – damit niemand ein zweites Mal
                  hinuntergeht und niemand annimmt, es tue schon ein
                  anderer (hub/core/waschkueche.py). */}
              {uebernahmeZeile(entity) ? (
                <Text style={styles.detail}>{uebernahmeZeile(entity)}</Text>
              ) : null}
            </View>
          );
        }

      case 'alert': {
        const count = warnZahl(entity.state);
        const severity = entity.state.max_severity;
        const alerts: Record<string, string | undefined>[] = entity.state.alerts ?? [];
        // Die Kachel erscheint mit laufender Warnung gar nicht mehr -
        // die steht oben in der Begrüssungskarte (lib/warnzeile.ts).
        // Hier bleibt sie trotzdem richtig: Unter «Geräte» ist sie
        // weiterhin zu sehen, und dort stand «1 Warnungen».
        return (
          <View style={styles.stack}>
            <Pill
              label={count > 0 ? warnZahlSatz(count) : 'Keine Warnungen'}
              tone={count > 0 ? severityColor(colors, severity) : colors.on}
              solid
            />
            {alerts.slice(0, 2).map((alert, index) => (
              <Text key={index} numberOfLines={1} style={styles.detail}>
                {alert.event ?? alert.title} · {alert.area}
              </Text>
            ))}
          </View>
        );
      }

      case 'scene': {
        // Eine Lichtszene hat nichts zum Ablesen und nichts zum Stellen –
        // sie hat einen Knopf. Also ist die ganze Kachel der Knopf, und
        // sie trägt die Farbe der Szene (lib/szenenfarbe.ts): Man
        // erkennt sie am Bild, nicht am Text.
        //
        // Vorher stand hier ein «Bereit»-Chip (eine Szene ist immer
        // bereit), darunter ein blauer Knopf und ganz unten der Name -
        // unter dem Knopf, den man drückt. Alle drei Zeilen sagten
        // dasselbe oder nichts.
        //
        // Ob sie gerade gilt, weiss die Bridge: Sie meldet «inactive»,
        // sobald jemand eine der Lampen von Hand verstellt hat. Deshalb
        // steht «gilt gerade» und nicht «zuletzt gedrückt» – Letzteres
        // wäre nach einer Handbewegung eine Lüge.
        const gilt = entity.state.state === 'active';
        const farbe = szenenfarbe(entity.name);
        return (
          <View style={styles.szeneInhalt}>
            <View style={styles.szeneKopf}>
              <Ionicons name="sparkles" size={20} color={farbe.tinte} />
              {gilt ? (
                <Text style={[styles.szeneStand, { color: farbe.tinte }]}>
                  Gilt gerade
                </Text>
              ) : null}
            </View>
            <View>
              <Text
                numberOfLines={2}
                style={[styles.szeneName, { color: farbe.tinte }]}
              >
                {entity.name}
              </Text>
              <Text style={[styles.szeneStand, { color: farbe.tinte }]}>
                {entity.available ? 'Tippen zum Aufrufen' : offlineText}
              </Text>
            </View>
          </View>
        );
      }

      case 'button': {
        // Ein Taster hat keinen Zustand zum Ablesen – er meldet einen
        // Druck. Anzuzeigen ist deshalb der letzte.
        const press = entity.state.last_press;
        const pressed = entity.state.state === 'short' || entity.state.state === 'long';
        return (
          <View style={styles.stack}>
            <Pill
              label={
                !pressed
                  ? 'Bereit'
                  : entity.state.state === 'long'
                    ? 'Lang gedrückt'
                    : 'Kurz gedrückt'
              }
            />
            <Text style={styles.detail}>
              {typeof press === 'number' ? sinceLabel(press) : 'Noch kein Druck'}
            </Text>
            {/* Was welcher Druck auslöst (Punkt 629 der Werkbank): Der
                Taster weiss es, die Abläufe wissen es - nur die Kachel
                sagte es nicht, und wer im Flur stand, musste die
                Abläufe aufmachen, um zu sehen, ob «doppelt» überhaupt
                belegt ist. Eine unbelegte Taste bleibt weg: «doppelt →
                nichts» wäre eine Zeile Rauschen je Taster. */}
            {belegung && belegung.length > 0 ? (
              <Pressable
                onPress={onBelegung}
                disabled={!onBelegung}
                accessibilityRole="button"
                accessibilityLabel={`${entity.name}: ${belegungZeile(belegung)} – Abläufe öffnen`}
                hitSlop={4}
                style={styles.stack}
              >
                {belegung.map((eintrag) => (
                  <View
                    key={`${eintrag.druck}:${eintrag.ablauf.id}`}
                    style={styles.partOfRow}
                  >
                    <Ionicons name="git-branch-outline" size={12} color={colors.inkFaint} />
                    <Text style={styles.partOfText} numberOfLines={1}>
                      {eintrag.wort} → {eintrag.ablauf.alias}
                    </Text>
                  </View>
                ))}
              </Pressable>
            ) : null}
            {/* «Bereit, noch kein Druck» stimmt und führt trotzdem in die
                Irre, wenn der Kanal gar nichts sendet - etwa der
                Schaltausgang eines Aktors statt seiner Wippe. Der Hub
                merkt das beim Start und legt den Grund hierher. */}
            {entity.state.error ? (
              <Text style={[styles.detail, { color: colors.danger }]}>
                {String(entity.state.error)}
              </Text>
            ) : null}
          </View>
        );
      }

      default:
        return <BigValue value={String(entity.state.state ?? '–')} />;
    }
  };

  return (
    <Card
      style={{
        ...(kameraVoll ? { width, padding: 0, overflow: 'hidden', gap: 0 } : { width }),
        // Ein alter Wert bleibt lesbar, sieht aber nicht mehr aus wie
        // eine frische Messung. Nicht ausblenden: Er ist die beste
        // Auskunft, die es gerade gibt (lib/altwert.ts).
        ...(alter !== 'frisch' ? { opacity: deckkraft(alter) } : {}),
      }}
      // Eine offene Türe ist keine Nebensache: Die Kachel färbt sich, statt
      // es nur danebenzuschreiben. Beim Aufsperren dreht das Schloss noch
      // (unlocking) - erst wenn es wirklich offen ist, färbt es sich.
      tint={
        entity.kind === 'lock' &&
        ['unlocked', 'unlatched'].includes(String(entity.state.state))
          ? colors.dangerSoft
          : undefined
      }
      verlauf={
        szeneKachel
          ? [szeneKachel.von, szeneKachel.bis]
          : lichtKachel
            ? lichtschein(lichtKachel)
            : undefined
      }
      label={szeneKachel ? `Szene ${entity.name} aufrufen` : undefined}
      dimmed={!entity.available || (hidden && !editing)}
      // Die Szenenkachel IST der Knopf - überall sonst bleibt der Tipp,
      // den der Bildschirm vorgibt (Vollbild, Verlauf, nichts).
      // Bei der Sync Box öffnet der Tipp ihr Blatt, auch unter «Geräte»,
      // wo er sonst den Verlauf zeigt: Umschalten ist der Grund, aus dem
      // man sie antippt. Der Verlauf bleibt im Menü des langen Drucks.
      onPress={
        !editing && entity.available && istSyncBox(entity)
          ? () => setSyncOffen(true)
          : onPress ?? (szeneKachel ? () => onCommand('activate') : undefined)
      }
      onLongPress={langerDruck}
    >
      {editing ? (
        // Eine Zeile statt einer Knopfwand.
        // Vorher standen hier zwei Chips und bis zu fünf beschriftete
        // Symbole. Auf einer halbbreiten Telefonkachel brauchen vier
        // davon rund 320 Punkte und bekommen 180 – sie brachen um, die
        // Chips ebenso, und der Griff zum Verschieben lag über dem
        // Raum-Chip. Der Inhalt der Kachel rutschte so weit nach unten,
        // dass zwei Stück einen Bildschirm füllten.
        //
        // Jetzt sagt eine Zeile, was eingestellt ist, und ein Tipp
        // öffnet das Blatt, in dem alles Platz hat.
        <View style={styles.editBox}>
          {partOf ? (
            <View style={styles.partOfRow}>
              <Ionicons name="git-merge-outline" size={12} color={colors.inkFaint} />
              <Text style={styles.partOfText} numberOfLines={1}>
                gehört zu «{partOf}»
              </Text>
            </View>
          ) : null}
          <Pressable
            onPress={() => setBlattOffen(true)}
            accessibilityRole="button"
            accessibilityLabel={`${entity.name} anpassen – ${standZeile(stand)}`}
            style={({ pressed }) => [styles.editZeile, pressed && { opacity: 0.6 }]}
          >
            {/* Zwei bewusste Zeilen statt eines umbrechenden Satzes.
                Vorher stand hier nur der Stand, und der beginnt mit dem
                Raum: «Kein Raum ›». Das las sich wie ein Raumwähler -
                dahinter liegt aber das ganze Blatt mit Umbenennen,
                Raum, Gruppe, Favorit, Ausblenden und Rückfrage. Gemeldet
                aus dem Haus, und zu Recht.

                «Anpassen · Kein Raum» in einer Zeile wäre die
                naheliegende Antwort und passt nicht: Auf einer
                halbbreiten Telefonkachel bleiben 89 Punkte, gemessen,
                und der Satz bricht mitten entzwei. Also die Überschrift
                oben, klein und gedeckt, der Stand darunter - dieselbe
                Höhe wie ein Umbruch, nur vorhersehbar. */}
            <View style={{ flex: 1 }}>
              <Text style={styles.editTitel}>Anpassen</Text>
              <Text
                style={[styles.editStand, faelltAuf(stand) && { color: colors.accent }]}
                numberOfLines={1}
              >
                {standZeile(stand)}
              </Text>
            </View>
            {/* Schieberegler statt Pfeil: Der Pfeil hiess «weiter zu dem,
                was links steht» - und links stand der Raum. */}
            <Ionicons name="options-outline" size={13} color={colors.inkSoft} />
          </Pressable>
        </View>
      ) : null}
      {editing && onBatteryType ? (
        <BatterietypWahl
          visible={batterieWahl}
          current={entity.battery_type}
          onClose={() => setBatterieWahl(false)}
          onSelect={(typ) => {
            setBatterieWahl(false);
            onBatteryType(typ);
          }}
        />
      ) : null}
      {editing && onDeviceArt ? (
        <GeraeteartWahl
          visible={artWahl}
          current={entity.device_art}
          geraten={entity.device_art_guessed}
          onClose={() => setArtWahl(false)}
          onSelect={(art) => {
            setArtWahl(false);
            onDeviceArt(art);
          }}
        />
      ) : null}
      {editing ? (
        <AnpassenBlatt
          visible={blattOffen}
          titel={entity.name}
          onClose={() => setBlattOffen(false)}
          // Für «Gerät einstellen» (631) und «Nach Stromausfall» (630).
          entity={entity}
          onCommand={onCommand}
          zeilen={[
            ...(onRename
              ? [
                  {
                    key: 'name',
                    icon: 'pencil' as const,
                    label: 'Umbenennen',
                    onPress: () => {
                      setBlattOffen(false);
                      setRenameOpen(true);
                    },
                  },
                ]
              : []),
            ...(onSetRoom && rooms
              ? [
                  {
                    key: 'raum',
                    icon: 'home-outline' as const,
                    label: raeumeVon(entity).length > 1 ? 'Räume' : 'Raum',
                    // Mehrere Zimmer stehen als «Bad +1» da: Der
                    // Standort zuerst, die Zahl sagt, dass es mehr ist.
                    wert: raumWert(entity),
                    onPress: () => {
                      setBlattOffen(false);
                      setRoomPickerOpen(true);
                    },
                  },
                ]
              : []),
            ...(onSetGroup && groups
              ? [
                  {
                    key: 'gruppe',
                    icon: 'layers-outline' as const,
                    label: 'Gruppe',
                    wert: entity.group ?? 'Keine Gruppe',
                    onPress: () => {
                      setBlattOffen(false);
                      setGroupPickerOpen(true);
                    },
                  },
                ]
              : []),
            // Nur bei Szenen, die der Hub zurücknehmen kann - er
            // braucht dafür die Lampen der Szene (state.lights, siehe
            // integrations/hue.py). Eigene Szenen tragen dieselbe
            // Einstellung in ihrem Editor.
            ...(onSceneToggles && entity.kind === 'scene' && entity.state?.lights
              ? [
                  {
                    key: 'szene-toggle',
                    icon: 'repeat-outline' as const,
                    label: 'Nach dem Auslösen',
                    wert:
                      entity.scene_toggles === false ? 'Löst nur aus' : 'Bleibt aktiv',
                    aktiv: entity.scene_toggles !== false,
                    // Das Blatt bleibt offen, wie beim Favoriten: Wer
                    // hier ist, legt meist mehrere Schalter um.
                    onPress: () => onSceneToggles(entity.scene_toggles === false),
                  },
                ]
              : []),
            // Nur bei Fühlern, die das Klima messen: Ein Grad- oder
            // Prozentwert kann für die ganze Wohnung stehen - oder eben
            // nur für sein Zimmer. Der Fühler neben dem Rack in der
            // Waschküche misst 30 Grad; oben in der Kopfzeile wäre das
            // die Temperatur der Wohnung, und im Hitze-Hinweis zöge er
            // das Mittel so hoch, dass der Vorschlag an einem kühlen Tag
            // käme.
            ...(onRoomOnly &&
            (istKlimaFuehler(entity, 'temperature') ||
              istKlimaFuehler(entity, 'humidity'))
              ? [
                  {
                    key: 'nur-raum',
                    icon: (entity.room_only
                      ? 'home-outline'
                      : 'globe-outline') as keyof typeof Ionicons.glyphMap,
                    label: 'Gilt für',
                    wert: entity.room_only ? 'Nur diesen Raum' : 'Das ganze Haus',
                    aktiv: !!entity.room_only,
                    // Blatt bleibt offen, wie beim Favoriten.
                    onPress: () => onRoomOnly(!entity.room_only),
                  },
                ]
              : []),
            // Nur bei Fenster- und Türkontakten: Homematic meldet
            // beides als «contact» und weiss den Unterschied nicht.
            // Geraten wird sonst am Namen - und ein Kontakt, der
            // «Waschküche» heisst, galt damit als Fenster. Im Raumkopf
            // steht aber «Fenster zu» oder «Türen zu».
            // Punkt 633: Welche Batterie drinsteckt, weiss nur, wer sie
            // eingelegt hat - hier trägt er es ein.
            ...(onBatteryType && hatBatterie(entity)
              ? [batterietypZeile(entity, () => setBatterieWahl(true))]
              : []),
            // Punkt 757: Die Anbindung meldet alles, was an und aus
            // geht, als Licht - der 3D-Drucker stand als warm
            // leuchtende Lichtkachel da. Hier sagt man, was es ist.
            ...(onDeviceArt && artWaehlbar(entity)
              ? [
                  {
                    key: 'art',
                    icon: deviceKindIcon(entity),
                    label: 'Was ist das?',
                    wert: deviceKindLabel(entity),
                    onPress: () => setArtWahl(true),
                  },
                ]
              : []),
            ...(onContactKind && istKontakt(entity)
              ? [
                  {
                    key: 'kontaktart',
                    icon: (kontaktArt(entity) === 'window'
                      ? 'grid-outline'
                      : 'log-in-outline') as keyof typeof Ionicons.glyphMap,
                    label: 'Kontakt an',
                    wert: kontaktArt(entity) === 'window' ? 'Fenster' : 'Türe',
                    // Blatt bleibt offen, wie beim Favoriten.
                    onPress: () =>
                      onContactKind(
                        kontaktArt(entity) === 'window' ? 'door' : 'window'
                      ),
                  },
                ]
              : []),
            {
              key: 'favorit',
              icon: (favorite
                ? 'star'
                : 'star-outline') as keyof typeof Ionicons.glyphMap,
              label: 'Favorit',
              wert: favorite ? 'ja' : 'nein',
              aktiv: !!favorite,
              // Das Blatt bleibt offen: Wer eine Kachel anpasst, legt
              // meist mehrere Schalter um. Nach jedem Tipp zu schliessen
              // hiesse, es viermal zu öffnen.
              onPress: () => onToggleFavorite?.(),
            },
            {
              key: 'sichtbar',
              icon: (hidden
                ? 'eye-off'
                : 'eye-outline') as keyof typeof Ionicons.glyphMap,
              label: 'Ausblenden',
              wert: hidden ? 'versteckt' : 'sichtbar',
              aktiv: !!hidden,
              onPress: () => onToggleHidden?.(),
            },
            ...(onToggleLocked
              ? [
                  {
                    key: 'rueckfrage',
                    icon: (locked
                      ? 'lock-closed'
                      : 'lock-open-outline') as keyof typeof Ionicons.glyphMap,
                    // «Rückfrage» statt «Sperren»: Das Wort sagt, was
                    // passiert. Gesperrt klingt nach «geht nicht mehr» -
                    // es geht weiter, nur mit einem Ja dazwischen.
                    label: 'Rückfrage vor dem Schalten',
                    wert: locked ? 'ja' : 'nein',
                    aktiv: !!locked,
                    onPress: () => onToggleLocked(),
                  },
                ]
              : []),
            ...(onToggleUngezaehlt && zaehlbar(entity)
              ? [
                  {
                    key: 'zaehlung',
                    icon: (ungezaehlt
                      ? 'remove-circle-outline'
                      : 'bulb-outline') as keyof typeof Ionicons.glyphMap,
                    // Gemeint ist die «3 an» in der Kopfzeile. «Zählt»
                    // allein wäre zweideutig; «oben» sagt, wo.
                    label: 'Zählt oben mit',
                    wert: ungezaehlt ? 'nein' : 'ja',
                    aktiv: !!ungezaehlt,
                    onPress: () => onToggleUngezaehlt(),
                  },
                ]
              : []),
          ]}
        />
      ) : null}
      {/* ── Die Blätter dieser Kachel ────────────────────────────────
          Alle an einer Stelle, und keines mehr im Kachelkörper: Dort
          standen sie zwischen Knöpfen, deren Bedingungen sich im Betrieb
          ändern - und ein Blatt verschwindet in dem Moment, in dem die
          Bedingung darüber falsch wird. Die Fernbedienung hing so an
          «der Fernseher meldet an», und ein Android TV meldet nach jedem
          Tastendruck kurz «aus»: Bei jedem Druck flog das offene Blatt
          aus dem Baum und baute sich neu auf. Auf dem iPhone sah man ein
          Wegblinken, sonst nichts.

          Was ein Blatt hier am Leben hält, steht im Betrieb fest:
          Geräteart und Befehlsliste, beide vom Hub beim Anlegen. Die
          Regel und ihre Begründung: lib/blattgrund.ts. Gemessen wird sie
          in scripts/probe.sh. */}
      {musiklisteMoeglich(entity) ? (
        <Musikliste
          state={entity.state}
          offen={listeOffen}
          onClose={() => setListeOffen(false)}
          onPlay={
            entity.commands.includes('play_queue')
              ? (uri) => onCommand('play_queue', { uri })
              : undefined
          }
        />
      ) : null}
      {fernbedienungMoeglich(entity) ? (
        <TvRemote
          visible={remoteOpen}
          name={entity.name}
          onClose={() => setRemoteOpen(false)}
          onCommand={onCommand}
          // Dieselben Apps wie in der Auswahl der Kachel - das Blatt
          // deckt die Kachel zu, also muss der Wechsel auch hier gehen.
          apps={entity.commands.includes('launch_app') ? appsOf(entity) : []}
          szenen={szenen}
          onSzene={onSzene}
          // Fernseher oder Spielkonsole - das Blatt sieht es am Gerät
          // (lib/playstation.ts, Punkt 643).
          entity={entity}
        />
      ) : null}
      {onSetRoom && rooms ? (
        <RoomPicker
          visible={roomPickerOpen}
          current={raeumeVon(entity)}
          rooms={rooms}
          onClose={() => setRoomPickerOpen(false)}
          onSelect={(gewaehlt) => {
            setRoomPickerOpen(false);
            onSetRoom(gewaehlt);
          }}
        />
      ) : null}
      {/* Das Lichtblatt (Punkt 649): grosser Regler, Farbe, Weisston -
          in der Art, wie man eine Lampe sonst auf einer eigenen Seite
          bedient. Immer gebaut, aber nur sichtbar, wenn es gerufen
          wurde; ein Modal, das erst beim Öffnen entsteht, blendet den
          ersten Bildaufbau ein. */}
      {entity.kind === 'light' ? (
        <Lichtblatt
          entity={entity}
          visible={lichtOffen}
          onClose={() => setLichtOffen(false)}
          onCommand={onCommand}
        />
      ) : null}
      {/* Das Blatt der Hue Sync Box (Punkt 751): Der Ein/Aus-Knopf der
          Kachel schaltet das Lichtspiel wie bisher; Eingang, Modus und
          Helligkeit stehen hier, über den langen Druck. */}
      {istSyncBox(entity) ? (
        <Syncblatt
          entity={entity}
          visible={syncOffen}
          onClose={() => setSyncOffen(false)}
          onCommand={onCommand}
        />
      ) : null}
      {aktionen.length > 1 ? (
        <KachelMenue
          visible={menueOffen}
          titel={entity.name}
          // «Warum ist das an?» - die Frage, die man nachts im Flur
          // stellt, beantwortet hier eine Zeile (siehe lib/ursache.ts).
          ursache={ursacheSatz(entity, Date.now())}
          // Und die Kette dahinter, wo der Hub sie kennt: Melder →
          // Ablauf → Gerät. «Ablauf «Licht bei Bewegung»» allein zog
          // sonst die nächste Frage nach sich - welche Bewegung?
          // Beim Taster steht hier stattdessen, was welcher Druck
          // auslöst (Punkt 629) - dieselbe Zeile wie auf der Kachel.
          kette={
            belegung && belegung.length > 0
              ? belegungZeile(belegung)
              : ketteSatz(entity, entity.name)
          }
          eintraege={aktionen}
          onClose={() => setMenueOffen(false)}
          onSelect={fuehreAus}
        />
      ) : null}
      {onRename ? (
        <RenameDialog
          visible={renameOpen}
          current={entity.name}
          onClose={() => setRenameOpen(false)}
          onSubmit={(name) => {
            setRenameOpen(false);
            onRename(name);
          }}
        />
      ) : null}
      {onSetGroup && groups ? (
        <GroupPicker
          visible={groupPickerOpen}
          current={entity.group ?? null}
          groups={groups}
          onClose={() => setGroupPickerOpen(false)}
          onSelect={(group) => {
            setGroupPickerOpen(false);
            onSetGroup(group);
          }}
        />
      ) : null}
      {/* Solange der Befehl unterwegs ist, sitzt die Kachel noch auf dem
          alten Stand – die Schieber und Pfeile darin zeigen also etwas,
          das gleich nicht mehr stimmt. Blass gestellt sagt das jeder
          Kachelart auf einmal, ohne dass jede es einzeln wissen muss. */}
      {/* Der lange Druck steht den Knöpfen darin zur Verfügung: Auf
          einer Kachel voller Bedienelemente - Schloss, Sauger, Musik -
          erreicht die Geste die Kachel darunter sonst nie, weil React
          Native sie an das innerste Element gibt, das sie annimmt.
          Siehe entity/kacheldruck.tsx. */}
      {/* Der Kopf steht über dem Körper (Punkt 761): erst, was die Kachel
          ist, dann, was sie tut. Im Anpassen-Modus darunter - dort
          gehören die Einstellungen an den Anfang. */}
      {eigenerName ? null : (
        <CardHead
          schmal={width < KOPF_SCHMAL}
          icon={deviceKindIcon(entity)}
          aktiv={isOn || !!boxSchalter?.an}
          title={entity.name}
          subtitle={
            pending
              ? 'wird geschaltet …'
              : !entity.available
                ? offlineText
                : entity.unbestaetigt
                  ? unbestaetigtZeile(subtitle)
                  : // Ohne Verbindung sagt die Zeile, von wann der Wert ist -
                    // «21,5 °C» und «21,5 °C · Stand 17:42» sind zwei
                    // verschiedene Aussagen, und die zweite ist die ehrliche.
                    altText
                    ? `${subtitle ? `${subtitle} · ` : ''}Stand ${altText}`
                    : subtitle
          }
          on={isOn || !!boxSchalter?.an}
          onToggle={toggleMitDoppeltipp}
          toggleLabel={boxSchalter?.label}
          pending={pending}
          onLongPress={langerDruck}
        />
      )}
      <KachelDruck wert={langerDruck}>
        {/* Nach einer Absage ebenso blass (Punkt 580 der Werkbank): Der
            Stand von vorher steht da, aber geprüft ist er nicht mehr. */}
        <View style={[styles.body, (pending || entity.unbestaetigt) && { opacity: 0.55 }]}>
          {body()}
        </View>
      </KachelDruck>
      {chart}
      {usedIn ? (
        <Pressable
          onPress={onUsedIn}
          accessibilityRole="button"
          accessibilityLabel={`${entity.name}: ${usedIn} – Abläufe öffnen`}
          hitSlop={6}
          style={styles.partOfRow}
        >
          <Ionicons name="git-branch-outline" size={12} color={colors.inkFaint} />
          <Text style={styles.partOfText}>{usedIn}</Text>
        </Pressable>
      ) : null}
    </Card>
  );
}

/** Raumauswahl im Anpassen-Modus: „Kein Raum“ plus alle bekannten Räume. */

// Weiterhin von hier beziehbar - SidePanel u.a. importieren sie so.
export { RadioPanel, ShuffleRepeat, SpotifyPanel } from './entity/medien';
