import { Entity, Scene } from '../api/types';
import { syncDaten } from './syncbox';
import { WARTE_KOMMANDO, neueWarteId } from './szenenwarten';

/**
 * Szenen: den Ist-Zustand einfangen und gespeicherte Aktionen zurücklesen.
 *
 * Beides ist entscheidbar und beides ging schief, solange es in der
 * Bildschirm-Datei steckte: Der Schnappschuss sammelte turn_on statt der
 * gedimmten 15 %, und beim Bearbeiten fiel die Storen-Position weg.
 */

/**
 * Befehle, deren Richtung in unsichtbaren Zusatzdaten steckt.
 *
 * Die Kamera kennt nur `set_privacy` und meint mit `enabled` das eine
 * oder das andere; der Lautsprecher kennt nur `mute` und meint mit
 * `muted` dasselbe Spiel. In der Auswahl braucht es dafür je zwei Chips –
 * ein Chip, der je nach unsichtbarem Zusatz etwas anderes tut, ist
 * keiner. Diese Schlüssel gibt es nur in der Oberfläche; gespeichert wird
 * der echte Befehl.
 */
const RICHTUNGEN = [
  { key: 'privacy_on', command: 'set_privacy', feld: 'enabled', wert: true },
  { key: 'privacy_off', command: 'set_privacy', feld: 'enabled', wert: false },
  { key: 'mute_on', command: 'mute', feld: 'muted', wert: true },
  { key: 'mute_off', command: 'mute', feld: 'muted', wert: false },
] as const;

export const PRIVATSPHAERE_EIN = 'privacy_on';
export const PRIVATSPHAERE_AUS = 'privacy_off';
export const STUMM_EIN = 'mute_on';
export const STUMM_AUS = 'mute_off';

/** Oberflächen-Schlüssel → gespeicherter Befehl (rein, testbar). */
export function richtungBefehl(
  command: string
): { command: string; data: Record<string, boolean> } | null {
  const treffer = RICHTUNGEN.find((eintrag) => eintrag.key === command);
  return treffer ? { command: treffer.command, data: { [treffer.feld]: treffer.wert } } : null;
}

/** Gespeicherter Befehl → Oberflächen-Schlüssel (rein, testbar).
 *
 * Fehlt der Zusatz, gilt die «ein»-Richtung: Wer den Privatsphäre-Modus
 * oder «stumm» in eine Szene nimmt, will fast immer einschalten – und ein
 * Chip muss leuchten, sonst sieht die Zeile aus wie versehentlich drin. */
export function richtungSchluessel(
  command: string,
  data: Record<string, unknown> | undefined
): string | null {
  const passend = RICHTUNGEN.filter((eintrag) => eintrag.command === command);
  if (passend.length === 0) return null;
  const gesetzt = data?.[passend[0].feld];
  return (gesetzt === false ? passend.find((e) => !e.wert) : passend.find((e) => e.wert))!.key;
}

/** Was zu einem «Musik an» dazugehören kann. */
export interface MusikWunsch {
  /** Name der Playlist. Leer heisst «weiterspielen, was lief». */
  playlist?: string;
  /** Auf welcher Box. Leer heisst «dort, wo zuletzt Musik lief». */
  device?: string;
  /** Zufällige Reihenfolge. undefined lässt die Einstellung, wie sie ist. */
  shuffle?: boolean;
}

/**
 * «Musik an» plus Playlist → der Befehl, den der Hub kennt (rein, testbar).
 *
 * «Playlist» war einmal ein eigener Chip neben «Musik an». Wer eine Box
 * in eine Szene nahm und «Musik an» wählte, bekam darunter nichts zu
 * sehen und suchte die Playlist dort, wo sie nicht war. Jetzt ist «Musik
 * an» die eine Antwort und die Playlist ihre Beilage: ohne sie spielt
 * weiter, was lief; mit ihr wird daraus `play_playlist`.
 *
 * `null` heisst «nichts Besonderes» – der Aufrufer nimmt dann den Befehl,
 * wie er dasteht.
 */
export function musikBefehl(
  command: string,
  wunsch: MusikWunsch
): { command: string; data: Record<string, string | boolean> } | null {
  // `play_playlist` steht hier nur noch für Entwürfe, die von irgendwoher
  // mit dem alten Schlüssel kommen. Sie stillschweigend ohne Playlist
  // wegzuschicken wäre der schlimmere Fall.
  if (command !== 'play' && command !== 'play_playlist') return null;
  const playlist = String(wunsch.playlist ?? '').trim();
  if (!playlist) return null;
  const data: Record<string, string | boolean> = { name: playlist };
  if (wunsch.device) data.device = wunsch.device;
  // Nur mitschicken, wenn jemand sich entschieden hat: Sonst stellte eine
  // Szene «Kino» die Reihenfolge des ganzen Kontos um, ohne es zu sagen.
  if (typeof wunsch.shuffle === 'boolean') data.shuffle = wunsch.shuffle;
  return { command: 'play_playlist', data };
}

/**
 * Gespeichertes `play_playlist` zurück in «Musik an» plus Beilage
 * (rein, testbar).
 *
 * Das Gegenstück zu `musikBefehl`. Beim Hub bleibt alles, wie es war –
 * nur im Editor leuchtet jetzt «Musik an» statt eines Chips, den es
 * nicht mehr gibt.
 */
export function musikSchluessel(
  command: string,
  data: Record<string, unknown> | undefined
): (MusikWunsch & { command: string }) | null {
  if (command !== 'play_playlist') return null;
  const shuffle = data?.shuffle;
  return {
    command: 'play',
    playlist: String(data?.name ?? ''),
    device: data?.device ? String(data.device) : undefined,
    shuffle: typeof shuffle === 'boolean' ? shuffle : undefined,
  };
}

/** Eine Aktion, wie der Szenen-Editor sie hält. */
export interface SceneActionDraft {
  entity_id: string;
  command: string;
  rooms?: number[];
  /** Zielposition in Prozent, wenn das Kommando 'set_position' ist. */
  position?: number;
  /** Zielhelligkeit in Prozent, wenn das Kommando 'set_brightness' ist. */
  brightness?: number;
  /** Lichtfarbe (Hex) – wird beim Speichern zu einer eigenen
   *  set_color-Aktion. Kommt aus dem Schnappschuss. */
  color?: string;
  /** Eigene Übergangszeit dieser Lampe in Sekunden. 0 heisst «sofort,
   *  auch wenn die Szene langsam anfährt» – die Nachttischlampe beim
   *  Lichtwecker. undefined heisst: die Zeit der Szene gilt. */
  transition?: number;
  /** Weissanteil als Mirek (153 = tageslichtweiss … 500 = sehr warm).
   *  Nur in Abläufen; Szenen fragen bisher nicht danach. */
  colorTemp?: number;
  /** «Nach Raumhelligkeit»: Der Hub nimmt beim Auslösen die gemessenen
   *  Lux und rechnet die Helligkeit daraus - erst vom Melder, der
   *  auslöst, sonst von einem Fühler im Raum der Lampe. Nur sinnvoll,
   *  wo überhaupt jemand Helligkeit misst. */
  adaptive?: boolean;
  /** «Nach Tageszeit»: Der Hub nimmt die Uhr. Der Weg für die Räume
   *  ohne Fühler - also für die meisten (lib/helligkeitsvorgabe.ts). */
  nachTageszeit?: boolean;
  /** Nachlauf in Sekunden: So lange bleibt die Lampe an, dann schaltet der
   *  Hub sie von selbst aus. 0 oder fehlend heisst «an lassen». */
  offAfter?: number;
  /** Ziel-Lautstärke in Prozent, wenn das Kommando 'set_volume' ist. */
  volume?: number;
  /** Die Beilage eines Schritts, den der Editor (noch) nicht selbst
   *  bearbeitet - unverändert durchgereicht, damit Öffnen und Speichern
   *  ihn nicht verstümmelt (Punkt 798, `durchgereicht`). */
  daten?: Record<string, unknown>;
  /** Zieltemperatur, wenn das Kommando 'set_temperature' ist – beim Grill
   *  in seiner eigenen Einheit (°C oder °F). */
  temperature?: number;
  /** Name der Playlist, wenn das Kommando 'play_playlist' ist. */
  playlist?: string;
  /** Name des Senders, wenn das Kommando 'play_radio' ist. */
  station?: string;
  /** Paket-ID der App, wenn das Kommando 'launch_app' ist. */
  app?: string;
  /** Auf welcher Box die Playlist spielen soll. Leer heisst «dort, wo
   *  zuletzt Musik lief» – in einer Szene ist das eine Wette. */
  device?: string;
  /** Playlist zufällig abspielen. undefined lässt die Einstellung des
   *  Kontos, wie sie ist. */
  shuffle?: boolean;
  /** Der gesprochene Text, wenn das Kommando 'announce' ist. */
  text?: string;
  /** Die Tasten, wenn das Kommando 'key_sequence' ist - Wörter mit
   *  Leerschlag dazwischen, etwa «ps warten:2 r1 rechts kreuz». */
  keys?: string;
  /** Die Wartezeit in Sekunden, wenn das Kommando 'wait' ist. */
  seconds?: number;
  /** Hue Sync Box: der Eingang (`input1` … `input4`). Bei «ein» eine
   *  Beilage - leer heisst «wie er ist» (lib/syncbox.ts, `syncDaten`). */
  syncInput?: string;
  /** Hue Sync Box: der Modus (`video`, `music`, `game`). */
  syncMode?: string;
}

/**
 * Die Aktion, die den aktuellen Zustand eines Geräts festhält (rein,
 * testbar) – Grundlage für «Aktuellen Zustand übernehmen».
 *
 * Mit Helligkeit und Farbe, nicht nur an/aus: Der Kopf von
 * core/scenes.py nennt als Beispiel wörtlich eine Szene «Kino» mit
 * brightness 15 – und genau die liess sich hier nicht bauen. Der
 * Schnappschuss sammelte turn_on ein, und die gedimmte Stimmung wurde
 * beim Auslösen zur vollen Deckenbeleuchtung.
 */
export function snapshotAction(
  entity: Entity
): { entity_id: string; command: string; rooms: number[]; brightness?: number; color?: string } {
  const basis = { entity_id: entity.id, rooms: [] as number[] };
  if (
    entity.kind === 'light' &&
    entity.state.state === 'on' &&
    entity.commands.includes('set_brightness') &&
    typeof entity.state.brightness === 'number'
  ) {
    return {
      ...basis,
      command: 'set_brightness',
      brightness: Math.round(entity.state.brightness),
      ...(entity.commands.includes('set_color') && typeof entity.state.color === 'string'
        ? { color: entity.state.color }
        : {}),
    };
  }
  return { ...basis, command: snapshotCommand(entity) };
}

/** Das Kommando, das den aktuellen Zustand eines Geräts festhält (rein,
 *  testbar) – für alles ohne Helligkeit. */
export function snapshotCommand(entity: Entity): string {
  const state = entity.state.state;
  if (entity.kind === 'cover') {
    const position = entity.state.position;
    if (typeof position === 'number') return position <= 5 ? 'close' : 'open';
    return state === 'closed' ? 'close' : 'open';
  }
  if (entity.kind === 'lock') return state === 'locked' ? 'lock' : 'unlock';
  if (entity.kind === 'camera') {
    // Nicht der Online-Zustand, sondern der Privatsphäre-Schalter: Das
    // ist das Einzige, was sich an einer Kamera stellen lässt.
    return entity.state.privacy === 'on' ? PRIVATSPHAERE_EIN : PRIVATSPHAERE_AUS;
  }
  if (entity.kind === 'vacuum') return state === 'cleaning' ? 'start' : 'dock';
  // Eine Lichtszene hat keinen Zustand, den man einfangen könnte – sie
  // wird aufgerufen. Ohne diese Zeile fiele sie auf «turn_off» zurück und
  // wäre in der Szene ein Befehl, den die Bridge gar nicht kennt.
  if (entity.kind === 'scene') return 'activate';
  // «Aus laufender Musik»: spielt gerade etwas, nimmt die Szene das Abspielen
  // auf – aktiviert man sie später, läuft die Musik weiter.
  if (entity.kind === 'media_player') return state === 'playing' ? 'play' : 'pause';
  if (entity.kind === 'alarm') {
    // Der aktuelle Modus wird zur Szene; unscharf bleibt unscharf.
    if (state === 'unscharf' || !state) return 'disarm';
    const mode = String(entity.state.mode ?? '');
    return mode === 'nacht'
      ? 'arm_night'
      : mode === 'urlaub'
        ? 'arm_vacation'
        : 'arm_away';
  }
  return state === 'on' ? 'turn_on' : 'turn_off';
}

/**
 * Schritte, die der Editor nicht selbst bearbeitet und darum **unverändert**
 * durchreicht (rein, testbar; Punkt 798).
 *
 * Die Weihnachts-Szenen (Hub: `core/weihnachtsszenen.py`) tragen Schritte, für
 * die es im Editor keine Eingabe gibt: einen Ablauf ausschalten, eine
 * Playlist über ihre Kennung starten, die Wiederholung einstellen. Ohne
 * dieses Durchreichen machte das Öffnen und Speichern daraus ein blosses
 * `play` oder `repeat` ohne Beilage - und `repeat` ohne Beilage schaltet
 * Spotify nur um, statt «alles» zu setzen.
 *
 * Eine Playlist **mit Namen** gehört dem Editor (`musikSchluessel`).
 */
export function durchgereicht(
  command: string,
  data: Record<string, unknown> | undefined
): Record<string, unknown> | undefined {
  if (!data || Object.keys(data).length === 0) return undefined;
  if (command === 'automation_enable' || command === 'automation_disable') return data;
  if (command === 'repeat') return data;
  if (command === 'play_playlist' && data.uri && !data.name) return data;
  return undefined;
}

/**
 * Gespeicherte Szenen-Aktionen zurück in die Entwurfsform (rein, testbar).
 *
 * Zwei Dinge, die beim Bearbeiten sonst verloren gehen:
 *
 * - Die **Werte in data**. Vorher fiel schon die Storen-Position weg –
 *   wer eine Szene mit «50 %» öffnete und wieder speicherte, hatte
 *   danach eine mit der Vorgabe.
 * - Die **set_color-Zeile**, die beim Speichern aus dem Farb-Feld
 *   entstand. Sie gehört zurück an ihren set_brightness-Eintrag, sonst
 *   stünde das Licht zweimal in der Liste.
 */
export function sceneActionsToDraft(
  actions: {
    // Fehlt nur bei einem Warte-Schritt - der einzigen Aktion einer
    // Szene ohne Entität.
    entity_id?: string;
    command: string;
    data?: {
      rooms?: number[];
      position?: number;
      brightness?: number;
      color?: string;
      transition?: number;
      enabled?: boolean;
      muted?: boolean;
      volume?: number;
      temperature?: number;
      name?: string;
      station?: string;
      app?: string;
      device?: string;
      shuffle?: boolean;
      text?: string;
      /** Tastenfolge der PlayStation (key_sequence). */
      keys?: string;
      seconds?: number;
      input?: string;
      mode?: string;
    };
  }[]
): SceneActionDraft[] {
  const result: SceneActionDraft[] = [];
  for (const action of actions) {
    if (action.command === WARTE_KOMMANDO) {
      result.push({
        // Rein lokal - beim Speichern lässt AutomationsScreen.tsx sie
        // wieder weg (siehe szenenwarten.ts).
        entity_id: neueWarteId(),
        command: WARTE_KOMMANDO,
        seconds: action.data?.seconds,
      });
      continue;
    }
    if (action.command === 'set_color') {
      const traeger = result.find(
        (entry) => entry.entity_id === action.entity_id && entry.command === 'set_brightness'
      );
      if (traeger) {
        traeger.color = String(action.data?.color ?? '');
        continue;
      }
    }
    const richtung = richtungSchluessel(action.command, action.data);
    // Gespeichert steht play_playlist, im Editor leuchtet «Musik an» mit
    // der Playlist als Beilage – sonst leuchtete beim Öffnen gar nichts.
    const daten = durchgereicht(action.command, action.data as Record<string, unknown> | undefined);
    const musik = daten ? null : musikSchluessel(action.command, action.data);
    result.push({
      entity_id: action.entity_id ?? '',
      command: musik?.command ?? richtung ?? action.command,
      daten,
      rooms: action.data?.rooms,
      position: action.data?.position,
      brightness: action.data?.brightness,
      volume: action.data?.volume,
      temperature: action.data?.temperature,
      // Die Playlist steht beim Hub unter 'name' – ein eigenes Feld im
      // Entwurf, damit sie nicht mit dem Namen der Szene verwechselt wird.
      playlist: action.data?.name,
      station: action.data?.station,
      app: action.data?.app,
      device: action.data?.device,
      shuffle: musik?.shuffle,
      transition: action.data?.transition,
      color: action.command === 'set_color' ? String(action.data?.color ?? '') : undefined,
      text: action.data?.text,
      keys: action.data?.keys,
      syncInput: action.data?.input,
      syncMode: action.data?.mode,
    });
  }
  return result;
}


/** Eine Aktion, wie der Hub sie in einer Szene führt. */
export interface SzenenAktion {
  entity_id?: string;
  command: string;
  data?: Record<string, unknown>;
}

/**
 * Die Aktionen einer Szene im Entwurf als das, was der Hub speichert
 * (rein, testbar).
 *
 * Herausgelöst aus dem Speichern der Szene (AutomationsScreen), weil sie
 * seit Punkt 791 zweimal gebraucht wird: für die Aktionen und für das
 * «Danach» - beide haben dieselbe Form und dieselbe Prüfung, und zwei
 * Abschriften würden auseinanderlaufen.
 */
export function entwurfZuAktionen(actions: SceneActionDraft[]): SzenenAktion[] {
  return actions
    .filter((action) => action.entity_id)
    // flatMap, weil aus einem Eintrag zwei Aktionen werden können:
    // Helligkeit und Farbe sind zwei Befehle an dasselbe Licht.
    .flatMap(
      ({
        entity_id,
        command,
        rooms,
        position,
        brightness,
        color,
        transition,
        volume,
        temperature,
        playlist,
        station,
        app,
        device,
        shuffle,
        text,
        keys,
        seconds,
        syncInput,
        syncMode,
        daten,
      }): SzenenAktion[] => {
      // Ein Warte-Schritt hat keine Entität - seine lokale
      // Kennung (szenenwarten.ts, `neueWarteId`) ist nur dazu da,
      // ihn im Editor anzufassen, und gehört nicht zum Hub.
      if (command === 'wait') {
        return [{ command, data: { seconds: Math.max(0, Number(seconds) || 0) } }];
      }
      // Ein Schritt, den der Editor nicht selbst kennt: wie gespeichert.
      if (daten) {
        return [{ entity_id, command, data: daten }];
      }
      // Kamera und Lautsprecher kennen je einen Befehl, dessen
      // Richtung in unsichtbaren Zusatzdaten steckt. In der Auswahl
      // sind es zwei Chips.
      const richtung = richtungBefehl(command);
      if (richtung) {
        return [{ entity_id, command: richtung.command, data: richtung.data }];
      }
      // Durchsage: der Text, und die Lautstärke nur, wenn eine
      // gewählt wurde - sonst gilt die übliche (core/say.py).
      if (command === 'announce') {
        return [
          {
            entity_id,
            command,
            data: {
              text: (text ?? '').trim(),
              ...(volume ? { volume } : {}),
            },
          },
        ];
      }
      // Die Tastenfolge der PlayStation geht als Text zum Hub; lesen
      // und prüfen tut er (`tastenfolge` in playstation.py).
      if (command === 'key_sequence') {
        return [{ entity_id, command, data: { keys: (keys ?? '').trim() } }];
      }
      if (command === 'set_volume') {
        return [{ entity_id, command, data: { volume: volume ?? 30 } }];
      }
      // Die Zieltemperatur des Grills – ohne diesen Zweig stünde in
      // der Szene ein set_temperature ohne Zahl.
      if (command === 'set_temperature') {
        return [{ entity_id, command, data: { temperature: temperature ?? 120 } }];
      }
      // «Musik an» mit gewählter Playlist wird zu play_playlist: Der
      // Hub sucht sie über ihren Namen, weckt die Ziel-Box notfalls
      // über das Cast-Protokoll und stellt die Reihenfolge ein.
      const musik = musikBefehl(command, { playlist, device, shuffle });
      if (musik) {
        return [{ entity_id, command: musik.command, data: musik.data }];
      }
      // Radio: der Sendername, und wenn gewählt die Box. Ohne Box
      // spielt der Hub dort, wo zuletzt Radio lief – in einer Szene
      // ist das eine Wette, deshalb steht die Wahl im Editor.
      if (command === 'play_radio') {
        return [
          {
            entity_id,
            command,
            data: { station: station ?? '', ...(device ? { device } : {}) },
          },
        ];
      }
      if (command === 'launch_app') {
        return [{ entity_id, command, data: { app: app ?? '' } }];
      }
      // Hue Sync Box: «ein» mit Eingang und Modus, oder nur eines
      // davon (Punkt 751). Ohne Wahl bleibt es beim blossen Befehl.
      const sync = syncDaten(command, { syncInput, syncMode });
      if (sync) {
        return [{ entity_id, command, data: sync }];
      }
      if (command === 'clean_rooms') {
        return [{ entity_id, command, data: { rooms: rooms ?? [] } }];
      }
      if (command === 'set_position') {
        return [{ entity_id, command, data: { position: position ?? 50 } }];
      }
      if (command === 'set_brightness') {
        return [
          {
            entity_id,
            command,
            data: {
              brightness: brightness ?? 50,
              ...(transition !== undefined ? { transition } : {}),
            },
          },
          ...(color ? [{ entity_id, command: 'set_color', data: { color } }] : []),
        ];
      }
      return [{ entity_id, command }];
    }
    );
}

/** Ein Befehl, der einen Zustand von vorher wiederherstellt. */
export interface RueckwegBefehl {
  entity_id: string;
  command: string;
  data?: Record<string, number | string>;
}

/**
 * Der Rückweg nach dem Ausprobieren einer Szene (rein, testbar).
 *
 * Vor dem Auslösen aufgerufen: Für jedes Gerät der Szene der Befehl, der
 * den *jetzigen* Zustand wiederherstellt. So wird aus «speichern, ins
 * Zimmer gehen, schauen, zurück, ändern» ein «Ausprobieren» mit einem
 * «Doch nicht» daneben.
 *
 * Nur, was sich gefahrlos zurückstellen lässt:
 *
 * - Lichter und Schalter samt Helligkeit – der Hauptfall.
 * - Storen auf ihre gemerkte Position.
 * - Ein Schloss wird höchstens wieder *ab*geschlossen. Ein Rückgängig,
 *   das eine Türe aufschliesst, ist keins.
 * - Die Alarmanlage gar nicht: Wer sie in einer Szene schaltet, soll das
 *   bewusst zurücknehmen, nicht über einen Sammelknopf.
 */
export function szenenRueckweg(
  entities: Entity[],
  entityIds: string[]
): RueckwegBefehl[] {
  const befehle: RueckwegBefehl[] = [];
  for (const id of new Set(entityIds)) {
    const entity = entities.find((entry) => entry.id === id);
    if (!entity) continue;
    const state = entity.state.state;
    if (entity.kind === 'cover') {
      if (
        typeof entity.state.position === 'number' &&
        entity.commands.includes('set_position')
      ) {
        befehle.push({
          entity_id: id,
          command: 'set_position',
          data: { position: Math.round(entity.state.position) },
        });
      }
      continue;
    }
    if (entity.kind === 'lock') {
      if (state === 'locked') befehle.push({ entity_id: id, command: 'lock' });
      continue;
    }
    if (entity.kind === 'alarm' || entity.kind === 'vacuum') continue;
    if (!entity.commands.includes('turn_off')) continue;
    if (state === 'on') {
      if (
        typeof entity.state.brightness === 'number' &&
        entity.commands.includes('set_brightness')
      ) {
        befehle.push({
          entity_id: id,
          command: 'set_brightness',
          data: { brightness: Math.round(entity.state.brightness) },
        });
      } else {
        befehle.push({ entity_id: id, command: 'turn_on' });
      }
    } else if (state === 'off') {
      befehle.push({ entity_id: id, command: 'turn_off' });
    }
  }
  return befehle;
}

/**
 * Die Szenen, die in diesem Raum etwas tun (rein, testbar).
 *
 * Zwei Fälle, und die Reihenfolge ist der ganze Punkt:
 *
 *  - **Mit `room`** gehört die Szene genau dorthin. Wer im Editor
 *    «Wohnzimmer» wählt, meint das Wohnzimmer - und nicht jedes Zimmer,
 *    in dem «Schlafen» nebenbei ein Licht löscht. Vorher stand
 *    «Kino · Wohnzimmer» auf jeder Kachel des Hauses, weil die Szene
 *    überall etwas anfasst.
 *  - **Ohne `room`** entscheidet, was sie schaltet: «Feierabend» betrifft
 *    Wohnzimmer, Küche und die Storen und soll in jedem dieser Räume
 *    stehen, ohne dass sich jemand für einen entscheiden muss.
 *
 * Ausdrücklich sticht abgeleitet - sonst wäre die Wahl im Editor eine
 * Attrappe.
 */
/**
 * Die Szenen, die auf die Raumkachel passen (rein, testbar).
 *
 * Auf der Übersicht steht neben dem Raumnamen Platz, der bisher leer
 * blieb – und die Szene des Zimmers lag zwei Tipps entfernt: erst den
 * Raum öffnen, dann die Szene. Für «Kino» im Wohnzimmer ist das ein Weg
 * zu viel.
 *
 * Bewusst nur wenige: Eine Kachel, die sechs Szenenknöpfe trägt, ist
 * keine Übersicht mehr. Wer alle braucht, öffnet den Raum – dort stehen
 * sie vollständig. Vorrang haben Szenen, die diesem Raum ausdrücklich
 * zugeteilt sind; erst danach die, die bloss ein Gerät darin schalten.
 */
export function szenenFuerKachel<
  S extends { room?: string | null; entity_ids: string[] },
>(scenes: S[], entities: Entity[], room: string, max = 2): S[] {
  const passend = szenenFuerRaum(scenes, entities, room);
  const eigene = passend.filter((scene) => scene.room === room);
  const fremde = passend.filter((scene) => scene.room !== room);
  return [...eigene, ...fremde].slice(0, Math.max(0, max));
}

export function szenenFuerRaum<S extends { room?: string | null; entity_ids: string[] }>(
  scenes: S[],
  entities: Entity[],
  room: string
): S[] {
  const imRaum = new Set(
    entities.filter((entity) => entity.room === room).map((entity) => entity.id)
  );
  return scenes.filter((scene) =>
    scene.room
      ? scene.room === room
      : scene.entity_ids.some((id) => imRaum.has(id))
  );
}

/** Vorsatz für eine Lichtszene der Bridge in der Szenenreihe eines Raums.
 *
 *  Sie ist ein Gerät und keine Szene des Hubs - ausgelöst wird sie mit
 *  ``activate`` auf der Entität, nicht über die Szenen-Route. Der
 *  Vorsatz hält beides in einer Reihe auseinander, ohne dass die Reihe
 *  zwei Listen führen muss. */
const GERAETESZENE = 'geraet:';

/**
 * Alle Szenen eines Raums in einer Reihe (rein, testbar).
 *
 * Zwei Quellen, ein Griff: die Szenen des Hubs und die auf der Bridge
 * gespeicherten Lichtszenen (Philips Hue). Sie standen bisher an zwei
 * Orten - die einen als Gruppe «Szenen» zuoberst, die anderen weiter
 * unten als eigene Kategorie «Lichtszene» zwischen den Gerätekacheln,
 * hinter Beleuchtung, Store und Medien. Wer im Büro «Sternenhimmel»
 * wollte, scrollte daran vorbei. Für den, der davorsteht, ist beides
 * dasselbe: ein Knopf, eine Stimmung.
 *
 * Die Lichtszenen kommen hinten und alphabetisch: Eine Bridge liefert
 * sie in ihrer eigenen Reihenfolge, und selbst angelegte Szenen sind
 * die, die jemand für dieses Zimmer gemeint hat.
 *
 * Zwei Listen, und der Unterschied ist gewollt: Wohin eine Szene des
 * Hubs gehört, entscheidet sich an *allen* Geräten des Raums - sie
 * verschwände sonst, weil eine ihrer Lampen ausgeblendet ist. Die
 * Lichtszenen dagegen sind selbst Kacheln; wer eine ausblendet, will
 * sie nicht sehen, auch nicht als Knopf.
 */
export function raumSzenen(
  scenes: Scene[],
  entities: Entity[],
  room: string,
  sichtbar: Entity[] = entities
): Scene[] {
  const lichtszenen = sichtbar
    .filter(
      (entity) =>
        entity.room === room &&
        entity.kind === 'scene' &&
        entity.commands.includes('activate')
    )
    .map((entity) => ({
      id: `${GERAETESZENE}${entity.id}`,
      name: entity.name,
      icon: 'color-palette-outline',
      entity_ids: [entity.id],
      // Die Bridge sagt selbst, ob ihre Szene gerade steht - derselbe
      // gefüllte Knopf wie bei einer Szene des Hubs.
      active: entity.state.state === 'on',
    }))
    .sort((a, b) => a.name.localeCompare(b.name, 'de-CH'));
  return [...szenenFuerRaum(scenes, entities, room), ...lichtszenen];
}

/**
 * Steckt hinter dieser Kennung eine Lichtszene der Bridge? (rein, testbar)
 *
 * Gibt die Entitäts-Id zurück - dann wird `activate` geschickt statt die
 * Szene des Hubs ausgelöst. `null` heisst: eine gewöhnliche Szene.
 */
export function szeneGeraet(sceneId: string): string | null {
  return sceneId.startsWith(GERAETESZENE)
    ? sceneId.slice(GERAETESZENE.length)
    : null;
}
