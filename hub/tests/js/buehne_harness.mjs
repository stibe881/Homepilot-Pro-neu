// Prüfstand für hub/homepilot/haus3d/buehne.js (Punkt 784): ein gefälschtes
// Dokument, eine gefälschte Uhr und eine Attrappe des Engine-Objekts von
// NeonPlan - gerade genug, damit die Schleife der Bühnenhilfe ohne Browser
// läuft und jede Szene beobachtbar ist. Aufruf: node buehne_harness.mjs
// <buehne.js> <szene>; Ergebnis: eine Zeile JSON auf stdout.
//
// Die Uhr ist virtuell: `tick(ms)` schiebt Date.now() vor und lässt fällige
// Zeitgeber und Bildabrufe laufen. So misst ein Test «60 Sekunden» in Millisekunden
// und zählt jeden Schritt, statt auf einen Takt zu warten.

import { pathToFileURL } from 'node:url';

const [, , pfad, szene] = process.argv;

// ── Gefälschte Uhr ───────────────────────────────────────────────────────

let jetzt = 1_000_000;
let nummer = 1;
const zeitgeber = new Map(); // id → { bei, fn }
const bilder = new Map(); // id → fn

globalThis.Date.now = () => jetzt;
globalThis.setTimeout = (fn, ms = 0) => {
  const id = nummer++;
  zeitgeber.set(id, { bei: jetzt + Math.max(0, Number(ms) || 0), fn });
  return id;
};
globalThis.clearTimeout = (id) => void zeitgeber.delete(id);
globalThis.requestAnimationFrame = (fn) => {
  const id = nummer++;
  bilder.set(id, fn);
  return id;
};
globalThis.cancelAnimationFrame = (id) => void bilder.delete(id);

/** Lässt `ms` Millisekunden vergehen: alle 16 ms ein Bild, dazwischen die fälligen Zeitgeber. */
async function tick(ms) {
  const ende = jetzt + ms;
  while (jetzt < ende) {
    jetzt = Math.min(ende, jetzt + 16);
    let gelaufen = true;
    while (gelaufen) {
      gelaufen = false;
      for (const [id, z] of [...zeitgeber]) {
        if (z.bei <= jetzt && zeitgeber.has(id)) {
          zeitgeber.delete(id);
          z.fn();
          gelaufen = true;
        }
      }
    }
    for (const [id, fn] of [...bilder]) {
      bilder.delete(id);
      fn(jetzt);
    }
    await Promise.resolve();
  }
  await new Promise((fertig) => setImmediate(fertig));
}

// ── Gefälschtes Dokument ─────────────────────────────────────────────────

class Knoten {
  constructor(tag) {
    this.tag = String(tag).toLowerCase();
    this.kinder = [];
    this.parentNode = null;
    this.attribute = {};
    this.style = { cssText: '', display: '' };
    this.klassen = new Set();
    this.textContent = '';
    this.shadowRoot = null;
    this.hoerer = {};
    this.rechteck = { width: 800, height: 600 };
    this.wurzelKnoten = false;
  }
  get isConnected() {
    let k = this;
    while (k.parentNode) k = k.parentNode;
    return k.wurzelKnoten === true;
  }
  setAttribute(name, wert) {
    this.attribute[name] = String(wert);
  }
  addEventListener(art, fn) {
    (this.hoerer[art] ||= []).push(fn);
  }
  klick() {
    for (const fn of this.hoerer.click || []) fn({ stopPropagation() {} });
  }
  append(...knoten) {
    for (const k of knoten) {
      k.remove();
      k.parentNode = this;
      this.kinder.push(k);
    }
  }
  insertBefore(neu, vor) {
    neu.remove();
    const i = vor ? this.kinder.indexOf(vor) : -1;
    neu.parentNode = this;
    if (i < 0) this.kinder.push(neu);
    else this.kinder.splice(i, 0, neu);
  }
  remove() {
    if (!this.parentNode) return;
    const i = this.parentNode.kinder.indexOf(this);
    if (i >= 0) this.parentNode.kinder.splice(i, 1);
    this.parentNode = null;
  }
  replaceChildren() {
    for (const k of [...this.kinder]) k.remove();
  }
  getBoundingClientRect() {
    // Ein Knoten, der nicht im Dokument hängt, hat keine Fläche - wie im Browser.
    return this.isConnected ? this.rechteck : { width: 0, height: 0 };
  }
  passt(auswahl) {
    const m = /^([a-z0-9-]*)((?:\.[a-z0-9-]+)*)$/.exec(auswahl);
    if (!m) return false;
    if (m[1] && m[1] !== this.tag) return false;
    return m[2].split('.').filter(Boolean).every((k) => this.klassen.has(k));
  }
  querySelector(auswahl) {
    const muster = auswahl.split(',').map((a) => a.trim());
    for (const k of this.kinder) {
      if (muster.some((a) => k.passt(a))) return k;
      const tiefer = k.querySelector(auswahl);
      if (tiefer) return tiefer;
    }
    return null;
  }
}

function knoten(tag, ...klassen) {
  const k = new Knoten(tag);
  for (const c of klassen) k.klassen.add(c);
  return k;
}

const beobachter = { io: [], mo: [] };
class IO {
  constructor(fn) {
    this.fn = fn;
    this.ziele = new Set();
    beobachter.io.push(this);
  }
  observe(z) {
    this.ziele.add(z);
  }
  disconnect() {
    this.ziele.clear();
  }
  melde(an) {
    this.fn([{ isIntersecting: an }]);
  }
}
class MO {
  constructor(fn) {
    this.fn = fn;
    beobachter.mo.push(this);
  }
  observe() {}
  disconnect() {}
}

const hoerer = { fenster: {}, dokument: {} };
const wurzel = new Knoten('html');
wurzel.wurzelKnoten = true;
const dok = { visibilityState: 'visible', createElement: (tag) => new Knoten(tag), addEventListener: (a, f) => (hoerer.dokument[a] ||= []).push(f), removeEventListener: (a, f) => { hoerer.dokument[a] = (hoerer.dokument[a] || []).filter((x) => x !== f); } };
globalThis.document = dok;
globalThis.window = {
  devicePixelRatio: 1,
  addEventListener: (a, f) => (hoerer.fenster[a] ||= []).push(f),
  removeEventListener: (a, f) => { hoerer.fenster[a] = (hoerer.fenster[a] || []).filter((x) => x !== f); },
};
globalThis.IntersectionObserver = IO;
globalThis.MutationObserver = MO;
const freigaben = [];
URL.revokeObjectURL = (a) => freigaben.push(a);
const warnungen = [];
console.warn = (...a) => warnungen.push(a.join(' '));

/** Ein Fingerzug am Fenster: so weckt NeonPlans Bedienung die schlafende Schleife. */
function anstossen() {
  for (const f of hoerer.fenster.pointermove || []) f({});
}

function anzahlHoerer() {
  return Object.values(hoerer.fenster).flat().length + Object.values(hoerer.dokument).flat().length;
}

// ── Die Attrappe von NeonPlan ────────────────────────────────────────────

function einheit() {
  const e = new Array(16).fill(0);
  e[0] = e[5] = e[10] = e[15] = 1;
  return { elements: e };
}

function neuerViewer() {
  const eg = { floor: { id: 'eg' }, group: { position: { y: 0 }, visible: true }, o: 1 };
  const og = { floor: { id: 'og' }, group: { position: { y: 5 }, visible: true }, o: 1 };
  const viewer = {
    camera: { projectionMatrix: einheit(), matrixWorldInverse: einheit() },
    devices: [],
    devicePins: new Map(),
    viewKey: new Float64Array(6),
    roomId: null,
    floorId: 'eg',
    floors: [eg, og],
    ziel: { eg: 0, og: 5 },
    floorBase(id) {
      return this.ziel[id];
    },
  };
  return viewer;
}

/** Ein Haus wie im Browser: Panel → Wurzel → Ansicht → Wurzel → Bühne; Dock im Panel. */
function neuesHaus() {
  const panel = knoten('neonplan3d-panel');
  panel.shadowRoot = knoten('shadow');
  panel.shadowRoot.parentNode = panel;
  wurzel.append(panel);
  const haus = { panel, viewer: neuerViewer() };
  haus.dock = knoten('div', 'fp3d-overlay');
  panel.shadowRoot.append(haus.dock);
  haus.baueAnsicht = () => {
    const alt = panel.shadowRoot.querySelector('fp3d-view3d');
    if (alt) alt.remove();
    const ansicht = knoten('fp3d-view3d');
    ansicht.viewer = haus.viewer;
    ansicht.shadowRoot = knoten('shadow');
    ansicht.shadowRoot.parentNode = ansicht;
    const buehne = knoten('div', 'fp3d-stage');
    buehne.append(knoten('canvas', 'fp3d-canvas'), knoten('nav', 'fp3d-thumbs'), knoten('div', 'fp3d-labels'));
    ansicht.shadowRoot.append(buehne);
    panel.shadowRoot.append(ansicht);
    haus.ansicht = ansicht;
    haus.buehne = buehne;
  };
  haus.baueAnsicht();
  return haus;
}

let nachschlag = 0;
async function lade() {
  nachschlag += 1;
  return import(`${pathToFileURL(pfad).href}?n=${nachschlag}`);
}

function werkzeugFuer(haus, anfragen = []) {
  return {
    anfrage: async (p, w) => {
      anfragen.push([p, w]);
      return { status: 200 };
    },
    melden: () => {},
    panel: () => (haus.panel.isConnected ? haus.panel : null),
  };
}

/** Eine Ebene, die alles aufschreibt, was sie bekommt. */
function schreiber(extra = {}) {
  const s = { zeichnungen: [], aufgeraeumt: [], gehaengt: 0, ...extra };
  s.ebene = {
    zeichnen: (z) => {
      if (s.wirft) throw new Error('kaputt');
      s.zeichnungen.push({
        etage: z.etage,
        raum: z.raum,
        ruhig: z.ruhig,
        basis: z.basis('og'),
        basisEg: z.basis('eg'),
        breite: z.breite,
        hoehe: z.hoehe,
      });
    },
    aufraeumen: (grund) => s.aufgeraeumt.push(grund),
    gehaengt: () => {
      s.gehaengt += 1;
    },
  };
  return s;
}

// ── Die Szenen ───────────────────────────────────────────────────────────

const szenen = {
  async laden_ohne_nebenwirkung() {
    const vorher = { z: zeitgeber.size, b: bilder.size, h: anzahlHoerer(), kinder: wurzel.kinder.length };
    const m = await lade();
    return {
      vorher,
      nachher: { z: zeitgeber.size, b: bilder.size, h: anzahlHoerer(), kinder: wurzel.kinder.length },
      exporte: Object.keys(m).sort(),
      diagnose: m.diagnose(),
    };
  },

  async start_allein_startet_nichts() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    await tick(2000);
    return { z: zeitgeber.size, b: bilder.size, h: anzahlHoerer(), diagnose: m.diagnose() };
  },

  async reine_funktionen() {
    const m = await lade();
    const v = neuerViewer();
    const aus = {};
    aus.probeGut = m.probe(v);
    aus.probeNull = m.probe(null);
    aus.probeFehlt = {};
    for (const feld of m.PROBE_FELDER) {
      const k = neuerViewer();
      delete k[feld];
      aus.probeFehlt[feld] = m.probe(k);
    }
    const kaputt = neuerViewer();
    kaputt.camera.projectionMatrix = { elements: [1, 2, 3] };
    aus.probeMatrix = m.probe(kaputt);
    const nan = neuerViewer();
    nan.camera.matrixWorldInverse.elements[3] = NaN;
    aus.probeNan = m.probe(nan);
    const etageKaputt = neuerViewer();
    etageKaputt.floors = [{ floor: { id: 'eg' } }];
    aus.probeEtage = m.probe(etageKaputt);
    const geraet = neuerViewer();
    geraet.devices = [{ x: 'a' }];
    aus.probeGeraet = m.probe(geraet);
    aus.probeBraucht = m.probe(neuerViewer(), ['weitere']);
    aus.probeBrauchtDa = m.probe(Object.assign(neuerViewer(), { weitere: 1 }), ['weitere']);

    v.floorId = null;
    aus.alleEtagen = m.gewaehlteEtage(v);
    v.floorId = 'og';
    aus.gewaehlt = m.gewaehlteEtage(v);
    const einzig = neuerViewer();
    einzig.floors = [einzig.floors[0]];
    einzig.floorId = null;
    aus.einzige = m.gewaehlteEtage(einzig);

    const w = neuerViewer();
    w.floorId = 'og';
    w.ziel = { eg: 0, og: 8.6 };
    w.floors[1].group.position.y = 5; // gleitet noch
    aus.istBasis = m.istBasis(w, 'og');
    aus.zielBasis = w.floorBase('og');
    aus.gleitetRuhig = m.etagenRuhig(w);
    w.floors[1].group.position.y = 8.6;
    aus.angekommenRuhig = m.etagenRuhig(w);
    aus.basisUnbekannt = m.istBasis(w, 'dach');

    const e = neuerViewer();
    e.floors[0].o = 0.22;
    aus.deckt = [m.etageDeckt(e, 'eg'), m.etageDeckt(e, 'og'), m.etageDeckt(e, 'dach')];
    e.floors[1].group.visible = false;
    aus.deckt.push(m.etageDeckt(e, 'og'));

    const mitte = m.projizieren(e.camera, 0, 0, 0, 800, 600);
    aus.mitte = [mitte.x, mitte.y, mitte.vor];
    const rechtsOben = m.projizieren(e.camera, 1, 1, 0, 800, 600);
    aus.rechtsOben = [rechtsOben.x, rechtsOben.y];
    const hinter = neuerViewer();
    hinter.camera.projectionMatrix.elements[11] = -1;
    hinter.camera.projectionMatrix.elements[15] = 0;
    aus.hinter = [m.projizieren(hinter.camera, 0, 0, 1, 800, 600).vor, m.projizieren(hinter.camera, 0, 0, -1, 800, 600).vor];

    aus.sichtbar = {
      ja: m.istSichtbar({ stand: 'visible', breite: 10, hoehe: 10, schnitt: true }),
      nochUnbekannt: m.istSichtbar({ stand: 'visible', breite: 10, hoehe: 10, schnitt: null }),
      verborgen: m.istSichtbar({ stand: 'hidden', breite: 10, hoehe: 10, schnitt: true }),
      keineBreite: m.istSichtbar({ stand: 'visible', breite: 0, hoehe: 10, schnitt: true }),
      keineHoehe: m.istSichtbar({ stand: 'visible', breite: 10, hoehe: 0, schnitt: true }),
      ausserhalb: m.istSichtbar({ stand: 'visible', breite: 10, hoehe: 10, schnitt: false }),
    };
    aus.faellig = [m.faellig(0, 5000, 4999), m.faellig(0, 5000, 5000), m.faellig(10, 5000, 20000)];
    const a = { etage: 'eg', raum: null, geraete: [], zahlen: [1, 2] };
    aus.stempel = [
      m.stempelGleich(a, { ...a, zahlen: [1, 2] }),
      m.stempelGleich(a, { ...a, zahlen: [1, 3] }),
      m.stempelGleich(a, { ...a, zahlen: [1] }),
      m.stempelGleich(a, { ...a, etage: 'og' }),
      m.stempelGleich(a, { ...a, raum: 'k' }),
      m.stempelGleich(a, { ...a, geraete: [] }),
      m.stempelGleich(a, null),
    ];
    return aus;
  },

  async ebene_haengt_vor_den_pins_und_zeichnet_nur_bei_aenderung() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const s = schreiber();
    const griff = m.anmelden('probe-ebene', s.ebene);
    await tick(500);
    const bei = haus.buehne.kinder.map((k) => k.attribute['data-hp-ebene'] || k.tag + '.' + [...k.klassen].join('.'));
    const nachDem = s.zeichnungen.length;
    await tick(5000);
    const ruhend = s.zeichnungen.length;
    haus.viewer.viewKey[0] = 1;
    anstossen();
    await tick(100);
    const bewegt = s.zeichnungen.length;
    haus.viewer.floorId = 'og';
    anstossen();
    await tick(100);
    const etagenwechsel = s.zeichnungen.length;
    griff.neu();
    await tick(100);
    return {
      reihenfolge: bei,
      zeigerEreignisse: griff.wurzel.style.cssText,
      nachDem,
      ruhend,
      bewegt,
      etagenwechsel,
      nachNeu: s.zeichnungen.length,
      erster: s.zeichnungen[0],
      gehaengt: s.gehaengt,
    };
  },

  async ebene_schichten() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    m.anmelden('vorn', schreiber().ebene);
    m.anmelden('hinten', { ...schreiber().ebene, schicht: 'hinter' });
    m.anmelden('oben', { ...schreiber().ebene, schicht: 'oben' });
    await tick(300);
    return haus.buehne.kinder.map((k) => k.attribute['data-hp-ebene'] || [...k.klassen].join('.'));
  },

  async ebene_ueberlebt_editor_nach_3d() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const s = schreiber();
    const griff = m.anmelden('probe-ebene', s.ebene);
    const knopf = m.dockKnopf('probe-knopf', { name: 'Probe' });
    await tick(500);
    const vorher = { an: griff.wurzel.parentNode === haus.buehne, dock: haus.dock.kinder.length, zeichnungen: s.zeichnungen.length };
    // Editor: Ansicht, Bühne und Dock werden zerstört und neu gebaut.
    const altBuehne = haus.buehne;
    const altDock = haus.dock;
    haus.panel.shadowRoot.querySelector('fp3d-view3d').remove();
    altDock.remove();
    await tick(400);
    const dazwischen = { buehne: m.diagnose().buehneDa, sichtbar: m.sichtbar() };
    haus.baueAnsicht();
    haus.dock = knoten('div', 'fp3d-overlay');
    haus.panel.shadowRoot.append(haus.dock);
    await tick(800);
    return {
      vorher,
      dazwischen,
      nachher: {
        anNeuer: griff.wurzel.parentNode === haus.buehne,
        nichtAnAlter: griff.wurzel.parentNode !== altBuehne,
        dockNeu: haus.dock.kinder.length,
        dockAlt: altDock.kinder.length,
        zeichnungen: s.zeichnungen.length,
        gehaengt: s.gehaengt,
        knopfDa: Boolean(knopf.element.parentNode),
      },
    };
  },

  async ebene_folgt_der_etage_mit_dem_ist_wert() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const s = schreiber();
    m.anmelden('probe-ebene', s.ebene);
    await tick(300);
    // NeonPlan wählt das OG: das Ziel springt sofort, die Etage gleitet.
    haus.viewer.floorId = 'og';
    haus.viewer.ziel = { eg: -0.4, og: 8.6 };
    const verlauf = [];
    for (let i = 0; i < 40; i += 1) {
      const og = haus.viewer.floors[1];
      og.group.position.y += (8.6 - og.group.position.y) * 0.15;
      haus.viewer.floors[0].group.position.y += (-0.4 - haus.viewer.floors[0].group.position.y) * 0.15;
      haus.viewer.viewKey[0] += 0.001; // die Kamera schwenkt mit
      anstossen();
      await tick(16);
      const z = s.zeichnungen[s.zeichnungen.length - 1];
      verlauf.push({ ist: og.group.position.y, basis: z.basis, ruhig: z.ruhig });
    }
    haus.viewer.floors[1].group.position.y = 8.6;
    haus.viewer.floors[0].group.position.y = -0.4;
    haus.viewer.viewKey[0] += 0.001;
    anstossen();
    await tick(100);
    const am_ende = s.zeichnungen[s.zeichnungen.length - 1];
    return {
      gleichAmIst: verlauf.every((v) => Math.abs(v.ist - v.basis) < 1e-9),
      spruenge: verlauf.filter((v) => Math.abs(v.basis - 8.6) < 1e-9).length,
      erstesRuhig: verlauf[0].ruhig,
      amEnde: am_ende,
    };
  },

  async alle_etagen_heisst_keine_etage() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const s = schreiber();
    m.anmelden('probe-ebene', s.ebene);
    await tick(300);
    const mitEtage = s.zeichnungen[s.zeichnungen.length - 1].etage;
    haus.viewer.floorId = null;
    anstossen();
    await tick(100);
    const alle = s.zeichnungen[s.zeichnungen.length - 1].etage;
    // Ein Haus mit einer einzigen Etage: dort gibt es kein «Alle Etagen».
    haus.viewer.floors = [haus.viewer.floors[0]];
    anstossen();
    await tick(100);
    const einzige = s.zeichnungen[s.zeichnungen.length - 1].etage;
    return { mitEtage, alle, einzige };
  },

  async ein_fehlendes_feld_schaltet_die_ebenen_still_ab() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const s = schreiber();
    m.anmelden('probe-ebene', s.ebene);
    await tick(300);
    const vorher = s.zeichnungen.length;
    const gesichert = haus.viewer.floors;
    delete haus.viewer.floors; // eine aufgefrischte Fassung hat das Feld umbenannt
    haus.viewer.viewKey[0] = 1;
    anstossen();
    await tick(2000);
    const waehrend = {
      zeichnungen: s.zeichnungen.length - vorher,
      aufgeraeumt: [...s.aufgeraeumt],
      abgeschaltet: m.diagnose().abgeschaltet,
      warnungen: warnungen.length,
    };
    // Auch ein zweites Mal fehlt es: keine weitere Meldung, keine Zeichnung.
    haus.viewer.viewKey[0] = 2;
    anstossen();
    await tick(2000);
    const spaeter = { warnungen: warnungen.length, zeichnungen: s.zeichnungen.length - vorher };
    haus.viewer.floors = gesichert;
    haus.viewer.viewKey[0] = 3;
    anstossen();
    await tick(500);
    return { waehrend, spaeter, erholt: { abgeschaltet: m.diagnose().abgeschaltet, zeichnungen: s.zeichnungen.length - vorher } };
  },

  async die_probe_nennt_jedes_der_acht_felder() {
    const aus = {};
    const felder = (await lade()).PROBE_FELDER;
    for (const feld of felder) {
      const m = await lade();
      const haus = neuesHaus();
      m.start(werkzeugFuer(haus));
      const s = schreiber();
      m.anmelden('probe-ebene', s.ebene);
      await tick(300);
      const vor = s.zeichnungen.length;
      delete haus.viewer[feld];
      anstossen();
      await tick(1500);
      aus[feld] = { abgeschaltet: m.diagnose().abgeschaltet, neueZeichnungen: s.zeichnungen.length - vor, aufgeraeumt: [...s.aufgeraeumt] };
      m.ende('test');
      haus.panel.remove();
    }
    return aus;
  },

  async eine_ebene_mit_eigenem_fehlenden_feld_sperrt_nur_sich() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const a = schreiber();
    const b = schreiber();
    m.anmelden('braucht-mehr', { ...a.ebene, braucht: ['weather'] });
    m.anmelden('braucht-nichts', b.ebene);
    await tick(500);
    return { a: a.zeichnungen.length, b: b.zeichnungen.length > 0, aAufgeraeumt: a.aufgeraeumt, gesperrt: m.diagnose().ebenenGesperrt };
  },

  async im_verborgenen_rahmen_gibt_es_null_arbeit() {
    const m = await lade();
    const haus = neuesHaus();
    const anfragen = [];
    m.start(werkzeugFuer(haus, anfragen));
    const s = schreiber();
    m.anmelden('probe-ebene', s.ebene);
    let takte = 0;
    m.takt('probe-takt', 5000, async () => {
      takte += 1;
      await m.anfrage('stand');
    });
    haus.buehne.rechteck = { width: 0, height: 0 }; // display:none: keine Fläche
    await tick(60_000);
    const verborgen = { zeichnungen: s.zeichnungen.length, takte, anfragen: anfragen.length, sichtbar: m.sichtbar(), schritte: m.diagnose().zaehler.schritte };
    // Gegenprobe: derselbe Aufbau, aber sichtbar.
    haus.buehne.rechteck = { width: 800, height: 600 };
    await tick(60_000);
    const sichtbar = { zeichnungen: s.zeichnungen.length, takte, anfragen: anfragen.length, sichtbar: m.sichtbar() };
    return { verborgen, sichtbar };
  },

  async nicht_sichtbar_ist_jede_der_drei_ursachen() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    let takte = 0;
    m.takt('probe-takt', 1000, () => {
      takte += 1;
    });
    await tick(200);
    const io = beobachter.io.find((x) => x.ziele.size);
    io.melde(true);
    await tick(3000);
    const sichtbarLaeuft = { takte, sichtbar: m.sichtbar() };
    const mass = (name) => ({ name, takte, sichtbar: m.sichtbar() });
    const ergebnisse = [];
    // 1) der Reiter ist verdeckt
    dok.visibilityState = 'hidden';
    let vor = takte;
    await tick(10_000);
    ergebnisse.push({ ursache: 'hidden', neu: takte - vor, sichtbar: m.sichtbar() });
    dok.visibilityState = 'visible';
    // 2) der IntersectionObserver sieht die Bühne nicht
    io.melde(false);
    vor = takte;
    await tick(10_000);
    ergebnisse.push({ ursache: 'ausserhalb', neu: takte - vor, sichtbar: m.sichtbar() });
    io.melde(true);
    // 3) keine Fläche
    haus.buehne.rechteck = { width: 0, height: 0 };
    vor = takte;
    await tick(10_000);
    ergebnisse.push({ ursache: 'keine-flaeche', neu: takte - vor, sichtbar: m.sichtbar() });
    haus.buehne.rechteck = { width: 800, height: 600 };
    vor = takte;
    await tick(10_000);
    ergebnisse.push({ ursache: 'wieder-sichtbar', neu: takte - vor, sichtbar: m.sichtbar() });
    return { sichtbarLaeuft, ergebnisse, mass: mass('x') };
  },

  async der_taktgeber_haelt_jeden_takt_ein_und_startet_keinen_doppelt() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const zaehlt = { kamera: 0, bildschirm: 0, wetter: 0, klang: 0, haengend: 0, wirft: 0 };
    m.takt('kamera', 5000, () => void (zaehlt.kamera += 1));
    m.takt('bildschirm', 15_000, () => void (zaehlt.bildschirm += 1));
    m.takt('wetter', 120_000, () => void (zaehlt.wetter += 1));
    let offen = false;
    m.takt('klang', () => (offen ? 5000 : 30_000), () => void (zaehlt.klang += 1));
    // Ein Auftrag, dessen Antwort nie kommt: wird nicht zum zweiten Mal gestartet.
    m.takt('haengend', 1000, () => {
      zaehlt.haengend += 1;
      return new Promise(() => {});
    });
    m.takt('wirft', 1000, () => {
      zaehlt.wirft += 1;
      throw new Error('kaputt');
    });
    await tick(60_000);
    const nach60 = { ...zaehlt };
    offen = true;
    const klangVor = zaehlt.klang;
    await tick(60_000);
    return { nach60, klangOffen: zaehlt.klang - klangVor, schritteGesamt120s: m.diagnose().zaehler.schritte };
  },

  async ein_takt_laesst_sich_aendern_und_abmelden() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    let n = 0;
    const griff = m.takt('probe-takt', 5000, () => void (n += 1));
    await tick(20_000);
    const langsam = n;
    griff.aendern(1000);
    n = 0;
    await tick(10_000);
    const schnell = n;
    griff.abmelden();
    n = 0;
    await tick(10_000);
    return { langsam, schnell, nachAbmelden: n, diagnose: m.diagnose(), zeitgeber: zeitgeber.size, bilder: bilder.size };
  },

  async ruhende_ansicht_haelt_die_schleife_im_langsamen_takt() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const s = schreiber();
    m.anmelden('probe-ebene', s.ebene);
    await tick(2000);
    const vor = m.diagnose().zaehler.schritte;
    await tick(10_000);
    const nach = m.diagnose().zaehler.schritte;
    return { schritteIn10s: nach - vor, zeichnungen: s.zeichnungen.length };
  },

  async abmelden_raeumt_alles_auf_und_haelt_die_schleife_an() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const s = schreiber();
    m.anmelden('probe-ebene', s.ebene);
    let takte = 0;
    m.takt('probe-takt', 1000, () => void (takte += 1));
    const knopf = m.dockKnopf('probe-knopf', { name: 'Probe' });
    m.blobMerken('blob:a');
    m.blobMerken('blob:b');
    m.ablage('bilder').set('k1', 'blob:a');
    m.ablage('verlaeufe').set('k1', [1, 2, 3]);
    await tick(3000);
    const vor = {
      blobs: m.diagnose().blobs,
      ablageGroesse: m.ablage('bilder').size + m.ablage('verlaeufe').size,
      wurzel: haus.buehne.kinder.length,
      dock: haus.dock.kinder.length,
      hoerer: anzahlHoerer(),
      takte,
    };
    m.ruhen('pause');
    const gleich = {
      freigegeben: [...freigaben],
      blobs: m.diagnose().blobs,
      ablageGroesse: m.ablage('bilder').size + m.ablage('verlaeufe').size,
      aufgeraeumt: [...s.aufgeraeumt],
      wurzel: haus.buehne.kinder.filter((k) => k.attribute['data-hp-ebene']).length,
      dock: haus.dock.kinder.length,
      hoerer: anzahlHoerer(),
      zeitgeber: zeitgeber.size,
      bilder: bilder.size,
      laeuft: m.diagnose().laeuft,
      sichtbar: m.sichtbar(),
    };
    const tVor = takte;
    const zVor = s.zeichnungen.length;
    await tick(30_000);
    const still = { takte: takte - tVor, zeichnungen: s.zeichnungen.length - zVor };
    // Der Zugang kommt wieder: Ebene hängt neu, Takt und Knopf laufen.
    m.weiter();
    await tick(3000);
    const wieder = {
      wurzel: haus.buehne.kinder.filter((k) => k.attribute['data-hp-ebene']).length,
      dock: haus.dock.kinder.length,
      takte: takte - tVor,
      zeichnungen: s.zeichnungen.length - zVor,
      knopfDa: Boolean(knopf.element.parentNode),
    };
    return { vor, gleich, still, wieder };
  },

  async abmelden_ist_endgueltig_und_spaetere_anmeldungen_tun_nichts() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const s = schreiber();
    m.anmelden('probe-ebene', s.ebene);
    let takte = 0;
    m.takt('probe-takt', 1000, () => void (takte += 1));
    m.dockKnopf('probe-knopf', { name: 'Probe' });
    m.blobMerken('blob:a');
    await tick(2000);
    m.ende('abgemeldet');
    const d = m.diagnose();
    const nach = {
      beendet: d.beendet,
      ebenen: d.ebenen,
      takte: d.takte,
      knoepfe: d.knoepfe,
      blobs: d.blobs,
      freigegeben: [...freigaben],
      aufgeraeumt: [...s.aufgeraeumt],
      hoerer: anzahlHoerer(),
      zeitgeber: zeitgeber.size,
      bilder: bilder.size,
      dock: haus.dock.kinder.length,
      wurzeln: haus.buehne.kinder.filter((k) => k.attribute['data-hp-ebene']).length,
    };
    const spaeter = schreiber();
    const neu = m.anmelden('neue-ebene', spaeter.ebene);
    const t = m.takt('neuer-takt', 1000, () => void (takte += 1));
    const k = m.dockKnopf('neuer-knopf', { name: 'Neu' });
    m.weiter();
    const tVor = takte;
    await tick(10_000);
    return {
      nach,
      neueWurzel: neu.wurzel,
      neuerKnopf: k.element,
      taktGriff: typeof t.abmelden,
      nochNichtsDa: { takte: takte - tVor, zeichnungen: spaeter.zeichnungen.length, diagnose: m.diagnose().ebenen.length + m.diagnose().takte.length + m.diagnose().knoepfe.length },
      zeitgeber: zeitgeber.size,
    };
  },

  async blobs_lassen_sich_einzeln_freigeben_und_doppelt_ist_harmlos() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    m.blobMerken('blob:a');
    m.blobFreigeben('blob:a');
    m.blobFreigeben('blob:a');
    m.blobFreigeben('blob:unbekannt');
    return { freigaben: [...freigaben], blobs: m.diagnose().blobs };
  },

  async eine_ebene_die_immer_wirft_wird_abgemeldet_die_uebrigen_laufen() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const boese = schreiber({ wirft: true });
    const brav = schreiber();
    m.anmelden('boese-ebene', boese.ebene);
    m.anmelden('brave-ebene', brav.ebene);
    await tick(500);
    for (let i = 1; i <= 3; i += 1) {
      haus.viewer.viewKey[0] = i;
      anstossen();
      await tick(200);
    }
    await tick(500);
    return { ebenen: m.diagnose().ebenen, bravZeichnungen: brav.zeichnungen.length, boeseAufgeraeumt: boese.aufgeraeumt };
  },

  async ein_wurf_in_einer_ebene_wird_beim_naechsten_bild_wiederholt() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const s = schreiber({ wirft: true });
    m.anmelden('probe-ebene', s.ebene);
    await tick(20);
    s.wirft = false;
    await tick(500);
    return { ebenen: m.diagnose().ebenen, zeichnungen: s.zeichnungen.length };
  },

  async das_dock_ist_leer_unsichtbar_und_haengt_im_overlay_von_neonplan() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    let getippt = 0;
    const s = schreiber();
    m.anmelden('probe-ebene', s.ebene);
    await tick(300);
    const ohneKnopf = { kinder: haus.dock.kinder.length };
    const griff = m.dockKnopf('probe-knopf', { name: 'Probe', titel: 'Hinweis', beiTipp: () => void (getippt += 1) });
    await tick(300);
    const gruppe = haus.dock.kinder[0];
    const aus = {
      ohneKnopf,
      imOverlay: gruppe && gruppe.attribute['data-hp-dock'] === '1',
      sichtbarMitKnopf: gruppe.style.display,
      aufschrift: gruppe.kinder.map((k) => k.textContent),
      ariaLabel: gruppe.attribute['aria-label'],
      stil: gruppe.style.cssText,
      ort: m.diagnose().dockOrt,
      titel: griff.element.title,
    };
    griff.element.klick();
    griff.aktiv(true);
    aus.getippt = getippt;
    aus.aktiv = griff.element.attribute['aria-pressed'];
    griff.entfernen();
    await tick(100);
    aus.nachEntfernen = gruppe.style.display;
    aus.knoepfe = m.diagnose().knoepfe;
    return aus;
  },

  async ohne_overlay_von_neonplan_haengt_eine_eigene_leiste_in_der_buehne() {
    const m = await lade();
    const haus = neuesHaus();
    haus.dock.remove();
    m.start(werkzeugFuer(haus));
    m.dockKnopf('probe-knopf', { name: 'Probe' });
    await tick(500);
    const gruppe = haus.buehne.kinder.find((k) => k.attribute['data-hp-dock']);
    return { ort: m.diagnose().dockOrt, vorhanden: Boolean(gruppe), stil: gruppe ? gruppe.style.cssText : '' };
  },

  async das_dock_haengt_auch_wenn_das_haus_verborgen_ist() {
    const m = await lade();
    const haus = neuesHaus();
    haus.buehne.rechteck = { width: 0, height: 0 };
    m.start(werkzeugFuer(haus));
    m.dockKnopf('probe-knopf', { name: 'Probe' });
    await tick(2000);
    return { imDock: haus.dock.kinder.length };
  },

  async fenster_am_selben_platz_schliessen_sich_gegenseitig() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const zu = { a: 0, b: 0, c: 0 };
    const a = m.fensterGruppe('fenster-a', () => void (zu.a += 1));
    const b = m.fensterGruppe('fenster-b', () => void (zu.b += 1));
    m.fensterGruppe('fenster-c', () => {
      zu.c += 1;
      throw new Error('hängt');
    });
    a.geoeffnet();
    const nachA = { ...zu };
    b.geoeffnet();
    const nachB = { ...zu };
    // Ein abgemeldetes Fenster wird nicht mehr gerufen.
    b.abmelden();
    a.geoeffnet();
    const nachAbmelden = { ...zu };
    const wirft = (fn) => {
      try {
        fn();
        return false;
      } catch (fehler) {
        return String(fehler.message);
      }
    };
    const abgelehnt = [wirft(() => m.fensterGruppe('Gross', () => {})), wirft(() => m.fensterGruppe('fenster-d', null))];
    // Das Ende der Hilfe leert die Liste: danach ruft nichts mehr irgendetwas.
    m.ende('abgemeldet');
    const vorEnde = { ...zu };
    a.geoeffnet();
    return { nachA, nachB, nachAbmelden, abgelehnt, nachEnde: { a: zu.a - vorEnde.a, b: zu.b - vorEnde.b, c: zu.c - vorEnde.c } };
  },

  async ungueltige_namen_und_ebenen_werden_abgelehnt() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const wirft = (fn) => {
      try {
        fn();
        return false;
      } catch (fehler) {
        return String(fehler.message);
      }
    };
    return {
      grossgeschrieben: wirft(() => m.anmelden('Gross', { zeichnen() {} })),
      leer: wirft(() => m.anmelden('', { zeichnen() {} })),
      ohneZeichnen: wirft(() => m.anmelden('probe-ebene', {})),
      takt: wirft(() => m.takt('A b', 1000, () => {})),
      taktOhneFunktion: wirft(() => m.takt('probe-takt', 1000, null)),
      knopf: wirft(() => m.dockKnopf('X', { name: 'x' })),
      knopfOhneName: wirft(() => m.dockKnopf('probe-knopf', { name: ' ' })),
    };
  },

  async der_speicher_kennt_nur_schluessel_aus_der_festen_liste() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const wirft = (fn) => {
      try {
        fn();
        return false;
      } catch (fehler) {
        return String(fehler.message);
      }
    };
    return {
      liste: [...m.SPEICHER_SCHLUESSEL],
      lesen: wirft(() => m.lesen('homepilot.settings')),
      speichern: wirft(() => m.speichern('irgendwas', 1)),
    };
  },

  async anfragen_gehen_nur_ueber_das_werkzeug_der_bruecke() {
    const m = await lade();
    const haus = neuesHaus();
    const anfragen = [];
    const ohneStart = await m.anfrage('stand').then(() => 'lief', (f) => String(f.message));
    m.start(werkzeugFuer(haus, anfragen));
    await m.anfrage('stand', { frist: 1000 });
    return { ohneStart, anfragen, zaehler: m.diagnose().zaehler.anfragen };
  },

  async eine_zweite_start_meldung_aendert_das_werkzeug_nicht() {
    const m = await lade();
    const haus = neuesHaus();
    const a = [];
    const b = [];
    m.start(werkzeugFuer(haus, a));
    m.start(werkzeugFuer(haus, b));
    await m.anfrage('stand');
    return { a: a.length, b: b.length };
  },

  async eine_ebene_vor_dem_start_wartet_und_laeuft_dann_an() {
    const m = await lade();
    const haus = neuesHaus();
    const s = schreiber();
    m.anmelden('probe-ebene', s.ebene);
    await tick(1000);
    const vorher = { zeichnungen: s.zeichnungen.length, zeitgeber: zeitgeber.size, bilder: bilder.size };
    m.start(werkzeugFuer(haus));
    await tick(500);
    return { vorher, nachher: s.zeichnungen.length };
  },

  async die_letzte_ebene_abmelden_stoppt_die_schleife_und_die_hoerer() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const griff = m.anmelden('probe-ebene', schreiber().ebene);
    await tick(500);
    const laeuft = { hoerer: anzahlHoerer(), laeuft: m.diagnose().laeuft };
    griff.abmelden();
    await tick(1000);
    return { laeuft, danach: { hoerer: anzahlHoerer(), laeuft: m.diagnose().laeuft, zeitgeber: zeitgeber.size, bilder: bilder.size }, kinder: haus.buehne.kinder.length };
  },

  async ein_werfender_takt_haelt_die_schleife_und_die_ebenen_nicht_an() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const s = schreiber();
    m.anmelden('probe-ebene', s.ebene);
    let gut = 0;
    // Die Zeit, die `ms` liefert, ist Code der Erweiterung - und wirft.
    m.takt('boese', () => {
      throw new Error('ms wirft');
    }, () => {});
    m.takt('gut', 1000, () => void (gut += 1));
    await tick(500);
    const vorher = s.zeichnungen.length;
    haus.viewer.viewKey[0] = 7;
    anstossen();
    await tick(500);
    await tick(5000);
    const d = m.diagnose();
    return { vorher, nachher: s.zeichnungen.length, gut, fehler: d.zaehler.fehler, laeuft: d.laeuft, schritte: d.zaehler.schritte };
  },

  async ein_wurf_beim_anhaengen_trifft_nur_diese_ebene() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    // NeonPlan hat die Knoten anders verschachtelt: `insertBefore` wirft für die eine Wurzel.
    const echt = haus.buehne.insertBefore.bind(haus.buehne);
    haus.buehne.insertBefore = (neu, vor) => {
      if (neu.attribute['data-hp-ebene'] === 'boese-ebene') throw new Error('NotFoundError');
      return echt(neu, vor);
    };
    const boese = schreiber();
    const brav = schreiber();
    m.anmelden('boese-ebene', boese.ebene);
    m.anmelden('brave-ebene', brav.ebene);
    await tick(1000);
    haus.viewer.viewKey[0] = 3;
    anstossen();
    await tick(500);
    const d = m.diagnose();
    return { ebenen: d.ebenen, bravZeichnungen: brav.zeichnungen.length, boeseZeichnungen: boese.zeichnungen.length, boeseAufgeraeumt: boese.aufgeraeumt, laeuft: d.laeuft, fehler: d.zaehler.fehler };
  },

  async ein_wurf_im_zeichnen_haelt_die_schleife_nicht_an_und_wird_nachgeholt() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const s = schreiber();
    m.anmelden('probe-ebene', s.ebene);
    await tick(500);
    const vorher = s.zeichnungen.length;
    // Die Fläche der Bühne wird in jedem Schritt dreimal gelesen (Sichtbar-Prüfung,
    // Stempel, Zeichnen): Der dritte Zugriff wirft - ausserhalb jeder Ebene, nach dem
    // Stempel, den der Schritt schon als «gesehen» gemerkt hat.
    const echt = haus.buehne.getBoundingClientRect.bind(haus.buehne);
    let werfen = false;
    let zugriffe = 0;
    haus.buehne.getBoundingClientRect = () => {
      zugriffe += 1;
      if (werfen && zugriffe % 3 === 0) throw new Error('Fläche wirft');
      return echt();
    };
    werfen = true;
    haus.viewer.viewKey[0] = 9; // die Ansicht ändert sich - und der Schritt wirft
    anstossen();
    await tick(1500);
    const waehrend = { zeichnungen: s.zeichnungen.length, laeuft: m.diagnose().laeuft, fehler: m.diagnose().zaehler.fehler };
    werfen = false;
    await tick(1500);
    return { vorher, waehrend, danach: s.zeichnungen.length, laeuft: m.diagnose().laeuft };
  },

  async eine_ebene_die_im_zeichnen_neu_ruft_bekommt_keinen_zweiten_wecker() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    // Eine Ebene, die sich in ihrem eigenen `zeichnen` neu anstösst (sie hat
    // beim Zeichnen etwas gefunden, das erst im nächsten Bild stimmt): `neu()`
    // trägt mitten im Schritt schon einen Wecker ein - der Schritt darf danach
    // keinen zweiten danebenlegen, sonst bliebe der erste herrenlos im Zeitgeber.
    let griff = null;
    let noch = 12;
    const s = schreiber();
    const echt = s.ebene.zeichnen;
    s.ebene.zeichnen = (z) => {
      echt(z);
      if (noch > 0) {
        noch -= 1;
        griff.neu();
      }
    };
    griff = m.anmelden('probe-ebene', s.ebene);
    let hoechstens = 0;
    for (let i = 0; i < 60; i += 1) {
      await tick(16);
      hoechstens = Math.max(hoechstens, zeitgeber.size + bilder.size);
    }
    const d = m.diagnose();
    return { zeichnungen: s.zeichnungen.length, hoechstens, laeuft: d.laeuft };
  },

  async kein_takt_tickt_schneller_als_einmal_je_sekunde() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const z = { null: 0, funktion: 0, aendern: 0 };
    m.takt('null-takt', 0, () => void (z.null += 1));
    m.takt('funktions-takt', () => 5, () => void (z.funktion += 1));
    const griff = m.takt('aender-takt', 5000, () => void (z.aendern += 1));
    await tick(1500);
    griff.aendern(1);
    z.aendern = 0;
    await tick(10_000);
    return z;
  },

  async dieselbe_ebene_zweimal_anmelden_ersetzt_die_erste() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const a = schreiber();
    const b = schreiber();
    const griffA = m.anmelden('probe-ebene', a.ebene);
    await tick(300);
    const wurzelA = griffA.wurzel;
    m.anmelden('probe-ebene', b.ebene);
    await tick(300);
    haus.viewer.viewKey[0] = 1;
    anstossen();
    await tick(300);
    const wurzeln = haus.buehne.kinder.filter((k) => k.attribute['data-hp-ebene'] === 'probe-ebene');
    return {
      ebenen: m.diagnose().ebenen,
      aAufgeraeumt: a.aufgeraeumt,
      aNachher: a.zeichnungen.length,
      bZeichnungen: b.zeichnungen.length,
      wurzeln: wurzeln.length,
      alteWurzelDa: wurzeln.includes(wurzelA),
    };
  },

  async ruhen_setzt_haengende_takte_zurueck_damit_weiter_sie_wieder_startet() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    let n = 0;
    // Eine Antwort, die nie kommt (der Zugang pausierte mitten in der Anfrage).
    m.takt('haengend', 1000, () => {
      n += 1;
      return new Promise(() => {});
    });
    await tick(5000);
    const vorRuhen = n;
    m.ruhen('pause');
    m.weiter();
    await tick(5000);
    return { vorRuhen, nachWeiter: n };
  },

  async ein_zeigerereignis_weckt_die_schlafende_schleife() {
    const m = await lade();
    const haus = neuesHaus();
    m.start(werkzeugFuer(haus));
    const s = schreiber();
    m.anmelden('probe-ebene', s.ebene);
    await tick(3000);
    const ruhig = m.diagnose().zaehler.schritte;
    haus.viewer.viewKey[0] = 5;
    for (const f of hoerer.fenster.pointermove || []) f({});
    await tick(40);
    return { zeichnungenNachWecken: s.zeichnungen.length, schritteGewonnen: m.diagnose().zaehler.schritte - ruhig, arten: Object.keys(hoerer.fenster).sort() };
  },
};

const lauf = szenen[szene];
if (!lauf) {
  console.log(JSON.stringify({ fehler: `Unbekannte Szene: ${szene}`, szenen: Object.keys(szenen) }));
  process.exit(2);
}
try {
  const ergebnis = await lauf();
  process.stdout.write(`${JSON.stringify(ergebnis)}\n`);
  process.exit(0);
} catch (fehler) {
  process.stdout.write(`${JSON.stringify({ ausnahme: String(fehler && fehler.stack ? fehler.stack : fehler) })}\n`);
  process.exit(1);
}
