import { SECTION_LABEL, bereichTon } from './bereiche';
import { gruppiere, passt } from './einstellungsgruppen';
import {
  HAUS_PFAD,
  HAUS_STAND,
  HAUS_START_AUSGEBLENDET,
  HAUS_UEBERGABE,
  type HausCode,
  type HausLeitung,
  RAHMEN_MINDESTENS,
  RAHMEN_RAND_UNTEN,
  drossel,
  gleicheHerkunft,
  hausAdresse,
  hausAusweg,
  hausBereit,
  hausFragen,
  hausGibtEs,
  hausHeimat,
  hausImRahmen,
  hausBesucht,
  hausCodeErneuernNach,
  hausCodeHolen,
  hausCodeTaugt,
  hausOrt,
  hausRahmenAdresse,
  hausStartAngebot,
  hausVorbereiten,
  innersterFokus,
  panelHeimkehrWort,
  rahmenBleibt,
  rahmenFrei,
  rahmenHoehe,
  rahmenWarteSatz,
} from './haus3d';
import { RUECKKEHR_NACH, darfZurueck, rueckkehrWechsel } from './rueckkehr';
import { seitenSuchen } from './seitensuche';
import { FRIST_MINUTEN, aufmachen } from './wiederaufnahme';
import { zugangAusFragment } from './zugangslink';

describe('wo das 3D-Haus steht (Punkt 782)', () => {
  it('ist ein Reiter, wo die senkrechte Leiste steht', () => {
    expect(hausOrt({ gast: false, kindPanel: false, leiste: true })).toBe('reiter');
  });

  it('ist auf dem Telefon ein Punkt in den Einstellungen - die untere Leiste ist voll', () => {
    expect(hausOrt({ gast: false, kindPanel: false, leiste: false })).toBe('punkt');
  });

  it('gibt es für Gäste nirgends, auch nicht in den Einstellungen', () => {
    // Der Hub lehnt Gäste mit 403 ab - ein Punkt, hinter dem nur die
    // Absage steht, wäre ein Knopf für nichts.
    expect(hausOrt({ gast: true, kindPanel: false, leiste: true })).toBeNull();
    expect(hausOrt({ gast: true, kindPanel: false, leiste: false })).toBeNull();
  });

  it('gibt es im Kindermodus nirgends', () => {
    // Das Tablet im Kinderzimmer zeigt die Kinderseite. Über die
    // Einstellungen käme es sonst doch wieder ins ganze Haus.
    expect(hausOrt({ gast: false, kindPanel: true, leiste: true })).toBeNull();
    expect(hausOrt({ gast: false, kindPanel: true, leiste: false })).toBeNull();
  });

  it('hat einen Namen und eine Farbe wie jeder andere Bereich', () => {
    expect(SECTION_LABEL.haus3d).toBe('3D-Haus');
    expect(bereichTon('haus3d')).not.toBeNull();
  });

  it('steht in den Einstellungen in einer Gruppe, nicht unter «Weitere»', () => {
    // CLAUDE.md: Ein Punkt ohne Gruppe landet auf dem Telefon unter
    // «Weitere» - und genau auf dem Telefon ist dieser Punkt der einzige
    // Weg ins 3D-Haus.
    const gruppen = gruppiere([{ key: 'haus3d', label: '3D-Haus', detail: '' }]);
    expect(gruppen).toHaveLength(1);
    expect(gruppen[0].key).toBe('bedienen');
  });

  it('lässt sich in den Einstellungen unter den naheliegenden Wörtern finden', () => {
    const punkt = { key: 'haus3d', label: '3D-Haus', detail: 'Das Haus als Modell' };
    expect(passt(punkt, '3d')).toBe(true);
    expect(passt(punkt, 'grundriss')).toBe(true);
    expect(passt(punkt, 'zeichnen')).toBe(true);
    expect(passt(punkt, 'neonplan')).toBe(true);
  });
});

describe('wer im 3D-Haus steht, das es für ihn nicht gibt (Punkt 782)', () => {
  it('schickt einen Gast auf die Startseite, statt ihn vor der Absage des Hubs stehen zu lassen', () => {
    // Der Fall aus der Probe: Der Besitzer war im 3D-Haus, danach meldet
    // sich am selben Gerät ein Gast an - und «da weitermachen, wo man
    // war» öffnet wieder das 3D-Haus.
    const ort = hausOrt({ gast: true, kindPanel: false, leiste: true });
    expect(hausAusweg('haus3d', ort, false)).toBe('start');
  });

  it('schickt das Tablet im Kindermodus zur Familie - die Startseite gibt es dort nicht', () => {
    const ort = hausOrt({ gast: false, kindPanel: true, leiste: true });
    expect(hausAusweg('haus3d', ort, true)).toBe('family');
  });

  it('lässt stehen, wer das Haus als Reiter hat', () => {
    expect(hausAusweg('haus3d', 'reiter', false)).toBeNull();
  });

  it('lässt auch auf dem Telefon stehen, wo das Haus ein Punkt in den Einstellungen ist', () => {
    // Dort steht `haus3d` unter den ausgeblendeten Reitern - und ist
    // trotzdem der Bildschirm, den der Punkt öffnet.
    expect(hausAusweg('haus3d', 'punkt', false)).toBeNull();
  });

  it('rührt keinen anderen Abschnitt an, auch nicht für einen Gast', () => {
    expect(hausAusweg('start', null, false)).toBeNull();
    expect(hausAusweg('settings', null, false)).toBeNull();
    expect(hausAusweg('family', null, true)).toBeNull();
  });
});

describe('«3D-Haus anzeigen» - wer das Haus für sich ausblendet (Punkt 782)', () => {
  it('nimmt den Reiter weg, wo die Leiste steht', () => {
    expect(hausOrt({ gast: false, kindPanel: false, leiste: true, ausgeblendet: true })).toBeNull();
  });

  it('nimmt auch am Telefon den Punkt unter «Haus bedienen» weg', () => {
    // Dort ist das Haus kein Reiter, sondern ein Punkt in den
    // Einstellungen - ausgeblendet heisst auch dort: weg.
    expect(hausOrt({ gast: false, kindPanel: false, leiste: false, ausgeblendet: true })).toBeNull();
  });

  it('lässt alles, wie es war, solange niemand den Schalter anfasst', () => {
    // Die Vorgabe ist sichtbar: Fehlt der Wert beim Hub, oder steht er
    // ausdrücklich auf «nicht ausgeblendet», ist das Haus da.
    expect(hausOrt({ gast: false, kindPanel: false, leiste: true })).toBe('reiter');
    expect(hausOrt({ gast: false, kindPanel: false, leiste: true, ausgeblendet: false })).toBe('reiter');
    expect(hausOrt({ gast: false, kindPanel: false, leiste: false, ausgeblendet: false })).toBe('punkt');
  });

  it('schickt auf die Startseite, wer gerade im Haus steht', () => {
    // Am zweiten Gerät derselben Person: Dort steht sie vielleicht noch
    // im Haus, wenn die Einstellung vom Hub kommt.
    const ort = hausOrt({ gast: false, kindPanel: false, leiste: true, ausgeblendet: true });
    expect(hausAusweg('haus3d', ort, false)).toBe('start');
  });

  it('bietet den Schalter weiter an, auch wenn das Haus ausgeblendet ist - sonst käme es nie zurück', () => {
    // Der Schalter hängt daran, ob es das Haus für die Person GIBT, nicht
    // daran, ob sie es gerade sieht.
    expect(hausGibtEs({ gast: false, kindPanel: false })).toBe(true);
  });

  it('bietet den Schalter nicht an, wo es das Haus ohnehin nicht gibt', () => {
    expect(hausGibtEs({ gast: true, kindPanel: false })).toBe(false);
    expect(hausGibtEs({ gast: false, kindPanel: true })).toBe(false);
  });

  it('bleibt in den Einstellungen unter «3D» und «3D-Haus» auffindbar, wenn der Punkt selbst weg ist', () => {
    // Wer das Haus ausgeblendet hat, sucht den Schalter, der es
    // zurückholt - und der steht im Konto.
    const konto = { key: 'account', label: 'Konto', detail: 'Profil, Passwort, Ansicht' };
    expect(passt(konto, '3D')).toBe(true);
    expect(passt(konto, '3D-Haus')).toBe(true);
    expect(passt(konto, '3d haus')).toBe(true);
    expect(passt(konto, 'reiter')).toBe(true);
    // Und in der Suche über das ganze Haus ebenso.
    expect(seitenSuchen('3d').map((treffer) => treffer.section)).toContain('account');
    expect(seitenSuchen('3d-haus').map((treffer) => treffer.section)).toContain('account');
  });
});

describe('wo das 3D-Haus in der App selbst steht (Punkt 782)', () => {
  const HUB = 'http://hub.local:8123';

  it('steht im Browser im Rahmen, wenn die Seite vom Hub kommt', () => {
    expect(hausImRahmen('web', HUB, HUB)).toBe(true);
  });

  it('steht auf iPhone und iPad nie in der App - dort öffnet die Karte den Browser', () => {
    expect(hausImRahmen('ios', HUB, HUB)).toBe(false);
    expect(hausImRahmen('ios', HUB, null)).toBe(false);
    expect(hausImRahmen('android', HUB, HUB)).toBe(false);
  });

  it('steht auch im Browser nicht im Rahmen, wenn die Seite von woanders kommt', () => {
    // Entwicklungsserver, oder eine zweite Adresse für denselben Hub:
    // Dort steht ebenfalls nur eine Karte mit einem Knopf.
    expect(hausImRahmen('web', HUB, 'http://localhost:8081')).toBe(false);
    expect(hausImRahmen('web', HUB, null)).toBe(false);
  });
});

describe('«Mit dem 3D-Haus öffnen» - wo dieses Gerät daheim ist (Punkt 782)', () => {
  const reiter = hausOrt({ gast: false, kindPanel: false, leiste: true });
  const lage = { hausStart: true, imRahmen: true, ort: reiter, kindPanel: false };

  it('ist ohne den Schalter die Startseite, wie immer', () => {
    expect(hausHeimat({ ...lage, hausStart: false })).toBe('start');
  });

  it('ist mit dem Schalter das 3D-Haus', () => {
    expect(hausHeimat(lage)).toBe('haus3d');
  });

  it('ist das 3D-Haus auch im schmalen Fenster, wo es ein Punkt der Einstellungen ist', () => {
    const punkt = hausOrt({ gast: false, kindPanel: false, leiste: false });
    expect(hausHeimat({ ...lage, ort: punkt })).toBe('haus3d');
  });

  it('bleibt im Kindermodus die Familie - auch wenn der Schalter noch von früher an ist', () => {
    const ort = hausOrt({ gast: false, kindPanel: true, leiste: true });
    expect(hausHeimat({ ...lage, ort, kindPanel: true })).toBe('family');
    expect(hausHeimat({ ...lage, hausStart: false, ort, kindPanel: true })).toBe('family');
  });

  it('bleibt für einen Gast die Startseite - der Schalter gehört dem Gerät, das Haus der Person', () => {
    const ort = hausOrt({ gast: true, kindPanel: false, leiste: true });
    expect(hausHeimat({ ...lage, ort })).toBe('start');
  });

  it('bleibt auf iPhone und iPad die Startseite - ein gespeicherter Wert wirkt dort nicht', () => {
    // Die Einstellungen eines Geräts können aus einem Einladungslink
    // oder einer Sicherung stammen: Der Wert steht dann da, aber das
    // Haus steht nicht in der App.
    expect(hausHeimat({ ...lage, imRahmen: hausImRahmen('ios', 'http://hub', 'http://hub') })).toBe('start');
  });

  it('ausgeblendet schlägt «Mit dem 3D-Haus öffnen»', () => {
    const ort = hausOrt({ gast: false, kindPanel: false, leiste: true, ausgeblendet: true });
    expect(hausHeimat({ ...lage, ort })).toBe('start');
  });

  it('weicht aus dem Haus nie ins Haus aus', () => {
    // Ausweichen heisst: Das Haus gibt es für diese Person nicht. Dann
    // ist es auch an einem Gerät mit dem Schalter nicht die Heimat -
    // sonst drehte sich die App im Kreis.
    for (const kindPanel of [false, true]) {
      expect(hausAusweg('haus3d', null, kindPanel)).not.toBe('haus3d');
      expect(hausAusweg('haus3d', null, kindPanel)).toBe(
        hausHeimat({ ...lage, ort: null, kindPanel })
      );
    }
  });

  describe('beim Öffnen', () => {
    const JETZT = 1_700_000_000_000;

    it('macht im 3D-Haus auf, wenn niemand gerade woanders war', () => {
      expect(aufmachen(null, JETZT, { heimat: hausHeimat(lage) })).toBe('haus3d');
      const gestern = { section: 'light', at: JETZT - (FRIST_MINUTEN + 1) * 60_000 };
      expect(aufmachen(gestern, JETZT, { heimat: hausHeimat(lage) })).toBe('haus3d');
    });

    it('bringt zurück, wer vor wenigen Minuten woanders war - die alte Regel gewinnt', () => {
      const gerade = { section: 'automations', at: JETZT - 60_000 };
      expect(aufmachen(gerade, JETZT, { heimat: hausHeimat(lage) })).toBe('automations');
    });

    it('macht am Wandtablet immer daheim auf, also im 3D-Haus', () => {
      const gerade = { section: 'automations', at: JETZT - 60_000 };
      expect(aufmachen(gerade, JETZT, { tablet: true, heimat: hausHeimat(lage) })).toBe('haus3d');
    });

    it('macht ohne den Schalter auf der Startseite auf, wie bisher', () => {
      expect(aufmachen(null, JETZT)).toBe('start');
      expect(aufmachen(null, JETZT, { heimat: hausHeimat({ ...lage, hausStart: false }) })).toBe('start');
      const gerade = { section: 'automations', at: JETZT - 60_000 };
      expect(aufmachen(gerade, JETZT)).toBe('automations');
      expect(aufmachen(gerade, JETZT, { tablet: true })).toBe('start');
    });
  });

  describe('bei der Rückkehr des Wandpanels', () => {
    it('geht nach drei Minuten ohne Berührung ins 3D-Haus statt auf die Startseite', () => {
      expect(darfZurueck(RUECKKEHR_NACH + 1, 0, false)).toBe(true);
      expect(rueckkehrWechsel('light', hausHeimat(lage))).toBe('haus3d');
      expect(rueckkehrWechsel('start', hausHeimat(lage))).toBe('haus3d');
    });

    it('lässt den Abschnitt stehen, wenn das Panel schon im 3D-Haus steht - der Rahmen lädt nicht neu', () => {
      // Die Rückkehr schlägt alle dreissig Sekunden wieder. Jeder
      // Wechsel hängte den Rahmen aus und lüde das Haus von vorn.
      expect(rueckkehrWechsel('haus3d', hausHeimat(lage))).toBeNull();
    });

    it('geht ohne den Schalter auf die Startseite, wie bisher', () => {
      const heimat = hausHeimat({ ...lage, hausStart: false });
      expect(rueckkehrWechsel('light', heimat)).toBe('start');
      expect(rueckkehrWechsel('haus3d', heimat)).toBe('start');
      expect(rueckkehrWechsel('start', heimat)).toBeNull();
    });

    it('geht im Kindermodus weiterhin zur Familie', () => {
      const ort = hausOrt({ gast: false, kindPanel: true, leiste: true });
      const heimat = hausHeimat({ ...lage, ort, kindPanel: true });
      expect(rueckkehrWechsel('settings', heimat)).toBe('family');
      expect(rueckkehrWechsel('family', heimat)).toBeNull();
    });
  });

  describe('der Schalter in den Einstellungen', () => {
    const frage = { imRahmen: true, gast: false, kindPanel: false, ausgeblendet: false };

    it('steht zur Wahl, wo das Haus im Rahmen steht', () => {
      expect(hausStartAngebot(frage)).toBe('frei');
    });

    it('wird auf iPhone und iPad nicht angeboten', () => {
      expect(hausStartAngebot({ ...frage, imRahmen: false })).toBeNull();
    });

    it('wird Gästen und im Kindermodus nicht angeboten', () => {
      expect(hausStartAngebot({ ...frage, gast: true })).toBeNull();
      expect(hausStartAngebot({ ...frage, kindPanel: true })).toBeNull();
    });

    it('steht ausgegraut da, wenn das Haus ausgeblendet ist - und sagt, wo es wieder aufgeht', () => {
      expect(hausStartAngebot({ ...frage, ausgeblendet: true })).toBe('ausgeblendet');
      expect(HAUS_START_AUSGEBLENDET).toContain('ausgeblendet');
      expect(HAUS_START_AUSGEBLENDET).toContain('«3D-Haus anzeigen»');
      // Schweizer Schreibung, wie überall, wo der Benutzer liest.
      expect(HAUS_START_AUSGEBLENDET).not.toContain('ß');
    });

    it('wird ausgeblendet nicht angeboten, wo es ohnehin nicht stünde', () => {
      expect(hausStartAngebot({ ...frage, imRahmen: false, ausgeblendet: true })).toBeNull();
      expect(hausStartAngebot({ ...frage, gast: true, ausgeblendet: true })).toBeNull();
    });
  });

  describe('der Hinweis am Wandpanel-Modus', () => {
    it('sagt «zum 3D-Haus», wenn dieses Gerät damit öffnet und das Haus zur Wahl steht', () => {
      expect(panelHeimkehrWort(true, 'frei')).toBe('zum 3D-Haus');
    });

    it('sagt «zur Startseite», solange «Mit dem 3D-Haus öffnen» aus ist', () => {
      expect(panelHeimkehrWort(false, 'frei')).toBe('zur Startseite');
    });

    it('sagt «zur Startseite», wenn das Haus ausgeblendet ist - der Schalter gilt dann nicht', () => {
      expect(panelHeimkehrWort(true, 'ausgeblendet')).toBe('zur Startseite');
    });

    it('sagt «zur Startseite», wo das Haus nicht in der App steht oder es der Person fehlt', () => {
      expect(panelHeimkehrWort(true, null)).toBe('zur Startseite');
    });

    it('sagt dasselbe wie die Rückkehr selbst - für jede Lage', () => {
      // Der Hinweis und `hausHeimat` (das entscheidet, wohin das Panel
      // wirklich geht) dürfen nicht auseinanderlaufen: Beide Seiten
      // werden über dieselben Lagen gefragt.
      for (const hausStart of [true, false]) {
        for (const imRahmen of [true, false]) {
          for (const gast of [true, false]) {
            for (const ausgeblendet of [true, false]) {
              const lage = { imRahmen, gast, kindPanel: false, ausgeblendet };
              const ort = hausOrt({ gast, kindPanel: false, leiste: true, ausgeblendet });
              const heimat = hausHeimat({ hausStart, imRahmen, ort, kindPanel: false });
              expect(panelHeimkehrWort(hausStart, hausStartAngebot(lage))).toBe(
                heimat === 'haus3d' ? 'zum 3D-Haus' : 'zur Startseite'
              );
            }
          }
        }
      }
    });
  });
});

describe('ab wann der Rahmen um das 3D-Haus steht (Punkt 782)', () => {
  it('wartet auch mit stehender Leitung, bis die persönlichen Einstellungen da sind', () => {
    // Ein Gerät mit «Mit dem 3D-Haus öffnen» macht im Haus auf, bevor es
    // weiss, ob die Person es ausgeblendet hat. Der Rahmen lüde sonst die
    // ganze Seite für jemanden, der gleich zur Startseite wechselt.
    expect(rahmenFrei(false, 'connected', false)).toBe(false);
    expect(rahmenFrei(false, 'connected', true)).toBe(true);
  });

  it('bleibt stehen, wenn er einmal stand - auch falls die Einstellungen neu geholt werden', () => {
    expect(rahmenFrei(true, 'connected', false)).toBe(true);
    expect(rahmenFrei(true, 'disconnected', false)).toBe(true);
  });

  it('steht nicht, solange die Leitung der App noch aufgebaut wird - bis dahin gilt die Person von vorhin', () => {
    // Der Fall aus der Probe: Der Besitzer war im 3D-Haus, danach meldet
    // sich ein Gast an. Beim Start zeigt die App den Besitzer aus dem
    // Zwischenspeicher - und der Rahmen rief die Seite schon ab.
    expect(rahmenFrei(false, 'connecting')).toBe(false);
  });

  it('steht, sobald die Leitung steht', () => {
    expect(rahmenFrei(false, 'connected')).toBe(true);
  });

  it('bleibt stehen, wenn die Leitung abreisst - sonst wäre weg, was jemand gerade zeichnet', () => {
    let frei = rahmenFrei(false, 'connected');
    for (const verbindung of ['disconnected', 'connecting', 'connected'] as const) {
      frei = rahmenFrei(frei, verbindung);
      expect(frei).toBe(true);
    }
  });

  it('bleibt auch in der Pause stehen - die zeigt die Seite im Rahmen selbst', () => {
    expect(rahmenFrei(true, 'paused')).toBe(true);
  });

  it('geht weg, sobald das Gerät abgemeldet ist', () => {
    expect(rahmenFrei(true, 'signed_out')).toBe(false);
  });

  it('kommt nach dem Abmelden erst mit der nächsten stehenden Leitung wieder', () => {
    let frei = rahmenFrei(true, 'signed_out');
    frei = rahmenFrei(frei, 'connecting');
    expect(frei).toBe(false);
    frei = rahmenFrei(frei, 'connected');
    expect(frei).toBe(true);
  });

  it('kommt ohne Leitung gar nicht erst - im Rahmen stünde die Fehlerseite des Browsers', () => {
    expect(rahmenFrei(false, 'disconnected')).toBe(false);
    expect(rahmenFrei(false, 'paused')).toBe(false);
  });

  it('sagt an seiner Stelle, worauf gewartet wird - je Lage ein eigener Satz', () => {
    const lagen = ['connecting', 'disconnected', 'signed_out', 'paused'] as const;
    const saetze = lagen.map((lage) => rahmenWarteSatz(lage));
    expect(new Set(saetze).size).toBe(lagen.length);
    expect(rahmenWarteSatz('signed_out')).toContain('abgemeldet');
    expect(rahmenWarteSatz('disconnected')).toContain('Keine Verbindung');
    expect(rahmenWarteSatz('paused')).toContain('geschlossen');
    // Schweizer Schreibung, auch hier.
    for (const satz of saetze) expect(satz).not.toContain('ß');
  });
});

describe('die Adresse des 3D-Hauses', () => {
  it('führt auf die Seite des Hubs, den Einmal-Code im Fragment', () => {
    const adresse = hausAdresse({ url: 'http://192.168.1.20:8123' }, 'code-abc');
    expect(adresse.startsWith(`http://192.168.1.20:8123${HAUS_PFAD}#zugang=`)).toBe(true);
    // Was die Seite daraus liest, ist genau das, was hineinging: Adresse
    // des Hubs und Code - und kein Token.
    const fragment = adresse.slice(adresse.indexOf('#') + '#zugang='.length);
    expect(JSON.parse(decodeURIComponent(fragment))).toEqual({
      url: 'http://192.168.1.20:8123',
      code: 'code-abc',
    });
  });

  it('trägt das Token nie - der Text des Tokens kommt in der Adresse nicht vor', () => {
    // Das Token bliebe im Verlauf des Browsers stehen: Chromium schreibt
    // die Adresse beim Laden samt Fragment hinein, und `replaceState`
    // legt nur einen zweiten Eintrag daneben. Darum reist ein Code, der
    // nach dem ersten Einlösen wertlos ist. Der Typ nimmt das Token gar
    // nicht erst an; der Test hält es auch für Aufrufer fest, die mehr
    // hineinreichen, als verlangt ist (die Einstellungen der App).
    const einstellungen = { url: 'https://haus.example.ch', token: 'geheim-123', name: 'Stefan' };
    const adresse = hausAdresse(einstellungen, 'code-abc');
    expect(adresse).not.toContain('geheim-123');
    expect(decodeURIComponent(adresse)).not.toContain('geheim-123');
    expect(decodeURIComponent(adresse)).not.toContain('token');
    expect(decodeURIComponent(adresse)).not.toContain('Stefan');
  });

  it('wird von der Einladungsseite nicht als Zugang gelesen - dort gilt weiter {url, token}', () => {
    // `zugangAusFragment` gehört App.tsx und dem Link der Einladung: Wer
    // dort einen Code läse, bekäme eine App, die mit einem Code als Token
    // beim Hub anklopft.
    const adresse = hausAdresse({ url: 'http://192.168.1.20:8123' }, 'code-abc');
    expect(zugangAusFragment(adresse.slice(adresse.indexOf('#')))).toBeNull();
  });

  it('trägt den Code nie in der Abfrage', () => {
    // `?code=` stünde in der Anfrage und damit im Protokoll des Hubs und
    // jedes Proxys dazwischen; das Fragment verlässt den Browser nicht.
    const adresse = hausAdresse({ url: 'https://haus.example.ch' }, 'code-abc');
    const [vorFragment] = adresse.split('#');
    expect(vorFragment).toBe('https://haus.example.ch/haus3d/');
    expect(vorFragment).not.toContain('?');
    expect(vorFragment).not.toContain('code-abc');
  });

  it('verdoppelt den Schrägstrich nicht, wenn die Adresse schon einen trägt', () => {
    expect(hausAdresse({ url: 'http://hub.local:8123/' }, null)).toBe(
      'http://hub.local:8123/haus3d/'
    );
  });

  it('kommt ohne Code ohne Fragment aus', () => {
    // Ein Hub ohne Benutzer lässt jeden herein: kein Token, also auch kein
    // Code. Ein Fragment mit leerem Code verwürfe die Seite ohnehin.
    expect(hausAdresse({ url: 'http://hub.local:8123' }, null)).toBe(
      'http://hub.local:8123/haus3d/'
    );
    expect(hausAdresse({ url: 'http://hub.local:8123' }, '')).not.toContain('#');
    expect(hausAdresse({ url: 'http://hub.local:8123' }, '   ')).not.toContain('#');
  });

  it('überlebt Sonderzeichen im Code unverändert (so wie der Hub sie ausstellt: URL-sicher)', () => {
    // `secrets.token_urlsafe` schreibt Buchstaben, Ziffern, «-» und «_».
    const code = 'Ab3-_xYz0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ_-q';
    const adresse = hausAdresse({ url: 'http://hub.local:8123' }, code);
    const fragment = adresse.slice(adresse.indexOf('#') + '#zugang='.length);
    expect(JSON.parse(decodeURIComponent(fragment)).code).toBe(code);
  });
});

describe('die Adresse des Rahmens', () => {
  it('lädt das Haus unter dem Pfad der Hub-Adresse und nicht an der Wurzel', () => {
    // Der Hub hinter einem Umlenker unter /hub, dieselbe Herkunft wie die
    // Web-Fassung: Das Haus liegt unter /hub/haus3d/. Der Rahmen lud
    // /haus3d/ - eine Adresse, hinter der der Hub gar nicht steht.
    expect(hausRahmenAdresse('http://192.168.1.10:8123/hub')).toBe('/hub/haus3d/');
    expect(hausRahmenAdresse('http://192.168.1.10:8123/hub/')).toBe('/hub/haus3d/');
    expect(hausRahmenAdresse('http://192.168.1.10:8123/a/b//')).toBe('/a/b/haus3d/');
  });

  it('ist ohne Pfad in der Hub-Adresse die Wurzel, wie bisher', () => {
    expect(hausRahmenAdresse('http://192.168.1.10:8123')).toBe(HAUS_PFAD);
    expect(hausRahmenAdresse('http://192.168.1.10:8123/')).toBe(HAUS_PFAD);
    expect(hausRahmenAdresse('  https://haus.example.ch  ')).toBe(HAUS_PFAD);
  });

  it('trägt weder Zugang noch Fragment noch Abfrage - bei gleicher Herkunft braucht die Seite keine', () => {
    const adresse = hausRahmenAdresse('http://hub.local:8123/hub?x=1#y');
    expect(adresse).toBe('/hub/haus3d/');
    expect(adresse).not.toMatch(/[?#]/);
  });

  it('hat für Unlesbares eine Antwort - der Rahmen kommt dort ohnehin nicht zum Zug', () => {
    expect(hausRahmenAdresse('')).toBe(HAUS_PFAD);
    expect(hausRahmenAdresse(null)).toBe(HAUS_PFAD);
    expect(hausRahmenAdresse('kein-url')).toBe(HAUS_PFAD);
  });

  it('führt zum selben Haus wie die Adresse des Knopfes - die zwei laufen nicht auseinander', () => {
    // Zwei Wege zum selben Haus: Laufen sie auseinander, öffnet die Karte
    // ein anderes als der Rahmen zeigt.
    for (const url of ['http://h:8123', 'http://h:8123/', 'http://h:8123/hub', 'https://haus.example.ch/a/b/']) {
      const knopf = hausAdresse({ url }, 'c').split('#')[0];
      expect(new URL(hausRahmenAdresse(url), url).href).toBe(knopf);
    }
  });

  it('bleibt blind für den Pfad, wenn es um die Herkunft geht - nur die Adresse liest ihn', () => {
    expect(gleicheHerkunft('http://192.168.1.10:8123/hub', 'http://192.168.1.10:8123')).toBe(true);
  });
});

describe('der Rahmen bleibt, wenn man den Reiter verlässt (Punkt 782)', () => {
  const lage = {
    imRahmen: true,
    ort: 'reiter' as const,
    aktiv: false,
    token: 't-stefan',
  };

  it('wird beim ersten Besuch vermerkt - mit dem Zugang, der dort war', () => {
    expect(hausBesucht(null, { ...lage, aktiv: true })).toBe('t-stefan');
  });

  it('steht beim ersten Besuch, bevor etwas vermerkt ist', () => {
    // Der Vermerk kommt als Wirkung nach dem Zeichnen - der Rahmen darf
    // nicht erst im Bild danach stehen.
    expect(rahmenBleibt(null, { ...lage, aktiv: true })).toBe(true);
  });

  it('bleibt nach dem Verlassen stehen, solange der Zugang derselbe ist', () => {
    const besucht = hausBesucht(null, { ...lage, aktiv: true });
    expect(rahmenBleibt(besucht, lage)).toBe(true);
    expect(hausBesucht(besucht, lage)).toBe('t-stefan');
  });

  it('kommt nicht von allein: Wer das Haus nie ansieht, trägt keine Seite im Hintergrund', () => {
    expect(rahmenBleibt(null, lage)).toBe(false);
    expect(hausBesucht(null, lage)).toBeNull();
  });

  it('ist weg, sobald der Zugang wechselt - der Besuch der Person davor zählt nicht', () => {
    // Benutzerwechsel am Wandtablet, neue Anmeldung: Der Rahmen mit dem
    // alten Zugang darf nicht verborgen stehen bleiben.
    const besucht = 't-stefan';
    expect(rahmenBleibt(besucht, { ...lage, token: 't-livia' })).toBe(false);
    expect(hausBesucht(besucht, { ...lage, token: 't-livia' })).toBeNull();
    // Auch das Abmelden (leeres Token) gehört dazu - und das Wiederkommen
    // derselben Person fängt wieder von vorn an.
    expect(rahmenBleibt(besucht, { ...lage, token: '' })).toBe(false);
    expect(hausBesucht(hausBesucht(besucht, { ...lage, token: '' }), lage)).toBeNull();
  });

  it('ist weg, wo es das Haus für diese Person nicht gibt - ausgeblendet, Gast, Kindermodus', () => {
    // Ein ausgeblendetes Haus darf keinen Rahmen laden, auch keinen
    // verborgenen.
    // (`ort` ist `null`, wo `hausOrt` das Haus nicht gibt.)
    const besucht = 't-stefan';
    expect(rahmenBleibt(besucht, { ...lage, ort: null })).toBe(false);
    expect(rahmenBleibt(besucht, { ...lage, ort: null, aktiv: true })).toBe(false);
    expect(hausBesucht(besucht, { ...lage, ort: null })).toBeNull();
    expect(hausBesucht(besucht, { ...lage, ort: null, aktiv: true })).toBeNull();
  });

  it('vergisst den Besuch beim Ausblenden - nach dem Einblenden lädt nichts von selbst', () => {
    let vermerkt = hausBesucht(null, { ...lage, aktiv: true });
    expect(rahmenBleibt(vermerkt, lage)).toBe(true);
    vermerkt = hausBesucht(vermerkt, { ...lage, ort: null });
    expect(vermerkt).toBeNull();
    expect(rahmenBleibt(vermerkt, lage)).toBe(false);
  });

  it('gibt es nur im Rahmen: Auf der Karte (iPhone, iPad, fremde Herkunft) bleibt nichts stehen', () => {
    expect(rahmenBleibt('t-stefan', { ...lage, imRahmen: false })).toBe(false);
    expect(rahmenBleibt(null, { ...lage, imRahmen: false, aktiv: true })).toBe(false);
    expect(hausBesucht('t-stefan', { ...lage, imRahmen: false, aktiv: true })).toBeNull();
  });

  it('kennt auch einen Hub ohne Benutzer - das leere Token ist ein Zugang wie jeder', () => {
    const besucht = hausBesucht(null, { ...lage, token: '', aktiv: true });
    expect(besucht).toBe('');
    expect(rahmenBleibt(besucht, { ...lage, token: '' })).toBe(true);
    expect(rahmenBleibt(null, { ...lage, token: '' })).toBe(false);
  });
});

describe('wo der Fokus im Rahmen liegt (Punkt 782)', () => {
  it('geht durch die Schattenbäume bis zum Feld', () => {
    // Die Oberfläche besteht aus Webkomponenten: `activeElement` des
    // Dokuments nennt nur das äusserste Panel, nie das Feld darin.
    const feld = { blur: jest.fn() };
    const editor = { shadowRoot: { activeElement: feld } };
    const panel = { shadowRoot: { activeElement: editor } };
    expect(innersterFokus({ activeElement: panel })).toBe(feld);
  });

  it('bleibt beim äussersten Element, wenn der Fokus nicht tiefer liegt', () => {
    const knopf = { blur: jest.fn() };
    expect(innersterFokus({ activeElement: knopf })).toBe(knopf);
    // Ein Schattenbaum ohne Fokus darin: Der Fokus liegt auf der Hülle.
    const huelle = { shadowRoot: { activeElement: null } };
    expect(innersterFokus({ activeElement: huelle })).toBe(huelle);
  });

  it('hat für nichts eine Antwort - kein Dokument, kein Fokus', () => {
    expect(innersterFokus(null)).toBeNull();
    expect(innersterFokus(undefined)).toBeNull();
    expect(innersterFokus({ activeElement: null })).toBeNull();
  });

  it('dreht sich nicht im Kreis, wenn sich ein Schattenbaum selbst enthält', () => {
    const kreis: { shadowRoot: { activeElement: unknown } } = { shadowRoot: { activeElement: null } };
    kreis.shadowRoot.activeElement = kreis;
    expect(innersterFokus({ activeElement: kreis as never })).toBe(kreis);
  });
});

describe('gleiche Herkunft', () => {
  it('erkennt den Hub, der die Web-Fassung selbst ausliefert', () => {
    expect(gleicheHerkunft('http://192.168.1.20:8123', 'http://192.168.1.20:8123')).toBe(true);
  });

  it('stört sich nicht an Schrägstrich, Pfad oder Grossschreibung des Rechners', () => {
    expect(gleicheHerkunft('http://Hub.Local:8123/', 'http://hub.local:8123')).toBe(true);
    expect(gleicheHerkunft('http://hub.local:8123/irgendwo', 'http://hub.local:8123')).toBe(true);
    // Der übliche Port gehört nicht zur Herkunft.
    expect(gleicheHerkunft('https://haus.example.ch:443', 'https://haus.example.ch')).toBe(true);
  });

  it('hält anderen Port, anderes Schema und anderen Rechner auseinander', () => {
    // Die Probe: Web-Fassung auf 8188, Hub auf 8199 - einrahmen ginge
    // dort nicht, der Hub erlaubt es nur der eigenen Herkunft.
    expect(gleicheHerkunft('http://127.0.0.1:8199', 'http://127.0.0.1:8188')).toBe(false);
    expect(gleicheHerkunft('https://hub.local:8123', 'http://hub.local:8123')).toBe(false);
    // Derselbe Hub unter Namen und unter Nummer ist für den Browser
    // zweierlei - und sein Speicher auch.
    expect(gleicheHerkunft('http://192.168.1.20:8123', 'http://hub.local:8123')).toBe(false);
  });

  it('hält Unlesbares nie für dieselbe Herkunft', () => {
    expect(gleicheHerkunft('', 'http://hub.local:8123')).toBe(false);
    expect(gleicheHerkunft('kein-url', 'http://hub.local:8123')).toBe(false);
    expect(gleicheHerkunft(null, 'http://hub.local:8123')).toBe(false);
    expect(gleicheHerkunft('http://hub.local:8123', null)).toBe(false);
  });
});

describe('die Höhe des Rahmens', () => {
  it('füllt, was unter der eigenen Oberkante noch sichtbar ist', () => {
    // iPad quer: 820 hoch, der Rahmen beginnt 150 unter dem oberen Rand.
    expect(rahmenHoehe(820, 150)).toBe(820 - 150 - RAHMEN_RAND_UNTEN);
  });

  it('fällt nie unter die Mindesthöhe - dann rollt eben die Seite', () => {
    // Niedriges Fenster: Ohne die Grenze bliebe vom Haus ein Streifen.
    expect(rahmenHoehe(500, 150)).toBe(RAHMEN_MINDESTENS);
    expect(rahmenHoehe(0, 0)).toBe(RAHMEN_MINDESTENS);
  });

  it('nimmt einen anderen unteren Rand, wenn einer genannt ist', () => {
    expect(rahmenHoehe(1000, 100, 0)).toBe(900);
    expect(rahmenHoehe(1000, 100, 100)).toBe(800);
  });

  it('rechnet mit ganzen Pixeln', () => {
    expect(rahmenHoehe(900.6, 100.2, 0)).toBe(800);
  });

  it('verliert keinen Pixel an den Rechenrest einer krummen Messung', () => {
    // Während des Auftritts ist die Seite um einen krummen Betrag
    // verschoben; die Oberkante ist die Differenz zweier solcher Werte,
    // und der Browser misst sie mit einfacher Genauigkeit.
    const oberkante = Math.fround(105 + 9.4) - Math.fround(9.4);
    expect(oberkante).toBeGreaterThan(105);
    expect(oberkante).toBeLessThan(105.001);
    expect(rahmenHoehe(700, oberkante)).toBe(700 - 105 - RAHMEN_RAND_UNTEN);
    // Ein echter halber Pixel wird weiterhin abgeschnitten, nicht aufgerundet.
    expect(rahmenHoehe(700, 105.5)).toBe(566);
  });

  it('gibt bei Unsinn die Mindesthöhe statt eines Rahmens ohne Höhe', () => {
    expect(rahmenHoehe(Number.NaN, 100)).toBe(RAHMEN_MINDESTENS);
    expect(rahmenHoehe(800, Number.NaN)).toBe(RAHMEN_MINDESTENS);
    expect(rahmenHoehe(Number.POSITIVE_INFINITY, 0)).toBe(RAHMEN_MINDESTENS);
  });
});

describe('die Drossel für das Wandpanel', () => {
  it('lässt den ersten Tipp sofort durch', () => {
    const melden = jest.fn();
    const gedrosselt = drossel(melden, 1000, () => 50_000);
    gedrosselt();
    expect(melden).toHaveBeenCalledTimes(1);
  });

  it('meldet höchstens einmal je Sekunde, auch wenn das Mausrad hundertmal feuert', () => {
    const melden = jest.fn();
    let jetzt = 10_000;
    const gedrosselt = drossel(melden, 1000, () => jetzt);
    for (let i = 0; i < 100; i += 1) {
      gedrosselt();
      jetzt += 9; // hundert Ereignisse in 900 ms
    }
    expect(melden).toHaveBeenCalledTimes(1);
    jetzt = 11_000;
    gedrosselt();
    expect(melden).toHaveBeenCalledTimes(2);
  });

  it('hält jemanden, der weiterzeichnet, über Minuten wach', () => {
    // Die Rückkehr zur Startseite rechnet ab der letzten Meldung - sie
    // muss also immer wieder kommen, nicht nur beim ersten Tipp.
    const melden = jest.fn();
    let jetzt = 0;
    const gedrosselt = drossel(melden, 1000, () => jetzt);
    for (let sekunde = 0; sekunde < 180; sekunde += 1) {
      jetzt = sekunde * 1000;
      gedrosselt();
    }
    expect(melden).toHaveBeenCalledTimes(180);
  });

  it('verstummt nicht, wenn die Uhr des Geräts zurückspringt', () => {
    const melden = jest.fn();
    let jetzt = 3_600_000;
    const gedrosselt = drossel(melden, 1000, () => jetzt);
    gedrosselt();
    jetzt = 0; // Zeitumstellung, Uhr neu gestellt
    gedrosselt();
    expect(melden).toHaveBeenCalledTimes(2);
  });
});

describe('ob der Hub das 3D-Haus hergibt', () => {
  it('ist bereit nach einer 200-Antwort, und nur dann', () => {
    expect(hausBereit(200)).toEqual({ bereit: true, satz: null });
    expect(hausBereit(204).bereit).toBe(false);
    expect(hausBereit(null).bereit).toBe(false);
  });

  it('sagt bei 404, dass der Hub älter ist als die App', () => {
    expect(hausBereit(404, { detail: 'Not Found' })).toEqual({
      bereit: false,
      satz: 'Der Hub muss zuerst aktualisiert werden.',
    });
  });

  it('gibt bei 403 den Satz des Hubs weiter', () => {
    expect(hausBereit(403, { detail: 'Gäste sehen das 3D-Haus nicht.' })).toEqual({
      bereit: false,
      satz: 'Gäste sehen das 3D-Haus nicht.',
    });
  });

  it('liest bei 403 auch die Form des Zeitfensters', () => {
    // Punkt 624: `detail` ist dann ein Objekt mit fertigem Satz.
    const koerper = {
      detail: { message: 'Dein Zugang gilt ab 07:00 wieder.', gilt_ab: '2026-12-09T07:00' },
    };
    expect(hausBereit(403, koerper).satz).toBe('Dein Zugang gilt ab 07:00 wieder.');
  });

  it('hat bei 403 ohne Satz einen eigenen, statt zu schweigen', () => {
    for (const koerper of [null, undefined, 'kein Objekt', {}, { detail: '' }, { detail: [1] }, { detail: {} }]) {
      const antwort = hausBereit(403, koerper);
      expect(antwort.bereit).toBe(false);
      expect(antwort.satz).toBe('Für diesen Zugang ist das 3D-Haus gesperrt.');
    }
  });

  it('nennt eine abgewiesene Anmeldung beim Namen, nicht «nicht erreichbar»', () => {
    // Der Hub hat geantwortet - wer «nicht erreichbar» liest, sucht den
    // Fehler im WLAN statt bei der Anmeldung.
    expect(hausBereit(401, { detail: 'Ungültiges Token' }).satz).toBe(
      'Die Anmeldung gilt nicht mehr.'
    );
  });

  it('sagt bei allem anderen «Hub nicht erreichbar.»', () => {
    for (const status of [null, 0, 500, 502, 429, 301]) {
      expect(hausBereit(status)).toEqual({ bereit: false, satz: 'Hub nicht erreichbar.' });
    }
  });
});

describe('die Frage an den Hub', () => {
  const antwort = (status: number, koerper: unknown = {}) => ({
    status,
    json: async () => koerper,
  });

  it('fragt den Stand ab, das Token im Kopf und nicht in der Adresse', async () => {
    const leitung = jest.fn<ReturnType<HausLeitung>, Parameters<HausLeitung>>(async () =>
      antwort(200)
    );
    const ergebnis = await hausFragen({ url: 'http://hub.local:8123/', token: 't-stefan' }, leitung);
    expect(ergebnis.bereit).toBe(true);
    expect(leitung).toHaveBeenCalledTimes(1);
    const [adresse, init] = leitung.mock.calls[0];
    expect(adresse).toBe(`http://hub.local:8123${HAUS_STAND}`);
    expect(adresse).not.toContain('t-stefan');
    expect(init.headers).toEqual({ Authorization: 'Bearer t-stefan' });
  });

  it('lässt den Kopf ganz weg, wenn es kein Token gibt', async () => {
    const leitung = jest.fn<ReturnType<HausLeitung>, Parameters<HausLeitung>>(async () =>
      antwort(200)
    );
    await hausFragen({ url: 'http://hub.local:8123', token: '' }, leitung);
    expect(leitung.mock.calls[0][1].headers).toEqual({});
  });

  it('reicht die Absage des Hubs durch', async () => {
    const leitung: HausLeitung = async () =>
      antwort(403, { detail: 'Gäste sehen das 3D-Haus nicht.' });
    expect(await hausFragen({ url: 'http://hub.local:8123', token: 't' }, leitung)).toEqual({
      bereit: false,
      satz: 'Gäste sehen das 3D-Haus nicht.',
    });
  });

  it('liest bei 200 den Körper nicht - dort steht das ganze Haus', async () => {
    const json = jest.fn(async () => ({}));
    const leitung: HausLeitung = async () => ({ status: 200, json });
    await hausFragen({ url: 'http://hub.local:8123', token: 't' }, leitung);
    expect(json).not.toHaveBeenCalled();
  });

  it('übersteht eine Absage, die kein JSON ist', async () => {
    const leitung: HausLeitung = async () => ({
      status: 403,
      json: async () => {
        throw new SyntaxError('kein JSON');
      },
    });
    const ergebnis = await hausFragen({ url: 'http://hub.local:8123', token: 't' }, leitung);
    expect(ergebnis).toEqual({ bereit: false, satz: 'Für diesen Zugang ist das 3D-Haus gesperrt.' });
  });

  it('wirft nie: Ein Hub, der nicht antwortet, ist «nicht erreichbar»', async () => {
    const leitung: HausLeitung = async () => {
      throw new TypeError('Network request failed');
    };
    expect(await hausFragen({ url: 'http://hub.local:8123', token: 't' }, leitung)).toEqual({
      bereit: false,
      satz: 'Hub nicht erreichbar.',
    });
  });

  it('fragt ohne Adresse gar nicht erst', async () => {
    const leitung = jest.fn<ReturnType<HausLeitung>, Parameters<HausLeitung>>(async () =>
      antwort(200)
    );
    const ergebnis = await hausFragen({ url: '', token: 't' }, leitung);
    expect(ergebnis.bereit).toBe(false);
    expect(leitung).not.toHaveBeenCalled();
  });

  it('gibt nach der Frist auf, statt den Knopf ewig drehen zu lassen', async () => {
    jest.useFakeTimers();
    try {
      // Eine Leitung, die erst antwortet, wenn man sie abbricht - wie ein
      // Hub, der die Verbindung annimmt und dann schweigt.
      const leitung: HausLeitung = (_adresse, init) =>
        new Promise((_gut, schlecht) => {
          init.signal?.addEventListener('abort', () => schlecht(new Error('abgebrochen')));
        });
      const frage = hausFragen({ url: 'http://hub.local:8123', token: 't' }, leitung, 5000);
      jest.advanceTimersByTime(5000);
      expect(await frage).toEqual({ bereit: false, satz: 'Hub nicht erreichbar.' });
    } finally {
      jest.useRealTimers();
    }
  });
});

describe('der Einmal-Code für die Übergabe ans Browserfenster', () => {
  const antwort = (status: number, koerper: unknown = {}) => ({
    status,
    json: async () => koerper,
  });
  const NAH = { url: 'http://hub.local:8123/', token: 't-stefan' };

  it('holt ihn mit POST, das Token im Kopf und nirgends sonst', async () => {
    const leitung = jest.fn<ReturnType<HausLeitung>, Parameters<HausLeitung>>(async () =>
      antwort(200, { code: 'c-123', gilt: 120 })
    );
    const ergebnis = await hausCodeHolen(NAH, leitung, 15000, () => 1000);
    expect(leitung).toHaveBeenCalledTimes(1);
    const [adresse, init] = leitung.mock.calls[0];
    expect(adresse).toBe(`http://hub.local:8123${HAUS_UEBERGABE}`);
    expect(adresse).not.toContain('t-stefan');
    expect(init.method).toBe('POST');
    expect(init.headers).toEqual({ Authorization: 'Bearer t-stefan' });
    expect(ergebnis).toEqual({
      bereit: true,
      satz: null,
      code: { code: 'c-123', ausgestellt: 1000, gilt: 120000 },
    });
  });

  it('rechnet die Frist ab dem Zeitpunkt vor der Anfrage, nicht ab der Antwort', async () => {
    // Der Hub zählt ab dem Ausstellen; die Antwort braucht Zeit zurück.
    // Wer ab der Antwort rechnete, hielte den Code für länger gültig, als
    // er ist.
    let jetzt = 5000;
    const leitung: HausLeitung = async () => {
      jetzt += 3000;
      return antwort(200, { code: 'c-1', gilt: 120 });
    };
    const ergebnis = await hausCodeHolen(NAH, leitung, 15000, () => jetzt);
    expect(ergebnis.code?.ausgestellt).toBe(5000);
  });

  it('holt ohne Token keinen Code - ein Hub ohne Benutzer braucht keinen', async () => {
    const leitung = jest.fn<ReturnType<HausLeitung>, Parameters<HausLeitung>>(async () =>
      antwort(200, { code: 'c', gilt: 120 })
    );
    for (const token of ['', '   ']) {
      expect(await hausCodeHolen({ url: NAH.url, token }, leitung)).toEqual({
        bereit: true,
        satz: null,
        code: null,
      });
    }
    expect(leitung).not.toHaveBeenCalled();
  });

  it('sagt bei 404, dass der Hub zuerst aktualisiert werden muss - derselbe Satz wie beim Stand', async () => {
    const ergebnis = await hausCodeHolen(NAH, async () => antwort(404, { detail: 'Not Found' }));
    expect(ergebnis).toEqual({
      bereit: false,
      satz: 'Der Hub muss zuerst aktualisiert werden.',
      code: null,
    });
  });

  it('versteht auch 405 als «Hub zu alt»: Die Web-Fassung an der Wurzel nimmt kein POST an', async () => {
    // Ein älterer Hub kennt die Route nicht, und `StaticFiles` antwortet
    // einem POST auf einen unbekannten Pfad mit 405 statt mit 404.
    const ergebnis = await hausCodeHolen(NAH, async () => antwort(405));
    expect(ergebnis.satz).toBe('Der Hub muss zuerst aktualisiert werden.');
    expect(ergebnis.code).toBeNull();
  });

  it('gibt bei 403 den Satz des Hubs weiter und bei 401 den der Anmeldung', async () => {
    const gesperrt = await hausCodeHolen(NAH, async () =>
      antwort(403, { detail: 'Gäste sehen das 3D-Haus nicht.' })
    );
    expect(gesperrt).toEqual({ bereit: false, satz: 'Gäste sehen das 3D-Haus nicht.', code: null });
    const abgemeldet = await hausCodeHolen(NAH, async () => antwort(401));
    expect(abgemeldet.satz).toBe('Die Anmeldung gilt nicht mehr.');
  });

  it('wirft nie: Eine Antwort ohne Code oder ohne Hub ist «nicht erreichbar»', async () => {
    const nicht = { bereit: false, satz: 'Hub nicht erreichbar.', code: null };
    for (const koerper of [{}, { code: '' }, { code: 5 }, null, 'text']) {
      expect(await hausCodeHolen(NAH, async () => antwort(200, koerper))).toEqual(nicht);
    }
    const ohneJson: HausLeitung = async () => ({
      status: 200,
      json: async () => {
        throw new SyntaxError('kein JSON');
      },
    });
    expect(await hausCodeHolen(NAH, ohneJson)).toEqual(nicht);
    const tot: HausLeitung = async () => {
      throw new TypeError('Network request failed');
    };
    expect(await hausCodeHolen(NAH, tot)).toEqual(nicht);
    expect(await hausCodeHolen({ url: '', token: 't' }, async () => antwort(200))).toEqual(nicht);
  });

  it('rechnet mit einer vorsichtigen Frist, wenn der Hub keine nennt', async () => {
    const ergebnis = await hausCodeHolen(NAH, async () => antwort(200, { code: 'c-1' }));
    expect(ergebnis.code?.gilt).toBe(60000);
  });

  it('gibt nach der Frist auf, statt die Karte ewig drehen zu lassen', async () => {
    jest.useFakeTimers();
    try {
      const leitung: HausLeitung = (_adresse, init) =>
        new Promise((_gut, schlecht) => {
          init.signal?.addEventListener('abort', () => schlecht(new Error('abgebrochen')));
        });
      const frage = hausCodeHolen(NAH, leitung, 5000);
      jest.advanceTimersByTime(5000);
      expect((await frage).satz).toBe('Hub nicht erreichbar.');
    } finally {
      jest.useRealTimers();
    }
  });

  it('fragt erst den Stand und holt nur dann einen Code - wer das Haus nicht sehen darf, bekommt keinen', async () => {
    const adressen: string[] = [];
    const leitung: HausLeitung = async (adresse) => {
      adressen.push(adresse);
      return adresse.endsWith(HAUS_STAND)
        ? antwort(403, { detail: 'Gäste sehen das 3D-Haus nicht.' })
        : antwort(200, { code: 'c', gilt: 120 });
    };
    const ergebnis = await hausVorbereiten(NAH, leitung);
    expect(adressen).toEqual([`http://hub.local:8123${HAUS_STAND}`]);
    expect(ergebnis).toEqual({ bereit: false, satz: 'Gäste sehen das 3D-Haus nicht.', code: null });
  });

  it('holt nach einem bereiten Stand den Code', async () => {
    const adressen: string[] = [];
    const leitung: HausLeitung = async (adresse) => {
      adressen.push(adresse);
      return adresse.endsWith(HAUS_STAND) ? antwort(200) : antwort(200, { code: 'c-9', gilt: 120 });
    };
    const ergebnis = await hausVorbereiten(NAH, leitung, 15000, () => 7);
    expect(adressen).toEqual([
      `http://hub.local:8123${HAUS_STAND}`,
      `http://hub.local:8123${HAUS_UEBERGABE}`,
    ]);
    expect(ergebnis.bereit).toBe(true);
    expect(ergebnis.code).toEqual({ code: 'c-9', ausgestellt: 7, gilt: 120000 });
  });

  it('lässt einen Hub, der den Stand kennt, die Übergabe aber nicht, als «zu alt» gelten', async () => {
    const leitung: HausLeitung = async (adresse) =>
      adresse.endsWith(HAUS_STAND) ? antwort(200) : antwort(404);
    const ergebnis = await hausVorbereiten(NAH, leitung);
    expect(ergebnis.bereit).toBe(false);
    expect(ergebnis.satz).toBe('Der Hub muss zuerst aktualisiert werden.');
  });
});

describe('wann ein Code noch für einen Tipp taugt und wann die Karte einen neuen holt', () => {
  const code: HausCode = { code: 'c', ausgestellt: 10000, gilt: 120000 };

  it('taugt, solange nach dem Tipp noch Zeit zum Einlösen bleibt', () => {
    expect(hausCodeTaugt(code, 10000)).toBe(true);
    expect(hausCodeTaugt(code, 10000 + 99999)).toBe(true);
  });

  it('taugt nicht mehr, wenn er unterwegs verfiele - die Seite zeigte sonst die Tafel mit dem Satz eines Fehlers', () => {
    // Zwanzig Sekunden Reserve: Safari holt erst die Seite, dann löst die
    // Brücke ein.
    expect(hausCodeTaugt(code, 10000 + 100000)).toBe(false);
    expect(hausCodeTaugt(code, 10000 + 120000)).toBe(false);
    expect(hausCodeTaugt(code, 10000 + 500000)).toBe(false);
  });

  it('traut einer zurückgesprungenen Uhr nicht', () => {
    expect(hausCodeTaugt(code, 9999)).toBe(false);
  });

  it('braucht ohne Code - ein Hub ohne Benutzer - nichts, was verfallen könnte', () => {
    expect(hausCodeTaugt(null, 123456789)).toBe(true);
  });

  it('ersetzt ihn lange vor dem Ablauf: nach sechzig Prozent seiner Frist', () => {
    expect(hausCodeErneuernNach(code, 10000)).toBe(72000);
    expect(hausCodeErneuernNach(code, 10000 + 30000)).toBe(42000);
  });

  it('wartet nie weniger als fünf Sekunden - auch wenn die Zeit schon um ist', () => {
    // Ein Hub, der winzige Fristen nennt, schickt die Karte nicht in eine
    // Schleife.
    expect(hausCodeErneuernNach(code, 10000 + 71000)).toBe(5000);
    expect(hausCodeErneuernNach(code, 10000 + 90000)).toBe(5000);
  });

  it('wartet nie länger als der Anteil der Frist, auch wenn die Uhr zurückgesprungen ist', () => {
    // Sonst liefe die Karte stundenlang auf einem Code, der längst tot ist.
    expect(hausCodeErneuernNach(code, -3600000)).toBe(72000);
  });
});
