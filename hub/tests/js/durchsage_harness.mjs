// Prüfstand für hub/homepilot/haus3d/durchsage.js (Punkt 788): die reinen Rechnungen und das
// Verhalten gegen eine Attrappe der Bühnenhilfe, aus der echten Datei, ohne Browser.
// Aufruf: node durchsage_harness.mjs <durchsage.js> <szene>; Ergebnis: eine Zeile JSON auf stdout.
//
// Was das nicht misst: Layout, Fokus und Tastatur im echten Browser, das Zusammenspiel mit dem
// Raumblatt von NeonPlan und Safari - das steht im Bericht der Stufe (Messung im Chromium) und
// unter «Am Gerät zu prüfen» in docs/haus3d.md.

import { mkdtempSync, copyFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

// Die Uhrzeit im Verlauf ist die des Geräts: Der Prüfstand rechnet in UTC, damit die Zahl überall gleich ist.
process.env.TZ = 'UTC';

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
  const dir = mkdtempSync(join(tmpdir(), 'durchsage-harness-'));
  copyFileSync(pfad, join(dir, 'durchsage.js'));
  writeFileSync(
    join(dir, 'buehne.js'),
    `
    export const spur = {
      anfragen: [], takte: {}, knopfTipp: null, knopfAktiv: [], speicher: null, ebenen: {}, knopf: null, knopfName: null,
      antwort: null, sichtbar: true, gespeichert: [], gruppen: {}, gruppeGeoeffnet: [], gruppeAbgemeldet: 0,
      ebeneAbgemeldet: 0, knopfEntfernt: 0, fenster: [], fokus: null, beobachter: [],
    };
    class K {
      constructor(tag) {
        this.tag = tag; this.kinder = []; this.style = { cssText: '' }; this.attr = {}; this.parent = null; this.hoerer = {};
        this.textContent = ''; this.value = ''; this.checked = false; this.scrollTop = 0; this.type = '';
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
      focus() { spur.fokus = this; }
      getRootNode() { return { get activeElement() { return spur.fokus; } }; }
      querySelector(s) {
        const m = /^\\[([^\\]=]+)\\]$/.exec(s);
        const rein = (k) => { for (const x of k.kinder) { if (m && x.attr[m[1]] !== undefined) return x; const r = rein(x); if (r) return r; } return null; };
        return rein(this);
      }
      getBoundingClientRect() { return { width: 1000, height: 700, top: 0, bottom: 700, left: 0, right: 1000 }; }
    }
    globalThis.document = { createElement: (t) => new K(t), body: Object.assign(new K('body'), { wurzel: true }) };
    globalThis.window = {
      innerWidth: ${wahl.breite || 1180}, innerHeight: 820,
      addEventListener: (art, fn) => spur.fenster.push({ art, fn, an: true }),
      removeEventListener: (art, fn) => { const h = spur.fenster.find((x) => x.art === art && x.fn === fn && x.an); if (h) h.an = false; },
    };
    globalThis.MutationObserver = class { constructor(fn) { this.fn = fn; this.an = false; spur.beobachter.push(this); } observe() { this.an = true; } disconnect() { this.an = false; } };
    export const anmelden = (name, ebene) => { const wurzel = new K('div'); wurzel.wurzel = true; spur.ebenen[name] = ebene; return { wurzel, neu() {}, abmelden() { spur.ebeneAbgemeldet += 1; } }; };
    export const dockKnopf = (id, w) => { spur.knopfTipp = w.beiTipp; spur.knopf = new K('button'); spur.knopfName = w.name; spur.knopfId = id; spur.knopfTitel = w.titel; return { element: spur.knopf, aktiv: (an) => spur.knopfAktiv.push(an), entfernen() { spur.knopfEntfernt += 1; } }; };
    export const takt = (n, ms, fn) => { spur.takte[n] = { ms, fn }; return { aendern() {}, abmelden() { delete spur.takte[n]; } }; };
    export const lesen = (k) => { spur.gelesen = k; return spur.speicher; };
    export const speichern = (k, w) => { spur.gespeichert.push([k, w]); };
    export const sichtbar = () => spur.sichtbar;
    export const fensterGruppe = (name, schliessen) => { spur.gruppen[name] = schliessen; return { geoeffnet() { spur.gruppeGeoeffnet.push(name); }, abmelden() { delete spur.gruppen[name]; spur.gruppeAbgemeldet += 1; } }; };
    export const anfrage = async (pfad, wahl) => { spur.anfragen.push({ pfad, wahl }); return spur.antwort ? spur.antwort(pfad, wahl) : { status: 503, json: async () => ({}), blob: async () => ({}) }; };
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
  const m = await import(pathToFileURL(join(dir, 'durchsage.js')).href);
  const b = await import(pathToFileURL(join(dir, 'buehne.js')).href);
  const leer = async () => {
    for (let i = 0; i < 8; i += 1) await new Promise((fertig) => setImmediate(fertig));
  };
  const aufraeumen = () => rmSync(dir, { recursive: true, force: true });
  const mutation = { panelDa: true };
  const werkzeug = {
    wandgeraet: () => wahl.wand === true,
    beiMehrInfo: () => () => {},
    panel: () => (mutation.panelDa ? { shadowRoot: {} } : null),
  };
  /** Ein Knopf des Blatts nach seiner Beschriftung. */
  const knopf = (text) => finde(globalThis.document.body, (k) => k.tag === 'button' && k.textContent === text);
  const blatt = () => globalThis.document.body.kinder[0] || null;
  const texte = () => (blatt() ? alleTexte(blatt()) : []);
  return { m, spur: b.spur, uhren, leer, aufraeumen, werkzeug, knopf, blatt, texte, mutation };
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

/** Eine Antwort des Hubs, wie die Route sie gibt (erfundene Werte). */
const LAGE = (extra = {}) => ({
  ok: true,
  jetzt: 1_700_000_000,
  darf: { senden: true, ruhe_einrichten: true, ruhe_uebergehen: true, kinder_schalter: true, saetze_bearbeiten: true },
  freitext_moeglich: true,
  raeume: [
    { name: 'Wohnzimmer', boxen: [{ id: 'media_player.wz', name: 'Box Wohnzimmer' }], melder: true, belegt: 'jetzt', ruhe: null, ruht: false },
    { name: 'Küche', boxen: [{ id: 'media_player.ku', name: 'Box Küche' }], melder: false, belegt: null, ruhe: { an: true, von: '22:00', bis: '07:00' }, ruht: true },
    { name: 'Flur', boxen: [], melder: true, belegt: null, ruhe: null, ruht: false },
    { name: 'Keller', boxen: [{ id: 'media_player.ke', name: 'Box Keller' }], melder: false, belegt: null, ruhe: null, ruht: false },
  ],
  etagen: [
    { id: 'eg', name: 'Erdgeschoss', raeume: ['Wohnzimmer', 'Küche', 'Flur'], plan: [{ id: 'p-wz', raum: 'Wohnzimmer' }, { id: 'p-ku', raum: 'Küche' }, { id: 'p-fl', raum: 'Flur' }] },
    { id: 'ug', name: 'Untergeschoss', raeume: ['Keller'], plan: [{ id: 'p-ke', raum: 'Keller' }] },
    { id: 'og', name: 'Dach', raeume: ['Flur'], plan: [] },
  ],
  ohne_zimmer: 0,
  saetze: { standard: ['Essen ist fertig!', 'Gute Nacht!'], meine: ['Kommt bitte.'], raeume: { Wohnzimmer: ['Der Film beginnt.', 'essen ist fertig!'] } },
  verlauf: [{ ziel_text: 'Wohnzimmer', at: 1_700_000_000 }],
  lautstaerken: [30, 50, 70, 90],
  standard_lautstaerke: 70,
  max_lautstaerke: 90,
  max_text: 200,
  max_saetze_je_raum: 8,
  kinder_erlaubt: false,
  ...extra,
});

const ANTWORT = (status, wert) => ({ status, json: async () => wert, blob: async () => ({}) });

/** Der Hub der Szenen: GET gibt die Lage, POST die gewünschte Antwort. */
function hub(lage = LAGE(), senden = () => ANTWORT(200, { ok: true, gesendet: ['media_player.wz'], fehler: [], raeume: ['Wohnzimmer'], uebersprungen: [], ziel_text: 'Wohnzimmer', testmodus: false, verlauf: [] })) {
  return (pfad, wahl) => {
    if (pfad === 'durchsage' && !wahl.inhalt) return ANTWORT(200, lage);
    if (pfad === 'durchsage') return senden(wahl.inhalt);
    return ANTWORT(200, { ok: true });
  };
}

const pfade = (spur) => spur.anfragen.map((a) => a.pfad);
const POSTS = (spur) => spur.anfragen.filter((a) => a.wahl && a.wahl.inhalt);

async function starten(wahl = {}, lage, senden) {
  const a = await mitAttrappe(wahl);
  a.spur.antwort = hub(lage, senden);
  a.m.start(a.werkzeug);
  return a;
}

/** Das Blatt öffnen und die Antwort des Hubs abwarten; z.raum der Ebene vorher setzen. */
async function oeffnen(a, planRaum = 'p-wz') {
  a.spur.ebenen.durchsage.zeichnen({ raum: planRaum });
  a.spur.knopfTipp();
  await a.leer();
}

const SZENEN = {
  async konstanten() {
    const m = await lade();
    return {
      laut: [...m.LAUTSTAERKEN], standard: m.STANDARD_LAUTSTAERKE, schliesstNach: m.SCHLIESST_NACH_MS, wand: m.WAND_LEERLAUF_MS,
      maxText: m.MAX_TEXT, key: m.SPEICHER_KEY,
    };
  },

  async laden_ohne_nebenwirkung() {
    const vorher = { ...gezaehlt };
    const m = await lade();
    return { vorher, nachher: { ...gezaehlt }, exporte: Object.keys(m).sort() };
  },

  async einstellung() {
    const m = await lade();
    return {
      leer: m.einstellungLesen(null),
      kaputt: m.einstellungLesen('{nein'),
      liste: m.einstellungLesen('[1,2]'),
      fremd: m.einstellungLesen(JSON.stringify({ lautstaerke: 50, bleibt: true, evil: 'x' })),
      unmoeglich: m.einstellungLesen(JSON.stringify({ lautstaerke: 55, bleibt: 'ja' })),
      schreiben: JSON.parse(m.einstellungSchreiben({ lautstaerke: 30, bleibt: true, evil: 1 })),
      schreibenKaputt: JSON.parse(m.einstellungSchreiben({ lautstaerke: 12, bleibt: 'ja' })),
    };
  },

  async lautstaerke() {
    const m = await lade();
    const kind = { max_lautstaerke: 70 };
    return {
      alle: m.lautstaerkenFuer(LAGE()),
      kind: m.lautstaerkenFuer({ ...kind, lautstaerken: [30, 50, 70, 90] }),
      ohneAngabe: m.lautstaerkenFuer(null),
      gewaehlt: [m.lautstaerkeWaehlen(50, LAGE()), m.lautstaerkeWaehlen(90, { ...kind }), m.lautstaerkeWaehlen(12, LAGE()), m.lautstaerkeWaehlen(90, { max_lautstaerke: 50 })],
    };
  },

  async raum_von_plan() {
    const m = await lade();
    const d = LAGE();
    return {
      wohn: m.raumVonPlan(d, 'p-wz'),
      keller: m.raumVonPlan(d, 'p-ke'),
      unbekannt: m.raumVonPlan(d, 'p-x'),
      leer: m.raumVonPlan(d, ''),
      keinString: m.raumVonPlan(d, 7),
      ohneDaten: m.raumVonPlan(null, 'p-wz'),
      ohneEtagen: m.raumVonPlan({}, 'p-wz'),
      // Der Name im Plan zählt nie: Eine Kennung, die nur als Etagenname vorkommt, ist keine Zuordnung.
      nurName: m.raumVonPlan({ etagen: [{ id: 'eg', name: 'p-wz', raeume: [], plan: [] }] }, 'p-wz'),
      // Der Name des Hub-Zimmers ist keine Plan-Kennung: «p-wz» als `raum` eines anderen Eintrags trifft nie.
      raumAlsKennung: m.raumVonPlan({ etagen: [{ id: 'eg', name: 'EG', raeume: [], plan: [{ id: 'p-a', raum: 'p-wz' }] }] }, 'p-wz'),
    };
  },

  async ziele() {
    const m = await lade();
    const d = LAGE();
    const ohneMelder = LAGE({ raeume: LAGE().raeume.map((r) => ({ ...r, melder: false })) });
    return {
      imWohnzimmer: m.zieleAnbieten(d, 'Wohnzimmer'),
      imFlurOhneBox: m.zieleAnbieten(d, 'Flur').map((z) => z.schluessel),
      ohneRaum: m.zieleAnbieten(d, null).map((z) => z.schluessel),
      ohneMelder: m.zieleAnbieten(ohneMelder, 'Wohnzimmer').map((z) => z.schluessel),
      ohneDaten: m.zieleAnbieten(null, 'Wohnzimmer'),
      gueltig: [m.zielGueltig('raum', d, 'Wohnzimmer'), m.zielGueltig('raum', d, 'Flur'), m.zielGueltig('etage:xx', d, 'Wohnzimmer'), m.zielGueltig('belegt', d, null), m.zielGueltig('alle', null, null), m.zielGueltig('', d, 'Wohnzimmer'), m.zielGueltig('raum', d, null), m.zielGueltig('alle', d, 'Flur'), m.zielGueltig('etage:xx', d, null)],
      koerper: [m.zielKoerper('raum', 'Wohnzimmer'), m.zielKoerper('raum', null), m.zielKoerper('alle', null), m.zielKoerper('belegt', null), m.zielKoerper('etage:eg', null), m.zielKoerper('etage:', null), m.zielKoerper('quatsch', null)],
    };
  },

  async vorschau() {
    const m = await lade();
    const d = LAGE();
    const v = (w, r) => m.vorschau(d, w, r);
    const keinerBewegt = LAGE({ raeume: LAGE().raeume.map((r) => ({ ...r, belegt: null })) });
    return {
      raum: v('raum', 'Wohnzimmer'),
      raumRuhe: v('raum', 'Küche'),
      raumOhneBox: v('raum', 'Flur'),
      alle: v('alle', null),
      etage: v('etage:eg', null),
      belegt: v('belegt', null),
      niemand: m.vorschau(keinerBewegt, 'belegt', null),
      // Bewegung nur dort, wo kein Lautsprecher steht: für den Hub ist das «niemand».
      nurOhneBox: m.vorschau(LAGE({ raeume: LAGE().raeume.map((r) => ({ ...r, belegt: r.name === 'Flur' ? 'jetzt' : null })) }), 'belegt', null),
      ohneDaten: m.vorschau(null, 'alle', null),
      // Ohne Ziel (Zimmer ohne Lautsprecher, Zimmer ohne Zuordnung): nichts gewählt, nie stillschweigend «alle».
      keineWahl: m.vorschau(d, '', 'Flur'),
      keineWahlOhneRaum: m.vorschau(d, '', null),
      // Lautsprecher ohne Zimmer bleiben still, solange irgendwo Ruhezeit gilt.
      alleMitZimmerlosen: m.vorschau(LAGE({ ohne_zimmer: 2 }), 'alle', null),
      alleMitZimmerlosenOhneRuhe: m.vorschau(LAGE({ ohne_zimmer: 2, raeume: LAGE().raeume.map((r) => ({ ...r, ruht: false })) }), 'alle', null),
      texte: {
        keineWahl: m.gehtAnText(m.vorschau(d, '', 'Flur')),
        keineWahlOhneRaum: m.gehtAnText(m.vorschau(d, '', null)),
        raum: m.gehtAnText(v('raum', 'Wohnzimmer')),
        ruhe: m.gehtAnText(v('raum', 'Küche')),
        alle: m.gehtAnText(v('alle', null)),
        niemand: m.gehtAnText(m.vorschau(keinerBewegt, 'belegt', null)),
        etage: m.gehtAnText(v('etage:eg', null)),
        keiner: m.gehtAnText({ boxen: [], uebersprungen: [], niemand: false }),
        leer: m.gehtAnText(null),
      },
      uebersprungen: m.uebersprungenText([{ raum: 'Küche', grund: 'ruhe' }, { raum: 'Flur', grund: 'keine_box' }, { raum: '', grund: 'niemand' }, { raum: 'X', grund: 'neu' }]),
    };
  },

  async saetze() {
    const m = await lade();
    const d = LAGE();
    return {
      imRaum: m.saetzeGruppen(d, 'Wohnzimmer', 'raum'),
      ohneRaumWahl: m.saetzeGruppen(d, 'Wohnzimmer', 'alle'),
      kind: m.saetzeGruppen(LAGE({ saetze: { standard: ['Essen ist fertig!'], meine: [], raeume: {} } }), null, 'alle'),
      nurMeine: m.saetzeGruppen(LAGE({ saetze: { standard: [], meine: ['A'], raeume: {} } }), null, 'alle'),
      leer: m.saetzeGruppen(null, null, 'alle'),
      ausFeld: m.saetzeAusFeld('  Eins  \n\neins\nZwei   drei\n' + 'x'.repeat(300) + '\n4\n5\n6\n7\n8\n9', 8),
      uhrzeit: [m.istUhrzeit('22:00'), m.istUhrzeit('24:00'), m.istUhrzeit('7:00'), m.istUhrzeit(''), m.istUhrzeit(null)],
    };
  },

  async rueckmeldung() {
    const m = await lade();
    return {
      ok: m.rueckmeldung(200, { ok: true, ziel_text: 'Wohnzimmer', uebersprungen: [], fehler: [], testmodus: false }),
      okMitAusfall: m.rueckmeldung(200, { ok: true, ziel_text: 'Alle Zimmer', uebersprungen: [{ raum: 'Küche', grund: 'ruhe' }], fehler: [{ box: 'Box Keller', grund: 'Zeit überschritten' }] }),
      test: m.rueckmeldung(200, { ok: true, testmodus: true, ziel_text: 'Wohnzimmer' }),
      keineGegangen: m.rueckmeldung(200, { ok: false, fehler: [{ box: 'Box A', grund: 'nicht erreichbar' }] }),
      ruhe: m.rueckmeldung(409, { ok: false, detail: 'In den Zimmern ist gerade Ruhezeit.', grund: 'niemand_erreichbar', uebersprungen: [{ raum: 'Küche', grund: 'ruhe' }] }),
      niemand: m.rueckmeldung(409, { ok: false, detail: 'Gerade hat sich nirgends etwas bewegt.', grund: 'niemand_erreichbar', uebersprungen: [{ raum: '', grund: 'niemand' }] }),
      keineStimme: m.rueckmeldung(409, { ok: false, detail: 'Für eigene Sätze braucht der Hub eine lokale Stimme – sonst ginge der Text an Google.', grund: 'keine_stimme' }),
      recht: m.rueckmeldung(403, { detail: 'Dafür fehlt die Berechtigung.' }),
      unlesbar: m.rueckmeldung(500, null),
      netzfehlerAehnlich: m.rueckmeldung(502, {}),
    };
  },

  async verlauf_ohne_text() {
    const m = await lade();
    return {
      zeile: m.verlaufText({ ziel_text: 'Wohnzimmer', at: 1_700_000_000, text: 'GEHEIM' }),
      ohneZiel: m.verlaufText({ at: 1_700_000_000 }),
      uhrzeitKaputt: m.uhrzeit('x'),
    };
  },

  // ── Verhalten ───────────────────────────────────────────────────────────

  async start_ohne_anfrage_und_ohne_zeitgeber() {
    const a = await starten();
    await a.leer();
    const r = {
      anfragen: a.spur.anfragen.length,
      uhren: a.uhren.length,
      takte: Object.keys(a.spur.takte),
      knopf: a.spur.knopfName,
      knopfId: a.spur.knopfId,
      ebenen: Object.keys(a.spur.ebenen),
      blattDa: a.blatt() !== null,
      beobachter: a.spur.beobachter.length,
      gelesen: a.spur.gelesen,
      gruppen: Object.keys(a.spur.gruppen),
      diag: a.m.diagnose(),
    };
    a.aufraeumen();
    return r;
  },

  async knopf_oeffnet_und_schliesst() {
    const a = await starten();
    await oeffnen(a);
    const offen = {
      blattDa: a.blatt() !== null,
      stil: a.blatt().style.cssText,
      rolle: a.blatt().attr.role,
      anfragen: pfade(a.spur),
      diag: a.m.diagnose(),
      knopfAktiv: [...a.spur.knopfAktiv],
      gruppeGeoeffnet: [...a.spur.gruppeGeoeffnet],
      beobachter: a.spur.beobachter.filter((b) => b.an).length,
      links: a.blatt().style.left,
      breite: a.blatt().style.width,
    };
    a.spur.knopfTipp();
    await a.leer();
    const zu = {
      blattDa: a.blatt() !== null,
      diag: a.m.diagnose(),
      beobachter: a.spur.beobachter.filter((b) => b.an).length,
      fenster: a.spur.fenster.filter((f) => f.an).length,
      knopfAktiv: [...a.spur.knopfAktiv],
      offeneUhren: a.uhren.filter((u) => !u.aus).length,
    };
    a.aufraeumen();
    return { offen, zu };
  },

  async blatt_auf_dem_telefon_liegt_unten() {
    const a = await starten({ breite: 390 });
    await oeffnen(a);
    const s = a.blatt().style;
    const r = { links: s.left, rechts: s.right, unten: s.bottom, oben: s.top, breite: s.width };
    a.aufraeumen();
    return r;
  },

  async zeigt_zimmer_und_ziele() {
    const a = await starten();
    await oeffnen(a, 'p-wz');
    const r = { texte: a.texte(), wahl: a.m.diagnose().wahl, raum: a.m.diagnose().raum };
    a.aufraeumen();
    return r;
  },

  async ein_zimmer_ohne_box_bietet_dieser_raum_nicht_an() {
    const a = await starten();
    await oeffnen(a, 'p-fl');
    const r = { wahl: a.m.diagnose().wahl, hatDieserRaum: a.knopf('Dieser Raum') !== null, hatAlle: a.knopf('Alle Zimmer') !== null, gesperrt: a.knopf('Gute Nacht!').disabled === true };
    a.aufraeumen();
    return r;
  },

  async satz_senden_geht_an_den_hub() {
    const a = await starten();
    await oeffnen(a, 'p-wz');
    klick(a.knopf('Gute Nacht!'));
    await a.leer();
    const r = {
      posts: POSTS(a.spur).map((p) => ({ pfad: p.pfad, inhalt: p.wahl.inhalt, frist: p.wahl.frist })),
      meldung: a.texte().filter((t) => t.startsWith('Gesendet')),
      gesendet: a.m.diagnose().zaehler.gesendet,
      schliesstPlanung: a.uhren.filter((u) => !u.aus).map((u) => u.ms),
    };
    a.aufraeumen();
    return r;
  },

  async das_blatt_schliesst_fuenf_sekunden_nach_dem_senden() {
    const a = await starten();
    await oeffnen(a);
    klick(a.knopf('Gute Nacht!'));
    await a.leer();
    const geplant = a.uhren.filter((u) => !u.aus && u.ms === 5000).length;
    const letzte = a.uhren.filter((u) => !u.aus && u.ms === 5000)[0];
    const vorher = a.blatt() !== null;
    letzte.fn();
    const r = { geplant, vorher, nachher: a.blatt() !== null };
    a.aufraeumen();
    return r;
  },

  async eine_beruehrung_haelt_das_blatt_offen() {
    const a = await starten();
    await oeffnen(a);
    klick(a.knopf('Gute Nacht!'));
    await a.leer();
    const vorher = a.uhren.filter((u) => !u.aus && u.ms === 5000).length;
    for (const f of a.blatt().hoerer.pointerdown) f({ stopPropagation() {} });
    const nachher = a.uhren.filter((u) => !u.aus && u.ms === 5000).length;
    a.aufraeumen();
    return { vorher, nachher };
  },

  async bleibt_offen_wenn_gewaehlt_aber_nie_auf_dem_wandgeraet() {
    const mit = async (wand) => {
      const a = await mitAttrappe({ wand });
      a.spur.speicher = JSON.stringify({ lautstaerke: 70, bleibt: true });
      a.spur.antwort = hub();
      a.m.start(a.werkzeug);
      await oeffnen(a);
      klick(a.knopf('Gute Nacht!'));
      await a.leer();
      const r = { planung: a.uhren.filter((u) => !u.aus && u.ms === 5000).length, leerlauf: a.uhren.filter((u) => !u.aus && u.ms === 60000).length };
      a.aufraeumen();
      return r;
    };
    return { normal: await mit(false), wand: await mit(true) };
  },

  async wandgeraet_schliesst_nach_leerlauf() {
    const a = await starten({ wand: true });
    await oeffnen(a);
    const uhr = a.uhren.filter((u) => !u.aus && u.ms === 60000);
    const r = { geplant: uhr.length, offenVorher: a.blatt() !== null };
    uhr[0].fn();
    r.offenNachher = a.blatt() !== null;
    a.aufraeumen();
    return r;
  },

  async niemand_bewegt_bietet_an_alle_zu_senden() {
    const a = await starten({}, LAGE(), () =>
      ANTWORT(409, { ok: false, detail: 'Gerade hat sich nirgends etwas bewegt.', grund: 'niemand_erreichbar', uebersprungen: [{ raum: '', grund: 'niemand' }] }),
    );
    await oeffnen(a);
    klick(a.knopf('Wo sich etwas bewegt'));
    klick(a.knopf('Gute Nacht!'));
    await a.leer();
    const erster = POSTS(a.spur).map((p) => p.wahl.inhalt.ziel);
    const knopf = a.knopf('An alle senden?');
    const hatKnopf = knopf !== null;
    // Der zweite Versuch geht ausdrücklich an alle - und nur auf diesen Tipp.
    a.spur.antwort = hub(LAGE());
    klick(knopf);
    await a.leer();
    const alle = POSTS(a.spur).map((p) => p.wahl.inhalt.ziel);
    a.aufraeumen();
    return { erster, hatKnopf, alle };
  },

  async ruhezeit_bietet_trotzdem_senden_nur_wer_es_darf() {
    const ruhe = () =>
      ANTWORT(409, { ok: false, detail: 'In den Zimmern ist gerade Ruhezeit.', grund: 'niemand_erreichbar', uebersprungen: [{ raum: 'Küche', grund: 'ruhe' }] });
    const mit = async (darf) => {
      const a = await starten({}, LAGE({ darf: { ...LAGE().darf, ruhe_uebergehen: darf } }), ruhe);
      await oeffnen(a, 'p-ku');
      klick(a.knopf('Gute Nacht!'));
      await a.leer();
      const knopf = a.knopf('Trotzdem senden');
      const r = { knopf: knopf !== null, texte: a.texte().filter((t) => t.includes('Ruhezeit')) };
      if (knopf) {
        a.spur.antwort = hub(LAGE());
        klick(knopf);
        await a.leer();
        r.zweiter = POSTS(a.spur)[1].wahl.inhalt;
      }
      a.aufraeumen();
      return r;
    };
    return { darf: await mit(true), darfNicht: await mit(false) };
  },

  async ohne_senderecht_gibt_es_keine_saetze() {
    const lage = LAGE({ darf: { senden: false, ruhe_einrichten: false, ruhe_uebergehen: false, kinder_schalter: false, saetze_bearbeiten: false } });
    const a = await starten({}, lage);
    await oeffnen(a);
    const r = { texte: a.texte(), satzKnoepfe: a.blatt() ? alle(a.blatt(), (k) => k.attr['data-hp-durchsage-satz']).length : -1, zahnrad: a.knopf('⚙') !== null };
    a.aufraeumen();
    return r;
  },

  async freitext_nur_mit_lokaler_stimme() {
    const mit = async (freitext) => {
      const a = await starten({}, LAGE({ freitext_moeglich: freitext }));
      await oeffnen(a);
      const feld = a.blatt() ? finde(a.blatt(), (k) => k.attr['data-hp-durchsage-feld']) : null;
      const r = { feld: feld !== null, hinweis: a.texte().some((t) => t.startsWith('Für eigene Sätze braucht der Hub eine lokale Stimme')) };
      a.aufraeumen();
      return r;
    };
    const kind = async () => {
      const a = await starten({}, LAGE({ freitext_moeglich: true, darf: { ...LAGE().darf, saetze_bearbeiten: false, ruhe_einrichten: false, kinder_schalter: false } }));
      await oeffnen(a);
      const r = { feld: a.blatt() ? finde(a.blatt(), (k) => k.attr['data-hp-durchsage-feld']) !== null : null };
      a.aufraeumen();
      return r;
    };
    return { mit: await mit(true), ohne: await mit(false), kind: await kind() };
  },

  async freitext_senden_und_feld_leeren() {
    const a = await starten();
    await oeffnen(a);
    const feld = finde(a.blatt(), (k) => k.attr['data-hp-durchsage-feld']);
    feld.value = '  Pizza   ist da ';
    feld.hoerer.keydown[0]({ key: 'Enter', preventDefault() {} });
    await a.leer();
    const r = { post: POSTS(a.spur).map((p) => p.wahl.inhalt), leer: finde(a.blatt(), (k) => k.attr['data-hp-durchsage-feld']).value };
    a.aufraeumen();
    return r;
  },

  async lautstaerke_wird_gemerkt_und_vom_kind_gedeckelt() {
    const a = await starten();
    await oeffnen(a);
    klick(a.knopf('30'));
    const gemerkt = a.spur.gespeichert.map(([k, w]) => [k, JSON.parse(w)]);
    klick(a.knopf('Gute Nacht!'));
    await a.leer();
    const gesendet = POSTS(a.spur).map((p) => p.wahl.inhalt.lautstaerke);
    const kind = await starten({}, LAGE({ max_lautstaerke: 70 }));
    kind.spur.speicher = JSON.stringify({ lautstaerke: 90, bleibt: false });
    // Die Einstellung wurde vor dem Start gelesen; der Hub deckelt auf 70, und die Seite folgt.
    await oeffnen(kind);
    const kindStufen = alle(kind.blatt(), (k) => k.tag === 'button' && /^\d+$/.test(k.textContent)).map((k) => k.textContent);
    const kindLaut = kind.m.diagnose().lautstaerke;
    a.aufraeumen();
    kind.aufraeumen();
    return { gemerkt, gesendet, kindStufen, kindLaut };
  },

  async standardlautstaerke_ist_siebzig() {
    const a = await starten();
    await oeffnen(a);
    klick(a.knopf('Gute Nacht!'));
    await a.leer();
    const r = { laut: POSTS(a.spur).map((p) => p.wahl.inhalt.lautstaerke) };
    a.aufraeumen();
    return r;
  },

  async doppeltes_senden_waehrend_es_laeuft_gibt_es_nicht() {
    const a = await starten({}, LAGE(), () => new Promise(() => {}));
    await oeffnen(a);
    klick(a.knopf('Gute Nacht!'));
    klick(a.knopf('Gute Nacht!'));
    klick(a.knopf('Kommt bitte.'));
    await a.leer();
    const r = { posts: POSTS(a.spur).length, sendet: a.m.diagnose().sendet };
    a.aufraeumen();
    return r;
  },

  async ohne_zimmer_im_haus_geht_nichts_an_ein_leeres_ziel() {
    const a = await starten();
    await oeffnen(a, null);
    // Ohne gewähltes Zimmer gilt kein Ziel: Ein Tipp auf einen Satz sendet nirgends hin - schon gar nicht ins ganze Haus.
    const r = { wahl: a.m.diagnose().wahl, gesperrt: a.knopf('Gute Nacht!').disabled === true };
    klick(a.knopf('Gute Nacht!'));
    await a.leer();
    r.zielOhneWahl = POSTS(a.spur).map((p) => p.wahl.inhalt.ziel);
    // Erst wer «Alle Zimmer» ausdrücklich wählt, sendet ins ganze Haus.
    klick(a.knopf('Alle Zimmer'));
    await a.leer();
    r.gesperrtNachWahl = a.knopf('Gute Nacht!').disabled === true;
    klick(a.knopf('Gute Nacht!'));
    await a.leer();
    r.ziel = POSTS(a.spur).map((p) => p.wahl.inhalt.ziel);
    a.aufraeumen();
    return r;
  },

  async geoeffnet_beginnt_beim_zimmer_nie_bei_einer_alten_wahl() {
    const a = await starten();
    await oeffnen(a, null);
    klick(a.knopf('Alle Zimmer'));
    await a.leer();
    const gewaehlt = a.m.diagnose().wahl;
    // Schliessen und wieder öffnen (ohne Zimmer): «Alle Zimmer» ist nicht mehr vorgewählt.
    a.spur.knopfTipp();
    await a.leer();
    await oeffnen(a, null);
    const r = { gewaehlt, neu: a.m.diagnose().wahl };
    a.aufraeumen();
    return r;
  },

  async ereignis_oeffnet_das_blatt_fuer_ein_zimmer() {
    const a = await starten();
    const ereignis = a.spur.fenster.find((f) => f.art === 'homepilot:durchsage-oeffnen');
    const hoerer = a.spur.fenster.filter((f) => f.an).map((f) => f.art);
    ereignis.fn({ detail: { raum: 'Küche' } });
    await a.leer();
    const r = { hoerer, offen: a.m.diagnose().offen, raum: a.m.diagnose().raum, wahl: a.m.diagnose().wahl };
    a.aufraeumen();
    return r;
  },

  async ereignis_im_verborgenen_haus_tut_nichts() {
    const a = await starten();
    a.spur.sichtbar = false;
    a.spur.fenster.find((f) => f.art === 'homepilot:durchsage-oeffnen').fn({ detail: { raum: 'Küche' } });
    await a.leer();
    const r = { offen: a.m.diagnose().offen, anfragen: a.spur.anfragen.length, blattDa: a.blatt() !== null };
    a.aufraeumen();
    return r;
  },

  async editor_wechsel_schliesst_das_blatt() {
    const a = await starten();
    await oeffnen(a);
    const beobachter = a.spur.beobachter.find((b) => b.an);
    a.spur.sichtbar = false;
    beobachter.fn([]);
    const entprellt = a.uhren.filter((u) => !u.aus && u.ms === 120);
    const vorher = a.blatt() !== null;
    entprellt[entprellt.length - 1].fn();
    const r = { geplant: entprellt.length, vorher, nachher: a.blatt() !== null, offen: a.m.diagnose().offen };
    // Wieder da: Es öffnet sich nicht von selbst.
    a.spur.sichtbar = true;
    r.zurueck = a.m.diagnose().offen;
    a.aufraeumen();
    return r;
  },

  async ruhen_schliesst_und_baut_den_hoerer_ab() {
    const a = await starten();
    await oeffnen(a);
    a.m.ruhen();
    const ruhend = { offen: a.m.diagnose().offen, blattDa: a.blatt() !== null, hoerer: a.spur.fenster.filter((f) => f.an && f.art === 'homepilot:durchsage-oeffnen').length };
    // Pausiert öffnet der Knopf nichts.
    const vorher = a.spur.anfragen.length;
    a.spur.knopfTipp();
    await a.leer();
    ruhend.nachTipp = { offen: a.m.diagnose().offen, neueAnfragen: a.spur.anfragen.length - vorher };
    a.m.weiter();
    const weiter = { hoerer: a.spur.fenster.filter((f) => f.an && f.art === 'homepilot:durchsage-oeffnen').length };
    a.m.ende();
    const ende = {
      hoerer: a.spur.fenster.filter((f) => f.an && f.art === 'homepilot:durchsage-oeffnen').length,
      knopfEntfernt: a.spur.knopfEntfernt, ebeneAbgemeldet: a.spur.ebeneAbgemeldet, gruppeAbgemeldet: a.spur.gruppeAbgemeldet,
    };
    a.aufraeumen();
    return { ruhend, weiter, ende };
  },

  async raumwechsel_im_haus_folgt_das_blatt() {
    const a = await starten();
    await oeffnen(a, 'p-wz');
    const eins = a.m.diagnose().raum;
    a.spur.ebenen.durchsage.zeichnen({ raum: 'p-ke' });
    const zwei = a.m.diagnose().raum;
    a.spur.ebenen.durchsage.zeichnen({ raum: null });
    const drei = a.m.diagnose().raum;
    const kopf = a.blatt() ? alleTexte(a.blatt())[0] : null;
    a.aufraeumen();
    return { eins, zwei, drei, kopf };
  },

  async einrichten_ruhezeit_speichern() {
    const a = await starten();
    await oeffnen(a);
    klick(a.knopf('⚙'));
    const ansicht = a.m.diagnose().ansicht;
    const speichern = alle(a.blatt(), (k) => k.tag === 'button' && k.textContent === 'Speichern');
    const felder = alle(a.blatt(), (k) => k.tag === 'input' && k.type === 'time');
    felder[0].value = '21:30';
    felder[1].value = '06:45';
    klick(speichern[0]);
    await a.leer();
    const posts = a.spur.anfragen.filter((x) => x.pfad === 'durchsage/ruhe').map((x) => x.wahl.inhalt);
    // Zweimal dieselbe Uhrzeit ist keine Ruhezeit: nichts geht an den Hub.
    const neu = alle(a.blatt(), (k) => k.tag === 'input' && k.type === 'time');
    neu[0].value = '21:30';
    neu[1].value = '21:30';
    const vorher = a.spur.anfragen.length;
    klick(alle(a.blatt(), (k) => k.tag === 'button' && k.textContent === 'Speichern')[0]);
    await a.leer();
    const r = { ansicht, posts, gleicheZeit: a.spur.anfragen.length - vorher };
    a.aufraeumen();
    return r;
  },

  async einrichten_zeigt_nur_was_die_person_darf() {
    const mit = async (darf) => {
      const a = await starten({}, LAGE({ darf: { senden: true, ruhe_einrichten: false, ruhe_uebergehen: false, kinder_schalter: false, saetze_bearbeiten: false, ...darf } }));
      await oeffnen(a);
      const zahnrad = a.knopf('⚙');
      const r = { zahnrad: zahnrad !== null };
      if (zahnrad) {
        klick(zahnrad);
        r.texte = a.texte();
      }
      a.aufraeumen();
      return r;
    };
    return {
      keinRecht: await mit({}),
      nurRuhe: await mit({ ruhe_einrichten: true }),
      nurKinder: await mit({ kinder_schalter: true }),
      nurSaetze: await mit({ saetze_bearbeiten: true }),
    };
  },

  async kinderschalter_geht_an_den_hub() {
    const a = await starten();
    await oeffnen(a);
    klick(a.knopf('⚙'));
    const schalter = alle(a.blatt(), (k) => k.tag === 'input' && k.type === 'checkbox').pop();
    // Der letzte Schalter ist «Blatt bleibt offen» (dieses Gerät); der davor ist der der Kinder.
    const kinder = alle(a.blatt(), (k) => k.tag === 'input' && k.type === 'checkbox');
    const der = kinder[kinder.length - 2];
    der.checked = true;
    der.hoerer.change[0]();
    await a.leer();
    const r = { posts: a.spur.anfragen.filter((x) => x.pfad === 'durchsage/einstellung').map((x) => x.wahl.inhalt), anzahl: kinder.length, letzter: schalter !== undefined };
    a.aufraeumen();
    return r;
  },

  async verlauf_loeschen() {
    const a = await starten();
    await oeffnen(a);
    klick(a.knopf('⚙'));
    klick(a.knopf('Verlauf löschen'));
    await a.leer();
    const r = { posts: a.spur.anfragen.filter((x) => x.pfad === 'durchsage/verlauf').map((x) => x.wahl.inhalt), danach: a.texte().includes('Noch nichts gesendet.') || a.texte().includes('Der Verlauf ist gelöscht.') };
    a.aufraeumen();
    return r;
  },

  async saetze_je_zimmer_speichern() {
    const a = await starten();
    await oeffnen(a, 'p-wz');
    klick(a.knopf('⚙'));
    const feld = finde(a.blatt(), (k) => k.tag === 'textarea');
    const vorbelegt = feld.value;
    feld.value = 'Eins\n\nzwei\nEINS';
    klick(alle(a.blatt(), (k) => k.tag === 'button' && k.textContent === 'Speichern').pop());
    await a.leer();
    const r = { vorbelegt, posts: a.spur.anfragen.filter((x) => x.pfad === 'durchsage/saetze').map((x) => x.wahl.inhalt) };
    a.aufraeumen();
    return r;
  },

  async nur_der_eigene_pfad_und_kein_token_in_der_adresse() {
    const a = await starten();
    await oeffnen(a);
    klick(a.knopf('⚙'));
    klick(a.knopf('Verlauf löschen'));
    await a.leer();
    klick(a.knopf('←'));
    klick(a.knopf('Gute Nacht!'));
    await a.leer();
    const r = { pfade: [...new Set(pfade(a.spur))].sort(), mitToken: pfade(a.spur).filter((p) => /token|\?/.test(p)).length };
    a.aufraeumen();
    return r;
  },

  async nach_dem_schliessen_bleibt_nichts_vom_text() {
    const a = await starten();
    await oeffnen(a);
    const feld = finde(a.blatt(), (k) => k.attr['data-hp-durchsage-feld']);
    feld.value = 'Ein Geheimsatz';
    feld.hoerer.input[0]();
    a.spur.knopfTipp();
    await a.leer();
    a.spur.knopfTipp();
    await a.leer();
    const wieder = finde(a.blatt(), (k) => k.attr['data-hp-durchsage-feld']);
    const r = { feld: wieder.value, speicher: a.spur.gespeichert.map(([, w]) => w).join('|').includes('Geheimsatz') };
    a.aufraeumen();
    return r;
  },

  async hubfehler_wird_ehrlich_gemeldet() {
    const a = await starten({}, LAGE(), () => {
      throw new Error('Netz');
    });
    await oeffnen(a);
    klick(a.knopf('Gute Nacht!'));
    await a.leer();
    const r = { meldung: a.texte().filter((t) => t.includes('Hub')), sendet: a.m.diagnose().sendet };
    a.aufraeumen();
    return r;
  },

  async ohne_antwort_beim_oeffnen_steht_ein_satz_da() {
    const a = await mitAttrappe();
    a.spur.antwort = () => ANTWORT(503, {});
    a.m.start(a.werkzeug);
    await oeffnen(a);
    const r = { texte: a.texte(), hatDaten: a.m.diagnose().hatDaten };
    a.aufraeumen();
    return r;
  },

  async blatt_lage() {
    const m = await lade();
    return {
      min: m.BLATT_MIN_HOEHE,
      // 1180 x 820: Chips enden bei 113, Dock bei 772 - das Blatt beginnt unter den Chips, nicht 62 pt tiefer.
      gross: m.blattLage(121, 772, 820),
      // Mit der eigenen Einstellungsleiste von NeonPlan: Chips enden bei 198 - das Blatt folgt, deckt keine Chips.
      grossMitLeiste: m.blattLage(206, 772, 820),
      // 1024 x 600: Dock bei 510 - das Blatt hört 10 pt darüber auf.
      niedrig: m.blattLage(121, 510, 600),
      // 844 x 390: gerade genug zwischen Chips und Dock.
      telefonQuer: m.blattLage(121, 338, 390),
      // 700 x 350: zu wenig Platz - nach oben (über die Chips), nie über den Dock.
      winzig: m.blattLage(153, 322, 350),
      // Kein Dock zu sehen: Das Blatt endet 70 pt über dem Fensterrand.
      ohneDock: m.blattLage(121, 0, 820),
      // Nie unter 8 und nie weniger als 120 hoch.
      eng: m.blattLage(0, 60, 100),
    };
  },

  async blatt_im_fenster() {
    // Die Bühne der Attrappe beginnt bei 0: Das Blatt liegt 8 pt darunter - nicht 62 (der alte Zuschlag).
    const a = await starten();
    await oeffnen(a);
    const s = a.blatt().style;
    const r = { top: s.top, left: s.left, width: s.width, maxHeight: s.maxHeight };
    a.aufraeumen();
    return r;
  },

  async saetze_ohne_stimme() {
    const lage = LAGE({
      freitext_moeglich: false,
      saetze_gesperrt: ['Kommt bitte.', 'Der Film beginnt.'],
    });
    const a = await starten({}, lage);
    await oeffnen(a);
    const b = (t) => a.knopf(t);
    const r = {
      meine: { gesperrt: b('Kommt bitte.').disabled === true, titel: b('Kommt bitte.').title || '' },
      zimmer: { gesperrt: b('Der Film beginnt.').disabled === true },
      fest: { gesperrt: b('Gute Nacht!').disabled === true },
      hinweis: a.texte().filter((t) => t.startsWith('Grau:')).length,
      eigener: a.texte().filter((t) => t.includes('Die fertigen Sätze oben gehen auch ohne.')).length,
    };
    const vorher = POSTS(a.spur).length;
    klick(b('Kommt bitte.'));
    await a.leer();
    r.postsNachGesperrtemTipp = POSTS(a.spur).length - vorher;
    klick(b('Gute Nacht!'));
    await a.leer();
    r.postsNachFestemTipp = POSTS(a.spur).length - vorher;
    r.pur = {
      treffer: a.m.satzGesperrt(lage, '  kommt   BITTE. '),
      fest: a.m.satzGesperrt(lage, 'Gute Nacht!'),
      leer: a.m.satzGesperrt(lage, ''),
      ohneDaten: a.m.satzGesperrt(null, 'x'),
      keineListe: a.m.satzGesperrt({ saetze_gesperrt: 'x' }, 'x'),
    };
    a.aufraeumen();
    return r;
  },

  async mit_stimme_ist_nichts_grau() {
    const a = await starten({}, LAGE({ saetze_gesperrt: [] }));
    await oeffnen(a);
    const r = { grau: [...a.texte()].filter((t) => t.startsWith('Grau:')).length, kommt: a.knopf('Kommt bitte.').disabled === true };
    a.aufraeumen();
    return r;
  },

  async kind_ohne_zimmer_bekommt_den_satz_des_hubs() {
    const a = await starten({}, LAGE({ darf: { senden: false }, hinweis: 'Dir ist noch kein Zimmer zugeteilt.', raeume: [], etagen: [] }));
    await oeffnen(a);
    const mit = a.texte();
    a.aufraeumen();
    const b = await starten({}, LAGE({ darf: { senden: false } }));
    await oeffnen(b);
    const ohne = b.texte();
    b.aufraeumen();
    return { mit, ohne };
  },

  async bei_jeder_beschriftung_sind_nur_eigene_namen() {
    const a = await starten();
    await oeffnen(a);
    klick(a.knopf('⚙'));
    const alles = [a.spur.knopfName, a.spur.knopfTitel, ...a.texte()];
    a.aufraeumen();
    return { knopfName: alles[0], alles };
  },
};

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
