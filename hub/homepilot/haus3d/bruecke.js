/**
 * 3D-Haus: die Brücke zwischen NeonPlan 3D und dem Hub (Punkt 782 der Werkbank).
 *
 * Die Oberfläche im Ordner neonplan/ ist fremd und bleibt unverändert. Sie
 * ist für Home Assistant geschrieben und erwartet dessen `hass`-Objekt:
 * Zustände, Verzeichnisse, drei Funktionen. Diese Datei baut genau das -
 * aus dem, was der Hub unter /api/haus3d/ herausgibt - und sonst nichts.
 * Übersetzt (Gerät zu Entität, Dienst zu Befehl) wird im Hub, nicht hier:
 * Die Brücke reicht durch.
 *
 * Schlichtes JavaScript ohne Bauschritt. Was hier steht, läuft so im
 * Browser, unter einer Content-Security-Policy mit script-src 'self'.
 *
 * Vier Regeln, an denen alles hängt:
 *
 *  1. Die Oberfläche erkennt Änderungen an der IDENTITÄT der Objekte.
 *     Bei jeder Änderung gibt es ein neues `hass` mit neuer Zustandskarte
 *     und einem neuen Objekt nur für das geänderte Gerät. Die
 *     Verzeichnisse bleiben dieselben Objekte, solange ihr Inhalt
 *     derselbe ist - sonst rechnet sie ihr Verzeichnis bei jedem
 *     Lichtschalter neu und zeichnet das ganze Haus.
 *  2. Das Token steht nie in einer Adresse. HTTP schickt es im Kopf, der
 *     WebSocket in der ersten Nachricht. Auch nicht im Fragment (`#zugang=`),
 *     mit dem die App die Seite öffnet: Der Browser schreibt die Adresse
 *     samt Fragment beim Laden in seinen Verlauf, und `replaceState`
 *     säubert nur die Adresszeile (gemessen, Chromium). Dort steht deshalb
 *     ein Einmal-Code, den die Brücke beim Start gegen das Token tauscht -
 *     der Eintrag im Verlauf ist danach wertlos.
 *  3. Gesprochen wird nur mit der eigenen Herkunft. Was nach aussen
 *     zeigt, sind Verweise - und vor denen fragt die Brücke nach.
 *  4. Bezahltes bleibt gesperrt. Die Brücke schaltet nichts frei und
 *     reicht keine Erweiterungspakete an die Oberfläche durch.
 */

// ── Adressen ─────────────────────────────────────────────────────────────
// Alles relativ zur Seite selbst: Die Brücke kennt keine Hub-Adresse und
// braucht keine. Was im Zugang als `url` steht, wird nie angerufen - sonst
// spräche ein 3D-Haus, das Hub A ausliefert, mit dem Token für Hub B.
const SEITE = new URL('./', location.href);
const API = new URL('../api/haus3d/', SEITE);
// Der 2D-Grundriss der App (hub: api/routes/grundriss.py): zuerst die Auskunft,
// OB einer hinterlegt ist, dann erst das Bild. Die Auskunft antwortet immer
// mit 200; das Bild antwortet ohne Grundriss mit 404 - und jede Antwort ab
// 400 schreibt der Browser als Fehler in die Konsole, auch eine erwartete.
const GRUNDRISS = new URL('../api/grundriss', SEITE);
const GRUNDRISS_BILD = new URL('../api/grundriss/bild', SEITE);
const ZUR_APP_IM_BROWSER = new URL('../', SEITE).href;
const ZUR_APP_AM_GERAET = 'homepilot://';
const WS_ADRESSE = (() => {
  const adresse = new URL('ws', API);
  adresse.protocol = adresse.protocol === 'https:' ? 'wss:' : 'ws:';
  return adresse.href;
})();
// Wohin die Adresszeile zurückgesetzt wird, wenn die Oberfläche sie verbiegt
// (Nr. 8 unten) - mit der Abfrage, die beim Öffnen dastand (?plan=, ?room=).
const HEIM = SEITE.pathname + location.search;

// ── Schlüssel im Speicher des Browsers ───────────────────────────────────
// Der Zugang, den der Code aus dem Fragment eingetauscht hat (das Token),
// liegt in sessionStorage: Er überlebt das Neuladen im selben Reiter und
// gilt nur für ihn. Ein dauerhafter Schlüssel liesse das 3D-Haus auf einem
// geteilten Gerät nach dem Abmelden als die vorige Person weiterlaufen.
// Gemessen: Chromium schreibt den sessionStorage für die Sitzungswiederherstellung
// in seinen Profilordner (Session Storage, UTF-16, bis zur nächsten Verdichtung
// lesbar). Aus dem Verlauf, den Sitzungen und der Nutzungsstatistik ist das
// Token mit dem Einmal-Code verschwunden; dieser Merker bleibt, denn ein
// Speicher, der das Neuladen übersteht, liegt immer auf der Platte.
const MERKER = 'homepilot.haus3d.zugang';
// Die Web-Fassung der App auf derselben Herkunft (app/App.tsx).
const APP_EINSTELLUNGEN = 'homepilot.settings';
// Das Wort vor dem Gleichheitszeichen im Fragment - dasselbe wie in
// app/src/lib/zugangslink.ts. Wer es ändert, ändert beide.
const MARKE = 'zugang';

// Drei Fenster der Oberfläche führen hier ins Leere. Sie führt für jedes
// selbst einen Schlüssel «nicht mehr zeigen» - die Brücke setzt ihn, bevor
// das Bündel lädt, und nur wo noch nichts steht. Das Bündel bleibt dabei
// unverändert. Die Geschenk-Kennung trägt ein Datum und wechselt mit einer
// neuen Fassung; hub/tests/test_haus3d_paket.py prüft, dass alle drei im
// mitgelieferten Bündel noch vorkommen.
const STILLE_FENSTER = [
  // «Kostenloses Konto anlegen»: ohne Verbindung zum Shop ein totes Ende,
  // und das Fenster liegt über dem Haus und fängt jeden Tipp ab.
  ['neonplan3d.news.fun_gifts_winter_2026', 'never'],
  // «Mit der Karte starten»: endet ohne Koordinaten bei einem Hinweis auf
  // Einstellungen von Home Assistant, die es hier nicht gibt.
  ['neonplan3d.mapStart', '0'],
  // Die Bitte um einen Stern auf GitHub nach zwei Wochen.
  ['neonplan3d.starAsk', '0'],
];

// ── Verbindung ───────────────────────────────────────────────────────────
// Wachsende Pause zwischen den Versuchen, in Sekunden.
const PAUSEN = [1, 2, 4, 8, 15, 30];
const PING_ALLE = 25000;
// Kommt so lange gar nichts (auch kein Pong), gilt die Leitung als tot. Ein
// Tablet, das aus dem Schlaf kommt, hält sonst einen Socket für offen, an
// dem niemand mehr hängt.
const STILLE_HOECHSTENS = 70000;
const WARTEN_STAND = 30000;
// Ein Bild darf acht Megabyte haben und geht als eine Anfrage hinaus.
const WARTEN_RUF = 120000;
const WARTEN_DIENST = 30000;
// Was ein Speichern beim Schliessen des Fensters höchstens tragen darf, in
// Bytes. Ein Browser erlaubt allen laufenden keepalive-Anfragen zusammen 64 KiB
// (in Chromium gemessen: eine mit 65 523 Bytes geht, eine mit 65 587 nicht -
// und `fetch` wirft); der Rest ist Spielraum für eine, die schon unterwegs ist.
const UEBERLEBEN_HOECHSTENS = 60000;

// Was der Hub von einem eingespielten Grundriss annimmt - gespiegelt aus
// hub/homepilot/core/haus3dplan.py (MAX_PLAN_ZEICHEN, MAX_BILD_ZEICHEN,
// MAX_BILDER, MAX_BILDER_GESAMT_ZEICHEN, MAX_TIEFE), damit die Brücke «zu
// gross» sagt, BEVOR sie Megabytes über das WLAN schickt, und nicht erst der
// Hub danach. Ein Test vergleicht jede Zahl mit der des Hubs.
const HUB_PLAN_ZEICHEN = 4000000;
const HUB_BILD_ZEICHEN = 8 * 1024 * 1024;
const HUB_BILDER = 200;
const HUB_BILDER_GESAMT = 64 * 1024 * 1024;
const HUB_TIEFE = 64;
// Wie gross eine Datei höchstens sein darf, um sie überhaupt zu lesen: der Plan
// und alle Bilder zusammen, dazu Luft für Hülle und Einrückung. Darüber wird sie
// nicht einmal gelesen: Auf einem iPad hielte ein Text von 100 MB und sein JSON
// den Speicher des Reiters für nichts besetzt. Der Faktor 2 für die Einrückung
// ist knapp (gemessen: Eine eingerückte Datei ist gut zweieinhalbmal so gross
// wie das kompakte JSON ihres Plans) - es gilt aber die Grenze der Bilder, die
// 64 MB, und ein Plan an seiner Grenze samt Bildern an ihrer kommt nicht vor.
const DATEI_HOECHSTENS = 2 * HUB_PLAN_ZEICHEN + HUB_BILDER_GESAMT + 1024 * 1024;
// Dieselben beiden Einträge wie beim Dateifeld der Oberfläche («Komplett-Backup
// wiederherstellen»): die Endung (`.json`, nach dem Namen) UND die Art
// (`application/json`), denn die Dateien-App auf dem iPad filtert nicht immer
// nach beidem zuverlässig. Ein Name wie `grundriss.neonplan.json` endet auf
// `.json`. Gemessen ist nur, dass das Feld diese Liste trägt; wie die Dateien-App
// sie auslegt, ist hier nicht zu messen (es gibt kein WebKit).
const DATEI_ENDUNGEN = '.json,application/json';
// Die beiden Dateiarten, die NeonPlan schreibt (neonplan3d-editor.js).
const FORMAT_SICHERUNG = 'neonplan3d-backup';
const FORMAT_PLAN = 'neonplan3d';

// Schliesscodes des Hubs (hub: api/routes/haus3d.py).
const CODE_ABGEMELDET = 4401;
const CODE_FENSTER_ZU = 4403;
const CODE_KEIN_ZUTRITT = 4404;
const CODE_GEBREMST = 4429;

const SVG = 'http://www.w3.org/2000/svg';

// Steckt die Seite in einem Rahmen (die Web-Fassung der App zeigt sie so)?
// Dann gehört der Rückweg der App, und die Brücke zeichnet keinen Pfeil.
const IM_RAHMEN = (() => {
  try {
    return window.self !== window.top;
  } catch {
    return true;
  }
})();

// Ein Gerät, das man mit dem Finger bedient? Die App gibt es nur für
// Telefon und Tablet - nur dort führt ihre Adresse (homepilot://) irgendwohin.
const AM_TASTGERAET = navigator.maxTouchPoints > 0;

// ── Zustand der Brücke ───────────────────────────────────────────────────
/**
 * Woher das Token kam: `link` (App, über das Fragment), `app` (Web-Fassung),
 * `offen`. Beim Start aus einem Link steht hier noch kein Token, sondern der
 * Einmal-Code (`code`) - bis `verbinden` ihn getauscht hat.
 */
let zugang = { token: '', quelle: 'offen', panel: false };
let panel = null;
let buendelDa = false;
let hass = null;

// Die Teile von `hass`, die ihre Identität behalten (Regel 1).
const OHNE_ETAGEN = Object.freeze({});
const kern = {
  states: {},
  entities: {},
  devices: {},
  areas: {},
  config: {},
  user: { name: '', is_admin: false },
  sprache: 'de',
  locale: { language: 'de' },
};

// Was seit dem letzten Bild angekommen ist. Eine Karte Kennung → letzter
// Stand, keine Liste: requestAnimationFrame ruht in verdeckten Reitern, und
// eine Liste wüchse dort über Nacht mit jedem Messwert.
const offen = { stand: null, zustaende: new Map(), bereiche: null };
let geplant = false;

const abos = new Set();
let letzteRevision = null;
let planLeer = null;
// Für welche Bildadresse im Hintergrund schon gesagt wurde, dass sie hier nie lädt.
let hintergrundGemeldet = null;
let hinweisZu = false;
let grundriss = null; // null: noch nicht nachgesehen; false: keiner; sonst Blob
// Der Grundriss aus einer Datei (Abschnitt 12): läuft gerade ein Einspielen,
// das Dateifeld (eines für die ganze Sitzung), der Knopf, der es öffnet, und
// woran die Hinweiszeile erkennt, dass sie schon so dasteht.
let einspielenLaeuft = false;
let dateiFeld = null;
let dateiKnopf = null;
let planZeileSchluessel = null;

let ws = null;
let lauf = 0;
let versuch = 0;
let wartet = null;
// Wartet die Brücke nur auf die Leitung (dann darf ein aufwachendes Tablet
// die Pause abkürzen) - oder auf eine Frist, die der Hub gesetzt hat?
let ungeduldig = false;
let ende = false;
let letzteNachricht = 0;
// Die Seite wird gerade verlassen und stirbt: Was jetzt noch hinausgeht,
// geht mit keepalive (siehe `beimVerlassen`). Lebt sie doch weiter, setzt
// `hausZurueck` es wieder zurück.
let schliesst = false;

// ═════════════════════════════════════════════════════════════════════════
// 1. Zugang finden
// ═════════════════════════════════════════════════════════════════════════

/**
 * Der Einmal-Code aus dem Fragment (rein, testbar) - gelesen wie
 * `zugangAusFragment` in app/src/lib/zugangslink.ts: alles nach `zugang=`,
 * entschlüsseln, als JSON lesen. Aber hier steht `{url, code}` und nicht
 * `{url, token}`: Ein Token gehört in keine Adresse, auch nicht in ihr
 * Fragment (Regel 2), und ein Fragment mit `token` gilt hier darum nicht als
 * Zugang. `null` heisst: kein Code darin.
 */
function zugangAusFragment(fragment) {
  const roh = String(fragment ?? '');
  const start = roh.indexOf(`${MARKE}=`);
  if (start < 0) return null;
  let gelesen;
  try {
    gelesen = JSON.parse(decodeURIComponent(roh.slice(start + MARKE.length + 1)));
  } catch {
    return null;
  }
  if (typeof gelesen !== 'object' || gelesen === null) return null;
  const url = String(gelesen.url ?? '').trim();
  const code = typeof gelesen.code === 'string' ? gelesen.code.trim() : '';
  if (!/^https?:\/\//.test(url) || !code) return null;
  return { code };
}

/** Liest einen Schlüssel als JSON-Objekt - oder `null`, was auch immer schiefgeht. */
function ausSpeicher(speicher, schluessel) {
  try {
    const gelesen = JSON.parse(speicher.getItem(schluessel) ?? 'null');
    return typeof gelesen === 'object' && gelesen !== null ? gelesen : null;
  } catch {
    // Kein Speicher (privates Fenster) oder Unsinn darin: wie nicht vorhanden.
    return null;
  }
}

/** Zeigt diese Adresse auf den Hub, der die Seite ausliefert? (rein, testbar) */
function gleicheHerkunft(adresse, herkunft) {
  try {
    return new URL(String(adresse)).origin === herkunft;
  } catch {
    return false;
  }
}

/**
 * Die Anmeldung der Web-Fassung der App auf derselben Herkunft - aber nur,
 * wenn sie auf DIESEN Hub zeigt. Zeigt sie auf einen anderen, wäre ihr Token
 * hier fremd und zählte beim Hub als Fehlversuch. Leer darf es sein: Ein Hub
 * ohne Benutzer lässt jeden herein. `null`: keine Anmeldung für diesen Hub.
 */
function zugangDerApp() {
  const app = ausSpeicher(localStorage, APP_EINSTELLUNGEN);
  if (!app || !gleicheHerkunft(app.url, location.origin)) return null;
  return {
    token: typeof app.token === 'string' ? app.token.trim() : '',
    quelle: 'app',
    panel: app.panel === true,
  };
}

/**
 * Der Einmal-Code aus dem Fragment der Adresse - oder `null`, wenn keiner
 * darin steht, er kaputt ist oder die Seite in einem Rahmen steckt. Das
 * Fragment geht nie an den Server; trotzdem wird es sofort aus der Adresszeile
 * getilgt, bevor irgendetwas anderes geschieht.
 *
 * Das säubert die Adresszeile, NICHT den Verlauf des Browsers: Er hat die
 * Adresse samt Fragment beim Laden schon aufgeschrieben (gemessen, Chromium),
 * und `replaceState` legt nur einen zweiten Eintrag daneben - der erste
 * bleibt, und die Adresszeile schlägt ihn vor. Deshalb steht im Fragment
 * KEIN Token, sondern ein Code, der einmal und zwei Minuten gilt: Der Eintrag
 * im Verlauf ist wertlos, sobald die Seite ihn eingelöst hat. Getilgt wird
 * auch ein kaputtes Fragment und eines mit `token` (das gilt hier nicht mehr
 * als Zugang, soll aber nirgends stehen bleiben).
 *
 * Es gibt genau diesen einen Weg, auf dem ein Zugang aus einer Adresse
 * übernommen wird: Beim Start nimmt den Code `zugangFinden` (getauscht wird er
 * beim Verbinden, `zugangEinloesen`), bei einem Link, der später in den
 * offenen Reiter kommt, `nachHashwechsel`.
 */
function fragmentNehmen() {
  const fragment = location.hash;
  if (!fragment.includes(`${MARKE}=`)) return null;
  try {
    history.replaceState(null, '', location.pathname + location.search);
  } catch {
    // In einem eingeschränkten Rahmen verboten - dann bleibt es stehen.
  }
  // Im Rahmen führt die App, und ihr Fragment gilt nie (sie gibt dem Rahmen
  // keines mit) - getilgt ist es trotzdem.
  if (IM_RAHMEN) return null;
  return zugangAusFragment(fragment);
}

/**
 * Den Einmal-Code beim Hub gegen das Token tauschen (`einloesen`). Die
 * Anfrage trägt keinen Zugang - sie hat noch keinen, das ist ihr Weg dazu -,
 * und der Code steht im Körper, nie in einer Adresse (Regel 2).
 *
 * Wirft nie. Es kommt eine Art zurück: `ok` (mit `token`), `tot` (der Hub
 * kennt den Code nicht mehr: eingelöst, abgelaufen oder erfunden - er sagt
 * es für alle drei gleich), `bremse` (mit `sekunden`: diese Adresse ist wegen
 * falscher Tokens draussen) oder `netz` (nicht erreichbar, ein Fehler des Hubs,
 * eine Antwort, die kein Token trägt).
 */
async function codeEinloesen(code) {
  let antwort;
  try {
    antwort = await anfrage(new URL('einloesen', API), {
      inhalt: { code },
      frist: WARTEN_STAND,
      ohneZugang: true,
    });
  } catch {
    return { art: 'netz' };
  }
  if (antwort.status === 200) {
    let gelesen = null;
    try {
      gelesen = await antwort.json();
    } catch {
      // Keine Antwort, die ein Token trägt: wie ein Netzfehler.
    }
    // Leer darf es sein: Ein Hub ohne Benutzer lässt jeden herein.
    if (gelesen && typeof gelesen.token === 'string') return { art: 'ok', token: gelesen.token };
    return { art: 'netz' };
  }
  if (antwort.status === 404) return { art: 'tot' };
  const info = await absageVon(antwort);
  return antwort.status === 429 ? { art: 'bremse', sekunden: info.sekunden } : { art: 'netz' };
}

// Der Anruf, der gerade einen Code beim Hub einlöst (`{ code, versprechen }`),
// solange er läuft; sonst null.
let einloesung = null;

/**
 * `codeEinloesen`, aber für jeden Code nur ein Anruf zugleich: Wer denselben
 * Code einlöst, solange sein Anruf noch läuft, wartet auf dessen Antwort,
 * statt selbst zu fragen.
 *
 * Der Code gilt genau einmal. Ein zweiter Anruf bekäme 404 - und das Token,
 * das der erste herausgibt, ginge an einen Lauf, der inzwischen abgelöst ist:
 * ein «Jetzt versuchen» bei stockender Verbindung, ein aufwachendes Tablet,
 * derselbe Link noch einmal eingefügt. Das Haus bliebe zu, obwohl der Hub
 * alles richtig gemacht hat. Ist der Anruf zu Ende, ist der Eintrag weg: Nach
 * «nicht erreichbar» oder einer Bremse darf der nächste Versuch wieder fragen.
 *
 * Geht die Antwort unterwegs verloren, nachdem der Hub den Code angenommen
 * hat, bleibt nur das erneute Öffnen aus der App: Ein Code, der ein zweites
 * Mal gälte, gälte auch für den Eintrag im Verlauf des Browsers - und der ist
 * genau das, wovor die Einmaligkeit schützt.
 */
function codeTauschen(code) {
  if (einloesung && einloesung.code === code) return einloesung.versprechen;
  const eintrag = { code, versprechen: null };
  eintrag.versprechen = (async () => {
    try {
      return await codeEinloesen(code);
    } finally {
      if (einloesung === eintrag) einloesung = null;
    }
  })();
  einloesung = eintrag;
  return eintrag.versprechen;
}

/** Das Token im Reiter merken, damit das Neuladen im selben Reiter weitergeht. */
function zugangMerken(token) {
  if (!token) return;
  try {
    sessionStorage.setItem(MERKER, JSON.stringify({ token }));
  } catch {
    // Ohne Speicher gilt der Zugang bis zum Neuladen.
  }
}

/**
 * Ein Link mit Zugang, der NACH dem Start im offenen Reiter ankommt (in die
 * Adresszeile eingefügt, aus dem Verlauf geholt): Ändert sich nur das
 * Fragment, lädt der Browser nicht neu. Ohne diesen Zuhörer stünde der Code
 * offen in der Adresszeile und im Verlauf, und das Haus liefe als die vorige
 * Person weiter - auch eine Tafel «Anmeldung abgelaufen» bliebe stehen,
 * obwohl man genau das getan hat, was sie verlangt.
 *
 * Also wie beim Start: tilgen, den Code gegen das Token tauschen, im Reiter
 * merken - und neu laden, denn das Haus samt Entwürfen und Abonnements gehört
 * der vorigen Person. Nur wenn der Code wirklich gegolten hat: Ein kaputtes
 * Fragment, ein toter Code (der Eintrag aus dem Verlauf), ein Hub, der nicht
 * antwortet, oder ein Sprung der Oberfläche (ohne Marke) lässt alles, wie es
 * ist - sonst bliebe die Seite in einer Schleife.
 */
async function nachHashwechsel() {
  const ausLink = fragmentNehmen();
  if (!ausLink) return;
  const getauscht = await codeTauschen(ausLink.code);
  if (getauscht.art !== 'ok') return;
  zugangMerken(getauscht.token);
  location.reload();
}

function zugangFinden() {
  // (a) Aus dem Fragment - so übergibt die App den Zugang: als Einmal-Code,
  // der beim Verbinden gegen das Token getauscht wird (`zugangEinloesen`).
  const ausLink = fragmentNehmen();
  // Im Rahmen führt die App, und nur ihre Anmeldung gilt - weder ein
  // Fragment (die App gibt dem Rahmen keines mit) noch ein im Reiter
  // gemerkter Zugang. Rahmen und App teilen sich bei gleicher Herkunft den
  // Speicher des Reiters: Wer hier einmal über einen Link mit #zugang= im
  // 3D-Haus war und danach die App öffnet, bekäme im Rahmen sonst den
  // alten Zugang - auch nachdem sich in der App jemand anderes angemeldet
  // hat. Das Haus liefe als die vorige Person weiter, mit ihren Rechten.
  if (IM_RAHMEN) return zugangDerApp() ?? { token: '', quelle: 'offen', panel: false };
  if (ausLink) return { token: '', quelle: 'link', panel: false, code: ausLink.code };
  return zugangOhneLink();
}

/** Der Zugang, wenn kein Code im Fragment steht (oder keiner mehr gilt): (b) bis (d). */
function zugangOhneLink() {
  // (b) Im selben Reiter schon einmal aus einem Code übernommen.
  const gemerkt = ausSpeicher(sessionStorage, MERKER);
  if (gemerkt && typeof gemerkt.token === 'string' && gemerkt.token) {
    return { token: gemerkt.token, quelle: 'link', panel: false };
  }
  // (c) Die Web-Fassung der App auf derselben Herkunft ist angemeldet.
  // (d) Sonst ohne Token versuchen - der offene Zugang ohne Web-Fassung.
  return zugangDerApp() ?? { token: '', quelle: 'offen', panel: false };
}

/**
 * Der Code aus dem Fragment wird gegen das Token getauscht - beim Verbinden,
 * weil dort schon der Weg für alles steht, was schiefgehen kann (Pause, Bremse,
 * «nicht erreichbar», neuer Versuch). Wahr: Der Zugang steht, es kann
 * weitergehen. Falsch: Es ist etwas anderes an der Reihe (eine Tafel, ein
 * neuer Versuch, ein neuerer Lauf).
 *
 * Ein toter Code - der Eintrag aus dem Verlauf, wieder geöffnet - ist kein
 * Fehlversuch und fragt den Hub nicht noch einmal: Gilt sonst nichts (kein im
 * Reiter gemerkter Zugang, keine Anmeldung der Web-Fassung), genügt die Tafel
 * «Öffne das 3D-Haus aus HomePilot.». Ein Stand ohne Token ginge als 401 an die
 * Bremse; ein paar solche Einträge nacheinander sperrten das Gerät aus.
 *
 * Ein Token, das der Hub herausgegeben hat, wird gesichert, auch wenn
 * inzwischen ein neuerer Lauf an der Reihe ist oder keiner mehr (die Seite
 * liegt im Zwischenspeicher des Browsers): Der Code ist verbraucht, ein neuer
 * Anruf bekäme 404, und das Token gibt es nur dieses eine Mal. Alles andere
 * - Tafel, neuer Versuch - überlässt der abgelöste Lauf dem neueren.
 */
async function zugangEinloesen(meinLauf) {
  const getauscht = await codeTauschen(zugang.code);
  if (getauscht.art === 'ok') {
    // Ein anderes Token als das vorige: Was die Erweiterungen unter dem alten
    // gesammelt haben (Bilder, Verläufe), gehört nicht in die neue Sitzung.
    erweiterungenRufen('ruhen', 'neuer-zugang');
    zugang = { token: getauscht.token, quelle: 'link', panel: false };
    zugangMerken(getauscht.token);
  }
  if (meinLauf !== lauf) return false;
  if (getauscht.art === 'ok') return true;
  if (getauscht.art === 'tot') {
    zugang = zugangOhneLink();
    if (zugang.quelle !== 'offen') return true;
    abgemeldet();
    return false;
  }
  if (getauscht.art === 'bremse') gebremst(getauscht.sekunden);
  // Der Code steht noch in `zugang`: Der nächste Versuch löst ihn wieder ein.
  else spaeter();
  return false;
}

function zugangVergessen() {
  try {
    sessionStorage.removeItem(MERKER);
  } catch {
    // Kein Speicher - dann lag dort auch nichts.
  }
}

// ═════════════════════════════════════════════════════════════════════════
// Was die Seite selbst zeigt: Tafel, Meldungen, Rückfrage
// ═════════════════════════════════════════════════════════════════════════

function knopf(text, tun, haupt = false) {
  const element = document.createElement('button');
  element.type = 'button';
  element.className = haupt ? 'knopf haupt' : 'knopf';
  element.textContent = text;
  element.addEventListener('click', tun);
  return element;
}

/**
 * Was gerade über dem Haus liegt: `tafel` und `frage` (die Rückfrage vor
 * einem Verweis). Beide führen EINE Rechnung: Geht die Rückfrage zu, während
 * die Tafel steht, darf das Haus darunter nicht frei werden.
 */
const sperren = new Set();

/**
 * Meldet an, dass etwas über dem Haus liegt (`an`) oder nicht mehr, und
 * sperrt danach, was darunter liegt: das Haus und die Meldungen; unter der
 * Rückfrage auch die Tafel.
 *
 * Nur für Auge und Zeiger zu decken genügt nicht - die Tafel und die
 * Rückfrage liegen zwar obenauf, aber hinter dem Haus in der Reihenfolge der
 * Tab-Taste: Der Fokus blieb auf einem Knopf, den niemand mehr sah, Enter
 * bediente das verdeckte Haus, und ein Vorleser las es weiter vor. `inert`
 * nimmt das Verdeckte aus Tab-Reihenfolge und Zugänglichkeitsbaum.
 */
function sperrenSetzen(wer, an) {
  if (an) sperren.add(wer);
  else sperren.delete(wer);
  const verdeckt = sperren.size > 0;
  document.getElementById('haus').inert = verdeckt;
  document.getElementById('meldungen').inert = verdeckt;
  document.getElementById('tafel').inert = sperren.has('frage');
}

/** Das Element mit dem Fokus - auch tief in den Schatten-Wurzeln der Oberfläche. */
function fokusElement() {
  let element = document.activeElement;
  while (element && element.shadowRoot && element.shadowRoot.activeElement) {
    element = element.shadowRoot.activeElement;
  }
  return element;
}

/**
 * Den Fokus setzen - aber nur, wo dieses Dokument ihn überhaupt hat. Im
 * Rahmen der App ist das nur der Fall, solange jemand im Haus bedient; liegt
 * der Fokus bei der App, zöge ein Aufruf von hier die Tastatur aus ihr
 * heraus.
 */
function fokusSetzen(element) {
  if (document.hasFocus()) element.focus();
}

// Wohin der Fokus zurückgeht, wenn das Letzte, was über dem Haus lag (Tafel
// oder Rückfrage), wieder weg ist: dorthin, wo er war, BEVOR das Erste
// aufging. Beide teilen sich diesen einen Merker, wie sie sich `sperren`
// teilen - sonst fände der Fokus nach einer Tafel unter einer Rückfrage (oder
// umgekehrt) nie mehr ins Haus.
let fokusVorher = null;

/**
 * Merkt sich, wo der Fokus liegt - aber nur für das Erste, was über das Haus
 * kommt. Liegt schon etwas darüber, steht der Fokus längst woanders (auf dem
 * Knopf der Tafel, in der Rückfrage), und das Haus hat ihn beim Sperren
 * verloren. Also VOR `sperrenSetzen` aufrufen.
 */
function fokusMerken() {
  if (sperren.size === 0) fokusVorher = fokusElement();
}

/**
 * Alles, was über dem Haus lag, ist weg: der Fokus geht dorthin zurück, wo er
 * vorher war. Sonst fiele er auf <body>, und die nächste Tab-Taste finge im
 * Editor wieder ganz oben an - der Browser nimmt dem Haus den Fokus, sobald es
 * gesperrt wird. Erst nach dem Freigeben aufrufen: Ein gesperrtes Element
 * nimmt keinen. Hat ein neuer Stand das Element inzwischen ersetzt, hängt es
 * nicht mehr am Dokument - dann fängt die Tab-Taste eben oben an.
 */
function fokusZurueck() {
  const zurueck = fokusVorher;
  fokusVorher = null;
  if (zurueck && zurueck.isConnected && zurueck !== document.body) fokusSetzen(zurueck);
}

/**
 * Der Fokus auf die Tafel: auf ihren ersten Knopf, und hat sie keinen, auf
 * sich selbst. Der erste Knopf wird im Dokument gelesen und nicht
 * mitgegeben, weil auch das Schliessen einer Rückfrage ihn braucht, und dann
 * hat niemand die Knöpfe zur Hand.
 */
function tafelFokus() {
  const tafel = document.getElementById('tafel');
  const erster = document.getElementById('tafel-knoepfe').firstElementChild;
  // Ohne diese Angabe nähme ein <div> keinen Fokus.
  if (!erster) tafel.setAttribute('tabindex', '-1');
  fokusSetzen(erster ?? tafel);
}

/**
 * Die Tafel verdeckt das Haus ganz: Laden, abgemeldet, kein Zutritt.
 *
 * Steht das Haus schon, sperrt sie es (`sperrenSetzen`) und nimmt den Fokus
 * (`tafelFokus`). Ersetzt ein neuer Versuch den Knopf («Jetzt versuchen»),
 * liegt der Fokus danach auf dem neuen und nicht auf <body>. Über einer
 * Rückfrage bleibt er bei dieser - und geht an die Tafel, sobald sie zugeht.
 */
function tafelZeigen(titel, text, knoepfe = []) {
  const tafel = document.getElementById('tafel');
  // Zuerst: Das Sperren nimmt dem Haus den Fokus.
  fokusMerken();
  document.getElementById('tafel-titel').textContent = titel;
  document.getElementById('tafel-text').textContent = text;
  document.getElementById('tafel-knoepfe').replaceChildren(...knoepfe);
  tafel.hidden = false;
  sperrenSetzen('tafel', true);
  if (sperren.has('frage')) return;
  tafelFokus();
}

function tafelWeg() {
  document.getElementById('tafel').hidden = true;
  sperrenSetzen('tafel', false);
  // Liegt noch eine Rückfrage darüber, hat sie den Fokus; er geht beim
  // Schliessen zurück. Und jeder neue Stand ruft das hier auch auf, wenn gar
  // keine Tafel stand: Dann ist der Merker leer (`fokusZurueck` leert ihn),
  // und der Fokus bleibt, wo er ist.
  if (sperren.size === 0) fokusZurueck();
}

/** Der Knopf zurück zur App - im Rahmen gibt es ihn nicht, dort führt die App. */
function zurueckKnopf() {
  return IM_RAHMEN ? [] : [knopf('Zurück zu HomePilot', zurueck, true)];
}

const dauerZeilen = new Map();
let kurzZeile = null;
let kurzUhr = null;

/**
 * Eine Zeile unten: der Satz, dahinter keine, eine oder mehrere Aktionen
 * (`{text, tun, merken}` - `merken` bekommt den gebauten Knopf, damit der
 * Aufrufer ihm später den Fokus zurückgeben kann) und, wenn `zu` da ist, das
 * Kreuz.
 *
 * Mit mindestens einer Aktion bekommt die Zeile die Klasse `stapel`: Der Satz
 * steht dann über den Knöpfen statt neben ihnen. Eine lange Knopfaufschrift
 * und ein Satz passen auf kein Telefon in eine Reihe (gemessen: 31 Punkte
 * Breite für den Satz bei 390 Punkten Fensterbreite), und der Satz würde bis
 * zur Unlesbarkeit gequetscht. Die Reihenfolge im Dokument bleibt Satz, Knöpfe,
 * Kreuz - die Tab-Taste geht so, wie man liest.
 */
function zeileBauen(text, { art = 'hinweis', aktionen = [], zu = null } = {}) {
  const zeile = document.createElement('div');
  const klassen = ['zeile'];
  if (art === 'fehler') klassen.push('fehler');
  if (aktionen.length > 0) klassen.push('stapel');
  zeile.className = klassen.join(' ');
  const wort = document.createElement('span');
  wort.textContent = text;
  zeile.append(wort);
  for (const aktion of aktionen) {
    const schalter = knopf(aktion.text, aktion.tun);
    if (typeof aktion.merken === 'function') aktion.merken(schalter);
    zeile.append(schalter);
  }
  if (zu) {
    const kreuz = document.createElement('button');
    kreuz.type = 'button';
    kreuz.className = 'zu';
    kreuz.textContent = '×';
    kreuz.setAttribute('aria-label', 'Schliessen');
    kreuz.addEventListener('click', zu);
    zeile.append(kreuz);
  }
  return zeile;
}

/** Eine kurze Meldung unten; die nächste ersetzt sie, ein Tipp schliesst sie. */
function melden(text, art = 'hinweis') {
  const satz = String(text ?? '').trim();
  if (!satz) return;
  clearTimeout(kurzUhr);
  kurzZeile?.remove();
  const weg = () => {
    clearTimeout(kurzUhr);
    kurzZeile?.remove();
    kurzZeile = null;
  };
  kurzZeile = zeileBauen(satz, { art });
  kurzZeile.addEventListener('click', weg);
  document.getElementById('meldungen').append(kurzZeile);
  kurzUhr = setTimeout(weg, meldeDauer(satz, art));
}

/**
 * Wie lange eine kurze Meldung steht (rein, testbar): mindestens fünf, bei
 * einem Fehler acht Sekunden - und bei einem langen Satz so lange, wie man zum
 * Lesen braucht (zwei Sekunden und 65 Millisekunden je Zeichen, höchstens
 * zwanzig). Die Sätze zum Einspielen einer Datei sind lang («Inzwischen ist im
 * Haus etwas gezeichnet - ...»), und eine Antwort, die weg ist, bevor man sie
 * gelesen hat, ist keine.
 */
function meldeDauer(satz, art) {
  const mindestens = art === 'fehler' ? 8000 : 5000;
  return Math.min(20000, Math.max(mindestens, 2000 + 65 * String(satz).length));
}

/** Eine Zeile, die stehen bleibt, bis ihr Grund weg ist. `null` räumt sie ab. */
function dauerMeldung(name, text, optionen) {
  dauerZeilen.get(name)?.remove();
  dauerZeilen.delete(name);
  if (!text) return;
  const zeile = zeileBauen(text, optionen);
  dauerZeilen.set(name, zeile);
  document.getElementById('meldungen').prepend(zeile);
}

// ═════════════════════════════════════════════════════════════════════════
// 2. Verbinden
// ═════════════════════════════════════════════════════════════════════════

function kopf(mitInhalt = false, mitZugang = true) {
  const zeilen = {};
  // Ohne Token gar keinen Kopf schicken: «Bearer » mit nichts dahinter ist
  // kein leeres Token, sondern ein kaputter Kopf. Und wo die Anfrage den
  // Zugang erst holt (`einloesen`), bekommt der Hub keinen gezeigt - auch
  // nicht den der Person, die vorher im Reiter war.
  if (mitZugang && zugang.token) zeilen.Authorization = `Bearer ${zugang.token}`;
  if (mitInhalt) zeilen['Content-Type'] = 'application/json';
  return zeilen;
}

/**
 * Eine Anfrage an den Hub, mit Frist. Wirft bei Netzfehler und Fristablauf.
 *
 * Die Frist gilt bis zum letzten Byte: Der Körper wird hier gelesen, nicht
 * erst vom Aufrufer. `fetch` löst schon auf, wenn die Kopfzeilen da sind - ein
 * Wecker, der dort endete, liesse eine Antwort hängen, die nach den
 * Kopfzeilen stockt (halboffene Verbindung am Rand der WLAN-Reichweite). Dann
 * gäbe es für immer keinen neuen Versuch, `callWS` bliebe offen und
 * `callService` ohne Meldung.
 *
 * Zurück kommt, was die Aufrufer brauchen: `status`, `headers` und den
 * schon gelesenen Körper über `json()` (oder `blob()`, mit `alsBlob`). Ein
 * Körper, der bloss kein JSON ist (ein Proxy antwortet mit HTML), lässt
 * `json()` werfen - wie vorher, und erst dort, wo er gebraucht wird.
 */
async function anfrage(adresse, { inhalt, frist, alsBlob = false, ueberleben = false, ohneZugang = false }) {
  const abbruch = new AbortController();
  const uhr = setTimeout(() => abbruch.abort(), frist);
  const koerper = inhalt === undefined ? undefined : JSON.stringify(inhalt);
  try {
    const antwort = await fetch(adresse, {
      method: inhalt === undefined ? 'GET' : 'POST',
      headers: kopf(inhalt !== undefined, !ohneZugang),
      body: koerper,
      // Soll die Anfrage die Seite überleben (sie wird gerade geschlossen),
      // läuft sie über das Ende des Dokuments hinaus weiter. Die Frist stört
      // das nicht: Ihr Wecker stirbt mit der Seite, und niemand ruft dann noch abort().
      // Ob der Körper dafür klein genug ist, prüft der Aufrufer VORHER (`ruf`):
      // Hier scheiterte es erst im Browser, und beim Entladen kommt dessen
      // Ablehnung nie an. Eine zu grosse Anfrage geht auch nie als gewöhnliche hinaus.
      keepalive: ueberleben,
      cache: 'no-store',
      credentials: 'omit',
      referrerPolicy: 'no-referrer',
      signal: abbruch.signal,
    });
    let gelesen;
    try {
      gelesen = { wert: alsBlob ? await antwort.blob() : await antwort.json() };
    } catch (fehler) {
      // Hat die Frist abgebrochen, ist das ein Netzfehler wie jeder andere.
      if (abbruch.signal.aborted) throw fehler;
      gelesen = { fehler };
    }
    const lesen = async () => {
      if ('fehler' in gelesen) throw gelesen.fehler;
      return gelesen.wert;
    };
    return { status: antwort.status, headers: antwort.headers, json: lesen, blob: lesen };
  } finally {
    clearTimeout(uhr);
  }
}

/**
 * Ob ein Körper klein genug ist, um das Schliessen der Seite zu überleben
 * (rein, testbar). Gezählt wird in Bytes, nicht in Zeichen: Ein Umlaut zählt
 * zwei. Was darüber liegt, nimmt der Browser nicht an: `fetch` liefert ein
 * abgelehntes Versprechen - und das kommt beim Entladen nie an (gemessen: kein
 * `catch` läuft). Das Wissen muss deshalb VOR dem Senden da sein (`ruf`).
 */
function passtZumUeberleben(koerper) {
  return typeof koerper === 'string' && new TextEncoder().encode(koerper).length <= UEBERLEBEN_HOECHSTENS;
}

/**
 * Was der Hub zu einer Absage sagt (rein, testbar).
 *
 * `detail` kommt in zwei Formen: als Satz («Rolle 'gast' darf das nicht»)
 * oder als Objekt `{message, grund, gilt_ab}`, wenn nur die Uhr dagegen ist
 * (Punkt 624). Wer nur eine Form liest, zeigt bei der anderen
 * «[object Object]» oder gar nichts.
 */
function absageLesen(koerper, wiederNach) {
  const detail = koerper && typeof koerper === 'object' ? koerper.detail : null;
  const sekunden = wiederNach == null || wiederNach === '' ? NaN : Number(wiederNach);
  const info = { satz: '', giltAb: null, sekunden: Number.isFinite(sekunden) ? sekunden : null };
  if (typeof detail === 'string') info.satz = detail;
  else if (detail && typeof detail === 'object') {
    if (typeof detail.message === 'string') info.satz = detail.message;
    if (typeof detail.gilt_ab === 'string') info.giltAb = detail.gilt_ab;
  }
  return info;
}

async function absageVon(antwort) {
  let koerper = null;
  try {
    koerper = await antwort.json();
  } catch {
    // Kein JSON (ein Proxy antwortet mit HTML): dann eben ohne Satz.
  }
  return absageLesen(koerper, antwort.headers.get('Retry-After'));
}

/**
 * 401, 403 und 429 auf die Frage nach dem Stand betreffen die Anmeldung
 * selbst. `true`: Die Brücke hat übernommen (Tafel steht). Für die Absage
 * auf einen einzelnen Aufruf gilt `absageBeimAufruf` weiter unten.
 */
function zutrittVerloren(status, info) {
  if (status === 401) abgemeldet();
  else if (status === 403 && info.giltAb) pause(info.giltAb, info.satz);
  else if (status === 403) keinZutritt(info.satz);
  else if (status === 429) gebremst(info.sekunden);
  else return false;
  return true;
}

let zutrittFrage = null;

/**
 * Ein 401 oder 403 auf einen einzelnen Aufruf (Dienst, Befehl) heisst noch
 * nicht, dass der Zutritt weg ist. Der Hub lehnt mit 403 auch EINEN Befehl
 * ab («Türschloss und Alarmanlage schalten die Erwachsenen», eine Rolle,
 * die nur zusehen darf) - reicht eine Route so eine Absage einmal ungefiltert
 * durch, stünde nach einem einzigen Tipp «Kein Zutritt» über dem ganzen Haus,
 * und zwar bis zum Neuladen.
 *
 * Wer wirklich nicht mehr hereindarf, sagt allein der Stand: Ihn gibt der
 * Hub jedem, der das Haus sehen darf. Also dort nachsehen - und erst dessen
 * Absage gilt. Mehrere Absagen zugleich fragen nur einmal.
 */
function zutrittNachsehen() {
  if (ende || zutrittFrage) return;
  const meinLauf = lauf;
  zutrittFrage = (async () => {
    try {
      const antwort = await anfrage(new URL('stand', API), { frist: WARTEN_STAND });
      if (antwort.status === 200 || meinLauf !== lauf) return;
      zutrittVerloren(antwort.status, await absageVon(antwort));
    } catch {
      // Nicht erreichbar: Das merkt die Leitung selbst und verbindet neu.
    } finally {
      zutrittFrage = null;
    }
  })();
}

/**
 * Die Absage auf einen einzelnen Aufruf einordnen. `true`: Die Brücke hat
 * übernommen (Pause oder Bremse - beide nennen ihre Frist selbst und
 * gelten sofort). Bei 401 und einem 403 ohne Frist wird nur nachgesehen;
 * der Aufrufer meldet seinen Fehler wie jeden anderen.
 */
function absageBeimAufruf(status, info) {
  if (status === 401 || (status === 403 && !info.giltAb)) {
    zutrittNachsehen();
    return false;
  }
  return zutrittVerloren(status, info);
}

function wsZu() {
  const alt = ws;
  ws = null;
  if (!alt) return;
  // Erst die Ohren abnehmen, dann schliessen: Der Abschied einer alten
  // Leitung soll nicht als Abriss der neuen gelten.
  alt.onopen = alt.onmessage = alt.onclose = alt.onerror = null;
  try {
    alt.close();
  } catch {
    // Schon zu.
  }
}

function anhalten() {
  clearTimeout(wartet);
  wartet = null;
  ungeduldig = false;
  lauf += 1;
  wsZu();
}

/**
 * Die Seite wird verlassen (Fenster zu, Neuladen, andere Adresse).
 *
 * Die Oberfläche speichert eine Änderung erst nach 700 ms Ruhe. Wer in dieser
 * Zeit das Fenster schliesst oder neu lädt, verliert sie: NeonPlan sichert
 * auf `pagehide` nicht (dort hängt nur seine Diagnose, die der Hub abstellt),
 * hört auf `unload` gar nicht und legt vorher auch keinen Entwurf im Browser
 * ab (den gibt es nur nach einem gescheiterten Speichern). Es sichert
 * genau dann, wenn sein Element aus dem Dokument genommen wird
 * (`hostDisconnected` ruft `flush`) - also nehmen wir es heraus, hier, wo die
 * Seite ohnehin stirbt. Das Speichern geht über `callWS` und von dort mit
 * keepalive hinaus (`schliesst`); ohne überlebt es das Neuladen nicht.
 *
 * Nicht bei `persisted`: Dann friert der Browser die Seite nur ein und holt
 * sie später lebendig zurück (Wischen «zurück» am iPad) - ein abgebautes Haus
 * wäre dann leer. Dort läuft der Zeitgeber nach der Rückkehr weiter; verwirft
 * der Browser den Eintrag vorher, ist die Änderung weg.
 *
 * Ein Plan über `UEBERLEBEN_HOECHSTENS` Bytes geht dabei gar nicht hinaus,
 * sondern wird sofort abgelehnt (`ruf`): NeonPlan legt dann selbst seinen
 * Entwurf im Browser an und bietet ihn beim nächsten Öffnen an.
 *
 * Grenzen, die bleiben: Läuft gerade ein Speichern, wartet NeonPlan auf dessen
 * Ende, das die Seite nicht mehr erlebt. Das gilt auch für den Entwurf: Lag
 * einer von einem früheren, gescheiterten Speichern schon im Browser, löscht
 * ihn die sterbende Seite nach einem geglückten Speichern nicht (NeonPlan tut
 * das erst bei der Antwort), und die nächste Seite bietet ihn an - mit dem
 * Zeitpunkt; «Verwerfen» ist dann richtig. Die Brücke löscht ihn bewusst nicht:
 * Sie schreibt nicht in NeonPlans Schlüssel, und ein Löschen bei einem
 * Speichern, dessen Ausgang sie nicht erlebt, wäre geraten. Wo ein Browser die Seite ohne
 * `pagehide` abräumt (auf Telefonen kann das vorkommen), geschieht hier nichts.
 * Und nimmt die App nur den Rahmen aus ihrem Dokument (die Seite der App
 * lebt weiter), ist der Speicher des Rahmens nach dem Ereignis nicht mehr
 * erreichbar (gemessen: `localStorage` wirft dort ab dem ersten Mikrotakt):
 * Ein Plan über der Grenze verliert dann die Änderung ohne Entwurf. Die App
 * hält den Rahmen nach dem ersten Besuch verborgen statt ihn zu entfernen
 * (`Haus3dBleibt`); entfernt wird er nur, wenn der Zugang wechselt oder das
 * 3D-Haus abgeschaltet wird.
 */
function beimVerlassen(ereignis) {
  anhalten();
  // Bilder und Speicher der Erweiterungen frei; sie hängen sich wieder, wenn die
  // Seite doch weiterlebt und der Hub einen Stand gibt (`standGekommen`).
  erweiterungenRufen('ruhen', 'verlassen');
  if (ereignis && ereignis.persisted) return;
  if (!panel || !panel.isConnected) return;
  schliesst = true;
  panel.remove();
}

/**
 * Das Haus wieder einhängen, das `beimVerlassen` herausgenommen hat - für den
 * Fall, dass die Seite doch weiterlebt (ein Browser, der sie nach einem
 * `pagehide` ohne `persisted` behält). Sonst bliebe «Wird geladen …» bis zum
 * Neuladen: Das Element ist weg, und `einhaengen` baut keines neu, solange
 * `panel` gesetzt ist. `schliesst` heisst: Wir haben es herausgenommen (und
 * `panel` ist gesetzt). Gibt wahr zurück, wenn es etwas einhängen musste -
 * dann fehlt auch die Leitung: `anhalten` hat sie geschlossen.
 */
function hausZurueck() {
  if (!schliesst) return false;
  schliesst = false;
  document.getElementById('haus').replaceChildren(panel);
  return true;
}

/**
 * Das Token gilt nicht (mehr). Den gemerkten Zugang löschen und NICHT neu
 * verbinden: Ein hinausgeworfenes Gerät, das im Takt weiterklopft, sperrt
 * am Ende die ganze Adresse - dann kommt auch die Anmeldemaske der App
 * nicht mehr durch (der Fehler aus Punkt 579).
 */
function abgemeldet() {
  ende = true;
  anhalten();
  erweiterungenRufen('ende', 'abgemeldet');
  zugangVergessen();
  if (zugang.quelle === 'link') {
    tafelZeigen('Anmeldung abgelaufen', 'Öffne das 3D-Haus neu aus HomePilot.', zurueckKnopf());
  } else if (zugang.quelle === 'app' && zugang.token) {
    tafelZeigen(
      'Anmeldung abgelaufen',
      'Melde dich in HomePilot neu an und öffne das 3D-Haus dann wieder.',
      zurueckKnopf(),
    );
  } else {
    tafelZeigen('3D-Haus', 'Öffne das 3D-Haus aus HomePilot.', zurueckKnopf());
  }
}

/** Der Hub lässt diese Person grundsätzlich nicht herein (Gäste). Endgültig. */
function keinZutritt(satz) {
  ende = true;
  anhalten();
  erweiterungenRufen('ende', 'kein-zutritt');
  tafelZeigen('Kein Zutritt', satz || 'Das 3D-Haus ist für dieses Konto nicht freigegeben.', zurueckKnopf());
}

/** «Dein Zugang gilt ab 07:00 wieder.» - wie `Zugangsgrund.satz` im Hub (rein, testbar). */
function fensterSatz(wann, jetzt) {
  const zwei = (zahl) => String(zahl).padStart(2, '0');
  const uhrzeit = `${zwei(wann.getHours())}:${zwei(wann.getMinutes())}`;
  // Am Freitag «ab 08:00» hiesse morgen früh - gemeint ist vielleicht
  // Donnerstag. Liegt mehr als ein Tag dazwischen, steht das Datum dabei.
  if (wann.getTime() - jetzt.getTime() > 86400000) {
    return `Dein Zugang gilt ab ${zwei(wann.getDate())}.${zwei(wann.getMonth() + 1)}. ${uhrzeit} wieder.`;
  }
  return `Dein Zugang gilt ab ${uhrzeit} wieder.`;
}

/**
 * Zeitfenster zu (Punkt 624): eine Pause mit bekanntem Ende, kein Rauswurf.
 * Bis dahin warten und den Satz zeigen - nicht dazwischen anklopfen.
 */
function pause(giltAb, satz) {
  anhalten();
  erweiterungenRufen('ruhen', 'pause');
  const wann = new Date(String(giltAb));
  const jetzt = new Date();
  const bekannt = Number.isFinite(wann.getTime());
  // Fünf Sekunden Luft, damit die Uhr des Hubs sicher auch so weit ist.
  // Ist die Zeit unlesbar, in fünf Minuten nachsehen; und nie länger als
  // zwölf Stunden am Stück warten - der Browser kann keine längeren Wecker.
  const warten = bekannt ? wann.getTime() - jetzt.getTime() + 5000 : 300000;
  // Mit dem Weg zurück: Wer hier wartet, soll nicht auf einer Seite ohne
  // Ausgang stehen, bis die Uhr so weit ist.
  tafelZeigen(
    'Pause',
    satz || (bekannt ? fensterSatz(wann, jetzt) : 'Dein Zugang ist gerade geschlossen.'),
    zurueckKnopf(),
  );
  wartet = setTimeout(verbinden, Math.min(Math.max(warten, 30000), 43200000));
}

/** Zu viele Fehlversuche von dieser Adresse: die genannten Sekunden abwarten. */
function gebremst(sekunden) {
  anhalten();
  erweiterungenRufen('ruhen', 'bremse');
  const zahl = Number.isFinite(sekunden) && sekunden > 0 ? Math.ceil(sekunden) : 60;
  tafelZeigen(
    'Zu viele Fehlversuche',
    `Der Hub nimmt von diesem Gerät gerade nichts an. In ${zahl} Sekunden geht es von selbst weiter.`,
    zurueckKnopf(),
  );
  wartet = setTimeout(verbinden, (zahl + 1) * 1000);
}

/** Die Leitung ist weg, ohne dass der Hub etwas gegen uns hat: später wieder. */
function spaeter() {
  anhalten();
  const sekunden = PAUSEN[Math.min(versuch, PAUSEN.length - 1)];
  versuch += 1;
  if (panel && document.getElementById('tafel').hidden) {
    // Das Haus bleibt stehen, mit dem letzten Stand - nur der Hinweis kommt dazu.
    dauerMeldung('verbindung', 'Verbindung zum Hub unterbrochen - neuer Versuch läuft …', { art: 'fehler' });
  } else {
    // Noch kein Haus, oder die Tafel stand schon (Pause, Bremse): Dann
    // bleibt es verdeckt, bis der Hub wieder einen Stand herausgibt.
    tafelZeigen('Hub nicht erreichbar', 'Der nächste Versuch läuft von selbst.', [
      knopf('Jetzt versuchen', sofortVerbinden),
    ]);
  }
  ungeduldig = true;
  wartet = setTimeout(verbinden, sekunden * 1000);
}

function sofortVerbinden() {
  if (ende) return;
  versuch = 0;
  verbinden();
}

/**
 * Verbinden: zuerst den Stand über HTTP holen, dann den WebSocket öffnen.
 *
 * In dieser Reihenfolge, weil HTTP sagen kann, WARUM es nicht geht (401,
 * 403 mit Satz, 429 mit Frist). Ein WebSocket, dessen Handschlag an einem
 * Proxy scheitert, kennt nur «1006, abgebrochen».
 */
async function verbinden() {
  if (ende) return;
  anhalten();
  const meinLauf = lauf;
  // Kam der Zugang als Einmal-Code aus dem Fragment, wird er zuerst getauscht.
  if (zugang.code && !(await zugangEinloesen(meinLauf))) return;
  let antwort;
  try {
    antwort = await anfrage(new URL('stand', API), { frist: WARTEN_STAND });
  } catch {
    if (meinLauf === lauf) spaeter();
    return;
  }
  if (meinLauf !== lauf) return;
  if (antwort.status !== 200) {
    const info = await absageVon(antwort);
    if (meinLauf !== lauf) return;
    if (!zutrittVerloren(antwort.status, info)) spaeter();
    return;
  }
  let stand;
  try {
    stand = await antwort.json();
  } catch {
    stand = null;
  }
  if (meinLauf !== lauf) return;
  if (!stand || typeof stand !== 'object' || typeof stand.states !== 'object') {
    spaeter();
    return;
  }
  standGekommen(stand, false);
  wsOeffnen(meinLauf);
}

function wsOeffnen(meinLauf) {
  let leitung;
  try {
    leitung = new WebSocket(WS_ADRESSE);
  } catch {
    spaeter();
    return;
  }
  ws = leitung;
  letzteNachricht = Date.now();
  leitung.onopen = () => {
    // Das Token in der ersten Nachricht, nicht in der Adresse (Regel 2):
    // Adressen stehen in Protokollen von Proxys und im Verlauf.
    leitung.send(JSON.stringify({ type: 'anmelden', token: zugang.token }));
  };
  leitung.onmessage = (ereignis) => {
    if (meinLauf !== lauf) return;
    letzteNachricht = Date.now();
    let nachricht;
    try {
      nachricht = JSON.parse(ereignis.data);
    } catch {
      return;
    }
    if (nachricht && typeof nachricht === 'object') nachrichtVomHub(nachricht);
  };
  leitung.onclose = (ereignis) => {
    if (meinLauf !== lauf) return;
    ws = null;
    leitungZu(ereignis.code, ereignis.reason);
  };
}

function leitungZu(code, grund) {
  if (code === CODE_ABGEMELDET) abgemeldet();
  // Der Grund ist hier die Zeit, ab der es weitergeht, nicht der Satz.
  else if (code === CODE_FENSTER_ZU) pause(grund, '');
  else if (code === CODE_KEIN_ZUTRITT) keinZutritt(grund);
  // Der Grund sind die Sekunden bis zum nächsten erlaubten Versuch.
  else if (code === CODE_GEBREMST) gebremst(Number(grund));
  else spaeter();
}

function nachrichtVomHub(nachricht) {
  switch (nachricht.type) {
    case 'stand':
      standGekommen(nachricht, true);
      break;
    case 'zustand':
      vormerken(nachricht);
      einplanen();
      break;
    case 'bereiche':
      if (nachricht.areas && typeof nachricht.areas === 'object') {
        offen.bereiche = nachricht.areas;
        einplanen();
      }
      break;
    case 'plan':
      planGemeldet(nachricht.revision, nachricht.plan);
      break;
    default:
      // «pong» und alles, was eine spätere Fassung des Hubs dazuerfindet.
      break;
  }
}

function standGekommen(stand, ueberLeitung) {
  // Der Hub gibt heraus: Was Pause oder Bremse bei den Erweiterungen angehalten hat, läuft wieder.
  erweiterungenRufen('weiter');
  if (ueberLeitung) {
    // Erst der Stand über den WebSocket heisst: Die Leitung steht. Dann
    // beginnt die Pause beim nächsten Abriss wieder von vorn. Nach dem
    // Stand über HTTP allein NICHT - hinter einem Proxy, der keine
    // WebSockets durchlässt, klopfte die Brücke sonst im Sekundentakt.
    versuch = 0;
    dauerMeldung('verbindung', null);
  }
  // Was vor dem Stand vorgemerkt war, ist mit ihm überholt.
  offen.zustaende.clear();
  offen.bereiche = null;
  offen.stand = stand;
  einplanen();
  // Während die Leitung weg war, kann jemand gespeichert haben - oder der
  // Hub kam mit einer zurückgespielten Sicherung wieder. Die Revision im
  // Stand sagt es, und die Oberfläche lädt den Plan dann neu.
  const plan = stand.plan && typeof stand.plan === 'object' ? stand.plan : {};
  if (typeof plan.leer === 'boolean' && planLeer === null) planLeer = plan.leer;
  if (letzteRevision === null) {
    if (typeof plan.revision === 'number') letzteRevision = plan.revision;
  } else {
    planGemeldet(plan.revision, 'main');
  }
  // Der Hub gibt wieder heraus: Was die Tafel verdeckt hat (Pause, Bremse,
  // nicht erreichbar), ist vorbei.
  if (panel) tafelWeg();
  else einhaengen();
}

function herzschlag() {
  if (!ws || ws.readyState !== WebSocket.OPEN) return;
  if (Date.now() - letzteNachricht > STILLE_HOECHSTENS) {
    spaeter();
    return;
  }
  try {
    ws.send(JSON.stringify({ type: 'ping' }));
  } catch {
    spaeter();
  }
}

// ═════════════════════════════════════════════════════════════════════════
// 3. Das hass-Objekt
// ═════════════════════════════════════════════════════════════════════════

/**
 * Derselbe Inhalt? (rein, testbar) - für das, was als JSON vom Hub kommt.
 *
 * Feld für Feld verglichen, nicht über die Schreibweise als Text: Der Hub
 * baut einen Zustand an zwei Stellen zusammen (im Stand und in der Meldung
 * über die Leitung), und stünden die Felder dort in anderer Reihenfolge,
 * gälte nach jedem Neuverbinden jedes inzwischen geschaltete Gerät als
 * geändert - obwohl sich nichts getan hat.
 */
function gleich(a, b) {
  if (a === b) return true;
  if (typeof a !== 'object' || typeof b !== 'object' || a === null || b === null) return false;
  if (Array.isArray(a) !== Array.isArray(b)) return false;
  const felder = Object.keys(a);
  if (felder.length !== Object.keys(b).length) return false;
  for (const feld of felder) {
    if (!Object.prototype.hasOwnProperty.call(b, feld) || !gleich(a[feld], b[feld])) return false;
  }
  return true;
}

/**
 * Die neue Karte - mit den ALTEN Objekten überall, wo der Inhalt derselbe
 * ist, und die alte Karte selbst, wenn sich gar nichts geändert hat
 * (rein, testbar). Das ist Regel 1 für einen ganzen Stand: Nach einem
 * Neuverbinden kommt alles noch einmal, und ohne diesen Abgleich zeichnete
 * die Oberfläche bei jedem Wackler der Leitung das ganze Haus neu.
 */
function abgleichen(alt, neu) {
  const karte = {};
  const schluessel = Object.keys(neu);
  let anders = schluessel.length !== Object.keys(alt).length;
  for (const id of schluessel) {
    if (id in alt && gleich(alt[id], neu[id])) karte[id] = alt[id];
    else {
      karte[id] = neu[id];
      anders = true;
    }
  }
  return anders ? karte : alt;
}

/**
 * Ein Zustand in der Form, die die Oberfläche ohne Nachfragen liest (rein,
 * testbar): `state` immer als Zeichenkette, `attributes` immer ein Objekt.
 * Sie greift an hundert Stellen ungeprüft auf `st.attributes.x` zu.
 */
function zustandFertig(id, roh) {
  if (!roh || typeof roh !== 'object') return null;
  const fertig = { ...roh, entity_id: id, state: String(roh.state ?? 'unknown') };
  if (!fertig.attributes || typeof fertig.attributes !== 'object') fertig.attributes = {};
  return fertig;
}

function zustaendeFertig(roh) {
  const karte = {};
  for (const [id, zustand] of Object.entries(roh && typeof roh === 'object' ? roh : {})) {
    const fertig = zustandFertig(id, zustand);
    if (fertig) karte[id] = fertig;
  }
  return karte;
}

/**
 * `hass.config`, wie die Oberfläche es bekommt (rein, testbar) - OHNE
 * Koordinaten, was auch immer der Hub schickt. Mit ihnen schickte «Umgebung
 * laden» im Editor den Standort des Hauses an einen Kartendienst. Den
 * Sonnenstand rechnet der Hub und gibt ihn als `sun.sun` heraus.
 */
function einstellungenFertig(roh) {
  const fertig = { ...(roh && typeof roh === 'object' ? roh : {}) };
  delete fertig.latitude;
  delete fertig.longitude;
  delete fertig.elevation;
  delete fertig.country;
  return fertig;
}

/**
 * Die Sprache für die Oberfläche (rein, testbar). Nur Deutsch und Englisch
 * stecken im Bündel; jede andere holte sie aus dem Ordner lang/, und den
 * liefert der Hub nicht mit.
 */
function spracheFertig(roh) {
  const sprache = String(roh ?? '').trim();
  return /^(de|en)([-_]|$)/i.test(sprache) ? sprache : 'de';
}

function karteAus(roh) {
  return roh && typeof roh === 'object' ? roh : {};
}

/** Einen ganzen Stand einarbeiten. `true`, wenn sich etwas geändert hat. */
function standEinarbeiten(stand) {
  const vorher = { ...kern };
  kern.states = abgleichen(kern.states, zustaendeFertig(stand.states));
  kern.entities = abgleichen(kern.entities, karteAus(stand.entities));
  kern.devices = abgleichen(kern.devices, karteAus(stand.devices));
  kern.areas = abgleichen(kern.areas, karteAus(stand.areas));
  const config = einstellungenFertig(stand.config);
  if (!gleich(kern.config, config)) kern.config = config;
  const roh = karteAus(stand.user);
  // `is_admin` nur bei einem echten `true`: Ein fehlendes Feld darf nie
  // heissen «darf zeichnen». Durchgesetzt wird das Recht ohnehin im Hub.
  const user = { name: String(roh.name ?? ''), is_admin: roh.is_admin === true };
  if (!gleich(kern.user, user)) kern.user = user;
  const sprache = spracheFertig(config.language);
  if (sprache !== kern.sprache) {
    kern.sprache = sprache;
    kern.locale = { language: sprache };
  }
  return Object.keys(kern).some((teil) => kern[teil] !== vorher[teil]);
}

/**
 * Eine Zustandsmeldung für die nächste Zuweisung vormerken.
 *
 * Je Kennung zählt der letzte Zustand. Die Einträge fürs Verzeichnis
 * schickt der Hub aber nur mit, wenn sie sich ändern - ein späteres «nichts
 * Neues am Eintrag» darf den früheren Eintrag desselben Bildes nicht
 * wegwischen.
 */
function vormerken(nachricht) {
  const id = nachricht.entity_id;
  if (typeof id !== 'string' || !id) return;
  // Ein Geräteeintrag gehört dem Gerät, nicht der Kennung: Mehrere Entitäten
  // teilen ihn (ein Thermometer und sein Feuchtefühler), und der Hub schickt
  // einen geänderten nur mit der Hauptentität mit. Was dasselbe Gerät in
  // diesem Bild schon vorgemerkt hat, gilt ab jetzt mit dem neuen - sonst
  // erbte der Fühler unten aus seiner früheren Meldung das ALTE Gerät und
  // schriebe es beim Einarbeiten über das neue. Der Hub hält das neue für
  // gesendet; auch der Fünf-Minuten-Takt holte es nicht mehr nach.
  const neuesGeraet = nachricht.geraet;
  if (neuesGeraet && typeof neuesGeraet === 'object' && typeof neuesGeraet.id === 'string') {
    for (const anderer of offen.zustaende.values()) {
      if (anderer.geraet && anderer.geraet.id === neuesGeraet.id) anderer.geraet = neuesGeraet;
    }
  }
  const zustand = nachricht.state == null ? null : zustandFertig(id, nachricht.state);
  const vorher = offen.zustaende.get(id);
  const erbt = zustand && vorher && vorher.state;
  offen.zustaende.set(id, {
    state: zustand,
    eintrag: nachricht.eintrag ?? (erbt ? vorher.eintrag : null),
    geraet: nachricht.geraet ?? (erbt ? vorher.geraet : null),
  });
}

/** Die vorgemerkten Zustände einarbeiten. `true`, wenn sich etwas geändert hat. */
function zustaendeEinarbeiten(liste) {
  let states = kern.states;
  let entities = kern.entities;
  let devices = kern.devices;
  // Kopiert wird erst bei der ersten Änderung und dann genau einmal.
  const schreibbar = (karte, original) => (karte === original ? { ...original } : karte);
  // Ein Gerät, auf das kein Eintrag mehr zeigt, verschwindet mit.
  const geraetRaeumen = (deviceId) => {
    if (!deviceId || !(deviceId in devices)) return;
    if (Object.values(entities).some((eintrag) => eintrag && eintrag.device_id === deviceId)) return;
    devices = schreibbar(devices, kern.devices);
    delete devices[deviceId];
  };
  for (const [id, meldung] of liste) {
    if (!meldung.state) {
      // `state: null` heisst: Das Gerät ist weg (entfernt, unsichtbar
      // geworden, oder es trägt nach einem Artwechsel eine neue Kennung).
      if (id in states) {
        states = schreibbar(states, kern.states);
        delete states[id];
      }
      if (id in entities) {
        const alt = entities[id];
        entities = schreibbar(entities, kern.entities);
        delete entities[id];
        geraetRaeumen(alt && alt.device_id);
      }
      continue;
    }
    if (!gleich(states[id], meldung.state)) {
      states = schreibbar(states, kern.states);
      states[id] = meldung.state;
    }
    if (meldung.eintrag && typeof meldung.eintrag === 'object' && !gleich(entities[id], meldung.eintrag)) {
      const alt = entities[id];
      entities = schreibbar(entities, kern.entities);
      entities[id] = meldung.eintrag;
      if (alt && alt.device_id !== meldung.eintrag.device_id) geraetRaeumen(alt.device_id);
    }
    const geraet = meldung.geraet;
    if (geraet && typeof geraet === 'object' && typeof geraet.id === 'string') {
      if (!gleich(devices[geraet.id], geraet)) {
        devices = schreibbar(devices, kern.devices);
        devices[geraet.id] = geraet;
      }
    }
  }
  const geaendert = states !== kern.states || entities !== kern.entities || devices !== kern.devices;
  kern.states = states;
  kern.entities = entities;
  kern.devices = devices;
  return geaendert;
}

function einplanen() {
  // Solange noch kein Haus steht, gleich einarbeiten: In einem verdeckten
  // Reiter käme das erste Bild sonst nie, und die Tafel bliebe stehen.
  if (!panel) {
    zuweisen();
    return;
  }
  if (geplant) return;
  geplant = true;
  requestAnimationFrame(zuweisen);
}

/** Höchstens einmal je Bild: einarbeiten, was da ist, und EIN neues `hass` setzen. */
function zuweisen() {
  geplant = false;
  let geaendert = false;
  if (offen.stand) {
    geaendert = standEinarbeiten(offen.stand) || geaendert;
    offen.stand = null;
  }
  if (offen.zustaende.size) {
    geaendert = zustaendeEinarbeiten(offen.zustaende) || geaendert;
    offen.zustaende.clear();
  }
  if (offen.bereiche) {
    const areas = abgleichen(kern.areas, offen.bereiche);
    geaendert = areas !== kern.areas || geaendert;
    kern.areas = areas;
    offen.bereiche = null;
  }
  if (hass && !geaendert) return;
  // Ein NEUES Objekt (sonst sieht die Oberfläche keine Änderung), dessen
  // Teile die alten sind, wo sich nichts getan hat (Regel 1).
  hass = {
    states: kern.states,
    entities: kern.entities,
    devices: kern.devices,
    areas: kern.areas,
    // Etagen gibt es in dieser Fassung nicht: Räume zeichnet und benennt
    // man im Editor und wählt je Raum den Bereich.
    floors: OHNE_ETAGEN,
    config: kern.config,
    language: kern.sprache,
    locale: kern.locale,
    user: kern.user,
    connection: VERBINDUNG,
    callWS,
    callService,
    callApi,
  };
  if (panel) panel.hass = hass;
}

// ═════════════════════════════════════════════════════════════════════════
// 4. callWS und subscribeMessage
// ═════════════════════════════════════════════════════════════════════════

/** Nach diesen Befehlen steht der Plan anders da als vorher. */
const AENDERT_DEN_PLAN = new Set([
  'neonplan3d/building/save',
  'neonplan3d/history/restore',
  'neonplan3d/backup/import',
]);

/**
 * Einen Befehl der Oberfläche an den Hub reichen. Lehnt mit einem Objekt
 * `{code, message}` ab - so wie Home Assistant, und so prüft die Oberfläche
 * (`err.code === "stale_plan"`). Ein Error ohne `code` wäre für sie ein
 * unbekannter Fehler, und sie fragte die Paketliste viermal nach.
 */
async function ruf(nachricht) {
  const inhalt = { msg: nachricht };
  // Nur das Speichern des Plans geht beim Schliessen noch mit: Ein Bild (bis
  // acht Megabyte) passt nie in eine Anfrage, die das Schliessen überlebt.
  const ueberleben = schliesst && Boolean(nachricht) && nachricht.type === 'neonplan3d/building/save';
  // Ein Plan, der dafür zu gross ist, geht GAR NICHT hinaus - und wird sofort
  // abgelehnt, noch im Ereignis: Dann legt NeonPlan seinen Entwurf im Browser
  // an und bietet ihn beim nächsten Öffnen an. Als gewöhnliche Anfrage
  // überlebte er das Neuladen nicht, und kam er doch an, bliebe ein veralteter
  // Entwurf stehen, der später den Stand eines anderen Geräts überschriebe.
  if (ueberleben && !passtZumUeberleben(JSON.stringify(inhalt))) {
    throw { code: 'not_connected', message: 'Die Seite wird gerade verlassen.' };
  }
  let antwort;
  try {
    antwort = await anfrage(new URL('ruf', API), { inhalt, frist: WARTEN_RUF, ueberleben });
  } catch {
    throw { code: 'not_connected', message: 'Hub nicht erreichbar.' };
  }
  if (antwort.status !== 200) {
    const info = await absageVon(antwort);
    absageBeimAufruf(antwort.status, info);
    throw {
      code: antwort.status === 413 ? 'too_large' : `http_${antwort.status}`,
      message: info.satz || `Der Hub antwortet mit ${antwort.status}.`,
    };
  }
  let koerper;
  try {
    koerper = await antwort.json();
  } catch {
    koerper = null;
  }
  if (!koerper || typeof koerper !== 'object') {
    throw { code: 'invalid_response', message: 'Der Hub hat unverständlich geantwortet.' };
  }
  if (koerper.ok !== true) {
    const fehler = karteAus(koerper.error);
    throw {
      code: typeof fehler.code === 'string' ? fehler.code : 'unknown_error',
      message: typeof fehler.message === 'string' ? fehler.message : 'Das hat nicht geklappt.',
    };
  }
  return koerper.result ?? null;
}

/**
 * Der Satz ohne seinen Punkt am Ende (rein, testbar). Ein Auslassungszeichen
 * («…», «...») bleibt, wie es ist. Bewusst ohne «Rückschau» in einem
 * regulären Ausdruck: Ältere Safari-Fassungen auf dem iPad lesen sie nicht,
 * und ein Ausdruck, den der Leser nicht versteht, bricht nicht diese Stelle,
 * sondern die ganze Brücke ab (ein Test hält das fest).
 */
function ohneSchlusspunkt(satz) {
  const roh = String(satz);
  const ende = roh.trimEnd();
  if (!ende.endsWith('.') || ende.endsWith('..')) return roh;
  return ende.slice(0, -1) || roh;
}

/**
 * Der Fehler eines gescheiterten Speicherns, wie die Oberfläche ihn in IHREN
 * Satz setzt (rein, testbar): «Speichern fehlgeschlagen: {error}. Deine
 * Änderungen bleiben in diesem Browser erhalten.» - der Punkt nach dem
 * Fehler ist ihrer. Alle unsere Sätze enden mit einem, und im Band stünden
 * zwei. Der Code bleibt, wie er ist. `stale_plan` zeigt die Oberfläche gar
 * nicht (sie lädt den neueren Plan und hebt die eigene Änderung als Entwurf
 * auf); er behält seinen Satz.
 */
function speicherFehler(fehler) {
  if (!fehler || typeof fehler !== 'object' || typeof fehler.message !== 'string') return fehler;
  if (fehler.code === 'stale_plan') return fehler;
  return { ...fehler, message: ohneSchlusspunkt(fehler.message) };
}

async function callWS(nachricht) {
  const art = nachricht && typeof nachricht === 'object' ? nachricht.type : '';
  let ergebnis;
  try {
    ergebnis = await ruf(nachricht);
  } catch (fehler) {
    // Nur hier setzt die Oberfläche den Fehler in einen eigenen Satz; bei
    // allen anderen Befehlen (und bei subscribeMessage) bleibt der Punkt.
    throw art === 'neonplan3d/building/save' ? speicherFehler(fehler) : fehler;
  }
  if (art === 'neonplan3d/packs/list') {
    // Regel 4: Bezahltes hängt in der Oberfläche allein an den Paketen
    // dieser Liste. Was der Hub auch schickt - hier kommt keines durch.
    return { packs: [] };
  }
  if (art === 'neonplan3d/building/get') planGelesen(ergebnis);
  // Gespeichert oder eingespielt: Der Hinweis unter dem leeren Haus richtet
  // sich nach dem, was jetzt gilt - sonst böte er den Grundriss «zum
  // Nachzeichnen» noch an, wenn das erste Zimmer längst steht.
  else if (art === 'neonplan3d/building/save') {
    planGelesen({ building: nachricht.building });
    hintergrundHinweis(nachricht.building);
  } else if (art === 'neonplan3d/backup/import') {
    planGelesen(ergebnis);
    hintergrundHinweis(ergebnis && ergebnis.building);
  }
  if (AENDERT_DEN_PLAN.has(art) && ergebnis && typeof ergebnis.revision === 'number') {
    // ZUERST die Abonnenten, DANN die Antwort. In Home Assistant kommt das
    // Ereignis auf derselben Leitung vor der Antwort, und der Editor
    // verlässt sich darauf: Nach dem Einspielen einer Sicherung speichert
    // er sofort mit der Revision, die er kennt - käme die neue erst nach
    // der Antwort, lehnte der Hub das als veraltet ab (stale_plan).
    planGemeldet(ergebnis.revision, 'main');
  }
  return ergebnis;
}

/** Die neue Revision an alle, die den Plan beobachten - jede nur einmal. */
function planGemeldet(revision, plan) {
  if (typeof revision !== 'number') return;
  // Dieselbe Revision kommt zweimal: als Antwort auf das eigene Speichern
  // und als Nachricht des Hubs an alle. Einmal weitersagen genügt, sonst
  // lädt die Oberfläche den Plan doppelt.
  if (revision === letzteRevision) return;
  letzteRevision = revision;
  const ereignis = { revision, plan: typeof plan === 'string' && plan ? plan : 'main' };
  for (const abo of [...abos]) {
    if (abo.art !== 'neonplan3d/building/subscribe') continue;
    try {
      abo.rueckruf(ereignis);
    } catch {
      // Ein Abonnent, der wirft, hält die anderen nicht auf.
    }
  }
}

/**
 * Ein Abonnement der Oberfläche. Der Hub bekommt den Wunsch einmal zu sehen
 * (und darf ihn ablehnen - dann lehnt auch das hier ab, statt zu hängen);
 * die Ereignisse selbst kommen über den WebSocket und werden hier verteilt.
 */
function subscribeMessage(rueckruf, nachricht) {
  const abo = { rueckruf, art: nachricht && typeof nachricht === 'object' ? nachricht.type : '' };
  // Vor der Antwort eintragen: Ein Speichern in genau diesem Augenblick
  // ginge sonst an dem neuen Abonnenten vorbei.
  abos.add(abo);
  return ruf(nachricht).then(
    () => async () => {
      abos.delete(abo);
    },
    (fehler) => {
      abos.delete(abo);
      throw fehler;
    },
  );
}

const VERBINDUNG = Object.freeze({ subscribeMessage });

/** Die REST-Schnittstelle von Home Assistant gibt es hier nicht. */
function callApi() {
  return Promise.reject({ code: 'not_supported', message: 'Das gibt es nur in Home Assistant.' });
}

// ═════════════════════════════════════════════════════════════════════════
// 5. callService
// ═════════════════════════════════════════════════════════════════════════

function nameVon(entityId) {
  const zustand = kern.states[entityId];
  const eintrag = kern.entities[entityId];
  return String((zustand && zustand.attributes.friendly_name) || (eintrag && eintrag.name) || entityId);
}

/**
 * Ob ein Satz den Namen schon als Wort nennt (rein, testbar): gleich in
 * welcher Schreibweise, aber nicht als Stück eines längeren Worts -
 * «Stehlampen-Gruppe» nennt die «Stehlampe» nicht.
 */
function nenntName(satz, name) {
  const heu = String(satz).toLowerCase();
  const nadel = String(name).toLowerCase();
  if (!nadel) return false;
  const wortzeichen = /[\p{L}\p{N}]/u;
  for (let von = heu.indexOf(nadel); von !== -1; von = heu.indexOf(nadel, von + 1)) {
    const davor = von > 0 ? heu.charAt(von - 1) : '';
    const danach = heu.charAt(von + nadel.length);
    if (!wortzeichen.test(davor) && !wortzeichen.test(danach)) return true;
  }
  return false;
}

/**
 * Aus der Fehlerliste des Hubs ein Satz für die Meldezeile (rein bis auf die
 * Namen).
 *
 * Der Name geht voran, damit man weiss, welches Gerät nicht geantwortet hat -
 * aber nur ein echter: Für ein Gerät, das die Brücke nicht kennt, gibt
 * `nameVon` die Kennung zurück. Der Hub lässt sie bei `SATZ_NICHT_FREIGEGEBEN`
 * bewusst aus dem Satz (die Oberfläche zeigt das ganze gezeichnete Haus, und
 * ein Kind darf nicht erfahren, was dort steht, wo es nichts zu sehen hat);
 * sie hier wieder davorzusetzen machte das zunichte. Und nennt der Satz das
 * Gerät schon («Wohnzimmer TV» kennt nur lauter und leiser), stünde der Name
 * zweimal da.
 */
function fehlerSatz(fehler) {
  const erster = karteAus(fehler[0]);
  const satz = String(erster.message || 'Das hat nicht geklappt.');
  const kennung = typeof erster.entity_id === 'string' ? erster.entity_id : '';
  const name = kennung ? nameVon(kennung) : '';
  const wer = name && name !== kennung && !nenntName(satz, name) ? `${name}: ` : '';
  const rest = fehler.length - 1;
  return `${wer}${satz}${rest > 0 ? ` (und ${rest} weitere)` : ''}`;
}

/**
 * Einen Dienst rufen. Wirft NIE: Die Oberfläche ruft an dreissig Stellen
 * `void hass.callService(...)` ohne zu fangen - ein abgelehnter Aufruf
 * endete als unbehandelter Fehler in der Konsole, und der Mensch vor dem
 * Bild sähe nichts. Was nicht ging, steht deshalb hier unten als Meldung.
 */
async function callService(domain, service, data) {
  try {
    const antwort = await anfrage(new URL('dienst', API), {
      inhalt: { domain: String(domain), service: String(service), data: data ?? {} },
      frist: WARTEN_DIENST,
    });
    if (antwort.status !== 200) {
      const info = await absageVon(antwort);
      if (!absageBeimAufruf(antwort.status, info)) {
        melden(info.satz || `Der Hub antwortet mit ${antwort.status}.`, 'fehler');
      }
      return undefined;
    }
    let koerper = null;
    try {
      koerper = karteAus(await antwort.json());
    } catch {
      koerper = { ok: false };
    }
    const fehler = Array.isArray(koerper.fehler) ? koerper.fehler : [];
    if (fehler.length) melden(fehlerSatz(fehler), 'fehler');
    else if (koerper.ok === false) melden('Das hat nicht geklappt.', 'fehler');
  } catch {
    melden('Hub nicht erreichbar - nichts geschaltet.', 'fehler');
  }
  return undefined;
}

// ═════════════════════════════════════════════════════════════════════════
// 6. Die Oberfläche laden und einhängen
// ═════════════════════════════════════════════════════════════════════════

function fensterStillen() {
  for (const [schluessel, wert] of STILLE_FENSTER) {
    try {
      if (localStorage.getItem(schluessel) === null) localStorage.setItem(schluessel, wert);
    } catch {
      // Ohne Speicher zeigt die Oberfläche die Fenster eben - sie lassen
      // sich von Hand schliessen.
    }
  }
}

function webglDa() {
  try {
    const leinwand = document.createElement('canvas');
    return Boolean(leinwand.getContext('webgl2') || leinwand.getContext('webgl'));
  } catch {
    return false;
  }
}

async function buendelLaden() {
  try {
    await import('./neonplan/neonplan3d.js');
  } catch {
    // Der Abruf oder das Skript selbst ist gescheitert.
  }
  if (!customElements.get('neonplan3d-panel')) {
    tafelZeigen(
      'Die Oberfläche lädt nicht',
      'Die Dateien des 3D-Hauses kamen nicht an. Lade die Seite neu - hilft das nicht, braucht der Hub ein Update.',
      [knopf('Neu laden', () => location.reload(), true)],
    );
    return;
  }
  buendelDa = true;
  einhaengen();
  // Nach dem Haus und ohne darauf zu warten: Eine Erweiterung, die nicht lädt,
  // hält das Haus nicht auf.
  erweiterungenLaden();
}

/** Das Haus steht, sobald beides da ist: das Bündel und der erste Stand. */
function einhaengen() {
  if (panel || !buendelDa || !hass || ende) return;
  const schmal = window.matchMedia('(max-width: 870px)');
  panel = document.createElement('neonplan3d-panel');
  panel.hass = hass;
  panel.narrow = schmal.matches;
  schmal.addEventListener('change', (ereignis) => {
    panel.narrow = ereignis.matches;
  });
  document.getElementById('haus').replaceChildren(panel);
  tafelWeg();
  if (!webglDa()) {
    // Als kurze Meldung, nicht als Zeile, die stehen bleibt: Wo ein Haus zu
    // zeichnen wäre, erklärt die Oberfläche selbst an derselben Stelle, was
    // hilft (neu starten, Hardware-Beschleunigung) - eine stehende Zeile
    // läge genau über diesem Text.
    melden('Dieser Browser gibt kein 3D-Bild her (WebGL fehlt oder ist abgeschaltet).', 'fehler');
  }
  planHinweis();
}

// ═════════════════════════════════════════════════════════════════════════
// 7. Eigene Elemente: ha-menu-button und ha-icon
// ═════════════════════════════════════════════════════════════════════════

/**
 * Der Rückweg. Wohin, hängt davon ab, woher der Zugang kam: Wer aus der
 * Web-Fassung kommt, geht dorthin zurück; wer aus der App am Telefon in den
 * Browser geschickt wurde, landete mit «/» in einer Web-Fassung, die ihn
 * nicht kennt - für ihn geht es über die Adresse der App zurück.
 */
function zurueck() {
  if (IM_RAHMEN) return;
  if (zugang.quelle !== 'link') {
    location.href = ZUR_APP_IM_BROWSER;
    return;
  }
  if (AM_TASTGERAET) {
    // Telefon oder Tablet: Hierher hat die App geschickt, und über ihre
    // Adresse geht es zurück. NICHT zuerst das Fenster schliessen - ein
    // Reiter, den die App geöffnet hat, lässt sich von der Seite aus
    // schliessen, und dann stünde man im Browser statt in HomePilot.
    location.href = ZUR_APP_AM_GERAET;
  } else {
    // Am Rechner gibt es die App nicht, und niemand kennt dort ihre Adresse.
    // Hierher kommt, wer das 3D-Haus aus der Web-Fassung in ein eigenes
    // Fenster geöffnet hat: Das lässt sich schliessen, und dahinter steht
    // HomePilot noch.
    try {
      window.close();
    } catch {
      // Kein von einem Skript geöffnetes Fenster.
    }
  }
  setTimeout(() => {
    // Noch da und zu sehen: Weder die App ist aufgegangen noch das Fenster zu.
    if (document.visibilityState === 'visible') {
      melden('Schliesse dieses Fenster, um zu HomePilot zurückzukehren.');
    }
  }, 1500);
}

function svgBild(pfad) {
  const bild = document.createElementNS(SVG, 'svg');
  bild.setAttribute('viewBox', '0 0 24 24');
  bild.setAttribute('aria-hidden', 'true');
  const linie = document.createElementNS(SVG, 'path');
  linie.setAttribute('d', pfad);
  bild.append(linie);
  return bild;
}

/**
 * Der Knopf, mit dem Home Assistant seine Seitenleiste öffnet. Hier ist er
 * der Pfeil zurück zu HomePilot - und im Rahmen gar nichts.
 *
 * Gezeichnet wird nur im Schatten-DOM: Ein Konstruktor, der seinem Element
 * Attribute oder Kinder gibt, lässt `document.createElement` scheitern.
 */
class MenueKnopf extends HTMLElement {
  constructor() {
    super();
    const wurzel = this.attachShadow({ mode: 'open' });
    const stil = document.createElement('style');
    if (IM_RAHMEN) {
      stil.textContent = ':host{display:none}';
      wurzel.append(stil);
      return;
    }
    stil.textContent =
      ':host{display:inline-flex}' +
      'button{all:unset;box-sizing:border-box;display:inline-flex;align-items:center;' +
      'justify-content:center;width:40px;height:40px;border-radius:50%;cursor:pointer;color:inherit}' +
      'button:hover{background:rgba(255,255,255,.1)}' +
      'button:focus-visible{outline:2px solid currentColor;outline-offset:-2px}' +
      'svg{width:24px;height:24px;fill:currentColor}';
    const taste = document.createElement('button');
    taste.type = 'button';
    taste.title = 'Zurück zu HomePilot';
    taste.setAttribute('aria-label', 'Zurück zu HomePilot');
    taste.append(svgBild(PFEIL_ZURUECK));
    taste.addEventListener('click', zurueck);
    wurzel.append(stil, taste);
  }
}

/**
 * Der Pfad zu einem Symbolnamen (rein, testbar). Nimmt «mdi:lamp» wie
 * «lamp»; was nicht in der kleinen Auswahl steht, bekommt das neutrale
 * Ersatzzeichen - ein leeres Feld sähe aus wie ein Fehler der Markierung.
 */
function symbolPfad(name) {
  const kurz = String(name ?? '')
    .trim()
    .toLowerCase()
    .replace(/^[a-z]+:/, '')
    .replace(/[^a-z0-9-]/g, '');
  if (!kurz) return '';
  return Object.prototype.hasOwnProperty.call(SYMBOLE, kurz) ? SYMBOLE[kurz] : ERSATZ_SYMBOL;
}

/**
 * Home Assistants Symbol-Element. Die Oberfläche zeichnet damit alles, was
 * jemand im Editor als eigenes Symbol einträgt («mdi:sofa») - mal als
 * Attribut `icon`, mal als Eigenschaft. Ohne dieses Element bliebe die
 * Markierung leer. Die Grösse kommt wie dort aus `--mdc-icon-size`.
 */
class HausSymbol extends HTMLElement {
  static get observedAttributes() {
    return ['icon'];
  }

  constructor() {
    super();
    const stil = document.createElement('style');
    stil.textContent =
      ':host{display:inline-flex;align-items:center;justify-content:center;vertical-align:middle;' +
      'width:var(--mdc-icon-size,24px);height:var(--mdc-icon-size,24px);fill:currentColor}' +
      'svg{display:block;width:100%;height:100%}';
    this._bild = svgBild('');
    this.attachShadow({ mode: 'open' }).append(stil, this._bild);
  }

  connectedCallback() {
    // Wurde die Eigenschaft gesetzt, bevor das Element diese Klasse bekam,
    // liegt sie als eigener Wert auf dem Objekt und verdeckt den Setter.
    if (Object.prototype.hasOwnProperty.call(this, 'icon')) {
      const wert = this.icon;
      delete this.icon;
      this.icon = wert;
    }
    this._zeichnen();
  }

  attributeChangedCallback() {
    this._zeichnen();
  }

  get icon() {
    return this._icon ?? this.getAttribute('icon') ?? '';
  }

  set icon(wert) {
    this._icon = wert == null ? undefined : String(wert);
    this._zeichnen();
  }

  _zeichnen() {
    this._bild.firstChild.setAttribute('d', symbolPfad(this.icon));
  }
}

// ═════════════════════════════════════════════════════════════════════════
// 8. Ereignisse der Oberfläche
// ═════════════════════════════════════════════════════════════════════════

const ZUSTAND_WORTE = {
  on: 'an',
  off: 'aus',
  open: 'offen',
  opening: 'öffnet',
  closed: 'geschlossen',
  closing: 'schliesst',
  locked: 'verriegelt',
  unlocked: 'entriegelt',
  locking: 'verriegelt gerade',
  unlocking: 'entriegelt gerade',
  playing: 'spielt',
  paused: 'pausiert',
  idle: 'bereit',
  standby: 'Standby',
  docked: 'in der Station',
  cleaning: 'saugt',
  returning: 'fährt zurück',
  error: 'Störung',
  recording: 'nimmt auf',
  streaming: 'überträgt',
  disarmed: 'unscharf',
  armed_home: 'scharf (zu Hause)',
  armed_night: 'scharf (Nacht)',
  armed_away: 'scharf',
  armed_vacation: 'scharf (Ferien)',
  arming: 'wird scharf',
  pending: 'Verzögerung läuft',
  triggered: 'Alarm',
  unavailable: 'nicht erreichbar',
  unknown: 'unbekannt',
};

// Bei Meldern heisst «on» je nach Art etwas anderes - «Rauchmelder: an»
// läse sich wie «eingeschaltet» und meint «es brennt».
const MELDER_WORTE = {
  door: ['offen', 'geschlossen'],
  window: ['offen', 'geschlossen'],
  opening: ['offen', 'geschlossen'],
  garage_door: ['offen', 'geschlossen'],
  motion: ['Bewegung', 'ruhig'],
  occupancy: ['belegt', 'frei'],
  presence: ['anwesend', 'niemand da'],
  smoke: ['Rauch!', 'in Ordnung'],
  gas: ['Gas!', 'in Ordnung'],
  carbon_monoxide: ['Kohlenmonoxid!', 'in Ordnung'],
  moisture: ['nass', 'trocken'],
};

/** Der Zustand in einem deutschen Wort (rein, testbar). Leer: nichts zu sagen. */
function zustandWort(zustand) {
  const wert = String(zustand.state);
  const attribute = zustand.attributes || {};
  const art = String(zustand.entity_id).split('.')[0];
  if (art === 'scene') return '';
  if (art === 'binary_sensor' && (wert === 'on' || wert === 'off')) {
    const paar = MELDER_WORTE[attribute.device_class];
    if (paar) return wert === 'on' ? paar[0] : paar[1];
  }
  if (Object.prototype.hasOwnProperty.call(ZUSTAND_WORTE, wert)) return ZUSTAND_WORTE[wert];
  const einheit = attribute.unit_of_measurement ? ` ${attribute.unit_of_measurement}` : '';
  return `${wert}${einheit}`;
}

/**
 * Ein Tipp auf etwas, das die Oberfläche nicht selbst bedient (Fühler,
 * Kamera, Schloss …): In Home Assistant ginge jetzt dessen Detailfenster
 * auf. Hier steht kurz «Name: Zustand» - mehr gibt es in der App.
 */
function mehrZeigen(ereignis) {
  const id = ereignis.detail && ereignis.detail.entityId;
  // Eine Erweiterung, die das Gerät selbst zeigt (der Kamerablick öffnet für eine
  // Kamera sein Blatt), nimmt es an - dann bleibt die Meldezeile still.
  for (const haken of [...mehrInfoHaken]) {
    try {
      if (typeof id === 'string' && haken(id) === true) return;
    } catch {
      // Ein Haken, der wirft, hält die Meldezeile nicht auf.
    }
  }
  const zustand = typeof id === 'string' ? kern.states[id] : null;
  if (!zustand) return;
  const wort = zustandWort(zustand);
  melden(wort ? `${nameVon(id)}: ${wort}` : nameVon(id));
}

/**
 * Eigene Knöpfe mit Navigationsziel schreiben einen Pfad von Home Assistant
 * in die Adresszeile. Stehen bliebe eine Adresse, die beim Neuladen in der
 * Web-Fassung der App landet - also zurück damit.
 */
function ortGewechselt() {
  if (location.pathname + location.search === HEIM) return;
  try {
    history.replaceState(null, '', HEIM);
  } catch {
    // Dann bleibt sie eben stehen.
  }
  melden('Das gibt es nur in Home Assistant.');
}

// ═════════════════════════════════════════════════════════════════════════
// 9. Verweise nach aussen
// ═════════════════════════════════════════════════════════════════════════

const fensterOeffnen = window.open.bind(window);

/** Führt diese Adresse aus dem Haus hinaus? Dann die fertige Adresse, sonst `null` (rein, testbar). */
function fremdesZiel(adresse, herkunft) {
  let ziel;
  try {
    ziel = new URL(String(adresse), herkunft);
  } catch {
    return null;
  }
  // Nur das Netz zählt: Ein «blob:» ist der Speichern-Dialog der Sicherung,
  // und der gehört dem Haus.
  if (ziel.protocol !== 'http:' && ziel.protocol !== 'https:') return null;
  return ziel.origin === new URL(herkunft).origin ? null : ziel;
}

// Die beiden Knöpfe der Rückfrage, zwischen denen die Tab-Taste kreist.
let frageKnoepfe = [];

/** Die Rückfrage abräumen, ohne etwas freizugeben - für den Fall, dass gleich eine neue kommt. */
function frageWeg() {
  document.getElementById('frage')?.remove();
  window.removeEventListener('keydown', frageTaste, true);
}

/**
 * Die Rückfrage schliessen: Das Haus wird frei (steht die Tafel noch
 * darüber, bleibt es gesperrt), und der Fokus geht dorthin zurück, wo er vor
 * der Rückfrage war. Sonst fiele er auf <body>, und die nächste Tab-Taste
 * finge im Editor wieder ganz oben an.
 *
 * Steht die Tafel noch, gehört der Fokus ihr: Das Element im Haus ist unter
 * ihr gesperrt und nähme ihn nicht - er läge auf <body>, und wer mit der
 * Tastatur arbeitet, hörte den Titel der Tafel nie.
 */
function frageZu() {
  const war = document.getElementById('frage');
  frageWeg();
  sperrenSetzen('frage', false);
  if (!war) return;
  if (sperren.size === 0) fokusZurueck();
  else if (sperren.has('tafel')) tafelFokus();
}

function frageTaste(ereignis) {
  if (ereignis.key === 'Escape') {
    // Die Oberfläche hört selbst auf Escape und ginge eine Ebene zurück.
    ereignis.stopPropagation();
    frageZu();
    return;
  }
  if (ereignis.key !== 'Tab') return;
  // Tab bleibt in der Rückfrage: Am letzten Knopf geht es zum ersten, am
  // ersten mit Umschalt zum letzten - und wer ausserhalb steht (ein Tipp auf
  // den Schleier hat den Fokus mitgenommen), kommt hinein. Ohne das liefe
  // der Fokus in Browsern ohne `inert` ins verdeckte Haus.
  const frage = document.getElementById('frage');
  if (!frage || frageKnoepfe.length < 2) return;
  const [erster, letzter] = frageKnoepfe;
  const aktiv = document.activeElement;
  const amRand = ereignis.shiftKey ? aktiv === erster : aktiv === letzter;
  if (frage.contains(aktiv) && !amRand) return;
  ereignis.preventDefault();
  (ereignis.shiftKey ? letzter : erster).focus();
}

// Der Shop und das Konto von NeonPlan: Was dort gekauft oder gratis geholt
// wird, sind Erweiterungen - und die lassen sich in HomePilot nicht
// einspielen (der Hub sagt es erst nach dem Kauf: «Erweiterungen aus dem
// Shop gibt es in HomePilot nicht.»). Nur dieser Host, nicht seine
// Unterdomänen: Unter print.mastershort.de lädt man eine Datei hoch, unter
// neonplan3d.mastershort.de wandelt man einen fremden Plan um - das geht hier
// durchaus, und der Satz stimmte dort nicht.
//
// Und auch auf dem Host nicht jede Seite: Die Datenschutzerklärung liegt auf
// demselben Host (sie hängt in der Oberfläche unter «Hilf mit»), und dort
// wird nichts verkauft. Eine Warnung, die nicht stimmt, stumpft die ab, die
// stimmt. Also nur die Wurzeln, auf denen gekauft wird: der Shop (dazu die
// Seite zum Supporter-Pass, sie liegt darunter), die englische Fassung davon
// und das Konto.
const SHOP_HOST = 'mastershort.de';
const SHOP_PFAD = /^\/(en\/)?(neonplan3d|my-account)(\/|$)/;
const SATZ_SHOP = 'Achtung: Was man dort kauft oder gratis holt, lässt sich in HomePilot nicht einspielen.';

/**
 * Der zweite Satz der Rückfrage für Verweise zum Shop - sonst `null` (rein,
 * testbar). Die Bezahl-Fenster der Oberfläche («🔒 Zeitreise», «Durch die
 * Kamera schauen», der Reiter «Erweiterungen») führen alle dorthin und
 * versprechen, dass sich das Gekaufte danach hier installieren lässt. Wer
 * erst nach dem Kauf erfährt, dass es nicht geht, hat Geld für etwas
 * ausgegeben, das hier nie läuft.
 */
function shopZusatz(ziel) {
  const host = String((ziel && ziel.hostname) ?? '').toLowerCase();
  if (host !== SHOP_HOST && host !== `www.${SHOP_HOST}`) return null;
  // Schreibweise und doppelte Schrägstriche sollen die Warnung nicht
  // umgehen: Eine Adresse, die bloss anders geschrieben ist, bleibt der Shop.
  // Im Zweifel wird gewarnt - das kostet weniger als ein Kauf, der hier nie läuft.
  const pfad = String((ziel && ziel.pathname) ?? '').toLowerCase().replace(/\/{2,}/g, '/');
  return SHOP_PFAD.test(pfad) ? SATZ_SHOP : null;
}

/**
 * Vor einem Verweis nach aussen nachfragen. Die Oberfläche hat gut ein
 * Dutzend davon (Shop, Konto, Handbuch, GitHub, Discord), und die
 * Content-Security-Policy hält nur Abrufe zurück, keine Verweise. Am
 * Wandpanel öffnet gar nichts: Dort führte ein Tipp aus der Vollbild-
 * Fassung hinaus, und niemand holte das Tablet zurück.
 *
 * Die Rückfrage trägt ihre Frage als Namen (ein Vorleser sagt sonst nur
 * «Dialog, Abbrechen»), sperrt das Haus dahinter und gibt den Fokus beim
 * Schliessen zurück.
 */
function nachFragen(ziel) {
  if (zugang.panel) {
    melden('Verweise nach aussen öffnet das Wandpanel nicht.');
    return;
  }
  // Wohin der Fokus zurückgeht: dorthin, wo er war, BEVOR die erste Rückfrage
  // (oder die Tafel) aufging. Liegt schon eine darüber, hat sie sich das
  // gemerkt - jetzt hätte ihr Knopf den Fokus.
  fokusMerken();
  frageWeg();
  const frage = document.createElement('div');
  frage.id = 'frage';
  frage.setAttribute('role', 'dialog');
  frage.setAttribute('aria-modal', 'true');
  frage.setAttribute('aria-labelledby', 'frage-satz');
  const kasten = document.createElement('div');
  kasten.className = 'frage-kasten';
  const satz = document.createElement('p');
  satz.id = 'frage-satz';
  satz.textContent = `Dieser Verweis führt zu ${ziel.host}, ausserhalb des Hauses. Öffnen?`;
  const wohin = document.createElement('p');
  wohin.id = 'frage-ziel';
  wohin.className = 'ziel';
  wohin.textContent = ziel.href;
  const beschreibung = ['frage-ziel'];
  const absaetze = [satz, wohin];
  const zusatz = shopZusatz(ziel);
  if (zusatz) {
    const warnung = document.createElement('p');
    warnung.id = 'frage-warnung';
    warnung.className = 'warnung';
    warnung.textContent = zusatz;
    absaetze.splice(1, 0, warnung);
    beschreibung.unshift('frage-warnung');
  }
  frage.setAttribute('aria-describedby', beschreibung.join(' '));
  const knoepfe = document.createElement('div');
  knoepfe.className = 'knoepfe';
  const nein = knopf('Abbrechen', frageZu);
  const ja = knopf(
    'Öffnen',
    () => {
      frageZu();
      // Ohne Verbindung zurück: Die fremde Seite bekommt weder dieses
      // Fenster in die Hand noch die Adresse, von der sie kommt.
      fensterOeffnen(ziel.href, '_blank', 'noopener,noreferrer');
    },
    true,
  );
  knoepfe.append(nein, ja);
  frageKnoepfe = [nein, ja];
  kasten.append(...absaetze, knoepfe);
  frage.append(kasten);
  frage.addEventListener('click', (ereignis) => {
    if (ereignis.target === frage) frageZu();
  });
  document.body.append(frage);
  sperrenSetzen('frage', true);
  window.addEventListener('keydown', frageTaste, true);
  fokusSetzen(nein);
}

/** In der Einfangphase am Dokument: vor allem, was die Oberfläche selbst mit dem Klick tut. */
function verweisFangen(ereignis) {
  const anker = ereignis
    .composedPath()
    .find((knoten) => knoten instanceof HTMLAnchorElement && knoten.hasAttribute('href'));
  if (!anker) return;
  const ziel = fremdesZiel(anker.href, location.href);
  if (!ziel) return;
  // Nur die Wirkung des Verweises anhalten. Die Oberfläche hängt an manchen
  // eigene Handgriffe («gesehen» merken), und die sollen weiterlaufen.
  ereignis.preventDefault();
  nachFragen(ziel);
}

// ═════════════════════════════════════════════════════════════════════════
// 11. Der leere Plan
// ═════════════════════════════════════════════════════════════════════════

/**
 * Ist noch nichts gezeichnet? (rein, testbar) - nach derselben Regel, nach
 * der die Oberfläche «Noch kein Grundriss vorhanden» zeigt: keine Etage mit
 * einem Raum.
 */
function planIstLeer(building) {
  const etagen = building && Array.isArray(building.floors) ? building.floors : [];
  return !etagen.some((etage) => etage && Array.isArray(etage.rooms) && etage.rooms.length > 0);
}

/**
 * Der Satz, wenn der Hintergrund des Plans ein Bild nennt, das hier nie lädt -
 * sonst `null` (rein, testbar).
 *
 * «Hintergrund → Bild» der Oberfläche verlangt eine Adresse, und ihr Hilfetext
 * nennt `/local/dateiname.jpg`: einen Ordner von Home Assistant, den es hier
 * nicht gibt. Eine Adresse von aussen sperrt die Richtlinie der Seite
 * (`img-src 'self'`) - zu Recht, nichts verlässt das Haus. Gespeichert wird
 * beides trotzdem (der Hub prüft den Plan nicht auf Inhalt), und das Bild
 * fehlte ohne ein Wort. Die Sperre bleibt; hier steht nur, warum.
 *
 * Nur, was sicher nie lädt: Eine Adresse mit `data:` oder ein Pfad auf dieser
 * Herkunft bekommt nichts zu hören. `basis` ist die Adresse der Seite.
 */
function hintergrundSatz(building, basis) {
  const hintergrund = karteAus(karteAus(karteAus(building).settings).backdrop);
  if (hintergrund.kind !== 'image' || typeof hintergrund.image !== 'string') return null;
  const adresse = hintergrund.image.trim();
  if (fremdesZiel(adresse, basis)) {
    return 'Bilder von aussen lädt das 3D-Haus nicht - nichts verlässt das Haus. Nimm eine Farbe oder einen Farbverlauf.';
  }
  let ziel;
  try {
    ziel = new URL(adresse, basis);
  } catch {
    return null;
  }
  if (ziel.origin === new URL(basis).origin && ziel.pathname.startsWith('/local/')) {
    return 'Den Ordner /local/ gibt es nur in Home Assistant - hier bleibt der Hintergrund leer. Nimm eine Farbe oder einen Farbverlauf.';
  }
  return null;
}

/**
 * Nach dem Speichern oder Einspielen: sagt dem, der den Plan ändert, dass sein
 * Hintergrundbild hier nie erscheint. Je Adresse einmal - der Editor speichert
 * 700 ms nach jeder Änderung, auch wenn es um etwas ganz anderes geht. Nur
 * hier und nicht beim Lesen: Wer bloss zuschaut, kann nichts daran ändern.
 * Wirft nie, und fragt nichts an (kein zweiter 404 in der Konsole).
 */
function hintergrundHinweis(building) {
  try {
    const satz = hintergrundSatz(building, location.href);
    if (!satz) {
      hintergrundGemeldet = null;
      return;
    }
    const adresse = String(building.settings.backdrop.image).trim();
    if (adresse === hintergrundGemeldet) return;
    hintergrundGemeldet = adresse;
    melden(satz);
  } catch {
    // Ein Hinweis darf kein gelungenes Speichern kosten.
  }
}

function planGelesen(ergebnis) {
  // Ohne Plan in der Antwort ist nichts gelesen - «leer» hiesse das nicht.
  const building = ergebnis && typeof ergebnis === 'object' ? ergebnis.building : null;
  if (!building || typeof building !== 'object') return;
  planLeer = planIstLeer(building);
  planHinweis();
}

function endungVon(art) {
  if (art === 'image/png') return 'png';
  if (art === 'image/webp') return 'webp';
  return 'jpg';
}

function grundrissSpeichern() {
  if (!grundriss) return;
  const adresse = URL.createObjectURL(grundriss);
  const verweis = document.createElement('a');
  verweis.href = adresse;
  verweis.download = `grundriss.${endungVon(grundriss.type)}`;
  verweis.hidden = true;
  document.body.append(verweis);
  verweis.click();
  verweis.remove();
  setTimeout(() => URL.revokeObjectURL(adresse), 60000);
}

/**
 * Liegt in HomePilot schon ein 2D-Grundriss? Einmal nachsehen, nur für Admins.
 *
 * Erst die Auskunft, dann das Bild: In den meisten Häusern liegt keiner, und
 * die Frage nach dem Bild selbst endete dort bei jedem Öffnen des leeren
 * Hauses mit einem 404 in der Konsole - einer Fehlerzeile für etwas, das
 * kein Fehler ist. Wer später einen echten sucht, soll sie nicht erst
 * wegdenken müssen.
 */
async function grundrissHolen() {
  grundriss = false;
  try {
    const auskunft = await anfrage(GRUNDRISS, { frist: WARTEN_STAND });
    if (auskunft.status !== 200) return;
    const stand = karteAus(await auskunft.json());
    // `bild` ist die Adresse des Bilds - oder null, wenn keines hinterlegt ist.
    if (typeof stand.bild !== 'string' || !stand.bild) return;
    const antwort = await anfrage(GRUNDRISS_BILD, { frist: WARTEN_STAND, alsBlob: true });
    if (antwort.status !== 200) return;
    const bild = await antwort.blob();
    if (bild.size > 0 && bild.type.startsWith('image/')) grundriss = bild;
  } catch {
    // Kein Bild, kein Knopf.
  }
  planHinweis();
}

/**
 * Was unter dem leeren Haus steht. Wer zeichnen darf, den führt die
 * Oberfläche selbst in den Editor; er bekommt zwei Wege angeboten, die ihm
 * das Zeichnen abnehmen: einen fertigen Grundriss aus einer Datei einspielen
 * (der Knopf steht immer da) und - wenn in HomePilot einer hinterlegt ist -
 * den 2D-Grundriss als Vorlage (sie nimmt ein Hintergrundbild nur als lokale
 * Datei). Wer nicht zeichnen darf, sähe sonst nur «Noch kein Grundriss
 * vorhanden» - ohne zu erfahren, wer das ändern kann.
 */
function planHinweis() {
  if (!panel || hinweisZu || planLeer !== true) {
    planZeile('', null);
    return;
  }
  const zu = () => {
    hinweisZu = true;
    planZeile('', null);
  };
  if (!kern.user.is_admin) {
    // Auch das Probierkonto landet hier (der Hub meldet es als «kein Admin»,
    // `darf_zeichnen` schliesst den Testmodus aus) - und das Wort «Testmodus»
    // kennt es aus der App. Ohne Recht gibt es auch keinen Dateiknopf: Der Hub
    // nähme die Datei nicht, und der Knopf liefe ins Leere.
    planZeile('recht', 'Noch nichts gezeichnet - das kann, wer Geräte einrichten darf (im Testmodus nicht).', { zu });
    return;
  }
  if (einspielenLaeuft) {
    // Kein Knopf, solange es läuft: ein zweiter Tipp spielte dieselbe Datei ein
    // zweites Mal ein, und eine Zeile, die sich nach jedem Stand des Plans
    // neu aufbaut, risse den Knopf unter dem Finger weg.
    planZeile('laeuft', SATZ_EINSPIELEN_LAEUFT, {});
    return;
  }
  // Der Dateiknopf steht auch ohne 2D-Grundriss - also nicht auf die Auskunft
  // warten. Kommt sie mit einem Bild, baut sich die Zeile einmal neu (mit dem
  // zweiten Knopf); ohne Bild ändert sich nichts, und `planZeile` lässt sie stehen.
  if (grundriss === null) grundrissHolen();
  const aktionen = [{ text: KNOPF_DATEI, tun: dateiKnopfGetippt, merken: (schalter) => (dateiKnopf = schalter) }];
  if (grundriss) {
    aktionen.push({ text: '2D-Grundriss als Vorlage herunterladen', tun: grundrissSpeichern });
    // Die Stelle heisst im Editor «Vorlage (Grundriss-Bild)», liegt im Fenster
    // der Etage und erscheint erst, wenn eine angelegt ist; ein «Hintergrundbild»
    // gibt es dort nicht (die Einstellung «Hintergrund» ist das Bild hinter dem
    // Haus). Ein Test hält die Beschriftung gegen das mitgelieferte Bündel. Der
    // Satz nennt die Dinge in der Reihenfolge der Knöpfe (Datei, dann Bild): Wer
    // vorliest oder mit der Tab-Taste geht, hört beides in derselben Folge.
    planZeile(
      'datei+bild',
      'Einen fertigen Grundriss aus einer Datei von NeonPlan 3D spielst du hier ein. ' +
        'Zum Nachzeichnen: Bild herunterladen, im Editor eine Etage anlegen und es dort unter «Vorlage (Grundriss-Bild)» wählen.',
      { aktionen, zu },
    );
    return;
  }
  planZeile(
    'datei',
    'Einen fertigen Grundriss aus einer Datei von NeonPlan 3D (Sicherung oder Plandatei) spielst du hier ein - sonst zeichnest du ihn im Editor.',
    { aktionen, zu },
  );
}

/**
 * Die Hinweiszeile unter dem leeren Haus - nur neu gebaut, wenn sie anders
 * aussehen soll als die stehende. `schluessel` benennt, WAS sie zeigt. Der
 * Plan wird bei jeder Speicherung gelesen, und eine Zeile, die sich dabei jedes
 * Mal ersetzt, nähme einem Finger auf dem Knopf den Knopf weg und der Tab-Taste
 * den Fokus. `null` als Text räumt sie ab.
 *
 * Kommt der 2D-Grundriss erst nach ein paar Sekunden an, steht die Zeile schon -
 * mit dem Dateiknopf, auf dem vielleicht gerade ein Finger liegt oder der Fokus
 * steht. Sie wird dann nicht ersetzt, sondern um den zweiten Knopf erweitert
 * (`zeileErweitern`): Ein Neubau liess `document.activeElement` auf <body> fallen
 * und ein Tippen, dessen Druck vor und dessen Loslassen nach dem Neubau lag, ohne
 * Wirkung (gemessen: keine Dateiauswahl).
 */
function planZeile(schluessel, text, optionen) {
  if (text && schluessel === planZeileSchluessel && dauerZeilen.has('plan')) return;
  const stehende = dauerZeilen.get('plan');
  if (text && stehende && stehende.isConnected && planZeileSchluessel === 'datei' && schluessel === 'datei+bild') {
    zeileErweitern(stehende, text, optionen.aktionen);
    planZeileSchluessel = schluessel;
    return;
  }
  planZeileSchluessel = text ? schluessel : null;
  // Der Knopf der alten Zeile ist mit ihr weg; die neue meldet ihren (`merken`).
  dateiKnopf = null;
  dauerMeldung('plan', text, optionen);
}

/**
 * Eine stehende Zeile um Knöpfe erweitern, die ihr noch fehlen (und ihren Satz
 * ersetzen), ohne einen der vorhandenen anzufassen. Neue Knöpfe stehen vor dem
 * Kreuz: im Dokument bleibt es der letzte (die Tab-Taste geht, wie sie ging).
 */
function zeileErweitern(zeile, text, aktionen) {
  const wort = zeile.querySelector('span');
  if (wort) wort.textContent = text;
  const kreuz = zeile.querySelector('.zu');
  const vorhanden = new Set([...zeile.querySelectorAll('.knopf')].map((schalter) => schalter.textContent));
  for (const aktion of aktionen) {
    if (vorhanden.has(aktion.text)) continue;
    const schalter = knopf(aktion.text, aktion.tun);
    if (typeof aktion.merken === 'function') aktion.merken(schalter);
    zeile.insertBefore(schalter, kreuz);
  }
}

// ═════════════════════════════════════════════════════════════════════════
// 12. Ein Grundriss aus einer Datei
// ═════════════════════════════════════════════════════════════════════════
//
// Wer seinen Grundriss schon als Datei hat (eine Sicherung aus NeonPlan 3D),
// soll ihn dort einspielen, wo er das leere Haus sieht - und nicht erst nach
// Editor → Einstellungen → Sicherung → «Komplett-Backup wiederherstellen …».
//
// Es ist derselbe Weg wie dort (Befehl `neonplan3d/backup/import`, vorher legt
// der Hub immer einen Wiederherstellungspunkt an), nur ohne Umweg über den
// Editor. Beide Dateiarten gehen: die Komplett-Sicherung (`neonplan3d-backup`,
// mit den Bildern der Etagen) und die einfache Plandatei (`neonplan3d`).
//
// Gelesen wird nur hier im Browser; hinaus geht allein, was an den Hub geht -
// über `callWS`, wie jeder andere Befehl, damit Abonnenten, Revision und
// Hinweis unter dem Haus von selbst nachziehen.
//
// Überschrieben wird NIE ein Plan, in dem schon etwas steht: Zwischen dem
// Anzeigen und dem Tippen kann ein anderes Gerät gezeichnet haben. Darum wird
// beim Tipp, nach dem Lesen der Datei UND so kurz wie möglich vor dem Senden
// nachgesehen - und das Einspielen selbst sagt dem Hub «nur wenn leer»
// (`nur_wenn_leer`): Er prüft es unter seiner Sperre und antwortet sonst mit
// dem Code `belegt`, ohne etwas zu ändern. Zwischen dem letzten Nachsehen der
// Brücke und dem Einspielen vergeht die Zeit einer Anfrage; ohne dieses Feld
// stünde dazwischen ein Fenster, das nur der Hub schliessen kann. Übrig bleibt,
// was der Hub nicht «belegt» nennt, weil noch nichts gezeichnet ist (eine Etage
// ohne Raum): Dort hilft der Wiederherstellungspunkt, den der Hub immer
// anlegt - und die Brücke sagt es, wenn es geschah (`dazwischenGespeichert`).

const KNOPF_DATEI = 'Grundriss aus Datei einspielen …';
const SATZ_EINSPIELEN_LAEUFT = 'Grundriss wird eingespielt …';
const SATZ_SCHON_GEZEICHNET =
  'Inzwischen ist im Haus etwas gezeichnet - es wurde nichts eingespielt und nichts überschrieben. ' +
  'Die Datei lässt sich im Editor unter Einstellungen → Sicherung einspielen.';
const SATZ_NETZ_WEG = 'Der Hub ist nicht erreichbar.';
// Zwischen dem letzten Nachsehen und dem Einspielen hat jemand gespeichert: Der
// Plan ist ersetzt, der Stand davor liegt als Wiederherstellungspunkt. Gesagt
// wird «gespeichert» und nicht «gezeichnet»: Auch der Hub selbst zählt die
// Revision hoch (er zieht Kennungen nach), und das lässt sich von aussen nicht
// unterscheiden.
const SATZ_DAZWISCHEN =
  'Zwischendurch wurde im Haus noch etwas gespeichert - dieser Stand ist jetzt ersetzt und liegt ' +
  'unter Einstellungen → Sicherung als Wiederherstellungspunkt.';
const SATZ_KEINE_PLANDATEI = 'Das ist keine Plandatei von NeonPlan 3D';
// Ein Bild kam beim Hub nicht an, obwohl er hätte können (er antwortete nicht, 5xx, zu viele Anfragen): Der
// Plan steht ohne die Vorlage, und ein zweiter Versuch mit derselben Datei geht hier nicht mehr (der Plan ist
// nicht mehr leer). Der Weg, der bleibt, ist derselbe, den die Oberfläche selbst anbietet.
const SATZ_BILD_NACHHOLEN =
  'Die Vorlage holst du nach, wenn du dieselbe Datei im Editor unter Einstellungen → Sicherung noch einmal einspielst.';
// Die Verbindung riss, während der Plan hinausging: Der Hub kann ihn
// angenommen haben, und nur die Antwort ging verloren. «Nichts geändert» wäre
// dann falsch - und der Hinweis unter dem Haus verschwindet von selbst, sobald
// die Verbindung wieder steht und der Plan da ist.
const SATZ_ABGERISSEN =
  'Die Verbindung zum Hub ist während des Einspielens abgerissen - ob der Grundriss angekommen ist, ' +
  'zeigt das Haus, sobald die Verbindung wieder steht. Steht dann noch der Hinweis, versuch es noch einmal.';
// Der Hub hat geantwortet, aber nicht so, dass sich daraus etwas lesen liesse (ein Proxy
// davor meldet 502, die Antwort ist kein JSON, oder der Hub «verschluckt» sich nach dem
// Schreiben): Auch dann kann der Plan angekommen sein. «Nichts geändert» wäre falsch,
// und aufgeräumt wird nichts - das Bild, das der Plan nennt, wäre sonst weg, obwohl er liegt.
const SATZ_UNKLAR =
  'Der Hub hat nicht eindeutig geantwortet - ob der Grundriss angekommen ist, zeigt das Haus. ' +
  'Steht danach noch der Hinweis, versuch es noch einmal.';

/** Ein Objekt, kein Feld und nichts (rein, testbar). */
function istObjekt(wert) {
  return wert !== null && typeof wert === 'object' && !Array.isArray(wert);
}

/** «1 Etage», «20 Räume» (rein, testbar). */
function zaehlen(anzahl, einzahl, mehrzahl) {
  return `${anzahl} ${anzahl === 1 ? einzahl : mehrzahl}`;
}

/** Der Satz mit einem Punkt am Ende (rein, testbar) - für Sätze des Hubs, die keinen haben müssen. */
function mitPunkt(satz) {
  const roh = String(satz).trim();
  if (!roh) return roh;
  const letzte = roh.charAt(roh.length - 1);
  return '.!?…'.includes(letzte) ? roh : `${roh}.`;
}

/** Etagen, Räume und Öffnungen eines Plans (rein, testbar) - auch eines, der nicht ganz stimmt. */
function planZahlen(building) {
  const etagen = istObjekt(building) && Array.isArray(building.floors) ? building.floors.filter(istObjekt) : [];
  const summe = (feld) => etagen.reduce((alle, etage) => alle + (Array.isArray(etage[feld]) ? etage[feld].length : 0), 0);
  return { etagen: etagen.length, raeume: summe('rooms'), oeffnungen: summe('openings') };
}

/**
 * Was in einer Datei steht (rein, testbar): `{ok: true, form, building,
 * bilder, weitere}` oder `{ok: false, satz}`.
 *
 * Die beiden Formen, die NeonPlan schreibt:
 *  - `sicherung`: «Komplett-Backup» (`format: neonplan3d-backup`, Fassung 2)
 *    mit dem Plan in `building` und den Bildern der Etagen in `images`
 *    (Kennung → Data-URL). Packs stehen auch darin - die liest diese Funktion
 *    gar nicht erst (Regel 4: Bezahltes bleibt gesperrt, und gemeldet wird es
 *    ebenso wenig).
 *  - `plan`: die einfache Plandatei (`format: neonplan3d`, Fassung 1; auch
 *    ohne Hülle, der blanke Plan). Sie trägt keine Bilder, und die Oberfläche
 *    nimmt beim Lesen den Hintergrund jeder Etage weg (`background = null`):
 *    Seine Bildkennung gehört zum Haus, aus dem die Datei stammt.
 * Gelesen wird so streng wie dort: Eine Plandatei braucht Fassung 1, Etagen und
 * Einstellungen; eine Sicherung braucht ihr Kennzeichen und einen Plan. Was der
 * Hub sonst an einem Plan auszusetzen hat, sagt er selbst (`pruefen`).
 */
function dateiAuswerten(text) {
  if (typeof text !== 'string' || text.trim() === '') return { ok: false, satz: 'Die Datei ist leer.' };
  let gelesen;
  try {
    gelesen = JSON.parse(text);
  } catch {
    return { ok: false, satz: `${SATZ_KEINE_PLANDATEI} - die Datei ist kein JSON.` };
  }
  let form;
  let building;
  let bilder = [];
  let weitere = 0;
  if (istObjekt(gelesen) && gelesen.format === FORMAT_SICHERUNG && istObjekt(gelesen.building)) {
    form = 'sicherung';
    building = gelesen.building;
    bilder = istObjekt(gelesen.images) ? Object.entries(gelesen.images) : [];
    weitere = Array.isArray(gelesen.plans) ? gelesen.plans.length : 0;
  } else {
    const plan = istObjekt(gelesen) && gelesen.format === FORMAT_PLAN ? gelesen.building : gelesen;
    if (!istObjekt(plan) || plan.version !== 1 || !Array.isArray(plan.floors) || !istObjekt(plan.settings)) {
      return { ok: false, satz: `${SATZ_KEINE_PLANDATEI}.` };
    }
    form = 'plan';
    building = { ...plan, floors: plan.floors.map((etage) => (istObjekt(etage) ? { ...etage, background: null } : etage)) };
  }
  // Zuerst die billige Frage: Wie gross ist der Plan? Die Beschaffenheit (Zahlen, Tiefe)
  // läuft über jeden Wert, und bei einer Datei an der Grenze kostete das Sekunden und
  // Gigabyte, bevor es hiesse «zu gross» (gemessen: 30 Mio. Zahlen, 5 s und 2,9 GB).
  const zuGross = planGroesseSatz(building);
  if (zuGross) return { ok: false, satz: zuGross };
  const unbrauchbar = planBeschaffenheitSatz(building);
  if (unbrauchbar) return { ok: false, satz: unbrauchbar };
  const beschaedigt = planGestaltSatz(building);
  if (beschaedigt) return { ok: false, satz: beschaedigt };
  // Ein Plan ohne Raum zeigt dasselbe «Noch kein Grundriss vorhanden» wie das
  // Haus, aus dem man ihn holt: Einspielen änderte nichts und meldete trotzdem Erfolg.
  if (planIstLeer(building)) {
    return { ok: false, satz: 'In der Datei ist noch nichts gezeichnet - es gibt keinen Raum zum Einspielen.' };
  }
  return { ok: true, form, building, bilder, weitere };
}

/**
 * Der Satz, wenn im Plan etwas steht, das auf dem Weg zum Hub verloren ginge
 * oder das er ablehnt - sonst `null` (rein, testbar):
 *  - eine Zahl, die keine ist: `1e999` liest `JSON.parse` als «unendlich», und
 *    `JSON.stringify` schreibt daraus still `null`. Der Hub bekäme einen Plan
 *    mit einem Loch und sähe nie, dass etwas fehlt (er lehnt NaN und
 *    «unendlich» selbst ab - nur kommen sie so gar nicht erst bei ihm an);
 *  - eine Verschachtelung tiefer als die des Hubs (`MAX_TIEFE`; ein echter Plan
 *    kommt auf ein gutes Dutzend Ebenen). Eine Datei mit tausenden Ebenen
 *    lehnte der Hub schon beim Lesen der Anfrage ab - mit einem Satz über die
 *    Anfrage, der die Datei gar nicht erwähnt.
 * Ohne Rekursion, und gezählt wie beim Hub (`_zu_tief`): Genau die soll hier
 * nicht überlaufen.
 */
function planBeschaffenheitSatz(building) {
  const stapel = [[building, 0]];
  while (stapel.length > 0) {
    const [wert, tiefe] = stapel.pop();
    if (typeof wert === 'number') {
      if (!Number.isFinite(wert)) return `${SATZ_KEINE_PLANDATEI} - im Plan steht eine Zahl, die keine ist.`;
      continue;
    }
    if (wert === null || typeof wert !== 'object') continue;
    if (tiefe >= HUB_TIEFE) return `${SATZ_KEINE_PLANDATEI} - der Plan ist zu tief verschachtelt.`;
    for (const kind of Array.isArray(wert) ? wert : Object.values(wert)) stapel.push([kind, tiefe + 1]);
  }
  return null;
}

/** Eine Zahl, kein Wahrheitswert (rein, testbar): JSON kennt `true` nicht als Zahl, und in JavaScript ist es keine. */
function istEchteZahl(wert) {
  return typeof wert === 'number' && Number.isFinite(wert);
}

/** Ein Punkt `[x, z]` (rein, testbar): zwei Zahlen, ein dritter Wert stört nicht - wie `_ist_paar` beim Hub. */
function istPaar(punkt) {
  return Array.isArray(punkt) && punkt.length >= 2 && istEchteZahl(punkt[0]) && istEchteZahl(punkt[1]);
}

/** Eine Liste von Zahlenpaaren - die Eckpunkte eines Raums (rein, testbar), wie `_sind_punkte` beim Hub. */
function sindPunkte(punkte) {
  return Array.isArray(punkte) && punkte.every(istPaar);
}

/**
 * Der Satz, wenn etwas im Plan die Oberfläche beim Laden brechen liesse -
 * sonst `null` (rein, testbar). Dieselbe Prüfung wie beim Hub (`haus3dplan._gestalt`):
 * Eine Etage ist ein Objekt, ihre vier Listen (`rooms`, `placements`, `furniture`,
 * `openings`) bestehen aus Objekten; `walls` und `outdoor` sind - wenn sie da sind - Listen
 * von Objekten; jeder Raum trägt `points` als Zahlenpaare und einen Namen (Text), jede
 * Aussenfläche `points`, jede freie Wand `a` und `b` als Zahlenpaare, jedes Möbel eine Art
 * (Text). Ein Plan, der das nicht erfüllt, wäre beim Hub angenommen worden (die Brücke sagte
 * es nur nicht), und danach würfe das Haus `….map is not a function`, der Editor lüde nicht
 * mehr - und der Hinweis mit dem Knopf wäre weg, weil der Plan nicht mehr leer ist. Hier
 * kommt es vor dem Senden, und ohne dass Bilder hinausgehen. Keine Mindestzahl von Punkten:
 * Was der Editor selbst ablegen kann, geht durch - und nicht verlangt wird, was ein
 * Eingabefeld des Editors leer hinterlassen könnte (Höhe und Höhenlage der Etage).
 */
function planGestaltSatz(building) {
  const etagen = istObjekt(building) && Array.isArray(building.floors) ? building.floors : [];
  const wo = (nummer) => `Etage ${nummer}`;
  const kaputt = (stelle, was) => `Die Plandatei ist beschädigt - ${stelle}: ${was}`;
  for (let i = 0; i < etagen.length; i += 1) {
    const etage = etagen[i];
    const nummer = i + 1;
    if (!istObjekt(etage)) return `Die Plandatei ist beschädigt - ${wo(nummer)} ist kein Objekt.`;
    for (const feld of ['rooms', 'placements', 'furniture', 'openings']) {
      if (!Array.isArray(etage[feld]) || !etage[feld].every(istObjekt)) {
        return kaputt(wo(nummer), `«${feld}» muss eine Liste von Objekten sein.`);
      }
    }
    if (!etage.placements.every((platz) => typeof platz.entity_id === 'string')) {
      return kaputt(wo(nummer), 'Ein platziertes Gerät nennt keine Kennung.');
    }
    for (const feld of ['walls', 'outdoor']) {
      const liste = etage[feld];
      if (liste === undefined || liste === null) continue;
      if (!Array.isArray(liste) || !liste.every(istObjekt)) {
        return kaputt(wo(nummer), `«${feld}» muss eine Liste von Objekten sein.`);
      }
    }
    for (let r = 0; r < etage.rooms.length; r += 1) {
      const stelle = `${wo(nummer)}, Raum ${r + 1}`;
      if (!sindPunkte(etage.rooms[r].points)) return kaputt(stelle, 'Die Eckpunkte («points») fehlen oder sind keine Zahlenpaare.');
      if (typeof etage.rooms[r].name !== 'string') return kaputt(stelle, 'Der Name («name») fehlt oder ist kein Text.');
    }
    const waende = Array.isArray(etage.walls) ? etage.walls : [];
    for (let w = 0; w < waende.length; w += 1) {
      if (!istPaar(waende[w].a) || !istPaar(waende[w].b)) {
        return kaputt(`${wo(nummer)}, Wand ${w + 1}`, 'Anfang und Ende («a» und «b») fehlen oder sind keine Zahlenpaare.');
      }
    }
    const aussen = Array.isArray(etage.outdoor) ? etage.outdoor : [];
    for (let a = 0; a < aussen.length; a += 1) {
      if (!sindPunkte(aussen[a].points)) {
        return kaputt(`${wo(nummer)}, Aussenfläche ${a + 1}`, 'Die Eckpunkte («points») fehlen oder sind keine Zahlenpaare.');
      }
    }
    for (let m = 0; m < etage.furniture.length; m += 1) {
      if (typeof etage.furniture[m].type !== 'string') {
        return kaputt(`${wo(nummer)}, Möbel ${m + 1}`, 'Die Art («type») fehlt oder ist kein Text.');
      }
    }
  }
  return null;
}

/**
 * Der Satz, wenn der Plan der Datei für den Hub zu gross ist - sonst `null`
 * (rein, testbar). Gezählt wird die Länge des Plans als kompaktes JSON, wie
 * beim Hub (`haus3dplan.pruefen`) - nur in UTF-16-Einheiten statt in Zeichen:
 * Ein Zeichen ausserhalb der Grundebene (ein Emoji) zählt hier doppelt. Die
 * Brücke sagt «zu gross» also nie zu spät, höchstens um eine Spur zu früh.
 */
function planGroesseSatz(building) {
  let zeichen;
  try {
    zeichen = JSON.stringify(building).length;
  } catch {
    // Zu tief verschachtelt, um es überhaupt zu schreiben (`RangeError`): Das sagt die
    // Prüfung der Beschaffenheit, die danach kommt, mit ihrem eigenen Satz.
    return null;
  }
  if (zeichen <= HUB_PLAN_ZEICHEN) return null;
  return `Der Plan in der Datei ist zu gross (${Math.ceil(zeichen / 1000)} kB) - der Hub nimmt höchstens ${HUB_PLAN_ZEICHEN / 1000} kB an.`;
}

/** Der Satz, wenn die Datei als Ganzes zu gross ist, um sie auch nur zu lesen - sonst `null` (rein, testbar). */
function dateiGroesseSatz(bytes) {
  if (bytes <= DATEI_HOECHSTENS) return null;
  return `Die Datei ist zu gross (${Math.ceil(bytes / 1048576)} MB) - der Hub nimmt höchstens ${Math.floor(DATEI_HOECHSTENS / 1048576)} MB an.`;
}

/**
 * Welche Bilder einer Sicherung hinausgehen und welche nicht (rein, testbar):
 * `{senden: [[kennung, data]], weg: [{id, satz}]}`. Was der Hub ohnehin
 * ablehnte (zu gross, zu viele), geht gar nicht erst als Anfrage hinaus -
 * ein Bild hat bis zu acht Megabyte. Ob es ein Bild ist und wie es heissen
 * darf, prüft der Hub; seinen Satz bekommt, wer dagegen verstösst.
 */
function bilderAuswaehlen(bilder) {
  const senden = [];
  const weg = [];
  let gesamt = 0;
  for (const [id, data] of bilder) {
    if (typeof data !== 'string' || data === '') {
      weg.push({ id, satz: 'Das Bild in der Datei ist leer oder unlesbar.' });
    } else if (data.length > HUB_BILD_ZEICHEN) {
      weg.push({ id, satz: `Das Bild ist zu gross (höchstens ${HUB_BILD_ZEICHEN / 1048576} MB).` });
    } else if (senden.length >= HUB_BILDER) {
      weg.push({ id, satz: `Der Hub nimmt höchstens ${HUB_BILDER} Bilder an.` });
    } else if (gesamt + data.length > HUB_BILDER_GESAMT) {
      weg.push({ id, satz: `Alle Bilder zusammen dürfen ${HUB_BILDER_GESAMT / 1048576} MB nicht übersteigen.` });
    } else {
      senden.push([id, data]);
      gesamt += data.length;
    }
  }
  return { senden, weg };
}

/**
 * Die Bestätigung nach dem Einspielen (rein, testbar). `bilder` zählt, was
 * abgelegt wurde (`abgelegt`) und warum der Rest nicht (`fehlend`, Sätze). `zusatz` sind Sätze, die dazugehören:
 * weitere Pläne der Datei, der Wiederherstellungspunkt, ein Bildhinweis.
 */
function eingespieltSatz(zahlen, bilder, zusatz = []) {
  const teile = [
    zaehlen(zahlen.etagen, 'Etage', 'Etagen'),
    zaehlen(zahlen.raeume, 'Raum', 'Räume'),
    zaehlen(zahlen.oeffnungen, 'Öffnung', 'Öffnungen'),
  ];
  if (bilder.abgelegt > 0) teile.push(zaehlen(bilder.abgelegt, 'Bild', 'Bilder'));
  const saetze = [`Grundriss eingespielt: ${teile.join(', ')}.`];
  if (bilder.fehlend.length) {
    const wer = bilder.fehlend.length === 1 ? 'Ein Bild wurde' : `${bilder.fehlend.length} Bilder wurden`;
    // Meist ist es für alle derselbe Grund (zu gross, kein Bild), und dann
    // steht er einmal da. Sind es verschiedene, sagt der Satz es und nennt die
    // ersten beiden - mit dem Grund des ersten allein stünde da, 5 Bilder fehlten
    // wegen dem, woran nur eines scheiterte.
    const gruende = [...new Set(bilder.fehlend)];
    if (gruende.length === 1) saetze.push(`${wer} nicht abgelegt: ${mitPunkt(gruende[0])}`);
    else saetze.push(`${wer} nicht abgelegt, aus verschiedenen Gründen - zum Beispiel: ${gruende.slice(0, 2).map((g) => mitPunkt(g)).join(' ')}`);
    // Nur wo ein neuer Versuch etwas ändern kann: Ein Bild, das der Hub als Bild ablehnt, bliebe abgelehnt.
    if (bilder.nachholbar > 0) saetze.push(SATZ_BILD_NACHHOLEN);
  }
  return [...saetze, ...zusatz].join(' ');
}

/**
 * Hat zwischen dem Nachsehen und dem Einspielen jemand im Haus gespeichert?
 * (rein, testbar) Der Hub zählt bei jedem Speichern eine Revision hoch; war
 * seit dem Stand, den die Brücke zuletzt gesehen hat, genau eine dazwischen
 * (das Einspielen selbst), ist nichts dazwischengekommen. Fehlt eine der beiden
 * Zahlen, lässt sich das nicht sagen - dann gilt «nein», statt eine Warnung zu
 * behaupten, die niemand belegen kann.
 */
function dazwischenGespeichert(revisionVorher, revisionNachher) {
  return typeof revisionVorher === 'number' && typeof revisionNachher === 'number' && revisionNachher !== revisionVorher + 1;
}

/**
 * Der Dateiknopf wurde getippt. Die Dateiauswahl geht HIER auf, im Tipp selbst:
 * Safari auf dem iPad lässt sie nur zu, wenn sie aus der Berührung heraus
 * geöffnet wird - ein `await` davor (etwa eine Frage an den Hub) und sie bliebe
 * einfach zu, ohne ein Wort. Also nur, was sich ohne Warten entscheiden lässt.
 */
function dateiKnopfGetippt() {
  if (einspielenLaeuft) return;
  if (planLeer !== true) {
    // Der Stand hat sich seit dem Bauen der Zeile geändert (andere Hand am Plan).
    melden(SATZ_SCHON_GEZEICHNET, 'fehler');
    planHinweis();
    return;
  }
  dateiAuswaehlen();
}

/**
 * Das Dateifeld öffnen. Eines für die ganze Sitzung, versteckt im Dokument:
 * Ein Feld, das nie angehängt wird, öffnet sich in manchen Browsern nicht, und
 * eines je Tipp bliebe liegen, wenn die Auswahl ohne Datei endet (nicht jeder
 * Browser sagt es). `value` wird vorher geleert, damit dieselbe Datei noch
 * einmal gewählt werden kann - nach einem Fehler und einer Korrektur ist das
 * der übliche Fall.
 */
function dateiAuswaehlen() {
  if (!dateiFeld) {
    dateiFeld = document.createElement('input');
    dateiFeld.type = 'file';
    dateiFeld.accept = DATEI_ENDUNGEN;
    dateiFeld.hidden = true;
    dateiFeld.setAttribute('aria-hidden', 'true');
    dateiFeld.setAttribute('tabindex', '-1');
    dateiFeld.addEventListener('change', () => {
      const datei = dateiFeld.files && dateiFeld.files[0];
      dateiFeld.value = '';
      // Keine Datei gewählt (abgebrochen): kein Fehler, nichts geschieht.
      if (datei) grundrissEinspielen(datei);
    });
    document.body.append(dateiFeld);
  }
  dateiFeld.value = '';
  dateiFeld.click();
}

/**
 * Eine gewählte Datei einspielen und sagen, wie es ausging. Wirft nie: Wer den
 * Knopf getippt hat, hat sonst nichts als eine Zeile, die verschwunden ist.
 */
async function grundrissEinspielen(datei) {
  if (einspielenLaeuft) return;
  einspielenLaeuft = true;
  planHinweis();
  let ausgang;
  try {
    ausgang = await dateiEinspielen(datei);
  } catch {
    ausgang = { art: 'nein', satz: 'Beim Einspielen ist etwas schiefgegangen. Am Plan hat sich nichts geändert.' };
  }
  einspielenLaeuft = false;
  // Steht der Plan jetzt, ist der Hinweis weg; sonst kommt er zurück - dann
  // auch mit dem Fokus auf dem Knopf, von dem die Person ausging.
  planHinweis();
  if (ausgang.art === 'ok') {
    melden(ausgang.satz, ausgang.warnung ? 'fehler' : 'hinweis');
    fokusInsHaus();
    return;
  }
  melden(ausgang.satz, 'fehler');
  if (dateiKnopf && dateiKnopf.isConnected) fokusSetzen(dateiKnopf);
}

/**
 * Der Plan steht, die Zeile mit dem Knopf ist weg - und mit ihr der Fokus: Er
 * fiele auf <body>, und weil die Zeilen am Ende des Dokuments stehen, finge die
 * nächste Tab-Taste nicht im Haus an, sondern verliesse die Seite. Darum geht er
 * ins Haus, wo man jetzt weiterarbeitet - aber nur, wo er wirklich verloren ist:
 * Hat die Person inzwischen woanders hingetippt, bleibt er dort.
 */
function fokusInsHaus() {
  const aktiv = fokusElement();
  if (aktiv && aktiv !== document.body) return;
  const haus = document.getElementById('haus');
  // Ohne diese Angabe nähme ein <main> keinen Fokus.
  haus.setAttribute('tabindex', '-1');
  fokusSetzen(haus);
}

/**
 * Der Satz zu einer Absage (rein, testbar): Der Hub nennt ihn selbst - nur
 * wenn die Verbindung fehlt, sagt es die Brücke.
 */
function absageSatz(fehler) {
  if (fehler && fehler.code === 'not_connected') return SATZ_NETZ_WEG;
  return mitPunkt(fehlerSatz([fehler]));
}

/**
 * Lässt die Absage offen, ob der Hub den Befehl ausgeführt hat? (rein, testbar)
 *
 * Ja, wo die Antwort fehlt oder nichts besagt, nachdem der Hub schon geschrieben
 * haben kann:
 *  - `not_connected`: Die Verbindung riss, die Anfrage war womöglich schon
 *    angekommen (Frist, WLAN am Rand);
 *  - `invalid_response`: Die Antwort war kein JSON (ein Proxy davor);
 *  - `unknown_error`: Der Hub «verschluckte» sich - und das geschieht auch NACH dem
 *    Schreiben (er meldet das Ereignis nach dem Ablegen);
 *  - `http_5xx`: ein Fehler des Hubs oder eines Proxys davor, 502 und 504 meist
 *    erst, nachdem der Hub längst angewendet hat.
 *  - ohne Code: Kein Fehler, der vom Hub oder von `ruf` stammt, sondern eine Ausnahme
 *    irgendwo auf dem Weg zurück (nach dem Schreiben kann sie noch kommen). Von einer
 *    Absage weiss die Brücke dann nichts - und «nichts geändert» zu sagen und Bilder
 *    wegzunehmen wäre das Teure, wenn es falsch ist; ein offener Satz kostet nichts.
 * Nein, wo der Hub vor dem Schreiben absagt: eine Absage mit Code und Satz (`belegt`,
 * `invalid_format`, `too_large` ...), 401, 403, 429, 413. Ohne «Rückschau» in einem
 * regulären Ausdruck (ältere Safari-Fassungen verwerfen sonst die ganze Datei).
 */
function ausgangUnklar(fehler) {
  if (!fehler || typeof fehler.code !== 'string') return true;
  const code = fehler.code;
  if (code === 'not_connected' || code === 'invalid_response' || code === 'unknown_error') return true;
  return /^http_5\d\d$/.test(code);
}

/**
 * Könnte ein zweiter Versuch dasselbe Bild ablegen? (rein, testbar) Ja, wo der Hub nicht
 * geantwortet hat oder gerade nicht konnte: keine eindeutige Antwort (`ausgangUnklar`), zu
 * viele Anfragen (429), Zeitüberschreitung (408). Nein, wo er das Bild selbst ablehnt
 * («Möglich sind Bilder als PNG, JPEG oder WebP», zu gross, kein Recht).
 */
function istWiederholbar(fehler) {
  return ausgangUnklar(fehler) || (Boolean(fehler) && (fehler.code === 'http_429' || fehler.code === 'http_408'));
}

/** Der Satz zu einem Ausgang, der offen bleibt (rein, testbar): beim Netz ein anderer als bei einer Antwort, die nichts sagt. */
function unklarSatz(fehler) {
  return fehler && fehler.code === 'not_connected' ? SATZ_ABGERISSEN : SATZ_UNKLAR;
}

/**
 * Etwas ging nicht, und am Plan hat sich nichts geändert. `netz` sagt, dass der
 * Hub nicht zu erreichen war: Dann wartet nichts mehr auf eine weitere Anfrage.
 */
function abgelehnt(satz, netz = false) {
  return { art: 'nein', netz, satz: `${mitPunkt(satz)} Am Plan hat sich nichts geändert.` };
}

/** Die Absage zu einem Fehler des Hubs - mit dem Wissen, ob es das Netz war. */
function abgelehntDurch(fehler) {
  return abgelehnt(absageSatz(fehler), Boolean(fehler) && fehler.code === 'not_connected');
}

/**
 * Nachsehen, ob der Plan noch leer ist - beim Hub, nicht aus dem Gedächtnis
 * der Brücke. Über `callWS`: So geht der gelesene Stand auch an `planGelesen`,
 * und der Hinweis unter dem Haus richtet sich danach.
 * `{art: 'leer', building, revision}`, `{art: 'belegt'}` oder `{art: 'nein', satz}`;
 * die Revision braucht der Vergleich nach dem Einspielen (`dazwischenGespeichert`).
 */
async function planNochLeer() {
  let stand;
  try {
    stand = await callWS({ type: 'neonplan3d/building/get' });
  } catch (fehler) {
    return abgelehntDurch(fehler);
  }
  if (!stand || !istObjekt(stand.building)) return abgelehnt('Der Hub hat den Stand des Plans nicht genannt');
  if (!planIstLeer(stand.building)) return { art: 'belegt', satz: SATZ_SCHON_GEZEICHNET };
  return { art: 'leer', building: stand.building, revision: stand.revision };
}

/**
 * Gab es dieses Bild beim Hub schon? Gefragt mit `image/get`: «gibt es nicht»
 * ist die schnelle Antwort, ein vorhandenes kommt ganz zurück (selten, und
 * höchstens acht Megabyte). Im Zweifel «ja»: Was nicht sicher neu ist, räumt
 * später niemand weg. Wirft nur, wenn der Hub nicht zu erreichen ist.
 */
async function bildGibtEs(id) {
  try {
    await callWS({ type: 'neonplan3d/image/get', image_id: id });
    return true;
  } catch (fehler) {
    if (fehler && fehler.code === 'not_connected') throw fehler;
    return !(fehler && fehler.code === 'not_found');
  }
}

/**
 * Alle Zeichenketten in einem Plan, auch die Teile einer Komma-Liste (rein, testbar) - so
 * sucht der Hub, welche Bilder ein Plan nennt (`bild_ids`): Der Hintergrund einer Etage, die
 * Bilder an einem Möbel, die Fotos eines Rahmens, und was sonst wie eine Kennung aussieht.
 * Lieber ein Bild zu viel behalten als eines zu wenig. Ohne Rekursion.
 */
function planTexte(building) {
  const texte = new Set();
  const stapel = [building];
  while (stapel.length > 0) {
    const wert = stapel.pop();
    if (typeof wert === 'string') {
      for (const teil of wert.split(',')) texte.add(teil.trim());
    } else if (wert !== null && typeof wert === 'object') {
      for (const kind of Array.isArray(wert) ? wert : Object.values(wert)) stapel.push(kind);
    }
  }
  return texte;
}

/**
 * Bilder wieder wegnehmen, die dieser Lauf beim Hub neu abgelegt hat, wenn der
 * Plan dazu nicht angenommen wurde: Sonst blieben sie liegen, ohne dass sie
 * einer nennt (der Hub räumt solche erst beim Start nach einem Tag weg), und
 * zählten bis dahin gegen seine Grenze von 200 Bildern und 64 MB. Nur Bilder,
 * die es vorher NICHT gab - ein Bild, das ein Stockwerk des Hauses zeigt, ist
 * nicht unseres. Ein Bild, das ein Wiederherstellungspunkt nennt, behält der Hub
 * von sich aus. Der Versuch ist die Zugabe: Misslingt er, bleibt es beim alten
 * Stand, und ist der Hub weg, wartet er nicht auf jede Frist.
 */
async function bilderZurueck(kennungen) {
  if (kennungen.length === 0) return;
  // Zuerst nachsehen, was der Plan JETZT nennt: Spielt ein anderes Gerät dieselbe Sicherung
  // ein, nennt sein Plan dieselbe Bildkennung - und der Hub schützt beim Löschen nur Bilder,
  // die ein Wiederherstellungspunkt nennt, nicht die des jetzigen Plans. Was ein Plan
  // nennt, bleibt; lässt sich der Plan nicht lesen, bleibt alles (im Zweifel liegen lassen:
  // der Hub räumt Bilder, die niemand nennt, beim Start von selbst weg).
  let stand;
  try {
    stand = await callWS({ type: 'neonplan3d/building/get' });
  } catch {
    return;
  }
  if (!stand || !istObjekt(stand.building)) return;
  const genannt = planTexte(stand.building);
  for (const id of kennungen) {
    if (genannt.has(id)) continue;
    try {
      await callWS({ type: 'neonplan3d/image/delete', image_id: id });
    } catch (fehler) {
      if (fehler && fehler.code === 'not_connected') return;
    }
  }
}

/**
 * Der ganze Weg einer Datei: prüfen, lesen, auswerten, nachsehen, Bilder
 * ablegen, nachsehen, einspielen. `{art: 'ok' | 'nein' | 'belegt' | 'abgerissen', satz}`.
 *
 * Die Bilder gehen VOR dem Plan hinaus. Gemessen (der Editor ist offen, das
 * Bild braucht vier Sekunden): Mit dem Plan zuerst kommt «neue Revision» an, der
 * Editor lädt den Plan und fragt gleich nach dem Bild der Etage - der Hub
 * antwortet «gibt es nicht» (`image/get`: `not_found`), und die Vorlage fehlt
 * bis zum Neuladen. Mit den Bildern zuerst ist sie da. Bei einem Bild, das in
 * Millisekunden ankommt (Heimnetz, ein paar hundert kB), zeigt sich der
 * Unterschied nicht - er hängt an der Zeit, die das Bild braucht. Der Preis:
 * Lehnt der Hub den Plan danach ab, sind die Bilder schon da - sie gehen dann
 * wieder weg (`bilderZurueck`).
 */
async function dateiEinspielen(datei) {
  if (!datei || !(datei.size > 0)) return abgelehnt('Die Datei ist leer.');
  const zuGross = dateiGroesseSatz(datei.size);
  if (zuGross) return abgelehnt(zuGross);
  let text;
  try {
    text = await datei.text();
  } catch {
    return abgelehnt('Die Datei liess sich nicht lesen.');
  }
  // Die Grösse des Plans prüft `dateiAuswerten` selbst (als Erstes, bevor es ihn Wert für Wert ansieht).
  const lesen = dateiAuswerten(text);
  text = null;
  if (!lesen.ok) return abgelehnt(lesen.satz);
  const bilder = bilderAuswaehlen(lesen.bilder);

  // Erst nachsehen, bevor Bilder hinausgehen, die ein belegter Plan nie braucht.
  const stand = await planNochLeer();
  if (stand.art !== 'leer') return stand;

  const neu = [];
  const ausgang = await bilderUndPlan(lesen, bilder, stand, neu);
  // Hat der Hub den Plan abgelehnt, brauchen seine neuen Bilder niemand mehr. Nicht bei
  // «abgerissen» (der Plan kann angekommen sein und sie nennen), nicht bei «belegt» (dort
  // steht ein Plan, den jemand anderes eingespielt oder gezeichnet hat - er kann dieselben
  // Bilder nennen, und ein Bild zu viel kostet nichts, eines zu wenig die Vorlage) und
  // nicht, wenn der Hub nicht zu erreichen war (kein Warten auf jede Frist).
  if (ausgang.art === 'nein' && !ausgang.netz) await bilderZurueck(neu);
  return ausgang;
}

/**
 * Die Bilder ablegen, noch einmal nachsehen, den Plan einspielen. `neu` füllt
 * sich mit den Kennungen, die es beim Hub vorher nicht gab (für `bilderZurueck`).
 * `stand` ist, was die Brücke zuletzt vom Plan gesehen hat.
 */
async function bilderUndPlan(lesen, bilder, stand, neu) {
  const fehlend = bilder.weg.map((bild) => bild.satz);
  let abgelegt = 0;
  let nachholbar = 0;
  for (const [id, data] of bilder.senden) {
    try {
      const gab = await bildGibtEs(id);
      await callWS({ type: 'neonplan3d/image/set', image_id: id, data });
      abgelegt += 1;
      if (!gab) neu.push(id);
    } catch (fehler) {
      // Ist der Hub weg, geht auch der Plan nicht hinaus - und jedes weitere
      // Bild wartete umsonst auf seine Frist.
      if (fehler && fehler.code === 'not_connected') return abgelehnt(SATZ_NETZ_WEG, true);
      fehlend.push(absageSatz(fehler));
      if (istWiederholbar(fehler)) nachholbar += 1;
    }
  }

  // So spät wie möglich noch einmal: Die Bilder brauchen Zeit, und in der Zeit
  // kann ein anderes Gerät gezeichnet haben.
  let zuletzt = stand;
  if (bilder.senden.length) {
    zuletzt = await planNochLeer();
    if (zuletzt.art !== 'leer') return zuletzt;
  }

  let ergebnis;
  try {
    // Packs reisen nie mit (Regel 4), und weitere Pläne gibt es nicht. `nur_wenn_leer`: Der
    // Hub prüft unter seiner Sperre, ob noch nichts gezeichnet ist, und sagt sonst `belegt`.
    ergebnis = await callWS({ type: 'neonplan3d/backup/import', building: lesen.building, packs: [], nur_wenn_leer: true });
  } catch (fehler) {
    // Ein anderes Gerät war schneller: Der Hub hat nichts angefasst. Den Stand lesen wir
    // gleich noch einmal (`planGelesen`): Sonst stünde der Hinweis mit dem Knopf weiter unter
    // einem Haus, in dem schon etwas steht, bis das Ereignis des anderen Geräts hier ankommt.
    if (fehler && fehler.code === 'belegt') {
      await planNochLeer();
      return { art: 'belegt', satz: SATZ_SCHON_GEZEICHNET };
    }
    // Keine Antwort, die etwas sagt: Der Plan kann liegen - weder «nichts geändert» noch aufräumen.
    if (ausgangUnklar(fehler)) return { art: 'abgerissen', satz: unklarSatz(fehler) };
    return abgelehntDurch(fehler);
  }
  const abgelegtPlan = istObjekt(ergebnis) && istObjekt(ergebnis.building) ? ergebnis.building : lesen.building;
  const zusatz = [];
  if (lesen.weitere > 0) {
    zusatz.push(`Übernommen ist nur der Hauptplan - weitere Pläne (${lesen.weitere}) gibt es in dieser Fassung nicht.`);
  }
  // Ein Plan mit Räumen lässt der Hub nicht ersetzen (`nur_wenn_leer`). Gespeichert haben
  // kann dazwischen aber doch jemand: «Etage hinzufügen» legt eine Etage ohne Raum an, und
  // der Plan gilt weiter als leer. Das Einspielen ersetzt dann diesen Stand. Verloren ist
  // nichts - der Hub legt vor dem Einspielen immer einen Wiederherstellungspunkt an -, aber
  // der, dessen Stand es war, soll nicht ahnungslos davorstehen. Die Revision verrät es.
  const dazwischen = dazwischenGespeichert(zuletzt.revision, ergebnis && ergebnis.revision);
  if (dazwischen) zusatz.push(SATZ_DAZWISCHEN);
  else if (planZahlen(zuletzt.building).etagen > 0) {
    zusatz.push('Der Stand davor liegt unter Einstellungen → Sicherung als Wiederherstellungspunkt.');
  }
  // `callWS` hat den Satz zu einem Hintergrund, der hier nie lädt, schon gemeldet
  // (`hintergrundHinweis`) - und diese Bestätigung ersetzt ihn gleich. Also
  // gehört er hierher.
  const hintergrund = hintergrundSatz(abgelegtPlan, location.href);
  if (hintergrund) zusatz.push(hintergrund);
  return {
    art: 'ok',
    warnung: fehlend.length > 0 || dazwischen,
    satz: eingespieltSatz(planZahlen(abgelegtPlan), { abgelegt, fehlend, nachholbar }, zusatz),
  };
}

// ═════════════════════════════════════════════════════════════════════════
// Symbole
// ═════════════════════════════════════════════════════════════════════════
//
// Eine kleine Auswahl aus den Material Design Icons (Paket @mdi/js,
// Apache-2.0 - Herkunft und Fassung stehen in HERKUNFT.md). Fest hier
// eingetragen: Zur Laufzeit wird nichts nachgeladen, und von aussen schon
// gar nicht.

const PFEIL_ZURUECK = 'M20,11V13H8L13.5,18.5L12.08,19.92L4.16,12L12.08,4.08L13.5,5.5L8,11H20Z';

// Ein schlichter Ring für alles, was nicht in der Auswahl steht.
const ERSATZ_SYMBOL =
  'M12,20A8,8 0 0,1 4,12A8,8 0 0,1 12,4A8,8 0 0,1 20,12A8,8 0 0,1 12,20M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2Z';

const SYMBOLE = {
  lightbulb:
    'M12,2A7,7 0 0,0 5,9C5,11.38 6.19,13.47 8,14.74V17A1,1 0 0,0 9,18H15A1,1 0 0,0 16,17V14.74C17.81,13.47 19,11.38 19,9A7,7 0 0,0 12,2M9,21A1,1 0 0,0 10,22H14A1,1 0 0,0 15,21V20H9V21Z',
  'lightbulb-outline':
    'M12,2A7,7 0 0,1 19,9C19,11.38 17.81,13.47 16,14.74V17A1,1 0 0,1 15,18H9A1,1 0 0,1 8,17V14.74C6.19,13.47 5,11.38 5,9A7,7 0 0,1 12,2M9,21V20H15V21A1,1 0 0,1 14,22H10A1,1 0 0,1 9,21M12,4A5,5 0 0,0 7,9C7,11.05 8.23,12.81 10,13.58V16H14V13.58C15.77,12.81 17,11.05 17,9A5,5 0 0,0 12,4Z',
  'lightbulb-group':
    'M15 14V16A1 1 0 0 1 14 17H10A1 1 0 0 1 9 16V14A5 5 0 1 1 15 14M14 18H10V19A1 1 0 0 0 11 20H13A1 1 0 0 0 14 19M7 19V18H5V19A1 1 0 0 0 6 20H7.17A2.93 2.93 0 0 1 7 19M5 10A6.79 6.79 0 0 1 5.68 7A4 4 0 0 0 4 14.45V16A1 1 0 0 0 5 17H7V14.88A6.92 6.92 0 0 1 5 10M17 18V19A2.93 2.93 0 0 1 16.83 20H18A1 1 0 0 0 19 19V18M18.32 7A6.79 6.79 0 0 1 19 10A6.92 6.92 0 0 1 17 14.88V17H19A1 1 0 0 0 20 16V14.45A4 4 0 0 0 18.32 7Z',
  lamp:
    'M8,2H16L20,14H4L8,2M11,15H13V20H18V22H6V20H11V15Z',
  'floor-lamp':
    'M15,2L17,9H7L9,2M11,10H13V20H16V22H8V20H11V10Z',
  'ceiling-light':
    'M8,9H11V4H13V9H16L20,17H4L8,9M14,18A2,2 0 0,1 12,20A2,2 0 0,1 10,18H14Z',
  'led-strip-variant':
    'M2.95 3L2 6.91L19.34 11.25L20.29 7.34L2.95 3M6.09 6.89L4.16 6.41L4.64 4.46L6.57 4.94L6.09 6.89M9.94 7.86L8 7.38L8.5 5.42L10.42 5.91L9.94 7.86M13.8 8.82L11.87 8.34L12.35 6.39L14.27 6.87L13.8 8.82M17.65 9.79L15.72 9.31L16.2 7.35L18.13 7.84L17.65 9.79M4.66 12.75L3.71 16.66L21.05 21L22 17.1L4.66 12.75M7.8 16.65L5.88 16.16L6.35 14.21L8.28 14.69L7.8 16.65M11.65 17.61L9.73 17.13L10.2 15.18L12.13 15.66L11.65 17.61M15.5 18.58L13.58 18.09L14.06 16.14L16 16.62L15.5 18.58M19.36 19.54L17.43 19.06L17.91 17.11L19.84 17.59L19.36 19.54M6.25 12.11L11 10.2L17.75 11.89L13 13.8L6.25 12.11Z',
  'power-socket-eu':
    'M7.5,10.5A1.5,1.5 0 0,1 9,12A1.5,1.5 0 0,1 7.5,13.5C6.66,13.5 6,12.83 6,12A1.5,1.5 0 0,1 7.5,10.5M16.5,10.5A1.5,1.5 0 0,1 18,12A1.5,1.5 0 0,1 16.5,13.5A1.5,1.5 0 0,1 15,12A1.5,1.5 0 0,1 16.5,10.5M4.22,2H19.78C21,2 22,3 22,4.22V19.78A2.22,2.22 0 0,1 19.78,22H4.22C3,22 2,21 2,19.78V4.22A2.22,2.22 0 0,1 4.22,2M12,4A8,8 0 0,0 4,12A8,8 0 0,0 12,20A8,8 0 0,0 20,12A8,8 0 0,0 12,4Z',
  'power-socket-ch':
    'M19.78 2H4.22C3 2 2 3 2 4.22V19.78C2 21 3 22 4.22 22H19.78C21 22 22 21 22 19.78V4.22C22 3 21 2 19.78 2M20 13L16.55 16.45C16.19 16.81 15.75 17 15.3 17H8.7C8.25 17 7.81 16.81 7.45 16.45L4 13C3.5 12.5 3.5 11.5 4 11L7.45 7.55C7.81 7.19 8.25 7 8.7 7H15.3C15.75 7 16.19 7.19 16.55 7.55L20 11C20.5 11.5 20.5 12.5 20 13M10.5 14C10.5 13.17 11.17 12.5 12 12.5S13.5 13.17 13.5 14 12.83 15.5 12 15.5 10.5 14.83 10.5 14M15.5 12C15.5 11.17 16.17 10.5 17 10.5S18.5 11.17 18.5 12 17.83 13.5 17 13.5 15.5 12.83 15.5 12M5.5 12C5.5 11.17 6.17 10.5 7 10.5S8.5 11.17 8.5 12 7.83 13.5 7 13.5 5.5 12.83 5.5 12Z',
  'power-plug':
    'M16,7V3H14V7H10V3H8V7H8C7,7 6,8 6,9V14.5L9.5,18V21H14.5V18L18,14.5V9C18,8 17,7 16,7Z',
  'light-switch':
    'M8 6V18H16V6H8M14 10H10V8H14V10M19.4 1.6C19 1.2 18.5 1 18 1H6C5.5 1 5 1.2 4.6 1.6C4.2 2 4 2.5 4 3V21C4 21.5 4.2 22 4.6 22.4C5 22.8 5.5 23 6 23H18C18.5 23 19 22.8 19.4 22.4C19.8 22 20 21.5 20 21V3C20 2.5 19.8 2 19.4 1.6M18 21H6V3H18V21Z',
  flash:
    'M7,2V13H10V22L17,10H13L17,2H7Z',
  'window-shutter':
    'M3 4H21V8H19V20H17V8H7V20H5V8H3V4M8 9H16V11H8V9M8 12H16V14H8V12M8 15H16V17H8V15M8 18H16V20H8V18Z',
  'window-shutter-open':
    'M3 4H21V8H19V20H17V8H7V20H5V8H3V4M8 9H16V11H8V9Z',
  blinds:
    'M3,2H21A1,1 0 0,1 22,3V5A1,1 0 0,1 21,6H20V13A1,1 0 0,1 19,14H13V16.17C14.17,16.58 15,17.69 15,19A3,3 0 0,1 12,22A3,3 0 0,1 9,19C9,17.69 9.83,16.58 11,16.17V14H5A1,1 0 0,1 4,13V6H3A1,1 0 0,1 2,5V3A1,1 0 0,1 3,2M12,18A1,1 0 0,0 11,19A1,1 0 0,0 12,20A1,1 0 0,0 13,19A1,1 0 0,0 12,18Z',
  'blinds-open':
    'M3 2H21C21.55 2 22 2.45 22 3V5C22 5.55 21.55 6 21 6H20V7C20 7.55 19.55 8 19 8H13V10.17C14.17 10.58 15 11.7 15 13C15 14.66 13.66 16 12 16C10.34 16 9 14.66 9 13C9 11.69 9.84 10.58 11 10.17V8H5C4.45 8 4 7.55 4 7V6H3C2.45 6 2 5.55 2 5V3C2 2.45 2.45 2 3 2M12 12C11.45 12 11 12.45 11 13C11 13.55 11.45 14 12 14C12.55 14 13 13.55 13 13C13 12.45 12.55 12 12 12Z',
  'roller-shade':
    'M20 19V3H4V19H2V21H22V19H20M6 19V13H11V14.8C10.6 15.1 10.2 15.6 10.2 16.2C10.2 17.2 11 18 12 18S13.8 17.2 13.8 16.2C13.8 15.6 13.5 15.1 13 14.8V13H18V19H6Z',
  curtains:
    'M23 3H1V1H23V3M2 22H6C6 19 4 17 4 17C10 13 11 4 11 4H2V22M22 4H13C13 4 14 13 20 17C20 17 18 19 18 22H22V4Z',
  'awning-outline':
    'M5.06 7C4.63 7 4.22 7.14 3.84 7.42C3.46 7.7 3.24 8.06 3.14 8.5L2.11 12.91C1.86 14 2.06 14.92 2.69 15.73C2.81 15.85 2.93 15.97 3.04 16.07C3.63 16.64 4.28 17 5.22 17C6.16 17 6.91 16.59 7.47 16.05C8.1 16.67 8.86 17 9.8 17C10.64 17 11.44 16.63 12 16.07C12.68 16.7 13.45 17 14.3 17C15.17 17 15.91 16.67 16.54 16.05C17.11 16.62 17.86 17 18.81 17C19.76 17 20.43 16.65 21 16.06C21.09 15.97 21.18 15.87 21.28 15.77C21.94 14.95 22.14 14 21.89 12.91L20.86 8.5C20.73 8.06 20.5 7.7 20.13 7.42C19.77 7.14 19.38 7 18.94 7H5.06M18.89 8.97L19.97 13.38C20.06 13.81 19.97 14.2 19.69 14.55C19.44 14.86 19.13 15 18.75 15C18.44 15 18.17 14.9 17.95 14.66C17.73 14.43 17.61 14.16 17.58 13.84L16.97 9L18.89 8.97M5.06 9H7.03L6.42 13.84C6.3 14.63 5.91 15 5.25 15C4.84 15 4.53 14.86 4.31 14.55C4.03 14.2 3.94 13.81 4.03 13.38L5.06 9M9.05 9H11V13.7C11 14.05 10.89 14.35 10.64 14.62C10.39 14.88 10.08 15 9.7 15C9.36 15 9.07 14.88 8.84 14.59C8.61 14.3 8.5 14 8.5 13.66V13.5L9.05 9M13 9H14.95L15.5 13.5C15.58 13.92 15.5 14.27 15.21 14.57C14.95 14.87 14.61 15 14.2 15C13.89 15 13.61 14.88 13.36 14.62C13.11 14.35 13 14.05 13 13.7V9Z',
  garage:
    'M19,20H17V11H7V20H5V9L12,5L19,9V20M8,12H16V14H8V12M8,15H16V17H8V15M16,18V20H8V18H16Z',
  'garage-open':
    'M19,20H17V11H7V20H5V9L12,5L19,9V20M8,12H16V14H8V12Z',
  gate:
    'M9 6V11H7V7H5V11H3V9H1V21H3V19H5V21H7V19H9V21H11V19H13V21H15V19H17V21H19V19H21V21H23V9H21V11H19V7H17V11H15V6H13V11H11V6H9M3 13H5V17H3V13M7 13H9V17H7V13M11 13H13V17H11V13M15 13H17V17H15V13M19 13H21V17H19V13Z',
  door:
    'M8,3C6.89,3 6,3.89 6,5V21H18V5C18,3.89 17.11,3 16,3H8M8,5H16V19H8V5M13,11V13H15V11H13Z',
  'door-open':
    'M12,3C10.89,3 10,3.89 10,5H3V19H2V21H22V19H21V5C21,3.89 20.11,3 19,3H12M12,5H19V19H12V5M5,11H7V13H5V11Z',
  'window-closed-variant':
    'M21 20V2H3V20H1V23H23V20M19 4V11H13V4M5 4H11V11H5M5 20V13H11V20M13 20V13H19V20Z',
  'window-open-variant':
    'M21 20V2H3V20H1V23H23V20M19 4V11H17V4M5 4H7V11H5M5 20V13H7V20M9 20V4H15V20M17 20V13H19V20Z',
  thermometer:
    'M15 13V5A3 3 0 0 0 9 5V13A5 5 0 1 0 15 13M12 4A1 1 0 0 1 13 5V8H11V5A1 1 0 0 1 12 4Z',
  'water-percent':
    'M12,3.25C12,3.25 6,10 6,14C6,17.32 8.69,20 12,20A6,6 0 0,0 18,14C18,10 12,3.25 12,3.25M14.47,9.97L15.53,11.03L9.53,17.03L8.47,15.97M9.75,10A1.25,1.25 0 0,1 11,11.25A1.25,1.25 0 0,1 9.75,12.5A1.25,1.25 0 0,1 8.5,11.25A1.25,1.25 0 0,1 9.75,10M14.25,14.5A1.25,1.25 0 0,1 15.5,15.75A1.25,1.25 0 0,1 14.25,17A1.25,1.25 0 0,1 13,15.75A1.25,1.25 0 0,1 14.25,14.5Z',
  'motion-sensor':
    'M10,0.2C9,0.2 8.2,1 8.2,2C8.2,3 9,3.8 10,3.8C11,3.8 11.8,3 11.8,2C11.8,1 11,0.2 10,0.2M15.67,1A7.33,7.33 0 0,0 23,8.33V7A6,6 0 0,1 17,1H15.67M18.33,1C18.33,3.58 20.42,5.67 23,5.67V4.33C21.16,4.33 19.67,2.84 19.67,1H18.33M21,1A2,2 0 0,0 23,3V1H21M7.92,4.03C7.75,4.03 7.58,4.06 7.42,4.11L2,5.8V11H3.8V7.33L5.91,6.67L2,22H3.8L6.67,13.89L9,17V22H10.8V15.59L8.31,11.05L9.04,8.18L10.12,10H15V8.2H11.38L9.38,4.87C9.08,4.37 8.54,4.03 7.92,4.03Z',
  'smoke-detector':
    'M12,18A6,6 0 0,0 18,12C18,8.68 15.31,6 12,6C8.68,6 6,8.68 6,12A6,6 0 0,0 12,18M19,3A2,2 0 0,1 21,5V19A2,2 0 0,1 19,21H5C3.89,21 3,20.1 3,19V5C3,3.89 3.89,3 5,3H19M8,12A4,4 0 0,1 12,8A4,4 0 0,1 16,12A4,4 0 0,1 12,16A4,4 0 0,1 8,12Z',
  fire:
    'M17.66 11.2C17.43 10.9 17.15 10.64 16.89 10.38C16.22 9.78 15.46 9.35 14.82 8.72C13.33 7.26 13 4.85 13.95 3C13 3.23 12.17 3.75 11.46 4.32C8.87 6.4 7.85 10.07 9.07 13.22C9.11 13.32 9.15 13.42 9.15 13.55C9.15 13.77 9 13.97 8.8 14.05C8.57 14.15 8.33 14.09 8.14 13.93C8.08 13.88 8.04 13.83 8 13.76C6.87 12.33 6.69 10.28 7.45 8.64C5.78 10 4.87 12.3 5 14.47C5.06 14.97 5.12 15.47 5.29 15.97C5.43 16.57 5.7 17.17 6 17.7C7.08 19.43 8.95 20.67 10.96 20.92C13.1 21.19 15.39 20.8 17.03 19.32C18.86 17.66 19.5 15 18.56 12.72L18.43 12.46C18.22 12 17.66 11.2 17.66 11.2M14.5 17.5C14.22 17.74 13.76 18 13.4 18.1C12.28 18.5 11.16 17.94 10.5 17.28C11.69 17 12.4 16.12 12.61 15.23C12.78 14.43 12.46 13.77 12.33 13C12.21 12.26 12.23 11.63 12.5 10.94C12.69 11.32 12.89 11.7 13.13 12C13.9 13 15.11 13.44 15.37 14.8C15.41 14.94 15.43 15.08 15.43 15.23C15.46 16.05 15.1 16.95 14.5 17.5H14.5Z',
  water:
    'M12,20A6,6 0 0,1 6,14C6,10 12,3.25 12,3.25C12,3.25 18,10 18,14A6,6 0 0,1 12,20Z',
  television:
    'M21,17H3V5H21M21,3H3A2,2 0 0,0 1,5V17A2,2 0 0,0 3,19H8V21H16V19H21A2,2 0 0,0 23,17V5A2,2 0 0,0 21,3Z',
  speaker:
    'M12,12A3,3 0 0,0 9,15A3,3 0 0,0 12,18A3,3 0 0,0 15,15A3,3 0 0,0 12,12M12,20A5,5 0 0,1 7,15A5,5 0 0,1 12,10A5,5 0 0,1 17,15A5,5 0 0,1 12,20M12,4A2,2 0 0,1 14,6A2,2 0 0,1 12,8C10.89,8 10,7.1 10,6C10,4.89 10.89,4 12,4M17,2H7C5.89,2 5,2.89 5,4V20A2,2 0 0,0 7,22H17A2,2 0 0,0 19,20V4C19,2.89 18.1,2 17,2Z',
  music:
    'M21,3V15.5A3.5,3.5 0 0,1 17.5,19A3.5,3.5 0 0,1 14,15.5A3.5,3.5 0 0,1 17.5,12C18.04,12 18.55,12.12 19,12.34V6.47L9,8.6V17.5A3.5,3.5 0 0,1 5.5,21A3.5,3.5 0 0,1 2,17.5A3.5,3.5 0 0,1 5.5,14C6.04,14 6.55,14.12 7,14.34V6L21,3Z',
  projector:
    'M16,6C14.87,6 13.77,6.35 12.84,7H4C2.89,7 2,7.89 2,9V15C2,16.11 2.89,17 4,17H5V18A1,1 0 0,0 6,19H8A1,1 0 0,0 9,18V17H15V18A1,1 0 0,0 16,19H18A1,1 0 0,0 19,18V17H20C21.11,17 22,16.11 22,15V9C22,7.89 21.11,7 20,7H19.15C18.23,6.35 17.13,6 16,6M16,7.5A3.5,3.5 0 0,1 19.5,11A3.5,3.5 0 0,1 16,14.5A3.5,3.5 0 0,1 12.5,11A3.5,3.5 0 0,1 16,7.5M4,9H8V10H4V9M16,9A2,2 0 0,0 14,11A2,2 0 0,0 16,13A2,2 0 0,0 18,11A2,2 0 0,0 16,9M4,11H8V12H4V11M4,13H8V14H4V13Z',
  'gamepad-variant':
    'M7,6H17A6,6 0 0,1 23,12A6,6 0 0,1 17,18C15.22,18 13.63,17.23 12.53,16H11.47C10.37,17.23 8.78,18 7,18A6,6 0 0,1 1,12A6,6 0 0,1 7,6M6,9V11H4V13H6V15H8V13H10V11H8V9H6M15.5,12A1.5,1.5 0 0,0 14,13.5A1.5,1.5 0 0,0 15.5,15A1.5,1.5 0 0,0 17,13.5A1.5,1.5 0 0,0 15.5,12M18.5,9A1.5,1.5 0 0,0 17,10.5A1.5,1.5 0 0,0 18.5,12A1.5,1.5 0 0,0 20,10.5A1.5,1.5 0 0,0 18.5,9Z',
  'robot-vacuum':
    'M12,2C14.65,2 17.19,3.06 19.07,4.93L17.65,6.35C16.15,4.85 14.12,4 12,4C9.88,4 7.84,4.84 6.35,6.35L4.93,4.93C6.81,3.06 9.35,2 12,2M3.66,6.5L5.11,7.94C4.39,9.17 4,10.57 4,12A8,8 0 0,0 12,20A8,8 0 0,0 20,12C20,10.57 19.61,9.17 18.88,7.94L20.34,6.5C21.42,8.12 22,10.04 22,12A10,10 0 0,1 12,22A10,10 0 0,1 2,12C2,10.04 2.58,8.12 3.66,6.5M12,6A6,6 0 0,1 18,12C18,13.59 17.37,15.12 16.24,16.24L14.83,14.83C14.08,15.58 13.06,16 12,16C10.94,16 9.92,15.58 9.17,14.83L7.76,16.24C6.63,15.12 6,13.59 6,12A6,6 0 0,1 12,6M12,8A1,1 0 0,0 11,9A1,1 0 0,0 12,10A1,1 0 0,0 13,9A1,1 0 0,0 12,8Z',
  fridge:
    'M7,2H17A2,2 0 0,1 19,4V9H5V4A2,2 0 0,1 7,2M19,19A2,2 0 0,1 17,21V22H15V21H9V22H7V21A2,2 0 0,1 5,19V10H19V19M8,5V7H10V5H8M8,12V15H10V12H8Z',
  'washing-machine':
    'M14.83,11.17C16.39,12.73 16.39,15.27 14.83,16.83C13.27,18.39 10.73,18.39 9.17,16.83L14.83,11.17M6,2H18A2,2 0 0,1 20,4V20A2,2 0 0,1 18,22H6A2,2 0 0,1 4,20V4A2,2 0 0,1 6,2M7,4A1,1 0 0,0 6,5A1,1 0 0,0 7,6A1,1 0 0,0 8,5A1,1 0 0,0 7,4M10,4A1,1 0 0,0 9,5A1,1 0 0,0 10,6A1,1 0 0,0 11,5A1,1 0 0,0 10,4M12,8A6,6 0 0,0 6,14A6,6 0 0,0 12,20A6,6 0 0,0 18,14A6,6 0 0,0 12,8Z',
  dishwasher:
    'M18,2H6A2,2 0 0,0 4,4V20A2,2 0 0,0 6,22H18A2,2 0 0,0 20,20V4A2,2 0 0,0 18,2M10,4A1,1 0 0,1 11,5A1,1 0 0,1 10,6A1,1 0 0,1 9,5A1,1 0 0,1 10,4M7,4A1,1 0 0,1 8,5A1,1 0 0,1 7,6A1,1 0 0,1 6,5A1,1 0 0,1 7,4M18,20H6V8H18V20M14.67,15.33C14.69,16.03 14.41,16.71 13.91,17.21C12.86,18.26 11.15,18.27 10.09,17.21C9.59,16.71 9.31,16.03 9.33,15.33C9.4,14.62 9.63,13.94 10,13.33C10.37,12.5 10.81,11.73 11.33,11L12,10C13.79,12.59 14.67,14.36 14.67,15.33',
  'tumble-dryer':
    'M6,2H18A2,2 0 0,1 20,4V20A2,2 0 0,1 18,22H6A2,2 0 0,1 4,20V4A2,2 0 0,1 6,2M7,4A1,1 0 0,0 6,5A1,1 0 0,0 7,6A1,1 0 0,0 8,5A1,1 0 0,0 7,4M10,4A1,1 0 0,0 9,5A1,1 0 0,0 10,6A1,1 0 0,0 11,5A1,1 0 0,0 10,4M12,8A6,6 0 0,0 6,14A6,6 0 0,0 12,20A6,6 0 0,0 18,14A6,6 0 0,0 12,8M8.11,10.5H10C9.76,11.88 10,12.67 10.58,13.29C11.68,14.36 12.16,15.71 11.89,17.5H10C10.24,16.12 10,15.33 9.42,14.71C8.32,13.64 7.85,12.29 8.11,10.5M12.11,10.5H14C13.76,11.88 14,12.67 14.58,13.29C15.68,14.36 16.16,15.71 15.89,17.5H14C14.24,16.12 14,15.33 13.42,14.71C12.32,13.64 11.85,12.29 12.11,10.5Z',
  stove:
    'M6,14H8L11,17H9L6,14M4,4H5V3A1,1 0 0,1 6,2H10A1,1 0 0,1 11,3V4H13V3A1,1 0 0,1 14,2H18A1,1 0 0,1 19,3V4H20A2,2 0 0,1 22,6V19A2,2 0 0,1 20,21V22H17V21H7V22H4V21A2,2 0 0,1 2,19V6A2,2 0 0,1 4,4M18,7A1,1 0 0,1 19,8A1,1 0 0,1 18,9A1,1 0 0,1 17,8A1,1 0 0,1 18,7M14,7A1,1 0 0,1 15,8A1,1 0 0,1 14,9A1,1 0 0,1 13,8A1,1 0 0,1 14,7M20,6H4V10H20V6M4,19H20V12H4V19M6,7A1,1 0 0,1 7,8A1,1 0 0,1 6,9A1,1 0 0,1 5,8A1,1 0 0,1 6,7M13,14H15L18,17H16L13,14Z',
  'coffee-maker':
    'M18 6V4H20V2H6C4.9 2 4 2.9 4 4V20C4 21.1 4.9 22 6 22H20V20H15.97C17.2 19.09 18 17.64 18 16V11H8V16C8 17.64 8.81 19.09 10.03 20H6V4H8V6C8 6.55 8.45 7 9 7H17C17.55 7 18 6.55 18 6M13 8C13.55 8 14 8.45 14 9S13.55 10 13 10 12 9.55 12 9 12.45 8 13 8Z',
  'printer-3d':
    'M19,6A1,1 0 0,0 20,5A1,1 0 0,0 19,4A1,1 0 0,0 18,5A1,1 0 0,0 19,6M19,2A3,3 0 0,1 22,5V11H18V7H6V11H2V5A3,3 0 0,1 5,2H19M18,18.25C18,18.63 17.79,18.96 17.47,19.13L12.57,21.82C12.4,21.94 12.21,22 12,22C11.79,22 11.59,21.94 11.43,21.82L6.53,19.13C6.21,18.96 6,18.63 6,18.25V13C6,12.62 6.21,12.29 6.53,12.12L11.43,9.68C11.59,9.56 11.79,9.5 12,9.5C12.21,9.5 12.4,9.56 12.57,9.68L17.47,12.12C17.79,12.29 18,12.62 18,13V18.25M12,11.65L9.04,13L12,14.6L14.96,13L12,11.65M8,17.66L11,19.29V16.33L8,14.71V17.66M16,17.66V14.71L13,16.33V19.29L16,17.66Z',
  lock:
    'M12,17A2,2 0 0,0 14,15C14,13.89 13.1,13 12,13A2,2 0 0,0 10,15A2,2 0 0,0 12,17M18,8A2,2 0 0,1 20,10V20A2,2 0 0,1 18,22H6A2,2 0 0,1 4,20V10C4,8.89 4.9,8 6,8H7V6A5,5 0 0,1 12,1A5,5 0 0,1 17,6V8H18M12,3A3,3 0 0,0 9,6V8H15V6A3,3 0 0,0 12,3Z',
  'lock-open':
    'M18,8A2,2 0 0,1 20,10V20A2,2 0 0,1 18,22H6C4.89,22 4,21.1 4,20V10A2,2 0 0,1 6,8H15V6A3,3 0 0,0 12,3A3,3 0 0,0 9,6H7A5,5 0 0,1 12,1A5,5 0 0,1 17,6V8H18M12,17A2,2 0 0,0 14,15A2,2 0 0,0 12,13A2,2 0 0,0 10,15A2,2 0 0,0 12,17Z',
  cctv:
    'M6.03 12.03L8.03 15.5L5.5 18.68L2 12.62L6.03 12.03M17 18V15.29C17.88 14.9 18.5 14.03 18.5 13C18.5 12.43 18.3 11.9 17.97 11.5L19.94 10.35C20.95 9.76 21.3 8.47 20.71 7.46L19.33 5.06C18.74 4.05 17.45 3.7 16.44 4.28L8.31 9C7.36 9.53 7.03 10.75 7.58 11.71L9.08 14.31C9.63 15.26 10.86 15.59 11.81 15.04L13.69 13.96C13.94 14.55 14.41 15.03 15 15.29V18C15 19.1 15.9 20 17 20H22V18H17Z',
  camera:
    'M4,4H7L9,2H15L17,4H20A2,2 0 0,1 22,6V18A2,2 0 0,1 20,20H4A2,2 0 0,1 2,18V6A2,2 0 0,1 4,4M12,7A5,5 0 0,0 7,12A5,5 0 0,0 12,17A5,5 0 0,0 17,12A5,5 0 0,0 12,7M12,9A3,3 0 0,1 15,12A3,3 0 0,1 12,15A3,3 0 0,1 9,12A3,3 0 0,1 12,9Z',
  doorbell:
    'M12 10C10.9 10 10 10.9 10 12S10.9 14 12 14 14 13.1 14 12 13.1 10 12 10M16 2H8C6.9 2 6 2.9 6 4V20C6 21.1 6.9 22 8 22H16C17.1 22 18 21.1 18 20V4C18 2.9 17.1 2 16 2M16 20H8V4H16V20Z',
  'shield-home':
    'M11,13H13V16H16V11H18L12,6L6,11H8V16H11V13M12,1L21,5V11C21,16.55 17.16,21.74 12,23C6.84,21.74 3,16.55 3,11V5L12,1Z',
  sofa:
    'M12.5 7C12.5 5.89 13.39 5 14.5 5H18C19.1 5 20 5.9 20 7V9.16C18.84 9.57 18 10.67 18 11.97V14H12.5V7M6 11.96V14H11.5V7C11.5 5.89 10.61 5 9.5 5H6C4.9 5 4 5.9 4 7V9.15C5.16 9.56 6 10.67 6 11.96M20.66 10.03C19.68 10.19 19 11.12 19 12.12V15H5V12C5 10.9 4.11 10 3 10S1 10.9 1 12V17C1 18.1 1.9 19 3 19V21H5V19H19V21H21V19C22.1 19 23 18.1 23 17V12C23 10.79 21.91 9.82 20.66 10.03Z',
  bed:
    'M19,7H11V14H3V5H1V20H3V17H21V20H23V11A4,4 0 0,0 19,7M7,13A3,3 0 0,0 10,10A3,3 0 0,0 7,7A3,3 0 0,0 4,10A3,3 0 0,0 7,13Z',
  home:
    'M10,20V14H14V20H19V12H22L12,3L2,12H5V20H10Z',
  shower:
    'M21,14V15C21,16.91 19.93,18.57 18.35,19.41L19,22H17L16.5,20C16.33,20 16.17,20 16,20H8C7.83,20 7.67,20 7.5,20L7,22H5L5.65,19.41C4.07,18.57 3,16.91 3,15V14H2V12H20V5A1,1 0 0,0 19,4C18.5,4 18.12,4.34 18,4.79C18.63,5.33 19,6.13 19,7H13A3,3 0 0,1 16,4C16.06,4 16.11,4 16.17,4C16.58,2.84 17.69,2 19,2A3,3 0 0,1 22,5V14H21V14M19,14H5V15A3,3 0 0,0 8,18H16A3,3 0 0,0 19,15V14Z',
  toilet:
    'M9,22H17V19.5C19.41,17.87 21,15.12 21,12V4A2,2 0 0,0 19,2H15C13.89,2 13,2.9 13,4V12H3C3,15.09 5,18 9,19.5V22M5.29,14H18.71C18.14,15.91 16.77,17.5 15,18.33V20H11V18.33C9,18 5.86,15.91 5.29,14M15,4H19V12H15V4M16,5V8H18V5H16Z',
  desk:
    'M3 6H21C21.55 6 22 6.45 22 7C22 7.55 21.55 8 21 8V19H19V17H15V19H13V8H5V19H3V8C2.45 8 2 7.55 2 7C2 6.45 2.45 6 3 6M16 10.5V11H18V10.5C18 10.22 17.78 10 17.5 10H16.5C16.22 10 16 10.22 16 10.5M16 14.5V15H18V14.5C18 14.22 17.78 14 17.5 14H16.5C16.22 14 16 14.22 16 14.5Z',
  stairs:
    'M15,5V9H11V13H7V17H3V20H10V16H14V12H18V8H22V5H15Z',
  fan:
    'M12,11A1,1 0 0,0 11,12A1,1 0 0,0 12,13A1,1 0 0,0 13,12A1,1 0 0,0 12,11M12.5,2C17,2 17.11,5.57 14.75,6.75C13.76,7.24 13.32,8.29 13.13,9.22C13.61,9.42 14.03,9.73 14.35,10.13C18.05,8.13 22.03,8.92 22.03,12.5C22.03,17 18.46,17.1 17.28,14.73C16.78,13.74 15.72,13.3 14.79,13.11C14.59,13.59 14.28,14 13.88,14.34C15.87,18.03 15.08,22 11.5,22C7,22 6.91,18.42 9.27,17.24C10.25,16.75 10.69,15.71 10.89,14.79C10.4,14.59 9.97,14.27 9.65,13.87C5.96,15.85 2,15.07 2,11.5C2,7 5.56,6.89 6.74,9.26C7.24,10.25 8.29,10.68 9.22,10.87C9.41,10.39 9.73,9.97 10.14,9.65C8.15,5.96 8.94,2 12.5,2Z',
  radiator:
    'M7.95,3L6.53,5.19L7.95,7.4H7.94L5.95,10.5L4.22,9.6L5.64,7.39L4.22,5.19L6.22,2.09L7.95,3M13.95,2.89L12.53,5.1L13.95,7.3L13.94,7.31L11.95,10.4L10.22,9.5L11.64,7.3L10.22,5.1L12.22,2L13.95,2.89M20,2.89L18.56,5.1L20,7.3V7.31L18,10.4L16.25,9.5L17.67,7.3L16.25,5.1L18.25,2L20,2.89M2,22V14A2,2 0 0,1 4,12H20A2,2 0 0,1 22,14V22H20V20H4V22H2M6,14A1,1 0 0,0 5,15V17A1,1 0 0,0 6,18A1,1 0 0,0 7,17V15A1,1 0 0,0 6,14M10,14A1,1 0 0,0 9,15V17A1,1 0 0,0 10,18A1,1 0 0,0 11,17V15A1,1 0 0,0 10,14M14,14A1,1 0 0,0 13,15V17A1,1 0 0,0 14,18A1,1 0 0,0 15,17V15A1,1 0 0,0 14,14M18,14A1,1 0 0,0 17,15V17A1,1 0 0,0 18,18A1,1 0 0,0 19,17V15A1,1 0 0,0 18,14Z',
  thermostat:
    'M16.95,16.95L14.83,14.83C15.55,14.1 16,13.1 16,12C16,11.26 15.79,10.57 15.43,10L17.6,7.81C18.5,9 19,10.43 19,12C19,13.93 18.22,15.68 16.95,16.95M12,5C13.57,5 15,5.5 16.19,6.4L14,8.56C13.43,8.21 12.74,8 12,8A4,4 0 0,0 8,12C8,13.1 8.45,14.1 9.17,14.83L7.05,16.95C5.78,15.68 5,13.93 5,12A7,7 0 0,1 12,5M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12C22,6.47 17.5,2 12,2Z',
  'air-conditioner':
    'M6.59,0.66C8.93,-1.15 11.47,1.06 12.04,4.5C12.47,4.5 12.89,4.62 13.27,4.84C13.79,4.24 14.25,3.42 14.07,2.5C13.65,0.35 16.06,-1.39 18.35,1.58C20.16,3.92 17.95,6.46 14.5,7.03C14.5,7.46 14.39,7.89 14.16,8.27C14.76,8.78 15.58,9.24 16.5,9.06C18.63,8.64 20.38,11.04 17.41,13.34C15.07,15.15 12.53,12.94 11.96,9.5C11.53,9.5 11.11,9.37 10.74,9.15C10.22,9.75 9.75,10.58 9.93,11.5C10.35,13.64 7.94,15.39 5.65,12.42C3.83,10.07 6.05,7.53 9.5,6.97C9.5,6.54 9.63,6.12 9.85,5.74C9.25,5.23 8.43,4.76 7.5,4.94C5.37,5.36 3.62,2.96 6.59,0.66M5,16H7A2,2 0 0,1 9,18V24H7V22H5V24H3V18A2,2 0 0,1 5,16M5,18V20H7V18H5M12.93,16H15L12.07,24H10L12.93,16M18,16H21V18H18V22H21V24H18A2,2 0 0,1 16,22V18A2,2 0 0,1 18,16Z',
  'weather-sunny':
    'M12,7A5,5 0 0,1 17,12A5,5 0 0,1 12,17A5,5 0 0,1 7,12A5,5 0 0,1 12,7M12,9A3,3 0 0,0 9,12A3,3 0 0,0 12,15A3,3 0 0,0 15,12A3,3 0 0,0 12,9M12,2L14.39,5.42C13.65,5.15 12.84,5 12,5C11.16,5 10.35,5.15 9.61,5.42L12,2M3.34,7L7.5,6.65C6.9,7.16 6.36,7.78 5.94,8.5C5.5,9.24 5.25,10 5.11,10.79L3.34,7M3.36,17L5.12,13.23C5.26,14 5.53,14.78 5.95,15.5C6.37,16.24 6.91,16.86 7.5,17.37L3.36,17M20.65,7L18.88,10.79C18.74,10 18.47,9.23 18.05,8.5C17.63,7.78 17.1,7.15 16.5,6.64L20.65,7M20.64,17L16.5,17.36C17.09,16.85 17.62,16.22 18.04,15.5C18.46,14.77 18.73,14 18.87,13.21L20.64,17M12,22L9.59,18.56C10.33,18.83 11.14,19 12,19C12.82,19 13.63,18.83 14.37,18.56L12,22Z',
  'solar-power':
    'M11.45,2V5.55L15,3.77L11.45,2M10.45,8L8,10.46L11.75,11.71L10.45,8M2,11.45L3.77,15L5.55,11.45H2M10,2H2V10C2.57,10.17 3.17,10.25 3.77,10.25C7.35,10.26 10.26,7.35 10.27,3.75C10.26,3.16 10.17,2.57 10,2M17,22V16H14L19,7V13H22L17,22Z',
  car:
    'M5,11L6.5,6.5H17.5L19,11M17.5,16A1.5,1.5 0 0,1 16,14.5A1.5,1.5 0 0,1 17.5,13A1.5,1.5 0 0,1 19,14.5A1.5,1.5 0 0,1 17.5,16M6.5,16A1.5,1.5 0 0,1 5,14.5A1.5,1.5 0 0,1 6.5,13A1.5,1.5 0 0,1 8,14.5A1.5,1.5 0 0,1 6.5,16M18.92,6C18.72,5.42 18.16,5 17.5,5H6.5C5.84,5 5.28,5.42 5.08,6L3,12V20A1,1 0 0,0 4,21H5A1,1 0 0,0 6,20V19H18V20A1,1 0 0,0 19,21H20A1,1 0 0,0 21,20V12L18.92,6Z',
  'ev-station':
    'M19.77,7.23L19.78,7.22L16.06,3.5L15,4.56L17.11,6.67C16.17,7.03 15.5,7.93 15.5,9A2.5,2.5 0 0,0 18,11.5C18.36,11.5 18.69,11.42 19,11.29V18.5A1,1 0 0,1 18,19.5A1,1 0 0,1 17,18.5V14A2,2 0 0,0 15,12H14V5A2,2 0 0,0 12,3H6A2,2 0 0,0 4,5V21H14V13.5H15.5V18.5A2.5,2.5 0 0,0 18,21A2.5,2.5 0 0,0 20.5,18.5V9C20.5,8.31 20.22,7.68 19.77,7.23M18,10A1,1 0 0,1 17,9A1,1 0 0,1 18,8A1,1 0 0,1 19,9A1,1 0 0,1 18,10M8,18V13.5H6L10,6V11H12L8,18Z',
  pool:
    'M2,15C3.67,14.25 5.33,13.5 7,13.17V5A3,3 0 0,1 10,2C11.31,2 12.42,2.83 12.83,4H10A1,1 0 0,0 9,5V6H14V5A3,3 0 0,1 17,2C18.31,2 19.42,2.83 19.83,4H17A1,1 0 0,0 16,5V14.94C18,14.62 20,13 22,13V15C19.78,15 17.56,17 15.33,17C13.11,17 10.89,15 8.67,15C6.44,15 4.22,16 2,17V15M14,8H9V10H14V8M14,12H9V13C10.67,13.16 12.33,14.31 14,14.79V12M2,19C4.22,18 6.44,17 8.67,17C10.89,17 13.11,19 15.33,19C17.56,19 19.78,17 22,17V19C19.78,19 17.56,21 15.33,21C13.11,21 10.89,19 8.67,19C6.44,19 4.22,20 2,21V19Z',
  grill:
    'M8.06,2C7.88,3.17 8.17,4.16 8.95,4.97C9.45,5.47 9.61,6.14 9.42,7H10.41C10.53,6.45 10.55,6 10.45,5.55C10.36,5.13 10.05,4.63 9.5,4.03C9.05,3.47 8.89,2.8 9.05,2H8.06M10.55,2C10.36,3.17 10.66,4.16 11.44,4.97C11.94,5.47 12.09,6.14 11.91,7H12.89C13,6.45 13.03,6 12.94,5.55C12.84,5.13 12.53,4.63 12,4.03C11.53,3.47 11.38,2.8 11.53,2H10.55M13.08,2C12.89,3.17 13.19,4.16 13.97,4.97C14.47,5.47 14.61,6.14 14.39,7H15.42C15.55,6.45 15.56,6 15.47,5.55C15.38,5.13 15.06,4.63 14.53,4.03C14.06,3.47 13.91,2.8 14.06,2H13.08M5,8C5,9.42 5.39,10.7 6.14,11.84C6.87,12.96 7.91,13.85 9.14,14.39L5.16,20.44C5.06,20.56 5,20.75 5,21C5,21.41 5.16,21.69 5.44,21.84C5.56,21.94 5.75,22 6,22C6.41,22 6.69,21.84 6.84,21.56L7.83,19.97H14.2C14.41,20.55 14.79,21.05 15.28,21.42C15.78,21.8 16.36,22 17,22C17.83,22 18.53,21.69 19.13,21.09C19.72,20.5 20,19.8 20,19C20,18.17 19.72,17.47 19.13,16.88C18.53,16.28 17.83,16 17,16C16.36,16 15.78,16.17 15.28,16.55C14.78,16.92 14.42,17.41 14.2,18H9.14L11.11,14.95C11.27,15 11.56,15 12,15C12.44,15 12.73,15 12.89,14.95L13.88,16.5C14.29,15.96 14.84,15.54 15.47,15.28L14.91,14.39C16.03,13.89 17,13 17.79,11.77C18.59,10.5 19,9.27 19,8H5M17,18C17.3,18 17.53,18.09 17.72,18.28C17.91,18.47 18,18.72 18,19C18,19.27 17.91,19.5 17.72,19.71C17.54,19.91 17.28,20 17,20C16.74,20 16.5,19.91 16.29,19.71C16.09,19.5 16,19.26 16,19C16,18.7 16.09,18.47 16.29,18.28C16.5,18.09 16.73,18 17,18Z',
  tree:
    'M11,21V16.74C10.53,16.91 10.03,17 9.5,17C7,17 5,15 5,12.5C5,11.23 5.5,10.09 6.36,9.27C6.13,8.73 6,8.13 6,7.5C6,5 8,3 10.5,3C12.06,3 13.44,3.8 14.25,5C14.33,5 14.41,5 14.5,5A5.5,5.5 0 0,1 20,10.5A5.5,5.5 0 0,1 14.5,16C14,16 13.5,15.93 13,15.79V21H11Z',
  star:
    'M12,17.27L18.18,21L16.54,13.97L22,9.24L14.81,8.62L12,2L9.19,8.62L2,9.24L7.45,13.97L5.82,21L12,17.27Z',
  heart:
    'M12,21.35L10.55,20.03C5.4,15.36 2,12.27 2,8.5C2,5.41 4.42,3 7.5,3C9.24,3 10.91,3.81 12,5.08C13.09,3.81 14.76,3 16.5,3C19.58,3 22,5.41 22,8.5C22,12.27 18.6,15.36 13.45,20.03L12,21.35Z',
};

// ═════════════════════════════════════════════════════════════════════════
// 8. Eigene Erweiterungen (Punkt 784)
// ═════════════════════════════════════════════════════════════════════════

/**
 * Die eigenen Dateien neben dieser, die die Brücke nachlädt - eine FESTE
 * Liste, nie aus Daten, Adressen oder dem Plan zusammengesetzt: Jeder Eintrag
 * ist ein Name mit seinem eigenen, ausgeschriebenen Ladeaufruf. Dieselben
 * Namen stehen im Hub (`EIGENE_SKRIPTE` in api/routes/haus3d.py, je eine
 * Einzelroute ohne Pfadparameter) und werden von hub/tests/ gegeneinander
 * gehalten; wer eine Datei zufügt, trägt sie an beiden Stellen ein, und ein
 * Test wird rot, wenn nur eine Stelle davon weiss. Dazu NIE etwas aus
 * neonplan/ - dort liegt fremder Code, den nur das Auffrischen ändert.
 *
 * `buehne.js` ist das tragende Gerüst (Schleife, Sichtbarkeit, Takt, Dock,
 * Aufräumen); die Funktionen kommen als weitere Dateien in diese Liste und
 * hängen sich dort an.
 */
const ERWEITERUNGEN = Object.freeze([
  ['buehne.js', () => import('./buehne.js')],
  ['wetter.js', () => import('./wetter.js')],
  ['kamera.js', () => import('./kamera.js')],
  ['bildschirm.js', () => import('./bildschirm.js')],
  ['durchsage.js', () => import('./durchsage.js')],
  ['klang.js', () => import('./klang.js')],
]);

const erweiterungen = new Map();
// Was die Erweiterungen wissen müssen, wenn sie erst nach einem Abriss laden:
// 'laeuft', 'ruht' (Pause, Bremse) oder 'ende' (abgemeldet, kein Zutritt).
let erweiterungenStand = 'laeuft';

// Ein Pfad relativ zu /api/haus3d/: Buchstaben, Ziffern und ein paar Zeichen,
// nie ein Schema, nie `..`, nie doppelte Schrägstriche (beides prüft
// `erweiterungPfadGueltig`). Nach dem Fragezeichen dürfen Werte stehen - aber
// kein Zugang. Die Zeichen `! ' ( ) * ~` stehen im Abfrageteil, weil
// `encodeURIComponent` sie unkodiert lässt: Eine Suche nach «Radio (Zürich)»
// oder «It's» ist sonst eine korrekt kodierte Adresse, die der Riegel
// abweist. Der Zugangsriegel (`ERWEITERUNG_ZUGANG`) gilt unverändert.
const ERWEITERUNG_PFAD = /^[a-z0-9][a-z0-9_.\/-]{0,120}(\?[a-z0-9_.,=&%!'()*~-]{0,300})?$/i;
// Ein Schlüssel `token`, `…token` oder `zugang` im Abfrageteil - mit und ohne
// Gleichheitszeichen (`?token` allein heisst für manche Server dasselbe).
const ERWEITERUNG_ZUGANG = /(^|[?&])(\w*token|zugang)(=|&|$)/i;

/**
 * Darf eine Erweiterung diesen Pfad anfragen? (rein, testbar)
 *
 * Der Abfrageteil wird vor der Prüfung dekodiert, auch mehrfach: `%74oken=x`
 * ist `token=x`, und `%2574oken` wird es nach einer zweiten Runde. Geprüft wird
 * vor der ersten und nach jeder Runde. Dekodiert wird Paar für Paar (`%41`),
 * nicht mit `decodeURIComponent`: Ein Wert wie `50%25` («50 %» korrekt
 * kodiert) wird nach der ersten Runde zu `50%`, und ein einzelnes Prozentzeichen
 * ohne Ziffernpaar ist dann Text und kein Fehler - die Funktion warf dort und
 * wies jede Suche mit einem Prozentzeichen ab. Roh dagegen muss jedes `%` ein
 * Paar einleiten (`%zz` und ein nacktes `100%` sind keine gültige Adresse;
 * Freitext gehört kodiert oder in den Körper), und was nach vier Runden noch
 * immer Paare enthält, weist der Pfad ab. Ohne das hielte der Riegel nur für
 * Klarschrift: Der Hub antwortete auf einen Zugang in der Adresse zwar mit 401,
 * aber die Brücke liest ein 401 als «Zutritt nachsehen», und wiederholte
 * zählen gegen die Bremse.
 */
function erweiterungPfadGueltig(pfad) {
  if (typeof pfad !== 'string' || !ERWEITERUNG_PFAD.test(pfad)) return false;
  if (pfad.includes('..') || pfad.includes('//')) return false;
  const frage = pfad.indexOf('?');
  if (frage < 0) return true;
  let abfrage = pfad.slice(frage);
  if (abfrage.replace(/%[0-9a-f]{2}/gi, '').includes('%')) return false;
  for (let runde = 0; ; runde += 1) {
    if (ERWEITERUNG_ZUGANG.test(abfrage)) return false;
    const weiter = abfrage.replace(/%([0-9a-f]{2})/gi, (_paar, ziffern) => String.fromCharCode(parseInt(ziffern, 16)));
    if (weiter === abfrage) return true;
    if (runde >= 4) return false;
    abfrage = weiter;
  }
}

/**
 * Eine Anfrage einer Erweiterung an den Hub - der EINZIGE Weg: kein eigenes
 * `fetch`, kein anderes Ziel als /api/haus3d/, der Zugang im Kopf und nie in
 * der Adresse, mit Frist bis zum letzten Byte. Wirft bei einem Pfad, der nicht
 * passt, und wie `anfrage` bei Netzfehler und Fristablauf.
 *
 * Absagen wertet die Brücke hausweit aus (wie bei `callService`): 401 und 403
 * lassen sie nachsehen, ob der Zugang noch gilt, 429 setzt die Bremse. Darum
 * dürfen die Routen der Erweiterungen einen Anwendungsfehler NIE so
 * beantworten (404, 409 oder 422 - hub/tests/test_haus3d_erweiterungen.py
 * prüft es an jeder Route): Ein «zu schnell getippt» als 429 legte sonst das
 * ganze Haus unter eine Tafel.
 */
async function erweiterungAnfragen(pfad, wahl = {}) {
  if (!erweiterungPfadGueltig(pfad)) {
    throw new TypeError('Dieser Pfad gehört nicht zu den Anfragen einer Erweiterung.');
  }
  const adresse = new URL(pfad, API);
  if (adresse.origin !== API.origin || !adresse.pathname.startsWith(API.pathname)) {
    throw new TypeError('Dieser Pfad liegt nicht unter /api/haus3d/.');
  }
  const frist = Math.min(Math.max(Number(wahl.frist) || WARTEN_STAND, 1000), WARTEN_RUF);
  const antwort = await anfrage(adresse, { inhalt: wahl.inhalt, frist, alsBlob: wahl.alsBlob === true });
  if (antwort.status === 401 || antwort.status === 403 || antwort.status === 429) {
    absageBeimAufruf(antwort.status, await absageVon(antwort));
  }
  return antwort;
}

/**
 * Ob diese Seite auf einem Wandgerät läuft (die App hat es so eingestellt). Nur
 * ein Ja oder Nein: Die Erweiterung wählt danach ihre Voreinstellung - sparsamer
 * Regen auf dem Wandtablet - und sieht von der Anmeldung nichts.
 */
function istWandgeraet() {
  return zugang !== null && zugang !== undefined && zugang.panel === true;
}

/**
 * Wer ein Gerät selbst zeigt, trägt sich hier ein (`beiMehrInfo`): Fragt die
 * Oberfläche nach «mehr zu diesem Gerät» (`hass-more-info`), ruft die Brücke
 * zuerst diese Haken mit der Kennung. Antwortet einer mit `true`, hat er es
 * übernommen, und die Brücke schreibt nichts. Zurück kommt eine Funktion, die
 * den Haken wieder austrägt. Der Haken sieht nur die Kennung - nie den Zustand.
 */
const mehrInfoHaken = new Set();
function beiMehrInfo(haken) {
  if (typeof haken !== 'function') return () => {};
  mehrInfoHaken.add(haken);
  return () => {
    mehrInfoHaken.delete(haken);
  };
}

// Alles, was die Brücke einer Erweiterung gibt - und nichts darüber hinaus.
const WERKZEUG = Object.freeze({
  anfrage: erweiterungAnfragen,
  melden,
  wandgeraet: istWandgeraet,
  panel: () => (panel && panel.isConnected ? panel : null),
  beiMehrInfo,
});

/**
 * Ruft eine Funktion mit diesem Namen an jeder geladenen Erweiterung, die sie
 * hat (`ruhen`, `ende`, `weiter`). Ein Fehler in einer Erweiterung hält die
 * Brücke nie auf - und nie die übrigen.
 */
function erweiterungenRufen(art, ...argumente) {
  if (art === 'ende') erweiterungenStand = 'ende';
  else if (art === 'ruhen' && erweiterungenStand !== 'ende') erweiterungenStand = 'ruht';
  else if (art === 'weiter' && erweiterungenStand === 'ruht') erweiterungenStand = 'laeuft';
  for (const modul of erweiterungen.values()) {
    if (typeof modul[art] !== 'function') continue;
    try {
      modul[art](...argumente);
    } catch {
      // Siehe oben.
    }
  }
}

async function erweiterungenLaden() {
  for (const [name, laden] of ERWEITERUNGEN) {
    if (erweiterungenStand === 'ende' || erweiterungen.has(name)) continue;
    try {
      const modul = await laden();
      erweiterungen.set(name, modul);
      if (typeof modul.start === 'function') modul.start(WERKZEUG);
      // Der Zugang kann zwischen Laden und Start pausiert haben.
      if (erweiterungenStand === 'ruht' && typeof modul.ruhen === 'function') modul.ruhen('pause');
      else if (erweiterungenStand === 'ende' && typeof modul.ende === 'function') modul.ende('abgemeldet');
    } catch {
      // Eine Datei, die nicht lädt oder beim Start scheitert: Das Haus läuft ohne sie.
      erweiterungen.delete(name);
    }
  }
}

// ═════════════════════════════════════════════════════════════════════════
// Los
// ═════════════════════════════════════════════════════════════════════════

function start() {
  zugang = zugangFinden();

  // Die beiden Elemente müssen stehen, BEVOR das Bündel lädt: Was die
  // Oberfläche zeichnet, bevor es sie gibt, bliebe sonst erst einmal leer.
  customElements.define('ha-menu-button', MenueKnopf);
  customElements.define('ha-icon', HausSymbol);

  // Alle Ereignisse der Oberfläche steigen bis zum Fenster auf.
  window.addEventListener('hass-more-info', mehrZeigen);
  // In der Telefonansicht und im aufgeräumten Betrachten gibt es keinen
  // Menüknopf - der Eintrag «Home Assistant» unter «Mehr» ist dort der
  // einzige Rückweg, und er schickt dieses Ereignis.
  window.addEventListener('hass-toggle-menu', zurueck);
  // So meldet die Oberfläche unter anderem ein abgelehntes Speichern.
  window.addEventListener('hass-notification', (ereignis) => {
    melden(ereignis.detail && ereignis.detail.message, 'fehler');
  });
  window.addEventListener('location-changed', ortGewechselt);
  // Ein Link mit Zugang, der in den schon offenen Reiter kommt.
  window.addEventListener('hashchange', nachHashwechsel);

  document.addEventListener('click', verweisFangen, true);
  document.addEventListener('auxclick', verweisFangen, true);
  // Ein einziger Verweis der Oberfläche geht nicht über einen Anker,
  // sondern über window.open - derselbe Riegel davor.
  window.open = (adresse, ...rest) => {
    const ziel = adresse ? fremdesZiel(adresse, location.href) : null;
    if (!ziel) return fensterOeffnen(adresse, ...rest);
    nachFragen(ziel);
    return null;
  };

  // Ein Tablet, das aufwacht, oder WLAN, das zurückkommt: nicht die
  // laufende Pause absitzen, sondern gleich nachsehen.
  // Nur dort, wo bloss die Leitung fehlt - eine Frist des Hubs (Zeitfenster,
  // Bremse) wird abgewartet und nicht bei jedem Aufwachen neu geprüft.
  const wach = () => {
    // Nur wenn sichtbar: Beim Verlassen kommt nach `pagehide` noch ein
    // `visibilitychange` auf «hidden» - das darf das Haus nicht zurückholen.
    if (document.visibilityState !== 'visible') return;
    // Auch das Haus zurückholen, wenn `beimVerlassen` es herausgenommen hat
    // und die Seite weiterlebt: Dann kommt `pageshow` vielleicht nie.
    if (hausZurueck() || (!ende && ungeduldig)) sofortVerbinden();
  };
  document.addEventListener('visibilitychange', wach);
  window.addEventListener('online', wach);
  // Verlässt jemand die Seite, die Leitung sauber schliessen und sichern, was
  // die Oberfläche noch hält; holt der Browser sie aus seinem Zwischenspeicher
  // zurück (Wischen «zurück» am iPad), ist sie ohne Leitung wieder da - also
  // neu verbinden.
  window.addEventListener('pagehide', beimVerlassen);
  window.addEventListener('pageshow', (ereignis) => {
    if (!ereignis.persisted) return;
    hausZurueck();
    sofortVerbinden();
  });
  setInterval(herzschlag, PING_ALLE);

  fensterStillen();
  buendelLaden();
  verbinden();
}

start();
