// Prüfstand für hub/homepilot/haus3d/wetter.js (Punkt 785): die reinen Rechnungen
// laufen aus der echten Datei, ohne Browser. Aufruf: node wetter_harness.mjs
// <wetter.js> <szene>; Ergebnis: eine Zeile JSON auf stdout.
//
// Was das nicht misst: Zeichnen, Layout, Safari - das steht im Bericht der Stufe
// (Messung im Chromium) und unter «Am Gerät zu prüfen» in docs/haus3d.md.

import { mkdtempSync, copyFileSync, rmSync, writeFileSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const [, , pfad, szene] = process.argv;

// Beim Laden darf nichts in Gang kommen: Wir zählen jeden Zeitgeber und jeden Hörer.
const gezaehlt = { timeout: 0, interval: 0, frame: 0, hoerer: 0 };
globalThis.setTimeout = (...a) => {
  gezaehlt.timeout += 1;
  return 1;
};
globalThis.setInterval = () => {
  gezaehlt.interval += 1;
  return 1;
};
globalThis.requestAnimationFrame = () => {
  gezaehlt.frame += 1;
  return 1;
};
globalThis.addEventListener = () => {
  gezaehlt.hoerer += 1;
};

async function lade() {
  return import(pathToFileURL(pfad).href);
}

const nah = (a, b, eps = 1e-6) => Math.abs(a - b) <= eps;

/** Eine kleine erfundene Etage: ein Rechteck. */
const rechteck = (x0, z0, x1, z1) => [[x0, z0], [x1, z0], [x1, z1], [x0, z1]];

/**
 * wetter.js mit einer Attrappe der Bühnenhilfe: gerade genug Dokument, um das
 * Fenster zu öffnen, zu schliessen und zu zählen, was es beim Hub anfragt.
 * `spur` ist die Fernbedienung der Attrappe: `antwort` (Antwort auf eine Anfrage,
 * Standard 503), `sichtbar`, `rechtecke` (Masse je Knoten für das Fenster),
 * `fenster` (die Hörer des Fensters des Browsers).
 */
async function mitAttrappe() {
  const dir = mkdtempSync(join(tmpdir(), 'wetter-fenster-'));
  copyFileSync(pfad, join(dir, 'wetter.js'));
  writeFileSync(
    join(dir, 'buehne.js'),
    `
    export const spur = {
      anfragen: 0, taktFn: null, knopfTipp: null, knopfAktiv: [], speicher: null, wurzeln: [], knopf: null,
      antwort: null, sichtbar: true, rechtecke: new Map(), fensterHoerer: [], gespeichert: [],
    };
    class K {
      constructor() { this.kinder = []; this.style = { cssText: '', display: '' }; this.attr = {}; this.parent = null; this.hoerer = {}; this.textContent = ''; }
      get parentNode() { return this.parent; }
      append(...k) { for (const x of k) { if (typeof x === 'string') continue; x.remove(); x.parent = this; this.kinder.push(x); } }
      replaceChildren(...k) { this.kinder = []; this.append(...k); }
      remove() { if (this.parent) { this.parent.kinder = this.parent.kinder.filter((x) => x !== this); this.parent = null; } }
      get isConnected() { let k = this; while (k.parent) k = k.parent; return k.wurzel === true; }
      setAttribute(n, w) { this.attr[n] = w; }
      getAttribute(n) { return this.attr[n] ?? null; }
      addEventListener(a, f) { (this.hoerer[a] ||= []).push(f); }
      focus() {}
      getBoundingClientRect() { return spur.rechtecke.get(this) || { width: 0, height: 0, top: 0, bottom: 0 }; }
    }
    globalThis.document = { createElement: () => new K() };
    globalThis.window = {
      addEventListener: (art, fn) => spur.fensterHoerer.push({ art, fn, an: true }),
      removeEventListener: (art, fn) => { const h = spur.fensterHoerer.find((x) => x.art === art && x.fn === fn && x.an); if (h) h.an = false; },
    };
    export const anmelden = () => { const wurzel = new K(); wurzel.wurzel = true; spur.wurzeln.push(wurzel); return { wurzel, neu() {}, abmelden() {} }; };
    export const dockKnopf = (id, w) => { spur.knopfTipp = w.beiTipp; spur.knopf = new K(); return { element: spur.knopf, aktiv: (an) => spur.knopfAktiv.push(an), entfernen() {} }; };
    export const takt = (n, ms, fn) => { spur.taktFn = fn; return { aendern() {}, abmelden() {} }; };
    export const lesen = () => spur.speicher;
    export const speichern = (k, w) => { spur.gespeichert.push(w); };
    export const sichtbar = () => spur.sichtbar;
    export const fensterGruppe = (name, schliessen) => { (spur.gruppen ||= {})[name] = schliessen; return { geoeffnet() { spur.gruppeGeoeffnet = (spur.gruppeGeoeffnet || []).concat(name); for (const [n, zu] of Object.entries(spur.gruppen)) if (n !== name) zu(); }, abmelden() { delete spur.gruppen[name]; } }; };
    export const anfrage = async () => { spur.anfragen += 1; return spur.antwort ? spur.antwort() : { status: 503, json: async () => ({}) }; };
  `,
  );
  const m = await import(pathToFileURL(join(dir, 'wetter.js')).href);
  const b = await import(pathToFileURL(join(dir, 'buehne.js')).href);
  const finde = (k, name, wert) => {
    if (k.getAttribute(name) === wert) return k;
    for (const kind of k.kinder) {
      const r = finde(kind, name, wert);
      if (r) return r;
    }
    return null;
  };
  const leer = () => new Promise((fertig) => setImmediate(fertig));
  const klick = (k) => k.hoerer.click.forEach((f) => f({ stopPropagation() {} }));
  const aufraeumen = () => rmSync(dir, { recursive: true, force: true });
  return { m, spur: b.spur, finde, leer, klick, aufraeumen };
}

/** Eine gültige Antwort des Hubs (erfundene Werte), wie die Route sie gibt. */
const GUTE_ANTWORT = (extra = {}) => ({
  status: 200,
  json: async () => ({
    vorhanden: true,
    grund: null,
    alter_s: 30,
    satz: 'Leichter Regen, 6 °C, Wind aus Südwest',
    geteilt: false,
    sonnenhoehe: 20,
    lage: { niederschlag: 'regen', staerke: 1, nebel: 0.1, blitz: false, hagel: false, wolken: 0.6, wind: { staerke: 1, boeen: 0, woher: 225 } },
    ...extra,
  }),
});

const SZENEN = {
  async laden_ohne_nebenwirkung() {
    const vorher = { ...gezaehlt };
    const m = await lade();
    return { vorher, nachher: { ...gezaehlt }, exporte: Object.keys(m).sort() };
  },

  async dach_gitter() {
    const m = await lade();
    // Eine L-Form im Erdgeschoss, darüber ein kleiner Raum im Obergeschoss.
    const l = [[0, 0], [8, 0], [8, 3], [3, 3], [3, 8], [0, 8]];
    const etagen = [
      { raeume: [l], deckt: true },
      { raeume: [rechteck(0, 0, 2, 2)], deckt: true },
    ];
    const g = m.dachGitter(etagen);
    const oben = [3, 6];
    const an = (x, z) => m.dachHoehe(g, oben, x, z, 0);
    const geist = m.dachGitter([{ raeume: [l], deckt: false }, { raeume: [rechteck(0, 0, 2, 2)], deckt: true }]);
    // Ein Geist-Obergeschoss über einem deckenden Erdgeschoss: Das Dach liegt auf dem Erdgeschoss.
    const geistDarueber = m.dachGitter([{ raeume: [rechteck(0, 0, 8, 8)], deckt: true }, { raeume: [rechteck(0, 0, 3, 3)], deckt: false }]);
    return {
      geistDarueber: m.dachHoehe(geistDarueber, [3, 6], 1, 1, 0),
      leer: m.dachGitter([]).leer === true,
      nurGeist: m.dachGitter([{ raeume: [l], deckt: false }]).leer === true,
      imL: an(6, 1),
      imLEcke: an(1, 6),
      ausserhalbLKerbe: an(6, 6),
      weitDraussen: an(-5, -5),
      unterObergeschoss: an(1, 1),
      geistOben: m.dachHoehe(geist, oben, 6, 1, 0),
      geistMitObergeschoss: m.dachHoehe(geist, oben, 1, 1, 0),
      keinGitter: m.dachHoehe(null, oben, 1, 1, 0.5),
      zellen: g.nx * g.nz,
      typ: g.etage.constructor.name,
    };
  },

  async dach_gitter_bleibt_unter_der_zellengrenze() {
    const m = await lade();
    const g = m.dachGitter([{ raeume: [rechteck(0, 0, 4000, 4000)], deckt: true }]);
    return { zellen: g.nx * g.nz, grenze: m.MAX_ZELLEN, zelle: g.zelle };
  },

  async unter_dem_dach() {
    const m = await lade();
    const g = m.dachGitter([{ raeume: [rechteck(0, 0, 4, 4)], deckt: true }]);
    return {
      drinnen: m.unterDach(g, [2.6], 0, 2, 1.6, 2),
      auf_dem_dach: m.unterDach(g, [2.6], 0, 2, 2.7, 2),
      draussen: m.unterDach(g, [2.6], 0, 20, 1.6, 20),
      ohneGitter: m.unterDach(null, [2.6], 0, 2, 1.6, 2),
    };
  },

  async blickpunkt() {
    const m = await lade();
    const aus = {};
    const f = m.fokus([0, 10, 10], [0, -0.7071, -0.7071], 0);
    aus.schraeg = f && { x: Math.round(f.x * 100) / 100, z: Math.round(f.z * 100) / 100, d: Math.round(f.d * 100) / 100 };
    aus.waagerecht = m.fokus([0, 10, 10], [0, 0, -1], 0);
    aus.nachOben = m.fokus([0, 10, 10], [0, 0.5, -0.5], 0);
    aus.nan = m.fokus([NaN, 10, 10], [0, -1, 0], 0);
    aus.zuNah = m.fokus([0, 0.2, 0], [0, -1, 0], 0);
    // Ein fast waagerechter Blick trifft die Ebene erst in grosser Ferne: zu flach gilt als «trifft nicht».
    aus.fastWaagerecht = m.fokus([0, 1000, 0], [0, -0.04, -1], 0);
    aus.geradeSteilGenug = m.fokus([0, 1000, 0], [0, -0.06, -1], 0);
    aus.weitMinimum = m.halbweite(0.1, 50, 1);
    aus.weitMaximum = m.halbweite(5000, 50, 2);
    aus.weitMitte = m.halbweite(20, 50, 1);
    return aus;
  },

  async blitz_kurve_und_abstand() {
    const m = await lade();
    // Spitzen zählen: lokale Maxima über 0,3, in Schritten von 5 ms.
    const spitzen = [];
    let vor = 0;
    let davor = 0;
    for (let t = 0; t < 2; t += 0.005) {
      const h = m.blitzKurve(t);
      if (vor > davor && vor >= h && vor > 0.3) spitzen.push(Math.round((t - 0.005) * 1000) / 1000);
      davor = vor;
      vor = h;
    }
    let max = 0;
    for (let t = -1; t < 3; t += 0.001) max = Math.max(max, m.blitzKurve(t));
    // Jedes Fenster von einer Sekunde enthält höchstens zwei Spitzen.
    const jeSekunde = Math.max(...spitzen.map((s) => spitzen.filter((x) => x >= s && x < s + 1).length));
    const abstaende = [];
    for (const s of [1, 2, 3]) for (const r of [0, 0.25, 0.5, 0.999999, 1]) abstaende.push(m.blitzAbstand(s, r));
    return {
      spitzen,
      jeSekunde,
      max,
      vorDemEinsatz: m.blitzKurve(-1),
      nachEinerSekunde: m.blitzKurve(1.5),
      abstandMin: Math.min(...abstaende),
      abstandMax: Math.max(...abstaende),
      abstandUnsinn: [m.blitzAbstand(NaN, NaN), m.blitzAbstand('x', -3), m.blitzAbstand(99, 7)],
      deckel: { hinten: m.BLITZ_HINTEN, vorn: m.BLITZ_VORN, abstand: m.BLITZ_ABSTAND_MIN },
    };
  },

  async toenung_und_helle() {
    const m = await lade();
    return {
      klarTag: m.toenung(0, 1),
      vollTag: m.toenung(1, 1),
      vollNacht: m.toenung(1, 0),
      ueber: m.toenung(5, 5),
      unter: m.toenung(-1, -1),
      nan: m.toenung(NaN, NaN),
      helleNacht: m.tagesHelle(-20),
      helleTag: m.tagesHelle(40),
      helleUnbekannt: m.tagesHelle(null),
      helleDaemmerung: m.tagesHelle(-4),
    };
  },

  async wind_richtung_und_vektor() {
    const m = await lade();
    const r = (w, n) => m.richtungNachWelt(w, n);
    const ganz = (v) => v && v.map((x) => Math.round(x * 1e3) / 1e3);
    const still = m.windVektor(0, 0, [1, 0], 'regen', 5);
    let groesst = 0;
    for (let t = 0; t < 200; t += 0.05) {
      const v = m.windVektor(1, 1, [1, 0], 'regen', t);
      groesst = Math.max(groesst, Math.hypot(v[0], v[1]));
    }
    return {
      nordwind: ganz(r(0, 0)),
      ostwind: ganz(r(90, 0)),
      suedwest: ganz(r(225, 0)),
      gedreht: ganz(r(0, 90)),
      ohneRichtung: r(null, 0),
      nanRichtung: r(NaN, 0),
      still: still.map((x) => Math.abs(x)),
      groesstesVerhaeltnis: groesst / 9,
      ohneRichtungFest: ganz(m.windVektor(1, 0, null, 'regen', 3)),
      schneeLangsamer: Math.hypot(...m.windVektor(1, 0, [1, 0], 'schnee', 0)) < Math.hypot(...m.windVektor(1, 0, [1, 0], 'regen', 0)),
    };
  },

  async projektion_gleicht_der_buehne() {
    const m = await lade();
    const b = await import(pathToFileURL(pfad.replace('wetter.js', 'buehne.js')).href);
    // Eine Kamera, die schräg von oben auf den Ursprung sieht (Zahlen erfunden).
    const f = 1 / Math.tan((50 * Math.PI) / 360);
    const a = 1.6;
    const n = 0.1;
    const fe = 500;
    const P = [f / a, 0, 0, 0, 0, f, 0, 0, 0, 0, (fe + n) / (n - fe), -1, 0, 0, (2 * fe * n) / (n - fe), 0];
    const c = Math.cos(0.7);
    const s = Math.sin(0.7);
    const M = [1, 0, 0, 0, 0, c, -s, 0, 0, s, c, 0, 0, 0, -18, 1];
    const lesbar = (e) => ({ elements: e });
    const viewer = { camera: { projectionMatrix: lesbar(P), matrixWorldInverse: lesbar(M) } };
    const proben = [[0, 0, 0], [3, 1, -2], [-4, 2.5, 5], [1, 0, 7]];
    const abweichung = [];
    const aus = {};
    for (const [x, y, z] of proben) {
      const eigen = m.projiziereNach(P, M, x, y, z, 1180, 820, aus);
      const buehne = b.projizieren(viewer.camera, x, y, z, 1180, 820);
      abweichung.push(Math.max(Math.abs(eigen.x - buehne.x), Math.abs(eigen.y - buehne.y)));
    }
    return { abweichung, funktionen: typeof b.projizieren };
  },

  async teilchen_anzahl() {
    const m = await lade();
    const alle = {};
    for (const art of m.ARTEN) alle[art] = [0, 1, 2, 3].map((s) => m.teilchenAnzahl(art, s, 1, 1));
    return {
      alle,
      deckel: m.MAX_TEILCHEN,
      riesig: m.teilchenAnzahl('regen', 3, 99, 99),
      gueteNull: m.teilchenAnzahl('regen', 3, 1, 0),
      unsinn: [m.teilchenAnzahl('regen', NaN, 1, 1), m.teilchenAnzahl('hagel', 3, 1, 1), m.teilchenAnzahl('regen', -4, 1, 1)],
      zwischen: m.teilchenAnzahl('regen', 1.5, 1, 1),
    };
  },

  async zeichenplan_matrix() {
    const m = await lade();
    const regen = { niederschlag: 'regen', staerke: 2, nebel: 0.3, blitz: false, hagel: false, wolken: 0.8 };
    const gewitter = { ...regen, staerke: 3, blitz: true, hagel: true };
    const klar = { niederschlag: 'kein', staerke: 0, nebel: 0, blitz: false, hagel: false, wolken: 0 };
    const p = (o) => m.zeichenplan(o);
    return {
      aus: p({ stufe: 'aus', lage: gewitter }),
      keineLage: p({ stufe: 'voll', lage: null }),
      sparsamRegen: p({ stufe: 'sparsam', lage: regen }),
      sparsamGewitter: p({ stufe: 'sparsam', lage: gewitter }),
      vollRegen: p({ stufe: 'voll', lage: regen }),
      vollGewitter: p({ stufe: 'voll', lage: gewitter }),
      vollGewitterOhneBlitzSchalter: p({ stufe: 'voll', lage: gewitter, blitzAn: false }),
      vollRegenMitBlitzSchalter: p({ stufe: 'voll', lage: regen, blitzAn: true }),
      wenigBewegung: p({ stufe: 'voll', lage: gewitter, wenigBewegung: true }),
      leerlauf: p({ stufe: 'voll', lage: gewitter, leerlauf: true }),
      innen: p({ stufe: 'voll', lage: gewitter, innen: true }),
      klarVoll: p({ stufe: 'voll', lage: klar }),
    };
  },

  async standard_und_speicher() {
    const m = await lade();
    return {
      normal: m.standardStufe({}),
      wand: m.standardStufe({ wandgeraet: true }),
      geteilt: m.standardStufe({ geteilt: true }),
      ohneArgument: m.standardStufe(),
      leer: m.einstellungLesen(null),
      kaputt: m.einstellungLesen('{nicht json'),
      feld: m.einstellungLesen('[1,2]'),
      gut: m.einstellungLesen('{"stufe":"aus","blitz":false}'),
      fremdeStufe: m.einstellungLesen('{"stufe":"extrem","blitz":"ja"}'),
      leerlaufNein: m.imLeerlauf(false, 1e9, 0),
      leerlaufJa: m.imLeerlauf(true, m.LEERLAUF_MS + 1, 0),
      leerlaufNochNicht: m.imLeerlauf(true, m.LEERLAUF_MS - 1, 0),
      schluessel: m.SPEICHER_KEY,
    };
  },

  async antwort_auswerten() {
    const m = await lade();
    const gut = {
      vorhanden: true, grund: null, alter_s: 60, satz: 'Leichter Regen, 6 °C, Wind aus Südwest', geteilt: true, sonnenhoehe: 12.5,
      lage: { niederschlag: 'regen', staerke: 9, nebel: -1, blitz: true, hagel: 'ja', wolken: 3, wind: { staerke: 2, boeen: -1, woher: 225 } },
    };
    const a = m.antwortAuswerten(gut, 0);
    return {
      gut: a,
      nichts: m.antwortAuswerten(null),
      kein: m.antwortAuswerten({ vorhanden: false }),
      keineLage: m.antwortAuswerten({ vorhanden: true, lage: null, grund: 'nicht_erreichbar' }),
      zuAltImHub: m.antwortAuswerten({ ...gut, alter_s: 7201 }),
      zuAltUnterwegs: m.antwortAuswerten({ ...gut, alter_s: 7000 }, 300),
      geradeNoch: m.antwortAuswerten({ ...gut, alter_s: 7000 }, 100),
      ohneAlter: m.antwortAuswerten({ ...gut, alter_s: undefined }),
      fremdeArt: m.antwortAuswerten({ ...gut, lage: { ...gut.lage, niederschlag: 'feuer' } }),
      keinMitStaerke: m.antwortAuswerten({ ...gut, lage: { ...gut.lage, niederschlag: 'kein', staerke: 3 } }),
      langerSatz: m.antwortAuswerten({ ...gut, satz: 'x'.repeat(500) }).satz.length,
      ohneWind: m.antwortAuswerten({ ...gut, lage: { ...gut.lage, wind: null } }).lage.wind,
    };
  },

  async waechter_senkt_die_guete() {
    const m = await lade();
    let z = { bilder: 0, mittel: 0, guete: 1, ruhig: 0 };
    const fruehe = [];
    for (let i = 0; i < m.WAECHTER_ANLAUF; i += 1) z = m.waechterSchritt(z, 50);
    fruehe.push(z.guete);
    const alt = z;
    for (let i = 0; i < 80; i += 1) z = m.waechterSchritt(z, 20);
    const tief = z.guete;
    for (let i = 0; i < 2000; i += 1) z = m.waechterSchritt(z, 0.5);
    return { anlaufGuete: fruehe, tief, danach: z.guete, altUnveraendert: alt.guete === 1, boden: tief >= 0.25 };
  },

  async etagen_lesen() {
    const m = await lade();
    const viewer = {
      floors: [
        { floor: { id: 'og', height: 2.6, rooms: [{ points: rechteck(0, 0, 3, 3) }] }, group: { visible: true } },
        { floor: { id: 'eg', height: 2.5, rooms: [{ points: rechteck(0, 0, 6, 6) }, { points: [[0, 0], [1, 1]] }, { points: [[0, 0], [1, NaN], [2, 2]] }, null] }, group: { visible: true } },
        { floor: { id: 'ug' }, group: { visible: false } },
      ],
    };
    const basis = { eg: 0, og: 2.5, ug: -2.5 };
    const etagen = m.etagenLesen(viewer, (id) => basis[id], (id) => id !== 'og');
    return {
      reihenfolge: etagen.map((e) => e.id),
      oben: etagen.map((e) => e.oben),
      raeume: etagen.map((e) => e.raeume.length),
      deckt: etagen.map((e) => e.deckt),
      sichtbar: etagen.map((e) => e.sichtbar),
      ohneViewer: m.etagenLesen(null, () => 0, () => true),
      ohneBasis: m.etagenLesen(viewer, () => NaN, () => true),
      schluesselGleich: m.gitterSchluessel(etagen) === m.gitterSchluessel(m.etagenLesen(viewer, (id) => basis[id] + 0.3, (id) => id !== 'og')),
      schluesselAndersBeiGeist: m.gitterSchluessel(etagen) !== m.gitterSchluessel(m.etagenLesen(viewer, (id) => basis[id], () => false)),
    };
  },

  async konstanten() {
    const m = await lade();
    return {
      abfrageMs: m.ABFRAGE_MS,
      bilderJeSekunde: m.BILDER_JE_SEKUNDE,
      leerlaufMs: m.LEERLAUF_MS,
      maxTeilchen: m.MAX_TEILCHEN,
      fensterUnten: m.FENSTER_UNTEN,
      maxRinge: m.MAX_RINGE,
      skalaVoll: m.SKALA_VOLL,
      skalaSparsam: m.SKALA_SPARSAM,
      weiterAbstandMs: m.WEITER_ABSTAND_MS,
    };
  },

  async wolkenbank_und_abfrage() {
    const m = await lade();
    const plan = (o) => ({ wolkenbank: true, wolkenWandern: true, ...o });
    return {
      klar: m.wolkenbankSichtbar(plan({}), 0.05),
      fastKlar: m.wolkenbankSichtbar(plan({}), 0.051),
      bewoelkt: m.wolkenbankSichtbar(plan({}), 0.7),
      ohneBankImPlan: m.wolkenbankSichtbar(plan({ wolkenbank: false }), 0.9),
      keinPlan: m.wolkenbankSichtbar(null, 0.9),
      unsinn: m.wolkenbankSichtbar(plan({}), NaN),
      abfrageAus: m.abfrageNoetig('aus', false),
      abfrageAusMitFenster: m.abfrageNoetig('aus', true),
      abfrageSparsam: m.abfrageNoetig('sparsam', false),
      abfrageVoll: m.abfrageNoetig('voll', false),
    };
  },

  async fenster_raum() {
    const m = await lade();
    const r = (o) => m.fensterRaum({ buehneOben: 100, buehneUnten: 900, dockOben: null, ...o });
    return {
      ohneDock: r({}),
      dockUnten: r({ dockOben: 840 }),
      dockHoch: r({ dockOben: 500 }),
      dockAusserhalb: r({ dockOben: 950 }),
      dockUeberBuehne: r({ dockOben: 50 }),
      dockNaN: r({ dockOben: NaN }),
      kaputteBuehne: m.fensterRaum({ buehneOben: 10, buehneUnten: 10, dockOben: 5 }),
      niedrig: m.fensterRaum({ buehneOben: 267, buehneUnten: 568, dockOben: 424 }),
      // Bühne 0 bis 500: Bei unten = 188 bleiben genau 300 px - das ist die Grenze.
      grenzeGenau: m.fensterRaum({ buehneOben: 0, buehneUnten: 500, dockOben: 320 }),
      grenzeKnapp: m.fensterRaum({ buehneOben: 0, buehneUnten: 500, dockOben: 319 }),
      kompaktUnter: m.FENSTER_KOMPAKT_UNTER,
    };
  },

  async blitz_zustand() {
    const m = await lade();
    const alt = Math.random;
    Math.random = () => 0;
    const ctx = { fillRect() {}, beginPath() {}, moveTo() {}, lineTo() {}, stroke() {} };
    const z = { breite: 400, hoehe: 300 };
    const lage = { staerke: 2 };
    const gewitter = { blitz: true };
    const ruhig = { blitz: false };
    const spur = {};
    spur.anfang = m.blitzZustand();
    m.blitzZeichnen(z, gewitter, lage, ctx, ctx, 0);
    spur.geplant = m.blitzZustand();
    m.blitzZeichnen(z, gewitter, lage, ctx, ctx, 2);
    spur.laeuft = m.blitzZustand();
    m.blitzZeichnen(z, ruhig, lage, ctx, ctx, 2.1);
    spur.abgeschaltet = m.blitzZustand();
    // Nach dem Abschalten kommt der nächste Blitz nicht gleich: erst wieder nach 1,5 s.
    m.blitzZeichnen(z, gewitter, lage, ctx, ctx, 20);
    spur.neuGeplant = m.blitzZustand();
    Math.random = alt;
    return spur;
  },

  async das_fenster_teilt_sich_den_platz_mit_der_kamerawand() {
    const { m, spur, leer, aufraeumen } = await mitAttrappe();
    m.start({ wandgeraet: () => false });
    await leer();
    const angemeldet = Object.keys(spur.gruppen || {});
    let kameraZu = 0;
    spur.gruppen.kamera = () => void (kameraZu += 1);
    const aus = { angemeldet };
    spur.knopfTipp();
    aus.nachAuf = { offen: m.diagnose().fensterOffen, kameraZu };
    // Geht die Kamerawand auf, ruft sie den Schliesser des Wetterfensters.
    spur.gruppen.wetter();
    aus.nachFremderOeffnung = { offen: m.diagnose().fensterOffen };
    spur.knopfTipp();
    spur.knopfTipp();
    aus.nachZu = { offen: m.diagnose().fensterOffen, kameraZu };
    m.ende();
    aus.nachEnde = Object.keys(spur.gruppen);
    aufraeumen();
    return aus;
  },

  async fenster_und_ruhen() {
    const { m, spur, finde, leer, klick, aufraeumen } = await mitAttrappe();
    const aus = {};

    // Stufe «aus», Fenster zu: der Takt fragt nicht.
    spur.speicher = JSON.stringify({ stufe: 'aus', blitz: true });
    m.start({ wandgeraet: () => false });
    await leer();
    spur.taktFn();
    await leer();
    aus.anfragenAusZu = spur.anfragen;

    // Mit offenem Fenster darf er fragen - das Fenster zeigt ja die Lage.
    spur.knopfTipp();
    await leer();
    aus.fensterOffen = m.diagnose().fensterOffen;
    const nachAuf = spur.anfragen;
    aus.anfragenBeimOeffnen = nachAuf;
    spur.taktFn();
    await leer();
    aus.anfragenAusOffen = spur.anfragen - nachAuf;

    // Vorschau gilt nur, solange das Fenster offen ist.
    const fenster = spur.wurzeln[2];
    klick(finde(fenster, 'data-hp-vorschau', 'Regen'));
    aus.vorschauGesetzt = m.diagnose().vorschau;
    spur.knopfTipp();
    aus.nachSchliessen = { offen: m.diagnose().fensterOffen, vorschau: m.diagnose().vorschau, knopfAn: spur.knopfAktiv[spur.knopfAktiv.length - 1] };

    // Der Zugang pausiert: Fenster zu, Vorschau weg.
    spur.knopfTipp();
    klick(finde(fenster, 'data-hp-vorschau', 'Schnee'));
    aus.vorRuhen = { offen: m.diagnose().fensterOffen, vorschau: m.diagnose().vorschau };
    m.ruhen();
    aus.nachRuhen = { offen: m.diagnose().fensterOffen, vorschau: m.diagnose().vorschau, knopfAn: spur.knopfAktiv[spur.knopfAktiv.length - 1] };
    aufraeumen();
    return aus;
  },

  async weiter_fragt_nur_wenn_noetig() {
    // Die Brücke ruft weiter() bei jedem Stand. Ohne WebSocket kommt der Stand per
    // HTTP im Sekundentakt: Das Wetter darf davon nicht mitgeholt werden.
    const { m, spur, leer, aufraeumen } = await mitAttrappe();
    const jetzt = Date.now;
    let uhr = 1_000_000;
    Date.now = () => uhr;
    const aus = {};
    spur.antwort = () => GUTE_ANTWORT();
    m.start({ wandgeraet: () => false });
    await leer();
    // Zehn Stände in einer Sekunde: einmal gefragt (das erste Mal), danach nicht mehr.
    for (let i = 0; i < 10; i += 1) {
      m.weiter();
      uhr += 100;
      await leer();
    }
    aus.zehnStaende = spur.anfragen;
    // Nach dem halben Takt darf es wieder sein.
    uhr += m.WEITER_ABSTAND_MS;
    m.weiter();
    await leer();
    aus.nachMindestabstand = spur.anfragen;
    // Eine Pause (ruhen) vergisst die Lage: Der nächste Stand holt sie sofort neu.
    m.ruhen();
    aus.nachRuhen = m.diagnose().hatDaten;
    m.weiter();
    await leer();
    aus.nachPause = spur.anfragen;
    aus.hatWiederDaten = m.diagnose().hatDaten;
    // Verborgen: nichts, auch nicht nach einer Pause.
    spur.sichtbar = false;
    m.ruhen();
    m.weiter();
    await leer();
    aus.verborgen = spur.anfragen;
    // Wird das Haus wieder sichtbar, gilt die Pause noch: Der nächste Stand holt die Lage.
    spur.sichtbar = true;
    m.weiter();
    await leer();
    aus.dannSichtbar = spur.anfragen;
    // Nach der Pause fragt nicht jeder weitere Stand wieder: «pausiert» ist mit der
    // ersten Abfrage erledigt (ohne diese Zeile fragte jedes weiter() erneut).
    const vorFolgenden = spur.anfragen;
    for (let i = 0; i < 10; i += 1) {
      m.weiter();
      uhr += 100;
      await leer();
    }
    aus.folgendeStaende = spur.anfragen - vorFolgenden;
    aus.rein = {
      pausiertImmer: m.weiterFaellig(true, uhr, uhr),
      nochNieGefragt: m.weiterFaellig(false, 0, uhr),
      geradeGefragt: m.weiterFaellig(false, uhr - 1000, uhr),
      knappDavor: m.weiterFaellig(false, uhr - m.WEITER_ABSTAND_MS + 1, uhr),
      genau: m.weiterFaellig(false, uhr - m.WEITER_ABSTAND_MS, uhr),
      abstand: m.WEITER_ABSTAND_MS,
    };
    Date.now = jetzt;
    aufraeumen();
    return aus;
  },

  async weiter_bei_stufe_aus_fragt_nicht() {
    const { m, spur, leer, aufraeumen } = await mitAttrappe();
    spur.speicher = JSON.stringify({ stufe: 'aus', blitz: true });
    spur.antwort = () => GUTE_ANTWORT();
    m.start({ wandgeraet: () => false });
    await leer();
    m.ruhen();
    m.weiter();
    await leer();
    const aus = { anfragen: spur.anfragen };
    aufraeumen();
    return aus;
  },

  async abfrage_geteilt_sperre_und_fehler() {
    const { m, spur, leer, klick, finde, aufraeumen } = await mitAttrappe();
    const aus = {};
    // Ein geteiltes Wandtablet: Die Antwort sagt es, die Stufe folgt (keine Wahl gespeichert).
    spur.antwort = () => GUTE_ANTWORT({ geteilt: true });
    m.start({ wandgeraet: () => false });
    aus.vorher = m.diagnose().stufe;
    spur.taktFn();
    await leer();
    aus.geteiltStufe = m.diagnose().stufe;
    aus.geteiltMerker = m.diagnose().geteilt;
    // Eine gespeicherte Wahl bleibt, auch auf einem geteilten Tablet.
    aufraeumen();

    const z = await mitAttrappe();
    z.spur.speicher = JSON.stringify({ stufe: 'voll', blitz: true });
    z.spur.antwort = () => GUTE_ANTWORT({ geteilt: true });
    z.m.start({ wandgeraet: () => false });
    z.spur.taktFn();
    await z.leer();
    aus.gewaehltBleibt = z.m.diagnose().stufe;
    z.aufraeumen();

    // Nicht geteilt: voll.
    const n = await mitAttrappe();
    n.spur.antwort = () => GUTE_ANTWORT({ geteilt: false });
    n.m.start({ wandgeraet: () => false });
    n.spur.taktFn();
    await n.leer();
    aus.nichtGeteilt = n.m.diagnose().stufe;
    n.aufraeumen();

    // Doppelabruf: Zwei Rufe, während die erste Antwort noch aussteht, sind eine Anfrage.
    const d = await mitAttrappe();
    let fertig;
    d.spur.antwort = () => new Promise((f) => (fertig = f));
    d.m.start({ wandgeraet: () => false });
    d.spur.taktFn();
    d.spur.taktFn();
    d.spur.taktFn();
    aus.doppel = d.spur.anfragen;
    fertig(GUTE_ANTWORT());
    await d.leer();
    d.spur.taktFn();
    await d.leer();
    aus.nachAntwort = d.spur.anfragen;
    d.aufraeumen();

    // Ein Fehler lässt die letzte Lage stehen: sie altert von selbst aus.
    const e = await mitAttrappe();
    e.spur.antwort = () => GUTE_ANTWORT();
    e.m.start({ wandgeraet: () => false });
    e.spur.taktFn();
    await e.leer();
    aus.vorFehler = e.m.diagnose().hatDaten;
    e.spur.antwort = () => {
      throw new Error('kein Netz');
    };
    e.spur.taktFn();
    await e.leer();
    aus.nachFehler = { hatDaten: e.m.diagnose().hatDaten, fehler: e.m.diagnose().zaehler.abfragenFehler };
    e.spur.antwort = () => ({ status: 503, json: async () => ({}) });
    e.spur.taktFn();
    await e.leer();
    aus.nachFehlerStatus = { hatDaten: e.m.diagnose().hatDaten, fehler: e.m.diagnose().zaehler.abfragenFehler };
    e.aufraeumen();

    // Das Fenster fragt frisch nach, wenn die Lage älter als eine Minute ist - und nicht, wenn sie von eben ist.
    const f = await mitAttrappe();
    const jetzt = Date.now;
    let uhr = 5_000_000;
    Date.now = () => uhr;
    f.spur.antwort = () => GUTE_ANTWORT();
    f.m.start({ wandgeraet: () => false });
    f.spur.knopfTipp();
    await f.leer();
    aus.fensterErstes = f.spur.anfragen;
    f.spur.knopfTipp();
    f.spur.knopfTipp();
    await f.leer();
    aus.fensterZweitesGleich = f.spur.anfragen;
    f.spur.knopfTipp();
    uhr += 61000;
    f.spur.knopfTipp();
    f.spur.knopfTipp();
    await f.leer();
    aus.fensterNachMinute = f.spur.anfragen;
    Date.now = jetzt;
    f.aufraeumen();
    return aus;
  },

  async beruehrung_am_wandgeraet() {
    const jetzt = Date.now;
    let uhr = 7_000_000;
    Date.now = () => uhr;
    const aus = {};
    // Ein Wandgerät hört auf fünf Arten von Berührung, ein gewöhnliches Gerät auf keine.
    const w = await mitAttrappe();
    w.m.start({ wandgeraet: () => true });
    const an = w.spur.fensterHoerer.filter((h) => h.an).map((h) => h.art).sort();
    aus.hoererWand = an;
    aus.startZeit = w.m.diagnose().letzteBeruehrung;
    const jeArt = {};
    for (const art of an) {
      uhr += 1000;
      w.spur.fensterHoerer.find((h) => h.art === art && h.an).fn();
      jeArt[art] = w.m.diagnose().letzteBeruehrung === uhr;
    }
    aus.jeArtSetztDieUhrZurueck = jeArt;
    // Pause: Hörer ab; weiter: wieder an.
    w.m.ruhen();
    aus.hoererNachRuhen = w.spur.fensterHoerer.filter((h) => h.an).length;
    w.m.weiter();
    aus.hoererNachWeiter = w.spur.fensterHoerer.filter((h) => h.an).length;
    // Ein Stand ist keine Berührung: Ohne WebSocket kommt er alle paar Sekunden per HTTP,
    // und die Leerlaufuhr des Wandgeräts darf davon nicht jedes Mal zurückgestellt werden.
    const nachRueckkehr = w.m.diagnose().letzteBeruehrung;
    for (let i = 0; i < 10; i += 1) {
      uhr += 25_000;
      w.m.weiter();
    }
    aus.uhrNachZehnStaenden = w.m.diagnose().letzteBeruehrung === nachRueckkehr;
    aus.leerlaufNachVierMinuten = w.m.imLeerlauf(true, uhr, w.m.diagnose().letzteBeruehrung);
    w.aufraeumen();

    const g = await mitAttrappe();
    g.m.start({ wandgeraet: () => false });
    aus.hoererGewoehnlich = g.spur.fensterHoerer.filter((h) => h.an).length;
    g.aufraeumen();
    Date.now = jetzt;
    return aus;
  },

  async fenster_legt_sich_ueber_das_dock() {
    // Bühne 267 bis 568 (Telefon 320 × 568), Dock-Gruppe ab 424: kompakt - die Nebensätze fallen weg.
    const { m, spur, leer, aufraeumen } = await mitAttrappe();
    m.start({ wandgeraet: () => false });
    const buehne = spur.wurzeln[2];
    spur.rechtecke.set(buehne, { top: 267, bottom: 568, height: 301, width: 320 });
    // Das Dock: ein Elternknoten der Gruppe, die den Knopf trägt.
    const dock = new buehne.constructor();
    const gruppe = new buehne.constructor();
    dock.append(gruppe);
    gruppe.append(spur.knopf);
    spur.rechtecke.set(gruppe, { top: 424, bottom: 470, height: 46, width: 200 });
    spur.rechtecke.set(dock, { top: 424, bottom: 568, height: 144, width: 320 });
    spur.knopfTipp();
    await leer();
    const fenster = spur.wurzeln[2].kinder[0];
    const aus = {};
    const nebenher = () => fenster.kinder.filter((k) => k.style.display === 'none').length;
    aus.knapp = { bottom: fenster.style.bottom, maxHoehe: fenster.style.maxHeight, versteckt: nebenher() };
    // Hohe Bühne (Telefon 390 × 844): genug Platz, die Nebensätze stehen wieder.
    spur.rechtecke.set(buehne, { top: 0, bottom: 844, height: 844, width: 390 });
    spur.rechtecke.set(dock, { top: 780, bottom: 844, height: 64, width: 390 });
    spur.rechtecke.set(gruppe, { top: 790, bottom: 834, height: 44, width: 200 });
    spur.knopfTipp();
    spur.knopfTipp();
    await leer();
    const fenster2 = spur.wurzeln[2].kinder[0];
    aus.hoch = { bottom: fenster2.style.bottom, maxHoehe: fenster2.style.maxHeight, versteckt: fenster2.kinder.filter((k) => k.style.display === 'none').length };
    // Der Knopf hängt in keiner Gruppe: fester Abstand.
    spur.knopf.remove();
    spur.knopfTipp();
    spur.knopfTipp();
    await leer();
    const fenster3 = spur.wurzeln[2].kinder[0];
    aus.ohneDock = { bottom: fenster3.style.bottom };
    aufraeumen();
    return aus;
  },

  async ist_wandgeraet() {
    // istWandgeraet() sitzt in bruecke.js hinter dem Zugang der Anmeldung und lässt sich nicht
    // laden (die Brücke hängt an Dokument und Anmeldung). Wir holen den Quelltext der einen
    // Funktion heraus und lassen sie gegen erfundene Zugänge laufen.
    const quelle = readFileSync(pfad.replace('wetter.js', 'bruecke.js'), 'utf8');
    const treffer = quelle.match(/function istWandgeraet\(\) \{([\s\S]*?)\n\}\n/);
    if (!treffer) throw new Error('istWandgeraet nicht gefunden');
    const frage = (zugang) => new Function('zugang', `${treffer[1]}`)(zugang);
    return {
      keinZugang: [frage(null), frage(undefined)],
      ohneFeld: frage({ user: 'a' }),
      falsch: frage({ panel: false }),
      wahr: frage({ panel: true }),
      truthy: [frage({ panel: 1 }), frage({ panel: 'ja' })],
    };
  },

  async welt_grenzen() {
    const m = await lade();
    const etagen = [
      { basis: -2.5, oben: 0, sichtbar: false },
      { basis: 0, oben: 2.5, sichtbar: true },
      { basis: 2.5, oben: 5, sichtbar: true },
      { basis: 9, oben: 12, sichtbar: false },
    ];
    return {
      sichtbare: m.weltGrenzen(etagen),
      keine: m.weltGrenzen([{ basis: 0, oben: 1, sichtbar: false }]),
      leer: m.weltGrenzen([]),
    };
  },

  async glaetten_und_klemmen() {
    const m = await lade();
    return {
      zielNach5Tau: nah(m.glaetten(0, 1, 5, 1), 1 - Math.exp(-5), 1e-9),
      ohneZeit: m.glaetten(0.3, 1, 0, 1),
      tauNull: Number.isFinite(m.glaetten(0, 1, 1, 0)),
      klemme: [m.klemme(5, 0, 1), m.klemme(-5, 0, 1), m.klemme(0.5, 0, 1)],
    };
  },
};

const aufruf = SZENEN[szene];
if (!aufruf) {
  console.error(`Unbekannte Szene ${szene}`);
  process.exit(2);
}
console.log(JSON.stringify(await aufruf()));
