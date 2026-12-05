import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import React, { useMemo, useState } from 'react';
import { Linking, Platform, Pressable, ScrollView, Switch, Text, View } from 'react-native';

import { hubClient } from '../api/client';
import { Entity, HubSettings, User } from '../api/types';
import { BeamerVorschau } from '../components/BeamerVorschau';
import { Card } from '../components/Card';
import { Schieber } from '../components/Schieber';
import { useBeamer } from '../hooks/useBeamer';
import { useTakt } from '../hooks/useTakt';
import {
  Aufnahme,
  BeamerZustand,
  anzeigeAuskunft,
  EigeneSzene,
  EIGEN_PREFIX,
  KATEGORIEN,
  Kategorie,
  ausEigener,
  Szene,
  TONSPUREN,
  Tonspur,
  medienAdresse,
  mitAufnahme,
  reglerWerte,
  schlafText,
  startAuftrag,
  szenenIn,
  weckQuellen,
  tonFuer,
} from '../lib/beamer';
import { useColors, useTyp } from '../theme';
import { BeamerAufnahme } from './beamer/aufnahme';
import { BeamerBaukasten } from './beamer/baukasten';
import { BeamerEinstellungen } from './beamer/einstellungen';
import { mediumHochladen } from './beamer/hochladen';
import { BeamerKalibrierung } from './beamer/kalibrierung';
import { makeStyles } from './beamer/stil';

/**
 * Der Reiter «Beamer» (Punkt 749 der Werkbank): Szenen für die Wand.
 *
 * Oben wählt man, was laufen soll - Kaminfeuer, Schlossfenster, Aquarium -,
 * darunter stehen die Regler dieser Szene und die beiden Knöpfe, auf die
 * es ankommt: **«Auf XGIMI starten»** und **«Film-Modus»**. Der zweite
 * ist immer da, solange etwas läuft: Wer einen Film schauen will, soll
 * nicht suchen müssen, wie man das Aquarium wieder loswird.
 *
 * Die Regler wirken sofort - auf die Vorschau hier und, wenn die Szene
 * läuft, auf die Wand. Gerechnet und gehalten wird der Zustand im Hub
 * (`core/beamerdienst.py`); gezeichnet wird in `src/beamer`.
 */
type Ansicht = 'haupt' | 'ausrichten' | 'baukasten' | 'einstellungen';

export function BeamerScreen({
  settings,
  entities,
  user,
  version,
}: {
  settings: HubSettings;
  entities: Entity[];
  user: User | null;
  /** Die Version des Zustands, wie der Hub sie zuletzt meldete. */
  version: number;
}) {
  const colors = useColors();
  const typ = useTyp();
  const styles = useMemo(() => makeStyles(colors, typ), [colors, typ]);
  const client = useMemo(
    () => hubClient(settings.url, settings.token),
    [settings.url, settings.token]
  );
  const beamer = useBeamer(client, version);
  const { sicht, fehler, beschaeftigt, tun, aendern } = beamer;
  const darfEinrichten = (user?.capabilities ?? []).includes('edit_config');

  const [ansicht, setAnsicht] = useState<Ansicht>('haupt');
  // Welche eigene Szene der Baukasten öffnet - null: eine neue.
  const [bearbeiten, setBearbeiten] = useState<EigeneSzene | null>(null);
  const [loeschFrage, setLoeschFrage] = useState(false);
  const [kategorie, setKategorie] = useState<Kategorie | 'alle'>('alle');
  const [gewaehlt, setGewaehlt] = useState<string | null>(null);
  // Was an den Reglern einer Szene steht, bevor sie läuft.
  const [vorab, setVorab] = useState<Record<string, Record<string, number>>>({});
  const [rahmenWahl, setRahmenWahl] = useState<Record<string, boolean>>({});
  // Die Tonmischung ebenso: Solange nichts läuft, gehört sie zur gewählten
  // Szene und nicht zur letzten, die lief - sonst stand beim Aquarium noch
  // das Kaminfeuer von gestern auf 80 %.
  const [tonVorab, setTonVorab] = useState<Record<string, Partial<Record<Tonspur, number>>>>({});
  const [lampenOffen, setLampenOffen] = useState(false);
  // Punkt 758: Die Hauptseite ist die Fernbedienung. Was man an einer
  // Szene einstellt, was man fein justiert und was man einmal
  // einrichtet, steht je hinter einem Griff.
  const [detailOffen, setDetailOffen] = useState(false);
  const [feinOffen, setFeinOffen] = useState(false);
  const [einrichtenOffen, setEinrichtenOffen] = useState(false);
  const [jetzt, setJetzt] = useState(() => Date.now() / 1000);
  useTakt(() => setJetzt(Date.now() / 1000), sicht?.zustand.schlaf ? 1000 : null);

  if (!sicht) {
    return (
      <View style={styles.stapel}>
        <Text style={styles.titel}>Beamer</Text>
        {fehler ? <Text style={styles.fehler}>{fehler}</Text> : <Text style={styles.gruppe}>Lade …</Text>}
      </View>
    );
  }

  const zustand = sicht.zustand;
  const karten = szenenIn(kategorie, sicht.eigene);
  const alle = szenenIn('alle', sicht.eigene);
  const szene: Szene | null =
    alle.find((s) => s.id === (gewaehlt ?? (zustand.aktiv ? zustand.szene : ''))) ??
    alle.find((s) => s.id === zustand.szene) ??
    karten[0] ??
    null;
  const laeuft = !!szene && zustand.aktiv && zustand.szene === szene.id;
  const gebaut = szene?.id.startsWith(EIGEN_PREFIX)
    ? (sicht.eigene.find((e) => `${EIGEN_PREFIX}${e.id}` === szene.id) ?? null)
    : null;
  // Die echte Aufnahme einer eingebauten Szene: Für Hub und Anzeige ist
  // das eine Szene mit Video als Hintergrund - derselbe Weg wie im Baukasten.
  const eingebaut = !!szene && !szene.id.startsWith(EIGEN_PREFIX);
  const aufnahme: Aufnahme | null = eingebaut ? (sicht.einstellungen.aufnahmen?.[szene.id] ?? null) : null;
  const eigene = gebaut ?? (szene && aufnahme ? mitAufnahme(szene, aufnahme) : null);
  const werte = szene
    ? reglerWerte(szene, laeuft ? zustand.parameter : vorab[szene.id])
    : {};
  const rahmenAn = szene
    ? laeuft
      ? zustand.rahmen
      : // Über einem echten Video ist der Rahmen gezeichnet - das fällt
        // auf. Darum ist er dort erst einmal aus und bleibt wählbar.
        (rahmenWahl[szene.id] ?? (aufnahme ? false : szene.rahmenAn))
    : false;

  const ton: Record<Tonspur | 'laut', number> =
    szene && !laeuft
      ? {
          // Bringt die Aufnahme ihren Ton mit, schweigen die gemachten
          // Spuren - ein echtes Feuer und ein gerauschtes zugleich klingen
          // nach zwei Feuern.
          ...tonFuer(aufnahme?.ton ? { ton: {} } : szene, zustand.ton.laut),
          ...tonVorab[szene.id],
        }
      : zustand.ton;
  const tonStellen = (spur: Tonspur, wert: number) => {
    if (!szene || laeuft) aendern({ ton: { [spur]: wert } });
    else setTonVorab((alt) => ({ ...alt, [szene.id]: { ...alt[szene.id], [spur]: wert } }));
  };

  const medium = (wert: string) =>
    // Die Vorschau lädt Medien mit dem Zugang der Person, nicht mit dem
    // Schlüssel der Anzeige - den kennt der Reiter nur als Teil der Adresse.
    medienAdresse(wert, settings.url, (sicht.adresse ?? '').split('#key=')[1] ?? '');

  const auskunft = anzeigeAuskunft(sicht.anzeige_stand);
  // Läuft die Szene mit einem Video an der Wand, spielt die Vorschau es
  // nicht ein zweites Mal: Zwei Ströme desselben 4K-Videos teilen sich die
  // Leitung, und der am Beamer stockt.
  const vorschauRuht = laeuft && eigene?.hintergrund.art === 'video';
  const vorschau: BeamerZustand | null = szene
    ? {
        ...zustand,
        aktiv: true,
        szene: szene.id,
        typ: szene.typ,
        parameter: werte,
        rahmen: rahmenAn,
        eigene,
        kalibrieren: false,
        ausblenden: null,
        // In der Vorschau zählt das Bild, nicht die Helligkeit der Wand.
        helligkeit: 1,
        jetzt: Date.now() / 1000,
      }
    : null;

  const reglerStellen = (name: string, wert: number) => {
    if (!szene) return;
    if (laeuft) aendern({ parameter: { [name]: wert } });
    else setVorab((alt) => ({ ...alt, [szene.id]: { ...reglerWerte(szene, alt[szene.id]), [name]: wert } }));
  };

  const starten = () => {
    if (!szene) return;
    tun(
      'post',
      '/api/beamer/start',
      startAuftrag(szene, werte, eigene, { rahmen: rahmenAn, ton })
    );
  };

  /**
   * Eine Szene mit einem Tipp starten (Punkt 758).
   *
   * Vorher wählte der Tipp sie nur aus; gestartet wurde mit einem Knopf
   * weiter unten, hinter Vorschau, Reglern und der Verwaltung der
   * Aufnahmen. Hier gilt, was für diese Szene zuletzt eingestellt war -
   * dieselbe Rechnung wie für die gewählte Szene oben, nur für eine
   * beliebige.
   */
  const startFuer = (ziel: Szene) => {
    const eigen = ziel.id.startsWith(EIGEN_PREFIX);
    const bau = eigen ? (sicht.eigene.find((e) => `${EIGEN_PREFIX}${e.id}` === ziel.id) ?? null) : null;
    const film = eigen ? null : (sicht.einstellungen.aufnahmen?.[ziel.id] ?? null);
    tun(
      'post',
      '/api/beamer/start',
      startAuftrag(ziel, reglerWerte(ziel, vorab[ziel.id]), bau ?? (film ? mitAufnahme(ziel, film) : null), {
        rahmen: rahmenWahl[ziel.id] ?? (film ? false : ziel.rahmenAn),
        ton: { ...tonFuer(film?.ton ? { ton: {} } : ziel, zustand.ton.laut), ...tonVorab[ziel.id] },
      })
    );
  };

  /** Der Szene eine Aufnahme geben oder nehmen - und läuft sie gerade,
   *  gleich neu starten: Sonst stünde an der Wand noch die alte Fassung,
   *  und der Startknopf ist bei einer laufenden Szene gesperrt. */
  const aufnahmeSetzen = async (neu: Aufnahme | null) => {
    if (!szene) return;
    const pfad = `/api/beamer/aufnahmen/${szene.id}`;
    const gut = neu ? await tun('put', pfad, neu) : await tun('del', pfad);
    if (!gut || !laeuft) return;
    await tun(
      'post',
      '/api/beamer/start',
      startAuftrag(szene, werte, neu ? mitAufnahme(szene, neu) : null, { rahmen: rahmenAn, ton: zustand.ton })
    );
  };

  if (ansicht === 'ausrichten') {
    return (
      <BeamerKalibrierung
        sicht={sicht}
        aendern={aendern}
        eckenSetzen={beamer.eckenSetzen}
        start={szene?.typ ?? zustand.typ}
        onFertig={() => setAnsicht('haupt')}
        styles={styles}
        colors={colors}
      />
    );
  }
  if (ansicht === 'baukasten') {
    return (
      <BeamerBaukasten
        // Mit Schlüssel: Sonst behielte der Baukasten beim zweiten Öffnen
        // die Eingaben der Szene davor.
        key={bearbeiten?.id ?? 'neu'}
        sicht={sicht}
        client={client}
        start={bearbeiten}
        onGeaendert={() => void beamer.laden()}
        hubFehler={fehler}
        onGespeichert={(neu) => {
          // Läuft genau diese Szene, bekommt die Wand die neue Fassung -
          // die Anzeige zeigt sonst weiter die Kopie vom Start.
          if (!zustand.aktiv || zustand.szene !== `${EIGEN_PREFIX}${neu.id}`) return;
          void tun(
            'post',
            '/api/beamer/start',
            startAuftrag(ausEigener(neu), zustand.parameter, neu, { rahmen: zustand.rahmen, ton: zustand.ton })
          );
        }}
        onLaden={(adresse, minuten) => tun('post', '/api/beamer/medien/laden', { adresse, minuten })}
        onLadenAbbrechen={() => void tun('del', '/api/beamer/medien/laden')}
        onFertig={() => {
          setBearbeiten(null);
          setAnsicht('haupt');
        }}
        styles={styles}
        colors={colors}
      />
    );
  }
  if (ansicht === 'einstellungen') {
    return (
      <BeamerEinstellungen
        sicht={sicht}
        client={client}
        hubAdresse={settings.url}
        quellen={weckQuellen(entities)}
        onGeaendert={beamer.laden}
        onFertig={() => setAnsicht('haupt')}
        styles={styles}
        colors={colors}
      />
    );
  }

  const lagenFarbe =
    sicht.geraet.lage === 'fehler'
      ? colors.danger
      : sicht.geraet.lage === 'bereit'
        ? colors.on
        : sicht.geraet.lage === 'verbinde'
          ? colors.warn
          : colors.off;
  const lampen = entities.filter(
    (entity) => entity.kind === 'light' && entity.commands.includes('set_color')
  );
  const laufende = zustand.aktiv ? alle.find((s) => s.id === zustand.szene) : null;

  return (
    <View style={styles.stapel}>
      <View style={styles.kopf}>
        <Text style={styles.titel}>Beamer</Text>
        {darfEinrichten ? (
          <Pressable
            onPress={() => setAnsicht('einstellungen')}
            accessibilityRole="button"
            accessibilityLabel="Beamer einrichten"
            hitSlop={12}
          >
            <Ionicons name="options-outline" size={24} color={colors.onGradient} />
          </Pressable>
        ) : null}
      </View>
      {fehler ? <Text style={styles.fehler}>{fehler}</Text> : null}

      {/* Was gerade ist - und der Weg zurück, bevor man danach sucht. */}
      <Card style={styles.karte}>
        <View style={styles.zeile}>
          <View style={[styles.punkt, { backgroundColor: zustand.aktiv ? lagenFarbe : colors.off }]} />
          <View style={{ flex: 1 }}>
            <Text style={styles.kartenTitel}>
              {zustand.aktiv ? `Läuft: ${laufende?.name ?? zustand.szene}` : 'Film-Modus'}
            </Text>
            <Text style={styles.leise}>
              {sicht.geraet.text ||
                (zustand.aktiv
                  ? sicht.eingerichtet
                    ? 'Die Szene ist gesetzt.'
                    : 'Die Szene läuft in jeder offenen Anzeige.'
                  : 'Der Beamer zeigt, was er sonst zeigt.')}
              {zustand.aktiv ? ` · ${sicht.anzeigen} Anzeige${sicht.anzeigen === 1 ? '' : 'n'} verbunden` : ''}
            </Text>
          </View>
        </View>
        {sicht.reset_offen ? (
          <Text style={[styles.leise, { color: colors.warnInk }]}>
            Die Film-Werte stehen noch aus: Der Beamer war nicht erreichbar. Der Hub holt es nach,
            sobald er antwortet.
          </Text>
        ) : null}
        {zustand.aktiv && sicht.anzeige_fehler ? (
          // Die Anzeige am Beamer meldet es selbst: Vorher stand hier
          // «Läuft», während die Wand schwarz blieb.
          <Text style={styles.fehler} accessibilityLiveRegion="polite">
            Der Beamer spielt das Video nicht: {sicht.anzeige_fehler}
          </Text>
        ) : null}
        {zustand.aktiv && auskunft ? (
          // Gemessen von der Anzeige selbst: was sie wirklich zeigt, und
          // was zu tun ist, wenn es schlecht aussieht oder stockt.
          <View style={{ gap: 4 }}>
            <Text style={styles.klein}>{auskunft.zeile}</Text>
            {auskunft.hinweise.map((hinweis) => (
              <Text key={hinweis} style={[styles.leise, { color: colors.warnInk }]}>
                {hinweis}
              </Text>
            ))}
          </View>
        ) : null}
        {!sicht.eingerichtet ? (
          <Text style={styles.leise}>
            Noch kein Beamer eingerichtet - die Szenen laufen trotzdem in jedem Browser, der die
            Anzeige öffnet.{darfEinrichten ? ' Oben rechts die Adresse des XGIMI eintragen.' : ''}
          </Text>
        ) : null}
        {zustand.aktiv ? (
          <>
            <View style={styles.trenner} />
            <View>
          <View style={styles.reglerKopf}>
            <Text style={styles.text}>Lautstärke</Text>
            <Text style={styles.reglerWert}>{Math.round(zustand.ton.laut * 100)} %</Text>
          </View>
          <Schieber label="Lautstärke" wert={zustand.ton.laut} onAendern={(wert) => aendern({ ton: { laut: wert } })} />
        </View>
            <View style={styles.zwischen}>
              <Text style={styles.text}>Sleep-Timer</Text>
              <View style={styles.chips}>
          <Pressable
            onPress={() => tun('post', '/api/beamer/schlaf', { minuten: null })}
            accessibilityRole="radio"
            accessibilityState={{ selected: !zustand.schlaf }}
            style={[styles.chip, !zustand.schlaf && styles.chipAn]}
          >
            <Text style={[styles.chipText, !zustand.schlaf && styles.chipTextAn]}>Aus</Text>
          </Pressable>
          {[30, 60, 90].map((minuten) => {
            const an = zustand.schlaf?.minuten === minuten;
            return (
              <Pressable
                key={minuten}
                onPress={() => tun('post', '/api/beamer/schlaf', { minuten })}
                disabled={!zustand.aktiv}
                accessibilityRole="radio"
                accessibilityState={{ selected: an, disabled: !zustand.aktiv }}
                style={[styles.chip, an && styles.chipAn, !zustand.aktiv && { opacity: 0.45 }]}
              >
                <Text style={[styles.chipText, an && styles.chipTextAn]}>{minuten} min</Text>
              </Pressable>
            );
          })}
        </View>
            </View>
            {zustand.schlaf ? (
              <Text style={styles.leise}>
                {schlafText(zustand.schlaf.bis, jetzt)} - dann blenden Bild und Ton aus, und der Beamer geht
                auf «Film».
              </Text>
            ) : null}
            {laufende ? (
              <Pressable
                onPress={() => {
                  setGewaehlt(laufende.id);
                  setDetailOffen(!detailOffen);
                }}
                accessibilityRole="button"
                accessibilityState={{ expanded: detailOffen }}
                style={styles.zwischen}
              >
                <Text style={styles.text}>Szene anpassen</Text>
                <Ionicons name={detailOffen ? 'chevron-up' : 'chevron-down'} size={20} color={colors.inkSoft} />
              </Pressable>
            ) : null}
          </>
        ) : (
          <Text style={styles.klein}>Eine Szene antippen startet sie.</Text>
        )}
        {zustand.aktiv || sicht.reset_offen ? (
          <Pressable
            onPress={() => tun('post', '/api/beamer/reset')}
            disabled={beschaeftigt}
            accessibilityRole="button"
            accessibilityLabel="Film-Modus: Szene beenden und Beamer zurückstellen"
            style={({ pressed }) => [styles.knopf, styles.knopfGefahr, pressed && { opacity: 0.7 }]}
          >
            <Ionicons name="film-outline" size={20} color={colors.danger} />
            <Text style={[styles.knopfText, styles.knopfTextGefahr]}>Film-Modus (Reset)</Text>
          </Pressable>
        ) : null}
      </Card>

      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.chipLeiste}>
        {KATEGORIEN.filter((k) => k.key !== 'eigene' || sicht.eigene.length > 0).map((k) => (
          <Pressable
            key={k.key}
            onPress={() => setKategorie(k.key)}
            accessibilityRole="radio"
            accessibilityState={{ selected: kategorie === k.key }}
            style={[styles.chip, styles.chipFrei, kategorie === k.key && styles.chipAn]}
          >
            <Text style={[styles.chipText, kategorie === k.key && styles.chipTextAn]}>{k.label}</Text>
          </Pressable>
        ))}
      </ScrollView>

      <View style={styles.raster}>
        {karten.map((karte) => {
          const an = zustand.aktiv && zustand.szene === karte.id;
          return (
            <Pressable
              key={karte.id}
              // Ein Tipp startet (Punkt 758). Läuft die Szene schon, öffnet
              // er, was man an ihr einstellt - ein zweiter Start wäre
              // derselbe Befehl noch einmal.
              onPress={() => {
                setGewaehlt(karte.id);
                setLoeschFrage(false);
                if (an) setDetailOffen(true);
                else if (!beschaeftigt) startFuer(karte);
              }}
              onLongPress={() => {
                setGewaehlt(karte.id);
                setLoeschFrage(false);
                setDetailOffen(true);
              }}
              accessibilityRole="button"
              accessibilityState={{ selected: an }}
              accessibilityLabel={an ? `${karte.name} läuft - anpassen` : `${karte.name} starten: ${karte.kurz}`}
              style={({ pressed }) => [
                styles.szene,
                szene?.id === karte.id && styles.szeneGewaehlt,
                pressed && { opacity: 0.85 },
              ]}
            >
              <LinearGradient colors={karte.farben} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={styles.szeneInnen}>
                <View style={styles.zwischen}>
                  <Ionicons
                    name={karte.icon as keyof typeof Ionicons.glyphMap}
                    size={26}
                    color="rgba(255,255,255,0.92)"
                  />
                  {an ? (
                    <View style={styles.marke}>
                      <View style={[styles.punkt, { backgroundColor: colors.on }]} />
                      <Text style={styles.markeText}>läuft</Text>
                    </View>
                  ) : sicht.einstellungen.aufnahmen?.[karte.id] ? (
                    // Diese Szene zeigt eine echte Aufnahme statt der gezeichneten.
                    <View style={styles.marke}>
                      <Ionicons name="film-outline" size={12} color="#FFFFFF" />
                      <Text style={styles.markeText}>gefilmt</Text>
                    </View>
                  ) : null}
                  {/* Einstellen, ohne zu starten: Regler, Rahmen, echte
                      Aufnahme, bei eigenen Szenen Bearbeiten und Löschen. */}
                  <Pressable
                    onPress={() => {
                      setGewaehlt(karte.id);
                      setLoeschFrage(false);
                      setDetailOffen(true);
                    }}
                    accessibilityRole="button"
                    accessibilityLabel={`${karte.name} anpassen`}
                    hitSlop={10}
                    style={{ marginLeft: 'auto' }}
                  >
                    <Ionicons name="options-outline" size={20} color="rgba(255,255,255,0.92)" />
                  </Pressable>
                </View>
                <View>
                  <Text style={styles.szeneName} numberOfLines={2}>
                    {karte.name}
                  </Text>
                  <Text style={styles.szeneKurz} numberOfLines={2}>
                    {karte.kurz}
                  </Text>
                </View>
              </LinearGradient>
            </Pressable>
          );
        })}
        <Pressable
          onPress={() => {
            setBearbeiten(null);
            setAnsicht('baukasten');
          }}
          accessibilityRole="button"
          accessibilityLabel="Eigene Szene bauen"
          style={({ pressed }) => [
            styles.szene,
            { borderColor: colors.surfaceBorder, borderStyle: 'dashed' },
            pressed && { opacity: 0.7 },
          ]}
        >
          <View style={[styles.szeneInnen, { alignItems: 'center', justifyContent: 'center' }]}>
            <Ionicons name="add" size={30} color={colors.onGradient} />
            <Text style={[styles.szeneName, { color: colors.onGradient }]}>Eigene Szene</Text>
          </View>
        </Pressable>
      </View>

      {szene && vorschau && detailOffen ? (
        <Card style={styles.karte}>
          {vorschauRuht ? (
            <LinearGradient
              colors={szene.farben}
              start={{ x: 0, y: 0 }}
              end={{ x: 1, y: 1 }}
              style={{ borderRadius: 18, padding: 18, alignItems: 'center', gap: 6 }}
            >
              <Ionicons name="film-outline" size={26} color="rgba(255,255,255,0.92)" />
              <Text style={styles.szeneName}>Läuft am Beamer</Text>
              <Text style={[styles.szeneKurz, { textAlign: 'center' }]}>
                Die Vorschau ruht, damit sie dem Beamer keine Leitung wegnimmt.
              </Text>
            </LinearGradient>
          ) : (
            <BeamerVorschau zustand={vorschau} medium={medium} farben={szene.farben} icon={szene.icon} />
          )}
          <View style={styles.zwischen}>
            <View style={{ flex: 1 }}>
              <Text style={styles.kartenTitel}>{szene.name}</Text>
              <Text style={styles.leise}>{szene.kurz}</Text>
            </View>
            <Pressable
              onPress={() => setDetailOffen(false)}
              accessibilityRole="button"
              accessibilityLabel="Anpassen schliessen"
              hitSlop={10}
            >
              <Ionicons name="close" size={22} color={colors.inkSoft} />
            </Pressable>
          </View>
          <Pressable
            onPress={starten}
            disabled={beschaeftigt || laeuft}
            accessibilityRole="button"
            accessibilityLabel={`${szene.name} auf dem XGIMI starten`}
            style={({ pressed }) => [
              styles.knopf,
              styles.knopfHaupt,
              (pressed || beschaeftigt) && { opacity: 0.75 },
              laeuft && { opacity: 0.5 },
            ]}
          >
            <Ionicons name={laeuft ? 'checkmark-circle' : 'play'} size={22} color={colors.onAccent} />
            <Text style={[styles.knopfText, styles.knopfTextHaupt]}>
              {laeuft ? 'Läuft auf dem XGIMI' : zustand.aktiv ? 'Auf diese Szene wechseln' : 'Auf XGIMI starten'}
            </Text>
          </Pressable>
          {(aufnahme ? [] : szene.regler).map((regler) => (
            <View key={regler.key}>
              <View style={styles.reglerKopf}>
                <Text style={styles.text}>{regler.label}</Text>
                <Text style={styles.reglerWert}>{Math.round((werte[regler.key] ?? 0) * 100)} %</Text>
              </View>
              <Schieber
                label={regler.label}
                wert={werte[regler.key] ?? regler.standard}
                onAendern={(wert) => reglerStellen(regler.key, wert)}
              />
            </View>
          ))}
          {szene.rahmen !== 'kein' ? (
            <View style={styles.zwischen}>
              <View style={{ flex: 1 }}>
                <Text style={styles.text}>Rahmen im Vordergrund</Text>
                <Text style={styles.klein}>
                  Aus: die Szene füllt die ganze Wand, ohne Fenster oder Einfassung.
                </Text>
              </View>
              <Switch
                value={rahmenAn}
                onValueChange={(an) =>
                  laeuft ? aendern({ rahmen: an }) : setRahmenWahl((alt) => ({ ...alt, [szene.id]: an }))
                }
                accessibilityLabel="Rahmen im Vordergrund"
                trackColor={{ false: colors.surfaceBorder, true: colors.accent }}
              />
            </View>
          ) : null}
          {gebaut ? (
            // Ändern und Löschen stehen an der Szene selbst. Vorher führte
            // der Weg nur über eine Liste ganz unten im Baukasten - und
            // wer eine Adresse korrigieren wollte, fand ihn nicht.
            <View style={styles.zeile}>
              <Pressable
                onPress={() => {
                  setBearbeiten(gebaut);
                  setLoeschFrage(false);
                  setAnsicht('baukasten');
                }}
                accessibilityRole="button"
                accessibilityLabel={`${gebaut.name} bearbeiten`}
                style={({ pressed }) => [styles.knopf, { flex: 1 }, pressed && { opacity: 0.6 }]}
              >
                <Ionicons name="create-outline" size={18} color={colors.ink} />
                <Text style={styles.knopfText}>Bearbeiten</Text>
              </Pressable>
              <Pressable
                onPress={() => {
                  if (!loeschFrage) {
                    setLoeschFrage(true);
                    return;
                  }
                  setLoeschFrage(false);
                  setGewaehlt(null);
                  void client
                    .del(`/api/beamer/szenen/${encodeURIComponent(gebaut.id)}`, { still: true })
                    .then(beamer.laden)
                    .catch((err: unknown) =>
                      beamer.setFehler(err instanceof Error ? err.message : 'Das hat nicht geklappt.')
                    );
                }}
                accessibilityRole="button"
                accessibilityLabel={loeschFrage ? 'Wirklich löschen' : `${gebaut.name} löschen`}
                style={({ pressed }) => [styles.knopf, styles.knopfGefahr, { flex: 1 }, pressed && { opacity: 0.6 }]}
              >
                <Ionicons name="trash-outline" size={18} color={colors.danger} />
                <Text style={[styles.knopfText, styles.knopfTextGefahr]}>
                  {loeschFrage ? 'Wirklich löschen?' : 'Löschen'}
                </Text>
              </Pressable>
            </View>
          ) : null}
          {eingebaut ? (
            <BeamerAufnahme
              szene={szene}
              sicht={sicht}
              aufnahme={aufnahme}
              beschaeftigt={beschaeftigt}
              fehler={fehler}
              styles={styles}
              colors={colors}
              onSetzen={(neu) => void aufnahmeSetzen(neu)}
              onLaden={(adresse, minuten) => tun('post', '/api/beamer/medien/laden', { adresse, minuten })}
              onAbbrechen={() => void tun('del', '/api/beamer/medien/laden')}
              onLoeschen={(datei) => void client.del(`/api/beamer/medien/${datei}`, { still: true }).then(beamer.laden)}
              onHochladen={async () => {
                try {
                  const abgelegt = await mediumHochladen(client);
                  if (abgelegt) await aufnahmeSetzen({ wert: `medien:${abgelegt.datei}`, ton: aufnahme?.ton ?? false });
                } catch (err) {
                  beamer.setFehler(err instanceof Error ? err.message : 'Das Hochladen hat nicht geklappt.');
                }
              }}
            />
          ) : null}
        </Card>
      ) : null}

      {/* Bild und Ton (Punkt 758): oben, was man abends anfasst -
          Helligkeit, und die Lautstärke, solange nichts läuft (läuft
          etwas, steht sie oben bei Stopp und Timer). Schwarzwert und
          die fünf Tonspuren stellt man einmal ein; sie stehen dahinter. */}
      <Text style={styles.gruppe}>Bild und Ton</Text>
      <Card style={styles.karte}>
        <View>
          <View style={styles.reglerKopf}>
            <Text style={styles.text}>Helligkeit</Text>
            <Text style={styles.reglerWert}>{Math.round(zustand.helligkeit * 100)} %</Text>
          </View>
          <Schieber label="Helligkeit" wert={zustand.helligkeit} onAendern={(wert) => aendern({ helligkeit: Math.max(0.05, wert) })} />
        </View>
        {zustand.aktiv ? null : (
        <View>
          <View style={styles.reglerKopf}>
            <Text style={styles.text}>Lautstärke</Text>
            <Text style={styles.reglerWert}>{Math.round(zustand.ton.laut * 100)} %</Text>
          </View>
          <Schieber label="Lautstärke" wert={zustand.ton.laut} onAendern={(wert) => aendern({ ton: { laut: wert } })} />
        </View>
        )}
        <View style={styles.trenner} />
        <Pressable
          onPress={() => setFeinOffen(!feinOffen)}
          accessibilityRole="button"
          accessibilityState={{ expanded: feinOffen }}
          style={styles.zwischen}
        >
          <View style={{ flex: 1 }}>
            <Text style={styles.text}>Feineinstellung</Text>
            <Text style={styles.klein}>Schwarzwert und die Mischung der Geräusche.</Text>
          </View>
          <Ionicons name={feinOffen ? 'chevron-up' : 'chevron-down'} size={20} color={colors.inkSoft} />
        </Pressable>
        {feinOffen ? (
          <>
        <View>
          <View style={styles.reglerKopf}>
            <Text style={styles.text}>Schwarzwert</Text>
            <Text style={styles.reglerWert}>{Math.round(zustand.schwarzwert * 200)} %</Text>
          </View>
          <Schieber label="Schwarzwert" wert={zustand.schwarzwert * 2} onAendern={(wert) => aendern({ schwarzwert: wert / 2 })} />
          <Text style={styles.klein}>
            Hebt das Schwarz leicht an - gegen Flimmern in dunklen Szenen und für eine Wand, die
            nicht weiss ist.
          </Text>
        </View>
        {TONSPUREN.map((spur) => (
          <View key={spur.key}>
            <View style={styles.reglerKopf}>
              <View style={styles.zeile}>
                <Ionicons name={spur.icon as keyof typeof Ionicons.glyphMap} size={16} color={colors.inkSoft} />
                <Text style={styles.text}>{spur.label}</Text>
              </View>
              <Text style={styles.reglerWert}>{Math.round(ton[spur.key] * 100)} %</Text>
            </View>
            <Schieber
              label={spur.label}
              wert={ton[spur.key]}
              onAendern={(wert) => tonStellen(spur.key, wert)}
            />
          </View>
        ))}
        <Text style={styles.klein}>
          Der Ton kommt aus dem Beamer. Bleibt er stumm: einmal eine Taste der Fernbedienung
          drücken - Browser spielen erst nach einem Tastendruck.
        </Text>
          </>
        ) : null}
      </Card>

      <Text style={styles.gruppe}>Raumlicht</Text>
      <Card style={styles.karte}>
        <View style={styles.zwischen}>
          <View style={{ flex: 1 }}>
            <Text style={styles.text}>Licht an die Szene anpassen</Text>
            <Text style={styles.klein}>
              Warmes Orange beim Kamin, kühles Blau beim Aquarium. Danach steht das Licht wieder wie
              vorher.
            </Text>
          </View>
          <Switch
            value={sicht.einstellungen.licht_sync}
            onValueChange={(an) => {
              void tun('put', '/api/beamer/einstellungen', { licht_sync: an });
            }}
            accessibilityLabel="Licht an die Szene anpassen"
            trackColor={{ false: colors.surfaceBorder, true: colors.accent }}
          />
        </View>
        {/* Gemeldet: «Ich habe dies aktiviert, aber die Leuchten gehen
            nicht an.» Was fehlte, stand nur im Log des Hubs - jetzt hier. */}
        {sicht.licht_text ? (
          <Text style={[styles.klein, { color: colors.warnInk }]} accessibilityLiveRegion="polite">
            {sicht.licht_text}
          </Text>
        ) : null}
      </Card>

      {/* Was man einmal einrichtet, steht zuunterst und zugeklappt: das
          Bild an der Wand ausrichten, die Lampen fürs Raumlicht wählen,
          die Adresse der Anzeige. Es stand auf derselben Ebene wie der
          Sleep-Timer - fünfzig Bedienelemente, von denen man abends
          zehn braucht. */}
      <Pressable
        onPress={() => setEinrichtenOffen(!einrichtenOffen)}
        accessibilityRole="button"
        accessibilityState={{ expanded: einrichtenOffen }}
        accessibilityLabel="Einrichten"
        style={[styles.zwischen, { paddingVertical: 6 }]}
      >
        <Text style={[styles.gruppe, { flex: 1 }]}>Einrichten</Text>
        <Ionicons name={einrichtenOffen ? 'chevron-up' : 'chevron-down'} size={20} color={colors.onGradient} />
      </Pressable>
      {einrichtenOffen ? (
        <Card style={styles.karte}>
        <Pressable
          onPress={() => setAnsicht('ausrichten')}
          accessibilityRole="button"
          accessibilityLabel="Bild an der Wand ausrichten"
          style={styles.zwischen}
        >
          <View style={{ flex: 1 }}>
            <Text style={styles.text}>Bild ausrichten</Text>
            <Text style={styles.klein}>Vier Eckpunkte, getrennt für Fenster und ganze Wand.</Text>
          </View>
          <Ionicons name="chevron-forward" size={20} color={colors.inkSoft} />
        </Pressable>
          <View style={styles.trenner} />
        <Pressable
          onPress={() => setLampenOffen(!lampenOffen)}
          accessibilityRole="button"
          accessibilityState={{ expanded: lampenOffen }}
          style={styles.zwischen}
        >
          <Text style={styles.text}>
            {sicht.einstellungen.lichter.length === 0
              ? 'Keine Lampe gewählt'
              : `${sicht.einstellungen.lichter.length} Lampe${sicht.einstellungen.lichter.length === 1 ? '' : 'n'} gewählt`}
          </Text>
          <Ionicons name={lampenOffen ? 'chevron-up' : 'chevron-down'} size={20} color={colors.inkSoft} />
        </Pressable>
        {lampenOffen
          ? lampen.length === 0
            ? <Text style={styles.leise}>Der Hub kennt keine Lampe, die Farbe kann.</Text>
            : lampen.map((lampe) => {
                const dabei = sicht.einstellungen.lichter.includes(lampe.id);
                return (
                  <Pressable
                    key={lampe.id}
                    onPress={() =>
                      tun('put', '/api/beamer/einstellungen', {
                        lichter: dabei
                          ? sicht.einstellungen.lichter.filter((id) => id !== lampe.id)
                          : [...sicht.einstellungen.lichter, lampe.id],
                      })
                    }
                    accessibilityRole="checkbox"
                    accessibilityState={{ checked: dabei }}
                    style={styles.zeile}
                  >
                    <Ionicons
                      name={dabei ? 'checkbox' : 'square-outline'}
                      size={22}
                      color={dabei ? colors.accent : colors.inkSoft}
                    />
                    <Text style={[styles.text, { flex: 1 }]}>
                      {lampe.name}
                      {lampe.room ? <Text style={styles.leise}> · {lampe.room}</Text> : null}
                    </Text>
                  </Pressable>
                );
              })
          : null}
          {sicht.adresse ? (
            <>
              <View style={styles.trenner} />
          <Text style={styles.text}>Adresse der Anzeige</Text>
          <Text style={styles.klein} selectable>
            {sicht.adresse}
          </Text>
          <Text style={styles.klein}>
            Der Hub öffnet sie selbst auf dem Beamer. Von Hand geht es auch: in jedem Browser, auf
            jedem Bildschirm.
          </Text>
          {Platform.OS === 'web' ? (
            <Pressable
              onPress={() => Linking.openURL(sicht.adresse as string).catch(() => {})}
              accessibilityRole="link"
              style={({ pressed }) => [styles.knopf, pressed && { opacity: 0.7 }]}
            >
              <Ionicons name="open-outline" size={18} color={colors.ink} />
              <Text style={styles.knopfText}>In diesem Browser öffnen</Text>
            </Pressable>
          ) : null}
            </>
          ) : null}
          {darfEinrichten ? (
            <>
              <View style={styles.trenner} />
              <Pressable
                onPress={() => setAnsicht('einstellungen')}
                accessibilityRole="button"
                style={styles.zwischen}
              >
                <View style={{ flex: 1 }}>
                  <Text style={styles.text}>Verbindung zum Beamer</Text>
                  <Text style={styles.klein}>Adresse, Anzeige, PlayStation, Bildwerte.</Text>
                </View>
                <Ionicons name="chevron-forward" size={20} color={colors.inkSoft} />
              </Pressable>
            </>
          ) : null}
        </Card>
      ) : null}

    </View>
  );
}
