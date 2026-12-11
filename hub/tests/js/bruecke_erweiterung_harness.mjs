// Prüfstand für den Weg der Erweiterungen in hub/homepilot/haus3d/bruecke.js
// (Punkt 784): `erweiterungPfadGueltig`, `erweiterungAnfragen` und was die
// Brücke an den geladenen Erweiterungen auslöst, wenn der Hub mit 401, 403
// oder 429 antwortet. Die Brücke läuft wie in test_haus3d_paket.py in einer
// nachgestellten Seite (ein `new Function` um den Quelltext bis zum Anlauf
// `start();`), mit gefälschtem `fetch`. Aufruf:
//   node bruecke_erweiterung_harness.mjs <bruecke.js> <szene> [json]
// Ergebnis: eine Zeile JSON auf stdout.

import { readFileSync } from 'node:fs';

const [, , pfad, szene, eingabe] = process.argv;
const quelle = readFileSync(pfad, 'utf8');
const schnitt = quelle.lastIndexOf('\nstart();');
if (schnitt < 0) throw new Error('Der Anlauf «start();» fehlt am Ende der Brücke');

class Ding {
  constructor() {
    this.kinder = [];
    this.eltern = null;
    this.textContent = '';
  }
  set hidden(_wert) {}
  get hidden() {
    return false;
  }
  append(...neue) {
    for (const k of neue) {
      k.eltern = this;
      this.kinder.push(k);
    }
  }
  prepend(...neue) {
    this.append(...neue);
  }
  replaceChildren(...neue) {
    this.kinder = [];
    this.append(...neue);
  }
  remove() {}
  addEventListener() {}
  removeEventListener() {}
  setAttribute() {}
  focus() {}
}
const orte = {};
const speicher = () => {
  const karte = new Map();
  return {
    getItem: (k) => (karte.has(k) ? karte.get(k) : null),
    setItem: (k, w) => void karte.set(k, String(w)),
    removeItem: (k) => void karte.delete(k),
  };
};
const fenster = { open: () => null, addEventListener() {}, removeEventListener() {} };
fenster.self = fenster;
fenster.top = fenster;
const anfragen = [];
// Was der Hub auf welchen Pfad antwortet: {status, koerper, kopf}.
let hub = () => ({ status: 200, koerper: { ok: true } });
const welt = {
  window: fenster,
  location: { href: 'http://hub.test:8080/haus3d/', origin: 'http://hub.test:8080', pathname: '/haus3d/', search: '', hash: '' },
  document: {
    getElementById: (id) => (orte[id] = orte[id] || new Ding()),
    createElement: () => new Ding(),
    addEventListener() {},
    visibilityState: 'visible',
    hasFocus: () => false,
    activeElement: null,
    body: new Ding(),
  },
  navigator: { maxTouchPoints: 0 },
  history: { replaceState() {} },
  sessionStorage: speicher(),
  localStorage: speicher(),
  customElements: { define() {}, get() {} },
  HTMLElement: class {},
  HTMLAnchorElement: class {},
  WebSocket: class {},
  requestAnimationFrame: (tun) => tun(),
  setTimeout: () => 0,
  clearTimeout: () => {},
  fetch: async (adresse, wahl) => {
    const frage = { adresse: String(adresse), kopf: wahl.headers };
    anfragen.push(frage);
    const antwort = hub(frage);
    if (antwort === null) throw new TypeError('Failed to fetch');
    return {
      status: antwort.status,
      headers: { get: (name) => (antwort.kopf || {})[name] ?? null },
      json: async () => antwort.koerper ?? {},
      blob: async () => ({ size: 0, type: '' }),
    };
  },
};
const heraus =
  'erweiterungPfadGueltig, erweiterungAnfragen, erweiterungen, ERWEITERUNG_ZUGANG, ' +
  'alsZugang: (neu) => { zugang = neu; }';
// Jede Szene und jeder Fall bekommt eine frische Brücke: `ende` und die Bremse
// sind Zustand des Moduls, und ein 401 beendet sie für den Rest des Laufs.
const frisch = () =>
  new Function(...Object.keys(welt), `${quelle.slice(0, schnitt)}\nreturn { ${heraus} };`)(...Object.values(welt));
let b = frisch();

const lassen = () => new Promise((fertig) => setImmediate(fertig));

/** Eine Erweiterung, die aufschreibt, was die Brücke ihr sagt. */
function schreiber() {
  const rufe = [];
  b.erweiterungen.set('probe', {
    ruhen: (grund) => rufe.push(['ruhen', grund]),
    ende: (grund) => rufe.push(['ende', grund]),
    weiter: () => rufe.push(['weiter']),
  });
  return rufe;
}

const szenen = {
  pfade() {
    return Object.fromEntries(JSON.parse(eingabe).map((p) => [p, b.erweiterungPfadGueltig(p)]));
  },

  async abgewiesene_pfade_erreichen_den_hub_nie() {
    const aus = {};
    for (const p of JSON.parse(eingabe)) {
      try {
        await b.erweiterungAnfragen(p);
        aus[p] = 'ok';
      } catch (fehler) {
        aus[p] = fehler.name;
      }
    }
    return { aus, anfragen: anfragen.length };
  },

  async eine_absage_auf_den_aufruf_wirkt_wie_im_ganzen_haus() {
    const ergebnisse = {};
    const fall = async (name, antwortAufRuf, antwortAufStand = { status: 200 }) => {
      anfragen.length = 0;
      b = frisch();
      b.alsZugang({ token: 'geheim', url: 'http://hub.test:8080', quelle: 'app' });
      const rufe = schreiber();
      hub = (frage) => (frage.adresse.endsWith('/stand') ? antwortAufStand : antwortAufRuf);
      const antwort = await b.erweiterungAnfragen('kamera/x');
      for (let i = 0; i < 6; i += 1) await lassen();
      ergebnisse[name] = { status: antwort.status, rufe, adressen: anfragen.map((f) => f.adresse.replace('http://hub.test:8080', '')) };
    };
    await fall('ok', { status: 200 });
    await fall('fehler_409', { status: 409, koerper: { detail: 'nicht jetzt' } });
    // 401: Die Brücke sieht am Stand nach - und ist es dort auch, ist der Zutritt weg.
    await fall('401_und_stand_401', { status: 401 }, { status: 401 });
    await fall('401_aber_stand_gut', { status: 401 });
    // 403 auch auf den Stand (Gäste): Der Zutritt ist endgültig weg.
    await fall('403_und_stand_403', { status: 403, koerper: { detail: 'Gäste nicht' } }, { status: 403, koerper: { detail: 'Gäste nicht' } });
    await fall('403_ohne_frist_stand_gut', { status: 403, koerper: { detail: 'nur Erwachsene' } });
    await fall('403_mit_frist', { status: 403, koerper: { detail: { message: 'später', gilt_ab: '2030-01-01T07:00:00' } } });
    await fall('429', { status: 429, kopf: { 'Retry-After': '30' } });
    return ergebnisse;
  },
};

const lauf = szenen[szene];
if (!lauf) {
  console.log(JSON.stringify({ fehler: `Unbekannte Szene: ${szene}`, szenen: Object.keys(szenen) }));
  process.exit(2);
}
try {
  process.stdout.write(`${JSON.stringify(await lauf())}\n`);
  process.exit(0);
} catch (fehler) {
  process.stdout.write(`${JSON.stringify({ ausnahme: String(fehler && fehler.stack ? fehler.stack : fehler) })}\n`);
  process.exit(1);
}
