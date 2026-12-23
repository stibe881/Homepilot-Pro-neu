import { Ionicons } from '@expo/vector-icons';
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Linking,
  Modal,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
  useWindowDimensions,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { LinearGradient } from 'expo-linear-gradient';

import AsyncStorage from '@react-native-async-storage/async-storage';

import { CommandData, Entity, HubSettings } from '../api/types';
import { begruessung } from '../lib/begruessung';
import { useBlaetter } from './dashboard/blaetter';
import { lesen as dichteLesen, masse } from '../lib/dichte';
import {
  SCHLUESSEL as WIEDERAUFNAHME,
  aufmachen,
  merkbar,
} from '../lib/wiederaufnahme';
import {
  ADMIN_PUNKTE,
  Bereich,
  gruppeVon,
  siehtBereich,
} from '../lib/einstellungsmenue';
import { alarmPlakette, brandPlakette } from '../lib/einstellungsgruppen';
import { DraggableList } from '../components/DraggableList';
import { CellLayout, DragCell, reorderByDrop } from '../components/DragGrid';
import { EntityCard } from '../components/EntityCard';
import { skyFromIcon } from '../components/CoverVisual';
import { HistoryChart } from '../components/HistoryChart';
import { OpenDoors } from '../components/OpenDoors';
import { RunningAppliances } from '../components/RunningAppliances';
import { SECTION_LABEL, Rail, Section, sichtbareBereiche } from '../components/Rail';
import { nachbar, nachbarBereich } from '../lib/bereiche';
import { useBereichWischen } from '../hooks/useBereichWischen';
import { Posteingang } from '../components/Posteingang';
import { ungelesen } from '../lib/posteingang';
import { persoenlichSetzen, persoenlichWert } from '../lib/persoenlich';
import { AllOff } from '../components/AllOff';
import { BesuchScreen } from './BesuchScreen';
import { BabysitterStand, modusZeile } from '../lib/babysitter';
import { Leerzustand } from '../components/Leerzustand';
import { SorgenBlatt } from '../components/SorgenBlatt';
import { DeviceHealth } from '../components/DeviceHealth';
import { RoomTabs } from '../components/RoomTabs';
import { RoomCard } from '../components/RoomCard';
import { Raumbild } from '../components/Raumbild';
import { HintergrundBild } from '../components/HintergrundBild';
import { Hintergrundwahl } from '../components/Hintergrundwahl';
import { hintergrundUrl, standAusAntwort, zeigtHintergrund } from '../lib/hintergrundbild';
import {
  klimaGeraeteImRaum,
  raumSchleier,
  raumTon,
  raumaktionen,
  waehlbareGeraete,
} from '../lib/raumkarte';
import { SceneRow } from '../components/SceneRow';
import { GlobalSearch } from '../components/GlobalSearch';
import { Grundriss } from '../components/Grundriss';
import { LiveTuerSchalter } from '../components/LiveTuerSchalter';
import { PushPrefs } from '../components/PushPrefs';
import { ActivityCard, MediaPanel, SidePanel } from '../components/SidePanel';
import { useMusikwahl } from '../hooks/useMusikwahl';
import { Meldungsband } from '../components/Toast';
import { TopStrip, appleMapsRoute } from '../components/TopStrip';
import { useHub } from '../hooks/useHub';
import { Knopfdruck, Tap, useNotificationTap } from '../hooks/useNotificationTap';
import { usePrefs } from '../hooks/usePrefs';
import { useLiveAktivitaet } from '../hooks/useLiveAktivitaet';
import { useWatchSync } from '../hooks/useWatchSync';
import { useTuerKnopf } from '../hooks/useTuerKnopf';
import { usePushRegistration } from '../hooks/usePushRegistration';
import { breakpoints, space, type, useColors, useTyp } from '../theme';
import {
  KAMERA_MINDEST,
  breiteFuer,
  doppeltBreit,
  hoechstSpalten,
  kachelBreite,
  raumSpalten,
  spalten,
} from '../lib/raster';
import { warnungSchonOben } from '../lib/warnzeile';
import { EinkaufZeile, eintragen, mengeUndName } from '../lib/einkauf';
import { einkaufText } from '../lib/batterien';
import { uhr } from '../lib/format';
import {
  klingelAktionen,
  klingelBild,
  klingeltGerade,
  vollbildZeigen,
} from '../lib/klingel';
import {
  deviceKindLabel,
  istMusikbox,
  musikboxenImRaum,
  pickPlayer,
} from '../lib/geraeteart';
import { bewegungImRaum, bewegungsSignal } from '../lib/bewegung';
import { rueckangebot } from '../lib/rueckgriff';
import { oberstes } from '../lib/blattstapel';
import { darfZurueck, rueckkehrWechsel } from '../lib/rueckkehr';
import { gemerkteAktion, menuLabel } from '../lib/doppeltipp';
import { leerbild } from '../lib/leerzustand';
import { reihenfolge as nutzungsReihenfolge } from '../lib/raumnutzung';
import { sorgen, sorgenSatz } from '../lib/sorgen';
import { raumSzenen, szeneGeraet, szenenFuerKachel } from '../lib/szenen';
import {
  GeraeteFilter,
  GeraeteSortierung,
  SORTIERUNGEN,
  passtFilter,
  sortiereGeraete,
  sortierungsWort,
} from '../lib/geraetefilter';
import { tasterBelegung, verweisText, verweiseAuf } from '../lib/verweise';
import { pausenSatz } from '../lib/verbindungsstand';
import {
  alphabetisch,
  imRaum,
  istKueche,
  raeumeSortiert,
  raeumeVon,
  raumFakten,
  raumKategorien,
  raumKlima,
  raumLeuchtet,
  raumMesswerte,
  raumSymbol,
} from '../lib/raum';
import { Person } from '../lib/ortung';
import { FAVORITEN, raumGruppen } from '../lib/raumgruppen';
import { verlangtPin } from '../lib/alarmpin';
import {
  OffenesModul,
  istGesperrt,
  istPersoenlich,
  offeneModule,
} from '../lib/bereichsriegel';
import { schleier } from '../lib/nachtabsenkung';
import { Einrichtungshilfe } from '../components/Einrichtungshilfe';
import { GeraeteHolen } from '../components/GeraeteHolen';
import { Geraeteliste } from '../components/Geraeteliste';
import { EinstellungsKopf } from '../components/einstellungen/Kopf';
import { EinstellungsUebersicht } from '../components/einstellungen/Uebersicht';
import { Wechselblatt } from '../components/einstellungen/Wechselblatt';
import { Kamerawand } from '../components/Kamerawand';
import { HausRueckblick } from './HausRueckblick';
import { nachBewegung } from '../lib/kameraordnung';
import { jetzigerAbschnitt, lohntSich } from '../lib/tageszeit';
import { HubFehler, hubClient, onHubFehler } from '../api/client';
import { Auffangnetz } from '../components/Auffangnetz';
import { Abschnitt } from '../components/Abschnitt';
import { BesuchKarte } from '../components/BesuchKarte';
import { GaesteWlanKarte } from '../components/GaesteWlan';
import { Auftritt } from '../components/Auftritt';
import { AutomationsScreen } from './AutomationsScreen';
import { BereichRiegel } from '../components/BereichRiegel';
import { BeamerScreen } from './BeamerScreen';
import { Haus3dScreen } from './Haus3dScreen';
import { Haus3dBleibt } from './dashboard/Haus3dBleibt';
import { reiterOrdnungMerken } from '../lib/reiterordnung';
import {
  hausAusweg,
  hausGibtEs,
  hausHeimat,
  hausImRahmen,
  hausOrt,
  hausStartAngebot,
} from '../lib/haus3d';
import { FamilyScreen } from './FamilyScreen';
import { OverviewScreen } from './OverviewScreen';
import { SettingsScreen } from './SettingsScreen';
import { VerbindungenScreen } from './VerbindungenScreen';
import { AlarmScreen } from './AlarmScreen';
import { BrandScreen } from './BrandScreen';
import { EnergyScreen } from './EnergyScreen';
import { SpeakersScreen } from './SpeakersScreen';
import { DiagnoseScreen } from './DiagnoseScreen';
import { SystemScreen } from './SystemScreen';
import { EntityHistory } from '../components/EntityHistory';
import { MusikBlatt } from '../components/MusikBlatt';
import { TvRemote } from '../components/TvRemote';
import { appsOf } from '../components/TvApps';
import { Musikzentrale } from '../components/Musikzentrale';
import { ClimateOverview } from '../components/ClimateOverview';
import { KidsView } from '../components/KidsView';
import { KitchenTimer } from '../components/KitchenTimer';
import { WhatsNew } from '../components/WhatsNew';
import { Einfuehrung } from '../components/Einfuehrung';
import { Hilfeblatt } from '../components/Hilfeblatt';
import { Seitenhilfe } from '../components/Seitenhilfe';
import { alsGezeigtVermerken, hilfeFuer, hilfeGehtVonSelbstAuf } from '../lib/seitenhilfe';
import { LightGroups } from '../components/LightGroups';
import { DeviceTools } from '../components/DeviceTools';
import { SceneSuggestion } from '../components/SceneSuggestion';
import { SzeneAufnehmen } from '../components/SzeneAufnehmen';
import { PersonenScreen } from './PersonenScreen';
import { UsersScreen } from './UsersScreen';
import { confirm as confirmBiometrie, needsCheck } from '../lib/biometrie';
import { type HeimgrussStand } from '../lib/heimgruss';
import { mayOpenDirectly } from '../lib/tuerbestaetigung';
import { BioLock } from '../components/BioLock';
import { KontoBlatt } from '../components/KontoBlatt';
import { TuerRueckfrage } from '../components/TuerRueckfrage';
import { Widgets } from '../components/Widgets';
import { syncAuto } from '../lib/autoablage';
import { Ablage, syncWidget } from '../lib/widget';
import { hoereAufSchnellaktionen, setzeSchnellaktionen } from '../lib/schnellaktionen';
import { Ziel, knoepfeAus, sitzungsPfad, zielAus } from '../lib/pushziel';
import { PushBlatt } from '../components/PushBlatt';
import { Erinnerungsblatt } from '../components/Erinnerungsblatt';
import { fristSatz } from '../lib/erinnerungsfrist';
import { favoritenVon, zuUebernehmen } from '../lib/favoriten';
import { fernbedienungsSzenen } from '../lib/fernbedienungsszenen';
import { altesUebernehmen } from '../lib/hausprefs';
import {
  mitDirekt,
  knoepfeVollstaendig,
  resolveButtons,
  standardDirekt,
  widgetCommand,
} from '../lib/widgetButtons';
import { mitStil } from '../lib/widgetstil';
import { HubProvider, MeldungsProvider, useBlattstapel } from '../hooks/HubContext';
import { useFamilienlisten } from '../hooks/useFamilienlisten';
import { useAbstuerze } from '../hooks/useAbstuerze';
import { useKachelnutzung } from '../hooks/useKachelnutzung';
import { useRaumnutzung } from '../hooks/useRaumnutzung';
import { Zielzeile, istGrill, zieleVon } from '../lib/grillziel';
import { gelernt, hinweisGelernt, nachGewohnheit } from '../lib/kachellernen';
import { useSensorlinien } from '../hooks/useSensorlinien';
import { useAusfall } from '../hooks/useAusfall';
import { useZurueckWischen } from '../hooks/useZurueckWischen';
import { useTakt } from '../hooks/useTakt';
import { tagesgerichtZeile } from '../lib/tagesgericht';
import { ErinnerungOverlay } from './dashboard/Erinnerungsvollbild';
import { Grillvollbild } from './dashboard/Grillvollbild';
import { GroupControls } from './dashboard/Gruppensteuerung';
import { CameraFullscreen } from './dashboard/Kameravollbild';
import { DoorbellOverlay } from './dashboard/Klingelvollbild';
import { usePanelMode } from './dashboard/panelmodus';
import { AlarmPinAsk, LockConfirm } from './dashboard/Rueckfragen';
import { makeStyles } from './dashboard/stile';

const ALL_ROOMS = 'Alle';
/** Befehle, die ein gesperrtes Gerät nur nach Rückfrage annimmt. Lesende
 *  Befehle und Lautstärke gehören nicht dazu – gesperrt ist der Herd, nicht
 *  die Fernbedienung. */
/**
 * Unter welchem Namen die Reihenfolge einer Gruppe gespeichert wird.
 *
 * Die Favoritengruppe teilt sich den Namen mit der Startseite: Wer sie
 * dort ordnet, hat sie hier genauso - es ist dieselbe Frage.
 */
function groupScope(key: string, bereich = 'room'): string {
  // Die Licht-Seite bekommt eigene Töpfe. Zieht dort jemand eine Lampe
  // nach vorn, darf das die Raumansicht nicht umsortieren: In der stehen
  // neben den Lampen noch Storen, Boxen und Fühler, und eine Liste, die
  // nur Lampen kennt, schöbe alle übrigen ans Ende.
  if (key === FAVORITEN)
    return bereich === 'room' ? 'favorites' : `${bereich}:${FAVORITEN}`;
  return `${bereich}:${key}`;
}

/** Nach gespeicherter Reihenfolge sortieren, Unbekanntes alphabetisch
 *  hinten anhängen (rein, testbar). */
export function sortByOrder(items: Entity[], order?: string[]): Entity[] {
  const rang = new Map((order ?? []).map((id, index) => [id, index]));
  return [...items].sort((a, b) => {
    const ai = rang.has(a.id) ? (rang.get(a.id) as number) : Infinity;
    const bi = rang.has(b.id) ? (rang.get(b.id) as number) : Infinity;
    return ai !== bi ? ai - bi : a.name.localeCompare(b.name);
  });
}

const SWITCHING = new Set([
  'turn_on',
  'turn_off',
  'toggle',
  'open',
  'close',
  'set_position',
  'start',
  'stop',
  'unlock',
]);
// Pseudo-Raum für Geräte ohne Zuordnung – als Kachel und Ansicht öffenbar.
const NO_ROOM = 'Weitere';
// Gerätearten mit eigenem Verlauf (Tipp auf die Kachel unter Geräte).
// Sensoren öffnen stattdessen ihre Messwert-Kurve, Kameras das Livebild.
// Wofür der Hub überhaupt ein Protokoll führt (hub: core/eventlog.py).
// Messwerte stehen bewusst nicht dabei: Sie ändern sich im Minutentakt
// und beantworten die Warum-Frage nie - für sie gibt es die Kurve.
const HISTORY_KINDS = new Set([
  'light',
  'switch',
  'cover',
  'lock',
  'climate',
  'vacuum',
  'appliance',
  'media_player',
  'binary_sensor',
  'alarm',
]);
const PANEL_WIDTH = 340;

interface Props {
  settings: HubSettings;
  onSaveSettings: (settings: HubSettings) => void;
}

/** Was gerade läuft – das will man beim Öffnen zuerst sehen. */
function isActive(entity: Entity): boolean {
  const value = entity.state.state;
  return value === 'on' || value === 'running' || value === 'alert';
}

/** Das Wenige, das die Startseiten-Suche von einem Ablauf braucht. */
interface SuchAblauf {
  id: string;
  alias: string;
  category?: string | null;
  triggers?: unknown[];
  conditions?: unknown[];
  actions?: unknown[];
  otherwise?: unknown[];
}

export function DashboardScreen({ settings, onSaveSettings }: Props) {
  const colors = useColors();
  // Am Wandpanel grösser (Punkt 610): Die Begrüssung ist das Erste, was
  // man dort liest.
  const typ = useTyp();
  const styles = useMemo(() => makeStyles(colors, typ), [colors, typ]);
  const {
    entities,
    activity,
    scenes,
    scenesGeladen,
    energy,
    roomOrder,
    status,
    user,
    benutzerNeuLaden,
    error,
    cachedAt,
    familyChangedAt,
    beamerVersion,
    pausiertBis,
    pending,
    queued,
    undo,
    undoLast,
    dismissUndo,
    sendCommand,
    activateScene,
    setEntityRoom,
    setEntityMeta,
    reloadScenes,
    dismissError,
  } = useHub(settings.url, settings.token);
  // Ein Weg zum Hub für alle Abfragen dieses Bildschirms – mit Zeitlimit
  // und mit einer Meldung, wenn etwas schiefgeht.
  const hub = useMemo(
    () => hubClient(settings.url, settings.token),
    [settings.url, settings.token]
  );
  // Fehlgeschlagene Abrufe. Der Toast zeigte bisher nur Befehle, die der
  // Hub abgelehnt hat - eine Abfrage, die ins Leere lief, blieb stumm.
  const [abrufFehler, setAbrufFehler] = useState<string | null>(null);
  // Kurze Bestätigungen aus den Unterbildschirmen. Sie landen hier,
  // weil nur der Rahmen einen Platz hat, der nicht mitscrollt.
  const [note, setNote] = useState<string | null>(null);
  useEffect(() => onHubFehler((fehler) => setAbrufFehler(fehler.message)), []);
  const { width } = useWindowDimensions();
  const insets = useSafeAreaInsets();

  // Die Einrichtung hinter den Einstellungen gehört der Besitzerrolle -
  // erkennbar an manage_users, die sonst niemand hat. Auch die Suche hält
  // sich daran, sonst führte sie an der Menüführung vorbei hinein.
  const istBesitzer = (user?.capabilities ?? []).includes('manage_users');
  // Wer welchen Bereich hinter den Einstellungen sieht, entscheidet
  // lib/einstellungsmenue.ts - dort steht die Regel einmal und ist
  // prüfbar, statt elfmal als `show: istBesitzer` untereinander.
  //
  // Zwei Bereiche gehören auch Mitbewohnern: Abläufe (ruhen lassen darf
  // der Hub sie seit je - pause_automations), und die Geräteliste. Sie
  // verändert nichts, sie gibt Auskunft: was im Haus steht, wie die
  // Batterien stehen, wann etwas zuletzt gesehen wurde.
  const sieht = useCallback(
    (bereich: Bereich) => siehtBereich(user?.capabilities ?? [], bereich),
    [user?.capabilities]
  );
  // Ein Gerätename gilt fürs ganze Haus: Der Hub merkt ihn sich in der
  // homepilot-data.json, und danach heisst die Lampe für alle so. Genau
  // deshalb verlangt die Route `edit_config`, und genau danach fragt auch
  // die App - wer sie nicht hat, soll den Knopf gar nicht erst sehen,
  // statt beim Speichern ein «nicht erlaubt» einzufangen.
  // 'edit_config' als Rückfalltor: Läuft die App gegen einen Hub von
  // vor dieser Fähigkeit, kennt der nur die alte - der Besitzerin soll
  // der Knopf deshalb nicht verschwinden, bis der Hub nachgezogen ist.
  // Die Durchsage schaltet Lautsprecher - dieselbe Fähigkeit wie jedes
  // andere Schalten. Ein Gast sieht die Kachel gar nicht erst, statt
  // beim Antippen ein «nicht erlaubt» einzufangen.
  const darfSchalten = (user?.capabilities ?? []).includes('control');

  // Szenen anlegen ist Ablauf-Arbeit: Der Hub verlangt dafür
  // edit_automations, und ein Knopf, der danach am Hub scheitert, ist
  // schlimmer als keiner.
  const darfSzenen = (user?.capabilities ?? []).includes('edit_automations');
  const darfAnpassen =
    (user?.capabilities ?? []).includes('edit_devices') ||
    (user?.capabilities ?? []).includes('edit_config');

  // Steht das 3D-Haus hier in der App selbst (Punkt 782)? Nur im
  // Browser und nur, wenn die Seite vom Hub kommt - sonst ist der
  // Abschnitt eine Karte, die das Haus anderswo öffnet. Davon hängt ab,
  // ob «Mit dem 3D-Haus öffnen» an diesem Gerät etwas bewirkt.
  const hausRahmen = hausImRahmen(
    Platform.OS,
    settings.url,
    Platform.OS === 'web' ? (globalThis.location?.origin ?? null) : null
  );
  // Wo die App aufmacht: daheim (lib/haus3d.ts, `hausHeimat`) - das ist
  // die Startseite, ausser dieses Gerät soll mit dem 3D-Haus öffnen.
  // Gleich als Anfangswert und nicht als Wirkung danach: Sonst stünde
  // am Wandtablet bei jedem Start erst einen Augenblick die Startseite
  // da, bevor das Haus kommt.
  //
  // Entschieden wird mit dem, was das Gerät allein weiss. Wer angemeldet
  // ist und ob die Person das Haus ausgeblendet hat, sagt erst der Hub -
  // für wen es das Haus dann doch nicht gibt, der weicht unten über
  // `hausAus` aus, und der Rahmen wartet ohnehin so lange (`rahmenFrei`).
  const [section, setSection] = useState<Section>(() =>
    hausHeimat({
      hausStart: !!settings.hausStart,
      imRahmen: hausRahmen,
      ort: hausOrt({
        gast: false,
        kindPanel: !!(settings.kindPanel ?? '').trim(),
        leiste: width >= breakpoints.rail,
      }),
      kindPanel: !!(settings.kindPanel ?? '').trim(),
    })
  );
  // Der Abschnitt, mit dem dieser Bildschirm angefangen hat - gegen ihn
  // wird unten verglichen, ob die Wiederaufnahme etwas zu wechseln hat.
  const anfang = useRef(section);
  // Da weitermachen, wo man war (lib/wiederaufnahme.ts). Der Fall: Man
  // steht in den Abläufen, das Telefon sperrt sich, man entsperrt es -
  // und ist auf der Startseite. Nur die Seite, nicht der Zustand darin:
  // Ein Bearbeitungsblatt, das von selbst wieder aufgeht, ist
  // erschreckend, weil man nicht weiss, ob man gespeichert hat.
  const wiederaufnahmeGeprueft = useRef(false);
  // Solange eine Zeile in einem Ordnen-Blatt am Finger hängt, darf das
  // Blatt nicht scrollen: Der Capture-Anspruch der Zeile hält zwar die
  // Geste, aber ein ScrollView, der daneben weiter scrollen darf,
  // schiebt den Inhalt unter der Zeile weg. Die Startseite macht es mit
  // den Kacheln genauso (scrollEnabled={!drag}).
  const [ordnenZieht, setOrdnenZieht] = useState(false);
  // Die grosse Liste, damit ein Wechsel oben anfängt (siehe unten).
  const blatt = useRef<ScrollView>(null);
  // Was gerade über der Seite liegt, an einem Ort - samt `allesZu()`
  // für den Bereichswechsel (screens/dashboard/blaetter.ts). Vorher
  // standen die vierzehn Zustände hier verstreut und weiter unten
  // dieselben vierzehn Setzer von Hand aufgezählt; wer ein fünfzehntes
  // Blatt baute, vergass die zweite Liste, und es blieb beim Wechsel
  // offen liegen.
  const {
    fullscreen,
    setFullscreen,
    historyFor,
    setHistoryFor,
    bildFuer,
    setBildFuer,
    erinnernAn,
    setErinnernAn,
    raumMenue,
    setRaumMenue,
    wechselOffen,
    setWechselOffen,
    reorderOpen,
    setReorderOpen,
    roomsReorderOpen,
    setRoomsReorderOpen,
    batterienOffen,
    setBatterienOffen,
    sorgenOffen,
    setSorgenOffen,
    hilfeOffen,
    setHilfeOffen,
    seitenhilfe,
    setSeitenhilfe,
    wandOffen,
    setWandOffen,
    searchOpen,
    setSearchOpen,
    remoteFuer,
    setRemoteFuer,
    grillBlattFuer,
    setGrillBlattFuer,
    musikBlattRaum,
    setMusikBlattRaum,
    posteingangOffen,
    setPosteingangOffen,
    pushBlatt,
    setPushBlatt,
    allesZu,
  } = useBlaetter();
  // Aufgeklappt kommt man nur über die Batteriewarnung hierher; sonst
  // entscheidet die Karte selbst (siehe DeviceHealth).
  // Das Blatt «was ist gerade nicht in Ordnung» - offen oder zu.
  // Das Hilfeblatt (Einstellungen → Hilfe) und die von dort aus erneut
  // angeforderte Einführung. Ob sie beim ersten Öffnen von selbst kommt,
  // entscheidet sie selbst (components/Einfuehrung.tsx).
  // Die Hilfe zur Seite, auf der man gerade steht (lib/seitenhilfe.ts).
  const [einfuehrungErzwungen, setEinfuehrungErzwungen] = useState(false);
  // Was der Hub über «Besuch oder Babysitter» sagt - für die Zeile im
  // Menü; die Seite selbst (screens/BesuchScreen.tsx) fragt ihn frisch.
  const [besuchStand, setBesuchStand] = useState<BabysitterStand | null>(null);
  // Bis wann die persönlichen Bereiche offen sind (0 = zu). Nur im
  // Arbeitsspeicher: Nach einem Neustart der App wird wieder gefragt.
  const [riegelBis, setRiegelBis] = useState(0);
  // Welches Modul die Abkürzung am Wandpanel aufmachen soll.
  const [riegelModul, setRiegelModul] = useState<OffenesModul | null>(null);
  const [room, setRoom] = useState(ALL_ROOMS);

  // Ein neuer Bereich, ein neuer Raum: oben anfangen.
  //
  // Die Räume stehen weit unten auf der Startseite. Wer dorthin scrollte
  // und einen antippte, bekam die Kacheln des Raums - blieb aber auf
  // derselben Höhe stehen und sah sie deshalb erst nach dem
  // Hochscrollen. Der Inhalt war neu, die Blickhöhe die alte, und es sah
  // aus, als stünde der Raum am Ende der Seite.
  //
  // Ohne Bewegung: Ein Sprung nach oben ist die Antwort auf einen Tipp,
  // kein Weg, den man mitverfolgen soll.
  useEffect(() => {
    blatt.current?.scrollTo({ y: 0, animated: false });
  }, [section, room]);

  // Der Wunsch aus einer Nachricht gilt für diesen einen Besuch. Wer die
  // Familie verlässt und später wiederkommt, soll nicht erneut im
  // Einkauf landen, bloss weil er vor einer Stunde darauf getippt hat.
  useEffect(() => {
    if (section !== 'family') setFamilienModul(null);
  }, [section]);

  const [now, setNow] = useState(() => new Date());
  // Ob die Trennung Bestand hat - erst dann kommt der Ausfall-Balken.
  const ausfall = useAusfall(status);
  const [gridWidth, setGridWidth] = useState(0);
  const [editing, setEditing] = useState(false);
  // «Räume ordnen»: Die Reihenfolge kam aus der config.yaml – wer sie
  // ändern wollte, brauchte den Rechner.
  // Suchbegriff der Geräteliste.
  const [query, setQuery] = useState('');
  // Filter und Sortierung der Geräteliste – die vier Fragen, mit denen
  // man diese Seite öffnet, plus die Reihenfolge dazu.
  const [deviceFilter, setDeviceFilter] = useState<GeraeteFilter>('');
  const [deviceSort, setDeviceSort] = useState<GeraeteSortierung>('raum');
  // Das Gerät, dessen Blatt auf der Geräteseite offen ist (Punkt 759).
  const [geraetOffen, setGeraetOffen] = useState<string | null>(null);
  const [sortOffen, setSortOffen] = useState(false);
  const [expanded, setExpanded] = useState<string | null>(null);
  // Das ···-Menü im Raumkopf: klappt «Anpassen» und «Reihenfolge» auf.
  // Je Raum frisch zu - was man im Büro aufgeklappt hat, soll im
  // Schlafzimmer nicht offen stehen.
  // «Szene aufnehmen» steht hinter dem ···-Menü und klappt darunter auf.
  const [szeneAufnehmen, setSzeneAufnehmen] = useState(false);
  // «Gerät hinzufügen» im offenen Zimmer (Punkt 756).
  const [holenOffen, setHolenOffen] = useState(false);
  useEffect(() => {
    setRaumMenue(false);
    setSzeneAufnehmen(false);
    // `setRaumMenue` kommt jetzt aus useBlaetter und ist damit für den
    // Prüfer eine fremde Grösse - sie ist ein useState-Setzer und
    // wechselt nie, aber der Prüfer weiss das nicht.
  }, [room, section, setRaumMenue]);
  const [lastTouch, setLastTouch] = useState(() => Date.now());
  // Eine Berührung irgendwo - im Wurzel-View oder in einem Blatt
  // darüber (Punkt 582 der Werkbank): Tipps in einem nativen Modal
  // erreichten den `onTouchStart` des Wurzel-Views nie, und das Panel
  // sprang mitten im Rezept auf die Startseite.
  const beruehrt = useCallback(() => setLastTouch(Date.now()), []);
  // Welche Blätter gerade übereinander offen sind (lib/blattstapel.ts):
  // Das oberste zeichnet die Meldungen (Punkt 581), und eines, das
  // «wach hält», setzt die Rückkehr aus.
  const blattstapel = useBlattstapel();
  // Zählt hoch, wenn der Widget-Knopf «Alles aus» gedrückt wurde – die
  // Rückfrage öffnet sich dann von selbst, statt dass die App nur
  // aufgeht und nichts tut.
  const [allOffSignal, setAllOffSignal] = useState(0);
  // Der Chip «saugt» öffnet das Reinigungsblatt des Saugers auf der
  // Startseite (Punkt 635) - ein Zähler wie beim «Alles aus».
  const [saugerSignal, setSaugerSignal] = useState(0);
  // Der Tipp auf Termin oder Geburtstag in der Startkarte öffnet die
  // Kalender-Fenster des OverviewScreens - dasselbe Muster wie beim
  // «Alles aus»-Signal: Der Zähler stösst an, die Art sagt welches.
  const [kalenderSignal, setKalenderSignal] = useState<{
    art: 'termine' | 'geburtstage';
    n: number;
  }>({ art: 'termine', n: 0 });
  // Türklingel-Vollbild: pro Klingel-Ereignis einmal zeigen, bis es
  // weggewischt wird (Schlüssel = Kamera + Zeitpunkt des Klingelns).
  const [dismissedRing, setDismissedRing] = useState<string | null>(null);
  // Wer auf die Klingel-Nachricht getippt hat, will genau dieses Bild
  // sehen - auch auf dem Telefon, wo es von selbst nicht aufginge, und
  // auch dann, wenn das Läuten inzwischen vorbei ist. Ein Tipp auf die
  // Nachricht ist eine Bitte, keine Störung.
  const [klingelTap, setKlingelTap] = useState<string | null>(null);
  // Welche Kachel der Familie eine Nachricht gemeint hat («Milch steht
  // auf der Einkaufsliste» → Einkauf). Getrennt vom Riegel-Modul: Das
  // eine ist ein Weg um eine Sperre herum, das andere ein Ziel.
  const [familienModul, setFamilienModul] = useState<string | null>(null);
  // Zählt hoch, wenn im Menü ein Bereich gewählt wurde. Bildschirme, die
  // ihre Unterseite selbst führen (Familie), kommen davon auf ihre
  // Übersicht zurück - ein Zurücksetzen hier draussen erreicht sie
  // nicht.
  const [heimSignal, setHeimSignal] = useState(0);
  // Welches Gerät gerade nach einer Frist gefragt wird («sag mir in zwei
  // Stunden Bescheid»).
  // Das Blatt hinter dem Titel einer Einstellungsseite (components/einstellungen).
  // Der Weg zu einem Ziel aus einer Nachricht. Über eine Ref, weil der
  // Tipp-Haken früh gebraucht wird und der Weg selbst erst weiter unten
  // steht - dort, wo die Räume bekannt sind.
  const zumZiel = useRef<(ziel: Ziel) => void>(() => {});
  // Die Handgriffe einer Nachricht (pushBlatt) und der Posteingang
  // (posteingangOffen, Punkt 524) kommen aus useBlaetter - siehe dort.
  // Die Zahl an der Glocke ist, was seit dem letzten Öffnen dazukam -
  // der Zeitpunkt liegt beim Hub (lib/persoenlich.ts), damit das iPad
  // nicht zeigt, was das Telefon längst gelesen hat.
  const [verpasste, setVerpasste] = useState<{ at: number }[]>([]);
  const [posteingangGesehen, setPosteingangGesehen] = useState(0);
  const verpassteLaden = useCallback(() => {
    hub
      .get<{ verpasst?: { at: number }[] } | null>('/api/push/verpasst', {
        fallback: null,
        still: true,
      })
      .then((antwort) => setVerpasste(antwort?.verpasst ?? []))
      .catch(() => {});
    persoenlichWert<number>(settings, 'posteingang.gesehen', 0)
      .then(setPosteingangGesehen)
      .catch(() => {});
  }, [hub, settings]);
  useEffect(verpassteLaden, [verpassteLaden]);
  // Alle paar Minuten - eine zurückgehaltene Meldung kommt selten, und
  // wer die Glocke sieht, hat Zeit.
  useTakt(verpassteLaden, 5 * 60 * 1000);
  const posteingangZaehler = ungelesen(verpasste, posteingangGesehen);
  const posteingangOeffnen = () => {
    setPosteingangOffen(true);
    const jetzt = Date.now() / 1000;
    setPosteingangGesehen(jetzt);
    persoenlichSetzen(settings, 'posteingang.gesehen', jetzt);
  };
  // Angetippte Kamera im Vollbild (Entitäts-ID, damit Live-Updates ankommen).
  // Alle Kameras nebeneinander - fürs Tablet im Flur die einzige
  // sinnvolle Ansicht (siehe components/Kamerawand.tsx).
  // Gerät, dessen Verlauf gerade offen ist (Geräte-Ansicht, Tipp auf die Kachel).
  // Welcher Raum ein Foto auf seiner Kachel hat, und von wann. Der
  // Zeitstempel hängt an der Bildadresse: Ohne ihn zeigte ein Telefon
  // nach dem Wechseln wochenlang das alte Foto aus seinem Speicher.
  const [raumbilder, setRaumbilder] = useState<Record<string, number>>({});
  // Welche Person ein Bild hat, und von wann - für «Wer ist da» (Punkt
  // 415). Anders als raumbilder erst beim Öffnen des Blatts geholt, nicht
  // beim Verbinden: Eine Liste, die selten jemand öffnet, braucht ihr
  // Bild nicht auf Vorrat.
  const [personenbilder, setPersonenbilder] = useState<Record<string, number>>({});
  // Für welchen Raum das Blatt «Bild wählen» offen steht.
  // Musikblatt, Fernbedienung und Grillblatt (Punkt 555) kommen aus
  // useBlaetter - seit Punkt 582, damit die Rückkehr des Wandpanels sie
  // mit zumacht.
  const [grillziele, setGrillziele] = useState<Zielzeile[]>([]);
  // Auf der Startseite markierte Countdowns aus dem Familie-Modul.
  const [startCountdowns, setStartCountdowns] = useState<
    { text: string; date: string; on_start?: boolean }[]
  >([]);
  // Abläufe – nur für die Suche; die Liste selbst lebt im Ablauf-Screen.
  const [automations, setAutomations] = useState<SuchAblauf[]>([]);
  // Läuft der Babysitter-Modus? Nur dann hält der Riegel vor Familie und
  // Konto überhaupt zu (lib/bereichsriegel.ts). Bewusst gemerkt und nicht
  // bei jedem Fehlschlag zurückgesetzt: Ein Aussetzer im Netz soll die
  // Einkaufsliste nicht ausgerechnet an dem Abend aufsperren.
  const [babysitter, setBabysitter] = useState(false);
  // Steht hier gerade überhaupt ein Riegel zur Debatte? Nur dann lohnt
  // es, den Babysitter-Modus frisch zu holen.
  const riegelFrage = Boolean(settings.panel) && istPersoenlich(section);
  // Rückfrage vor dem Schalten eines gesperrten Geräts.
  const [confirm, setConfirm] = useState<{
    entity: Entity;
    command: string;
    data?: CommandData;
  } | null>(null);
  // PIN-Feld vor dem Entschärfen über die Kachel (siehe lib/alarmpin.ts).
  const [pinAsk, setPinAsk] = useState<{
    entity: Entity;
    command: string;
    data?: CommandData;
  } | null>(null);

  useTakt(() => setNow(new Date()), 30000);

  // Startseiten-Countdowns laden (und minütlich frisch halten, damit ein
  // frisch gesetzter Stern zeitnah erscheint).
  const ladeCountdowns = useCallback(() => {
    if (!settings.url || !settings.token) return;
    // Ohne Antwort einfach keine Countdown-Kärtchen.
    hub
      .get<{ text: string; date: string; on_start?: boolean }[]>('/api/family/countdowns', {
        fallback: [],
        still: true,
      })
      .then((rows) => setStartCountdowns(Array.isArray(rows) ? rows : []));
  }, [hub, settings.url, settings.token]);
  useEffect(ladeCountdowns, [ladeCountdowns]);
  useTakt(ladeCountdowns, 60000);
  // Der Essensplan für die Zeile «Heute: Lasagne» in der Kopfkarte
  // (lib/tagesgericht.ts, Punkt 587) - derselbe Takt wie die Countdowns.
  const [startMeals, setStartMeals] = useState<{ day?: string; text?: string }[]>([]);
  const ladeTagesgericht = useCallback(() => {
    if (!settings.url || !settings.token) return;
    hub
      .get<{ day?: string; text?: string }[]>('/api/family/meals', { fallback: [], still: true })
      .then((rows) => setStartMeals(Array.isArray(rows) ? rows : []));
  }, [hub, settings.url, settings.token]);
  useEffect(ladeTagesgericht, [ladeTagesgericht]);
  useTakt(ladeTagesgericht, 60000);
  // Einkaufsliste, Läden und Erinnerungen des Haushalts - Zustand und
  // Handgriffe stehen in hooks/useFamilienlisten.ts.
  const {
    lernRef,
    einkauf,
    laeden,
    bekannt,
    einkaufUndo,
    setEinkaufUndo,
    griffUndo,
    setGriffUndo,
    kaufeEin,
    hakeAb,
    entferneEinkauf,
    setzeMenge,
    nimmAbhakenZurueck,
    merkeGriff,
    nimmGriffZurueck,
    faelligeErinnerungen,
    bestaetigeErinnerung,
    quittiereErinnerung,
  } = useFamilienlisten({
    hub,
    settings,
    familyChangedAt,
    aufStartseite: section === 'start',
    benutzer: user,
    melde: setNote,
  });

  // Die Funkenlinien der Sensoren (hooks/useSensorlinien.ts).
  const trends = useSensorlinien(hub, status);
  // Wie oft welcher Raum bedient wurde (hooks/useRaumnutzung.ts).
  const { raumZaehler, zaehleRaum } = useRaumnutzung();
  // Und wie oft welches Gerät zu welcher Tageszeit
  // (hooks/useKachelnutzung.ts) - daraus wird die gelernte Reihenfolge.
  const { kachelZaehler, zaehleKachel } = useKachelnutzung();
  // Was `<Auffangnetz>` abfängt, gehört ins Buch dieses Geräts - sonst
  // erfährt niemand davon (Punkt 272, hooks/useAbstuerze.ts).
  const { merkeAbsturz } = useAbstuerze();
  /** Das Gerät, aus dem drüben ein Ablauf werden soll (Punkt 317). */
  const [ablaufSaat, setAblaufSaat] = useState<string | null>(null);
  // Ist gerade jemand da? Beim Öffnen der Einstellungen fragen,
  // nicht dauernd: Die Zeile im Menü ist der einzige Ort, an dem die
  // Antwort gebraucht wird - und dort steht sie eine Sekunde später.
  useEffect(() => {
    if (section !== 'settings') return;
    hub
      .get<{ babysitter?: BabysitterStand } | null>('/api/automations/babysitter', {
        fallback: null,
        still: true,
      })
      .then((data) => setBesuchStand(data?.babysitter ?? null));
  }, [section, hub]);

  // Geräte, die nicht antworten oder verstummt sind – für die Zeile im
  // Menü. Batterien und Wartungen bleiben aussen vor: Ob eine Warnung
  // quittiert ist, weiss nur der Hub, und das Blatt fragt ihn selbst.
  const stummeGeraete = useMemo(
    () =>
      sorgen({ entities, jetzt: Date.now() }).filter(
        (sorge) => sorge.art === 'offline' || sorge.art === 'still'
      ),
    [entities]
  );

  // Die Anlage für die Plakette an ihrer Zeile in den Einstellungen. Ein
  // per Namen erkannter Schalter ist der Notnagel für Aufbauten ohne
  // echte Alarm-Entität - dieselbe Reihenfolge wie im Überblick.
  const alarmGeraet = useMemo(
    () =>
      entities.find((entity) => entity.kind === 'alarm' && entity.integration !== 'brand') ??
      entities.find((entity) => /alarm/i.test(entity.name) && entity.kind === 'switch'),
    [entities]
  );
  // Die Brandmeldeanlage (Punkt 543) führt ihre eigene Entität derselben
  // Art - die Alarmanlage darf sie nicht für sich halten.
  const brandGeraet = useMemo(
    () => entities.find((entity) => entity.kind === 'alarm' && entity.integration === 'brand'),
    [entities]
  );

  // Der Fernseher, dessen Fernbedienung gerade offen ist. Über die
  // Kennung und nicht über die Entität gemerkt: Der Hub schickt bei
  // jedem Tastendruck einen neuen Zustand, und ein festgehaltenes Objekt
  // wäre nach dem ersten Druck von gestern.
  const remoteTv = useMemo(
    () => entities.find((entity) => entity.id === remoteFuer) ?? null,
    [entities, remoteFuer]
  );
  const grillImBlatt = useMemo(
    () => entities.find((entity) => entity.id === grillBlattFuer) ?? null,
    [entities, grillBlattFuer]
  );

  // Die Kerntemperatur-Ziele holen, sobald ein Grill da ist - und noch
  // einmal, wenn das Blatt aufgeht. Sie stehen auch auf der Kachel
  // («Fühler 2: 36 °C · noch 27 bis 63»), und die Kachel holt sie seit
  // Punkt 557 nicht mehr selbst: Zwei Abfragen desselben Stands liefen
  // auseinander, sobald man im Blatt ein Ziel setzte.
  const hatGrill = useMemo(() => entities.some(istGrill), [entities]);
  useEffect(() => {
    if (!hatGrill && !grillBlattFuer) return;
    hub
      .get<{ ziele?: Zielzeile[] } | null>('/api/grillziele', {
        fallback: null,
        still: true,
      })
      .then((antwort) => setGrillziele(antwort?.ziele ?? []));
  }, [hub, hatGrill, grillBlattFuer]);

  // Was die Einblendung unten anbietet: Abhaken, Griff oder die letzte
  // Schaltung – in dieser Reihenfolge, aus einem Grund (lib/rueckgriff.ts).
  const rueckAngebot = useMemo(
    () =>
      rueckangebot({
        fehler: !!(error || abrufFehler),
        einkauf: einkaufUndo ? { name: mengeUndName(einkaufUndo.text).name } : null,
        griff: griffUndo,
        befehl: undo,
      }),
    [error, abrufFehler, einkaufUndo, griffUndo, undo]
  );
  // Die drei Einblendungen als ein Wert für den Context (Punkt 581 der
  // Werkbank): Ein abgelehnter Befehl hat Vorrang - er ist die Antwort
  // auf etwas, das man gerade angetippt hat. Ein fehlgeschlagener
  // Abruf kommt, wenn sonst nichts ansteht. Wo das Band gezeichnet
  // wird, entscheidet nicht mehr dieser Bildschirm, sondern das
  // oberste offene Blatt (components/Blatt.tsx).
  const meldungen = useMemo(
    () => ({
      fehler: error ?? abrufFehler,
      fehlerWeg: error ? dismissError : () => setAbrufFehler(null),
      note,
      noteWeg: () => setNote(null),
      // Welches der drei möglichen «Zurück» gemeint ist, entscheidet
      // lib/rueckgriff.ts – dort steht auch, warum in dieser Reihenfolge.
      rueck: rueckAngebot.what
        ? {
            what: rueckAngebot.what,
            onUndo:
              rueckAngebot.quelle === 'einkauf'
                ? nimmAbhakenZurueck
                : rueckAngebot.quelle === 'griff'
                  ? nimmGriffZurueck
                  : undoLast,
            onDismiss:
              rueckAngebot.quelle === 'einkauf'
                ? () => setEinkaufUndo(null)
                : rueckAngebot.quelle === 'griff'
                  ? () => setGriffUndo(null)
                  : dismissUndo,
          }
        : null,
    }),
    [
      error,
      abrufFehler,
      dismissError,
      note,
      rueckAngebot,
      nimmAbhakenZurueck,
      nimmGriffZurueck,
      undoLast,
      dismissUndo,
      // Setzer aus einem fremden Haken - für den Prüfer keine festen
      // Grössen, obwohl sie es sind.
      setEinkaufUndo,
      setGriffUndo,
    ]
  );

  // Die Ablaufnamen holen, damit die Suche sie kennt – und den
  // Babysitter-Modus gleich mit.
  //
  // Und noch einmal, sobald am Panel ein persönlicher Bereich aufgeht:
  // Der Riegel davor hängt am Babysitter-Modus, und der wird vom Telefon
  // aus umgelegt, während das Panel im Flur längst offen dasteht. Der
  // Moment, in dem dort jemand «Familie» drückt, ist genau der, in dem
  // die Auskunft frisch sein muss. Nicht bei jedem Bereichswechsel: Am
  // Telefon steht der Riegel nie, und die Ablaufliste ist keine kleine
  // Antwort.
  useEffect(() => {
    if (!settings.url || !settings.token || status !== 'connected') return;
    let alive = true;
    hub
      .get<
        { automations?: SuchAblauf[]; babysitter?: { active?: boolean } } | SuchAblauf[]
      >('/api/automations', {
        fallback: [],
        still: true,
      })
      .then((rows) => {
        // Der Hub antwortet mit {automations: [...], paused_until} – der
        // alte Array-Check liess die Liste immer leer, und die Suche
        // fand nie einen Ablauf, ohne dass es jemandem auffiel.
        const liste = Array.isArray(rows) ? rows : rows?.automations;
        if (!alive) return;
        setAutomations(Array.isArray(liste) ? liste : []);
        // Derselbe Abruf trägt den Babysitter-Modus mit. Eine eigene
        // Anfrage dafür wäre eine mehr für dieselbe Antwort.
        if (!Array.isArray(rows)) setBabysitter(!!rows?.babysitter?.active);
      })
      // Ohne Antwort keine Vorschläge - die Startseite trägt das.
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, [hub, settings.url, settings.token, status, riegelFrage]);

  // Beim Verlassen der Geräteliste die Suche zurücksetzen – wer später
  // zurückkommt, will die volle Liste sehen, nicht den alten Suchbegriff.
  useEffect(() => {
    if (section !== 'devices') setQuery('');
  }, [section]);

  // Wandpanel: Bildschirm bleibt an, und nach drei Minuten ohne Berührung
  // kehrt die Ansicht zur Startseite zurück – ein fest montiertes iPad soll
  // nicht in den Einstellungen stehenbleiben.
  // Ein Gemeinschaftsgerät ist ein Wandpanel - dafür ist es da. Der
  // Schalter in den Einstellungen bleibt für alle anderen Geräte.
  const istWandpanel = !!settings.panel || !!user?.shared;
  usePanelMode(istWandpanel);

  // Beim ersten Aufbau einmal nachsehen, ob man vor Kurzem woanders war.
  // Genau einmal: Danach ist jeder Wechsel eine Entscheidung, und die
  // soll kein gespeicherter Stand überschreiben.
  //
  // Im Speicher des Telefons und nicht beim Hub - die Ausnahme von der
  // Regel in der CLAUDE.md, und mit Grund: «Wo war ich vor zehn Minuten»
  // ist keine Einstellung, sondern eine Beobachtung über *dieses* Gerät.
  // Auf dem zweiten Telefon wäre sie falsch, nach zehn Minuten wertlos,
  // und beim Hub abgelegt hinge sie an einem Abruf, der beim Start
  // ohnehin schon zu viele hat.
  useEffect(() => {
    if (wiederaufnahmeGeprueft.current) return;
    wiederaufnahmeGeprueft.current = true;
    AsyncStorage.getItem(WIEDERAUFNAHME)
      .then((roh) => {
        // Wer gerade woanders war, kommt dorthin zurück - sonst bleibt
        // es bei dem Abschnitt, mit dem der Bildschirm angefangen hat:
        // der Startseite, oder dem 3D-Haus, wenn dieses Gerät damit
        // öffnen soll (Punkt 782). Die alte Regel gewinnt.
        const ziel = aufmachen(roh ? JSON.parse(roh) : null, Date.now(), {
          // Am Wandtablet ist die Startseite kein Standardwert, sondern
          // der Zweck: Es hängt im Flur und soll zeigen, wie es im Haus
          // steht.
          tablet: !!settings.panel || !!user?.shared,
          heimat: anfang.current,
        });
        if (ziel !== anfang.current) setSection(ziel);
      })
      .catch(() => {});
  }, [settings.panel, user?.shared]);

  // Und beim Verlassen einer Seite vermerken, wo man war.
  useEffect(() => {
    if (!merkbar(section)) return;
    AsyncStorage.setItem(
      WIEDERAUFNAHME,
      JSON.stringify({ section, at: Date.now() })
    ).catch(() => {});
  }, [section]);
  // Und nachts wird es dunkler. `now` tickt ohnehin jede halbe Minute
  // weiter; damit der Schleier nach einer Berührung nicht bis zum
  // nächsten Tick hell bleibt, hängt er auch an lastTouch.
  // Auch am Gemeinschaftsgerät: Es hängt an der Wand und leuchtet sonst
  // die ganze Nacht in den Flur - der Grund, aus dem es den Schleier
  // überhaupt gibt.
  const panelArtig = !!settings.panel || !!user?.shared;
  const nachtSchleier = useMemo(
    () => schleier(now, lastTouch, panelArtig),
    [now, lastTouch, panelArtig]
  );
  const push = usePushRegistration(settings, status === 'connected');
  // Wie das Haus aussieht: auf dem Hub, für alle gleich. Nur die
  // Lesemarke der «Was ist neu»-Karte bleibt persönlich.
  const {
    prefs,
    hausGeladen,
    setHausPrefs,
    eigenePrefs,
    setOrder,
    setHidden,
    setFamilyHidden,
    setLocked,
    setUngezaehlt,
    setSeenChanges,
    setKameraDynamisch,
    setTageszeit,
    setRaumNutzung,
    setDoppeltipp,
    setLiveTuer,
    setLiveAus,
    setTuerKnopf,
    eigenGeladen,
    setFavorites,
    setFavoriteOrder,
    setSchnellOrder,
    setReiterOrder,
    setHaus3dAus,
    setSeitenhilfeGezeigt,
    setDurchsage,
    setBioLock,
    setDoorConfirm,
    setWidgetData,
    setWidgetButtons,
    setRaumKnoepfe,
    setWidgetDirect,
    setWidgetStil,
    setEinkaufLernen,
  } = usePrefs(settings, status === 'connected');

  // Jetzt, wo die Haus-Einstellungen da sind, bekommt das Abhaken in der
  // Kopfzeile sein Protokoll (die Ref kommt aus useFamilienlisten).
  lernRef.current = {
    log: prefs.einkaufLernen ?? [],
    schreiben: setEinkaufLernen,
  };

  // Die Karten auf dem Sperrbildschirm - tut nur auf einem iPhone mit
  // dem passenden Build etwas (hooks/useLiveAktivitaet.ts). Hängt am
  // Profil-Schalter: aus heisst, dieses Gerät meldet gar keine Tokens
  // an.
  //
  // Bewusst *ohne* «verbunden»: Weckt iOS die App kurz auf, weil der
  // Hub gerade eine Karte gestartet hat, steht der WebSocket noch
  // nicht - und genau in diesem Fenster gibt es das Token, mit dem der
  // Hub die Karte später wieder beenden kann. Wer darauf wartet,
  // verpasst es und behält die Karte, bis jemand die App öffnet.
  useLiveAktivitaet(settings, eigenePrefs.liveTuer !== false);

  // Der Apple Watch die Zugangsdaten hinüberreichen - tut nur auf einem
  // iPhone mit dem passenden Build etwas (hooks/useWatchSync.ts).
  useWatchSync(settings, entities, status === 'connected');

  // Der Öffnen-Knopf auf der Haustür-Karte (ohne Entsperren) - erst
  // handeln, wenn die persönlichen Einstellungen da sind: Beim Start
  // kurz zu löschen und gleich wieder zu schreiben würde den Knopf auf
  // einer gerade liegenden Karte für einen Moment töten.
  useTuerKnopf(
    settings,
    entities,
    eigenGeladen ? eigenePrefs.tuerKnopf === true : null
  );

  // Einmalige Übernahme dessen, was vorher im Gerät und beim Benutzer
  // lag. Erst nach der ersten Antwort des Hubs - sonst sähe die
  // Übernahme ein leeres Haus, wo nur die Antwort noch unterwegs ist.
  const uebernahmeLief = useRef(false);
  useEffect(() => {
    if (uebernahmeLief.current || !hausGeladen) return;
    const next = altesUebernehmen(prefs, settings, eigenePrefs as Record<string, unknown>);
    if (next === null) {
      uebernahmeLief.current = true;
      return;
    }
    uebernahmeLief.current = true;
    setHausPrefs(next);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hausGeladen]);

  // Das Widget lebt in einem eigenen Prozess und kennt die Einstellungen
  // nicht - Knöpfe, Adresse und Token wandern deshalb in die geteilte
  // App-Gruppe. Bei jeder Änderung neu, damit ein gewechseltes Token
  // nicht ein Widget zurücklässt, das ins Leere fragt, und eine
  // gelöschte Szene keinen Knopf, der nirgends hinführt.
  // Die abgestellte Tür-Rückfrage gilt überall - auch am Widget: Dann
  // dürfen die Schlösser dort direkt öffnen, statt nur die App zu holen.
  const tuerOhneRueckfrage = prefs.doorConfirm === false;
  const widgetButtons = useMemo(
    () =>
      mitDirekt(
        // Erst der eigene Name und das eigene Symbol (lib/widgetstil.ts),
        // dann die Direktschaltung: Das Widget, die Kurzbefehle am
        // App-Symbol und die Kachelwand im Auto lesen dieselbe Liste -
        // ein Knopf, der nur an einer der drei Stellen «Wohnung» heisst,
        // wäre der Anfang von dreien.
        mitStil(resolveButtons(prefs.widgetButtons, scenes, entities), prefs.widgetStil),
        // Ohne eigene Wahl schalten die Knöpfe, die es dürfen. Vorher
        // war die Vorgabe «keiner»: Jedes frische Widget öffnete nur
        // die App - genau die Klage aus dem Haus.
        prefs.widgetDirect ??
          standardDirekt(prefs.widgetButtons ?? [], entities, tuerOhneRueckfrage),
        entities,
        !!prefs.widgetData,
        tuerOhneRueckfrage
      ),
    [
      prefs.widgetButtons,
      prefs.widgetDirect,
      prefs.widgetData,
      prefs.widgetStil,
      tuerOhneRueckfrage,
      scenes,
      entities,
    ]
  );
  // Die Kurzbefehle am App-Symbol tragen dieselben Knöpfe wie das
  // Widget - eine zweite Liste für dieselbe Frage wäre eine zweite
  // Stelle, an der man sucht (lib/schnellaktionen.ts).
  // Die Knopfliste ist erst vollständig, wenn der Hub die Szenen
  // genannt hat - sonst fiele ein Szenenknopf heraus, den es sehr wohl
  // gibt (`knoepfeVollstaendig`).
  const knoepfeBereit = knoepfeVollstaendig(prefs.widgetButtons, scenesGeladen);
  useEffect(() => {
    if (widgetButtons.length === 0 || !knoepfeBereit) return;
    setzeSchnellaktionen(widgetButtons);
  }, [widgetButtons, knoepfeBereit]);
  useEffect(() => hoereAufSchnellaktionen((url) => adresseAusfuehren.current(url)), []);

  // Welcher Raum ein Foto hat. Einmal beim Verbinden und nicht im Takt:
  // Ein Bild ändert sich, wenn jemand es wechselt - und dann sagt es die
  // Antwort auf genau diese Änderung (siehe onChanged unten).
  useEffect(() => {
    if (status !== 'connected') return;
    let abgebrochen = false;
    hub
      .get<{ images?: Record<string, number> }>('/api/rooms/images', {
        fallback: { images: {} },
        still: true,
      })
      .then((antwort) => {
        if (!abgebrochen) setRaumbilder(antwort.images ?? {});
      });
    return () => {
      abgebrochen = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status, settings.url, settings.token]);

  // Das Hintergrundbild der Startseite (Punkt 800): nur der Stand, einmal
  // beim Verbinden. Das Bild selbst holt die Bildschicht über die Adresse.
  const [hintergrundStand, setHintergrundStand] = useState<number | null>(null);
  useEffect(() => {
    if (status !== 'connected') return;
    let abgebrochen = false;
    hub
      .get<{ stand?: number | null }>('/api/hintergrund', {
        fallback: { stand: null },
        still: true,
      })
      .then((antwort) => {
        if (!abgebrochen) setHintergrundStand(standAusAntwort(antwort));
      });
    return () => {
      abgebrochen = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status, settings.url, settings.token]);
  const hintergrundAdresse = zeigtHintergrund(section, hintergrundStand)
    ? hintergrundUrl(settings, hintergrundStand)
    : null;

  /**
   * Die Adresse des Raumfotos – oder nichts, wenn es keines gibt.
   *
   * Der Zeitstempel hängt mit dran: Der Hub lässt das Bild ein Jahr lang
   * zwischenspeichern (es ändert sich fast nie), und ein neues Foto ist
   * damit eine neue Adresse statt eines alten Bildes im Speicher.
   */
  const raumbildUrl = useCallback(
    (name: string): string | null => {
      const stand = raumbilder[name];
      if (!stand) return null;
      const token = settings.token ? `token=${encodeURIComponent(settings.token)}&` : '';
      return `${settings.url}/api/rooms/${encodeURIComponent(name)}/image?${token}v=${stand}`;
    },
    [raumbilder, settings.url, settings.token]
  );

  /** Dieselbe Rechnung für das Bild einer Person (Punkt 415). */
  const personenbildUrl = useCallback(
    (name: string): string | null => {
      const stand = personenbilder[name];
      if (!stand) return null;
      const token = settings.token ? `token=${encodeURIComponent(settings.token)}&` : '';
      return `${settings.url}/api/persons/${encodeURIComponent(name)}/image?${token}v=${stand}`;
    },
    [personenbilder, settings.url, settings.token]
  );

  const [widgetAblage, setWidgetAblage] = useState<Ablage>('kein-widget');
  useEffect(() => {
    // Erst, wenn etwas da ist: Vor der ersten Antwort des Hubs sind
    // Szenen und Geräte leer, und eine Szene, die es «noch nicht gibt»,
    // fiele aus der Knopfliste heraus - das Widget stünde kurz mit
    // weniger Knöpfen da, als jemand eingestellt hat.
    if (entities.length === 0 && scenes.length === 0) return;
    if (!knoepfeBereit) return;
    setWidgetAblage(syncWidget(settings, !!prefs.widgetData, widgetButtons));
    // Und dasselbe fürs Auto. Getrennt vom Widget, weil es ein anderer
    // Topf ist (SharedPreferences statt App-Gruppe) und weil der
    // Autodienst startet, wenn niemand die App offen hat: Was er
    // braucht, muss vorher dastehen.
    syncAuto(settings, widgetButtons);
    // `settings` ganz und nicht nur url und token: syncWidget und
    // syncAuto lesen mehr aus dem Objekt heraus (Thema, Panel-Modus),
    // und wer nur zwei Felder aufzählt, verpasst genau die Änderungen,
    // die man am Wandtablet macht.
  }, [
    settings,
    prefs.widgetData,
    widgetButtons,
    entities.length,
    scenes.length,
    knoepfeBereit,
  ]);

  // Antippen einer Alarm-Nachricht führt direkt zur Kamera des betroffenen
  // Raums. Wer nachts geweckt wird, soll nicht erst durch die Räume suchen.
  // Dasselbe für die Batteriewarnung: Sie führt auf die Geräteseite mit
  // aufgeklappten Batterien – dort steht der Knopf zum Quittieren, und
  // ohne den Sprung sucht man ihn zwei Ebenen tief.
  const onNotificationTap = useCallback((tap: Tap) => {
    const ziel = zielAus(tap);
    if (ziel) zumZiel.current(ziel);
    // Erst hingehen, dann fragen: Das Blatt legt sich über den Ort, an
    // den der Tipp geführt hat - wer es wegwischt, steht dort, statt
    // wieder auf der Startseite.
    const knoepfe = knoepfeAus(tap);
    if (knoepfe.length > 0) {
      setPushBlatt({ titel: tap.title, text: tap.body, knoepfe });
    }
    // Ein Setzer aus useBlaetter - fest, aber der Prüfer weiss das nicht.
  }, [setPushBlatt]);
  // «Später» und «Erledigt» aus der Mitteilung heraus. Beides läuft ohne
  // die App zu öffnen; sie erfährt davon, sobald sie das nächste Mal
  // läuft, und reicht es an den Hub weiter (lib/mitteilungsknoepfe.ts).
  const onKnopf = useCallback(
    (druck: Knopfdruck) => {
      if (druck.handlung === 'spaeter') {
        // Ohne Minuten: Der Hub nimmt, was die Person eingestellt hat
        // (Punkt 514) - und sagt zurück, wie lange es geworden ist.
        hub
          .post<{ minutes?: number }>(
            '/api/push/snooze',
            {
              title: druck.title,
              body: druck.body,
              category: druck.category,
            },
            { still: true }
          )
          .then((antwort) => setNote(`Erinnerung in ${antwort?.minutes ?? 30} Minuten`))
          .catch(() => {});
        return;
      }
      // «Heute nicht mehr» (Punkt 397): stellt die ganze Kategorie für
      // den Rest des Tages still, direkt aus der Mitteilung heraus -
      // ohne den Umweg über Konto → Benachrichtigungen. 24 Std., dieselbe
      // Vorgabe wie der gleichnamige Knopf dort (components/PushPrefs.tsx).
      //
      // Der Knopf steht unter jeder Kategorie, die ihre iOS/Android-
      // Mitteilungsgruppe mit anderen teilt (mitteilungsknoepfe.ts) -
      // darunter auch «medication», die sich laut Hub nie stillstellen
      // lässt (core/pushruhe.py:IMMER_DURCH). Deshalb hier die Antwort
      // des Hubs zeigen statt sie stumm zu verschlucken: Ein Knopf, der
      // ohne Auskunft nichts tut, ist schlimmer als eine Fehlermeldung.
      if (druck.handlung === 'still') {
        if (!druck.category) return;
        hub
          .post(
            '/api/push/still',
            { category: druck.category, stunden: 24 },
            { still: true }
          )
          .then(() => setNote('Heute nicht mehr – bis morgen ist Ruhe'))
          .catch((err) =>
            setNote(err instanceof HubFehler ? err.message : 'Das liess sich nicht stillstellen')
          );
        return;
      }
      // «Gegossen» unter der Giess-Erinnerung: zählt wie Regen - die
      // nächste Meldung kommt frühestens nach der Trockenzeit
      // (hub/core/giessen.py).
      if (druck.handlung === 'gegossen') {
        hub
          .post('/api/giessen/quittung', { art: 'gegossen' }, { still: true })
          .then(() => setNote('Gegossen – gemerkt.'))
          .catch(() => {});
        return;
      }
      // «Passt so» unter der Giess-Erinnerung: Diese Trockenperiode ist
      // versorgt - Ruhe, bis es wieder einmal geregnet hat. Erkennbar an
      // der Kategorie; derselbe Knopf steht auch unter der offenen Türe.
      if (druck.handlung === 'passt' && druck.category === 'plants') {
        hub
          .post('/api/giessen/quittung', { art: 'passt' }, { still: true })
          .then(() => setNote('Passt so – Ruhe, bis es wieder geregnet hat.'))
          .catch(() => {});
        return;
      }
      // «Passt so»: Die Türe steht absichtlich offen. Der Hub trägt die
      // zurückgelegten «Später»-Fassungen dieser Person aus - mehr gibt
      // es nicht zu tun, der Wächter meldet ohnehin einmal je Öffnung.
      // Erst zu und wieder offen beginnt von vorn.
      if (druck.handlung === 'passt') {
        hub
          .post('/api/push/quittieren', { title: druck.title }, { still: true })
          .then(() => setNote('Passt so - meldet sich erst nach dem nächsten Öffnen.'))
          .catch(() => {});
        return;
      }
      // «Ich mach's»: Der Programmlauf ist übernommen. Danach hört das
      // Nachhaken auf, und bei den anderen steht am Gerät, wer sich
      // kümmert (hub/core/waschkueche.py).
      if (druck.handlung === 'ichmachs') {
        if (druck.entityId) {
          hub
            .post<{ claimed?: boolean }>(
              `/api/appliances/${encodeURIComponent(druck.entityId)}/claim`,
              {},
              { still: true }
            )
            // Der Hub sagt, ob es noch etwas zu übernehmen gab. Ein
            // später Druck auf eine überholte Nachricht ist keine
            // Panne, aber auch kein «erledigt» - das soll dastehen.
            .then((antwort) =>
              setNote(
                antwort?.claimed
                  ? 'Du räumst aus – die anderen sehen es'
                  : 'Da ist nichts mehr offen'
              )
            )
            .catch(() => {});
        }
        return;
      }
      // «Auf die Einkaufsliste» unter der Batteriewarnung (Punkt 633):
      // Der Posten heisst «CR2032 (Türkontakt Küche)» und geht denselben
      // Weg wie jeder Eintrag von Hand - steht er schon offen da, wird
      // die Menge erhöht statt eine zweite Zeile angelegt (Punkt 174).
      if (druck.handlung === 'einkauf') {
        if (!druck.batteryType) {
          setNote('Batterietyp am Gerät eintragen, dann klappt das');
          return;
        }
        const text = einkaufText(druck.batteryType, druck.title.replace(/^Batterie schwach:\s*/, ''));
        hub
          .get<EinkaufZeile[]>('/api/family/shopping', { fallback: [], still: true })
          .then((liste) => {
            const was = eintragen(liste ?? [], text);
            return was.kind === 'mehr'
              ? hub.put(`/api/family/shopping/${encodeURIComponent(was.id)}`, { text: was.text }, { still: true })
              : hub.post('/api/family/shopping', was.draft, { still: true });
          })
          .then(() => setNote(`Auf der Einkaufsliste: ${text}`))
          .catch(() => {});
        return;
      }
      // «Erledigt» gibt es bisher für die Batteriewarnung: Sie quittiert
      // das Gerät, damit sie nicht jede Woche wiederkommt.
      if (druck.entityId) {
        hub
          .post(
            `/api/batteries/${encodeURIComponent(druck.entityId)}/ack`,
            {},
            { still: true }
          )
          .then(() => setNote('Quittiert'))
          .catch(() => {});
      }
    },
    [hub, setNote]
  );
  useNotificationTap(onNotificationTap, onKnopf);

  // Wo das 3D-Haus für diese Person an diesem Gerät steht (Punkt 782):
  // als Reiter, als Punkt in den Einstellungen oder gar nicht - die
  // Regel selbst steht in lib/haus3d.ts. Mit der Fensterbreite gefragt,
  // weil es `hasRail` an dieser Stelle noch nicht gibt. Ein Wort und
  // kein Objekt: So rechnet die Liste weiter unten nur neu, wenn sich
  // die Antwort ändert, nicht bei jedem Ziehen am Fensterrand.
  const hausLage = {
    gast: user?.role === 'gast',
    kindPanel: !!(settings.kindPanel ?? '').trim(),
  };
  // «3D-Haus anzeigen» in den Einstellungen, je Person beim Hub
  // (hooks/usePrefs.ts): Nur ein ausdrückliches Aus blendet aus - fehlt
  // der Wert, oder sind die Einstellungen noch unterwegs, ist das Haus
  // da wie für alle, die den Schalter nie angefasst haben.
  const hausAusgeblendet = eigenePrefs.haus3dAus === true;
  const hausPlatz = hausOrt({
    ...hausLage,
    leiste: width >= breakpoints.rail,
    ausgeblendet: hausAusgeblendet,
  });
  // Wo dieses Gerät daheim ist: die Startseite, im Kindermodus die
  // Familie - und mit «Mit dem 3D-Haus öffnen» das 3D-Haus, sofern die
  // Person es hat. Dieselbe Antwort für das Öffnen (oben), die Rückkehr
  // des Wandpanels (gleich darunter) und das Ausweichen (`hausAus`).
  const heimat = hausHeimat({
    hausStart: !!settings.hausStart,
    imRahmen: hausRahmen,
    ort: hausPlatz,
    kindPanel: hausLage.kindPanel,
  });

  // Zurück nach Hause, wenn drei Minuten niemand tippt. Am
  // Gemeinschaftsgerät genauso wie am Wandpanel - und dabei fällt der
  // Riegel wieder zu: Eine offene Einkaufsliste soll nicht im Flur
  // stehen bleiben, bloss weil vorhin jemand das Passwort kannte.
  //
  // Nicht während des Kochens, Klingelns oder Grillens (Punkt 582 der
  // Werkbank, lib/rueckkehr.ts): Wer mit Teig an den Händen im Rezept
  // blättert, tippt drei Minuten lang nichts - und fand dann die
  // Startseite vor. Und was darüber offen liegt (Fernbedienung,
  // Grillblatt, Musik), geht mit zu: Sonst deckte es die Startseite zu,
  // zu der man gerade zurückgekehrt ist.
  useTakt(
    () => {
      if (darfZurueck(Date.now(), lastTouch, blattstapel.haeltWach)) {
        // «Zuhause» ist nicht für jedes Gerät die Startseite: im
        // Kindermodus die Kinderseite, mit «Mit dem 3D-Haus öffnen» das
        // 3D-Haus (`heimat`, oben). Steht das Panel schon dort, bleibt
        // der Abschnitt unberührt - der Takt schlägt alle dreissig
        // Sekunden wieder, und im 3D-Haus hängt daran ein Rahmen mit
        // einer ganzen Seite, die nicht neu laden soll
        // (lib/rueckkehr.ts, `rueckkehrWechsel`).
        const ziel = rueckkehrWechsel(section, heimat);
        if (ziel) setSection(ziel);
        setEditing(false);
        setRoom(ALL_ROOMS);
        setRiegelBis(0);
        setRiegelModul(null);
        allesZu();
      }
    },
    panelArtig ? 30000 : null
  );

  // Die Favoriten sind persönlich: Was Stefan jeden Abend braucht, ist
  // für Livia nur eine Kachel im Weg. Lange stand der Stern am Gerät auf
  // dem Hub und galt damit für alle – diese Sterne bleiben der
  // Startbestand für jeden, der noch keine eigene Liste hat. Der erste
  // eigene Stern (setzen oder lösen) schreibt die Liste beim Benutzer
  // fest; die alten Sterne am Gerät bleiben unangetastet stehen, damit
  // die Übernahme bei den anderen genauso funktioniert.
  const favorites = useMemo(
    () => eigenePrefs.favorites ?? favoritenVon(entities),
    [eigenePrefs.favorites, entities]
  );
  // Festgehalten und nicht je Rendern neu: `prefs.locked ?? []` ist bei
  // jedem Durchlauf eine andere leere Liste, und die hängt an den
  // Abhängigkeiten von guardedCommand - der wurde damit auch neu, und
  // mit ihm alles, was ihn weiterreicht. Ein Kachelraster, das sich bei
  // jedem Tastendruck neu aufbaut, ist genau der Fehler, den die
  // Browser-Probe an der Fernbedienung misst.
  const hidden = useMemo(() => prefs.hidden ?? [], [prefs.hidden]);
  const locked = useMemo(() => prefs.locked ?? [], [prefs.locked]);
  // Zählt in der «3 an» oben nicht mit – bleibt aber auf der Startseite
  // stehen. Zwei verschiedene Listen, siehe lib/zaehlung.ts.
  const ungezaehlt = useMemo(() => prefs.ungezaehlt ?? [], [prefs.ungezaehlt]);

  // Einmalige Übernahme der alten, gerätelokalen Favoriten. Danach wird
  // die lokale Liste geleert, damit dieselben Sterne nicht bei jedem
  // Start erneut losgeschickt werden.
  const uebernommen = useRef(false);
  useEffect(() => {
    if (uebernommen.current) return;
    const alte = zuUebernehmen(settings.favorites, entities);
    if (alte.length === 0) {
      // Nichts zu tun - aber wenn lokal noch etwas steht, obwohl der Hub
      // schon Favoriten kennt, ist es Altlast und darf weg.
      if ((settings.favorites ?? []).length > 0 && entities.length > 0) {
        uebernommen.current = true;
        onSaveSettings({ ...settings, favorites: [] });
      }
      return;
    }
    uebernommen.current = true;
    alte.forEach((id) => setEntityMeta(id, { favorite: true }));
    onSaveSettings({ ...settings, favorites: [] });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [entities.length]);

  /**
   * Ein gesperrtes Gerät schaltet nur nach ausdrücklicher Rückfrage.
   *
   * Zentral hier und nicht in der Kachel: So greift die Sperre auf jedem
   * Weg – Kachel, Raumfliese, Schnellzugriff –, statt an der einen Stelle
   * zu fehlen, an die niemand gedacht hat.
   */
  const guardedCommand = useCallback(
    async (entityId: string, command: string, data?: CommandData) => {
      const entity = entities.find((item) => item.id === entityId);
      if (entity && locked.includes(entityId) && SWITCHING.has(command)) {
        setConfirm({ entity, command, data });
        return;
      }
      // Face ID vor dem Aufschliessen und Entschärfen, wenn eingeschaltet.
      // Das ist eine Hürde vor dem Absenden, kein Ersatz für Rechte oder
      // die Alarm-PIN - der Hub prüft beides weiterhin selbst.
      if (prefs.bioLock && needsCheck(command, entity?.kind)) {
        const erlaubt = await confirmBiometrie(command);
        if (!erlaubt) return;
      }
      // Entschärfen mit PIN: Der Alarm-Bildschirm hat ein eigenes Feld,
      // führt aber über «Einstellungen» und steht damit nur der
      // Besitzerin offen. Über die Kachel kam bisher eine Absage vom Hub
      // statt eines Feldes.
      if (entity && verlangtPin(entity, command, !!user?.shared, data?.pin)) {
        setPinAsk({ entity, command, data });
        return;
      }
      // Erst zählen, dann schalten: Die Zählung speist die Sortierung
      // «meistbenutzter Raum zuoberst» (lib/raumnutzung.ts) - und je
      // Gerät und Tageszeit die gelernte Kachel-Reihenfolge
      // (lib/kachellernen.ts).
      zaehleRaum(entity?.room);
      zaehleKachel(entityId);
      sendCommand(entityId, command, data);
    },
    [
      entities,
      locked,
      sendCommand,
      prefs.bioLock,
      user?.shared,
      zaehleRaum,
      zaehleKachel,
    ]
  );

  /**
   * Eine Durchsage von der Startseite aus – hinter der Favoritenkachel.
   *
   * Hier und nicht in der Übersicht: Die weiss vom Hub nichts, sie
   * bekommt Befehle als Funktionen gereicht. Wer nicht schalten darf,
   * bekommt gar keine Funktion und damit auch keine Kachel.
   */
  const sendeDurchsage = useCallback(
    async (text: string, speakers: string[], volume: number) =>
      hub.post<{ sent?: string[]; errors?: string[] }>(
        '/api/broadcast',
        { text, speakers, volume },
        { still: true }
      ),
    [hub]
  );

  /**
   * Dasselbe mit der eigenen Stimme – die Aufnahme geht roh hinüber.
   *
   * Als JSON wäre sie base64-verpackt um ein Drittel grösser, und der
   * Umweg brächte nichts, was der Content-Type des Blobs nicht auch
   * sagt. Die Empfänger stehen darum in der Adresse.
   */
  const sendeSprachnotiz = useCallback(
    async (aufnahme: Blob, speakers: string[], volume: number) =>
      hub.roh<{ sent?: string[]; errors?: string[] }>(
        `/api/broadcast/voice?speakers=${encodeURIComponent(speakers.join(','))}&volume=${volume}`,
        aufnahme,
        { still: true }
      ),
    [hub]
  );

  /**
   * Der Anrufbeantworter des Hauses (Punkt 259 der Werkbank): dieselbe
   * Aufnahme, aber hinterlegt statt abgespielt - wer als Nächstes
   * heimkommt, hört sie. Dazu der Stand («liegt schon etwas?») und das
   * Zurückziehen. Alles drei nur gereicht, wenn geschaltet werden darf -
   * wie bei der Sprachnotiz.
   */
  const hinterlegeHeimgruss = useCallback(
    async (aufnahme: Blob, speakers: string[], volume: number) =>
      hub.roh<{ message?: HeimgrussStand | null }>(
        `/api/heimgruss/voice?speakers=${encodeURIComponent(speakers.join(','))}&volume=${volume}`,
        aufnahme,
        { still: true }
      ),
    [hub]
  );
  const holeHeimgrussStand = useCallback(
    async () =>
      (await hub.get<{ message?: HeimgrussStand | null }>('/api/heimgruss', { still: true }))
        .message ?? null,
    [hub]
  );
  const zieheHeimgrussZurueck = useCallback(async () => {
    await hub.del('/api/heimgruss', { still: true });
  }, [hub]);

  // Abkürzungen aus dem Widget und von NFC-Aufklebern: homepilot://door
  // öffnet die Türe (mit Rückfrage), //alloff und //alarm springen an die
  // passende Stelle, //scene/<id> löst eine Szene aus und //entity/<id>
  // schaltet ein Gerät.
  //
  // Kein blindes Schalten aus dem Sperrbildschirm heraus: Schlösser
  // bekommen immer die Rückfrage, alles andere geht durch
  // guardedCommand - dieselbe Hürde wie beim Antippen einer Kachel,
  // samt Sperre und Face ID. Ein Widget-Knopf darf nicht mehr dürfen als
  // die App selbst.
  //
  // Steht hier unten und nicht weiter oben, weil er guardedCommand
  // braucht: Ein useEffect, dessen Abhängigkeit noch gar nicht angelegt
  // ist, wirft beim ersten Zeichnen.
  // Der Start-Link wird genau einmal *ausgeführt* - nicht einmal
  // *angefasst*. Der Unterschied ist der ganze Fehler, der hier stand:
  // Beim Kaltstart über den Widget-Knopf läuft der Handler, bevor die
  // Geräte geladen sind - die Türe war «nicht gefunden», und es blieb
  // beim blossen Öffnen der App. Und weil der Effekt bei jeder
  // Geräteänderung neu lief, holte er den Start-Link danach immer
  // wieder hervor: Wer die Rückfrage wegtippte, bekam sie beim nächsten
  // Zustands-Update erneut. Jetzt gilt: erledigt erst, wenn wirklich
  // gehandelt wurde - bis dahin wird mit jedem Laden neu probiert.
  const startLinkErledigt = useRef(false);
  // Derselbe Weg für die Kurzbefehle am App-Symbol: Sie tragen dieselben
  // homepilot://-Adressen, und was für den Widget-Knopf gilt, gilt für
  // sie - ein Kurzbefehl darf nicht mehr dürfen als die App.
  const adresseAusfuehren = useRef<(url: string) => void>(() => {});
  useEffect(() => {
    /** Führt den Link aus. `true` heisst: erledigt (auch «kenne ich
     *  nicht» ist erledigt) - `false`: die Daten fehlen noch, später
     *  noch einmal. */
    const handle = (url: string | null): boolean => {
      if (!url || !url.startsWith('homepilot://')) return true;
      const [what, ...rest] = url.replace('homepilot://', '').split(/[/?]/);
      const id = rest.length > 0 ? decodeURIComponent(rest.join('/')) : '';
      if (what === 'door') {
        const door =
          entities.find(
            (entity) => entity.kind === 'lock' && entity.commands.includes('open_door')
          ) ?? entities.find((entity) => entity.kind === 'lock');
        if (!door) return entities.length > 0;
        setSection('home');
        const befehl = door.commands.includes('open_door') ? 'open_door' : 'unlatch';
        // Wer die Nachfrage abgestellt hat, meint sie überall - auch auf
        // dem Weg vom Sperrbildschirm hierher. Vorher fragte dieser Pfad
        // immer, und die Einstellung «Fragt die Türe vor dem Öffnen
        // nach» galt nur für die Kachel. Gerätesperre und Face ID
        // bleiben: guardedCommand prüft beide, wie bei jedem Tipp.
        if (mayOpenDirectly(befehl, prefs.doorConfirm)) {
          guardedCommand(door.id, befehl);
        } else {
          setConfirm({ entity: door, command: befehl });
        }
      } else if (what === 'alloff') {
        setSection('home');
        setRoom(ALL_ROOMS);
        // Der Knopf hiess «Alles aus» – dann soll auch die Rückfrage
        // dazu aufgehen, nicht bloss die Raumübersicht. Vorher tippte
        // man, nichts passierte, und man tippte nochmal.
        setAllOffSignal((n) => n + 1);
      } else if (what === 'alarm') {
        setSection('alarm');
      } else if (what === 'brand') {
        // Von der Brand-Live-Karte (Punkt 604 der Werkbank): in den
        // Bereich der Brandmeldeanlage, nicht zur Einbruchanlage - die
        // Karte sagte vorher «Alarmanlage» und sprang dorthin.
        setSection('brand');
      } else if (what === 'raum' && id) {
        // Von der Live-Aktivität eines Geräts (Geschirrspüler → Küche,
        // Waschmaschine → Waschküche): in den Raum, in dem es steht.
        // Den Namen schickt der Hub kodiert mit (core/livekarten.py,
        // raum_url); entschlüsselt ist er oben schon.
        if (!entities.some((entity) => imRaum(entity, id))) return entities.length > 0;
        setSection('home');
        setRoom(id);
      } else if (what === 'fernbedienung' && id) {
        // Von der Fernseher-Live-Karte: die Fernbedienung genau dieses
        // Geräts, nicht bloss sein Raum - wer auf die Karte tippt, will
        // umschalten, nicht nachsehen. Der Raum kommt trotzdem darunter
        // auf: Nach dem Schliessen steht man am richtigen Ort.
        const tv = entities.find((item) => item.id === id);
        if (!tv) return entities.length > 0;
        setSection('home');
        if (tv.room) setRoom(tv.room);
        setRemoteFuer(tv.id);
      } else if (what === 'grill' && id) {
        // Von der Grill-Live-Karte und von der Grill-Push (Punkt 555):
        // in den Raum des Geräts und das Blatt gleich auf. Wer beim
        // Grillen aufs Telefon tippt, will die Kerntemperatur sehen,
        // nicht eine Raumübersicht mit einer Kachel darin.
        const grill = entities.find((item) => item.id === id);
        if (!grill) return entities.length > 0;
        setSection('home');
        if (grill.room) setRoom(grill.room);
        setGrillBlattFuer(grill.id);
      } else if (what === 'erinnerung') {
        // Von der Erinnerungs-Karte (Punkt 606 der Werkbank): Das
        // Vollbild für Fälliges legt sich von selbst über jede Seite
        // (ErinnerungOverlay), sobald die Liste geladen ist - hier
        // bleibt nur, die App auf die Startseite zu holen. Ist die
        // Erinnerung inzwischen quittiert, steht eben nichts davor.
        setSection('start');
      } else if (what === 'timer') {
        // Die Karte des Küchen-Timers: Er wohnt in der Küche (die
        // Kachel steht nur dort). Die Adresse schickte der Hub schon
        // immer - sie führte bisher bloss nirgendwohin.
        const kueche = entities
          .map((entity) => entity.room)
          .find((name): name is string => !!name && istKueche(name));
        if (!kueche) return entities.length > 0;
        setSection('home');
        setRoom(kueche);
      } else if (what === 'scene' && id) {
        if (!scenes.some((scene) => scene.id === id)) return scenes.length > 0;
        setSection('start');
        activateScene(id);
      } else if (what === 'entity' && id) {
        const entity = entities.find((item) => item.id === id);
        if (!entity) return entities.length > 0;
        setSection('start');
        if (entity.kind === 'lock') {
          // Ein Schloss fragt nach - ausser die Nachfrage ist
          // ausdrücklich abgestellt (dieselbe Regel wie oben bei
          // «door»; Gerätesperre und Face ID prüft guardedCommand).
          const befehl = entity.commands.includes('open_door') ? 'open_door' : 'unlatch';
          if (mayOpenDirectly(befehl, prefs.doorConfirm)) {
            guardedCommand(entity.id, befehl);
          } else {
            setConfirm({ entity, command: befehl });
          }
          return true;
        }
        const command = widgetCommand(entity);
        if (command) guardedCommand(entity.id, command);
      }
      return true;
    };
    adresseAusfuehren.current = (url: string) => {
      handle(url);
    };
    // Kein Start-Link ist der Normalfall - dann startet die App normal.
    if (!startLinkErledigt.current) {
      Linking.getInitialURL()
        .then((url) => {
          if (!startLinkErledigt.current && handle(url)) {
            startLinkErledigt.current = true;
          }
        })
        .catch(() => {});
    }
    // Ereignisse (App lief schon) kommen genau einmal - jedes zählt.
    const subscription = Linking.addEventListener('url', (event) => handle(event.url));
    return () => subscription.remove();
  }, [
    entities,
    scenes,
    activateScene,
    guardedCommand,
    prefs.doorConfirm,
    // Setzer aus useBlaetter - fest, aber der Prüfer weiss das nicht.
    setRemoteFuer,
    setGrillBlattFuer,
  ]);

  const toggleIn = (list: string[], id: string) =>
    list.includes(id) ? list.filter((item) => item !== id) : [...list, id];

  // Gäste sehen nur die freigegebenen Bereiche in der Navigation.
  const hiddenSections = useMemo<Section[]>(() => {
    // Kindermodus: Das Tablet im Kinderzimmer zeigt nur die Familie
    // (dort landet man auf der Kinderseite) - kein Alarm, keine Storen,
    // kein Rest der Wohnung. Die Einstellungen bleiben, sonst käme man
    // am Gerät nie wieder aus dem Modus heraus.
    if ((settings.kindPanel ?? '').trim()) {
      return ['start', 'home', 'light', 'covers', 'cameras', 'haus3d', 'beamer'];
    }
    const result: Section[] = [];
    // Ohne Kameras kein Kamera-Reiter – ein leerer Bereich hilft niemandem.
    if (!entities.some((entity) => entity.kind === 'camera')) result.push('cameras');
    // Das 3D-Haus (Punkt 782) ist nur dort ein Reiter, wo die Leiste
    // senkrecht steht - unten auf dem Telefon ist für einen neunten kein
    // Platz, dort ist es ein Punkt in den Einstellungen. Gäste bekommen
    // es gar nicht (der Hub lehnt sie ab), und wer es für sich
    // ausgeblendet hat, auch nicht («3D-Haus anzeigen»). Weil die Liste
    // zum Ordnen der Reiter aus derselben Quelle gebaut wird, fehlt es
    // dann auch dort.
    if (hausPlatz !== 'reiter') result.push('haus3d');
    if (!user || user.role !== 'gast') return result;
    const features = user.features ?? [];
    if (!features.includes('raeume')) result.push('home');
    if (!features.includes('licht')) result.push('light');
    if (!features.includes('storen')) result.push('covers');
    if (!features.includes('familie')) result.push('family');
    if (!features.includes('kameras')) result.push('cameras');
    // Der Beamer ist kein Lichtschalter: Wer ihn umstellt, unterbricht
    // jemandes Film. Gäste sehen den Reiter nicht (und der Hub lehnt ab).
    result.push('beamer');
    return result;
  }, [user, entities, settings.kindPanel, hausPlatz]);

  // Der Kindermodus zwingt die Ansicht auf die Familie: Beim Start und
  // wenn jemand den Modus gerade einschaltet - alles andere ist auf
  // diesem Gerät ja ausgeblendet. Die Einstellungen bleiben begehbar.
  const kindPanelName = (settings.kindPanel ?? '').trim() || null;
  useEffect(() => {
    if (!kindPanelName) return;
    setSection((bisher) =>
      // Auch das 3D-Haus (Punkt 782): Wird das Tablet dort in den
      // Kindermodus geschaltet, bliebe es sonst auf einem Abschnitt
      // stehen, den es auf diesem Gerät gar nicht mehr gibt.
      (
        ['start', 'home', 'light', 'covers', 'cameras', 'haus3d', 'beamer'] as Section[]
      ).includes(bisher)
        ? 'family'
        : bisher
    );
  }, [kindPanelName]);

  // Niemand bleibt im 3D-Haus stehen, das es für ihn nicht gibt (Punkt
  // 782). Hinein kommt man auch ohne Reiter: «Da weitermachen, wo man
  // war» (oben) merkt sich den Abschnitt am Gerät, nicht an der Person.
  // Meldet sich nach dem Besitzer ein Gast an, stünde er sonst im Rahmen
  // vor der Absage des Hubs, und in der Leiste wäre nichts gewählt - an
  // der Probe im Browser aufgefallen. Als Wirkung und nicht beim
  // Wiederaufnehmen selbst entschieden: Wer hier steht, weiss die App
  // erst, wenn der Hub es sagt (bis dahin gilt die Person aus dem
  // Zwischenspeicher). Die Regel steht in lib/haus3d.ts.
  //
  // Derselbe Weg für «3D-Haus anzeigen»: Ein Gerät mit «Mit dem 3D-Haus
  // öffnen» macht im Haus auf, bevor die persönlichen Einstellungen da
  // sind - hat die Person es ausgeblendet, landet sie von hier aus auf
  // der Startseite.
  const hausAus = hausAusweg(section, hausPlatz, !!kindPanelName);
  useEffect(() => {
    if (hausAus) setSection(hausAus);
  }, [hausAus]);

  // Die Seitenhilfe geht beim allerersten Besuch eines Bereichs von
  // selbst auf, statt nur auf Antippen des Fragezeichens (Punkt 672 der
  // Werkbank). Erst warten, bis die persönlichen Einstellungen wirklich
  // da sind - sonst hielte ein noch leerer Stand jeden Bereich für nie
  // besucht und öffnete die Hilfe bei jedem Neustart erneut.
  //
  // Und nicht für einen Abschnitt, den die App im selben Augenblick
  // verlässt (`hausAus`, gleich darüber): Ein Gerät mit «Mit dem 3D-Haus
  // öffnen» macht im Haus auf, bevor die persönlichen Einstellungen da
  // sind. Wer das Haus ausgeblendet hat, bekäme sonst dessen Hilfe als
  // «gezeigt» vermerkt - und das Blatt stünde dann offen über der
  // Startseite, mit der Hilfe von dort. Deshalb steht diese Wirkung
  // **unter** `hausAus` und nicht bei den Einstellungen weiter oben: Sie
  // muss die Antwort kennen, bevor sie fragt.
  useEffect(() => {
    if (!eigenGeladen) return;
    if (seitenhilfe) return;
    if (!hilfeGehtVonSelbstAuf(section, eigenePrefs.seitenhilfeGezeigt, hausAus !== null)) return;
    setSeitenhilfeGezeigt(alsGezeigtVermerken(eigenePrefs.seitenhilfeGezeigt, section));
    setSeitenhilfe(true);
  }, [
    eigenGeladen,
    section,
    seitenhilfe,
    hausAus,
    eigenePrefs.seitenhilfeGezeigt,
    setSeitenhilfeGezeigt,
    setSeitenhilfe,
  ]);

  // Nicht «eine Kamera, die klingelt», sondern «was gerade klingelt».
  // Die Haustüre ist hier eine Ring-Gegensprechanlage, und die legt der
  // Hub als Türe an – die alte Suche nach kind === 'camera' ging genau
  // an ihr vorbei, und das Vollbild kam nie.
  const klingeltJetzt = klingeltGerade(entities);
  const ringKey = klingeltJetzt
    ? `${klingeltJetzt.id}:${klingeltJetzt.state.last_ring ?? ''}`
    : null;
  // Wer auf die Nachricht getippt hat, meint das Gerät aus der
  // Nachricht - auch wenn das Läuten inzwischen vorbei ist und
  // `klingeltGerade` deshalb nichts mehr findet. Ohne Kennung (ältere
  // Nachricht) die zuletzt klingelnde Türe, sonst gar keine.
  const getippteKlingel = useMemo(() => {
    if (klingelTap === null) return undefined;
    return (
      entities.find((entity) => entity.id === klingelTap) ??
      entities.find((entity) => entity.state?.last_ring)
    );
  }, [klingelTap, entities]);
  const klingelt = klingeltJetzt ?? getippteKlingel;
  const klingelKamera = useMemo(
    () => klingelBild(entities, klingelt),
    [entities, klingelt]
  );
  // Wer klingelt, muss durch zwei Türen: unten die Haustüre, oben die
  // Wohnungstüre – und die obere kann zweierlei, aufschliessen und
  // öffnen. Alle drei Handgriffe gehören auf diesen einen Bildschirm.
  const klingelWege = useMemo(
    () => klingelAktionen(entities, klingelt),
    [entities, klingelt]
  );

  const hasRail = width >= breakpoints.rail;
  const hasSidePanel = width >= breakpoints.sidePanel;
  // Auf dem knapperen Tablet etwas schmaler, damit dem Hauptbereich genug
  // bleibt: 1024 minus Navigationsleiste minus Spalte sind sonst keine
  // 600 Punkte für die Kacheln.
  const panelWidth = width >= 1100 ? PANEL_WIDTH : 300;
  // Aus der gemessenen Fläche, nicht aus der Fensterbreite: Bis hierher
  // entschied «ab 380 Punkten zwei Spalten» am Fenster, gerechnet wurde
  // aber mit `gridWidth`. Zwei Zahlen für dieselbe Frage – und die
  // Schwelle lag genau zwischen den Geräten: iPhone Max zweispaltig,
  // jedes kleinere einspaltig. Kameras brauchen mehr Fläche und
  // bekommen darum weniger Spalten (siehe lib/raster).
  // Wie eng die Kacheln stehen, hängt am Gerät (lib/dichte.ts): Am
  // Wandtablet liest man aus zwei Metern, auf dem Sofa will man die
  // Wohnung auf einen Blick. Kameras bleiben davon unberührt - ihr
  // Vorschaubild braucht seine 260 Punkte, egal was jemand einstellt.
  const dichte = useMemo(() => masse(dichteLesen(settings.dichte)), [settings.dichte]);
  const columns = spalten(
    gridWidth,
    section === 'cameras'
      ? { mindest: KAMERA_MINDEST, hoechstens: 2 }
      : {
          mindest: dichte.mindest,
          luecke: dichte.luecke,
          hoechstens: hoechstSpalten(gridWidth, dichte.luecke),
        }
  );
  const cardWidth =
    gridWidth > 0 ? kachelBreite(gridWidth, columns, dichte.luecke) : undefined;

  // Räume in der Reihenfolge aus der config.yaml (meistgenutzte zuerst),
  // nicht alphabetisch. Räume mit Geräten, die (noch) nicht in der Config
  // stehen, kommen hinten dran, damit nie eines verlorengeht.
  const rooms = useMemo(() => {
    // Jedes Zimmer, für das ein Gerät zählt - nicht nur sein Standort
    // (Punkt 539). Sonst fehlte das Esszimmer, dessen einziges Gerät
    // der Klimafühler von nebenan ist: Er stünde in der Klimaübersicht
    // unter «Esszimmer», eine Raumkachel dafür gäbe es aber nicht.
    const withDevices = new Set(entities.flatMap(raeumeVon));
    const ordered = roomOrder.filter((name) => withDevices.has(name));
    const extra = Array.from(withDevices)
      .filter((name) => !roomOrder.includes(name))
      .sort((a, b) => a.localeCompare(b));
    const named = raeumeSortiert([...ordered, ...extra], prefs.order?.raeume);
    // Wer es eingeschaltet hat, bekommt den meistbedienten Raum
    // zuoberst - «Alle» bleibt davor, es ist kein Raum.
    const sortiert = eigenePrefs.raumNutzung
      ? nutzungsReihenfolge(named, raumZaehler, now.getTime())
      : named;
    return sortiert.length > 0 ? [ALL_ROOMS, ...sortiert] : [];
  }, [entities, roomOrder, prefs.order?.raeume, eigenePrefs.raumNutzung, raumZaehler, now]);

  /**
   * Der Weg zu dem, was eine Nachricht meint.
   *
   * Eine Stelle für alle fünfundzwanzig Meldungen, statt einer Regel je
   * Meldung: Was wohin gehört, sagt der Hub in der Nachricht selbst
   * (lib/pushziel.ts). Die App muss dafür nichts über Wassermelder
   * wissen - nur, wie man zu einem Raum kommt.
   *
   * Beim Zeichnen zugewiesen und nicht als Callback: Der Weg braucht
   * Räume und Geräte, die weiter oben noch nicht stehen, und der
   * Tipp-Haken bekommt so immer den frischen Stand.
   */
  zumZiel.current = (ziel: Ziel) => {
    switch (ziel.art) {
      // Was offen steht, zeigt die Karte auf der Startseite - eine
      // eigene Seite dafür gibt es nicht.
      case 'start':
      // falls through
      case 'offen':
        setSection('start');
        return;
      case 'bereich':
        setSection(ziel.bereich);
        return;
      case 'raum':
        setSection('home');
        setRoom(ziel.raum);
        return;
      case 'kamera':
        setFullscreen(ziel.entityId);
        return;
      case 'geraet': {
        const geraet = entities.find((entity) => entity.id === ziel.entityId);
        // Eine Kamera zeigt man gross; alles andere steht in seinem
        // Raum, und dort sieht man es im Zusammenhang.
        if (geraet?.kind === 'camera') {
          setFullscreen(geraet.id);
          return;
        }
        // Und der Grill genauso (Punkt 555): «Fühler 2 ist so weit»
        // beantwortet man, indem man die Kerntemperatur ansieht - nicht,
        // indem man in einer Raumübersicht die richtige Kachel sucht.
        if (geraet && istGrill(geraet)) {
          setSection('home');
          if (geraet.room) setRoom(geraet.room);
          setGrillBlattFuer(geraet.id);
          return;
        }
        if (geraet?.room) {
          setSection('home');
          setRoom(geraet.room);
          return;
        }
        setSection('devices');
        return;
      }
      case 'familie':
        setSection('family');
        setFamilienModul(ziel.modul);
        return;
      case 'batterien':
        setSection('devices');
        setBatterienOffen(true);
        return;
      case 'sorgen':
        setSorgenOffen(true);
        return;
      case 'timer': {
        // Der Timer steht in der Küche - dort, wo die Nudeln aufgesetzt
        // sind, nicht in einer Liste.
        const kueche = rooms.find((name) => istKueche(name));
        if (kueche) {
          setSection('home');
          setRoom(kueche);
        } else {
          setSection('start');
        }
        return;
      }
      case 'klingel':
        setKlingelTap(ziel.entityId ?? '');
        return;
      case 'route':
        // «Jetzt losfahren» (Punkt 586): Die Karten-App mit dem Ziel -
        // derselbe Weg wie der Routenknopf im Termin-Fenster.
        Linking.openURL(appleMapsRoute(ziel.ort)).catch(() => {});
        return;
    }
  };

  // Alle vergebenen Gruppennamen – für die Auswahl im Anpassen-Modus.
  const groupNames = useMemo(
    () =>
      Array.from(
        new Set(entities.map((entity) => entity.group).filter(Boolean) as string[])
      ).sort((a, b) => a.localeCompare(b)),
    [entities]
  );

  // Aktuelle Wetterlage aus dem Wetter-Gerät – für den Himmel hinter den
  // Storen-Fenstern. Fehlt das Gerät, bleibt es sonnig.
  const sky = useMemo(() => {
    const weather = entities.find((entity) => entity.kind === 'weather');
    const grund = weather?.state?.state;
    return skyFromIcon(weather?.state?.icon, grund == null ? undefined : String(grund));
  }, [entities]);

  // „Licht“ und „Storen“ zeigen genau eine Geräteart, „Geräte“ bewusst
  // alles – jeweils unabhängig vom gewählten Raum.
  const base =
    section === 'light'
      ? entities.filter((entity) => entity.kind === 'light')
      : section === 'covers'
        ? entities.filter((entity) => entity.kind === 'cover')
        : section === 'cameras'
          ? entities.filter((entity) => entity.kind === 'camera')
          : entities;
  const inRoom =
    section !== 'home' || room === ALL_ROOMS
      ? base
      : room === NO_ROOM
        ? base.filter((entity) => !entity.room)
        : base.filter((entity) => imRaum(entity, room));

  // Welcher Raum steht offen? Nur dann bekommt die Spalte rechts die Box
  // dieses Raums. «Weitere» (alles ohne Raum) ist keiner: Eine Karte
  // «Weitere» über einer Box, die irgendwo steht, sagt nichts.
  const offenerRaum =
    section === 'home' && room !== ALL_ROOMS && room !== NO_ROOM ? room : null;
  // Die Musik des Raums steht oben im Raumkopf - deshalb hier nicht
  // noch einmal zwischen den Lampen.
  const raumBoxen = musikboxenImRaum(inRoom, offenerRaum);
  // Zur Wahl stehen dieselben Boxen und Quellen wie auf der Startseite;
  // **vorgewählt** ist die Box dieses Zimmers. Beides gehört zusammen:
  // Wer im Wohnzimmer steht, will dort hören - und wer die Playlist
  // trotzdem in die Küche schieben will, soll dafür nicht auf die
  // Startseite zurück (hooks/useMusikwahl.ts).
  //
  // Der Raumname als Schlüssel: Beim Wechsel ins nächste Zimmer gilt
  // wieder dessen Vorwahl, statt der Box, die man nebenan angetippt hat.
  //
  // Ohne offenes Zimmer (die Raumliste) gibt es keine naheliegende Box -
  // dann gilt, wie auf der Startseite, die Lautsprechergruppe fürs ganze
  // Haus als Vorwahl. Dieselbe Namenserkennung wie dort
  // (components/SidePanel.tsx).
  const hausbox = useMemo(
    () => entities.filter(istMusikbox).find((box) => /wohnung/i.test(box.name))?.name ?? null,
    [entities]
  );
  const musik = useMusikwahl(
    entities,
    guardedCommand,
    pickPlayer(raumBoxen),
    room,
    offenerRaum ? null : hausbox
  );
  // Der Medienplayer steht nur, wo das Zimmer eine eigene Box hat.
  // Sonst wäre es die Musik des Nachbarzimmers im Kopf dieses Zimmers -
  // und genau das soll er nicht sein.
  const kopfSpieler = raumBoxen.length > 0 ? musik.player : undefined;
  /**
   * Derselbe Player oben auf der Raumliste - neben der Begrüssung.
   *
   * Im Zimmer steht er seit Punkt 275 im Raumkopf; auf der Raumliste
   * stand er in der Spalte rechts, und die ist dort weg (Punkt 507).
   * Im Kopf kostet er keine Kachelspalte: Neben «Guten Morgen, Stefan»
   * lag ohnehin nichts als Luft.
   *
   * Nur ab Tablet-Breite. Auf dem Telefon läge er über den Raumkacheln
   * und schöbe sie unter den Rand - genau der Grund, aus dem die Spalte
   * dort nie stand.
   */
  const grussSpieler =
    section === 'home' && room === ALL_ROOMS && hasRail && darfSchalten
      ? musik.player
      : undefined;

  // Ausgeblendete und in einer Leuchte aufgegangene Spots verschwinden
  // aus den Alltagsansichten, bleiben aber unter „Geräte“ sichtbar –
  // sonst käme man nie wieder an sie heran, und beim Ausrichten nach dem
  // Einbau braucht man den einzelnen Spot.
  const shown =
    (section === 'home' ||
      section === 'light' ||
      section === 'covers' ||
      section === 'cameras') &&
    !editing
      ? inRoom.filter(
          (entity) =>
            !hidden.includes(entity.id) &&
            !entity.combined_into &&
            // Die Wetter-Kachel schweigt, solange die Warnung oben in
            // der Begrüssungskarte steht: Zweimal derselbe Satz auf
            // einer Seite sieht aus, als wären es zwei Sachen
            // (lib/warnzeile.ts). Ohne Warnung bleibt sie - «Keine
            // Warnungen» steht sonst nirgends.
            !warnungSchonOben(entity) &&
            // Beim Anpassen bleibt sie stehen: Wer Kacheln ordnet oder
            // ausblendet, muss sie greifen können.
            !raumBoxen.some((box) => box.id === entity.id)
        )
      : inRoom;

  // Favoriten zuerst, dann was gerade läuft, dann der Rest.
  const byFavorite = (a: Entity, b: Entity) =>
    Number(favorites.includes(b.id)) - Number(favorites.includes(a.id));
  // Welche Ansicht hat gerade eine eigene Reihenfolge? Räume je Raum,
  // die Geräteart-Seiten je Seite. «Alle» auf der Startseite bewusst
  // nicht: Dort gruppiert die Ansicht selbst.
  // Die Geräteseite hat keine mehr (Punkt 759): Sie ist eine Liste nach
  // Raum oder Art, und gezogen wird dort, wo man die Reihenfolge sieht.
  const orderScope =
    section === 'light'
        ? 'light'
        : section === 'covers'
          ? 'covers'
          : section === 'home' && room !== ALL_ROOMS
            ? `room:${room}`
            : null;
  // Selbst gezogene Reihenfolge – je Benutzer auf dem Hub gespeichert.
  // Die alte, nur lokal gespeicherte Geräte-Reihenfolge bleibt als
  // Rückfalloption, bis einmal neu gezogen wurde.
  const orderIds = (orderScope ? prefs.order?.[orderScope] : undefined) ?? [];
  const orderIndex = new Map(orderIds.map((id, i) => [id, i]));
  const byOrder = (a: Entity, b: Entity) => {
    const ai = orderIndex.has(a.id) ? (orderIndex.get(a.id) as number) : Infinity;
    const bi = orderIndex.has(b.id) ? (orderIndex.get(b.id) as number) : Infinity;
    return ai !== bi ? ai - bi : a.name.localeCompare(b.name);
  };
  // Suchfeld der Geräteliste: sucht über Name, Raum, Gruppe und Integration,
  // damit «Küche», «Storen Süd» oder «hue» genauso finden wie der Gerätename.
  const needle = query.trim().toLowerCase();
  const searching = section === 'devices' && needle.length > 0;
  const vorgefiltert =
    section === 'devices' && deviceFilter
      ? shown.filter((entity) => passtFilter(entity, deviceFilter, hidden))
      : shown;
  const found = searching
    ? vorgefiltert.filter((entity) =>
        [
          entity.name,
          entity.room ?? '',
          entity.group ?? '',
          entity.integration,
          // Auch über die Art – dieselbe Regel wie in der Geräteauswahl
          // der Abläufe: «Saugroboter» findet ihn, ohne dass man wissen
          // muss, dass er «Rosa» heisst. Zwei gleich aussehende
          // Suchfelder, die verschieden können, sind schlimmer als eines,
          // das wenig kann.
          deviceKindLabel(entity),
        ]
          .join(' ')
          .toLowerCase()
          .includes(needle)
      )
    : vorgefiltert;

  // Hat ein Raum eine selbst gezogene Reihenfolge, gilt genau sie - dann
  // entfällt auch die Zweiteilung «Aktiv/Ruhend», die Kacheln stehen, wo
  // man sie hingezogen hat.
  const customOrdered =
    orderScope != null && (orderIds.length > 0 || (editing && !searching));
  const running =
    section === 'home' && !customOrdered ? shown.filter(isActive).sort(byFavorite) : [];
  // Nach Tageszeit sortieren - aber nur, wenn jemand das eingeschaltet
  // hat, und nur, wo es etwas zu sortieren gibt. Beim Anpassen und beim
  // Suchen bleibt die Reihenfolge, wie sie ist: Sonst zieht man eine
  // Kachel, und sie springt zur nächsten vollen Stunde weg.
  const tageszeitAn = !!eigenePrefs.tageszeit && !editing && !searching && lohntSich(shown);
  const abschnitt = tageszeitAn ? jetzigerAbschnitt(now.getTime()) : null;
  // Die feste Arten-Liste ist der Boden; wo genug gelernt ist, zieht die
  // Gewohnheit einzelne Kacheln davor (lib/kachellernen.ts). Erst nach
  // drei Griffen in derselben Tageszeit, und die Werte verblassen -
  // sonst hielte die Seite jeden Zufall für die Regel.
  const nachZeit = <T extends { id: string; kind: string }>(liste: T[]): T[] =>
    abschnitt ? nachGewohnheit(liste, abschnitt, kachelZaehler, now.getTime()) : liste;
  const rest =
    section === 'home'
      ? customOrdered
        ? nachZeit([...shown].sort(byOrder))
        : nachZeit(shown.filter((entity) => !isActive(entity)).sort(byFavorite))
      : section === 'devices'
        ? sortiereGeraete(
            [...found].sort((a, b) => a.name.localeCompare(b.name, 'de-CH')),
            deviceSort,
            deviceKindLabel
          )
        : section === 'cameras' && eigenePrefs.kameraDynamisch && !editing
          ? // Sobald etwas los ist, ist die feste Reihenfolge die
            // falsche: Dann will man die Kamera sehen, an der sich etwas
            // bewegt, und nicht sechs Kacheln absuchen. Beim Anpassen
            // bleibt sie stehen - sonst zieht man eine Kachel, und sie
            // springt beim nächsten Ereignis wieder weg.
            nachBewegung([...found].sort(byOrder), now.getTime())
          : [...found].sort(byOrder);

  // Bei vielen Räumen wird die Startseite im „Alle“-Modus nach Räumen
  // gruppiert (Überschrift je Zimmer), damit man das ganze Haus auf einen
  // Blick durchscrollt und alles schnell erreicht. Favoriten stehen als
  // eigene Gruppe ganz oben – der schnelle Griff ins andere Zimmer.
  // Die Licht-Seite zeigt immer das ganze Haus. Ohne Gliederung standen
  // dort zwanzig Lampen alphabetisch untereinander – «Lina» zwischen
  // «Küche» und «Vorratsraum». Gesucht wird aber nie ein Buchstabe,
  // sondern immer ein Zimmer. Bei nur einem Zimmer wäre die eine
  // Überschrift bloss eine Zeile mehr, deshalb erst ab zweien.
  const lichtNachRaum =
    section === 'light' && new Set(shown.map((entity) => entity.room ?? '')).size > 1;
  const grouped =
    (section === 'home' && room === ALL_ROOMS && rooms.length > 2 && editing) ||
    lichtNachRaum;
  // Wohin eine hier gezogene Reihenfolge gehört.
  const gruppenBereich = lichtNachRaum ? 'light' : 'room';
  // Raum-Kacheln: die «Räume»-Übersicht zeigt je Raum eine Kachel mit den
  // Geräten darin; Antippen öffnet die volle Raumansicht.
  const roomTiles =
    section === 'home' && room === ALL_ROOMS && !editing && rooms.length > 0;
  const groups = useMemo(() => {
    if (!grouped) return [];
    // Auf der Licht-Seite keine Favoritengruppe: Wer nach Zimmer sucht,
    // will die Lampe dort finden, wo sie hängt – nicht in einem Topf
    // darüber.
    const gruppen = raumGruppen(
      shown,
      rooms.filter((name) => name !== ALL_ROOMS),
      lichtNachRaum ? [] : favorites
    );
    // Jede Gruppe in ihrer eigenen Reihenfolge - sonst liesse sich zwar
    // ziehen, aber beim nächsten Öffnen stünde wieder alles alphabetisch.
    // Auf der Licht-Seite gilt die früher gezogene flache Reihenfolge als
    // Rückfall, damit sie beim Umstellen auf Zimmer nicht verlorengeht.
    // Die Favoritengruppe folgt der persönlichen Reihenfolge – dieselbe
    // wie auf der Startseite, denn es ist dieselbe Frage.
    return gruppen.map((gruppe) => ({
      ...gruppe,
      items: sortByOrder(
        gruppe.items,
        (groupScope(gruppe.key, gruppenBereich) === 'favorites'
          ? (eigenePrefs.favoriteOrder ?? prefs.order?.favorites)
          : prefs.order?.[groupScope(gruppe.key, gruppenBereich)]) ??
          (lichtNachRaum ? prefs.order?.light : undefined)
      ),
    }));
  }, [
    grouped,
    lichtNachRaum,
    gruppenBereich,
    rooms,
    shown,
    favorites,
    prefs.order,
    eigenePrefs.favoriteOrder,
  ]);

  // Ein einzelner Raum wird nach Kategorien gegliedert: Beleuchtung,
  // Store, Medien, dann jede weitere Geräteart. Die Szenen stehen davor
  // im Raumkopf, nicht als Gruppe zwischen den Kacheln.
  // Leere Kategorien werden weggelassen. „Store“ (Storen/Rollläden)
  // erscheint so von selbst nur in Räumen mit solchen Geräten.
  const categorized =
    section === 'home' && room !== ALL_ROOMS && !editing && !customOrdered;
  // Nicht nur das room-Feld: Eine Szene erscheint in jedem Raum, dessen
  // Geräte sie schaltet. «Feierabend» stand vorher in höchstens einem.
  const roomScenes = useMemo(
    () => (categorized ? raumSzenen(scenes, entities, room, shown) : []),
    [categorized, scenes, entities, room, shown]
  );
  // Eine Lichtszene der Bridge ist ein Gerät: Sie wird mit «activate»
  // geschaltet und nicht über die Szenen-Route des Hubs. Welche von
  // beiden ein Knopf ist, sagt seine Kennung (lib/szenen.ts).
  const szeneAusloesen = useCallback(
    (sceneId: string) => {
      const geraet = szeneGeraet(sceneId);
      if (geraet) guardedCommand(geraet, 'activate');
      else activateScene(sceneId);
    },
    [activateScene, guardedCommand]
  );
  // Jede Geräteart bekommt ihre Überschrift statt eines Topfs «Weitere» –
  // in einem Bad mit Thermostat, Feuchtefühler und Handtuchtrockner war
  // «Weitere» sonst die einzige. Messwerte stehen im Raumkopf, nicht als
  // Kacheln. Favoriten bleiben je Gruppe vorn.
  const categories = useMemo(() => {
    if (!categorized) return [];
    return raumKategorien(shown, deviceKindLabel).map((gruppe) => ({
      ...gruppe,
      items: [...gruppe.items].sort(byFavorite),
    }));
    // byFavorite ist eine je Rendern neue Funktion über favorites.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [categorized, shown, favorites]);
  // Der Raumkopf nach der Stiltafel «Bühne + Raumlicht»: Name links,
  // Klima gross rechts, darunter eine Faktenzeile - und ein warmer
  // Schein, solange im Raum Licht brennt.
  const klima = useMemo(
    () => (categorized ? raumKlima(shown) : null),
    [categorized, shown]
  );
  // `inRoom` und nicht `shown`: Die Musikbox des Raums liegt rechts in
  // der eigenen Spalte und fehlt in `shown` - «Musik läuft» soll aber
  // stehen, während sie spielt. Was nicht mitzählt (aufgegangene Spots,
  // Ausgeblendetes), sortiert raumFakten selbst aus.
  const raumKopf = categorized ? raumFakten(inRoom, hidden) : '';
  const geraetBlatt = geraetOffen ? (entities.find((entity) => entity.id === geraetOffen) ?? null) : null;
  // Ein wirkliches Zimmer - nicht «Alle» und nicht der Topf ohne Raum.
  const echterRaum = section === 'home' && room !== ALL_ROOMS && room !== NO_ROOM;
  // Bewegt sich gerade etwas im Zimmer? Der Melder hat dafür keine
  // Kachel mehr - ein Männchen hinter der Faktenzeile sagt es, und nur
  // solange es stimmt (lib/bewegung.ts).
  const raumBewegung = categorized && bewegungImRaum(inRoom, hidden);
  // Ein Zimmer, in dem etwas hängt, aber nichts eine Kachel bekommt:
  // Seit Fühler, Kontakte und Bewegungsmelder im Kopf stehen, gibt es
  // solche Zimmer (ein Flur mit einem einzigen Melder).
  const ohneKachel = categorized && inRoom.length > 0 && categories.length === 0;
  // Von der linken Kante nach rechts: zurück zur Raumliste. Derselbe
  // Weg wie «‹ Räume» oben links - nur erreichbar, ohne umzugreifen
  // (lib/zurueckwischen.ts). Beim Anpassen bleibt sie aus: Dort zieht
  // man Kacheln, und ein Wischen wäre zweideutig.
  const zurueckWischen = useZurueckWischen(
    section === 'home' && room !== ALL_ROOMS && !editing,
    () => setRoom(ALL_ROOMS)
  );
  // Wischen zwischen den Bereichen (Punkt 522) - auf dem Telefon, wo die
  // Leiste unten liegt und man sie nicht ohne Umgreifen tippt, und am
  // Wandpanel (Punkt 675): Dort steht die Seitenleiste zwar, aber ein fest
  // montiertes iPad bedient man oft mit einer Hand von der Seite, an der
  // man gerade steht - die Leiste liegt dann nicht zwingend darunter. Mit
  // Seitenleiste in der Hand (kein Wandpanel) tippt man sie weiterhin.
  // Nicht im Zimmer (dort heisst Wischen «zurück») und nicht beim Anpassen.
  const bereichWischen = useBereichWischen(
    (!hasRail || istWandpanel) && !editing && room === ALL_ROOMS,
    (richtung) => {
      const ziel = nachbarBereich(
        sichtbareBereiche(user?.capabilities ?? [], hiddenSections, eigenePrefs.reiterOrder),
        railAktiv,
        richtung
      );
      if (ziel) waehleBereich(ziel);
    }
  );
  // Und im Zimmer ins Nachbarzimmer (Punkt 583): Wer abends Wohnzimmer
  // → Küche → Flur abklappert, ging dreimal über die Raumliste, obwohl
  // die Räume eine Reihenfolge haben. Dieselbe Geste, die Raumliste als
  // Nachbarschaft; die linke Kante bleibt «zurück» (lib/bereichwischen.ts,
  // zimmerRichtung), und Wischdimmer wie Storen-Leiste behalten ihren
  // Vorrang, weil sie als Kinder zuerst gefragt werden. Auch mit
  // Seitenleiste: Die Zimmer stehen dort nicht.
  const zimmer = useMemo(() => rooms.filter((name) => name !== ALL_ROOMS), [rooms]);
  const zimmerWischen = useBereichWischen(
    section === 'home' && room !== ALL_ROOMS && !editing,
    (richtung) => {
      const ziel = nachbar(zimmer, room, richtung);
      if (ziel) setRoom(ziel);
    },
    true
  );
  const zimmerDavor = section === 'home' && room !== ALL_ROOMS ? nachbar(zimmer, room, -1) : null;
  const zimmerDanach = section === 'home' && room !== ALL_ROOMS ? nachbar(zimmer, room, 1) : null;
  const raumSchein = categorized && raumLeuchtet(inRoom);
  // Der Klimafühler steht gross im Kopf - als Chip daneben stünde er
  // doppelt, wie früher die Temperatur.
  const messwerte = useMemo(
    () =>
      (categorized ? raumMesswerte(shown) : []).filter(
        (fuehler) =>
          fuehler.id !== klima?.fuehler?.id && fuehler.id !== klima?.feuchteFuehler?.id
      ),
    [categorized, shown, klima]
  );
  /** Die Karte eines Kopf-Fühlers auf- und zuklappen. Sie steht unten
   *  bei den anderen Fühlern - der Kopf zeigt den Wert, die Karte den
   *  Verlauf. */
  const klimaAufklappen = useCallback((fuehler: Entity | null) => {
    if (!fuehler) return;
    setExpanded((current) => (current === fuehler.id ? null : fuehler.id));
  }, []);

  /** Standbild-Adresse einer Kamera (oder der Saugerkarte) am Hub. */
  const snapshotUrl = (entity: Entity) =>
    settings.url && settings.token
      ? `${settings.url.replace(/\/+$/, '')}/api/entities/${encodeURIComponent(
          entity.id
        )}/snapshot?token=${encodeURIComponent(settings.token)}`
      : undefined;

  /** HLS-Wiedergabeliste einer Kamera – der Hub wandelt RTSP dafür um. */
  const streamUrl = (entity: Entity) =>
    settings.url && settings.token
      ? `${settings.url.replace(/\/+$/, '')}/api/entities/${encodeURIComponent(
          entity.id
        )}/stream.m3u8?token=${encodeURIComponent(settings.token)}`
      : undefined;

  const fullscreenCamera = fullscreen
    ? entities.find((entity) => entity.id === fullscreen)
    : undefined;

  // ── Kacheln direkt im Raster ziehen (Anpassen-Modus) ───────────────────
  //
  // Früher war Ziehen an eine einzige Reihenfolge gebunden und deshalb
  // ausgerechnet dort abgeschaltet, wo man «Anpassen» am ehesten drückt:
  // auf «Räume → Alle». Der Anpassen-Modus gruppiert dort nach Zimmern,
  // und gruppiert hiess: keine Griffe. Jetzt hat jede Gruppe ihre eigene
  // Reihenfolge - was innerhalb eines Zimmers oben steht, ist ohnehin die
  // Frage, die man sich stellt.
  const dragEnabled = editing && !searching && !categorized;
  const cellLayouts = useRef(new Map<string, CellLayout>()).current;
  const [drag, setDrag] = useState<{ id: string; dx: number; dy: number } | null>(null);
  const startDrag = useCallback((id: string) => setDrag({ id, dx: 0, dy: 0 }), []);
  const moveDrag = useCallback(
    (dx: number, dy: number) => setDrag((d) => (d ? { ...d, dx, dy } : d)),
    []
  );

  // Kinder-Ansicht: Wer nur seine Räume sehen soll, bekommt genau die -
  // als grosse Knöpfe, ohne Tabs, Einstellungen und den Rest der Wohnung.
  // Die Rechte prüft weiterhin der Hub; das hier ist die Vereinfachung.
  if (user?.simple_rooms && user.simple_rooms.length > 0) {
    return (
      <KidsView
        name={user.name}
        rooms={user.simple_rooms}
        entities={entities}
        scenes={scenes}
        // Für «Mami anrufen» (Punkt 261): Die Ansicht steht vor dem
        // HubProvider, deshalb bekommt sie die Zugangsdaten als Prop.
        settings={settings}
        onCommand={(entityId, command) => guardedCommand(entityId, command)}
        onActivateScene={activateScene}
      />
    );
  }

  // Die beiden Grössen von aussen unter eigenem Namen: Im Blatt eines
  // einzelnen Geräts (Punkt 759) gelten andere, und dort heissen sie
  // gleich wie hier - damit die hundertfünfzig Zeilen darunter nicht
  // zwei Fälle unterscheiden müssen.
  const rasterBreite = cardWidth;
  const imAnpassModus = editing;
  const renderCard = (entity: Entity, imRaumblock = false, blattBreite?: number) => {
    // Im Blatt ist die Kachel immer im Anpassen-Modus: Dort steht unter
    // der Bedienung die Zeile «Anpassen» mit Name, Raum, Gruppe und dem
    // Rest - ohne dass man die ganze Seite umschalten muss.
    const editing = blattBreite !== undefined ? darfAnpassen : imAnpassModus;
    const cardWidth = blattBreite ?? rasterBreite;
    return (
    <EntityCard
      key={entity.id}
      entity={entity}
      trend={trends[entity.id]}
      // Zweimal tippen = die eigene Lieblingseinstellung
      // (lib/doppeltipp.ts). Gemerkt wird über das Kachelmenü, aus dem,
      // was gerade eingestellt ist.
      doppelAktion={gemerkteAktion(eigenePrefs.doppeltipp, entity.id)}
      doppelLabel={menuLabel(eigenePrefs.doppeltipp, entity)}
      onDoppeltipp={
        darfSchalten
          ? (aktion) => {
              setDoppeltipp(entity.id, aktion);
              setNote(
                aktion ? `Doppeltipp gemerkt: ${aktion.wort}` : 'Doppeltipp vergessen'
              );
            }
          : undefined
      }
      // Kamera und Thermostat bekommen zwei Spalten (lib/raster.ts).
      // Beim Anpassen nicht: Dort zieht man Kacheln an ihren Platz, und
      // ein Raster mit Lücken wäre dabei nicht zu treffen.
      width={breiteFuer(
        cardWidth!,
        !editing && doppeltBreit(entity.kind, entity.commands),
        columns
      )}
      imRaumblock={imRaumblock}
      // Gehört dieser Spot zu einer zusammengefassten Leuchte? Unter
      // Geräte ist er sonst nicht von einer einzelnen Lampe zu
      // unterscheiden, und man wundert sich, warum er im Raum fehlt.
      partOf={
        entity.combined_into
          ? (entities.find((item) => item.id === entity.combined_into)?.name ?? null)
          : null
      }
      pending={pending[entity.id]}
      // Nur unter «Geräte»: Wo kommt das Gerät überall vor? Antippen
      // führt zu den Abläufen.
      usedIn={
        section === 'devices'
          ? (() => {
              const { ablaeufe, szenen } = verweiseAuf(entity.id, automations, scenes);
              return verweisText(ablaeufe.length, szenen.length) || undefined;
            })()
          : undefined
      }
      onUsedIn={() => setSection('automations')}
      // Taster: was welcher Druck auslöst, direkt auf der Kachel
      // (Punkt 629, lib/verweise.ts).
      belegung={entity.kind === 'button' ? tasterBelegung(entity.id, automations) : undefined}
      onBelegung={() => setSection('automations')}
      pricePerKwh={energy?.price_per_kwh}
      currency={energy?.currency ?? 'CHF'}
      editing={editing}
      favorite={favorites.includes(entity.id)}
      hidden={hidden.includes(entity.id)}
      onToggleFavorite={() =>
        // toggleIn auf der wirksamen Liste: Beim allerersten Stern wird so
        // der Startbestand (die alten Haushalts-Sterne) gleich mit
        // festgeschrieben – setzen wie lösen funktioniert vom ersten
        // Tipp an.
        setFavorites(toggleIn(favorites, entity.id))
      }
      onToggleHidden={() => setHidden(toggleIn(hidden, entity.id))}
      locked={locked.includes(entity.id)}
      onToggleLocked={() => setLocked(toggleIn(locked, entity.id))}
      ungezaehlt={ungezaehlt.includes(entity.id)}
      // Ohne Verbindung zeigt die Kachel den letzten bekannten Stand -
      // gedämpft und mit «Stand 17:42» (Punkt 271, lib/altwert.ts).
      verbunden={status === 'connected'}
      onToggleUngezaehlt={() => setUngezaehlt(toggleIn(ungezaehlt, entity.id))}
      // Nicht nur im Anpassen-Modus (Punkt 754): Der lange Druck bietet
      // «In anderen Raum» gerade ausserhalb an - und ohne Raumliste
      // öffnete der Eintrag ein Blatt, das nie gezeichnet wurde. Der
      // Tipp tat schlicht nichts.
      rooms={darfAnpassen ? roomOrder : undefined}
      onSetRoom={darfAnpassen ? (zimmer) => setEntityRoom(entity.id, zimmer) : undefined}
      onRename={
        // Nicht mehr nur im Anpassen-Modus: Ausserhalb hängt daran der
        // lange Druck auf die Kachel.
        darfAnpassen ? (name) => setEntityMeta(entity.id, { name }) : undefined
      }
      // «Bleibt aktiv» für die Szenen der Bridge - dieselbe Frage, die
      // der Szenen-Editor für eigene Szenen stellt. Der Hub merkt sich
      // dafür den Zustand der Lampen (core/scenes.py, fremde_szene).
      onSceneToggles={
        darfAnpassen
          ? (value) => setEntityMeta(entity.id, { scene_toggles: value })
          : undefined
      }
      // «Gilt für: nur diesen Raum» - für Klimafühler, die nicht für die
      // Wohnung sprechen sollen (Hub: core/storenwaechter.py).
      onRoomOnly={
        darfAnpassen
          ? (value) => setEntityMeta(entity.id, { room_only: value })
          : undefined
      }
      // «Kontakt an: Fenster / Türe» - der Raumkopf sagt das eine oder
      // das andere, und raten muss er nur, solange es niemand weiss.
      onContactKind={
        darfAnpassen
          ? (value) => setEntityMeta(entity.id, { contact_kind: value })
          : undefined
      }
      // Punkt 633: welche Batterie drinsteckt.
      onBatteryType={
        darfAnpassen
          ? (value) => setEntityMeta(entity.id, { battery_type: value })
          : undefined
      }
      // Punkt 757: was das Gerät wirklich ist - Drucker statt Licht.
      onDeviceArt={
        darfAnpassen
          ? (value) => setEntityMeta(entity.id, { device_art: value })
          : undefined
      }
      doorConfirm={prefs.doorConfirm}
      szenen={fernbedienungsSzenen(entity, scenes)}
      onSzene={activateScene}
      groups={editing ? groupNames : undefined}
      onSetGroup={editing ? (group) => setEntityMeta(entity.id, { group }) : undefined}
      onCommand={(command, data) => guardedCommand(entity.id, command, data)}
      onErinnern={() => setErinnernAn(entity)}
      grillziele={istGrill(entity) ? zieleVon(grillziele, entity.id) : undefined}
      sky={entity.kind === 'cover' ? sky : undefined}
      snapshotUri={
        // Kameras: Livebild. Sauger: die Karte – beides über denselben Endpunkt.
        entity.kind === 'camera' || entity.kind === 'vacuum'
          ? snapshotUrl(entity)
          : undefined
      }
      onPress={
        editing
          ? undefined
          : // Der Grill gross (Punkt 555/557): Dasselbe Blatt, das die
            // Live-Aktivität und die Push öffnen - ein Ziel, drei Wege
            // dorthin. Die Kachel selbst trägt keine Griffe mehr, also
            // trifft der Tipp nichts anderes.
            istGrill(entity)
            ? () => setGrillBlattFuer(entity.id)
            : entity.kind === 'camera'
              ? () => setFullscreen(entity.id)
              : entity.kind === 'sensor'
                ? () => setExpanded((current) => (current === entity.id ? null : entity.id))
                : section === 'devices' && HISTORY_KINDS.has(entity.kind)
                  ? // Unter Geräte öffnet ein Tipp auf die Kachel den Verlauf
                    // dieses Geräts - «warum ging das um drei Uhr an?».
                    () => setHistoryFor(entity.id)
                  : undefined
      }
      onLongPress={
        // Überall dasselbe: langes Drücken zeigt den Verlauf dieses
        // Geräts. Hier stand einmal eine Ausnahme für «Geräte», weil
        // dort schon ein Tipp den Verlauf öffnet - ein zweiter Weg sei
        // verwirrend. In Wahrheit war es das Gegenteil: Wer die Geste
        // überall gelernt hat, drückt auch dort lange, und dann passierte
        // nichts. Zwei Wege zum selben Ziel verwirren niemanden; ein Weg,
        // der an einer Stelle fehlt, schon.
        !editing && HISTORY_KINDS.has(entity.kind)
          ? () => setHistoryFor(entity.id)
          : undefined
      }
      chart={
        expanded === entity.id && cardWidth ? (
          <HistoryChart entity={entity} width={cardWidth - 32} />
        ) : undefined
      }
    />
    );
  };

  /**
   * Kacheln einer Liste ziehbar machen.
   *
   * `scope` sagt, unter welchem Namen die neue Reihenfolge gespeichert
   * wird, `items` welche Kacheln miteinander tauschen. Beides gehört
   * zusammen: Innerhalb eines Zimmers soll sich die Reihenfolge dieses
   * Zimmers ändern, nicht die aller Geräte.
   */
  // imRaumblock reicht bis zur Kachel durch: Sie steht dann schon unter
  // der Überschrift ihres Zimmers und muss den Raumnamen nicht wiederholen.
  const zellen = (scope: string | null, items: Entity[], imRaumblock = false) => {
    const ids = items.map((entity) => entity.id);
    const onEnd = (id: string, dx: number, dy: number) => {
      setDrag(null);
      if (!scope) return;
      const next = reorderByDrop(ids, cellLayouts, id, dx, dy);
      if (!next) return;
      // Die Favoritengruppe ist persönlich – ihr Ziehen gehört zum
      // Benutzer, alles andere weiter zum Haus.
      if (scope === 'favorites') setFavoriteOrder(next);
      else setOrder(scope, next);
    };
    return (entity: Entity) =>
      dragEnabled && scope && cardWidth ? (
        <DragCell
          key={entity.id}
          id={entity.id}
          width={cardWidth}
          dragging={drag?.id === entity.id}
          dx={drag?.id === entity.id ? drag.dx : 0}
          dy={drag?.id === entity.id ? drag.dy : 0}
          onStart={startDrag}
          onMove={moveDrag}
          onEnd={onEnd}
          onLayout={(cellId, layout) => cellLayouts.set(cellId, layout)}
        >
          {renderCard(entity, imRaumblock)}
        </DragCell>
      ) : (
        renderCard(entity, imRaumblock)
      );
  };
  // Auch hier `imRaumblock`, sobald ein Zimmer offen ist: Über diesen
  // Weg läuft das Zimmer im Anpassen-Modus und bei eigener Reihenfolge -
  // dort stand der Raumname sonst weiter unter jeder Kachel.
  const renderCell = zellen(orderScope, rest, section === 'home' && room !== ALL_ROOMS);

  const einstellungsPunkte: {
    key: Section | 'search' | 'sorgen' | 'hilfe';
    icon: keyof typeof Ionicons.glyphMap;
    label: string;
    detail: string;
    show: boolean;
    /** Die kleine Meldung an der Zeile - siehe lib/einstellungsgruppen.ts. */
    plakette?: { text: string; ton: 'gut' | 'warnung' | 'ruhig' };
    /** Statt zu einem Bereich zu wechseln: etwas öffnen. */
    onPress?: () => void;
  }[] = [
    {
      key: 'search',
      icon: 'search-outline',
      label: 'Suche',
      detail: 'Geräte, Räume, Szenen und Abläufe',
      show: true,
      onPress: () => setSearchOpen(true),
    },
    {
      key: 'users',
      icon: 'people-circle-outline',
      label: 'Benutzerverwaltung',
      detail: 'Zugänge und Rollen',
      show: sieht('users'),
    },
    {
      key: 'personen',
      icon: 'people-outline',
      label: 'Familie und Freunde',
      detail: 'Wer ist wo – und was gemeldet wird',
      // Auch für Mitbewohner: Wo die Familie gerade ist, geht alle
      // an, die hier wohnen - anders als die Frage, wer Zugang hat.
      show: true,
    },
    {
      key: 'automations',
      icon: 'git-branch-outline',
      label: 'Abläufe',
      detail: istBesitzer
        ? 'Automationen und Szenen'
        : 'Pausieren, Babysitter, was heute läuft',
      show: sieht('automations'),
    },
    {
      key: 'alarm',
      icon: 'shield-checkmark-outline',
      label: 'Alarmanlage',
      detail: 'Sensoren, Modi und Verlauf',
      // «Ist sie scharf?» ist die häufigste Frage an diesen Punkt - die
      // Liste beantwortet sie selbst, statt sie hinter einem Tipp zu
      // verstecken (lib/einstellungsgruppen.ts).
      plakette: alarmGeraet
        ? alarmPlakette(alarmGeraet.kind, String(alarmGeraet.state.state ?? ''))
        : undefined,
      show: sieht('alarm'),
    },
    {
      key: 'brand',
      icon: 'flame-outline',
      label: 'Brandmeldeanlage',
      detail: 'Rauchmelder, Quittieren, Prüfung',
      // Dieselbe Frage wie bei der Alarmanlage: Ist etwas? Die Plakette
      // sagt «Rauch!», bevor man tippt (Punkt 543).
      plakette: brandGeraet ? brandPlakette(String(brandGeraet.state.state ?? '')) : undefined,
      show: sieht('brand'),
    },
    {
      key: 'devices',
      icon: 'list-outline',
      label: 'Geräte',
      detail: istBesitzer
        ? 'Alle Geräte, auch ausgeblendete'
        : 'Alle Geräte mit Batterie und Verlauf',
      show: sieht('devices'),
    },
    {
      key: 'besuch',
      icon: 'people-outline',
      label: besuchStand?.active ? 'Jemand ist da' : 'Besuch oder Babysitter',
      detail: modusZeile(besuchStand, Date.now()),
      plakette: besuchStand?.active
        ? ({ text: 'läuft', ton: 'gut' } as const)
        : undefined,
      // Auch für Mitbewohner: Wer Gäste empfängt, soll ihnen das
      // WLAN geben können, ohne die Besitzerin zu fragen.
      show: true,
    },
    {
      key: 'haus3d',
      icon: 'cube-outline',
      label: '3D-Haus',
      detail: 'Das Haus als Modell - ansehen und schalten',
      // Nur wo der Reiter fehlt (Punkt 782): Auf dem Telefon hat die
      // untere Leiste keinen Platz für ihn. Steht er in der Leiste, wäre
      // dieser Punkt derselbe Weg ein zweites Mal - und die Leiste
      // höbe «Einstellungen» hervor statt des Reiters (`railAktiv`).
      show: hausPlatz === 'punkt',
    },
    {
      key: 'sorgen',
      icon: 'medkit-outline',
      label: 'Nicht in Ordnung',
      // Gezählt wird hier nur, was die Geräteliste allein weiss:
      // wer nicht antwortet und wer verstummt ist. Schwache
      // Batterien und Wartungen stehen im Blatt selbst - ob eine
      // Warnung quittiert ist, weiss nur der Hub, und eine Zahl,
      // die eine andere Liste ankündigt als die, die aufgeht, wäre
      // schlimmer als keine.
      detail: stummeGeraete.length
        ? sorgenSatz(stummeGeraete)
        : 'Batterien, Funkstille und Wartung',
      plakette: stummeGeraete.length
        ? ({ text: String(stummeGeraete.length), ton: 'warnung' } as const)
        : undefined,
      show: sieht('devices'),
      onPress: () => setSorgenOffen(true),
    },
    {
      key: 'speakers',
      icon: 'volume-high-outline',
      label: 'Lautsprecher',
      detail: 'Boxen und Gruppen im Netz',
      show: sieht('speakers'),
    },
    {
      key: 'energy',
      icon: 'flash-outline',
      label: 'Energie',
      detail: 'Verbrauch und Kosten je Gerät',
      show: sieht('energy'),
    },
    {
      key: 'system',
      icon: 'pulse-outline',
      label: 'System',
      detail: 'Integrationen, Sicherung, Konfiguration',
      show: sieht('system'),
    },
    {
      key: 'activity',
      icon: 'timer-outline',
      label: 'Was war los',
      detail: 'Der Rückblick über alle Geräte',
      show: sieht('activity'),
    },
    {
      key: 'diagnose',
      icon: 'medkit-outline',
      label: 'Prüfwerkzeuge',
      detail: 'Storen, Kamera, Fernseher, Sauger, Push',
      show: sieht('diagnose'),
    },
    {
      key: 'widgets',
      icon: 'apps-outline',
      label: 'Widgets',
      detail: 'Knöpfe für Homescreen und Sperre',
      // Für alle sichtbar, obwohl es die Ansicht des Hauses ändert:
      // Wer ein Widget auf seinem Telefon hat, muss nachsehen können,
      // was darauf liegt - und die Anleitung zum Hinzufügen braucht
      // ohnehin jeder selbst.
      show: true,
    },
    {
      key: 'account',
      icon: 'person-outline',
      // Punkt 244 der Werkbank: Passwort und «Meine Geräte» wohnen
      // seither auch hier - die Beschreibung muss sie nennen, sonst
      // sucht man sie in der Benutzerverwaltung.
      label: 'Konto',
      detail: 'Profil, Passwort, Ansicht, Benachrichtigungen',
      show: true,
    },
    {
      key: 'connection',
      icon: 'link-outline',
      label: 'Verbindungen',
      // Für die Besitzerin liegen hier auch die Dienste des Hauses -
      // die Zeile nennt beides, sonst sucht man den Kalender vergebens.
      detail: (user?.capabilities ?? []).includes('edit_config')
        ? 'Hub-Zugang, Kalender, Spotify, Google Home'
        : 'Hub-Adresse und Token dieses Geräts',
      show: true,
    },
    {
      key: 'hilfe',
      icon: 'help-buoy-outline',
      label: 'Hilfe',
      detail: 'Die häufigsten Fragen - und die Einführung erneut',
      // Für alle, gerade für Gäste: Wer sich nicht auskennt, ist der,
      // für den dieser Punkt da ist.
      show: true,
      onPress: () => setHilfeOffen(true),
    },
  ];

  // Die Punkte, geteilt nach dem, was sie tun: bedienen oder einrichten
  // (lib/einstellungsmenue.ts). Gerechnet und nicht von Hand danebenge-
  // schrieben - sonst driften Liste und Zuordnung auseinander, sobald
  // jemand einen Punkt hinzufügt.
  const sichtbarePunkte = einstellungsPunkte.filter((item) => item.show);
  const hausPunkte = sichtbarePunkte.filter((item) => gruppeVon(item.key) === 'haus');
  const adminPunkte = sichtbarePunkte.filter((item) => gruppeVon(item.key) === 'admin');

  // Auf dem iPad bleiben die Einstellungen zweispaltig: Menü links,
  // Inhalt rechts. Der Wechsel Vollbild → Vollbild verlor auf grossen
  // Bildschirmen die Orientierung - man sah nie, wo man ist und was es
  // daneben noch gäbe. Die Startseite und die Geräteliste bleiben
  // aussen vor: Sie haben ihre eigene rechte Spalte.
  const einstellungsSeiten: Section[] = [
    'users',
    'personen',
    'automations',
    'alarm',
    'besuch',
    'speakers',
    'energy',
    'system',
    'activity',
    'widgets',
    'account',
    'connection',
  ];
  /** Ab hier ist Platz für Menü und Inhalt nebeneinander. */
  const ZWEISPALTIG_AB = 1000;
  const zweispaltig = width >= ZWEISPALTIG_AB && einstellungsSeiten.includes(section);

  // Womit die Leiste «Einstellungen» hervorhebt, solange man drin ist.
  // Vorher stand dort nichts hervorgehoben, sobald man eine Seite offen
  // hatte - und auf einem breiten Bildschirm ist man ab dem ersten Tipp
  // immer auf einer Seite. Man sah dann nirgends mehr, wo man ist.
  // Die Farbe des Orts auf der Leiste (Punkt 525): im Zimmer die des
  // Raums, sonst entscheidet die Leiste selbst nach Bereich.
  const leistenTon =
    section === 'home' && room !== ALL_ROOMS ? raumTon(room) : undefined;
  const railAktiv: Section = sichtbarePunkte.some((item) => item.key === section)
    ? 'settings'
    : section;

  /**
   * Einen Menüpunkt öffnen.
   *
   * Die meisten führen zu einem Bereich; zwei öffnen stattdessen ein
   * Blatt (Suche, Sorgen). Der Unterschied stand vorher an vier
   * Stellen abgeschrieben - jetzt einmal hier, und Übersicht,
   * Wechselblatt und die iPad-Spalte rufen dasselbe auf.
   */
  const geheZuPunkt = (key: string) => {
    const punkt = sichtbarePunkte.find((item) => item.key === key);
    if (punkt?.onPress) punkt.onPress();
    // Über denselben Weg wie die Leiste: Sonst räumte der eine
    // Menü-Zugang auf und der andere nicht.
    else waehleBereich(key as Section);
  };

  /**
   * Die Kopfzeile einer Einstellungsseite - oder nichts.
   *
   * `null` heisst: Es ist keine Einstellungsseite, oder es ist
   * zweispaltig. Dann bleibt oben die Begrüssung stehen, wo sie
   * hingehört.
   */
  // «Geräte» steht nicht in `einstellungsSeiten` - die Liste hat ihr
  // eigenes Raster und ihre eigene rechte Spalte -, ist aber ein Punkt
  // der Einstellungen und bekommt darum denselben Kopf.
  // Ebenso das 3D-Haus, wo es ein Punkt der Einstellungen ist (schmaler
  // Bildschirm, Punkt 782): Ohne den Kopf stünde dort die Begrüssung,
  // und zurück zur Liste führte nur die Leiste. Wo es ein Reiter ist,
  // bleibt die Begrüssung wie bei jedem anderen Reiter.
  const aufEinstellungsseite =
    section === 'settings' ||
    section === 'devices' ||
    (section === 'haus3d' && hausPlatz === 'punkt') ||
    einstellungsSeiten.includes(section);
  const einstellungsKopf =
    zweispaltig || !aufEinstellungsseite ? null : (
      <EinstellungsKopf
        titel={
          section === 'settings'
            ? 'Einstellungen'
            : (sichtbarePunkte.find((item) => item.key === section)?.label ??
              SECTION_LABEL[section])
        }
        onZurueck={section === 'settings' ? undefined : () => setSection('settings')}
        onWechseln={section === 'settings' ? undefined : () => setWechselOffen(true)}
        // Nur wo es etwas zu sagen gibt: Ein Fragezeichen, das ein
        // leeres Blatt aufmacht, ist schlimmer als keines.
        onHilfe={hilfeFuer(section) ? () => setSeitenhilfe(true) : undefined}
      />
    );

  /**
   * Zu einem Bereich wechseln.
   *
   * Jeder Menüpunkt führt auf seine eigene Seite - auch «Einstellungen».
   * Eine Zeit lang sprang der Punkt gleich in die Seite, die zuletzt
   * offen war: Die Kachelliste galt als Zwischenschritt für nichts.
   * Aus dem Haus kam das Gegenteil zurück, und zu Recht: Wer im Menü auf
   * einen Namen tippt, erwartet die Seite mit diesem Namen. Kam
   * stattdessen «Push-Nachrichten», weil man dort gestern zuletzt war,
   * sah es aus, als hätte man danebengetippt - und die Übersicht, von
   * der aus alles andere erreichbar ist, war nirgends mehr zu holen.
   */
  const waehleBereich = (ziel: Section) => {
    setSection(ziel);
    // ... und zwar auf deren *Anfang*. Das war die zweite Hälfte
    // derselben Meldung: «Dasselbe bei den anderen Menüpunkten.» Wer im
    // Wohnzimmer stand und «Räume» tippte, blieb im Wohnzimmer; wer im
    // Einkauf stand und «Familie» tippte, blieb im Einkauf. Von aussen
    // sieht das aus, als hätte der Tipp nichts getan.
    //
    // Zurückgesetzt wird nur, was Weg ist - kein halb Getipptes: Der
    // Ablauf-Editor etwa liegt als Blatt über der Leiste, dort ist der
    // Menüpunkt gar nicht erreichbar, und so bleibt er auch.
    setRoom(ALL_ROOMS); // Räume: zurück zur Raumliste
    setFamilienModul(null);
    // Auch die Abkürzung am Riegel vorbei endet hier: Sie gilt «nur für
    // dieses eine Modul» (siehe unten, offeneModule) - wer im Menü
    // weitergeht, hat es verlassen.
    setRiegelModul(null);
    setHeimSignal((n) => n + 1); // Familie führt ihre Ansicht selbst
    setExpanded(null); // Geräte: keine aufgeklappte Kachel
    setQuery('');
    setEditing(false);
    // Und alles, was gerade darüber liegt: «egal wo man ist» heisst
    // auch «egal was gerade offen ist». Ein Aufruf statt einer Liste -
    // die Liste war die Stelle, an der man sich vergisst
    // (screens/dashboard/blaetter.ts). Sie machte übrigens die
    // Seitenhilfe und das Suchfeld nie zu; jetzt schon.
    allesZu();
  };

  const content = () => {
    // Der Riegel vor Familie und Konto - siehe lib/bereichsriegel.ts. Er
    // steht vor dem Verteiler, damit kein Bereich ihn vergessen kann.
    // `now` tickt ohnehin; damit läuft die offene Zeit von selbst ab.
    const gesperrt = istGesperrt(section, {
      areaLocked: user?.area_locked,
      panel: settings.panel,
      // Punkt 246 der Werkbank: Das Gemeinschaftsgerät zählt wie das
      // Panel - sein Wandpanel-Schalter ist eine lokale Einstellung,
      // an die beim Einrichten niemand denkt, und genau daran fiel der
      // Riegel für den Besuch am Wandtablet durch.
      shared: user?.shared,
      // Besuch und Babysitter sind derselbe «Jemand ist da»-Modus;
      // `besuchStand` kommt sofort von der Besuch-Seite, `babysitter`
      // aus dem Abläufe-Takt - wer eben erst eingeschaltet hat, soll
      // nicht auf den nächsten Abgleich warten.
      babysitter: babysitter || !!besuchStand?.active,
      offenBis: riegelBis,
      jetzt: now.getTime(),
    });
    // Die Abkürzungen zählen wie ein aufgeschlossener Riegel - solange
    // sie führen, ist der Bereich offen, aber nur für dieses eine Modul.
    if (gesperrt && riegelModul === null) {
      return (
        <BereichRiegel
          settings={settings}
          titel={SECTION_LABEL[section]}
          onOffen={setRiegelBis}
          offen={offeneModule(section, panelArtig, gesperrt)}
          onOeffneModul={setRiegelModul}
        />
      );
    }
    if (section === 'start') {
      return (
        <View style={hasSidePanel ? styles.split : styles.stack}>
          <View style={hasSidePanel ? styles.main : undefined}>
            <OverviewScreen
              entities={entities}
              scenes={scenes}
              now={now}
              // Uhr und Warnung stehen jetzt in der Startkarte oben -
              // derselbe Inhalt zweimal untereinander wäre keiner.
              ohneKopf
              kalenderSignal={kalenderSignal}
              saugerSignal={saugerSignal}
              pending={pending}
              wide={hasRail}
              onCommand={guardedCommand}
              onActivateScene={activateScene}
              countdowns={startCountdowns}
              snapshotUri={snapshotUrl}
              favoriteIds={favorites}
              // Persönliche Reihenfolge; die alte haushaltsweite bleibt
              // als Startbestand, bis einmal selbst gezogen wurde –
              // sonst spränge beim Umstieg alles durcheinander.
              favoriteOrder={eigenePrefs.favoriteOrder ?? prefs.order?.favorites}
              onReorderFavorites={setFavoriteOrder}
              schnellOrder={eigenePrefs.schnellOrder}
              onReorderSchnell={setSchnellOrder}
              onDurchsage={darfSchalten ? sendeDurchsage : undefined}
              durchsage={eigenePrefs.durchsage}
              onDurchsagePrefs={setDurchsage}
              onSprachnotiz={darfSchalten ? sendeSprachnotiz : undefined}
              onHeimgruss={darfSchalten ? hinterlegeHeimgruss : undefined}
              onHeimgrussStand={darfSchalten ? holeHeimgrussStand : undefined}
              onHeimgrussZurueck={darfSchalten ? zieheHeimgrussZurueck : undefined}
              onRenameEntity={
                darfAnpassen
                  ? (entityId, name) => setEntityMeta(entityId, { name })
                  : undefined
              }
              doorConfirm={prefs.doorConfirm}
            />
          </View>
          <SidePanel
            entities={entities}
            width={hasSidePanel ? panelWidth : undefined}
            onCommand={guardedCommand}
          />
        </View>
      );
    }
    if (section === 'beamer') {
      return (
        <BeamerScreen settings={settings} entities={entities} user={user} version={beamerVersion} />
      );
    }
    if (section === 'haus3d') {
      // Für wen es das Haus nicht gibt, der bekommt auch für den einen
      // Augenblick bis zum Ausweichen (`hausAus`, oben) keinen Rahmen:
      // Der klopfte sonst noch beim Hub an und holte sich die Absage.
      if (hausAus) return null;
      // Im Rahmen steht das Haus nicht in diesem Abschnitt, sondern unter
      // ihm (`Haus3dBleibt`, unten): Es bleibt stehen, wenn man den Reiter
      // verlässt, und gehört deshalb nicht in das, was mit dem Abschnitt
      // wechselt.
      if (hausRahmen) return null;
      // `onBeruehrt`: Im Browser steht das Haus in einem Rahmen, und
      // Tipps darin erreichen die Wurzel der App nicht - der Bildschirm
      // meldet sie selbst weiter, sonst hielte das Wandpanel den, der
      // gerade zeichnet, für abwesend (Punkt 782).
      // `verbindung`: Der Rahmen steht erst, wenn die Leitung steht -
      // bis dahin ist `user` die Person aus dem Zwischenspeicher, und
      // der Rahmen klopfte für sie schon beim Hub an (`rahmenFrei` in
      // lib/haus3d.ts).
      // `bekannt`: ... und erst, wenn die persönlichen Einstellungen da
      // sind. Ein Gerät mit «Mit dem 3D-Haus öffnen» macht hier auf,
      // bevor es weiss, ob die Person das Haus ausgeblendet hat - der
      // Rahmen lüde sonst die ganze Seite für jemanden, der gleich
      // darauf über `hausAus` zur Startseite wechselt.
      return (
        <Haus3dScreen
          settings={settings}
          onBeruehrt={beruehrt}
          verbindung={status}
          bekannt={eigenGeladen}
        />
      );
    }
    if (section === 'family') {
      return (
        <FamilyScreen
          settings={settings}
          entities={entities}
          currentUser={user}
          moduleOrder={prefs.order?.family}
          onReorderModules={(keys) => setOrder('family', keys)}
          hiddenModules={prefs.familyHidden}
          onHiddenModules={setFamilyHidden}
          changedAt={familyChangedAt}
          startModul={riegelModul ?? familienModul}
          startKind={kindPanelName ?? undefined}
          heimSignal={heimSignal}
        />
      );
    }


    if (section === 'settings') {
      // Die Übersicht: gruppiert, durchsuchbar, mit Plaketten - und ohne
      // die Tür «Administrator». Sie sparte einen Bildschirm und kostete
      // zwei Tipps; ein Stück Weiterscrollen ist billiger
      // (components/einstellungen, lib/einstellungsgruppen.ts).
      //
      // Wer was überhaupt sieht, entscheidet `show` je Punkt - der Hub
      // prüft die Rechte ohnehin noch einmal selbst.
      return (
        <EinstellungsUebersicht
          punkte={sichtbarePunkte}
          onWahl={geheZuPunkt}
          onHausSuche={() => setSearchOpen(true)}
        />
      );
    }

    if (section === 'brand') {
      return (
        <View style={styles.stack}>
          <BrandScreen
            settings={settings}
            darfEinrichten={Boolean(user?.capabilities?.includes('edit_config'))}
          />
        </View>
      );
    }
    if (section === 'alarm') {
      return (
        <View style={styles.stack}>
          <AlarmScreen
            settings={settings}
            entities={entities}
            user={user}
            bioLock={!!prefs.bioLock}
            onEntity={(name) => {
              // Der Name aus der «noch offen»-Warnung führt in die
              // Geräteliste, vorgefiltert – statt tot dazustehen.
              setSection('devices');
              setQuery(name);
            }}
          />
        </View>
      );
    }
    if (section === 'besuch') {
      return (
        <View style={styles.stack}>
          <BesuchScreen
            settings={settings}
            // Die Zeile im Menü soll sagen, was hier gerade entschieden
            // wurde - ohne aufs nächste Öffnen der Einstellungen zu warten.
            onStand={setBesuchStand}
            onAblaeufe={sieht('automations') ? () => setSection('automations') : undefined}
          />
        </View>
      );
    }
    if (section === 'speakers') {
      return (
        <View style={styles.stack}>
          <>
            <Musikzentrale settings={settings} entities={entities} />
            {/* Die Durchsage stand hier als breite Karte: ein leeres
                Textfeld und darunter fünfzehn Boxennamen als Chips.
                Drei Ecken von dort entfernt, wo man sie braucht. Sie
                sitzt jetzt als Kachel bei den Favoriten auf der
                Startseite - siehe DurchsageFenster in
                OverviewScreen.tsx. */}
            <SpeakersScreen settings={settings} />
          </>
        </View>
      );
    }
    if (section === 'energy') {
      return (
        <View style={styles.stack}>
          <EnergyScreen settings={settings} entities={entities} />
        </View>
      );
    }
    if (section === 'activity') {
      return (
        <View style={styles.stack}>
          {/* Zuerst der Rückblick über alle Geräte: Er hat ein
              Gedächtnis, das den Neustart übersteht. Die flüchtige
              Liste darunter zeigt, was seit dem Öffnen der App
              geschah - sie ist schneller, aber sie fängt bei jedem
              Start wieder von vorne an. */}
          <HausRueckblick settings={settings} />
          {/* Der beste Zeitpunkt für einen Ablauf ist der, an dem man
              das Muster bemerkt (Punkt 317). Von hier aus mit dem
              Gerät im Gepäck - vorher musste man es sich merken und
              drüben wiederfinden. */}
          <ActivityCard
            activity={activity}
            onAblauf={(eintrag) => {
              setAblaufSaat(eintrag.id);
              setSection('automations');
            }}
          />
        </View>
      );
    }
    if (section === 'personen') {
      return (
        <View style={styles.stack}>
          <PersonenScreen settings={settings} darfZugang={istBesitzer} entities={entities} />
        </View>
      );
    }
    if (section === 'users') {
      return (
        <View style={styles.stack}>
          <UsersScreen settings={settings} currentUser={user} entities={entities} />
        </View>
      );
    }
    if (section === 'account') {
      return (
        <View style={styles.spalte}>
          {/* Die Reihenfolge der Seite entsteht im SettingsScreen - er
              hält den Zustand (Name, Thema, Ortung), und zwei Fassungen
              davon nebeneinander schrieben sich gegenseitig zu. Was
              hier steht, sind die Karten, die anderswo wohnen und dort
              in ihren Block gereicht werden. */}
          <SettingsScreen
            initial={settings}
            onSave={onSaveSettings}
            user={user}
            embedded
            nur="konto"
            onRenamed={benutzerNeuLaden}
            // Die zwei Reihenfolge-Schalter standen auf der Räume-Seite
            // selbst - zwei breite Zeilen über den Raumkacheln, dort,
            // wo man ein Zimmer sucht und nichts einstellt. Sie liegen
            // im Gerätespeicher der Person, darum gehen Wert und
            // Rückruf von hier aus mit (hooks/usePrefs.ts).
            tageszeit={!!eigenePrefs.tageszeit}
            onTageszeit={setTageszeit}
            raumNutzung={!!eigenePrefs.raumNutzung}
            onRaumNutzung={setRaumNutzung}
            // Die Reihenfolge der Reiter (Punkt 670): dieselbe Ablage wie
            // die zwei Schalter darüber, nur für die Haupt-Leiste statt
            // die Kacheln darunter.
            reiter={sichtbareBereiche(
              user?.capabilities ?? [],
              hiddenSections,
              eigenePrefs.reiterOrder
            ).map((key) => ({ id: key, name: SECTION_LABEL[key] }))}
            // Zusammen mit dem, was auf diesem Gerät nicht zu sehen ist:
            // Wer am Telefon ordnet, soll dem 3D-Haus am iPad nicht die
            // Stelle nehmen (lib/reiterordnung.ts).
            onReiterOrder={(keys) =>
              setReiterOrder(reiterOrdnungMerken(eigenePrefs.reiterOrder, keys))
            }
            // «3D-Haus anzeigen» (Punkt 782). Der Rückruf hängt daran, ob
            // es das Haus für diese Person überhaupt gibt (Gast,
            // Kindermodus) - **nicht** an `hausPlatz`: Der ist auch dann
            // leer, wenn sie es selbst ausgeblendet hat, und genau dann
            // braucht sie den Schalter, um es zurückzuholen.
            haus3dZeigen={!hausAusgeblendet}
            onHaus3dZeigen={
              hausGibtEs(hausLage) ? (an: boolean) => setHaus3dAus(!an) : undefined
            }
            // «Mit dem 3D-Haus öffnen»: nur wo das Haus in der App selbst
            // steht, und ausgegraut, solange es ausgeblendet ist
            // (lib/haus3d.ts, `hausStartAngebot`).
            hausStartWahl={hausStartAngebot({
              ...hausLage,
              imRahmen: hausRahmen,
              ausgeblendet: hausAusgeblendet,
            })}
            // Das Bild hinter der Startseite (Punkt 800): wer hier wohnt
            // (edit_devices), wie beim Foto eines Zimmers.
            hintergrund={
              darfAnpassen ? (
                <Hintergrundwahl
                  settings={settings}
                  stand={hintergrundStand}
                  onChanged={setHintergrundStand}
                />
              ) : undefined
            }
            sicherheit={
              <Abschnitt
                titel="Anmeldung und Sicherheit"
                hinweis="Wer mit deinem Konto ins Haus kommt - und womit."
              >
                {/* Punkt 244 der Werkbank: Passwort wechseln und «Meine
                    Geräte» - beides beantwortet dieselbe Frage. */}
                <KontoBlatt settings={settings} user={user} />
                <BioLock enabled={!!prefs.bioLock} onChange={setBioLock} />
                {/* Nur für die Besitzerin: Die Hürde vor der Haustüre gilt
                    fürs ganze Haus, ihr Abräumen ist keine Ansichtssache. */}
                {istBesitzer ? (
                  <TuerRueckfrage enabled={prefs.doorConfirm} onChange={setDoorConfirm} />
                ) : null}
              </Abschnitt>
            }
            geraet={
              // Nur für Menschen mit eigenem iPhone - am Wandpanel und für
              // Gäste hätte die Karte keinen Ort.
              !user?.shared && user?.role !== 'gast' ? (
                <LiveTuerSchalter
                  settings={settings}
                  enabled={eigenePrefs.liveTuer !== false}
                  onChange={setLiveTuer}
                  aus={eigenePrefs.liveAus ?? []}
                  onAus={setLiveAus}
                  tuerKnopf={eigenePrefs.tuerKnopf === true}
                  onTuerKnopf={setTuerKnopf}
                />
              ) : null
            }
            // Ohne Abschnitts-Überschrift: Die Karte heisst selbst
            // «Benachrichtigungen» und sagt darunter, worum es geht -
            // die Überschrift stand nur zwei Zeilen darüber noch
            // einmal dasselbe.
            weiteres={
              <PushPrefs
                settings={settings}
                // Der Posteingang führt dorthin, wo die Meldung
                // hingehört (Punkt 472 der Werkbank) - über denselben
                // Weg wie ein Tipp auf die Mitteilung selbst, damit
                // es nicht zwei Wege zu demselben Ort gibt.
                onZiel={(schluessel) => {
                  const ziel = zielAus({ ziel: schluessel });
                  if (ziel) zumZiel.current?.(ziel);
                }}
              />
            }
          />
        </View>
      );
    }
    if (section === 'connection') {
      return (
        <View style={styles.spalte}>
          {/* Dieses Gerät plus die Dienste des Hauses (Kalender, Spotify,
              Google Home) - die Dienst-Karten sieht nur, wer die
              Konfiguration ändern darf; für alle anderen bleibt die
              Seite die Hub-Verbindung, die sie immer war. */}
          <VerbindungenScreen
            settings={settings}
            onSave={onSaveSettings}
            user={user}
            darfDienste={(user?.capabilities ?? []).includes('edit_config')}
            entities={entities}
            raeume={roomOrder}
            onRaum={darfAnpassen ? (entityId, raum) => setEntityRoom(entityId, [raum]) : undefined}
            stand={status}
            scenes={scenes}
            onSetRemoteScenes={
              darfAnpassen
                ? (entityId, remoteScenes) =>
                    setEntityMeta(entityId, { remote_scenes: remoteScenes })
                : undefined
            }
          />
        </View>
      );
    }
    if (section === 'widgets') {
      return (
        <View style={styles.stack}>
          <Widgets
            buttons={prefs.widgetButtons}
            onButtons={setWidgetButtons}
            direct={
              prefs.widgetDirect ??
              standardDirekt(prefs.widgetButtons ?? [], entities, tuerOhneRueckfrage)
            }
            onDirect={setWidgetDirect}
            stile={prefs.widgetStil}
            onStile={setWidgetStil}
            tuerOhneRueckfrage={tuerOhneRueckfrage}
            dataEnabled={!!prefs.widgetData}
            onDataEnabled={setWidgetData}
            ablage={widgetAblage}
            scenes={scenes}
            entities={entities}
          />
        </View>
      );
    }
    if (section === 'automations') {
      return (
        <View style={styles.stack}>
          {/* Was der Hub im Verlauf gesehen hat - als Angebot, nicht als
              Tat. Hier oben, weil man beim Öffnen der Abläufe ohnehin
              über Automatisieren nachdenkt. */}
          <SceneSuggestion settings={settings} onCreated={reloadScenes} />
          <AutomationsScreen
            settings={settings}
            user={user}
            entities={entities}
            scenes={scenes}
            onScenesChanged={reloadScenes}
            onNote={setNote}
            // Mit einem Gerät im Gepäck angekommen? Dann steht der
            // Editor schon offen und der Auslöser ist gesetzt.
            saatGeraet={ablaufSaat}
            onSaatVerbraucht={() => setAblaufSaat(null)}
          />
        </View>
      );
    }
    if (section === 'system') {
      return (
        <View style={styles.stack}>
          <SystemScreen
            settings={settings}
            user={user}
            entities={entities}
            push={push}
            // Dieselbe Hürde wie beim Antippen einer Kachel: Wer nicht
            // schalten darf, löst auch keine Sirene aus.
            onSignal={
              darfSchalten
                ? (entityId, command) => guardedCommand(entityId, command)
                : undefined
            }
          />
        </View>
      );
    }
    if (section === 'diagnose') {
      return (
        <View style={styles.stack}>
          <DiagnoseScreen settings={settings} />
        </View>
      );
    }
    return (
      <View style={hasSidePanel ? styles.split : styles.stack}>
        <View style={hasSidePanel ? styles.main : undefined}>
          {section === 'devices' ? (
            <View style={styles.searchRow}>
              <Ionicons name="search" size={16} color={colors.inkFaint} />
              <TextInput
                style={styles.searchInput}
                value={query}
                onChangeText={setQuery}
                placeholder="Gerät, Raum oder Gruppe suchen …"
                placeholderTextColor={colors.inkFaint}
                autoCorrect={false}
                autoCapitalize="none"
                returnKeyType="search"
                clearButtonMode="never"
              />
              {query ? (
                <Pressable
                  onPress={() => setQuery('')}
                  hitSlop={10}
                  accessibilityRole="button"
                  accessibilityLabel="Suche löschen"
                >
                  <Ionicons name="close-circle" size={18} color={colors.inkFaint} />
                </Pressable>
              ) : null}
            </View>
          ) : null}
          {section === 'devices' ? (
            <>
              {/* Die vier Fragen, mit denen man diese Seite öffnet – als
                  Knöpfe statt als Scrollarbeit. Die Zahl sagt gleich, ob
                  sich das Antippen lohnt. */}
              <View style={styles.filterRow}>
                {(
                  [
                    ['offline', 'Nicht erreichbar'],
                    ['batterie', 'Batterie'],
                    ['ohne-raum', 'Ohne Raum'],
                    ['ausgeblendet', 'Ausgeblendet'],
                  ] as const
                ).map(([key, label]) => {
                  const anzahl = shown.filter((entity) =>
                    passtFilter(entity, key, hidden)
                  ).length;
                  const an = deviceFilter === key;
                  if (anzahl === 0 && !an) return null;
                  return (
                    <Pressable
                      key={key}
                      onPress={() => setDeviceFilter(an ? '' : key)}
                      accessibilityRole="switch"
                      accessibilityState={{ checked: an }}
                      style={[styles.filterChip, an && styles.filterChipOn]}
                    >
                      <Text style={[styles.filterChipText, an && styles.filterChipTextOn]}>
                        {label} · {anzahl}
                      </Text>
                    </Pressable>
                  );
                })}
              </View>
              {/* Die Sortierung in eigener Zeile. Sie stand bisher in
                  derselben Reihe, nach hinten geschoben von einem
                  `flex: 1`-Abstandhalter - und die Reihe bricht um: Bei
                  vier Filtern lagen «Ausgeblendet · 7» und «eigene
                  Reihenfolge» in der zweiten Zeile an den beiden Enden,
                  mit einer Handbreit Leere dazwischen. Das sah nach
                  Fehler aus. Rechts und für sich ist sie ausserdem
                  ehrlicher: Sie filtert nichts, sie ordnet.

                  Und sie zählt nicht mehr durch: Der Knopf sprang zur
                  nächsten von vier Reihenfolgen, und was es überhaupt zu
                  holen gibt, sah man nie - man tippte, bis das Richtige
                  dastand, und wer eins zu weit kam, tippte dreimal
                  weiter. Jetzt geht eine Liste auf, in der die vier mit
                  einem Satz dabeistehen. */}
              <Pressable
                onPress={() => setSortOffen(true)}
                accessibilityRole="button"
                accessibilityLabel={`Sortierung: ${sortierungsWort(deviceSort)}. Ändern`}
                style={[styles.filterChip, { alignSelf: 'flex-end' }]}
              >
                <Ionicons name="swap-vertical" size={12} color={colors.ink} />
                <Text style={styles.filterChipText}>{sortierungsWort(deviceSort)}</Text>
              </Pressable>
              <Modal
                visible={sortOffen}
                transparent
                animationType="fade"
                onRequestClose={() => setSortOffen(false)}
              >
                <Pressable
                  style={styles.sortHintergrund}
                  onPress={() => setSortOffen(false)}
                >
                  <Pressable style={styles.sortBlatt} onPress={() => {}}>
                    <Text style={styles.sortTitel}>Reihenfolge</Text>
                    {SORTIERUNGEN.map((eintrag) => {
                      const an = deviceSort === eintrag.key;
                      return (
                        <Pressable
                          key={eintrag.key}
                          onPress={() => {
                            setDeviceSort(eintrag.key);
                            setSortOffen(false);
                          }}
                          accessibilityRole="radio"
                          accessibilityState={{ selected: an }}
                          style={({ pressed }) => [
                            styles.sortZeile,
                            pressed && { opacity: 0.7 },
                          ]}
                        >
                          <Ionicons
                            name={an ? 'radio-button-on' : 'radio-button-off'}
                            size={18}
                            color={an ? colors.accent : colors.inkFaint}
                          />
                          <View style={{ flex: 1, minWidth: 0 }}>
                            <Text style={[styles.sortWort, an && { color: colors.accent }]}>
                              {eintrag.label}
                            </Text>
                            <Text style={styles.sortHinweis}>{eintrag.hinweis}</Text>
                          </View>
                        </Pressable>
                      );
                    })}
                  </Pressable>
                </Pressable>
              </Modal>
            </>
          ) : null}
          {/* «Noch einzurichten» steht wieder oben (Punkt 759) - aber
              zugeklappt, als eine Zeile. Nach unten gewandert war die
              Karte mit Punkt 550, weil sie offen stand und bei achtzig
              Geräten ohne Raum eine Bildschirmlänge frass. Zugeklappt
              ist sie ein Hinweis, und der gehört vor die Liste: Wer ein
              neues Gerät sucht, sucht es zuerst hier. */}
          {section === 'devices' && darfAnpassen && !searching ? (
            <Einrichtungshilfe
              entities={entities}
              raeume={rooms.filter((name) => name !== ALL_ROOMS)}
              onRaum={(entityId, raum) => setEntityRoom(entityId, [raum])}
              onName={(entityId, name) => setEntityMeta(entityId, { name })}
            />
          ) : null}

          {searching ? (
            <Text style={styles.searchCount}>
              {rest.length === 0
                ? 'Nichts gefunden.'
                : `${rest.length} ${rest.length === 1 ? 'Gerät' : 'Geräte'} gefunden`}
            </Text>
          ) : null}
          {/* Bei sechs Kameras ist die feste Reihenfolge die richtige,
              solange nichts los ist - man greift nach der Kamera, von
              der man weiss, wo sie steht. Sobald etwas los ist, ist sie
              die falsche. Deshalb umschaltbar, und zwar je Person: Am
              Wandpanel im Flur will man etwas anderes als auf dem
              Telefon. */}
          {section === 'cameras' && rest.length > 1 && !editing ? (
            <Pressable
              onPress={() => setWandOffen(true)}
              accessibilityRole="button"
              accessibilityLabel="Alle Kameras nebeneinander zeigen"
              style={({ pressed }) => [styles.kameraSort, pressed && { opacity: 0.8 }]}
            >
              <Ionicons name="grid-outline" size={18} color={colors.onGradientSoft} />
              <View style={{ flex: 1 }}>
                <Text style={styles.reorderText}>Alle nebeneinander</Text>
                <Text style={styles.kameraSortHint}>
                  Standbilder, die sich von selbst auffrischen – antippen zeigt eine gross
                  und live.
                </Text>
              </View>
              <Ionicons name="chevron-forward" size={22} color={colors.inkFaint} />
            </Pressable>
          ) : null}
          {section === 'cameras' && rest.length > 1 && !editing ? (
            <Pressable
              onPress={() => setKameraDynamisch(!eigenePrefs.kameraDynamisch)}
              accessibilityRole="switch"
              accessibilityState={{ checked: !!eigenePrefs.kameraDynamisch }}
              accessibilityLabel={
                eigenePrefs.kameraDynamisch
                  ? 'Kameras wieder in fester Reihenfolge zeigen'
                  : 'Kameras nach Bewegung sortieren'
              }
              style={({ pressed }) => [styles.kameraSort, pressed && { opacity: 0.8 }]}
            >
              <Ionicons
                name={eigenePrefs.kameraDynamisch ? 'walk' : 'list-outline'}
                size={18}
                color={eigenePrefs.kameraDynamisch ? colors.accent : colors.onGradientSoft}
              />
              <View style={{ flex: 1 }}>
                <Text style={styles.reorderText}>
                  {eigenePrefs.kameraDynamisch ? 'Bewegung zuerst' : 'Feste Reihenfolge'}
                </Text>
                <Text style={styles.kameraSortHint}>
                  {eigenePrefs.kameraDynamisch
                    ? 'Was gerade meldet, steht oben – danach das eben Gewesene. Gilt nur für dich.'
                    : 'Immer dieselbe Reihenfolge, egal was gerade passiert.'}
                </Text>
              </View>
              <Ionicons
                name={eigenePrefs.kameraDynamisch ? 'toggle' : 'toggle-outline'}
                size={30}
                color={eigenePrefs.kameraDynamisch ? colors.accent : colors.inkFaint}
              />
            </Pressable>
          ) : null}
          {/* Die zwei Schalter für die Reihenfolge - Kacheln nach
              Tageszeit und Räume nach Nutzung - standen hier, als zwei
              breite Zeilen über den Raumkacheln. Sie wohnen jetzt in
              den Kontoeinstellungen unter «Kacheln»: Eine Reihenfolge
              stellt man einmal ein, und bis dahin nahmen sie auf der
              Seite, auf der man ein Zimmer sucht, den Platz von zwei
              Raumkacheln weg. Was sie bewirken, steht unverändert in
              lib/tageszeit.ts und in der Sortierung der Raumliste. */}
          <Modal
            visible={reorderOpen}
            animationType="slide"
            onRequestClose={() => setReorderOpen(false)}
          >
            <View style={styles.reorderSheet}>
              <View style={styles.reorderHead}>
                <Text style={styles.reorderTitle}>Reihenfolge</Text>
                <Pressable
                  onPress={() => setReorderOpen(false)}
                  accessibilityLabel="Fertig"
                >
                  <Ionicons name="checkmark" size={26} color={colors.ink} />
                </Pressable>
              </View>
              <Text style={styles.reorderHint}>
                Am Griff ☰ ziehen, um die Kacheln umzusortieren. Die Reihenfolge gilt für
                diese Ansicht und wird bei deinem Benutzer gespeichert – sie erscheint so
                auf allen deinen Geräten.
              </Text>
              <ScrollView
                contentContainerStyle={{ paddingBottom: 40 }}
                scrollEnabled={!ordnenZieht}
              >
                <DraggableList
                  onDragging={setOrdnenZieht}
                  // Bewusst die ungefilterte Liste: sortiert wird immer über
                  // alle Geräte der Ansicht, auch wenn gerade gesucht wurde.
                  items={[...shown]
                    .sort(byOrder)
                    .map((entity) => ({ id: entity.id, name: entity.name }))}
                  onReorder={(ids) => (orderScope ? setOrder(orderScope, ids) : undefined)}
                />
              </ScrollView>
            </View>
          </Modal>
          {/* Im „Alle“-Modus alle Szenen, im Raum nur dessen Szenen. */}
          {section === 'home' && room === ALL_ROOMS ? (
            <>
              {/* Keine Kürzel mehr über der Raumliste: Szenen stehen in
                  ihrem Raum. Die Übersicht soll die Räume zeigen, nicht
                  mit Knöpfen beginnen, die man einmal am Tag braucht –
                  «Alles aus» steht deshalb unten, nach den Räumen, und
                  der Widget-Knopf öffnet seine Rückfrage direkt. */}
              {/* Die Klimazeile steht seit Punkt 509 oben im Kopf, neben
                  der Begrüssung - hier bliebe sie eine Zeile zwischen
                  Kopf und Kacheln, während der Platz neben «Guten
                  Morgen» leer stünde. */}
              {/* Ohne Knopf: Auf der Startseite stand «Alles aus» im
                  Weg - dort will man Licht und Storen, nicht das Haus
                  abschalten. Für einen Raum bleibt er (Räume →
                  Filterzeile), und wer ihn sich aufs Widget gelegt hat,
                  drückt ihn dort: Dessen Rückfrage geht hier auf. */}
              <AllOff
                entities={entities}
                locked={locked}
                onCommand={guardedCommand}
                onRecordUndo={merkeGriff}
                openSignal={allOffSignal}
                ohneKnopf
              />
            </>
          ) : null}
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
                    Wohnung geht. Gilt für alle im Haus; ohne eigene Reihenfolge zählt die
                    aus der config.yaml.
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
                <Text
                  style={[styles.raumTitel, { flexShrink: 1 }]}
                  numberOfLines={1}
                >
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
                          style={
                            klima.temp ? styles.raumKlimaSub : styles.raumKlimaTemp
                          }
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
                      <Ionicons name="walk" size={15} color={bewegungsSignal(colors).farbe} />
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
          {/* Kacheln anpassen heisst: verschieben, ausblenden, sperren,
              Gruppen vergeben. Es prägt die Ansicht für alle im Haus -
              aber genau darum steht es auch Mitbewohnern zu: Wer hier
              wohnt, richtet mit ein. Der Hub verlangt für Name, Raum und
              Gruppe dieselbe Fähigkeit (edit_devices); nur Gäste bleiben
              beim Bedienen. */}
          {darfAnpassen &&
          // Nicht auf der Geräteseite (Punkt 759): Dort öffnet ein Tipp
          // auf die Zeile das Gerät samt allem, was sich anpassen lässt.
          (section === 'home' || section === 'light' || section === 'covers') &&
          // Im Raum steht der Knopf hinter dem ···-Menü; nur während des
          // Anpassens bleibt «Fertig» immer sichtbar.
          (section !== 'home' || room === ALL_ROOMS || raumMenue || editing) ? (
            <Pressable
              onPress={() => setEditing((value) => !value)}
              accessibilityRole="button"
              accessibilityLabel={editing ? 'Anpassen beenden' : 'Kacheln anpassen'}
              style={({ pressed }) => [styles.editToggle, pressed && { opacity: 0.7 }]}
            >
              <Ionicons
                name={editing ? 'checkmark' : 'options-outline'}
                size={14}
                color={colors.onGradientSoft}
              />
              <Text style={styles.editToggleText}>{editing ? 'Fertig' : 'Anpassen'}</Text>
            </Pressable>
          ) : null}

          {/* Hinter «Anpassen» statt davor. Es stand bisher noch vor dem
              Zurück-Link, also ganz oben - über der Zeile, mit der man
              die Seite überhaupt verlässt. Erst wohin man ist, dann was
              man hier tun kann. */}
          {orderScope &&
          !searching &&
          rest.length > 1 &&
          (section !== 'home' || room === ALL_ROOMS || raumMenue) ? (
            <Pressable
              onPress={() => setReorderOpen(true)}
              accessibilityRole="button"
              style={({ pressed }) => [styles.reorderButton, pressed && { opacity: 0.8 }]}
            >
              <Ionicons name="swap-vertical" size={16} color={colors.onGradient} />
              <Text style={styles.reorderText}>Reihenfolge ändern</Text>
            </Pressable>
          ) : null}

          {/* «So wie jetzt» – aus dem Zimmer heraus. Der Weg über die
              Abläufe war der Grund, warum das kaum jemand tat: Bis man
              dort ist, hat jemand die Küche umgeschaltet. Nur im Raum,
              denn nur dort ist «jetzt» eine Stimmung und nicht der
              Zustand des ganzen Hauses. */}
          {/* Vom Zimmer aus hereinholen (Punkt 756): Bisher sah man hier
              nur, was schon drin war - wer ein Gerät vermisste, musste
              das Zimmer verlassen und es unter allen anderen suchen. */}
          {darfAnpassen && echterRaum && !searching && raumMenue ? (
            <Pressable
              onPress={() => setHolenOffen(true)}
              accessibilityRole="button"
              style={({ pressed }) => [styles.reorderButton, pressed && { opacity: 0.8 }]}
            >
              <Ionicons name="add" size={16} color={colors.onGradient} />
              <Text style={styles.reorderText}>Gerät hinzufügen</Text>
            </Pressable>
          ) : null}
          {darfSzenen && categorized && !searching && raumMenue ? (
            <Pressable
              onPress={() => setSzeneAufnehmen((offen) => !offen)}
              accessibilityRole="button"
              accessibilityState={{ expanded: szeneAufnehmen }}
              style={({ pressed }) => [styles.reorderButton, pressed && { opacity: 0.8 }]}
            >
              <Ionicons name="camera-outline" size={16} color={colors.onGradient} />
              <Text style={styles.reorderText}>Szene aufnehmen</Text>
            </Pressable>
          ) : null}
          {darfSzenen && categorized && szeneAufnehmen ? (
            <SzeneAufnehmen
              room={room}
              items={inRoom}
              onSpeichern={async (name, aktionen) => {
                await hub.post(
                  '/api/scenes',
                  { name, actions: aktionen, room, icon: raumSymbol(room) },
                  { still: true }
                );
                reloadScenes();
                setNote(`Szene «${name}» angelegt`);
              }}
              onSchliessen={() => setSzeneAufnehmen(false)}
            />
          ) : null}

          {/* Die Gruppen schalten ist Bedienung, nicht Einrichtung (Punkt
              759): «Storen Süd runter» gehört auf die Storenseite, nicht
              über die Liste aller Geräte unter den Einstellungen. */}
          {(section === 'light' || section === 'covers') && !editing ? (
            <GroupControls
              entities={entities.filter((entity) =>
                section === 'light' ? entity.kind === 'light' : entity.kind === 'cover'
              )}
              groups={groupNames.filter((name) =>
                entities.some(
                  (entity) =>
                    entity.group === name &&
                    (section === 'light' ? entity.kind === 'light' : entity.kind === 'cover')
                )
              )}
              onCommand={guardedCommand}
            />
          ) : null}

          {/* Messpunkt für die Kachelbreite immer vorhanden. */}
          <View
            // Auch über den Raumkacheln nur der Messpunkt (Punkt 762):
            // Als leeres Raster brachte er dessen oberen Rand mit, und
            // zwischen «Anpassen» und der ersten Kachel klaffte eine
            // doppelte Lücke.
            style={grouped || categorized || roomTiles ? styles.measure : styles.grid}
            onLayout={(event) => setGridWidth(event.nativeEvent.layout.width)}
          >
            {!grouped && !categorized && !roomTiles && cardWidth
              ? running.map((entity) => renderCard(entity))
              : null}
          </View>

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

          {/* Der Küchen-Timer gehört in die Küche - dort steht man, wenn
              die Nudeln aufgesetzt sind, und nicht in der Raumübersicht. */}
          {section === 'home' && room !== ALL_ROOMS && istKueche(room) ? (
            <KitchenTimer settings={settings} />
          ) : null}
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
                              style={[
                                styles.filterChipText,
                                auf && styles.filterChipTextOn,
                              ]}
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
                      <Text style={styles.groupZahl}>  {group.items.length}</Text>
                    ) : null}
                  </Text>
                  <View style={styles.grid}>
                    {/* `imRaumblock`: Man steht in einem Zimmer, jede
                        Kachel darin gehört dazu. Ohne das stand unter
                        jedem der sechs Bürolichter noch einmal «Büro» -
                        sechsmal dieselbe Auskunft, und die einzige Stelle
                        im Bild, die den Raum überhaupt nannte. */}
                    {cardWidth
                      ? group.items.map((entity) => renderCard(entity, true))
                      : null}
                  </View>
                </View>
              ))}
            </>
          ) : null}

          {/* Der Hinweis gehört dorthin, wo gezogen werden kann - auch
              über die nach Zimmern gruppierte Ansicht, in der es bisher
              gar nicht ging. */}
          {grouped && dragEnabled && groups.some((group) => group.items.length > 1) ? (
            <Text style={styles.sectionLabel}>
              Kacheln am Griff ✥ an die gewünschte Stelle ziehen – innerhalb ihres Zimmers
            </Text>
          ) : null}

          {/* „Alle“ mit vielen Räumen: nach Zimmer gruppiert. */}
          {grouped
            ? groups.map((group) => (
                <View key={group.key} style={styles.group}>
                  <Text style={styles.groupLabel}>{group.label}</Text>
                  <View style={styles.grid}>
                    {cardWidth
                      ? group.items.map(
                          zellen(
                            groupScope(group.key, gruppenBereich),
                            group.items,
                            group.key !== FAVORITEN
                          )
                        )
                      : null}
                  </View>
                </View>
              ))
            : null}

          {!grouped &&
          !categorized &&
          !roomTiles &&
          running.length > 0 &&
          rest.length > 0 ? (
            <Text style={styles.sectionLabel}>Ruhend</Text>
          ) : null}
          {!grouped && !categorized && !roomTiles && dragEnabled && rest.length > 1 ? (
            <Text style={styles.sectionLabel}>
              Kacheln am Griff ✥ an die gewünschte Stelle ziehen
            </Text>
          ) : null}
          {/* Warum die Griffe fehlen, statt sie wortlos wegzulassen: In
              einer gefilterten Liste zu ordnen ergäbe eine Reihenfolge,
              die nur zu dieser Suche passt. */}
          {editing && searching ? (
            <Text style={styles.sectionLabel}>
              Zum Ordnen die Suche leeren – in einer gefilterten Liste zu ziehen ergäbe eine
              Reihenfolge, die nur dazu passt.
            </Text>
          ) : null}
          {/* Info-Symbol bei automatischen Vorschlägen (Punkt 676 der
              Werkbank): hinweisGelernt() gab es schon, nur ohne Stelle,
              die es zeigt - eine umsortierte Startseite ohne Erklärung
              hält man für Zufall, nicht für eine Regel. Nur, wenn
              wirklich etwas gelernt ist, nicht schon bei der blossen
              Tageszeit-Sortierung - und nur in der Ansicht, die `rest`
              tatsächlich zeigt: In der nach Zimmer gruppierten Ansicht
              zum Beispiel bleibt die Reihenfolge unberührt, dort wäre
              der Hinweis eine falsche Auskunft. */}
          {!editing &&
          !grouped &&
          !categorized &&
          !roomTiles &&
          abschnitt &&
          gelernt(kachelZaehler, abschnitt.key, now.getTime()).length > 0 ? (
            <View style={styles.gewohnheitZeile}>
              <Ionicons name="information-circle-outline" size={13} color={colors.inkFaint} />
              <Text style={[styles.sectionLabel, { marginTop: 0 }]}>
                {hinweisGelernt(abschnitt)}
              </Text>
            </View>
          ) : null}
          {section === 'devices' ? (
            <Geraeteliste
              entities={rest}
              sortierung={deviceSort}
              hidden={hidden}
              onOeffnen={(entity) => setGeraetOffen(entity.id)}
            />
          ) : !grouped && !categorized && !roomTiles ? (
            <View style={styles.grid}>{cardWidth ? rest.map(renderCell) : null}</View>
          ) : null}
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
        </View>

        {/* Im Zimmer bleibt die Spalte ganz weg: Wetter und die Musik
            des Hauses gehören dort nicht hin (lib/seitenspalte.ts), und
            die Box des Zimmers steht jetzt oben im Raumkopf. Damit
            entfällt auch das Ausrichten der Medienkarte auf die erste
            Kachel - drei gemessene Höhen weniger. */}
        <SidePanel
          entities={entities}
          width={hasSidePanel ? panelWidth : undefined}
          room={offenerRaum}
          // «Räume» selbst bekommt sie auch nicht: Dort sucht man ein
          // Zimmer, und die Raumkacheln leben von der Breite ihrer
          // Fotos (lib/seitenspalte.ts).
          roomList={section === 'home' && room === ALL_ROOMS}
          // Und die Geräteliste ebenso wenig (Punkt 549): Dort sucht
          // man ein bestimmtes Gerät, mit Suchfeld und Filtern darüber.
          deviceList={section === 'devices'}
          // Und Licht, Storen, Kameras (Punkt 577): Dort will man
          // fahren und schalten, nicht das Wetter lesen.
          geraeteseite={section === 'light' || section === 'covers' || section === 'cameras'}
          onCommand={guardedCommand}
        />
      </View>
    );
  };

  return (
    <HubProvider settings={settings} entities={entities} user={user}>
    <MeldungsProvider meldungen={meldungen} blaetter={blattstapel} beruehrt={beruehrt}>
      <View
        style={styles.root}
        onTouchStart={beruehrt}
        {...zurueckWischen}
      >
        {/* Das Foto hinter der Startseite (Punkt 800) - ganz unten, vor
            allem anderen, und ohne Berührung. */}
        {hintergrundAdresse ? <HintergrundBild url={hintergrundAdresse} /> : null}
        {/* Auch links und rechts (Punkt 523): Im Querformat liegt die
            Aussparung des iPhones seitlich, und ohne diese Ränder sass
            die Leiste unter ihr. */}
        <View
          style={[
            styles.frame,
            { paddingTop: insets.top, paddingLeft: insets.left, paddingRight: insets.right },
          ]}
          {...bereichWischen}
          {...zimmerWischen}
        >
          {hasRail ? (
            <Rail
              active={railAktiv}
              onSelect={waehleBereich}
              vertical
              capabilities={user?.capabilities ?? []}
              hidden={hiddenSections}
              ton={leistenTon}
              reihenfolge={eigenePrefs.reiterOrder}
            />
          ) : null}

          {/* Der Ortswechsel als Bewegung: Beim Sprung von «Räume» zu
              «Licht» oder in ein Zimmer blendet die Seite kurz auf und
              kommt ein Stück von unten. Aus dem Umschalten wird ein
              Gehen - und wer weniger Bewegung eingestellt hat, bekommt
              keine (components/Auftritt.tsx). */}
          <Auftritt schluessel={`${section}:${room}`} style={styles.scroll}>
          <ScrollView
            ref={blatt}
            style={styles.scroll}
            contentContainerStyle={styles.content}
            showsVerticalScrollIndicator={false}
            // Während eine Kachel am Finger hängt, darf die Seite nicht
            // mitscrollen: Sonst wandert der Inhalt unter der Kachel weg,
            // sie bleibt scheinbar an ihrem Platz kleben, und beim
            // Loslassen landet sie dort, wo sie war.
            scrollEnabled={!drag}
            // Die Tastatur schiebt den Inhalt hoch, statt sich darüber zu
            // legen. Punkt 11 der Werkbank hat das damals nur für die
            // Fenster gelöst (KeyboardAvoidingView in TopStrip) - die
            // eingebetteten Seiten hängen aber alle in diesem einen
            // ScrollView, und dort blieb das Feld unter der Tastatur:
            // gemeldet beim Erfassen eines Gutscheins, wo Notiz und Link
            // ganz unten stehen. Ein KeyboardAvoidingView um die ganze
            // Seite wäre das gröbere Mittel (es staucht das Layout);
            // diese Zeile schiebt nur den Rollbereich, wie es iOS in
            // seinen eigenen Apps tut. Auf Android und im Browser ohne
            // Wirkung - beide brauchen sie nicht (lib/plattform.ts).
            automaticallyAdjustKeyboardInsets
            // Und ein Tipp auf einen Chip wirkt sofort, statt erst die
            // Tastatur zu schliessen: «Unbegrenzt» oder eine Kategorie
            // im Gutschein-Formular brauchte sonst zwei Tipper.
            keyboardShouldPersistTaps="handled"
          >
            {status === 'signed_out' ? (
              // Der Hub hat das Token abgewiesen (Punkt 579 der Werkbank):
              // beendet unter «Meine Geräte», Passwort gewechselt. Das ist
              // kein Ausfall, und der Knopf führt dorthin, wo der Weg
              // zurück liegt - die Konto-Seite mit den Verbindungsfeldern.
              <View style={styles.offlineBanner}>
                <Ionicons name="log-out-outline" size={16} color={colors.warn} />
                <Text style={styles.offlineText} numberOfLines={2}>
                  Dieses Gerät wurde abgemeldet.
                </Text>
                <Pressable
                  accessibilityRole="button"
                  onPress={() => {
                    onSaveSettings({ ...settings, token: '' });
                    setSection('account');
                  }}
                  style={({ pressed }) => [styles.offlineKnopf, pressed && { opacity: 0.7 }]}
                >
                  <Text style={styles.offlineKnopfText}>Neu anmelden</Text>
                </Pressable>
              </View>
            ) : status === 'paused' ? (
              // Zeitfenster zu (Punkt 624 der Werkbank): kein kaputtes Haus,
              // sondern Feierabend. Die App verbindet von selbst wieder,
              // sobald es aufgeht - deshalb kein Knopf.
              <View style={styles.offlineBanner}>
                <Ionicons name="moon-outline" size={16} color={colors.warn} />
                <Text style={styles.offlineText} numberOfLines={2}>
                  {pausenSatz(pausiertBis, now.getTime())}
                </Text>
              </View>
            ) : ausfall && entities.length > 0 ? (
              // Getrennt, aber wir haben den letzten Stand: lieber alte Werte
              // mit deutlichem Hinweis als eine leere Seite. Geschaltet wird
              // trotzdem nicht - die Befehle liefen ins Leere.
              //
              // Erst nach der Gnadenfrist (hooks/useAusfall.ts): Beim
              // Aufwachen verbindet die App grundsätzlich neu, und der
              // Balken schob dabei jedes Mal die Seite nach unten und
              // beim Verschwinden wieder hoch - der erste Tipp traf den
              // Inhalt im Sprung. Den Verbindungsstand selbst zeigt
              // derweil die Kopfzeile.
              <View style={styles.offlineBanner}>
                <Ionicons name="cloud-offline-outline" size={16} color={colors.warn} />
                <Text style={styles.offlineText} numberOfLines={2}>
                  {status === 'connecting' ? 'Verbinde …' : 'Keine Verbindung'} – gezeigt
                  wird der letzte bekannte Stand
                  {cachedAt ? ` von ${uhr(cachedAt)}` : ''}.
                </Text>
              </View>
            ) : null}
            <Auffangnetz bereich="Die Kopfzeile" onFehler={merkeAbsturz}>
              <TopStrip
                entities={entities}
                status={status}
                now={now}
                hidden={hidden}
                ungezaehlt={ungezaehlt}
                locked={locked}
                onCommand={guardedCommand}
                onPosteingang={posteingangOeffnen}
                posteingangZaehler={posteingangZaehler}
                {...(hiddenSections.includes('family')
                  ? {}
                  : {
                      shopping: einkauf,
                      shops: laeden,
                      lernLog: prefs.einkaufLernen,
                      onShoppingDone: hakeAb,
                      onShoppingRemove: entferneEinkauf,
                      onShoppingCount: setzeMenge,
                      knownItems: bekannt,
                      onShoppingAdd: kaufeEin,
                      // «Heute: Lasagne» ab 15 Uhr (Punkt 587); der Tipp
                      // öffnet den Essensplan, dort ist das Rezept einen
                      // Tipp entfernt.
                      tagesgericht: section === 'start' ? tagesgerichtZeile(startMeals, now) : null,
                      onTagesgericht: () => {
                        setSection('family');
                        setFamilienModul('meals');
                      },
                    })}
                showClock={!!settings.panel}
                queued={queued}
                // Erst beim Antippen holen: Ein Dauerabruf für ein Fenster,
                // das selten jemand öffnet, wäre Verschwendung. Die Bilder
                // gleich mit - dieselbe Gelegenheit, derselbe Moment.
                onLoadPresence={async () => {
                  const [antwort, bilder] = await Promise.all([
                    hub.get<{ people?: Person[] } | null>('/api/presence', {
                      still: true,
                    }),
                    hub.get<{ images?: Record<string, number> } | null>(
                      '/api/persons/images',
                      { fallback: null, still: true }
                    ),
                  ]);
                  setPersonenbilder(bilder?.images ?? {});
                  return antwort?.people ?? [];
                }}
                personenbildUrl={personenbildUrl}
                // Auf der Startseite wird die Kopfzeile zur gerahmten
                // Begrüssungskarte - gleiche Angaben, gleiche Fenster,
                // nur als Karte. Begrüssung und Randnotizen ziehen mit
                // hinein.
                karte={section === 'start'}
                // Nur auf der Startseite: In der Kopfzeile der übrigen
                // Bildschirme wäre das Symbol ein Fremdkörper, und der
                // Weg über die Benutzerverwaltung bleibt ja.
                gaesteWlan={
                  section === 'start' ? (
                    <GaesteWlanKarte
                      settings={settings}
                      headers={{ Authorization: `Bearer ${settings.token}` }}
                      canConfigure={istBesitzer}
                    />
                  ) : undefined
                }
                // Neben dem WLAN, aus demselben Grund: Es klingelt, und
                // der Besuchsmodus soll jetzt laufen - nicht drei Tipps
                // später. Dieselbe Karte wie unter Einstellungen →
                // Besuch, und sie meldet ihren Stand auch von hier aus
                // ans Menü zurück.
                besuch={
                  section === 'start' ? (
                    <BesuchKarte settings={settings} onStand={setBesuchStand} />
                  ) : undefined
                }
                // Läuft er, leuchtet das Zeichen. Ein Modus, der die
                // Abläufe des ganzen Hauses ruhen lässt, darf nicht
                // hinter einem Symbol liegen, das aussieht wie sonst -
                // man schaltet ihn abends ein und denkt am Morgen nicht
                // mehr daran.
                besuchLaeuft={!!besuchStand?.active}
                gruss={begruessung(settings, user, now)}
                // Nur die laufenden Geräte - der Türhinweis stünde
                // doppelt da, der Chip «offen» in der Karte sagt es schon.
                zusatz={
                  section === 'start' ? (
                    <RunningAppliances entities={entities} onGrill={(grill) => setGrillBlattFuer(grill.id)} />
                  ) : undefined
                }
                onKalender={
                  section === 'start'
                    ? (art) => setKalenderSignal((s) => ({ art, n: s.n + 1 }))
                    : undefined
                }
                // Ein Tipp auf «saugt» öffnet das Reinigungsblatt des
                // Saugers auf der Startseite (Punkt 635) - mit Karte,
                // Zimmern und Zonen. Vorher führte er in die Geräteliste,
                // nach dem Namen gefiltert: die Kachel, nicht das Blatt.
                onVacuum={() => {
                  setSection('start');
                  setSaugerSignal((n) => n + 1);
                }}
              />
            </Auffangnetz>

            {/* Auf einer Einstellungsseite steht statt der Begrüssung ihr
                Name - und der Name ist der Wechsler
                (components/einstellungen/Kopf.tsx). «Guten Abend, Stefan»
                über den Integrationen war siebzig Punkte Höhe für etwas,
                das beim Einrichten niemand braucht. Zweispaltig bleibt
                alles wie es war: Dort steht das Menü ohnehin daneben. */}
            {/* Im Zimmer keine Begrüssung: «Guten Abend, Stefan» über dem
                Raumnamen war siebzig Punkte Höhe für etwas, das man beim
                Betreten der Startseite schon gelesen hat. */}
            {einstellungsKopf ??
              (section === 'start' || (section === 'home' && room !== ALL_ROOMS) ? null : (
              <View style={grussSpieler ? styles.grussReihe : undefined}>
              <View style={grussSpieler ? styles.grussLinks : undefined}>
              <View style={styles.greetingRow}>
                <View style={styles.greeting}>
                  {/* Eine Zeile, nicht zwei: «Hallo Stefan,» mit «Guten
                      Abend.» darunter begrüsste zweimal - so spricht
                      niemand. Beides steht jetzt in einem Satz
                      (lib/begruessung.ts). */}
                  <Text
                    style={[
                      styles.greetingLine,
                      !hasRail && { fontSize: type.greetingSmall },
                    ]}
                  >
                    {begruessung(settings, user, now)}
                  </Text>
                </View>
                <View style={styles.greetingNotes}>
                  {/* Die Suche sitzt in den Einstellungen. Auf der Startseite
                    stand sie neben Begrüssung und Hausstand - und nahm dort
                    Platz weg für etwas, das man selten braucht: Wer ein
                    Gerät sucht, geht ohnehin in die Geräteliste. */}
                  <RunningAppliances entities={entities} onGrill={(grill) => setGrillBlattFuer(grill.id)} />
                  <OpenDoors entities={entities} />
                </View>
              </View>
              {/* Das Klima unter der Begrüssung, nicht mehr als eigene
                  Zeile über den Kacheln: So trägt die linke Hälfte des
                  Kopfs etwas - wie im Zimmer, wo dort Name, Klima und
                  Fakten stehen - und die Seite wird um eine Zeile
                  kürzer statt um eine länger. */}
              {section === 'home' && room === ALL_ROOMS ? (
                <ClimateOverview settings={settings} entities={entities} />
              ) : null}
              </View>
              {/* Und rechts daneben der Medienplayer - dieselbe Karte,
                  die im Zimmer im Raumkopf steht (imKopf: ohne Rand,
                  ohne eigene Überschrift). Sie stand auf der Raumliste
                  bis vor Kurzem in der Spalte rechts; die ist dort weg
                  (Punkt 507), und die Musik des Hauses war damit auch
                  weg. Im Kopf kostet sie keine Kachelspalte, denn neben
                  «Guten Morgen» lag ohnehin nichts. */}
              {grussSpieler ? (
                <View style={styles.grussMusikkarte}>
                  <MediaPanel
                    entity={grussSpieler}
                    players={musik.players}
                    activeDevice={musik.activeDevice}
                    onSelect={musik.waehlen}
                    onCommand={guardedCommand}
                    wunschBox={musik.wunschBox}
                    imKopf
                  />
                </View>
              ) : null}
              </View>
              ))}

            {/* Je Bereich ein eigenes Netz: Reisst die Kameraansicht, sollen
              Licht und Storen bedienbar bleiben. Ein Haus, das zu drei
              Vierteln geht, ist mehr wert als eines, das gar nicht mehr
              reagiert. Der Schlüssel wechselt mit dem Bereich, damit ein
              gefangener Fehler beim Weiterblättern nicht kleben bleibt. */}
            <Auffangnetz
              key={section}
              bereich={SECTION_LABEL[section] ?? 'Dieser Bereich'}
              onFehler={merkeAbsturz}
            >
              {zweispaltig ? (
                <View style={styles.settingsSplit}>
                  <View style={styles.settingsRail}>
                    {/* Auf dem iPad steht alles untereinander, Haus und
                        Einrichtung durch eine Überschrift getrennt. Hier
                        einen Zwischenschritt einzubauen wäre ein Tipp
                        für nichts: Die Spalte ist breit genug für beides,
                        und der Sinn der Trennung war, die täglichen Wege
                        auf dem Telefon kurz zu halten. */}
                    {[...hausPunkte, ...adminPunkte].map((item, index) => {
                      const aktiv = item.key === section;
                      // Die Überschrift steht vor dem ersten Punkt der
                      // Einrichtung - dort, wo das Haus aufhört.
                      const trennt = adminPunkte.length > 0 && index === hausPunkte.length;
                      return (
                        <React.Fragment key={item.key}>
                          {trennt ? (
                            <Text style={styles.settingsRailGruppe}>Administrator</Text>
                          ) : null}
                          <Pressable
                            onPress={() => geheZuPunkt(item.key)}
                            accessibilityRole="tab"
                            accessibilityState={{ selected: aktiv }}
                            style={({ pressed }) => [
                              styles.settingsRailItem,
                              aktiv && styles.settingsRailActive,
                              pressed && { opacity: 0.8 },
                            ]}
                          >
                            <Ionicons
                              name={item.icon}
                              size={18}
                              color={aktiv ? colors.ink : colors.inkSoft}
                            />
                            <Text
                              style={[
                                styles.settingsRailText,
                                aktiv && { color: colors.ink, fontWeight: '700' },
                              ]}
                              numberOfLines={1}
                            >
                              {item.label}
                            </Text>
                          </Pressable>
                        </React.Fragment>
                      );
                    })}
                  </View>
                  <View style={styles.settingsInhalt}>
                    {/* Auf dem iPad steht der Name der Seite nicht in
                        der Kopfzeile - links ist er in der Spalte
                        hervorgehoben. Das Fragezeichen fehlte damit
                        aber genau dort, wo die grossen Seiten stehen;
                        darum hier derselbe Kopf ohne Zurück und ohne
                        Wechsler. */}
                    <EinstellungsKopf
                      titel={
                        sichtbarePunkte.find((item) => item.key === section)?.label ??
                        SECTION_LABEL[section]
                      }
                      onHilfe={
                        hilfeFuer(section) ? () => setSeitenhilfe(true) : undefined
                      }
                    />
                    {content()}
                  </View>
                </View>
              ) : (
                content()
              )}
            </Auffangnetz>

            {/* Das 3D-Haus im Rahmen (Punkt 782) steht nicht im Abschnitt
                oben, sondern hier: Der Abschnitt wechselt mit dem Reiter
                und hängt aus, was darin steht - der Rahmen aber soll
                stehen bleiben, damit die Oberfläche darin fertig speichert
                (`rahmenBleibt`, lib/haus3d.ts). Wann er steht und wann er
                verborgen liegt, entscheidet der Baustein selbst. */}
            <Haus3dBleibt
              imRahmen={hausRahmen}
              ort={hausPlatz}
              aktiv={section === 'haus3d'}
              settings={settings}
              verbindung={status}
              bekannt={eigenGeladen}
              onBeruehrt={beruehrt}
              onFehler={merkeAbsturz}
            />
          </ScrollView>
          </Auftritt>
        </View>

        {!hasRail ? (
          <Rail
            active={railAktiv}
            onSelect={waehleBereich}
            vertical={false}
            bottomInset={insets.bottom}
            capabilities={user?.capabilities ?? []}
            hidden={hiddenSections}
            ton={leistenTon}
            reihenfolge={eigenePrefs.reiterOrder}
          />
        ) : null}

        {faelligeErinnerungen.length > 0 ? (
          <ErinnerungOverlay
            erinnerungen={faelligeErinnerungen}
            onBestaetigen={bestaetigeErinnerung}
            onQuittieren={quittiereErinnerung}
            styles={styles}
          />
        ) : null}

        {/* Nur am Wandpanel (lib/klingel.ts: vollbildZeigen). Auf dem
            Telefon reisst dasselbe Vollbild einem die App unter der Hand
            weg - dort tut es die Nachricht. */}
        {klingelt &&
        (vollbildZeigen({
          panel: settings.panel,
          ringKey,
          weggewischt: dismissedRing,
        }) ||
          getippteKlingel !== undefined) ? (
          <DoorbellOverlay
            ausloeser={klingelt}
            camera={klingelKamera}
            aktionen={klingelWege}
            settings={settings}
            onCommand={(entityId, command) => guardedCommand(entityId, command)}
            doorConfirm={prefs.doorConfirm}
            onDismiss={() => {
              setDismissedRing(ringKey);
              setKlingelTap(null);
            }}
            colors={colors}
            styles={styles}
          />
        ) : null}

        {/* Das Blatt hinter dem Titel einer Einstellungsseite: alles
            untereinander, gruppiert, der offene mit Haken - statt einer
            Pillenzeile, in der zwölf von fünfzehn Punkten hinter dem
            rechten Rand lagen. */}
        {wechselOffen ? (
          <Wechselblatt
            punkte={sichtbarePunkte}
            aktiv={section}
            onWahl={(key) => {
              setWechselOffen(false);
              geheZuPunkt(key);
            }}
            onSchliessen={() => setWechselOffen(false)}
          />
        ) : null}

        {erinnernAn ? (
          <Erinnerungsblatt
            entity={erinnernAn}
            onWahl={(minuten) => {
              hub
                .post(
                  `/api/entities/${encodeURIComponent(erinnernAn.id)}/erinnern`,
                  { minutes: minuten },
                  { fallback: null }
                )
                .then(() => setNote(fristSatz(minuten)))
                .catch(() => {});
              setErinnernAn(null);
            }}
            onSchliessen={() => setErinnernAn(null)}
          />
        ) : null}

        {posteingangOffen ? (
          <Posteingang settings={settings} onSchliessen={() => setPosteingangOffen(false)} />
        ) : null}

        {pushBlatt ? (
          <PushBlatt
            titel={pushBlatt.titel}
            text={pushBlatt.text}
            knoepfe={pushBlatt.knoepfe}
            onDruck={(knopf) => {
              if (knopf.scene) activateScene(knopf.scene);
              else if (knopf.entity && knopf.command) {
                guardedCommand(knopf.entity, knopf.command);
              } else {
                // «Nicht ich → Gerät abmelden» (Punkt 626): die fremde
                // Anmeldung beenden - eigene über das Konto, die eines
                // Gasts über die Benutzerverwaltung (lib/pushziel.ts).
                const pfad = sitzungsPfad(knopf, user?.name);
                if (pfad) hub.del(pfad, { fallback: null }).catch(() => {});
              }
            }}
            onSchliessen={() => setPushBlatt(null)}
          />
        ) : null}

        {wandOffen ? (
          <Kamerawand
            kameras={rest}
            bildUrl={snapshotUrl}
            onOeffnen={(kamera) => {
              setWandOffen(false);
              setFullscreen(kamera.id);
            }}
            onClose={() => setWandOffen(false)}
          />
        ) : null}

        {fullscreenCamera ? (
          <CameraFullscreen
            camera={fullscreenCamera}
            uri={snapshotUrl(fullscreenCamera)}
            streamUri={streamUrl(fullscreenCamera)}
            settings={settings}
            onClose={() => setFullscreen(null)}
            colors={colors}
            styles={styles}
          />
        ) : null}

        {historyFor && entities.find((entity) => entity.id === historyFor) ? (
          <EntityHistory
            entity={entities.find((entity) => entity.id === historyFor)!}
            settings={settings}
            onClose={() => setHistoryFor(null)}
          />
        ) : null}

        {/* Das Foto eines Zimmers – hinter dem langen Druck auf die
            Raumkachel. Der Hub schickt den neuen Bildstand gleich mit
            zurück; ein zweiter Abruf wäre nur eine zweite Gelegenheit,
            veraltet zu sein. */}
        <Raumbild
          room={bildFuer}
          settings={settings}
          hatBild={!!bildFuer && !!raumbilder[bildFuer]}
          onClose={() => setBildFuer(null)}
          onChanged={setRaumbilder}
          // Nur anbieten, was der Raum hergibt: Ein Chip «Storen» in
          // einem Raum ohne Storen wäre ein Schalter ohne Draht.
          knoepfe={
            bildFuer
              ? raumaktionen(entities.filter((entity) => imRaum(entity, bildFuer))).map(
                  (aktion) => ({ art: aktion.art, label: aktion.label })
                )
              : []
          }
          // Und daneben jedes schaltbare Gerät des Raums einzeln - so
          // kommt auch ein Knopf auf die Kachel, den es als Sammelknopf
          // nicht gibt («Sternenhimmel» in Levins Zimmer).
          geraete={
            bildFuer
              ? waehlbareGeraete(
                  entities.filter((entity) => imRaum(entity, bildFuer))
                ).map((aktion) => ({ art: aktion.id ?? aktion.art, label: aktion.label }))
              : []
          }
          auswahl={bildFuer ? prefs.raumKnoepfe?.[bildFuer] : undefined}
          onAuswahl={(arts) => {
            if (bildFuer) setRaumKnoepfe(bildFuer, arts);
          }}
        />

        {confirm ? (
          <LockConfirm
            entity={confirm.entity}
            command={confirm.command}
            gesperrt={locked.includes(confirm.entity.id)}
            onCancel={() => setConfirm(null)}
            onConfirm={() => {
              sendCommand(confirm.entity.id, confirm.command, confirm.data);
              setConfirm(null);
            }}
            colors={colors}
            styles={styles}
          />
        ) : null}

        {pinAsk ? (
          <AlarmPinAsk
            entity={pinAsk.entity}
            onCancel={() => setPinAsk(null)}
            onConfirm={(pin) => {
              sendCommand(pinAsk.entity.id, pinAsk.command, { ...pinAsk.data, pin });
              setPinAsk(null);
            }}
            colors={colors}
            styles={styles}
          />
        ) : null}

        {/* Einmal nach jedem Update: was sich geändert hat. Hier oben und
          nicht in der Raumübersicht, damit es beim Öffnen der App kommt -
          egal, auf welcher Seite man zuletzt war. */}
        <WhatsNew
          settings={settings}
          seen={eigenePrefs.seenChanges}
          seenGeladen={eigenGeladen}
          onSeen={setSeenChanges}
        />

        {/* Die Einführung beim allerersten Öffnen - wie WhatsNew hier
          oben, damit sie unabhängig von der Seite kommt. Ob und in
          welcher Fassung, entscheidet lib/einfuehrung.ts. */}
        <Einfuehrung
          settings={settings}
          user={user}
          erzwungen={einfuehrungErzwungen}
          onErzwungenZu={() => setEinfuehrungErzwungen(false)}
          // Das Leisten-Schaubild ist antippbar: Die App wechselt hinter
          // dem Blatt live mit - ausprobieren statt merken. Ausgeblendete
          // Bereiche (Kindermodus, Gast) bleiben zu.
          onBereich={(key) => {
            const ziel = key as Section;
            if (!hiddenSections.includes(ziel)) setSection(ziel);
          }}
        />
        {/* Die Hilfe zur aktuellen Seite. Sie hängt am Fragezeichen der
            Kopfzeile und führt hin, statt Wege zu beschreiben. */}
        <Seitenhilfe
          section={section}
          offen={seitenhilfe}
          onZu={() => setSeitenhilfe(false)}
          onGehe={(ziel) => waehleBereich(ziel)}
        />

        <Hilfeblatt
          offen={hilfeOffen}
          onZu={() => setHilfeOffen(false)}
          onEinfuehrung={() => {
            setHilfeOffen(false);
            setEinfuehrungErzwungen(true);
          }}
        />

        <GlobalSearch
          visible={searchOpen}
          entities={entities}
          scenes={scenes}
          automations={automations}
          rooms={roomOrder}
          onClose={() => setSearchOpen(false)}
          // Schalten aus der Suche geht denselben Weg wie jeder
          // Tastendruck - durch die Sperre, mit Face ID und PIN, wo sie
          // verlangt sind.
          onCommand={darfSchalten ? guardedCommand : undefined}
          // Nur Seiten anbieten, die diese Person auch sehen darf: Ein
          // Treffer, den der Hub danach abweist, ist schlimmer als
          // keiner (lib/einstellungsmenue.ts kennt die Regel).
          darfSeite={(ziel) => !ADMIN_PUNKTE.includes(ziel) || istBesitzer}
          onPick={(hit) => {
            setSearchOpen(false);
            if (hit.kind === 'seite') {
              // Die Kennung *ist* der Bereich (lib/seitensuche.ts).
              setSection(hit.id as Section);
            } else if (hit.kind === 'room') {
              setSection('home');
              setRoom(hit.id);
            } else if (hit.kind === 'scene') {
              activateScene(hit.id);
            } else if (hit.kind === 'automation') {
              // Für alle anderen bleibt der Treffer folgenlos - die Abläufe
              // sind kein Bereich, den die Suche aufsperren soll.
              if (istBesitzer) setSection('automations');
            } else {
              // Gerät: in die Geräteliste und dort danach filtern – so sieht
              // man es samt Bedienelementen, statt nur den Raum zu wechseln.
              setSection('devices');
              setQuery(hit.label);
            }
          }}
        />

        {/* Fehler, Bestätigung und «Rückgängig» (Punkt 581): hier nur,
          solange kein Blatt darüber liegt - sonst zeichnet das oberste
          Blatt das Band, und im Web stünde es sonst zweimal, einmal
          durch den durchscheinenden Hintergrund hindurch. */}
        {oberstes(blattstapel.stapel) === null ? <Meldungsband /> : null}
        {/* Die Fernbedienung zum Knopf «Fernseher» auf einer Raumkachel.
            Dieselbe wie auf der Gerätekachel - eine zweite Fassung
            liefe früher oder später auseinander. */}
        {remoteTv ? (
          <TvRemote
            visible
            name={remoteTv.name}
            onClose={() => setRemoteFuer(null)}
            onCommand={(command, data) => guardedCommand(remoteTv.id, command, data)}
            apps={remoteTv.commands.includes('launch_app') ? appsOf(remoteTv) : []}
            szenen={fernbedienungsSzenen(remoteTv, scenes)}
            onSzene={activateScene}
            // Ohne das Gerät zeigt das Blatt das Fernseher-Muster - und
            // die PlayStation bekam vom Raumkopf und von der Sperrbild-
            // schirm-Karte aus Ton- und Abspieltasten, die der Hub mit
            // «unterstützt das Kommando nicht» beantwortete (Punkt 643).
            entity={remoteTv}
          />
        ) : null}
        {grillImBlatt ? (
          <Grillvollbild
            entity={grillImBlatt}
            ziele={zieleVon(grillziele, grillImBlatt.id)}
            onZiel={(nummer, wert) => {
              // Erst anzeigen, dann schicken - beim Grillen steht man
              // daneben und will sehen, dass der Griff ankam.
              setGrillziele((vorher) => [
                ...vorher.filter(
                  (zeile) =>
                    !(
                      zeile.entity_id === grillImBlatt.id &&
                      String(zeile.nummer) === nummer
                    )
                ),
                ...(wert === null
                  ? []
                  : [{ entity_id: grillImBlatt.id, nummer, ziel: wert }]),
              ]);
              hub.put(
                '/api/grillziele',
                { entity_id: grillImBlatt.id, nummer: Number(nummer), ziel: wert },
                { still: true }
              );
            }}
            onCommand={(command, data) => guardedCommand(grillImBlatt.id, command, data)}
            onSchliessen={() => setGrillBlattFuer(null)}
          />
        ) : null}
        {musikBlattRaum ? (
          <MusikBlatt
            raum={musikBlattRaum}
            entities={entities}
            onCommand={(entityId, command, data) =>
              guardedCommand(entityId, command, data)
            }
            onSchliessen={() => setMusikBlattRaum(null)}
          />
        ) : null}
        <SorgenBlatt
          settings={settings}
          entities={entities}
          offen={sorgenOffen}
          onClose={() => setSorgenOffen(false)}
        />

        {/* Nachtabsenkung fürs Wandpanel. Der Schleier lässt Berührungen
          durch: Ein Panel, bei dem der erste Tipp nur das Aufwecken ist,
          ärgert genau die Person, die schnell das Licht ausmachen wollte.
          Warum es dunkler und nicht dunkel wird, steht in
          lib/nachtabsenkung.ts. */}
        {nachtSchleier > 0 ? (
          <View
            pointerEvents="none"
            accessibilityElementsHidden
            importantForAccessibility="no-hide-descendants"
            style={[
              StyleSheet.absoluteFillObject,
              { backgroundColor: `rgba(0,0,0,${nachtSchleier.toFixed(2)})` },
            ]}
          />
        ) : null}
      </View>
    </MeldungsProvider>
    </HubProvider>
  );
}
