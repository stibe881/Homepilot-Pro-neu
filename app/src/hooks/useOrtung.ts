/**
 * Die App meldet selbst, wann jemand kommt (Punkt 194 der Werkbank).
 *
 * Bisher meldete nicht die App den Ortswechsel, sondern ein
 * iOS-Kurzbefehl, den jede Person einmal von Hand baut – und der still
 * stirbt, wenn jemand ein neues Telefon einrichtet. Die App wusste vom
 * Standort gar nichts.
 *
 * Ehrlich zu den Kosten, und darum genau so gebaut:
 *
 *  - **Region Monitoring ist das erste Netz.** Das Betriebssystem weckt
 *    die App beim Übertreten einer Grenze; dazwischen misst niemand.
 *    Daneben läuft eine laufende Aktualisierung auf Bewegung hin (für die
 *    Entfernung zuhause), die iOS im Stillstand anhalten darf und die man
 *    unter «Laufende Ortung» ganz abschalten kann (Punkt 801, `lib/ortungsplan.ts`).
 *    Alles andere hiesse: Akku am Nachmittag leer, Ortung abgeschaltet
 *    statt genutzt.
 *  - **Die Zonen kommen vom Hub** (/api/presence/zones). Damit ändert man
 *    eine Adresse einmal statt auf jedem Telefon.
 *  - **Nichts läuft ungefragt.** Ohne den Schalter in den Einstellungen
 *    wird keine Berechtigung verlangt, und Gäste werden nie geortet.
 *  - **Pausieren ist Pausieren.** Wer die Ortung aussetzt, meldet nichts –
 *    nicht: meldet und versteckt es.
 *
 * Auf Web und im Expo-Go-Client gibt es das nicht; dort bleibt alles beim
 * Kurzbefehl, und der Hook meldet «nicht verfügbar» statt zu scheitern.
 */

import AsyncStorage from '@react-native-async-storage/async-storage';
import { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Platform } from 'react-native';

import { HubSettings } from '../api/types';
import { pauseAbgleich } from '../lib/ortung';
import {
  Ort as Ortsangabe,
  meldungsText,
  ortsMeldungen,
  unsichereOrte,
} from '../lib/ortungsmeldung';
import { positionMelden } from '../lib/ortungspuffer';
import { SCHRITT_METER } from '../lib/ortungsschritt';
import { ortungsmodul } from '../lib/ortungsmodul';
import { STANDORT_ABLAUF, ortungsplan } from '../lib/ortungsplan';

/** Name der Hintergrund-Aufgabe. Muss über App-Starts hinweg gleich bleiben. */
export const ORTUNG_TASK = 'homepilot-geofence';
/**
 * Die laufende Standortaktualisierung. Zweite Aufgabe, eigener Name:
 * Sie darf sich getrennt starten und beenden lassen, und ein Name, der
 * einmal vergeben ist, muss über App-Starts hinweg gleich bleiben.
 */
export const STANDORT_TASK = 'homepilot-standort';
/** Nach wie vielen Metern Bewegung gemeldet wird – Begründung dort. */
export { SCHRITT_METER };
/** Wo Schalter, Pause und die Zugangsdaten für die Aufgabe liegen. */
export const ORTUNG_KEY = 'homepilot.ortung';

export interface OrtungStand {
  /** Vom Benutzer eingeschaltet. */
  aktiv: boolean;
  /** Pausiert bis zu diesem Zeitpunkt (ms), 0 = läuft. */
  pausiertBis: number;
  /**
   * Läuft neben der Zonenüberwachung auch die laufende Aktualisierung
   * (Punkt 801)? Ab Werk ja; wer den Akku schonen will, schaltet sie ab.
   */
  laufend: boolean;
  /** Wie viele Orte überwacht werden. */
  orte: number;
  /** Warum es gerade nicht läuft – für die Zeile im Profil. */
  hinweis: string;
  /** Was die letzte Standortmeldung ergeben hat («Gemeldet: Zuhause.»). */
  gemeldet: string;
}

export interface Ort {
  id: string;
  name: string;
  latitude: number;
  longitude: number;
  radius: number;
}

const AUS: OrtungStand = {
  aktiv: false,
  pausiertBis: 0,
  laufend: true,
  orte: 0,
  hinweis: '',
  gemeldet: '',
};

/** Gibt es die nativen Module? Im Browser und in Expo Go nicht. */
export function ortungMoeglich(): boolean {
  return Platform.OS === 'ios' || Platform.OS === 'android';
}

/**
 * Der gespeicherte Stand – auch für die Hintergrund-Aufgabe lesbar.
 *
 * Die Aufgabe läuft ohne React: Sie braucht Hub-Adresse, Token und die
 * eigene Zone aus dem Speicher, sonst wüsste sie beim Aufwachen nicht,
 * wohin sie melden soll.
 */
export async function ortungLesen(): Promise<{
  aktiv: boolean;
  pausiertBis: number;
  laufend: boolean;
  url: string;
  token: string;
  zone: string;
}> {
  try {
    const roh = await AsyncStorage.getItem(ORTUNG_KEY);
    const stand = roh ? JSON.parse(roh) : {};
    return {
      aktiv: !!stand.aktiv,
      pausiertBis: Number(stand.pausiertBis) || 0,
      // Fehlt der Schlüssel (ein Stand aus der Zeit vor Punkt 801), läuft
      // sie wie bisher: Wer nichts angefasst hat, soll nichts verlieren.
      laufend: stand.laufend !== false,
      url: String(stand.url ?? ''),
      token: String(stand.token ?? ''),
      zone: String(stand.zone ?? ''),
    };
  } catch {
    return { aktiv: false, pausiertBis: 0, laufend: true, url: '', token: '', zone: '' };
  }
}

/**
 * Steuert die Zonenüberwachung dieses Geräts.
 *
 * `zone` ist die Kennung der eigenen Person im Hub (geofence.<zone>);
 * ohne sie wüsste der Hub nicht, wer da kommt.
 */
export function useOrtung(settings: HubSettings, zone: string, erlaubt: boolean) {
  const [stand, setStand] = useState<OrtungStand>(AUS);

  const speichern = useCallback(
    async (aktiv: boolean, pausiertBis: number, laufend: boolean) => {
      await AsyncStorage.setItem(
        ORTUNG_KEY,
        JSON.stringify({
          aktiv,
          pausiertBis,
          laufend,
          url: settings.url,
          token: settings.token,
          zone,
        })
      ).catch(() => {});
    },
    [settings.url, settings.token, zone]
  );

  // Beim Start den gespeicherten Stand übernehmen.
  useEffect(() => {
    ortungLesen().then((gespeichert) =>
      setStand((vorher) => ({
        ...vorher,
        aktiv: gespeichert.aktiv,
        pausiertBis: gespeichert.pausiertBis,
        laufend: gespeichert.laufend,
      }))
    );
  }, []);

  /**
   * Die Pause dem Hub sagen (Punkt 627).
   *
   * Vorher lag sie nur im Speicher dieses Geräts: Der Wächter schickte
   * nach zwölf Stunden Stille «Meldet sich nicht mehr» an die ganze
   * Familie, die Familienseite zeigte «meldet sich nicht», und das
   * zweite eigene Gerät meldete weiter. Still bei Fehlern: Die Pause
   * gilt auf dem Gerät auch dann, wenn der Hub gerade nicht erreichbar
   * ist - und beim nächsten Öffnen holt der Abgleich unten sie nach.
   */
  const pauseMelden = useCallback(
    async (bisMs: number) => {
      if (!zone || !settings.url) return;
      try {
        await fetch(`${settings.url}/api/personen/${encodeURIComponent(zone)}/pause`, {
          method: 'POST',
          headers: {
            Authorization: `Bearer ${settings.token}`,
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({ until: bisMs > Date.now() ? bisMs / 1000 : null }),
        });
      } catch {
        // siehe oben
      }
    },
    [settings.url, settings.token, zone]
  );

  /** Die Orte vom Hub - eine Adresse ändert man einmal, nicht je Telefon. */
  const orteHolen = useCallback(async (): Promise<Ort[]> => {
    let antwort: Response;
    try {
      antwort = await fetch(`${settings.url}/api/presence/zones`, {
        headers: { Authorization: `Bearer ${settings.token}` },
      });
    } catch {
      throw new Error('Der Hub ist gerade nicht erreichbar.');
    }
    if (!antwort.ok) throw new Error('Der Hub kennt keine Orte (geofence einrichten).');
    const orte = ((await antwort.json()) as { places?: Ort[] }).places ?? [];
    if (orte.length === 0) throw new Error('Der Hub kennt keine Orte mit Koordinaten.');
    return orte;
  }, [settings.url, settings.token]);

  /**
   * Einmal sagen, wo das Telefon gerade ist.
   *
   * Die Zonenüberwachung meldet nur Übertritte. Wer die Ortung im
   * eigenen Wohnzimmer einschaltet, kreuzt keine Grenze - der Hub führte
   * ihn weiter als «unterwegs», bis er einmal weggeht und wiederkommt.
   * Darum beim Einschalten von selbst und daneben als Knopf.
   *
   * Gibt den Satz zurück, der danach in den Einstellungen steht.
   */
  const melden = useCallback(async (): Promise<string> => {
    if (!ortungMoeglich()) return 'Auf diesem Gerät nicht verfügbar.';
    if (!erlaubt) return 'Für Gäste ist die Ortung aus.';
    let Location: typeof import('expo-location');
    try {
      Location = await import('expo-location');
    } catch {
      return 'Die Ortung fehlt in diesem Build.';
    }
    const vorne = await Location.requestForegroundPermissionsAsync();
    if (!vorne.granted) return 'Ohne Standort-Erlaubnis geht es nicht.';
    let position;
    try {
      position = await Location.getCurrentPositionAsync({
        accuracy: Location.Accuracy.Balanced,
      });
    } catch {
      return 'Der Standort war gerade nicht zu bekommen.';
    }
    const { latitude, longitude, accuracy } = position.coords;
    // Hier stand eine Sperre: Ist die Messung ungenauer als der halbe
    // Radius des *engsten* Ortes, wurde gar nichts gemeldet. Sie war
    // richtig, solange die App enter/leave schickte – ein entschiedenes
    // «weg» aus einem groben Fix schaltet die Alarmanlage scharf.
    //
    // Seit die Position selbst hinausgeht, ist sie falsch, und zwar
    // genau dort, wo es weh tut: Drinnen liefert `Balanced` gern 60 bis
    // 100 Meter, und es genügt ein einziger in der App erfasster Laden
    // mit 50 Metern Radius, damit der engste Ort 25 Meter verlangt. Dann
    // meldete die App im eigenen Wohnzimmer nie etwas – und man stand
    // «unterwegs», während man danebensass.
    //
    // Die Streuung reist jetzt mit und wird beim Hub je Ort verrechnet
    // (`presence.orte_fuer_position`): Ein knappes «nicht drin» wird dort
    // zum Nichtwissen und lässt stehen, was der Hub schon wusste. Ein
    // «drin» dagegen gilt – es schaltet nichts scharf. Damit wird die
    // Entscheidung dort getroffen, wo alle Orte bekannt sind, statt hier
    // pauschal für den engsten.
    const angekommen = await positionMelden(
      { url: settings.url, token: settings.token, zone },
      {
        latitude,
        longitude,
        accuracy: Number(accuracy) || 0,
        at: Math.round((position.timestamp || Date.now()) / 1000),
      }
    );
    if (!angekommen) {
      return (
        'Der Hub war nicht erreichbar – die Meldung ist vorgemerkt und geht ' +
        'hinaus, sobald er wieder da ist.'
      );
    }
    // Die Orte holt die App erst jetzt, und nur für den Satz: Er sagt,
    // was der Hub gerade erfahren hat. Vorher standen sie ganz oben und
    // konnten das Melden verhindern – ein Hub, der die Ortsliste nicht
    // herausrückt, hätte damit die Ankunft mitgenommen. Die Meldung ist
    // die Aufgabe, der Satz ist die Höflichkeit.
    let orte: Ort[];
    try {
      orte = await orteHolen();
    } catch {
      return 'Gemeldet.';
    }
    // Die Sätze bleiben die alten: Sie beantworten «was hat der Hub jetzt
    // von mir erfahren», und daran ändert der neue Weg nichts.
    const meldungen = ortsMeldungen(orte as Ortsangabe[], latitude, longitude, accuracy);
    const unsicher = unsichereOrte(orte as Ortsangabe[], latitude, longitude, accuracy);
    return meldungsText(orte as Ortsangabe[], meldungen, latitude, longitude, unsicher);
  }, [settings.url, settings.token, zone, erlaubt, orteHolen]);

  /** Die Überwachung wirklich starten oder beenden. */
  const anwenden = useCallback(
    async (aktiv: boolean, pausiertBis: number, laufend: boolean): Promise<string> => {
      if (!ortungMoeglich()) return 'Auf diesem Gerät nicht verfügbar.';
      if (!erlaubt) return 'Für Gäste ist die Ortung aus.';
      const Location = await ortungsmodul();
      if (!Location) return 'Die Ortung fehlt in diesem Build.';
      const plan = ortungsplan(aktiv, pausiertBis, laufend, new Date());
      if (!plan.zonen) {
        await Location.stopGeofencingAsync(ORTUNG_TASK).catch(() => {});
        await Location.stopLocationUpdatesAsync(STANDORT_TASK).catch(() => {});
        return '';
      }
      const vorne = await Location.requestForegroundPermissionsAsync();
      if (!vorne.granted) return 'Ohne Standort-Erlaubnis geht es nicht.';
      const hinten = await Location.requestBackgroundPermissionsAsync();
      if (!hinten.granted) {
        return 'Dafür braucht es «Standort: immer» – sonst meldet das Telefon nur, während die App offen ist.';
      }
      let orte: Ort[] = [];
      try {
        orte = await orteHolen();
      } catch (err) {
        return String((err as Error).message);
      }
      await Location.startGeofencingAsync(
        ORTUNG_TASK,
        orte.map((ort) => ({
          identifier: ort.id,
          latitude: ort.latitude,
          longitude: ort.longitude,
          radius: ort.radius,
          notifyOnEnter: true,
          notifyOnExit: true,
        }))
      );
      // Und daneben die laufende Aktualisierung – das, was «live» heisst.
      //
      // Nur, wenn sie gewählt ist (Punkt 801): Sie ist der Posten, der die
      // Batterie kostet, und «Laufende Ortung: aus» lässt die Zonen
      // stehen, damit Ankunft und Weggehen weiter gemeldet werden. Aus
      // heisst hier wirklich beendet, nicht nur nicht neu gestartet - eine
      // Aufgabe, die noch von vorher läuft, würde sonst weitermessen.
      //
      // Auf Bewegung, nicht auf Uhr: `distanceInterval` weckt die Aufgabe,
      // sobald sich das Telefon um `SCHRITT_METER` bewegt hat. Wie dicht
      // das sein darf, steht in `lib/ortungsschritt.ts` - bei 50 m kostete
      // sie an Fahrtagen ein Drittel der Batterie (Punkt 794). Dass iOS sie
      // im Stillstand anhalten darf, steht samt Begründung in
      // `STANDORT_ABLAUF` (`lib/ortungsplan.ts`).
      //
      // `Balanced` misst über WLAN und Funkzellen statt über GPS. Das ist
      // der Unterschied zwischen einer Ortung, die man laufen lässt, und
      // einer, die man nach einer Woche abschaltet.
      //
      // `deferredUpdatesInterval` bittet iOS, mehrere Punkte zu bündeln.
      // Apple hat das mit iOS 13 abgekündigt; ob es noch wirkt, ist nicht
      // gemessen - verlassen darf man sich darauf nicht, darum sorgt der
      // grössere Schritt für die Ruhe und nicht das Bündeln.
      if (plan.laufend) {
        await Location.startLocationUpdatesAsync(STANDORT_TASK, {
          ...STANDORT_ABLAUF,
          accuracy: Location.Accuracy.Balanced,
          activityType: Location.ActivityType.Other,
          foregroundService: {
            notificationTitle: 'HomePilot',
            notificationBody: 'Meldet dem Hub zuhause, wenn du ankommst oder gehst.',
          },
        }).catch(() => {});
      } else {
        await Location.stopLocationUpdatesAsync(STANDORT_TASK).catch(() => {});
      }
      setStand((vorher) => ({ ...vorher, orte: orte.length }));
      // Und gleich sagen, wo wir jetzt sind: Sonst steht der Hub bis zum
      // nächsten Übertritt auf dem alten Stand - beim Einschalten im
      // eigenen Wohnzimmer also auf «unterwegs».
      melden().then(
        (satz) => setStand((vorher) => ({ ...vorher, gemeldet: satz })),
        () => {}
      );
      return '';
    },
    // settings kommt über orteHolen/melden herein - hier stünde es doppelt.
    [erlaubt, melden, orteHolen]
  );

  const schalten = useCallback(
    async (aktiv: boolean) => {
      const hinweis = await anwenden(aktiv, 0, stand.laufend);
      await speichern(aktiv && !hinweis, 0, stand.laufend);
      setStand((vorher) => ({
        ...vorher,
        aktiv: aktiv && !hinweis,
        pausiertBis: 0,
        hinweis,
      }));
      // Ein- oder Ausschalten hebt eine Pause auf - auch beim Hub.
      await pauseMelden(0);
    },
    [anwenden, speichern, pauseMelden, stand.laufend]
  );

  const pausieren = useCallback(
    async (bis: Date) => {
      const zeit = bis.getTime();
      await anwenden(stand.aktiv, zeit, stand.laufend);
      await speichern(stand.aktiv, zeit, stand.laufend);
      setStand((vorher) => ({ ...vorher, pausiertBis: zeit }));
      await pauseMelden(zeit);
    },
    [anwenden, speichern, stand.aktiv, stand.laufend, pauseMelden]
  );

  const weiter = useCallback(async () => {
    const hinweis = await anwenden(stand.aktiv, 0, stand.laufend);
    await speichern(stand.aktiv, 0, stand.laufend);
    setStand((vorher) => ({ ...vorher, pausiertBis: 0, hinweis }));
    await pauseMelden(0);
  }, [anwenden, speichern, stand.aktiv, stand.laufend, pauseMelden]);

  /**
   * «Laufende Ortung» ein- oder ausschalten (Punkt 801).
   *
   * Greift sofort und ändert nichts an Schalter und Pause: Aus lässt die
   * Zonenüberwachung stehen, an startet die laufende Aktualisierung
   * wieder - aber nur, wenn die Ortung gerade läuft (`ortungsplan`).
   */
  const laufendSchalten = useCallback(
    async (an: boolean) => {
      const hinweis = await anwenden(stand.aktiv, stand.pausiertBis, an);
      await speichern(stand.aktiv, stand.pausiertBis, an);
      setStand((vorher) => ({ ...vorher, laufend: an, hinweis }));
    },
    [anwenden, speichern, stand.aktiv, stand.pausiertBis]
  );

  // Beim Öffnen den Stand der Pause vom Hub holen (Punkt 627): Was das
  // andere eigene Gerät gesetzt oder beendet hat, gilt auch hier. Nur
  // solange die Ortung überhaupt läuft - ein ausgeschaltetes Gerät hat
  // nichts zu pausieren.
  useEffect(() => {
    if (!stand.aktiv || !zone || !settings.url || !ortungMoeglich()) return;
    let abgebrochen = false;
    fetch(`${settings.url}/api/personen`, {
      headers: { Authorization: `Bearer ${settings.token}` },
    })
      .then((antwort) => (antwort.ok ? antwort.json() : null))
      .then((daten: { people?: { zone?: string | null; paused_until?: number | null }[] } | null) => {
        if (abgebrochen || !daten) return;
        const eigene = (daten.people ?? []).find((p) => p.zone === zone);
        const hubBis = eigene?.paused_until ? Number(eigene.paused_until) * 1000 : null;
        const was = pauseAbgleich(stand.pausiertBis, hubBis, new Date());
        if (was === 'pausieren' && hubBis) void pausieren(new Date(hubBis));
        if (was === 'weiter') void weiter();
      })
      .catch(() => {});
    return () => {
      abgebrochen = true;
    };
    // Nur beim Einschalten und beim Wechsel des Hubs - nicht bei jedem
    // Tipp auf «Pause», sonst fragte jeder Tipp den Hub noch einmal.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stand.aktiv, zone, settings.url, settings.token]);

  // Beim Öffnen der App einmal sagen, wo wir sind.
  //
  // Die Zonenüberwachung meldet nur Übertritte, und wer zuhause sitzt,
  // kreuzt keine Grenze. Der Hub merkt sich den letzten Stand zwar über
  // seinen Neustart hinweg - aber nur einen halben Tag lang, denn eine
  // Woche alte Meldung wäre eine Behauptung. Danach führte er einen als
  // verschollen, bis man das nächste Mal weggeht und wiederkommt.
  //
  // Höchstens einmal je App-Start, und nie während einer Pause:
  // Pausieren ist Pausieren, auch beim Öffnen.
  const beimStartGemeldet = useRef(false);
  useEffect(() => {
    if (beimStartGemeldet.current) return;
    beimStartGemeldet.current = true;
    ortungLesen().then((gespeichert) => {
      if (!gespeichert.aktiv || gespeichert.pausiertBis > Date.now()) return;
      // Nicht bloss melden, sondern die Überwachung neu anmelden.
      //
      // `anwenden` lief bisher nur am Schalter. Solange es eine einzige
      // Aufgabe gab, ging das gerade noch – das Betriebssystem führt die
      // Zonen über App-Starts hinweg selbst weiter. Mit dem Update kam
      // eine zweite dazu, und die konnte niemand kennen: Wer den
      // Schalter seit der neuen Fassung nicht angefasst hat, lief
      // weiterhin nur auf Grenzübertritten. Genau das, was repariert
      // werden sollte.
      //
      // Anmelden ist gutmütig: Läuft die Aufgabe schon, ersetzt sie sich
      // selbst. Und nach einer Erlaubnis wird nicht neu gefragt, solange
      // sie erteilt ist – der Schalter stünde sonst nicht auf «an».
      anwenden(true, 0, gespeichert.laufend).then(
        (hinweis) => setStand((vorher) => ({ ...vorher, hinweis })),
        () => {}
      );
    });
  }, [anwenden]);

  /**
   * Dasselbe, wenn die App aus dem Hintergrund zurückkommt.
   *
   * Die Zeile darüber hiess «beim Öffnen der App», tat aber nur etwas
   * beim *Mounten*. Wer die App aus dem App-Switcher holt, mountet nichts
   * – und genau dann schaut man hin, weil oben «unterwegs» steht, obwohl
   * man in der Küche ist. Das war der letzte Weg, auf dem sich ein
   * verlorener Übertritt noch von selbst hätte richten können, und er
   * war zu.
   *
   * Höchstens alle zwei Minuten: Ein Blick auf die App ist kein Anlass
   * für eine neue GPS-Messung, wenn eben erst eine gemeldet wurde.
   */
  const zuletztGemeldet = useRef(0);
  useEffect(() => {
    const sub = AppState.addEventListener('change', (naechster) => {
      if (naechster !== 'active') return;
      if (Date.now() - zuletztGemeldet.current < 120000) return;
      zuletztGemeldet.current = Date.now();
      ortungLesen().then((gespeichert) => {
        if (!gespeichert.aktiv || gespeichert.pausiertBis > Date.now()) return;
        melden().then(
          (satz) => setStand((vorher) => ({ ...vorher, gemeldet: satz })),
          () => {}
        );
      });
    });
    return () => sub.remove();
  }, [melden]);

  /** Für den Knopf «Jetzt melden» in den Einstellungen. */
  const jetztMelden = useCallback(async () => {
    setStand((vorher) => ({ ...vorher, gemeldet: 'Einen Moment …' }));
    const satz = await melden();
    setStand((vorher) => ({ ...vorher, gemeldet: satz }));
  }, [melden]);

  /**
   * Den Hausstandort von hier übernehmen.
   *
   * Der stille Einrichtungsfehler, den man sonst nie findet: Steht der
   * Hauskreis auf einer Vorgabe aus dem Quelltext oder auf einem
   * vertippten Wert, ist man dauerhaft «unterwegs», während man in der
   * Stube sitzt - und nichts sieht kaputt aus. Wer zuhause steht,
   * drückt hier einen Knopf; vertippen ist ausgeschlossen.
   */
  const hierIstZuhause = useCallback(async (): Promise<string> => {
    if (!ortungMoeglich()) return 'Auf diesem Gerät nicht verfügbar.';
    let Location: typeof import('expo-location');
    try {
      Location = await import('expo-location');
    } catch {
      return 'Die Ortung fehlt in diesem Build.';
    }
    const vorne = await Location.requestForegroundPermissionsAsync();
    if (!vorne.granted) return 'Ohne Standort-Erlaubnis geht es nicht.';
    let position;
    try {
      position = await Location.getCurrentPositionAsync({
        accuracy: Location.Accuracy.High,
      });
    } catch {
      return 'Der Standort war gerade nicht zu bekommen.';
    }
    const { latitude, longitude, accuracy } = position.coords;
    // Hier zählt Genauigkeit doppelt: Ein Hausstandort, der um 200 m
    // danebenliegt, ist derselbe Fehler in Grün.
    if (typeof accuracy === 'number' && accuracy > 100) {
      return `Der Standort ist auf ${Math.round(accuracy)} m genau – das ist für ein Zuhause zu grob. Draussen oder am Fenster nochmal.`;
    }
    const antwort = await fetch(`${settings.url}/api/presence/home`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${settings.token}`,
      },
      body: JSON.stringify({ latitude, longitude }),
    }).catch(() => null);
    if (!antwort || !antwort.ok) {
      return antwort?.status === 403
        ? 'Dafür fehlt die Berechtigung – das darf nur, wer die Konfiguration ändern darf.'
        : 'Der Hub hat den Standort nicht angenommen.';
    }
    // Gleich melden: Sonst steht «unterwegs» weiter da, obwohl der
    // Kreis jetzt stimmt.
    return await melden();
  }, [melden, settings.url, settings.token]);

  const zuhauseSetzen = useCallback(async () => {
    setStand((vorher) => ({ ...vorher, gemeldet: 'Einen Moment …' }));
    const satz = await hierIstZuhause();
    setStand((vorher) => ({ ...vorher, gemeldet: satz }));
  }, [hierIstZuhause]);

  return {
    stand,
    schalten,
    laufendSchalten,
    pausieren,
    weiter,
    jetztMelden,
    zuhauseSetzen,
    moeglich: ortungMoeglich(),
  };
}
