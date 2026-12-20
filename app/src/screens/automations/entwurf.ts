/**
 * Reine Logik des Ablauf-Editors: Typen, Entwurf ↔ gespeicherte Form, Beschreibungen.
 *
 * Herausgelöst aus AutomationsScreen.tsx (Punkt 21 der Werkbank).
 */

import type { Ionicons } from '@expo/vector-icons';

import { Entity } from '../../api/types';
import { datumUhr, dauerText } from '../../lib/format';
import {
  begrenzteAnzahl,
  personWort,
  presenceSatz,
  wennKurz,
  wetterwarnungSatz,
  wiederholenKurz,
} from '../../lib/kontrollfluss';
import type { LaufEintrag } from '../../lib/laufzeile';
import { befehlWort, nameVon } from '../../lib/ablaufsatz';
import {
  SAMMEL_ANWESENHEIT,
  ZUHAUSE,
  anwesenheitSatz,
  ausTrigger,
  istOrtsmelder,
  ortsSatz,
  zuTrigger,
} from '../../lib/ortsausloeser';
import { syncDaten } from '../../lib/syncbox';
import { musikBefehl, musikSchluessel, richtungBefehl, richtungSchluessel } from '../../lib/szenen';

/**
 * Die gespeicherte Form eines Ablauf-Bausteins (Auslöser, Bedingung,
 * Aktion) - dieselbe, die der Hub in der config.yaml führt. Ein offenes
 * Objekt mit Absicht (Punkt 60 der Werkbank): Die Felder je Art sauber zu
 * tippen hiesse, die Hub-Schemas hier zu duplizieren; der eine Alias
 * ersetzt die achtzehn verstreuten `any` von vorher.
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type BausteinConfig = Record<string, any>;

export interface Automation {
  id: string;
  alias: string;
  triggers: BausteinConfig[];
  conditions: BausteinConfig[];
  actions: BausteinConfig[];
  /** Was stattdessen läuft, wenn die Bedingungen nicht passen. */
  otherwise?: BausteinConfig[];
  editable: boolean;
  /** Frei benannte Kategorie zum Gruppieren (vom Hub, kann fehlen). */
  category?: string | null;
  /** Verknüpfung der Bedingungen: 'all' oder 'any'. */
  match?: string;
  mode?: string;
  /** Frühestens wieder nach so vielen Sekunden (0 = kein Abstand). */
  cooldown?: number;
  /** Ausgeschaltete Abläufe bleiben stehen, laufen aber nicht. */
  enabled?: boolean;
  /** Nachts (22–8 Uhr) keine Nachricht und keine Durchsage – der Rest
   *  des Ablaufs läuft weiter. */
  quiet_night?: boolean;
  /** Eigene Stunden statt 22-8 (Punkt 379) - fehlend heisst die Vorgabe. */
  quiet_from?: number | null;
  quiet_to?: number | null;
  countdown?: boolean;
  /** Bis wann der Ablauf überhaupt gilt, «YYYY-MM-DD» (Punkt 464).
   *  Danach schaltet der Hub ihn aus - nicht dasselbe wie `quiet_until`,
   *  das eine Pause ist, nach der es weitergeht. */
  valid_until?: string | null;
  /** In welcher Reihenfolge er drankommt, wenn mehrere gleichzeitig dran
   *  sind (Punkt 466). Kleiner zuerst, 0 heisst «egal». */
  order?: number;
  /** Steht er gerade mitten in einem Durchgang? (Punkt 461) Nur dann
   *  hat der Abbrechen-Knopf etwas zu tun. */
  running?: boolean;
  /** Ruht bis (Unix-Sekunden) - «aus bis morgen», Punkt 159. */
  quiet_until?: number | null;
  /** Nächster geplanter Lauf (Unix-Sekunden), nur Zeit/Sonne - Punkt 161. */
  next_run?: number | null;
  /** Der letzte Lauf. Fehlt er, wurde der Ablauf nie ausgelöst - und
   *  das ist eine eigene Auskunft, nicht dasselbe wie «lief und tat
   *  nichts». Siehe lib/laufzeile.ts. */
  last_run?: LaufEintrag | null;
  /** Wann der Ablauf zuletzt wirklich lief (Unix-Sekunden) - anders als
   *  last_run dauerhaft, nicht auf die letzten 100 Läufe gedeckelt.
   *  null = nie, seit der Hub Buch führt (Punkt 262). */
  last_fired?: number | null;
  /** Seit über 90 Tagen still, obwohl aktiv und mit Auslösern - das
   *  Urteil fällt der Hub (core/verwaist.py), damit App und Hub nie
   *  zwei Meinungen über die Grenze haben. */
  orphaned?: boolean;
}

/** Je Auslöser: kam er überhaupt an? Antwort von /diagnose. */
export interface TriggerHealth {
  type: string;
  entity_id?: string;
  ok: boolean;
  hinweis: string;
  zuletzt_gefeuert_vor?: number | null;
  zuletzt_gemeldet_vor?: number | null;
}

/** Was der Ablauf jetzt täte – ohne dass etwas passiert. */
export interface DryRun {
  conditions_hold: boolean;
  skipped: string[];
  branch: string;
  would_run: string[];
}

/** Ein protokollierter Lauf – auch ein nicht ausgeführter. */
export interface Run {
  automation_id: string;
  alias: string;
  at: number;
  executed: boolean;
  error?: string | null;
  skipped: string[];
  /** Die Schritt-Spur (Punkt 160): was wann dran war, und was hing. */
  steps?: { label: string; after: number; note?: string; error?: string }[];
  /** Punkt 510: Löste eine Kamera aus, liegt ihr Standbild im Bildarchiv
   *  des Hubs - das ist seine Kennung für /api/automations/bild/… */
  image?: string;
  /** Ob der Lauf auch gewirkt hat – ein paar Sekunden nach dem Lauf am
   *  Gerät nachgesehen (hub/core/wirkung.py). Fehlt bei Läufen, an denen
   *  es nichts Prüfbares gab, und bei allen aus der Zeit davor. */
  effect?: {
    urteil: 'gewirkt' | 'teilweise' | 'wirkungslos';
    geprueft: number;
    nicht: string[];
    /** Punkt 596: Der Hub hat für die fehlenden Geräte den Befehl noch
     *  einmal geschickt, bevor er urteilte. */
    nachgefasst?: boolean;
  } | null;
}

/** Welche Zustände bei diesem Gerät als Auslöser oder Bedingung taugen
 *  (rein, testbar).
 *
 * Ein Wandtaster kennt kein «an»/«aus» – er meldet einen Druck. Nach an/aus
 * gefragt käme ein Auslöser heraus, der nie eintritt. Dasselbe gilt für
 * Storen, Schlösser und die Alarmanlage: Jede Art hat ihre eigenen Worte. */
/** Deutsche Namen der Messwerte, die in Bedingungen taugen. */
export const MEASURE_LABELS: Record<string, string> = {
  illumination: 'Helligkeit (Lux)',
  temperature: 'Temperatur',
  humidity: 'Feuchte',
  power: 'Leistung (W)',
  brightness: 'Helligkeit (%)',
  battery: 'Batterie (%)',
  position: 'Position (%)',
  tilt: 'Lamellen (%)',
  count: 'Anzahl',
  home: 'Anwesend',
  // Die Entfernung von zuhause, in Metern. Damit wird «wenn Stefan
  // näher als 2 km ist, Storen hoch» ein gewöhnlicher Schwellenwert -
  // ohne eigene Auslöser-Art. Der Geofence liefert sie, sobald eine
  // Position bekannt ist (siehe integrations/geofence.py).
  distance: 'Entfernung von zuhause (m)',
  probe_1: 'Grill-Sonde 1 (°C)',
  probe_2: 'Grill-Sonde 2 (°C)',
  probe_3: 'Grill-Sonde 3 (°C)',
  probe_4: 'Grill-Sonde 4 (°C)',
};

/** Welche Zahlenwerte dieses Gerät liefert (rein, testbar).
 *
 *  Ein Präsenzmelder meldet «an/aus» – aber daneben oft auch die
 *  Helligkeit in Lux. Genau die will man vergleichen: «nur wenn unter 20»
 *  ist die ehrliche Regel für «es ist dunkel», der Sonnenstand weiss
 *  nichts von einem trüben Novembernachmittag.
 *
 *  Nur bekannte Messwerte, nicht jedes Zahlenfeld: Ein Ablauf auf
 *  «members_on» wäre technisch möglich und praktisch Unsinn. */
export function measurableAttributes(
  entity?: Entity
): { key: string; label: string }[] {
  if (!entity) return [];
  return Object.keys(MEASURE_LABELS)
    .filter((key) => {
      const value = (entity.state as Record<string, unknown>)[key];
      return typeof value === 'number';
    })
    .map((key) => ({ key, label: MEASURE_LABELS[key] }));
}

/**
 * Die Zustände, auf die sich ein Ablauf stützen kann.
 *
 * Meist ist das der Zustand selbst («an», «offen»). Manche Geräte melden
 * daneben Ereignisse in eigenen Feldern: Eine Türklingel klingelt, eine
 * Kamera sieht Bewegung – beides steht nicht in `state`, sondern in
 * `ring` bzw. `motion`. Solche Optionen tragen deshalb ihr Feld mit sich
 * und einen zusammengesetzten Schlüssel, damit «an» (Zustand) und «an»
 * (klingelt) auseinanderzuhalten sind.
 */
export interface StateOption {
  /** Eindeutig über alle Felder: 'on', 'ring:on', 'motion:on'. */
  key: string;
  label: string;
  /** Zustandsfeld, falls nicht `state`. */
  attribute?: string;
  /** Der Wert, auf den gewartet wird. */
  to: string;
}

/** Schlüssel aus dem, was im Ablauf steht – fürs Wiederfinden der Auswahl. */
/** Vorsatz einer Empfängergruppe im Ziel - derselbe wie im Hub
 *  (core/push.py: GRUPPE_PREFIX). */
export const GRUPPE_PREFIX = 'gruppe:';

/** Wie ein Empfänger in der Auswahl heisst (rein, testbar).
 *
 *  Eine Gruppe (Punkt 513) steht als «Eltern (Gruppe)» neben den Namen -
 *  so sieht man, dass sich dahinter mehrere Telefone verbergen, ohne
 *  dass die Kennung «gruppe:Eltern» auf dem Bildschirm steht. */
export function empfaengerLabel(key: string): string {
  if (key.startsWith(GRUPPE_PREFIX)) return `${key.slice(GRUPPE_PREFIX.length)} (Gruppe)`;
  // Die beweglichen Ziele (Punkt 599): Der Hub löst sie beim Senden über
  // die Ortung auf; hier stehen sie als Satz, nicht als Kennung.
  if (key === 'anwesend') return 'Wer zuhause ist';
  if (key === 'unterwegs') return 'Wer unterwegs ist';
  return key;
}

export function optionKey(attribute: string | undefined, to: string): string {
  return attribute ? `${attribute}:${to}` : to;
}

/** Wie eine Kamera-Erkennung heisst, wenn man sie auswählt.
 *
 *  Der Hub führt je Erkennung ein Feld `detected_…`. Die Beschriftung
 *  hier ist bewusst ein Satzteil («erkennt eine Person»), weil sie im
 *  Editor hinter dem Gerätenamen steht. */
export const ERKENNUNGEN: Record<string, string> = {
  person: 'erkennt eine Person',
  vehicle: 'erkennt ein Fahrzeug',
  package: 'erkennt ein Paket',
  animal: 'erkennt ein Tier',
  license_plate: 'erkennt ein Kennzeichen',
  face: 'erkennt ein Gesicht',
  baby_cry: 'hört ein Baby schreien',
  smoke_alarm: 'hört einen Rauchmelder',
  co_alarm: 'hört einen CO-Melder',
  siren: 'hört eine Sirene',
  speaking: 'hört jemanden sprechen',
  burglar: 'hört einen Einbruchalarm',
  glass_break: 'hört Glas brechen',
  bark: 'hört einen Hund bellen',
  car_alarm: 'hört einen Autoalarm',
  car_horn: 'hört eine Hupe',
};

export function stateOptions(entity?: Entity): StateOption[] {
  const ereignisse: StateOption[] = [];
  // Nur, was das Gerät auch meldet: Ein Auslöser für ein Feld, das nie
  // kommt, wäre eine Attrappe.
  if (entity && 'ring' in entity.state) {
    ereignisse.push({ key: 'ring:on', label: 'klingelt', attribute: 'ring', to: 'on' });
  }
  if (entity && 'motion' in entity.state) {
    ereignisse.push({
      key: 'motion:on',
      label: 'sieht Bewegung',
      attribute: 'motion',
      to: 'on',
    });
  }
  // Kameras können mehr als Bewegung: Person, Paket, Baby-Schreien. Der
  // Hub führt je Erkennung ein eigenes Feld, und er legt nur die an, die
  // diese Kamera wirklich kann - hier steht also nichts, was ins Leere
  // liefe.
  for (const feld of Object.keys(entity?.state ?? {})) {
    if (!feld.startsWith('detected_')) continue;
    const art = feld.slice('detected_'.length);
    ereignisse.push({
      key: `${feld}:on`,
      label: ERKENNUNGEN[art] ?? `erkennt ${art}`,
      attribute: feld,
      to: 'on',
    });
  }
  // Der Türsensor eines Schlosses (Nuki Pro, Matter) meldet «door», nicht
  // «state» - dort steht auf-/zugeschlossen. Beides ist nicht dasselbe:
  // Wer die Haustüre öffnet, ohne abzuschliessen, war hier bisher nicht
  // auslösbar, und «aufgeschlossen» wäre die falsche Antwort auf «hat
  // jemand die Türe geöffnet?».
  if (entity && 'door' in entity.state) {
    ereignisse.push({
      key: 'door:open',
      label: 'wird geöffnet',
      attribute: 'door',
      to: 'open',
    });
    ereignisse.push({
      key: 'door:closed',
      label: 'wird geschlossen',
      attribute: 'door',
      to: 'closed',
    });
  }
  return [
    ...ereignisse,
    ...plainStates(entity).map((zustand) => ({ ...zustand, to: zustand.key })),
  ];
}

/** Melder, deren «an» in Wahrheit «offen» heisst. */
const OFFEN_KLASSEN = ['contact', 'door', 'window', 'garage', 'opening'];

/**
 * Was ein Wandtaster meldet (Punkt 314 der Werkbank).
 *
 * Ein Taster hat keinen Zustand, den man ablesen könnte - er meldet
 * einen Druck, und *welchen*, steht als Wort im Zustand
 * (`integrations/zigbee2mqtt.py`). Der Editor kannte bisher nur den
 * zuletzt gemeldeten Wert: Wer «doppelt drücken» bauen wollte, musste
 * am Taster erst doppelt drücken, damit der Zustand kurz danach im
 * Editor auftauchte - und ihn dann treffen, bevor der nächste Druck ihn
 * überschrieb.
 *
 * Die Liste ist Zigbee2MQTTs Wortschatz, in der Reihenfolge, in der man
 * sie braucht. Was ein bestimmter Taster wirklich kann, sagt sein
 * Datenblatt; ein Auslöser auf ein Wort, das er nie sendet, feuert eben
 * nicht - das ist derselbe Fall wie ein Ablauf aus früherer Zeit, und
 * `unbekannterZustand` sagt es dann auch.
 */
export const TASTERDRUECKE: { key: string; label: string }[] = [
  { key: 'single', label: 'einmal drücken' },
  { key: 'double', label: 'doppelt drücken' },
  { key: 'triple', label: 'dreimal drücken' },
  { key: 'hold', label: 'gedrückt halten' },
  { key: 'release', label: 'loslassen' },
  { key: 'on', label: 'obere Wippe' },
  { key: 'off', label: 'untere Wippe' },
  { key: 'brightness_move_up', label: 'heller halten' },
  { key: 'brightness_move_down', label: 'dunkler halten' },
  // Ein Erschütterungsmelder ist technisch dasselbe: Der Aqara DJT11LM
  // meldet kein «vibration: true», sondern ein Ereignis-Wort in
  // `action` - und wird damit zum Taster
  // (`integrations/zigbee2mqtt.py`, «action» in merkmale). Ohne diese
  // drei Zeilen stand im Editor nur der Wortschatz der Wandtaster, und
  // wer einen Ablauf «wenn jemand am Briefkasten rüttelt» wollte, fand
  // nichts Passendes - obwohl der Sensor angelernt und die Kachel da
  // war.
  { key: 'vibration', label: 'erschüttert' },
  { key: 'tilt', label: 'gekippt' },
  { key: 'drop', label: 'fallen gelassen' },
];

/** Werte, die «noch nichts gemeldet» heissen und kein Auslöser sind. */
const KEIN_DRUCK = ['unknown', 'unavailable', 'none', 'null'];

/** Die Zustände des Felds `state` selbst, je Geräteart. */
export function plainStates(entity?: Entity): { key: string; label: string }[] {
  // Der Taster zuerst: Sein «Zustand» ist der letzte Druck, und die
  // möglichen Drücke stehen nicht im Gerät, sondern in seinem
  // Datenblatt (siehe TASTERDRUECKE). Der zuletzt gemeldete Wert wandert
  // nach vorn, wenn er nicht ohnehin dabei ist - dann hat man den, den
  // dieser Taster wirklich sendet, mit einem Tipp.
  if (entity?.kind === 'button') {
    const gemeldet = String(entity.state?.state ?? '').trim();
    const bekannt = TASTERDRUECKE.some((druck) => druck.key === gemeldet);
    // «unknown» ist kein Druck, sondern der Platzhalter des Hubs, bis
    // sich das Gerät zum ersten Mal meldet
    // (`integrations/zigbee2mqtt.py`). Er stand als erster Chip zur
    // Wahl - ein Auslöser, der nie feuert, und dazu das einzige
    // englische Wort in der Reihe.
    const echt = gemeldet && !KEIN_DRUCK.includes(gemeldet.toLowerCase());
    return echt && !bekannt
      ? [{ key: gemeldet, label: gemeldet }, ...TASTERDRUECKE]
      : TASTERDRUECKE;
  }
  // Anwesenheit zählt nicht in «an/aus», sondern in «zuhause/weg». Die
  // Geofence-Entitäten erkennt man am Feld `place`; ohne diesen Zweig
  // stand im Editor «an», und der Ablauf wartete auf einen Zustand, den
  // es dort nie gibt.
  if (entity && 'place' in entity.state) {
    return [
      { key: 'home', label: 'zuhause' },
      { key: 'away', label: 'weg' },
    ];
  }
  // Die Sammelfrage «ist überhaupt noch jemand da?» (geofence.anyone_home).
  // Sie zählt technisch in an/aus, und genau so stand es im Editor: «an».
  // Wer «wenn der Letzte geht» bauen wollte, musste raten, ob das nun
  // «an» oder «aus» ist - und die Hälfte rät falsch. Erkennbar ist sie an
  // der Liste der Abwesenden, die sie mitführt.
  if (entity && 'away' in entity.state) {
    return [
      { key: 'on', label: 'jemand ist zuhause' },
      { key: 'off', label: 'niemand ist zuhause' },
    ];
  }
  // Ein Tür- oder Fensterkontakt meldet technisch «an»/«aus». Wer einen
  // Ablauf für die Haustüre baut, sucht aber «geöffnet» - und wählt im
  // Zweifel das Falsche, weil «an» bei einer Türe nach Licht klingt.
  if (
    entity?.kind === 'binary_sensor' &&
    OFFEN_KLASSEN.includes(String(entity.state.device_class ?? ''))
  ) {
    return [
      { key: 'on', label: 'geöffnet' },
      { key: 'off', label: 'geschlossen' },
    ];
  }
  switch (entity?.kind) {
    case 'button':
      return [
        { key: 'short', label: 'kurz gedrückt' },
        { key: 'long', label: 'lang gedrückt' },
      ];
    case 'cover':
      return [
        { key: 'open', label: 'offen' },
        { key: 'closed', label: 'geschlossen' },
      ];
    case 'lock':
      // Nicht jedes «Schloss» hat einen Riegel. Eine Gegensprechanlage
      // ist ein Türöffner: Sie kennt nur «wurde geöffnet» und meldet nie
      // «aufgeschlossen». Wer das trotzdem als Auslöser wählte, baute
      // einen Ablauf, der auf einen Zustand wartet, den es an diesem
      // Gerät nicht gibt - und der deshalb nie läuft, ohne einen Grund
      // zu nennen.
      if (!entity.commands.includes('lock') && entity.commands.includes('open_door')) {
        return [
          { key: 'opened', label: 'wird geöffnet' },
          { key: 'online', label: 'bereit' },
          { key: 'offline', label: 'nicht erreichbar' },
        ];
      }
      return [
        { key: 'unlocked', label: 'aufgeschlossen' },
        { key: 'locked', label: 'abgeschlossen' },
      ];
    case 'media_player':
      // Ein Fernseher kennt aus und an, eine Musikbox nicht: Der Cast
      // ist immer eingeschaltet, er spielt bloss nichts. Woran man es
      // erkennt, ist der Befehl - wer sich ausschalten lässt, hat auch
      // einen Zustand «aus». Ohne diesen Zweig liess sich «wenn ich den
      // Fernseher ausschalte» im Editor gar nicht auswählen.
      return [
        ...(entity.commands.includes('turn_off')
          ? [
              { key: 'off', label: 'aus' },
              { key: 'on', label: 'an' },
            ]
          : []),
        { key: 'playing', label: 'spielt' },
        { key: 'paused', label: 'pausiert' },
        { key: 'idle', label: 'still' },
      ];
    case 'appliance':
      return [
        { key: 'running', label: 'läuft' },
        { key: 'idle', label: 'fertig' },
      ];
    case 'alarm':
      return [
        { key: 'scharf', label: 'scharf' },
        { key: 'ausgeloest', label: 'ausgelöst' },
        { key: 'unscharf', label: 'unscharf' },
      ];
    default:
      return [
        { key: 'on', label: 'an' },
        { key: 'off', label: 'aus' },
      ];
  }
}

/** Ein Zustand, der zu diesem Gerät passt – nach einem Gerätewechsel steht
 *  sonst «an» bei einem Taster (rein, testbar).
 *
 *  Nur Zustände, keine Ereignisse: «klingelt» ist ein Augenblick und
 *  taugt als Bedingung nicht – wenn der Ablauf sie prüft, ist er längst
 *  vorbei. */
export function fittingState(entity: Entity | undefined, current: string): string {
  const options = conditionOptions(entity);
  return options.some((option) => option.key === current) ? current : options[0].key;
}

/** Zieht eine getippte Uhrzeit gerade (rein, testbar).
 *
 *  Die Zeitfelder sind freie Eingaben, und getippt wird alles Mögliche:
 *  «22», «22.00», «2200», «8:5». Der Hub versteht das inzwischen auch,
 *  aber gespeichert werden soll trotzdem die saubere Form - sonst steht
 *  beim nächsten Öffnen wieder «2200» da und man traut ihm nicht.
 *
 *  Was keine Uhrzeit ist, bleibt unverändert stehen: Es kommentarlos zu
 *  löschen wäre die unfreundlichere Antwort auf einen Tippfehler. */
/**
 * Eine Stunde 0-23 aus freier Eingabe (rein, testbar) - für die eigenen
 * Nachtruhe-Stunden eines Ablaufs (Punkt 379 der Werkbank).
 *
 * Leer oder unlesbar wird null, nicht geklemmt: Ein Tippfehler soll auf
 * die Vorgabe (22-8) zurückfallen, nicht still auf 0 oder 23 rutschen -
 * dasselbe Gegenstück wie `parse_stunde` im Hub (core/automation.py).
 */
export function stundeAusText(roh: string): number | null {
  const text = String(roh ?? '').trim();
  if (!text || !/^\d{1,2}$/.test(text)) return null;
  const stunde = parseInt(text, 10);
  return stunde >= 0 && stunde <= 23 ? stunde : null;
}

export function normalisiereZeit(roh: string): string {
  const text = String(roh ?? '').trim().replace(/\./g, ':').replace(/\s/g, '');
  if (!text) return '';
  let kern = text;
  if (!kern.includes(':') && /^\d+$/.test(kern)) {
    kern = kern.length > 2 ? `${kern.slice(0, -2)}:${kern.slice(-2)}` : `${kern}:00`;
  }
  const treffer = /^(\d{1,2}):(\d{1,2})$/.exec(kern);
  if (!treffer) return roh;
  const stunde = Number(treffer[1]);
  const minute = Number(treffer[2]);
  if (stunde > 23 || minute > 59) return roh;
  return `${String(stunde).padStart(2, '0')}:${String(minute).padStart(2, '0')}`;
}

/** Erklärt ein Zeitfenster, das über Mitternacht geht (rein, testbar).
 *
 *  «ab 22:00 bis 06:00» ist wörtlich genommen leer - keine Uhrzeit ist
 *  gleichzeitig später als 22 und früher als 6. Der Hub liest es als
 *  Nachtfenster, und genau das gehört dazugeschrieben: Sonst traut man
 *  der Eingabe nicht und baut zwei Abläufe. */
export function zeitfensterHinweis(after: string, before: string): string | null {
  const minuten = (text: string): number | null => {
    const treffer = /^(\d{1,2}):(\d{2})$/.exec(normalisiereZeit(text));
    if (!treffer) return null;
    return Number(treffer[1]) * 60 + Number(treffer[2]);
  };
  const von = minuten(after);
  const bis = minuten(before);
  if (von === null || bis === null || von <= bis) return null;
  return `Geht über Mitternacht: gilt von ${normalisiereZeit(after)} bis ${normalisiereZeit(
    before
  )} am nächsten Morgen.`;
}

/**
 * Wartet dieser Auslöser auf etwas, das es am Gerät nicht gibt? (rein,
 * testbar)
 *
 * Der Fall entsteht beim Gerätewechsel und bei Abläufen aus früheren
 * Fassungen: Ein Ablauf horcht auf «aufgeschlossen», das Gerät ist aber
 * eine Gegensprechanlage ohne Riegel und meldet nie etwas anderes als
 * «bereit». Er läuft dann nie und nennt keinen Grund - stumm zu
 * scheitern ist die unangenehmste Art zu scheitern.
 *
 * Zurück kommt der Satz, der im Editor darunter steht, oder null.
 */
export function unbekannterZustand(
  entity: Entity | undefined,
  attribute: string,
  to: string
): string | null {
  if (!entity || !to) return null;
  const optionen = stateOptions(entity);
  if (optionen.length === 0) return null;
  if (optionen.some((option) => option.key === optionKey(attribute || undefined, to))) {
    return null;
  }
  return (
    `«${entity.name}» meldet nie «${to}» – der Ablauf würde nie laufen. ` +
    `Möglich sind: ${optionen.map((option) => option.label).join(', ')}.`
  );
}

/** Was sich als Bedingung prüfen lässt: der Zustand selbst. */
export function conditionOptions(entity?: Entity): StateOption[] {
  return stateOptions(entity).filter((option) => !option.attribute);
}

/** Feld und Wert eines Auslösers, passend zum neuen Gerät (rein, testbar).
 *
 *  Beim Gerätewechsel muss beides mitwandern: «klingelt» ergibt bei einer
 *  Lampe keinen Sinn, und ein Feld, das dort nie gefüllt wird, wäre ein
 *  Auslöser, auf den man vergeblich wartet. */
export function fittingTrigger(
  entity: Entity | undefined,
  attribute: string,
  to: string
): { attribute: string; toState: string } {
  const options = stateOptions(entity);
  const key = optionKey(attribute || undefined, to);
  const treffer = options.find((option) => option.key === key) ?? options[0];
  return { attribute: treffer.attribute ?? '', toState: treffer.to };
}

/** Was dieser Ablauf zuletzt getan hat – und warum nicht (rein, testbar).
 *
 * Beantwortet den häufigsten Support-Fall direkt in der Liste: «geht
 * nicht» heisst fast immer, dass eine Bedingung im Weg war. */
export function runLine(run: Run): string {
  const time = datumUhr(run.at * 1000);
  if (run.error) return `${time} · Fehler: ${run.error}`;
  if (run.executed) return `${time} · ausgeführt`;
  if (run.skipped.length > 0) return `${time} · übersprungen: ${run.skipped.join('; ')}`;
  return `${time} · übersprungen`;
}

/**
 * Was die Nachschau ergab – oder nichts (rein, testbar).
 *
 * «Ausgeführt» heisst nur: abgeschickt. Ob das Licht danach brannte,
 * sieht der Hub ein paar Sekunden später nach. Gemeldet wird nur, was
 * *nicht* gewirkt hat: Bei jedem Lauf «hat gewirkt» danebenzuschreiben
 * hiesse, die eine Zeile zu übersehen, auf die es ankommt.
 */
export function wirkungText(run: Run): string | null {
  const effect = run.effect;
  if (!effect || effect.urteil === 'gewirkt') return null;
  const namen = effect.nicht.join(', ');
  // Nachgefasst (Punkt 596) gehört dazu: «wirkte nicht» nach zwei
  // Anläufen ist eine andere Auskunft als nach einem - beim zweiten
  // sucht man am Gerät, nicht am Funk.
  const zweimal = effect.nachgefasst ? ' – auch nachgefasst' : '';
  if (effect.urteil === 'wirkungslos') {
    return namen ? `wirkte nicht${zweimal}: ${namen}` : `wirkte nicht${zweimal}`;
  }
  return namen ? `wirkte nur halb${zweimal} – ohne ${namen}` : `wirkte nur halb${zweimal}`;
}

export function lastRunText(runs: Run[], automationId: string): string {
  const run = runs.find((entry) => entry.automation_id === automationId);
  if (!run) return 'Noch nicht gelaufen';
  // Die Nachschau gehört in die zugeklappte Zeile: Ein Ablauf, der
  // abgeschickt hat und nichts bewirkte, ist genau der, den man sucht -
  // und man sucht ihn, ohne vorher aufzuklappen.
  const wirkung = wirkungText(run);
  return wirkung ? `${runLine(run)} · ${wirkung}` : runLine(run);
}

/** Sammelname für alles ohne eigene Kategorie. */
export const NO_CATEGORY = 'Ohne Kategorie';

/** Nach Kategorie gruppieren (rein, testbar).
 *
 * Alphabetisch, «Ohne Kategorie» zuletzt: Wer Kategorien vergibt, will die
 * benannten oben sehen, nicht den Rest. */
export function groupByCategory<T extends { category?: string | null }>(
  items: T[]
): { category: string; items: T[] }[] {
  const nameOf = (item: T) => item.category?.trim() || NO_CATEGORY;
  const names = Array.from(new Set(items.map(nameOf))).sort((a, b) =>
    a === NO_CATEGORY ? 1 : b === NO_CATEGORY ? -1 : a.localeCompare(b)
  );
  return names.map((category) => ({
    category,
    items: items.filter((item) => nameOf(item) === category),
  }));
}

/** Freitextsuche über Name und Kategorie (rein, testbar). */
export function search<T>(
  items: T[],
  query: string,
  textOf: (item: T) => string
): T[] {
  const needle = query.trim().toLowerCase();
  if (!needle) return items;
  return items.filter((item) => textOf(item).toLowerCase().includes(needle));
}

/** Alle vergebenen Kategorien – daraus entstehen die Vorschläge im Editor.
 *  Eine eigene Verwaltung gibt es bewusst nicht: Wer einen neuen Namen
 *  tippt, hat die Kategorie damit angelegt (rein, testbar). */
export function usedCategories(items: { category?: string | null }[]): string[] {
  return Array.from(
    new Set(
      items
        .map((item) => item.category?.trim())
        .filter((name): name is string => !!name)
    )
  ).sort((a, b) => a.localeCompare(b));
}

/** Was der Editor anbietet – bewusst wenig, aber vollständig bedienbar. */
export type TriggerKind =
  | 'state'
  | 'threshold'
  | 'interval'
  | 'time'
  | 'sun'
  | 'calendar'
  | 'geofence'
  | 'presence'
  | 'weather_warning'
  | 'power_restore'
  | 'availability'
  | 'window';
/**
 * Ein Handgriff unter einer Nachricht.
 *
 * Ein Tipp bringt einen an den richtigen Ort - aber oft weiss man schon
 * vorher, was man dort tun will. «Waschmaschine fertig» und der Trockner
 * soll laufen. Entweder eine Szene oder ein Gerät samt Befehl.
 */
export interface NotifyKnopf {
  label: string;
  sceneId?: string;
  entityId?: string;
  command?: string;
}

export type StepKind = 'command' | 'toggle_all' | 'scene' | 'hue_scene' | 'notify' | 'broadcast' | 'presence' | 'delay' | 'wait_until' | 'fade' | 'music' | 'if' | 'repeat' | 'automation';

/** Was der Schritt «Ablauf» mit dem anderen tun kann (Punkt 597). */
export type AblaufTat = 'run' | 'snooze' | 'enable' | 'disable';

/** Die Tat des Ablauf-Schritts, wie der Hub sie kennt - Unbekanntes
 *  heisst «run» (rein, testbar). */
export function ablaufTat(value: unknown): AblaufTat {
  return value === 'snooze' || value === 'enable' || value === 'disable' ? value : 'run';
}

/** Was ein Musik-Schritt tun kann. */
export type MusikTat = 'favorite' | 'sleep' | 'pause_all' | 'night' | 'fade' | 'follow';
export type ConditionKind = 'none' | 'sun' | 'time';

/** Ein einzelner Auslöser – ein Ablauf kann mehrere haben («oder»). */
export interface TriggerDraft {
  kind: TriggerKind;
  entityId: string;
  toState: string;
  /** Optional: nur wechseln von diesem Wert (z.B. running → idle). */
  fromState: string;
  /** Optional: anderes Zustandsfeld als 'state' (z.B. 'ring' beim Klingeln). */
  attribute: string;
  at: string;
  /** Sonnenstand-Trigger: Aufgang oder Untergang, plus Versatz in Minuten. */
  sunEvent: 'sunrise' | 'sunset';
  sunOffset: string;
  /** Schwellen-Trigger: löst beim Übertritt aus, nicht bei jeder Schwankung. */
  thresholdOp: 'above' | 'below';
  thresholdValue: string;
  /** Intervall-Trigger: alle n Sekunden. */
  intervalSeconds: string;
  /** Erst auslösen, wenn der Zustand so lange bestehen bleibt (Minuten).
   *  «Alle weg» heisst erst nach zehn Minuten wirklich alle weg - nicht
   *  beim kurzen Gang zum Briefkasten. Leer = sofort. */
  forMinutes: string;
  /** Erreichbarkeits-Auslöser: verstummt das Gerät oder kommt es wieder? */
  availabilityTo: 'weg' | 'wieder-da';
  /** Ortsauslöser: an welchem Ort. `home` fürs Zuhause, sonst die
   *  Kennung eines Ortes des Hubs oder aus Life360. Ob ankommen oder
   *  weggehen, sagt weiterhin `toState`. */
  ortId: string;
  /** ± Minuten Zufalls-Versatz für Zeit/Sonne (Punkt 155): Storen, die
   *  sekundengleich fahren, verraten die Zeitschaltuhr. Leer = pünktlich. */
  jitter: string;
  /** Kalender-Auslöser (Punkt 153): Wort im Termin-Titel (leer = jeder),
   *  Beginn oder Ende, und Minuten Vorlauf («am Vorabend» = 720). */
  calendarContains: string;
  calendarEvent: 'start' | 'end';
  calendarBefore: string;
  /** «Nach Stromausfall»: Sekunden, bis der Ablauf loslegt. Leer heisst
   *  die Voreinstellung des Hubs. */
  restoreDelay: string;
  /** Anwesenheits-Auslöser (Punkt 252): wessen Kommen oder Gehen. Die
   *  Zone steckt in `ortId` - dasselbe Feld wie beim Ortsauslöser, denn
   *  es ist dieselbe Frage «wo?». Anders als der Ortsauslöser feuert er
   *  nur bei einem echten Wechsel: Die Meldewelle nach einem Hub-Neustart
   *  (unknown → home) löst nicht aus. */
  presencePerson: string;
  presenceEvent: 'arrives' | 'leaves';
  /** Wetterwarnungs-Auslöser (Punkt 252): ab welcher Stufe (leer =
   *  jede). Das Warn-Gerät steht in `entityId`; leer heisst jedes. */
  minSeverity: string;
  /** «Zeitraum»: feuert um `at` und lässt den Ablauf nur bis `until`
   *  laufen - der Hub macht daraus selbst die Zeitbedingung. Vorher
   *  brauchte das einen Zeit-Auslöser und eine Zeit-Bedingung mit
   *  denselben zwei Uhrzeiten, und wer eine änderte, vergass die andere. */
  until: string;
}

/**
 * Ein Schritt in der Aktionsliste.
 *
 * Bewusst eine Liste aus gleichrangigen Schritten statt einer einzigen
 * Aktionsart: «Licht an, warten, Nachricht» war vorher nicht in einem
 * Ablauf möglich – man brauchte drei, die sich gegenseitig auslösen.
 *
 * Jeder Schritt trägt alle Felder mit, auch die der anderen Arten. Das
 * kostet ein paar leere Zeichenketten und erspart dafür, dass beim
 * Umschalten der Art die schon getippten Angaben verschwinden.
 */
export interface StepDraft {
  kind: StepKind;
  /** Mehrere Geräte für «Gerät schalten» (Checkliste). */
  commandActions: {
    entity_id: string;
    command: string;
    rooms?: number[];
    position?: number;
    brightness?: number;
    /** Lichtfarbe als #RRGGBB – nur bei Lampen, die Farbe können. */
    color?: string;
    /** Weissanteil als Mirek (153 kühl … 500 warm). */
    colorTemp?: number;
    /** Helligkeit erst beim Auslösen aus den Lux rechnen - erst der
     *  Melder, der auslöst, dann ein Fühler im Raum der Lampe. */
    adaptive?: boolean;
    /** Helligkeit nach der Uhr - der Weg für Räume ohne Fühler
     *  (lib/helligkeitsvorgabe.ts). */
    nachTageszeit?: boolean;
    /** Nachlauf in Sekunden – danach schaltet der Hub die Lampe aus. */
    offAfter?: number;
    /** Lamellenwinkel in Prozent, wenn das Kommando 'set_tilt' ist. */
    tilt?: number;
    /** Ziel-Lautstärke in Prozent, wenn das Kommando 'set_volume' ist. */
    volume?: number;
    /** Zieltemperatur, wenn das Kommando 'set_temperature' ist – beim
     *  Grill in seiner eigenen Einheit (°C oder °F). */
    temperature?: number;
    /** Name der Playlist, wenn das Kommando 'play_playlist' ist. */
    playlist?: string;
    /** Name des Senders, wenn das Kommando 'play_radio' ist. */
    station?: string;
    /** Paket-ID der App, wenn das Kommando 'launch_app' ist. */
    app?: string;
    /** Auf welcher Box die Playlist spielen soll. Leer = die zuletzt
     *  benutzte. */
    device?: string;
    /** Playlist zufällig abspielen. undefined lässt die Einstellung des
     *  Kontos, wie sie ist. */
    shuffle?: boolean;
    /** Hue Sync Box: Eingang und Modus (lib/syncbox.ts, `syncDaten`). */
    syncInput?: string;
    syncMode?: string;
  }[];
  sceneId: string;
  /** Name einer auf der Hue-Bridge gespeicherten Szene. */
  hueScene: string;
  title: string;
  body: string;
  /** Kamera, deren Bild der Nachricht beiliegt. Leer = ohne Bild. */
  notifyCamera: string;
  /** Wer die Nachricht bekommt (Punkt 158): leer = alle; sonst ein
   *  Benutzername - «Waschmaschine fertig» piepst dann nur bei dem, der
   *  sie ausräumt. */
  notifyTo: string;
  /** Wohin ein Tipp auf die Nachricht führt: 'raum:Küche',
   *  'familie:shopping', 'bereich:system' … Leer heisst: die App öffnet
   *  sich, wie sie zuletzt stand. Siehe lib/pushziel.ts. */
  notifyZiel: string;
  /** Handgriffe, die unter der Nachricht zur Wahl stehen. Höchstens
   *  drei - mehr liest dort niemand. */
  notifyKnoepfe: NotifyKnopf[];
  /** Sekunden, die die Nachricht auf sich warten lässt. 0 = sofort.
   *
   *  Der Fall: «Jemand hat die Türe geöffnet» - mit einem Bild, auf dem
   *  niemand steht. Der Kontakt meldet, während die Person noch hinter
   *  der Türe ist; fünf Sekunden später steht sie im Bild. Das Bild
   *  entsteht beim Senden, wartet also mit. */
  notifyVerzoegerung: number;
  /** Nur an Leute, die zuhause sind (Punkt 796). Wer ausdrücklich weg
   *  ist, bekommt die Nachricht erst beim Heimkommen - und nur, wenn sie
   *  dann noch gilt (die Maschine steht noch auf «fertig»). Der Fall:
   *  «Waschmaschine fertig» im Zug, wo man sie nicht ausräumen kann. */
  notifyNurZuhause: boolean;
  /** Wartezeit in Sekunden. */
  seconds: string;
  /** «Warten bis»: worauf, und wie lange höchstens. */
  waitEntityId: string;
  waitOp: Compare;
  waitValue: string;
  waitTimeout: string;
  /** Durchsage: was gesagt wird, und auf welchen Boxen (leer = alle). */
  broadcastText: string;
  /** Anwesenheit melden: die Kennung der Person (Zone) und die Richtung.
   *  Für alle, die kein Telefon tragen - ein Knopf am Schlüsselanhänger
   *  oder ein eigener Code am Türschloss meldet die Ankunft an ihrer
   *  Stelle (hub/core/automation.py: _anwesenheit). */
  presenceZone: string;
  presenceEvent: 'enter' | 'leave';
  broadcastSpeakers: string[];
  /** Dimmen über Zeit (Punkt 157): welches Licht, wohin, wie lange. */
  fadeEntityId: string;
  fadeTo: string;
  fadeMinutes: string;
  /** Musik-Schritt: was getan wird und womit. Alles davon gab es schon
   *  als Knopf in der App - «Wenn alle weg sind: Musik aus» ging aber
   *  nur über den nackten Pause-Befehl je Box, und wer eine vergass,
   *  merkte es erst beim Heimkommen. */
  musikTat: MusikTat;
  musikFavorit: string;
  musikEntityId: string;
  musikMinuten: string;
  musikLautstaerke: string;
  musikAn: boolean;
  /** Wohin «Musik folgt» spielt (Punkt 419) - eigenes Feld, weil
   *  musikEntityId hier die Quelle ist, nicht das Ziel. */
  musikZiel: string;
  /** «Wenn …» mitten in der Aktionsliste (Punkt 251): Bedingungen wie
   *  überall, dann/sonst als eigene Unterlisten aus Schritten. Was der
   *  Editor an Bedingungen nicht bauen kann (Zeitfenster, Gruppen aus
   *  der config.yaml), bleibt in `ifExtra` erhalten, statt beim Öffnen
   *  stumm zu verschwinden - dieselbe Regel wie bei extraConditions. */
  ifConditions: StateCondition[];
  ifMatch: 'all' | 'any';
  /** Das Zeitfenster des Schritts (Punkt 652): «von 06:00 bis 09:00».
   *  Es lag bisher mit allem Übrigen in `ifExtra` und war damit nur
   *  erhalten, nicht änderbar - die Tageszeit-Vorlage legt aber vier
   *  solche Fenster an, und wer die Zeiten des eigenen Gangs anders
   *  haben will, stand vor einer Zeile «zu viel für den Editor».
   *  Leer heisst «immer». */
  ifVon: string;
  ifBis: string;
  ifExtra: BausteinConfig[];
  ifThen: StepDraft[];
  ifElse: StepDraft[];
  /** «Wiederholen» (Punkt 251): feste Anzahl oder solange eine
   *  Bedingung gilt - mit Obergrenze, beides hart bei 50 gedeckelt
   *  (lib/kontrollfluss.ts), wie im Hub. */
  repeatArt: 'count' | 'while';
  repeatCount: string;
  repeatWhile: StateCondition[];
  /** «Ablauf starten»: die Kennung des anderen Ablaufs. Der Hub konnte
   *  das längst (`type: automation`) - der Editor kannte den Schritt
   *  nicht und warf ihn beim Öffnen und Speichern still weg. */
  automationId: string;
  /** Was mit dem anderen Ablauf geschieht (Punkt 597): starten wie
   *  bisher, ruhen lassen (Minuten oder bis «HH:MM»), ein- oder
   *  ausschalten. «run» bleibt die Vorgabe. */
  automationDo: AblaufTat;
  automationMinutes: string;
  automationUntil: string;
  repeatWhileExtra: BausteinConfig[];
  repeatMax: string;
  repeatSteps: StepDraft[];
}

export const EMPTY_STEP: StepDraft = {
  kind: 'command',
  commandActions: [],
  sceneId: '',
  hueScene: '',
  title: '',
  body: '',
  notifyCamera: '',
  notifyTo: '',
  notifyZiel: '',
  notifyKnoepfe: [],
  notifyVerzoegerung: 0,
  notifyNurZuhause: false,
  seconds: '60',
  waitEntityId: '',
  waitOp: 'is',
  waitValue: 'off',
  waitTimeout: '300',
  broadcastText: '',
  presenceZone: '',
  presenceEvent: 'enter',
  broadcastSpeakers: [],
  fadeEntityId: '',
  fadeTo: '0',
  fadeMinutes: '10',
  musikTat: 'pause_all',
  musikFavorit: '',
  musikEntityId: '',
  musikMinuten: '30',
  musikLautstaerke: '30',
  musikAn: true,
  musikZiel: '',
  ifConditions: [],
  ifMatch: 'all',
  ifVon: '',
  ifBis: '',
  ifExtra: [],
  ifThen: [],
  ifElse: [],
  repeatArt: 'count',
  repeatCount: '3',
  repeatWhile: [],
  repeatWhileExtra: [],
  repeatMax: '10',
  repeatSteps: [],
  automationId: '',
  automationDo: 'run',
  automationMinutes: '180',
  automationUntil: '',
};

/** Ein neuer Auslöser für dieses Gerät – mit einem Zustand, den es auch
 *  wirklich kennt. */
export function newTrigger(entity?: Entity): TriggerDraft {
  return {
    ...EMPTY_TRIGGER,
    entityId: entity?.id ?? '',
    toState: fittingState(entity, EMPTY_TRIGGER.toState),
  };
}

export const EMPTY_TRIGGER: TriggerDraft = {
  kind: 'state',
  entityId: '',
  toState: 'on',
  fromState: '',
  attribute: '',
  at: '18:30',
  sunEvent: 'sunset',
  sunOffset: '0',
  thresholdOp: 'below',
  thresholdValue: '5',
  intervalSeconds: '600',
  forMinutes: '',
  availabilityTo: 'weg',
  ortId: ZUHAUSE,
  jitter: '',
  calendarContains: '',
  calendarEvent: 'start',
  calendarBefore: '',
  restoreDelay: '',
  presencePerson: '',
  presenceEvent: 'arrives',
  minSeverity: '',
  until: '22:00',
};

/** «ist» vergleicht den Zustand, «über»/«unter» eine Zahl – für Helligkeit,
 *  Temperatur oder eine Anzahl anwesender Personen. */
export type Compare = 'is' | 'above' | 'below';

export interface StateCondition {
  entity_id: string;
  op: Compare;
  value: string;
  /** Welcher Messwert verglichen wird. Leer = der Zustand selbst. */
  attribute?: string;
  /** «seit mindestens … Minuten» (Punkt 595): Der Zustand muss so lange
   *  schon gelten. Leer = egal, seit wann. */
  minAge?: string;
}

/** Eine Und/Oder-Gruppe von Gerätebedingungen (Punkt 152).
 *
 *  Eine Schachtelungsebene, mit Absicht: «dunkel und (jemand da oder
 *  Gast-Modus)» deckt praktisch alle Fälle - tiefere Gruppen bleiben der
 *  config.yaml und wandern als extraConditions unangetastet mit. */
export interface ConditionGroup {
  match: 'all' | 'any';
  conditions: StateCondition[];
}

/** Die Arten der Kontext-Bedingungen - die vier Auslöser aus Punkt
 *  252/153 als Dauerzustand (core/automation.py, _check_condition). */
export type KontextArt = 'presence' | 'availability' | 'weather_warning' | 'calendar';

/**
 * Eine Bedingung, die nicht an einem Gerätezustand hängt.
 *
 * «Nur wenn Livia daheim ist» musste man bisher als Gerätebedingung auf
 * die Zonen-Entität nachbauen - und dafür deren Kennung kennen. Hier
 * steht sie so, wie man sie sagt: eine Person, ein Gerät, das sich
 * meldet, eine laufende Wetterwarnung, ein laufender Termin. `nicht`
 * kehrt sie um («nur wenn niemand da ist»).
 */
export interface KontextCondition {
  art: KontextArt;
  /** Person (presence), Gerät (availability), Warn-Gerät oder Kalender
   *  (leer = das erste, das der Hub findet). */
  ziel: string;
  /** Zone (presence, leer = zuhause), Mindeststufe (weather_warning)
   *  oder Wort im Termin-Titel (calendar). */
  wert: string;
  nicht: boolean;
}

/** Was gespeichert wird (rein, testbar). */
export function kontextConditionToConfig(entry: KontextCondition): BausteinConfig {
  if (entry.art === 'presence') {
    return {
      type: 'presence',
      person: entry.ziel,
      ...(entry.wert && entry.wert !== ZUHAUSE ? { zone: entry.wert } : {}),
      ...(entry.nicht ? { state: 'absent' } : {}),
    };
  }
  if (entry.art === 'availability') {
    return { type: 'availability', entity_id: entry.ziel, available: !entry.nicht };
  }
  if (entry.art === 'weather_warning') {
    return {
      type: 'weather_warning',
      ...(entry.ziel ? { entity_id: entry.ziel } : {}),
      ...(entry.wert ? { min_severity: entry.wert } : {}),
      ...(entry.nicht ? { active: false } : {}),
    };
  }
  return {
    type: 'calendar',
    ...(entry.ziel ? { entity_id: entry.ziel } : {}),
    ...(entry.wert.trim() ? { contains: entry.wert.trim() } : {}),
    ...(entry.nicht ? { active: false } : {}),
  };
}

export const KONTEXT_ARTEN: KontextArt[] = [
  'presence',
  'availability',
  'weather_warning',
  'calendar',
];

/** Kann der Editor diese Bedingung als Kontext-Bedingung zeigen? */
export function istKontextBedingung(entry: BausteinConfig): boolean {
  return KONTEXT_ARTEN.includes(entry?.type as KontextArt);
}

/** Umgekehrt: gespeicherte Form → Editor (rein, testbar). */
export function kontextConditionFromConfig(entry: BausteinConfig): KontextCondition {
  const art = entry.type as KontextArt;
  if (art === 'presence') {
    return {
      art,
      ziel: String(entry.person ?? ''),
      wert: String(entry.zone ?? '') || ZUHAUSE,
      nicht: entry.state === 'absent',
    };
  }
  if (art === 'availability') {
    return { art, ziel: String(entry.entity_id ?? ''), wert: '', nicht: entry.available === false };
  }
  return {
    art,
    ziel: String(entry.entity_id ?? ''),
    wert: String(art === 'weather_warning' ? (entry.min_severity ?? '') : (entry.contains ?? '')),
    nicht: entry.active === false,
  };
}

export interface Draft {
  id?: string;
  alias: string;
  /** Ein oder mehrere Auslöser – jeder löst den Ablauf aus. */
  triggers: TriggerDraft[];
  /** Bedingung, die zusätzlich stimmen muss («nur wenn»). */
  conditionKind: ConditionKind;
  conditionSun: 'up' | 'down';
  conditionAfter: string;
  conditionBefore: string;
  /** Jahreszeit der Uhrzeit-Bedingung als «MM-DD» (Punkt 598): «vom
   *  1.12. bis 6.1.» geht über den Jahreswechsel. Leer = das ganze Jahr. */
  conditionFrom: string;
  conditionTo: string;
  /** Zusätzliche Bedingungen «nur wenn Gerät … ist / über / unter». */
  stateConditions: StateCondition[];
  /** Und/Oder-Gruppen aus Gerätebedingungen (Punkt 152). */
  groups: ConditionGroup[];
  /** Kontext-Bedingungen: Person daheim, Gerät erreichbar, Warnung
   *  läuft, Termin läuft. */
  kontextConditions: KontextCondition[];
  /** Bedingungen, die der Editor (noch) nicht bauen kann – etwa
   *  geschachtelte und/oder-Gruppen aus der config.yaml. Sie werden
   *  unverändert mitgespeichert, statt beim Öffnen stumm zu verschwinden. */
  extraConditions: Record<string, unknown>[];
  /** Wie die Bedingungen verknüpft sind: alle oder eine genügt. */
  match: 'all' | 'any';
  /** Erlaubte Wochentage der Uhrzeit-Bedingung (0 = Montag). Leer = alle. */
  weekdays: number[];
  /** «ausser an Feiertagen» (Punkt 154): Auffahrt ist ein Donnerstag,
   *  aber kein Werktag - der Hub kennt die Luzerner Feiertage. */
  exceptHolidays: boolean;
  /** «ausser in den Schulferien» (Punkt 470 der Werkbank). Die Luzerner
   *  Ferientermine liegen seit je im Hub, benutzt hat sie nur die
   *  Simulation - «Wecklicht um 06:30» war im Juli falsch, und
   *  abgestellt hat das jeden Sommer jemand von Hand. Eigener Haken
   *  neben den Feiertagen: Wer beides will, setzt beide. */
  exceptSchoolHolidays: boolean;
  /** Was der Ablauf tut – der Reihe nach. */
  steps: StepDraft[];
  /** Was stattdessen läuft, wenn die Bedingungen nicht passen. */
  elseSteps: StepDraft[];
  /** Was geschieht, wenn er noch läuft und erneut ausgelöst wird:
   *  «single» verwirft den zweiten Auslöser, «restart» beginnt von vorn,
   *  «queued» reiht ihn an (Punkt 77). */
  mode: AblaufModus;
  /** Frühestens wieder nach so vielen Minuten. Leer = kein Abstand. */
  cooldownMinutes: string;
  /** Frei benannte Kategorie zum Gruppieren in der Liste. */
  category: string;
  /** Ausgeschaltet: bleibt stehen, läuft aber nicht. */
  enabled: boolean;
  /** Nachts nichts melden: Nachricht und Durchsage bleiben zwischen 22
   *  und 8 Uhr aus. Für das, was ohnehin bis zum Morgen Zeit hat. */
  nachtsStill: boolean;
  /** Eigene Stunden statt 22-8 (Punkt 379 der Werkbank) - null heisst
   *  «die Vorgabe». Nur von Belang, solange `nachtsStill` an ist. */
  nachtsVon: number | null;
  nachtsBis: number | null;
  /** Restzeit anzeigen: «geht in 12 Min aus» an der Gerätekachel, in der
   *  Raumkarte und im «Lichter an»-Blatt, solange der Ablauf wartet. */
  restzeitZeigen: boolean;
  /** Bis wann der Ablauf gilt, als «TT.MM.JJJJ» - leer heisst
   *  unbefristet (Punkt 464 der Werkbank). Danach schaltet der Hub ihn
   *  aus und lässt ihn stehen: «Bis Ende der Ferien» kommt nächstes Jahr
   *  wieder. Nicht dasselbe wie «Aus bis morgen» (Punkt 159) - das ist
   *  eine Pause, nach der es weitergeht. */
  gueltigBis: string;
  /** In welcher Reihenfolge er drankommt, wenn mehrere gleichzeitig dran
   *  sind (Punkt 466). Als Text, weil es ein Eingabefeld ist; leer und
   *  «0» heissen dasselbe: egal. */
  reihenfolge: string;
  /** Gesetzt, solange dieser Entwurf eine *Vorlage* ist und kein Ablauf:
   *  «neu» für eine frische, sonst die Kennung der gespeicherten. Der
   *  Editor sieht daran, dass beim Speichern eine Vorlage entsteht und
   *  kein Ablauf, der ab sofort schaltet. */
  templateId?: string;
  /** Beim Bearbeiten einer eingebauten Vorlage: Sie wird beim Sichern
   *  ausgeblendet, damit nicht zwei fast gleiche nebeneinander stehen. */
  templateHides?: string;
}

export const EMPTY: Draft = {
  alias: '',
  triggers: [{ ...EMPTY_TRIGGER }],
  conditionKind: 'none',
  conditionSun: 'down',
  conditionAfter: '',
  conditionBefore: '',
  conditionFrom: '',
  conditionTo: '',
  stateConditions: [],
  groups: [],
  kontextConditions: [],
  extraConditions: [],
  match: 'all',
  weekdays: [],
  exceptHolidays: false,
  exceptSchoolHolidays: false,
  steps: [{ ...EMPTY_STEP }],
  elseSteps: [],
  mode: 'single',
  cooldownMinutes: '',
  category: '',
  enabled: true,
  nachtsStill: false,
  nachtsVon: null,
  nachtsBis: null,
  restzeitZeigen: false,
  gueltigBis: '',
  reihenfolge: '',
};

/** Einen Trigger-Entwurf in die gespeicherte Form bringen (rein, testbar). */
export function triggerToConfig(t: TriggerDraft): BausteinConfig {
  const jitter = Math.max(0, Math.min(240, Number(t.jitter) || 0));
  if (t.kind === 'sun') {
    return {
      type: 'sun',
      event: t.sunEvent,
      offset: Number(t.sunOffset) || 0,
      ...(jitter > 0 ? { jitter } : {}),
    };
  }
  if (t.kind === 'time') {
    return { type: 'time', at: t.at, ...(jitter > 0 ? { jitter } : {}) };
  }
  if (t.kind === 'window') {
    // «Zeitraum»: der Hub feuert um `after` und lässt den Ablauf nur bis
    // `before` laufen (zeitfenster_bedingungen in core/automation.py).
    return {
      type: 'window',
      after: t.at,
      before: t.until,
      ...(jitter > 0 ? { jitter } : {}),
    };
  }
  if (t.kind === 'calendar') {
    const vorlauf = Math.max(0, Number(t.calendarBefore) || 0);
    return {
      type: 'calendar',
      ...(t.calendarContains.trim() ? { contains: t.calendarContains.trim() } : {}),
      event: t.calendarEvent,
      ...(vorlauf > 0 ? { minutes_before: vorlauf } : {}),
    };
  }
  if (t.kind === 'interval') {
    return { type: 'interval', seconds: Math.max(10, Number(t.intervalSeconds) || 600) };
  }
  if (t.kind === 'presence') {
    // Punkt 252: Gespeichert wird die Zonen-Kennung («livia») - der Hub
    // versteht auch Namen, aber die Kennung bleibt beim Umbenennen
    // stabil. Das Zuhause ist die Vorgabe des Hubs und wird nicht
    // mitgeschrieben, damit die gespeicherte Form schlank bleibt.
    const trigger: BausteinConfig = {
      type: 'presence',
      person: t.presencePerson,
      event: t.presenceEvent,
    };
    if (t.ortId && t.ortId !== ZUHAUSE) trigger.zone = t.ortId;
    return trigger;
  }
  if (t.kind === 'weather_warning') {
    // Ohne Stufe zählt jede Warnung, ohne Gerät jedes Warn-Gerät -
    // beides sind die Vorgaben des Hubs und bleiben darum weg.
    return {
      type: 'weather_warning',
      ...(t.minSeverity ? { min_severity: t.minSeverity } : {}),
      ...(t.entityId ? { entity_id: t.entityId } : {}),
    };
  }
  if (t.kind === 'power_restore') {
    // Kein Gerät, keine Uhrzeit: Der Auslöser hat nur einen Fall - der
    // Hub ist nach einem Stromausfall hochgefahren. Die Verzögerung
    // steht trotzdem im Ablauf, weil sie von Haus zu Haus verschieden
    // ist: Bis Switch, Accesspoint und Bridge stehen, dauert es.
    const trigger: BausteinConfig = { type: 'power_restore' };
    const warten = Number(t.restoreDelay);
    if (Number.isFinite(warten) && warten > 0) trigger.delay = warten;
    return trigger;
  }
  const hold = Math.max(0, Number(t.forMinutes) || 0) * 60;
  if (t.kind === 'availability') {
    const trigger: { type: string; entity_id: string; to: boolean; for?: number } = {
      type: 'availability',
      entity_id: t.entityId,
      to: t.availabilityTo !== 'weg',
    };
    if (hold > 0) trigger.for = hold;
    return trigger;
  }
  if (t.kind === 'threshold') {
    // Löst beim Übertritt aus, nicht bei jeder Schwankung darunter: Der
    // Tumbler ist fertig, wenn die Leistung von «über 5 W» auf «unter 5 W»
    // fällt – nicht jedes Mal, wenn 2.1 W zu 2.0 W wird.
    const trigger: BausteinConfig = { type: 'state', entity_id: t.entityId };
    if (t.attribute) trigger.attribute = t.attribute;
    trigger[t.thresholdOp] = Number(t.thresholdValue) || 0;
    if (hold > 0) trigger.for = hold;
    return trigger;
  }
  if (t.kind === 'geofence') {
    // Ein Geofence ist im Hub ein gewöhnlicher Zustand – der eigene
    // Auslöser-Typ ist reine Bedienhilfe, damit niemand wissen muss,
    // dass «Stefan kommt heim» ein Zustandswechsel ist.
    //
    // Der Zustand einer Zone ist der Name des engsten Ortes, in dem die
    // Person steckt. «Ankommen bei der Schule» ist also derselbe
    // Mechanismus wie «heimkommen», nur mit anderem Wort.
    const trigger: BausteinConfig = {
      type: 'state',
      entity_id: t.entityId,
      ...zuTrigger({ ort: t.ortId || ZUHAUSE, richtung: t.toState === 'away' ? 'weg' : 'an' }),
    };
    if (hold > 0) trigger.for = hold;
    return trigger;
  }
  const state: BausteinConfig = { type: 'state', entity_id: t.entityId, to: t.toState };
  if (t.fromState) state.from = t.fromState;
  if (t.attribute) state.attribute = t.attribute;
  if (hold > 0) state.for = hold;
  return state;
}

/** Umgekehrt: gespeicherter Trigger → Entwurf (rein, testbar). */
export function triggerFromConfig(t: BausteinConfig): TriggerDraft {
  const threshold = t?.above !== undefined || t?.below !== undefined;
  // Ein Ortsauslöser trägt seinen Ort im Zielzustand (`to: schule`) oder,
  // beim Verlassen eines benannten Ortes, im Ausgangszustand
  // (`from: schule`). Beides muss wieder als «Ort + Richtung» dastehen,
  // sonst zeigt der Editor bei einem gespeicherten Ablauf etwas anderes,
  // als der Hub ausführt.
  const istOrt = istOrtsmelder(t?.entity_id);
  const ortswahl = istOrt ? ausTrigger(t ?? {}) : null;
  return {
    ...EMPTY_TRIGGER,
    kind:
      t?.type === 'time'
        ? 'time'
        : t?.type === 'window'
          ? 'window'
        : t?.type === 'calendar'
          ? 'calendar'
        : t?.type === 'presence'
          ? 'presence'
        : t?.type === 'weather_warning'
          ? 'weather_warning'
        : t?.type === 'power_restore'
          ? 'power_restore'
        : t?.type === 'sun'
          ? 'sun'
          : t?.type === 'interval'
            ? 'interval'
            : t?.type === 'availability'
              ? 'availability'
              : threshold
                ? 'threshold'
                : istOrt
                  ? 'geofence'
                  : 'state',
    entityId: t?.entity_id ?? '',
    toState: ortswahl ? (ortswahl.richtung === 'weg' ? 'away' : 'home') : (t?.to ?? 'on'),
    // Beim Anwesenheits-Auslöser trägt `ortId` die Zone - ohne Angabe
    // gilt das Zuhause, wie im Hub.
    ortId:
      t?.type === 'presence'
        ? String(t?.zone ?? '') || ZUHAUSE
        : ortswahl
          ? ortswahl.ort
          : EMPTY_TRIGGER.ortId,
    presencePerson: t?.type === 'presence' ? String(t?.person ?? '') : '',
    // Dieselbe Grosszügigkeit wie der Hub (presence_trigger_matches):
    // «leave», «left», «geht» - alles heisst gehen.
    presenceEvent: ['leaves', 'leave', 'left', 'exit', 'geht'].includes(
      String(t?.event ?? '').toLowerCase()
    )
      ? 'leaves'
      : 'arrives',
    minSeverity:
      t?.type === 'weather_warning' ? String(t?.min_severity ?? '') : '',
    fromState: t?.from ?? '',
    attribute: t?.attribute ?? '',
    at: t?.at ?? (t?.type === 'window' ? String(t?.after ?? EMPTY_TRIGGER.at) : EMPTY_TRIGGER.at),
    until: t?.type === 'window' ? String(t?.before ?? EMPTY_TRIGGER.until) : EMPTY_TRIGGER.until,
    sunEvent: t?.event === 'sunrise' ? 'sunrise' : 'sunset',
    sunOffset: String(t?.offset ?? 0),
    thresholdOp: t?.above !== undefined ? 'above' : 'below',
    thresholdValue: String(t?.above ?? t?.below ?? EMPTY_TRIGGER.thresholdValue),
    intervalSeconds: String(t?.seconds ?? EMPTY_TRIGGER.intervalSeconds),
    forMinutes: t?.for ? String(Math.round(Number(t.for) / 60)) : '',
    availabilityTo: t?.type === 'availability' && t?.to === true ? 'wieder-da' : 'weg',
    jitter: t?.jitter ? String(t.jitter) : '',
    calendarContains: String(t?.contains ?? ''),
    calendarEvent: t?.event === 'end' ? 'end' : 'start',
    calendarBefore: t?.minutes_before ? String(t.minutes_before) : '',
    restoreDelay: t?.type === 'power_restore' && t?.delay ? String(t.delay) : '',
  };
}

/** Sauger mit Raumsteuerung? Dann bietet der Editor 'Räume saugen' an. */
export function vacuumRooms(entity: Entity | undefined): { id: number; name: string }[] {
  if (!entity || !entity.commands.includes('clean_rooms')) return [];
  return Array.isArray(entity.state.rooms) ? entity.state.rooms : [];
}

/**
 * Sagt dieser Ablauf überhaupt etwas? (rein, testbar)
 *
 * Nur dann lohnt die Frage nach der Nachtruhe. Ein Ablauf, der bloss
 * das Licht löscht, weckt niemanden - und eine Einstellung, die nichts
 * bewirkt, macht die Seite länger und die Sache unklarer.
 */
/** Ein Schritt samt seiner Unterlisten - so viel Form, wie die
 *  rekursiven Fragen unten brauchen. */
interface SchrittBaum {
  kind: string;
  ifThen?: SchrittBaum[];
  ifElse?: SchrittBaum[];
  repeatSteps?: SchrittBaum[];
  /** Nur so viel davon, wie die Fragen hier brauchen: Ob der Schritt
   *  etwas ausschaltet und ob ein Nachlauf daranhängt (schaltetSpaeterAus). */
  commandActions?: { command?: string; offAfter?: number }[];
}

/** Alle Schritte, auch die in «wenn» und «wiederholen» (rein, testbar).
 *
 *  Seit Schritte Unterlisten tragen können, greift ein flaches `some`
 *  zu kurz: Eine Nachricht im sonst-Zweig ist trotzdem eine Nachricht,
 *  und die Nachtruhe-Frage muss sie sehen. */
export function alleSchritte(steps: SchrittBaum[]): SchrittBaum[] {
  return steps.flatMap((step) => [
    step,
    ...alleSchritte([
      ...(step.ifThen ?? []),
      ...(step.ifElse ?? []),
      ...(step.repeatSteps ?? []),
    ]),
  ]);
}

export function meldetEtwas(steps: SchrittBaum[]): boolean {
  return alleSchritte(steps).some(
    (step) => step.kind === 'notify' || step.kind === 'broadcast'
  );
}

/**
 * Schaltet dieser Ablauf etwas zeitversetzt wieder aus? (rein, testbar)
 *
 * Nur dann lohnt die Frage nach der Restzeit - und nur dann kann der Hub
 * eine nennen. Zwei Wege führen dahin: eine Wartezeit mit einem
 * «ausschalten» dahinter, oder der Nachlauf am Licht-Schritt selbst
 * («an, in 4 Min wieder aus»).
 */
export function schaltetSpaeterAus(steps: SchrittBaum[]): boolean {
  const alle = alleSchritte(steps);
  const nachlauf = alle.some((step) =>
    (step.commandActions ?? []).some((aktion) => Number(aktion.offAfter) > 0)
  );
  if (nachlauf) return true;
  const wartet = alle.findIndex((step) => step.kind === 'delay');
  if (wartet < 0) return false;
  return alle
    .slice(wartet + 1)
    .some((step) =>
      (step.commandActions ?? []).some((aktion) => aktion.command === 'turn_off')
    );
}

/** Die drei Wiederanlauf-Arten des Hubs (``MODES`` in core/automation.py). */
export type AblaufModus = 'single' | 'restart' | 'queued';

/** Der Modus, wie der Hub ihn kennt - Unbekanntes wird «single» (rein, testbar).
 *
 *  Fehler aus der Runde 579 der Werkbank: Hier stand «restart oder single»,
 *  und ein Ablauf aus der config.yaml mit «der Reihe nach» (77) verlor den
 *  Modus beim ersten Speichern in der App - ohne Hinweis. */
export function ablaufModus(mode: string | undefined): AblaufModus {
  return mode === 'restart' || mode === 'queued' ? mode : 'single';
}

export function hatWartezeit(steps: SchrittBaum[]): boolean {
  // Dimmen dauert - für «restart oder nicht» zählt es wie eine Wartezeit.
  return alleSchritte(steps).some(
    (step) => step.kind === 'delay' || step.kind === 'wait_until' || step.kind === 'fade'
  );
}

export const WEEKDAY_LABELS = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'];

/** «Werktage», «Wochenende» oder die Kürzel (rein, testbar). */
export function weekdayLabel(days: number[]): string {
  const chosen = new Set(days);
  if (chosen.size === 0 || chosen.size === 7) return 'jeden Tag';
  if (chosen.size === 5 && [0, 1, 2, 3, 4].every((day) => chosen.has(day))) {
    return 'Werktage';
  }
  if (chosen.size === 2 && chosen.has(5) && chosen.has(6)) return 'am Wochenende';
  return [...chosen]
    .sort((a, b) => a - b)
    .map((day) => WEEKDAY_LABELS[day])
    .join(', ');
}

/** «heute 21:12», «morgen 06:00» oder «Mo 09:00» (rein, testbar).
 *
 *  Für die nächste Ausführung (Punkt 161) und «ruht bis» (Punkt 159) -
 *  ein nackter Zeitstempel beantwortet die Frage «wann?» nicht. */
export function zeitpunktLabel(ts: number, jetzt: Date = new Date()): string {
  const dann = new Date(ts * 1000);
  const uhr = `${String(dann.getHours()).padStart(2, '0')}:${String(
    dann.getMinutes()
  ).padStart(2, '0')}`;
  const tage = Math.floor(
    (new Date(dann.getFullYear(), dann.getMonth(), dann.getDate()).getTime() -
      new Date(jetzt.getFullYear(), jetzt.getMonth(), jetzt.getDate()).getTime()) /
      86_400_000
  );
  if (tage === 0) return `heute ${uhr}`;
  if (tage === 1) return `morgen ${uhr}`;
  return `${WEEKDAY_LABELS[(dann.getDay() + 6) % 7]} ${uhr}`;
}

/**
 * Symbole, die im Namen stehen (rein, testbar).
 *
 * Ein «Babysitter-Modus» hört auf nichts Besonderes - er wird von Hand
 * ausgelöst, und die Auslöserart hatte dafür nur den allgemeinen Blitz.
 * Ausgerechnet die Abläufe, die man am Namen kennt, sahen so alle gleich
 * aus. Sagt der Auslöser nichts, darf der Name reden.
 *
 * Bewusst nur ganze Wörter und nur wenige: «Kinderzimmer» soll nicht
 * zum Babysitter werden, und eine lange Liste rät irgendwann falsch.
 * Dasselbe Symbol wie unter Familie → Babysitter - dieselbe Sache, also
 * dasselbe Bild.
 */
export const NAMENS_SYMBOLE: { woerter: string[]; icon: string }[] = [
  { woerter: ['babysitter', 'hüten', 'hueten'], icon: 'happy-outline' },
  { woerter: ['gäste', 'gaeste', 'besuch', 'party', 'fest'], icon: 'people-outline' },
  { woerter: ['kino', 'film'], icon: 'film-outline' },
  { woerter: ['essen', 'znacht', 'abendessen', 'brunch'], icon: 'restaurant-outline' },
  { woerter: ['putzen', 'saugen', 'aufräumen', 'aufraeumen'], icon: 'sparkles-outline' },
  { woerter: ['ferien', 'urlaub'], icon: 'airplane-outline' },
  { woerter: ['lernen', 'hausaufgaben'], icon: 'school-outline' },
];

/** Das Symbol, das im Namen steckt - oder null (rein, testbar). */
export function symbolFuerNamen(name: string): string | null {
  // Nur ganze Wörter: «Kinderzimmer dunkel» ist kein Babysitter-Modus.
  const woerter = new Set(
    String(name ?? '')
      .toLowerCase()
      .split(/[^a-zäöüáàéèíìóòúù]+/i)
      .filter(Boolean)
  );
  for (const eintrag of NAMENS_SYMBOLE) {
    if (eintrag.woerter.some((wort) => woerter.has(wort))) return eintrag.icon;
  }
  return null;
}

/** Das Symbol einer Szene in der Liste (rein, testbar).
 *
 * Der Hub setzt ohne eigene Angabe «sparkles-outline». Genau das steht
 * dann auch vor «Babysitter-Modus». Sagt der Name etwas und wurde nie
 * ein Symbol gewählt, gilt der Name - was gespeichert ist, bleibt
 * unangetastet. */
export const SZENEN_STANDARD = 'sparkles-outline';

export function szenenSymbol(scene: { name: string; icon?: string }): string {
  const gewaehlt = scene.icon || SZENEN_STANDARD;
  if (gewaehlt !== SZENEN_STANDARD) return gewaehlt;
  return symbolFuerNamen(scene.name) ?? SZENEN_STANDARD;
}

/**
 * Das Symbol je Auslöserart, für die Kachelauswahl beim Bauen eines
 * Auslösers (felder.tsx). Dieselben Zeichen wie `triggerIcon` unten
 * verwendet, wo sie zusammentreffen - wer hier die Sonne wählt, sieht
 * später in der Liste der Abläufe dasselbe Zeichen wieder, nicht ein
 * anderes für dieselbe Sache.
 */
export const TRIGGER_KIND_ICON: Record<TriggerKind, keyof typeof Ionicons.glyphMap> = {
  state: 'radio-button-on-outline',
  threshold: 'analytics-outline',
  interval: 'repeat-outline',
  time: 'time-outline',
  sun: 'sunny-outline',
  calendar: 'calendar-outline',
  geofence: 'location-outline',
  presence: 'person-outline',
  weather_warning: 'thunderstorm-outline',
  power_restore: 'flash-outline',
  availability: 'pulse-outline',
  window: 'timer-outline',
};

/**
 * Ein Wort je Auslöser-Art - für die Zeile, die zugeklappt im Kopf steht.
 *
 * Die Kacheln im Editor beschriften sich teils abhängig vom gewählten
 * Gerät («Taster gedrückt» statt «Gerät wechselt»); hier genügt das
 * kürzere Wort, denn daneben steht ohnehin der Gerätename.
 */
export const TRIGGER_WORT: Record<TriggerKind, string> = {
  state: 'Gerät wechselt',
  threshold: 'Messwert',
  interval: 'Regelmässig',
  time: 'Uhrzeit',
  sun: 'Sonnenstand',
  calendar: 'Termin',
  geofence: 'Ort',
  presence: 'Person kommt/geht',
  weather_warning: 'Wetterwarnung',
  power_restore: 'Nach Stromausfall',
  availability: 'Meldet sich nicht',
  window: 'Zeitraum',
};

/** Dieselbe Idee für die Art eines Schritts (Kachelauswahl beim Bauen
 *  einer Aktion). */
export const STEP_KIND_ICON: Record<StepKind, keyof typeof Ionicons.glyphMap> = {
  command: 'toggle-outline',
  toggle_all: 'layers-outline',
  scene: 'sparkles-outline',
  hue_scene: 'color-palette-outline',
  notify: 'notifications-outline',
  broadcast: 'megaphone-outline',
  presence: 'person-outline',
  delay: 'hourglass-outline',
  wait_until: 'flag-outline',
  fade: 'bulb-outline',
  music: 'volume-medium-outline',
  if: 'git-branch-outline',
  repeat: 'repeat-outline',
  automation: 'play-forward-outline',
};

/** Das Symbol zur Auslöserart (Punkt 162) - der Zeilenanfang der Liste
 *  sagt damit auf einen Blick, WORAUF ein Ablauf hört (rein, testbar). */
export function triggerIcon(automation: Automation): string {
  const trigger = automation.triggers?.[0] ?? {};
  const art = String(trigger.type ?? 'state');
  if (art === 'time') return 'time-outline';
  if (art === 'sun') return 'sunny-outline';
  if (art === 'interval') return 'repeat-outline';
  if (art === 'calendar') return 'calendar-outline';
  if (art === 'availability') return 'pulse-outline';
  // Punkt 252: Der Anwesenheits-Auslöser fragt nach einer Person, die
  // Wetterwarnung nach dem Himmel.
  if (art === 'presence') return 'person-outline';
  if (art === 'weather_warning') return 'thunderstorm-outline';
  if ('above' in trigger || 'below' in trigger) return 'analytics-outline';
  // Die Sammelanwesenheit fragt nach Menschen, nicht nach einem Ort.
  if (String(trigger.entity_id ?? '') === SAMMEL_ANWESENHEIT) return 'people-outline';
  if (istOrtsmelder(trigger.entity_id)) return 'location-outline';
  if (trigger.attribute === 'ring') return 'notifications-outline';
  if (trigger.attribute === 'motion') return 'walk-outline';
  // Erst jetzt der Name: Ein Auslöser, der etwas aussagt, sagt mehr über
  // die Zeile aus als das Wort, das jemand hingeschrieben hat.
  return symbolFuerNamen(automation.alias ?? '') ?? 'flash-outline';
}

/** Lesbarer Text für eine Wartezeit (rein, testbar). */
export function delayLabel(seconds: string): string {
  const value = Number(seconds) || 0;
  if (value < 60) return `${value} Sekunden`;
  const minutes = Math.round(value / 60);
  return `${minutes} Minute${minutes === 1 ? '' : 'n'}`;
}

/** Höchste eintippbare Haltedauer: eine Woche.
 *
 * Nicht, weil längere unmöglich wären, sondern weil sich «10080» noch
 * erklären lässt und ein verrutschtes «100000» (69 Tage) nicht. */
export const MAX_MINUTEN = 7 * 24 * 60;

/** Eine Minutenzahl so, wie man sie ausspricht (rein, testbar).
 *
 * «125» liest sich schlechter als «2 h 5 min» – und beim Prüfen der
 * eigenen Eingabe zählt genau das: ob die Zahl das meint, was man wollte.
 * Ganze Tage bleiben Tage: «1440 min» wäre richtig und trotzdem
 * unlesbar. */
export function minutenLabel(minutes: string | number): string {
  const value = Math.max(0, Math.round(Number(minutes) || 0));
  if (value === 0) return 'sofort';
  if (value % 1440 === 0) {
    const tage = value / 1440;
    return `${tage} Tag${tage === 1 ? '' : 'e'}`;
  }
  return dauerText(value);
}

/** Eine eingetippte Haltedauer auf das, was gespeichert wird (rein, testbar).
 *
 * Leer, null oder Unsinn heisst «sofort» – das ist die Vorgabe und der
 * einzige Wert, bei dem das Feld leer bleiben darf. */
export function minutenWert(text: string): string {
  const value = Math.round(Number(text) || 0);
  if (value <= 0) return '';
  return String(Math.min(MAX_MINUTEN, value));
}

/** Die Bedingung eines Ablaufs in die gespeicherte Form (rein, testbar). */
export function buildConditions(draft: Draft): BausteinConfig[] {
  const conditions: BausteinConfig[] = [];
  if (draft.conditionKind === 'sun') {
    conditions.push({ type: 'sun', state: draft.conditionSun });
  } else if (draft.conditionKind === 'time') {
    const condition: BausteinConfig = { type: 'time' };
    if (draft.conditionAfter) condition.after = draft.conditionAfter;
    if (draft.conditionBefore) condition.before = draft.conditionBefore;
    if (draft.conditionFrom) condition.from = draft.conditionFrom;
    if (draft.conditionTo) condition.to = draft.conditionTo;
    // Alle sieben Tage anzugeben heisst dasselbe wie keinen – dann lieber
    // das Feld weglassen, damit die gespeicherte Form schlank bleibt.
    if (draft.weekdays.length > 0 && draft.weekdays.length < 7) {
      condition.weekdays = [...draft.weekdays].sort((a, b) => a - b);
    }
    if (draft.exceptHolidays) condition.except_holidays = true;
    if (draft.exceptSchoolHolidays) condition.except_school_holidays = true;
    // Eine Bedingung ganz ohne Angabe wäre sinnlos – dann keine.
    if (
      condition.after ||
      condition.before ||
      condition.from ||
      condition.to ||
      condition.weekdays ||
      condition.except_holidays ||
      condition.except_school_holidays
    ) {
      conditions.push(condition);
    }
  }
  for (const entry of draft.stateConditions) {
    const built = stateConditionToConfig(entry);
    if (built) conditions.push(built);
  }
  // Und/Oder-Gruppen (Punkt 152): eine Gruppe ohne brauchbare Bedingung
  // wäre eine leere Klammer - die fällt weg.
  for (const gruppe of draft.groups ?? []) {
    const subs = gruppe.conditions
      .map(stateConditionToConfig)
      .filter((sub): sub is BausteinConfig => sub !== null);
    if (subs.length > 0) {
      conditions.push({ type: 'group', match: gruppe.match, conditions: subs });
    }
  }
  // Kontext: Person, Erreichbarkeit, Warnung, Termin. Eine Person ohne
  // Namen und ein Gerät ohne Kennung ergäben eine Bedingung, die nie
  // gilt - die fällt weg.
  for (const entry of draft.kontextConditions ?? []) {
    if ((entry.art === 'presence' || entry.art === 'availability') && !entry.ziel) continue;
    conditions.push(kontextConditionToConfig(entry));
  }
  // Was der Editor nicht kennt (tiefere Gruppen u.ä.), bleibt erhalten.
  conditions.push(...(draft.extraConditions ?? []));
  return conditions;
}

/** Eine Gerätebedingung in die gespeicherte Form (rein, testbar). */
export function stateConditionToConfig(entry: StateCondition): BausteinConfig | null {
  if (!entry.entity_id) return null;
  const base: BausteinConfig = { type: 'state', entity_id: entry.entity_id };
  // Ohne Angabe vergleicht der Hub den Zustand selbst - dann gehört das
  // Feld auch nicht in die gespeicherte Form.
  if (entry.attribute) base.attribute = entry.attribute;
  // «seit mindestens» (Punkt 595): nur mit einer echten Zahl - eine Null
  // hiesse dasselbe wie kein Feld und stünde nur im Weg.
  const minAge = Math.round(Number(entry.minAge) || 0);
  if (minAge > 0) base.min_age = minAge;
  if (entry.op === 'above') return { ...base, above: Number(entry.value) || 0 };
  if (entry.op === 'below') return { ...base, below: Number(entry.value) || 0 };
  return { ...base, equals: entry.value };
}

/** Die Auslöser eines Ablaufs, die Helligkeit messen (rein, testbar).
 *
 * «An die Helligkeit angepasst» braucht einen Melder, der Lux liefert.
 * Ein Bewegungsmelder ohne Helligkeitsfühler meldet nur an/aus – die
 * Wahl gehört dann gar nicht erst auf den Bildschirm. */
export function melderMitLux(
  draft: { triggers: { entityId: string }[] },
  entities: Entity[]
): Entity[] {
  const ids = Array.from(
    new Set(draft.triggers.map((trigger) => trigger.entityId).filter(Boolean))
  );
  return ids
    .map((id) => entities.find((entity) => entity.id === id))
    .filter(
      (entity): entity is Entity => !!entity && typeof entity.state.illumination === 'number'
    );
}

/** Der Wert, mit dem eine Nachricht «die Kamera, die ausgelöst hat»
 *  meint – derselbe wie im Hub (core/kamera.py).
 *
 * Ein Wort statt einer Kennung: Genau das ist der Punkt, damit ein
 * Ablauf für alle Kameras gilt statt für eine. */
export const KAMERA_AUSLOESER = 'trigger';

/** Was sich in einen Nachrichtentext einsetzen lässt.
 *
 * «Jemand weint im Zimmer {raum}» gilt damit für alle Kinderzimmer, wenn
 * alle Melder Auslöser desselben Ablaufs sind - vorher brauchte jedes
 * Zimmer einen eigenen Ablauf mit eigenem Text. */
export const PLATZHALTER: { key: string; label: string }[] = [
  { key: '{raum}', label: '+ Raum' },
  { key: '{gerät}', label: '+ Gerät' },
  // Punkt 251: Die Uhrzeit des Auslösens - «Bewegung um {time}» sagt
  // beim Nachlesen am Morgen, wann es wirklich war.
  { key: '{time}', label: '+ Uhrzeit' },
  // Was der Auslöser gerade meldet - «{gerät} meldet {wert}» gilt für
  // alle Melder auf einmal (core/kamera.py, fill).
  { key: '{wert}', label: '+ Wert' },
];

/**
 * Was sich aus einem Gerät in einen Nachrichtentext einsetzen lässt
 * (rein, testbar) - Punkt 251 der Werkbank.
 *
 * Der Hub ersetzt {kennung} durch den Zustand und {kennung.feld} durch
 * einen Messwert (core/platzhalter.py). Kennungen tippt niemand
 * fehlerfrei ab - deshalb baut der Editor den Platzhalter aus der
 * Geräteauswahl zusammen. Angeboten werden nur Felder, die das Gerät
 * wirklich führt: Ein Platzhalter, der wörtlich stehen bliebe, wäre
 * eine Attrappe.
 */
export function geraetePlatzhalter(
  entity?: Entity
): { key: string; label: string }[] {
  if (!entity) return [];
  return [
    { key: `{${entity.id}}`, label: 'Zustand' },
    ...measurableAttributes(entity).map(({ key, label }) => ({
      key: `{${entity.id}.${key}}`,
      label,
    })),
  ];
}

/** Die Weisstöne liegen in lib/weisston.ts - dort holt sie auch die
 *  Zeile, die einen Ablauf vorliest. Hier weitergereicht, damit der
 *  Szenen-Editor seinen Import nicht ändern muss. */
export { WEISSTOENE } from '../../lib/weisston';

/** Die angebotenen Nachlaufzeiten (Sekunden als Schlüssel).
 *
 * Sekunden statt Minuten, weil eine halbe Minute im WC eine ehrliche
 * Angabe ist – und weil der Hub ohnehin in Sekunden rechnet. */
export const NACHLAUF_STUFEN: { key: string; label: string }[] = [
  { key: '', label: 'an lassen' },
  { key: '30', label: '30 Sek.' },
  { key: '60', label: '1 Min.' },
  { key: '120', label: '2 Min.' },
  { key: '300', label: '5 Min.' },
  { key: '600', label: '10 Min.' },
  { key: '1800', label: '30 Min.' },
];

/** Eingetippte Minuten als Sekunden, wie sie gespeichert werden
 *  (rein, testbar). */
export function sekundenWert(text: string): string {
  const minuten = minutenWert(text);
  return minuten ? String(Number(minuten) * 60) : '';
}

/** Eine Nachlaufzeit, wie sie auf dem Knopf steht (rein, testbar).
 *
 * In der Schreibweise der Knöpfe daneben – «5 Min.», nicht «5 min»:
 * Zwei Schreibweisen in einer Reihe liest man als zwei verschiedene
 * Dinge. Erst über einer Stunde übernimmt dauerText, wo «90 Min.» keine
 * Antwort mehr wäre. */
export function nachlaufLabel(seconds: string | number): string {
  const wert = Math.max(0, Math.round(Number(seconds) || 0));
  if (wert === 0) return 'an lassen';
  if (wert < 60) return `${wert} Sek.`;
  if (wert % 60 === 0 && wert < 3600) return `${wert / 60} Min.`;
  return dauerText(wert / 60);
}

/** Hat dieser Schritt Licht-Feinheiten – Farbe, Weiss oder Anpassung?
 *  (rein, testbar)
 *
 * Nur dann wird daraus ein Licht-Schritt. Ein blosses «einschalten»
 * bleibt das schlichte Kommando, das es immer war. */
export function istAnschalten(command: string): boolean {
  // «umschalten» zählt mit: Wenn es einschaltet, soll es so einschalten.
  // Ein Wandtaster ist genau das - ein Knopf, und nachts bitte gedämpft
  // und warm. Brennt die Lampe, geht sie aus, und alles Weitere ist
  // dann gegenstandslos (hub: core/automation.py, _light mit `toggle`).
  return command === 'turn_on' || command === 'set_brightness' || command === 'toggle';
}

export function istLichtFein(action: {
  command: string;
  brightness?: number;
  color?: string;
  colorTemp?: number;
  adaptive?: boolean;
  nachTageszeit?: boolean;
  offAfter?: number;
}): boolean {
  // Nur beim Einschalten. Der Aktionstyp 'light' heisst beim Hub «mach
  // sie an, und zwar so» - einen Befehl trägt er gar nicht mit. Ein
  // «aus», das diesen Weg nahm, verlor sein Aus unterwegs: gespeichert
  // wurde eine Lampe, die angeht, und beim Öffnen stand der Chip wieder
  // auf «ein». Schlimmer als die Anzeige war die Wirkung - der Ablauf
  // schaltete die Lampe an, wo er sie ausschalten sollte.
  //
  // Die Feinheiten bleiben dabei im Entwurf stehen (Farbe, Nachlauf);
  // sie sind nur gegenstandslos, solange ausgeschaltet wird, und
  // kommen zurück, wenn jemand wieder auf «ein» stellt.
  if (!istAnschalten(action.command)) return false;
  return !!(
    action.adaptive ||
    action.nachTageszeit ||
    action.color ||
    action.colorTemp ||
    action.offAfter ||
    // Beim Umschalten gehört auch die blosse Helligkeit dazu: Dafür gibt
    // es keinen eigenen Chip «umschalten, gedimmt» - die Zahl steht
    // unter demselben Knopf.
    (action.command === 'toggle' && typeof action.brightness === 'number')
  );
}

/**
 * Ein Musik-Schritt in die gespeicherte Form (rein, testbar).
 *
 * Jede Tat braucht andere Felder; ein Schritt, dem das nötige fehlt,
 * ergibt gar keine Aktion. Ein halber Schritt, der beim Ablaufen
 * stillschweigend nichts tut, wäre schlimmer als einer, der im Editor
 * unfertig aussieht.
 */
export function musikSchrittZuAktion(step: StepDraft): BausteinConfig[] {
  const tat = step.musikTat;
  if (tat === 'pause_all') return [{ type: 'music', do: 'pause_all' }];
  if (tat === 'night') return [{ type: 'music', do: 'night', on: step.musikAn }];
  if (tat === 'favorite') {
    return step.musikFavorit
      ? [{ type: 'music', do: 'favorite', favorite: step.musikFavorit }]
      : [];
  }
  if (!step.musikEntityId) return [];
  if (tat === 'sleep') {
    return [
      {
        type: 'music',
        do: 'sleep',
        entity_id: step.musikEntityId,
        minutes: Number(step.musikMinuten) || 30,
      },
    ];
  }
  if (tat === 'follow') {
    return step.musikZiel
      ? [
          {
            type: 'music',
            do: 'follow',
            entity_id: step.musikEntityId,
            target: step.musikZiel,
          },
        ]
      : [];
  }
  return [
    {
      type: 'music',
      do: 'fade',
      entity_id: step.musikEntityId,
      volume: Number(step.musikLautstaerke) || 30,
    },
  ];
}

/** Einen einzelnen Schritt in die gespeicherte Form (rein, testbar).
 *
 * Ein Schritt kann mehrere Aktionen ergeben: «Gerät schalten» mit drei
 * angehakten Lampen sind drei Kommandos.
 */
export function stepToActions(step: StepDraft): BausteinConfig[] {
  if (step.kind === 'toggle_all') {
    // Ein Wandtaster, zwei Räume, ein Zustand: Der Hub entscheidet beim
    // Drücken anhand aller Geräte, ob alles an- oder ausgeht. Einzelne
    // «umschalten» ergäben aus «einer an, einer aus» das Gegenteil.
    const ids = step.commandActions
      .map((action) => action.entity_id)
      .filter((entity_id) => !!entity_id);
    return ids.length > 0 ? [{ type: 'toggle_all', entity_ids: ids }] : [];
  }
  if (step.kind === 'scene') {
    return step.sceneId ? [{ type: 'scene', scene: step.sceneId }] : [];
  }
  if (step.kind === 'hue_scene') {
    return step.hueScene ? [{ type: 'hue_scene', scene: step.hueScene }] : [];
  }
  if (step.kind === 'music') {
    return musikSchrittZuAktion(step);
  }
  if (step.kind === 'automation') {
    if (!step.automationId) return [];
    const action: BausteinConfig = { type: 'automation', automation_id: step.automationId };
    // «run» ist die Vorgabe des Hubs - ohne Feld bleibt die gespeicherte
    // Form, wie sie vor Punkt 597 war.
    if (step.automationDo !== 'run') action.do = step.automationDo;
    if (step.automationDo === 'snooze') {
      // Die Uhrzeit sticht die Minuten - wie im Hub (ruhe_bis).
      if (step.automationUntil) action.until = step.automationUntil;
      else if (Number(step.automationMinutes) > 0) {
        action.minutes = Math.round(Number(step.automationMinutes));
      }
    }
    return [action];
  }
  if (step.kind === 'if') {
    // Ohne Bedingung hiesse der Schritt beim Hub «gilt immer», ohne
    // einen Zweig, der etwas tut, wäre er eine leere Klammer - beides
    // sieht im Editor unfertig aus und ergibt darum keine Aktion.
    const zeitfenster = ifZeitfenster(step);
    const conditions = [
      ...step.ifConditions
        .map(stateConditionToConfig)
        .filter((sub): sub is BausteinConfig => sub !== null),
      ...(zeitfenster ? [zeitfenster] : []),
      ...(step.ifExtra ?? []),
    ];
    const dann = stepsToActions(step.ifThen ?? []);
    const sonst = stepsToActions(step.ifElse ?? []);
    if (conditions.length === 0 || (dann.length === 0 && sonst.length === 0)) {
      return [];
    }
    return [
      {
        type: 'if',
        conditions,
        match: step.ifMatch,
        then: dann,
        ...(sonst.length > 0 ? { else: sonst } : {}),
      },
    ];
  }
  if (step.kind === 'repeat') {
    const actions = stepsToActions(step.repeatSteps ?? []);
    if (actions.length === 0) return [];
    if (step.repeatArt === 'while') {
      const conditions = [
        ...step.repeatWhile
          .map(stateConditionToConfig)
          .filter((sub): sub is BausteinConfig => sub !== null),
        ...(step.repeatWhileExtra ?? []),
      ];
      // Ohne Bedingung liefe die Schleife stur bis zur Obergrenze - das
      // meint niemand, der «solange» gewählt hat.
      if (conditions.length === 0) return [];
      return [
        {
          type: 'repeat',
          while: conditions,
          actions,
          max: begrenzteAnzahl(step.repeatMax, 10),
        },
      ];
    }
    return [
      { type: 'repeat', count: begrenzteAnzahl(step.repeatCount, 3), actions },
    ];
  }
  if (step.kind === 'notify') {
    // Nur, was vollständig ist: Ein Knopf ohne Etikett oder ohne Ziel
    // stünde als leerer Balken unter der Nachricht.
    const knoepfe = (step.notifyKnoepfe ?? [])
      .filter(
        (knopf) =>
          knopf.label.trim() && (knopf.sceneId || (knopf.entityId && knopf.command))
      )
      .map((knopf) =>
        knopf.sceneId
          ? { label: knopf.label.trim(), scene: knopf.sceneId }
          : {
              label: knopf.label.trim(),
              entity: knopf.entityId as string,
              command: knopf.command as string,
            }
      );
    return [
      {
        type: 'notify',
        to: step.notifyTo || 'all',
        title: step.title,
        body: step.body,
        ...(step.notifyCamera ? { camera: step.notifyCamera } : {}),
        ...(step.notifyZiel ? { open: step.notifyZiel } : {}),
        ...(knoepfe.length > 0 ? { buttons: knoepfe } : {}),
        ...(step.notifyVerzoegerung > 0 ? { delay: step.notifyVerzoegerung } : {}),
        // Nur wenn gesetzt: «false» in jedem Ablauf wäre Ballast (wie bei delay).
        ...(step.notifyNurZuhause ? { home_only: true } : {}),
      },
    ];
  }
  if (step.kind === 'broadcast') {
    if (!step.broadcastText.trim()) return [];
    return [
      {
        type: 'broadcast',
        text: step.broadcastText.trim(),
        ...(step.broadcastSpeakers.length > 0
          ? { speakers: step.broadcastSpeakers }
          : {}),
      },
    ];
  }
  if (step.kind === 'presence') {
    if (!step.presenceZone) return [];
    return [
      { type: 'presence', zone: step.presenceZone, event: step.presenceEvent },
    ];
  }
  if (step.kind === 'fade') {
    if (!step.fadeEntityId) return [];
    return [
      {
        type: 'fade',
        entity_id: step.fadeEntityId,
        to: Math.max(0, Math.min(100, Number(step.fadeTo) || 0)),
        minutes: Math.max(0.1, Math.min(120, Number(step.fadeMinutes) || 10)),
      },
    ];
  }
  if (step.kind === 'delay') {
    const seconds = Number(step.seconds) || 0;
    return seconds > 0 ? [{ type: 'delay', seconds }] : [];
  }
  if (step.kind === 'wait_until') {
    if (!step.waitEntityId) return [];
    const action: BausteinConfig = {
      type: 'wait_until',
      entity_id: step.waitEntityId,
      timeout: Number(step.waitTimeout) || 300,
    };
    if (step.waitOp === 'above') action.above = Number(step.waitValue) || 0;
    else if (step.waitOp === 'below') action.below = Number(step.waitValue) || 0;
    else action.equals = step.waitValue;
    return [action];
  }
  return step.commandActions
    .filter((action) => action.entity_id)
    .map((action) => {
      // Licht mit Feinheiten bekommt den eigenen Aktionstyp: Helligkeit,
      // Farbe und Weissanteil gehen dann in einem Zug an die Lampe,
      // statt als drei Kommandos hintereinander - dazwischen sähe man
      // sie sichtbar umspringen. Ohne Feinheiten bleibt alles, wie es
      // war; ein bestehender Ablauf ändert sich durch Öffnen nicht.
      if (istLichtFein(action)) {
        const licht: BausteinConfig = { type: 'light', entity_id: action.entity_id };
        // «Umschalten, und wenn es angeht, dann so»: Der Hub prüft dann
        // erst den Zustand (core/automation.py, _light).
        if (action.command === 'toggle') licht.toggle = true;
        if (action.adaptive) licht.brightness = 'adaptive';
        else if (action.nachTageszeit) licht.brightness = 'tageszeit';
        else if (action.command === 'set_brightness') {
          licht.brightness = action.brightness ?? 50;
        } else if (action.command === 'toggle' && typeof action.brightness === 'number') {
          // Beim Umschalten ist die Helligkeit freiwillig - ohne Angabe
          // bleibt sie, wie sie war, statt bei 50 % zu landen.
          licht.brightness = action.brightness;
        }
        if (action.color) licht.color = action.color;
        else if (action.colorTemp) licht.color_temp = action.colorTemp;
        if (action.offAfter) licht.off_after = action.offAfter;
        return licht;
      }
      // Kamera und Lautsprecher kennen je einen Befehl, dessen Richtung
      // in unsichtbaren Zusatzdaten steckt («stumm» ist mute mit
      // muted: true). In der Auswahl sind es zwei Chips.
      const richtung = richtungBefehl(action.command);
      if (richtung) {
        return {
          type: 'command',
          entity_id: action.entity_id,
          command: richtung.command,
          data: richtung.data,
        };
      }
      // «Musik an» mit gewählter Playlist wird zu play_playlist – mit
      // Ziel-Box und Reihenfolge als Zusatzdaten.
      const musik = musikBefehl(action.command, {
        playlist: action.playlist,
        device: action.device,
        shuffle: action.shuffle,
      });
      if (musik) {
        return {
          type: 'command',
          entity_id: action.entity_id,
          command: musik.command,
          data: musik.data,
        };
      }
      const built: BausteinConfig = {
        type: 'command',
        entity_id: action.entity_id,
        command: action.command,
      };
      // Radio: Sendername, und die Box nur, wenn eine gewählt wurde.
      // Ohne sie spielt der Hub dort, wo zuletzt Radio lief.
      if (action.command === 'play_radio') {
        built.data = {
          station: action.station ?? '',
          ...(action.device ? { device: action.device } : {}),
        };
      }
      if (action.command === 'clean_rooms') {
        built.data = { rooms: action.rooms ?? [] };
      }
      if (action.command === 'set_position') {
        built.data = { position: action.position ?? 50 };
      }
      if (action.command === 'set_tilt') {
        built.data = { tilt: action.tilt ?? 50 };
      }
      if (action.command === 'set_brightness') {
        built.data = { brightness: action.brightness ?? 50 };
      }
      // Ohne diese drei ging der eingestellte Wert beim Speichern
      // verloren: Der Chip stand da, die Lautstärke kam nie beim Hub an.
      if (action.command === 'set_volume') {
        built.data = { volume: action.volume ?? 30 };
      }
      if (action.command === 'set_temperature') {
        built.data = { temperature: action.temperature ?? 120 };
      }
      if (action.command === 'launch_app') {
        built.data = { app: action.app ?? '' };
      }
      // Hue Sync Box: «ein» mit Eingang und Modus, oder nur eines davon.
      const sync = syncDaten(action.command, action);
      if (sync) {
        built.data = sync;
      }
      return built;
    });
}

/** Alle Schritte der Reihe nach (rein, testbar). */
export function stepsToActions(steps: StepDraft[]): BausteinConfig[] {
  return steps.flatMap(stepToActions);
}

/**
 * Gespeicherte Aktionen zurück in Schritte (rein, testbar).
 *
 * Aufeinanderfolgende Kommandos werden zu *einem* Schritt zusammengefasst –
 * so, wie sie im Editor auch angelegt wurden. Ohne das würde aus einer
 * Checkliste mit drei Lampen beim nächsten Öffnen eine Liste aus drei
 * Schritten, und die Bedienung wüchse mit jedem Speichern.
 */
export function actionsToSteps(actions: BausteinConfig[]): StepDraft[] {
  const steps: StepDraft[] = [];
  for (const action of actions ?? []) {
    const type = action.type ?? 'command';
    if (type === 'command') {
      // Gespeichert steht play_playlist, im Editor leuchtet «Musik an»
      // mit der Playlist als Beilage.
      const musik = musikSchluessel(action.command ?? '', action.data);
      const entry = {
        entity_id: action.entity_id,
        // «stumm» und «Privatsphäre ein» stehen gespeichert als mute
        // bzw. set_privacy mit einem Zusatzfeld - im Editor sind es
        // eigene Chips, sonst leuchtete beim Öffnen der falsche.
        command:
          musik?.command ??
          richtungSchluessel(action.command ?? '', action.data) ??
          action.command ??
          'turn_on',
        rooms: action.data?.rooms ?? [],
        position: action.data?.position,
        tilt: action.data?.tilt,
        brightness: action.data?.brightness,
        volume: action.data?.volume,
        temperature: action.data?.temperature,
        // Beim Hub heisst die Playlist 'name' - hier ein eigenes Feld,
        // damit sie nicht mit dem Namen des Ablaufs verwechselt wird.
        playlist: action.data?.name,
        station: action.data?.station,
        app: action.data?.app,
        device: action.data?.device,
        shuffle: musik?.shuffle,
        syncInput: action.data?.input,
        syncMode: action.data?.mode,
      };
      const last = steps[steps.length - 1];
      if (last && last.kind === 'command') {
        last.commandActions = [...last.commandActions, entry];
      } else {
        steps.push({ ...EMPTY_STEP, kind: 'command', commandActions: [entry] });
      }
    } else if (type === 'toggle_all') {
      steps.push({
        ...EMPTY_STEP,
        kind: 'toggle_all',
        commandActions: (action.entity_ids ?? []).map((entity_id: string) => ({
          entity_id,
          command: 'toggle',
          rooms: [],
        })),
      });
    } else if (type === 'light') {
      const wort = String(action.brightness ?? '');
      const adaptive = wort === 'adaptive';
      const nachTageszeit = wort === 'tageszeit';
      const entry = {
        entity_id: action.entity_id,
        command: action.toggle
          ? 'toggle'
          : adaptive || nachTageszeit || typeof action.brightness === 'number'
            ? 'set_brightness'
            : 'turn_on',
        rooms: [],
        brightness: typeof action.brightness === 'number' ? action.brightness : undefined,
        adaptive: adaptive || undefined,
        nachTageszeit: nachTageszeit || undefined,
        color: action.color ? String(action.color) : undefined,
        colorTemp: action.color_temp ? Number(action.color_temp) : undefined,
        offAfter: action.off_after ? Number(action.off_after) : undefined,
      };
      const last = steps[steps.length - 1];
      if (last && last.kind === 'command') {
        last.commandActions = [...last.commandActions, entry];
      } else {
        steps.push({ ...EMPTY_STEP, kind: 'command', commandActions: [entry] });
      }
    } else if (type === 'scene') {
      steps.push({ ...EMPTY_STEP, kind: 'scene', sceneId: action.scene ?? '' });
    } else if (type === 'hue_scene') {
      steps.push({ ...EMPTY_STEP, kind: 'hue_scene', hueScene: action.scene ?? '' });
    } else if (type === 'music') {
      steps.push({
        ...EMPTY_STEP,
        kind: 'music',
        musikTat: (action.do as MusikTat) ?? 'pause_all',
        musikFavorit: action.favorite ? String(action.favorite) : '',
        musikEntityId: action.entity_id ? String(action.entity_id) : '',
        musikMinuten: action.minutes ? String(action.minutes) : '30',
        musikLautstaerke: action.volume ? String(action.volume) : '30',
        musikAn: action.on !== false,
        musikZiel: action.target ? String(action.target) : '',
      });
    } else if (type === 'notify') {
      steps.push({
        ...EMPTY_STEP,
        kind: 'notify',
        title: action.title ?? '',
        body: action.body ?? '',
        notifyCamera: action.camera ?? '',
        notifyTo: action.to && action.to !== 'all' ? String(action.to) : '',
        notifyZiel: typeof action.open === 'string' ? action.open : '',
        notifyVerzoegerung: Number(action.delay) > 0 ? Number(action.delay) : 0,
        notifyNurZuhause: action.home_only === true,
        notifyKnoepfe: Array.isArray(action.buttons)
          ? action.buttons
              .filter((knopf: unknown) => !!knopf && typeof knopf === 'object')
              .map((roh: object) => {
                const knopf = roh as Record<string, unknown>;
                return {
                  label: typeof knopf.label === 'string' ? knopf.label : '',
                  sceneId: typeof knopf.scene === 'string' ? knopf.scene : undefined,
                  entityId: typeof knopf.entity === 'string' ? knopf.entity : undefined,
                  command:
                    typeof knopf.command === 'string' ? knopf.command : undefined,
                };
              })
          : [],
      });
    } else if (type === 'broadcast') {
      steps.push({
        ...EMPTY_STEP,
        kind: 'broadcast',
        broadcastText: action.text ?? '',
        broadcastSpeakers: Array.isArray(action.speakers) ? action.speakers : [],
      });
    } else if (type === 'presence') {
      steps.push({
        ...EMPTY_STEP,
        kind: 'presence',
        presenceZone: String(action.zone ?? ''),
        presenceEvent: String(action.event ?? 'enter') === 'leave' ? 'leave' : 'enter',
      });
    } else if (type === 'fade') {
      steps.push({
        ...EMPTY_STEP,
        kind: 'fade',
        fadeEntityId: action.entity_id ?? '',
        fadeTo: String(action.to ?? 0),
        fadeMinutes: String(action.minutes ?? 10),
      });
    } else if (type === 'if') {
      // Punkt 251: Zweige rekursiv zurück in Schritte. Bedingungen, die
      // der Editor nicht bauen kann (Zeitfenster, Gruppen), wandern nach
      // ifExtra und bleiben beim Speichern erhalten - vorher fiel ein
      // solcher Schritt beim Öffnen komplett und stumm aus dem Ablauf.
      const conditions = ((action.conditions ?? []) as BausteinConfig[]).filter(
        (sub) => !!sub && typeof sub === 'object'
      );
      // Punkt 652: Das erste schlichte «von … bis …» wird zu zwei
      // Feldern. Ein zweites bliebe unsichtbar, wenn es auch hier
      // landete - darum kommt nur das erste heraus, der Rest wandert
      // wie bisher nach ifExtra und überlebt unverändert.
      const fenster = conditions.find(schlichtesZeitfenster);
      steps.push({
        ...EMPTY_STEP,
        kind: 'if',
        ifConditions: conditions
          .filter(editierbareBedingung)
          .map(stateConditionFromConfig),
        ifVon: String(fenster?.after ?? ''),
        ifBis: String(fenster?.before ?? ''),
        ifExtra: conditions.filter(
          (sub) => !editierbareBedingung(sub) && sub !== fenster
        ),
        ifMatch: action.match === 'any' ? 'any' : 'all',
        ifThen: actionsToSteps(action.then ?? []),
        ifElse: actionsToSteps(action.else ?? []),
      });
    } else if (type === 'repeat') {
      const solange = Array.isArray(action.while)
        ? (action.while as BausteinConfig[]).filter(
            (sub) => !!sub && typeof sub === 'object'
          )
        : null;
      steps.push({
        ...EMPTY_STEP,
        kind: 'repeat',
        repeatArt: solange ? 'while' : 'count',
        repeatCount:
          action.count != null
            ? String(begrenzteAnzahl(action.count, 3))
            : EMPTY_STEP.repeatCount,
        repeatWhile: (solange ?? [])
          .filter(editierbareBedingung)
          .map(stateConditionFromConfig),
        repeatWhileExtra: (solange ?? []).filter(
          (sub) => !editierbareBedingung(sub)
        ),
        repeatMax:
          action.max != null
            ? String(begrenzteAnzahl(action.max, 10))
            : EMPTY_STEP.repeatMax,
        repeatSteps: actionsToSteps(action.actions ?? []),
      });
    } else if (type === 'delay') {
      steps.push({ ...EMPTY_STEP, kind: 'delay', seconds: String(action.seconds ?? 60) });
    } else if (type === 'automation') {
      steps.push({
        ...EMPTY_STEP,
        kind: 'automation',
        automationId: String(action.automation_id ?? action.automation ?? ''),
        automationDo: ablaufTat(action.do),
        automationMinutes:
          Number(action.minutes) > 0 ? String(action.minutes) : EMPTY_STEP.automationMinutes,
        automationUntil: action.until ? String(action.until) : '',
      });
    } else if (type === 'wait_until') {
      steps.push({
        ...EMPTY_STEP,
        kind: 'wait_until',
        waitEntityId: action.entity_id ?? '',
        waitOp: ('above' in action ? 'above' : 'below' in action ? 'below' : 'is') as Compare,
        waitValue: String(action.above ?? action.below ?? action.equals ?? 'off'),
        waitTimeout: String(action.timeout ?? 300),
      });
    }
  }
  return steps;
}

/** Lässt sich diese Gruppe im Editor bearbeiten? Nur eine Ebene aus
 *  reinen Gerätebedingungen - alles andere bleibt extraCondition. */
function editierbareGruppe(entry: BausteinConfig): boolean {
  return (
    entry.type === 'group' &&
    Array.isArray(entry.conditions) &&
    entry.conditions.length > 0 &&
    entry.conditions.every(
      (sub: BausteinConfig) => (sub?.type ?? 'state') === 'state' && sub?.entity_id
    )
  );
}

/** Kann der Editor diese einzelne Bedingung bauen? Nur reine
 *  Gerätebedingungen - dieselbe Regel wie bei den Gruppen. */
function editierbareBedingung(entry: BausteinConfig): boolean {
  return (entry?.type ?? 'state') === 'state' && !!entry?.entity_id;
}

/**
 * Ist das ein schlichtes Zeitfenster «von … bis …»? (rein, testbar)
 *
 * Punkt 652: Nur dieses eine Muster zeigt der Editor als zwei Felder.
 * Eine Zeitbedingung mit Wochentagen, Datumsspanne oder
 * Feiertagsausnahme trägt mehr, als zwei Felder fassen - sie bleibt in
 * `ifExtra` und damit unangetastet, statt beim Speichern auf «von/bis»
 * zusammenzuschrumpfen.
 */
export function schlichtesZeitfenster(entry: BausteinConfig): boolean {
  if (!entry || entry.type !== 'time') return false;
  const uebrig = Object.keys(entry).filter(
    (schluessel) => schluessel !== 'type' && schluessel !== 'after' && schluessel !== 'before'
  );
  return uebrig.length === 0 && (!!entry.after || !!entry.before);
}

/**
 * Das Zeitfenster eines «Wenn …»-Schritts als Bedingung (rein, testbar).
 *
 * Punkt 652: Nur eine Seite auszufüllen ist erlaubt und gemeint - «ab
 * 22:00» ohne Ende heisst «bis Mitternacht durch». Unsinn im Feld
 * («abends») ergibt kein Fenster, statt eine Bedingung zu speichern,
 * die der Hub nie erfüllt sieht.
 */
export function ifZeitfenster(step: StepDraft): BausteinConfig | null {
  const zeit = (roh: string): string => {
    const text = normalisiereZeit(roh);
    return /^\d{2}:\d{2}$/.test(text) ? text : '';
  };
  const von = zeit(step.ifVon ?? '');
  const bis = zeit(step.ifBis ?? '');
  if (!von && !bis) return null;
  return {
    type: 'time',
    ...(von ? { after: von } : {}),
    ...(bis ? { before: bis } : {}),
  };
}

function stateConditionFromConfig(entry: BausteinConfig): StateCondition {
  return {
    entity_id: entry.entity_id,
    op: ('above' in entry ? 'above' : 'below' in entry ? 'below' : 'is') as Compare,
    value: String(entry.above ?? entry.below ?? entry.equals ?? 'on'),
    ...(entry.attribute ? { attribute: String(entry.attribute) } : {}),
    ...(Number(entry.min_age) > 0 ? { minAge: String(entry.min_age) } : {}),
  };
}

export function toDraft(automation: Automation): Draft {
  const triggers = (automation.triggers ?? []).map(triggerFromConfig);
  const all = automation.conditions ?? [];
  // Sonnenstand und Uhrzeit haben je ein eigenes Feld; Gerätebedingungen
  // sind eine Liste.
  const condition = all.find((entry) => entry.type === 'sun' || entry.type === 'time') ?? {};
  return {
    ...EMPTY,
    id: automation.id,
    alias: automation.alias,
    triggers: triggers.length > 0 ? triggers : [{ ...EMPTY_TRIGGER }],
    conditionKind:
      condition.type === 'sun' ? 'sun' : condition.type === 'time' ? 'time' : 'none',
    conditionSun: condition.state === 'up' ? 'up' : 'down',
    conditionAfter: condition.after ?? '',
    conditionBefore: condition.before ?? '',
    conditionFrom: String(condition.from ?? ''),
    conditionTo: String(condition.to ?? ''),
    stateConditions: all
      .filter((entry) => (entry.type ?? 'state') === 'state' && entry.entity_id)
      // Beim Speichern wird das attribute-Feld mitgeschrieben, beim
      // Öffnen fiel es bisher weg: Wer einen Ablauf mit «Helligkeit
      // unter 20» erneut speicherte, verglich danach den Zustand.
      .map(stateConditionFromConfig),
    // Einfache Und/Oder-Gruppen kann der Editor jetzt selbst (Punkt 152).
    groups: all.filter(editierbareGruppe).map((entry) => ({
      match: entry.match === 'any' ? ('any' as const) : ('all' as const),
      conditions: entry.conditions.map(stateConditionFromConfig),
    })),
    // Alles, was der Editor nicht abbilden kann (tiefere Gruppen, zweite
    // Zeitfenster), unverändert mittragen – sonst löscht «Öffnen und
    // Speichern» genau die Bedingung, die jemand in der config.yaml
    // gebaut hat.
    kontextConditions: all.filter(istKontextBedingung).map(kontextConditionFromConfig),
    extraConditions: all.filter(
      (entry) =>
        entry !== condition &&
        !((entry.type ?? 'state') === 'state' && entry.entity_id) &&
        !editierbareGruppe(entry) &&
        !istKontextBedingung(entry)
    ),
    match: automation.match === 'any' ? 'any' : 'all',
    weekdays: Array.isArray(condition.weekdays) ? condition.weekdays.map(Number) : [],
    exceptHolidays: condition.except_holidays === true,
    exceptSchoolHolidays: condition.except_school_holidays === true,
    steps: withAtLeastOne(actionsToSteps(automation.actions ?? [])),
    elseSteps: actionsToSteps(automation.otherwise ?? []),
    mode: ablaufModus(automation.mode),
    cooldownMinutes: automation.cooldown
      ? String(Math.round(automation.cooldown / 60))
      : '',
    category: automation.category ?? '',
    enabled: automation.enabled !== false,
    nachtsStill: automation.quiet_night === true,
    nachtsVon: typeof automation.quiet_from === 'number' ? automation.quiet_from : null,
    nachtsBis: typeof automation.quiet_to === 'number' ? automation.quiet_to : null,
    restzeitZeigen: automation.countdown === true,
    gueltigBis: automation.valid_until ? datumAusIso(automation.valid_until) : '',
    reihenfolge: automation.order ? String(automation.order) : '',
  };
}

/** «2030-06-30» als «30.06.2030» (rein, testbar) - so, wie man ein
 *  Datum liest und tippt. Dieselbe Schreibweise wie bei den Gutscheinen;
 *  ein Ablauf-Editor, der ISO verlangt, wäre der einzige Ort in der App,
 *  an dem das Jahr vorn steht. */
export function datumAusIso(iso: string): string {
  const treffer = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso ?? ''));
  return treffer ? `${treffer[3]}.${treffer[2]}.${treffer[1]}` : '';
}

/** «30.6.2030» oder «30.06.30» zurück nach «2030-06-30» (rein, testbar).
 *  Unlesbares wird null - dann fragt der Editor nach, statt still
 *  «unbefristet» zu speichern und den Ablauf für immer laufen zu lassen. */
export function datumNachIso(text: string): string | null {
  const roh = String(text ?? '').trim();
  if (!roh) return null;
  const treffer = /^(\d{1,2})\.(\d{1,2})\.(\d{2}|\d{4})$/.exec(roh);
  if (!treffer) return /^\d{4}-\d{2}-\d{2}$/.test(roh) ? roh : null;
  const jahr = treffer[3].length === 2 ? `20${treffer[3]}` : treffer[3];
  const iso = `${jahr}-${treffer[2].padStart(2, '0')}-${treffer[1].padStart(2, '0')}`;
  const [j, m, t] = iso.split('-').map(Number);
  const d = new Date(Date.UTC(j, m - 1, t));
  const echt =
    d.getUTCFullYear() === j && d.getUTCMonth() === m - 1 && d.getUTCDate() === t;
  return echt ? iso : null;
}

/** Ein Ablauf ohne einen einzigen Schritt wäre im Editor eine leere Seite. */
export function withAtLeastOne(steps: StepDraft[]): StepDraft[] {
  return steps.length > 0 ? steps : [{ ...EMPTY_STEP }];
}

/**
 * Eine echte Kopie eines Schritts (rein, testbar).
 *
 * Die flache Kopie von früher reichte, solange ein Schritt höchstens
 * Listen aus Werten trug. Ein «Wenn …»- oder «Wiederholen»-Schritt
 * trägt ganze Unterlisten aus Schritten - flach kopiert teilte sich die
 * Kopie die Zweige mit dem Original, und wer die Kopie umbaute, baute
 * unbemerkt beide um.
 */
export function kopieSchritt(step: StepDraft): StepDraft {
  return {
    ...step,
    commandActions: step.commandActions.map((entry) => ({ ...entry })),
    broadcastSpeakers: [...step.broadcastSpeakers],
    notifyKnoepfe: (step.notifyKnoepfe ?? []).map((knopf) => ({ ...knopf })),
    ifConditions: (step.ifConditions ?? []).map((entry) => ({ ...entry })),
    ifExtra: [...(step.ifExtra ?? [])],
    ifThen: (step.ifThen ?? []).map(kopieSchritt),
    ifElse: (step.ifElse ?? []).map(kopieSchritt),
    repeatWhile: (step.repeatWhile ?? []).map((entry) => ({ ...entry })),
    repeatWhileExtra: [...(step.repeatWhileExtra ?? [])],
    repeatSteps: (step.repeatSteps ?? []).map(kopieSchritt),
  };
}

/** Wie das Licht in der Listenzeile steht (rein, testbar).
 *
 * Mit dem Nachlauf, wenn es einen gibt: «Licht an» allein lässt die
 * Frage offen, wann es wieder ausgeht. */
export function lichtKurz(action: BausteinConfig): string {
  const wort = String(action.brightness ?? '');
  const wie =
    wort === 'adaptive'
      ? 'nach Raumhelligkeit'
      : wort === 'tageszeit'
        ? 'nach Tageszeit'
        : action.brightness != null
          ? `${action.brightness} %`
          : 'an';
  return action.off_after ? `${wie}, ${nachlaufLabel(action.off_after)}` : wie;
}

export function describe(automation: Automation, entities: Entity[] = []): string {
  const trigger = automation.triggers[0];
  // Der Name statt der Kennung: «geofence.anyone_home → off» ist keine
  // Auskunft, sondern eine Aufgabe. Und wo es einen ganzen Satz dafür
  // gibt - Ort und Anwesenheit -, steht der Satz.
  const wer = nameVon(entities, trigger?.entity_id);
  const action = automation.actions.find((entry) => entry.type !== 'delay');
  const wenn = !trigger
    ? 'ohne Auslöser'
    : trigger.type === 'time'
      ? `täglich um ${trigger.at}`
      : trigger.type === 'sun'
        ? `bei ${trigger.event === 'sunrise' ? 'Sonnenaufgang' : 'Sonnenuntergang'}${
            trigger.offset ? ` ${trigger.offset > 0 ? '+' : ''}${trigger.offset} min` : ''
          }`
        : trigger.type === 'interval'
          ? `alle ${trigger.seconds} s`
          : trigger.type === 'availability'
            ? `wenn ${wer} ${trigger.to === true ? 'wiederkommt' : 'verstummt'}`
            : // Die neuen Auslöser (Punkt 252) - als Satz, nicht als Kennung.
            trigger.type === 'presence'
              ? `wenn ${presenceSatz(trigger.person, trigger.event, trigger.zone)}`
              : trigger.type === 'weather_warning'
                ? `wenn ${wetterwarnungSatz(trigger.min_severity)}`
            : istOrtsmelder(trigger.entity_id)
              ? `wenn ${ortsSatz(wer, trigger)}`
              : String(trigger.entity_id ?? '') === SAMMEL_ANWESENHEIT
                ? `wenn ${anwesenheitSatz(trigger.to)}`
                : `wenn ${wer}${
                    trigger.attribute ? `.${trigger.attribute}` : ''
                  } → ${trigger.to ?? 'sich ändert'}`;
  const dann = !action
    ? 'ohne Aktion'
    : // Kontrollfluss (Punkt 251): kurz sagen, DASS verzweigt oder
    // wiederholt wird - die Zweige selbst liest man im Editor-Satz.
    action.type === 'if'
      ? wennKurz(action)
      : action.type === 'repeat'
        ? wiederholenKurz(action)
    : action.type === 'toggle_all'
      ? `${(action.entity_ids ?? []).length} Geräte gemeinsam umschalten`
      : action.type === 'light'
      ? `${nameVon(entities, action.entity_id)}: Licht ${lichtKurz(action)}`
      : action.type === 'scene'
        ? `Szene ${action.scene}`
        : action.type === 'notify'
          ? 'Nachricht senden'
          : action.command === 'clean_rooms'
            ? `${nameVon(entities, action.entity_id)}: ${
                action.data?.rooms?.length ?? 0
              } Räume saugen`
            : `${nameVon(entities, action.entity_id)} ${befehlWort(
                action.command,
                entities.find((entity) => entity.id === action.entity_id)
              )}`;
  const mehr = automation.triggers.length > 1 ? ` (+${automation.triggers.length - 1})` : '';
  // Wie viele Schritte noch folgen – seit ein Ablauf mehrere Arten mischen
  // kann, sagt die erste Aktion allein zu wenig.
  const weitere = Math.max(0, (automation.actions?.length ?? 0) - 1);
  const rest = weitere > 0 ? ` +${weitere}` : '';
  const wartet = (automation.actions ?? []).some(
    (entry) => entry.type === 'delay' || entry.type === 'wait_until'
  )
    ? ' ⏱'
    : '';
  const sonst = (automation.otherwise?.length ?? 0) > 0 ? ' · mit sonst-Zweig' : '';
  return `${wenn}${mehr} → ${dann}${rest}${wartet}${sonst}`;
}


// ── Ist der Entwurf fertig? ──────────────────────────────────────────────
//
// Bisher liess sich jeder Entwurf speichern. Wer «Neuer Ablauf» tippte
// und irgendwo hängenblieb, bekam auf «Speichern» ein «Ohne Namen»
// angelegt, das nichts tat - und merkte es erst, wenn es abends nicht
// schaltete. Der Editor wusste die ganze Zeit, was fehlt; er sagte es
// nur nicht.

/** Auslöser, die ein Gerät brauchen – die anderen hängen an der Uhr. */
const AUSLOESER_MIT_GERAET: readonly TriggerKind[] = [
  'state',
  'threshold',
  'availability',
  'geofence',
];

/**
 * Was am Entwurf noch fehlt (rein, testbar).
 *
 * Eine Liste von Sätzen, nicht ein Wahrheitswert: «Speichern geht
 * nicht» hilft niemandem, «Auslöser 1: kein Gerät gewählt» schon. Die
 * Reihenfolge ist die des Formulars, damit man von oben nach unten
 * abarbeiten kann.
 */
// ── Der geführte Weg für einen neuen Ablauf ─────────────────────────────
//
// Gemeldet: «Einen Ablauf erstellen oder bearbeiten ist eine
// Katastrophe. Unübersichtlich, nicht intuitiv, verwirrend.»
//
// Für einen *bestehenden* Ablauf ist die Übersicht die Antwort: alles
// auf einem Bildschirm, jeder Abschnitt zugeklappt mit seinem Stand.
// Für einen *neuen* ist sie es nicht - dort steht man vor fünf leeren
// Abschnitten und weiss nicht, wo man anfängt. Deshalb fragt der
// Assistent nacheinander: erst wann, dann was, dann wie er heissen
// soll.
//
// Er ist kein zweiter Editor, sondern derselbe mit einem Fenster davor:
// Es sind dieselben Abschnitte, nur zeigt er jeweils einen. Zwei
// Oberflächen, die dasselbe bauen, laufen sonst auseinander - das ist
// der Fehler, den diese Datei an anderer Stelle schon einmal gekostet
// hat.

/** Die Überschriften der drei Schritte - eine Frage je Schritt. */
export const ASSISTENT_SCHRITTE = [
  'Wann soll es losgehen?',
  'Was soll dann passieren?',
  'Passt das so?',
];

/**
 * Fängt dieser Entwurf bei null an? (rein, testbar)
 *
 * Nur dann führt der Assistent. Ein bestehender Ablauf und eine
 * vorbefüllte Vorlage öffnen direkt die Übersicht: Wer eine Kleinigkeit
 * ändern will, soll sich nicht durch drei Schritte klicken.
 */
export function assistentNoetig(draft: Draft): boolean {
  if (draft.id || draft.templateId) return false;
  const wenn = wasFehlt(draft).some(
    (zeile) => zeile.startsWith('Wenn') || zeile.startsWith('Auslöser')
  );
  const dann = stepsToActions(draft.steps).length === 0;
  return wenn && dann;
}

/** Was im «Wenn» noch fehlt (rein, testbar). */
export function wennFehlt(draft: Draft): string[] {
  return wasFehlt(draft).filter(
    (zeile) => zeile.startsWith('Wenn') || zeile.startsWith('Auslöser')
  );
}

/** Und was im «Dann» (rein, testbar). */
export function dannFehlt(draft: Draft): string[] {
  return wasFehlt(draft).filter((zeile) => zeile.startsWith('Dann'));
}

export function wasFehlt(draft: Draft): string[] {
  const fehlt: string[] = [];

  // Jede Zeile nennt erst den Abschnitt, dann was dort zu tun ist -
  // sonst liest man «kein Gerät gewählt» und weiss nicht, in welchem
  // der beiden Abschnitte eines fehlt.
  draft.triggers.forEach((trigger, index) => {
    const wo = draft.triggers.length > 1 ? `Auslöser ${index + 1}` : 'Wenn';
    if (AUSLOESER_MIT_GERAET.includes(trigger.kind) && !trigger.entityId) {
      fehlt.push(`${wo}: ein Gerät wählen`);
    }
    if (trigger.kind === 'time' && !String(trigger.at ?? '').trim()) {
      fehlt.push(`${wo}: eine Uhrzeit eintragen`);
    }
    // Der Anwesenheits-Auslöser braucht kein Gerät, aber eine Person -
    // ohne sie horchte er auf niemanden.
    if (trigger.kind === 'presence' && !trigger.presencePerson) {
      fehlt.push(`${wo}: eine Person wählen`);
    }
  });

  // Nicht die Schritte zählen, sondern was aus ihnen wird: Ein Schritt
  // «Gerät schalten» ohne angekreuztes Gerät sieht im Formular aus wie
  // einer und ergibt beim Speichern nichts. Genau daran ist die alte
  // Meldung «einen Schritt, der etwas tut» gescheitert: Wer den Schritt
  // vor sich sah, verstand sie nicht - es fehlte ja keiner, ihm fehlte
  // etwas. Deshalb steht jetzt am Schritt, was ihm fehlt.
  if (stepsToActions(draft.steps).length === 0) {
    if (draft.steps.length === 0) {
      fehlt.push('Dann: einen Schritt, der etwas tut');
    } else {
      draft.steps.forEach((step, index) => {
        const grund = schrittFehlt(step);
        if (grund === null) return;
        const wo =
          draft.steps.length > 1
            ? `Dann, Schritt ${index + 1} («${SCHRITT_WORT[step.kind]}»)`
            : `Dann («${SCHRITT_WORT[step.kind]}»)`;
        fehlt.push(`${wo}: ${grund}`);
      });
    }
  }

  return fehlt;
}

/** Das Wort auf dem Chip des Schritts – damit die Fehlzeile denselben
 *  Namen trägt wie das Formular (editor.tsx). */
const SCHRITT_WORT: Record<StepKind, string> = {
  command: 'Gerät schalten',
  toggle_all: 'Gemeinsam umschalten',
  scene: 'Szene',
  hue_scene: 'Hue-Szene',
  notify: 'Nachricht',
  broadcast: 'Durchsage',
  presence: 'Anwesenheit melden',
  delay: 'Warten',
  wait_until: 'Warten bis',
  fade: 'Dimmen',
  music: 'Musik',
  if: 'Wenn …',
  repeat: 'Wiederholen',
  automation: 'Ablauf starten',
};

/**
 * Was diesem Schritt fehlt – oder null, wenn er etwas ergibt (rein, testbar).
 *
 * Die Sätze nennen den Handgriff, nicht den Zustand: «ein Gerät
 * ankreuzen» sagt, wohin die Hand muss.
 */
export function schrittFehlt(step: StepDraft): string | null {
  if (stepToActions(step).length > 0) return null;
  switch (step.kind) {
    case 'command':
      return 'ein Gerät ankreuzen';
    case 'toggle_all':
      return 'Geräte ankreuzen';
    case 'scene':
      return 'eine Szene wählen';
    case 'hue_scene':
      return 'eine Lichtszene wählen';
    case 'broadcast':
      return 'einen Text eintragen';
    case 'presence':
      return 'eine Person wählen';
    case 'fade':
      return 'ein Gerät wählen';
    case 'delay':
      return 'eine Wartezeit eintragen';
    case 'wait_until':
      return 'ein Gerät wählen';
    case 'music':
      return 'wählen, was laufen soll';
    case 'if':
      // Erst die Bedingung, dann die Zweige - in der Reihenfolge, in
      // der das Formular sie zeigt.
      if (
        step.ifConditions.length +
          (step.ifExtra?.length ?? 0) +
          (ifZeitfenster(step) ? 1 : 0) ===
        0
      ) {
        return 'eine Bedingung anlegen';
      }
      return 'im Dann- oder Sonst-Zweig einen Schritt anlegen, der etwas tut';
    case 'repeat':
      if (
        step.repeatArt === 'while' &&
        step.repeatWhile.length + (step.repeatWhileExtra?.length ?? 0) === 0
      ) {
        return 'eine Solange-Bedingung anlegen';
      }
      return 'einen Schritt zum Wiederholen anlegen, der etwas tut';
    default:
      return 'ausfüllen';
  }
}

/**
 * Lässt sich der Entwurf speichern? (rein, testbar)
 *
 * Der Name gehört ausdrücklich *nicht* dazu. Ein namenloser Ablauf
 * schaltet trotzdem richtig, und einen Entwurf am fehlenden Namen
 * scheitern zu lassen, wäre Schikane - der Hub trägt «Ohne Namen» ein
 * und man benennt ihn später um.
 */
export function istSpeicherbar(draft: Draft): boolean {
  return wasFehlt(draft).length === 0;
}

/**
 * Was in der zugeklappten Bedingung steht (rein, testbar).
 *
 * Leer heisst «nichts eingestellt» – und die Klappe bleibt zu. Ein
 * Ablauf ohne Bedingung ist der Normalfall; die halbe Seite Formular
 * dafür offenzuhalten kostet jeden, der bloss ein Licht schalten will,
 * zwei Bildschirme Scrollen.
 */
export function bedingungStand(draft: Draft): string {
  const teile: string[] = [];
  if (draft.conditionKind === 'sun') {
    teile.push(draft.conditionSun === 'up' ? 'nur wenn hell' : 'nur wenn dunkel');
  } else if (draft.conditionKind === 'time') {
    teile.push('Zeitfenster');
  }
  const geraete = draft.stateConditions.length;
  if (geraete > 0) {
    teile.push(geraete === 1 ? '1 Gerät' : `${geraete} Geräte`);
  }
  if (draft.groups.length > 0) {
    teile.push(
      draft.groups.length === 1 ? '1 Gruppe' : `${draft.groups.length} Gruppen`
    );
  }
  if (draft.weekdays.length > 0) teile.push('Wochentage');
  if (draft.conditionFrom || draft.conditionTo) teile.push('Jahreszeit');
  if (draft.exceptHolidays) teile.push('ohne Feiertage');
  if (draft.exceptSchoolHolidays) teile.push('ohne Schulferien');
  if (draft.extraConditions.length > 0) teile.push('aus der Konfiguration');
  return teile.join(' · ');
}

/** Was in der zugeklappten «Kategorie und Zustand» steht (rein, testbar). */
export function angabenStand(draft: Draft): string {
  const teile: string[] = [];
  const kategorie = draft.category.trim();
  if (kategorie) teile.push(kategorie);
  // «läuft» ist der Normalfall und steht deshalb nicht da - nur das
  // Abweichende verdient eine Zeile im zugeklappten Kopf.
  if (!draft.enabled) teile.push('aus');
  return teile.join(' · ');
}

/** Was im zugeklappten «sonst» steht (rein, testbar). */
/**
 * Was im «Wenn» steht, in einer Zeile (rein, testbar).
 *
 * Zugeklappt steht das im Kopf des Abschnitts. Ohne diese Zeile hiesse
 * Zuklappen «verstecken» - und dann macht man es beim Bearbeiten sofort
 * wieder auf, womit nichts gewonnen wäre.
 */
export function wennStand(draft: Draft, entities: Entity[]): string {
  const namen = draft.triggers
    .map((trigger) => {
      // Wo ein Gerät dranhängt, ist sein Name die bessere Auskunft als
      // die Art: «Bewegung Flur» sagt mehr als «Gerät wechselt».
      const entity = entities.find((eintrag) => eintrag.id === trigger.entityId);
      if (entity) return entity.name;
      // Ein Auslöser, der ein Gerät bräuchte und keines hat, ist noch
      // nichts - «Gerät wechselt» im Kopf zu behaupten wäre falsch, und
      // beim leeren neuen Ablauf stünde es sofort da.
      if (AUSLOESER_MIT_GERAET.includes(trigger.kind)) return '';
      return TRIGGER_WORT[trigger.kind] || '';
    })
    .filter(Boolean);
  if (namen.length === 0) return '';
  if (namen.length <= 2) return namen.join(' oder ');
  return `${namen.length} Auslöser`;
}

/** Und dasselbe fürs «Dann» (rein, testbar). */
export function dannStand(draft: Draft, entities: Entity[]): string {
  // Was dabei herauskommt zählt, nicht wie viele Schritte dastehen: Ein
  // Schritt «Gerät schalten» ohne angekreuztes Gerät sieht im Formular
  // aus wie einer und tut nichts. «1 Schritt» im Kopf eines leeren
  // neuen Ablaufs wäre eine Behauptung.
  if (stepsToActions(draft.steps).length === 0) return '';
  const anzahl = draft.steps.length;
  if (anzahl === 0) return '';
  const erstesGeraet = draft.steps
    .flatMap((step) => step.commandActions ?? [])
    .map((aktion) => entities.find((eintrag) => eintrag.id === aktion.entity_id)?.name)
    .find(Boolean);
  if (anzahl === 1 && erstesGeraet) return erstesGeraet;
  return anzahl === 1 ? '1 Schritt' : `${anzahl} Schritte`;
}

/** Und für die Feineinstellungen (rein, testbar). */
export function feinStand(draft: Draft): string {
  const teile: string[] = [];
  if (draft.cooldownMinutes) teile.push(minutenLabel(draft.cooldownMinutes));
  if (draft.gueltigBis) teile.push(`bis ${draft.gueltigBis}`);
  if (draft.reihenfolge && draft.reihenfolge !== '0') {
    teile.push(`Reihenfolge ${draft.reihenfolge}`);
  }
  return teile.join(' · ');
}

export function sonstStand(draft: Draft): string {
  const anzahl = draft.elseSteps.length;
  if (anzahl === 0) return '';
  return anzahl === 1 ? '1 Schritt' : `${anzahl} Schritte`;
}

/**
 * Ein Namensvorschlag aus dem, was der Ablauf tut (rein, testbar).
 *
 * Wer den Namen leer liess, fand in der Liste «Ohne Namen» – und bei
 * zweien davon weiss niemand mehr, welcher welcher ist. Der Vorschlag
 * steht als Platzhalter im Feld und wird beim Speichern genommen, wenn
 * nichts eingetippt wurde: «Licht Wohnzimmer bei Bewegung Flur» sagt
 * mehr als jeder Zähler.
 *
 * Leer, solange der Entwurf keine zwei Enden hat – dann bleibt es beim
 * «Ohne Namen», und das ist ehrlich.
 */
export function namensVorschlag(draft: Draft, entities: Entity[]): string {
  const name = (id: string) =>
    entities.find((entity) => entity.id === id)?.name ?? '';

  const trigger = draft.triggers[0];
  if (!trigger) return '';
  let wenn = '';
  if (trigger.kind === 'time') {
    wenn = String(trigger.at ?? '').trim() ? `um ${trigger.at}` : '';
  } else if (trigger.kind === 'sun') {
    wenn = trigger.sunEvent === 'sunrise' ? 'bei Sonnenaufgang' : 'bei Sonnenuntergang';
  } else if (trigger.kind === 'interval') {
    wenn = 'regelmässig';
  } else if (trigger.kind === 'calendar') {
    wenn = 'bei einem Termin';
  } else if (trigger.kind === 'presence') {
    // «Nachricht bei der Ankunft von Livia» - der Satzbau der übrigen
    // Vorschläge, nicht der des Editor-Satzes.
    wenn = trigger.presencePerson
      ? `${
          trigger.presenceEvent === 'leaves'
            ? 'beim Weggehen von'
            : 'bei der Ankunft von'
        } ${personWort(trigger.presencePerson)}`
      : '';
  } else if (trigger.kind === 'weather_warning') {
    wenn = 'bei Wetterwarnung';
  } else {
    const geraet = name(trigger.entityId);
    wenn = geraet ? `bei ${geraet}` : '';
  }
  if (!wenn) return '';

  const schritt = draft.steps[0];
  if (!schritt) return '';
  let dann = '';
  if (schritt.kind === 'command') {
    dann = name(schritt.commandActions[0]?.entity_id ?? '');
  } else if (schritt.kind === 'broadcast') {
    dann = 'Durchsage';
  } else if (schritt.kind === 'presence') {
    dann = 'Anwesenheit';
  } else if (schritt.kind === 'notify') {
    dann = 'Nachricht';
  } else if (schritt.kind === 'scene' || schritt.kind === 'hue_scene') {
    // Der Szenenname steht nicht in den Entitäten - hier genügt das
    // Wort, den Rest liest man im Ablauf selbst.
    dann = 'Szene';
  }
  if (!dann) return '';

  return `${dann} ${wenn}`;
}

// ── Wohin ein Tipp auf die Nachricht führt ────────────────────────────────
//
// Gespeichert wird eine Zeichenkette ('raum:Küche'), bedient wird sie in
// zwei Teilen: erst die Art, dann der Wert. Diese beiden Funktionen
// halten das auseinander, damit der Editor nicht mit Doppelpunkten
// hantieren muss.

/** Welche Art von Ziel ist das? (rein, testbar) */
export function zielArt(ziel: string): string {
  if (!ziel) return '';
  const [art] = ziel.split(':');
  return art;
}

/** Der Wert dahinter – Raumname, Kennung, Kachel (rein, testbar). */
export function zielWert(ziel: string): string {
  const index = ziel.indexOf(':');
  return index < 0 ? '' : ziel.slice(index + 1);
}

/**
 * Die Art wechseln und den Wert dabei behalten, wo er passt (rein).
 *
 * Wer von «Raum» auf «Gerät» wechselt, meint nicht den Raum als
 * Kennung - der Wert fällt weg. Wer dieselbe Art nochmal wählt, behält
 * ihn: Sonst verliert ein Fehlgriff die halbe Eingabe.
 */
export function zielMitArt(ziel: string, art: string): string {
  if (!art) return '';
  if (zielArt(ziel) === art) return ziel;
  // Arten ohne Wert stehen für sich allein.
  return ['start', 'sorgen', 'timer', 'offen', 'batterien', 'klingel'].includes(art)
    ? art
    : `${art}:`;
}
