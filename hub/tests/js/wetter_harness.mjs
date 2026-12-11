// Prüfstand für hub/homepilot/haus3d/wetter.js (Punkt 785): die reinen Rechnungen
// laufen aus der echten Datei, ohne Browser. Aufruf: node wetter_harness.mjs
// <wetter.js> <szene>; Ergebnis: eine Zeile JSON auf stdout.
//
// Was das nicht misst: Zeichnen, Layout, Safari - das steht im Bericht der Stufe
// (Messung im Chromium) und unter «Am Gerät zu prüfen» in docs/haus3d.md.

import { mkdtempSync, copyFileSync, rmSync, writeFileSync } from 'node:fs';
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

  async fenster_und_ruhen() {
    // wetter.js mit einer Attrappe der Bühnenhilfe: gerade genug Dokument, um das
    // Fenster zu öffnen, zu schliessen und zu zählen, was es beim Hub anfragt.
    const dir = mkdtempSync(join(tmpdir(), 'wetter-fenster-'));
    copyFileSync(pfad, join(dir, 'wetter.js'));
    writeFileSync(
      join(dir, 'buehne.js'),
      `
      export const spur = { anfragen: 0, taktFn: null, knopfTipp: null, knopfAktiv: [], speicher: null, wurzeln: [] };
      class K {
        constructor() { this.kinder = []; this.style = { cssText: '', display: '' }; this.attr = {}; this.parent = null; this.hoerer = {}; this.textContent = ''; }
        append(...k) { for (const x of k) { if (typeof x === 'string') continue; x.remove(); x.parent = this; this.kinder.push(x); } }
        replaceChildren(...k) { this.kinder = []; this.append(...k); }
        remove() { if (this.parent) { this.parent.kinder = this.parent.kinder.filter((x) => x !== this); this.parent = null; } }
        get isConnected() { let k = this; while (k.parent) k = k.parent; return k.wurzel === true; }
        setAttribute(n, w) { this.attr[n] = w; }
        getAttribute(n) { return this.attr[n] ?? null; }
        addEventListener(a, f) { (this.hoerer[a] ||= []).push(f); }
        focus() {}
        getBoundingClientRect() { return { width: 0, height: 0, top: 0, bottom: 0 }; }
      }
      globalThis.document = { createElement: () => new K() };
      export const anmelden = () => { const wurzel = new K(); wurzel.wurzel = true; spur.wurzeln.push(wurzel); return { wurzel, neu() {}, abmelden() {} }; };
      export const dockKnopf = (id, w) => { spur.knopfTipp = w.beiTipp; return { element: new K(), aktiv: (an) => spur.knopfAktiv.push(an), entfernen() {} }; };
      export const takt = (n, ms, fn) => { spur.taktFn = fn; return { aendern() {}, abmelden() {} }; };
      export const lesen = () => spur.speicher;
      export const speichern = () => {};
      export const sichtbar = () => true;
      export const anfrage = async () => { spur.anfragen += 1; return { status: 503, json: async () => ({}) }; };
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
    const spur = b.spur;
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
    rmSync(dir, { recursive: true, force: true });
    return aus;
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
