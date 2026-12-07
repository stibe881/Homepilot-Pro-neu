/**
 * Welche Geräte in eine Szene dürfen – und was sich mit ihnen anstellen
 * lässt (rein, testbar).
 *
 * Herausgelöst aus dem Szenen-Editor, weil genau hier ein Fehler wohnte,
 * den man nur mit einem bestimmten Gerät sieht: Kameras standen nicht in
 * der Auswahl. In den Abläufen standen sie – deren Geräteliste filtert
 * gar nicht –, in den Szenen nicht, denn hier prüfte eine von Hand
 * gepflegte Liste von Gerätearten. Wer eine vergisst, dessen Gerät
 * verschwindet lautlos.
 *
 * In der Bildschirm-Datei liess sich das nicht prüfen: Sie zieht die
 * Symbolschriften von Expo mit, und Jest lädt sie deshalb nicht.
 */

import { Entity } from '../../api/types';
import { isTelevision } from '../../lib/geraeteart';
import { istSyncBox } from '../../lib/syncbox';
import {
  PRIVATSPHAERE_AUS,
  PRIVATSPHAERE_EIN,
  STUMM_AUS,
  STUMM_EIN,
} from '../../lib/szenen';
import { vacuumRooms } from './entwurf';

/** Ein Gerät, das in eine Szene gehört (rein, testbar).
 *
 * Die Frage ist nicht «welche Geräteart ist das», sondern «lässt sich
 * damit überhaupt etwas anstellen». Beides fiel früher auseinander: Hier
 * stand eine von Hand gepflegte Liste von Arten, und wer eine vergass,
 * dessen Gerät verschwand aus dem Szenen-Editor – während es in den
 * Abläufen selbstverständlich dastand, denn deren Auswahl filtert gar
 * nicht. Die Alarmanlage fiel schon einmal so durchs Sieb; danach eine
 * Art mehr einzutragen behebt den Fall, nicht die Ursache.
 *
 * Deshalb entscheidet jetzt dasselbe, was auch die Chips füllt: Gibt es
 * mindestens einen Zielzustand anzubieten, gehört das Gerät in die
 * Liste. Gibt es keinen, wäre die Zeile eine Attrappe.
 */
export function isSceneDevice(entity: Entity): boolean {
  return baseCommandOptions(entity).length > 0;
}

export function commandOptions(
  entity: Entity,
  allowToggle = false
): { key: string; label: string }[] {
  const options = baseCommandOptions(entity);
  // Nur anbieten, wo das Gerät es wirklich kann – Storen etwa können es nicht.
  if (allowToggle && entity.commands.includes('toggle')) {
    options.push({ key: 'toggle', label: 'umschalten' });
  }
  return options;
}

export function baseCommandOptions(entity: Entity): { key: string; label: string }[] {
  // Nur anbieten, was das Gerät wirklich kann: Der Hub weist jeden Befehl
  // ab, der nicht in `commands` steht (UnsupportedCommandError). Ein Chip
  // dafür wäre ein Knopf, der nichts tut.
  const kann = (command: string) => entity.commands.includes(command);
  const nimm = (paare: [string, string][]) =>
    paare.filter(([key]) => kann(key)).map(([key, label]) => ({ key, label }));

  if (entity.kind === 'cover') {
    return nimm([
      ['open', 'hoch'],
      ['close', 'runter'],
      // Halb runter für den Hitzeschutz – ganz zu wäre dunkel, ganz auf heiss.
      ['set_position', 'auf Position'],
    ]);
  }
  if (entity.kind === 'lock') {
    // Nicht jedes «Schloss» hat einen Riegel. Die Gegensprechanlage
    // unten kann nur eines: die Türe aufgehen lassen (`open_door`) - und
    // weil sie weder abschliessen noch aufschliessen kann, fiel sie aus
    // dieser Liste ganz heraus. Damit stand die Haustüre in keinem
    // Ablauf und in keiner Szene zur Wahl: «Taste drücken, Haustüre
    // öffnen» liess sich gar nicht bauen.
    //
    // Dasselbe galt für die Falle des Nuki (`unlatch`): aufschliessen
    // ist das eine, die Türe wirklich aufziehen das andere.
    return nimm([
      ['lock', 'abschliessen'],
      ['unlock', 'aufschliessen'],
      ['unlatch', 'aufziehen'],
      ['open_door', 'Türe öffnen'],
    ]);
  }
  if (entity.kind === 'vacuum') {
    const options = nimm([
      ['start', 'saugen'],
      ['dock', 'zur Station'],
    ]);
    if (kann('clean_rooms') && vacuumRooms(entity).length > 0) {
      options.push({ key: 'clean_rooms', label: 'Räume saugen' });
    }
    return options;
  }
  if (entity.kind === 'camera') {
    // Kameras bleiben sonst lesend; der Privatsphäre-Modus ist die eine
    // Ausnahme (schwarze Zone, Mikrofon stumm, Aufnahme aus). Genau
    // dafür baut man eine Szene «wir sind da».
    if (!kann('set_privacy')) return [];
    return [
      { key: PRIVATSPHAERE_EIN, label: 'Privatsphäre ein' },
      { key: PRIVATSPHAERE_AUS, label: 'Privatsphäre aus' },
    ];
  }
  if (entity.kind === 'media_player') {
    // «An» und «aus» nur, wo es sie gibt: Ein Fernseher lässt sich
    // schalten, eine Cast-Box hat keinen Netzschalter.
    // Auf einem Fernseher heisst pause «Pause», nicht «Musik aus»: Wer
    // den Film anhalten will, sucht keinen Musik-Chip - und fand darum
    // keinen. Auf einer Box bleibt es bei Musik an/aus.
    const tv = isTelevision(entity);
    const options = nimm([
      ['turn_on', 'ein'],
      ['turn_off', 'aus'],
      ['play', tv ? 'Weiter' : 'Musik an'],
      ['pause', tv ? 'Pause' : 'Musik aus'],
      ['set_volume', 'Lautstärke'],
    ]);
    if (kann('mute')) {
      options.push({ key: STUMM_EIN, label: 'stumm' }, { key: STUMM_AUS, label: 'Ton an' });
    }
    // «Playlist» war einmal ein eigener Chip neben «Musik an». Wer eine
    // Box in eine Szene nahm und «Musik an» wählte – was man dafür eben
    // wählt –, bekam darunter nichts zu sehen und suchte die Playlist
    // dort, wo sie nicht war. Sie hängt jetzt an «Musik an», siehe
    // `playlistWahl`; ein zweiter Chip daneben wäre eine zweite Antwort
    // auf dieselbe Frage.
    if (kann('launch_app') && appsVon(entity).length > 0) {
      options.push({ key: 'launch_app', label: 'App' });
    }
    // Radio steht als eigener Chip da und nicht als Beilage zu «Musik
    // an»: Ein Sender ist keine Playlist, die weiterläuft – er wird
    // eingeschaltet, und «weiterspielen» gibt es bei ihm nicht.
    if (radioWahl(entity)) {
      options.push({ key: 'play_radio', label: 'Sender' });
    }
    // Nur, wo überhaupt eine Tonadresse ankommt (google_cast.py,
    // core/say.py) - dieselbe Bedingung, nach der auch eine Durchsage
    // aus der App oder einem Ablauf ihre Boxen sucht. Gewünscht im Haus:
    // «Bei den Szenen soll man eine Durchsage machen können, wenn man
    // einen Speaker auswählt.» (Punkt 657 der Werkbank)
    if (kann('play_url')) {
      options.push({ key: 'announce', label: 'Durchsage' });
    }
    // Die PlayStation startet keine App auf Zuruf - es gibt dafür keinen
    // Befehl. Was bleibt, ist der Weg der Hand: eine Folge von Tasten,
    // die der Hub nach dem Aufwachen drückt (Punkt 776, «Kino Büro soll
    // Plex öffnen»).
    if (kann('key_sequence')) {
      options.push({ key: 'key_sequence', label: 'Tastenfolge' });
    }
    return options;
  }
  if (entity.kind === 'scene') {
    // Eine Lichtszene der Bridge kennt genau eine Handlung. «ein» und
    // «aus» gibt es dort nicht: Die Bridge kann eine Szene setzen, aber
    // nicht zurücknehmen – Farben und Helligkeiten liegen bei ihr, nicht
    // hier. Ein Chip «aus» würde die Lampen löschen und hiesse damit
    // etwas anderes, als draufsteht.
    return nimm([['activate', 'aufrufen']]);
  }
  if (entity.kind === 'alarm') {
    // Dieselben Namen wie auf dem Alarm-Bildschirm – «scharf (Nacht)»
    // statt arm_night, damit niemand raten muss, was ein Modus tut.
    return nimm([
      ['arm_night', 'scharf (Nacht)'],
      ['arm_away', 'scharf (Ausser Haus)'],
      ['arm_vacation', 'scharf (Urlaub)'],
      ['disarm', 'unscharf'],
    ]);
  }

  if (istSyncBox(entity)) {
    // Die Hue Sync Box (Punkt 751). «ein» nimmt Eingang und Modus als
    // Beilage mit - wie «Musik an» die Playlist; die zwei Chips daneben
    // sind für den Fall, dass nur umgesteckt werden soll, ohne dass das
    // Lichtspiel anläuft: Die Box ist auch ein HDMI-Umschalter.
    return nimm([
      ['turn_on', 'ein'],
      ['turn_off', 'aus'],
      ['select_input', 'nur Eingang'],
      ['set_mode', 'nur Modus'],
    ]);
  }

  // Alles Übrige nach seinen Befehlen. So kommt auch ein Gerät mit, dessen
  // Art hier nie jemand eingetragen hat – und ein Fühler ohne Befehle
  // bleibt draussen, statt ein wirkungsloses «ein/aus» zu bekommen.
  return nimm([
    // Melder mit eingebauter Sirene (Punkt 544). Gemeldet im Haus: «Ich
    // kann in den Abläufen nicht machen, dass wenn etwas passiert, der
    // Rauchwarnmelder ein Signal gibt.» Er stand dort nicht zur Wahl,
    // weil ein Melder für den Hub nur meldete und keine Befehle hatte.
    //
    // Dass die Chips gerade hier unten stehen, ist kein Zufall: Diese
    // Liste fragt das Gerät und nicht eine Tabelle von Gerätearten.
    // Kann ein Melder keinen Lärm machen - und die meisten können es
    // nicht -, bleibt er weiterhin draussen, statt einen Knopf zu
    // bekommen, der nichts tut.
    ['sound_alarm', 'Signal geben'],
    ['silence_alarm', 'Signal aus'],
    // Dasselbe in der Sprache der Aqara-Melder (Punkt 543). Zwei
    // Vokabeln, ein Sinn - welche gilt, sagt das Gerät, und keines
    // kennt beide (integrations/zigbee2mqtt.py, art_und_befehle).
    // «stumm» heisst hier nicht «Ton leiser» wie bei einer Box: Es ist
    // der Knopf, der den heulenden Melder beruhigt.
    ['buzzer_alarm', 'Signal geben'],
    ['mute', 'Signal aus'],
    // Der Selbsttest gehört dazu, weil er der Grund ist, aus dem man
    // einen Melder überhaupt je anfasst - einmal im Jahr.
    ['self_test', 'Selbsttest'],
    ['turn_on', 'ein'],
    // «ein mit Helligkeit» nur, wo das Gerät wirklich dimmen kann – ein
    // Schalter mit Helligkeitsregler wäre ein Knopf, der nichts tut.
    ['set_brightness', 'ein, gedimmt'],
    // Die Zieltemperatur liess sich bisher nur auf der Kachel stellen.
    // «Abends um 18:00 auf 110 °C vorheizen» war damit ein Ablauf, den
    // man nur von Hand in die config.yaml schreiben konnte.
    ['set_temperature', 'auf Temperatur'],
    ['turn_off', 'aus'],
  ]);
}

/** Die vorgeschlagenen Zieltemperaturen eines Geräts (rein, testbar).
 *
 *  Feste Stufen statt eines Zahlenfelds: Der Grill nimmt ohnehin nur
 *  bestimmte Sollwerte an und rundet selbst auf den nächsten – grobe
 *  Schritte genügen also, und ein Chip ist schneller getroffen als ein
 *  Tastenfeld.
 *
 *  Die Stufen sind die, nach denen beim Grillen gefragt wird: Räuchern,
 *  Niedertemperatur, Braten, Pizza. In °F, wo das Gerät in °F meldet –
 *  110 °C auf einem Fahrenheit-Grill wäre kalt. */
export function zieltemperaturen(entity: Entity): { key: string; label: string }[] {
  const fahrenheit = String(entity.state.unit ?? '°C').includes('F');
  const werte = fahrenheit ? [180, 225, 250, 300, 350, 400] : [80, 110, 120, 150, 180, 200];
  const einheit = fahrenheit ? '°F' : '°C';
  return werte.map((wert) => ({ key: String(wert), label: `${wert} ${einheit}` }));
}

/** Der Wert, der ohne eigene Wahl gilt (rein, testbar).
 *
 *  Die mittlere Stufe und nicht die erste: 80 °C wäre stilles Räuchern,
 *  und wer den Chip antippt, ohne weiterzuwählen, will meist grillen. */
export function zieltemperaturStandard(entity: Entity): number {
  const stufen = zieltemperaturen(entity);
  return Number(stufen[Math.floor(stufen.length / 2)].key);
}



/** Lässt sich zu «Musik an» eine Playlist wählen? (rein, testbar)
 *
 * Nur wo das Gerät sie starten kann *und* welche meldet: Eine leere
 * Auswahl anzubieten ist schlimmer als keine. Google-Home-Boxen können
 * es selbst nicht – sie stehen dafür bei Spotify als Ziel-Box. */
export function playlistWahl(entity: Entity): boolean {
  return entity.commands.includes('play_playlist') && playlistsVon(entity).length > 0;
}

/** Kann dieses Gerät die Reihenfolge mischen? (rein, testbar)
 *
 * «Party» soll nicht jeden Abend mit demselben Titel anfangen. Ohne den
 * Befehl gibt es die Frage nicht – ein Chip dafür wäre eine Attrappe. */
export function mischenMoeglich(entity: Entity): boolean {
  return entity.commands.includes('shuffle');
}

/** Die Playlists, die dieses Gerät meldet (rein, testbar).
 *
 * Spotify schickt sie als Namen mit; ein Gerät ohne Playlists bekommt
 * keinen Chip dafür. */
export function playlistsVon(entity: Entity): string[] {
  const roh = entity.state?.playlists;
  return Array.isArray(roh) ? roh.map((name) => String(name)).filter(Boolean) : [];
}

/** Die Apps, die dieses Gerät anbietet (rein, testbar).
 *
 * Der Fernseher meldet sie als {name, app} – der Name steht auf dem
 * Knopf, die Paket-ID geht an den Hub. */
export function appsVon(entity: Entity): { name: string; app: string }[] {
  const roh = entity.state?.apps;
  if (!Array.isArray(roh)) return [];
  return roh
    .map((eintrag) => ({
      name: String((eintrag as { name?: unknown })?.name ?? ''),
      app: String((eintrag as { app?: unknown })?.app ?? ''),
    }))
    .filter((eintrag) => eintrag.app);
}


/** Die Boxen, auf denen dieses Gerät spielen kann (rein, testbar).
 *
 * Spotify meldet seine Connect-Geräte samt schlafender Cast-Boxen. Ohne
 * Ziel spielt eine Playlist dort, wo zuletzt Musik lief – in einer Szene
 * «Kino» ist das eine Wette. Google-Home-Boxen tauchen genau hier auf:
 * Sie können selbst keine Playlist starten, wohl aber eine empfangen.
 */
export function boxenVon(entity: Entity): string[] {
  const roh = entity.state?.devices;
  return Array.isArray(roh) ? roh.map((name) => String(name)).filter(Boolean) : [];
}


/** Was ein Schnappschuss von sich aus einsammeln darf (rein, testbar).
 *
 * «Aktuellen Zustand übernehmen» meint den Zustand – nicht die Handlung.
 * Drei Arten fallen deshalb heraus, jede aus demselben Grund: Was sie
 * ungefragt in die Szene einbrächten, hat niemand gewollt.
 *
 * - **Alarmanlage** – eine Szene «Kino», die heimlich «unscharf»
 *   eingesammelt hat, entschärft abends die Anlage.
 * - **Kamera** – «Privatsphäre aus» schaltet sie wieder scharf.
 * - **Lichtszene** – sie hat keinen Zustand, nur einen Knopf. Nähme der
 *   Schnappschuss sie mit, riefe jede so gebaute Szene die Hue-Szene
 *   gleich mit auf, auch wenn die gerade gar nicht gilt.
 *
 * Von Hand anwählen lassen sich alle drei weiterhin.
 */
export function imSchnappschuss(entity: Entity): boolean {
  return entity.kind !== 'alarm' && entity.kind !== 'camera' && entity.kind !== 'scene';
}


/** Lässt sich an diesem Gerät ein Sender wählen? (rein, testbar)
 *
 * Nur wo es Radio kann *und* Sender meldet. Eine leere Auswahl
 * anzubieten ist schlimmer als keine: Der Chip liesse sich antippen und
 * darunter stünde nichts. */
export function radioWahl(entity: Entity): boolean {
  return entity.commands.includes('play_radio') && sendersVon(entity).length > 0;
}

/** Die Sender, die dieses Gerät meldet (rein, testbar).
 *
 * Der Hub schickt sie als Namen mit – dieselben, die auch in der
 * Musikkarte stehen. Der Name geht später als `station` an `play_radio`;
 * eine Kennung wäre in einer gespeicherten Szene das falsche: Sie sagt
 * niemandem, welcher Sender gemeint ist. */
export function sendersVon(entity: Entity): string[] {
  const roh = entity.state?.stations;
  return Array.isArray(roh) ? roh.map((name) => String(name)).filter(Boolean) : [];
}
