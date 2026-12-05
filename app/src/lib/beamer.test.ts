import {
  weckQuellen,
  weckQuellenSatz,
  cecKabelSatz,
  cecZeilen,
  AnzeigeStand,
  ECKEN_STANDARD,
  EIGEN_PREFIX,
  Ecken,
  EigeneSzene,
  KATEGORIEN,
  SZENEN,
  anzeigeAuskunft,
  anzeigeSchluessel,
  ausEigener,
  ausblendAnteil,
  eckeVerschieben,
  filmFehlerText,
  fuellen,
  groesseText,
  imHeimnetz,
  istAnzeige,
  istStandbild,
  ladeText,
  matrix3d,
  medienAdresse,
  mitAufnahme,
  projiziert,
  reglerWerte,
  schlafText,
  schleifenBlende,
  startAuftrag,
  szeneVon,
  szenenIn,
  tonFuer,
  unverzerrt,
  youtubeEinbettung,
  youtubeFehlerText,
  youtubeKennung,
} from './beamer';

const eigene: EigeneSzene = {
  id: 'ab12',
  name: 'Strand',
  kategorie: 'eigene',
  hintergrund: { art: 'video', wert: 'medien:strand-ab12cd.mp4' },
  rahmen: 'bullauge',
  partikel: 'blasen',
  typ: 'fenster',
  licht: null,
  bild: '',
};

describe('Katalog', () => {
  it('hat jede verlangte Art von Szene', () => {
    for (const id of [
      'schlossfenster',
      'alpenhuette',
      'kamin',
      'aquarium',
      'regenwald',
      'polarlicht',
      'synthwave',
    ]) {
      expect(szeneVon(id)).not.toBeNull();
    }
  });

  it('vergibt jede Kennung nur einmal, in der Form, die der Hub annimmt', () => {
    const kennungen = SZENEN.map((szene) => szene.id);
    expect(new Set(kennungen).size).toBe(kennungen.length);
    for (const kennung of kennungen) expect(kennung).toMatch(/^[a-z0-9][a-z0-9_:-]{0,63}$/);
  });

  it('gibt jeder Szene Regler mit Vorgaben zwischen 0 und 1 und Namen, die der Hub durchlässt', () => {
    for (const szene of SZENEN) {
      expect(szene.regler.length).toBeGreaterThan(0);
      for (const regler of szene.regler) {
        expect(regler.key).toMatch(/^[a-z][a-z0-9_]{0,31}$/);
        expect(regler.standard).toBeGreaterThanOrEqual(0);
        expect(regler.standard).toBeLessThanOrEqual(1);
      }
    }
  });

  it('füllt jede Kategorie der Leiste (ausser den eigenen)', () => {
    for (const kategorie of KATEGORIEN) {
      if (kategorie.key === 'eigene') continue;
      expect(szenenIn(kategorie.key).length).toBeGreaterThan(0);
    }
  });

  it('schreibt Schweizer Deutsch', () => {
    const texte = SZENEN.flatMap((s) => [s.name, s.kurz, ...s.regler.map((r) => r.label)]);
    expect(texte.join(' ')).not.toContain('ß');
  });

  it('nennt nur Raumfarben, die der Hub als Farbe annimmt', () => {
    for (const szene of SZENEN) {
      if (szene.licht) expect(szene.licht.farbe).toMatch(/^#[0-9a-f]{6}$/);
    }
  });
});

describe('Eigene Szenen', () => {
  it('stehen hinten bei «Alle» und unter «Eigene»', () => {
    const alle = szenenIn('alle', [eigene]);
    expect(alle[alle.length - 1].id).toBe(`${EIGEN_PREFIX}ab12`);
    expect(szenenIn('eigene', [eigene]).map((s) => s.name)).toEqual(['Strand']);
    expect(szenenIn('kamin', [eigene]).every((s) => s.kategorie === 'kamin')).toBe(true);
  });

  it('bekommen die drei gemeinsamen Regler und ihren Rahmen', () => {
    const szene = ausEigener(eigene);
    expect(szene.regler.map((r) => r.key)).toEqual(['dichte', 'wind', 'tempo']);
    expect(szene.rahmenAn).toBe(true);
    expect(szene.kurz).toBe('Eigenes Video in Schleife');
  });
});

describe('Regler und Start', () => {
  const kamin = szeneVon('kamin')!;

  it('nimmt gesetzte Werte, sonst die Vorgabe, und lässt Fremdes fallen', () => {
    expect(reglerWerte(kamin, { flammen: 0.2, fremd: 0.9 })).toEqual({
      flammen: 0.2,
      funken: 0.5,
      glut: 0.6,
    });
    expect(reglerWerte(kamin, { flammen: 7 }).flammen).toBe(1);
    expect(reglerWerte(kamin, { flammen: Number.NaN }).flammen).toBe(0.7);
    expect(reglerWerte(kamin, null)).toEqual({ flammen: 0.7, funken: 0.5, glut: 0.6 });
  });

  it('schickt dem Hub Szene, Format, Bildprofil und Raumfarbe mit', () => {
    const auftrag = startAuftrag(kamin, { flammen: 0.9 }, null);
    expect(auftrag).toMatchObject({
      szene: 'kamin',
      typ: 'fenster',
      bild: 'warm',
      rahmen: true,
      licht: { farbe: '#ff8a3d', helligkeit: 35 },
    });
    expect((auftrag.parameter as Record<string, number>).flammen).toBe(0.9);
    expect('ton' in auftrag).toBe(false);
  });

  it('bringt die Tonspuren der Szene mit und stellt die anderen stumm', () => {
    expect(tonFuer(kamin, 0.4)).toEqual({ laut: 0.4, wind: 0, feuer: 0.8, regen: 0, wasser: 0, meer: 0 });
  });
});

describe('Trapezkorrektur', () => {
  const schief: Ecken = [
    [0.08, 0.03],
    [0.96, 0.0],
    [1.0, 0.97],
    [0.02, 1.0],
  ];

  it('lässt ein unverzerrtes Bild, wie es ist', () => {
    expect(matrix3d(ECKEN_STANDARD, 1920, 1080)).toBe('matrix3d(1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1)');
    expect(unverzerrt(ECKEN_STANDARD)).toBe(true);
    expect(unverzerrt(schief)).toBe(false);
  });

  it('legt jede Bildecke genau auf ihren Eckpunkt', () => {
    const w = 1920;
    const h = 1080;
    const bild: [number, number][] = [
      [0, 0],
      [w, 0],
      [w, h],
      [0, h],
    ];
    bild.forEach(([x, y], i) => {
      const [px, py] = projiziert(schief, w, h, x, y)!;
      expect(px).toBeCloseTo(schief[i][0] * w, 3);
      expect(py).toBeCloseTo(schief[i][1] * h, 3);
    });
  });

  it('hält Geraden gerade: Die Bildmitte liegt auf beiden Diagonalen', () => {
    const [mx, my] = projiziert(schief, 100, 100, 50, 50)!;
    const [ax, ay] = [schief[0][0] * 100, schief[0][1] * 100];
    const [cx, cy] = [schief[2][0] * 100, schief[2][1] * 100];
    // Der Punkt liegt auf der Geraden zwischen gegenüberliegenden Ecken.
    expect((mx - ax) * (cy - ay) - (my - ay) * (cx - ax)).toBeCloseTo(0, 3);
  });

  it('gibt für ein zusammengefallenes Viereck keine Matrix', () => {
    const linie: Ecken = [
      [0, 0],
      [1, 0],
      [1, 0],
      [0, 0],
    ];
    expect(matrix3d(linie, 100, 100)).toBeNull();
    expect(matrix3d(ECKEN_STANDARD, 0, 100)).toBeNull();
  });

  it('verschiebt eine Ecke in Grenzen und lässt die anderen stehen', () => {
    const neu = eckeVerschieben(ECKEN_STANDARD, 1, -0.01, 0.02);
    expect(neu[1]).toEqual([0.99, 0.02]);
    expect(neu[0]).toEqual([0, 0]);
    expect(ECKEN_STANDARD[1]).toEqual([1, 0]);
    expect(eckeVerschieben(ECKEN_STANDARD, 0, -9, 0)[0][0]).toBe(-0.5);
  });
});

describe('Ausblenden und Sleep-Timer', () => {
  it('blendet von voll auf nichts', () => {
    const fenster = { von: 100, bis: 120 };
    expect(ausblendAnteil(90, fenster)).toBe(1);
    expect(ausblendAnteil(110, fenster)).toBe(0.5);
    expect(ausblendAnteil(125, fenster)).toBe(0);
    expect(ausblendAnteil(110, null)).toBe(1);
  });

  it('sagt die Restzeit, wie man sie liest', () => {
    expect(schlafText(1000 + 40, 1000)).toBe('noch 40 s');
    expect(schlafText(1000 + 27 * 60, 1000)).toBe('noch 27 min');
    expect(schlafText(1000 + 90 * 60, 1000)).toBe('noch 1 h 30 min');
    expect(schlafText(900, 1000)).toBe('noch 0 s');
  });
});

describe('Anzeige', () => {
  it('erkennt ihre Adresse am Pfad oder am Fragment', () => {
    expect(istAnzeige('/beamer-display', '#key=abc')).toBe(true);
    expect(istAnzeige('/beamer-display/', '')).toBe(true);
    expect(istAnzeige('/', '#/beamer-display?key=abc')).toBe(true);
    expect(istAnzeige('/', '')).toBe(false);
    expect(istAnzeige('/', '#u=http://hub&t=abc')).toBe(false);
  });

  it('liest ihren Schlüssel aus dem Fragment', () => {
    expect(anzeigeSchluessel('#key=Ab_c-12')).toBe('Ab_c-12');
    expect(anzeigeSchluessel('#/beamer-display?key=xyz')).toBe('xyz');
    expect(anzeigeSchluessel('')).toBeNull();
  });

  it('holt hochgeladene Medien beim Hub und lässt Adressen in Ruhe', () => {
    expect(medienAdresse('medien:strand-ab12cd.mp4', 'http://hub:8123/', 'k')).toBe(
      'http://hub:8123/api/beamer/medien/strand-ab12cd.mp4?key=k'
    );
    expect(medienAdresse('https://example.com/a.jpg', 'http://hub', 'k')).toBe(
      'https://example.com/a.jpg'
    );
  });

  it('füllt die Fläche mit einem Bild, ohne es zu verzerren', () => {
    // Breites Bild auf 16:9: links und rechts fällt etwas weg, mittig.
    const breit = fuellen(4000, 1000, 1600, 900);
    expect(breit[2]).toBeCloseTo((1000 * 16) / 9);
    expect(breit[0]).toBeCloseTo((4000 - (1000 * 16) / 9) / 2);
    expect([breit[1], breit[3]]).toEqual([0, 1000]);
    // Hohes Bild: oben und unten fällt etwas weg.
    const [sx, sy, sw, sh] = fuellen(1000, 4000, 1600, 900);
    expect([sx, sw]).toEqual([0, 1000]);
    expect(sh).toBeCloseTo(562.5);
    expect(sy).toBeCloseTo((4000 - 562.5) / 2);
    expect(fuellen(0, 0, 100, 100)).toEqual([0, 0, 0, 0]);
  });

  it('wandert mit Zoom und Versatz, ohne den Rand zu verlassen', () => {
    const [sx, sy, sw, sh] = fuellen(1600, 900, 1600, 900, 1.25, 1, -1);
    expect(sw).toBe(1280);
    expect(sh).toBe(720);
    expect(sx + sw).toBeCloseTo(1600);
    expect(sy).toBe(0);
  });
});

describe('echte Aufnahmen', () => {
  const kamin = szeneVon('kamin')!;

  it('macht aus Szene und Aufnahme eine Szene mit Video - ohne gemalte Partikel', () => {
    const szene = mitAufnahme(kamin, { wert: 'medien:kamin-ab12cd.mp4', ton: true });
    expect(szene.hintergrund).toEqual({ art: 'video', wert: 'medien:kamin-ab12cd.mp4', ton: true });
    expect(szene.partikel).toBe('kein');
    expect(szene.name).toBe(kamin.name);
    expect(szene.typ).toBe(kamin.typ);
    expect(szene.rahmen).toBe(kamin.rahmen);
    // Und so geht sie an den Hub: unter der Kennung der eingebauten Szene.
    const auftrag = startAuftrag(kamin, null, szene, { rahmen: false });
    expect(auftrag.szene).toBe('kamin');
    expect(auftrag.rahmen).toBe(false);
    expect(auftrag.eigene).toBe(szene);
  });

  it('nimmt ein Foto als stehendes Bild - und das hat keinen Ton', () => {
    const szene = mitAufnahme(kamin, { wert: 'https://x.org/Kamin.JPG?dl=1', ton: true });
    expect(szene.hintergrund).toEqual({ art: 'bild', wert: 'https://x.org/Kamin.JPG?dl=1', ton: false });
    expect(istStandbild('medien:strand-ab12cd.webp')).toBe(true);
    expect(istStandbild('medien:kamin-ab12cd.mp4')).toBe(false);
    // Ohne Endung im Zweifel ein Video.
    expect(istStandbild('https://x.org/download/4711')).toBe(false);
  });

  it('blendet die letzten anderthalb Sekunden einer Schleife in ihren Anfang', () => {
    expect(schleifenBlende(0, 30)).toBe(0);
    expect(schleifenBlende(28.4, 30)).toBe(0);
    expect(schleifenBlende(29.25, 30)).toBeCloseTo(0.5);
    expect(schleifenBlende(30, 30)).toBe(1);
    expect(schleifenBlende(31, 30)).toBe(1);
  });

  it('blendet nicht, wenn das Video zu kurz ist oder seine Länge niemand kennt', () => {
    expect(schleifenBlende(3, 4)).toBeNull();
    expect(schleifenBlende(3, Infinity)).toBeNull();
    expect(schleifenBlende(3, NaN)).toBeNull();
    expect(schleifenBlende(5.9, 6)).not.toBeNull();
  });

  it('sagt beim Laden, wie weit es ist - und danach, woran es lag', () => {
    const ruhe = { laeuft: false, adresse: '', bytes: 0, gesamt: 0, fehler: '', datei: '' };
    expect(ladeText(ruhe)).toBe('');
    expect(ladeText(undefined)).toBe('');
    expect(ladeText({ ...ruhe, laeuft: true })).toBe('Verbinde …');
    expect(ladeText({ ...ruhe, laeuft: true, bytes: 120 * 1024 * 1024, gesamt: 480 * 1024 * 1024 })).toBe(
      'Lädt … 120 MB von 480 MB (25 %)'
    );
    expect(ladeText({ ...ruhe, laeuft: true, phase: 'Holt die ersten 10 Minuten von YouTube …' })).toBe(
      'Holt die ersten 10 Minuten von YouTube …'
    );
    // Manche Server nennen die Grösse nicht.
    expect(ladeText({ ...ruhe, laeuft: true, bytes: 50 * 1024 * 1024 })).toBe('Lädt … 50 MB');
    expect(ladeText({ ...ruhe, fehler: 'Die Adresse antwortet mit 404 statt mit der Datei.' })).toBe(
      'Die Adresse antwortet mit 404 statt mit der Datei.'
    );
    expect(ladeText({ ...ruhe, datei: 'kamin-ab12cd.mp4' })).toBe('Geladen.');
  });

  it('sagt bei einem Video, das nicht läuft, was die zwei üblichen Gründe sind', () => {
    expect(filmFehlerText(4)).toContain('Adresse einer Seite statt der Datei');
    expect(filmFehlerText(4)).toContain('H.264');
    expect(filmFehlerText(2)).toContain('Verbindung');
    expect(filmFehlerText(3)).toContain('beschädigt');
    expect(filmFehlerText(null)).toBe('Das Video lässt sich nicht abspielen.');
  });

  it('schreibt Grössen so, wie man sie liest', () => {
    expect(groesseText(0)).toBe('0 MB');
    expect(groesseText(300 * 1024)).toBe('1 MB');
    expect(groesseText(480 * 1024 * 1024)).toBe('480 MB');
    expect(groesseText(1.4 * 1024 * 1024 * 1024)).toBe('1,4 GB');
  });
});

describe('YouTube', () => {
  it('erkennt ein YouTube-Video an jeder Form seiner Adresse', () => {
    for (const adresse of [
      'https://youtu.be/_7bhJYTi5e0',
      'https://youtu.be/_7bhJYTi5e0?si=abc&t=30',
      'https://www.youtube.com/watch?v=_7bhJYTi5e0',
      'https://www.youtube.com/watch?list=PL123&v=_7bhJYTi5e0&t=5s',
      'https://m.youtube.com/watch?v=_7bhJYTi5e0',
      'https://www.youtube.com/embed/_7bhJYTi5e0',
      'https://www.youtube.com/shorts/_7bhJYTi5e0',
      'https://www.youtube.com/live/_7bhJYTi5e0?feature=share',
      '  youtu.be/_7bhJYTi5e0  ',
    ]) {
      expect(youtubeKennung(adresse)).toBe('_7bhJYTi5e0');
    }
  });

  it('hält nichts anderes für YouTube', () => {
    for (const adresse of [
      '',
      'https://videos.example.org/kamin.mp4',
      'medien:kamin-ab12cd.mp4',
      'https://www.youtube.com/',
      'https://www.youtube.com/watch?v=zu-kurz',
      'https://www.youtube.com/watch?v=viel-zu-lange-kennung',
      'https://nicht-youtube.com/watch?v=_7bhJYTi5e0',
      'https://example.org/?u=https://youtu.be/_7bhJYTi5e0',
    ]) {
      expect(youtubeKennung(adresse)).toBeNull();
    }
  });

  it('bettet stumm, in Schleife und ohne Bedienleiste ein', () => {
    const adresse = youtubeEinbettung('_7bhJYTi5e0', 'http://10.10.1.5:8123');
    expect(adresse.startsWith('https://www.youtube-nocookie.com/embed/_7bhJYTi5e0?')).toBe(true);
    for (const teil of ['autoplay=1', 'mute=1', 'loop=1', 'playlist=_7bhJYTi5e0', 'controls=0', 'enablejsapi=1']) {
      expect(adresse).toContain(teil);
    }
    expect(adresse).toContain('origin=http%3A%2F%2F10.10.1.5%3A8123');
  });

  it('sagt, wenn ein Video das Einbetten nicht erlaubt', () => {
    expect(youtubeFehlerText(101)).toContain('nur auf youtube.com');
    expect(youtubeFehlerText(150)).toContain('nur auf youtube.com');
    expect(youtubeFehlerText(100)).toContain('privat');
    expect(youtubeFehlerText(null)).toBe('YouTube spielt dieses Video hier nicht ab.');
  });

  it('nennt eine eigene Szene mit YouTube-Adresse auch so', () => {
    const szene = ausEigener({ ...eigene, hintergrund: { art: 'video', wert: 'https://youtu.be/_7bhJYTi5e0' } });
    expect(szene.kurz).toBe('YouTube-Video');
  });
});

describe('was die Anzeige leistet', () => {
  const stand = (mehr: Partial<AnzeigeStand> = {}, film: Partial<NonNullable<AnzeigeStand['film']>> | null = null): AnzeigeStand => ({
    breit: 1920,
    hoch: 1080,
    dichte: 1,
    herkunft: '10.10.1.5:8123',
    schaerfe: 1,
    film: film
      ? { art: 'datei', breit: 1920, hoch: 1080, bilder: 9000, verloren: 0, stockt: 0, guete: '', moeglich: [], ...film }
      : null,
    ...mehr,
  });

  it('sagt nichts, solange keine Anzeige etwas gemeldet hat', () => {
    expect(anzeigeAuskunft(null)).toBeNull();
    expect(anzeigeAuskunft(stand({ breit: 0 }))).toBeNull();
  });

  it('ist bei einem Video in der Grösse der Anzeige still zufrieden', () => {
    expect(anzeigeAuskunft(stand({}, {}))).toEqual({ zeile: 'Anzeige 1920 × 1080 · Video 1920 × 1080', hinweise: [] });
  });

  it('rät bei 4K auf einem Beamer mit 1080 Zeilen zu 1080p', () => {
    const auskunft = anzeigeAuskunft(stand({}, { breit: 3840, hoch: 2160 }))!;
    expect(auskunft.zeile).toBe('Anzeige 1920 × 1080 · Video 3840 × 2160');
    expect(auskunft.hinweise).toHaveLength(1);
    expect(auskunft.hinweise[0]).toContain('1080p');
  });

  it('nennt ausgelassene Bilder und sagt, dass der Rechner nicht nachkommt', () => {
    const auskunft = anzeigeAuskunft(stand({}, { verloren: 1800 }))!;
    expect(auskunft.zeile).toContain('20 % der Bilder ausgelassen');
    expect(auskunft.hinweise[0]).toContain('kommt mit diesem Video nicht nach');
  });

  it('zeigt beim Stocken auf den Umweg über die Adresse von aussen', () => {
    const aussen = anzeigeAuskunft(stand({ herkunft: 'homepilot.example.ch' }, { stockt: 5 }))!;
    expect(aussen.zeile).toContain('5-mal gestockt');
    expect(aussen.hinweise[0]).toContain('«homepilot.example.ch»');
    expect(aussen.hinweise[0]).toContain('Adresse im Heimnetz');
    const innen = anzeigeAuskunft(stand({}, { stockt: 5 }))!;
    expect(innen.hinweise[0]).toContain('WLAN am Beamer');
  });

  it('rechnet die Bildpunkte der Anzeige mit ihrer Dichte', () => {
    expect(anzeigeAuskunft(stand({ breit: 960, hoch: 540, dichte: 2 }))!.zeile).toBe('Anzeige 1920 × 1080');
    const klein = anzeigeAuskunft(stand({ breit: 960, hoch: 540, dichte: 1 }))!;
    expect(klein.hinweise[0]).toContain('zeichnet nur 960 × 540');
  });

  it('sagt bei YouTube, was geliefert wird - und was verlässlich hilft', () => {
    const gut = anzeigeAuskunft(stand({}, { art: 'youtube', guete: 'hd1080', moeglich: ['hd2160', 'hd1080'] }))!;
    expect(gut).toEqual({ zeile: 'Anzeige 1920 × 1080 · YouTube liefert 1080p', hinweise: [] });
    const schlecht = anzeigeAuskunft(
      stand({}, { art: 'youtube', guete: 'large', moeglich: ['hd2160', 'hd1080', 'large'], stockt: 4 })
    )!;
    expect(schlecht.zeile).toBe('Anzeige 1920 × 1080 · YouTube liefert 480p · 4-mal nachgeladen');
    expect(schlecht.hinweise).toHaveLength(3);
    expect(schlecht.hinweise[2]).toContain('Datei beim Hub');
  });

  it('erkennt Adressen im eigenen Netz', () => {
    for (const innen of ['10.10.1.5:8123', '192.168.1.10', '172.20.0.3:8123', 'localhost:8199', 'hub.local']) {
      expect(imHeimnetz(innen)).toBe(true);
    }
    for (const aussen of ['homepilot.example.ch', '172.32.0.1', '8.8.8.8:443']) {
      expect(imHeimnetz(aussen)).toBe(false);
    }
  });
});

describe('HDMI-CEC', () => {
  it('nennt die drei Schalter des Beamers beim Wort', () => {
    const zeilen = cecZeilen({ steuerung: true, einschalten: false, ausschalten: null });
    expect(zeilen.map((z) => z.wert)).toEqual(['an', 'aus', 'nicht gestellt (Vorgabe gilt)']);
    expect(zeilen.map((z) => z.gut)).toEqual([true, false, null]);
  });

  it('nennt einen nie gestellten Schalter nicht «aus» und nicht «unbekannt»', () => {
    // So stand es am Halo+ im Haus: «mit angehen» war nie gestellt, und
    // die erste Fassung schrieb «kennt der Beamer nicht».
    const [, einschalten] = cecZeilen({ steuerung: true, einschalten: null, ausschalten: false });
    expect(einschalten.wert).toBe('nicht gestellt (Vorgabe gilt)');
    expect(einschalten.gut).toBeNull();
  });

  it('wertet «schaltet die Quellen mit aus» nicht - das stellt der Hub auch nicht um', () => {
    expect(cecZeilen({ steuerung: true, einschalten: true, ausschalten: true })[2].gut).toBeNull();
  });

  it('sagt, ob das Signal der PlayStation überhaupt beim Beamer ankommt', () => {
    expect(cecKabelSatz({ auto_wecken: true, geraete: ['PlayStation 5'], zeilen: ['x'] })).toContain(
      'gemeldet: PlayStation 5'
    );
    // Der Beamer antwortet, nennt aber kein Gerät: CEC endet an der Sync Box.
    expect(cecKabelSatz({ auto_wecken: null, geraete: [], zeilen: ['mHdmiControlEnabled: true'] })).toContain(
      'reicht die Sync Box das Signal nicht durch'
    );
    // Gar keine Auskunft (alter Hub, fremder Beamer): kein Urteil.
    expect(cecKabelSatz(undefined)).toContain('gibt dieser Beamer nicht preis');
    expect(cecKabelSatz({ auto_wecken: null, geraete: [], zeilen: [] })).toContain('nicht preis');
  });
});

describe('mit einem Gerät einschalten', () => {
  const geraete = [
    { id: 'hue.stehlampe', name: 'Stehlampe', kind: 'light', integration: 'hue' },
    { id: 'sonos.kueche', name: 'Küche', kind: 'media_player', integration: 'sonos' },
    { id: 'playstation.ps5', name: 'PlayStation', kind: 'media_player', integration: 'playstation' },
    { id: 'androidtv.stube', name: 'Fernseher', kind: 'media_player', integration: 'androidtv' },
  ];

  it('bietet die Abspieler an, die PlayStation zuoberst - keine Lampen', () => {
    expect(weckQuellen(geraete).map((g) => g.id)).toEqual(['playstation.ps5', 'androidtv.stube', 'sonos.kueche']);
  });

  it('sagt, dass ohne Wecker die Wahl allein nichts einschaltet', () => {
    expect(weckQuellenSatz(0, true)).toContain('Kein Gerät gewählt');
    expect(weckQuellenSatz(1, false)).toContain('fehlt der Bluetooth-Wecker');
    expect(weckQuellenSatz(1, true)).toBe('Geht dieses Gerät an, weckt der Hub den Beamer.');
    expect(weckQuellenSatz(2, true)).toContain('eines dieser Geräte');
  });
});
