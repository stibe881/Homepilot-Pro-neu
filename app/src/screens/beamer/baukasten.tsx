import { Ionicons } from '@expo/vector-icons';
import React, { useEffect, useState } from 'react';
import { Pressable, Switch, Text, TextInput, View } from 'react-native';

import { HubClient } from '../../api/client';
import { Card } from '../../components/Card';
import {
  BILDPROFILE,
  BeamerSicht,
  BeamerTyp,
  Bildprofil,
  EigeneSzene,
  PARTIKEL,
  PartikelArt,
  RAHMEN,
  RahmenArt,
  SZENEN,
  istStandbild,
  ladeText,
  youtubeKennung,
} from '../../lib/beamer';
import { Colors } from '../../theme';
import { mediumHochladen } from './hochladen';
import { Stile } from './stil';
import { YoutubeArt, YoutubeWahl } from './youtubewahl';

/**
 * Der Szenen-Baukasten (Punkt 749): eine eigene Szene aus drei Ebenen.
 *
 * Hintergrund (eine der eingebauten Landschaften, ein eigenes Bild oder
 * ein Video in Schleife), ein Rahmen davor und ein Partikeleffekt
 * dazwischen - dieselben drei Ebenen, aus denen die eingebauten Szenen
 * bestehen. Ein Foto vom letzten Urlaub hinter dem Holzfenster, mit
 * Schnee davor, ist damit drei Tipps.
 *
 * Bilder und Videos liegen beim Hub (neben der Datendatei). Eine Adresse
 * aus dem Netz **lädt der Hub**, statt dass der Beamer sie bei jedem Start
 * neu holt: Die erste Fassung speicherte die Adresse einfach - und war sie
 * die einer Seite statt der Datei, blieb die Wand schwarz, ohne dass
 * irgendwo stand warum. Beim Laden sagt der Hub es sofort.
 *
 * Geöffnet wird der Baukasten leer («Eigene Szene») oder mit einer
 * bestehenden Szene (`start`, über «Bearbeiten» an ihrer Karte). Vorher
 * führte der Weg zum Ändern nur über eine Liste ganz unten auf dieser
 * Seite, und niemand fand ihn.
 */
const LICHTFARBEN: { farbe: string; name: string }[] = [
  { farbe: '#ff8a3d', name: 'Warm' },
  { farbe: '#ffd27a', name: 'Kerze' },
  { farbe: '#2a6cff', name: 'Blau' },
  { farbe: '#2fd69a', name: 'Grün' },
  { farbe: '#c13bff', name: 'Violett' },
  { farbe: '#ff3d6e', name: 'Rot' },
];

const LEER: EigeneSzene = {
  id: '',
  name: '',
  kategorie: 'eigene',
  hintergrund: { art: 'szene', wert: 'polarlicht' },
  rahmen: 'kein',
  partikel: 'kein',
  typ: 'panorama',
  licht: null,
  bild: '',
};

export function BeamerBaukasten({
  sicht,
  client,
  start,
  onGeaendert,
  hubFehler,
  onGespeichert,
  onLaden,
  onLadenAbbrechen,
  onFertig,
  styles,
  colors,
}: {
  sicht: BeamerSicht;
  client: HubClient;
  /** Die Szene, die geändert wird - ohne sie entsteht eine neue. */
  start?: EigeneSzene | null;
  onGeaendert: () => void;
  /**
   * Was der Hub zuletzt abgelehnt hat. Hier gezeigt, weil es sonst nur auf
   * der Hauptseite stand: Wer im Baukasten «Speichern» drückte und eine
   * Adresse hatte, die der Hub nicht laden kann, sah gar nichts - der
   * Knopf schien tot.
   */
  hubFehler?: string | null;
  /** Die Szene liegt beim Hub - mit der Kennung, die er ihr gab. */
  onGespeichert?: (szene: EigeneSzene) => void;
  /** Der Hub holt eine Datei von einer Adresse; der Stand steht in `sicht.laden`. */
  onLaden: (adresse: string, minuten?: number) => Promise<boolean>;
  onLadenAbbrechen: () => void;
  onFertig: () => void;
  styles: Stile;
  colors: Colors;
}) {
  const [szene, setSzene] = useState<EigeneSzene>(start ?? LEER);
  const [fehler, setFehler] = useState<string | null>(null);
  const [laeuft, setLaeuft] = useState(false);
  // Die Adresse, die der Hub gerade für diese Szene lädt - und ob danach
  // gleich gespeichert werden soll (wer «Speichern» drückt, will das).
  const [ziel, setZiel] = useState<{ adresse: string; speichern: boolean } | null>(null);
  const [loeschen, setLoeschen] = useState<string | null>(null);
  const meldung = (err: unknown) => (err instanceof Error ? err.message : 'Das hat nicht geklappt.');
  const laden = sicht.laden;
  const laedt = !!laden?.laeuft;

  const ablegen = async (fertige: EigeneSzene) => {
    setLaeuft(true);
    try {
      const abgelegt = await client.post<EigeneSzene>('/api/beamer/szenen', fertige, { still: true });
      onGeaendert();
      if (abgelegt?.id) onGespeichert?.(abgelegt);
      setFehler(null);
      onFertig();
    } catch (err) {
      setFehler(meldung(err));
    } finally {
      setLaeuft(false);
    }
  };

  // Ein Fehler des Hubs zählt nur, wenn er auf etwas folgt, das hier
  // gedrückt wurde - sonst stünde beim Öffnen noch die Meldung von vorhin.
  const [gefragt, setGefragt] = useState(false);
  const youtube = szene.hintergrund.art === 'video' ? youtubeKennung(szene.hintergrund.wert) : null;
  // Ein YouTube-Video wird heruntergeladen, wenn nichts anderes gewählt
  // ist. Eine Szene, die schon über YouTube spielt, bleibt dabei - wer
  // sie nur umbenennt, soll nicht plötzlich einen Download auslösen.
  const [youtubeArt, setYoutubeArt] = useState<YoutubeArt>(
    start && youtubeKennung(start.hintergrund.wert) ? 'strom' : 'laden'
  );
  const [youtubeMinuten, setYoutubeMinuten] = useState(10);
  const adresseLaden = async (danachSpeichern: boolean) => {
    // Bei YouTube die kurze Form: So nennt sie auch der Hub im Ladestand,
    // und daran erkennt die Seite, dass ihr Auftrag fertig ist.
    const adresse = youtube ? `https://youtu.be/${youtube}` : szene.hintergrund.wert.trim();
    setGefragt(true);
    if (await onLaden(adresse, youtube ? youtubeMinuten : undefined)) {
      setZiel({ adresse, speichern: danachSpeichern });
    }
  };
  const meldungJetzt = fehler ?? (gefragt && hubFehler ? hubFehler : null);

  // Der Hub ist fertig: Aus der Adresse wird die geladene Datei.
  useEffect(() => {
    if (!ziel || !laden || laden.laeuft || laden.adresse !== ziel.adresse) return;
    const fertig = ziel;
    setZiel(null);
    if (!laden.datei) return; // Der Grund steht unter dem Feld (`ladeText`).
    const neu: EigeneSzene = {
      ...szene,
      hintergrund: {
        ...szene.hintergrund,
        art: istStandbild(laden.datei) ? 'bild' : 'video',
        wert: `medien:${laden.datei}`,
      },
    };
    setSzene(neu);
    if (fertig.speichern) void ablegen(neu);
    // Gemeint ist der Ladestand; `szene` und `ablegen` wechseln bei jedem Zeichnen.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [laden?.laeuft, laden?.datei, laden?.adresse, ziel]);

  const speichern = async () => {
    if (!szene.name.trim()) {
      setFehler('Die Szene braucht einen Namen.');
      return;
    }
    const { art, wert } = szene.hintergrund;
    if (art !== 'szene' && !wert.trim()) {
      setFehler(
        art === 'video'
          ? 'Das Video fehlt noch: hochladen, eine geladene Datei wählen oder eine Adresse eintragen.'
          : 'Das Bild fehlt noch: hochladen, eine geladene Datei wählen oder eine Adresse eintragen.'
      );
      return;
    }
    setFehler(null);
    // «Über YouTube abspielen»: Der Beamer spielt es selbst, im
    // eingebetteten Player - dort gibt es nichts zu laden. Gespeichert
    // wird die kurze Form der Adresse. Sonst holt der Hub das Video.
    if (youtube && youtubeArt === 'strom') {
      await ablegen({ ...szene, hintergrund: { ...szene.hintergrund, wert: `https://youtu.be/${youtube}` } });
      return;
    }
    // Eine Adresse holt zuerst der Hub - dann zeigt sich gleich, ob
    // darunter wirklich ein Bild oder Video liegt.
    if (art !== 'szene' && /^https?:\/\//.test(wert)) {
      await adresseLaden(true);
      return;
    }
    await ablegen(szene);
  };

  const hochladen = async () => {
    setLaeuft(true);
    try {
      const abgelegt = await mediumHochladen(client);
      if (!abgelegt) return;
      setSzene((alt) => ({
        ...alt,
        hintergrund: { ...alt.hintergrund, art: abgelegt.video ? 'video' : 'bild', wert: `medien:${abgelegt.datei}` },
      }));
      onGeaendert();
      setFehler(null);
    } catch (err) {
      setFehler(meldung(err));
    } finally {
      setLaeuft(false);
    }
  };

  const entfernen = async (id: string) => {
    // Zweimal tippen: Eine Szene ist schnell gebaut, aber nicht so schnell,
    // dass ein verrutschter Finger sie kosten soll.
    if (loeschen !== id) {
      setLoeschen(id);
      return;
    }
    setLoeschen(null);
    try {
      await client.del(`/api/beamer/szenen/${encodeURIComponent(id)}`, { still: true });
      onGeaendert();
      if (szene.id === id) onFertig();
    } catch (err) {
      setFehler(meldung(err));
    }
  };

  const wahl = <T extends string>(
    liste: { key: T; label: string }[],
    aktiv: T,
    setzen: (wert: T) => void,
    was: string
  ) => (
    <View style={styles.chips} accessibilityRole="radiogroup" accessibilityLabel={was}>
      {liste.map((eintrag) => (
        <Pressable
          key={eintrag.key}
          onPress={() => setzen(eintrag.key)}
          accessibilityRole="radio"
          accessibilityState={{ selected: aktiv === eintrag.key }}
          style={[styles.chip, aktiv === eintrag.key && styles.chipAn]}
        >
          <Text style={[styles.chipText, aktiv === eintrag.key && styles.chipTextAn]}>{eintrag.label}</Text>
        </Pressable>
      ))}
    </View>
  );
  const art = szene.hintergrund.art;

  return (
    <View style={styles.stapel}>
      <View style={styles.kopf}>
        <Pressable onPress={onFertig} accessibilityRole="button" accessibilityLabel="Zurück zum Beamer" style={styles.zurueck}>
          <Ionicons name="chevron-back" size={18} color={colors.onGradient} />
          <Text style={styles.zurueckText}>Beamer</Text>
        </Pressable>
      </View>
      <Text style={styles.titel}>{szene.id ? 'Szene ändern' : 'Eigene Szene'}</Text>
      {meldungJetzt ? <Text style={styles.fehler}>{meldungJetzt}</Text> : null}

      <Card style={styles.karte}>
        <Text style={styles.text}>Name</Text>
        <TextInput
          value={szene.name}
          onChangeText={(name) => setSzene({ ...szene, name })}
          placeholder="z. B. Strand am Abend"
          placeholderTextColor={colors.inkFaint}
          maxLength={60}
          accessibilityLabel="Name der Szene"
          style={styles.feld}
        />
      </Card>

      <Text style={styles.gruppe}>1 · Hintergrund</Text>
      <Card style={styles.karte}>
        {wahl(
          [
            { key: 'szene', label: 'Eingebaute Landschaft' },
            { key: 'bild', label: 'Eigenes Bild' },
            { key: 'video', label: 'Video in Schleife' },
          ],
          art,
          (neu) =>
            // Nur beim Wechsel der Art leeren: Wer beim Ändern noch einmal
            // auf «Video» tippt, soll sein Video nicht verlieren.
            neu === art
              ? undefined
              : setSzene({
                  ...szene,
                  hintergrund: { art: neu, wert: neu === 'szene' ? 'polarlicht' : '' },
                }),
          'Art des Hintergrunds'
        )}
        {art === 'szene' ? (
          wahl(
            SZENEN.map((s) => ({ key: s.id, label: s.name })),
            szene.hintergrund.wert,
            (wert) => setSzene({ ...szene, hintergrund: { art: 'szene', wert } }),
            'Landschaft'
          )
        ) : (
          <>
            <Pressable
              onPress={hochladen}
              disabled={laeuft}
              accessibilityRole="button"
              style={({ pressed }) => [styles.knopf, (pressed || laeuft) && { opacity: 0.6 }]}
            >
              <Ionicons name="cloud-upload-outline" size={18} color={colors.ink} />
              <Text style={styles.knopfText}>{laeuft ? 'Lädt hoch …' : 'Bild oder Video hochladen'}</Text>
            </Pressable>
            {sicht.medien.filter((m) => m.video === (art === 'video')).length > 0
              ? wahl(
                  sicht.medien
                    .filter((m) => m.video === (art === 'video'))
                    .map((m) => ({ key: `medien:${m.datei}`, label: m.datei })),
                  szene.hintergrund.wert,
                  (wert) => setSzene({ ...szene, hintergrund: { ...szene.hintergrund, art, wert } }),
                  'Geladene Datei'
                )
              : null}
            <Text style={styles.klein}>Oder eine Adresse aus dem Netz - der Hub lädt die Datei:</Text>
            <TextInput
              value={szene.hintergrund.wert.startsWith('medien:') ? '' : szene.hintergrund.wert}
              onChangeText={(wert) =>
                setSzene({ ...szene, hintergrund: { ...szene.hintergrund, art, wert: wert.trim() } })
              }
              placeholder={art === 'video' ? 'https://youtu.be/… oder https://…/video.mp4' : 'https://…/bild.jpg'}
              placeholderTextColor={colors.inkFaint}
              autoCapitalize="none"
              autoCorrect={false}
              keyboardType="url"
              editable={!laedt}
              accessibilityLabel="Adresse des Bildes oder Videos"
              style={styles.feld}
            />
            {laedt ? (
              <Pressable
                onPress={onLadenAbbrechen}
                accessibilityRole="button"
                accessibilityLabel="Laden abbrechen"
                style={({ pressed }) => [styles.knopf, pressed && { opacity: 0.6 }]}
              >
                <Ionicons name="close" size={18} color={colors.ink} />
                <Text style={styles.knopfText}>Abbrechen</Text>
              </Pressable>
            ) : youtube ? (
              <>
                <YoutubeWahl
                  art={youtubeArt}
                  minuten={youtubeMinuten}
                  onArt={setYoutubeArt}
                  onMinuten={setYoutubeMinuten}
                  styles={styles}
                />
                {youtubeArt === 'laden' ? (
                  <Pressable
                    onPress={() => void adresseLaden(false)}
                    disabled={laeuft}
                    accessibilityRole="button"
                    accessibilityLabel="YouTube-Video herunterladen"
                    style={({ pressed }) => [styles.knopf, pressed && { opacity: 0.6 }]}
                  >
                    <Ionicons name="cloud-download-outline" size={18} color={colors.ink} />
                    <Text style={styles.knopfText}>Herunterladen</Text>
                  </Pressable>
                ) : null}
              </>
            ) : /^https?:\/\//.test(szene.hintergrund.wert) ? (
              <Pressable
                onPress={() => void adresseLaden(false)}
                disabled={laeuft}
                accessibilityRole="button"
                accessibilityLabel="Datei von dieser Adresse laden"
                style={({ pressed }) => [styles.knopf, pressed && { opacity: 0.6 }]}
              >
                <Ionicons name="cloud-download-outline" size={18} color={colors.ink} />
                <Text style={styles.knopfText}>Laden</Text>
              </Pressable>
            ) : null}
            {ladeText(laden) && (laedt || ziel || laden?.fehler) ? (
              <Text style={laden?.fehler && !laedt ? styles.fehler : styles.klein} accessibilityLiveRegion="polite">
                {ladeText(laden)}
              </Text>
            ) : null}
            <Text style={styles.klein}>
              {art === 'video'
                ? 'Eine YouTube-Adresse oder die Adresse einer Videodatei (endet meist auf .mp4). Läuft in Schleife.'
                : 'Ein stehendes Bild wandert langsam, damit die Wand nicht wie ein Dia wirkt.'}
            </Text>
            {art === 'video' ? (
              <View style={styles.zwischen}>
                <View style={{ flex: 1 }}>
                  <Text style={styles.text}>Ton des Videos</Text>
                  <Text style={styles.klein}>Aus: Das Video läuft stumm, der Ton kommt aus den Tonspuren.</Text>
                </View>
                <Switch
                  value={!!szene.hintergrund.ton}
                  onValueChange={(an) => setSzene({ ...szene, hintergrund: { ...szene.hintergrund, ton: an } })}
                  accessibilityLabel="Ton des Videos"
                  trackColor={{ false: colors.surfaceBorder, true: colors.accent }}
                />
              </View>
            ) : null}
          </>
        )}
      </Card>

      <Text style={styles.gruppe}>2 · Partikel</Text>
      <Card style={styles.karte}>
        {wahl(PARTIKEL, szene.partikel, (partikel: PartikelArt) => setSzene({ ...szene, partikel }), 'Partikel')}
      </Card>

      <Text style={styles.gruppe}>3 · Rahmen im Vordergrund</Text>
      <Card style={styles.karte}>
        {wahl(
          RAHMEN,
          szene.rahmen,
          (rahmen: RahmenArt) =>
            setSzene({ ...szene, rahmen, typ: rahmen === 'kein' ? szene.typ : 'fenster' }),
          'Rahmen'
        )}
      </Card>

      <Text style={styles.gruppe}>Format und Stimmung</Text>
      <Card style={styles.karte}>
        <Text style={styles.text}>Format</Text>
        {wahl(
          [
            { key: 'fenster', label: 'Fenster' },
            { key: 'panorama', label: 'Ganze Wand' },
          ],
          szene.typ,
          (typ: BeamerTyp) => setSzene({ ...szene, typ }),
          'Format'
        )}
        <Text style={styles.klein}>Bestimmt, welche Eckpunkte der Ausrichtung gelten.</Text>
        <Text style={styles.text}>Bild am Beamer</Text>
        {wahl(
          [{ key: '', label: 'Wie Film' }, ...BILDPROFILE.map((p) => ({ key: p.key as string, label: p.label }))],
          szene.bild as string,
          (bild) => setSzene({ ...szene, bild: bild as Bildprofil | '' }),
          'Bildprofil'
        )}
        <Text style={styles.text}>Raumlicht</Text>
        <View style={styles.chips}>
          <Pressable
            onPress={() => setSzene({ ...szene, licht: null })}
            accessibilityRole="radio"
            accessibilityState={{ selected: !szene.licht }}
            style={[styles.chip, !szene.licht && styles.chipAn]}
          >
            <Text style={[styles.chipText, !szene.licht && styles.chipTextAn]}>Nicht ändern</Text>
          </Pressable>
          {LICHTFARBEN.map((wahlFarbe) => {
            const an = szene.licht?.farbe === wahlFarbe.farbe;
            return (
              <Pressable
                key={wahlFarbe.farbe}
                onPress={() => setSzene({ ...szene, licht: { farbe: wahlFarbe.farbe, helligkeit: 25 } })}
                accessibilityRole="radio"
                accessibilityState={{ selected: an }}
                accessibilityLabel={`Raumlicht ${wahlFarbe.name}`}
                style={[styles.chip, styles.zeile, { gap: 6 }, an && styles.chipAn]}
              >
                <View style={[styles.punkt, { width: 12, height: 12, borderRadius: 6, backgroundColor: wahlFarbe.farbe }]} />
                <Text style={[styles.chipText, an && styles.chipTextAn]}>{wahlFarbe.name}</Text>
              </Pressable>
            );
          })}
        </View>
      </Card>

      {/* Auch hier, nicht nur oben: Der Knopf steht am Ende einer langen
          Seite, und eine Meldung am Anfang sieht dort niemand. */}
      {meldungJetzt ? (
        <Text style={styles.fehler} accessibilityLiveRegion="assertive">
          {meldungJetzt}
        </Text>
      ) : null}
      <Pressable
        onPress={() => void speichern()}
        disabled={laeuft || laedt}
        accessibilityRole="button"
        accessibilityLabel={szene.id ? 'Änderungen speichern' : 'Szene speichern'}
        style={({ pressed }) => [styles.knopf, styles.knopfHaupt, (pressed || laeuft || laedt) && { opacity: 0.7 }]}
      >
        <Text style={[styles.knopfText, styles.knopfTextHaupt]}>
          {laedt && ziel?.speichern ? 'Lädt, dann wird gespeichert …' : szene.id ? 'Änderungen speichern' : 'Szene speichern'}
        </Text>
      </Pressable>
      {szene.id ? (
        <Pressable
          onPress={() => void entfernen(szene.id)}
          accessibilityRole="button"
          accessibilityLabel={loeschen === szene.id ? 'Wirklich löschen' : `${szene.name} löschen`}
          style={({ pressed }) => [styles.knopf, styles.knopfGefahr, pressed && { opacity: 0.7 }]}
        >
          <Ionicons name="trash-outline" size={18} color={colors.danger} />
          <Text style={[styles.knopfText, styles.knopfTextGefahr]}>
            {loeschen === szene.id ? 'Wirklich löschen?' : 'Szene löschen'}
          </Text>
        </Pressable>
      ) : null}

      {sicht.eigene.length > 0 ? (
        <>
          <Text style={styles.gruppe}>Gespeicherte Szenen · antippen zum Ändern</Text>
          <Card style={styles.karte}>
            {sicht.eigene.map((eigene) => (
              <View key={eigene.id} style={styles.zwischen}>
                <Pressable
                  onPress={() => setSzene(eigene)}
                  accessibilityRole="button"
                  accessibilityLabel={`${eigene.name} ändern`}
                  style={{ flex: 1 }}
                >
                  <Text style={styles.text}>{eigene.name}</Text>
                  <Text style={styles.klein}>
                    {eigene.hintergrund.art === 'szene' ? 'Landschaft' : eigene.hintergrund.art === 'bild' ? 'Bild' : 'Video'}
                    {eigene.partikel !== 'kein' ? ` · ${PARTIKEL.find((p) => p.key === eigene.partikel)?.label}` : ''}
                    {eigene.rahmen !== 'kein' ? ` · ${RAHMEN.find((r) => r.key === eigene.rahmen)?.label}` : ''}
                  </Text>
                </Pressable>
                <Pressable
                  onPress={() => entfernen(eigene.id)}
                  accessibilityRole="button"
                  accessibilityLabel={loeschen === eigene.id ? 'Wirklich löschen' : `${eigene.name} löschen`}
                  hitSlop={12}
                >
                  {loeschen === eigene.id ? (
                    <Text style={styles.fehler}>Wirklich?</Text>
                  ) : (
                    <Ionicons name="trash-outline" size={20} color={colors.danger} />
                  )}
                </Pressable>
              </View>
            ))}
          </Card>
        </>
      ) : null}
    </View>
  );
}
