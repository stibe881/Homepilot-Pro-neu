import { Ionicons } from '@expo/vector-icons';
import React, { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';

import { HubSettings } from '../api/types';
import { Card } from '../components/Card';
import type { ConnectionStatus } from '../hooks/useHub';
import {
  HausVorbereitung,
  RAHMEN_MINDESTENS,
  drossel,
  hausAdresse,
  hausCodeErneuernNach,
  hausCodeHolen,
  hausCodeTaugt,
  hausImRahmen,
  hausRahmenAdresse,
  hausVorbereiten,
  innersterFokus,
  rahmenFrei,
  rahmenHoehe,
  rahmenWarteSatz,
} from '../lib/haus3d';
import { hilfeFuer } from '../lib/seitenhilfe';
import { Colors, Typmass, icon, radius, treffer, useColors, useTyp } from '../theme';

/**
 * Das 3D-Haus im Browser (Punkt 782 der Werkbank).
 *
 * Zwei Lagen, und welche gilt, entscheidet die Herkunft:
 *
 * - **Die Web-Fassung kommt vom Hub selbst** - der Normalfall im Haus und
 *   am Wandpanel. Dann steht das Haus als Rahmen im Reiter. Übergeben
 *   wird nichts: Die Seite im Rahmen liest die Anmeldung der App aus
 *   demselben Speicher (`homepilot.settings`).
 * - **Die Web-Fassung liegt woanders** (Entwicklungsserver, Probe, eine
 *   zweite Adresse für denselben Hub). Einrahmen darf sie die Seite dann
 *   nicht - der Hub erlaubt es nur der eigenen Herkunft -, und die Seite
 *   fände die Anmeldung auch nicht. Dort steht eine Karte mit einem Knopf,
 *   der sie in einem neuen Fenster öffnet, den Zugang im Fragment.
 *
 * Auf iPhone und iPad gibt es keinen Rahmen: Haus3dScreen.tsx.
 */
export function Haus3dScreen({
  settings,
  onBeruehrt,
  verbindung,
  bekannt = true,
  aktiv = true,
}: {
  settings: HubSettings;
  /** Dem Wandpanel sagen, dass jemand da ist - siehe `Rahmen`. */
  onBeruehrt?: () => void;
  /** Wie die Leitung der App zum Hub steht - davon hängt ab, ob der
   *  Rahmen schon stehen darf (siehe `Eingerahmt`). */
  verbindung: ConnectionStatus;
  /** Sind die persönlichen Einstellungen schon vom Hub da? Erst dann
   *  weiss die App, ob die Person das Haus ausgeblendet hat - und so
   *  lange wartet der Rahmen (siehe `Eingerahmt`). Ohne Angabe ja. */
  bekannt?: boolean;
  /** Ist der Reiter offen? Der Rahmen bleibt auch stehen, wenn man ihn
   *  verlässt (lib/haus3d.ts, `rahmenBleibt`) - dann liegt er verborgen
   *  da, und diese Angabe sagt es ihm (siehe `Rahmen`). Ohne Angabe ja. */
  aktiv?: boolean;
}) {
  const herkunft = typeof window === 'undefined' ? null : window.location.origin;
  // Diese Datei gibt es nur im Browser - die Plattform steht damit fest.
  // Dieselbe Regel entscheidet, ob «Mit dem 3D-Haus öffnen» angeboten
  // wird (lib/haus3d.ts): Sie soll nicht an zwei Stellen stehen.
  if (hausImRahmen('web', settings.url, herkunft)) {
    return (
      <Eingerahmt
        // Je Anmeldung von vorn: Wer sich neu anmeldet, wartet wieder
        // auf die Antwort des Hubs, bevor der Rahmen steht - das «stand
        // schon» der vorigen Person gilt für ihn nicht.
        key={settings.token}
        token={settings.token}
        // Unter dem Pfad der Hub-Adresse, nicht fest an der Wurzel: Steht
        // der Hub unter einem Unterpfad derselben Herkunft, liegt das Haus
        // auch dort (lib/haus3d.ts, `hausRahmenAdresse`).
        adresse={hausRahmenAdresse(settings.url)}
        aktiv={aktiv}
        verbindung={verbindung}
        bekannt={bekannt}
        onBeruehrt={onBeruehrt}
      />
    );
  }
  return <Karte settings={settings} />;
}

/**
 * Der Rahmen - aber erst, wenn der Hub gesagt hat, wer da ist.
 *
 * Die App zeigt beim Start die Person von vorhin aus dem
 * Zwischenspeicher, und sie öffnet dort, wo man zuletzt war. Beides
 * zusammen stellte den Rahmen für einen Augenblick auch dem hin, der das
 * Haus gar nicht hat: Nach dem Besitzer meldet sich ein Gast an, oder ein
 * Kind mit eigener Ansicht - an der Probe im Browser kam beim Hub jedes
 * Mal eine Anfrage an `/haus3d/` an, bevor die App wusste, wer da ist.
 * Ebenso stand er unter dem Balken «Dieses Gerät wurde abgemeldet» und
 * holte sich mit dem abgewiesenen Token die Absage der Seite.
 *
 * Die Regel steht in lib/haus3d.ts (`rahmenFrei`): erst mit stehender
 * Leitung und wenn die persönlichen Einstellungen da sind (wer das Haus
 * ausgeblendet hat, soll es nicht erst laden und dann verlieren), dann
 * bleibend (ein Wackler im WLAN lädt nicht neu, was jemand gerade
 * zeichnet), abgemeldet weg.
 */
function Eingerahmt({
  token,
  adresse,
  aktiv,
  verbindung,
  bekannt,
  onBeruehrt,
}: {
  token: string;
  adresse: string;
  aktiv: boolean;
  verbindung: ConnectionStatus;
  bekannt: boolean;
  onBeruehrt?: () => void;
}) {
  // Gemerkt wird nur, was eben galt. Entschieden wird beim Zeichnen:
  // So steht der Rahmen im selben Bild, in dem die Leitung steht, und
  // ist im selben Bild weg, in dem das Gerät abgemeldet wird - nicht
  // erst eine Wirkung später.
  const [bisher, setBisher] = useState(false);
  const frei = rahmenFrei(bisher, verbindung, bekannt);
  useEffect(() => {
    setBisher(frei);
  }, [frei]);
  if (!frei) return <Warten verbindung={verbindung} />;
  return <Rahmen token={token} adresse={adresse} aktiv={aktiv} onBeruehrt={onBeruehrt} />;
}

/** Der Platz des Rahmens, solange er nicht stehen darf: ein Satz, worauf
 *  gewartet wird. Ein leerer Abschnitt sähe nach einem Fehler aus. */
function Warten({ verbindung }: { verbindung: ConnectionStatus }) {
  const colors = useColors();
  const typ = useTyp();
  const styles = useMemo(() => makeStyles(colors, typ), [colors, typ]);
  return (
    <View style={styles.warten} accessibilityLiveRegion="polite">
      {verbindung === 'connecting' ? (
        <ActivityIndicator size="small" color={colors.inkSoft} />
      ) : (
        <Ionicons name="cube-outline" size={icon.mittel} color={colors.inkSoft} />
      )}
      <Text style={[styles.leise, styles.wartenText]}>{rahmenWarteSatz(verbindung)}</Text>
    </View>
  );
}

/** Was im Fenster des Rahmens als «jemand ist da» zählt: Tipp und Klick,
 *  Tastatur, Mausrad. Bewegung allein nicht - eine Maus, die auf dem
 *  Tisch liegt und zittert, hielte das Panel die ganze Nacht wach. */
const BERUEHRUNGEN = ['pointerdown', 'keydown', 'wheel'] as const;

/** Mithören, ohne mitzureden: in der Einfangphase, damit die Oberfläche
 *  das Ereignis nicht vorher anhält, und passiv, damit ihr Rollen und
 *  Zoomen nicht auf uns warten muss. */
const MITHOEREN = { capture: true, passive: true } as const;

/** Die Rollfläche, in der ein Element steht - oder `null`, wenn keine
 *  seiner Hüllen rollt. */
function rollflaeche(element: HTMLElement): HTMLElement | null {
  for (let huelle = element.parentElement; huelle; huelle = huelle.parentElement) {
    const rollt = window.getComputedStyle(huelle).overflowY;
    if (rollt === 'auto' || rollt === 'scroll') return huelle;
  }
  return null;
}

/**
 * Im Rahmen das Feld verlassen, in dem noch der Cursor steht.
 *
 * Ein Textfeld meldet seinen Inhalt erst beim Verlassen («change»), und
 * erst dann stellt die Oberfläche das Speichern in Auftrag. Wer den Reiter
 * mit einem Klick auf die Leiste wechselt, hat das Feld damit schon
 * verlassen - wer aber ohne Klick weggeführt wird (die Rückkehr des
 * Wandpanels, eine Wischgeste), lässt den Fokus im Rahmen liegen, und der
 * Inhalt bliebe ungemeldet. Chrome nimmt ihn beim Verbergen von selbst weg
 * (gemessen); in anderen Browsern ist das nicht gesichert, und die App
 * verlässt sich darauf nicht.
 *
 * Die Oberfläche besteht aus Webkomponenten; den Fokus hält ein Feld
 * mehrere Schattenbäume tief (lib/haus3d.ts, `innersterFokus`). Gleiche
 * Herkunft, also erlaubt - steht doch eine fremde im Rahmen, wirft schon
 * das Lesen des Dokuments, und dann gibt es nichts abzugeben.
 */
function feldAbgeben(rahmen: HTMLIFrameElement | null) {
  try {
    const dokument = rahmen?.contentDocument;
    if (!dokument) return;
    const feld = innersterFokus(dokument as unknown as Parameters<typeof innersterFokus>[0]);
    // Der Rumpf hält den Fokus, wenn sonst keiner ihn hat - dort ist nichts
    // zu verlassen.
    if (!feld || feld === (dokument.body as unknown) || feld === (dokument.documentElement as unknown)) {
      return;
    }
    feld.blur?.();
  } catch {
    // Fremde Herkunft oder ein Dokument, das es nicht mehr gibt.
  }
}

/**
 * Der Rahmen um die Seite des Hubs.
 *
 * **Höhe.** Der Abschnitt liegt in der Rollfläche der Startseite, und die
 * hat keine eigene Höhe: Mit `height: 100%` fiele der Rahmen auf die 150
 * Pixel zurück, die ein Rahmen von sich aus hat, und die Oberfläche darin
 * nimmt als Höhe genau die ihres Dokuments. Also gerechnet - was von der
 * Rollfläche sichtbar ist, minus die eigene Oberkante darin
 * (lib/haus3d.ts, `rahmenHoehe`). Gemessen wird an der Rollfläche und
 * nicht am Fenster: Auf einem schmalen Bildschirm liegt darunter noch die
 * Leiste, und während des Auftritts (components/Auftritt.tsx) ist die
 * ganze Seite um zehn Punkte verschoben - beides fiele sonst in die
 * Rechnung.
 *
 * **Wandpanel.** Als Berührung gilt in der App nur, was an ihrer Wurzel
 * ankommt (`beruehrt` in DashboardScreen.tsx). Ein Tipp im Rahmen kommt
 * dort nie an - es ist ein anderes Dokument. Ohne Gegenmassnahme wirft
 * das Wandtablet nach drei Minuten mitten im Zeichnen auf die Startseite
 * zurück, und der Nachtschleier bleibt über dem Haus liegen, so oft man
 * auch tippt. Der Rahmen hängt deshalb Fänger ins Fenster der Seite
 * (dieselbe Herkunft, also erlaubt) und meldet weiter, höchstens einmal
 * je Sekunde.
 *
 * **Verlassen.** Der Rahmen bleibt stehen, wenn man den Reiter verlässt
 * (lib/haus3d.ts, `rahmenBleibt`): Die Oberfläche darin speichert eine
 * Änderung erst 700 ms später und einen Namen erst, wenn man das Feld
 * verlässt - und beim Aushängen speichert sie nichts. Das Dokument ist
 * dann einfach weg, mit allem, was noch nicht gesendet war. So liegt er
 * verborgen unter dem Reiter (`aktiv` ist `false`), und beim Verlassen
 * gibt die App das Feld frei, in dem noch der Cursor steht (`feldAbgeben`),
 * damit die Oberfläche es von sich aus abschliesst und speichert.
 * Mitgenommen ist, dass das Haus beim Zurückkommen steht, wie man es
 * verlassen hat. Nicht gedeckt bleibt, wer das Fenster schliesst oder die
 * Seite neu lädt: Das Dokument verschwindet dort, ohne dass die App davon
 * erfährt - das kann nur die Seite selbst auffangen (Brücke des Hubs).
 */
function Rahmen({
  token,
  adresse,
  aktiv,
  onBeruehrt,
}: {
  token: string;
  adresse: string;
  aktiv: boolean;
  onBeruehrt?: () => void;
}) {
  const huelle = useRef<HTMLDivElement | null>(null);
  const seite = useRef<HTMLIFrameElement | null>(null);
  const [hoehe, setHoehe] = useState(RAHMEN_MINDESTENS);
  // Die Messung, von aussen anzustossen: Wer aus dem Verborgenen zurück
  // ist, hat noch die Höhe von damals (siehe unten).
  const nachmessen = useRef<(() => void) | null>(null);

  useLayoutEffect(() => {
    const element = huelle.current;
    if (!element) return undefined;
    const flaeche = rollflaeche(element);
    const messen = () => {
      // Verborgen hat der Rahmen kein Mass: Alles liest sich als null, und
      // die Rechnung ergäbe eine Höhe, die nirgends passt.
      if (element.getClientRects().length === 0) return;
      const oben = element.getBoundingClientRect().top;
      if (flaeche) {
        // Die Oberkante im Inhalt der Rollfläche, nicht auf dem
        // Bildschirm: Wer gerollt hat, bekäme sonst einen höheren Rahmen,
        // der die Seite länger macht, auf der er weiterrollt.
        const versatz = oben - flaeche.getBoundingClientRect().top + flaeche.scrollTop;
        setHoehe(rahmenHoehe(flaeche.clientHeight, versatz));
      } else {
        setHoehe(rahmenHoehe(window.innerHeight, oben));
      }
    };
    nachmessen.current = messen;
    messen();
    window.addEventListener('resize', messen);
    // Was über dem Rahmen steht, ändert seine Höhe ohne Zutun des
    // Fensters: Der Balken «Keine Verbindung» kommt und geht, die
    // Kopfzeile bricht um. Das verschiebt den Rahmen, ohne dass er selbst
    // seine Grösse änderte - sichtbar wird es am Inhalt der Rollfläche,
    // der dabei wächst oder schrumpft.
    //
    // Erst im nächsten Bild nachmessen: Der Rahmen ist selbst Teil dieses
    // Inhalts. Änderte er seine Höhe noch im Rückruf des Beobachters,
    // meldete der Browser eine Schleife («ResizeObserver loop …»).
    let geplant: number | null = null;
    const spaeter = () => {
      if (geplant !== null) return;
      geplant = window.requestAnimationFrame(() => {
        geplant = null;
        messen();
      });
    };
    const beobachter = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(spaeter);
    if (beobachter && flaeche) {
      beobachter.observe(flaeche);
      if (flaeche.firstElementChild) beobachter.observe(flaeche.firstElementChild);
    }
    return () => {
      nachmessen.current = null;
      window.removeEventListener('resize', messen);
      beobachter?.disconnect();
      if (geplant !== null) window.cancelAnimationFrame(geplant);
    };
  }, []);

  // Beim Verlassen das Feld freigeben, beim Zurückkommen neu messen. Nur
  // bei einem Wechsel: Beim ersten Zeichnen hat `messen` schon gemessen.
  const warAktiv = useRef(aktiv);
  useLayoutEffect(() => {
    if (warAktiv.current === aktiv) return;
    warAktiv.current = aktiv;
    if (aktiv) nachmessen.current?.();
    else feldAbgeben(seite.current);
  }, [aktiv]);

  // Die Meldung über eine Ref: `onBeruehrt` darf sich ändern, ohne dass
  // die Fänger neu gehängt werden müssen.
  const melden = useRef(onBeruehrt);
  melden.current = onBeruehrt;
  const loesen = useRef<(() => void) | null>(null);

  const anhaengen = useCallback((ereignis: React.SyntheticEvent<HTMLIFrameElement>) => {
    // Nach jedem Laden neu: Lädt die Seite im Rahmen neu (Anmeldung
    // abgelaufen, Hub neu gestartet), ist ihr Fenster ein frisches, und
    // die alten Fänger hängen an nichts mehr.
    loesen.current?.();
    loesen.current = null;
    let fenster: Window | null = null;
    try {
      fenster = ereignis.currentTarget.contentWindow;
      // Der Zugriff selbst ist die Probe: Steht im Rahmen doch einmal
      // eine fremde Herkunft, wirft schon das Lesen des Dokuments.
      void fenster?.document;
    } catch {
      fenster = null;
    }
    if (!fenster) return;
    const ziel = fenster;
    const gemeldet = drossel(() => melden.current?.());
    for (const art of BERUEHRUNGEN) ziel.addEventListener(art, gemeldet, MITHOEREN);
    loesen.current = () => {
      for (const art of BERUEHRUNGEN) {
        try {
          ziel.removeEventListener(art, gemeldet, MITHOEREN);
        } catch {
          // Das Fenster gibt es nicht mehr - dann hängt dort auch nichts.
        }
      }
    };
  }, []);

  useEffect(
    () => () => {
      loesen.current?.();
      loesen.current = null;
    },
    []
  );

  return (
    <div ref={huelle} style={{ width: '100%', height: hoehe }}>
      <iframe
        ref={seite}
        // Ein Benutzerwechsel lädt den Rahmen neu: Die Seite liest die
        // Anmeldung nur beim Start, und ohne das liefe das Haus als die
        // vorige Person weiter.
        key={token}
        // Ohne Fragment - bei gleicher Herkunft braucht die Seite keine
        // Übergabe, und ein Token gehört in keine Adresse, wenn es auch
        // ohne geht.
        src={adresse}
        title="3D-Haus"
        onLoad={anhaengen}
        style={{
          display: 'block',
          width: '100%',
          height: '100%',
          border: 0,
          // Beim Zeichnen gelesen, nicht auf Modulebene: Die Rundung
          // gehört zum gewählten Erscheinungsbild (theme.tsx).
          borderRadius: radius.card,
        }}
      />
    </div>
  );
}

/**
 * Die Karte für die fremde Herkunft: sagt, was das 3D-Haus ist, und öffnet
 * es in einem neuen Fenster.
 *
 * Gefragt wird vorher, wie auf dem Telefon: Ein neues Fenster mit «Not
 * Found» oder der Absage des Hubs ist kein Weg, den man jemandem anbietet.
 */
function Karte({ settings }: { settings: HubSettings }) {
  const colors = useColors();
  const typ = useTyp();
  const styles = useMemo(() => makeStyles(colors, typ), [colors, typ]);
  // `null` heisst: Die Frage an den Hub läuft noch.
  const [stand, setStand] = useState<HausVorbereitung | null>(null);
  const [versuch, setVersuch] = useState(0);
  const hilfe = hilfeFuer('haus3d');

  // Mit der Frage zusammen holt die Karte den Einmal-Code für die Übergabe
  // (lib/haus3d.ts, `hausCodeHolen`) - **vor** dem Tipp: `window.open`
  // muss im Tipp selbst und ohne `await` davor laufen, sonst sperrt der
  // Browser das neue Fenster als Werbung.
  useEffect(() => {
    let gilt = true;
    setStand(null);
    void hausVorbereiten({ url: settings.url, token: settings.token }).then((antwort) => {
      if (gilt) setStand(antwort);
    });
    return () => {
      gilt = false;
    };
  }, [settings.url, settings.token, versuch]);

  // Ein Code gilt zwei Minuten und nur einmal: Die Karte ersetzt ihn von
  // sich aus, lange bevor er verfällt, damit beim Tipp ein frischer
  // bereitliegt. Gelingt das nicht, fragt sie von vorn und sagt, woran es
  // liegt - statt einen toten Code zu verschenken.
  const code = stand?.code ?? null;
  useEffect(() => {
    if (!code) return undefined;
    let gilt = true;
    const wartezeit = hausCodeErneuernNach(code, Date.now());
    const uhr = setTimeout(() => {
      void hausCodeHolen({ url: settings.url, token: settings.token }).then((antwort) => {
        if (!gilt) return;
        if (antwort.bereit && antwort.code) setStand(antwort);
        else setVersuch((n) => n + 1);
      });
    }, wartezeit);
    return () => {
      gilt = false;
      clearTimeout(uhr);
    };
  }, [code, settings.url, settings.token]);

  const bereit = stand?.bereit === true;

  const oeffnen = () => {
    if (!bereit) return;
    // Zu alt geworden (der Reiter lag im Hintergrund, dort laufen Timer
    // gedrosselt): nicht öffnen, sondern neu holen. Der nächste Tipp
    // öffnet mit einem Code, der noch gilt.
    if (!hausCodeTaugt(code, Date.now())) {
      setVersuch((n) => n + 1);
      return;
    }
    // `noopener`: Das neue Fenster trägt den Code im Fragment und soll
    // das hier nicht steuern können - und umgekehrt.
    window.open(hausAdresse(settings, code?.code ?? null), '_blank', 'noopener');
    // Der Code ist ab hier gebraucht (er gilt nur einmal): einen neuen
    // holen. Das Rad dazwischen verhindert auch den zweiten Tipp mit dem
    // alten.
    if (code) setVersuch((n) => n + 1);
  };

  return (
    <View style={styles.seite}>
      <Card style={styles.karte}>
        <View style={styles.kopf}>
          <View style={styles.zeichen}>
            <Ionicons name="cube-outline" size={icon.gross} color={colors.accent} />
          </View>
          <View style={styles.kopfText}>
            <Text style={styles.titel}>3D-Haus</Text>
            {hilfe ? <Text style={styles.leise}>{hilfe.wofuer}</Text> : null}
          </View>
        </View>

        {(hilfe?.punkte ?? []).map((punkt) => (
          <Text key={punkt.text} style={styles.text}>
            {punkt.text}
          </Text>
        ))}

        <View style={styles.hinweis}>
          <Ionicons name="open-outline" size={icon.klein} color={colors.inkSoft} />
          <Text style={[styles.leise, styles.hinweisText]}>
            Diese Seite kommt nicht vom Hub selbst. Deshalb öffnet das 3D-Haus in einem neuen
            Fenster statt hier.
          </Text>
        </View>

        <Pressable
          onPress={oeffnen}
          disabled={!bereit}
          accessibilityRole="link"
          accessibilityLabel="3D-Haus in einem neuen Fenster öffnen"
          accessibilityState={{ disabled: !bereit, busy: stand === null }}
          style={({ pressed }) => [
            styles.knopf,
            !bereit && styles.knopfAus,
            pressed && { opacity: 0.7 },
          ]}
        >
          {stand === null ? (
            <ActivityIndicator size="small" color={colors.onAccent} />
          ) : (
            <Ionicons name="open-outline" size={icon.mittel} color={colors.onAccent} />
          )}
          <Text style={styles.knopfText}>3D-Haus öffnen</Text>
        </Pressable>

        {stand && !stand.bereit ? (
          <View style={styles.absage} accessibilityLiveRegion="polite">
            <Text style={styles.warnung}>{stand.satz}</Text>
            <Pressable
              onPress={() => setVersuch((n) => n + 1)}
              accessibilityRole="button"
              style={({ pressed }) => [styles.nochmal, pressed && { opacity: 0.7 }]}
            >
              <Text style={styles.nochmalText}>Erneut prüfen</Text>
            </Pressable>
          </View>
        ) : null}
      </Card>
    </View>
  );
}

// Dieselben Masse wie die Karte auf dem Telefon (Haus3dScreen.tsx) - die
// beiden Dateien können einander nicht einbinden, der Bündler nimmt je
// Plattform nur eine.
const makeStyles = (colors: Colors, typ: Typmass) =>
  StyleSheet.create({
    seite: { gap: 16 },
    karte: { minHeight: 0, gap: 12, maxWidth: 560, width: '100%' },
    kopf: { flexDirection: 'row', alignItems: 'center', gap: 12 },
    zeichen: {
      width: treffer.mindest,
      height: treffer.mindest,
      borderRadius: radius.control,
      alignItems: 'center',
      justifyContent: 'center',
      backgroundColor: colors.surfaceSoft,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
    },
    kopfText: { flex: 1, gap: 2 },
    titel: { color: colors.ink, fontSize: typ.cardTitle, fontWeight: '700' },
    text: { color: colors.ink, fontSize: typ.label, lineHeight: 20 },
    leise: { color: colors.inkSoft, fontSize: typ.cardSub, lineHeight: 18 },
    hinweis: {
      flexDirection: 'row',
      alignItems: 'flex-start',
      gap: 8,
      padding: 12,
      borderRadius: radius.control,
      borderWidth: 1,
      borderColor: colors.surfaceBorder,
      backgroundColor: colors.surfaceSoft,
    },
    hinweisText: { flex: 1 },
    knopf: {
      minHeight: treffer.mindest,
      flexDirection: 'row',
      alignItems: 'center',
      justifyContent: 'center',
      gap: 8,
      paddingVertical: 12,
      paddingHorizontal: 16,
      borderRadius: radius.control,
      backgroundColor: colors.accent,
    },
    knopfAus: { opacity: 0.45 },
    knopfText: { color: colors.onAccent, fontSize: typ.label, fontWeight: '700' },
    absage: { gap: 4 },
    warten: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 10,
      minHeight: treffer.mindest,
      paddingVertical: 12,
    },
    wartenText: { flex: 1 },
    warnung: { color: colors.warn, fontSize: typ.cardSub, fontWeight: '600', lineHeight: 18 },
    nochmal: { minHeight: treffer.mindest, justifyContent: 'center', alignSelf: 'flex-start' },
    nochmalText: { color: colors.accent, fontSize: typ.label, fontWeight: '700' },
  });
