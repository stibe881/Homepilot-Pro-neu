import { Ionicons } from '@expo/vector-icons';
import React, { useEffect, useState } from 'react';
import { Pressable, Switch, Text, TextInput, View } from 'react-native';

import { Aufnahme, BeamerSicht, Szene, groesseText, ladeText, youtubeKennung } from '../../lib/beamer';
import { Colors } from '../../theme';
import { Stile } from './stil';
import { YoutubeArt, YoutubeWahl } from './youtubewahl';

/**
 * «Echte Aufnahme» in der Karte einer Szene (Punkt 749).
 *
 * Der Anlass: Am ersten Abend am echten Beamer hiess es, die gezeichneten
 * Szenen sähen nicht echt aus. Hier bekommt die Szene ein gefilmtes Video:
 * Adresse der Datei einfügen, der Hub lädt sie einmal, der Beamer spielt
 * sie in nahtloser Schleife. Die gezeichnete Fassung bleibt der Ersatz.
 *
 * Der Hub lädt, nicht das Telefon: Ein Video von einem halben Gigabyte
 * über das Telefon zum Hub zu schieben dauert doppelt so lang und bricht
 * ab, sobald jemand die App schliesst. So läuft es weiter, und die Datei
 * steht danach unter «Schon geladen».
 */
export function BeamerAufnahme({
  szene,
  sicht,
  aufnahme,
  beschaeftigt,
  fehler,
  styles,
  colors,
  onSetzen,
  onLaden,
  onAbbrechen,
  onLoeschen,
  onHochladen,
}: {
  szene: Szene;
  sicht: BeamerSicht;
  aufnahme: Aufnahme | null;
  beschaeftigt: boolean;
  /** Was der Hub zuletzt abgelehnt hat - hier gezeigt, wo gedrückt wurde. */
  fehler?: string | null;
  styles: Stile;
  colors: Colors;
  /** Der Szene eine Aufnahme geben - oder mit `null` zurück zur gezeichneten. */
  onSetzen: (aufnahme: Aufnahme | null) => void;
  onLaden: (adresse: string, minuten?: number) => Promise<boolean>;
  onAbbrechen: () => void;
  onLoeschen: (datei: string) => void;
  /** Ein Video vom Gerät hochladen und der Szene geben. */
  onHochladen: () => Promise<void>;
}) {
  const [adresse, setAdresse] = useState('');
  // Für welche Szene der laufende Ladevorgang gedacht ist: Ist er fertig,
  // bekommt genau sie die Datei - auch wenn man inzwischen woanders steht.
  const [ziel, setZiel] = useState<{ szene: string; adresse: string } | null>(null);
  const [hochladend, setHochladend] = useState(false);
  const laden = sicht.laden;
  const laeuft = !!laden?.laeuft;

  useEffect(() => {
    if (!ziel || !laden || laden.laeuft || laden.adresse !== ziel.adresse) return;
    if (laden.datei && ziel.szene === szene.id) {
      onSetzen({ wert: `medien:${laden.datei}`, ton: false });
      setAdresse('');
    }
    setZiel(null);
    // `onSetzen` wechselt bei jedem Zeichnen; gemeint ist der Ladestand.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [laden?.laeuft, laden?.datei, laden?.adresse, ziel, szene.id]);

  const [gefragt, setGefragt] = useState(false);
  const youtube = youtubeKennung(adresse);
  const [youtubeArt, setYoutubeArt] = useState<YoutubeArt>('laden');
  const [youtubeMinuten, setYoutubeMinuten] = useState(10);
  const starten = async () => {
    const sauber = adresse.trim();
    if (!sauber) return;
    // «Über YouTube abspielen»: Der Beamer spielt es selbst im
    // eingebetteten Player - da gibt es nichts zu laden, die Szene bekommt
    // die Adresse.
    if (youtube && youtubeArt === 'strom') {
      onSetzen({ wert: `https://youtu.be/${youtube}`, ton: false });
      setAdresse('');
      return;
    }
    // Sonst holt der Hub die Datei - bei YouTube unter der kurzen Form der
    // Adresse, wie er sie auch im Ladestand nennt.
    const ziel = youtube ? `https://youtu.be/${youtube}` : sauber;
    setGefragt(true);
    if (await onLaden(ziel, youtube ? youtubeMinuten : undefined)) setZiel({ szene: szene.id, adresse: ziel });
  };

  const name = aufnahme
    ? youtubeKennung(aufnahme.wert)
      ? 'YouTube-Video'
      : aufnahme.wert.startsWith('medien:')
      ? aufnahme.wert.slice(7)
      : aufnahme.wert.replace(/^https?:\/\//, '').slice(0, 60)
    : '';
  const stand = ladeText(laden);

  return (
    <View style={{ gap: 10 }}>
      <View style={styles.trenner} />
      <View style={styles.zwischen}>
        <View style={{ flex: 1 }}>
          <Text style={styles.text}>Echte Aufnahme</Text>
          <Text style={styles.klein}>
            {aufnahme
              ? `Spielt «${name}» in Schleife statt der gezeichneten Szene.`
              : 'Diese Szene ist gezeichnet. Mit einem gefilmten Video sieht sie echt aus.'}
          </Text>
        </View>
        {aufnahme ? (
          <Pressable
            onPress={() => onSetzen(null)}
            disabled={beschaeftigt}
            accessibilityRole="button"
            accessibilityLabel="Wieder die gezeichnete Szene zeigen"
            style={({ pressed }) => [styles.knopf, pressed && { opacity: 0.6 }]}
          >
            <Ionicons name="brush-outline" size={18} color={colors.ink} />
            <Text style={styles.knopfText}>Gezeichnet</Text>
          </Pressable>
        ) : null}
      </View>

      {aufnahme ? (
        <View style={styles.zwischen}>
          <View style={{ flex: 1 }}>
            <Text style={styles.text}>Ton der Aufnahme</Text>
            <Text style={styles.klein}>
              Das Video spielt seinen eigenen Ton. Die Tonspuren unten kommen dazu - sonst auf null stellen.
            </Text>
          </View>
          <Switch
            value={aufnahme.ton}
            onValueChange={(an) => onSetzen({ ...aufnahme, ton: an })}
            accessibilityLabel="Ton der Aufnahme"
            trackColor={{ false: colors.surfaceBorder, true: colors.accent }}
          />
        </View>
      ) : null}

      <View style={{ gap: 6 }}>
        <TextInput
          value={adresse}
          onChangeText={setAdresse}
          placeholder="https://youtu.be/… oder https://…/kaminfeuer.mp4"
          placeholderTextColor={colors.inkSoft}
          autoCapitalize="none"
          autoCorrect={false}
          keyboardType="url"
          editable={!laeuft}
          accessibilityLabel="Adresse der Videodatei"
          style={styles.feld}
        />
        <Text style={styles.klein}>
          Eine YouTube-Adresse oder die Adresse einer Videodatei (endet meist auf .mp4). Der Hub holt das Video
          einmal; danach läuft es ohne Internet und in nahtloser Schleife. Am besten quer und mit fester Kamera.
        </Text>
        {youtube && !laeuft ? (
          <YoutubeWahl
            art={youtubeArt}
            minuten={youtubeMinuten}
            onArt={setYoutubeArt}
            onMinuten={setYoutubeMinuten}
            styles={styles}
          />
        ) : null}
        {laeuft ? (
          <Pressable
            onPress={onAbbrechen}
            accessibilityRole="button"
            accessibilityLabel="Laden abbrechen"
            style={({ pressed }) => [styles.knopf, pressed && { opacity: 0.6 }]}
          >
            <Ionicons name="close" size={18} color={colors.ink} />
            <Text style={styles.knopfText}>Abbrechen</Text>
          </Pressable>
        ) : (
          <Pressable
            onPress={() => void starten()}
            disabled={beschaeftigt || !adresse.trim()}
            accessibilityRole="button"
            accessibilityLabel="Video von dieser Adresse laden"
            style={({ pressed }) => [styles.knopf, (pressed || !adresse.trim()) && { opacity: 0.6 }]}
          >
            <Ionicons name="cloud-download-outline" size={18} color={colors.ink} />
            <Text style={styles.knopfText}>
              {youtube ? (youtubeArt === 'laden' ? 'Herunterladen' : 'Über YouTube abspielen') : 'Video laden'}
            </Text>
          </Pressable>
        )}
        {stand ? (
          <Text style={laden?.fehler && !laeuft ? styles.fehler : styles.klein} accessibilityLiveRegion="polite">
            {stand}
          </Text>
        ) : null}
        {/* Lehnt der Hub die Adresse gleich ab, stünde das sonst nur ganz
            oben auf der Seite - und der Knopf hier schiene nichts zu tun. */}
        {gefragt && fehler && !laeuft ? (
          <Text style={styles.fehler} accessibilityLiveRegion="assertive">
            {fehler}
          </Text>
        ) : null}
        {/* Der zweite Weg: Manche Seiten geben ihre Videos nur an den
            Browser heraus, in dem man angemeldet ist - dann lädt man dort
            herunter und schiebt die Datei von hier zum Hub. */}
        <Pressable
          onPress={() => {
            setHochladend(true);
            void onHochladen().finally(() => setHochladend(false));
          }}
          disabled={beschaeftigt || hochladend || laeuft}
          accessibilityRole="button"
          accessibilityLabel="Video von diesem Gerät hochladen"
          style={({ pressed }) => [styles.knopf, (pressed || hochladend) && { opacity: 0.6 }]}
        >
          <Ionicons name="cloud-upload-outline" size={18} color={colors.ink} />
          <Text style={styles.knopfText}>{hochladend ? 'Lädt hoch …' : 'Vom Gerät hochladen'}</Text>
        </Pressable>
        <Text style={styles.klein}>Hochladen geht bis 400 MB; Grösseres lädt der Hub von einer Adresse.</Text>
      </View>

      {sicht.medien.length > 0 ? (
        <View style={{ gap: 6 }}>
          <Text style={styles.klein}>Schon geladen</Text>
          {sicht.medien.map((medium) => {
            const gewaehlt = aufnahme?.wert === `medien:${medium.datei}`;
            return (
              <View key={medium.datei} style={styles.zwischen}>
                <Pressable
                  onPress={() => onSetzen({ wert: `medien:${medium.datei}`, ton: aufnahme?.ton ?? false })}
                  disabled={beschaeftigt || gewaehlt}
                  accessibilityRole="button"
                  accessibilityState={{ selected: gewaehlt }}
                  accessibilityLabel={`${medium.datei} für diese Szene nehmen`}
                  style={({ pressed }) => [
                    styles.knopf,
                    { flex: 1, justifyContent: 'flex-start' },
                    gewaehlt && { borderColor: colors.accent },
                    pressed && { opacity: 0.6 },
                  ]}
                >
                  <Ionicons
                    name={gewaehlt ? 'checkmark-circle' : medium.video ? 'film-outline' : 'image-outline'}
                    size={18}
                    color={gewaehlt ? colors.accent : colors.ink}
                  />
                  <Text style={[styles.klein, { flex: 1, color: colors.ink }]} numberOfLines={1}>
                    {medium.datei}
                  </Text>
                  <Text style={styles.klein}>{groesseText(medium.bytes)}</Text>
                </Pressable>
                <Pressable
                  onPress={() => onLoeschen(medium.datei)}
                  disabled={beschaeftigt}
                  accessibilityRole="button"
                  accessibilityLabel={`${medium.datei} vom Hub löschen`}
                  style={({ pressed }) => [styles.knopf, pressed && { opacity: 0.6 }]}
                >
                  <Ionicons name="trash-outline" size={18} color={colors.danger} />
                </Pressable>
              </View>
            );
          })}
        </View>
      ) : null}
    </View>
  );
}
