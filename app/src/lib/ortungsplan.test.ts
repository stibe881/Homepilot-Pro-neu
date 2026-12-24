/**
 * Was von der Ortung laufen soll und wie die laufende Aktualisierung
 * eingestellt ist (Punkt 801).
 *
 * Der Fall dahinter: Die Batterieanzeige des Telefons zeigte rund zwei
 * Stunden «Hintergrund» für HomePilot bei vier Minuten auf dem Bildschirm.
 * Der Erlaubnistext versprach «im Stillstand misst die App nichts», der
 * Code verbot iOS aber, die Sitzung anzuhalten.
 */
import {
  STANDORT_ABLAUF,
  laufendHinweis,
  ortungsplan,
} from './ortungsplan';
import { SCHRITT_METER } from './ortungsschritt';

const JETZT = new Date('2026-12-24T10:00:00Z');
const SPAETER = JETZT.getTime() + 3_600_000;
const FRUEHER = JETZT.getTime() - 3_600_000;

describe('ortungsplan', () => {
  test('laeuft_beides_wenn_die_ortung_an_ist_und_laufend_gewaehlt_ist', () => {
    expect(ortungsplan(true, 0, true, JETZT)).toEqual({ zonen: true, laufend: true });
  });

  test('laufend_aus_laesst_die_zonen_stehen_damit_ankunft_und_weggehen_gemeldet_bleiben', () => {
    expect(ortungsplan(true, 0, false, JETZT)).toEqual({ zonen: true, laufend: false });
  });

  test('ausgeschaltete_ortung_startet_nichts_auch_wenn_laufend_gewaehlt_ist', () => {
    expect(ortungsplan(false, 0, true, JETZT)).toEqual({ zonen: false, laufend: false });
  });

  test('pause_haelt_beides_an_pausieren_ist_pausieren', () => {
    expect(ortungsplan(true, SPAETER, true, JETZT)).toEqual({ zonen: false, laufend: false });
  });

  test('abgelaufene_pause_zaehlt_nicht_mehr', () => {
    expect(ortungsplan(true, FRUEHER, true, JETZT)).toEqual({ zonen: true, laufend: true });
  });

  test('pause_bis_genau_jetzt_ist_vorbei', () => {
    expect(ortungsplan(true, JETZT.getTime(), true, JETZT)).toEqual({
      zonen: true,
      laufend: true,
    });
  });
});

describe('STANDORT_ABLAUF', () => {
  test('ios_darf_die_sitzung_im_stillstand_anhalten', () => {
    // Mit `false` blieb sie den ganzen Tag offen - das war der Befund.
    expect(STANDORT_ABLAUF.pausesUpdatesAutomatically).toBe(true);
  });

  test('meldet_auf_den_schritt_aus_ortungsschritt_und_nicht_auf_eine_eigene_zahl', () => {
    expect(STANDORT_ABLAUF.distanceInterval).toBe(SCHRITT_METER);
    expect(STANDORT_ABLAUF.deferredUpdatesDistance).toBe(SCHRITT_METER);
  });

  test('zeigt_keinen_blauen_balken_weil_die_app_an_den_eigenen_hub_meldet', () => {
    expect(STANDORT_ABLAUF.showsBackgroundLocationIndicator).toBe(false);
  });
});

describe('laufendHinweis', () => {
  test('nennt_bei_an_was_es_bringt_und_dass_es_batterie_kostet', () => {
    const satz = laufendHinweis(true);
    expect(satz).toMatch(/Entfernung/);
    expect(satz).toMatch(/Batterie/);
  });

  test('nennt_bei_aus_was_bleibt_und_was_fehlt', () => {
    const satz = laufendHinweis(false);
    expect(satz).toMatch(/betrittst oder verlässt/);
    expect(satz).toMatch(/fehlt/);
  });

  test('schreibt_schweizer_deutsch_ohne_scharfes_s', () => {
    expect(laufendHinweis(true)).not.toMatch(/ß/);
    expect(laufendHinweis(false)).not.toMatch(/ß/);
  });
});
