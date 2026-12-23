import React from 'react';

import { HubSettings, User } from '../../api/types';
import { Abschnitt } from '../../components/Abschnitt';
import { BioLock } from '../../components/BioLock';
import { Hintergrundwahl } from '../../components/Hintergrundwahl';
import { KontoBlatt } from '../../components/KontoBlatt';
import { LiveTuerSchalter } from '../../components/LiveTuerSchalter';
import { PushPrefs } from '../../components/PushPrefs';
import { SECTION_LABEL, Section, sichtbareBereiche } from '../../components/Rail';
import { TuerRueckfrage } from '../../components/TuerRueckfrage';
import { HousePrefs, UserPrefs } from '../../hooks/usePrefs';
import { hausGibtEs, hausStartAngebot } from '../../lib/haus3d';
import { Ziel, zielAus } from '../../lib/pushziel';
import { reiterOrdnungMerken } from '../../lib/reiterordnung';
import { SettingsScreen } from '../SettingsScreen';

/**
 * Der Bereich «Konto»: die Kontoseite der Einstellungen samt den Karten,
 * die anderswo wohnen und dort in ihren Block gereicht werden.
 *
 * Aus dem Bildschirm herausgelöst mit Punkt 268 der Werkbank. Die Werte
 * (persönliche Ablage, 3D-Haus, Reiter) bleiben im Bildschirm, weil auch
 * die Leiste und die Startseite sie lesen.
 */
export interface KontobereichProps {
  benutzerNeuLaden: () => Promise<void>;
  /** Wer hier wohnt, darf das Hintergrundbild der Startseite wählen (Punkt 800). */
  darfAnpassen: boolean;
  eigenePrefs: UserPrefs;
  /** Von wann das Hintergrundbild ist - `null`, wenn es keines gibt. */
  hintergrundStand: number | null;
  hausAusgeblendet: boolean;
  hausLage: { gast: boolean; kindPanel: boolean };
  hausRahmen: boolean;
  hiddenSections: Section[];
  istBesitzer: boolean;
  onSaveSettings: (settings: HubSettings) => void;
  prefs: HousePrefs;
  setBioLock: (on: boolean) => void;
  setDoorConfirm: (on: boolean) => void;
  setHaus3dAus: (aus: boolean) => void;
  setHintergrundStand: (stand: number | null) => void;
  setLiveAus: (keys: string[]) => void;
  setLiveTuer: (on: boolean) => void;
  setRaumNutzung: (on: boolean) => void;
  setReiterOrder: (keys: string[]) => void;
  setTageszeit: (on: boolean) => void;
  settings: HubSettings;
  setTuerKnopf: (on: boolean) => void;
  user: User | null;
  zumZiel: React.RefObject<(ziel: Ziel) => void>;
}

export function Kontobereich({
  benutzerNeuLaden,
  darfAnpassen,
  eigenePrefs,
  hintergrundStand,
  hausAusgeblendet,
  hausLage,
  hausRahmen,
  hiddenSections,
  istBesitzer,
  onSaveSettings,
  prefs,
  setBioLock,
  setDoorConfirm,
  setHaus3dAus,
  setHintergrundStand,
  setLiveAus,
  setLiveTuer,
  setRaumNutzung,
  setReiterOrder,
  setTageszeit,
  settings,
  setTuerKnopf,
  user,
  zumZiel,
}: KontobereichProps) {
  return (
    <>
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
    </>
  );
}
