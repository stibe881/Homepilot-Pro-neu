// Prüfstand für hub/homepilot/haus3d/klang.js (Punkt 789): die reinen Rechnungen und das Verhalten
// gegen eine Attrappe der Bühnenhilfe, aus der echten Datei, ohne Browser.
// Aufruf: node klang_harness.mjs <klang.js> <szene>; Ergebnis: eine Zeile JSON auf stdout.
//
// Was das nicht misst: Layout und Stapelfolge im echten Browser, das Zusammenspiel mit der
// Oberfläche von NeonPlan, Berührung, Safari - das steht im Bericht der Stufe (Messung im Chromium)
// und unter «Am Gerät zu prüfen» in docs/haus3d.md.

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

// ── Eine Attrappe der Bühnenhilfe und des Browsers für das Verhalten ─────

async function mitAttrappe(wahl = {}) {
  const dir = mkdtempSync(join(tmpdir(), 'klang-harness-'));
  copyFileSync(pfad, join(dir, 'klang.js'));
  writeFileSync(
    join(dir, 'buehne.js'),
    `
    export const spur = {
      anfragen: [], takte: {}, knopfTipp: null, knopfAktiv: [], speicher: ${JSON.stringify(wahl.speicher ?? null)}, ebenen: {}, wurzeln: {}, knopfName: null, knopfTitel: null,
      antwort: null, sichtbar: true, gespeichert: [], gruppen: {}, gruppeGeoeffnet: [], gruppeAbgemeldet: 0, ebeneAbgemeldet: 0,
      knopfEntfernt: 0, neu: 0, meldungen: [], fenster: [], ereignisse: [], tags: [], tippfolge: [], beobachter: [],
    };
    class K {
      constructor(tag) {
        this.tag = tag; this.kinder = []; this.style = { cssText: '' }; this.attr = {}; this.parent = null; this.hoerer = {};
        this.textContent = ''; this.value = ''; this.scrollTop = 0; this.type = ''; this.disabled = false; this.animationen = [];
        spur.tags.push(tag);
      }
      get parentNode() { return this.parent; }
      get isConnected() { let k = this; while (k.parent) k = k.parent; return k.wurzel === true; }
      append(...k) { for (const x of k) { if (typeof x === 'string') continue; if (x.parent) x.remove(); x.parent = this; this.kinder.push(x); } }
      prepend(...k) { for (const x of k) { x.parent = this; this.kinder.unshift(x); } }
      replaceChildren(...k) { for (const x of this.kinder) x.parent = null; this.kinder = []; this.append(...k); }
      remove() { if (this.parent) { this.parent.kinder = this.parent.kinder.filter((x) => x !== this); this.parent = null; } }
      setAttribute(n, w) { this.attr[n] = String(w); }
      getAttribute(n) { return this.attr[n] ?? null; }
      addEventListener(a, f) { (this.hoerer[a] ||= []).push(f); }
      removeEventListener() {}
      focus() {}
      getBoundingClientRect() { return { width: 1000, height: 700, top: 0, bottom: 700, left: 0, right: 1000 }; }
      animate(bild, opt) { const a = { bild, opt, abgebrochen: false, cancel() { a.abgebrochen = true; } }; this.animationen.push(a); return a; }
    }
    globalThis.__K = K;
    globalThis.document = {
      createElement: (t) => new K(t),
      createElementNS: (ns, t) => { spur.tags.push('ns:' + ns); return new K(t); },
      body: Object.assign(new K('body'), { wurzel: true }),
    };
    globalThis.CustomEvent = class { constructor(art, o) { this.type = art; this.detail = o && o.detail; } };
    globalThis.window = {
      innerWidth: ${wahl.breite || 1180}, innerHeight: 820,
      addEventListener: (art, fn) => spur.fenster.push({ art, fn, an: true }),
      removeEventListener: (art, fn) => { const h = spur.fenster.find((x) => x.art === art && x.fn === fn && x.an); if (h) h.an = false; },
      dispatchEvent: (e) => { spur.ereignisse.push(e); return true; },
      matchMedia: () => ({ matches: ${wahl.reduziert === true} }),
    };
    globalThis.MutationObserver = class { constructor(fn) { this.fn = fn; spur.beobachter.push(this); } observe() {} disconnect() {} };
    export const anmelden = (name, ebene) => {
      const wurzel = new K('div'); wurzel.wurzel = true; spur.ebenen[name] = ebene; spur.wurzeln[name] = wurzel;
      return { wurzel, neu() { spur.neu += 1; }, abmelden() { spur.ebeneAbgemeldet += 1; } };
    };
    export const dockKnopf = (id, w) => {
      spur.knopfTipp = w.beiTipp; spur.knopf = new K('button'); spur.knopfName = w.name; spur.knopfId = id; spur.knopfTitel = w.titel;
      return { element: spur.knopf, aktiv: (an) => spur.knopfAktiv.push(an), entfernen() { spur.knopfEntfernt += 1; } };
    };
    export const takt = (n, ms, fn) => { spur.takte[n] = { ms, fn }; return { aendern() {}, abmelden() { delete spur.takte[n]; } }; };
    export const lesen = (k) => { spur.gelesen = k; return spur.speicher; };
    export const speichern = (k, w) => { spur.gespeichert.push([k, w]); };
    export const sichtbar = () => spur.sichtbar;
    export const melden = (text, art) => { spur.meldungen.push([text, art]); };
    export const fensterGruppe = (name, schliessen) => { spur.gruppen[name] = schliessen; return { geoeffnet() { spur.gruppeGeoeffnet.push(name); }, abmelden() { delete spur.gruppen[name]; spur.gruppeAbgemeldet += 1; } }; };
    export const anfrage = async (pfad, wahl) => { spur.anfragen.push({ pfad, wahl }); return spur.antwort ? spur.antwort(pfad, wahl) : { status: 503, json: async () => ({}) }; };
  `,
  );
  const uhren = [];
  globalThis.setTimeout = (fn, ms) => {
    uhren.push({ fn, ms, aus: false });
    return uhren.length;
  };
  globalThis.clearTimeout = (id) => {
    if (uhren[id - 1]) uhren[id - 1].aus = true;
  };
  const jetzt = { ms: 1_700_000_000_000 };
  globalThis.Date.now = () => jetzt.ms;
  const m = await import(pathToFileURL(join(dir, 'klang.js')).href);
  const b = await import(pathToFileURL(join(dir, 'buehne.js')).href);
  const leer = async () => {
    for (let i = 0; i < 8; i += 1) await new Promise((fertig) => setImmediate(fertig));
  };
  const aufraeumen = () => rmSync(dir, { recursive: true, force: true });
  const haken = [];
  const states = {};
  const werkzeug = {
    wandgeraet: () => wahl.wand === true,
    beiMehrInfo: (h) => { haken.push(h); return () => { haken.splice(haken.indexOf(h), 1); }; },
    panel: () => ({
      shadowRoot: {
        // Das offene Raumblatt von NeonPlan: ``fp3d-room-panel`` mit einem Inhalt im eigenen Schatten (nur wenn die Szene es will).
        querySelector: (wahl_) => (wahl_ === 'fp3d-room-panel' && wahl.raumblatt
          ? { shadowRoot: { children: [{ tagName: 'STYLE', getBoundingClientRect: () => ({ left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0 }) }, { tagName: 'DIV', getBoundingClientRect: () => wahl.raumblatt }] } }
          : null),
      },
      hass: { states },
    }),
  };
  const blatt = () => globalThis.document.body.kinder[0] || null;
  const knopf = (text, wurzel = null) => finde(wurzel || globalThis.document.body, (k) => k.tag === 'button' && k.textContent === text);
  const texte = (wurzel = null) => alleTexte(wurzel || blatt() || { kinder: [] });
  return { m, spur: b.spur, uhren, leer, aufraeumen, werkzeug, haken, states, jetzt, blatt, knopf, texte };
}

function finde(k, test) {
  for (const x of k.kinder) {
    if (test(x)) return x;
    const r = finde(x, test);
    if (r) return r;
  }
  return null;
}
function alle(k, test, aus = []) {
  for (const x of k.kinder) {
    if (test(x)) aus.push(x);
    alle(x, test, aus);
  }
  return aus;
}
function alleTexte(k, aus = []) {
  for (const x of k.kinder) {
    if (x.textContent) aus.push(x.textContent);
    alleTexte(x, aus);
  }
  return aus;
}
const klick = (k) => (k.hoerer.click || []).forEach((f) => f({ stopPropagation() {} }));

/** Eine Karte des Hubs, wie die Route sie gibt (erfundene Werte). */
const KARTE = (id, extra = {}) => ({
  id, name: `Box ${id.split('.')[1]}`, raum: 'Küche', spielt: true, pausiert: false, titel: 'Sonntagmorgen', interpret: 'Die Beispielband',
  app: 'Spotify', buchstabe: 'S', farbe: 2, lautstaerke: 35, stumm: false, dauer: 200, stelle: 10, stand: 1_700_000_000,
  kann: { zurueck: true, pause: true, weiter: true, lautstaerke: true, stumm: true, durchsage: true }, mit: [], ...extra,
});

const LAGE = (extra = {}) => ({
  ok: true,
  jetzt: 1_700_000_000,
  darf: { steuern: true, quellen: true, durchsage: true, testmodus: false },
  karten: [KARTE('media_player.kueche'), KARTE('media_player.wohnen', { raum: 'Wohnzimmer', titel: 'SRF 3 Live', buchstabe: 'S', mit: ['media_player.wohnen2'] })],
  gruppen: [{ id: 'media_player.alle', name: 'Ganze Wohnung', spielt: true, mitglieder: ['media_player.kueche', 'media_player.wohnen', 'media_player.wohnen2'], stand: 'gelesen' }],
  boxen: [
    { id: 'media_player.kueche', name: 'Küche Box', raum: 'Küche', gruppe: false, erreichbar: true },
    { id: 'media_player.wohnen', name: 'Wohnzimmer Box', raum: 'Wohnzimmer', gruppe: false, erreichbar: true },
    { id: 'media_player.flur', name: 'Flur Box', raum: 'Flur', gruppe: false, erreichbar: false },
  ],
  sender: ['Radio SRF 3', 'Radio Pilatus'],
  playlists: ['Kochen', 'Sonntag'],
  favoriten: [{ art: 'station', name: 'Radio SRF 3' }],
  ...extra,
});

const ANTWORT = (status, wert) => ({ status, json: async () => wert });

/** Der Hub der Szenen. */
function hub(lage = LAGE(), spielen = () => ANTWORT(200, { ok: true, sandbox: false, testmodus: false }), dienst = () => ANTWORT(200, { ok: true, ausgefuehrt: 1, fehler: [] }), folgen = () => ANTWORT(404, {})) {
  return (pfad, wahl) => {
    if (pfad === 'klang' && !(wahl && wahl.inhalt)) return ANTWORT(200, typeof lage === 'function' ? lage() : lage);
    if (pfad === 'klang/spielen') return spielen(wahl.inhalt);
    if (pfad === 'klang/folgen') return folgen(wahl.inhalt);
    if (pfad === 'dienst') return dienst(wahl.inhalt);
    return ANTWORT(404, {});
  };
}
const pfade = (spur) => spur.anfragen.map((a) => a.pfad);

async function starten(wahl = {}, lage, spielen, dienst, folgen) {
  const a = await mitAttrappe(wahl);
  a.spur.antwort = hub(lage, spielen, dienst, folgen);
  a.m.start(a.werkzeug);
  return a;
}

/** Ein Zustand der Bühne für die Ebene, wie buehne.js ihn gibt (erfundene Lage, zwei Etagen). */
function zustand(a, wahl = {}) {
  const breite = wahl.breite ?? 1000;
  const pins = new Map();
  const geraete = [
    { id: 'media_player.kueche', x: 1, y: 0.5, z: 1, floorId: 'eg', roomId: 'r_kue' },
    { id: 'media_player.wohnen', x: 3, y: 0.5, z: 1, floorId: 'eg', roomId: 'r_wz' },
    { id: 'media_player.wohnen2', x: 3.5, y: 0.5, z: 1.5, floorId: 'eg', roomId: 'r_wz' },
    { id: 'media_player.oben', x: 1, y: 0.5, z: 1, floorId: 'og', roomId: 'r_k' },
  ];
  // Pins: je 100 pt Abstand, 24 pt gross, auf der Höhe 300.
  for (let i = 0; i < (wahl.viele ?? 0); i += 1) geraete.push({ id: `media_player.v${i}`, x: 1 + i * 0.5, y: 0.5, z: 2, floorId: 'eg', roomId: `r_v${i}` });
  // ``pinX``: die linke Kante je Pin (Reihenfolge der Geräte), ``pinOben``: ihre Höhe - für Szenen, in denen die Karten oben anstossen.
  geraete.forEach((d, i) => {
    const links = wahl.pinX ? wahl.pinX[i] ?? 100 + i * 30 : 100 + i * (wahl.pinAbstand ?? 200);
    const oben = wahl.pinOben ?? 300;
    pins.set(d.id, { el: { getBoundingClientRect: () => ({ left: links, top: oben, width: 24, height: 24, right: links + 24, bottom: oben + 24 }) } });
  });
  return {
    buehne: {
      getBoundingClientRect: () => ({ width: breite, height: wahl.hoehe ?? 700, left: 0, top: 0, right: breite, bottom: wahl.hoehe ?? 700 }),
      // Die Etagenleiste von NeonPlan (``nav.fp3d-thumbs``), nur wenn die Szene sie will.
      querySelector: (wahl_) => (wahl_ === 'nav.fp3d-thumbs' && wahl.etagenleiste ? { getBoundingClientRect: () => wahl.etagenleiste } : null),
    },
    breite, hoehe: wahl.hoehe ?? 700, dpr: 1, etage: 'etage' in wahl ? wahl.etage : 'eg', raum: wahl.raum ?? null, ruhig: true,
    basis: () => 0, etageSichtbar: () => true,
    projiziere: (x, y, z) => ({ x: 100 + x * 100, y: 400 - y * 100 + z * 10, vor: true }),
    geraete, viewer: { devicePins: pins },
  };
}

async function oeffneEbene(a, wahl = {}) {
  const z = zustand(a, wahl);
  a.spur.ebenen.klang.zeichnen(z);
  return { z, wurzel: a.spur.wurzeln.klang };
}

/** Der Takt der Abfrage läuft einmal (wie der gemeinsame Taktgeber es täte) und die Antwort ist verarbeitet. */
async function abfragen(a) {
  a.spur.takte.klang.fn();
  await a.leer();
}

const SZENEN = {
  async konstanten() {
    const m = await lade();
    return {
      key: m.SPEICHER_KEY, modi: [...m.MODI], standard: m.STANDARD_MODUS, breitAb: m.BREIT_AB, maxKarten: m.MAX_KARTEN, palette: m.PALETTE.length,
      beruehrt: m.BERUEHRT_MS, offen: m.ABFRAGE_OFFEN_MS, ruhe: m.ABFRAGE_RUHE_MS, karteB: m.KARTE_BREITE, karteH: m.KARTE_HOEHE, luft: m.LUFT,
    };
  },

  async laden_ohne_nebenwirkung() {
    const vorher = { ...gezaehlt };
    const m = await lade();
    return { vorher, nachher: { ...gezaehlt }, exporte: Object.keys(m).sort() };
  },

  async farbe_und_buchstabe() {
    const m = await lade();
    return {
      farben: [0, 1, 7, 8, 9, -1, 1e9].map((i) => m.farbeFuer(i)),
      kaputt: [m.farbeFuer(NaN), m.farbeFuer(undefined), m.farbeFuer('x')],
      alleInPalette: Array.from({ length: 40 }, (_, i) => m.PALETTE.includes(m.farbeFuer(i))).every(Boolean),
      buchstaben: [m.buchstabeFuer('sonntag'), m.buchstabeFuer('  ändern'), m.buchstabeFuer('', 'Küche Box'), m.buchstabeFuer(null, undefined), m.buchstabeFuer('...', '7 Uhr'), m.buchstabeFuer('♪♪'), m.buchstabeFuer(12, 'x')],
    };
  },

  async modus_und_ringart() {
    const m = await lade();
    const t = 1_000_000;
    return {
      lesen: [m.modusLesen('aus'), m.modusLesen('ruhig'), m.modusLesen('bewegt'), m.modusLesen(' bewegt '), m.modusLesen('wild'), m.modusLesen(null), m.modusLesen('')],
      art: {
        aus: m.ringArt('aus', false, t, t),
        ruhig: m.ringArt('ruhig', false, t, t),
        bewegtBeruehrt: m.ringArt('bewegt', false, t - 3000, t),
        bewegtLangeNicht: m.ringArt('bewegt', false, t - 10_000, t),
        bewegtKnappDrunter: m.ringArt('bewegt', false, t - 9_999, t),
        bewegtNieBeruehrt: m.ringArt('bewegt', false, 0, t),
        bewegtReduziert: m.ringArt('bewegt', true, t - 100, t),
        bewegtOhneZeit: m.ringArt('bewegt', false, NaN, t),
        ruhigReduziert: m.ringArt('ruhig', true, t, t),
      },
      breit: [m.istBreit(699), m.istBreit(700), m.istBreit(390), m.istBreit(NaN), m.istBreit(undefined)],
    };
  },

  async stelle() {
    const m = await lade();
    const k = { spielt: true, stelle: 10, dauer: 100 };
    return {
      weiter: m.stelleJetzt(k, 1000, 6000),
      nieUeberDieDauer: m.stelleJetzt(k, 1000, 1000 + 500_000),
      pauseSteht: m.stelleJetzt({ ...k, spielt: false }, 1000, 60_000),
      ohneDauer: m.stelleJetzt({ spielt: true, stelle: 10, dauer: null }, 1000, 6000),
      ohneStelle: m.stelleJetzt({ spielt: true, stelle: null, dauer: 100 }, 1000, 6000),
      dauerNull: m.stelleJetzt({ spielt: true, stelle: 1, dauer: 0 }, 1000, 6000),
      uhrRueckwaerts: m.stelleJetzt(k, 9000, 1000),
      ohneKarte: m.stelleJetzt(null, 0, 0),
      text: [m.zeitText(0), m.zeitText(65), m.zeitText(3599), m.zeitText(-4), m.zeitText(NaN), m.zeitText(59.6)],
    };
  },

  async karten_modell() {
    const m = await lade();
    const karten = [KARTE('media_player.a'), KARTE('media_player.b', { titel: null, interpret: null }), KARTE('media_player.c'), KARTE('media_player.d', { spielt: false, pausiert: true })];
    const live = {
      'media_player.a': { state: 'playing', attributes: { media_title: 'Neuer Titel', media_artist: 'Neue Band', volume_level: 0.5, is_volume_muted: true, app_name: 'TuneIn' } },
      'media_player.b': { state: 'paused', attributes: {} },
      'media_player.c': { state: 'idle', attributes: {} },
      // d fehlt: gilt, was der Hub sagte.
    };
    const r = m.kartenModell(karten, live);
    return {
      ids: r.map((x) => x.id),
      a: { titel: r[0].titel, interpret: r[0].interpret, pegel: r[0].lautstaerke, stumm: r[0].stumm, app: r[0].app, spielt: r[0].spielt },
      b: { spielt: r[1].spielt, pausiert: r[1].pausiert, titel: r[1].titel, buchstabe: r[1].buchstabe },
      d: { spielt: r[2].spielt, pausiert: r[2].pausiert },
      ohneLive: m.kartenModell(karten, null).map((x) => x.id),
      kaputt: [m.kartenModell(null, {}), m.kartenModell([null, { id: 3 }, {}], {}), m.kartenModell([KARTE('media_player.q')], 'x').length],
      mitBleibt: m.kartenModell([KARTE('media_player.q', { mit: ['media_player.r', 7] })], {})[0].mit,
      texte: {
        titel: [m.titelText({ titel: 'T', app: 'A', name: 'N' }), m.titelText({ titel: null, app: 'A', name: 'N' }), m.titelText({ titel: null, app: null, name: 'N' })],
        unter: [m.untertitel({ interpret: 'I', name: 'N', mit: [] }), m.untertitel({ interpret: null, name: 'N', mit: ['x'] }), m.untertitel({ interpret: 'I', name: 'N', mit: ['x', 'y'] })],
        chip: m.chipText({ raum: 'Küche', titel: 'Sonntagmorgen' }),
        chipLang: m.chipText({ raum: 'Wohnzimmer', titel: 'Ein sehr sehr langer Titel, der nie auf eine Karte passt' }),
        hoehe: [m.kartenHoehe(false, false), m.kartenHoehe(true, false), m.kartenHoehe(true, true)],
      },
    };
  },

  async karten_setzen() {
    const m = await lade();
    const B = m.KARTE_BREITE;
    const H = m.KARTE_HOEHE;
    const e = (id, x, y, spielt = true) => ({ id, x, y, spielt });
    // Eine Karte: mittig über dem Pin, LUFT darüber.
    const eine = m.kartenSetzen([e('a', 500, 300)], 1000, 700).platziert[0];
    // Am linken und rechten Rand: in die Bühne geschoben, mit Führungslinie.
    const links = m.kartenSetzen([e('a', 10, 300)], 1000, 700).platziert[0];
    const rechts = m.kartenSetzen([e('a', 995, 300)], 1000, 700).platziert[0];
    // Zwei dicht beieinander: die zweite weicht seitwärts aus, nicht nach oben.
    const zwei = m.kartenSetzen([e('a', 500, 300), e('b', 560, 300)], 1000, 700).platziert;
    // Drei nebeneinander ohne Platz seitwärts (schmale Bühne): erst seitwärts, dann nach oben.
    const eng = m.kartenSetzen([e('a', 150, 300), e('b', 200, 300), e('c', 250, 300)], 560, 700).platziert;
    // Sieben Karten: nur sechs, der Rest zählt.
    const viele = m.kartenSetzen(Array.from({ length: 9 }, (_, i) => e(`k${i}`, 80 + i * 105, 300)), 1000, 700);
    // Eine, die oben nicht mehr hineinpasst.
    const oben = m.kartenSetzen([e('a', 500, 40)], 1000, 700);
    // Spielende zuerst, wenn nicht alle passen.
    const vorrang = m.kartenSetzen([...Array.from({ length: 6 }, (_, i) => e(`p${i}`, 60 + i * 150, 300, false)), e('spielt', 900, 300, true)], 1000, 700);
    // Ein fremder Pin sässe auf der rechten Taste der Karte; der eigene Pin und ein ferner stören nicht.
    const pin = (id, x, y) => ({ id, links: x - 17, oben: y - 17, breite: 34, hoehe: 34 });
    const trifft = (k, h) => k.links < h.links + h.breite && k.links + B > h.links && k.oben < h.oben + h.hoehe && k.oben + k.hoehe > h.oben;
    const hindernis = pin('fremd', 500 + B / 2 - 20, 300 - 8 - H / 2);
    const mitPin = m.kartenSetzen([{ ...e('a', 500, 300), eigene: ['a'] }], 1000, 700, { hindernisse: [hindernis, pin('a', 500, 300), pin('fern', 900, 600)] }).platziert[0];
    const ohnePin = m.kartenSetzen([{ ...e('a', 500, 300), eigene: ['a'] }], 1000, 700, { hindernisse: [pin('a', 500, 300), pin('fern', 900, 600)] }).platziert[0];
    const ueberlappt = (liste) => liste.some((p, i) => liste.some((q, j) => j > i && p.links < q.links + B && q.links < p.links + B && p.oben < q.oben + q.hoehe && q.oben < p.oben + p.hoehe));
    return {
      B, H,
      eine: { links: eine.links, oben: eine.oben, mitte: eine.links + B / 2, fuehrung: eine.fuehrung },
      links: { links: links.links, fuehrung: Boolean(links.fuehrung) },
      rechts: { rechtsRand: rechts.links + B, fuehrung: Boolean(rechts.fuehrung) },
      zwei: { a: [zwei[0].links, zwei[0].oben], b: [zwei[1].links, zwei[1].oben], fuehrungB: Boolean(zwei[1].fuehrung), ueberlappt: ueberlappt(zwei), abstandSeitwaerts: Math.abs(zwei[1].links - zwei[0].links) },
      eng: { oben: eng.map((p) => p.oben), links: eng.map((p) => p.links), ueberlappt: ueberlappt(eng), alleImBild: eng.every((p) => p.links >= 0 && p.links + B <= 560 && p.oben >= 0) },
      viele: { platziert: viele.platziert.length, weitere: viele.weitere, ueberlappt: ueberlappt(viele.platziert) },
      oben: { platziert: oben.platziert.length, weitere: oben.weitere },
      vorrang: { hatSpielende: vorrang.platziert.some((p) => p.id === 'spielt'), weitere: vorrang.weitere },
      kaputt: [m.kartenSetzen([], 1000, 700), m.kartenSetzen([{ id: 'x', x: NaN, y: 3 }], 1000, 700), m.kartenSetzen(null || [], 0, 0)],
      aufgeklappt: m.kartenSetzen([{ id: 'a', x: 500, y: 300, spielt: true, hoehe: 150 }], 1000, 700).platziert[0].oben,
      pins: { trifftFremden: trifft(mitPin, hindernis), verschoben: mitPin.links !== eine.links, fuehrung: Boolean(mitPin.fuehrung), eigenerStoertNicht: ohnePin.links === eine.links && ohnePin.oben === eine.oben },
    };
  },

  async baum() {
    const m = await lade();
    const p = (id, x, z) => ({ id, x, z });
    const fuenf = [p('a', 0, 0), p('b', 1, 0), p('c', 2, 0), p('d', 3, 0), p('e', 4, 0)];
    const kante = (liste) => liste.map(([x, y]) => [x, y].sort().join('-')).sort();
    const orte = { a: { x: 0, z: 0 }, b: { x: 1, z: 0 }, c: { x: 5, z: 5 } };
    const g = (extra = {}) => ({ spielt: true, stand: 'gelesen', mitglieder: ['a', 'b', 'c'], ...extra });
    return {
      fuenf: kante(m.baumKanten(fuenf)),
      anzahl: [m.baumKanten([p('a', 0, 0), p('b', 1, 1)]).length, m.baumKanten([p('a', 0, 0)]).length, m.baumKanten([]).length, m.baumKanten(null).length],
      kaputt: m.baumKanten([p('a', NaN, 0), p('b', 1, 1), null]).length,
      zusammenhaengend: (() => {
        const punkte = Array.from({ length: 12 }, (_, i) => p(`n${i}`, (i * 7) % 5, (i * 3) % 4));
        const k = m.baumKanten(punkte);
        const gesehen = new Set([k[0][0]]);
        let weiter = true;
        while (weiter) { weiter = false; for (const [x, y] of k) { if (gesehen.has(x) !== gesehen.has(y)) { gesehen.add(x); gesehen.add(y); weiter = true; } } }
        return { kanten: k.length, erreicht: gesehen.size };
      })(),
      gruppe: {
        spielt: kante(m.gruppenKanten(g(), orte)),
        still: m.gruppenKanten(g({ spielt: false }), orte),
        ungelesen: m.gruppenKanten(g({ stand: 'unbekannt' }), orte),
        nurEiner: m.gruppenKanten(g({ mitglieder: ['a', 'x', 'y'] }), orte),
        ohneListe: m.gruppenKanten({ spielt: true, stand: 'gelesen' }, orte),
        ohneGruppe: m.gruppenKanten(null, orte),
        fehlendesMitgliedFehltAuch: kante(m.gruppenKanten(g({ mitglieder: ['a', 'b', 'q'] }), orte)),
      },
    };
  },

  async blatt_rechnungen() {
    const m = await lade();
    const boxen = [
      { id: 'a', erreichbar: true, gruppe: false }, { id: 'b', erreichbar: true, gruppe: false }, { id: 'g', erreichbar: true, gruppe: true }, { id: 'z', erreichbar: false, gruppe: false },
    ];
    const geraete = { a: 'r1', b: 'r2', g: 'r2', z: 'r2' };
    return {
      vorwahl: {
        bisher: m.boxVorwaehlen(boxen, 'b', 'r1', geraete, []),
        bisherWeg: m.boxVorwaehlen(boxen, 'q', 'r1', geraete, []),
        imRaum: m.boxVorwaehlen(boxen, null, 'r2', geraete, []),
        keinRaumSpielend: m.boxVorwaehlen(boxen, null, null, geraete, ['b']),
        nurErste: m.boxVorwaehlen(boxen, null, null, geraete, []),
        unerreichbarNie: m.boxVorwaehlen([boxen[3]], 'z', null, geraete, []),
        keine: m.boxVorwaehlen([], null, null, {}, []),
        kaputt: m.boxVorwaehlen(null, null, null, null, null),
      },
      anbieten: [
        m.quellenAnbieten(LAGE()), m.quellenAnbieten(LAGE({ darf: { steuern: true, quellen: false } })), m.quellenAnbieten(LAGE({ boxen: [] })), m.quellenAnbieten(null),
        m.quellenAnbieten({ darf: { quellen: 'ja' }, boxen: [{}] }),
      ],
      lage: { auf: m.blattLage(60, 700, 820), niedrig: m.blattLage(60, 300, 400), ohneDock: m.blattLage(60, 0, 820), dockUeberChips: m.blattLage(100, 80, 600) },
      meldung: {
        ok: m.startMeldung(200, { ok: true, sandbox: false }, 'Radio SRF 3'),
        test: m.startMeldung(200, { ok: true, sandbox: true }, 'Radio SRF 3'),
        kind: m.startMeldung(403, { detail: 'Sender und Playlists starten die Erwachsenen im Haus.' }, 'x'),
        ohneSatz: m.startMeldung(409, {}, 'x'),
        keinKoerper: m.startMeldung(500, null, 'x'),
        keinText: m.startMeldung(409, { detail: { a: 1 } }, 'x'),
      },
    };
  },

  // ── Verhalten ────────────────────────────────────────────────────────

  async start_ohne_anfrage() {
    const a = await starten();
    const r = {
      ebenen: Object.keys(a.spur.ebenen), knopf: [a.spur.knopfName, a.spur.knopfId, a.spur.knopfTitel], takte: Object.keys(a.spur.takte).sort(),
      anfragen: a.spur.anfragen.length, haken: a.haken.length, gelesen: a.spur.gelesen, fenster: Object.keys(a.spur.gruppen),
      taktMs: [a.spur.takte.klang.ms(), a.spur.takte['klang-live'].ms], schicht: a.spur.ebenen.klang.schicht ?? 'vor',
    };
    // Mit offener Karte fragt der Takt häufiger.
    a.spur.antwort = hub();
    a.spur.takte.klang.fn();
    await a.leer();
    await oeffneEbene(a);
    a.haken[0]('media_player.kueche');
    r.taktOffen = a.spur.takte.klang.ms();
    r.nachTakt = pfade(a.spur);
    a.aufraeumen();
    return r;
  },

  async karten_breit() {
    const a = await starten();
    await abfragen(a);
    const { wurzel } = await oeffneEbene(a);
    const svg = wurzel.kinder[0];
    const kartenKn = wurzel.kinder[1];
    const leiste = wurzel.kinder[2];
    const karten = kartenKn.kinder.filter((k) => k.attr['data-hp-karte']);
    const r = {
      karten: karten.map((k) => k.attr['data-hp-karte']),
      leiste: leiste.kinder.length,
      pos: karten.map((k) => [k.style.left, k.style.top]),
      // Die Kachel mit dem Buchstaben, kein Bild.
      tags: [...new Set(a.spur.tags)].sort(),
      texte: a.texte(kartenKn),
      knopfAnzahl: alle(kartenKn, (k) => k.tag === 'button').length,
      ringe: alle(svg, (k) => k.attr['data-hp-klang-ring']).map((k) => k.attr['data-hp-klang-ring']).sort(),
      linien: alle(svg, (k) => k.tag === 'line' && k.attr['stroke-dasharray']).length,
      // Die Farbe rechnet die Seite aus dem Titel (FNV-1a): «Sonntagmorgen» 5, «SRF 3 Live» 7 - der Index des Hubs (2) zählt nicht.
      kachelFarben: ['#3cc1c8', '#9aa8bd', '#5b8def'].map((f) => alle(kartenKn, (k) => (k.style.cssText || '').includes(f)).length),
    };
    a.aufraeumen();
    return r;
  },

  async karten_schmal() {
    const a = await starten();
    await abfragen(a);
    const { wurzel } = await oeffneEbene(a, { breite: 390 });
    const r = {
      karten: wurzel.kinder[1].kinder.length,
      chips: wurzel.kinder[2].kinder.map((k) => k.attr['data-hp-klang-chip'] || 'mehr'),
      chipTexte: a.texte(wurzel.kinder[2]),
      ringe: alle(wurzel.kinder[0], (k) => k.attr['data-hp-klang-ring']).length,
      imRaumZuerst: (() => {
        const l = [{ id: 'a', mit: [] }, { id: 'b', mit: ['c'] }, { id: 'd', mit: [] }];
        const g = { c: 'r1', d: 'r2' };
        return [a.m.imRaumZuerst(l, 'r1', g).map((x) => x.id), a.m.imRaumZuerst(l, 'r2', g).map((x) => x.id), a.m.imRaumZuerst(l, null, g).map((x) => x.id), a.m.imRaumZuerst(l, 'r1', null).map((x) => x.id), a.m.imRaumZuerst(null, 'r1', g)];
      })(),
      leistenChips: [a.m.leistenChips(390), a.m.leistenChips(471), a.m.leistenChips(472), a.m.leistenChips(699), a.m.leistenChips(NaN), a.m.LEISTE_RECHTS],
    };
    const breiter = await starten();
    await abfragen(breiter);
    r.chips600 = (await oeffneEbene(breiter, { breite: 600 })).wurzel.kinder[2].kinder.map((k) => k.attr['data-hp-klang-chip'] || 'mehr');
    breiter.aufraeumen();
    // Ein Tipp auf einen Chip öffnet das Blatt, vorgewählt die Box.
    klick(wurzel.kinder[2].kinder[0]);
    await a.leer();
    r.blattOffen = Boolean(a.blatt());
    a.aufraeumen();
    return r;
  },

  async nichts_zu_zeigen() {
    const a = await starten({ speicher: 'aus' });
    await abfragen(a);
    const aus = await oeffneEbene(a);
    const imAus = { karten: aus.wurzel.kinder[1].kinder.length, ringe: alle(aus.wurzel.kinder[0], (k) => k.attr['data-hp-klang-ring']).length };
    const b = await starten();
    await abfragen(b);
    const alleEtagen = await oeffneEbene(b, { etage: null });
    const imAlle = { karten: alleEtagen.wurzel.kinder[1].kinder.length, ringe: alle(alleEtagen.wurzel.kinder[0], (k) => k.attr['data-hp-klang-ring']).length };
    const c = await starten();
    const ohneDaten = await oeffneEbene(c);
    const imLeer = { karten: ohneDaten.wurzel.kinder[1].kinder.length };
    // Die Obergeschoss-Box steht nicht auf dem Bild der Erdgeschoss-Etage.
    const d = await starten({}, LAGE({ karten: [KARTE('media_player.oben')], gruppen: [] }));
    await abfragen(d);
    const og = await oeffneEbene(d);
    const imOg = { karten: og.wurzel.kinder[1].kinder.length };
    for (const x of [a, b, c, d]) x.aufraeumen();
    return { aus: imAus, alleEtagen: imAlle, ohneDaten: imLeer, andereEtage: imOg };
  },

  async knoepfe_nur_ueber_die_dienstroute() {
    const a = await starten();
    await abfragen(a);
    const { wurzel } = await oeffneEbene(a);
    const karte = wurzel.kinder[1].kinder.find((k) => k.attr['data-hp-karte'] === 'media_player.kueche');
    const tippe = async (aria) => {
      const b = finde(karte, (k) => k.attr['aria-label'] === aria);
      if (b) klick(b);
      await a.leer();
      return Boolean(b);
    };
    const gefunden = [await tippe('Zurück'), await tippe('Pause'), await tippe('Nächster Titel')];
    const dienste = a.spur.anfragen.filter((x) => x.pfad === 'dienst').map((x) => x.wahl.inhalt);
    const r = {
      gefunden,
      dienste,
      pfade: [...new Set(pfade(a.spur))].sort(),
      fehlerMeldungen: a.spur.meldungen.length,
    };
    a.aufraeumen();
    return r;
  },

  async regler_und_stumm() {
    const a = await starten();
    await abfragen(a);
    let { wurzel } = await oeffneEbene(a);
    // Aufklappen durch Tipp auf die Karte.
    const karte = () => wurzel.kinder[1].kinder.find((k) => k.attr['data-hp-karte'] === 'media_player.kueche');
    const zu = karte().kinder.length;
    klick(karte());
    ({ wurzel } = await oeffneEbene(a));
    const auf = karte();
    const regler = finde(auf, (k) => k.tag === 'input');
    regler.value = '42';
    (regler.hoerer.input || []).forEach((f) => f());
    // Während des Ziehens wird die Karte nicht neu gebaut.
    await oeffneEbene(a);
    const gleich = finde(karte(), (k) => k.tag === 'input') === regler;
    let reglerKlickGestoppt = false;
    (regler.hoerer.click || []).forEach((f) => f({ stopPropagation() { reglerKlickGestoppt = true; } }));
    (regler.hoerer.change || []).forEach((f) => f());
    await a.leer();
    const stumm = finde(karte(), (k) => k.attr['aria-label'] === 'Stumm');
    klick(stumm);
    await a.leer();
    const r = {
      zuKinder: zu, offenReglerDa: Boolean(regler), balken: Boolean(finde(auf, (k) => k.attr['data-hp-klang-balken'])), reglerBleibt: gleich, reglerKlickGestoppt,
      dienste: a.spur.anfragen.filter((x) => x.pfad === 'dienst').map((x) => x.wahl.inhalt),
      durchsageKnopf: Boolean(finde(auf, (k) => k.textContent === 'Durchsage hierher')),
    };
    klick(finde(auf, (k) => k.textContent === 'Durchsage hierher'));
    r.ereignis = a.spur.ereignisse.map((e) => [e.type, e.detail]);
    a.aufraeumen();
    return r;
  },

  async ohne_steuerrecht_keine_knoepfe() {
    const a = await starten({}, LAGE({ darf: { steuern: false, quellen: false, durchsage: false, testmodus: false }, boxen: [], sender: [], playlists: [], favoriten: [], hinweis: 'Sender und Playlists starten die Erwachsenen im Haus.' }));
    await abfragen(a);
    const { wurzel } = await oeffneEbene(a);
    const knoepfe = alle(wurzel.kinder[1], (k) => k.tag === 'button').length;
    a.spur.knopfTipp();
    await a.leer();
    const texte = a.texte();
    const r = { knoepfe, blattKnoepfe: alle(a.blatt(), (k) => k.tag === 'button').map((k) => k.textContent), hinweis: texte.includes('Sender und Playlists starten die Erwachsenen im Haus.'), sender: texte.includes('Sender'), wo: texte.includes('Wo soll es spielen?') };
    a.aufraeumen();
    return r;
  },

  async blatt_startet_genau_einmal_auf_der_gewaehlten_box() {
    let spielen = 0;
    const a = await starten({}, LAGE(), (inhalt) => { spielen += 1; return ANTWORT(200, { ok: true, sandbox: false, testmodus: false }); });
    await oeffneEbene(a, { raum: 'r_wz' });
    a.spur.knopfTipp();
    await a.leer();
    const vorher = alleTexte(a.blatt());
    // Vorgewählt ist die Box im gewählten Zimmer (Wohnzimmer), nicht die erste.
    const gewaehltVorher = a.m.diagnose().gewaehlteBox;
    klick(a.knopf('Flur Box'));
    const flurGewaehlt = a.m.diagnose().gewaehlteBox;
    klick(a.knopf('Küche Box'));
    const chip = a.knopf('Radio Pilatus');
    klick(chip);
    klick(chip); // Doppeltipp, noch bevor die Antwort da ist
    await a.leer();
    const posts = a.spur.anfragen.filter((x) => x.pfad === 'klang/spielen');
    const r = {
      gewaehltVorher, flurGewaehlt, spielen, posts: posts.map((p) => p.wahl.inhalt),
      sektionen: ['Jetzt läuft', 'Wo soll es spielen?', 'Favoriten', 'Sender', 'Playlists', 'Gruppen', 'Karten und Ringe im Haus'].filter((t) => vorher.includes(t)),
      meldung: a.texte().filter((t) => t.includes('wird gestartet')),
      gruppeZeile: vorher.filter((t) => t.includes('Ganze Wohnung')),
      unerreichbarAus: a.knopf('Flur Box').disabled,
    };
    a.aufraeumen();
    return r;
  },

  async blatt_hat_durchsage_hierher_fuer_das_telefon() {
    // Auf dem Telefon ist das Dock weg, sobald ein Zimmer offen ist; das Blatt kommt über die Leiste.
    const a = await starten({}, LAGE());
    a.spur.knopfTipp();
    await a.leer();
    const knoepfe = alle(a.blatt(), (k) => k.tag === 'button' && k.textContent === 'Durchsage hierher');
    const offenVorher = Boolean(a.blatt());
    klick(knoepfe[0]);
    const r = {
      anzahl: knoepfe.length, offenVorher, blattDanach: Boolean(a.blatt()),
      ereignis: a.spur.ereignisse.map((e) => [e.type, e.detail]),
    };
    const b = await starten({}, LAGE({ darf: { steuern: false, quellen: false, durchsage: false, testmodus: false }, boxen: [], sender: [], playlists: [], favoriten: [] }));
    b.spur.knopfTipp();
    await b.leer();
    r.ohneRecht = alle(b.blatt(), (k) => k.tag === 'button' && k.textContent === 'Durchsage hierher').length;
    a.aufraeumen();
    b.aufraeumen();
    return r;
  },

  async testmodus_und_absage_im_blatt() {
    const a = await starten({}, LAGE(), () => ANTWORT(200, { ok: true, sandbox: true, testmodus: true }));
    a.spur.knopfTipp();
    await a.leer();
    klick(a.knopf('Radio SRF 3'));
    await a.leer();
    const test = a.texte().filter((t) => t.includes('Testmodus'));
    const b = await starten({}, LAGE(), () => ANTWORT(403, { detail: 'Sender und Playlists starten die Erwachsenen im Haus.' }));
    b.spur.knopfTipp();
    await b.leer();
    klick(b.knopf('Kochen'));
    await b.leer();
    const absage = b.texte().filter((t) => t.includes('Erwachsenen'));
    const c = await starten({}, LAGE(), () => ANTWORT(409, { ok: false, detail: 'Eben schon gestartet.' }));
    c.spur.knopfTipp();
    await c.leer();
    klick(c.knopf('Sonntag'));
    await c.leer();
    const doppelt = c.texte().filter((t) => t.includes('Eben schon'));
    for (const x of [a, b, c]) x.aufraeumen();
    return { test, absage, doppelt };
  },

  async mehr_info_haken() {
    const a = await starten();
    await abfragen(a);
    const breit = await oeffneEbene(a);
    const r = { fremd: a.haken[0]('light.irgendwo'), keineKarte: a.haken[0]('media_player.flur'), keinText: a.haken[0](null) };
    r.karte = a.haken[0]('media_player.kueche');
    r.mitBox = a.haken[0]('media_player.wohnen2');
    r.offen = a.m.diagnose().offeneKarte;
    r.blattNochZu = a.m.diagnose().blattOffen;
    // Schmal: Das Blatt öffnet sich, keine Karte.
    const b = await starten({ breite: 390 });
    await abfragen(b);
    await oeffneEbene(b, { breite: 390 });
    r.schmal = b.haken[0]('media_player.kueche');
    r.schmalBlatt = b.m.diagnose().blattOffen;
    // Bei «aus» nimmt es keiner an.
    // Die Daten müssen da sein, sonst verneint der Haken schon deshalb: Das Blatt holt sie auch im Modus «aus».
    const c = await starten({ speicher: 'aus' });
    c.spur.knopfTipp();
    await c.leer();
    c.spur.knopfTipp();
    await c.leer();
    r.ausHatDaten = c.m.diagnose().hatDaten;
    r.ausBlattZuVorher = !c.m.diagnose().blattOffen;
    r.aus = c.haken[0]('media_player.kueche');
    r.ausBlatt = c.m.diagnose().blattOffen;
    for (const x of [a, b, c]) x.aufraeumen();
    void breit;
    return r;
  },

  async live_aus_dem_zustand() {
    const a = await starten();
    await abfragen(a);
    a.states['media_player.kueche'] = { state: 'playing', attributes: { media_title: 'Live-Titel', media_artist: 'Live-Band', volume_level: 0.8 } };
    a.states['media_player.wohnen'] = { state: 'idle', attributes: {} };
    const vorher = a.spur.neu;
    a.spur.takte['klang-live'].fn();
    await a.leer();
    const { wurzel } = await oeffneEbene(a);
    const karten = wurzel.kinder[1].kinder.filter((k) => k.attr['data-hp-karte']);
    const r = {
      neuGezeichnet: a.spur.neu > vorher,
      karten: karten.map((k) => k.attr['data-hp-karte']),
      titel: a.texte(karten[0]),
      ohneAnfrage: pfade(a.spur).filter((p) => p !== 'klang').length,
    };
    // Eine neue spielende Box ohne Karte löst höchstens eine Nachfrage aus.
    const anfragenVorher = pfade(a.spur).length;
    a.states['media_player.neu'] = { state: 'playing', attributes: {} };
    a.jetzt.ms += 60_000;
    a.spur.takte['klang-live'].fn();
    a.spur.takte['klang-live'].fn();
    await a.leer();
    r.nachfragen = pfade(a.spur).length - anfragenVorher;
    a.aufraeumen();
    return r;
  },

  async ringe_still_und_bewegt() {
    const ring = (a, wurzel) => alle(wurzel.kinder[0], (k) => k.attr['data-hp-klang-ring']);
    const anim = (liste) => liste.reduce((n, g) => n + g.kinder.reduce((s, p) => s + p.animationen.filter((x) => !x.abgebrochen).length, 0), 0);
    // Standard «ruhig»: still, auch nach Berührung.
    const a = await starten();
    await abfragen(a);
    const { wurzel } = await oeffneEbene(a);
    a.spur.fenster.filter((h) => h.an && h.art === 'pointerdown').forEach((h) => h.fn());
    const ruhig = { ringe: ring(a, wurzel).length, anim: anim(ring(a, wurzel)), art: a.m.diagnose().ringArt };
    // «bewegt», aber nie berührt: still.
    const b = await starten({ speicher: 'bewegt' });
    await abfragen(b);
    const eb = await oeffneEbene(b);
    const nieBeruehrt = { anim: anim(ring(b, eb.wurzel)), art: b.m.diagnose().ringArt };
    // Berührt: bewegt (zwei je Ring), nach zehn Sekunden Ruhe wieder still.
    b.jetzt.ms += 1000;
    b.spur.fenster.filter((h) => h.an && h.art === 'pointermove').forEach((h) => h.fn());
    const beruehrt = { anim: anim(ring(b, eb.wurzel)), art: b.m.diagnose().ringArt };
    b.jetzt.ms += 10_500;
    const uhr = b.uhren.filter((u) => !u.aus && u.ms > 9000).pop();
    if (uhr) uhr.fn();
    const spaeter = { anim: anim(ring(b, eb.wurzel)), art: b.m.diagnose().ringArt };
    // «Bewegung reduzieren»: nie bewegt.
    const c = await starten({ speicher: 'bewegt', reduziert: true });
    await abfragen(c);
    const ec = await oeffneEbene(c);
    c.spur.fenster.filter((h) => h.an && h.art === 'pointerdown').forEach((h) => h.fn());
    const reduziert = { anim: anim(ring(c, ec.wurzel)), art: c.m.diagnose().ringArt };
    for (const x of [a, b, c]) x.aufraeumen();
    return { ruhig, nieBeruehrt, beruehrt, spaeter, reduziert };
  },

  async einstellung_wird_je_geraet_gemerkt() {
    const a = await starten({ speicher: 'wild' });
    const gelesen = a.m.diagnose().modus;
    a.spur.knopfTipp();
    await a.leer();
    klick(a.knopf('Bewegt'));
    const r = { gelesenKey: a.spur.gelesen, gelesen, gespeichert: a.spur.gespeichert, modus: a.m.diagnose().modus };
    klick(a.knopf('Aus'));
    r.nachAus = a.spur.gespeichert.map((g) => g[1]);
    a.aufraeumen();
    return r;
  },

  async ruhen_weiter_ende() {
    const a = await starten();
    await abfragen(a);
    await oeffneEbene(a);
    a.spur.knopfTipp();
    await a.leer();
    const offen = Boolean(a.blatt());
    a.m.ruhen();
    const nachRuhen = { blatt: Boolean(a.blatt()), daten: a.m.diagnose().hatDaten, anfragenVorher: a.spur.anfragen.length };
    a.spur.takte.klang.fn();
    a.spur.knopfTipp();
    await a.leer();
    nachRuhen.neueAnfragen = a.spur.anfragen.length - nachRuhen.anfragenVorher;
    nachRuhen.blattNeu = Boolean(a.blatt());
    nachRuhen.hoererAn = a.spur.fenster.filter((h) => h.an && ['pointerdown', 'pointermove', 'wheel', 'touchstart'].includes(h.art)).length;
    a.m.weiter();
    const weiter = a.spur.fenster.filter((h) => h.an && ['pointerdown', 'pointermove', 'wheel', 'touchstart'].includes(h.art)).length;
    a.m.ende();
    const ende = { ebene: a.spur.ebeneAbgemeldet, knopf: a.spur.knopfEntfernt, takte: Object.keys(a.spur.takte), gruppen: Object.keys(a.spur.gruppen), haken: a.haken.length };
    a.aufraeumen();
    return { offen, nachRuhen, weiter, ende };
  },

  async nach_dem_aufraeumen_baut_die_ebene_sich_neu() {
    const a = await starten();
    await abfragen(a);
    const { wurzel } = await oeffneEbene(a);
    const vorher = wurzel.kinder[1].kinder.length;
    // Die Hilfe räumt auf (Probe) und zeichnet danach wieder.
    a.spur.ebenen.klang.aufraeumen('probe');
    wurzel.replaceChildren();
    const { wurzel: w2 } = await oeffneEbene(a);
    const nachher = w2.kinder[1].kinder.length;
    // Dieselbe Wurzel an einer neuen Bühne: ``gehaengt`` legt nichts neu an.
    a.spur.ebenen.klang.gehaengt(w2);
    const doppelt = w2.kinder[1].kinder.length;
    await oeffneEbene(a);
    const wieder = w2.kinder[1].kinder.length;
    a.aufraeumen();
    return { vorher, nachher, doppelt, wieder, svgs: w2.kinder.filter((k) => k.tag === 'svg').length };
  },

  async nie_ein_bild_nie_eine_adresse() {
    const lage = LAGE();
    // Selbst wenn der Hub je ein Bildfeld schickte: Die Seite hat keine Stelle dafür.
    lage.karten[0].image = 'https://cdn.example/x.jpg';
    lage.karten[0].cover = 'abc';
    const a = await starten({}, lage);
    await abfragen(a);
    await oeffneEbene(a);
    a.spur.knopfTipp();
    await a.leer();
    const r = {
      tags: [...new Set(a.spur.tags)].sort(),
      attribute: [],
      pfade: [...new Set(pfade(a.spur))].sort(),
      stile: false,
    };
    a.aufraeumen();
    return r;
  },

  // ── Nachbesserung nach der ersten Prüfung ──────────────────────────

  async farbindex_wie_der_hub() {
    const m = await lade();
    // Zeichen, die Python (\x1f, \x85) und JavaScript (\ufeff) je allein als Leerraum sehen, und die, die beide so sehen.
    const TRENNER = ['a\x1fb', 'a\x85b', 'a\ufeffb', 'a\u00a0b', 'a\u3000b', 'a\u2028b', 'a\u200bb', 'a\x0bb', 'a\x1cb'];
    const texte = ['Sonntagmorgen', 'SRF 3 Live', 'Küche Box', '  Gute   Nacht ', 'ÄÖÜ', 'Straße', 'Radio Pilatus', 'Ünderstand', '', '   ', 'x', 'Ωmega ΣΑΣ', ...TRENNER];
    return {
      farben: texte.map((t) => m.farbindexFuer(t)),
      ersterBrauchbarer: [m.farbindexFuer(null, 'Küche Box'), m.farbindexFuer('', '  ', 'x'), m.farbindexFuer(null, undefined), m.farbindexFuer(12, 'x')],
      buchstaben: [m.buchstabeFuer('ßtrasse'), m.buchstabeFuer('ǆ'), m.buchstabeFuer('élan')],
      laenge: [m.buchstabeFuer('ßtrasse').length, Array.from(m.buchstabeFuer('ßtrasse')).length],
    };
  },

  async titelwechsel_aendert_buchstabe_und_farbe() {
    const m = await lade();
    const karten = [KARTE('media_player.a', { titel: 'Sonntagmorgen', buchstabe: 'S', farbe: 5 })];
    const live = { 'media_player.a': { state: 'playing', attributes: { media_title: 'Zugfahrt' } } };
    const neu = m.kartenModell(karten, live)[0];
    const alt = m.kartenModell(karten, null)[0];
    return {
      neu: [neu.buchstabe, neu.farbe, m.farbindexFuer('Zugfahrt')],
      alt: [alt.buchstabe, alt.farbe],
      ohneTitelNimmtDieBox: m.kartenModell([KARTE('media_player.b', { titel: null, name: 'Küche Box' })], { 'media_player.b': { state: 'playing', attributes: { media_title: '' } } })[0].buchstabe,
    };
  },

  async durchsage_nur_wo_erlaubt() {
    const kuehle = (darf, kann) => LAGE({ darf: { steuern: true, quellen: true, testmodus: false, ...darf }, karten: [KARTE('media_player.kueche', { kann: { zurueck: true, pause: true, weiter: true, lautstaerke: true, stumm: true, ...kann } })], gruppen: [] });
    const durch = async (lage) => {
      const a = await starten({}, lage);
      await abfragen(a);
      const { wurzel } = await oeffneEbene(a);
      const karte = () => wurzel.kinder[1].kinder.find((k) => k.attr['data-hp-karte'] === 'media_player.kueche');
      klick(karte());
      await oeffneEbene(a);
      const inKarte = alle(karte(), (k) => k.tag === 'button' && k.textContent === 'Durchsage hierher').length;
      a.spur.knopfTipp();
      await a.leer();
      const imBlatt = alle(a.blatt(), (k) => k.tag === 'button' && k.textContent === 'Durchsage hierher').length;
      a.aufraeumen();
      return [inKarte, imBlatt];
    };
    const m = await lade();
    return {
      erlaubt: await durch(kuehle({ durchsage: true }, { durchsage: true })),
      kindOhneErlaubnis: await durch(kuehle({ durchsage: false }, { durchsage: true })),
      boxOhnePlayUrl: await durch(kuehle({ durchsage: true }, { durchsage: false })),
      feldFehlt: await durch(kuehle({}, {})),
      rein: [
        m.durchsageAnbieten({ darf: { durchsage: true } }, { raum: 'Küche', kann: { durchsage: true } }),
        m.durchsageAnbieten({ darf: { durchsage: true } }, { raum: null, kann: { durchsage: true } }),
        m.durchsageAnbieten({ darf: { durchsage: 'ja' } }, { raum: 'Küche', kann: { durchsage: true } }),
        m.durchsageAnbieten({ darf: { durchsage: true } }, { raum: 'Küche', kann: { durchsage: 1 } }),
        m.durchsageAnbieten(null, null),
      ],
    };
  },

  async karten_weichen_der_oberflaeche() {
    // NeonPlans Etagenleiste links (12 bis 100) und das offene Raumblatt rechts (820 bis 1170): Darunter lägen die Tasten.
    const leiste = { left: 12, top: 150, right: 100, bottom: 550, width: 88, height: 400 };
    const blatt = { left: 820, top: 58, right: 1170, bottom: 640, width: 350, height: 582 };
    const lage = LAGE({ karten: [KARTE('media_player.kueche'), KARTE('media_player.wohnen', { raum: 'Wohnzimmer' })], gruppen: [] });
    const messen = async (wahl, zustandWahl) => {
      const a = await starten(wahl, lage);
      await abfragen(a);
      const { wurzel } = await oeffneEbene(a, { breite: 1180, ...zustandWahl });
      const karten = wurzel.kinder[1].kinder.filter((k) => k.attr['data-hp-karte']).map((k) => ({ id: k.attr['data-hp-karte'], links: parseFloat(k.style.left), oben: parseFloat(k.style.top), hoehe: parseFloat(k.style.height) }));
      a.aufraeumen();
      return karten;
    };
    const trifft = (k, r) => k.links < r.left + r.width && k.links + 256 > r.left && k.oben < r.top + r.height && k.oben + k.hoehe > r.top;
    const ohne = await messen({}, {});
    const mit = await messen({ raumblatt: blatt }, { etagenleiste: leiste });
    return {
      ohneOberflaeche: ohne.map((k) => [k.links, k.oben]),
      treffer: { leiste: mit.filter((k) => trifft(k, leiste)).length, blatt: mit.filter((k) => trifft(k, blatt)).length },
      ohneTrifftLeiste: ohne.filter((k) => trifft(k, leiste)).length,
      anzahl: mit.length,
      karten: mit,
    };
  },

  async weitere_steht_neben_dem_rundgang_und_oeffnet_das_blatt() {
    const karten = Array.from({ length: 9 }, (_, i) => KARTE(`media_player.v${i}`, { name: `Box v${i}`, raum: `Raum ${i}`, titel: `Titel ${i}` }));
    const a = await starten({}, LAGE({ karten, gruppen: [] }));
    await abfragen(a);
    const { wurzel } = await oeffneEbene(a, { breite: 1180, viele: 9, pinAbstand: 100 });
    const knoepfe = alle(wurzel.kinder[1], (k) => k.attr['data-hp-klang-weitere']);
    const r = {
      karten: wurzel.kinder[1].kinder.filter((k) => k.attr['data-hp-karte']).length,
      weitere: knoepfe.map((k) => k.attr['data-hp-klang-weitere']),
      stil: knoepfe.map((k) => k.style.cssText),
      leisteRechts: a.m.LEISTE_RECHTS,
    };
    // Keine Karte liegt unter dem Knopf.
    const kn = knoepfe[0];
    const links = 1180 - a.m.LEISTE_RECHTS - 150;
    r.kartenUnterKnopf = wurzel.kinder[1].kinder.filter((k) => k.attr['data-hp-karte']).filter((k) => parseFloat(k.style.left) < 1180 - a.m.LEISTE_RECHTS && parseFloat(k.style.left) + 256 > links && parseFloat(k.style.top) < 46).length;
    // Jede Zeichnung schreibt den einen Knopf fort - sie hängt keinen weiteren an (gemessen: 19 übereinander).
    const vorher = kn;
    await oeffneEbene(a, { breite: 1180, viele: 9, pinAbstand: 100 });
    await oeffneEbene(a, { breite: 1180, viele: 9, pinAbstand: 100 });
    await oeffneEbene(a, { breite: 1180, viele: 9, pinAbstand: 100 });
    const nachher = alle(wurzel.kinder[1], (k) => k.attr['data-hp-klang-weitere']);
    r.knoepfeNachDreiZeichnungen = nachher.length;
    r.derselbeKnopf = nachher[0] === vorher;
    klick(kn);
    await a.leer();
    r.blattOffen = Boolean(a.blatt());
    a.aufraeumen();
    return r;
  },

  async offene_karte_hat_vorrang_und_ohne_platz_oeffnet_das_blatt() {
    const m = await lade();
    // Rein: Sieben Karten, aber nur sechs haben Platz; die siebte (ganz rechts) ist die aufgeklappte und bleibt.
    const e = (id, x, vorrang = false) => ({ id, x, y: 300, spielt: true, vorrang });
    const liste = [...Array.from({ length: 6 }, (_, i) => e(`k${i}`, 60 + i * 150)), e('offen', 990, true)];
    const rein = m.kartenSetzen(liste, 1100, 700);
    const ohneVorrang = m.kartenSetzen(liste.map((x) => ({ ...x, vorrang: false })), 1100, 700);
    const r = {
      rein: { ids: rein.platziert.map((p) => p.id).sort(), weitere: rein.weitere, hatOffene: rein.platziert.some((p) => p.id === 'offen') },
      ohneVorrangHatOffene: ohneVorrang.platziert.some((p) => p.id === 'offen'),
    };
    // Gezeichnet: neun Boxen, sechs Karten, drei hinter «+ 3 weitere». Das Mehr-Info der Oberfläche auf dem Pin der
    // neunten klappt deren Karte auf - sie steht dann da, und es bleiben sechs.
    const karten = Array.from({ length: 9 }, (_, i) => KARTE(`media_player.v${i}`, { name: `Box v${i}`, raum: `Raum ${i}`, titel: `Titel ${i}` }));
    const a = await starten({}, LAGE({ karten, gruppen: [] }));
    await abfragen(a);
    const wahl = { breite: 1180, viele: 9, pinAbstand: 100 };
    let { wurzel } = await oeffneEbene(a, wahl);
    const ids = () => wurzel.kinder[1].kinder.filter((k) => k.attr['data-hp-karte']).map((k) => k.attr['data-hp-karte']);
    r.vorher = { karten: ids().length, hatV8: ids().includes('media_player.v8') };
    r.haken = a.haken[0]('media_player.v8');
    ({ wurzel } = await oeffneEbene(a, wahl));
    const karte = wurzel.kinder[1].kinder.find((k) => k.attr['data-hp-karte'] === 'media_player.v8');
    r.nachher = { karten: ids().length, hatV8: Boolean(karte), aufgeklappt: Boolean(karte && finde(karte, (k) => k.tag === 'button' && k.textContent === 'Zu')), offen: a.m.diagnose().offeneKarte, blatt: Boolean(a.blatt()) };
    a.aufraeumen();
    // Gezeichnet, ohne Platz: Die Bühne ist so niedrig, dass die Karte zugeklappt, aufgeklappt aber nirgends hinpasst.
    // Dann bleibt sie nicht «offen» und unsichtbar - das Blatt öffnet sich mit dieser Box zuoberst.
    const eng = { breite: 1180, hoehe: 280 };
    const b = await starten({}, LAGE({ karten: [KARTE('media_player.kueche')], gruppen: [] }));
    await abfragen(b);
    let z = await oeffneEbene(b, eng);
    const zu = z.wurzel.kinder[1].kinder.filter((k) => k.attr['data-hp-karte']);
    r.eng = { zugeklappt: zu.length };
    klick(zu[0]);
    await b.leer();
    z = await oeffneEbene(b, eng);
    r.eng.nachTipp = { offen: b.m.diagnose().offeneKarte, blatt: Boolean(b.blatt()), blattBox: b.m.diagnose().gewaehlteBox ?? null };
    // Eine zweite Zeichnung legt nichts neu an (offeneKarte ist leer, das Blatt steht).
    const blaetter = globalThis.document.body.kinder.length;
    z = await oeffneEbene(b, eng);
    r.eng.blaetterNachNochmal = globalThis.document.body.kinder.length - blaetter;
    a.aufraeumen();
    b.aufraeumen();
    return r;
  },

  async keine_karte_liegt_unter_der_flaeche_des_weitere_knopfs_auch_ohne_sperre_der_ersten_zeichnung() {
    // Neun Boxen, die Pins dicht an der rechten Kante und hoch oben: Die erste Karte stünde auf der Höhe des Knopfs
    // «+ n weitere», genau unter ihm. Er wird erst reserviert, wenn etwas übrig bleibt (zweiter Durchlauf).
    const karten = Array.from({ length: 9 }, (_, i) => KARTE(`media_player.v${i}`, { name: `Box v${i}`, raum: `Raum ${i}`, titel: `Titel ${i}` }));
    const a = await starten({}, LAGE({ karten, gruppen: [] }));
    await abfragen(a);
    const pinX = [20, 20, 20, 20, 800, 830, 860, 890, 920, 950, 980, 1010, 1040];
    const { wurzel } = await oeffneEbene(a, { breite: 1180, viele: 9, pinX, pinOben: 80 });
    const kn = wurzel.kinder[1].kinder.filter((k) => k.attr['data-hp-karte']).map((k) => ({ id: k.attr['data-hp-karte'], links: parseFloat(k.style.left), oben: parseFloat(k.style.top), hoehe: parseFloat(k.style.height) }));
    // Die Fläche, die ``weitereFlaeche`` reserviert: 150 breit, links von der Leiste rechts, ab 4 mit 42 Höhe.
    const flaeche = { links: 1180 - a.m.LEISTE_RECHTS - 150, oben: 4, breite: 150, hoehe: 42 };
    const trifft = (k) => k.links < flaeche.links + flaeche.breite && k.links + 256 > flaeche.links && k.oben < flaeche.oben + flaeche.hoehe && k.oben + k.hoehe > flaeche.oben;
    const knopf = alle(wurzel.kinder[1], (k) => k.attr['data-hp-klang-weitere'])[0];
    const r = { karten: kn.length, weitere: knopf ? knopf.attr['data-hp-klang-weitere'] : null, darunter: kn.filter(trifft).map((k) => k.id), oben: kn.map((k) => k.oben) };
    a.aufraeumen();
    return r;
  },

  async der_editor_schliesst_das_blatt_ein_verborgener_rahmen_fragt_nichts_und_ein_fehler_hat_einen_satz() {
    const nochUhren = (a, ms) => a.uhren.filter((u) => !u.aus && !u.gefeuert && u.ms === ms);
    const feuern = (u) => {
      u.gefeuert = true;
      u.fn();
    };
    // 1. Der Beobachter schliesst das offene Blatt, wenn die Seite nicht mehr zu sehen ist (Wechsel in den Editor: das Panel
    // ändert sich) - und lässt es stehen, solange sie zu sehen ist. Ein ``display:none`` am Rahmen sieht er nicht; dort
    // gilt nur, dass nichts mehr gefragt wird (Punkt 2).
    const a = await starten();
    await abfragen(a);
    a.spur.knopfTipp();
    await a.leer();
    const r = { blattOffen: Boolean(a.blatt()), beobachter: a.spur.beobachter.length };
    a.spur.beobachter[0].fn();
    feuern(nochUhren(a, 120)[0]);
    r.sichtbarBleibtOffen = Boolean(a.blatt());
    a.spur.sichtbar = false;
    a.spur.beobachter[0].fn();
    feuern(nochUhren(a, 120)[0]);
    r.verborgenGeschlossen = !a.blatt();
    a.spur.sichtbar = true;
    // 2. Das Nachlesen nach einem Befehl (2,5 s) fragt nichts mehr, wenn die Seite inzwischen verborgen ist.
    const b = await starten();
    await abfragen(b);
    await oeffneEbene(b);
    const tippe = async () => {
      const karte = b.spur.wurzeln.klang.kinder[1].kinder.find((k) => k.attr['data-hp-karte'] === 'media_player.kueche');
      klick(finde(karte, (k) => k.attr['aria-label'] === 'Pause'));
      await b.leer();
    };
    await tippe();
    const nachlesen = nochUhren(b, 2500);
    r.nachlesenGeplant = nachlesen.length;
    const vorher = pfade(b.spur).filter((p) => p === 'klang').length;
    b.spur.sichtbar = false;
    feuern(nachlesen[nachlesen.length - 1]);
    await b.leer();
    r.verborgenFragtNichts = pfade(b.spur).filter((p) => p === 'klang').length - vorher;
    b.spur.sichtbar = true;
    await tippe();
    const nochmal = nochUhren(b, 2500);
    feuern(nochmal[nochmal.length - 1]);
    await b.leer();
    r.sichtbarFragt = pfade(b.spur).filter((p) => p === 'klang').length - vorher;
    // 3. Die Nachfrage nach den Mitgliedern einer Gruppe fragt nichts, wenn die Seite verborgen ist.
    const lageMit = (stand) => LAGE({ gruppen: [{ id: 'media_player.alle', name: 'Ganze Wohnung', spielt: true, mitglieder: [], stand }] });
    const c = await starten({}, lageMit('unbekannt'));
    await abfragen(c);
    const grUhr = nochUhren(c, c.m.GRUPPE_NACHFRAGE_MS);
    r.gruppeGeplant = grUhr.length;
    const vorC = pfade(c.spur).length;
    c.spur.sichtbar = false;
    feuern(grUhr[0]);
    await c.leer();
    r.gruppeVerborgenFragtNichts = pfade(c.spur).length - vorC;
    // 4. Scheitert ein Befehl (Dienstfehler, Fehlerliste, Absage), steht ein Satz in der Meldezeile - eine tote Taste ohne Wort
    // sähe nach einem Fehler der Seite aus.
    const satz = async (dienstAntwort) => {
      const d = await starten({}, undefined, undefined, () => dienstAntwort);
      await abfragen(d);
      await oeffneEbene(d);
      const karte = d.spur.wurzeln.klang.kinder[1].kinder.find((k) => k.attr['data-hp-karte'] === 'media_player.kueche');
      klick(finde(karte, (k) => k.attr['aria-label'] === 'Pause'));
      await d.leer();
      const m = d.spur.meldungen.slice();
      d.aufraeumen();
      return m;
    };
    r.fehler = {
      absage: await satz(ANTWORT(500, {})),
      fehlerliste: await satz(ANTWORT(200, { ok: true, ausgefuehrt: 0, fehler: ['x'] })),
      nichtOk: await satz(ANTWORT(200, { ok: false })),
      gut: await satz(ANTWORT(200, { ok: true, ausgefuehrt: 1, fehler: [] })),
    };
    for (const x of [a, b, c]) x.aufraeumen();
    return r;
  },

  async gruppe_wird_nachgefragt_bis_sie_gelesen_ist() {
    const antworten = [];
    const lageMit = (stand) => LAGE({ gruppen: [{ id: 'media_player.alle', name: 'Ganze Wohnung', spielt: true, mitglieder: stand === 'gelesen' ? ['media_player.kueche', 'media_player.wohnen'] : [], stand }] });
    const a = await starten({}, lageMit('unbekannt'));
    a.spur.antwort = (pfad) => ANTWORT(200, lageMit(antworten.length >= 1 ? 'gelesen' : 'unbekannt'));
    await abfragen(a);
    const nachfrage = () => a.uhren.filter((u) => !u.aus && u.ms === a.m.GRUPPE_NACHFRAGE_MS);
    const r = { nachErsterAntwort: nachfrage().length, anfragen1: pfade(a.spur).length };
    antworten.push(1);
    nachfrage()[0].fn();
    await a.leer();
    r.nachNachfrage = { anfragen: pfade(a.spur).length, stand: a.m.diagnose().gruppen };
    // Eine Box, die nie antwortet: höchstens drei Nachfragen, dann gilt der Ruhetakt.
    const b = await starten({}, lageMit('unbekannt'));
    b.spur.antwort = () => ANTWORT(200, lageMit('unbekannt'));
    await abfragen(b);
    let n = 0;
    for (let i = 0; i < 6; i += 1) {
      const u = b.uhren.filter((x) => !x.aus && x.ms === b.m.GRUPPE_NACHFRAGE_MS && !x.gefeuert).pop();
      if (!u) break;
      u.gefeuert = true;
      u.fn();
      n += 1;
      await b.leer();
    }
    r.versuche = { nachfragen: n, anfragen: pfade(b.spur).length, max: b.m.GRUPPE_NACHFRAGEN };
    // Eine stille Gruppe oder eine gelesene fragt nie nach.
    const c = await starten({}, LAGE({ gruppen: [{ id: 'g', name: 'G', spielt: false, mitglieder: [], stand: 'unbekannt' }] }));
    await abfragen(c);
    const d = await starten({}, lageMit('gelesen'));
    await abfragen(d);
    r.still = c.uhren.filter((u) => u.ms === c.m.GRUPPE_NACHFRAGE_MS).length;
    r.gelesen = d.uhren.filter((u) => u.ms === d.m.GRUPPE_NACHFRAGE_MS).length;
    r.rein = [
      a.m.gruppenNachfragen([{ spielt: true, stand: 'unbekannt' }], 0), a.m.gruppenNachfragen([{ spielt: true, stand: 'unbekannt' }], 3),
      a.m.gruppenNachfragen([{ spielt: false, stand: 'unbekannt' }], 0), a.m.gruppenNachfragen([{ spielt: true, stand: 'gelesen' }], 0),
      a.m.gruppenNachfragen(null, 0), a.m.gruppenNachfragen([{ spielt: true, stand: 'unbekannt' }], NaN),
    ];
    for (const x of [a, b, c, d]) x.aufraeumen();
    return r;
  },

  async aus_fragt_nichts_und_ruhig_holt_gleich_nach() {
    const a = await starten({ speicher: 'aus' });
    await abfragen(a);
    await abfragen(a);
    const r = { imAus: pfade(a.spur).length };
    // Das offene Blatt will Daten, auch im Modus «aus» (Sender starten).
    a.spur.knopfTipp();
    await a.leer();
    r.mitBlatt = pfade(a.spur).length;
    // Wieder «ruhig»: gleich nachfragen, nicht erst im nächsten Takt.
    const vorher = pfade(a.spur).length;
    klick(a.knopf('Ruhig'));
    await a.leer();
    r.nachRuhig = pfade(a.spur).length - vorher;
    a.aufraeumen();
    // Nur «aus» und zu: auch nach dem Schliessen kein Takt-Treffer.
    const b = await starten({ speicher: 'aus' });
    b.spur.knopfTipp();
    await b.leer();
    b.spur.knopfTipp();
    await b.leer();
    const nachZu = pfade(b.spur).length;
    await abfragen(b);
    r.nachZu = pfade(b.spur).length - nachZu;
    b.aufraeumen();
    return r;
  },

  async probekonto_tasten_sagen_testmodus() {
    const taste = async (testmodus) => {
      const a = await starten({}, LAGE({ darf: { steuern: true, quellen: true, durchsage: true, testmodus } }));
      await abfragen(a);
      const { wurzel } = await oeffneEbene(a);
      const karte = wurzel.kinder[1].kinder.find((k) => k.attr['data-hp-karte'] === 'media_player.kueche');
      klick(finde(karte, (k) => k.attr['aria-label'] === 'Pause'));
      await a.leer();
      const meldungen = a.spur.meldungen.map((x) => x[0]);
      a.aufraeumen();
      return meldungen;
    };
    return { probe: await taste(true), normal: await taste(false) };
  },

  async blatt_beginnt_mit_der_angetippten_box() {
    // 600 pt: Zwei Chips nebeneinander. Das Kinderzimmer steht vorn (sortiert), die Küche ist der zweite Chip.
    const lage = LAGE({
      karten: [KARTE('media_player.kinder', { raum: 'Kinderzimmer', name: 'Box Kinder', titel: 'Gutenachtgeschichte' }), KARTE('media_player.kueche')],
      gruppen: [],
    });
    const zeilen = (a) => alle(a.blatt(), (k) => k.attr['data-hp-klang-zeile']).map((k) => k.attr['data-hp-klang-zeile']);
    const a = await starten({ breite: 600 }, lage);
    await abfragen(a);
    const { wurzel } = await oeffneEbene(a, { breite: 600 });
    const chips = wurzel.kinder[2].kinder.map((k) => k.attr['data-hp-klang-chip'] || 'mehr');
    klick(wurzel.kinder[2].kinder[1]);
    await a.leer();
    const nachTipp = zeilen(a);
    // Ein zweiter Tipp auf den ersten Chip bei offenem Blatt stellt diese Box voran.
    klick(wurzel.kinder[2].kinder[0]);
    await a.leer();
    const nachZweitem = zeilen(a);
    // Schliessen vergisst die Wahl: Der Knopf im Dock öffnet wieder mit der Reihenfolge der Leiste.
    a.spur.knopfTipp();
    await a.leer();
    a.spur.knopfTipp();
    await a.leer();
    const ueberKnopf = zeilen(a);
    const m = await lade();
    a.aufraeumen();
    return {
      chips, nachTipp, nachZweitem, ueberKnopf,
      rein: [
        m.blattReihenfolge([{ id: 'a', mit: [] }, { id: 'b', mit: ['c'] }, { id: 'd', mit: [] }], 'd', null, null).map((x) => x.id),
        m.blattReihenfolge([{ id: 'a', mit: [] }, { id: 'b', mit: ['c'] }, { id: 'd', mit: [] }], 'c', null, null).map((x) => x.id),
        m.blattReihenfolge([{ id: 'a', mit: [] }, { id: 'b', mit: [] }, { id: 'd', mit: [] }], null, 'r2', { d: 'r2' }).map((x) => x.id),
        m.blattReihenfolge([{ id: 'a', mit: [] }, { id: 'b', mit: [] }], 'x', null, null).map((x) => x.id),
        m.blattReihenfolge(null, 'a', null, null),
      ],
    };
  },

  async leiste_stellt_das_offene_zimmer_voran() {
    const lage = LAGE({
      karten: [KARTE('media_player.kueche', { raum: 'Küche' }), KARTE('media_player.wohnen', { raum: 'Wohnzimmer', titel: 'SRF 3 Live', mit: ['media_player.wohnen2'] })],
      gruppen: [],
    });
    const erste = async (raum) => {
      const a = await starten({ breite: 390 }, lage);
      await abfragen(a);
      const { wurzel } = await oeffneEbene(a, { breite: 390, raum });
      const ids = wurzel.kinder[2].kinder.map((k) => k.attr['data-hp-klang-chip'] || 'mehr');
      a.aufraeumen();
      return ids;
    };
    return { ohneRaum: await erste(null), wohnzimmer: await erste('r_wz'), kueche: await erste('r_kue') };
  },

  async wandgeraet_schliesst_das_blatt_nach_einer_minute() {
    const a = await starten({ wand: true });
    await abfragen(a);
    a.spur.knopfTipp();
    await a.leer();
    const m = await lade();
    const uhr = a.uhren.filter((u) => !u.aus && u.ms === m.WAND_LEERLAUF_MS).pop();
    const r = { konstante: m.WAND_LEERLAUF_MS, uhr: Boolean(uhr), offenVorher: Boolean(a.blatt()) };
    if (uhr) uhr.fn();
    r.nachMinute = Boolean(a.blatt());
    const b = await starten({ wand: false });
    await abfragen(b);
    b.spur.knopfTipp();
    await b.leer();
    r.keineUhrAmTelefon = b.uhren.filter((u) => u.ms === m.WAND_LEERLAUF_MS).length;
    a.aufraeumen();
    b.aufraeumen();
    return r;
  },

  async ein_stummer_hub_laesst_die_karten_nach_drei_fehlern_fallen() {
    const a = await starten();
    await abfragen(a);
    const r = { erst: a.m.diagnose().hatDaten };
    a.spur.antwort = () => ANTWORT(503, {});
    await abfragen(a);
    await abfragen(a);
    r.nachZwei = a.m.diagnose().hatDaten;
    await abfragen(a);
    r.nachDrei = a.m.diagnose().hatDaten;
    // Eine gute Antwort setzt die Zählung zurück.
    a.spur.antwort = hub();
    await abfragen(a);
    r.wieder = a.m.diagnose().hatDaten;
    a.spur.antwort = () => ANTWORT(503, {});
    await abfragen(a);
    await abfragen(a);
    r.nachZweiNeuen = a.m.diagnose().hatDaten;
    // Auch ein Gast (403) oder ein kaputter Körper zählt als Fehler.
    const b = await starten();
    await abfragen(b);
    b.spur.antwort = () => ANTWORT(403, { detail: 'nein' });
    await abfragen(b);
    await abfragen(b);
    await abfragen(b);
    r.gast = b.m.diagnose().hatDaten;
    a.aufraeumen();
    b.aufraeumen();
    return r;
  },

  async verborgen_macht_nichts() {
    // Die Ebene zeichnet nur, wenn die Bühnenhilfe es ruft; die Takte der Hilfe laufen nur sichtbar.
    // Hier: Ohne Aufruf von aussen entstehen weder Anfragen noch Zeichnungen noch Zeitgeber.
    const a = await starten();
    const r = { anfragen: a.spur.anfragen.length, uhren: a.uhren.length, neu: a.spur.neu, zeichnungen: a.m.diagnose().zaehler.zeichnungen };
    a.aufraeumen();
    return r;
  },
};

// ── Musik folgt der Bewegung (Punkt 790) ───────────────────────────────────

const JETZT_HUB = 1_700_000_000;
const KUECHE_ID = 'media_player.kueche';
const WOHNEN_ID = 'media_player.wohnen';
const NEIN_SATZ = 'Diese Musik hat der Hub nicht gestartet - sie lässt sich nicht mitnehmen.';
const EIGENER = (extra = {}) => ({
  box: KUECHE_ID, eigener: true, darf_beenden: true, seit: JETZT_HUB - 600, endet_um: JETZT_HUB + 7800, spruenge: 1, raum: 'Wohnzimmer', von: 'Küche',
  wartet: null, grund: 'niemand', satz: 'Nirgends sonst bewegt sich etwas.', ...extra,
});
const FOLGEN = (extra = {}) => ({
  darf: true, satz: '', hub_seit: 1000,
  boxen: { [KUECHE_ID]: { moeglich: true, grund: 'ok', satz: '' }, [WOHNEN_ID]: { moeglich: false, grund: 'nicht_vom_hub', satz: NEIN_SATZ } },
  auftraege: [], beendet: [], ...extra,
});
const MIT_FOLGEN = (folgen, darf = {}) => LAGE({ darf: { steuern: true, quellen: true, durchsage: true, folgen: folgen.darf === true, testmodus: false, ...darf }, folgen });
const SCHALTER = 'Musik folgt der Bewegung';
const schalterVon = (wurzel) => alle(wurzel, (k) => k.attr['data-hp-folgen-schalter'] === '1');
const kartenKnoten = (wurzel, id) => wurzel.kinder[1].kinder.find((k) => k.attr['data-hp-karte'] === id);

Object.assign(SZENEN, {
  async folgen_rechnungen() {
    const a = await mitAttrappe();
    const m = a.m;
    const lage = (f) => ({ folgen: f });
    const r = {
      titel: m.FOLGEN_TITEL, hinweis: m.FOLGEN_HINWEIS,
      verborgen: [m.folgenModell(null, KUECHE_ID).art, m.folgenModell(lage(null), KUECHE_ID).art, m.folgenModell(lage(FOLGEN({ darf: false })), KUECHE_ID).art, m.folgenModell(lage(FOLGEN()), null).art,
        m.folgenModell(lage(FOLGEN()), 'media_player.gibt_es_nicht').art],
      aus: m.folgenModell(lage(FOLGEN()), KUECHE_ID).art,
      nein: m.folgenModell(lage(FOLGEN()), WOHNEN_ID),
      an: m.folgenModell(lage(FOLGEN({ auftraege: [EIGENER()] })), KUECHE_ID).art,
      fremd: m.folgenModell(lage(FOLGEN({ auftraege: [{ box: KUECHE_ID, eigener: false, darf_beenden: false, satz: 'Die Musik folgt hier schon der Bewegung.' }] })), KUECHE_ID),
      beendetNurMitBox: m.folgenModell(lage(FOLGEN({ boxen: {}, beendet: [{ box: KUECHE_ID, grund: 'zeit', satz: 'Nach drei Stunden endet das von selbst.' }] })), KUECHE_ID).art,
      hoehe: [m.folgenHoehe(null), m.folgenHoehe({ schalter: false, texte: [{ text: '' }] }), m.folgenHoehe({ schalter: true, texte: [{ text: 'x'.repeat(38) }, { text: 'x'.repeat(39) }, { text: 'kurz' }] }), m.kartenHoehe(true, false)],
      endet: [0, 59, 60, 61, 3599, 3600, 3660, 7800, 10_800, -1, NaN, null].map((x) => m.endetIn(x)),
      zeilenVoll: m.folgenZeilen(EIGENER({ wartet: 'ruhezeit' }), JETZT_HUB, 0),
      zeilenOhneVon: m.folgenZeilen(EIGENER({ von: null }), JETZT_HUB, 0),
      zeilenOhneRaum: m.folgenZeilen(EIGENER({ von: null, raum: null, endet_um: undefined }), JETZT_HUB, 0),
      zeilenVergangen: m.folgenZeilen(EIGENER(), JETZT_HUB, 600),
      zeilenFremd: m.folgenZeilen({ eigener: false }, JETZT_HUB, 0),
      beendet: [m.beendetZeile({ satz: 'Die Musik hat angehalten.' }), m.beendetZeile({}), m.beendetZeile(null)],
      neustartSichtbar: [m.neustartSichtbar(1000, 1000), m.neustartSichtbar(1000, 1000 + m.FOLGEN_NEUSTART_MS - 1), m.neustartSichtbar(1000, 1000 + m.FOLGEN_NEUSTART_MS), m.neustartSichtbar(0, 5), m.neustartSichtbar(1000, 500)],
      neustart: [m.neustartErkannt(1000, 2000, true), m.neustartErkannt(1000, 1000, true), m.neustartErkannt(1000, 2000, false), m.neustartErkannt(null, 2000, true), m.neustartErkannt(1000, undefined, true)],
      eigener: [m.hatEigenenAuftrag(lage(FOLGEN({ auftraege: [EIGENER()] }))), m.hatEigenenAuftrag(lage(FOLGEN())), m.hatEigenenAuftrag(null)],
      fehler: [m.folgenFehler(200, { ok: true }), m.folgenFehler(409, { detail: ' Gerade spielt nichts. ' }), m.folgenFehler(500, {}), m.folgenFehler(403, null), m.folgenFehler(200, { ok: false })],
    };
    a.aufraeumen();
    return r;
  },

  async folgen_schalter_an_der_karte_ruft_den_hub_und_liest_nach() {
    let stand = FOLGEN();
    const a = await starten({}, () => MIT_FOLGEN(stand), undefined, undefined, (inhalt) => {
      stand = FOLGEN({ auftraege: [EIGENER({ wartet: 'ruhezeit' })] });
      return ANTWORT(200, { ok: true, folgen: stand });
    });
    await abfragen(a);
    let { wurzel } = await oeffneEbene(a);
    const zu = schalterVon(kartenKnoten(wurzel, KUECHE_ID)).length;
    klick(kartenKnoten(wurzel, KUECHE_ID));
    ({ wurzel } = await oeffneEbene(a));
    const knoten = () => kartenKnoten(wurzel, KUECHE_ID);
    const sch = schalterVon(knoten())[0];
    const vorher = { text: sch.textContent, rolle: sch.attr.role, an: sch.attr['aria-checked'], texte: alleTexte(knoten()).filter((t) => t.includes('folgt')) };
    const anfragenVorher = pfade(a.spur).length;
    klick(sch);
    klick(sch); // Doppeltipp, bevor die Antwort da ist
    await a.leer();
    ({ wurzel } = await oeffneEbene(a));
    const posts = a.spur.anfragen.filter((x) => x.pfad === 'klang/folgen').map((x) => x.wahl.inhalt);
    const reihe = pfade(a.spur).slice(anfragenVorher);
    const nachher = schalterVon(knoten())[0];
    const r = {
      zu, vorher, posts, reihe,
      nachher: { an: nachher.attr['aria-checked'], texte: alleTexte(knoten()).filter((t) => t.includes('folgt') || t.includes('wartet') || t.includes('endet')) },
      wohnenSchalter: schalterVon(kartenKnoten(wurzel, WOHNEN_ID)).length,
    };
    klick(kartenKnoten(wurzel, WOHNEN_ID));
    ({ wurzel } = await oeffneEbene(a));
    r.wohnenSatz = alleTexte(kartenKnoten(wurzel, WOHNEN_ID)).filter((t) => t === NEIN_SATZ);
    r.wohnenSchalterOffen = schalterVon(kartenKnoten(wurzel, WOHNEN_ID)).length;
    a.aufraeumen();
    return r;
  },

  async folgen_aus_ruft_den_hub_mit_an_false() {
    let stand = FOLGEN({ auftraege: [EIGENER()] });
    const a = await starten({}, () => MIT_FOLGEN(stand), undefined, undefined, () => { stand = FOLGEN(); return ANTWORT(200, { ok: true, folgen: stand }); });
    await abfragen(a);
    let { wurzel } = await oeffneEbene(a);
    klick(kartenKnoten(wurzel, KUECHE_ID));
    ({ wurzel } = await oeffneEbene(a));
    const sch = schalterVon(kartenKnoten(wurzel, KUECHE_ID))[0];
    const vorher = sch.attr['aria-checked'];
    klick(sch);
    await a.leer();
    ({ wurzel } = await oeffneEbene(a));
    const r = {
      vorher, posts: a.spur.anfragen.filter((x) => x.pfad === 'klang/folgen').map((x) => x.wahl.inhalt),
      nachher: schalterVon(kartenKnoten(wurzel, KUECHE_ID))[0].attr['aria-checked'],
      zeilen: alleTexte(kartenKnoten(wurzel, KUECHE_ID)).filter((t) => t.startsWith('folgt')),
    };
    a.aufraeumen();
    return r;
  },

  async folgen_ohne_recht_gibt_es_nichts_nicht_einmal_einen_satz() {
    const a = await starten({}, MIT_FOLGEN(FOLGEN({ darf: false, satz: 'Die Musik der Bewegung folgen lassen die Erwachsenen im Haus.', boxen: {} })));
    await abfragen(a);
    let { wurzel } = await oeffneEbene(a);
    klick(kartenKnoten(wurzel, KUECHE_ID));
    ({ wurzel } = await oeffneEbene(a));
    a.spur.knopfTipp();
    await a.leer();
    const r = {
      karte: alleTexte(kartenKnoten(wurzel, KUECHE_ID)).filter((t) => /folgt|Bewegung|Haustier/.test(t)),
      schalter: schalterVon(wurzel).length + schalterVon(a.blatt()).length,
      blatt: a.texte().filter((t) => /folgt der Bewegung|Haustier|Bewegung, nicht Personen/.test(t)),
      bereiche: alle(a.blatt(), (k) => 'data-hp-folgen' in k.attr).length + alle(wurzel, (k) => 'data-hp-folgen' in k.attr).length,
    };
    // Ein älterer Hub kennt den Block gar nicht.
    const b = await starten({}, LAGE());
    await abfragen(b);
    b.spur.knopfTipp();
    await b.leer();
    r.alterHub = { schalter: schalterVon(b.blatt()).length, hinweis: b.texte().filter((t) => t.includes('Haustier')).length };
    a.aufraeumen();
    b.aufraeumen();
    return r;
  },

  async folgen_im_blatt_mit_satz_beendet_zeile_und_neustart() {
    let stand = FOLGEN({ auftraege: [EIGENER()] });
    const a = await starten({}, () => MIT_FOLGEN(stand));
    a.spur.knopfTipp();
    await a.leer();
    const r = { schalter: schalterVon(a.blatt()).length, hinweis: a.texte().filter((t) => t === a.m.FOLGEN_HINWEIS).length, wohnen: a.texte().filter((t) => t === NEIN_SATZ).length };
    // Der Auftrag endet (Musik hält an): Der Grund steht da, auch wenn die Box keine Karte mehr hat.
    stand = FOLGEN({ boxen: {}, beendet: [{ box: 'media_player.bad', grund: 'musik_haelt_an', satz: 'Die Musik hat angehalten.', um: JETZT_HUB }] });
    await abfragen(a);
    r.beendet = a.texte().filter((t) => t.includes('Folgt der Bewegung nicht mehr'));
    // Neustart des Hubs: eigener Auftrag da, dann ist er weg und ``hub_seit`` anders.
    const b = await starten({}, () => MIT_FOLGEN(stand));
    stand = FOLGEN({ auftraege: [EIGENER()], hub_seit: 1000 });
    await abfragen(b);
    stand = FOLGEN({ hub_seit: 2000 });
    await abfragen(b);
    b.spur.knopfTipp();
    await b.leer();
    r.neustart = b.texte().filter((t) => t === b.m.FOLGEN_NEUSTART).length;
    // Ohne eigenen Auftrag davor wechselt ``hub_seit`` ohne Wort.
    const c = await starten({}, () => MIT_FOLGEN(stand));
    stand = FOLGEN({ hub_seit: 1000 });
    await abfragen(c);
    stand = FOLGEN({ hub_seit: 3000 });
    await abfragen(c);
    c.spur.knopfTipp();
    await c.leer();
    r.neustartOhneAuftrag = c.texte().filter((t) => t === c.m.FOLGEN_NEUSTART).length;
    for (const x of [a, b, c]) x.aufraeumen();
    return r;
  },

  async folgen_neustart_nach_langer_pause_des_hubs_wird_trotzdem_gemeldet() {
    // Ein echter Neustart (Docker, Bau) dauert länger als drei Abfragen: Nach drei Fehlschlägen wirft die Seite ihre
    // Daten weg. Dass ein eigener Auftrag da war, muss sie trotzdem wissen.
    let stand = FOLGEN({ auftraege: [EIGENER()], hub_seit: 1000 });
    let weg = false;
    const lage = () => (weg ? { ok: false } : MIT_FOLGEN(stand));
    const a = await starten({}, lage);
    await abfragen(a);
    const r = { vorher: a.m.diagnose().hatteAuftrag };
    weg = true;
    for (let i = 0; i < 6; i += 1) await abfragen(a);
    r.hatDatenWaehrendDerPause = a.m.diagnose().hatDaten;
    r.merktAuftragWaehrendDerPause = a.m.diagnose().hatteAuftrag;
    weg = false;
    stand = FOLGEN({ hub_seit: 2000 });
    await abfragen(a);
    a.spur.knopfTipp();
    await a.leer();
    r.neustart = a.texte().filter((t) => t === a.m.FOLGEN_NEUSTART).length;
    r.hatteDanach = a.m.diagnose().hatteAuftrag;
    // Dieselbe lange Pause, aber der Hub lief durch (gleiche ``hub_seit``) und der Auftrag besteht: kein Wort.
    stand = FOLGEN({ auftraege: [EIGENER()], hub_seit: 5000 });
    const b = await starten({}, lage);
    await abfragen(b);
    weg = true;
    for (let i = 0; i < 6; i += 1) await abfragen(b);
    weg = false;
    await abfragen(b);
    b.spur.knopfTipp();
    await b.leer();
    r.ohneNeustart = b.texte().filter((t) => t === b.m.FOLGEN_NEUSTART).length;
    // Ohne eigenen Auftrag davor schweigt die Seite auch nach langer Pause und neuer ``hub_seit``.
    stand = FOLGEN({ hub_seit: 7000 });
    const c = await starten({}, lage);
    await abfragen(c);
    weg = true;
    for (let i = 0; i < 6; i += 1) await abfragen(c);
    weg = false;
    stand = FOLGEN({ hub_seit: 8000 });
    await abfragen(c);
    c.spur.knopfTipp();
    await c.leer();
    r.ohneAuftrag = c.texte().filter((t) => t === c.m.FOLGEN_NEUSTART).length;
    // Ein Auftrag, der vor der Pause schon geendet hatte, wird nach der Pause nicht als verloren gemeldet.
    stand = FOLGEN({ auftraege: [EIGENER()], hub_seit: 9000 });
    const d = await starten({}, lage);
    await abfragen(d);
    stand = FOLGEN({ hub_seit: 9000 });
    await abfragen(d);
    r.endeVorDerPause = d.m.diagnose().hatteAuftrag;
    weg = true;
    for (let i = 0; i < 6; i += 1) await abfragen(d);
    weg = false;
    stand = FOLGEN({ hub_seit: 9500 });
    await abfragen(d);
    d.spur.knopfTipp();
    await d.leer();
    r.geendetVorPause = d.texte().filter((t) => t === d.m.FOLGEN_NEUSTART).length;
    for (const x of [a, b, c, d]) x.aufraeumen();
    return r;
  },

  async folgen_nach_ruhen_ist_der_schalter_stumm_und_der_hubstand_vergessen() {
    // Ein verborgener Rahmen (``ruhen``) darf keinen Aufruf auslösen - auch nicht über einen Schalter, den ein
    // früheres Blatt noch in der Hand hält - und behält keinen Stand des Hubs im Speicher.
    let stand = FOLGEN();
    const a = await starten({}, () => MIT_FOLGEN(stand), undefined, undefined, () => ANTWORT(200, { ok: true, folgen: stand }));
    stand = FOLGEN({ auftraege: [EIGENER()], hub_seit: 1000 });
    await abfragen(a);
    let { wurzel } = await oeffneEbene(a);
    klick(kartenKnoten(wurzel, KUECHE_ID));
    ({ wurzel } = await oeffneEbene(a));
    const sch = schalterVon(kartenKnoten(wurzel, KUECHE_ID))[0];
    const r = { hubSeitVorher: a.m.diagnose().hubSeit, hatteVorher: a.m.diagnose().hatteAuftrag };
    a.m.ruhen();
    r.hubSeitNachher = a.m.diagnose().hubSeit;
    r.hatteNachher = a.m.diagnose().hatteAuftrag;
    const vorher = a.spur.anfragen.length;
    klick(sch);
    await a.leer();
    r.anfragenImRuhen = a.spur.anfragen.length - vorher;
    r.posts = a.spur.anfragen.filter((x) => x.pfad === 'klang/folgen').length;
    a.aufraeumen();
    return r;
  },

  async folgen_absage_des_hubs_steht_als_satz_und_der_schalter_bleibt() {
    const a = await starten({}, MIT_FOLGEN(FOLGEN()), undefined, undefined, () => ANTWORT(409, { ok: false, detail: 'Gerade spielt nichts.', grund: 'spielt_nichts' }));
    await abfragen(a);
    let { wurzel } = await oeffneEbene(a);
    klick(kartenKnoten(wurzel, KUECHE_ID));
    ({ wurzel } = await oeffneEbene(a));
    klick(schalterVon(kartenKnoten(wurzel, KUECHE_ID))[0]);
    await a.leer();
    ({ wurzel } = await oeffneEbene(a));
    const r = { satz: alleTexte(kartenKnoten(wurzel, KUECHE_ID)).filter((t) => t === 'Gerade spielt nichts.').length, an: schalterVon(kartenKnoten(wurzel, KUECHE_ID))[0].attr['aria-checked'] };
    // Der Hub antwortet gar nicht: ein Satz, nichts angenommen.
    const b = await starten({}, MIT_FOLGEN(FOLGEN()), undefined, undefined, () => { throw new Error('netz'); });
    await abfragen(b);
    ({ wurzel } = await oeffneEbene(b));
    klick(kartenKnoten(wurzel, KUECHE_ID));
    ({ wurzel } = await oeffneEbene(b));
    klick(schalterVon(kartenKnoten(wurzel, KUECHE_ID))[0]);
    await b.leer();
    ({ wurzel } = await oeffneEbene(b));
    r.netz = alleTexte(kartenKnoten(wurzel, KUECHE_ID)).filter((t) => t.includes('antwortet nicht')).length;
    a.aufraeumen();
    b.aufraeumen();
    return r;
  },

  async folgen_fremder_auftrag_zeigt_nur_laeuft_schon() {
    const fremd = (darf) => FOLGEN({ auftraege: [{ box: KUECHE_ID, eigener: false, darf_beenden: darf, satz: 'Die Musik folgt hier schon der Bewegung.' }] });
    const r = {};
    for (const darf of [false, true]) {
      let stand = fremd(darf);
      const a = await starten({}, () => MIT_FOLGEN(stand), undefined, undefined, () => ANTWORT(200, { ok: true, folgen: stand }));
      await abfragen(a);
      let { wurzel } = await oeffneEbene(a);
      klick(kartenKnoten(wurzel, KUECHE_ID));
      ({ wurzel } = await oeffneEbene(a));
      const knoten = kartenKnoten(wurzel, KUECHE_ID);
      const sch = schalterVon(knoten);
      r[darf ? 'darfBeenden' : 'nurSatz'] = {
        schalter: sch.length, an: sch[0] ? sch[0].attr['aria-checked'] : null,
        satz: alleTexte(knoten).filter((t) => t === 'Die Musik folgt hier schon der Bewegung.').length,
        zeilen: alleTexte(knoten).filter((t) => t.startsWith('folgt der Bewegung:')).length,
      };
      if (sch[0]) {
        klick(sch[0]);
        await a.leer();
        r.darfBeenden.post = a.spur.anfragen.filter((x) => x.pfad === 'klang/folgen').map((x) => x.wahl.inhalt);
      }
      a.aufraeumen();
    }
    return r;
  },

  async folgen_ohne_zeitgeber_und_ein_verborgener_rahmen_fragt_nichts() {
    const a = await starten({}, MIT_FOLGEN(FOLGEN({ auftraege: [EIGENER({ wartet: 'ruhezeit' })] })));
    const uhrenStart = a.uhren.length;
    const takteStart = Object.keys(a.spur.takte).sort();
    await abfragen(a);
    await oeffneEbene(a);
    a.spur.knopfTipp();
    await a.leer();
    const r = {
      neueZeitgeber: a.uhren.filter((u) => !u.aus).length - uhrenStart,
      takte: Object.keys(a.spur.takte).sort().join() === takteStart.join(),
      // Das Blatt zeichnet bei jeder Antwort neu; ``innerHTML`` und ähnliches gibt es in der Attrappe gar nicht - ein Zugriff würfe.
      zeichnungen: a.m.diagnose().zaehler.zeichnungen > 0,
    };
    // Ein verborgener Rahmen: Der Takt der Bühnenhilfe läuft nicht, also gibt es keine Anfrage.
    const b = await starten({}, MIT_FOLGEN(FOLGEN()));
    r.verborgen = { anfragen: b.spur.anfragen.length, uhren: b.uhren.length, neu: b.spur.neu };
    a.aufraeumen();
    b.aufraeumen();
    return r;
  },
});

const lauf = SZENEN[szene];
if (!lauf) {
  console.error('unbekannte Szene: ' + szene);
  process.exit(2);
}
lauf()
  .then((ergebnis) => {
    console.log(JSON.stringify(ergebnis));
    process.exit(0);
  })
  .catch((fehler) => {
    console.error(fehler && fehler.stack ? fehler.stack : String(fehler));
    process.exit(1);
  });
