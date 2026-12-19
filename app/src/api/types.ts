/**
 * Der Zustand einer Entität, wie der Hub ihn schickt (Punkt 60 der
 * Werkbank). Die häufigen Felder sind benannt und getippt – wer
 * `state.brightness` liest, bekommt eine Zahl, nicht `any`. Der offene
 * Index darunter bleibt mit Absicht: Jede Integration darf zusätzliche
 * Felder mitschicken, und die App soll sie anzeigen können, ohne dass
 * hier jedes Hub-Schema dupliziert wird.
 */
export interface EntityState {
  /** Der Hauptzustand: 'on'/'off', ein Messwert, 'cleaning', 'locked' … */
  state?: string | number | boolean | null;
  unit?: string;
  brightness?: number;
  position?: number;
  color?: string;
  color_temp?: number;
  battery?: number;
  power?: number;
  energy_today?: number;
  temperature?: number;
  volume?: number;
  muted?: boolean;
  device_class?: string;
  error?: string | null;
  /** Wann ein Ablauf dieses Gerät von selbst ausschaltet (Unix-Sekunden).
   *  Nur gesetzt, wenn der Ablauf «Restzeit anzeigen» trägt - der Hub
   *  schickt den Zeitpunkt, heruntergezählt wird hier
   *  (hub/core/abschaltung.py, lib/abschaltung.ts). */
  off_at?: number | null;
  // Alles Weitere je nach Integration (rooms, playlists, events, robot …).
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  [key: string]: any;
}

/** Die Zusatzdaten eines Befehls (brightness, position, rooms …) - dieselbe
 *  offene Form wie der Zustand, aus demselben Grund. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type CommandData = Record<string, any>;

/** Ein Kalender-Termin, wie ihn die Google-Kalender-Integration in den
 *  Zustand legt (summary, start, end, all_day, birthday …). Offen aus
 *  demselben Grund wie EntityState. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type KalenderEintrag = Record<string, any>;

export interface Entity {
  id: string;
  kind: string;
  name: string;
  integration: string;
  state: EntityState;
  commands: string[];
  available: boolean;
  /** Nur in der App gesetzt, nie vom Hub (Punkt 580 der Werkbank): Ein
   *  Befehl an dieses Gerät ist gescheitert oder unbeantwortet
   *  geblieben. Die Kachel zeigt den Stand von vorher und sagt dazu
   *  «unbestätigt», bis der nächste echte Zustand des Hubs kommt -
   *  der ersetzt das ganze Objekt, und damit ist die Marke weg. */
  unbestaetigt?: boolean;
  /** Raum aus der Hub-Konfiguration; die App gruppiert danach. */
  room?: string | null;
  /** Alle Zimmer, für die das Gerät zählt - `room` ist das erste
   *  davon (Punkt 539). Ein älterer Hub schickt das Feld nicht;
   *  dann gilt `room` allein - siehe lib/raum.ts, `imRaum`. */
  rooms?: string[] | null;
  /** In der App als Favorit markiert – erscheint auf der Startseite. */
  favorite?: boolean;
  /**
   * Nur bei Szenen einer Integration (Hue): Bleibt die Szene aktiv?
   *
   * Dann merkt sich der Hub vor dem Aufrufen, wie die Lampen standen,
   * und der zweite Druck stellt es wieder her - dasselbe «Bleibt aktiv»,
   * das eigene Szenen als `toggles` tragen. Die Bridge selbst kann eine
   * Szene nicht zurücknehmen.
   */
  scene_toggles?: boolean;
  /** Zählt dieser Fühler nur für seinen eigenen Raum?
   *
   *  Der Fühler in der Waschküche steht neben dem Rack und misst
   *  30 Grad. Im Raum ist die Zahl richtig; als «die» Temperatur der
   *  Wohnung - Kopfzeile, Raumübersicht, Hitze-Hinweis - ist sie
   *  falsch. Wer das gesetzt hat, bleibt dort draussen. */
  room_only?: boolean;
  /** Hängt dieser Kontakt an einem Fenster oder an einer Türe?
   *
   *  Homematic meldet beides als `contact` und weiss es selbst nicht -
   *  ein Kontakt namens «Waschküche» galt darum als Fenster. Der
   *  Raumkopf sagt aber «Fenster zu» oder «Türe zu». Leer heisst
   *  «raten» (lib/offen.ts, kontaktArt). */
  contact_kind?: 'window' | 'door' | null;
  /** Welche Batterie drinsteckt - «CR2032», «AAA» … (Punkt 633). Weder
   *  Hub noch Gerät wissen es; wer es einträgt, liest es in der Warnung
   *  und auf der Einkaufsliste wieder (lib/batterien.ts). */
  battery_type?: string | null;
  /** Was das Gerät im Haushalt ist, wenn die Integration es nicht weiss
   *  (Punkt 757): «drucker», «ventilator» … Der Hub führt es dann als
   *  Schalter statt als Licht - `kind` ist schon die wirksame Art,
   *  `native_kind` das, was die Integration gemeldet hat
   *  (lib/geraeteart.ts, GERAETEARTEN). */
  device_art?: string | null;
  /** Die Art stammt aus dem Namen, nicht aus einer Wahl. */
  device_art_guessed?: boolean;
  native_kind?: string;
  /** Kennung der Leuchte, in der dieses Licht aufgeht.
   *
   *  Eine Deckenlampe mit fünf Spots ist ein Licht, nicht fünf: Wer das
   *  gesetzt hat, verschwindet aus Räumen, Suche und Zählung und ist nur
   *  noch unter Geräte zu finden. */
  combined_into?: string | null;
  /** Frei wählbare Gruppe (z.B. «Storen Süd») zum gemeinsamen Schalten. */
  group?: string | null;
  /**
   * Bis zu zwei Szenen, die unten an der Fernbedienung stehen (Punkt 646).
   *
   * Nur für Fernseher und Spielkonsole (has_screen) - unter Einstellungen
   * → Verbindungen gewählt. Ohne Auswahl fällt lib/fernbedienungsszenen.ts
   * auf die alte Regel zurück: die Szene «Kino», wenn es genau eine mit
   * diesem Namen gibt (lib/kinoszene.ts).
   */
  remote_scenes?: string[] | null;
  /** Epoch-Sekunden, wann das Gerät zuletzt erreichbar war. */
  last_seen?: number | null;
  /** Wann sich der Zustand zuletzt wirklich geändert hat (Epoch-Sekunden)
   *  und wodurch – für «warum ist das an?» ohne eigenen Abruf. */
  last_change?: number | null;
  last_source?: { kind?: string | null; label?: string | null } | null;
}

export interface Scene {
  id: string;
  name: string;
  icon: string;
  entity_ids: string[];
  actions?: { entity_id: string; command: string; data?: CommandData }[];
  /** In der App angelegt – lässt sich dort auch ändern und löschen. */
  editable?: boolean;
  /** Optionaler Raum – dann erscheint die Szene in dessen Kategorie „Szenen“. */
  room?: string | null;
  /** Auf der Startseite als Schnellaktion anzeigen. */
  on_start?: boolean;
  /** Frei benannte Kategorie zum Gruppieren in der Liste. */
  category?: string | null;
  /** Übergangszeit in Sekunden – Helligkeiten werden angefahren. */
  transition?: number;
  /** Steht der Raum gerade so, wie die Szene ihn hinterlässt? Der Hub
   *  misst das am tatsächlichen Zustand, nicht daran, dass jemand
   *  einmal gedrückt hat. */
  active?: boolean;
  /** Ist ein Rückweg gespeichert? Nur dann nimmt der zweite Druck
   *  zurück, statt erneut auszulösen. */
  revertable?: boolean;
  /** Bleibt die Szene aktiv? Aus für Handlungen wie «Alles aus», die
   *  keinen Zustand herstellen. Fehlt das Feld, gilt «ja». */
  toggles?: boolean;
  /** Nach so vielen Sekunden nimmt sich die Szene von selbst zurück (0 = nie). */
  auto_off?: number;
  /** Was der zweite Druck tut (Punkt 791): «restore» stellt den Zustand von
   *  vorher her, «off» schaltet alles aus, was die Szene eingeschaltet hat.
   *  Fehlt das Feld (ältere Hubs), gilt «restore». */
  exit_mode?: 'restore' | 'off';
  /** «Danach»: Schritte, die nach dem Rückweg beziehungsweise dem Aus
   *  laufen - zum Beispiel das Deckenlicht einschalten. */
  exit_actions?: { entity_id?: string; command: string; data?: CommandData }[];
  /** Die Geräte des «Danach» - getrennt von entity_ids, damit die Szene
   *  nicht in weitere Zimmer wandert. */
  exit_entity_ids?: string[];
  /** In so vielen Sekunden lohnt ein Nachsehen: Dann kann der Hub die
   *  Szene von selbst als verlassen betrachten, ohne dass sich ein Gerät
   *  meldet. Nur bei aktiven Szenen mit «Alles ausschalten». */
  recheck_in?: number | null;
}

export interface User {
  name: string;
  role: 'besitzer' | 'bewohner' | 'gast';
  allow: string[];
  capabilities?: string[];
  /** Deaktivierte Benutzer kommen nicht rein, behalten aber ihr Token. */
  enabled?: boolean;
  /** Freigegebene Bereiche für Gäste (licht, storen, familie, …). */
  features?: string[];
  /** Anmelde-Adresse. Nur wessen Adresse hier
   *  steht, kann eingeladen werden und sich dann mit Passwort anmelden. */
  email?: string | null;
  /** Kinder-Ansicht: nur diese Räume, als grosse Knöpfe. */
  simple_rooms?: string[];
  /** Rechte je Raum: leer = ganzes Haus, sonst sieht und schaltet diese
   *  Person nur dort. Anders als simple_rooms eine Schranke und keine
   *  Ansicht – der Hub weist alles Übrige ab (core/users.py). */
  rooms?: string[];
  /** Gemeinschaftsgerät statt Person: das Wandtablet im Flur. Nachrichten
   *  bekommt es wie jeder andere - dort im Flur sind sie am richtigen
   *  Ort -, aber es wird nicht mit Namen begrüsst, meldet sich nie ab,
   *  braucht die Alarm-PIN und dunkelt nachts ab. */
  shared?: boolean;
  /** Vor den persönlichen Bereichen liegt ein Passwort, das die
   *  Verwaltung gesetzt hat. Nur die Tatsache, nie der Wert. */
  area_locked?: boolean;
}

export interface Source {
  kind: 'user' | 'automation' | 'scene' | 'device';
  label: string;
  id?: string;
}

export type ServerMessage =
  | { type: 'snapshot'; entities: Entity[]; user?: User; rooms?: string[] }
  | {
      type: 'state_changed';
      entity: Entity;
      entity_id: string;
      old_state: EntityState;
      new_state: EntityState;
      source?: Source;
    }
  | { type: 'entity_added'; entity: Entity }
  | { type: 'entity_removed'; entity_id: string }
  /** Nur der Fingerzeig «Liste X hat sich geändert» – die Daten holt die
   *  App über REST, derselbe Weg wie bisher. */
  | { type: 'family_changed'; collection: string }
  /** Der Zustand des Beamers hat sich geändert (Punkt 749) - der Reiter
   *  holt ihn neu; die Version sagt, ob er ihn schon hat. */
  | { type: 'beamer_changed'; version: number }
  | { type: 'pong' }
  | { type: 'result'; ok: boolean; error?: string; entity_id?: string };

export interface HubSettings {
  url: string;
  token: string;
  /** Optionaler Name für die Begrüssung. */
  name?: string;
  /** Erscheinungsbild - dieselben Namen wie `ThemeMode` in theme.tsx. */
  theme?:
    | 'system'
    | 'auto'
    | 'light'
    | 'dark'
    | 'pink'
    | 'mitternacht'
    | 'sand'
    | 'graphit'
    | 'neon';
  /** Welches App-Symbol auf dem Startbildschirm steht. `null` oder
   *  fehlend: das blaue. Am Gerät gespeichert und nicht an der Person -
   *  ein App-Symbol ist eine Eigenschaft der Installation. Wer sich am
   *  Wandpanel anmeldet, färbt damit nicht das Telefon um. */
  appSymbol?: 'Pink' | null;
  // Die vier folgenden Felder sind Altlast, kein Speicherort mehr.
  //
  // Sie lagen hier – also im Speicher genau dieses Telefons – und waren
  // nach einer Neuinstallation weg. Die Favoriten sind heute persönlich
  // (`/api/prefs`, siehe hooks/usePrefs.ts); der Stern am Gerät
  // (`Entity.favorite`) ist nur noch der Startbestand für Benutzer ohne
  // eigene Liste. Der Rest steht in den haushaltsweiten Einstellungen
  // (`/api/houseprefs`). Was hier noch steht, wird einmalig übernommen
  // (lib/favoriten.ts, lib/hausprefs.ts) und danach nicht mehr gelesen.

  /** Veraltet – siehe oben. Nur noch für die Übernahme. */
  favorites?: string[];
  /** Veraltet – siehe oben. Nur noch für die Übernahme. */
  hidden?: string[];
  /** Veraltet – siehe oben. Nur noch für die Übernahme. */
  locked?: string[];
  /** Veraltet – siehe oben. Nur noch für die Übernahme. */
  order?: string[];
  /** Wandpanel: Bildschirm bleibt an, kehrt von selbst heim - zur
   *  Startseite, im Kindermodus zur Familie und mit `hausStart` (unten)
   *  zum 3D-Haus. */
  panel?: boolean;
  /** Grundriss-Ansicht: Die Räume-Seite zeigt den Wohnungsplan mit den
   *  Geräten als Punkten. Am Gerät gespeichert wie das App-Symbol - das
   *  Wandpanel im Flur will den Plan, das Telefon in der Tasche die
   *  Kacheln, und beide gehören derselben Person. */
  grundriss?: boolean;
  /** Wie eng die Kacheln stehen: «luftig», «normal», «eng»
   *  (lib/dichte.ts). Am Gerät und nicht an der Person - genau wie der
   *  Grundriss darüber: Das Wandpanel im Flur liest man aus zwei
   *  Metern und will grosse Kacheln, das iPad auf dem Sofa will die
   *  Wohnung auf einen Blick, und beide gehören derselben Person. */
  dichte?: string;
  /** Kindermodus: Dieses Gerät zeigt nur die Kinderseite des genannten
   *  Kindes - für das Tablet im Kinderzimmer. Ohne Alarm, Storen und
   *  den Rest der Wohnung; nur die Einstellungen bleiben erreichbar,
   *  sonst käme man am Gerät nie wieder heraus. Leer heisst: normale
   *  App. Wie panel und grundriss eine Eigenschaft dieses Geräts. */
  kindPanel?: string | null;
  /** «Mit dem 3D-Haus öffnen» (Punkt 782): Dieses Gerät macht im 3D-Haus
   *  auf statt auf der Startseite, und als Wandpanel kehrt es auch
   *  dorthin zurück (`hausHeimat` in lib/haus3d.ts). Am Gerät und nicht
   *  an der Person, aus demselben Grund wie der Grundriss: Das Wandtablet
   *  im Flur soll das Haus zeigen, das Telefon derselben Person die
   *  Startseite. Wirkt nur, wo das Haus in der App selbst steht - im
   *  Browser; auf iPhone und iPad wird es weder angeboten noch gelesen. */
  hausStart?: boolean;
}

/** Eine Zustandsänderung für die Liste „Zuletzt passiert“. */
export interface Activity {
  id: string;
  name: string;
  summary: string;
  /** Wer es ausgelöst hat – beantwortet „warum ist das passiert?“. */
  source?: string | null;
  sourceKind?: string | null;
  at: number;
}

export interface SystemStatus {
  uptime_seconds: number;
  database: string | null;
  entities: number;
  unavailable: number;
  integrations: {
    name: string;
    ok: boolean;
    error: string | null;
    entities: number;
    unavailable: number;
    /** Was die Integration selbst über ihren Zustand weiss (optional). */
    health?: Record<string, unknown>;
  }[];
  automations: { count: number; paused_until: string | null };
  push_devices: number;
  /** Welcher Stand läuft – nach einem Update die einzige Art, das zu sehen. */
  build?: {
    version: string;
    commit: string;
    built_at: string;
    /** Welcher Zweig gebaut wurde (Punkt 430 der Werkbank). Der
     *  Update-Knopf baut, was in deploy/rebuild-hub.sh unter BRANCH
     *  steht - wer anderswo arbeitet, bekommt einen erfolgreichen Bau
     *  ohne seine Änderung. */
    branch?: string;
  };
  energy: { price_per_kwh?: number; currency?: string };
  /** Ausfall-Protokoll des Wächters (jüngste zuerst). */
  outages?: { integration: string; since: number; ended: number | null }[];
  /** Gerade ausgefallene Integrationen. */
  down?: string[];
  /** Belegung des Datenträgers – läuft er voll, scheitert jedes Speichern. */
  disk?: { percent: number; free_gb: number; total_gb: number } | null;
}

export interface LogEntry {
  at: number;
  level: string;
  logger: string;
  message: string;
}

export interface AuditEntry {
  at: number;
  user: string;
  entity_id: string;
  entity: string;
  command: string;
  address?: string;
}

export interface OneTimePass {
  token: string;
  /** Alle Türen dieses Links, in Auslösereihenfolge. */
  targets?: { entity_id: string; command: string }[];
  /** Die erste Türe – für Anzeigen, wo eine genügt. */
  entity_id: string;
  command: string;
  expires: number;
  /** Ab wann er gilt (Unix-Sekunden) – null heisst sofort. */
  starts?: number | null;
  /** Ausgestellt, aber noch nicht gültig. */
  pending?: boolean;
  seconds_left: number;
  used_at: number | null;
  created_by: string;
  label: string;
  url?: string;
}

export interface ConfigVersion {
  name: string;
  size: number;
  created: number;
}
