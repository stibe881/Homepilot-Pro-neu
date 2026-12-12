// Prüfstand für hub/homepilot/haus3d/bildschirm.js (Punkt 787): die reinen Rechnungen und das
// Verhalten gegen eine Attrappe der Bühnenhilfe, aus der echten Datei, ohne Browser.
// Aufruf: node bildschirm_harness.mjs <bildschirm.js> <szene>; Ergebnis: eine Zeile JSON auf stdout.
//
// Was das nicht misst: das Zeichnen auf einer echten Bühne, die Strahlenprobe gegen die echte Szene,
// Layout und Safari - das steht im Bericht der Stufe (Messung im Chromium) und unter «Am Gerät zu
// prüfen» in docs/haus3d.md.

import { mkdtempSync, copyFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const [, , pfad, szene] = process.argv;

// Beim Laden darf nichts in Gang kommen: Wir zählen jeden Zeitgeber und jeden Hörer.
const gezaehlt = { timeout: 0, interval: 0, frame: 0, hoerer: 0 };
globalThis.setTimeout = () => {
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

const gerundet = (x, n = 4) => Math.round(x * 10 ** n) / 10 ** n;
const ecken = (e) => (e ? e.map((q) => [gerundet(q.x), gerundet(q.y), gerundet(q.z)]) : null);

/** Ein Aufzeichner mit der Schnittstelle von CanvasRenderingContext2D, soweit die Datei sie braucht. */
function malbrett() {
  const aufruf = [];
  const g = new Proxy(
    {},
    {
      get: (_t, name) => {
        if (name === 'measureText') return (t) => ({ width: String(t).length * 10 });
        return (...a) => {
          aufruf.push([String(name), ...a]);
        };
      },
      set: (_t, name, wert) => {
        aufruf.push(['=' + String(name), wert]);
        return true;
      },
    },
  );
  return { g, aufruf };
}

// ── Eine Attrappe der Bühnenhilfe für das Verhalten ─────────────────────

async function mitAttrappe() {
  const dir = mkdtempSync(join(tmpdir(), 'bildschirm-harness-'));
  copyFileSync(pfad, join(dir, 'bildschirm.js'));
  writeFileSync(
    join(dir, 'buehne.js'),
    `
    export const spur = {
      anfragen: [], takte: {}, knopfTipp: null, knopfAktiv: [], speicher: null, wurzeln: {}, ebenen: {}, knopf: null,
      antwort: null, sichtbar: true, fensterHoerer: [], gespeichert: [], geschlossen: 0, gruppen: {}, knopfName: null,
      gruppeGeoeffnet: [],
    };
    class K {
      constructor(tag) {
        this.tag = tag; this.kinder = []; this.style = { cssText: '' }; this.attr = {}; this.parent = null; this.hoerer = {};
        this.textContent = ''; this.width = 300; this.height = 150; this.hidden = false; this.title = '';
        return new Proxy(this, { get: (t, n) => (n in t ? t[n] : (typeof n === 'string' ? () => ({ width: 10 }) : undefined)), set: (t, n, w) => { t[n] = w; return true; } });
      }
      get parentNode() { return this.parent; }
      append(...k) { for (const x of k) { if (typeof x === 'string') continue; if (x.remove) x.remove(); x.parent = this; this.kinder.push(x); } }
      appendChild(x) { this.append(x); return x; }
      replaceChildren(...k) { for (const x of this.kinder) x.parent = null; this.kinder = []; this.append(...k); }
      remove() { if (this.parent) { this.parent.kinder = this.parent.kinder.filter((x) => x !== this); this.parent = null; } }
      get isConnected() { let k = this; while (k.parent) k = k.parent; return k.wurzel === true; }
      setAttribute(n, w) { this.attr[n] = w; }
      getAttribute(n) { return this.attr[n] ?? null; }
      addEventListener(a, f) { (this.hoerer[a] ||= []).push(f); }
      removeEventListener() {}
      focus() {}
      getContext() { return new Proxy({}, { get: (_t, n) => (n === 'measureText' ? () => ({ width: 10 }) : () => { if (n === 'drawImage') spur.bildGemalt = (spur.bildGemalt || 0) + 1; }), set: () => true }); }
      getBoundingClientRect() { return { width: 1000, height: 700, top: 0, bottom: 700, left: 0, right: 1000 }; }
    }
    globalThis.document = { createElement: (t) => new K(t), createDocumentFragment: () => new K('frag') };
    globalThis.window = {
      addEventListener: (art, fn) => spur.fensterHoerer.push({ art, fn, an: true }),
      removeEventListener: (art, fn) => { const h = spur.fensterHoerer.find((x) => x.art === art && x.fn === fn && x.an); if (h) h.an = false; },
    };
    globalThis.createImageBitmap = async () => ({ width: 320, height: 180, close() { spur.geschlossen += 1; } });
    export const anmelden = (name, ebene) => { const wurzel = new K('div'); wurzel.wurzel = true; spur.wurzeln[name] = wurzel; spur.ebenen[name] = ebene; return { wurzel, neu() {}, abmelden() {} }; };
    export const dockKnopf = (id, w) => { spur.knopfTipp = w.beiTipp; spur.knopf = new K('button'); spur.knopfName = w.name; spur.knopfId = id; return { element: spur.knopf, aktiv: (an) => spur.knopfAktiv.push(an), entfernen() {} }; };
    export const takt = (n, ms, fn) => { spur.takte[n] = { ms, fn }; return { aendern() {}, abmelden() { delete spur.takte[n]; } }; };
    export const lesen = (k) => { spur.gelesen = k; return spur.speicher; };
    export const speichern = (k, w) => { spur.gespeichert.push([k, w]); };
    export const sichtbar = () => spur.sichtbar;
    export const fensterGruppe = (name, schliessen) => { spur.gruppen[name] = schliessen; return { geoeffnet() { spur.gruppeGeoeffnet.push(name); }, abmelden() { delete spur.gruppen[name]; } }; };
    export const anfrage = async (pfad, wahl) => { spur.anfragen.push({ pfad, wahl }); return spur.antwort ? spur.antwort(pfad, wahl) : { status: 503, json: async () => ({}), blob: async () => ({}) }; };
  `,
  );
  // Die Uhr gehört dem Prüfstand (``zeit.vor``), und ein Zeitgeber läuft nie von selbst: ``spur.uhren``
  // sammelt ihn, die Szene ruft ihn, wann sie will.
  const uhr = { jetzt: 1_700_000_000_000 };
  Date.now = () => uhr.jetzt;
  const m = await import(pathToFileURL(join(dir, 'bildschirm.js')).href);
  const b = await import(pathToFileURL(join(dir, 'buehne.js')).href);
  b.spur.uhren = [];
  globalThis.setTimeout = (fn, ms) => {
    b.spur.uhren.push({ fn, ms });
    return b.spur.uhren.length;
  };
  const leer = async () => {
    for (let i = 0; i < 8; i += 1) await new Promise((fertig) => setImmediate(fertig));
  };
  const aufraeumen = () => rmSync(dir, { recursive: true, force: true });
  const werkzeug = {
    wandgeraet: () => false,
    beiMehrInfo: (fn) => {
      b.spur.mehrInfo = fn;
      return () => {
        b.spur.mehrInfo = null;
      };
    },
    panel: () => null,
  };
  const zeit = {
    vor: (ms) => {
      uhr.jetzt += ms;
    },
  };
  return { m, spur: b.spur, leer, aufraeumen, werkzeug, zeit };
}

/**
 * Ein Zustand ``z`` der Bühnenhilfe, wie ``ebenenZeichnen`` ihn baut, mit einer Kamera, die frontal auf
 * die Wand schaut (Weltpunkt → Pixel linear, alles vor der Kamera). Möbel je Etage; ``basis`` je Etage.
 */
function buehnenZustand(a, wahl = {}) {
  const etagen = wahl.etagen || { eg: [TV_WAND] };
  const basis = wahl.basis || { eg: 0, og: 2.6 };
  const rechteck = () => ({ left: 0, top: 0, width: 1000, height: 700, right: 1000, bottom: 700 });
  const viewer = {
    floors: Object.entries(etagen).map(([id, furniture]) => ({ floor: { id, furniture } })),
    viewKey: [1, 2, 3],
    scene: { updateMatrixWorld() {}, traverse() {} },
    renderer: { domElement: { getBoundingClientRect: rechteck } },
    camera: { position: { x: 3, y: 1.3, z: 5 } },
  };
  if (wahl.rayAt !== null) {
    viewer.rayAt = wahl.rayAt || (() => ({ intersectObjects: () => [] }));
  }
  const aufrufe = { basis: [] };
  const z = {
    buehne: { isConnected: true, getBoundingClientRect: rechteck },
    breite: 1000,
    hoehe: 700,
    etage: wahl.etage === undefined ? 'eg' : wahl.etage,
    raum: null,
    ruhig: wahl.ruhig !== false,
    basis: (id) => {
      aufrufe.basis.push(id);
      return basis[id] ?? null;
    },
    etageSichtbar: wahl.etageSichtbar || (() => true),
    projiziere: (x, y) => ({ x: 100 + x * 150, y: 650 - y * 150, vor: true }),
    viewer,
  };
  const ebene = () => a.spur.ebenen['bildschirm-ebene'];
  return {
    z,
    aufrufe,
    zeichnen: () => ebene().zeichnen(z),
    /** Der Zeitgeber, den die letzte Zeichnung gestellt hat: Strahlenprobe und Wiedereinblenden. */
    ruhe: () => {
      const letzter = a.spur.uhren[a.spur.uhren.length - 1];
      if (letzter) letzter.fn();
    },
  };
}

/** Eine Antwort des Hubs, wie die Route sie gibt (erfundene Werte). */
const LAGE = (extra = {}) => ({
  revision: 3,
  geteilt: false,
  darf_einrichten: false,
  bilder: true,
  bildschirme: [
    {
      moebel: 'tv1', art: 'tv_wall', etage: 'eg', entity: 'media_player.fernseher', name: 'Fernseher', an: true, app: 'Netflix',
      farbe: '#e50914', schrift: '#ffffff', titel: 'Dark', zeichen: 'D', quelle: { art: 'auto' }, bild: false, tafel: null,
      beobachten: ['media_player.fernseher'],
    },
    {
      moebel: 'pult', art: 'desk', etage: 'eg', entity: null, name: null, an: true, app: null, farbe: null, schrift: null,
      titel: null, zeichen: null, quelle: { art: 'kamera', id: 'camera.eingang' }, bild: true, tafel: null, beobachten: [],
    },
  ],
  ...extra,
});

const JSON_ANTWORT = (wert) => ({ status: 200, json: async () => wert, blob: async () => ({}) });
const HUB = (lage = LAGE()) => (pfad) => {
  if (pfad === 'bildschirme') return JSON_ANTWORT(lage);
  if (pfad.startsWith('kamerabild/')) return { status: 200, blob: async () => ({}), json: async () => ({}) };
  if (pfad === 'bildschirmblatt' || pfad === 'kamerazugriff') return JSON_ANTWORT({ ok: true });
  return { status: 404, json: async () => ({}), blob: async () => ({}) };
};
const pfade = (spur) => spur.anfragen.map((a) => a.pfad);

const TV_WAND = { id: 'a', type: 'tv_wall', x: 3, z: 0.1, rotation: 0, w: 1.2, d: 0.1, h: 0.7 };
const TV_BRETT = { id: 'b', type: 'tv_board', x: 5.2, z: 0.4, rotation: 0, w: 1.4, d: 0.4, h: 0.9 };
// Ein Pult, das von vorn zu sehen ist (das gewöhnliche ``PULT`` ist gedreht und steht mit dem Rücken zur Kamera).
const PULT_VORN = { id: 'c', type: 'desk', x: 1.5, z: 0.5, rotation: 0, w: 1.4, d: 0.7, h: 0.75 };
const PULT = { id: 'c', type: 'desk', x: 1, z: 3.2, rotation: 180, w: 1.4, d: 0.7, h: 0.75 };

const SZENEN = {
  async konstanten() {
    const m = await lade();
    return {
      abfrageMs: m.ABFRAGE_MS, bildMs: m.BILD_MS, blattMs: m.BILD_BLATT_MS, breiteBild: m.BREITE_BILD, breiteBlatt: m.BREITE_BLATT,
      leerlaufMs: m.LEERLAUF_MS, maxGleichzeitig: m.MAX_GLEICHZEITIG, maxBildschirme: m.MAX_BILDSCHIRME, sprungPx: m.SPRUNG_PX,
      ruheMs: m.RUHE_MS, fruehAbstandMs: m.FRUEH_ABSTAND_MS, flaecheB: m.FLAECHE_B, spalten: m.PROBE_SPALTEN, zeilen: m.PROBE_ZEILEN,
      toleranzM: m.PROBE_TOLERANZ_M, verdecktAnteil: m.VERDECKT_ANTEIL, maxText: m.MAX_TEXT, maxRegeln: m.MAX_REGELN,
      speicherKey: m.SPEICHER_KEY, arten: [...m.ARTEN],
      alterMaxMs: m.BILD_ALTER_MAX_MS, spielraumMs: m.BILD_SPIELRAUM_MS, maxAuswahl: m.MAX_AUSWAHL, symbole: [...m.SYMBOLE],
    };
  },

  async laden_ohne_nebenwirkung() {
    const vorher = { ...gezaehlt };
    const m = await lade();
    return { vorher, nachher: { ...gezaehlt }, exporte: Object.keys(m).sort() };
  },

  async einstellung_und_standard() {
    const m = await lade();
    return {
      leer: m.einstellungLesen(null),
      kaputt: m.einstellungLesen('{nein'),
      liste: m.einstellungLesen('[1,2]'),
      fremd: m.einstellungLesen(JSON.stringify({ an: true, evil: 'x' })),
      keinBoolean: m.einstellungLesen(JSON.stringify({ an: 'ja' })),
      aus: m.einstellungLesen(JSON.stringify({ an: false })),
      standardNormal: m.standardAn({ geteilt: false }),
      standardGeteilt: m.standardAn({ geteilt: true }),
      standardOhne: m.standardAn(),
      gewaehltGiltVorStandard: [m.wirksamAn({ an: true }, false), m.wirksamAn({ an: false }, true), m.wirksamAn({ an: null }, true), m.wirksamAn(null, false)],
      farben: [m.farbe('#AABBCC'), m.farbe('red'), m.farbe('url(javascript:1)'), m.farbe('#abc'), m.farbe(5)],
    };
  },

  async flaeche_je_moebelart() {
    const m = await lade();
    const aus = {};
    for (const [name, mb] of Object.entries({ wand: TV_WAND, brett: TV_BRETT, pult: PULT })) {
      const l = m.flaecheLokal(mb);
      const ma = m.flaecheMasse(mb);
      aus[name] = { lokal: Object.fromEntries(Object.entries(l).map(([k, v]) => [k, gerundet(v)])), masse: { breite: gerundet(ma.breite), hoehe: gerundet(ma.hoehe) }, elementHoehe: m.elementHoehe(ma) };
    }
    // Ein sehr breiter Fernseher auf dem Brett: Die Breite ist bei 1,45 m gedeckelt.
    const breit = m.flaecheMasse({ ...TV_BRETT, w: 3 });
    aus.brettGedeckelt = { breite: gerundet(breit.breite), hoehe: gerundet(breit.hoehe) };
    aus.unbrauchbar = [m.flaecheLokal(null), m.flaecheLokal({ ...TV_WAND, type: 'sofa' }), m.flaecheLokal({ ...TV_WAND, w: 0 }), m.flaecheLokal({ ...TV_WAND, h: NaN }), m.flaecheLokal({ ...TV_WAND, d: '0.1' })];
    aus.elementHoeheOhneMasse = m.elementHoehe(null);
    aus.elementHoeheGeklemmt = [m.elementHoehe({ breite: 1, hoehe: 100 }), m.elementHoehe({ breite: 100, hoehe: 1 })];
    return aus;
  },

  async ecken_im_raum() {
    const m = await lade();
    return {
      wand: ecken(m.flaecheEcken(TV_WAND, 0)),
      wandObergeschoss: ecken(m.flaecheEcken(TV_WAND, 2.6)),
      wandGedreht90: ecken(m.flaecheEcken({ ...TV_WAND, rotation: 90 }, 0)),
      brett: ecken(m.flaecheEcken(TV_BRETT, 0)),
      pult180: ecken(m.flaecheEcken(PULT, 0)),
      ohneBasis: m.flaecheEcken(TV_WAND, NaN),
      ohneLage: m.flaecheEcken({ ...TV_WAND, x: undefined }, 0),
      mitte: m.flaechenPunkt(m.flaecheEcken(TV_WAND, 0), 0.5, 0.5),
      obenLinks: m.flaechenPunkt(m.flaecheEcken(TV_WAND, 0), 0, 0),
    };
  },

  async abbildung() {
    const m = await lade();
    // Ein Viereck in Perspektive: oben schmaler als unten.
    const viereck = [[120, 40], [280, 55], [300, 160], [100, 150]];
    const B = 320;
    const H = 180;
    const mat = m.homographie(viereck, B, H);
    const eckenAbb = [[0, 0], [B, 0], [B, H], [0, H]].map(([x, y]) => m.abbilden(mat, x, y));
    const abw = eckenAbb.map((q, i) => Math.hypot(q[0] - viereck[i][0], q[1] - viereck[i][1]));
    // Ein Punkt in der Mitte liegt im Viereck (Schnittpunkt der Diagonalen ist es sicher).
    const mitte = m.abbilden(mat, B / 2, H / 2);
    // Ein achsenparalleles Rechteck: reine Verschiebung und Skalierung.
    const rechteck = m.homographie([[10, 20], [110, 20], [110, 70], [10, 70]], 100, 50);
    return {
      matrix: mat.length,
      maxAbweichung: gerundet(Math.max(...abw), 6),
      mitte: [gerundet(mitte[0], 2), gerundet(mitte[1], 2)],
      rechteck: rechteck.map((x) => gerundet(x, 6)),
      text: m.matrixText(viereck, B, H).startsWith('matrix3d(') && m.matrixText(viereck, B, H).endsWith(')'),
      entartet: [m.homographie([[0, 0], [0, 0], [0, 0], [0, 0]], 100, 50), m.homographie([[0, 0], [100, 0], [200, 0], [300, 0]], 100, 50), m.homographie([[0, 0], [1, 1]], 100, 50), m.homographie([[0, 0], [NaN, 0], [1, 1], [0, 1]], 100, 50), m.homographie(viereck, 0, 10)],
      matrixTextEntartet: m.matrixText([[0, 0], [0, 0], [0, 0], [0, 0]], 100, 50),
    };
  },

  async vorderseite_bild_sprung() {
    const m = await lade();
    const vorn = [[100, 100], [200, 100], [200, 150], [100, 150]]; // im Uhrzeigersinn (y nach unten)
    const hinten = [[100, 100], [100, 150], [200, 150], [200, 100]];
    const flach = [[100, 100], [200, 100], [300, 100], [400, 100]];
    return {
      vorn: m.vorderseite(vorn),
      hinten: m.vorderseite(hinten),
      flach: m.vorderseite(flach),
      imBildGanz: m.imBild(vorn, 1000, 700),
      imBildTeils: m.imBild([[-50, 10], [50, 10], [50, 60], [-50, 60]], 1000, 700),
      imBildNicht: [m.imBild([[-50, 10], [-10, 10], [-10, 60], [-50, 60]], 1000, 700), m.imBild([[1100, 10], [1200, 10], [1200, 60], [1100, 60]], 1000, 700)],
      sprungKlein: m.sprung(vorn, vorn.map(([x, y]) => [x + 3, y + 3])),
      sprungGross: m.sprung(vorn, vorn.map(([x, y], i) => (i === 2 ? [x + 9, y] : [x, y]))),
      sprungAchtGenau: m.sprung(vorn, vorn.map(([x, y]) => [x + 8, y])),
      sprungOhneAlt: [m.sprung(null, vorn), m.sprung(undefined, vorn), m.sprung(vorn, null)],
    };
  },

  async urteile() {
    const m = await lade();
    const bg = (e) => m.sichtUrteil({ etageOk: true, ruhig: true, vor: true, vorn: true, imBild: true, bewegt: false, verdeckt: false, ...e });
    return {
      verdeckt: [m.verdecktUrteil({ frei: 35, gesamt: 35 }), m.verdecktUrteil({ frei: 30, gesamt: 35 }), m.verdecktUrteil({ frei: 29, gesamt: 35 }), m.verdecktUrteil({ frei: 0, gesamt: 35 })],
      verdecktRand: [m.verdecktUrteil({ frei: 85, gesamt: 100 }), m.verdecktUrteil({ frei: 84, gesamt: 100 })],
      verdecktUnsinn: [m.verdecktUrteil({ frei: 5, gesamt: 0 }), m.verdecktUrteil({ frei: NaN, gesamt: 35 }), m.verdecktUrteil({})],
      zeigt: bg({}),
      etage: bg({ etageOk: false }),
      bewegungRuhig: bg({ ruhig: false }),
      hinterKamera: bg({ vor: false }),
      rueckseite: bg({ vorn: false }),
      nichtImBild: bg({ imBild: false }),
      bewegt: bg({ bewegt: true }),
      verdecktGrund: bg({ verdeckt: true }),
      nochNichtGeprueft: bg({ verdeckt: undefined }),
      reihenfolge: [bg({ etageOk: false, ruhig: false, verdeckt: true }).grund, bg({ vorn: false, verdeckt: true }).grund],
      saetze: Object.fromEntries(['etage', 'bewegung', 'ausserhalb', 'rueckseite', 'verdeckt', 'pruefung', 'nein', null].map((g) => [String(g), m.grundText(g)])),
      grundTextProto: m.grundText('constructor') + m.grundText('__proto__') + m.grundText('toString'),
    };
  },

  async moebel_lesen() {
    const m = await lade();
    const etage = (id, furniture) => ({ floor: { id, furniture } });
    const ok = m.moebelLesen({ floors: [etage('eg', [TV_WAND, TV_BRETT, { id: 'sofa', type: 'sofa', x: 1, z: 1, w: 2, d: 1, h: 0.8 }]), etage('og', [PULT])] });
    const mitMuell = m.moebelLesen({
      floors: [etage('eg', [null, 5, { id: 7, type: 'tv_wall', x: 1, z: 1, w: 1, d: 1, h: 1 }, { ...TV_WAND, id: 'x', w: 0 }, { ...TV_WAND, id: 'y', x: 'links' }, { ...TV_WAND, id: 'z', rotation: 'schief' }, { ...TV_WAND, id: 'gut', pictures: ['x'], frame_source: 'https://aussen.example/' }])],
    });
    return {
      ids: [...ok.moebel.keys()],
      etagen: [...ok.moebel.values()].map((x) => x.etage),
      fehltKeines: ok.fehlt,
      felder: Object.keys(ok.moebel.get('a')).sort(),
      muellIds: [...mitMuell.moebel.keys()],
      schiefeRotation: mitMuell.moebel.get('z') ? mitMuell.moebel.get('z').rotation : 'weg',
      ohneFloors: m.moebelLesen({}).fehlt,
      ohneListe: m.moebelLesen({ floors: 'x' }).fehlt,
      ohneNull: m.moebelLesen(null).fehlt,
      ohneFurniture: m.moebelLesen({ floors: [{ floor: {} }] }).fehlt,
      ohneFloor: m.moebelLesen({ floors: [{}] }).fehlt,
      leerOk: m.moebelLesen({ floors: [] }).fehlt,
    };
  },

  async antwort_auswerten() {
    const m = await lade();
    const gut = m.antwortAuswerten({
      revision: 4, geteilt: true, darf_einrichten: true, bilder: true,
      bildschirme: [
        {
          moebel: 'tv1', art: 'tv_wall', etage: 'eg', entity: 'media_player.tv', name: 'TV', an: true, app: 'Plex', farbe: '#E5A00D', schrift: '#111111',
          titel: 'Tatort', zeichen: 'T', quelle: { art: 'kamera', id: 'camera.flur' }, bild: true,
          tafel: { farbe: '#c62828', schrift: '#ffffff', symbol: 'ausruf', text: 'Rauch' }, beobachten: ['sensor.a'],
          regeln: [{ fuehler: 'sensor.a', vergleich: 'ueber', wert: '25', tafel: { farbe: 'rot', symbol: 'ausruf', text: 'Heiss' } }],
        },
      ],
      auswahl: { kameras: [{ id: 'camera.flur', name: 'Flur' }], fuehler: [{ id: 'sensor.a', name: 'A' }], palette: [{ name: 'rot', farbe: '#c62828', schrift: '#ffffff' }, { name: 'bunt', farbe: 'javascript:1', schrift: '#fff' }] },
    });
    const boese = m.antwortAuswerten({
      bildschirme: [
        { moebel: 'x'.repeat(200), art: 'tv_wall', farbe: 'url(https://aussen.example/a.png)', schrift: 'red', an: 'ja', app: 'A'.repeat(100), titel: 'T'.repeat(200), zeichen: 'ÄÖÜ',
          quelle: { art: 'kamera', id: 'lock.haustuer' }, bild: 'true', tafel: { farbe: 'rot', text: 'x' }, beobachten: [1, 'a', null], regeln: 'nein' },
        { moebel: 'sofa', art: 'sofa' },
        null,
        { moebel: 3, art: 'desk' },
      ],
    });
    const b = boese.bildschirme[0];
    return {
      revision: gut.revision, geteilt: gut.geteilt, darfEinrichten: gut.darfEinrichten, bilder: gut.bilder,
      farbe: gut.bildschirme[0].farbe, quelle: gut.bildschirme[0].quelle, tafel: gut.bildschirme[0].tafel, regel: gut.bildschirme[0].regeln[0],
      auswahlKameras: gut.auswahl.kameras, auswahlPalette: gut.auswahl.palette,
      boeseAnzahl: boese.bildschirme.length, boeseMoebelLaenge: b.moebel.length, boeseFarbe: b.farbe, boeseSchrift: b.schrift, boeseAn: b.an, boeseAppLaenge: b.app.length,
      boeseTitelLaenge: b.titel.length, boeseZeichen: b.zeichen, boeseQuelle: b.quelle, boeseBild: b.bild, boeseTafel: b.tafel, boeseBeobachten: b.beobachten, boeseRegeln: b.regeln,
      keineAuswahlOhneRecht: m.antwortAuswerten({ bildschirme: [], darf_einrichten: false, auswahl: { kameras: [{ id: 'camera.a', name: 'A' }] } }).auswahl,
      keineAntwort: [m.antwortAuswerten(null), m.antwortAuswerten({}), m.antwortAuswerten({ bildschirme: 'x' }), m.antwortAuswerten('x')],
      hoechstens40: m.antwortAuswerten({ bildschirme: Array.from({ length: 60 }, (_x, i) => ({ moebel: `m${i}`, art: 'desk' })) }).bildschirme.length,
    };
  },

  async inhalt_art_und_ziele() {
    const m = await lade();
    const e = (extra) => ({ moebel: 'm', quelle: { art: 'auto' }, an: true, app: 'Netflix', farbe: '#e50914', bild: false, tafel: null, ...extra });
    const kam = (id, extra) => e({ moebel: id, quelle: { art: 'kamera', id: `camera.${id}` }, bild: true, ...extra });
    return {
      art: {
        app: m.inhaltsArt(e()),
        aus: m.inhaltsArt(e({ quelle: { art: 'aus' } })),
        geraetAus: m.inhaltsArt(e({ an: false })),
        ohneApp: m.inhaltsArt(e({ app: null })),
        ohneFarbe: m.inhaltsArt(e({ farbe: null })),
        tafel: m.inhaltsArt(e({ quelle: { art: 'fuehler' }, tafel: { farbe: '#c62828', text: 'x' } })),
        fuehlerOhneTafelFaelltAufApp: m.inhaltsArt(e({ quelle: { art: 'fuehler' } })),
        kameraWarten: m.inhaltsArt(kam('a')),
        kameraBild: m.inhaltsArt(kam('a'), { bitmapDa: true }),
        // Das Probierkonto: Die Kamera ist gewählt, der Hub sagt aber ``bild: false`` -> wie Automatisch.
        kameraOhneErlaubnis: m.inhaltsArt(kam('a', { bild: false })),
        kameraOhneErlaubnisMitBitmap: m.inhaltsArt(kam('a', { bild: false }), { bitmapDa: true }),
        nichts: m.inhaltsArt(null),
      },
      schluessel: {
        app: m.inhaltsSchluessel(e({ titel: 'A', zeichen: 'A' }), 'app'),
        appAndererTitel: m.inhaltsSchluessel(e({ titel: 'B', zeichen: 'B' }), 'app'),
        kamera: [m.inhaltsSchluessel(e(), 'kamera', 5), m.inhaltsSchluessel(e(), 'kamera', 6)],
        tafel: m.inhaltsSchluessel(e({ tafel: { farbe: '#c62828', text: 'a' } }), 'tafel'),
        nichts: m.inhaltsSchluessel(e(), 'nichts'),
      },
      ziele: {
        zweiGleicheKamerasEineHolung: m.kameraZiele({ bildschirme: [kam('a'), { ...kam('a'), moebel: 'b' }], gezeigt: new Set(['m', 'a', 'b']), blattId: null }),
        nurGezeigte: m.kameraZiele({ bildschirme: [kam('a'), kam('b')], gezeigt: new Set(['b']), blattId: null }),
        blattGrosser: m.kameraZiele({ bildschirme: [kam('a'), { ...kam('a'), moebel: 'b' }], gezeigt: new Set(['a', 'b']), blattId: 'b' }),
        blattAuchUngezeigt: m.kameraZiele({ bildschirme: [kam('a')], gezeigt: new Set(), blattId: 'a' }),
        ohneErlaubnis: m.kameraZiele({ bildschirme: [kam('a', { bild: false })], gezeigt: new Set(['a']), blattId: 'a' }),
        keineKameraQuelle: m.kameraZiele({ bildschirme: [e({ moebel: 'a' })], gezeigt: new Set(['a']), blattId: 'a' }),
        ohneId: m.kameraZiele({ bildschirme: [e({ moebel: 'a', bild: true, quelle: { art: 'kamera' } })], gezeigt: new Set(['a']), blattId: 'a' }),
        leer: m.kameraZiele({ bildschirme: null, gezeigt: null, blattId: null }),
      },
    };
  },

  async takt_und_stempel() {
    const m = await lade();
    return {
      stempel: m.zustandsStempel({ 'a.x': { state: 'on' }, 'b.y': { state: 'off' }, 'c.z': { state: 5 } }, ['a.x', 'b.y', 'c.z', 'd.fehlt']),
      stempelOhneZustaende: [m.zustandsStempel(null, ['a']), m.zustandsStempel({}, null)],
      beobachtete: m.beobachtete([{ beobachten: ['b.y', 'a.x'] }, { beobachten: ['a.x'] }, {}, null]),
      abfrage: [m.abfrageNoetig({ hatDaten: false, ebeneAn: false, fensterOffen: false }), m.abfrageNoetig({ hatDaten: true, ebeneAn: false, fensterOffen: false }), m.abfrageNoetig({ hatDaten: true, ebeneAn: true, fensterOffen: false }), m.abfrageNoetig({ hatDaten: true, ebeneAn: false, fensterOffen: true })],
      leerlauf: [
        m.leerlaufVorbei({ gilt: true, letzteBeruehrung: 0, jetzt: m.LEERLAUF_MS }),
        m.leerlaufVorbei({ gilt: true, letzteBeruehrung: 0, jetzt: m.LEERLAUF_MS - 1 }),
        m.leerlaufVorbei({ gilt: false, letzteBeruehrung: 0, jetzt: 10 * m.LEERLAUF_MS }),
        m.leerlaufVorbei({ gilt: undefined, letzteBeruehrung: 0, jetzt: 10 * m.LEERLAUF_MS }),
      ],
      frueh: [m.fruehFaellig(0, 100), m.fruehFaellig(1000, 1000 + m.FRUEH_ABSTAND_MS - 1), m.fruehFaellig(1000, 1000 + m.FRUEH_ABSTAND_MS)],
    };
  },

  async zeichnen() {
    const m = await lade();
    const lauf = (art, e, bitmap) => {
      const { g, aufruf } = malbrett();
      m.inhaltZeichnen(g, 320, 180, art, e, bitmap);
      return aufruf;
    };
    const texte = (a) => a.filter((x) => x[0] === 'fillText').map((x) => x[1]);
    const app = lauf('app', { farbe: '#e50914', schrift: '#ffffff', app: 'Netflix', titel: 'Dark Matter · Folge 3', zeichen: 'D' });
    const tafel = lauf('tafel', { tafel: { farbe: '#c62828', schrift: '#ffffff', symbol: 'ausruf', text: 'Rauch im Flur' } });
    const tafelNurSymbol = lauf('tafel', { tafel: { farbe: '#2e7d32', schrift: '#ffffff', symbol: 'haken', text: '' } });
    const kamera = lauf('kamera', {}, { width: 640, height: 360 });
    const kameraOhneBild = lauf('kamera', {}, null);
    const warten = lauf('warten', {});
    const nichts = lauf('nichts', { farbe: '#e50914', app: 'Netflix' });
    const boesesMarkup = lauf('tafel', { tafel: { farbe: '#c62828', schrift: '#fff', symbol: null, text: '<img src=x onerror=alert(1)>' } });
    return {
      appTexte: texte(app), appBuchstabeBlass: app.some((x) => x[0] === '=globalAlpha' && x[1] < 0.5),
      tafelTexte: texte(tafel), tafelNurSymbolTexte: texte(tafelNurSymbol), tafelNurSymbolHatLinien: tafelNurSymbol.some((x) => x[0] === 'stroke'),
      kameraBildGemalt: kamera.filter((x) => x[0] === 'drawImage').length, kameraGemalt: kamera.find((x) => x[0] === 'drawImage').slice(2).map((x) => gerundet(x, 2)),
      kameraOhneBild: kameraOhneBild.map((x) => x[0]),
      warten: warten.map((x) => x[0]), nichts: nichts.map((x) => x[0]),
      markupBleibtText: texte(boesesMarkup),
      nurClearBeiNichts: nichts.length === 1 && nichts[0][0] === 'clearRect',
    };
  },

  async umbrechen_und_symbole() {
    const m = await lade();
    const messen = (t) => t.length * 10;
    const alleSymbole = {};
    for (const name of ['ausruf', 'haken', 'kreuz', 'tuer', 'tropfen', 'person', 'gibtsnicht']) {
      const { g, aufruf } = malbrett();
      m.symbolZeichnen(g, name, 50, 50, 30, '#fff');
      alleSymbole[name] = { linien: aufruf.filter((x) => x[0] === 'stroke' || x[0] === 'fill').length, schrift: aufruf.some((x) => x[0] === 'fillText' || x[0] === 'strokeText'), gerettet: aufruf[0][0] === 'save' && aufruf[aufruf.length - 1][0] === 'restore' };
    }
    return {
      kurz: m.umbrechen('Kein Rauch', 200, messen),
      zweiZeilen: m.umbrechen('Fenster in der Küche ist offen', 150, messen),
      langesWort: m.umbrechen('Donaudampfschifffahrtsgesellschaft', 100, messen, 3),
      abgeschnitten: m.umbrechen('eins zwei drei vier fünf sechs sieben acht neun zehn', 100, messen, 2),
      leer: [m.umbrechen('', 100, messen), m.umbrechen(null, 100, messen), m.umbrechen('   ', 100, messen)],
      keineLeereZeile: m.umbrechen('a Donaudampfschiff', 50, messen, 5).every((z) => z.length > 0),
      alleSymbole,
    };
  },

  async regeln_und_speichern() {
    const m = await lade();
    const regel = (extra = {}, tafel = {}) => ({ fuehler: 'binary_sensor.rauch', vergleich: 'gleich', wert: 'on', tafel: { farbe: 'rot', symbol: 'ausruf', text: 'Rauch', ...tafel }, ...extra });
    const auswahl = { kameras: [{ id: 'camera.flur', name: 'Flur' }], fuehler: [{ id: 'binary_sensor.rauch', name: 'Rauch' }], palette: [] };
    const k = (art, extra = {}) => m.speicherKoerper('tv1', { art, kamera: '', regeln: [], ...extra }, auswahl);
    return {
      fehler: {
        vollstaendig: m.regelFehler(regel()),
        schloss: m.regelFehler(regel({ fuehler: 'lock.haustuer' })),
        alarm: m.regelFehler(regel({ fuehler: 'alarm_control_panel.anlage' })),
        kamera: m.regelFehler(regel({ fuehler: 'camera.flur' })),
        ohneFuehler: m.regelFehler(regel({ fuehler: '' })),
        ohneWert: m.regelFehler(regel({ wert: '  ' })),
        wertZuLang: m.regelFehler(regel({ wert: 'x'.repeat(25) })),
        wertVierundzwanzig: m.regelFehler(regel({ wert: 'x'.repeat(24) })),
        ueberOhneZahl: m.regelFehler(regel({ vergleich: 'ueber', wert: 'warm' })),
        ueberMitZahl: m.regelFehler(regel({ vergleich: 'ueber', wert: '21.5' })),
        vergleichUnbekannt: m.regelFehler(regel({ vergleich: 'etwa' })),
        textZuLang: m.regelFehler(regel({}, { text: 'x'.repeat(25) })),
        tafelLeer: m.regelFehler(regel({}, { symbol: null, text: '' })),
        nurText: m.regelFehler(regel({}, { symbol: null, text: 'Offen' })),
        nichts: m.regelFehler(null),
      },
      neu: m.regelNeu(auswahl),
      neuOhneAuswahl: m.regelNeu(null).fuehler,
      entwurf: m.entwurfAus({ quelle: { art: 'kamera', id: 'camera.flur' }, regeln: [regel()] }),
      entwurfLeer: m.entwurfAus(null),
      speichern: {
        auto: k('auto'),
        aus: k('aus'),
        unbekannt: k('video'),
        kameraOhneWahl: k('kamera'),
        kameraUnbekannt: k('kamera', { kamera: 'camera.fremd' }),
        kameraGut: k('kamera', { kamera: 'camera.flur' }),
        fuehlerOhneRegel: k('fuehler'),
        fuehlerMitFehler: k('fuehler', { regeln: [regel(), regel({ wert: '' })] }),
        fuehlerGut: k('fuehler', { regeln: [regel({ wert: ' on ' }, { text: ' Rauch ' })] }),
        autoBehaeltVollstaendige: k('auto', { regeln: [regel(), regel({ wert: '' })] }),
        siebenRegeln: k('fuehler', { regeln: Array.from({ length: 7 }, () => regel()) }).koerper.bildschirme.tv1.regeln.length,
        ohneEntwurf: m.speicherKoerper('tv1', null, auswahl),
      },
    };
  },

  async fenster_und_saetze() {
    const m = await lade();
    const auswahl = { kameras: [{ id: 'camera.flur', name: 'Flur' }] };
    return {
      raum: {
        mitDock: m.fensterRaum({ buehneOben: 0, buehneUnten: 700, dockOben: 640 }),
        ohneDock: m.fensterRaum({ buehneOben: 0, buehneUnten: 700, dockOben: null }),
        niedrig: m.fensterRaum({ buehneOben: 0, buehneUnten: 300, dockOben: 240 }),
        unsinn: m.fensterRaum({ buehneOben: 0, buehneUnten: 0, dockOben: 0 }),
        dockAusserhalb: m.fensterRaum({ buehneOben: 100, buehneUnten: 700, dockOben: 50 }),
      },
      quelle: {
        auto: m.quelleText({ quelle: { art: 'auto' } }, auswahl),
        kamera: m.quelleText({ quelle: { art: 'kamera', id: 'camera.flur' }, bild: true }, auswahl),
        kameraUnbekannt: m.quelleText({ quelle: { art: 'kamera', id: 'camera.fremd' }, bild: true }, auswahl),
        kameraOhneAuswahl: m.quelleText({ quelle: { art: 'kamera', id: 'camera.flur' }, bild: true }, null),
        fuehler: m.quelleText({ quelle: { art: 'fuehler' } }, null),
        aus: m.quelleText({ quelle: { art: 'aus' } }, null),
        nichts: m.quelleText(null, null),
      },
      laeuft: {
        an: m.laeuftText({ entity: 'x', an: true, app: 'Netflix', titel: 'Dark', quelle: { art: 'auto' } }),
        nurApp: m.laeuftText({ entity: 'x', an: true, app: 'Plex', titel: null, quelle: { art: 'auto' } }),
        anOhneAlles: m.laeuftText({ entity: 'x', an: true, quelle: { art: 'auto' } }),
        aus: m.laeuftText({ entity: 'x', an: false, quelle: { art: 'auto' } }),
        ohneGeraet: m.laeuftText({ entity: null, quelle: { art: 'auto' } }),
        ohneGeraetMitTafel: m.laeuftText({ entity: null, tafel: { text: 'Kein Rauch' }, quelle: { art: 'fuehler' } }),
        abgeschaltet: m.laeuftText({ entity: 'x', an: true, quelle: { art: 'aus' } }),
        nichts: m.laeuftText(null),
      },
    };
  },

  async einrichten_ohne_anfragen() {
    const a = await mitAttrappe();
    try {
      a.spur.antwort = HUB();
      a.m.start(a.werkzeug);
      const nach = {
        knopf: a.spur.knopfName, knopfId: a.spur.knopfId, takte: Object.keys(a.spur.takte).sort(), ebenen: Object.fromEntries(Object.entries(a.spur.ebenen).map(([k, v]) => [k, v.schicht])),
        braucht: a.spur.ebenen['bildschirm-ebene'].braucht, gruppen: Object.keys(a.spur.gruppen), anfragen: a.spur.anfragen.length, hatHaken: typeof a.spur.mehrInfo === 'function',
        gelesen: a.spur.gelesen, bildMs: a.spur.takte['bildschirm-bilder'].ms(), lageMs: a.spur.takte['bildschirm-lage'].ms,
      };
      // Ein zweiter Aufruf von start richtet nichts doppelt ein.
      a.m.start(a.werkzeug);
      nach.knopfNochEiner = Object.keys(a.spur.takte).length;
      return nach;
    } finally {
      a.aufraeumen();
    }
  },

  async die_erste_frage_stellt_immer_und_der_haken_nimmt_nur_bildschirme_dieses_hauses() {
    const a = await mitAttrappe();
    try {
      a.spur.antwort = HUB();
      a.m.start(a.werkzeug);
      a.spur.takte['bildschirm-lage'].fn();
      await a.leer();
      const d1 = a.m.diagnose();
      const haken = a.spur.mehrInfo;
      const fremd = haken('media_player.irgendwas');
      const keinText = haken(5);
      const vorherAnfragen = pfade(a.spur).filter((p) => p === 'bildschirmblatt').length;
      const eigen = haken('media_player.fernseher');
      await a.leer();
      const d2 = a.m.diagnose();
      const nachherBlatt = pfade(a.spur).filter((p) => p === 'bildschirmblatt').length;
      // Dasselbe Blatt noch einmal: Das Öffnen kommt nur einmal ins Protokoll.
      haken('media_player.fernseher');
      a.spur.takte['bildschirm-lage'].fn();
      await a.leer();
      const nachZweitem = pfade(a.spur).filter((p) => p === 'bildschirmblatt').length;
      return {
        hatDaten: d1.hatDaten, bildschirme: d1.bildschirme, fremd, keinText, vorherAnfragen, eigen, blatt: d2.blattId, fensterOffen: d2.fensterOffen, nachherBlatt, nachZweitem,
        pfade: [...new Set(pfade(a.spur))].sort(), gruppeGeoeffnet: a.spur.gruppeGeoeffnet,
        schaltet: pfade(a.spur).filter((p) => /ruf|dienst|befehl|schalt|command/i.test(p)),
      };
    } finally {
      a.aufraeumen();
    }
  },

  async ein_geteiltes_tablet_ist_ohne_wahl_still() {
    const a = await mitAttrappe();
    try {
      a.spur.antwort = HUB(LAGE({ geteilt: true }));
      a.m.start(a.werkzeug);
      a.spur.takte['bildschirm-lage'].fn();
      await a.leer();
      const d = a.m.diagnose();
      const haken = a.spur.mehrInfo('media_player.fernseher');
      return { geteilt: d.geteilt, ebeneAn: d.ebeneAn, haken, blatt: a.m.diagnose().blattId };
    } finally {
      a.aufraeumen();
    }
  },

  async ein_gewaehlter_schalter_gilt_auch_auf_dem_geteilten_tablet() {
    const a = await mitAttrappe();
    try {
      a.spur.speicher = JSON.stringify({ an: true });
      a.spur.antwort = HUB(LAGE({ geteilt: true }));
      a.m.start(a.werkzeug);
      a.spur.takte['bildschirm-lage'].fn();
      await a.leer();
      const d = a.m.diagnose();
      return { geteilt: d.geteilt, ebeneAn: d.ebeneAn, gewaehlt: d.gewaehlt };
    } finally {
      a.aufraeumen();
    }
  },

  async ein_verborgenes_haus_holt_keine_bilder() {
    const a = await mitAttrappe();
    try {
      a.spur.antwort = HUB();
      a.m.start(a.werkzeug);
      a.spur.takte['bildschirm-lage'].fn();
      await a.leer();
      a.spur.sichtbar = false;
      const vorher = a.spur.anfragen.length;
      await a.spur.takte['bildschirm-bilder'].fn();
      await a.leer();
      return { neueAnfragen: a.spur.anfragen.length - vorher };
    } finally {
      a.aufraeumen();
    }
  },

  async ruhen_und_ende_geben_alles_frei() {
    const a = await mitAttrappe();
    try {
      a.spur.antwort = HUB();
      a.m.start(a.werkzeug);
      a.spur.takte['bildschirm-lage'].fn();
      await a.leer();
      a.spur.mehrInfo('media_player.fernseher');
      await a.leer();
      const offen = a.m.diagnose();
      a.m.ruhen();
      const ruht = a.m.diagnose();
      const anfragenRuhen = a.spur.anfragen.length;
      await a.leer();
      a.m.ende();
      return {
        offen: { fenster: offen.fensterOffen, blatt: offen.blattId },
        ruht: { fenster: ruht.fensterOffen, blatt: ruht.blattId, daten: ruht.hatDaten, ebeneAn: ruht.ebeneAn },
        nachRuhenKeineAnfragen: a.spur.anfragen.length === anfragenRuhen,
        takteNachEnde: Object.keys(a.spur.takte), hakenNachEnde: a.spur.mehrInfo, gruppenNachEnde: Object.keys(a.spur.gruppen),
      };
    } finally {
      a.aufraeumen();
    }
  },

  async ein_blatt_mit_kamera_holt_gross_und_meldet_je_oeffnen_einmal() {
    const a = await mitAttrappe();
    try {
      const lage = LAGE();
      lage.bildschirme[0].quelle = { art: 'kamera', id: 'camera.eingang' };
      lage.bildschirme[0].bild = true;
      a.spur.antwort = HUB(lage);
      a.m.start(a.werkzeug);
      a.spur.takte['bildschirm-lage'].fn();
      await a.leer();
      const vorBlatt = pfade(a.spur).filter((p) => p === 'kamerazugriff' || p === 'bildschirmblatt').length;
      a.spur.mehrInfo('media_player.fernseher');
      await a.leer();
      a.spur.mehrInfo('media_player.fernseher'); // dasselbe Blatt noch einmal
      a.spur.takte['bildschirm-lage'].fn();
      await a.leer();
      const zugriffe = a.spur.anfragen.filter((x) => x.pfad === 'kamerazugriff');
      return {
        vorBlatt,
        zugriffe: zugriffe.map((x) => x.wahl.inhalt),
        bildPfade: [...new Set(pfade(a.spur).filter((p) => p.startsWith('kamerabild/')))],
        blattMeldungen: pfade(a.spur).filter((p) => p === 'bildschirmblatt').length,
        keinePfadeMitToken: pfade(a.spur).every((p) => !/token|Authorization/i.test(p)),
      };
    } finally {
      a.aufraeumen();
    }
  },

  async ohne_bilderlaubnis_gibt_es_nie_ein_bild_und_kein_kameraprotokoll() {
    const a = await mitAttrappe();
    try {
      const lage = LAGE({ bilder: false });
      lage.bildschirme[0].quelle = { art: 'kamera', id: 'camera.eingang' };
      lage.bildschirme[0].bild = false; // so sagt der Hub es dem Probierkonto
      a.spur.antwort = HUB(lage);
      a.m.start(a.werkzeug);
      a.spur.takte['bildschirm-lage'].fn();
      await a.leer();
      a.spur.mehrInfo('media_player.fernseher');
      await a.leer();
      await a.spur.takte['bildschirm-bilder'].fn();
      await a.leer();
      const d = a.m.diagnose();
      return {
        pfade: [...new Set(pfade(a.spur))].sort(),
        blatt: d.blattId,
        bildAbrufe: d.zaehler.bildAbrufe,
        kameraBilder: d.kameraBilder.length,
      };
    } finally {
      a.aufraeumen();
    }
  },


  // ── Nachbesserung (Punkt 787) ─────────────────────────────────────────

  async nachbesserung_rechnungen() {
    const m = await lade();
    const kam = (id, extra) => ({ moebel: id, quelle: { art: 'kamera', id: `camera.${id}` }, bild: true, ...extra });
    const roh = {
      bildschirme: [{ moebel: 'x', art: 'desk', tafel: { farbe: '#c62828', schrift: '#ffffff', symbol: 'ausruf', text: 'T'.repeat(9999) } }],
      ausgelassen: 7,
    };
    return {
      frisch: [m.bildFrisch(0, 1e12), m.bildFrisch(1e12 - m.BILD_ALTER_MAX_MS, 1e12), m.bildFrisch(1e12 - m.BILD_ALTER_MAX_MS - 1, 1e12)],
      faellig: {
        nieGeholt: m.bildFaellig({ blatt: false, geholt: 0, jetzt: 10 }),
        normalZuFrueh: m.bildFaellig({ blatt: false, geholt: 1000, jetzt: 1000 + m.BILD_MS - m.BILD_SPIELRAUM_MS - 1, breite: 320, geholtBreite: 320 }),
        normalGenau: m.bildFaellig({ blatt: false, geholt: 1000, jetzt: 1000 + m.BILD_MS - m.BILD_SPIELRAUM_MS, breite: 320, geholtBreite: 320 }),
        // Im Blatt-Takt (3 s) ist ein anderes Bild nach 3 s noch nicht dran, das Bild des Blatts schon.
        andereNachDrei: m.bildFaellig({ blatt: false, geholt: 1000, jetzt: 1000 + m.BILD_BLATT_MS, breite: 320, geholtBreite: 320 }),
        blattNachDrei: m.bildFaellig({ blatt: true, geholt: 1000, jetzt: 1000 + m.BILD_BLATT_MS, breite: 640, geholtBreite: 640 }),
        blattZuFrueh: m.bildFaellig({ blatt: true, geholt: 1000, jetzt: 1000 + m.BILD_BLATT_MS - m.BILD_SPIELRAUM_MS - 1, breite: 640, geholtBreite: 640 }),
        blattGroesserSofort: m.bildFaellig({ blatt: true, geholt: 1000, jetzt: 1001, breite: 640, geholtBreite: 320 }),
      },
      verdecktAus: {
        keinErgebnis: m.verdecktAus(null),
        undefiniert: m.verdecktAus(undefined),
        frei: m.verdecktAus({ frei: 35, gesamt: 35 }),
        zuVielVerdeckt: m.verdecktAus({ frei: 10, gesamt: 35 }),
      },
      wirksameQuelle: {
        auto: m.wirksameQuelle({ quelle: { art: 'auto' }, bild: false }),
        kameraMitBild: m.wirksameQuelle(kam('a')),
        kameraOhneBild: m.wirksameQuelle(kam('a', { bild: false })),
        fuehler: m.wirksameQuelle({ quelle: { art: 'fuehler' }, bild: false }),
        nichts: m.wirksameQuelle(null),
      },
      quelleText: {
        kameraMitBild: m.quelleText(kam('flur'), { kameras: [{ id: 'camera.flur', name: 'Flur' }] }),
        // Das Probierkonto: kein Satz über eine Kamera, die es nicht sieht.
        kameraOhneBild: m.quelleText(kam('flur', { bild: false }), { kameras: [{ id: 'camera.flur', name: 'Flur' }] }),
        kameraOhneBildUndAuswahl: m.quelleText(kam('flur', { bild: false }), null),
      },
      saetze: {
        keine: [m.ausgelassenText(0), m.ausgelassenText(undefined), m.ausgelassenText(-3), m.ausgelassenText(1.5)],
        eins: m.ausgelassenText(1),
        mehrere: m.ausgelassenText(9),
        auswahlKeine: m.auswahlAusgelassenText('fuehler', 0),
        auswahlFuehler: m.auswahlAusgelassenText('fuehler', 12),
        auswahlKameras: m.auswahlAusgelassenText('kameras', 3),
      },
      auswerten: {
        ausgelassen: m.antwortAuswerten(roh).ausgelassen,
        ausgelassenUnsinn: [m.antwortAuswerten({ bildschirme: [], ausgelassen: 'viele' }).ausgelassen, m.antwortAuswerten({ bildschirme: [], ausgelassen: -2 }).ausgelassen, m.antwortAuswerten({ bildschirme: [] }).ausgelassen],
        // Ein Text auf der Tafel wird auf der Seite gekürzt, auch wenn der Hub mehr schickte.
        tafelTextLaenge: m.antwortAuswerten(roh).bildschirme[0].tafel.text.length,
        // Dasselbe in der Regel, die das Blatt dem Einrichtenden zeigt (``regelLesen``): Wert und Tafeltext
        // werden dort ebenso gekürzt - eine zweite Stelle, die die Anzeige nicht mitschützt.
        regelTextLaengen: (() => {
          const regel = m.antwortAuswerten({
            bildschirme: [{ moebel: 'x', art: 'desk', regeln: [{ fuehler: 'sensor.a', vergleich: 'gleich', wert: 'W'.repeat(9999), tafel: { farbe: 'rot', symbol: 'ausruf', text: 'T'.repeat(9999) } }] }],
            darf_einrichten: true,
          }).bildschirme[0].regeln[0];
          return [regel.wert.length, regel.tafel.text.length];
        })(),
        auswahlAusgelassen: m.antwortAuswerten({ bildschirme: [], darf_einrichten: true, auswahl: { kameras: [], fuehler: [], ausgelassen: { kameras: 2, fuehler: 40, boese: 1 }, palette: [] } }).auswahl.ausgelassen,
        auswahlAusgelassenUnsinn: m.antwortAuswerten({ bildschirme: [], darf_einrichten: true, auswahl: { kameras: [], fuehler: [], ausgelassen: { kameras: 'x', fuehler: -1 }, palette: [] } }).auswahl.ausgelassen,
        auswahlGekappt: m.antwortAuswerten({ bildschirme: [], darf_einrichten: true, auswahl: { kameras: [], fuehler: Array.from({ length: 300 }, (_x, i) => ({ id: `sensor.s${i}`, name: `S${i}` })), palette: [] } }).auswahl.fuehler.length,
      },
      ziele: {
        blattFlag: m.kameraZiele({ bildschirme: [kam('a'), kam('b')], gezeigt: new Set(['a', 'b']), blattId: 'a' }),
        geteilteKameraBlattGewinnt: m.kameraZiele({ bildschirme: [kam('a'), { ...kam('a'), moebel: 'b' }], gezeigt: new Set(['a', 'b']), blattId: 'b' }),
      },
    };
  },

  async ein_eingefrorenes_kamerabild_wird_nach_dreissig_sekunden_nicht_mehr_gezeigt() {
    const a = await mitAttrappe();
    try {
      const lage = LAGE();
      lage.bildschirme[0].quelle = { art: 'kamera', id: 'camera.eingang' };
      lage.bildschirme[0].bild = true;
      a.spur.antwort = HUB(lage);
      a.m.start(a.werkzeug);
      a.spur.takte['bildschirm-lage'].fn();
      await a.leer();
      a.spur.mehrInfo('media_player.fernseher');
      await a.leer();
      const frisch = a.m.diagnose().kameraBilder.map((k) => k.mitBild);
      // Der Controller hängt: nur noch 502.
      const haengt = (pfad) => (pfad.startsWith('kamerabild/') ? { status: 502, json: async () => ({}), blob: async () => ({}) } : HUB(lage)(pfad));
      a.spur.antwort = haengt;
      a.zeit.vor(10000);
      await a.spur.takte['bildschirm-bilder'].fn();
      await a.leer();
      const nachZehn = a.m.diagnose().kameraBilder.map((k) => k.mitBild);
      a.zeit.vor(25000);
      await a.spur.takte['bildschirm-bilder'].fn();
      await a.leer();
      const nachFuenfunddreissig = a.m.diagnose().kameraBilder.map((k) => k.mitBild);
      // Die Kamera meldet sich wieder: Das neue Bild gilt.
      a.spur.antwort = HUB(lage);
      a.zeit.vor(5000);
      await a.spur.takte['bildschirm-bilder'].fn();
      await a.leer();
      const wieder = a.m.diagnose().kameraBilder.map((k) => k.mitBild);
      return { frisch, nachZehn, nachFuenfunddreissig, wieder, geschlossen: a.spur.geschlossen };
    } finally {
      a.aufraeumen();
    }
  },

  async ein_bild_das_beim_malen_zu_alt_ist_wird_nicht_mehr_gemalt_auch_ohne_neuen_abruf() {
    const a = await mitAttrappe();
    try {
      const lage = LAGE({ bildschirme: [LAGE().bildschirme[0]] });
      lage.bildschirme[0].quelle = { art: 'kamera', id: 'camera.eingang' };
      lage.bildschirme[0].bild = true;
      a.spur.antwort = HUB(lage);
      a.m.start(a.werkzeug);
      a.spur.takte['bildschirm-lage'].fn();
      await a.leer();
      a.spur.mehrInfo('media_player.fernseher');
      await a.leer();
      const b = buehnenZustand(a, { etagen: { eg: [{ ...TV_WAND, id: 'tv1' }] } });
      a.spur.bildGemalt = 0;
      b.zeichnen();
      const frisch = a.spur.bildGemalt;
      // Kein Takt, kein Abruf: nur die Zeit vergeht, dann zeichnet die Bühne neu (Kamera dreht sich).
      a.zeit.vor(40000);
      a.spur.bildGemalt = 0;
      b.zeichnen();
      return { frisch, nachVierzig: a.spur.bildGemalt, mitBild: a.m.diagnose().kameraBilder.map((k) => k.mitBild) };
    } finally {
      a.aufraeumen();
    }
  },

  async ein_zeitueberschreitung_beim_bildabruf_laesst_das_bild_hoechstens_dreissig_sekunden_stehen() {
    const a = await mitAttrappe();
    try {
      const lage = LAGE();
      lage.bildschirme[0].quelle = { art: 'kamera', id: 'camera.eingang' };
      lage.bildschirme[0].bild = true;
      a.spur.antwort = HUB(lage);
      a.m.start(a.werkzeug);
      a.spur.takte['bildschirm-lage'].fn();
      await a.leer();
      a.spur.mehrInfo('media_player.fernseher');
      await a.leer();
      a.spur.antwort = (pfad) => {
        if (pfad.startsWith('kamerabild/')) throw new Error('Zeitüberschreitung');
        return HUB(lage)(pfad);
      };
      a.zeit.vor(35000);
      await a.spur.takte['bildschirm-bilder'].fn();
      await a.leer();
      const d = a.m.diagnose();
      return { mitBild: d.kameraBilder.map((k) => k.mitBild), bildFehler: d.zaehler.bildFehler };
    } finally {
      a.aufraeumen();
    }
  },

  async im_blatt_takt_holt_nur_das_bild_des_blatts_so_oft() {
    const a = await mitAttrappe();
    try {
      const lage = LAGE();
      lage.bildschirme[0].quelle = { art: 'kamera', id: 'camera.garten' };
      lage.bildschirme[0].bild = true;
      a.spur.antwort = HUB(lage);
      a.m.start(a.werkzeug);
      a.spur.takte['bildschirm-lage'].fn();
      await a.leer();
      // Beide Bildschirme sind im Haus zu sehen: erst zeichnen, dann Strahlenprobe, dann wieder zeichnen.
      const b = buehnenZustand(a, { etagen: { eg: [{ ...TV_WAND, id: 'tv1' }, { ...PULT_VORN, id: 'pult' }] } });
      b.zeichnen();
      b.ruhe();
      b.zeichnen();
      const gezeigt = a.m.diagnose().flaechen.filter((f) => f.zeigt).map((f) => f.id).sort();
      const holungen = () => pfade(a.spur).filter((p) => p.startsWith('kamerabild/'));
      await a.spur.takte['bildschirm-bilder'].fn();
      await a.leer();
      const ohneBlatt = holungen().slice();
      // Das Blatt von tv1 öffnet: Das grosse Bild kommt sofort, das andere nicht.
      a.spur.mehrInfo('media_player.fernseher');
      await a.leer();
      const nachOeffnen = holungen().slice(ohneBlatt.length);
      a.zeit.vor(3000);
      await a.spur.takte['bildschirm-bilder'].fn();
      await a.leer();
      const nachDrei = holungen().slice(ohneBlatt.length + nachOeffnen.length);
      a.zeit.vor(2000);
      await a.spur.takte['bildschirm-bilder'].fn();
      await a.leer();
      const nachFuenf = holungen().slice(ohneBlatt.length + nachOeffnen.length + nachDrei.length);
      return { gezeigt, ohneBlatt: ohneBlatt.sort(), nachOeffnen, nachDrei, nachFuenf: nachFuenf.sort(), blattMs: a.m.BILD_BLATT_MS };
    } finally {
      a.aufraeumen();
    }
  },

  async ein_ruhendes_geraet_raeumt_nur_einmal_auf() {
    const a = await mitAttrappe();
    try {
      a.spur.speicher = JSON.stringify({ an: true });
      a.spur.antwort = HUB(LAGE({ geteilt: true }));
      a.m.start(a.werkzeug);
      a.spur.takte['bildschirm-lage'].fn();
      await a.leer();
      a.zeit.vor(195000);
      a.spur.takte['bildschirm-lage'].fn();
      const nachEinem = a.m.diagnose().zaehler.leerlauf;
      for (let i = 0; i < 4; i += 1) a.spur.takte['bildschirm-lage'].fn();
      await a.leer();
      const d = a.m.diagnose();
      return { nachEinem, nachMehreren: d.zaehler.leerlauf, schlaeft: d.schlaeft, ebeneAn: d.ebeneAn, abfragen: d.zaehler.abfragen };
    } finally {
      a.aufraeumen();
    }
  },

  async die_ruhe_gilt_am_wandgeraet_am_geteilten_tablet_und_sonst_nicht() {
    const lauf = async ({ wand, geteilt }) => {
      const a = await mitAttrappe();
      try {
        a.spur.speicher = JSON.stringify({ an: true });
        a.spur.antwort = HUB(LAGE({ geteilt }));
        a.werkzeug.wandgeraet = () => wand;
        a.m.start(a.werkzeug);
        a.spur.takte['bildschirm-lage'].fn();
        await a.leer();
        const vorher = a.m.diagnose();
        a.zeit.vor(a.m.LEERLAUF_MS + 1000);
        a.spur.takte['bildschirm-lage'].fn();
        await a.leer();
        const nachher = a.m.diagnose();
        const anfragenVorBeruehrung = a.spur.anfragen.length;
        // Eine Berührung weckt es wieder und fragt neu.
        const hoerer = a.spur.fensterHoerer.find((h) => h.art === 'pointerdown' && h.an);
        if (hoerer) hoerer.fn();
        await a.leer();
        const geweckt = a.m.diagnose();
        return {
          gilt: vorher.leerlaufGilt, schlaeftVorher: vorher.schlaeft, schlaeftNachher: nachher.schlaeft, ebeneAnNachher: nachher.ebeneAn,
          leerlauf: nachher.zaehler.leerlauf, hoerer: Boolean(hoerer), geweckt: !geweckt.schlaeft, ebeneWiederAn: geweckt.ebeneAn,
          neueAnfrageNachBeruehrung: a.spur.anfragen.length > anfragenVorBeruehrung,
        };
      } finally {
        a.aufraeumen();
      }
    };
    return {
      wandgeraet: await lauf({ wand: true, geteilt: false }),
      geteiltOhneWandgeraet: await lauf({ wand: false, geteilt: true }),
      gewoehnlich: await lauf({ wand: false, geteilt: false }),
    };
  },

  async beruehrungshoerer_haengen_nur_dort_wo_die_ruhe_gilt() {
    const lauf = async ({ wand, geteilt, blatt = false, speicher = null }) => {
      const a = await mitAttrappe();
      try {
        a.spur.speicher = speicher;
        a.spur.antwort = HUB(LAGE({ geteilt }));
        a.werkzeug.wandgeraet = () => wand;
        a.m.start(a.werkzeug);
        a.spur.takte['bildschirm-lage'].fn();
        await a.leer();
        if (blatt) {
          a.spur.mehrInfo('media_player.fernseher');
          await a.leer();
        }
        const an = () => a.spur.fensterHoerer.filter((h) => h.an).length;
        const mit = an();
        a.m.ruhen();
        return { mit, nachRuhen: an() };
      } finally {
        a.aufraeumen();
      }
    };
    return {
      gewoehnlich: await lauf({ wand: false, geteilt: false }),
      gewoehnlichMitBlatt: await lauf({ wand: false, geteilt: false, blatt: true }),
      wandgeraet: await lauf({ wand: true, geteilt: false }),
      geteiltMitSchalter: await lauf({ wand: false, geteilt: true, speicher: JSON.stringify({ an: true }) }),
      // Geteilt, aber die Ebene ist nicht gewollt und kein Fenster offen: nichts hängt am Fenster.
      geteiltOhneWahl: await lauf({ wand: false, geteilt: true }),
    };
  },

  async der_knopf_ist_ohne_bildschirm_und_ohne_recht_verborgen() {
    const lauf = async (lage) => {
      const a = await mitAttrappe();
      try {
        a.spur.antwort = HUB(lage);
        a.m.start(a.werkzeug);
        const vorDerLage = a.spur.knopf.hidden;
        a.spur.takte['bildschirm-lage'].fn();
        await a.leer();
        return { vorDerLage, danach: a.spur.knopf.hidden };
      } finally {
        a.aufraeumen();
      }
    };
    return {
      leerOhneRecht: await lauf(LAGE({ bildschirme: [], darf_einrichten: false })),
      leerMitRecht: await lauf(LAGE({ bildschirme: [], darf_einrichten: true })),
      mitBildschirmen: await lauf(LAGE()),
    };
  },

  async eine_verlorene_blattmeldung_wird_dreimal_versucht_eine_404_gar_nicht_wiederholt() {
    const lauf = async (status, kamera = false) => {
      const a = await mitAttrappe();
      try {
        const lage = LAGE();
        if (kamera) {
          lage.bildschirme[0].quelle = { art: 'kamera', id: 'camera.eingang' };
          lage.bildschirme[0].bild = true;
        }
        a.spur.antwort = (pfad, wahl) => (pfad === 'bildschirmblatt' ? { status, json: async () => ({}) } : HUB(lage)(pfad, wahl));
        a.m.start(a.werkzeug);
        a.spur.takte['bildschirm-lage'].fn();
        await a.leer();
        a.spur.mehrInfo('media_player.fernseher');
        await a.leer();
        for (let i = 0; i < 6; i += 1) {
          a.spur.takte['bildschirm-lage'].fn();
          await a.leer();
        }
        return { blatt: pfade(a.spur).filter((p) => p === 'bildschirmblatt').length, kamera: pfade(a.spur).filter((p) => p === 'kamerazugriff').length };
      } finally {
        a.aufraeumen();
      }
    };
    return { fehler500: await lauf(500), nichtGefunden404: await lauf(404), ok200: await lauf(200), mitKamera500: await lauf(500, true) };
  },

  async eine_aenderung_am_zustand_holt_die_lage_vorzeitig_aber_nicht_zu_oft() {
    const a = await mitAttrappe();
    try {
      const zustaende = { 'media_player.fernseher': { state: 'playing' } };
      a.werkzeug.panel = () => ({ hass: { states: zustaende } });
      a.spur.antwort = HUB();
      a.m.start(a.werkzeug);
      a.spur.takte['bildschirm-lage'].fn();
      await a.leer();
      const lagen = () => pfade(a.spur).filter((p) => p === 'bildschirme').length;
      const start = lagen();
      a.zeit.vor(2000);
      a.spur.takte['bildschirm-zustand'].fn();
      await a.leer();
      const ohneAenderung = lagen() - start;
      zustaende['media_player.fernseher'] = { state: 'off' };
      a.spur.takte['bildschirm-zustand'].fn();
      await a.leer();
      const nachAenderung = lagen() - start;
      // Gleich noch eine Änderung, aber vor Ablauf der Frist: Sie wartet.
      zustaende['media_player.fernseher'] = { state: 'playing' };
      a.zeit.vor(500);
      a.spur.takte['bildschirm-zustand'].fn();
      await a.leer();
      const zuFrueh = lagen() - start;
      return { ohneAenderung, nachAenderung, zuFrueh, fruehMs: a.m.FRUEH_ABSTAND_MS };
    } finally {
      a.aufraeumen();
    }
  },

  async jede_anfrage_der_seite_hat_eine_frist() {
    const a = await mitAttrappe();
    try {
      const lage = LAGE({ darf_einrichten: true, auswahl: { kameras: [{ id: 'camera.eingang', name: 'Eingang' }], fuehler: [], palette: [] } });
      lage.bildschirme[0].quelle = { art: 'kamera', id: 'camera.eingang' };
      lage.bildschirme[0].bild = true;
      a.spur.antwort = HUB(lage);
      a.m.start(a.werkzeug);
      a.spur.takte['bildschirm-lage'].fn();
      await a.leer();
      a.spur.mehrInfo('media_player.fernseher');
      await a.leer();
      const frist = {};
      for (const x of a.spur.anfragen) {
        const art = x.pfad.startsWith('kamerabild/') ? 'kamerabild' : x.pfad;
        frist[art] = x.wahl && x.wahl.frist;
      }
      return frist;
    } finally {
      a.aufraeumen();
    }
  },

  async die_bildflaeche_folgt_etage_basis_und_ruhe_der_buehne() {
    const lauf = async (wahl, moebel = { eg: [{ ...TV_WAND, id: 'tv1' }] }) => {
      const a = await mitAttrappe();
      try {
        a.spur.antwort = HUB(LAGE({ bildschirme: [LAGE().bildschirme[0]] }));
        a.m.start(a.werkzeug);
        a.spur.takte['bildschirm-lage'].fn();
        await a.leer();
        const b = buehnenZustand(a, { etagen: moebel, ...wahl });
        b.zeichnen();
        b.ruhe();
        b.zeichnen();
        const d = a.m.diagnose();
        return { flaechen: d.flaechen.map((f) => ({ id: f.id, zeigt: f.zeigt, grund: f.grund, ecken: f.ecken && f.ecken.map((q) => q.map((v) => gerundet(v, 1))) })), urteile: d.urteile, basisAufrufe: b.aufrufe.basis, proben: d.zaehler.proben, probenFehler: d.zaehler.probenFehler };
      } finally {
        a.aufraeumen();
      }
    };
    const og = { eg: [], og: [{ ...TV_WAND, id: 'tv1' }] };
    return {
      normal: await lauf({}),
      etageNichtSichtbar: await lauf({ etageSichtbar: () => false }),
      moebelAufAndererEtage: await lauf({ etage: 'eg', etageSichtbar: () => true }, og),
      moebelAufGewaehlterEtageOben: await lauf({ etage: 'og' }, og),
      alleEtagen: await lauf({ etage: null }),
      etageGleitet: await lauf({ ruhig: false }),
    };
  },

  async eine_strahlenprobe_die_nicht_geht_heisst_kein_bild() {
    const lauf = async (wahl) => {
      const a = await mitAttrappe();
      try {
        a.spur.antwort = HUB(LAGE({ bildschirme: [LAGE().bildschirme[0]] }));
        a.m.start(a.werkzeug);
        a.spur.takte['bildschirm-lage'].fn();
        await a.leer();
        const b = buehnenZustand(a, { etagen: { eg: [{ ...TV_WAND, id: 'tv1' }] }, ...wahl });
        b.zeichnen();
        b.ruhe();
        b.zeichnen();
        const d = a.m.diagnose();
        const f = d.flaechen.find((x) => x.id === 'tv1');
        return { zeigt: f.zeigt, grund: f.grund, verdeckt: d.urteile.map((u) => u.verdeckt), proben: d.zaehler.proben, probenFehler: d.zaehler.probenFehler };
      } finally {
        a.aufraeumen();
      }
    };
    return {
      frei: await lauf({}),
      werfendesRayAt: await lauf({ rayAt: () => { throw new Error('Szene weg'); } }),
      ohneRayAt: await lauf({ rayAt: null }),
      etwasDavor: await lauf({ rayAt: () => ({ intersectObjects: () => [{ distance: 0.5 }] }) }),
      etwasDahinter: await lauf({ rayAt: () => ({ intersectObjects: () => [{ distance: 99 }] }) }),
    };
  },


  async das_fenster_sagt_was_gekappt_ist_und_nichts_ueber_eine_quelle_die_der_betrachter_nicht_sieht() {
    const texte = (k, aus = []) => {
      if (k.textContent) aus.push(k.textContent);
      for (const kind of k.kinder || []) texte(kind, aus);
      return aus;
    };
    const lauf = async (lage, oeffnen) => {
      const a = await mitAttrappe();
      try {
        a.spur.antwort = HUB(lage);
        a.m.start(a.werkzeug);
        a.spur.takte['bildschirm-lage'].fn();
        await a.leer();
        a.spur.knopfTipp();
        if (oeffnen) {
          a.spur.mehrInfo(oeffnen);
          await a.leer();
        }
        return texte(a.spur.wurzeln['bildschirm-fenster']);
      } finally {
        a.aufraeumen();
      }
    };
    const einrichter = LAGE({
      darf_einrichten: true, ausgelassen: 3,
      auswahl: { kameras: [{ id: 'camera.eingang', name: 'Eingang' }], fuehler: [{ id: 'sensor.a', name: 'A' }], ausgelassen: { kameras: 2, fuehler: 40 }, palette: [{ name: 'rot', farbe: '#c62828', schrift: '#ffffff' }] },
    });
    einrichter.bildschirme[0].quelle = { art: 'fuehler' };
    einrichter.bildschirme[1].quelle = { art: 'kamera', id: 'camera.eingang' };
    const probe = LAGE({ bilder: false });
    probe.bildschirme[0].quelle = { art: 'kamera', id: 'camera.eingang' };
    probe.bildschirme[0].bild = false;
    return {
      listeMitAusgelassenen: await lauf(LAGE({ ausgelassen: 3 }), null),
      listeOhne: await lauf(LAGE(), null),
      blattFuehler: await lauf(einrichter, 'media_player.fernseher'),
      probeBlatt: await lauf(probe, 'media_player.fernseher'),
    };
  },

  async eine_absage_des_hubs_wirft_das_kamerabild_weg() {
    const a = await mitAttrappe();
    try {
      const lage = LAGE();
      lage.bildschirme[0].quelle = { art: 'kamera', id: 'camera.eingang' };
      lage.bildschirme[0].bild = true;
      a.spur.antwort = HUB(lage);
      a.m.start(a.werkzeug);
      a.spur.takte['bildschirm-lage'].fn();
      await a.leer();
      a.spur.mehrInfo('media_player.fernseher');
      await a.leer();
      const mit = a.m.diagnose().kameraBilder.map((k) => k.mitBild);
      a.spur.antwort = (pfad) => (pfad.startsWith('kamerabild/') ? { status: 403, json: async () => ({}), blob: async () => ({}) } : HUB(lage)(pfad));
      a.zeit.vor(5000);
      await a.spur.takte['bildschirm-bilder'].fn();
      await a.leer();
      const d = a.m.diagnose();
      return { mit, danach: d.kameraBilder.map((k) => k.mitBild), geschlossen: a.spur.geschlossen, bildFehler: d.zaehler.bildFehler };
    } finally {
      a.aufraeumen();
    }
  },
};

if (!SZENEN[szene]) {
  console.error('Unbekannte Szene: ' + szene);
  process.exit(2);
}
try {
  const r = await SZENEN[szene]();
  console.log(JSON.stringify(r));
} catch (fehler) {
  console.error(String((fehler && fehler.stack) || fehler));
  process.exit(1);
}
