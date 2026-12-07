import { Ionicons } from '@expo/vector-icons';
import React, { useState } from 'react';
import { Pressable, Switch, Text, TextInput, View } from 'react-native';

import { HubClient } from '../../api/client';
import { Card } from '../../components/Card';
import {
  BILDPROFILE,
  BeamerSicht,
  Bildprofil,
  CecKabel,
  CecStand,
  cecKabelSatz,
  cecZeilen,
  weckQuellenSatz,
} from '../../lib/beamer';
import { Colors } from '../../theme';
import { Stile } from './stil';

/**
 * Den Beamer einrichten (Punkt 749): Adresse, Browser, Bildwerte.
 *
 * Drei Dinge braucht der Hub, um den XGIMI zu führen:
 *
 * 1. **Die Adresse** - ADB über WLAN, Port 5555. Am Beamer muss dafür
 *    das Debugging eingeschaltet sein, und beim ersten Mal fragt er nach.
 * 2. **Den Browser** - welche App die Anzeige zeigt. Ohne ihn weiss der
 *    Wachhund nicht, wann jemand die Anzeige verlassen hat.
 * 3. **Die Bildwerte** - als ADB-Befehle. «Film» ist der Normalzustand,
 *    auf den der Beamer immer zurückkehrt; die Profile sind, was eine
 *    Szene stattdessen will. Wie ein XGIMI seine Bildeinstellungen über
 *    ADB annimmt, steht nirgends geschrieben - darum hilft unten «Schlüssel
 *    finden»: merken, am Beamer umstellen, vergleichen.
 */
interface Fund {
  bereich: string;
  schluessel: string;
  alt: string;
  neu: string;
  befehl_alt: string;
  befehl_neu: string;
}

export function BeamerEinstellungen({
  sicht,
  client,
  hubAdresse,
  quellen,
  onGeaendert,
  onFertig,
  styles,
  colors,
}: {
  sicht: BeamerSicht;
  client: HubClient;
  hubAdresse: string;
  /** Die Geräte, die den Beamer mit einschalten können (`weckQuellen`). */
  quellen: { id: string; name: string; room?: string | null }[];
  onGeaendert: () => void;
  onFertig: () => void;
  styles: Stile;
  colors: Colors;
}) {
  const e = sicht.einstellungen;
  const [host, setHost] = useState(e.host);
  const [offen, setOffen] = useState({
    verbindung: true,
    anzeige: false,
    playstation: false,
    bildwerte: false,
    schluessel: false,
  });
  const [port, setPort] = useState(String(e.port));
  const [mac, setMac] = useState(e.mac);
  const [weckAdresse, setWeckAdresse] = useState(e.weck_adresse ?? '');
  const [browser, setBrowser] = useState(e.browser);
  const [aktivitaet, setAktivitaet] = useState(e.aktivitaet);
  const [adresse, setAdresse] = useState(e.adresse);
  const [wachhund, setWachhund] = useState(e.wachhund);
  const [standby, setStandby] = useState(e.schlaf_standby);
  const [film, setFilm] = useState((e.film ?? []).join('\n'));
  const [nachWecken, setNachWecken] = useState((e.nach_wecken ?? []).join('\n'));
  const [profile, setProfile] = useState<Record<Bildprofil, string>>({
    nacht: (e.profile?.nacht ?? []).join('\n'),
    warm: (e.profile?.warm ?? []).join('\n'),
    kuehl: (e.profile?.kuehl ?? []).join('\n'),
    party: (e.profile?.party ?? []).join('\n'),
  });
  const [ziel, setZiel] = useState<Bildprofil>('nacht');
  const [fehler, setFehler] = useState<string | null>(null);
  const [hinweis, setHinweis] = useState<string | null>(null);
  const [laeuft, setLaeuft] = useState(false);
  const [vorn, setVorn] = useState<string | null>(null);
  const [funde, setFunde] = useState<Fund[] | null>(null);
  const [cec, setCec] = useState<{ stand: CecStand; satz: string; kabel?: CecKabel } | null>(null);
  const meldung = (err: unknown) => (err instanceof Error ? err.message : 'Das hat nicht geklappt.');

  const koerper = () => ({
    host: host.trim(),
    port: Number(port) || 5555,
    mac: mac.trim(),
    weck_adresse: weckAdresse.trim(),
    browser: browser.trim(),
    aktivitaet: aktivitaet.trim(),
    adresse: adresse.trim(),
    wachhund,
    schlaf_standby: standby,
    film: film.split('\n'),
    nach_wecken: nachWecken.split('\n'),
    profile: Object.fromEntries(Object.entries(profile).map(([name, text]) => [name, text.split('\n')])),
  });

  const aufruf = async (tun: () => Promise<void>) => {
    setLaeuft(true);
    setFehler(null);
    setHinweis(null);
    try {
      await tun();
    } catch (err) {
      setFehler(meldung(err));
    } finally {
      setLaeuft(false);
    }
  };

  const speichern = (danach?: () => void) =>
    aufruf(async () => {
      await client.put('/api/beamer/einstellungen', koerper(), { still: true });
      onGeaendert();
      setHinweis('Gespeichert.');
      danach?.();
    });

  const pruefen = () =>
    aufruf(async () => {
      // Erst speichern: Geprüft wird die Adresse, die im Feld steht.
      await client.put('/api/beamer/einstellungen', koerper(), { still: true });
      const stand = await client.post<{ modell: string; vordergrund: string | null }>(
        '/api/beamer/pruefen',
        {},
        { still: true, timeout: 45_000 }
      );
      onGeaendert();
      setVorn(stand.vordergrund);
      setHinweis(
        `Verbunden: ${stand.modell || 'Beamer'}. Vorn ist ${stand.vordergrund ?? 'nichts Erkennbares (Standby?)'}.`
      );
    });

  // Den Wecker einmal drücken. Erst speichern: Gedrückt wird die Adresse,
  // die im Feld steht - beim Einrichten ist das die eben eingetippte.
  const weckerTesten = () =>
    aufruf(async () => {
      await client.put('/api/beamer/einstellungen', koerper(), { still: true });
      const antwort = await client.post<{ text: string }>('/api/beamer/wecker', {}, { still: true, timeout: 15_000 });
      onGeaendert();
      setHinweis(antwort.text);
    });

  // Sofort speichern, wie die Lampenwahl: Ein Haken, der erst nach
  // «Speichern» ganz unten gilt, gilt in der Praxis nie.
  const gewaehlt = e.weck_geraete ?? [];
  const quelleUmschalten = (id: string) =>
    aufruf(async () => {
      await client.put(
        '/api/beamer/einstellungen',
        { weck_geraete: gewaehlt.includes(id) ? gewaehlt.filter((g) => g !== id) : [...gewaehlt, id] },
        { still: true }
      );
      onGeaendert();
    });

  // HDMI-CEC lesen oder einschalten. Beides braucht den laufenden Beamer:
  // Die Schalter liegen in seinen Android-Einstellungen.
  const cecHolen = (einschalten: boolean) =>
    aufruf(async () => {
      const antwort = einschalten
        ? await client.post<{ stand: CecStand; satz: string; kabel?: CecKabel }>('/api/beamer/cec', {}, { still: true, timeout: 45_000 })
        : await client.get<{ stand: CecStand; satz: string; kabel?: CecKabel }>('/api/beamer/cec', { still: true, timeout: 45_000 });
      setCec(antwort);
    });

  const merken = () =>
    aufruf(async () => {
      const stand = await client.post<{ zeilen: number }>('/api/beamer/diagnose/merken', {}, { still: true, timeout: 45_000 });
      setFunde(null);
      setHinweis(`${stand.zeilen} Einstellungen gemerkt. Jetzt am Beamer EINE Sache ändern, dann «Vergleichen».`);
    });

  const vergleichen = () =>
    aufruf(async () => {
      const stand = await client.post<{ geaendert: Fund[] }>('/api/beamer/diagnose/vergleich', {}, { still: true, timeout: 45_000 });
      setFunde(stand.geaendert);
      if (stand.geaendert.length === 0) {
        setHinweis('Nichts hat sich geändert - diese Einstellung liegt nicht in den Android-Einstellungen und lässt sich über ADB so nicht setzen.');
      }
    });

  const anhaengen = (text: string, zeile: string) =>
    text.split('\n').includes(zeile) ? text : (text.trim() ? `${text.trim()}\n` : '') + zeile;

  const feld = (
    label: string,
    wert: string,
    setzen: (wert: string) => void,
    platzhalter: string,
    hilfe?: string,
    zahlen = false
  ) => (
    <View style={{ gap: 4 }}>
      <Text style={styles.text}>{label}</Text>
      <TextInput
        value={wert}
        onChangeText={setzen}
        placeholder={platzhalter}
        placeholderTextColor={colors.inkFaint}
        autoCapitalize="none"
        autoCorrect={false}
        keyboardType={zahlen ? 'number-pad' : 'default'}
        accessibilityLabel={label}
        style={styles.feld}
      />
      {hilfe ? <Text style={styles.klein}>{hilfe}</Text> : null}
    </View>
  );
  const befehle = (label: string, wert: string, setzen: (wert: string) => void, hilfe: string) => (
    <View style={{ gap: 4 }}>
      <Text style={styles.text}>{label}</Text>
      <TextInput
        value={wert}
        onChangeText={setzen}
        multiline
        placeholder="settings put system …"
        placeholderTextColor={colors.inkFaint}
        autoCapitalize="none"
        autoCorrect={false}
        accessibilityLabel={`ADB-Befehle für ${label}`}
        style={[styles.feld, styles.feldHoch]}
      />
      <Text style={styles.klein}>{hilfe}</Text>
    </View>
  );
  const knopf = (text: string, icon: keyof typeof Ionicons.glyphMap, tun: () => void) => (
    <Pressable
      onPress={tun}
      disabled={laeuft}
      accessibilityRole="button"
      style={({ pressed }) => [styles.knopf, (pressed || laeuft) && { opacity: 0.6 }]}
    >
      <Ionicons name={icon} size={18} color={colors.ink} />
      <Text style={styles.knopfText}>{text}</Text>
    </Pressable>
  );

  // Fünf Abschnitte, je zugeklappt bis auf den ersten (Punkt 758): Die
  // Seite war eine Spalte von fünfundzwanzig Feldern, und wer nur die
  // Adresse des Beamers nachtragen wollte, scrollte an ADB-Befehlslisten
  // vorbei. «Speichern» unten gilt weiterhin für alles auf einmal.
  const klappe = (key: keyof typeof offen, titel: string, unter: string) => (
    <Pressable
      onPress={() => setOffen({ ...offen, [key]: !offen[key] })}
      accessibilityRole="button"
      accessibilityState={{ expanded: offen[key] }}
      accessibilityLabel={titel}
      style={[styles.zwischen, { paddingVertical: 4 }]}
    >
      <View style={{ flex: 1 }}>
        <Text style={styles.gruppe}>{titel}</Text>
        {offen[key] ? null : <Text style={[styles.klein, { color: colors.onGradientSoft }]}>{unter}</Text>}
      </View>
      <Ionicons name={offen[key] ? 'chevron-up' : 'chevron-down'} size={20} color={colors.onGradient} />
    </Pressable>
  );

  return (
    <View style={styles.stapel}>
      <View style={styles.kopf}>
        <Pressable onPress={onFertig} accessibilityRole="button" accessibilityLabel="Zurück zum Beamer" style={styles.zurueck}>
          <Ionicons name="chevron-back" size={18} color={colors.onGradient} />
          <Text style={styles.zurueckText}>Beamer</Text>
        </Pressable>
      </View>
      <Text style={styles.titel}>Beamer einrichten</Text>
      {fehler ? <Text style={styles.fehler}>{fehler}</Text> : null}
      {hinweis ? (
        <Card style={styles.karte}>
          <Text style={styles.leise}>{hinweis}</Text>
        </Card>
      ) : null}

      {klappe('verbindung', 'Verbindung', 'Adresse des Beamers, Wecken, Verbindungstest.')}
      {offen.verbindung ? (
      <Card style={styles.karte}>
        {feld('Adresse des XGIMI', host, setHost, '192.168.1.80', 'Am Beamer: Einstellungen → Geräteeinstellungen → Info → siebenmal auf «Build» tippen, dann unter Entwickleroptionen «USB-Debugging» einschalten. Der Schalter gilt auch fürs WLAN - einen eigenen dafür hat der Beamer nicht.')}
        {feld('Port', port, setPort, '5555', undefined, true)}
        {feld('MAC-Adresse (zum Wecken)', mac, setMac, 'aa:bb:cc:dd:ee:ff', 'Für Wake-on-LAN. Am Halo+ hilft es nicht: Ausgeschaltet ist er nicht im Netz.')}
        {/* Gemeldet: «Wenn ich ein Video abspiele, schaltet sich der Beamer
            nicht ein.» Übers Netz geht das nicht - der Satz darunter sagt,
            was stattdessen geht. */}
        {feld('Adresse eines Bluetooth-Weckers (optional)', weckAdresse, setWeckAdresse, 'http://192.168.1.90/button/wecken/press', 'Ein ausgeschalteter XGIMI hört nur auf das Bluetooth-Signal seiner Fernbedienung. Ein ESP32 neben dem Beamer (etwa ein M5Stack ATOM U im USB-Netzteil) sendet es nach; der Hub ruft dafür diese Adresse auf. Die Vorlage liegt im Repository unter deploy/esphome/xgimi-wecker.yaml. Ohne Wecker schaltest du den Beamer mit der Fernbedienung ein - die Szene startet danach von selbst.')}
        {weckAdresse.trim() ? knopf('Wecker testen', 'bluetooth-outline', weckerTesten) : null}
        {/* Gemeldet: «Ich muss noch manuell auf HDMI wechseln.» */}
        {weckAdresse.trim() ? befehle('Nach dem Einschalten', nachWecken, setNachWecken, 'Ein ADB-Befehl je Zeile. Das schickt der Hub, sobald der geweckte Beamer läuft - damit er gleich das Bild der Konsole zeigt. Das Wort «hdmi» allein heisst: Der Hub fragt den Beamer nach seinem HDMI-Eingang und schaltet dorthin; was dabei herauskam, steht oben beim letzten Wecken. Leer lassen: Der Beamer bleibt in seiner eigenen Oberfläche.') : null}
        {knopf('Verbindung testen', 'pulse-outline', pruefen)}
        <Text style={styles.klein}>
          Beim ersten Mal erscheint am Beamer «USB-Debugging zulassen?» - mit «Immer von diesem
          Computer» bestätigen.
        </Text>
      </Card>
      ) : null}

      {klappe('anzeige', 'Anzeige', 'Browser am Beamer, Wachhund, Standby.')}
      {offen.anzeige ? (
      <Card style={styles.karte}>
        {feld('Browser (Paketname)', browser, setBrowser, 'de.ozerov.fully', 'Die App, die die Anzeige zeigt - ein Kiosk-Browser wie Fully Kiosk. Den Browser am Beamer öffnen, «Verbindung testen» drücken und übernehmen.')}
        {vorn && vorn !== browser ? (
          <Pressable onPress={() => setBrowser(vorn)} accessibilityRole="button" style={styles.zeile}>
            <Ionicons name="arrow-up-circle-outline" size={18} color={colors.accent} />
            <Text style={[styles.text, { color: colors.accent }]}>«{vorn}» übernehmen</Text>
          </Pressable>
        ) : null}
        {feld('Aktivität (selten nötig)', aktivitaet, setAktivitaet, '.MainActivity', 'Nur wenn der Browser die Adresse sonst nicht öffnet.')}
        {feld('Adresse des Hubs, wie der Beamer ihn erreicht', adresse, setAdresse, hubAdresse, 'Leer: die Adresse, unter der die App den Hub zuletzt erreicht hat. Der Beamer braucht eine Adresse im Heimnetz.')}
        <View style={styles.zwischen}>
          <View style={{ flex: 1 }}>
            <Text style={styles.text}>Wachhund</Text>
            <Text style={styles.klein}>
              Verlässt jemand die Anzeige mit der Fernbedienung (Startbildschirm, Netflix, Plex),
              stellt der Hub von selbst auf «Film» zurück. Braucht den Browser oben.
            </Text>
          </View>
          <Switch value={wachhund} onValueChange={setWachhund} accessibilityLabel="Wachhund" trackColor={{ false: colors.surfaceBorder, true: colors.accent }} />
        </View>
        <View style={styles.zwischen}>
          <View style={{ flex: 1 }}>
            <Text style={styles.text}>Nach dem Sleep-Timer in den Standby</Text>
            <Text style={styles.klein}>Sonst geht der Beamer auf den Startbildschirm.</Text>
          </View>
          <Switch value={standby} onValueChange={setStandby} accessibilityLabel="Nach dem Sleep-Timer in den Standby" trackColor={{ false: colors.surfaceBorder, true: colors.accent }} />
        </View>
      </Card>
      ) : null}

      {/* Gemeldet: «Wenn ich die PlayStation einschalte, schaltet sich der
          Beamer nicht ein. Ich muss ihn immer selber einschalten.» Übers
          Netz kann der Hub das nicht - das HDMI-Kabel kann es. */}
      {klappe('playstation', 'Mit der PlayStation einschalten', 'HDMI-CEC prüfen und einschalten.')}
      {offen.playstation ? (
      <>
      <Card style={styles.karte}>
        {/* Im Haus ausprobiert: Alle Schalter standen richtig, die
            PlayStation war am Beamer zu sehen - und er blieb aus.
            Ausgeschaltet hört der Halo+ nicht aufs HDMI-Kabel. Also sieht
            der Hub zu und stösst den Bluetooth-Wecker an. */}
        <Text style={styles.klein}>
          Über das HDMI-Kabel weckt die PlayStation diesen Beamer nicht - ausgeschaltet hört er nicht darauf.
          Der Hub übernimmt es: Er sieht, wenn ein Gerät angeht, und stösst den Bluetooth-Wecker an.
        </Text>
        {quellen.length === 0 ? (
          <Text style={styles.klein}>
            Der Hub kennt noch kein Gerät, dem er das Einschalten ansieht. Die PlayStation koppelst du unter
            Einstellungen → Verbindungen.
          </Text>
        ) : (
          quellen.map((quelle) => {
            const dabei = gewaehlt.includes(quelle.id);
            return (
              <Pressable
                key={quelle.id}
                onPress={() => void quelleUmschalten(quelle.id)}
                disabled={laeuft}
                accessibilityRole="checkbox"
                accessibilityState={{ checked: dabei }}
                style={[styles.zeile, { minHeight: 44 }]}
              >
                <Ionicons
                  name={dabei ? 'checkbox' : 'square-outline'}
                  size={22}
                  color={dabei ? colors.accent : colors.inkSoft}
                />
                <Text style={[styles.text, { flex: 1 }]}>
                  {quelle.name}
                  {quelle.room ? <Text style={styles.leise}> · {quelle.room}</Text> : null}
                </Text>
              </Pressable>
            );
          })
        )}
        {quellen.length > 0 ? (
          <Text style={styles.klein}>{weckQuellenSatz(gewaehlt.length, Boolean(e.weck_adresse))}</Text>
        ) : null}
        {sicht.weck_zuletzt ? (
          <Text style={styles.klein} accessibilityLiveRegion="polite">
            Zuletzt: {sicht.weck_zuletzt.text}
          </Text>
        ) : null}
        <Text style={styles.klein}>
          Die Nintendo Switch fehlt in der Liste: Nintendo sagt dem Hub nicht, wann sie läuft. Für sie bleibt der
          Taster am Wecker oder die Fernbedienung.
        </Text>
      </Card>

      <Text style={styles.gruppe}>HDMI-Kabel (CEC)</Text>
      <Card style={styles.karte}>
        <Text style={styles.klein}>
          Einschalten kann das Kabel diesen Beamer nicht. Es bleibt trotzdem nützlich: Läuft er, sagt ihm die
          PlayStation darüber, dass sie da ist, und er wechselt auf ihren Eingang. Dafür müssen drei Stellen
          stimmen:
        </Text>
        <Text style={styles.text}>1. Der Beamer hört darauf</Text>
        <Text style={styles.klein}>
          Das prüft und stellt der Hub - der Beamer muss dazu gerade laufen, am besten auch die PlayStation.
        </Text>
        {knopf('Am Beamer prüfen', 'pulse-outline', () => void cecHolen(false))}
        {cec ? (
          <View style={{ gap: 4 }}>
            {cecZeilen(cec.stand).map((zeile) => (
              <View key={zeile.label} style={styles.zwischen}>
                <Text style={[styles.klein, { flex: 1 }]}>{zeile.label}</Text>
                <Text
                  style={[
                    styles.klein,
                    { color: zeile.gut === null ? colors.inkSoft : zeile.gut ? colors.on : colors.warnInk },
                  ]}
                >
                  {zeile.wert}
                </Text>
              </View>
            ))}
            <Text style={styles.klein} accessibilityLiveRegion="polite">
              {cec.satz}
            </Text>
            {/* Die Schalter sagen, ob er hören würde - das hier, ob
                etwas ankommt. Dafür die PlayStation vorher einschalten. */}
            <Text style={styles.klein}>{cecKabelSatz(cec.kabel)}</Text>
            {cec.kabel && cec.kabel.geraete.length === 0 && cec.kabel.zeilen.length > 0 ? (
              <Text style={[styles.klein, { color: colors.inkFaint }]} selectable>
                {cec.kabel.zeilen.slice(0, 12).join('\n')}
              </Text>
            ) : null}
          </View>
        ) : null}
        {/* Auch bei «nicht gestellt»: Festschreiben schadet nie, und dann
            hängt es nicht mehr an einer Vorgabe, die niemand kennt. */}
        {cec && !(cec.stand.steuerung && cec.stand.einschalten)
          ? knopf('Am Beamer einschalten', 'power-outline', () => void cecHolen(true))
          : null}
        <Text style={styles.text}>2. Die PlayStation sagt es weiter</Text>
        <Text style={styles.klein}>
          An der PS5: Einstellungen → System → HDMI → «HDMI-Geräteverbindung aktivieren» und
          «One-Touch-Wiedergabe aktivieren».
        </Text>
        <Text style={styles.text}>3. Die Hue Sync Box reicht es durch</Text>
        <Text style={styles.klein}>
          Sie hängt dazwischen. In der Hue-Sync-App die Firmware aktuell halten - ältere Fassungen gaben das
          Einschalten nicht verlässlich weiter.
        </Text>
      </Card>
      </>
      ) : null}

      {klappe('bildwerte', 'Bildwerte', 'Für Fortgeschrittene: ADB-Befehle je Bildprofil.')}
      {offen.bildwerte ? (
      <Card style={styles.karte}>
        {befehle('Film (Normalzustand)', film, setFilm, 'Ein ADB-Befehl je Zeile. Diese Werte setzt der Hub bei «Film-Modus», nach dem Sleep-Timer und wenn der Wachhund anschlägt - und vor jedem Szenenprofil.')}
        {BILDPROFILE.map((profil) => (
          <React.Fragment key={profil.key}>
            {befehle(`Profil «${profil.label}»`, profile[profil.key], (text) => setProfile({ ...profile, [profil.key]: text }), `Für ${profil.wofuer}. Leer: Die Szene läuft mit den Film-Werten.`)}
          </React.Fragment>
        ))}
      </Card>
      ) : null}

      {klappe('schluessel', 'Schlüssel finden', 'Für Fortgeschrittene: herausfinden, wie der Beamer einen Bildwert annimmt.')}
      {offen.schluessel ? (
      <Card style={styles.karte}>
        <Text style={styles.leise}>
          Wie der Beamer eine Bildeinstellung über ADB annimmt, findet man so: Beamer auf «Film»
          stellen, «Stand merken», am Beamer eine Sache ändern (Bildmodus, Helligkeit),
          «Vergleichen». Was sich geändert hat, steht darunter - samt Befehl.
        </Text>
        <View style={styles.chips}>
          {knopf('Stand merken', 'bookmark-outline', merken)}
          {knopf('Vergleichen', 'git-compare-outline', vergleichen)}
        </View>
        {funde && funde.length > 0 ? (
          <>
            <View style={styles.zwischen}>
              <Text style={styles.text}>Neuer Wert geht ins Profil</Text>
              <View style={styles.chips}>
                {BILDPROFILE.map((profil) => (
                  <Pressable
                    key={profil.key}
                    onPress={() => setZiel(profil.key)}
                    accessibilityRole="radio"
                    accessibilityState={{ selected: ziel === profil.key }}
                    style={[styles.chip, ziel === profil.key && styles.chipAn]}
                  >
                    <Text style={[styles.chipText, ziel === profil.key && styles.chipTextAn]}>{profil.label}</Text>
                  </Pressable>
                ))}
              </View>
            </View>
            {funde.map((fund) => (
              <View key={`${fund.bereich}/${fund.schluessel}`} style={{ gap: 6 }}>
                <View style={styles.trenner} />
                <Text style={styles.text}>
                  {fund.bereich}/{fund.schluessel}
                </Text>
                <Text style={styles.klein}>
                  vorher {fund.alt} → jetzt {fund.neu}
                </Text>
                <Pressable
                  onPress={() => {
                    setFilm(anhaengen(film, fund.befehl_alt));
                    setProfile({ ...profile, [ziel]: anhaengen(profile[ziel], fund.befehl_neu) });
                    setHinweis('Übernommen - unten «Speichern» nicht vergessen.');
                  }}
                  accessibilityRole="button"
                  style={styles.zeile}
                >
                  <Ionicons name="add" size={18} color={colors.accent} />
                  <Text style={[styles.text, { color: colors.accent, flex: 1 }]}>
                    «{fund.alt}» zu Film, «{fund.neu}» zum Profil
                  </Text>
                </Pressable>
              </View>
            ))}
          </>
        ) : null}
      </Card>
      ) : null}

      <Pressable
        onPress={() => speichern(onFertig)}
        disabled={laeuft}
        accessibilityRole="button"
        accessibilityLabel="Speichern"
        style={({ pressed }) => [styles.knopf, styles.knopfHaupt, (pressed || laeuft) && { opacity: 0.7 }]}
      >
        <Text style={[styles.knopfText, styles.knopfTextHaupt]}>{laeuft ? 'Speichert …' : 'Speichern'}</Text>
      </Pressable>
    </View>
  );
}
