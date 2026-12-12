"""Die Routen des Klangs im 3D-Haus (Punkt 789).

Karten über den spielenden Lautsprechern, Ringe, Linien der Gruppen und ein Blatt, in dem man einen
Sender oder eine Playlist auf einer Box startet. Alles Entscheidbare steht rein in
``core/haus3dklang.py``; hier nur das, was Anfragen, Rechte und Boxen verbindet. Vier Dinge gelten,
und je ein Test hält sie fest:

* **Nur die sichtbare Liste.** Karten, Gruppen, Boxen und Quellen kommen aus dem, was dieses Konto im
  3D-Haus sieht - was es nicht sieht, steht nirgends, auch nicht als Zahl.
* **Kein Cover, keine Adresse.** Der Hub holt keine Bilder und gibt keine Adresse eines Zuspielers
  an die Seite. Es gibt darum keine Route für Bilder.
* **Geschaltet wird nur über die Befehlsroute der Kacheln.** Zurück, Pause, Weiter und Lautstärke
  gehen über ``POST /api/haus3d/dienst`` (die Seite ruft sie dort, hier gibt es keinen eigenen Weg);
  ``spielen`` schickt je Start **einen** Befehl durch dieselbe Befehlsroute (Kindersperre, Raumschranke,
  Probierkonto, Zugriffsprotokoll). Die Bestandswege ``/api/media/{id}/move``, ``…/members`` und
  ``/api/media/favorites/{id}/play`` benutzt diese Datei nicht (ein Test sucht sie im Quelltext).
* **Eine Route, ein Satz.** Ein Anwendungsfehler ist 404, 409 oder 422, nie 401 oder 429 - die Brücke
  liest die hausweit als «Zutritt verloren» und «gebremst». Die einzige 403 hier ist ``klang_recht_fehlt``
  (ein Recht, das fehlt: Kind, Raumschranke, ein Zuspieler, den dieses Konto nicht sieht), und die Seite
  bietet nie an, was ihr ``darf`` verneint. Gibt es im ganzen Haus keinen Zuspieler, fehlt niemandem ein
  Recht: Das ist ein 409 mit dem Grund ``kein_zuspieler``.

Dazu (Punkt 790) **«Musik folgt der Bewegung»**: ``POST /api/haus3d/klang/folgen`` legt einen Auftrag an oder
beendet ihn, und ``GET`` trägt unter ``folgen`` je Box, ob es geht, und den Stand der Aufträge, die dieses Konto
sieht. Den Auftrag führt ``core/haus3dfolgendienst.py``; hier stehen nur Rechte, Form und Statuscodes. Kind und
Probierkonto bekommen ``klang_recht_fehlt`` (403) - kein Auftrag, der von allein Musik echter Boxen bewegt, für
ein Konto, das sonst nur zum Schein schaltet; ein Gast kommt am ganzen 3D-Haus nicht herein. Auf einer Box,
die das Konto nicht sieht, gibt es **nichts**: 404, wie bei ``spielen``.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from ...core import haus3d, haus3ddienst, haus3ddurchsage, haus3dfolgen, haus3dklang
from ...core.raumbelegung import bewegungsstand
from ...core.users import Capability, Role, User, kid_rooms
from ..context import ApiContext
from ..models import CommandRequest

log = logging.getLogger(__name__)

#: Ein Start trägt eine Box, eine Art und einen Namen - mehr nicht.
MAX_KOERPER = 2 * 1024

SATZ_VERSCHLUCKT = "Der Hub hat sich dabei verschluckt - Näheres steht in seinem Log."


def klang_recht_fehlt(satz: str) -> HTTPException:
    """Die eine 403 dieser Datei: Dieses Konto darf das nicht.

    An genau einer Stelle, damit der Wächter der Statuszahlen (test_haus3d_erweiterungen) sie als Recht
    erkennt und jede weitere als Fehler meldet. Die Seite fragt nie nach etwas, das ihr ``darf`` verneint."""
    return HTTPException(status_code=403, detail=satz)


def registrieren(
    app: FastAPI,
    ctx: ApiContext,
    *,
    bewohner: Callable[[Request], User],
    sichtbar: Callable[[User, Any], list[dict[str, Any]]],
    endpunkt: Callable[[str, str], Any],
    koerper: Callable[[Request, int], Awaitable[bytes]],
    objekt: Callable[[bytes | str], dict[str, Any] | None],
) -> None:
    """Die Routen unter ``/api/haus3d/klang`` einhängen.

    Die Hilfen kommen von ``haus3d.register`` herein: Dieselbe Anmeldung (Token nur im Kopf, Gast draussen),
    dieselbe Sicht, derselbe Weg zur Befehlsroute - und kein eigener."""
    hub = ctx.hub
    schutz = haus3dklang.Tippschutz()

    def kennungen(geraete: list[dict[str, Any]]) -> dict[str, str | None]:
        """Hub-Kennung → Kennung der Oberfläche, nur für Abspieler."""
        return {
            str(g["id"]): haus3d.kennung(g) for g in geraete if haus3dklang.ist_abspieler(g)
        }

    def traeger_von(geraete: list[dict[str, Any]], ha_ids: dict[str, str | None]) -> list[tuple[str, dict[str, Any]]]:
        return [
            (str(ha_ids[str(g["id"])]), g)
            for g in geraete
            if haus3dklang.ist_traeger(g) and ha_ids.get(str(g["id"]))
        ]

    def quellen_recht(user: User, traeger: list[tuple[str, dict[str, Any]]]) -> tuple[bool, str]:
        """Darf diese Person Sender und Playlists starten? Die eine Frage für Lesen und Starten."""
        alle = [e.as_dict() for e in hub.registry.all()]
        return haus3dklang.darf_quellen(
            user.role == Role.KID,
            user.can(Capability.CONTROL),
            bool(traeger),
            bool(kid_rooms(user.role, user.rooms, user.simple_rooms)),
            # Gibt es im Haus überhaupt einen Zuspieler? Nur dann lautet der Satz «dieses Konto sieht ihn nicht».
            bool(traeger_von(alle, kennungen(alle))),
        )

    def rechte(user: User, traeger: list[tuple[str, dict[str, Any]]]) -> tuple[dict[str, Any], str]:
        """Was diese Person im Blatt darf - und, wenn nicht, der Satz dazu.

        ``steuern``: Zurück, Pause, Weiter, Lautstärke (jede Rolle ausser Gast, sonst kommt sie gar nicht
        bis hierher). ``durchsage``: dieselbe Antwort wie ``darf.senden`` des Durchsage-Blatts
        (``haus3ddurchsage.darf_durchsagen``) - der Knopf «Durchsage hierher» erscheint nur, wo das Blatt
        gleich darauf senden liesse; ein Kind sieht ihn nicht, solange der Besitzer es nicht erlaubt hat."""
        ja, satz = quellen_recht(user, traeger)
        kind = user.role == Role.KID
        durchsage = haus3ddurchsage.darf_durchsagen(
            user.can(Capability.CONTROL),
            kind,
            hub.haus3d.durchsage_kinder_erlaubt(),
            bool(kid_rooms(user.role, user.rooms, user.simple_rooms)),
        )
        return {
            "steuern": user.can(Capability.CONTROL),
            "quellen": ja,
            "durchsage": durchsage,
            # Dieselbe Antwort wie beim Anlegen (``folgen_recht``): Die Seite bietet den Schalter nur, wo er gilt.
            "folgen": haus3dfolgen.folgen_recht(user)[0],
            # Das Probierkonto drückt Tasten, und die Befehlsroute schaltet nichts: Die Seite sagt es dazu.
            "testmodus": bool(user.sandbox),
        }, satz

    # ── Musik folgt der Bewegung (Punkt 790) ───────────────────────────

    def darf_alle_beenden(user: User) -> bool:
        """Fremde Aufträge beenden darf, wer das Haus einrichten darf - nicht das geteilte Wandtablet.

        Ein Wandtablet hängt im Flur und gehört allen; dort soll nicht jeder Vorbeikommende die Musik anderer
        abstellen können. Der Anleger darf seinen eigenen immer beenden."""
        return haus3ddienst.darf_zeichnen(user) and not user.shared

    def folgen_stand(user: User, geraete: list[dict[str, Any]], ha_ids: dict[str, str | None]) -> dict[str, Any]:
        """Der Block ``folgen`` der Antwort: ob es geht, je Box warum nicht, und die Aufträge dieses Kontos.

        Nur Boxen und Zimmer, die dieses Konto sieht - ``geraete`` ist schon seine Sicht. Fremde Aufträge stehen
        als «läuft schon» darin, ohne Namen (``Folgendienst.ansicht``)."""
        ja, satz = haus3dfolgen.folgen_recht(user)
        stand: dict[str, Any] = {
            "darf": ja,
            "satz": satz,
            # Ein Neustart des Hubs beendet jeden Auftrag: Die Seite erkennt ihn daran, dass diese Zahl wechselt.
            "hub_seit": hub.started_at,
            "boxen": {},
            "auftraege": [],
            "beendet": [],
        }
        if not ja:
            return stand
        # Die Uhr des Dienstes: Melder melden Epochen, und die Tests stellen sie.
        belegung = bewegungsstand(geraete, hub.haus3d.folgen.uhr())
        boxen: dict[str, Any] = {}
        for g in geraete:
            ha = ha_ids.get(str(g["id"]))
            if not ha or not haus3dklang.ist_lautsprecher(g):
                continue
            entity = hub.registry.get(str(g["id"]))
            _traeger, tgrund = hub.ton.traeger_fuer(entity) if entity is not None else (None, "keiner")
            moeglich, grund = haus3dfolgen.box_moeglich(g, tgrund, belegung)
            boxen[ha] = {"moeglich": moeglich, "grund": grund, "satz": "" if moeglich else haus3dfolgen.SAETZE.get(grund, "")}
        sichtbar_ids = {str(g["id"]): ha_ids.get(str(g["id"])) for g in geraete}
        stand["boxen"] = boxen
        stand.update(hub.haus3d.folgen.ansicht(user, sichtbar_ids, darf_alle_beenden(user)))
        return stand

    @app.post("/api/haus3d/klang/folgen")
    async def haus3d_klang_folgen(request: Request) -> JSONResponse:
        """Die Musik einer Box der Bewegung folgen lassen - oder damit aufhören (Punkt 790).

        Körper ``{"box": <Kennung>, "an": true|false}``. Erst das Recht (Kind und Probierkonto: 403
        ``klang_recht_fehlt``), dann die Form, dann die Box (nur eine, die dieses Konto sieht - sonst 404, auch
        wenn dort ein fremder Auftrag läuft). Ein Doppeltipp ist kein Fehler: «an» bei laufendem eigenem Auftrag
        und «aus» ohne Auftrag geben den Stand zurück. Antwort immer der Block ``folgen`` wie im ``GET``."""
        user = bewohner(request)
        ja, satz = haus3dfolgen.folgen_recht(user)
        if not ja:
            raise klang_recht_fehlt(satz)

        roh = objekt(await koerper(request, MAX_KOERPER))
        box, an = (roh or {}).get("box"), (roh or {}).get("an")
        if roh is None or not isinstance(box, str) or not box or len(box) > haus3dklang.MAX_NAME or not isinstance(an, bool):
            return ungueltig(haus3dfolgen.SATZ_FORM)

        geraete = sichtbar(user, hub.registry.all())
        ha_ids = kennungen(geraete)
        ziel = next((g for g in geraete if ha_ids.get(str(g["id"])) == box and haus3dklang.ist_lautsprecher(g)), None)
        if ziel is None:
            return nicht_gefunden(haus3dklang.SATZ_KEINE_BOX, "keine_box")
        box_id = str(ziel["id"])
        dienst = hub.haus3d.folgen

        if an:
            anlage = dienst.anlegen(user, box_id)
            if anlage.art == "nein":
                if anlage.grund == "keine_box":
                    return nicht_gefunden(anlage.satz, "keine_box")
                if anlage.grund == "konto":
                    raise klang_recht_fehlt(anlage.satz)
                return absage(anlage.satz or "Das geht gerade nicht.", anlage.grund)
        else:
            ergebnis = dienst.beenden(user, box_id, darf_alle_beenden(user))
            if ergebnis == "fremd":
                raise klang_recht_fehlt("Diese Musik lässt jemand anderes der Bewegung folgen - nur wer das angelegt hat, beendet es.")
        log.info("haus3d_folgen user=%s an=%d", user.name, int(an))
        stand = folgen_stand(user, geraete, ha_ids)
        return JSONResponse({"ok": True, "folgen": stand}, headers={"Cache-Control": "no-store"})

    # ── Lesen ──────────────────────────────────────────────────────────

    @app.get("/api/haus3d/klang")
    async def haus3d_klang_lesen(request: Request) -> JSONResponse:
        """Was die Karten, die Linien und das Blatt wissen müssen (Punkt 789).

        Titel, Interpret und Lautstärke liest die Seite live aus ihrem ``hass.states``, wo es geht; diese
        Route liefert, was NeonPlan nicht bekommt: die Stelle im Titel samt Dauer, die Mitglieder der Gruppen,
        die Quellen und die Boxen zur Wahl. Nie eine Adresse, nie ein Bild. Die Mitglieder einer Gruppe
        kommen aus dem Zwischenspeicher: Fehlen sie noch, sagt ``stand`` «unbekannt», und im Hintergrund
        läuft die Abfrage an (nie in dieser Anfrage)."""
        user = bewohner(request)
        geraete = sichtbar(user, hub.registry.all())
        ha_ids = kennungen(geraete)
        jetzt = time.time()
        traeger = traeger_von(geraete, ha_ids)
        darf, satz = rechte(user, traeger)

        karten = haus3dklang.zusammenfassen(haus3dklang.sichtbare_karten(geraete, ha_ids, jetzt))
        boxen = haus3dklang.boxen_liste(geraete, ha_ids)

        gruppenstand = hub.haus3d.klang
        for g in geraete:
            if haus3dklang.ist_gruppe(g) and ha_ids.get(str(g["id"])):
                gruppenstand.anfordern(str(g["id"]), haus3dklang.spielt(g))
        gruppen = haus3dklang.gruppen_zeilen(geraete, ha_ids, gruppenstand.alle())

        antwort: dict[str, Any] = {
            "ok": True,
            "jetzt": jetzt,
            "darf": darf,
            "karten": karten,
            "gruppen": gruppen,
            "boxen": boxen if darf["quellen"] else [],
            "folgen": folgen_stand(user, geraete, ha_ids),
            "sender": [],
            "playlists": [],
            "favoriten": [],
        }
        if darf["quellen"]:
            favoriten = getattr(getattr(hub, "musik", None), "favoriten", None)
            gefunden = haus3dklang.quellen(
                traeger,
                favoriten() if callable(favoriten) else [],
                [ha for ha, _g in traeger],
            )
            antwort.update(sender=gefunden["sender"], playlists=gefunden["playlists"], favoriten=gefunden["favoriten"])
        else:
            # Der Satz dazu, wenn das Blatt den Bereich zeigt und erklären muss, warum er leer ist.
            antwort["hinweis"] = satz
        return JSONResponse(antwort, headers={"Cache-Control": "no-store"})

    # ── Starten ────────────────────────────────────────────────────────

    def absage(satz: str, grund: str) -> JSONResponse:
        """Ein Anwendungsfehler als Satz - 409, nie 401/403/429 (die liest die Brücke hausweit)."""
        return JSONResponse(
            {"ok": False, "detail": satz, "grund": grund}, status_code=409, headers={"Cache-Control": "no-store"}
        )

    def nicht_gefunden(satz: str, grund: str) -> JSONResponse:
        return JSONResponse(
            {"ok": False, "detail": satz, "grund": grund}, status_code=404, headers={"Cache-Control": "no-store"}
        )

    def ungueltig(satz: str) -> JSONResponse:
        return JSONResponse(
            {"ok": False, "detail": satz, "grund": "form"}, status_code=422, headers={"Cache-Control": "no-store"}
        )

    @app.post("/api/haus3d/klang/spielen")
    async def haus3d_klang_spielen(request: Request) -> JSONResponse:
        """Einen Sender oder eine Playlist auf einer Box starten (Punkt 789).

        Körper ``{"box", "art": "station"|"playlist", "name"}``. Der Hub sucht den Zuspieler selbst - nur
        unter denen, die diese Person sieht, und nur einen, der den Namen in seiner Liste führt - und
        schickt **einen** Befehl (``play_radio`` oder ``play_playlist``) durch die Befehlsroute der Kachel.
        Kindersperre, Raumschranke, Probierkonto (Antwort ``sandbox``, Protokoll «Testmodus») und
        Zugriffsprotokoll kommen von dort. Erst die Rechte, dann die Form: Wer das nie darf, erfährt nichts
        darüber, was an seiner Anfrage sonst noch nicht stimmt."""
        user = bewohner(request)
        geraete = sichtbar(user, hub.registry.all())
        ha_ids = kennungen(geraete)
        traeger = traeger_von(geraete, ha_ids)
        ja, satz = quellen_recht(user, traeger)
        if not ja:
            if satz == haus3dklang.SATZ_KEIN_ZUSPIELER_IM_HAUS:
                # Niemandem fehlt ein Recht: Im Haus gibt es schlicht nichts zu starten. Das ist ein
                # Anwendungsfehler (409) wie jeder andere, kein 403 - die einzige 403 ist ein fehlendes Recht.
                return absage(satz, "kein_zuspieler")
            raise klang_recht_fehlt(satz)

        roh = objekt(await koerper(request, MAX_KOERPER))
        box, art, name = (roh or {}).get("box"), (roh or {}).get("art"), (roh or {}).get("name")
        if (
            roh is None
            or not isinstance(box, str) or not box or len(box) > haus3dklang.MAX_NAME
            or not isinstance(art, str) or art not in haus3dklang.ARTEN
            or not isinstance(name, str) or not name.strip() or len(name) > haus3dklang.MAX_NAME
        ):
            return ungueltig(haus3dklang.SATZ_FORM)
        name = name.strip()

        ziel = next(
            (g for g in geraete if ha_ids.get(str(g["id"])) == box and haus3dklang.ist_ziel(g)), None
        )
        if ziel is None:
            return nicht_gefunden(haus3dklang.SATZ_KEINE_BOX, "keine_box")
        if ziel.get("available") is False:
            return absage(haus3dklang.SATZ_NICHT_ERREICHBAR, "nicht_erreichbar")
        gefunden = haus3dklang.quelle_finden(art, name, traeger, [ha for ha, _g in traeger])
        if gefunden is None:
            return nicht_gefunden(haus3dklang.SATZ_UNBEKANNT, "unbekannt")
        zuspieler, befehl, feld = gefunden

        schluessel = f"{box}|{art}|{name.casefold()}"
        gebremst = schutz.pruefen(user.name, schluessel, time.monotonic())
        if gebremst is not None:
            return absage(gebremst, "zu_schnell")

        try:
            antwort = await endpunkt("/api/entities/{entity_id}/command", "POST")(
                zuspieler,
                CommandRequest(command=befehl, data={feld: name, "device": str(ziel.get("name") or "")}),
                request,
            )
        except HTTPException as fehler:
            schutz.freigeben(user.name, schluessel)
            # Die Anmeldung selbst ist weg (abgemeldet, Zeitfenster zu, gebremst): Das gilt für die ganze
            # Anfrage, nicht für diese Box. Alles andere ist ein Satz für das Blatt - ein fester je
            # Statuscode: Der Text der Befehlsroute trägt die Kennung der Box oder die Adresse der Integration.
            if fehler.status_code in (401, 429) or isinstance(fehler.detail, dict):
                raise
            log.warning("haus3d_klang user=%s art=%s ok=0 status=%d", user.name, art, fehler.status_code)
            return absage(haus3dklang.satz_zum_status(fehler.status_code), "box")
        except Exception as fehler:
            schutz.freigeben(user.name, schluessel)
            # Nur die Art des Fehlers, nicht sein Text und kein Traceback: Der Text einer ValueError des
            # Zuspielers nennt alle Boxen («Sichtbar sind: …»).
            log.error("haus3d_klang user=%s art=%s ok=0 fehler=%s", user.name, art, type(fehler).__name__)
            return absage(SATZ_VERSCHLUCKT, "verschluckt")

        testmodus = bool(isinstance(antwort, dict) and antwort.get("sandbox"))
        # Nur Zahlen: weder Titel noch Zimmer noch Box stehen im Log.
        log.info("haus3d_klang user=%s art=%s ok=1 testmodus=%d", user.name, art, int(testmodus))
        return JSONResponse(
            {"ok": True, "sandbox": testmodus, "testmodus": testmodus},
            headers={"Cache-Control": "no-store"},
        )
