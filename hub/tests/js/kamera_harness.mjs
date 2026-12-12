// Prüfstand für hub/homepilot/haus3d/kamera.js (Punkt 786): die reinen Rechnungen und das
// Verhalten gegen eine Attrappe der Bühnenhilfe, aus der echten Datei, ohne Browser.
// Aufruf: node kamera_harness.mjs <kamera.js> <szene>; Ergebnis: eine Zeile JSON auf stdout.
//
// Was das nicht misst: Zeichnen auf einer echten Bühne, Layout, Safari - das steht im
// Bericht der Stufe (Messung im Chromium) und unter «Am Gerät zu prüfen» in docs/haus3d.md.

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

/** Eine Etage `eg` auf Höhe 0, Projektion: x → x*10, z → z*10, y ignoriert. Hinter der Kamera: z < -50. */
function buehne(wahl = {}) {
  return {
    breite: 1000,
    hoehe: 700,
    dpr: 1,
    etage: 'eg',
    raum: null,
    ruhig: true,
    basis: (id) => (id === 'eg' ? 0 : id === 'og' ? 2.6 : null),
    etageSichtbar: (id) => id === 'eg' || id === 'og',
    projiziere: (x, y, z) => ({ x: x * 100, y: 700 - (y + z) * 50, vor: z > -50 }),
    ...wahl,
  };
}

const ORT = (extra = {}) => ({
  etage: 'eg', etageName: 'Erdgeschoss', x: 2, y: 2, z: 3, richtung: 0, oeffnung: 90, reichweite: 4.5, decke: false,
  fach: [[2, 3], [1, 5], [3, 5]], ...extra,
});
const KAM = (id, extra = {}) => ({
  id, name: id.slice(7), lage: 'online', bild: true, hinweis: null,
  bewegung: { aktiv: false, vorS: null }, erkannt: [], zuletztS: null, ort: ORT(), imBlick: [], ...extra,
});

/** Eine Antwort des Hubs, wie die Route sie gibt (erfundene Werte). */
const ANTWORT = (extra = {}) => ({
  revision: 3, bilder: true, geteilt: false, etagen: [{ id: 'eg', name: 'Erdgeschoss' }],
  kameras: [
    {
      id: 'camera.eingang', name: 'Eingang', lage: 'online', bild: true, hinweis: null,
      bewegung: { aktiv: true, vor_s: 4 }, erkannt: [{ art: 'person', aktiv: true, vor_s: 0 }], zuletzt_s: 0,
      ort: { etage: 'eg', etage_name: 'Erdgeschoss', x: 1, y: 2, z: 1, richtung: 0, oeffnung: 90, reichweite: 4, decke: false, fach: [[1, 1], [0, 3], [2, 3]] },
      im_blick: ['Lampe'],
    },
    {
      id: 'camera.garten', name: 'Garten', lage: 'online', bild: true, hinweis: null,
      bewegung: { aktiv: false, vor_s: 60 }, erkannt: [{ art: 'animal', aktiv: false, vor_s: 60 }], zuletzt_s: 60,
      ort: { etage: 'eg', etage_name: 'Erdgeschoss', x: 5, y: 2, z: 3, richtung: 180, oeffnung: 90, reichweite: 4.5, decke: false, fach: [[5, 3], [4, 1], [6, 1]] },
      im_blick: [],
    },
  ],
  spur: [{ von: 'camera.garten', nach: 'camera.eingang', pause_s: 56, alter_s: 4, etagenwechsel: false }],
  ...extra,
});

/**
 * kamera.js mit einer Attrappe der Bühnenhilfe: gerade genug Dokument, um Wand und Blatt zu
 * öffnen und zu schliessen und zu zählen, was beim Hub angefragt wird. `spur` ist die
 * Fernbedienung der Attrappe.
 */
async function mitAttrappe(opt = {}) {
  const dir = mkdtempSync(join(tmpdir(), 'kamera-harness-'));
  copyFileSync(pfad, join(dir, 'kamera.js'));
  writeFileSync(
    join(dir, 'buehne.js'),
    `
    export const spur = {
      anfragen: [], takte: {}, knopfTipp: null, knopfAktiv: [], speicher: null, wurzeln: {}, ebenen: {}, knopf: null,
      antwort: null, sichtbar: true, rechtecke: new Map(), fensterHoerer: [], gespeichert: [], bitmaps: [], geschlossen: 0,
      gemalt: 0, mehrInfo: null, wandgeraet: false,
    };
    class K {
      constructor(tag) { this.tag = tag; this.kinder = []; this.style = { cssText: '', display: '' }; this.attr = {}; this.parent = null; this.hoerer = {}; this.textContent = ''; this.width = 300; this.height = 150; this.hidden = false; this.title = ''; }
      get parentNode() { return this.parent; }
      append(...k) { for (const x of k) { if (typeof x === 'string') continue; x.remove(); x.parent = this; this.kinder.push(x); } }
      replaceChildren(...k) { for (const x of this.kinder) x.parent = null; this.kinder = []; this.append(...k); }
      remove() { if (this.parent) { this.parent.kinder = this.parent.kinder.filter((x) => x !== this); this.parent = null; } }
      get isConnected() { let k = this; while (k.parent) k = k.parent; return k.wurzel === true; }
      setAttribute(n, w) { this.attr[n] = w; }
      getAttribute(n) { return this.attr[n] ?? null; }
      addEventListener(a, f) { (this.hoerer[a] ||= []).push(f); }
      focus() {}
      getContext() { return new Proxy({}, { get: (_t, n) => (n === 'drawImage' ? () => { spur.gemalt += 1; } : () => {}), set: () => true }); }
      getBoundingClientRect() { return spur.rechtecke.get(this) || { width: 1000, height: 700, top: 0, bottom: 700, left: 0, right: 1000 }; }
    }
    globalThis.document = { createElement: (t) => new K(t) };
    globalThis.window = {
      addEventListener: (art, fn) => spur.fensterHoerer.push({ art, fn, an: true }),
      removeEventListener: (art, fn) => { const h = spur.fensterHoerer.find((x) => x.art === art && x.fn === fn && x.an); if (h) h.an = false; },
    };
    globalThis.createImageBitmap = async () => { const b = { width: 320, height: 180, zu: false, close() { this.zu = true; spur.geschlossen += 1; } }; spur.bitmaps.push(b); return b; };
    export const anmelden = (name, ebene) => { const wurzel = new K('div'); wurzel.wurzel = true; spur.wurzeln[name] = wurzel; spur.ebenen[name] = ebene; return { wurzel, neu() {}, abmelden() {} }; };
    export const dockKnopf = (id, w) => { spur.knopfTipp = w.beiTipp; spur.knopf = new K('button'); spur.knopfName = w.name; return { element: spur.knopf, aktiv: (an) => spur.knopfAktiv.push(an), entfernen() {} }; };
    export const takt = (n, ms, fn) => { spur.takte[n] = { ms, fn }; return { aendern() {}, abmelden() { delete spur.takte[n]; } }; };
    export const lesen = () => spur.speicher;
    export const speichern = (k, w) => { spur.gespeichert.push(w); };
    export const sichtbar = () => spur.sichtbar;
    export const fensterGruppe = (name, schliessen) => { (spur.gruppen ||= {})[name] = schliessen; return { geoeffnet() { spur.gruppeGeoeffnet = (spur.gruppeGeoeffnet || []).concat(name); for (const [n, zu] of Object.entries(spur.gruppen)) if (n !== name) zu(); }, abmelden() { delete spur.gruppen[name]; } }; };
    export const anfrage = async (pfad, wahl) => { spur.anfragen.push({ pfad, wahl }); return spur.antwort ? spur.antwort(pfad, wahl) : { status: 503, json: async () => ({}), blob: async () => ({ text: async () => '{}' }) }; };
  `,
  );
  const m = await import(pathToFileURL(join(dir, 'kamera.js')).href);
  const b = await import(pathToFileURL(join(dir, 'buehne.js')).href);
  const finde = (k, name, wert) => {
    if (k.getAttribute(name) === wert) return k;
    for (const kind of k.kinder) {
      const r = finde(kind, name, wert);
      if (r) return r;
    }
    return null;
  };
  const leer = async () => {
    for (let i = 0; i < 6; i += 1) await new Promise((fertig) => setImmediate(fertig));
  };
  const klick = (k) => k.hoerer.click.forEach((f) => f({ stopPropagation() {} }));
  const aufraeumen = () => rmSync(dir, { recursive: true, force: true });
  const werkzeug = {
    wandgeraet: () => b.spur.wandgeraet,
    beiMehrInfo: (fn) => {
      b.spur.mehrInfo = fn;
      return () => {
        b.spur.mehrInfo = null;
      };
    },
  };
  return { m, spur: b.spur, finde, leer, klick, aufraeumen, werkzeug };
}

const BILD = () => ({ status: 200, blob: async () => ({}), json: async () => ({}) });
const JSON_ANTWORT = (wert) => () => ({ status: 200, json: async () => wert, blob: async () => ({}) });
/** Eine Antwort des Hubs je Pfad: Lage, Bild, Protokoll. */
const HUB = (lage = ANTWORT()) => (pfad) => {
  if (pfad === 'kameras') return JSON_ANTWORT(lage)();
  if (pfad.startsWith('kamerabild/')) return BILD();
  if (pfad === 'kamerazugriff') return { status: 200, json: async () => ({ ok: true, protokolliert: true }) };
  return { status: 404, json: async () => ({}), blob: async () => ({ text: async () => '{"detail":"nein"}' }) };
};

const pfade = (spur) => spur.anfragen.map((a) => a.pfad);

/** Der Text, den ein Mensch sähe: ohne Knoten mit `display:none` (am Knoten selbst oder an einem Vorfahren). */
function sichtbarerText(k) {
  const versteckt = k.style.display === 'none' || (!k.style.display && /display:\s*none/.test(k.style.cssText || ''));
  if (versteckt) return '';
  return [k.textContent || '', ...k.kinder.map(sichtbarerText)].filter(Boolean).join(' ');
}

const SZENEN = {
  async konstanten() {
    const m = await lade();
    return {
      abfrageMs: m.ABFRAGE_MS, wandMs: m.BILD_WAND_MS, blattMs: m.BILD_BLATT_MS, breiteWand: m.BREITE_WAND,
      breiteBlatt: m.BREITE_BLATT, leerlaufMs: m.LEERLAUF_MS, maxKacheln: m.MAX_KACHELN, frischeS: m.FRISCHE_S,
      gleichzeitig: m.MAX_GLEICHZEITIG, speicherKey: m.SPEICHER_KEY, arten: [...m.ARTEN],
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
      fremd: m.einstellungLesen(JSON.stringify({ marker: 'ja', kegel: 1, spur: false, bilder: true, evil: 'x' })),
      standardNormal: m.standardEinstellung({ geteilt: false }),
      standardGeteilt: m.standardEinstellung({ geteilt: true }),
      standardOhne: m.standardEinstellung(),
      wirksamGewaehlt: m.wirksam({ marker: false, kegel: null, spur: null, bilder: true }, m.standardEinstellung({ geteilt: true })),
    };
  },

  async antwort_wird_geprueft_und_geklemmt() {
    const m = await lade();
    const gut = m.antwortAuswerten(ANTWORT());
    const wild = m.antwortAuswerten({
      bilder: 'ja', geteilt: 1, revision: 'x',
      kameras: [
        null, 'k', { id: 'light.x' }, { id: 'camera.ok', name: 'x'.repeat(500), lage: 'seltsam', bild: 1, erkannt: [{ art: 'dino' }, { art: 'person', aktiv: 1, vor_s: 'x' }], ort: { etage: 'eg', x: 'a', y: 1, z: 1 }, im_blick: [1, 'a', { b: 1 }] },
        { id: 'camera.ok' },
        { id: 'camera.zwei', ort: { etage: 'eg', x: 1, y: 2, z: 3, oeffnung: 9999, reichweite: -4, fach: [[1, 1], ['x', 1], [2, 2], [3, 3], [4, 4]] } },
      ],
      spur: [{ von: 'camera.ok', nach: 'camera.zwei', pause_s: 5 }, { von: 'camera.ok', nach: 'camera.fremd' }, null],
    });
    return {
      anzahl: gut.kameras.length,
      erste: gut.kameras[0],
      spur: gut.spur,
      keineListe: m.antwortAuswerten({ kameras: 'nein' }),
      keinObjekt: m.antwortAuswerten('x'),
      nichts: m.antwortAuswerten(null),
      wildIds: wild.kameras.map((k) => k.id),
      wildLage: wild.kameras[0].lage,
      wildBild: wild.kameras[0].bild,
      wildName: wild.kameras[0].name.length,
      wildBilder: wild.bilder,
      wildGeteilt: wild.geteilt,
      wildErkannt: wild.kameras[0].erkannt,
      wildOrt: wild.kameras[0].ort,
      wildBlick: wild.kameras[0].imBlick,
      wildZweiOeffnung: wild.kameras[1].ort.oeffnung,
      wildZweiReichweite: wild.kameras[1].ort.reichweite,
      wildZweiFach: wild.kameras[1].ort.fach,
      wildSpur: wild.spur,
    };
  },

  async abzeichen_und_texte() {
    const m = await lade();
    const k = KAM('camera.a', { erkannt: [{ art: 'vehicle', aktiv: false, vorS: 100 }, { art: 'person', aktiv: true, vorS: 0 }, { art: 'animal', aktiv: false, vorS: 290 }] });
    return {
      frisch: m.abzeichen(k, 0).map((a) => [a.art, a.aktiv]),
      nachDreissig: m.abzeichen(k, 30).map((a) => [a.art, a.aktiv]),
      nachZehnMinuten: m.abzeichen(k, 600).map((a) => [a.art, a.aktiv]),
      zeile: m.zustandText(k, 0),
      ruhig: m.zustandText(KAM('camera.b'), 0),
      bewegung: m.zustandText(KAM('camera.b', { bewegung: { aktiv: true, vorS: 0 } }), 0),
      bewegungAlt: m.zustandText(KAM('camera.b', { bewegung: { aktiv: false, vorS: 45 } }), 0),
      bewegungZuAlt: m.zustandText(KAM('camera.b', { bewegung: { aktiv: false, vorS: 45 } }), 400),
      offline: m.zustandText(KAM('camera.b', { lage: 'offline' }), 0),
      privat: m.zustandText(KAM('camera.b', { lage: 'privat' }), 0),
      alter: [0, 4, 5, 12.4, 89, 90, 300, 5399, 5400, 20000, -1, NaN, Infinity].map((s) => m.alterText(s)),
      kette: m.spurText([{ von: 'camera.a', nach: 'camera.b' }, { von: 'camera.b', nach: 'camera.c' }], new Map([['camera.a', 'Garten'], ['camera.b', 'Flur'], ['camera.c', 'Eingang']])),
      ketteGetrennt: m.spurText([{ von: 'camera.a', nach: 'camera.b' }, { von: 'camera.c', nach: 'camera.d' }], new Map([['camera.a', 'A'], ['camera.b', 'B'], ['camera.c', 'C'], ['camera.d', 'D']])),
      keineKette: m.spurText([], new Map()),
      hinweis: m.SPUR_HINWEIS,
    };
  },

  async marker_und_kegel_nach_der_projektion() {
    const m = await lade();
    const ort = ORT();
    const z = buehne();
    return {
      normal: m.markerPunkt(z, ort),
      hoehe: m.markerPunkt(buehne({ projiziere: (x, y, zz) => ({ x: y * 100, y: zz * 100, vor: true }) }), ort),
      alleEtagen: m.markerPunkt(buehne({ etage: null }), ort),
      andereEtage: m.markerPunkt(buehne({ etage: 'og' }), ort),
      obergeschoss: m.markerPunkt(buehne({ etage: 'og', projiziere: (x, y, zz) => ({ x: y * 100, y: zz * 100, vor: true }) }), ORT({ etage: 'og' })),
      unsichtbar: m.markerPunkt(buehne({ etageSichtbar: () => false }), ort),
      ohneBasis: m.markerPunkt(buehne({ basis: () => null }), ort),
      hinterDerKamera: m.markerPunkt(buehne(), ORT({ z: -80 })),
      weitDraussen: m.markerPunkt(buehne(), ORT({ x: 500 })),
      kaputteZahl: m.markerPunkt(buehne({ projiziere: () => ({ x: NaN, y: 1, vor: true }) }), ort),
      ohneOrt: m.markerPunkt(z, null),
      kegel: m.kegelPunkte(z, ort),
      kegelAlleEtagen: m.kegelPunkte(buehne({ etage: null }), ort),
      kegelHinten: m.kegelPunkte(buehne({ projiziere: (x, y, zz) => ({ x, y, vor: x < 3 }) }), ort),
      kegelZuWenig: m.kegelPunkte(z, ORT({ fach: [] })),
    };
  },

  async wann_gefragt_wird() {
    const m = await lade();
    return {
      ersteFrageImmer: m.abfrageNoetig({ hatDaten: false, marker: false, wand: false, blatt: false }),
      allesAus: m.abfrageNoetig({ hatDaten: true, marker: false, wand: false, blatt: false }),
      marker: m.abfrageNoetig({ hatDaten: true, marker: true, wand: false, blatt: false }),
      wand: m.abfrageNoetig({ hatDaten: true, marker: false, wand: true, blatt: false }),
      blatt: m.abfrageNoetig({ hatDaten: true, marker: false, wand: false, blatt: true }),
      weiterNachPause: m.weiterFaellig(true, Date.now(), Date.now()),
      weiterNieGefragt: m.weiterFaellig(false, 0, Date.now()),
      weiterZuFrueh: m.weiterFaellig(false, 1000, 3000),
      weiterGenug: m.weiterFaellig(false, 1000, 1000 + m.WEITER_ABSTAND_MS),
      leerlaufNein: m.leerlaufVorbei({ gilt: true, letzteBeruehrung: 0, jetzt: m.LEERLAUF_MS - 1 }),
      leerlaufJa: m.leerlaufVorbei({ gilt: true, letzteBeruehrung: 0, jetzt: m.LEERLAUF_MS }),
      leerlaufGiltNicht: m.leerlaufVorbei({ gilt: false, letzteBeruehrung: 0, jetzt: 10 * m.LEERLAUF_MS }),
      bewegtErstes: m.bewegtSich(0, 1000),
      bewegtDicht: m.bewegtSich(1000, 1000 + m.ZIEHEN_ABSTAND_MS - 1),
      bewegtRuhig: m.bewegtSich(1000, 1000 + m.ZIEHEN_ABSTAND_MS),
      fensterNormal: m.fensterRaum({ buehneOben: 0, buehneUnten: 800, dockOben: 700 }),
      fensterNiedrig: m.fensterRaum({ buehneOben: 0, buehneUnten: 400, dockOben: 330 }),
      fensterOhneDock: m.fensterRaum({ buehneOben: 0, buehneUnten: 700 }),
      fensterLeer: m.fensterRaum({ buehneOben: 0, buehneUnten: 0 }),
      fehler409: m.bildFehlerText(409, 'Die Kamera ist im Privatmodus.'),
      fehler403: m.bildFehlerText(403, 'Im Testmodus zeigt der Hub keine Kamerabilder.'),
      fehler404: m.bildFehlerText(404, 'Diese Kamera gibt es nicht.'),
      fehler502: m.bildFehlerText(502, 'x'),
      fehlerNetz: m.bildFehlerText(0, ''),
      fehlerSatzLang: m.bildFehlerText(409, 'x'.repeat(1000)).length,
    };
  },

  async welche_kameras_ein_bild_holen_und_ins_protokoll_kommen() {
    const m = await lade();
    const d = m.antwortAuswerten(ANTWORT());
    const ohneBilder = m.antwortAuswerten(ANTWORT({ bilder: false }));
    const eineOffline = m.antwortAuswerten(
      ANTWORT({ kameras: [ANTWORT().kameras[0], { ...ANTWORT().kameras[1], lage: 'offline', bild: false }] }),
    );
    const viele = m.antwortAuswerten({
      ...ANTWORT(),
      kameras: Array.from({ length: 40 }, (_, i) => ({ ...ANTWORT().kameras[0], id: `camera.k${i}` })),
    });
    return {
      zu: m.bildZiele({ daten: d, bilderAn: true, wand: false, blattId: null }),
      wand: m.bildZiele({ daten: d, bilderAn: true, wand: true, blattId: null }),
      wandBilderAus: m.bildZiele({ daten: d, bilderAn: false, wand: true, blattId: null }),
      wandKeineBilder: m.bildZiele({ daten: ohneBilder, bilderAn: true, wand: true, blattId: null }),
      wandEineOffline: m.bildZiele({ daten: eineOffline, bilderAn: true, wand: true, blattId: null }),
      blatt: m.bildZiele({ daten: d, bilderAn: true, wand: true, blattId: 'camera.garten' }),
      blattOffline: m.bildZiele({ daten: eineOffline, bilderAn: true, wand: true, blattId: 'camera.garten' }),
      blattFremd: m.bildZiele({ daten: d, bilderAn: true, wand: false, blattId: 'camera.nix' }),
      vieleWand: m.bildZiele({ daten: viele, bilderAn: true, wand: true, blattId: null }).length,
      ohneDaten: m.bildZiele({ daten: null, bilderAn: true, wand: true, blattId: null }),
      protWand: m.protokollZiele({ daten: d, bilderAn: true, wie: 'wand', blattId: null }),
      protWandOffline: m.protokollZiele({ daten: eineOffline, bilderAn: true, wie: 'wand', blattId: null }),
      protBlatt: m.protokollZiele({ daten: d, bilderAn: true, wie: 'blatt', blattId: 'camera.eingang' }),
      protOhneBilder: m.protokollZiele({ daten: ohneBilder, bilderAn: true, wie: 'wand', blattId: null }),
      protBilderAus: m.protokollZiele({ daten: d, bilderAn: false, wie: 'blatt', blattId: 'camera.eingang' }),
      breiten: [m.BREITE_WAND, m.BREITE_BLATT, m.BILD_WAND_MS, m.BILD_BLATT_MS],
    };
  },

  // ── Verhalten gegen die Attrappe ─────────────────────────────────────

  async einrichten_meldet_knopf_takte_ebenen_und_den_haken() {
    const a = await mitAttrappe();
    a.m.start(a.werkzeug);
    const r = {
      knopf: a.spur.knopfName,
      takte: Object.fromEntries(Object.entries(a.spur.takte).map(([n, t]) => [n, typeof t.ms === 'function' ? 'fn' : t.ms])),
      ebenen: Object.fromEntries(Object.entries(a.spur.ebenen).map(([n, e]) => [n, e.schicht || 'vor'])),
      haken: typeof a.spur.mehrInfo,
      anfragenBeimStart: a.spur.anfragen.length,
      hoererBeimStart: a.spur.fensterHoerer.filter((h) => h.an).length,
    };
    a.aufraeumen();
    return r;
  },

  async die_erste_frage_stellt_immer_und_danach_nur_wenn_etwas_gezeigt_wird() {
    const a = await mitAttrappe();
    a.spur.antwort = HUB();
    a.m.start(a.werkzeug);
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    const nachErster = pfade(a.spur).length;
    // Marker an (Standard): weiter fragen.
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    const nachMarker = pfade(a.spur).length;
    // Marker aus, nichts offen: nicht mehr fragen.
    a.spur.speicher = null;
    const knoepfe = a.m.diagnose();
    a.spur.knopfTipp();
    await a.leer();
    const chip = a.finde(a.spur.wurzeln['kamera-fenster'], 'data-hp-kamera-chip', 'marker');
    a.klick(chip);
    const wandZu = a.spur.knopfTipp;
    wandZu();
    await a.leer();
    const vorSchweigen = pfade(a.spur).length;
    await a.spur.takte['kamera-lage'].fn();
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    const r = { nachErster, nachMarker, vorSchweigen, nachSchweigen: pfade(a.spur).length, markerAn: knoepfe.einstellung.marker, markerJetzt: a.m.diagnose().einstellung.marker };
    a.aufraeumen();
    return r;
  },

  async wand_holt_bilder_nur_offen_und_meldet_das_oeffnen_genau_einmal() {
    const a = await mitAttrappe();
    a.spur.antwort = HUB();
    a.m.start(a.werkzeug);
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    // Zu: kein Bild.
    await a.spur.takte['kamera-bilder'].fn();
    const zu = pfade(a.spur).filter((p) => p.startsWith('kamerabild/')).length;
    a.spur.knopfTipp();
    await a.leer();
    const offenProtokoll = a.spur.anfragen.filter((x) => x.pfad === 'kamerazugriff').map((x) => x.wahl.inhalt);
    await a.spur.takte['kamera-bilder'].fn();
    await a.leer();
    await a.spur.takte['kamera-bilder'].fn();
    await a.leer();
    // Und die Lage kommt mehrmals neu: Auch daraus darf kein zweiter Eintrag werden.
    for (let i = 0; i < 3; i += 1) await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    const bilder = a.spur.anfragen.filter((x) => x.pfad.startsWith('kamerabild/'));
    const weitereProtokolle = a.spur.anfragen.filter((x) => x.pfad === 'kamerazugriff').length;
    // Wieder zu: Bilder weg.
    a.spur.knopfTipp();
    const r = {
      zu,
      protokoll: offenProtokoll,
      weitereProtokolle,
      bilderPfade: [...new Set(bilder.map((x) => x.pfad))].sort(),
      bilderAnzahl: bilder.length,
      frist: bilder[0].wahl,
      mitZugangInAdresse: pfade(a.spur).some((p) => /token|zugang/i.test(p)),
      nachZuBilder: a.m.diagnose().bilder,
      geschlossen: a.spur.geschlossen,
      bitmapsOffen: a.spur.bitmaps.filter((b) => !b.zu).length,
      takteMs: a.spur.takte['kamera-bilder'].ms(),
    };
    a.aufraeumen();
    return r;
  },

  async das_blatt_holt_nur_seine_kamera_im_schnellen_takt_und_meldet_einmal() {
    const a = await mitAttrappe();
    a.spur.antwort = HUB();
    a.m.start(a.werkzeug);
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    a.spur.knopfTipp();
    await a.leer();
    // Das Blatt über NeonPlans «Livebild öffnen»: der Haken der Brücke.
    const uebernommen = a.spur.mehrInfo('camera.garten');
    const fremd = a.spur.mehrInfo('light.lampe');
    const unbekannt = a.spur.mehrInfo('camera.nix');
    await a.leer();
    const vorher = a.spur.anfragen.length;
    await a.spur.takte['kamera-bilder'].fn();
    await a.leer();
    const seither = a.spur.anfragen.slice(vorher).map((x) => x.pfad);
    const blattProtokoll = a.spur.anfragen.filter((x) => x.pfad === 'kamerazugriff' && x.wahl.inhalt.wie === 'blatt');
    // Dasselbe Blatt noch einmal angetippt: kein zweites Protokoll.
    a.spur.mehrInfo('camera.garten');
    await a.leer();
    const nachZweitem = a.spur.anfragen.filter((x) => x.pfad === 'kamerazugriff' && x.wahl.inhalt.wie === 'blatt').length;
    // Ein anderes Blatt: ein neues Protokoll.
    a.spur.mehrInfo('camera.eingang');
    await a.leer();
    const nachAnderem = a.spur.anfragen.filter((x) => x.pfad === 'kamerazugriff' && x.wahl.inhalt.wie === 'blatt').length;
    const r = {
      uebernommen, fremd, unbekannt,
      seither,
      blattKameras: blattProtokoll.map((x) => x.wahl.inhalt.kameras),
      nachZweitem, nachAnderem,
      takt: a.spur.takte['kamera-bilder'].ms(),
      blattId: a.m.diagnose().blattId,
    };
    a.aufraeumen();
    return r;
  },

  async ohne_bilderlaubnis_gibt_es_nie_eine_anfrage_nach_einem_bild_oder_ein_protokoll() {
    const a = await mitAttrappe();
    a.spur.antwort = HUB(ANTWORT({ bilder: false, kameras: ANTWORT().kameras.map((k) => ({ ...k, bild: false, hinweis: 'Im Testmodus zeigt der Hub keine Kamerabilder.' })) }));
    a.m.start(a.werkzeug);
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    a.spur.knopfTipp();
    a.spur.mehrInfo('camera.garten');
    await a.leer();
    for (let i = 0; i < 3; i += 1) await a.spur.takte['kamera-bilder'].fn();
    await a.leer();
    const wand = a.finde(a.spur.wurzeln['kamera-fenster'], 'data-hp-kamera-wand', '1');
    const blatt = a.finde(a.spur.wurzeln['kamera-fenster'], 'data-hp-kamera-blatt', '1');
    const r = {
      pfade: pfade(a.spur),
      hinweisWand: wand.kinder[wand.kinder.length - 1].textContent,
      platzhalter: blatt.kinder.find((k) => k.style.cssText.includes('padding:26px')).textContent,
      markerBleiben: a.m.diagnose().kameras,
    };
    a.aufraeumen();
    return r;
  },

  async bilder_aus_auf_diesem_geraet_holt_nichts_und_schreibt_nichts_ins_protokoll() {
    const a = await mitAttrappe();
    a.spur.antwort = HUB();
    a.spur.speicher = JSON.stringify({ bilder: false });
    a.m.start(a.werkzeug);
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    a.spur.knopfTipp();
    await a.spur.takte['kamera-bilder'].fn();
    await a.leer();
    const ohne = pfade(a.spur);
    // Einschalten: ab jetzt Bilder, und das Öffnen steht im Protokoll.
    const chip = a.finde(a.spur.wurzeln['kamera-fenster'], 'data-hp-kamera-chip', 'bilder');
    a.klick(chip);
    await a.leer();
    const r = {
      ohne,
      danach: pfade(a.spur).slice(ohne.length).sort(),
      gespeichert: a.spur.gespeichert.map((s) => JSON.parse(s)),
    };
    a.aufraeumen();
    return r;
  },

  async ein_geteiltes_tablet_zeigt_nichts_von_selbst() {
    const a = await mitAttrappe();
    a.spur.antwort = HUB(ANTWORT({ geteilt: true }));
    a.m.start(a.werkzeug);
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    const z = buehne();
    a.spur.ebenen['kamera-marker'].zeichnen(z);
    a.spur.ebenen['kamera-faecher'].zeichnen(z);
    const einst = a.m.diagnose().einstellung;
    const sichtbarMarker = a.m.diagnose().markerSichtbar;
    // Marker aus, Wand zu: die nächsten Takte fragen nicht mehr.
    const vor = pfade(a.spur).length;
    await a.spur.takte['kamera-lage'].fn();
    await a.spur.takte['kamera-bilder'].fn();
    await a.leer();
    const r = { einst, sichtbarMarker, geteilt: a.m.diagnose().geteilt, neueAnfragen: pfade(a.spur).length - vor, leerlaufGilt: a.m.diagnose().leerlaufGilt };
    a.aufraeumen();
    return r;
  },

  async ein_gewaehlter_schalter_gilt_auch_auf_dem_geteilten_tablet() {
    const a = await mitAttrappe();
    a.spur.antwort = HUB(ANTWORT({ geteilt: true }));
    a.spur.speicher = JSON.stringify({ marker: true, bilder: true });
    a.m.start(a.werkzeug);
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    const r = { einst: a.m.diagnose().einstellung };
    a.aufraeumen();
    return r;
  },

  async ein_wandgeraet_schliesst_wand_und_blatt_nach_drei_minuten_ruhe() {
    const a = await mitAttrappe();
    a.spur.antwort = HUB();
    a.spur.wandgeraet = true;
    const echt = Date.now;
    let jetzt = echt();
    Date.now = () => jetzt;
    try {
      a.m.start(a.werkzeug);
      await a.spur.takte['kamera-lage'].fn();
      await a.leer();
      a.spur.knopfTipp();
      a.spur.mehrInfo('camera.garten');
      await a.leer();
      const offen = { wand: a.m.diagnose().wandOffen, blatt: a.m.diagnose().blattId, hoerer: a.spur.fensterHoerer.filter((h) => h.an).length };
      jetzt += a.m.LEERLAUF_MS - 1000;
      await a.spur.takte['kamera-lage'].fn();
      const fast = { wand: a.m.diagnose().wandOffen, blatt: a.m.diagnose().blattId };
      // Eine Berührung stellt die Uhr zurück.
      a.spur.fensterHoerer.find((h) => h.an && h.art === 'pointerdown').fn();
      jetzt += a.m.LEERLAUF_MS - 1000;
      await a.spur.takte['kamera-lage'].fn();
      const nachBeruehrung = { wand: a.m.diagnose().wandOffen, blatt: a.m.diagnose().blattId };
      jetzt += 2000;
      await a.spur.takte['kamera-lage'].fn();
      const zu = { wand: a.m.diagnose().wandOffen, blatt: a.m.diagnose().blattId, bilder: a.m.diagnose().bilder };
      return { offen, fast, nachBeruehrung, zu, leerlauf: a.m.diagnose().zaehler.leerlauf, hoererNachZu: a.spur.fensterHoerer.filter((h) => h.an).length };
    } finally {
      Date.now = echt;
      a.aufraeumen();
    }
  },

  async ein_gewoehnliches_geraet_schliesst_die_wand_nie_von_selbst() {
    const a = await mitAttrappe();
    a.spur.antwort = HUB();
    const echt = Date.now;
    let jetzt = echt();
    Date.now = () => jetzt;
    try {
      a.m.start(a.werkzeug);
      await a.spur.takte['kamera-lage'].fn();
      a.spur.knopfTipp();
      await a.leer();
      jetzt += 10 * a.m.LEERLAUF_MS;
      await a.spur.takte['kamera-lage'].fn();
      const offen = a.spur.fensterHoerer.filter((h) => h.an).length;
      a.spur.knopfTipp();
      return { wand: true, hoererOffen: offen, hoererZu: a.spur.fensterHoerer.filter((h) => h.an).length };
    } finally {
      Date.now = echt;
      a.aufraeumen();
    }
  },

  async ruhen_schliesst_alles_gibt_bitmaps_frei_und_weiter_holt_die_lage_neu() {
    const a = await mitAttrappe();
    a.spur.antwort = HUB();
    a.m.start(a.werkzeug);
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    a.spur.knopfTipp();
    a.spur.mehrInfo('camera.garten');
    await a.leer();
    await a.spur.takte['kamera-bilder'].fn();
    await a.leer();
    const vorher = a.m.diagnose();
    const offeneBitmaps = a.spur.bitmaps.filter((b) => !b.zu).length;
    a.m.ruhen();
    const nach = a.m.diagnose();
    const vorWeiter = pfade(a.spur).length;
    a.m.weiter();
    await a.leer();
    const r = {
      vorher: { wand: vorher.wandOffen, blatt: vorher.blattId, bilder: vorher.bilder, bilderMitBild: vorher.bilderMitBild, offeneBitmaps },
      nach: { wand: nach.wandOffen, blatt: nach.blattId, bilder: nach.bilder, hatDaten: nach.hatDaten },
      nachRuhenOffeneBitmaps: a.spur.bitmaps.filter((b) => !b.zu).length,
      hoererNachRuhen: nach.leerlaufGilt,
      weiterFragt: pfade(a.spur).length - vorWeiter,
    };
    a.aufraeumen();
    return r;
  },

  async ein_verborgenes_haus_fragt_nicht_und_ende_traegt_alles_ab() {
    const a = await mitAttrappe();
    a.spur.antwort = HUB();
    a.m.start(a.werkzeug);
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    // Die Wand ist offen und ein Blatt aufgeschlagen - und dann wird das Haus verborgen.
    a.spur.knopfTipp();
    a.spur.mehrInfo('camera.garten');
    await a.leer();
    const davor = pfade(a.spur).length;
    a.spur.sichtbar = false;
    a.m.weiter();
    await a.spur.takte['kamera-bilder'].fn();
    await a.leer();
    const verborgen = pfade(a.spur).slice(davor);
    // Wieder sichtbar: dieselbe Funktion holt wieder.
    a.spur.sichtbar = true;
    await a.spur.takte['kamera-bilder'].fn();
    await a.leer();
    const wieder = pfade(a.spur).slice(davor);
    a.m.ende();
    const r = {
      verborgen,
      wieder,
      takteNachEnde: Object.keys(a.spur.takte),
      hakenNachEnde: a.spur.mehrInfo,
      hoerer: a.spur.fensterHoerer.filter((h) => h.an).length,
    };
    a.aufraeumen();
    return r;
  },

  async eine_spaete_antwort_schreibt_nicht_in_ein_geleertes_fenster() {
    const a = await mitAttrappe();
    let freigeben;
    const warten = new Promise((ok) => {
      freigeben = ok;
    });
    a.spur.antwort = (pfad) => {
      if (pfad.startsWith('kamerabild/')) return warten.then(BILD);
      return HUB()(pfad);
    };
    a.m.start(a.werkzeug);
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    a.spur.knopfTipp();
    a.spur.mehrInfo('camera.garten');
    await a.leer();
    a.spur.takte['kamera-bilder'].fn();
    await a.leer();
    // Bevor das Bild ankommt, räumt die Bühne ab.
    a.spur.ebenen['kamera-fenster'].aufraeumen('ruhen');
    freigeben();
    await a.leer();
    const r = { offeneBitmaps: a.spur.bitmaps.filter((b) => !b.zu).length, bitmaps: a.spur.bitmaps.length, bilder: a.m.diagnose().bilder };
    a.aufraeumen();
    return r;
  },

  async ein_konto_ohne_kameras_bekommt_keinen_knopf_und_keinen_marker() {
    const a = await mitAttrappe();
    a.spur.antwort = HUB(ANTWORT({ kameras: [], spur: [] }));
    a.m.start(a.werkzeug);
    const vorDerAntwort = a.spur.knopf.hidden;
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    a.spur.ebenen['kamera-marker'].zeichnen(buehne());
    const ohne = { verborgen: a.spur.knopf.hidden, marker: a.m.diagnose().marker };
    a.spur.antwort = HUB();
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    const mit = { verborgen: a.spur.knopf.hidden, kameras: a.m.diagnose().kameras };
    a.aufraeumen();
    return { vorDerAntwort, ohne, mit };
  },

  async marker_folgen_dem_haus_und_ein_marker_pro_kamera() {
    const a = await mitAttrappe();
    a.spur.antwort = HUB();
    a.m.start(a.werkzeug);
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    a.spur.ebenen['kamera-marker'].zeichnen(buehne());
    const eins = a.m.diagnose();
    a.spur.ebenen['kamera-marker'].zeichnen(buehne());
    const zwei = a.m.diagnose();
    a.spur.ebenen['kamera-marker'].zeichnen(buehne({ etage: null }));
    const alle = a.m.diagnose();
    a.spur.ebenen['kamera-marker'].zeichnen(buehne({ etage: 'og' }));
    const og = a.m.diagnose();
    const k = a.spur.wurzeln['kamera-marker'].kinder;
    a.spur.ebenen['kamera-marker'].zeichnen(buehne());
    const r = {
      eins: [eins.marker, eins.markerSichtbar],
      zwei: [zwei.marker, zwei.markerSichtbar],
      alleEtagen: [alle.marker, alle.markerSichtbar],
      andereEtage: [og.marker, og.markerSichtbar],
      knoten: k.length,
      transform: k[0].style.transform,
      beschriftung: k[0].attr['aria-label'],
      plakette: k[0].kinder[1].textContent,
      plakettenStil: k[0].kinder[1].style.display,
    };
    a.aufraeumen();
    return r;
  },

  async kegel_und_spur_ruhen_waehrend_des_ziehens_die_marker_nicht() {
    const a = await mitAttrappe();
    a.spur.antwort = HUB();
    a.m.start(a.werkzeug);
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    const z = buehne();
    const f = a.spur.ebenen['kamera-faecher'];
    const echt = globalThis.performance.now.bind(globalThis.performance);
    let t = 5000;
    globalThis.performance.now = () => t;
    try {
      f.zeichnen(z);
      const ersteZeichnung = a.m.diagnose().zaehler.zeichnungenFaecher;
      t += 16;
      f.zeichnen(z);
      t += 16;
      f.zeichnen(z);
      const beimZiehen = a.m.diagnose().zaehler.zeichnungenFaecher;
      t += 400;
      f.zeichnen(z);
      const nachRuhe = a.m.diagnose().zaehler.zeichnungenFaecher;
      a.spur.ebenen['kamera-marker'].zeichnen(z);
      return { ersteZeichnung, beimZiehen, nachRuhe, markerWaehrendDesZiehens: a.m.diagnose().markerSichtbar };
    } finally {
      globalThis.performance.now = echt;
      a.aufraeumen();
    }
  },

  // ── Nachbesserung (zweite Runde) ─────────────────────────────────────

  async neue_reine_rechnungen() {
    const m = await lade();
    const viele = m.antwortAuswerten({
      ...ANTWORT(),
      kameras: Array.from({ length: 20 }, (_, i) => ({ ...ANTWORT().kameras[0], id: `camera.k${i}`, bild: i !== 3 })),
    });
    const wand = new Set(m.wandKameras(viele).map((k) => k.id));
    const ziele = m.bildZiele({ daten: viele, bilderAn: true, wand: true, blattId: null }).map((z) => z.id);
    const prot = m.protokollZiele({ daten: viele, bilderAn: true, wie: 'wand', blattId: null });
    return {
      kacheln: wand.size,
      zieleAlleAufKacheln: ziele.every((id) => wand.has(id)),
      protAlleAufKacheln: prot.every((id) => wand.has(id)),
      zieleAnzahl: ziele.length,
      protAnzahl: prot.length,
      ohneDaten: m.wandKameras(null),
      offen: m.protokollOffen(['camera.a', 'camera.b', 'camera.c'], new Set(['camera.b'])),
      offenNichts: m.protokollOffen(['camera.a'], new Set(['camera.a'])),
      ausgang: [200, 404, 409, 413, 422, 0, 401, 403, 429, 500, 502, 503, 204, undefined].map((c) => m.protokollAusgang(c)),
      versuche: m.PROTOKOLL_VERSUCHE,
      frei: [
        m.kameraFreigegeben({ geteilt: false, gewaehlt: { marker: null, kegel: null, spur: null, bilder: null } }),
        m.kameraFreigegeben({ geteilt: true, gewaehlt: { marker: null, kegel: null, spur: null, bilder: null } }),
        m.kameraFreigegeben({ geteilt: true, gewaehlt: { marker: null, kegel: null, spur: null, bilder: true } }),
        m.kameraFreigegeben({ geteilt: true, gewaehlt: { marker: false, kegel: false, spur: false, bilder: false } }),
      ],
      alter: [
        m.bildAlter({ zeit: 0, jetzt: 99999 }),
        m.bildAlter({ zeit: 1000, jetzt: 1000 + m.BILD_ALTER_ZEIGEN_MS - 1 }),
        m.bildAlter({ zeit: 1000, jetzt: 1000 + m.BILD_ALTER_ZEIGEN_MS }),
        m.bildAlter({ zeit: 1000, jetzt: 1000 + m.BILD_ABBLENDEN_MS }),
        m.bildAlter({ zeit: 5000, jetzt: 1000 }),
        m.bildAlter({ zeit: 1000, jetzt: NaN }),
      ],
      schwellen: [m.BILD_ALTER_ZEIGEN_MS, m.BILD_ABBLENDEN_MS],
      alterSatz: m.bildAlterText(12, ''),
      alterSatzGrund: m.bildAlterText(40, 'Von dieser Kamera gibt es gerade kein Bild.'),
      alterSatzOhneZahl: m.bildAlterText(NaN, ''),
      lageTablet: m.blattLage({ breite: 1180, hoehe: 820, raum: { unten: 112, maxHoehe: 700 }, links: false }),
      lageTabletLinks: m.blattLage({ breite: 1180, hoehe: 820, raum: { unten: 112, maxHoehe: 700 }, links: true }),
      lageTelefon: m.blattLage({ breite: 390, hoehe: 844, raum: { unten: 112, maxHoehe: 720 }, links: false }),
      lageTelefonLinks: m.blattLage({ breite: 390, hoehe: 844, raum: { unten: 112, maxHoehe: 720 }, links: true }),
      lageTelefonLinksNiedrig: m.blattLage({ breite: 390, hoehe: 300, raum: { unten: 112, maxHoehe: 100 }, links: true }),
      bildHoehe: [m.blattBildHoehe(700), m.blattBildHoehe(299), m.blattBildHoehe(193), m.blattBildHoehe(120), m.blattBildHoehe(NaN)],
      lageNiedrigQuer: m.blattLage({ breite: 844, hoehe: 390, raum: { unten: 60, maxHoehe: 193 }, links: false }),
      gitterNormal: m.wandGitterStil({ kompakt: false }),
      gitterKompakt: m.wandGitterStil({ kompakt: true }),
      wandZurueck: [
        m.wandTritZurueck({ blattOffen: true, breite: 390 }),
        m.wandTritZurueck({ blattOffen: true, breite: 1180 }),
        m.wandTritZurueck({ blattOffen: false, breite: 390 }),
        m.wandTritZurueck({ blattOffen: true, breite: NaN }),
      ],
      markerZiel: [m.MARKER_ZIEL, m.MARKER_KREIS],
      kennungen: m
        .antwortAuswerten({
          ...ANTWORT(),
          kameras: ['camera.ok_1', 'camera.a/b', 'camera.a b', 'camera.', 'camera.GROSS', 'camera.' + 'x'.repeat(81), 'camera.' + 'x'.repeat(80), 'camera..', 'light.x', 'camera.ü'].map((id) => ({ ...ANTWORT().kameras[0], id })),
        })
        .kameras.map((k) => k.id.length),
    };
  },

  async ein_geteiltes_tablet_zeigt_in_der_wand_ohne_wahl_weder_namen_noch_zustand() {
    const a = await mitAttrappe();
    a.spur.antwort = HUB(ANTWORT({ geteilt: true }));
    // Eine Uhr von Hand: Beim Öffnen fragt die Wand nur nach, wenn die Lage älter als vier Sekunden ist -
    // ohne Vorspulen läge das Öffnen immer unter dieser Schwelle, und der Test prüfte nichts.
    const echt = Date.now;
    let jetzt = echt();
    Date.now = () => jetzt;
    a.m.start(a.werkzeug);
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    const lagenFragen = () => pfade(a.spur).filter((p) => p === 'kameras').length;
    const nachStart = lagenFragen();
    jetzt += 10000;
    a.spur.knopfTipp();
    await a.leer();
    const nachOeffnen = lagenFragen();
    const wurzel = a.spur.wurzeln['kamera-fenster'];
    const wand = a.finde(wurzel, 'data-hp-kamera-wand', '1');
    const vorher = { text: sichtbarerText(wand), kacheln: wand.kinder.length, sperre: a.finde(wand, 'data-hp-kamera-sperre', '1').style.display };
    const hakenAbgelehnt = a.spur.mehrInfo('camera.garten');
    const blattDa = Boolean(a.finde(wurzel, 'data-hp-kamera-blatt', '1'));
    const diagVor = a.m.diagnose();
    const nochmal = pfade(a.spur).length;
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    const nachTakt = pfade(a.spur).length - nochmal;
    // Nach einer Pause (Seite verborgen, wieder sichtbar) ist die Lage vergessen: Die eine erste Frage
    // klärt von neuem, ob das Gerät geteilt ist. Ein Tipp auf den Knopf danach fragt nicht noch einmal.
    a.m.ruhen();
    jetzt += 10000;
    a.m.weiter();
    await a.leer();
    const nachPause = lagenFragen();
    jetzt += 10000;
    a.spur.knopfTipp();
    await a.leer();
    const nachPauseOeffnen = lagenFragen();
    // «Weiter» ohne vorherige Pause, mehr als einen Takt nach der letzten Frage: nichts wird gezeigt, nichts gefragt.
    jetzt += 10000;
    a.m.weiter();
    await a.leer();
    const nachWeiter = lagenFragen();
    Date.now = echt;
    // Einschalten: alle vier Schalter an, gespeichert, und die Kameras stehen da.
    a.klick(a.finde(wand, 'data-hp-kamera-chip', 'einschalten'));
    await a.leer();
    const nachher = {
      text: sichtbarerText(wand),
      gespeichert: a.spur.gespeichert.map((x) => JSON.parse(x)),
      gewaehlt: a.m.diagnose().gewaehlt,
      protokoll: a.spur.anfragen.filter((x) => x.pfad === 'kamerazugriff').map((x) => x.wahl.inhalt.wie),
      bilder: pfade(a.spur).filter((p) => p.startsWith('kamerabild/')).length > 0,
      hakenNun: a.spur.mehrInfo('camera.garten'),
    };
    const r = { vorher, hakenAbgelehnt, blattDa, blattId: diagVor.blattId, nachTakt, lagen: { nachStart, nachOeffnen, nachPause, nachPauseOeffnen, nachWeiter }, nachher };
    a.aufraeumen();
    return r;
  },

  async eine_verlorene_meldung_wird_wiederholt_und_eine_hoffnungslose_nicht() {
    const lauf = async (verhalten) => {
      const a = await mitAttrappe();
      let n = 0;
      a.spur.antwort = (pfad, wahl) => {
        if (pfad === 'kamerazugriff') {
          n += 1;
          return verhalten(n);
        }
        return HUB()(pfad, wahl);
      };
      a.m.start(a.werkzeug);
      await a.spur.takte['kamera-lage'].fn();
      await a.leer();
      a.spur.knopfTipp();
      await a.leer();
      for (let i = 0; i < 8; i += 1) {
        await a.spur.takte['kamera-lage'].fn();
        await a.leer();
      }
      const r = { posts: n, fehler: a.m.diagnose().zaehler.protokollFehler };
      a.aufraeumen();
      return r;
    };
    const ok = { status: 200, json: async () => ({ ok: true }) };
    return {
      zweimalKeinNetz: await lauf((n) => {
        if (n <= 2) throw new Error('kein Netz');
        return ok;
      }),
      zweimal503: await lauf((n) => (n <= 2 ? { status: 503, json: async () => ({}) } : ok)),
      immerKeinNetz: await lauf(() => {
        throw new Error('kein Netz');
      }),
      immer404: await lauf(() => ({ status: 404, json: async () => ({}) })),
      immer422: await lauf(() => ({ status: 422, json: async () => ({}) })),
      sofortGut: await lauf(() => ok),
    };
  },

  async wand_zu_und_wieder_auf_steht_zweimal_im_protokoll_und_eine_spaete_kamera_wird_nachgemeldet() {
    const a = await mitAttrappe();
    let lage = ANTWORT({ kameras: [ANTWORT().kameras[0], { ...ANTWORT().kameras[1], lage: 'offline', bild: false }] });
    a.spur.antwort = (pfad, wahl) => HUB(lage)(pfad, wahl);
    a.m.start(a.werkzeug);
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    const posts = () => a.spur.anfragen.filter((x) => x.pfad === 'kamerazugriff').map((x) => [x.wahl.inhalt.wie, x.wahl.inhalt.kameras]);
    a.spur.knopfTipp(); // auf
    await a.leer();
    const erste = posts();
    // Die Gartenkamera kommt nach dem Öffnen online: Sie steht danach ebenfalls darin, die erste nicht noch einmal.
    lage = ANTWORT();
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    const nachOnline = posts();
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    const nochEinTakt = posts().length;
    a.spur.knopfTipp(); // zu
    await a.leer();
    a.spur.knopfTipp(); // wieder auf
    await a.leer();
    const nachWiederAuf = posts();
    const r = { erste, nachOnline, nochEinTakt, nachWiederAuf };
    a.aufraeumen();
    return r;
  },

  async ein_altes_bild_sagt_sein_alter_und_wird_abgeblendet_eine_absage_mit_grund_wirft_es_weg() {
    const a = await mitAttrappe();
    let bildAntwort = null;
    a.spur.antwort = (pfad, wahl) => (pfad.startsWith('kamerabild/') && bildAntwort ? bildAntwort() : HUB()(pfad, wahl));
    const echt = Date.now;
    let jetzt = echt();
    Date.now = () => jetzt;
    try {
      a.m.start(a.werkzeug);
      await a.spur.takte['kamera-lage'].fn();
      await a.leer();
      a.spur.knopfTipp();
      a.spur.mehrInfo('camera.garten');
      await a.leer();
      const blatt = a.finde(a.spur.wurzeln['kamera-fenster'], 'data-hp-kamera-blatt', '1');
      const warnung = a.finde(blatt, 'data-hp-kamera-bildalter', '1');
      const flaeche = blatt.kinder.find((k) => k.tag === 'canvas');
      const frisch = { warnung: warnung.style.display, deckkraft: flaeche.style.opacity, mitBild: a.m.diagnose().bilderMitBild };
      // Der Hub ist weg: Das letzte Bild bleibt, aber es sagt, wie alt es ist.
      bildAntwort = () => ({ status: 502, blob: async () => ({ text: async () => '{"detail":"Die Kamera liefert gerade kein Bild."}' }) });
      jetzt += 9000;
      await a.spur.takte['kamera-bilder'].fn();
      await a.leer();
      const alt = { warnung: warnung.style.display, text: warnung.textContent, deckkraft: flaeche.style.opacity, mitBild: a.m.diagnose().bilderMitBild };
      jetzt += 8000;
      await a.spur.takte['kamera-bilder'].fn();
      await a.leer();
      const abgeblendet = { warnung: warnung.style.display, deckkraft: flaeche.style.opacity };
      // Wieder ein Bild: kein Hinweis mehr.
      bildAntwort = null;
      await a.spur.takte['kamera-bilder'].fn();
      await a.leer();
      const wieder = { warnung: warnung.style.display, deckkraft: flaeche.style.opacity };
      // Eine Absage mit Grund (Privatmodus): Das Bild ist weg, nicht nur gedämpft.
      bildAntwort = () => ({ status: 409, blob: async () => ({ text: async () => '{"detail":"Die Kamera ist im Privatmodus."}' }) });
      await a.spur.takte['kamera-bilder'].fn();
      await a.leer();
      const privat = { mitBild: a.m.diagnose().bilderMitBild, offeneBitmaps: a.spur.bitmaps.filter((b) => !b.zu).length };
      return { frisch, alt, abgeblendet, wieder, privat };
    } finally {
      Date.now = echt;
      a.aufraeumen();
    }
  },

  async an_der_wand_steht_das_alter_in_der_zeile_und_ein_altes_bild_ist_gedaempft() {
    const a = await mitAttrappe();
    let bildAntwort = null;
    a.spur.antwort = (pfad, wahl) => (pfad.startsWith('kamerabild/') && bildAntwort ? bildAntwort() : HUB()(pfad, wahl));
    const echt = Date.now;
    let jetzt = echt();
    Date.now = () => jetzt;
    try {
      a.m.start(a.werkzeug);
      await a.spur.takte['kamera-lage'].fn();
      await a.leer();
      a.spur.knopfTipp();
      await a.leer();
      await a.spur.takte['kamera-bilder'].fn();
      await a.leer();
      const kachel = a.finde(a.spur.wurzeln['kamera-fenster'], 'data-hp-kamera-kachel', 'camera.garten');
      const flaeche = kachel.kinder[0];
      const zeile = kachel.kinder[2];
      const frisch = { zeile: zeile.textContent, deckkraft: flaeche.style.opacity };
      bildAntwort = () => ({ status: 503, blob: async () => ({ text: async () => '{}' }) });
      jetzt += 9000;
      await a.spur.takte['kamera-bilder'].fn();
      await a.leer();
      const alt = { zeile: zeile.textContent, deckkraft: flaeche.style.opacity };
      jetzt += 8000;
      await a.spur.takte['kamera-bilder'].fn();
      await a.leer();
      return { frisch, alt, abgeblendet: { deckkraft: flaeche.style.opacity } };
    } finally {
      Date.now = echt;
      a.aufraeumen();
    }
  },

  async schliesst_das_blatt_gibt_es_sein_grosses_bild_frei_obwohl_die_wand_offen_bleibt() {
    const a = await mitAttrappe();
    a.spur.antwort = HUB();
    a.m.start(a.werkzeug);
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    a.spur.knopfTipp();
    await a.leer();
    await a.spur.takte['kamera-bilder'].fn(); // Wandbilder: zwei Kameras
    await a.leer();
    a.spur.mehrInfo('camera.garten');
    await a.leer();
    const mitBlatt = { offen: a.spur.bitmaps.filter((b) => !b.zu).length, bilder: a.m.diagnose().bilderMitBild };
    // Das Blatt schliessen: über Escape am Blatt.
    const blatt = a.finde(a.spur.wurzeln['kamera-fenster'], 'data-hp-kamera-blatt', '1');
    blatt.hoerer.keydown.forEach((f) => f({ key: 'Escape', stopPropagation() {} }));
    await a.leer();
    const nachZu = { offen: a.spur.bitmaps.filter((b) => !b.zu).length, bilder: a.m.diagnose().bilderMitBild, wand: a.m.diagnose().wandOffen, blatt: a.m.diagnose().blattId };
    const r = { mitBlatt, nachZu };
    a.aufraeumen();
    return r;
  },

  async ein_bild_das_nach_dem_aufraeumen_fertig_wird_wird_nicht_behalten() {
    const a = await mitAttrappe();
    let los;
    const warten = new Promise((ok) => {
      los = ok;
    });
    const echt = globalThis.createImageBitmap;
    globalThis.createImageBitmap = async (blob) => {
      await warten;
      return echt(blob);
    };
    a.spur.antwort = HUB();
    a.m.start(a.werkzeug);
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    a.spur.knopfTipp();
    a.spur.mehrInfo('camera.garten');
    await a.leer();
    a.spur.takte['kamera-bilder'].fn();
    await a.leer();
    // Die Antwort ist da, das Bild wird gerade entschlüsselt - und die Bühne räumt ab.
    a.spur.ebenen['kamera-fenster'].aufraeumen('ruhen');
    los();
    await a.leer();
    const r = { gemacht: a.spur.bitmaps.length, offen: a.spur.bitmaps.filter((b) => !b.zu).length, bilder: a.m.diagnose().bilder };
    globalThis.createImageBitmap = echt;
    a.aufraeumen();
    return r;
  },

  async ein_altes_bild_aus_einem_frueheren_lauf_ueberschreibt_kein_neues() {
    const a = await mitAttrappe();
    let los;
    const warten = new Promise((ok) => {
      los = ok;
    });
    const echt = globalThis.createImageBitmap;
    let n = 0;
    globalThis.createImageBitmap = async (blob) => {
      n += 1;
      if (n === 1) await warten;
      return echt(blob);
    };
    a.spur.antwort = HUB();
    a.m.start(a.werkzeug);
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    a.spur.mehrInfo('camera.garten'); // das erste Bild bleibt beim Entschlüsseln hängen
    await a.leer();
    // Der Zugang pausiert und kommt zurück; das Blatt geht neu auf und holt sein Bild - das kommt sofort.
    a.m.ruhen();
    a.m.weiter();
    await a.leer();
    a.spur.mehrInfo('camera.garten');
    await a.leer();
    const mitNeuem = { offen: a.spur.bitmaps.filter((b) => !b.zu).length, bilderMitBild: a.m.diagnose().bilderMitBild };
    // Jetzt wird das alte fertig: Es gehört zu einem früheren Lauf und muss zugehen, nicht in den neuen Eintrag fallen.
    los();
    await a.leer();
    const r = { mitNeuem, nachAltem: { offen: a.spur.bitmaps.filter((b) => !b.zu).length, gemacht: a.spur.bitmaps.length, bilderMitBild: a.m.diagnose().bilderMitBild } };
    globalThis.createImageBitmap = echt;
    a.aufraeumen();
    return r;
  },

  async blatt_wand_und_marker_liegen_dem_finger_und_dem_raumblatt_nicht_im_weg() {
    const a = await mitAttrappe();
    a.spur.antwort = HUB();
    a.m.start(a.werkzeug);
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    a.spur.ebenen['kamera-marker'].zeichnen(buehne());
    const marker = a.spur.wurzeln['kamera-marker'].kinder[0];
    const wurzel = a.spur.wurzeln['kamera-fenster'];
    const rechteck = (breite, hoehe) => a.spur.rechtecke.set(wurzel, { width: breite, height: hoehe, top: 0, bottom: hoehe, left: 0, right: breite });
    // Telefon: «Livebild öffnen» lässt das Raumblatt unten stehen; das Blatt geht nach oben, die Wand tritt zurück.
    rechteck(390, 844);
    a.spur.knopfTipp();
    await a.leer();
    const wand = a.finde(wurzel, 'data-hp-kamera-wand', '1');
    a.spur.mehrInfo('camera.garten');
    await a.leer();
    a.spur.ebenen['kamera-fenster'].zeichnen();
    const blatt = a.finde(wurzel, 'data-hp-kamera-blatt', '1');
    const telefon = {
      wand: wand.style.display,
      blatt: { top: blatt.style.top, bottom: blatt.style.bottom, maxHeight: blatt.style.maxHeight },
    };
    // Dasselbe über den Marker (kein Raumblatt): unten über dem Dock, die Wand tritt trotzdem zurück.
    blatt.hoerer.keydown.forEach((f) => f({ key: 'Escape', stopPropagation() {} }));
    a.finde(a.spur.wurzeln['kamera-marker'], 'data-hp-kamera-marker', 'camera.garten').hoerer.click.forEach((f) => f({ stopPropagation() {} }));
    await a.leer();
    a.spur.ebenen['kamera-fenster'].zeichnen();
    const ueberMarker = { blatt: { top: a.finde(wurzel, 'data-hp-kamera-blatt', '1').style.top, bottom: a.finde(wurzel, 'data-hp-kamera-blatt', '1').style.bottom }, wand: wand.style.display };
    // Wieder zu: die Wand ist wieder da.
    // Ohne ein Neuzeichnen der Bühne dazwischen: Die Bühne zeichnet das Fenster nur bei einer
    // Änderung, und «Blatt zu» muss die Wand selbst wieder hervorholen.
    a.finde(wurzel, 'data-hp-kamera-blatt', '1').hoerer.keydown.forEach((f) => f({ key: 'Escape', stopPropagation() {} }));
    const wiederDa = wand.style.display;
    const wandNachBlatt = { offen: a.m.diagnose().wandOffen, blatt: a.m.diagnose().blattId };
    // Wer auf dem Telefon bei offenem Blatt den Knopf «Kamerablick» tippt, will die Wand sehen:
    // Das Blatt geht zu, sonst träte sie hinter ein Blatt zurück und nichts erschiene.
    a.spur.knopfTipp(); // Wand zu
    a.spur.mehrInfo('camera.garten'); // Blatt auf, Wand ist nicht da
    await a.leer();
    const blattAllein = a.m.diagnose().blattId;
    a.spur.knopfTipp(); // Wand auf, bei offenem Blatt
    await a.leer();
    const wandBeiBlatt = { blatt: a.m.diagnose().blattId, offen: a.m.diagnose().wandOffen, anzeige: wand.style.display };
    // Die Wand ist schon offen und liegt hinter einem Blatt: Ein Tipp auf den Knopf zeigt sie (das
    // Blatt geht zu), er schliesst nicht die unsichtbare Wand.
    a.spur.mehrInfo('camera.garten');
    await a.leer();
    const verborgen = { blatt: a.m.diagnose().blattId, offen: a.m.diagnose().wandOffen, anzeige: wand.style.display };
    a.spur.knopfTipp();
    await a.leer();
    const verborgenGetippt = { blatt: a.m.diagnose().blattId, offen: a.m.diagnose().wandOffen, anzeige: wand.style.display };
    // Tablet: Wand und Blatt liegen nebeneinander.
    rechteck(1180, 820);
    a.spur.mehrInfo('camera.garten');
    a.spur.ebenen['kamera-fenster'].zeichnen();
    const tablet = { wand: wand.style.display, blattLinks: a.finde(wurzel, 'data-hp-kamera-blatt', '1').style.left };
    // Ein niedriges Fenster: Die Schalter bleiben in einer Zeile.
    const zeile = a.finde(wand, 'data-hp-kamera-chip', 'marker').parent;
    rechteck(1180, 400);
    a.spur.ebenen['kamera-fenster'].zeichnen();
    const niedrig = zeile.style.cssText;
    const blattBild = a.finde(wurzel, 'data-hp-kamera-blatt', '1').kinder.find((k) => k.tag === 'canvas');
    const bildNiedrig = { maxHeight: blattBild.style.maxHeight, passung: blattBild.style.objectFit };
    const gitterNiedrig = { fluss: [...wand.kinder].map((k) => k.style.gridAutoFlow).filter(Boolean) };
    rechteck(1180, 820);
    a.spur.ebenen['kamera-fenster'].zeichnen();
    const hoch = zeile.style.cssText;
    const bildHoch = { maxHeight: blattBild.style.maxHeight, passung: blattBild.style.objectFit };
    const gitterHoch = [...wand.kinder].map((k) => k.style.gridAutoFlow).filter(Boolean);
    const r = { markerStil: marker.style.cssText, markerKinder: marker.kinder.length, telefon, ueberMarker, wiederDa, wandNachBlatt, blattAllein, wandBeiBlatt, verborgen, verborgenGetippt, tablet, niedrig, hoch, gitterNiedrig, gitterHoch, bildNiedrig, bildHoch };
    a.aufraeumen();
    return r;
  },

  async oeffnet_ein_fenster_am_selben_platz_schliesst_sich_das_andere() {
    const a = await mitAttrappe();
    a.spur.antwort = HUB();
    a.m.start(a.werkzeug);
    await a.spur.takte['kamera-lage'].fn();
    await a.leer();
    let wetterZu = 0;
    a.spur.gruppen.wetter = () => {
      wetterZu += 1;
    };
    a.spur.knopfTipp();
    await a.leer();
    const nachWand = { wetterZu, gruppen: a.spur.gruppeGeoeffnet };
    // Das Wetterfenster geht auf: Es ruft die Schliesser der anderen - die Wand geht zu.
    a.spur.gruppen.kamera();
    const nachWetter = { wand: a.m.diagnose().wandOffen };
    // Das Blatt tut dasselbe wie die Wand.
    a.spur.mehrInfo('camera.garten');
    await a.leer();
    const nachBlatt = { wetterZu, blatt: a.m.diagnose().blattId };
    a.spur.gruppen.kamera();
    const blattZu = a.m.diagnose().blattId;
    a.m.ende();
    const r = { nachWand, nachWetter, nachBlatt, blattZu, gruppenNachEnde: Object.keys(a.spur.gruppen) };
    a.aufraeumen();
    return r;
  },

  async das_blatt_zeigt_die_spur_nur_wenn_der_schalter_an_ist() {
    const lauf = async (speicher) => {
      const a = await mitAttrappe();
      a.spur.antwort = HUB();
      a.spur.speicher = speicher;
      a.m.start(a.werkzeug);
      await a.spur.takte['kamera-lage'].fn();
      await a.leer();
      a.spur.knopfTipp();
      a.spur.mehrInfo('camera.garten');
      await a.leer();
      const blatt = a.finde(a.spur.wurzeln['kamera-fenster'], 'data-hp-kamera-blatt', '1');
      const kopf = blatt.kinder.find((k) => k.textContent === 'Zuletzt bewegt');
      const r = { kopf: kopf.style.display, text: sichtbarerText(blatt).includes('Eingang') };
      a.aufraeumen();
      return r;
    };
    return { an: await lauf(null), aus: await lauf(JSON.stringify({ spur: false })) };
  },
};

const lauf = SZENEN[szene];
if (!lauf) {
  console.error(`Unbekannte Szene: ${szene}`);
  process.exit(2);
}
const ergebnis = await lauf();
console.log(JSON.stringify(ergebnis));
