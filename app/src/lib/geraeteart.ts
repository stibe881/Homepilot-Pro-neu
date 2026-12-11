/**
 * Wofür ein Gerät steht, in einem Wort.
 *
 * In den Abläufen standen bisher nur Namen: «Flur», «Flur 2», «Sensor
 * Flur». Welches davon das Licht ist und welches der Melder, wusste nur,
 * wer die Anlage eingerichtet hat – und auch der nicht mehr nach einem
 * halben Jahr. Die Art danebenzuschreiben kostet eine Zeile und erspart
 * das Raten.
 *
 * Bewusst die Sprache der Wohnung und nicht die des Hubs: «Saugroboter»,
 * nicht «vacuum»; «Leuchte», nicht «group». Wo die Art nicht eindeutig
 * ist, steht lieber das Allgemeine («Melder») als eine falsche
 * Behauptung.
 *
 * Rein und ohne React – deshalb hier und nicht im Bildschirm, und
 * deshalb von überall verwendbar.
 */
import type { Entity } from '../api/types';
import { istPlaystation } from './playstation';
import { istSyncBox } from './syncbox';
import type { Symbolname } from './symbole';

/**
 * Melderarten, wie der Hub sie als `device_class` mitschickt.
 *
 * «contact» bleibt das Sammelwort: Homematic weiss beim Fensterkontakt
 * nicht, ob er an einem Fenster oder an einer Türe hängt
 * (homematic_channels.guess_device_class). Wo eine Integration es weiss
 * - Zigbee, Matter, das Schloss mit Türsensor -, sagt sie «door» oder
 * «window», und dann gehört das Genauere hin: An der Alarmanlage ist es
 * genau der Unterschied, der nachts über «wacht mit» entscheidet.
 */
const MELDER: Record<string, string> = {
  motion: 'Bewegungsmelder',
  occupancy: 'Präsenzmelder',
  presence: 'Präsenzmelder',
  contact: 'Fenster-/Türkontakt',
  door: 'Türkontakt',
  garage_door: 'Garagentor',
  window: 'Fensterkontakt',
  smoke: 'Rauchmelder',
  gas: 'Gasmelder',
  moisture: 'Wassermelder',
  vibration: 'Erschütterungsmelder',
  tamper: 'Sabotagekontakt',
};

/** Messwertarten – am `device_class`, sonst an der Einheit erkannt. */
const MESSWERT: Record<string, string> = {
  temperature: 'Temperaturfühler',
  humidity: 'Feuchtefühler',
  illuminance: 'Helligkeitsfühler',
  power: 'Verbrauchsmessung',
  energy: 'Verbrauchsmessung',
  battery: 'Batteriestand',
  co2: 'CO₂-Fühler',
};

const NACH_EINHEIT: Record<string, string> = {
  '°C': 'Temperaturfühler',
  '%': 'Messwert',
  W: 'Verbrauchsmessung',
  kWh: 'Verbrauchsmessung',
  lx: 'Helligkeitsfühler',
  ppm: 'CO₂-Fühler',
};

/**
 * Ist das ein Fernseher? (rein, testbar)
 *
 * Beides sind für den Hub «media_player», im Haushalt aber zwei ganz
 * verschiedene Dinge: Auf einer Box läuft Musik, ein Fernseher hat ein
 * Bild, Apps und eine Fernbedienung. Wo es um Musik geht – der Player
 * auf der Startseite, eine Durchsage – hat er nichts verloren.
 *
 * Zwei Wege, ihn zu erkennen, und beide werden gebraucht:
 *
 * 1. **Das Gerät sagt es** (`has_screen`). Ein Cast-fähiger Fernseher
 *    meldet sich bei Google als Videogerät, kennt aber weder Steuerkreuz
 *    noch App-Start – für den Hub sah er aus wie eine Box. Genau daran
 *    hing der Fehler: Er stand in der Boxenwahl der Startseite, und lief
 *    abends ein Film, war er dort die gezeigte Karte.
 * 2. **Die Befehle verraten es.** Was ein Steuerkreuz oder einen
 *    App-Start kennt, ist ein Fernseher – auch der nächste, der von
 *    seiner Integration kein `has_screen` mitbekommt.
 *
 * Ein Chromecast-Stick am Fernseher zählt als Fernseher: Er meldet sich
 * als Videogerät, und den Ton macht ohnehin das Gerät, an dem er hängt.
 */
export function isTelevision(entity: Entity): boolean {
  if (entity.kind !== 'media_player') return false;
  if (entity.state?.has_screen === true) return true;
  // Wehrhaft gegen Einträge ohne Befehlsliste: Diese Prüfung läuft über
  // jedes Medien-Gerät, und ein einziger Ausrutscher darüber nähme den
  // ganzen Player von der Startseite – Playlists inbegriffen. Im Zweifel
  // also keine Behauptung, es sei ein Fernseher.
  if (!Array.isArray(entity.commands)) return false;
  return entity.commands.some(
    (command) => command === 'dpad_up' || command === 'launch_app'
  );
}

/**
 * Was ein Licht oder Schalter im Haushalt wirklich ist (Punkt 757).
 *
 * Gemeldet mit Bild: eine warm leuchtende Lichtkachel «K2 Plus – An –
 * Licht». Der K2 Plus ist ein 3D-Drucker; seine Anbindung meldet alles,
 * was an und aus geht, als Licht. Wer es besser weiss, wählt es im
 * Anpassen-Blatt - und der Hub führt das Gerät dann auch so
 * (hub: core/geraeteart.py, dieselben Schlüssel; ein Test hält die
 * Listen gleich): Ein Drucker geht bei «alle Lichter aus» nicht mit aus.
 */
export const GERAETEARTEN: { key: string; label: string; icon: Symbolname; kind: 'light' | 'switch' }[] = [
  { key: 'licht', label: 'Licht', icon: 'bulb-outline', kind: 'light' },
  { key: 'steckdose', label: 'Schalter / Steckdose', icon: 'flash-outline', kind: 'switch' },
  { key: 'drucker', label: 'Drucker', icon: 'print-outline', kind: 'switch' },
  { key: 'bildschirm', label: 'Bildschirm', icon: 'desktop-outline', kind: 'switch' },
  { key: 'ventilator', label: 'Ventilator', icon: 'aperture-outline', kind: 'switch' },
  { key: 'heizung', label: 'Heizung', icon: 'flame-outline', kind: 'switch' },
  { key: 'pumpe', label: 'Pumpe', icon: 'water-outline', kind: 'switch' },
  { key: 'ladegeraet', label: 'Ladegerät', icon: 'battery-charging-outline', kind: 'switch' },
  { key: 'geraet', label: 'Gerät', icon: 'cube-outline', kind: 'switch' },
];

/**
 * «Wie gemeldet», ausdrücklich gewählt (hub: `GEMELDET` in core/geraeteart.py).
 *
 * Der Hub schliesst ohne Wahl aus dem Namen - «Monitore» ist ein
 * Bildschirm, «K2 Plus» ein Drucker. Wer das nicht will, muss es sagen
 * können: Ein leeres Feld hiesse «rate weiter».
 */
export const ART_GEMELDET = 'gemeldet';

/** Welcher Eintrag im Blatt «Was ist das?» angehakt ist (rein, testbar). */
export function artGewaehlt(wahl: string | null, aktuell: string | null | undefined): boolean {
  if (wahl === ART_GEMELDET) return aktuell == null || aktuell === ART_GEMELDET;
  return wahl === aktuell;
}

/** Die gewählte Art, wenn es eine gibt (rein, testbar). */
export function gewaehlteArt(entity: Pick<Entity, 'device_art'>) {
  return GERAETEARTEN.find((art) => art.key === entity.device_art) ?? null;
}

/**
 * Lässt sich die Art dieses Geräts wählen? (rein, testbar)
 *
 * Nur was die Integration als Licht oder Schalter meldet - und davon
 * nicht, was gar kein Gerät ist: zusammengefasste Leuchten, Merker und
 * die Sync Box wissen selbst, was sie sind.
 */
export function artWaehlbar(entity: Entity): boolean {
  const gemeldet = entity.native_kind ?? entity.kind;
  if (gemeldet !== 'light' && gemeldet !== 'switch') return false;
  if (entity.integration === 'group' || entity.integration === 'helpers') return false;
  if (entity.combined_into) return false;
  return !(Array.isArray(entity.commands) && istSyncBox(entity));
}

/** Als was die App das Gerät nach einer Wahl führt (rein, testbar) -
 *  dieselbe Regel wie `wirksame_art` im Hub, für die Zeit, bis er
 *  geantwortet hat. */
export function artNachWahl(entity: Entity, wahl: string | null): string {
  const gemeldet = entity.native_kind ?? entity.kind;
  return GERAETEARTEN.find((art) => art.key === wahl)?.kind ?? gemeldet;
}

export function deviceKindLabel(entity: Entity): string {
  const deviceClass = String(entity.state?.device_class ?? '');

  switch (entity.kind) {
    case 'light':
      // Eine zusammengefasste Leuchte ist kein weiteres Licht, sondern
      // die Fernbedienung für fünf – das muss man sehen, sonst schaltet
      // ein Ablauf einen einzelnen Spot statt der Deckenlampe.
      if (entity.integration === 'group') return 'Leuchte (mehrere Lampen)';
      if (entity.combined_into) return 'Licht (Teil einer Leuchte)';
      return 'Licht';

    case 'switch':
      if (entity.integration === 'group') return 'Gruppe (Schalter)';
      // Merker der Helfer-Integration: kein Gerät, sondern ein Schalter
      // ohne Draht, den Abläufe untereinander benutzen.
      if (entity.integration === 'helpers') return 'Merker';
      // Die Hue Sync Box (Punkt 754): Für den Hub ein Schalter, weil ihr
      // Lichtspiel an und aus geht - eine Steckdose ist sie nicht, und
      // unter «Schalter / Steckdose» suchte sie im Zimmer niemand.
      if (Array.isArray(entity.commands) && istSyncBox(entity)) return 'Lichtspiel';
      // Im Anpassen-Blatt gewählt (Punkt 757): «Drucker», «Ventilator» …
      return gewaehlteArt(entity)?.label ?? 'Schalter / Steckdose';

    case 'binary_sensor':
      // Anwesenheit sieht wie ein Melder aus, ist aber keiner: Sie sagt,
      // ob jemand zuhause ist, nicht ob sich etwas bewegt. Und nur der
      // Geofence sagt das – UniFi weiss, welches Gerät im Netz hängt,
      // was etwas anderes ist und darum auch anders heisst.
      if (entity.integration === 'geofence') return 'Anwesenheit';
      if (entity.integration === 'unifi') return 'Gerät im WLAN';
      return MELDER[deviceClass] ?? 'Melder';

    case 'sensor':
      return (
        MESSWERT[deviceClass] ??
        NACH_EINHEIT[String(entity.state?.unit ?? '')] ??
        'Messwert'
      );

    case 'cover':
      return 'Store / Rollladen';
    case 'lock':
      return 'Schloss / Türöffner';
    case 'vacuum':
      return 'Saugroboter';
    case 'camera':
      return 'Kamera';
    case 'button':
      return 'Taster';
    case 'alarm':
      return 'Alarmanlage';
    // «Lichtszene» und nicht «Szene»: Die Szenen des Hubs stehen in der
    // App an anderer Stelle, und zwei Dinge desselben Namens nebeneinander
    // sind eines zu viel.
    case 'scene':
      return 'Lichtszene';
    case 'alert':
      return 'Warnung';
    case 'appliance':
      return 'Haushaltsgerät';
    case 'weather':
      return 'Wetter';
    case 'calendar':
      return 'Kalender';

    case 'media_player':
      // Die PlayStation ist für den Hub ein Fernseher mit Steuerkreuz
      // (Punkt 643) - im Haushalt aber eine Spielkonsole, und so heisst
      // sie auch in den Abläufen und im Wähler.
      if (istPlaystation(entity)) return 'Spielkonsole';
      return isTelevision(entity) ? 'Fernseher' : 'Lautsprecher';

    // Der Einschlaf-Timer des Fernsehers als eigene Kachel.
    case 'timer':
      return 'Timer';

    default:
      return 'Gerät';
  }
}

/** Das Symbol eines Messwerts - am `device_class`, sonst an der Einheit
 *  erkannt, wie das Wort in `deviceKindLabel`. */
const MESSWERT_SYMBOL: Record<string, Symbolname> = {
  temperature: 'thermometer-outline',
  humidity: 'water-outline',
  illuminance: 'sunny-outline',
  power: 'flash-outline',
  energy: 'flash-outline',
  battery: 'battery-half-outline',
  co2: 'leaf-outline',
};

const SYMBOL_NACH_EINHEIT: Record<string, Symbolname> = {
  '°C': 'thermometer-outline',
  '%': 'water-outline',
  W: 'flash-outline',
  kWh: 'flash-outline',
  lx: 'sunny-outline',
  ppm: 'leaf-outline',
};

/**
 * Das Symbol zur Art – dasselbe Vokabular wie die Kacheln, und seit
 * Punkt 611 der Werkbank die **einzige** Quelle dafür.
 *
 * Daneben stand eine zweite Tabelle (`KIND_ICONS` in RoomTile.tsx), und
 * die beiden widersprachen sich: Im Grundriss und in der Übersicht war
 * der Bewegungsmelder ein Radioknopf und der Feuchtefühler ein
 * Thermometer, im Ablauf-Editor ein Männchen und ein Tachometer. Keine
 * von beiden kannte die Einheit eines Messwerts - Feuchte, Leistung,
 * CO₂ und Helligkeit sahen überall gleich aus, ausgerechnet am
 * Wandpanel-Grundriss, wo das Symbol das Einzige ist, was man sieht.
 * Jetzt kommt das Sinnbild eines `sensor` aus `device_class` oder
 * Einheit, mit demselben Schlüssel wie sein Wort.
 */
export function deviceKindIcon(entity: Entity): Symbolname {
  const deviceClass = String(entity.state?.device_class ?? '');
  switch (entity.kind) {
    case 'light':
      return entity.integration === 'group' ? 'bulb' : 'bulb-outline';
    case 'switch':
      if (entity.integration === 'helpers') return 'flag-outline';
      if (Array.isArray(entity.commands) && istSyncBox(entity)) return 'color-filter-outline';
      return gewaehlteArt(entity)?.icon ?? 'flash-outline';
    case 'binary_sensor':
      if (deviceClass === 'motion' || deviceClass === 'presence') return 'walk-outline';
      if (deviceClass === 'occupancy') return 'walk-outline';
      if (deviceClass === 'smoke' || deviceClass === 'gas') return 'flame-outline';
      if (deviceClass === 'moisture') return 'water-outline';
      if (deviceClass === 'vibration') return 'pulse-outline';
      if (deviceClass === 'tamper') return 'hand-left-outline';
      if (deviceClass === 'window') return 'grid-outline';
      if (deviceClass === 'contact' || deviceClass === 'door') return 'log-in-outline';
      if (deviceClass === 'garage_door') return 'car-outline';
      if (entity.integration === 'geofence') return 'people-outline';
      // Ein WLAN-Fühler bekommt das Netz-Sinnbild, keine Leute: Er zählt
      // Geräte, nicht Menschen.
      if (entity.integration === 'unifi') return 'wifi-outline';
      return 'ellipse-outline';
    case 'sensor':
      return (
        MESSWERT_SYMBOL[deviceClass] ??
        SYMBOL_NACH_EINHEIT[String(entity.state?.unit ?? '')] ??
        'speedometer-outline'
      );
    case 'cover':
      return 'browsers-outline';
    case 'lock':
      return 'lock-closed-outline';
    case 'vacuum':
      return 'sparkles-outline';
    case 'camera':
      return 'videocam-outline';
    case 'button':
      return 'radio-button-on-outline';
    case 'alarm':
      return 'shield-outline';
    case 'scene':
      return 'color-palette-outline';
    case 'alert':
      return 'warning-outline';
    case 'appliance':
      return 'cube-outline';
    case 'weather':
      return 'partly-sunny-outline';
    case 'calendar':
      return 'calendar-outline';
    case 'media_player':
      if (istPlaystation(entity)) return 'game-controller-outline';
      return isTelevision(entity) ? 'tv-outline' : 'musical-notes-outline';
    case 'timer':
      return 'moon-outline';
    default:
      return 'ellipse-outline';
  }
}

/**
 * Ein Muster je Geräteart, wie sie im Haus vorkommen (rein, testbar) -
 * Punkt 611 der Werkbank.
 *
 * Für das Musterblatt unter System und für den Symboltest: Beide
 * wollen wissen, welche Sinnbilder `deviceKindIcon` überhaupt
 * herausgibt, ohne den Schalter Zeile für Zeile abzuschreiben - eine
 * abgeschriebene Liste wäre nach der ersten neuen Art eine Lüge.
 */
export function geraeteartMuster(): { label: string; icon: Symbolname }[] {
  const muster = (kind: string, state: Entity['state'] = {}, extra: Partial<Entity> = {}): Entity => ({
    id: `${kind}.muster`,
    kind,
    name: '',
    integration: 'demo',
    state,
    commands: [],
    available: true,
    ...extra,
  });
  const entitaeten: Entity[] = [
    muster('light'),
    muster('light', {}, { integration: 'group' }),
    muster('switch'),
    muster('switch', {}, { integration: 'helpers' }),
    ...['motion', 'contact', 'window', 'garage_door', 'smoke', 'moisture', 'vibration', 'tamper'].map(
      (device_class) => muster('binary_sensor', { device_class })
    ),
    muster('binary_sensor', {}, { integration: 'geofence' }),
    muster('binary_sensor', {}, { integration: 'unifi' }),
    ...['temperature', 'humidity', 'illuminance', 'power', 'battery', 'co2'].map((device_class) =>
      muster('sensor', { device_class })
    ),
    muster('sensor'),
    muster('cover'),
    muster('lock'),
    muster('vacuum'),
    muster('camera'),
    muster('button'),
    muster('alarm'),
    muster('scene'),
    muster('alert'),
    muster('appliance'),
    muster('weather'),
    muster('calendar'),
    muster('media_player'),
    muster('media_player', { has_screen: true }),
    muster('media_player', { has_screen: true }, { integration: 'playstation' }),
    muster('timer'),
  ];
  return entitaeten.map((entity) => ({
    label: deviceKindLabel(entity),
    icon: deviceKindIcon(entity),
  }));
}

/**
 * Die Art eines Melders, auch ohne die ganze Entität (rein, testbar).
 *
 * Die Alarmanlage bekommt ihre Sensoren nicht als Entitäten, sondern als
 * knappe Liste vom Hub (`/api/alarm` → candidates): Kennung, Name, Raum,
 * `kind` und `device_class`. Das genügt für die Art - aber nur fast:
 * Erst die volle Entität weiss, dass ein binärer Melder der Geofence ist
 * («Anwesenheit») und kein Präsenzmelder. Deshalb zuerst nachschlagen,
 * und nur wenn sie fehlt, aus den mitgelieferten Feldern eine bauen.
 *
 * Antwort ist immer beides - Wort und Symbol: Wo die Art danebensteht,
 * steht sie in einer engen Zeile, und das Sinnbild trägt sie über die
 * Breite eines Telefons.
 */
export function melderArt(
  sensor: { entity_id: string; kind: string; device_class?: string | null },
  entities: Entity[]
): { label: string; icon: Symbolname } {
  const entity =
    entities.find((eintrag) => eintrag.id === sensor.entity_id) ??
    ({
      id: sensor.entity_id,
      kind: sensor.kind,
      name: '',
      integration: '',
      state: { device_class: sensor.device_class ?? undefined },
      commands: [],
      available: true,
    } as Entity);
  return { label: deviceKindLabel(entity), icon: deviceKindIcon(entity) };
}

/** Musikbox oder Fernseher? (rein, testbar)
 *
 * Beide sind für den Hub «media_player» – bedienen möchte man sie aber an
 * verschiedenen Orten. Der Player auf der Startseite ist die Stelle für
 * «was läuft gerade und mach lauter»; ein Fernseher gehört dort nicht hin,
 * seine Karte im Raum kann ohnehin mehr (Apps, Einschlaf-Timer, Tasten).
 *
 * Unterschieden wird an den Befehlen, nicht am Hersteller: Was ein
 * Steuerkreuz oder einen App-Start kennt, ist ein Fernseher. Das gilt auch
 * für den nächsten, der nicht von Nvidia kommt.
 */
/** Zeigt die Medienkarte einen Stopp-Knopf? (rein, testbar)
 *
 * Pause hält nur an: Die Cast-Sitzung bleibt auf der Box stehen, hält
 * den Empfänger besetzt und lässt sich jederzeit wieder aufwecken -
 * auf dem Display steht weiter die App. «Stopp» (turn_off) beendet die
 * Sitzung wirklich, die Box steht danach frei da.
 *
 * Nur wo beides zutrifft: Die Box kennt turn_off (Spotify und Radio
 * kennen es nicht - dort IST Pause das Ende), und es steht eine
 * Sitzung - auch eine pausierte, denn gerade die besetzt die Box,
 * ohne dass man es hört. Im Leerlauf gäbe es nichts zu beenden.
 */
export function zeigtStopp(entity: Entity): boolean {
  if (!entity.commands.includes('turn_off')) return false;
  return LAEUFT.includes(String(entity.state.state ?? ''));
}

/** Zustände, in denen eine Sitzung steht - auch die pausierte. */
const LAEUFT = ['playing', 'paused', 'buffering'];

/**
 * Welches Gerät der Stopp-Knopf beendet - null heisst: kein Knopf
 * (rein, testbar).
 *
 * Die Medienkarte zeigt nicht immer eine Box: Auf der Startseite zeigt
 * sie meist Spotify oder das Radio, im Zimmer die Box des Zimmers
 * (lib/musikwahl.ts, pickPlayer). Spotify und Radio kennen kein
 * `turn_off` - sie sind nur die Quelle, besetzt ist die Box. Darum
 * fehlte der Stopp-Knopf auf der Startseite, während er im Zimmer
 * stand: dieselbe Karte, zwei verschiedene Geräte darin.
 *
 * Steht also eine Quelle vor uns, sucht der Knopf die Box, auf der sie
 * gerade spielt (`state.device`, in der App unter dem Anzeigenamen -
 * derselbe Abgleich wie in der Boxen-Liste der Karte). Nicht die
 * gewünschte Box: Auf der ist nichts zu beenden, solange dort nichts
 * läuft.
 */
export function stoppZiel(
  gezeigt: Entity,
  players: Entity[],
  activeDevice?: string | null
): Entity | null {
  if (zeigtStopp(gezeigt)) return gezeigt;
  if (!hatEigeneAuswahl(gezeigt)) return null;
  if (!LAEUFT.includes(String(gezeigt.state.state ?? ''))) return null;
  const name = (activeDevice ?? '').trim();
  if (!name) return null;
  // Der Zustand der Box selbst zählt hier absichtlich nicht: Läuft
  // Spotify auf ihr, meldet die Cast-Integration je nach Empfänger
  // «idle» - die Sitzung besteht trotzdem, und genau die soll weg.
  return players.find((box) => box.name === name && box.commands.includes('turn_off')) ?? null;
}

export function istMusikbox(entity: Entity): boolean {
  // Die Regel selbst steht in lib/geraeteart.ts – dieselbe, an der auch
  // die Geräteauswahl der Abläufe «Fernseher» oder «Lautsprecher»
  // anschreibt. Zwei Definitionen liefen früher oder später auseinander,
  // und dann hiesse dasselbe Gerät an zwei Orten Verschiedenes.
  return entity.kind === 'media_player' && !isTelevision(entity);
}

/** Die Musikboxen eines Raums (rein, testbar).
 *
 * Für die Spalte rechts: Steht man im Wohnzimmer, gehört dorthin die Box
 * des Wohnzimmers – auch wenn oben in der Spalte gerade die Küchenbox
 * läuft. Ohne Raum («Alle») gibt es keine solche Box, dann bleibt die
 * Liste leer. */
export function musikboxenImRaum(
  entities: Entity[],
  room: string | null | undefined
): Entity[] {
  if (!room) return [];
  return entities.filter((entity) => istMusikbox(entity) && entity.room === room);
}

/** Bringt dieser Player eine eigene Auswahl mit? (rein, testbar)
 *
 * Spotify seine Playlists, das Radio seine Sender. Beide spielen über
 * eine Box, und beide melden dann dasselbe «playing» wie sie – aber nur
 * auf ihrer Karte steht, *was* da läuft und wie man etwas anderes
 * wählt. */
export function hatEigeneAuswahl(entity: Entity): boolean {
  return (
    entity.commands.includes('play_playlist') || entity.commands.includes('play_radio')
  );
}

/** Das Symbol einer Quelle (rein, testbar).
 *
 * Spotify und Radio stehen im Player nebeneinander zur Wahl. Zwei Chips
 * mit blossem Namen sähen aus wie zwei Boxen – das Sinnbild sagt in
 * einem Blick, dass hier etwas anderes gewählt wird als ein Zimmer. */
export function quellenSymbol(entity: Entity): string {
  if (entity.commands.includes('play_radio')) return 'radio';
  if (entity.commands.includes('play_playlist')) return 'musical-notes';
  return 'volume-medium-outline';
}

/** Welcher Player gehört auf die Startseite? (rein, testbar)
 *
 * Spielt irgendwo Musik, ist es dieser; sonst Spotify mit Playlists und
 * Boxenwahl vor einer stillen Cast-Box. Spielen mehrere dasselbe (Spotify
 * oder Radio über eine Cast-Box: beide melden «playing»), gewinnt der mit
 * der eigenen Auswahl - nur dort gibt es Playlists, Sender, Zufall und
 * den Sprung zurück. Mit der blossen Box fehlten diese Knöpfe
 * ausgerechnet dann, wenn Musik lief. */
export function pickPlayer(entities: Entity[]): Entity | undefined {
  const players = entities.filter(istMusikbox);
  return (
    players.find((entity) => entity.state.state === 'playing' && hatEigeneAuswahl(entity)) ??
    players.find((entity) => entity.state.state === 'playing') ??
    players.find((entity) => entity.commands.includes('play_playlist')) ??
    players.find(hatEigeneAuswahl) ??
    players[0]
  );
}

/** Lesbarer Name einer Integration - für den Untertitel im Wähler. */
const INTEGRATION_NAMEN: Record<string, string> = {
  google_cast: 'Chromecast',
  androidtv: 'Android TV',
  playstation: 'PlayStation',
  spotify: 'Spotify',
  tunein: 'Radio',
};

/**
 * Der Untertitel eines Geräts im Wähler (rein, testbar).
 *
 * Meist nur die Art («Fernseher»). Gibt es aber einen Namensvetter
 * derselben Art - der Fernseher im Wohnzimmer steht als Android TV
 * *und* als Chromecast da, beide «Fernseher» -, kommt die Herkunft
 * dazu: «Fernseher · Chromecast». Sonst wählt man zweimal dasselbe
 * Wort und weiss nicht, welches die Musik kann und welches die Apps.
 */
export function geraeteUntertitel(entity: Entity, alle: Entity[]): string {
  const art = deviceKindLabel(entity);
  const eigener = entity.name.trim().toLowerCase().replace(/\s+/g, ' ');
  const vetter = alle.some(
    (anderes) =>
      anderes.id !== entity.id &&
      anderes.kind === entity.kind &&
      deviceKindLabel(anderes) === art &&
      // «Fernseher Wohnzimmer» und «Fernseher im Wohnzimmer» meinen
      // dasselbe Gerät - die Füllwörter zählen nicht.
      anderes.name.trim().toLowerCase().replace(/\s+/g, ' ').replace(/\bim\b ?/g, '') ===
        eigener.replace(/\bim\b ?/g, '')
  );
  if (!vetter) return art;
  const herkunft = INTEGRATION_NAMEN[entity.integration] ?? entity.integration;
  return `${art} · ${herkunft}`;
}

/**
 * Was unter dem Namen einer Gerätekachel steht (rein, testbar).
 *
 * Gefragt aus dem Haus: «Weshalb steht bei manchen Storen das Zimmer und
 * bei manchen die Integration (overkiz)?» Zu Recht - «overkiz» ist der
 * Name eines Programmteils, keine Auskunft über das Gerät. Er stand
 * dort, wo der Raum nichts hergab, und sah dadurch aus wie eine
 * willkürliche Ausnahme in einer Reihe sonst gleicher Kacheln.
 *
 * Drei Fälle, drei Antworten:
 *
 * - Das Gerät hat einen Raum, der anders heisst als es selbst: der Raum.
 * - Es heisst wie sein Raum («Essbereich» im Essbereich): die Art *und*
 *   der Raum, «Store / Rollladen · Essbereich».
 * - Es hat gar keinen Raum: das steht dann auch da. Das ist die einzige
 *   Auskunft, mit der man etwas anfangen kann - sie sagt, warum die
 *   Kachel anders aussieht, und was in der config.yaml fehlt.
 *
 * Der mittlere Fall stand zuerst nur mit der Art da - denselben Namen
 * zweimal untereinander liest niemand zweimal. Aus dem Haus kam dazu:
 * «Auch die Storen Essbereich und Terrasse sind einem Raum zugeordnet,
 * jedoch steht der Ort trotzdem nicht da wie bei den anderen.» Genau
 * so ist es: Die Zeile beantwortet auf jeder anderen Kachel die Frage
 * «wo steht das?», und wo sie das plötzlich nicht tut, liest man
 * «dieses hier hat keinen Raum». Der Raum gehört also hin - und die Art
 * davor macht aus der Wiederholung eine Auskunft.
 */
export function kachelHerkunft(entity: Entity): string {
  const raum = String(entity?.room ?? '').trim();
  if (!raum) return 'ohne Raum';
  if (raum.toLowerCase() === String(entity?.name ?? '').trim().toLowerCase()) {
    return `${deviceKindLabel(entity)} · ${raum}`;
  }
  return raum;
}

/**
 * Zählt dieses Gerät mit, wenn ein Raum sagt, wie viel «an» ist?
 * (rein, testbar)
 *
 * Nur was man auch ausschalten könnte. Fühler und Melder melden `on`,
 * wenn sie etwas sehen - der Bewegungsmelder im Flur machte daraus «1
 * an», sobald jemand vorbeiging, und der offene Fensterkontakt
 * ebenfalls. Beides steht im Raumkopf, wo es hingehört: als Zeile
 * («Fenster offen») und als Männchen (lib/bewegung.ts).
 */
export function zaehltAlsAn(entity: Entity): boolean {
  if (entity.kind === 'sensor' || entity.kind === 'binary_sensor') return false;
  return entity.commands.length > 0;
}

