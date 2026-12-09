import { SECTION_LABEL, bereichTon } from './bereiche';
import { gruppiere, passt } from './einstellungsgruppen';
import {
  HAUS_PFAD,
  HAUS_STAND,
  type HausLeitung,
  RAHMEN_MINDESTENS,
  RAHMEN_RAND_UNTEN,
  drossel,
  gleicheHerkunft,
  hausAdresse,
  hausAusweg,
  hausBereit,
  hausFragen,
  hausOrt,
  rahmenFrei,
  rahmenHoehe,
  rahmenWarteSatz,
} from './haus3d';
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

describe('ab wann der Rahmen um das 3D-Haus steht (Punkt 782)', () => {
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
  it('führt auf die Seite des Hubs, den Zugang im Fragment', () => {
    const adresse = hausAdresse({ url: 'http://192.168.1.20:8123', token: 't-stefan' });
    expect(adresse.startsWith(`http://192.168.1.20:8123${HAUS_PFAD}#zugang=`)).toBe(true);
    // Was die Seite daraus liest, ist genau das, was hineinging.
    expect(zugangAusFragment(adresse.slice(adresse.indexOf('#')))).toEqual({
      url: 'http://192.168.1.20:8123',
      token: 't-stefan',
    });
  });

  it('trägt das Token nie in der Abfrage', () => {
    // `?token=` stünde in der Anfrage und damit im Protokoll des Hubs;
    // das Fragment verlässt den Browser nicht.
    const adresse = hausAdresse({ url: 'https://haus.example.ch', token: 'geheim-123' });
    const [vorFragment] = adresse.split('#');
    expect(vorFragment).toBe('https://haus.example.ch/haus3d/');
    expect(vorFragment).not.toContain('?');
    expect(vorFragment).not.toContain('geheim-123');
  });

  it('verdoppelt den Schrägstrich nicht, wenn die Adresse schon einen trägt', () => {
    expect(hausAdresse({ url: 'http://hub.local:8123/', token: '' })).toBe(
      'http://hub.local:8123/haus3d/'
    );
  });

  it('kommt ohne Token ohne Fragment aus', () => {
    // Ein Hub ohne Benutzer lässt jeden herein; ein Fragment mit leerem
    // Token verwürfe der Leser ohnehin.
    expect(hausAdresse({ url: 'http://hub.local:8123', token: '' })).toBe(
      'http://hub.local:8123/haus3d/'
    );
    expect(hausAdresse({ url: 'http://hub.local:8123', token: '   ' })).not.toContain('#');
  });

  it('gibt den Namen nicht mit - die Seite braucht nur das Token', () => {
    const adresse = hausAdresse({
      url: 'http://hub.local:8123',
      token: 't',
      // Mehr Felder, als die Funktion verlangt: So sähen die
      // Einstellungen der App aus.
      ...({ name: 'Stefan', panel: true } as object),
    });
    expect(decodeURIComponent(adresse)).not.toContain('Stefan');
    expect(decodeURIComponent(adresse)).not.toContain('panel');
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
