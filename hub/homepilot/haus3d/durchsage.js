/**
 * 3D-Haus: die Durchsage (Punkt 788) - HomePilots eigene Fassung.
 *
 * Zimmer antippen, Satz antippen, der Lautsprecher im Zimmer spricht. Im Dock
 * («HomePilot») steht ein Knopf «Durchsage»; er öffnet ein Blatt mit dem Ziel
 * (Dieser Raum, Alle Zimmer, eine Etage, Wo sich etwas bewegt), den Sätzen, einem
 * eigenen Satz (nur wo der Hub eine lokale Stimme hat), der Lautstärke und einer
 * Zeile «Geht an: …», die vor dem Senden sagt, welche Lautsprecher drankommen und
 * welche Zimmer ausfallen. Das Zahnrad (nur, wer es darf) richtet Ruhezeit und
 * eigene Sätze je Zimmer ein; der Besitzer stellt dort «Kinder dürfen Durchsagen
 * machen».
 *
 * Was entscheidet der Hub, was die Seite? **Alles Entscheidbare der Hub**
 * (api/routes/haus3ddurchsage.py, core/haus3ddurchsage.py): wer darf, welche Boxen,
 * welche Zimmer ruhen, ob der Satz an Google ginge. Die Seite zeichnet, was kommt,
 * und rechnet die Zeile «Geht an: …» nur nach, damit man sie vor dem Tippen sieht -
 * gesendet wird, was der Hub entscheidet. Sie bietet nie an, was ihr ``darf`` verneint
 * (der Hub antwortet auf ein Zuviel mit 403, und die Brücke liest 403 hausweit als
 * «Zutritt prüfen»).
 *
 * Grenzen: Nur Google-Cast-Lautsprecher können eine Durchsage abspielen. Das Haus
 * weiss nicht, wer wo sitzt - «Wo sich etwas bewegt» heisst: dort hat sich zuletzt
 * etwas gerührt. Kein Mikrofon: Eine gesprochene Notiz gibt es in der App. Läuft auf
 * einem Lautsprecher Musik, wird sie unterbrochen und danach wiederhergestellt; sie
 * läuft nicht leiser weiter.
 *
 * Die Schleife, die Sichtbarkeitsprüfung, den Taktgeber und das Dock gibt es schon
 * (buehne.js). Hier läuft **kein** Zeitgeber im Leerlauf: Gefragt wird beim Öffnen des
 * Blatts und nach jedem Senden. Ein verborgener Rahmen macht null Anfragen und null
 * Zeichnungen. Das Blatt hängt an ``body`` (nicht an der Bühne): Es liegt über dem
 * Raumblatt von NeonPlan, unter den Meldungen der Brücke (z-index 900) und ihrer
 * Frage (1100) - und es ist **deckend**, sonst scheint auf dem Telefon der Text des
 * Raumblatts darunter durch (gemessen).
 *
 * Für spätere Stufen: das Ereignis ``homepilot:durchsage-oeffnen`` mit ``{ raum }``
 * (ein Zimmer des Hubs) öffnet das Blatt für dieses Zimmer.
 *
 * Alles, was sich entscheiden lässt, steht oben als reine Funktion (``export``, in
 * node mit der echten Datei geprüft: hub/tests/test_haus3d_durchsage.py).
 */

import { anmelden, anfrage, dockKnopf, fensterGruppe, lesen, sichtbar, speichern } from './buehne.js';

// ═════════════════════════════════════════════════════════════════════════
// 1. Reine Funktionen
// ═════════════════════════════════════════════════════════════════════════

/** Der Schlüssel im Browser-Speicher (steht in SPEICHER_SCHLUESSEL in buehne.js). */
export const SPEICHER_KEY = 'homepilot.haus3d.durchsage';

/** Die vier Stufen der Lautstärke, wie in der App. Der Hub nimmt nur diese. */
export const LAUTSTAERKEN = Object.freeze([30, 50, 70, 90]);
export const STANDARD_LAUTSTAERKE = 70;

/** So lange bleibt das Blatt nach einem erfolgreichen Senden offen, wenn niemand tippt (ms). */
export const SCHLIESST_NACH_MS = 5000;
/** Ein Blatt auf dem Wandgerät, das niemand berührt, schliesst sich nach so langer Zeit (ms). */
export const WAND_LEERLAUF_MS = 60000;
/** Höchstens so viele Zeichen im Feld für den eigenen Satz (wie der Hub). */
export const MAX_TEXT = 200;

/** Warum ein Zimmer ausfällt, in einem Wort. */
const GRUND_TEXT = Object.freeze({
  keine_box: 'kein Lautsprecher',
  ruhe: 'Ruhezeit',
  niemand: 'niemand dort',
});

/** Die Einstellung dieses Geräts (nur sie liegt im Browser; alles andere beim Hub). */
export function einstellungLesen(text) {
  const standard = { lautstaerke: STANDARD_LAUTSTAERKE, bleibt: false };
  if (typeof text !== 'string' || !text) return standard;
  let roh;
  try {
    roh = JSON.parse(text);
  } catch {
    return standard;
  }
  if (!roh || typeof roh !== 'object' || Array.isArray(roh)) return standard;
  return {
    lautstaerke: LAUTSTAERKEN.includes(roh.lautstaerke) ? roh.lautstaerke : STANDARD_LAUTSTAERKE,
    bleibt: roh.bleibt === true,
  };
}

export function einstellungSchreiben(einstellung) {
  return JSON.stringify({
    lautstaerke: LAUTSTAERKEN.includes(einstellung.lautstaerke) ? einstellung.lautstaerke : STANDARD_LAUTSTAERKE,
    bleibt: einstellung.bleibt === true,
  });
}

/** Die Lautstärken, die diese Person wählen darf (rein, testbar): nie über ``max_lautstaerke`` des Hubs. */
export function lautstaerkenFuer(daten) {
  const hoechstens = Number(daten && daten.max_lautstaerke);
  const stufen = Array.isArray(daten && daten.lautstaerken) ? daten.lautstaerken : LAUTSTAERKEN;
  return stufen.filter((stufe) => !Number.isFinite(hoechstens) || stufe <= hoechstens);
}

/** Die gewählte Lautstärke, auf eine erlaubte Stufe zurückgenommen (rein, testbar). */
export function lautstaerkeWaehlen(gewuenscht, daten) {
  const erlaubt = lautstaerkenFuer(daten);
  if (!erlaubt.length) return STANDARD_LAUTSTAERKE;
  if (erlaubt.includes(gewuenscht)) return gewuenscht;
  return erlaubt.includes(STANDARD_LAUTSTAERKE) ? STANDARD_LAUTSTAERKE : erlaubt[erlaubt.length - 1];
}

/**
 * Das Zimmer des Hubs zur gewählten Raumkennung im Plan (rein, testbar). Über die
 * Zuordnung, die der Hub mitschickt (``etagen[].plan``), nie über den Namen im Plan:
 * den kann man im Editor umbenennen, und er gehört nicht dem Hub. ``null``, wenn der
 * Raum keinem Zimmer zugeordnet ist (oder die Person es nicht sehen darf).
 */
export function raumVonPlan(daten, planId) {
  if (typeof planId !== 'string' || !planId || !daten || !Array.isArray(daten.etagen)) return null;
  for (const etage of daten.etagen) {
    for (const eintrag of (etage && etage.plan) || []) {
      if (eintrag && eintrag.id === planId) return typeof eintrag.raum === 'string' ? eintrag.raum : null;
    }
  }
  return null;
}

function raumEintrag(daten, name) {
  return ((daten && daten.raeume) || []).find((r) => r && r.name === name) || null;
}

function hatBox(raum) {
  return Boolean(raum && Array.isArray(raum.boxen) && raum.boxen.length > 0);
}

/**
 * Die Ziele, die das Blatt anbietet (rein, testbar), in dieser Reihenfolge: «Dieser Raum»
 * (nur wenn das gewählte Zimmer einen Lautsprecher hat), «Alle Zimmer», je Etage ein Knopf
 * (nur Etagen mit mindestens einem Zimmer mit Lautsprecher), «Wo sich etwas bewegt» (nur,
 * wo irgendwo ein Melder steht). Jedes Ziel: ``{ schluessel, text }``.
 */
export function zieleAnbieten(daten, raumName) {
  if (!daten) return [];
  const ziele = [];
  if (raumName && hatBox(raumEintrag(daten, raumName))) ziele.push({ schluessel: 'raum', text: 'Dieser Raum' });
  ziele.push({ schluessel: 'alle', text: 'Alle Zimmer' });
  for (const etage of daten.etagen || []) {
    const mitBox = (etage.raeume || []).some((name) => hatBox(raumEintrag(daten, name)));
    if (mitBox && etage.name) ziele.push({ schluessel: `etage:${etage.id}`, text: String(etage.name) });
  }
  if ((daten.raeume || []).some((r) => r && r.melder)) ziele.push({ schluessel: 'belegt', text: 'Wo sich etwas bewegt' });
  return ziele;
}

/**
 * Welches Ziel gilt, wenn die Wahl nicht (mehr) angeboten wird (rein, testbar): «Dieser Raum», wenn
 * es einen gibt - sonst **keines** (leerer Text). Nie von selbst «Alle Zimmer»: Wer ein Zimmer
 * antippt, das keinen Lautsprecher hat (oder das der Hub nicht zuordnen kann), und dann einen Satz
 * antippt, will nicht das ganze Haus ansprechen. «Alle Zimmer» gilt nur, wenn es jemand gewählt hat.
 */
export function zielGueltig(wahl, daten, raumName) {
  if (!daten) return wahl;
  const angebot = zieleAnbieten(daten, raumName);
  if (angebot.some((z) => z.schluessel === wahl)) return wahl;
  return angebot.some((z) => z.schluessel === 'raum') ? 'raum' : '';
}

/** Der Körper ``ziel`` der Anfrage zu einer Wahl (rein, testbar). */
export function zielKoerper(wahl, raumName) {
  if (wahl === 'raum') return raumName ? { art: 'raeume', raeume: [raumName] } : null;
  if (wahl === 'alle') return { art: 'alle' };
  if (wahl === 'belegt') return { art: 'belegt' };
  if (typeof wahl === 'string' && wahl.startsWith('etage:') && wahl.length > 6) return { art: 'etage', etage: wahl.slice(6) };
  return null;
}

/**
 * Was die Zeile «Geht an: …» zeigt (rein, testbar): die Lautsprecher und die Zimmer, die
 * ausfallen. Eine **Nachrechnung** der Entscheidung des Hubs aus dem, was er geliefert hat -
 * sie darf sich irren (zwischen Öffnen und Senden kann sich etwas ändern), und gesendet
 * wird, was der Hub gerade entscheidet. «Trotzdem senden» (die Ruhezeit übergehen) ist eine
 * einzelne Antwort auf eine Absage und verändert diese Vorschau nie.
 */
export function vorschau(daten, wahl, raumName) {
  const leer = { boxen: [], uebersprungen: [], niemand: false };
  if (!daten) return leer;
  if (!wahl) return { ...leer, keineWahl: true, raum: raumName || '' };
  let namen = [];
  if (wahl === 'raum') {
    namen = raumName ? [raumName] : [];
  } else if (wahl === 'alle') {
    namen = (daten.raeume || []).map((r) => r.name);
  } else if (wahl === 'belegt') {
    // Wie der Hub: Ein Melder in einem Zimmer ohne Lautsprecher macht aus «niemand» kein Ziel.
    namen = (daten.raeume || []).filter((r) => r.belegt && hatBox(r)).map((r) => r.name);
  } else if (typeof wahl === 'string' && wahl.startsWith('etage:')) {
    const etage = (daten.etagen || []).find((e) => e.id === wahl.slice(6));
    namen = etage ? etage.raeume || [] : [];
  }
  const boxen = [];
  const uebersprungen = [];
  for (const name of namen) {
    const raum = raumEintrag(daten, name);
    if (!raum) continue;
    if (!hatBox(raum)) {
      // «Alle Zimmer» ist eine lange Liste von Zimmern ohne Lautsprecher: Die zu nennen ist Lärm.
      if (wahl !== 'alle') uebersprungen.push({ raum: name, grund: 'keine_box' });
      continue;
    }
    if (raum.ruht) {
      uebersprungen.push({ raum: name, grund: 'ruhe' });
      continue;
    }
    for (const box of raum.boxen) if (!boxen.includes(box.name)) boxen.push(box.name);
  }
  const niemand = wahl === 'belegt' && namen.length === 0;
  if (niemand) uebersprungen.push({ raum: '', grund: 'niemand' });
  // Wie der Hub: Lautsprecher ohne Zimmer bleiben bei «Alle Zimmer» still, solange irgendwo Ruhezeit gilt.
  if (wahl === 'alle' && daten.ohne_zimmer && (daten.raeume || []).some((r) => r && r.ruht)) {
    uebersprungen.push({ raum: '', grund: 'ruhe' });
  }
  return { boxen, uebersprungen, niemand };
}

/** Warum ein Satz grau ist: Der Hub hat keine lokale Stimme, und dieser Satz ist keiner der fertigen. */
export const SATZ_OHNE_STIMME = 'Grau: Diesen Satz spricht der Hub nur mit einer lokalen Stimme - sonst ginge der Text an Google.';

/**
 * Lehnt der Hub diesen Satz gerade ab, weil ihm die lokale Stimme fehlt? (rein, testbar)
 * Die Liste ``saetze_gesperrt`` kommt vom Hub (er kennt die Stimme und den Vorrat); die Seite
 * rechnet nichts nach, sie vergleicht nur - ohne auf Gross- und Kleinschreibung und Leerzeichen zu achten,
 * wie er.
 */
export function satzGesperrt(daten, satz) {
  const liste = daten && Array.isArray(daten.saetze_gesperrt) ? daten.saetze_gesperrt : [];
  const k = schluessel(satz);
  return Boolean(k) && liste.some((x) => schluessel(x) === k);
}

/** Eine Zeile aus Zimmer und Grund, wie das Blatt sie nennt (rein, testbar). */
export function uebersprungenText(liste) {
  return (liste || [])
    .map((eintrag) => {
      const grund = GRUND_TEXT[eintrag.grund] || String(eintrag.grund || '');
      return eintrag.raum ? `${eintrag.raum} (${grund})` : grund;
    })
    .join(', ');
}

/** Die Zeile «Geht an: …» (rein, testbar). */
export function gehtAnText(v) {
  if (!v) return '';
  if (v.keineWahl) {
    return v.raum
      ? `In ${v.raum} steht kein Lautsprecher - wähle ein Ziel.`
      : 'Tippe ein Zimmer im Haus an oder wähle ein Ziel.';
  }
  const teile = [];
  if (v.niemand) return 'Gerade hat sich nirgends etwas bewegt.';
  teile.push(v.boxen.length ? `Geht an: ${v.boxen.join(', ')}` : 'Geht an: niemanden');
  const aus = uebersprungenText(v.uebersprungen);
  if (aus) teile.push(`Fällt aus: ${aus}`);
  return `${teile.join('. ')}.`;
}

function schluessel(satz) {
  return String(satz).split(/\s+/).filter(Boolean).join(' ').toLocaleLowerCase('de-CH');
}

/**
 * Die Sätze, die das Blatt zeigt (rein, testbar): erst die für das Zimmer, dann «meine», dann
 * die festen - jeder Satz nur einmal, in der ersten Gruppe, in der er steht. Ein Kind hat vom
 * Hub nur die festen bekommen.
 */
export function saetzeGruppen(daten, raumName, wahl) {
  const saetze = (daten && daten.saetze) || {};
  const gesehen = new Set();
  const nimm = (liste) =>
    (Array.isArray(liste) ? liste : []).filter((satz) => {
      const k = schluessel(satz);
      if (!k || gesehen.has(k)) return false;
      gesehen.add(k);
      return true;
    });
  const raum = wahl === 'raum' && raumName && saetze.raeume ? nimm(saetze.raeume[raumName]) : [];
  const meine = nimm(saetze.meine);
  const standard = nimm(saetze.standard);
  const gruppen = [];
  if (raum.length) gruppen.push({ titel: `Für ${raumName}`, saetze: raum });
  if (meine.length) gruppen.push({ titel: standard.length ? 'Meine Sätze' : 'Sätze', saetze: meine });
  if (standard.length) gruppen.push({ titel: meine.length ? 'Fertige Sätze' : 'Sätze', saetze: standard });
  return gruppen;
}

/**
 * Was der Hub auf ein Senden geantwortet hat, als Satz für die Zeile unten (rein, testbar).
 * ``status`` ist der HTTP-Status, ``koerper`` die Antwort (oder ``null``, wenn sie nicht zu
 * lesen war). Gibt ``{ text, art, hilfe }`` zurück; ``art``: ``ok``, ``warn`` oder ``fehler``;
 * ``hilfe``: ``uebergehen`` (Ruhezeit - «Trotzdem senden»), ``alle`` («An alle senden?») oder ``null``.
 */
export function rueckmeldung(status, koerper) {
  const k = koerper && typeof koerper === 'object' ? koerper : {};
  if (status === 200 && k.ok === true) {
    const teile = [k.testmodus ? 'Testmodus: Es wurde nichts gesprochen.' : `Gesendet an ${k.ziel_text || 'die Lautsprecher'}.`];
    const aus = uebersprungenText(k.uebersprungen);
    if (aus) teile.push(`Übersprungen: ${aus}.`);
    const fehler = (k.fehler || []).map((f) => `${f.box} (${f.grund})`).join(', ');
    if (fehler) teile.push(`Nicht erreicht: ${fehler}.`);
    return { text: teile.join(' '), art: aus || fehler ? 'warn' : 'ok', hilfe: null };
  }
  if (status === 200) {
    const fehler = (k.fehler || []).map((f) => `${f.box} (${f.grund})`).join(', ');
    return { text: fehler ? `Nicht gesendet. Nicht erreicht: ${fehler}.` : 'Nicht gesendet.', art: 'fehler', hilfe: null };
  }
  const satz = typeof k.detail === 'string' && k.detail ? k.detail : '';
  if (status === 409 && k.grund === 'niemand_erreichbar') {
    const gruende = new Set((k.uebersprungen || []).map((e) => e.grund));
    // Der Satz des Hubs nennt «Ruhezeit» und «niemand» schon selbst; nur was er nicht sagt, kommt dazu.
    const aus = uebersprungenText((k.uebersprungen || []).filter((e) => e.grund !== 'ruhe' && e.grund !== 'niemand'));
    const text = `${satz}${aus ? ` (${aus})` : ''}`;
    return { text, art: 'warn', hilfe: gruende.has('niemand') ? 'alle' : gruende.has('ruhe') ? 'uebergehen' : null };
  }
  if (status === 409 || status === 422 || status === 404 || status === 403) {
    return { text: satz || 'Das hat nicht geklappt.', art: 'warn', hilfe: null };
  }
  return { text: 'Der Hub hat sich dabei verschluckt.', art: 'fehler', hilfe: null };
}

/** «12:03» aus einer Zeit in Sekunden seit 1970 (rein, testbar; die Zeitzone des Geräts). */
export function uhrzeit(sekunden) {
  if (typeof sekunden !== 'number' || !Number.isFinite(sekunden)) return '';
  const d = new Date(sekunden * 1000);
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

/** Eine Zeile des Verlaufs (rein, testbar): nur Ziel und Zeit, nie ein Text. */
export function verlaufText(zeile) {
  return `Gesendet an ${zeile.ziel_text || 'die Lautsprecher'} um ${uhrzeit(zeile.at)}`;
}

/** Die Sätze aus einem Textfeld (eine Zeile je Satz), gekürzt und ohne Doppelte (rein, testbar). */
export function saetzeAusFeld(text, hoechstens = 8) {
  const aus = [];
  const gesehen = new Set();
  for (const zeile of String(text || '').split('\n')) {
    const satz = zeile.split(/\s+/).filter(Boolean).join(' ').slice(0, MAX_TEXT);
    const k = schluessel(satz);
    if (!k || gesehen.has(k)) continue;
    gesehen.add(k);
    aus.push(satz);
    if (aus.length >= hoechstens) break;
  }
  return aus;
}

/** Ist das ein Zeitpunkt wie «22:00»? (rein, testbar) */
export function istUhrzeit(text) {
  return typeof text === 'string' && /^([01]\d|2[0-3]):[0-5]\d$/.test(text);
}

// ═════════════════════════════════════════════════════════════════════════
// 2. Zustand
// ═════════════════════════════════════════════════════════════════════════

let werkzeug = null;
let eingerichtet = false;
let ebene = null; // Griff von anmelden()
let knopf = null;
let gruppe = null; // Griff von fensterGruppe()
let hoerer = false;
let beobachter = null; // MutationObserver am Panel, nur solange das Blatt offen ist
let beobachtetes = null;

let blatt = null; // das Element an body, nur solange offen
let offen = false;
let pausiert = false;
let einstellung = { lautstaerke: STANDARD_LAUTSTAERKE, bleibt: false };
let daten = null; // die Antwort von GET durchsage
let planRaum = null; // viewer.roomId, wie die Bühne es meldet
let raumFest = null; // ein Zimmer des Hubs, das ein Ereignis gesetzt hat
let wahl = 'raum';
let ansicht = 'blatt'; // 'blatt' | 'einrichten'
let meldung = null; // { text, art, hilfe }
let letzterText = ''; // nur im Arbeitsspeicher, nur bis das Blatt zu ist
let feldText = '';
let sendet = false;
let laedt = false;
let schliessenUhr = 0;
let leerlaufUhr = 0;
let beobachterUhr = 0;
let generation = 0;
const zaehl = { anfragen: 0, gesendet: 0, zeichnungen: 0 };

function wandgeraet() {
  try {
    return Boolean(werkzeug && typeof werkzeug.wandgeraet === 'function' && werkzeug.wandgeraet());
  } catch {
    return false;
  }
}

/** Das Zimmer, für das das Blatt gerade gilt: ein gesetztes, sonst das aus der Raumwahl im Haus. */
function aktuellerRaum() {
  return raumFest || raumVonPlan(daten, planRaum);
}

// ═════════════════════════════════════════════════════════════════════════
// 3. Anfragen
// ═════════════════════════════════════════════════════════════════════════

/** Eine Anfrage an den Hub; ``null`` bei einem Netzfehler. Zählt für Messungen. */
async function frage(pfad, inhalt, frist = 30000) {
  zaehl.anfragen += 1;
  try {
    const antwort = await anfrage(pfad, { inhalt, frist });
    let koerper = null;
    try {
      koerper = await antwort.json();
    } catch {
      koerper = null;
    }
    return { status: antwort.status, koerper };
  } catch {
    return null;
  }
}

async function abfragen() {
  const meine = generation;
  laedt = true;
  zeichnen();
  const antwort = await frage('durchsage', undefined, 15000);
  if (meine !== generation || !offen) return;
  laedt = false;
  if (antwort && antwort.status === 200 && antwort.koerper && antwort.koerper.ok) {
    daten = antwort.koerper;
    einstellung = { ...einstellung, lautstaerke: lautstaerkeWaehlen(einstellung.lautstaerke, daten) };
    wahl = zielGueltig(wahl, daten, aktuellerRaum());
  } else if (!daten) {
    meldung = { text: 'Der Hub antwortet gerade nicht.', art: 'fehler', hilfe: null };
  }
  zeichnen();
}

async function senden(text, mehr = {}) {
  if (sendet || !daten) return;
  const satz = String(text || '').split(/\s+/).filter(Boolean).join(' ');
  if (!satz) return;
  const raum = aktuellerRaum();
  const ziel = zielKoerper(mehr.ziel || wahl, raum);
  if (!ziel) {
    meldung = { text: 'Es fehlt ein Zimmer: Tippe eines im Haus an oder wähle «Alle Zimmer».', art: 'warn', hilfe: null };
    zeichnen();
    return;
  }
  const meine = generation;
  sendet = true;
  letzterText = satz;
  meldung = null;
  zeichnen();
  const inhalt = { text: satz, ziel, lautstaerke: einstellung.lautstaerke };
  if (mehr.uebergehen === true) inhalt.ruhe_uebergehen = true;
  const antwort = await frage('durchsage', inhalt);
  if (meine !== generation) return;
  sendet = false;
  if (!antwort) {
    meldung = { text: 'Der Hub antwortet nicht - es wurde nichts gesendet.', art: 'fehler', hilfe: null };
    zeichnen();
    return;
  }
  const kurz = rueckmeldung(antwort.status, antwort.koerper);
  meldung = kurz;
  const ok = antwort.status === 200 && antwort.koerper && antwort.koerper.ok === true;
  if (ok) {
    zaehl.gesendet += 1;
    feldText = '';
    letzterText = '';
    if (antwort.koerper.verlauf && daten) daten.verlauf = antwort.koerper.verlauf;
  } else if (antwort.status === 409 && antwort.koerper && antwort.koerper.grund === 'zu_schnell') {
    // «Eben schon gesendet»: Der Text bleibt nicht stehen, sonst sendet der nächste Tipp ihn doppelt.
    letzterText = '';
  }
  zeichnen();
  if (ok) schliessenPlanen();
  // Was sich geändert haben kann (Ruhezeit, Bewegung), kommt beim nächsten Öffnen - kein Nachfragen im Leerlauf.
}

async function speichernRuhe(raum, eintrag) {
  const antwort = await frage('durchsage/ruhe', { raum, ...eintrag });
  if (!offen) return;
  if (antwort && antwort.status === 200) {
    meldung = { text: `Ruhezeit für ${raum} gespeichert.`, art: 'ok', hilfe: null };
    await neuLaden();
  } else {
    meldung = rueckmeldung(antwort ? antwort.status : 0, antwort && antwort.koerper);
    if (!antwort) meldung = { text: 'Der Hub antwortet nicht.', art: 'fehler', hilfe: null };
    zeichnen();
  }
}

async function speichernSaetze(raum, saetze) {
  const antwort = await frage('durchsage/saetze', { raum, saetze });
  if (!offen) return;
  if (antwort && antwort.status === 200) {
    meldung = { text: `Sätze für ${raum} gespeichert.`, art: 'ok', hilfe: null };
    await neuLaden();
  } else {
    meldung = antwort ? rueckmeldung(antwort.status, antwort.koerper) : { text: 'Der Hub antwortet nicht.', art: 'fehler', hilfe: null };
    zeichnen();
  }
}

async function speichernKinder(an) {
  const antwort = await frage('durchsage/einstellung', { kinder: an });
  if (!offen) return;
  if (antwort && antwort.status === 200) {
    meldung = { text: an ? 'Kinder dürfen jetzt durchsagen.' : 'Kinder dürfen nicht mehr durchsagen.', art: 'ok', hilfe: null };
    await neuLaden();
  } else {
    meldung = antwort ? rueckmeldung(antwort.status, antwort.koerper) : { text: 'Der Hub antwortet nicht.', art: 'fehler', hilfe: null };
    zeichnen();
  }
}

async function verlaufLoeschen() {
  const antwort = await frage('durchsage/verlauf', {});
  if (!offen) return;
  if (antwort && antwort.status === 200 && daten) {
    daten.verlauf = [];
    meldung = { text: 'Der Verlauf ist gelöscht.', art: 'ok', hilfe: null };
  }
  zeichnen();
}

/** Nach einer Einstellung neu holen, was der Hub weiss - ohne den Rest des Blatts zu verlieren. */
async function neuLaden() {
  const meine = generation;
  const antwort = await frage('durchsage', undefined, 15000);
  if (meine !== generation || !offen) return;
  if (antwort && antwort.status === 200 && antwort.koerper && antwort.koerper.ok) {
    daten = antwort.koerper;
    wahl = zielGueltig(wahl, daten, aktuellerRaum());
  }
  zeichnen();
}

// ═════════════════════════════════════════════════════════════════════════
// 4. Das Blatt
// ═════════════════════════════════════════════════════════════════════════

const BLATT_STIL =
  'position:fixed;z-index:800;box-sizing:border-box;padding:12px 14px;border-radius:16px;overflow:auto;' +
  'border:1px solid rgba(255,196,120,.45);background:rgb(14,21,38);box-shadow:0 8px 30px rgba(0,0,0,.5);' +
  'color:#e6eefc;font:500 13px Figtree,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif';
const CHIP =
  'font:inherit;color:inherit;border:0;border-radius:999px;padding:6px 12px;cursor:pointer;' +
  'background:rgba(255,255,255,.1);min-height:36px;margin:0 4px 4px 0';
const CHIP_AN = 'background:rgba(255,196,120,.9);color:#1a1206';
const CHIP_AUS = 'opacity:.45;cursor:default';
const KLEIN = 'font-size:11px;line-height:1.35;color:rgba(230,238,252,.7)';
const UEBERSCHRIFT = 'font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:rgba(255,196,120,.9);margin:10px 0 5px';
const FELD =
  'font:inherit;color:#e6eefc;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.18);' +
  'border-radius:8px;padding:6px 8px;min-height:36px;max-width:100%;box-sizing:border-box';
const MELDUNG_FARBE = Object.freeze({ ok: '#9be3a5', warn: '#ffd58a', fehler: '#ff9b9b' });

function el(tag, css, inhalt) {
  const k = document.createElement(tag);
  if (css) k.style.cssText = css;
  if (inhalt !== undefined && inhalt !== null) k.textContent = inhalt;
  return k;
}

function chip(beschriftung, beiKlick, an = false, aus = false) {
  const b = el('button', `${CHIP}${an ? `;${CHIP_AN}` : ''}${aus ? `;${CHIP_AUS}` : ''}`, beschriftung);
  b.type = 'button';
  b.setAttribute('aria-pressed', an ? 'true' : 'false');
  if (aus) b.disabled = true;
  else b.addEventListener('click', beiKlick);
  return b;
}

function stoppen(knoten) {
  for (const art of ['pointerdown', 'wheel', 'touchstart', 'mousedown']) {
    knoten.addEventListener(art, (ereignis) => ereignis.stopPropagation(), { passive: true });
  }
}

function beruehrt() {
  clearTimeout(schliessenUhr);
  schliessenUhr = 0;
  clearTimeout(leerlaufUhr);
  leerlaufUhr = 0;
  // Ein Wandgerät, das niemand berührt, räumt das Blatt selbst weg: Es soll nicht
  // tagelang offen über dem Haus stehen.
  if (offen && wandgeraet()) leerlaufUhr = setTimeout(zu, WAND_LEERLAUF_MS);
}

function schliessenPlanen() {
  if (!offen || (einstellung.bleibt && !wandgeraet())) return;
  clearTimeout(schliessenUhr);
  // Das Blatt schliesst, wenn niemand mehr tippt; ein Tipp ins Blatt hält es offen (`beruehrt`).
  schliessenUhr = setTimeout(zu, SCHLIESST_NACH_MS);
}

/**
 * Die Oberkante des Docks in Pixeln, 0 wenn es nicht zu sehen ist (verborgen, nicht gebaut). Das
 * Blatt hört darüber auf: Auf einem niedrigen Fenster (1024 × 600) steht das Dock in zwei Zeilen
 * bis 90 Pixel hoch, und ein Blatt bis ``Fensterhöhe - 70`` deckte dort «Anzeige», «Zeitreise»
 * und «Zurück» zu (gemessen). Gelesen wird die Kette der Eltern unseres Knopfes, soweit sie
 * niedrig ist - nicht ein Name aus NeonPlan.
 */
function dockOben(hoehe) {
  let k = knopf && knopf.element;
  let oben = 0;
  for (let i = 0; k && i < 4; i += 1, k = k.parentElement) {
    const r = typeof k.getBoundingClientRect === 'function' ? k.getBoundingClientRect() : null;
    if (r && r.width > 0 && r.height > 0 && r.height <= hoehe * 0.4) oben = oben ? Math.min(oben, r.top) : r.top;
  }
  return oben;
}

/** So hoch ist das Blatt mindestens, bevor es über die Chips ausweicht (pt). */
export const BLATT_MIN_HOEHE = 200;

/**
 * Wo das Blatt senkrecht liegt (rein, testbar): ``{ von, bis }`` in Pixeln.
 *
 * ``oben`` ist die Unterkante des Streifens mit den Etagen- und Zimmer-Chips von NeonPlan,
 * ``dock`` die Oberkante des Docks (0, wenn nicht zu sehen), ``hoehe`` die Fensterhöhe. Das Blatt
 * liegt dazwischen und hört **über dem Dock** auf: Auf einem niedrigen Fenster (1024 × 600,
 * 844 × 390) deckte es sonst «Anzeige», «Zeitreise» und «Wetterlage» zu (gemessen). Bleiben
 * zwischen Chips und Dock weniger als ``BLATT_MIN_HOEHE``, rückt es nach oben und deckt die Chips -
 * auch das gemessen: auf 700 × 350, und auf 844 × 390 mit der eigenen Einstellungsleiste von
 * NeonPlan, die die Chips um 85 pt nach unten schiebt. Mehr lässt sich dort nicht retten; das ×
 * schliesst das Blatt. Früher schob ein fester Zuschlag («Chips plus 62») das Blatt bei offener
 * Einstellungsleiste über «Obergeschoss», «Erdgeschoss» und «Küche» (gemessen, 1180 × 820).
 */
export function blattLage(oben, dock, hoehe) {
  const grenze = dock > oben ? dock - 10 : hoehe - 70;
  const von = Math.max(8, grenze - oben < BLATT_MIN_HOEHE ? Math.min(oben, grenze - BLATT_MIN_HOEHE) : oben);
  return { von, bis: Math.max(von + 120, grenze) };
}

/** Wo das Blatt liegt: links neben dem Dock-Bereich auf grossen Fenstern, unten auf dem Telefon. */
function lageLegen() {
  if (!blatt || !blatt.isConnected) return;
  const hoehe = (window.visualViewport && window.visualViewport.height) || window.innerHeight;
  const breite = window.innerWidth;
  let oben = 60;
  try {
    // Die Ebene hängt in der Bühne, und die beginnt unter dem Chip-Streifen von NeonPlan: Ihre
    // Oberkante ist die Unterkante der Chips, mit oder ohne offene Einstellungsleiste.
    if (ebene && ebene.wurzel && ebene.wurzel.isConnected) {
      const r = ebene.wurzel.getBoundingClientRect();
      if (r.height > 0) oben = r.top + 8;
    }
  } catch {
    oben = 60;
  }
  const s = blatt.style;
  if (breite >= 700) {
    s.left = '174px';
    s.right = 'auto';
    s.bottom = 'auto';
    s.width = '340px';
    const { von, bis } = blattLage(oben, dockOben(hoehe), hoehe);
    s.top = `${von}px`;
    s.maxHeight = `${bis - von}px`;
  } else {
    s.left = '8px';
    s.right = '8px';
    s.top = 'auto';
    s.bottom = '8px';
    s.width = 'auto';
    s.maxHeight = `${Math.max(200, Math.round(hoehe * 0.62))}px`;
  }
}

function kopfBauen(titel) {
  const kopf = el('div', 'display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px');
  const t = el('strong', 'font-size:15px;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap', titel);
  const rechts = el('div', 'display:flex;gap:4px;flex:none');
  if (einrichtenMoeglich()) {
    const zahnrad = el('button', `${CHIP};padding:2px 10px;font-size:16px;margin:0`, ansicht === 'einrichten' ? '←' : '⚙');
    zahnrad.type = 'button';
    zahnrad.setAttribute('aria-label', ansicht === 'einrichten' ? 'Zurück zur Durchsage' : 'Einrichten');
    zahnrad.addEventListener('click', () => {
      ansicht = ansicht === 'einrichten' ? 'blatt' : 'einrichten';
      meldung = null;
      zeichnen();
    });
    rechts.append(zahnrad);
  }
  const zuKnopf = el('button', `${CHIP};padding:2px 12px;font-size:18px;margin:0`, '×');
  zuKnopf.type = 'button';
  zuKnopf.setAttribute('aria-label', 'Schliessen');
  zuKnopf.addEventListener('click', zu);
  rechts.append(zuKnopf);
  kopf.append(t, rechts);
  return kopf;
}

/** Gibt es im Zahnrad etwas, das diese Person darf? */
function einrichtenMoeglich() {
  const darf = daten && daten.darf;
  return Boolean(darf && (darf.ruhe_einrichten || darf.kinder_schalter || darf.saetze_bearbeiten));
}

function meldungBauen() {
  const zeile = el('div', 'margin-top:10px;padding-top:8px;border-top:1px solid rgba(255,255,255,.12);min-height:34px');
  zeile.setAttribute('role', 'status');
  zeile.setAttribute('aria-live', 'polite');
  zeile.setAttribute('data-hp-durchsage-meldung', '1');
  if (sendet) {
    zeile.append(el('div', '', 'Wird gesendet …'));
  } else if (meldung) {
    zeile.append(el('div', `color:${MELDUNG_FARBE[meldung.art] || MELDUNG_FARBE.warn}`, meldung.text));
    if (meldung.hilfe === 'uebergehen' && daten && daten.darf && daten.darf.ruhe_uebergehen && letzterText) {
      zeile.append(chip('Trotzdem senden', () => senden(letzterText, { uebergehen: true })));
    } else if (meldung.hilfe === 'alle' && letzterText) {
      zeile.append(chip('An alle senden?', () => senden(letzterText, { ziel: 'alle' })));
    }
  } else if (ansicht === 'blatt' && daten && daten.verlauf && daten.verlauf.length) {
    zeile.append(el('div', KLEIN, verlaufText(daten.verlauf[0])));
  }
  return zeile;
}

function blattInhalt(wurzel) {
  const raum = aktuellerRaum();
  wurzel.append(kopfBauen(raum && wahl === 'raum' ? `Durchsage · ${raum}` : 'Durchsage'));
  if (!daten) {
    wurzel.append(el('div', KLEIN, laedt ? 'Lädt …' : 'Noch keine Antwort vom Hub.'));
    wurzel.append(meldungBauen());
    return;
  }
  const darf = daten.darf || {};
  if (!darf.senden) {
    // Ein Kind ohne eigene Zimmer bekommt vom Hub den genaueren Satz mit («Dir ist noch kein Zimmer
    // zugeteilt»); sonst gilt der allgemeine.
    wurzel.append(el('div', 'margin:6px 0', typeof daten.hinweis === 'string' && daten.hinweis ? daten.hinweis : 'Durchsagen machen die Erwachsenen im Haus.'));
    return;
  }
  // Das Ziel.
  const reihe = el('div', 'display:flex;flex-wrap:wrap');
  for (const z of zieleAnbieten(daten, raum)) {
    reihe.append(
      chip(z.text, () => {
        wahl = z.schluessel;
        meldung = null;
        zeichnen();
      }, wahl === z.schluessel),
    );
  }
  wurzel.append(reihe);
  const v = vorschau(daten, wahl, raum);
  const geht = el('div', `${KLEIN};margin:2px 0 4px`, gehtAnText(v));
  geht.setAttribute('data-hp-durchsage-geht-an', '1');
  wurzel.append(geht);
  if (daten.ohne_zimmer && wahl === 'alle') {
    const still = (daten.raeume || []).some((r) => r && r.ruht);
    wurzel.append(
      el(
        'div',
        `${KLEIN};margin:0 0 4px`,
        still
          ? `${daten.ohne_zimmer} Lautsprecher ohne Zimmer bleiben still, solange irgendwo Ruhezeit gilt.`
          : `Dazu ${daten.ohne_zimmer} Lautsprecher ohne Zimmer.`,
      ),
    );
  }
  // Die Sätze.
  for (const g of saetzeGruppen(daten, raum, wahl)) {
    wurzel.append(el('div', UEBERSCHRIFT, g.titel));
    const liste = el('div', 'display:flex;flex-wrap:wrap');
    let mitSperre = false;
    for (const satz of g.saetze) {
      // Ohne Ziel bleibt der Satz gesperrt: Er ginge sonst nirgends hin (oder, früher, ins ganze Haus).
      // Ebenso einer, den der Hub ohne lokale Stimme ablehnen würde (Freitext, nicht im Vorrat).
      const ohneStimme = satzGesperrt(daten, satz);
      mitSperre = mitSperre || ohneStimme;
      const b = chip(satz, () => senden(satz), false, sendet || !wahl || ohneStimme);
      b.setAttribute('data-hp-durchsage-satz', '1');
      if (ohneStimme) b.title = SATZ_OHNE_STIMME;
      liste.append(b);
    }
    wurzel.append(liste);
    if (mitSperre) wurzel.append(el('div', `${KLEIN};margin:0 0 4px`, SATZ_OHNE_STIMME));
  }
  // Ein eigener Satz: nur mit lokaler Stimme, und nie für ein Kind (der Hub lehnt ihn ab).
  if (darf.saetze_bearbeiten) {
    wurzel.append(el('div', UEBERSCHRIFT, 'Eigener Satz'));
    if (daten.freitext_moeglich) {
      const zeile = el('div', 'display:flex;gap:6px;align-items:center');
      const feld = el('input', `${FELD};flex:1;min-width:0`);
      feld.type = 'text';
      feld.maxLength = daten.max_text || MAX_TEXT;
      feld.placeholder = 'Eigener Satz …';
      feld.value = feldText;
      feld.setAttribute('aria-label', 'Eigener Satz');
      feld.setAttribute('data-hp-durchsage-feld', '1');
      feld.addEventListener('input', () => {
        feldText = feld.value;
      });
      feld.addEventListener('keydown', (ereignis) => {
        if (ereignis.key === 'Enter') {
          ereignis.preventDefault();
          if (feld.value.trim()) senden(feld.value);
        }
      });
      const sagen = chip('Sagen', () => feld.value.trim() && senden(feld.value), false, sendet || !wahl);
      sagen.style.margin = '0';
      zeile.append(feld, sagen);
      wurzel.append(zeile);
    } else {
      wurzel.append(el('div', KLEIN, 'Für eigene Sätze braucht der Hub eine lokale Stimme - sonst ginge der Text an Google. Die fertigen Sätze oben gehen auch ohne.'));
    }
  }
  // Die Lautstärke.
  wurzel.append(el('div', UEBERSCHRIFT, 'Lautstärke'));
  const laut = el('div', 'display:flex;flex-wrap:wrap');
  for (const stufe of lautstaerkenFuer(daten)) {
    laut.append(
      chip(String(stufe), () => {
        einstellung = { ...einstellung, lautstaerke: stufe };
        speichern(SPEICHER_KEY, einstellungSchreiben(einstellung));
        zeichnen();
      }, einstellung.lautstaerke === stufe),
    );
  }
  wurzel.append(laut);
  wurzel.append(el('div', KLEIN, 'In der Nacht deckelt der Hub die Lautstärke von selbst.'));
  wurzel.append(meldungBauen());
}

function einrichtenInhalt(wurzel) {
  wurzel.append(kopfBauen('Durchsage einrichten'));
  const darf = (daten && daten.darf) || {};
  if (darf.ruhe_einrichten) {
    wurzel.append(el('div', UEBERSCHRIFT, 'Ruhezeit je Zimmer'));
    wurzel.append(el('div', `${KLEIN};margin-bottom:4px`, 'In dieser Zeit sprechen die Lautsprecher des Zimmers nicht - auch nicht für die Durchsage-Kachel der App und die Abläufe (Brand und Alarm ausgenommen).'));
    for (const raum of daten.raeume || []) {
      if (!hatBox(raum)) continue;
      const alt = raum.ruhe || { an: false, von: '22:00', bis: '07:00' };
      // Zwei Zeilen je Zimmer: oben Haken, Name und «Speichern», darunter von und bis. Mit AM/PM
      // (Geräte, die so anzeigen) brauchen die Zeitfelder je 120 Pixel; in einer Reihe wäre das Blatt
      // zu schmal, und «bis» stünde allein am Zeilenende (gemessen).
      const zeile = el('div', 'margin:6px 0');
      const kopfzeile = el('div', 'display:flex;align-items:center;gap:8px');
      const zeitzeile = el('div', 'display:flex;align-items:center;gap:6px;margin:4px 0 0 28px;flex-wrap:wrap');
      const an = el('input', 'width:20px;height:20px;flex:none');
      an.type = 'checkbox';
      an.checked = alt.an === true;
      an.setAttribute('aria-label', `Ruhezeit für ${raum.name}`);
      an.title = 'Ruhezeit an';
      const name = el('span', 'min-width:0;flex:1', raum.name);
      const von = el('input', `${FELD};width:122px`);
      von.type = 'time';
      von.value = alt.von;
      const bis = el('input', `${FELD};width:122px`);
      bis.type = 'time';
      bis.value = alt.bis;
      const ok = chip('Speichern', () => {
        if (!istUhrzeit(von.value) || !istUhrzeit(bis.value) || von.value === bis.value) {
          meldung = { text: 'Von und bis sind zwei verschiedene Uhrzeiten.', art: 'warn', hilfe: null };
          zeichnen();
          return;
        }
        speichernRuhe(raum.name, { an: an.checked, von: von.value, bis: bis.value });
      });
      ok.style.margin = '0';
      kopfzeile.append(an, name, ok);
      zeitzeile.append(von, el('span', KLEIN, 'bis'), bis);
      zeile.append(kopfzeile, zeitzeile);
      wurzel.append(zeile);
    }
  }
  if (darf.saetze_bearbeiten) {
    wurzel.append(el('div', UEBERSCHRIFT, 'Eigene Sätze je Zimmer'));
    wurzel.append(el('div', `${KLEIN};margin-bottom:4px`, 'Nur für dich. Eine Zeile ein Satz, höchstens acht je Zimmer. Ohne lokale Stimme am Hub sagt er nur die fertigen Sätze - eigene Sätze brauchen sie.'));
    const zimmer = (daten.raeume || []).filter(hatBox).map((r) => r.name);
    if (zimmer.length) {
      let gewaehlt = aktuellerRaum() && zimmer.includes(aktuellerRaum()) ? aktuellerRaum() : zimmer[0];
      const auswahl = el('select', FELD);
      for (const name of zimmer) {
        const o = el('option', '', name);
        o.value = name;
        auswahl.append(o);
      }
      auswahl.value = gewaehlt;
      const feld = el('textarea', `${FELD};width:100%;display:block;margin-top:6px;min-height:84px`);
      feld.rows = 4;
      const vorbelegen = () => {
        feld.value = ((daten.saetze && daten.saetze.raeume && daten.saetze.raeume[gewaehlt]) || []).join('\n');
      };
      vorbelegen();
      auswahl.addEventListener('change', () => {
        gewaehlt = auswahl.value;
        vorbelegen();
      });
      const ok = chip('Speichern', () => speichernSaetze(gewaehlt, saetzeAusFeld(feld.value, daten.max_saetze_je_raum || 8)));
      ok.style.marginTop = '6px';
      wurzel.append(auswahl, feld, ok);
    }
  }
  if (darf.kinder_schalter) {
    wurzel.append(el('div', UEBERSCHRIFT, 'Kinder'));
    const zeile = el('label', 'display:flex;gap:8px;align-items:flex-start');
    const schalter = el('input', 'width:20px;height:20px;flex:none');
    schalter.type = 'checkbox';
    schalter.checked = daten.kinder_erlaubt === true;
    schalter.addEventListener('change', () => speichernKinder(schalter.checked));
    zeile.append(schalter, el('span', '', 'Kinder dürfen Durchsagen machen - nur in ihre eigenen Zimmer, nur mit den fertigen Sätzen, nie über die Ruhezeit hinweg.'));
    wurzel.append(zeile);
  }
  if (!wandgeraet()) {
    wurzel.append(el('div', UEBERSCHRIFT, 'Dieses Gerät'));
    const zeile = el('label', 'display:flex;gap:8px;align-items:flex-start');
    const schalter = el('input', 'width:20px;height:20px;flex:none');
    schalter.type = 'checkbox';
    schalter.checked = einstellung.bleibt;
    schalter.addEventListener('change', () => {
      einstellung = { ...einstellung, bleibt: schalter.checked };
      speichern(SPEICHER_KEY, einstellungSchreiben(einstellung));
    });
    zeile.append(schalter, el('span', '', 'Das Blatt bleibt nach dem Senden offen (sonst schliesst es nach fünf Sekunden).'));
    wurzel.append(zeile);
  }
  wurzel.append(el('div', UEBERSCHRIFT, 'Verlauf'));
  wurzel.append(el('div', `${KLEIN};margin-bottom:4px`, 'Nur wohin und wann, nie der Text. Sieben Tage, nur deine.'));
  const verlauf = (daten && daten.verlauf) || [];
  if (verlauf.length) {
    for (const zeile of verlauf) wurzel.append(el('div', 'margin:2px 0', verlaufText(zeile)));
    wurzel.append(chip('Verlauf löschen', verlaufLoeschen));
  } else {
    wurzel.append(el('div', KLEIN, 'Noch nichts gesendet.'));
  }
  wurzel.append(meldungBauen());
}

/** Das Blatt neu zeichnen (nur wenn es offen ist). Behält das Feld und den Fokus. */
function zeichnen() {
  if (!offen || !blatt) return;
  zaehl.zeichnungen += 1;
  const fokusFeld = blatt.querySelector('[data-hp-durchsage-feld]');
  const hatFokus = Boolean(fokusFeld && blatt.getRootNode().activeElement === fokusFeld);
  const rolle = blatt.scrollTop;
  blatt.replaceChildren();
  if (ansicht === 'einrichten' && daten) einrichtenInhalt(blatt);
  else blattInhalt(blatt);
  lageLegen();
  blatt.scrollTop = rolle;
  if (hatFokus) {
    const neu = blatt.querySelector('[data-hp-durchsage-feld]');
    if (neu) neu.focus({ preventScroll: true });
  }
}

function blattBauen() {
  const wurzel = el('div', BLATT_STIL);
  wurzel.setAttribute('role', 'dialog');
  wurzel.setAttribute('aria-label', 'Durchsage');
  wurzel.setAttribute('data-hp-durchsage-blatt', '1');
  wurzel.tabIndex = -1;
  stoppen(wurzel);
  // Jede Berührung hält das Blatt offen; ohne sie schliesst es nach dem Senden von selbst.
  for (const art of ['pointerdown', 'keydown', 'focusin', 'input']) wurzel.addEventListener(art, beruehrt);
  wurzel.addEventListener('keydown', (ereignis) => {
    if (ereignis.key === 'Escape') {
      ereignis.stopPropagation();
      zu();
    }
  });
  return wurzel;
}

// ═════════════════════════════════════════════════════════════════════════
// 5. Öffnen und Schliessen
// ═════════════════════════════════════════════════════════════════════════

/**
 * Das Blatt schliesst, wenn das Haus nicht mehr vor jemandem steht (Wechsel in den Editor,
 * Rahmen verborgen). Es beobachtet das Panel von NeonPlan nur, solange das Blatt offen ist:
 * Im Leerlauf gibt es weder Beobachter noch Zeitgeber.
 */
function beobachten() {
  if (beobachter || typeof MutationObserver !== 'function') return;
  const panel = werkzeug && typeof werkzeug.panel === 'function' ? werkzeug.panel() : null;
  if (!panel || !panel.shadowRoot) return;
  beobachtetes = panel;
  beobachter = new MutationObserver(() => {
    // Entprellt: Beim Umbau des Panels kommen viele Meldungen auf einmal.
    clearTimeout(beobachterUhr);
    beobachterUhr = setTimeout(() => {
      beobachterUhr = 0;
      if (offen && !sichtbar()) zu();
      // Geht die Einstellungsleiste von NeonPlan erst auf, wenn das Blatt schon offen ist, schiebt
      // sie die Chips nach unten - ohne dass ein ``resize`` käme. Das Blatt legt sich dann neu,
      // sonst deckte es die zweite Chip-Reihe («Wichtige», «Normal», …).
      else if (offen) lageLegen();
    }, 120);
  });
  beobachter.observe(panel.shadowRoot, { childList: true, subtree: true });
}

function nichtMehrBeobachten() {
  clearTimeout(beobachterUhr);
  beobachterUhr = 0;
  if (beobachter) beobachter.disconnect();
  beobachter = null;
  beobachtetes = null;
}

function auf(wunschRaum) {
  if (pausiert || !werkzeug) return;
  if (wunschRaum !== undefined) raumFest = wunschRaum || null;
  if (offen) {
    zeichnen();
    return;
  }
  offen = true;
  generation += 1;
  ansicht = 'blatt';
  meldung = null;
  sendet = false;
  // Jedes Öffnen beginnt beim Zimmer: Ein früher gewähltes «Alle Zimmer» bliebe sonst stehen,
  // und der nächste Tipp auf einen Satz ginge ins ganze Haus.
  wahl = 'raum';
  blatt = blattBauen();
  document.body.append(blatt);
  if (gruppe) gruppe.geoeffnet();
  if (knopf) knopf.aktiv(true);
  window.addEventListener('resize', lageLegen);
  beobachten();
  beruehrt();
  zeichnen();
  abfragen();
}

function zu() {
  if (!offen && !blatt) return;
  offen = false;
  generation += 1;
  clearTimeout(schliessenUhr);
  clearTimeout(leerlaufUhr);
  schliessenUhr = 0;
  leerlaufUhr = 0;
  window.removeEventListener('resize', lageLegen);
  nichtMehrBeobachten();
  if (blatt) blatt.remove();
  blatt = null;
  if (knopf) knopf.aktiv(false);
  // Was nur für diese Sitzung galt, geht mit: der letzte Text, ein gesetztes Zimmer, die Antwort des Hubs.
  letzterText = '';
  feldText = '';
  raumFest = null;
  daten = null;
  laedt = false;
  sendet = false;
  meldung = null;
}

function umschalten() {
  if (offen) zu();
  else auf();
}

function beiEreignis(ereignis) {
  // Von einer anderen unserer Dateien (der Klang-Karte am Lautsprecher): ein Zimmer des Hubs.
  const raum = ereignis && ereignis.detail && typeof ereignis.detail.raum === 'string' ? ereignis.detail.raum : '';
  if (!sichtbar()) return;
  auf(raum || undefined);
}

function hoererAnlegen() {
  if (hoerer) return;
  hoerer = true;
  window.addEventListener('homepilot:durchsage-oeffnen', beiEreignis);
}

function hoererAbbauen() {
  if (!hoerer) return;
  hoerer = false;
  window.removeEventListener('homepilot:durchsage-oeffnen', beiEreignis);
}

// ═════════════════════════════════════════════════════════════════════════
// 6. Was die Brücke ruft
// ═════════════════════════════════════════════════════════════════════════

function einrichten() {
  if (eingerichtet) return;
  eingerichtet = true;
  einstellung = einstellungLesen(lesen(SPEICHER_KEY));
  // Die Ebene zeichnet nichts: Sie holt nur die gewählte Raumkennung ab, wenn die Ansicht sich ändert -
  // die Bühne ruft `zeichnen` ohnehin, wenn sich etwas geändert hat, und nie, wenn das Haus verborgen ist.
  ebene = anmelden('durchsage', {
    zeichnen(z) {
      const neu = z.raum ?? null;
      if (neu === planRaum) return;
      planRaum = neu;
      // Wer ein Zimmer gewählt hat, will dazu durchsagen: Das Blatt folgt der Wahl, solange es offen ist.
      if (offen && !raumFest) {
        wahl = zielGueltig(wahl === 'alle' || wahl === 'raum' || !wahl ? (aktuellerRaum() ? 'raum' : wahl) : wahl, daten, aktuellerRaum());
        zeichnen();
      }
    },
    aufraeumen() {
      planRaum = null;
    },
  });
  gruppe = fensterGruppe('durchsage', zu);
  knopf = dockKnopf('durchsage', {
    name: 'Durchsage',
    titel: 'Einen Satz in die Zimmer sprechen',
    beiTipp: umschalten,
  });
  hoererAnlegen();
}

/** Von bruecke.js gerufen, mit dem Werkzeug (Anfrage, Meldezeile, Panel, Wandgerät). */
export function start(mitWerkzeug) {
  if (werkzeug) return;
  werkzeug = mitWerkzeug;
  einrichten();
}

/** Der Zugang pausiert: Blatt zu, nichts im Speicher behalten. Die Bühnenhilfe räumt die Ebene selbst. */
export function ruhen() {
  pausiert = true;
  zu();
  planRaum = null;
  hoererAbbauen();
}

/** Der Zugang ist wieder da. */
export function weiter() {
  if (!werkzeug) return;
  pausiert = false;
  hoererAnlegen();
}

/** Der Zugang ist endgültig weg. */
export function ende() {
  ruhen();
  if (gruppe) gruppe.abmelden();
  gruppe = null;
  if (knopf) knopf.entfernen();
  knopf = null;
  if (ebene) ebene.abmelden();
  ebene = null;
}

/** Zähler und Zustand für Messungen und Tests (nichts davon geht an den Hub). */
export function diagnose() {
  return {
    offen,
    ansicht,
    wahl,
    raum: aktuellerRaum(),
    planRaum,
    hatDaten: Boolean(daten),
    sendet,
    laedt,
    lautstaerke: einstellung.lautstaerke,
    bleibt: einstellung.bleibt,
    pausiert,
    beobachtet: Boolean(beobachter),
    uhren: { schliessen: Boolean(schliessenUhr), leerlauf: Boolean(leerlaufUhr) },
    zaehler: { ...zaehl },
  };
}
