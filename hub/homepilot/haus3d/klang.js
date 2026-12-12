/**
 * 3D-Haus: der Klang (Punkt 789) - HomePilots eigene Fassung.
 *
 * Über jedem Lautsprecher, der spielt, steht eine Karte: Titel, Interpret, die drei
 * Knöpfe (Zurück, Pause, Weiter) und, aufgeklappt, die Lautstärke, die Stelle im Titel
 * und «Durchsage hierher». Um die spielende Box liegen Ringe auf dem Boden, und eine
 * Multiroom-Gruppe verbindet ihre Boxen mit gestrichelten Linien. Im Dock («HomePilot»)
 * steht ein Knopf «Klang»: Er öffnet ein Blatt mit dem, was gerade läuft, und - nur für
 * die Erwachsenen im Haus - mit den Favoriten, Sendern und Playlists, die man auf einer
 * gewählten Box startet.
 *
 * Wer entscheidet was? Der Hub (core/haus3dklang.py, api/routes/haus3dklang.py): welche
 * Boxen eine Person sieht, wer Sender starten darf, welcher Zuspieler es tut. Die Seite
 * zeichnet. Titel, Interpret, Lautstärke und «spielt oder pausiert» liest sie live aus
 * dem Zustand, den NeonPlan ohnehin bekommt (``hass.states``); der Hub liefert nur, was
 * NeonPlan nicht bekommt: die Stelle im Titel samt Dauer, die Gruppen und die Quellen.
 *
 * **Kein Cover.** Die Adresse eines Titelbilds stammt vom Zuspieler, bei Cast also von
 * jedem, der auf die Box castet; der Hub holt sie nicht, die Seite bekommt sie nicht. Statt
 * des Covers steht eine Kachel mit dem Anfangsbuchstaben in einer Farbe aus einer festen
 * Palette. Diese Datei fragt nichts ausserhalb von ``/api/haus3d/`` und lädt kein Bild.
 *
 * **Knöpfe nur über die Befehlsroute der Kachel.** Zurück, Pause, Weiter, Lautstärke und
 * Stumm gehen als ``media_player``-Dienst an ``dienst`` (Kindersperre, Raumschranke,
 * Probierkonto, Protokoll gelten dort); Sender und Playlists an ``klang/spielen``, das
 * seinerseits nur durch dieselbe Befehlsroute geht.
 *
 * **Ringe stehen still**, solange niemand sie bewegt haben will: nach der Einstellung
 * «Klang im Haus» (aus / ruhig / bewegt, je Gerät), nie bei «Bewegung reduzieren», und
 * bewegt auch dann nur, wenn in den letzten zehn Sekunden jemand die Bühne berührt hat. Ein
 * Wandtablet, das niemand anfasst, zeichnet sie also nie in Bewegung.
 *
 * Die Schleife, die Sichtbarkeit, den Taktgeber und das Dock gibt es schon (buehne.js). Hier
 * läuft kein Zeitgeber im Leerlauf, und ein verborgener Rahmen macht null Anfragen und null
 * Zeichnungen.
 *
 * **Musik folgt der Bewegung** (Punkt 790): An der aufgeklappten Karte und im Blatt steht für eine
 * Box, deren Musik der Hub selbst gestartet hat, ein Schalter. Ist er an, zieht die Musik von allein
 * in das Nachbarzimmer um, in dem sich etwas bewegt, sobald es im ersten still ist. Der Hub kennt
 * Bewegungsmelder, keine Personen - darum heisst es «der Bewegung», nie «folgt mir», und ein Satz im
 * Blatt sagt es offen. Die Seite entscheidet nichts: Ob der Schalter erscheint, ob er geht, was
 * darunter steht und warum ein Auftrag endete, sagt der Hub (``folgen`` in ``GET klang``). Der
 * Schalter ruft ``klang/folgen`` und liest danach den Stand nach (ein Weg, kein Raten). Es gibt keinen
 * eigenen Zeitgeber dafür: Der Stand kommt mit dem Abruf, den die Karte ohnehin macht.
 *
 * Alles Entscheidbare steht oben als reine Funktion (``export``, in node mit der echten
 * Datei geprüft: hub/tests/test_haus3d_klang.py).
 */

import { anmelden, anfrage, dockKnopf, fensterGruppe, lesen, melden, speichern, sichtbar, takt } from './buehne.js';

// ═════════════════════════════════════════════════════════════════════════
// 1. Reine Funktionen
// ═════════════════════════════════════════════════════════════════════════

/** Der Schlüssel im Browser-Speicher (steht in SPEICHER_SCHLUESSEL in buehne.js). */
export const SPEICHER_KEY = 'homepilot.haus3d.klang';

/** Die drei Stufen von «Klang im Haus»: aus (keine Karten, Ringe, Linien), ruhig, bewegt. */
export const MODI = Object.freeze(['aus', 'ruhig', 'bewegt']);
export const STANDARD_MODUS = 'ruhig';

/** Ab dieser Bühnenbreite stehen Karten im Bild; darunter die Leiste und das Blatt. */
export const BREIT_AB = 700;
/** So viele Karten stehen höchstens im Bild; der Rest heisst «+ n weitere». */
export const MAX_KARTEN = 6;
export const KARTE_BREITE = 256;
export const KARTE_HOEHE = 62;
/** Luft zwischen Karte und Pin (pt). */
export const LUFT = 8;
const RAND = 4;
const ABSTAND = 6;
const STUFEN_HOCH = 3;
/** So hoch ist ein Pin von NeonPlan etwa (pt); nur für den Platz unter dem Pin. */
const PIN_HOEHE = 24;

/** So lange nach einer Berührung dürfen die Ringe laufen (ms). */
export const BERUEHRT_MS = 10000;
/** Wie oft der Hub gefragt wird: bei offener Karte oder offenem Blatt, sonst (ms). */
export const ABFRAGE_OFFEN_MS = 5000;
export const ABFRAGE_RUHE_MS = 30000;
/** Ein Blatt, das auf dem Wandgerät niemand berührt, schliesst sich nach dieser Zeit (ms). */
export const WAND_LEERLAUF_MS = 60000;

/**
 * Die Farben der Kacheln. Der Hub schickt einen Index; dieselbe Zahl wie
 * ``PALETTE_GROESSE`` in core/haus3dklang.py (ein Test hält beide gleich).
 */
export const PALETTE = Object.freeze([
  '#e07a5f', '#4fb286', '#5b8def', '#b98af0', '#e9b44c', '#3cc1c8', '#ee7fa8', '#9aa8bd',
]);
const KACHEL_SCHRIFT = '#0b1220';

/** Die Farbe zu einem Index des Hubs (rein, testbar) - jede Zahl liefert eine Farbe der Palette. */
export function farbeFuer(index) {
  const n = Number.isFinite(index) ? Math.abs(Math.trunc(index)) : 0;
  return PALETTE[n % PALETTE.length];
}

/**
 * Der Anfangsbuchstabe für die Kachel (rein, testbar): erster Buchstabe oder Ziffer des ersten brauchbaren
 * Textes, sonst ♪. Immer **ein** Zeichen: «ß» wird gross «SS» und gäbe zwei; der Hub kürzt ebenso
 * (``upper()[:1]`` in core/haus3dklang.py).
 */
export function buchstabeFuer(...texte) {
  for (const text of texte) {
    if (typeof text !== 'string') continue;
    for (const zeichen of text.trim()) {
      if (/[\p{L}\p{N}]/u.test(zeichen)) return Array.from(zeichen.toLocaleUpperCase('de-CH'))[0];
    }
  }
  return '♪';
}

/**
 * Was beim Zählen der Wörter als Leerraum gilt - **ausdrücklich** aufgezählt, dieselbe Menge wie ``LEERRAUM``
 * im Hub (core/haus3dklang.py). Python trennt mit ``split()`` auch U+001C bis U+001F und U+0085, JavaScripts ``\s``
 * dafür U+FEFF; wer sich auf beide verliesse, rechnete bei einem solchen Zeichen im Titel eine andere Farbe.
 */
export const LEERRAUM = /[\t\n\v\f\r \u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+/;

/**
 * Der Farbindex zu den Texten (rein, testbar): FNV-1a über die UTF-8-Bytes des ersten Textes, der etwas
 * sagt (Titel vor Box), kleingeschrieben und mit einfachen Leerzeichen - **dieselbe Rechnung** wie
 * ``farbindex`` im Hub (core/haus3dklang.py; ein Test hält beide gegeneinander). Die Seite rechnet
 * Buchstabe und Farbe aus dem Titel, den sie live hat: Sonst trüge die Kachel nach einem Titelwechsel bis
 * zur nächsten Abfrage (bis 30 s) den Buchstaben des alten Titels.
 */
export function farbindexFuer(...texte) {
  for (const text of texte) {
    const wort = typeof text === 'string' ? text.split(LEERRAUM).filter(Boolean).join(' ').toLowerCase() : '';
    if (!wort) continue;
    let stand = 0x811c9dc5;
    for (const byte of new TextEncoder().encode(wort)) stand = Math.imul(stand ^ byte, 0x01000193) >>> 0;
    return stand % PALETTE.length;
  }
  return 0;
}

/** Die gespeicherte Stufe (rein, testbar): ungültig oder leer heisst «ruhig». */
export function modusLesen(text) {
  const wort = typeof text === 'string' ? text.trim() : '';
  return MODI.includes(wort) ? wort : STANDARD_MODUS;
}

/**
 * Wie die Ringe heute stehen (rein, testbar): ``aus``, ``still`` oder ``bewegt``. Bewegt nur auf
 * Wunsch (Stufe «bewegt»), nie bei «Bewegung reduzieren» und nur, solange in den letzten zehn
 * Sekunden jemand die Bühne berührt hat.
 */
export function ringArt(modus, reduziert, letzteBeruehrung, jetzt) {
  if (modus === 'aus') return 'aus';
  if (modus !== 'bewegt' || reduziert) return 'still';
  return Number.isFinite(letzteBeruehrung) && jetzt - letzteBeruehrung < BERUEHRT_MS ? 'bewegt' : 'still';
}

/** Ist die Bühne breit genug für Karten im Bild? (rein, testbar) */
export function istBreit(breite) {
  return Number.isFinite(breite) && breite >= BREIT_AB;
}

/**
 * Die Stelle im Titel jetzt (rein, testbar). Der Hub meldet sie zum Zeitpunkt ``geholt`` (ms);
 * die Seite rechnet von dort weiter - nie über die Dauer, und bei Pause steht sie still.
 * ``null``, wenn die Box Stelle oder Dauer nicht meldet: Dann gibt es keinen Balken.
 */
export function stelleJetzt(karte, geholt, jetzt) {
  if (!karte || !Number.isFinite(karte.stelle) || !Number.isFinite(karte.dauer) || karte.dauer <= 0) return null;
  let stelle = karte.stelle;
  if (karte.spielt && Number.isFinite(geholt)) stelle += Math.max(0, (jetzt - geholt) / 1000);
  return Math.max(0, Math.min(karte.dauer, stelle));
}

/** Mm:ss für den Balken (rein, testbar). */
export function zeitText(sekunden) {
  const s = Math.max(0, Math.round(Number.isFinite(sekunden) ? sekunden : 0));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

const SPIELT_WORTE = new Set(['playing', 'buffering']);
const PAUSE_WORTE = new Set(['paused']);

/**
 * Die Karten, wie sie jetzt stehen (rein, testbar): Was der Hub vor einigen Sekunden meldete,
 * überlagert vom Zustand, den NeonPlan live hat (``states``: Kennung → ``{ state, attributes }``).
 * Eine Box, die inzwischen still ist (``idle``, ``off``, ``standby``, ``unavailable``), fällt weg;
 * eine, die pausiert, bleibt mit ``spielt: false``. Fehlt der Live-Zustand, gilt der des Hubs.
 */
export function kartenModell(karten, states) {
  const zustaende = states && typeof states === 'object' ? states : {};
  const modelle = [];
  for (const karte of Array.isArray(karten) ? karten : []) {
    if (!karte || typeof karte.id !== 'string') continue;
    const live = zustaende[karte.id];
    const attribute = (live && live.attributes) || {};
    let spielt = Boolean(karte.spielt);
    let pausiert = Boolean(karte.pausiert);
    if (live && typeof live.state === 'string') {
      spielt = SPIELT_WORTE.has(live.state);
      pausiert = PAUSE_WORTE.has(live.state);
      if (!spielt && !pausiert) continue;
    }
    const titel = textOderNull(attribute.media_title) ?? karte.titel ?? null;
    const interpret = textOderNull(attribute.media_artist) ?? karte.interpret ?? null;
    const app = textOderNull(attribute.app_name) ?? karte.app ?? null;
    const pegel = Number.isFinite(attribute.volume_level) ? Math.round(attribute.volume_level * 100) : karte.lautstaerke ?? null;
    modelle.push({
      ...karte,
      spielt,
      pausiert,
      titel,
      interpret,
      app,
      lautstaerke: pegel,
      stumm: typeof attribute.is_volume_muted === 'boolean' ? attribute.is_volume_muted : karte.stumm ?? null,
      mit: Array.isArray(karte.mit) ? karte.mit.filter((m) => typeof m === 'string') : [],
      // Aus dem Titel, den die Seite jetzt hat - nicht aus dem, den der Hub vor Sekunden meldete.
      buchstabe: buchstabeFuer(titel, karte.name),
      farbe: farbindexFuer(titel, karte.name),
    });
  }
  return modelle;
}

function textOderNull(wert) {
  return typeof wert === 'string' && wert.trim() ? wert.trim() : null;
}

/** Was auf der Karte als Titel steht (rein, testbar): Titel, sonst die App, sonst der Name der Box. */
export function titelText(modell) {
  return modell.titel || modell.app || modell.name || '';
}

/** Die zweite Zeile (rein, testbar): Interpret oder Boxname, mit «+ 1» bei einer geteilten Karte. */
export function untertitel(modell) {
  const basis = modell.interpret || modell.name || '';
  const mit = modell.mit && modell.mit.length ? ` + ${modell.mit.length}` : '';
  return `${basis}${mit}`;
}

/**
 * Die Boxen des offenen Zimmers zuerst (rein, testbar): Wer im Küchenblatt steht, will die Musik der
 * Küche sehen und nicht die im Kinderzimmer. ``geraete``: Kennung → Raumkennung des Plans. Die
 * Reihenfolge sonst bleibt; ohne offenes Zimmer ändert sich nichts.
 */
export function imRaumZuerst(liste, planRaum, geraete) {
  const alle = Array.isArray(liste) ? liste : [];
  if (!planRaum || !geraete) return alle;
  const hier = (m) => [m.id, ...(m.mit || [])].some((i) => geraete[i] === planRaum);
  return [...alle.filter(hier), ...alle.filter((m) => !hier(m))];
}

/** Die Zeile im Chip der schmalen Leiste (rein, testbar): «Küche · Sonntagmorgen», höchstens 28 Zeichen. */
export function chipText(modell) {
  const vorn = modell.raum || modell.name || '';
  const text = vorn ? `${vorn} · ${titelText(modell)}` : titelText(modell);
  return text.length > 28 ? `${text.slice(0, 27)}…` : text;
}

/** So viel Platz lässt die Leiste rechts frei (Punkt): NeonPlans «Rundgang» liegt oben rechts in der Bühne. */
export const LEISTE_RECHTS = 124;

/** Wie viele Chips die Leiste zeigt (rein, testbar): zwei nur, wenn beide neben dem «Rundgang» Platz haben. */
export function leistenChips(breite) {
  return Number.isFinite(breite) && breite - 8 - LEISTE_RECHTS >= 340 ? 2 : 1;
}

/**
 * Bietet die Karte «Durchsage hierher» an? (rein, testbar) Nur, wo das Durchsage-Blatt gleich darauf senden
 * liesse (``darf.durchsage``, vom Hub aus derselben Rechnung wie ``darf.senden``: ein Kind erst, wenn der
 * Besitzer es erlaubt hat) **und** die Box eine Adresse abspielen kann (``kann.durchsage``) - sonst führte
 * der Tipp in einen Satz, der nur sagt, dass es nicht geht. Die Seite bietet nie an, was ihr ``darf`` verneint.
 */
export function durchsageAnbieten(daten, modell) {
  return Boolean(
    daten && daten.darf && daten.darf.durchsage === true && modell && modell.raum && modell.kann && modell.kann.durchsage === true,
  );
}

/**
 * Die Reihenfolge von «Jetzt läuft» im Blatt (rein, testbar): die angetippte Box zuerst, danach die des offenen
 * Zimmers, dann der Rest. Auf dem Telefon öffnet ein Tipp auf den Chip «Küche» das Blatt; es soll mit der
 * Küche beginnen und nicht mit dem Kinderzimmer, das alphabetisch vorn steht.
 */
export function blattReihenfolge(liste, fokus, planRaum, geraete) {
  const alle = imRaumZuerst(liste, planRaum, geraete);
  if (!fokus) return alle;
  const gemeint = (m) => m.id === fokus || (m.mit || []).includes(fokus);
  return [...alle.filter(gemeint), ...alle.filter((m) => !gemeint(m))];
}

/** So oft fragt die Seite nach einer spielenden Gruppe nach, deren Mitglieder der Hub noch liest, und nach so vielen ms. */
export const GRUPPE_NACHFRAGEN = 3;
export const GRUPPE_NACHFRAGE_MS = 4000;

/**
 * Soll die Seite bald noch einmal fragen? (rein, testbar) Der Hub liest die Mitglieder einer Gruppe im
 * Hintergrund; die erste Antwort sagt «unbekannt». Ohne Nachfrage erschienen die Linien erst nach dem
 * Ruhetakt (30 s), nach jedem Neustart des Hubs aufs Neue. Nur bei einer **spielenden** Gruppe, und nur
 * wenige Male: Eine Box, die nie antwortet, fragt der Hub erst nach zwei Minuten wieder - bis dahin hilft
 * kein Nachfragen.
 */
export function gruppenNachfragen(gruppen, versuche) {
  if (!Number.isFinite(versuche) || versuche >= GRUPPE_NACHFRAGEN) return false;
  return (Array.isArray(gruppen) ? gruppen : []).some((g) => g && g.spielt === true && g.stand !== 'gelesen');
}

// Die Karte hat eine feste Höhe (die Platzierung rechnet vor dem Zeichnen), also muss der Bereich «Musik folgt der
// Bewegung» mitgerechnet werden: Am Messstand schnitt die Karte «endet in 2 h 59 min» unten ab. Geschätzt, nicht
// gemessen je Schrift: 11 pt Schrift in 240 pt Breite fasst etwa 38 Zeichen, eine Zeile ist 15 pt hoch.
export const FOLGEN_ZEICHEN_JE_ZEILE = 38;
export const FOLGEN_ZEILE_HOEHE = 15;
export const FOLGEN_SCHALTER_HOEHE = 30;
export const FOLGEN_ABSTAND = 3;

/** Wie hoch die Karte steht (rein, testbar): zu, oder aufgeklappt mit Regler, Balken und Knöpfen. */
export function kartenHoehe(offen, mitBalken) {
  // Aufgeklappt: Kopf mit dem ganzen Titel, Tastenreihe, Regler, Balken, Durchsage.
  return offen ? KARTE_HOEHE + 40 + 34 + (mitBalken ? 18 : 0) + 38 : KARTE_HOEHE;
}

/**
 * Wohin die Karten kommen (rein, testbar). ``eintraege``: ``{ id, x, y, spielt, hoehe? }`` mit dem
 * Punkt über dem Pin (Pixel der Bühne). Jede Karte steht mittig über ihrem Pin, ``LUFT`` darüber;
 * stossen zwei zusammen, weicht die spätere **zuerst seitwärts** aus (an den Rand der anderen, so
 * wenig wie möglich), erst dann nach oben, ganz zuletzt unter den Pin. Eine Karte, die nirgends in die Bühne passt, und
 * alles über ``MAX_KARTEN`` zählt als «weitere». Eine Karte, die nicht über ihrem Pin steht, bekommt
 * eine Führungslinie (``fuehrung``: von der Karte zum Pin).
 *
 * ``eintrag.vorrang`` (die gerade aufgeklappte Karte) setzt sich vor alles andere: Wer eine Karte antippt, hat
 * sie gewählt, und aufgeklappt ist sie die grösste und findet am schwersten Platz. Ohne Vorrang fiel sie hinter
 * die zugeklappten nach «+ n weitere» (gemessen: Karte angetippt, Karte weg, keine Rückmeldung).
 *
 * ``mass.hindernisse``: die Pins der Oberfläche (``{ id, links, oben, breite, hoehe }``). NeonPlans Pins
 * liegen über der Ebene; ein Pin, der auf einer Taste der Karte sässe, machte sie unbedienbar. Darum
 * meidet jede Karte die Pins der **anderen** Geräte (``eintrag.eigene``: die eigenen Kennungen).
 */
export function kartenSetzen(eintraege, breite, hoehe, mass = {}) {
  const b = mass.breite ?? KARTE_BREITE;
  const liste = [...eintraege]
    .filter((e) => e && Number.isFinite(e.x) && Number.isFinite(e.y))
    .sort((p, q) => Number(Boolean(q.vorrang)) - Number(Boolean(p.vorrang)) || Number(Boolean(q.spielt)) - Number(Boolean(p.spielt)) || p.x - q.x || String(p.id).localeCompare(String(q.id)));
  const wahl = liste.slice(0, MAX_KARTEN);
  let weitere = liste.length - wahl.length;
  const gelegt = [];
  const platziert = [];
  const kleinst = RAND;
  const groesst = Math.max(kleinst, breite - b - RAND);
  for (const e of wahl) {
    const h = e.hoehe ?? mass.hoehe ?? KARTE_HOEHE;
    const fremd = (mass.hindernisse || []).filter((x) => x && !(e.eigene || []).includes(x.id));
    const ideal = Math.min(groesst, Math.max(kleinst, e.x - b / 2));
    let ort = null;
    // Erst über dem Pin (Stufe 0), dann höher; als Letztes unter dem Pin (ein Pin ganz oben im Bild).
    for (let stufe = 0; stufe <= STUFEN_HOCH + 1 && !ort; stufe += 1) {
      const oben = stufe > STUFEN_HOCH ? e.y + PIN_HOEHE + LUFT : e.y - LUFT - h - stufe * (h + ABSTAND);
      if (oben < RAND || oben + h > hoehe - RAND) continue;
      const im = gelegt.filter((g) => oben < g.oben + g.h + ABSTAND && oben + h + ABSTAND > g.oben);
      const stoerend = fremd.filter((x) => oben < x.oben + x.hoehe && oben + h > x.oben);
      const kandidaten = [ideal];
      for (const g of im) kandidaten.push(g.links - ABSTAND - b, g.links + b + ABSTAND);
      for (const x of stoerend) kandidaten.push(x.links - ABSTAND - b, x.links + x.breite + ABSTAND);
      kandidaten.sort((p, q) => Math.abs(p - ideal) - Math.abs(q - ideal));
      for (const links of kandidaten) {
        if (links < kleinst || links > groesst) continue;
        if (stoerend.some((x) => links < x.links + x.breite && links + b > x.links)) continue;
        if (im.every((g) => links + b + ABSTAND <= g.links || links >= g.links + b + ABSTAND)) {
          ort = { links, oben, stufe };
          break;
        }
      }
    }
    if (!ort) {
      weitere += 1;
      continue;
    }
    gelegt.push({ links: ort.links, oben: ort.oben, h });
    const verschoben = Math.abs(ort.links - ideal) > 2 || ort.stufe > 0;
    const ankerX = Math.min(ort.links + b - 10, Math.max(ort.links + 10, e.x));
    platziert.push({
      id: e.id,
      links: ort.links,
      oben: ort.oben,
      hoehe: h,
      fuehrung: verschoben
        ? { von: { x: ankerX, y: ort.stufe > STUFEN_HOCH ? ort.oben : ort.oben + h }, bis: { x: e.x, y: ort.stufe > STUFEN_HOCH ? e.y + PIN_HOEHE : e.y - 2 } }
        : null,
    });
  }
  return { platziert, weitere };
}

/**
 * Ein aufspannender Baum über Punkte (rein, testbar): ``punkte`` ``{ id, x, z }`` → Kanten
 * ``[idA, idB]`` (Prim, nächster Nachbar zuerst). Nicht jeder mit jedem: Das wären bei fünf Boxen
 * zehn Linien statt vier.
 */
export function baumKanten(punkte) {
  const alle = (punkte || []).filter((p) => p && Number.isFinite(p.x) && Number.isFinite(p.z));
  if (alle.length < 2) return [];
  const drin = [alle[0]];
  const rest = alle.slice(1);
  const kanten = [];
  while (rest.length) {
    let best = null;
    for (const a of drin) {
      for (const c of rest) {
        const d = Math.hypot(a.x - c.x, a.z - c.z);
        if (!best || d < best.d) best = { d, a, c };
      }
    }
    rest.splice(rest.indexOf(best.c), 1);
    drin.push(best.c);
    kanten.push([best.a.id, best.c.id]);
  }
  return kanten;
}

/**
 * Die Linien einer Gruppe (rein, testbar): nur wenn sie spielt, ihre Mitglieder gelesen sind und
 * mindestens zwei davon auf der gezeigten Etage stehen. ``orte``: Kennung → ``{ x, z }`` der Boxen,
 * die hier zu sehen sind. Fehlt ein Mitglied im Bild, fehlt es auch in den Linien.
 */
export function gruppenKanten(gruppe, orte) {
  if (!gruppe || !gruppe.spielt || gruppe.stand !== 'gelesen' || !Array.isArray(gruppe.mitglieder)) return [];
  const punkte = [];
  for (const id of gruppe.mitglieder) {
    const ort = orte[id];
    if (ort) punkte.push({ id, x: ort.x, z: ort.z });
  }
  return baumKanten(punkte);
}

/** Hat das Blatt etwas zu zeigen, wo Sender starten? (rein, testbar): nur mit ``darf.quellen`` und mindestens einer Box. */
export function quellenAnbieten(daten) {
  return Boolean(daten && daten.darf && daten.darf.quellen === true && Array.isArray(daten.boxen) && daten.boxen.length > 0);
}

/**
 * Welche Box im Blatt vorgewählt ist (rein, testbar): eine, die schon gewählt war und es noch gibt;
 * sonst die erste erreichbare Box im Zimmer, das in NeonPlan gewählt ist (``geraete``: Kennung →
 * Raumkennung des Plans); sonst die erste spielende; sonst die erste erreichbare.
 */
export function boxVorwaehlen(boxen, bisher, planRaum, geraete, spielende) {
  const liste = (Array.isArray(boxen) ? boxen : []).filter((b) => b && b.erreichbar !== false);
  if (bisher && liste.some((b) => b.id === bisher)) return bisher;
  if (planRaum && geraete) {
    const imRaum = liste.find((b) => geraete[b.id] === planRaum && !b.gruppe);
    if (imRaum) return imRaum.id;
  }
  const spielend = liste.find((b) => (spielende || []).includes(b.id));
  if (spielend) return spielend.id;
  return liste.length ? liste[0].id : null;
}

/** Wo das Blatt senkrecht liegt (rein, testbar): ``{ von, bis }``, über dem Dock. */
export function blattLage(oben, dock, hoehe) {
  const grenze = dock > oben ? dock - 10 : hoehe - 70;
  const von = Math.max(8, grenze - oben < 200 ? Math.min(oben, grenze - 200) : oben);
  return { von, bis: Math.max(von + 120, grenze) };
}

/** Der Satz zur Antwort auf «klang/spielen» (rein, testbar): nie eine rohe Kennung, nur was der Hub sagt. */
export function startMeldung(status, koerper, name) {
  if (status === 200 && koerper && koerper.ok === true) {
    return koerper.sandbox === true
      ? { text: 'Testmodus: Es wurde nichts gestartet.', art: 'warn' }
      : { text: `«${name}» wird gestartet.`, art: 'ok' };
  }
  const satz = koerper && typeof koerper.detail === 'string' && koerper.detail.trim() ? koerper.detail.trim() : '';
  return { text: satz || 'Das hat nicht geklappt.', art: 'fehler' };
}

// ── Musik folgt der Bewegung (Punkt 790) ─────────────────────────────────

/** Die Beschriftung des Schalters - nie «folgt mir»: Der Hub erkennt Bewegung, keine Personen. */
export const FOLGEN_TITEL = 'Musik folgt der Bewegung';
/** Der Satz im Blatt, der es offen sagt. */
export const FOLGEN_HINWEIS =
  'Der Hub erkennt Bewegung, nicht Personen: Ein Kind oder ein Haustier im Nachbarzimmer kann die Musik mitnehmen. ' +
  'Für Kinder- und Schlafzimmer die Ruhezeit der Durchsage setzen, sonst kann die Musik dorthin ziehen.';
export const FOLGEN_NEUSTART = 'Der Hub wurde neu gestartet - die Musik folgt der Bewegung nicht mehr.';
/** So lange nach der Erkennung steht der Satz zum Neustart da (ms): wie lange der Hub einen beendeten Auftrag zeigt. */
export const FOLGEN_NEUSTART_MS = 10 * 60 * 1000;

/** Steht der Satz zum Neustart noch da? (rein, testbar) */
export function neustartSichtbar(erkannt, jetzt) {
  return Number.isFinite(erkannt) && erkannt > 0 && Number.isFinite(jetzt) && jetzt - erkannt >= 0 && jetzt - erkannt < FOLGEN_NEUSTART_MS;
}

/** Der Block ``folgen`` der Antwort, oder ``null`` (rein, testbar). */
export function folgenBlock(daten) {
  const f = daten && daten.folgen;
  return f && typeof f === 'object' ? f : null;
}

/**
 * Was zu einer Box gehört (rein, testbar): ``art`` ist ``verborgen`` (kein Recht oder keine Box: gar nichts
 * anbieten), ``nein`` (es geht nicht: ein Satz statt des Schalters), ``aus`` (Schalter aus), ``an`` (eigener
 * Auftrag läuft) oder ``fremd`` (ein anderes Konto hat ihn angelegt: nur «läuft schon», beenden nur, wo der
 * Hub es erlaubt). Die Seite rechnet kein Recht selbst: ``darf`` und die Sätze kommen vom Hub.
 */
export function folgenModell(daten, boxId) {
  const f = folgenBlock(daten);
  const nichts = { art: 'verborgen', satz: '', auftrag: null, beendet: null };
  if (!f || f.darf !== true || !boxId) return nichts;
  const auftraege = Array.isArray(f.auftraege) ? f.auftraege : [];
  const beendet = (Array.isArray(f.beendet) ? f.beendet : []).find((b) => b && b.box === boxId) || null;
  const auftrag = auftraege.find((a) => a && a.box === boxId) || null;
  if (auftrag) {
    return auftrag.eigener === true
      ? { art: 'an', satz: '', auftrag, beendet: null }
      : { art: 'fremd', satz: typeof auftrag.satz === 'string' ? auftrag.satz : '', auftrag, beendet: null };
  }
  const boxen = f.boxen && typeof f.boxen === 'object' ? f.boxen : {};
  const eine = boxen[boxId];
  if (!eine) return beendet ? { ...nichts, art: 'nein', beendet } : nichts;
  if (eine.moeglich !== true) return { art: 'nein', satz: typeof eine.satz === 'string' ? eine.satz : '', auftrag: null, beendet };
  return { art: 'aus', satz: '', auftrag: null, beendet };
}

/** Wie lange der Auftrag noch läuft (rein, testbar): «2 h 10 min», «45 min», «weniger als eine Minute». */
export function endetIn(sekunden) {
  if (!Number.isFinite(sekunden) || sekunden < 0) return '';
  const minuten = Math.floor(sekunden / 60);
  if (minuten < 1) return 'weniger als eine Minute';
  const h = Math.floor(minuten / 60);
  const m = minuten % 60;
  if (!h) return `${m} min`;
  return m ? `${h} h ${m} min` : `${h} h`;
}

/**
 * Die Zeilen unter dem Schalter bei einem laufenden eigenen Auftrag (rein, testbar). ``hubJetzt``: die Uhr des
 * Hubs zum Zeitpunkt der Antwort (``jetzt``), ``vergangen``: Sekunden seither - die Seite rechnet nie mit ihrer eigenen
 * Uhr gegen die des Hubs.
 */
export function folgenZeilen(auftrag, hubJetzt, vergangen) {
  if (!auftrag || auftrag.eigener !== true) return [];
  const zeilen = [];
  const wohin = typeof auftrag.raum === 'string' && auftrag.raum ? auftrag.raum : '';
  const woher = typeof auftrag.von === 'string' && auftrag.von ? auftrag.von : '';
  zeilen.push(wohin && woher ? `folgt der Bewegung: ${woher} → ${wohin}` : wohin ? `folgt der Bewegung: ${wohin}` : 'folgt der Bewegung');
  if (auftrag.wartet) zeilen.push('wartet auf die Ruhezeit');
  if (Number.isFinite(auftrag.endet_um) && Number.isFinite(hubJetzt)) {
    const rest = endetIn(auftrag.endet_um - hubJetzt - (Number.isFinite(vergangen) ? vergangen : 0));
    if (rest) zeilen.push(`endet in ${rest}`);
  }
  return zeilen;
}

/** Die Zeile nach dem Ende (rein, testbar): der Satz des Hubs, nie ein Grund, den die Seite selbst erfindet. */
export function beendetZeile(beendet) {
  const satz = beendet && typeof beendet.satz === 'string' ? beendet.satz.trim() : '';
  return satz ? `Folgt der Bewegung nicht mehr: ${satz}` : 'Folgt der Bewegung nicht mehr.';
}

/**
 * Hat der Hub neu gestartet, während ein eigener Auftrag lief? (rein, testbar) Ein Neustart beendet jeden Auftrag
 * und lässt keine Spur: Die Seite erkennt ihn daran, dass ``hub_seit`` wechselt.
 */
export function neustartErkannt(vorherSeit, jetztSeit, hatteAuftrag) {
  return Boolean(hatteAuftrag && Number.isFinite(vorherSeit) && Number.isFinite(jetztSeit) && vorherSeit !== jetztSeit);
}

/** Hat dieses Konto im Block einen eigenen laufenden Auftrag? (rein, testbar) */
export function hatEigenenAuftrag(daten) {
  const f = folgenBlock(daten);
  return Boolean(f && Array.isArray(f.auftraege) && f.auftraege.some((a) => a && a.eigener === true));
}

/** Der Satz zur Antwort auf ``klang/folgen`` (rein, testbar): ``null`` bei Erfolg, sonst der Satz des Hubs. */
export function folgenFehler(status, koerper) {
  if (status === 200 && koerper && koerper.ok === true) return null;
  const satz = koerper && typeof koerper.detail === 'string' && koerper.detail.trim() ? koerper.detail.trim() : '';
  return satz || 'Das hat nicht geklappt.';
}

// ═════════════════════════════════════════════════════════════════════════
// 2. Zustand
// ═════════════════════════════════════════════════════════════════════════

const SVG = 'http://www.w3.org/2000/svg';

let werkzeug = null;
let eingerichtet = false;
let pausiert = false;
let ebene = null; // Griff von anmelden()
let knopf = null;
let gruppe = null; // Griff von fensterGruppe()
let abfrageTakt = null;
let liveTakt = null;
let abmeldenMehrInfo = null;
let hoerer = false;

let modus = STANDARD_MODUS;
let daten = null; // die Antwort von GET klang
let geholt = 0; // wann (ms)
let fehlerInFolge = 0;
let laedt = false;
let generation = 0;
let letzteBeruehrung = 0;
let beruehrtUhr = 0;
let nachlesenUhr = 0;
let offeneKarte = null; // Kennung der aufgeklappten Karte
let letzteZ = null; // der letzte Zustand der Bühne
let livePlay = null; // Menge der Kennungen, die beim letzten Blick spielten
let liveStempel = '';
let letzteFrage = 0;

let blatt = null;
let blattOffen = false;
let gewaehlteBox = null;
let meldung = null; // { text, art }
let startet = false;
let schliessenUhr = 0;
let beobachter = null;
let beobachterUhr = 0;
let regler = null; // { id, wert } - ein Regler, der gerade gezogen wird
let folgenOffen = false; // läuft gerade ein Aufruf von klang/folgen
let folgenSatz = null; // { box, text } - die Absage des Hubs, bis zum nächsten Versuch
let folgenNeustart = 0; // wann (ms) die Seite merkte, dass der Hub neu gestartet hat, während ein eigener Auftrag lief
let hubSeit = null; // ``folgen.hub_seit`` der letzten Antwort
// Hatte die letzte Antwort einen eigenen Auftrag? Getrennt von ``daten`` gemerkt: Nach drei Fehlschlägen wirft die Seite
// ``daten`` weg (damit keine veralteten Karten stehen), und ein echter Neustart des Hubs dauert länger als 15 s - ohne
// diese Merkzahl wüsste sie danach nicht mehr, dass der Auftrag einmal da war, und schwiege über sein Ende.
let hatteAuftrag = false;
let blattFokus = null; // die Box, deren Chip das Blatt geöffnet hat: Sie steht in «Jetzt läuft» zuerst
let gruppenVersuche = 0; // wie oft schon nachgefragt wurde, weil der Hub die Mitglieder einer Gruppe noch las
let gruppenUhr = 0;

// Die Knoten der Ebene (leer nach jedem Aufräumen).
let gerueste = null; // { svg, ringeG, linienG, fuehrungG, karten, leiste }
const kartenKnoten = new Map(); // Kennung → Element
let weitereKnopf = null; // der eine Knopf «+ n weitere»
const ringKnoten = new Map(); // Kennung → { g, a, b, art, anim }

const zaehl = { anfragen: 0, befehle: 0, gestartet: 0, folgen: 0, zeichnungen: 0 };

function wandgeraet() {
  try {
    return Boolean(werkzeug && typeof werkzeug.wandgeraet === 'function' && werkzeug.wandgeraet());
  } catch {
    return false;
  }
}

function reduziert() {
  try {
    return typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  } catch {
    return false;
  }
}

function zustaende() {
  try {
    const panel = werkzeug && typeof werkzeug.panel === 'function' ? werkzeug.panel() : null;
    const s = panel && panel.hass && panel.hass.states;
    return s && typeof s === 'object' ? s : {};
  } catch {
    return {};
  }
}

function modelle() {
  return daten ? kartenModell(daten.karten, zustaende()) : [];
}

function darfSteuern() {
  return Boolean(daten && daten.darf && daten.darf.steuern === true);
}

/** Das Probierkonto: Der Hub nimmt die Tasten an und schaltet nichts (``darf.testmodus``). */
function imTestmodus() {
  return Boolean(daten && daten.darf && daten.darf.testmodus === true);
}

// ═════════════════════════════════════════════════════════════════════════
// 3. Anfragen
// ═════════════════════════════════════════════════════════════════════════

/** Eine Anfrage an den Hub; ``null`` bei einem Netzfehler. Zählt für Messungen. */
async function frage(pfad, inhalt, frist = 15000) {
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
  if (pausiert || laedt || !werkzeug) return;
  // «Aus» heisst: nichts zeigen und nichts fragen. Nur ein offenes Blatt (Sender starten) will Daten.
  if (modus === 'aus' && !blattOffen) return;
  laedt = true;
  letzteFrage = Date.now();
  const meine = generation;
  const antwort = await frage('klang');
  laedt = false;
  if (meine !== generation) return;
  if (antwort && antwort.status === 200 && antwort.koerper && antwort.koerper.ok === true && Array.isArray(antwort.koerper.karten)) {
    daten = antwort.koerper;
    geholt = Date.now();
    fehlerInFolge = 0;
    // Ein Neustart des Hubs beendet jeden Auftrag, ohne eine Spur zu lassen: Er fällt an ``hub_seit`` auf.
    const block = folgenBlock(daten);
    const seit = block ? block.hub_seit : null;
    if (neustartErkannt(hubSeit, seit, hatteAuftrag)) folgenNeustart = Date.now();
    if (Number.isFinite(seit)) hubSeit = seit;
    // Erst nach dem Vergleich: Die neue Antwort sagt, was **jetzt** gilt, nicht was vor dem Neustart war.
    hatteAuftrag = hatEigenenAuftrag(daten);
  } else {
    fehlerInFolge += 1;
    // Ein Hub, der nicht antwortet, soll keine Karten stehen lassen, die längst nicht mehr stimmen.
    if (fehlerInFolge >= 3) daten = null;
  }
  gruppenNachlesen();
  neuZeichnen();
}

/**
 * Die erste Antwort sagt zu einer spielenden Gruppe «unbekannt»: Der Hub liest ihre Mitglieder erst jetzt, im
 * Hintergrund. Ein paar Sekunden später noch einmal fragen, statt bis zum Ruhetakt (30 s) ohne Linien zu stehen -
 * nach jedem Neustart des Hubs wäre es sonst wieder so. Höchstens ``GRUPPE_NACHFRAGEN`` Mal.
 */
function gruppenNachlesen() {
  const gruppen = daten ? daten.gruppen : null;
  if (!(Array.isArray(gruppen) && gruppen.some((g) => g && g.spielt === true && g.stand !== 'gelesen'))) {
    gruppenVersuche = 0;
    return;
  }
  if (gruppenUhr || !gruppenNachfragen(gruppen, gruppenVersuche)) return;
  gruppenUhr = setTimeout(() => {
    gruppenUhr = 0;
    gruppenVersuche += 1;
    if (!pausiert && sichtbar()) abfragen();
  }, GRUPPE_NACHFRAGE_MS);
}

/** Einen Befehl an eine Box: immer durch ``dienst``, die Befehlsroute der Kachel (rein ein Weg). */
async function dienst(service, data) {
  zaehl.befehle += 1;
  const antwort = await frage('dienst', { domain: 'media_player', service, data }, 15000);
  if (!antwort) {
    melden('Der Hub antwortet nicht - nichts geschaltet.', 'fehler');
    return false;
  }
  const k = antwort.koerper;
  const fehler = k && Array.isArray(k.fehler) ? k.fehler : [];
  if (antwort.status !== 200 || fehler.length || (k && k.ok === false)) {
    melden('Das hat nicht geklappt.', 'fehler');
    return false;
  }
  // Das Probierkonto drückt die Taste, und nichts geschieht: Ohne diesen Satz sähe es nach einer toten Taste aus.
  if (imTestmodus()) melden('Testmodus: Es wurde nichts geschaltet.', 'hinweis');
  bald();
  return true;
}

/** Kurz nach einem Befehl noch einmal nachlesen, damit Stelle und Titel stimmen. */
function bald() {
  clearTimeout(nachlesenUhr);
  nachlesenUhr = setTimeout(() => {
    nachlesenUhr = 0;
    if (!pausiert && sichtbar()) abfragen();
  }, 2500);
}

function neuZeichnen() {
  if (ebene) ebene.neu();
  blattZeichnen();
}

// ═════════════════════════════════════════════════════════════════════════
// 4. Bausteine
// ═════════════════════════════════════════════════════════════════════════

const SCHRIFT = 'font:500 13px Figtree,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif';
const KARTE_STIL =
  `position:absolute;box-sizing:border-box;width:${KARTE_BREITE}px;overflow:hidden;pointer-events:auto;padding:7px 8px;` +
  'border-radius:14px;border:1px solid rgba(255,196,120,.45);background:rgba(14,21,38,.93);color:#e6eefc;' +
  `box-shadow:0 6px 22px rgba(0,0,0,.45);${SCHRIFT}`;
const CHIP =
  'font:inherit;color:inherit;border:0;border-radius:999px;padding:6px 12px;cursor:pointer;' +
  'background:rgba(255,255,255,.1);min-height:36px;margin:0 4px 4px 0;max-width:100%';
const CHIP_AN = 'background:rgba(255,196,120,.9);color:#1a1206';
const CHIP_AUS = 'opacity:.45;cursor:default';
const KLEIN = 'font-size:11px;line-height:1.35;color:rgba(230,238,252,.7)';
const UEBERSCHRIFT = 'font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:rgba(255,196,120,.9);margin:10px 0 5px';
const KNOEPFCHEN =
  'font:inherit;color:inherit;border:0;border-radius:9px;min-width:30px;height:30px;padding:0 6px;cursor:pointer;' +
  'background:rgba(255,255,255,.12);display:inline-flex;align-items:center;justify-content:center';
const MELDUNG_FARBE = Object.freeze({ ok: '#9be3a5', warn: '#ffd58a', fehler: '#ff9b9b' });

function el(tag, css, inhalt) {
  const k = document.createElement(tag);
  if (css) k.style.cssText = css;
  if (inhalt !== undefined && inhalt !== null) k.textContent = inhalt;
  return k;
}

function svgEl(tag, attribute) {
  const k = document.createElementNS(SVG, tag);
  for (const [name, wert] of Object.entries(attribute || {})) k.setAttribute(name, String(wert));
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
  for (const art of ['pointerdown', 'touchstart', 'mousedown']) {
    knoten.addEventListener(art, (ereignis) => ereignis.stopPropagation(), { passive: true });
  }
}

/** Die Kachel mit dem Anfangsbuchstaben - was bei uns an die Stelle des Covers tritt. */
function kachel(modell, gross) {
  const seite = gross ? 38 : 30;
  const k = el(
    'div',
    `flex:none;width:${seite}px;height:${seite}px;border-radius:${gross ? 10 : 8}px;display:flex;align-items:center;` +
      `justify-content:center;font-weight:700;font-size:${gross ? 20 : 14}px;color:${KACHEL_SCHRIFT};` +
      `background:${farbeFuer(modell.farbe)}${modell.spielt ? '' : ';opacity:.55'}`,
    modell.buchstabe || buchstabeFuer(modell.titel, modell.name),
  );
  k.setAttribute('aria-hidden', 'true');
  return k;
}

/** Ein kleiner Knopf der Karte; ohne Fähigkeit der Box gibt es ihn nicht. */
function knoepfchen(zeichen, beschriftung, beiKlick) {
  const b = el('button', KNOEPFCHEN, zeichen);
  b.type = 'button';
  b.setAttribute('aria-label', beschriftung);
  b.title = beschriftung;
  stoppen(b);
  b.addEventListener('click', (ereignis) => {
    ereignis.stopPropagation();
    beiKlick();
  });
  return b;
}

/** Die drei Knöpfe Zurück, Pause (oder Weiter spielen), Weiter - nur, was die Box kann. */
function wiedergabeKnoepfe(modell) {
  const reihe = el('div', 'display:flex;gap:3px;flex:none');
  if (!darfSteuern()) return reihe;
  const kann = modell.kann || {};
  const id = modell.id;
  if (kann.zurueck) reihe.append(knoepfchen('⏮', 'Zurück', () => dienst('media_previous_track', { entity_id: id })));
  if (kann.pause) {
    reihe.append(
      modell.spielt
        ? knoepfchen('⏸', 'Pause', () => dienst('media_pause', { entity_id: id }))
        : knoepfchen('▶', 'Weiter spielen', () => dienst('media_play', { entity_id: id })),
    );
  }
  if (kann.weiter) reihe.append(knoepfchen('⏭', 'Nächster Titel', () => dienst('media_next_track', { entity_id: id })));
  return reihe;
}

/** Der Regler für die Lautstärke; gesendet wird beim Loslassen, nicht bei jedem Pixel. */
function lautstaerkeRegler(modell) {
  const feld = el('input', 'flex:1;min-width:0;height:24px;accent-color:#ffc478;pointer-events:auto');
  feld.type = 'range';
  feld.min = '0';
  feld.max = '100';
  feld.step = '1';
  feld.value = String(modell.lautstaerke ?? 0);
  feld.setAttribute('aria-label', 'Lautstärke');
  stoppen(feld);
  // Das Loslassen auf dem Regler ist ein «click» und stiege sonst zur Karte auf: Sie klappte beim
  // Einstellen der Lautstärke zu (an der Messung gesehen).
  feld.addEventListener('click', (ereignis) => ereignis.stopPropagation());
  const id = modell.id;
  feld.addEventListener('input', () => {
    regler = { id, wert: Number(feld.value) };
  });
  feld.addEventListener('change', () => {
    const wert = Number(feld.value);
    regler = null;
    dienst('volume_set', { entity_id: id, volume_level: wert / 100 });
  });
  return feld;
}

function stummKnopf(modell) {
  const an = modell.stumm === true;
  return knoepfchen(an ? '🔇' : '🔈', an ? 'Ton wieder an' : 'Stumm', () => dienst('volume_mute', { entity_id: modell.id, is_volume_muted: !an }));
}

/** Der Balken mit der Stelle - nur wenn die Box Stelle und Dauer meldet. */
function balken(modell) {
  const stelle = stelleJetzt(modell, geholt, Date.now());
  if (stelle === null) return null;
  const zeile = el('div', `display:flex;align-items:center;gap:6px;${KLEIN}`);
  const aussen = el('div', 'flex:1;height:4px;border-radius:2px;background:rgba(255,255,255,.18);overflow:hidden');
  aussen.append(el('div', `height:100%;width:${Math.round((stelle / modell.dauer) * 100)}%;background:#ffc478`));
  zeile.append(el('span', 'min-width:34px', zeitText(stelle)), aussen, el('span', 'min-width:34px;text-align:right', zeitText(modell.dauer)));
  zeile.setAttribute('data-hp-klang-balken', '1');
  return zeile;
}

function durchsageKnopf(modell) {
  return chipKlein('Durchsage hierher', () => {
    // Nur das Ereignis: Gesendet wird in der Durchsage, mit deren Rechten und Prüfungen.
    // Zwei Blätter übereinander wären auf dem Telefon nur Durcheinander: Das Klang-Blatt geht zu.
    if (blattOffen) blattZu();
    window.dispatchEvent(new CustomEvent('homepilot:durchsage-oeffnen', { detail: { raum: modell.raum } }));
  });
}

function chipKlein(text, beiKlick) {
  const b = el('button', `${KNOEPFCHEN};font-size:12px;padding:0 10px`, text);
  b.type = 'button';
  stoppen(b);
  b.addEventListener('click', (ereignis) => {
    ereignis.stopPropagation();
    beiKlick();
  });
  return b;
}

/** Eine Zeile Text unter dem Schalter. */
function folgenText(text, farbe) {
  return el('div', `${KLEIN}${farbe ? `;color:${farbe}` : ''}`, text);
}

/** Der Schalter «Musik folgt der Bewegung» ruft den Hub und liest danach den Stand nach (ein Weg, kein Raten). */
async function folgenSetzen(box, an) {
  if (folgenOffen || pausiert) return;
  folgenOffen = true;
  folgenSatz = null;
  folgenNeustart = 0;
  neuZeichnen();
  const meine = generation;
  const antwort = await frage('klang/folgen', { box, an }, 15000);
  folgenOffen = false;
  if (meine !== generation) return;
  const satz = antwort ? folgenFehler(antwort.status, antwort.koerper) : 'Der Hub antwortet nicht - es wurde nichts geändert.';
  if (satz) folgenSatz = { box, text: satz };
  if (antwort) zaehl.folgen += 1;
  // Der Stand kommt vom Hub, nie aus der Antwort geraten: gleich nachlesen (läuft gerade eine Abfrage, kurz danach).
  if (laedt) bald();
  else await abfragen();
  neuZeichnen();
}

/**
 * Der Bereich «Musik folgt der Bewegung» einer Box (Karte und Blatt zeigen denselben): Schalter, oder - wo es
 * nicht geht - ein Satz warum, darunter die Zeilen des Hubs. Ohne Recht gibt es gar nichts.
 */
function folgenInhalt(box, hubJetzt, mitNeustart = true) {
  const m = folgenModell(daten, box);
  if (m.art === 'verborgen') return null;
  if (m.art === 'nein') {
    const texte = [{ text: m.satz || 'Das geht hier nicht.' }];
    if (m.beendet) texte.push({ text: beendetZeile(m.beendet) });
    return { art: m.art, schalter: false, an: false, texte };
  }
  const an = m.art === 'an';
  const darfBeenden = m.art === 'fremd' && m.auftrag && m.auftrag.darf_beenden === true;
  if (m.art === 'fremd' && !darfBeenden) {
    return { art: m.art, schalter: false, an: false, texte: [{ text: m.satz || 'Die Musik folgt hier schon der Bewegung.' }] };
  }
  const texte = [];
  if (m.art === 'fremd') texte.push({ text: m.satz || 'Die Musik folgt hier schon der Bewegung.' });
  const vergangen = (Date.now() - geholt) / 1000;
  for (const zeile of folgenZeilen(m.auftrag, hubJetzt, vergangen)) texte.push({ text: zeile });
  if (folgenSatz && folgenSatz.box === box) texte.push({ text: folgenSatz.text, farbe: MELDUNG_FARBE.fehler });
  if (mitNeustart && !an && neustartSichtbar(folgenNeustart, Date.now())) texte.push({ text: FOLGEN_NEUSTART, farbe: MELDUNG_FARBE.warn });
  return { art: m.art, schalter: true, an, darfBeenden: Boolean(darfBeenden), texte };
}

/**
 * Der Bereich «Musik folgt der Bewegung» einer Box (Karte und Blatt zeigen denselben): Schalter, oder - wo es
 * nicht geht - ein Satz warum, darunter die Zeilen des Hubs. Ohne Recht gibt es gar nichts.
 */
function folgenBereich(box, hubJetzt, mitNeustart = true) {
  const inhalt = folgenInhalt(box, hubJetzt, mitNeustart);
  if (!inhalt) return null;
  const wurzel = el('div', 'display:flex;flex-direction:column;gap:3px');
  wurzel.setAttribute('data-hp-folgen', inhalt.art);
  if (inhalt.schalter) {
    const schalter = el('button', `${KNOEPFCHEN};font-size:12px;padding:0 10px;align-self:flex-start${inhalt.an ? `;${CHIP_AN}` : ''}`, FOLGEN_TITEL);
    schalter.type = 'button';
    schalter.setAttribute('role', 'switch');
    schalter.setAttribute('aria-checked', inhalt.an || inhalt.darfBeenden ? 'true' : 'false');
    schalter.setAttribute('data-hp-folgen-schalter', '1');
    if (folgenOffen) schalter.disabled = true;
    stoppen(schalter);
    schalter.addEventListener('click', (ereignis) => {
      ereignis.stopPropagation();
      folgenSetzen(box, !(inhalt.an || inhalt.darfBeenden));
    });
    wurzel.append(schalter);
  }
  for (const t of inhalt.texte) wurzel.append(folgenText(t.text, t.farbe));
  return wurzel;
}

/** Wie viel Platz der Bereich in der aufgeklappten Karte braucht (rein, testbar): sonst schneidet die Karte ihn ab. */
export function folgenHoehe(inhalt) {
  if (!inhalt) return 0;
  const zeilen = inhalt.texte.reduce((summe, t) => summe + Math.max(1, Math.ceil(String(t.text).length / FOLGEN_ZEICHEN_JE_ZEILE)), 0);
  return (inhalt.schalter ? FOLGEN_SCHALTER_HOEHE + FOLGEN_ABSTAND : 0) + zeilen * FOLGEN_ZEILE_HOEHE + inhalt.texte.length * FOLGEN_ABSTAND;
}

/** Ein Stempel dessen, was ``folgenBereich`` zeigt: ändert er sich nicht, wird die Karte nicht neu gebaut. */
function folgenStempel(box) {
  const m = folgenModell(daten, box);
  if (m.art === 'verborgen') return '-';
  const a = m.auftrag;
  const rest = a && Number.isFinite(a.endet_um) ? Math.floor((a.endet_um - ((daten && daten.jetzt) || 0) - (Date.now() - geholt) / 1000) / 60) : '';
  return [m.art, m.satz, a ? `${a.raum}|${a.von}|${a.wartet}|${a.spruenge}|${a.grund}` : '', rest, m.beendet ? m.beendet.grund : '', folgenOffen, folgenSatz ? folgenSatz.text : '', neustartSichtbar(folgenNeustart, Date.now())].join('~');
}

// ═════════════════════════════════════════════════════════════════════════
// 5. Die Ebene in der Bühne
// ═════════════════════════════════════════════════════════════════════════

function geruestBauen(wurzel) {
  if (gerueste && gerueste.svg.parentNode === wurzel) return gerueste;
  wurzel.replaceChildren();
  kartenKnoten.clear();
  ringeAbraeumen();
  const svg = svgEl('svg', { width: '100%', height: '100%' });
  svg.style.cssText = 'position:absolute;inset:0;pointer-events:none;overflow:visible';
  const ringeG = svgEl('g');
  const linienG = svgEl('g');
  const fuehrungG = svgEl('g');
  svg.append(ringeG, linienG, fuehrungG);
  const karten = el('div', 'position:absolute;inset:0;pointer-events:none');
  // Rechts bleibt Platz für NeonPlans «Rundgang» (390 pt Breite: 262 bis 378 gemessen); er läge sonst auf dem zweiten Chip.
  const leiste = el('div', `position:absolute;left:8px;right:${LEISTE_RECHTS}px;top:8px;display:flex;gap:6px;pointer-events:none;overflow:hidden`);
  wurzel.append(svg, karten, leiste);
  gerueste = { svg, ringeG, linienG, fuehrungG, karten, leiste };
  return gerueste;
}

function ringeAbraeumen() {
  for (const r of ringKnoten.values()) for (const a of r.anim) a.cancel();
  ringKnoten.clear();
}

function leeren() {
  if (!gerueste) return;
  gerueste.linienG.replaceChildren();
  gerueste.fuehrungG.replaceChildren();
  gerueste.karten.replaceChildren();
  gerueste.leiste.replaceChildren();
  kartenKnoten.clear();
  for (const id of [...ringKnoten.keys()]) ringEntfernen(id);
}

function ringEntfernen(id) {
  const r = ringKnoten.get(id);
  if (!r) return;
  for (const a of r.anim) a.cancel();
  r.g.remove();
  ringKnoten.delete(id);
}

/** Die Ebene zeichnet: Ringe, Linien, Karten (breit) oder die Leiste (schmal). */
function zeichnenEbene(z) {
  letzteZ = z;
  const wurzel = ebene && ebene.wurzel;
  if (!wurzel) return;
  const g = geruestBauen(wurzel);
  if (modus === 'aus' || !daten || z.etage === null || z.etage === undefined) {
    // Nichts zu zeigen: «Alle Etagen» hat bei NeonPlan keine Pins, und «aus» heisst aus.
    leeren();
    return;
  }
  const liste = modelle();
  zaehl.zeichnungen += 1;
  const rechteck = z.buehne.getBoundingClientRect();
  const breit = istBreit(rechteck.width);
  g.svg.setAttribute('viewBox', `0 0 ${rechteck.width} ${rechteck.height}`);

  // Welche Geräte stehen auf der gezeigten Etage - mit Platz im Bild?
  const geraete = new Map();
  for (const d of z.geraete) {
    if (d && typeof d.id === 'string' && d.floorId === z.etage) geraete.set(d.id, d);
  }
  const hier = (id) => geraete.has(id) && z.etageSichtbar(z.etage);

  // ── Ringe: um jede spielende Box auf dieser Etage (auch die «mit» einer geteilten Karte)
  const spielende = new Set();
  for (const m of liste) {
    if (!m.spielt) continue;
    for (const id of [m.id, ...m.mit]) if (hier(id)) spielende.add(id);
  }
  const art = ringArt(modus, reduziert(), letzteBeruehrung, Date.now());
  for (const id of [...ringKnoten.keys()]) if (!spielende.has(id)) ringEntfernen(id);
  for (const id of spielende) ringZeichnen(g, id, geraete.get(id), z, art);

  // ── Linien der Gruppen
  g.linienG.replaceChildren();
  const orte = {};
  for (const [id, d] of geraete) orte[id] = { x: d.x, z: d.z };
  for (const gr of daten.gruppen || []) {
    for (const [a, b] of gruppenKanten(gr, orte)) {
      const p = z.projiziere(geraete.get(a).x, z.basis(z.etage) + 0.9, geraete.get(a).z);
      const q = z.projiziere(geraete.get(b).x, z.basis(z.etage) + 0.9, geraete.get(b).z);
      if (!p.vor || !q.vor) continue;
      g.linienG.append(
        svgEl('line', {
          x1: p.x, y1: p.y, x2: q.x, y2: q.y, stroke: 'rgba(120,230,255,.85)', 'stroke-width': 2, 'stroke-dasharray': '6 5',
        }),
      );
    }
  }

  // ── Karten oder Leiste
  g.fuehrungG.replaceChildren();
  if (breit) {
    g.leiste.replaceChildren();
    kartenZeichnen(g, z, rechteck, liste, hier);
  } else {
    g.karten.replaceChildren();
    kartenKnoten.clear();
    leisteZeichnen(g, imRaumZuerst(liste, z.raum, planRaumKennungen(z)), rechteck.width);
  }
}

function ringZeichnen(g, id, geraet, z, art) {
  const mitte = 24;
  const punkte = [];
  const y = z.basis(z.etage) + 0.03;
  for (let i = 0; i < mitte; i += 1) {
    const w = (i / mitte) * Math.PI * 2;
    const p = z.projiziere(geraet.x + Math.cos(w) * 0.9, y, geraet.z + Math.sin(w) * 0.9);
    if (!p.vor) return;
    punkte.push(`${p.x.toFixed(1)},${p.y.toFixed(1)}`);
  }
  let r = ringKnoten.get(id);
  if (!r) {
    const kopf = 'fill:none;transform-box:fill-box;transform-origin:50% 50%';
    const a = svgEl('polygon', { stroke: 'rgba(255,170,60,.9)', 'stroke-width': 2 });
    const b = svgEl('polygon', { stroke: 'rgba(255,170,60,.9)', 'stroke-width': 2 });
    a.style.cssText = kopf;
    b.style.cssText = kopf;
    const gruppeEl = svgEl('g');
    gruppeEl.setAttribute('data-hp-klang-ring', id);
    gruppeEl.append(a, b);
    g.ringeG.append(gruppeEl);
    r = { g: gruppeEl, a, b, art: null, anim: [] };
    ringKnoten.set(id, r);
  }
  r.a.setAttribute('points', punkte.join(' '));
  r.b.setAttribute('points', punkte.join(' '));
  ringeAnwenden(r, art);
}

/** Ringe still (zwei feste Kreise) oder bewegt (zwei wachsende, versetzt) - nur wenn sich die Art ändert. */
function ringeAnwenden(r, art) {
  if (r.art === art) return;
  r.art = art;
  for (const a of r.anim) a.cancel();
  r.anim = [];
  if (art === 'bewegt' && typeof r.a.animate === 'function') {
    const bild = [
      { transform: 'scale(.3)', opacity: 0.9 },
      { transform: 'scale(1)', opacity: 0 },
    ];
    r.anim.push(
      r.a.animate(bild, { duration: 2400, iterations: Infinity, easing: 'ease-out' }),
      r.b.animate(bild, { duration: 2400, iterations: Infinity, easing: 'ease-out', delay: -1200 }),
    );
    r.a.style.transform = '';
    r.b.style.transform = '';
    return;
  }
  r.a.style.transform = 'scale(.55)';
  r.a.style.opacity = '.75';
  r.b.style.transform = 'scale(1)';
  r.b.style.opacity = '.4';
}

/** Nach einer Berührung (oder nach zehn Sekunden ohne) die Ringe neu einstellen - ohne neu zu zeichnen. */
function ringeNeuEinstellen() {
  const art = ringArt(modus, reduziert(), letzteBeruehrung, Date.now());
  for (const r of ringKnoten.values()) ringeAnwenden(r, art);
}

function beiBeruehrung() {
  letzteBeruehrung = Date.now();
  if (modus !== 'bewegt') return;
  ringeNeuEinstellen();
  clearTimeout(beruehrtUhr);
  beruehrtUhr = setTimeout(() => {
    beruehrtUhr = 0;
    ringeNeuEinstellen();
  }, BERUEHRT_MS + 50);
}

function karteBauen(id) {
  const k = el('div', KARTE_STIL);
  k.setAttribute('data-hp-karte', id);
  stoppen(k);
  k.addEventListener('click', () => {
    offeneKarte = offeneKarte === id ? null : id;
    if (offeneKarte) abfragen();
    neuZeichnen();
  });
  return k;
}

function kartenZeichnen(g, z, rechteck, liste, hier) {
  const orte = [];
  const hat = new Map();
  for (const m of liste) {
    // Die Karte steht über der ersten Box, die auf dieser Etage zu sehen ist.
    const id = [m.id, ...m.mit].find((i) => hier(i));
    if (!id) continue;
    const ort = pinOrt(z, id, rechteck);
    if (!ort) continue;
    const offen = offeneKarte === m.id;
    const mitBalken = offen && stelleJetzt(m, geholt, Date.now()) !== null;
    orte.push({ id: m.id, x: ort.x, y: ort.y, spielt: m.spielt, hoehe: kartenHoehe(offen, mitBalken) + (offen ? folgenHoehe(folgenInhalt(m.id, daten ? daten.jetzt : null)) : 0), eigene: [m.id, ...m.mit], vorrang: offen });
    hat.set(m.id, m);
  }
  // Hindernisse: die Pins der anderen Geräte und NeonPlans eigene Flächen über dem Haus - die Etagenleiste links
  // und das offene Raumblatt rechts. Darunter lägen die Tasten der Karte, und ein Tipp träfe die Fläche (gemessen:
  // «Zurück» unter der Etagenleiste, die Karte der Wohnzimmerbox ganz unter dem Raumblatt).
  const hindernisse = [...pinRechtecke(z, rechteck), ...oberflaechenRechtecke(z, rechteck)];
  let { platziert, weitere } = kartenSetzen(orte, rechteck.width, rechteck.height, { hindernisse });
  if (weitere > 0) {
    // Der Knopf «+ n weitere» steht oben links neben «Rundgang»; eine Karte soll nicht darunter liegen.
    // Erst jetzt reserviert, weil es ihn nur gibt, wenn etwas übrig bleibt.
    ({ platziert, weitere } = kartenSetzen(orte, rechteck.width, rechteck.height, {
      hindernisse: [...hindernisse, weitereFlaeche(rechteck.width)],
    }));
  }
  const stehen = new Set(platziert.map((p) => p.id));
  // Findet selbst die aufgeklappte Karte keinen Platz (enge Bühne, viele Pins, offenes Raumblatt), bleibt sie nicht
  // «offen» und unsichtbar: Das Blatt zeigt dieselbe Box, mit denselben Tasten und mehr Platz.
  const verdraengt = offeneKarte && hat.has(offeneKarte) && !stehen.has(offeneKarte) ? offeneKarte : null;
  for (const [id, knoten] of [...kartenKnoten]) {
    if (!stehen.has(id) || knoten.parentNode !== g.karten) {
      knoten.remove();
      kartenKnoten.delete(id);
    }
  }
  for (const p of platziert) {
    const m = hat.get(p.id);
    let knoten = kartenKnoten.get(p.id);
    if (!knoten) {
      knoten = karteBauen(p.id);
      kartenKnoten.set(p.id, knoten);
      g.karten.append(knoten);
    }
    karteFuellen(knoten, m, offeneKarte === m.id);
    knoten.style.left = `${p.links}px`;
    knoten.style.top = `${p.oben}px`;
    knoten.style.height = `${p.hoehe}px`;
    if (p.fuehrung) {
      g.fuehrungG.append(
        svgEl('line', {
          x1: p.fuehrung.von.x, y1: p.fuehrung.von.y, x2: p.fuehrung.bis.x, y2: p.fuehrung.bis.y,
          stroke: 'rgba(255,196,120,.8)', 'stroke-width': 1.5,
        }),
      );
    }
  }
  weitereKnopfSetzen(g, weitere);
  if (verdraengt) {
    offeneKarte = null;
    blattAuf(verdraengt);
  }
}

/**
 * Der Knopf «+ n weitere»: **einer**, an Ort und Stelle fortgeschrieben. Früher hing jede Zeichnung einen neuen an,
 * ohne den alten zu entfernen (gemessen: 19 Knöpfe übereinander nach einer Minute) - und ein Tipp, der zwischen
 * Drücken und Loslassen auf einen frisch gebauten Knopf fiele, ginge verloren, wie bei den Tasten der Karten.
 */
function weitereKnopfSetzen(g, weitere) {
  if (weitere <= 0) {
    if (weitereKnopf) weitereKnopf.remove();
    weitereKnopf = null;
    return;
  }
  if (!weitereKnopf || weitereKnopf.parentNode !== g.karten) {
    if (weitereKnopf) weitereKnopf.remove();
    const mehr = el(
      'button',
      // Links von NeonPlans «Rundgang» (oben rechts in der Bühne), nicht darunter: Dort lag er ganz unter dem
      // Rundgang, und ein Tipp öffnete den Rundgang statt des Blatts (gemessen, drei Bühnengrössen).
      `${CHIP};position:absolute;right:${LEISTE_RECHTS}px;top:8px;pointer-events:auto;min-height:30px;padding:4px 10px;background:rgba(14,21,38,.93)`,
    );
    mehr.type = 'button';
    stoppen(mehr);
    mehr.addEventListener('click', () => blattAuf());
    g.karten.append(mehr);
    weitereKnopf = mehr;
  }
  const text = `+ ${weitere} weitere`;
  if (weitereKnopf.textContent !== text) weitereKnopf.textContent = text;
  weitereKnopf.setAttribute('data-hp-klang-weitere', String(weitere));
}

/** Die Pins der Oberfläche als Rechtecke der Bühne (nur die, die zu sehen sind); lesend und fehlertolerant. */
function pinRechtecke(z, rechteck) {
  const aus = [];
  try {
    for (const [id, pin] of z.viewer.devicePins.entries()) {
      const r = pin && pin.el && pin.el.getBoundingClientRect();
      if (!r || !(r.width > 0)) continue;
      aus.push({ id, links: r.left - rechteck.left - 3, oben: r.top - rechteck.top - 3, breite: r.width + 6, hoehe: r.height + 6 });
    }
  } catch {
    // Ohne Pins gilt die Anordnung ohne Rücksicht auf sie.
  }
  return aus;
}

/** Wo der Knopf «+ n weitere» steht (Pixel der Bühne), als Hindernis für die Karten. */
function weitereFlaeche(breite) {
  const b = 150;
  return { id: 'weitere', links: Math.max(0, breite - LEISTE_RECHTS - b), oben: 4, breite: b, hoehe: 42 };
}

/**
 * NeonPlans eigene Flächen über dem Haus als Rechtecke der Bühne (lesend, fehlertolerant): die Etagenleiste
 * (``nav.fp3d-thumbs``) und das Raumblatt (``fp3d-room-panel``, nur sein sichtbarer Inhalt - die Hülle steht
 * ohne Mausfang über die ganze Höhe). Fehlt eine, weil eine aufgefrischte Fassung sie umbenannt hat, gilt die
 * Anordnung ohne sie, wie früher.
 */
function oberflaechenRechtecke(z, rechteck) {
  const aus = [];
  const nimm = (id, r) => {
    if (r && r.width > 0 && r.height > 0) {
      aus.push({ id, links: r.left - rechteck.left - 4, oben: r.top - rechteck.top - 4, breite: r.width + 8, hoehe: r.height + 8 });
    }
  };
  try {
    const leiste = z.buehne && typeof z.buehne.querySelector === 'function' ? z.buehne.querySelector('nav.fp3d-thumbs') : null;
    if (leiste) nimm('etagen', leiste.getBoundingClientRect());
  } catch {
    // Ohne die Etagenleiste gilt die Anordnung ohne sie.
  }
  try {
    const panel = werkzeug && typeof werkzeug.panel === 'function' ? werkzeug.panel() : null;
    const blattHuelle = panel && panel.shadowRoot ? panel.shadowRoot.querySelector('fp3d-room-panel') : null;
    if (blattHuelle) {
      const innen = blattHuelle.shadowRoot ? [...blattHuelle.shadowRoot.children].filter((k) => k.tagName !== 'STYLE') : [];
      const rects = innen.map((k) => k.getBoundingClientRect()).filter((r) => r && r.width > 0 && r.height > 0);
      if (rects.length) {
        nimm('raumblatt', {
          left: Math.min(...rects.map((r) => r.left)),
          top: Math.min(...rects.map((r) => r.top)),
          width: Math.max(...rects.map((r) => r.right)) - Math.min(...rects.map((r) => r.left)),
          height: Math.max(...rects.map((r) => r.bottom)) - Math.min(...rects.map((r) => r.top)),
        });
      }
    }
  } catch {
    // Ohne das Raumblatt gilt die Anordnung ohne es.
  }
  return aus;
}

/** Der Punkt über dem Pin (Pixel der Bühne): der Pin selbst, sonst die Rechnung aus der Lage des Geräts. */
function pinOrt(z, id, rechteck) {
  try {
    const pin = z.viewer.devicePins.get(id);
    const r = pin && pin.el && pin.el.getBoundingClientRect();
    if (r && r.width > 0) return { x: r.left + r.width / 2 - rechteck.left, y: r.top - rechteck.top };
  } catch {
    // Fällt auf die Rechnung zurück.
  }
  const d = z.geraete.find((x) => x.id === id);
  if (!d) return null;
  const p = z.projiziere(d.x, z.basis(d.floorId) + 1.0, d.z);
  return p.vor ? { x: p.x, y: p.y - 18 } : null;
}

function karteFuellen(knoten, m, offen) {
  // Der Regler, der gerade gezogen wird, wird nie unter dem Finger neu gebaut.
  if (regler && regler.id === m.id) return;
  // Nur neu bauen, wenn sich etwas zeigt: Ein Tipp, der zwischen Drücken und Loslassen auf einen
  // frisch gebauten Knopf fiele, ginge sonst verloren.
  const stelle = offen ? Math.floor((stelleJetzt(m, geholt, Date.now()) ?? -2) / 2) : '';
  const stempel = [m.id, m.spielt, m.titel, m.interpret, m.app, m.name, m.mit.length, m.lautstaerke, m.stumm, m.farbe, m.buchstabe, offen, stelle, darfSteuern(), durchsageAnbieten(daten, m), JSON.stringify(m.kann || {}), offen ? folgenStempel(m.id) : ''].join('|');
  if (knoten.getAttribute('data-hp-stempel') === stempel) return;
  knoten.setAttribute('data-hp-stempel', stempel);
  knoten.replaceChildren();
  knoten.style.opacity = m.spielt ? '1' : '.82';
  // Zu: eine Zeile mit Tasten. Aufgeklappt: der ganze Titel (bis zu zwei Zeilen), die Tasten darunter -
  // sonst blieben von «Sonntagmorgen» ein paar Buchstaben übrig (an der Messung gesehen).
  const kopf = el('div', `display:flex;align-items:${offen ? 'flex-start' : 'center'};gap:8px;min-width:0`);
  const text = el('div', 'min-width:0;flex:1');
  const umbruch = 'display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;overflow-wrap:anywhere';
  const eine = 'white-space:nowrap;overflow:hidden;text-overflow:ellipsis';
  text.append(
    el('div', `font-weight:600;${offen ? umbruch : eine}`, titelText(m)),
    // Der Untertitel bleibt einzeilig: Zwei Zeilen Titel plus eine Zeile Untertitel füllen den Kopf (48 pt) genau,
    // eine dritte Zeile liesse die Karte höher werden, als die Anordnung gerechnet hat (gemessen: 15 pt abgeschnitten).
    el('div', `${eine};${KLEIN}`, untertitel(m)),
  );
  kopf.append(kachel(m, true), text);
  if (!offen) kopf.append(wiedergabeKnoepfe(m));
  knoten.append(kopf);
  if (!offen) return;
  const unten = el('div', 'display:flex;flex-direction:column;gap:6px;margin-top:8px');
  const kann = m.kann || {};
  if (darfSteuern() && (kann.zurueck || kann.pause || kann.weiter)) {
    const tasten = wiedergabeKnoepfe(m);
    tasten.style.justifyContent = 'center';
    tasten.style.gap = '12px';
    unten.append(tasten);
  }
  if (darfSteuern() && kann.lautstaerke) {
    const zeile = el('div', 'display:flex;align-items:center;gap:6px');
    zeile.append(stummKnopf(m), lautstaerkeRegler(m), el('span', `${KLEIN};min-width:30px;text-align:right`, `${m.lautstaerke ?? 0}`));
    unten.append(zeile);
  }
  const fortschritt = balken(m);
  if (fortschritt) unten.append(fortschritt);
  const folgen = folgenBereich(m.id, daten ? daten.jetzt : null);
  if (folgen) unten.append(folgen);
  const aktionen = el('div', 'display:flex;gap:6px;justify-content:flex-end');
  if (durchsageAnbieten(daten, m)) aktionen.append(durchsageKnopf(m));
  aktionen.append(
    chipKlein('Zu', () => {
      offeneKarte = null;
      neuZeichnen();
    }),
  );
  unten.append(aktionen);
  knoten.append(unten);
}

/** Schmale Bühne: höchstens zwei Chips «Küche · Titel» und «+ n», ein Tipp öffnet das Blatt. */
function leisteZeichnen(g, liste, breite) {
  g.leiste.replaceChildren();
  if (!liste.length) return;
  const stil =
    'pointer-events:auto;min-height:32px;margin:0;border-radius:999px;border:1px solid rgba(255,196,120,.45);' +
    `background:rgba(14,21,38,.93);color:#e6eefc;cursor:pointer;${SCHRIFT}`;
  const sichtbare = liste.slice(0, leistenChips(breite));
  for (const m of sichtbare) {
    const c = el('button', `${stil};display:inline-flex;align-items:center;gap:6px;min-width:0;padding:3px 10px 3px 4px`);
    c.type = 'button';
    c.setAttribute('data-hp-klang-chip', m.id);
    c.append(kachel(m, false), el('span', 'min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap', chipText(m)));
    stoppen(c);
    c.addEventListener('click', () => blattAuf(m.id));
    g.leiste.append(c);
  }
  if (liste.length > sichtbare.length) {
    const mehr = el('button', `${stil};flex:none;padding:3px 12px`, `+ ${liste.length - sichtbare.length}`);
    mehr.type = 'button';
    stoppen(mehr);
    mehr.addEventListener('click', () => blattAuf());
    g.leiste.append(mehr);
  }
}

function aufraeumenEbene() {
  ringeAbraeumen();
  kartenKnoten.clear();
  weitereKnopf = null;
  gerueste = null;
  letzteZ = null;
}

// ═════════════════════════════════════════════════════════════════════════
// 6. Das Blatt
// ═════════════════════════════════════════════════════════════════════════

const BLATT_STIL =
  'position:fixed;z-index:800;box-sizing:border-box;padding:12px 14px;border-radius:16px;overflow:auto;' +
  'border:1px solid rgba(255,196,120,.45);background:rgb(14,21,38);box-shadow:0 8px 30px rgba(0,0,0,.5);' +
  `color:#e6eefc;${SCHRIFT}`;

function dockOben(hoehe) {
  let k = knopf && knopf.element;
  let oben = 0;
  for (let i = 0; k && i < 4; i += 1, k = k.parentElement) {
    const r = typeof k.getBoundingClientRect === 'function' ? k.getBoundingClientRect() : null;
    if (r && r.width > 0 && r.height > 0 && r.height <= hoehe * 0.4) oben = oben ? Math.min(oben, r.top) : r.top;
  }
  return oben;
}

function lageLegen() {
  if (!blatt || !blatt.isConnected) return;
  const hoehe = (window.visualViewport && window.visualViewport.height) || window.innerHeight;
  const breite = window.innerWidth;
  let oben = 60;
  try {
    if (ebene && ebene.wurzel && ebene.wurzel.isConnected) {
      const r = ebene.wurzel.getBoundingClientRect();
      if (r.height > 0) oben = r.top + 8;
    }
  } catch {
    oben = 60;
  }
  const s = blatt.style;
  if (breite >= BREIT_AB) {
    s.left = '174px';
    s.right = 'auto';
    s.bottom = 'auto';
    s.width = '360px';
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

function planRaumKennungen(z = letzteZ) {
  const geraete = {};
  try {
    for (const d of (z && z.geraete) || []) if (d && typeof d.id === 'string' && d.roomId) geraete[d.id] = d.roomId;
  } catch {
    return {};
  }
  return geraete;
}

function blattZeichnen() {
  if (!blattOffen || !blatt) return;
  // Ein Regler, der gerade gezogen wird, wird nicht unter dem Finger neu gebaut.
  if (regler) return;
  const rolle = blatt.scrollTop;
  blatt.replaceChildren();
  blattInhalt(blatt);
  lageLegen();
  blatt.scrollTop = rolle;
}

function blattInhalt(wurzel) {
  const kopf = el('div', 'display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px');
  kopf.append(el('strong', 'font-size:15px', 'Klang'));
  const zuKnopf = el('button', `${CHIP};padding:2px 12px;font-size:18px;margin:0`, '×');
  zuKnopf.type = 'button';
  zuKnopf.setAttribute('aria-label', 'Schliessen');
  zuKnopf.addEventListener('click', blattZu);
  kopf.append(zuKnopf);
  wurzel.append(kopf);

  if (!daten) {
    wurzel.append(el('div', KLEIN, laedt ? 'Einen Moment …' : 'Der Hub antwortet gerade nicht.'));
  } else {
    jetztLaeuft(wurzel);
    if (quellenAnbieten(daten)) quellenBereich(wurzel);
    else if (daten.hinweis) wurzel.append(el('div', `${KLEIN};margin-top:10px`, daten.hinweis));
    gruppenZeilen(wurzel);
  }
  einstellungsZeile(wurzel);
  if (meldung) wurzel.append(el('div', `margin-top:8px;color:${MELDUNG_FARBE[meldung.art] || MELDUNG_FARBE.warn}`, meldung.text));
}

function jetztLaeuft(wurzel) {
  wurzel.append(el('div', UEBERSCHRIFT, 'Jetzt läuft'));
  const liste = blattReihenfolge(modelle(), blattFokus, letzteZ ? letzteZ.raum : null, planRaumKennungen());
  if (!liste.length) {
    wurzel.append(el('div', KLEIN, 'Gerade spielt nichts.'));
    return;
  }
  for (const m of liste) {
    const zeile = el('div', 'display:flex;flex-direction:column;gap:4px;padding:6px 0;border-top:1px solid rgba(255,255,255,.08)');
    zeile.setAttribute('data-hp-klang-zeile', m.id);
    const oben = el('div', 'display:flex;align-items:center;gap:8px;min-width:0');
    const text = el('div', 'min-width:0;flex:1');
    text.append(
      el('div', 'font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis', titelText(m)),
      el('div', `white-space:nowrap;overflow:hidden;text-overflow:ellipsis;${KLEIN}`, `${m.raum ? `${m.raum} · ` : ''}${untertitel(m)}`),
    );
    oben.append(kachel(m, false), text, wiedergabeKnoepfe(m));
    zeile.append(oben);
    if (darfSteuern() && m.kann && m.kann.lautstaerke) {
      const lauter = el('div', 'display:flex;align-items:center;gap:6px');
      lauter.append(stummKnopf(m), lautstaerkeRegler(m), el('span', `${KLEIN};min-width:30px;text-align:right`, `${m.lautstaerke ?? 0}`));
      zeile.append(lauter);
    }
    const b = balken(m);
    if (b) zeile.append(b);
    const folgen = folgenBereich(m.id, daten ? daten.jetzt : null, false);
    if (folgen) zeile.append(folgen);
    // Auf dem Telefon blendet NeonPlan sein Dock aus, sobald ein Zimmer offen ist - und damit den
    // Knopf «Durchsage». Das Klang-Blatt ist dort über die Chips der Leiste erreichbar.
    if (durchsageAnbieten(daten, m)) {
      const unten = el('div', 'display:flex;justify-content:flex-end');
      unten.append(durchsageKnopf(m));
      zeile.append(unten);
    }
    wurzel.append(zeile);
  }
  folgenHinweis(wurzel);
}

/**
 * Am Ende von «Jetzt läuft»: wo der Schalter angeboten wird, der offene Satz dazu; und die Boxen, deren Auftrag eben
 * geendet hat und die nicht mehr spielen (sie haben keine Karte mehr, aber der Grund soll nicht verschwinden).
 */
function folgenHinweis(wurzel) {
  const f = folgenBlock(daten);
  if (!f || f.darf !== true) return;
  const spielende = new Set(modelle().map((m) => m.id));
  for (const b of Array.isArray(f.beendet) ? f.beendet : []) {
    if (b && !spielende.has(b.box)) wurzel.append(el('div', `${KLEIN};margin-top:6px`, beendetZeile(b)));
  }
  if (neustartSichtbar(folgenNeustart, Date.now()) && !hatEigenenAuftrag(daten)) wurzel.append(el('div', `${KLEIN};margin-top:6px;color:${MELDUNG_FARBE.warn}`, FOLGEN_NEUSTART));
  wurzel.append(el('div', `${KLEIN};margin-top:8px`, FOLGEN_HINWEIS));
}

function quellenBereich(wurzel) {
  const spielende = modelle().filter((m) => m.spielt).map((m) => m.id);
  gewaehlteBox = boxVorwaehlen(daten.boxen, gewaehlteBox, letzteZ ? letzteZ.raum : null, planRaumKennungen(), spielende);
  wurzel.append(el('div', UEBERSCHRIFT, 'Wo soll es spielen?'));
  const boxen = el('div', 'display:flex;flex-wrap:wrap');
  for (const b of daten.boxen) {
    boxen.append(chip(b.name, () => { gewaehlteBox = b.id; blattZeichnen(); }, b.id === gewaehlteBox, b.erreichbar === false));
  }
  wurzel.append(boxen);
  const liste = (titel, art, namen) => {
    if (!namen.length) return;
    wurzel.append(el('div', UEBERSCHRIFT, titel));
    const zeile = el('div', 'display:flex;flex-wrap:wrap');
    for (const name of namen) zeile.append(chip(name, () => starten(art, name), false, startet || !gewaehlteBox));
    wurzel.append(zeile);
  };
  if ((daten.favoriten || []).length) {
    wurzel.append(el('div', UEBERSCHRIFT, 'Favoriten'));
    const zeile = el('div', 'display:flex;flex-wrap:wrap');
    for (const f of daten.favoriten) zeile.append(chip(f.name, () => starten(f.art, f.name), false, startet || !gewaehlteBox));
    wurzel.append(zeile);
  }
  liste('Sender', 'station', daten.sender || []);
  liste('Playlists', 'playlist', daten.playlists || []);
}

function gruppenZeilen(wurzel) {
  const gruppen = (daten.gruppen || []).filter((g) => g && g.name);
  if (!gruppen.length) return;
  wurzel.append(el('div', UEBERSCHRIFT, 'Gruppen'));
  for (const g of gruppen) {
    const n = Array.isArray(g.mitglieder) ? g.mitglieder.length : 0;
    const text = g.spielt ? (n ? `${g.name} · ${n} Boxen · spielt` : `${g.name} · spielt`) : `${g.name} · still`;
    wurzel.append(el('div', `${KLEIN};padding:2px 0`, text));
  }
}

function einstellungsZeile(wurzel) {
  wurzel.append(el('div', UEBERSCHRIFT, 'Karten und Ringe im Haus'));
  const zeile = el('div', 'display:flex;flex-wrap:wrap');
  const namen = { aus: 'Aus', ruhig: 'Ruhig', bewegt: 'Bewegt' };
  for (const m of MODI) zeile.append(chip(namen[m], () => modusSetzen(m), m === modus));
  wurzel.append(zeile);
  wurzel.append(
    el(
      'div',
      KLEIN,
      reduziert() ? 'Bewegung ist am Gerät reduziert: Die Ringe stehen still.' : 'Bewegt laufen die Ringe nur, solange jemand das Haus berührt.',
    ),
  );
}

function modusSetzen(neu) {
  modus = modusLesen(neu);
  speichern(SPEICHER_KEY, modus);
  ringeNeuEinstellen();
  // Aus «aus» heraus fehlen die Daten: gleich holen, nicht erst im nächsten Takt.
  if (modus !== 'aus') abfragen();
  neuZeichnen();
}

async function starten(art, name) {
  if (startet || !gewaehlteBox || pausiert) return;
  startet = true;
  meldung = null;
  blattZeichnen();
  const meine = generation;
  const antwort = await frage('klang/spielen', { box: gewaehlteBox, art, name }, 20000);
  startet = false;
  if (meine !== generation) return;
  if (!antwort) {
    meldung = { text: 'Der Hub antwortet nicht - es wurde nichts gestartet.', art: 'fehler' };
  } else {
    meldung = startMeldung(antwort.status, antwort.koerper, name);
    if (antwort.status === 200 && antwort.koerper && antwort.koerper.ok === true) {
      zaehl.gestartet += 1;
      bald();
    }
  }
  blattZeichnen();
}

function blattBeruehrt() {
  clearTimeout(schliessenUhr);
  schliessenUhr = 0;
  if (blattOffen && wandgeraet()) schliessenUhr = setTimeout(blattZu, WAND_LEERLAUF_MS);
}

function blattAuf(box) {
  if (pausiert || !werkzeug) return;
  if (box) gewaehlteBox = box;
  blattFokus = box || null;
  if (blattOffen) {
    blattZeichnen();
    return;
  }
  blattOffen = true;
  generation += 1;
  meldung = null;
  blatt = el('div', BLATT_STIL);
  blatt.setAttribute('role', 'dialog');
  blatt.setAttribute('aria-label', 'Klang');
  blatt.setAttribute('data-hp-klang-blatt', '1');
  blatt.tabIndex = -1;
  stoppen(blatt);
  for (const art of ['pointerdown', 'keydown', 'focusin']) blatt.addEventListener(art, blattBeruehrt);
  blatt.addEventListener('keydown', (ereignis) => {
    if (ereignis.key === 'Escape') {
      ereignis.stopPropagation();
      blattZu();
    }
  });
  document.body.append(blatt);
  if (gruppe) gruppe.geoeffnet();
  if (knopf) knopf.aktiv(true);
  window.addEventListener('resize', lageLegen);
  beobachten();
  blattBeruehrt();
  blattZeichnen();
  abfragen();
}

function blattZu() {
  if (!blattOffen && !blatt) return;
  blattOffen = false;
  generation += 1;
  clearTimeout(schliessenUhr);
  schliessenUhr = 0;
  window.removeEventListener('resize', lageLegen);
  nichtMehrBeobachten();
  if (blatt) blatt.remove();
  blatt = null;
  if (knopf) knopf.aktiv(false);
  meldung = null;
  startet = false;
  regler = null;
  blattFokus = null;
}

function blattUmschalten() {
  if (blattOffen) blattZu();
  else blattAuf();
}

/**
 * Das Blatt schliesst, wenn das Haus nicht mehr vor jemandem steht - beim Wechsel in den Editor.
 * Der Beobachter sieht nur den Schatten-DOM des Panels: Ein ``display:none`` am umgebenden Rahmen ändert dort
 * nichts, das Blatt bleibt in einem verborgenen Rahmen also offen. Das schadet nicht - es macht keine Anfrage
 * und keine Zeichnung (``sichtbar()`` ist falsch, Takt und Nachlesen schweigen), und niemand sieht es.
 */
function beobachten() {
  if (beobachter || typeof MutationObserver !== 'function') return;
  const panel = werkzeug && typeof werkzeug.panel === 'function' ? werkzeug.panel() : null;
  if (!panel || !panel.shadowRoot) return;
  beobachter = new MutationObserver(() => {
    clearTimeout(beobachterUhr);
    beobachterUhr = setTimeout(() => {
      beobachterUhr = 0;
      if (blattOffen && !sichtbar()) blattZu();
      else if (blattOffen) lageLegen();
    }, 120);
  });
  beobachter.observe(panel.shadowRoot, { childList: true, subtree: true });
}

function nichtMehrBeobachten() {
  clearTimeout(beobachterUhr);
  beobachterUhr = 0;
  if (beobachter) beobachter.disconnect();
  beobachter = null;
}

// ═════════════════════════════════════════════════════════════════════════
// 7. Was die Brücke ruft
// ═════════════════════════════════════════════════════════════════════════

/**
 * Was sich seit dem letzten Blick geändert hat (billig, nur Vergleiche, keine Anfrage): Titel,
 * Pegel, Zustand der Karten - dann wird neu gezeichnet. Fängt eine Box neu an zu spielen, die keine
 * Karte hat, fragt der Hub (höchstens alle fünf Sekunden) nach.
 */
function live() {
  if (pausiert || !daten) return;
  const states = zustaende();
  const liste = kartenModell(daten.karten, states);
  const teile = liste.map((m) => {
    const stelle = offeneKarte === m.id ? Math.floor((stelleJetzt(m, geholt, Date.now()) ?? 0) / 2) : '';
    return `${m.id}|${m.spielt ? 1 : 0}|${m.titel}|${m.interpret}|${m.lautstaerke}|${m.stumm}|${stelle}`;
  });
  const stempel = teile.join(';');
  if (stempel !== liveStempel) {
    liveStempel = stempel;
    neuZeichnen();
  }
  const jetztSpielend = new Set();
  for (const [id, s] of Object.entries(states)) {
    if (id.startsWith('media_player.') && s && SPIELT_WORTE.has(s.state)) jetztSpielend.add(id);
  }
  if (livePlay) {
    const bekannt = new Set(daten.karten.flatMap((k) => [k.id, ...(k.mit || [])]));
    const neu = [...jetztSpielend].some((id) => !livePlay.has(id) && !bekannt.has(id));
    if (neu && Date.now() - letzteFrage > 5000) abfragen();
  }
  livePlay = jetztSpielend;
}

function hakenMehrInfo(id) {
  if (pausiert || modus === 'aus' || typeof id !== 'string' || !daten) return false;
  const m = modelle().find((x) => x.id === id || x.mit.includes(id));
  if (!m) return false;
  if (letzteZ && istBreit(letzteZ.breite)) {
    offeneKarte = m.id;
    abfragen();
    neuZeichnen();
  } else {
    blattAuf(m.id);
  }
  return true;
}

function hoererAnlegen() {
  if (hoerer) return;
  hoerer = true;
  for (const art of ['pointerdown', 'pointermove', 'wheel', 'touchstart']) {
    window.addEventListener(art, beiBeruehrung, { capture: true, passive: true });
  }
}

function hoererAbbauen() {
  if (!hoerer) return;
  hoerer = false;
  for (const art of ['pointerdown', 'pointermove', 'wheel', 'touchstart']) {
    window.removeEventListener(art, beiBeruehrung, { capture: true });
  }
  clearTimeout(beruehrtUhr);
  beruehrtUhr = 0;
}

function einrichten() {
  if (eingerichtet) return;
  eingerichtet = true;
  modus = modusLesen(lesen(SPEICHER_KEY));
  ebene = anmelden('klang', {
    zeichnen: zeichnenEbene,
    aufraeumen: aufraeumenEbene,
    gehaengt() {
      // Dieselbe Wurzel mit denselben Kindern: nur neu zeichnen, nichts neu anlegen.
    },
  });
  gruppe = fensterGruppe('klang', blattZu);
  knopf = dockKnopf('klang', {
    name: 'Klang',
    titel: 'Was spielt, und Sender oder Playlists starten',
    beiTipp: blattUmschalten,
  });
  abfrageTakt = takt('klang', () => (blattOffen || offeneKarte ? ABFRAGE_OFFEN_MS : ABFRAGE_RUHE_MS), abfragen);
  liveTakt = takt('klang-live', 2000, live);
  if (werkzeug && typeof werkzeug.beiMehrInfo === 'function') abmeldenMehrInfo = werkzeug.beiMehrInfo(hakenMehrInfo);
  hoererAnlegen();
}

/** Von bruecke.js gerufen, mit dem Werkzeug (Anfrage, Meldezeile, Panel, Wandgerät, Mehr-Info-Haken). */
export function start(mitWerkzeug) {
  if (werkzeug) return;
  werkzeug = mitWerkzeug;
  einrichten();
}

/** Der Zugang pausiert: Blatt zu, nichts im Speicher behalten. Die Bühnenhilfe räumt die Ebene selbst ab. */
export function ruhen() {
  pausiert = true;
  blattZu();
  daten = null;
  geholt = 0;
  offeneKarte = null;
  livePlay = null;
  liveStempel = '';
  regler = null;
  // Nichts von «Musik folgt der Bewegung» bleibt im Speicher: Nach der Pause fragt die Seite den Hub neu.
  folgenOffen = false;
  folgenSatz = null;
  folgenNeustart = 0;
  hubSeit = null;
  hatteAuftrag = false;
  generation += 1;
  laedt = false;
  clearTimeout(nachlesenUhr);
  nachlesenUhr = 0;
  clearTimeout(gruppenUhr);
  gruppenUhr = 0;
  gruppenVersuche = 0;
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
  if (abfrageTakt) abfrageTakt.abmelden();
  if (liveTakt) liveTakt.abmelden();
  abfrageTakt = null;
  liveTakt = null;
  if (abmeldenMehrInfo) abmeldenMehrInfo();
  abmeldenMehrInfo = null;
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
    modus,
    ringArt: ringArt(modus, reduziert(), letzteBeruehrung, Date.now()),
    hatDaten: Boolean(daten),
    karten: daten ? daten.karten.length : 0,
    gruppen: daten ? (daten.gruppen || []).length : 0,
    offeneKarte,
    blattOffen,
    gewaehlteBox,
    kartenImBild: kartenKnoten.size,
    ringe: ringKnoten.size,
    ringeBewegt: [...ringKnoten.values()].filter((r) => r.anim.length > 0).length,
    pausiert,
    // Der Stand des Hubs, den die Seite zuletzt sah: Nach ``ruhen()`` darf er nicht überleben (Neustart-Erkennung).
    hubSeit,
    hatteAuftrag,
    zaehler: { ...zaehl },
  };
}
